# Chuyển cờ dòng lệnh và biến môi trường v1 sang YAML v2

Khi nâng cấp Jaeger từ v1 lên v2, cấu hình thường là phần dễ bị bỏ sót nhất. Một triển khai v1 có thể được điều khiển bởi cờ dòng lệnh của từng binary, biến môi trường trong Deployment, file cấu hình storage, tham số của agent và các giá trị mặc định của phiên bản. Jaeger v2 chuyển sang mô hình cấu hình dựa trên OpenTelemetry Collector: receiver tiếp nhận telemetry, processor xử lý span, exporter chuyển dữ liệu, extension cung cấp chức năng bổ sung và service khai báo pipeline được khởi chạy.

Vì vậy, việc chuyển đổi không phải là đổi tên từng cờ v1 thành một khóa YAML tương tự. Cần xác định mỗi giá trị cũ đang điều khiển chức năng nào, tìm component v2 chịu trách nhiệm, chuyển bí mật sang nguồn cung cấp an toàn, rồi kiểm chứng hành vi sau chuyển đổi. Một số cờ có ánh xạ trực tiếp về mặt chức năng; một số được thay bằng cấu trúc pipeline; một số là tham số khởi chạy hoặc cấu hình của ứng dụng instrument nên không thuộc YAML server v2.

Bài viết trình bày cách kiểm kê cấu hình v1, phân loại cờ và biến môi trường, ánh xạ sang YAML v2, quản lý secret, tổ chức cấu hình theo môi trường và xác minh tương đương trước khi chuyển production.

## 1. Khác biệt mô hình cấu hình giữa Jaeger v1 và v2

Jaeger v1 có các binary hoặc chế độ chạy với vai trò tương đối rõ như all-in-one, agent, collector, query và ingester. Mỗi tiến trình có tập cờ riêng; storage backend, cổng listener, sampling, queue, logging và query thường được thiết lập bằng flags, biến môi trường hoặc cấu hình phụ trợ. Tập cờ thay đổi theo phiên bản và cách đóng gói.

Jaeger v2 dựa trên OpenTelemetry Collector configuration model. Một file YAML mô tả:
- **Receivers:** nơi nhận OTLP hoặc các loại telemetry khác mà distribution hỗ trợ.
- **Processors:** batch, memory limiter, filtering, sampling hoặc các bước xử lý khác.
- **Exporters:** nơi gửi trace tới storage hoặc hệ thống trung gian.
- **Extensions:** chức năng ngoài pipeline như storage/query integration, health check hoặc authentication extension nếu có.
- **Service:** danh sách component được bật và pipeline nối receiver, processor, exporter.

Điều này làm thay đổi cách tư duy cấu hình. Thay vì tìm một cờ tương ứng cho mọi tính năng v1, hãy xác định đường đi của dữ liệu và khai báo các component tạo nên đường đi đó. Ví dụ, cấu hình cổng OTLP thuộc receiver; batch thuộc processor; backend lưu trace thuộc storage extension/exporter; Query thuộc query extension và storage reader.

## 2. Kiểm kê cấu hình hiệu lực của v1 trước khi chuyển

Không chỉ đọc một dòng lệnh khởi chạy. Cấu hình hiệu lực có thể được ghép từ Deployment/StatefulSet, Helm values, ConfigMap, Secret, container args, environment variables, mounted files, command wrapper và giá trị mặc định trong image.

Tạo một bản kiểm kê cho từng tiến trình v1:

| Nhóm | Dữ liệu cần ghi nhận | Câu hỏi cần trả lời |
|---|---|---|
| Runtime | Binary, image tag, args, command, entrypoint | Tiến trình nào đang chạy và phiên bản nào? |
| Network | Listener, port, protocol, bind address | Client nào gọi endpoint này? |
| Storage | Backend type, URL, index prefix, credentials, TLS | Dữ liệu đang được ghi và đọc ở đâu? |
| Ingestion | OTLP, Jaeger protocol, batch, queue, worker | Trace được nhận và chuyển tiếp thế nào? |
| Sampling | Strategy source, remote sampling, default rate | Quyết định giữ/bỏ trace nằm ở SDK hay Collector? |
| Query | HTTP endpoint, base path, archive, search limits | UI và API đang đọc dữ liệu theo cấu hình nào? |
| Reliability | Retry, queue size, timeout, shutdown flush | Hành vi khi backend chậm hoặc tiến trình dừng? |
| Security | Token, user/password, CA, certificate, auth proxy | Danh tính nào được xác thực ở từng hop? |
| Operations | Log level, metrics, health, profiling | Đội trực quan sát và kiểm tra tiến trình ra sao? |

