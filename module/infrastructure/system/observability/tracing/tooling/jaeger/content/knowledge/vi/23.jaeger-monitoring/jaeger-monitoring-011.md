# Health check và khác biệt giữa tiến trình sống với khả năng phục vụ

## Mục tiêu

Một Pod Jaeger ở trạng thái `Running` chưa chắc đang nhận trace hoặc trả truy vấn thành công. Tiến trình có thể còn sống nhưng pipeline bị nghẽn, Kafka không kết nối được, storage từ chối ghi hoặc Query không đọc được dữ liệu. Ngược lại, storage tạm thời lỗi không nhất thiết có nghĩa process Jaeger bị treo và cần restart. Dùng một health check duy nhất cho mọi mục đích dễ tạo restart loop hoặc để traffic tiếp tục đi vào một instance không thể phục vụ.

Kubernetes có ba loại probe với mục đích riêng:

- **Startup probe:** xác định ứng dụng đã khởi động đủ để bắt đầu kiểm tra bình thường hay chưa.
- **Liveness probe:** xác định process còn hoạt động; thất bại liên tiếp khiến kubelet restart container.
- **Readiness probe:** xác định Pod có nên nhận traffic mới hay không; thất bại sẽ loại Pod khỏi các endpoint Service, nhưng không tự restart container.

Jaeger v2 được xây dựng trên OpenTelemetry Collector distribution. Có thể bật `health_check` extension để cung cấp HTTP health endpoint cho kubelet hoặc hệ thống monitoring. Endpoint này phản ánh trạng thái mà extension kiểm tra; không mặc định chứng minh toàn bộ đường ingest, storage và Query đang hoạt động end-to-end.

Sau bài học, bạn có thể:

- Phân biệt process liveness, startup readiness và khả năng phục vụ thực tế.
- Bật health check endpoint trong Jaeger v2.
- Cấu hình startup, liveness và readiness probes cho Collector, Ingester và Query.
- Chọn dependency check phù hợp mà không biến lỗi storage tạm thời thành restart loop.
- Dùng synthetic trace để kiểm tra đường ingest → storage → Query.
- Chẩn đoán probe failure, Pod restart và trạng thái `Running` nhưng không phục vụ.
- Thiết kế shutdown và rollout để tránh nhận traffic khi instance đang dừng.

## Ba khái niệm sức khỏe cần tách biệt

| Khái niệm | Câu hỏi | Hành động khi thất bại |
|---|---|---|
| Startup | Ứng dụng đã hoàn thành khởi động chưa? | Kubelet tiếp tục chờ; nếu vượt ngưỡng thì restart container |
| Liveness | Process còn sống và không bị kẹt không thể tự phục hồi? | Kubelet restart container sau số lần thất bại liên tiếp |
| Readiness | Pod có thể nhận và xử lý request mới theo vai trò của nó không? | Kubelet đánh dấu Pod không sẵn sàng và loại khỏi Service endpoints |

Liveness không nên phụ thuộc trực tiếp vào mọi dịch vụ bên ngoài. Nếu storage hoặc Kafka tạm thời mất kết nối, restart liên tục Collector/Ingester có thể làm tăng reconnect storm, mất cache và làm outage dài hơn. Liveness nên phát hiện process chết, event loop bị kẹt hoặc trạng thái nội bộ không thể tự phục hồi.

Readiness có thể xét khả năng xử lý công việc và dependency cần thiết cho vai trò đó. Tuy nhiên, phải xác định rõ “sẵn sàng” nghĩa là gì trong kiến trúc:

- Collector ghi thẳng storage: nếu không thể nhận và ghi trace, readiness có thể cần phản ánh khả năng của đường ghi.
- Collector ghi Kafka: Collector có thể vẫn phục vụ khi storage phía sau lỗi, miễn Kafka còn nhận record và còn dung lượng retention.
- Ingester: process còn sống nhưng không tiến offset hoặc storage liên tục từ chối write có thể không hoàn thành nhiệm vụ; cần theo dõi consumer lag và write health.
- Query: process có thể trả trang UI nhưng không truy vấn được storage; health endpoint đơn giản chưa chắc phát hiện điều đó.

Readiness phụ thuộc thiết kế và tín hiệu thực tế. Không nên gán một ý nghĩa end-to-end cho endpoint chỉ kiểm tra process.

