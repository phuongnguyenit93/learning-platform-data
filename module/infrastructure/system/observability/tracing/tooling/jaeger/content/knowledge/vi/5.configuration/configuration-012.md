# Xác minh cấu hình với đúng phiên bản Jaeger trước khi triển khai

Một file YAML hợp lệ về cú pháp chưa chắc chạy được với Jaeger đang triển khai. Mỗi bản Jaeger v2 được đóng gói với một tập receiver, processor, exporter, connector và extension cụ thể; mỗi component có schema và phiên bản phụ thuộc riêng. Cấu hình lấy từ tài liệu của một release khác, từ bản OpenTelemetry Collector đầy đủ hoặc từ Jaeger v1 có thể chứa component ID, trường cấu hình hay cờ dòng lệnh không tồn tại trong binary đích.

Quy trình an toàn là xác định chính xác binary hoặc container image đang chạy, tra component có trong đúng bản dựng, dùng tài liệu và ví dụ cùng release, kiểm tra schema bằng công cụ mà release hỗ trợ, rồi khởi động thử với storage tương thích trước khi rollout. Bài viết này áp dụng cho Jaeger v2, backend truy vết dựa trên OpenTelemetry Collector, tiếp nhận trace qua OTLP và cung cấp pipeline xử lý, lưu trữ, truy vấn.

## 1. Vì sao phải xác minh theo đúng release?

Jaeger v2 dùng định dạng cấu hình kiểu OpenTelemetry Collector. Cấu hình thường khai báo receiver, processor, exporter, connector và extension trong YAML; khối <code>service</code> nối các component thành pipeline và bật extension. Tuy nhiên, Jaeger không phải một bản Collector-contrib đầy đủ được đổi tên. Binary Jaeger chỉ chứa những component được đưa vào distribution đó, gồm component upstream và component riêng của Jaeger.

Một cấu hình có thể thất bại theo nhiều cách:

- Component ID không có trong binary, ví dụ lấy một receiver từ <code>otelcol-contrib</code> mới hơn nhưng Jaeger image không đóng gói nó.
- Component tồn tại nhưng schema khác giữa các phiên bản; một trường mới hoặc đã bị đổi tên khiến cấu hình không được chấp nhận.
- Receiver được khai báo nhưng không được nối vào traces pipeline.
- Storage exporter và query extension tham chiếu hai backend logic khác nhau.
- Storage backend có phiên bản hoặc schema index không tương thích với Jaeger release.
- Tài liệu dùng cú pháp Jaeger v1 như các cờ <code>--collector.*</code>, <code>--query.*</code> hoặc biến môi trường cấu hình v1.
- Một bản dựng tùy chỉnh đã thêm hoặc loại component so với image Jaeger chính thức cùng số phiên bản.

Do đó, số phiên bản ghi trong tài liệu dự án, tag image trong manifest và image digest thực sự chạy trong cluster phải được đối chiếu trước khi sửa cấu hình.

## 2. Xác định chính xác binary, image và phiên bản đang chạy

### 2.1. Bắt đầu từ tiến trình thực tế

Nếu chạy Jaeger trực tiếp trên máy, xác định file thực thi đang được gọi và lấy thông tin phiên bản nếu binary hỗ trợ:

~~~bash
which jaeger
jaeger --help
jaeger --version
~~~

Trên Windows PowerShell:

~~~powershell
Get-Command jaeger | Format-List Source
jaeger.exe --help
jaeger.exe --version
~~~

Không phải mọi bản dựng đều hỗ trợ cùng một cờ version. Nếu <code>--version</code> không được nhận diện, xem trợ giúp của binary, metadata của gói phát hành và checksum của file đã tải. Với binary tự biên dịch, lưu lại commit nguồn, phiên bản Go, <code>go.mod</code>, builder manifest và SHA-256 của artifact. Không suy ra release chỉ từ tên file.

