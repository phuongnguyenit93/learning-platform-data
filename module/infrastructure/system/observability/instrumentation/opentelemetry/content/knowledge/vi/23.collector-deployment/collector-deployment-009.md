# Health check và phân biệt sống, sẵn sàng, xử lý thành công

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt liveness, readiness và startup probe trong Kubernetes.
- Giải thích health check endpoint của OpenTelemetry Collector kiểm tra điều gì.
- Nhận biết giới hạn của health check extension phiên bản hiện hành và pipeline health.
- Phân biệt Collector đang chạy, có thể nhận telemetry và export telemetry thành công.
- Thiết kế probe để tránh restart Collector chỉ vì backend tạm thời không sẵn sàng.
- Kết hợp health endpoint, Collector self-telemetry, log và canary telemetry để kiểm tra end-to-end.
- Chọn timeout, period và failure threshold phù hợp với đặc điểm triển khai.
- Chẩn đoán trạng thái healthy nhưng dữ liệu không đến backend.

## 1. Vì sao một trạng thái healthy chưa đủ?

OpenTelemetry Collector là tiến trình trung gian nhận, xử lý và chuyển traces, metrics, logs đến hệ thống đích. Trong lúc vận hành, có nhiều trạng thái khác nhau:

- Tiến trình Collector còn sống và có thể tiếp tục chạy.
- Collector đã khởi động xong và có thể nhận công việc.
- Receiver đang tiếp nhận telemetry.
- Processor xử lý dữ liệu theo cấu hình.
- Exporter gửi dữ liệu đến đích.
- Backend nhận và lưu dữ liệu để truy vấn.

Một HTTP health endpoint trả về thành công không tự chứng minh mọi bước trên đều thành công. Ví dụ, Collector có thể vẫn chạy bình thường nhưng backend đang mất kết nối; health endpoint vẫn phản hồi trong khi exporter retry và queue tăng.

Khi thiết kế kiểm tra sức khỏe, cần phân biệt ba câu hỏi:

1. **Liveness:** tiến trình còn hoạt động hay đã bị treo/hỏng đến mức cần khởi động lại?
2. **Readiness:** instance hiện có nên nhận thêm công việc hoặc được đưa vào Service endpoint không?
3. **Processing/export success:** telemetry thực sự có đi qua pipeline và đến hệ thống đích hay không?

Ba câu hỏi này phục vụ ba hành động vận hành khác nhau. Gộp chúng thành một endpoint duy nhất rồi dùng endpoint đó cho mọi quyết định có thể gây restart không cần thiết hoặc che khuất lỗi dữ liệu.

## 2. Liveness, readiness và startup probe

Kubernetes cung cấp ba loại probe thường dùng:

| Probe | Câu hỏi | Khi thất bại |
|---|---|---|
| startupProbe | Container đã hoàn tất khởi động chưa? | Kubernetes chưa chạy liveness/readiness; nếu startup thất bại liên tiếp đến failureThreshold, container bị khởi động lại |
| livenessProbe | Container còn sống và có thể tiếp tục chạy không? | Sau số lần thất bại cấu hình, Kubernetes khởi động lại container |
| readinessProbe | Container có nên nhận traffic/công việc mới không? | Pod bị loại khỏi Service endpoints cho đến khi readiness thành công trở lại |

### 2.1. Liveness

Liveness dùng để phát hiện tiến trình bị treo, deadlock hoặc rơi vào trạng thái không thể tự phục hồi. Khi liveness thất bại đủ số lần, kubelet khởi động lại container.

Không nên để liveness phụ thuộc trực tiếp vào backend telemetry. Nếu backend tạm thời ngừng hoạt động, Collector có thể vẫn nhận dữ liệu, lưu trong queue và retry. Restart liên tục trong thời gian backend outage có thể làm mất dữ liệu đang nằm trong bộ nhớ và tăng áp lực lên hệ thống.

### 2.2. Readiness

Readiness cho biết Pod có nên tiếp tục nhận công việc mới hay không. Khi readiness thất bại, Kubernetes loại Pod khỏi các Service endpoints phù hợp. Container vẫn chạy và kubelet tiếp tục kiểm tra để đưa Pod trở lại khi nó sẵn sàng.

