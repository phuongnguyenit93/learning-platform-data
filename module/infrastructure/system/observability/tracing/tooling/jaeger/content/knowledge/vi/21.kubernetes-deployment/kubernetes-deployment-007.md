# Startup probe, readiness probe và liveness probe

## Mục tiêu và bối cảnh

Khi chạy Jaeger v2 trên Kubernetes, một container có thể đã được tạo nhưng ứng dụng bên trong vẫn đang nạp cấu hình, khởi tạo receiver, mở storage hoặc khởi động Query API. Ở chiều ngược lại, process có thể vẫn tồn tại nhưng bị deadlock, không còn xử lý request hoặc tạm thời không đủ điều kiện nhận traffic. Kubernetes cần tín hiệu rõ ràng để quyết định khi nào chờ ứng dụng khởi động, khi nào đưa Pod vào Service và khi nào khởi động lại container.

Ba loại probe có mục đích khác nhau:

- **Startup probe:** xác nhận Jaeger đã hoàn tất giai đoạn khởi động. Trước khi probe này thành công, Kubernetes chưa chạy readiness và liveness probe.
- **Readiness probe:** xác nhận Pod có thể nhận traffic theo vai trò đang chạy. Nếu thất bại, Pod bị loại khỏi EndpointSlice của Service tương ứng nhưng container vẫn chạy.
- **Liveness probe:** xác nhận process còn sống và có khả năng tiến triển. Nếu thất bại liên tiếp vượt ngưỡng, kubelet khởi động lại container.

Jaeger v2 có extension `healthcheckv2`, mặc định cung cấp HTTP health endpoint trên port `13133` với path `/status`. Cần bật extension trong cấu hình Jaeger và bind endpoint vào địa chỉ mà kubelet có thể truy cập. Bài học này hướng dẫn cách cấu hình ba probe, chọn ngưỡng hợp lý và tránh biến sự cố storage tạm thời thành vòng lặp restart.

## Phân biệt ba loại probe

| Probe | Câu hỏi cần trả lời | Khi thất bại | Khi phù hợp với Jaeger |
|---|---|---|---|
| Startup | Jaeger đã khởi động xong chưa? | Container bị dừng và khởi động lại sau khi vượt ngưỡng thất bại. | Khởi tạo config, extensions, receiver, query và storage adapter cần thời gian. |
| Readiness | Pod có nên nhận traffic lúc này không? | Pod được đánh dấu NotReady và không nhận traffic qua Service. | Collector/query đã sẵn sàng phục vụ vai trò của nó; có thể dùng kiểm tra pipeline phù hợp. |
| Liveness | Process có còn hoạt động và tiến triển không? | Container bị restart sau số lần thất bại liên tiếp. | Phát hiện process bị treo hoặc health endpoint không còn phản hồi. |

Một lỗi phổ biến là dùng cùng một điều kiện phụ thuộc storage cho cả readiness và liveness. Khi Elasticsearch/OpenSearch tạm thời mất kết nối, liveness thất bại có thể làm Kubernetes restart mọi Jaeger Pod. Restart không sửa được backend đang lỗi và có thể làm mất queue trong bộ nhớ, khiến tình trạng ingest tệ hơn.

Hãy dùng liveness cho lỗi nội tại cần restart process. Dùng readiness để ngừng gửi traffic đến Pod chưa thể phục vụ. Startup probe bảo vệ giai đoạn khởi tạo lâu hơn bình thường.

## Health endpoint của Jaeger v2

Jaeger v2 dựa trên OpenTelemetry Collector và có extension `healthcheckv2`. Trong cấu hình Jaeger, khai báo extension và bật nó ở `service.extensions`:

```yaml
extensions:
  healthcheckv2:
    use_v2: true
    http:
      endpoint: "0.0.0.0:13133"
      status:
        enabled: true
        path: "/status"

service:
  extensions: [healthcheckv2, jaeger_storage, jaeger_query]
```

