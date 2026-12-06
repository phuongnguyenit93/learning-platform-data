# Thành phần chẩn đoán như pprof hoặc zPages và giới hạn truy cập

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt pprof và zPages trong OpenTelemetry Collector.
- Giải thích pprof thu thập profile của tiến trình Collector viết bằng Go, không phải profile JVM của ứng dụng Java.
- Nhận biết các thông tin vận hành có thể xuất hiện trong profile và trang chẩn đoán.
- Bật extension có phạm vi trong Collector configuration.
- Giới hạn endpoint chẩn đoán bằng loopback, network policy, proxy xác thực và quyền tối thiểu.
- Chọn cách truy cập tạm thời bằng port-forward hoặc tunnel mà không mở endpoint ra Internet.
- Đánh giá overhead khi thu CPU profile, heap profile hoặc runtime trace.
- Phân biệt công cụ chẩn đoán Collector với Spring Boot Actuator, JFR và công cụ profiling Java.
- Xây dựng quy trình bật, thu thập, lưu trữ và tắt công cụ chẩn đoán an toàn.

## 1. Vì sao Collector cần endpoint chẩn đoán riêng?

OpenTelemetry Collector nhận telemetry từ ứng dụng, xử lý qua processors rồi export đến backend. Khi pipeline có vấn đề, các metrics và logs thông thường đôi khi chưa đủ để giải thích nguyên nhân. Người vận hành có thể cần xem trạng thái nội bộ, phân tích CPU, heap, goroutine hoặc luồng thực thi của chính tiến trình Collector.

Hai extension thường được dùng cho mục đích này:

- **pprof:** cung cấp HTTP endpoints để thu thập profile của tiến trình Collector. Collector được viết bằng Go, vì vậy pprof quan sát runtime Go của Collector.
- **zPages:** cung cấp các trang chẩn đoán nội bộ để quan sát trạng thái service, pipeline và một số thông tin xử lý mà extension hỗ trợ.

Các endpoint này dành cho điều tra vận hành. Chúng không phải OTLP receivers, không thay thế metrics/traces/logs backend và không nên được expose như API công khai.

Một endpoint chẩn đoán có thể tiết lộ cấu trúc triển khai, tên component, stack/function names, trạng thái pipeline và thông tin runtime. Nếu ai cũng truy cập được, kẻ tấn công có thể dùng dữ liệu đó để hiểu cách hệ thống hoạt động hoặc làm tăng tải Collector bằng các yêu cầu profiling.

## 2. Phân biệt pprof và zPages

| Công cụ | Mục đích | Dữ liệu thường quan sát | Khi nên dùng |
|---|---|---|---|
| pprof | Profiling tiến trình Collector | CPU samples, heap/allocation profile, goroutine và runtime trace | CPU tăng, memory tăng, goroutine bất thường hoặc cần phân tích runtime |
| zPages | Xem trạng thái nội bộ của Collector | Service/pipeline/component state và các trang chẩn đoán được phiên bản hỗ trợ | Pipeline không hoạt động như dự kiến, cần xem thông tin nội bộ tại thời điểm sự cố |
| Collector self-telemetry | Theo dõi Collector theo thời gian | Receiver/exporter metrics, queue, CPU, memory và lỗi | Dashboard, alert và theo dõi liên tục |
| Backend traces/metrics/logs | Điều tra hành vi hệ thống | Telemetry đã được export và lưu ở backend | Phân tích request, latency, dependency và lỗi nghiệp vụ |

pprof và zPages bổ sung thông tin cho self-telemetry. Chúng không thay thế dashboard và alert. Nên dùng metrics/logs để phát hiện và khoanh vùng trước, sau đó mở endpoint chẩn đoán khi cần bằng chứng sâu hơn.

## 3. pprof là profiler của tiến trình Collector

OpenTelemetry Collector được triển khai dưới dạng tiến trình Go. pprof extension mở HTTP server cung cấp các profile do Go runtime hỗ trợ.

Một số profile thường dùng:

- **CPU profile:** lấy mẫu hoạt động CPU trong một khoảng thời gian để xác định hàm hoặc đường gọi tiêu tốn CPU.
- **Heap profile:** cho biết phân bổ bộ nhớ và các vị trí cấp phát theo dữ liệu profiler thu thập.
- **Goroutine profile:** hiển thị stack của các goroutine để tìm goroutine bị block, chờ hoặc tăng bất thường.
- **Block profile:** hỗ trợ điều tra thời gian chờ đồng bộ khi được bật và cấu hình phù hợp.
- **Mutex profile:** hỗ trợ tìm contention trên mutex khi được bật và cấu hình phù hợp.
- **Runtime trace:** ghi lại một số sự kiện scheduler, goroutine, GC và runtime trong khoảng thời gian profiling.

Profile thường chứa tên hàm, package, stack trace, thông tin build và cấu trúc thực thi. Heap profile không đồng nghĩa với bản sao toàn bộ giá trị object như JVM heap dump, nhưng vẫn có thể tiết lộ kiến trúc và vị trí cấp phát. Cần kiểm soát file profile như artifact nội bộ.

### 3.1. pprof không profiling JVM

Đây là điểm cần phân biệt khi triển khai OpenTelemetry cho Java/Spring Boot:

- pprof extension trong Collector profiling tiến trình Collector, vốn chạy bằng Go.
- pprof endpoint không tự thu CPU hoặc heap của ứng dụng Spring Boot.
- Muốn phân tích JVM cần dùng công cụ phù hợp như Java Flight Recorder (JFR), JMX, thread dump, heap dump hoặc Java profiler.
- Nếu Collector và ứng dụng chạy trong cùng Pod, profile của Collector vẫn chỉ mô tả tiến trình Collector, trừ khi một công cụ Java riêng được cài và cấu hình trong JVM.

Không dùng profile của Collector để kết luận rằng CPU hoặc heap của ứng dụng Java không có vấn đề. Hãy kiểm tra đúng tiến trình đang tiêu thụ tài nguyên.

## 4. Các endpoint pprof thường gặp

pprof extension thường cung cấp HTTP endpoints theo giao diện Go pprof, ví dụ:

| Endpoint | Mục đích |
|---|---|
| /debug/pprof/ | Danh sách profile được hỗ trợ |
| /debug/pprof/profile | Thu CPU profile trong một khoảng thời gian |
| /debug/pprof/heap | Thu heap profile |
| /debug/pprof/goroutine | Thu goroutine stacks |
| /debug/pprof/block | Xem block profile nếu được bật |
| /debug/pprof/mutex | Xem mutex profile nếu được bật |
| /debug/pprof/trace | Thu runtime trace trong một khoảng thời gian |

Đường dẫn và profile khả dụng phụ thuộc phiên bản Go và Collector distribution. Kiểm tra endpoint thực tế trên phiên bản đang chạy thay vì giả định mọi bản đều có đầy đủ các profile.

CPU profile hoặc runtime trace thường mất một khoảng thời gian để thu thập. Trong thời gian đó, Collector phải thực hiện thêm công việc profiling và tạo artifact. Không chạy nhiều phiên profiling nặng đồng thời trên một instance đang quá tải.

## 5. zPages cung cấp góc nhìn nội bộ

zPages là tập trang HTTP phục vụ quan sát trạng thái bên trong Collector. Tùy phiên bản và component, các trang có thể hiển thị thông tin service, pipeline, extension, feature hoặc trace diagnostics.

zPages hữu ích khi:

- Collector đã chạy nhưng một pipeline không xử lý dữ liệu như mong đợi.
- Cần xác nhận component nào đã được khởi tạo.
- Cần xem trạng thái nội bộ tại thời điểm điều tra.
- Cần thêm bằng chứng để đối chiếu với Collector logs và self-telemetry.

zPages không phải trace backend. Dữ liệu ở đây có phạm vi và thời gian tồn tại theo implementation; không nên coi nó là nơi lưu trữ trace đầy đủ hoặc nguồn dữ liệu lâu dài.

