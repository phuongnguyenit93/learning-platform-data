# Kiểm kê tương thích client, plugin, Kibana và tính năng đang dùng

Trước khi nâng cấp Elasticsearch, cần biết đầy đủ những thành phần đang kết nối tới cluster và những tính năng mà hệ thống thực sự sử dụng. Một cluster có thể khởi động thành công sau nâng cấp nhưng ứng dụng vẫn lỗi vì client không tương thích, plugin chưa có bản phù hợp, Kibana lệch phiên bản, API đã bị loại bỏ hoặc một tính năng đang dùng không còn được hỗ trợ ở phiên bản đích.

Kiểm kê tương thích là bước biến một kế hoạch nâng cấp chung thành danh sách công việc có thể kiểm chứng. Kết quả cần trả lời được: hệ thống hiện chạy phiên bản nào; sẽ nâng tới phiên bản nào; client, plugin và integration nào đang phụ thuộc; API và tính năng nào được gọi; mục nào đã deprecated hoặc removed; mục nào cần thay thế, cấu hình lại, reindex hoặc đổi license; ai chịu trách nhiệm và bằng chứng kiểm thử nào xác nhận tương thích.

Bài học này thuộc module **DATABASE_ENGINE_SEARCH_ELASTICSEARCH**. Module hướng dẫn lập chỉ mục, tìm kiếm toàn văn và phân tích dữ liệu document, từ mapping, analyzer, Query DSL và relevance scoring đến aggregation, vector search; đồng thời thực hành quản trị shard, tối ưu truy vấn, bảo mật, sao lưu và kết nối Java hoặc Spring Data Elasticsearch. Trong chương **Nâng cấp và di chuyển**, bài này tập trung vào việc kiểm kê tương thích client, plugin, Kibana và các tính năng đang dùng trước khi chọn đường nâng cấp.

## 1. Mục tiêu và ranh giới kiểm kê

Kiểm kê tương thích có ba mục tiêu:

1. **Xác định trạng thái hiện tại:** phiên bản, topology, client, plugin, Kibana, cấu hình, API và tính năng đang được sử dụng.
2. **Đối chiếu với phiên bản đích:** xác định hỗ trợ, giới hạn, thay đổi mặc định, deprecated API, removed API và điều kiện license.
3. **Tạo kế hoạch xử lý:** nâng thư viện, thay API, thay plugin, sửa cấu hình, di chuyển dữ liệu, kiểm thử và phân công người chịu trách nhiệm.

Phạm vi cần bao gồm cả thành phần nhìn thấy trong cluster lẫn thành phần ở ngoài cluster. Chỉ kiểm tra Elasticsearch node là chưa đủ: ứng dụng Java, Spring Data, Python client, Logstash, Beats/Elastic Agent, Kibana plugin, dashboard, job định kỳ và công cụ vận hành đều có thể phụ thuộc vào hành vi cũ.

### Phân biệt các loại tương thích

| Loại | Câu hỏi cần trả lời |
|---|---|
| Server compatibility | Phiên bản nguồn có đường nâng cấp được hỗ trợ tới phiên bản đích không? |
| Client compatibility | Thư viện client và transport có hỗ trợ phiên bản server đích không? |
| API compatibility | API, request/response, header và semantics có còn được hỗ trợ không? |
| Plugin compatibility | Plugin có bản build đúng phiên bản Elasticsearch hoặc Kibana đích không? |
| Data compatibility | Mapping, index, snapshot, template và dữ liệu cũ có được đọc hoặc chuyển đổi không? |
| Feature compatibility | Query, aggregation, analyzer, script, ILM, vector, SQL/ES|QL và các tính năng khác có còn hoạt động không? |
| Security compatibility | TLS, authentication, authorization, realm, role và API key có hoạt động theo cấu hình mới không? |
| License compatibility | Tính năng có còn nằm trong license hiện tại hoặc yêu cầu thay đổi license không? |
| Operational compatibility | Monitoring, alerting, backup, restore, deployment và automation có tương thích không? |

Một thành phần có thể tương thích ở mức giao thức nhưng không tương thích về tính năng. Ví dụ client gửi được request tới server mới, nhưng API mà ứng dụng gọi đã thay đổi hoặc tính năng đó yêu cầu license khác.

## 2. Chốt phiên bản nguồn và phiên bản đích

Trước khi lập ma trận, phải ghi chính xác phiên bản đang chạy và phiên bản dự kiến nâng cấp. Không dùng nhãn chung như "Elasticsearch 8" nếu cần quyết định tương thích ở cấp minor/patch.

Thu thập tối thiểu:

- Phiên bản Elasticsearch trên từng node.
- Distribution, build flavor và build hash nếu có.
- Phiên bản Kibana.
- Phiên bản Logstash, Beats, Elastic Agent, APM Server hoặc các thành phần Elastic Stack khác.
- Phiên bản client trong từng ứng dụng và job.
- Phiên bản plugin Elasticsearch và plugin Kibana.
- License hiện tại và tính năng đang phụ thuộc license.
- Hệ điều hành, JDK/runtime, container base image và deployment method.
- Phiên bản nguồn, phiên bản đích và các bước trung gian được hỗ trợ.

