# Nhận diện OrientDB và kiến trúc cũ khi tiếp quản hệ thống

> **Chương:** Nâng cấp và di chuyển  
> **Module:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong chuỗi build/phát hành; gồm hosted/proxy/group repository, Maven, npm, Docker registry, retention, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## Mục tiêu học tập

Sau bài này, bạn có thể:
1. Nhận diện Nexus Repository 3 đang dùng embedded OrientDB hay datastore mới.
2. Nhận biết dấu hiệu của kiến trúc cũ: dòng 3.70.x, Java 8/11, data directory và cấu hình database.
3. Đánh giá rủi ro vận hành, bảo mật và tương thích khi tiếp quản instance OrientDB.
4. Lập inventory repository, blob store, security realm, plugin, task và client integration trước migration.
5. Phân biệt Database Migrator và Instance Migrator, chọn đường chuyển phù hợp với đích triển khai.
6. Hiểu các ràng buộc Java, phiên bản Nexus, edition và database khi rời OrientDB.
7. Chuẩn bị backup, rehearsal, validation và post-migration tasks mà không làm mất khả năng rollback.

## 1. OrientDB trong Nexus Repository là gì?

Trong các phiên bản Nexus Repository 3 cũ, OrientDB là cơ sở dữ liệu nhúng dùng để lưu metadata và cấu hình của repository. Artifact bytes thường nằm trong blob store; database lưu thông tin component, asset, repository configuration, security và các quan hệ liên quan.

Kiến trúc legacy vì vậy có ít nhất hai phần dữ liệu phải xem cùng nhau:

~~~text
Nexus Repository (legacy)
  ├── Application/runtime
  ├── Data directory
  │    ├── db/                  # OrientDB database files
  │    ├── etc/                 # Nexus configuration
  │    ├── keystores/           # certificates / node identity
  │    └── log/                 # application and audit logs
  └── Blob stores               # artifact binary content
~~~

Đường dẫn thực tế phụ thuộc deployment, `data-dir`, container mount và storage backend. Sơ đồ chỉ mô tả quan hệ logic; không tự suy ra rằng tất cả blob store nằm bên trong `data-dir`.

Database và blob store có liên hệ chặt chẽ: database có thể trỏ tới asset bytes trong blob store. Chỉ sao lưu `db/` không đủ để phục hồi đầy đủ repository; chỉ sao lưu blob store cũng không tái tạo được metadata, component/version, cấu hình và security.

## 2. Vì sao OrientDB được xem là kiến trúc legacy?

Sonatype xác định Nexus Repository 3.70.x là dòng cuối cùng hỗ trợ embedded OrientDB. Từ Nexus Repository 3.71.0 trở đi, OrientDB không còn được hỗ trợ. Sonatype đánh dấu OrientDB đã chính thức sunset ngày 9 tháng 1 năm 2026; deployment còn dùng OrientDB cần migration sang database được hỗ trợ để tiếp tục nâng cấp.

Điều đó có nghĩa một instance OrientDB khi tiếp quản cần được xem là hạng mục migration có ưu tiên cao, không phải nền tảng có thể nâng cấp trực tiếp lên release hiện đại.

| Mốc | Ý nghĩa vận hành |
| --- | --- |
| Nexus 3.70.x | Dòng cuối còn hỗ trợ OrientDB; 3.70.5 là mốc được hướng dẫn cho migration hiện hành |
| Nexus 3.71.0+ | Không hỗ trợ OrientDB; phải chuyển sang H2 hoặc PostgreSQL trước khi nâng cấp |
| 9/1/2026 | OrientDB được Sonatype đánh dấu chính thức sunset |
| Nexus 3.90.2+ đích self-hosted | Có thể dùng Instance Migrator theo hướng dẫn hiện hành khi nguồn là OrientDB |

Không dùng 3.71.0+ với data directory vẫn đang chạy OrientDB. Cũng không coi việc binary mới khởi động được trên máy thử là bằng chứng database migration đã hoàn tất.

## 3. Dấu hiệu nhận diện instance OrientDB

Khi tiếp quản, hãy xác minh nhiều nguồn thay vì chỉ nhìn số phiên bản:

1. **Nexus version/build:** kiểm tra UI/System Information, startup log hoặc thông tin runtime đã được quản trị ghi nhận.
2. **Database implementation:** kiểm tra thông tin database trong trang quản trị/hệ thống và log khởi động theo hướng dẫn của phiên bản.
3. **Data directory:** xem cấu trúc `db/` và các file database; chỉ xem đây là bằng chứng bổ trợ, không kết luận từ tên file đơn lẻ.
4. **Configuration:** kiểm tra `$data-dir/etc/nexus.properties`, `$data-dir/etc/nexus-store.properties` nếu có và cấu hình service/container mount.
5. **Runtime:** xác định Java vendor/version thực sự mà tiến trình Nexus đang dùng.
6. **Deployment history:** đối chiếu release notes, backup format và tài liệu bàn giao.

Ví dụ lệnh chỉ đọc trên Linux:

~~~bash
# Xác định process/runtime; điều chỉnh theo systemd/container deployment
ps -ef | grep '[n]exus'
java -version

# Xem cấu hình datastore mà không xuất secret ra terminal/log chia sẻ
grep -E '^(nexus\.datastore\.enabled|nexus\.datastore\.path)=' \
  "$NEXUS_DATA/etc/nexus.properties"

# Liệt kê tên file để nhận diện layout; không sửa hoặc xóa
find "$NEXUS_DATA/db" -maxdepth 2 -type f -printf '%P\n' | head -100
~~~

Đừng `cat` toàn bộ file cấu hình lên ticket hoặc chat nếu trong đó có credential, token, JDBC URL hay secret. Với container, kiểm tra mount và environment của đúng container/pod; host Java có thể không phải runtime được Nexus sử dụng.

### 3.1. Dấu hiệu OrientDB và datastore mới

Trong các deployment dùng datastore mới, cấu hình `nexus.datastore.enabled=true` thường xuất hiện cùng H2/PostgreSQL mode theo workflow migration. Tuy nhiên, không nên chỉ dùng một property làm bằng chứng: cấu hình có thể không đầy đủ, bị override hoặc khác theo phiên bản. Đối chiếu database information, runtime log và file store configuration.

Không thay đổi `nexus.datastore.enabled`, `nexus-store.properties` hoặc database files trong giai đoạn inventory. Đây là cấu hình ảnh hưởng trực tiếp database mà Nexus sẽ mở khi start.

## 4. Java runtime là một phần của kiến trúc legacy

OrientDB trong Nexus 3.70.x không hỗ trợ Java 17. Sonatype hướng dẫn giữ Java 8 hoặc Java 11 cho tới khi hoàn tất chuyển khỏi OrientDB. Không nâng Java độc lập trước database migration nếu điều đó làm instance legacy không thể khởi động.

Database Migrator dùng OpenJDK và hướng dẫn migration từ OrientDB yêu cầu Java 8 hoặc 11. Với các deployment Java 11, lệnh migration PostgreSQL có thể cần JVM export option theo hướng dẫn chính thức; không tự thêm flags từ một deployment khác khi chưa xác định runtime và migrator package.

Sau khi database đã được chuyển:

- Nexus 3.71.0 trở lên không hỗ trợ Java 8/11.
- Upgrade path lịch sử yêu cầu Java 17 cho các phiên bản tương ứng.
- Từ Nexus 3.87.0, installer và image chính thức của Sonatype bao gồm Java 21 runtime; thường không cần nâng system Java nếu Nexus dùng bundled runtime.
- Nếu cấu hình ép dùng external JVM qua biến như `APP_JAVA_HOME` hoặc `INSTALL4J_JAVA_HOME_OVERRIDE`, phải đánh giá riêng trước nâng cấp.

Vì vậy, ghi nhận riêng **Java của nguồn OrientDB**, **Java dùng cho migrator** và **Java của đích Nexus**. Chúng có thể không cùng version.

## 5. Rủi ro bảo mật và vận hành cần ghi nhận

OrientDB không chỉ là vấn đề tương thích. Sonatype công bố các lỗ hổng bảo mật ảnh hưởng tới phiên bản OrientDB được dùng trong các deployment legacy, trong đó có lỗ hổng mức nghiêm trọng cao. Instance còn chạy database này cần được lập kế hoạch migration và kiểm soát rủi ro trong thời gian chờ.

Rủi ro thường gặp khi tiếp quản:

