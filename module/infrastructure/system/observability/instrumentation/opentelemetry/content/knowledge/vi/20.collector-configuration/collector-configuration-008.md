# Extension cho tác vụ hỗ trợ ngoài luồng xử lý dữ liệu

OpenTelemetry Collector không chỉ nhận traces, metrics và logs rồi chuyển tới backend. Trong vận hành, Collector còn cần endpoint health check để nền tảng biết tiến trình có hoạt động hay không, công cụ chẩn đoán để kiểm tra bộ nhớ và trạng thái nội bộ, cơ chế lưu queue xuống đĩa để chịu restart, hoặc extension xác thực để bảo vệ kết nối OTLP.

Các chức năng hỗ trợ này thường được cung cấp qua **extension**. Extension là component được khai báo ở cấp Collector và kích hoạt trong phần **service.extensions**. Nó có thể mở endpoint quản trị, cung cấp storage cho exporter hoặc cung cấp authenticator cho receiver/exporter. Extension không phải receiver, processor hay exporter trong pipeline telemetry; pipeline chỉ tham chiếu extension khi cần một chức năng cụ thể.

Trong module **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, Collector là điểm tiếp nhận và định tuyến telemetry từ các ứng dụng Java/Spring Boot. Extension giúp vận hành Collector an toàn và ổn định: theo dõi tình trạng, điều tra sự cố, bảo vệ ingest và duy trì queue khi backend tạm thời không sẵn sàng.

## 1. Extension nằm ở đâu trong cấu hình Collector?

Cấu hình Collector thường có các phần cấp cao:

- **receivers**: nhận telemetry từ ứng dụng hoặc Collector khác.
- **processors**: xử lý telemetry trong pipeline.
- **exporters**: gửi telemetry tới backend hoặc đích tiếp theo.
- **connectors**: nối các pipeline hoặc chuyển đổi dữ liệu giữa tín hiệu theo chức năng component.
- **extensions**: khai báo component hỗ trợ như health check, pprof, zPages, storage hoặc authenticator.
- **service**: bật pipeline và extension, đồng thời cấu hình telemetry nội bộ của Collector.

Một extension chỉ được khai báo trong **extensions** chưa chắc đã chạy. Nó cần được liệt kê trong **service.extensions**:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [health_check, pprof]
~~~

Phần **extensions** mô tả cấu hình component; **service.extensions** yêu cầu Collector khởi tạo và quản lý vòng đời của component đó. Nếu extension không nằm trong danh sách kích hoạt, endpoint hoặc chức năng tương ứng sẽ không được khởi động.

## 2. Extension khác receiver, processor và exporter thế nào?

| Component | Vai trò | Có nằm trong pipeline tín hiệu? | Ví dụ |
|---|---|---|---|
| Receiver | Nhận telemetry | Có | OTLP receiver |
| Processor | Xử lý telemetry đã nhận | Có | batch, memory_limiter |
| Exporter | Gửi telemetry đi | Có | OTLP exporter |
| Connector | Kết nối hoặc chuyển dữ liệu giữa pipeline | Có, ở vai trò nối pipeline | spanmetrics connector |
| Extension | Hỗ trợ Collector hoặc cung cấp dịch vụ dùng chung | Không trực tiếp | health_check, pprof, file_storage, authenticator |

Ví dụ, **health_check** không lọc hoặc biến đổi spans. Nó mở endpoint để hệ thống quản lý kiểm tra Collector. **file_storage** không phải exporter; exporter có thể tham chiếu storage extension để lưu queue. Authenticator extension không phải receiver; receiver hoặc exporter tham chiếu nó để xác thực kết nối.

## 3. Health Check extension

**health_check** cung cấp HTTP endpoint để hệ thống quản lý kiểm tra Collector có thể phản hồi hay không. Kubernetes liveness/readiness probe, load balancer hoặc hệ thống giám sát có thể gọi endpoint này.

Ví dụ cấu hình:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

service:
  extensions: [health_check]
~~~

Khi extension hoạt động, có thể kiểm tra endpoint từ cùng network namespace hoặc qua service quản trị được cho phép. Với Kubernetes, probe thường gọi HTTP endpoint trên port **13133** của container.

Health check cho biết trạng thái mà extension công bố; nó không tự chứng minh mọi pipeline đều gửi telemetry tới backend thành công. Một Collector có thể trả lời health endpoint nhưng exporter đang retry hoặc backend đang lỗi. Vì vậy, cần kết hợp health check với metrics nội bộ, log lỗi exporter và kiểm tra end-to-end.

