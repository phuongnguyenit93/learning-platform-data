# Một chương trình Jaeger với nhiều vai trò do cấu hình quyết định

Jaeger v2 được phát hành dưới dạng một binary và một container image chính. Cùng chương trình đó có thể nhận trace, ghi dữ liệu vào storage, phục vụ API truy vấn, hiển thị giao diện hoặc đọc span từ Kafka. Vai trò của một tiến trình được xác định bằng cấu hình YAML: cấu hình bật những thành phần nào và nối chúng thành pipeline ra sao.

Đây là thay đổi kiến trúc quan trọng khi vận hành Jaeger v2. Người triển khai không cần tìm một image riêng cho collector hay query. Thay vào đó, họ chọn cùng image Jaeger v2, gắn file cấu hình phù hợp và quyết định tiến trình đó thực hiện phần nào của hệ thống. Nhờ vậy, môi trường thử nghiệm có thể chạy gọn trong một tiến trình, còn production có thể tách luồng ghi và đọc để mở rộng độc lập.

## 1. Một binary, nhiều vai trò

Jaeger v2 được xây dựng trên framework OpenTelemetry Collector. Binary Jaeger đóng gói các thành phần Collector phổ biến, một số thành phần từ Collector Contrib và các thành phần riêng của Jaeger như storage exporter, storage extension và query extension.

Có ba khái niệm cần phân biệt:

- **Binary hoặc image** là chương trình được chạy. Một bản Jaeger v2 có thể được dùng cho nhiều kiểu triển khai.
- **Component** là một khối chức năng như OTLP receiver, batch processor, Kafka exporter hoặc Jaeger Query extension.
- **Role** là cách một tiến trình được cấu hình để tham gia kiến trúc, chẳng hạn collector, query hoặc ingester.

Role không phải một executable riêng. Cấu hình của tiến trình xác định component nào được khởi tạo và pipeline nào được chạy. Hai Pod dùng cùng image vẫn có thể có trách nhiệm hoàn toàn khác nhau nếu chúng mount hai file YAML khác nhau.

| Vai trò | Trách nhiệm | Thành phần thường dùng |
| --- | --- | --- |
| **all-in-one** | Nhận trace và phục vụ truy vấn trong cùng tiến trình | OTLP receiver, processor, storage exporter, storage extension và query extension |
| **collector** | Tiếp nhận trace từ ứng dụng, xử lý và chuyển tiếp vào storage hoặc Kafka | Receiver, processor, storage exporter hoặc Kafka exporter |
| **query** | Cung cấp API truy vấn và Jaeger UI từ dữ liệu đã lưu | Storage extension và Jaeger Query extension |
| **ingester** | Đọc span từ Kafka rồi ghi vào storage | Kafka receiver, processor và storage exporter |
| **agent** | Chạy cạnh ứng dụng hoặc trên host để nhận trace cục bộ và chuyển tiếp tới collector | Receiver và exporter theo cấu hình agent |

Trong thực tế, hai kiểu triển khai phổ biến nhất là all-in-one và tách collector/query. Ingester xuất hiện khi cần Kafka làm tầng đệm bền vững giữa collector và storage. Jaeger có thể chạy vai trò agent, nhưng tài liệu Jaeger khuyến nghị dùng OpenTelemetry Collector chuẩn cho nhu cầu sidecar hoặc host agent, đặc biệt khi cần thu thập cả metrics và logs.

## 2. Cấu hình YAML quyết định pipeline

Jaeger v2 dùng định dạng cấu hình tương thích với OpenTelemetry Collector. File YAML mô tả các component ở cấp cao nhất, sau đó phần **service** kích hoạt extension và nối component vào pipeline.

Một pipeline trace có cấu trúc tổng quát:

~~~text
Ứng dụng OpenTelemetry SDK
          |
          v
       Receiver
          |
          v
       Processor
          |
          v
       Connector (nếu cần)
          |
          v
       Exporter
          |
          v
     Storage hoặc Kafka
~~~

Các nhóm component có nhiệm vụ khác nhau:

| Nhóm | Vai trò | Ví dụ trong Jaeger v2 |
| --- | --- | --- |
| **Receivers** | Nhận telemetry từ một giao thức hoặc nguồn | OTLP, Jaeger, Zipkin, Kafka |
| **Processors** | Kiểm soát, biến đổi hoặc lấy mẫu dữ liệu | memory limiter, batch, attributes, filter, tail sampling |
| **Connectors** | Nối hai pipeline hoặc tạo dữ liệu dẫn xuất | span metrics, forward |
| **Exporters** | Gửi dữ liệu tới đích tiếp theo | Jaeger storage, Kafka, OTLP, debug |
| **Extensions** | Cung cấp dịch vụ hoặc chức năng dùng chung ngoài pipeline | Jaeger storage, Jaeger query, remote sampling, health check |

Ví dụ, OTLP receiver tiếp nhận span từ ứng dụng; memory limiter giúp giới hạn áp lực bộ nhớ; batch processor gom span để gửi hiệu quả; Jaeger storage exporter ghi span vào backend đã khai báo trong storage extension. Nếu collector cần chuyển tiếp dữ liệu sang một cụm Kafka, pipeline có thể dùng Kafka exporter thay cho storage exporter.

### Component được khai báo và component được kích hoạt

Chỉ khai báo component trong YAML chưa có nghĩa là component đã chạy. Phần **service.pipelines** xác định receiver, processor, connector và exporter của từng pipeline. Phần **service.extensions** kích hoạt extension cần thiết cho tiến trình.

Các role ngoài cấu hình all-in-one mặc định cần được khởi chạy với file YAML tường minh, ví dụ **jaeger --config /etc/jaeger/config.yaml**. Jaeger v2 hỗ trợ tham chiếu biến môi trường bên trong file cấu hình, nhưng không đọc các biến cấu hình Jaeger v1 theo cùng cách cũ. Khi chuyển phiên bản, hãy chuyển các giá trị sang YAML và chỉ dùng biến môi trường cho những trường đã được cấu hình để nội suy.

Đối với Jaeger, **jaeger_storage** giữ cấu hình backend trace dùng chung cho các thành phần đọc và ghi. **jaeger_storage_exporter** tham chiếu backend đó để ghi span. **jaeger_query** cũng tham chiếu cùng backend để đọc trace và cung cấp API/UI. Vì thế, khi tách collector và query thành hai tiến trình, cả hai phải được cấu hình trỏ tới cùng một storage dùng chung.

Một pipeline collector tối giản có thể được nối như sau. Ví dụ dùng Elasticsearch làm backend; URL, thông tin xác thực, TLS và chính sách index cần được điều chỉnh theo môi trường:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      trace_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch:
    timeout: 1s

exporters:
  jaeger_storage_exporter:
    trace_storage: trace_store

service:
  extensions: [jaeger_storage]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Trong ví dụ, tên **trace_store** là định danh backend do người vận hành đặt. Storage exporter dùng đúng tên này qua trường **trace_storage**. Nếu đổi tên backend, tất cả tham chiếu tới nó phải được cập nhật nhất quán. Pipeline trên chỉ nhận trace qua OTLP; các giao thức khác cần receiver tương ứng được khai báo và đưa vào pipeline.

Đối với tiến trình query độc lập, cấu hình cần khai báo storage extension và query extension. Query extension tham chiếu backend trace bằng cùng tên đã dùng ở collector. Vì tiến trình query không nhận trace từ ứng dụng, cấu hình có thể dùng no-op receiver và exporter cho pipeline không xử lý dữ liệu:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      trace_store:
        elasticsearch:
          server_urls:
            - http://elasticsearch:9200
  jaeger_query:
    storage:
      traces: trace_store

receivers:
  nop: {}

exporters:
  nop: {}

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [nop]
      exporters: [nop]
~~~

Trong cấu hình query, backend phải trỏ tới cùng cụm Elasticsearch mà collector sử dụng. Các tiến trình query có thể khai báo cùng kiểu backend và cùng endpoint, sau đó dùng Secret hoặc cơ chế cấu hình an toàn của môi trường để cung cấp thông tin xác thực. Không dùng memory backend độc lập ở collector và query rồi kỳ vọng query nhìn thấy trace của collector: bộ nhớ của hai tiến trình là hai vùng dữ liệu khác nhau.

## 3. All-in-one: gộp collector và query

All-in-one chạy phần tiếp nhận trace và phần truy vấn trong cùng một tiến trình. Đây là cách nhanh nhất để bắt đầu học Jaeger, kiểm tra instrumentation hoặc chạy demo trên máy cá nhân.

Có thể khởi động cấu hình all-in-one mặc định bằng container:

~~~bash
docker run --rm --name jaeger \
  -p 16686:16686 \
  -p 4317:4317 \
  -p 4318:4318 \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Ứng dụng gửi trace OTLP gRPC tới cổng 4317 hoặc OTLP HTTP tới cổng 4318. Mở **http://localhost:16686** để xem Jaeger UI. Cấu hình all-in-one được đóng gói trong binary, vì vậy lệnh khởi động cơ bản không cần chỉ định file YAML.

Cấu hình mặc định dùng storage trong bộ nhớ tạm. Dữ liệu có thể truy vấn trong khi tiến trình còn chạy, nhưng sẽ mất khi container bị dừng hoặc khởi động lại. Đây là hành vi phù hợp cho thử nghiệm ngắn hạn, không phải lựa chọn lưu trữ production.

All-in-one vẫn có thể dùng backend ngoài thay cho memory. Cách này hữu ích khi muốn giữ cấu trúc đơn giản nhưng cần dữ liệu bền vững. Tuy nhiên, collector và query vẫn dùng chung tài nguyên tiến trình, nên khó điều chỉnh tài nguyên hoặc chính sách truy cập riêng cho luồng ghi và luồng đọc.

## 4. Tách collector và query

Khi hệ thống có nhiều dịch vụ phát trace, có thể triển khai collector và query thành các nhóm tiến trình riêng:

~~~text
Các ứng dụng OpenTelemetry
          |
          | OTLP
          v
   Collector Service
          |
          v
   Collector replicas
          |
          v
   Storage dùng chung
          ^
          |
     Query replicas
          |
          v
       Ingress
          |
          v
       Jaeger UI
~~~

Collector chỉ đảm nhiệm tiếp nhận và ghi trace. Query chỉ đảm nhiệm đọc dữ liệu, phục vụ API và UI. Cả hai cùng truy cập storage bền vững đã được cấu hình. Vì collector và query là các thành phần stateless, có thể chạy nhiều replica và mở rộng theo tải.

Tách vai trò giúp điều chỉnh tài nguyên theo từng loại tải:

- Khi lượng span đầu vào tăng, tăng replica collector hoặc điều chỉnh năng lực tiếp nhận và ghi storage.
- Khi nhiều người dùng tìm trace hoặc mở dashboard, tăng replica query mà không cần tăng collector.
- Có thể đặt chính sách mạng và quyền truy cập khác nhau: endpoint OTLP chỉ dành cho workload gửi telemetry, còn UI/API query chỉ dành cho người dùng và hệ thống được phép đọc trace.
- Có thể triển khai, cập nhật và quan sát từng nhóm độc lập hơn.

Đổi lại, kiến trúc này cần storage dùng chung có khả năng phục vụ cả luồng ghi và đọc, cùng cấu hình đồng nhất giữa các tiến trình. Nếu collector ghi vào backend A nhưng query đọc backend B, hệ thống vẫn có thể chạy bình thường nhưng UI không tìm thấy các trace vừa gửi.

## 5. Dùng Kafka để tách tiếp nhận và lưu trữ

Với lưu lượng lớn hoặc khi muốn có một tầng đệm bền vững giữa collector và storage, có thể đặt Kafka giữa hai vai trò:

~~~text
Ứng dụng
   |
   | OTLP
   v
Collector
   |
   | Kafka exporter
   v
Kafka topic chứa span
   |
   | Kafka receiver
   v
Ingester
   |
   | Jaeger storage exporter
   v
Storage dùng chung
   ^
   |
Query
   |
   v
Jaeger UI / Query API
~~~

Collector nhận trace từ ứng dụng và xuất span vào Kafka. Ingester đọc các message từ topic rồi ghi vào storage. Query đọc dữ liệu từ storage như trong kiến trúc tách collector/query thông thường.

Kafka đóng vai trò hàng đợi lưu trữ trung gian. Khi storage chậm hoặc tạm thời không sẵn sàng, Kafka có thể giữ message trong thời gian retention để ingester xử lý sau. Nhờ đó, collector không phải giữ toàn bộ áp lực ghi trực tiếp lên storage trong cùng một đường đi đồng bộ.

Một số điểm cần tính toán:

- **Partition và consumer group:** số partition giới hạn mức song song hữu ích của nhóm ingester. Phân vùng cần đủ để mở rộng tải nhưng không nên tăng tùy tiện.
- **Retention:** thời gian lưu topic phải đủ dài cho thời gian storage gián đoạn và thời gian khôi phục dự kiến.
- **Consumer lag:** theo dõi khoảng cách giữa message mới nhất và vị trí ingester đã đọc. Lag tăng liên tục cho thấy năng lực xử lý đang thấp hơn tốc độ đầu vào.
- **Backpressure:** điều chỉnh số consumer, batch, giới hạn bộ nhớ và tài nguyên ingester để tránh làm quá tải storage.
- **Lỗi ghi storage:** cần xác định cách retry, xử lý message không thể ghi và cảnh báo khi dữ liệu bị từ chối.

Kafka làm giảm sự phụ thuộc tức thời giữa collector và storage, nhưng không tự bảo đảm không mất dữ liệu. Độ bền còn phụ thuộc cấu hình replication, acknowledgement, retention, producer retry, consumer offset và chính sách xử lý lỗi. Cần kiểm tra toàn bộ đường đi thay vì chỉ nhìn trạng thái Kafka broker.

## 6. Vai trò của storage trong kiến trúc

Storage là nơi giữ trạng thái trace sau khi pipeline tiếp nhận hoàn tất. Collector hoặc ingester ghi span vào backend; query đọc lại span để dựng trace. Với kiến trúc nhiều tiến trình, storage là điểm nối dữ liệu chung giữa các vai trò.

Jaeger v2 dùng **jaeger_storage** extension để khai báo các backend trace và metric. Các component khác tham chiếu backend theo tên. Storage exporter ghi span; query extension đọc trace và cung cấp các API. Một số kiểu storage có thể dùng cho demo, nhưng production thường cần backend bền vững và có khả năng mở rộng phù hợp với lưu lượng.

Khi chọn storage, cần xem xét:

- Tốc độ ghi trung bình và đỉnh, số span mỗi giây và kích thước trung bình của span.
- Tốc độ truy vấn, thời gian tìm trace và số người dùng truy cập đồng thời.
- Thời gian lưu dữ liệu, dung lượng tăng theo ngày và chính sách xóa dữ liệu cũ.
- Cơ chế dự phòng, sao lưu, phục hồi và nâng cấp schema.
- TLS, xác thực, phân quyền và quản lý thông tin đăng nhập.

Không nên xem một backend memory cục bộ như storage dùng chung giữa nhiều Pod. Mỗi tiến trình có bộ nhớ riêng; khi Pod bị thay thế, dữ liệu trong bộ nhớ có thể mất. Nếu dùng một backend local như Badger, cần hiểu giới hạn về số instance và khả năng mở rộng của cách triển khai đó. Đối với kiến trúc collector/query nhiều replica, hãy dùng storage ngoài mà tất cả replica cần thiết đều truy cập được.

## 7. Triển khai các vai trò trên Kubernetes

Trong Kubernetes, cùng một image Jaeger v2 có thể được dùng trong nhiều Deployment. Mỗi Deployment mount một ConfigMap chứa cấu hình role tương ứng và khởi chạy binary với tham số **--config** trỏ tới file đã mount.

| Workload Kubernetes | Cấu hình Jaeger | Service thường công bố |
| --- | --- | --- |
| **jaeger-collector** | OTLP receiver, processor, storage exporter hoặc Kafka exporter | OTLP gRPC 4317 và OTLP HTTP 4318 |
| **jaeger-query** | Storage extension và query extension | HTTP UI/API 16686; gRPC query 16685 |
| **jaeger-ingester** | Kafka receiver, processor và storage exporter | Thường chỉ cần truy cập Kafka và storage; cổng metrics phục vụ giám sát |
| **jaeger-all-in-one** | Cấu hình collector và query kết hợp | OTLP 4317/4318 và UI/API 16686 |

Một cách bố trí phổ biến:

1. Tạo ConfigMap riêng cho collector, query và ingester. Giữ cấu hình của từng role dễ đọc và có thể review.
2. Tạo Secret cho mật khẩu storage, chứng thư TLS và thông tin xác thực Kafka. Tránh ghi bí mật trực tiếp vào ConfigMap hoặc file cấu hình được commit vào Git.
3. Tạo Deployment và Service riêng cho collector, query; chỉ tạo ingester khi dùng Kafka.
4. Cấu hình OpenTelemetry SDK của ứng dụng gửi OTLP tới DNS Service của collector.
5. Đưa UI qua Ingress hoặc reverse proxy có TLS và xác thực. Không công khai cổng ingest hoặc query rộng hơn nhu cầu thực tế.
6. Kết nối collector, ingester và query tới cùng backend storage theo tên backend được khai báo trong cấu hình của từng tiến trình.
7. Thiết lập readiness, liveness, giới hạn CPU/bộ nhớ và giám sát metric của từng workload.