Với Collector dạng gateway, readiness có thể dùng để quyết định có nhận thêm telemetry từ ứng dụng hay không. Tuy nhiên, nếu readiness chỉ kiểm tra HTTP health endpoint mặc định, nó có thể chỉ phản ánh trạng thái health mà extension biết được, không đảm bảo backend đang nhận dữ liệu.

Với Collector dạng agent/DaemonSet, traffic thường được gửi đến Collector cục bộ trên node. Việc dùng readiness để loại Pod khỏi một Service có thể không tác động đến mọi đường gửi telemetry. Cần hiểu rõ cách ứng dụng tìm endpoint và cách traffic được định tuyến.

### 2.3. Startup probe

Startup probe dành cho tiến trình cần thời gian khởi động dài, ví dụ phải nạp cấu hình lớn, khởi tạo nhiều component hoặc khôi phục persistent queue. Trong thời gian startup probe chưa thành công, Kubernetes chưa áp dụng liveness và readiness probe.

Điều này tránh việc liveness probe khởi động lại một Collector vẫn đang khởi động hợp lệ. Sau khi startup thành công, readiness và liveness tiếp tục hoạt động theo lịch của chúng.

## 3. Health Check extension của OpenTelemetry Collector

Collector có Health Check extension cung cấp HTTP endpoint để kiểm tra trạng thái health của Collector. Cấu hình extension ở phần extensions và phải bật trong service.extensions. Tài liệu component hiện đánh dấu extension này ở mức alpha, vì vậy cần kiểm tra trạng thái ổn định và hỗ trợ của đúng distribution/phiên bản trước khi dùng làm cơ chế vận hành trọng yếu.

Ví dụ cấu hình cơ bản:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
    path: /

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

exporters:
  otlp/backend:
    endpoint: backend.example:4317
    tls:
      insecure: false

service:
  extensions: [health_check]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp/backend]
~~~

Đây là cấu hình minh họa. Cần cấu hình TLS và xác thực phù hợp cho exporter; endpoint health cũng cần được giới hạn truy cập theo mạng triển khai.

Các điểm quan trọng:

- Extension thường dùng port 13133 và path mặc định là /.
- Endpoint mặc định thường bind vào localhost; cấu hình 0.0.0.0 cho phép probe từ bên ngoài network namespace của container, nhưng cũng mở endpoint trên mọi interface.
- Chỉ khai báo extension trong phần extensions chưa đủ; phải thêm vào service.extensions để bật.
- Một extension có thể được dùng làm endpoint cho liveness hoặc readiness tùy cách thiết kế probe.

Health Check extension là một extension chẩn đoán. Nó không nằm trong traces, metrics hoặc logs pipeline và không tự tạo một giao dịch thử nghiệm qua backend.

## 4. Health endpoint kiểm tra điều gì?

Health endpoint phản ánh trạng thái mà phiên bản và chế độ hoạt động của Health Check extension cung cấp. Nó có thể cho biết extension/Collector đã sẵn sàng theo lifecycle mà Collector công bố.

Endpoint này không tự xác nhận:

- OTLP receiver đã nhận được request telemetry thực tế.
- Mọi processor đều xử lý thành công từng record.
- Exporter đã gửi thành công mọi batch.
- Backend cuối cùng đã ghi dữ liệu xuống storage.
- Không có partial success hoặc telemetry bị từ chối.
- Không có queue backlog hoặc dropped data.

Vì vậy, một phản hồi HTTP 200 chỉ nên được hiểu theo hợp đồng của health endpoint đang dùng. Không diễn giải nó thành bằng chứng end-to-end rằng traces, metrics và logs đã được lưu ở backend.

## 5. Ready/NotReady và giới hạn của Health Check extension

Trong chế độ tương thích legacy của Health Check extension, trạng thái Ready/NotReady điều khiển kết quả endpoint:

- Ready() đưa health endpoint về HTTP 200 OK.
- NotReady() đưa health endpoint về HTTP 503 Service Unavailable.

Đây là trạng thái health do Collector hoặc component tích hợp báo qua lifecycle. Nó không phải phép thử export một span hoặc log record đến backend.

Một số tài liệu và cấu hình cũ có trường check_collector_pipeline với các tùy chọn như enabled, interval hoặc exporter_failure_threshold. Tài liệu hiện hành của Collector Contrib cảnh báo chức năng này không hoạt động như mong đợi; trong nhánh chuyển đổi health check mới, trường này bị deprecated và bị bỏ qua. Không dựa vào cấu hình cũ này để quyết định pipeline đang export thành công.