### Liveness và readiness không hoàn toàn giống nhau

- **Liveness:** tiến trình có còn hoạt động và có cần khởi động lại khi bị kẹt hay không.
- **Readiness:** instance có sẵn sàng nhận thêm telemetry từ upstream hay không.

Không nên cấu hình liveness quá nhạy với lỗi backend tạm thời. Nếu backend mất kết nối trong vài phút, Collector vẫn có thể hoạt động và giữ queue; restart liên tục có thể làm tình hình xấu hơn. Readiness policy cần phù hợp với kiến trúc: nếu Collector có thể nhận và buffer telemetry khi backend lỗi, không nhất thiết đánh dấu nó unready ngay khi exporter retry.

Các tùy chọn health check nâng cao và cách biểu diễn trạng thái pipeline thay đổi theo phiên bản extension. Kiểm tra schema của bản Collector đang triển khai trước khi bật kiểm tra pipeline hoặc đặt ngưỡng lỗi exporter.

## 4. pprof extension để chẩn đoán hiệu năng Collector

**pprof** mở endpoint profiling của tiến trình Collector. Nó hỗ trợ thu thập thông tin CPU profile, heap profile, goroutine và các thống kê runtime để điều tra khi Collector tăng CPU, dùng nhiều bộ nhớ hoặc có nhiều goroutine.

Ví dụ:

~~~yaml
extensions:
  pprof:
    endpoint: 127.0.0.1:1777

service:
  extensions: [pprof]
~~~

Endpoint được bind vào loopback để chỉ có thể truy cập từ cùng host/container network namespace. Nếu cần truy cập từ xa, nên dùng một đường quản trị có xác thực, firewall hoặc port-forward có kiểm soát thay vì mở trực tiếp endpoint profiling ra Internet.

Một quy trình điều tra CPU/memory có thể gồm:

1. Xác nhận Collector đang gặp vấn đề qua metrics nội bộ và host metrics.
2. Thu thập profile trong một khoảng thời gian ngắn, có ghi lại tải và thời điểm.
3. So sánh profile với trạng thái bình thường hoặc lần đo trước.
4. Xác định component, pipeline hoặc hoạt động chiếm tài nguyên.
5. Tắt endpoint profiling hoặc giới hạn quyền truy cập sau khi điều tra.

Profile có thể chứa tên hàm, package, đường dẫn và thông tin nội bộ của tiến trình. Xử lý file profile như dữ liệu vận hành nhạy cảm.

## 5. zPages extension để xem trạng thái nội bộ

**zpages** cung cấp các trang chẩn đoán runtime của Collector, hữu ích khi cần xem trạng thái pipeline, spans hoặc hoạt động nội bộ mà không phải truy vấn backend telemetry. Đây là công cụ hỗ trợ điều tra nhanh trong môi trường phát triển hoặc mạng quản trị.

Ví dụ:

~~~yaml
extensions:
  zpages:
    endpoint: 127.0.0.1:55679

service:
  extensions: [zpages]
~~~

zPages không thay thế backend observability và không nên được xem là nơi lưu trữ telemetry. Dữ liệu hiển thị phục vụ chẩn đoán tại Collector đang chạy; nó có thể mất khi tiến trình restart và không thay thế trace backend hoặc dashboard metrics.

Giữ endpoint trên loopback hoặc mạng quản trị riêng. Không expose zPages qua ingress công khai nếu chưa có lớp xác thực và kiểm soát truy cập phù hợp.

## 6. So sánh health_check, pprof và zPages

| Extension | Câu hỏi được trả lời | Cách dùng |
|---|---|---|
| health_check | Collector có phản hồi theo health contract không? | Liveness/readiness probe và health monitoring |
| pprof | CPU, heap hoặc goroutine đang được sử dụng ra sao? | Profiling khi điều tra hiệu năng |
| zpages | Collector đang quan sát trạng thái nội bộ nào? | Chẩn đoán pipeline và hoạt động runtime |

Ba extension có thể cùng được bật, nhưng không phải tất cả đều cần mở trên mọi môi trường. Health check thường có ích cho triển khai production; pprof và zPages nên được giới hạn vào interface quản trị, chỉ mở khi cần hoặc được bảo vệ bằng network policy.

## 7. File storage extension cho queue bền vững

