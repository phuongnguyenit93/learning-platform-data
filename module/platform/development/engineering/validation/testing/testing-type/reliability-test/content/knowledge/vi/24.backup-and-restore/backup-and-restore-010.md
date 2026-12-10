# Ghi lại phiên bản công cụ và điều kiện tái lập lần restore

*Chương: Sao lưu và khôi phục*

Trong mô-đun VALIDATION_TESTING_TYPE_RELIABILITY_TEST, một bản backup chỉ có giá trị vận hành khi nhóm có thể khôi phục nó trong một môi trường được xác định và chứng minh dữ liệu sau restore đáp ứng yêu cầu. Việc giữ file backup mà không ghi phiên bản công cụ, cấu hình, dependency và điều kiện môi trường có thể khiến lần restore sau thất bại hoặc tạo ra kết quả khác với lần diễn tập trước.

Một lần restore phụ thuộc vào nhiều yếu tố: phiên bản database engine, tiện ích backup/restore, plugin và extension, định dạng backup, hệ điều hành, kiến trúc CPU, thư viện mã hóa/nén, cấu hình, schema, key mã hóa, quyền truy cập, topology mạng, storage và thứ tự thao tác. Chỉ một thay đổi nhỏ như nâng phiên bản restore utility, đổi compression algorithm, thiếu extension package hoặc mất quyền sử dụng KMS key cũng có thể làm quá trình phục hồi không thể tiếp tục.

Vì vậy, mỗi lần backup và restore cần có một hồ sơ tái lập (reproducibility record) liên kết artifact với toolchain, môi trường, cấu hình, lệnh thực thi, dependency và kết quả xác minh. Hồ sơ phải đủ để một người vận hành khác có thể dựng lại điều kiện, thực hiện restore và so sánh kết quả mà không phải suy đoán.

Bài học này hướng dẫn cách ghi nhận phiên bản công cụ và điều kiện tái lập lần restore, quản lý compatibility, bảo toàn metadata và cấu hình, lưu bằng chứng, chạy lại restore trong môi trường tương đương, kiểm tra tính toàn vẹn dữ liệu và đánh giá RTO/RPO.

## 1. Vì sao phải ghi phiên bản công cụ và điều kiện restore?

### 1.1. Backup thành công không đồng nghĩa restore có thể tái lập

Backup job có thể hoàn tất và tạo artifact hợp lệ, nhưng restore vẫn thất bại vì:
- Restore utility cũ hơn hoặc mới hơn định dạng backup theo cách không tương thích.
- Database engine không hỗ trợ phiên bản catalog hoặc transaction log.
- Thiếu extension, plugin, codec hoặc driver.
- Key mã hóa không còn khả dụng hoặc policy KMS đã thay đổi.
- Compression/decompression utility khác phiên bản hoặc thiếu thư viện.
- Restore target dùng collation, locale, timezone hoặc encoding khác.
- Schema migration hoặc application build không tương thích với dữ liệu.
- Backup chain thiếu một incremental segment hoặc log segment.
- Quyền IAM, filesystem ownership hoặc network endpoint khác môi trường gốc.
- Script restore dựa vào biến môi trường hoặc default value không được ghi lại.

Nếu chỉ lưu backup file và câu lệnh chung chung, lần restore sau có thể không xác định được sự khác biệt nằm ở artifact, công cụ, cấu hình hay môi trường.

### 1.2. Mục tiêu của hồ sơ tái lập

Một hồ sơ tốt cần trả lời:
- Backup được tạo từ hệ thống, database và schema nào?
- Backup thuộc loại full, incremental, snapshot, logical export hay transaction log?
- Tool và engine có phiên bản/build nào?
- Plugin, extension, driver và runtime nào được dùng?
- Những tham số nào ảnh hưởng đến format, consistency, encryption và compression?
- Restore cần hệ điều hành, kiến trúc, storage và network ra sao?
- Cấu hình nào phải giữ nguyên và cấu hình nào được phép thay đổi?
- Key, certificate và identity nào cần có để giải mã/truy cập?
- Restore được chạy theo thứ tự nào và có điều kiện dừng nào?
- Dữ liệu sau restore được kiểm chứng bằng query, checksum và invariant nào?
- Thời gian restore, recovery point và giới hạn nào đã được quan sát?

### 1.3. Ba loại khả năng tái lập

| Loại | Ý nghĩa | Ví dụ |
|---|---|---|
| Procedural reproducibility | Có thể thực hiện lại đúng quy trình | Runbook, command, parameters, dependency |
| Environment reproducibility | Có thể dựng môi trường đủ tương đương | OS, engine, extension, storage, network, identity |
| Result reproducibility | Có thể kiểm chứng kết quả tương đương | Data inventory, invariant, checksum, RPO/RTO |

Không phải mọi restore đều tạo ra byte-for-byte identical output. Database engine có thể tạo metadata nội bộ, page layout, transaction ID hoặc timestamp khác nhau. Vì vậy, cần phân biệt physical equality với logical/semantic equivalence. Mục tiêu thường là khôi phục đúng dữ liệu, quan hệ và hành vi nghiệp vụ theo contract.

## 2. Hồ sơ tái lập cho một lần backup/restore

### 2.1. Liên kết các định danh

Mỗi lần chạy nên có các định danh riêng:
- **Backup ID:** nhận diện artifact hoặc backup set.
- **Restore Run ID:** nhận diện một lần thực hiện restore.
- **Source System ID:** database/cluster/service nguồn.
- **Target Environment ID:** môi trường nhận restore.
- **Toolchain Manifest ID:** tập phiên bản và dependency.
- **Configuration Snapshot ID:** phiên bản cấu hình đã dùng.
- **Recovery Point ID:** snapshot/log position được chọn.
- **Evidence Bundle ID:** tập artifact và kết quả xác minh.

Các ID cần liên kết trong manifest và log. Không tái sử dụng Restore Run ID giữa các lần diễn tập vì sẽ làm lẫn timeline và kết quả.

### 2.2. Luồng bằng chứng

~~~mermaid
flowchart TD
    A["Source system and data"] --> B["Backup operation"]
    B --> C["Backup artifact and chain"]
    B --> D["Toolchain manifest"]
    B --> E["Configuration snapshot"]
    C --> F["Integrity and decrypt verification"]
    D --> G["Restore environment"]
    E --> G
    F --> G
    G --> H["Restore execution and runbook"]
    H --> I["Post-restore validation"]
    I --> J["Reconciliation and RPO/RTO"]
    J --> K["Evidence bundle"]
~~~

Nếu artifact không thể liên kết với đúng toolchain và cấu hình, kết quả restore khó tái lập. Nếu có toolchain nhưng thiếu recovery point hoặc backup chain, vẫn không thể xác định dữ liệu nào được khôi phục.

