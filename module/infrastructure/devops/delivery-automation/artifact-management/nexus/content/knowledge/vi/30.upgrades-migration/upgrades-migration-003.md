# Phân biệt nâng cấp ứng dụng với chuyển đổi cơ sở dữ liệu

> **Chương:** Nâng cấp và di chuyển
> **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS
> **Phạm vi:** Lập kế hoạch nâng cấp Sonatype Nexus Repository và phân biệt thay đổi phiên bản ứng dụng với chuyển đổi database engine. Bài tập trung vào upgrade path, H2/OrientDB/PostgreSQL, Java runtime, migrator, backup, compatibility gates và post-upgrade validation.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:
1. Phân biệt application upgrade, database engine migration và platform/runtime migration.
2. Xác định database hiện tại và version thresholds ảnh hưởng upgrade path.
3. Lập decision matrix cho H2, PostgreSQL và legacy OrientDB.
4. Hiểu vì sao nâng cấp Nexus không tự động đồng nghĩa chuyển database.
5. Chọn đúng Database Migrator hoặc Instance Migrator theo mục tiêu.
6. Chuẩn bị backup, capacity, Java, PostgreSQL permissions và compatibility checks.
7. Thực hiện từng giai đoạn upgrade/migration, giữ khả năng rollback bằng restore.
8. Chạy post-upgrade tasks, xác minh repository, metadata, search, blob và client workflows.
9. Nhận diện migration issues theo phiên bản, gồm điều kiện dừng khi có OCI repositories.

**Nguyên tắc:** nâng cấp ứng dụng thay đổi binary, runtime và schema/configuration của Nexus; chuyển database thay đổi nơi và cách lưu metadata. Hai công việc có thể liên quan nhưng không thể hoán đổi cho nhau. Luôn xác định hiện trạng và chọn đường đi được Sonatype hỗ trợ trước khi thay đổi production.

## 2. Ba loại thay đổi khác nhau

| Loại thay đổi | Thay đổi chính | Ví dụ | Có cần migrator database? |
| --- | --- | --- | --- |
| Application upgrade | Nexus application version/build, schema/configuration tương thích, task/index behavior | 3.84 lên 3.85 | Không mặc định; làm theo upgrade guide |
| Database migration | Chuyển metadata từ engine này sang engine khác | H2 sang PostgreSQL | Có, dùng công cụ/đường dẫn được hỗ trợ |
| Runtime/platform migration | Java, OS, container, storage, hostname hoặc cloud deployment | Bundled Java 21, chuyển host/storage | Không mặc định; có thể kết hợp với application upgrade |

Ví dụ: nâng Nexus PostgreSQL-backed từ một release được hỗ trợ lên release mới là application upgrade. Chuyển cùng instance H2-backed sang PostgreSQL là database migration. Thay host/container và giữ nguyên database engine là platform migration.

### 2.1. Vì sao không gộp hai việc?

Application upgrade thường cập nhật application code và có thể thay schema/index/configuration. Database migration chuyển nội dung database và có thể tạo ra các tác vụ rebuild/index sau chuyển đổi. Nếu thực hiện đồng thời mà không có từng checkpoint, lỗi khó khoanh vùng và recovery khó xác định nguồn.

Trừ khi tài liệu upgrade path chỉ định rõ một chuỗi kết hợp, hãy hoàn thành từng giai đoạn, xác minh, ghi lại backup point rồi mới chuyển giai đoạn tiếp theo.

### 2.2. Không có downgrade tại chỗ

Sonatype cảnh báo downgrade Nexus Repository version không được hỗ trợ. Nếu upgrade thất bại, khôi phục instance từ backup tương ứng thay vì cài binary cũ lên data directory đã bị phiên bản mới thay đổi.

## 3. Kiểm kê hiện trạng trước khi chọn đường đi

Trước khi lập lệnh, ghi đầy đủ:

| Hạng mục | Cần xác định |
| --- | --- |
| Nexus | Exact version/build, edition/license, deployment model |
| Database | H2, PostgreSQL hay legacy OrientDB; DB version/schema |
| Java | Runtime thực sự của process, bundled hay external, major version |
| Data directory | `$data-dir`, database path, config, keystore, node ID |
| Blob stores | File/shared/S3/object storage, locations, group topology |
| Repository formats | Maven, npm, Docker, OCI, Helm, Yum, APT, PyPI... |
| Plugins | Built-in/third-party, version, PostgreSQL compatibility |
| Integrations | LDAP/SSO, IQ/Lifecycle/Firewall, CI, reverse proxy |
| Capacity | Database size, blob size, free disk, RAM, migration temp space |
| Availability | HA topology, maintenance window, RPO/RTO, consumers |

Không suy database từ thư mục hoặc từ version. Kiểm tra cấu hình runtime, startup logs và database connection đang hoạt động.

### 3.1. Database topology

**H2:** embedded database trong data directory. Một số Nexus release cũ dùng H2 1.x; từ 3.70.0 trở đi yêu cầu H2 2.x và có quy trình export/import đặc biệt cho instance cũ.

**PostgreSQL:** external database. Backup, permissions, PostgreSQL version, modules và network do DBA/provider quản lý cùng Nexus configuration.

**OrientDB:** legacy embedded database. Nexus 3.70.x là release line cuối hỗ trợ OrientDB; từ 3.71.0 trở đi không còn hỗ trợ.

### 3.2. Kiểm tra PostgreSQL compatibility

Trước upgrade hoặc migration PostgreSQL, xác nhận:

- PostgreSQL major version nằm trong matrix hỗ trợ;
- Nexus database user là owner của database theo System Requirements;
- `pg_trgm` đã được cài và khả dụng;
- Schema, `search_path`, `CREATE`/`USAGE` privileges đúng;
- Encoding/locale đáp ứng requirements;
- Connection pool, TLS, DNS/firewall và backup/PITR hoạt động;
- Disk capacity đủ cho schema migration, index rebuild và vacuum.

Thiếu `pg_trgm` có thể làm upgrade lỗi khi database chạy operation cần trigram. Không đợi đến maintenance window mới kiểm tra.

## 4. Các ngưỡng version cần đưa vào upgrade plan

Ma trận dưới đây là bản tóm tắt các ngưỡng được Sonatype công bố. Trước khi chạy production, đối chiếu trang Upgrade Paths và release notes mới nhất cho đúng source/target version.

| Ngưỡng | Điều kiện cần xử lý |
| --- | --- |
| Từ 3.41.0 | Một số PyPI repositories cần rebuild/delete index task theo hướng dẫn release |
| Từ 3.48.0 | Rebuild metadata cho từng APT, Helm và Yum repository theo task được chỉ định |
| 3.69.0 | Bước trung gian quan trọng để export H2 1.x database trước khi chuyển sang H2 2.x |
| 3.70.0 trở lên | H2 2.x; import database nâng cấp chỉ được hỗ trợ trong range 3.70.0–3.87.1 |
| 3.71.0 trở lên | Không hỗ trợ OrientDB, Java 8 hoặc Java 11 |
| 3.78.0 trở lên | Jetty rewrite module bị loại bỏ; kiểm tra custom Jetty config/reverse proxy |
| 3.85.0 trở lên | Chạy thủ công `Repair - Rebuild repository search` sau upgrade; kết quả search có thể chưa đầy đủ trước khi task hoàn tất |
| 3.87.0 trở lên | Official package/image có bundled Java 21; truststore mặc định cũ không tự dùng lại |

Ngưỡng không có nghĩa mọi instance phải chạy mọi task. Xác định source format/database/version và đọc đúng procedure gắn với ngưỡng upgrade mà đường đi thực sự vượt qua.

## 5. Quyết định application upgrade hay database migration

### 5.1. Decision matrix

