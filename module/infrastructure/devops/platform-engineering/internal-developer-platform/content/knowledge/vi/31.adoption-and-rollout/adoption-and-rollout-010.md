# Duy trì đường xuất dữ liệu và kế hoạch rời nền tảng khi cần

Internal Developer Platform (IDP) kết nối developer với các công cụ, dịch vụ và hạ tầng để tạo, triển khai và vận hành phần mềm. Theo thời gian, nền tảng có thể lưu giữ nhiều dữ liệu quan trọng: service catalog, metadata ownership, cấu hình môi trường, pipeline definitions, policy, artifact references, deployment history, logs, metrics, traces, secrets references, audit events và trạng thái của các workflow. Một phần dữ liệu nằm trong hệ thống do tổ chức sở hữu; phần khác nằm trong managed service hoặc định dạng riêng của nhà cung cấp.

Khi dữ liệu chỉ có thể truy cập qua giao diện hoặc API độc quyền, tổ chức có thể gặp khó khăn khi thay provider, hợp nhất nền tảng, chuyển vùng triển khai, đáp ứng yêu cầu lưu trữ hoặc khôi phục sau sự cố. Vì vậy, khả năng xuất dữ liệu và kế hoạch rời nền tảng cần được thiết kế ngay trong vòng đời sản phẩm.

**Đường xuất dữ liệu (data export path)** là tập hợp contract, công cụ, lịch chạy, quyền truy cập và quy trình giúp lấy dữ liệu ra khỏi nền tảng ở định dạng có thể kiểm tra và sử dụng tiếp. **Kế hoạch rời nền tảng (exit plan)** mô tả cách chuyển workload, dữ liệu, cấu hình, quy trình và trách nhiệm sang một nền tảng khác hoặc về môi trường do tổ chức tự vận hành, với thời gian gián đoạn và rủi ro được kiểm soát.

Trong module **DEVOPS_INTERNAL_DEVELOPER_PLATFORM**, portability phải bao phủ cả control plane của IDP và data plane mà IDP quản lý. Mục tiêu là giữ quyền kiểm soát đối với dữ liệu, contract và quy trình thiết yếu; có thể chuyển đổi theo từng phần; xác minh được kết quả sau migration; và không phụ thuộc vào một lần export thủ công vào thời điểm khủng hoảng.

## Vì sao cần duy trì khả năng xuất dữ liệu?

Nền tảng có thể đáp ứng tốt nhu cầu hiện tại nhưng điều kiện kinh doanh và kỹ thuật sẽ thay đổi. Những tình huống thường khiến tổ chức cần rời một nền tảng hoặc chuyển một phần workload gồm:

- Chi phí license, usage hoặc support tăng vượt dự kiến.
- Provider thay đổi sản phẩm, API, giới hạn hoặc điều khoản hỗ trợ.
- Một dịch vụ quan trọng bị ngừng cung cấp hoặc không còn đáp ứng SLO.
- Tổ chức hợp nhất nhiều platform sau sáp nhập hoặc tái cấu trúc.
- Yêu cầu data residency hoặc vùng triển khai thay đổi.
- Cần chuyển từ managed service sang mô hình tự vận hành hoặc ngược lại.
- Nền tảng hiện tại không đáp ứng khả năng mở rộng, hiệu năng hoặc tích hợp mới.
- Rủi ro tập trung vào một nhà cung cấp trở nên không chấp nhận được.
- Cần khôi phục workload sang môi trường khác sau sự cố lớn.
- Một capability không còn được duy trì hoặc không phù hợp với chiến lược sản phẩm.

Exit plan cũng có giá trị khi tổ chức không có ý định rời provider ngay. Nó tạo khả năng thương lượng, giảm rủi ro gián đoạn, giúp kiểm tra chất lượng metadata và làm rõ quyền sở hữu dữ liệu.

### Portability không chỉ là tải xuống một bản dump

Một file export tồn tại chưa chứng minh tổ chức có thể rời nền tảng. Dữ liệu có thể thiếu quan hệ, thiếu schema, không có mapping sang hệ thống đích hoặc không thể khôi phục do phụ thuộc vào service độc quyền.

Khả năng portability cần trả lời được:

- Những dữ liệu và tài sản nào được xuất?
- Ai sở hữu và ai được phép yêu cầu export?
- Định dạng và schema có được công bố không?
- Có thể xuất toàn bộ và xuất phần thay đổi kể từ lần trước không?
- Làm thế nào để xác định dữ liệu nhất quán tại một thời điểm?
- Có checksum, manifest và bằng chứng đầy đủ không?
- Dữ liệu có thể nhập vào hệ thống khác bằng công cụ nào?
- Những phần nào cần chuyển đổi hoặc viết lại?
- Secret, key và credential được xử lý ra sao?
- Làm sao chứng minh workload sau migration vẫn hoạt động đúng?

## Phân biệt export, backup, replication và portability

Các cơ chế này liên quan nhưng không thể thay thế lẫn nhau.

| Cơ chế | Mục đích chính | Kết quả | Giới hạn |
|---|---|---|---|
| Backup | Khôi phục sau mất mát hoặc lỗi | Bản sao có thể restore | Có thể phụ thuộc định dạng và dịch vụ backup của provider |
| Replication | Duy trì bản sao gần thời gian thực | Dữ liệu đồng bộ sang replica | Replica có thể cùng provider, cùng region hoặc cùng failure domain |
| Export | Lấy dữ liệu ra khỏi hệ thống | File, stream hoặc API response | Chưa chắc có thể nhập vào nền tảng khác |
| Portability | Chuyển dữ liệu và hành vi sang môi trường khác | Dữ liệu cùng metadata và mapping có thể sử dụng | Có thể cần chuyển đổi, thay thế capability hoặc viết lại |
| Exit plan | Quản lý toàn bộ quá trình rời nền tảng | Quy trình, owner, cutover và decommission | Cần được kiểm thử và cập nhật liên tục |

Backup trả lời câu hỏi làm thế nào phục hồi dữ liệu trong hệ thống tương thích. Export trả lời câu hỏi làm thế nào lấy dữ liệu ra. Portability còn phải xử lý semantics, dependency, identity, policy và khả năng vận hành ở đích.

Ví dụ, snapshot database có thể restore tốt vào cùng loại database nhưng không thể nhập trực tiếp vào một database engine khác. Một export JSON của service catalog có thể đọc được nhưng thiếu owner references, permissions hoặc relation tới repository. Một bản sao object storage có thể chứa artifact nhưng thiếu manifest và provenance để xác minh artifact nào đang chạy.

