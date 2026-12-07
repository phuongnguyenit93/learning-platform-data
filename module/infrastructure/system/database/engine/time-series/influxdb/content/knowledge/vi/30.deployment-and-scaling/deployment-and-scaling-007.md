# Vai trò các nút, bản sao đọc và compaction trong InfluxDB 3 Enterprise

## Mục tiêu và phạm vi

InfluxDB 3 Enterprise cho phép tách một cluster thành các node chuyên trách để tăng thông lượng ghi, mở rộng truy vấn và cô lập tác vụ compaction. Mỗi node chạy một hoặc nhiều mode; các node trong cùng cluster cùng truy cập một object store nhưng đảm nhận các nhiệm vụ khác nhau.

Bài học tập trung vào ba khái niệm:

- **Node roles/modes:** `ingest`, `query`, `compact` và `process` xác định subprocess mà một node chạy.
- **Read replicas:** query nodes nhận WAL từ ingest nodes để phục vụ truy vấn mà không nhận write trực tiếp.
- **Compaction:** tiến trình nền tổ chức dữ liệu đã persist thành các file/layout phù hợp cho truy vấn dài hạn.

Các ví dụ lấy InfluxDB 3 Enterprise 3.11+ và 3.12 làm mốc cho upgraded storage engine. Cluster cũ vẫn có thể chạy Parquet engine; nâng binary không tự động chuyển storage engine. Giới hạn compaction và một số option khác nhau giữa hai engine, vì vậy cần xác định storage mode trước khi triển khai.

Sau bài học, bạn có thể chọn mode cho từng node, thiết kế cluster có ingest nodes/read replicas/compactor, hiểu cách query node bắt kịp WAL, scale đúng workload và theo dõi replica lag cũng như compaction backlog.

## 1. Kiến trúc cluster nhiều node

### 1.1. Shared object store là nền tảng chung

InfluxDB 3 Enterprise sử dụng kiến trúc diskless: dữ liệu bền vững nằm trong object storage dùng chung. Các node thuộc cùng cluster phải trỏ đến cùng object store, cùng bucket/container và cùng `cluster-id`. Mỗi node có `node-id` riêng để phân biệt trạng thái và đường dẫn dữ liệu.

Các object store thường dùng:

- Amazon S3 hoặc S3-compatible storage như MinIO.
- Azure Blob Storage.
- Google Cloud Storage.

Object store `file` chỉ hỗ trợ single-node deployment. Không chia sẻ cùng `--data-dir` giữa nhiều node, kể cả qua network filesystem. Khi mở rộng thành cluster, dùng object store được hỗ trợ và cấu hình nhất quán cho mọi node.

### 1.2. Mỗi node là một tập hợp capabilities

Lệnh `influxdb3 serve --mode` quyết định node chạy subprocess nào:

| Mode nếu chạy riêng | Nhiệm vụ | Nhận write? | Chạy data query? |
|---|---|---:|---:|
| `ingest` | Nhận request ghi, parse Line Protocol, ghi WAL | Có | Không |
| `query` | Thực thi SQL/InfluxQL và trả dữ liệu | Không | Có |
| `compact` | Chạy compactor, tổ chức dữ liệu trong object storage | Không | Không |
| `process` | Chạy Processing Engine plugins theo trigger | Không | Không |
| `all` | Chạy mọi capabilities | Có | Có |

Một node có thể ghép nhiều mode, ví dụ `ingest,query` hoặc `query,compact`; khi ghép mode, node có tổng capabilities của các mode đó. `all` là lựa chọn mặc định cho single-node Enterprise. Trong multi-node cluster, dùng mode tường minh; replication và catalog refresh không được thiết kế cho all-mode nodes.

`process` là vai trò tùy chọn. Nên đặt Processing Engine trên process node riêng để plugin không cạnh tranh CPU và RAM với ingest, query hoặc compaction. Node chạy `process` phải có `--plugin-dir`; không đặt plugin directory trên các node không được phép chạy plugin.

### 1.3. Node mode không đồng nghĩa với máy chủ vật lý

Mode là capability của process InfluxDB, không phải nhãn phần cứng. Một máy mạnh có thể chạy `ingest,query`; một máy khác chỉ chạy `compact`. Khi workload tăng, có thể tách mode thành các node riêng mà không đổi mô hình dữ liệu ứng dụng.

Trong multi-node cluster:

- `cluster-id` giống nhau trên mọi node.
- `node-id` duy nhất.
- Mọi node kết nối cùng object store và bucket/container.
- Dùng endpoint nội bộ ổn định khi tính năng cần internode communication.
- Không gửi request vào node không có mode xử lý request đó.

## 2. Vai trò của ingest nodes

Ingest node xử lý đường ghi. Nó nhận Line Protocol hoặc write API, xác thực và parse dữ liệu, sau đó ghi write vào WAL theo durability configuration của cluster.

Tách ingest giúp phân phối nhiều writer/Telegraf agents, cô lập CPU/IO dành cho parse và WAL flush khỏi truy vấn phân tích, scale write path bằng cách thêm node và quan sát đường ghi độc lập.