| Hiện trạng và mục tiêu | Hướng đi | Điểm cần lưu ý |
| --- | --- | --- |
| PostgreSQL-backed, chỉ muốn lên Nexus version mới | Application upgrade | Backup PostgreSQL/PITR và blob; kiểm tra PostgreSQL requirements, release notes |
| H2 2.x, chỉ muốn lên Nexus version mới | Application upgrade | Backup H2 + blob; theo upgrade path H2 |
| H2 1.x từ release cũ, muốn lên bản mới | H2 export/import bắt buộc theo intermediate path | Có thể phải đi qua 3.69.0 và hoàn tất import trong supported window |
| OrientDB, muốn lên 3.71+ | Database migration bắt buộc trước | 3.70.x cuối cùng hỗ trợ OrientDB; chọn Database/Instance Migrator |
| H2, muốn chuyển sang PostgreSQL | Database migration | Database Migrator, shutdown, PostgreSQL schema/permissions, post-migration tasks |
| PostgreSQL, muốn đổi Nexus host/container | Platform migration | Giữ database/blob/config tương ứng; không nhất thiết đổi DB engine |
| Self-hosted OrientDB muốn chuyển Sonatype Cloud | Instance migration | Dùng Instance Migrator khi source/target versions đáp ứng |

### 5.2. Database Migrator và Instance Migrator

| Công cụ | Dùng cho | Tình huống điển hình |
| --- | --- | --- |
| Database Migrator | Chuyển database engine của deployment self-hosted | H2 ↔ PostgreSQL; OrientDB → H2/PostgreSQL theo procedure tương ứng |
| Instance Migrator | Chuyển toàn instance hoặc deployment destination theo các workflow Sonatype hỗ trợ | OrientDB self-hosted sang self-hosted target 3.90.2+ hoặc Sonatype Cloud |

Không chọn công cụ chỉ theo tên. Dùng trang What to Choose, version tương ứng và workflow source/target cụ thể. Migration database thông thường không đồng nghĩa chuyển instance lên cloud.

### 5.3. Điều kiện dừng: OCI repositories và Database Migrator

**Cảnh báo theo tài liệu Sonatype hiện hành:** Database Migrator có known issue ảnh hưởng OCI repositories khi chuyển database H2 ↔ PostgreSQL trên các bản Nexus **3.94.0–3.98.0**. OCI-related tables có thể không được chuyển đúng, gây pull trả HTTP 500 trên hosted/proxy/group và có thể làm thiếu hoặc hỏng dữ liệu database đích. Tài liệu hiện ghi chưa có workaround; database nguồn không bị ảnh hưởng.

Nếu instance có OCI repositories và source/migration version nằm trong affected range:

1. Không chạy Database Migrator theo quy trình thông thường.
2. Giữ source instance và backup độc lập.
3. Xác nhận affected scope/version với Sonatype Support.
4. Chờ hướng dẫn hoặc bản sửa chính thức trước khi lập lại kế hoạch migration.
5. Không tự sửa OCI tables bằng SQL hoặc tiếp tục cutover để “thử xem”.

Điều kiện dừng này phải được xem xét lại theo advisory/release notes tại ngày migration vì phạm vi ảnh hưởng có thể thay đổi.

## 6. OrientDB: đường di chuyển bắt buộc

### 6.1. Ranh giới 3.70.x

Nexus Repository 3.70.x là release line cuối hỗ trợ OrientDB. Không nâng thẳng instance OrientDB lên 3.71.0+; phải chuyển khỏi OrientDB trước.

Sonatype hướng dẫn:

1. Upgrade instance OrientDB tới Nexus 3.70.5.
2. Giữ Java 8/11 trong bước OrientDB migration vì OrientDB không hỗ trợ Java 17+.
3. Chọn Database Migrator hoặc Instance Migrator theo mục tiêu.
4. Sau migration sang H2/PostgreSQL, chuyển Java sang runtime được hỗ trợ.
5. Tiếp tục application upgrade theo supported path.

### 6.2. Pro và Community

Điều kiện license có thể làm thay đổi thứ tự:

- Nexus Repository Pro có thể migrate trực tiếp OrientDB sang PostgreSQL theo procedure được hỗ trợ.
- Community Edition cần chuyển OrientDB sang H2 trước; migration Community sang PostgreSQL chỉ có từ release sau 3.77.0 theo tài liệu Sonatype.
- Sonatype khuyến nghị PostgreSQL cho production deployments.

Xác minh entitlement và version trước khi chọn target. Không dùng đường dẫn Pro cho Community khi chưa có quyền/feature tương ứng.