### 2.2. Kiểm tra container image

Jaeger v2 được phát hành dưới dạng một binary/image chính, có thể chạy ở các vai trò như all-in-one, collector, query hoặc ingester thông qua cấu hình. Tài liệu Jaeger 2.23, ví dụ, công bố image <code>cr.jaegertracing.io/jaegertracing/jaeger:2.23.0</code>. Đây là ví dụ release để minh họa cách xác minh; hãy chọn tag phù hợp với môi trường và chính sách phát hành của tổ chức.

~~~bash
# Xem tag và manifest digest được registry công bố
docker buildx imagetools inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0

# Tải đúng tag về máy
docker pull cr.jaegertracing.io/jaegertracing/jaeger:2.23.0

# Xem image ID, RepoDigests và metadata image cục bộ
docker image inspect \
  --format '{{.Id}} {{json .RepoDigests}} {{json .Config.Labels}}' \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Tag như <code>2.23.0</code> giúp con người nhận biết release, còn digest xác định nội dung image bất biến. Một tag có thể được registry cập nhật hoặc trỏ tới manifest đa kiến trúc; vì vậy cần lưu digest đã dùng cho nền tảng triển khai. Không dùng <code>:latest</code> làm căn cứ tái lập môi trường production.

### 2.3. Kiểm tra image Kubernetes thực sự đã khởi chạy

Manifest Deployment thể hiện image mong muốn, nhưng Pod đang chạy có thể vẫn dùng image cũ trong lúc rollout hoặc do cache/pull policy. Hãy kiểm tra cả spec và trạng thái runtime:

~~~bash
# Image được khai báo trong Pod template của Deployment
kubectl get deployment jaeger -n observability \
  -o jsonpath='{.spec.template.spec.containers[*].image}'

# Image và imageID thực tế của các container trong Pod
kubectl get pods -n observability \
  -o jsonpath='{range .items[*]}{.metadata.name}{"\t"}{range .status.containerStatuses[*]}{.name}{"="}{.image}{" imageID="}{.imageID}{"\n"}{end}{end}'
~~~

Trường <code>imageID</code> thường cho biết digest mà runtime đã kéo. So sánh nó với digest dự kiến trong release record. Nếu cluster dùng nhiều replica, kiểm tra mọi Pod; trong một rollout dở dang, các replica có thể đang chạy hai digest khác nhau.

Với Helm, ghi lại riêng phiên bản chart và image Jaeger. Chart version và application image version là hai thông tin độc lập; nâng chart không tự chứng minh rằng image đã đổi đúng release.

## 3. Kiểm kê component có trong đúng binary

### 3.1. Dùng lệnh của chính Jaeger binary khi có

Bắt đầu bằng trợ giúp của đúng artifact:

~~~bash
jaeger --help
~~~

Nếu output của release có liệt kê lệnh <code>components</code>, chạy:

~~~bash
jaeger components
jaeger components --help
~~~

Lệnh này chỉ có thể được dùng khi binary thực sự công bố nó trong trợ giúp. Một số release hoặc bản dựng có thể không cung cấp subcommand đó; không suy đoán cú pháp từ một bản khác. Tương tự, chỉ dùng tùy chọn được <code>--help</code> của binary đích xác nhận.

Nếu không có <code>components</code>, đối chiếu danh sách component từ tài liệu Architecture của đúng release và builder manifest đi kèm source tag. Với bản dựng tùy chỉnh, manifest OCB là nguồn trực tiếp cho biết receiver, processor, exporter, connector và extension nào đã được đưa vào binary. Kiểm tra cả component ID lẫn loại signal mà component hỗ trợ.

### 3.2. Phân biệt component upstream với component của Jaeger

Jaeger v2 thường bao gồm ba nhóm:

| Nhóm | Ví dụ | Cách xác minh |
| --- | --- | --- |
| OpenTelemetry Collector core | OTLP receiver, batch processor, attribute processor | Danh sách component của Jaeger release và dependency Collector tương ứng |
| OpenTelemetry Collector contrib | Kafka receiver/exporter, tail sampling processor hoặc component mở rộng khác | Builder manifest và phiên bản module đã được Jaeger release pin |
| Component riêng của Jaeger | Storage extension, storage exporter, query extension, adaptive sampling | Tài liệu Jaeger v2 và source/builder manifest cùng release |

Một component có mặt trong Collector-contrib không đồng nghĩa nó có mặt trong Jaeger image. Nếu cần component ngoài distribution mặc định, phải xây dựng custom distribution theo hướng dẫn OCB và pin phiên bản module; không thể chỉ thêm tên component vào YAML để tự động có implementation.

### 3.3. Kiểm tra component ID và signal

Ghi lại chính xác ID của component trong cấu hình và nơi nó được tham chiếu. Ví dụ, receiver OTLP phải được khai báo và được đưa vào traces pipeline; storage exporter phải là exporter có trong binary; extension storage và query phải được bật theo cấu hình release.

Đừng thay thế ID theo trí nhớ hoặc theo ví dụ từ một blog cũ. Component ID có thể khác tên package Go, tên hiển thị trong tài liệu hoặc tên của một bản Collector khác.

## 4. Dùng tài liệu và schema cùng phiên bản

### 4.1. Mở đúng bộ tài liệu release

Nếu binary là Jaeger 2.23.0, dùng bộ tài liệu Jaeger 2.23, ví dụ:

- Deployment: <code>https://www.jaegertracing.io/docs/2.23/deployment/</code>
- Configuration: <code>https://www.jaegertracing.io/docs/2.23/deployment/configuration/</code>
- Architecture và danh sách component: <code>https://www.jaegertracing.io/docs/2.23/architecture/</code>
- Storage backends: <code>https://www.jaegertracing.io/docs/2.23/storage/</code>
- Elasticsearch: <code>https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/</code>
- OpenSearch: <code>https://www.jaegertracing.io/docs/2.23/storage/opensearch/</code>
- Cassandra: <code>https://www.jaegertracing.io/docs/2.23/storage/cassandra/</code>

Thay <code>2.23</code> bằng minor release đang chạy. Trang <code>latest</code> hoặc <code>2.dev</code> hữu ích để xem tính năng mới, nhưng không phải bằng chứng rằng component hoặc trường mới đã có trong image cũ.

### 4.2. Ưu tiên ví dụ cấu hình từ cùng release

Trang Configuration của Jaeger liên kết tới các ví dụ hoạt động trong repository. Với một release cụ thể, lấy ví dụ từ tag source tương ứng, chẳng hạn:

- <code>config-{storage}.yaml</code>: vai trò collector với backend lưu trữ cụ thể.
- <code>config-query.yaml</code>: vai trò query độc lập.
- Cấu hình all-in-one được đóng gói trong binary.
- Các ví dụ sampling, SPM hoặc tính năng bổ sung.

Đường dẫn source nên dùng tag phát hành, ví dụ <code>https://github.com/jaegertracing/jaeger/tree/v2.23.0</code>, thay vì <code>main</code> nếu mục tiêu là tái lập một bản phát hành cũ. Nếu tài liệu release nói rằng một trường chưa được mô tả đầy đủ, kiểm tra schema/config source được tài liệu đó chỉ ra; không lấy schema từ nhánh main rồi áp vào image cũ.

### 4.3. Kiểm tra cấu hình môi trường

Jaeger v2 chủ yếu được cấu hình bằng YAML theo định dạng Collector. Nó không diễn giải các biến môi trường cấu hình theo cùng cách Jaeger v1 đã làm. YAML v2 có thể tham chiếu biến môi trường, ví dụ:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4317"
      http:
        endpoint: "${env:JAEGER_LISTEN_HOST:-localhost}:4318"