Health Check extension đang chuyển dần sang component status reporting. Mức độ các component phát trạng thái vẫn phụ thuộc phiên bản và còn đang được hoàn thiện. Vì vậy, cần xác định đúng Collector distribution và phiên bản trước khi dựa vào một trạng thái cụ thể.

## 6. Health Check extension V2 và component status

Health Check extension V2 được thiết kế để tổng hợp trạng thái từ các component thông qua status events. Các trạng thái được mô tả gồm:

| Component status | Ý nghĩa |
|---|---|
| Starting | Component đang khởi động |
| OK | Component đang chạy bình thường |
| RecoverableError | Component gặp lỗi tạm thời và có thể tự phục hồi |
| PermanentError | Component ở trạng thái suy giảm cần con người can thiệp |
| FatalError | Collector gặp lỗi nghiêm trọng và sẽ dừng |
| Stopping | Component đang dừng |
| Stopped | Component đã dừng |

V2 có thể cung cấp HTTP và gRPC health services, đồng thời tổng hợp health ở cấp Collector và pipeline từ component status events.

Tại thời điểm tài liệu này được biên soạn, Health Check extension V2 vẫn ở mức development và không được liệt kê trong các distribution chính thức; muốn thử nghiệm có thể phải build Collector tùy chỉnh. Việc component status reporting cũng chưa được mọi component áp dụng đầy đủ. Không coi V2 là tính năng có sẵn hoặc có cùng độ ổn định trên mọi bản Collector.

### 6.1. Recoverable và permanent error

RecoverableError biểu thị tình huống component có thể tự phục hồi, chẳng hạn lỗi tạm thời khi gửi dữ liệu. Nếu đưa mọi recoverable error vào readiness, một backend outage ngắn có thể khiến nhiều Collector bị loại khỏi service cùng lúc.

PermanentError biểu thị trạng thái suy giảm cần can thiệp của con người. Collector vẫn có thể chạy, nhưng restart có thể không sửa được nguyên nhân. Nếu cấu hình PermanentError làm liveness thất bại, Kubernetes có thể lặp lại restart mà không giải quyết được lỗi.

Khi dùng component health cho probes, hãy chọn rõ loại error nào ảnh hưởng đến readiness hoặc liveness. Một trạng thái suy giảm có thể cần cảnh báo và sửa cấu hình thay vì restart tự động.

## 7. Vì sao không nên dùng một health check cho mọi mục đích?

Giả sử Collector nhận OTLP bình thường nhưng backend mất kết nối:

~~~text
Ứng dụng Spring Boot
        |
        v
Collector receiver       HTTP health endpoint: 200
        |
        v
Processor
        |
        v
Exporter ----------------> Backend không kết nối được
        |
        v
Retry / queue / lỗi export
~~~

Trong tình huống này:

- Tiến trình Collector vẫn sống.
- Collector có thể vẫn nhận telemetry.
- Exporter có thể retry và queue tăng.
- Dữ liệu chưa chắc đến backend.

Nếu liveness phụ thuộc vào backend và thất bại khi backend down, Kubernetes có thể restart Collector. Việc đó có thể xóa dữ liệu đang nằm trong in-memory queue, làm mất trạng thái retry và tăng số lần kết nối lại đồng thời.

Ngược lại, nếu health endpoint luôn trả 200 nhưng receiver không được cấu hình đúng, backend không nhận dữ liệu và queue đầy, chỉ nhìn health endpoint sẽ bỏ sót sự cố.

Giải pháp là dùng probe cho vòng đời tiến trình, metrics/logs để theo dõi pipeline và canary để xác minh đường đi end-to-end.

## 8. Ví dụ Kubernetes probes

Ví dụ Deployment sau dùng startup và readiness probe qua HTTP health endpoint. Liveness dùng TCP socket để kiểm tra listener health còn mở; cách này không xác nhận backend có nhận telemetry.

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: otel-collector
spec:
  replicas: 2
  selector:
    matchLabels:
      app: otel-collector
  template:
    metadata:
      labels:
        app: otel-collector
    spec:
      containers:
        - name: collector
          image: otel/opentelemetry-collector-contrib:0.XXX
          args:
            - --config=/etc/otelcol/config.yaml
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
          readinessProbe:
            httpGet:
              path: /
              port: health
            periodSeconds: 5
            timeoutSeconds: 2
            failureThreshold: 3
          livenessProbe:
            tcpSocket:
              port: health
            periodSeconds: 10
            timeoutSeconds: 2
            failureThreshold: 3
