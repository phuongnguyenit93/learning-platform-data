# Migration tool

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích vai trò của migration tool trong thay đổi schema và di chuyển dữ liệu giữa các data store.
- Xác định migration runner, migration script, changelog, metadata table, connection credential và pipeline là các thành phần của attack surface.
- Phân biệt schema migration, data migration, ETL, replication và change data capture (CDC).
- Đánh giá rủi ro khi migration tool chạy với quyền database hoặc cloud quá rộng.
- Bảo vệ tính toàn vẹn và nguồn gốc của migration artifact, kiểm soát thứ tự, checksum, version và phê duyệt.
- Thiết kế source/target isolation, secret handling, network policy và execution identity theo least privilege.
- Lập kế hoạch migration có kiểm tra trước, backup, expand-contract, validation và rollback/recovery.
- Kiểm thử migration về bảo mật, dữ liệu, tương thích và khả năng phục hồi trong phạm vi được phê duyệt.
- Giám sát migration job, phát hiện thay đổi bất thường và ứng phó khi migration tool hoặc credential bị xâm nhập.

## 1. Migration tool là gì?

**Migration tool** là công cụ hoặc thành phần tự động hóa việc thay đổi cấu trúc data store hoặc chuyển dữ liệu từ nguồn này sang đích khác. Công cụ có thể quản lý phiên bản schema, chạy DDL/DML, chuyển đổi dữ liệu, đồng bộ thay đổi hoặc điều phối quá trình chuyển đổi giữa database, warehouse, object storage và hệ thống khác.

Các công cụ phổ biến có thể thuộc những nhóm như:

- Schema migration: Flyway, Liquibase, Alembic, Entity Framework migrations, Prisma Migrate và công cụ tương đương.
- Data migration/ETL: pipeline trích xuất, biến đổi và nạp dữ liệu.
- Replication/CDC: công cụ đọc transaction log hoặc change stream để đồng bộ dữ liệu.
- Cloud migration service: dịch vụ chuyển database, storage hoặc workload giữa môi trường.
- Custom migration runner: script hoặc job nội bộ chạy SQL, code hoặc tác vụ chuyển đổi.

Migration tool thường có quyền đọc hoặc ghi lượng dữ liệu lớn, thay đổi schema và đôi khi tạo/xóa database object. Nó có thể chạy bằng credential đặc quyền trong môi trường production. Vì vậy, migration tool là một phần quan trọng của **data-store attack surface** và cần được quản lý như một workload có quyền cao.

### 1.1. Vì sao migration tool nhạy cảm?

Một migration có thể:

- Thay đổi bảng, cột, index, constraint, role hoặc permission.
- Đọc, sao chép, biến đổi và ghi lại dữ liệu nhạy cảm.
- Chuyển dữ liệu giữa account, region, cloud provider hoặc tenant.
- Tạo tài khoản, credential hoặc database object mới.
- Xóa hoặc ghi đè dữ liệu nếu script sai hoặc bị sửa.
- Làm gián đoạn ứng dụng khi lock, scan hoặc rewrite bảng lớn.
- Bỏ qua lớp authorization của ứng dụng vì chạy trực tiếp bằng database identity.

Migration tool có thể trở thành đường tấn công nếu script, pipeline, secret, runner hoặc target database bị kiểm soát trái phép.

### 1.2. Phạm vi bài học

Bài học tập trung vào bảo vệ công cụ và quy trình migration của data store: schema migration, data migration, ETL/CDC và database cutover. Các nguyên tắc áp dụng cho cả công cụ thương mại, mã nguồn mở và script tự phát triển.

## 2. Migration flow và trust boundary

Một luồng migration thường có các thành phần:

~~~text
Developer / Data owner
          |
          v
Migration source repository
          |
          v
Review + CI validation
          |
          v
Artifact / release package
          |
          v
Migration runner / job
          |
          +------> Secret manager / workload identity
          |
          v
Source database / storage
          |
          v
Transform / transfer
          |
          v
Target database / storage
          |
          v
Validation + application cutover
~~~

Mỗi mũi tên là một trust boundary cần xác định danh tính, quyền, dữ liệu và bằng chứng kiểm soát.

### 2.1. Trust boundary cần rà soát