| Nhóm | Dấu hiệu/rủi ro | Việc cần xác minh |
| --- | --- | --- |
| Security | Database/runtime cũ, bản vá không còn được đưa vào dòng hiện đại | Version, security advisory, network exposure, admin access |
| Upgrade | Không thể nâng thẳng lên 3.71.0+ | Lộ trình qua 3.70.5 và migrator được hỗ trợ |
| Java | Phụ thuộc Java 8/11 | JVM thật, custom flags, truststore và plugin runtime |
| Storage | Database và blob store có thể lệch thời điểm backup | Snapshot/backup timestamp, filesystem/object storage và restore test |
| Plugin | Plugin cũ truy cập database hoặc repository internals | Tên, version, vendor support, database compatibility |
| HA | Legacy HA-C không tương đương resilient/HA kiến trúc mới | Topology và feature migration target |
| Formats | Một số format/feature không có trong PostgreSQL | Format usage và alternative target |
| Operations | Task/script vận hành dựa trên file OrientDB | Cron, backup, monitoring, repair và automation |

### 5.1. Tương thích sau khi chuyển sang PostgreSQL

Sonatype nêu một số khác biệt quan trọng khi chuyển từ OrientDB sang PostgreSQL:

- Legacy high availability clustering (HA-C) không được hỗ trợ với PostgreSQL theo mô hình cũ.
- Community formats không được hỗ trợ trên PostgreSQL.
- Bower format đã bị loại bỏ.
- External plugin bổ sung repository type, tương tác repository content hoặc truy cập database trực tiếp phải được cập nhật để tương thích PostgreSQL; plugin không tương thích có thể không hoạt động.
- Backup OrientDB hiện có không tương thích trực tiếp với PostgreSQL.

Vì vậy, migration không chỉ là chuyển database files. Cần inventory chức năng đang sử dụng và thiết kế lại phần không còn tương thích trước cutover.

## 6. Inventory trước khi chọn đường migration

Không bắt đầu migration chỉ vì xác nhận database là OrientDB. Hãy lập inventory toàn bộ instance:

| Hạng mục | Dữ liệu cần ghi |
| --- | --- |
| Nexus | Version, build, edition/license, installation type |
| Database | OrientDB version, data path, approximate size, health/corruption evidence |
| Java | Vendor/version, launch options, custom runtime path |
| Repository | Hosted/proxy/group, format, online state, member order |
| Blob store | Tên, loại storage, path/bucket, size, permissions, shared usage |
| Security | Local users, LDAP/SSO, realms, roles, anonymous access, tokens |
| Plugins | Plugin name/version, vendor, code path and DB dependency |
| Tasks | Cleanup, backup, repair, scheduled jobs and scripts |
| Network | DNS, TLS, reverse proxy, connectors, outbound proxy, firewall |
| Clients | Maven/npm/Docker/NuGet/PyPI/Go configs, CI secrets, automation |
| HA/DR | Node topology, load balancer, shared storage, recovery procedure |
| Integrations | Firewall/IQ, monitoring, logging, backup and alerting |

Đặc biệt kiểm tra package formats và tính năng đang dùng có được hỗ trợ trong database đích. Không chọn PostgreSQL chỉ dựa trên khuyến nghị chung mà bỏ qua format/plugin/HA compatibility.

## 7. Chọn migrator phù hợp

Sonatype hiện hướng dẫn hai công cụ có mục đích khác nhau:

| Công cụ | Dùng khi nào | Phạm vi |
| --- | --- | --- |
| Database Migrator | Thay database của self-hosted instance | Chuyển database/config/content metadata theo workflow nguồn và đích được hỗ trợ |
| Instance Migrator | Di chuyển toàn instance OrientDB sang self-hosted đích 3.90.2+ hoặc Sonatype Cloud | Hướng migration cấp instance; theo workflow và yêu cầu phiên bản riêng |

Quy tắc chọn ở mức tổng quan:

- Nguồn OrientDB muốn self-hosted target 3.90.2 trở lên: xem Instance Migrator theo tài liệu hiện hành.
- Nguồn OrientDB muốn Sonatype Cloud: xem Instance Migrator.
- Thay database trong self-hosted deployment đích khác: xem Database Migrator và ma trận version hỗ trợ.

Không trộn command, parameter hoặc assumptions của hai migrator. Đọc trang “What to Choose — Instance Migrator or Database Migrator” và release package đi cùng version nguồn/đích trước khi chạy.