## Xác định phạm vi dữ liệu cần xuất

Bước đầu tiên là lập inventory. Không nên bắt đầu bằng cách gọi API export của provider rồi coi kết quả là đầy đủ. Hãy liệt kê các tài sản IDP tạo ra, lưu trữ hoặc quản lý, xác định system of record và owner của từng loại.

### Control plane assets

Control plane chứa metadata và định nghĩa điều khiển cách IDP hoạt động:

- Service catalog entities, metadata, owner và lifecycle.
- Project templates, template versions và generated metadata.
- Golden path definitions và workflow configuration.
- Self-service API contracts, schemas và client configuration.
- Policy bundles, policy version và decision records.
- Resource offerings, plans và capability catalog.
- Environment definitions, network profiles và runtime profiles.
- Identity mappings, team membership references và access policies.
- Integration configuration và provider adapter mappings.
- Approval rules, workflow definitions và operation history.
- Quota definitions, budget references và allocation metadata.
- Platform configuration, feature flags và routing rules.
- Audit records, change history và administrative events.
- Documentation, runbooks và support metadata.

### Data plane assets

Data plane là các workload và dữ liệu do platform provision hoặc kết nối:

- Source repositories và Git history.
- Infrastructure-as-code và deployment manifests.
- Container images, packages và build artifacts.
- Database contents, schema, indexes và migration history.
- Object storage, files và snapshots.
- Queue messages, topics, offsets và event schemas.
- Runtime configuration và non-secret environment variables.
- Logs, metrics, traces và alert definitions.
- Certificates và secret references.
- DNS records, endpoint mappings và network configuration.
- Persistent volumes và backup retention metadata.
- Service dependencies và external integration references.

### Phân loại theo mức độ quan trọng

| Nhóm dữ liệu | Ví dụ | Mức ưu tiên khi exit |
|---|---|---|
| Business-critical data | Database, object data, source repositories | Rất cao |
| Configuration and definitions | IaC, templates, policies, pipeline | Rất cao |
| Identity and ownership metadata | Team, service owner, access mapping | Cao |
| Operational history | Audit, deployment, operation history | Cao theo retention |
| Observability data | Logs, metrics, traces | Theo nhu cầu điều tra và retention |
| Reproducible artifacts | Container images, packages | Cao nếu không thể rebuild |
| Ephemeral data | Cache, temporary build workspace | Thường thấp |
| Secrets and private keys | Tokens, private keys, credentials | Xử lý riêng; thường rotate hoặc reissue |

Mức ưu tiên phụ thuộc vào workload, compliance, recovery objectives và khả năng tái tạo. Không nên mặc định logs có thể bỏ qua; với một số hệ thống, audit trail hoặc security logs là dữ liệu bắt buộc phải giữ.

## Lập data inventory và ownership

Mỗi data asset cần có owner, source of truth, classification, export method và retention. Nếu một field được lưu trong nhiều hệ thống, phải xác định nơi có thẩm quyền và quy tắc reconcile.

Một inventory entry nên bao gồm:

- Asset ID và tên dễ hiểu.
- Data domain và resource scope.
- Business owner và technical owner.
- System of record.
- Classification và sensitivity.
- Provider/service hiện tại.
- Export mechanism và format.
- Schema/version.
- Full export và incremental export support.
- Expected size và growth rate.
- Retention và deletion requirement.
- Encryption and key ownership.
- Dependency và target system.
- RPO/RTO hoặc migration window nếu áp dụng.
- Last successful export và last restore test.

Ví dụ inventory:

~~~yaml
assets:
  - id: service-catalog
    owner: developer-platform
    sourceOfTruth: platform-catalog
    classification: internal
    export:
      method: api-and-object-bundle
      format: jsonl
      schemaVersion: v2
      full: true
      incremental: true
    retention:
      source: organization-policy
    target:
      candidates:
        - internal-catalog
        - git-backed-catalog

  - id: orders-database
    owner: team-commerce
    sourceOfTruth: managed-postgresql
    classification: confidential
    export:
      method: logical-dump-and-change-stream
      format: sql-and-wal
      full: true
      incremental: true
    target:
      candidates:
        - managed-postgresql-target
        - self-managed-postgresql
~~~

Ví dụ minh họa. Inventory thực tế cần ghi thêm size, encryption, data residency, dependency, restore procedure và owner approval.

### Xác định system of record

Một resource có thể xuất hiện trong catalog, cloud provider, CMDB và repository. Không phải bản ghi nào cũng có quyền quyết định.

Ví dụ:

- Service owner và lifecycle có thể có source of truth trong service catalog.
- Runtime state có thể có source of truth trong Kubernetes API.
- Billing actual có thể có source of truth trong provider billing export.
- Desired configuration có thể nằm trong Git.
- Secret value có thể do secret manager quản lý.
- Deployment history có thể được tổng hợp từ delivery controller và audit log.

Exit plan cần chỉ rõ dữ liệu nào được export từ nguồn nào, cách xử lý bản sao và cách phát hiện conflict. Không nên lấy catalog snapshot làm bằng chứng rằng mọi runtime resource đang tồn tại hoặc có trạng thái giống metadata.

## Thiết kế export contract

Export cần có contract ổn định để consumer và công cụ migration biết dữ liệu có cấu trúc gì, cách phân trang, cách tiếp tục và cách xác minh.

Một export contract nên mô tả:

- Asset types và scope được hỗ trợ.
- Schema và versioning.
- Full snapshot và incremental changes.
- Pagination hoặc streaming behavior.
- Snapshot consistency và cutoff time.
- Ordering hoặc sequence semantics.
- Deletion/tombstone representation.
- Retry, checkpoint và resume behavior.
- Rate limit và backpressure.
- Encryption và key management.
- Manifest, checksum và record count.
- Error handling và partial export semantics.
- Retention của export package.
- Compatibility và deprecation policy.

Contract phải phân biệt “export hoàn tất” với “mọi asset đều được xuất thành công”. Nếu một phần bị lỗi, manifest cần đánh dấu incomplete và chỉ rõ asset nào cần retry.

### Định dạng mở và có thể xử lý tự động

Chọn format theo loại dữ liệu:

| Dữ liệu | Định dạng có thể cân nhắc | Lưu ý |
|---|---|---|
| Catalog/configuration | JSON, YAML, JSON Lines | Có schema, stable ID và version |
| Relational database | SQL dump, logical replication stream | Kiểm tra engine/version compatibility |
| Object data | File gốc, archive, manifest | Giữ metadata, content type và checksum |
| Events | JSON/Avro/Protobuf với schema registry | Giữ ordering, key và offset semantics |
| Source code | Git bundle hoặc mirror | Giữ refs, tags, branches và LFS objects |
| Container artifacts | OCI image/archive và registry copy | Giữ digest, signature và provenance |
| Logs/metrics/traces | OpenTelemetry-compatible export hoặc vendor-neutral format | Giữ timestamp, labels và resource attributes |
| Policies | Rego, YAML hoặc policy source | Giữ version, test và dependency |
| Workflow definitions | YAML/JSON hoặc source DSL | Kiểm tra semantics của engine đích |

Định dạng mở giảm chi phí chuyển đổi nhưng không bảo đảm hai nền tảng có cùng semantics. Một file YAML vẫn có thể tham chiếu custom resource hoặc API chỉ có ở provider cũ. Export package cần kèm dependency manifest và migration mapping.

### Schema và versioning

Mỗi export package nên ghi schema version, producer version, export tool version và timestamp. Schema cần hỗ trợ compatibility và migration.

Ví dụ:

~~~json
{
  "exportId": "exp-2026-12-01-0042",
  "assetType": "service-catalog",
  "schemaVersion": "2.1",
  "producer": {
    "platform": "internal-developer-platform",
    "version": "5.4.0"
  },
  "createdAt": "2026-12-01T04:00:00Z",
  "snapshot": {
    "consistency": "point-in-time",
    "watermark": "catalog-sequence-98421"
  },
  "content": {
    "format": "jsonl",
    "records": 18240,
    "sha256": "example-digest"
  },
  "complete": true
}
~~~

Digest ở ví dụ chỉ mang tính minh họa. Trong triển khai thật phải tính checksum trên byte thực tế, lưu thuật toán và cách canonicalize manifest. Schema migration cần có tool hoặc tài liệu chuyển version cũ sang version mới.

## Full export và incremental export

Full export tạo một bản snapshot toàn bộ dữ liệu trong scope. Incremental export chỉ ghi lại thay đổi kể từ một watermark hoặc checkpoint trước đó.

### Full export

Phù hợp khi:

- Khởi tạo bản sao độc lập.
- Tạo baseline trước migration.
- Kiểm tra khả năng phục hồi.
- Dữ liệu nhỏ hoặc thay đổi ít.
- Cần một snapshot nhất quán để đối chiếu.

Full export có thể tốn thời gian, băng thông và storage. Nếu dữ liệu thay đổi trong lúc export, cần snapshot isolation hoặc watermark rõ ràng để không bỏ sót thay đổi.

### Incremental export

Phù hợp khi:

- Database lớn.
- Workload vẫn hoạt động trong giai đoạn chuẩn bị migration.
- Cần giảm thời gian cutover.
- Cần duy trì bản sao liên tục ở môi trường đích.

Incremental export cần sequence, cursor, transaction log position hoặc event offset. Cần có cơ chế replay và deduplicate để retry không làm mất hoặc nhân đôi dữ liệu.

### Kết hợp full snapshot và delta

Một quy trình thường dùng:

1. Tạo full snapshot tại watermark W0.
2. Import snapshot vào target.
3. Tiếp tục capture changes sau W0.
4. Replay delta theo thứ tự.
5. Kiểm tra lag và data consistency.
6. Khi cutover, tạm dừng ghi hoặc dùng cơ chế dual-write được kiểm soát.
7. Capture final delta tới watermark Wn.
8. Replay tới Wn và xác minh target.
9. Chuyển traffic hoặc writer sang target.
10. Theo dõi và giữ khả năng rollback theo thời hạn đã định.

~~~mermaid
sequenceDiagram
    participant S as Source platform
    participant E as Export pipeline
    participant T as Target platform
    participant V as Validation

    S->>E: Create full snapshot at W0
    E->>T: Transfer snapshot bundle
    T->>V: Import and validate baseline
    S->>E: Stream changes after W0
    E->>T: Replay incremental changes
    T->>V: Compare counts and checksums
    S->>E: Final delta at Wn
    E->>T: Apply through Wn
    T->>V: Verify cutover readiness
~~~

Không nên giả định mọi hệ thống đều hỗ trợ delta export. Với hệ thống chỉ có full export, cần lập kế hoạch freeze window, chấp nhận downtime hoặc dùng application-level synchronization.

## Đảm bảo tính nhất quán và toàn vẹn

Export có thể tạo file hợp lệ nhưng không phản ánh một trạng thái nhất quán. Ví dụ catalog metadata nói service đã có database binding nhưng database snapshot được tạo trước khi binding hoàn tất. Khi import, các reference có thể trỏ tới tài nguyên không tồn tại.

### Consistency model

| Mô hình | Ý nghĩa | Trường hợp sử dụng |
|---|---|---|
| Point-in-time snapshot | Các record đại diện cùng một thời điểm logic | Database và catalog snapshot |
| Transaction-consistent | Không chứa trạng thái nửa transaction | Relational database |
| Eventual consistency | Các nguồn có thể lệch tạm thời | Nhiều controller và inventory |
| Change-stream consistency | Có watermark để replay thay đổi sau snapshot | Online migration |
| Application-consistent | Ứng dụng được quiesce hoặc flush trước export | Database, queue và file store |

Một export bundle có thể gồm nhiều hệ thống không hỗ trợ global transaction. Khi đó manifest phải ghi thời điểm và watermark của từng source, mức consistency đạt được và khoảng lệch có thể tồn tại.

### Integrity checks

Các kiểm tra thường cần:

- Record count trước và sau export/import.
- Checksum theo file, object hoặc chunk.
- Database row counts và logical checks.
- Referential integrity.
- Object size, metadata và content hash.
- Git refs, commit IDs và LFS object presence.
- Container image digest và signature verification.
- Event sequence/offset continuity.
- Schema validation.
- Sampled application-level read checks.
- Reconciliation report cho missing/extra records.

Không nên chỉ so sánh số record. Hai bản dữ liệu có cùng số dòng nhưng nội dung khác vẫn là migration lỗi. Với dữ liệu quan trọng, kết hợp checksum, query-based validation và business invariant.

### Manifest và evidence

Mỗi export package nên có manifest bất biến ghi:

- Export ID và thời gian.
- Source system/version.
- Scope và filter.
- Schema version.
- Snapshot watermark.
- File list, size và checksum.
- Encryption metadata.
- Record/object count.
- Warning và error.
- Completeness state.
- Người hoặc workload identity khởi tạo.
- Validation result và tool version.

Manifest cho phép operator biết package nào đầy đủ, có thể kiểm tra và được phép import. Không dùng tên file hoặc timestamp làm bằng chứng duy nhất.

## Bảo mật đường xuất dữ liệu

Export thường gom nhiều dữ liệu nhạy cảm vào một nơi. Một bundle chứa catalog, database, audit và configuration có thể có mức rủi ro cao hơn từng hệ thống riêng lẻ.

### Access control

Chỉ workload identity hoặc operator được ủy quyền mới được tạo export. Phạm vi quyền nên giới hạn theo:

- Organization, tenant hoặc team.
- Asset type và resource scope.
- Môi trường.
- Data classification.
- Export purpose.
- Thời hạn quyền.
- Destination được phê duyệt.

Tách quyền tạo export, tải package, giải mã và import nếu rủi ro yêu cầu separation of duties. Các thao tác cần audit gồm ai yêu cầu, phạm vi nào, package nào được tạo, ai tải và ai import.

### Encryption và key ownership

- Mã hóa dữ liệu khi truyền bằng TLS.
- Mã hóa export package khi lưu.
- Dùng key do tổ chức kiểm soát nếu cần khả năng giải mã độc lập với provider.
- Lưu key material tách khỏi export bundle.
- Quản lý rotation, revocation và recovery.
- Kiểm tra target có thể sử dụng encryption model phù hợp.
- Không ghi key hoặc credential vào manifest.

Nếu export được mã hóa bằng key chỉ provider cũ quản lý, tổ chức có thể không giải mã được sau khi đóng tài khoản. Exit plan phải xác định ai sở hữu key và thử giải mã từ môi trường độc lập.

### Secrets và certificates

Không nên coi secrets là dữ liệu cấu hình thông thường. Việc export secret value có thể tạo thêm rủi ro và làm credential cũ tiếp tục tồn tại sau migration.

Một chiến lược an toàn thường là:

- Export secret references, names, versions và ownership metadata.
- Tạo lại secret trong secret manager đích.
- Rotate token, password và certificate private key khi phù hợp.
- Reissue certificate từ CA được chấp nhận.
- Cập nhật workload identity và secret binding.
- Thu hồi credential cũ sau khi cutover.
- Kiểm tra không còn workload sử dụng secret source cũ.

Một số secret cần được chuyển theo quy trình được phê duyệt, nhưng phải có encryption, access logging, retention ngắn và separation of duties. Không đưa secret plaintext vào Git hoặc export manifest.

### Data minimization và retention

Chỉ xuất dữ liệu cần cho mục đích migration, continuity, audit hoặc retention. Xác định thời hạn lưu package, vị trí lưu, người có quyền truy cập và cách xóa an toàn. Nếu có dữ liệu cá nhân hoặc dữ liệu thuộc phạm vi kiểm soát, cần áp dụng classification và policy tương ứng của tổ chức.

## Portability của control plane

Control plane thường chứa logic và metadata làm cho IDP hoạt động. Nếu chỉ chuyển workload mà bỏ lại catalog, templates và policy, tổ chức có thể mất khả năng quản trị service sau migration.

### Service catalog

Cần export:

- Stable service ID.
- Name, description, owner và lifecycle state.
- Repository URL và source reference.
- System/domain/group relationships.
- API and dependency metadata.
- Runtime/environment references.
- Documentation and runbook links.
- Tags, annotations và custom fields.
- Change history nếu cần.

URL hoặc provider-specific entity reference cần được mapping. Khi target catalog dùng ID khác, phải giữ cross-reference giữa source ID và target ID để audit và reconcile.

### Templates và golden paths

Export source code, template metadata, version, parameters, overlays, scaffolding actions và test fixtures. Xác định phần nào phụ thuộc vào plugin hoặc API độc quyền.

Một template có thể tạo repository, pipeline và cloud resource bằng action riêng của provider. Chuyển file template mà không thay các action đó không tạo ra một golden path portable. Cần inventory action dependencies và cung cấp implementation thay thế hoặc migration guide.

### Policy và governance

Export policy source, bundle version, input schema, test suite, exception metadata và decision records. Không chỉ export policy result vì target cần có rule để đánh giá request mới.

Policy engine có thể có built-in function riêng. Cần kiểm tra semantics giữa source và target; cùng một biểu thức có thể cho kết quả khác nếu input, type hoặc function khác nhau.

### API và integration

Export OpenAPI/AsyncAPI, schema, client configuration, webhook definitions và adapter mapping. Thay provider có thể cần đổi endpoint, auth flow, error mapping, pagination và async operation behavior.

Tách platform contract khỏi provider-specific implementation giúp migration dễ hơn. Nếu consumer gọi thẳng API của provider, cần lập danh sách caller và migration plan cho từng integration.

### Workflow và approval

Export workflow definitions, state model, transition, retry policy, timeout, approval rules và audit history. Workflow đang chạy có thể chứa state không thể serialize trực tiếp sang engine khác.

Có thể phải drain operation, để hoàn tất ở source hoặc chuyển trạng thái sang một operation mới ở target. Cần quyết định cách ánh xạ trạng thái đang chạy, thất bại hoặc chờ approval; không nên import workflow state một cách mù quáng.

## Portability của data plane và workload

Data plane cần chuyển được dữ liệu và cách workload vận hành.

### Source code và infrastructure-as-code

Git mirror hoặc bundle nên giữ:

- Branches, tags và commit history.
- Protected branch rules nếu cần tái tạo.
- Git LFS objects.
- Submodule references.
- Repository metadata và ownership.
- CI/CD definitions.
- IaC modules, state và provider dependencies.
- Release tags và artifact references.

IaC state có thể chứa resource ID và attribute riêng của provider. Không nên sửa state bằng thao tác tìm-thay thế. Cần dùng import, state migration hoặc tái tạo resource theo quy trình của IaC tool và kiểm tra drift.

### Container images và packages

Nếu target registry khác, cần copy image theo digest và xác minh:

- Manifest list và multi-architecture layers.
- Tags và immutable digest.
- Signature và attestation.
- SBOM và provenance.
- Vulnerability scan metadata.
- Retention policy và repository permissions.
- Pull secret và runtime access.

