# Search engine

Search engine là hệ thống lập chỉ mục và truy vấn dữ liệu, thường được dùng để tìm kiếm toàn văn, lọc, phân tích, gợi ý và tổng hợp dữ liệu ở quy mô lớn. Các nền tảng như Elasticsearch, OpenSearch, Apache Solr và dịch vụ search được quản lý trên cloud thường nhận dữ liệu từ ứng dụng, database, message queue, log pipeline hoặc crawler; sau đó chuẩn hóa, phân tích và lưu thành index để phục vụ truy vấn.

Trong quản lý data-store attack surface, search engine là một bản sao dữ liệu có thể chứa thông tin nhạy cảm và có nhiều đường truy cập. Rủi ro không chỉ nằm ở REST API hoặc cổng transport: còn có cluster membership, dashboard, ingest pipeline, connector, plugin, script, snapshot repository, replica, cross-cluster connection, cloud control plane và ứng dụng hiển thị kết quả tìm kiếm. Một index không được public vẫn có thể bị truy cập qua workload có network path hoặc credential quá quyền; một tài khoản chỉ được phép tìm kiếm vẫn có thể trích xuất lượng lớn dữ liệu nếu query, pagination và export không được giới hạn.

Mục tiêu là kiểm kê cluster, node, endpoint, index, alias, data stream, consumer, ingest source, identity, network path, plugin, snapshot và replica. Cần bảo vệ control plane và data plane, giới hạn quyền theo index/action, phân tách tenant, kiểm soát dữ liệu được index, hạn chế query tốn tài nguyên, quản lý backup/replication và theo dõi thay đổi. Inventory phải liên kết search resource với ứng dụng, dữ liệu nguồn, owner, classification, endpoint, engine/version, security policy và bằng chứng xác minh.

## 1. Search engine là gì?

Search engine lưu một biểu diễn đã được lập chỉ mục của dữ liệu để tìm kiếm và phân tích hiệu quả. Dữ liệu thường được chia thành index, shard, replica hoặc collection tùy sản phẩm. Khi nhận document, engine có thể áp dụng mapping, analyzer, tokenizer, ingest processor và pipeline trước khi ghi dữ liệu vào storage.

Các trường hợp sử dụng phổ biến:

- Tìm kiếm sản phẩm, bài viết, hồ sơ hoặc tài liệu.
- Tìm kiếm log, event, trace và dữ liệu observability.
- Tìm kiếm nội dung nội bộ hoặc tài liệu doanh nghiệp.
- Phân tích hành vi, tổng hợp và dashboard.
- Gợi ý, autocomplete, ranking và semantic/vector search.
- Lập chỉ mục dữ liệu từ database, object storage, crawler hoặc message stream.

Search engine thường không phải nguồn dữ liệu gốc. Tuy nhiên, index có thể chứa bản sao đầy đủ hoặc một phần dữ liệu từ hệ thống nguồn, bao gồm thông tin cá nhân, tài chính, nội dung nội bộ, token vô tình bị index hoặc trường chỉ dùng cho vận hành. Vì vậy, cần áp dụng phân loại và kiểm soát truy cập theo độ nhạy cảm của dữ liệu đã index, không chỉ theo nhãn của hệ thống nguồn.

## 2. Search engine nằm ở đâu trong data-store attack surface?

Search engine kết nối nhiều lớp của hệ thống:

| Thành phần | Vai trò | Rủi ro cần xem xét |
|---|---|---|
| REST/API endpoint | Nhận query, index, update và quản trị | Public exposure, auth bypass, excessive query |
| Transport/cluster endpoint | Node-to-node communication | Unauthorized node access, cluster compromise |
| Cluster manager/master | Quản lý cluster state và phân bổ shard | Privileged control, quorum/configuration failure |
| Data node | Lưu shard và xử lý query/indexing | Data exposure, disk/resource exhaustion |
| Ingest node/pipeline | Chuẩn hóa và biến đổi document | Processor abuse, data poisoning, external fetch |
| Coordinating node | Nhận query và phân phối đến shard | Query abuse, resource exhaustion |
| Dashboard/admin UI | Quản trị, khám phá dữ liệu và tạo visualization | Privileged session, tenant leakage |
| Connector/ingestion agent | Đưa dữ liệu từ nguồn vào index | Credential exposure, overcollection |
| Plugin/extension | Mở rộng query, analysis hoặc integration | Code execution in process, supply-chain risk |
| Snapshot repository | Lưu backup và snapshot | Public/share exposure, restore tampering |
| Replica/cross-cluster link | Sao chép hoặc truy vấn cluster khác | Data duplication, trust expansion |
| Search application | Hiển thị kết quả cho người dùng | Authorization gap, stored XSS, data leakage |

Một search flow có thể đi từ browser đến API gateway, search service, coordinating node, data nodes và object storage; luồng ingestion có thể đi từ database hoặc Kafka qua connector, ingest pipeline rồi đến index. Hãy kiểm kê cả hai chiều: dữ liệu đi vào search engine và kết quả đi ra khỏi nó.

## 3. Control plane và data plane

Search engine thường có các hoạt động quản trị và truy vấn dữ liệu tách biệt:

- **Control plane:** tạo/xóa cluster, thay node, cập nhật cấu hình, index template, mapping, role, plugin, snapshot repository, certificate và replication.
- **Data plane:** search, get, index, update, delete, bulk ingest, aggregation, scroll, export và các thao tác trên document.

Một principal chỉ cần query một index không cần quyền tạo role, cài plugin, sửa cluster settings hoặc snapshot toàn cluster. Ngược lại, quyền quản trị cluster có thể cho phép thay đổi bảo mật và tiếp cận nhiều dữ liệu hơn quyền ứng dụng thông thường.

```mermaid
flowchart TD
    O[Operator / CI-CD Identity] --> C[Cloud or Search Control Plane]
    C --> G[Cluster Configuration / Roles / Plugins]
    A[Application Workload Identity] --> API[Search API Endpoint]
    API --> Q[Coordinating Node]
    Q --> D1[Data Node / Shards]
    Q --> D2[Data Node / Replicas]
    I[Source Systems / Connectors] --> P[Ingest Pipeline]
    P --> D1
    D1 --> S[Snapshot Repository]
    C --> L[Audit / Monitoring]
    API --> L
```

Không dùng quyền cluster-admin hoặc cloud-admin cho workload chỉ cần search. Tách quyền quản trị hạ tầng, security administration, index management, ingestion và query theo nhiệm vụ.

## 4. Cluster architecture và node roles

