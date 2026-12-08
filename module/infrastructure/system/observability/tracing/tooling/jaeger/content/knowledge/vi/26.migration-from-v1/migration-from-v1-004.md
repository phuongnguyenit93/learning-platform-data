# Đối chiếu chương trình đa vai trò v2 với các binary, image v1

Jaeger v1 và Jaeger v2 có cách đóng gói và tổ chức tiến trình khác nhau. Ở v1, triển khai production thường ghép nhiều binary hoặc container theo vai trò như agent, collector, query và ingester; cũng có image all-in-one cho môi trường nhỏ hoặc thử nghiệm. Jaeger v2 chuyển sang một chương trình Jaeger dựa trên OpenTelemetry Collector, trong đó các chức năng được bật và nối với nhau bằng cấu hình component và pipeline. Vì vậy, việc chuyển từ v1 sang v2 cần đối chiếu cả vai trò, cấu hình, image, storage và cách triển khai.

Điểm quan trọng là một image v2 không phải image v1 được đổi tag. Binary, entrypoint, cấu trúc cấu hình, thành phần được đóng gói, telemetry pipeline và cách khởi tạo query/storage có thể khác nhau. Tương tự, một binary v2 duy nhất không có nghĩa mọi vai trò phải chạy chung một pod. Có thể triển khai nhiều instance của cùng image v2 với các file cấu hình khác nhau để tách ingest, query hoặc các pipeline theo nhu cầu.

Bài học thuộc module **OBSERVABILITY_TRACING_TOOLING_JAEGER**. Nội dung giúp nhận diện các role và image v1, hiểu mô hình một binary đa component của v2, ánh xạ trách nhiệm giữa hai thế hệ, kiểm tra tính tương thích của image/configuration, thiết kế topology Kubernetes, rồi triển khai canary và rollback an toàn.

## 1. Mô hình tiến trình của Jaeger v1

Jaeger v1 cung cấp nhiều binary có vai trò rõ ràng. Một deployment có thể chạy các vai trò này trong container riêng hoặc kết hợp một số chức năng trong image all-in-one.

| Binary/role v1 | Trách nhiệm chính | Vị trí thường gặp trong topology |
|---|---|---|
| jaeger-agent | Nhận span từ ứng dụng qua các giao thức Jaeger được hỗ trợ rồi chuyển tiếp tới collector | Sidecar hoặc DaemonSet trên node |
| jaeger-collector | Nhận span, xử lý và ghi vào storage hoặc Kafka theo cấu hình | Deployment nhận ingest |
| jaeger-query | Truy vấn trace/metadata từ storage và phục vụ Query API/UI | Deployment query |
| jaeger-ingester | Đọc dữ liệu từ Kafka và ghi vào storage | Consumer deployment |
| all-in-one | Gộp nhiều chức năng Jaeger trong một process/image cho môi trường đơn giản | Local development, demo, test nhỏ |

Tên binary là cách đóng gói theo vai trò của v1. Khi triển khai phân tán, mỗi vai trò có thể scale và nâng cấp riêng. Agent có thể đặt gần ứng dụng để giảm khoảng cách gửi telemetry; collector scale theo ingest; query scale theo lượng người dùng và truy vấn; ingester scale theo luồng Kafka và tốc độ ghi storage.

### 1.1. Agent

Jaeger Agent v1 thường nhận dữ liệu theo các giao thức Jaeger legacy, phổ biến là Thrift qua UDP và một số giao thức/transport khác tùy release. Agent chuyển tiếp span tới collector. Nó không phải nơi lưu trữ trace lâu dài và không đảm nhiệm Query UI.

Trong các hệ thống mới dùng OpenTelemetry, ứng dụng thường gửi OTLP trực tiếp tới Collector hoặc gateway. Khi chuyển sang v2, không nên chỉ đổi tên agent thành một Jaeger v2 pod. Cần quyết định giữ giao thức legacy qua receiver tương thích, hay chuyển instrumentation và transport sang OTLP.

### 1.2. Collector

Jaeger Collector v1 nhận spans, thực hiện xử lý cần thiết và ghi dữ liệu vào storage backend. Trong kiến trúc Kafka, collector có thể publish spans vào Kafka thay vì ghi trực tiếp; ingester sau đó đọc Kafka và ghi vào storage.

Collector là role ingest, không phải query server. Tách collector khỏi query giúp scale theo throughput ingest mà không phải scale UI/API cùng tỷ lệ.

### 1.3. Query

Jaeger Query v1 đọc trace từ storage và phục vụ giao diện người dùng cùng Query API. Query không phải thành phần nhận OTLP để ghi span. Trong production, query thường được đặt sau Service/Ingress có kiểm soát truy cập.

### 1.4. Ingester và Kafka

Trong topology có Kafka, collector đưa spans vào topic, còn ingester tiêu thụ topic và ghi vào storage. Kafka tạo buffer giữa ingest và storage, hỗ trợ hấp thụ burst và tách tải. Nhưng Kafka không tự thay thế storage truy vấn; Query vẫn cần backend mà Jaeger hỗ trợ.

