# Lưu hàng đợi bền vững với Storage Extension khi thành phần hỗ trợ

## Mục tiêu học tập

Sau bài này, người học có thể:

- Phân biệt exporter sending queue trong RAM, persistent queue, retry và receiver checkpoint.
- Mô tả hành trình từ ứng dụng Java/Spring Boot qua OTLP Receiver đến exporter và backend.
- Xác định điều kiện **component có hỗ trợ storage**, Collector distribution có extension và filesystem có thể ghi.
- Cấu hình `file_storage` cho exporter có `sending_queue.storage` và kích hoạt extension trong `service.extensions`.
- Ước lượng queue capacity, thời gian chịu outage, tốc độ drain, dung lượng disk và retry.
- Giải thích vì sao persistent queue cải thiện khả năng khôi phục nhưng không bảo đảm exactly-once hoặc không mất dữ liệu.
- Phân biệt exporter backlog với offset checkpoint của `filelog` Receiver.
- Kiểm thử restart, disk full, queue full, backend outage và theo dõi internal telemetry của Collector.

## Bối cảnh

Bài thuộc chương **Độ tin cậy đường xuất** trong module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất; thiết kế spans, propagation, sampling, semantic conventions và xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

Một ứng dụng Spring Boot có thể hoạt động bình thường nhưng backend lưu telemetry bị gián đoạn. Nếu Collector chỉ có sending queue trong RAM, backlog còn chờ có thể mất khi process bị kill hoặc pod bị thay thế. `file_storage` extension cho phép **những component đã tích hợp Storage API** lưu trạng thái vào filesystem. Trường hợp điển hình là exporter dùng persistent sending queue: khi Collector khởi động lại cùng storage, backlog chưa hoàn tất có thể được xử lý tiếp.

Không phải cứ khai báo `file_storage` thì mọi receiver, processor và exporter đều tự động bền vững. Component phải hỗ trợ tùy chọn `storage` cụ thể, dùng đúng extension ID và có filesystem tồn tại qua restart. Vì vậy, cần xác minh đúng phạm vi hỗ trợ của từng thành phần trước khi dựa vào hàng đợi bền vững.

## 1. Những điểm có thể mất telemetry

```mermaid
flowchart LR
    A[Java / Spring Boot SDK] -->|OTLP| B[Collector Receiver]
    B --> C[Processors]
    C --> D[Exporter sending queue]
    D --> E[Exporter workers + retry]
    E -->|Network| F[Backend]
    S[(Persistent volume)] <-->|Storage khi hỗ trợ| D
```

Mỗi điểm trong pipeline có giới hạn riêng:

1. **Trước Collector:** SDK có thể head-sample, drop khi buffer đầy hoặc thoát trước flush; disk queue của Collector không thể tạo lại dữ liệu chưa đến.
2. **Receiver và processor:** memory limiter hoặc processor khác có thể từ chối/drop; một queue ở exporter không bảo vệ dữ liệu đã bị loại trước đó.
3. **Đang chờ exporter:** queue RAM mất khi process chết; persistent queue có thể đọc lại mục đã ghi nếu storage còn nguyên.
4. **Đang gửi:** timeout, lỗi backend, retry hết thời gian hoặc lỗi vĩnh viễn vẫn có thể làm mục bị loại.
5. **Sau khi gửi:** backend có thể đã ghi dữ liệu nhưng ACK thất lạc; exporter thử lại và tạo duplicate.

Phải phân biệt **Collector nhận thành công**, **exporter đã enqueue** và **backend xác nhận đã lưu**. Chúng là những mốc khác nhau.

## 2. Hàng đợi, retry và checkpoint khác nhau thế nào?

| Cơ chế | Nơi lưu | Giải quyết | Không giải quyết |
|---|---|---|---|
| `batch` processor | RAM | Gom nhiều bản ghi thành batch hiệu quả | Không phải durable queue |
| Sending queue không có `storage` | RAM | Hấp thụ burst và lỗi ngắn hạn | Không giữ backlog khi process chết |
| `retry_on_failure` | Logic gửi lại request | Chịu lỗi mạng/backend tạm thời | Queue đầy, lỗi vĩnh viễn, retry hết hạn |
| `sending_queue.storage` | Backend storage được cấu hình | Khôi phục mục trong exporter queue sau restart | Các tầng trước queue, disk failure, exactly-once |
| `filelog.storage` | Offset và file identity | Tiếp tục đọc file sau restart | Không persist toàn bộ LogRecord đang ở pipeline |

Một exporter thường cần **cả sending queue và retry**: queue giữ mục đang chờ; retry xử lý các lần gửi thất bại. Bật persistence cho queue bổ sung khả năng khôi phục qua restart nhưng không làm tăng năng lực xử lý của backend.