Các trang và nội dung zPages có thể thay đổi theo phiên bản. Một số trang có thể chứa thông tin về hoạt động gần đây hoặc trạng thái component. Hãy kiểm tra tài liệu và hành vi của đúng extension đang triển khai trước khi cấp quyền truy cập.

## 6. Cấu hình pprof và zPages trong Collector

Ví dụ cấu hình hai extension:

~~~yaml
extensions:
  pprof:
    endpoint: 127.0.0.1:1777

  zpages:
    endpoint: 127.0.0.1:55679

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
  extensions: [pprof, zpages]
  pipelines:
    traces:
      receivers: [otlp]
      exporters: [otlp/backend]
~~~

Những điểm cần lưu ý:

- Extension phải được khai báo trong phần extensions và bật trong service.extensions.
- pprof thường có endpoint mặc định trên localhost port 1777.
- zPages thường có endpoint mặc định trên localhost port 55679.
- Ví dụ bind vào 127.0.0.1 để chỉ tiến trình trong cùng network namespace truy cập trực tiếp.
- zPages thường thuộc Collector Contrib distribution; cần xác nhận component có trong binary đang triển khai.
- Schema và mức độ ổn định của extension phụ thuộc phiên bản.

Không copy cấu hình này vào production mà chưa kiểm tra Collector distribution, component availability và schema đúng phiên bản. Việc mở extension không cần thiết cũng tạo thêm bề mặt truy cập.

## 7. Không bind endpoint chẩn đoán ra mọi interface theo mặc định

Một cấu hình như sau có thể làm endpoint lắng nghe trên mọi interface của container:

~~~yaml
extensions:
  pprof:
    endpoint: 0.0.0.0:1777
  zpages:
    endpoint: 0.0.0.0:55679
~~~

Khi đó, endpoint có thể truy cập được từ các Pod hoặc host khác tùy network policy và cấu hình mạng. Nếu Service, Ingress hoặc LoadBalancer vô tình expose các port này, người dùng ngoài phạm vi vận hành có thể truy cập.

Ưu tiên bind loopback khi chỉ cần truy cập từ cùng Pod hoặc qua một tunnel có kiểm soát. Chỉ bind vào Pod interface khi có một đường truy cập quản trị được thiết kế rõ và được giới hạn bằng network policy hoặc proxy bảo mật.

Đổi port sang một số khó đoán không thay thế authentication, authorization hoặc network isolation.

## 8. Mẫu truy cập chỉ qua loopback

Trong một Pod, các container thường chia sẻ network namespace. Một diagnostic sidecar trong cùng Pod có thể truy cập endpoint loopback của Collector nếu thiết kế container/network namespace cho phép.

Một cách khác là dùng port-forward để tạo đường truy cập tạm thời từ máy vận hành:

~~~bash
kubectl -n observability port-forward pod/otel-collector-0 1777:1777 55679:55679
~~~

Sau khi port-forward hoạt động:

- Truy cập pprof qua localhost port 1777 trên máy vận hành.
- Truy cập zPages qua localhost port 55679 trên máy vận hành.
- Chỉ người có quyền Kubernetes phù hợp mới tạo được port-forward.
- Kết thúc phiên port-forward ngay sau khi thu thập đủ bằng chứng.

Port-forward không tự thay thế phân quyền endpoint. Quyền tạo port-forward cần được giới hạn bằng Kubernetes RBAC, và máy vận hành vẫn phải được bảo vệ. Không chia sẻ URL localhost hoặc profile file cho người không có quyền.

## 9. Truy cập qua diagnostic proxy

Trong môi trường có nhu cầu hỗ trợ tập trung, có thể đặt một proxy quản trị trước các endpoint chẩn đoán. Proxy cần cung cấp:

- TLS, tốt nhất là mTLS khi phù hợp với mô hình danh tính.
- Authentication bằng danh tính quản trị được phê duyệt.
- Authorization theo role hoặc nhóm vận hành.
- Audit ai truy cập endpoint nào và vào thời điểm nào.
- Giới hạn thời gian session và tốc độ request.
- Chỉ route đến Collector instance được phép điều tra.