Nếu dùng ingester, phải theo dõi consumer lag, partition, retention của Kafka, lỗi deserialize và storage write. Khi migration, cần quyết định có tiếp tục dùng Kafka hay chuyển sang pipeline khác; không suy ra rằng v2 tự động đọc được topic hoặc message format của mọi deployment v1.

### 1.5. All-in-one

All-in-one v1 gộp nhiều chức năng để giảm số tiến trình và đơn giản hóa cài đặt. Nó tiện cho demo hoặc local development, nhưng không mặc nhiên có độ sẵn sàng, capacity hoặc storage durability phù hợp production.

Một image all-in-one v1 không tương đương cấu hình all-in-one v2. V2 dùng component configuration và pipeline; cần xác định receiver, processor, exporter, query/storage extension và backend được bật trong cấu hình thực tế.

## 2. Mô hình một binary đa component của Jaeger v2

Jaeger v2 được xây dựng trên nền OpenTelemetry Collector. Thay vì phát hành một binary Jaeger riêng cho từng role như agent, collector, query và ingester, v2 cung cấp một chương trình Jaeger có thể khởi tạo các component đã được đóng gói trong distribution.

Các component thường được nối bằng cấu hình:

- Receiver nhận telemetry, ví dụ OTLP.
- Processor batch, filter, transform hoặc các xử lý khác được distribution hỗ trợ.
- Exporter gửi trace tới storage hoặc hệ thống kế tiếp.
- Extension cung cấp chức năng dùng chung như health, storage integration hoặc query theo component của Jaeger.
- Service pipeline khai báo receiver, processor và exporter nào cùng tham gia một luồng traces.

Tên component, khả năng hỗ trợ và schema cấu hình phụ thuộc Jaeger v2 release. Không phải mọi component trong OpenTelemetry Collector Contrib đều tự động có trong Jaeger distribution.

### 2.1. Một binary không có nghĩa một role duy nhất

Có thể dùng cùng một image Jaeger v2 cho nhiều deployment:

~~~text
jaeger-v2 image
  ├── instance ingest: receiver + processors + storage exporter
  ├── instance query: query components + storage access
  ├── instance gateway: receiver + processors + OTLP exporter
  └── instance all-in-one: ingest + query + storage components theo config
~~~

Đây là sơ đồ vai trò logic, không phải danh sách command hoặc cấu hình mặc định. Mỗi instance cần file cấu hình đúng với component có trong binary và mục tiêu triển khai. Một instance query-only không cần mở OTLP ingest nếu không sử dụng; một gateway ingest-only không cần expose Query UI nếu không phục vụ truy vấn.

### 2.2. Component và pipeline thay cho binary riêng

Trong v1, vai trò thường được chọn bằng binary hoặc image riêng. Trong v2, cấu hình xác định component nào được khởi tạo và pipeline nào hoạt động.

Ví dụ luồng ingest ở mức khái niệm:

~~~yaml
receivers:
  otlp:
    protocols:
      grpc:
      http:

processors:
  batch:

exporters:
  # Storage exporter phù hợp với Jaeger v2 release được chọn.

service:
  pipelines:
    traces:
      receivers: [otlp]
      processors: [batch]
      exporters: [<storage-exporter>]
~~~

Đây là sơ đồ cấu hình để giải thích cách nối component, không phải file hoàn chỉnh có thể triển khai nguyên trạng. Cần thay exporter placeholder bằng component có trong Jaeger v2 distribution, cấu hình storage tương ứng và khai báo extension/query components theo tài liệu của release.

### 2.3. Tách role bằng nhiều cấu hình

Nếu muốn tách ingest và query, có thể chạy nhiều Deployment từ cùng image nhưng mount các file cấu hình khác nhau. Ví dụ:

- Ingest Deployment chỉ bật receiver, processors và storage exporter.
- Query Deployment bật các component phục vụ Query API/UI và truy cập storage.
- Gateway Deployment nhận OTLP, xử lý hoặc định tuyến rồi export tới Jaeger ingest.
- All-in-one staging Deployment bật cả ingest và query để kiểm thử.

Cách tách cụ thể phải phù hợp component model của release. Không chỉ mount config khác nhau mà giữ nguyên toàn bộ ports/probes/Service từ chart cũ; mỗi role cần endpoint, health check và resource settings phù hợp.

## 3. So sánh v1 và v2 theo vai trò