Kiểm tra phiên bản cluster:

~~~http
GET /
~~~

Kiểm tra phiên bản và role của node:

~~~http
GET _nodes?filter_path=nodes.*.name,nodes.*.version,nodes.*.roles,nodes.*.build_flavor,nodes.*.build_hash
~~~

Mọi node trong cluster phải ở trạng thái phù hợp với giai đoạn nâng cấp. Nếu đang trong rolling upgrade, có thể tạm thời tồn tại nhiều phiên bản node theo đúng quy trình được hỗ trợ; phải ghi rõ đây là trạng thái chuyển tiếp hay trạng thái vận hành ổn định.

### Không tự suy ra đường nâng cấp

Elasticsearch có quy tắc upgrade path theo từng major và từng phiên bản nguồn. Một số đường nâng cấp yêu cầu cluster phải lên bản cuối hoặc bản tối thiểu của major hiện tại trước khi chuyển sang major tiếp theo. Hãy tra tài liệu Upgrade Elasticsearch của đúng phiên bản đích và Upgrade Assistant để xác định bước trung gian.

Không giả định có thể bỏ qua một major version. Không giả định snapshot của phiên bản mới có thể restore ngược về phiên bản cũ. Index được tạo bởi phiên bản mới hơn có thể không mở được trên phiên bản cũ hơn.

Ghi rõ các mốc:

| Mốc | Giá trị cần ghi |
|---|---|
| Source version | Phiên bản Elasticsearch hiện tại |
| Required source baseline | Phiên bản tối thiểu cần đạt trước khi nâng |
| Intermediate version | Phiên bản trung gian bắt buộc nếu có |
| Target version | Phiên bản đích chính xác |
| Kibana target | Phiên bản Kibana tương thích với Elasticsearch đích |
| Client target | Phiên bản thư viện client dự kiến |
| Plugin target | Bản plugin tương ứng với server/Kibana đích |
| Upgrade path evidence | Link tài liệu chính thức và kết quả pre-upgrade check |

## 3. Kiểm kê client và thư viện kết nối

Mỗi ứng dụng hoặc tiến trình kết nối tới Elasticsearch phải có một dòng inventory riêng. Không gộp tất cả client Java vào một mục nếu chúng có phiên bản thư viện, owner hoặc lịch phát hành khác nhau.

### Những loại client cần tìm

- Java API Client: thư viện chính thức hiện đại cho Java.
- Spring Data Elasticsearch và Spring Boot starter.
- Elasticsearch REST High Level Client (HLRC) trong ứng dụng cũ.
- TransportClient trong ứng dụng rất cũ.
- Official clients cho JavaScript/TypeScript, Python, .NET, Go, Ruby, PHP và các ngôn ngữ khác.
- Client tự viết dựa trên HTTP, Apache HttpClient, OkHttp, WebClient hoặc RestTemplate.
- SQL JDBC/ODBC driver và công cụ BI.
- Logstash Elasticsearch output/input plugin.
- Beats, Elastic Agent, APM integration và connector.
- Script quản trị, cron job, ETL, notebook và công cụ migration.

### Cách tìm dependency trong source code

Với Maven:

~~~bash
mvn dependency:tree
~~~

Với Gradle:

~~~bash
./gradlew dependencies --configuration runtimeClasspath
~~~

Với Node.js:

~~~bash
npm ls
~~~

Với Python:

~~~bash
python -m pip freeze
~~~

Tìm các dấu hiệu dùng API hoặc client cũ trong repository:

~~~bash
rg -n "TransportClient|RestHighLevelClient|elasticsearch-rest-high-level-client|elasticsearch-java|ElasticsearchClient" .
~~~

Các lệnh trên chỉ là điểm bắt đầu. Dependency tree không phát hiện được client được tải động, request HTTP tự viết trong script ngoài repository hoặc ứng dụng khác do đội vận hành quản lý. Cần đối chiếu thêm log kết nối, service catalog, deployment manifests, CI/CD và danh sách workload đang chạy.

### Inventory cho từng client

| Trường | Nội dung |
|---|---|
| Application/service | Tên ứng dụng hoặc job |
| Owner | Nhóm chịu trách nhiệm |
| Runtime | Java/JDK, Node.js, Python, .NET hoặc runtime khác |
| Client library | Tên artifact/package và phiên bản |
| Framework | Spring Boot, Spring Data hoặc framework khác |
| Transport | HTTP client, REST, JDBC/ODBC hoặc connector |
| Source cluster | Cluster và phiên bản hiện tại |
| Target cluster | Cluster và phiên bản đích |
| Auth/TLS | Basic, API key, mTLS, CA/truststore |
| API usage | API được gọi và tần suất |
| Feature usage | Query, aggregation, bulk, PIT, vector, SQL... |
| Compatibility evidence | Ma trận tương thích, test, log hoặc tài liệu |
| Required action | Giữ nguyên, nâng client, thay API hoặc viết lại |
| Owner/status | Người xử lý và trạng thái |

### Lưu ý với Java và Spring Data

Kiểm tra cả ba tầng:

1. Phiên bản Spring Boot.
2. Phiên bản Spring Data Elasticsearch thuộc release train tương ứng.
3. Phiên bản Elasticsearch Java API Client hoặc transport được dependency management chọn.

