# Triển khai thử, kiểm chứng trace đầu cuối và điều kiện quay lui

Một lần nâng cấp Jaeger v2 chỉ được xem là thành công khi trace đi hết đường từ ứng dụng đến OTLP receiver, qua pipeline xử lý, được ghi vào storage và có thể truy vấn lại bằng Jaeger Query/UI. Pod ở trạng thái Running hoặc custom resource đã được OpenTelemetry Operator chấp nhận chưa chứng minh được luồng truy vết hoạt động.

Vì vậy, trước khi đưa thay đổi vào toàn bộ hệ thống, hãy triển khai thử trên phạm vi nhỏ, tạo trace kiểm thử có thể nhận diện, xác minh từng chặng và xác định trước điều kiện dừng hoặc quay lui. Bài viết trình bày quy trình canary/blue-green cho Jaeger v2 trên Kubernetes, cách kiểm chứng trace đầu cuối và cách rollback khi có lỗi.

## Mục tiêu

Sau khi hoàn thành, bạn có thể:

- Lập kế hoạch triển khai thử Jaeger v2 bằng OpenTelemetry Operator.
- Chọn cách cô lập canary và kiểm soát đường gửi OTLP.
- Kiểm tra trạng thái Operator, Deployment, Pod, Service và storage.
- Tạo trace kiểm thử và xác minh trace xuất hiện trong Jaeger Query/UI.
- Đánh giá lỗi, độ trễ, mức sử dụng tài nguyên và khả năng lưu trữ.
- Xác định tiêu chí go/no-go và thực hiện rollback có kiểm chứng.

## 1. Phạm vi và nguyên tắc triển khai thử

Triển khai thử nhằm phát hiện lỗi trong một phạm vi có thể kiểm soát trước khi mở rộng. Phạm vi có thể là một namespace, một nhóm ứng dụng, một phần lưu lượng hoặc một môi trường staging có cấu hình gần production.

Các thay đổi nên được tách thành từng nhóm:

- Phiên bản image Jaeger v2 và OpenTelemetry Operator.
- Cấu hình receiver, processor, exporter và extension.
- Storage backend, schema, index, retention và xác thực.
- TLS, chứng thư, Secret và chính sách truy cập.
- Service, ingress, DNS và định tuyến OTLP.
- Tài nguyên CPU/bộ nhớ, số replica, queue và batch.

Không nên thay tất cả nhóm trên cùng lúc nếu chưa có lý do vận hành rõ ràng. Khi nhiều biến thay đổi đồng thời, khó xác định nguyên nhân nếu trace bị mất hoặc hiệu năng suy giảm.

Trước khi triển khai, ghi lại baseline của hệ thống hiện tại: tỷ lệ span được nhận và ghi, lỗi exporter, số span bị drop, độ trễ ghi storage, độ trễ truy vấn, CPU/bộ nhớ và dung lượng storage. Các chỉ số này sẽ là mốc so sánh trong giai đoạn canary.

## 2. Chọn chiến lược canary hoặc blue-green

Với Jaeger v2, OpenTelemetry Operator quản lý workload thông qua tài nguyên OpenTelemetryCollector. Có thể tạo một custom resource mới cho phiên bản thử nghiệm, giữ workload hiện tại làm phiên bản ổn định và điều khiển đường gửi OTLP bằng Service hoặc lớp định tuyến.

| Chiến lược | Cách thực hiện | Khi phù hợp | Điểm cần lưu ý |
|---|---|---|---|
| Canary độc lập | Tạo Collector/Jaeger thử nghiệm với Service và storage riêng | Kiểm tra cấu hình, image, TLS và pipeline bằng trace tổng hợp | Dữ liệu thử nghiệm không tự xuất hiện ở UI của hệ thống chính |
| Canary dùng chung storage | Tạo workload mới nhưng ghi vào backend tương thích với workload ổn định | Kiểm tra phiên bản mới dưới lưu lượng gần thực tế | Phải xác minh tương thích schema, index và quyền truy cập đồng thời |
| Blue-green | Duy trì hai môi trường, chuyển endpoint OTLP từ green sang blue hoặc ngược lại | Muốn có đường quay lui nhanh bằng cách đổi định tuyến | Cần giữ cả hai môi trường sẵn sàng và kiểm soát dữ liệu ghi |
| Triển khai theo nhóm dịch vụ | Chuyển từng ứng dụng hoặc namespace sang endpoint mới | Hệ thống có nhiều ứng dụng độc lập | Theo dõi riêng từng nhóm và bảo đảm propagation không bị đứt |