| Khía cạnh | Jaeger v1 | Jaeger v2 |
|---|---|---|
| Đóng gói chính | Nhiều binary theo role và image all-in-one | Một chương trình Jaeger dựa trên Collector với component cấu hình được |
| Ingest | Agent/collector v1 và các receiver của release | Receiver trong Collector-based pipeline |
| Processing | Xử lý tích hợp trong collector và các extension tương ứng | Processor component trong pipeline |
| Storage write | Collector hoặc ingester ghi storage | Exporter/storage integration trong pipeline |
| Query | Binary jaeger-query | Query components/extension trong chương trình v2 |
| Kafka | Collector có thể publish, ingester consume | Chỉ dùng khi receiver/exporter cần thiết có trong distribution hoặc được triển khai riêng |
| Configuration | Flags, environment và cấu hình v1 theo role | Collector-style YAML với component IDs và service pipelines |
| Image | Image theo binary/role hoặc all-in-one | Image Jaeger v2 chứa chương trình đa component |
| Scale | Scale từng binary/role | Scale các deployment dùng cùng image với cấu hình theo role |
| Health/metrics | Endpoint và flags theo binary v1 | Internal telemetry và health components theo cấu hình v2 |
| Mở rộng | Tùy binary, plugin và release | Dựa trên component được đóng gói trong Jaeger/Collector distribution |

Điểm khác biệt quan trọng nhất nằm ở mô hình runtime và cấu hình. Không thể lấy một file config v1, đưa vào image v2 rồi kỳ vọng nó chạy như cũ. Cần chuyển đổi theo component và semantics của pipeline.

## 4. Ánh xạ role v1 sang kiến trúc v2

Không phải mọi role v1 có một binary v2 tương ứng. Migration cần ánh xạ trách nhiệm thay vì ánh xạ tên file.

| Vai trò v1 | Trách nhiệm cần giữ | Hướng chuyển đổi trong v2 |
|---|---|---|
| jaeger-agent | Nhận span gần ứng dụng và chuyển tiếp | Dùng OTLP SDK tới Collector/Jaeger receiver; hoặc dùng receiver tương thích nếu release hỗ trợ giao thức legacy |
| jaeger-collector | Nhận và xử lý span, ghi storage | Cấu hình receiver + processor + storage exporter |
| jaeger-query | Truy vấn trace và phục vụ UI/API | Bật query components/extension phù hợp và cấu hình storage access |
| jaeger-ingester | Đọc Kafka rồi ghi storage | Dùng Kafka receiver/export pipeline nếu distribution hỗ trợ; nếu không, giữ một bridge/consumer tương thích được quản lý riêng |
| all-in-one | Gộp ingest/query cho môi trường nhỏ | Bật các component cần thiết trong cùng chương trình v2, nếu release và storage cho phép |

### 4.1. Agent không phải lúc nào cũng cần được thay bằng một pod Jaeger

Nếu ứng dụng đã dùng OpenTelemetry SDK, có thể gửi OTLP trực tiếp tới Collector gateway hoặc Jaeger v2 receiver. Nếu cần local buffering, resource detection hoặc tail sampling, một OpenTelemetry Collector agent/gateway có thể là lớp phù hợp.

Nếu ứng dụng chỉ phát giao thức Jaeger v1, cần kiểm tra receiver tương thích trong Jaeger v2 release hoặc triển khai một bridge. Không giả định mọi protocol legacy, đặc biệt transport UDP/Thrift, được hỗ trợ giống hệt giữa các version.

### 4.2. Collector chuyển thành pipeline

Chuyển cấu hình ingest v1 thành receiver, processor và exporter trong v2. Xác định rõ:

- Protocol nhận dữ liệu.
- Authentication/TLS.
- Batching và memory limiter.
- Sampling/filtering.
- Resource/attribute processing.
- Storage exporter.
- Retry/queue behavior.
- Metrics và health extensions.

Không chỉ đổi endpoint. Cần kiểm tra semantics sampling, retry, queue và acknowledgement vì các khác biệt này có thể làm thay đổi số trace được lưu.

### 4.3. Query được cấu hình cùng chương trình nhưng có thể triển khai riêng

Query v2 dùng các query components phù hợp với Jaeger release và storage backend. Có thể đặt query trong deployment riêng để scale và bảo vệ UI/API. Kiểm tra storage access, query ports, authentication proxy, TLS và health endpoint.

Không expose query service của ingest deployment nếu không cần. Tách quyền ghi và quyền đọc giúp giảm blast radius.

### 4.4. Ingester và Kafka cần migration riêng

Nếu v1 dùng Kafka, kiểm kê topic, partitions, message encoding, consumer groups, offsets, retention, lag và storage writer. Xác minh v2 distribution có Kafka receiver/exporter cần thiết hay không. Nếu không có, giữ một consumer/bridge tương thích trong giai đoạn chuyển đổi hoặc thay thế bằng kiến trúc buffer được hỗ trợ.

Không đổi consumer group hoặc xóa topic trong lúc migration nếu chưa xác nhận offset và dữ liệu chưa tiêu thụ. Kafka retention hết hạn có thể làm mất dữ liệu đang chờ chuyển sang storage.

## 5. So sánh binary và container image

Binary là chương trình thực thi; container image chứa binary cùng thư viện, entrypoint, filesystem và metadata runtime. Thay image có thể thay nhiều thứ ngoài phiên bản ứng dụng.

### 5.1. Image v1 theo role

Một môi trường v1 có thể dùng image cho agent, collector, query, ingester hoặc all-in-one. Image tag và registry path phụ thuộc release, publisher và cách đóng gói. Một số deployment tự build image nội bộ hoặc thêm plugin.