### 2.1. Persistent queue không phải một queue RAM dự phòng độc lập

Theo cơ chế chung `exporterhelper`, nếu `sending_queue.storage` trỏ đến storage extension, persistent queue dùng backend đó thay cho queue thuần RAM. Tuy vậy receiver, processor, workers và các request đang xử lý vẫn dùng bộ nhớ. Không nên bỏ `memory_limiter` chỉ vì sending queue nằm trên disk.

### 2.2. Điều kiện “khi thành phần hỗ trợ”

- Exporter có tích hợp `exporterhelper` và hỗ trợ `sending_queue.storage` có thể dùng persistent sending queue.
- Một số exporter có cấu hình riêng, tắt queue mặc định hoặc không hỗ trợ storage: cần đọc đúng tài liệu component/version.
- `filelog` receiver dùng storage cho checkpoint, khác với exporter queue.
- `tail_sampling` giữ trace pending trong bộ nhớ theo cơ chế riêng; exporter queue không tự persist trạng thái processor.
- Các component do tổ chức tự viết cần tích hợp Storage API thực sự. Không thể thêm một key YAML ngẫu nhiên để có tính bền vững.

## 3. Kiểm tra hỗ trợ trước khi triển khai

1. Xác định Collector Core, Contrib, Kubernetes hay custom distribution.
2. Kiểm tra binary/image có `file_storage` extension và exporter cần dùng. Bản Core hoặc bản custom có thể không có extension này.
3. Xác minh exporter có cấu hình `sending_queue.storage` trong phiên bản đang chạy.
4. Kiểm tra component IDs, cấu hình `service.extensions` và `service.pipelines`.
5. Chuẩn bị disk/volume ghi được, ổn định qua restart; xác định user/group và disk quota.
6. Xác định mục tiêu outage, retry policy và giới hạn dữ liệu trùng/mất có thể chấp nhận.

Lệnh kiểm tra cấu hình khi executable hỗ trợ:

```bash
otelcol-contrib validate --config=/etc/otelcol-contrib/config.yaml
```

Lệnh, tên exporter và cấu hình có thể thay đổi giữa các version; hãy dùng binary thực tế đang phát hành. YAML đúng cú pháp không chứng minh extension tồn tại trong distribution.

## 4. Ví dụ đầy đủ: OTLP exporter và hàng đợi bền vững

```yaml
extensions:
  file_storage/export_queue:
    directory: /var/lib/otelcol/export-queue
    create_directory: true
    timeout: 10s

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 400
    spike_limit_mib: 100

exporters:
  otlp_grpc/backend:
    endpoint: telemetry-backend.example:4317
    tls:
      insecure: false
    timeout: 10s
    sending_queue:
      enabled: true
      storage: file_storage/export_queue
      sizer: requests
      queue_size: 20000
      num_consumers: 10
    retry_on_failure:
      enabled: true
      initial_interval: 5s
      max_interval: 30s
      max_elapsed_time: 30m

service:
  extensions: [file_storage/export_queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter]
      exporters: [otlp_grpc/backend]
```

Đây là cấu hình mẫu minh họa một pipeline traces. Chỉ nhân sang metrics/logs sau khi xác minh exporter hỗ trợ signal đó; một số collector phiên bản trước dùng tên `otlp` thay vì `otlp_grpc`. Endpoint backend chỉ là ví dụ; production cần hostname thật và CA/mTLS phù hợp. Directory phải nằm trên volume bền vững có quyền ghi.

### 4.1. Ba liên kết bắt buộc phải đồng nhất

| Nơi cấu hình | Giá trị | Tác dụng |
|---|---|---|
| `extensions` | `file_storage/export_queue` | Khai báo instance storage |
| `exporters.otlp_grpc/backend.sending_queue.storage` | `file_storage/export_queue` | Yêu cầu queue của exporter dùng storage |
| `service.extensions` | `[file_storage/export_queue]` | Kích hoạt extension trong Collector |

Khai báo extension mà không tham chiếu từ exporter sẽ không tạo persistent queue. Trỏ exporter tới `file_storage` trong khi ID thực tế là `file_storage/export_queue` cũng sai. Component phải xuất hiện trong pipeline thì mới nhận và gửi telemetry.

### 4.2. Vì sao `memory_limiter` vẫn đứng trước exporter?

Persistent queue không bảo vệ RAM của receiver, processor, batch hay exporter workers. `memory_limiter` giúp giới hạn áp lực bộ nhớ trước khi pipeline xử lý. Khi pipeline trả lỗi hoặc từ chối dữ liệu, SDK/upstream có thể thử lại nếu được cấu hình và implementation hỗ trợ; việc đó không bảo đảm mọi dữ liệu sẽ được gửi lại.