### 2.1. Cấu hình ingest node

Ví dụ một ingest node trên S3:

```bash
influxdb3 serve \
  --node-id ingest-01 \
  --cluster-id prod-cluster \
  --mode ingest \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --aws-access-key-id AWS_ACCESS_KEY_ID \
  --aws-secret-access-key AWS_SECRET_ACCESS_KEY \
  --http-bind 0.0.0.0:8181
```

Các chuỗi credential là placeholder. Trong production, cấp secret bằng secret manager hoặc cơ chế environment của nền tảng triển khai; không commit access key vào repository hoặc file cấu hình dùng chung.

Mỗi ingest node cần một `node-id` khác nhau. Không tạo hai node cùng `node-id` để giả lập replica; mỗi node phải có identity riêng.

### 2.2. Phân phối write traffic

Đưa các ingest nodes vào write load balancer. Client gửi write đến endpoint của nhóm ingest; không gửi write đến query-only hoặc compact-only node.

Có thể phân phối theo round-robin hoặc thuật toán phù hợp với hạ tầng. Cấu hình health check để load balancer loại node không sẵn sàng và đưa node trở lại pool sau khi phục hồi.

Batch write hợp lý giúp giảm overhead mỗi HTTP request. Nếu có nhiều writer đồng thời, theo dõi IO thread utilization, write latency, WAL flush và lỗi 429/5xx trước khi tăng số node.

## 3. Vai trò của query nodes và read replicas

Query node thực thi truy vấn và trả kết quả. Trong kiến trúc workload isolation, query node thường chạy `--mode=query`, nhận query traffic từ read load balancer và nhận WAL replication từ ingest nodes.

Một read replica:

- Đọc dữ liệu đã persist trong object store chung.
- Theo dõi WAL mới từ ingest nodes và nạp dữ liệu replica để query có thể nhìn thấy write gần đây.
- Phục vụ query mà không nhận write từ ứng dụng.
- Có thể thêm theo chiều ngang khi số truy vấn hoặc độ phức tạp phân tích tăng.

Read replica không phải một bản copy vật lý độc lập của toàn bộ bucket. Các node chia sẻ object storage; replica state và WAL buffer giúp query node bắt kịp các write mới. Vì replication có chu kỳ và hàng đợi, query node có thể tạm thời chậm hơn ingest node.

### 3.1. Đường đi của dữ liệu tới read replica

```mermaid
flowchart LR
    W["Applications / Telegraf"] --> LBW["Write load balancer"]
    LBW --> I1["Ingest node 1"]
    LBW --> I2["Ingest node 2"]
    I1 --> O["Shared object store"]
    I2 --> O
    O --> R1["Query node 1"]
    O --> R2["Query node 2"]
    O --> C["Compactor"]
    Q["Applications / Dashboards"] --> LBR["Read load balancer"]
    LBR --> R1
    LBR --> R2
    C --> O
```

Ingest nodes ghi WAL và metadata cần thiết vào object store. Query nodes kiểm tra WAL mới, fetch và merge dữ liệu replica vào buffer cục bộ. Compactor tổ chức dữ liệu đã persist thành các file phù hợp với storage engine. Query nodes đọc dữ liệu từ object store và dữ liệu WAL đã replica.

### 3.2. Chỉ định query endpoint

Ví dụ query vào một query node cụ thể:

```bash
influxdb3 query \
  --host http://query-01.example.internal:8181 \
  --token QUERY_DATABASE_TOKEN \
  --database telemetry \
  "SELECT time, temperature FROM sensor_readings ORDER BY time DESC LIMIT 20"
```

Token phải có quyền query database tương ứng. Trong production, dùng HTTPS/TLS và endpoint nội bộ được bảo vệ.

Nếu query gửi vào node không chạy `query` mode, node sẽ từ chối data query (HTTP 405). System-table queries có thể vẫn được xử lý tùy storage engine/version, nhưng không dùng điều đó làm lý do gửi workload ứng dụng tới sai node role.

### 3.3. Read-after-write và replica lag

Query node cần thời gian để phát hiện WAL mới, fetch các file cần thiết và merge replica buffer. Vì vậy, một query được gửi ngay sau write có thể đến query node trước khi replica đã bắt kịp. Không nên mặc định coi read replica là đồng bộ tức thời.

Nếu ứng dụng yêu cầu đọc ngay dữ liệu vừa ghi:

- Định tuyến read-after-write về ingest node có cả `query` mode, nếu node được cấu hình chạy `ingest,query`.
- Hoặc chờ đến khi query node bắt kịp replication state theo cơ chế quan sát của deployment.
- Không giả định round-robin giữa nhiều query nodes sẽ luôn trả cùng một trạng thái dữ liệu tại mọi thời điểm.

Với dashboard và phân tích có độ trễ chấp nhận được, query nodes riêng giúp cách ly workload hiệu quả. Với luồng cần đọc ngay dữ liệu vừa ghi, hãy thiết kế đường định tuyến rõ ràng và kiểm thử độ trễ replica dưới tải thật.