- Developer và repository.
- Pull request, reviewer và branch protection.
- CI runner, build artifact và release system.
- Migration orchestrator và runtime job.
- Secret manager và credential provider.
- Source database, replica hoặc object storage.
- Network path giữa source, runner và target.
- Target database, schema và cloud account.
- Application cutover, DNS và downstream consumer.
- Backup, audit log và nơi lưu kết quả migration.

### 2.2. Câu hỏi threat modeling

- Ai có quyền tạo, sửa, approve và chạy migration?
- Migration runner dùng identity nào và có quyền gì?
- Có thể chạy migration thủ công ngoài pipeline không?
- Script có thể kết nối tới database hoặc account nào?
- Source và target có thể bị đảo nhầm không?
- Artifact được xác minh checksum/provenance như thế nào?
- Dữ liệu có được mã hóa trong truyền và lưu trữ không?
- Có backup và restore đã được kiểm chứng không?
- Migration có thể chạy đồng thời hoặc chạy lại không?
- Khi thất bại, hệ thống dừng, rollback hay tiếp tục ở trạng thái nào?

## 3. Các loại migration và rủi ro khác nhau

| Loại | Mục đích | Rủi ro chính |
|---|---|---|
| Schema migration | Thay đổi bảng, cột, index, constraint | Lock, data loss, privilege change, incompatibility |
| Data migration | Chuyển hoặc biến đổi record | Sai mapping, lộ dữ liệu, mất hoặc nhân đôi record |
| ETL/ELT | Extract, transform, load | Source/target scope rộng, dữ liệu trung gian |
| Replication | Duy trì bản sao dữ liệu | Sai quyền, lag, ghi nhầm chiều |
| CDC | Đọc và phát thay đổi liên tục | Lộ transaction data, checkpoint sai, replay |
| Database consolidation | Gộp nhiều database | Tenant mix-up, duplicate, conflict |
| Cloud migration | Chuyển giữa account/region/provider | Public exposure, key access, data residency |
| Version upgrade | Nâng cấp engine hoặc schema | Incompatibility, extension và driver mismatch |

Không áp dụng cùng một kế hoạch cho mọi loại. Schema migration có thể tập trung vào compatibility và lock; data migration cần đối soát record và lineage; CDC cần quản lý checkpoint, ordering và replay.

## 4. Migration tool và dependency inventory

Cần biết chính xác công cụ nào có thể chạy thay đổi lên data store.

### 4.1. Thành phần cần kiểm kê

- Migration framework và phiên bản.
- Database driver, ORM và native library.
- Migration runner, container image và base image.
- Changelog, migration script và template.
- Plugin, extension, callback và hook.
- Cloud migration service hoặc connector.
- CI/CD workflow, runner và deployment identity.
- Secret provider, certificate và network endpoint.
- Metadata table lưu version/checksum/lock.
- Backup, staging storage và temporary workspace.

### 4.2. Inventory tối thiểu

Với mỗi migration component, ghi:

- Tên và phiên bản.
- Repository và owner.
- Service/data store sử dụng.
- Source/target environment.
- Runtime identity và quyền hiệu lực.
- Network path và endpoint được phép.
- Artifact source và checksum/signature.
- Cách quản lý secret.
- Cơ chế lock, retry và rollback.
- Lịch chạy, approval và audit evidence.

### 4.3. Không bỏ quên script thủ công

Một script chạy từ laptop, bastion hoặc CI runner vẫn có thể có quyền production. Kiểm kê scheduled task, notebook, shell script, stored procedure và công cụ hỗ trợ do data team vận hành. Đường migration ngoài pipeline chính cần owner và kiểm soát tương đương.

## 5. Migration script và tính toàn vẹn của artifact

Migration script là code có khả năng thay đổi dữ liệu và schema. Nó cần được review như code ứng dụng có quyền cao.

### 5.1. Version và checksum

Các công cụ thường lưu migration history hoặc changelog để biết script nào đã chạy. Một số công cụ lưu version, timestamp, trạng thái hoặc checksum. Nếu script đã được áp dụng bị sửa nhưng công cụ không phát hiện, môi trường có thể lệch nhau hoặc thực thi không nhất quán.

- Không sửa migration đã chạy ở môi trường dùng chung trừ quy trình sửa lỗi được định nghĩa.
- Tạo migration mới để điều chỉnh trạng thái.
- Kiểm tra checksum và history trước khi chạy.
- Bảo vệ metadata table khỏi sửa trái phép.
- Đồng bộ migration artifact giữa các môi trường.
- Không xóa lịch sử chỉ để làm pipeline chạy qua.

