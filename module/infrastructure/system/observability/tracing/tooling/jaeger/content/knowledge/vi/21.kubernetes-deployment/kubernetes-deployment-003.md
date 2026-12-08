# Quản lý Jaeger v2 bằng OpenTelemetry Operator

Jaeger v2 là backend truy vết phân tán được xây dựng trên nền OpenTelemetry Collector. Vì vậy, trên Kubernetes, cách triển khai phù hợp là khai báo một tài nguyên **OpenTelemetryCollector** và để **OpenTelemetry Operator** quản lý vòng đời workload Jaeger. Cấu hình Jaeger v2 dùng cùng mô hình receiver, processor, exporter và extension của OpenTelemetry Collector; các extension riêng của Jaeger đảm nhiệm lưu trữ trace và cung cấp API/UI truy vấn.

Bài này hướng dẫn triển khai một Jaeger v2 all-in-one để học tập, gửi trace bằng OTLP, mở giao diện truy vấn và chuyển cấu hình sang mô hình lưu trữ bền vững khi đưa vào môi trường thật.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Giải thích vai trò của OpenTelemetry Operator và tài nguyên OpenTelemetryCollector khi vận hành Jaeger v2.
- Tạo một Jaeger v2 nhận trace qua OTLP/gRPC hoặc OTLP/HTTP.
- Hiểu cách receiver, processor, jaeger_storage_exporter, jaeger_storage và jaeger_query phối hợp.
- Kiểm tra Deployment, Service, Pod, log và trạng thái reconcile trên Kubernetes.
- Nhận biết giới hạn của bộ nhớ trong và các yêu cầu khi chuyển sang lưu trữ production.

## 1. Vì sao Jaeger v2 dùng OpenTelemetry Operator?

Jaeger v2 được xây dựng trên OpenTelemetry Collector. Một tiến trình Jaeger có thể đảm nhiệm một hoặc nhiều vai trò như collector nhận trace, query phục vụ API/UI, ingester đọc dữ liệu từ Kafka hoặc all-in-one kết hợp collector và query. Cấu hình của Jaeger v2 là YAML theo định dạng OpenTelemetry Collector.

OpenTelemetry Operator là thành phần điều khiển trong Kubernetes. Operator theo dõi tài nguyên OpenTelemetryCollector, sau đó tạo và cập nhật các tài nguyên cần thiết để chạy Collector. Khi trường image, số replica hoặc config thay đổi, Operator reconcile trạng thái thực tế theo khai báo trong tài nguyên đó.

Khi dùng image Jaeger v2, chính tiến trình Jaeger chạy trong Pod. OpenTelemetry Operator chịu trách nhiệm quản lý workload Kubernetes; Operator không tự thay thế Jaeger storage, không tự cấp một cụm cơ sở dữ liệu và cũng không quyết định chính sách lấy mẫu của ứng dụng.

Cần phân biệt hai Operator:

- **Jaeger Operator cũ** được đánh dấu deprecated và chỉ hỗ trợ Jaeger v1 đã nghỉ hưu.
- **OpenTelemetry Operator** quản lý Jaeger v2 thông qua tài nguyên OpenTelemetryCollector.

Vì vậy, khi triển khai Jaeger v2, hãy dùng tài liệu và CRD của OpenTelemetry Operator. Không áp dụng CRD Jaeger v1 như Jaeger custom resource cho một image Jaeger v2.

## 2. Kiến trúc và luồng dữ liệu

Một cấu hình all-in-one đơn giản có luồng xử lý như sau:

    Ứng dụng đã instrument
        |
        | OTLP/gRPC :4317 hoặc OTLP/HTTP :4318
        v
    Kubernetes Service
        |
        v
    Jaeger v2 - OTLP receiver
        |
        v
    Processor (memory_limiter, batch)
        |
        v
    jaeger_storage_exporter
        |
        v
    jaeger_storage backend
        |
        v
    jaeger_query
        |
        | HTTP :16686 / gRPC :16685
        v
    Jaeger UI và Query API

OpenTelemetry Operator theo dõi OpenTelemetryCollector custom resource và reconcile Deployment, Service cùng cấu hình tương ứng. Ứng dụng gửi span đến Service của Jaeger; Jaeger ghi span vào backend được khai báo. Extension jaeger_query đọc cùng backend để trả kết quả cho giao diện và API.