Dùng Spring Boot BOM hoặc dependency management để giữ các thư viện tương thích. Không tự nâng riêng Elasticsearch Java API Client lên một phiên bản ngẫu nhiên rồi giả định Spring Data sẽ hoạt động như trước.

Đối với ứng dụng cũ:

- **TransportClient** đã bị loại bỏ ở các phiên bản Elasticsearch mới; cần chuyển sang REST-based client.
- **RestHighLevelClient** đã deprecated và cần có kế hoạch thay bằng Java API Client theo đường nâng cấp phù hợp.
- Các API Spring Data cũ có thể đã đổi tên, đổi kiểu trả về hoặc thay đổi cách cấu hình client.
- Custom serializer, JsonpMapper, request builder, exception handling và bulk listener cần được kiểm thử lại.
- Các query tự viết qua low-level REST client cần được đối chiếu API version và response schema.

Không chỉ kiểm tra ứng dụng có compile. Phải chạy integration test để xác minh request thực tế, mapping, kết quả tìm kiếm, bulk partial failure, timeout và xác thực.

### Quy tắc tương thích client

Client chính thức thường có chính sách tương thích theo major/minor riêng. Một client có thể giao tiếp với server mới hơn trong một số phạm vi nhưng không hiểu tính năng mới hoặc không hỗ trợ response mới. Đọc chính sách compatibility của đúng thư viện và phiên bản; không suy ra tương thích chỉ vì endpoint trả HTTP 200.

REST API compatibility mode nếu được phiên bản hỗ trợ có thể giúp một số client cũ hoạt động trong giai đoạn chuyển tiếp. Đây không phải giải pháp lâu dài cho API đã bị loại bỏ và không bảo đảm mọi request, response hoặc tính năng đều tương thích.

## 4. Kiểm kê Elasticsearch plugin

Plugin có thể bổ sung analyzer, tokenizer, token filter, ingest processor, repository, mapper hoặc tính năng tích hợp. Một plugin không tương thích có thể ngăn node khởi động hoặc làm index không mở được.

### Thu thập danh sách plugin

Từ API:

~~~http
GET _cat/plugins?v
~~~

Chi tiết theo node:

~~~http
GET _nodes/plugins?filter_path=nodes.*.name,nodes.*.version,nodes.*.plugins.name,nodes.*.plugins.version,nodes.*.plugins.description
~~~

Từ từng máy chủ/node, có thể dùng plugin CLI:

~~~bash
bin/elasticsearch-plugin list
~~~

Không chỉ kiểm tra một node. Trong cluster nhiều node, plugin cần được cài trên đúng các node có role và workload sử dụng nó. Ghi lại plugin name, version, node, mục đích, index/field/pipeline phụ thuộc và nguồn phát hành.

### Phân loại plugin

| Nhóm | Ví dụ | Câu hỏi tương thích |
|---|---|---|
| Analysis | ICU, Kuromoji, phonetic, synonym-related extension | Analyzer/tokenizer có giữ hành vi và index cũ không? |
| Ingest | Attachment hoặc processor bên thứ ba | Processor còn được hỗ trợ và mapping output có đổi không? |
| Repository | S3, Azure, GCS hoặc repository plugin | Snapshot repository có đọc/ghi được sau nâng cấp không? |
| Mapper | Plugin thêm field type hoặc mapper | Index cũ có mở được và query có giữ semantics không? |
| Security/integration | Authentication realm hoặc extension | API và cấu hình security có còn hợp lệ không? |
| Observability | Plugin metrics hoặc monitoring | Dashboard/metric pipeline có còn nhận dữ liệu không? |

Plugin Elasticsearch thường phải được build cho đúng phiên bản Elasticsearch đích. Kiểm tra ma trận tương thích và artifact chính thức của plugin; không giả định plugin cũ sẽ tự chạy với server mới. Plugin cài trên node phải được triển khai đồng nhất theo yêu cầu của cluster.

### Kiểm kê plugin không còn cần thiết

Một số plugin có thể đã được thay thế bằng tính năng tích hợp sẵn, component khác hoặc pipeline xử lý ở tầng ứng dụng. Ghi lại:

- Plugin nào đang được index settings tham chiếu?
- Analyzer hoặc tokenizer nào đang dùng plugin?
- Ingest pipeline nào gọi processor của plugin?
- Repository snapshot nào phụ thuộc plugin?
- Script, query hoặc mapping nào cần plugin?
- Có thể thay bằng tính năng built-in không?
- Thay thế có làm thay đổi token stream, dữ liệu hoặc kết quả truy vấn không?

Nếu bỏ plugin cung cấp analyzer đã dùng để index dữ liệu, việc gỡ plugin có thể làm index không mở được hoặc không thể tạo analyzer tương ứng. Cần giữ plugin cho tới khi index đã được chuyển sang mapping/analyzer mới và reindex hoàn tất.

## 5. Kiểm kê Kibana và Kibana plugin

Kibana là một phần của Elastic Stack và có quan hệ tương thích phiên bản chặt với Elasticsearch. Khi nâng cấp, cần lập kế hoạch cho cả hai, thường dùng cùng phiên bản release để tránh trạng thái không được hỗ trợ.