### 4.3. Retry và timeout

- `timeout` giới hạn thời gian cho một lần gửi đến backend.
- `initial_interval` và `max_interval` điều chỉnh backoff.
- `max_elapsed_time` giới hạn tổng thời gian retry cho một mục/request; theo exporterhelper, giá trị `0` có thể yêu cầu retry không giới hạn. Điều này không vượt qua lỗi vĩnh viễn, queue full hoặc disk failure.

Nếu backend mất kết nối 45 phút mà retry chỉ cho phép 10 phút, mục có thể bị loại ngay cả khi queue vẫn nằm trên disk. Chọn retry window cùng queue capacity để đáp ứng đúng thời gian outage cần chịu.

## 5. Vòng đời của dữ liệu trong persistent queue

```mermaid
flowchart TD
    A[Exporter nhận request] --> B{Queue và storage còn nhận được?}
    B -->|Không| C[Enqueue failure / backpressure]
    B -->|Có| D[Ghi mục vào persistent queue]
    D --> E[Worker lấy mục để export]
    E --> F{Kết quả gửi}
    F -->|Thành công| G[Xóa mục đã xác nhận]
    F -->|Lỗi tạm thời| H[Retry backoff trong giới hạn]
    H --> E
    F -->|Lỗi vĩnh viễn hoặc hết retry| I[Không thể giao thành công]
    D --> J[Collector restart]
    J --> K[Mở cùng volume và component ID]
    K --> E
```

Ở đường bình thường, mục được thêm vào persistent queue trước khi gửi. Sau khi backend xác nhận thành công, queue loại mục đã hoàn tất. Nếu Collector chết giữa chừng, các mục còn trên disk có thể được xử lý lại sau restart.

**Exactly-once không được bảo đảm.** Ví dụ backend đã lưu span nhưng phản hồi xác nhận bị mất; exporter coi lần gửi là thất bại rồi retry, khiến backend có thể nhận hai bản ghi. Ngược lại, disk đầy, lỗi ghi hoặc retry hết hạn gây mất dữ liệu. Consumer/backend cần hiểu khả năng duplicate và giới hạn RPO.

### 5.1. Khi queue hết chỗ

Với `block_on_overflow: false` (thường là mặc định exporterhelper), enqueue có thể từ chối ngay khi đạt `queue_size`. Nếu bật `block_on_overflow: true` ở exporter/version có hỗ trợ, request có thể chờ đến khi queue có chỗ; upstream chịu backpressure và vẫn có thể timeout. Queue đầy không tự được cứu bởi retry, vì dữ liệu chưa vào được queue.

### 5.2. Lỗi có thể xảy ra ngoài phạm vi queue

- Head sampling đã loại span.
- Processor lọc hoặc từ chối dữ liệu trước exporter.
- Backend trả lỗi vĩnh viễn không được retry.
- Storage DB không mở được hoặc có lỗi I/O.
- PVC/volume bị xóa khi pod bị thay thế.
- Component ID đổi làm state cũ không được tìm thấy đúng cách.

## 6. Các tùy chọn `file_storage`

`file_storage` hiện thường dựa trên bbolt; các chi tiết có thể thay đổi theo release. Các tùy chọn nên biết:

| Tùy chọn | Vai trò | Điều cần cân nhắc |
|---|---|---|
| `directory` | Nơi lưu database | Phải tồn tại hoặc được tạo, đúng volume và quyền ghi |
| `create_directory` | Tự tạo đường dẫn ở phiên bản hỗ trợ | Parent directory vẫn cần quyền tạo |
| `timeout` | Giới hạn thời gian chờ file lock | Tranh chấp lock thường là dấu hiệu dùng chung storage sai |
| `fsync` | Đồng bộ ghi theo cơ chế extension | Tăng độ bền trước sự cố máy/disk nhưng tăng I/O latency |
| `max_size` | Giới hạn **mỗi database file** tính bằng byte | Không đồng nghĩa tổng dung lượng volume hoặc queue |
| `compaction.on_start` | Compact khi khởi động | Có thể tăng thời gian startup và nhu cầu disk tạm |
| `compaction.on_rebound` | Thu hồi không gian sau khi DB tăng mạnh rồi giảm | Phụ thuộc thresholds, version và I/O |
| `recreate` | Xử lý một số trường hợp DB hỏng bằng cách tạo DB mới | Có thể mất backlog cũ và phát sinh duplicate |

### 6.1. `fsync` khác với việc chỉ ghi ra filesystem

Persistent queue trên disk không đồng nghĩa mọi write đã bền vững trước mất điện. `fsync` có thể tăng khả năng dữ liệu đã được đồng bộ nhưng gây chi phí I/O. Process `SIGKILL`, kernel crash, mất điện và mất cả volume là những failure modes khác nhau; cần kiểm thử theo yêu cầu RPO thực tế.

