# Tách lưu lượng đọc, ghi và phạm vi ảnh hưởng khi thành phần lỗi

Jaeger phục vụ hai nhóm hoạt động có đặc điểm tải khác nhau. Lưu lượng **ghi** đưa span từ ứng dụng vào pipeline OTLP, xử lý và lưu trữ. Lưu lượng **đọc** đến từ Jaeger UI, Query API, dashboard và công cụ điều tra để tìm trace đã lưu. Nếu hai nhóm hoạt động dùng chung một tiến trình hoặc tài nguyên, truy vấn nặng có thể cạnh tranh CPU, bộ nhớ và kết nối với ingest. Một lỗi hoặc đợt quá tải cũng có thể ảnh hưởng đồng thời đến cả hai.

Jaeger v2 dựa trên các thành phần OpenTelemetry Collector và cấu hình để ghép receiver, processor, exporter, storage và query extension. Có thể chạy nhiều vai trò trong cùng một tiến trình, hoặc triển khai các tiến trình/workload riêng để cô lập tài nguyên và vòng đời. Mục tiêu của việc tách là kiểm soát phạm vi ảnh hưởng: sự cố ở query không làm dừng ingest, sự cố ở ingest không làm mất khả năng đọc trace cũ, và việc mở rộng một phía không buộc phải mở rộng phía còn lại. Mức độ cô lập cuối cùng vẫn phụ thuộc vào các dịch vụ dùng chung, đặc biệt là storage, mạng và hạ tầng Kubernetes.

## 1. Hai luồng lưu lượng có đặc điểm khác nhau

### Luồng ghi: ingest trace

Ứng dụng đã instrument bằng OpenTelemetry tạo span và export qua OTLP. Request đi đến receiver của Jaeger v2 hoặc collector upstream, qua processor được cấu hình, rồi đến storage exporter và backend lưu trace.

```text
Ứng dụng / OpenTelemetry SDK
          |
          | OTLP gRPC hoặc HTTP
          v
Load balancer / Kubernetes Service
          |
          v
Jaeger v2 ingest Pods
  receiver -> processors -> storage exporter
                              |
                              v
                         Trace storage
```

Lưu lượng ghi thường có đặc điểm:

- Đến liên tục từ nhiều ứng dụng, thường tăng theo số request và số span được tạo.
- Nhạy với khả năng tiếp nhận ổn định, thời gian xử lý và khả năng ghi của storage.
- Có thể tạo burst khi nhiều dịch vụ cùng export hoặc khi ứng dụng khôi phục sau gián đoạn.
- Cần kiểm soát backpressure, hàng đợi, retry và giới hạn bộ nhớ để tránh làm cạn tài nguyên collector.
- Nếu span bị loại tại SDK, processor hoặc sampling policy, chúng sẽ không có mặt trong storage để query.

### Luồng đọc: truy vấn trace

Người dùng mở Jaeger UI hoặc một hệ thống gọi Query API. Query service phân tích bộ lọc, đọc dữ liệu từ storage và trả kết quả cho client.

```text
Người vận hành / Dashboard / Công cụ điều tra
                    |
                    | HTTP: UI hoặc Query API
                    v
          Ingress / API gateway
                    |
                    v
             Query Service Pods
                    |
                    | Storage reader
                    v
               Trace storage
```

Lưu lượng đọc thường có đặc điểm:

- Có thể tăng đột biến khi nhiều người điều tra cùng một sự cố hoặc dashboard làm mới đồng thời.
- Một truy vấn có time range rộng, ít bộ lọc hoặc trả nhiều span có thể tốn CPU, bộ nhớ và I/O.
- Đọc cùng lúc nhiều trace có thể tạo nhiều request đến storage.
- Người dùng thường nhạy với latency và khả năng phản hồi của UI/API.
- Truy vấn không tạo lại span đã mất và không đọc được dữ liệu chưa được ghi hoặc đã hết retention.

Hai luồng khác nhau về hướng dữ liệu, giao thức, kiểu tải và cách mở rộng. Chúng có thể dùng chung backend storage, nhưng nên có khả năng điều chỉnh tài nguyên và vận hành độc lập khi tải hoặc yêu cầu sẵn sàng đòi hỏi.