### 2.3. Ghi cả trạng thái trước và sau

Manifest nên giữ:
- Phiên bản tại thời điểm tạo backup.
- Phiên bản tại thời điểm restore.
- Phiên bản công cụ ở cả hai thời điểm.
- Cấu hình nguồn và target.
- Mọi thay đổi có chủ đích giữa hai môi trường.
- Kết quả compatibility check.
- Kết quả restore và validation.

Không ghi đè manifest gốc khi thực hiện restore trên phiên bản mới hơn. Tạo một Restore Run ID và manifest kết quả mới, liên kết đến Backup ID ban đầu.

## 3. Ghi nhận toolchain đầy đủ

### 3.1. Database engine

Ghi chính xác:
- Product name và edition.
- Major, minor, patch version.
- Build number hoặc vendor build.
- Storage engine hoặc database mode.
- Cluster topology và replication mode.
- Compatibility level.
- Schema version và migration level.
- Feature flags ảnh hưởng đến format hoặc recovery.
- Các extension/module đã cài.
- Các giới hạn hoặc license cần thiết.

Chỉ ghi “PostgreSQL 16” hoặc “SQL Server mới nhất” thường chưa đủ. Cần ghi patch/build chính xác và nguồn phân phối nếu khác nhau giữa vendor package.

### 3.2. Backup và restore utilities

Ghi:
- Tên utility và version.
- Build/package revision.
- Vendor/distribution.
- Command path hoặc image digest.
- Plugin và module được nạp.
- Các flag ảnh hưởng đến format.
- Compression và encryption provider.
- Parallelism/worker count.
- Network/storage client.
- Kết quả lệnh version hoặc lệnh tương đương.

Không chỉ ghi version của database engine. Nhiều hệ thống dùng utility riêng cho backup, restore, archive, log replay hoặc object retrieval.

### 3.3. Hệ điều hành và runtime

Ghi các thuộc tính có ảnh hưởng:
- OS distribution và release.
- Kernel version.
- CPU architecture.
- Container runtime và version.
- Runtime như JVM, .NET, Python hoặc native library nếu công cụ phụ thuộc.
- Filesystem và mount options.
- Locale, encoding và timezone.
- User/group ID và permission model.
- Package repository hoặc image source.

Nếu restore chạy trong container, lưu image digest bất biến. Tag mutable như latest, stable hoặc 16 có thể trỏ đến nội dung khác ở lần chạy sau.

### 3.4. Extension, plugin và driver

Một backup có thể phụ thuộc vào:
- Database extension.
- Foreign data wrapper.
- Custom type hoặc stored procedure package.
- Compression codec.
- Encryption provider.
- Cloud storage plugin.
- JDBC/ODBC driver.
- Filesystem connector.
- Backup catalog plugin.
- HSM/KMS integration.

Ghi tên, version, source, checksum và compatibility range. Nếu extension không có trong target, restore có thể lỗi ở bước tạo schema hoặc query validation dù data file vẫn đọc được.

### 3.5. IaC và automation

Nếu môi trường restore được tạo bằng Infrastructure as Code, ghi:
- Repository và commit.
- Module/provider version.
- Lock file.
- State reference/version.
- Parameter set.
- Image digest.
- Deployment manifest.
- Automation runner version.
- Script entry point và checksum.
- Các bước thủ công nằm ngoài automation.

Không ghi secret vào manifest. Dùng secret reference/version và mô tả cách lấy từ hệ thống quản lý được phê duyệt.

### 3.6. Toolchain inventory

| Thành phần | Trường cần ghi |
|---|---|
| Database engine | Product, edition, version, build |
| Backup utility | Version, build, package source |
| Restore utility | Version, build, command path |
| Compression | Codec, library version, parameters |
| Encryption | Provider, algorithm, key reference/version |
| OS/runtime | Distribution, kernel, architecture, runtime |
| Extension/plugin | Name, version, checksum, compatibility |
| Driver/client | Name, version, TLS/provider settings |
| Storage client | Version, endpoint mode, transfer parameters |
| IaC/automation | Commit, provider/module lock, runner version |
| Validation tools | Query/script version, checksum |
| Container image | Registry reference and immutable digest |

## 4. Pin version và kiểm soát thay đổi

### 4.1. Pin version thay vì phụ thuộc default

Trong môi trường tái lập, cần khóa các version ảnh hưởng đến backup format hoặc restore behavior. Dùng:
- Package version chính xác.
- Container image digest.
- Binary checksum.
- Dependency lock file.
- IaC provider lock.
- Extension package version.
- Script commit.
- Configuration version.

Một version range có thể phù hợp cho ứng dụng, nhưng restore toolchain cần compatibility được xác minh cụ thể.

### 4.2. Không dùng tag mutable

Ví dụ, image tag latest có thể trỏ đến image khác sau vài tuần. Ghi digest để xác định chính xác image đã chạy. Nếu cần nâng version, tạo một test run mới và ghi migration/compatibility path.

### 4.3. Ghi provenance và checksum

Với binary hoặc image quan trọng, ghi:
- Artifact source/registry.
- Version/build.
- Digest hoặc checksum.
- Signature/provenance nếu có.
- Thời điểm tải.
- Kết quả verification.
- Dependency/SBOM reference nếu tổ chức có.

Checksum xác nhận bytes không đổi; signature/provenance hỗ trợ xác minh nguồn phát hành. Không coi checksum đơn lẻ là bằng chứng artifact đến từ vendor đáng tin cậy.

### 4.4. Quản lý thay đổi toolchain

Khi nâng version:
1. Ghi version cũ và mới.
2. Xác định thay đổi format hoặc compatibility.
3. Kiểm tra backup có thể đọc bởi restore tool mới.
4. Thực hiện restore trên bản copy/target cô lập.
5. Chạy validation dữ liệu và ứng dụng.
6. Đo thời gian và resource.
7. Lưu kết quả so sánh.
8. Chỉ cập nhật baseline được phê duyệt sau khi test đạt.

Không thay đổi toolchain giữa một lần chạy mà không ghi lại. Nếu cần hotfix, tạo event trong timeline và lưu version trước/sau.

## 5. Compatibility giữa backup, engine và restore utility

### 5.1. Compatibility matrix

Không mặc định backup từ version A luôn restore được vào version B. Compatibility phụ thuộc format, catalog, log, extension, upgrade path và vendor support.

Lập matrix:

| Backup engine/version | Backup tool | Restore engine/version | Restore tool | Kết quả |
|---|---|---|---|---|
| Source exact build | Pinned tool | Same build | Pinned tool | Baseline |
| Source patch N | Tool N | Patch N+1 | Tool N+1 | Verify |
| Source major N | Tool N | Major N+1 | Tool N+1 | Follow supported upgrade path |
| Source with extension X | Tool N | Target without X | Tool N | Expected failure or install extension |
| Encrypted backup | Tool N + key ref | Target with authorized key | Tool N | Decrypt/restore validation |

Điền kết quả từ test thực tế và tài liệu compatibility chính thức của engine. Không suy ra compatibility chỉ từ việc lệnh restore không báo lỗi.

### 5.2. Same-version restore

Đây là baseline hữu ích:
- Cùng engine major/minor/patch/build nếu yêu cầu.
- Cùng utility version.
- Cùng extension/plugin.
- Cùng format và parameters.
- Cùng schema compatibility.
- Môi trường target tương đương.

Baseline giúp xác định artifact và runbook có hoạt động trong điều kiện dự kiến hay không.

### 5.3. Cross-version restore

Nếu cần restore sang version khác:
- Kiểm tra supported upgrade/restore path.
- Xác định format backward/forward compatibility.
- Kiểm tra system catalog và metadata.
- Kiểm tra extension ABI/API.
- Kiểm tra collation, encoding và type mapping.
- Kiểm tra transaction log compatibility.
- Xác định restore trước rồi upgrade hay upgrade tool trước.
- Giữ bản backup gốc để có thể thử lại.

Không thử nghiệm nâng major trực tiếp trên bản backup duy nhất. Tạo bản copy và giữ artifact gốc bất biến.

### 5.4. Restore không đồng nghĩa upgrade

Restore đưa dữ liệu về một trạng thái có thể sử dụng theo backup/recovery procedure. Upgrade thay đổi engine, schema hoặc data format. Có thể cần cả hai nhưng nên ghi thành các bước riêng:
1. Restore vào version tương thích.
2. Validate baseline.
3. Thực hiện upgrade theo path được hỗ trợ.
4. Chạy migration và validation sau upgrade.
5. Ghi kết quả riêng cho restore và upgrade.

Nếu gộp hai bước, khi lỗi xảy ra sẽ khó xác định do backup, restore tool hay migration.

## 6. Ghi lại cấu hình ảnh hưởng đến restore

### 6.1. Database configuration

Ghi các tham số có thể ảnh hưởng đến:
- WAL/redo/archive recovery.
- Checkpoint và log retention.
- Memory và parallel workers.
- Encoding và collation.
- Timezone và date parsing.
- Compatibility mode.
- Transaction isolation.
- Replication.
- Encryption.
- Extension loading.
- Storage paths.
- Recovery target/time/LSN.

Không cần sao chép toàn bộ config nếu có nhiều secret hoặc giá trị runtime không liên quan. Lưu config snapshot đã lọc, checksum và danh sách giá trị bị loại cùng lý do.

### 6.2. Backup parameters

Ghi:
- Full/incremental/differential/log backup mode.
- Snapshot consistency option.
- Compression algorithm/level.
- Encryption algorithm/provider.
- Parallelism.
- Chunk/block size nếu có.
- Include/exclude pattern.
- Tablespace/partition selection.
- Retention policy.
- Archive/log range.
- Consistency/quiesce option.
- Output format và catalog version.

Một thay đổi tham số có thể thay đổi khả năng restore hoặc thời gian thực hiện, vì vậy cần lưu cả default đã được áp dụng nếu chúng có ảnh hưởng.

### 6.3. Restore parameters

Ghi:
- Target database/cluster.
- Recovery target time/LSN/SCN.
- Restore mode và overwrite policy.
- Parallel worker count.
- Tablespace/path mapping.
- Ownership/role mapping.
- Schema remapping.
- Encryption/decryption reference.
- Log replay policy.
- Post-restore scripts.
- Validation commands.
- Traffic/admission policy.

Đặc biệt ghi các tham số có thể ghi đè dữ liệu hiện có. Dùng target cô lập và xác minh database identity trước khi chạy.

### 6.4. Application và schema configuration

Restore database thành công chưa chắc ứng dụng tương thích. Ghi:
- Application build/commit.
- Schema migration version.
- ORM/driver version nếu ảnh hưởng.
- Feature flags.
- Serialization format.
- Event schema version.
- Database role/permissions.
- Endpoint và connection settings.
- Timezone/locale.
- Read/write routing.

Có thể cần restore dữ liệu với phiên bản ứng dụng tương thích tại thời điểm backup trước khi triển khai build mới.

## 7. Ghi điều kiện môi trường restore

### 7.1. Compute và capacity

Ghi:
- CPU architecture và core count.
- RAM và memory limit.
- Disk size, IOPS và throughput.
- Network bandwidth/latency.
- Parallel restore workers.
- Container/VM resource limits.
- Quota và throttling.
- Temporary storage requirement.

Restore có thể hoàn tất trên máy lớn nhưng vượt RTO trên target thực tế. Để kết quả có ý nghĩa, môi trường test nên tương đương hoặc nêu rõ khác biệt.

### 7.2. Storage và filesystem

Ghi:
- Storage type và tier.
- Filesystem và mount options.
- Volume size/IOPS.
- Encryption at rest.
- Snapshot capability.
- Object storage class và retrieval delay.
- Path/ownership/permission.
- Free space trước khi restore.
- Temporary working directory.

Kiểm tra dung lượng cho cả artifact nén, dữ liệu giải nén, log replay và temporary file. Restore có thể cần nhiều dung lượng hơn kích thước backup.

### 7.3. Network và endpoint

Ghi:
- Region/zone hoặc failure domain.
- VPC/VNet, subnet và route.
- Firewall/security group.
- DNS resolver và endpoint.
- Private endpoint/VPN/peering.
- Proxy và egress rule.
- TLS version và trust store.
- Storage endpoint và API version.
- Network throughput/latency.

Không lưu credential hoặc private key. Lưu reference đến secret/certificate và policy cần thiết.

### 7.4. Identity, permission và KMS

Ghi:
- Operator identity/role reference.
- Service account/workload identity.
- IAM policy version/reference.
- Storage read/write permission.
- Database role/ownership mapping.
- KMS key ID và version/reference.
- Key policy và principal.
- HSM/quorum requirement nếu có.
- Certificate/CA reference.
- Break-glass procedure reference.

Key reference không thay thế key availability. Trước khi restore dữ liệu mã hóa, thực hiện decrypt test với quyền được phê duyệt và lưu kết quả, không lưu material bí mật.

### 7.5. Time, locale và naming

