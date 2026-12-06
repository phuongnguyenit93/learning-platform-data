# Thử remote_write hoặc Agent với gián đoạn có kiểm soát

## 1. Dự án thực hành: một đường truyền metrics bị ngắt nhưng quá trình scrape vẫn chạy

Trong module **OBSERVABILITY_METRICS_PROMETHEUS**, chúng ta vận hành Prometheus từ thu thập chuỗi thời gian qua scrape, service discovery và relabeling đến PromQL, rules, TSDB, Grafana và các vấn đề hiệu năng/cardinality. Chương **Thực hành tổng hợp** đưa những khái niệm đó vào một bài kiểm thử có thể lặp lại: **thu thập metrics ở một sender, gửi bằng `remote_write` sang receiver, cố ý ngắt receiver trong thời gian ngắn, khôi phục kết nối rồi kiểm chứng dữ liệu có được gửi bù hay không**.

Ví dụ một cụm Checkout có Prometheus ở khu vực biên. Người trực vận hành muốn biết:

- Khi kho metrics trung tâm mất kết nối 45–60 giây, Prometheus ở biên có tiếp tục scrape ứng dụng không?
- Samples chưa gửi nằm ở đâu, chúng có cần nằm trong RAM hay có thể đọc lại từ WAL?
- Các metrics như `prometheus_remote_storage_samples_pending`, số lần retry và timestamp gửi thành công thay đổi ra sao?
- Sau khi receiver trở lại, làm thế nào chứng minh các mẫu **có timestamp trong giai đoạn gián đoạn** đã đến đích, chứ không chỉ các mẫu mới?
- Trường hợp receiver mất kết nối lâu, disk đầy, auth sai hoặc protocol không tương thích có khác gián đoạn ngắn không?
- **Agent mode** có gì khác Prometheus server dùng remote write, đặc biệt khi không có local PromQL/querying/recording rules?

Đây là một bài thực nghiệm có **giới hạn rõ**. Không dừng Prometheus production, không chặn mạng của cluster đang dùng thật, không xóa WAL/PVC của hệ thống đang chạy. Các lệnh thay đổi trạng thái trong bài chỉ áp dụng cho **Docker Compose project lab riêng** được tạo theo nội dung bài.

### 1.1. Hai đường thực hành

| Phương án | Sender | Receiver | Điểm khác biệt |
| --- | --- | --- | --- |
| **A — Server remote_write** | Prometheus server bình thường có local TSDB và PromQL | Prometheus server bật Remote Write receiver | So sánh series local sender với series remote receiver |
| **B — Agent mode** | Prometheus chạy `--agent`, scrape và forward, có Agent WAL nhưng không có local PromQL | Cùng loại receiver lab, dùng volume riêng | Đánh giá tính bền của forwarding khi không thể query dữ liệu ngay tại agent |

**Chạy A hoặc B từng lượt, không chạy đồng thời** trong ví dụ này. Cả hai đều remote write vào cùng service receiver nhưng có labels nguồn khác nhau; chạy song song có thể làm sai phép đối chứng hoặc làm tăng tài nguyên ngoài ý muốn.

### 1.2. Kết quả học tập

Sau bài thực hành, người học có thể:

1. Vẽ đường dữ liệu `scrape → WAL → remote write queue/shards → HTTP receiver → TSDB trung tâm → PromQL`.
2. Thiết lập một sender/receiver **cô lập, không ghi vào backend công ty**.
3. Cấu hình `remote_write.url`, tên queue, bounded queue settings và `external_labels` phân biệt nguồn.
4. Dùng Targets API/`up` để tách **scrape thành công** khỏi **remote write thành công**.
5. Đo trạng thái trước, trong, sau gián đoạn; ghi timestamp chính xác, không chỉ chụp một biểu đồ.
6. Thực hiện outage **chỉ ở receiver**, không xóa volumes, và khôi phục sender không bị gián đoạn.
7. Phân tích retryable 5xx/network failures, non-retryable 4xx, 429, rate limits và hành vi queue/WAL khi receiver chậm.
8. Kiểm chứng gửi bù bằng range query về **thời gian xảy ra outage**, không coi một sample mới là đủ.
9. Thử Agent mode với `--agent`/`--storage.agent.path` và hiểu giới hạn local query/rules.
10. Lập rollback/cleanup và báo cáo PASS/FAIL/NOT TESTED có bằng chứng, không tuyên bố zero-loss khi chưa chứng minh.

### 1.3. Giới hạn của bài thực hành

- Các ví dụ dùng Prometheus **v3.10.0** làm phiên bản tham chiếu minh họa, không có nghĩa đó là bản mới nhất hay phù hợp mọi production deployment. Trước khi chạy, xác minh tag/image, chữ ký/checksum theo chính sách và phiên bản Prometheus mà tổ chức hỗ trợ.
- Các cổng host `19091` (sender server), `19092` (receiver) và `19095` (agent) chỉ bind về `127.0.0.1`. Không dùng `0.0.0.0` hoặc public ingress để bật remote write receiver lab.
- Gián đoạn chính **45–60 giây**, thấp hơn đáng kể so với các giới hạn WAL retention được document. Không thử làm mất dữ liệu bằng cách tắt receiver nhiều giờ.
- Bài viết **không chạy Docker, không kết nối cluster và không tạo file Compose thực**. Các snippets được cung cấp để người học tự tạo trong thư mục sandbox hợp lệ; cần chạy kiểm tra với binary thực trước khi ghi PASS.
- Một remote write receiver Prometheus bật bằng flag là phương tiện **thực hành/proof of concept**, không tự thay thế kiến trúc remote storage được thiết kế cho ingest scale, HA, multi-tenancy và retention của production.

## 2. Kiến trúc kiểm thử và điểm đứt gãy

```mermaid
flowchart LR
    E["Exporter hoặc /metrics<br/>lab sender self-scrape"] -->|HTTP GET định kỳ| S["Sender scrape manager"]
    S --> W["Local server TSDB/WAL<br/>hoặc Agent WAL"]
    W --> Q["remote_write<br/>queue/shards"]
    Q -->|HTTP POST /api/v1/write| R["Receiver<br/>Prometheus TSDB"]
    R --> P["PromQL / query_range<br/>kiểm tra timestamp"]
    X["Gián đoạn được phép<br/>stop receiver 45-60s"] -.->|chỉ chặn đoạn này| R
```

Từ sơ đồ có **ba hệ thống trạng thái độc lập**:

1. **Scrape state**: sender có scrape được exporter và append samples vào kho local/WAL không?
2. **Remote write state**: queue đọc được WAL, HTTP send/retry, chưa gửi còn tồn đọng bao nhiêu?
3. **Receiver/query state**: receiver có sẵn sàng nhận và lưu samples chưa, query cho thấy mốc thời gian nào?

Một target `up=1` ở sender **không chứng minh** receiver đã nhận samples. Ngược lại, receiver vừa khởi động lại có thể trả kết quả query cũ ngay cả khi remote write mới vẫn đang backlog.

### 2.1. Những vị trí có thể kiểm soát gián đoạn

| Thao tác | Tác động | Phù hợp bài lab? |
| --- | --- | --- |
| `docker compose stop receiver` | Ngắt đường gửi từ sender sang receiver nhưng giữ sender/volumes | **Có — thí nghiệm chính** |
| Stop sender | Ngừng scrape và forwarding; khác bài toán mất receiver | **Không** trong thí nghiệm chính |
| Xóa sender WAL volume | Phá nguồn retry, có thể mất dữ liệu | **Không** |
| Xóa receiver volume | Phá bằng chứng lịch sử và mất dữ liệu receiver | **Không** |
| Đổi `remote_write.url` sang production | Có nguy cơ gửi dữ liệu trái policy | **Không** |
| Tăng throughput không giới hạn | Stress backend/hệ thống host | **Không** |
| Đổi cấu hình auth/URL trong staging riêng | Thí nghiệm lỗi 401/403/429 được quản lý | Tùy bài mở rộng; không là bước mặc định |

### 2.2. Vì sao dùng self-scrape làm nguồn dữ liệu?

Để không cần build exporter, lab cho sender tự scrape trang `/metrics` của chính nó:

```yaml
scrape_configs:
  - job_name: sender-self
    static_configs:
      - targets: ['127.0.0.1:9090']
```

Trong **container sender**, `127.0.0.1:9090` trỏ tới tiến trình Prometheus sender, **không trỏ host hay receiver**. Vì sender chạy suốt outage, sample `up{job="sender-self"}` và các Prometheus self-metrics vẫn có thể được tạo khi receiver tắt. Điều này làm phép thử tách bạch hơn so với dùng exporter ở cùng container với receiver (dừng receiver sẽ vô tình dừng luôn nguồn samples).

Với Agent mode, self-scrape phải dùng **cổng Agent thực** (ví dụ `127.0.0.1:9095` khi đặt flag `--web.listen-address=:9095`). Nếu giữ 9090 khi agent listen 9095, `up=0` có thể khiến người học nhầm outage remote write thành outage scrape.

### 2.3. Kết quả dự kiến trong ba pha

| Pha | Sender self-scrape | Sender remote write | Receiver query |
| --- | --- | --- | --- |
| **Baseline** | `up=1`, samples đều | Gửi thành công, lag thấp | Thấy samples mới |
| **Receiver stop** | Vẫn `up=1` nếu sender khỏe | HTTP retry và/hoặc backlog; lag tăng | Receiver không truy vấn được |
| **Receiver restart** | Vẫn `up=1` | Gửi bù khi WAL còn dữ liệu, lag giảm | Truy vấn được samples có timestamp trong outage |

Đây là **kỳ vọng để kiểm chứng**, không phải kết quả đã đo. Thời gian queue dừng/tái kết nối và metrics pending cụ thể tùy số shards, throughput, WAL age, container startup và Prometheus version.

## 3. Hiểu đúng remote_write, WAL và Agent mode trước khi chạy

### 3.1. Remote write không thay thế scrape

Prometheus vẫn **pull** metrics từ exporter theo scrape schedule, rồi **push** samples ra remote endpoint qua giao thức Remote Write. Một receiver trung tâm không chủ động scrape thay sender, trừ khi nó cũng có job scrape riêng.

```text
Exporter --GET--> Sender --WAL/queue/HTTP POST--> Remote receiver
```

Không nhầm `remote_write` với `remote_read`, OpenTelemetry OTLP receiver hoặc Pushgateway. Mỗi cơ chế có protocol, temporality, auth và mục tiêu vận hành khác nhau.

### 3.2. Remote write queue đọc dữ liệu từ WAL

Một cấu hình remote write endpoint tạo queue manager; dữ liệu được đọc từ WAL và phân cho shards, sau đó gửi thành batches. Những parameters như `capacity`, `max_shards`, `max_samples_per_send` và `batch_send_deadline` giới hạn buffer/độ song song. Khi queue đầy, đọc WAL bị chặn và không phải mọi sample còn thiếu đều nằm trong in-memory `samples_pending` gauge. **Không lấy queue pending bằng 0 làm kết luận không có backlog**.

Độ trễ send nên xem bằng timestamp gửi thành công so với sample ingestion time, retry counters, WAL watcher lag và receiver queries. Nếu sender vẫn scrape đều nhưng receiver stop, các samples chưa được gửi có thể vẫn tồn tại trong **WAL** mà không hiện toàn bộ trong memory queue.

### 3.3. Gián đoạn ngắn không có nghĩa luôn zero data loss

Khả năng gửi bù phụ thuộc:

- Sender có tiếp tục scrape, append được vào WAL không?
- WAL có đủ dung lượng, còn nguyên và chưa vượt chính sách truncation không?
- Remote queue có được phép retry lỗi đó không (network/5xx vs 4xx)?
- Receiver có nhận **đúng protocol**, tenancy, labels và timestamps không?
- Write relabel có drop samples theo policy không?
- Có `sample_age_limit` làm sender chủ động bỏ samples quá cũ không?
- Receiver/backend có reject out-of-order/duplicate/too-old samples khi reconnect không?

Điều kiện “receiver chỉ tắt 45 giây” làm xác suất gửi bù cao **trong lab đúng cấu hình**, nhưng không là chứng minh toán học cho mọi production topology.

### 3.4. Server remote_write khác Agent mode

| Đặc điểm | Prometheus server + remote_write | Prometheus Agent mode |
| --- | --- | --- |
| Scrape/SD/relabel | Có | Có |
| Local query API PromQL | **Có** | **Không** |
| Local recording/alerting rules | **Có** | **Không** |
| Dữ liệu local | Queryable TSDB và WAL | Agent WAL tạm cho forwarding; không có queryable TSDB |
| Remote write | Có | Là mục đích chính |
| Kiểm tra samples trong outage | Có thể query tại sender | Dựa sender self-metrics/Targets và receiver sau hồi phục |
| WAL retention khi disconnected | Bị ràng buộc bởi compaction/truncation | Bị ràng buộc bởi Agent WAL retention min/max |
| Sử dụng phù hợp | Cần query/rules tại chỗ, có thể đồng thời forward | Chỉ cần scrape và forward về backend để query/rules |

Agent **không phải một biến thể Alertmanager hoặc một exporter độc lập**; nó là một mode của chính Prometheus binary. Chạy `--agent` trên Prometheus 3.x; hướng dẫn Prometheus 2.x cũ có thể dùng `--enable-feature=agent`, nhưng Prometheus 3 đã chuyển sang flag riêng.

### 3.5. Ranh giới thời gian WAL — phải kiểm tra phiên bản

Tài liệu remote-write tuning truyền thống cảnh báo mất khả năng gửi lại nếu remote endpoint down quá lâu, thường nêu **xấp xỉ 2 giờ** đối với WAL server mode. Tuy nhiên không được khẳng định mọi Prometheus mới có cùng số giờ:

- Prometheus Agent mode có `--storage.agent.retention.min-time` và `--storage.agent.retention.max-time`; tài liệu CLI hiện hành cho thấy mặc định min=`5m`, max=`4h`.
- Tài liệu Agent mode khái quát có đoạn nhắc “two-hour buffer” của phiên bản cũ; **tham số của binary đang chạy và cách truncation thực** là cơ sở lập kế hoạch.
- Local TSDB retention 15 ngày hay 30 ngày **không đồng nghĩa** remote-write có thể phát lại tất cả samples chưa gửi trong thời gian đó.
- `sample_age_limit` có thể làm drops sớm hơn dù WAL vẫn còn.

Để tránh hủy dữ liệu, bài lab chỉ thử **dưới 1 phút**. Không kéo dài gián đoạn tới giới hạn retention chỉ để tạo bằng chứng “mất sample”.

## 4. Chuẩn bị môi trường thực hành cô lập

### 4.1. Điều kiện tiên quyết

