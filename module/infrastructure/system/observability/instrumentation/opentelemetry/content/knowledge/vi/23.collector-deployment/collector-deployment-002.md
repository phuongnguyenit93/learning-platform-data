# Triển khai OpenTelemetry Collector trên máy chủ, container và Kubernetes

## Mục tiêu học tập

Sau bài này, người học có thể:

- Chọn mô hình Collector phù hợp: agent, gateway hoặc sidecar.
- Triển khai Collector như một dịch vụ trên máy chủ Linux và quản lý bằng systemd.
- Đóng gói Collector bằng Docker hoặc Docker Compose, kết nối ứng dụng Java/Spring Boot qua mạng container.
- Triển khai Collector trên Kubernetes bằng Deployment, DaemonSet, Service, ConfigMap và Secret.
- Chọn vị trí thu thập logs, host metrics, application telemetry và dữ liệu từ node/pod.
- Cấu hình health checks, resource requests/limits, memory limiter, queue và persistent storage.
- Bảo vệ OTLP endpoints, quản lý quyền truy cập và tránh công khai cổng nhận telemetry ngoài ý muốn.
- Lập kế hoạch rollout, nâng cấp, scale và kiểm chứng traces, metrics, logs sau triển khai.

## Bối cảnh

Bài học thuộc module `OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY`. Module hướng dẫn tích hợp OpenTelemetry vào ứng dụng Java/Spring Boot để thu thập traces, metrics và logs có ngữ cảnh thống nhất, học thiết kế spans, propagation, sampling, semantic conventions và xuất telemetry qua Collector để chẩn đoán luồng yêu cầu xuyên dịch vụ.

OpenTelemetry Collector là thành phần nhận, xử lý và chuyển tiếp telemetry. Collector có thể chạy cùng máy với ứng dụng, trong container, trên từng node Kubernetes hoặc ở một cụm gateway tập trung. Cách triển khai quyết định đường mạng, quyền đọc logs, khả năng scale, độ bền của hàng đợi và phạm vi ảnh hưởng khi Collector gặp sự cố.

Không có một mô hình triển khai phù hợp cho mọi workload. Hãy bắt đầu từ nơi telemetry được tạo, yêu cầu xử lý dữ liệu, mức cô lập và khả năng vận hành của nền tảng.

## 1. Các mô hình triển khai Collector

### 1.1. Agent

Agent là Collector chạy gần nguồn phát telemetry, thường trên cùng máy chủ hoặc cùng node Kubernetes. Ứng dụng gửi OTLP đến agent cục bộ; agent có thể đọc log files, thu thập host metrics, gắn metadata rồi chuyển dữ liệu lên gateway/backend.

Ưu điểm:

- Giảm số kết nối từ ứng dụng đến gateway tập trung.
- Có thể đọc file logs và host metrics tại node.
- Gắn metadata node/pod gần nguồn phát.
- Giới hạn sự cố và cấu hình thu thập theo từng node.

Đổi lại, cần quản lý nhiều Collector instance và cập nhật cấu hình đồng bộ. Agent không nên xử lý các tác vụ stateful cần nhìn thấy toàn bộ trace phân tán nếu chưa có định tuyến phù hợp.

### 1.2. Gateway

Gateway là Collector chạy như một dịch vụ hoặc cụm tập trung. Nhiều ứng dụng/agent gửi telemetry đến gateway; gateway xử lý, lọc, lấy mẫu, batch và export đến backend.

Ưu điểm:

- Tập trung cấu hình export, authentication, filtering và routing.
- Dễ quản lý credentials đến backend.
- Có thể dùng chung một pipeline cho nhiều service.
- Có thể chạy các processor cần quan sát nhiều nguồn dữ liệu, như tail sampling, nếu trace được định tuyến nhất quán.

Gateway cần được thiết kế cho lưu lượng tổng hợp của nhiều ứng dụng. Khi scale ngang, cần phân biệt pipeline stateless có thể cân bằng tải thông thường với pipeline stateful cần affinity theo Trace ID.

### 1.3. Sidecar

Sidecar là Collector chạy trong cùng pod hoặc cùng đơn vị triển khai với một ứng dụng. Ứng dụng gửi OTLP qua `localhost`; sidecar có thể xử lý dữ liệu riêng cho ứng dụng đó trước khi chuyển tiếp.

Sidecar hữu ích khi cần cấu hình độc lập, cô lập tenant hoặc yêu cầu network boundary riêng. Nhược điểm là mỗi pod thêm một process/container, tiêu thụ CPU và memory; khi số pod tăng nhanh, số Collector instance cũng tăng theo.

### 1.4. Agent kết hợp gateway

Một kiến trúc phổ biến là ứng dụng gửi đến agent, agent gửi đến gateway, gateway export backend:

```mermaid
flowchart LR
    A[Spring Boot service] --> B[Node agent]
    C[Worker service] --> B
    D[Service on node khác] --> E[Node agent]
    B --> F[Collector gateway]
    E --> F
    F --> G[Telemetry backend]
```

Agent thu thập gần nguồn và gateway quản lý pipeline tập trung. Kiến trúc này phù hợp khi cần host logs/metrics hoặc metadata theo node. Nếu chỉ có application telemetry với lưu lượng nhỏ, ứng dụng có thể gửi trực tiếp đến gateway để giảm số thành phần.

### 1.5. Chọn mô hình theo nhu cầu

| Nhu cầu | Mô hình thường phù hợp | Điểm cần cân nhắc |
|---|---|---|
| Một máy chủ chạy vài ứng dụng | Collector service trên máy chủ | Quyền đọc file logs, systemd và tài nguyên dùng chung. |
| Ứng dụng chạy bằng Docker Compose | Collector container riêng | DNS service, volume config và port publish. |
| Thu thập logs/host metrics trên mỗi Kubernetes node | DaemonSet agent | Host mounts, RBAC và quyền đọc file. |
| Xử lý tập trung, export đến nhiều backend | Deployment gateway | HA, queue, resource limits và network policy. |
| Cấu hình riêng theo từng workload | Sidecar | Tài nguyên nhân theo số pod và lifecycle. |
| Tail sampling cho trace phân tán | Gateway có trace ID affinity | Mọi span cùng trace phải đến cùng sampler instance. |

## 2. Chuẩn bị trước khi triển khai

Trước khi cài Collector, xác định các thông tin sau:

1. **Nguồn dữ liệu:** Java Agent, Spring Boot SDK/starter, Prometheus scrape, file logs, host metrics hay Kubernetes events.
2. **Signals cần nhận:** traces, metrics, logs hoặc một tập con.
3. **Đường export:** OTLP đến backend, Prometheus scrape/Remote Write, hoặc exporter khác.
4. **Phiên bản và distribution:** Core, Contrib, Kubernetes distribution hoặc custom distribution có đúng receiver/processor/exporter cần dùng.
5. **Network:** địa chỉ listener, DNS, port, TLS/mTLS, proxy và firewall.
6. **Resource budget:** CPU, memory, disk queue và throughput giờ cao điểm.
7. **Identity:** `service.name`, environment, cluster, namespace, node và instance.
8. **Security:** credentials, secret storage, quyền đọc logs và chính sách dữ liệu nhạy cảm.

### 2.1. Chọn đúng Collector distribution

OpenTelemetry Collector có nhiều bản phân phối với tập component khác nhau. Bản Core phù hợp khi các component cần thiết đã có trong distribution; Contrib và các bản phân phối tùy biến cung cấp thêm receiver, processor và exporter. Kubernetes distribution thường bổ sung component phục vụ môi trường Kubernetes.

Một cấu hình có `filelog`, `hostmetrics`, `k8sattributes`, `load_balancing` hoặc exporter riêng có thể không chạy trên binary chỉ chứa Core. Hãy kiểm tra component inventory của binary/image được chọn trước khi triển khai.

Trong production, pin version cụ thể và tốt nhất pin image digest. Tránh dùng tag `latest`, vì một lần pull có thể thay đổi component, default, schema cấu hình hoặc behavior mà không có thay đổi trong repository của bạn.

### 2.2. Chuẩn hóa cấu hình Collector

Ví dụ pipeline OTLP tối giản dùng làm nền cho các môi trường:

```yaml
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
    limit_mib: 400
    spike_limit_mib: 100
  batch:

exporters:
  otlp:
    endpoint: telemetry-backend.example:4317
    tls:
      insecure: false

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    metrics:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
    logs:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
```

Đây là cấu hình minh họa. `limit_mib` và `spike_limit_mib` phải thấp hơn memory budget thực tế dành cho Collector, đồng thời để khoảng trống cho runtime và các thành phần khác. Endpoint, chứng thư TLS, authentication và exporter phải khớp backend. Chỉ bật pipeline/signal thực sự cần dùng.

Collector chỉ khởi tạo component được tham chiếu trong `service.extensions` hoặc `service.pipelines`. Khai báo receiver/processor/exporter ở đầu file nhưng không nối vào pipeline thì component đó không xử lý telemetry.

## 3. Triển khai trên máy chủ Linux

Mô hình máy chủ phù hợp khi ứng dụng Java chạy trực tiếp trên VM hoặc bare metal và bạn muốn Collector hoạt động như một system service.

### 3.1. Cài binary và cấu trúc thư mục

Chọn package/binary phù hợp với OS, architecture và Collector distribution. Có thể tổ chức thư mục như sau:

```text
/etc/otelcol-contrib/
  config.yaml
  certs/
/var/lib/otelcol-contrib/
  queue/
/var/log/otelcol-contrib/
```