Khi kiểm kê, ghi:

- Registry/repository.
- Image tag và digest.
- Binary/command được chạy.
- Args và environment.
- Mounted config.
- Exposed ports.
- Entrypoint và user.
- Plugin hoặc extension bổ sung.

Không suy ra role chỉ từ tên Kubernetes Deployment; xác minh command/args và image thực tế.

### 5.2. Image v2 đa component

Image Jaeger v2 chứa chương trình Jaeger dựa trên Collector. Cấu hình quyết định component nào được khởi tạo. Cùng image có thể được dùng cho nhiều deployment với config khác nhau.

Điều này giúp giảm số loại image phải quản lý, nhưng tăng tầm quan trọng của config review. Một image đúng version vẫn có thể khởi động sai role nếu mount nhầm file config, thiếu component hoặc khai báo pipeline không hợp lệ.

### 5.3. Không thay tag để biến image v1 thành v2

Không dùng các thao tác như:

- Retag image v1 thành tag v2.
- Thay image trong manifest nhưng giữ nguyên command/args cũ.
- Giữ ConfigMap v1 và đổi tên file.
- Giữ probes/ports cũ mà không kiểm tra.
- Giả định entrypoint của v1 và v2 giống nhau.
- Copy plugin binary v1 vào image v2 mà không kiểm tra ABI/API compatibility.

Image tag chỉ là nhãn tham chiếu. Kiểm tra digest, version output, labels và SBOM nếu có. Pin digest cho production để tránh image tag bị thay đổi ngoài dự kiến.

### 5.4. Kiểm kê image trước migration

Có thể lấy image từ pod đang chạy:

~~~bash
kubectl get pods -n observability \
  -o custom-columns='POD:.metadata.name,IMAGES:.spec.containers[*].image'
~~~

Kiểm tra command và args:

~~~bash
kubectl get deployment <deployment-name> -n observability -o yaml
~~~

Kết hợp với Helm release values/manifest hoặc GitOps source để tìm nguồn cấu hình. Không chỉ dựa vào lệnh kubectl get pods vì nó không cho biết đầy đủ ConfigMap, Secret references và deployment history.

## 6. So sánh cấu hình v1 và v2

### 6.1. Cấu hình v1

V1 thường kết hợp command-line flags, environment variables, config file và cấu hình storage theo từng binary. Các flags có thể khác giữa agent, collector, query và ingester. Một flag hợp lệ cho collector không có nghĩa hợp lệ cho query.

Cần thu thập config của từng role riêng, bao gồm:

- Storage backend và credentials.
- Receiver protocols/ports.
- Kafka settings.
- Sampling strategy.
- Query settings.
- TLS/authentication.
- Logging/metrics.
- Resource limits.
- Service discovery.

### 6.2. Cấu hình v2

V2 dùng Collector-style configuration với component sections và service pipelines. Cấu hình thường mô tả:

- extensions.
- receivers.
- processors.
- exporters.
- connectors nếu distribution hỗ trợ.
- service.extensions.
- service.pipelines.

Query/storage components của Jaeger v2 có schema riêng theo release. Đọc tài liệu versioned và sample config của đúng binary. Không giả định mọi extension của Collector upstream đều có sẵn trong Jaeger image.

### 6.3. Mapping flags sang config

Tạo bảng mapping thay vì dịch tự động tên flags:

| Cấu hình v1 | Khái niệm v2 cần xác định |
|---|---|
| Collector receiver flags | Receiver component và protocol |
| Collector queue/batch flags | Processor/exporter queue configuration |
| Sampling strategy file | Sampling component/configuration được hỗ trợ |
| Storage flags | Storage extension/exporter và backend settings |
| Query flags | Query component, HTTP endpoint và storage mapping |
| TLS flags | TLS/authentication config của receiver/exporter/query |
| Metrics flags | Internal telemetry/Prometheus reader hoặc endpoint |
| Kafka producer/consumer flags | Kafka receiver/exporter hoặc bridge tương thích |

Mỗi mapping cần kiểm tra semantics, không chỉ tìm một key có tên tương tự. Nếu v2 không có tính năng tương ứng trong distribution, ghi rõ gap và quyết định thay thế.

### 6.4. Không copy nguyên YAML v1

Cấu trúc YAML v2 khác cấu hình v1. Chuyển đổi cần tái tạo pipeline, component IDs và service references. Nếu một component được khai báo nhưng không nằm trong service pipeline/extension, nó có thể không được khởi tạo hoặc không nhận dữ liệu như mong muốn.

Dùng config validation/startup logs và smoke test để xác nhận. Không xem việc YAML parse thành công là bằng chứng pipeline đúng.

## 7. So sánh ports, protocols và traffic flow

Role v1 có thể mở các cổng khác nhau. Ví dụ, agent thường nhận Jaeger Thrift qua UDP; collector có thể nhận Jaeger Thrift, gRPC hoặc các protocol được cấu hình; query phục vụ HTTP UI/API. Các cổng cụ thể thay đổi theo release và flags.