### 6.2. Vì sao database không co lại khi backlog đã gửi hết?

Database có thể giữ lại vùng file đã cấp phát cho các write về sau dù item đã được xóa. Compaction có thể thu hồi không gian trong điều kiện phù hợp. Không xóa file storage trực tiếp chỉ vì filesystem hiển thị dung lượng lớn, nếu chưa xác nhận queue đã drain và chấp nhận mất state.

### 6.3. Không để nhiều replica ghi chung storage

Storage extension lưu state theo component identity. Không cho hai Collector instances cùng ghi vào một thư mục bbolt database nếu chưa có cơ chế chia sẻ được chứng minh hỗ trợ. Khi nâng cấp, giữ ID exporter và đường dẫn storage ổn định; đổi từ `otlp_grpc/backend` sang ID khác có thể làm queue cũ không được mở như mong đợi.

## 7. Tính dung lượng queue và disk

Lượng backlog cần chứa khi backend không nhận gì:

```text
backlog_requests ≈ requests_per_second × outage_seconds
disk_payload ≈ backlog_requests × average_serialized_request_bytes
```

Các đơn vị của `sending_queue`:

- `sizer: requests`: `queue_size` là số request/batch, **không phải số spans hoặc MiB**.
- `sizer: items`: tính theo spans, metric data points hoặc log records.
- `sizer: bytes`: dựa trên kích thước serialized data, tốn thêm CPU để đo.
- `sending_queue.batch` và batch processor có thể thay đổi số request/giây; cần đo số thực tế sau batching.

Ví dụ hệ thống đưa 60 requests/giây tới exporter, mỗi request trung bình 96 KiB. Backend cần được phép outage 15 phút:

```text
outage_seconds = 15 × 60 = 900
backlog_requests = 60 × 900 = 54.000
payload = 54.000 × 96 KiB ≈ 4,94 GiB
```

Đây chỉ là dung lượng payload ước lượng, chưa tính metadata, index, storage overhead, compaction, burst và phân phối kích thước request. Cần headroom và đo p95/p99. Queue 20.000 requests trong ví dụ mục 4 chỉ đủ khoảng 333 giây ở tốc độ 60 requests/giây nếu không gửi được mục nào.

### 7.1. Tốc độ drain sau khi backend hồi phục

Nếu exporter nhận mới 60 requests/giây nhưng backend chỉ xử lý được 70 requests/giây, net drain là 10 requests/giây. Backlog 54.000 requests cần xấp xỉ 90 phút mới hết. Tăng `num_consumers` có thể giúp khi backend/network đủ năng lực nhưng cũng có thể làm tăng lỗi throttling 429. Giám sát throughput thực tế thay vì chỉ tăng worker.

### 7.2. Chọn queue size và retry window cùng nhau

Queue đủ lớn nhưng `max_elapsed_time` quá ngắn vẫn có thể mất dữ liệu. Retry vô hạn nhưng disk không đủ sẽ gây enqueue failures. Đặt queue size, disk, retry duration, rate limiting và chính sách backpressure như một bộ thông số thống nhất.

## 8. Duy trì storage qua restart trong các môi trường

### 8.1. Máy chủ Linux và systemd

Chọn thư mục trên filesystem có độ bền phù hợp, chỉ cấp quyền cho tài khoản chạy Collector:

```bash
sudo install -d -o otelcol -g otelcol -m 0750 /var/lib/otelcol/export-queue
```

Trong systemd, nếu dùng hardening `ProtectSystem=strict`, cho phép ghi đúng thư mục bằng `ReadWritePaths`. Kiểm tra mount options, disk quota, free space và backup/snapshot policy. Không dùng thư mục tạm như `/tmp` cho queue cần tồn tại sau restart hệ điều hành hoặc cleanup định kỳ.

### 8.2. Docker Compose: named volume

Ví dụ một Collector Contrib được cấu hình dùng volume riêng:

```yaml
services:
  collector:
    image: otel/opentelemetry-collector-contrib:<pinned-version>
    command: ["--config=/etc/otelcol/config.yaml"]
    volumes:
      - ./collector.yaml:/etc/otelcol/config.yaml:ro
      - collector-queue:/var/lib/otelcol
    restart: unless-stopped

volumes:
  collector-queue:
```

Thay `<pinned-version>` bằng version cụ thể. Directory `/var/lib/otelcol/export-queue` trong Collector config sẽ được lưu bên trong named volume. Xác nhận UID/GID của process có quyền ghi. `docker compose down` thường giữ named volume; `docker compose down -v` hoặc xóa volume sẽ làm mất backlog. Nếu cần ứng dụng Java trong cùng Docker network gửi đến Collector, cấu hình endpoint theo service DNS thay vì `localhost`.