## 4. Cấu hình replication và catch-up của query nodes

Query nodes theo dõi các WAL files mới từ ingest nodes qua object storage. Cấu hình replication ảnh hưởng đến tốc độ bắt kịp, tải mạng và lượng RAM dành cho replica buffer.

Các option trong upgraded storage engine:

| Option | Mặc định | Tác dụng |
|---|---:|---|
| `--replication-interval` | `250ms` | Chu kỳ poll để tìm WAL files mới |
| `--wal-replica-recovery-concurrency` | `8` | Số WAL files fetch song song khi replica khởi động hoặc catch up |
| `--wal-replica-steady-concurrency` | `8` | Số WAL files fetch song song khi replication ổn định |
| `--wal-replica-queue-length` | `100` | Queue giữa fetch WAL và merge vào replica buffer |
| `--wal-replica-recovery-tail-skip-limit` | `128` | Số WAL files thiếu liên tiếp tối đa trước khi dừng recovery |
| `--replica-gen0-load-concurrency` | `16` | Số Gen0 files load song song khi replica khởi động |
| `--replica-max-buffer-size` | 50% RAM khả dụng, tối đa 16 GB | Giới hạn buffer lưu WAL replica trên query node |

Ví dụ tăng concurrency khi query node catch-up chậm:

```bash
influxdb3 serve \
  --node-id query-01 \
  --cluster-id prod-cluster \
  --mode query \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --replication-interval 100ms \
  --wal-replica-recovery-concurrency 16 \
  --wal-replica-steady-concurrency 8 \
  --wal-replica-queue-length 200 \
  --replica-max-buffer-size 8GB
```

Các giá trị trên là ví dụ điều chỉnh, không phải cấu hình mặc định khuyến nghị cho mọi cluster. Tăng concurrency làm tăng khả năng fetch song song nhưng cũng tăng nhu cầu CPU, network, object-store requests và RAM. Đo lag và tài nguyên trước/sau khi đổi.

### 4.1. Recovery concurrency và steady-state concurrency

Hai giai đoạn có đặc tính khác nhau:

- **Recovery/catch-up:** query node khởi động lại, mất kết nối hoặc bị tụt xa cần fetch nhiều WAL files để bắt kịp. Tăng recovery concurrency có thể rút ngắn thời gian bắt kịp nhưng dễ tạo burst tải lên object storage.
- **Steady state:** query node lấy WAL mới theo nhịp ingest. Điều chỉnh steady concurrency và queue length để xử lý đều đặn, tránh queue tăng liên tục.

Nếu queue đầy hoặc replica buffer chạm giới hạn, tăng số query nodes hoặc tăng giới hạn buffer chỉ sau khi xác nhận RAM còn đủ cho query execution và file cache.

### 4.2. Tên option theo thế hệ storage engine

InfluxDB 3 Enterprise 3.11+ dùng upgraded storage engine mặc định cho cluster mới. Cluster bắt đầu từ 3.10 trở xuống tiếp tục dùng Parquet engine cho đến khi chạy storage engine upgrade.

Một số option trong các release upgraded engine cũ có tiền tố `--pt-`. Bảng dưới giúp nhận diện cấu hình legacy và tên thay thế. Từ 3.11, prefix `--pt-` đã bị loại khỏi các option này; các cờ `--pt-*` cũ gây lỗi startup trên upgraded engine hiện hành, và biến môi trường legacy tương ứng bị bỏ qua.

| Tên cũ | Tên hiện hành |
|---|---|
| `--pt-wal-replication-interval` | `--replication-interval` |
| `--pt-wal-replica-queue-size` | `--wal-replica-queue-length` |
| `--pt-wal-replica-recovery-concurrency` | `--wal-replica-recovery-concurrency` |
| `--pt-wal-replica-steady-concurrency` | `--wal-replica-steady-concurrency` |
| `--pt-replica-max-buffer-size` | `--replica-max-buffer-size` |

Trên upgraded storage engine 3.11+, chỉ dùng tên hiện hành ở cột bên phải. Với cluster Parquet engine cũ, hãy dùng option được hỗ trợ bởi binary đang chạy; không suy ra tên hợp lệ chỉ từ một bảng migration. Kiểm tra đúng version và `influxdb3 serve --help-all` trước khi thay option trong service unit hoặc Helm values.

## 5. Compaction làm gì?

Ingest tạo WAL và dữ liệu mới; compaction tổ chức dữ liệu đã persist thành các file phù hợp cho truy vấn dài hạn. Nếu có quá nhiều file nhỏ, query engine phải mở và xử lý nhiều metadata/file fragments hơn. Compaction gộp và sắp xếp dữ liệu, tạo layout ổn định hơn, đồng thời quản lý cleanup các file đã được thay thế theo checkpoint/retention của engine.

Compaction là workload nền nhưng có thể tiêu thụ nhiều CPU, RAM, IO và object-store bandwidth. Nếu chạy chung trên node ingest hoặc query, nó có thể cạnh tranh tài nguyên với write latency và query latency. Dedicated compactor giúp cô lập tác vụ này.

