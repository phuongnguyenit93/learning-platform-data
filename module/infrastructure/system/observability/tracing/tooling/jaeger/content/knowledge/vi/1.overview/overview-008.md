# Phạm vi Jaeger v2 và cách nhận diện tài liệu, cấu hình dành cho v1

Jaeger là hệ thống mã nguồn mở dùng để thu thập, lưu trữ, truy vấn và trực quan hóa trace phân tán. Khi triển khai hoặc vận hành Jaeger, cần xác định rõ phiên bản đang sử dụng vì Jaeger v1 và Jaeger v2 có mô hình cấu hình và cách tổ chức thành phần khác nhau. Một hướng dẫn v1 có thể vẫn giải thích đúng khái niệm trace hoặc một giao thức ingest, nhưng lệnh khởi chạy, biến môi trường, cấu hình lưu trữ và manifest triển khai của nó có thể không áp dụng trực tiếp cho v2.

Jaeger v2 được xây dựng trên kiến trúc OpenTelemetry Collector. Thay vì cấu hình một tập hợp tiến trình Jaeger chuyên biệt theo kiểu v1, người vận hành mô tả các thành phần nhận dữ liệu, xử lý, xuất dữ liệu, lưu trữ và truy vấn bằng cấu hình theo component và pipeline. Jaeger v2 có thể tiếp nhận trace qua OTLP và, tùy các receiver được đóng gói và cấu hình, tiếp tục hỗ trợ những giao thức ingest khác. Vì vậy, khi đọc tài liệu, cần phân biệt khái niệm có thể dùng chung với chỉ dẫn phụ thuộc phiên bản.

## 1. Jaeger giải quyết phần nào của observability?

Jaeger tập trung vào **distributed tracing**: ghi nhận đường đi của một request hoặc một luồng công việc qua nhiều dịch vụ. Mỗi trace gồm các span; mỗi span mô tả một thao tác, có thời điểm bắt đầu và kết thúc, service, operation, thuộc tính, sự kiện, trạng thái và quan hệ với span khác.

Một hệ thống tracing điển hình có các bước:

1. Ứng dụng instrument mã nguồn hoặc dùng thư viện auto-instrumentation để tạo span.
2. SDK hoặc agent trong ứng dụng gửi dữ liệu trace tới một endpoint thu nhận.
3. Pipeline collector tiếp nhận, xử lý theo chính sách và chuyển trace tới backend lưu trữ.
4. Thành phần truy vấn đọc dữ liệu đã lưu và cung cấp API hoặc giao diện để tìm, xem trace.
5. Người vận hành dùng trace để phân tích độ trễ, lỗi, dependency và luồng xử lý giữa dịch vụ.

Jaeger đảm nhiệm phần backend tracing: ingest, xử lý theo pipeline, tích hợp lưu trữ, truy vấn và giao diện xem trace. Nó không tự động instrument mọi ứng dụng. Ứng dụng vẫn cần tạo span và truyền context giữa các ranh giới giao tiếp. OpenTelemetry cung cấp API, SDK, semantic conventions và các thư viện instrumentation thường được dùng ở phía ứng dụng.

Jaeger cũng không thay thế toàn bộ hệ thống metrics hoặc logs. Trace cho biết một request đã đi qua đâu và mỗi bước mất bao lâu; metrics giúp quan sát xu hướng và cảnh báo ở quy mô tổng thể; logs lưu sự kiện chi tiết của ứng dụng. Các tín hiệu này bổ sung cho nhau khi điều tra sự cố.

## 2. Điểm khác biệt kiến trúc giữa Jaeger v1 và v2

Khác biệt quan trọng nhất nằm ở nền tảng chạy và mô hình cấu hình.

