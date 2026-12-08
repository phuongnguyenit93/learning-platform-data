# Kết nối Jaeger với cụm lưu trữ và xác minh phiên bản được hỗ trợ

Jaeger v2 nhận trace qua OTLP, xử lý span trong pipeline OpenTelemetry Collector và ghi dữ liệu vào storage backend được khai báo trong extension **jaeger_storage**. Với triển khai cần lưu trace lâu dài và tìm kiếm theo service, operation hoặc tag, Elasticsearch và OpenSearch là hai backend phân tán thường được lựa chọn.

Kết nối thành công không chỉ có nghĩa Jaeger mở được TCP tới cổng 9200. Jaeger cần nhận diện đúng loại backend, phát hiện hoặc được cấu hình đúng phiên bản API, xác thực được tài khoản, tin cậy chứng thư TLS, tạo hoặc dùng đúng index mapping, ghi span và đọc lại được trace. Bài này hướng dẫn kiểm tra lần lượt các điều kiện đó cho Jaeger v2.

## 1. Vai trò của storage trong kiến trúc Jaeger v2

Jaeger v2 được xây dựng trên framework OpenTelemetry Collector. Một cấu hình triển khai thường có các thành phần:

- **OTLP receiver** nhận span từ ứng dụng hoặc OpenTelemetry Collector khác.
- **Batch processor** gom span trước khi chuyển tới storage.
- **jaeger_storage** khai báo một hoặc nhiều backend lưu trace.
- **jaeger_storage_exporter** chọn backend đích để ghi span.
- **jaeger_query** chọn backend để đọc trace và phục vụ Jaeger UI/Query API.

~~~text
Ứng dụng Java / Go / .NET
          |
          | OTLP gRPC hoặc HTTP
          v
     Jaeger v2
          |
          +--> OTLP receiver
          |
          +--> Batch processor
          |
          +--> jaeger_storage_exporter
                    |
                    v
              jaeger_storage
                    |
             +------+------+
             |             |
             v             v
       Elasticsearch   OpenSearch
             |             |
             +------+------+
                    |
                    v
               jaeger_query
                    |
                    v
                Jaeger UI
~~~

Tên backend phải được tham chiếu nhất quán ở cả nơi ghi và nơi đọc. Nếu exporter ghi vào backend **primary** nhưng **jaeger_query.storage.traces** trỏ sang backend khác, trace có thể đã được lưu nhưng không xuất hiện trong UI.

Jaeger cần storage bền vững cho dữ liệu production. In-memory storage phù hợp cho thử nghiệm ngắn vì dữ liệu mất khi tiến trình dừng và bị giới hạn bởi dung lượng bộ nhớ. Tài liệu Jaeger liệt kê Cassandra, Elasticsearch và OpenSearch là các backend phân tán được hỗ trợ chính; ClickHouse được mô tả là backend thử nghiệm. Jaeger khuyến nghị OpenSearch thay Cassandra cho triển khai production quy mô lớn khi cần khả năng tìm kiếm mạnh. [Tài liệu Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/).

## 2. Xác minh phiên bản backend trước khi cấu hình

Không nên chọn phiên bản Elasticsearch hoặc OpenSearch chỉ dựa vào việc server trả lời HTTP. Một backend có thể hoạt động ở mức REST cơ bản nhưng không tương thích với mapping, query hoặc API mà Jaeger dùng để ghi và tìm trace.

Ma trận được tài liệu Jaeger v2.23 công bố:

| Backend | Phiên bản được tài liệu v2.23 liệt kê | Cơ chế nhận diện |
| --- | --- | --- |
| Elasticsearch | 7.x, 8.x | Jaeger đọc phiên bản từ endpoint root/ping |
| OpenSearch | 1.x, 2.x, 3.x | Jaeger đọc thông tin tương thích từ endpoint root/ping |