Ghi lại giá trị thực tế sau khi ghép các nguồn cấu hình. Đánh dấu nguồn của từng giá trị: command-line, environment, ConfigMap, Secret, file mount hoặc default. Không ghi secret rõ vào bảng; chỉ ghi tên Secret/key và cách tham chiếu. Giữ nguyên đơn vị, duration, format và giá trị mặc định vì các khác biệt này có thể làm thay đổi hành vi dù khóa YAML nhìn tương tự.

## 3. Phân loại cờ v1 trước khi ánh xạ

Chia cờ và biến môi trường cũ thành bốn nhóm:

1. **Cấu hình chức năng:** listener, storage, sampling, query, queue, batch, TLS. Nhóm này thường cần ánh xạ vào component YAML v2.
2. **Tham số process:** đường dẫn config, log output, profiling, feature gate hoặc tham số bootstrap. Một số vẫn thuộc command line của v2, một số chuyển vào `service.telemetry` hoặc extension.
3. **Cấu hình client:** endpoint agent/collector, service name, propagation, sampler và exporter trong ứng dụng. Chúng thuộc SDK/agent của ứng dụng, không phải Jaeger server YAML.
4. **Giá trị bí mật hoặc môi trường:** password, token, certificate, endpoint theo cluster. Giữ ở Secret hoặc secret manager và tham chiếu lúc chạy.

Không giả định mọi biến môi trường v1 có tên chuẩn dùng được cho v2. Một số biến chỉ được một binary hoặc wrapper đọc; một số thuộc Jaeger client library; một số do chart tự chuyển thành flag. Cần xác minh nguồn đọc của từng biến trong đúng image và phiên bản đang chạy.

## 4. Ma trận ánh xạ theo chức năng

Bảng sau mô tả vị trí cấu hình tương ứng theo chức năng. Tên component và trường cụ thể cần được xác nhận với Jaeger v2 distribution đang triển khai.

| Cấu hình v1 | Vai trò trong v1 | Vị trí cấu hình v2 thường dùng |
|---|---|---|
| Cờ listener OTLP/gRPC hoặc HTTP | Cổng nhận trace | `receivers.otlp.protocols.grpc/http.endpoint` |
| Cờ batch/flush | Gom span trước khi gửi | `processors.batch` |
| Giới hạn bộ nhớ | Bảo vệ Collector khỏi OOM | `processors.memory_limiter` nếu component có trong build |
| Cờ storage backend và URL | Chọn nơi lưu trace | `extensions.jaeger_storage.backends` và `exporters.jaeger_storage` |
| Cờ Query storage | Chọn kho Query đọc | `extensions.jaeger_query.storage` |
| Cờ Query listener | Cổng API/UI | Cấu hình HTTP của Query extension hoặc cấu hình server tương ứng |
| Cờ sampling/remote sampling | Cung cấp sampling strategy | Sampling processor/extension tương ứng hoặc cấu hình riêng cho SDK |
| Cờ metrics/health | Quan sát và kiểm tra tiến trình | `service.telemetry` và health extension nếu được hỗ trợ |
| Cờ TLS/auth | Bảo vệ endpoint | TLS/authenticator của receiver, exporter hoặc gateway |
| Biến môi trường storage password | Credential backend | Secret được tham chiếu qua env expansion hoặc file mount |
| Cờ log level | Mức log runtime | `service.telemetry.logs.level` nếu được hỗ trợ |

Đây là ánh xạ theo ý nghĩa, không phải bảng chuyển đổi tên cờ tự động. Nếu một cờ v1 không có component tương ứng trong v2, ghi nhận là khác biệt cần xử lý thay vì thêm khóa tùy ý vào YAML. Collector từ chối cấu hình có component không được đóng gói hoặc trường không hợp lệ.

## 5. Ví dụ cấu hình receiver và processor