## Health check extension trong Jaeger v2

Jaeger v2 dùng cấu hình component của OpenTelemetry Collector. `health_check` extension có thể mở HTTP endpoint để kiểm tra trạng thái service. Ví dụ cấu hình:

```yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
```

Đây là phần cấu hình tối thiểu. Khi ghép vào cấu hình Jaeger, giữ lại các extension và pipeline hiện có, đồng thời thêm `health_check` vào `service.extensions`. Nếu extension không được khai báo trong `service.extensions`, endpoint sẽ không được khởi chạy.

`0.0.0.0:13133` cho phép kubelet truy cập endpoint qua Pod IP. Chỉ mở cổng này trong phạm vi cần thiết; không expose health endpoint ra Internet. Có thể giới hạn bằng Kubernetes NetworkPolicy hoặc không tạo Service công khai cho cổng health. Nếu dùng TLS hoặc thay path, cấu hình probe phải khớp với endpoint thực tế.

### Health endpoint kiểm tra điều gì?

Health check extension báo trạng thái của Collector service theo các kiểm tra mà extension và phiên bản đang dùng hỗ trợ. Một endpoint HTTP trả `200` cho biết health check đang báo healthy; nó không tự động chứng minh:

- OTLP receiver đã nhận được một span thực tế.
- Kafka producer có thể publish vào topic.
- Kafka consumer group đang tiến offset.
- Storage đã commit span bền vững.
- Query có thể tìm lại span vừa ingest.
- Tenant authorization hoặc mọi route UI/API hoạt động đúng.

Hãy xem endpoint này là tín hiệu sức khỏe của process/component. Đối với các phụ thuộc bên ngoài, dùng metrics, dependency checks hoặc synthetic transaction riêng. Nếu phiên bản Collector có thêm tùy chọn kiểm tra pipeline, hãy đọc đúng schema của component đang được build; không giả định tùy chọn đó tồn tại trong mọi bản Jaeger.

## Cấu hình Kubernetes probes

Ví dụ sau dùng health endpoint trên cổng `13133`. Nó minh họa cách kubelet áp dụng ba probe; các giá trị thời gian cần được điều chỉnh theo startup latency và tải thực tế.

```yaml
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
      terminationGracePeriodSeconds: 30
      containers:
        - name: jaeger
          image: cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
          args: ["--config", "/etc/jaeger/config.yaml"]
          ports:
            - name: otlp-grpc
              containerPort: 4317
            - name: health
              containerPort: 13133
          startupProbe:
            httpGet:
              path: /
              port: health
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 24
          livenessProbe:
            httpGet:
              path: /
              port: health
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
          readinessProbe:
            httpGet:
              path: /
              port: health
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 2
          resources:
            requests:
              cpu: 500m
              memory: 768Mi
            limits:
              cpu: "2"
              memory: 1536Mi
```

Trong ví dụ, cả ba probe dùng cùng endpoint nên đều nhận cùng tín hiệu health từ extension. Kubernetes vẫn xử lý hành động khác nhau: startup bảo vệ giai đoạn khởi động, liveness quyết định restart, readiness quyết định nhận traffic. Cấu hình này chưa phải dependency-aware readiness. Nếu cần readiness phản ánh storage hoặc Kafka, phải có một endpoint/kiểm tra riêng có khả năng đánh giá đúng đường phục vụ; không đổi liveness thành dependency check.

### Startup probe

Startup probe hữu ích khi Jaeger cần thời gian đọc config, khởi tạo extension, tạo kết nối hoặc warm up. Trong thời gian startup probe chưa thành công, kubelet chưa chạy liveness/readiness theo cách thông thường. Điều này ngăn liveness probe giết một process chỉ vì nó khởi động lâu hơn ngưỡng liveness.

Trong ví dụ, `periodSeconds: 5` và `failureThreshold: 24` cho khoảng chờ tối đa xấp xỉ 120 giây, chưa tính thời gian xử lý từng probe. Chọn ngưỡng theo thời gian startup p95/p99 khi node bận và storage chậm.

### Liveness probe

Liveness nên thất bại khi process không còn khả năng tự phục hồi, chẳng hạn HTTP health endpoint không phản hồi vì process bị deadlock hoặc không còn phục vụ internal health handler. Đặt timeout và failure threshold đủ dung sai cho CPU throttling hoặc GC pause ngắn.