| Khía cạnh | Jaeger v1 | Jaeger v2 |
|---|---|---|
| Nền tảng collector | Các thành phần Jaeger chuyên biệt | Phân phối dựa trên OpenTelemetry Collector |
| Mô hình ingest và xử lý | Cấu hình theo binary/role và các tùy chọn riêng của Jaeger | Receiver, processor, exporter và service pipeline |
| Cấu hình | Nhiều cờ dòng lệnh, biến môi trường và cấu hình riêng theo thành phần | YAML theo cấu trúc component của OpenTelemetry Collector, kèm component Jaeger |
| Thành phần triển khai quen thuộc | Agent, Collector, Query, All-in-One và các thành phần phụ trợ tùy kiến trúc | Một tiến trình v2 có thể chạy các pipeline và extension cần thiết; có thể triển khai nhiều instance theo vai trò và tải |
| Tiếp nhận dữ liệu | Các giao thức Jaeger và những receiver được bật trong bản triển khai | OTLP là đường ingest tiêu chuẩn; có thể cấu hình receiver tương thích khác nếu bản build có hỗ trợ |
| Tích hợp lưu trữ | Cấu hình storage theo các tùy chọn và plugin của Jaeger v1 | Component storage của Jaeger v2 kết hợp với exporter/extension tương ứng |
| Mở rộng pipeline | Phụ thuộc các thành phần và cơ chế riêng của v1 | Dựa trên hệ sinh thái component của OpenTelemetry Collector |

Trong v1, tên **jaeger-agent**, **jaeger-collector**, **jaeger-query** và **jaeger-all-in-one** thường xuất hiện trong lệnh chạy, container, tài liệu Helm và manifest. V2 thay đổi mô hình này: các chức năng được ghép từ component trong một cấu hình Collector. Điều đó không có nghĩa mọi triển khai v2 chỉ có một pod hoặc một tiến trình. Có thể chạy nhiều collector gateway, tách ingest khỏi query/storage, hoặc mở rộng từng vai trò theo nhu cầu vận hành.

Sự thay đổi kiến trúc cũng không làm mất đi các khái niệm tracing. Trace, span, trace context, sampling, service name, thuộc tính và quan hệ giữa các span vẫn là những khái niệm cốt lõi. Tài liệu giải thích các khái niệm này thường có thể dùng cho cả hai phiên bản, miễn là ví dụ và thuật ngữ không phụ thuộc một API hay cấu hình cụ thể.

## 3. Phạm vi chính của Jaeger v2

### 3.1 Tiếp nhận trace

Jaeger v2 sử dụng pipeline của OpenTelemetry Collector để nhận telemetry. Ứng dụng instrument bằng OpenTelemetry thường gửi trace qua OTLP:

- OTLP/gRPC thường dùng cổng 4317 theo cấu hình mặc định của nhiều triển khai.
- OTLP/HTTP thường dùng cổng 4318 theo cấu hình mặc định của nhiều triển khai.

Đây là các giá trị mặc định phổ biến, không phải địa chỉ bắt buộc. Endpoint thực tế phụ thuộc cấu hình receiver, Service và Ingress trong Kubernetes, cũng như chính sách mạng và TLS. Ứng dụng cần trỏ tới đúng endpoint và đúng giao thức.

Jaeger v2 có thể tiếp nhận dữ liệu từ giao thức Jaeger hoặc giao thức khác khi receiver tương ứng có trong bản phân phối và được khai báo trong cấu hình. Vì thế, một hệ thống đang gửi dữ liệu theo giao thức cũ không nhất thiết phải chuyển toàn bộ ứng dụng trong cùng một lần. Tuy nhiên, cần xác nhận receiver cụ thể được hỗ trợ trong image đang chạy và kiểm tra khả năng tương thích trước khi thay endpoint.

### 3.2 Xử lý qua pipeline

Pipeline Collector mô tả dữ liệu đi từ receiver, qua processor, rồi tới exporter. Với trace, một pipeline tối thiểu có thể gồm:

~~~text
Ứng dụng OpenTelemetry
        |
        | OTLP
        v