### 7.1. Hướng Database Migrator: Pro và Community

Với đường Database Migrator trên Nexus 3.70.x:

- Nexus Repository Pro có thể migrate trực tiếp từ OrientDB sang PostgreSQL theo quy trình được hỗ trợ.
- Community Edition cần chuyển OrientDB sang H2 trước; hỗ trợ migrate Community từ H2 sang PostgreSQL có từ các release sau 3.77.0.
- Sonatype khuyến nghị PostgreSQL cho production deployments.

Điều kiện edition/version này áp dụng cho đường migration được tài liệu chỉ định; không suy rộng sang mọi đường Instance Migrator hoặc mọi target plan. Xác nhận license và support entitlement trước khi chọn.

## 8. Lộ trình chuẩn bị trước migration

Đối với đường Database Migrator legacy, các bước tổng quan thường bắt đầu ở phiên bản cuối hỗ trợ OrientDB:

1. Xác nhận instance hiện chạy ổn định và backup có thể đọc/khôi phục.
2. Upgrade trong nhánh OrientDB lên Nexus 3.70.5 theo upgrade instructions.
3. Khởi động 3.70.5 và kiểm tra repository, login, download và publish trước migration.
4. Giữ Java 8/11 trong bước này; không chuyển sang Java 17 trước khi OrientDB được loại bỏ.
5. Tạo backup và sao chép bộ backup sang filesystem/location độc lập.
6. Chọn Database Migrator hoặc Instance Migrator theo target và support matrix.
7. Rehearse với bản copy của data directory/blob store trong môi trường cô lập.

Sonatype khuyến nghị nâng source OrientDB lên 3.70.5 trước khi chạy migrator hiện hành. Đừng chạy migrator mới trên một phiên bản OrientDB cũ hơn mà không có chỉ dẫn hỗ trợ cụ thể.

### 8.1. Backup database OrientDB cho Database Migrator

Trong workflow Database Migrator, task `Admin - Export Database for backup` tạo các file mà migrator sử dụng, ví dụ:

~~~text
component-<timestamp>.bak
config-<timestamp>.bak
security-<timestamp>.bak
~~~

Sao chép backup sang vị trí làm việc độc lập. Đồng thời backup blob stores, configuration, secrets/certificates theo quy trình backup được hỗ trợ; bộ backup database metadata không thay thế backup blob content.

Kiểm tra dung lượng đủ cho file backup, extraction, database đích và log migrator. Ước lượng heap/memory/disk theo kích thước thật; ví dụ heap trong tài liệu Sonatype không phải cấu hình phù hợp cho mọi instance.

### 8.2. Health check OrientDB

Database Migrator có tham số `--healthcheck` để kiểm tra một số dạng corruption trong component và asset classes. Đây là kiểm tra riêng; khi dùng tham số này, migration không diễn ra.

Sonatype lưu ý tùy chọn này từng gây lỗi khi chạy trên các file OrientDB `*.bak`; không dùng `--healthcheck` trực tiếp trên các file backup theo cảnh báo tài liệu. Làm theo hướng dẫn đúng input/source và lưu output để đội migration đánh giá.

## 9. OrientDB sang H2: luồng Database Migrator

Đây là luồng legacy/self-hosted được mô tả ở mức khái quát; version của migrator và source phải khớp tài liệu Sonatype:

~~~mermaid
flowchart TD
    A["OrientDB source trên 3.70.5"] --> B["Export backup + backup blob stores"]
    B --> C["Stop Nexus"]
    C --> D["Run Database Migrator --migration_type=h2"]
    D --> E["Place generated nexus.mv.db in data-dir/db"]
    E --> F["Enable nexus.datastore.enabled=true"]
    F --> G["Start cùng Nexus version source"]
    G --> H["Complete post-migration tasks"]
    H --> I["Validate repositories, auth, download and publish"]
    I --> J["Only then upgrade to supported release"]
~~~

Command shape minh họa theo tài liệu; phải dùng package migrator đúng version, OpenJDK và tham số bộ nhớ đã được sizing cho instance:

~~~bash
java -Xmx16G -Xms16G -XX:+UseG1GC \
  -XX:MaxDirectMemorySize=28672M \
  -jar nexus-db-migrator-<version>.jar \
  --migration_type=h2