Không cấu hình liveness để fail ngay khi Elasticsearch, Kafka hoặc Cassandra tạm thời không truy cập được. Nếu liveness phụ thuộc vào backend, một backend outage có thể khiến tất cả Pod Jaeger restart liên tục cùng lúc.

### Readiness probe

Readiness quyết định Pod có được nhận traffic từ Service hay không. Nếu probe thất bại, Pod vẫn có thể tiếp tục chạy và retry dependency, nhưng bị loại khỏi endpoint list của Service. Khi probe thành công trở lại, Pod được đưa vào Service endpoints.

Nếu dùng cùng health endpoint process-level, readiness chỉ thể hiện process/component đã khởi tạo. Để đánh giá khả năng phục vụ thực tế, bổ sung kiểm tra phù hợp với role hoặc dùng synthetic monitoring bên ngoài. Đừng để readiness phụ thuộc vào một dependency không bắt buộc cho đường xử lý hiện tại: ví dụ Collector đang ghi Kafka có thể vẫn sẵn sàng nhận OTLP dù storage phía sau tạm thời lỗi.

## Readiness theo từng vai trò Jaeger

### Collector ghi thẳng storage

Collector nhận OTLP rồi ghi storage. Nếu storage không sẵn sàng và không có durable buffer, request ingest có thể bị trả lỗi. Một readiness check sâu có thể đánh giá storage write path, nhưng phải tránh query/write test quá thường xuyên hoặc tạo dữ liệu thật không kiểm soát.

Có thể chọn một trong hai chính sách:

- **Readiness chỉ kiểm tra process:** giữ Pod trong Service, để Collector trả lỗi retryable về client khi storage lỗi. Phù hợp khi client có retry và cần tránh loại toàn bộ Collector chỉ vì backend outage.
- **Readiness có kiểm tra đường ghi:** loại Pod khỏi Service khi storage không thể ghi và gateway/load balancer có thể định tuyến sang backend khác. Chỉ dùng nếu probe kiểm tra đúng khả năng ghi và có timeout/threshold chống flapping.

Liveness vẫn nên chỉ kiểm tra process. Storage outage không tự động là lý do restart Collector.

### Collector ghi Kafka

Nếu Kafka là buffer bền vững, Collector có thể tiếp tục nhận và publish trace khi storage đang lỗi, miễn broker còn hoạt động và topic còn đủ retention/capacity. Vì vậy, readiness của Collector nên quan tâm khả năng publish tới Kafka, không phụ thuộc trực tiếp vào storage phía Ingester.

Nếu Kafka không nhận record, Collector không thể tiếp tục cung cấp đường ingest bền vững. Khi đó cần quan sát producer errors, queue occupancy và khả năng retry; readiness có thể chuyển false theo policy. Health check extension mặc định không tự chứng minh Kafka publish thành công.

### Ingester

Ingester đọc Kafka và ghi storage. Một process-level health endpoint có thể trả healthy trong khi consumer lag tăng hoặc offset đứng yên. Vì vậy, theo dõi thêm:

- Consumer-group lag theo topic/partition.
- Tốc độ consume và tốc độ storage write.
- Exporter queue occupancy và retry errors.
- Partition bị pause hoặc không tiến offset.
- Storage backend health, bulk rejection và latency.

Readiness cho Ingester cần được thiết kế cẩn thận. Nếu Service không nhận traffic trực tiếp vào Ingester, readiness có thể chủ yếu phục vụ rollout/orchestrator và health dashboards. Không đánh dấu Pod unready chỉ vì lag đang tăng nếu Pod vẫn đang xử lý backlog; lag là tín hiệu capacity, không phải lúc nào cũng là lỗi không phục vụ.

### Query

Query process có thể sống nhưng storage backend không thể trả trace. Health endpoint process-level không thay thế kiểm tra Search/Trace ID lookup. Một synthetic query có thể kiểm tra khả năng đọc, nhưng cần:

- Dùng trace canary đã biết và được quản lý riêng.
- Giới hạn tần suất và thời gian timeout.
- Tránh tạo tải lớn hoặc phụ thuộc vào dữ liệu có thể bị retention xóa.
- Phân biệt lỗi xác thực, lỗi query và backend outage.
- Không làm lộ trace data trong health response.

