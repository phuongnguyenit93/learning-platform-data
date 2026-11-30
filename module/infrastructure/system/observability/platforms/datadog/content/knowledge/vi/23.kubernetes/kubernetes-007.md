# Thu thập logs và APM từ pod ứng dụng

Một pod có logs không đồng nghĩa đã có APM. Một Agent đã bật trace receiver cũng chưa đủ để ứng dụng tạo traces. Muốn điều tra một request từ lỗi trong log đến đoạn gọi dependency chậm, cần cấu hình đúng cả đường logs, đường traces và metadata liên kết.

Bài học dùng ứng dụng Java minh họa trên Kubernetes Linux: ứng dụng ghi JSON logs ra stdout, Datadog Agent đọc logs trên node, Java tracing SDK gửi traces đến Agent qua Unix Domain Socket. Các phần cấu hình được tách rõ để bạn thay bằng runtime hoặc cơ chế instrumentation phù hợp.

## 1. Hai đường thu thập độc lập, một ngữ cảnh điều tra

```mermaid
flowchart LR
    R[Request đến ứng dụng] --> A[Process trong container app]
    A --> J[JSON log ra stdout/stderr]
    J --> K[Log files do runtime/Kubernetes quản lý]
    K --> L[Datadog Logs Agent trên node]
    A --> S[Tracing SDK]
    S --> U[Unix Domain Socket của Agent cùng node]
    U --> T[Datadog Trace Agent]
    L --> D[Datadog logs]
    T --> P[Datadog APM]
    D -. env, service, version và trace context .-> P
```

