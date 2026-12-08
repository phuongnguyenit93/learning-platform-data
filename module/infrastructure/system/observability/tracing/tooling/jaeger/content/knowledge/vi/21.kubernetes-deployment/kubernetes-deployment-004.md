# Phân biệt tài nguyên triển khai v2 với Jaeger Operator dành cho hệ thống cũ

Bài học này thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**: tìm hiểu Jaeger v2 như backend truy vết phân tán, tiếp nhận trace qua OpenTelemetry/OTLP, xử lý pipeline, lưu trữ và truy vấn. Trọng tâm ở đây là nhận diện đúng tài nguyên Kubernetes khi triển khai Jaeger v2, hiểu vì sao manifest của Jaeger Operator cũ không thể dùng nguyên trạng, và chọn cách chuyển đổi phù hợp.

## 1. Vì sao Jaeger v2 có mô hình triển khai khác?

Jaeger v2 được xây dựng trên framework OpenTelemetry Collector. Thay vì coi collector, query và các tiến trình Jaeger v1 là những binary riêng biệt, Jaeger v2 được phân phối dưới dạng một binary/container image thống nhất. Cấu hình YAML quyết định tiến trình đảm nhiệm vai trò nào, receiver nào nhận trace, processor nào xử lý span, exporter nào ghi dữ liệu và extension nào cung cấp chức năng Jaeger như storage hoặc query.

Vì vậy, lớp quản lý Kubernetes cũng thay đổi:

- **Jaeger Operator cũ** quản lý tài nguyên tùy chỉnh **Jaeger** thuộc API group **jaegertracing.io**. Operator này chỉ hỗ trợ Jaeger v1 đã nghỉ hưu.
- **OpenTelemetry Operator** quản lý tài nguyên **OpenTelemetryCollector** thuộc API group **opentelemetry.io**. Có thể cấu hình image Jaeger v2 và đưa pipeline Collector vào tài nguyên này.
- **Jaeger Helm Chart v2** đóng gói các Kubernetes object cần thiết thành một Helm release. Chart cũng dùng cấu hình theo định dạng OpenTelemetry Collector.
- **Manifest Kubernetes thuần** cho phép tự khai báo Deployment, ConfigMap, Service, Secret, Ingress và các tài nguyên liên quan. Đội vận hành tự chịu trách nhiệm cập nhật và đồng bộ chúng.

Jaeger v1 đã hết vòng đời vào ngày 31-12-2025. Repository của Jaeger Operator cũng đã được lưu trữ và đánh dấu deprecated. Khi xây dựng mới, hãy chọn tài nguyên v2; khi vận hành hệ thống cũ, hãy xác định rõ workload đang chạy Jaeger v1 hay v2 trước khi thay đổi operator.

## 2. Phân biệt Operator, CRD, Helm Chart và Kubernetes object

Các khái niệm này thường xuất hiện cùng nhau nhưng có trách nhiệm khác nhau:

- **Kubernetes object** là tài nguyên nền tảng như **Deployment**, **StatefulSet**, **Service**, **ConfigMap**, **Secret**, **Ingress**, **PersistentVolumeClaim** và **ServiceAccount**.
- **CRD (CustomResourceDefinition)** mở rộng Kubernetes API để cụm hiểu một loại tài nguyên tùy chỉnh. CRD chỉ định nghĩa kiểu dữ liệu và schema; nó không tự chạy Jaeger.
- **Operator** là controller theo dõi custom resource rồi tạo hoặc cập nhật các object cần thiết để trạng thái thực tế khớp với khai báo.
- **Helm Chart** là bộ template và giá trị cấu hình dùng để render, cài đặt, nâng cấp và gỡ một nhóm Kubernetes object theo release. Helm không tạo vòng lặp reconcile liên tục như Operator.

Bảng sau cho thấy sự khác nhau ở cấp tài nguyên:

| Thành phần | Jaeger Operator cũ (v1) | Cách triển khai Jaeger v2 |
|---|---|---|
| CRD chính | **jaegertracing.io/v1**, **kind: Jaeger** | **opentelemetry.io/v1beta1**, **kind: OpenTelemetryCollector** khi dùng OpenTelemetry Operator |
| Controller | Jaeger Operator | OpenTelemetry Operator |
| Image | Các thành phần Jaeger v1 | Image thống nhất, ví dụ **jaegertracing/jaeger:2.23.0** |
| Cấu hình | Mô hình cấu hình và biến môi trường của Jaeger v1 | YAML theo định dạng OpenTelemetry Collector |
| Object được quản lý | Các Deployment, Service, Ingress và tài nguyên phụ trợ cho Jaeger v1 | Deployment/Pod/Service cùng cấu hình Collector do OpenTelemetry Operator hoặc Helm Chart tạo |
| Cách nâng cấp | Theo vòng đời của Jaeger Operator và operand v1 | Theo phiên bản image, CRD/Operator hoặc chart version tương ứng |

Tên **OpenTelemetryCollector** không có nghĩa Jaeger đã biến thành một Collector chung không có chức năng Jaeger. Jaeger v2 vẫn cung cấp backend truy vết, storage extension, query API và giao diện Jaeger. OpenTelemetry Operator chỉ đảm nhiệm việc quản lý workload dựa trên Collector API.

### 2.1. Nhận diện hai custom resource

Một tài nguyên kiểu cũ thường có dạng:

~~~yaml
apiVersion: jaegertracing.io/v1
kind: Jaeger
metadata:
  name: simplest
  namespace: observability
~~~

Đây là đối tượng dành cho Jaeger Operator v1. Việc cụm Kubernetes vẫn còn CRD này không chứng minh nó có thể triển khai Jaeger v2.

Với OpenTelemetry Operator, tài nguyên có dạng:

~~~yaml
apiVersion: opentelemetry.io/v1beta1
kind: OpenTelemetryCollector
metadata:
  name: jaeger-v2
  namespace: observability
spec:
  image: jaegertracing/jaeger:2.23.0
  config:
    # Cấu hình OpenTelemetry Collector của Jaeger v2
~~~

Đối tượng mới khai báo image và cấu hình của Collector. OpenTelemetry Operator đọc custom resource rồi tạo các Kubernetes object tương ứng. Hai loại CRD có API group, schema, controller và mô hình cấu hình khác nhau; không thể chỉ đổi **apiVersion** hoặc đổi tag image trong manifest v1 để biến nó thành cấu hình v2.

## 3. Sơ đồ luồng tài nguyên khi chạy Jaeger v2

Khi dùng OpenTelemetry Operator, custom resource là đầu vào để controller tạo workload. Ứng dụng gửi span qua OTLP đến Service của Jaeger v2. Pipeline nhận span, xử lý và ghi dữ liệu vào backend; query extension đọc dữ liệu để phục vụ UI và API.

~~~mermaid
flowchart TD
    CR["OpenTelemetryCollector CR"]
    OP["OpenTelemetry Operator"]
    K8S["Deployment, Pod và Service"]
    SDK["Ứng dụng / OpenTelemetry SDK"]
    OTLP["Service OTLP"]
    PIPE["Jaeger v2: receiver -> processor -> exporter"]
    STORE[("Trace storage")]
    UI["Jaeger Query extension"]
    UI_SERVICE["Service UI"]
    BROWSER["Trình duyệt / Query client"]

    CR --> OP
    OP --> K8S
    SDK -->|"OTLP gRPC 4317 hoặc HTTP 4318"| OTLP
    OTLP --> K8S
    K8S --> PIPE
    PIPE --> STORE
    K8S --> UI
    UI --> STORE
    BROWSER -->|"HTTP 16686"| UI_SERVICE
    UI_SERVICE --> K8S
~~~

Nếu dùng Helm, luồng quản lý bắt đầu từ chart và file values:

~~~mermaid
flowchart TD
    VALUES["values.yaml"]
    HELM["Helm release"]
    OBJECTS["Deployment, Service, ConfigMap, Ingress..."]
    POD["Jaeger v2 Pod"]
    VALUES --> HELM
    HELM --> OBJECTS
    OBJECTS --> POD
~~~

Cả hai cách đều tạo Kubernetes object để chạy Jaeger v2. Khác biệt nằm ở cơ chế quản lý cấu hình và vòng đời: OpenTelemetry Operator reconcile một custom resource; Helm render và quản lý object theo release.

## 4. Triển khai Jaeger v2 bằng OpenTelemetry Operator

Đây là cách phù hợp khi nền tảng đã dùng OpenTelemetry Operator để quản lý Collector hoặc muốn quản lý cấu hình Collector bằng Kubernetes custom resource.

### 4.1. Chuẩn bị cụm