OTLP receiver
        |
        v
Batch processor
        |
        v
Jaeger storage exporter
        |
        v
Backend lưu trace
~~~

Receiver xác định giao thức và điểm tiếp nhận; processor áp dụng thao tác xử lý như batch, lọc, giới hạn hoặc sampling khi component và cấu hình hỗ trợ; exporter chuyển dữ liệu tới đích. Extension cung cấp chức năng dùng chung hoặc dịch vụ bổ sung, chẳng hạn cấu hình storage và query trong Jaeger v2.

Không phải mọi component của OpenTelemetry Collector đều tự động có trong mọi image Jaeger v2. Bản phân phối được build với một tập component xác định. Khi sao chép ví dụ cấu hình, hãy kiểm tra component có tồn tại trong image đang sử dụng, đúng tên component, đúng phiên bản và đúng schema cấu hình.

### 3.3 Lưu trữ và truy vấn

Trace cần được ghi vào backend lưu trữ để có thể truy vấn sau khi ingest. Jaeger v2 tổ chức tích hợp storage qua các component phù hợp của Jaeger và OpenTelemetry Collector. Cấu hình lưu trữ xác định backend, thông tin kết nối, giới hạn và tùy chọn vận hành; cấu hình query xác định cách thành phần truy vấn sử dụng dữ liệu đã lưu.

Backend cụ thể có thể là bộ nhớ dùng cho thử nghiệm hoặc hệ thống lưu trữ bền vững được hỗ trợ trong bản phân phối. Bộ nhớ trong tiến trình thường không phù hợp với production vì dữ liệu có thể mất khi tiến trình khởi động lại và không đáp ứng yêu cầu về dung lượng, độ bền hoặc mở rộng. Hãy kiểm tra tài liệu của đúng storage component để biết phiên bản backend, cấu hình xác thực, TLS, retention, index và yêu cầu tài nguyên.

Không nên lấy nguyên biến môi trường storage của v1 rồi đưa vào v2. Cần ánh xạ ý định cấu hình — chẳng hạn backend nào, endpoint nào, thông tin xác thực nào, chính sách lưu trữ nào — sang component và schema được Jaeger v2 hỗ trợ.

### 3.4 Giao diện và API truy vấn

Jaeger cung cấp giao diện để tìm trace theo service, operation, thời gian, duration và các điều kiện truy vấn được hỗ trợ; người vận hành có thể mở trace để xem span tree, thuộc tính và sự kiện. Các tích hợp API hoặc giao diện bên ngoài phải được kiểm tra theo endpoint, đường dẫn cơ sở, xác thực và cấu hình query của phiên bản đang chạy.

Một URL giao diện Jaeger v1 còn truy cập được không chứng minh backend phía sau đã chuyển sang v2. Cần xác định image/process thực tế, cấu hình query và phiên bản API thay vì chỉ dựa vào trang web đang mở.

## 4. Cấu hình v2 nhìn theo component và pipeline

Khi đọc YAML Jaeger v2, hãy nhận diện các khối chính:

| Khối cấu hình | Vai trò |
|---|---|
| **receivers** | Khai báo giao thức và endpoint nhận trace |
| **processors** | Khai báo bước xử lý dữ liệu trong pipeline |
| **exporters** | Khai báo đích xuất dữ liệu, chẳng hạn storage exporter |
| **extensions** | Khai báo dịch vụ hoặc chức năng bổ sung được tiến trình sử dụng |
| **service.pipelines** | Kết nối receiver, processor và exporter thành pipeline theo loại tín hiệu |
| **service.extensions** | Bật các extension đã khai báo để chúng hoạt động |

Ví dụ dưới đây minh họa cấu trúc pipeline Jaeger v2 với memory storage để thử nghiệm. Cấu hình bộ nhớ không bền vững và không phù hợp để lưu trace production; khi triển khai thật, thay backend bằng storage được hỗ trợ và cấu hình xác thực, TLS, retention cùng tài nguyên theo tài liệu của release đang dùng.