Search cluster có thể gồm nhiều node với vai trò khác nhau. Một số nền tảng gộp nhiều vai trò vào cùng node; các triển khai lớn thường tách node để cô lập tài nguyên và quyền vận hành.

| Node role | Chức năng | Rủi ro cần xem xét |
|---|---|---|
| Cluster manager/master eligible | Duy trì cluster state, bầu leader và quản lý topology | Quyền quản trị cao, quorum và node discovery |
| Data node | Lưu shard và thực thi query/index operation | Dữ liệu nhạy cảm, disk/CPU/memory pressure |
| Ingest node | Chạy pipeline xử lý document | Processor phức tạp, parsing và external access |
| Coordinating node | Điều phối query và kết quả giữa shard | Query fan-out và resource exhaustion |
| ML/transform node | Chạy inference, transform hoặc tác vụ chuyên biệt | Model/artifact, plugin và resource usage |
| Dedicated dashboard node/service | Cung cấp UI quản trị và visualization | Session, saved object và quyền người dùng |

Rà soát:

- Node nào có role cluster manager/master eligible?
- Có tách node quản trị và data node theo quy mô, threat model không?
- Node nào được phép nhận client traffic?
- Transport communication có giới hạn đúng các node thành viên không?
- Node role có được cấp theo nhu cầu tối thiểu không?
- Có node cũ, node orphan hoặc node không rõ owner không?
- Thay đổi role hoặc membership có audit và approval không?

Không để client Internet kết nối trực tiếp vào transport interface của cluster. Client nên đi qua endpoint/API được bảo vệ; transport port chỉ mở cho các node và cơ chế quản trị cần thiết.

## 5. Endpoint, protocol và network exposure

Search engine thường cung cấp endpoint HTTP(S) cho client và endpoint transport riêng cho giao tiếp cluster. Port mặc định thay đổi theo sản phẩm, cấu hình và managed service; cần inventory port thực tế thay vì dựa vào con số mặc định.

Các điểm cần kiểm tra:

- REST endpoint có public không, và có cần public access không?
- Transport port có chỉ cho phép node thành viên và nguồn quản trị không?
- Dashboard/admin endpoint có nằm trên mạng quản trị riêng không?
- Có endpoint test, metrics, profiling hoặc debug bị mở không?
- IPv4 và IPv6 có cùng network policy không?
- Security group, firewall, network ACL và Kubernetes NetworkPolicy có giới hạn đúng không?
- Có đường truy cập trực tiếp từ workload không tin cậy hoặc mạng người dùng không?
- DNS, private endpoint, peering, VPN và transit gateway có mở rộng trust boundary không?
- Egress từ search node có bị giới hạn theo nhu cầu không?

Ưu tiên private connectivity cho traffic nội bộ. Nếu cần public endpoint, đặt sau lớp gateway/WAF hoặc cơ chế truy cập được phê duyệt, yêu cầu authentication/TLS và giới hạn nguồn. Không coi việc endpoint có URL khó đoán là biện pháp bảo mật.

## 6. TLS và bảo vệ giao tiếp

Search engine có thể dùng TLS ở nhiều đường: client-to-REST endpoint, node-to-node transport, dashboard-to-backend, connector-to-cluster, snapshot repository và cross-cluster link.

Rà soát:

- TLS được yêu cầu cho client API và transport channel theo baseline.
- Certificate phù hợp hostname/node identity và được rotation.
- Client xác minh certificate/hostname; không tắt verification để xử lý lỗi tạm thời.
- Node-to-node communication có xác thực peer theo mô hình sản phẩm.
- Dashboard và connector dùng HTTPS đến backend.
- Cross-cluster connection xác minh certificate và remote identity.
- Private key được lưu trong secret/certificate manager và giới hạn quyền.
- TLS policy không cho phép protocol/cipher yếu ngoài exception.
- Certificate expiry và handshake failure có cảnh báo.

Mã hóa transport không thay thế authentication hay authorization. Một kết nối TLS hợp lệ từ workload có credential quá quyền vẫn có thể đọc dữ liệu ngoài nhu cầu.

## 7. Authentication và danh tính

Search engine có thể hỗ trợ native user/password, certificate, SSO/SAML/OIDC, LDAP, cloud IAM hoặc plugin bảo mật. Chọn phương thức phù hợp cho con người và workload; tránh chia sẻ một tài khoản quản trị cho nhiều thành phần.

Nguyên tắc:

- Dùng SSO/federation và MFA cho người quản trị khi sản phẩm hỗ trợ.
- Dùng service identity riêng cho từng ứng dụng, connector và automation.
- Ưu tiên credential ngắn hạn hoặc IAM-based authentication khi khả thi.
- Tách human admin khỏi runtime search identity.
- Tắt hoặc thay credential mặc định trước khi mở endpoint.
- Không dùng anonymous access cho dữ liệu riêng tư.
- Có quy trình revoke user, token, certificate và API key.
- Theo dõi login failure, unusual source và credential use.
- Không nhúng password hoặc API key vào browser JavaScript, image hay repository.

Nếu dùng reverse proxy để xác thực, cần bảo đảm backend không thể bị truy cập trực tiếp theo cách bỏ qua proxy identity. Backend chỉ được tin header danh tính do proxy được xác minh thêm vào và phải loại bỏ header do client tự gửi.

## 8. Authorization và role-based access control

Authentication trả lời ai đang kết nối; authorization quyết định principal được phép thực hiện hành động nào trên cluster, index, document hoặc dashboard. Search engine thường có nhiều loại quyền: cluster-level, index-level, document-level, field-level và quyền trên saved object.

Thiết kế role:

- Query role chỉ có quyền đọc/search các index cần thiết.
- Ingest role chỉ được ghi vào index/data stream đã định danh.
- Index manager được quản lý template/alias/lifecycle trong phạm vi được giao.
- Snapshot operator chỉ có quyền cần thiết với repository và snapshot.
- Security admin quản lý user, role và policy; tách khỏi người vận hành query.
- Cluster admin chỉ dành cho số ít operator có kiểm soát.
- Dashboard user không mặc định có quyền truy cập toàn bộ index.
- Tách quyền đọc, index, update, delete, bulk, reindex và quản trị.

Không dùng quyền rộng như all hoặc wildcard index cho mọi workload chỉ để tránh lỗi permission. Hãy xác định API/action thực sự cần thiết và giới hạn theo resource.

## 9. Index-level, document-level và field-level security

Nhiều sản phẩm hỗ trợ giới hạn quyền theo index, document hoặc field. Đây là công cụ quan trọng khi một cluster phục vụ nhiều ứng dụng hoặc tenant.