### 5.1. Compactor trên Parquet engine

Với cluster còn dùng Parquet engine:

- Chỉ một node trong cluster được chạy mode có compaction (`compact` hoặc `all`).
- Compactor ghi dữ liệu đã compact vào vị trí dùng chung; nhiều compactor cùng ghi có thể làm hỏng dữ liệu.
- Nên tách compactor thành node riêng nếu ingest/query workload lớn.
- Không bật `compact` trên nhiều node chỉ để tăng throughput khi cluster vẫn dùng Parquet engine.

Tài liệu clustering mô tả compaction Parquet là một writer duy nhất với nhiều reader. Tăng query nodes được, nhưng không nhân bản compactor writer trên Parquet engine.

### 5.2. Compactor trên upgraded storage engine

Với upgraded storage engine:

- Tại một thời điểm chỉ một compact node giữ compactor lease và làm primary.
- Primary lập kế hoạch compaction, phân phối công việc và publish compactor checkpoint.
- Các compact nodes khác có thể ở trạng thái standby; khi primary mất lease, node khác tiếp quản và tiếp tục từ checkpoint.
- Distributed compaction từ Enterprise 3.12 cho phép primary dispatch job sang các compact workers.

Ở mặc định `--compactor-dispatch-target=local`, lease holder tự chạy các job; đây là hành vi giống 3.11 và các release trước. Distributed compaction không tự bật chỉ vì nâng cấp lên 3.12.

## 6. Distributed compaction từ InfluxDB 3 Enterprise 3.12

Distributed compaction là tính năng beta của upgraded storage engine trong Enterprise 3.12. Cluster còn chạy Parquet engine không hỗ trợ tính năng này.

Option `--compactor-dispatch-target` chọn nơi chạy compaction job:

| Giá trị | Hành vi |
|---|---|
| `local` (mặc định) | Chỉ primary/lease holder chạy compaction |
| `remote` | Chỉ compact workers khác chạy; nếu không có worker khả dụng, job chờ |
| `all` | Primary và các compact workers đều có thể chạy job |

### 6.1. Mô hình primary và worker

Primary giữ trách nhiệm lập kế hoạch và publish checkpoint. Worker chỉ thực thi job được dispatch; worker không nhận quyền lập kế hoạch hoặc thay thế trạng thái scheduling của primary.

Để một compact node làm worker:

- Chạy node với `--mode=compact`.
- Cấu hình `--internode-bind-addr` để primary có thể kết nối.
- Nếu node bind vào wildcard address, cấu hình `--conn-info` để quảng bá địa chỉ mà peer thực sự truy cập được.
- Dùng cùng `--compactor-dispatch-target` trên mọi compact node để hành vi không thay đổi bất ngờ khi lease chuyển node.
- Dùng các compact nodes cùng kích thước và cùng giới hạn input budget/concurrent merges.

Ví dụ một compact worker:

```bash
influxdb3 serve \
  --node-id compact-02 \
  --cluster-id prod-cluster \
  --mode compact \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --compactor-dispatch-target all \
  --compactor-input-size-budget 12GB \
  --compactor-max-concurrent-merges 8 \
  --internode-bind-addr 0.0.0.0:8083 \
  --conn-info COMPACT_02_REACHABLE_ADDRESS
```

Đây là ví dụ cấu hình; địa chỉ internode và cơ chế kết nối phải phù hợp mạng của cluster. Nếu không cấu hình địa chỉ internode có thể truy cập, node có thể được phát hiện nhưng không nhận công việc.

### 6.2. Đồng nhất năng lực worker

Primary lập kế hoạch theo capacity nhỏ nhất trong fleet. Nếu compact nodes có `--compactor-input-size-budget` hoặc `--compactor-max-concurrent-merges` khác nhau, scheduler dùng giá trị thấp nhất để lập kế hoạch. Cluster vẫn chạy nhưng throughput bị giới hạn bởi worker yếu nhất.

Khi dùng `remote` hoặc `all`, nên chuẩn hóa CPU/RAM, input budget, concurrent merges, network throughput và internode connectivity.

### 6.3. Xử lý lỗi

- Nếu worker chết hoặc không phản hồi, primary phát hiện heartbeat/dispatch acknowledgement timeout và redispatch job sang worker đủ điều kiện khác.
- Nếu primary chết hoặc mất lease, standby compact node lấy lease, nạp checkpoint và lập lại các công việc chưa commit.
- Nếu worker đang đầy tải hoặc draining, nó có thể từ chối dispatch; primary đưa job trở lại queue.

Với `remote`, không có worker kết nối thì compaction chờ. Chọn `remote` khi muốn tách execution khỏi primary để một job compaction nặng hoặc OOM không kéo scheduler primary xuống cùng. Chọn `all` khi muốn tận dụng cả primary và worker, nhưng cần đo ảnh hưởng tài nguyên.

## 7. Kiến trúc triển khai tham khảo

### 7.1. Cluster nhỏ: hai node HA