Ghi:
- UTC timestamp và timezone.
- Clock synchronization source.
- Locale và collation.
- Character encoding.
- Case sensitivity.
- Filesystem path semantics.
- DNS naming.
- Hostname/SAN và certificate trust.

Khác biệt locale/collation có thể làm index hoặc query behavior thay đổi. Khác timezone có thể ảnh hưởng timestamp và scheduled job. Đây là điều kiện cần ghi nếu dữ liệu hoặc ứng dụng phụ thuộc.

## 8. Bảo toàn backup chain và metadata

### 8.1. Backup set hoàn chỉnh

Với full + incremental + transaction log, restore cần đúng toàn bộ chuỗi:
- Full backup ID.
- Incremental/differential backup IDs và thứ tự.
- Log/archive segments.
- Catalog metadata.
- Encryption metadata.
- Snapshot dependencies.
- Manifest và checksum.
- Recovery target.

Thiếu một segment có thể khiến restore dừng hoặc chỉ phục hồi được đến thời điểm cũ hơn.

### 8.2. Backup catalog

Ghi:
- Catalog/tool version.
- Backup ID và source identity.
- Backup type.
- Start/end time.
- Consistency status.
- File/object locations.
- Parent backup reference.
- Log sequence range.
- Retention/expiry.
- Encryption/compression metadata.
- Validation status.

Catalog cũng cần được backup hoặc tái tạo theo quy trình. Nếu catalog mất, phải có cách tìm và xác minh backup artifacts.

### 8.3. Manifest và checksum

Mỗi artifact nên có:
- Relative path/object key.
- Byte size.
- Hash algorithm và digest.
- Capture timestamp.
- Backup ID.
- Source identity.
- Tool version.
- Log position.
- Encryption/compression reference.

Tính lại checksum sau khi tải hoặc copy về restore target. Hash không khớp thì dừng, không tiếp tục restore artifact đó.

### 8.4. Metadata đi kèm

Ngoài data file, có thể cần:
- Schema/catalog.
- Role/user/permission definitions.
- Tablespace/file mapping.
- Extension metadata.
- Database configuration.
- Encryption key reference.
- Replication metadata.
- Object manifest.
- Application schema version.
- Restore scripts và dependency lock.

Một data backup có thể chứa record nhưng không chứa role, permission hoặc external object. Hãy ghi rõ những thành phần nằm ngoài backup và cách khôi phục chúng.

## 9. Lưu command, script và tham số tái lập

### 9.1. Ghi invocation chính xác

Với mỗi bước, lưu:
- Executable/container image.
- Version/build.
- Command hoặc script entry point.
- Arguments và flags.
- Working directory.
- Environment variable names cần thiết, không lưu secret values.
- Input artifact references.
- Output artifact references.
- Exit code.
- Start/end timestamp.
- Stdout/stderr reference đã redacted.

Không chỉ ghi “chạy restore script”. Ghi script path/commit, parameters và version của interpreter/runtime.

### 9.2. Tránh phụ thuộc implicit default

Default có thể thay đổi theo version hoặc environment. Nếu một tham số ảnh hưởng đến kết quả, khai báo tường minh. Nếu tool không cho override, ghi lại default thực tế từ help/config output.

Các ví dụ:
- Compression level.
- Parallel jobs.
- Recovery target.
- Ownership mapping.
- Tablespace mapping.
- SSL/TLS mode.
- Timeout.
- Retry policy.
- Locale/encoding.
- Extension loading.

### 9.3. Script idempotent và có checkpoint

Restore script nên:
- Kiểm tra target identity trước khi ghi.
- Dừng nếu target không đúng hoặc còn dữ liệu không được phép overwrite.
- Kiểm tra artifact và checksum.
- Kiểm tra dependency/version.
- Ghi run ID và phase.
- Có checkpoint cho bước dài.
- Không chạy migration nhiều lần ngoài semantics.
- Ghi kết quả từng phase.
- Có cleanup hoặc rollback procedure được định nghĩa.

Không giả định toàn bộ restore script có thể chạy lại từ đầu sau khi lỗi. Ghi rõ bước nào idempotent, bước nào cần cleanup hoặc resume từ checkpoint.

### 9.4. Ví dụ ghi command metadata

~~~yaml
command_record:
  step_id: "restore-database"
  executable: "db-restore"
  version: "<exact-version-and-build>"
  binary_digest: "<sha256>"
  working_directory: "<path-reference>"
  arguments:
    - "--target"
    - "<isolated-target>"
    - "--recovery-point"
    - "<position-reference>"
    - "--jobs"
    - "<worker-count>"
  environment:
    DB_ENDPOINT: "<non-secret-reference>"
    SECRET_REF: "<secret-manager-reference>"
  inputs:
    - "<backup-artifact-id>"
    - "<backup-manifest-id>"
  outputs:
    - "<restore-log-reference>"
    - "<restored-database-reference>"
  exit_code: "<observed-code>"
  started_at_utc: "<timestamp>"
  completed_at_utc: "<timestamp>"
~~~

Mẫu này không phải command chạy trực tiếp. Thay placeholder bằng giá trị đã xác minh và bảo vệ mọi secret bằng secret manager.

## 10. Quy trình restore có thể tái lập

### 10.1. Preflight

Trước khi restore:
1. Xác nhận Backup ID, source identity và recovery target.
2. Xác minh backup chain đầy đủ.
3. Tính lại checksum và kiểm tra manifest.
4. Xác minh toolchain version/build.
5. Kiểm tra compatibility matrix.
6. Dựng target bằng IaC hoặc runbook đã pin version.
7. Xác minh capacity, storage và network.
8. Xác minh IAM, KMS và certificate access.
9. Xác minh schema/extension dependency.
10. Kiểm tra target identity và overwrite policy.
11. Chuẩn bị evidence capture và timeline.
12. Xác nhận stop condition và người phụ trách.

Nếu preflight không đạt, không bắt đầu restore. Ghi lỗi cụ thể để phân biệt artifact issue, tool incompatibility, permission và environment gap.

### 10.2. Restore

Một trình tự tổng quát:
1. Khởi tạo target database/storage.
2. Nạp catalog và metadata cần thiết.
3. Giải mã và giải nén artifact.
4. Restore full/base backup.
5. Áp dụng incremental/differential chain.
6. Replay transaction log đến recovery target.
7. Khôi phục roles, permissions và extension.
8. Kiểm tra database recovery và primary/leader role.
9. Ghi log position cuối.
10. Chạy validation read-only.
11. Mở quyền truy cập cho ứng dụng thử.
12. Chạy business probe.
13. Lưu timeline và artifact.

Thứ tự thực tế tùy engine và công cụ. Một số engine yêu cầu role/extension trước hoặc sau restore; phải dùng quy trình được hỗ trợ và ghi đúng phiên bản.