Đây là phần cấu hình health check để ghép vào file Jaeger v2 hiện có; danh sách `jaeger_storage`, `jaeger_query` và các pipeline phải khớp role thực tế của deployment. Nếu cấu hình chỉ có collector role hoặc query role, chỉ bật các extension tương ứng.

Các điểm cần chú ý:

- `healthcheckv2` phải có trong phần `extensions`.
- `healthcheckv2` phải có trong `service.extensions`; khai báo mà không bật thì endpoint không chạy.
- `use_v2: true` bật hành vi Health Check v2 của extension.
- `http.endpoint: "0.0.0.0:13133"` cho phép kubelet gọi endpoint qua Pod IP. Nếu chỉ bind `127.0.0.1`, probe HTTP từ kubelet thường không kết nối được.
- `status.enabled` bật status endpoint; `status.path` đặt path `/status`.

Trong Jaeger v2.23, port quản trị `13133` và path `/status` là health check endpoint qua `healthcheckv2`. Port này khác với OTLP/gRPC `4317`, OTLP/HTTP `4318`, Query/UI HTTP thường là `16686` và internal metrics thường là `8888`.

### Kiểm tra endpoint trước khi cấu hình probe

Sau khi triển khai cấu hình, có thể kiểm tra từ một máy có quyền truy cập Pod:

```bash
kubectl port-forward pod/jaeger-0 13133:13133
```

Ở terminal khác:

```bash
curl -i http://127.0.0.1:13133/status
```

Kết quả khỏe mạnh thường là HTTP `200` và body JSON có trạng thái healthy. Khi process đang khởi động hoặc health extension báo trạng thái lỗi theo cấu hình, endpoint có thể trả mã không thành công. Không chỉ kiểm tra rằng port mở; cần xác nhận đúng path, status code và trạng thái body.

Nếu Jaeger chạy trong Kubernetes và container image tối giản không có `curl`/`wget`, không nên giả định có thể `kubectl exec` để gọi HTTP từ bên trong. Dùng `kubectl port-forward`, ephemeral debug container hoặc một pod debug được phê duyệt để kiểm tra endpoint.

## Cấu hình startup probe

Startup probe dành cho giai đoạn khởi động. Khi probe này được khai báo, Kubernetes chưa chạy readiness và liveness probe cho đến khi startup probe thành công lần đầu.

Ví dụ:

```yaml
startupProbe:
  httpGet:
    path: /status
    port: health
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 36
  successThreshold: 1
```

Với `periodSeconds: 5` và `failureThreshold: 36`, startup probe cho Jaeger tối đa khoảng 180 giây để thành công (36 lần kiểm tra, mỗi lần cách nhau 5 giây, chưa tính thời gian timeout và lịch thực thi thực tế). Nếu Jaeger không khỏe sau khoảng thời gian này, kubelet dừng container và áp dụng restart policy của Pod.

Chọn ngưỡng dựa trên thời gian khởi động P95/P99 trong điều kiện thực tế:

- Storage backend từ xa có thể cần thời gian kết nối hoặc kiểm tra ban đầu.
- Query service có thể cần nạp UI configuration và khởi tạo storage reader.
- Collector cần khởi tạo receiver, processor, exporter và extension.
- All-in-one khởi tạo nhiều thành phần trong cùng process nên có thể lâu hơn role đơn.

Không đặt startup budget quá ngắn khiến Pod liên tục restart trong lúc storage hoặc cluster đang khởi động. Cũng không đặt quá dài mà không có cảnh báo, vì một cấu hình sai có thể khiến Pod ở trạng thái khởi động thất bại trong thời gian lâu.

Khi đã có startup probe, thường không cần dùng `initialDelaySeconds` lớn cho liveness/readiness. Các probe này bắt đầu sau khi startup probe thành công.

## Cấu hình readiness probe

Readiness probe quyết định Pod có được nhận traffic từ Kubernetes Service hay không. Nếu readiness thất bại, Pod chuyển sang NotReady và EndpointSlice loại địa chỉ Pod khỏi danh sách endpoint sẵn sàng. Container không bị restart chỉ vì readiness thất bại.