Các lớp:

- **Index-level access:** principal chỉ được truy cập tập index cụ thể.
- **Document-level security (DLS):** giới hạn document theo điều kiện hoặc policy được engine hỗ trợ.
- **Field-level security (FLS):** ẩn các field nhạy cảm khỏi một role.
- **Application authorization:** ứng dụng xác minh người dùng có quyền xem tài liệu cụ thể.

Điểm cần lưu ý:

- DLS/FLS có thể phụ thuộc edition, plugin hoặc license; xác minh tính năng đúng phiên bản.
- Không dùng filter phía UI làm ranh giới bảo mật.
- Không dựa vào client gửi tenant ID hoặc index name mà không xác thực.
- Alias filter và routing có thể hỗ trợ phân tách truy vấn nhưng không thay thế security policy.
- Reindex, scroll, PIT, export, aggregation và API phụ trợ cũng cần được kiểm soát.
- Quản lý role mapping và group membership như thay đổi bảo mật.
- Kiểm thử negative case để xác minh user không thể truy cập tenant/index khác.

Nếu không có DLS/FLS phù hợp, cân nhắc cluster/index riêng cho tenant hoặc thực hiện authorization ở service trung gian có kiểm soát. Chọn mô hình dựa trên yêu cầu cô lập và khả năng vận hành.

## 10. Index, alias, data stream và naming

Index là đơn vị lưu trữ và truy cập dữ liệu quan trọng. Alias và data stream có thể cung cấp tên logic ổn định hoặc gom nhiều backing index. Cấu hình sai có thể làm truy vấn đi đến index ngoài dự kiến hoặc mở rộng quyền.

Rà soát:

- Index naming convention có thể hiện application, environment, data class và tenant không?
- Alias có trỏ đến đúng index và filter không?
- Có alias write index được cấu hình chính xác không?
- Data stream backing index có được bảo vệ theo cùng policy không?
- Index wildcard trong role có rộng hơn nhu cầu không?
- Có index cũ, test, hidden hoặc orphan chưa được owner xác nhận không?
- Index template có thể tự động tạo mapping/setting quá rộng không?
- Quyền tạo index có bị cấp cho client không cần thiết không?

Tên index không phải cơ chế authorization. Nếu ứng dụng cho phép client chọn index hoặc alias, backend phải kiểm tra allowlist và quyền của principal trước khi gửi query.

## 11. Multi-tenancy và tenant isolation

Một search cluster có thể phục vụ nhiều tenant bằng index riêng, document-level policy, field-level policy hoặc tenant-aware application service. Mỗi mô hình có trade-off về chi phí, hiệu năng và mức cô lập.

Rà soát:

- Tenant được phân tách ở cluster, index, document hay application layer?
- Tenant ID lấy từ identity đã xác thực hay do client tự gửi?
- Query builder có luôn thêm tenant scope và có thể bị bypass bằng raw query không?
- Alias/filter có bị thay đổi bởi principal có quyền quản lý index không?
- Bulk API, scroll, PIT, aggregation và export có giữ tenant scope không?
- Cache key có chứa tenant/identity cần thiết không?
- Dashboard saved objects, alert và visualization có thể tham chiếu dữ liệu tenant khác không?
- Backup/restore và cross-cluster replication có giữ ranh giới tenant không?

Không dùng một filter trong UI hoặc một trường tenant_id do client kiểm soát làm bảo vệ duy nhất. Authorization cần được thực thi ở service hoặc engine bằng principal/policy không thể tự ý thay đổi từ client.

## 12. Data ingestion và nguồn dữ liệu

Search index thường được tạo từ nhiều nguồn: database, event stream, log, object storage, crawler, API đối tác hoặc file import. Mỗi connector có credential, quyền đọc và transform riêng.

Kiểm kê:

- Source system, owner và data classification.
- Connector/agent, version và service identity.
- Credential scope và nơi lưu secret.
- Data fields được ingest và field bị loại bỏ.
- Transform, enrichment và pipeline processor.
- Retry, dead-letter queue và temporary storage.
- Network egress và destination.
- Index/data stream đích và quyền ghi.
- Retention, deletion và cơ chế đồng bộ thay đổi.

Áp dụng data minimization: chỉ index các field cần cho chức năng tìm kiếm. Không đưa token, password, session ID, private key hoặc dữ liệu không cần thiết vào document. Nếu cần một giá trị để lọc hoặc đối chiếu, cân nhắc tokenization, hashing phù hợp hoặc lưu reference thay vì giá trị gốc.

## 13. Ingest pipeline và data poisoning

Ingest pipeline có thể parse, enrich, rename, redact, geoip, attachment extraction hoặc chạy processor/script. Nếu pipeline bị thay đổi trái phép, nó có thể làm sai dữ liệu, bỏ qua masking, thêm trường không mong muốn hoặc chuyển dữ liệu đến nơi khác.

Rà soát:

- Ai có quyền tạo/sửa pipeline và processor?
- Pipeline có script hoặc plugin tùy chỉnh không?
- Có gọi URL, external service hoặc enrichment endpoint không?
- Có validate schema và kiểu dữ liệu không?
- Có giới hạn document size, nested object, field count và processing time không?
- Dữ liệu đầu vào có được xác thực nguồn và chống duplicate/replay khi cần không?
- Redaction/masking có chạy trước khi dữ liệu được lưu hoặc log không?
- Pipeline failure có làm dữ liệu rơi vào dead-letter storage không?

Kiểm soát:

- Review pipeline như code và quản lý version.
- Chỉ cho phép processor cần thiết; giới hạn script và external access.
- Dùng allowlist field và schema validation.
- Redact dữ liệu nhạy cảm trước khi index.
- Giới hạn quyền ghi theo index/data stream.
- Theo dõi pipeline update, failure và thay đổi tỷ lệ field.

Không coi dữ liệu từ message queue hoặc database là tự động đáng tin. Nguồn nội bộ có thể bị compromise hoặc chứa dữ liệu do người dùng kiểm soát.

## 14. Mapping, analyzer và dynamic field

Mapping định nghĩa cách field được lưu, phân tích và truy vấn. Analyzer/tokenizer xử lý text; dynamic mapping có thể tự tạo field khi document mới xuất hiện.

Rủi ro:

- Dynamic field explosion làm tăng mapping, memory và cluster state.
- Mapping conflict gây lỗi ingest hoặc hành vi truy vấn không nhất quán.
- Field type sai làm lộ hoặc xử lý dữ liệu ngoài dự kiến.
- Analyzer tùy chỉnh hoặc plugin có thể có lỗ hổng hoặc tiêu thụ tài nguyên lớn.
- Nested object và document structure quá sâu có thể gây resource exhaustion.
- Field được index dù không cần, làm tăng khả năng tìm kiếm và trích xuất dữ liệu.