~~~

Giá trị image tag 0.XXX chỉ là placeholder; phải thay bằng tag Collector cụ thể đã được kiểm thử. ConfigMap hoặc volume mount chứa config.yaml cần được khai báo trong manifest triển khai thực tế.

Ví dụ này thể hiện các vai trò khác nhau:

- Startup probe chờ HTTP health endpoint phản hồi trong giai đoạn khởi động.
- Readiness probe dùng trạng thái health để quyết định Pod có nhận traffic mới không.
- Liveness probe chỉ kiểm tra listener TCP của health endpoint còn mở.

TCP socket probe không chứng minh HTTP handler hoạt động hoặc pipeline export thành công. Nếu cần phát hiện HTTP server bị treo, có thể dùng HTTP liveness probe, nhưng chỉ khi endpoint liveness không bị đánh dấu unhealthy bởi lỗi downstream có thể phục hồi.

Nếu dùng cùng một HTTP endpoint cho liveness và readiness, cùng một trạng thái 503 sẽ khiến cả hai probe thất bại. Readiness sẽ loại Pod khỏi Service; liveness có thể restart container sau failure threshold. Hãy bảo đảm đó là hành vi mong muốn trước khi dùng chung endpoint.

## 9. Thiết kế probe theo loại triển khai Collector

Collector có thể được triển khai theo nhiều mô hình:

| Mô hình | Vai trò | Điểm cần chú ý |
|---|---|---|
| Agent/DaemonSet | Nhận telemetry cục bộ từ workload trên node | Pod readiness có thể không điều khiển đường gửi trực tiếp qua localhost hoặc host port |
| Gateway/Deployment | Nhận telemetry từ nhiều ứng dụng qua Service | Readiness ảnh hưởng việc Service chọn gateway nào |
| Sidecar | Nhận telemetry từ một ứng dụng hoặc Pod | Collector và ứng dụng có vòng đời chung; cần tránh probe gây restart dây chuyền |
| Stateful gateway | Có queue hoặc trạng thái lưu trữ bền vững | Startup có thể cần thời gian khôi phục; liveness không nên phụ thuộc backend tạm thời |

Với gateway, readiness có thể giúp load balancer ngừng gửi request đến instance không nhận thêm được công việc. Với agent, cần xác định ứng dụng gửi dữ liệu qua DNS/Service, host port hay localhost trước khi kỳ vọng readiness tác động đến traffic.

## 10. Phân biệt receiver accepted với exporter success

Collector có thể nhận một batch từ ứng dụng nhưng không export được batch đó đến backend. Các trạng thái cần được quan sát riêng:

1. **Receiver accepted:** receiver đã nhận telemetry và chuyển vào pipeline theo hợp đồng của component.
2. **Processor outcome:** processor có thể sửa đổi, lọc, sampling hoặc từ chối dữ liệu.
3. **Exporter attempt:** exporter bắt đầu gửi dữ liệu đến đích.
4. **Exporter success/failure:** lần gửi thành công hoặc thất bại theo phản hồi giao thức.
5. **Backend persistence:** hệ thống đích xử lý và lưu dữ liệu theo cơ chế riêng.

Ngay cả exporter success cũng chỉ xác nhận receiver ở chặng đó chấp nhận request theo giao thức. Nó không nhất thiết chứng minh dữ liệu đã được ghi bền vững hoặc có thể truy vấn ngay lập tức.

Nếu Collector gửi đến một Collector khác, mỗi chặng lại có receiver và exporter outcome riêng. Một chặng trả success không chứng minh chặng cuối đã hoàn tất.

## 11. Dùng Collector self-telemetry để theo dõi pipeline

Collector có thể xuất metrics nội bộ để theo dõi trạng thái receiver, processor, exporter và tài nguyên. Các nhóm số liệu hữu ích gồm:

- Số spans, metric datapoints và log records receiver nhận.
- Số lượng dữ liệu bị từ chối tại receiver.
- Số lượng dữ liệu được exporter gửi thành công.
- Số lượng lần gửi exporter thất bại.
- Kích thước queue và tỷ lệ sử dụng queue.
- Số lần enqueue thất bại.
- CPU, memory, file descriptor và garbage collection.
- Thời gian xử lý hoặc export nếu component cung cấp.

Tên metric nội bộ và các nhãn có thể thay đổi theo phiên bản Collector, distribution và cấu hình telemetry. Hãy kiểm tra metrics thực tế của bản đang chạy trước khi tạo dashboard hoặc alert; không sao chép tên từ một phiên bản khác mà chưa xác minh.

Một số metric gửi thành công tăng đều trong khi metric gửi thất bại cũng tăng có thể cho thấy hệ thống đang retry hoặc chỉ một phần dữ liệu được export. Cần xem delta theo thời gian, queue và log để xác định mức độ nghiêm trọng.

### 11.1. Những cảnh báo nên có

Có thể tạo cảnh báo cho:

- Exporter send failures vượt ngưỡng trong một khoảng thời gian.
- Receiver refused data tăng bất thường.
- Queue utilization gần đầy hoặc tăng liên tục.
- Enqueue failures khác 0.
- Không có telemetry được export dù receiver vẫn nhận dữ liệu.
- Memory tiến gần giới hạn container.
- Collector restart hoặc crash loop.
- Pipeline throughput giảm mạnh so với baseline.

Không cảnh báo chỉ dựa trên một giá trị tuyệt đối. Ví dụ, một exporter có thể gửi thất bại vài lần khi backend rollout nhưng retry thành công sau đó. Hãy xem tỷ lệ lỗi, thời gian kéo dài và ảnh hưởng đến queue.

## 12. Canary telemetry để kiểm tra end-to-end

Health endpoint và self-telemetry cho biết trạng thái của Collector, nhưng một canary có thể kiểm tra toàn bộ đường đi từ nguồn phát đến backend.

Canary telemetry là một tín hiệu thử nghiệm có định danh ổn định, được gửi theo chu kỳ:

~~~text
Canary producer
      |
      | OTLP trace / metric / log
      v
Collector receiver
      |
      v
Processor pipeline
      |
      v
Exporter
      |
      v
Backend
      |
      v
Canary query / alert
      |
      v
Xác nhận dữ liệu xuất hiện trong thời hạn mong đợi
~~~

Canary có thể gửi một span, một metric measurement và một log record với resource attribute như telemetry.canary=true. Backend hoặc hệ thống kiểm tra định kỳ truy vấn để xác nhận dữ liệu xuất hiện trong thời hạn quy định.

Khi thiết kế canary:

- Dùng service/resource riêng như telemetry-canary để không nhầm với traffic nghiệp vụ.
- Dùng định danh hoặc timestamp đủ để phân biệt từng lần chạy.
- Đặt giới hạn tần suất và thời gian lưu.
- Bảo đảm filter và sampling policy không loại canary ngoài ý muốn.
- Kiểm tra từng tín hiệu riêng vì traces, metrics và logs có pipeline khác nhau.
- Cảnh báo khi canary không xuất hiện trong thời hạn cho phép.

Canary xác nhận đường đi thực tế tốt hơn một HTTP health endpoint, nhưng cũng có giới hạn: query backend có thể trễ do indexing hoặc batch interval. Chọn timeout phù hợp và phân biệt telemetry bị mất với telemetry đến chậm.

## 13. Phân biệt lỗi tạm thời và lỗi cần can thiệp

Không phải mọi lỗi pipeline đều cần restart Collector.

| Tình huống | Phản ứng phù hợp thường gặp |
|---|---|
| Backend tạm thời không kết nối | Retry, queue, cảnh báo; giữ Collector chạy nếu tài nguyên cho phép |
| Queue tăng nhưng còn dung lượng | Theo dõi xu hướng và khôi phục backend |
| Queue đầy | Cảnh báo khẩn, kiểm tra throughput/capacity; dữ liệu mới có thể bị từ chối |
| Cấu hình endpoint sai | Sửa cấu hình và rollout có kiểm soát |
| Credential hết hạn | Cập nhật secret/credential; restart chỉ khi component cần nạp lại |
| Collector deadlock hoặc tiến trình treo | Liveness có thể khởi động lại |
| Component gặp permanent error | Điều tra và sửa nguyên nhân; restart thường không đủ |
| Pod đang khởi động hoặc khôi phục queue | Startup probe cho đủ thời gian |