~~~yaml
extensions:
  jaeger_storage:
    backends:
      local_memory:
        memory:
          max_traces: 100000
  jaeger_query:
    storage:
      traces: local_memory
      traces_archive: local_memory
    base_path: /

receivers:
  otlp:
    protocols:
      grpc: {}
      http: {}

processors:
  batch:

exporters:
  jaeger_storage_exporter:
    trace_storage: local_memory

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Tên và schema component cần được đối chiếu với image Jaeger v2 cụ thể. Nếu pipeline tham chiếu một component chưa được khai báo hoặc không có trong binary, tiến trình có thể từ chối cấu hình khi khởi động. Memory storage hữu ích để xác minh luồng ingest và query trong môi trường thử nghiệm; dữ liệu có thể mất khi tiến trình dừng hoặc khởi động lại.

Một cấu hình triển khai thực tế còn phải xem xét TLS, xác thực, giới hạn kích thước request, memory limiter, retry, sending queue, batch, health check, telemetry nội bộ, lưu trữ bền vững, retention và phân quyền truy vấn. Không nên mở endpoint ingest hoặc giao diện truy vấn ra mạng công cộng nếu chưa có lớp bảo vệ phù hợp.

## 5. Nhận diện tài liệu và cấu hình dành cho Jaeger v1

Khi tìm kiếm trên Internet, trong repository hoặc trong tài liệu nội bộ, hãy kiểm tra nhiều dấu hiệu cùng lúc. Một từ khóa riêng lẻ có thể xuất hiện trong cả hai phiên bản; cần dựa vào mô hình triển khai và schema cấu hình.

### 5.1 Dấu hiệu trong tên binary và mô hình tiến trình

Các chỉ dẫn gọi trực tiếp **jaeger-agent**, **jaeger-collector**, **jaeger-query**, **jaeger-all-in-one** thường mô tả cách triển khai v1. Ví dụ lệnh kiểu:

~~~bash
jaeger-all-in-one
~~~

hoặc manifest tạo riêng Deployment cho Agent, Collector và Query là dấu hiệu cần kiểm tra phiên bản. Tên thành phần này có giá trị lịch sử và có thể còn xuất hiện trong tài liệu giải thích kiến trúc, nhưng không nên mặc định chúng là cách khởi chạy Jaeger v2.

Trong v2, hãy tìm dấu hiệu image và binary của Jaeger v2, cấu hình Collector component, cùng các pipeline khai báo trong YAML. Kiểm tra tag image thực tế trong Pod spec hoặc lệnh khởi chạy; tên Deployment do đội vận hành tự đặt không đủ để xác định phiên bản.

### 5.2 Dấu hiệu trong biến môi trường và cờ dòng lệnh

Tài liệu v1 thường hướng dẫn cấu hình bằng biến môi trường riêng của Jaeger, cờ dòng lệnh của từng binary hoặc các tùy chọn như loại storage, địa chỉ collector và sampling. Ví dụ những tên như **SPAN_STORAGE_TYPE**, tiền tố **COLLECTOR_**, **QUERY_** hoặc **JAEGER_** có thể xuất hiện trong cấu hình v1.

Tên biến có tiền tố **JAEGER_** một mình chưa đủ để kết luận vì một số biến hoặc giao thức tương thích có thể còn được dùng ở thành phần khác. Hãy kiểm tra biến đó được đọc bởi binary nào, thuộc phiên bản nào và còn nằm trong schema cấu hình được hỗ trợ hay không. Với v2, nguồn sự thật là cấu hình component của Collector và tài liệu của đúng Jaeger v2 release.

### 5.3 Dấu hiệu trong cấu trúc YAML