Hai node có thể cùng chạy `ingest,query` và cùng ghi vào object store chung; mỗi node cũng là read replica đọc dữ liệu từ object-store directories của node còn lại. Một node trong số đó chạy thêm `compact` nếu dùng Parquet engine. Cả hai cùng dùng một object store và cùng cluster ID.

| Node | Mode | Vai trò |
|---|---|---|
| `node-01` | `ingest,query,compact` | Nhận write, query và compaction |
| `node-02` | `ingest,query` | Nhận write, query; read replica của cluster |

Query vào một trong hai node trả dữ liệu của cả cluster sau khi replica đã bắt kịp. Node 01 chạy compaction. Khi cần tách workload hoặc giảm cạnh tranh tài nguyên, chuyển compaction sang dedicated compactor.

### 7.2. Cluster trung bình: tách ingest, query và compactor

| Node | Số lượng gợi ý | Mode | Traffic |
|---|---:|---|---|
| Ingest | 2 | `ingest` | Write |
| Query | 2 | `query` | Read |
| Compactor | 1 | `compact` | Background only |
| Process (tùy chọn) | 1 | `process` | Plugin/trigger |

Mô hình này cô lập write path và query path, đồng thời đặt compaction trên node riêng. Hai query nodes cùng catch up WAL từ ingest nodes và có thể đặt sau read load balancer.

### 7.3. Cluster lớn: scale theo bottleneck

| Bottleneck | Hành động scale | Điều cần kiểm tra |
|---|---|---|
| Write latency cao, ingest CPU bão hòa | Thêm ingest nodes hoặc tăng IO capacity | Batch size, writer concurrency, WAL flush, object-store latency |
| Query queue dài, CPU DataFusion cao | Thêm query nodes | Replica lag, query concurrency, cache hit rate, memory |
| Compaction backlog tăng | Tăng compactor resources; trên upgraded engine 3.12 beta có thể thêm compact workers | Input budget, worker availability, compaction level/backlog |
| Processing Engine tranh tài nguyên | Tách process node | Plugin CPU/RAM, trigger queue và internode connectivity |
| Object storage là bottleneck | Nâng capacity/throughput hoặc kiểm tra provider configuration | GET/PUT/LIST latency, throttling và network |

Không scale tất cả node cùng lúc theo một tỷ lệ cố định. Tách workload giúp quan sát bottleneck chính xác hơn và tăng đúng loại node.

## 8. Ví dụ triển khai workload isolation

Ví dụ dưới đây minh họa hai ingest nodes, một compactor và hai query nodes. Các node phải cùng `cluster-id`, cùng object store và cùng bucket; mỗi node có `node-id` riêng.

### 8.1. Hai ingest nodes

```bash
# Ingest node 1
influxdb3 serve \
  --node-id ingest-01 \
  --cluster-id prod-cluster \
  --mode ingest \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --http-bind 0.0.0.0:8181

# Ingest node 2
influxdb3 serve \
  --node-id ingest-02 \
  --cluster-id prod-cluster \
  --mode ingest \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --http-bind 0.0.0.0:8181
```

Đưa hai endpoint ingest vào write load balancer. Credential object store được cung cấp qua secret/environment theo provider; không chia sẻ một node ID.

### 8.2. Dedicated compactor

```bash
influxdb3 serve \
  --node-id compact-01 \
  --cluster-id prod-cluster \
  --mode compact \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --http-bind 0.0.0.0:8181
```

Với Parquet engine, chỉ node này được chạy compaction. Với upgraded engine, node này giữ lease và chạy compaction theo mặc định `local`; có thể thêm compact worker nếu đã bật distributed compaction beta trên 3.12.

### 8.3. Hai query nodes

```bash
# Query node 1
influxdb3 serve \
  --node-id query-01 \
  --cluster-id prod-cluster \
  --mode query \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --replica-max-buffer-size 8GB \
  --http-bind 0.0.0.0:8181

# Query node 2
influxdb3 serve \
  --node-id query-02 \
  --cluster-id prod-cluster \
  --mode query \
  --object-store s3 \
  --bucket INFLUXDB_BUCKET \
  --replica-max-buffer-size 8GB \
  --http-bind 0.0.0.0:8181
```

Đưa hai query endpoints vào read load balancer. `--replica-max-buffer-size` là ví dụ cho upgraded storage engine; cân nhắc ngân sách RAM cùng execution memory pool và file cache. Với Parquet engine, kiểm tra đúng option replication được hỗ trợ bởi release đang chạy.

## 9. Phân bổ CPU, RAM và cache theo role

Node roles chỉ giúp cô lập workload khi tài nguyên phù hợp với công việc.

### 9.1. Ingest node

Ingest node cần IO capacity cho HTTP request và Line Protocol parsing. Nếu nhiều writer đồng thời làm IO threads bão hòa, tăng IO threads hoặc thêm ingest node. Với dedicated ingest node, tắt data file cache nếu node không chạy query để dành RAM cho write path.

### 9.2. Query node