~~~

Ngoài ra, một số giá trị có thể được override bằng <code>--set</code> nếu binary hỗ trợ, ví dụ:

~~~bash
jaeger --set=receivers.otlp.protocols.grpc.endpoint=0.0.0.0:4317
~~~

Phải kiểm tra cách dùng <code>--set</code> trong <code>jaeger --help</code> của release đích. Không nhầm biến môi trường của OpenTelemetry SDK, như <code>OTEL_EXPORTER_OTLP_ENDPOINT</code> trong ứng dụng, với cơ chế cấu hình Jaeger server.

## 5. Xác thực cấu hình bằng đúng binary

### 5.1. Kiểm tra lệnh validate có được hỗ trợ

Một số bản Jaeger v2 có subcommand <code>validate</code>. Trước tiên, kiểm tra trợ giúp:

~~~bash
jaeger --help
jaeger validate --help
~~~

Nếu release có lệnh này, chạy trên file cấu hình sẽ triển khai:

~~~bash
jaeger validate --config ./config.yaml
~~~

Có thể dùng chính container image để tránh xác thực bằng binary khác phiên bản:

~~~bash
docker run --rm \
  -v "$PWD/config.yaml:/etc/jaeger/config.yaml:ro" \
  cr.jaegertracing.io/jaegertracing/jaeger:2.23.0 \
  validate --config /etc/jaeger/config.yaml
~~~

Lệnh trên minh họa cho image 2.23.0 có subcommand validate. Nếu <code>--help</code> của release đang dùng không liệt kê <code>validate</code>, không ép dùng cú pháp này; chuyển sang kiểm tra cấu hình bằng quy trình khởi động thử ở môi trường cô lập.

### 5.2. Dùng jaeger components nếu release cung cấp

Nếu <code>jaeger --help</code> liệt kê <code>components</code>, chạy <code>jaeger components</code> để kiểm tra component được binary công bố. Đối chiếu kết quả với các ID trong YAML. Nếu không có lệnh đó, dùng Architecture docs, builder manifest và source tag tương ứng làm inventory. Không dùng danh sách component của một binary <code>otelcol-contrib</code> khác làm thay thế.

### 5.3. Validate không thay thế khởi động thử

Lệnh validate giúp phát hiện một số lỗi cấu trúc, tham chiếu hoặc giá trị cấu hình, nhưng không chứng minh mọi dependency có thể hoạt động. Một cấu hình có thể vượt qua validate nhưng thất bại khi component khởi tạo, khi mở listener, khi kết nối storage hoặc khi xử lý telemetry thực tế. Các kiểm tra của một số trường cũng có thể chưa bao phủ mọi điều kiện runtime.

Vì vậy, quy trình cần có cả ba lớp:

1. **Kiểm tra tĩnh**: YAML parse được, component ID tồn tại, trường cấu hình đúng schema.
2. **Khởi động bằng đúng image/binary**: Jaeger nạp cấu hình, khởi tạo extension, receiver và storage thành công.
3. **Smoke test end-to-end**: gửi trace OTLP, xác nhận exporter ghi vào storage và query trả lại trace.

Nếu không có lệnh validate, chạy đúng binary với <code>--config</code> trong namespace thử nghiệm, dùng storage thử nghiệm và endpoint riêng. Quan sát log startup và health endpoint. Không chạy một file cấu hình chưa kiểm chứng trực tiếp trên deployment production chỉ để xem nó có khởi động hay không.

## 6. Phân biệt Jaeger v2 với tài liệu Jaeger v1 và Collector-contrib

Jaeger v1 và v2 có kiến trúc, cách đóng gói và cấu hình khác nhau. Tài liệu v1 hiện được lưu trong archive; Jaeger v1 đã hết vòng đời hỗ trợ ngày 31-12-2025. Khi gặp một bài viết cũ, xác định rõ nó mô tả phiên bản nào trước khi sao chép lệnh hoặc YAML.