## 2. Tách vai trò trong Jaeger v2

Jaeger v2 dùng cấu hình Collector để kích hoạt các component cần thiết. Một tiến trình có thể chạy pipeline trace với OTLP receiver, processor và storage exporter, đồng thời bật query extension để phục vụ UI/API. Mô hình gộp phù hợp cho môi trường thử nghiệm, cài đặt nhỏ hoặc nơi đơn giản hóa vận hành quan trọng hơn cô lập tải.

Khi cần tách đọc và ghi, triển khai các nhóm tiến trình Jaeger v2 theo vai trò:

| Vai trò | Thành phần cần có | Trách nhiệm |
|---|---|---|
| Ingest | OTLP receiver, processors, storage exporter và các extension cần cho pipeline | Nhận, xử lý và ghi span |
| Query | Query extension và storage reader tương ứng; UI/API theo cấu hình | Tìm kiếm và trả trace đã lưu |
| Storage | Backend lưu trữ và các dịch vụ phụ trợ của backend | Lưu dữ liệu, chỉ mục và phục vụ đọc/ghi |

Mỗi tiến trình chỉ nên bật các component cần cho vai trò được giao. Điều này giúp tránh tình trạng mọi Pod đều vừa nhận OTLP vừa phục vụ query, khiến việc scale query vô tình nhân đôi ingest endpoint và tài nguyên ghi. Tên component, extension, exporter và cấu trúc cấu hình phải theo đúng Jaeger v2 distribution đang dùng; không sao chép cấu hình từ Jaeger phiên bản cũ mà chưa kiểm tra tính tương thích.

### Mô hình gộp và mô hình tách

```text
MÔ HÌNH GỘP
OTLP ---> [Jaeger v2: ingest + query] ---> Storage
                  ^
                  |
              UI / API

MÔ HÌNH TÁCH
OTLP ---> [Ingest Deployment] ---------> Storage

UI / API ---> [Query Deployment] ------> Storage
```

| Tiêu chí | Gộp ingest và query | Tách ingest và query |
|---|---|---|
| Triển khai | Ít workload và Service hơn | Nhiều workload và cấu hình hơn |
| Cạnh tranh tài nguyên | Đọc và ghi có thể tranh CPU, bộ nhớ, I/O | Có thể đặt resource budget riêng |
| Mở rộng | Scale cả tiến trình dù chỉ một phía tăng tải | Scale ingest và query độc lập |
| Sự cố tiến trình | Một lần restart có thể làm gián đoạn cả đọc và ghi | Sự cố một Deployment ít ảnh hưởng trực tiếp đến Deployment còn lại |
| Storage | Dùng chung backend | Thường vẫn dùng chung backend |
| Vận hành | Đơn giản hơn ở quy mô nhỏ | Cần quản lý endpoint, cấu hình và chính sách giữa các nhóm |

Tách workload không có nghĩa phải tách storage thành hai hệ thống độc lập. Thông thường ingest ghi và query đọc cùng một logical trace store. Có thể dùng cụm backend có khả năng mở rộng đọc/ghi riêng, nhưng phải tuân theo mô hình consistency, replication và hỗ trợ reader/writer của backend cụ thể.

## 3. Cô lập tài nguyên và đường mạng

### Tài nguyên Kubernetes riêng

Tạo Deployment hoặc workload riêng cho ingest và query cho phép đặt CPU request/limit, memory request/limit, replica count và chính sách rollout khác nhau. Ingest cần đủ tài nguyên để xử lý tốc độ span đến và các burst. Query cần tài nguyên phù hợp với kích thước trace, số truy vấn đồng thời và độ phức tạp của tìm kiếm.

Không nên dùng cùng một con số CPU/bộ nhớ cho cả hai chỉ vì chúng cùng chạy Jaeger v2. Hãy đo tải thực tế. Ingest bị thiếu bộ nhớ có thể làm queue tăng hoặc processor gặp áp lực; query bị thiếu bộ nhớ có thể timeout hoặc bị OOM khi tải trace lớn. Tăng replica query chỉ có tác dụng nếu storage và các dịch vụ phụ trợ vẫn đáp ứng được số request đọc tăng lên.