### Thông tin cần kiểm kê

- Phiên bản Kibana và Elasticsearch.
- Custom Kibana plugin và phiên bản từng plugin.
- Data views (trước đây gọi là index patterns).
- Saved searches, dashboards, visualizations và maps.
- Alerting rules, connectors, actions và destinations.
- Reporting jobs và lịch báo cáo.
- Machine Learning jobs, data frame transforms hoặc transforms.
- Spaces, role mappings, feature controls và security settings.
- Fleet policies, Elastic Agent integrations và package versions.
- Plugin tự phát triển, API Kibana mà plugin gọi và các dependency Node.js.
- Saved objects cần export/import hoặc cần migration.

Kiểm tra phiên bản Kibana qua Status API:

~~~http
GET /api/status
~~~

Khi gọi Kibana API, một số endpoint yêu cầu header chống CSRF, ví dụ:

~~~http
kbn-xsrf: true
~~~

Danh sách plugin có thể xem bằng CLI trên máy Kibana:

~~~bash
bin/kibana-plugin list
~~~

Có thể kiểm kê bằng Kibana UI trong Stack Management, Integrations, Fleet, Rules and Connectors, Saved Objects và Upgrade Assistant. Tên menu có thể thay đổi theo phiên bản và license.

### Kibana plugin

Custom plugin cần được build và kiểm tra theo đúng phiên bản Kibana đích. Plugin có thể phụ thuộc vào internal APIs hoặc package không có cam kết tương thích giữa các phiên bản. Ghi rõ:

- Plugin ID, version, package và nguồn.
- Phiên bản Kibana mà plugin hỗ trợ.
- Các API Kibana mà plugin gọi.
- Các dependency Node.js và build tool.
- UI route, saved object type và migration hook.
- Tình trạng maintain và người chịu trách nhiệm.
- Kết quả build, cài đặt và smoke test trên Kibana đích.

Không copy nguyên thư mục plugin từ Kibana cũ sang bản mới nếu tài liệu plugin yêu cầu build/cài đặt lại. Plugin chưa có bản tương thích phải được xem là blocker cho tính năng phụ thuộc.

### Saved objects và dashboard

Kibana lưu dashboard, visualization, data view, alerting rule và nhiều cấu hình dưới dạng saved objects. Khi nâng cấp:

- Export saved objects theo space hoặc nhóm cần thiết.
- Kiểm tra object có reference tới data view, index, field hoặc plugin không.
- Kiểm tra migration và import conflict.
- Kiểm tra dashboard sau khi index mapping thay đổi.
- Xác minh alerting rule và connector có chạy đúng.
- Giữ bản export và kế hoạch rollback theo quy trình.

Không sửa trực tiếp index nội bộ của Kibana để "di chuyển" saved objects. Dùng API hoặc UI export/import và quy trình nâng cấp được hỗ trợ. Một số saved object được migrate tự động khi Kibana khởi động; cần backup và thử trên môi trường staging trước.

## 6. Kiểm kê API và giao thức đang được sử dụng

Một thư viện có thể tương thích nhưng ứng dụng vẫn phụ thuộc API đã deprecated hoặc removed. Cần tìm cả API được gọi trong source code lẫn API phát sinh từ dashboard, connector và automation.

### Nhóm API cần rà soát

- Document APIs: Index, Get, Update, Delete, Bulk.
- Search APIs: Search, Count, Explain, Validate, Profile, PIT, search_after.
- Mapping/settings: put mapping, index settings, templates, aliases.
- Aggregation: bucket, metric, pipeline aggregation.
- Ingest: ingest pipeline, simulate, enrich.
- Lifecycle: ILM, data streams, rollover, shrink, force merge.
- Snapshot/restore và repository.
- Security: users, roles, API keys, realms, role mappings.
- Cluster/node APIs và cat APIs.
- Remote cluster, CCS và CCR.
- SQL, JDBC/ODBC và ES|QL.
- Vector search, kNN, semantic search, inference và rank features.
- Transform, rollup hoặc các tính năng analytics cũ.
- Script, stored script và Painless contexts.

### Tìm API cũ trong source

Tìm request path, tên class, method và header trong source code, cấu hình, dashboard export và script vận hành. Không chỉ tìm tên class client vì request có thể được tạo bằng URL hoặc string động.

Các pattern cần quan tâm:

- Endpoint cũ hoặc alias API đã deprecated.
- Field request/response đã đổi tên hoặc đổi kiểu.
- Default behavior thay đổi.
- Query hoặc aggregation đã đổi semantics.
- Authentication header hoặc security API thay đổi.
- API bị giới hạn bởi license hoặc privilege mới.
- API bị thay thế bởi API mới.

### Kiểm tra deprecation từ Elasticsearch

Elasticsearch cung cấp Deprecation Info API:

~~~http
GET /_migration/deprecations
~~~

API trả về các vấn đề deprecated được phát hiện trong cluster, tùy phiên bản và phạm vi kiểm tra. Kết quả cần được lưu cùng phiên bản nguồn và xử lý theo từng mục.