### 2.1. Cô lập canary

Một canary độc lập nên có:

- Tên OpenTelemetryCollector riêng, ví dụ jaeger-v2-canary.
- Service OTLP riêng để ứng dụng thử nghiệm gửi trace có chủ đích.
- Jaeger Query/UI riêng hoặc đường port-forward riêng.
- Storage thử nghiệm hoặc index riêng nếu backend cho phép.
- Resource requests/limits phù hợp để tránh ảnh hưởng workload ổn định.
- Nhãn, tên service và dữ liệu kiểm thử đủ rõ để phân biệt với trace production.

Nếu canary dùng memory backend, chỉ dùng cho smoke test ngắn. Dữ liệu trong RAM có thể mất khi Pod restart và mỗi replica có vùng nhớ riêng. Không dùng memory backend làm bằng chứng cho khả năng lưu trữ bền vững của production.

### 2.2. Cẩn trọng khi chia lưu lượng

Không chuyển lưu lượng production sang canary chỉ bằng cách thay endpoint của một nhóm ứng dụng mà chưa kiểm tra đường quay lui. Hãy dùng một nhóm workload ít rủi ro, một tỷ lệ nhỏ được kiểm soát hoặc trace tổng hợp trước.

Nếu pipeline có tail sampling, các span của cùng một trace cần được định tuyến đến cùng điểm ra quyết định. Cân bằng tải ngẫu nhiên từng span giữa nhiều Collector có thể làm bộ lấy mẫu thiếu ngữ cảnh. Cần dùng cơ chế định tuyến nhất quán theo trace ID hoặc kiến trúc gateway phù hợp.

Nếu canary và stable cùng ghi một storage, phải kiểm tra khả năng tương thích của hai phiên bản với cấu trúc dữ liệu. Nếu chưa chứng minh được tương thích, dùng storage riêng cho canary.

## 3. Chuẩn bị trước khi triển khai

Tạo một checklist đầu vào trước khi áp dụng manifest:

- Phiên bản Jaeger v2 và OpenTelemetry Operator được cố định.
- Image đã được kéo thử và có thể truy cập từ cluster.
- Manifest OpenTelemetryCollector đã được lưu trong Git hoặc hệ thống quản lý cấu hình.
- Secret, CA, chứng thư và quyền storage đã sẵn sàng.
- Namespace và Service canary không trùng với workload ổn định.
- Có trace kiểm thử và tiêu chí xác minh rõ ràng.
- Có người chịu trách nhiệm theo dõi trong thời gian triển khai.
- Có manifest/image tag cũ và quy trình rollback đã thử trong staging.
- Có snapshot/backup storage nếu thay đổi liên quan dữ liệu hoặc schema.

Ghi lại phiên bản hiện tại:

    kubectl get opentelemetrycollectors.opentelemetry.io -A
    kubectl get deployments,pods,services -n observability
    kubectl get events -n observability --sort-by=.lastTimestamp

Nếu dùng GitOps, ghi nhận commit đang chạy và commit dự kiến. Khi rollback, cần biết chính xác revision nào là phiên bản ổn định đã được kiểm chứng.

## 4. Tạo Jaeger v2 canary bằng OpenTelemetry Operator