Biện pháp:

- Dùng explicit mapping cho dữ liệu quan trọng.
- Cân nhắc tắt hoặc giới hạn dynamic mapping ở index nhạy cảm.
- Dùng dynamic templates có allowlist.
- Giới hạn field count, nesting depth, document size và analyzer complexity.
- Review mapping/template change và thử trong staging.
- Không index field bí mật hoặc field chỉ dùng nội bộ nếu không cần.
- Theo dõi mapping growth và rejected document.

## 15. Query DSL, query injection và dữ liệu đầu vào

Search API thường nhận query dưới dạng JSON hoặc một ngôn ngữ truy vấn. Nếu ứng dụng nối chuỗi input vào query DSL, query string, script hoặc biểu thức, dữ liệu người dùng có thể thay đổi cấu trúc truy vấn.

Nguyên tắc:

- Dùng structured query builder và serialize JSON bằng thư viện chuẩn.
- Không nối chuỗi trực tiếp vào query DSL, Lucene query string hoặc script.
- Với field name, sort field, index, analyzer và aggregation, dùng allowlist.
- Xác thực kiểu dữ liệu, độ dài, số lượng filter và operator.
- Không cho client tự chọn cluster endpoint hoặc index tùy ý.
- Tách query template được phê duyệt khỏi dữ liệu tham số.
- Giới hạn quyền principal ở engine để query chỉ truy cập tài nguyên được phép.
- Không trả raw engine error hoặc stack trace cho client.

Query DSL có thể biểu diễn nhiều cấu trúc phức tạp. Parameterization không chỉ là escape ký tự; cần xây dựng cấu trúc query từ các thành phần được cho phép và kiểm tra quyền trước khi gửi đến engine.

## 16. Query complexity và resource exhaustion

Search engine có thể tiêu tốn CPU, memory, disk I/O và network khi xử lý query có nhiều shard, aggregation lớn, wildcard, regex, fuzzy search, deep pagination hoặc script.

Các rủi ro:

- Query không giới hạn thời gian hoặc fan-out trên quá nhiều index.
- Wildcard/prefix/regexp query trên field có cardinality lớn.
- Aggregation có bucket count rất cao.
- Deep pagination hoặc scroll/PIT bị giữ quá lâu.
- Fuzzy query hoặc vector search tốn tài nguyên.
- Script query và runtime field chạy nhiều lần.
- Bulk request quá lớn hoặc concurrent query vượt capacity.
- Một tenant dùng query đắt làm ảnh hưởng tenant khác.

Kiểm soát:

- Đặt timeout, request/body size và concurrency limit.
- Giới hạn số index, shard, bucket, result window và aggregation depth.
- Dùng search_after hoặc PIT phù hợp thay vì deep offset pagination.
- Hạn chế regex/wildcard và fuzzy query không cần thiết.
- Giới hạn script context và tắt chức năng không dùng.
- Dùng circuit breaker, queue limit và rate limit ở gateway/service.
- Áp dụng quota theo user, API key, tenant và workload.
- Theo dõi slow query, rejected request, queue depth và heap pressure.

Không dựa vào rate limit tại edge duy nhất. Search service và engine cũng cần bảo vệ trước workload nội bộ hoặc credential hợp lệ nhưng bị lạm dụng.

## 17. Script, runtime field và stored script

Một số search engine hỗ trợ script cho scoring, update, aggregation, ingest hoặc runtime field. Script có thể mở rộng khả năng xử lý nhưng cũng tăng bề mặt thực thi.

Rà soát:

- Script language và execution context nào được bật?
- Ai có quyền tạo hoặc sửa stored script?
- Có cho phép inline script không và trong context nào?
- Script có thể truy cập object, parameter hoặc API mạnh nào?
- Có timeout, cache và giới hạn tài nguyên không?
- Script có được review, version hóa và test không?
- Runtime field có thể tạo chi phí query lớn không?

Ưu tiên query và processor khai báo sẵn nếu đáp ứng yêu cầu. Nếu cần script, chỉ cho phép ngôn ngữ/context được hỗ trợ, truyền dữ liệu qua parameter, giới hạn quyền và tài nguyên, quản lý source như code. Không cho phép client gửi script tùy ý chỉ vì engine có sandbox; sandbox không thay thế policy và patching.

## 18. Plugin, extension và supply-chain risk

Plugin có thể bổ sung analyzer, authentication, repository, ingest processor, language hoặc integration. Plugin thường chạy trong tiến trình search engine hoặc có quyền tương đương thành phần nền tảng, nên rủi ro có thể cao hơn một ứng dụng độc lập.

Kiểm soát:

- Duy trì allowlist plugin/extension được phê duyệt.
- Kiểm tra nguồn phát hành, chữ ký, checksum và compatibility với engine version.
- Theo dõi CVE, release, maintainer và vòng đời hỗ trợ.
- Không cài plugin không rõ nguồn gốc trên production.
- Tách quyền cài plugin khỏi quyền query/index.
- Review capability: filesystem, network, class loading, script hoặc credential access.
- Test plugin trong môi trường staging với dữ liệu giả lập.
- Ghi audit khi cài, nâng cấp hoặc gỡ plugin.
- Có rollback hoặc rebuild node image đã xác minh.

Một plugin có thể làm thay đổi behavior của parser, authentication hoặc data pipeline. Đưa plugin vào software inventory và threat model như một dependency có quyền cao.

## 19. Search dashboard và saved objects

Dashboard như Kibana hoặc OpenSearch Dashboards cung cấp giao diện query, visualization, alert, index management và một số chức năng quản trị. Quyền UI có thể khác quyền API; cần kiểm tra cả hai.

Rà soát:

- Dashboard có public exposure hay chỉ truy cập qua mạng quản trị?
- SSO/MFA và session policy có được áp dụng?
- Role mapping có giới hạn index, tenant và saved object không?
- User có thể tạo query, script, connector hoặc export không?
- Saved search, visualization, alert và data view có chứa thông tin nhạy cảm không?
- Plugin dashboard có quyền truy cập dữ liệu hoặc gọi API rộng không?
- Dashboard có thể truy cập backend trực tiếp ngoài proxy không?
- Session cookie có Secure, HttpOnly, SameSite phù hợp?
- Audit có ghi login, role change và thao tác quản trị?