Ví dụ dùng cùng health endpoint:

```yaml
readinessProbe:
  httpGet:
    path: /status
    port: health
    scheme: HTTP
  periodSeconds: 5
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
```

Với cấu hình này, Pod thường bị đánh dấu NotReady sau ba lần kiểm tra liên tiếp thất bại. Khi endpoint trả success trở lại, readiness probe chạy tiếp và đưa Pod trở lại Service sau khi đạt success threshold.

### Readiness theo vai trò của Jaeger

Không phải deployment Jaeger nào cũng có cùng điều kiện sẵn sàng:

| Vai trò | Điều kiện readiness cần quan tâm |
|---|---|
| Collector | Receiver và traces pipeline có thể tiếp nhận/xử lý dữ liệu theo thiết kế. Nếu dùng direct-to-storage với synchronous write, cần quyết định rõ khi storage lỗi thì Pod có còn được coi là nhận traffic hay không. |
| Query | Query HTTP/gRPC listener và đường đọc trace storage có thể phục vụ truy vấn. |
| Ingester | Kafka receiver, pipeline và storage exporter có thể tiếp tục tiêu thụ dữ liệu theo chính sách offset/retry. |
| All-in-one | Cả luồng ingest và query phải đáp ứng yêu cầu phục vụ của Pod. |

Health endpoint mặc định chủ yếu phản ánh trạng thái của Jaeger/Collector và các component đã tham gia health reporting. Nó không mặc định chứng minh mọi thao tác đọc/ghi storage đều thành công. Nếu cần readiness phụ thuộc backend, hãy thiết kế một phép kiểm tra riêng, nhẹ và có timeout; không gửi truy vấn nặng đến storage theo mỗi lần probe.

Với `healthcheckv2`, có thể truy vấn trạng thái pipeline cụ thể bằng status endpoint với query parameter `pipeline`, ví dụ `/status?pipeline=traces`, nếu phiên bản extension đang dùng hỗ trợ. Kết quả cần được đối chiếu với cách cấu hình component health. Không giả định endpoint này luôn chuyển mọi exporter error thành HTTP 503 khi chưa bật chính sách component health tương ứng.

### Khi nào không nên để readiness phụ thuộc storage?

Nếu collector gửi dữ liệu vào Kafka trước khi ingester ghi storage, collector vẫn có thể nhận trace an toàn trong lúc storage tạm thời lỗi; Kafka đang đóng vai trò buffer bền vững. Đánh dấu collector NotReady chỉ vì storage của ingester lỗi có thể làm gián đoạn ingest không cần thiết.

Nếu collector ghi trực tiếp vào storage và không có buffer bền vững, readiness phụ thuộc khả năng ghi có thể phù hợp để ngừng nhận thêm traffic. Nhưng cần phối hợp với retry của SDK/agent và bảo đảm không làm toàn bộ receiver biến mất mà không có cảnh báo.

Readiness là quyết định định tuyến, không phải chỉ số tổng hợp sức khỏe toàn hệ thống. Hãy xác định rõ traffic nào cần ngừng gửi đến Pod khi một dependency gặp lỗi.

## Cấu hình liveness probe

Liveness probe quyết định khi nào kubelet cần restart container. Nó nên phát hiện process bị treo, deadlock hoặc health endpoint không còn phản hồi trong khi container vẫn tồn tại.

Ví dụ:

```yaml
livenessProbe:
  httpGet:
    path: /status
    port: health
    scheme: HTTP
  periodSeconds: 10
  timeoutSeconds: 2
  failureThreshold: 3
  successThreshold: 1
```

Với chu kỳ 10 giây và ngưỡng 3 lần thất bại, kubelet sẽ restart container sau khoảng ba lần kiểm tra liên tiếp không thành công. Khoảng thời gian thực tế còn phụ thuộc timeout và lịch probe.

### Không dùng liveness để kiểm tra mọi dependency

