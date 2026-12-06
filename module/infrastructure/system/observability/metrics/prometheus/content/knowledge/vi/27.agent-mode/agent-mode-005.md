# WAL đệm dữ liệu, thời gian lưu tạm và giới hạn khi mất kết nối kéo dài

## Mục tiêu bài học

Một cụm Kubernetes ở vùng xa dùng **Prometheus Agent mode** để scrape metrics rồi chuyển qua `remote_write` tới backend quan sát tập trung. Từ 09:00 đến 10:15, kết nối tới trung tâm bị ngắt. Khi mạng phục hồi, những mẫu đã thu trong lúc mất kết nối có được gửi bù đầy đủ không? Nếu đường truyền đứt tới ngày hôm sau thì sao? Tăng `retention.max-time` lên `24h` đã đủ để bảo đảm không mất dữ liệu hay chưa?

Câu trả lời phụ thuộc vào **WAL cục bộ, vị trí remote-write reader trong log, chu kỳ truncation, thời gian lưu min/max, khả năng nhận của backend và dung lượng đĩa thật**. Agent mode không phải kho lịch sử có thể truy vấn: nó dùng WAL chuyên cho ingest/remote write và **có giới hạn lưu tạm**, nên không có lời hứa “mạng lên lại lúc nào cũng gửi bù được tất cả”.

Bài nằm trong chương **Chế độ Agent** của module **OBSERVABILITY_METRICS_PROMETHEUS**, nối tiếp việc học scrape, discovery, relabeling, PromQL, recording/alerting rules, TSDB, Grafana và quản trị hiệu năng/cardinality. Trọng tâm là biết **bao lâu có thể chịu mất kết nối**, **khi nào WAL bắt buộc bị dọn**, **làm sao đo rủi ro sớm** và **thiết kế đường gửi/HA/backup phù hợp**.

Sau khi học, bạn có thể:

1. Phân biệt Agent mode với Prometheus server mode: Agent vẫn scrape, discovery và gửi remote write, nhưng không cung cấp local PromQL/recording rules/alerting.
2. Vẽ luồng sample qua Agent WAL, remote-write reader, shard queues, HTTP retries và receiver.
3. Giải thích `--storage.agent.path`, `--storage.agent.wal-compression`, `--storage.agent.retention.min-time` và `--storage.agent.retention.max-time`.
4. Hiểu vì sao **min/max time là quy tắc dọn WAL**, không phải cam kết về RPO hay thời lượng outage chắc chắn chịu được.
5. Phân biệt backlog lưu trên **disk WAL** với queue **trong RAM**, khi nào queue bị đầy và remote reader ngừng tiến.
6. Dự toán dung lượng WAL, thời gian bắt kịp sau outage và giới hạn khi receiver không thể gửi kịp dữ liệu.
7. Phân biệt lỗi retry tạm thời với lỗi không thể retry (credentials, schema, invalid samples, limits), và tránh kết luận tất cả HTTP errors đều được lưu lại an toàn.
8. Theo dõi timestamps thành công mới nhất, samples pending, retries, failures, drops, WAL storage và mức dung lượng trống.
9. Thiết kế giám sát Agent **từ bên ngoài**, vì Agent không tự evaluate alerting rules; xử lý tình huống cả đường giám sát bị mất.
10. Thực hành mô phỏng outage ngắn/dài, xác minh dữ liệu trước/sau, xác định RPO/RTO thực tế và chuẩn bị runbook.

> **Lưu ý phiên bản:** Tại thời điểm biên soạn, trang [Prometheus Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/) vẫn có đoạn mô tả “bộ đệm hai giờ” theo cách viết lịch sử, trong khi [CLI hiện hành](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/) công bố mặc định `--storage.agent.retention.min-time=5m` và `--storage.agent.retention.max-time=4h`. Đây **không phải hai SLA có thể thay thế**. Phải kiểm tra **binary/deployment đang chạy**, cấu hình effective, chu kỳ truncation và thử nghiệm thực tế; tránh suy ra có bốn giờ bảo đảm không mất mẫu. Các số trong ví dụ là **giả định minh họa**, không phải kết quả từ production.

## 1. Agent mode có nhiệm vụ gì?

### 1.1. Kiến trúc thu thập gần nguồn, lưu lịch sử ở xa

```mermaid
flowchart LR
  A["Targets /metrics"] --> B["Prometheus Agent mode"]
  B --> C["Agent WAL trên đĩa local"]
  C --> D["Remote-write reader"]
  D --> E["Per-destination shard queues / retry"]
  E --> F["Remote write HTTP endpoint"]
  F --> G["Backend TSDB / global query"]
  G --> H["Grafana + recording/alerting bên ngoài"]
```

Agent vẫn áp dụng các cơ chế thu thập quen thuộc:

- Pull `/metrics` theo `scrape_interval`, timeout, labels và target discovery.
- `relabel_configs` trước scrape và `metric_relabel_configs` trước lưu WAL.
- `global.external_labels` và `remote_write[].write_relabel_configs` cho nhánh remote.
- Truyền mẫu tới một hoặc nhiều remote-write receivers hỗ trợ protocol.

Thay đổi lớn: **Agent WAL-only storage** dùng để giữ dữ liệu tạm cho việc gửi; nó không xây đầy đủ các khối TSDB có query index như server mode.

### 1.2. Agent không phải một Prometheus server dùng cho Grafana trực tiếp

| Khả năng | Server mode | Agent mode |
|---|---|---|
| Scrape + service discovery | Có | Có |
| Target relabel và metric relabel | Có | Có |
| Local data store | Full TSDB Head/WAL/blocks | Agent WAL phục vụ chuyển tiếp |
| Local PromQL/`/api/v1/query` | Có | **Không hỗ trợ** |
| Local recording rules | Có | **Không** |
| Local alerting rules | Có | **Không** |
| Remote write | Có thể bật | **Mục tiêu chính** |
| Thời gian lưu dùng để query lịch sử | Time/size retention của TSDB | **Không có lịch sử queryable local** |
| Dữ liệu ở backend trung tâm | Có nếu cấu hình remote write | Có nếu gửi và receiver nhận thành công |

Vì vậy một dashboard Grafana muốn xem Agent-collected metrics phải hỏi **backend trung tâm** (hoặc một hệ thống query tương thích), không phải gọi PromQL API trên Agent.

### 1.3. Hai dạng mất dữ liệu cần phân biệt

1. **Scrape thất bại:** exporter bị down hoặc không kết nối được từ Agent; **không có sample mới** cần chuyển cho metric của exporter (có thể vẫn có `up=0`).
2. **Remote write thất bại:** Agent scrape thành công, sample được append vào Agent WAL, nhưng **không chuyển được tới receiver**. WAL có thể giữ tạm để thử lại.

Trường hợp thứ hai chính là chủ đề của bài. WAL không thể “khôi phục” các phép đo **chưa bao giờ scrape được**, cũng không lưu vô hạn mọi samples đã scrape khi receiver mất kết nối dài.

### 1.4. Luồng dữ liệu không có “local alert tự cứu mình”

Nếu backend trung tâm là nơi evaluate alerts và remote link đứt, backend có thể **không còn dữ liệu mới** để đánh giá threshold. Một alert CPU high có thể không trả vector thay vì báo CPU đã hồi phục. Phải có **monitoring pipeline alert** cho freshness/absence/remote write lag, tốt nhất có tín hiệu độc lập với đường mạng đang bị lỗi.

## 2. Chạy Agent mode đúng cách

### 2.1. Dùng cờ `--agent` trên Prometheus hiện hành

```bash
# Mô hình chạy ở lab, không phải lệnh đã thực thi trên máy của người học.
prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --web.listen-address=:9095
```

- `--agent` bật mode thu thập/chuyển tiếp.
- `--storage.agent.path` là thư mục chứa **Agent WAL**, không phải `--storage.tsdb.path` dùng trong server mode.
- `--web.listen-address=:9095` được **đặt rõ** để tránh nhầm với cổng server mode; đừng suy từ mọi phiên bản luôn lắng nghe 9095 khi thiếu cờ.
- Agent vẫn có `/metrics` và các thông tin targets/config/status tương thích, nhưng các query endpoint không hoạt động như server mode.
- Trên những phiên bản Prometheus rất cũ có thể gặp cách bật qua feature flag; **xác minh `prometheus --help` trên chính binary** và tránh copy cờ tùy thời điểm.

### 2.2. Cấu hình scrape và remote_write minh họa

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: edge-a
    replica: agent-0

scrape_configs:
  - job_name: node
    static_configs:
      - targets:
          - node-1.internal:9100

remote_write:
  - name: central
    url: https://metrics.example.invalid/api/v1/write
    queue_config:
      min_shards: 1
      max_shards: 10
      capacity: 10000
      max_samples_per_send: 2000
      batch_send_deadline: 5s
      min_backoff: 100ms
      max_backoff: 5s
```

`metrics.example.invalid` là URL **không được dùng để gửi dữ liệu thật**. Các tham số queue là **cấu hình lab để diễn giải**, không phải mức tối ưu universal; trong production cần xem limits của receiver, CPU/RAM, ingestion rate, request latency và các mặc định của version.

Với môi trường thật:

- Cấu hình TLS, authentication, secrets management, tenant headers/authorization theo receiver.
- Xác nhận remote-write protocol sender/receiver tương thích, gồm native histograms nếu dùng.
- Xem `write_relabel_configs` nếu chỉ cần gửi một tập metrics; filter không sửa được những metric chưa scrape thành công.
- Nếu có nhiều remote destinations, mỗi destination có **queue và tiến độ gửi riêng**.

### 2.3. Phân biệt hai loại retention config

| Tham số | Mode | Cách hiểu |
|---|---|---|
| `--storage.tsdb.retention.time` / `storage.tsdb.retention.time` | Server | Độ tuổi của persistent TSDB blocks queryable. |
| `--storage.tsdb.retention.size` / `storage.tsdb.retention.size` | Server | Chính sách loại persistent blocks theo dung lượng. |
| `--storage.agent.retention.min-time` | **Agent** | Khoảng tối thiểu giữ lại khi quyết định cutoff WAL ở mỗi lần truncate. |
| `--storage.agent.retention.max-time` | **Agent** | Tuổi tối đa dùng để ép cutoff khi WAL bị truncate, kể cả remote chưa gửi kịp. |
| `--storage.agent.path` | **Agent** | Đường dẫn chứa WAL riêng của Agent. |

Đặt `retention.time=30d` của server mode **không biến Agent thành server lưu 30 ngày lịch sử**. Đặt `max-time=24h` ở Agent cũng **không tạo TSDB queryable 24 giờ**; chỉ điều chỉnh chính sách WAL được phép giữ tạm.

## 3. WAL của Agent gồm những gì và hoạt động ra sao?

### 3.1. WAL không chỉ là hàng đợi trong RAM

```mermaid
flowchart TD
  A["Scrape hợp lệ"] --> B["Appender: ghi samples + series refs"]
  B --> C["Agent WAL trên persistent disk"]
  C --> D["Remote WAL reader giải mã series/labels"]
  D --> E{"Queue có nhận được?"}
  E -->|Có| F["Batch, nén, HTTP gửi"]
  E -->|Queue đầy| G["Reader chờ, WAL vẫn được append"]
  F -->|Success| H["Tiến độ gửi cập nhật"]
  F -->|Retryable error| I["Backoff và thử lại"]
  I --> F
  H --> J["Truncation định kỳ theo min/max và watermark"]
  G --> J
  J --> K["Segments/checkpoints cũ được xử lý/dọn"]
