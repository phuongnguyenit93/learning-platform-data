# Đọc release notes và kiểm tra tương thích giữa Jaeger với backend

Nâng cấp Jaeger không chỉ là thay tag container. Jaeger v2 gồm nhiều thành phần dựa trên OpenTelemetry Collector, storage extensions, Query APIs và các backend như Elasticsearch, OpenSearch, Cassandra, Kafka, Prometheus hoặc ClickHouse. Mỗi thành phần có vòng đời phiên bản, cấu hình và yêu cầu tương thích riêng. Một Jaeger binary mới có thể khởi động thành công nhưng vẫn gặp lỗi khi ghi span, đọc trace, chạy dependency aggregation hoặc truy vấn RED metrics nếu backend, schema hay component đi kèm chưa tương thích.

Release notes cho biết thay đổi giữa các phiên bản, nhưng không tự tạo ra một ma trận tương thích đầy đủ cho toàn bộ hệ thống. Trước khi nâng cấp, cần đối chiếu release notes của Jaeger, tài liệu storage của đúng phiên bản, phiên bản backend, schema/index template, protocol, exporter/receiver và cách triển khai. Kết quả phải được ghi thành một ma trận có thể kiểm tra, kèm bằng chứng từ staging và kế hoạch rollback.

Bài học này hướng dẫn cách đọc release notes theo thành phần, xác định các ranh giới tương thích, lập compatibility matrix cho từng backend, kiểm tra thay đổi cấu hình và schema, thử nâng cấp trong staging, triển khai theo từng bước và xác nhận hệ thống hoạt động sau upgrade. Mục tiêu là đưa ra quyết định dựa trên bằng chứng cụ thể thay vì suy luận rằng hai phiên bản gần nhau chắc chắn tương thích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Xác định chính xác Jaeger version, image digest và các component được đóng gói.
- Đọc release notes để tìm breaking changes, deprecations, bug fixes và dependency updates.
- Phân biệt tương thích giữa binary, cấu hình, protocol, schema và backend.
- Lập ma trận Jaeger/backend cho Elasticsearch, OpenSearch, Cassandra, Kafka, Prometheus và ClickHouse.
- Kiểm tra các thay đổi về index template, mapping, keyspace, topic, metrics và Remote Storage API.
- Phân biệt thay đổi cần sửa cấu hình với thay đổi cần migration dữ liệu.
- Kiểm tra các OpenTelemetry Collector components có trong Jaeger distribution.
- Thiết kế staging test cho ingest, read-by-ID, search, dependencies và SPM.
- Chọn chiến lược rollout, canary và rollback phù hợp.
- Thu thập bằng chứng để xác nhận nâng cấp thành công và phát hiện regression.

## 1. Tương thích là nhiều hợp đồng riêng biệt

Khi nói “Jaeger tương thích với backend”, cần làm rõ đang nói đến hợp đồng nào. Một phiên bản Jaeger có thể kết nối được với Elasticsearch nhưng vẫn không tương thích với index template cũ; hoặc có thể đọc trace nhưng không ghi được do bulk API, authentication hay mapping thay đổi.

Có ít nhất sáu lớp cần kiểm tra:

| Lớp | Câu hỏi tương thích | Ví dụ |
|---|---|---|
| Binary/runtime | Jaeger image có chạy trên nền tảng và kiến trúc đang dùng không? | Linux architecture, Go runtime, container base |
| Component/configuration | Các receiver, exporter, processor và extension có còn tồn tại, đổi tên hoặc đổi schema không? | OTLP receiver, Kafka exporter, Jaeger storage extension |
| Protocol/API | Hai phía có hiểu cùng giao thức và message format không? | OTLP Protobuf, Kafka encoding, Remote Storage gRPC |
| Storage schema | Jaeger có đọc/ghi đúng schema và index template không? | Elasticsearch mappings, Cassandra keyspace, ClickHouse tables |
| Backend version | Database version có nằm trong phạm vi hỗ trợ của Jaeger release không? | Elasticsearch/OpenSearch/Cassandra version |
| Operations/deployment | Chart, operator, migration job, credentials và network có tương thích không? | Helm values, Kubernetes probes, TLS/auth |

~~~mermaid
flowchart TB
    J["Jaeger release"] --> C["Collector components / config"]
    J --> Q["Query APIs / storage adapters"]
    C --> P["OTLP / Kafka / gRPC protocols"]
    Q --> P
    P --> B["Backend versions"]
    B --> S["Schema / index / topic"]
    D["Helm / Operator / manifests"] --> J
    D --> B
    S --> R["Read / Search / Aggregation"]
    R --> V["Verified compatibility"]
~~~

Một kiểm tra TCP thành công chỉ chứng minh network connection hoạt động. Một startup log không có lỗi chỉ chứng minh process có thể khởi động. Tương thích chỉ được xác nhận khi các thao tác cần thiết thực sự hoạt động với phiên bản và dữ liệu đại diện.

### Không gộp mọi loại tương thích thành một cột

Ví dụ, Jaeger Query có thể đọc trace từ backend cũ, nhưng dependency job mới ghi dependency links theo cấu trúc khác. Hoặc Jaeger Collector nhận OTLP bình thường, nhưng Kafka Ingester dùng encoding khác nên không giải mã được message. Vì vậy, compatibility matrix cần ghi riêng write, read, search, aggregation và migration.