- `/etc/otelcol-contrib`: cấu hình và chứng thư công khai cần đọc.
- `/var/lib/otelcol-contrib`: dữ liệu queue/checkpoint nếu dùng persistent storage.
- `/var/log/otelcol-contrib`: log file nếu không gửi log Collector đến journald/stdout.

Tạo user hệ thống riêng như `otelcol` và chỉ cấp quyền cần thiết. Nếu dùng `filelog` để đọc log ứng dụng, cấp quyền đọc đúng thư mục/file bằng group hoặc ACL. Không chạy Collector bằng root chỉ để giải quyết nhanh lỗi permission.

### 3.2. Cấu hình systemd service

Ví dụ unit file:

```ini
[Unit]
Description=OpenTelemetry Collector
After=network-online.target
Wants=network-online.target

[Service]
User=otelcol
Group=otelcol
ExecStart=/usr/bin/otelcol-contrib --config=/etc/otelcol-contrib/config.yaml
Restart=on-failure
RestartSec=5
NoNewPrivileges=true
ProtectSystem=strict
ProtectHome=true
ReadWritePaths=/var/lib/otelcol-contrib
WorkingDirectory=/var/lib/otelcol-contrib

[Install]
WantedBy=multi-user.target
```

Đường dẫn binary và tên executable phụ thuộc package/distribution đã cài. Nếu Collector cần đọc file logs, bổ sung quyền đọc hoặc bind mount phù hợp; nếu cần ghi queue, khai báo đúng thư mục trong `ReadWritePaths`. Các hardening options cần được kiểm tra với receiver/exporter thực tế để tránh chặn file, socket hoặc network cần thiết.

Nếu cấu hình dùng environment variables, có thể tham chiếu file môi trường qua `EnvironmentFile=` trong unit. Giữ secret trong file có quyền truy cập hạn chế hoặc secret manager; không ghi token vào unit file hay repository.

### 3.3. Khởi động và kiểm tra service

Các lệnh vận hành thường dùng:

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now otelcol-contrib
sudo systemctl status otelcol-contrib
sudo journalctl -u otelcol-contrib -f
```

Tên service có thể khác theo package. Trước khi bật auto-start, kiểm tra config bằng validation mode mà binary hỗ trợ, sau đó chạy service và xem startup logs để xác nhận component đã khởi tạo.

Nếu dùng `health_check` extension, khai báo endpoint chỉ bind trên interface cần thiết:

```yaml
extensions:
  health_check:
    endpoint: 127.0.0.1:13133

service:
  extensions: [health_check]
```

Không mở health endpoint ra mạng công cộng. Có thể dùng local monitoring hoặc hệ thống giám sát máy chủ để kiểm tra endpoint này.

### 3.4. Firewall và network

Chỉ mở các cổng cần thiết cho nguồn gửi telemetry. OTLP gRPC thường dùng `4317`, OTLP HTTP thường dùng `4318`; đây là các cổng mặc định phổ biến, không phải bắt buộc. Nếu ứng dụng cùng máy, có thể bind listener vào loopback và cấu hình endpoint `localhost`.

Nếu ứng dụng ở máy khác, giới hạn source CIDR/firewall và dùng TLS/mTLS hoặc authentication extension phù hợp. Không bind OTLP receiver trên mọi interface rồi để endpoint không xác thực có thể truy cập từ Internet.

## 4. Triển khai bằng Docker

Container phù hợp khi ứng dụng và hạ tầng đã được quản lý bằng image. Collector có thể chạy như một service độc lập trong cùng Docker network.

### 4.1. Image và volume cấu hình

Ví dụ Docker command:

```bash
docker run -d \
  --name otel-collector \
  --restart unless-stopped \
  --user 10001:10001 \
  -p 127.0.0.1:4317:4317 \
  -p 127.0.0.1:4318:4318 \
  -v ./otel-collector.yaml:/etc/otelcol-contrib/config.yaml:ro \
  otel/opentelemetry-collector-contrib:<pinned-version> \
  --config=/etc/otelcol-contrib/config.yaml
```

Thay `<pinned-version>` bằng version cụ thể và xác minh đường dẫn config/UID theo image. Chỉ publish port ra host khi cần; ví dụ trên giới hạn listener host ở loopback. Container không cần publish port nếu chỉ các container cùng network truy cập qua service/container DNS.

### 4.2. Docker Compose

Ví dụ một ứng dụng Spring Boot và Collector trong cùng network:

```yaml
services:
  app:
    image: example/orders-api:1.4.0
    environment:
      OTEL_SERVICE_NAME: orders-api
      OTEL_EXPORTER_OTLP_ENDPOINT: http://otel-collector:4318
      OTEL_EXPORTER_OTLP_PROTOCOL: http/protobuf
    depends_on:
      - otel-collector

  otel-collector:
    image: otel/opentelemetry-collector-contrib:<pinned-version>
    command: ["--config=/etc/otelcol-contrib/config.yaml"]
    volumes:
      - ./otel-collector.yaml:/etc/otelcol-contrib/config.yaml:ro
    ports:
      - "127.0.0.1:4317:4317"
      - "127.0.0.1:4318:4318"
    restart: unless-stopped