| Nội dung | Jaeger v1 | Jaeger v2 |
| --- | --- | --- |
| Cách đóng gói backend | Nhiều binary/image như all-in-one, collector, query, ingester, agent | Một binary/image Jaeger chính, cấu hình để chạy các vai trò khác nhau |
| Cấu hình server | Nhiều command-line flags và biến môi trường kiểu v1 | YAML theo mô hình OpenTelemetry Collector; một số giá trị có thể dùng env interpolation hoặc <code>--set</code> |
| Pipeline | Cấu hình và cờ riêng của các tiến trình v1 | <code>receivers</code>, <code>processors</code>, <code>exporters</code>, <code>connectors</code> trong <code>service.pipelines</code> |
| Query và storage | Các tiến trình v1 riêng | Query và storage được cung cấp qua extension/component của Jaeger v2 |
| Danh sách component | Gắn với từng binary v1 | Phụ thuộc component được đóng gói trong Jaeger v2 distribution hoặc custom build |

Một số tên dễ gây nhầm:

- <code>jaeger-collector</code>, <code>jaeger-query</code>, <code>jaeger-agent</code>, <code>jaeger-ingester</code> là tên image/binary của kiến trúc v1. Không lấy chúng làm tên image Jaeger v2.
- <code>jaeger_storage</code> là extension cấu hình backend dùng chung trong Jaeger v2.
- <code>jaeger_storage_exporter</code> là exporter ghi span vào backend đã đăng ký trong storage extension.
- <code>jaeger_query</code> là extension cung cấp API truy vấn và giao diện Jaeger.
- <code>jaegertracing/jaeger:2.x.y</code> là dạng image Jaeger v2; tag cần được thay bằng release đã chọn và digest đã xác minh.

Tương tự, không sao chép cấu hình Collector-contrib mới nhất vào Jaeger. Dù Jaeger v2 dựa trên framework Collector, phiên bản dependency và tập component được build vào binary do Jaeger release quyết định.

## 7. Xác minh storage exporter và query dùng backend tương thích

### 7.1. Kiểm tra ba thành phần Jaeger v2

Trong cấu hình v2, cần kiểm tra mối liên hệ giữa:

- <code>extensions.jaeger_storage</code>: khai báo backend lưu trace.
- <code>exporters.jaeger_storage_exporter</code>: ghi span vào backend được khai báo trong storage extension.
- <code>extensions.jaeger_query</code>: đọc trace từ backend có tên được chỉ định trong <code>storage.traces</code>.

Ví dụ rút gọn dùng memory storage chỉ dành cho smoke test:

~~~yaml
extensions:
  jaeger_storage:
    backends:
      primary:
        memory:
          max_traces: 10000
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

service:
  extensions: [jaeger_storage, jaeger_query]
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [jaeger_storage_exporter]
~~~

Tên backend logic <code>primary</code> phải nhất quán giữa storage extension, exporter và query extension. Nếu exporter ghi vào <code>primary</code> nhưng query đọc <code>archive</code> hoặc một tên backend khác, trace có thể được tiếp nhận mà không xuất hiện trong kết quả tìm kiếm. Memory storage sẽ mất dữ liệu khi tiến trình dừng và không phù hợp làm storage production.

### 7.2. Đối chiếu phiên bản storage theo Jaeger release

Không có một ma trận backend duy nhất đúng cho mọi release. Dùng trang storage của đúng minor release. Ví dụ tài liệu Jaeger 2.23 công bố:

| Backend | Phiên bản được tài liệu Jaeger 2.23 nêu | Lưu ý |
| --- | --- | --- |
| Elasticsearch | 7.x, 8.x | Kiểm tra mapping/index và write mode theo cấu hình |
| OpenSearch | 1.x, 2.x, 3.x | Kiểm tra API compatibility và cấu hình kết nối |
| Cassandra | 4.x, 5.x | Kiểm tra keyspace, schema, TTL và replication |
| ClickHouse | Experimental | Không coi trạng thái thử nghiệm là tương đương backend production được hỗ trợ đầy đủ |
| Memory | Phục vụ kiểm thử | Dữ liệu tạm thời, không bền vững qua restart |