Collector extension không nên được coi là tự có authentication chỉ vì endpoint dùng HTTP. Nếu extension không cung cấp cơ chế xác thực phù hợp, dùng network isolation hoặc proxy bảo mật ở phía trước.

Không đặt endpoint pprof/zPages sau public ingress chỉ dựa vào một URL khó đoán hoặc một shared token đặt trong query string.

## 10. NetworkPolicy giới hạn nguồn truy cập

Nếu endpoint cần lắng nghe trên Pod interface để diagnostic proxy truy cập, có thể giới hạn ingress bằng Kubernetes NetworkPolicy.

Ví dụ chỉ cho phép Pod proxy trong namespace ops truy cập hai port chẩn đoán:

~~~yaml
apiVersion: networking.k8s.io/v1
kind: NetworkPolicy
metadata:
  name: restrict-collector-diagnostics
  namespace: observability
spec:
  podSelector:
    matchLabels:
      app: otel-collector
  policyTypes:
    - Ingress
  ingress:
    - from:
        - namespaceSelector:
            matchLabels:
              kubernetes.io/metadata.name: ops
          podSelector:
            matchLabels:
              app: diagnostic-proxy
      ports:
        - protocol: TCP
          port: 1777
        - protocol: TCP
          port: 55679
~~~

Ví dụ này giả định:

- Collector labels khớp với podSelector.
- Proxy chạy trong namespace ops và có label tương ứng.
- CNI của cluster hỗ trợ NetworkPolicy.
- Endpoint lắng nghe trên interface có thể nhận traffic từ proxy.

NetworkPolicy ở trên không cần thiết cho endpoint chỉ bind 127.0.0.1 và không thể được truy cập qua Pod interface. Nếu cần truy cập qua proxy, bind endpoint vào interface phù hợp rồi giới hạn network path bằng policy. Hãy kiểm tra cả các policy khác và traffic egress trước khi triển khai.

## 11. Giới hạn quyền truy cập bằng Kubernetes RBAC

Với phương án port-forward, người dùng cần quyền tạo port-forward tới Pod. Không nên cấp quyền rộng như cluster-admin chỉ để xem profile.

Thiết kế RBAC nên:

- Chỉ cấp quyền get/list/watch Pod trong namespace vận hành cần thiết.
- Chỉ cấp quyền create trên subresource pods/portforward khi thực sự cần.
- Tránh cấp quyền sửa Deployment hoặc ConfigMap cùng với quyền đọc chẩn đoán nếu nhiệm vụ không yêu cầu.
- Dùng nhóm hoặc role riêng cho người trực vận hành.
- Thu hồi quyền tạm sau khi hoàn tất điều tra.
- Audit các phiên truy cập theo cơ chế logging của cluster.

RBAC kiểm soát ai có thể tạo đường truy cập qua Kubernetes API. Nó không tự xác thực mọi request HTTP nếu endpoint được mở qua một Service khác.

## 12. Giới hạn tài nguyên và thời gian profiling

Profiling có thể tiêu thụ CPU, memory, disk và thời gian xử lý. Đặc biệt:

- CPU profile lấy mẫu trong một khoảng thời gian và có overhead.
- Runtime trace có thể tạo artifact lớn nếu ghi quá lâu.
- Heap profile cần thu thập dữ liệu runtime và có thể làm tăng tải.
- Goroutine profile lớn khi có rất nhiều goroutine.
- Nhiều phiên profile đồng thời có thể làm Collector chậm hơn.

Quy trình an toàn:

1. Bắt đầu từ profile ngắn nhất có thể trả lời câu hỏi.
2. Thu trên một instance đại diện, tránh đồng thời toàn bộ replicas.
3. Ghi lại thời điểm, thời lượng và tải của Collector khi profile.
4. Không chạy CPU profile liên tục như dashboard.
5. Theo dõi CPU/memory trước, trong và sau khi profile.
6. Dừng profiling khi đã có đủ bằng chứng.
7. Lưu artifact ở nơi có quyền truy cập hạn chế và retention ngắn.