Ví dụ sau tạo một Jaeger v2 all-in-one canary với memory backend để kiểm tra pipeline và Query. Thay tag image bằng phiên bản Jaeger v2 cụ thể đã được kiểm thử. Đây là cấu hình smoke test, không phải cấu hình storage production.

    apiVersion: opentelemetry.io/v1beta1
    kind: OpenTelemetryCollector
    metadata:
      name: jaeger-v2-canary
      namespace: observability
      labels:
        app.kubernetes.io/name: jaeger
        app.kubernetes.io/instance: canary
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
              canary-memory:
                memory:
                  max_traces: 10000
          jaeger_query:
            storage:
              traces: canary-memory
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
            trace_storage: canary-memory
        service:
          extensions: [jaeger_storage, jaeger_query]
          pipelines:
            traces:
              receivers: [otlp]
              processors: [memory_limiter, batch]
              exporters: [jaeger_storage_exporter]

Lưu manifest thành jaeger-v2-canary.yaml rồi áp dụng:

    kubectl apply -f jaeger-v2-canary.yaml

Tên Deployment và Service do Operator tạo có thể phụ thuộc phiên bản và quy ước đặt tên. Không giả định tên chính xác trước khi kiểm tra cluster.

Kiểm tra tài nguyên được tạo:

    kubectl get opentelemetrycollector jaeger-v2-canary -n observability
    kubectl get deployments,pods,services -n observability
    kubectl describe opentelemetrycollector jaeger-v2-canary -n observability

Chỉ tiếp tục khi Pod sẵn sàng, container không liên tục restart, Service có endpoint và log không báo lỗi khởi tạo component. Nếu Operator đã nhận custom resource nhưng Jaeger process thoát do cấu hình sai, cần kiểm tra log container và sự kiện Pod.

## 5. Kiểm chứng từng chặng của luồng trace

Một kiểm tra đầu cuối phải chứng minh được các chặng sau:

    Ứng dụng kiểm thử
        |
        | OTLP/gRPC hoặc OTLP/HTTP
        v
    Service canary
        |
        v
    Jaeger v2 receiver
        |
        v
    Processor và trace pipeline
        |
        v
    jaeger_storage_exporter
        |
        v
    Storage backend
        |
        v
    jaeger_query
        |
        v
    Jaeger UI / Query API

Mỗi chặng có bằng chứng riêng:

| Chặng | Bằng chứng cần có |
|---|---|
| Ứng dụng → Service | DNS phân giải đúng, kết nối đến đúng cổng, không có lỗi TLS/auth |
| Service → Pod | EndpointSlice có endpoint Ready, NetworkPolicy cho phép kết nối |
| Receiver | Log/telemetry cho thấy request OTLP được nhận, không có lỗi decode hoặc handshake |
| Processor | Pipeline hoạt động, không có lỗi cấu hình hoặc dữ liệu bị loại ngoài dự kiến |
| Exporter → storage | Không có lỗi gửi, retry kéo dài hoặc lỗi xác thực; storage ghi được trace |
| Query → storage | Query đọc đúng backend mà exporter ghi |
| UI/API | Service thử nghiệm xuất hiện và truy vấn trả về trace mong đợi |

Không chỉ dựa vào log "listening" hoặc trạng thái Pod Running. Chúng chứng minh tiến trình đã khởi động, không chứng minh trace được ghi và đọc thành công.

## 6. Tạo trace kiểm thử có thể nhận diện

Dùng ứng dụng đã instrument hoặc công cụ phát trace tổng hợp. Trace kiểm thử nên có tên service và operation dễ nhận biết, ví dụ:

- service.name = jaeger-canary-smoke
- operation = checkout-smoke
- một trace gồm span gốc và ít nhất một span con
- một thuộc tính kiểm thử không nhạy cảm để phân biệt lần chạy
- trace ID được ghi lại để truy vấn sau khi gửi

Có thể dùng telemetrygen của OpenTelemetry để gửi trace qua OTLP/gRPC. Chạy lệnh từ máy có thể truy cập endpoint canary; thay hostname và cổng theo Service thực tế:

    telemetrygen traces \
      --otlp-endpoint jaeger-v2-canary-collector.observability.svc.cluster.local:4317 \
      --otlp-insecure \
      --service jaeger-canary-smoke \
      --rate 1 \
      --duration 30s