```

**WAL** (write-ahead log) ghi dữ liệu tuần tự xuống đĩa, cho phép Agent đọc lại sau restart và remote writer chuyển tiếp theo thứ tự. Remote queue là **bộ đệm RAM để gửi batch**, không phải ổ lưu nhiều giờ outage. Khi queue đầy, reader có thể tạm dừng lấy dữ liệu từ WAL; WAL tiếp tục phát sinh theo scrape, cho đến khi policy/disk gây giới hạn.

### 3.2. Records và danh tính series

Các WAL records có thể chứa:

- Mapping từ series reference tới bộ labels.
- Float samples cùng timestamp.
- Native/float histograms, exemplars và metadata tùy version/protocol.
- Thông tin giúp restart và replay tiến độ liên quan.

Do đó kích thước WAL không đơn giản bằng `n_samples × 8 bytes`. Timestamp, nhãn/series references, framing, compression, metadata, churn và WAL segment overhead đều ảnh hưởng thực tế.

### 3.3. WAL segments và checkpoints

Agent WAL chia thành nhiều segments trên đĩa. Trong quy trình truncation, Agent có thể tạo **checkpoints** với metadata cần thiết để replay và loại bỏ mẫu đã quá cutoff, rồi dọn segments cũ được thay thế. Đây là xử lý theo **segments/checkpoints**, không phải lệnh xóa từng sample đúng vào một thời điểm.

Không thiết kế cron để tự `rm -rf /var/lib/prometheus-agent/wal` nhằm giải quyết disk đầy: WAL chứa những samples có thể chưa gửi, xóa tùy tiện có thể làm mất toàn bộ buffer và phá khả năng replay.

### 3.4. “Gửi thành công” không có nghĩa byte đã biến mất ngay lập tức

Documentation giới thiệu Agent đôi khi mô tả xóa dữ liệu sau khi đã remote write thành công. Về vận hành, nên hiểu:

1. Thành công làm watermark/tiến độ của queue **có thể tiến lên**.
2. Một lần truncation **theo lịch** chọn cutoff, tạo checkpoints và dọn segments phù hợp.
3. WAL on-disk usage có thể giữ nguyên một thời gian hoặc tăng/giảm theo từng đợt.

Vì vậy `df -h` không cần giảm ngay sau khi queue hết pending. Đo WAL usage qua nhiều chu kỳ truncation, đừng coi “disk chưa giảm sau 10 giây” là corruption.

### 3.5. Persistent disk có quan trọng không?

Có. Nếu Agent WAL nằm trong filesystem/container layer dễ mất khi Pod reschedule, restart/recreate có thể làm mất backlog chưa gửi. Một PVC/block filesystem phù hợp hoặc volume có durability tương ứng sẽ giảm rủi ro; nhưng **không biến WAL thành backup dài hạn**.

Agent và server TSDB đều dựa vào việc lưu dữ liệu an toàn, nhưng không dùng chung `--storage.agent.path` cho **hai Agent writers**. Mỗi Agent replica cần WAL directory riêng; việc có hai agents trên cùng PVC RWX không tạo HA.

## 4. Hai giới hạn giữ WAL: `min-time` và `max-time`

### 4.1. Các flags cần nắm

Theo trang CLI Prometheus hiện hành, các giá trị mặc định được công bố:

| Flag Agent | Mặc định trong CLI đã kiểm tra | Ý nghĩa |
|---|---|---|
| `--storage.agent.path` | `data-agent/` | Thư mục chứa Agent WAL. |
| `--storage.agent.wal-compression` | `true` | Nén Agent WAL bằng cơ chế được version hỗ trợ. |
| `--storage.agent.retention.min-time` | **5m** | Giữ một khoảng dữ liệu mới tối thiểu khi chọn cutoff của lần truncate. |
| `--storage.agent.retention.max-time` | **4h** | Giới hạn tuổi tối đa được cân nhắc khi truncation, dù remote đã đứng lại. |
| `--storage.agent.no-lockfile` | `false` | Lockfile mặc định còn được dùng để bảo vệ một writer/path. |

Những giá trị này **có thể thay đổi trong release sau**; tài liệu một đoạn về Agent lại còn nói “bộ đệm hai giờ”. Khi có khác biệt, dùng `prometheus --version`, `prometheus --help` và **effective command line** của deployment làm nguồn đúng cho môi trường cụ thể. Không tuyên bố một mặc định chung cho mọi phiên bản.

### 4.2. `min-time` thực sự nói gì?

`min-time=5m` **không phải** “Agent chỉ lưu mẫu 5 phút”. Nó là một giới hạn dùng trong **tính cutoff** của đợt truncation: giữ lại một khoảng đệm phía sau phần remote write đã gửi và không xóa những mẫu quá gần hiện tại.

Một diễn giải sai là:

```text
Nếu remote down, WAL lập tức xóa mọi thứ sau đúng 5 phút.
```

Điều này **sai**. Khi remote không tiến, quá trình truncation xét watermark đã gửi và giới hạn max-time; các samples chưa gửi có thể còn lưu tạm lâu hơn min-time, trong phạm vi chính sách và dung lượng đĩa.

### 4.3. `max-time` thực sự nói gì?

`max-time=4h` là một **ngưỡng tuổi làm giới hạn** khi Agent chọn cutoff truncation. Nó nói rằng khi remote-write reader bị kẹt, Agent vẫn cần **thu dọn WAL cũ** thay vì giữ mãi tới khi đĩa đầy.

Nó **không phải**:

- Cam kết mọi outage dưới 4 giờ sẽ gửi bù 100% samples.
- “Giữ đúng 4 giờ WAL rồi xóa từng sample theo thời gian thực”.
- Disk quota: WAL có thể đầy volume trước khi chạm 4 giờ.
- Đảm bảo receiver chấp nhận các samples 4 giờ tuổi.
- Một cách tạo local PromQL query history 4 giờ.

Thời gian an toàn thực còn phụ thuộc **chu kỳ truncation, retry, backlog, rate limit, timestamp acceptance của receiver, `sample_age_limit` và rủi ro restart/volume loss**.

### 4.4. Vì sao hai tài liệu nói 2h và 4h?

Tài liệu giới thiệu Agent mang một câu mô tả thời lượng “two-hour buffer”, giống mô tả remote write server mode truyền thống. Trong khi đó, trang CLI hiện hành ghi **4h max-time** và nguồn mã Agent mô tả mặc định **truncation frequency** khoảng hai giờ.

Đây là ba ý khác nhau:

1. “Khoảng hai giờ” trong tài liệu giới thiệu là **mô tả hướng dẫn/giới hạn lịch sử**, không thay cho tham số của mọi bản phát hành.
2. `max-time=4h` là một **tham số giới hạn tuổi** của Agent WAL trong CLI mới.
3. **Truncation chạy định kỳ** (có thể khoảng hai giờ trong mã nguồn hiện hành), nên việc dọn thực tế không nhất thiết trùng đúng lúc một sample đạt tuổi max-time.

**Cách vận hành đúng:** không thiết kế RPO dựa trên một trong ba con số này như một bảo đảm độc lập; đo bằng outage test trên version/volume/receiver thực tế.

### 4.5. Mô hình chọn cutoff ở mức khái niệm

Trong triển khai Agent hiện hành, logic truncation có thể diễn giải gần đúng:

```text
Inputs:
  now               = thời điểm hiện tại
  lowest_sent       = watermark gửi thành công thấp nhất cần xem xét
  min_time          = retention.min-time
  max_time          = retention.max-time

candidate = max(lowest_sent - min_time, now - max_time)
cutoff    = min(candidate, now - min_time)
          (có xét mốc 0 và kiểm tra options)

Truncate những records/segments đủ điều kiện cũ hơn cutoff.
```

**Đây là mô hình giải thích**, không phải API contract bất biến. Nó cho thấy:

- Khi remote chạy tốt, Agent có thể dọn theo **watermark đã gửi**, vẫn giữ khoảng đệm min-time.
- Khi remote không tiến, `now-max_time` đẩy cutoff tới phía trước, khiến dữ liệu chưa gửi quá cũ có thể bị loại.
- Không xóa dữ liệu còn quá gần hiện tại theo min-time.
- Truncation là một **đợt xử lý định kỳ trên WAL/checkpoints**, không phải xóa sample liên tục.

### 4.6. Khi có nhiều remote-write endpoints

Một Agent có thể gửi tới hai receivers. Trong các triển khai WAL remote-write, việc tính mốc truncation có cân nhắc **tiến độ gửi ở các destinations** theo cơ chế sử dụng watermark phù hợp.

Ví dụ receiver A khỏe, B mất kết nối: bạn không thể suy “A đã nhận hết thì WAL được xóa an toàn cho B”. Tuy nhiên `max-time` vẫn cho phép chặn việc giữ dữ liệu vô hạn nếu B bị lỗi kéo dài.

**Phải test trên version đang dùng:** cách watermarks và các thay đổi khi thêm/xóa remote-write entry có thể ảnh hưởng dữ liệu còn lại. Nếu B là hệ thống bắt buộc nhận đủ mọi mẫu, cần có RPO riêng cho B; nếu B là phụ, đừng để B làm ngừng toàn bộ năng lực vận hành mà không giám sát.

### 4.7. Ví dụ cấu hình Agent muốn kéo dài cửa sổ giữ

```bash
# Ví dụ lab: KHÔNG cam kết chịu outage 8 giờ không mất data.
prometheus \
  --agent \
  --config.file=/etc/prometheus/agent.yml \
  --storage.agent.path=/var/lib/prometheus-agent \
  --storage.agent.retention.min-time=5m \
  --storage.agent.retention.max-time=8h \
  --web.listen-address=:9095
```

Khi tăng `max-time`, phải đồng thời:

- Cấp **persistent disk** đủ cho mức ingest, WAL metadata và checkpoints.
- Bảo đảm không có `sample_age_limit` hoặc chính sách receiver làm drop data cũ hơn mức muốn giữ.
- Tính **khả năng gửi bù** sau phục hồi mạng.
- Theo dõi backup disk risk và quyền khôi phục WAL khi restart.
- Kiểm thử recovery end-to-end bằng receiver có thể query những samples cũ.

Không thể đặt một con số lớn rồi coi bài toán hoàn tất.

## 5. Điều gì xảy ra trong mất kết nối ngắn và dài?

### 5.1. Timeline outage 20 phút

```text
08:00       Mạng và receiver bình thường, Agent gửi đều.
09:00       Mất kết nối tới receiver.
09:00–09:20 Agent vẫn scrape, append samples vào WAL.
09:20       Receiver trở lại, queue tiếp tục retry/gửi.
09:30       Giả sử send throughput đủ lớn, backlog được xử lý.
09:35       Kiểm tra remote query cho cả mẫu trong đoạn outage.
```

Nếu mọi điều kiện đều thuận lợi — WAL còn dữ liệu, đĩa đủ, các lỗi có thể retry, receiver chấp nhận timestamps và năng lực gửi bù đủ — dữ liệu có thể **được chuyển lại sau gián đoạn ngắn**. Tuy nhiên phải đối chiếu **từng khoảng timestamp** ở receiver, không chỉ nhìn queue pending trở về 0.

### 5.2. Outage kéo dài vượt giới hạn lưu tạm

Giả sử max-time đang hiệu lực là 4 giờ và receiver bị cô lập từ 09:00 tới 17:00.

```text
09:00–13:00    Những mẫu đầu tiên già dần khi Agent vẫn scrape.
~13:00 trở đi Những samples cũ vượt ngưỡng tuổi max-time.
Các đợt truncate định kỳ: có thể loại mẫu cũ dù chưa gửi.
17:00         Mạng phục hồi, Agent còn một phần WAL gần đây.
Sau 17:00     Chỉ dữ liệu còn giữ hợp lệ mới có thể được gửi bù.
```

Không có một “mốc phút chính xác” có thể khẳng định mất sample vì truncation theo đợt và phụ thuộc time/watermark. **Nhưng chắc chắn không được hứa phục hồi toàn bộ 8 giờ** chỉ bằng một Agent WAL max-time 4h.

### 5.3. Các pha outage theo lớp

| Pha | Scrape | WAL | Queue | Remote query |
|---|---|---|---|---|
| Bình thường | Tiếp tục | Ghi và dọn định kỳ | Gửi đều | Có data mới |
| Mất mạng vài phút | Có thể tiếp tục | Tăng dần | Retries/pending tăng | Không có samples mới |
| Mất mạng kéo dài | Có thể tiếp tục nếu disk/CPU còn | Tuổi dữ liệu tăng; bắt đầu truncation theo max-time | Blocked reader/backlog | Có gap kéo dài |
| Đĩa đầy trước thời hạn | Ingestion có thể lỗi | Không append được | Có thể không tiến | Mất data kể cả outage chưa dài |
| Mạng trở lại, receiver đủ nhanh | Có | WAL vừa ingest vừa được reader gửi bù | Backlog giảm | Dữ liệu cũ có thể đến sau |
| Mạng trở lại, receiver vẫn chậm | Có | Backlog giữ lâu, nguy cơ quá retention | Pending vẫn tăng | Gap có thể tiếp tục |
| WAL cũ đã bị truncate | Có | Samples cũ không còn | Không thể gửi phần đã mất | Lịch sử không tự đầy lại |

### 5.4. Các khoảng trống không thể “tự vá” chỉ vì mạng hồi phục

Nếu samples đã bị checkpoint/truncate và không còn nguồn nào lưu lại, Agent **không thể phát lại** chúng. Receiver có thể giữ timestamps của những samples đã nhận và tiếp tục nhận samples mới, nhưng khoảng giữa **vẫn rỗng**.

Các cơ chế bổ sung nếu cần lịch sử liên tục:

- HA Agents **độc lập** gửi cả hai replicas với dedup ở backend.
- Một phương án **spool/queue có cam kết lưu** hoặc pipeline khác được thiết kế riêng cho RPO dài.
- Receiver/storage có khả năng backfill từ **nguồn còn dữ liệu** (nếu có và phương pháp được hỗ trợ).
- Giám sát và giảm MTTR khi mất mạng, tránh vượt cửa sổ lưu tạm.

Đừng quảng cáo “WAL = backup”. WAL là buffer kỹ thuật của collector.

### 5.5. Restart và Pod reschedule trong lúc outage

Giả sử WAL vẫn còn samples chưa gửi:

- Agent restart **trên cùng persistent volume** có thể replay WAL và tiếp tục gửi theo cơ chế hỗ trợ.
- Pod bị xóa rồi tạo mới với `emptyDir` hoặc filesystem không bền: WAL có thể bị mất, backlog không thể phục hồi.
- Hai writers cùng mở `storage.agent.path` là rủi ro độc lập với network outage; không cố tắt lockfile.
- WAL corrupt, filesystem I/O errors, disk full hoặc unclean failover đều có thể gây mất mẫu.

Vì vậy mức RPO phải tính cả **failure của collector/volume**, không chỉ thời lượng đứt mạng.

## 6. Dự toán dung lượng WAL và thời gian có thể chịu outage

### 6.1. Công thức ước lượng số samples cần lưu tạm

Đặt:

```text
r = tốc độ ingest samples/s vào Agent WAL
T = thời gian cần giữ dữ liệu chưa gửi, tính giây
S = bytes/sample WAL hiệu dụng đo thực tế
M = metadata, series churn, segments, checkpoints, filesystem overhead

Disk_required ≈ r × T × S + M
```

**S không phải 1–2 bytes/sample của Prometheus TSDB blocks nén**. Agent WAL có format và chu kỳ lưu khác; sample, series refs, labels, histograms, compression và churn làm bytes/sample khác nhau nhiều. Cần đo **dung lượng WAL thực qua nhiều cửa sổ** để ước tính S, không lấy 1–2 B của persistent TSDB block làm cam kết.

### 6.2. Ví dụ 20.000 samples/s, cần giữ tạm bốn giờ

Giả sử (chỉ minh họa):

```text
r = 20,000 samples/s
T = 4h = 14,400s
S = 30 bytes/sample WAL hiệu dụng (giả định sau đo)

Samples pending ≈ 20,000 × 14,400 = 288,000,000
WAL bytes       ≈ 288,000,000 × 30 = 8,640,000,000 B
                ≈ 8.64 GB decimal ≈ 8.05 GiB