```

Trong Compose, service `app` gọi Collector bằng hostname `otel-collector`, không dùng `localhost`: trong container ứng dụng, `localhost` trỏ về chính container ứng dụng. `depends_on` kiểm soát thứ tự khởi chạy cơ bản, không bảo đảm Collector đã sẵn sàng nhận dữ liệu. Cấu hình retry ở exporter/SDK và health check phù hợp để xử lý giai đoạn khởi động.

### 4.3. Chọn port publish

Nếu chỉ ứng dụng cùng Compose network gửi OTLP, bỏ phần `ports` để không mở receiver ra host. Nếu cần truy cập từ host để debug, bind vào `127.0.0.1`. Nếu cần nhận từ mạng khác, dùng firewall, TLS/authentication và giới hạn network.

### 4.4. Non-root và filesystem

Chạy Collector với UID/GID không phải root khi image hỗ trợ. Mount config read-only. Nếu dùng `file_storage`, mount một volume ghi được vào thư mục storage. Nếu dùng `filelog`, mount log directory read-only và cấp quyền đọc phù hợp. Không bật `read_only` root filesystem mà quên cấp volume cho các thư mục runtime cần ghi.

## 5. Persistent queue và độ bền dữ liệu

Batch processor chỉ gom dữ liệu trong bộ nhớ; nó không phải durable queue. Nếu cần chịu được backend tạm thời mất kết nối hoặc Collector restart, cấu hình exporter sending queue với storage extension phù hợp.

Ví dụ cấu hình:

```yaml
extensions:
  file_storage:
    directory: /var/lib/otelcol/queue

exporters:
  otlp:
    endpoint: telemetry-backend.example:4317
    sending_queue:
      enabled: true
      storage: file_storage
    retry_on_failure:
      enabled: true

service:
  extensions: [file_storage]
```

Ví dụ cần được đối chiếu với phiên bản exporter và storage extension đang dùng. Volume phải tồn tại, có quyền ghi và đủ dung lượng. Persistent queue giảm nguy cơ mất dữ liệu khi backend tạm thời không sẵn sàng, nhưng không bảo đảm exactly-once; retry có thể tạo duplicate và disk đầy vẫn có thể làm queue ngừng nhận dữ liệu.

Trên máy chủ dùng filesystem riêng hoặc thư mục dữ liệu được giám sát. Với Docker, dùng named volume. Trên Kubernetes, cân nhắc PVC hoặc volume theo node tùy topology. Không chia sẻ một thư mục file queue giữa nhiều Collector replica cùng ghi nếu storage extension không hỗ trợ mô hình đó.

## 6. Triển khai trên Kubernetes

Kubernetes thường dùng hai lớp Collector:

- **Agent DaemonSet:** một pod trên mỗi node, nhận OTLP từ workload và thu thập dữ liệu node.
- **Gateway Deployment:** một hoặc nhiều pod tập trung, xử lý và export telemetry.

Sidecar có thể được dùng cho workload cần cô lập đặc biệt. Hãy tránh tạo quá nhiều Collector instance nếu không có nhu cầu cụ thể.

### 6.1. ConfigMap chứa cấu hình Collector

Ví dụ ConfigMap cho gateway:

```yaml
apiVersion: v1
kind: ConfigMap
metadata:
  name: otel-gateway-config
  namespace: observability
data:
  config.yaml: |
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
        limit_mib: 700
        spike_limit_mib: 150
      batch:

    exporters:
      otlp:
        endpoint: telemetry-backend.observability.svc:4317
        tls:
          insecure: false

    extensions:
      health_check:
        endpoint: 0.0.0.0:13133

    service:
      extensions: [health_check]
      pipelines:
        traces:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [otlp]
        metrics:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [otlp]
        logs:
          receivers: [otlp]
          processors: [memory_limiter, batch]
          exporters: [otlp]
```

ConfigMap phù hợp cho cấu hình không bí mật. Không lưu token, private key hoặc password trong ConfigMap. Tham chiếu Kubernetes Secret qua environment variable hoặc mounted file theo cách exporter hỗ trợ.

### 6.2. Gateway Deployment

Ví dụ manifest rút gọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-gateway
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: otel-gateway
  template:
    metadata:
      labels:
        app: otel-gateway
    spec:
      serviceAccountName: otel-gateway
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:<pinned-version>
          args: ["--config=/conf/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: otlp-http
              containerPort: 4318
            - name: health
              containerPort: 13133
          resources:
            requests:
              cpu: 250m
              memory: 512Mi
            limits:
              cpu: "1"
              memory: 1Gi
          readinessProbe:
            httpGet:
              path: /
              port: health
            initialDelaySeconds: 5
            periodSeconds: 10
          livenessProbe:
            httpGet:
              path: /
              port: health
            initialDelaySeconds: 15
            periodSeconds: 20
          volumeMounts:
            - name: config
              mountPath: /conf
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: otel-gateway-config
```