### Service riêng cho ingest và query

Tạo endpoint nội bộ riêng cho OTLP và HTTP Query API. Ứng dụng chỉ cần quyền gửi đến ingest endpoint; người vận hành và dashboard chỉ cần quyền gọi query endpoint. Việc này giúp định tuyến, xác thực và NetworkPolicy theo đúng loại lưu lượng.

```text
Namespace: observability

otel-ingest Service (OTLP)
          |
          v
    Ingest Deployment
          |
          v
       Storage

jaeger-query Service (HTTP)
          |
          v
     Query Deployment
          |
          v
       Storage
```

Tên Service và cổng trong sơ đồ là ví dụ. Cần khớp `port`, `targetPort`, listener thực tế của tiến trình và cấu hình Ingress/gateway. Không định tuyến HTTP Query API vào OTLP receiver hoặc ngược lại.

### Chính sách mạng và quyền truy cập

- Cho phép workload ứng dụng hoặc collector upstream kết nối OTLP đến ingest Service.
- Cho phép người dùng, dashboard và công cụ được cấp quyền kết nối query Service.
- Cho phép cả ingest và query truy cập đúng endpoint storage theo quyền ghi/đọc tương ứng.
- Giới hạn kết nối quản trị và metric endpoint theo mạng nội bộ.
- Dùng TLS và cơ chế xác thực phù hợp trên các đường truyền qua vùng mạng không tin cậy.
- Không expose receiver OTLP hoặc Query API ra Internet nếu chưa có lớp bảo vệ cần thiết.

Tách Service giúp phân luồng nhưng không tự tạo xác thực. NetworkPolicy kiểm soát kết nối ở mức mạng; quyền truy cập API và dữ liệu cần được bảo vệ thêm tại gateway hoặc lớp phù hợp. Trace có thể chứa thông tin nghiệp vụ, URL, lỗi và thuộc tính nhạy cảm nên query endpoint cần được xem là giao diện đọc dữ liệu nội bộ.

## 4. Phạm vi ảnh hưởng khi từng thành phần gặp lỗi

Tách ingest và query giúp khoanh vùng một số sự cố, nhưng không loại bỏ các dependency dùng chung. Cần hiểu rõ điều gì vẫn hoạt động và điều gì bị ảnh hưởng khi một thành phần hỏng.

| Thành phần lỗi | Ảnh hưởng đến ghi | Ảnh hưởng đến đọc | Khả năng suy giảm dịch vụ |
|---|---|---|---|
| Jaeger ingest Pod | Span gửi đến Pod lỗi có thể thất bại; Service còn Pod khỏe có thể tiếp tục nhận | Query Pod độc lập vẫn đọc trace cũ | Mất hoặc chậm ingest trong thời gian Pod phục hồi; trace mới có thể thiếu |
| Query Pod | Ingest tiếp tục ghi nếu dùng workload riêng | UI/API qua Pod lỗi có thể thất bại; replica còn khỏe có thể phục vụ | Người dùng có thể mất một phần hoặc toàn bộ khả năng tra cứu tạm thời |
| Ingress/API gateway query | Không ảnh hưởng OTLP nếu dùng đường mạng riêng | Người dùng không truy cập UI/API qua gateway đó | Query service có thể vẫn khỏe nội bộ nhưng client bên ngoài không dùng được |
| OTLP load balancer/Service | Ứng dụng không gửi được đến ingest endpoint | Query vẫn đọc trace đã lưu | Dữ liệu mới bị gián đoạn; dữ liệu cũ còn khả dụng |
| Storage backend | Ghi có thể lỗi hoặc bị queue/retry nếu được cấu hình | Đọc cũng có thể lỗi hoặc timeout | Có thể ảnh hưởng đồng thời hai luồng; mức độ phụ thuộc khả năng chịu lỗi của backend |
| Mạng giữa ingest và storage | Exporter không ghi được | Query vẫn đọc được phần dữ liệu đã lưu nếu backend và đường đọc khỏe | Trace mới thiếu hoặc đến muộn; trace cũ vẫn đọc được |
| Mạng giữa query và storage | Ingest có thể tiếp tục ghi | Query lỗi hoặc timeout | Không tra cứu được trong lúc storage reader không kết nối |
| Kubernetes node/zone | Pod trên node/zone đó bị ảnh hưởng | Query Pod trên node/zone đó bị ảnh hưởng | Mức độ ảnh hưởng phụ thuộc replica, anti-affinity và phân bố vùng |

