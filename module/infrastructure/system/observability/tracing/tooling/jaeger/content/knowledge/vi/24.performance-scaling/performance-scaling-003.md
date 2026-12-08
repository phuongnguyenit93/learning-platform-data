# Mở rộng collector và query độc lập theo tải đọc, ghi

Jaeger v2 có thể triển khai vai trò tiếp nhận và ghi trace tách khỏi vai trò truy vấn. Khi tách hai đường này thành các Deployment riêng, đội vận hành có thể tăng số replica collector theo tốc độ OTLP và năng lực xử lý write path, đồng thời tăng số replica query theo số người dùng, request tìm kiếm và độ trễ read path. Cả hai vai trò vẫn dùng cùng Jaeger v2 distribution và cùng storage backend logic theo cấu hình tương ứng.

Mở rộng độc lập giúp tránh việc tải truy vấn dashboard làm cạnh tranh CPU và bộ nhớ với quá trình tiếp nhận trace trong cùng một nhóm Pod. Tuy nhiên, tách Deployment không làm storage tự động có thêm năng lực. Collector scale-out sẽ tăng tốc độ ghi mà backend phải xử lý; query scale-out sẽ tăng số truy vấn đồng thời và tải đọc. Storage, network, index, connection pool và chính sách sampling vẫn quyết định năng lực tổng thể.

Bài viết tập trung vào cách tổ chức ingest/collector và query thành hai nhóm workload, đo tải đọc/ghi, cấu hình Kubernetes, mở rộng ngang, xử lý tail sampling và kiểm chứng sau rollout.

## 1. Phân biệt tải ghi và tải đọc

Jaeger v2 dựa trên OpenTelemetry Collector. Ứng dụng instrument bằng OpenTelemetry SDK gửi trace qua OTLP tới receiver. Collector pipeline tiếp nhận, xử lý span rồi storage exporter ghi dữ liệu vào backend. Jaeger Query đọc dữ liệu từ backend để tìm trace, lấy chi tiết span và phục vụ UI/API.

Hai đường có đặc điểm tải khác nhau:

| Đường xử lý | Thành phần chính | Loại tải | Dấu hiệu cần theo dõi |
| --- | --- | --- | --- |
| Write path | OTLP receiver, processors, storage exporter | Span/giây, batch ghi, kết nối và retry | Receiver throughput, rejected spans, export errors, queue, memory, storage write latency |
| Read path | Jaeger Query, query API/UI, storage read | Query/giây, truy vấn đồng thời, khoảng thời gian tìm kiếm | Request rate, query latency, timeout, lỗi API, storage read latency |
| Shared dependency | Storage backend, network, credentials | Đọc và ghi cùng sử dụng tài nguyên | CPU, IOPS, disk, connection pool, index lag, cache và dung lượng |

Một hệ thống có thể bị nghẽn write path dù Query vẫn phản hồi nhanh; ví dụ storage exporter bị retry và queue tăng. Ngược lại, ingest có thể ổn định trong khi truy vấn trace chậm do index hoặc truy vấn rộng. Đo riêng từng đường giúp xác định nhóm cần mở rộng.

## 2. Kiến trúc tách collector và query

Jaeger v2 dùng một Jaeger binary/image chính. Các vai trò được bật bằng cấu hình component và service tương ứng. Có thể chạy các vai trò trong một tiến trình cho môi trường nhỏ, hoặc triển khai hai nhóm Pod với cấu hình riêng khi cần mở rộng độc lập.

~~~mermaid
flowchart TB
    APP[Ứng dụng OpenTelemetry] -->|OTLP gRPC / HTTP| OTLP[OTLP Service]
    subgraph INGEST[Nhóm collector / ingest]
      OTLP --> C1[Collector replica 1]
      OTLP --> C2[Collector replica 2]
      OTLP --> C3[Collector replica N]
      C1 -->|Storage exporter| S[(Shared trace storage)]
      C2 -->|Storage exporter| S
      C3 -->|Storage exporter| S
    end
    subgraph QUERY[Nhóm query]
      UI[Người dùng / dashboard] --> QSvc[Query Service]
      QSvc --> Q1[Query replica 1]
      QSvc --> Q2[Query replica 2]
      QSvc --> Q3[Query replica N]
      Q1 --> S
      Q2 --> S
      Q3 --> S
    end