## 2. Xác định phiên bản thực tế trước khi đọc release notes

Không bắt đầu bằng tag mà bạn nghĩ đang chạy. Hãy lấy phiên bản từ workload đang triển khai và ghi nhận image digest.

Các thông tin cần thu thập:

- Jaeger version của từng role: Collector, Query, Ingester, all-in-one hoặc Remote Storage.
- Image tag và image digest đang chạy.
- Phiên bản Helm chart, operator hoặc deployment package.
- Phiên bản OpenTelemetry Collector components được đóng gói hoặc dùng bên ngoài.
- Backend version và build/vendor distribution.
- Storage schema/index template/keyspace version nếu có.
- Kafka topic encoding, consumer group và producer/receiver component versions.
- Query API, gRPC/Protobuf và Remote Storage API versions.
- Các plugin hoặc custom storage adapter.

Ví dụ kiểm tra trong môi trường có Jaeger CLI:

~~~bash
jaeger --version
jaeger components
~~~

Nếu chạy trong Kubernetes, xác minh cả image thực tế và digest:

~~~bash
kubectl -n observability get pods -o wide
kubectl -n observability get deploy,statefulset -o yaml
kubectl -n observability get pods -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.image}{" "}{.imageID}{"\n"}{end}{end}'
~~~

Tên namespace và workload ở ví dụ cần thay theo môi trường. Image tag có thể bị thay đổi hoặc tag mutable; digest là bằng chứng tốt hơn về nội dung image đang chạy.

### Jaeger v2 và OpenTelemetry Collector components

Jaeger v2 dựa trên OpenTelemetry Collector framework. Một số receiver, exporter, processor hoặc extension có thể đến từ Collector core hoặc Contrib. Việc một component có trong upstream Collector không có nghĩa nó có trong Jaeger distribution đang chạy.

Trước khi nâng cấp:

1. Chạy lệnh jaeger components trên binary/image đích.
2. So sánh component list với cấu hình hiện tại.
3. Kiểm tra component nào được build vào distribution.
4. Kiểm tra tên component, loại dữ liệu hỗ trợ và cấu trúc config.
5. Validate cấu hình với đúng binary đích.

Không copy một cấu hình từ Collector Contrib đầy đủ sang Jaeger nếu component đó không được đóng gói trong Jaeger image. Cũng không giả định component cùng tên có toàn bộ tùy chọn giống nhau giữa các phiên bản.

## 3. Đọc release notes có hệ thống

Đọc release notes của phiên bản đích và tất cả phiên bản trung gian nếu nâng cấp qua nhiều minor/major releases. Không chỉ đọc mục “Features”; những thay đổi quan trọng thường nằm trong bug fixes, dependencies, configuration, storage và deployment.

### Tìm các nhóm thay đổi

| Nhóm release note | Điều cần tìm | Tác động có thể có |
|---|---|---|
| Breaking changes | API, config, schema hoặc hành vi bị thay đổi | Cần sửa config hoặc migration |
| Deprecations | Component/field/endpoint sắp bị loại bỏ | Cần chuyển sang lựa chọn mới |
| Storage changes | Index, mapping, schema, query, TTL | Ảnh hưởng dữ liệu cũ và khả năng đọc |
| Collector changes | Receiver/exporter/processor đổi tên hoặc semantics | Ảnh hưởng ingest và delivery guarantees |
| Query/UI changes | API, filter, auth, UI config | Ảnh hưởng người dùng và integration |
| Dependency updates | Elasticsearch client, Kafka client, OTel Collector | Ảnh hưởng protocol và backend compatibility |
| Security fixes | TLS, auth, CVE, permission behavior | Có thể yêu cầu đổi cấu hình hoặc policy |
| Performance changes | Batching, queues, indexing, concurrency | Cần benchmark lại |
| Bug fixes | Lỗi trước đây gây mất trace hoặc sai kết quả | Có thể thay đổi số liệu quan sát được |

### Quy trình đọc từng release

1. Xác định source chính thức của release tag.
2. Đọc phần summary và upgrade notes.
3. Tìm tất cả mục có từ khóa storage, backend, schema, migration, config, breaking, deprecated, Kafka, Elasticsearch, OpenSearch, Cassandra, ClickHouse, Prometheus, OTLP và security.
4. Mở issue/PR liên quan khi release note chỉ nêu ngắn gọn.
5. Ghi rõ thay đổi nào áp dụng cho role đang dùng.
6. Ghi rõ thay đổi nào không liên quan đến topology hiện tại.
7. Liên kết mỗi kết luận với release note, documentation hoặc test evidence.

### Phân biệt “new feature” và “supported”

Một release có thể thêm connector hoặc storage adapter mới nhưng không có nghĩa component đã sẵn sàng cho mọi production workload. Hãy tìm trạng thái như stable, experimental, deprecated hoặc unsupported. Nếu tài liệu đánh dấu backend experimental, ghi nguyên trạng thái đó trong ma trận và yêu cầu kiểm thử bổ sung.

Không suy luận rằng feature có mặt trong binary đồng nghĩa được hỗ trợ production hoặc có migration path đầy đủ.

## 4. Xác định release notes và tài liệu có thẩm quyền

Ưu tiên nguồn theo thứ tự:

1. Release notes/changelog của đúng Jaeger tag.
2. Upgrade/migration guide của đúng phiên bản.
3. Storage documentation của đúng phiên bản.
4. Component documentation của đúng Collector component.
5. Backend vendor compatibility/release documentation.
6. Helm chart/operator release notes tương ứng.
7. Issue/PR upstream cho hành vi chưa được mô tả đầy đủ.

Tài liệu “latest” có thể mô tả một phiên bản mới hơn phiên bản đang nâng cấp. Khi ghi compatibility matrix, lưu URL và phiên bản tài liệu đã đối chiếu, không chỉ lưu URL chung.

### Tách thông tin chính thức và giả định

Mỗi kết luận nên được gắn một trạng thái:

- **Confirmed:** tài liệu chính thức nêu rõ hoặc test staging đã xác minh.
- **Conditional:** tương thích khi bật một tùy chọn hoặc thực hiện migration cụ thể.
- **Unverified:** chưa có bằng chứng đủ; cần test hoặc hỏi vendor.
- **Unsupported:** tài liệu xác nhận không hỗ trợ hoặc component đã bị loại bỏ.
- **Experimental:** có implementation nhưng trạng thái hỗ trợ còn hạn chế.

Không điền “compatible” chỉ vì phiên bản backend mới hơn hoặc vì kết nối thành công.

## 5. Lập compatibility matrix

Một matrix tốt phải cho thấy phiên bản hiện tại, phiên bản đích, ràng buộc và bằng chứng. Không dùng một ô duy nhất để biểu diễn mọi thao tác.

Mẫu:

| Thành phần | Phiên bản hiện tại | Phiên bản đích | Điều kiện | Trạng thái | Bằng chứng |
|---|---|---|---|---|---|
| Jaeger | 2.x.y | 2.x.z | Release notes/config migration | Confirmed/Conditional | URL + test |
| Elasticsearch | 8.x.y | 8.x.z | Jaeger support matrix, index mapping | Unverified | Docs + staging |
| OpenSearch | 2.x.y | 2.x.z | Adapter và index template | Confirmed | Docs |
| Cassandra | 4.x.y | 4.x.z | CQL schema, TTL, driver | Conditional | Schema test |
| Kafka | 3.x.y | 3.x.z | Protocol, encoding, client | Confirmed | Producer/consumer test |
| Prometheus | 2.x.y | 3.x.z | PromQL API, SPM metric names | Unverified | Query test |
| Helm chart | x.y.z | x.y.z | Values schema và image refs | Conditional | Chart notes |

Các số phiên bản trong bảng là placeholder minh họa, không phải tuyên bố rằng những cặp phiên bản đó được hỗ trợ. Điền phiên bản thật của môi trường và nguồn xác nhận trước khi duyệt kế hoạch.

### Ma trận thao tác theo backend

Ngoài version matrix, ghi trạng thái từng thao tác:

| Backend | Write | Read by ID | Search | Dependencies | SPM metrics | Migration |
|---|---|---|---|---|---|---|
| Elasticsearch | Test bulk/write mode | Test trace lookup | Test service/tag/time | Test dependency links | Direct query hoặc metrics backend | Index/template/alias |
| OpenSearch | Test bulk/write mode | Test trace lookup | Test service/tag/time | Test dependency links | Direct query hoặc metrics backend | Index/template/alias |
| Cassandra | Test CQL writes | Test trace lookup | Test index/tag search | Dependency job | Metrics backend riêng | Schema/keyspace |
| Kafka | Producer acknowledgement | Không phải Query storage | Không phải Query search | Không phải nơi Query đọc graph | Không phải metrics backend SPM mặc định | Topic/encoding/offset |
| ClickHouse | Test insert path | Test Query adapter | Test supported filters | Kiểm tra feature cụ thể | Kiểm tra release | Table/materialized views |
| Prometheus | Metrics ingest | Không đọc trace | PromQL queries | Không lưu dependency graph raw | Test RED metrics | Metric names/labels |

Kafka được ghi riêng vì nó là buffer/message broker trong pipeline, không phải backend mà Jaeger Query dùng để tìm trace. Prometheus cũng được ghi riêng vì nó thường phục vụ SPM metrics, không phải raw trace storage.

## 6. Kiểm tra Elasticsearch và OpenSearch

Elasticsearch và OpenSearch có API tương tự nhưng là các sản phẩm và release streams riêng. Không coi version number giống nhau hoặc cùng hỗ trợ Bulk API là bằng chứng tương thích hoàn toàn.

Các hạng mục cần đối chiếu:

- Jaeger storage adapter hỗ trợ backend versions nào trong release đích.
- Elasticsearch/OpenSearch client được đóng gói và protocol/API compatibility.
- Index templates và mappings được Jaeger tạo hoặc yêu cầu.
- Index prefix, alias, shard và replica settings.
- Bulk API behavior, item-level failures và maximum content length.
- Authentication, TLS, certificate validation và service account permissions.
- Refresh interval và translog durability.
- Rollover, ILM/ISM, retention và index cleanup.
- Query behavior với service, operation, tags, duration và time range.
- Dependency links và SPM metrics backend.

### Index template và mapping

Một Jaeger release mới có thể thêm field, thay mapping hoặc đổi index template. Nếu nâng cấp Jaeger mà giữ nguyên template cũ, write có thể bị mapping rejection hoặc Query có thể không tìm được dữ liệu theo field mới.

Quy trình:

1. Export template/mapping hiện tại.
2. Lưu danh sách index, alias và data stream.
3. So sánh template được release đích yêu cầu.
4. Kiểm tra field type và analyzer thay đổi.
5. Xác định migration có cần reindex hay chỉ áp dụng cho index mới.
6. Thử ghi trace mới và đọc trace cũ trong staging.
7. Xác nhận rollover/alias vẫn trỏ đến index đúng.

Không xóa index cũ để “làm sạch” sau upgrade. Nếu cần reindex, lập kế hoạch dung lượng, thời gian, read/write alias và rollback riêng.

### Write mode và delivery

Jaeger Elasticsearch/OpenSearch storage có thể dùng write mode sync hoặc async tùy phiên bản/cấu hình. Release note có thể thay đổi defaults, batching hoặc error handling. Kiểm tra:

- Sync/async semantics.
- Bulk request và item-level response.
- Poison-pill handling.
- Exporter queue và retry.
- Translog durability ở backend.
- Search visibility sau refresh.

Không chỉ kiểm tra rằng Jaeger khởi động và ghi được một span. Cần thử lỗi bulk, mapping rejection và backend restart để xác minh acknowledgement và retry vẫn đáp ứng yêu cầu.

### Không thay thế Elasticsearch bằng OpenSearch chỉ bằng đổi endpoint

Dù API tương tự, index templates, mappings, plugin, security configuration và version support có thể khác. Nếu chuyển engine, coi đó là một migration backend riêng, không phải bước nâng Jaeger thông thường.

## 7. Kiểm tra Cassandra

Cassandra compatibility phụ thuộc backend version, CQL behavior, driver, schema và topology.

Các hạng mục cần kiểm tra:

- Cassandra version và protocol version.
- Jaeger Cassandra adapter/driver được đóng gói.
- Keyspace và table schema.
- Replication strategy và replication factor.
- Datacenter name và consistency level.
- Trace TTL, dependencies TTL và compaction window.
- Authentication, TLS và network policy.
- Index phụ cho service, operation và tags.
- Schema migration và cách rollback.

### Schema migration

Một Jaeger release có thể thay đổi bảng, cột hoặc index. Kiểm tra schema setup tool/job của đúng Jaeger release và so sánh với schema hiện tại. Không chạy lệnh tạo schema của phiên bản mới trên production mà chưa đọc migration notes và thử trên bản sao dữ liệu.

Kế hoạch cần trả lời:

- Migration có backward-compatible với binary cũ không?
- Có cần ngừng ghi trong lúc migration không?
- Có cần tạo bảng mới hoặc backfill dữ liệu không?
- Có thể chạy old/new Query cùng lúc không?
- Rollback binary có đọc được schema mới không?
- Có cần backup keyspace hoặc snapshot trước migration không?

### TTL và compaction

Thay đổi TTL có thể khiến trace cũ hết hạn sớm hơn hoặc giữ dữ liệu lâu hơn dự kiến. Thay đổi compaction strategy/window ảnh hưởng I/O và storage load. Xác nhận giá trị thực tế trong schema, không chỉ nhìn YAML của Jaeger; schema có thể đã được tạo trước đó và không tự đổi theo config mới.

## 8. Kiểm tra Kafka

Kafka nằm trên đường ingest khi Collector publish trace và Ingester consume. Tương thích không chỉ là broker có thể nhận kết nối.

Kiểm tra:

- Broker version và supported protocol range.
- Kafka exporter/receiver component versions.
- Topic names, partitions, replication factor và retention.
- Encoding phía producer và consumer.
- Message size limits và compression.
- SASL/TLS mechanism và ACL.
- Consumer group ID, offset reset policy và rebalance behavior.
- Delivery guarantees và retry semantics.
- Consumer lag sau rollout.

### Encoding và protocol

Nếu Collector ghi OTLP Protobuf, Ingester phải đọc cùng encoding. Một release nâng cấp có thể thay component version hoặc cấu trúc config. Kiểm tra producer và consumer từ đúng distribution, không chỉ kiểm tra broker.

### Offset và mixed-version rollout

Khi nâng cấp Collector trước Ingester hoặc ngược lại, cần xác minh format message và behavior của receiver/consumer tương thích trong giai đoạn mixed-version. Không giả định mọi Jaeger release có thể cùng đọc một topic mà không có thay đổi.

Trước rollout:

1. Lưu topic config và consumer group offsets.
2. Ghi nhận partition count và retention.
3. Kiểm tra producer/consumer encoding.
4. Test old producer → new consumer.
5. Test new producer → old consumer nếu định chạy mixed version.
6. Xác nhận offset không reset ngoài ý muốn.
7. Theo dõi lag và record replay.

Nếu không có tài liệu xác nhận mixed-version support, chỉ thử trong staging và dùng rollout có khả năng quay lại an toàn.

## 9. Kiểm tra Prometheus và SPM

Jaeger Service Performance Monitoring có thể lấy RED metrics từ SpanMetrics Connector và Prometheus-compatible backend, hoặc dùng Elasticsearch/OpenSearch direct metrics querying theo cấu hình hỗ trợ.

Khi nâng cấp Jaeger hoặc Collector, kiểm tra:

- SpanMetrics Connector version và component config.
- Metric names, suffixes và units.
- Dimensions/labels như service, operation, span kind và status code.
- Histogram bucket layout.
- Prometheus scrape endpoint và target labels.
- Query PromQL/API compatibility.
- Jaeger normalization options.
- Query storage.metrics reference và UI Monitor config.

