# Sao lưu và thử nâng cấp trên môi trường cô lập

## Mục tiêu bài học

Nâng cấp Nexus Repository có thể thay đổi database schema, search index, runtime Java, Jetty, cấu hình HTTPS, task và cách ứng dụng đọc metadata. Một lần nâng cấp thành công trên máy test nhỏ chưa chứng minh production an toàn: production có thể có Blob Store lớn hơn, nhiều repository hơn, custom Jetty configuration, certificate nội bộ, task/plugin cũ hoặc traffic đồng thời. Nếu chỉ sao chép binary mới và khởi động, lỗi có thể xuất hiện sau nhiều giờ khi client tải artifact, proxy fetch upstream, cleanup task chạy hoặc search index được sử dụng.

Quy trình đáng tin cậy bắt đầu bằng **inventory và upgrade-path review**, sau đó tạo một bản sao phục hồi được của production, thử nâng cấp trên môi trường cô lập, ghi nhận thời gian và lỗi, xử lý các thay đổi bắt buộc, chạy CI smoke test, rồi mới lập cutover production. Luôn giữ bản nguồn và backup đủ để phục hồi. Nexus Repository không hỗ trợ downgrade như một cách rollback thông thường; muốn quay lại phiên bản cũ phải restore instance từ backup tương thích. (Sonatype: https://help.sonatype.com/en/upgrade-nexus-repository.html)

Bài thuộc chương **Nâng cấp và di chuyển** trong module vận hành Sonatype Nexus Repository để quản lý và phân phối artifact qua build/release. Sau bài học, bạn có thể:

- Phân biệt nâng cấp phiên bản Nexus với migration database, migration Nexus 2 sang 3 và thay đổi deployment topology.
- Xác định version nguồn, target, database engine, Java runtime, edition và upgrade path bắt buộc.
- Đọc release notes, known issues và compatibility trước khi chọn target.
- Sao lưu database, Blob Store, Node ID, cấu hình và chứng thư theo cùng recovery point.
- Tạo môi trường cô lập từ backup production mà không ghi dữ liệu vào Blob Store production.
- Thực hiện rehearsal nâng cấp, đo thời gian và ghi lại mọi khác biệt.
- Xử lý các mốc 3.70/3.71, 3.78, 3.81, 3.85 và 3.87 theo tài liệu Sonatype.
- Phân biệt H2 database export/import với PostgreSQL backup/PITR.
- Nâng cấp HA theo rolling upgrade khi edition/topology đủ điều kiện.
- Thực hiện cutover, post-upgrade validation và rollback bằng restore.
- Lập runbook cho production, owner, approval, communication và change evidence.

> **Phạm vi:** Nexus Repository 3 Self-Hosted, H2/PostgreSQL, single-node và HA. Bài không coi mọi upgrade là một bước đơn giản; các ngưỡng version có yêu cầu riêng. Đối chiếu Upgrade Paths và release notes tại thời điểm triển khai. Trang release notes Self-Hosted tại thời điểm biên soạn liệt kê 3.98.3 phát hành ngày 19-11-2026; đây là ảnh chụp tài liệu ngày 30-11-2026, không phải khẳng định target phù hợp cho mọi instance. (https://help.sonatype.com/en/nexus-repository-2026-release-notes.html)

## 1. Phân biệt upgrade và migration

Các thay đổi sau đây liên quan nhưng có quy trình khác nhau:

| Loại thay đổi | Ví dụ | Công việc chính |
|---|---|---|
| **Version upgrade** | Nexus 3.96 lên 3.98 | Review release notes, backup, đổi binary/runtime, xử lý schema/task bắt buộc |
| **Database migration** | H2 sang PostgreSQL | Chạy Database Migrator theo prerequisites, xử lý DB/schema, rebuild metadata/index |
| **Legacy database migration** | OrientDB sang PostgreSQL/H2 | Đi theo nhánh 3.70.x và migrator tương ứng trước version 3.71+ |
| **Nexus 2 → Nexus 3 migration** | Nexus 2 Pro sang Nexus 3 | Instance/Upgrade Wizard hoặc quy trình migrator theo phiên bản hỗ trợ |
| **Infrastructure migration** | VM sang Kubernetes, filesystem sang S3 | Chuyển data/config/secret/network, test storage và cutover |
| **HA topology change** | Single node sang cluster | Thiết kế PostgreSQL, shared/replicated Blob Store, licensing và operator |

Không trộn nhiều thay đổi lớn trong cùng một lần nếu chưa có lý do. Ví dụ đổi database, chuyển Blob Store, nâng Nexus, đổi Java và chuyển VM sang Kubernetes cùng lúc làm tăng số biến và khó xác định nguyên nhân khi restore fail. Có thể lập chương trình nhiều phase, mỗi phase có backup/acceptance gate riêng.

### 1.1. Version upgrade không phải restore

Upgrade thay đổi installation/runtime và có thể cập nhật database schema hoặc index. Restore lấy lại một recovery point trước sự cố. Vì downgrade không được hỗ trợ, rollback sau khi schema hoặc data đã bị nâng cấp thường là phục hồi toàn bộ instance từ backup, không chỉ thay binary cũ.

### 1.2. Migration database không chỉ là đổi connection string

Database Migrator chuyển dữ liệu giữa các engine có khác biệt về search, cleanup và metadata. Sonatype yêu cầu test migration từ backup production, kiểm tra format/plugin không hỗ trợ và chạy post-migration tasks. Không thay JDBC URL trước khi chạy migration theo tài liệu. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

## 2. Xác định nguồn và target trước khi bắt đầu

### 2.1. Thu thập inventory

Ghi nhận ít nhất:

| Hạng mục | Thông tin cần lấy |
|---|---|
| Nexus version | Full version/build và edition/license |
| Database | H2, PostgreSQL hay OrientDB cũ; version và size |
| Java runtime | Bundled hay external JVM; version và override |
| Deployment | Archive install, service, container, Kubernetes, HA |
| Blob Store | File/object store, tên, path/bucket, dung lượng |
| Repositories | Hosted/proxy/group, format, online status, member order |
| Security | Users/roles/realms, LDAP/SAML, certificates, truststore |
| Customization | Jetty XML, nexus.vmoptions, Logback, scripts/plugins |
| Integrations | CI agents, Maven/Gradle/npm/Docker, reverse proxy, replication |
| Tasks | Schedule, custom task, cleanup/compact, import/export |
| Operations | RPO/RTO, request rate, peak time, maintenance window |

Inventory cần có owner và nguồn bằng chứng: UI/export, REST API, config file, PostgreSQL DBA, infrastructure manifest hoặc runbook. Không lấy tên thư mục cài đặt làm cách suy đoán database engine.

### 2.2. Xác định database

Trong Nexus UI, kiểm tra Data Store/Database information theo version hoặc lấy thông tin runtime/configuration từ administrator. Nếu không xác định chắc, dừng lựa chọn upgrade path và xác minh trước. Nhánh OrientDB cũ có giới hạn khác hẳn H2/PostgreSQL.

### 2.3. Kiểm tra source version còn được hỗ trợ

Không phải mọi source version đều có thể đi thẳng tới target. Một số phiên bản cần upgrade trung gian hoặc migration bắt buộc. Sonatype cung cấp bảng Upgrade Paths theo các ngưỡng version. Hãy ghi thành đường đi cụ thể, ví dụ:

~~~text
Source Nexus: 3.70.x + H2
Target candidate: 3.98.x
Path review:
  1. Confirm exact 3.70 patch and Java runtime
  2. Read all upgrade thresholds crossed
  3. Check H2 database migration requirements
  4. Check required intermediate/export/import workflow
  5. Rehearse each step using isolated production copy
~~~

Ví dụ chỉ minh họa cách ghi plan. Không dùng đường đi này làm chỉ thị thực thi nếu chưa kiểm tra source patch, H2 state và Upgrade Paths hiện hành.

## 3. Đọc release notes và Upgrade Paths

### 3.1. Luôn đọc release notes theo từng ngưỡng

Trước khi download target:

1. Mở Nexus Repository Upgrade Paths.
2. Xác định mọi threshold nằm giữa source và target.
3. Mở release notes của từng version/target.
4. Đọc Known Issues & Upgrade Guidance.
5. Ghi breaking changes, manual tasks và config migrations.
6. Kiểm tra edition/license và supported database/Java.
7. Chốt target build sau khi review.

Không chỉ đọc release notes của target cuối nếu upgrade path đi qua các threshold có yêu cầu riêng.

### 3.2. Các threshold quan trọng

Tại thời điểm biên soạn, tài liệu Upgrade Paths có các điểm đáng chú ý:

| Ngưỡng target | Điều phải kiểm tra |
|---|---|
| 3.71.0+ | OrientDB, Java 8 và Java 11 không còn được hỗ trợ; H2 cũ cần export/import theo quy trình |
| 3.78.0+ | Jetty rewrite module bị loại bỏ; rà custom Jetty configuration |
| 3.81.0+ | Jetty 9 lên Jetty 12; review HTTPS Jetty config, custom request log và metric names |
| 3.83.0+ | Docker Firewall hỗ trợ thêm; kiểm Audit and Quarantine trên Docker repo cũ và tác động pull |
| 3.85.0+ | Chạy thủ công task Repair – Rebuild repository search sau upgrade |
| 3.87.0+ | Bundled Java 21; truststore mặc định Java cũ không được tự dùng lại |

Nguồn: Sonatype Nexus Repository Upgrade Paths. Các threshold không thay thế release note cụ thể của target. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 3.3. OrientDB và version 3.71

Nexus 3.70.x là nhánh cuối hỗ trợ embedded OrientDB. Trước khi nâng cấp lên 3.71.0 hoặc mới hơn, instance dùng OrientDB phải chuyển sang H2 hoặc PostgreSQL theo migrator được hỗ trợ. Java 8/11 cũng bị loại bỏ từ 3.71.0; lựa chọn Java phụ thuộc quá trình migration. (https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html)

### 3.4. H2 trước 3.69 và H2 1.x

Nếu embedded H2 đang ở phiên bản trước 3.69, tài liệu yêu cầu trước hết nâng lên 3.69, chạy task Export SQL database to script, rồi đi qua nhánh import H2 tương thích. Tài liệu Upgrade Paths hiện ghi import nâng cấp này chỉ được hỗ trợ ở target 3.70.0–3.87.1 và phải hoàn tất trước khi đi xa hơn phạm vi đó. Đây là điểm rất quan trọng cho hệ thống cũ; không bỏ qua hoặc tự rút ngắn bước chỉ vì target mới nhất đã có bundled Java. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 3.5. Bundled Java 21 từ 3.87

Nexus 3.87.x trở lên dùng bundled Java 21 trong installer/image chính thức theo cấu hình mặc định. Hầu hết instance không cần nâng system Java nếu không override bằng external JVM. Nhưng truststore mặc định của Java cũ không được tái sử dụng; certificate nội bộ đã thêm vào trước đó (proxy, LDAP, SAML) phải được reconfigure hoặc cung cấp cho runtime mới. Kiểm tra cả service variables APP_JAVA_HOME và INSTALL4J_JAVA_HOME_OVERRIDE. (https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html)

## 4. Chuẩn bị môi trường cô lập

### 4.1. Mục tiêu của isolated rehearsal

Môi trường rehearsal cần tái hiện các điều kiện production ảnh hưởng nâng cấp:

- Cùng source version, edition và database engine.
- Bản sao database và Blob Store từ cùng recovery point.
- Cùng số repository/format/size gần với production.
- Cùng cấu hình Java, Jetty, certificates, reverse proxy và storage.
- Cùng plugin/custom task cần thiết.
- Mạng test thay thế upstream/IdP và không ghi vào endpoint production.
- Có DNS/hostname riêng và CI runner test riêng.

Không chỉ dựng một Nexus sạch rồi cài version mới; việc đó kiểm tra cài đặt mới, không kiểm tra migration/upgrade dữ liệu cũ.

### 4.2. Không kết nối bản sao rehearsal tới dữ liệu production

Một bản backup có thể mang theo cấu hình Blob Store trỏ tới S3/bucket production. Nếu clone database mà giữ nguyên credential/path production, task cleanup, upload, delete hoặc repair có thể ảnh hưởng dữ liệu thật. Trước khi start rehearsal:

1. Tách network khỏi production.
2. Thay hoặc disable production credentials.
3. Kiểm tra mọi Blob Store path/bucket.
4. Disable replication và integration outbound.
5. Chặn write tới production IdP/LDAP nếu test không cần.
6. Thay SMTP/webhook/CI callback endpoints bằng test sink.
7. Gắn banner/hostname thể hiện rõ đây là môi trường test.

Sonatype cảnh báo backup instance kết nối cloud Blob Store production có thể vẫn tác động dữ liệu production; migration có thể bỏ qua artifact nếu database source tham chiếu file không tồn tại. Phải kiểm soát Blob Store references trước khi chạy test. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

### 4.3. Rehearsal topology

~~~mermaid
flowchart TD
    Prod["Production Nexus"] --> Backup["Consistent DB + Blob + config backup"]
    Backup --> Clone["Restore to isolated environment"]
    Clone --> Guard["Replace endpoints, secrets, storage and integrations"]
    Guard --> Upgrade["Apply target version / migration steps"]
    Upgrade --> Tasks["Run required post-upgrade tasks"]
    Tasks --> CI["CI smoke tests and repository checks"]
    CI --> Report["Duration, errors, capacity and go/no-go"]
    Report --> Decision{"All gates pass?"}
    Decision -->|No| Fix["Adjust plan and repeat rehearsal"]
    Fix --> Upgrade
    Decision -->|Yes| Plan["Approve production cutover plan"]
~~~

### 4.4. Dữ liệu nhạy cảm và access control

Production clone vẫn chứa metadata về users, tokens, URLs và package nội bộ. Mã hóa backup, giới hạn quyền truy cập, thay credentials và xóa bản rehearsal theo retention. Không cho developer/contractor quyền truy cập bản clone chỉ vì nó không còn phục vụ production.

## 5. Sao lưu trước khi rehearsal và production upgrade

### 5.1. Backup phải đủ thành phần

Backup scope:

- H2 database files hoặc PostgreSQL native/PITR backup.
- Toàn bộ Blob Store (file hoặc object storage).
- Node ID trong $data-dir/keystores/node/.
- Cấu hình/keystore/certificate cần thiết.
- Nexus version, Java, edition, service scripts và runtime overrides.
- Repository configuration, external endpoint và network settings.
- Backup manifest, checksum, timestamp và operator.

Database và Blob Store phải tương ứng cùng recovery point. Nếu restore không khớp, database có thể trỏ tới blob thiếu hoặc blob có mà metadata không tồn tại.

### 5.2. PostgreSQL

Trước upgrade PostgreSQL-backed deployment, Sonatype yêu cầu bắt buộc backup PostgreSQL hoặc bảo đảm PITR đã cấu hình và verified. Data directory được cập nhật các thay đổi liên quan configuration/indexing; downgrade không được hỗ trợ và cần restore instance từ backup. Nếu chọn PITR, phải có bằng chứng restore point và WAL chain hoạt động, không chỉ bật configuration. (https://help.sonatype.com/en/upgrade-nexus-repository.html)

### 5.3. H2

Dùng H2 backup task hoặc offline backup phù hợp với source/target path. Với H2 version cũ cần Export SQL database to script, giữ SQL export và backup files theo đúng workflow. Không copy một database file khi Nexus đang ghi và không trộn file từ các timestamp khác nhau.

### 5.4. Kiểm thử backup trước khi dùng

- Xác minh archive/checksum.
- Restore vào một môi trường disposable.
- Start Nexus và kiểm repository browse.
- Tải vài artifact Maven/Raw/Docker/npm phù hợp.
- So checksum với manifest.
- Xác nhận users/roles/certificates và Blob Store.
- Ghi RTO restore thực tế.

Bản backup chưa từng restore không đủ làm rollback plan.

## 6. Rà cấu hình và customizations trước upgrade

### 6.1. So sánh install files

Sonatype yêu cầu so sánh bin/nexus.vmoptions với bản hiện tại vì chứa temp path và JVM memory; kiểm tra SSL keystore location trong etc/jetty/jetty-https.xml; rà các file cài đặt dưới etc đã chỉnh tay và áp thay đổi phù hợp vào bộ cài mới. Không copy toàn bộ etc cũ đè lên etc mới, vì file mặc định và schema có thể đã thay đổi. (https://help.sonatype.com/en/upgrade-nexus-repository.html)

| File/setting | Vì sao cần xem | Cách xử lý |
|---|---|---|
| bin/nexus.vmoptions | Heap, temp, JVM settings | Diff từng option với bản mới |
| etc/jetty/jetty-https.xml | HTTPS keystore/cipher/TLS | Xác minh schema theo Jetty version |
| Custom Jetty XML | Connector/rewrite/request log | Port sang cấu hình hỗ trợ của Jetty mới |
| etc/logback overrides | Logger/appenders/audit | Validate class/appender tương thích |
| JVM env overrides | External Java/truststore | Xác minh runtime sẽ chọn |
| nexus.properties/database config | Data path, DB URL, storage config | Giữ đúng environment-specific value |
| Service scripts/systemd | Install path, user, limits | Trỏ sang binary mới, giữ quyền/user đúng |
| Reverse proxy/Ingress | Routing, TLS, request limits | Smoke test upload/download lớn |

### 6.2. Jetty 12 từ 3.81

Nếu Nexus phục vụ HTTPS trực tiếp, có custom Jetty config hoặc custom request log, kiểm tra lại cấu hình theo Jetty 12. Metric Jetty cũ có tên khác; update dashboard/alert nếu đang dùng metric Dropwizard cũ. Jetty rewrite module đã bị loại ở 3.78; tính năng rewrite tùy biến không chính thức phải được review riêng. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 6.3. Java 21 và truststore

Nếu upgrade lên 3.87+:

- Xác định Nexus dùng bundled Java hay external Java.
- Kiểm tra proxy repository CA, LDAP/SAML CA và certificate nội bộ.
- Re-import/reconfigure CA vào truststore được runtime mới sử dụng.
- Kiểm tra service scripts không ép dùng Java cũ bằng environment override.
- Xác nhận plugin/integration hỗ trợ runtime target.

Không giả định cacerts trước upgrade tự được mang sang Java 21. Test outbound HTTPS, LDAP/SAML và HTTPS inbound trước production cutover. (https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html)

## 7. Thực hiện upgrade rehearsal trên môi trường cô lập

### 7.1. Trước khi khởi động target

1. Ghi source version/build, database và Blob Store IDs.
2. Xác nhận rehearsal đang dùng clone storage riêng.
3. Xác nhận backup source có thể restore.
4. Chặn production traffic và outbound writes.
5. Kiểm tra target installer checksum/signature theo kênh tải chính thức.
6. Cài binary mới vào installation directory riêng.
7. Port các config đã review vào file tương ứng của target.
8. Kiểm service user, file permissions, temp path, data path và ports.

Không ghi đè installation cũ trước khi rehearsal thành công. Dùng đường dẫn version riêng giúp so sánh và giữ source installation nguyên trạng.

### 7.2. Stop và start

~~~text
1. Stop Nexus source service completely
2. Preserve source installation and data/backup
3. Point service to the new installation scripts
4. Start target Nexus against the intended data copy
5. Watch startup and migration/index logs
6. Wait until the application reports ready
~~~

Không start hai Nexus instance đồng thời cùng kết nối một data directory hoặc cùng Blob Store writable. Không mở load balancer traffic trong lúc migration/schema/index tasks chưa hoàn tất.

### 7.3. Theo dõi startup

Kiểm tra nexus.log và service logs:

- Database connection/schema migration.
- Blob Store mount/read/write.
- Repository configuration load.
- Search/browse index rebuild.
- Certificate/truststore.
- Plugin initialization.
- Task startup.
- Jetty connector and port binding.
- Errors về file permission, disk/temp space và database.

Một trang UI mở được không có nghĩa migration đã kết thúc. Chờ task/index hoàn tất và xem log cho tới khi trạng thái ổn định.

### 7.4. Đo thời gian

| Giai đoạn | Thời điểm bắt đầu/kết thúc |
|---|---|
| Stop source/backup freeze | T0–T1 |
| Data/database startup or migration | T1–T2 |
| Schema/index rebuild | T2–T3 |
| Repository/task validation | T3–T4 |
| CI smoke tests | T4–T5 |
| Total maintenance window | T0–T5 |

Thời gian trên clone có thể khác production do storage throughput, database size và network. Dùng production-like capacity để ước lượng downtime.

## 8. Các tác vụ bắt buộc sau một số upgrade

### 8.1. Repository search sau 3.85

Khi upgrade lên 3.85.0 hoặc mới hơn, Sonatype yêu cầu chạy thủ công task **Repair – Rebuild repository search**. Kết quả search có thể không đầy đủ hoặc sai cho tới khi task hoàn tất. Đưa task này vào checklist và chờ task success trước khi mở traffic phụ thuộc search. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 8.2. Apt, Helm và Yum metadata sau 3.48

Với H2/PostgreSQL repository khi nâng lên 3.48.0+, Sonatype yêu cầu chạy metadata rebuild task cho từng repository Apt, Helm và Yum tương ứng. Xác định repository thực sự có các format này và ghi task completion. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 8.3. PyPI metadata sau 3.41

Upgrade lên 3.41.0+ có yêu cầu xử lý metadata của các PyPI repository cũ bằng task được tài liệu Upgrade Paths chỉ định. Không chạy task cho mọi format; kiểm tra source/target path và repository thực tế.

### 8.4. Database migration post tasks

Database Migrator có thể khởi chạy hoặc yêu cầu các bước rebuild browse/search. Sonatype cảnh báo không restart instance khi post-migration tasks đang chạy vì có thể làm hỏng browse/search index. Theo dõi task log/state tới khi hoàn tất; Helm metadata cũng có thể cần rebuild thủ công. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

## 9. H2 database upgrade path

### 9.1. H2 3.70 trở lên

H2 database đã đổi major version trong nhánh 3.70/3.71. Nếu source dùng H2 v1 (trước 3.69), phải đi qua 3.69 để export SQL bằng task đã được thêm ở version đó, sau đó thực hiện import ở khoảng target được hỗ trợ. Tài liệu Upgrade Paths hiện ghi H2 upgraded database import được hỗ trợ ở 3.70.0–3.87.1; bước import phải hoàn tất trước khi nâng tiếp vượt khoảng này. (https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html)

### 9.2. Không nhảy cóc bước export/import

1. Ghi H2 source version và format DB files.
2. Upgrade source đến 3.69 theo path được hỗ trợ.
3. Chạy Export SQL database to script.
4. Kiểm tra file SQL export và backup ZIP.
5. Backup database/Blob Store đầy đủ.
6. Đi tới target import version còn được hỗ trợ.
7. Import theo tài liệu đúng version.
8. Xác minh Nexus start, repositories, assets và downloads.
9. Chỉ sau đó mới nâng vượt version cuối của import window.

Nếu source không còn nằm trong khoảng version import được hỗ trợ hoặc thiếu export file, dừng và xin tư vấn theo migration/upgrade path hiện hành. Không tự chỉnh SQL hoặc đổi tên database file để ép startup.

## 10. OrientDB và migration trước 3.71

### 10.1. OrientDB phải rời khỏi trước 3.71+

Nexus 3.70.x là nhánh cuối hỗ trợ OrientDB. Với self-hosted source còn dùng OrientDB:

1. Upgrade instance source lên 3.70.5 theo tài liệu.
2. Chọn Database Migrator hoặc Instance Migrator tùy mục tiêu.
3. Dùng migrator gắn với version 3.70.x cho OrientDB.
4. Giữ Java 8/11 trong giai đoạn migrator OrientDB khi được yêu cầu.
5. Sau migration, chuyển Java sang runtime được version mới hỗ trợ.
6. Sau đó mới tiếp tục version upgrade.

Không start Nexus 3.71+ với OrientDB data directory cũ; embedded OrientDB đã bị loại khỏi các version sau 3.70.x. (https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html)

### 10.2. Database Migrator hay Instance Migrator?

Chọn theo mục tiêu:

- **Database Migrator:** chuyển database cho một self-hosted deployment theo phiên bản và database engine được hỗ trợ.
- **Instance Migrator:** migration instance theo luồng được Sonatype hỗ trợ cho mục tiêu như self-hosted-to-self-hosted hoặc cloud, tùy source/target version.

Không chọn utility chỉ theo tên. Đọc bảng "What to Choose - Instance Migrator or Database Migrator", version requirement, source/target support, license và unsupported data trước khi chạy. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

## 11. Migration H2 ↔ PostgreSQL

### 11.1. H2 sang PostgreSQL

Quy trình theo tài liệu hiện hành gồm:

1. Backup H2 bằng Admin - Backup H2 Database task.
2. Download Database Migrator đúng version và đặt tại data-dir/db.
3. Chuẩn bị PostgreSQL, schema và permissions đúng yêu cầu.
4. Không start Nexus bằng PostgreSQL config trước khi migration hoàn tất.
5. Chạy migrator theo hướng dẫn của version source.
6. Đọc migration log và xử lý lỗi.
7. Chạy post-migration tasks; không restart giữa các task rebuild.
8. Validate components, assets, formats, cleanup policies và consumer behavior.

### 11.2. PostgreSQL schema prerequisites

Tài liệu nêu user Nexus cần CREATE và USAGE trên schema đích; schema phải nằm trong search_path của user. Database administrator cần provision schema/permission trước khi chạy migrator. Migrator có yêu cầu OpenJDK, ít nhất 16 GB RAM và dung lượng tạm tối thiểu gấp ba lần kích thước database directory (tối thiểu 10 GB) theo tài liệu hiện hành. Xác nhận yêu cầu cụ thể theo utility/version. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

### 11.3. Unsupported data và plugin

Sonatype nêu PostgreSQL/H2 migration không hỗ trợ Bower và một số community formats (ví dụ APK, Composer, CPAN, Puppet); một phần NuGet v2 behavior cũng khác. Custom plugins truy cập database/assets/components có thể không hoạt động; Groovy scripting không được hỗ trợ trong các version mới. Repository Export/Import external files tasks chứa path môi trường không được migrator chuyển; cần tạo lại ở instance đích nếu workflow còn dùng.

Trước migration phải inventory format và plugin, xác định dữ liệu không chuyển được, export/replace hoặc chấp nhận downtime theo kế hoạch. Không báo migration thành công chỉ vì database migrator exit 0. (https://help.sonatype.com/en/migrating-to-a-new-database.html)

## 12. HA rolling upgrade

### 12.1. Entitlement và supported topology

Zero-downtime rolling upgrade là Pro Feature. Tài liệu hiện hành yêu cầu Nexus Repository Pro từ 3.71.0 trở lên trong HA environment dùng PostgreSQL và supported HA Helm chart version 71.0.0 trở lên. Không áp quy trình này cho single-node, Community Edition hoặc topology chưa được hỗ trợ. (https://help.sonatype.com/en/nexus-repository-zero-downtime-upgrades.html)

### 12.2. Nguyên tắc rolling upgrade

Rolling upgrade cập nhật các node theo thứ tự trong khi các node còn lại tiếp tục phục vụ traffic, rồi mới finalize database schema nếu cần. Cluster có thể tạm ở mixed mode; đây chỉ được phép trong cửa sổ upgrade và phải hoàn tất nhanh. New features chưa khả dụng cho tới khi schema upgrade xong.

### 12.3. Điều kiện bắt buộc

- Review supported HA rolling upgrade path, có thể phải đi qua intermediate version.
- Enable zero-downtime upgrades trên tất cả nodes; restart theo hướng dẫn trước khi bắt đầu.
- Configure sticky sessions trên load balancer/Ingress.
- Pause content replication trước upgrade theo standard upgrade guidance và resume khi hai phía cùng version.
- Không add node mới khi database schema migration đang active.
- Hoàn tất mixed mode trong thời gian ngắn.
- Theo dõi health/traffic từng node.

### 12.4. Finalize schema là điểm không quay lại bằng binary

Nếu upgrade cần schema migration, admin được cấp nx-atlas-all sẽ thấy banner để finalize. Trước finalize có thể rollback nodes về version cũ theo hướng dẫn; sau khi schema đã được finalize, rollback cần restore backup. Upgrade database schema là one-way process. (https://help.sonatype.com/en/nexus-repository-zero-downtime-upgrades.html)

~~~mermaid
flowchart TD
    Prep["Enable rolling upgrade on all HA nodes"] --> Node1["Upgrade node 1"]
    Node1 --> Health1["Verify node 1"]
    Health1 --> Node2["Upgrade remaining nodes sequentially"]
    Node2 --> Mixed["All nodes target version / mixed mode ends"]
    Mixed --> Schema{"Schema finalize required?"}
    Schema -->|No| Validate["Validate cluster and traffic"]
    Schema -->|Yes| Plan{"Ready to commit schema?"}
    Plan -->|No| PreFinalizeRollback["Rollback nodes before finalize"]
    Plan -->|Yes| Finalize["Finalize database schema"]
    Finalize --> Validate
    Finalize --> RestoreOnly["Rollback after finalize requires backup restore"]
~~~

### 12.5. Không nhầm zero-downtime với zero-risk

Rolling upgrade giảm downtime client, nhưng không loại bỏ rủi ro schema, plugin, storage, load balancer, sticky sessions, data consistency và backup. Vẫn phải rehearsal trên clone có production-like load và có backup/PITR đã kiểm chứng.

## 13. Post-upgrade validation bằng CI

### 13.1. Repository status

Sonatype khuyến nghị xác minh repositories online và accessible trong UI. Kiểm tra status là Online; status khác có thể chỉ storage mount hoặc configuration error. (https://help.sonatype.com/en/upgrade-nexus-repository.html)

### 13.2. Test upload và download

Tạo một CI test build chạy các bước đại diện:

- Download một artifact Maven từ group/proxy.
- Resolve npm package và tải tarball.
- Pull một Docker image đã pin digest.
- Upload test package vào hosted repository test.
- Download lại và compare checksum.
- Test Raw asset path.
- Kiểm API read/config endpoint cần cho automation.

Không dùng release version production để test upload/overwrite. Dùng namespace/version thử nghiệm có cleanup policy riêng.

### 13.3. Validate security/integrations

- Login UI với admin và test user.
- Xác minh user/role/realm, LDAP/SAML.
- Test proxy TLS/CA trust, outbound request và remote auth.
- Kiểm reverse proxy, HTTPS, client certificates nếu dùng.
- Kiểm task schedule, cleanup, compact, replication.
- Kiểm CI credentials/service accounts và robot account.
- Kiểm audit/request/outbound logs.
- Kiểm backup sau upgrade.

### 13.4. Search và browse

Nếu target từ 3.85+, chạy Repair – Rebuild repository search như Upgrade Paths yêu cầu. Kiểm repository browse, component search, tags, assets và metadata. Không mở production traffic phụ thuộc search cho tới khi index task hoàn thành. (https://help.sonatype.com/en/nexus-repository-upgrade-paths.html)

### 13.5. Log startup

Trong nexus.log, tìm thông báo khởi động thành công như:

~~~text
Started Jetty Server
Started Sonatype Nexus Repository
~~~

Đây chỉ là một tín hiệu startup, không thay thế repository, upload/download và CI validation.

## 14. Production cutover và rollback

### 14.1. Go/no-go gate

Chỉ cutover khi:

- Rehearsal hoàn tất trên bản production-like.
- Tất cả required intermediate steps/repair tasks được xác định.
- Backup đã restore test.
- Database/Blob Store/Node ID recovery points khớp.
- Config diff đã review.
- CI smoke test pass.
- Tải/maintenance duration nằm trong window.
- Owner, operator, DBA, network và incident contact sẵn sàng.
- Rollback decision point và command/runbook đã được duyệt.

### 14.2. Cutover runbook

~~~text
T-24h: Freeze change, confirm release/target/backup, notify teams
T-1h: Check capacity, replication lag, backup state, tasks
T0: Stop or drain Nexus according to topology
T1: Take final consistent recovery point if required
T2: Deploy target version/config
T3: Start Nexus and monitor logs/schema/index tasks
T4: Run repository/security/CI smoke tests
T5: Re-enable replication/traffic and observe
T6: Announce completion and monitor heightened period
~~~

Mốc giờ là template; rolling upgrade có trình tự khác và không nhất thiết dừng toàn cluster. Điều chỉnh theo deployment type và tài liệu hỗ trợ.

### 14.3. Quyết định rollback

Rollback khi có lỗi ảnh hưởng data integrity, repository availability, authentication, upload/download hoặc SLO không phục hồi trong thời gian cho phép. Không tự động rollback chỉ vì một metric dashboard tên cũ biến mất sau Jetty upgrade; cập nhật metric theo mapping mới nếu behavior thực tế tốt.

Đối với single-node hoặc standard upgrade, stop target và restore backup database + Blob Store + filesystem + installation/configuration tương ứng. Đối với HA rolling upgrade, trước finalize có thể quay nodes về version cũ theo quy trình; sau finalize schema phải restore từ backup. Không khởi động binary cũ với database đã migrate như một downgrade. (https://help.sonatype.com/en/upgrade-nexus-repository.html; https://help.sonatype.com/en/nexus-repository-zero-downtime-upgrades.html)

### 14.4. Giữ nguồn gốc và cleanup sau ổn định

Giữ source installation, backup, migration logs, config diff và change evidence tới khi hết rollback window. Chỉ cleanup temp/import/export files theo hướng dẫn Sonatype và sau khi xác minh chúng không còn cần. Với H2 upgrade, SQL export/backup tạm có thể chứa dữ liệu nhạy cảm; lưu/xóa theo secure handling procedure, không xóa database file đang dùng.

## 15. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Nexus không start sau upgrade | Java override sai, permission, DB schema, config Jetty | Xem nexus.log/service log và kiểm source/target compatibility |
| Database schema/import lỗi | Bỏ qua intermediate H2/OrientDB step hoặc sai migrator | Dừng; quay lại backup và upgrade path |
| Nexus start nhưng search thiếu | Chưa chạy Repair – Rebuild repository search từ 3.85+ | Chạy task và đợi hoàn tất |
| HTTPS lỗi sau 3.81/Jetty 12 | Custom Jetty XML không tương thích | Port cấu hình theo Jetty 12, kiểm keystore |
| Proxy/LDAP/SAML TLS fail sau 3.87 | Truststore Java cũ không dùng lại | Cấu hình CA vào bundled Java 21 runtime đúng cách |
| Docker pull chậm sau 3.83 | Firewall Audit and Quarantine trên repo Docker cũ | Theo hướng dẫn release/upgrade, đánh giá capability và performance |
| Repository offline | Blob Store mount/path/permission sai | Kiểm storage, credentials và repository status |
| Component count giảm hoặc sai sau migration | Unsupported format hoặc DB/blob references thiếu | Đọc migration logs, compare inventory và repair supported |
| Task rebuild chạy mãi | Dataset lớn, DB/storage chậm hoặc task đang hoạt động | Theo dõi task log; không restart giữa post-migration tasks |
| Replication inconsistent | Replication không pause hoặc hai peer khác version | Pause, hoàn tất cùng version rồi resume |
| Rolling upgrade mixed mode kéo dài | Node chưa upgrade hoặc health fail | Dừng mở rộng change; hoàn tất node/rollback trước finalize |
| Rollback binary cũ không start | Database schema đã finalize/migrate | Restore toàn bộ backup, không downgrade trực tiếp |
| Migrator thiếu memory/disk | Chưa cấp tối thiểu theo requirement | Dừng và tăng capacity; không chạy khi temp space thiếu |
| Plugin/custom task không chạy | API/DB/internal extension đổi hoặc không hỗ trợ | Disable có kiểm soát, tìm bản tương thích hoặc thay workflow |

### 15.1. Không tự chữa bằng cách xóa index/database

Search/index lỗi cần chạy task repair/rebuild được hỗ trợ. Không xóa thư mục index hoặc sửa database table trực tiếp để ép startup. Với DB/blob mismatch, sử dụng backup và Data Repair workflow đúng version.

### 15.2. Migration log là nguồn sự thật

Kiểm tra migrator logs, task logs và source/target counts. Một quá trình kết thúc không có exception chưa chắc mọi component đã chuyển; đối chiếu inventory, unsupported formats và sample checksum. Nếu dữ liệu quan trọng bị thiếu, giữ source và backup nguyên vẹn để điều tra.

## 16. Bài tập thực hành

### Bài 1 — Lập upgrade path từ source cũ

Giả lập instance 3.70.x dùng H2 và target 3.98.x. Đọc Upgrade Paths, xác định ngưỡng 3.71, 3.81, 3.85, 3.87 và H2 import workflow. Viết danh sách intermediate steps và giải thích tại sao không được nhảy cóc.

### Bài 2 — Rehearsal production clone

Tạo backup/restore clone từ staging có nhiều repository. Disable production Blob Store credentials, replication, outbound callbacks và integration. Thực hiện target upgrade, ghi startup/task logs và thời gian từng giai đoạn.

### Bài 3 — H2 legacy export/import

Trong disposable environment, thực hành export SQL ở 3.69, backup ZIP, import ở một version target trong support window. Chạy CI smoke tests và đọc task logs. Không thử nghiệm phá hủy trên production.

### Bài 4 — Java 21 truststore review

Tạo danh sách CA đang dùng cho proxy, LDAP/SAML và inbound HTTPS. Kiểm tra instance target 3.87+ dùng bundled Java 21. Reconfigure truststore trong clone rồi test outbound proxy, directory login và TLS.

### Bài 5 — Post-upgrade repair tasks

Nâng clone qua 3.85. Chạy Repair – Rebuild repository search. Kiểm search results trước/sau task, theo dõi task completion và không mở consumer traffic khi task đang chạy.

### Bài 6 — Database migration test

Clone H2 production backup, chuẩn bị PostgreSQL schema/user với CREATE/USAGE và search_path. Chạy Database Migrator trên đúng version, kiểm memory/disk prerequisites, review migration log, post-migration tasks và unsupported formats.

### Bài 7 — HA rolling upgrade plan

Với HA Pro/PostgreSQL/Helm đủ điều kiện, viết runbook enable rolling upgrade, sticky sessions, pause replication, upgrade node-by-node, finalize schema và rollback decision point trước/sau finalize.

### Bài 8 — Go/no-go và rollback drill

Mô phỏng lỗi CI smoke test hoặc Blob Store unavailable sau target upgrade. Dựa trên RTO và decision matrix để chọn fix-forward hay restore; chứng minh restore về version cũ cùng database/blob/config.

## 17. Checklist nghiệm thu

- [ ] Đã ghi source/target Nexus full version, edition/license, database engine và deployment topology.
- [ ] Đã đọc Release Notes và Upgrade Paths cho mọi threshold giữa source và target.
- [ ] Đã xác định OrientDB/H2/PostgreSQL-specific path.
- [ ] Đã kiểm Java runtime, bundled/external JVM và environment overrides.
- [ ] Đã review Jetty 12/custom HTTPS/request log khi qua 3.81.
- [ ] Đã review search rebuild task từ 3.85.
- [ ] Đã review Java 21/truststore transition từ 3.87.
- [ ] H2 pre-3.69 export/import window được xử lý đúng nếu áp dụng.
- [ ] Đã inventory repositories/formats/plugins/custom tasks và unsupported data.
- [ ] Có backup database, mọi Blob Store, Node ID và filesystem configuration.
- [ ] Backup database/blob có recovery point tương ứng và đã restore test.
- [ ] Rehearsal clone không trỏ tới production writable Blob Store/endpoint.
- [ ] Production secrets/integrations không được kích hoạt trong clone.
- [ ] Đã diff nexus.vmoptions, Jetty XML, keystore, Logback overrides và service scripts.
- [ ] Đã đo thời gian backup, migration, schema/index tasks và CI validation.
- [ ] Đã chạy required post-upgrade tasks và đợi hoàn tất.
- [ ] Repositories online, uploads/downloads, format clients và CI smoke test pass.
- [ ] Search/browse, users/roles/LDAP/SAML, proxy TLS và logs được kiểm tra.
- [ ] HA rolling upgrade chỉ dùng khi license/topology/version đáp ứng; mixed mode kết thúc nhanh.
- [ ] Đã xác định schema finalize decision point và hậu quả rollback.
- [ ] Có go/no-go approvers, incident contact, maintenance window và team communication.
- [ ] Rollback dùng restore backup đầy đủ, không downgrade binary trực tiếp.
- [ ] Giữ source installation, backup và migration logs hết rollback window.

## Tài liệu tham khảo chính thức

1. [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): pre-upgrade checklist, backup prerequisite, stop/start và post-upgrade validation.
2. [Sonatype — Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): intermediate steps và version thresholds 3.69–3.87+.
3. [Sonatype — 2026 Self-Hosted Nexus Repository Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): release notes theo build, known issues và upgrade guidance.
4. [Sonatype — Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): OrientDB retirement, Java 17 và H2 major-version migration.
5. [Sonatype — Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java 21 từ 3.87 và external Java compatibility.
6. [Sonatype — Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html): Database Migrator, prerequisites, unsupported formats/plugins và post-migration tasks.
7. [Sonatype — Rolling Upgrades in High Availability](https://help.sonatype.com/en/nexus-repository-zero-downtime-upgrades.html): Pro entitlement, rolling upgrade, mixed mode, schema finalization và rollback.
8. [Sonatype — Prepare a Backup](https://help.sonatype.com/en/prepare-a-backup.html): database, Blob Store, Node ID và filesystem backup scope.