Giả sử v1 nhận trace qua OTLP/gRPC và OTLP/HTTP, sau đó gom span trước khi ghi. Trong v2, receiver và processor được khai báo tách biệt rồi nối trong pipeline:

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
    limit_mib: 1024
  batch:
    timeout: 2s
    send_batch_size: 1024
```

Đây là fragment minh họa. Memory limiter cần được đặt trước processor có thể tăng bộ nhớ và giới hạn phải phù hợp memory limit của container. Batch timeout và batch size cần được đo theo kích thước span, throughput và mục tiêu trace visibility. Nếu v1 không dùng memory limiter hoặc batch tương đương, không tự thêm giá trị chỉ vì ví dụ có chúng; hãy xác định yêu cầu vận hành trước.

## 6. Chuyển cấu hình storage v1 sang storage extension/exporter v2

Trong v1, storage thường được chọn bằng cờ backend và các tham số như endpoint, user/password, index prefix, TLS, timeout hoặc số shard/replica tùy backend. Trong v2, cấu hình Jaeger storage được khai báo trong storage extension; exporter pipeline tham chiếu tên backend đã khai báo.

Ví dụ fragment khái niệm cho Elasticsearch-compatible backend:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - ${env:ES_SERVER_URLS}
          username: ${env:ES_USERNAME}
          password: ${env:ES_PASSWORD}

exporters:
  jaeger_storage:
    trace_storage: primary
```

Các khóa cụ thể như server URL, TLS, index options và backend tuning phải khớp schema của storage extension trong bản Jaeger v2. Fragment trên minh họa cách tách backend definition khỏi exporter; không thay thế việc kiểm tra cấu hình đúng release. Nếu v1 dùng backend khác, tìm storage extension/exporter được distribution hỗ trợ hoặc ghi nhận thay đổi kiến trúc.

Không đưa password trực tiếp vào YAML đã commit. Dùng biến môi trường được cấp từ Kubernetes Secret hoặc secret manager, hoặc mount file theo cách component hỗ trợ. Kiểm tra log startup và error response để xác nhận credential được nạp đúng mà không làm lộ giá trị.

## 7. Chuyển cấu hình Query

Query trong v1 thường có các tham số về listener, base path, storage, archive, giới hạn truy vấn và UI. Trong v2, Query được cấu hình như extension và tham chiếu storage backend đã khai báo.

Ví dụ cấu trúc khái niệm:

```yaml
extensions:
  jaeger_query:
    storage:
      traces: primary
```

Query phải đọc cùng logical backend mà Collector/Ingester ghi. Nếu Query trỏ tới backend name khác, index prefix khác hoặc cluster khác, dữ liệu có thể đã được ghi nhưng UI không tìm thấy. Các tùy chọn HTTP endpoint, base path, archive và auth thay đổi theo phiên bản extension; kiểm tra schema của release thay vì tự đoán tên khóa.

Nếu v1 đặt Query phía sau reverse proxy với path prefix, giữ nguyên hành vi routing khi chuyển. Cập nhật ingress/rewrite rule và kiểm tra cả UI lẫn API endpoint. Bảo vệ API tương đương UI; không để cổng Query nội bộ trở thành đường truy cập không xác thực.

## 8. Chuyển cờ sampling và remote sampling

Sampling có thể được thực hiện trong SDK, Collector hoặc cả hai tùy kiến trúc. Cần xác định cờ v1 đang điều khiển loại nào:
- Head sampling tại SDK quyết định giữ trace khi span gốc được tạo.
- Remote sampling cung cấp strategy từ server cho SDK hoặc agent.
- Tail sampling trong Collector quyết định sau khi đã quan sát một phần hoặc toàn bộ trace, thường dựa trên lỗi, latency hoặc thuộc tính.
- Filtering processor có thể loại span theo điều kiện nhưng không đồng nghĩa với sampling strategy.

Không chuyển một tỷ lệ sampling v1 thành `processors.tail_sampling` chỉ vì cả hai đều có thể làm giảm dữ liệu. Chúng có semantics, trạng thái và yêu cầu định tuyến khác nhau. Nếu ứng dụng v1 dùng remote sampling, cần xác định Jaeger v2 distribution có extension tương ứng và cách SDK mới lấy strategy hay không. Nếu thay SDK/agent trong cùng đợt, tách thay đổi client-side khỏi server config để dễ kiểm tra.

