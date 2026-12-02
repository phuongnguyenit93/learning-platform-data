# Thử phục hồi dịch vụ từ image, cấu hình và dữ liệu đã sao lưu

## Mục tiêu bài học

Sau bài học này, bạn có thể:

- Xác định các thành phần cần khôi phục để đưa DEVOPS_BACKSTAGE trở lại hoạt động.
- Phân biệt image ứng dụng, cấu hình runtime, secret, database và dữ liệu ở các dịch vụ bên ngoài.
- Lập recovery manifest gắn một bản phát hành với image digest, source commit, config revision và backup point.
- Chọn logical backup hoặc PostgreSQL point-in-time recovery (PITR) theo RPO/RTO.
- Khôi phục database và object storage trong môi trường cô lập trước khi mở traffic.
- Đưa Backstage lên lại bằng image đã xác minh và cấu hình tương thích với dữ liệu.
- Kiểm tra Catalog, Scaffolder, TechDocs, Search, authentication và plugin nội bộ sau phục hồi.
- Phân biệt rollback Deployment với phục hồi dữ liệu và schema database.
- Diễn tập DR, đo thời gian phục hồi và cập nhật runbook.

## 1. Phạm vi và mô hình phục hồi

DEVOPS_BACKSTAGE là developer portal kết hợp Software Catalog, metadata ownership, Software Templates, TechDocs, Search và các plugin tích hợp DevOps. Khi dịch vụ gặp sự cố lớn, khôi phục một container đang chạy chưa đủ. Portal có thể khởi động nhưng vẫn thiếu entity, trạng thái task, tài liệu đã publish, cấu hình xác thực hoặc quyền gọi các hệ thống bên ngoài.

Một lần phục hồi đầy đủ phải ghép đúng các thành phần:

1. **Ứng dụng:** Docker image đã build và kiểm thử.
2. **Cấu hình:** app-config, Kubernetes manifests/Helm values, feature flags và cấu hình plugin.
3. **Secrets:** database credentials, OAuth client secret, SCM tokens, cloud identity và signing material do tổ chức quản lý.
4. **Database:** dữ liệu của Catalog, Scaffolder và các backend plugin có persistence.
5. **Object storage và file state:** TechDocs, uploads hoặc dữ liệu plugin lưu ngoài database.
6. **Nguồn dữ liệu:** repository chứa catalog-info.yaml, template.yaml, docs và source code.
7. **Dịch vụ phụ thuộc:** identity provider, Git provider, CI/CD, search engine, cache, monitoring và secret manager.