### 6.3. Database Migrator từ OrientDB

Database migration từ OrientDB yêu cầu source chạy latest 3.70.x và dùng migrator tương ứng. Các yêu cầu được Sonatype công bố bao gồm:

- OpenJDK; Oracle JDK không được hỗ trợ cho migrator;
- Java 8 hoặc 11 khi đọc OrientDB;
- Ít nhất 16 GB RAM khả dụng;
- Dung lượng disk cho database backup và extracted/temp data, tài liệu nêu khoảng 3 lần kích thước database directory (tối thiểu 10 GB);
- Nexus dừng trong migration;
- Backup/export files đúng loại và cùng version procedure.

Đây là thao tác offline và có thể kéo dài theo kích thước database. Tính capacity trên cả source, temp directory và target PostgreSQL/H2.

## 7. H2: phân biệt H2 1.x với H2 2.x

### 7.1. H2 1.x trước 3.70

H2 1.x từ các release cũ không tương thích trực tiếp với schema/runtime H2 2.x được yêu cầu từ Nexus 3.70.0.

Đường đi được Sonatype mô tả cho instance H2 cũ:

1. Upgrade tới Nexus 3.69.0.
2. Chạy task `Admin - Export SQL database to script` để tạo export.
3. Xác minh file export tồn tại và backup đầy đủ database/blob/config.
4. Upgrade tới release trong range import được hỗ trợ 3.70.0–3.87.1.
5. Hoàn tất import H2 2.x trước khi nâng vượt 3.87.1.
6. Khởi động và xác minh dữ liệu/task/index.
7. Chỉ sau khi import hoàn tất mới tiếp tục application upgrade.

Trang upgrade hiện hành ghi import upgraded H2 database chỉ hỗ trợ trong Nexus 3.70.0–3.87.1. Không để export file cũ rồi upgrade thẳng vượt range này.

### 7.2. H2 2.x hiện tại

Nếu instance đã dùng H2 2.x, application upgrade đi theo H2 path thông thường. Không chạy Database Migrator chỉ vì nâng Nexus version.

### 7.3. Khi chuyển H2 sang PostgreSQL

Đây là database migration riêng:

1. Backup H2 bằng `Admin - Backup H2 Database` task.
2. Chuẩn bị PostgreSQL server/database/schema/user permissions.
3. Kiểm tra migrator version phù hợp Nexus release.
4. Dừng Nexus.
5. Chạy Database Migrator với `migration_type=h2_to_postgres` theo tài liệu.
6. Reclaim obsolete tuples trong PostgreSQL theo hướng dẫn migrator/DBA (ví dụ VACUUM FULL khi được chỉ định).
7. Cấu hình Nexus dùng PostgreSQL sau migration.
8. Start Nexus và đợi post-migration tasks hoàn thành.
9. Chỉ tiếp tục Nexus application upgrade sau khi migration/post-migration validation đạt.

Không copy command có password literal vào shell history. Dùng secret management và bảo vệ DB URL. Không start Nexus với PostgreSQL config trước khi migrator hoàn tất.

## 8. PostgreSQL-backed instance: application upgrade

Nếu chỉ nâng cấp ứng dụng và giữ PostgreSQL:

1. Kiểm tra PostgreSQL version/`pg_trgm`/owner permissions.
2. Backup database hoặc xác minh PITR được cấu hình và restore point kiểm thử được.
3. Backup corresponding blob stores và required file-system data.
4. Kiểm tra free disk cho database/index/config migration.
5. Review release notes, Java runtime và custom configuration.
6. Stop Nexus hoàn toàn.
7. Cài binary/image target theo supported upgrade procedure.
8. Giữ `$data-dir` đúng, cập nhật service/script/image config.
9. Start Nexus và theo dõi startup/database/schema tasks.
10. Chạy post-upgrade tasks theo version path.
11. Xác minh component/asset/search và client workflows.

Sonatype yêu cầu có PostgreSQL database backup hoặc PITR được cấu hình và xác minh trước upgrade. Data directory có thể được cập nhật với các thay đổi configuration/indexing; downgrade không được hỗ trợ.