Kết quả deprecation không phải danh sách đầy đủ mọi API mà ứng dụng gọi. Nó không thể phát hiện mọi request hiếm, request chỉ chạy theo lịch, code path chưa được kích hoạt hoặc API được gọi từ client ngoài cluster. Phải kết hợp source scan, log, Kibana Upgrade Assistant và kiểm thử chức năng.

### Kibana Upgrade Assistant

Dùng Upgrade Assistant để rà soát các deprecation và thay đổi liên quan tới Elasticsearch/Kibana theo phiên bản. Ghi lại từng cảnh báo, index hoặc saved object bị ảnh hưởng, khuyến nghị xử lý và trạng thái đã xác minh.

Không đánh dấu cảnh báo là hoàn tất chỉ vì nó đã biến mất khỏi giao diện. Lưu bằng chứng như request test, mapping mới, dashboard test hoặc kết quả reindex.

## 7. Kiểm kê tính năng và cấu hình Elasticsearch

Một bản nâng cấp có thể giữ API nhưng thay đổi cách tính năng hoạt động, giới hạn, default setting hoặc yêu cầu license. Cần kiểm kê các tính năng thực sự đang được dùng, không chỉ các tính năng đã bật.

### Index, mapping và template

Thu thập:

~~~http
GET _cat/indices?v
~~~

~~~http
GET _cat/aliases?v
~~~

~~~http
GET _cat/data_streams?v
~~~

~~~http
GET _index_template
~~~

~~~http
GET _component_template
~~~

~~~http
GET _template
~~~

Đánh giá:

- Field type có bị deprecated hoặc thay đổi không?
- Dynamic mapping và dynamic templates có tạo field mới ngoài dự kiến không?
- Index template legacy có cần chuyển sang composable templates không?
- Alias, write index và data stream có đúng semantics không?
- Mapping có dùng field type từ plugin không?
- Có field vượt giới hạn hoặc cấu hình index không còn hỗ trợ không?
- Index cũ có cần reindex để sử dụng feature hoặc format mới không?

### Analyzer và normalizer

Kiểm kê analyzer, tokenizer, character filter và token filter:

- Analyzer built-in và custom.
- Plugin cung cấp tokenizer/filter.
- Synonym inline, file-based hoặc synonym sets.
- Index analyzer và search analyzer.
- Normalizer của keyword field.
- Analyzer dùng trong template và index pattern.
- Analyzer được ứng dụng gọi trực tiếp qua Analyze API.

Thay đổi analyzer ở index time có thể làm thay đổi token stream. Nếu phiên bản đích hoặc plugin tạo kết quả khác, cần chạy golden corpus và lên kế hoạch reindex. Không được coi nâng cấp server là bằng chứng tokenization vẫn giống trước.

### Query DSL, aggregation và scripting

Liệt kê query và aggregation được ứng dụng dùng thường xuyên:

- Bool, match, multi_match, phrase, fuzzy, wildcard, regexp.
- Nested, parent/child, geo và range.
- Terms, date histogram, composite và pipeline aggregations.
- Runtime fields và script fields.
- Painless scripts, stored scripts và script contexts.
- Highlight, suggest, rescore và search pipelines.

Đánh giá cả cú pháp và semantics. Một query vẫn parse được nhưng có thể thay đổi score, thứ tự kết quả, precision hoặc hiệu năng sau khi nâng cấp.

### Vector và semantic search

Nếu có vector search, ghi lại:

- Kiểu field vector và dimension.
- Similarity metric.
- HNSW/indexing settings.
- kNN query và filter behavior.
- Quantization hoặc cấu hình tối ưu vector.
- Inference endpoint/model và phiên bản model.
- Hybrid search, rank fusion và search pipeline.
- License, hardware và giới hạn tài nguyên.

Kiểm tra phiên bản đích hỗ trợ đúng kiểu vector, API và inference integration đang dùng. Với vector index, cần đo lại recall, latency, indexing throughput và dung lượng sau migration; không chỉ kiểm tra request thành công.

### Lifecycle, snapshot và ingest

Kiểm kê:

~~~http
GET _ilm/policy
~~~

~~~http
GET _ingest/pipeline
~~~

~~~http
GET _snapshot
~~~

~~~http
GET _cluster/settings?include_defaults=true&flat_settings=true
~~~

Đánh giá ILM policy, SLM policy, rollover, data stream lifecycle, ingest pipeline, enrich policy, snapshot repository và secure settings. Một số cấu hình repository hoặc integration cần plugin, credential hoặc quyền hệ thống ở phiên bản đích.

Khi thu thập pipeline hoặc settings, rà soát và che secret, token, endpoint nội bộ hoặc thông tin nhạy cảm trước khi đưa vào báo cáo inventory.

### Security và license

Kiểm kê:

- Authentication realm: native, LDAP, Active Directory, SAML, OIDC hoặc PKI.
- Role, role mapping và index privilege.
- API key, service account và credential rotation.
- TLS CA, node certificate, HTTP certificate và client certificate.
- Audit logging và security policy.
- Document/field level security nếu sử dụng.
- License hiện tại và tính năng phụ thuộc license.

Không export hoặc lưu password, private key hay API key dạng rõ vào tài liệu kiểm kê. Chỉ ghi loại credential, owner, vị trí secret manager, ngày hết hạn và cách kiểm thử.