V2 thường sử dụng OTLP receiver qua gRPC/HTTP nếu được bật. Cổng OTLP phổ biến là 4317 cho gRPC và 4318 cho HTTP, nhưng cần xác minh listener và Service thực tế. Query port cũng phải theo cấu hình release.

| Luồng | V1 | V2 cần xác minh |
|---|---|---|
| Application → ingest | Agent hoặc collector protocol legacy | OTLP receiver hoặc receiver legacy được hỗ trợ |
| Agent → collector | Jaeger protocol/transport | Có thể thay bằng OTLP tới gateway |
| Collector → storage | Storage writer hoặc Kafka producer | Storage exporter hoặc exporter tới buffer |
| Browser → query | jaeger-query HTTP/UI | Query component endpoint |
| Kafka → storage | jaeger-ingester | Kafka receiver/bridge và storage exporter nếu có |
| Prometheus → process | Metrics endpoint theo role | Internal telemetry endpoint theo config |

Không mở tất cả cổng v1 trên v2 chỉ để giữ manifest. Mỗi Service và NetworkPolicy cần phản ánh protocol đang bật. Nếu chuyển từ UDP sang OTLP/gRPC, kiểm tra load balancer, mesh và firewall hỗ trợ transport mới.

## 8. So sánh storage và query compatibility

Storage là phần cần migration riêng. V1 và v2 có thể dùng cùng một loại backend nhưng không được mặc định rằng schema, index template, alias, retention hoặc query behavior hoàn toàn giống nhau.

Kiểm tra:

- Backend type và version.
- Index/table naming.
- Mapping/schema.
- Templates và lifecycle policy.
- Storage plugin/extension.
- Query API behavior.
- Retention và archive.
- Backup/restore.
- Credentials và TLS.
- Data migration requirements.

Nếu v2 hỗ trợ đọc cùng backend/index theo tài liệu release, vẫn nên kiểm tra staging với trace cũ và trace mới. Nếu schema thay đổi, dùng quy trình migration được hỗ trợ; không cho v1 và v2 cùng ghi vào cùng index nếu chưa xác nhận an toàn.

### 8.1. Tách write path và query path

Có thể triển khai v2 ingest và query riêng, nhưng cả hai phải tham chiếu storage phù hợp. Một Query deployment có thể Ready nhưng truy vấn rỗng nếu cấu hình storage sai. Một ingest deployment có thể nhận span nhưng exporter không ghi vào backend.

Kiểm thử cả write và read path bằng TraceId đã biết.

### 8.2. Dữ liệu lịch sử

Trước cutover, xác định trace lịch sử có cần truy vấn trong UI v2 không. Nếu cần, kiểm tra schema compatibility và query behavior. Nếu không thể đọc trực tiếp, lập kế hoạch archive/restore hoặc migration theo backend.

Không xóa storage v1 chỉ vì v2 đã nhận trace mới. Giữ dữ liệu lịch sử theo retention và compliance policy cho đến khi xác minh query và backup.

## 9. Khi nào giữ nhiều role, khi nào gộp?

Một binary đa component không buộc phải chạy mọi component trong một process. Quyết định topology dựa trên tải, fault isolation, security boundary và trạng thái pipeline.

| Tiêu chí | Gộp component | Tách deployment |
|---|---|---|
| Quy mô nhỏ/staging | Dễ triển khai và quản lý | Có thể tạo overhead không cần thiết |
| Ingest và query tải khác nhau | Scale chung, dễ tranh chấp CPU/memory | Scale độc lập |
| Fault isolation | Lỗi process ảnh hưởng nhiều chức năng | Giới hạn phạm vi lỗi tốt hơn |
| Security | Một pod có thể có cả ingest và query | Tách network/auth và quyền |
| Config complexity | Một config lớn | Nhiều config nhỏ, cần đồng bộ |
| Resource sizing | Khó tối ưu theo từng workload | Tối ưu riêng |
| Upgrade | Một release có thể ảnh hưởng toàn bộ | Có thể rollout từng role |
| Operational overhead | Ít Deployment hơn | Nhiều Service/config hơn |

Một topology production có thể dùng image v2 giống nhau cho ingest và query nhưng triển khai thành hai Deployment. Điều này giữ sự nhất quán image trong khi vẫn cô lập scale và quyền truy cập.

## 10. Thiết kế Kubernetes cho migration

### 10.1. Inventory trước khi thay đổi

Lập danh sách các resource v1:

- Deployments/StatefulSets/DaemonSets.
- Containers và image digests.
- Services, ports và selectors.
- ConfigMaps/Secrets.
- Ingress/Gateway.
- ServiceAccounts/RBAC.
- NetworkPolicies.
- PersistentVolumes/PVCs.
- HPA/PDB/affinity.
- Kafka topics/consumer groups.
- Storage index/templates/policies.
- Prometheus scrape targets và dashboards.

Ghi lại owner, traffic direction, replicas, resource requests/limits và SLO cho từng role.

### 10.2. Dựng v2 song song