### 10.3. Sau restore

Kiểm tra:
- Engine/build và schema version.
- Recovery target/log position.
- Table/index availability.
- Row inventory và aggregate totals.
- Referential integrity.
- Extension/plugin status.
- Role/permission.
- Encryption state.
- Application compatibility.
- Transaction inventory.
- Object references.
- Replication/backup continuation.
- SLI của business probe.

Không chuyển target sang production traffic chỉ vì lệnh restore exit code 0. Cần validation và phê duyệt theo runbook.

### 10.4. Lặp lại restore

Để kiểm tra tái lập:
- Giữ artifact backup gốc bất biến.
- Dựng target mới hoặc reset target theo quy trình an toàn.
- Dùng cùng manifest/toolchain/config.
- Chạy lại runbook với Restore Run ID mới.
- So sánh logical state và validation output.
- So sánh duration và resource.
- Ghi mọi sai khác môi trường.
- Xác định khác biệt có ảnh hưởng correctness hay chỉ là metadata nội bộ.

Một lần restore lặp lại trên cùng target đã có dữ liệu không phải phép thử tái lập sạch nếu runbook không xác định cách reset.

## 11. Kiểm chứng dữ liệu sau restore

### 11.1. Physical và logical validation

**Physical validation** kiểm tra artifact, page/block, checksum, file structure, log chain và engine recovery.

**Logical validation** kiểm tra record, schema, constraint, relationship và business invariant.

Cả hai cần thiết. Backup file có checksum hợp lệ nhưng chứa dữ liệu đã sai trước khi backup vẫn không đạt logical correctness.

### 11.2. Kiểm tra schema và object

Xác minh:
- Schema migration version.
- Table, index, view và stored procedure.
- Extension và custom type.
- Constraint, trigger và sequence.
- Role/permission.
- Tablespace/path.
- Object/file reference.
- Collation/encoding.
- Application compatibility.

### 11.3. Kiểm tra transaction và business invariant

Đối chiếu:
- Acknowledged write inventory.
- Transaction ID và commit position.
- Unique business key.
- Duplicate effect.
- Missing record.
- Orphan reference.
- Sum/control total.
- Sequence/version gap.
- Outbox/inbox state.
- Payment/order/inventory relationship.

Một tổng số record đúng không đủ. Dùng operation ID và business key để xác minh từng thao tác trong phạm vi test.

### 11.4. Kiểm tra checksum có ý nghĩa

Có thể so checksum file hoặc logical export nếu format/serialization ổn định. Nếu engine tạo metadata nội bộ khác nhau, so sánh logical rows theo key và canonicalized content thay vì yêu cầu byte equality.

Ghi rõ:
- Thuật toán hash.
- Phạm vi dữ liệu.
- Thứ tự chuẩn hóa.
- Encoding và timezone.
- Field bị loại.
- Partition/chunk size.
- Tool version.
- Hash trước và sau.

## 12. Khả năng tái lập qua môi trường khác nhau

### 12.1. Môi trường tương đương và khác biệt có chủ đích

Không phải lúc nào cũng cần target giống hệt production. Có thể dùng môi trường DR khác region, storage tier hoặc compute size. Khi đó, ghi:
- Những yếu tố phải tương đương để correctness.
- Những yếu tố được phép khác.
- Tác động dự kiến đến thời gian/resource.
- Compatibility evidence.
- Những giới hạn không thể mô phỏng.

Ví dụ, restore sang máy có CPU architecture khác có thể không tương thích với một số native extension hoặc backup physical format. Logical export có thể portable hơn nhưng thời gian restore khác đáng kể.

### 12.2. Environment manifest

Ghi:
- Region/zone/failure domain.
- OS/kernel/architecture.
- Database engine/build.
- Storage class/filesystem.
- CPU/RAM/disk/network capacity.
- Network/DNS/TLS.
- IAM/KMS.
- Locale/timezone/collation.
- Runtime/container.
- Extension/driver.
- IaC/provider version.

### 12.3. External dependency

Restore có thể cần:
- License server.
- Package registry.
- Container registry.
- KMS/HSM.
- Secret manager.
- DNS/private endpoint.
- Object storage.
- Certificate authority.
- Schema registry.
- Artifact repository.

Ghi dependency và cách kiểm tra availability. Nếu một dependency không thể truy cập trong DR scenario, cần phương án bootstrap hoặc offline artifact được phê duyệt.

### 12.4. Reproducibility boundary

Xác định rõ điều kiện nào được cố định và điều kiện nào được phép thay đổi. Ví dụ:
- Toolchain và backup artifact phải giữ nguyên.
- Target compute có thể khác nhưng phải đáp ứng capacity tối thiểu.
- Hostname có thể thay đổi nếu endpoint mapping được ghi.
- Timestamp và transaction ID nội bộ có thể khác.
- Logical data và business invariant phải tương đương.

Boundary rõ giúp không nhầm một khác biệt vô hại với lỗi restore, hoặc bỏ qua khác biệt làm thay đổi dữ liệu.

## 13. Đo thời gian và tài nguyên của lần restore

### 13.1. Phase timing

Ghi start/end cho:
- Provision target.
- Fetch artifact.
- Verify checksum.
- Decrypt/decompress.
- Restore base/full.
- Apply incremental/log.
- Rebuild index.
- Restore metadata/roles/extensions.
- Validate data.
- Business probe.
- Traffic admission nếu có.

Tổng duration không chỉ là thời gian lệnh restore. RTO cần tính theo tiêu chí service restored; nếu provision, key access hoặc validation nằm trong quy trình, cần đưa vào timeline theo định nghĩa của tổ chức.

### 13.2. Resource metrics

Theo dõi:
- CPU và memory.
- Disk throughput/IOPS/latency.
- Network throughput.
- Temporary storage.
- Parallel worker utilization.
- Database wait/lock.
- KMS/API throttling.
- Object retrieval latency.
- Error/retry count.

Một restore chạy nhanh trên môi trường lớn không chứng minh target DR thực tế đạt RTO. Ghi rõ cấu hình capacity và so sánh với target.

### 13.3. RPO

RPO dựa trên recovery point và dữ liệu có thể khôi phục. Ghi:
- Backup/snapshot timestamp.
- Log/LSN/SCN range.
- Recovery target.
- Last acknowledged write trong inventory.
- Last recovered transaction.
- Missing/unknown operation.
- Replica position nếu dùng failover.

Không suy ra RPO chỉ từ thời điểm backup hoàn tất. Transaction log có thể đưa recovery point tiến xa hơn backup; ngược lại, log chain bị thiếu có thể làm điểm phục hồi lùi lại.