## 8. Kiểm kê integration ngoài cluster

Một cluster Elasticsearch thường nằm trong hệ sinh thái gồm nhiều dịch vụ. Các integration có thể hỏng sau nâng cấp dù client chính vẫn hoạt động.

Kiểm kê tối thiểu:

| Integration | Nội dung cần kiểm tra |
|---|---|
| Logstash | Phiên bản, input/output plugin, pipeline config, template và authentication |
| Beats/Elastic Agent | Phiên bản agent, integration package, ingest pipeline và data stream |
| APM | Agent version, intake endpoint, authentication và index template |
| Kafka/CDC | Connector, serialization, event schema, offset và retry |
| Snapshot object storage | S3/Azure/GCS plugin, IAM, repository settings và restore |
| LDAP/AD/SAML/OIDC | Realm config, certificate, metadata, role mapping và redirect |
| Proxy/load balancer | TLS termination, path prefix, idle timeout, headers và routing |
| Monitoring/alerting | Metric names, exporters, dashboards, alert rules và webhook |
| BI/JDBC/ODBC | Driver, SQL compatibility, authentication và query behavior |
| Custom ETL/jobs | Runtime, client, API, schedule và data transformation |

Với mỗi integration, xác định phiên bản hiện tại, phiên bản đích, protocol, authentication, owner và test evidence. Một integration không có owner hoặc không xác định được lịch chạy là rủi ro vì lỗi có thể chỉ xuất hiện sau nhiều ngày.

## 9. Kiểm tra license và tính năng phụ thuộc

Không phải mọi tính năng đều có cùng điều kiện license ở mọi phiên bản hoặc distribution. Khi nâng cấp, một tính năng có thể:

- Chuyển từ beta/experimental sang trạng thái khác.
- Được thêm vào distribution hoặc license tier khác.
- Thay đổi giới hạn sử dụng.
- Đổi API hoặc cách cấu hình.
- Bị deprecated hoặc removed.
- Được thay bằng tính năng khác.

Tạo bảng riêng:

| Feature | Đang dùng ở đâu | License hiện tại | Điều kiện target | Bằng chứng |
|---|---|---|---|---|
| Security realm | Cluster auth | Ghi tier hiện tại | Đối chiếu release/license docs | Login test |
| Alerting/connectors | Kibana spaces | Ghi tier hiện tại | Đối chiếu feature matrix | Rule test |
| Machine Learning | ML jobs | Ghi tier hiện tại | Đối chiếu target tier | Job validation |
| Vector/inference | Search pipeline | Ghi tier hiện tại | Đối chiếu feature/version | Recall/latency test |
| Cross-cluster | Remote clusters | Ghi tier hiện tại | Đối chiếu target | CCS/CCR test |

Không suy đoán license chỉ từ tên tính năng hoặc từ việc API hiện tại trả kết quả. Xác minh license đang áp dụng và tài liệu chính thức cho phiên bản đích.

## 10. Lập ma trận tương thích

Ma trận tương thích là đầu ra quan trọng nhất của bước inventory. Mỗi dependency hoặc feature phải có trạng thái và hành động rõ ràng.

Các trạng thái đề xuất:

- **SUPPORTED:** phiên bản đích được tài liệu chính thức xác nhận hỗ trợ và test cần thiết đã pass.
- **SUPPORTED_WITH_LIMITS:** hoạt động nhưng có giới hạn, thay đổi cấu hình hoặc điều kiện cần ghi rõ.
- **DEPRECATED:** vẫn còn hoạt động nhưng đã có cảnh báo; cần lên kế hoạch thay thế.
- **REMOVED:** không còn trong phiên bản đích; phải thay thế hoặc loại bỏ trước khi nâng.
- **INCOMPATIBLE:** không thể dùng với phiên bản đích.
- **UNKNOWN:** chưa có tài liệu hoặc bằng chứng đủ để kết luận.
- **NOT_USED:** đã xác minh không có workload nào dùng.

Ví dụ ma trận:

| Thành phần | Current | Target requirement | Trạng thái | Hành động |
|---|---|---|---|---|
| Spring Boot service A | Version hiện tại | Boot/Data release tương thích target | UNKNOWN | Kiểm tra BOM và integration test |
| Java REST High Level Client | Client cũ | Java API Client | DEPRECATED | Lập kế hoạch chuyển API |
| TransportClient | Client legacy | REST-based client | REMOVED/INCOMPATIBLE tùy target | Viết lại transport |
| Elasticsearch plugin X | Plugin cũ | Build đúng ES target | UNKNOWN | Kiểm tra release của vendor |
| Kibana | Version hiện tại | Cùng version release với ES target | UNKNOWN | Lập kế hoạch nâng đồng bộ |
| Kibana custom plugin Y | Plugin cũ | Build đúng Kibana target | UNKNOWN | Build và smoke test |
| Analyzer dùng plugin | Analyzer hiện tại | Plugin/analyzer được hỗ trợ | UNKNOWN | Analyze corpus và reindex nếu cần |
| Dashboard/report | Saved objects cũ | Saved object migration hỗ trợ | UNKNOWN | Export, import và regression test |
| Search API | Request cũ | API còn hỗ trợ | UNKNOWN | Deprecation scan và contract test |
| Snapshot repository | Repository hiện tại | Plugin/credential tương thích | UNKNOWN | Snapshot và restore drill |