```

**8.05 GiB không phải yêu cầu cấp volume đủ!** Cần buffer cho:

- WAL segmentation/checkpoint duplication tạm khi truncation.
- Labels và series churn bùng nổ.
- Metadata, histograms, exemplars nếu dùng.
- Filesystem metadata, logs và các files khác cùng mountpoint.
- Phần cao hơn `S` khi workloads thay đổi.
- Thời gian thực tế để gửi bù vượt thời lượng outage.

Nếu deploy trên PVC 10 GiB chỉ vì con số này, Agent rất dễ bị đầy trước khi mạng phục hồi.

### 6.3. Tác động của scrape interval và cardinality

Giả sử có 300.000 active series, mọi series trả một sample mỗi 15s:

```text
300,000 series / 15s = ~20,000 samples/s
```

Nhưng đo thực tế có thể khác vì:

- Nhiều targets dùng scrape interval khác nhau.
- Metrics chỉ tồn tại theo trạng thái; một số series churn rất nhanh.
- `metric_relabel_configs` đã bỏ samples **trước khi Agent WAL append**.
- Remote `write_relabel_configs` bỏ samples **sau Agent WAL**, không giảm số samples WAL phải ghi.
- Native histograms có kích cỡ khác float samples.
- Khi exporter thêm nhãn high-cardinality như `request_id` hoặc `pod_uid`, số references/series metadata tăng.

Vì thế `sum(scrape_samples_post_metric_relabeling) / scrape_interval` chỉ là một cách gần đúng tùy nhãn/tập targets; nên đo số samples được append ở chính Agent nếu metric có sẵn và đối chiếu remote samples-in rate.

### 6.4. WAL compression có giúp không?

`--storage.agent.wal-compression=true` là mặc định trong CLI mới được kiểm tra. Compression có thể giảm on-disk bytes, đổi lại thêm CPU và hiệu quả phụ thuộc loại dữ liệu.

Ví dụ có thể:

```bash
prometheus \
  --agent \
  --storage.agent.path=/var/lib/prometheus-agent \
  --storage.agent.wal-compression=true \
  --config.file=/etc/prometheus/agent.yml
```

Không xem compression là bảo đảm WAL luôn dùng ≤ một phần cố định của raw data. Cần đo băng thông ghi, CPU, disk bytes và tốc độ WAL replay trên phiên bản thật.

### 6.5. Dung lượng cần dự phòng khi nâng max-time

Nếu cùng ingest rate và bytes/sample, tăng `max-time` từ 4h lên 8h có thể làm **data working set liên quan outage tăng gần gấp đôi** khi receiver down lâu. Nhưng tăng max-time **không tăng khả năng receiver gửi bù**, cũng không khiến receiver chấp nhận timestamps cũ.

**Ba ngân sách khác nhau**:

| Ngân sách | Cần đo | Nếu không đủ |
|---|---|---|
| **WAL disk** | Samples/s, bytes/sample, retention horizon, checkpoint overhead | Disk full, append lỗi, mất backlog. |
| **Remote send throughput** | Samples/s gửi thành công bền vững khi có backlog | Backlog không giảm, mẫu cũ quá tuổi. |
| **Remote receiver acceptance** | Time range được nhận, rate limit, auth, quota, series labels | Samples bị reject, dù WAL còn và mạng đã hồi phục. |

### 6.6. Tính thời gian bắt kịp backlog

Giả sử:

```text
r_in   = 10,000 samples/s (Agent vẫn scrape)
T_down = 90m = 5,400s
B      = r_in × T_down = 54,000,000 samples chưa gửi
r_out  = 25,000 samples/s (receiver nhận thành công sau khi mạng hồi)
Net drain capacity = r_out - r_in = 15,000 samples/s

T_catchup ≈ B / (r_out - r_in)
          = 54,000,000 / 15,000
          = 3,600s = 1h
```

Điều kiện:

- `r_out` là **throughput thực thành công**, không phải `max_samples_per_send × max_shards` lý thuyết.
- `r_out > r_in`; nếu `r_out ≤ r_in`, backlog **không giảm** trong mô hình bền vững.
- Không có drop/retry bất thường hay thay đổi tốc độ nguồn.
- Các mẫu vẫn tồn tại và backend chấp nhận timestamps.

Tổng quá trình từ lúc outage bắt đầu đến khi backlog hết trong ví dụ là khoảng 2,5h; điều này không tự bảo đảm không mất mẫu — cần xét retention/truncation theo version và sức khỏe disk.

### 6.7. Khi receiver chỉ nhanh hơn nguồn một chút

Giữ `B = 54 triệu samples`, nhưng receiver chỉ gửi được 12.000/s:

```text
Net drain = 12,000 - 10,000 = 2,000 samples/s
T_catchup ≈ 54,000,000 / 2,000 = 27,000s ≈ 7.5h
```

Backlog ban đầu 90 phút có thể mất hơn bảy giờ để dọn. **Trong thời gian đó các mẫu chưa gửi vẫn già đi**, nên một Agent có max-time 4h có nguy cơ dọn samples chưa gửi hoặc trải qua nhiều đợt truncation trước khi theo kịp.

Do đó capacity cần kiểm tra **thời gian outage + tốc độ drain**, không chỉ “WAL giữ được 4h thì đứt 90m an toàn”.

### 6.8. Bảng kịch bản nhanh

| `r_in` | `T_down` | Backlog `B` | `r_out` khi hồi phục | Drain lý thuyết |
|---:|---:|---:|---:|---:|
| 5.000/s | 30m | 9 triệu | 15.000/s | 15 phút |
| 10.000/s | 90m | 54 triệu | 25.000/s | 60 phút |
| 10.000/s | 90m | 54 triệu | 12.000/s | 450 phút (7,5h) |
| 10.000/s | 90m | 54 triệu | 10.000/s | Không thể rút backlog |
| 10.000/s | 90m | 54 triệu | 8.000/s | Backlog tiếp tục tăng |

Các con số **không bao gồm retry delays và truncate/drop**, nên dùng để **lập kế hoạch**, không làm bằng chứng không mất dữ liệu.

## 7. Remote-write shards và RAM queue: không biến queue thành disk WAL

### 7.1. Queue là gì?

Mỗi remote-write destination có một queue manager với nhiều **shards**. Mỗi shard có bộ đệm RAM và gửi batches qua HTTP. Tốc độ xử lý phụ thuộc số shards, kích thước batch, latencies, receiver quota và các yêu cầu bảo toàn thứ tự samples trong mỗi series.

```text
Agent WAL
    │
    ▼
WAL reader
    │
    ├── shard 0: [RAM queue] → batches → receiver
    ├── shard 1: [RAM queue] → batches → receiver
    ├── shard 2: [RAM queue] → batches → receiver
    └── ... tùy tải và max_shards
```

Khi queue đầy, reader **không thể tiếp tục nạp** tất cả samples từ WAL; WAL vẫn có samples chưa gửi cho tới khi retention hoặc disk giới hạn.

### 7.2. Các tham số quan trọng

| `queue_config` | Tác động | Cần cảnh giác |
|---|---|---|
| `min_shards` | Số shard tối thiểu | Quá nhiều có thể tạo overhead không cần. |
| `max_shards` | Trần parallelism | Tăng có thể đẩy receiver quá quota, tăng RAM và retry storm. |
| `capacity` | Samples trong RAM mỗi shard trước khi reader block | Không phải dung lượng lưu outage nhiều giờ. |
| `max_samples_per_send` | Số samples tối đa trong một batch request | Batch lớn có thể tăng throughput nhưng tăng latency/memory hoặc bị reject. |
| `batch_send_deadline` | Mức chờ gửi batch chưa đầy | Tối ưu hiệu quả batch và delay. |
| `min_backoff` / `max_backoff` | Khoảng retry có exponential backoff | Không giải quyết credential sai hoặc receiver từ chối vĩnh viễn. |
| `retry_on_http_429` | Thử lại HTTP 429 khi cấu hình hỗ trợ | Theo config hiện hành là experimental, mặc định false; không bỏ qua quy tắc rate-limit/backoff. |
| `sample_age_limit` | **Drop samples quá tuổi** ngay ở queue khi cài | Có thể làm mất dữ liệu **trước Agent WAL max-time**. |

### 7.3. `sample_age_limit` là một nguồn mất mẫu riêng

Theo tài liệu Prometheus configuration:

```yaml
remote_write:
  - name: central
    url: https://metrics.example.invalid/api/v1/write
    queue_config:
      sample_age_limit: 1h
```

Đây là **phản ví dụ nếu bạn cần gửi lại outage dài 90 phút**. Dù Agent WAL còn giữ mẫu cũ, queue **không gửi samples quá 1 giờ tuổi** theo policy đã đặt. Giá trị mặc định `0s` (không áp giới hạn tuổi ở queue) trên phiên bản được tài liệu mô tả.

**Kết luận:** khi phân tích “WAL có đủ nhưng remote vẫn thiếu data”, phải kiểm tra **cả Agent WAL retention và queue `sample_age_limit`**; còn có thể có receiver retention/too-old rejects.

### 7.4. HTTP status và tính retryable

- HTTP 5xx/network error thường là tình huống có thể retry theo chính sách remote writer, nhưng cần xem code path/version.
- HTTP **429 rate limit** không chắc được retry nếu `retry_on_http_429=false` (mặc định trong tài liệu đã kiểm tra).
- HTTP **401/403** do auth không hợp lệ: tăng shards không sửa được; cần sửa credentials/permission.
- HTTP **400** vì label format, samples quá cũ hoặc out-of-order: có thể là lỗi không thể sửa bằng retry.
- Receiver có thể trả partial acceptance/validation details theo protocol v1/v2: cần xem metrics/logs và khả năng chấp nhận thực tế.

Không kết luận “mọi HTTP lỗi đều ở WAL nên cuối cùng sẽ gửi được”. Một số failures được **loại bỏ hoặc không retry**, và ngay cả retryable error cũng bị giới hạn bởi disk/time/delivery windows.

### 7.5. Khi nào nên tăng shards?

Chỉ cân nhắc tăng `max_shards` khi:

1. Receiver đủ khả năng nhận thêm parallel requests.
2. Queue backlog tăng vì throughput sender thấp, không phải network hoàn toàn down.
3. Sender CPU/RAM và network còn dư.
4. Có số liệu theo dõi desired/current shards và request latency.
5. Không có lỗi 429/503 do receiver quá tải đang tăng.

Nếu receiver bị quota 10000 samples/s mà nguồn tạo 15000/s, tăng parallelism có thể chỉ gây **nhiều 429 hơn**, không làm net throughput vượt quota.

### 7.6. Ước lượng RAM queue và giới hạn tăng cấu hình

Một trực giác:

```text
max_shards=50
capacity=10,000
max_samples_per_send=2,000
50 × (10,000 + 2,000) = 600,000 sample slots/queues+batch
```

Đây **không phải phép đo bytes RAM**, vì một slot không chỉ có một số float; memory còn chứa series labels cache, objects, metadata và overhead Go runtime. Nhưng nó cho thấy tăng cả shards và capacity **nhân nhau** và có thể ăn rất nhiều RAM.

Trong tình huống outage kéo dài, **persistent WAL** mới là lớp tạm giữ chính; không dùng RAM queue nhiều triệu samples để thay thế WAL.

## 8. Persistent volume, giới hạn đĩa và bảo toàn WAL khi restart

### 8.1. Vì sao Agent cần persistent storage?

Không có TSDB blocks không có nghĩa Agent không cần đĩa. Agent append samples vào WAL và dùng nó để phục hồi sau crash, giữ backlog trong outage. Với dữ liệu cần RPO thấp, WAL directory phải tồn tại sau khi container/Pod được thay thế theo mô hình đã chọn.

Ví dụ:

```text
VM/Node A
  /var/lib/prometheus-agent/ → filesystem local phù hợp, một Agent writer

Container
  /data-agent/               → volume persistent

Kubernetes
  Pod agent-0                → PVC riêng của agent-0
  Pod agent-1                → PVC riêng của agent-1
```

Nếu đặt `--storage.agent.path` dưới `emptyDir`, WAL tồn tại khi container **restart bên trong cùng Pod** tùy vòng đời, nhưng Pod bị xóa/recreated sẽ làm dữ liệu `emptyDir` mất. Nếu chỉ dùng container writable layer, việc recreate container có thể mất WAL. Không quảng cáo kiểu triển khai này như spool bền vững.

### 8.2. Filesystem local và mô hình một writer

Đường ghi WAL đòi hỏi filesystem semantics thích hợp, disk I/O và bảo vệ **một writer cho một directory**. Không dùng NFS/EFS hoặc filesystem chia sẻ không được hỗ trợ làm nơi chứa local WAL với kỳ vọng database consistency/throughput. Nếu dùng network-attached **block volume** được format ext4/XFS và mount theo chế độ một writer, cần xác minh driver/durability/fencing.

Với HA, đừng để hai Agent cùng trỏ tới một PVC RWX rồi tắt `--storage.agent.no-lockfile`. Đó không phải chia tải hay replication.

### 8.3. Theo dõi filesystem thật, không chỉ retention flag

```bash
# Các lệnh quan sát chỉ đọc trong lab/host đã được ủy quyền.
findmnt -T /var/lib/prometheus-agent
df -h /var/lib/prometheus-agent
df -i /var/lib/prometheus-agent
du -sh /var/lib/prometheus-agent
```

Nếu Agent chạy container, path `/var/lib/prometheus-agent` bên trong container có thể ánh xạ tới host mountpoint khác. Đo đúng filesystem thực và dung lượng còn trống ở tầng được quản lý.

Đặc biệt theo dõi **free bytes và free inodes**, không chỉ quota PVC. WAL/checkpoints có thể tạo nhiều tệp và chiếm chỗ tạm trong chu kỳ cleanup.

### 8.4. Disk full gây vấn đề trước khi đến `max-time`

Khi ổ đầy:

- WAL append có thể lỗi, dẫn tới mất dữ liệu ingest mới hoặc các lỗi vận hành.
- Agent có thể crash/unready; scraping không còn bình thường.
- Remote queue không thể nhận samples chưa bao giờ được lưu thành công.
- Restart vào cùng volume đầy có thể không sửa được gì.
- Truncation có thể cần I/O/temporary space và không tự sửa ngay lập tức mọi tình huống.

**Không tăng max-time khi volume đã gần đầy**. Trước hết cần mở rộng storage, giảm cardinality ở nguồn/một cách có chủ đích và chẩn đoán vì sao backlog tăng.

### 8.5. Thay đổi `max-time` không tự tạo lại samples đã mất

Giả sử Agent đã truncate samples cũ hơn 4 giờ trong một đợt outage. Sau đó bạn tăng `max-time=24h`; data đã mất không hồi sinh.

Policy mới chỉ có ý nghĩa với những data **còn hiện diện** và các samples tương lai. Nếu cần backfill, phải có nguồn độc lập chứa lịch sử (server TSDB, backend khác, log data và một đường backfill được hỗ trợ).

### 8.6. Snapshot volume không thay thế backfill pipeline

Một filesystem snapshot của Agent WAL có thể hữu ích trong quy trình khôi phục kỹ thuật nếu được tạo nhất quán và test replay, nhưng:

- WAL không phải storage/query format để đáp ứng yêu cầu lịch sử nhiều ngày.
- Bản snapshot chứa **một trạng thái queue/WAL tại một mốc**, không hứa có mọi samples đã được gửi hoặc chưa gửi ở những mốc khác.
- Restore một WAL snapshot cũ vào Agent đang hoạt động có nguy cơ duplicate/out-of-order hoặc replay sai; không làm trực tiếp trên production.
- Nếu remote receiver không nhận old samples, việc giữ được WAL trên backup cũng không chắc giúp backfill.

Luôn xác định RPO và quy trình restore receiver-side, không đồng nhất WAL copy với backup metric history.

## 9. Giám sát tình trạng Agent và remote-write backlog

### 9.1. Quy tắc: Agent không tự tính PromQL

Ví dụ PromQL trong phần này **không chạy trên API query của Agent**. Chúng phải được evaluate bởi:

1. Một Prometheus server/monitor độc lập scrape `/metrics` của Agent.
2. Remote backend hỗ trợ PromQL đã nhận **metrics tự giám sát Agent**.
3. Một hệ thống rule evaluator tương thích với các series đó.

Nếu chỉ chọn (2) và đường remote_write bị đứt, chính các metrics cho biết “Agent không gửi được” cũng **bị kẹt trong WAL**. Do đó monitoring **out-of-band** ở edge/region khác hoặc một probe ngoài đường gửi rất quan trọng.

### 9.2. Self-scrape không đồng nghĩa có alert

Có thể thêm job tự scrape:

```yaml
scrape_configs:
  - job_name: agent-self
    static_configs:
      - targets:
          - localhost:9095