Không nên để liveness thất bại chỉ vì:

- Elasticsearch/OpenSearch đang restart hoặc mất kết nối tạm thời.
- Kafka broker đang rebalance hoặc unavailable trong thời gian ngắn.
- DNS hoặc network tới backend chập chờn.
- Một query storage chậm hơn timeout của probe.
- Backend trả 429 vì quá tải.

Những lỗi này thường không được khắc phục bằng restart Jaeger. Nếu tất cả Jaeger Pod cùng restart khi storage outage, hệ thống có thể rơi vào restart storm, mất queue trong bộ nhớ và làm tăng tải khi chúng khởi động lại đồng loạt.

Healthcheckv2 có tùy chọn component health để phản ánh recoverable/permanent component errors vào status code. Nếu bật các tùy chọn này, endpoint `/status` có thể trở nên nhạy với lỗi pipeline hoặc exporter. Không dùng endpoint đã cấu hình nhạy với dependency làm liveness nếu restart không phải hành động khôi phục đúng. Hãy tách điều kiện readiness và liveness bằng endpoint/checker có semantics riêng, hoặc giữ liveness ở mức process health.

Nếu Jaeger process tự thoát khi gặp lỗi không thể phục hồi, Kubernetes đã có thể restart container theo restart policy; khi đó liveness probe bổ sung có thể không cần thiết. Chỉ thêm probe khi nó phát hiện được một trạng thái mà process không tự xử lý.

## Cấu hình Kubernetes Deployment mẫu

Ví dụ sau minh họa một Jaeger v2 container có health endpoint trên port `13133`, OTLP/gRPC trên `4317` và OTLP/HTTP trên `4318`. Cấu hình storage, receiver và pipeline thực tế được nạp từ ConfigMap riêng.

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: jaeger
  namespace: observability
spec:
  replicas: 2
  selector:
    matchLabels:
      app: jaeger
  template:
    metadata:
      labels:
        app: jaeger
    spec:
      terminationGracePeriodSeconds: 30
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
              protocol: TCP
            - name: otlp-http
              containerPort: 4318
              protocol: TCP
            - name: health
              containerPort: 13133
              protocol: TCP
          startupProbe:
            httpGet:
              path: /status
              port: health
              scheme: HTTP
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 36
            successThreshold: 1
          readinessProbe:
            httpGet:
              path: /status
              port: health
              scheme: HTTP
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          livenessProbe:
            httpGet:
              path: /status
              port: health
              scheme: HTTP
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
            successThreshold: 1
          volumeMounts:
            - name: jaeger-config
              mountPath: /etc/jaeger
              readOnly: true
      volumes:
        - name: jaeger-config
          configMap:
            name: jaeger-config
```

Trong ví dụ này, ba probe dùng cùng endpoint `/status` để minh họa cách đơn giản nhất. Chúng vẫn có hành động và ngưỡng khác nhau: startup cho phép thời gian khởi động dài, readiness loại Pod khỏi Service, liveness restart container nếu endpoint liên tục thất bại. Vì cùng endpoint nên chúng cũng dùng chung ngữ nghĩa health; nếu readiness cần kiểm tra dependency chặt hơn liveness, cần thiết kế endpoint/checker riêng thay vì bật dependency failure cho cả ba.

Service cho ingest chỉ cần công bố OTLP ports:

```yaml
apiVersion: v1
kind: Service
metadata:
  name: jaeger-otlp
  namespace: observability
spec:
  selector:
    app: jaeger
  ports:
    - name: otlp-grpc
      port: 4317
      targetPort: otlp-grpc
    - name: otlp-http
      port: 4318
      targetPort: otlp-http