Không đánh dấu SUPPORTED chỉ vì tài liệu nói client có thể kết nối. Cần kiểm tra tính năng cụ thể và luồng nghiệp vụ quan trọng.

### Phân loại mức độ rủi ro

| Mức | Tiêu chí | Quyết định |
|---|---|---|
| Blocker | Thành phần không tương thích, API removed, không có plugin thay thế hoặc không restore được dữ liệu | Không nâng production cho tới khi xử lý |
| High | Có thể mất dữ liệu, mất tính năng nghiệp vụ, sai kết quả hoặc lỗi bảo mật | Cần remediation và kiểm thử bắt buộc |
| Medium | Cần thay cấu hình, nâng thư viện hoặc thay đổi hành vi có kiểm soát | Có owner và test trước cutover |
| Low | Không ảnh hưởng hoặc chỉ cần cập nhật tài liệu/giám sát | Xử lý theo kế hoạch phát hành |

Một mục UNKNOWN có thể là rủi ro cao nếu liên quan đến dữ liệu, bảo mật hoặc luồng nghiệp vụ cốt lõi. Không tự chuyển UNKNOWN thành LOW vì chưa có lỗi quan sát được.

## 11. Mẫu phiếu inventory cho từng thành phần

Có thể dùng mẫu sau cho mỗi client, plugin, integration hoặc feature:

~~~text
Component ID:
Component type:
Name:
Owner/team:
Current version:
Target version:
Runtime/environment:
Connection endpoint:
Authentication/TLS:
Elasticsearch/Kibana source version:
Target version:
API or feature usage:
Index/data dependency:
Plugin/dependency:
License requirement:
Deprecation/removed notices:
Official compatibility reference:
Test evidence:
Risk level:
Compatibility status:
Required change:
Migration owner:
Target completion date:
Rollback/mitigation:
Notes:
~~~

Với mỗi kết luận, lưu link tài liệu chính thức và phiên bản tài liệu. Tránh ghi một link chung tới trang tài liệu mới nhất vì nội dung có thể đổi; ưu tiên trang documentation/release notes của đúng target version.

## 12. Quy trình thu thập inventory theo thứ tự

Thực hiện kiểm kê theo các bước sau:

1. **Chốt source và target:** xác nhận phiên bản chính xác, distribution, upgrade path và bước trung gian.
2. **Liệt kê workload:** ứng dụng, job, connector, BI, automation và người dùng Kibana.
3. **Thu thập client dependency:** package, artifact, runtime, transport và phiên bản.
4. **Thu thập server/plugin:** plugin theo từng node, index settings, templates, pipelines và cluster settings.
5. **Thu thập Kibana:** version, plugin, saved objects, dashboard, alerting, Fleet và integrations.
6. **Thu thập API usage:** source scan, deprecation API, logs và job schedule.
7. **Thu thập feature usage:** mapping, analyzer, query, aggregation, scripts, vector, lifecycle, security và snapshot.
8. **Đối chiếu license:** xác định tier hiện tại và target.
9. **Lập ma trận:** trạng thái tương thích, rủi ro, owner và action.
10. **Xác minh bằng test:** compile, contract test, integration test, dashboard test, snapshot/restore và performance regression.
11. **Chốt blocker:** mọi mục REMOVED, INCOMPATIBLE hoặc UNKNOWN có rủi ro cao phải có hướng xử lý trước production.
12. **Đóng băng inventory:** lưu ngày kiểm kê, source version, target version và người xác nhận để dùng làm baseline.

Nên thực hiện kiểm kê ở môi trường production-like nhưng dùng tài khoản read-only khi thu thập. Một số API yêu cầu privilege quản trị; nếu không có quyền, ghi rõ dữ liệu chưa thu thập được và yêu cầu owner có quyền cung cấp kết quả. Không cấp quyền cluster rộng chỉ để tiện inventory.

## 13. Xây dựng test plan theo từng lớp

Sau khi có ma trận, chuyển mỗi mục rủi ro thành test cụ thể.

### Client contract test

- Kết nối tới cluster đích bằng client target.
- Xác thực TLS và credential.
- Index, get, update, delete và bulk.
- Kiểm tra bulk item failure và retry.
- Search, sort, pagination, aggregation.
- PIT/search_after nếu ứng dụng sử dụng.
- Kiểm tra error mapping, timeout và retry semantics.

### Plugin test

- Node khởi động với plugin target.
- Mọi node cần thiết có cùng plugin version.
- Index chứa analyzer hoặc field type plugin vẫn mở được.
- Analyze API cho token stream giống expected corpus.
- Ingest processor và repository plugin hoạt động.
- Plugin không làm thay đổi mapping/query ngoài dự kiến.

### Kibana test

- Kibana target kết nối đúng Elasticsearch target.
- Saved objects được migrate/import.
- Data views và field list đúng.
- Dashboard và visualization hiển thị đúng.
- Alerting rule, connector và reporting hoạt động.
- Custom plugin được cài đặt và smoke test.
- Fleet policy và agent integration gửi dữ liệu đúng.