~~~

File output `nexus.mv.db` được đặt trong `$data-dir/db` theo quy trình. Cấu hình `$data-dir/etc/nexus.properties` được bổ sung:

~~~properties
nexus.datastore.enabled=true
~~~

Đây là minh họa cho luồng OrientDB-to-H2; không chạy nguyên văn nếu chưa xác minh file backup, migrator version, Java runtime, working directory và data directory. Dừng Nexus theo hướng dẫn trước khi thay database file.

## 10. OrientDB sang PostgreSQL: điều kiện và lưu ý

PostgreSQL target cần được provision trước:

- Database với encoding UTF8.
- User database có quyền ownership cần thiết theo yêu cầu Nexus.
- Schema và grants nếu DBA tạo database không kèm schema.
- PostgreSQL connectivity, firewall, TLS và backup/PITR policy.
- `pg_trgm` extension/module theo system requirements của Nexus version đích.
- Connection pool sizing theo tải và tài liệu support.

Ví dụ PostgreSQL property file minh họa (không chứa credential thật):

~~~properties
username=<postgres_user>
password=<secret_from_vault>
jdbcUrl=jdbc:postgresql://<database-host>:<port>/nexus
~~~

Với Database Migrator OrientDB-to-PostgreSQL, Sonatype mô tả cấu hình `nexus-store.properties` dưới `$data-dir/etc/fabric/` và lệnh migration với `--migration_type=postgres` cùng `--db_url`. Cần dùng đúng cú pháp/escaping và bảo vệ password; không để JDBC URL có secret trong shell history, process listing hoặc log chia sẻ.

~~~bash
java -Xmx16G -Xms16G -XX:+UseG1GC \
  -XX:MaxDirectMemorySize=28672M \
  -jar nexus-db-migrator-<version>.jar \
  --migration_type=postgres \
  --db_url="jdbc:postgresql://<db-host>:5432/nexus?user=<db-user>&password=<secret>"
~~~

Đây là shape tham khảo từ hướng dẫn của Sonatype, không phải lệnh production copy/paste. Dùng secret handling phù hợp và xác nhận có cần JVM export option cho Java 11 legacy hay không. Sau migration phải khởi động Nexus ở cùng version trước migration để hoàn tất post-migration tasks; chỉ upgrade sau khi các tác vụ đó đã hoàn thành.

## 11. Instance Migrator: migration ở cấp instance

Instance Migrator là đường lựa chọn khác Database Migrator khi cần di chuyển toàn instance OrientDB tới:

- Self-hosted Nexus Repository target 3.90.2+ theo trang upgrade path.
- Sonatype Cloud.

Release notes 3.70.5 giới thiệu Instance Migrator hỗ trợ chuyển từ OrientDB 3.70.5 sang các nền tảng đích này mà không cần service interruption theo phạm vi và điều kiện công bố. Không suy ra downtime bằng không cho mọi topology, plugin, external integration hoặc cách cutover; cần đọc operational behavior, prerequisites, network/credential requirements và validation plan của tool.

Trước khi chọn Instance Migrator:

1. Xác định source 3.70.5 và điều kiện license/support.
2. Xác nhận target version/Cloud destination thuộc ma trận hỗ trợ.
3. Inventory toàn bộ repository, blob stores, identities, realms và plugins.
4. Đọc quy trình configure/run/operational behavior của migrator.
5. Test với dữ liệu tương đương production và đo thời gian/ảnh hưởng thật.
6. Chuẩn bị cutover, DNS/client endpoint, rollback và acceptance matrix.

Không dùng Database Migrator command trong workflow Instance Migrator. Đây là hai công cụ khác phạm vi, packaging và operational behavior.

## 12. Post-migration tasks là một phần bắt buộc

Ngay cả khi Nexus đã khởi động, migration chưa được coi là xong cho tới khi post-migration tasks hoàn thành.

Sonatype mô tả các tác vụ như:

- Rebuild repository browse.
- Rebuild repository search.
- Rebuild Helm metadata khi sử dụng format này.
- Một số bước normalize component/version và chuyển blob-store metrics sang datastore mới.

Các state có thể xuất hiện trong task log gồm:

~~~text
repository.rebuild-index
create.browse.nodes
repository.yum.rebuild.metadata
component.normalize.version
repository.metrics.blob.size.copy
file.blobstore.metrics.datastore.migration
~~~