Tạo namespace hoặc release name riêng cho v2. Dùng storage/index namespace hoặc backend staging phù hợp để tránh xung đột khi thử nghiệm. Cài image v2 đã pin, cấu hình component rõ ràng và expose endpoint canary riêng.

Không thay Service selector v1 sang pod v2 trước khi xác minh readiness, protocol và storage. Một selector chuyển sớm có thể gửi traffic legacy tới receiver không tương thích.

### 10.3. Service và routing

Có thể tạo Service riêng:

- jaeger-v2-otlp cho ingest.
- jaeger-v2-query cho UI/API.
- jaeger-v2-metrics nội bộ cho Prometheus.

Tên chỉ là ví dụ. Port/targetPort phải lấy từ config thực tế. Không dùng một Service selector trỏ đồng thời pod v1 và v2 nếu chúng có protocol/config không tương thích.

### 10.4. Resource và probes

Cấu hình requests/limits riêng cho ingest/query. Ingest chịu ảnh hưởng bởi span rate, batch, memory limiter và exporter latency; query chịu ảnh hưởng bởi truy vấn, time range, storage latency và concurrency.

Readiness phải phản ánh component phục vụ traffic đã sẵn sàng. Liveness không nên restart process chỉ vì storage tạm thời chậm nếu process vẫn hoạt động và retry được. Đặt termination grace period phù hợp với shutdown/queue behavior.

### 10.5. Network policy

Chỉ cho phép:

- Application/Collector gửi tới ingest endpoint.
- Prometheus scrape metrics endpoint.
- Người dùng/authorized gateway truy cập query endpoint.
- Jaeger v2 kết nối storage/Kafka theo nhu cầu.
- Admin automation truy cập Kubernetes API trong phạm vi cần thiết.

Tách query access khỏi ingest access nếu threat model yêu cầu.

## 11. Kế hoạch migration theo từng role

### Giai đoạn 1: Kiểm kê v1

Thu thập image, binary, args, config, ports, protocols, storage, Kafka, sampling và traffic. Lưu bản manifest/values để có thể đối chiếu.

### Giai đoạn 2: Thiết kế v2 component map

Với từng role v1, xác định receiver, processor, exporter, extension hoặc bridge tương ứng. Ghi những component không có trong Jaeger v2 distribution và quyết định dùng Collector distribution khác hay dịch vụ tương thích riêng.

### Giai đoạn 3: Chuẩn hóa telemetry

Ưu tiên OTLP cho ứng dụng OpenTelemetry. Nếu còn ứng dụng chỉ gửi Jaeger legacy protocol, xác định receiver tương thích hoặc bridge. Không cutover tất cả service cùng lúc.

### Giai đoạn 4: Dựng v2 staging

Triển khai v2 với storage thử nghiệm, config được version control và metrics đầy đủ. Gửi trace canary từ các loại client đại diện.

### Giai đoạn 5: Kiểm tra storage và query

Xác minh trace mới được ghi, trace lịch sử có thể truy vấn nếu yêu cầu, Query API/UI và service metadata hoạt động. Kiểm tra sampling, dependency data và retention.

### Giai đoạn 6: Canary traffic

Chuyển một nhóm service hoặc một phần traffic sang OTLP/v2. Theo dõi receiver accepted/refused, exporter sent/failed, queue, storage writes, query latency và trace completeness.

### Giai đoạn 7: Mở rộng từng nhóm

Mở rộng theo service/domain, giữ lại endpoint v1 cho nhóm chưa chuyển. Tránh dual-write vô thời hạn vì làm tăng chi phí và có thể tạo duplicate traces hoặc khác biệt sampling.

### Giai đoạn 8: Decommission v1

Chỉ tắt agent/collector/query/ingester v1 khi không còn client, consumer group, dashboard hoặc automation phụ thuộc. Giữ image/config/manifest cũ trong artifact store và tài liệu rollback theo retention policy.

## 12. Kiểm thử tương đương chức năng

Không chỉ kiểm tra pod Ready. So sánh kết quả quan sát giữa v1 và v2 bằng workload giống nhau.

| Khả năng | Bằng chứng kiểm thử |
|---|---|
| Ingest | OTLP/legacy test spans được receiver chấp nhận |
| Sampling | Tỷ lệ trace giữ lại phù hợp policy |
| Span structure | Parent/child, links và events đúng |
| Service metadata | Service/operation xuất hiện đúng trong Query |
| Storage | Trace được ghi và tồn tại qua restart theo durability design |
| Query | Tìm theo TraceId, service, operation và time range |
| Dependencies | Quan hệ dịch vụ đúng nếu deployment dùng dependency data |
| Errors | Exception/status được giữ theo policy |
| Security | TLS/authz và network boundaries hoạt động |
| Metrics | Accepted/refused/sent/failed có thể quan sát |
| Performance | Ingest throughput và query latency đạt mục tiêu |
| Retention | Dữ liệu hết hạn theo policy đã định |

### 12.1. Dùng TraceId canary

Tạo workload test với TraceId đã biết, số span xác định và operation ổn định. Gửi cùng kịch bản qua v1 và v2 trong staging. So sánh span count, service name, timestamps, status và attributes.