## 9. Java runtime và custom configuration

### 9.1. Java 8/11 sang Java 17/21

Đường đi lịch sử:

- Nexus 3.71+ không hỗ trợ Java 8/11.
- Các bước migration OrientDB phải hoàn tất trước khi dùng Java 17+.
- Nexus 3.87+ official installers/images bao gồm Java 21.

Với 3.87+, external Java override như `APP_JAVA_HOME` hoặc `INSTALL4J_JAVA_HOME_OVERRIDE` có thể khiến instance không dùng bundled runtime. Kiểm tra process runtime thay vì chỉ xem host đã cài Java nào.

### 9.2. Truststore thay đổi ở 3.87

Default Java truststore từ previous installation không được tự tái sử dụng khi sang bundled Java 21. Nếu Nexus tin internal CA cho proxy repositories, LDAP hoặc SAML, phải cấu hình lại certificate cho runtime mới hoặc đưa vào truststore/keystore theo hướng dẫn chính thức.

Smoke test sau upgrade:

- Proxy repository fetch upstream HTTPS;
- LDAP/LDAPS hoặc SSO login;
- IQ/Lifecycle/Firewall connection;
- Reverse proxy TLS và outbound proxy;
- SMTP hoặc webhook TLS nếu sử dụng.

### 9.3. Custom Jetty configuration

Nexus 3.78+ loại bỏ Jetty rewrite module. Nếu instance có custom Jetty config/rewrites không được hỗ trợ chính thức, kiểm tra và thay thế bằng reverse proxy/ingress rules được support trước upgrade.

Không sao chép nguyên thư mục `etc/jetty` từ bản cũ sang bản mới mà không review từng file.

### 9.4. Custom JVM options

Đối chiếu file `nexus.vmoptions`/container environment với bản mới. Giữ lại option còn cần và được hỗ trợ; không copy flags Java 8 sang Java 21 một cách máy móc. Kiểm tra Docker 3.78+ dùng `INSTALL4J_ADD_VM_PARAMS` thay vì giả định sửa file trong image có hiệu lực.

## 10. Chuẩn bị upgrade runbook

### 10.1. Pre-upgrade checklist

- [ ] Nexus source version/build, edition và database đã xác nhận.
- [ ] Target version và supported upgrade path được xác nhận.
- [ ] Các version thresholds (3.69, 3.70, 3.71, 3.78, 3.85, 3.87) được đánh giá.
- [ ] OCI repositories được kiểm tra trước khi Database Migrator H2↔PostgreSQL.
- [ ] Backup PostgreSQL/H2/OrientDB phù hợp procedure.
- [ ] Corresponding blob stores có backup/snapshot.
- [ ] `$data-dir/etc`, node ID, keys/secrets, license/config được bảo toàn.
- [ ] PostgreSQL `pg_trgm`, owner, schema và disk capacity đã kiểm tra.
- [ ] Java runtime và external overrides được kiểm kê.
- [ ] Custom Jetty/VM options/plugins/integrations được review.
- [ ] Disk/RAM/temp space đủ cho export, import và index rebuild.
- [ ] Maintenance window, consumer notification và rollback owner được xác nhận.
- [ ] Restore test hoặc recovery plan được chứng minh.

### 10.2. Freeze và backup

Trước khi dừng:

1. Thông báo developer/CI/CD/deploy teams.
2. Tạm dừng publish, cleanup và các task có side effect.
3. Ghi component counts, repository list và storage metrics baseline.
4. Backup DB và blob stores ở recovery points phù hợp.
5. Backup config, node ID, secrets/key material và deployment manifests.
6. Xác minh checksum/backup completion.
7. Ghi chính xác Nexus version/Java/database trước maintenance.

### 10.3. Stop, install và start

1. Dừng Nexus bằng service/orchestrator đúng cách.
2. Xác nhận process đã dừng.
3. Cập nhật application binaries/image theo procedure.
4. Giữ data directory và storage mappings chính xác.
5. Áp dụng runtime/JVM/Java truststore changes cần thiết.
6. Cập nhật system service/entrypoint nếu cần.
7. Start một instance/leader theo topology hỗ trợ.
8. Theo dõi `nexus.log`, `jvm.log`, task logs và database logs.