- Một máy lab có Docker Engine và Docker Compose v2 plugin đã được tổ chức cho phép.
- Quyền chạy container trên máy đó; không dùng kubeconfig hay credential production.
- CPU/RAM/disk đủ cho **hai container Prometheus**, số samples self-scrape và WAL trong vài phút. Không chia sẻ volume dữ liệu với deployment khác.
- Có `curl` và `jq` nếu làm các ví dụ shell. Trên Windows PowerShell có thể dùng `curl.exe`, còn `jq` cài riêng; cũng có thể dùng `Invoke-RestMethod` nhưng cách đọc object khác.
- Không có ứng dụng khác đang dùng cổng host `19091`, `19092`, `19095`. Các cổng này chỉ bind trên loopback.
- Máy có thể tải image Prometheus được phê duyệt. Nếu không có registry access, chuẩn bị image từ nguồn nội bộ và sửa tag tương ứng trong **sandbox của người học**.
- Chọn project name duy nhất; trong bài dùng `prom-rw009`. Nếu máy đã có Compose project tên đó, **không chạy lệnh stop/down** lên nó.

### 4.2. Tạo thư mục lab của riêng người học

Trong một thư mục tạm được phép:

```text
prom-rw009/
├── compose.yml
├── receiver.yml
├── sender.yml
└── agent.yml
```

Đây là **cấu trúc để người học tự tạo**, không phải các tệp được worker này tạo trong repository. Tất cả Docker commands phía dưới giả định đang đứng trong thư mục có `compose.yml`.

**Tuyệt đối không** đặt cấu hình thật trong thư mục chứa PVC/TSDB sản xuất. Không tái sử dụng `storage.tsdb.path` hay `storage.agent.path` của Prometheus đang chạy. Không dùng token/endpoint remote-write thật.

### 4.3. Kịch bản chạy trên Windows, macOS và Linux

Các lệnh Docker Compose ở đây giống nhau trên ba hệ điều hành:

```bash
docker compose version
docker version
docker compose -p prom-rw009 config
```

Lệnh cuối hiển thị cấu hình đã ghép và có thể chứa environment values nếu bạn tự thêm secrets; **trong lab mẫu không có secrets**. Trên Windows PowerShell, các lệnh Docker trên vẫn dùng được; khi chạy HTTP query, thay `curl` bằng `curl.exe` nếu alias PowerShell gây lỗi.

### 4.4. Vì sao không dùng Kubernetes production cho thao tác gián đoạn?

Nếu stop receiver trong một backend dùng chung, bạn có thể làm tất cả scrape writers mất đường gửi, gây replay pressure và mất số liệu khi vượt WAL/receiver limits. Kubernetes NetworkPolicy hoặc chaos tooling cũng có thể ảnh hưởng namespace/tenant không thuộc phạm vi thử nghiệm.

Một lab Compose với:

- một sender,
- một receiver,
- volumes tên riêng,
- network riêng do Compose tạo,
- bind ports chỉ loopback,

cho phép quan sát nguyên lý mà không chủ động gây outage cho các workload khác.

## 5. Bộ cấu hình đầy đủ cho ba lựa chọn container

Để thuận tiện, dùng **một** `compose.yml` có receiver và **hai profiles** chọn sender server **hoặc** Agent. Mỗi sender có volume WAL/TSDB riêng để tránh một mode mở kho dữ liệu của mode kia.

### 5.1. File `compose.yml` — Receiver, Server sender, Agent sender

```yaml
services:
  receiver:
    image: prom/prometheus:v3.10.0
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=:9090
      - --web.enable-remote-write-receiver
    ports:
      - "127.0.0.1:19092:9090"
    volumes:
      - ./receiver.yml:/etc/prometheus/prometheus.yml:ro
      - receiver_data:/prometheus
    restart: "no"

  sender:
    profiles: ["server"]
    image: prom/prometheus:v3.10.0
    depends_on:
      - receiver
    command:
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.tsdb.path=/prometheus
      - --web.listen-address=:9090
    ports:
      - "127.0.0.1:19091:9090"
    volumes:
      - ./sender.yml:/etc/prometheus/prometheus.yml:ro
      - sender_data:/prometheus
    restart: "no"

  agent:
    profiles: ["agent"]
    image: prom/prometheus:v3.10.0
    depends_on:
      - receiver
    command:
      - --agent
      - --config.file=/etc/prometheus/prometheus.yml
      - --storage.agent.path=/prometheus
      - --web.listen-address=:9095
    ports:
      - "127.0.0.1:19095:9095"
    volumes:
      - ./agent.yml:/etc/prometheus/prometheus.yml:ro
      - agent_data:/prometheus
    restart: "no"

volumes:
  receiver_data:
  sender_data:
  agent_data:
```

**Giải thích chi tiết:**

- Cổng `19092` là **host-facing query API** của receiver; trong Compose network, sender/agent **phải dùng `receiver:9090`**, không dùng `127.0.0.1:19092`.
- Cổng `19091` là host-facing query của sender **server**; tự scrape bên trong container dùng `127.0.0.1:9090`.
- Cổng `19095` cho phép quan sát Targets và `/metrics` của Agent; Agent không hỗ trợ PromQL query như server mode.
- `--web.enable-remote-write-receiver` chỉ bật **trên receiver**. Không bật sender; sender chỉ cần cấu hình `remote_write`.
- `restart: "no"` đảm bảo sau `docker compose stop receiver` nó **không tự khởi động lại** do restart policy; người học chủ động start lại.
- Các volumes có tên do Compose project quản lý, nên `stop/start` không làm mất WAL và TSDB. `down -v` sẽ xóa volumes **chỉ khi đã xác nhận đúng project cô lập**, xem phần cleanup.
- Mỗi sender có mode và storage path riêng. **Không chuyển một volume local TSDB sang Agent WAL hoặc ngược lại** bằng cách chỉ đổi flag.
- Service `depends_on` giúp thứ tự startup nhưng không bảo đảm receiver đã sẵn sàng xử lý writes; remote write có retry nên vài request đầu có thể fail rồi tự phục hồi. Lab sẽ xác minh ready và baseline trước khi tạo outage.

### 5.2. File `receiver.yml` — Receiver không scrape thêm jobs

```yaml
global:
  scrape_interval: 30s

scrape_configs: []
```

Receiver lab **không tự scrape sender**, tránh dữ liệu trùng và giúp xác định tất cả series có labels `lab="rw009"` đến từ remote write. Receiver vẫn là Prometheus server lưu TSDB và cho phép PromQL.

Prometheus built-in Remote Write receiver phù hợp minh họa; với production, tài liệu Prometheus không coi việc bật receiver trên server là cách thay thế mặc định cho một remote storage backend chuyên dụng khi cần ingest tập trung quy mô lớn.

### 5.3. File `sender.yml` — Local server + remote_write

```yaml
global:
  scrape_interval: 10s
  scrape_timeout: 5s
  evaluation_interval: 30s
  external_labels:
    lab: rw009
    source_mode: server

scrape_configs:
  - job_name: sender-self
    metrics_path: /metrics
    static_configs:
      - targets:
          - 127.0.0.1:9090
        labels:
          component: lab-sender

remote_write:
  - name: lab-receiver
    url: http://receiver:9090/api/v1/write
    protobuf_message: prometheus.WriteRequest
    remote_timeout: 5s
    queue_config:
      min_shards: 1
      max_shards: 2
      capacity: 2000
      max_samples_per_send: 200
      batch_send_deadline: 2s
      min_backoff: 1s
      max_backoff: 5s
```

**Tại sao chọn các giá trị này?**

- 10 giây cho một lần scrape tạo đủ số điểm quan sát trong outage dưới 1 phút.
- 5 giây scrape timeout hợp lệ vì không vượt interval 10 giây.
- `external_labels` gắn labels lab/role vào dữ liệu gửi ra remote. Chúng **không nhất thiết xuất hiện trong local query** ở sender: so sánh identity đúng mỗi backend.
- `remote_timeout=5s` và bounded backoff làm lab có thể thấy retry sớm, nhưng thời điểm actual do implementation quyết định; không dùng như production tuning.
- `capacity=2000` là **mỗi shard queue memory**, không phải “2000 samples được bảo đảm lưu”. WAL mới là nền tảng gửi bù khi queue bị nghẽn.
- Cấu hình `protobuf_message: prometheus.WriteRequest` chọn request message Remote Write 1.x phù hợp với **receiver mặc định** trong lab. Không tự bật v2 message khi chưa xác minh receiver hỗ trợ.

Các dòng này chỉ là **giá trị lab có chủ đích**, không áp dụng mù quáng vào một queue gửi hàng triệu samples/s.

### 5.4. File `agent.yml` — Agent scrape và remote_write

```yaml
global:
  scrape_interval: 10s
  scrape_timeout: 5s
  external_labels:
    lab: rw009
    source_mode: agent

scrape_configs:
  - job_name: agent-self
    metrics_path: /metrics
    static_configs:
      - targets:
          - 127.0.0.1:9095
        labels:
          component: lab-agent

remote_write:
  - name: lab-receiver
    url: http://receiver:9090/api/v1/write
    protobuf_message: prometheus.WriteRequest
    remote_timeout: 5s
    queue_config:
      min_shards: 1
      max_shards: 2
      capacity: 2000
      max_samples_per_send: 200
      batch_send_deadline: 2s
      min_backoff: 1s
      max_backoff: 5s
```

Chú ý sự khác biệt:

- `job_name: agent-self`, `source_mode: agent` và port `9095` tránh nhầm identities.
- Agent **không có `rule_files`, recording/alerting rule evaluation hay local query**.
- Agent dùng đường dẫn `/prometheus` **bên trong container Agent**, được mount từ volume `agent_data` riêng. Việc cùng sử dụng đường dẫn bên trong container **không** đồng nghĩa chia sẻ volume với sender server (volume `sender_data`); Agent vẫn chỉ lưu WAL tạm, không có TSDB queryable.
- Receiver vẫn có query API như phương án A; các phép đo data continuity của Agent phải thực hiện **ở receiver**.

### 5.5. Tại sao không thêm `write_relabel_configs` vào lab cơ bản?

Mục tiêu là quan sát toàn bộ metrics do self-scrape tạo, giảm rủi ro một metric bị drop khiến người học tưởng receiver mất dữ liệu. Trong thực tế có thể lọc series trước khi gửi:

```yaml
write_relabel_configs:
  - source_labels: [__name__]
    regex: 'up|prometheus_build_info'
    action: keep
```

Nhưng nếu thêm đoạn trên, **mọi metric khác đều bị loại khỏi remote write**, bao gồm các self-metrics dùng chẩn đoán. Khi đếm samples/drops phải phân biệt **lọc có chủ đích** với mất dữ liệu do outage. Đặc biệt `write_relabel_configs` được áp dụng **sau `external_labels`**; những nhãn được đưa đi có thể khác với local query labels.

### 5.6. Nhãn nguồn và chống va chạm series

Giả sử cùng một sender job được chạy ở hai Agent replicas, cả hai cùng gửi:

```text
up{job="agent-self",instance="127.0.0.1:9095",lab="rw009",source_mode="agent"}
```

Nếu **hai processes khác nhau** phát cùng label set vào cùng remote receiver, bạn có thể gặp duplicate/out-of-order samples, tùy receiver/HA dedup policy. Với production, phải dùng external labels phân biệt cluster/replica/source identity đúng thiết kế; không gắn `instance` giống nhau cho nhiều nguồn rồi chờ remote storage tự sửa.

Trong bài này chỉ chạy **một** sender theo mỗi lượt nên hạn chế được vấn đề.

## 6. Preflight: kiểm tra Compose/config và xác nhận đây là sandbox

### 6.1. Kiểm tra phiên bản image và cấu hình trước khi start

Ở thư mục `prom-rw009/` của người học:

```bash
docker compose version
docker compose -p prom-rw009 config
docker image inspect prom/prometheus:v3.10.0
```

Nếu chưa tải image, lệnh inspect có thể báo không tìm thấy; cần pull từ registry được phép. Dùng image **cùng phiên bản cho cả sender/receiver** để lab dễ đối chứng. Không copy flags của Prometheus 2.x sang 3.x mà chưa xác minh.

### 6.2. Validate Prometheus native config bằng promtool

Có thể chạy Prometheus image thành container tạm với entrypoint `promtool`, không khởi động sender thật:

```bash
docker compose -p prom-rw009 --profile server run --rm --no-deps \
  --entrypoint /bin/promtool sender \
  check config /etc/prometheus/prometheus.yml
```

Tương tự receiver:

```bash
docker compose -p prom-rw009 run --rm --no-deps \
  --entrypoint /bin/promtool receiver \
  check config /etc/prometheus/prometheus.yml
```

Với Agent profile:

```bash
docker compose -p prom-rw009 --profile agent run --rm --no-deps \
  --entrypoint /bin/promtool agent \
  check config /etc/prometheus/prometheus.yml
```

Các lệnh chạy một **container tạm chỉ để check file** và không nên bật web receiver hay mở port host. Nếu Docker image của tổ chức có đường dẫn promtool khác, chạy `docker run ... --help` và tra binary theo chính sách thay vì sửa config ngẫu nhiên.

**Gate:** `check config` trả exit code 0 cho từng file. Nếu fail, xem lỗi cụ thể về `queue_config`, URL/scheme, timeout hoặc YAML indentation. Không tiếp tục bài gián đoạn với config lỗi.

### 6.3. Xác minh network/port namespace

Trước khi chạy:

```text
Project:       prom-rw009
Host port A:   127.0.0.1:19091 → sender :9090
Host port B:   127.0.0.1:19092 → receiver :9090
Host port C:   127.0.0.1:19095 → agent :9095
Container DNS: receiver:9090
Storage:       receiver_data, sender_data, agent_data (riêng của project)
Credentials:   NONE
External API:  NONE
```

Không chạy nếu project name, network hoặc volume names đã thuộc workload thật. Lệnh `docker compose -p prom-rw009 ps -a` là kiểm tra không phá hủy, nhưng người học vẫn phải biết Docker project ownership.

### 6.4. Kiểm tra phép đo timestamp

Tất cả thời điểm ghi trong báo cáo dùng **UTC RFC3339** để đối chiếu:

Trên Bash:

```bash
date -u +'%Y-%m-%dT%H:%M:%SZ'
```

Trên PowerShell:

```powershell
(Get-Date).ToUniversalTime().ToString('yyyy-MM-ddTHH:mm:ssZ')
```

Ghi T0 trước outage, T1 khi receiver dừng, T2 sau khi receiver start, T3 khi gửi bù hoàn tất. Nếu host clock sai, không dùng mốc đó để chứng minh receiver nhận đủ samples; kiểm tra đồng hồ/NTP trước.

## 7. Phương án A — Khởi động server sender và ghi baseline

### 7.1. Start đúng project và đúng profile

Trong thư mục lab:

```bash
docker compose -p prom-rw009 --profile server up -d
docker compose -p prom-rw009 --profile server ps
```

Kỳ vọng thấy đúng hai services chạy: `receiver` và `sender`. Vì `agent` có profile riêng nên **không tự khởi động**. Nếu Compose báo port conflict hoặc profile khác đang chạy, dừng lại và chọn sandbox project mới — không stop một container không thuộc lab.

### 7.2. Kiểm tra readiness từng process

Từ máy host:

```bash
curl -fsS http://127.0.0.1:19091/-/ready
curl -fsS http://127.0.0.1:19092/-/ready
```

Trên Windows PowerShell có thể thay:

```powershell
curl.exe -fsS http://127.0.0.1:19091/-/ready
curl.exe -fsS http://127.0.0.1:19092/-/ready
```

Ready **không chứng minh** remote write thành công; nó chỉ cho biết endpoint đã sẵn sàng theo probe. Nếu receiver vừa khởi động và chưa Ready, đừng tạo outage trước khi baseline hoàn chỉnh.

### 7.3. Kiểm tra sender target

Sender ở host port 19091:

```bash
curl -fsSG 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self"}' \
  | jq '.data.result[] | {metric, value}'
```

Kỳ vọng:

```json
{
  "metric": {
    "__name__": "up",
    "component": "lab-sender",
    "instance": "127.0.0.1:9090",
    "job": "sender-self"
  },
  "value": [1760000000.0, "1"]
}
```

**Giá trị timestamp là minh họa**, không đại diện đồng hồ hoặc dữ liệu đã đo. Self-scrape cần thành công trước khi gây gián đoạn. Nếu `up=0`, sửa local target/address/scrape path trước; outage test không hợp lệ khi scrape vốn đã hỏng.

### 7.4. Kiểm tra receiver thật sự có samples remote

Receiver host port 19092:

```bash
curl -fsSG 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self",lab="rw009",source_mode="server"}' \
  | jq '.data.result[] | {metric, value}'
```

Kỳ vọng series có thêm `lab="rw009"` và `source_mode="server"` do `external_labels` của sender gắn khi remote write. Receiver không tự scrape nên những labels này giúp phân biệt nguồn.

**Nếu local sender có `up=1` nhưng receiver không có series:**

1. Receiver đã Ready và `--web.enable-remote-write-receiver` bật chưa?
2. Sender `remote_write.url` đang trỏ tới `receiver:9090/api/v1/write` trong Docker network chưa?
3. Receiver có nhận message `prometheus.WriteRequest` không?
4. Có non-retryable HTTP 4xx, auth/routing errors hoặc sample drops không?
5. Có cần chờ ít nhất vài scrape/batch-send cycles để thấy samples không?
6. `write_relabel_configs` hoặc `external_labels` có thay identity ngoài dự định không?

Không bắt đầu outage khi chưa chứng minh một luồng baseline **đang gửi từ sender đến receiver**.

### 7.5. Kiểm tra remote queue self-metrics

Trong sender server, chạy các query **tách riêng**:

```promql
prometheus_remote_storage_samples_pending
```

```promql
prometheus_remote_storage_samples_retried_total
```

```promql
prometheus_remote_storage_samples_failed_total
```

```promql
prometheus_remote_storage_samples_dropped_total
```

```promql
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Một số bản Prometheus thay tên/labels hoặc gắn thêm `remote_name`/`url`, vì vậy trước khi thêm matcher hãy xem series labels thực:

```bash
curl -fsS 'http://127.0.0.1:19091/metrics' \
  | grep '^prometheus_remote_storage_'
```

Đây là kiểm tra self-metrics trong lab, không dùng trên public service. Trên PowerShell, có thể dùng `curl.exe ... | Select-String 'prometheus_remote_storage_'` hoặc xem /metrics qua trình duyệt cục bộ.

### 7.6. Ý nghĩa các metrics queue

| Metric | Loại | Cách dùng |
| --- | --- | --- |
| `prometheus_remote_storage_samples_pending` | Gauge | Samples đang nằm trong các shard queues và chưa gửi |
| `prometheus_remote_storage_samples_retried_total` | Counter | Samples đã gặp lỗi retryable và được retry; tăng trong outage thường phù hợp |
| `prometheus_remote_storage_samples_failed_total` | Counter | Số samples thất bại không thể phục hồi; **không được tăng** trong outage network ngắn bình thường |
| `prometheus_remote_storage_samples_dropped_total` | Counter + reason labels | Samples bị drop do policy/age/unknown reference, kiểm tra reason |
| `prometheus_remote_storage_queue_highest_sent_timestamp_seconds` | Gauge | Timestamp cao nhất của sample đã gửi thành công từ queue |
| `prometheus_remote_storage_samples_total` | Counter | Số samples gửi thành công, dùng cùng receiver evidence |
| `prometheus_remote_storage_shards` | Gauge | Số shard đang hoạt động |

**Bẫy quan trọng:** `samples_pending` là số đang chờ trong queue memory, **không bao gồm toàn bộ WAL backlog** khi WAL reader bị chặn do queue đầy. Nếu pending phẳng, đó có thể là **queue chạm capacity**, không phải hệ thống ngừng scrape.

### 7.7. Đo backlog bằng thời gian

Khi gauge timestamp đã >0:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Nếu trả 2–10 giây ở baseline, đó là độ lệch xấp xỉ giữa mốc hiện tại và sample cuối gửi thành công, không phải SLA chính thức của receiver. Khi receiver stop, con số có xu hướng tăng. Khi replay hoàn tất, nó giảm gần mức baseline.

Nếu timestamp gauge = 0 khi mới start, biểu thức trên cho số rất lớn gần Unix epoch; **không đọc nó như queue lag**. Có thể filter:

```promql
(
  time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
)
and
(
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
)
```

Trong hệ thống thật có nhiều remote endpoints, scope theo labels của queue `remote_name/url` để không trộn các destinations.

### 7.8. Ghi snapshot baseline

```text
T0 UTC:
Sender health / up:
Receiver health / baseline series:
Scrape interval / timeout:
Remote queue samples_pending:
Remote queue highest_sent_timestamp:
Retry counter:
Failed counter:
Dropped counter + reason:
Sender process/WAL storage status:
Receiver query newest sample timestamp:
```

**Tiêu chí chuyển bước:** sender scrape thành công, receiver đã nhận ít nhất vài mẫu qua remote write, queue timestamp khác 0, không có lỗi auth/protocol, và biết rõ project/volume thuộc lab.

## 8. Tạo gián đoạn có kiểm soát: stop receiver, không stop sender

### 8.1. Ghi T1 và xác nhận đối tượng được phép dừng

Trước khi dừng:

```bash
docker compose -p prom-rw009 --profile server ps
```

Chỉ tiếp tục khi kết quả thể hiện receiver của **project `prom-rw009`**, không phải Prometheus production. Ghi T1 UTC theo mục 6.4.

### 8.2. Stop đúng receiver

```bash
docker compose -p prom-rw009 stop receiver
```

Thao tác này:

- Dừng container receiver lab.
- **Không** dừng sender server.
- Không xóa receiver volume/TSDB.
- Không xóa sender volume/WAL.
- Làm sender remote-write HTTP POST tạm không kết nối được đến `receiver:9090`.

Gián đoạn được tính từ khi receiver **đã dừng** (lệnh trả về và trạng thái container đã stopped), không phải từ lúc người học bắt đầu gõ lệnh.

### 8.3. Giữ outage ngắn và có đồng hồ giới hạn

Với Bash:

```bash
sleep 45
```

Với PowerShell:

```powershell
Start-Sleep -Seconds 45
```

Người học nên chuẩn bị sẵn lệnh **start receiver** trước khi stop; nếu phải rời máy, khôi phục receiver trước thay vì để outage kéo dài. Không tạo “thử nghiệm endurance” nhiều giờ trong phần này.

### 8.4. Trong lúc receiver dừng, đo từ sender

Kiểm tra sender còn sẵn sàng:

```bash
curl -fsS http://127.0.0.1:19091/-/ready
```

Kiểm tra local scrape:

```bash
curl -fsSG 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self"}' \
  | jq '.data.result[] | .value'
```

Kỳ vọng `up=1` nếu chính sender vẫn chạy. Trên remote write queue, retry counter có thể tăng; highest-sent timestamp không tiến với sample timestamps mới, nên **lag tính bằng thời gian tăng**. Pending có thể tăng đến capacity và dừng ở đó.

### 8.5. Logs lỗi trong sender là bằng chứng bổ sung

```bash
docker compose -p prom-rw009 --profile server logs \
  --tail=60 sender
```

Khi receiver đã stop, có thể thấy:

```text
connection refused / dial tcp receiver:9090
send samples failed; retrying
remote storage queue backing off
```

Đây là **mô tả các nhóm log có thể có**, không phải câu chữ chính xác/bắt buộc trên mọi Prometheus version. Không suy zero-loss từ log “retrying”; cần kiểm tra WAL còn dữ liệu và receiver nhận lại samples sau hồi phục.

### 8.6. Vì sao không dùng HTTP query trên receiver trong lúc downtime?

Khi receiver dừng, `http://127.0.0.1:19092/api/v1/query` không truy cập được. Điều đó **không chứng minh dữ liệu đã mất**, chỉ chứng minh backend query đang unavailable. Với server sender ta vẫn truy vấn local TSDB; với Agent mode, không có local PromQL nên phải dựa vào `/metrics` và Targets rồi **hậu kiểm receiver**.

### 8.7. Dấu hiệu phải dừng thử nghiệm và phục hồi ngay

- Sender không còn `Ready` hoặc `up=0` do nguyên nhân không liên quan receiver.
- Host disk gần đầy, Docker mất kết nối hoặc có cảnh báo memory/CPU quá tải.
- Container ngoài lab có dấu hiệu bị ảnh hưởng.
- Gián đoạn sắp vượt thời gian đã phê duyệt.
- Remote queue xuất hiện nhiều non-retryable failures/drops bất thường.
- Không chắc chắn container `receiver` vừa stop có thuộc sandbox.

Khi có dấu hiệu trên, **khôi phục receiver trước**, ghi lại blocker và không cố tăng tải cho “thấy queue pending cao”.

## 9. Khôi phục receiver và kiểm tra gửi bù đúng thời điểm

### 9.1. Ghi T2 và start receiver

Sau khoảng 45 giây outage đã được phép:

```bash
docker compose -p prom-rw009 start receiver
docker compose -p prom-rw009 --profile server ps
```

Ghi T2 UTC khi receiver đã khởi động lại. Nếu có startup delay, T2 phải phân biệt **container started** với **receiver Ready**:

```bash
curl -fsS http://127.0.0.1:19092/-/ready
```

Không tắt sender hay tạo lại sender volume; nếu bạn stop/recreate sender khiến self-scrape ngắt, thí nghiệm không còn chứng minh khả năng buffer dữ liệu khi sender đang chạy.

### 9.2. Quan sát queue tự phục hồi

Trên sender server, đánh giá lại:

```promql
prometheus_remote_storage_samples_pending
```

```promql
prometheus_remote_storage_samples_total
```

```promql
prometheus_remote_storage_samples_retried_total
```

```promql
prometheus_remote_storage_samples_failed_total
```

```promql
prometheus_remote_storage_samples_dropped_total
```

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Kỳ vọng theo xu hướng:

- `samples_total` tăng trở lại sau khi sender gửi batches mới/cũ thành công.
- `highest_sent_timestamp_seconds` bắt đầu tiến và tiến gần sample timestamps hiện tại.
- Lag giảm dần về mức baseline khi backlog được xử lý.
- Pending có thể tăng/giảm theo shards hoặc bão hòa; **không nhất thiết giảm tuyến tính**.
- Các lỗi retryable cũ có thể để lại retry counter lớn hơn baseline; **counter không tự quay về 0** sau phục hồi.
- `failed_total` và `dropped_total` lý tưởng không tăng vì outage ngắn; nếu tăng, phân tích nguyên nhân trước khi ghi PASS.

Nếu receiver Ready nhưng queue lag **không giảm**, kiểm tra 4xx, 429 retry policy, limit của receiver, network route/container DNS, sample_age_limit, WAL retention và CPU/disk pressure. Không tự tăng `max_shards` không giới hạn vì có thể làm receiver quá tải thêm.

### 9.3. Phân biệt sender bắt đầu gửi mới với thật sự replay dữ liệu cũ

Một request:

```promql
up{job="sender-self",lab="rw009",source_mode="server"}
```

trên receiver sau restart có thể trả sample value 1. Nó chỉ cho biết **sample hiện tại** được tìm thấy theo lookback; **không chứng minh** receiver đã ingest các samples có timestamp trong outage.

Ví dụ cần chứng minh:

```text
T1 = 12:00:00Z   receiver stopped
T2 = 12:00:45Z   receiver started
Scrape cadence = 10s

Expected scrape timestamps roughly:
12:00:00, 12:00:10, 12:00:20,
12:00:30, 12:00:40, 12:00:50 ...
```

Mốc scrape cụ thể lệch vì scheduling/offset, nên đây là **minh họa**. Sau hồi phục, phải truy vấn **raw samples cùng thời kỳ**, không chỉ một instant value.

### 9.4. Dùng instant API trả range vector chứa raw sample timestamps

Đây là bước nghiệm thu quan trọng nhất. Trên receiver host port 19092:

```bash
curl -fsSG 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self",lab="rw009",source_mode="server"}[15m]' \
  | jq '.data.result[] | {metric, samples: .values}'
```

Truy vấn `metric[15m]` ở **instant query** trả một **range vector** với các sample timestamp/value gốc (matrix response). Nó hữu ích hơn việc chỉ nhìn `query_range` với `step=10s`, vì `query_range` trả kết quả **tại các evaluation steps**, có lookback/retention semantics, và có thể lặp sample gần nhất thay vì chứng minh có một raw sample ở mọi bước.

Nếu có `jq`, in timestamps UTC:

```bash
curl -fsSG 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self",lab="rw009",source_mode="server"}[15m]' \
  | jq -r '.data.result[].values[] |
      [(.[0] | todateiso8601), .[1]] | @tsv'
```

**Điều kiện:** khoảng quan sát 15 phút phải bao trùm T1–T2. Nếu thời gian bạn phân tích đã quá xa, tăng window có kiểm soát hoặc cung cấp `time=RFC3339` vào instant API để query tại T2/T3 lịch sử; đừng kết luận mất dữ liệu chỉ vì window hiện tại không bao phủ outage.

### 9.5. Lọc samples nằm trong T1–T2

Giả sử đã ghi mốc UTC chính xác:

```text
T1 = 2026-01-01T12:00:00Z
T2 = 2026-01-01T12:00:45Z
```

Sau khi lấy list raw timestamps, đếm những mẫu có:

```text
T1 <= sample_timestamp < T2
```

và đối chiếu với sender local TSDB của cùng job/instance trong đoạn đó:

```bash
curl -fsSG 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode 'query=up{job="sender-self"}[15m]' \
  | jq '.data.result[] | {metric, samples: .values}'
```

Khi so, **không ghép nhầm labels `lab/source_mode`**: đó là external labels chỉ xuất hiện trên remote receiver. Ghép theo tên metric/instance/job/component và sample timestamp, không theo toàn bộ label set nguyên văn nếu external labels khác.

Nếu sender có raw samples tại T1–T2 nhưng receiver sau replay vẫn **không có**, thì phép thử không đạt điều kiện “đủ dữ liệu gửi bù”. Cần kiểm tra WAL/queue logs, receiver rejection, write relabeling và data age; không ghi PASS vì sender `up=1`.

### 9.6. Chú ý sampling offset và retention

Ví dụ interval 10s nhưng scheduler không bắt đầu đúng giây 00. Timestamp có thể là:

```text
12:00:03.5
12:00:13.5
12:00:23.5
12:00:33.5
12:00:43.5
```

Không đòi đúng T1+10, +20, +30 nếu timestamp offset khác. Kết quả cần kiểm theo **mẫu có thực tại sender**, không phải sample giả định lý thuyết.

Tránh so sample value 1 theo number of query_range steps; một đánh giá 10s có thể nhìn thấy sample cũ do lookback. Chỉ raw range-vector samples mới trực tiếp hỗ trợ việc chứng minh timestamps đã được lưu.

### 9.7. Ghi T3 khi replay bắt kịp

T3 không phải “receiver Ready”, mà là **thời điểm có bằng chứng backlog đã được xử lý tới mức chấp nhận**:

- Remote queue highest sent timestamp đã gần dữ liệu mới nhất và lag thấp.
- Retryable failures không còn tăng liên tục.
- Receiver có raw samples trong đoạn T1–T2 và sau T2.
- Sender local source vẫn có data liên tục trong outage.
- Không thấy unexpected non-retryable failures/drops.

Chênh lệch T3−T2 là **recovery/backfill delay**, có thể lớn hơn outage duration nếu receiver chậm hoặc WAL backlog nhiều.

### 9.8. Nếu không replay đầy đủ thì ghi gì?

Ví dụ:

```text
T1–T2 outage: 45s
Sender samples during outage: 5
Receiver samples with same timestamps after recovery: 3
Observed unmatched timestamps: 2
RESULT: FAIL — data continuity not demonstrated
```

Đây là **fixture minh họa**, không phải số đo thực. Người học phải ghi nguyên nhân hoặc trạng thái `INCONCLUSIVE` nếu không thể query đủ mốc/samples. Không khẳng định “Prometheus sẽ luôn giữ mọi mẫu khi receiver trở lại”.

## 10. Báo cáo kết quả đối chứng ba giai đoạn

### 10.1. Bảng evidence cần hoàn thành

| Bằng chứng | Baseline T0 | Receiver stop T1–T2 | Recovery T3 |
| --- | --- | --- | --- |
| Sender Ready | PASS/FAIL | PASS/FAIL | PASS/FAIL |
| Sender self-scrape `up` | 1 / khác | 1 / khác | 1 / khác |
| Receiver Ready | PASS | **FAIL dự kiến** | PASS |
| Receiver raw sample newest timestamp | Mới | Không query được | Bắt kịp |
| Pending queue | Ghi giá trị | Đo xu hướng | Đo xu hướng |
| Highest sent timestamp | Tiến | Không tiến hoặc chậm | Tiến lại |
| Retry counter | Baseline | Delta thường >0 | Không tăng liên tục |
| Non-retryable failures | Baseline | Không kỳ vọng tăng | Không tăng bất thường |
| Dropped samples | Baseline | Không kỳ vọng tăng | Không tăng ngoài policy |
| Raw samples T1–T2 | N/A | Sender vẫn có | Receiver đã có? |
| Alert/data availability | Bình thường | Receiver query unavailable | Hồi phục |

Các metric values khác nhau theo bản Prometheus, số scrapes và queue schedule. **Điểm đạt là xu hướng cùng raw sample evidence**, không phải một con số pending cụ thể.

### 10.2. Kết luận ba tầng

Một phép thử đạt yêu cầu khi chứng minh cả ba:

1. **Scrape continuity**: sender tự scrape được trong suốt khi receiver dừng (ví dụ local raw `up=1` samples).
2. **Transmission recovery**: queue gửi thành công trở lại, lag giảm và không có dữ liệu bị drop ngoài thiết kế.
3. **Historical continuity**: receiver có **mẫu đã phát sinh trong khoảng T1–T2**, được xác minh bằng timestamps gốc, không chỉ một sample mới sau T2.

Một receiver Ready hay HTTP 200 chỉ chứng minh **sẵn sàng/transport** ở thời điểm đó, không đủ để kết luận cả chuỗi dữ liệu đã nguyên vẹn.

### 10.3. Những giới hạn phải ghi rõ trong báo cáo

- **Không test high availability**: chỉ một receiver.
- **Không test multi-tenancy**: không auth/tenant isolation ở lab.
- **Không test WAN/network partitions thực**: stop receiver tạo lỗi kết nối, không mô phỏng jitter/packet loss/proxy behavior.
- **Không test mất điện sender**: sender chưa stop, WAL chưa phải chịu crash/recovery.
- **Không test WAL exhaustion/retention limit**: outage quá ngắn.
- **Không test remote backend distributed consistency**: receiver Prometheus standalone.
- **Không test 429/400/5xx chủ động**: các failure codes khác nhau được giải thích chứ không làm receiver thật trả chúng.

Phân biệt **giới hạn thí nghiệm** với kết luận production là yêu cầu quan trọng của một báo cáo vận hành.

### 10.4. Một mẫu kết luận hợp lệ

```text
STATUS: PASS / FAIL / INCONCLUSIVE
MODE: SERVER_REMOTE_WRITE
SOURCE_SCRAPE: sender-self / 10s
REMOTE: receiver:9090/api/v1/write
T0 UTC:
T1 UTC:
T2 UTC:
T3 UTC:
OUTAGE_DURATION_SECONDS:
SENDER_SAMPLES_T1_T2:
RECEIVER_MATCHED_SAMPLES_T1_T2:
UNMATCHED_SAMPLE_TIMESTAMPS:
REMOTE_FAILED_SAMPLES_DELTA:
REMOTE_DROPPED_SAMPLES_DELTA:
REMOTE_RETRIED_SAMPLES_DELTA:
RECOVERY_LAG_SECONDS:
EVIDENCE_QUERIES_AND_LOGS:
LIMITATIONS:
```

Điền bằng số đo thực hoặc `NOT TESTED`. Không tự suy `RECEIVER_MATCHED_SAMPLES=5` chỉ từ cấu hình scrape interval=10s; cần xem các timestamps thực.

## 11. Phương án B — Lặp lại bài thử với Prometheus Agent

Agent mode là lựa chọn **thay thế sender server** cho nơi chỉ cần scrape và forward. Nó hữu ích khi không muốn duy trì queryable TSDB và rule engine tại điểm thu thập; đổi lại, bạn phải chuẩn bị **backend/query/alerting bên ngoài**.

### 11.1. Chuyển mode an toàn, không dùng chung volume

Chỉ làm sau khi đã kết thúc phương án A và ghi evidence. **Dừng dự án server mode trước**, nhưng không xóa volumes:

```bash
docker compose -p prom-rw009 --profile server down
```

Lệnh `down` không có `-v` sẽ dừng/xóa containers/network thuộc project và để lại named volumes. Để không còn sender server cùng ghi remote, xác minh:

```bash
docker compose -p prom-rw009 --profile server ps -a
```

Sau đó khởi động receiver + Agent:

```bash
docker compose -p prom-rw009 --profile agent up -d
docker compose -p prom-rw009 --profile agent ps
```

Kỳ vọng chỉ có `receiver` và `agent` hoạt động. Receiver volume vẫn giữ series của thử nghiệm A; song Agent mang `source_mode="agent"` và `job="agent-self"` nên query phải scope đúng để không trộn data hai lượt.

### 11.2. Kiểm tra Agent readiness/targets

Agent host port 19095:

```bash
curl -fsS http://127.0.0.1:19095/-/ready
curl -fsSG 'http://127.0.0.1:19095/api/v1/targets?state=active' \
  | jq '.data.activeTargets[] |
      {scrapePool, scrapeUrl, health, lastError, lastScrape}'
```

Agent không hỗ trợ local query engine như server mode, vì vậy lệnh:

```text
GET http://127.0.0.1:19095/api/v1/query?query=up
```

**không phải một cách kiểm tra được hỗ trợ**. Đừng coi HTTP error từ endpoint query Agent là “Agent mất metrics”. Để xem scrape target, dùng Targets API; để xem remote queue, đọc Agent `/metrics`; để xem samples thực được lưu, query **receiver**.

### 11.3. Kiểm tra receiver nhận dữ liệu của Agent

```bash
curl -fsSG 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="agent-self",lab="rw009",source_mode="agent"}' \
  | jq '.data.result[] | {metric, value}'
```

Kỳ vọng remote receiver có sample value `1` sau vài scrape/batch cycles. Nếu rỗng, kiểm tra agent target, remote URL, HTTP receiver flag, logs và protobuf message trước khi tạo outage.

### 11.4. Theo dõi queue từ `/metrics` của Agent

```bash
curl -fsS http://127.0.0.1:19095/metrics \
  | grep '^prometheus_remote_storage_'
```

Có thể theo dõi:

```text
prometheus_remote_storage_samples_pending
prometheus_remote_storage_samples_total
prometheus_remote_storage_samples_retried_total
prometheus_remote_storage_samples_failed_total
prometheus_remote_storage_samples_dropped_total
prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

Tùy Prometheus version, Agent có thêm các self-metrics về WAL/append/truncation; hãy liệt kê metrics thực trước khi viết alert, tránh đoán tên. Đặc biệt `Agent WAL ≠ local queryable TSDB`.

### 11.5. Lặp lại outage 45 giây

Giữ Agent chạy, chỉ stop receiver:

```bash
docker compose -p prom-rw009 stop receiver
```

Trong Bash:

```bash
sleep 45
```

Trong PowerShell:

```powershell
Start-Sleep -Seconds 45
```

Trong thời gian này:

- Agent Targets API nên tiếp tục hiển thị self-scrape `health="up"`.
- Remote queue metrics có thể thể hiện retries/backlog; Agent WAL lưu tạm samples còn khả năng gửi.
- Receiver không query được vì process stopped.
- Không có local `/api/v1/query` để so raw samples trong Agent; ghi T1/T2 bằng UTC và chờ receiver replay.

Khôi phục:

```bash
docker compose -p prom-rw009 start receiver
curl -fsS http://127.0.0.1:19092/-/ready
```

### 11.6. Nghiệm thu raw samples Agent trên receiver

```bash
curl -fsSG 'http://127.0.0.1:19092/api/v1/query' \
  --data-urlencode 'query=up{job="agent-self",lab="rw009",source_mode="agent"}[15m]' \
  | jq '.data.result[] | {metric, samples: .values}'
```

So timestamps remote với **các mốc kỳ vọng và những lần scrape Agent quan sát được qua Targets/logs**. Không thể đối chứng với local raw TSDB vì Agent không hỗ trợ local query.

Nếu cần **bằng chứng mẫu-sang-mẫu mạnh như phương án A**, triển khai thêm một exporter/đường theo dõi có timestamp độc lập trong sandbox; ví dụ external synthetic generator hoặc mirror scrape server do người học được phép dựng. Không giả vờ Agent có local TSDB chỉ để làm phép so.

### 11.7. Agent WAL retention là một giới hạn vận hành cần thiết kế

Trong Prometheus 3.x, đọc help/version:

```bash
docker compose -p prom-rw009 --profile agent run --rm --no-deps \
  --entrypoint /bin/prometheus agent --help
```

Tìm `--storage.agent.retention.min-time` và `--storage.agent.retention.max-time`. Tài liệu CLI mới tham chiếu mặc định min 5m/max 4h, trong khi phần giới thiệu Agent lịch sử nêu mốc buffer 2h. Không gộp thành một cam kết retention cho mọi bản hoặc mọi workload. Nếu disk, WAL truncation hoặc `sample_age_limit` phá giả định, samples có thể mất.

### 11.8. Khi nào nên dùng Agent thay vì server mode?

| Nhu cầu | Server remote_write | Agent |
| --- | --- | --- |
| Query/PromQL tại edge | Có | Không |
| Alert khi receiver/WAN chết nhưng local còn dữ liệu | Có thể dựa local rules (nếu cấu hình) | Cần nguồn quan sát/alert độc lập |
| Chỉ cần forward và backend trung tâm query | Có thể, dùng nhiều tính năng hơn | Phù hợp |
| Dùng recording rules để giảm cardinality trước remote write | Có thể record trên server; phải chọn series gửi đúng | Không có rule engine |
| WAL buffer khi remote down | Có, giới hạn bởi WAL lifecycle | Có, Agent WAL với lifecycle riêng |
| Debug raw samples ngay tại sender | Query local TSDB | Không query local, dựa receiver/logs/metrics |

Agent không mặc định rẻ hơn trong mọi trường hợp: nếu exporter high-cardinality hoặc nhiều shards/queues, Agent vẫn chịu chi phí scrape/WAL/remote-write, disk và network. Phải đo.

## 12. Phân loại sự cố Remote Write: lỗi retryable không giống lỗi vĩnh viễn

### 12.1. Matrix lỗi thực tế

| Dấu hiệu | Loại lỗi chính | Hành động |
| --- | --- | --- |
| DNS `no such host` | Không phân giải receiver | Kiểm tra Docker DNS/service name/cluster DNS |
| TCP `connection refused` | Receiver tắt hoặc sai port | Xác minh receiver Ready, scrape URL vs remote URL |
| TCP timeout | NetworkPolicy/firewall/proxy/receiver unreachable | Test từ sender network identity |
| HTTP 500/502/503 | Receiver/proxy lỗi phía server | Backoff/retry, xem receiver health/logs |
| HTTP 429 | Receiver rate limiting | Kiểm tra `retry_on_http_429` và `Retry-After`/policy |
| HTTP 400 | Invalid samples/schema/tenant constraints | **Không** mong tự retry mãi; sửa dữ liệu |
| HTTP 401 | Thiếu/sai credentials | Secret/authorization config |
| HTTP 403 | ACL/permissions/tenant | Identity/RBAC/network policy |
| HTTP 404 | Sai URL endpoint, path | Phải là endpoint Remote Write, không phải `/metrics` |
| HTTP 415 | Content-Type/protobuf compatibility | Sender v1/v2 message và receiver accepted types |
| HTTP 2xx nhưng thiếu series | Write relabel/labels/receiver filter hoặc v2 negotiation | Kiểm tra raw labels, response headers, receiver data |
| Samples quá cũ | WAL/sample_age_limit/receiver limits | Tính recovery time và data retention |
| Duplicate/out-of-order | Multiple senders cùng label set/HA mismatch | Sửa series identity/dedup policy |
| Disk full ở sender | WAL không append an toàn | Bảo vệ disk headroom, giảm load, sửa hạ tầng |
| Lag dài sau recovery | Receiver ingest chậm hoặc queue quá nhỏ | Đo receiver throughput, retries/shards/WAL |

Đừng dùng một thông báo “remote write failed” để quyết định tăng `max_shards`. Nếu lỗi do 401/403/400, nhiều shards chỉ lặp request thất bại hoặc tăng tải.

### 12.2. Retry semantics theo Remote Write protocol

- **HTTP 5xx**: receiver đang lỗi phía server; sender theo protocol phải retry với backoff để tránh overload.
- **HTTP 429**: receiver báo quá tải/rate limiting; sender **có thể retry**, nhưng Prometheus `queue_config.retry_on_http_429` trong các bản được document có default `false`. Đừng giả định 429 luôn sẽ được retry.
- **HTTP 400/401/403/404**: thường không retry vô thời hạn vì cùng request sẽ không thành công nếu thiếu sửa config/dữ liệu/quyền.
- **HTTP 415**: đặc biệt cần xem message negotiation, sender/receiver v1–v2 compatibility; có protocol-level exceptions.
- **Timeout/network reset**: có thể retry; cần xét receiver có thực sự ingest trước khi mất response hay không, nên idempotency/duplicate semantics quan trọng.

Trong lab chính, `docker compose stop receiver` tạo tình huống **transport unavailable** thích hợp để kiểm tra retry. Nó **không** mô phỏng chính xác một HTTP 429 hoặc một HTTP 400 chứa invalid labels.

### 12.3. Vì sao 400 thường là vấn đề dữ liệu hoặc contract?

Receiver có thể từ chối vì:

- Series label keys/values không hợp lệ theo giới hạn backend.
- Sample timestamps out-of-order, too old/too far in future.
- Duplicate samples khác value cùng timestamp.
- Unsupported histogram/metadata protocol.
- Tenant quota/series limit (tùy backend có thể trả status khác).
- Đổi remote write protobuf message mà receiver không hiểu.

Nếu chỉ nâng capacity/backoff để chờ, bạn có thể lấp RAM/WAL rồi cuối cùng vẫn mất samples. Cần đọc response/receiver logs **đã redact** và sửa đúng nguồn.

### 12.4. Vì sao 429 không phải lúc nào cũng nên retry mãi?

Một receiver overload có thể dùng 429 để yêu cầu giảm tốc. Nếu mọi sender cùng retry không kiểm soát, nó có thể không bao giờ phục hồi. Trong staging, đo:

- `retry_on_http_429` đang bật/tắt trên version thực?
- Có `Retry-After` và sender có tôn trọng không?
- Receiver rate limit/ingest capacity/tenant quotas ở ngưỡng nào?
- Backlog đẩy vượt WAL age hoặc sample_age_limit không?
- Có cách điều tiết scrape/remote sample volume từ nguồn không?

**Không** bật retry_on_http_429 trên production chỉ để một lab test PASS; có thể làm đường ingest nghẽn nặng hơn.

### 12.5. Basic/Bearer/OAuth2, TLS và proxy trong thực tế

Lab dùng HTTP không auth trên Docker network cô lập để dễ chạy. Trong production, Remote Write endpoint phải được bảo vệ:

```yaml
remote_write:
  - name: central-secure
    url: https://metrics.example.invalid/api/v1/write
    authorization:
      type: Bearer
      credentials_file: /etc/prometheus/secrets/remote-token
    tls_config:
      ca_file: /etc/prometheus/certs/receiver-ca.crt
    remote_timeout: 30s