Một tag có thể bị thay đổi; digest là định danh nội dung phù hợp hơn cho việc xác minh. Nếu image không còn được lưu, phải biết source commit và pipeline nào có thể rebuild.

### Database

Database migration cần chọn phương pháp theo engine, kích thước, downtime và consistency requirement:

- Logical dump/restore.
- Native replication.
- Change data capture.
- Snapshot plus transaction log replay.
- Application-level export/import.
- Dual-write có reconciliation nếu thực sự cần.

Kiểm tra engine version, extensions, collation, encoding, timezone, sequences, users, grants, stored procedures, triggers và query behavior. Một dump thành công không chứng minh ứng dụng tương thích với engine đích.

### Object storage và file data

Cần giữ object key, content, metadata, content type, versioning, retention, legal hold nếu có, lifecycle rules và access policy. Kiểm tra multipart object, large file, checksum và object lock semantics.

### Messaging và event streams

Queue/topic migration phải xem xét:

- Topic và partition configuration.
- Message key và ordering guarantee.
- Consumer group offsets.
- Retention và compaction.
- Schema registry và compatibility rules.
- Dead-letter queues.
- Producer/consumer identity.
- Message replay và duplicate handling.

Không phải mọi queue đều có thể chuyển offset chính xác giữa hai hệ thống. Ứng dụng có thể cần replay từ timestamp hoặc business checkpoint và đảm bảo consumer idempotent.

### Observability data

Có thể chuyển dashboard, alert rules, recording rules, trace sampling và routing configuration. Historical logs/metrics/traces có thể được export theo retention hoặc nhu cầu điều tra.

Cần giữ resource attributes, service identity, timestamp, units và label semantics. Nếu target observability dùng metric name hoặc label khác, cần mapping và xác minh dashboard/alert không đổi ý nghĩa.

## Đánh giá lock-in và mức độ portability

Không phải mọi dependency độc quyền đều cần loại bỏ. Một managed service có thể mang lại giá trị lớn hơn chi phí lock-in. Điều quan trọng là biết lock-in nằm ở đâu, chi phí thoát ra sao và có phương án thực tế không.

### Portability assessment

| Chiều đánh giá | Câu hỏi | Dấu hiệu rủi ro |
|---|---|---|
| Data access | Có export API hoặc format chuẩn không? | Chỉ tải thủ công hoặc giới hạn theo UI |
| Data completeness | Có lấy đủ metadata, history và relation không? | Export chỉ chứa current state |
| Schema | Có schema và version không? | Format không công bố |
| Consistency | Có snapshot hoặc watermark không? | Export có thể bỏ sót thay đổi |
| Importability | Có thể import vào target không? | Không có mapping hoặc tool |
| Identity | Có thể tái tạo principal và permission không? | Role gắn với provider-specific ID |
| Workflow | Có thể chuyển state và automation không? | Phụ thuộc engine độc quyền |
| Runtime | Workload có chạy ở target không? | Dùng API hoặc resource đặc thù |
| Secrets | Key và credential do ai kiểm soát? | Chỉ provider cũ có thể giải mã |
| Cost | Exit có phí egress hoặc license không? | Chi phí chuyển dữ liệu rất cao |
| Time | Mất bao lâu để export/import và cutover? | Không thể đáp ứng migration window |
| Skills | Team có kỹ năng vận hành target không? | Phụ thuộc chuyên gia/provider đơn lẻ |

Có thể chấm mức portability theo từng domain: high, medium hoặc low, nhưng cần ghi evidence và assumptions. Một điểm số tổng có thể che giấu một dependency critical; nên giữ risk register theo asset và capability.

### Lock-in có chủ đích

Một tổ chức có thể chấp nhận lock-in khi lợi ích managed capability lớn và exit cost được hiểu rõ. Quyết định cần ghi:

- Capability nào độc quyền.
- Giá trị thu được.
- Alternative đã xem xét.
- Data export và migration support hiện có.
- Chi phí egress, contract và thời gian chuyển đổi.
- Rủi ro nếu provider ngừng hỗ trợ.
- Trigger để đánh giá lại.

Mục tiêu không phải loại bỏ mọi provider-specific feature. Mục tiêu là tránh phụ thuộc không được nhận biết hoặc không có owner.

## Xây dựng exit plan

Exit plan phải cụ thể theo platform, workload và data domain. Một tài liệu chung kiểu “có thể export khi cần” không đủ để thực hiện migration.

### Exit triggers

Một trigger có thể là:

- Provider thông báo end-of-life hoặc thay đổi contract.
- Cost forecast vượt ngưỡng trong nhiều kỳ.
- SLO hoặc availability không đạt cam kết.
- Security/compliance risk không thể giảm.
- Tổ chức chuyển chiến lược hoặc hợp nhất platform.
- Region hoặc residency requirement thay đổi.
- Một capability quan trọng không còn được hỗ trợ.
- Incident cho thấy failure domain hoặc dependency quá tập trung.

Trigger cần có threshold, owner, evidence source và decision authority. Không nên chờ tới ngày cuối cùng của hợp đồng mới bắt đầu inventory.

### Exit decision record

Một decision record nên ghi:

- Lý do rời hoặc thay đổi scope.
- Platform/source và target.
- Workload/data domains trong phạm vi.
- Những phần được giữ lại, chuyển đổi hoặc retire.
- RPO/RTO và downtime tolerance.
- Cost, timeline và migration capacity.
- Security, privacy và compliance requirements.
- Dependency, owner và approval.
- Cutover strategy và rollback condition.
- Acceptance criteria.
- Decommission date và retention plan.

### Các giai đoạn của exit plan

1. **Assess:** inventory, dependency map, lock-in và risk.
2. **Select target:** đánh giá capability, SLO, security, cost và skills.
3. **Design mapping:** source-to-target schema, identity, policy và runtime mapping.
4. **Prepare export path:** quyền, storage, key, format, tooling và schedule.
5. **Pilot:** chọn workload ít rủi ro để kiểm chứng.
6. **Bulk migration:** chuyển baseline và dữ liệu lớn.
7. **Continuous sync:** đồng bộ delta nếu cần.
8. **Cutover:** freeze hoặc chuyển writer, áp dụng final delta và đổi traffic.
9. **Validate:** kiểm tra dữ liệu, behavior, security và observability.
10. **Stabilize:** theo dõi target, xử lý lỗi và duy trì rollback window.
11. **Decommission:** thu hồi credential, xóa resource và đóng hợp đồng theo policy.
12. **Review:** ghi lại lessons learned và cập nhật portability assessment.