OpenTelemetry Operator cần **cert-manager** để cung cấp chứng chỉ cho webhook. Cài đặt và xác minh **cert-manager** trước, sau đó cài OpenTelemetry Operator theo hướng dẫn chính thức. Chờ các Pod của cả hai thành phần ở trạng thái Ready và xác nhận CRD đã được đăng ký:

~~~bash
kubectl get pods -n cert-manager
kubectl get pods -n opentelemetry-operator-system
kubectl get crd opentelemetrycollectors.opentelemetry.io
~~~

Nếu CRD chưa tồn tại, Kubernetes chưa thể nhận **kind: OpenTelemetryCollector**. Không áp dụng manifest Jaeger v2 cho đến khi Operator và CRD sẵn sàng.

### 4.2. Khai báo một Jaeger v2 đơn giản

Ví dụ dưới đây dùng image Jaeger v2.23.0, nhận OTLP qua gRPC và HTTP, đồng thời bật UI. Backend **memory** giúp thử nghiệm nhanh nhưng chỉ giữ trace trong bộ nhớ của tiến trình; dữ liệu sẽ mất khi Pod khởi động lại hoặc bị thay thế.

Lưu nội dung sau thành **jaeger-v2-collector.yaml**:

~~~yaml
apiVersion: opentelemetry.io/v1beta1
kind: OpenTelemetryCollector
metadata:
  name: jaeger-v2
  namespace: observability
spec:
  image: jaegertracing/jaeger:2.23.0
  ports:
    - name: otlp-grpc
      port: 4317
    - name: otlp-http
      port: 4318
    - name: jaeger-ui
      port: 16686
  config:
    service:
      extensions: [jaeger_storage, jaeger_query]
      pipelines:
        traces:
          receivers: [otlp]
          exporters: [jaeger_storage_exporter]

    extensions:
      jaeger_query:
        storage:
          traces: memstore
      jaeger_storage:
        backends:
          memstore:
            memory:
              max_traces: 100000

    receivers:
      otlp:
        protocols:
          grpc:
            endpoint: 0.0.0.0:4317
          http:
            endpoint: 0.0.0.0:4318

    exporters:
      jaeger_storage_exporter:
        trace_storage: memstore
~~~

Trong cấu hình này:

- **spec.image** chọn Jaeger v2. Việc pin phiên bản giúp lần triển khai sau không âm thầm chuyển sang một image mới.
- **spec.ports** khai báo các cổng mà Operator cần đưa ra Service. Khai báo cổng trong config của tiến trình và khai báo cổng cho Kubernetes Service là hai việc liên quan nhưng khác nhau.
- **receivers.otlp** mở OTLP gRPC tại **4317** và OTLP HTTP tại **4318**. Endpoint **0.0.0.0** cho phép tiến trình nhận kết nối qua interface của Pod.
- **service.pipelines.traces** nối receiver với exporter. Có thể thêm processor như **batch** khi đã cấu hình và kiểm thử phù hợp.
- **jaeger_storage** khai báo backend lưu trace; **jaeger_storage_exporter** ghi span vào backend đó.
- **jaeger_query** tham chiếu cùng tên backend để UI và Query API đọc trace.

Tạo namespace nếu chưa có, sau đó áp dụng manifest:

~~~bash
kubectl create namespace observability --dry-run=client -o yaml | kubectl apply -f -
kubectl apply -f jaeger-v2-collector.yaml
kubectl get opentelemetrycollector,pods,services -n observability
kubectl describe opentelemetrycollector jaeger-v2 -n observability
~~~

Tên Deployment và Service được Operator sinh ra từ custom resource. Kiểm tra object thực tế bằng **kubectl get deployments,services -n observability** trước khi dùng tên đó trong các lệnh tiếp theo. Ví dụ, nếu Service được sinh ra là **jaeger-v2-collector**, có thể mở UI bằng port-forward:

~~~bash
kubectl port-forward -n observability service/jaeger-v2-collector 16686:16686
~~~

Mở **http://localhost:16686**. Các workload trong cùng cụm có thể gửi OTLP đến Service DNS tương ứng trên cổng **4317** hoặc **4318**. Hãy lấy tên Service thực tế từ cụm thay vì giả định tên được sinh ra luôn giống nhau ở mọi phiên bản Operator.

Kiểm tra log của Deployment do Operator tạo nếu Pod không Ready hoặc không nhận trace:

~~~bash
kubectl get deployments,pods,services -n observability
kubectl logs -n observability deployment/<ten-deployment>
kubectl describe pod -n observability <ten-pod>
~~~

### 4.3. Khi chuyển sang lưu trữ bền vững

Không dùng memory backend làm nơi lưu trace production. Cấu hình production cần một backend lưu trữ được Jaeger v2 hỗ trợ, thông tin kết nối đến backend, Secret chứa thông tin xác thực và chính sách mạng/TLS phù hợp.

Khi thay memory backend bằng một backend thực, cần giữ nhất quán ba điểm:

1. **jaeger_storage.backends** khai báo backend và cấu hình kết nối.
2. **jaeger_storage_exporter.trace_storage** tham chiếu đúng tên backend cần ghi.
3. **jaeger_query.storage.traces** tham chiếu đúng backend mà Query API sẽ đọc.

Ví dụ, nếu backend được đặt tên **primary**, exporter và query đều phải tham chiếu **primary**. Cấu hình sai tên có thể khiến tiến trình không khởi động hoặc ghi và đọc từ hai backend khác nhau. Tách thông tin nhạy cảm ra Kubernetes Secret; không commit mật khẩu thật vào manifest hoặc values file.

## 5. Triển khai Jaeger v2 bằng Helm Chart

Helm Chart phù hợp khi đội vận hành muốn quản lý Jaeger như một release, lưu cấu hình trong **values.yaml** và dùng quy trình Helm để cài đặt hoặc nâng cấp. Tài liệu Jaeger 2.23 liệt kê Helm Chart là một phương thức triển khai Kubernetes được hỗ trợ.

Có thể thêm repository và xem các phiên bản chart hiện có:

~~~bash
helm repo add jaegertracing https://jaegertracing.github.io/helm-charts
helm repo update
helm search repo jaegertracing/jaeger --versions
helm show values jaegertracing/jaeger --version <chart-version>
~~~

Sau khi chọn chart version tương thích với Jaeger image và Kubernetes cluster, cài đặt hoặc nâng cấp release:

~~~bash
helm upgrade --install jaeger jaegertracing/jaeger --namespace observability --create-namespace --version <chart-version> --values values.yaml
~~~

Các điểm cần hiểu trước khi dùng chart:

- Chart Jaeger v2 hiện dùng mô hình All-in-One dựa trên OpenTelemetry Collector. Một Deployment có thể cung cấp các chức năng collector, query và ingester theo cấu hình.
- Cấu hình Collector được truyền qua các giá trị chart, trong đó **userconfig** dùng cú pháp YAML của OpenTelemetry Collector.
- Cấu hình mặc định dùng memory storage, phù hợp cho thử nghiệm. Chart không tự tạo cụm Elasticsearch, OpenSearch hoặc Cassandra cho hệ thống production; backend lưu trữ cần được cung cấp và cấu hình riêng.
- Chart README hiện cảnh báo chart đang được phát triển và có thể có thay đổi gây mất tương thích giữa các minor version. Hãy pin chart version, xem **helm show values** và đọc ghi chú phát hành trước khi nâng cấp.

Ví dụ trên chỉ cài chart; nó chưa tạo backend lưu trữ bền vững, chưa cấu hình bảo mật cho UI và chưa quyết định Ingress/Gateway cho môi trường thật. Các quyết định đó phải được thể hiện trong values và được kiểm tra sau khi render/cài đặt.

## 6. Khi nào dùng manifest Kubernetes thuần?

Có thể chạy Jaeger v2 mà không cài Operator hoặc Helm Chart. Cách này dùng các object Kubernetes quen thuộc:

- **ConfigMap** lưu file cấu hình Jaeger v2.
- **Deployment** chạy image **jaegertracing/jaeger:<version>** và mount file cấu hình vào container.
- Tham số container truyền đường dẫn cấu hình bằng **--config**, ví dụ **--config /etc/jaeger/config.yaml**.
- **Service** mở các cổng OTLP và Query UI.
- **Secret** lưu thông tin xác thực backend.
- **Ingress** hoặc Gateway API công bố UI qua HTTPS theo chính sách của nền tảng.

Cách triển khai thuần phù hợp khi tổ chức đã có bộ template và controller nội bộ, hoặc cần kiểm soát từng object. Đổi lại, đội vận hành phải tự cập nhật Deployment khi cấu hình thay đổi, giữ Service đồng bộ với cổng của container, thiết lập probes, rollout, rollback, RBAC và tài nguyên lưu trữ.