### 13.4. RTO

Ghi:
- Disruption start.
- Detection.
- Recovery decision.
- Provision start/end.
- Restore start/end.
- Validation end.
- First business success.
- Stable service.
- Fully recovered.

Tách restore_duration khỏi service_RTO. Một database restore có thể xong nhưng service vẫn chưa ready vì application configuration, network, credentials hoặc data reconciliation.

## 14. Quản lý secret và key mà vẫn tái lập được

### 14.1. Không lưu giá trị bí mật trong manifest

Không ghi:
- Password.
- Access/refresh token.
- API key.
- Private key.
- KMS key material.
- Connection string chứa credential.
- Authorization header.

Thay vào đó, ghi:
- Secret reference.
- Secret version.
- Issuer/secret manager.
- Principal cần quyền.
- Key ID/version.
- Policy reference.
- Thời điểm kiểm tra access.
- Kết quả decrypt test.

### 14.2. Key rotation

Backup được mã hóa có thể phụ thuộc key version cũ. Cần xác minh:
- Key còn tồn tại và enabled.
- Principal restore được phép decrypt.
- Key policy phù hợp ở DR region.
- HSM/quorum sẵn sàng nếu cần.
- Key version/alias mapping không trỏ sai.
- Có quy trình khi key bị rotate hoặc revoke.
- Có bằng chứng decrypt test.

Không giả định key alias hiện tại luôn trỏ đến key đã dùng khi tạo backup. Lưu key reference/version theo artifact.

### 14.3. Secret rotation trong restore

Credential dùng để truy cập storage hoặc database có thể thay đổi giữa lúc backup và restore. Ghi version tại thời điểm restore, cách lấy secret và cách xác minh quyền. Không cần giữ credential cũ nếu policy yêu cầu revoke; chỉ cần một đường cấp mới có thể tái lập và được kiểm tra.

## 15. Xử lý lỗi và resume restore

### 15.1. Phân loại lỗi

| Nhóm | Ví dụ | Bằng chứng cần giữ |
|---|---|---|
| Artifact | File thiếu, checksum sai | Manifest, hash, storage log |
| Compatibility | Tool/engine/extension mismatch | Version inventory, error output |
| Access | IAM/KMS/permission denied | Principal, policy reference, audit |
| Environment | Disk full, network unavailable | Capacity, mount, network metrics |
| Recovery chain | Thiếu log segment hoặc sai target | Catalog, LSN range, recovery log |
| Data validation | Constraint/invariant fail | Query, row inventory, reconciliation |
| Automation | Script sai, default khác | Script commit, args, environment |
| Performance | Restore vượt RTO | Phase timing, resource metrics |

### 15.2. Resume và idempotency

Không phải mọi bước restore đều có thể chạy lại an toàn. Với mỗi phase, ghi:
- Có thể rerun không?
- Có cần xóa target hoặc reset state không?
- Có checkpoint không?
- Output đã được commit ở đâu?
- Có side effect ngoài target không?
- Cách xác minh phase hoàn tất.
- Cách tiếp tục từ checkpoint.

Nếu restore thất bại giữa chừng, giữ log và target state trước khi cleanup. Không xóa artifact lỗi trước khi hiểu nguyên nhân.

### 15.3. Stop condition

Dừng khi:
- Backup checksum không khớp.
- Tool version không nằm trong compatibility policy.
- Key/permission không xác minh được.
- Target identity không đúng.
- Backup chain thiếu segment.
- Restore có nguy cơ ghi đè dữ liệu ngoài phạm vi.
- Schema hoặc extension không tương thích.
- Integrity check phát hiện corruption.
- RTO budget hoặc resource threshold vượt giới hạn đã định.
- Evidence capture không hoạt động khiến không thể xác định recovery point.

## 16. Ví dụ: tái lập restore một database quan hệ

### 16.1. Bối cảnh

Một database quan hệ được backup hằng ngày, có incremental backup và transaction log archive. Backup được mã hóa và lưu trong object storage. Bài diễn tập cần restore đến một recovery point cụ thể trong môi trường DR.

### 16.2. Những gì phải ghi

- Engine product, exact patch/build.
- Backup utility và restore utility version.
- Compression/encryption plugin.
- Extension list và version.
- OS, architecture, filesystem.
- Object storage client và endpoint mode.
- KMS key reference/version.
- Database config snapshot.
- Schema migration version.
- Backup ID, full/incremental chain và log range.
- Restore target size, IOPS và parallel workers.
- Restore command/arguments.
- Validation SQL version.
- Runbook commit.

### 16.3. Trình tự

1. Xác minh full backup và incremental chain.
2. Kiểm tra checksum và decrypt test.
3. Dựng target theo IaC commit đã pin.
4. Cài engine và extension tương thích.
5. Cấp identity và KMS access.
6. Fetch artifact và restore base backup.
7. Áp dụng incremental/log đến recovery target.
8. Kiểm tra engine recovery và log position.
9. Khôi phục roles, permissions và cấu hình.
10. Chạy schema, integrity và business validation.
11. Ghi phase timing và resource.
12. Tạo evidence bundle và Restore Run ID.

### 16.4. So sánh hai lần chạy

Chạy lại trên target sạch với cùng backup artifact và manifest:
- Logical row inventory phải tương đương.
- Business invariant phải giống.
- Recovery point phải giống.
- Toolchain digest phải giống nếu test cùng baseline.
- Duration có thể khác do hạ tầng, nhưng phải ghi capacity và variance.
- Physical file checksum có thể khác nếu engine tạo metadata mới; giải thích khác biệt theo semantics.

Nếu lần thứ hai có row mismatch, cần giữ cả hai evidence bundle và điều tra sự khác biệt, không ghi đè lần đầu.

## 17. Ví dụ: restore object storage và dữ liệu tham chiếu

Một ứng dụng lưu metadata trong database và file trong object storage. Restore database nhưng quên ghi versioning/lifecycle hoặc tool tải object có thể khiến record tham chiếu đến object không còn tồn tại.

Hồ sơ cần có:
- Bucket/container identity.
- Object version ID.
- Manifest và checksum.
- Storage class và retrieval requirement.
- Encryption key reference.
- IAM policy.
- Tool/client version.
- Prefix/include/exclude.
- Metadata/tag handling.
- Retention/immutability policy.
- Database snapshot/recovery position.
- Quy tắc liên kết record-object.

Sau restore:
- Kiểm tra object count và checksum.
- Kiểm tra mọi reference quan trọng trỏ đến object tồn tại.
- Kiểm tra metadata/content type.
- Kiểm tra version và encryption.
- Đối chiếu object được tạo trong cùng recovery window với database record.
- Xác minh application có thể đọc object bằng identity DR.