~~~mermaid
flowchart TD
    A["Exit trigger or strategic decision"] --> B["Inventory and dependency assessment"]
    B --> C["Select target and define acceptance criteria"]
    C --> D["Build export and mapping pipeline"]
    D --> E["Pilot migration"]
    E --> F{"Pilot validated?"}
    F -->|No| D
    F -->|Yes| G["Bulk export and import"]
    G --> H["Incremental synchronization"]
    H --> I["Freeze writes and apply final delta"]
    I --> J["Cut over traffic and operations"]
    J --> K{"Target meets acceptance criteria?"}
    K -->|No| L["Rollback or remediate"]
    K -->|Yes| M["Stabilize and monitor"]
    M --> N["Revoke old access and decommission"]
~~~

## Source-to-target mapping

Migration thường không phải sao chép một-một. Source và target có thể dùng model khác nhau.

Mapping cần xác định:

- Source asset type và target resource type.
- Stable ID và target ID.
- Field mapping, enum mapping và unit conversion.
- Default value và missing/null semantics.
- Owner/team mapping.
- Identity principal và permission mapping.
- Policy equivalent hoặc replacement.
- Dependency ordering.
- Unsupported feature và workaround.
- Data transformation và validation rule.
- Reconciliation key.

Ví dụ service catalog có entity kind Service và target catalog dùng Component. Mapping phải xác định field owner, lifecycle, system, domain, repository và relation; chỉ đổi tên kind không đủ nếu semantics khác nhau.

### Mapping manifest

~~~yaml
mappings:
  - sourceType: platform.service
    sourceId: svc-orders
    targetType: catalog.component
    targetId: component-orders
    fields:
      owner: team-commerce
      lifecycle: production
      repository: https://git.example/orders
    validation:
      required:
        - owner
        - repository
      checks:
        - owner-exists
        - repository-accessible
        - dependencies-resolved

  - sourceType: platform.secret-binding
    sourceId: binding-db-orders
    targetType: secret-manager.binding
    targetId: binding-orders-db
    transformation:
      strategy: recreate-and-rotate
~~~

Mapping manifest cần version và review. Không đưa secret value vào manifest. Target IDs nên được ghi lại để các hệ thống khác có thể reconcile sau migration.

## Identity, access và trust khi rời nền tảng

Identity thường là dependency khó thấy. Resource có thể chuyển thành công nhưng workload không còn quyền đọc secret, pull image hoặc ghi log.

Cần inventory:

- Human users và group membership.
- Workload identities và service accounts.
- Role bindings và permission scopes.
- Federated identity trust.
- Certificate authorities và certificate profiles.
- API tokens, service credentials và integration secrets.
- Audit principals và ownership references.

### Mapping identity

Không nên sao chép nguyên provider-specific principal ID rồi giả định target nhận diện được. Tạo mapping từ source principal tới target principal, xác minh owner và scope. Nếu không thể giữ identity, cấp identity mới và cập nhật workload binding.

Quy trình nên bao gồm:

1. Export identity metadata và access policy.
2. Resolve owner và source principal.
3. Tạo target principal hoặc workload identity.
4. Áp dụng least privilege.
5. Kiểm tra access bằng test workload.
6. Chuyển workload sang identity mới.
7. Thu hồi source credential sau cutover.
8. Audit permission còn sót.

### Trust boundary

Trong migration, có thể tồn tại giai đoạn source và target cùng hoạt động. Không nên mở quyền rộng để làm cho replication dễ hơn. Dùng credential ngắn hạn, scope nhỏ, network path được phê duyệt và audit riêng cho migration worker.

## Cutover, rollback và coexistence

Cutover là thời điểm chuyển hoạt động chính từ source sang target. Đây là bước có rủi ro cao vì có thể phát sinh ghi dữ liệu đồng thời, traffic split hoặc trạng thái không đồng bộ.

### Chọn cutover strategy

| Chiến lược | Cách làm | Phù hợp |
|---|---|---|
| Big bang | Chuyển toàn bộ trong một maintenance window | Workload nhỏ, downtime chấp nhận được |
| Phased | Chuyển theo service, team hoặc domain | Nhiều workload độc lập |
| Blue/green | Chuẩn bị target song song rồi đổi traffic | Service stateless hoặc có replication |
| Strangler | Chuyển từng capability và route traffic dần | Platform lớn, cần thay từng phần |
| Read replica then promote | Đồng bộ database rồi promote target | Database hỗ trợ replication phù hợp |
| Dual-write | Ghi vào hai nơi trong giai đoạn ngắn | Chỉ khi semantics và reconciliation được thiết kế kỹ |

Dual-write có thể tạo divergence nếu một phía thành công và phía kia thất bại. Không dùng dual-write như một cách đơn giản để tránh downtime; cần idempotency, outbox/CDC, reconciliation và quy tắc xử lý conflict.

### Cutover checklist

Trước cutover:

- Export/import baseline đã hoàn tất.
- Delta lag nằm trong ngưỡng.
- Target identity và access đã được kiểm tra.
- DNS, certificate, routing và network đã sẵn sàng.
- Quota, capacity và SLO target đã được xác nhận.
- Dashboard, alert và on-call đã hoạt động.
- Owner và approver đang sẵn sàng.
- Rollback decision point và communication đã rõ.
- Backup/snapshot cuối được xác minh.
- Không còn migration blocker nghiêm trọng.

Trong cutover:

1. Thông báo maintenance hoặc freeze window.
2. Dừng hoặc giới hạn write theo plan.
3. Chờ in-flight operation hoàn tất hoặc xử lý theo rule.
4. Capture final snapshot/delta.
5. Replay tới final watermark.
6. Kiểm tra count, checksum và business invariant.
7. Chuyển writer, endpoint hoặc routing.
8. Chạy smoke test và synthetic transaction.
9. Theo dõi error rate, latency, queue lag và data consistency.
10. Ghi lại thời điểm chuyển và owner xác nhận.

Sau cutover:

- Theo dõi target theo canary/guardrail.
- Giữ source read-only hoặc standby trong rollback window nếu policy cho phép.
- Kiểm tra các integration, scheduled job và alert route.
- Đối chiếu dữ liệu phát sinh sau cutover.
- Thu hồi credential cũ khi đã hết rollback window.
- Chỉ decommission sau khi owner xác nhận acceptance criteria.