### Feature/data test

- Query và aggregation trả kết quả đúng.
- Analyzer/normalizer/synonym giữ hành vi mong đợi.
- Mapping và templates tạo index mới đúng.
- ILM/SLM, data stream và rollover hoạt động.
- Snapshot và restore thành công.
- Security role, realm và API key hoạt động.
- Vector recall, search relevance và latency nằm trong ngưỡng.

### Performance và vận hành

- So sánh p50/p95/p99.
- Đo indexing throughput và bulk failure rate.
- Theo dõi heap, CPU, disk và thread pool.
- Kiểm tra alert, monitoring và log.
- Kiểm tra backup window, recovery time và rollback.

## 14. Snapshot, restore và khả năng quay lui

Inventory phải ghi lại snapshot repository, plugin phụ thuộc, lịch snapshot, retention và feature state cần backup.

Trước khi nâng cấp:

- Xác nhận snapshot gần nhất hoàn tất.
- Xác minh repository truy cập được từ mọi node liên quan.
- Chạy restore drill trên cluster thử nghiệm.
- Kiểm tra feature states và dữ liệu Kibana cần bảo vệ.
- Ghi rõ snapshot được tạo bởi phiên bản nào.
- Đối chiếu quy tắc tương thích snapshot/restore của phiên bản đích.

Snapshot không phải công cụ downgrade. Không thể mặc định restore snapshot của cluster mới vào cluster cũ hơn. Nếu cần rollback sau khi đã ghi dữ liệu vào cluster mới, phải có chiến lược riêng như giữ cluster cũ, dual-write có kiểm soát, replay từ nguồn chuẩn hoặc cutover theo cửa sổ ghi.

Index được tạo hoặc nâng cấp bởi phiên bản mới có thể không mở được trên phiên bản cũ. Vì vậy, kế hoạch rollback cần xác định rõ dữ liệu phát sinh sau cutover được giữ và phát lại như thế nào.

## 15. Các dấu hiệu inventory chưa đầy đủ

Kiểm kê chưa sẵn sàng để phê duyệt nếu có một trong các tình huống:

- Không biết ứng dụng nào đang kết nối cluster.
- Không có owner cho client hoặc plugin.
- Không biết version thực tế của dependency runtime.
- Chỉ kiểm tra một node trong cluster nhiều node.
- Không có danh sách plugin hoặc custom analyzer.
- Không biết Kibana plugin và saved objects nào đang được dùng.
- Không kiểm tra job chạy theo lịch hoặc script ngoài repository.
- Không có kết quả deprecation scan.
- Không biết feature nào phụ thuộc license.
- Không xác minh snapshot và restore.
- Có mục UNKNOWN ở nhóm blocker/high mà chưa có kế hoạch.
- Không có test evidence cho luồng nghiệp vụ quan trọng.

Không nên dùng số lượng mục inventory làm tiêu chí duy nhất. Một danh sách dài nhưng không có owner, phiên bản, bằng chứng và action vẫn chưa giúp giảm rủi ro nâng cấp.

## 16. Checklist hoàn tất kiểm kê tương thích

- [ ] Đã chốt source version, target version và upgrade path chính thức.
- [ ] Đã liệt kê mọi ứng dụng, job, connector và công cụ kết nối.
- [ ] Đã ghi phiên bản client, runtime, framework và transport.
- [ ] Đã xác định client deprecated hoặc removed.
- [ ] Đã thu thập plugin từ tất cả node Elasticsearch.
- [ ] Đã xác định plugin có bản tương thích với target.
- [ ] Đã ghi phiên bản Kibana và custom Kibana plugin.
- [ ] Đã kiểm kê saved objects, dashboard, alert, reporting và Fleet.
- [ ] Đã chạy deprecation scan và Upgrade Assistant.
- [ ] Đã kiểm kê mapping, templates, analyzer, normalizer và synonym.
- [ ] Đã kiểm kê query, aggregation, scripts, vector và API usage.
- [ ] Đã kiểm kê ILM/SLM, ingest pipeline, data stream và snapshot repository.
- [ ] Đã kiểm tra security realm, TLS, role, API key và license.
- [ ] Đã kiểm kê integration ngoài cluster.
- [ ] Đã lập ma trận SUPPORTED/DEPRECATED/REMOVED/UNKNOWN.
- [ ] Mỗi blocker/high risk có owner và remediation.
- [ ] Có test plan cho client, plugin, Kibana và feature.
- [ ] Snapshot/restore và rollback đã được diễn tập.
- [ ] Inventory có ngày cập nhật, target version và bằng chứng tài liệu.

Kiểm kê tương thích giúp phát hiện rủi ro trước khi thay đổi cluster. Hãy đối chiếu từng client, plugin, Kibana extension, API và tính năng với phiên bản đích; phân loại rõ phần được hỗ trợ, phần deprecated, phần đã removed và phần chưa có bằng chứng. Khi mỗi mục có owner, hành động, test evidence và phương án dữ liệu/rollback, nhóm vận hành mới có thể quyết định nâng cấp với phạm vi ảnh hưởng đã biết.