Không chỉ so tổng object count; một object mất và một object thừa có thể làm số lượng vẫn bằng nhau.

## 18. Ví dụ: restore khi nâng phiên bản toolchain

Giả sử nhóm nâng restore utility từ version N lên N+1 trong khi database engine giữ nguyên. Một số flag mặc định hoặc cách xử lý metadata có thể thay đổi.

Kịch bản:
1. Chọn backup artifact cố định và lưu hash.
2. Restore bằng toolchain N làm baseline.
3. Lưu toolchain manifest, command, output và validation.
4. Dựng target sạch.
5. Restore cùng artifact bằng toolchain N+1.
6. Ghi warning/error, phase timing và resource.
7. So sánh schema, row inventory, invariant, sequence và permission.
8. Xác định compatibility theo tài liệu/vendor support.
9. Ghi kết quả và giới hạn.
10. Chỉ cập nhật standard toolchain sau khi được review.

Không dùng kết quả “lệnh trả exit code 0” làm tiêu chí duy nhất. Tool mới có thể bỏ qua warning hoặc thay đổi default mà vẫn hoàn tất.

## 19. Mẫu restore reproducibility manifest

Mẫu YAML sau mô tả hồ sơ có thể tái lập. Thay placeholder bằng giá trị thực đã xác minh; không đưa secret value vào manifest.

~~~yaml
restore_record:
  backup_id: "<immutable-backup-id>"
  restore_run_id: "<unique-restore-run-id>"
  evidence_bundle_id: "<evidence-bundle-id>"
  source_system_id: "<source-cluster-reference>"
  target_environment_id: "<dr-environment-reference>"
  recovery_point: "<timestamp-lsn-scn-or-sequence>"
  service: "<service-name>"

source:
  engine:
    product: "<database-product>"
    edition: "<edition>"
    version: "<exact-version>"
    build: "<build-number>"
    compatibility_level: "<level>"
    schema_version: "<migration-reference>"
  topology:
    primary_or_leader: "<node-reference>"
    replication_mode: "<sync-async-quorum>"
    replica_positions: ["<replica-position>"]
  backup:
    type: "full | incremental | differential | snapshot | logical"
    started_at_utc: "<timestamp>"
    completed_at_utc: "<timestamp>"
    chain: ["<backup-artifact-id>"]
    log_range: "<start-end-position>"
    catalog_version: "<version>"

toolchain:
  backup_utility:
    name: "<tool>"
    version: "<exact-version>"
    build: "<build>"
    digest: "<sha256>"
  restore_utility:
    name: "<tool>"
    version: "<exact-version>"
    build: "<build>"
    digest: "<sha256>"
  compression:
    algorithm: "<codec>"
    version: "<library-version>"
    parameters: "<settings>"
  encryption:
    provider: "<provider>"
    algorithm: "<algorithm>"
    key_reference: "<key-id-and-version>"
  extensions: ["<name-version-checksum>"]
  drivers: ["<name-version>"]
  runtime:
    os: "<distribution-release>"
    kernel: "<version>"
    architecture: "<architecture>"
    container_image_digest: "<immutable-digest>"
  automation:
    repository: "<repo-reference>"
    commit: "<commit>"
    lockfile: "<dependency-lock-reference>"
    runner_version: "<version>"

environment:
  region_zone: "<failure-domain>"
  cpu_memory: "<capacity>"
  storage: "<type-size-iops-filesystem>"
  network: "<endpoint-and-connectivity-reference>"
  locale_timezone: "<locale-and-timezone>"
  collation_encoding: "<settings>"
  identity_reference: "<workload-identity>"
  kms_policy_reference: "<policy-version>"

configuration:
  database_config_reference: "<versioned-config>"
  backup_parameters: "<parameter-set-reference>"
  restore_parameters: "<parameter-set-reference>"
  application_build: "<commit-or-version>"
  feature_flags: "<flag-snapshot-reference>"
  secret_references: ["<secret-name-and-version>"]

execution:
  runbook_commit: "<commit>"
  steps:
    - id: "preflight"
      command_reference: "<script-and-arguments>"
      started_at_utc: "<timestamp>"
      completed_at_utc: "<timestamp>"
      exit_code: "<code>"
      output_reference: "<redacted-log>"
    - id: "restore"
      command_reference: "<script-and-arguments>"
      started_at_utc: "<timestamp>"
      completed_at_utc: "<timestamp>"
      exit_code: "<code>"
      output_reference: "<redacted-log>"

validation:
  artifact_checksum_result: "pass | fail | inconclusive"
  decrypt_test_result: "pass | fail | inconclusive"
  schema_result: "pass | fail | inconclusive"
  integrity_result: "pass | fail | inconclusive"
  business_invariant_result: "pass | fail | inconclusive"
  logical_inventory_reference: "<artifact-reference>"
  reconciliation_reference: "<artifact-reference>"

timing:
  provision_duration: "<duration>"
  fetch_duration: "<duration>"
  restore_duration: "<duration>"
  validation_duration: "<duration>"
  service_restored_at_utc: "<timestamp>"
  fully_recovered_at_utc: "<timestamp>"
  rto_observed: "<duration>"
  rpo_observed: "<duration>"

assessment:
  result: "pass | fail | inconclusive"
  differences_from_baseline: ["<difference>"]
  limitations: ["<evidence-gap>"]
  owner: "<team-or-role>"
  reviewed_at_utc: "<timestamp>"
~~~

Các trường không áp dụng cần được ghi rõ not_applicable; trường chưa xác minh ghi unknown hoặc unavailable kèm lý do. Không điền pass trước khi có bằng chứng.

## 20. Bảo trì hồ sơ và diễn tập định kỳ

### 20.1. Khi nào cập nhật manifest?

Cập nhật hồ sơ khi:
- Database engine hoặc patch thay đổi.
- Backup/restore utility thay đổi.
- Extension, driver hoặc codec được nâng cấp.
- Container image hoặc OS thay đổi.
- IaC provider/module thay đổi.
- KMS key/policy hoặc certificate thay đổi.
- Backup format hoặc parameters thay đổi.
- Schema migration thay đổi.
- Restore target topology/capacity thay đổi.
- Runbook hoặc validation query thay đổi.

Mỗi thay đổi cần version mới, không sửa ngược manifest của một run cũ.

### 20.2. Diễn tập định kỳ

Một lịch diễn tập nên bao gồm:
- Restore cùng version để kiểm tra baseline.
- Restore trên môi trường DR tương đương.
- Kiểm tra backup chain và key access.
- Kiểm tra version compatibility sau upgrade.
- Restore với recovery point cụ thể.
- Validation dữ liệu và application.
- Đo RTO/RPO và resource.
- Tái lập lần hai từ cùng artifact.
- Kiểm tra người vận hành khác có thể thực hiện theo runbook.