Backstage production deployment thường dùng Docker image, PostgreSQL, authentication provider và hạ tầng triển khai như Kubernetes hoặc ECS. Mỗi môi trường có thể dùng nền tảng khác nhau, nhưng recovery manifest cần chỉ ra chính xác phiên bản và dữ liệu tương ứng. [Backstage production deployment](https://backstage.io/docs/next/golden-path/deployment/)

### 1.1. Định nghĩa RPO và RTO

Trước khi chọn chiến lược backup, chủ hệ thống cần thống nhất:

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể chấp nhận mất, tính theo thời gian. RPO 15 phút nghĩa là sau sự cố, dữ liệu có thể phải quay về một thời điểm cách hiện tại không quá 15 phút.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ về mức hoạt động đã định nghĩa.

Ví dụ mục tiêu minh họa cho DEVOPS_BACKSTAGE:

| Thành phần | RPO mục tiêu | RTO mục tiêu | Chiến lược gợi ý |
| --- | --- | --- | --- |
| PostgreSQL production | 15 phút | 2 giờ | Base backup định kỳ, WAL archive và PITR. |
| Docker image đã phát hành | 0 cho bản release đã duyệt | 30 phút | Registry retention/replication, deploy bằng digest. |
| App config và manifests | 0 cho commit đã duyệt | 30 phút | Git, review và release tag. |
| Secrets | Theo chính sách secret manager | 30-60 phút | Secret manager replication, recovery key và audit. |
| TechDocs object storage | 1 giờ hoặc theo pipeline publish | 2 giờ | Bucket versioning/replication hoặc rebuild từ repository. |
| Search index | Có thể rebuild | 2-4 giờ | Rebuild từ Catalog và các collator. |

Đây là giá trị mẫu để xây dựng bài thực hành. Chủ hệ thống phải thay bằng mục tiêu đã được business owner và operations phê duyệt.

### 1.2. Phân biệt dữ liệu gốc và dữ liệu có thể dựng lại

Không phải mọi dữ liệu Backstage đều có cùng mức độ quan trọng:

| Dữ liệu | Nguồn sự thật | Có thể dựng lại? | Cần backup? |
| --- | --- | --- | --- |
| Entity descriptors | Git repositories hoặc entity providers | Có thể re-ingest, nhưng cần đúng commit/source state. | Có; backup database giúp phục hồi nhanh và giữ trạng thái xử lý. |
| Scaffolder task history/state | Backend database | Không thể suy ra đầy đủ từ template. | Có. |
| Custom plugin records | Database của plugin hoặc external service | Tùy nghiệp vụ. | Có nếu là dữ liệu nghiệp vụ. |
| TechDocs generated sites | Repository docs + CI output hoặc object storage | Có thể generate lại nếu source và toolchain còn. | Có nếu RTO yêu cầu nhanh hoặc source không đủ để tái tạo chính xác. |
| Search index | Catalog và các collator/source | Thường có thể rebuild. | Thường không cần backup riêng nếu rebuild nằm trong RTO. |
| Cache | Database/object storage/source system | Có. | Thường không cần backup. |
| Image | Container registry | Không nên build lại trong lúc DR. | Giữ image theo digest và retention policy. |
| Secrets | Secret manager/KMS | Không thể dựng lại từ config công khai. | Cần quy trình recovery riêng, backup mã hóa và kiểm soát quyền. |

Catalog thường ingest entity từ các nguồn authoritative như YAML trong source control rồi lưu, xử lý và phục vụ qua database. Vì vậy, repository vẫn là nguồn dữ liệu gốc của entity descriptor; database backup giúp giữ trạng thái và rút ngắn thời gian phục hồi. [The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/)

## 2. Recovery manifest: ghép đúng image, config và backup

Mỗi bản phát hành production nên có một manifest ghi lại các thành phần cần khôi phục. Không chọn image tag dạng latest hoặc dùng config hiện tại một cách phỏng đoán khi khôi phục dữ liệu cũ.

### 2.1. Nội dung recovery manifest

| Trường | Ví dụ | Mục đích |
| --- | --- | --- |
| Release ID | backstage-2026.12.01.3 | Mã bản phát hành nội bộ. |
| Source commit | Git commit SHA | Xác định source đã build. |
| Image | registry.example.com/devops-backstage@sha256:... | Chọn đúng image bất biến. |
| Build provenance | Attestation/SBOM reference | Xác minh image được tạo từ source và pipeline nào. |
| Node/Backstage version | Theo release đã kiểm thử | Đối chiếu runtime và compatibility. |
| Config revision | Git commit hoặc config bundle version | Khôi phục đúng app-config và manifests. |
| Secret references | Secret ID + version, không ghi giá trị | Lấy đúng credential từ secret manager. |
| Database backup | Backup ID, database list, timestamp | Chọn snapshot hoặc PITR target. |
| Object storage version | Bucket/container + snapshot/version marker | Khôi phục TechDocs và file state. |
| Schema/migration level | Release hoặc migration checkpoint | Kiểm tra compatibility giữa code và DB. |
| Validation evidence | CI result, smoke-test report | Biết release nào đã qua kiểm tra. |

Ví dụ manifest rút gọn:

```yaml
release:
  id: backstage-2026.12.01.3
  sourceCommit: 9b3a7c1d2e4f
  image: registry.example.com/platform/devops-backstage@sha256:REPLACE_WITH_DIGEST
  configRevision: 7a61c0e2
  nodeVersion: 24.12.0
  backstageVersion: 1.x
  database:
    backupId: backstage-prod-2026-12-01T00-00Z
    recoveryTarget: "2026-12-01T00:00:00Z"
  techdocs:
    provider: awsS3
    bucket: devops-backstage-techdocs
    versionMarker: techdocs-backup-2026-12-01
  secrets:
    secretManager: production
    versionSet: backstage-prod-release-2026-12-01
```

Các giá trị trên chỉ là placeholder. Không ghi password, token, private key hoặc nội dung secret vào manifest. Lưu manifest cùng release metadata trong nơi có audit và retention.

### 2.2. Dùng image digest thay cho tag mutable

Tag như stable, latest hoặc production có thể được trỏ sang image khác sau khi build. Digest xác định nội dung image cụ thể:

```bash
docker pull registry.example.com/platform/devops-backstage@sha256:IMAGE_DIGEST
docker image inspect registry.example.com/platform/devops-backstage@sha256:IMAGE_DIGEST
```

Giữ image release trong registry đủ lâu để đáp ứng retention của DR. Nên replicate image sang registry hoặc region dự phòng. Khi phục hồi, deploy đúng digest đã qua kiểm thử, không rebuild image từ source trong lúc sự cố đang diễn ra.

### 2.3. Backup cấu hình và secrets

Đưa các file cấu hình không chứa secret vào source control:

- app-config.yaml và app-config.production.yaml.
- Kubernetes Deployment, Service, Ingress, ConfigMap, NetworkPolicy và Helm values.
- Cấu hình auth provider, plugin, TechDocs publisher và database connection structure.
- Release manifest, migration notes và runbook.

Secret chỉ lưu trong secret manager hoặc cơ chế runtime được tổ chức phê duyệt. Recovery plan phải có quyền truy cập secret manager, KMS key, workload identity và quy trình khôi phục key. Backup secret phải được mã hóa, tách quyền truy cập và có audit.

Kubernetes Secret mặc định lưu giá trị dạng base64; base64 không phải mã hóa. Bật encryption at rest cho dữ liệu Secret trong cluster hoặc dùng external secret manager phù hợp. [Backstage Kubernetes deployment](https://backstage.io/docs/deployment/k8s/)

### 2.4. Kiểm tra tính nhất quán giữa các artifact

Trước khi phát hành, ghi nhận:

- Image digest được tạo từ source commit nào.
- Config revision có tương thích với image đó không.
- Secret references có tồn tại ở môi trường đích không.
- Database schema/migration có tương thích với release không.
- TechDocs publisher đang trỏ tới bucket/container nào.
- Plugin nào có external state riêng.

Không dùng một backup database cũ với image mới nếu chưa kiểm tra migration. Cũng không dùng config của môi trường staging để phục hồi production chỉ vì cấu trúc tương tự.

## 3. Thiết kế backup cho Backstage

### 3.1. PostgreSQL là dữ liệu trạng thái chính

Backstage Database Service cấp Knex client cho từng backend plugin. Nếu không cấu hình backend.database, plugin có thể nhận database SQLite in-memory và dữ liệu sẽ mất khi service restart. Môi trường production nên dùng PostgreSQL được quản lý độc lập với vòng đời của Backstage pod.

Database service có scope theo plugin. Tùy cấu hình triển khai, có thể có một hoặc nhiều database logic; inventory phải liệt kê đầy đủ database, role, extension, schema và plugin owner. Không chỉ backup database có tên backstage rồi mặc định mọi plugin state đều nằm trong đó.

Backstage Database Service cho phép plugin chạy migration trong quá trình khởi tạo. Framework không tự quản lý schema migration cho mọi plugin; plugin hoặc module chịu trách nhiệm migration của mình. [Database Service](https://backstage.io/docs/next/backend-system/core-services/database/) và [Backend plugins](https://backstage.io/docs/plugins/backend-plugin/)

### 3.2. Chọn logical backup hay PITR

PostgreSQL có hai hướng backup thường gặp:

| Phương pháp | Công cụ/cơ chế | Phù hợp với | Giới hạn |
| --- | --- | --- | --- |
| Logical backup | pg_dump và pg_restore | Database nhỏ/vừa, chuyển database, restore chọn lọc hoặc sang server mới. | Phục hồi tới thời điểm dump; không replay WAL để chọn một thời điểm bất kỳ. |
| Physical backup + WAL | Base backup, WAL archiving, PITR | RPO thấp, database lớn hoặc cần phục hồi tới thời điểm ngay trước lỗi. | Phức tạp hơn; cần chuỗi WAL liên tục và tương thích phiên bản/cluster. |
| Managed database snapshot/PITR | Backup service của cloud/database provider | Production dùng managed PostgreSQL. | Phụ thuộc retention, region, restore time và tính năng của provider. |

pg_dump tạo snapshot nhất quán tại thời điểm bắt đầu dump và có thể restore sang phiên bản PostgreSQL mới hơn trong nhiều trường hợp. Archive format như custom (-Fc) dùng với pg_restore để chọn lọc hoặc chạy restore song song. [PostgreSQL SQL Dump](https://www.postgresql.org/docs/current/backup-dump.htm) và [pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html)

Nếu cần PITR, dùng base backup kết hợp chuỗi WAL archive liên tục. pg_dump/pg_dumpall là logical dump, không chứa dữ liệu file-level cần để replay WAL. PITR khôi phục cả database cluster theo base backup/WAL, không phải một plugin database riêng lẻ. [PostgreSQL Continuous Archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html)

### 3.3. Ví dụ tạo logical backup

Với database Backstage nhỏ hoặc môi trường lab, có thể tạo custom-format dump:

```bash
pg_dump \
  --format=custom \
  --file=backstage.dump \
  --dbname="$DATABASE_URL"

pg_dumpall \
  --globals-only \
  --file=postgres-globals.sql \
  --host="$PGHOST" \
  --port="$PGPORT" \
  --username="$PGUSER"
```

DATABASE_URL và thông tin kết nối được cấp qua secret manager hoặc môi trường bảo mật. Không đặt password trực tiếp trong command line hoặc ghi ra log. Nếu Backstage dùng nhiều database logic, tạo dump cho từng database và ghi rõ mapping trong recovery manifest. Globals dump giúp lưu role và các đối tượng cấp cluster cần thiết; review quyền và ownership trước khi áp dụng vào môi trường phục hồi.

File postgres-globals.sql cũng là dữ liệu nhạy cảm vì có thể chứa định nghĩa role và thông tin xác thực đã hash. Mã hóa và giới hạn quyền đọc giống database backup; không commit file này vào repository.

Ghi nhận thêm:

- PostgreSQL server major version và pg_dump client version.
- Database names, owner roles, extensions và encoding.
- Timestamp/time zone bắt đầu dump.
- Exit code, warning và kích thước file.
- Checksum của backup archive.

Không coi việc file dump được tạo ra là bằng chứng backup hợp lệ. Phải kiểm tra exit code, warning, checksum và thực hiện restore thử.

### 3.4. Ví dụ restore logical backup vào database mới

Thực hiện restore vào database cô lập, không ghi đè database production đang hoạt động:

```bash
createdb \
  --host="$RESTORE_PGHOST" \
  --username="$RESTORE_PGUSER" \
  --owner=backstage_app \
  backstage_restore

pg_restore \
  --exit-on-error \
  --no-owner \
  --role=backstage_app \
  --dbname=backstage_restore \
  backstage.dump
```

Role backstage_app phải được tạo và cấp quyền phù hợp trước khi restore. Cần restore extension và role dependency theo đúng môi trường; không sao chép quyền superuser một cách máy móc. Nếu dump có owner/ACL cần giữ, thiết kế role mapping rõ ràng và kiểm tra trước khi chạy.

Nếu cần ghi đè database đã tồn tại, hãy dừng ứng dụng ghi vào database, xác nhận đích và có backup hiện trạng trước khi dùng tùy chọn --clean. Bài lab nên ưu tiên tạo database mới để tránh xóa nhầm dữ liệu.

### 3.5. Thiết lập PITR

Với PITR, quy trình tổng quát:

1. Tạo base backup của PostgreSQL cluster.
2. Bật WAL archiving và lưu WAL vào storage bền vững, độc lập với node database.
3. Theo dõi archive command và cảnh báo khi WAL không được archive liên tục.
4. Kiểm tra base backup và WAL có thể truy cập từ vùng phục hồi.
5. Khi có sự cố, tạo cluster mới từ base backup đã chọn.
6. Cấu hình recovery để replay WAL tới target time hoặc target transaction đã được phê duyệt.
7. Xác minh database recovery hoàn tất, ghi lại timeline và recovery target.
8. Mở kết nối Backstage vào database phục hồi sau khi đã kiểm tra schema và dữ liệu.

Nếu thiếu một đoạn WAL cần thiết, không thể replay tới target time mong muốn. Chọn một target time nằm trong phạm vi backup/WAL thực tế và ghi rõ phần dữ liệu có thể mất. PITR cần được diễn tập trên phiên bản PostgreSQL tương thích, không chỉ bật cấu hình archive rồi coi như đã có DR.

### 3.6. Backup role, quyền và extension

Ngoài table data, Backstage có thể phụ thuộc:

- Database roles và grants.
- Schema, extension và collation.
- Sequence, large object và migration bookkeeping tables.
- SSL/TLS settings, CA bundle và network access.
- Connection pool limits và database parameter group.

Khôi phục data mà thiếu role hoặc extension có thể khiến backend khởi động nhưng một số plugin lỗi khi truy vấn. Lưu cấu hình database trong config repository và ghi các extension/role dependency trong recovery manifest.

### 3.7. Backup object storage cho TechDocs

TechDocs có thể lưu generated static files ở local filesystem hoặc external storage như AWS S3, Google Cloud Storage và Azure Blob Storage. Recommended setup tạo tài liệu trên CI/CD và publish lên external storage. External storage giúp nội dung không mất khi Backstage pod restart hoặc thay thế. [TechDocs architecture](https://backstage.io/docs/features/techdocs/architecture/) và [TechDocs configuration](https://backstage.io/docs/features/techdocs/configuration/)

Đối với bucket/container production:

- Bật versioning hoặc cơ chế snapshot/replication mà provider hỗ trợ.
- Dùng backup policy cho object, metadata, lifecycle và delete marker.
- Giữ quyền đọc/ghi theo least privilege.
- Lưu bucket name, region, prefix và version marker trong recovery manifest.
- Kiểm tra restore một số entity docs đại diện, bao gồm asset và index.html.
- Nếu dùng local publisher, đặt publish directory trên persistent volume và backup volume riêng; không coi container filesystem là dữ liệu bền vững.

Nếu TechDocs builder là external, CI của từng repository là nơi generate và publish site. Có thể rebuild từ source, nhưng phải giữ toolchain, MkDocs plugins, TechDocs CLI và config tương thích với bản đã phát hành. [Configuring CI/CD for TechDocs](https://backstage.io/docs/features/techdocs/configuring-ci-cd/)

### 3.8. Catalog, Search và các nguồn bên ngoài

- **Catalog:** giữ database backup để phục hồi entity state nhanh; đồng thời bảo đảm các repository/provider nguồn vẫn truy cập được để refresh entity sau phục hồi.
- **Search:** index thường có thể rebuild từ Catalog và các collator. Nếu rebuild mất nhiều thời gian, snapshot search engine có thể rút ngắn RTO nhưng phải tương thích với engine version.
- **Scaffolder:** backup database vì task state/history có thể cần cho việc theo dõi tác vụ đã chạy hoặc còn dang dở.
- **Custom plugins:** xác định plugin nào có bảng riêng, object storage riêng, queue hoặc external state.
- **Identity provider và SCM:** trạng thái tài khoản/repository thuộc hệ thống ngoài. Backstage chỉ lưu cấu hình kết nối và dữ liệu được đồng bộ.

Không đưa cache vào cùng mức ưu tiên với dữ liệu nghiệp vụ. Cache mất có thể làm tăng thời gian warm-up, nhưng không nên làm mất nguồn dữ liệu gốc.

### 3.9. Bảo vệ backup

- Mã hóa backup khi truyền và khi lưu.
- Lưu ít nhất một bản ngoài failure domain của production.
- Dùng immutable retention hoặc object lock nếu chính sách yêu cầu chống xóa/sửa.
- Tách quyền tạo backup, đọc backup và xóa backup.
- Ghi audit cho restore và truy cập dữ liệu backup.
- Kiểm tra checksum sau upload/download.
- Thử restore định kỳ trong tài khoản/project/namespace cô lập.
- Không dùng backup production cho môi trường thử nghiệm nếu chưa có quy trình bảo vệ hoặc masking dữ liệu nhạy cảm.

## 4. Quy trình phục hồi dịch vụ

### 4.1. Kích hoạt và cô lập sự cố

Khi production không còn hoạt động ổn định hoặc dữ liệu có nguy cơ bị hỏng:

1. Mở incident và chỉ định incident commander, database owner, platform operator và service owner.
2. Ghi thời điểm phát hiện, phạm vi ảnh hưởng, dữ liệu cuối cùng được xác nhận tốt và các thay đổi gần nhất.
3. Tạm dừng pipeline deploy, automation và thao tác ghi có thể làm thay đổi dữ liệu.
4. Chặn traffic người dùng hoặc chuyển sang maintenance page.
5. Dừng Backstage replicas và worker có thể tiếp tục ghi vào database/object storage trong lúc restore.
6. Giữ nguyên log, audit trail và snapshot hiện trạng để điều tra.
7. Chọn recovery point đã được phê duyệt theo RPO; xác định image/config release tương thích.

Không phục hồi trực tiếp đè lên nguồn production khi chưa xác nhận backup, recovery target và phạm vi dữ liệu. Nếu có thể, restore vào database/bucket mới trong vùng cô lập rồi chuyển traffic sau khi kiểm tra.

### 4.2. Xác định đúng recovery point

Đối chiếu các mốc sau:

- Thời điểm backup database hoặc target time PITR.
- Mốc snapshot/version của TechDocs bucket và object storage khác.
- Commit nguồn Catalog/templates/docs.
- Release ID, image digest và config revision.
- Thời điểm thay đổi schema, plugin hoặc credential.

Chọn một mốc nhất quán mà các thành phần có thể ghép lại. Nếu database được phục hồi về trước một lần publish TechDocs, có thể tài liệu mới hơn vẫn tồn tại trong bucket. Quyết định giữ hoặc rollback tài liệu phải theo chính sách nghiệp vụ; không giả định snapshot độc lập luôn đồng bộ tự động.

### 4.3. Khôi phục database trước khi khởi động backend

Với logical backup:

1. Tạo PostgreSQL instance/database đích có version và extension tương thích.
2. Khôi phục role, grants và database ownership cần thiết.
3. Restore từng database logic từ archive.
4. Chạy kiểm tra database connection, schema, migration tables, row counts và quyền.
5. Giữ endpoint restore riêng, chưa cho Backstage production kết nối.

Với PITR:

1. Tạo cluster mới từ base backup đã chọn.
2. Cấu hình WAL restore và target time.
3. Đợi PostgreSQL hoàn tất recovery và chuyển sang trạng thái có thể nhận kết nối.
4. Kiểm tra recovery target/time, database list, role, extension và log.
5. Giữ cluster mới ở vùng cô lập cho tới khi Backstage xác minh xong.

Nếu hệ thống dùng managed PostgreSQL, thực hiện restore snapshot/PITR theo thao tác của provider và ghi nhận endpoint mới. Không thay endpoint trong Backstage trước khi database đã sẵn sàng.

### 4.4. Khôi phục object storage và file state

Với TechDocs trên S3/GCS/Azure Blob:

1. Tạo bucket/container đích hoặc vùng restore riêng.
2. Khôi phục object versions/snapshot theo recovery manifest.
3. Kiểm tra quyền đọc/ghi, encryption key và lifecycle policy.
4. Xác minh object mẫu, entity path, index.html, assets và metadata.
5. Cập nhật publisher config trỏ tới bucket/container đích.

Nếu dùng local TechDocs publisher, khôi phục persistent volume hoặc backup directory vào đúng publishDirectory. Không khôi phục vào filesystem tạm của container nếu dữ liệu cần tồn tại sau lần restart tiếp theo.

### 4.5. Khôi phục cấu hình và secrets

Khôi phục đúng config revision:

- Database endpoint và pool settings.
- Auth provider, callback URL và public URL.
- Git/SCM integrations.
- TechDocs builder/publisher.
- Search backend và cache endpoint.
- Plugin configuration và external service URLs.
- Kubernetes resources, ingress và resource limits.

Lấy secret theo secret ID/version từ secret manager. Nếu credential cũ đã bị rotate hoặc nghi ngờ bị lộ, tạo credential mới thay vì khôi phục lại giá trị đã bị thu hồi. Kiểm tra quyền KMS/secret manager và workload identity của cluster phục hồi.

Ví dụ cấu hình Backstage dùng PostgreSQL và external TechDocs storage:

```yaml
backend:
  database:
    client: pg
    connection:
      host: ${POSTGRES_HOST}
      port: ${POSTGRES_PORT}
      user: ${POSTGRES_USER}
      password: ${POSTGRES_PASSWORD}

techdocs:
  builder: external
  publisher:
    type: awsS3
    awsS3:
      bucketName: ${TECHDOCS_BUCKET}
      region: ${AWS_REGION}
```

Đây là ví dụ cấu trúc. Credential được cấp qua Secret hoặc workload identity, không ghi giá trị thật trong app-config. Nếu publisher hoặc provider của môi trường khác AWS, thay bằng cấu hình tương ứng.

### 4.6. Chọn image tương thích và kiểm soát schema migration

Trước khi khởi động Backstage, xác nhận image digest tương ứng với database recovery point. Đặc biệt chú ý migration:

- Plugin có thể chạy migration khi backend khởi tạo.
- Backstage framework không tự bảo đảm mọi custom plugin có migration tương thích.
- Image mới có thể thay đổi schema mà image cũ không đọc được.
- Rollback image không tự rollback database schema hoặc dữ liệu đã được ghi bởi phiên bản mới.

Ưu tiên migration theo mô hình expand/contract: thêm schema tương thích trước, deploy code đọc/ghi tương thích, chuyển dữ liệu, rồi mới xóa schema cũ ở release sau. Nếu một migration không thể rollback an toàn, phải restore database về mốc tương thích hoặc triển khai forward fix đã được kiểm thử.

Khi phục hồi, khởi động một replica trong môi trường cô lập trước. Theo dõi migration log và xác nhận hoàn tất. Chỉ mở rộng replicas sau khi schema và plugin startup đã ổn định.

### 4.7. Triển khai Backstage bằng image digest

Ví dụ Deployment rút gọn:

```yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: backstage
  namespace: backstage
spec:
  replicas: 1
  selector:
    matchLabels:
      app: backstage
  template:
    metadata:
      labels:
        app: backstage
    spec:
      containers:
        - name: backend
          image: registry.example.com/platform/devops-backstage@sha256:IMAGE_DIGEST
          envFrom:
            - configMapRef:
                name: backstage-runtime
            - secretRef:
                name: backstage-runtime-secrets
          ports:
            - name: http
              containerPort: 7007
```

Manifest chỉ minh họa cách pin image digest và tham chiếu ConfigMap/Secret. Readiness/liveness probes, service account, resource requests/limits, security context và network policy phải theo cấu hình đã được kiểm thử của tổ chức.

Sau khi apply:

```bash
kubectl apply -f kubernetes/backstage-deployment.yaml
kubectl rollout status deployment/backstage -n backstage
kubectl get pods -n backstage -l app=backstage
kubectl logs deployment/backstage -n backstage --tail=200
```

Xác minh pod đã dùng đúng image digest, đọc được secret, kết nối database restore và truy cập được object storage/search provider.

### 4.8. Chuyển traffic và mở lại ghi dữ liệu

Khi replica thử nghiệm đã qua kiểm tra:

1. Thử đăng nhập bằng tài khoản test.
2. Kiểm tra Catalog entity và ownership.
3. Mở TechDocs của một số entity đại diện.
4. Kiểm tra Search và Scaffolder.
5. Kiểm tra plugin Runbooks/DevOps và external integration ở chế độ read-only hoặc test credential.
6. Xác nhận không có migration pending, lỗi database hoặc object storage permission.
7. Mở ingress/load balancer và tăng replicas theo cấu hình mục tiêu.
8. Cho phép lại scheduled task, CI webhook và write operation theo từng bước.
9. Theo dõi metrics, logs, traces và alert trong cửa sổ giám sát sau phục hồi.

Không mở lại mọi automation cùng lúc. Một job cũ có thể được retry sau outage; kiểm tra idempotency để tránh tạo resource hoặc notification trùng lặp.

## 5. Kubernetes rollback không phải database restore

Kubernetes Deployment giữ lịch sử ReplicaSet và hỗ trợ rollback Pod template:

```bash
kubectl rollout history deployment/backstage -n backstage
kubectl rollout undo deployment/backstage -n backstage
kubectl rollout status deployment/backstage -n backstage
```

Rollback giúp đưa image/config trong Pod template về revision trước. Nó không phục hồi PostgreSQL, object storage, secret manager, ConfigMap được quản lý độc lập hoặc trạng thái của hệ thống bên ngoài. Kubernetes ghi nhận Deployment revision khi Pod template thay đổi; scale replicas không tạo revision mới. [Kubernetes Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/)

Trước khi dùng rollout undo:

- Xác định lỗi chỉ nằm ở application image/Pod template hay đã làm hỏng dữ liệu.
- Kiểm tra database schema có tương thích với image cũ không.
- Kiểm tra ConfigMap/Secret đã đổi riêng ngoài Pod template chưa.
- Kiểm tra plugin migration hoặc background task đã ghi dữ liệu mới chưa.

Nếu database schema đã tiến lên và không tương thích với image cũ, rollback image có thể khiến backend crash hoặc đọc sai dữ liệu. Cần phục hồi database hoặc forward fix theo kế hoạch migration.

### 5.1. Phân biệt ba thao tác

| Thao tác | Phục hồi gì? | Không phục hồi gì? |
| --- | --- | --- |
| Rollback Deployment | Pod template, image và một số trường cấu hình trong template. | Database, bucket, secret và external service state. |
| Redeploy image đã biết tốt | Code/runtime đúng phiên bản. | Dữ liệu đã mất hoặc schema đã bị thay đổi. |
| Restore database/object storage | Dữ liệu tới một recovery point. | Image, app config, secret và plugin code. |

Một lần DR đầy đủ thường cần phối hợp cả ba, cùng với việc xác minh tính tương thích.

## 6. Xác minh sau phục hồi

Không kết luận phục hồi thành công chỉ vì Pod ở trạng thái Running. Phải kiểm tra dữ liệu, API, tích hợp và luồng công việc mà người dùng thực sự cần.

### 6.1. Kiểm tra hạ tầng và runtime

| Kiểm tra | Bằng chứng cần có |
| --- | --- |
| Image | Pod chạy đúng digest đã ghi trong recovery manifest. |
| Config | Config revision và secret versions khớp manifest. |
| Database | Connection ổn định, đúng database/role, migration hoàn tất. |
| Object storage | Backstage đọc được bucket/container và object mẫu. |
| Kubernetes | Deployment rollout hoàn tất, replicas ready, không có CrashLoopBackOff. |
| Network | Ingress, DNS, TLS và egress tới các dependency hoạt động. |
| Observability | Logs, metrics, traces và alert được gửi về hệ thống giám sát. |

### 6.2. Kiểm tra chức năng Backstage

Thực hiện theo thứ tự từ ít side effect tới nhiều side effect:

1. Mở portal qua URL production hoặc URL kiểm thử cô lập.
2. Đăng nhập bằng user test và xác minh identity resolver.
3. Gọi Catalog API với token test và kiểm tra một số entity đã biết.
4. Mở TechDocs của một số entity thuộc các team khác nhau.
5. Thực hiện Search query có kết quả dự kiến.
6. Kiểm tra Software Templates hiển thị và metadata ownership đúng.
7. Xem trạng thái Scaffolder task cũ và xác định task nào bị gián đoạn.
8. Kiểm tra Runbooks/DevOps plugins và các integration endpoint.
9. Trong staging, chạy một template thử nghiệm tới repository test để xác minh publish/register workflow.

Ví dụ kiểm tra Catalog API bằng token test:

```bash
curl --fail --silent --show-error \
  -H "Authorization: Bearer $BACKSTAGE_TEST_TOKEN" \
  "$BACKSTAGE_URL/api/catalog/entities?limit=1"
```

Không dùng write token production chỉ để smoke test. Với các chức năng tạo repository, mở pull request, chạy deployment hoặc gửi notification, chỉ thử trong staging bằng credential giới hạn.

### 6.3. Kiểm tra tính toàn vẹn dữ liệu

- So sánh số lượng database logic và schema với recovery manifest.
- Kiểm tra migration state và log của từng plugin.
- So sánh số lượng Catalog entities với baseline đã lưu.
- Kiểm tra một số entity cụ thể theo namespace/kind/name, owner và relation.
- Xác minh Scaffolder task đang chạy trước outage không bị đánh dấu thành công sai.
- Kiểm tra TechDocs assets và các trang có link tương đối.
- Kiểm tra Search index đã rebuild đủ các collator cần thiết.
- Kiểm tra custom plugin records, object count hoặc checksum theo nghiệp vụ.

Nếu Catalog entity thiếu nhưng repository nguồn còn, xác minh provider/location và chạy refresh/re-ingestion theo quy trình của Catalog. Không nhập lại dữ liệu bằng tay trước khi xác định nguyên nhân.

### 6.4. Kiểm tra scheduler và automation

Sau khi phục hồi database, một số scheduled task có thể chạy lại hoặc bị trễ. Trước khi mở scheduler và webhook:

- Xác định task nào đã chạy ở thời điểm backup và task nào còn pending.
- Kiểm tra task idempotent hoặc có checkpoint.
- Kiểm tra CI webhook không retry một operation đã hoàn tất.
- Kiểm tra Scaffolder task không tạo duplicate repository/resource.
- Kiểm tra notification/email/incident integration không phát lại side effect.
- Chỉ bật lại scheduler theo từng plugin sau khi xác minh state.

### 6.5. Theo dõi sau khi mở traffic

Trong cửa sổ giám sát sau phục hồi, theo dõi:

- HTTP 5xx, 401/403 và latency của API.
- Pod restarts, CPU/memory, readiness và event.
- Database connection pool, lock, query latency và replication lag.
- Catalog processing duration/error.
- Scaffolder task queue, task failure và task age.
- TechDocs storage error và publish/reader error.
- Search indexing lag và query error.
- External integration rate limit và authentication failure.

Giữ incident ở trạng thái monitoring cho tới khi các chỉ số ổn định qua khoảng thời gian đã định nghĩa. Ghi lại RPO/RTO thực tế, dữ liệu bị mất và các thao tác thủ công đã thực hiện.

## 7. Kiểm thử backup và diễn tập DR

### 7.1. Backup job phải có kiểm chứng

Mỗi lần backup nên tạo metadata gồm:

- Backup ID, timestamp và time zone.
- Database/server version và danh sách database.
- Backup type: logical, physical, snapshot hoặc PITR checkpoint.
- Object storage snapshot/version marker.
- Image digest/config revision liên quan.
- Checksum, kích thước và vị trí lưu.
- Kết quả upload, encryption và retention.
- Owner và trạng thái kiểm tra gần nhất.

Alert khi backup thất bại, WAL archive bị gián đoạn, dung lượng backup tăng bất thường, retention sắp hết hoặc checksum không khớp.

### 7.2. Kiểm tra restore định kỳ

Một quy trình backup đáng tin cậy phải có restore test:

1. Chọn backup ngẫu nhiên theo lịch.
2. Khôi phục vào database và object storage cô lập.
3. Deploy image/config tương ứng.
4. Chạy migration và smoke test.
5. So sánh dữ liệu mẫu với baseline.
6. Đo thời gian restore, warm-up và kiểm thử chức năng.
7. Xóa môi trường lab theo quy trình sau khi thu thập evidence.
8. Ghi nhận lỗi và action item.

Tần suất restore test cần dựa trên RPO/RTO và mức độ thay đổi hệ thống. Production backup chưa từng restore thử không nên được xem là đã xác minh.

### 7.3. Kịch bản diễn tập

| Kịch bản | Mục tiêu kiểm tra | Kết quả mong đợi |
| --- | --- | --- |
| Database bị xóa nhầm | Logical restore hoặc PITR. | Database phục hồi đúng target time và plugin truy cập được. |
| Migration gây lỗi | Chọn image/schema tương thích. | Không rollback image mù quáng; có kế hoạch DB restore hoặc forward fix. |
| Region production mất | Registry, database backup, object storage và secrets ở vùng dự phòng. | Dựng portal ở vùng mới trong RTO. |
| TechDocs bucket bị xóa | Object versioning/replication hoặc rebuild từ CI. | Trang docs và assets được khôi phục. |
| Container registry unavailable | Image replication/retention. | Image digest đã duyệt vẫn tải được từ registry dự phòng. |
| Secret manager không truy cập được | Recovery key, replica và quyền break-glass. | Khôi phục secret có audit mà không đưa giá trị vào ticket/chat. |

### 7.4. Vai trò trong buổi diễn tập

| Vai trò | Trách nhiệm |
| --- | --- |
| Incident commander | Kích hoạt DR, điều phối quyết định và thông tin. |
| Database owner | Chọn backup/PITR target, restore và xác minh database. |
| Platform operator | Khôi phục cluster, namespace, deployment, ingress và image. |
| Security/secret owner | Cấp quyền break-glass và phục hồi secret an toàn. |
| Backstage service owner | Kiểm tra plugin, Catalog, Scaffolder, TechDocs và Search. |
| Scribe | Ghi timeline, RPO/RTO thực tế, evidence và action item. |

### 7.5. Chỉ số đánh giá

- Time to detect: thời gian từ sự cố tới khi được phát hiện.
- Time to declare: thời gian từ phát hiện tới quyết định kích hoạt DR.
- Time to restore database: thời gian phục hồi database tới target.
- Time to restore application: thời gian image/config được deploy và ready.
- Time to validate: thời gian hoàn tất smoke test và data validation.
- Actual RPO: chênh lệch giữa sự cố và recovery point cuối cùng.
- Actual RTO: thời gian tới khi dịch vụ đạt mức hoạt động đã định nghĩa.
- Data integrity: tỷ lệ kiểm tra entity/plugin record/object thành công.

Không chỉ đo tới lúc Pod Ready. RTO nên kết thúc khi người dùng có thể thực hiện các luồng công việc đã thống nhất và dữ liệu được xác minh.

## 8. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
| --- | --- | --- |
| Backend không khởi động sau restore | Database endpoint, role, extension hoặc secret sai. | Kiểm tra config revision, connection và database logs. |
| Một số plugin báo thiếu table/column | Migration chưa chạy, sai database logic hoặc image không tương thích. | Kiểm tra plugin database mapping và migration log. |
| Image cũ crash sau khi DB đã restore | Schema đã tiến lên bởi release mới. | Chọn image tương thích với schema hoặc restore DB về mốc phù hợp. |
| Catalog entity thiếu | Database target time cũ hoặc entity provider/location chưa hoạt động. | Kiểm tra nguồn Git/provider và refresh theo quy trình. |
| Scaffolder task ở trạng thái lạ | Restore snapshot giữa lúc task đang chạy. | Đối chiếu task history, external side effect và xử lý thủ công có kiểm soát. |
| TechDocs trang mở nhưng thiếu asset | Bucket restore chưa đủ object/version hoặc prefix sai. | Kiểm tra bucketRootPath, entity path, object count và quyền GetObject. |
| TechDocs backend báo AccessDenied | Workload identity/secret chưa được khôi phục hoặc IAM thiếu quyền. | Cấp quyền đọc/ghi tối thiểu và xác minh encryption key. |
| Search không có kết quả | Index chưa được rebuild hoặc search backend chưa sẵn sàng. | Kiểm tra collators, scheduler và rebuild index. |
| Login lỗi sau DR | OAuth callback/public URL/secret khác môi trường. | Khôi phục đúng auth config, secret version và callback URL. |
| Pod Ready nhưng API trả 5xx | Dependency chưa sẵn sàng hoặc migration/plugin startup lỗi. | Kiểm tra logs, DB, object storage, search và plugin routes. |
| Restore mất quá nhiều thời gian | Backup quá lớn, thiếu WAL, network hoặc object count lớn. | Đo riêng database, object storage và image pull; tối ưu RTO. |
| PITR không tới được target time | WAL archive bị thiếu hoặc target nằm ngoài retention. | Chọn target hợp lệ gần nhất và ghi nhận actual RPO. |
| pg_restore lỗi ownership/extension | Role/extension đích chưa được chuẩn bị. | Tạo role, extension và mapping trước khi restore. |
| Deployment rollback xong vẫn lỗi | Chỉ Pod template được rollback; ConfigMap/DB vẫn mới. | Đối chiếu config và schema; phục hồi đồng bộ các thành phần. |
| Replica mới ghi vào DB trong lúc restore | Ingress/worker chưa được cô lập. | Scale down hoặc chặn traffic và xác minh không còn writer. |

## 9. Bài thực hành: phục hồi DEVOPS_BACKSTAGE trong môi trường staging

### Đề bài

Giả lập DEVOPS_BACKSTAGE bị lỗi sau một bản phát hành. Nhóm có:

- Một image digest đã được kiểm thử trước đó.
- Một config revision đã lưu trong Git.
- Một logical PostgreSQL backup.
- Một bản backup/version marker của TechDocs bucket.
- Secret test trong secret manager.

Hãy phục hồi portal vào namespace staging cô lập và chứng minh các chức năng cốt lõi hoạt động.

### Bước 1. Chuẩn bị recovery manifest

- Ghi release ID, source commit và image digest.
- Ghi config revision và secret references.
- Ghi database backup ID, PostgreSQL version và database list.
- Ghi TechDocs bucket/version marker.
- Chọn recovery target và RPO/RTO của bài lab.

### Bước 2. Khôi phục database

- Tạo PostgreSQL database mới trong staging.
- Chuẩn bị role, grants và extension.
- Restore logical dump bằng pg_restore.
- Kiểm tra schema, migration tables và database access.

### Bước 3. Khôi phục TechDocs và config

- Restore bucket/prefix hoặc copy object versions vào bucket test.
- Kiểm tra index.html và assets của entity test.
- Deploy ConfigMap và Secret test.
- Xác minh config trỏ tới database/bucket staging.

### Bước 4. Deploy image đã biết tốt

- Dùng image digest trong recovery manifest.
- Deploy một replica trước.
- Theo dõi startup và plugin migrations.
- Xác minh đúng image, config và database endpoint.

### Bước 5. Kiểm tra chức năng

- Đăng nhập bằng user test.
- Kiểm tra Catalog entity, owner và relation.
- Mở TechDocs.
- Thực hiện Search query.
- Kiểm tra Software Templates và Scaffolder task history.
- Kiểm tra Runbooks plugin bằng credential test.

### Bước 6. Diễn tập chuyển traffic

- Chạy smoke test và data validation.
- Xác minh không còn writer ở môi trường cũ.
- Mở ingress staging.
- Tăng replicas lên cấu hình mục tiêu.
- Theo dõi logs, metrics và lỗi tích hợp.
- Ghi RPO/RTO thực tế và action item.

### Tiêu chí hoàn thành

- [ ] Recovery manifest xác định image digest, config revision và backup IDs.
- [ ] Image có thể pull từ registry và đúng digest.
- [ ] PostgreSQL restore thành công và role/extension đầy đủ.
- [ ] Schema tương thích với image đã chọn.
- [ ] TechDocs bucket/prefix có thể đọc được.
- [ ] Secrets được nạp từ secret manager, không nằm trong Git/log.
- [ ] Catalog, Scaffolder, TechDocs, Search và Runbooks smoke test đạt.
- [ ] Không có automation trùng lặp sau khi mở scheduler/webhook.
- [ ] Actual RPO/RTO được ghi lại.
- [ ] Restore test có evidence và action owner.

### Câu hỏi tự kiểm tra

**1. Vì sao chỉ khôi phục Docker image chưa đủ?**

Image chứa code/runtime nhưng không chứa PostgreSQL data, secrets, object storage và external service state.

**2. Khi nào dùng pg_dump và khi nào dùng PITR?**

pg_dump phù hợp với logical backup/transfer và restore theo thời điểm dump. PITR dùng base backup và WAL để phục hồi cluster tới một target time.

**3. Vì sao phải backup WAL liên tục?**

PITR cần chuỗi WAL đầy đủ từ base backup tới target time; thiếu WAL sẽ không replay được tới mốc mong muốn.

**4. Vì sao cần ghép database backup với TechDocs object version?**

Hai hệ thống lưu state độc lập. Chọn mốc không tương thích có thể khiến Catalog và tài liệu được publish lệch nhau.

**5. Backstage có tự quản lý mọi schema migration không?**

Không. Plugin hoặc module chịu trách nhiệm migration của mình; cần kiểm tra migration state khi restore.

**6. Kubernetes rollout undo có phục hồi database không?**

Không. Nó rollback Pod template; database, object storage và external state cần quy trình restore riêng.

**7. Vì sao nên restore vào môi trường cô lập?**

Để xác minh backup, schema, secret và tích hợp trước khi ghi đè production hoặc mở traffic.

**8. Khi nào Search index cần backup?**

Khi rebuild từ nguồn chậm hơn RTO. Nếu rebuild nhanh và dữ liệu là derived state, có thể tạo lại thay vì backup riêng.

**9. Điều gì cần kiểm tra trước khi bật lại scheduled tasks?**

Task pending/running, idempotency, checkpoint và external side effect để tránh xử lý trùng sau outage.

**10. RTO nên kết thúc khi nào?**

Khi các luồng công việc đã định nghĩa hoạt động và dữ liệu được xác minh, không chỉ khi Kubernetes báo Pod Ready.

## Tài liệu tham khảo

- [Backstage — Deploying to production](https://backstage.io/docs/next/golden-path/deployment/): image, PostgreSQL, authentication, deployment, observability và scaling.
- [Backstage — Deploying with Kubernetes](https://backstage.io/docs/deployment/k8s/): Deployment, Secret, Service và image rollout.
- [Backstage — Scaling your deployment](https://backstage.io/docs/golden-path/deployment/scaling/): replicas dùng chung external database, cache và search services.
- [Backstage — Database Service](https://backstage.io/docs/next/backend-system/core-services/database/): database per plugin, Knex client và migration example.
- [Backstage — TechDocs Architecture](https://backstage.io/docs/features/techdocs/architecture/): generated docs, external storage và recommended deployment.
- [Backstage — TechDocs CI/CD](https://backstage.io/docs/features/techdocs/configuring-ci-cd/): generate/publish docs từ pipeline.
- [Backstage — The Life of an Entity](https://backstage.io/docs/features/software-catalog/life-of-an-entity/): authoritative source, entity ingestion và Catalog database.
- [PostgreSQL — SQL Dump](https://www.postgresql.org/docs/current/backup-dump.htm): logical backup và restore.
- [PostgreSQL — pg_restore](https://www.postgresql.org/docs/current/app-pgrestore.html): restore archive, options và warning về source trust.
- [PostgreSQL — Continuous Archiving and PITR](https://www.postgresql.org/docs/current/continuous-archiving.html): base backup, WAL archiving và point-in-time recovery.
- [Kubernetes — Deployments](https://kubernetes.io/docs/concepts/workloads/controllers/deployment/): rollout history và rollback Pod template.

## Kết luận

Phục hồi DEVOPS_BACKSTAGE cần ghép image digest, cấu hình, secret references, PostgreSQL data và object storage theo một recovery manifest. PostgreSQL logical dump phù hợp với restore theo snapshot; base backup cùng WAL hỗ trợ PITR khi cần RPO thấp. TechDocs có thể nằm trong external object storage, còn Catalog entity thường có nguồn gốc từ repository và Search index có thể rebuild. Trước khi mở traffic, cần xác minh schema migration tương thích với image, kiểm tra các chức năng portal và kiểm soát scheduler/webhook để tránh side effect trùng lặp. Kubernetes rollback chỉ quay lại Pod template; nó không thay thế việc phục hồi database và các dữ liệu bên ngoài.