### 8.3. Kubernetes: PVC, lifecycle và replica

`emptyDir` có thể tồn tại qua container restart trong cùng một Pod nhưng bị xóa khi Pod biến mất. Nếu muốn lưu queue qua pod recreation, dùng PVC hoặc storage có tính bền vững tương đương. Ví dụ đoạn Pod spec:

```yaml
spec:
  containers:
    - name: collector
      image: otel/opentelemetry-collector-contrib:<pinned-version>
      args: ["--config=/etc/otelcol/config.yaml"]
      volumeMounts:
        - name: queue-data
          mountPath: /var/lib/otelcol
  volumes:
    - name: queue-data
      persistentVolumeClaim:
        claimName: collector-queue-pvc
```

Đây là đoạn manifest minh họa, chưa phải Deployment/StatefulSet đầy đủ. PVC cần tồn tại, có storage class và quyền ghi phù hợp; cấu hình mount cho config YAML phải được bổ sung. Với nhiều replicas, mỗi Collector cần state/volume riêng, thường là StatefulSet với volume claim templates hoặc chiến lược lưu trữ tương đương. Một PVC ghi chung cho nhiều Collector không tạo thành distributed queue.

Khi Kubernetes reschedule Pod sang node khác, PVC cần attach lại được. Nếu dùng node-local storage, một Pod mới ở node khác có thể không truy cập backlog cũ. Nếu cần HA của dữ liệu, cân nhắc cơ chế external queue chuyên dụng và storage replication phù hợp.

### 8.4. Bảo mật dữ liệu trên disk

Persistent queue có thể giữ LogRecord body, span attributes hoặc dữ liệu ngữ cảnh nghiệp vụ. Cần:

- Quyền đọc/ghi tối thiểu và encryption at rest nếu phù hợp.
- Chính sách backup/snapshot, retention, xóa volume và xử lý dữ liệu nhạy cảm.
- Không lưu token, password hoặc dữ liệu cá nhân không cần thiết trong telemetry từ đầu.
- Kiểm soát truy cập vào backup, volume snapshot và tools debug database.
- Giữ queue tách khỏi data directory được chia sẻ giữa các tenant không tin cậy.

## 9. Cùng Storage Extension, nhiều mục đích khác nhau

### 9.1. Exporter backlog

```yaml
exporters:
  otlp_grpc/backend:
    endpoint: telemetry-backend.example:4317
    sending_queue:
      enabled: true
      storage: file_storage/export_queue
```

`storage` ở exporter lưu các request đang chờ xuất và hỗ trợ khôi phục sau restart khi exporter có tích hợp. Đây là mục tiêu chính của bài.

### 9.2. Filelog Receiver checkpoint

```yaml
receivers:
  filelog/orders:
    include: [/var/log/orders/*.log]
    start_at: beginning
    storage: file_storage/file_offsets
```

`filelog` dùng storage cho thông tin nhận dạng file, fingerprint và vị trí đọc (offset), giúp tiếp tục đọc sau restart. Nó **không persist bản sao của mọi LogRecord đã rời file receiver**. Khi receiver dùng `start_at: end` mà mất checkpoint, một số log phát sinh lúc Collector dừng có thể bị bỏ qua; với `beginning` có thể đọc lại từ đầu và tạo duplicate. Kiểm tra rotation/truncation và khả năng hỗ trợ `retry_on_failure` riêng của receiver.

### 9.3. Hai storage instances tách biệt

```yaml
extensions:
  file_storage/file_offsets:
    directory: /var/lib/otelcol/file-offsets
    create_directory: true
  file_storage/export_queue:
    directory: /var/lib/otelcol/export-queue
    create_directory: true

service:
  extensions: [file_storage/file_offsets, file_storage/export_queue]
```

Hai extensions có directories riêng giúp tách quyền, disk usage, checkpoint và exporter backlog. Trong cấu hình đầy đủ, receiver cần `storage: file_storage/file_offsets` và exporter cần `sending_queue.storage: file_storage/export_queue`. Mỗi extension instance cũng phải được kích hoạt tại `service.extensions`.

### 9.4. Những state không được tự động persist

- Dữ liệu trong `batch` processor trước khi đến sending queue.
- Trace pending trong `tail_sampling` nếu processor không có storage integration đã xác minh.
- Cache hoặc aggregation của processor khác không có Storage API.
- Telemetry SDK/agent đã sample hoặc drop trước khi xuất.

Không mô tả `file_storage` là “lưu toàn bộ trạng thái Collector”. Mỗi component phải hỗ trợ và cấu hình riêng.