Một số exporter có sending queue trong bộ nhớ. Nếu Collector restart hoặc mất điện, dữ liệu còn trong queue RAM có thể mất. **file_storage** cung cấp storage dựa trên đĩa để component khác sử dụng, chẳng hạn exporter sending queue. Đây là extension cung cấp storage backend; nó không tự nhận telemetry hoặc tự gửi dữ liệu.

Ví dụ khai báo storage extension:

~~~yaml
extensions:
  file_storage/queue:
    directory: /var/lib/otelcol/queue
    timeout: 1s

service:
  extensions: [file_storage/queue]
~~~

Exporter có thể tham chiếu storage extension đó cho sending queue:

~~~yaml
exporters:
  otlp:
    endpoint: traces-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage/queue
    retry_on_failure:
      enabled: true
~~~

Tên extension trong trường **storage** phải khớp component ID đã khai báo, gồm cả phần tên instance nếu có. Cú pháp queue/storage và các trường retry phụ thuộc phiên bản Collector và exporter; xác nhận schema của distribution đang dùng.

### Những điều cần lưu ý với file storage

- Thư mục phải tồn tại hoặc được Collector tạo theo quyền của process; user chạy Collector cần quyền đọc/ghi.
- Dùng volume bền vững nếu cần giữ queue qua container replacement; filesystem ephemeral không bảo đảm dữ liệu tồn tại sau khi pod bị thay thế.
- Theo dõi dung lượng đĩa và đặt giới hạn/quy trình dọn dẹp phù hợp.
- Tránh để nhiều Collector instance cùng ghi một thư mục storage không hỗ trợ chia sẻ.
- Có kế hoạch backup/restore nếu dữ liệu queue có yêu cầu vận hành đặc biệt.
- File queue giúp chịu restart và backend outage trong giới hạn cấu hình, không bảo đảm exactly-once delivery.

File storage không thay thế queue capacity, retry policy hoặc backpressure. Nếu backend ngừng hoạt động lâu hơn khả năng chứa của volume, queue vẫn có thể đầy và telemetry mới có thể bị từ chối hoặc mất.

## 8. Authenticator extension

Một số extension cung cấp authenticator để receiver xác minh client hoặc exporter xác thực với backend. Ví dụ, **bearertokenauth** có thể kiểm tra bearer token ở phía nhận hoặc gắn token khi gửi đi, tùy cách tích hợp.

Mô hình khái quát:

~~~mermaid
flowchart LR
    A[Java Agent] -->|OTLP + Authorization| B[OTLP receiver]
    C[Authenticator extension] --> B
    B --> D[Traces / Metrics / Logs pipelines]
~~~

Ví dụ cấu hình minh họa receiver dùng authenticator:

~~~yaml
extensions:
  bearertokenauth:
    scheme: Bearer
    token: ${env:OTEL_INGEST_TOKEN}

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
        auth:
          authenticator: bearertokenauth

service:
  extensions: [bearertokenauth]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [otlp]
~~~

Ví dụ giả định Collector distribution có **bearertokenauth** và phiên bản hỗ trợ cấu hình này. Không ghi token trực tiếp vào file cấu hình được commit; dùng environment/secret injection. Cú pháp xác thực và vị trí gắn authenticator cần đối chiếu đúng component version.

Authenticator không tự tạo TLS. Nếu token được truyền qua mạng, dùng TLS để bảo vệ credential. Đồng thời cần policy về issuer, thời hạn, quyền, tenant và rate limit; xác minh token thành công không đồng nghĩa client được quyền gửi mọi loại telemetry.

## 9. Extension và pipeline tham chiếu lẫn nhau

Extension có thể được dùng theo hai cách:

1. **Được bật cho Collector:** liệt kê trong **service.extensions** để Collector khởi tạo và quản lý lifecycle.
2. **Được component khác tham chiếu:** ví dụ exporter dùng **file_storage/queue** cho sending queue hoặc receiver dùng authenticator để xác thực request.

Vì vậy, cấu hình extension thường cần cả khai báo component lẫn bật trong **service.extensions**. Nếu component khác tham chiếu extension nhưng extension không được khởi tạo, Collector có thể từ chối cấu hình khi khởi động.

Không đưa extension vào danh sách **processors** hoặc **exporters** của pipeline. Pipeline chỉ liệt kê component đúng vai trò của nó.

## 10. Một cấu hình Collector kết hợp các extension hỗ trợ

Ví dụ dưới đây minh họa Collector nhận OTLP, batch traces và export tới backend, đồng thời bật health check, pprof, zPages và file storage cho exporter queue:

~~~yaml
extensions:
  health_check:
    endpoint: 0.0.0.0:13133

  pprof:
    endpoint: 127.0.0.1:1777

  zpages:
    endpoint: 127.0.0.1:55679

  file_storage/queue:
    directory: /var/lib/otelcol/queue
    timeout: 1s

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317

processors:
  memory_limiter:
    check_interval: 1s
    limit_mib: 1024
  batch:
    timeout: 5s

exporters:
  otlp:
    endpoint: traces-backend:4317
    sending_queue:
      enabled: true
      storage: file_storage/queue
    retry_on_failure:
      enabled: true

service:
  extensions: [health_check, pprof, zpages, file_storage/queue]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [memory_limiter, batch]
      exporters: [otlp]
~~~

Đây là ví dụ minh họa component topology, không phải cấu hình production hoàn chỉnh. Nó chỉ khai báo pipeline traces; nếu ứng dụng gửi metrics và logs, cần pipeline tương ứng. Backend endpoint, TLS/authentication, queue limits và retry settings cần được bổ sung theo môi trường. Các extension phải có trong Collector distribution đang chạy; không phải bản build nào cũng đóng gói mọi component.

## 11. Vòng đời extension

Collector khởi tạo các extension được bật khi service khởi động. Một số extension mở listener hoặc chuẩn bị tài nguyên; một số khác cung cấp storage/authenticator cho component khác. Khi Collector dừng, extension được gọi shutdown để đóng listener và giải phóng tài nguyên.

Điều này có nghĩa:

- Endpoint health/pprof/zPages chỉ hoạt động khi extension được kích hoạt và startup thành công.
- Port đã được một process khác chiếm có thể làm Collector không khởi động được.
- Thư mục file storage không có quyền ghi có thể khiến exporter không khởi tạo được.
- Secret hoặc certificate thiếu có thể làm authenticator/TLS component lỗi startup.
- Shutdown không đúng cách có thể ảnh hưởng queue đang ghi hoặc listener còn mở.

Kiểm tra log startup của Collector để xác nhận extension đã được khởi tạo. Đừng chỉ kiểm tra file YAML có chứa tên extension.

## 12. Bảo vệ endpoint quản trị

Health, profiling và debug endpoint có thể tiết lộ thông tin nội bộ hoặc làm tăng rủi ro vận hành nếu mở công khai.

Các nguyên tắc:

- Bind pprof và zPages vào **127.0.0.1** nếu chỉ cần truy cập nội bộ host/container.
- Nếu cần truy cập từ xa, đặt sau mạng quản trị riêng, port-forward có kiểm soát hoặc proxy có authentication.
- Chỉ expose health check qua service/port cần thiết cho probe.
- Dùng NetworkPolicy/firewall để giới hạn nguồn truy cập.
- Không đưa pprof/zPages vào public ingress.
- Theo dõi ai truy cập endpoint quản trị và trong thời gian nào.
- Tắt hoặc giới hạn endpoint debug sau khi kết thúc điều tra nếu không cần thường trực.

Health check endpoint cũng không nên được dùng như endpoint ingest. Tách port quản trị khỏi port OTLP để policy mạng rõ ràng.

## 13. Quyền file và dung lượng cho file_storage

File storage extension chạy với quyền của process Collector. Trong container, thư mục cần nằm trên volume có quyền ghi cho user/group của Collector. Nếu volume đầy hoặc filesystem chuyển sang read-only, exporter queue có thể không ghi thêm dữ liệu.

Theo dõi:

- Dung lượng volume và tốc độ tăng queue.
- Số phần tử queue và lỗi ghi storage nếu component cung cấp metric.
- Thời gian backend outage có thể chịu được theo capacity thực tế.
- Hành vi sau restart và khả năng tiếp tục đọc queue.
- Disk I/O latency và ảnh hưởng tới tiến trình Collector.

Không đặt queue storage trên thư mục tạm nếu kỳ vọng dữ liệu sống qua pod replacement. Không mount cùng một thư mục queue vào nhiều Collector replicas trừ khi storage implementation được thiết kế và hỗ trợ cho truy cập đồng thời.

## 14. Kiểm tra component có trong Collector distribution

Collector có nhiều distribution như core, contrib hoặc bản build tùy chỉnh. Một extension có thể tồn tại trong tài liệu nhưng không có trong binary đang chạy.

Trước khi dùng:

1. Xác định tên và phiên bản Collector image/binary.
2. Kiểm tra danh sách components được đóng gói trong distribution.
3. Xác nhận extension type và config schema đúng phiên bản.
4. Kiểm tra component ID khi có nhiều instance cùng loại.
5. Chạy validation/config check bằng chính binary sẽ triển khai.
6. Thử startup trong môi trường staging và kiểm tra endpoint/extension behavior.

Nếu cần extension không có sẵn, chọn distribution chứa component hoặc build Collector tùy chỉnh. Tránh đổi image sang contrib một cách không kiểm soát; cần pin version và rà soát component set để giảm bề mặt triển khai.

## 15. Troubleshooting extension

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
|---|---|---|
| Health endpoint không phản hồi | Extension chưa bật hoặc port không bind | Kiểm tra **service.extensions**, startup logs và listener |
| Kubernetes probe restart Collector liên tục | Liveness quá nhạy hoặc endpoint sai | Kiểm tra probe path/port và phân biệt liveness/readiness |
| pprof không truy cập được | Bind loopback hoặc port-forward sai | Kiểm tra network namespace và địa chỉ bind |
| zPages trả connection refused | Extension chưa được bật hoặc component không có trong distribution | Kiểm tra binary component list và service config |
| Collector không khởi động vì storage | Thư mục thiếu, quyền sai hoặc volume read-only | Kiểm tra mount, UID/GID và filesystem |
| Queue không tồn tại sau pod replacement | Dùng ephemeral filesystem | Dùng persistent volume phù hợp |
| Exporter báo không tìm thấy storage | Storage extension ID sai hoặc chưa được kích hoạt | So sánh component ID và **service.extensions** |
| OTLP trả 401 | Authenticator không khớp header/token | Kiểm tra scheme, secret và auth policy |
| OTLP trả 403 | Client hợp lệ nhưng thiếu quyền | Kiểm tra authorization/tenant policy |
| Collector mở port quản trị ra ngoài | Bind **0.0.0.0** hoặc Service expose quá rộng | Thu hẹp bind address và NetworkPolicy |

## 16. Kiểm thử extension trước khi triển khai

Một checklist thực tế:

1. Kiểm tra cấu hình bằng đúng Collector binary và distribution.
2. Khởi động Collector trong môi trường thử nghiệm, xác nhận extension startup thành công.
3. Gọi health endpoint và xác nhận probe trả trạng thái mong đợi.
4. Kiểm tra pprof/zPages chỉ truy cập được từ mạng quản trị.
5. Thử export khi backend tạm thời không sẵn sàng và quan sát file-backed queue.
6. Restart Collector có kiểm soát và xác nhận queue được phục hồi theo kỳ vọng.
7. Thử thiếu quyền ghi hoặc volume đầy trong môi trường test để hiểu failure mode.
8. Gửi request OTLP thiếu token, token sai và token hợp lệ để xác minh authentication.
9. Kiểm tra endpoint quản trị không bị expose qua ingress công khai.
10. Theo dõi metrics/logs nội bộ sau khi triển khai để xác nhận extension không gây tải bất thường.

## 17. Quy trình lựa chọn và vận hành extension

1. Xác định nhu cầu: health monitoring, profiling, runtime diagnostics, persistent queue hay authentication.
2. Chọn extension đúng chức năng; không dùng extension thay thế receiver/processor/exporter.
3. Kiểm tra component có trong Collector distribution và version đã pin.
4. Khai báo trong **extensions** và kích hoạt trong **service.extensions**.
5. Nếu component khác tham chiếu extension, dùng đúng component ID trong cấu hình tham chiếu.
6. Giới hạn endpoint quản trị bằng bind address, network policy và authentication.
7. Với file storage, dùng volume bền vững, quyền file phù hợp và theo dõi dung lượng.
8. Với authenticator, quản lý token/certificate như secret và xác định authorization policy.
9. Kiểm thử startup, health, export, restart và shutdown.
10. Theo dõi log/metrics của Collector và rà soát lại endpoint quản trị định kỳ.

Với **OBSERVABILITY_INSTRUMENTATION_OPENTELEMETRY**, extension bổ sung năng lực vận hành cho Collector bên cạnh pipeline traces, metrics và logs. Health check hỗ trợ probe; pprof và zPages hỗ trợ chẩn đoán; file_storage giúp exporter queue chịu được restart trong giới hạn; authenticator bảo vệ ranh giới ingest/export. Khi extension được khai báo, kích hoạt, giới hạn truy cập và kiểm thử theo đúng Collector distribution, hệ thống có thể vận hành Collector an toàn và dễ điều tra hơn.