### Rollback condition

Rollback cần có điều kiện định lượng và quyền quyết định. Ví dụ:

- Data integrity check thất bại.
- Error rate vượt threshold trong thời gian xác định.
- SLO target vi phạm nghiêm trọng.
- Critical dependency không hoạt động.
- Security control hoặc audit logging không đáp ứng.
- Delta lag không thể bắt kịp trong cửa sổ cho phép.

Rollback database có ghi dữ liệu ở target là phức tạp. Không thể chỉ đổi DNS về source nếu source không nhận các write mới. Cần quy định write freeze, reverse replication hoặc reconciliation để tránh mất dữ liệu. Nếu không có reverse sync an toàn, phải dừng write và có quyết định rõ về authoritative copy.

## Xác minh sau migration

Acceptance criteria cần được định nghĩa trước khi migration. Không nên chỉ dựa vào “import job succeeded”.

### Data validation

- Số record/object và checksum.
- Foreign key và relationship.
- Schema/version validation.
- Database constraints và sequence.
- Object metadata và retention.
- Event offsets và replay completeness.
- Audit record coverage.
- Source-to-target mapping completeness.
- Missing, duplicate và orphan resource.
- Data freshness và replication lag.

### Functional validation

- Developer đăng nhập và thấy đúng service.
- Owner có thể thực hiện action được phép.
- Template tạo repository đúng cấu trúc.
- Pipeline build và publish artifact.
- Deployment đạt Ready.
- Adapter provision dependency.
- Secret binding hoạt động với identity mới.
- Logs, metrics, traces và alert tới đúng nơi.
- Policy chặn request không hợp lệ.
- Audit event ghi đúng actor và operation.
- Quota, budget và billing mapping hoạt động.

### Operational validation

- Runbook và escalation đã cập nhật.
- On-call biết cách xử lý lỗi.
- Backup và restore target đã thử.
- SLO và alert có baseline.
- Capacity đủ cho peak và failover.
- Cost allocation và billing đúng.
- Support channel và ownership rõ.
- Exit package và evidence được lưu theo retention.

## Diễn tập portability và exit readiness

Exit plan không được xem là hoàn chỉnh chỉ vì đã viết tài liệu. Cần chạy thử export, import và validation định kỳ.

Các loại drill:

- **Export drill:** tạo package, kiểm tra completeness, checksum và access.
- **Restore drill:** import vào môi trường độc lập và xác minh dữ liệu.
- **Portability drill:** chạy một workload hoặc capability trên target thay thế.
- **Cutover rehearsal:** diễn tập freeze, final delta, routing và rollback.
- **Credential rotation drill:** chuyển identity và thu hồi credential cũ.
- **Provider outage exercise:** xác minh quy trình truy cập dữ liệu khi control plane cũ không khả dụng.

Drill cần có scope nhỏ nhưng đại diện. Không nhất thiết di chuyển toàn bộ production mỗi quý; có thể chọn một service, database hoặc catalog domain và kiểm tra các bước chính.

### Tần suất và evidence

| Drill | Tần suất tham khảo | Evidence |
|---|---|---|
| Automated export | Hàng ngày/tuần theo data criticality | Manifest, checksum, status |
| Restore sample | Hàng tháng/quý | Restore report và validation |
| Portability test | Hàng quý hoặc sau thay đổi lớn | Target deployment evidence |
| Exit tabletop | Hàng năm hoặc khi có trigger | Decision log, owner, gap list |
| Cutover rehearsal | Trước migration thực tế | Timing, rollback result |
| Access/credential review | Theo chu kỳ security | Permission diff và revocation evidence |

Tần suất cần dựa trên RPO/RTO, tốc độ thay đổi và rủi ro. Một export chạy mỗi đêm nhưng chưa từng import thành công không chứng minh khả năng phục hồi.

## Metrics cho export và exit readiness

Cần đo cả việc export có chạy và khả năng sử dụng dữ liệu sau export.

| Metric | Ý nghĩa |
|---|---|
| Export success rate | Tỷ lệ export hoàn tất theo lịch |
| Export coverage | Tỷ lệ asset thuộc inventory đã được export |
| Export freshness | Tuổi của bản export gần nhất |
| Incremental lag | Độ trễ giữa source change và target copy |
| Integrity pass rate | Tỷ lệ package vượt checksum/schema validation |
| Restore success rate | Tỷ lệ restore test thành công |
| Restore duration | Thời gian khôi phục tới trạng thái dùng được |
| Portability coverage | Tỷ lệ critical capability có đường chuyển được kiểm chứng |
| Unsupported dependency count | Số dependency chưa có phương án thay thế |
| Exit lead time | Thời gian ước lượng để chuyển khỏi provider |
| Data egress cost | Chi phí xuất dữ liệu |
| Manual migration steps | Số bước cần can thiệp thủ công |
| Credential rotation coverage | Tỷ lệ credential đã được thay sau migration |
| Reconciliation gap | Số asset thiếu, thừa hoặc sai mapping |
| Exit drill findings | Số vấn đề phát hiện và thời gian đóng |

Không nên đặt target 100% cho mọi metric nếu có asset không cần export hoặc không thể portable hợp lý. Nhưng mỗi ngoại lệ phải có lý do, owner, risk acceptance và phương án xử lý.

## Ví dụ: chuyển IDP và workload sang nền tảng đích

Giả sử tổ chức đang dùng một IDP dựa trên managed Kubernetes, managed PostgreSQL, hosted Git integration và một catalog service. Provider thay đổi điều khoản hỗ trợ và chi phí, nên tổ chức quyết định chuyển control plane sang nền tảng mới và di chuyển một nhóm workload trước.

### Inventory

Phạm vi pilot gồm:

- Catalog metadata của orders-api.
- Template và pipeline definition.
- Repository Git và image artifacts.
- Database PostgreSQL của service.
- Secret references và workload identity.
- Deployment history và operational dashboards.
- Policy baseline, quota và ownership metadata.

Team xác định source of truth cho từng asset. Git là nguồn cho application/IaC; catalog là nguồn cho ownership; database là nguồn cho transactional data; secret manager là nguồn cho secret value.

### Migration flow