Diễn tập phải đủ đại diện cho failure domain cần bảo vệ. Restore trên laptop hoặc môi trường nhỏ có thể kiểm tra format nhưng không chứng minh RTO của production DR.

### 20.3. So sánh và cải tiến

Sau mỗi lần:
- So toolchain manifest.
- So config/environment diff.
- So phase timing.
- So resource utilization.
- So logical inventory và invariant.
- Ghi lỗi và thao tác thủ công.
- Ghi điều kiện không thể tái lập.
- Cập nhật runbook và owner.
- Giữ lại evidence của lần trước để truy vết.

Không sửa manifest cũ để làm cho hai lần chạy có vẻ giống nhau. Mọi khác biệt cần được giữ trong comparison report.

## 21. Những sai lầm thường gặp

- **Chỉ ghi tên database, không ghi build:** patch/build có thể ảnh hưởng format và recovery. Ghi exact version/build.
- **Dùng tag latest:** lần chạy sau có thể lấy image khác. Pin digest.
- **Bỏ qua restore utility:** engine version đúng nhưng utility không tương thích. Ghi version của mọi tool.
- **Không ghi extension/plugin:** restore schema hoặc query có thể thất bại. Ghi version và checksum.
- **Không lưu command/parameters:** default thay đổi làm kết quả khác. Lưu invocation và effective configuration.
- **Chỉ lưu config có secret:** tạo rủi ro lộ credential. Lưu config đã lọc và secret reference/version.
- **Không ghi KMS key version:** alias có thể trỏ đến key khác. Lưu key reference/version và decrypt evidence.
- **Cho rằng checksum backup chứng minh dữ liệu đúng:** checksum chỉ chứng minh bytes không đổi. Thêm logical validation và invariant.
- **Gộp restore với upgrade:** khó xác định bước gây lỗi. Tách restore baseline và upgrade test.
- **Restore trên target không tương đương nhưng không ghi khác biệt:** thời gian và compatibility không thể so sánh. Lưu environment manifest.
- **Chạy lại trên target cũ:** dữ liệu còn lại làm kết quả không tái lập. Dùng target sạch hoặc reset procedure được xác minh.
- **Không kiểm tra backup chain:** thiếu incremental/log segment có thể làm recovery point lùi. Kiểm tra catalog và sequence.
- **Không lưu output và exit code:** không biết phase nào đã hoàn tất. Lưu log có redaction và phase status.
- **Chỉ dựa vào exit code 0:** restore có thể bỏ qua warning hoặc thiếu business data. Chạy validation độc lập.
- **Yêu cầu byte equality ở mọi trường hợp:** engine có thể tạo metadata nội bộ khác. So logical state theo contract.
- **Không ghi external dependencies:** DR có thể không truy cập registry, KMS hoặc license server. Lập dependency inventory.
- **Không có owner cho manifest:** hồ sơ nhanh chóng lỗi thời. Gán owner và cập nhật theo change.

## 22. Checklist xác nhận lần restore có thể tái lập

- [ ] Backup ID, Restore Run ID và Evidence Bundle ID được liên kết.
- [ ] Source system/database identity và recovery point được ghi.
- [ ] Database engine exact version/build/edition được lưu.
- [ ] Backup và restore utility version/build được lưu.
- [ ] Extension, plugin, driver, codec và library có version/checksum.
- [ ] OS, kernel, architecture, runtime và container image digest được ghi.
- [ ] IaC repository/commit/provider lock và automation version được lưu.
- [ ] Backup chain, catalog và log range đầy đủ.
- [ ] Backup parameters và effective defaults được ghi.
- [ ] Restore command, arguments, working directory và exit code được lưu.
- [ ] Config snapshot có version và đã loại secret.
- [ ] Secret/KMS/certificate reference và version được ghi an toàn.
- [ ] Environment capacity, storage, network, locale và timezone được mô tả.
- [ ] Compatibility matrix có kết quả test hoặc reference hỗ trợ.
- [ ] Target identity và overwrite policy được xác minh.
- [ ] Checksum và decrypt test đạt trước restore.
- [ ] Runbook có phase, checkpoint, stop condition và resume policy.
- [ ] Post-restore schema, extension, permission và integrity được kiểm tra.
- [ ] Business invariant và logical inventory được đối chiếu.
- [ ] RTO/RPO và phase timing có timestamp/evidence.
- [ ] Lần restore lặp lại dùng artifact và manifest có thể truy xuất.
- [ ] Khác biệt giữa các lần chạy được ghi, không ghi đè manifest cũ.
- [ ] Evidence bundle có hash, access control và retention phù hợp.
- [ ] Owner và thời điểm review manifest được xác định.

## 23. Tiêu chí kết luận

Một lần restore được xem là có thể tái lập khi:
1. Artifact backup và toàn bộ chain được nhận diện, kiểm tra integrity và truy xuất.
2. Toolchain được pin bằng version/build/digest đủ chính xác.
3. Environment, dependency và cấu hình cần thiết được ghi lại.
4. Compatibility giữa source, backup format, restore utility và target được xác minh.
5. Key/identity/permission cần thiết có thể được cấp lại theo quy trình được phê duyệt.
6. Command, parameters, runbook và thứ tự thực hiện được lưu.
7. Một operator khác có thể dựng target và thực hiện lại mà không cần suy đoán.
8. Dữ liệu sau restore đáp ứng schema, integrity và business invariant.
9. RPO/RTO được đo từ recovery point và timeline thực.
10. Khác biệt giữa các lần restore được giải thích và lưu bằng evidence.

Phân loại:
- **PASS:** toolchain và môi trường được xác định; backup chain hợp lệ; restore có thể thực hiện lại; dữ liệu và invariant đạt; RTO/RPO đáp ứng mục tiêu.
- **FAIL:** restore không thể hoàn tất do artifact/toolchain/compatibility, hoặc dữ liệu sau restore sai, thiếu, trùng hay vượt mục tiêu.
- **INCONCLUSIVE:** thiếu version, command, environment metadata hoặc evidence để tái lập; kết quả dữ liệu chưa thể xác minh.

Một bản backup đáng tin cậy cần đi kèm một quy trình restore có thể tái lập. Khi nhóm pin version, ghi dependency và cấu hình, giữ nguyên manifest của artifact, lưu command cùng kết quả từng phase và kiểm chứng dữ liệu bằng invariant, lần restore tiếp theo có thể được thực hiện có kiểm soát và so sánh bằng bằng chứng.