Các con số CPU/memory chỉ là ví dụ; hãy đo theo signal volume, processor và exporter thực tế. `memory_limiter.limit_mib` phải thấp hơn container memory limit và chừa khoảng trống cho Go runtime, queue cùng các cấu trúc nội bộ. Nếu Collector dùng RBAC hoặc Secret, bổ sung ServiceAccount/volume mounts tương ứng.

### 6.3. Service nội bộ cho gateway

```yaml
apiVersion: v1
kind: Service
metadata:
  name: otel-gateway
  namespace: observability
spec:
  type: ClusterIP
  selector:
    app: otel-gateway
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
```

Ứng dụng trong cluster gửi đến `otel-gateway.observability.svc:4317` hoặc endpoint HTTP tương ứng. `ClusterIP` chỉ cung cấp endpoint nội bộ; không dùng `LoadBalancer`/`NodePort` trừ khi có yêu cầu nhận telemetry từ ngoài cluster và đã thiết kế bảo vệ mạng.

### 6.4. Agent DaemonSet

DaemonSet phù hợp khi cần một Collector trên mỗi node. Ứng dụng có thể gửi OTLP đến node-local endpoint; agent đọc logs/host metrics và chuyển dữ liệu lên gateway.

Ví dụ manifest khung:

```yaml
apiVersion: apps/v1
kind: DaemonSet
metadata:
  name: otel-agent
  namespace: observability
spec:
  selector:
    matchLabels:
      app: otel-agent
  template:
    metadata:
      labels:
        app: otel-agent
    spec:
      serviceAccountName: otel-agent
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:<pinned-version>
          args: ["--config=/conf/agent.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
              hostPort: 4317
            - name: otlp-http
              containerPort: 4318
              hostPort: 4318
          resources:
            requests:
              cpu: 100m
              memory: 256Mi
            limits:
              cpu: 500m
              memory: 512Mi
          volumeMounts:
            - name: config
              mountPath: /conf
              readOnly: true
            - name: pod-logs
              mountPath: /var/log/pods
              readOnly: true
      volumes:
        - name: config
          configMap:
            name: otel-agent-config
        - name: pod-logs
          hostPath:
            path: /var/log/pods
```

Đây là khung để giải thích mô hình, không phải manifest production hoàn chỉnh. `hostPort` chiếm port trên node và có thể ảnh hưởng scheduling; dùng node-local discovery/host networking theo chuẩn của nền tảng. Nếu không cần ứng dụng gửi trực tiếp đến agent qua node IP, có thể bỏ `hostPort` và chọn cách expose khác.

Khi dùng `filelog`, mount đúng thư mục log thực tế của runtime và cấu hình include paths phù hợp. Khi dùng `hostmetrics`, mount/namespace và quyền truy cập `/proc`, `/sys` phải theo tài liệu receiver. Không mount toàn bộ host filesystem nếu chỉ cần một vài nguồn dữ liệu.

### 6.5. RBAC và Kubernetes attributes

`k8sattributes` processor cần quyền đọc metadata Kubernetes thông qua API server. Tạo ServiceAccount và Role/ClusterRole chỉ cấp quyền cần thiết, thường gồm `get`, `list`, `watch` cho pods, namespaces, nodes và các resource thực sự được dùng trong extraction rules.

Không gắn ClusterRole rộng chỉ để làm ví dụ ngắn. Nếu chỉ cần metadata pod trong một namespace, có thể thu hẹp scope và quyền. Xác minh processor chạy trước các processor/policy cần Resource attributes đó.

### 6.6. Secret và chứng thư

Tạo Secret riêng cho credentials hoặc certificate, sau đó mount file read-only hoặc expose qua environment variable theo cấu hình exporter. Không commit Secret manifest chứa giá trị thật. Trong production, ưu tiên external secret manager hoặc cơ chế secret management của nền tảng.

### 6.7. Readiness, liveness và startup

`health_check` extension cung cấp endpoint cho probe. Readiness giúp Service ngừng gửi traffic đến pod chưa sẵn sàng; liveness giúp Kubernetes khởi động lại process bị treo. Nếu exporter backend tạm thời lỗi, Collector vẫn có thể hoạt động và queue dữ liệu; không nên thiết kế readiness sao cho mọi sự cố backend đều làm pod bị loại khỏi Service rồi tạo vòng lặp reconnect.

Với Collector khởi động chậm do nhiều component hoặc tải cấu hình lớn, dùng `startupProbe` để tránh liveness probe kill process trước khi hoàn tất khởi động. Probe chỉ là một tín hiệu health, không thay thế kiểm tra queue, exporter failure và dropped telemetry.