Một thay đổi metric name hoặc label có thể khiến Monitor trống dù trace search vẫn hoạt động. Trước upgrade, lưu một số PromQL query đại diện và kết quả của chúng; sau upgrade, chạy lại cùng query để so sánh.

Không coi Prometheus version tương thích là đủ. Cần xác minh schema time series mà SpanMetrics Connector tạo và các metric mà Jaeger Query thực sự tìm.

## 10. ClickHouse, Badger, memory và custom storage

### ClickHouse

Nếu release documentation đánh dấu ClickHouse là experimental, giữ nguyên trạng thái đó trong compatibility matrix. Kiểm tra version backend, table schema, materialized views, insert behavior, query adapter và migration. Không suy luận rằng ClickHouse có khả năng SQL aggregation mạnh nên mọi Jaeger Query operation đều được hỗ trợ.

### Badger

Badger là embedded local storage. Compatibility cần kiểm tra filesystem, volume permissions, schema của local store và khả năng tiến trình mới đọc dữ liệu được ghi bởi tiến trình cũ. Vì giới hạn single-node, không áp dụng quy trình scale-out của distributed backend.

### Memory

Memory storage không có dữ liệu bền vững để migrate. Upgrade/restart làm mất trace trong RAM. Đây là điều kiện bình thường của backend, không phải regression nếu môi trường chỉ dùng memory.

### Custom Remote Storage

Với Remote Storage API v2, kiểm tra protobuf/gRPC contract và các service backend triển khai:

- TraceService để ghi trace.
- TraceReader để đọc trace.
- DependencyReader để đọc dependency graph.

Kiểm tra thay đổi trong proto, generated stubs, TLS/auth, timeout và error mapping. Nếu Jaeger mới thêm field/service hoặc thay semantics, custom backend cần được build/test tương ứng. Không chỉ kiểm tra TCP port hoặc gRPC health; cần chạy read/write/dependency tests với đúng client Jaeger đích.

## 11. Kiểm tra cấu hình trước khi upgrade

Jaeger v2 dùng cấu hình Collector YAML. Một field bị đổi tên, chuyển component hoặc thay default có thể khiến config cũ không còn hợp lệ hoặc chạy với behavior khác.

Quy trình:

1. Sao lưu file config và mọi Secret/ConfigMap tham chiếu.
2. Dùng binary/image đích để validate config.
3. Kiểm tra component list.
4. So sánh effective config, không chỉ file YAML nguồn.
5. Tìm field deprecated hoặc không còn được component nhận.
6. Kiểm tra biến môi trường và expansion.
7. Kiểm tra extension có được bật trong service.extensions.
8. Kiểm tra receiver/exporter/processor được nối đúng pipeline.
9. Kiểm tra storage backend names trong exporter và Query references.
10. Kiểm tra TLS, auth, bind address và port sau thay đổi.

Ví dụ:

~~~bash
jaeger components
jaeger validate --config ./jaeger.yaml
~~~

Lệnh cần chạy bằng đúng Jaeger image/binary của phiên bản đích. Một config validate với binary hiện tại không chứng minh nó hợp lệ với binary mới.

### Kiểm tra default thay đổi

Release có thể đổi default mà không làm config validation thất bại. Ví dụ:

- Write mode.
- Sampling behavior.
- Queue size và retry.
- TLS minimum version.
- Metrics dimensions.
- Retention/TTL defaults.
- UI feature flags.
- Health/management endpoint bind address.

Nếu config không khai báo rõ giá trị, behavior có thể đổi theo phiên bản. Với những default quan trọng cho durability, security và data retention, nên khai báo rõ ràng sau khi xác nhận semantics của release đích.

## 12. Lập kế hoạch migration dữ liệu và schema

Không phải mọi upgrade đều cần migrate raw trace. Tuy nhiên, schema hoặc index template có thể thay đổi và cần bước chuẩn bị.

Phân loại migration:

| Loại thay đổi | Ví dụ | Hướng xử lý |
|---|---|---|
| Config-only | Field đổi tên hoặc chuyển block | Sửa config, validate và rollout |
| Additive schema | Thêm field/index mới | Kiểm tra old data compatibility và template |
| Breaking schema | Đổi mapping hoặc table structure | Migration job, reindex hoặc backfill |
| Protocol change | Encoding hoặc gRPC proto đổi | Kiểm tra mixed-version và nâng cấp theo thứ tự |
| Retention change | TTL/ILM thay đổi | Tính lại data expiry và storage capacity |
| Backend replacement | Elasticsearch sang OpenSearch | Migration/copy data và cutover riêng |
| Experimental backend | ClickHouse schema thay đổi | Staging migration, backup và xác nhận support |

### Backup trước migration

Tùy backend, backup có thể là:

- Elasticsearch/OpenSearch snapshots.
- Cassandra snapshots hoặc backup keyspace.
- ClickHouse backup/table snapshot theo cơ chế backend.
- Kafka topic retention/replication và offset inventory.
- ConfigMap, Secret references và image digest.
- Helm values/operator custom resources.

Backup chỉ có giá trị nếu đã thử restore. Kiểm tra snapshot repository, permissions, encryption và thời gian restore dự kiến. Một snapshot “green” nhưng chưa từng restore không phải bằng chứng recovery hoàn chỉnh.