| Thành phần | Vai trò |
|---|---|
| OpenTelemetry Operator | Theo dõi custom resource và quản lý workload Collector trên Kubernetes |
| OpenTelemetryCollector | Khai báo image, chế độ chạy, cổng bổ sung và cấu hình Jaeger |
| OTLP receiver | Nhận span qua gRPC hoặc HTTP |
| Processor | Giới hạn bộ nhớ và gom span thành batch trước khi ghi |
| jaeger_storage | Khai báo các backend lưu trace và metrics |
| jaeger_storage_exporter | Ghi span vào backend trace đã đăng ký |
| jaeger_query | Cung cấp Query API và giao diện Jaeger UI |
| Storage backend | Lưu dữ liệu để truy vấn; backend memory chỉ phù hợp demo |

Các cổng thường gặp:

| Cổng | Giao thức | Mục đích |
|---|---|---|
| 4317 | gRPC | Nhận OTLP |
| 4318 | HTTP | Nhận OTLP |
| 16686 | HTTP | Jaeger UI và Query API |
| 16685 | gRPC | Jaeger Query API |

Service do Operator tạo thường công bố các cổng receiver được khai báo trong config. Cổng UI là cổng của extension jaeger_query; có thể khai báo tường minh trong trường ports của custom resource và kiểm tra Service sau khi reconcile.

## 3. Chuẩn bị Kubernetes và cài OpenTelemetry Operator

Trước khi triển khai, cần có:

- Kubernetes cluster và quyền tạo namespace, CRD, Deployment, Service, Secret và các tài nguyên liên quan.
- Phiên bản OpenTelemetry Operator tương thích với phiên bản Kubernetes đang chạy.
- Chứng chỉ cho admission webhook theo yêu cầu của phương thức cài đặt Operator. Một số cách cài đặt yêu cầu cài cert-manager trước.
- Một namespace riêng cho observability.
- Một backend lưu trữ được Jaeger v2 hỗ trợ nếu cần giữ trace qua lần khởi động lại Pod.

Tạo namespace:

    kubectl create namespace observability

Cài OpenTelemetry Operator theo hướng dẫn của release đã chọn. Ví dụ dưới đây dùng manifest release mới nhất để minh họa trong môi trường thử nghiệm:

    kubectl apply -f https://github.com/open-telemetry/opentelemetry-operator/releases/latest/download/opentelemetry-operator.yaml

Trong môi trường production, hãy thay đường dẫn latest bằng manifest của một phiên bản Operator đã được kiểm thử và cố định phiên bản đó trong quy trình triển khai. Cài các thành phần cấp chứng chỉ webhook nếu release hoặc phương thức cài đặt yêu cầu.

Kiểm tra Operator và CRD:

    kubectl get pods -n opentelemetry-operator-system
    kubectl get crd opentelemetrycollectors.opentelemetry.io

Chỉ tạo Jaeger instance sau khi Pod của Operator đã sẵn sàng và CRD OpenTelemetryCollector đã được đăng ký.

## 4. Tạo Jaeger v2 all-in-one

Tạo file jaeger-v2.yaml với nội dung sau. Thay giá trị image bằng tag Jaeger v2 cụ thể đã được kiểm thử trong môi trường của bạn. Không dùng tag latest cho một triển khai cần tái lập hoặc rollback.

    apiVersion: opentelemetry.io/v1beta1
    kind: OpenTelemetryCollector
    metadata:
      name: jaeger-v2
      namespace: observability
    spec:
      mode: deployment
      replicas: 1
      image: jaegertracing/jaeger:<jaeger-v2-version>
      ports:
        - name: jaeger
          port: 16686
      config:
        extensions:
          jaeger_storage:
            backends:
              memstore:
                memory:
                  max_traces: 100000
          jaeger_query:
            storage:
              traces: memstore
            http:
              endpoint: 0.0.0.0:16686
            grpc:
              endpoint: 0.0.0.0:16685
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

Trong manifest:

- **image** chọn binary Jaeger v2. Image phải chứa các component được khai báo trong config.
- **mode: deployment** yêu cầu Operator quản lý workload dưới dạng Deployment.
- **replicas: 1** phù hợp với ví dụ học tập. Không tăng replica cho cấu hình memory backend với kỳ vọng các Pod sẽ chia sẻ cùng dữ liệu.
- **ports** khai báo thêm cổng HTTP 16686 cho Jaeger UI. Các cổng OTLP được tạo từ receiver trong cấu hình; hãy xác nhận chúng trong Service thực tế.
- **jaeger_storage.backends.memstore** đăng ký backend tên memstore dùng bộ nhớ trong và giới hạn số trace giữ lại.
- **jaeger_query.storage.traces** trỏ phần truy vấn đến đúng backend memstore.
- **jaeger_storage_exporter.trace_storage** trỏ phần ghi trace đến cùng backend memstore.
- **memory_limiter** giúp hạn chế áp lực bộ nhớ; **batch** gom span trước khi ghi.
- **service.pipelines.traces** nối receiver, processor và exporter thành pipeline xử lý trace.

Ba tên backend trong cấu hình phải nhất quán: tên được đăng ký dưới jaeger_storage.backends, tên được tham chiếu bởi jaeger_query.storage.traces và tên được dùng bởi jaeger_storage_exporter.trace_storage. Nếu đổi tên backend, phải cập nhật tất cả các tham chiếu liên quan.

Áp dụng tài nguyên:

    kubectl apply -f jaeger-v2.yaml

Operator sẽ đọc custom resource và tạo workload. Tên Deployment và Service thường có hậu tố collector; hãy lấy tên thực tế từ cluster thay vì giả định chúng luôn giống nhau.

## 5. Kiểm tra trạng thái và mở Jaeger UI

Kiểm tra custom resource:

    kubectl get opentelemetrycollector -n observability
    kubectl describe opentelemetrycollector jaeger-v2 -n observability

Kiểm tra Deployment, Pod và Service được tạo:

    kubectl get deployments,pods,services -n observability

Nếu cần xem log, dùng tên Deployment được trả về ở bước trước. Với tên được tạo theo quy ước mặc định, lệnh thường có dạng:

    kubectl logs deployment/jaeger-v2-collector -n observability

Có thể mở giao diện bằng port-forward. Nếu Service thực tế có tên jaeger-v2-collector:

    kubectl port-forward -n observability service/jaeger-v2-collector 16686:16686

Mở http://localhost:16686 trong trình duyệt. Nếu Service có tên khác, thay bằng tên được hiển thị từ kubectl get services.

Để xác nhận luồng nhận trace, hãy gửi một request đến ứng dụng đã instrument, sau đó tìm service tương ứng trong Jaeger UI. Nếu chưa thấy dữ liệu, kiểm tra endpoint OTLP của ứng dụng, cổng Service, receiver và pipeline traces trước khi kết luận storage có lỗi.

## 6. Cấu hình ứng dụng gửi trace qua OTLP

Ứng dụng trong cùng cluster có thể dùng DNS của Service Jaeger. Với OTLP/HTTP:

    OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2-collector.observability.svc.cluster.local:4318
    OTEL_EXPORTER_OTLP_PROTOCOL=http/protobuf

Với OTLP/gRPC:

    OTEL_EXPORTER_OTLP_ENDPOINT=http://jaeger-v2-collector.observability.svc.cluster.local:4317
    OTEL_EXPORTER_OTLP_PROTOCOL=grpc

Tên Service ở ví dụ cần khớp với Service thực tế. Ứng dụng phải có OpenTelemetry SDK và exporter tương ứng; chỉ đặt biến môi trường không tự instrument mã nguồn. Khi dùng namespace khác hoặc Service khác tên, cập nhật hostname cho phù hợp.

Trong production, cấu hình TLS và xác thực cho đường truyền telemetry khi dữ liệu đi qua ranh giới mạng tin cậy. Giới hạn quyền truy cập vào cổng OTLP bằng NetworkPolicy hoặc cơ chế kiểm soát mạng tương đương.

## 7. Chuyển từ memory backend sang lưu trữ bền vững

Backend memory lưu trace trong RAM của tiến trình. Dữ liệu có thể mất khi Pod khởi động lại, bị thay thế hoặc bị xóa; mỗi replica cũng có vùng nhớ riêng. Vì vậy, cấu hình mẫu ở trên chỉ dành cho lab, demo hoặc kiểm tra nhanh.