### 5.2. Code review

Review cần xem:

- DDL/DML và phạm vi bảng/collection.
- Thao tác xóa, truncate, drop hoặc overwrite.
- Thay đổi role, grant, owner và permission.
- Dynamic SQL hoặc expression.
- Data transformation và mapping.
- Lock, transaction và thời gian chạy.
- Khả năng chạy lại và hành vi khi thất bại.
- Tác động đến ứng dụng đang hoạt động.
- PII, secret và dữ liệu được ghi ra nơi trung gian.

### 5.3. Dynamic SQL và input

Nếu migration nhận tham số như schema, table, tenant hoặc source name, không ghép trực tiếp input không tin cậy vào câu lệnh. Dùng parameter binding cho value và allowlist cho identifier. Migration nên dùng cấu hình được phê duyệt, không lấy đích database tùy ý từ request hoặc biến môi trường không kiểm soát.

### 5.4. Migration bất biến và reproducibility

Artifact đã được phê duyệt cần bất biến giữa test, staging và production. Không build lại script khác nội dung dưới cùng version. Gắn release với commit, artifact digest, tool version và target scope để có thể truy vết.

## 6. Quyền và identity của migration runner

Migration runner thường cần quyền cao hơn ứng dụng runtime. Không nên dùng chung identity với application service nếu hai vai trò có nhu cầu khác nhau.

### 6.1. Tách identity

- Application runtime identity chỉ có quyền cần cho hoạt động bình thường.
- Migration identity chỉ được cấp quyền trong cửa sổ và scope migration.
- Backup/restore identity có quyền riêng.
- CI build identity không tự động có quyền database production.
- Human break-glass identity cần approval, MFA và audit.

### 6.2. Least privilege

Giới hạn quyền theo database, schema, table và operation. Nếu migration chỉ thay đổi schema trong một database, không cấp quyền quản trị toàn bộ cloud account hoặc cluster.

Tách quyền DDL khỏi quyền đọc dữ liệu khi công cụ và database hỗ trợ. Với data migration, cấp quyền đọc source và ghi target riêng, tránh dùng một credential quản trị chung cho cả hai.

### 6.3. Just-in-time privilege

Có thể cấp quyền migration trong một cửa sổ ngắn, sau khi approval và preflight hoàn tất. Khi job kết thúc, thu hồi quyền hoặc credential. Theo dõi session, principal và thời gian chạy để xác minh không có quyền tồn tại lâu hơn cần thiết.

### 6.4. Separation of duties

Người viết migration không nhất thiết là người duyệt và người thực thi production. Tách trách nhiệm giúp giảm nguy cơ một tài khoản hoặc pipeline thay đổi dữ liệu production mà không có review độc lập.

## 7. Source, target và môi trường

Nhầm source/target có thể gây mất dữ liệu hoặc sao chép dữ liệu nhạy cảm tới môi trường không phù hợp.

### 7.1. Xác minh đích trước khi chạy

Trước migration, xác minh:

- Account/project/subscription.
- Database/cluster identifier.
- Hostname, region và environment.
- Schema và tenant scope.
- Source read endpoint và target write endpoint.
- Encryption key và data classification.
- Owner và approval của target.

Không chỉ dựa vào tên database như `prod` hoặc `staging`; dùng resource ID và thông tin kết nối được quản lý.

### 7.2. Tách môi trường

- Production và non-production dùng identity/credential riêng.
- Không copy dữ liệu production vào development nếu chưa có phê duyệt và biện pháp masking.
- Hạn chế target ngoài tổ chức.
- Không dùng chung bucket staging cho export nhạy cảm.
- Kiểm soát cross-account và cross-region transfer.
- Xác định data residency và retention requirement.

### 7.3. Source read và target write

Data migration thường cần quyền đọc source và ghi target. Phân tách credential và policy theo chiều. Tránh cấp target quyền đọc source nếu không cần hoặc source identity quyền ghi vào production target.

### 7.4. Network isolation

Chỉ mở network path từ runner tới source/target cần thiết. Dùng private endpoint, firewall và egress allowlist. Không expose database listener công khai chỉ để migration job có thể kết nối; ưu tiên network path được phê duyệt hoặc runner nằm trong network phù hợp.

## 8. Secret và credential handling

Migration job cần kết nối database, storage, cloud API hoặc message broker. Credential có thể bị lộ trong pipeline, log, process environment hoặc file tạm.