### Query lỗi không đồng nghĩa ingest dừng

Nếu Query Deployment hoặc gateway query bị lỗi nhưng ingest và storage còn khỏe, ứng dụng vẫn có thể gửi span và backend vẫn tiếp tục lưu dữ liệu. Người vận hành tạm thời không xem được trace qua UI/API, nhưng có thể truy vấn lại sau khi query được khôi phục. Đây là một lợi ích quan trọng của việc tách tiến trình và tài nguyên.

### Ingest lỗi không đồng nghĩa trace cũ biến mất

Nếu ingest không nhận được OTLP hoặc không ghi được storage, query vẫn có thể đọc các trace đã lưu trước đó. Tuy nhiên, khoảng thời gian sự cố có thể không có dữ liệu mới. Sau khi ingest phục hồi, không nên mặc định các span đã thất bại sẽ tự xuất hiện; chỉ dữ liệu được giữ trong queue/buffer và được retry thành công mới có thể đến storage.

### Storage là dependency dùng chung quan trọng

Khi ingest và query cùng sử dụng một backend, sự cố storage có thể ảnh hưởng cả hai. Query có thể timeout hoặc trả lỗi; exporter ghi span cũng có thể lỗi, retry hoặc tích lũy queue. Vì vậy, chỉ tách hai Deployment chưa đủ để bảo đảm toàn hệ thống hoạt động khi storage gặp sự cố. Cần thiết kế HA, backup/restore, dung lượng, replication và giám sát backend theo khả năng của công nghệ lưu trữ được chọn.

## 5. Backpressure, hàng đợi và giới hạn khi ingest gặp sự cố

Khi storage chậm hoặc mất kết nối, ingest có thể không ghi kịp lượng span nhận được. Nếu pipeline có queue và retry, dữ liệu có thể được giữ tạm thời trong giới hạn cấu hình. Khi queue đầy hoặc hết thời gian retry, span mới có thể bị từ chối hoặc mất tùy component và exporter.

Các điểm cần kiểm soát:

- **Queue capacity:** đủ để hấp thụ burst và gián đoạn ngắn dự kiến, nhưng không lớn đến mức làm cạn bộ nhớ.
- **Retry policy:** có giới hạn thời gian và backoff phù hợp để không tạo retry storm khi backend hỏng lâu.
- **Memory limiter:** bảo vệ collector khỏi tăng bộ nhớ không kiểm soát; giới hạn quá thấp có thể gây từ chối dữ liệu.
- **Batching:** giảm overhead khi gửi theo lô, nhưng có thể tăng độ trễ trước khi dữ liệu được ghi.
- **Persistent buffering:** nếu yêu cầu phải chịu được restart hoặc gián đoạn dài, cần giải pháp queue/buffer bền vững được component và kiến trúc triển khai hỗ trợ.

Không phải mọi Jaeger v2 storage exporter đều có cùng tùy chọn queue, retry hoặc persistent queue. Phải kiểm tra tài liệu và cấu hình của exporter/backend đang dùng. Không được giả định queue mặc định luôn tồn tại hoặc luôn bền vững qua restart. Nếu cần buffer bền vững, có thể đặt một tầng collector/message queue được thiết kế cho mục đích đó trước backend, đồng thời chấp nhận độ phức tạp vận hành và khả năng trễ dữ liệu.