```

Đây là **snippet minh họa**, không tạo Secret hoặc chứng chỉ. Không dùng real token trong query string, git repository, lệnh verbose hoặc ticket. Dùng TLS verification/least privilege; không đổi thành `insecure_skip_verify: true` để che lỗi SAN/CA.

Khi gửi qua reverse proxy/mesh, xem DNS, TLS termination, mTLS, `Host`/path rewriting, request body limits và idle/read timeout. Backend có thể yêu cầu URL khác `/api/v1/write` — chỉ dùng endpoint do provider xác nhận.

### 12.6. Remote Write v1 và v2 không giống nhau

Hai protobuf message thường thấy:

```yaml
protobuf_message: prometheus.WriteRequest
```

và:

```yaml
protobuf_message: io.prometheus.write.v2.Request
```

Remote Write 2.0 có khả năng chuyển metadata, created timestamps và native histogram theo contract mới, với response headers để làm rõ lượng dữ liệu được ghi; phiên bản spec 2.0 vẫn có cảnh báo experimental vào giai đoạn 2026. **Không chuyển giữa hai message mà chưa kiểm thử receiver support và response negotiation.**

Trong lab này sender v1 và receiver mặc định v1 nên tránh biến thử nghiệm outage thành thử nghiệm incompatibility. Nếu cần lab protocol v2, phải sửa accepted messages của receiver phù hợp phiên bản và thêm bài test 2xx response headers, partial writes/duplicate behavior riêng.

### 12.7. Hai lý do dễ tạo “receiver gửi thành công nhưng không có dữ liệu”

**Lý do 1: write relabeling**

```yaml
write_relabel_configs:
  - source_labels: [job]
    regex: '^other-job$'
    action: keep
```

Với target `job="sender-self"`, mọi samples bị drop có chủ đích vì không match keep. HTTP receiver có thể hoạt động, nhưng không có samples để gửi.

**Lý do 2: data identity khác selector**

Receiver có:

```text
up{job="sender-self",lab="rw009",source_mode="server"}
```

nhưng query:

```promql
up{job="sender-self",source_mode="agent"}
```

trả rỗng; đây là **sai selector**, không tự là thất thoát. Xem label set thực qua endpoint labels/series metadata trong backend trước khi kết luận.

### 12.8. Receiver vừa phục hồi nhưng sender vẫn backlog

Khi receiver bắt đầu nhận trở lại, CPU/IO/ingest throttling có thể làm tốc độ gửi **thấp hơn tốc độ scrape + cần replay**. Nếu backlog không giảm, tăng shards có giới hạn có thể giúp khi receiver còn capacity, nhưng nếu receiver là bottleneck, tăng shards có thể làm tình hình tệ hơn.

Cần đo song song:

```text
ingest incoming rate
remote send successful rate
retries/errors per remote
backlog/oldest unsent age
receiver processing latency
CPU/memory/disk/network headroom
```

Không tách remote queue tuning khỏi sender/receiver capacity.

## 13. Tính toán giới hạn backlog, RAM, disk và thời gian phục hồi

### 13.1. Số mẫu chưa gửi ước lượng

Đặt:

```text
R  = tốc độ append trung bình ở sender (samples/giây)
D  = thời gian receiver không nhận được writes (giây)
B  = số samples mới cần gửi bù (xấp xỉ)

B ≈ R × D
```

Ví dụ sender có 600 samples/s và receiver ngắt 45 giây:

```text
B ≈ 600 × 45 = 27.000 samples
```

Đây là **ước lượng**, không bao gồm exemplars/histograms/metadata protocol overhead, replay attempts, dropped samples, nhiều remote destinations hoặc thay đổi scrape rate trong outage.

### 13.2. Vì sao queue memory 2×2.000 không giữ được mọi sample?

Cấu hình lab:

```yaml
queue_config:
  max_shards: 2
  capacity: 2000
  max_samples_per_send: 200
```

Ở thời điểm có đủ hai shards, buffer memory có khoảng:

```text
2 × (2000 + 200) = 4400 sample slots (rough sizing)
```

Không thể chứa một backlog 27.000 samples **chỉ ở queue memory**. Điều đó không chứng minh 22.600 samples còn lại đã bị mất; WAL là nguồn dữ liệu để queue tiếp tục đọc sau reconnect. Đây là lý do `samples_pending` có thể phẳng gần capacity trong lúc `time()-highest_sent_timestamp` tăng.

Phép tính slots không phản ánh **RAM bytes** vì mỗi sample còn có labels cache, overhead, histogram/exemplar và queue implementation cụ thể. Không lấy `4400 × 16 bytes` làm dự toán RAM đáng tin.

### 13.3. Tốc độ replay cần vượt tốc độ ingest

Khi receiver hồi phục, sender vừa gửi backlog vừa tiếp tục tạo samples mới.

Đặt:

```text
R_in  = samples mới/s
R_out = samples gửi thành công/s
B    = backlog tại thời điểm receiver hồi phục
```

Nếu `R_out > R_in` tương đối ổn định:

```text
Thời gian gửi bù lý tưởng ≈ B / (R_out - R_in)
```

Ví dụ:

```text
B = 72.000 samples
R_in = 1.200 samples/s
R_out = 3.000 samples/s
Effective drain = 1.800 samples/s
Estimated catch-up = 72.000/1.800 = 40 giây
```

Nếu `R_out ≤ R_in`, backlog **không giảm ổn định** khi receiver giữ cùng capacity. Phải giảm incoming volume hoặc tăng hiệu năng/khả năng nhận; tăng queue memory đơn thuần chỉ trì hoãn vấn đề.

### 13.4. Giới hạn của công thức

Trong thực tế, send rate biến động theo số active shards, DNS/TLS/proxy, batch size, compression, 429/5xx backoff, receiver limits, WAL reader lag, TSDB disk pressure và HA replication. Kết quả 40 giây là **mốc dự toán**, không phải cam kết hồi phục. Mốc thật phải đo từ T2 đến khi raw samples T1–T2 có đủ ở receiver.

### 13.5. Dự toán WAL và disk bằng số đo thực

Không có một hằng số `bytes_per_sample` đáng tin cho mọi WAL/native histogram. Người học nên đo dung lượng **volume lab** trước outage, tốc độ tăng trong outage, tình trạng free disk và sau khi replay. So với `R×D` cùng sample type/series churn để dự toán.

**Không đọc/sửa WAL binary để chứng minh replay; không xóa files trong WAL của process đang chạy**. Khi disk pressure, ưu tiên khôi phục receiver và giảm tải theo policy.

### 13.6. Nhiều remote destinations

Prometheus có thể gửi tới nhiều endpoints:

```yaml
remote_write:
  - name: central-a
    url: https://a.example.invalid/api/v1/write
  - name: central-b
    url: https://b.example.invalid/api/v1/write
```

Mỗi destination có queues/authorization riêng. Khi một endpoint down, endpoint còn lại có thể tiếp tục gửi nhưng tổng RAM/CPU/network cost tăng. Xem metrics theo `remote_name/url`, không cộng tất cả `samples_pending` rồi suy queue nào bị lỗi. Lab chỉ dùng **một** receiver.

## 14. Giám sát độ tin cậy pipeline bằng PromQL và cảnh báo

### 14.1. Ba lớp cần theo dõi

1. **Scrape tại nguồn**: `up{job="sender-self"}` trên sender server hoặc Agent Targets.
2. **Forwarding status**: timestamp gửi thành công, pending, retry, non-retryable errors/drops.
3. **Dữ liệu tại đích**: raw samples nhận được trong T1–T2 và sau T2 ở receiver.

Mỗi lớp phải được quan sát từ đúng chỗ. Khi receiver hoàn toàn down, một alert chạy **chỉ trên receiver** có thể không phát hiện được chính outage đó.

### 14.2. Lag và các counter

Trên local server sender:

```promql
time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
```

```promql
increase(prometheus_remote_storage_samples_retried_total[5m])
```

```promql
increase(prometheus_remote_storage_samples_failed_total[5m])
```

```promql
increase(prometheus_remote_storage_samples_dropped_total[5m])
```

Nếu có nhiều remote destinations, thêm matcher theo labels thực của metric. Đọc `/metrics` để xác minh label names; không dùng một selector rỗng làm bằng chứng queue khỏe.

### 14.3. Rule gợi ý cho server mode

**Đây là mảnh standalone rule YAML dành cho Prometheus server, không đưa vào `agent.yml`:**

```yaml
groups:
  - name: remote-write-health
    interval: 30s
    rules:
      - alert: PrometheusRemoteWriteLagging
        expr: |
          (
            time() - prometheus_remote_storage_queue_highest_sent_timestamp_seconds
          ) > 120
          and
          (
            prometheus_remote_storage_queue_highest_sent_timestamp_seconds > 0
          )
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: 'Remote write queue lagging for {{ $labels.instance }}'
          description: 'Inspect sender WAL, retries, remote receiver and raw sample timestamps.'
```

Ngưỡng 120s/2m là **minh họa**, không phải SLA chung; một outage 45 giây có thể không kích hoạt cảnh báo này. Nếu sender mất hẳn, metric cũng vắng nên rule có thể im lặng; cần thêm expected-series/source-target monitoring độc lập. Khi Agent mode, rule phải chạy tại **hệ thống giám sát khác**, vì Agent không có rules engine.

### 14.4. Vì sao alert từ cùng remote backend có lỗ hổng?

Khi remote receiver down, metric `prometheus_remote_storage_samples_pending` của Agent cũng không được gửi tới backend ấy. Nếu alert đánh giá **chỉ ở backend đó**, nó không nhận được evidence mới. Thiết kế production có thể cần:

- Một monitoring plane độc lập scrape sender/Agent trực tiếp.
- Synthetic checks ngoài remote backend cho receiver readiness/query.
- Out-of-band alert cho disk/Agent process health.
- Một remote write destination thứ hai có mục đích dự phòng và quota riêng.

**Không coi remote write retry là một hệ thống paging tự hoạt động trong outage của chính nó.**

### 14.5. Không biến `No Data` thành zero

Biểu thức:

```promql
prometheus_remote_storage_samples_pending or vector(0)
```

có thể thêm một zero **không labels** khi metric gốc vắng. Nếu sender chết hoặc scrape self-metrics mất, dashboard có thể hiện “pending=0” gây hiểu lầm. Cần phân biệt metric vắng, queue không tồn tại và queue thật sự không có pending samples.

### 14.6. Remote success không chứng minh data fidelity

Sender có thể gửi request 2xx nhưng:

- Write relabeling đã loại metric nghiệp vụ.
- Query dùng sai `lab/source_mode` labels.
- Backend nhận thiếu histogram/exemplar do protocol/config.
- Counter values sai units, series collision hoặc target bị drop.

Do đó alert queue khỏe chỉ là một layer; raw metric names, timestamps, label shape và rules/SLO vẫn cần kiểm chứng riêng ở receiver.

## 15. Bảo mật, cách ly và quản lý tài nguyên

### 15.1. Vì sao không mở remote-write receiver công khai?

Receiver chấp nhận HTTP POST chứa series/labels/timestamps; kẻ không được phép có thể gửi dữ liệu giả làm sai dashboard/SLO, tạo hàng triệu unique series làm đầy TSDB hoặc đẩy PII vào labels/remote retention.

Vì thế `--web.enable-remote-write-receiver` phải được bảo vệ bằng network policy, TLS/auth/tenant limits nếu dùng ngoài lab. Trong Compose, host port chỉ bind loopback và receiver chỉ nhận từ container network riêng. Điều này **không** có nghĩa không cần bảo mật nếu chuyển sang hạ tầng shared.

### 15.2. Không đưa secrets vào Markdown/git/ticket

Nếu provider yêu cầu:

```yaml
authorization:
  type: Bearer
  credentials_file: /etc/prometheus/secrets/remote-token