Nếu Query Service không có readiness endpoint kiểm tra storage, giữ probe ở mức process và dùng blackbox monitoring cho truy vấn thực tế. Không tự giả định `/` hoặc `13133` thực hiện Search.

## Health check, dependency check và synthetic monitoring

Ba lớp kiểm tra bổ sung cho nhau:

| Lớp | Ví dụ | Phát hiện | Không bảo đảm |
|---|---|---|---|
| Process health | `health_check` extension | Process/component endpoint còn phản hồi | Storage hoặc ingest/query end-to-end hoạt động |
| Dependency health | Kafka broker, storage cluster, DNS/TLS | Thành phần phụ thuộc có thể truy cập và đang khỏe | Jaeger pipeline thật đã xử lý được span |
| Synthetic transaction | Gửi trace canary rồi tìm lại bằng Trace ID | Đường ingest → processing → storage → Query hoạt động | Mọi tenant/service/partition đều khỏe |

Synthetic test có thể chạy từ hệ thống monitoring bên ngoài cluster hoặc một job riêng. Dùng service/attribute canary rõ ràng để dễ lọc và tránh nhầm với traffic thật. Nếu sampling hoặc retention áp dụng cho canary, bảo đảm test có thể dự đoán trace sẽ được lưu và tìm thấy.

Không nên đặt synthetic transaction nặng làm liveness probe. Probe chạy thường xuyên, có thể tăng tải hoặc tạo restart cascade khi storage chậm. Liveness phải nhanh, rẻ và chỉ kiểm tra process; synthetic monitoring có thể chạy theo lịch với timeout và retry riêng.

## Các tham số probe cần hiểu

| Tham số | Ý nghĩa |
|---|---|
| `initialDelaySeconds` | Thời gian chờ trước lần probe đầu; thường không cần nếu đã dùng startup probe |
| `periodSeconds` | Khoảng thời gian giữa các lần probe |
| `timeoutSeconds` | Thời gian tối đa cho một lần probe |
| `successThreshold` | Số lần thành công liên tiếp để chuyển sang success; readiness có thể dùng giá trị lớn hơn 1 |
| `failureThreshold` | Số lần thất bại liên tiếp trước khi hành động |
| `terminationGracePeriodSeconds` | Thời gian container được phép shutdown sau khi bị terminate |

Kubelet đánh giá kết quả theo chu kỳ, vì vậy thời điểm restart/ready không phải một deadline chính xác bằng phép nhân đơn giản. Tính thêm thời gian chạy probe, scheduling delay và node pressure.

Không đặt `timeoutSeconds: 1` một cách máy móc cho process chịu CPU throttling hoặc GC. Timeout quá ngắn gây false negative. Ngược lại, timeout quá dài làm phát hiện deadlock chậm và giữ Pod unready lâu hơn.

## Shutdown và rollout an toàn

Khi Pod bị xóa hoặc rollout, Kubernetes đánh dấu endpoint không còn sẵn sàng và gửi tín hiệu terminate theo lifecycle. Ứng dụng cần có đủ thời gian dừng nhận công việc mới và hoàn tất công việc đang xử lý theo khả năng của component.

Với Jaeger:

- Collector cần có thời gian xử lý request đang chạy và flush/export dữ liệu theo semantics của exporter.
- Ingester cần dừng consumer có trật tự để không commit offset cho record chưa được ghi bền vững.
- Query cần kết thúc request đang chạy hoặc trả lỗi rõ khi shutdown.
- Gateway/Service cần ngừng định tuyến request mới tới Pod đang terminate.

Đặt `terminationGracePeriodSeconds` phù hợp với p99 request/export latency và hành vi shutdown của phiên bản Jaeger đang dùng. Không giả định mọi queue trong memory được flush an toàn khi SIGTERM; durable Kafka hoặc persistent queue mới cung cấp khả năng phục hồi độc lập với vòng đời Pod.

Khi rollout, dùng `maxUnavailable`/`maxSurge` phù hợp, PodDisruptionBudget cho thành phần cần availability và readiness gate để chỉ nhận traffic khi đã sẵn sàng. Với Ingester dùng Kafka, tính số partition còn lại được consume trong lúc rolling update và capacity drain sau khi Pod mới tham gia.

## Ví dụ tách process health và synthetic check