1. Export catalog và template với schema version cùng manifest.
2. Mirror Git repository, tags, LFS và branch protection configuration.
3. Copy image theo digest, kiểm tra signature và SBOM.
4. Provision target runtime, network và database.
5. Import database snapshot rồi stream changes qua replication.
6. Tạo workload identity và secret binding mới; rotate credentials.
7. Import service metadata và mapping source IDs sang target IDs.
8. Deploy workload vào target với traffic nội bộ.
9. Chạy contract, smoke, security và data validation.
10. Đồng bộ delta cuối, freeze writer và chuyển traffic.
11. Theo dõi error rate, latency, database lag và business transaction.
12. Giữ source trong rollback window; sau acceptance thì revoke credential và decommission theo retention.

### Acceptance criteria

| Nhóm | Điều kiện |
|---|---|
| Data | Row counts, checksums và business invariants đạt |
| Service | orders-api đạt Ready và smoke test thành công |
| Delivery | Pipeline build/deploy từ target thành công |
| Security | Workload identity least privilege; secret cũ đã rotate |
| Observability | Logs, metrics, traces và alert có dữ liệu |
| Operations | Runbook, on-call và ownership cập nhật |
| Performance | Latency/error rate nằm trong guardrail |
| Cost | Estimate và actual được gắn đúng team/service |
| Recovery | Target backup và restore test thành công |

Nếu một điều kiện critical không đạt, pilot chưa được xem là hoàn tất. Team cần khắc phục hoặc rollback theo decision record. Khi pilot thành công, có thể mở rộng theo nhóm workload có dependency tương tự.

## Vai trò và trách nhiệm

Exit plan liên quan nhiều owner; không nên giao toàn bộ cho platform team nếu dữ liệu thuộc service owner hoặc finance/security.

| Vai trò | Trách nhiệm |
|---|---|
| Platform product owner | Phạm vi, roadmap, decision và communication |
| Platform engineering | Export tooling, catalog, control plane và orchestration |
| Service owner | Data validation, application behavior và acceptance |
| Data owner/DBA | Consistency, schema, replication và restore |
| Security | Access, encryption, key, credential rotation và audit |
| SRE/operations | SLO, cutover, rollback, runbook và incident |
| FinOps/Finance | Egress, license, cost allocation và contract cost |
| Provider/integration owner | API mapping, adapter và dependency |
| Compliance/legal owner | Retention, residency và evidence theo policy |

Mỗi asset cần một accountable owner. Nếu không có owner, migration có thể hoàn tất về mặt kỹ thuật nhưng không ai xác nhận dữ liệu đúng hoặc có quyền xóa bản cũ.

## Những sai lầm thường gặp

- **Coi backup là portability:** bản backup có thể chỉ restore được vào cùng provider.
- **Chỉ export dữ liệu chính:** bỏ quên metadata, owner, relation và audit.
- **Không có source of truth:** các hệ thống cung cấp bản ghi mâu thuẫn.
- **Dùng format mở nhưng thiếu schema:** target không hiểu semantics.
- **Không có full snapshot watermark:** thay đổi trong lúc export có thể bị mất.
- **Incremental export không có checkpoint:** retry gây thiếu hoặc trùng dữ liệu.
- **Chỉ kiểm tra record count:** không phát hiện nội dung hoặc relation sai.
- **Export secret plaintext:** tạo thêm rủi ro và kéo dài credential cũ.
- **Không kiểm soát key:** package không giải mã được sau khi đóng provider account.
- **Bỏ qua identity và policy:** workload chuyển nhưng không thể truy cập dependency.
- **Chỉ copy template:** action và plugin độc quyền vẫn không chạy ở target.
- **Không chuyển artifact provenance:** image có thể chạy nhưng không xác minh nguồn gốc.
- **Dual-write không reconciliation:** source và target diverge.
- **Không định nghĩa rollback cho dữ liệu đã ghi ở target:** quay lại source có thể mất write.
- **Decommission quá sớm:** mất cơ hội rollback hoặc audit.
- **Giữ source vô thời hạn:** tiếp tục trả phí và giữ credential không cần thiết.
- **Không diễn tập restore:** export job xanh nhưng import thực tế thất bại.
- **Không đo egress và exit lead time:** quyết định rời provider thiếu cơ sở.

## Checklist duy trì đường xuất dữ liệu và kế hoạch rời nền tảng

| Nhóm | Câu hỏi cần xác nhận |
|---|---|
| Inventory | Control plane và data plane assets đã được liệt kê chưa? |
| Ownership | Mỗi asset có business owner, technical owner và source of truth không? |
| Classification | Sensitivity, residency và retention có được xác định không? |
| Export contract | Scope, schema, version, full/incremental và error semantics có rõ không? |
| Formats | Có format có thể đọc, xử lý và import vào target không? |
| Consistency | Snapshot watermark, transaction consistency và delta capture có được định nghĩa không? |
| Integrity | Có checksum, manifest, count, schema và business validation không? |
| Security | Có access scope, encryption, key ownership, audit và retention không? |
| Secrets | Có kế hoạch recreate, rotate, reissue và revoke không? |
| Dependencies | Có inventory provider-specific API, plugin, identity, workflow và runtime không? |
| Mapping | Có source-to-target ID, schema, enum, unit và policy mapping không? |
| Target | Target có capability, capacity, SLO và skills cần thiết không? |
| Cutover | Có freeze, final delta, routing, owner và communication không? |
| Rollback | Có trigger, authoritative data source và reverse-sync strategy không? |
| Validation | Có data, functional, security và operational acceptance criteria không? |
| Drills | Export, restore, portability và cutover đã được diễn tập chưa? |
| Metrics | Có export coverage, freshness, restore success, egress và exit lead time không? |
| Decommission | Có retention, credential revocation, data deletion và contract closure không? |

## Kết luận

Duy trì đường xuất dữ liệu và kế hoạch rời nền tảng giúp tổ chức giữ quyền kiểm soát đối với dữ liệu, cấu hình và năng lực vận hành của IDP. Khả năng này cần inventory có owner, export contract có version, snapshot và delta nhất quán, manifest/checksum có thể xác minh, bảo mật key và credential, cùng mapping rõ ràng sang hệ thống đích.

Đội platform engineering nên xem exit readiness là một năng lực vận hành liên tục. Export cần được chạy và kiểm tra định kỳ; restore và portability cần được diễn tập; migration cần có acceptance criteria, cutover, rollback và decommission plan. Khi các phần này được chuẩn bị trước, tổ chức có thể thay đổi provider hoặc kiến trúc theo nhu cầu mà vẫn bảo vệ tính toàn vẹn dữ liệu, quyền truy cập, khả năng phục vụ và trách nhiệm của từng team.