**Không restart instance khi browse/search rebuild và các post-migration tasks còn chạy.** Restart ở thời điểm này có thể làm hỏng browse/search index hoặc kéo dài thời gian recovery.

Giữ Nexus ở trạng thái bảo trì có kiểm soát; không mở toàn bộ consumer/publisher traffic chỉ vì login UI đã thành công.

## 13. Các thay đổi kiến trúc và feature cần đánh giá

Migration database có thể làm thay đổi hành vi hoặc feature availability:

| Hạng mục | Điều cần xem xét |
| --- | --- |
| Legacy HA-C | Không được hỗ trợ với PostgreSQL; đánh giá target resilient/HA architecture |
| Community formats | Không được hỗ trợ trên PostgreSQL theo tài liệu hiện hành; xác định thay thế/migration plan |
| Bower | Format đã bị loại bỏ |
| External plugins | Plugin truy cập database hoặc repository internals cần bản tương thích PostgreSQL |
| Backup/restore | OrientDB backups không tương thích PostgreSQL; phải xây quy trình backup mới |
| Custom scripts | Script đọc OrientDB files/API nội bộ có thể hỏng |
| Search/browse | Cần đợi rebuild hoàn tất và test lại API/UI/client |
| Metrics/identity | Bảo đảm node ID, metrics và integrations được chuyển theo hướng dẫn |

Không chỉ kiểm tra package tải được. Kiểm tra cả repository type, plugin function, task schedule, authentication realm, permissions, search/browse API, backup jobs, monitoring và HA behavior.

## 14. Rollback và giới hạn của việc quay lại OrientDB

Database migration được Sonatype mô tả là một chiều và không phá hủy database OrientDB gốc trong bước migrator; source database còn lại có thể là recovery point. Tuy nhiên, sau khi Nexus mới được start, database và blob store bắt đầu diverge khi có upload/delete/metadata change.

Do đó:

- Không xem việc còn thư mục OrientDB cũ là rollback hoàn chỉnh.
- Nếu muốn quay lại, cần dừng Nexus và khôi phục blob stores từ backup tương ứng với OrientDB recovery point theo hướng dẫn Sonatype.
- Các artifact đã upload/delete sau cutover có thể không tồn tại ở recovery point cũ.
- Không merge database mới với blob store cũ bằng thao tác filesystem tự phát.
- Cần định nghĩa RPO, thời gian rollback window, và cách xử lý write traffic trong lúc cutover.

~~~mermaid
flowchart TD
    A["Pre-migration backup: OrientDB + blob stores"] --> B["Migrator tạo target DB"]
    B --> C["Start target Nexus"]
    C --> D{"Có ghi/xóa sau cutover?"}
    D -->|Chưa| E["Rollback có thể dùng recovery point cũ theo runbook"]
    D -->|Rồi| F["DB và blob store đã diverge"]
    F --> G["Stop target + restore blob stores phù hợp với OrientDB backup"]
    G --> H["Revert config/start legacy version và reconcile theo hướng dẫn"]
~~~

Rollback phải được rehearsal trước production và có quyết định rõ ràng về traffic freeze/write handling. Khi database target đã nhận giao dịch thật, quay lại OrientDB đòi hỏi phục hồi đồng bộ từ backup, không đơn thuần xóa một property và restart.

## 15. Quy trình tiếp quản và migration an toàn

Runbook đề xuất cho đội nhận bàn giao:

1. **Discover:** xác định Nexus/OrientDB/Java version, data directory, database và blob stores.
2. **Contain risk:** hạn chế exposure, admin access và thay đổi không cần thiết trong thời gian đánh giá.
3. **Inventory:** repository/format, plugins, realms, tasks, clients, HA và integrations.
4. **Assess:** kiểm tra corruption, backup validity, dung lượng, feature compatibility và edition constraints.
5. **Choose path:** Database Migrator hay Instance Migrator, H2 hay PostgreSQL/Cloud.
6. **Rehearse:** chạy trên bản sao dữ liệu tương đương production; đo duration, failure mode và resource usage.
7. **Freeze/change window:** dừng hoặc hạn chế write traffic theo runbook của migrator.
8. **Backup:** lưu OrientDB export, blob stores, configuration, secrets và recovery evidence ở location độc lập.
9. **Migrate:** chạy đúng migrator/package/version/Java theo tài liệu Sonatype.
10. **Post tasks:** đợi browse/search/metadata/index/metrics migrations hoàn tất; không restart giữa chừng.
11. **Validate:** login, auth, permissions, repository Online, download, publish canary, checksum và client workflows.
12. **Upgrade:** chỉ sau khi migration và validation tasks đạt; tuân theo Java/version compatibility matrix.
13. **Cutover:** mở traffic theo giai đoạn, theo dõi logs/metrics và giữ rollback window.
14. **Retire legacy:** chỉ archive/xóa OrientDB backup và file legacy theo retention/security policy sau khi recovery được phê duyệt.