Một thiết kế vận hành có thể dùng health endpoint nội bộ cho kubelet và synthetic job riêng để kiểm tra end-to-end:

```mermaid
flowchart TB
    K[Kubelet] -->|GET / trên 13133| H[Jaeger health_check]
    H -->|process/component health| K
    M[Monitoring Job] -->|OTLP canary| C[Jaeger Collector]
    C --> S[(Storage)]
    M -->|Search theo Trace ID| Q[Jaeger Query]
    Q --> S
    M --> R[Canary result + latency]
```

Health endpoint cần phản hồi nhanh, không phụ thuộc vào truy vấn storage. Synthetic job kiểm tra luồng ingest/query có thể chạy chậm hơn và báo cảnh báo theo SLO. Hai kết quả được dashboard hóa riêng để người vận hành biết process có sống hay hệ thống có thực sự phục vụ.

## Chẩn đoán sự cố

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Pod `Running` nhưng không nhận OTLP | Receiver chưa bind, Service selector/port sai hoặc gateway route lỗi | Kiểm tra receiver logs, endpoints và gửi OTLP test |
| Health endpoint trả 200 nhưng trace không xuất hiện | Endpoint chỉ kiểm tra process; pipeline/Kafka/storage lỗi | Kiểm tra exporter errors, Kafka lag và storage write |
| Liveness liên tục restart khi storage outage | Liveness phụ thuộc backend hoặc timeout quá thấp | Tách liveness process-level khỏi dependency health |
| Readiness false nhưng process vẫn chạy | Readiness check dependency thất bại hoặc probe path sai | Xem Pod conditions, probe events và endpoint response |
| Query UI mở được nhưng Search lỗi | Query process sống nhưng storage/index lỗi | Thử Trace ID canary, kiểm tra storage và Query logs |
| Ingester health 200 nhưng lag tăng | Health endpoint không theo dõi consumer progress | Kiểm tra consumer-group lag, partition assignment và write latency |
| Pod chưa bao giờ Ready | Startup probe chưa thành công hoặc readiness path/port sai | `kubectl describe pod`, kiểm tra extension và config |
| Container restart với `OOMKilled` | Memory limit thấp hoặc queue/batch tăng quá lớn | Kiểm tra lastState, memory working set và queue occupancy |
| Probe timeout khi tải cao | CPU throttling, GC pause hoặc timeout quá ngắn | Đối chiếu CPU throttled time, latency và probe threshold |
| Restart loop sau deploy | Config health extension sai hoặc component không bind port | Kiểm tra startup logs và config đã mount |
| Service vẫn gửi traffic tới Pod đang lỗi | Readiness chưa phản ánh khả năng phục vụ hoặc Service path bypass | Kiểm tra EndpointSlices và mọi ingress route |
| Canary trace không tìm thấy | Sampling, sai tenant/service, retention hoặc indexing delay | Kiểm tra canary config, Trace ID, storage và sampling |

### Các lệnh kiểm tra nhanh

```bash
kubectl get pods -n observability
kubectl describe pod jaeger-collector-xxxxx -n observability
kubectl get endpointslices -n observability
kubectl logs jaeger-collector-xxxxx -n observability --previous
kubectl port-forward pod/jaeger-collector-xxxxx 13133:13133 -n observability
curl -i http://localhost:13133/
```

`--previous` đọc log của container instance trước nếu container đã restart. EndpointSlice cho biết Pod nào đang được Service coi là endpoint sẵn sàng. Port-forward chỉ dùng để chẩn đoán nội bộ; không expose health endpoint ra Internet.

Quy trình khoanh vùng:

1. Kiểm tra Pod phase, container restart count và last termination reason.
2. Xem events để phân biệt probe failure, OOMKilled và node eviction.
3. Gọi health endpoint trực tiếp qua port-forward để kiểm tra process signal.
4. Kiểm tra Service/EndpointSlice và probe path/port.
5. Kiểm tra receiver/exporter errors, Kafka lag và storage health theo role.
6. Gửi một canary trace rồi tìm lại theo Trace ID nếu cần kiểm tra end-to-end.
7. Xem CPU throttling, memory usage, queue và request latency trước khi thay probe thresholds.

## Thực hành có hướng dẫn

### Bài 1: bật health_check extension