Tên Service ở trên là ví dụ. Hãy lấy tên thật bằng kubectl get services -n observability. Nếu receiver bật TLS hoặc mTLS, cấu hình telemetrygen với CA và client certificate tương ứng; không dùng --otlp-insecure trong môi trường TLS.

Có thể kiểm tra cổng Query bằng port-forward. Thay tên Service bằng kết quả thực tế:

    kubectl port-forward -n observability service/jaeger-v2-canary-collector 16686:16686

Mở http://localhost:16686 và tìm service jaeger-canary-smoke. Nếu dùng Query API, có thể kiểm tra danh sách service:

    curl -fsS http://localhost:16686/api/services

API endpoint và xác thực cần phù hợp với cấu hình Query của phiên bản đang chạy. Nếu Query bật TLS hoặc authentication, dùng HTTPS và thông tin xác thực được cấp.

## 7. Xác minh trace đầu cuối

Một trace chỉ được xem là hợp lệ khi dữ liệu tìm thấy tương ứng với lần gửi thử và có cấu trúc mong đợi.

Kiểm tra theo thứ tự:

1. Service jaeger-canary-smoke xuất hiện trong danh sách service.
2. Operation checkout-smoke xuất hiện trong phạm vi service đó.
3. Trace ID đã ghi nhận có thể truy vấn.
4. Trace có span gốc và span con như thiết kế.
5. Quan hệ parent/child và thứ tự thời gian hợp lý.
6. Các thuộc tính bắt buộc như service.name, operation, status và phiên bản ứng dụng có mặt.
7. Nếu gửi trace có lỗi thử nghiệm, span phản ánh trạng thái lỗi đúng cách.
8. Trace vẫn truy vấn được sau khi chờ qua thời gian flush/batch đã cấu hình.

Nếu muốn kiểm chứng propagation giữa nhiều dịch vụ, dùng hai ứng dụng thử nghiệm: service A tạo span gốc, gọi service B qua HTTP hoặc RPC và truyền W3C Trace Context. Truy vấn trace cần cho thấy span của A và B nằm trong cùng trace ID, với span của B là hậu duệ của span gọi từ A. Nếu mỗi dịch vụ tạo trace riêng, kiểm tra propagation header, SDK propagator và middleware trước khi kết luận Jaeger làm mất trace.

Kiểm tra storage bằng cách truy vấn trace vừa gửi sau khi pipeline đã flush. Nếu dùng storage bền vững, có thể thực hiện một lần restart canary có kiểm soát trong staging rồi truy vấn lại trace. Với memory backend, trace mất sau restart là hành vi dự kiến, không phải bằng chứng cho lỗi exporter.

## 8. Kiểm tra tải, độ trễ và độ ổn định

Sau smoke test, tăng tải theo từng nấc có kiểm soát. Không dùng một lần burst lớn làm phép thử duy nhất vì kết quả khó phân biệt giữa giới hạn tài nguyên, queue, batch và backend.

Một kế hoạch thử tải có thể gồm:

| Giai đoạn | Mục đích | Điều kiện |
|---|---|---|
| Smoke | Xác minh chức năng | Vài trace tổng hợp, có thể truy vấn đầy đủ |
| Tải thấp | Xác nhận kết nối và pipeline ổn định | Tốc độ gần tải nền thấp |
| Tải trung bình | Đánh giá CPU, memory, queue và storage | Tăng dần theo nấc và giữ đủ lâu để thấy xu hướng |
| Tải đỉnh dự kiến | Kiểm tra năng lực theo thiết kế | Không vượt giới hạn đã được phê duyệt |
| Soak test | Phát hiện rò rỉ, backlog và suy giảm theo thời gian | Duy trì tải ổn định trong khoảng thời gian đã định |

Theo dõi ít nhất:

- Số span nhận vào và số span ghi thành công.
- Lỗi OTLP, lỗi exporter, retry và số span bị drop.
- Queue utilization và thời gian chờ trong pipeline.
- CPU, memory, restart count và OOMKilled của Pod.
- Độ trễ ghi storage và độ trễ Query.
- Tốc độ tăng dung lượng storage và index.
- Tỷ lệ trace có thể truy vấn so với số trace đã gửi trong bộ kiểm thử.

Không so sánh hai phiên bản nếu tải đầu vào, thời gian quan sát hoặc cách đo khác nhau. Ghi lại phiên bản image, cấu hình, số replica, backend, số span/s và thời gian chạy để có thể tái lập kết quả.

## 9. Xác định tiêu chí go/no-go trước khi triển khai

Tiêu chí phải được thống nhất trước khi chuyển traffic. Ngưỡng cụ thể phụ thuộc SLO và baseline của hệ thống; không có một con số chung phù hợp cho mọi Jaeger cluster.

| Nhóm tiêu chí | Điều kiện tiếp tục (go) | Điều kiện dừng (no-go) |
|---|---|---|
| Khả dụng | Pod và Service ổn định, endpoint Ready | CrashLoop, endpoint mất hoặc rollout không hoàn tất |
| Nhận trace | Trace kiểm thử được nhận đầy đủ | OTLP lỗi, TLS/auth thất bại hoặc span bị drop ngoài dự kiến |
| Lưu trữ | Trace ghi và đọc lại thành công | Exporter lỗi kéo dài, storage từ chối ghi hoặc Query không đọc được |
| Độ chính xác | Trace ID, parent/child, service và operation đúng | Mất span, sai quan hệ hoặc trace bị tách ngoài dự kiến |
| Hiệu năng | CPU, memory, queue và latency nằm trong ngưỡng đã duyệt | Vượt ngân sách tài nguyên hoặc SLO trong khoảng xác nhận |
| Bảo mật | TLS, xác thực và quyền truy cập đúng | Có endpoint bị lộ, xác thực bị bỏ qua hoặc Secret/CA sai |
| Tương thích dữ liệu | Phiên bản mới đọc/ghi đúng backend | Schema/index không tương thích hoặc có nguy cơ ảnh hưởng dữ liệu cũ |
| Khả năng quay lui | Có revision, endpoint và dữ liệu dự phòng đã xác minh | Không thể khôi phục cấu hình hoặc dữ liệu trong thời gian cho phép |

Ví dụ một tổ chức có thể đặt ngưỡng cảnh báo khi tỷ lệ export error vượt baseline đã định trong vài phút hoặc p95 Query latency tăng vượt ngân sách. Các ngưỡng này phải lấy từ SLO thực tế và được ghi vào kế hoạch triển khai. Không tự đặt ngưỡng tùy ý trong lúc đang canary.

## 10. Điều kiện phải quay lui

Dừng mở rộng và bắt đầu rollback khi xảy ra một trong các trường hợp:

- Trace kiểm thử không đi hết pipeline hoặc trace production bị mất vượt ngưỡng cho phép.
- Exporter liên tục lỗi, queue tăng không giảm hoặc số span bị drop tăng bất thường.
- Storage không ghi được hoặc Query không thể đọc dữ liệu đã ghi.
- Jaeger Query/UI hoặc OTLP receiver không sẵn sàng theo SLO.
- CPU, memory, restart hoặc OOM vượt ngưỡng an toàn đã định.
- TLS, xác thực hoặc phân quyền bị cấu hình sai làm lộ dữ liệu.
- Phiên bản mới không tương thích với backend hoặc gây thay đổi schema ngoài kế hoạch.
- Không thể chứng minh tính toàn vẹn của trace sau khi thay đổi.

Có thể phân biệt lỗi có thể sửa tại chỗ với lỗi yêu cầu rollback. Ví dụ, một Service selector sai có thể sửa nhanh nếu chưa chuyển traffic; nhưng nếu phiên bản mới ghi dữ liệu theo schema không tương thích, cần dừng rollout và đánh giá tác động storage trước khi tiếp tục.

## 11. Quy trình rollback có kiểm soát