Nếu sampling khác nhau, cố định policy trong test hoặc ghi rõ kỳ vọng. Không so sánh số trace tuyệt đối khi sampling/configuration khác.

### 12.2. Kiểm tra duplicate và dual-write

Nếu gửi cùng trace tới cả v1 và v2, mỗi backend có thể lưu bản riêng. Kiểm tra client/exporter retry và fan-out để tránh hiểu duplicate là trace được tạo hai lần. Không dual-write tới cùng storage/index nếu chưa xác nhận semantics.

### 12.3. Kiểm thử lỗi

Trong staging, thử:

- Receiver v2 tạm ngừng.
- Storage chậm hoặc unavailable.
- Collector/Jaeger pod restart khi có backlog.
- Sai certificate hoặc auth.
- Queue gần đầy.
- Query load tăng.
- Rollout v2 trong khi ingest tiếp tục.

Ghi nhận accepted/refused, exporter failures, backlog, mất dữ liệu và thời gian phục hồi.

## 13. Cutover và rollback

### 13.1. Trước cutover

- Có inventory v1 và component map v2.
- Có backup/restore đã kiểm chứng.
- Có config và image digest đã pin.
- Có dashboard/alerts cho v2.
- Có canary thành công.
- Có owner và thời gian change window.
- Có tiêu chí rollback rõ ràng.
- Có kế hoạch xử lý trace đang nằm trong queue/Kafka.

### 13.2. Cutover từng phần

Chuyển từng nhóm service qua OTLP endpoint v2. Giữ v1 route cho service chưa chuyển. Theo dõi traffic và error rates ở cả hai phía. Không xóa Service/Deployment v1 ngay sau khi canary thành công.

### 13.3. Tiêu chí rollback

Rollback nếu một trong các điều kiện đã định trước xảy ra:

- Receiver refused tăng vượt ngưỡng.
- Exporter failures/queue backlog không hồi phục.
- Trace completeness giảm.
- Query API/UI lỗi hoặc latency vượt SLO.
- Storage schema/write failures.
- Authentication hoặc isolation sai.
- Tài nguyên vượt capacity và không thể scale an toàn.

### 13.4. Thực hiện rollback

- Chuyển client/gateway về v1 endpoint đã giữ.
- Khôi phục routing/Service selector theo change plan.
- Giữ v2 deployment để thu thập logs nếu an toàn.
- Xác minh v1 nhận trace trở lại.
- Xử lý queue/Kafka offsets và dữ liệu đã gửi v2.
- Không rollback storage schema một cách mù quáng.
- Ghi lại TraceId test và khoảng thời gian bị ảnh hưởng.

Rollback image không tự đảo ngược storage migration hoặc dữ liệu đã ghi. Cần có kế hoạch riêng cho index/schema và dữ liệu mới trong giai đoạn cutover.

## 14. Troubleshooting khác biệt v1/v2

| Triệu chứng | Nguyên nhân có thể | Hướng điều tra |
|---|---|---|
| Image v2 không khởi động với config v1 | Config schema và entrypoint khác | Dùng config Collector-style đúng release |
| Pod chạy nhưng không nhận trace | Receiver chưa bật hoặc Service port sai | Kiểm tra receiver, pipeline và targetPort |
| Ứng dụng legacy không gửi được | Protocol v1 không được bật/hỗ trợ | Xác minh receiver legacy hoặc chuyển OTLP |
| Trace nhận nhưng không lưu | Exporter/storage component sai hoặc backend lỗi | Kiểm tra exporter logs và storage health |
| Query không thấy trace mới | Query storage mapping sai hoặc write path lỗi | Kiểm tra cả ingest và query storage config |
| Kafka lag tăng sau migration | Consumer/receiver không tương thích hoặc thiếu capacity | Kiểm tra topic, format, consumer group và lag |
| Sampling khác v1 | Policy/semantics khác | So sánh cấu hình và test TraceId |
| Metrics biến mất | Internal telemetry config hoặc scrape endpoint khác | Kiểm tra metric endpoint và labels |
| Helm upgrade tạo pod nhưng probes fail | Probe cũ không hợp lệ | Dùng health endpoint phù hợp v2 |
| Dual-write tạo trace trùng | Hai pipeline lưu cùng trace | Xác định fan-out và storage separation |
| Rollback không khôi phục query | Storage schema đã thay đổi | Dùng restore/migration plan riêng |

### 14.1. Kiểm tra image và command

~~~bash
kubectl get pods -n observability \
  -o custom-columns='POD:.metadata.name,IMAGE:.spec.containers[*].image'

kubectl get deployment <name> -n observability -o yaml
kubectl describe pod <pod> -n observability
kubectl logs <pod> -n observability
~~~

Xác minh image digest, command, args, ConfigMap mount, environment và container ports. Kiểm tra startup logs để biết config file nào được load và component nào khởi tạo.

### 14.2. Kiểm tra pipeline