Đối với production:

1. Chọn backend lưu trữ được phiên bản Jaeger v2 đang dùng hỗ trợ, triển khai và vận hành backend đó độc lập.
2. Khai báo backend trong jaeger_storage.backends bằng đúng schema của loại storage và phiên bản Jaeger.
3. Cấu hình jaeger_query.storage.traces trỏ đến backend trace đó.
4. Cấu hình jaeger_storage_exporter.trace_storage trỏ đến cùng backend.
5. Lưu thông tin xác thực trong Kubernetes Secret hoặc cơ chế quản lý secret của nền tảng; tránh ghi mật khẩu trực tiếp vào manifest.
6. Thiết lập retention, dung lượng, backup, TLS, quyền truy cập và cảnh báo cho storage.

Jaeger v2 dùng extension jaeger_storage để chia sẻ cấu hình backend giữa thành phần ghi và thành phần truy vấn. Do đó, chỉ đổi exporter sang một đích mới là chưa đủ; Query cũng phải đọc đúng backend đó. Nếu bật các chức năng cần truy vấn metrics, hãy cấu hình metric backend và tham chiếu tương ứng theo tài liệu của phiên bản Jaeger đang triển khai.

## 8. Vận hành, cập nhật và mở rộng

**Custom resource là nguồn cấu hình chính.** Khi muốn đổi image, số replica, receiver, processor, exporter hoặc storage, hãy cập nhật manifest OpenTelemetryCollector rồi áp dụng lại. Operator sẽ reconcile các tài nguyên do nó quản lý. Không chỉnh sửa trực tiếp Deployment hoặc ConfigMap được sinh ra vì thay đổi thủ công có thể bị lần reconcile tiếp theo ghi đè.

Một quy trình cập nhật an toàn gồm:

1. Cố định phiên bản image Jaeger và OpenTelemetry Operator.
2. Kiểm tra cấu hình với phiên bản image mới trong môi trường thử nghiệm.
3. Cập nhật manifest OpenTelemetryCollector trong Git hoặc hệ thống GitOps.
4. Áp dụng thay đổi và theo dõi Pod, log, sự kiện cùng trạng thái rollout.
5. Kiểm tra gửi trace và truy vấn trace sau khi cập nhật.
6. Nếu có lỗi, khôi phục manifest và image tag đã biết hoạt động.

Khi mở rộng, hãy phân biệt khả năng scale của tiến trình với khả năng chia sẻ dữ liệu. Có thể tăng năng lực nhận trace bằng nhiều Collector khi storage hỗ trợ truy cập đồng thời. Tuy nhiên, nhiều Jaeger all-in-one dùng memory backend sẽ tạo ra nhiều kho dữ liệu riêng biệt; truy vấn ở một Pod không tự nhìn thấy trace ở Pod khác. Muốn scale query hoặc collector, cần thiết kế storage dùng chung và topology phù hợp.

Với hệ thống có lưu lượng lớn, có thể tách vai trò collector và query thành các workload riêng, hoặc đặt các OpenTelemetry Collector làm agent/gateway phía trước Jaeger. Nếu dùng tail sampling phân tán, cần định tuyến các span thuộc cùng một trace đến cùng điểm ra quyết định; cân bằng tải ngẫu nhiên từng span có thể làm chính sách lấy mẫu thiếu dữ liệu.

## 9. Bảo mật và độ tin cậy

- Giữ Service OTLP và Jaeger UI ở phạm vi mạng nội bộ nếu không có yêu cầu truy cập bên ngoài.
- Không công khai cổng 16686 trực tiếp ra Internet. Nếu cần truy cập từ xa, đặt ingress hoặc proxy có TLS và xác thực.
- Dùng NetworkPolicy để giới hạn workload nào được gửi trace và workload nào được truy vấn.
- Dùng Secret để cấp thông tin đăng nhập storage; cấp quyền RBAC tối thiểu cho ServiceAccount.
- Cố định image tag hoặc digest và cập nhật theo quy trình kiểm soát phiên bản.
- Đặt resource requests/limits cho Pod, theo dõi CPU, memory, tốc độ nhận span, lỗi exporter và độ trễ ghi storage.
- Đặt giới hạn retention và dung lượng ở backend. Batch và memory_limiter không thay thế chính sách retention.
- Với yêu cầu không mất dữ liệu, xem xét cấu hình queue/retry và chế độ xác nhận ghi của exporter theo tài liệu Jaeger v2. Một queue có thể xác nhận span khi mới đưa vào hàng đợi; điều đó không nhất thiết đồng nghĩa span đã được storage ghi bền vững.