Saved object có thể chia sẻ query hoặc cấu hình giữa user/team. Không xem saved object là dữ liệu vô hại; nó có thể tiết lộ tên index, field, tenant hoặc logic nghiệp vụ.

## 20. Search result và browser rendering

Search engine thường lưu text, HTML fragment, metadata và nội dung do người dùng hoặc nguồn bên ngoài tạo. Khi ứng dụng hiển thị title, excerpt, highlight hoặc snippet, dữ liệu có thể đi vào browser DOM.

Rủi ro:

- Stored XSS nếu nội dung HTML được render thô.
- DOM XSS khi highlight hoặc snippet được ghép vào HTML.
- Link hoặc URL độc hại trong kết quả tìm kiếm.
- Rò rỉ field ẩn do API trả nhiều dữ liệu hơn UI hiển thị.
- Search suggestion/autocomplete làm lộ dữ liệu của tenant khác.
- Cache kết quả dùng chung giữa user/tenant.

Biện pháp:

- Encode nội dung theo đúng output context.
- Render plain text nếu không cần HTML.
- Nếu cần highlight HTML, dùng cơ chế escape/sanitizer chuyên dụng và chỉ cho phép markup do ứng dụng tạo.
- Kiểm tra URL scheme/host trước khi tạo link.
- Chỉ trả field cần thiết bằng response shaping; kết hợp engine-level FLS/DLS hoặc service authorization.
- Không coi việc ẩn field ở frontend là bảo vệ dữ liệu.
- Gắn tenant/identity vào cache key hoặc không cache dữ liệu riêng tư công khai.

## 21. Snapshot repository và backup

Snapshot có thể chứa toàn bộ hoặc một phần index, mapping, settings và dữ liệu. Repository có thể nằm trong object storage, shared filesystem hoặc dịch vụ backup. Một snapshot bị chia sẻ sai có thể làm lộ dữ liệu dù cluster đang được bảo vệ tốt.

Rà soát:

- Repository được cấu hình ở đâu và ai có quyền đăng ký/thay đổi?
- Bucket/container có private access và encryption không?
- Credential repository có được lưu trong secret store và giới hạn quyền không?
- Snapshot có cross-account/cross-region copy không?
- Ai có thể tạo, đọc, xóa hoặc restore snapshot?
- Snapshot retention, immutability và deletion protection có phù hợp không?
- Restore có thể ghi đè index hoặc mapping hiện tại không?
- Snapshot có chứa index/tenant đã hết retention hoặc đã bị xóa theo yêu cầu không?
- Restore test có xác minh access policy, alias, role và mapping không?

Tách quyền snapshot operator khỏi query user. Bảo vệ repository khỏi public access và xóa trái phép; kiểm thử restore trong cluster/môi trường cô lập trước khi phục hồi production.

## 22. Replication và cross-cluster search

Replication và cross-cluster search mở rộng đường tin cậy giữa các cluster. Dữ liệu có thể được sao chép hoặc truy vấn qua remote connection, cross-cluster replication, follower index hoặc data pipeline.

Rà soát:

- Remote cluster nào được tin cậy và owner là ai?
- Certificate, trust configuration và credential được quản lý ra sao?
- Quyền remote search có giới hạn index cụ thể không?
- Replication có copy toàn bộ field hoặc chỉ subset cần thiết?
- Có cross-region/cross-account transfer không?
- Khi thu hồi tenant hoặc xóa dữ liệu, replica và follower index được xử lý thế nào?
- Cluster nguồn có thể bị truy cập ngược từ cluster đích không?
- Failover hoặc remote alias có thể trỏ sang endpoint không được phép không?

Không dùng một credential remote có quyền quản trị toàn cluster nếu chỉ cần đọc một số index. Xác minh trust direction và quyền trên cả hai đầu.

## 23. Managed search service trên cloud

Cloud provider có thể cung cấp managed Elasticsearch/OpenSearch-compatible service hoặc search service riêng. Provider quản lý một phần hạ tầng, nhưng khách hàng vẫn chịu trách nhiệm với domain/collection policy, endpoint exposure, IAM, encryption, data access, snapshot và cấu hình ứng dụng.

Các điểm cần rà soát:

- Service có public endpoint hay private endpoint?
- Resource policy/IAM policy có giới hạn principal, action và source không?
- Fine-grained access control có được bật và mapping đúng không?
- Security group, VPC endpoint và subnet có đúng scope?
- Encryption at rest, KMS key và TLS policy có đáp ứng baseline?
- Snapshot/backup được quản lý thế nào và ai có quyền restore?
- Audit log, slow log và application log có được bật?
- Service-linked role có quyền vượt nhu cầu không?
- Upgrade/maintenance do provider thực hiện theo lịch và giới hạn nào?
- Có endpoint phụ cho dashboard, metrics hoặc management không?

Không giả định dịch vụ managed tự động bật mọi tính năng bảo mật. Xác minh đúng sản phẩm, region, engine version và service tier; lưu các giới hạn do provider kiểm soát vào inventory và risk register.

## 24. Secret, API key và credential management

Search engine có thể dùng API key, basic auth, client certificate, cloud IAM hoặc credential của connector. Secret có thể bị lộ qua config file, environment, dashboard saved object, pipeline log hoặc snapshot repository settings.

Nguyên tắc:

- Lưu secret trong secret manager hoặc cơ chế credential được phê duyệt.
- Tạo credential riêng cho từng workload, connector và môi trường.
- Giới hạn quyền theo index/action; tránh cluster-admin API key cho ứng dụng.
- Dùng credential ngắn hạn hoặc certificate khi khả thi.
- Rotation và revoke cần có quy trình cập nhật connection pool/agent.
- Không đưa API key vào browser bundle, query URL hoặc log.
- Không commit credential vào repository hoặc container image.
- Quét config, IaC, pipeline log và artifact theo policy.
- Theo dõi credential được dùng từ nguồn hoặc thời điểm bất thường.

Nếu frontend cần search, ưu tiên gọi qua backend-for-frontend hoặc API service có authorization thay vì phát hành credential có quyền trực tiếp trên cluster cho browser. Nếu kiến trúc yêu cầu client truy cập trực tiếp, dùng token giới hạn, scope hẹp, thời hạn ngắn và policy đã được kiểm thử.

## 25. Index lifecycle, retention và deletion

Index có thể tồn tại lâu hơn dữ liệu nguồn hoặc nhu cầu nghiệp vụ. Search engine thường có lifecycle policy để rollover, shrink, migrate, freeze hoặc delete index; tên và khả năng khác nhau theo sản phẩm.

Rà soát:

- Mỗi index/data stream có owner và retention period không?
- Lifecycle policy có được gắn đúng index template không?
- Dữ liệu hết hạn có bị xóa khỏi primary, replica và snapshot theo policy không?
- Có index cũ hoặc orphan chứa dữ liệu nhạy cảm không?
- Quy trình xóa theo yêu cầu cá nhân có xử lý bản sao search index không?
- Rollover có tạo index mới giữ mapping và security policy đúng không?
- Warm/cold/archive tier có cùng quyền và encryption phù hợp không?
- Snapshot retention có vượt quá retention của dữ liệu nguồn không?

Xóa document khỏi primary không nhất thiết xóa ngay khỏi snapshot, replica hoặc backup. Cần xác định yêu cầu deletion/retention áp dụng cho từng bản sao và quy trình purge theo sản phẩm.

## 26. Logging, audit và monitoring

Search engine có nhiều sự kiện bảo mật quan trọng ở API, cluster, dashboard, ingest và storage. Logging cần đủ để điều tra nhưng tránh lưu query/body có dữ liệu nhạy cảm.

Sự kiện nên theo dõi:

- Authentication success/failure và principal/source.
- Role, API key, certificate và security policy change.
- Index create/delete, mapping/template/alias change.
- Bulk indexing, reindex, delete-by-query và export lớn.
- Snapshot create/copy/share/delete/restore.
- Plugin install/upgrade và script policy change.
- Node join/leave, cluster setting và remote cluster change.
- Dashboard login, saved object share và admin action.
- Cross-cluster search/replication configuration.
- Slow query, rejected request, circuit breaker và resource pressure.

Không ghi Authorization header, API key, cookie, query body nhạy cảm hoặc document source đầy đủ nếu không có nhu cầu được phê duyệt. Redact URL/query parameter, giới hạn quyền truy cập log và đặt retention phù hợp.

Metrics và alert:

- Request rate, latency, error và rejected request theo principal/route.
- Query latency, slow query, queue depth và aggregation pressure.
- Heap, CPU, disk, shard count và mapping growth.
- Authentication failure và unusual source.
- Index/alias/role/template changes.
- Snapshot/restore activity và repository access.
- Node membership và cluster health.
- Bulk ingest spike và field count anomaly.
- Public endpoint/policy drift.

Kết hợp audit event của cloud provider với engine audit log và ứng dụng để truy vết đầy đủ.

## 27. IaC, configuration drift và policy enforcement

Cluster, role, endpoint, index template, snapshot repository và managed service policy có thể được tạo qua IaC hoặc API automation. Thay đổi thủ công dễ tạo drift và mở rộng quyền mà không qua review.

Biện pháp:

- Quản lý network, endpoint, TLS, IAM, role, index template và snapshot policy bằng IaC khi phù hợp.
- Review thay đổi production và yêu cầu owner, lý do, impact, rollback.
- Dùng policy-as-code để chặn public endpoint, anonymous access, weak TLS và broad wildcard permission.
- Bảo vệ IaC state, pipeline credential và repository.
- Phát hiện drift giữa desired state và runtime.
- Giới hạn console mutation và ghi nhận emergency change.
- Version hóa plugin, pipeline, mapping, analyzer và dashboard config.
- Tự động gắn owner, application, environment và data classification.
- Kiểm tra orphan cluster, index, snapshot và endpoint.

IaC không thay thế kiểm tra quyền thực tế và data plane. Một role có thể được khai báo đúng nhưng mapping group hoặc policy runtime vẫn cho phép truy cập rộng hơn dự kiến.

## 28. Thiết kế inventory cho search engine

Inventory nên mô tả cluster, endpoint, node role, index, consumer và data copy. Một cluster có thể phục vụ nhiều ứng dụng và nhiều loại dữ liệu; cần liên kết record thay vì chỉ có một tên resource.

| Nhóm trường | Trường gợi ý | Mục đích |
|---|---|---|
| Định danh | Cluster ID, provider resource ID, environment | Xác định tài sản |
| Ownership | Business owner, platform owner, data owner | Giao trách nhiệm |
| Engine | Product, version, edition, plugins | Quản lý dependency |
| Network | Public/private, endpoint, port, VPC/VNet, source allowlist | Đánh giá exposure |
| Topology | Node roles, shard/replica, zones | Hiểu cluster boundary |
| Data | Index/data stream, classification, source, retention | Quản lý dữ liệu |
| Consumers | Application, dashboard, connector, BI, user group | Xác định đường truy cập |
| Identity | Users, roles, API keys, IAM mapping, certificates | Quản lý quyền |
| Authorization | Index/DLS/FLS policy, tenant model, alias | Xác minh isolation |
| Ingestion | Source, pipeline, processor, credential reference | Kiểm soát dữ liệu vào |
| Query | API exposure, query limits, scripts, export | Kiểm soát dữ liệu ra |
| Protection | TLS, encryption, snapshot, replication | Bảo vệ dữ liệu và bản sao |
| Operations | Audit, monitoring, patch, lifecycle | Theo dõi vận hành |
| Evidence | Config source, test date, observed_at, review date | Truy vết và độ mới |

Ví dụ bản ghi:

```yaml
search_cluster_id: customer-search-prod
application: customer-portal
engine:
  product: managed-search-service
  version: supported-version
  plugins:
    - approved-analysis-plugin
network:
  exposure: private
  endpoint: private-search-endpoint
  client_access: approved-application-subnets
  transport_access: cluster-members-only
identity:
  application_role: customer-search-reader
  ingest_role: customer-search-writer
  admin_access: federated_mfa
authorization:
  index_scope: customer-search-*
  tenant_isolation: enforced_by_service_policy
  field_restrictions: enabled_for_sensitive_fields
data:
  classification: confidential
  source: customer-profile-service
  retention: approved-policy
protection:
  tls_client: required
  tls_node_transport: required
  encryption_at_rest: enabled
  snapshot_repository: private-encrypted-repository
audit:
  authentication: enabled
  privilege_changes: enabled
  index_admin_actions: enabled
owner: search-platform
lifecycle_status: active
```

Các giá trị chỉ minh họa. Không lưu API key, password, private key hoặc document source vào inventory; dùng reference đến secret manager, IAM và hệ thống log.

## 29. Kiểm thử search engine có phạm vi

Kiểm thử cần xác định cluster, endpoint, index, principal, network source và loại thao tác được phép. Dùng dữ liệu giả lập hoặc fixture được phê duyệt; không export dữ liệu khách hàng thật ngoài scope.

Kế hoạch nên ghi:

- Cluster/resource ID, engine/version và environment.
- Endpoint, port, network source và protocol nằm trong phạm vi.
- Index, alias, data stream và tenant được phép kiểm tra.
- User/API key/role thử nghiệm và quyền của nó.
- Các API/action được phép: read, query, index test document, admin read-only hoặc config review.
- Giới hạn query rate, concurrency, timeout, result size và export.
- Plugin, ingest pipeline, snapshot repository và remote cluster liên quan.
- Điều kiện dừng, người liên hệ và kế hoạch rollback.
- Log reference, config snapshot và cách xóa dữ liệu thử nghiệm.

Các bước xác minh an toàn:

1. Đối chiếu cluster inventory với cấu hình runtime, IaC và cloud policy.
2. Xác minh REST endpoint, transport endpoint, dashboard và metrics exposure.
3. Kiểm tra TLS, certificate validation và authentication bằng principal thử nghiệm.
4. Kiểm tra role chỉ truy cập đúng index/action; thử negative case trên index ngoài scope.
5. Xác minh tenant boundary với query, aggregation, scroll/PIT và export được phê duyệt.
6. Kiểm tra connector/ingest identity chỉ ghi vào index cần thiết.
7. Rà soát mapping, pipeline, script, plugin và query limits.
8. Xác minh snapshot repository private, encryption và quyền restore.
9. Kiểm tra cross-cluster trust và replication scope nếu có.
10. Đối chiếu audit log với login, query và admin change.
11. Kiểm tra browser result rendering bằng fixture an toàn và xác minh output encoding.
12. Sau khắc phục, lặp lại test và cập nhật inventory.

Không chạy query gây tải lớn, wildcard toàn cluster, script tùy ý, plugin không rõ nguồn, bulk delete hoặc restore đè production trong bài kiểm thử thông thường. Dùng staging, dataset giả lập và giới hạn rõ ràng cho query performance hoặc failover test.

## 30. Ứng phó khi search engine có dấu hiệu compromise

Khi phát hiện public exposure, credential lộ, truy vấn bất thường hoặc index bị thay đổi, cần phối hợp giữa cloud control plane, engine, connector, dashboard và nguồn dữ liệu.

Quy trình xử lý:

1. Xác định cluster, endpoint, engine/version, owner và index/data stream liên quan.
2. Bảo toàn audit log, cloud event, network flow, connector log và config snapshot.
3. Xác định principal, source, thời gian, API/action, query và dữ liệu có thể bị truy cập.
4. Giới hạn endpoint/network hoặc thu hồi principal/token bị nghi ngờ theo incident plan.
5. Kiểm tra role mapping, API key, plugin, script, pipeline, remote cluster và snapshot repository.
6. Đánh giá index có bị sửa, xóa, poison hoặc export; kiểm tra nguồn dữ liệu và bản sao.
7. Rotate credential/certificate/key liên quan; không chỉ đổi password của một user nếu API key khác vẫn còn.
8. Nếu cần, khôi phục index từ snapshot đã xác minh trong môi trường sạch.
9. Xác minh authorization, TLS, network và ingestion pipeline trước khi mở lại dịch vụ.
10. Cập nhật inventory, alert, role policy, retention và bài học vận hành.

Không xóa cluster hoặc snapshot ngay khi phát hiện bất thường nếu chúng cần cho điều tra. Bảo toàn bằng chứng và thực hiện containment theo incident response plan; thao tác ảnh hưởng production cần được phối hợp với owner.

## 31. Ưu tiên rủi ro và chỉ số quản lý

Ưu tiên dựa trên độ nhạy cảm của index, khả năng tiếp cận endpoint, quyền principal, số bản sao dữ liệu và mức độ kiểm soát query/ingestion.

| Yếu tố | Câu hỏi đánh giá |
|---|---|
| Data sensitivity | Index chứa dữ liệu gì và có field nhạy cảm nào? |
| Exposure | REST, transport, dashboard hoặc metrics có public không? |
| Identity | Có anonymous/default/shared account hoặc API key quá quyền không? |
| Authorization | Role có wildcard index/action hoặc thiếu tenant boundary không? |
| Ingestion | Connector/pipeline có thể ghi dữ liệu sai hoặc quá nhiều không? |
| Query | Query, script, aggregation và export có bị giới hạn không? |
| Extension | Plugin có nguồn, version và quyền được kiểm soát không? |
| Copies | Snapshot, replica, remote cluster và export có cùng bảo vệ không? |
| Lifecycle | Retention và deletion có áp dụng cho mọi bản sao không? |
| Confidence | Runtime role, network path và tenant isolation đã được kiểm chứng chưa? |

Các trường hợp thường cần ưu tiên cao:

- REST hoặc transport endpoint public mà không có kiểm soát phù hợp.
- Anonymous access hoặc credential mặc định/shared admin.
- Application role có quyền wildcard hoặc cluster-admin.
- Index chứa dữ liệu nhạy cảm nhưng không có DLS/FLS hoặc tenant enforcement đáng tin cậy.
- Snapshot repository public hoặc credential có quyền rộng.
- Plugin/script/pipeline không rõ nguồn hoặc có quyền thực thi rộng.
- Query không giới hạn có thể làm cạn heap, CPU hoặc thread pool.
- Dashboard public hoặc user có thể truy cập saved object/dataset ngoài tenant.
- Cross-cluster link có trust và credential vượt nhu cầu.

Chỉ số có thể theo dõi:

| Chỉ số | Ý nghĩa |
|---|---|
| Tỷ lệ cluster/index có owner và classification | Đo độ bao phủ inventory |
| Tỷ lệ endpoint chỉ private hoặc có policy phê duyệt | Đo network exposure |
| Tỷ lệ workload dùng role least privilege | Đo chất lượng quyền |
| Số index/role có wildcard ngoài baseline | Phát hiện quyền quá rộng |
| Tỷ lệ index nhạy cảm có tenant/field policy | Đo data isolation |
| Số plugin/pipeline/script chưa được phê duyệt | Theo dõi extension risk |
| Tỷ lệ snapshot repository private và encrypted | Đo bảo vệ backup |
| Tỷ lệ audit coverage cho auth/admin/index actions | Đo khả năng truy vết |
| Số slow query/rejected query/resource breaker | Theo dõi query abuse và capacity |
| Tỷ lệ index tuân thủ retention/deletion policy | Đo quản lý vòng đời |
| Thời gian xử lý finding nghiêm trọng | Đo hiệu quả remediation |

Mỗi chỉ số cần định nghĩa phạm vi, mẫu số, nguồn dữ liệu và chu kỳ. Không đánh giá an toàn chỉ bằng trạng thái private endpoint; cần xét identity, index policy, query path và mọi bản sao dữ liệu.