### 8.1. Không hardcode secret

Không đặt password, token, private key hoặc connection string nhạy cảm trong:

- Migration script hoặc changelog.
- Repository và manifest.
- Dockerfile, image layer hoặc build argument.
- CI log, shell trace và command line.
- Notebook, ticket hoặc tài liệu.
- Backup không được mã hóa.

### 8.2. Secret manager và workload identity

Ưu tiên secret manager hoặc workload identity để cấp credential ngắn hạn. Scope credential theo job, source/target và thời gian. Không dùng một secret dài hạn cho mọi môi trường.

### 8.3. Process và temporary file

Hạn chế secret xuất hiện trong process arguments, environment dump, temporary file và debug bundle. Nếu công cụ yêu cầu file cấu hình, đặt permission chặt, workspace riêng và cleanup sau job. Không in connection string khi báo lỗi.

### 8.4. Rotation và revocation

Có quy trình đổi credential sau migration hoặc khi có dấu hiệu lộ. Khi sự cố xảy ra, revoke tại hệ thống đích; xóa file local hoặc Secret object không đảm bảo credential cũ mất hiệu lực.

## 9. Schema migration và backward compatibility

Schema migration thường diễn ra khi ứng dụng đang chạy. Thay đổi không tương thích có thể làm gián đoạn service hoặc khiến các phiên bản ứng dụng đọc/ghi dữ liệu khác nhau.

### 9.1. Expand-contract

Một chiến lược phổ biến:

1. **Expand:** thêm cột/bảng/index mới theo cách tương thích ngược.
2. **Migrate:** cập nhật dữ liệu hoặc dual-write có kiểm soát.
3. **Switch:** triển khai ứng dụng đọc/ghi cấu trúc mới.
4. **Verify:** xác minh traffic và dữ liệu đã chuyển.
5. **Contract:** chỉ xóa cấu trúc cũ sau khi không còn consumer.

Không xóa cột hoặc đổi kiểu dữ liệu ngay khi ứng dụng cũ vẫn có thể truy cập.

### 9.2. Zero-downtime considerations

DDL có thể lock hoặc rewrite bảng tùy database/engine. Kiểm tra lock behavior, index build mode, transaction semantics và replication lag. Thử trên dữ liệu có kích thước tương tự production.

### 9.3. Migration tuần tự

Dùng lock hoặc cơ chế orchestration để tránh hai runner cùng áp dụng một migration. Nếu có nhiều region/cluster, xác định thứ tự và trạng thái đồng bộ. Không giả định migration tool tự ngăn mọi race trong mọi cách triển khai.

### 9.4. Idempotency

Migration có thể bị retry sau timeout hoặc mất kết nối. Xác định script có thể chạy lại an toàn không, hoặc công cụ ghi nhận trạng thái từng bước thế nào. Không dùng kiểm tra tồn tại đơn giản để che giấu trạng thái nửa hoàn tất mà không có reconciliation.

## 10. Data migration, ETL và CDC

### 10.1. Data migration

Data migration đọc record từ source, biến đổi và ghi vào target. Cần bảo đảm mapping đúng, không bỏ sót, không nhân đôi và không trộn tenant.

### 10.2. ETL/ELT

Pipeline có thể tạo staging table, file trung gian hoặc object storage. Những bản sao này cũng chứa dữ liệu nhạy cảm và cần encryption, access control, retention và cleanup.

### 10.3. Change Data Capture

CDC đọc transaction log hoặc change stream để phát thay đổi tới target. Bảo vệ quyền đọc log, replication slot, offset/checkpoint và message queue. CDC event có thể chứa toàn bộ row hoặc field nhạy cảm.

### 10.4. Ordering và replay

Xác định thứ tự event, duplicate handling, checkpoint và retry semantics. Nếu consumer xử lý lại event, thao tác cần idempotent hoặc có deduplication. Không bỏ qua event chỉ để pipeline bắt kịp mà không có reconciliation.

### 10.5. Data lineage

Ghi nguồn, transformation version, thời điểm, target và job ID. Lineage giúp xác định dữ liệu nào đã được sao chép, biến đổi hoặc xóa khi migration gặp sự cố.

## 11. Data integrity và validation

Migration thành công về mặt exit code không chứng minh dữ liệu đã đúng.

### 11.1. Kiểm tra trước migration