## 10. Chẩn đoán sự cố thường gặp

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Custom resource tồn tại nhưng không có Pod | Operator chưa sẵn sàng, CRD/webhook lỗi hoặc reconcile thất bại | Kiểm tra Pod và log Operator, sự kiện namespace, trạng thái custom resource |
| Pod ở trạng thái ImagePullBackOff | Sai tag image, registry không truy cập được hoặc thiếu quyền kéo image | Kiểm tra image trong custom resource, Pod events và quyền registry |
| Pod CrashLoopBackOff | Config sai schema, image thiếu component hoặc backend không kết nối được | Xem log container, đối chiếu config với đúng phiên bản Jaeger |
| Ứng dụng không gửi được trace | Sai DNS Service, sai cổng, sai protocol hoặc NetworkPolicy chặn | Kiểm tra Service endpoints, cấu hình OTLP và kết nối từ Pod ứng dụng |
| Pod nhận trace nhưng UI trống | Pipeline chưa nối exporter, backend ghi lỗi hoặc Query đọc backend khác | Kiểm tra pipeline traces, log exporter, tên backend trong cả ba vị trí |
| Không mở được UI | Service chưa công bố 16686 hoặc jaeger_query bind sai địa chỉ | Kiểm tra config HTTP endpoint, Service ports và port-forward |
| Trace biến mất sau khi Pod restart | Đang dùng memory backend | Chuyển sang storage bền vững và kiểm thử backup/retention |
| Bộ nhớ tăng cao hoặc Pod bị OOMKilled | Lưu lượng lớn, batch/queue quá lớn hoặc storage chậm | Kiểm tra memory usage, giới hạn tài nguyên, memory_limiter và độ trễ storage |

Một điểm quan trọng khi chẩn đoán là OpenTelemetry Operator không nhất thiết xác thực toàn bộ nội dung config Jaeger trước khi tạo workload. Vì vậy, custom resource có thể được chấp nhận nhưng tiến trình Jaeger vẫn thoát khi đọc cấu hình. Khi đó, log container là bằng chứng cần kiểm tra đầu tiên.

## 11. Checklist triển khai

- [ ] OpenTelemetry Operator đã sẵn sàng và CRD OpenTelemetryCollector tồn tại.
- [ ] Jaeger v2 image được cố định ở phiên bản đã kiểm thử.
- [ ] Custom resource có receiver OTLP, pipeline traces, storage exporter và query extension.
- [ ] Receiver lắng nghe trên địa chỉ có thể nhận kết nối trong Pod.
- [ ] Service công bố đúng cổng OTLP và cổng truy vấn cần dùng.
- [ ] Ứng dụng gửi trace đến đúng DNS, cổng và protocol.
- [ ] Trace xuất hiện trong Jaeger UI sau khi gửi request thử nghiệm.
- [ ] Production dùng storage bền vững, secret, TLS, retention và backup phù hợp.
- [ ] Thay đổi image/config được thực hiện qua custom resource và có thể rollback.

## Tài liệu tham khảo

- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/latest/deployment/configuration/) — cấu trúc receiver, processor, exporter, jaeger_storage và jaeger_query.
- [OpenTelemetry Operator - Kubernetes](https://opentelemetry.io/docs/platforms/kubernetes/operator/) — cài đặt Operator và quản lý Collector trên Kubernetes.
- [OpenTelemetry Operator - Creating an OpenTelemetry Collector](https://github.com/open-telemetry/opentelemetry-operator/blob/main/docs/getting-started/collector.md) — ví dụ OpenTelemetryCollector và cách Operator chuyển config vào workload.
- [Jaeger Operator repository](https://github.com/jaegertracing/jaeger-operator) — thông báo deprecated của Operator cũ và hướng triển khai Jaeger v2 bằng OpenTelemetry Collector Operator.