Khi ingest bị quá tải, sampling có thể giảm lượng span đi vào pipeline, nhưng đó là quyết định giảm dữ liệu quan sát. Thay đổi sampling cần có chủ đích, được ghi nhận và đánh giá ảnh hưởng đến khả năng điều tra. Không dùng sampling để che một lỗi storage hoặc queue mà chưa tìm nguyên nhân.

## 6. Bảo vệ query khỏi truy vấn nặng

Query có thể bị quá tải bởi một vài truy vấn rộng hoặc nhiều client gọi đồng thời. Một truy vấn tìm kiếm với time range dài, bộ lọc ít chọn lọc và giới hạn kết quả lớn có thể khiến backend đọc nhiều dữ liệu. Khi nhiều truy vấn như vậy cùng chạy, latency và lỗi API tăng lên.

Các biện pháp giảm ảnh hưởng:

1. Đặt giới hạn time range, limit và timeout phù hợp cho API hoặc gateway.
2. Khuyến khích client lọc theo service, operation, tag và khoảng thời gian cụ thể.
3. Kiểm soát tần suất polling của dashboard và tránh refresh quá dày.
4. Giới hạn request đồng thời theo người dùng hoặc client nếu gateway hỗ trợ.
5. Theo dõi latency theo percentile, request rate, lỗi timeout, CPU, memory và số kết nối backend.
6. Tăng replica query khi CPU hoặc concurrency của query là nút thắt và storage còn khả năng phục vụ thêm.

Không đặt cache tùy tiện cho mọi kết quả trace. Trace có thể vừa được ingest, và caching quá lâu làm người dùng nhìn thấy dữ liệu cũ hoặc kết quả thiếu span mới. Nếu cache danh mục service/operation hoặc response truy vấn, cần chọn TTL và invalidation dựa trên độ trễ ingest, tính nhất quán và yêu cầu vận hành.

## 7. Thiết kế độ sẵn sàng trên Kubernetes

### Replica và phân bố Pod

Ingest và query nên có replica phù hợp với tải và mục tiêu sẵn sàng. Khi dùng nhiều replica, Service có thể phân phối request đến Pod khỏe. Với ingest, cần xác minh hành vi retry của client và load balancer khi một Pod bị mất. Với query, request thường có thể gửi lại đến replica khác, nhưng client/gateway cần xử lý timeout và retry có giới hạn để tránh khuếch đại tải.

Để giảm nguy cơ một node hoặc zone làm dừng toàn bộ vai trò:

- Dùng topology spread constraints hoặc pod anti-affinity để phân bố replica.
- Dùng PodDisruptionBudget phù hợp để giới hạn số Pod bị gián đoạn đồng thời trong thao tác bảo trì.
- Đặt readiness probe phản ánh khả năng nhận traffic của Pod.
- Dùng liveness probe để phát hiện tiến trình thực sự không thể phục hồi; tránh restart chỉ vì backend dùng chung đang tạm thời lỗi.
- Đặt resource requests/limits theo tải đã đo và theo dõi OOMKilled, throttling, restart count.
- Dùng rolling update với mức unavailable/surge phù hợp để giảm gián đoạn khi triển khai.

PDB và nhiều replica không thay thế HA của storage. Nếu mọi Pod đều phụ thuộc cùng một endpoint backend đang lỗi, tăng replica Jaeger không làm backend khỏe lại.

### Readiness và liveness

Readiness quyết định Pod có được đưa vào danh sách endpoint nhận traffic hay không. Liveness quyết định tiến trình có cần được khởi động lại hay không. Hai probe có mục tiêu khác nhau.

Nếu liveness của query phụ thuộc trực tiếp vào một storage backend đang bảo trì, Kubernetes có thể restart liên tục tất cả query Pod dù tiến trình vẫn hoạt động bình thường. Nếu readiness không phản ánh được lỗi nghiêm trọng của query, Service có thể tiếp tục gửi request vào Pod không phục vụ được. Hãy chọn endpoint health check và ngưỡng probe theo hành vi thực tế của Jaeger v2 distribution và backend; tránh tạo vòng lặp restart do dependency ngoài tiến trình.

### Tách chính sách triển khai