Restart là một hành động phục hồi tiến trình. Nó không tự sửa endpoint, credential, quota, schema hoặc backend outage.

## 14. Cấu hình health endpoint và bảo mật

Health endpoint có thể tiết lộ trạng thái vận hành của Collector. Không nên mở endpoint này ra Internet hoặc mạng không tin cậy.

Thực hành nên áp dụng:

- Bind vào localhost nếu probe có thể truy cập từ cùng network namespace.
- Nếu Kubernetes probe cần truy cập qua Pod IP, chỉ bind interface phù hợp và hạn chế bằng NetworkPolicy.
- Không expose port health qua public LoadBalancer.
- Nếu môi trường yêu cầu, cấu hình TLS và xác thực cho health service theo khả năng extension.
- Tách port health khỏi port OTLP và port debug.
- Không đưa thông tin bí mật hoặc cấu hình nhạy cảm vào response body.
- Giới hạn quyền truy cập đến pprof, zpages và các endpoint chẩn đoán khác.

Việc bind 0.0.0.0 trong ví dụ chỉ phục vụ minh họa cho probe từ ngoài container. Trong môi trường thật, chọn interface và chính sách mạng phù hợp.

## 15. Timeout, period và failure threshold

Các tham số probe cần phản ánh thời gian khởi động và khả năng phục hồi thực tế:

| Tham số | Ý nghĩa | Cách chọn |
|---|---|---|
| initialDelaySeconds | Chờ trước lần probe đầu tiên | Phù hợp nếu không dùng startup probe |
| periodSeconds | Khoảng cách giữa các lần probe | Cân bằng độ nhạy và tải |
| timeoutSeconds | Thời gian chờ mỗi lần probe | Lớn hơn latency bình thường với một khoảng dự phòng |
| failureThreshold | Số lần thất bại liên tiếp trước hành động | Tránh restart hoặc loại Pod vì một lỗi ngắn |
| successThreshold | Số lần thành công liên tiếp để phục hồi readiness | Thường dùng để tránh trạng thái chập chờn |

Startup probe có thể dùng failureThreshold nhân periodSeconds để tạo cửa sổ khởi động tối đa. Ví dụ periodSeconds 5 và failureThreshold 24 cho khoảng thời gian xấp xỉ 120 giây, chưa tính thời gian thực thi probe.

Không tăng timeout quá lớn để che một endpoint bị treo. Không đặt period quá ngắn khiến kubelet tạo nhiều request health không cần thiết. Dùng startup probe cho khởi động chậm thay vì kéo initialDelay của mọi probe lên mức rất cao.

## 16. Chẩn đoán Collector healthy nhưng telemetry không đến backend

Khi health endpoint trả 200 nhưng backend thiếu dữ liệu, hãy kiểm tra theo từng chặng:

1. Xác nhận ứng dụng Java/Spring Boot đang export đến đúng Collector endpoint.
2. Kiểm tra receiver có nhận telemetry không.
3. Kiểm tra processor có filter, sampling hoặc transform loại dữ liệu không.
4. Kiểm tra exporter endpoint, DNS, TLS, authentication và quota.
5. Xem exporter send failures và retry.
6. Kiểm tra sending queue, queue capacity và enqueue failures.
7. Xác minh backend có chấp nhận telemetry và không trả partial success.
8. Kiểm tra thời gian batch, flush, indexing và retention.
9. Gửi canary và truy vấn ở backend để xác nhận end-to-end.
10. So sánh self-telemetry của Collector với số lượng dữ liệu ở backend.

Health endpoint vẫn hữu ích: nó giúp xác nhận Collector còn phản hồi. Nhưng để biết dữ liệu có đến đích hay không, cần metrics/logs pipeline và kiểm tra backend.