Không start nhiều instance dùng chung data directory/blob store/database ngoài topology HA được hỗ trợ.

## 11. Post-upgrade tasks bắt buộc theo ngưỡng

Không phải mỗi upgrade chạy mọi task dưới đây; chỉ chạy task gắn với source/target threshold, format và release notes của instance.

| Điều kiện | Task/việc phải làm |
| --- | --- |
| Sau upgrade qua 3.41.0 với PyPI repositories cũ | Thực hiện PyPI index task theo procedure version |
| Upgrade lên 3.48.0+ với APT/Helm/Yum | Rebuild metadata cho từng repository format tương ứng |
| Upgrade lên 3.85.0+ | Manually run `Repair - Rebuild repository search` |
| Database migration | Chờ repository browse/search rebuild và các migration tasks hoàn tất |
| Helm repositories sau DB migration | Chạy `Rebuild Helm metadata` nếu procedure yêu cầu |

### 11.1. Đặc biệt với 3.85+ search

Sonatype Upgrade Paths nêu repository search results có thể incomplete hoặc incorrect cho tới khi `Repair - Rebuild repository search` hoàn tất. Không kết luận upgrade hỏng chỉ từ search trong lúc task đang chạy; đồng thời không mở rộng production traffic như bình thường nếu quy trình release yêu cầu đợi task hoàn tất.

### 11.2. Không restart giữa post-migration tasks

Database migration có thể kích hoạt rebuild browse/search và component normalization/metrics migration. Tài liệu Sonatype cảnh báo không restart instance trong lúc các post-migration tasks đang chạy vì có thể làm hỏng browse/search index.

Theo dõi task state và log đến khi hoàn thành; lập đủ thời gian maintenance.

## 12. Validation sau upgrade hoặc migration

### 12.1. Application/runtime

- Nexus version/build đúng target;
- Java runtime đúng matrix, không còn external override ngoài ý muốn;
- Database connection và schema hợp lệ;
- License/edition features hoạt động;
- Service, reverse proxy, TLS và trusted certificates hợp lệ;
- JVM memory/runtime flags và startup logs không có errors.

### 12.2. Repository và artifact

- Repository list, type, format và blob store mapping đúng;
- Hosted component sample có metadata và binary đọc được;
- Proxy cache hit hoạt động;
- Proxy cache miss fetch được upstream;
- Group resolve đúng member;
- Maven resolve/deploy, npm install/publish và Docker pull/push test theo quyền;
- Checksum/digest sample khớp baseline;
- Search/browse task hoàn tất;
- APT/Helm/Yum/PyPI metadata rebuild theo yêu cầu.

### 12.3. Security và integrations

- User/role/privilege và anonymous access đúng;
- LDAP/SSO login hoạt động;
- TLS truststore/outbound proxy fetch hoạt động;
- IQ/Lifecycle/Firewall integration kết nối;
- CI service identities vẫn có quyền đúng scope;
- Webhooks/SMTP/monitoring/backup tasks không bị mất cấu hình.

### 12.4. Performance và operational readiness

- JVM heap/direct/RSS phù hợp;
- PostgreSQL query/index health và connection pool ổn;
- Blob store read/write latency và storage metrics ổn;
- Request error rate/latency không tăng bất thường;
- Task scheduler không bị pause/duplicate;
- Backup job tiếp tục hoạt động và restore point mới tạo được.

## 13. Rollback và recovery

### 13.1. Khi nào rollback?

Rollback/restore khi:

- Nexus không start được hoặc schema migration thất bại;
- Repository metadata/blob không khớp;
- Artifact quan trọng không tải được;
- Security/identity/integration bị phá vỡ;
- Search/browse hoặc post-migration task không thể phục hồi theo runbook;
- Performance hoặc storage corruption vượt điều kiện chấp nhận.

### 13.2. Rollback không phải downgrade binary

Không cài lại Nexus cũ rồi trỏ vào data directory đã bị bản mới cập nhật. Thay vào đó:

1. Stop instance mới.
2. Bảo toàn logs và trạng thái lỗi.
3. Provision môi trường/source version cũ.
4. Restore database và corresponding blob stores từ cùng recovery point.
5. Restore config, encryption secrets, node ID và external settings.
6. Start source version theo recovery procedure.
7. Verify repository/artifact trước khi mở consumer traffic.
8. Ghi data loss window, RPO thực tế và incident timeline.

Database Migrator có đặc tính non-destructive với một số nguồn như OrientDB backup nhưng target database có thể bị overwrite khi chạy lại. Không suy điều đó là thay thế cho full backup.

### 13.3. Khi nào cần Data Repair?

Nếu database và blob stores không đồng bộ sau recovery, đánh giá Data Repair Plan/Execute theo Nexus version. Tạo và review plan trước execute. Không chỉnh database trực tiếp hoặc xóa blob thủ công.

## 14. Bài thực hành: lập đường nâng cấp theo database hiện tại

### Điều kiện lab

- Một Nexus Repository lab/staging có thể snapshot/restore;
- Xác định rõ source version, database và Java;
- Có sample hosted/proxy/group repositories;
- Có backup DB/blob/config/node ID;
- Có quyền xem release notes và compatibility matrix;
- Có target build phù hợp license và supported path.

Không dùng production instance để thử Database Migrator hoặc kiểm tra đường đi chưa được hỗ trợ.

### Bước A — Phân loại source

Điền inventory:

| Trường | Giá trị lab |
| --- | --- |
| Nexus source version | Điền |
| Database engine/version | H2/PG/Orient + version |
| Java runtime | Điền |
| OCI repositories present? | Yes/No |
| Repository formats | Điền |
| Edition/license | Điền |
| Target Nexus version | Điền |
| Target database | Giữ nguyên/đổi engine |

### Bước B — Vẽ đường đi

Chọn nhánh:

**PostgreSQL giữ nguyên:** backup/PITR → verify `pg_trgm`/permissions → normal application upgrade → post-upgrade tasks → smoke test.

**H2 2.x giữ nguyên:** backup H2/blob → normal application upgrade path → version-specific tasks → smoke test.

**H2 1.x cũ:** upgrade trung gian 3.69 → SQL export → import trong 3.70.0–3.87.1 → verify → tiếp tục upgrade.

**OrientDB:** giữ trên 3.70.x, upgrade 3.70.5 → migrate DB/instance bằng đúng migrator và license → Java transition → application upgrade.

**H2 ↔ PostgreSQL:** kiểm tra OCI stop condition/version → backup → prepare PostgreSQL → shutdown → Database Migrator → post-migration tasks → validation → application upgrade sau đó.

### Bước C — Preflight

1. Đối chiếu target với Nexus Repository Upgrade Paths.
2. Đối chiếu Java compatibility/runtime.
3. Kiểm tra disk/RAM/temp capacity và DB privileges.
4. Xác minh migrator utility/version.
5. Kiểm tra plugin/format support và OCI advisory.
6. Restore backup vào lab hoặc xác nhận restore procedure đã thử.

### Bước D — Thực hiện trong lab

Chạy đúng procedure của nhánh đã chọn. Ghi start/end timestamps, logs, task status, version, database state và các lần restart. Không nhảy bước trung gian.

### Bước E — Post-change verification

- Nexus start và login;
- Database schema/connection khỏe;
- Repository list và blob stores đầy đủ;
- Search/browse tasks hoàn tất;
- Maven/npm/Docker/OCI smoke tests theo format hiện có;
- TLS trust, LDAP/SSO, IQ và CI integrations hoạt động;
- Read/write theo đúng test identities;
- Backup mới tạo thành công.

### Phiếu nghiệm thu

| Hạng mục | Kết quả | Evidence |
| --- | --- | --- |
| Upgrade path hợp lệ | PASS/FAIL | Upgrade matrix |
| DB migration path đúng | PASS/FAIL/NA | Migrator log |
| Backup và recovery point | PASS/FAIL | Backup manifest |
| Java/runtime compatibility | PASS/FAIL | Runtime args/log |
| Application startup | PASS/FAIL | Nexus logs |
| DB/blob consistency | PASS/FAIL | Repair/validation report |
| Browse/search/index tasks | PASS/FAIL | Task logs |
| Repository client smoke tests | PASS/FAIL | Maven/npm/Docker/OCI output |
| Security/integrations | PASS/FAIL | Auth/TLS/IQ tests |
| Performance baseline | PASS/FAIL | Metrics/report |