```

Secret path phải tồn tại **trong container sender** và được mount theo policy; không ghi token thật vào YAML, Git, shell history hoặc ticket. Khi điều tra 401, không dump `Authorization` headers, không tắt TLS verification và không dùng tài khoản admin để ghi metrics.

### 15.3. Bảo vệ dữ liệu metrics khỏi high cardinality

Không đưa các nhãn sau vào remote write:

```text
user_id
request_id
order_id
email
full_url_with_token
session_id
```

Remote write chuyển cả metric labels sang hệ thống có thể có retention/viewer/tenant policy khác nguồn. Phải kiểm tra privacy, cardinality, quyền xem, chi phí và retention trước khi cho phép gửi data thật.

### 15.4. Disk capacity là một safety control

- Disk full làm sender/Agent không append/scrape được an toàn.
- Agent WAL có min/max retention và truncation, không giữ vô hạn.
- Server WAL có compaction/truncation lifecycle, không giữ mọi samples đến hết TSDB block retention để gửi lại.
- Receiver cũng có disk budget, ingest constraints và retention.

Khi disk pressure bất thường, ưu tiên **khôi phục receiver và giảm tải**. Không xóa WAL hoặc volume đang hoạt động, không tăng retention mà thiếu disk capacity.

### 15.5. Memory/CPU/shards trade-off

| Tăng tham số | Lợi ích có thể có | Rủi ro |
| --- | --- | --- |
| `capacity` | Hấp thụ slow requests ngắn | Tăng RAM per shard |
| `max_shards` | Parallel writes cao hơn | Tăng CPU/RAM/network và overwhelm receiver |
| `max_samples_per_send` | Ít overhead/request | Body/request lớn, receiver timeout |
| `batch_send_deadline` | Tune batching latency | Nhiều requests nhỏ hoặc chậm gửi |
| `max_backoff` | Tránh retry storm khi receiver yếu | Catch-up chậm hơn |
| Scrape interval nhỏ hơn | Freshness tốt hơn | Exporter/WAL/network cost tăng |
| Write relabel filter | Giảm remote ingest | Drop nhầm metric quan trọng |

Tuning phải dựa trên **sender ingest rate, receiver capacity, disk headroom và recovery SLA**, không tăng tất cả knobs khi một receiver lỗi.

### 15.6. Những việc phải được approval riêng

- Gửi remote write data ra backend ngoài tổ chức.
- Bật write receiver trên Prometheus dùng chung.
- Thay auth/token/TLS/tenancy policies.
- Tạo network partition trên Kubernetes production.
- Tăng retry/shards gây thêm tải tới receiver đang quá tải.
- Xóa WAL/TSDB/PVC hoặc backfill dữ liệu thật.
- Kéo dài outage đến WAL retention boundary.

Lab trong bài không tự cấp quyền cho các thao tác này.

## 16. Cleanup và rollback chính xác của một lab có volumes

### 16.1. Khôi phục receiver trước khi cleanup

Nếu receiver vẫn stopped, **start lại trước** và ghi xem replay đã bắt kịp hay chưa:

```bash
docker compose -p prom-rw009 start receiver
```

Kiểm tra Ready, raw sample timestamps và queue; nếu cần giữ bằng chứng cho bài nộp, lưu **chỉ output đã redact** và mốc UTC ở thư mục học tập của người học.

### 16.2. Dừng container lab nhưng giữ volumes

Sau khi ghi evidence, với phương án A:

```bash
docker compose -p prom-rw009 --profile server down
```

Với phương án B:

```bash
docker compose -p prom-rw009 --profile agent down
```

Không có `-v`, nên named volumes của lab vẫn tồn tại. Có thể dùng để kiểm tra lại log/restore session nếu cần. Nhưng nếu bạn chạy lại sender đã có WAL cũ, nó có thể tiếp tục remote send từ trạng thái đã giữ, làm baseline của lần mới **không còn sạch**.

### 16.3. Reset hoàn toàn sandbox — chỉ khi đã xác nhận quyền sở hữu

**Lệnh có xóa dữ liệu lab:**

```bash
docker compose -p prom-rw009 --profile server down -v
```

hoặc nếu vừa dùng Agent:

```bash
docker compose -p prom-rw009 --profile agent down -v
```

Nó xóa **volumes do Compose project quản lý**, bao gồm receiver TSDB và sender/agent WAL của bài lab. **Chỉ thực hiện sau khi chắc chắn project `prom-rw009` không được dùng cho mục đích khác** và đã lưu kết quả cần thiết. Nếu không chắc chắn, **không dùng `-v`**. Không dùng `docker volume prune`, `docker system prune` hay xóa volume theo wildcard.

### 16.4. Không làm “rollback” bằng cách xóa WAL

Nếu receiver không nhận đủ data sau outage, xóa sender WAL để “thử lại từ đầu” sẽ phá bằng chứng và có thể làm mất dữ liệu chưa gửi. Cách rollback an toàn là:

1. Khôi phục receiver/connectivity và cấu hình write đúng.
2. Giữ sender/Agent và volumes ổn định.
3. Chụp logs, queue metrics, raw sample timestamps.
4. Tìm nguyên nhân non-retryable/dropped samples.
5. Chỉ khi đã nghiệm thu/đóng thí nghiệm, clean lab volumes có chủ đích.

Trong production, khôi phục WAL/backfill là một quy trình riêng của storage/monitoring owner.

### 16.5. Kế hoạch khi có sự cố ngoài phạm vi

| Vấn đề | Ưu tiên xử lý |
| --- | --- |
| Container lab dùng quá nhiều CPU/RAM | Start receiver, giảm tải, stop sandbox sender sau khi có evidence |
| Docker host disk gần đầy | Start receiver, ghi ngắn logs, liên hệ owner; không xóa WAL đang chạy |
| Port 19092 conflict | Dừng lab setup, chọn cổng host khác có kiểm chứng |
| Project name trùng workload khác | Không chạy stop/down; đổi project lab riêng |
| Token/URL production bị copy nhầm | Dừng lab, xử lý incident secret/data exposure theo security policy |
| Receiver raw samples thiếu | Ghi FAIL/INCONCLUSIVE, giữ evidence, phân tích queue/relabel/time |

## 17. Runbook điều tra khi lab không cho kết quả mong đợi

### 17.1. Cây quyết định

```mermaid
flowchart TD
    A["Lab result unexpected"] --> B{"Sender/Agent self-scrape UP?"}
    B -->|Không| C["Sửa local exporter port, path,<br/>container health và scrape config"]
    B -->|Có| D{"Receiver đã Ready?"}
    D -->|Không| E["Start receiver, xem logs,<br/>container network và disk"]
    D -->|Có| F{"Remote samples có trên receiver?"}
    F -->|Không| G["Remote URL/protobuf/auth/HTTP status<br/>write relabel/external labels"]
    F -->|Có| H{"Raw timestamps T1-T2 đầy đủ?"}
    H -->|Không| I["Sender WAL/queue drops/age,<br/>receiver rejection, comparison window"]
    H -->|Có| J{"Lag/retries hồi phục?"}
    J -->|Không| K["Receiver throughput/shards/backoff,<br/>disk/CPU/WAL reader lag"]
    J -->|Có| L["PASS theo phạm vi lab<br/>ghi evidence & cleanup"]
```

### 17.2. Khi sender `up=0` sau khi receiver dừng

Trong cấu hình chuẩn, sender self-scrape bằng `127.0.0.1:9090` trong container sender, **không phụ thuộc receiver**. Nếu `up=0`:

- Có phải người học đã dừng nhầm sender hoặc dùng `docker compose down` thay vì `stop receiver`?
- Target self-scrape có đúng port/path không?
- Container sender có restart/OOM/disk full?
- Có phải sender đang chạy Agent mode ở 9095 nhưng config vẫn scrape 9090?

Khi sender bị ngừng scrape, mẫu trong outage **không được tạo**. Không thể dùng Remote Write để “gửi lại mẫu chưa hề được ghi”.

### 17.3. Khi receiver không có series nhưng queue không báo lỗi

Kiểm tra:

- Query selector có `source_mode="server"` hay `source_mode="agent"` đúng lượt chạy không?
- Receiver có đang truy vấn **cùng project/network** không?
- Sender `remote_write.url` trỏ tới `receiver:9090` chứ không phải `127.0.0.1:19092` bên trong container không?
- `write_relabel_configs` có drop job/self-metrics không?
- `external_labels` có bị conflict với metric labels không?
- Có cần chờ thêm batch send/retry cycles không?

Nếu là HTTP 2xx nhưng không có series, xem receiver accepted message type/protobuf, không tự xem 2xx luôn đồng nghĩa dữ liệu đúng.

### 17.4. Khi pending bằng 0 nhưng lag lớn

Đừng kết luận “WAL không còn data” chỉ từ `samples_pending=0`. Có thể:

- Queue chưa được tạo/đã bị gỡ do reload config.
- WAL watcher chưa đọc được samples mới.
- Queue bị chặn và metric pending không phản ánh backlog WAL.
- Sender đã ngừng scrape hoàn toàn.
- Latest sent timestamp gauge chưa khởi tạo hoặc metric selector sai.

So `samples_total`, `highest_sent_timestamp`, sender samples appended, Targets và queue logs. Nếu metric không tồn tại, ghi `NOT OBSERVED` thay vì gán số 0.

### 17.5. Khi retry counter không tăng trong 45 giây

Không tự kết luận thí nghiệm sai: queue có thể chưa có batches cần gửi tại mốc bạn xem; counters có thể khác tên/version; hoặc sender đã dừng remote write do lỗi non-retryable. Xem request/error logs và highest-sent timestamp cùng receiver state. Nếu cần tăng độ dài quan sát trong **phạm vi dưới một phút**, làm trên sandbox, không bật load generator không giới hạn.

### 17.6. Khi receiver có gap nhưng sender local cũng có gap

Đây có thể là **scrape failure** chứ không phải remote write data loss. Với server-mode, so `up{job="sender-self"}[15m]` raw samples và Targets logs. Nếu sender không thu mẫu tại T1–T2, WAL không có gì để replay. Phân biệt data acquisition failure với transmission failure.

### 17.7. Khi receiver thiếu samples còn sender có đủ

Nghi vấn:

- WAL data quá tuổi/đã truncated, sender bị disk pressure.
- Receiver từ chối vì timestamp/label/schema/duplicate.
- `sample_age_limit` hoặc write relabel drop.
- Remote queue chỉ vừa reconnect, backlog chưa drain.
- Bạn query sai thời gian/end parameter hoặc retention không bao phủ.
- Dữ liệu lọc sai `source_mode/lab/job`.

Đánh dấu FAIL hoặc INCONCLUSIVE, ghi missing timestamps và request-level evidence. Không xóa WAL để che lỗi.

### 17.8. Khi nhận 429/5xx liên tục sau start

Receiver có thể đang quá tải/backpressure. Xem receiver CPU/disk và ingestion errors trước khi tăng shards. Nếu receiver rate-limit, kiểm tra 429 retry policy; nếu lỗi 5xx, sender thường backoff/retry. Nếu R_out < R_in, backlog sẽ không hết. Ưu tiên giải quyết khả năng nhận hoặc giảm traffic có phê duyệt.

## 18. Lab checklist 15 bước có thể giao cho người học

Các bước này tóm gọn toàn bộ **quy trình A** thành một phiếu nghiệm thu dễ theo dõi. Phần B lặp lại với Agent bằng cách thay self-scrape endpoint/nguồn đối chứng như mục 11.

### 18.1. Bước 1 — Xác nhận sandbox

Ghi project name, Docker version, image digest/tag, cổng loopback, quyền sở hữu volumes, giới hạn outage 45 giây và người có quyền start lại receiver. **Không chạy** nếu project trùng production.

### 18.2. Bước 2 — Kiểm tra Compose configuration

Chạy `docker compose -p prom-rw009 config`. Kiểm tra chỉ receiver expose `19092` trên loopback, sender expose `19091`, Agent profile chưa start, và không có real credentials/production URL.

### 18.3. Bước 3 — Promtool static validation

Chạy `promtool check config` trong container tạm theo mục 6.2 cho sender/receiver. Nếu chọn Agent, check `agent.yml`. Ghi exit code; không đánh PASS nếu chưa chạy.

### 18.4. Bước 4 — Start server profile

```bash
docker compose -p prom-rw009 --profile server up -d
docker compose -p prom-rw009 --profile server ps
```

Xác minh không có Agent cùng chạy.

### 18.5. Bước 5 — Baseline sender scrape

Query `up{job="sender-self"}` trên 19091 và Targets API. Yêu cầu `up=1`, không có DNS/TCP/path error. Nếu fail, sửa trước khi tạo outage.

### 18.6. Bước 6 — Baseline receiver series

Query `up{job="sender-self",lab="rw009",source_mode="server"}` trên 19092. Yêu cầu receiver đã có samples thật và Ready.

### 18.7. Bước 7 — Baseline queue

Ghi `samples_pending`, `samples_total`, `samples_retried_total`, `samples_failed_total`, `samples_dropped_total` và `highest_sent_timestamp`. Với missing metric, ghi rõ tên/phiên bản thay vì tự tạo số 0.

### 18.8. Bước 8 — Ghi T1, chỉ stop receiver

```bash
docker compose -p prom-rw009 stop receiver
```

Ghi UTC time và xác nhận sender vẫn Running.

### 18.9. Bước 9 — Quan sát trong outage

Giữ receiver stopped khoảng 45 giây; đo sender Ready/`up`/queue lag, theo dõi errors/logs. Không xóa WAL, stop sender hoặc thay config.

### 18.10. Bước 10 — Start receiver và ghi T2

```bash
docker compose -p prom-rw009 start receiver
```

Ghi T2, xác nhận 19092 `/-/ready` thành công.

### 18.11. Bước 11 — Quan sát recovery của queue

Ghi xu hướng `samples_total`, `highest_sent_timestamp`, `samples_pending` và retry/failed/dropped deltas. Chờ replay theo điều kiện quan sát, không mặc định ngay khi Ready là queue đã drain.

### 18.12. Bước 12 — Đối chiếu raw timestamps T1–T2

Query:

```promql
up{job="sender-self",lab="rw009",source_mode="server"}[15m]
```

trên receiver và:

```promql
up{job="sender-self"}[15m]
```

trên sender. So **sample timestamps gốc** trong đúng khoảng T1≤t<T2. Đây là gate chính.

### 18.13. Bước 13 — Ghi T3 và kết luận

Chỉ ghi T3 khi remote send lag đã gần baseline, receiver có samples từ outage và không có unexpected non-retryable drops. Nếu thiếu evidence, kết luận INCONCLUSIVE thay vì PASS.

### 18.14. Bước 14 — Lặp lại Agent (nếu thuộc phạm vi bài)

Dừng server profile theo mục 11 mà **không** xóa volumes, bật Agent profile. Query 19095 Targets/self-metrics và raw receiver series có `source_mode="agent"`. Không cố gọi local PromQL trên Agent.

### 18.15. Bước 15 — Cleanup có kiểm soát

Start receiver nếu còn stopped. Lưu evidence, sau đó `down` đúng profile/project; chỉ xóa volumes bằng `down -v` **khi thực sự muốn xóa toàn bộ dữ liệu sandbox và đã xác nhận ownership**.

### 18.16. Phiếu hoàn thành lab

```text
PROJECT: prom-rw009
LAB: HANDS-ON-PROJECT-009
MODE: SERVER / AGENT
PROMETHEUS_VERSION:
IMAGE_DIGEST:
OWNER:
APPROVED_OUTAGE_MAX_SECONDS: 60
ACTUAL_OUTAGE_SECONDS:
T0_UTC:
T1_UTC:
T2_UTC:
T3_UTC:
SOURCE_SCRAPE_HEALTH:
RECEIVER_READY_BEFORE_AFTER:
PENDING_BASELINE_OUTAGE_RECOVERY:
RETRY_DELTA:
FAILED_DELTA:
DROPPED_DELTA_AND_REASON:
HIGHEST_SENT_TIMESTAMP_TREND:
SENDER_RAW_TIMESTAMPS_T1_T2:
RECEIVER_RAW_TIMESTAMPS_T1_T2:
MISSING_TIMESTAMP_LIST:
RECOVERY_DELAY_SECONDS:
LIMITATIONS:

COMPOSE_PREFLIGHT: PASS/FAIL/NOT TESTED
CONFIG_VALIDATION: PASS/FAIL/NOT TESTED
SCRAPE_CONTINUITY: PASS/FAIL/NOT TESTED
RETRY_OBSERVATION: PASS/FAIL/NOT TESTED
RECEIVER_RESTART: PASS/FAIL/NOT TESTED
RAW_SAMPLE_REPLAY: PASS/FAIL/NOT TESTED
NON_RETRYABLE_LOSS_CHECK: PASS/FAIL/NOT TESTED
AGENT_VARIANT: PASS/FAIL/N/A/NOT TESTED
SECURITY_AND_ISOLATION: PASS/FAIL/NOT TESTED
CLEANUP: PASS/FAIL/NOT TESTED
FINAL_RESULT: PASS/FAIL/INCONCLUSIVE
```

Không ghi các timestamps/samples tưởng tượng từ bài vào bảng kết quả thực. Lab chỉ hoàn tất kỹ thuật nếu có bằng chứng trên máy người học; bài viết tài liệu không đồng nghĩa lab đã được chạy.

## 19. Case study: sáu kết quả thử nghiệm và cách diễn giải

### 19.1. Case A — Receiver stopped 45 giây, sender server tiếp tục scrape

**Fixture**:

```text
T1: receiver stopped
Sender up: 1 liên tục
Remote failed_total: không tăng
Remote retried_total: tăng
Highest sent timestamp: đứng yên trong outage
T2: receiver started
T3: lag trở lại gần baseline
Receiver raw timestamps T1–T2: có đầy đủ mẫu tương ứng sender
```

**Kết luận:** đây là **PASS cho gián đoạn transport ngắn trong phạm vi lab**. Nó chứng minh sender đã có samples, queue/WAL chuyển được dữ liệu cũ sau reconnect. Không chứng minh zero-loss cho outage nhiều giờ, disk full hoặc remote backend distributed.

### 19.2. Case B — Agent scrape khỏe nhưng local PromQL không hoạt động

**Fixture**:

```text
Agent /-/ready: 200
Agent /api/v1/targets: agent-self health=up
Agent /metrics: remote queue metrics tồn tại
Agent /api/v1/query: không hỗ trợ
Receiver query: up{job="agent-self",source_mode="agent"} có samples
```

**Kết luận:** local query không hỗ trợ là **thiết kế của Agent**, không là lỗi data loss. Dùng receiver raw query và Agent self-metrics/Targets. Nếu cần recording/alerting tại edge, Agent không đáp ứng; dùng server mode hoặc monitoring plane khác.

### 19.3. Case C — Sender trả HTTP 401 vì token sai

**Fixture**:

```text
Sender up: 1
Remote POST: HTTP 401
Receiver available: yes
Remote samples_failed_total: tăng
Receiver data: thiếu mẫu mới
```

**Kết luận:** đây **không** phải gián đoạn có khả năng retry tự giải quyết như TCP refused. Cần sửa machine credential/Secret mount/authorization policy; samples có thể bị drop hoặc không được gửi bù sau khi sửa, tùy retention và handling. Không restart sender liên tục hay tăng shards để “chữa” 401.

### 19.4. Case D — 429 kéo dài vì receiver bị quota-limit

**Fixture**:

```text
Sender ingest: 2.000 samples/s
Receiver accepted throughput: 1.000 samples/s
Remote 429: lặp lại
Backlog: tăng, lag kéo dài
```

**Kết luận:** nếu `R_out<R_in`, backlog không tự giảm; retry mãi có thể gây thêm pressure. Xem `retry_on_http_429`, receiver quotas, batch/shards, admission/rate controls và giảm sample volume có phê duyệt. Không coi một request HTTP 202 ngẫu nhiên là giải quyết xong backlog.

### 19.5. Case E — Queue pending thấp nhưng receiver thiếu raw samples

**Fixture**:

```text
Pending queue: near zero
Sender samples during outage: 5
Receiver historical samples in same period: 3
Dropped total: tăng với reason khác mong đợi
```

**Kết luận:** **FAIL** về data continuity. In-memory queue thấp không phản ánh toàn bộ WAL/history; phải xem dropped reason, sample_age_limit, write relabeling, backend out-of-order/time-window và raw timestamps.

### 19.6. Case F — Receiver restart nhưng Agent volume bị xóa

**Fixture**:

```text
T1: receiver stopped
Agent WAL: chứa samples chưa gửi
Thao tác sai: docker compose down -v
T2: project khởi động lại từ empty volumes
Receiver data: thiếu lịch sử
```

**Kết luận:** đây là **thất thoát do thao tác destructive với WAL/TSDB**, không phải remote write tự bỏ dữ liệu. Không chạy cleanup trước khi nghiệm thu replay; không dùng `down -v` khi chưa xác nhận ownership/bằng chứng và chấp nhận xóa dữ liệu.

### 19.7. So sánh sáu case

| Case | Scrape tại nguồn | Vấn đề chính | Kết quả đúng |
| --- | --- | --- | --- |
| A | UP | Transport down ngắn rồi retry | PASS nếu raw samples T1–T2 có đủ |
| B | UP | Agent không có local query | Không phải lỗi, query receiver |
| C | UP | Auth 401 non-retryable | FAIL tới khi sửa credential và hậu kiểm |
| D | UP | Receiver quá tải/429 | Backlog có thể tăng lâu dài |
| E | UP | Pending thấp nhưng thiếu raw samples | FAIL về data continuity |
| F | Dừng vì destructive action | WAL volume bị xóa | Lỗi quy trình cleanup/data loss |

## 20. Bài tập vận dụng có đáp án

### Bài 1 — Vì sao remote_write không phải scrape?

Ứng dụng có `/metrics`, Prometheus sender có cấu hình `remote_write`. Ai thực hiện GET và ai thực hiện POST?

**Đáp án:** Sender Prometheus GET `/metrics` để scrape. Sau khi append samples, remote write client POST các batches protobuf tới receiver. Remote receiver **không cần tự scrape ứng dụng** để nhận dữ liệu forwarded.

### Bài 2 — `up=1` ở sender có đảm bảo receiver có mẫu không?

**Đáp án:** Không. `up=1` cho biết scrape thành công ở sender. Receiver có thể đang down, remote HTTP 401, write relabel drop data hoặc queue backlog. Cần xem remote queue/send status và receiver raw samples.

### Bài 3 — Vì sao self-scrape phải chạy ở container sender?

**Đáp án:** Để khi stop receiver, nguồn samples vẫn tồn tại. Nếu exporter nằm cùng container receiver, stop receiver đồng thời ngừng tạo metrics, làm sai mục đích thử khả năng gửi bù.

### Bài 4 — Trong sender container, `127.0.0.1:19092` có phải receiver không?

**Đáp án:** Không. `127.0.0.1` là network namespace của container sender; port 19092 được bind ở **host**, còn sender phải gọi `http://receiver:9090/api/v1/write` trong Compose network.

### Bài 5 — Vì sao receiver có `--web.enable-remote-write-receiver`?

**Đáp án:** Flag bật endpoint HTTP nhận Prometheus Remote Write messages, thường ở `/api/v1/write`. Không được bật public production receiver thiếu auth/network controls. Sender không cần flag này để gửi.

### Bài 6 — Chọn profile server hay Agent

Bạn cần chạy recording/alerting rules tại edge khi WAN đứt.

**Đáp án:** Dùng Prometheus server mode có local query/rules, hoặc một alerting plane khác. Agent mode không chạy local PromQL/rules/alerts. Agent phù hợp khi chỉ scrape và forward.

### Bài 7 — Agent không hỗ trợ query local, có phải lỗi không?

**Đáp án:** Không. Agent không có queryable TSDB. Xem Targets và Agent `/metrics` cho scrape/queue status, rồi query receiver để xác minh data đã được ingest.

### Bài 8 — Vì sao sender và Agent không dùng cùng volume?

**Đáp án:** Server TSDB/WAL và Agent WAL có lifecycle/format riêng; dùng chung path có thể làm hỏng/khóa dữ liệu hoặc mất retry evidence. Lab dùng `sender_data` và `agent_data` riêng.

### Bài 9 — Receiver stop 45 giây nhưng sender `up=0`

**Đáp án:** Gián đoạn không còn được cô lập ở remote path. Xem đã stop nhầm sender, self-scrape sai port, Agent đang 9095 nhưng config dùng 9090, disk/CPU/OOM hoặc exporter lỗi. Không kết luận remote_write data loss trước khi sửa scrape.

### Bài 10 — Cần đo những mốc thời gian nào?

**Đáp án:** T0 baseline; T1 receiver đã dừng; T2 receiver khởi động/Ready; T3 dữ liệu gửi bù đã đến và queue lag về mức chấp nhận. Ghi UTC cùng timezone; không đồng nhất T2 với T3.

### Bài 11 — `samples_pending=0` có nghĩa WAL không còn backlog?

**Đáp án:** Không. Pending là samples trong queue memory; WAL reader có thể bị chặn hoặc queue đang reset/không tồn tại. So highest-sent timestamp, retries, append metrics và receiver raw samples.

### Bài 12 — Counter retry trở về 0 sau phục hồi?

**Đáp án:** Không. `prometheus_remote_storage_samples_retried_total` là Counter tích lũy, thường chỉ reset khi process restart. Đánh giá **delta/increase** qua cửa sổ, không chờ nó về 0.

### Bài 13 — Phân biệt `failed_total` và `retried_total`

**Đáp án:** Retried đếm samples gặp lỗi có thể retry; Failed thường đếm non-recoverable failures. Một outage TCP ngắn có thể làm retried tăng mà không tăng failed. Nếu failed tăng, phải xác minh HTTP 4xx/schema/limits, không coi đó là retry bình thường.

### Bài 14 — HTTP 401 sẽ tự được retry như HTTP 503?

**Đáp án:** Không. 401 thường là non-retryable auth error, cần sửa credential/Secret/permissions; 503 thường retryable với backoff. WAL retention không bảo đảm giữ samples đã bị xử lý như non-retryable forever.

### Bài 15 — HTTP 429 có luôn retry không?

**Đáp án:** Không. Prometheus `queue_config.retry_on_http_429` có default false ở các bản tài liệu hiện hành; receiver có thể rate-limit để bảo vệ mình. Cân nhắc bật/tắt theo policy, ingest capacity và version, không tự retry mãi.

### Bài 16 — HTTP 415 sau đổi Remote Write v2

Sender đổi `protobuf_message` sang `io.prometheus.write.v2.Request`, receiver chỉ hiểu v1.

**Đáp án:** Protocol/content negotiation mismatch. Khôi phục sender v1 trong lab hoặc cấu hình receiver chấp nhận v2 theo phiên bản và kiểm thử 2.0 response headers/partial writes. Đừng chỉ tăng max_shards.

### Bài 17 — Tính backlog

Nguồn append 600 samples/s, receiver down 45 giây. Ước lượng số samples mới chưa được gửi?

**Đáp án:** `600 × 45 = 27.000 samples`, giả định rate ổn định và bỏ qua drops/metadata/exemplars. Đây là số lượng mẫu, **không phải bytes disk hoặc RAM cần thiết**.

### Bài 18 — Tính số slots queue

`max_shards=2`, `capacity=2000` và `max_samples_per_send=200`.

**Đáp án:** Rough queue memory sizing `2 × (2000 + 200) = 4400 sample slots`. Nó không đại diện WAL backlog hoặc bytes bộ nhớ thực.

### Bài 19 — Tính thời gian catch-up

Backlog 72.000 samples, ingest 1.200/s, receiver accept 3.000/s.

**Đáp án:** Net drain = `3000 − 1200 = 1800 samples/s`; lý tưởng `72000/1800 = 40 giây`. Thực tế có retry/batch/network throttling nên phải đo T2→T3.

### Bài 20 — Khi nào backlog không thể giảm?

Receiver nhận tối đa 900 samples/s trong khi sender tạo 1.100 samples/s.

**Đáp án:** `R_out < R_in`, backlog tăng khoảng 200 samples/s nếu tốc độ ổn định, chưa kể retries. Tăng RAM queue không giải quyết bottleneck; giảm input hợp lệ hoặc tăng receiver capacity theo policy.

### Bài 21 — Vì sao `query_range` có thể tạo cảm giác không mất mẫu?

**Đáp án:** `query_range` đánh giá expression tại steps; instant selectors có lookback và có thể lặp lại latest sample ở nhiều steps. Để kiểm chứng **raw sample timestamps**, dùng instant query với **range selector** như `up{...}[15m]` để nhận matrix chứa các cặp timestamp/value gốc.

### Bài 22 — Receiver instant query trả `up=1` sau restart

**Đáp án:** Chưa đủ. Đó có thể là sample mới, không chứng minh receiver đã ingest raw samples có timestamp trong T1–T2. Lấy range vector raw, so theo timestamps và source identity.

### Bài 23 — So sender và receiver label sets

Sender local có `up{job="sender-self",instance="127.0.0.1:9090"}`, receiver có thêm `lab="rw009",source_mode="server"`.

**Đáp án:** Đây có thể là behavior đúng của `external_labels` khi gửi ra remote. So sample timestamps/metric job/instance và hiểu labels chỉ ở remote; không đòi hai label sets tuyệt đối giống nhau.

### Bài 24 — Time window query không chứa outage

Outage xảy ra 1 giờ trước, bạn query `up[15m]` tại thời điểm hiện tại và không thấy samples T1–T2.

**Đáp án:** Chưa được kết luận mất data. Dùng instant API với `time=...` tại mốc lịch sử phù hợp và range chứa outage, hoặc mở rộng window có kiểm soát; lưu ý retention và query cost.

### Bài 25 — Khi nào nên ghi INCONCLUSIVE?

Sender Agent không có local query và bạn chỉ có receiver raw samples, không có scrape count/logs hay T1/T2 chính xác.

**Đáp án:** Có thể nói receiver đã nhận samples trong một khoảng, nhưng không chứng minh **tất cả** samples đã phát sinh đều được gửi bù. Ghi INCONCLUSIVE và nêu thiếu evidence, không khai zero-loss.

### Bài 26 — Vì sao `down -v` trước khi gửi bù là sai?

**Đáp án:** Lệnh xóa named volumes gồm WAL/receiver TSDB của project Compose. Samples chưa gửi có thể bị xóa vĩnh viễn. Chỉ cleanup sau khi đã đo/ghi bằng chứng và xác nhận ownership, không dùng trên production.

### Bài 27 — Giữ receiver down đến nhiều giờ để test retention?

**Đáp án:** Không trong bài lab này. WAL retention/compaction phụ thuộc version/config, disk capacity, sample_age_limit và sender mode; kéo dài nhiều giờ có nguy cơ mất dữ liệu/disk pressure. Bài giới hạn 45–60 giây, chỉ phân tích lý thuyết về giới hạn dài.