Nếu cấu hình tập trung vào những khóa riêng của Jaeger v1 như cấu hình collector/query, storage type và các tùy chọn theo binary, hãy kiểm tra đó có phải tệp v1 hay không. Một số ví dụ v1 dùng các khối cấu hình riêng cho **collector**, **query**, **agent** hoặc **allInOne** trong Helm values.

YAML v2 có hình dạng component của OpenTelemetry Collector: **receivers**, **processors**, **exporters**, **extensions** và **service.pipelines**. Khi đọc file, không chỉ nhìn phần receivers; cần xem toàn bộ pipeline và cách các extension được bật. Một file có chứa otlp chưa chắc là cấu hình v2 nếu nó vẫn được nạp bởi binary hoặc chart v1.

### 5.4 Dấu hiệu trong cổng mạng và giao thức

Một số cổng thường thấy trong triển khai v1:

| Cổng thường gặp | Cách dùng lịch sử |
|---|---|
| **6831/UDP** | Jaeger Thrift compact qua agent |
| **14250/TCP** | Jaeger gRPC ingest tới collector |
| **14268/TCP** | Jaeger Thrift HTTP ingest |
| **16686/TCP** | Giao diện và API truy vấn Jaeger |

Trong triển khai OTLP, **4317/TCP** thường được dùng cho OTLP/gRPC và **4318/TCP** cho OTLP/HTTP. Các cổng trên chỉ là dấu hiệu nhận diện, không phải phép thử phiên bản tuyệt đối: cổng có thể thay đổi, được proxy hoặc được cấu hình tùy ý; Jaeger v2 cũng có thể bật receiver tương thích giao thức cũ. Luôn đối chiếu cổng với process, receiver và cấu hình thực tế.

### 5.5 Dấu hiệu trong Helm, Kubernetes và Operator

Chart, CRD và manifest có thể gắn chặt với một thế hệ triển khai. Values tạo các workload **agent**, **collector**, **query** hoặc **allInOne**, cùng schema tùy chọn storage theo v1, cần được xác minh theo chart version. CRD hoặc tài nguyên tùy chỉnh mang API group/version của một Jaeger Operator cũng cần được kiểm tra với phiên bản Operator tương ứng.

Không suy ra Jaeger v2 chỉ từ việc ứng dụng chạy trên Kubernetes. Hãy xem image tag trong từng container, command/args, ConfigMap được mount, volume, Service port, readiness/liveness probe và chart/Operator version. ConfigMap có thể vẫn mang tên jaeger-config dù nội dung đã thay đổi; ngược lại, một Deployment có tên jaeger-v2 vẫn có thể trỏ nhầm image cũ.

## 6. Tài liệu v1 nào còn dùng được?

Không cần loại bỏ mọi tài liệu v1. Hãy phân loại theo nội dung:

| Loại nội dung | Cách sử dụng khi làm việc với v2 |
|---|---|
| Khái niệm trace, span, context propagation và sampling | Có thể dùng nếu nội dung phù hợp với chuẩn OpenTelemetry hiện hành |
| Ý nghĩa của service, operation, span attribute và trace ID | Thường vẫn hữu ích; kiểm tra semantic conventions và tên thuộc tính |
| Giao thức ingest cũ | Chỉ dùng khi receiver tương ứng có trong bản build v2 và được cấu hình |
| Lệnh chạy binary v1 | Không sao chép làm lệnh triển khai v2 |
| Biến môi trường và cờ riêng của v1 | Phải ánh xạ sang cấu hình v2; không giả định còn được hỗ trợ |
| Cấu hình storage v1 | Dùng làm mô tả yêu cầu backend; viết lại theo storage component của v2 |
| Helm values, Operator CRD và manifest v1 | Phải đối chiếu chart, CRD và image version; không áp dụng nguyên trạng |
| API hoặc đường dẫn UI/query | Kiểm tra tương thích và cấu hình query của phiên bản đang chạy |