**Tiêu chí đạt:** source/target path được Sonatype hỗ trợ; application upgrade và database migration không bị nhầm; database/blob/config/node identity được bảo toàn; post-upgrade tasks hoàn tất; artifact và integrations hoạt động; rollback được chứng minh.

## 15. Checklist production

- [ ] Inventory source version, edition, database, Java và storage đầy đủ.
- [ ] Target version nằm trong supported upgrade path.
- [ ] OrientDB được migrate trước khi vượt Nexus 3.70.x.
- [ ] H2 1.x đã đi qua export/import window bắt buộc.
- [ ] OCI repository condition được kiểm tra trước H2↔PostgreSQL migrator.
- [ ] PostgreSQL version, `pg_trgm`, DB owner và schema privileges đúng.
- [ ] Java runtime, bundled Java và external overrides được review.
- [ ] Truststore certificates, Jetty rewrites và JVM options được review.
- [ ] Plugins/integrations và format support được kiểm tra.
- [ ] Database/blob backups ở recovery points tương ứng.
- [ ] Node ID, encryption keys, `$data-dir/etc` và config được bảo toàn.
- [ ] Disk/RAM/temp space đủ.
- [ ] Maintenance window và stop/start order được duyệt.
- [ ] H2/Database/Instance Migrator đúng use case và version.
- [ ] Post-migration browse/search/metadata tasks được chờ hoàn tất.
- [ ] `Repair - Rebuild repository search` chạy nếu target từ 3.85+.
- [ ] Artifact read/write, proxy fetch và group resolution được xác minh.
- [ ] TLS/LDAP/SSO/IQ/CI integrations được xác minh.
- [ ] Backup mới sau upgrade tạo được.
- [ ] Rollback dùng restore backup; không downgrade binary.

## 16. Tài liệu tham khảo

Đối chiếu trực tiếp tài liệu Sonatype theo ngày thay đổi:

1. [Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): quy trình upgrade tổng thể, backup requirement và post-upgrade validation.
2. [Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): version thresholds và required procedures.
3. [Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): OrientDB/H2/Java transitions.
4. [Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html): Database Migrator, prerequisites, supported scenarios và known OCI issue.
5. [What to Choose — Instance Migrator or Database Migrator](https://help.sonatype.com/en/what-to-choose---instance-migrator-or-database-migrator.html): chọn đúng migration tool.
6. [Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): Java, PostgreSQL, `pg_trgm` và database requirements.
7. [Java Runtime Compatibility Matrix](https://help.sonatype.com/en/java-runtime-compatibility-matrix.html): Java runtime theo Nexus release.
8. [Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java và external JVM.
9. [Backup and Restore](https://help.sonatype.com/en/backup-and-restore.html): recovery point và data directory/blob backup.

## 17. Tổng kết

Application upgrade và database migration là hai quy trình khác nhau. PostgreSQL-backed instance thường đi theo normal Nexus upgrade path; H2 1.x có export/import transition riêng; OrientDB phải rời bỏ trước 3.71.0; H2↔PostgreSQL cần Database Migrator và điều kiện dừng/compatibility riêng. Java runtime, truststore, Jetty customization, search index và repository format metadata cũng có version thresholds phải xử lý.

Trước production change, hãy xây version/database decision matrix, backup database và blob store từ recovery points tương ứng, giữ config/keys/node ID, chạy từng giai đoạn trong maintenance window và chờ post-migration tasks hoàn tất. Không downgrade binary khi lỗi; phục hồi bằng backup. Đặc biệt, kiểm tra advisory OCI của Database Migrator ở đúng version trước khi chạy H2↔PostgreSQL. Chỉ mở lại consumer traffic khi database, blob, search, artifact clients và integrations đều đã qua validation.