### Bài 28 — Agent max WAL retention mặc định có luôn 2h?

**Đáp án:** Không. Một số trang giới thiệu Agent lịch sử nói buffer 2h, nhưng tài liệu CLI mới có `--storage.agent.retention.max-time=4h` theo bản mới. Kiểm tra binary thực, flags và lifecycle; không dùng một con số chung làm SLA replay.

### Bài 29 — Cách kiểm chứng nguồn thật của series

Receiver có series `up{job="sender-self",lab="rw009",source_mode="server"}` dù receiver config `scrape_configs: []`.

**Đáp án:** Series có thể đến qua `remote_write` từ sender, với labels external. Receiver không cần tự scrape. Xem label identity, sender config và raw timestamps, không suy receiver đã scrape trực tiếp.

### Bài 30 — Chọn thước đo để cảnh báo WAL lag

Bạn chỉ xem `prometheus_remote_storage_samples_pending` và thấy luôn bằng 0.

**Đáp án:** Chưa đủ. Kết hợp queue highest sent timestamp so với `time()`, retries/failures/drops, sender scrape health, WAL watcher lag (nếu metric tồn tại) và receiver raw timestamps. Pending không bao trùm toàn bộ WAL backlog.

### Bài 31 — Alert chỉ chạy trên backend đang down

Agent gửi metrics queue của mình tới chính receiver đang gián đoạn; remote alert engine duy nhất cũng nằm ở đó.

**Đáp án:** Đây là điểm mù observability. Khi receiver down, metrics cảnh báo cũng không đến nơi hoặc không được đánh giá. Cần independent monitoring plane hoặc synthetic health check/alert riêng.

### Bài 32 — Có nên bỏ `sample_age_limit` không?

Một queue thiếu dữ liệu vì `sample_age_limit: 30s` và outage kéo dài 45s.

**Đáp án:** Mẫu quá 30 giây có thể bị chủ động drop, dù WAL còn dữ liệu. Trong lab không đặt age limit để quan sát retry ngắn. Trong production, chọn limit dựa retention, replay SLA và receiver backfill window; không mặc định vô hạn sẽ an toàn cho mọi backend.

### Bài 33 — Backfill từ local TSDB có tự xảy ra không?

Sender server giữ local TSDB 15 ngày; receiver down 5 giờ. Bạn muốn remote_write tự phát tất cả samples trong 5 giờ.

**Đáp án:** **Không được bảo đảm**. Remote write queue đọc WAL và chịu WAL compaction/truncation; local TSDB block retention 15 ngày không đảm bảo replay được các mẫu đã rời WAL. Cần kiểm tra version/WAL age/loss evidence và thiết kế backfill riêng nếu backend support.

### Bài 34 — Đổi protobuf_message khi chưa kiểm thử

Bạn muốn bật `io.prometheus.write.v2.Request` để gửi metadata/native histograms khi receiver chỉ có default `prometheus.WriteRequest`.

**Đáp án:** Không tự đổi. Phải xác minh receiver accepted messages và response headers 2.0, xử lý partial writes/error codes, đồng thời test compatibility. Lab chính giữ v1.

### Bài 35 — Thiết kế báo cáo chuẩn về controlled outage

**Đáp án:** Gồm: project owner, version, unique ports/volumes, baseline sender/receiver/queue, T1–T2 outage duration, scrape continuity, queue retry/failed/dropped deltas, highest-sent lag, receiver raw sample timestamp comparison, T3 recovery, rollback/cleanup evidence, limitations và status PASS/FAIL/INCONCLUSIVE. Không đưa token hoặc endpoint production vào evidence.

## 21. Checklist Go/No-go và tiêu chí nghiệm thu thực hành

| Hạng mục | Câu hỏi nghiệm thu | Bằng chứng mong đợi |
| --- | --- | --- |
| Lab isolated? | Đúng Docker project riêng? | Project name/containers/owner |
| No production target? | Remote URL chỉ là `receiver:9090` sandbox? | Rendered config |
| Host port bound locally? | Chỉ `127.0.0.1`? | Docker port mappings |
| Image version pinned? | Tag/digest có thể tái lập? | `docker image inspect` |
| Same sender/receiver protocol? | V1 message được receiver nhận? | Config + baseline samples |
| Receiver write enabled? | Có `--web.enable-remote-write-receiver`? | Command/API |
| Volumes separate? | Receiver, server, Agent mỗi mode riêng? | Compose config |
| No leaked secrets? | Không có token thật trong files/logs? | Security review |
| Compose syntax valid? | `docker compose config` PASS? | Exit code |
| Prometheus YAML valid? | `promtool check config` PASS? | Exit code |
| Sender Ready? | 19091 `/-/ready` thành công? | HTTP probe |
| Scrape active? | `up{job="sender-self"}=1`? | Local query |
| Receiver Ready before outage? | 19092 `/-/ready` thành công? | HTTP probe |
| Baseline series remote? | Có `lab/source_mode=server`? | Receiver query |
| T0 recorded? | Timestamp UTC trước outage? | Evidence |
| Queue metrics present? | Pending/retry/failed/dropped/last sent? | Sender self-metrics |
| Wrong metrics names avoided? | Đã xem labels/name version thực? | `/metrics` output |
| T1 recorded? | Receiver stopped thật, sender không stop? | Compose status + UTC |
| Outage bounded? | Dưới thời hạn đã phê duyệt? | T1–T2 |
| Sender continued scraping? | Raw local samples trong outage? | Sender range-vector query |
| Retry/backlog observed? | Có log/metrics phù hợp? | Queue changes |
| Pending interpreted safely? | Không equate pending=0 với WAL empty? | Analysis notes |
| T2 recorded? | Receiver restarted và Ready? | Compose + readiness |
| No sender restart? | Sender/WAL vẫn liên tục? | Container status |
| Replay observed? | Samples_total/last sent tiến trở lại? | Queue metrics |
| No unexpected failures? | `failed_total` delta hợp lý? | Counter deltas |
| No unexpected drops? | `dropped_total` delta + reason? | Counter labels |
| Historical window selected? | Query window bao phủ T1–T2? | Range selector/time |
| Raw timestamps compared? | Có mẫu gốc trong outage? | Sender vs receiver |
| No query_range illusion? | Không chỉ dùng step evaluations? | Raw matrix result |
| Recovery caught up? | T3 và lag về ngưỡng baseline? | Time-series evidence |
| Agent test separated? | Không chạy server và Agent cùng lúc? | Profile/Compose ps |
| Agent no local query? | Dùng Targets/self-metrics và receiver query? | Correct method |
| Agent WAL separate? | `agent_data` không chung server TSDB? | Compose config |
| Agent retention understood? | Binary help/flags đã ghi? | Version evidence |
| Security boundaries kept? | Không mở public receiver/disable TLS ngoài lab? | Config review |
| Capacity bounded? | Queue/shards/disk/RAM được giới hạn? | Resource evidence |
| Failure classification? | Phân biệt network/5xx vs 401/400/429? | Runbook |
| Rollback owner? | Ai có quyền start receiver/stop lab? | Owner fields |
| Cleanup safe? | `down -v` chỉ khi đã xác nhận project lab? | Review/exit status |
| Limitation stated? | Không suy production HA từ lab 2 containers? | Report limitations |
| PASS honest? | Những bước chưa chạy ghi NOT TESTED? | Evidence fields |

### 21.1. Tiêu chí PASS của phương án A

Một lượt thử đủ bằng chứng cần:

1. **Preflight:** cấu hình hợp lệ, sender/receiver Ready và baseline receiver có samples.
2. **Outage isolation:** receiver stopped ngắn, sender không stop và raw local self-scrape vẫn có samples.
3. **Retry/recovery:** remote queue có bằng chứng gián đoạn và hồi phục, không có unexpected permanent drops.
4. **Raw replay:** các samples sender tạo trong T1–T2 đã được receiver lưu sau khôi phục, so theo timestamps và identity thực.
5. **Safety:** giới hạn thời gian, đúng project, không lộ credentials, volumes không bị xóa khi còn cần.
6. **Clean handoff:** có T0/T1/T2/T3, logs/queries, limitations và cleanup plan.

Nếu thiếu điều kiện 4, **không được đánh PASS về gửi bù** dù mọi container đều Running.

### 21.2. Tiêu chí PASS của phương án B

Với Agent mode:

1. Agent Targets/self-metrics chứng minh scrape và remote queue tồn tại.
2. Receiver nhận `job="agent-self",source_mode="agent"` trước outage.
3. Agent tiếp tục scrape khi receiver stopped.
4. Receiver nhận raw samples có timestamp trong khoảng outage sau restart.
5. Agent WAL và retention controls không bị xóa/đè, không phát sinh unexpected drops.
6. Báo cáo nêu rõ **không có local PromQL trên Agent**; nếu không có nguồn đối chứng scrape timestamp độc lập, kết luận giới hạn ở những gì thực sự chứng minh được.

### 21.3. Dạng quyết định cuối

```text
If preflight FAIL         => NO-GO, do not induce outage
If isolation FAIL         => FAIL, do not interpret remote replay
If scrape source FAIL     => FAIL/INCONCLUSIVE for remote-only outage
If receiver recovery FAIL => restore receiver first, keep evidence
If raw replay incomplete  => FAIL or INCONCLUSIVE, investigate
If metrics absent         => NOT TESTED until source verified
If all critical checks PASS => PASS within short-outage lab scope
```

Một kết quả lab PASS không phải giấy chứng nhận **zero-data-loss SLA của production**. Hệ thống thật có nhiều senders, shards, receivers, auth, throttling, quotas, storage policies và các kiểu outage khác chưa được bài này thử.

## 22. Tổng kết và tài liệu tham khảo

### 22.1. Sáu bài học phải nhớ

1. **Scrape và remote_write là hai đường độc lập.** Sender có thể `up=1` khi receiver down; không dùng `up` một mình để chứng minh dữ liệu đã đến backend.
2. **Queue memory không bằng WAL backlog.** Pending phẳng/0 không nói toàn bộ dữ liệu đã gửi; phải xem WAL/last-sent timestamp và raw receiver samples.
3. **Retry chỉ có ý nghĩa khi lỗi có thể khôi phục.** TCP/5xx thường retry; 401/403/400 và 429 có semantics khác, không sửa bằng cách tăng shards.
4. **Gián đoạn ngắn không bảo đảm zero loss trong mọi hoàn cảnh.** WAL retention, disk, sample_age_limit, write relabeling, receiver reject và protocol đều có thể làm thiếu dữ liệu.
5. **Agent mode không có local PromQL/rules.** Dùng Agent khi chỉ scrape/forward và có monitoring/backend độc lập; đừng cố dùng query API như server.
6. **Muốn chứng minh replay, đối chiếu sample timestamps.** Một instant query có sample mới sau restart không cho biết chuyện gì xảy ra giữa T1–T2.

### 22.2. Kiến trúc gói gọn

```text
                    PROMETHEUS REMOTE WRITE LAB

     self /metrics
           |
       HTTP scrape
           |
    SERVER TSDB / AGENT WAL
           |
      remote_write queue
         |        |
       WAL       retry/backoff
         |        |
         +-- HTTP POST --> Receiver /api/v1/write
                             |
                             v
                        Receiver TSDB
                             |
                             v
                     raw sample timestamps
                         T1 ---- T2
                             |
                           PASS?
```

### 22.3. Tài liệu tham khảo chính thức

- [Prometheus — Agent Mode](https://prometheus.io/docs/prometheus/latest/prometheus_agent/): mục tiêu Agent, local query/rules bị tắt, Agent WAL và remote forwarding.
- [Prometheus — Prometheus CLI](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--agent`, `--storage.agent.path`, Agent retention min/max, remote-write receiver flag.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `remote_write`, `queue_config`, auth/TLS, write relabel, timeout, protobuf message.
- [Prometheus — Remote Write tuning](https://prometheus.io/docs/practices/remote_write/): WAL reader, shards/queue capacity, backlog, memory, retries và WAL loss boundaries.
- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB/WAL/remote-write receiver behavior, storage/retention.
- [Prometheus — Remote Write 1.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec/): message semantics, HTTP statuses, retries/backoff và ordering.
- [Prometheus — Remote Write 2.0 specification](https://prometheus.io/docs/specs/prw/remote_write_spec_2_0/): new protobuf message, response headers, partial writes và interoperability caveats.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): instant/range vector, lookback, raw sample selector semantics.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/query`, targets/status/config, query_range vs instant.
- [Prometheus — Jobs and instances](https://prometheus.io/docs/concepts/jobs_instances/): `up`, per-target scrape status/metrics.
- [Prometheus — Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): alert evaluation, `for`, missing series caveats.
- [Prometheus — Security model](https://prometheus.io/docs/operating/security/): trust boundary, unsecured endpoints và data exposure risks.
- [Prometheus — promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): check config/rules, test rules, binary validation.
- [Prometheus — Migration guide (3.x)](https://prometheus.io/docs/prometheus/3.10/migration/): `--agent` và `--web.enable-remote-write-receiver` thay feature flags cũ.
- [Docker Docs — Compose profiles](https://docs.docker.com/compose/how-tos/profiles/): khởi động profile server/agent riêng.
- [Docker Docs — Compose lifecycle](https://docs.docker.com/reference/cli/docker/compose/down/): `down`/`down --volumes` và tác động đến volumes.
- [Grafana — Prometheus datasource](https://grafana.com/docs/grafana/latest/datasources/prometheus/): query backend và hiển thị series từ receiver.

### 22.4. Tiêu chí hoàn thành học thuật

Người học thực sự nắm được bài khi có thể tự:

- Giải thích khác biệt giữa scrape, WAL, queue/shards và receiver TSDB.
- Khởi tạo lab bằng hai Compose profiles với đúng host/container ports và volumes riêng.
- Tạo outage **chỉ receiver** dưới thời gian đã định, khôi phục và ghi T1/T2/T3.
- Chứng minh sender vẫn scrape khi remote down và đo retries/last sent timestamp.
- Query raw range-vector samples để xác minh receiver nhận lại timestamps thuộc outage.
- Tính toán backlog và theoretical drain time, hiểu vì sao pending không phải WAL backlog.
- Phân biệt khả năng retry của 5xx, 429, 401/403, 400 và protocol mismatch.
- Giải thích Agent mode không query/alert local, chọn monitoring plane độc lập.
- Dọn môi trường mà không xóa dữ liệu hoặc container ngoài lab.
- Viết báo cáo rõ PASS/FAIL/INCONCLUSIVE, không hứa zero-loss production khi chưa test.

**Kết luận:** Controlled outage test chỉ hữu ích khi **giữ nguồn scrape hoạt động, giới hạn blast radius và đo dữ liệu theo timestamp gốc**. `remote_write` và Agent mode có khả năng đệm/gửi bù khi receiver mất kết nối ngắn, nhưng đó là hành vi phải **quan sát và kiểm chứng theo cấu hình, phiên bản và giới hạn WAL cụ thể**, không phải một cam kết dữ liệu bất biến.