Ví dụ, một bài viết giải thích W3C Trace Context và cách inject traceparent vẫn có thể hữu ích cho ứng dụng gửi trace tới Jaeger v2. Ngược lại, đoạn hướng dẫn bật cổng UDP của Jaeger Agent v1 hoặc đặt SPAN_STORAGE_TYPE cho binary cũ cần được xem là hướng dẫn phụ thuộc v1 cho đến khi có bằng chứng tương thích.

Khi lưu tài liệu trong nhóm, nên ghi rõ phiên bản mục tiêu ngay ở tiêu đề hoặc phần điều kiện áp dụng. Với ví dụ cấu hình, ghi cả image tag hoặc release đã xác minh. Điều này giúp người đọc tránh lấy một ví dụ đúng cho v1 để áp dụng vào môi trường v2.

## 7. Quy trình xác định phiên bản trong một môi trường đang chạy

Thực hiện theo thứ tự để kết luận dựa trên bằng chứng:

1. **Kiểm tra image:** đọc image repository và tag của từng container trong Pod spec. Nếu dùng tag tùy biến hoặc latest, xác minh digest hoặc metadata build.
2. **Kiểm tra tiến trình:** xem command và args để biết binary thực tế được chạy. Tên Deployment hoặc tên container có thể do người vận hành tự đặt.
3. **Kiểm tra cấu hình được mount:** xác định đúng ConfigMap/Secret và file cấu hình mà tiến trình nạp. Đọc schema và component trong file đó.
4. **Kiểm tra endpoint ingest:** đối chiếu Service port, targetPort, protocol, receiver và endpoint phía ứng dụng.
5. **Kiểm tra pipeline:** xác nhận receiver được nối tới processor và exporter trong service.pipelines; xác nhận extension cần thiết được bật.
6. **Kiểm tra storage và query:** xác định backend nào được dùng, extension/exporter nào truy cập backend và query service đọc cùng kho dữ liệu nào.
7. **Đối chiếu tài liệu release:** dùng tài liệu chính thức tương ứng với image/chart version đã xác định. Ghi lại các giả định và khác biệt còn tồn tại.

Ví dụ trên Kubernetes, lệnh sau có thể giúp xem image và command của Pod:

~~~bash
kubectl get pod <pod-name> -n <namespace> \
  -o jsonpath='{range .spec.containers[*]}{.name}{"  "}{.image}{"  "}{.command}{"  "}{.args}{"\n"}{end}'
~~~

Sau đó xem ConfigMap hoặc volume được mount vào đúng container. Không nên chỉ chạy kubectl get svc rồi kết luận phiên bản từ cổng mạng: Service chỉ cho biết cách truy cập, không chứng minh component nào đang lắng nghe bên trong.

## 8. Chuyển một cấu hình v1 sang v2

Chuyển đổi cần bắt đầu từ mục đích vận hành, sau đó ánh xạ sang component v2. Một cách làm an toàn là lập bảng đối chiếu:

| Câu hỏi từ hệ thống v1 | Việc cần xác định trong v2 |
|---|---|
| Ứng dụng gửi trace tới agent hay collector nào? | Receiver nào sẽ tiếp nhận OTLP hoặc giao thức tương thích; endpoint và Service nào công bố receiver? |
| Collector v1 nhận giao thức nào? | Image v2 có receiver tương ứng không; pipeline có bật receiver đó không? |
| Processor v1 thực hiện thao tác gì? | Processor Collector nào đáp ứng yêu cầu batch, filter, memory limit hoặc sampling? |
| Storage v1 dùng backend nào? | Storage component v2 nào hỗ trợ backend đó; schema, credentials, TLS và retention cần cấu hình ra sao? |
| Query v1 đọc kho dữ liệu nào? | Query extension/service v2 được nối với backend nào; endpoint và base path có thay đổi không? |
| Agent v1 cung cấp sampling hoặc forward trace ra sao? | SDK, collector gateway và cơ chế sampling/forwarding trong kiến trúc mới đảm nhiệm chức năng đó thế nào? |