Query node cần CPU DataFusion, execution memory và file cache cho workload phân tích. Không dành toàn bộ RAM cho file cache: query execution và replica buffer cũng cần ngân sách.

Trên upgraded engine, `--replica-max-buffer-size` mặc định dùng 50% RAM khả dụng, tối đa 16 GB. Nếu tăng `--file-cache-size`, kiểm tra lại execution memory pool và replica buffer để tổng ngân sách không vượt khả năng máy.

### 9.3. Compactor node

Compactor cần RAM và IO để đọc nhiều file, sort/merge và ghi file đầu ra. `--compactor-input-size-budget` giới hạn tổng bytes đầu vào của các job đang hoạt động; đây là admission control cho scheduler, không phải kích thước toàn bộ dữ liệu cluster.

Nếu compaction chậm, kiểm tra input budget, concurrency, object-store latency và dung lượng cache trước khi chỉ tăng CPU. Nếu Gen0 files tăng liên tục trên upgraded engine, compactor không theo kịp tốc độ write hoặc snapshot đang tạo dữ liệu nhanh hơn năng lực merge.

### 9.4. Khác biệt thread pool giữa hai storage engines

Hướng dẫn phân bổ thread trên clustering page áp dụng cho Parquet engine:

- IO threads xử lý HTTP request và parse Line Protocol.
- DataFusion threads thực thi query, tạo snapshot WAL thành Parquet và compaction.

Trên upgraded storage engine của cluster mới 3.11+, ingest và compaction sử dụng IO runtime; IO và DataFusion runtimes mặc định mỗi loại theo licensed core count. Không sao chép nguyên cấu hình thread tuning Parquet sang upgraded engine. Tham khảo storage engine configuration reference của đúng release.

## 10. Compaction levels và dữ liệu đầu ra

### 10.1. Parquet engine

Parquet engine dùng các thế hệ dữ liệu và compaction schedule theo cấu hình Parquet-era. Compactor gom các file đã persist thành các nhóm có kích thước/thời gian phù hợp, sau đó quản lý cleanup theo checkpoint và retention. Các option cũ như `--compaction-gen2-duration` hoặc `--compaction-multipliers` chỉ nên dùng khi cluster thực sự còn Parquet engine.

Không dùng các option Parquet để điều chỉnh upgraded engine nếu option đó đã bị thay thế hoặc không còn áp dụng.

### 10.2. Upgraded storage engine

Upgraded engine tổ chức dữ liệu qua các cấp compaction L1 đến L4 trong các cửa sổ 24 giờ UTC. Compactor xử lý các run sets, tiến dữ liệu qua các level và cuối cùng tạo layout phù hợp cho truy vấn.

Một số tham số quan trọng:

| Option | Ý nghĩa | Mặc định/tính khả dụng |
|---|---|---|
| `--shard-count` | Số shard mục tiêu mỗi compaction window | `1` |
| `--compactor-input-size-budget` | Tổng bytes đầu vào tối đa cho các job đang hoạt động | 50% system memory lúc startup |
| `--final-compaction-age` | Tuổi của L1-L3 trước khi merge cuối vào L4 | 4h cho time-disjoint layout; 72h cho legacy layout |
| `--compactor-cleanup-cooldown` | Thời gian chờ sau checkpoint publish trước khi cleanup file bị thay thế | 10m |

Không tăng shard count hoặc compaction concurrency chỉ vì CPU còn trống. Đánh giá kích thước file, query pattern, object-store request rate và compaction backlog trước khi điều chỉnh.

## 11. Load balancing và routing

Nên có ít nhất hai service endpoint logic:

| Service | Backend pool | Request |
|---|---|---|
| `influxdb-write` | Ingest nodes | Write API, Line Protocol |
| `influxdb-query` | Query nodes | SQL/InfluxQL, Flight/gRPC nếu triển khai |

Một service riêng cho health/metrics có thể giúp monitoring truy cập từng node mà không đi qua load balancer. Không dùng cùng một pool cho mọi request nếu pool chứa node không có đúng mode.

### 11.1. Health check

- Ingest pool: kiểm tra node nhận được write request hợp lệ theo endpoint/health contract.
- Query pool: kiểm tra node trả lời được query test nhẹ và đã sẵn sàng.
- Compact nodes: theo dõi lease primary, worker connectivity và compaction progress; health HTTP đơn thuần không chứng minh compaction đang theo kịp.

Tránh dùng query nặng làm health probe mỗi vài giây; health check không được trở thành nguồn tải đáng kể.

### 11.2. Read-after-write routing

Nếu một luồng ứng dụng ghi rồi đọc ngay, hãy định tuyến lần đọc đó về ingest node có query mode hoặc có cơ chế đợi replica catch-up. Đừng gửi write vào ingest node rồi gửi read ngay lập tức đến query node ngẫu nhiên mà không tính đến replication delay.

### 11.3. Network và internode

Các node cần truy cập object store và giao tiếp internode khi replication, process node hoặc distributed compaction yêu cầu. Giới hạn network policy theo subnet/port thực tế; không expose internode port ra mạng công cộng.