Dù dùng Operator, Helm hay manifest thuần, Jaeger v2 vẫn cần file YAML cấu hình theo định dạng OpenTelemetry Collector khi chạy ở vai trò cần cấu hình riêng. Jaeger v2 không nhận các biến môi trường theo cùng cách Jaeger v1 từng sử dụng; có thể tham chiếu biến môi trường bên trong file YAML theo cú pháp cấu hình của Collector.

## 7. Quy trình chuyển hệ thống từ Jaeger Operator v1 sang v2

Chuyển đổi là công việc thay mô hình tài nguyên và cấu hình. Không nên coi đây là thao tác đổi image tag. Có thể thực hiện theo các bước sau:

1. **Kiểm kê tài nguyên cũ.** Liệt kê custom resource, namespace, Deployment, Service, Ingress, ConfigMap, Secret, PVC, image tag, biến môi trường, sampling, endpoint OTLP/Jaeger và backend đang dùng. Lệnh sau giúp tìm CR Jaeger v1:

   ~~~bash
   kubectl get jaegers.jaegertracing.io -A
   ~~~

2. **Ghi nhận yêu cầu lưu trữ và truy vấn.** Xác định backend, retention, dung lượng, xác thực, TLS, archive, quyền truy cập UI và yêu cầu khôi phục. Không giả định dữ liệu hoặc schema do hệ thống v1 tạo ra tự động tương thích với mọi cấu hình v2; kiểm tra hướng dẫn nâng cấp của backend và Jaeger trước khi dùng lại kho dữ liệu.

3. **Chọn cơ chế triển khai v2.** Dùng OpenTelemetry Operator nếu muốn quản lý Collector CRD; dùng Helm nếu muốn quản lý release; dùng manifest thuần nếu nền tảng có quy trình quản trị object riêng. Cài các CRD/controller cần thiết trước khi áp dụng custom resource.

4. **Chuyển cấu hình.** Đưa receiver, processor, exporter, connector và extension vào file YAML theo định dạng OpenTelemetry Collector. Cấu hình OTLP rõ ràng, khai báo **jaeger_storage**, **jaeger_storage_exporter** và **jaeger_query** khi cần ghi và truy vấn trace. Chuyển các biến môi trường v1 thành trường cấu hình tương ứng hoặc tham chiếu biến môi trường từ YAML theo cú pháp được hỗ trợ.

5. **Dựng v2 song song.** Dùng namespace hoặc tên Service riêng để tránh ghi đè tài nguyên v1. Đặt CPU, memory, replica, probes, giới hạn lưu trữ, network policy, Secret và chính sách truy cập UI. Đảm bảo Service thực sự mở các cổng được ứng dụng sử dụng.

6. **Kiểm chứng bằng trace thử.** Gửi request qua các dịch vụ đại diện, rồi kiểm tra trace có đủ span, đúng **service.name**, parent/child relationship và timestamp. Kiểm tra sampling ở SDK/Collector, log lỗi exporter, dữ liệu trong storage, UI, metrics và hành vi khi Pod restart.

7. **Chuyển endpoint ứng dụng.** Cập nhật OTLP endpoint của SDK hoặc OpenTelemetry Collector trung gian sang Service v2. Có thể chuyển theo từng workload để giới hạn phạm vi ảnh hưởng. Theo dõi tỷ lệ span nhận được và lỗi export trong giai đoạn chuyển tiếp.

8. **Thu hồi hệ thống cũ sau khi xác nhận.** Chỉ gỡ Jaeger v1 Operator và các CR cũ khi không còn workload phụ thuộc, yêu cầu lưu giữ dữ liệu đã được đáp ứng và kế hoạch rollback đã kết thúc. Không xóa CRD cũ khi vẫn còn custom resource cần quản lý hoặc cần dùng để đối chiếu.