## 10. Khôi phục sau sự cố và giới hạn dữ liệu

### 10.1. Restart cùng volume, đường dẫn và component ID

Nếu process khởi động lại trên cùng storage còn nguyên, cùng component ID và cấu hình tương thích, exporter có thể mở các bản ghi tồn trong queue và gửi tiếp. Nếu đổi tên từ `otlp_grpc/backend` sang `otlp_grpc/new_backend`, chuyển đường dẫn hoặc gắn PVC mới, state cũ có thể không được truy cập theo cách mong muốn.

Khi nâng Collector version, cần kiểm tra định dạng dữ liệu của storage extension và khả năng đọc ngược nếu có backlog; không giả định mọi nâng cấp đều tương thích hoàn toàn. Canary có backlog nhỏ là cách phát hiện sớm trước rollout rộng.

### 10.2. Các failure modes

| Tình huống | Persistent queue có thể giúp | Điều vẫn có thể mất |
|---|---|---|
Restart bình thường, giữ volume | Tiếp tục export backlog chưa hoàn tất | Dữ liệu chưa enqueue, request quá hạn retry |
Process bị kill | Khôi phục mục đã được ghi đủ bền | Payload ở RAM/processors, write chưa sync |
Pod bị thay thế, cùng PVC | Có thể mở lại storage | Backlog trên `emptyDir` hoặc volume bị xóa |
Disk đầy hoặc I/O error | Không thêm được request mới | Dữ liệu bị từ chối/drop nếu upstream không retry |
Database bị hỏng | Có thể cần can thiệp hoặc recovery | Nội dung queue, duplicate từ replay |
ACK từ backend thất lạc | Retry mục vẫn còn trên queue | Backend có thể nhận bản ghi trùng |

Một số phiên bản `file_storage` cung cấp `recreate` để rename DB hỏng và tạo file mới khi gặp loại lỗi được hỗ trợ. Đây là cách duy trì hoạt động của Collector, **không phải phục hồi dữ liệu từ DB hỏng**. Chỉ bật khi hiểu RPO và đường phục hồi backlog.

### 10.3. Context authentication khi replay

Tài liệu `exporterhelper` cho biết persistent queue có thể giữ request context, nhưng context từ authentication extensions không được persist theo cùng cách. Nếu export dựa trên auth metadata của từng request hoặc tenant, hãy kiểm tra cơ chế cấp credentials ở outbound hop; đừng dựa vào auth context đã mất sau khi lưu disk.

### 10.4. Khi cần message broker riêng

Nếu hệ thống yêu cầu lưu nhiều giờ/ngày, chịu mất cả node/disk, replay lớn hoặc xử lý tập trung theo topic, có thể dùng Kafka hay message broker khác giữa hai lớp Collector. Đây là thành phần riêng với retention, replication và vận hành riêng. Storage extension cục bộ hữu ích cho ngắt quãng ngắn/trung bình và restart cùng volume, nhưng không thay thế mọi yêu cầu HA của broker chuyên dụng.

## 11. Monitoring persistent queue

Theo dõi sức khỏe đường xuất theo cả Collector và hệ thống storage:

| Tín hiệu | Ý nghĩa | Hành động |
|---|---|---|
| `otelcol_exporter_queue_size` | Số đơn vị đang nằm trong queue theo `sizer` | Tăng liên tục báo backend chậm hoặc outage |
| `otelcol_exporter_queue_capacity` | Capacity được cấu hình | Cảnh báo trước khi queue đầy |
| `otelcol_exporter_enqueue_failed_*` | Không thể thêm dữ liệu vào queue | Xem disk, `queue_size`, block/timeout, I/O |
| `otelcol_exporter_send_failed_spans` và tương đương metrics/logs | Số lần/dữ liệu gửi downstream thất bại | Xem response, TLS, auth, throttle, retry |
| `otelcol_exporter_sent_spans` và tương đương | Dữ liệu gửi thành công | Kiểm tra drain rate và thành công sau outage |
| Disk space, inode, I/O errors, volume attach | Khả năng tiếp tục nhận dữ liệu | Ngăn disk full, filesystem failure |
| Collector restart/OOM/recovery logs | Sự cố lifecycle | Đối chiếu queue trước/sau restart |

Tên metrics, labels, units và mức ổn định tùy phiên bản Collector internal telemetry. Khi có nhiều exporters, lọc theo exporter ID và signal. `queue_size` không tự động là số spans nếu `sizer: requests`.

Các cảnh báo vận hành có thể gồm queue utilization duy trì trên 70–80%, backlog age cao, disk còn ít, `enqueue_failed_*` khác 0, send failures tăng hoặc queue không drain dù backend đã hồi phục. Monitor riêng memory limiter và SDK export errors để phát hiện drop trước queue.