Khi so sánh kết quả trước/sau, đo tỷ lệ trace được giữ theo service, lỗi và latency. Sampling thay đổi có thể làm số trace giảm dù OTLP receiver vẫn hoạt động bình thường. Ghi rõ policy và thời điểm thay đổi để tránh nhầm với sự cố ingestion.

## 9. Chuyển log, metrics, health và profiling

Các cờ v1 về log level, metrics listener, health endpoint và profiling không nhất thiết cùng nằm trong một component v2. Logging và internal telemetry của Collector thường được cấu hình dưới `service.telemetry`; health check có thể là extension riêng; profiling có thể phụ thuộc build hoặc runtime.

Ví dụ fragment cho internal telemetry:

```yaml
service:
  telemetry:
    logs:
      level: info
    metrics:
      address: 0.0.0.0:8888
```

Địa chỉ, cấu trúc và các trường telemetry cần xác nhận theo Collector version được Jaeger v2 đóng gói. Không expose metrics hoặc profiling endpoint ra mạng công cộng. Chỉ cho Prometheus hoặc hệ thống quản trị được phép truy cập; dùng NetworkPolicy và bind address phù hợp.

Khi chuyển health check, giữ probe Kubernetes tương thích với endpoint thực tế. Readiness nên phản ánh khả năng nhận traffic; liveness quá nhạy có thể restart Collector trong lúc storage chậm và làm mất queue trong RAM.

## 10. Biến môi trường: giá trị cấu hình và nguồn bí mật

Biến môi trường có thể đóng hai vai trò khác nhau: cung cấp giá trị để YAML tham chiếu, hoặc cấu hình SDK/agent bên ngoài Jaeger server. Cần giữ ranh giới rõ ràng.

Ví dụ v2 dùng environment expansion trong file cấu hình:

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls: [${env:ES_SERVER_URLS}]
          username: ${env:ES_USERNAME}
          password: ${env:ES_PASSWORD}
```

Collector configuration hỗ trợ cú pháp environment expansion theo phiên bản và config provider. Kiểm tra chính xác cú pháp, kiểu dữ liệu và xử lý giá trị không tồn tại. Một trường mong đợi danh sách URL có thể không chấp nhận một chuỗi tùy tiện; cần xác nhận parsing của trường và dùng đúng định dạng.

Trong Kubernetes, biến môi trường có thể được nạp từ Secret key hoặc ConfigMap key. Secret không nên được render ra log CI hoặc đưa vào Git. Nếu component hỗ trợ đọc credential từ file, mount Secret file có thể thuận tiện cho rotation; tuy nhiên, process chỉ nhận giá trị mới khi hỗ trợ reload hoặc pod được restart có kiểm soát.

Không chuyển mọi biến môi trường v1 sang YAML. Nếu biến là `OTEL_SERVICE_NAME`, `OTEL_EXPORTER_OTLP_ENDPOINT` hoặc propagator của SDK, nó thường thuộc workload ứng dụng. Jaeger server không tự dùng các biến client đó để cấu hình receiver hay Query.

## 11. Phân biệt cấu hình server với cấu hình ứng dụng

Migration backend thường đi cùng migration instrumentation, nhưng hai việc cần được theo dõi riêng.

| Cấu hình | Nơi sở hữu | Ví dụ trách nhiệm |
|---|---|---|
| OTLP receiver endpoint | Jaeger v2 Collector | Cổng và protocol server lắng nghe |
| OTLP exporter endpoint | Ứng dụng/SDK hoặc Collector upstream | Nơi client gửi trace |
| `service.name` | SDK/agent hoặc Resource processor | Định danh service tạo span |
| Propagator | SDK/agent và middleware | Truyền trace context qua HTTP/gRPC/message |
| Sampling SDK | SDK/agent hoặc remote sampling integration | Quyết định tạo/giữ trace phía client |
| Storage backend | Jaeger v2 storage extension/exporter | Nơi lưu trace |
| Query storage | Jaeger Query extension | Nơi đọc trace |

Nếu thay endpoint collector, cập nhật cấu hình ứng dụng ở đúng namespace và environment. Nếu chỉ thay YAML server nhưng ứng dụng vẫn gửi tới endpoint v1 cũ, trace sẽ không đến Jaeger v2. Ngược lại, nếu chuyển ứng dụng trước khi v2 receiver sẵn sàng, OTLP export có thể lỗi hoặc retry kéo dài.

## 12. Thứ tự và phạm vi ưu tiên cấu hình

Trong v1, giá trị có thể đến từ defaults, flags, environment và file. Trong v2, YAML là nguồn mô tả component, nhưng environment expansion và tham số khởi chạy vẫn có thể cung cấp giá trị. Không áp dụng một quy tắc precedence chung cho mọi component hoặc chart.

Để chuyển đúng:
1. Ghi lại command và environment thực tế của container v1.
2. Xác định biến nào được binary đọc, biến nào do chart/wrapper xử lý.
3. Ghi giá trị hiệu lực sau khi áp dụng defaults và overrides.
4. Tạo YAML v2 với giá trị rõ ràng cho các hành vi quan trọng.
5. Đưa secret và endpoint môi trường ra nguồn runtime an toàn.
6. Xác định tham số vẫn cần ở command line v2, ví dụ đường dẫn file config nếu binary yêu cầu.
7. Kiểm tra manifest render và environment thực tế của pod.
8. So sánh cấu hình đã render với cấu hình đang chạy, tránh drift ngoài Git.

Không dựa vào thứ tự precedence của v1 khi thiết kế v2. Kiểm tra tài liệu và hành vi của binary v2 đúng release. Một giá trị có thể được YAML ghi đè hoặc environment expansion chỉ thay thế chuỗi; điều đó khác với việc một flag runtime ghi đè component config.

## 13. Ví dụ pipeline v2 kết hợp receiver, processor, storage và Query

Fragment dưới đây minh họa cấu trúc tổng thể cho một tiến trình nhận OTLP, batch span, ghi storage và bật Query. Đây không phải file production hoàn chỉnh; cần điều chỉnh backend, credentials, TLS, endpoint và component list theo distribution.

```yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 50000
  jaeger_query:
    storage:
      traces: primary

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 2s
    send_batch_size: 1024