### Rollback và schema forward-only

Một số schema migration không thể rollback bằng cách chỉ đổi image tag về phiên bản cũ. Nếu binary cũ không đọc schema mới, rollback phải dùng snapshot/restore hoặc một chiến lược tương thích kép. Trước khi chạy migration, xác định liệu migration là backward-compatible, forward-compatible hay irreversible.

Nếu schema change không thể rollback an toàn, cần tách migration thành một change có phê duyệt riêng và có restore plan đã thử.

## 13. Kiểm thử staging theo các thao tác thực tế

Staging phải dùng cùng major/minor backend version, schema, index template, auth/TLS, network policy và topology như production ở mức có thể. Dùng dữ liệu synthetic hoặc dữ liệu đã được ẩn danh.

### Bộ test tối thiểu

| Nhóm test | Kịch bản | Kết quả cần xác nhận |
|---|---|---|
| Startup | Khởi động mọi Jaeger role bằng image đích | Không có component/config errors |
| Ingest | Gửi OTLP gRPC và HTTP | Receiver/exporter ghi nhận thành công |
| Write failure | Tạm làm backend unavailable | Retry/error/back-pressure đúng policy |
| Read by ID | Truy vấn Trace ID đã biết | Đủ span và parent-child |
| Search | Service, operation, tag, duration, time | Kết quả đúng và latency chấp nhận được |
| Dependencies | Đọc graph đã tổng hợp | Job/backend/query tương thích |
| SPM | Request/error/duration metrics | Monitor có dữ liệu và labels đúng |
| Kafka | Produce, consume, rebalance và replay | Encoding/offset/lag hoạt động đúng |
| Auth/TLS | Token sai, cert sai, user hợp lệ | Access được chặn/cho phép đúng |
| Retention | Trace cũ và mới | TTL/ILM không đổi ngoài dự kiến |
| Recovery | Restart Jaeger/backend | Dữ liệu bền vững và Query hoạt động |

### So sánh trước và sau

Lưu một tập truy vấn chuẩn trước upgrade:

- Trace ID lookup.
- Search theo service và operation.
- Search theo tag.
- Trace có lỗi.
- Trace có nhiều span.
- Trace có cross-service parent-child.
- Dependency graph.
- Monitor RED metrics.

Sau upgrade, chạy lại cùng truy vấn với cùng time range và filter. So sánh số trace, span count, query latency, error rate và kết quả metrics. Chênh lệch cần được giải thích, không tự động xem là regression hoặc thành công.

## 14. Nâng cấp theo từng role và topology

Jaeger có thể triển khai all-in-one hoặc tách Collector, Ingester, Query và Remote Storage. Cách nâng cấp phụ thuộc topology và hướng dẫn release cụ thể.

Trước khi rollout, lập danh sách role và dependency:

| Role | Đầu vào/đầu ra | Điều cần xác minh |
|---|---|---|
| Collector | OTLP → storage hoặc Kafka | Receiver/exporter/config compatibility |
| Ingester | Kafka → trace storage | Encoding, offset, storage write semantics |
| Query | HTTP/gRPC → trace/metrics storage | Read compatibility, API/UI/auth |
| Dependency job | Trace storage → dependency data | Schema, date window và output format |
| Remote Storage | gRPC clients ↔ custom backend | Protobuf/API contract |
| All-in-one | Ingest + query + storage | Tất cả component cùng image/config |

### Mixed-version window

Khi nâng cấp từng role, có thể tồn tại một khoảng thời gian các phiên bản cũ và mới cùng chạy. Chỉ thực hiện nếu release notes/documentation cho phép mixed-version interaction.

Kiểm tra cụ thể:

- New Collector → old Ingester.
- Old Collector → new Ingester.
- New Query → storage schema hiện tại.
- Old Query → schema sau migration nếu rollback cần.
- New dependency job → dependency store cũ.
- New Remote Storage client → old server hoặc ngược lại.

Không mặc định protobuf/gRPC luôn backward-compatible ở mức ứng dụng. Thêm field thường có thể tương thích wire format, nhưng đổi semantics, service name hoặc required behavior vẫn có thể phá integration.

### Rollout tuần tự

Dùng thứ tự được release upgrade guide quy định cho đúng phiên bản. Nếu tài liệu không nêu rõ, kiểm tra các dependency giữa role và chọn thứ tự staging đã chứng minh. Không áp dụng một thứ tự chung cho mọi Jaeger release và mọi backend.

Với Kafka, chú ý producer/consumer mixed-version và offset. Với schema migration, xác định thời điểm migration trước hay sau rollout. Với Query, đảm bảo backend và index template mới vẫn đọc được dữ liệu cũ trong cửa sổ rollout.

## 15. Canary và progressive rollout

Canary giúp kiểm tra image mới với một phần traffic hoặc một nhóm trace trước khi thay toàn bộ workload.

Một chiến lược có thể gồm:

1. Deploy một Collector canary với image đích và config mới.
2. Gửi một phần traffic synthetic hoặc traffic được chọn.
3. Ghi vào backend test hoặc namespace/index riêng nếu cần cô lập.
4. So sánh accepted/refused spans, exporter errors và latency.
5. Deploy một Query canary trỏ vào storage staging/production-read-only theo policy.
6. Kiểm tra các truy vấn chuẩn.
7. Mở rộng từng nhóm replica sau khi đạt ngưỡng.
8. Giữ phiên bản cũ và đường rollback trong thời gian quan sát.

