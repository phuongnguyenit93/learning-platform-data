# Chuyển triển khai Kubernetes từ cấu hình operator cũ

Jaeger Operator đời đầu quản lý Jaeger v1 thông qua tài nguyên tùy chỉnh \`Jaeger\`. Jaeger v2 được xây dựng trên OpenTelemetry Collector và sử dụng mô hình cấu hình receiver, processor, exporter, extension cùng tài nguyên \`OpenTelemetryCollector\` do OpenTelemetry Operator quản lý. Vì vậy, chuyển từ operator cũ sang Jaeger v2 là một lần chuyển đổi mô hình triển khai và cấu hình trên Kubernetes, không phải thao tác đổi tên một custom resource.

Bài viết hướng dẫn kiểm kê triển khai Jaeger v1, ánh xạ các cấu hình cũ sang OpenTelemetry Operator, tạo workload Jaeger v2 song song, kiểm chứng đường đi của trace và chuyển lưu lượng theo từng bước. Trọng tâm là giữ khả năng truy vấn trace, kiểm soát thay đổi storage và có đường quay lui rõ ràng.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Phân biệt Jaeger Operator cũ với OpenTelemetry Operator.
- Kiểm kê các thành phần và cấu hình Kubernetes đang được Jaeger v1 sử dụng.
- Chuyển đổi tư duy từ Jaeger custom resource sang OpenTelemetryCollector.
- Ánh xạ storage, collector, query, agent, sampling, ingress và tài nguyên Pod.
- Triển khai Jaeger v2 trong môi trường thử nghiệm và kiểm chứng trace đầu cuối.
- Chuyển endpoint OTLP theo từng nhóm dịch vụ và quay lui khi cần.

## 1. Hiểu thay đổi giữa hai mô hình Operator

Jaeger Operator cũ theo dõi custom resource có kind \`Jaeger\` và apiVersion thuộc nhóm \`jaegertracing.io\`. Từ cấu hình cấp cao trong tài nguyên này, operator tạo các workload và tài nguyên liên quan cho Jaeger v1. Tùy chiến lược, một Jaeger instance có thể gồm all-in-one, hoặc các vai trò collector, query, agent và ingester tách biệt.

Jaeger v2 dùng OpenTelemetry Collector làm nền tảng xử lý telemetry. Cấu hình Jaeger v2 vì vậy theo cấu trúc OpenTelemetry Collector:

- **Receivers** nhận trace, ví dụ OTLP/gRPC và OTLP/HTTP.
- **Processors** xử lý trace, ví dụ batch, memory_limiter hoặc tail_sampling.
- **Exporters** ghi trace vào storage, ví dụ jaeger_storage_exporter.
- **Extensions** cung cấp chức năng bổ sung như jaeger_storage và jaeger_query.
- **Service** nối các component thành pipeline và bật các extension cần thiết.

OpenTelemetry Operator theo dõi tài nguyên \`OpenTelemetryCollector\`, sau đó quản lý Deployment, DaemonSet hoặc workload phù hợp với mode đã khai báo. Tiến trình trong Pod có thể là image Jaeger v2; operator chịu trách nhiệm vòng đời workload Kubernetes.

| Nội dung | Jaeger Operator cũ | OpenTelemetry Operator với Jaeger v2 |
|---|---|---|
| Custom resource | \`Jaeger\` | \`OpenTelemetryCollector\` |
| API group | \`jaegertracing.io\` | \`opentelemetry.io\` |
| Cấu hình chính | Cấu hình Jaeger v1 và các trường riêng của Jaeger CR | Cấu hình OpenTelemetry Collector |
| Thành phần nhận trace | Jaeger Collector hoặc Jaeger Agent | OTLP receiver trong Jaeger v2 hoặc OTel Collector |
| Thành phần xử lý | Các pipeline và cấu hình riêng của Jaeger v1 | Receiver, processor, exporter và extension |
| Query | Jaeger Query service | Extension \`jaeger_query\` trong cấu hình Jaeger v2 |
| Storage | Trường storage trong Jaeger CR và cấu hình liên quan | Extension \`jaeger_storage\`, storage exporter và cấu hình Query |
| Quản lý Kubernetes | Jaeger Operator tạo các tài nguyên Jaeger v1 | OpenTelemetry Operator reconcile OpenTelemetryCollector |
| Định dạng cấu hình | Cấu hình Jaeger v1 | YAML OpenTelemetry Collector |

Jaeger Operator cũ đã deprecated và gắn với Jaeger v1. Để triển khai Jaeger v2, dùng OpenTelemetry Operator và tài liệu tương ứng của hai dự án. Không giả định Jaeger Operator cũ sẽ hiểu hoặc quản lý cấu hình Jaeger v2.

## 2. Không chuyển đổi bằng cách đổi tên custom resource

Một tài nguyên cũ thường có dạng:

    apiVersion: jaegertracing.io/v1
    kind: Jaeger
    metadata:
      name: jaeger-prod
      namespace: observability
    spec:
      strategy: production
      storage:
        type: elasticsearch
        options:
          es:
            server-urls: https://elasticsearch.observability.svc:9200
        secretName: jaeger-storage-auth
      collector:
        replicas: 2
      query:
        replicas: 2

Đây là ví dụ rút gọn để nhận diện những nhóm cấu hình thường gặp, không phải manifest hoàn chỉnh cho mọi phiên bản Jaeger Operator cũ. Trường và cấu trúc thực tế cần lấy từ tài nguyên đang chạy cùng phiên bản CRD cũ.

Không thể chỉ đổi \`apiVersion\` thành \`opentelemetry.io/v1beta1\` và \`kind\` thành \`OpenTelemetryCollector\`. Hai custom resource có schema và ý nghĩa khác nhau. Ví dụ:

- \`spec.strategy\` của Jaeger v1 không tương đương trực tiếp với \`spec.mode\` của OpenTelemetryCollector.
- \`spec.storage\` không thể chép nguyên vào cấu hình Collector; phải khai báo backend trong \`jaeger_storage\`.
- \`spec.collector\` và \`spec.query\` cần được chuyển thành cấu hình pipeline và workload tương ứng.
- Cấu hình sampling cũ cần được chuyển sang nơi thực sự quyết định sampling, thường là SDK hoặc processor.
- Cấu hình ingress, route, Service, RBAC và tài nguyên phụ trợ phải được kiểm tra và quản lý riêng theo mô hình mới.

Hãy dùng tài nguyên cũ như nguồn kiểm kê, sau đó thiết kế OpenTelemetryCollector và các tài nguyên Kubernetes mới. Không chỉnh sửa trực tiếp CR cũ thành một schema khác.

## 3. Kiểm kê triển khai Jaeger v1 trước khi chuyển

Trước khi cài operator mới, thu thập thông tin về những gì đang hoạt động. Chỉ đọc cấu hình trong cluster và hệ thống quản lý cấu hình theo quyền được cấp; tránh in Secret hoặc khóa riêng ra terminal transcript.

Một số lệnh kiểm kê:

    kubectl get jaegers.jaegertracing.io -A
    kubectl get deployments,statefulsets,daemonsets,services -n observability
    kubectl get ingress -n observability
    kubectl get configmaps -n observability
    kubectl get pvc -n observability
    kubectl get pods -n observability -o wide

Nếu operator cũ triển khai ở namespace khác, kiểm tra namespace đó để ghi lại phiên bản image và trạng thái operator. Lưu manifest Jaeger CR hiện tại và các tài nguyên do hệ thống GitOps quản lý. Không dùng \`kubectl get secret -o yaml\` để đưa nội dung bí mật vào tài liệu kiểm kê.

Lập danh sách theo các nhóm sau:

| Nhóm | Nội dung cần ghi nhận | Câu hỏi khi chuyển |
|---|---|---|
| Phiên bản | Jaeger Operator, Jaeger image, Kubernetes | Phiên bản Jaeger v2 và OpenTelemetry Operator nào đã được kiểm thử? |
| Topology | all-in-one, production, streaming; collector/query/agent/ingester | Vai trò nào cần giữ, gộp hoặc tách? |
| OTLP và receiver | Protocol, endpoint, port, TLS, auth | Ứng dụng sẽ gửi trực tiếp đến Jaeger v2 hay qua OTel Collector gateway? |
| Storage | Loại backend, URL, index, retention, credentials | Backend có tương thích với Jaeger v2 và chiến lược nâng cấp dữ liệu không? |
| Sampling | Head sampling, remote sampling, tail sampling | Quyết định sampling nằm ở SDK hay Collector? |
| Query và ingress | UI, Query API, hostname, TLS, auth, allowlist | Đường truy cập mới có giữ chính sách bảo mật cũ? |
| Tài nguyên | Replica, requests/limits, HPA, PDB, node affinity | Các workload mới có đủ tài nguyên và khả năng phục hồi? |
| Secret và volume | Secret, CA, chứng thư, volume mount, PVC | Cách phân phối và xoay vòng secret mới là gì? |
| Quan sát hệ thống | Metrics, alert, dashboard, log, SLO | Những cảnh báo nào cần được chuyển hoặc viết lại? |
| Phụ thuộc | Kafka, database, ingress controller, service mesh | Thành phần nào cần thay đổi cùng Jaeger? |

Đặc biệt, ghi lại DNS Service và endpoint OTLP mà từng ứng dụng đang sử dụng. Đây là điểm chuyển lưu lượng quan trọng nhất: nếu ứng dụng tiếp tục gửi đến Service cũ sau khi workload cũ bị xóa, trace sẽ không đến Jaeger v2.

## 4. Ánh xạ cấu hình Jaeger v1 sang mô hình mới

Bảng dưới đây là bản đồ chuyển đổi ở cấp khái niệm. Cấu hình chi tiết cần đối chiếu schema của Jaeger v2, OpenTelemetry Operator và backend đang dùng.

| Cấu hình cũ | Cách thể hiện ở mô hình mới | Việc cần làm |
|---|---|---|
| \`kind: Jaeger\` | \`kind: OpenTelemetryCollector\` | Tạo custom resource mới với API group của OpenTelemetry |
| \`strategy: allInOne\` | Một OpenTelemetryCollector chạy Jaeger v2 với các component cần thiết | Dùng \`mode: deployment\`; khai báo receiver, storage, query và pipeline |
| \`strategy: production\` | Các workload Collector/Query được thiết kế theo vai trò | Tạo một hoặc nhiều OpenTelemetryCollector với config phù hợp; không coi đây là phép đổi một trường |
| \`strategy: streaming\` | Collector, Kafka và Ingester theo topology cần thiết | Thiết kế lại pipeline và luồng Kafka; kiểm tra component Jaeger v2 hỗ trợ |
| \`storage.type/options\` | \`extensions.jaeger_storage.backends\` | Chuyển URL, TLS, auth, index và backend-specific options |
| Storage exporter | \`exporters.jaeger_storage_exporter\` | Trỏ \`trace_storage\` đến đúng backend đã đăng ký |
| Query storage | \`extensions.jaeger_query.storage.traces\` | Trỏ Query đến cùng backend mà exporter ghi |
| Collector replicas | \`spec.replicas\` của workload nhận trace | Đánh giá tải, queue, backend và khả năng scale ngang |
| Query replicas | Workload Jaeger v2 có extension Query | Thiết kế riêng nếu cần tách Query khỏi ingest |
| Jaeger Agent | OTel Collector agent/gateway hoặc SDK gửi OTLP trực tiếp | Thay endpoint và cấu hình ứng dụng; Jaeger v2 không dùng mô hình Jaeger Agent v1 |
| Sampling | SDK sampler hoặc \`tail_sampling\` processor | Xác định nơi quyết định sampling và định tuyến trace nhất quán |
| Ingress/Route | Kubernetes Service, Ingress hoặc Gateway | Tạo lại hostname, TLS, auth và policy |
| Secret storage | \`env\` với \`secretKeyRef\`, Secret volume hoặc secret manager | Chuyển credential và chứng thư an toàn |
| Pod resources | \`spec.resources\` và cấu hình workload | Đặt requests/limits, autoscaling và disruption policy |
| Volume mounts | \`spec.volumes\` và \`spec.volumeMounts\` | Chuyển CA, chứng thư, file cấu hình và dữ liệu cần thiết |
| Config overrides | Jaeger v2 Collector YAML | Viết lại theo receivers/processors/exporters/extensions/service |

### 4.1. Chuyển topology all-in-one

Với một môi trường nhỏ, có thể bắt đầu bằng một OpenTelemetryCollector ở mode deployment, chạy Jaeger v2 với OTLP receiver, storage extension, storage exporter và Query extension trong cùng tiến trình. Đây là cách kiểm chứng ban đầu dễ quan sát.

Không coi một Pod all-in-one là topology production mặc định. Khi tải tăng, cần đánh giá khả năng tách collector và query, storage dùng chung và cơ chế scale. Memory backend chỉ phù hợp với demo hoặc kiểm tra ngắn.

### 4.2. Chuyển topology production

Nếu Jaeger v1 đang dùng nhiều collector và query replica, hãy thiết kế workload tương ứng theo nhu cầu thay vì ép toàn bộ thành một OpenTelemetryCollector. Có thể tạo các custom resource riêng cho vai trò nhận trace và vai trò truy vấn, mỗi resource dùng cấu hình Jaeger v2 phù hợp.

Khi tách workload, bảo đảm chúng dùng chung backend được hỗ trợ và có cấu hình nhất quán. Query phải đọc cùng storage mà Collector ghi. Nếu có Kafka hoặc Ingester, xác minh phiên bản Jaeger v2 hỗ trợ các component đó và chuyển cấu hình topic, consumer group, TLS, auth cùng retention.

### 4.3. Thay Jaeger Agent

Jaeger Agent v1 thường được triển khai gần ứng dụng để nhận trace từ SDK rồi chuyển tiếp đến Collector. Trong mô hình mới, ứng dụng có thể gửi OTLP trực tiếp đến Jaeger v2 hoặc gửi đến OpenTelemetry Collector chạy dưới dạng DaemonSet, sidecar hay gateway.

Nếu cần mô hình agent trên mỗi node, dùng OpenTelemetry Collector phù hợp với mode DaemonSet. Cấu hình receiver/exporter của agent phải trỏ đến gateway hoặc Jaeger v2 endpoint. Không tìm cách tạo một Jaeger Agent v2 bằng cách sao chép DaemonSet cũ.

## 5. Cài OpenTelemetry Operator và kiểm tra CRD

Trước khi áp dụng OpenTelemetryCollector, cài phiên bản OpenTelemetry Operator đã được chọn và kiểm thử. Phương thức cài đặt có thể cần cert-manager hoặc cấu hình chứng chỉ cho admission webhook; thực hiện theo hướng dẫn của release tương ứng.

Kiểm tra Operator và CRD:

    kubectl get pods -n opentelemetry-operator-system
    kubectl get crd opentelemetrycollectors.opentelemetry.io
    kubectl api-resources --api-group=opentelemetry.io

Chỉ tiếp tục khi Operator sẵn sàng, CRD đã đăng ký và webhook hoạt động theo yêu cầu của phiên bản. Nếu cluster dùng GitOps hoặc quy trình quản lý CRD tập trung, đưa manifest cài đặt Operator vào cùng cơ chế quản lý đó.

Không xóa Jaeger Operator cũ ngay khi cài OpenTelemetry Operator. Hai operator có thể cùng tồn tại trong giai đoạn chuyển đổi nếu chúng quản lý các loại custom resource và workload khác nhau. Tuy nhiên, tránh để hai operator cùng quản lý một tài nguyên hoặc cùng ghi đè một Deployment, Service hay ConfigMap.

## 6. Tạo Jaeger v2 thử nghiệm

Ví dụ sau tạo một Jaeger v2 all-in-one dùng memory backend. Thay tag image bằng phiên bản Jaeger v2 cụ thể đã kiểm thử. Ví dụ nhằm xác nhận CRD, operator, OTLP và Query; không dùng memory backend để thay storage bền vững trong production.

    apiVersion: opentelemetry.io/v1beta1
    kind: OpenTelemetryCollector
    metadata:
      name: jaeger-v2-canary
      namespace: observability
    spec:
      mode: deployment
      replicas: 1
      image: jaegertracing/jaeger:<jaeger-v2-version>
      ports:
        - name: query
          port: 16686
      config:
        extensions:
          jaeger_storage:
            backends:
              memstore:
                memory:
                  max_traces: 10000
          jaeger_query:
            storage:
              traces: memstore
            http:
              endpoint: 0.0.0.0:16686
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
            spike_limit_percentage: 15
          batch:
            timeout: 5s
        exporters:
          jaeger_storage_exporter:
            trace_storage: memstore
        service:
          extensions: [jaeger_storage, jaeger_query]
          pipelines:
            traces:
              receivers: [otlp]
              processors: [memory_limiter, batch]
              exporters: [jaeger_storage_exporter]

Lưu thành \`jaeger-v2-canary.yaml\` rồi áp dụng:

    kubectl apply -f jaeger-v2-canary.yaml

Kiểm tra trạng thái:

    kubectl get opentelemetrycollector jaeger-v2-canary -n observability
    kubectl get deployments,pods,services -n observability
    kubectl describe opentelemetrycollector jaeger-v2-canary -n observability

Tên Deployment và Service do Operator tạo phụ thuộc quy ước của phiên bản. Lấy tên thực tế từ cluster thay vì mặc định rằng chúng luôn có hậu tố \`-collector\`. Kiểm tra Service có công bố các cổng receiver và Query cần thiết; trường \`spec.ports\` có thể được dùng để khai báo các cổng Service bổ sung theo schema Operator đang cài.

## 7. Chuyển storage và dữ liệu

Storage là phần cần đánh giá kỹ nhất. Jaeger v1 và Jaeger v2 có mô hình cấu hình khác nhau, và khả năng tương thích dữ liệu phụ thuộc backend cùng phiên bản. Không giả định rằng chỉ cần trỏ Jaeger v2 vào cùng URL là mọi index, schema và truy vấn sẽ tương thích.

Quy trình nên thực hiện:

1. Xác định backend đang dùng, phiên bản, index/template/schema, retention và dung lượng.
2. Đọc hướng dẫn tương thích storage của phiên bản Jaeger v2 mục tiêu.
3. Kiểm tra có cần migration, tạo index mới hoặc thay đổi mapping không.
4. Backup/snapshot theo cơ chế được backend hỗ trợ.
5. Khôi phục backup trong staging và thử ghi, truy vấn, retention.
6. Ưu tiên storage hoặc index riêng cho canary nếu chưa xác nhận an toàn khi dùng chung.
7. Chuyển Query sang backend mới chỉ sau khi dữ liệu thử nghiệm đã ghi và đọc thành công.

Trong cấu hình Jaeger v2, backend được khai báo trong \`jaeger_storage.backends\`. Storage exporter và Query phải tham chiếu nhất quán đến cùng tên backend:

    extensions:
      jaeger_storage:
        backends:
          primary:
            elasticsearch:
              server_urls:
                - https://elasticsearch.observability.svc:9200
      jaeger_query:
        storage:
          traces: primary

    exporters:
      jaeger_storage_exporter:
        trace_storage: primary

Đây chỉ là phần khung minh họa. Thêm auth, TLS, index và các tùy chọn theo đúng schema backend và phiên bản Jaeger đang chạy. Nếu storage có username/password hoặc chứng thư, đưa chúng qua Kubernetes Secret, không ghi giá trị rõ vào ConfigMap hoặc Git.

Không xóa index cũ khi vừa chuyển endpoint. Giữ dữ liệu Jaeger v1 theo chính sách retention và yêu cầu điều tra cho đến khi có xác nhận chính thức rằng dữ liệu đã được di chuyển hoặc không còn cần truy cập.

## 8. Chuyển cấu hình sampling

Sampling có thể nằm ở SDK hoặc Collector. Khi chuyển từ Jaeger v1, hãy xác định chính sách hiện tại là head sampling, remote sampling hay tail sampling và nơi lưu cấu hình của nó.

- **Head sampling ở SDK:** quyết định lấy mẫu tại thời điểm bắt đầu trace. Chuyển sampler, sampling ratio và remote sampling endpoint sang cấu hình SDK/collector tương ứng.
- **Tail sampling ở Collector:** quyết định sau khi đã nhận các span của trace. Dùng \`tail_sampling\` processor nếu topology và phiên bản hỗ trợ.
- **Remote sampling:** kiểm tra ứng dụng có phụ thuộc Jaeger v1 remote sampling endpoint hay không. Cần thiết kế endpoint và cơ chế cung cấp sampling strategy tương thích với SDK đang dùng.

Nếu dùng tail sampling phân tán, phải định tuyến các span cùng trace ID đến cùng điểm quyết định. Nếu chuyển trace qua nhiều gateway cân bằng tải ngẫu nhiên theo từng span, bộ lấy mẫu có thể chỉ thấy một phần trace và đưa ra quyết định sai.

Không bật sampling ở cả SDK và Collector mà chưa tính đến hiệu ứng kết hợp. Ví dụ, SDK loại bỏ 90% trace trước khi Collector nhận thì tail sampler không thể khôi phục các trace đã bị loại. Ghi lại tỷ lệ lấy mẫu thực tế và kiểm thử cả trace thành công lẫn trace lỗi.

## 9. Chuyển endpoint ứng dụng và chính sách mạng

Sau khi Jaeger v2 canary hoạt động, chuyển một nhóm ứng dụng thử nghiệm sang OTLP endpoint mới. Có thể cấu hình qua biến môi trường:

OTLP/HTTP:

    OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2-canary-collector.observability.svc.cluster.local:4318
    OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

OTLP/gRPC:

    OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2-canary-collector.observability.svc.cluster.local:4317
    OTEL_EXPORTER_OTLP_PROTOCOL=grpc

Tên Service chỉ là ví dụ; lấy tên thực tế từ \`kubectl get services\`. Nếu bật TLS, dùng HTTPS hoặc cấu hình TLS của exporter với CA/client certificate thích hợp. Không giữ cấu hình insecure của môi trường thử nghiệm khi chuyển sang production.

Kiểm tra:

- NetworkPolicy cho phép ứng dụng kết nối đến receiver mới.
- Service và EndpointSlice có Pod Ready.
- DNS nội bộ phân giải đúng hostname.
- TLS SAN khớp hostname và CA được ứng dụng tin cậy.
- OTLP protocol đúng với cổng được khai báo.
- W3C Trace Context được truyền qua HTTP/RPC để các span vẫn thuộc cùng trace.

Không thay endpoint của tất cả ứng dụng trong cùng một lần. Chuyển từng nhóm, xác minh trace và theo dõi lỗi exporter trước khi mở rộng.

## 10. Chuyển Query UI, ingress và quyền truy cập

Jaeger Operator cũ có thể đã tạo Ingress hoặc Route dựa trên cấu hình Jaeger CR và annotation riêng của nền tảng. Với mô hình mới, hãy kiểm kê và tạo lại đường truy cập phù hợp: Service nội bộ, Ingress, Gateway API hoặc reverse proxy.

Các việc cần chuyển:

- Hostname và DNS record.
- TLS certificate, CA chain và chính sách gia hạn.
- Authentication/authorization cho UI và Query API.
- NetworkPolicy, allowlist và giới hạn truy cập nội bộ.
- Service port và path routing.
- CORS hoặc proxy header nếu hệ thống đang dùng.
- Dashboard và liên kết nội bộ đến Jaeger UI.

Không công khai Query UI hoặc API ra Internet chỉ vì Service mới đã hoạt động. Query có thể trả dữ liệu nhạy cảm trong span. Nếu dùng reverse proxy, giới hạn truy cập trực tiếp đến cổng Query để người dùng không bỏ qua lớp xác thực.

Sau khi chuyển ingress, kiểm tra cả trình duyệt, REST API và gRPC Query nếu ứng dụng nội bộ sử dụng. Chỉ UI mở được chưa đủ để xác nhận tất cả client truy vấn hoạt động.

## 11. Chuyển tài nguyên, volume và chính sách vận hành

Các trường như requests/limits, node selector, affinity, tolerations, topology spread, security context, priority class và volume mount có thể đã được operator cũ sinh ra từ Jaeger CR. Khi chuyển, kiểm tra từng trường và ánh xạ sang cấu hình OpenTelemetryCollector hoặc tài nguyên Kubernetes riêng.

OpenTelemetryCollector hỗ trợ các trường cho image, mode, replicas, resources, env, volumes và volumeMounts tùy phiên bản CRD. Đọc schema của CRD đã cài để xác nhận trường được hỗ trợ; không chép các trường riêng của Jaeger CR cũ vào spec mới.

Những chính sách cần giữ:

- Resource requests/limits để tránh Pod tranh chấp tài nguyên.
- Readiness/liveness/startup probe phù hợp với startup time và backend.
- PodDisruptionBudget và chiến lược nâng cấp node.
- ServiceAccount và RBAC tối thiểu.
- NetworkPolicy giữa ứng dụng, Collector, Query và storage.
- Secret volume cho CA, chứng thư và cấu hình xác thực.
- Autoscaling dựa trên chỉ số có ý nghĩa; không scale chỉ theo CPU nếu bottleneck là storage.
- Alert cho exporter failures, queue saturation, dropped spans, storage latency và Pod restarts.

Nếu chuyển một Jaeger Agent DaemonSet cũ sang OTel Collector DaemonSet, kiểm tra nodeSelector, tolerations, hostNetwork/hostPort, tài nguyên và quyền truy cập metadata Kubernetes. Không mang nguyên quyền cluster-admin hoặc host access từ cấu hình cũ nếu workload mới không cần.

## 12. Kiểm chứng trước khi cutover

Một lần kiểm chứng phải theo dõi trace từ ứng dụng đến Query:

    Ứng dụng thử nghiệm
        |
        | OTLP
        v
    Service Jaeger v2
        |
        v
    OTLP receiver
        |
        v
    Processor
        |
        v
    jaeger_storage_exporter
        |
        v
    Storage
        |
        v
    jaeger_query
        |
        v
    UI / Query API

Gửi trace kiểm thử với service.name dễ nhận diện, operation ổn định và ít nhất một span con. Ghi trace ID để truy vấn sau khi gửi.

Kiểm tra lần lượt:

1. Ứng dụng kết nối đúng endpoint OTLP và không có lỗi TLS/auth.
2. Receiver nhận span, không báo lỗi decode hoặc handshake.
3. Processor hoạt động, không loại bỏ span ngoài dự kiến.
4. Exporter ghi thành công vào backend.
5. Query đọc đúng backend đó.
6. Trace ID tìm thấy trong Query/UI.
7. Span gốc, span con, parent ID, timestamp, status và resource attributes chính xác.
8. Nếu có hai dịch vụ, chúng cùng trace ID và propagation không bị đứt.
9. Trace vẫn truy vấn được sau thời gian flush/batch; với storage bền vững, kiểm tra sau restart có kiểm soát ở staging.

Không coi Pod Running hoặc log "listening" là bằng chứng đầu cuối. Nếu trace không xuất hiện, xác định chặng đầu tiên thất bại bằng log, metric, Service endpoints và storage health.

## 13. Cutover theo từng nhóm dịch vụ

Sau khi canary vượt qua tiêu chí, chuyển ứng dụng theo từng đợt. Với mỗi đợt, lưu danh sách service, endpoint cũ, endpoint mới, thời điểm thay đổi và người phụ trách.

Một chu kỳ cutover gồm:

1. Chọn nhóm ứng dụng ít rủi ro và xác nhận đã cấu hình exporter OTLP.
2. Thay endpoint sang Jaeger v2 hoặc OTel gateway mới.
3. Restart/rollout ứng dụng theo quy trình của nhóm sở hữu.
4. Gửi request nghiệp vụ và xác nhận trace xuất hiện ở backend mới.
5. Theo dõi export error, dropped spans, queue, CPU, memory và storage.
6. Chỉ chuyển nhóm tiếp theo sau khi nhóm hiện tại ổn định trong khoảng quan sát đã thống nhất.
7. Sau khi tất cả ứng dụng chuyển thành công, giữ hệ thống cũ ở trạng thái sẵn sàng quay lui trong thời gian đã định.

Nếu dùng service mesh hoặc DNS để chuyển endpoint, ghi rõ TTL, route weight và cách khôi phục. Đảm bảo không có ứng dụng nào vẫn gửi đến Service cũ trước khi xóa Jaeger v1.

## 14. Điều kiện dừng và quay lui

Dừng cutover nếu xuất hiện một trong các tình huống:

- Trace không đến được receiver hoặc tỷ lệ mất span vượt ngưỡng đã thống nhất.
- Exporter lỗi kéo dài, queue tăng liên tục hoặc storage từ chối ghi.
- Query không tìm thấy trace đã gửi dù receiver xác nhận nhận dữ liệu.
- Parent/child hoặc trace context bị đứt giữa các dịch vụ.
- CPU, memory, restart hoặc latency vượt SLO.
- TLS, authentication, ingress hoặc NetworkPolicy làm hở endpoint hay chặn nhầm traffic.
- Storage schema/index không tương thích hoặc có nguy cơ ảnh hưởng dữ liệu Jaeger v1.
- Không thể chứng minh dữ liệu cũ còn truy cập được hoặc có backup phục hồi.

Rollback ứng dụng thường là đưa OTLP endpoint về Service Jaeger v1 cũ hoặc khôi phục route/weight trước cutover. Sau đó gửi trace mới qua endpoint cũ và xác minh Query. Không chỉ kiểm tra trace cũ vì dữ liệu đã ghi trước đó vẫn có thể truy vấn được dù đường nhận mới đang lỗi.

Nếu đã thay đổi storage schema hoặc index, rollback binary không tự đảo ngược thay đổi dữ liệu. Thực hiện theo kế hoạch restore đã thử nghiệm; không xóa index mới hoặc chạy migration ngược khi chưa đánh giá tác động.

Giữ Jaeger v1 và storage cũ cho đến khi:

- Tất cả ứng dụng đã chuyển endpoint.
- Trace mới được ghi và truy vấn ổn định trên Jaeger v2.
- Dashboard, alert và quyền truy cập đã được chuyển.
- Không còn client phụ thuộc remote sampling hoặc Query endpoint cũ.
- Thời gian quan sát và yêu cầu retention cho phép dừng hệ thống cũ.

## 15. Gỡ operator cũ và tài nguyên Jaeger v1

Chỉ gỡ operator cũ sau khi xác nhận không còn custom resource Jaeger nào cần nó quản lý và không còn workload production phụ thuộc vào tài nguyên do nó tạo.

Trước khi gỡ:

1. Kiểm tra toàn bộ Jaeger custom resource trong cluster.
2. Kiểm tra Deployment, Service, Ingress, ConfigMap, Secret, PVC và ServiceAccount cũ.
3. Xác nhận endpoint OTLP cũ không còn được ứng dụng sử dụng.
4. Xác nhận Query UI cũ không còn client hoặc dashboard phụ thuộc.
5. Lưu manifest và bằng chứng cần thiết cho kiểm toán/rollback.
6. Xác định CRD cũ có thể xóa hay cần giữ lại trong thời gian lưu trữ.

Không xóa CRD chỉ để dọn cluster khi vẫn còn custom resource hoặc controller cần đọc chúng. Việc xóa CRD có thể xóa toàn bộ đối tượng thuộc loại đó và gây mất khả năng quản lý. Gỡ operator, CRD và workload là các thao tác riêng; thực hiện theo thứ tự đã được phê duyệt.

## 16. Bảng kiểm chuyển đổi

| Hạng mục | Hoàn tất khi |
|---|---|
| Kiểm kê | Đã ghi phiên bản, topology, endpoint, storage, sampling, ingress và phụ thuộc |
| Operator | OpenTelemetry Operator sẵn sàng, CRD và webhook hoạt động |
| Cấu hình | Jaeger v2 config dùng đúng receiver, processor, exporter, extension và pipeline |
| Storage | Backend tương thích, auth/TLS hoạt động, backup/retention được xác nhận |
| Query | jaeger_query đọc đúng backend, UI/API có xác thực và TLS |
| Agent | Đã thay mô hình Jaeger Agent bằng OTLP direct hoặc OTel Collector agent/gateway |
| Sampling | Chính sách được chuyển đúng vị trí và tail sampling định tuyến theo trace |
| Kubernetes | Service, Ingress, resources, volumes, RBAC, PDB và NetworkPolicy được kiểm tra |
| Canary | Trace kiểm thử đầu cuối có thể truy vấn và quan hệ span chính xác |
| Cutover | Ứng dụng được chuyển theo đợt, theo dõi lỗi và có endpoint quay lui |
| Gỡ hệ thống cũ | Không còn workload hoặc client phụ thuộc Jaeger Operator v1 |

## Tài liệu tham khảo

- [Jaeger v2 - Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — các mô hình triển khai Jaeger v2.
- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình theo mô hình OpenTelemetry Collector.
- [Jaeger Operator repository](https://github.com/jaegertracing/jaeger-operator) — trạng thái deprecated của Jaeger Operator cũ và thông tin hỗ trợ Jaeger v1.
- [OpenTelemetry Operator - Kubernetes](https://opentelemetry.io/docs/platforms/kubernetes/operator/) — cài đặt và vận hành OpenTelemetry Operator.
- [OpenTelemetry Operator - Creating an OpenTelemetry Collector](https://github.com/open-telemetry/opentelemetry-operator/blob/main/docs/getting-started/collector.md) — khai báo OpenTelemetryCollector trên Kubernetes.
- [OpenTelemetry Collector - Configuration](https://opentelemetry.io/docs/collector/configuration/) — receiver, processor, exporter, extension và pipeline.
- [OpenTelemetry - Context Propagation](https://opentelemetry.io/docs/concepts/context-propagation/) — truyền trace context giữa các dịch vụ.
- [Kubernetes - Custom Resources](https://kubernetes.io/docs/concepts/extend-kubernetes/api-extension/custom-resources/) — CRD và custom resource.
- [Kubernetes - Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollout và quản lý Deployment.