Kubernetes có cơ chế xử lý stdout/stderr của container và lưu logs theo cấu hình node/runtime; hệ thống lưu logs tập trung cần một thành phần thu thập riêng. [Kubernetes logging architecture](https://kubernetes.io/docs/concepts/cluster-administration/logging/).

| Đường | Nguồn tạo dữ liệu | Thành phần nhận gần ứng dụng | Điều kiện riêng |
|---|---|---|---|
| Logs | Logging framework hoặc stdout/stderr | Logs Agent/collector đã chọn | Nguồn log, quyền đọc, discovery |
| APM | Tracing SDK/instrumentation | Trace receiver của Agent | SDK được nạp và endpoint truy cập được |
| Liên kết | Context của request cùng metadata | Pipeline và giao diện Datadog | IDs được ghi/parse đúng, dữ liệu có sẵn |

Đừng sửa cả hai đường cùng lúc chỉ vì một phía chưa có dữ liệu. Xác định đường nào đang thiếu và kiểm tra từ nguồn theo từng chặng.

## 2. Phạm vi và điều kiện của ví dụ

Ví dụ giả định:

- Datadog Agent đã được triển khai trên các node cần quan sát.
- Agent gửi được dữ liệu đến đúng organization và Datadog site.
- Namespace Agent là `observability`.
- Namespace ứng dụng là `payments`.
- Ứng dụng có image do nhóm quản lý.
- Image chứa ứng dụng tại `/app/checkout.jar` và Datadog Java agent tại `/opt/datadog/dd-java-agent.jar`.
- Java SDK và logging dependencies đã được chọn phiên bản tương thích.
- Môi trường cho phép ứng dụng truy cập UDS bằng cấu hình mount tương ứng.

Đây là ví dụ triển khai, không phải image mẫu có sẵn để pull nguyên trạng. Thay image, đường dẫn và endpoint kiểm thử theo ứng dụng thực tế.

| Trách nhiệm | Nhóm sở hữu thường gặp |
|---|---|
| Agent, socket, quyền đọc log node | Nền tảng |
| Image, logging, instrumentation | Ứng dụng |
| Tags, filtering, retention | Ứng dụng và vận hành |
| Credentials Datadog | Nhóm quản lý secret |
| Kiểm chứng và xử lý sự cố | Phối hợp hai nhóm |

Với môi trường hạn chế hostPath hoặc có cơ chế thu thập khác như managed/serverless, chọn đường kết nối được nền tảng hỗ trợ. Không mặc định mọi cluster cho phép mẫu Linux UDS này.

## 3. Bật logs và trace receiver trên Agent

Chọn schema tương ứng với cách quản lý Agent; không đặt đồng thời cả hai đoạn dưới đây như hai bộ triển khai mới.

### Nếu dùng Datadog Operator

Fragment để hợp nhất vào `DatadogAgent` hiện có:

```yaml
spec:
  features:
    logCollection:
      enabled: true
      containerCollectAll: false
    apm:
      enabled: true
      unixDomainSocketConfig:
        path: /var/run/datadog/apm.socket
```

### Nếu dùng chart Agent trực tiếp

Fragment trong values của chart `datadog/datadog`:

```yaml
datadog:
  logs:
    enabled: true
    containerCollectAll: false
  apm:
    socketEnabled: true
    hostSocketPath: /var/run/datadog/
    socketPath: /var/run/datadog/apm.socket
```

Datadog hỗ trợ gửi traces qua UDS, TCP hoặc Kubernetes Service và khuyến nghị UDS cho môi trường phù hợp. SDK ứng dụng vẫn cần được cài và cấu hình để tạo/gửi traces. [Kubernetes APM trace collection](https://docs.datadoghq.com/containers/kubernetes/apm/).

Với logs, collect-all tắt nghĩa là chỉ những nguồn có cấu hình logs tường minh mới được thu. [Kubernetes log collection](https://docs.datadoghq.com/containers/kubernetes/log/).

### Kiểm tra sau khi đổi cấu hình

- Agent trên node có workloads và containers tương ứng đang khỏe.
- Logs collection đang bật.
- Trace receiver lắng nghe đúng socket đã chọn.
- Host directory và socket path thực tế khớp với phía ứng dụng.
- Các filter đang có không loại workload thử.
- Không có bộ Agent thứ hai cùng thu nguồn ngoài chủ đích.

Các fragment không thay credentials, site hoặc toàn bộ cấu hình hiện có. Áp dụng qua đúng nguồn quản lý để tránh reconcile ghi đè sửa đổi tạm.

## 4. Ứng dụng phải thực sự được instrument

Có ba cách thường dùng:

| Cách | Nơi quản lý | Điểm cần xác nhận |
|---|---|---|
| Single Step Instrumentation | Chính sách Agent/nền tảng | Workload có nằm trong phạm vi và runtime được hỗ trợ không |
| Local SDK injection | Labels/annotations của pod | Pod mới được mutation và thư viện được nạp |
| SDK đóng gói trong image | Build và startup ứng dụng | Artifact, đường dẫn và thứ tự khởi động đúng |

Datadog khuyến nghị SSI khi phù hợp; cách cài thủ công vẫn được mô tả cho trường hợp cần tự quản lý SDK. Với Java, tracing cần nạp `dd-java-agent.jar` bằng cơ chế hỗ trợ, chẳng hạn `-javaagent`. [Tracing Java applications](https://docs.datadoghq.com/tracing/trace_collection/automatic_instrumentation/dd_libraries/java/).

Trong ví dụ chính, image và lệnh khởi động sở hữu instrumentation. Không đồng thời yêu cầu một cơ chế injection khác cài thêm SDK cho cùng process.

Một biến như `DD_SERVICE=checkout` chỉ đặt cấu hình nhận diện. Nó không cài SDK, không instrument HTTP framework và không tự tạo spans.

### SDK phải có công việc để quan sát

Sau khởi động, cần gửi request hoặc chạy tác vụ có instrumentation. Startup log “tracer initialized” là bằng chứng SDK đã bắt đầu, chưa chứng minh một trace đã đến Datadog.

Các framework và thư viện có mức hỗ trợ khác nhau. Nếu request HTTP có span nhưng lời gọi thư viện riêng chưa có span, kiểm tra coverage của integration trước khi kết luận đường export bị lỗi.

## 5. Chọn cách kết nối pod đến Agent

### UDS trong ví dụ này

Ứng dụng dùng:

```text
DD_TRACE_AGENT_URL=unix:///var/run/datadog/apm.socket
```

Pod cần nhìn thấy socket tương ứng trên node nơi nó đang chạy. Agent trên node đó phải tạo và lắng nghe socket; quyền filesystem phải cho phép process ứng dụng truy cập.

Không dùng `http://localhost:8126` chỉ vì Agent chạy trong cùng cluster. Trong pod thông thường, localhost thuộc network namespace của pod, không tự trỏ đến node Agent.

### Các phương án khác

| Phương án | Cấu hình ứng dụng thường gặp | Điều kiện phía nhận |
|---|---|---|
| UDS | `DD_TRACE_AGENT_URL=unix://...` | Socket và mount phù hợp |
| Host IP + TCP | `DD_AGENT_HOST` từ `status.hostIP` | Agent nhận TCP và đường mạng được cho phép |
| Kubernetes Service | Endpoint/DNS theo cấu hình đã chọn | Service, endpoints và receiver phù hợp |
| Admission Controller | Inject URL/host và volumes | Webhook, scope và mode đúng |

Datadog Admission Controller hỗ trợ các communication modes như socket, hostip và service; nó có thể inject biến môi trường và volume cần thiết vào pod mới. [Datadog Admission Controller](https://docs.datadoghq.com/containers/cluster_agent/admission_controller/).

Chọn một đường chính để kiểm chứng. Không thêm nhiều biến endpoint có giá trị mâu thuẫn rồi hy vọng SDK tự chọn đúng.

Đường Agent trace protocol trong ví dụ không phải OTLP endpoint. Không đổi socket URL thành cổng 4318 nếu chưa đổi SDK và receiver theo một kiến trúc OTLP riêng.

## 6. Metadata thống nhất trước khi đưa dữ liệu vào Datadog

Ví dụ dùng:

```text
env = staging
service = checkout
version = 2026.11.29
```

Datadog Unified Service Tagging dùng ba reserved tags này để liên kết và so sánh telemetry giữa traces, logs và metrics. [Unified Service Tagging](https://docs.datadoghq.com/getting_started/tagging/unified_service_tagging/).

Trong Kubernetes, đặt labels tại pod template và truyền giá trị tương ứng vào SDK. Có thể dùng Downward API để lấy labels thay vì duy trì thêm chuỗi khác trong environment.

| Metadata | Mục đích |
|---|---|
| env | Tách môi trường |
| service | Nhóm dịch vụ logic |
| version | So sánh bản phát hành |
| namespace/pod/container | Xác định instance và vị trí |
| trace ID/span ID | Liên kết request cụ thể khi có context |

Cùng service không thay thế trace ID. Nó giúp tìm nhóm dữ liệu, nhưng không xác định chính xác log thuộc request nào.

Không đặt request ID, customer ID hoặc giá trị không giới hạn vào pod labels để làm bộ tag chung. Chọn metadata hữu hạn và đúng mục đích.

## 7. Deployment minh họa cho container app

Manifest sau mô tả các phần cần để thấy rõ logs, tags, Java startup và UDS:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: checkout
  namespace: payments
  labels:
    app: checkout
    tags.datadoghq.com/env: staging
    tags.datadoghq.com/service: checkout
    tags.datadoghq.com/version: "2026.11.29"
spec:
  replicas: 1
  selector:
    matchLabels:
      app: checkout
  template:
    metadata:
      labels:
        app: checkout
        tags.datadoghq.com/env: staging
        tags.datadoghq.com/service: checkout
        tags.datadoghq.com/version: "2026.11.29"
      annotations:
        ad.datadoghq.com/app.logs: >-
          [{"source":"java","service":"checkout"}]
    spec:
      containers:
        - name: app
          image: registry.example.com/apps/checkout:2026.11.29
          command: ["java"]
          args:
            - "-javaagent:/opt/datadog/dd-java-agent.jar"
            - "-jar"
            - "/app/checkout.jar"
          ports:
            - name: http
              containerPort: 8080
          env:
            - name: DD_ENV
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/env']
            - name: DD_SERVICE
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/service']
            - name: DD_VERSION
              valueFrom:
                fieldRef:
                  fieldPath: metadata.labels['tags.datadoghq.com/version']
            - name: DD_TRACE_AGENT_URL
              value: unix:///var/run/datadog/apm.socket
            - name: DD_LOGS_INJECTION
              value: "true"
          volumeMounts:
            - name: datadog-apm
              mountPath: /var/run/datadog
      volumes:
        - name: datadog-apm
          hostPath:
            path: /var/run/datadog
            type: Directory
```

Image registry trong ví dụ không phải một artifact công khai để chạy thử nguyên trạng. Bổ sung probes, tài nguyên và security settings theo ứng dụng thực tế; không sao chép mù các phần vận hành từ một ví dụ telemetry.

### Các điều kiện của mount

`type: Directory` yêu cầu thư mục có sẵn trên node. Agent phải được cấu hình trước và chạy trên node nơi ứng dụng được schedule.

Việc mount được directory chưa chứng minh socket tồn tại, đang được receiver lắng nghe hoặc có quyền kết nối đúng. Đối chiếu với cấu hình hiệu lực của Agent.

Không gắn API key Datadog vào Deployment này chỉ để gửi traces đến Agent. Credentials intake do Agent quản lý theo kiến trúc đang dùng.

### Annotation phải khớp container name

Key `ad.datadoghq.com/app.logs` tham chiếu container tên `app`, không phải image hoặc Deployment name. Với Deployment, annotations cần nằm trong `spec.template.metadata` để xuất hiện trên Pod. [Autodiscovery log annotations](https://docs.datadoghq.com/containers/kubernetes/log/#autodiscovery-annotations).

Nếu đổi container thành `checkout-api`, cần cập nhật annotation tương ứng. Đổi image tag không tự thay tên container.

## 8. Chuẩn hóa JSON logs ở ứng dụng

Một log event nên là một JSON record, có message, severity và ngữ cảnh cần thiết. Stack trace nên được biểu diễn trong cùng event thay vì tách thành nhiều bản ghi không liên quan.

Datadog mô tả cấu hình JSON cho các Java logging frameworks để giữ cấu trúc sự kiện và MDC. [Java log collection](https://docs.datadoghq.com/logs/log_collection/java/).

Ví dụ Logback dùng encoder đã được ứng dụng bổ sung dependency tương thích:

```xml
<configuration>
  <appender name="JSON_STDOUT"
            class="ch.qos.logback.core.ConsoleAppender">
    <encoder class="net.logstash.logback.encoder.LogstashEncoder"/>
  </appender>

  <root level="INFO">
    <appender-ref ref="JSON_STDOUT"/>
  </root>
</configuration>
```

Đây là ví dụ cấu hình logger, không cài thư viện encoder. Nếu image thiếu dependency, logger có thể khởi tạo lỗi và làm thay đổi hành vi ứng dụng.

Kiểm tra encoder thực tế có xuất MDC fields theo cấu trúc mong đợi. Không giả định mọi JSON layout đều tự xuất tất cả correlation identifiers.

### Một log event minh họa

```json
{
  "message": "Checkout validation failed",
  "level": "ERROR",
  "checkout.result": "rejected",
  "dependency": "inventory",
  "dd.trace_id": "<TRACE_ID_AS_STRING>",
  "dd.span_id": "<SPAN_ID_AS_STRING>"
}
```

IDs là placeholder mô tả hình dạng, không được ghi nguyên văn vào ứng dụng. Các giá trị thật phải đến từ active tracing context.

Không tự nối chuỗi JSON bằng cách ghép message hoặc exception chưa escape. Dùng logging framework/serializer phù hợp.

### stdout/stderr và file trong container

Nếu ứng dụng chỉ ghi file nội bộ, `kubectl logs` có thể không thấy file đó và pipeline stdout của ví dụ không thu được nó.

Có thể thiết kế thu file bằng mount/sidecar/collector phù hợp, nhưng phải coi đó là đường riêng. Không vừa tail file vừa thu stdout chứa cùng event nếu mục tiêu không cho phép bản ghi trùng.

## 9. Liên kết log với trace cần context và parsing đúng

Java tracer hỗ trợ chèn correlation identifiers cho các logging frameworks được hỗ trợ. Nếu không có active span, không nên mong mọi log có trace ID hợp lệ. [Correlating Java logs and traces](https://docs.datadoghq.com/tracing/other_telemetry/connect_logs_and_traces/java/).

Cần kiểm tra bốn chặng:

1. Có span active lúc log được tạo.
2. Logger/bridge nhận đúng correlation context.
3. JSON layout ghi identifiers thành fields.
4. Pipeline nhận diện đúng trace/span attributes.

Bật `DD_LOGS_INJECTION=true` không tự cấu hình toàn bộ logger hoặc log collection. Nó cũng không tự làm cho context đi qua mọi tác vụ bất đồng bộ.

### Giữ identifiers dạng chuỗi

Trace ID và span ID không phải số để tính toán. Giữ chúng theo định dạng SDK tạo và parser yêu cầu, tránh chuyển sang kiểu số gây mất độ chính xác hoặc đổi biểu diễn.

Nếu pipeline đổi tên/nesting field, reserved attribute mapping phải theo đúng đường dẫn thực tế. Không hard-code ID hoặc cắt ngắn chỉ để hai màn hình trông giống nhau.

### Tại sao có log nhưng không mở được trace?

Có thể do:

- Log phát ngoài một span.
- Context bị mất khi chuyển executor/thread.
- Field chưa được parse hoặc remap đúng.
- Trace không được export, giữ hoặc còn trong thời gian truy cập.
- Query đang lọc sai environment/service/version.
- Log và trace thuộc hai request khác nhau.

Không lấy việc correlation chưa xuất hiện làm bằng chứng logs hoặc APM đều hoàn toàn hỏng. Kiểm tra từng chiều: có dữ liệu không, rồi mới đến liên kết.

## 10. Admission Controller và injection là phương án thay bootstrap thủ công

Nếu nhóm chọn local SDK injection, workload cần labels/annotations đúng và Pod phải được tạo mới để mutation áp dụng.

Ví dụ phần pod template cho Java:

```yaml
metadata:
  labels:
    admission.datadoghq.com/enabled: "true"
    tags.datadoghq.com/env: staging
    tags.datadoghq.com/service: checkout
    tags.datadoghq.com/version: "2026.11.29"
  annotations:
    admission.datadoghq.com/java-lib.version: "<APPROVED_SDK_IMAGE_TAG>"
```

Đây là phương án khác với image tự nạp `-javaagent` ở ví dụ chính. Chọn phiên bản thật theo repository và compatibility của SDK. Không triển khai nguyên placeholder.

Local injection dùng Admission Controller để thêm SDK và cấu hình ở cấp pod; SSI là đường quản lý instrumentation rộng hơn bằng chính sách nền tảng. [Local SDK injection](https://docs.datadoghq.com/tracing/guide/local_sdk_injection/).

### Kiểm tra Pod sau mutation

Xem init containers, volume mounts, environment và command/args hiệu lực. Manifest nguồn chưa chứa hết những gì admission webhook có thể đưa vào Pod.

Có biến `DD_TRACE_AGENT_URL` được inject chưa chứng minh SDK được nạp. Ngược lại, SDK hiện diện nhưng URL/mount sai vẫn không gửi được traces.

Nếu platform đã bật SSI hoặc có OpenTelemetry Operator injection, xác định chủ sở hữu instrumentation trước khi thêm bootstrap thủ công. Mục tiêu là một đường instrumentation được chọn và kiểm chứng cho process.

## 11. Phạm vi logs trong pod nhiều container

Một pod có thể có app, proxy và helper. Với collect-all tắt và annotation `app.logs`, ví dụ chỉ chủ đích cấu hình logs của container app.

| Container | Nguồn/source nên xác định | Câu hỏi |
|---|---|---|
| app | Theo runtime/app | Lỗi nghiệp vụ và request |
| proxy | Theo loại proxy | Upstream/downstream và network |
| helper | Theo chức năng | Có dữ liệu cần vận hành không |
| log forwarder | Theo pipeline | Có đang thu trùng nguồn khác không |

Không đặt mọi container cùng source `java` chỉ vì chúng nằm trong pod ứng dụng Java. Source giúp parsing/pipeline hiểu dữ liệu; service giúp nhận diện logic dịch vụ.

Nếu cần thêm logs proxy, khai báo nguồn riêng cho đúng container. Nếu dùng exclusion, kiểm tra nó không loại app cùng pod ngoài ý muốn.

Các filter logs có thể ưu tiên hơn cấu hình thu tường minh. Một annotation logs mới không tự mở lại workload đã bị exclusion phù hợp. [Log discovery filtering](https://docs.datadoghq.com/containers/kubernetes/log/#filtering).

## 12. Kiểm chứng logs từ nguồn đến Datadog

Bắt đầu bằng một log mới có nội dung nhận diện an toàn, phát trong request thử.

### Trên Kubernetes

```bash
kubectl get pods -n payments -l app=checkout -o wide
kubectl logs -n payments <APPLICATION_POD> -c app --since=10m
```

Chọn Pod đã xử lý request thử. Nếu có nhiều replicas, chỉ xem một Pod ngẫu nhiên có thể bỏ qua log cần tìm.

Kiểm tra:

- Có event mới không?
- Có phải JSON hợp lệ, mỗi event theo cấu trúc đã chọn không?
- Severity, message và correlation fields đã xuất hiện chưa?
- Có log lặp do nhiều appenders không?

### Trên Agent

Tìm Agent chạy cùng node với application Pod, xem status và log collection sources theo cách bản cài hỗ trợ.

```bash
kubectl get pods -n observability -o wide
kubectl exec -n observability <AGENT_POD> -c agent -- agent status
kubectl exec -n observability <AGENT_POD> -c agent -- agent configcheck
```

Tên container/binary cần khớp deployment thực tế. Không mặc định mọi Agent có cùng cấu trúc container.

### Trong Datadog

Dùng thời gian sau test và filter như:

```text
env:staging service:checkout
```

Đối chiếu message marker, namespace, pod/container, version, timestamp và severity. Tìm được log cũ không chứng minh đường mới đang cập nhật.

Nếu `kubectl logs` không có event, xử lý logging ứng dụng trước. Nếu nguồn có nhưng Datadog không có, đi tiếp qua discovery, filter, file permissions và export.

## 13. Kiểm chứng APM theo từng chặng

| Chặng | Bằng chứng |
|---|---|
| SDK được nạp | Startup/configuration chẩn đoán của SDK |
| Instrumentation tạo spans | Request thử đi qua framework/thao tác được hỗ trợ |
| SDK đến Agent | Không lỗi kết nối, receiver nhận dữ liệu |
| Agent đến backend | Không lỗi xác thực/egress, dữ liệu mới |
| UI/truy vấn | Service/environment/version đúng |

### Thử bằng request có ý nghĩa

Chọn endpoint nghiệp vụ hoặc endpoint thử được ứng dụng cung cấp. Một health endpoint có thể không được instrument hoặc bị filtering, nên không mặc định dùng nó để chứng minh toàn bộ APM.

Có thể port-forward để gửi request thử khi môi trường cho phép:

```bash
kubectl port-forward -n payments deployment/checkout 8080:8080
```

Sau đó gọi endpoint thật của ứng dụng từ máy thử. Không giả định một đường dẫn minh họa luôn tồn tại.

Một tập thử nhỏ:

1. Request thành công.
2. Request gọi dependency chậm có kiểm soát.
3. Request lỗi chủ động trong môi trường học/staging.
4. Log được tạo trong context của request lỗi.
5. Nếu ứng dụng dùng async, một tác vụ chuyển luồng cần được quan sát.

Không cần gây lỗi production để nghiệm thu pipeline.

### Trong APM

Tìm service checkout ở staging và đúng version. Chọn request thử, kiểm tra server span, lời gọi dependency, timing và error information mong đợi.

Số spans không bằng số request. Một request có nhiều spans; sampling và các tầng giữ dữ liệu cũng ảnh hưởng số trace có thể tìm.

Không dùng một trace thành công để kết luận coverage của mọi HTTP client, database driver và background worker đã đầy đủ.

## 14. Điều tra một lỗi bằng logs và traces

Một luồng điều tra minh họa:

```mermaid
flowchart TD
    E[Checkout báo lỗi] --> L[Tìm log lỗi theo service và thời gian]
    L --> C[Kiểm tra trace context]
    C --> T[Mở trace liên quan]
    T --> D[Xem span dependency chậm hoặc lỗi]
    D --> H[Đối chiếu pod, container và node]
    H --> R[Hình thành và kiểm chứng giả thuyết]
```

Ví dụ log ghi `inventory validation failed`. Trace cho biết checkout đang chờ inventory 1,8 giây trong tổng 2 giây. Container CPU checkout không cao.

Giả thuyết hợp lý có thể là chờ dependency, pool hoặc network, thay vì kết luận thiếu CPU chỉ từ request chậm.

Cần phân biệt:

- Message ứng dụng nói điều gì.
- Span timing đo phạm vi nào.
- Error status có được ghi nhận theo kỳ vọng không.
- Process/container có áp lực gì cùng thời gian.
- Traces/logs có đủ context để nối đúng request không.

Giữ liên kết query với thời gian cố định khi ghi biên bản. Một ảnh chụp không có phạm vi thường không đủ để người khác tái kiểm tra.

## 15. Chẩn đoán theo triệu chứng

| Triệu chứng | Kiểm tra đầu tiên | Hướng tiếp |
|---|---|---|
| Không có logs ở stdout | Logger config, đường file/console | Sửa nguồn trước collector |
| Stdout có, Datadog không có | Logs enabled, annotation, filters | File access, Agent source và export |
| Không có trace | SDK được nạp chưa, có traffic không | Coverage và receiver |
| Tracer báo socket not found | Node, directory và socket path | Agent receiver, mount thực tế |
| Permission denied qua UDS | UID/GID, quyền socket, policy | Điều chỉnh theo mô hình bảo mật |
| Tracer dùng localhost | Endpoint thực tế | Chọn UDS/hostIP/service đúng |
| Có log và trace nhưng không nối | Active context, JSON fields | Parsing, reserved attributes, sampling |
| Traces xuất hai lần | SDK/injection/exporter chồng | Chọn owner instrumentation |
| Logs xuất hai lần | Appenders, stdout/file, router | Giữ một đường nguồn theo thiết kế |
| Chỉ một số replicas có dữ liệu | Pod/node cụ thể, rollout | Config/mutation và Agent từng node |
| Dữ liệu sang sai service | Tags/log config/SDK env | Chuẩn hóa metadata |
| Sau restart mất vài event cuối | Buffer và shutdown | Lifecycle và flush phù hợp |

Datadog troubleshooting nhấn mạnh việc kiểm tra Agent, logs settings và môi trường triển khai khi dữ liệu thiếu. [Container troubleshooting](https://docs.datadoghq.com/containers/troubleshooting/).

Không tắt TLS verification hoặc mở toàn bộ network chỉ để thử một lỗi chưa được phân loại. Với UDS, DNS/TCP không phải chặng đầu của lỗi local socket; với TCP/service, cần xem thêm route và network policy.

## 16. Quản lý dữ liệu nhạy cảm và chi phí thu thập

Logs và traces có thể mang request attributes, URL, exception hoặc dữ liệu nghiệp vụ. Đặt chính sách tại nguồn trước khi thu.

| Dữ liệu | Lựa chọn phù hợp cho bài thử |
|---|---|
| Kết quả xử lý | Tập hữu hạn success/failure/rejected |
| Dependency | Tên dịch vụ hoặc vai trò đã biết |
| Token/password | Không ghi |
| Toàn body thanh toán | Không dùng làm log mặc định |
| URL có mã khách hàng | Chuẩn hóa route và dữ liệu nhạy cảm |
| Message marker | Giá trị giả, có giới hạn |

Không thêm Datadog API key vào logs để chứng minh cấu hình có hiệu lực. Không in toàn bộ environment hoặc Agent configuration chứa credentials trong CI.

### Đo lượng thu thập

Theo dõi volume logs theo container/source, số spans theo workload và mức tài nguyên Agent/SDK. So với throughput để phân biệt do tải tăng hay do thu trùng.

Nếu health logs tạo nhiều dòng ít giá trị, xem cấu hình nguồn hoặc filter phù hợp. Nếu trace volume tăng gấp đôi sau rollout, kiểm tra instrumentation chồng trước khi giảm sampling để che biểu hiện.

Tối ưu thu thập cần giữ lại dữ liệu phục vụ lỗi, độ trễ và vận hành. Việc giảm dữ liệu chưa đủ chứng minh pipeline tốt hơn.

## 17. Rollout và vòng đời pod

Thay pod template sẽ đi qua cơ chế rollout của workload. Mutation/injection áp dụng cho Pod mới; Pod cũ không tự có init container hoặc mount vừa được thêm.

Một kế hoạch thực tế:

1. Ghi mốc cấu hình và SDK/image versions hiện tại.
2. Thử một replica canary với cùng đường dữ liệu mong muốn.
3. Xác nhận logs, traces, tags và correlation.
4. Đo ảnh hưởng startup, CPU, memory và latency.
5. Mở rộng theo bằng chứng.
6. Cập nhật tài liệu owner và rollback.

Không thay chart Agent, SDK major version, log format và network mode cùng lúc nếu không có cách cô lập từng thay đổi.

### Dữ liệu cuối vòng đời

Tracing SDK và logging framework có thể dùng buffer. Ứng dụng cần graceful shutdown và thời gian phù hợp để xử lý phần đang chờ.

Không mặc định mọi log đã phát vào appender đều được lưu bền, hoặc mọi span đã kết thúc đều đã tới backend. Khi kiểm chứng, thử cả request ngắn, pod restart và shutdown theo cách môi trường cho phép.

Nếu chuyển từ collect-all sang chọn lọc, ghi thời điểm thay đổi. Dữ liệu lịch sử vẫn có thể tồn tại; dữ liệu chưa từng thu trong khoảng bị loại không tự được tạo lại khi rollback.

## 18. Case study: có logs nhưng chưa có APM

Nhóm checkout bật Agent logs và annotation `app.logs`. Log Explorer có JSON logs của app. Họ thêm `DD_SERVICE`, `DD_ENV`, `DD_VERSION` nhưng không thấy service APM.

### Điều tra

Startup command của image chỉ có:

```text
java -jar /app/checkout.jar
```

Không có tracing SDK bootstrap và không có cơ chế injection nào được bật cho workload. Như vậy đường logs hoạt động, còn nguồn tạo spans chưa tồn tại.

### Phương án

Nhóm chọn một cách instrumentation được hỗ trợ, xác nhận receiver/endpoint, rồi tạo request thử. Sau khi traces xuất hiện, họ mới kiểm tra log correlation.

Nếu chỉ thêm biến endpoint mà chưa nạp SDK, kết quả vẫn thiếu traces. Nếu nạp SDK nhưng socket không mount, lỗi chuyển sang chặng kết nối ứng dụng–Agent.

### Bằng chứng hoàn thành

- SDK được nạp đúng một lần.
- Request thử có trace.
- Logs mới vẫn đến.
- Metadata nhất quán.
- Một log trong request liên kết với trace theo context thật.
- Workload và Agent không có lỗi export chưa xử lý.

## 19. Bài tập thực hành

Dùng một ứng dụng có endpoint thử và cơ chế logging/tracing đã biết.

Chuẩn bị:

| Đầu ra | Nội dung |
|---|---|
| Sơ đồ | Đường logs và traces riêng |
| Agent config | Logs enabled và receiver đúng mode |
| Pod config | Tags, annotation/nguồn logs, endpoint và mount |
| Instrumentation | SDK/injection owner và phiên bản |
| Log format | JSON cùng context fields |
| Tập thử | Thành công, lỗi, chậm và async nếu có |
| Bằng chứng | Log mới, trace mới và một cặp correlation |
| Giới hạn | Filtering, sampling, lifecycle và dữ liệu thiếu |
| Rollback | Cấu hình/image trước đổi và owner |

Hãy cố ý đưa vào một lỗi cấu hình ở môi trường học, chẳng hạn annotation sai tên container hoặc socket path không khớp. Dự đoán tín hiệu nào mất trước khi thử và chứng minh phần pipeline còn lại vẫn hoạt động.

Một pipeline được nghiệm thu tốt cần trả lời được: pod tạo dữ liệu bằng gì, Agent đọc/nhận ở đâu, metadata nào nối tín hiệu và bằng chứng nào cho thấy request thật có thể được điều tra từ log đến trace.