Ingest thường cần rollout cẩn thận để tránh gián đoạn tiếp nhận span; query thường có thể rollout độc lập hơn nếu còn replica khỏe. Có thể đặt lịch bảo trì, autoscaling và giới hạn tài nguyên riêng. Tuy nhiên, thay đổi schema storage hoặc phiên bản component phải được kiểm tra tương thích giữa writer và reader trước khi triển khai đồng loạt.

## 8. Quan sát và kiểm chứng phạm vi ảnh hưởng

Để biết việc tách luồng có hiệu quả, cần đo riêng từng vai trò và dependency dùng chung.

| Nhóm tín hiệu | Ingest | Query | Storage/chung |
|---|---|---|---|
| Lưu lượng | OTLP requests, accepted/refused spans | HTTP requests, concurrency | Read/write operations |
| Độ trễ | Export và pipeline processing | API latency theo percentile | Read/write latency |
| Lỗi | Receiver refused, exporter failure, retry | HTTP 4xx/5xx, timeout | Backend errors, connection failures |
| Tài nguyên | CPU, memory, queue/buffer | CPU, memory, in-flight requests | CPU, memory, disk, connection pool |
| Độ đầy đủ dữ liệu | Span nhận và ghi thành công | Trace tìm được, trace thiếu span | Index lag, replication lag, retention |

Tên metric cụ thể thay đổi theo component, Collector distribution và backend. Hãy xác nhận metric được phát ra trong phiên bản thực tế. Kết hợp metric với log, Kubernetes events và trace ID của request thử nghiệm để xác định điểm thất thoát.

### Kiểm thử lỗi có kiểm soát

Một bài kiểm thử đơn giản có thể xác minh mức độ cô lập:

1. Gửi một nhóm request kiểm thử và xác nhận trace xuất hiện trong Jaeger.
2. Tạm dừng một query Pod hoặc làm query endpoint không khả dụng trong môi trường kiểm thử. Xác minh ingest vẫn nhận và lưu trace mới.
3. Khôi phục query, sau đó tìm trace phát sinh trong thời gian query gián đoạn.
4. Tạm dừng một ingest Pod. Xác minh request OTLP được chuyển đến replica còn khỏe hoặc thất bại có thể quan sát được; query vẫn đọc trace cũ.
5. Kiểm tra retry, queue và số liệu refused/failed để xác định dữ liệu có bị mất hay chỉ đến muộn.
6. Thực hiện kiểm thử storage riêng trong môi trường an toàn, vì backend là dependency dùng chung và có thể ảnh hưởng cả đọc lẫn ghi.

Không thực hiện thử nghiệm phá hủy trên production khi chưa có kế hoạch kiểm soát và phục hồi. Mục đích là xác minh giả định về failure domain bằng một kịch bản có thể lặp lại, có log và metric đối chiếu.

## 9. Ví dụ thiết kế cho một cụm Kubernetes

Giả sử một nền tảng có nhiều dịch vụ gửi OTLP và một nhóm vận hành thường xuyên tra cứu trace. Có thể bố trí các thành phần như sau:

```text
                 +----------------------+
Applications -->| otel-ingest Service  |----+
                 +----------------------+    |
                                             v
                                  +---------------------+
                                  | Ingest Deployment   |
                                  | Jaeger v2 + OTLP    |
                                  +---------------------+
                                             |
                                             v
                                  +---------------------+
                                  | Shared Trace Store  |
                                  +---------------------+
                                             ^
                                             |
Users / Dashboards                        Query readers
       |                                     ^
       v                                     |
+----------------------+          +---------------------+
| Query Ingress/Gateway|--------->| Query Deployment   |
+----------------------+          | Jaeger v2 Query     |
                                  +---------------------+
```

Trong thiết kế này:

- Ứng dụng chỉ cần biết OTLP endpoint của ingest Service.
- Người dùng truy cập UI/API qua query gateway; endpoint query có thể giới hạn trong mạng nội bộ.
- Ingest và query có Deployment, replica, resource và rollout riêng.
- Cả hai truy cập cùng logical trace store; quyền ghi và đọc được cấp theo vai trò.
- Storage được triển khai với HA, backup, retention và giám sát riêng theo công nghệ backend.
- Dashboard có timeout và giới hạn truy vấn để tránh chiếm hết tài nguyên query.