```

Port health `13133` không cần công bố qua Service hoặc Ingress cho ứng dụng. Kubelet probe trực tiếp Pod IP. Nếu cần hệ thống giám sát bên ngoài gọi health endpoint, chỉ mở trong mạng quản trị có kiểm soát và không expose công khai.

## Chọn HTTP, TCP, gRPC hay exec probe

Kubernetes hỗ trợ nhiều cách kiểm tra:

| Cơ chế | Cách hoạt động | Khi phù hợp |
|---|---|---|
| `httpGet` | Kubelet gửi HTTP GET đến Pod IP/port/path | Phù hợp với `healthcheckv2` `/status` của Jaeger. |
| `tcpSocket` | Kubelet kiểm tra kết nối TCP tới port | Chỉ xác nhận port mở; hữu ích khi không có HTTP health endpoint. |
| `grpc` | Kubelet gọi gRPC Health Checking Protocol | Chỉ dùng nếu Jaeger/extension triển khai đúng service health gRPC và cấu hình probe phù hợp. |
| `exec` | Kubelet chạy lệnh trong container | Chỉ dùng nếu image có lệnh cần thiết và phép kiểm tra không gây overhead đáng kể. |

Với Jaeger v2, HTTP GET tới healthcheckv2 thường là lựa chọn đơn giản. TCP probe trên `4317` chỉ chứng minh OTLP listener đang mở, không chứng minh pipeline hoạt động. Exec probe dùng `curl`/`wget` có thể thất bại vì image production tối giản không chứa shell hoặc HTTP client; cũng tạo process mới ở mỗi lần kiểm tra.

## Chọn ngưỡng và thời gian probe

Các trường quan trọng:

| Trường | Ý nghĩa | Gợi ý chọn |
|---|---|---|
| `periodSeconds` | Khoảng thời gian giữa các lần probe | Startup/readiness thường 5–10 giây; liveness thường 10–20 giây tùy yêu cầu phục hồi. |
| `timeoutSeconds` | Thời gian tối đa chờ một probe | Health endpoint nội bộ nên trả lời nhanh; chọn lớn hơn latency bình thường nhưng không quá dài. |
| `failureThreshold` | Số lần thất bại liên tiếp trước khi coi là lỗi | Startup có thể cao; readiness/liveness thường thấp hơn. |
| `successThreshold` | Số lần thành công liên tiếp để phục hồi | Startup/liveness phải là 1; readiness có thể lớn hơn 1 để tránh flapping. |
| `initialDelaySeconds` | Thời gian chờ trước lần probe đầu | Thường không cần đặt lớn nếu đã dùng startup probe. |
| `terminationGracePeriodSeconds` | Thời gian chờ container dừng sau liveness/startup failure | Phối hợp với thời gian shutdown của Jaeger và flush cần thiết. |

Ví dụ startup window:

\[
StartupBudget \approx periodSeconds \times failureThreshold
\]

Với `5s × 36`, budget danh nghĩa khoảng 180 giây. Với liveness `10s × 3`, kubelet thường cần khoảng 30 giây kiểm tra thất bại liên tiếp trước khi restart, cộng ảnh hưởng timeout/lịch thực thi.

Không giảm `timeoutSeconds` xuống thấp hơn độ trễ bình thường của node khi CPU bị throttling. Một health endpoint mất hơn 1 giây trong lúc node quá tải không nhất thiết là deadlock. Ngược lại, timeout quá dài làm phát hiện process bị treo chậm.

## Probe flapping và restart storm

Probe flapping xảy ra khi endpoint liên tục đổi giữa success và failure. Nguyên nhân thường gặp:

- `timeoutSeconds` quá thấp.
- Node CPU bị throttling hoặc memory pressure.
- Health handler thực hiện kiểm tra storage/network quá nặng.
- Backend chập chờn và health endpoint phản ánh mọi lỗi tạm thời.
- `failureThreshold` quá thấp so với biến động bình thường.
- Quá nhiều Pod khởi động cùng lúc và cạnh tranh tài nguyên.

Hệ quả có thể là:

- Pod liên tục bị đưa ra/vào EndpointSlice.
- Lưu lượng dồn sang số Pod còn lại, làm chúng quá tải theo.
- Liveness restart đồng loạt và làm mất buffer trong memory.
- Startup kéo dài do backend đang quá tải sau restart.
- Retry từ ứng dụng tăng, gây thêm tải lên Jaeger và storage.

Để giảm flapping:

1. Dùng startup probe với budget đủ lớn.
2. Giữ liveness đơn giản, kiểm tra process thay vì mọi dependency.
3. Chọn timeout dựa trên latency đo được.
4. Dùng readiness để điều khiển traffic, không restart container.
5. Điều chỉnh failure/success threshold theo mức ổn định mong muốn.
6. Đặt resource requests/limits đủ để health handler có CPU và memory.
7. Kiểm tra event và metrics trước khi tăng ngưỡng một cách mù quáng.

## Chẩn đoán probe thất bại

### Kiểm tra trạng thái Pod và event

```bash
kubectl get pods -n observability -o wide
kubectl describe pod jaeger-0 -n observability
kubectl get events -n observability --sort-by=.lastTimestamp
```

Trong `kubectl describe`, tìm các event như:

- `Startup probe failed`: Jaeger chưa trả success trong startup budget.
- `Readiness probe failed`: Pod bị đánh dấu NotReady.
- `Liveness probe failed`: container sắp bị restart.
- `connection refused`: endpoint không listen trên Pod IP/port đã cấu hình.
- `HTTP probe failed with statuscode: 404`: path không đúng hoặc status endpoint chưa bật.
- `HTTP probe failed with statuscode: 503`: health extension báo trạng thái chưa sẵn sàng/lỗi theo cấu hình.
- `context deadline exceeded` hoặc timeout: endpoint phản hồi chậm, process quá tải hoặc network path có vấn đề.

### Kiểm tra log container hiện tại và lần chạy trước

```bash
kubectl logs jaeger-0 -n observability
kubectl logs jaeger-0 -n observability --previous
```

`--previous` hữu ích khi container đã restart. Tìm lỗi parse config, extension không khởi động, port bind conflict, storage initialization error, panic hoặc out-of-memory.

### Kiểm tra EndpointSlice

```bash
kubectl get endpointslice -n observability \
  -l kubernetes.io/service-name=jaeger-otlp -o wide