```

Khi Agent tự scrape `/metrics`, các self-metrics cũng trở thành samples đưa vào Agent WAL và có thể được remote_write. Nhưng:

- Agent vẫn **không chạy alerting rules**.
- Khi remote link down, các self-metrics có thể không cập nhật ở backend.
- Phải chắc `--web.listen-address=:9095` như config ví dụ; trên môi trường thật port có thể khác.
- Một dashboard remote “không có samples mới” không đủ để xác định Agent down hay network down; cần thêm reachability probe/đường quan sát độc lập.

### 9.3. Các metric chính nên tìm trên Agent `/metrics`

Những metrics remote write thường gặp trong Prometheus version mới:

```promql
# Số samples đang chờ trong queue shards.
prometheus_remote_storage_samples_pending

# Số samples gửi thành công tới remote, theo destination.
rate(prometheus_remote_storage_samples_total[5m])

# Số samples failed (non-recoverable), retried (recoverable), dropped.
rate(prometheus_remote_storage_samples_failed_total[5m])
rate(prometheus_remote_storage_samples_retried_total[5m])
rate(prometheus_remote_storage_samples_dropped_total[5m])

# Latest sample timestamp được queue nhận và latest sent timestamp:
prometheus_remote_storage_queue_highest_timestamp_seconds
prometheus_remote_storage_queue_highest_sent_timestamp_seconds

# Đếm shards sử dụng và số desired shards.
prometheus_remote_storage_shards
prometheus_remote_storage_shards_desired

# Bytes đã gửi sau compression.
rate(prometheus_remote_storage_bytes_total[5m])
```

**Cảnh báo về tên metric và labels:** Tên/labels có thể khác giữa phiên bản; một số versions có tên `retried_samples_total` hoặc tổ chức remote metrics khác. Đọc chính `/metrics` của binary đang chạy và labels như `remote_name`, `url` (nếu có), **không sao chép query mà không kiểm chứng**.

### 9.4. Delay tính từ timestamp gửi thành công cuối

```promql
time()
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
  remote_name="central"
}
```

Nếu result `600`, sample cuối cùng được gửi có timestamp cách evaluation khoảng **600 giây**, với điều kiện metric có ý nghĩa và >0.

**Các trường hợp gây hiểu nhầm:**

- Ở startup, timestamp có thể bằng `0` vì chưa gửi sample → `time()-0` là số rất lớn; cần guard/cùng xem pending/uptime.
- Nếu filter chỉ giữ metric emit mỗi vài giờ, tuổi gửi cao có thể **bình thường**.
- Đây là thời điểm **sample timestamp**, không nhất thiết là thời điểm network acknowledgment.
- Nếu người giám sát chỉ query backend remote, dữ liệu của chính metric này có thể đã **stale** khi link down.

### 9.5. Khoảng chênh giữa timestamp mới nhất đã queue và đã gửi

```promql
prometheus_remote_storage_queue_highest_timestamp_seconds{
  remote_name="central"
}
-
prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
  remote_name="central"
}
```

Nếu hai metrics tồn tại và >0, hiệu số lớn tăng theo thời gian là dấu hiệu **queue không bắt kịp dữ liệu mới được đưa vào**. Nó không nhất thiết bằng chính xác “số giây sẽ mất”, vì queue backlog phụ thuộc thứ tự, shard assignment, lọc theo metric và watermark.

### 9.6. Đọc từng metric theo đúng đơn vị

| Metric | Loại | Unit | Kết luận hợp lệ |
|---|---|---|---|
| `...samples_pending` | Gauge | Samples | Có bao nhiêu samples đang pending trong queue shards. |
| `...samples_total` | Counter | Samples | Đã gửi thành công lũy kế; lấy `rate` mới là samples/s. |
| `...samples_failed_total` | Counter | Samples | Các samples lỗi không thể retry; cần điều tra data loss. |
| `...samples_retried_total` | Counter | Samples | Có retry, cần xem duration và trend. |
| `...samples_dropped_total` | Counter | Samples | Drop theo reason; có thể intentional relabel hoặc loss. |
| `...queue_highest_sent_timestamp_seconds` | Gauge | Unix seconds | Mốc sample mới nhất đã gửi (không phải duration). |
| `...shards_desired` | Gauge | Count | Parallelism được queue manager muốn sử dụng. |
| `...bytes_total` | Counter | Bytes | Bytes wire đã gửi; lấy rate cho bytes/s. |

Nếu monitor dự báo WAL sắp quá tuổi dựa **chỉ trên `samples_pending`**, có thể bỏ qua lượng mẫu vẫn nằm trong WAL chưa được nạp vào RAM queue. Kết hợp **timestamp lag, WAL/disk usage và queue state**.

### 9.7. Kiểm tra scrape health của Agent

`up{job="node"}` là metric do Prometheus tạo trong quá trình scrape targets. Nếu Agent vẫn scrape node khi central down, sample `up=1` có thể tồn tại trong WAL nhưng chưa tới remote.

Một Prometheus observer tại edge có thể scrape `/metrics` Agent để biết **Agent process up**; điều đó vẫn không khẳng định mọi target scrape thành công hoặc remote accepted.

Để phát hiện lỗi đầy đủ, cần ít nhất ba layers:

- **Scrape success:** target health / scrape metrics.
- **Agent storage health:** writable WAL path, free disk/inodes, no errors.
- **Remote delivery health:** pending, lag, failed/dropped/retried, receiver query freshness.

### 9.8. Theo dõi disk qua host metrics

Ví dụ Node Exporter trên **host** có volume Agent mount tại `/var/lib/prometheus-agent`:

```promql
node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus-agent"}
/
node_filesystem_size_bytes{mountpoint="/var/lib/prometheus-agent"}
```

Đây chỉ đúng nếu **mountpoint label thật** là đường dẫn nêu. Trên Kubernetes volume được mount vào Pod `/var/lib/prometheus-agent` nhưng host có mountpoint khác; kiểm tra metrics kubelet/PVC hoặc map path thật, tránh query rỗng rồi hiểu đĩa còn khỏe.

Một Agent không nhất thiết xuất metric WAL bytes với tên cố định ở mọi bản. Khi không có metric volume rõ, dùng Node Exporter/kubelet và log-based monitoring; một phép đo có chứng cứ tốt hơn việc **bịa metric name**.

### 9.9. Bảng dashboard tối thiểu

| Panel | Query/data source | Điều cần nhìn |
|---|---|---|
| Last successfully sent sample age | `time()-...queue_highest_sent_timestamp_seconds` | Đường gửi đang trễ bao lâu? |
| Queue input-to-output lag | Latest enqueued − latest sent | Lag có tăng liên tục không? |
| Samples pending | `prometheus_remote_storage_samples_pending` | Receiver có chậm/tắc? |
| Failed / retried / dropped by reason | Counter rates | Lỗi không retry, retryable, intentional drop? |
| Agent WAL filesystem free | Node/PVC metrics | Đĩa có đầy trước max-time không? |
| Agent process/target health | Observer scrape `/metrics`, target state | Có còn scrape được không? |
| Receiver accepted sample rate | Remote backend metrics/query | Receiver thật sự nhận bao nhiêu? |
| Remote last-series freshness | PromQL từ remote backend | Có gap cho series quan trọng không? |

Trong production nên đặt alerts ở **hệ thống quan sát được Agent ngay cả khi remote link đứt**. Nếu không thể có đường độc lập, ít nhất dùng dead-man switch/blackbox observation và phân loại rõ giới hạn phát hiện.

## 10. Thiết kế cảnh báo sớm trước khi mất data

### 10.1. Cảnh báo phải có nơi evaluate thực sự

Không đặt alerting rules bên trong Agent với kỳ vọng Agent sẽ evaluate chúng. Những rules dưới đây dành cho **Prometheus server hoặc backend rule evaluator** đang nhận được metrics tự giám sát qua một đường hoạt động.

Ví dụ:

```yaml
groups:
  - name: agent-remote-write-health
    interval: 1m
    rules:
      - alert: AgentRemoteWriteQueueBacklog
        expr: |
          prometheus_remote_storage_samples_pending{
            remote_name="central"
          } > 100000
        for: 10m
        labels:
          severity: warning
        annotations:
          summary: "Agent remote-write queue đang tồn đọng lâu"
          description: "Xem sample lag, failed/retried và WAL disk; ngưỡng chỉ là ví dụ."

      - alert: AgentRemoteWriteFailedSamples
        expr: |
          increase(
            prometheus_remote_storage_samples_failed_total{
              remote_name="central"
            }[10m]
          ) > 0
        for: 1m
        labels:
          severity: critical
        annotations:
          summary: "Có remote-write samples lỗi không retry được"
          description: "Kiểm tra receiver rejection/auth/schema/too-old samples."
```

Các ngưỡng 100.000 samples và 10 phút **chỉ là minh họa**. Với Agent ingest 500.000 samples/s, 100.000 pending có thể rất bình thường; với Agent ingest 100/s, con số này rất đáng lo. Ưu tiên alert theo **timestamp lag, thay đổi backlog và thời gian đến giới hạn retention**.

### 10.2. Cảnh báo tuổi sample cuối đã gửi

```yaml
- alert: AgentRemoteWriteNoRecentSamples
  expr: |
    (
      time()
      -
      prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
        remote_name="central"
      }
    ) > 600
    and
    prometheus_remote_storage_queue_highest_sent_timestamp_seconds{
      remote_name="central"
    } > 0
  for: 5m
  labels:
    severity: warning
  annotations:
    summary: "Đã hơn 10 phút chưa thấy sample mới được gửi"
```

Đây là **rule cần đánh giá ngữ cảnh**, không dùng nguyên xi khi Agent chỉ gửi metrics thưa hoặc data lọc theo lịch. Điều kiện `>0` giúp tránh trường hợp timestamp ban đầu bằng 0, nhưng nếu **chưa có sample nào được gửi kể từ startup**, rule trên sẽ không alert. Cần có **expected-activity** test hoặc bootstrap alert riêng cho tình huống đó.

Một thiết kế tốt so sánh latest sent với **latest enqueued** khi có dòng samples kỳ vọng, kèm probe Agent/remote endpoint để biết ai gặp sự cố.

### 10.3. Cảnh báo disk low

```yaml
- alert: AgentWALFilesystemLow
  expr: |
    (
      node_filesystem_avail_bytes{
        mountpoint="/var/lib/prometheus-agent"
      }
      /
      node_filesystem_size_bytes{
        mountpoint="/var/lib/prometheus-agent"
      }
    ) < 0.15
  for: 5m
  labels:
    severity: critical
  annotations:
    summary: "Ổ Agent WAL còn dưới 15% dung lượng khả dụng"
```

Rule đúng **chỉ khi mountpoint được xác minh**. Nên thêm ngưỡng absolute bytes và forecast sử dụng để không coi 15% của 1 TiB như 15% của 10 GiB. Trong trường hợp Agent đang down, observer vẫn nên đọc được Node/PVC filesystem metrics.

### 10.4. “Không có data” cũng phải là điều kiện được giám sát

Nếu rule chính:

```promql
rate(prometheus_remote_storage_samples_total[5m]) == 0
```

không có output khi **toàn bộ metrics sender đã stale**, alert có thể không kích hoạt. Không có phần tử vector khác giá trị `0`. Dùng **expected inventory** của Agent processes/targets ở observer để phát hiện missing-series, và kiểm tra **cả đường cảnh báo** (alert receiver, silences, dead-man).

### 10.5. Nên có ít nhất hai kênh tín hiệu

```text
Agent -- remote_write --> Central backend --> Alerts về remote lag
   │
   └--- probe/scrape ngoài băng ---> Edge/independent monitor
                                   → Alert Agent not reachable / no disk