## 12. Kiểm thử fault injection

Nên kiểm thử bằng đúng binary/image, cấu hình exporter và storage mount dự định phát hành. Tạo dữ liệu có marker để tra cứu, tránh chỉ nhìn health endpoint.

### 12.1. Backend outage

1. Gửi telemetry test có service name và marker cố định từ Java/Spring Boot.
2. Ngắt backend hoặc dùng endpoint test trả lỗi tạm thời.
3. Tiếp tục phát một lượng vừa đủ trong capacity tính toán.
4. Xác nhận queue tăng và storage có dữ liệu.
5. Phục hồi backend, quan sát retry và drain.
6. Truy vấn backend theo marker, ghi nhận thiếu/trùng (sau khi tính sampling).

Việc file tồn tại trên disk chưa chứng minh dữ liệu đã được giao sau outage.

### 12.2. Collector restart

1. Làm backend unavailable, tạo backlog và đo queue size.
2. Restart Collector nhưng **giữ volume, directory, extension ID và exporter ID**.
3. Đọc startup logs, kiểm tra storage database được mở thành công.
4. Phục hồi backend, xác nhận backlog đã tồn trước restart được gửi.
5. Lặp lại với process kill đột ngột trong môi trường test để phân biệt với graceful shutdown.

### 12.3. Disk full và queue full

Trong môi trường cô lập, giới hạn disk hoặc queue capacity, tăng tốc độ gửi và làm backend unavailable. Kiểm tra `enqueue_failed_*`, receiver response, SDK retries và hành vi `block_on_overflow` nếu hỗ trợ. Khôi phục disk rồi kiểm tra backlog còn có thể gửi. **Không chạy fault injection gây hết đĩa trên production Collector**.

### 12.4. Rolling upgrade và Pod replacement

Cho queue có backlog trong canary, cập nhật Collector version hoặc thay Pod theo topology thực tế. Xác minh PVC được attach đúng instance và dữ liệu storage tương thích. Nếu dùng `emptyDir`, ghi nhận rõ backlog mất khi Pod bị xóa. Kiểm thử đường rollback khi upgrade có thay đổi định dạng storage.

### 12.5. Những assertion cần có

- Receiver gửi lỗi đúng khi queue đầy, không báo thành công giả.
- Backlog tăng khi backend unavailable, giảm khi phục hồi.
- Queue qua restart được đọc và xử lý tiếp trên cùng volume.
- Số mục mất/trùng nằm trong mức chấp nhận, có tính đến retry và sampling.
- Storage corruption/lock/disk errors được phát hiện qua logs và metrics.
- Không có dữ liệu nhạy cảm bị lộ qua permission, backup hoặc debug.

## 13. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Không tìm thấy `file_storage` | Distribution không chứa extension hoặc tên sai | Xác minh image/binary và version |
| `sending_queue.storage` báo unknown field | Exporter/version không hỗ trợ hoặc schema thay đổi | Đọc tài liệu component và validate config |
| Queue mất sau restart | Volume ephemeral, component ID/directory đổi | Kiểm tra mounts, extension ID và exporter ID |
| Storage DB không mở được | Quyền ghi, directory, lock hoặc corruption | Kiểm tra UID/GID, process chia sẻ storage và logs |
| Queue full dù disk còn trống | `queue_size` hoặc `sizer` đạt giới hạn | Xem queue size/capacity và đơn vị |
| Disk không co khi queue drain | Database giữ vùng đã cấp phát | Kiểm tra compaction và version/threshold |
| Mất dữ liệu sau outage dài | `max_elapsed_time` đã hết hoặc lỗi vĩnh viễn | Kiểm tra retry policy và response downstream |
| Dữ liệu vẫn mất dù có queue | Drop ở SDK, processor, enqueue failure hoặc disk error | Quan sát từng tầng pipeline |
| Backend nhận duplicate | ACK thất lạc, retry hoặc replay | Chấp nhận deduplication/reconciliation downstream |
| Collector OOM dù có disk queue | Receiver/processors/workers vẫn dùng RAM | Sizing, memory limiter, num_consumers |
| Queue không giảm sau backend recovery | Drain rate thấp, TLS/auth lỗi, backend throttling | Kiểm tra sent/failed, worker và backend capacity |
| Filelog đọc lại/thiếu logs sau restart | Thiếu hoặc mất receiver checkpoint | Cấu hình `filelog.storage` riêng; kiểm tra offsets và rotation |
| Hai replicas tranh storage lock | Chia sẻ DB/volume không được hỗ trợ | Tách volume và component state cho từng replica |

## 14. Quy trình đưa vào production