Đây là ví dụ của release 2.23, không phải cam kết cho release cũ hoặc mới hơn. Trước khi nâng Jaeger, kiểm tra cả hỗ trợ backend lẫn hướng dẫn thay đổi schema/index. Nếu backend cần migration, thực hiện theo release notes và quy trình backup/restore trước khi rollout.

### 7.3. Kiểm tra khả năng đọc sau khi ghi

Smoke test cần chứng minh:

1. Receiver nhận span.
2. Pipeline chuyển span tới đúng storage exporter.
3. Exporter ghi vào backend đã đăng ký.
4. Query extension đọc đúng backend logic đó.
5. Jaeger UI hoặc API tìm thấy trace theo Trace ID và khoảng thời gian.

Chỉ thấy log “receiver started” hoặc request OTLP trả thành công chưa chứng minh storage và query tương thích.

## 8. Pin image digest để tái lập deployment

Dùng tag phiên bản rõ ràng trong quá trình chọn release, sau đó lấy digest của manifest đúng kiến trúc và pin digest trong deployment. Không tự điền digest từ ví dụ trên mạng; digest phải được lấy từ registry của image mà tổ chức sẽ dùng.

Ví dụ kiểm tra digest:

~~~bash
docker buildx imagetools inspect cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
docker pull cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
docker image inspect --format '{{json .RepoDigests}}' cr.jaegertracing.io/jaegertracing/jaeger:2.23.0
~~~

Trong Kubernetes, cấu hình image theo digest:

~~~yaml
containers:
  - name: jaeger
    image: cr.jaegertracing.io/jaegertracing/jaeger@sha256:<manifest-digest>
    imagePullPolicy: IfNotPresent
~~~

Lưu tag phát hành, digest, kiến trúc CPU và thời điểm lấy digest trong version matrix hoặc release record. Nếu dùng custom image, lưu thêm commit source và builder manifest. Với multi-architecture image, xác nhận digest đang pin là manifest index hay manifest theo platform và ghi rõ platform mà node chạy.

Pin digest không thay thế kiểm tra bảo mật hoặc cập nhật bản vá. Khi nâng version, tạo một thay đổi có chủ đích: chọn tag mới, xác minh digest mới, đọc release notes, chạy test và cập nhật matrix.

## 9. Ma trận phiên bản trước khi triển khai

Dùng một bảng duy nhất để ghi nhận những thành phần phải tương thích. Không để các giá trị “latest”, “stable” hoặc “same as production” thay cho số phiên bản cụ thể.

| Hạng mục | Giá trị cần ghi | Cách xác minh |
| --- | --- | --- |
| Jaeger release | Ví dụ <code>2.23.0</code> | Release page và version của binary |
| Image reference | Registry, tag và digest | Registry manifest, <code>RepoDigests</code>, Kubernetes <code>imageID</code> |
| Platform | Ví dụ <code>linux/amd64</code> hoặc <code>linux/arm64</code> | Manifest image và node architecture |
| Binary provenance | Official hay custom; commit và builder manifest | Release artifact hoặc metadata build |
| Component inventory | Receiver, processor, exporter, connector, extension cần dùng | <code>jaeger components</code> nếu có; nếu không, docs/source tag và builder manifest |
| Config schema | Release docs và sample cùng tag | Trang Configuration và source tag |
| CLI validation | Có/không có <code>validate</code>; có/không có <code>components</code> | <code>jaeger --help</code> của đúng binary |
| Storage backend | Loại backend và phiên bản cụ thể | Trang storage của Jaeger release |
| Storage schema/index | Phiên bản schema, index template, TTL, migration | Tài liệu backend và release notes |
| Query compatibility | Backend alias query đọc | <code>extensions.jaeger_query.storage.traces</code> so với exporter |
| Deployment package | Helm chart version hoặc manifest revision | Chart metadata/release notes |
| Kubernetes | Phiên bản cluster và API được dùng | Cluster version và manifest validation |
| Smoke test | Startup, ingest, write, query, restart | Log, health, trace ID và kết quả truy vấn |