```

Nếu chỉ có đường đầu tiên, khi mạng đứt Central mất cả **data ứng dụng** lẫn **data tự giám sát**. Một probe từ khu vực edge, kết nối quản trị độc lập hoặc Alertmanager đã thiết kế chống network partition có thể giúp giảm tình huống im lặng.

## 11. Runbook A: remote endpoint mất kết nối ngắn

### 11.1. Phân loại lỗi

Nhận diện qua ba nhóm quan sát:

- **Agent scrape vẫn chạy:** local self-metrics/logs và target state còn hợp lệ.
- **Remote send thất bại:** retries tăng, highest-sent timestamp đứng, queue tăng.
- **Disk vẫn đủ:** WAL có thể tiếp tục giữ samples; chưa mất khả năng append.

Không xem local `up{job="agent"}` ở receiver vẫn bằng 1 là bằng chứng link tốt, vì sample đó có thể là **giá trị lịch sử** trước khi remote link đứt.

### 11.2. Các bước xử lý an toàn

1. Xác nhận outage từ thời điểm nào, endpoint/tenant nào bị ảnh hưởng, các remote destinations khác có hoạt động không.
2. Kiểm tra Agent process/health và scrape targets từ **đường quan sát hoạt động**.
3. Xem remote-write queue pending, latest sent timestamp, retries, failed và dropped.
4. Xem đĩa WAL còn bao nhiêu bytes/inodes và tốc độ tăng.
5. Kiểm tra DNS, routing, TLS handshake, proxy, egress ACL, endpoint availability.
6. Nếu HTTP 429/503, phối hợp receiver capacity/rate limits thay vì chỉ tăng shards.
7. Không restart Agent liên tục; restart không chữa đường mạng và có thể làm replay/truncation phức tạp hơn.
8. Sau khi network hồi, theo dõi **drain throughput** và xác minh receiver nhận lại timestamps bị thiếu.
9. Ghi nhận RPO thực tế và thời điểm queue backlog về mức bình thường.

### 11.3. Khi không nên thay đổi retention ngay

Nếu outage dự kiến vài phút, disk còn nhiều và max-time hiệu lực đủ cho kế hoạch recovery, tăng retention ngẫu nhiên có thể không đem lại lợi ích. Quan trọng hơn là **đảm bảo queue có thể hồi phục và remote có đủ throughput**.

Thay đổi cấu hình trong lúc receiver down nên có mục tiêu rõ, kiểm tra compat và rollback. Các lần config reload/restart trong thời điểm nhạy cảm có thể làm kéo dài thời gian phục hồi.

## 12. Runbook B: mất kết nối kéo dài hoặc receiver phục hồi rất chậm

### 12.1. Ước lượng deadline trước nguy cơ mất data

Trong các giờ outage:

1. Xác định `max-time` và thời gian truncate **theo binary đang chạy**, không dựa vào kiến thức chung “Agent có 2/4 giờ”.
2. Xác định timestamp **mẫu cũ nhất chưa gửi**, nếu metric/checkpoint information cho phép; theo dõi latest-sent và nhận biết giới hạn.
3. Đo WAL disk usage, free space, growth rate.
4. Ước lượng lượng mẫu tồn `B` và net drain capacity khi receiver hồi phục.
5. Kiểm tra `sample_age_limit`, receiver too-old rejection và retention/quota phía đích.

Hai deadline thực tế:

```text
Deadline A: disk full hoặc crash → không append được sample mới.
Deadline B: cutoff do age retention → samples cũ bị truncate.

Sự cố xảy ra khi A hoặc B đến trước; có thể còn các giới hạn khác
như sample_age_limit/receiver reject.
```

### 12.2. Những việc có thể làm

- Ưu tiên khôi phục đường mạng và receiver ingestion.
- Nếu tăng disk an toàn, xem xét **mở rộng persistent volume trước khi full**.
- Nếu receiver sắp hồi phục nhưng throughput quá thấp, phối hợp tăng receiver capacity hợp lý hoặc sender shards khi có bằng chứng.
- Trong môi trường có policy rõ, giảm **ingestion mới không cần thiết** ở nguồn để giảm backlog; cần đánh giá hậu quả mất quan sát của từng metric.
- Có thể cân nhắc tăng `retention.max-time` trên version có hỗ trợ, **trước khi samples cũ bị loại**, đồng thời tăng disk và chấp nhận rủi ro WAL/replay; không hứa đảm bảo 100%.
- Nếu gần giới hạn không thể cứu, thông báo **khả năng mất dữ liệu remote** sớm và ghi nhận timestamps/khoảng gaps.

### 12.3. Những việc không nên làm

- Không `rm -rf` WAL/checkpoints để “dọn đĩa tạm”.
- Không mount hai Agent vào cùng WAL dir nhằm có “backup”.
- Không tăng `max_shards` vô hạn khi receiver đang trả 429.
- Không thay đổi đồng thời remote protocol, credentials, filters, shard settings và Agent version giữa outage.
- Không coi một `sample_age_limit=1h` là cấu hình phù hợp cho mục tiêu gửi bù outage 8h.
- Không thông báo “không mất dữ liệu” chỉ vì Agent process còn Running.

### 12.4. Nếu mẫu đã bị truncate

Một khi WAL không còn những samples cần thiết, các hành động:

```text
restart Agent
increase max-time
increase queue capacity
reconnect network
```

**không thể tự khôi phục** các mẫu đã mất. Muốn backfill, phải có nguồn khác giữ chúng và receiver hỗ trợ ingest historical timestamps một cách đúng đắn; nếu không, chấp nhận gap và cập nhật SLO/data completeness.

### 12.5. Đánh giá khoảng mất dữ liệu sau khi khôi phục

Trên backend remote, xem:

- `count_over_time(up{job="node"}[...])`: số raw samples theo target/time range.
- `present_over_time(metric[...])`: có ít nhất một raw sample trong cửa sổ không?
- `absent_over_time(metric[...])`: vắng hoàn toàn trong một cửa sổ?
- Danh sách expected targets/metrics để không bỏ sót những series **biến mất hoàn toàn**.
- Samples count trước outage, trong outage và sau outage; so với **scrape interval kỳ vọng** có độ lệch do scrape failure/staleness.

Không dùng `up==0` trên backend remote để đại diện chính xác cho “receiver mất data”; khi remote link đứt, chính `up` cũng có thể **không có** tại các mốc đó.

## 13. Runbook C: Agent WAL đầy đĩa, restart loop hoặc corrupt WAL

### 13.1. Biểu hiện

Có thể thấy trong logs:

```text
no space left on device
cannot write WAL/checkpoint
failed to truncate WAL
WAL replay error
failed append
permission denied on agent storage directory
```

Đây là các chuỗi **minh họa kiểu lỗi**, không phải log line bắt buộc của một version.

### 13.2. Đường chẩn đoán

1. Xác định actual path `--storage.agent.path`, file ownership và volume mount; kiểm tra không bị rơi về container root.
2. Kiểm tra `df -h`, `df -i` và I/O errors bằng công cụ giám sát host.
3. Ghi nhận remote outage, pending backlog, thời điểm sent cuối, cấu hình retention.
4. Xem Agent đã bị restart loop hoặc còn đang replay WAL sau restart.
5. Xác minh chỉ **một Agent writer** đang mở directory (lockfile).
6. Nếu khả thi, mở rộng volume và sửa vấn đề backend/ingest để giảm backlog.
7. Không tùy tiện xóa WAL; nếu phục hồi đòi can thiệp phá dữ liệu, cần phê duyệt RPO mất mẫu và lưu bản sao phục vụ phân tích.
8. Khi chạy lại, kiểm chứng Agent health, remote queue, receiver query và khoảng thời gian mất mẫu.

### 13.3. Khi nên tránh restart

Một Agent đang hoạt động nhưng remote down có thể vẫn append WAL đúng. Restart nhiều lần chỉ vì backlog tăng:

- Không chữa được receiver DNS/auth/TLS.
- Có thể tăng CPU/disk I/O khi WAL replay.
- Có thể làm gián đoạn scrape tạm thời.
- Khi volume tạm, có thể mất toàn bộ WAL.

Chỉ restart khi có mục tiêu rõ (config/bug fix, recovery đã được duyệt) và đã xác định tình trạng storage.

### 13.4. Không tự phá lockfile

Nếu Agent mới báo data directory locked, đừng bật `--storage.agent.no-lockfile` để hai writers cùng mở WAL. Phải điều tra process cũ, bind mount/PVC mapping và fencing khi failover. Tránh biến một cơ chế bảo vệ dữ liệu thành corruption.

### 13.5. Phân biệt disk đầy với retention đã dọn dữ liệu

- **Disk full:** Agent không còn khả năng append/khởi động đúng.
- **Retention truncate:** Agent **có thể vẫn scrape bình thường** nhưng những samples chưa gửi đã già bị loại.

Không có thông báo disk full **không chứng minh** không mất mẫu do retention. Ngược lại, max-time lớn **không chứng minh** WAL sẽ không đầy.

## 14. Kubernetes và Docker: bảo toàn WAL trước Pod/container lifecycle

### 14.1. Kịch bản rất dễ mất dữ liệu

```text
Pod edge-agent-0:
   Agent WAL → emptyDir (không có PVC)

09:00 remote down, WAL bắt đầu tăng.
09:30 rolling update, Pod cũ bị xóa.
09:31 Pod mới được tạo với emptyDir mới.
09:31 WAL cũ không còn, dù outage mới chỉ 30 phút.
```

Trường hợp này mất backlog vì **lifecycle volume**, không phải vì `max-time`. Tăng retention lên 24h không giúp nếu WAL directory bị xóa mỗi lần deploy.

### 14.2. Kubernetes pod và PVC riêng

Một manifest minh họa (chưa đầy đủ để triển khai production):

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: edge-prometheus-agent
spec:
  serviceName: edge-prometheus-agent-headless
  replicas: 1
  selector:
    matchLabels:
      app: edge-prometheus-agent
  template:
    metadata:
      labels:
        app: edge-prometheus-agent
    spec:
      containers:
        - name: agent
          image: prom/prometheus:v3.11.0
          args:
            - "--agent"
            - "--config.file=/etc/prometheus/agent.yml"
            - "--storage.agent.path=/agent-wal"
            - "--storage.agent.retention.min-time=5m"
            - "--storage.agent.retention.max-time=8h"
            - "--web.listen-address=:9095"
          ports:
            - name: metrics
              containerPort: 9095
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: agent-wal
              mountPath: /agent-wal
      volumes:
        - name: config
          configMap:
            name: edge-agent-config
  volumeClaimTemplates:
    - metadata:
        name: agent-wal
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-block
        resources:
          requests:
            storage: 30Gi
```

Đây là **ví dụ cấu trúc**, giả định đã có ConfigMap, Headless Service, chính sách bảo mật, StorageClass block phù hợp, quyền scrape/secret, các selectors cần thiết, tài nguyên CPU/RAM và chiến lược pod placement. **Không cam kết PVC 30Gi đủ cho outage 8h**: phải tính samples/s × bytes/sample + overhead.

Image tag ví dụ cũng phải được thay bằng phiên bản đã phê duyệt và test; không copy tag cứng làm “latest production”.

### 14.3. Một Agent writer trên mỗi WAL directory

`ReadWriteOnce` (RWO) cho volume read-write trên một node và **không chắc ngăn hai Pods cùng node** mount một PVC. `ReadWriteOncePod` (RWOP) có ràng buộc single-Pod mạnh hơn khi CSI hỗ trợ. Nhưng cả hai đều **không thay thế** quy tắc **một writer cho một WAL directory**.

Nếu tạo hai replicas HA:

```text
agent-0 → PVC agent-wal-agent-0 → WAL A
agent-1 → PVC agent-wal-agent-1 → WAL B
```

Không:

```text
agent-0 ┐
        ├─> PVC shared RWX → cùng WAL path
agent-1 ┘
```

Một PVC RWX được mount thành công không làm Agent WAL trở thành clustered database.

### 14.4. DaemonSet so với StatefulSet

- **DaemonSet** thích hợp khi cần một collector trên mỗi node, nhưng `hostPath`/node-local data gắn với node cụ thể. Nếu node bị thay, WAL cũ trên node đó không tự theo Pod sang node khác. Cần thiết kế downtime/RPO tương ứng.
- **StatefulSet + volumeClaimTemplates** tạo danh tính/PVC ổn định theo ordinal, phù hợp một số Agent sharding/HA. Vẫn cần quản lý scheduling/fencing và capacity của volume.
- **Deployment + emptyDir** đơn giản nhưng Pod recreate có thể mất WAL đang pending; chỉ chấp nhận nếu RPO đã công nhận điều đó.

Không có controller nào tự biến Agent thành collector durable multi-region. Quyết định dựa trên topology targets, thời gian giữ và khả năng phục hồi volume.

### 14.5. Khi pod bị restart trong lúc remote down

Các phép kiểm tra:

1. Thư mục `--storage.agent.path` có còn cùng persistent volume sau restart không?
2. Agent replay WAL thành công, có logs corruption không?
3. Có chạy đồng thời hai writers trên cùng path không?
4. Queue metrics tiến lên sau khi recovery hay không?
5. Remote query có đủ samples của khoảng trước và sau restart không?

Một Pod “Running” là điều kiện cần nhưng không đủ để kết luận backlog đã được xử lý.

### 14.6. Docker Compose lưu WAL qua named volume

Ví dụ một Agent:

```yaml
services:
  edge-agent:
    image: prom/prometheus:v3.11.0
    command:
      - "--agent"
      - "--config.file=/etc/prometheus/agent.yml"
      - "--storage.agent.path=/agent-wal"
      - "--storage.agent.retention.max-time=8h"
      - "--web.listen-address=:9095"
    ports:
      - "9095:9095"
    volumes:
      - "./agent.yml:/etc/prometheus/agent.yml:ro"
      - "agent-wal-data:/agent-wal"
    restart: unless-stopped

volumes:
  agent-wal-data: {}
```

Cần xác minh named volume driver không phải network filesystem không được hỗ trợ và không có container khác đang ghi vào cùng mount. Trên một Docker host, host failure vẫn là một failure domain chung; named volume không tự là backup.

## 15. HA Agents, nhiều remote destinations và dedup