Nếu storage hỗ trợ read replica hoặc endpoint đọc riêng, có thể cân nhắc định tuyến query sang nhóm đọc theo hướng dẫn của backend. Phải đánh giá replication lag và consistency: một trace vừa ghi có thể chưa xuất hiện ở replica ngay lập tức. Không tự cấu hình read/write split ở tầng Jaeger nếu backend hoặc storage extension không hỗ trợ mô hình đó.

## 10. Quy trình xử lý sự cố theo luồng

Khi xảy ra sự cố, phân loại triệu chứng trước để tránh kiểm tra nhầm thành phần.

### Không thấy trace mới nhưng trace cũ vẫn mở được

Khả năng cao vấn đề nằm ở luồng ghi hoặc độ trễ ingest. Kiểm tra ứng dụng export OTLP, receiver, processor, storage exporter, queue/retry và quyền ghi backend. Xác nhận thời gian truy vấn đã bao phủ mốc bắt đầu trace và sampling policy không loại request.

### Không mở được UI/API nhưng ứng dụng vẫn export

Kiểm tra query Pod, query Service, Ingress/gateway, DNS, TLS, xác thực và kết nối storage reader. Nếu ingest và storage khỏe, trace mới vẫn có thể được lưu trong thời gian query gián đoạn.

### Cả đọc và ghi đều lỗi

Ưu tiên kiểm tra dependency dùng chung: storage backend, DNS/network, credentials, chứng chỉ, node/zone và các dịch vụ hạ tầng. Kiểm tra xem backend có đang từ chối kết nối, hết dung lượng hoặc quá tải. Tách ingest và query không bảo vệ được hai luồng trước một backend dùng chung bị lỗi.

### Chỉ chậm khi nhiều người điều tra

Kiểm tra concurrency, query latency, time range, kích thước kết quả, CPU/memory query Pod và latency đọc storage. Giới hạn truy vấn, giảm polling hoặc scale query nếu backend còn dư năng lực. Đừng scale query vô hạn khi storage đã là nút thắt.

## 11. Nguyên tắc thiết kế cần ghi nhớ

- Phân biệt rõ ingest OTLP và query HTTP: hai luồng có mục tiêu, giao thức và kiểu tải khác nhau.
- Gộp thành phần phù hợp cho môi trường nhỏ; tách ingest và query khi cần mở rộng hoặc giới hạn phạm vi ảnh hưởng.
- Bật đúng component theo vai trò trong cấu hình Jaeger v2; không để mọi workload vô tình chạy toàn bộ chức năng.
- Tạo Service, NetworkPolicy, quyền truy cập và resource budget riêng cho ingest và query.
- Xem storage là dependency dùng chung có thể ảnh hưởng cả đọc và ghi; thiết kế HA và phục hồi cho backend.
- Kiểm soát queue, retry và backpressure; xác minh exporter thực tế có hỗ trợ các tính năng đó và queue có bền vững hay không.
- Dùng replica, topology spread, PDB và probe phù hợp để giảm gián đoạn do Pod hoặc node lỗi.
- Theo dõi riêng metric ingest, query và storage; kiểm chứng failure domain bằng thử nghiệm có kiểm soát.

Tách lưu lượng đọc và ghi giúp Jaeger v2 vận hành linh hoạt hơn: ingest tập trung nhận và lưu span, query tập trung phục vụ người dùng và API. Khi hai vai trò có tài nguyên, endpoint và vòng đời độc lập, lỗi ở một phía ít lan sang phía còn lại. Tuy nhiên, khả năng sẵn sàng của toàn hệ thống vẫn phụ thuộc vào storage và hạ tầng chung. Thiết kế tốt cần kết hợp tách workload với bảo vệ backend, quan sát từng luồng và kiểm thử cách hệ thống suy giảm khi một thành phần gặp sự cố.