- Row/document count.
- Schema version và constraint.
- Nullability và unique key.
- Referential integrity.
- Data classification và tenant boundary.
- Dung lượng source/target.
- Replication lag và write activity.
- Backup/restore readiness.

### 11.2. Kiểm tra sau migration

- Record count theo bảng, partition hoặc tenant.
- Checksum/hash hoặc aggregate có kiểm soát.
- Foreign key và constraint.
- Null, duplicate và orphan record.
- Giá trị min/max, range và distribution.
- Encoding, timezone, decimal precision và collation.
- Permission, owner, index và schema version.
- Application smoke test và read/write behavior.

Không chỉ so sánh tổng row count nếu transformation có lọc hoặc gộp. Xác định invariant nghiệp vụ và đối soát theo key/scope.

### 11.3. Validation không làm lộ dữ liệu

Dùng count, checksum, aggregate và sampled verification có kiểm soát. Không đưa toàn bộ PII hoặc row content vào log để chứng minh migration đúng.

## 12. Backup, rollback và recovery

Migration có thể không rollback đơn giản, đặc biệt khi đã biến đổi hoặc xóa dữ liệu.

### 12.1. Backup trước migration

- Xác định backup point và consistency.
- Kiểm tra backup encryption và access policy.
- Xác minh retention đủ cho cửa sổ migration.
- Kiểm thử restore trước khi dựa vào backup.
- Xác định owner và thời gian khôi phục.
- Bảo vệ backup khỏi bị ghi/xóa bởi migration identity.

### 12.2. Rollback schema

Một số DDL có thể rollback trong transaction; một số database operation không transactional hoặc gây lock lâu. Migration script có thể có down migration nhưng down script không phải lúc nào cũng đảo ngược dữ liệu đã mất.

Đánh giá rollback theo từng operation. Với thay đổi không thể đảo ngược, cần recovery plan dựa trên backup, forward fix hoặc restore.

### 12.3. Forward fix

Trong hệ thống production, đôi khi sửa bằng migration mới an toàn hơn chạy down migration. Cần có kế hoạch phục hồi dữ liệu, compatibility và kiểm tra ứng dụng.

### 12.4. Point-in-time recovery

Với data store hỗ trợ PITR, xác định retention, log availability và thời gian phục hồi. Thực hiện restore thử nghiệm trong môi trường cô lập, xác minh dữ liệu và quyền trước khi cutover.

### 12.5. Backup độc lập

Migration runner không nên có quyền xóa cả database và backup của database đó. Tách backup identity, storage account và deletion policy để giảm nguy cơ một credential bị lộ phá hủy cả dữ liệu lẫn khả năng khôi phục.

## 13. Locking, concurrency và availability

Migration có thể ảnh hưởng đến workload đang phục vụ người dùng.

### 13.1. Lock và transaction

Xác định lock level, lock duration, transaction boundary và tác động tới query đang chạy. Dùng online index operation hoặc batch khi database hỗ trợ và use case phù hợp.

### 13.2. Connection và resource limit

Giới hạn connection, CPU, I/O và concurrency của migration job. Không để migration chiếm toàn bộ connection pool hoặc làm cạn tài nguyên của application workload.

### 13.3. Retry và timeout

Retry chỉ phù hợp khi thao tác có semantics an toàn. Tránh retry vô hạn với DDL hoặc data transform chưa idempotent. Ghi nhận trạng thái trước khi tiếp tục.

### 13.4. Maintenance window

Chọn cửa sổ dựa trên workload, replication, backup và khả năng rollback. Migration online vẫn cần theo dõi và kế hoạch dừng nếu latency hoặc error vượt ngưỡng.

## 14. CI/CD, approval và execution control

Pipeline migration có thể là đường trực tiếp tới production database. Bảo vệ nó như deployment pipeline đặc quyền.

### 14.1. Pipeline separation

- Build artifact không đồng nghĩa có quyền chạy production migration.
- Tách job test, staging và production.
- Dùng protected environment và approval cho production.
- Giới hạn ai có thể sửa pipeline và secret.
- Runner production nên cô lập khỏi job untrusted.
- Không chạy migration từ fork hoặc pull request chưa tin cậy.

### 14.2. Artifact promotion

Promote cùng artifact đã test qua các môi trường. Xác minh digest, commit và version. Không tạo lại migration package với nội dung khác khi lên production.

### 14.3. Preflight và dry run