### 15.1. Hai Agents trên hai nodes cùng scrape

```mermaid
flowchart LR
  T["Targets ở edge"] --> A["Agent A: WAL A"]
  T --> B["Agent B: WAL B"]
  A -->|remote_write| C["Central backend"]
  B -->|remote_write| C
  C --> D["Query/ingestion HA dedup"]
```

HA Agents có thể giảm rủi ro mất data nếu một process/node/WAL bị lỗi, nhưng **cả hai** có thể bị ảnh hưởng nếu cùng phụ thuộc một network link duy nhất hoặc cùng sai cấu hình.

### 15.2. External labels để phân biệt replicas

```yaml
# Agent A
global:
  external_labels:
    cluster: edge-a
    replica: agent-a

# Agent B dùng bản config riêng:
# global.external_labels.replica: agent-b
```

Thêm `replica` giúp receiver/query layer biết có hai dòng metrics tương tự. **Không xóa `replica` bằng `labeldrop` và cho rằng đã dedup.**

Nếu receiver giữ cả hai streams mà query:

```promql
sum(rate(http_requests_total[5m]))
```

trên cả hai replicas, traffic có thể **bị đếm hai lần**. Cần cơ chế HA dedup ở receiver hoặc global query; các giải pháp có thể yêu cầu cặp nhãn `cluster/replica` khác nhau.

### 15.3. Hai remote endpoints và giới hạn giữ chung

Agent có:

```yaml
remote_write:
  - name: central_primary
    url: https://primary.example.invalid/api/v1/write
  - name: central_secondary
    url: https://secondary.example.invalid/api/v1/write
```

Một endpoint healthy, một endpoint down:

- Sender có **queue manager và retry riêng** cho từng endpoint.
- WAL là một nguồn local được đọc cho các remote destinations, không phải backup dài hạn độc lập cho mỗi receiver.
- Tiến độ giữ/dọn cần cân nhắc watermarks và `max-time`; endpoint down dài vẫn có thể mất samples của chính nó.
- Nếu chính sách gửi khác nhau qua `write_relabel_configs`, số mẫu kỳ vọng/lag khác nhau giữa endpoints.

Đừng nhìn thành công của primary rồi kết luận secondary đã nhận đủ dữ liệu.

### 15.4. Một endpoint không nhất thiết là failover của endpoint kia

Việc khai hai `remote_write` entries thường có nghĩa **gửi song song tới cả hai**, không phải cơ chế “chỉ gửi tới B khi A lỗi” tự động. Nếu cần active/passive failover, phải thiết kế ở tầng endpoint/router/receiver/agent config một cách rõ ràng và hiểu tác động của reload tới backlog.

### 15.5. Không xóa labels tạo tính duy nhất

`write_relabel_configs` có `labeldrop`, `labelkeep` và `replace`. Nếu chúng loại `cluster`, `replica`, `instance` hoặc tenant đúng lúc gửi, hai time series khác nhau có thể thành cùng identity và bị receiver reject duplicate/out-of-order samples. **Xóa nhãn không phải phép tổng hợp**. Nếu muốn có rollups, phải tính ở **backend/query/recording rules có khả năng đó** vì Agent không tự evaluate recording rules.

### 15.6. Một Agent có thể giảm chi phí so với server, nhưng không miễn phí

Agent loại bỏ local query/index và recording/alerting, có thể dùng ít tài nguyên hơn server. Tuy nhiên nó vẫn:

- Scrape targets và áp dụng relabeling.
- Ghi WAL, nén/replay, giữ series metadata.
- Dùng queue/shards, RAM và CPU để encode/compress requests.
- Tiêu thụ network và remote ingestion quota.
- Có nhu cầu persistent disk khi receiver outage.

Không dùng Agent mode như lý do để không đo CPU/memory/cardinality/storage.

## 16. RPO, RTO và SLO đường chuyển metrics

### 16.1. RPO và RTO khác nhau

- **RPO (Recovery Point Objective):** mức dữ liệu lịch sử được phép mất khi sự cố xảy ra. Ví dụ tối đa 5 phút samples.
- **RTO (Recovery Time Objective):** thời gian cần để dịch vụ quan sát khôi phục mức sử dụng chấp nhận được. Ví dụ dashboard có dữ liệu mới trong 10 phút.
- **Delivery delay SLO:** một metric từ edge mất tối đa bao lâu để có thể query tại trung tâm trong vận hành bình thường.
- **Data completeness SLO:** phần trăm số raw samples **đáng lẽ có** đã đến remote sau một khoảng settle time, ví dụ ≥99,9% sau 30 phút.

Agent `max-time=4h` không đồng nghĩa RPO=0 cho outage ≤4h và cũng không tự đặt RTO.

### 16.2. Xây một budget thực tế

Giả sử:

```text
Yêu cầu:       chịu outage mạng 2 giờ, RPO tối đa 5 phút
Ingest:        10,000 samples/s
Receiver:      có thể nhận 25,000 samples/s khi hồi phục
Agent WAL:     max-time dự kiến >2h, disk đủ
Queue:         không có sample_age_limit cắt mẫu sau 1h
Monitoring:    observer độc lập tại edge
```

Budget gồm:

1. **WAL storage đủ cho outage và recovery** theo data shape thực.
2. **Receiver send throughput có dư**, không bị 429/quota.
3. **Receiver chấp nhận sample timestamps cũ** sau outage.
4. **Chính sách retry** phân loại lỗi chính xác.
5. **Volume survival** khi Pod restart hoặc node failure.
6. **Kiểm chứng** bằng test outage/restore, không chỉ theo config.

Nếu một yếu tố không đạt, RPO vẫn có thể xấu hơn 5 phút dù `max-time` được đặt rất cao.

### 16.3. Mất 4 giờ dữ liệu ảnh hưởng SLO như thế nào?

Một remote SLO calculation có thể dùng:

```promql
sum(increase(http_requests_total{status=~"5.."}[30d]))
/
sum(increase(http_requests_total[30d]))
```

Nếu missing samples do remote outage, các phép extrapolation/`rate` có thể bỏ qua hoặc tính sai cho những khoảng không có data, dẫn tới **SLO sai**. Không tự coi request errors bằng 0 trong khoảng mất quan sát.

Chính sách phân tích SLO cần nêu rõ **missing-data treatment**: không đánh đồng missing với “healthy”; đánh dấu giai đoạn thiếu telemetry, có thể loại khỏi đánh giá hoặc xử lý theo quy định của đội SRE.

### 16.4. Tính completeness theo điều kiện phù hợp

Một cách gần đúng trong lab:

```text
Expected samples ≈ số series ổn định × số lần scrape dự kiến
Received samples = count_over_time trên receiver cho các series đó
Completeness ≈ received / expected
```

Điều kiện:

- Phải biết bộ series **expected** từ nguồn độc lập, không chỉ đếm series còn tồn tại ở remote.
- Một số metrics xuất hiện có điều kiện (sparse), không thể dự kiến một sample mỗi scrape.
- Thay đổi targets, relabeling, auto-scaling hoặc scrape failures phải được xử lý.
- HA duplicates phải được dedup trước khi tính completeness.
- Native histogram samples và exemplars có semantics khác float Counter.

Đây là **phương pháp khảo sát**, không phải query universal.

### 16.5. Các tiêu chuẩn bàn giao vận hành

Ghi rõ:

| Quyết định | Cần tài liệu hóa |
|---|---|
| Mục tiêu outage | Thời gian mất kết nối tối đa đã test, không chỉ max-time. |
| WAL volume | Capacity, free bytes/inodes thresholds, mức tăng peak. |
| Retry/queue | Receiver quotas, request rate, max shards, backoff, sample-age policy. |
| HA | Replica placement, WAL paths riêng, dedup, common failure domains. |
| Monitoring | Observer độc lập, nơi evaluate alerts, routing và dead-man. |
| RPO/RTO | Khoảng mất mẫu và thời gian lấy lại dữ liệu mới trong test. |
| Backfill | Có/không có nguồn lưu khác, ai có quyền thao tác historical ingestion. |
| Bảo mật | TLS/auth, credentials rotation, tenant scope và least privilege. |

## 17. Lab thực hành: Agent gửi tới Prometheus receiver thử nghiệm

> **Chỉ làm trong lab có quyền quản trị.** Không tắt receiver thật, không sửa network rule/iptables của production, không dùng tenant/credential production, không xóa WAL để “kiểm thử dữ liệu mất”. Các câu lệnh giả định có Prometheus binary phù hợp chạy trên hai process/máy thử nghiệm; đổi paths/cổng theo môi trường.

### 17.1. Sơ đồ lab

```text
                      cùng một máy lab, hai processes khác nhau

 Agent Prometheus (:9095)  ──remote_write──>  Server receiver (:9090)
       │                                         │
       ├─ scrape http://127.0.0.1:9095/metrics   └─ query/API/UI bình thường
       │
       └─ Agent WAL path: /tmp/prom-agent-lab

 Receiver Server TSDB path: /tmp/prom-receiver-lab
```

Nhắc lại: Agent và receiver có **hai data directories khác nhau**. Trong môi trường container, `127.0.0.1` của mỗi container khác nhau; phải dùng DNS/service name của receiver phù hợp.

### 17.2. Cấu hình receiver server mode

File `/tmp/prom-receiver.yml`:

```yaml
global:
  scrape_interval: 15s
scrape_configs: []
```

Khởi động một **Prometheus server** bật remote-write receiver trong lab:

```bash
prometheus \
  --config.file=/tmp/prom-receiver.yml \
  --storage.tsdb.path=/tmp/prom-receiver-lab \
  --web.listen-address=:9090 \
  --web.enable-remote-write-receiver
```

**Bảo mật:** cờ receiver sẽ mở HTTP endpoint nhận remote write. Chỉ bind vào giao diện lab hoặc bảo vệ bằng network controls; không expose một Prometheus thử nghiệm chưa được harden ra Internet. Prometheus built-in remote-write receiver phù hợp **test/integration**; không mặc định coi nó là backend quy mô lớn có HA/durability/quotas của một remote metrics platform.

### 17.3. Cấu hình Agent mode

File `/tmp/prom-agent.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  external_labels:
    cluster: lab-edge
    replica: agent-0

scrape_configs:
  - job_name: edge-agent
    static_configs:
      - targets:
          - localhost:9095

remote_write:
  - name: lab_receiver
    url: http://127.0.0.1:9090/api/v1/write
    queue_config:
      capacity: 10000
      max_samples_per_send: 2000
      min_shards: 1
      max_shards: 5
      sample_age_limit: 0s
```

Khởi động Agent:

```bash
prometheus \
  --agent \
  --config.file=/tmp/prom-agent.yml \
  --storage.agent.path=/tmp/prom-agent-lab \
  --storage.agent.retention.min-time=5m \
  --storage.agent.retention.max-time=4h \
  --web.listen-address=:9095
```

Hai thư mục lab ở trên phải được sở hữu đúng và **không có process khác đang dùng**. Nếu phiên bản binary báo flags không hợp lệ, kiểm tra `prometheus --version`/`--help`, không tự lách bằng `--storage.agent.no-lockfile`.

### 17.4. Kiểm tra baseline không mất mạng

```bash
# Agent có /metrics và target scrape, nhưng không có local PromQL.
curl -fsS http://127.0.0.1:9095/metrics
curl -fsS http://127.0.0.1:9095/api/v1/targets

# Query ở receiver SERVER, không hỏi Agent.
curl -G 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=up{job="edge-agent"}'
```

Ở receiver, tìm label `cluster="lab-edge"`, `replica="agent-0"` trên các series được remote write (nếu không có labels trùng ở local). Nếu query rỗng, trước hết kiểm tra receiver URL, TLS/auth, exporter self-scrape, logs và queue; chưa mô phỏng outage vội.

### 17.5. Tạo outage ngắn và quan sát

Trong lab, **dừng riêng process receiver** bằng cách thích hợp, giữ Agent chạy và scrape. Ví dụ kịch bản:

```text
t0         Receiver dừng, Agent bắt đầu retry.
t0+5m      Query Agent /metrics từ đường local quan sát,
           ghi metrics samples_pending/retries/latest_sent.
t0+10m     Đo kích thước WAL và free disk (không xóa).
t0+15m     Khởi động lại receiver với cùng data dir.
t0+20m     Theo dõi backlog giảm, remote query nhận thêm timestamps cũ.
```

Không bắt buộc câu lệnh `kill -9` hoặc xóa volume để test outage; dùng stop có kiểm soát của receiver lab là đủ để mô phỏng endpoint unreachable. Tùy process manager, TCP port có thể từ chối kết nối ngay hoặc timeout.

### 17.6. So sánh dữ liệu theo timestamp

Ở receiver dùng range query cho cùng một series:

```bash
curl -G 'http://127.0.0.1:9090/api/v1/query_range' \
  --data-urlencode 'query=up{job="edge-agent"}' \
  --data-urlencode 'start=2026-12-01T09:00:00Z' \
  --data-urlencode 'end=2026-12-01T09:30:00Z' \
  --data-urlencode 'step=15s'
```

**Các timestamps chỉ minh họa**: phải thay theo thời gian thực của lab. Nếu query ở khoảng hoàn toàn khác thời điểm chạy, nó không có series là điều bình thường. Khi so với scrape interval, lưu ý `query_range step` đánh giá PromQL tại từng mốc, không trực tiếp là số raw scrape samples đã nhận; có thể cần `count_over_time`, `timestamp` và kiểm tra receiver timestamps.

### 17.7. Kiểm tra ảnh hưởng `sample_age_limit`

Trong một lab tách biệt, thay:

```yaml
queue_config:
  sample_age_limit: 1m
```

Rồi tạo outage **dài hơn một phút** theo cách an toàn. Khi mạng hồi, một phần samples cũ hơn 1 phút có thể **không được gửi** dù WAL còn. Điều này minh họa **giới hạn ở queue** khác retention ở Agent WAL.

Sau lab, khôi phục `sample_age_limit: 0s` hoặc giá trị đúng policy. Không mang setting 1m vô tình sang môi trường cần RPO tốt.

### 17.8. Kiểm tra khả năng gửi bù