exporters:
  jaeger_storage:
    trace_storage: primary

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage]
```

Ví dụ dùng memory backend để minh họa cấu trúc tham chiếu giữa storage extension, exporter và Query. Memory storage phù hợp cho thử nghiệm ngắn hạn, không phải lựa chọn bền vững cho production. Khi chuyển sang backend thật, thay cấu hình backend bằng extension tương ứng và giữ tên backend được tham chiếu nhất quán.

Một tiến trình v2 có thể bật nhiều component, nhưng triển khai tách role có thể dùng các config profile riêng. Collector-only không cần bật Query extension nếu không phục vụ truy vấn; Query-only không cần mở OTLP receiver nếu chỉ đọc storage. Chỉ khai báo component được distribution hỗ trợ và thực sự cần cho role.

## 14. Chuyển đổi cấu hình theo môi trường Kubernetes

Không nên tạo một file YAML chứa endpoint và credential cố định cho mọi cluster. Giữ cấu trúc chung, sau đó dùng Helm values, Kustomize overlay hoặc cơ chế cấu hình đã được nhóm chuẩn hóa để thay namespace, endpoint, sampling, resource và replica.

| Giá trị | ConfigMap hoặc YAML | Secret/secret manager |
|---|---|---|
| OTLP receiver port | Có | Không |
| Batch timeout/size | Có | Không |
| Storage endpoint không nhạy cảm | Có thể | Có thể nếu chính sách yêu cầu |
| Storage username/password | Không | Có |
| TLS private key/client certificate | Không | Có |
| Log level/metrics address | Có | Không |
| Sampling policy không nhạy cảm | Có | Không |

Ví dụ cấu trúc tham chiếu biến môi trường trong manifest:

```yaml
env:
  - name: ES_SERVER_URLS
    valueFrom:
      configMapKeyRef:
        name: jaeger-backend
        key: server-urls
  - name: ES_USERNAME
    valueFrom:
      secretKeyRef:
        name: jaeger-storage-credentials
        key: username
  - name: ES_PASSWORD
    valueFrom:
      secretKeyRef:
        name: jaeger-storage-credentials
        key: password