Nếu Collector đang gần memory limit hoặc queue đã đầy, profiling nặng có thể làm tình hình xấu hơn. Trong trường hợp đó, ưu tiên self-telemetry và logs để khoanh vùng trước.

## 13. Đọc profile để tìm bottleneck

Khi dùng pprof, câu hỏi cần trả lời phải rõ:

| Triệu chứng | Profile nên xem | Điều cần tìm |
|---|---|---|
| CPU Collector cao | CPU profile | Hàm tiêu tốn CPU, encode/decode, processor hoặc exporter |
| Memory tăng liên tục | Heap profile | Vị trí allocation, object giữ lâu và xu hướng theo thời gian |
| Nhiều goroutine chờ | Goroutine profile | Stack lặp lại, channel wait, network wait hoặc lock |
| Lock contention | Mutex/block profile nếu bật | Điểm đồng bộ gây chờ |
| Scheduler/GC bất thường | Runtime trace | Scheduling, GC pause và hoạt động runtime theo thời gian |

Một profile đơn lẻ là ảnh chụp tại một khoảng thời gian. So sánh nhiều profile trong cùng điều kiện tải có thể hữu ích hơn, nhưng cần tránh thu thập quá thường xuyên và lưu quá nhiều artifact.

Không kết luận memory leak chỉ từ một heap profile lớn. Cần xem xu hướng qua nhiều lần thu thập, workload tương đương và dữ liệu allocation/retention phù hợp.

## 14. Đọc zPages cùng self-telemetry

Khi pipeline có vấn đề, kết hợp nhiều nguồn:

1. Receiver metrics cho biết Collector có nhận dữ liệu hay không.
2. Processor và exporter metrics cho biết dữ liệu có bị xử lý, gửi lỗi hoặc xếp hàng không.
3. Collector logs giải thích lỗi khởi tạo, retry hoặc cấu hình.
4. zPages cung cấp góc nhìn trạng thái nội bộ mà phiên bản hỗ trợ.
5. pprof giúp xác định runtime bottleneck nếu CPU, memory hoặc goroutine bất thường.

Ví dụ, nếu queue tăng và exporter send failures tăng, zPages có thể giúp xác nhận component/pipeline đang hoạt động theo trạng thái nào; pprof có thể cho biết Collector đang tiêu tốn CPU ở đâu. Tuy nhiên, nguyên nhân backend unavailable vẫn cần kiểm tra endpoint, DNS, TLS, credential và quota.

Không dùng zPages như nguồn số liệu lịch sử. Dùng metrics backend để theo dõi xu hướng, alert và so sánh theo thời gian.

## 15. Phân biệt pprof Collector với công cụ JVM

Trong kiến trúc Java/Spring Boot + Collector thường có ít nhất hai tiến trình:

~~~text
Java / Spring Boot JVM
  - JFR
  - JMX
  - thread dump
  - heap dump
  - Java profiler
          |
          | OTLP
          v
OpenTelemetry Collector (Go)
  - pprof extension
  - zPages extension
  - Collector self-telemetry
          |
          v
Telemetry backend
~~~

Nếu CPU của JVM cao nhưng Collector bình thường, pprof Collector không giải thích được bottleneck trong Java code. Dùng JFR hoặc Java profiler trên đúng JVM.

Nếu Collector CPU cao trong khi JVM chỉ gửi lượng telemetry bình thường, pprof có thể giúp tìm processor/exporter hoặc serialization path tiêu tốn CPU.

Khi cả hai cùng cao, thu thập bằng chứng riêng cho từng tiến trình và đồng bộ timestamp để đối chiếu.

## 16. Bảo vệ profile và trang chẩn đoán

Các dữ liệu chẩn đoán cần được bảo vệ như thông tin vận hành nội bộ:

- Profile có thể tiết lộ function names, package, stack và cấu trúc xử lý.
- zPages có thể tiết lộ tên service, pipeline, component và thông tin hoạt động gần đây.
- URL, port và tên extension có thể tiết lộ topology triển khai.
- Profile files có thể được lưu trên máy vận hành hoặc trong support bundle.

Áp dụng:

- Không expose pprof/zPages qua public Ingress hoặc LoadBalancer.
- Giới hạn network bằng loopback, NetworkPolicy hoặc proxy quản trị.
- Xác thực và phân quyền người truy cập.
- Dùng TLS/mTLS trên đường truy cập qua mạng.
- Audit session và thao tác tải profile.
- Đặt retention cho artifact và xóa khi hết mục đích.
- Không đính kèm profile vào ticket công khai.
- Kiểm tra profile trước khi chia sẻ ra ngoài tổ chức.

Nếu một endpoint bị mở công khai, cần đóng đường truy cập, xem access logs nếu có, xác định thời gian phơi lộ và đánh giá artifact đã bị truy cập hay chưa.

## 17. Không dùng endpoint chẩn đoán làm health check

pprof và zPages không thay thế Health Check extension hoặc Kubernetes probes.

| Thành phần | Mục đích |
|---|---|
| Liveness probe | Xác định tiến trình có cần restart hay không |
| Readiness probe | Xác định Pod có nên nhận traffic mới hay không |
| Health Check extension | Báo trạng thái health theo hợp đồng của Collector version |
| pprof | Thu thập profile runtime |
| zPages | Xem thông tin chẩn đoán nội bộ |
| Self-telemetry | Theo dõi throughput, queue, lỗi và tài nguyên theo thời gian |

Không gọi endpoint pprof liên tục để kiểm tra liveness. Việc tạo profile là thao tác tốn tài nguyên và không phản ánh trực tiếp khả năng nhận/export telemetry.

## 18. Quy trình bật chẩn đoán có kiểm soát

Khi cần điều tra Collector:

1. Ghi rõ triệu chứng và câu hỏi cần trả lời.
2. Kiểm tra self-telemetry và logs hiện có.
3. Xác định cần pprof hay zPages; không bật cả hai nếu một công cụ đã đủ.
4. Kiểm tra extension có trong distribution và schema đúng phiên bản.
5. Bật endpoint chỉ trên loopback hoặc đường quản trị đã được giới hạn.
6. Xác nhận RBAC, NetworkPolicy hoặc proxy chỉ cho người được phép truy cập.
7. Thu thập profile trong thời lượng ngắn và trên instance phù hợp.
8. Ghi lại timestamp, tải, replica và cấu hình khi thu thập.
9. Phân tích artifact trong môi trường được bảo vệ.
10. Tắt extension hoặc đóng đường truy cập tạm khi kết thúc.
11. Xóa artifact không còn cần thiết theo retention.
12. Ghi lại phát hiện và chuyển kết quả thành dashboard, alert hoặc cấu hình ổn định nếu phù hợp.

Không bật endpoint trên toàn bộ Collector fleet chỉ để điều tra một replica. Chọn instance có triệu chứng và có khả năng thu thập bằng chứng đại diện.

## 19. Kiểm thử giới hạn truy cập

Trước khi đưa cấu hình vào production, kiểm tra:

| Kiểm tra | Kết quả mong đợi |
|---|---|
| Truy cập từ cùng Pod hoặc đường quản trị được phép | Kết nối thành công |
| Truy cập từ Pod ứng dụng thông thường | Bị chặn nếu không thuộc nhóm được phép |
| Truy cập từ namespace không được phép | Bị NetworkPolicy hoặc proxy từ chối |
| Truy cập từ Internet/public ingress | Không có route đến endpoint |
| Người dùng không có quyền port-forward | Kubernetes API từ chối |
| Người dùng không có quyền proxy | Proxy từ chối và ghi audit |
| Thu profile ngắn | Artifact được tạo và có thể phân tích |
| Kết thúc phiên chẩn đoán | Tunnel/proxy session đóng, endpoint tạm được tắt nếu không còn cần |

Kiểm thử cả đường được phép và đường bị từ chối. Một endpoint hoạt động từ máy vận hành không chứng minh nó đã được giới hạn đúng.

## 20. Các lỗi thường gặp