### 6.8. Autoscaling và replica

Gateway stateless có thể scale bằng Deployment replicas và HPA dựa trên CPU/memory hoặc custom metrics. Cần xem throughput, exporter queue, retry, batch size và backend capacity; tăng replica không tự giải quyết bottleneck ở backend.

Nếu pipeline có tail sampling hoặc stateful routing, không scale như một gateway stateless thông thường. Cần đảm bảo tất cả span của cùng Trace ID đến cùng instance, thường bằng agent-side load balancing exporter dùng `routing_key: traceID` và service discovery phù hợp.

## 7. Triển khai bằng OpenTelemetry Operator

Trong Kubernetes, OpenTelemetry Operator có thể quản lý Collector custom resources, tạo workload/service và hỗ trợ auto-instrumentation cho một số ngôn ngữ/framework. Operator giúp chuẩn hóa lifecycle nhưng không loại bỏ nhu cầu hiểu cấu hình Collector và quyền Kubernetes.

Quy trình thường gồm:

1. Cài Operator theo version tương thích với Kubernetes cluster.
2. Tạo `OpenTelemetryCollector` custom resource mô tả mode (`deployment`, `daemonset` hoặc `statefulset`), image, config, resources và volumes.
3. Tạo Secret/ConfigMap hoặc tham chiếu cấu hình theo CRD được hỗ trợ.
4. Kiểm tra resource do Operator tạo: pod, Service, RBAC, probes và mounts.
5. Kiểm tra logs của Operator và Collector khi reconcile hoặc reload.

Ví dụ CRD schema và các trường hỗ trợ thay đổi theo Operator release. Không copy một manifest CRD cũ vào cluster mới mà chưa kiểm tra version. Operator cũng không tự bảo đảm một receiver/exporter có trong image; distribution vẫn phải chứa component cần dùng.

## 8. Network, TLS và bảo vệ endpoint

Collector thường nhận telemetry có thể chứa trace attributes, log bodies, resource metadata và business context. Vì vậy endpoint OTLP là một điểm tiếp nhận dữ liệu nhạy cảm.

### 8.1. Chỉ expose endpoint cần thiết

| Cổng mặc định phổ biến | Vai trò | Khuyến nghị |
|---|---|---|
| `4317` | OTLP gRPC receiver | Chỉ cho phép các workload/agent được phép gửi. |
| `4318` | OTLP HTTP receiver | Chỉ bật nếu ứng dụng hoặc agent dùng OTLP HTTP. |
| `13133` | Health check extension | Chỉ dùng cho probe/monitoring nội bộ. |
| `8888` | Internal Collector telemetry trong nhiều cấu hình | Bảo vệ như endpoint metrics nội bộ; không mặc định mở công khai. |

Các cổng có thể thay đổi trong config. `containerPort` hoặc Kubernetes Service port chỉ mô tả/expose cổng; receiver phải thực sự bind trên đúng địa chỉ và port.

### 8.2. TLS và authentication

Khi dữ liệu đi qua network không tin cậy, cấu hình TLS/mTLS và authentication extension phù hợp. Quản lý CA, certificate rotation và client credentials theo lifecycle của nền tảng. Không dùng `insecure: true` trong production chỉ để bỏ qua lỗi certificate.

### 8.3. NetworkPolicy và firewall

Trong Kubernetes, giới hạn pod/namespace nào được kết nối OTLP receiver bằng NetworkPolicy. Với máy chủ, dùng firewall để giới hạn nguồn. Với Docker, hạn chế port publish và network membership. Gateway nên chỉ chấp nhận agent/workload đã xác thực.

### 8.4. Giảm dữ liệu nhạy cảm

Dùng processors để lọc/redact attributes và log fields không cần thiết trước khi export. Tránh thu thập token, password, cookie, session secret, dữ liệu thanh toán hoặc PII không có mục đích hợp lệ. Cấu hình quyền đọc log files theo nguyên tắc least privilege.

## 9. Quản lý tài nguyên và hiệu năng

### 9.1. Memory limiter và container memory limit

Collector xử lý batch, queue, trace state, Resource và attributes trong memory. Nếu Kubernetes giới hạn pod ở 1 GiB, không cấu hình `memory_limiter` cho phép Collector dùng hết 1 GiB; cần để khoảng trống cho Go runtime, heap overhead và các buffer khác.

Theo dõi:

- Memory usage và RSS của process/container.
- Số lượng telemetry nhận và gửi.
- Exporter queue size/capacity.
- Retry và send failures.
- Refused/dropped telemetry từ memory limiter.
- CPU, GC pause và batch/processor latency.

### 9.2. CPU và batch

Batch processor gom telemetry để giảm overhead network/export. Batch quá lớn có thể tăng memory và latency; batch quá nhỏ làm tăng số request export. Điều chỉnh theo throughput, payload size và backend limits.