Ghi:

```text
T_outage:
  t0 → t_restore
Samples expected:
  r_in × T_outage (ước tính từ scrape)
Samples successfully received:
  đo trên receiver, theo đúng labels/target.
T_drain:
  từ t_restore tới khi lag/pending trở về bình thường.
Missing window:
  các timestamps đáng lẽ có nhưng chưa/không đến receiver.
```

Điểm hoàn thành không phải là Agent process running, mà là **receiver có đúng dữ liệu/timestamps phù hợp**, backlog giảm và không phát sinh lỗi không retry.

### 17.9. Thử outage dài an toàn hơn bằng mô phỏng thời gian

Không cần để máy test thật mất mạng 8 giờ. Dùng bảng timeline mô phỏng theo `max-time`/truncation và throughput; nếu có integration test tự động, thiết lập một môi trường ngắn hơn **chỉ khi flags và chi phí an toàn đã được đánh giá**.

Thời gian xóa thực không đồng nhất với thời gian xảy ra outage; khi mô phỏng, ghi hai khái niệm **eligible for truncation** và **actually truncated**.

### 17.10. Kiểm tra dữ liệu sau restart Agent

Trong lab:

1. Tạo backlog vừa phải, lưu log và WAL metrics/disk state.
2. Stop Agent theo quy trình bình thường nhưng giữ persistent WAL directory.
3. Restart **một Agent** trên cùng WAL path; đảm bảo không có writer cũ.
4. Kiểm tra replay logs/errors.
5. Khôi phục receiver nếu đang down và kiểm tra remote received timestamps.
6. So với một lần lab dùng temporary directory khác (không cần xóa data thật) để thấy đổi path làm mất khả năng phát lại WAL cũ.

Phân biệt **restart process có WAL bền** với **recreate container/Pod mất ephemeral volume**; chúng không cùng một failure mode.

## 18. Bảng chẩn đoán nhanh theo triệu chứng

| Triệu chứng | Nguyên nhân có thể | Xác minh tiếp |
|---|---|---|
| Central không có samples mới, Agent vẫn scrape | Remote link down, receiver reject hoặc queue backlog | Self-metrics/out-of-band probe, failed/retried, timestamp lag. |
| Pending tăng và không giảm sau khi mạng hồi | `r_out ≤ r_in`, receiver throttled, max shards quá thấp, errors | Measure successful send rate, incoming rate, 429/5xx, CPU. |
| WAL disk tăng nhưng queue pending không lớn | WAL reader có thể block/lag trước RAM queue; checkpoints chưa dọn | Latest enqueued/sent, logs, WAL segments, disk usage. |
| WAL không giảm ngay khi pending trở về 0 | Truncation theo đợt; segments/checkpoints | Chờ/quan sát chu kỳ, không xóa file bằng tay. |
| Dữ liệu cuối outage vẫn thiếu dù link đã hồi | Samples đã truncate, sample_age_limit, too-old rejection | Max-time, truncation logs, dropped/failed by reason, receiver query. |
| Thử outage 30m đã mất data | Ephemeral volume mất, disk full, non-retry error, sampleAge policy | WAL path, Pod lifecycle, space, HTTP response codes. |
| Có lỗi HTTP 429 nhưng queue không retry | `retry_on_http_429` mặc định false ở docs hiện hành | Confirm config, receiver quota, error counters. |
| Lỗi 401/403 kéo dài | Credentials expired/tenant deny | Auth config, receiver logs, secret rotation; không chỉ tăng shards. |
| Receiver báo out-of-order | HA labels bị bỏ, restart/backfill trùng timestamp, clock skew | Labels `replica`/`instance`, sent batches, time sync. |
| Agent Running nhưng remote không có data | WAL/queue/path/billing/quota vấn đề | Kiểm tra scrape, WAL append, receiver acceptance. |
| Agent restart loop với no space left on device | WAL/filesystem full hoặc thiếu inode | Mountpoint, `df -h`/`df -i`, logs, capacity. |
| Đã nâng max-time nhưng dữ liệu cũ không về | Samples cũ đã mất hoặc backend từ chối | Timestamp gap, receiver logs và rollback history. |
| Truy vấn `/api/v1/query` trên Agent lỗi | Agent không hỗ trợ local PromQL | Query backend server hoặc remote query layer. |
| Alerting rule trong Agent không chạy | Agent không chạy rule evaluator | Chuyển rules tới server/remote backend. |
| HA Agents cho số request gấp đôi | Backend/query chưa dedup replicas | `cluster/replica` external labels, global query dedup. |
| Remote có dữ liệu từ A, không có B | B filter/mạng/queue khác hoặc B chưa chạy | Per-remote/replica metrics, query label scope. |
| Observer central im lặng khi WAN down | Self-metrics đi cùng WAN bị lỗi | Out-of-band probe/edge monitor và dead-man alert. |
| Disk nhỏ dù có max-time lớn | Buffer phụ thuộc volume và ingest, không chỉ flag | Capacity formula + measured WAL bytes/sample. |
| CPU cao sau khi tăng shards | Compression/queues/retries tăng, receiver throttled | CPU/memory profile, desired vs active shards. |
| Metric thưa làm last-sent age trông xấu | Không có sample eligible trong thời gian dài | Expected sample cadence, filter, compare latest enqueued. |

### 18.1. Phân biệt đúng ba nguyên nhân “remote no data”

```mermaid
flowchart TD
  A["Remote thiếu series"] --> B{"Agent còn scrape được target?"}
  B -->|Không| C["Scrape/discovery/metric relabel lỗi"]
  B -->|Có| D{"WAL append thành công, disk còn?"}
  D -->|Không| E["Disk/permissions/Agent WAL failure"]
  D -->|Có| F{"Remote writer có gửi thành công?"}
  F -->|Không| G["Queue/backoff/network/auth/receiver"]
  F -->|Có| H["Write filter/labels/tenant/query/timestamp mismatch"]
```

**Chỉ sau khi biết Agent đã scrape và WAL append thành công** mới ưu tiên kết luận sự cố thuộc remote write. Nếu không có raw samples, một queue khỏe cũng không thể chuyển được điều chưa thu thập.

## 19. Hai mươi bài tập có lời giải

**Giả định chung:** các số là minh họa. Agent đang chạy phiên bản có flags min/max WAL retention tương ứng với tài liệu CLI mới, trừ khi câu hỏi ghi rõ khác. Trong tất cả bài, “gửi bù” chỉ được coi là đạt khi **receiver đã chấp nhận và query được samples ở timestamps cần thiết**.

### 19.1. Bài 1 — Agent có query local không?

Một kỹ sư mở `http://edge-agent:9095/api/v1/query?query=up` rồi kết luận “Agent bị lỗi vì PromQL không trả dữ liệu”.

**Hỏi:** cách hiểu đó đúng không?

**Lời giải:** **không**. Agent mode cố ý không cung cấp local PromQL/recording/alerting như server mode. Nó vẫn expose `/metrics`, trạng thái targets/config, và gửi data tới remote backend. Phải query **server/remote TSDB** để xem metrics đã chuyển; với Agent health cần observer độc lập.

### 19.2. Bài 2 — mất mạng 15 phút và WAL

Agent scrape 10.000 samples/s, remote down 15 phút rồi hồi phục. Trong outage tạo bao nhiêu samples chờ gửi, giả sử scrape không lỗi và không filter?

**Lời giải:**

```text
15 min × 60 = 900 s
Backlog ≈ 10,000 × 900 = 9,000,000 samples
```

Chỉ tính số samples, chưa phải dung lượng WAL. Không thể cam kết tất cả đã gửi bù nếu không kiểm tra WAL disk/queue/receiver, nhưng đây là khối lượng cần xử lý.

### 19.3. Bài 3 — min-time 5 phút có nghĩa gì?

Một Agent có:

```text
--storage.agent.retention.min-time=5m
--storage.agent.retention.max-time=4h
```

**Hỏi:** remote down sáu phút có làm Agent tự xóa mọi mẫu sau đúng phút thứ năm?

**Lời giải:** **không**. Min-time tham gia giới hạn cutoff khi truncation, không phải “tuổi thọ duy nhất của mọi samples”. WAL có thể giữ data lâu hơn dựa trên watermark/`max-time` và chu kỳ dọn; thời lượng thực vẫn bị giới hạn bởi disk và errors.

### 19.4. Bài 4 — max-time bốn giờ có bảo đảm không mất data dưới bốn giờ?

Receiver down ba giờ; Agent `max-time=4h` nhưng PVC nhỏ đã đầy ở giờ thứ hai.

**Lời giải:** **không đảm bảo**, vì disk full có thể khiến append thất bại trước khi timeout. `max-time` là quy tắc truncation, không cấp dung lượng lưu. Cần disk sizing theo ingest, WAL compression, metadata, checkpoints và buffer.

### 19.5. Bài 5 — outage tám giờ với max-time bốn giờ

Receiver down từ 09:00 tới 17:00, Agent vẫn scrape, max-time 4h. Sau mạng hồi, có được đảm bảo gửi đủ tất cả samples 09:00–17:00 không?

**Lời giải:** **không**. Truncation theo max-time có thể bỏ những samples quá cũ chưa được gửi, đặc biệt sau các đợt checkpoint; tình trạng disk cũng có thể giới hạn. Không có đảm bảo backfill toàn bộ 8 giờ. Muốn RPO tốt hơn phải thay kiến trúc/retention+capacity/recovery và kiểm thử.

### 19.6. Bài 6 — tại sao tài liệu ghi hai giờ, CLI ghi bốn giờ?

Trang Agent Mode mô tả bộ đệm hai giờ, CLI hiện hành ghi `max-time=4h`. Nên ghi vào kiến trúc con số nào?

**Lời giải:** **không lấy riêng một con số làm SLA**. Kiểm tra `prometheus --version` và flags đang chạy, tính đến chu kỳ WAL truncation theo version, disk/queue/receiver constraints và outage test. Ghi rõ tài liệu giới thiệu có câu mô tả lịch sử khác với default flags hiện hành.

### 19.7. Bài 7 — tính kích cỡ WAL tối thiểu giả định

Một Agent ingest 20.000 samples/s, cần giữ 4 giờ; đo được khoảng 30 bytes/sample WAL hiệu dụng (bao gồm một phần overhead). Ước lượng bytes?

**Lời giải:**

```text
20,000 × (4 × 3,600) × 30
= 8,640,000,000 bytes
≈ 8.64 GB decimal ≈ 8.05 GiB
```

Con số không gồm đầy đủ peak checkpoint/series churn và safety margin; không cấp PVC đúng 8.05 GiB.

### 19.8. Bài 8 — số series và scrape interval

Agent scrape 150.000 series đều mỗi 15s. Ước lượng số samples/s?

**Lời giải:** khoảng `150000 / 15 = 10.000 samples/s`. Đây là giả định một sample/series/scrape; khác thực tế khi histogram types, sparse metrics, scrape failures và nhiều intervals.

### 19.9. Bài 9 — khả năng rút backlog

Sau outage, backlog 54 triệu samples, Agent ingest 10.000/s; receiver gửi thành công bền vững 25.000/s. Cần bao lâu để bắt kịp, bỏ qua retries?

**Lời giải:**

```text
Net drain = 25,000 - 10,000 = 15,000/s
T = 54,000,000 / 15,000 = 3,600s = 1h
```

Một giờ chỉ là **drain time lý thuyết**. Samples có thể đã bị truncate hay receiver reject, nên vẫn phải query remote timestamps.

### 19.10. Bài 10 — receiver không nhanh hơn nguồn

Agent ingest 12.000/s, receiver chỉ có thể nhận 10.000/s trong nhiều giờ sau outage. Queue có tự về 0 không?

**Lời giải:** không trong mô hình này. Backlog tăng thêm khoảng **2.000 samples/s** khi ingest tiếp tục. Nếu không tăng successful send throughput hoặc giảm hợp lý ingest, data có nguy cơ quá retention/disk. Tăng shard count không vượt qua receiver quota.

### 19.11. Bài 11 — `sample_age_limit=1h` khi outage 90 phút

Agent WAL `max-time=8h`, nhưng:

```yaml
queue_config:
  sample_age_limit: 1h
```

Receiver down 90 phút rồi hồi phục. Có thể gửi đủ samples 90 phút không?

**Lời giải:** thường **không**, vì samples lớn hơn một giờ tuổi được queue policy **không gửi**, ngay cả khi WAL còn. Cần kiểm tra receiver-side timestamps và dropped metrics. `max-time` và `sample_age_limit` là hai giới hạn độc lập.

### 19.12. Bài 12 — HTTP 429

Một receiver trả 429 Too Many Requests; Agent queue backlog tăng. Theo tài liệu cấu hình hiện hành, `retry_on_http_429` mặc định là gì và nên kiểm tra gì?

**Lời giải:** mặc định được công bố là **false** (tính năng experimental). Không tự giả định 429 sẽ retry. Kiểm tra config/version và failed/dropped samples, phối hợp quota receiver/rate limits; nếu bật retry, vẫn phải có backoff và giới hạn retention/disk phù hợp.

### 19.13. Bài 13 — 401 do credential hết hạn

Agent scrape vẫn thành công nhưng receiver trả HTTP 401 nhiều giờ. Nên tăng `max_shards` để hồi phục không?

**Lời giải:** **không**. 401 thường là lỗi authentication; parallelism không sửa được credentials. Cần rotate/restore secret, kiểm tra tenant scope, log/retry semantics, khả năng receiver nhận lại historical timestamps sau khi auth được sửa.

### 19.14. Bài 14 — đang dùng emptyDir, rollout trong outage

Agent Pod dùng `emptyDir`, remote down 20 phút, sau đó Pod bị recreate. Có thể bảo đảm WAL cũ còn không?

**Lời giải:** **không**. `emptyDir` gắn vòng đời Pod; Pod mới thường không có backlog của Pod cũ. Nếu cần phục hồi sau Pod recreation, dùng storage persistent được thiết kế phù hợp và mỗi writer một WAL path.

### 19.15. Bài 15 — hai Agents chia sẻ một WAL PVC