| Biểu hiện | Nguyên nhân có thể | Hướng xử lý |
|---|---|---|
| Không truy cập được pprof | Extension chưa được bật hoặc port sai | Kiểm tra extensions và service.extensions |
| Không có zPages trong binary | Dùng distribution không chứa component | Dùng distribution có component hoặc build phù hợp |
| pprof cho thấy Collector CPU cao nhưng JVM bình thường | Bottleneck ở Collector | Xem CPU profile và pipeline components |
| JVM CPU cao nhưng pprof Collector bình thường | Đang profile nhầm tiến trình | Dùng JFR hoặc Java profiler trên JVM |
| Endpoint truy cập được từ mạng ngoài | Bind mọi interface hoặc Service/Ingress expose port | Đóng route, bind loopback hoặc giới hạn bằng policy/proxy |
| Profiling làm Collector chậm thêm | Profile quá lâu hoặc quá nhiều phiên đồng thời | Giảm thời lượng và chỉ thu trên một replica |
| Profile không đủ dữ liệu | Thu quá ngắn hoặc sai profile type | Chọn profile theo giả thuyết và thu lại có kiểm soát |
| zPages không hiển thị dữ liệu mong đợi | Khác biệt phiên bản hoặc component chưa phát trạng thái | Kiểm tra tài liệu và hỗ trợ của component |
| Profile bị chia sẻ ngoài phạm vi | Artifact không có retention/access policy | Giới hạn storage, audit và quy trình chia sẻ |
| NetworkPolicy không chặn được truy cập | CNI không hỗ trợ hoặc selector sai | Xác minh CNI, labels và policy thực tế |

## 21. Nguyên tắc áp dụng cho Java/Spring Boot

pprof và zPages phục vụ chẩn đoán tiến trình và pipeline của Collector. pprof phân tích runtime Go của Collector; zPages cung cấp góc nhìn nội bộ mà extension hỗ trợ. Chúng không profile JVM của ứng dụng Java. Với JVM, dùng JFR, JMX, thread/heap dump hoặc Java profiler phù hợp.

Giữ endpoint chẩn đoán trên loopback nếu có thể. Nếu cần truy cập từ xa, dùng port-forward hoặc diagnostic proxy có TLS, xác thực, phân quyền và audit; giới hạn nguồn bằng NetworkPolicy và không expose qua public Ingress. Thu profile ngắn, trên đúng instance, lưu ở nơi được bảo vệ và đóng đường truy cập khi hoàn tất.

## Tài liệu tham khảo

- [OpenTelemetry Collector — pprof Extension](https://github.com/open-telemetry/opentelemetry-collector/tree/main/extension/pprofextension)
- [OpenTelemetry Collector Contrib — zPages Extension](https://github.com/open-telemetry/opentelemetry-collector-contrib/tree/main/extension/zpagesextension)
- [Go — net/http/pprof](https://pkg.go.dev/net/http/pprof)
- [Go — runtime/pprof](https://pkg.go.dev/runtime/pprof)
- [Kubernetes — Network Policies](https://kubernetes.io/docs/concepts/services-networking/network-policies/)
- [Kubernetes — RBAC](https://kubernetes.io/docs/reference/access-authn-authz/rbac/)
- [Kubernetes — Port Forwarding](https://kubernetes.io/docs/reference/kubectl/generated/kubectl_port-forward/)
- [OpenJDK — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/flight-recorder-api-programmers-guide.pdf)

## Kết luận

pprof và zPages là các công cụ chẩn đoán nội bộ của OpenTelemetry Collector. pprof thu profile runtime Go của Collector, còn zPages cung cấp các trang quan sát trạng thái service và pipeline theo khả năng của phiên bản. Chúng không thay thế self-telemetry, health checks hoặc công cụ profiling JVM. Hãy chỉ bật extension cần thiết, bind loopback khi có thể, giới hạn truy cập từ xa bằng RBAC, NetworkPolicy hoặc proxy xác thực, thu profile trong thời gian ngắn và bảo vệ artifact. Endpoint chẩn đoán chỉ nên mở trong phạm vi và thời hạn cần thiết cho một cuộc điều tra cụ thể.