### 9.3. Disk queue

Nếu dùng file storage, theo dõi disk usage, inode, I/O latency và quyền ghi. Đặt quota hoặc volume capacity phù hợp; cảnh báo trước khi disk đầy. Khi queue đầy, Collector có thể từ chối dữ liệu mới hoặc retry kéo dài tùy exporter/config.

### 9.4. Scale agent và gateway

DaemonSet thường scale theo số node; gateway scale theo throughput và processing workload. Đừng chỉ dựa vào CPU average. Với pipeline stateful, số replica và routing strategy là một phần của correctness. Khi rollout, membership thay đổi có thể khiến trace đang chạy bị phân tán sang nhiều gateway.

## 10. Cập nhật cấu hình và rollout

Collector đọc config khi khởi động; không giả định mọi thay đổi ConfigMap được áp dụng tự động cho process đang chạy. Một số cách triển khai cần restart pod/service hoặc dùng cơ chế reload được hỗ trợ rõ ràng.

Quy trình rollout an toàn:

1. Lưu cấu hình vào version control, loại bỏ secret khỏi file.
2. Kiểm tra syntax và component availability bằng đúng binary/image version.
3. Chạy canary trên một node hoặc một gateway replica.
4. Gửi test traces/metrics/logs và xác minh backend nhận đủ signals.
5. Theo dõi exporter queue, retry, memory, CPU và dropped data.
6. Mở rộng rollout theo từng nhóm.
7. Giữ lại config/image version trước để rollback.

Trong Kubernetes, có thể thêm checksum của ConfigMap vào pod template annotation để Deployment tạo rollout khi config đổi. Cách khác là dùng GitOps/Operator với cơ chế reconcile có kiểm soát.

Pin image version và digest để bảo đảm mọi pod chạy cùng một binary. Nâng Collector version cần kiểm tra breaking changes của component config, default, feature gate và telemetry semantics.

## 11. Kiểm chứng sau triển khai

### 11.1. Kiểm tra process/pod

Trên máy chủ:

```bash
systemctl is-active otelcol-contrib
journalctl -u otelcol-contrib --since "10 minutes ago"
```

Docker:

```bash
docker ps
docker logs --since 10m otel-collector
docker inspect otel-collector
```

Kubernetes:

```bash
kubectl -n observability get pods -o wide
kubectl -n observability get svc
kubectl -n observability describe pod <collector-pod>
kubectl -n observability logs deploy/otel-gateway --since=10m
```

Thay tên service, container, namespace và pod theo môi trường thật.

### 11.2. Kiểm tra receiver và exporter

- Xác nhận ứng dụng gửi đúng endpoint/protocol.
- Kiểm tra receiver bind đúng interface/port.
- Xác nhận Collector khởi tạo đúng pipeline và exporter.
- Kiểm tra TLS handshake, authentication và DNS.
- Quan sát exporter queue, retry, send failures và backend rejection.

### 11.3. Gửi telemetry thử

Gửi một HTTP request qua Spring Boot service, sau đó kiểm tra:

- Trace có server span và downstream span mong đợi.
- Metrics có service Resource identity và giá trị tăng đúng.
- Logs có severity, service identity và trace correlation nếu đã cấu hình.
- Collector export thành công đến backend.

Một health check HTTP 200 chỉ chứng minh endpoint health phản hồi. Nó không chứng minh Collector đã nhận và export đủ traces, metrics, logs.

## 12. Troubleshooting theo môi trường

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| systemd service không start | Sai binary path, config path, quyền file hoặc component không có trong distribution. | Xem `journalctl`, kiểm tra config bằng đúng binary và kiểm tra quyền. |
| Collector không đọc được log | User không có quyền đọc file hoặc glob/path sai. | Kiểm tra owner/group/ACL và mount path; cấp quyền tối thiểu. |
| Container app không kết nối Collector | Dùng `localhost` thay vì service DNS, port chưa expose trong network hoặc receiver bind sai. | Dùng hostname service và kiểm tra network/port. |
| Docker port mở nhưng không nhận telemetry | Receiver chưa được nối vào pipeline hoặc chỉ bind loopback bên trong container. | Kiểm tra config và receiver endpoint. |
| Kubernetes pod CrashLoopBackOff | Config sai, thiếu component, Secret/volume thiếu hoặc memory limit quá thấp. | Xem pod events/logs và kiểm tra image/config cùng nhau. |
| Service không route đến gateway | Selector/label sai hoặc port/targetPort không khớp. | Kiểm tra Service endpoints và pod labels. |
| Readiness probe fail | `health_check` extension chưa khai báo/bind sai hoặc probe path/port sai. | Đồng bộ extension endpoint với probe. |
| Collector bị OOMKilled | Buffer/queue quá lớn, thiếu memory limiter hoặc pod limit thấp. | Giảm tải, đặt memory limiter, điều chỉnh batch/queue và tăng resource sau khi đo. |
| Log file bị đọc lặp sau restart | Filelog checkpoint không bền hoặc storage path thay đổi. | Cấu hình file storage/checkpoint và kiểm tra rotation behavior. |
| Backend tạm ngừng làm mất telemetry | Không có retry/queue phù hợp hoặc queue đầy. | Cấu hình retry, sending queue/persistent storage và cảnh báo dung lượng. |
| Scale gateway làm trace thiếu span | Load balancing thông thường chia một trace sang nhiều tail sampler. | Route theo Trace ID hoặc tách pipeline stateful. |
| Pod chạy nhưng không export | Exporter chưa được tham chiếu trong pipeline, endpoint/TLS sai hoặc sampler loại trace. | Kiểm tra service.pipelines, exporter logs và sampling decisions. |