Ví dụ một hàng release record:

| Trường | Giá trị minh họa |
| --- | --- |
| Jaeger | <code>2.23.0</code> |
| Image | <code>cr.jaegertracing.io/jaegertracing/jaeger:2.23.0</code> |
| Digest | Điền digest thực tế đã lấy từ registry |
| Storage | OpenSearch, phiên bản được release Jaeger đang dùng hỗ trợ |
| Config source | Ví dụ <code>config-opensearch.yaml</code> trong source tag <code>v2.23.0</code> |
| Validation | Kết quả <code>jaeger validate --config ...</code> nếu binary hỗ trợ |
| Runtime test | Startup + gửi OTLP + tìm thấy trace trong Query |
| Rollout | Canary/staging đã đạt, có kế hoạch rollback |

Ma trận phải được cập nhật cùng mỗi lần thay Jaeger image, storage backend, chart hoặc component tùy chỉnh. Nếu một ô chưa xác minh, đánh dấu chưa xác minh; không suy ra tính tương thích từ việc hai phiên bản đều mới.

## 10. Thử nghiệm trước khi rollout

### 10.1. Kiểm tra ở môi trường cô lập

Dùng cùng image digest và file cấu hình dự kiến cho staging. Cấp endpoint OTLP, Query và storage riêng hoặc namespace thử nghiệm. Đừng kết nối một bản Jaeger thử nghiệm vào storage production nếu chưa đánh giá tác động schema, index và dữ liệu.

Thực hiện theo thứ tự:

1. Xác nhận image digest, platform và component inventory.
2. Chạy validate nếu binary hỗ trợ.
3. Khởi động Jaeger bằng đúng file YAML và image digest.
4. Xác nhận receiver OTLP, storage extension và query extension đã khởi tạo.
5. Gửi một trace mẫu có nhiều span qua OTLP/gRPC hoặc OTLP/HTTP.
6. Tìm trace bằng Trace ID trong Jaeger Query/UI.
7. Kiểm tra service name, span count, parent-child relationship, attributes và timestamp.
8. Khởi động lại tiến trình và xác nhận hành vi lưu trữ đúng với loại backend đã chọn.
9. Thử lỗi kết nối storage trong lab để quan sát retry, queue, backpressure và log.
10. Ghi lại kết quả và các sai khác so với release đang chạy.

### 10.2. Kiểm tra nâng cấp storage

Trước khi nâng Jaeger, đọc release notes về thay đổi schema và index. Một số release yêu cầu thao tác chủ động trước khi các component mới có thể dùng storage. Backup phải được xác minh bằng thử restore; chỉ có snapshot chưa chứng minh khả năng phục hồi.

Nếu release có thay đổi giao thức giữa các vai trò Jaeger, tài liệu Deployment nêu thứ tự an toàn cho các thành phần tách rời là nâng Query trước, sau đó Ingester nếu dùng Kafka, rồi Collector. Luôn ưu tiên hướng dẫn upgrade cụ thể của release đang nâng và không tự áp dụng thứ tự này nếu release notes yêu cầu khác.

### 10.3. Canary và rollback

Khi smoke test đạt, triển khai một replica hoặc một nhóm nhỏ bằng digest mới. Theo dõi:

- Log startup và lỗi component/config.
- OTLP receiver request, rejected spans và exporter failures.
- Storage write latency, lỗi, queue/backpressure và dung lượng.
- Query latency, lỗi tìm trace và index visibility.
- Memory, CPU, restart count và health/readiness.