Trước khi chạy:

- Xác minh source/target identity.
- Kiểm tra current schema/version và migration history.
- Kiểm tra checksum và artifact provenance.
- Ước lượng lock, dung lượng và thời gian.
- Xác nhận backup và recovery.
- Kiểm tra permission và network path.
- Review destructive operation.
- Có approval và người trực xử lý.

Dry run có thể phát hiện một số lỗi nhưng không thay thế test trên dữ liệu đại diện hoặc backup restore.

### 14.4. Single execution control

Dùng orchestration/lock để tránh nhiều runner đồng thời. Có thể dùng advisory lock hoặc migration metadata lock tùy công cụ/database. Theo dõi job đang chạy và không khởi động lại mù quáng khi job timeout ở client nhưng server-side statement còn hoạt động.

## 15. Migration tool supply chain

Migration tool và plugin là dependency có quyền cao. Lỗ hổng hoặc artifact bị thay thế có thể dẫn tới thay đổi dữ liệu production.

### 15.1. Dependency inventory

Ghi tool version, driver, plugin, runtime, container image, native library và source registry. Theo dõi advisory và end-of-life.

### 15.2. Artifact integrity

- Dùng package registry được phê duyệt.
- Pin version và image digest.
- Xác minh checksum/signature theo khả năng hệ sinh thái.
- Bảo vệ release artifact và build runner.
- Review plugin và custom extension.
- Tạo SBOM cho migration runner image khi phù hợp.

### 15.3. Runtime hardening

Chạy runner với user không đặc quyền ở OS, filesystem hạn chế và network allowlist. Không mount Docker socket, host path hoặc secret không cần. Tách runner theo môi trường và data classification.

### 15.4. Update và rollback tool

Nâng cấp tool/driver cần kiểm thử tương thích với database, migration history và checksum behavior. Giữ artifact cũ theo quy trình rollback nhưng không tiếp tục chạy version có lỗ hổng đã biết mà không có exception được quản lý.

## 16. Logging, monitoring và audit

### 16.1. Sự kiện cần ghi

- Migration ID, version, checksum và artifact digest.
- Runner identity, actor, approval và pipeline run ID.
- Source/target resource ID và environment.
- Start/end time, duration và exit status.
- Schema change và operation category.
- Row count, batch count và validation result.
- Lock wait, timeout, retry và error category.
- Backup ID và recovery point.
- Cutover event và application version.

Không ghi raw secret, connection string, PII hoặc toàn bộ row data. Log nên giúp truy vết mà không trở thành nơi lưu bản sao dữ liệu nhạy cảm.

### 16.2. Dấu hiệu cần cảnh báo

- Migration chạy ngoài change window.
- Artifact checksum khác với bản đã review.
- Runner identity hoặc target database bất thường.
- Script thực hiện DROP/TRUNCATE/GRANT ngoài kế hoạch.
- Số row thay đổi vượt ngưỡng.
- Migration lock hoặc query duration tăng cao.
- Source/target endpoint thay đổi.
- CDC lag, duplicate hoặc dropped event.
- Backup không có hoặc không restore được.
- Migration metadata table bị sửa ngoài runner.
- Credential được truy cập từ pipeline/job không dự kiến.

### 16.3. Ứng phó sự cố

1. Dừng runner hoặc ngăn migration tiếp tục nếu an toàn.
2. Xác định artifact, version, identity, source/target và operation đã chạy.
3. Giữ audit log, migration history, job output đã redacted và database event.
4. Xác định dữ liệu/schema bị thay đổi và phạm vi record.
5. Ngăn các job khác chạy tiếp hoặc ghi vào target khi cần.
6. Thu hồi credential và pipeline token nếu có dấu hiệu lộ.
7. Đánh giá restore, forward fix hoặc replay từ source.
8. Kiểm tra dữ liệu sau phục hồi và application compatibility.
9. Xác minh runner, artifact và dependency không còn bị kiểm soát.
10. Cập nhật inventory, approval và guardrail.

## 17. Kiểm thử migration tool có phạm vi

Kiểm thử cần xác định database, source/target, môi trường, dataset, runner identity và cửa sổ thời gian. Dùng dữ liệu thử nghiệm hoặc bản sao đã được phê duyệt; không thử migration phá hủy trên production ngoài kế hoạch.