Xem config v2 đã render/mount và xác nhận receiver, processor, exporter nằm trong service pipeline. Kiểm tra component IDs có khớp giữa khai báo và references không. Đọc logs khi component không tồn tại hoặc config schema không hợp lệ.

### 14.3. Kiểm tra storage

Xác minh backend endpoint, credentials, TLS, schema/index templates và query mapping. Nếu v1 và v2 cùng dùng backend, xác nhận điều đó được hỗ trợ trước khi cho phép cả hai cùng ghi.

## 15. Ví dụ component map cho một môi trường

Giả sử một hệ thống v1 có:

- Agent trên node nhận Thrift UDP.
- Collector Deployment ghi Elasticsearch.
- Query Deployment phục vụ UI.
- Một số collector publish Kafka và ingester ghi storage.

Component map mục tiêu có thể là:

| Luồng hiện tại | Phương án v2/bridge |
|---|---|
| Ứng dụng OpenTelemetry → agent | Ứng dụng gửi OTLP tới OTel Collector agent/gateway hoặc receiver được hỗ trợ |
| Legacy Jaeger client → agent | Giữ bridge/receiver tương thích cho tới khi client chuyển OTLP |
| Collector → Elasticsearch | Jaeger v2 receiver + processors + storage exporter |
| Query → Elasticsearch | Query components của Jaeger v2 với storage mapping phù hợp |
| Kafka → ingester → storage | Kafka receiver/export pipeline nếu distribution hỗ trợ; nếu không, duy trì bridge riêng |

Đây là ví dụ kiến trúc, không phải cấu hình chuẩn cho mọi hệ thống. Trước khi triển khai, xác minh component availability, protocol support và storage compatibility của Jaeger release cụ thể.

## 16. Nguyên tắc vận hành

- Đối chiếu theo trách nhiệm role, không chỉ theo tên binary.
- Phân biệt v1 agent, collector, query, ingester và all-in-one.
- Hiểu v2 là chương trình dựa trên Collector với component/pipeline cấu hình được.
- Không giả định một binary v2 đồng nghĩa một pod phải chạy tất cả chức năng.
- Dùng cùng image v2 với các config khác nhau nếu cần tách deployment.
- Xác minh receiver, processor, exporter, extension có trong distribution.
- Không đổi image tag v1 thành v2 hoặc giữ entrypoint/config cũ.
- Kiểm kê ports, protocols, Service, probes và network policies.
- Xác minh storage schema, query mapping và retention.
- Xử lý Kafka/topic/consumer offsets như một migration riêng.
- Dựng v2 song song và kiểm thử bằng TraceId canary.
- So sánh span structure, sampling, query và storage.
- Canary theo từng nhóm service, giữ endpoint v1 trong giai đoạn chuyển đổi.
- Định nghĩa rollback cho traffic, queue, Kafka và storage.
- Chỉ decommission v1 sau khi không còn consumer phụ thuộc.

## 17. Checklist hoàn thành

- [ ] Liệt kê các binary/image v1 đang chạy.
- [ ] Phân biệt agent, collector, query, ingester và all-in-one.
- [ ] Ghi image repository, tag, digest, command và args.
- [ ] Hiểu mô hình một binary đa component của Jaeger v2.
- [ ] Xác định component và pipeline v2 cần cho từng role.
- [ ] Kiểm tra component availability trong Jaeger v2 distribution.
- [ ] Có bảng ánh xạ role v1 sang v2/bridge.
- [ ] Xác định client nào còn dùng protocol legacy.
- [ ] Quyết định chuyển OTLP hoặc giữ receiver tương thích.
- [ ] Mapping collector flags/storage settings sang v2 config.
- [ ] Kiểm tra Query component và storage compatibility.
- [ ] Kiểm kê Kafka topics, consumer groups và lag nếu có.
- [ ] Pin image v2 bằng tag/digest đã xác minh.
- [ ] Tách ingest/query deployment nếu yêu cầu scale hoặc isolation.
- [ ] Kiểm tra Service ports, probes, resources và NetworkPolicy.
- [ ] Dựng v2 song song trong staging.
- [ ] Kiểm thử TraceId canary và span structure.
- [ ] So sánh accepted/refused/sent/failed và query results.
- [ ] Có kế hoạch cutover từng phần và rollback.
- [ ] Chỉ tắt v1 sau khi xác nhận không còn consumer và dữ liệu cần giữ.

## Tài liệu tham khảo

- [Jaeger documentation](https://www.jaegertracing.io/docs/)
- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v1 — Deployment](https://www.jaegertracing.io/docs/1.57/deployment/)
- [Jaeger project releases](https://github.com/jaegertracing/jaeger/releases)
- [OpenTelemetry Collector — Configuration](https://opentelemetry.io/docs/collector/configuration/)
- [OpenTelemetry Protocol — OTLP](https://opentelemetry.io/docs/specs/otlp/)
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)
- [Kubernetes — Services](https://kubernetes.io/docs/concepts/services-networking/service/)
- [Kubernetes — Rolling updates](https://kubernetes.io/docs/tutorials/kubernetes-basics/update/update-intro/)