Rollback phải có cùng mức kiểm chứng như rollout. Chỉ đổi image về phiên bản cũ mà không kiểm tra endpoint, storage và trace sẽ không bảo đảm hệ thống đã phục hồi.

Quy trình tham khảo:

1. **Dừng mở rộng:** không chuyển thêm ứng dụng hoặc tăng tỷ lệ traffic vào canary.
2. **Giảm hoặc ngắt traffic:** đưa endpoint OTLP của nhóm thử nghiệm về Service ổn định hoặc tắt route canary.
3. **Giữ bằng chứng:** lưu lại manifest, image tag, log, sự kiện, metric và trace ID kiểm thử để điều tra.
4. **Khôi phục cấu hình:** revert commit GitOps hoặc áp dụng manifest đã biết hoạt động; khôi phục image, receiver, processor và exporter tương ứng.
5. **Xử lý storage:** nếu có thay đổi backend/schema, làm theo kế hoạch tương thích và phục hồi đã kiểm thử. Không tự ý xóa index hoặc chạy migration ngược khi chưa đánh giá dữ liệu.
6. **Theo dõi rollout:** xác nhận Pod cũ sẵn sàng, Service có endpoint và log không còn lỗi khởi động.
7. **Kiểm chứng lại:** gửi trace mới qua endpoint ổn định, truy vấn trace theo ID và xác nhận parent/child cùng thuộc tính cần thiết.
8. **Đóng sự cố:** ghi nguyên nhân, phạm vi ảnh hưởng, thời điểm, hành động rollback và điều kiện cần đạt trước lần triển khai sau.

Nếu canary dùng storage riêng, có thể giữ dữ liệu thử nghiệm để phân tích rồi xóa theo retention sau khi hoàn tất điều tra. Nếu canary dùng chung storage với stable, không xóa index hoặc dữ liệu chỉ vì rollback ứng dụng; dữ liệu đã ghi có thể vẫn cần cho điều tra hoặc phục hồi.

### 11.1. Khôi phục manifest và image

Nếu quản lý bằng Git, revert commit triển khai canary hoặc khôi phục revision trước đó theo quy trình GitOps. Nếu áp dụng manifest trực tiếp, dùng bản manifest đã lưu:

    kubectl apply -f jaeger-v2-stable.yaml

Kiểm tra trạng thái workload:

    kubectl get deployments,pods,services -n observability
    kubectl rollout status deployment/jaeger-v2-stable-collector -n observability
    kubectl get events -n observability --sort-by=.lastTimestamp

Tên Deployment phải lấy từ cluster thực tế. Không xóa custom resource stable trong lúc rollback. Chỉ xóa canary sau khi đã ngắt traffic, giữ lại bằng chứng và xác nhận dữ liệu thử nghiệm không còn cần thiết.

### 11.2. Khôi phục định tuyến OTLP

Đổi endpoint của nhóm ứng dụng về Service stable hoặc khôi phục route/weight của ingress hay service mesh. Nếu dùng biến môi trường hoặc cấu hình exporter, triển khai lại ứng dụng theo quy trình của nhóm sở hữu workload.

Sau khi chuyển endpoint, kiểm tra DNS, TLS, kết nối OTLP và trace mới. Không chỉ kiểm tra trace cũ vì trace đã ghi trước đó có thể vẫn truy vấn được dù endpoint mới đang hỏng.

## 12. Các rủi ro khi rollback storage

Storage là phần cần thận trọng nhất trong một đợt nâng cấp. Phiên bản mới có thể thay đổi cách tạo index, mapping, schema hoặc cách truy cập dữ liệu. Khả năng rollback binary không đồng nghĩa có thể rollback cấu trúc storage.

Trước khi thay storage hoặc schema:

- Đọc hướng dẫn tương thích và nâng cấp của đúng phiên bản Jaeger cùng backend.
- Xác định phiên bản cũ có thể đọc dữ liệu được ghi bởi phiên bản mới hay không.
- Chụp snapshot/backup theo cơ chế được backend hỗ trợ.
- Kiểm thử khôi phục backup ở staging và đo thời gian khôi phục.
- Tách nâng cấp storage khỏi nâng cấp Collector nếu không cần thiết.
- Ghi rõ bước nào có thể đảo ngược và bước nào cần restore từ backup.