Canary không nên cùng ghi vào production storage nếu schema migration chưa được xác minh. Nếu hai phiên bản tạo mapping không tương thích trên cùng index, canary có thể làm hỏng index dùng chung. Tách index/backend hoặc chứng minh write compatibility trước.

### Tiêu chí dừng rollout

Đặt ngưỡng trước khi bắt đầu:

- Startup/config errors tăng.
- OTLP refused spans hoặc storage exporter errors tăng.
- Kafka consumer lag tăng liên tục.
- Query error rate hoặc latency vượt ngưỡng.
- Số Trace ID/Span ID thiếu so với manifest.
- Dependencies/SPM biến mất.
- Index mapping rejection hoặc Cassandra write timeout tăng.
- Authentication/TLS failures xuất hiện.
- CPU, memory, disk hoặc queue saturation vượt giới hạn.

Nếu vượt ngưỡng, dừng mở rộng rollout và chuyển sang quy trình rollback/mitigation đã định.

## 16. Rollback plan

Rollback cần bao gồm Jaeger binary, config, schema và backend. Chỉ đổi image tag về phiên bản cũ có thể không đủ.

Một rollback plan cần ghi:

- Image digest cũ cho từng role.
- ConfigMap/Secret version cũ.
- Helm values/operator resource cũ.
- Storage schema/index template state.
- Kafka topic/consumer group offsets.
- Dependency data và SPM metrics state.
- Backup/snapshot restore path.
- DNS/Service routing hoặc canary traffic switch.
- Người phê duyệt và điều kiện kích hoạt rollback.

### Các trường hợp rollback khó

- Schema migration đã loại bỏ field mà binary cũ cần.
- Index template mới ghi document mà Query cũ không đọc đúng.
- Cassandra schema đã đổi không tương thích ngược.
- Kafka consumer group offset bị reset hoặc commit vượt record chưa lưu.
- Backend version đã được nâng cấp và không hỗ trợ downgrade in-place.
- Custom Remote Storage API đã đổi contract.

Nếu backend downgrade không được hỗ trợ, rollback Jaeger có thể phải giữ backend mới và dùng adapter/client tương thích, hoặc restore snapshot sang cluster mới. Xác minh điều này trước khi upgrade.

### Rollback không được làm mất trace mới

Trong quá trình rollback, tiếp tục giữ Kafka retention và không xóa queue/topic. Nếu cần chuyển lại Collector/Ingester, xác nhận consumer offsets và duplicate behavior. Nếu dữ liệu đã ghi vào backend mới, đảm bảo Query cũ có thể đọc hoặc có quy trình migrate/restore phù hợp.

## 17. Theo dõi sau nâng cấp

Sau khi rollout hoàn tất, giữ một cửa sổ quan sát đủ dài để bao phủ peak traffic, batch aggregation và retention/rollover events quan trọng.

Theo dõi:

- Jaeger startup warnings và deprecated component warnings.
- OTLP accepted/refused spans.
- Storage write latency, errors và retries.
- Kafka producer errors, consumer lag và rebalances.
- Elasticsearch/OpenSearch bulk failures, shard health, refresh và disk.
- Cassandra timeouts, compaction backlog và dropped mutations.
- Query API latency/error rate.
- Search results và trace completeness.
- Dependency graph freshness.
- SPM metrics availability và label cardinality.
- CPU, memory, goroutines, queue size và restart count.
- TLS/authentication failures và unauthorized access.

### Smoke test định kỳ

Sau rollout, tự động gửi một trace synthetic có Trace ID biết trước và kiểm tra:

1. Collector nhận trace.
2. Trace được lưu trong backend.
3. Query tìm được Trace ID.
4. Trace có đủ span.
5. Search theo service/operation hoạt động.
6. Dependencies/SPM vẫn có dữ liệu nếu được bật.
7. Không có lỗi exporter hoặc storage rejection.

Smoke test phải dùng service/tenant riêng và dữ liệu không nhạy cảm. Xóa dữ liệu test theo retention policy, không reset index production.

## 18. Mẫu compatibility matrix để dùng trong change review

Dùng mẫu dưới đây trong ticket nâng cấp. Điền giá trị thực và đường dẫn tài liệu trước khi triển khai:

~~~text
Change ID:
Current Jaeger version:
Target Jaeger version:
Current image digest:
Target image digest:
Deployment package / chart:
Upgrade guide reviewed:

Component inventory:
- Collector:
- Query:
- Ingester:
- Remote Storage:
- Dependency jobs:
- OTel Collector components:

Backend inventory:
- Elasticsearch / OpenSearch:
- Cassandra:
- Kafka:
- Prometheus:
- ClickHouse:
- Custom storage:

Compatibility checks:
- Binary/runtime:
- Config/component:
- Protocol/API:
- Backend version:
- Schema/index/template:
- Authentication/TLS:
- Retention/rollover:
- Query/search:
- Dependencies/SPM:
- Mixed-version window:

Migration:
- Required schema changes:
- Required config changes:
- Backup/snapshot:
- Restore test:
- Rollback compatibility:

Staging evidence:
- Startup:
- Ingest:
- Read by Trace ID:
- Search:
- Dependencies:
- SPM:
- Kafka:
- Failure/recovery:
- Performance:

Decision: Confirmed / Conditional / Unverified / Unsupported
Approver:
Rollback trigger:
~~~

Không phê duyệt change khi các trường trọng yếu vẫn là Unverified mà chưa có risk acceptance hoặc kế hoạch kiểm chứng.

## 19. Bài thực hành: đọc release notes và kiểm tra tương thích

Mục tiêu: lập compatibility matrix cho một Jaeger upgrade trong môi trường staging.

### Giai đoạn A — Inventory

1. Ghi Jaeger version, image digest và các role.
2. Ghi backend versions, schema/index state và topic configuration.
3. Ghi chart/operator version.
4. Ghi custom components và Remote Storage API version.
5. Lưu config hiện tại, Secret references và effective ports.

### Giai đoạn B — Release notes

1. Chọn Jaeger target release.
2. Đọc release notes của mọi version trung gian cần đi qua.
3. Tìm breaking changes, deprecations và storage changes.
4. Đối chiếu Collector component list.
5. Đối chiếu backend compatibility documentation.
6. Ghi các mục Confirmed, Conditional, Unverified và Unsupported.
7. Xác định schema/config migration cần thiết.

### Giai đoạn C — Staging

1. Khôi phục snapshot hoặc tạo backend test với version tương ứng.
2. Chạy schema migration nếu release yêu cầu.
3. Validate config bằng Jaeger target binary.
4. Khởi chạy từng role theo topology.
5. Gửi trace synthetic.
6. Test read-by-ID và search.
7. Test dependency aggregation và SPM nếu dùng.
8. Test storage outage/retry và Kafka lag nếu có.
9. So sánh kết quả với baseline.

### Giai đoạn D — Rollout và rollback rehearsal

1. Chọn canary role/replica.
2. Áp dụng thứ tự upgrade theo tài liệu của release.
3. Theo dõi các ngưỡng dừng rollout.
4. Thử rollback trên staging.
5. Xác nhận binary cũ có thể đọc schema sau migration.
6. Nếu không thể downgrade, thử restore snapshot vào cluster riêng.
7. Hoàn thiện compatibility matrix và change review.

Kết quả mong đợi: có bằng chứng rõ cho từng lớp tương thích, biết các điều kiện migration và có kế hoạch rollback đã được thử.

## 20. Checklist trước khi phê duyệt upgrade

- [ ] Đã xác định version và digest thực tế của mọi Jaeger role.
- [ ] Đã đọc release notes và upgrade guide của target cùng các version trung gian.
- [ ] Đã kiểm tra breaking changes và deprecations.
- [ ] Đã kiểm tra component list của Jaeger v2 target.
- [ ] Đã validate cấu hình bằng binary đích.
- [ ] Đã xác minh Elasticsearch/OpenSearch/Cassandra/Kafka/Prometheus/ClickHouse versions.
- [ ] Đã phân biệt trace storage, Kafka buffer và SPM metrics backend.
- [ ] Đã kiểm tra schema, index template, keyspace, topic và metric names.
- [ ] Đã xác định migration và backward/forward compatibility.
- [ ] Đã kiểm tra authentication, TLS và permissions.
- [ ] Đã kiểm tra chart/operator compatibility.
- [ ] Đã thử ingest, read-by-ID, search, dependencies và SPM.
- [ ] Đã thử failure/recovery và delivery semantics.
- [ ] Đã benchmark query/write latency bằng workload đại diện.
- [ ] Đã backup và thử restore.
- [ ] Đã xác minh mixed-version rollout nếu cần.
- [ ] Đã lập canary criteria và rollback triggers.
- [ ] Đã có người chịu trách nhiệm theo dõi và phê duyệt.
- [ ] Đã lưu compatibility matrix và bằng chứng vào change record.

## Kết luận

Đọc release notes là bước khởi đầu của nâng cấp, không phải bằng chứng cuối cùng về tương thích. Jaeger v2 có nhiều hợp đồng riêng giữa binary, Collector components, config, protocol, storage adapter, backend version, schema và deployment package. Hãy lập compatibility matrix theo từng thao tác write, read, search và aggregation; xác minh index/schema/topic/metrics/API bằng staging; rồi mới triển khai canary và rollout theo upgrade guide của đúng phiên bản. Một kế hoạch an toàn cần có backup đã thử restore, ngưỡng dừng, rollback xét cả schema và dữ liệu, cùng smoke test bằng Trace ID sau nâng cấp.

## Tài liệu tham khảo

- [Jaeger — Releases and Changelog](https://github.com/jaegertracing/jaeger/releases)
- [Jaeger v2.23 — Upgrade and Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2.23 — Architecture and APIs](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [OpenTelemetry Collector — Components](https://opentelemetry.io/docs/collector/components/)
- [Elasticsearch — Breaking Changes](https://www.elastic.co/guide/en/elasticsearch/reference/current/breaking-changes.html)
- [OpenSearch — Release Notes](https://opensearch.org/docs/latest/version-history/)
- [Apache Cassandra — Release Notes](https://cassandra.apache.org/doc/latest/cassandra/release_notes/)
- [Apache Kafka — Upgrade Guide](https://kafka.apache.org/documentation/#upgrade)
- [Prometheus — Release Notes](https://prometheus.io/docs/prometheus/latest/release/)