~~~

Trong mô hình này:

- OTLP Service chỉ định tuyến telemetry tới collector replicas.
- Collector replicas chạy traces pipeline: receiver, processor và storage exporter.
- Query Service định tuyến request UI/API tới query replicas.
- Query replicas đọc cùng storage backend logic mà collector ghi vào.
- Storage là dependency dùng chung và cần được sizing theo tổng tải đọc lẫn ghi.

Cùng image Jaeger v2 không có nghĩa hai Deployment dùng cùng file cấu hình. Cấu hình collector cần bật OTLP receiver, các processor cần thiết và storage exporter. Cấu hình query cần bật storage extension và query extension. Nếu một tiến trình chỉ chạy query, không cần mở OTLP listener ở nhóm đó trừ khi kiến trúc có yêu cầu riêng.

Không để query Service trỏ tới collector replicas hoặc OTLP Service trỏ tới query replicas. Tách Service theo vai trò giúp giới hạn port, network policy và HPA theo đúng loại tải.

## 3. Thiết kế cấu hình cho từng vai trò

### 3.1. Collector / ingest configuration

Collector cần receiver OTLP, processor bảo vệ tài nguyên và storage exporter. Ví dụ cấu trúc rút gọn:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Khai báo backend theo storage plugin của Jaeger release

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  memory_limiter:
    check_interval: 1s
    limit_percentage: 75
  batch:
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: primary

service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [jaeger_storage_exporter]
~~~

Đây là cấu trúc minh họa. Backend fields, processor fields và component IDs phải khớp đúng Jaeger v2 release/image đang dùng. Collector role không cần bật query extension nếu không phục vụ truy vấn.

### 3.2. Query configuration

Query role cần khai báo storage backend và bật query extension:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        # Cùng backend logic và thông tin kết nối tương thích với ingest
  jaeger_query:
    storage:
      traces: primary

service:
  extensions: [jaeger_storage, jaeger_query]
~~~

Cấu hình thực tế có thể cần thêm endpoint, TLS, authentication, UI options và các thành phần hỗ trợ khác. Điểm bắt buộc là jaeger_query.storage.traces tham chiếu đúng backend logic mà storage exporter của collector dùng. Nếu collector ghi primary nhưng query đọc một backend khác, dữ liệu có thể được ghi thành công nhưng không xuất hiện trong Jaeger UI.

Nếu dùng credentials riêng cho read và write, xác nhận storage plugin hỗ trợ cách tách quyền đó. Không giả định mọi backend hoặc Jaeger release đều hỗ trợ hai credential độc lập trong cùng một extension config.

### 3.3. Giữ cấu hình chung có kiểm soát

Một số giá trị nên đồng nhất giữa hai vai trò:

- Backend type và logical backend name.
- Endpoint, TLS trust chain và cách xác thực.
- Schema/index hoặc keyspace được sử dụng.
- Tenant mapping và chính sách phân quyền.
- Các Resource/attribute conventions cần cho tìm kiếm.

Các giá trị chỉ thuộc ingest như OTLP listener, batch và memory limiter chỉ đặt ở collector. Các giá trị chỉ thuộc query như HTTP UI/API listener, query timeout và giới hạn truy vấn chỉ đặt ở query. Quản lý hai file cấu hình riêng, nhưng kiểm tra chúng như một cặp để tránh lệch storage reference.

## 4. Tách Kubernetes Deployment và Service

Tạo hai Deployment độc lập, dùng cùng Jaeger v2 image đã pin nhưng mount cấu hình theo vai trò. Ví dụ sơ đồ tài nguyên:

| Kubernetes resource | Vai trò | Chọn Pod bằng label |
| --- | --- | --- |
| jaeger-collector Deployment | Nhận OTLP và ghi trace | app: jaeger-collector |
| jaeger-collector-otlp Service | Công bố OTLP endpoint nội bộ | app: jaeger-collector |
| jaeger-query Deployment | Truy vấn storage và phục vụ UI/API | app: jaeger-query |
| jaeger-query-http Service | Công bố Query HTTP/UI | app: jaeger-query |
| jaeger-collector-config ConfigMap | YAML cho collector role | Được mount vào collector |
| jaeger-query-config ConfigMap | YAML cho query role | Được mount vào query |

Manifest Deployment rút gọn:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  replicas: 3
  selector:
    matchLabels:
      app: jaeger-collector
  template:
    metadata:
      labels:
        app: jaeger-collector
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:<pinned-version-or-digest>
          args: ["--config=/etc/jaeger/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
          volumeMounts:
            - name: config
              mountPath: /etc/jaeger
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: jaeger-collector-config
~~~

Query Deployment dùng cấu hình riêng và port HTTP/UI đã khai báo trong query config:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger-query
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: jaeger-query
  template:
    metadata:
      labels:
        app: jaeger-query
    spec:
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:<pinned-version-or-digest>
          args: ["--config=/etc/jaeger/config.yaml"]
          ports:
            - name: query-http
              containerPort: 16686
          volumeMounts:
            - name: config
              mountPath: /etc/jaeger
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: jaeger-query-config
~~~

Các ví dụ là khung triển khai, không phải manifest production hoàn chỉnh. Xác nhận cờ config, port mặc định, command/entrypoint và cách cấu hình UI/API theo đúng Jaeger image release. Nếu image có entrypoint hoặc args mặc định khác, không ghi đè chúng khi chưa kiểm tra. Bổ sung resource requests/limits, securityContext, probes, TLS/Secret mounts, ServiceAccount, NetworkPolicy và PodDisruptionBudget theo môi trường.

Service OTLP:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-collector-otlp
  namespace: observability
spec:
  selector:
    app: jaeger-collector
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
~~~

Service query:

~~~yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-query-http
  namespace: observability
spec:
  selector:
    app: jaeger-query
  ports:
    - name: http
      port: 16686
      targetPort: query-http
~~~

Nếu query UI được công bố qua ingress, dùng ingress trỏ tới jaeger-query-http. OTLP Service nên ở phạm vi nội bộ và chỉ nhận traffic từ workload/gateway được cấp phép.

## 5. Mở rộng collector theo tải ghi

Tải collector phụ thuộc số span/giây, kích thước span, số thuộc tính/event, tỷ lệ sampling, batch size và tốc độ ghi của storage. Có thể tăng replicas khi CPU, memory, receiver throughput hoặc exporter queue cho thấy collector là nút thắt.

### 5.1. Tăng replica và phân phối OTLP

Collector Deployment có thể scale ngang bằng cách tăng số Pod. OTLP Service phân phối kết nối tới các Pod ready. Tuy nhiên, với OTLP/gRPC, client thường giữ kết nối HTTP/2 lâu dài; một kết nối có thể tiếp tục gửi nhiều batch tới cùng backend Pod. Do đó, số replica tăng không bảo đảm tải được chia đều ngay lập tức.

Để phân phối tốt hơn:

- Kiểm tra số lượng client connection và phân bố request/bytes trên từng replica.
- Dùng client-side load balancing hoặc gateway L7 hỗ trợ gRPC khi cần.
- Đảm bảo readiness probe loại Pod chưa sẵn sàng khỏi endpoint.
- Cân nhắc connection draining và graceful shutdown khi rollout.
- Kiểm tra topology mạng và giới hạn connection của storage.

Với OTLP/HTTP, kết nối ngắn hơn có thể giúp Service phân phối request linh hoạt hơn, nhưng hiệu quả còn phụ thuộc keep-alive, client behavior và ingress/load balancer.

### 5.2. Điều chỉnh processor và exporter

Trước khi scale vô hạn, đo thời gian xử lý và export. Batch processor giúp gom span để giảm overhead request tới backend. Batch quá lớn có thể làm tăng bộ nhớ và thời gian chờ. Memory limiter giúp bảo vệ tiến trình khi bộ nhớ tăng, nhưng không tăng năng lực storage.

Nếu exporter hỗ trợ sending queue và retry, theo dõi queue size, enqueue failure và export failure. Queue trong bộ nhớ không phải durable buffer qua restart. Khi storage gián đoạn, collector replicas có thể đầy bộ nhớ hoặc từ chối telemetry. Nếu yêu cầu chịu lỗi cao hơn, đánh giá persistent queue hoặc message broker phù hợp với kiến trúc; cần kiểm thử khả năng phát lại và trace affinity.

### 5.3. Tail sampling và trace affinity

Tail sampling cần quan sát đủ các span của một trace trước khi quyết định giữ hay loại. Nếu các span cùng Trace ID bị gửi tới nhiều collector replica không có state chung, mỗi replica có thể chỉ thấy một phần trace và quyết định sai.

Khi dùng tail sampling, cần một tầng routing theo Trace ID để tất cả span của cùng trace đến cùng sampler instance, hoặc dùng kiến trúc sampling được tài liệu Jaeger/Collector release hỗ trợ. Scale collector thông thường qua Service round-robin không tự bảo đảm trace affinity. Khi thay đổi số sampler replica, phải đánh giá cách phân phối state, thời gian chờ decision và trace đang nằm trong bộ nhớ.

Nếu chỉ dùng head sampling ở SDK, quyết định được đưa ra sớm và các span downstream thường theo trace flags. Khi đó, collector scale-out đơn giản hơn, nhưng không thể giữ lại một trace chỉ sau khi phát hiện request chậm nếu head sampler đã loại trace từ đầu.

## 6. Mở rộng query theo tải đọc

Query replicas phục vụ các thao tác tìm kiếm trace, tải chi tiết span, service/operation lookup và các request UI/API khác mà release cung cấp. Khi số người dùng, dashboard refresh hoặc automation tăng, query CPU, memory và số kết nối storage có thể tăng.

### 6.1. Scale query độc lập

Tăng replicas của jaeger-query mà không thay đổi số collector replicas. Service query tiếp tục phân phối request tới các Pod ready. Nếu query role không lưu state người dùng cục bộ và mọi replica đọc cùng backend, việc scale ngang thường dễ hơn ingest role.

Tuy vậy, kiểm tra các cache hoặc state cục bộ của release. Nếu cache nằm trong memory của từng replica, cache hit rate và kết quả warm-up có thể khác nhau. Không giả định thêm query Pod sẽ tăng hiệu năng tuyến tính.

### 6.2. Giới hạn truy vấn rộng

Một truy vấn tìm kiếm trên khoảng thời gian dài, nhiều service hoặc thuộc tính có cardinality cao có thể tốn tài nguyên storage hơn nhiều so với mở một trace theo ID. Để bảo vệ query path:

- Giới hạn time range mặc định và số kết quả trả về.
- Dùng route/service name ổn định, tránh operation name chứa ID động.
- Đánh giá index cho các thuộc tính thường dùng để tìm kiếm.
- Kiểm soát tần suất dashboard refresh và truy vấn tự động.
- Thiết lập timeout và giới hạn concurrency nếu query component/backend hỗ trợ.
- Áp dụng authentication, tenant scope và rate limit ở gateway/API layer.

### 6.3. Query cache và storage read path

Nếu release hoặc backend hỗ trợ cache, đo hit rate, eviction và memory trước khi tăng dung lượng cache. Cache không thay thế index phù hợp hoặc storage read capacity. Với backend hỗ trợ read replica, có thể phân tách endpoint đọc và ghi, nhưng cần xác nhận consistency, replication lag và Jaeger storage driver có hỗ trợ topology đó.

Query scale-out có thể làm tăng tổng số kết nối và truy vấn tới storage. Nếu storage read latency tăng cùng lúc số query replica tăng, nút thắt có thể nằm ở backend chứ không phải Query CPU.

## 7. Storage là giới hạn chung

Tách collector và query giúp cô lập tài nguyên ở tầng ứng dụng, nhưng cả hai vẫn có thể chia sẻ cùng storage cluster. Collector tăng tốc độ ghi có thể làm tăng merge/indexing, WAL, compaction và disk I/O. Query tăng concurrency có thể làm tăng cache miss, segment scan và read I/O.

Cần theo dõi storage theo cả hai hướng:

| Tín hiệu | Ý nghĩa với write path | Ý nghĩa với read path |
| --- | --- | --- |
| Write latency / indexing latency | Exporter chậm, queue tăng | Index mới có thể xuất hiện trễ trong query |
| Read latency | Có thể cạnh tranh I/O với ghi | Query UI/API chậm |
| CPU và disk utilization | Ingest vượt khả năng index/flush | Search và fetch cạnh tranh tài nguyên |
| Connection pool | Collector exporter có thể chờ kết nối | Query replicas có thể vượt connection limit |
| Shard/partition count | Quá nhiều partition làm tăng chi phí ghi | Fan-out query rộng và merge kết quả |
| Retention/disk usage | Ghi có thể bị throttle khi gần hết dung lượng | Index lớn làm truy vấn đắt hơn |

Không scale collector hoặc query nếu storage đã bão hòa mà chưa xử lý nguyên nhân. Tối ưu schema/index, retention, shard/partition, connection pool, read/write tier hoặc tăng năng lực backend theo tài liệu của storage vendor.

## 8. Autoscaling bằng Kubernetes

### 8.1. Horizontal Pod Autoscaler cho collector

HPA có thể scale collector dựa trên CPU utilization hoặc custom/external metrics. CPU là tín hiệu đơn giản nhưng không phản ánh đầy đủ queue backlog hoặc exporter latency. Với write path, nên xem xét custom metrics như spans received per second, exporter queue utilization, rejected spans hoặc CPU/memory kết hợp.

Ví dụ HPA theo CPU:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: jaeger-collector
  namespace: observability
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: jaeger-collector
  minReplicas: 2
  maxReplicas: 12
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 65
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 30
    scaleDown:
      stabilizationWindowSeconds: 300
~~~

Đây là ví dụ chính sách khởi đầu. Giá trị min/max và target phải dựa trên benchmark, quota cluster và năng lực storage. Cần đặt resources.requests.cpu cho container để HPA tính utilization. Không dùng CPU target làm tín hiệu duy nhất nếu bottleneck là network, storage hoặc queue.

### 8.2. HPA cho query

Query có thể dùng CPU, request rate, in-flight request hoặc latency nếu metrics adapter cung cấp. Ví dụ CPU HPA:

~~~yaml
apiVersion: autoscaling/v2
kind: HorizontalPodAutoscaler
metadata:
  name: jaeger-query
  namespace: observability
spec:
  scaleTargetRef:
    apiVersion: apps/v1
    kind: Deployment
    name: jaeger-query
  minReplicas: 2
  maxReplicas: 10
  metrics:
    - type: Resource
      resource:
        name: cpu
        target:
          type: Utilization
          averageUtilization: 60
  behavior:
    scaleUp:
      stabilizationWindowSeconds: 30
    scaleDown:
      stabilizationWindowSeconds: 300
~~~

Query HPA phải được điều chỉnh độc lập với collector HPA. Nếu storage đang chịu tải cao, tăng query replicas có thể làm tình trạng nặng hơn. Có thể đặt maxReplicas thấp hơn hoặc dùng custom metric có tính đến storage saturation.

### 8.3. Scale-down và shutdown có kiểm soát

Scale-down collector có thể ngắt kết nối OTLP hoặc dừng tiến trình khi đang có batch chờ export. Cấu hình termination grace period phù hợp, dùng readiness để ngừng nhận traffic trước khi dừng và xác minh shutdown/flush behavior của exporter. Hành vi flush và queue persistence phụ thuộc component; không giả định mọi span đang nằm trong memory đều được ghi kịp.

Query scale-down cần loại Pod khỏi Service endpoint trước khi kết thúc request đang xử lý. Dùng readiness probe và graceful termination để giảm lỗi 5xx khi rollout hoặc autoscale.

## 9. Phân bổ tài nguyên và độ sẵn sàng

Mỗi vai trò cần requests/limits dựa trên benchmark riêng. Collector thường nhạy với CPU, memory và network khi nhận/export span; Query nhạy với CPU, memory và storage latency khi xử lý search/fetch. Không sao chép một resource profile cho cả hai Deployment.

Các nguyên tắc:

- Đặt requests phản ánh tải bình thường và dùng làm cơ sở scheduling/HPA.
- Đặt memory limit đủ để tránh OOM nhưng vẫn bảo vệ node; cấu hình memory limiter bên trong Collector phù hợp giới hạn container.
- Theo dõi CPU throttling, GC/memory pressure và restart count.
- Dùng topology spread hoặc pod anti-affinity để tránh mọi replica nằm cùng node/zone.
- Dùng PodDisruptionBudget để giới hạn số replica bị gián đoạn cùng lúc.
- Cấu hình readiness/liveness theo endpoint mà release thực sự cung cấp.
- Giới hạn quyền ServiceAccount và network access theo vai trò.

PDB không thay thế capacity planning: nếu chỉ có hai replica và một replica luôn quá tải, PDB vẫn có thể cho phép gián đoạn ảnh hưởng đáng kể. Duy trì headroom đủ để một replica mất đi mà nhóm còn lại vẫn xử lý được tải dự kiến.

## 10. Kiểm thử tải đọc và ghi độc lập

Benchmark phải tách hai loại tải để xác định đường nào là nút thắt. Dùng trace tổng hợp và dữ liệu thử nghiệm; không tạo tải lớn trực tiếp lên production khi chưa có kế hoạch.

### 10.1. Kiểm thử write path

1. Bắt đầu với số collector replica nhỏ và một mức OTLP spans/second đã biết.
2. Tăng tải theo từng bậc; ghi lại throughput, CPU, memory, exporter queue, export errors và storage write latency.
3. Tăng collector replicas, giữ nguyên query replicas và cùng workload.
4. So sánh throughput và latency trước/sau scale-out.
5. Theo dõi storage để xác định thời điểm backend trở thành nút thắt.
6. Thử rollout hoặc mất một collector replica để quan sát retry, load redistribution và dữ liệu bị mất/từ chối.
7. Nếu dùng tail sampling, kiểm thử trace affinity và tỷ lệ trace bị thiếu span.

### 10.2. Kiểm thử read path

1. Nạp một tập trace có kích thước và phân bố gần với workload dự kiến.
2. Tạo các truy vấn theo Trace ID, service/operation và time range.
3. Tăng concurrency của query client, giữ nguyên collector replicas và write workload ổn định.
4. Ghi lại request rate, p50/p95/p99 latency, timeout, CPU, memory và storage read latency.
5. Tăng query replicas, giữ nguyên workload để đo lợi ích.
6. Kiểm tra truy vấn rộng và dashboard refresh để xác định giới hạn storage/index.
7. Xác nhận query replicas đều trả kết quả nhất quán theo retention và replication model.

### 10.3. Ma trận thử nghiệm

| Thử nghiệm | Collector replicas | Query replicas | Mục đích |
| --- | ---: | ---: | --- |
| Baseline | 2 | 2 | Ghi nhận tải và độ trễ ban đầu |
| Write scale-out | 4, rồi 6 | 2 | Đo năng lực ingest khi chỉ tăng collector |
| Read scale-out | 2 | 4, rồi 6 | Đo năng lực query khi chỉ tăng query |
| Mixed workload | Thay đổi riêng từng nhóm | Thay đổi riêng từng nhóm | Tìm điểm storage bão hòa |
| Replica failure | Giảm một collector/query | Giữ nhóm còn lại | Kiểm tra chịu lỗi và graceful shutdown |
| Storage pressure | Cố định replicas | Cố định replicas | Đo backpressure và ảnh hưởng hai đường |

Ghi lại image digest, config revision, storage version, node type, resource requests/limits, sampling policy và dataset cho mỗi lần benchmark. Nếu không cố định các yếu tố này, kết quả giữa hai lượt thử khó so sánh.

## 11. Các tín hiệu và cảnh báo vận hành

Tên metric cụ thể có thể khác theo Jaeger v2 release và Collector components. Khám phá metrics endpoint của binary đang chạy, xác nhận labels và đơn vị trước khi viết dashboard/cảnh báo. Không giả định metric name của một bản Collector khác sẽ có trong Jaeger image.

| Nhóm | Chỉ số/triệu chứng | Cảnh báo khi |
| --- | --- | --- |
| Collector receiver | Request/accepted spans, refused/rejected spans | Throughput giảm bất thường hoặc từ chối tăng |
| Collector processor | Dropped spans, memory limiter activation | Dữ liệu bị loại hoặc memory pressure kéo dài |
| Collector exporter | Export failures, retry, queue size/capacity, export latency | Queue tiến gần đầy hoặc lỗi ghi tăng |
| Collector Pod | CPU, memory, throttling, restarts | Saturation hoặc restart lặp lại |
| Query API | Request rate, p95/p99 latency, 5xx, timeout | Độ trễ hoặc lỗi vượt SLO |
| Query Pod | CPU, memory, concurrency | Tải cao kéo dài hoặc OOM |
| Storage | Read/write latency, connection errors, disk, IOPS, indexing lag | Backend trở thành bottleneck hoặc gần hết dung lượng |
| End-to-end | Ingest-to-query visibility delay, trace completeness | Trace xuất hiện trễ hoặc thiếu span |

Cảnh báo theo xu hướng và SLO thay vì một ngưỡng tùy ý. Ví dụ, queue tăng liên tục cùng export latency tăng là tín hiệu write path đang không theo kịp storage. Query p99 tăng cùng storage read latency tăng cho thấy cần điều tra backend hoặc query shape trước khi tăng replicas.

## 12. Sự cố thường gặp khi scale độc lập

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Thêm collector nhưng throughput không tăng | Storage đã bão hòa, gRPC connections dồn vào ít Pod hoặc CPU không phải bottleneck | Đo tải từng Pod, storage write latency và connection distribution |
| Queue exporter tăng sau scale-out | Storage không theo kịp tổng tốc độ ghi | Tối ưu backend, batch/concurrency và kiểm soát ingest rate |
| Trace tail-sampling thiếu span | Span cùng trace đến nhiều sampler replicas | Routing theo Trace ID hoặc thiết kế sampling phù hợp |
| Query thêm replica nhưng p99 không giảm | Storage read/index là nút thắt hoặc query quá rộng | Tối ưu index/query và backend capacity |
| Query timeout sau khi tăng collector | Write workload làm storage cạnh tranh đọc | Kiểm tra read/write I/O, backend tier và giới hạn ingest |
| Pod collector OOM khi scale-down | Batch/queue chưa flush hoặc memory limiter chưa phù hợp | Graceful shutdown, điều chỉnh queue/batch và memory headroom |
| UI có lúc tìm thấy trace, lúc không | Query replicas dùng backend/config không nhất quán hoặc storage visibility lag | So khớp config/digest và kiểm tra consistency/index lag |
| HPA dao động liên tục | Metric nhiễu, stabilization quá thấp hoặc tải ngắn hạn | Điều chỉnh stabilization, scale policies và metric window |
| Một replica nhận phần lớn OTLP | Kết nối gRPC lâu dài hoặc load balancing ở layer 4 | Dùng gateway/client-side balancing và kiểm tra connection reuse |
| Rollout làm tăng lỗi 5xx | Pod bị rút trước khi request kết thúc hoặc readiness sai | Graceful termination và probe phù hợp |

## 13. Quy trình rollout

Một lần thay đổi số replica hoặc tách vai trò nên đi theo trình tự:

1. Xác nhận Jaeger image digest, cấu hình collector/query và storage backend đang chạy.
2. Kiểm tra collector và query có cùng backend logical reference.
3. Triển khai query role riêng ở staging, kiểm tra API/UI và quyền storage.
4. Triển khai collector role riêng, gửi trace OTLP và xác nhận trace được ghi.
5. Tạo Service riêng cho OTLP và Query; kiểm tra selector chỉ chọn đúng Pod role.
6. Thiết lập resource requests/limits, probes, PDB, topology spread và NetworkPolicy.
7. Chạy benchmark write và read độc lập để xác định baseline.
8. Bật HPA hoặc tăng replicas theo từng bước, theo dõi storage và end-to-end visibility.
9. Kiểm tra graceful shutdown, retry, tail sampling affinity và hành vi khi một Pod mất.
10. Canary cấu hình mới trước khi mở rộng toàn bộ workload.
11. Ghi lại rollback plan gồm replica count, image digest, ConfigMap revision và storage compatibility.

Nếu tách vai trò từ một all-in-one Deployment, cần chuyển traffic theo từng đường. Trước hết đưa query traffic sang Query Service mới và xác nhận truy vấn; sau đó chuyển OTLP traffic sang collector Service mới. Chỉ giảm hoặc dừng Deployment cũ sau khi cả hai đường hoạt động và không còn traffic phụ thuộc. Tránh chuyển đồng thời cả ingest lẫn query nếu chưa có khả năng quan sát từng luồng.

## 14. Checklist thiết kế và vận hành

- [ ] Collector và Query được triển khai thành hai Deployment/role riêng khi cần scale độc lập.
- [ ] Cả hai dùng Jaeger v2 image đã pin và cấu hình đúng release.
- [ ] Collector bật OTLP receiver, processor và storage exporter cần thiết.
- [ ] Query bật storage extension và query extension.
- [ ] Collector exporter và Query đọc cùng backend logic.
- [ ] OTLP Service chỉ chọn collector Pods; Query Service chỉ chọn query Pods.
- [ ] Port, TLS, authentication và NetworkPolicy đúng theo từng vai trò.
- [ ] Requests/limits được benchmark riêng cho collector và query.
- [ ] HPA dùng metric phù hợp; CPU không phải tín hiệu duy nhất nếu queue/storage là bottleneck.
- [ ] Tail sampling có trace affinity hoặc kiến trúc phân phối state đã được kiểm chứng.
- [ ] Storage được sizing cho tổng tải ghi và đọc; read/write latency được theo dõi.
- [ ] Readiness, graceful shutdown, PDB và topology spread được cấu hình.
- [ ] Đã benchmark write scale-out và read scale-out độc lập.
- [ ] Đã kiểm thử mất replica, storage pressure và rollout.
- [ ] Có canary, rollback plan và release record cho mỗi thay đổi.

## 15. Kết luận vận hành

Tách collector và query thành các nhóm workload độc lập giúp Jaeger v2 phản ứng tốt hơn với hai kiểu tải khác nhau. Collector có thể tăng theo tốc độ OTLP và khả năng ghi; Query có thể tăng theo concurrency và độ phức tạp truy vấn. Việc tách này chỉ có ích khi hai vai trò dùng cấu hình storage nhất quán, Service định tuyến đúng, tài nguyên được đo riêng và storage còn đủ năng lực.

Hãy xem storage là dependency dùng chung, kiểm tra trace affinity nếu sử dụng tail sampling và đo cả write latency lẫn read latency trước khi quyết định tăng replica. Một thiết kế mở rộng tốt không chỉ làm số Pod tăng lên; nó phải chứng minh throughput, độ trễ, độ đầy đủ của trace và khả năng chịu lỗi được cải thiện trong benchmark có thể lặp lại.