Không chuyển đổi bằng cách đổi tên các khóa YAML. Hai phiên bản có thể biểu diễn cùng một ý định bằng cấu trúc khác nhau, hoặc có khác biệt về component, giá trị mặc định và thời điểm thực thi. Đặc biệt, hãy kiểm tra lại retry, queue, batch, memory limiter, tail sampling và khả năng gom các span của cùng trace nếu pipeline được phân tán qua nhiều collector.

Một lộ trình chuyển đổi thực tế thường gồm:

- Chọn một đường ingest thử nghiệm và xác nhận ứng dụng gửi OTLP thành công.
- Dựng pipeline v2 với backend thử nghiệm, kiểm tra trace được ghi và truy vấn.
- Đối chiếu số lượng span, trace ID, thuộc tính, status, latency và sampling so với v1.
- Kiểm tra tải, retry, giới hạn bộ nhớ, retention, xác thực, TLS và khả năng khôi phục.
- Chuyển dần workload hoặc traffic theo kế hoạch rollback đã chuẩn bị.
- Chỉ loại bỏ agent/collector v1 sau khi đã xác nhận không còn ứng dụng hoặc tích hợp phụ thuộc vào endpoint cũ.

## 9. Những nhầm lẫn thường gặp

- **Thấy cổng 16686 là kết luận v1:** cổng giao diện không xác định phiên bản; cần xem image và tiến trình.
- **Thấy OTLP là kết luận v2:** v1 cũng có thể được cấu hình nhận OTLP; phải xem binary và cấu hình thực tế.
- **Cho rằng v2 không nhận giao thức Jaeger:** khả năng này phụ thuộc receiver được đóng gói và bật; kiểm tra build và cấu hình.
- **Dùng YAML v1 trong image v2:** schema và component có thể khác; cần viết lại theo Collector pipeline.
- **Giữ biến môi trường storage cũ rồi chỉ đổi image:** v2 có mô hình storage component khác; xác minh cấu hình mới và dữ liệu backend.
- **Đổi tên Deployment thành jaeger-v2:** tên Kubernetes không thay thế bằng chứng từ image, binary và cấu hình.
- **Cho rằng v2 luôn là một tiến trình duy nhất:** có thể tách các instance và pipeline theo quy mô, độ sẵn sàng và ranh giới mạng.
- **Cho rằng v2 tự tạo span cho ứng dụng:** backend chỉ xử lý dữ liệu được gửi tới; instrumentation và context propagation vẫn cần ở ứng dụng.

## 10. Checklist đọc tài liệu trước khi áp dụng

Trước khi chạy một lệnh hoặc sao chép cấu hình Jaeger, hãy kiểm tra:

- Tài liệu ghi rõ Jaeger v1, Jaeger v2 hay chỉ mô tả khái niệm tracing?
- Image, binary, Helm chart hoặc Operator version của ví dụ là gì?
- Cấu hình dùng cờ/biến môi trường theo binary v1 hay component YAML của Collector?
- Receiver cần thiết có nằm trong bản build và đã được nối vào pipeline chưa?
- Processor và exporter có đúng component, đúng schema và đúng thứ tự xử lý không?
- Storage backend và query service có dùng cùng cấu hình, dữ liệu và thông tin xác thực không?
- Endpoint, cổng, giao thức, TLS và xác thực có khớp với workload thực tế không?
- Các giả định về sampling, retry, queue, retention và resource limit đã được kiểm tra chưa?

Khi trả lời được các câu hỏi này, người vận hành có thể xác định tài liệu nào áp dụng trực tiếp cho Jaeger v2, tài liệu nào chỉ dùng để tham khảo khái niệm và cấu hình nào cần chuyển đổi. Với Jaeger v2, hãy lấy image/release thực tế và schema component của chính bản phân phối làm căn cứ, rồi xác minh toàn bộ đường đi từ OTLP receiver qua pipeline tới storage và query.