Khi dùng distributed compaction, cấu hình `--internode-bind-addr` và `--conn-info` nếu địa chỉ bind không phải địa chỉ peer có thể truy cập.

## 12. Theo dõi replica, compaction và node roles

Monitoring phải phân biệt lỗi của node với lỗi của role. Một cluster có thể vẫn trả query nhưng query nodes đang stale; hoặc ingest vẫn khỏe nhưng compactor backlog tăng dần.

### 12.1. Chỉ số ingest

- Write request rate, write errors và response latency.
- IO thread utilization.
- WAL size, WAL flush duration và write buffer pressure.
- Object-store latency/throttling.

### 12.2. Chỉ số query replica

- Thời gian từ WAL mới xuất hiện đến khi query node fetch/merge xong.
- Replica recovery/catch-up concurrency và queue length.
- Replica buffer utilization.
- Số WAL files còn chờ và trạng thái catch-up sau restart.
- Query node lag/stale data dưới tải ghi thực tế.

Nếu query nodes trả stale data, kiểm tra object-store latency và replication trước khi tăng query CPU. Tăng `--wal-replica-steady-concurrency`, giảm `--replication-interval` hoặc tăng queue length có thể giúp catch-up, nhưng cần theo dõi RAM/network và khả năng object store.

### 12.3. Chỉ số compactor

Với distributed compaction, mỗi compact node xuất Prometheus metrics dưới prefix `influxdb3_compactor_` tại `/metrics`.

| Metric | Ý nghĩa |
|---|---|
| `influxdb3_compactor_is_primary` | `1` trên node giữ compactor lease |
| `influxdb3_compactor_lease_version` | Lease term hiện tại |
| `influxdb3_compactor_fleet_workers` | Số worker primary đang tính vào kế hoạch |
| `influxdb3_compactor_worker_discovered` | Worker được phát hiện trong catalog |
| `influxdb3_compactor_worker_connected` | Worker có claim/heartbeat còn hiệu lực |
| `influxdb3_compactor_worker_failures` | Số lần worker chết ngoài kế hoạch |
| `influxdb3_compactor_dispatches_total` | Số job đã dispatch đến worker |
| `influxdb3_compactor_unassigned_output_groups` | Job đang chờ vì không có worker sẵn sàng hoặc còn capacity |

Alert nếu không node nào báo `is_primary=1`, hoặc có hơn một primary kéo dài quá một lease term. Nếu `remote` được bật mà `fleet_workers=0`, compaction sẽ chờ worker. Nếu `worker_discovered=1` nhưng `worker_connected=0`, kiểm tra internode address, firewall, TLS và heartbeat.

## 13. Sự cố thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Write gửi đến query node trả 405/4xx | Node chỉ chạy `query` mode | Định tuyến write về ingest pool |
| Query gửi đến ingest-only node trả 405 | Node không có query capability | Định tuyến read về query pool |
| Query node trả dữ liệu cũ | WAL replication chậm hoặc object store bị throttle | Kiểm tra replication interval, concurrency, queue và object-store latency |
| Query node restart mất nhiều thời gian mới bắt kịp | Recovery queue lớn, WAL backlog hoặc recovery concurrency thấp | Điều chỉnh recovery concurrency và kiểm tra WAL retention |
| Query node OOM khi catch-up | Replica buffer, file cache và execution memory cùng chiếm RAM | Điều chỉnh replica buffer/cache và scale query nodes |
| Parquet engine có hai compactor | Nhiều node chạy `compact`/`all` | Dừng compaction ở các node thừa; chỉ một compactor writer |
| Upgraded engine không dispatch job sang worker | Thiếu internode address hoặc `dispatch-target=local` | Cấu hình `--internode-bind-addr`, `--conn-info` và target |
| `remote` compaction không chạy | Không có worker kết nối | Khôi phục worker hoặc đổi dispatch policy có kiểm soát |
| Compaction backlog tăng | Input budget thấp, worker yếu hoặc ingest vượt năng lực merge | Tăng budget/resources hoặc bổ sung compact workers trên upgraded engine |
| Node mới không thấy catalog/data | Khác cluster ID, bucket hoặc object-store credentials | Đối chiếu cấu hình cluster và quyền object store |
| Một node chạy `all` trong cluster gây replication/catalog refresh bất thường | Dùng all-mode không phù hợp multi-node | Chuyển sang explicit modes theo vai trò |
| Query node báo 405 sau thay đổi mode | Node bị bỏ `query` mode hoặc service routing sai | Kiểm tra `--mode` và read load balancer |

## 14. Bài thực hành

### Bài A — Chọn node cho workload

Một hệ thống có 4.000 writer và dashboard chạy nhiều truy vấn phân tích. Hãy đề xuất node roles.

**Đáp án gợi ý:** Bắt đầu với hai ingest nodes, hai query nodes và một dedicated compactor, cùng object store và cluster ID. Đưa write traffic vào ingest load balancer, query traffic vào query load balancer. Scale thêm ingest/query theo bottleneck thực tế.