## 16. Checklist khi tiếp quản một instance OrientDB

| Trạng thái | Kiểm tra | Bằng chứng |
| --- | --- | --- |
| ☐ | Xác nhận version 3.70.x và build cụ thể | UI/system info/startup log |
| ☐ | Xác nhận database thực sự là OrientDB | Database info/config/log |
| ☐ | Ghi Java vendor/version và launch options | Process/service/container config |
| ☐ | Xác định data directory và blob stores | Mount/path/bucket inventory |
| ☐ | Kiểm tra backup database + blob store | Backup timestamp/restore test |
| ☐ | Kiểm tra OrientDB health/corruption | Migrator healthcheck theo đúng input |
| ☐ | Inventory repository/format/group members | Repository export/list |
| ☐ | Inventory user/role/realm/anonymous | Security configuration |
| ☐ | Inventory plugins và database dependencies | Plugin matrix/vendor confirmation |
| ☐ | Kiểm tra HA-C và external integrations | Architecture diagram/runbook |
| ☐ | Chọn Database Migrator/Instance Migrator | Target/version/edition support matrix |
| ☐ | Rehearse migration trên clone | Test report/log/resource profile |
| ☐ | Chuẩn bị rollback và traffic freeze | Approved change/recovery plan |
| ☐ | Chọn owner và maintenance window | Change record |

## 17. Bài thực hành: đánh giá một Nexus legacy trước migration

**Bối cảnh:** Một đội Platform nhận bàn giao Nexus Repository 3.70.x chạy Java 11, dùng OrientDB, có Maven hosted/proxy/group, Docker hosted, LDAP và một external plugin cũ. Team muốn nâng lên một self-hosted release hiện đại.

### Nhiệm vụ A — nhận diện kiến trúc
1. Ghi version/build, edition và Java runtime đang chạy.
2. Xác nhận database engine qua thông tin runtime/cấu hình/log.
3. Xác định data directory, OrientDB files và các blob store riêng.
4. Ghi `nexus.properties`, `nexus-store.properties` nếu tồn tại nhưng che secret.
5. Vẽ sơ đồ application, database, blob store, reverse proxy và external services.

### Nhiệm vụ B — đánh giá tính tương thích
1. Inventory repository formats và group membership.
2. Xác định có format không hỗ trợ ở PostgreSQL target hay không.
3. Kiểm tra external plugin có truy cập database/internal content không.
4. Đánh giá HA-C, LDAP/SSO, service accounts và custom tasks.
5. Chọn target database và target Nexus version theo edition/license.

### Nhiệm vụ C — lập migration plan
1. Nâng source OrientDB tới 3.70.5 theo quy trình hỗ trợ.
2. Chọn Database Migrator hoặc Instance Migrator dựa trên target.
3. Xác nhận Java 8/11 trong giai đoạn OrientDB và runtime đích sau migration.
4. Lập backup/checksum inventory và clone rehearsal.
5. Ghi post-migration tasks, cutover và rollback gates.

### Nhiệm vụ D — nghiệm thu trên môi trường lab
1. Chạy migration theo runbook đã chọn.
2. Theo dõi migrator logs và post-migration tasks.
3. Xác nhận không restart khi browse/search rebuild đang chạy.
4. Kiểm tra login admin, LDAP, CI reader và publisher.
5. Download Maven/Docker artifact và so checksum/digest.
6. Publish canary vào hosted test và readback.
7. Test plugin replacement, search/browse, task, backup/restore và monitoring.

### Biên bản nghiệm thu