1. **Xác định failure model:** backend outage, Collector crash, pod recreation hay mất disk.
2. **Xác định vị trí cần persist:** exporter queue, receiver checkpoint hoặc một state khác.
3. **Xác minh component hỗ trợ storage:** xem schema và extension trong distribution/version.
4. **Chuẩn bị volume:** filesystem bền vững, quyền ghi, encryption, backup/retention và disk alert.
5. **Khai báo extension chính xác:** cùng ID trong `extensions`, `sending_queue.storage` và `service.extensions`.
6. **Tính capacity:** requests/items/bytes, thời gian outage, payload size và tốc độ drain.
7. **Cấu hình retry:** chọn thời hạn, backoff, timeout và cơ chế backpressure.
8. **Giới hạn tài nguyên:** memory limiter, disk quota và exporter workers.
9. **Validate bằng binary thật:** đảm bảo config và component IDs hợp lệ.
10. **Fault injection:** backend outage, restart, queue full, disk full, volume reuse và nâng cấp.
11. **Giám sát liên tục:** queue utilization, enqueue/send failures, disk usage, retry và recovery.

## 15. Những nhầm lẫn thường gặp

- **Có `file_storage` là toàn bộ Collector được lưu bền.** Chỉ những component tích hợp và cấu hình đúng mới sử dụng.
- **Bật `batch` processor là có disk queue.** Batch thường giữ dữ liệu tạm trong memory.
- **Bật `sending_queue` là tự bền vững.** Nếu thiếu `storage`, queue thông thường ở RAM.
- **Queue size 5000 là 5000 spans.** Cần xem `sizer`: requests/items/bytes.
- **Queue lớn thay thế được retry.** Request vẫn có thể bị loại khi retry hết hạn hoặc lỗi vĩnh viễn.
- **Retry vô hạn đồng nghĩa không mất dữ liệu.** Storage vẫn có thể đầy/hỏng; dữ liệu có thể bị drop trước exporter.
- **`filelog.storage` lưu tất cả logs.** Nó dùng cho file offsets/checkpoints, không thay exporter sending queue.
- **Persistent queue bảo đảm exactly-once.** Gửi lại sau ACK thất lạc có thể tạo duplicate.
- **PVC dùng chung biến queue thành distributed queue.** Storage cục bộ không tự đồng bộ nhiều Collector writers.
- **Bật disk queue là tail sampling state cũng được bảo vệ.** Các processor cần cơ chế persistence riêng nếu có.
- **Khi backend hồi phục backlog sẽ lập tức về 0.** Drain phụ thuộc throughput dư so với lưu lượng đến mới.

## 16. Checklist tự đánh giá

- [ ] Tôi phân biệt được RAM queue, persistent queue, retry và receiver checkpoint.
- [ ] Tôi xác minh exporter có `sending_queue.storage` và distribution có storage extension.
- [ ] Tôi khai báo đúng extension instance và `service.extensions`.
- [ ] Tôi hiểu `queue_size` và `sizer` theo requests/items/bytes.
- [ ] Tôi tính được thời gian chịu outage và disk budget.
- [ ] Tôi cấu hình retry và timeout phù hợp với mục tiêu độ tin cậy.
- [ ] Tôi dùng volume bền vững qua restart theo topology triển khai.
- [ ] Tôi tách receiver file offsets với exporter backlog.
- [ ] Tôi hiểu giới hạn disk failure, DB corruption và duplicate.
- [ ] Tôi theo dõi queue utilization, enqueue failures và send failures.
- [ ] Tôi đã thử backend outage, Collector restart và recovery trên storage cũ.
- [ ] Tôi giữ exporter ID/volume ổn định khi nâng cấp.

## Kết luận

`file_storage` là một thành phần hữu ích để tăng độ tin cậy của OpenTelemetry Collector khi exporter hoặc receiver **thực sự hỗ trợ Storage API**. Với exporter có `sending_queue.storage`, dữ liệu đang chờ có thể được giữ trên disk và được xử lý tiếp sau restart nếu volume, cấu hình và component identity còn nguyên. Cơ chế này phải phối hợp với retry, backpressure, sizing, monitoring và bảo vệ filesystem. Nó không cứu được telemetry đã bị loại ở SDK/processor, không giải quyết mọi disk failure và không bảo đảm exactly-once. Kiểm thử thực tế với outage, restart và queue full là điều kiện để xác nhận mức độ tin cậy của pipeline Java/Spring Boot → Collector → backend.

## Tài liệu tham khảo

- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [OpenTelemetry Collector — Exporter Helper](https://github.com/open-telemetry/opentelemetry-collector/tree/main/exporter/exporterhelper)
- [OpenTelemetry Collector Contrib — File Storage Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/storage/filestorage)
- [OpenTelemetry Collector Contrib — File Log Receiver](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/receiver/filelogreceiver)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