### Bài B — Read replica chưa bắt kịp

Ứng dụng ghi một điểm đo vào ingest node rồi query ngay trên query node. Một số lần query chưa thấy điểm vừa ghi. Đây có nhất thiết là mất dữ liệu không?

**Đáp án gợi ý:** Không nhất thiết. Query node có thể chưa fetch/merge WAL mới. Kiểm tra replication lag và catch-up. Nếu yêu cầu read-after-write, định tuyến query về node có cả ingest và query mode hoặc đợi replica bắt kịp theo cơ chế ứng dụng.

### Bài C — Có nên chạy hai compactor trên Parquet engine?

Cluster Parquet engine có 5 node. Nhóm vận hành muốn bật `compact` trên hai node để tăng tốc.

**Đáp án:** Không. Parquet engine chỉ cho phép một compactor writer. Nhiều node cùng ghi compacted data vào một vị trí có thể gây corruption. Hãy tăng tài nguyên node compactor hoặc nâng cấp storage engine theo quy trình trước khi cân nhắc distributed compaction.

### Bài D — Chọn dispatch target

Một Enterprise 3.12 cluster đã dùng upgraded storage engine, có một primary và hai compact workers cùng kích thước. Muốn job compaction chạy trên cả primary và workers. Chọn gì?

**Đáp án:** `--compactor-dispatch-target all` trên tất cả compact nodes, kèm internode address có thể truy cập. Đây là beta feature; kiểm thử trước production và giữ các compact nodes đồng nhất capacity.

### Bài E — Worker được phát hiện nhưng không kết nối

`influxdb3_compactor_worker_discovered=1` nhưng `influxdb3_compactor_worker_connected=0`. Kiểm tra gì?

**Đáp án:** Kiểm tra `--internode-bind-addr`, `--conn-info`, firewall/network route, TLS và heartbeat/dispatch logs. Node có thể được catalog phát hiện nhưng primary không kết nối được tới địa chỉ worker.

## 15. Checklist triển khai production

- [ ] Đã xác định storage engine: Parquet hay upgraded.
- [ ] Mọi node dùng cùng `cluster-id`, cùng object store/bucket và `node-id` duy nhất.
- [ ] Không chia sẻ `--data-dir` giữa nhiều node.
- [ ] Multi-node cluster dùng explicit modes, không dùng `all`.
- [ ] Write load balancer chỉ trỏ đến ingest-capable nodes.
- [ ] Read load balancer chỉ trỏ đến query-capable nodes.
- [ ] Đã kiểm thử read-after-write và đo replica lag.
- [ ] Đã đặt replication interval, concurrency, queue và replica buffer phù hợp.
- [ ] Parquet engine chỉ có một compact-capable node.
- [ ] Upgraded engine có primary lease và quy trình standby takeover.
- [ ] Distributed compaction chỉ bật trên upgraded engine Enterprise 3.12+, sau khi kiểm thử beta.
- [ ] Các compact workers có internode address và capacity đồng nhất.
- [ ] Đã phân bổ CPU/RAM/cache theo workload và storage engine.
- [ ] Đã giám sát ingest, query, replica lag, compaction backlog và object-store latency.
- [ ] Đã có alert cho mất compactor primary, worker disconnect và query replica lag.
- [ ] Đã kiểm thử node restart, catch-up, failover và load balancer health checks.

## 16. Tài liệu chính thức để đối chiếu

1. [InfluxDB 3 Enterprise — Create a multi-node cluster](https://docs.influxdata.com/influxdb3/enterprise/get-started/multi-server/) — shared object store, node modes, read replicas và workload isolation.
2. [InfluxDB 3 Enterprise — Configure specialized cluster nodes](https://docs.influxdata.com/influxdb3/enterprise/admin/clustering/) — ingest/query/compact/process roles, thread allocation và scale cluster.
3. [InfluxDB 3 Enterprise — Storage engine configuration reference](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/) — replication options cho query nodes, replica buffer và compactor settings.
4. [InfluxDB 3 Enterprise — Distributed compaction](https://docs.influxdata.com/influxdb3/enterprise/admin/distributed-compaction/) — primary/worker model, dispatch targets, failure handling và metrics.
5. [InfluxDB 3 Enterprise — Release notes](https://docs.influxdata.com/influxdb3/enterprise/release-notes/) — upgraded storage engine mặc định từ 3.11 và distributed compaction beta từ 3.12.
6. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/) — query node lag, cache, WAL replication và compaction backlog.

**Ghi nhớ:** Ingest nodes nhận write; query nodes là read replicas bắt kịp WAL từ ingest nodes; compactor tổ chức dữ liệu đã persist. Shared object store cho phép các node cùng nhìn thấy dữ liệu nhưng replica vẫn cần thời gian catch-up. Parquet engine chỉ có một compactor writer; upgraded storage engine có lease holder và từ Enterprise 3.12 hỗ trợ distributed compaction beta. Luôn định tuyến request đúng role, theo dõi replica lag và compaction backlog, đồng thời chọn option theo storage engine và version thực tế.