| Nhóm | Trường hợp cần xác minh | Kết quả mong đợi |
|---|---|---|
| Artifact | Script bị sửa sau review | Checksum/provenance mismatch bị phát hiện |
| Authorization | Runner dùng quyền ngoài scope | Bị từ chối |
| Environment | Target trỏ nhầm production/non-production | Preflight dừng job |
| Secrets | Credential trong log/manifest/args | Không bị lộ |
| Network | Runner kết nối database ngoài allowlist | Bị chặn |
| Concurrency | Hai runner cùng migration | Chỉ một runner được thực thi |
| Idempotency | Retry sau timeout hoặc job restart | Không nhân đôi hoặc phá dữ liệu |
| Schema compatibility | App cũ và mới chạy cùng lúc | Không có breaking change ngoài kế hoạch |
| Data integrity | Mapping, count, checksum và constraints | Đạt invariant đã xác định |
| Tenant isolation | Record thuộc tenant khác | Không bị trộn hoặc chuyển nhầm |
| Backup | Restore trước migration | Khôi phục được trong RTO/RPO mục tiêu |
| Rollback | Down migration hoặc forward fix | Hành vi và giới hạn được chứng minh |
| Resource | Table lớn, lock và batch | Không vượt giới hạn vận hành |
| CDC | Duplicate, ordering và checkpoint | Có replay/dedup/reconciliation |
| Logging | PII và secret trong output | Được redacted |
| Audit | Actor, approval, artifact và target | Truy vết đầy đủ |
| Supply chain | Tool/plugin/image có advisory | Có inventory và patch plan |

### 17.1. Kiểm thử sau thay đổi

Đánh giá lại khi:

- Thêm migration tool, plugin, driver hoặc runner image.
- Thay source/target database hoặc cloud account.
- Thay credential, workload identity hoặc network route.
- Thay migration script, changelog hoặc naming/version convention.
- Thay CI/CD, approval, artifact promotion hoặc GitOps.
- Thay schema lớn, partition, index hoặc replication.
- Thay ETL/CDC, checkpoint hoặc transformation.
- Thay backup, restore, retention hoặc cutover plan.

Mỗi phát hiện cần gắn migration ID, artifact digest, runner identity, source/target, data scope, bằng chứng và kết quả xác minh lại.

## 18. Ví dụ: migration database khách hàng sang schema mới

Một dịch vụ SaaS cần tách địa chỉ giao hàng khỏi bảng khách hàng để hỗ trợ nhiều địa chỉ. Ứng dụng hiện tại vẫn đang hoạt động và có nhiều phiên bản được triển khai.

### 18.1. Thiết kế có rủi ro

- Developer sửa trực tiếp schema production.
- Migration runner dùng database admin account.
- Script drop cột cũ ngay trong cùng release.
- Pipeline lấy connection string từ variable dùng chung.
- Không có backup restore test.
- Không kiểm tra record count hoặc quan hệ tenant.
- Hai runner có thể chạy cùng lúc.
- Log chứa toàn bộ dữ liệu mẫu và connection string.

Các lỗi này có thể dẫn tới data loss, downtime, lộ credential hoặc migration sai target.

### 18.2. Thiết kế an toàn hơn

1. Tạo migration artifact có version và checksum trong repository.
2. Review DDL/DML, quyền và compatibility.
3. Dùng runner identity chỉ có quyền trên schema liên quan.
4. Cấp credential ngắn hạn từ secret manager.
5. Xác minh target resource ID và backup restore.
6. Expand: tạo bảng địa chỉ mới và index tương thích.
7. Deploy ứng dụng có thể đọc cấu trúc cũ và mới.
8. Backfill theo batch, tenant scope và checkpoint.
9. Đối soát count, key, duplicate và dữ liệu mẫu đã kiểm soát.
10. Switch ứng dụng sang cấu trúc mới và theo dõi.
11. Contract: chỉ xóa cột cũ sau khi không còn consumer.
12. Thu hồi migration credential và lưu audit evidence.

### 18.3. Kiểm soát theo lớp

| Lớp | Kiểm soát |
|---|---|
| Source control | Versioned migration, review và checksum |
| CI/CD | Protected environment, approval và artifact promotion |
| Identity | Runner riêng, just-in-time privilege |
| Secret | Secret manager, credential ngắn hạn |
| Network | Private path tới source/target |
| Database | Schema scope, lock và timeout |
| Data | Batch, checkpoint, reconciliation và tenant validation |
| Recovery | Backup restore, forward fix và cutover plan |
| Operations | Audit, monitoring và revoke sau job |