| Trường | Dữ liệu cần ghi |
| --- | --- |
| Source | Nexus version/build, edition, OrientDB version |
| Runtime | Java vendor/version, JVM options |
| Data | Data directory, DB size, blob stores/size |
| Features | Formats, HA-C, plugins, realms, tasks |
| Backup | Export files, blob backup, timestamp, checksum |
| Target | Migrator type, Nexus version, H2/PostgreSQL/Cloud |
| Compatibility | Unsupported formats/plugins/features and disposition |
| Migration | Tool version, command/config reference, logs, duration |
| Post tasks | Browse/search/metadata/index/metrics task results |
| Validation | Login, read/write auth, downloads, publish canary, digest |
| Rollback | Recovery point, blob restore plan, RPO/RTO |
| Approval | Service owner, platform owner, security owner, sign-off |

### Câu hỏi tự đánh giá
1. OrientDB giữ loại dữ liệu nào trong kiến trúc Nexus legacy?
2. Vì sao database backup riêng lẻ không đủ phục hồi Nexus?
3. Nexus version nào là dòng cuối hỗ trợ OrientDB?
4. Vì sao không nâng Java 17 trước khi migrate khỏi OrientDB?
5. Làm thế nào xác nhận runtime đang dùng OrientDB mà không chỉ dựa tên file?
6. Database Migrator và Instance Migrator khác nhau ở phạm vi nào?
7. Khi nào cần Instance Migrator cho self-hosted hoặc Cloud target?
8. Những giới hạn feature/plugin nào cần kiểm tra khi chuyển sang PostgreSQL?
9. Vì sao Community Edition có lộ trình PostgreSQL khác Pro ở Database Migrator legacy?
10. `--healthcheck` có tác dụng gì và có giới hạn input nào?
11. Những post-migration tasks nào phải hoàn thành trước khi upgrade tiếp?
12. Vì sao việc giữ OrientDB directory cũ không đảm bảo rollback sau khi target đã nhận write traffic?

## 18. Ghi nhớ

- **OrientDB là kiến trúc legacy của Nexus Repository 3.** Dòng 3.70.x là dòng cuối hỗ trợ; 3.71.0+ không hỗ trợ OrientDB.
- Sonatype đánh dấu OrientDB chính thức sunset ngày 9/1/2026; cần lập kế hoạch chuyển sang H2/PostgreSQL hoặc target được hỗ trợ.
- Xác minh database engine bằng runtime/config/log và deployment inventory; không thay đổi database properties trong giai đoạn nhận diện.
- Giữ Java 8/11 trong lúc nguồn còn OrientDB; Database Migrator yêu cầu OpenJDK. Chuyển Java theo target sau migration.
- Nâng nguồn tới 3.70.5 trước khi dùng migration path OrientDB hiện hành.
- Database Migrator dùng cho chuyển database của self-hosted instance; Instance Migrator phù hợp target self-hosted 3.90.2+ hoặc Sonatype Cloud theo tài liệu hiện hành.
- Pro có thể migrate trực tiếp PostgreSQL qua Database Migrator legacy; Community cần H2 trước và chỉ có đường PostgreSQL trong các release sau 3.77.0.
- Backup DB và blob store phải cùng recovery point; inventory plugin, format, HA-C, realms và scripts trước cutover.
- Post-migration browse/search/metadata/metrics tasks phải hoàn tất; không restart giữa chừng và chỉ upgrade sau đó.
- Rollback sau khi có write traffic cần khôi phục blob store tương ứng OrientDB recovery point; database cũ còn lại không tự tạo thành rollback hoàn chỉnh.

## Tài liệu tham khảo

- [Sonatype — Nexus Repository Database Options](https://help.sonatype.com/en/database-options.html)
- [Sonatype — Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html)
- [Sonatype — Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html)
- [Sonatype — What to Choose: Instance Migrator or Database Migrator](https://help.sonatype.com/en/what-to-choose-instance-migrator-or-database-migrator.html)
- [Sonatype — Nexus Repository 3.70.x Downloads with OrientDB](https://help.sonatype.com/en/orientdb-downloads.html)
- [Sonatype — Nexus Repository 3.70.0–3.70.5 Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-70-0-release-notes.html)
- [Sonatype — Reverting Back to OrientDB](https://help.sonatype.com/en/reverting-back-to-orientdb.html)
- [Sonatype — Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html)