## 13. Lựa chọn triển khai theo tình huống

### 13.1. Một VM chạy Spring Boot

Chạy Collector như systemd service cùng máy. Ứng dụng gửi OTLP qua loopback; Collector export qua TLS đến backend. Nếu cần đọc file logs, cấp quyền cho user Collector và theo dõi checkpoint/storage.

### 13.2. Docker Compose cho môi trường tích hợp

Chạy Collector container cùng network với ứng dụng. Ứng dụng dùng service DNS `otel-collector`; config được mount read-only. Không publish OTLP ports ra host nếu không cần. Dùng volume riêng cho persistent queue khi test khả năng chịu gián đoạn backend.

### 13.3. Kubernetes cluster cần host telemetry

Dùng DaemonSet agent để thu thập host metrics và node logs, đồng thời nhận OTLP từ workload node-local. Agent chuyển dữ liệu đến gateway Service. Cấp RBAC và host mounts có chọn lọc; dùng NetworkPolicy để giới hạn nguồn gửi.

### 13.4. Kubernetes cluster có nhiều service

Dùng Deployment gateway để tập trung export và xử lý. Có thể scale nhiều replica cho pipeline stateless. Nếu cần tail sampling, định tuyến span theo Trace ID đến gateway sampler tương ứng; không dựa vào round-robin Service thông thường.

## 14. Checklist trước khi đưa vào production

- [ ] Chọn đúng Collector distribution và version có đủ components.
- [ ] Pin image/binary version; không dùng `latest`.
- [ ] Chọn rõ agent, gateway hoặc sidecar theo nhu cầu.
- [ ] Receiver/exporter được nối đúng vào `service.pipelines`.
- [ ] Chỉ mở OTLP endpoints cần thiết và giới hạn network access.
- [ ] Bật TLS/authentication khi dữ liệu đi qua network không tin cậy.
- [ ] Không lưu credentials trong ConfigMap hoặc repository.
- [ ] Chạy non-root và cấp quyền đọc/ghi tối thiểu.
- [ ] Đặt CPU/memory requests/limits và memory limiter tương ứng.
- [ ] Cấu hình retry/queue/storage nếu yêu cầu độ bền cần thiết.
- [ ] Cấu hình health checks và probes đúng endpoint.
- [ ] Với Kubernetes agent, kiểm tra host mounts, RBAC và DaemonSet scheduling.
- [ ] Với gateway stateful, kiểm tra routing theo Trace ID.
- [ ] Có dashboard/cảnh báo cho memory, queue, exporter failures và dropped telemetry.
- [ ] Kiểm thử traces, metrics, logs end-to-end sau rollout.
- [ ] Có quy trình nâng cấp, canary và rollback.

## Kết luận

OpenTelemetry Collector có thể chạy như system service trên máy chủ, container độc lập hoặc workload Kubernetes dạng DaemonSet, Deployment hay sidecar. Agent phù hợp với thu thập gần nguồn; gateway phù hợp với xử lý và export tập trung; sidecar dành cho trường hợp cần cô lập riêng. Triển khai thành công đòi hỏi chọn đúng distribution, cấu hình network/TLS, quyền đọc logs, resource limits, queue/storage, health checks và quy trình rollout. Với pipeline stateful như tail sampling, routing theo Trace ID là điều kiện đúng đắn khi scale. Sau khi triển khai, hãy gửi telemetry thử và xác minh cả ba signals đến backend; trạng thái process hoặc probe khỏe mạnh không đủ chứng minh toàn bộ pipeline hoạt động.

## Tài liệu tham khảo

- [OpenTelemetry Collector deployment patterns](https://opentelemetry.io/docs/collector/deploy/)
- [OpenTelemetry Collector on Kubernetes](https://opentelemetry.io/docs/platforms/kubernetes/collector/)
- [OpenTelemetry Collector configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector Contrib](https://github.com/open-telemetry/opentelemetry-collector-contrib)
- [OpenTelemetry Operator](https://github.com/open-telemetry/opentelemetry-operator)