Ví dụ, collector có thể chạy nhiều replica sau một Kubernetes Service ổn định. Khi số ứng dụng hoặc lưu lượng trace tăng, Horizontal Pod Autoscaler có thể tăng replica theo CPU, bộ nhớ hoặc metric tùy chỉnh. Query cũng có thể mở rộng độc lập theo tải đọc. Storage và Kafka cần kế hoạch mở rộng riêng vì đây là các hệ thống giữ trạng thái.

Đối với môi trường production, không nên để cấu hình mặc định của all-in-one với memory storage làm backend dùng lâu dài. Hãy chọn storage bền vững, đặt chính sách lưu trữ và bảo vệ API/UI. Jaeger v2 có thể được quản lý trên Kubernetes bằng OpenTelemetry Operator hoặc Helm chart hỗ trợ Jaeger v2; cần kiểm tra phiên bản chart/operator và schema cấu hình tương ứng với image đang triển khai.

## 8. Chọn vai trò theo yêu cầu vận hành

Không có một topology duy nhất phù hợp với mọi hệ thống. Hãy chọn theo lưu lượng, yêu cầu lưu dữ liệu và cách đội vận hành muốn tách trách nhiệm.

| Nhu cầu | Cách triển khai phù hợp | Lý do |
| --- | --- | --- |
| Học tập, demo, kiểm tra nhanh | All-in-one với memory storage | Ít thành phần, dễ khởi động và xóa môi trường |
| Production nhỏ, ít thay đổi tải | All-in-one với storage bền vững | Đơn giản khi chưa cần tách luồng đọc/ghi |
| Nhiều ứng dụng gửi trace, nhiều người truy vấn | Collector và query riêng | Mở rộng và kiểm soát hai luồng độc lập |
| Lưu lượng ghi biến động hoặc cần hàng đợi trung gian | Collector, Kafka, ingester và query | Kafka hấp thụ tải ngắn hạn và tách collector khỏi tốc độ ghi storage |
| Cần làm giàu telemetry tại node hoặc sidecar | OpenTelemetry Collector trước Jaeger | Dùng cùng collector cho trace, metrics, logs và xử lý tại nguồn |

Khi dùng storage ngoài, all-in-one và mô hình collector/query đều có thể chạy nhiều instance. Tuy nhiên, tách collector và query cho phép phân bổ tài nguyên và chính sách truy cập theo từng luồng rõ ràng hơn. Nếu chỉ cần một UI đơn giản và tải thấp, việc tách quá nhiều role có thể làm tăng chi phí vận hành mà không đem lại lợi ích tương xứng.

## 9. Cách chẩn đoán khi một role không hoạt động

Khi trace không xuất hiện hoặc UI không truy vấn được dữ liệu, hãy kiểm tra theo ranh giới role. Điều này giúp tránh nhầm lỗi cấu hình receiver với lỗi query hoặc storage.

| Triệu chứng | Role hoặc thành phần cần kiểm tra | Việc cần làm |
| --- | --- | --- |
| Ứng dụng không kết nối được endpoint OTLP | Collector receiver và Kubernetes Service | Kiểm tra endpoint, port 4317/4318, protocol, DNS, NetworkPolicy và địa chỉ bind |
| Collector nhận span nhưng storage không có dữ liệu | Pipeline collector, processor và exporter | Xác nhận traces pipeline nối đúng receiver, processor và Jaeger storage exporter; xem lỗi exporter và backend |
| Collector chạy nhưng không nhận dữ liệu | Service pipeline và receiver | Kiểm tra receiver đã được đưa vào pipeline và extension cần thiết đã được kích hoạt |
| Storage có dữ liệu nhưng UI không tìm thấy trace | Query extension và storage | Kiểm tra query extension có chạy và tham chiếu đúng backend dùng chung |
| UI/API không truy cập được | Query Service, Ingress và xác thực | Kiểm tra cổng HTTP 16686, route, TLS, proxy và quyền truy cập |
| Kafka topic có message nhưng trace không vào storage | Ingester, Kafka receiver và storage exporter | Kiểm tra topic, consumer group, partition, consumer lag, quyền Kafka và lỗi ghi storage |
| Dữ liệu biến mất sau khi Pod khởi động lại | Storage backend | Kiểm tra có đang dùng memory storage hoặc volume tạm hay không |
| Một số span biến mất giữa các bước | Processor và sampling | Kiểm tra filter, tail sampling, giới hạn bộ nhớ, queue và số liệu accepted/refused/sent/failed |