Để HA, người vận hành tăng replicas lên 2 với cả hai Pod dùng cùng RWX PVC và bật `--storage.agent.no-lockfile`.

**Lời giải:** **không được**. Agent WAL không phải database multi-writer; hai writers có nguy cơ corruption. Mỗi replica phải có WAL directory/PVC độc lập; HA cần dedup đúng ở remote backend/query layer.

### 19.16. Bài 16 — HA double count

Hai Agents scrape cùng `http_requests_total` 100 requests/s, backend nhận từ hai replicas. Query tổng trả gần 200 requests/s. Có phải traffic tăng?

**Lời giải:** không nhất thiết. Có thể là **double count** từ hai HA streams chưa dedup; cần external labels `cluster/replica` và quy trình dedup ở receiver/query layer. Không xóa `replica` bằng labeldrop để làm chúng tự trộn.

### 19.17. Bài 17 — queue pending 0 nhưng remote thiếu data

Một Agent có `samples_pending=0` sau outage; backend vẫn thiếu 45 phút dữ liệu cũ. Điều này có mâu thuẫn không?

**Lời giải:** không. Queue không còn pending **không chứng minh mọi samples từng scrape đã được nhận**. Một phần có thể bị WAL truncate, `sample_age_limit` drop, filter loại, non-retryable HTTP errors hoặc volume mất. Phải kiểm tra remote timestamps, dropped/failed reasons và lịch sử config.

### 19.18. Bài 18 — độ tuổi highest sent khi chưa gửi lần nào

`prometheus_remote_storage_queue_highest_sent_timestamp_seconds=0` ngay sau startup. Query `time()-metric` cho một số rất lớn. Có phải queue đang trễ hàng chục năm?

**Lời giải:** không. Timestamp bằng 0 là giá trị khởi tạo “chưa gửi”. Cần kiểm tra sender đã có samples eligible chưa, metric highest enqueued, recent successes/failed, startup time và một cảnh báo bootstrap riêng nếu kỳ vọng dữ liệu phải đến.

### 19.19. Bài 19 — Agent không tự alert khi mạng mất

Một Agent tự scrape `/metrics` và remote-write chúng lên trung tâm. Khi WAN đứt, central không có metrics mới từ Agent. Tại sao không thể dựa hoàn toàn vào alert “remote write retries tăng” trên central?

**Lời giải:** vì chính samples chứa retry metrics cũng đang kẹt trong WAL. Hệ thống rule evaluator ở central có thể không thấy giá trị mới. Cần out-of-band monitoring hoặc ít nhất một expected heartbeat/dead-man alert nhận biết vắng dữ liệu, có đánh giá thiếu metrics đúng semantics.

### 19.20. Bài 20 — tăng max-time sau khi samples đã bị dọn

Một đợt outage 8h trên Agent max-time 4h đã gây WAL truncation. Sau đó đổi max-time 24h và khởi động lại. Samples đầu outage có được tái tạo không?

**Lời giải:** **không**. Dữ liệu bị truncate không được tạo lại từ config. Muốn backfill phải có nguồn khác chứa mẫu cũ và một receiver hỗ trợ historical ingestion đúng timestamps; nếu không phải công bố gap theo RPO và điều chỉnh SLO/data quality.

## 20. Checklist vận hành WAL buffering và outage recovery

### 20.1. Kiểm tra kiến trúc Agent mode

- [ ] Đã xác nhận binary đang chạy với `--agent` và version/flags hiệu lực.
- [ ] Đã phân biệt Agent mode với server mode: không local query, recording rules hoặc alerting.
- [ ] Agent vẫn scrape target đúng job/labels và timeout; dịch vụ ngoài có thể query metrics trên receiver.
- [ ] Có endpoint remote_write hợp lệ, TLS/auth/tenant credentials được bảo vệ.
- [ ] Không có chính sách `write_relabel_configs` vô tình loại data bắt buộc.
- [ ] Không dùng server `storage.tsdb.retention.time` để suy khả năng giữ WAL của Agent.
- [ ] Đã kiểm tra đường Agent `--storage.agent.path` thực tế và file ownership.
- [ ] Mỗi Agent writer sở hữu **một WAL directory**; không chung RWX với writers khác.
- [ ] Không dùng `--storage.agent.no-lockfile` để vượt lỗi lock khi Pod failover.
- [ ] Nếu Agent self-scrape, port/target name đúng với `--web.listen-address` thực.

### 20.2. Retention và WAL storage

- [ ] Đã kiểm tra mặc định `retention.min-time/max-time` theo đúng CLI version; không tin tài liệu giới thiệu 2h là SLA.
- [ ] Hiểu **min-time** giữ một khoảng đệm theo cutoff, không có nghĩa mọi sample chỉ tồn tại 5 phút.
- [ ] Hiểu **max-time** giới hạn tuổi khi truncate, **không bảo đảm** outage tương ứng không mất dữ liệu.
- [ ] Đã tính đến **chu kỳ truncation/checkpoints**, không diễn giải như xóa mỗi sample đúng giờ.
- [ ] Đã kiểm tra `queue_config.sample_age_limit` không cắt mẫu sớm hơn RPO mong muốn.
- [ ] Đã xác minh receiver cho phép ingestion các sample timestamps cũ sau outage.
- [ ] WAL trên persistent filesystem/block volume phù hợp khi yêu cầu sống sót qua restart/Pod recreation.
- [ ] Có free disk/inodes monitoring ở **mountpoint thật**, không chỉ nhìn max-time flag.
- [ ] Có estimate samples/s, bytes/sample WAL thực, peak checkpoints, cardinality churn và buffer.
- [ ] Đã kiểm tra WAL compression, CPU/IOPs và tốc độ replay của binary thực.
- [ ] Không tự xóa WAL/checkpoints/lockfiles trong runbook disk-full mặc định.
- [ ] Nâng max-time phải kèm kế hoạch tăng disk và đo sender/receiver throughput.

### 20.3. Queue và thời gian gửi bù

- [ ] Đã đo `r_in`, successful `r_out` và backlog khi receiver trở lại.
- [ ] Biết công thức `T_catchup ≈ B/(r_out-r_in)` chỉ có nghĩa nếu `r_out>r_in`.
- [ ] Đã đo `samples_pending` và **timestamp lag**, không chỉ dựa vào một metric.
- [ ] Đã kiểm tra `samples_failed_total`, `samples_retried_total`, `samples_dropped_total` theo labels/phiên bản thực.
- [ ] Đã phân biệt dropped theo filter với lost do too-old/non-retryable errors.
- [ ] Đã kiểm tra HTTP 429 retry policy, authentication 401/403 và receiver quotas.
- [ ] Không tăng `max_shards` chỉ để tạo thêm request khi receiver đang rate-limit.
- [ ] Có phương án xử lý khi `r_out≤r_in` kéo dài, thay vì chờ backlog tự hết.
- [ ] Nếu có nhiều destinations, theo dõi queue/lag/acceptance của **từng endpoint**.
- [ ] Biết queue trong RAM và WAL trên disk có hai vai trò khác nhau; RAM capacity không phải disk buffer.
- [ ] Đã kiểm tra remote write protocol tương thích nếu có native histograms/exemplars/metadata.

### 20.4. HA, alerts và khả năng phục hồi

- [ ] Hai Agents HA có WAL dirs/volumes riêng và được phân bố theo failure domains cần bảo vệ.
- [ ] Nhãn `cluster`/`replica` và HA dedup được cấu hình ở receiver/query layer.
- [ ] Không coi hai Agents cùng chung WAN như đã HA chống lỗi WAN.
- [ ] Có observer/monitoring **độc lập** hoặc dead-man logic nhận biết mất self-metrics.
- [ ] Các cảnh báo được evaluate ở **server/remote rule engine**, không phải Agent.
- [ ] Alert “không thấy samples mới” có xử lý trường hợp timestamp=0/metric sparse.
- [ ] Dashboard dùng Unit seconds cho age và giám sát metric presence, không lấy `up=0` đại diện cho remote missing.
- [ ] Có runbook phân biệt scrape failure, WAL failure, remote queue failure và receiver/query failure.
- [ ] Pod restart/rollout trong outage đã được thử với đúng storage lifecycle.
- [ ] Có phương án RPO/RTO và cách thông báo khoảng remote gap nếu dữ liệu bị mất.
- [ ] Nếu cần backfill, đã xác định nguồn **thực sự có dữ liệu cũ** và API/quy trình hợp lệ của backend.
- [ ] Có kế hoạch kiểm tra sau recovery: sample timestamps đủ, queue drain, receiver accepted và không double count.

### 20.5. Thông tin cần ghi vào runbook và change request

| Mục | Ví dụ cần ghi cụ thể |
|---|---|
| Agent binary | Version, image digest, startup flags và config path |
| Agent storage | WAL PVC/host mount, size, access mode, owner và filesystem |
| Retention | min/max-time, WAL truncation behavior theo version |
| Ingest | Active series, samples/s, WAL bytes/sample, peak during incident |
| Queue | Receiver names/URLs, max shards, batch size, retry/age policies |
| Receiver | Authentication/tenant, rate limits, timestamp acceptance |
| Monitoring | Independent observer, PromQL alerts, dead-man, on-call |
| RPO/RTO | Đã test outage bao lâu, đã mất mấy phút, catch-up mất bao lâu |
| Failure domains | Region/WAN, Node/PVC, HA replicas và dedup |
| Recovery | ai đổi config, ai scale receiver, điều kiện rollback/backfill |

## 21. Tổng kết và tài liệu tham khảo

### 21.1. Năm quy tắc cần nhớ

**1. WAL chỉ là bộ đệm có giới hạn.** Agent giữ mẫu tạm để remote_write, không cung cấp full TSDB hay local query history. WAL trên disk giúp chống outage ngắn nhưng không thể giữ vĩnh viễn.

**2. Retention min/max là logic truncation, không phải SLA.** Trang giới thiệu Agent nói hai giờ theo văn cảnh lịch sử; CLI mới có default min=5m, max=4h, nhưng disk/queue/truncation/receiver vẫn quyết định có mất dữ liệu hay không. Luôn xác minh version đang chạy.

**3. Hai con số quyết định recovery: dung lượng và throughput.** WAL cần đủ bytes cho backlog; receiver phải có `r_out > r_in` để rút backlog. Nếu không, một outage ngắn vẫn có thể kéo dài tới khi samples quá tuổi.

**4. Lỗi không phải cái nào cũng retry được.** `sample_age_limit` có thể chủ động loại mẫu cũ; auth errors, HTTP 429 và receiver too-old rejects cần được xử lý đúng, không trông chờ WAL tự làm mọi dữ liệu tới đích.

**5. Agent không tự giám sát bằng alerts.** Hãy có monitor độc lập, alert ở backend/server mode, HA riêng WAL directories và runbook rõ RPO/RTO. Một process Running hoặc queue pending=0 không chứng minh dữ liệu lịch sử đã đến đủ.

### 21.2. Một sơ đồ ghi nhớ duy nhất

```text
Exporter /metrics
      │ scrape thành công
      ▼
Prometheus Agent (không local PromQL/rules)
      │ append
      ▼
Agent WAL trên persistent disk
      │ bị giới hạn bởi free space, truncation min/max-time
      ├── (trong giới hạn, vẫn còn samples) ─────┐
      │                                          ▼
      └── (đã truncate) → không thể gửi bù      Remote WAL reader
                                                │
                                                ▼
                                         Shard RAM queue
                                                │
                                sample_age_limit / HTTP retry
                                                │
                                                ▼
                                         Remote receiver
                                                │
                           success only khi được accept/query
                                                ▼
                                      Global query / Alerts
```

Nếu WAN không hoạt động:

```text
Tăng WAL backlog → tăng tuổi mẫu → gần disk/max-time/sample-age limit
                 → mất khả năng gửi bù một số mẫu
```

Nếu WAN phục hồi:

```text
WAL còn + receiver nhận + r_out > r_in
   → backlog có thể được xả
   → vẫn phải query kiểm chứng timestamps/data completeness.
```

### 21.3. Tài liệu chính thức

- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): Agent vẫn scrape/discovery nhưng không local queries, recording/alerting rules; mô tả Agent WAL và giới hạn buffer trong phần giới thiệu.
- [Prometheus — Command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--agent`, `--storage.agent.path`, `--storage.agent.wal-compression`, `--storage.agent.retention.min-time` (5m), `max-time` (4h) và `--storage.agent.no-lockfile`. Tham số phải kiểm tra với binary đang dùng.
- [Prometheus — Configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `remote_write`, `queue_config`, `capacity`, `max_shards`, `max_samples_per_send`, `retry_on_http_429` và `sample_age_limit`, cùng scrape/relabeling.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, shards, queue capacity, memory usage, retries, backlog và mất dữ liệu khi outage dài.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): API, protobuf/snappy và semantics của remote-write receiver.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): format mới, native histograms/metadata và yêu cầu receiver.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): so sánh instant/range query và timestamps **ở server/remote backend**, không dùng Agent local PromQL.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): kiến trúc TSDB server mode, WAL, cảnh báo filesystem và giới hạn local storage — không nhầm với Agent WAL-only retention.
- [Prometheus — Metric and label naming](https://prometheus.io/docs/practices/naming/): cardinality, labels và tránh tăng WAL/remote queue do labels biến động cao.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC, RWO/RWOP, persistence, ràng buộc truy cập volume và WAL ownership.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): `volumeClaimTemplates`, Pod identity, PVC riêng cho replica, lưu WAL qua Pod replacement.
- [Prometheus source — Agent WAL implementation](https://github.com/prometheus/prometheus/blob/main/tsdb/agent/db.go): code tham khảo để hiểu cutoff/watermark/truncation và mặc định theo revision; không thay thế tài liệu version/release.

**Kết luận:** muốn vận hành Agent qua outage đáng tin cậy, hãy thiết kế và thử **cả bốn mắt xích**: Agent còn scrape → WAL còn và ghi được → sender/receiver đủ throughput để bắt kịp → data cũ được chấp nhận và có thể query ở remote. Thiếu bất kỳ mắt xích nào thì `max-time` dù lớn cũng không bảo đảm RPO.