## 19. Sai lầm thường gặp

- **Dùng database admin account cho mọi migration:** mở rộng blast radius khi runner bị xâm nhập.
- **Chạy script trực tiếp từ laptop:** thiếu artifact integrity, approval và audit nhất quán.
- **Sửa migration đã chạy:** làm checksum và history lệch giữa môi trường.
- **Tin migration tool tự ngăn concurrency:** cách triển khai có thể tạo nhiều runner hoặc race.
- **Không xác minh target:** có thể chạy nhầm account, region hoặc database.
- **Copy production data sang staging không masking:** mở thêm nơi lưu dữ liệu nhạy cảm.
- **Đặt credential trong script hoặc image:** tạo bản sao secret khó thu hồi.
- **Không kiểm tra dynamic SQL:** input hoặc config có thể thay đổi query structure.
- **Coi exit code 0 là dữ liệu đúng:** cần validation và reconciliation.
- **Giả định mọi DDL rollback được:** nhiều thay đổi không đảo ngược hoặc không transactional.
- **Không có backup restore test:** backup tồn tại nhưng có thể không phục hồi được.
- **Retry vô hạn:** có thể lặp thao tác hoặc gây quá tải.
- **Không dùng expand-contract:** ứng dụng cũ có thể lỗi khi schema đổi.
- **Bỏ qua CDC checkpoint và replay:** có thể mất hoặc nhân đôi event.
- **Log toàn bộ row/connection string:** lộ PII và credential.
- **Không thu hồi quyền runner:** quyền đặc quyền tồn tại sau khi migration hoàn tất.

## 20. Checklist rà soát Migration tool

- [ ] Migration tool, runner, driver, plugin và phiên bản được inventory.
- [ ] Mỗi migration có owner, purpose, source/target và data scope.
- [ ] Script/changelog được version control, review và gắn checksum/artifact digest.
- [ ] Migration đã chạy không bị sửa trực tiếp ngoài quy trình.
- [ ] Runner identity tách khỏi application identity và có least privilege.
- [ ] Production privilege được cấp có thời hạn và có approval.
- [ ] Source/target account, region, database và environment được xác minh trước khi chạy.
- [ ] Network path tới source/target là private hoặc được giới hạn theo policy.
- [ ] Credential lấy từ secret manager/workload identity, không hardcode hoặc log.
- [ ] CI/CD runner, pipeline và artifact repository được bảo vệ.
- [ ] Không chạy migration từ untrusted branch/fork hoặc runner dùng chung không kiểm soát.
- [ ] Migration có lock/concurrency control và retry semantics rõ.
- [ ] Schema change có compatibility/expand-contract plan.
- [ ] Data migration có batch, checkpoint, idempotency và tenant scope.
- [ ] ETL/CDC có ordering, replay, deduplication và reconciliation.
- [ ] Data integrity được xác minh trước/sau migration.
- [ ] Backup được tạo, mã hóa và restore test.
- [ ] Rollback/forward fix và cutover plan được ghi rõ.
- [ ] Resource, lock, timeout và connection limit được kiểm soát.
- [ ] Tool, plugin, driver và runner image có SBOM/advisory monitoring phù hợp.
- [ ] Log/audit có actor, artifact, target, operation và kết quả nhưng không chứa secret/PII.
- [ ] Có alert cho target drift, artifact mismatch, destructive operation và job bất thường.
- [ ] Credential và quyền migration được thu hồi sau khi hoàn tất.
- [ ] Kiểm thử được thực hiện trong phạm vi phê duyệt và sau thay đổi.

## Kết luận

Migration tool có quyền thay đổi cấu trúc và di chuyển lượng lớn dữ liệu, vì vậy nó là một workload đặc quyền trong data-store attack surface. Bảo vệ quy trình cần kiểm soát nguồn gốc migration artifact, tách identity, giới hạn source/target, quản lý secret, kiểm tra tương thích, bảo đảm data integrity và có backup/restore thực sự hoạt động. CI/CD approval, concurrency control, monitoring và thu hồi quyền giúp giảm nguy cơ script hoặc runner bị lạm dụng. Một migration chỉ nên được xem là hoàn tất khi schema và dữ liệu đã được xác minh, ứng dụng hoạt động đúng và đường quyền tạm thời đã được đóng.