Với OpenSearch, cơ chế tương thích dựa trên API tương thích chủ yếu với Elasticsearch 7.10.2. Jaeger dùng thông tin này để chọn index mapping và REST API tương ứng. Điều đó không có nghĩa OpenSearch là Elasticsearch hoặc có thể đổi tên component backend tùy ý. [Elasticsearch](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/) · [OpenSearch](https://www.jaegertracing.io/docs/2.23/storage/opensearch/).

Trước khi triển khai:

1. Ghi lại phiên bản chính xác của Jaeger image/binary, không chỉ ghi v2.
2. Ghi lại phiên bản và bản phân phối của cụm storage.
3. Mở trang storage tương ứng với đúng phiên bản Jaeger đang chạy.
4. Đối chiếu major version với danh sách được hỗ trợ.
5. Nếu phiên bản storage không nằm trong danh sách, xem trạng thái hỗ trợ của release mới hơn và thử nghiệm trên môi trường staging trước khi dùng production.

Không suy ra khả năng tương thích chỉ từ việc endpoint gốc hoặc endpoint cluster health trả HTTP 200. Cần đối chiếu ma trận phiên bản của release Jaeger cụ thể và kiểm tra đường ghi/đọc thực tế.

## 3. Kiểm tra phiên bản và sức khỏe cụm từ endpoint

Jaeger phát hiện phiên bản backend tự động thông qua endpoint root/ping. Có thể kiểm tra thủ công từ máy hoặc container có quyền truy cập mạng tới storage:

~~~bash
# Elasticsearch
curl --fail --silent --show-error \
  --cacert /etc/jaeger/certs/storage-ca.crt \
  -u "$ES_USERNAME:$ES_PASSWORD" \
  https://elasticsearch.example.internal:9200/

# OpenSearch
curl --fail --silent --show-error \
  --cacert /etc/jaeger/certs/storage-ca.crt \
  -u "$OS_USERNAME:$OS_PASSWORD" \
  https://opensearch.example.internal:9200/
~~~

Phản hồi gốc thường có trường version.number và thông tin tên/phiên bản build. Đối với OpenSearch, phản hồi còn giúp nhận diện sản phẩm và lớp tương thích API. Không dùng tùy chọn bỏ xác minh TLS trong lệnh kiểm tra production; hãy cung cấp CA đúng để xác minh certificate chain và hostname.

Kiểm tra trạng thái cụm:

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/jaeger/certs/storage-ca.crt \
  -u "$ES_USERNAME:$ES_PASSWORD" \
  'https://elasticsearch.example.internal:9200/_cluster/health?wait_for_status=yellow&timeout=30s'
~~~

Thay URL và biến thông tin xác thực cho OpenSearch khi kiểm tra cụm đó. Trạng thái green cho biết primary và replica shards đều được phân bổ; yellow thường cho biết primary shards hoạt động nhưng một số replica chưa được phân bổ. Red nghĩa là có primary shard chưa sẵn sàng, cần xử lý trước khi đưa Jaeger vào sử dụng.

Kiểm tra thêm node và index sau khi Jaeger bắt đầu ghi:

~~~bash
curl --fail --silent --show-error \
  --cacert /etc/jaeger/certs/storage-ca.crt \
  -u "$ES_USERNAME:$ES_PASSWORD" \
  'https://elasticsearch.example.internal:9200/_cat/nodes?v'

curl --fail --silent --show-error \
  --cacert /etc/jaeger/certs/storage-ca.crt \
  -u "$ES_USERNAME:$ES_PASSWORD" \
  'https://elasticsearch.example.internal:9200/_cat/indices/jaeger-*?v'
~~~

Các lệnh _cat là công cụ kiểm tra dành cho operator. Tài khoản Jaeger không nhất thiết cần quyền truy cập các endpoint quản trị này; có thể dùng tài khoản vận hành riêng để kiểm tra.

## 4. Cấu hình Jaeger v2 với Elasticsearch

Trong Jaeger v2, khai báo cụm Elasticsearch dưới **extensions.jaeger_storage.backends**. Thuộc tính **server_urls** nhận danh sách URL đầy đủ, bao gồm scheme và cổng. Phần **jaeger_storage_exporter.trace_storage** và **jaeger_query.storage.traces** phải cùng trỏ tới tên backend.

Ví dụ cấu hình tối thiểu:

~~~yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      primary:
        elasticsearch:
          server_urls:
            - https://es-01.example.internal:9200
            - https://es-02.example.internal:9200
          auth:
            basic:
              username: ${env:ES_USERNAME}
              password_file: /run/secrets/es_password
          tls:
            ca_file: /etc/jaeger/certs/storage-ca.crt
          indices:
            index_prefix: jaeger

  jaeger_query:
    storage:
      traces: primary

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
~~~

Đây là cấu hình minh họa cho basic authentication và TLS. Hãy mount file password và CA certificate vào đúng container, giới hạn quyền đọc file secret, đồng thời cấp ES_USERNAME qua secret của môi trường triển khai. Không commit mật khẩu hoặc private key vào file YAML hay repository.

Nếu cụm dùng API key hoặc bearer token, Jaeger có các khối xác thực tương ứng dưới auth. Chỉ cấu hình một phương thức xác thực cho mỗi backend vì basic, bearer token và API key đều sử dụng HTTP Authorization header. Tài liệu bảo mật Jaeger v2.23 xác nhận Elasticsearch hỗ trợ TLS, mTLS, basic authentication, bearer token và API key. [Securing Jaeger](https://www.jaegertracing.io/docs/2.23/deployment/security/).

Nếu cần override phiên bản backend, cấu hình version chỉ nên được đặt khi tài liệu của đúng Jaeger release yêu cầu hoặc khi operator có lý do rõ ràng. Mặc định, hãy để Jaeger tự nhận diện phiên bản từ root/ping; override sai có thể khiến Jaeger chọn mapping/API không phù hợp.

## 5. Cấu hình Jaeger v2 với OpenSearch

Cấu trúc OpenSearch gần giống Elasticsearch, nhưng tên component phải là opensearch. Không đặt cấu hình OpenSearch dưới khóa elasticsearch chỉ vì OpenSearch duy trì tương thích API.

~~~yaml
service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]

extensions:
  jaeger_storage:
    backends:
      primary:
        opensearch:
          server_urls:
            - https://os-01.example.internal:9200
            - https://os-02.example.internal:9200
          auth:
            basic:
              username: ${env:OS_USERNAME}
              password_file: /run/secrets/os_password
          tls:
            ca_file: /etc/jaeger/certs/storage-ca.crt
          indices:
            index_prefix: jaeger

  jaeger_query:
    storage:
      traces: primary

receivers:
  otlp:
    protocols:
      grpc:
        endpoint: 0.0.0.0:4317
      http:
        endpoint: 0.0.0.0:4318

processors:
  batch: {}

exporters:
  jaeger_storage_exporter:
    trace_storage: primary
~~~

Thay URL, tên secret, CA và thông tin xác thực bằng giá trị của môi trường thực tế. Nếu OpenSearch dùng IAM hoặc một cơ chế ký request ở lớp proxy, hãy cấu hình authenticator phù hợp với kiến trúc đó và xác minh quyền truy cập từ chính Jaeger process.

Tài liệu Jaeger cung cấp file cấu hình mẫu riêng cho Elasticsearch và OpenSearch trong source release. Dùng cấu hình mẫu gắn với tag Jaeger đang triển khai làm điểm đối chiếu khi schema thay đổi: [config-elasticsearch.yaml](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-elasticsearch.yaml) và [config-opensearch.yaml](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-opensearch.yaml).

## 6. Kết nối mạng và DNS từ đúng nơi chạy Jaeger

Một lỗi phổ biến là kiểm tra storage từ laptop thành công nhưng Jaeger container hoặc Pod không truy cập được. Địa chỉ localhost bên trong container là chính container đó, không phải máy host và cũng không phải Pod storage.

Trước khi khởi động Jaeger, kiểm tra:

- DNS của hostname storage có phân giải được trong network namespace của Jaeger không.
- Cổng HTTP(S) của storage có được NetworkPolicy, firewall và security group cho phép không.
- Load balancer hoặc Service có trỏ tới node khỏe mạnh không.
- Certificate SAN có khớp hostname mà Jaeger dùng không.
- Mọi node mà client có thể được chuyển tới đều có địa chỉ mà Jaeger truy cập được.

Trong Kubernetes, URL thường dùng DNS Service nội bộ, ví dụ:

~~~yaml
server_urls:
  - https://opensearch-cluster.observability.svc.cluster.local:9200
~~~

Tên namespace và Service phải khớp với cluster thật. Nếu storage chạy ngoài Kubernetes, dùng DNS hoặc endpoint nội bộ được phép truy cập từ Pod. Không dùng IP tạm thời của một Pod storage làm endpoint lâu dài.

Jaeger không bật sniffing mặc định. Sniffing cho phép client khám phá các node khác từ một node seed, nhưng có thể gây lỗi nếu cluster công bố địa chỉ nội bộ mà Jaeger không thể truy cập, thường gặp ở môi trường cloud hoặc khi có proxy. Chỉ bật sniffing.enabled khi tất cả địa chỉ node được khám phá đều có thể truy cập trực tiếp từ Jaeger.

## 7. Xác thực, quyền và TLS

Tài khoản storage của Jaeger cần đủ quyền cho cả đường ghi lẫn đường đọc. Quyền chính xác phụ thuộc cách quản lý index và mapping, nhưng thường cần:

- Kiểm tra thông tin phiên bản và kết nối.
- Tạo hoặc cập nhật index template/mapping nếu create_mappings được bật.
- Tạo index và ghi tài liệu span/service/dependency/sampling.
- Thực hiện truy vấn tìm kiếm và đọc trace.
- Dùng các alias hoặc index đã cấu hình nếu cluster sử dụng rollover.

Không cấp tài khoản superuser cho Jaeger nếu có thể tạo role giới hạn đúng index và thao tác cần thiết. Tách tài khoản operator quản trị cluster khỏi tài khoản chạy Jaeger. Với OpenSearch, dùng role và index permissions tương ứng; với Elasticsearch, dùng role/API key theo chính sách của Elastic.

Jaeger v2.23 hỗ trợ TLS và mTLS cho kết nối từ Collector/Ingester/Query tới Elasticsearch và OpenSearch. Bảng hỗ trợ xác thực của Jaeger cũng liệt kê basic, bearer token và API key cho hai backend này. Hãy dùng HTTPS, CA tin cậy và xác minh hostname trong production. Chỉ dùng insecure_skip_verify trong môi trường thử nghiệm cô lập, không dùng nó để né lỗi chứng thư ở production.

Khi dùng Kubernetes Secret:

~~~yaml
volumes:
  - name: storage-credentials
    secret:
      secretName: jaeger-storage-credentials
  - name: storage-ca
    secret:
      secretName: storage-ca

containers:
  - name: jaeger
    volumeMounts:
      - name: storage-credentials
        mountPath: /run/secrets
        readOnly: true
      - name: storage-ca
        mountPath: /etc/jaeger/certs
        readOnly: true
~~~

Đoạn YAML chỉ minh họa cách mount file; ghép nó vào Pod template của workload Jaeger hiện tại và bảo đảm tên file bên trong khớp với password_file và ca_file. Không lưu password dạng plain text trong values file hoặc manifest đã commit.

## 8. Mapping, index template và cấu hình index

Jaeger cần mapping phù hợp để lưu span và tìm kiếm theo service, operation, thời gian và tags. Với Elasticsearch/OpenSearch, Jaeger tạo index template khi khởi động nếu create_mappings được bật (mặc định trong cấu hình backend). Vì vậy, một cụm mới thường không cần chạy bước khởi tạo thủ công ngoài việc cài đặt và chạy backend.

Ví dụ cấu hình index cơ bản:

~~~yaml
indices:
  index_prefix: jaeger
  spans:
    shards: 3
    replicas: 1
  services:
    shards: 1
    replicas: 1
  dependencies:
    shards: 1
    replicas: 1
  sampling:
    shards: 1
    replicas: 1
~~~

Các giá trị shard/replica chỉ là ví dụ cho môi trường lab. Chúng được quyết định khi index được tạo; số lượng phù hợp phụ thuộc dung lượng trace, tốc độ ghi, truy vấn, số node và chính sách HA. Không sao chép số shard từ ví dụ sang production mà chưa tính toán. Với cluster một node, replica không thể được phân bổ nên health có thể ở trạng thái yellow; điều đó khác với việc primary shard không hoạt động.

Nếu index template được quản lý ngoài Jaeger, đặt create_mappings: false sau khi đã cài template đúng schema. Không tắt tạo mapping trước khi bảo đảm các template/index cần thiết đã được provision. Sai mapping có thể khiến một số span bị từ chối do xung đột kiểu dữ liệu.

## 9. Rollover và retention cho Elasticsearch

Jaeger hỗ trợ index theo thời gian, manual rollover và Elasticsearch ILM:

| Cách quản lý | Cách hoạt động | Khi phù hợp |
| --- | --- | --- |
| Time-based (mặc định) | Jaeger tạo index theo ngày hoặc giờ | Lab và triển khai đơn giản |
| Manual rollover | Công cụ rollover tạo index và alias; lịch chạy quản lý rollover/retention | Operator muốn tự kiểm soát |
| Elasticsearch ILM | Elasticsearch quản lý rollover và xóa index theo policy | Triển khai cần retention tự động |

Với ILM, Jaeger yêu cầu sử dụng read/write aliases và template được chuẩn bị bằng công cụ rollover initializer; khi đó phải đặt create_mappings: false. ILM là tính năng của Elasticsearch; không áp dụng nguyên xi cấu hình ILM cho OpenSearch. Với OpenSearch, dùng cơ chế quản lý index/retention được hỗ trợ bởi phiên bản OpenSearch và cấu hình Jaeger tương ứng.

Retention cần được tính theo tổng số span, kích thước document, replication, index overhead và thời gian cần điều tra. Xóa index đồng nghĩa trace trong khoảng thời gian đó không còn tìm được. Hãy đồng bộ retention của trace data với yêu cầu incident response, audit và chi phí storage.

## 10. Kiểm tra ghi và đọc trace đầu cuối

Sau khi cấu hình storage:

1. Khởi động Jaeger và kiểm tra log cho biết jaeger_storage, backend và query extension đã nạp thành công.
2. Xác nhận Jaeger có thể kết nối, xác thực và đọc thông tin phiên bản từ backend.
3. Gửi một trace thử nghiệm qua OTLP gRPC 4317 hoặc OTLP HTTP 4318.
4. Ghi lại trace ID từ ứng dụng hoặc dữ liệu test.
5. Kiểm tra index Jaeger xuất hiện trong Elasticsearch/OpenSearch.
6. Tìm trace theo ID trong Jaeger UI hoặc Query API.
7. Tìm theo service và operation để xác nhận các index phụ trợ cũng hoạt động.
8. Gửi thêm một trace có span con để xác nhận dữ liệu trace được ghi đầy đủ.

Đừng chỉ xác nhận HTTP 200 ở OTLP receiver. Receiver có thể nhận span nhưng storage exporter có thể thất bại ở bước ghi. Hãy đối chiếu log, metric exporter, index và khả năng truy vấn lại bằng trace ID.

Elasticsearch/OpenSearch có độ trễ giữa lúc ghi document và lúc document xuất hiện trong search. Một phản hồi _bulk thành công xác nhận backend đã nhận/ghi document theo chế độ durability hiện tại; nó không đảm bảo search index đã refresh ngay. Với refresh interval mặc định khoảng một giây, trace có thể cần chờ trước khi xuất hiện trong truy vấn tìm kiếm. Không ép refresh sau mỗi lần ghi vì điều đó làm giảm throughput.

Jaeger Elasticsearch writer mặc định dùng write_mode async: span được đưa vào buffer và pipeline có thể tiếp tục trước khi bulk flush hoàn tất. Lỗi flush được ghi log/metric nhưng không được trả ngược cho sender đã được báo chấp nhận. write_mode sync chờ phản hồi _bulk và trả lỗi khi span không được lưu, đổi lại tăng latency ghi. Chọn chế độ theo yêu cầu durability, throughput và cơ chế retry của pipeline.

## 11. Troubleshooting khi Jaeger không kết nối được storage

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Connection refused hoặc timeout | Sai URL/cổng, firewall, DNS hoặc Service chưa sẵn sàng | Kiểm tra từ container/Pod Jaeger, DNS và NetworkPolicy |
| TLS handshake hoặc x509 error | CA không tin cậy, certificate hết hạn hoặc SAN không khớp hostname | Kiểm tra ca_file, certificate chain và URL |
| HTTP 401 | Sai username/password, token hoặc API key | Kiểm tra secret mount và auth method |
| HTTP 403 | Tài khoản xác thực được nhưng thiếu quyền index/search | Kiểm tra role và quyền trên index/template |
| Backend version không nhận diện | Proxy chặn root/ping, endpoint không trả metadata hoặc dùng backend chưa được hỗ trợ | Kiểm tra endpoint gốc, phiên bản và release compatibility matrix |
| Jaeger khởi động nhưng không ghi span | Exporter trỏ sai backend name hoặc bulk request bị từ chối | Kiểm tra trace_storage, log exporter và bulk response |
| Có index nhưng không tìm được trace | Query trỏ backend khác, alias/index prefix sai hoặc dữ liệu chưa refresh | Kiểm tra jaeger_query.storage.traces, prefix, alias và thời gian refresh |
| Mapping conflict hoặc document bị từ chối | Attribute có kiểu không nhất quán hoặc template cũ | Kiểm tra lỗi per-item trong bulk response và mapping |
| HTTP 429 | Backend quá tải hoặc write queue bị back-pressure | Kiểm tra thread pool, indexing pressure, shard và throughput |
| Jaeger không truy cập được node sau sniffing | Cluster quảng bá địa chỉ node nội bộ không thể route từ Jaeger | Tắt sniffing hoặc sửa network/address advertisement |
| Search chỉ thấy dữ liệu gần đây | Retention, time-based index hoặc alias lookback không bao phủ dữ liệu cũ | Kiểm tra lifecycle/cleaner, alias và max_span_age |

Khi gặp mapping conflict, không xóa index để thử lại trên production. Xác định field và kiểu dữ liệu bị xung đột, so sánh template với schema của đúng Jaeger release, rồi lập kế hoạch reindex/migration nếu cần. Xóa index có thể làm mất dữ liệu truy vết lịch sử.

## 12. Checklist xác minh trước khi đưa vào production

- [ ] Phiên bản Jaeger và phiên bản Elasticsearch/OpenSearch nằm trong ma trận được release hỗ trợ.
- [ ] Jaeger Pod truy cập được tất cả endpoint server_urls.
- [ ] TLS xác minh được CA, hostname và thời hạn chứng thư.
- [ ] Tài khoản Jaeger dùng secret và có quyền tối thiểu cần thiết.
- [ ] jaeger_storage.backends khai báo đúng loại backend.
- [ ] jaeger_storage_exporter.trace_storage trỏ tới đúng backend.
- [ ] jaeger_query.storage.traces đọc cùng backend mà exporter ghi.
- [ ] Index prefix, template, shard và replica phù hợp với tải dự kiến.
- [ ] Cơ chế retention/rollover đã được chọn và có người vận hành.
- [ ] Có thể gửi một trace thử nghiệm và truy vấn lại bằng trace ID.
- [ ] Log và metric cho phép phát hiện lỗi bulk write, 401/403, 429 và query failure.
- [ ] Có kế hoạch backup/restore và kiểm tra khả năng phục hồi của storage cluster.

## 13. Bài thực hành

Tạo một cụm Elasticsearch hoặc OpenSearch thử nghiệm, sau đó triển khai Jaeger v2 với storage backend tương ứng.

Thực hiện:

1. Ghi lại phiên bản backend bằng endpoint gốc và đối chiếu với ma trận Jaeger v2.23.
2. Kiểm tra cluster health, node và DNS từ môi trường mà Jaeger sẽ chạy.
3. Tạo tài khoản có quyền cần thiết, bật HTTPS và cấp CA certificate cho Jaeger.
4. Cấu hình jaeger_storage.backends.primary bằng elasticsearch hoặc opensearch.
5. Cấu hình jaeger_storage_exporter.trace_storage và jaeger_query.storage.traces cùng trỏ tới primary.
6. Khởi động Jaeger và xác nhận backend version được nhận diện.
7. Gửi một trace OTLP, ghi lại trace ID và tìm trace trong Jaeger UI.
8. Kiểm tra index Jaeger, mapping và quyền truy vấn.
9. Thử sai mật khẩu, sai CA hoặc thiếu quyền trong môi trường lab; đọc log và phân biệt lỗi 401, 403, TLS và network.
10. Nếu dùng Elasticsearch, thử chế độ index theo thời gian và xây dựng kế hoạch rollover/ILM phù hợp retention.

Người học hoàn thành khi giải thích được vai trò của storage extension, phân biệt Elasticsearch với OpenSearch, đọc được ma trận phiên bản, cấu hình được kết nối có TLS/auth, và xác minh được toàn bộ đường đi từ OTLP ingest tới truy vấn trace trong Jaeger.

## 14. Tài liệu tham khảo

- [Jaeger v2.23 – Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/): các backend lưu trữ và lựa chọn storage.
- [Jaeger v2.23 – Elasticsearch](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/): phiên bản hỗ trợ, tự phát hiện phiên bản, cấu hình, write modes, mapping, rollover và ILM.
- [Jaeger v2.23 – OpenSearch](https://www.jaegertracing.io/docs/2.23/storage/opensearch/): phiên bản hỗ trợ và tương thích API.
- [Jaeger v2.23 – Securing Jaeger](https://www.jaegertracing.io/docs/2.23/deployment/security/): TLS, mTLS và các phương thức xác thực backend.
- [Jaeger v2.23 – config-elasticsearch.yaml](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-elasticsearch.yaml): cấu hình mẫu theo release.
- [Jaeger v2.23 – config-opensearch.yaml](https://github.com/jaegertracing/jaeger/blob/v2.23.0/cmd/jaeger/config-opensearch.yaml): cấu hình mẫu OpenSearch theo release.