Không chạy lệnh xóa index, reset database hoặc migration ngược như phản xạ đầu tiên khi rollback. Những thao tác đó có thể làm mất trace production và khiến điều tra sự cố khó hơn.

## 13. Hoàn tất triển khai và lưu bằng chứng

Khi canary vượt qua tất cả tiêu chí, mở rộng theo từng đợt. Sau mỗi đợt, tiếp tục kiểm tra tỷ lệ trace, lỗi exporter, storage, Query latency và tài nguyên. Chỉ xóa workload cũ sau khi thời gian quan sát đã kết thúc và có xác nhận rằng rollback không còn cần thiết.

Lưu lại các bằng chứng sau trong change record:

- Phiên bản Jaeger v2, OpenTelemetry Operator và image digest.
- Commit hoặc bản manifest được áp dụng.
- Thời điểm bắt đầu/kết thúc từng giai đoạn.
- Endpoint OTLP và phạm vi ứng dụng được chuyển.
- Trace ID của các lần smoke test và kết quả truy vấn.
- Số liệu trước/sau về ingest, export errors, drops, CPU, memory, storage và Query latency.
- Quyết định go/no-go, người phê duyệt và điều kiện rollback.
- Sự cố phát sinh, thay đổi trong lúc triển khai và phương án khắc phục.

Những dữ liệu này giúp tái lập triển khai và so sánh các lần nâng cấp tiếp theo. Không đưa token, mật khẩu, private key hoặc payload nhạy cảm vào change record.

## 14. Checklist triển khai thử và quay lui

- [ ] Đã ghi baseline và xác định phạm vi canary.
- [ ] Image Jaeger v2 và phiên bản OpenTelemetry Operator được cố định.
- [ ] Có manifest stable và canary, Service và storage được phân biệt rõ.
- [ ] Đã kiểm tra Secret, TLS, auth, NetworkPolicy và endpoint OTLP.
- [ ] Pod, Deployment, Service và EndpointSlice của canary đều sẵn sàng.
- [ ] Đã gửi trace tổng hợp với service/operation nhận diện được.
- [ ] Trace ID truy vấn được và có span gốc, span con đúng cấu trúc.
- [ ] Đã xác minh exporter ghi vào storage và Query đọc lại được.
- [ ] Đã kiểm tra tải, queue, lỗi export, drop, CPU, memory và latency.
- [ ] Tiêu chí go/no-go và người ra quyết định đã được xác định trước.
- [ ] Có manifest/revision cũ, backup và kế hoạch rollback đã kiểm thử.
- [ ] Đã gửi trace mới qua endpoint stable sau khi thử rollback trong staging.
- [ ] Có change record và bằng chứng cho quyết định triển khai.

## Tài liệu tham khảo

- [Jaeger v2 - Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — cấu hình receiver, processor, exporter, storage và Query trong Jaeger v2.
- [Jaeger v2 - Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — các mô hình triển khai Jaeger v2.
- [OpenTelemetry Operator - Kubernetes](https://opentelemetry.io/docs/platforms/kubernetes/operator/) — cài đặt Operator và quản lý OpenTelemetry Collector trên Kubernetes.
- [OpenTelemetry Collector - Configuration](https://opentelemetry.io/docs/collector/configuration/) — cấu trúc pipeline, receiver, processor, exporter và extension.
- [OpenTelemetry - Propagators](https://opentelemetry.io/docs/concepts/context-propagation/) — truyền trace context giữa các dịch vụ.
- [OpenTelemetry Collector - Telemetry Generator](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/cmd/telemetrygen) — tạo trace kiểm thử qua OTLP.
- [Kubernetes - Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/) — rollout, rollout status và undo Deployment.
- [Kubernetes - Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/) — readiness, liveness và startup probe.