```

Nếu Pod Ready=false, địa chỉ của nó không được dùng như endpoint sẵn sàng của Service. Kiểm tra selector, labels và readiness condition trước khi kết luận Service không định tuyến đúng.

### Kiểm tra health endpoint và bind address

Nếu `kubectl port-forward` gọi `/status` thành công nhưng probe từ kubelet thất bại, kiểm tra endpoint có bind `0.0.0.0:13133` hay chỉ `127.0.0.1:13133`. Kubelet gọi Pod IP, vì vậy listener chỉ nhận loopback không thể được probe qua Pod IP.

Nếu endpoint trả 200 nhưng ingest vẫn thất bại, health check có thể chỉ xác nhận process/pipeline health chứ không xác nhận backend ghi được. Kiểm tra thêm:

- `otelcol_receiver_accepted_spans` và `otelcol_receiver_refused_spans`.
- `otelcol_exporter_sent_spans` và `otelcol_exporter_send_failed_spans`.
- Jaeger storage exporter logs.
- Elasticsearch/OpenSearch cluster health, write rejection và disk watermark.
- Kafka consumer lag nếu dùng Kafka buffer/ingester.

Không sửa probe để che lỗi exporter/storage. Hãy điều tra đúng lớp gây lỗi và quyết định riêng readiness nên phản ánh lỗi đó hay không.

## Các lỗi cấu hình thường gặp

| Lỗi | Triệu chứng | Cách khắc phục |
|---|---|---|
| Quên bật `healthcheckv2` trong `service.extensions` | Connection refused trên 13133 | Thêm extension vào service list. |
| Chỉ bind `127.0.0.1` | Port-forward/localhost có thể hoạt động nhưng kubelet probe Pod IP thất bại | Bind `0.0.0.0:13133` hoặc Pod IP. |
| Dùng path `/` thay vì `/status` | HTTP 404 | Đặt `status.path: /status` và probe cùng path. |
| Dùng port `8888` làm health | Probe đọc metrics hoặc trả 404 | Dùng healthcheckv2 port `13133`; `8888` là metrics. |
| Liveness kiểm tra storage trực tiếp | Restart loop khi backend outage | Giữ liveness ở process health; xử lý dependency qua readiness/alert. |
| Startup threshold quá thấp | Pod restart trước khi Jaeger khởi tạo xong | Tăng startup budget theo thời gian khởi động thực tế. |
| Readiness không được cấu hình | Pod có thể nhận traffic ngay sau khi process start | Thêm readiness probe phù hợp với vai trò. |
| Probe dùng exec nhưng image không có curl/wget | `exec` trả lỗi command not found | Dùng HTTP probe đến healthcheckv2. |
| Probe timeout quá ngắn | Flapping khi node tải cao | Đo latency endpoint và tăng timeout có kiểm soát. |
| Mở health port qua Ingress công khai | Lộ trạng thái nội bộ của process/pipeline | Không publish health port công khai; giới hạn mạng quản trị. |

## Checklist triển khai

- [ ] Đã bật `healthcheckv2` trong cấu hình và `service.extensions`.
- [ ] HTTP health endpoint bind vào `0.0.0.0:13133` hoặc Pod IP phù hợp.
- [ ] Status endpoint bật và path là `/status`.
- [ ] Đã xác minh endpoint trả HTTP success trước khi thêm probe.
- [ ] Startup probe có budget bao phủ thời gian khởi động P95/P99.
- [ ] Readiness probe phản ánh khả năng nhận traffic của đúng Jaeger role.
- [ ] Liveness probe chỉ phát hiện lỗi process cần restart.
- [ ] Không dùng storage outage làm liveness failure mặc định.
- [ ] `periodSeconds`, `timeoutSeconds`, `failureThreshold` được chọn theo số liệu.
- [ ] Probe port không bị công bố công khai qua Service/Ingress nếu không cần.
- [ ] Có resource requests/limits phù hợp để health handler phản hồi ổn định.
- [ ] Đã kiểm tra Pod events, logs và EndpointSlice khi probe thất bại.
- [ ] Đã kiểm tra exporter/storage metrics riêng khi health endpoint vẫn trả success nhưng trace không được ghi.

## Ghi nhớ

Startup probe cho Jaeger thời gian hoàn tất khởi tạo; readiness probe quyết định Pod có nhận traffic qua Service hay không; liveness probe quyết định khi nào cần restart process. Jaeger v2 cung cấp `healthcheckv2` với HTTP endpoint thường dùng là `0.0.0.0:13133/status`. Hãy bật extension, bind đúng địa chỉ và cấu hình probe khớp port/path.

Ba probe có thể dùng cùng endpoint trong cấu hình đơn giản, nhưng hành động khác nhau. Nếu readiness cần kiểm tra dependency hoặc pipeline sâu hơn, hãy tách semantics khỏi liveness. Không để lỗi storage tạm thời làm liveness restart toàn bộ Jaeger Pod. Khi probe lỗi, kiểm tra Pod events, log, bind address, status code và EndpointSlice; khi endpoint khỏe nhưng trace vẫn mất, kiểm tra receiver, exporter, Kafka và storage riêng.

## Tài liệu tham khảo

- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): management ports và healthcheckv2 endpoint `13133/status`.
- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): các role collector, query, ingester và all-in-one.
- [Jaeger v2.23 – Monitoring](https://www.jaegertracing.io/docs/2.23/operations/monitoring/): kiểm tra pipeline, receiver/exporter metrics và storage health.
- [Jaeger v2.23 – Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/): các cách triển khai Jaeger v2 trên Kubernetes.
- [OpenTelemetry Collector – Health Check v2 Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/healthcheckv2extension): cấu hình HTTP status, pipeline health và component health.
- [Kubernetes – Liveness, Readiness, and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/): hành vi probe, failure threshold và tác động lên Pod/Service.