## 32. Ví dụ thực hành: search cluster phục vụ nhiều tenant

Một nền tảng thương mại dùng search cluster để tìm kiếm sản phẩm và hồ sơ đơn hàng. Dữ liệu được đồng bộ từ database qua connector; dashboard nội bộ dùng cùng cluster để phân tích. Khi rà soát, nhóm phát hiện ứng dụng dùng một API key có quyền đọc wildcard index, query builder nhận tên index từ client, snapshot repository nằm trong object storage dùng chung và dashboard cho phép nhóm support xem nhiều tenant.

| Quan sát | Rủi ro | Hướng xử lý |
|---|---|---|
| API key đọc wildcard index | Một lỗi ứng dụng có thể đọc dữ liệu ngoài nhu cầu | Tách role theo index và action |
| Client gửi index name | Có thể truy vấn index tenant khác | Map tenant từ identity và allowlist index |
| Snapshot repository dùng chung | Bản sao dữ liệu có thể bị truy cập chéo | Bucket private, role riêng, encryption và audit |
| Dashboard support có phạm vi rộng | Lộ dữ liệu giữa tenant | Áp dụng role/DLS và review saved object |
| Connector index nhiều field hơn cần thiết | Tăng lượng dữ liệu nhạy cảm trong search | Data minimization và field redaction |

Nhóm tạo identity riêng cho search API, connector và dashboard; giới hạn API role theo index/action; xác định tenant từ session đã xác thực; bảo vệ snapshot repository; và rà soát DLS/FLS theo tính năng được hỗ trợ. Query builder dùng structured query và allowlist. Kiểm thử staging xác nhận principal tenant A không đọc được index/document của tenant B, connector không ghi vào index khác và dashboard support chỉ thấy dataset được cấp. Inventory được cập nhật với source, consumer, role, snapshot và owner.

Ví dụ cho thấy search engine là bản sao dữ liệu có nhiều consumer. Bảo vệ endpoint mà không giới hạn index, query, dashboard và snapshot vẫn để lại đường truy cập dữ liệu ngoài ý muốn.

## 33. Sai lầm thường gặp

- **Coi search index là dữ liệu phụ:** bỏ qua việc index có thể chứa toàn bộ dữ liệu nhạy cảm từ hệ thống nguồn.
- **Chỉ bảo vệ REST endpoint:** bỏ sót transport, dashboard, snapshot, connector và control plane.
- **Mở transport port cho toàn VPC:** cho phép workload không liên quan tiếp cận cluster membership.
- **Dùng một API key cho mọi ứng dụng:** khó giới hạn và truy vết quyền.
- **Dùng wildcard index/action:** mở rộng phạm vi đọc, ghi hoặc quản trị ngoài nhu cầu.
- **Dựa vào alias filter hoặc UI filter làm authorization:** các API khác có thể bỏ qua lớp lọc đó.
- **Tin tenant ID do client gửi:** tạo nguy cơ truy cập chéo tenant.
- **Index mọi field để tiện tìm kiếm:** tăng dữ liệu nhạy cảm và chi phí bảo vệ.
- **Cho phép script/plugin tùy ý:** tăng quyền thực thi trong cluster process.
- **Không giới hạn query complexity:** tạo nguy cơ resource exhaustion.
- **Không bảo vệ snapshot repository:** backup trở thành đường rò rỉ dữ liệu.
- **Không kiểm soát dashboard saved object:** query và visualization có thể chia sẻ ngoài scope.
- **Không xử lý XSS trong search result:** dữ liệu index có thể trở thành active content trên browser.
- **Không áp dụng retention cho replica/snapshot:** dữ liệu vẫn tồn tại sau khi xóa nguồn.
- **Tin managed service tự bật mọi bảo vệ:** bỏ qua policy, IAM, endpoint và audit thuộc trách nhiệm khách hàng.

## 34. Checklist quản lý search engine

- [ ] Đã kiểm kê cluster, node role, endpoint, port, index, alias, data stream và owner.
- [ ] Đã phân loại dữ liệu index và xác định mọi source/consumer.
- [ ] REST endpoint, dashboard và metrics được giới hạn theo network policy.
- [ ] Transport chỉ cho phép node thành viên và đường quản trị được phê duyệt.
- [ ] TLS được yêu cầu cho client, node transport, connector và cross-cluster link.
- [ ] Authentication được bật; không còn anonymous/default/shared credential ngoài exception.
- [ ] Human admin, application, ingestion, snapshot và auditor có identity riêng.
- [ ] Role chỉ có quyền cluster/index/action cần thiết.
- [ ] DLS/FLS hoặc tenant isolation được kiểm thử; UI filter không được dùng làm ranh giới duy nhất.
- [ ] Client không tự chọn index/alias/cluster endpoint ngoài allowlist.
- [ ] Ingestion connector có credential riêng, field minimization và pipeline validation.
- [ ] Mapping, analyzer, dynamic field và document size có giới hạn.
- [ ] Query builder dùng cấu trúc an toàn; query complexity, script và export bị giới hạn.
- [ ] Plugin, extension, script và ingest processor có nguồn/version/owner được phê duyệt.
- [ ] Dashboard có SSO/MFA, role mapping và saved object access phù hợp.
- [ ] Search result được encode/sanitize đúng context trước khi hiển thị trên browser.
- [ ] Snapshot repository private, encrypted, có retention và restore test.
- [ ] Replica/cross-cluster trust giới hạn index, identity và hướng kết nối.
- [ ] Index lifecycle, deletion và retention áp dụng cho primary, replica và snapshot theo policy.
- [ ] Audit bao phủ auth, role, index, plugin, pipeline, snapshot và control-plane changes.
- [ ] IaC, policy-as-code, drift detection và approval bao phủ cấu hình quan trọng.
- [ ] Kiểm thử có scope, dữ liệu giả lập, giới hạn query và điều kiện dừng.
- [ ] Incident response bao gồm credential, index, connector, snapshot và cross-cluster copy.
- [ ] Inventory có evidence, review date, exception và lifecycle status.

Search engine là data store có nhiều bề mặt truy cập qua endpoint, cluster transport, identity, index, ingest, query, dashboard, plugin và bản sao dữ liệu. Khi tổ chức kiểm kê đầy đủ luồng dữ liệu, giới hạn quyền theo index/action, phân tách tenant, kiểm soát query và plugin, bảo vệ snapshot/replica và giám sát thay đổi, attack surface của search engine được quản lý xuyên suốt từ nguồn dữ liệu đến kết quả hiển thị.