1. Thêm `health_check` extension với endpoint `0.0.0.0:13133`.
2. Thêm extension vào `service.extensions` cùng các extension hiện có.
3. Mount cấu hình vào Jaeger v2 trong namespace test.
4. Port-forward cổng 13133 và gọi endpoint `/`.
5. Xác nhận endpoint trả trạng thái healthy khi process hoạt động.

### Bài 2: phân biệt liveness và readiness

1. Cấu hình startup/liveness/readiness probes như ví dụ.
2. Dừng nhận traffic vào Pod bằng cách làm readiness thất bại trong lab.
3. Quan sát Pod vẫn chạy nhưng bị loại khỏi Service endpoints.
4. Làm liveness thất bại có kiểm soát và quan sát container restart.
5. Khôi phục probe và xác nhận Pod trở lại Ready.

### Bài 3: mô phỏng dependency outage

1. Dùng môi trường test, tạm dừng storage hoặc Kafka theo role.
2. Quan sát health endpoint process-level.
3. Kiểm tra Collector/Ingester/Query metrics và logs.
4. Gửi canary trace hoặc thực hiện Search để xác định đường phục vụ có lỗi.
5. Xác nhận liveness không tạo restart loop chỉ vì dependency tạm thời lỗi.

### Bài 4: rollout và shutdown

1. Cấu hình `terminationGracePeriodSeconds` theo thời gian xử lý thực tế.
2. Thực hiện rolling update trong namespace test.
3. Theo dõi readiness, EndpointSlices và request failures.
4. Với Kafka mode, theo dõi consumer lag và offset trong lúc Ingester restart.
5. Xác nhận dữ liệu canary vẫn được ghi và truy vấn sau rollout.

**Kết quả mong đợi:** phân biệt được process health với service availability, probe có hành vi đúng và dependency outage không gây restart cascade.

## Checklist triển khai production

- [ ] `health_check` extension được khai báo và bật trong `service.extensions`.
- [ ] Health endpoint chỉ mở trên network nội bộ cần thiết.
- [ ] Startup probe đủ thời gian cho khởi tạo và warm-up.
- [ ] Liveness chỉ kiểm tra trạng thái process có thể tự phục hồi.
- [ ] Readiness phản ánh đúng khả năng nhận traffic theo vai trò.
- [ ] Không dùng liveness phụ thuộc trực tiếp vào Kafka/storage.
- [ ] Không coi HTTP 200 của health endpoint là bằng chứng ingest/query end-to-end.
- [ ] Collector readiness phù hợp với direct storage hoặc Kafka buffering mode.
- [ ] Ingester được giám sát bằng consumer lag, offset progress và storage write health.
- [ ] Query có synthetic read check nếu cần xác minh khả năng truy vấn storage.
- [ ] Synthetic test có timeout, tần suất và canary trace được quản lý.
- [ ] Probe timeout/period/failure threshold chịu được CPU throttling và GC pause hợp lý.
- [ ] Shutdown grace period đủ cho request và export đang chạy.
- [ ] Rolling update không làm mất toàn bộ Collector/Query capacity.
- [ ] Đã kiểm thử dependency outage và restart behavior trong staging.
- [ ] Dashboard phân biệt Pod health, dependency health và synthetic availability.

## Nguyên tắc ghi nhớ

Startup probe bảo vệ giai đoạn khởi động; liveness quyết định khi nào restart process; readiness quyết định Pod có nhận traffic mới hay không. Health check extension của Jaeger v2 cung cấp tín hiệu HTTP về service/component nhưng không mặc định chứng minh Kafka, storage hoặc Query hoạt động end-to-end. Giữ liveness độc lập với dependency outage, thiết kế readiness theo vai trò Collector/Ingester/Query và dùng synthetic trace để kiểm tra toàn bộ đường ingest → storage → Query. Một Pod `Running` hoặc health endpoint trả 200 chưa đủ để kết luận hệ thống tracing đang phục vụ bình thường.

## Tài liệu tham khảo

- [Kubernetes Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — semantics, cấu hình và hành vi của ba loại probe.
- [Kubernetes Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/) — ví dụ manifest và probe thresholds.
- [OpenTelemetry Collector Health Check Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/healthcheckextension) — health endpoint và cấu hình extension.
- [Jaeger v2 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình extensions, receivers, exporters và service pipelines.
- [Jaeger v2 Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — các mô hình triển khai Jaeger.