## 8. Chẩn đoán các lỗi thường gặp

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| **no matches for kind OpenTelemetryCollector** | CRD chưa được cài hoặc Operator chưa sẵn sàng | Kiểm tra **kubectl get crd opentelemetrycollectors.opentelemetry.io** và trạng thái Operator |
| Webhook lỗi hoặc chứng chỉ không sẵn sàng | Thiếu **cert-manager** hoặc thành phần chưa Ready | Kiểm tra Pod và event trong namespace **cert-manager** và **opentelemetry-operator-system** |
| Pod Jaeger v2 không khởi động | YAML sai cấu trúc, khai báo component không tồn tại hoặc tham chiếu backend sai | Dùng **kubectl describe pod** và đọc log container |
| Ứng dụng không gửi được OTLP | Service chưa mở **4317**/**4318**, endpoint bind sai hoặc DNS sai | Kiểm tra **ports** trong CR, Service, EndpointSlice và cấu hình endpoint phía SDK |
| UI không truy cập được | Chưa mở **16686**, Service selector không khớp Pod hoặc Ingress/Gateway sai | Kiểm tra Service, EndpointSlice, port-forward và cấu hình route |
| Trace biến mất sau khi Pod khởi động lại | Đang dùng memory storage | Chuyển sang backend bền vững và xác minh exporter/query cùng tham chiếu backend đó |
| Trace thiếu span hoặc không nối thành một trace | Sampling ở SDK, lỗi truyền OTLP, processor hoặc exporter | Kiểm tra sampling policy, log receiver/exporter và trace thử ở từng chặng |

Một lỗi dễ nhầm là khai báo receiver trong file cấu hình nhưng quên công bố cổng tương ứng qua **spec.ports** hoặc Kubernetes Service. Khi đó tiến trình có thể lắng nghe trong Pod nhưng ứng dụng ở Pod khác không thể kết nối qua Service.

## 9. Chọn phương án triển khai

| Nhu cầu | Phương án nên cân nhắc | Điểm cần quản lý |
|---|---|---|
| Muốn quản lý Collector bằng CRD và có controller reconcile | OpenTelemetry Operator + **OpenTelemetryCollector** | **cert-manager**, CRD, image, config và Service ports |
| Muốn cài/nâng cấp Jaeger như một release | Jaeger Helm Chart v2 | Chart version, **values.yaml**, backend ngoài, Ingress/Gateway |
| Có nền tảng Kubernetes nội bộ quản lý manifest | Deployment + ConfigMap + Service + Secret | Rollout, probes, config mount, RBAC và rollback |
| Đang vận hành Jaeger v1 bằng **kind: Jaeger** | Lập kế hoạch chuyển sang một phương án v2 | Kiểm kê CR, storage, cấu hình, endpoint ứng dụng và thời điểm dừng Operator cũ |

Không chọn Jaeger Operator v1 cho một triển khai Jaeger v2 mới. Nếu cụm vẫn có **jaegertracing.io/v1**, hãy coi đó là dấu vết của hệ thống v1 cho đến khi xác minh được controller và workload đang quản lý nó.

## 10. Checklist trước khi đưa Jaeger v2 vào production

- [ ] Image Jaeger v2 và chart/Operator version được pin rõ ràng.
- [ ] Đúng CRD được dùng: **OpenTelemetryCollector** khi chạy qua OpenTelemetry Operator.
- [ ] **cert-manager** và OpenTelemetry Operator đã Ready nếu chọn phương án Operator.
- [ ] File config có receiver, pipeline, exporter, storage extension và query extension phù hợp.
- [ ] OTLP gRPC/HTTP và Query UI được khai báo trong Service.
- [ ] Backend production có dung lượng, retention, xác thực, TLS, backup và quyền truy cập phù hợp.
- [ ] Sampling policy được kiểm tra ở phía SDK và pipeline.
- [ ] UI/API được bảo vệ bằng Ingress/Gateway, TLS và cơ chế xác thực của nền tảng.
- [ ] Đã gửi trace thử, kiểm tra span, quan hệ dịch vụ, log, metrics và dữ liệu sau khi Pod restart.
- [ ] Có kế hoạch chuyển endpoint, rollback và thời điểm thu hồi Jaeger v1 Operator.

## Tài liệu tham khảo

- [Jaeger 2.23 — Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/)
- [Jaeger 2.23 — Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger 2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger — Download và vòng đời Jaeger v1](https://www.jaegertracing.io/download/)
- [Jaeger Operator — Repository đã deprecated, chỉ hỗ trợ Jaeger v1](https://github.com/jaegertracing/jaeger-operator)
- [OpenTelemetry Operator — Kubernetes Operator for OpenTelemetry Collector](https://github.com/open-telemetry/opentelemetry-operator)
- [Jaeger Helm Chart v2](https://github.com/jaegertracing/helm-charts/tree/main/charts/jaeger)