```

Đây là fragment Kubernetes, không phải cấu hình Jaeger v2. Tách ConfigMap và Secret theo mức độ nhạy cảm. Cấu hình encryption at rest, RBAC và quyền đọc Secret; tránh cấp quyền đọc tất cả Secret trong namespace cho ServiceAccount của Jaeger.

## 15. Các khác biệt không thể chuyển máy móc

Một số cờ v1 không có ánh xạ một-một vì v2 thay đổi kiến trúc hoặc dựa vào component khác:
- Agent sidecar/daemonset trong v1 có thể được thay bằng OTLP trực tiếp tới Collector hoặc OpenTelemetry Collector agent/gateway. Đây là thay đổi đường telemetry, không phải đổi tên flag.
- Worker count hoặc queue trong v1 có thể được thay bằng exporter queue/concurrency của Collector. Cần benchmark vì semantics và đơn vị queue có thể khác.
- Sampling strategy v1 có thể liên quan remote sampling API và SDK. Không giả định tail sampling processor tương đương hoàn toàn.
- Query archive hoặc storage archive có thể cần cấu hình backend/extension khác; xác minh tính năng có trong release.
- Metrics endpoint và health endpoint có thể chuyển sang `service.telemetry` hoặc extension riêng.
- Các cờ debug, profiling và feature gate có thể là tham số runtime hoặc không còn được hỗ trợ.
- Tên biến môi trường do chart cũ tạo ra có thể không được binary v2 đọc.

Ghi các mục không tương đương vào danh sách quyết định migration. Với mỗi mục, nêu hành vi v1, yêu cầu nghiệp vụ, cách v2 đáp ứng, giới hạn và người phê duyệt. Không bỏ qua chỉ vì cấu hình v2 khởi động thành công.

## 16. Kiểm tra cấu hình trước khi chạy

Trước khi triển khai, xác nhận file YAML được parse bởi đúng binary Jaeger v2 và mọi component đều có trong distribution. Dùng lệnh validate/config check nếu release cung cấp; nếu không, chạy container trong staging với cấu hình dự kiến và kiểm tra log startup. Không coi YAML hợp lệ về cú pháp là cấu hình hợp lệ về component.

Checklist:
- Tất cả receiver, processor, exporter và extension đều được build vào image.
- Tên component và field khớp schema của phiên bản.
- Pipeline traces nối đúng receiver → processor → exporter.
- Storage backend name giống nhau ở exporter và Query extension.
- Endpoint bind đúng interface/port và Service targetPort khớp.
- Environment variable tồn tại và có định dạng đúng.
- Secret được mount/inject đúng, không bị in ra log.
- TLS CA, hostname và client certificate hợp lệ.
- Query đọc đúng backend/index prefix.
- Health/metrics endpoint không bị expose ngoài phạm vi.
- Resource limits phù hợp batch, queue và concurrency.

Kiểm tra manifest đã render, không chỉ file values đầu vào. Helm/Kustomize có thể thay đổi tên ConfigMap, Secret reference, command và environment. Lưu artifact cấu hình đã render cùng release record, đồng thời che mọi secret.

## 17. Chạy song song và so sánh hành vi v1/v2

Khi có thể, chạy v2 ở staging hoặc một nhánh traffic kiểm thử trước khi chuyển toàn bộ production. Không cho hai hệ thống cùng ghi vào cùng index theo cách chưa được hỗ trợ; có thể dùng backend/index prefix riêng hoặc môi trường tách biệt.

So sánh:
1. Số span OTLP được ứng dụng export và receiver v2 nhận.
2. Tỷ lệ sampling và số span bị filter/drop.
3. Export success, retry, timeout và queue utilization.
4. Trace ID, span ID, parent relationship và service name của một tập request mẫu.
5. Storage indexing latency và thời điểm trace có thể tìm kiếm.
6. Query API/UI, search filters, dependency và remote sampling nếu có.
7. CPU, memory, network, disk, backend indexing và Query latency.
8. Hành vi restart, shutdown flush và storage outage.

Không đòi số lượng trace v1 và v2 phải giống hệt nếu sampling policy hoặc instrumentation thay đổi. So sánh trên cùng request mẫu, cùng policy và cùng khoảng thời gian; ghi rõ khác biệt có chủ ý.

## 18. Cutover và rollback

Cutover nên được chia thành các bước có thể kiểm soát:
1. Hoàn tất inventory và mapping; đánh dấu các flag/env chưa có tương đương.
2. Triển khai Jaeger v2 và storage/query path trong môi trường thử nghiệm.
3. Cập nhật ứng dụng hoặc gateway gửi OTLP tới endpoint v2 theo nhóm nhỏ.
4. Theo dõi accepted spans, export errors, storage và Query visibility.
5. Mở rộng traffic khi trace mẫu và SLO đạt tiêu chí.
6. Giữ v1 trong thời gian rollback đã định, tránh xóa backend hoặc config cũ quá sớm.
7. Sau khi ổn định, thu hồi credential v1, đóng listener cũ và lưu lại config cuối.

Rollback cần biết ứng dụng sẽ gửi lại endpoint v1 nào, backend v1 còn sẵn sàng không, dữ liệu phát sinh ở v2 có cần đồng bộ hay không và credential cũ còn hợp lệ không. Không chuyển ngược bằng cách khôi phục một file flags cũ mà chưa xác minh trạng thái storage và schema.

## 19. Troubleshooting lỗi chuyển đổi cấu hình

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Jaeger v2 không khởi động | Component/field không có trong build hoặc YAML sai schema | Startup logs, config validation, image version |
| OTLP connection refused | Receiver chưa bật hoặc endpoint/port sai | Receiver pipeline, Service, targetPort, bind address |
| Receiver nhận nhưng không ghi | Exporter hoặc storage extension sai tên backend | Pipeline config, exporter logs, backend health |
| Query không thấy trace | Query trỏ sai backend hoặc index prefix | Query extension storage, storage endpoint và index |
| Credential bị từ chối | Env expansion thiếu/sai hoặc Secret reference sai | Pod env/mount metadata, auth logs; không in secret |
| Trace giảm mạnh | Sampling/filter policy khác v1 | SDK policy, processor config, refused/dropped metrics |
| Queue tăng và exporter timeout | Batch/concurrency/backend capacity không phù hợp | Queue age, retry, bulk rejection, write latency |
| UI lỗi sau đổi base path | Ingress rewrite và Query route không tương thích | UI network requests, ingress rules, Query endpoint |
| Metrics/health biến mất | Chưa bật telemetry/extension hoặc Service không expose port | service.telemetry, health extension, Service endpoints |

Khi gặp lỗi, phân biệt lỗi parse cấu hình, lỗi khởi tạo component, lỗi kết nối và lỗi dữ liệu. Một cấu hình có thể khởi động thành công nhưng pipeline chưa được nối hoặc Query đọc sai storage. Luôn xác minh bằng một trace ID kiểm thử từ OTLP tới Query.

## 20. Checklist hoàn tất mapping v1 sang v2

- Đã ghi lại binary, image, command, args và environment của từng tiến trình v1.
- Đã ghi nguồn của mỗi giá trị và phân biệt flags, env, ConfigMap, Secret và defaults.
- Đã tách server config khỏi SDK/agent config của ứng dụng.
- Đã ánh xạ listener sang receiver, xử lý sang processor và ghi dữ liệu sang exporter/storage extension.
- Đã ánh xạ Query tới đúng storage backend và index prefix.
- Đã đánh giá sampling, remote sampling, queue, retry và shutdown flush theo semantics mới.
- Đã chuyển credential sang Secret/secret manager và kiểm tra rotation.
- Đã xác nhận mọi component/field tồn tại trong Jaeger v2 distribution.
- Đã kiểm tra manifest render và environment thực tế của pod.
- Đã chạy trace test end-to-end và so sánh hành vi v1/v2.
- Đã ghi lại khác biệt không tương đương và người phê duyệt.
- Đã có cutover, rollback và tiêu chí dừng rõ ràng.

Chuyển cờ dòng lệnh và biến môi trường v1 sang YAML v2 là quá trình chuyển ngữ nghĩa cấu hình, không phải đổi tên biến theo mẫu. Hãy kiểm kê cấu hình hiệu lực của từng binary, phân biệt server với SDK, ánh xạ theo receiver/processor/exporter/extension/service, giữ secret ở nguồn runtime an toàn và xác minh component theo đúng release. Chỉ hoàn tất cutover khi OTLP được nhận, pipeline ghi vào đúng storage, Query tìm được trace và các khác biệt về sampling, queue, retry cùng hành vi vận hành đã được đánh giá.