Chỉ mở rộng rollout khi canary ổn định và truy vấn trace thành công. Giữ lại image digest cũ, cấu hình cũ, release record và kế hoạch rollback. Nếu có thay đổi schema không tương thích ngược, rollback binary có thể không đủ; cần phương án phục hồi storage đã được thử nghiệm.

## 11. Checklist xác minh trước triển khai

Dùng checklist sau trong pull request hoặc release review:

- [ ] Đã xác định binary/image thực sự đang chạy, không chỉ đọc tag trong manifest.
- [ ] Đã ghi Jaeger version, registry, digest, platform và provenance.
- [ ] Đã xác nhận Jaeger v2 hay Jaeger v1; không trộn tài liệu hoặc lệnh giữa hai major version.
- [ ] Đã dùng tài liệu, config example và source tag đúng với Jaeger release.
- [ ] Đã kiểm tra component inventory của đúng binary/custom distribution.
- [ ] Mọi receiver, processor, exporter, connector và extension trong YAML đều tồn tại và hỗ trợ signal cần dùng.
- [ ] Component ID trong pipeline khớp với ID khai báo.
- [ ] CLI <code>validate</code> và <code>components</code> chỉ được dùng khi <code>jaeger --help</code> của release xác nhận có lệnh.
- [ ] Đã xác thực cấu hình và khởi động thử bằng đúng image digest.
- [ ] Storage backend và phiên bản của nó nằm trong phạm vi hỗ trợ của Jaeger release.
- [ ] Storage exporter và Query extension cùng tham chiếu đúng backend logic.
- [ ] Schema/index, TTL, replication và migration đã được kiểm tra.
- [ ] Đã gửi trace OTLP và tìm thấy trace trong Query/UI.
- [ ] Đã kiểm tra log, metric, restart và hành vi khi storage tạm thời lỗi.
- [ ] Helm chart/Kubernetes manifest cũng được pin và kiểm thử theo phiên bản riêng.
- [ ] Đã có canary, tiêu chí dừng rollout, backup và kế hoạch rollback.

## 12. Nguồn tham khảo theo release

Ưu tiên các trang chính thức sau và chọn đúng phiên bản Jaeger đang triển khai:

- [Jaeger Download](https://www.jaegertracing.io/download/) — binary, container image, release tag và trạng thái vòng đời v1/v2.
- [Jaeger 2.23 Deployment](https://www.jaegertracing.io/docs/2.23/deployment/) — cách chạy các vai trò và hướng dẫn nâng cấp.
- [Jaeger 2.23 Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — YAML Collector, extension, storage exporter và config override.
- [Jaeger 2.23 Architecture](https://www.jaegertracing.io/docs/2.23/architecture/) — vai trò, component và thành phần được đóng gói.
- [Jaeger 2.23 Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/) — backend được hỗ trợ và lưu trữ archive.
- [Jaeger 2.23 Elasticsearch](https://www.jaegertracing.io/docs/2.23/storage/elasticsearch/), [OpenSearch](https://www.jaegertracing.io/docs/2.23/storage/opensearch/) và [Cassandra](https://www.jaegertracing.io/docs/2.23/storage/cassandra/) — phiên bản backend, schema và cấu hình cụ thể.
- [Jaeger source release v2.23.0](https://github.com/jaegertracing/jaeger/tree/v2.23.0) — ví dụ cấu hình, source schema và builder manifest của release.

Xác minh theo đúng release giúp bảo đảm cấu hình phản ánh những gì binary thực sự có thể chạy. Khi biết image digest, component inventory, schema, backend và kết quả smoke test, đội vận hành có thể triển khai Jaeger v2 với khả năng tái lập, truy vết được nguyên nhân lỗi và có kế hoạch rollback rõ ràng.