## 17. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Container restart liên tục khi backend down | Liveness phụ thuộc vào trạng thái exporter | Tách liveness khỏi lỗi downstream |
| Pod healthy nhưng backend không có trace | Health endpoint chỉ phản ánh trạng thái Collector | Kiểm tra receiver, processor, exporter và canary |
| Pod không vào Ready sau deploy | Health extension chưa bật hoặc endpoint/path sai | Kiểm tra service.extensions, port và probe path |
| Startup probe thất bại khi Collector khởi động lâu | Cửa sổ startup quá ngắn | Dùng startupProbe với failure threshold phù hợp |
| Readiness luôn thành công dù exporter lỗi | Health endpoint không kiểm tra end-to-end export | Theo dõi exporter metrics và canary |
| Readiness thất bại làm toàn bộ gateway bị loại | Probe gắn với lỗi recoverable chung hoặc backend | Điều chỉnh readiness policy và số replica |
| Liveness restart Collector khi có PermanentError | Dùng trạng thái suy giảm làm điều kiện restart | Xử lý lỗi cần can thiệp bằng cảnh báo/runbook |
| Health endpoint không truy cập được từ kubelet | Bind localhost hoặc port/path không khớp | Kiểm tra endpoint và network namespace |
| Health endpoint mở ra mạng công cộng | Bind 0.0.0.0 không có giới hạn mạng | Dùng NetworkPolicy/firewall và interface phù hợp |
| Canary báo lỗi dù health endpoint 200 | Pipeline hoặc backend gặp sự cố | Kiểm tra từng chặng và độ trễ indexing |

## 18. Quy trình triển khai probe

Một quy trình có thể áp dụng:

1. Xác định Collector chạy dạng agent, sidecar hay gateway.
2. Xác định endpoint mà Health Check extension cung cấp và hợp đồng trạng thái của phiên bản.
3. Chọn điều kiện liveness chỉ phản ánh tiến trình cần restart.
4. Chọn điều kiện readiness phù hợp với việc nhận thêm telemetry.
5. Dùng startup probe nếu thời gian khởi động có thể vượt cửa sổ probe thông thường.
6. Không dùng lỗi backend tạm thời làm liveness failure.
7. Cấu hình probe path, port, timeout, period và threshold.
8. Giới hạn truy cập health endpoint bằng network policy.
9. Bật self-telemetry của Collector và dashboard exporter/queue.
10. Tạo canary để kiểm tra end-to-end nếu cần xác nhận dữ liệu đến backend.
11. Thử nghiệm tình huống backend down, queue đầy, Collector restart và cấu hình sai trong staging.
12. Xác nhận mỗi probe tạo ra hành động đúng: restart, loại khỏi Service hay chỉ phát cảnh báo.

## 19. Nguyên tắc vận hành

Liveness cần trả lời liệu Collector có cần được khởi động lại hay không. Readiness cần trả lời liệu instance có nên nhận thêm công việc hay không. Startup probe dành thời gian cho tiến trình khởi động. Không dùng một endpoint với semantics chưa rõ cho cả ba hành động.

Health Check extension giúp kiểm tra trạng thái mà Collector công bố, nhưng không chứng minh telemetry đã được lưu ở backend. Để kiểm tra pipeline, theo dõi receiver/exporter metrics, queue, log và dùng canary telemetry. Phân biệt lỗi tạm thời với lỗi cần can thiệp để tránh restart vô ích và tránh làm mất dữ liệu đang chờ export.

## Tài liệu tham khảo

- [OpenTelemetry Collector — Health Check Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/healthcheckextension)
- [OpenTelemetry Collector — Health Check Extension V2](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/healthcheckv2extension)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Collector — Resiliency](https://opentelemetry.io/docs/collector/resiliency/)
- [Kubernetes — Configure Liveness, Readiness and Startup Probes](https://kubernetes.io/docs/concepts/configuration/liveness-readiness-startup-probes/)

## Kết luận

Liveness, readiness và startup probe quyết định ba hành động khác nhau trong Kubernetes: khởi động lại tiến trình, đưa Pod khỏi Service endpoints hoặc chờ Collector khởi động xong. Health Check extension cung cấp trạng thái Collector theo hợp đồng của phiên bản, nhưng HTTP 200 không chứng minh receiver, processor, exporter và backend đều xử lý thành công telemetry. Hãy tách lỗi tiến trình khỏi lỗi downstream, theo dõi self-telemetry và queue, đồng thời dùng canary để xác nhận đường đi end-to-end khi cần. Cấu hình probe đúng giúp Collector phục hồi có kiểm soát mà không restart chỉ vì backend tạm thời gặp sự cố.