Trong cấu hình Collector, một component có thể được khai báo nhưng không hoạt động nếu chưa được đưa vào pipeline hoặc chưa được liệt kê trong **service.extensions**. Khi đọc log khởi động, hãy tìm lỗi không nhận diện component, lỗi cấu hình component và lỗi khởi tạo pipeline. Một lỗi tên backend cũng có thể làm collector ghi vào nơi khác hoặc khiến query không đọc được storage dự kiến.

Với kiến trúc Kafka, cần theo dõi cả collector và ingester. Collector có thể gửi thành công vào Kafka trong khi ingester bị dừng hoặc không theo kịp. Trong tình huống đó, dữ liệu vẫn nằm trong topic nhưng chưa xuất hiện trên UI vì query chỉ đọc storage. Ngược lại, nếu consumer lag thấp nhưng exporter ghi storage lỗi, vấn đề nằm ở chặng ingester-to-storage.

Đừng dùng sự hiện diện của UI như bằng chứng rằng pipeline ingest đang hoạt động. Query có thể phục vụ trang giao diện bình thường ngay cả khi collector không nhận được span nào. Hãy kiểm tra riêng từng chặng: ứng dụng tới receiver, receiver qua processor, exporter tới storage và query đọc từ storage.

## 10. Bài thực hành

Hãy triển khai hai cấu hình Jaeger v2 trong một môi trường thử nghiệm:

**Lần một: all-in-one**

1. Khởi chạy image Jaeger v2 bằng cấu hình mặc định.
2. Cấu hình một ứng dụng OpenTelemetry gửi OTLP tới collector.
3. Gửi một số request và xác nhận trace xuất hiện trên UI.
4. Khởi động lại container, rồi quan sát tác động của memory storage tới dữ liệu đã thu thập.

**Lần hai: collector và query tách riêng**

1. Chuẩn bị một backend storage dùng chung và tạo cấu hình collector có OTLP receiver cùng Jaeger storage exporter.
2. Tạo cấu hình query với Jaeger storage extension và Jaeger Query extension tham chiếu cùng backend.
3. Chạy hai Deployment bằng cùng image Jaeger v2 nhưng dùng hai ConfigMap khác nhau.
4. Tạo Kubernetes Service cho OTLP collector và query UI/API; gửi trace từ ứng dụng qua Service collector.
5. Mở UI qua Service query và xác nhận trace được đọc từ backend chung.
6. Tăng replica collector, sau đó tăng replica query. Quan sát cách hai nhóm workload có thể mở rộng độc lập.

Khi hoàn thành, hãy giải thích vì sao hai Pod cùng image có thể có vai trò khác nhau; component nào nhận, xử lý, ghi và truy vấn span; tại sao storage phải dùng chung; và vì sao UI vẫn có thể hoạt động khi pipeline ingest đang lỗi.

## 11. Tài liệu tham khảo

- [Jaeger v2.23 – Architecture](https://www.jaegertracing.io/docs/2.23/architecture/): các role, component và lựa chọn topology.
- [Jaeger v2.23 – Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/): cấu trúc YAML, pipeline, storage extension, query extension và exporter.
- [Jaeger v2.23 – Deployment](https://www.jaegertracing.io/docs/2.23/deployment/): cách chạy binary/container, cấu hình và mở rộng collector/query.
- [Jaeger v2.23 – Getting Started](https://www.jaegertracing.io/docs/2.23/getting-started/): chạy all-in-one và gửi trace thử nghiệm.
- [Jaeger v2.23 – Deploying on Kubernetes](https://www.jaegertracing.io/docs/2.23/deployment/kubernetes/): triển khai bằng OpenTelemetry Operator hoặc Helm chart.
- [Jaeger v2.23 – APIs](https://www.jaegertracing.io/docs/2.23/architecture/apis/): API ingest, query và remote sampling.
