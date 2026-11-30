# Kiểm tra thay đổi yêu cầu Java, cơ sở dữ liệu và hệ điều hành

> **Chương:** Nâng cấp và di chuyển. **Học phần:** DEVOPS_DELIVERY_AUTOMATION_ARTIFACT_MANAGEMENT_NEXUS — học vận hành Sonatype Nexus Repository để quản lý và phân phối artifact trong chuỗi build và phát hành, bao gồm hosted/proxy/group repository, Maven, npm, Docker registry, chính sách lưu giữ, quyền truy cập, CI/CD, sao lưu và xử lý sự cố.

## 1. Bài toán: nâng version có thể đồng thời đổi runtime và database

Một đội platform đang chạy Nexus Repository 3 trên Linux, dùng Java 11 và database H2. Đội muốn nâng lên một bản Nexus mới để nhận security fixes. Nếu chỉ thay binary và restart, instance có thể không khởi động vì Java không còn được hỗ trợ, database H2 cũ chưa export/import theo quy trình, hoặc cấu hình TLS dựa vào Java truststore cũ không còn được nạp.

Trước khi nâng cấp, phải kiểm tra ba lớp tương thích:

- **Java runtime:** phiên bản Java được Nexus target hỗ trợ; runtime do package bundle hay do hệ điều hành cung cấp; JVM flags, truststore và custom provider có còn hợp lệ.
- **Database:** OrientDB/H2/PostgreSQL; schema/version; migration window; PostgreSQL extensions, owner và quyền; dung lượng và backup.
- **Operating system/platform:** OS và CPU architecture được hỗ trợ; file descriptor limit; quyền process user; filesystem và container memory/storage constraints.

Ba lớp này liên kết với nhau. Ví dụ Nexus 3.71+ không hỗ trợ OrientDB và cũng không chạy Java 8/11; chuyển khỏi OrientDB vì thế cần thực hiện migration database trước khi chuyển runtime theo trình tự Sonatype. Nexus 3.87+ mặc định dùng bundled Java 21 trong official installer/image; khi chuyển sang runtime mới, Java truststore cũ không được tự động tái sử dụng.

Sau bài này, người học có thể:

1. Lập compatibility inventory cho source và target Nexus.
2. Chọn đúng Java runtime theo database và Nexus version.
3. Phân biệt bundled Java với external/system Java.
4. Xác định đường đi khi dùng OrientDB, H2 hoặc PostgreSQL.
5. Kiểm tra PostgreSQL version, pg_trgm, owner và schema permissions.
6. Kiểm tra hệ điều hành, kiến trúc CPU, service account, file descriptors và filesystem.
7. Phát hiện breaking changes liên quan Java truststore, Jetty, S3 SDK và metadata tasks.
8. Thực hiện rehearsal, backup, cutover và post-upgrade validation có tiêu chí rõ ràng.

Thông tin version trong bài được đối chiếu tài liệu Sonatype hiện hành tại ngày 30/11/2026. Trước mỗi change, đối chiếu lại Java Compatibility Matrix, Upgrade Paths và release notes của đúng target release.

## 2. Lập compatibility inventory trước khi chọn target

Không bắt đầu bằng việc tải installer mới. Trước tiên ghi lại trạng thái hiện tại:

| Nhóm | Thông tin cần thu thập | Nguồn kiểm tra |
| --- | --- | --- |
| Nexus | Version đầy đủ, build, edition, deployment type | About/System Information, release record |
| Java | Java vendor/version, bundled hay external JVM, JVM flags | Startup log, process command, runtime settings |
| Database | OrientDB/H2/PostgreSQL, version, schema, database size | Data Store settings, database config, DBA |
| PostgreSQL | Server version, pg_trgm, owner, schema/search_path, TLS | PostgreSQL catalog/config và DBA |
| OS | Distribution/name, release, kernel, package/runtime dependencies | OS inventory |
| CPU | x86-64 hay ARM64, virtualized/containerized | Host/node metadata |
| Process | Service user, shell, UID/GID, ulimit/file descriptors | Service manager/OS |
| Storage | Data directory, blob stores, filesystem/mount, free bytes/inodes | OS/storage console |
| Network/TLS | Proxy, LDAP, SAML, remote registries, certificates/keystores | Nexus/IdP/proxy config |
| Extensions | Plugins, scripts, custom Jetty files, JVM options | Change inventory |
| Integrations | CI clients, REST API consumers, monitoring/exporters | Integration catalog |

Ghi cả người sở hữu từng thành phần và người xác nhận tương thích. Một bảng inventory cần thể hiện **current state**, **target state**, **evidence**, **action required** và **owner**; tránh ghi chung chung như “Java mới hơn” hoặc “PostgreSQL đã cài”.

### 2.1. Tìm Java thực sự mà Nexus đang chạy

Lệnh java -version của shell có thể trả về Java khác với runtime của Nexus service. Nexus có thể chạy Java bundle trong distribution hoặc bị override bằng biến/cấu hình external JVM.

Linux, kiểm tra process và startup log:

```bash
ps -ef | grep '[j]ava'
jcmd -l
grep -iE 'java home|java version|jdk|jre' /path/to/nexus-data/log/nexus.log
```

Windows PowerShell, kiểm tra process command line:

```powershell
Get-CimInstance Win32_Process |
  Where-Object { $_.Name -match '^java(w)?\.exe$' } |
  Select-Object ProcessId, ExecutablePath, CommandLine
```

Đường dẫn data directory và quyền thực thi phụ thuộc deployment. Các lệnh là ví dụ inventory, không thay đổi service.

### 2.2. Xác nhận database, không suy luận từ tên file

Với Nexus Repository 3 dùng H2/PostgreSQL, cấu hình data store mới có thể bật qua nexus.datastore.enabled=true trong file nexus.properties. PostgreSQL còn có JDBC URL/config riêng. Với instance cũ dùng OrientDB, phải kiểm tra trạng thái database từ cấu hình và log. Không suy luận database chỉ từ dung lượng thư mục db hoặc sự tồn tại của file.

Không chỉnh database flag chỉ để “thử” khởi động target. Việc chuyển database có quy trình riêng, phải hoàn tất khi Nexus đã dừng và có backup hợp lệ.

## 3. Java Runtime Compatibility Matrix

Theo Java Runtime Compatibility Matrix của Sonatype:

| Database / Nexus version | Java 8 | Java 11 | Java 17 | Java 21 |
| --- | --- | --- | --- | --- |
| Nexus trên OrientDB | 3.0.0–3.70.x | 3.67.0–3.70.x | Không hỗ trợ | Không hỗ trợ |
| Nexus trên H2/PostgreSQL | 3.31.0–3.70.x | 3.67.0–3.70.x | 3.69.0–3.86.x | 3.87.0 trở lên |

Đây là ma trận external/system Java. Với installer và image chính thức từ Nexus 3.87.0 trở lên, Sonatype bundle Java 21; thông thường không cần cài hoặc nâng system Java riêng cho tiến trình Nexus. Nếu đặt APP_JAVA_HOME hoặc INSTALL4J_JAVA_HOME_OVERRIDE, dùng custom JVM hoặc có startup wrapper thay thế runtime, phải kiểm tra external Java thật sự đang được chọn.

### 3.1. Ranh giới version phải nhớ

- Nexus 3.70.x là nhánh cuối hỗ trợ OrientDB.
- Nexus 3.70.x là nhánh cuối còn hỗ trợ Java 8 và Java 11.
- Nexus 3.71.0 trở lên không hỗ trợ OrientDB, Java 8 hoặc Java 11.
- Nexus 3.69.0 là mốc đầu tiên hỗ trợ Java 17 cho H2/PostgreSQL và có task export H2 SQL cần dùng trong đường nâng cấp H2 cũ.
- Nexus 3.87.0 trở lên dùng Java 21 theo official package và runtime bundle mặc định.

Vì vậy, một instance OrientDB trên Java 8/11 không thể nhảy thẳng lên Nexus 3.87+ bằng cách đổi application directory. Phải nâng source tới phiên bản trung gian phù hợp, migrate database, sau đó chuyển runtime và tiếp tục upgrade theo tài liệu Sonatype.

### 3.2. Bundled Java và external Java

| Cách triển khai | Điều cần kiểm tra |
| --- | --- |
| Official installer/image từ 3.87+ | Xác nhận service dùng bundled Java 21; không cần chỉ nâng system Java nếu không được override |
| Distribution cũ | Xác định Java external theo ma trận đúng Nexus version |
| External JVM override | Kiểm tra đường dẫn, vendor, version, architecture và flags |
| Custom JVM options | So sánh nexus.vmoptions với file mới; loại bỏ flag không còn hợp lệ |
| JVM agent/provider | Xác minh agent, monitoring, crypto provider và TLS behavior với Java target |

Metrics do JVM export qua Metrics API/Prometheus có thể thay đổi giữa các phiên bản Java. Sau nâng cấp runtime, kiểm tra dashboard, query và alert để không hiểu sai khi metric name/type thay đổi.

### 3.3. Java truststore khi lên 3.87+

Nexus 3.87.x và các bản sau dùng bundled Java 21. Default Java truststore từ installation trước không được tự dùng lại. Nếu đã import CA nội bộ vào truststore của Java cũ để truy cập:

- Maven/npm/Docker remote proxy qua HTTPS.
- LDAP/LDAPS.
- SAML/IdP hoặc endpoint HTTPS nội bộ.
- SMTP/API/backend có certificate chain riêng.

thì phải cấu hình lại certificate trong runtime mới hoặc cung cấp truststore phù hợp theo khuyến nghị Sonatype. Trước cutover, lập danh sách CA/alias/endpoint đang được tin cậy; sau upgrade, test TLS handshake đến từng dependency. Không copy cả truststore cũ một cách mù quáng vì có thể mang theo CA không còn được tin cậy.

## 4. Database compatibility và đường migration

Nexus Repository hiện hỗ trợ database embedded H2 và external PostgreSQL. OrientDB là database legacy, đã kết thúc hỗ trợ sau nhánh 3.70.x. Lựa chọn database ảnh hưởng upgrade path, deployment scale, backup và availability.

### 4.1. H2

H2 phù hợp workload nhỏ theo giới hạn Sonatype hiện hành; H2 deployments không hỗ trợ container-based deployments theo System Requirements. Sonatype nêu giới hạn embedded H2 tới 200.000 requests/ngày hoặc 100.000 components; workload vượt các giới hạn này không được hỗ trợ.

H2 thay đổi major version trong Nexus 3.70/3.71 upgrade path:

- Các bản Nexus trước dùng H2 1.x.
- Nexus 3.70 trở đi yêu cầu H2 2.x.
- Với H2 cũ, cần export SQL ở Nexus 3.69.0 trước khi nâng cấp và import theo quy trình được hỗ trợ.
- Import upgraded H2 database chỉ được hỗ trợ trong Nexus 3.70.0–3.87.1; phải hoàn thành import trước khi nâng cấp vượt mốc này.

Không để file SQL export hoặc backup ZIP nhạy cảm ở vị trí có quyền đọc rộng. Tài liệu Sonatype yêu cầu xóa các file migration/backup tạm sau khi xác minh hoàn tất theo đúng quy trình, nhưng giữ file database đang hoạt động.

### 4.2. PostgreSQL

Sonatype khuyến nghị external PostgreSQL cho deployment production phù hợp. Kiểm tra:

- PostgreSQL server đang ở version còn được PostgreSQL community hỗ trợ.
- Nexus và PostgreSQL có kết nối low-latency; nếu là cloud DB, Nexus node nên ở cùng region.
- Database user của Nexus là owner của database; upgrade/schema change cần owner privileges.
- Module pg_trgm đã được cài trước upgrade; thiếu module có thể làm upgrade thất bại.
- Schema, CREATE/USAGE permission và search_path đúng nếu dùng schema riêng.
- TLS, connection pool, backup/PITR và restore rehearsal đã được DBA xác nhận.

Nexus không hỗ trợ PostgreSQL active/active cluster. Mô hình hai node trong sizing reference của Sonatype là writer và read node phục vụ failover/backup nhanh hơn, không phải hai writer active/active.

### 4.3. OrientDB

OrientDB chỉ được hỗ trợ tới Nexus 3.70.x. Trình tự cấp cao:

1. Giữ runtime Java 8 hoặc 11 trong giai đoạn OrientDB.
2. Nâng instance OrientDB tới bản 3.70.x phù hợp, thường là 3.70.5 theo migration guide.
3. Dừng Nexus và tạo/kiểm chứng backup đầy đủ.
4. Chọn migrator phù hợp (Database Migrator hoặc Instance Migrator) theo target/deployment.
5. Migrate sang H2 hoặc PostgreSQL theo entitlement và target version.
6. Xác minh database mới và hoàn thành post-migration tasks.
7. Chuyển Java sang runtime được target hỗ trợ.
8. Tiếp tục upgrade Nexus theo normal upgrade path.

Sonatype mô tả Community Edition phải chuyển OrientDB sang H2 trước; chuyển sang PostgreSQL chỉ khả dụng sau khi nâng lên release hỗ trợ (3.77.x trở lên theo hướng dẫn hiện hành). Pro có thể chuyển trực tiếp sang PostgreSQL trong workflow hỗ trợ. Kiểm tra entitlement của instance trước khi lập lịch.

### 4.4. Tóm tắt quyết định database

| Current database | Target | Đường đi chính | Rủi ro cần kiểm tra |
| --- | --- | --- | --- |
| OrientDB | H2 | Nâng tới 3.70.x → backup/export → migrator → H2 → Java target → upgrade | Java 8/11 chỉ dùng trong giai đoạn Orient; không lên 3.71+ khi còn OrientDB |
| OrientDB | PostgreSQL | Nâng tới 3.70.x → Pro entitlement/migrator → PostgreSQL → Java target → upgrade | License, PostgreSQL owner/schema/pg_trgm, migrator resources |
| H2 1.x | H2 2.x | Nexus 3.69 export SQL → Java 17 nếu cần → 3.70–3.87.1 import → verify → upgrade | Cửa sổ import kết thúc ở 3.87.1 |
| H2 | PostgreSQL | Backup H2 → dừng Nexus → Database Migrator → PostgreSQL → post-migration tasks | RAM/disk migrator, schema, owner, pg_trgm |
| PostgreSQL | PostgreSQL | Backup/PITR verified → normal Nexus upgrade → schema upgrade | Java matrix, pg_trgm, ownership, DB support |

## 5. Yêu cầu và tương thích PostgreSQL

### 5.1. Kiểm tra PostgreSQL version

Sonatype yêu cầu dùng phiên bản PostgreSQL vẫn được PostgreSQL project hỗ trợ. Không dùng một version đã end-of-life chỉ vì Nexus cũ từng chạy được với nó. Kiểm tra compatibility với target Nexus và version policy của DBA.

SQL inventory ví dụ:

```sql
SELECT version();
SHOW server_version;
SELECT extname, extversion
FROM pg_extension
WHERE extname = 'pg_trgm';
```

Chạy query ở database/schema đúng theo quyền DBA; query kiểm tra không thay thế việc cài extension nếu chưa có.

### 5.2. Xác nhận pg_trgm

Nexus Repository 3 dùng PostgreSQL yêu cầu pg_trgm. Trên một số distribution Linux, extension này không được cài mặc định. Nếu thiếu, migration/upgrade có thể thất bại khi thực hiện schema/index operations.

DBA cần:

1. Kiểm tra extension có sẵn trong PostgreSQL installation.
2. Tạo extension trong database Nexus bằng quyền phù hợp.
3. Xác nhận owner và schema chứa extension.
4. Chạy upgrade rehearsal để phát hiện lỗi permission/index trước production.

Lệnh SQL minh họa, chỉ chạy sau khi DBA duyệt:

```sql
CREATE EXTENSION IF NOT EXISTS pg_trgm;
```

### 5.3. Database owner và schema

Nexus database user cần là owner của database theo System Requirements vì upgrade và schema changes cần owner privileges. Nếu DBA tạo schema riêng:

```sql
CREATE SCHEMA nexus AUTHORIZATION nexus_user;
GRANT USAGE, CREATE ON SCHEMA nexus TO nexus_user;
ALTER ROLE nexus_user SET search_path TO nexus;
```

Đây là ví dụ cần DBA điều chỉnh theo naming, role và quyền thực tế. Đừng dùng superuser làm runtime credential của Nexus nếu không cần. Phân biệt quyền quản trị cấp database trong quá trình provision với credential service account dùng lâu dài.

## 6. Kiểm tra hệ điều hành, CPU architecture và process limits

### 6.1. Operating systems được hỗ trợ

System Requirements Sonatype hiện liệt kê:

- Linux.
- Windows.
- macOS.

Sonatype không kiểm thử hoặc hỗ trợ các operating system khác. Việc một Linux distribution có thể chạy Java không tự chứng minh distribution/version đó được Sonatype support. Ghi rõ OS name/release/kernel và đối chiếu package/deployment method được công bố.

### 6.2. CPU architecture

Tài liệu Download hiện hành liệt kê:

| OS | Architecture được liệt kê |
| --- | --- |
| Linux | x86-64 và AArch64 (ARM64) |
| macOS | x86-64 và AArch64/Apple silicon |
| Windows | x86-64 |

Kiểm tra kiến trúc binary/image và host node. Không chạy distribution x86-64 trên ARM thông qua emulation rồi coi là cấu hình được hỗ trợ nếu tài liệu không xác nhận.

### 6.3. Dedicated process user và không chạy bằng root

Sonatype khuyến nghị mỗi process riêng dùng dedicated operating system account và Nexus Repository không chạy bằng root. User chạy Nexus phải có shell hợp lệ và quyền cần thiết với installation/data directory.

Kiểm tra:

Linux:

```bash
id nexus
getent passwd nexus
ulimit -n
ulimit -u
findmnt /nexus-data
df -h /nexus-data
df -i /nexus-data
```

Windows PowerShell:

```powershell
Get-CimInstance Win32_Service |
  Where-Object { $_.Name -match 'nexus' } |
  Select-Object Name, StartName, State, PathName
```

Các path và service name là ví dụ. Xác minh process user thực tế; không đổi owner/ACL đệ quy trên production nếu chưa có change plan.

### 6.4. File descriptor limits

Nexus dùng nhiều file handles hơn default limit của Linux/macOS. Một số container platform như Amazon ECS có thể override default limit ở container. Khi cạn file descriptors, repository có thể không mở file/socket và có nguy cơ ảnh hưởng dữ liệu.

Trước upgrade:

- Đọc open-files limit của user/service thực tế.
- Kiểm tra container ulimit và PID limit nếu chạy container.
- Đối chiếu với hướng dẫn Adjusting the File Handle Limits của Sonatype.
- Xác nhận limit sau khi service restart, không chỉ trong shell login của admin.

### 6.5. Disk và filesystem

Sonatype yêu cầu luôn có ít nhất 4 GB disk space khả dụng; nếu thấp hơn, database có thể chuyển read-only. Ngoài application directory còn có data directory, database, blob stores, logs, temp files và backup/migration workspace.

Phân biệt:

- Embedded data/database cần storage phản hồi nhanh, ưu tiên local disk.
- Blob storage cần dung lượng cao và độ phản hồi phù hợp workload.
- Backup/migrator cần khoảng trống tạm riêng, có thể lớn hơn database directory nhiều lần.
- Đếm cả inode, mount read-only, quota và object-store lifecycle.

Không đặt backup và dữ liệu đang hoạt động cùng một filesystem nhỏ rồi cho rằng đã có recovery path độc lập.

## 7. Thay đổi nền tảng có thể ảnh hưởng integration

### 7.1. S3-compatible blob store từ Nexus 3.87.x

Từ Nexus 3.87.x, AWS SDK cho S3 blob store chuyển từ SDK for Java 1.x sang 2.x. Thay đổi này đặc biệt quan trọng với non-AWS S3-compatible storage (Ceph, MinIO hoặc dịch vụ tương thích khác). Trước upgrade:

- Xác nhận endpoint/service tương thích AWS SDK for Java 2.x.
- Kiểm tra path-style/virtual-host-style, signing, region và TLS.
- Kiểm tra custom endpoint, proxy, credentials và bucket policy.
- Rehearse upload/download/delete/compact trên bucket test.
- Ghi version SDK/client và kết quả chứng minh tương thích từ storage vendor.

Không kết luận chỉ vì storage tự nhận là S3-compatible. SDK version mới có thể gửi request hoặc xử lý lỗi khác so với SDK cũ.

### 7.2. Jetty và custom configuration

Nexus 3.78.0 loại bỏ module jetty-rewrite khi chuyển sang Jetty 12. Nếu instance có chỉnh Jetty config ngoài hỗ trợ chính thức, hãy rà soát file etc/jetty và custom rewrite rules trước upgrade. Tìm owner và mục đích từng thay đổi; test reverse proxy/context path/TLS/redirect trên staging.

So sánh file cấu hình cũ với distribution mới; không copy toàn bộ thư mục etc cũ đè lên bản mới. Giữ các cấu hình được hỗ trợ, port, path và JVM options theo tài liệu target version.

### 7.3. Certificates và integrations

Với target 3.87+:

- Reimport/rehydrate CA được tổ chức tin cậy trong bundled Java 21 runtime theo hướng dẫn.
- Test proxy repository fetch qua HTTPS.
- Test LDAP/LDAPS bind và group lookup.
- Test SAML/OIDC redirect, callback và certificate chain.
- Test outbound webhooks, SMTP hoặc integration dùng TLS nếu có.
- Kiểm tra client certificate và custom truststore path.

Một Nexus có thể khởi động thành công nhưng proxy repository không fetch được vì thiếu CA. Đây là lý do validation phải bao gồm các integration, không dừng ở HTTP 200 của UI.

### 7.4. Metadata và task sau nâng cấp

Một số mốc upgrade cần chạy task rebuild metadata:

| Mốc target | Việc cần kiểm tra |
| --- | --- |
| 3.41+ | Rebuild PyPI metadata theo hướng dẫn upgrade |
| 3.48+ | Rebuild APT, Helm và YUM metadata cho từng repository tương ứng |
| 3.85+ | Chạy Repair – Rebuild repository search; search có thể thiếu/sai kết quả cho đến khi hoàn tất |

Kiểm tra upgrade path đầy đủ từ source version tới target; có thể có nhiều mốc cùng áp dụng. Tạo danh sách task theo từng repository và lưu kết quả, không chạy task repair không liên quan.

## 8. Xây dựng compatibility matrix cho tổ chức

Một bảng tốt phải thể hiện điều kiện hiện tại và thay đổi target:

| Thành phần | Current | Target | Tương thích? | Việc cần làm | Owner/evidence |
| --- | --- | --- | --- | --- | --- |
| Nexus | 3.70.x | 3.90.x | Có điều kiện | Chọn migration/upgrade path | Platform |
| Database | OrientDB | PostgreSQL | Không trực tiếp | Migrator, pg_trgm, owner/schema | DBA |
| Java | 11 | Bundled 21 | Có điều kiện | Chuyển sau khi rời OrientDB | Platform |
| OS | Linux x86-64 | Linux x86-64 | Cùng architecture | Xác minh release, limits, mounts | Infra |
| Blob store | S3-compatible SDK v1 | SDK v2 | Chưa xác minh | Vendor test matrix | Storage |
| TLS trust | Custom Java cacerts | Bundled Java 21 trust | Không tự kế thừa | Reimport CA và test endpoint | Security |
| Custom Jetty | Rewrite module | Jetty 12 | Có breaking change | Rà soát/loại bỏ config không hỗ trợ | Platform |
| Search index | Existing | Target mới | Có task bắt buộc nếu target ≥3.85 | Rebuild repository search | Repository owner |

Từ mỗi ô “Không” hoặc “Có điều kiện”, tạo action có owner, deadline và evidence. Không dùng màu xanh chỉ vì OS/Java version “mới hơn”; version mới chỉ hợp lệ khi có trong compatibility matrix của đúng target.

## 9. Chọn upgrade path theo current database

### 9.1. Cây quyết định

```mermaid
flowchart TD
    A["Inventory Nexus, Java, DB, OS"] --> B{"Current DB?"}
    B -- "OrientDB" --> C["Remain on supported 3.70.x path"]
    C --> D["Backup and migrate to H2 or PostgreSQL"]
    D --> E["Verify migration; then move to supported Java"]
    B -- "H2 1.x" --> F["Reach 3.69 export checkpoint"]
    F --> G["Export SQL and follow supported H2 import window"]
    G --> H["Verify H2 2.x or plan PostgreSQL migration"]
    B -- "H2 2.x" --> I["Review H2 workload limits and target requirements"]
    B -- "PostgreSQL" --> J["Check server support, pg_trgm, owner/schema"]
    E --> K["Follow normal Nexus upgrade path"]
    H --> K
    I --> K
    J --> K
    K --> L["Pre-upgrade backup, install target, validate"]
```

Sơ đồ là decision aid, không thay thế detailed migration instructions. Target version, edition/license và deployment destination quyết định migrator/tool cụ thể.

### 9.2. H2 database export/import checkpoint

Đường nâng cấp embedded H2 cũ có mốc bắt buộc:

1. Nâng instance tới Nexus 3.69.0 để có task Export SQL database to script.
2. Chạy export và xác minh file nexus-<timestamp>.sql trong database directory.
3. Bảo vệ file export; hạn chế repository writes trong giai đoạn cutover để tránh thay đổi không có trong snapshot.
4. Chuyển Java theo upgrade path nếu cần.
5. Nâng lên release trong cửa sổ H2 import được hỗ trợ (3.70.0–3.87.1).
6. Xác minh database import xong, Nexus startup và chức năng repository.
7. Hoàn thành import trước khi nâng vượt 3.87.1.

Không bỏ qua mốc export vì một file H2 1.x không tự tương thích với H2 2.x.

### 9.3. Migrator prerequisites

Tài liệu Database Migrator của Sonatype nêu các điều kiện quan trọng:

- Chạy với OpenJDK; migrator không hỗ trợ Oracle JDK.
- Migration từ OrientDB yêu cầu Java 8 hoặc 11 trong bước migrator 3.70.x vì OrientDB không hỗ trợ Java 17+.
- Migrator cần tối thiểu 16 GB RAM khả dụng.
- Cần disk tạm khoảng ba lần dung lượng database directory và tối thiểu 10 GB; data-dir/db và temp directory phải đủ chỗ cho backup/extraction.
- Với PostgreSQL target, schema và user permissions phải được provision trước.
- Nexus phải được shutdown khi chạy database migration.

Đây là điều kiện riêng cho migrator, không nên suy rộng sang sizing runtime của Nexus. Đo dung lượng thực tế trước rehearsal; database lớn có thể cần nhiều tài nguyên hơn mức tối thiểu.

### 9.4. Quy tắc khôi phục

Database migration là one-way, không destructive đối với database nguồn theo tài liệu Sonatype; nhưng migrator không hỗ trợ chuyển ngược từ H2/PostgreSQL về OrientDB. Chạy migrator lần nữa có thể overwrite data ở target database.

Do đó:

- Giữ nguyên source database và backup độc lập.
- Không cho migrator ghi vào target database đang chứa dữ liệu cần giữ.
- Không chạy lại migration để “thử” nếu chưa restore target.
- Nếu cần quay lại, khôi phục source instance từ backup/snapshot theo runbook.
- Chứng minh restore hoạt động trước production cutover.

## 10. Pre-upgrade, rehearsal và cutover checklist

### 10.1. Trước khi rehearsal

1. Ghi source/target Nexus version và Java/DB/OS matrix.
2. Đọc upgrade path và release notes của mọi mốc version đi qua.
3. Ghi plugin, scripts, custom configs, JVM flags, TLS/CA và integrations.
4. Xác minh license/edition cho database migration.
5. Xác minh PostgreSQL support, pg_trgm, owner/schema, latency, backup/PITR.
6. Xác minh OS, architecture, file handles, service user và disk/inode.
7. Kiểm tra S3-compatible storage với AWS SDK 2.x nếu target từ 3.87.x.
8. Tạo backup database, data directory và blob store theo mô hình được Sonatype hỗ trợ.
9. Restore thử trong môi trường cô lập.
10. Chuẩn bị target binary/image và SHA/checksum.

### 10.2. Rehearsal

Chạy toàn bộ quy trình trên bản sao gần production:

- Cùng Nexus source version/database.
- Cùng OS/architecture và deployment model.
- Dataset/metadata tương đương.
- Cùng phương thức backup/migrator.
- Cùng target Java/Nexus package.
- Cùng cert, proxy, auth và blob store integration ở môi trường test.

Ghi thời gian backup, migration, startup, index rebuild và validation; đo thời gian downtime ước tính, không lấy thời gian happy-path nhỏ làm cam kết.

### 10.3. Cutover

1. Thông báo maintenance window và đóng băng các thay đổi cấu hình/repository.
2. Pause replication theo upgrade checklist khi áp dụng; nâng cả hai phía về cùng version trước khi resume.
3. Dừng Nexus hoàn toàn và xác nhận không còn process ghi vào data store/blob store.
4. Tạo backup/snapshot nhất quán cuối cùng.
5. Thực hiện database migration nếu có, sau đó thay application package/runtime.
6. So sánh nexus.vmoptions, etc config và service script với distribution mới.
7. Khởi động target và theo dõi startup log.
8. Chạy post-upgrade tasks bắt buộc theo version.
9. Kiểm tra repository read/write, proxy cache, auth/TLS, REST API, CI client và replication.
10. Mở traffic theo từng nhóm consumer; theo dõi metrics và log.

### 10.4. Rollback

Sonatype ghi rõ downgrade Nexus Repository version không được hỗ trợ; downgrade trực tiếp sẽ thất bại vì data directory đã được cập nhật cho cấu hình/index mới. Nếu target có vấn đề, khôi phục instance từ backup đồng bộ trước upgrade thay vì cài binary cũ lên data directory mới.

Runbook rollback cần chỉ rõ:

- Nexus target đã dừng.
- Database restore/PITR target về điểm trước cutover.
- Khôi phục data directory/configuration đúng cặp backup.
- Khôi phục hoặc remount blob store theo consistency model.
- Khởi động source version cũ với runtime tương thích.
- Xác minh artifact, repository, auth, proxy và CI consumer.
- Quyết định xử lý writes phát sinh sau cutover nếu có.

Không restore riêng database mà bỏ qua blob store hoặc ngược lại; metadata và blob content phải tương thích cùng thời điểm.

## 11. Post-upgrade validation

| Nhóm | Kiểm tra | PASS khi |
| --- | --- | --- |
| Runtime | Nexus version, Java version, JVM flags | Runtime đúng target và startup không có fatal error |
| Database | Connection, schema, pg_trgm, owner | Database query/transactions hoạt động |
| OS | Service account, file handles, filesystem | Không root, đủ limits và disk |
| UI/API | Login, status, REST API | Admin/consumer access đúng |
| Maven/npm/NuGet/PyPI | Resolve/download/publish vào test repo | Metadata và artifact hợp lệ |
| Docker/OCI | Pull/push manifest/layers | Digest và layer retrieval đúng |
| Proxy | Fetch remote HTTPS | CA/TLS và upstream hoạt động |
| LDAP/SAML/OIDC | Authentication/group mapping | Login và role mapping thành công |
| Blob store | Upload/download/delete/compact test | Storage backend tương thích và dữ liệu đọc được |
| Search | Rebuild task nếu target cần | Kết quả search đầy đủ |
| CI/CD | Pipeline read/publish | Token, client và URL tương thích |
| Monitoring | Metrics, alert, logs | Dashboard/alert nhận số liệu đúng |
| Backup | Backup target và restore test | Có recovery point đã xác minh |

Không mở toàn bộ consumer traffic chỉ vì UI đăng nhập được. Chạy synthetic transaction theo format và repository quan trọng trước.

## 12. Bài thực hành: đánh giá compatibility trước khi nâng Nexus

**Bối cảnh lab:** Instance nguồn chạy Nexus Repository 3.70.x trên Linux x86-64, Java 11, OrientDB và S3-compatible blob store. Mục tiêu là lên một Nexus release sử dụng Java 21 và PostgreSQL. Hệ thống có proxy Maven/npm, Docker hosted, LDAP và CA nội bộ.

### Thực hiện

1. **Inventory source:** ghi Nexus build, Java thực tế của process, OrientDB, OS/architecture, service user, JVM flags, blob store và integrations.
2. **Check target matrix:** mở Java Compatibility Matrix và Upgrade Paths; xác định mốc Java 21, database và package target.
3. **Database route:** xác nhận edition/license và chọn OrientDB→PostgreSQL hay OrientDB→H2 trước khi PostgreSQL migration ở release hỗ trợ.
4. **Plan source checkpoint:** nâng OrientDB tới 3.70.x patch phù hợp, giữ Java 8/11 trong bước này.
5. **Migrator capacity:** đo database directory; chuẩn bị tối thiểu 16 GB RAM khả dụng và temp disk đủ yêu cầu migrator.
6. **PostgreSQL prep:** chọn version còn được hỗ trợ, cùng region/low latency, tạo database/schema, owner và pg_trgm.
7. **OS review:** xác nhận Linux distribution, x86-64 package/image, dedicated nexus user, valid shell, file descriptor limit, disk/inode.
8. **Storage compatibility:** kiểm tra S3-compatible endpoint với AWS SDK 2.x; thử upload, download, delete trong bucket test.
9. **Java trust review:** export danh sách CA nội bộ, endpoint LDAP/proxy/SAML và chuẩn bị cấu hình trust cho bundled Java 21.
10. **Custom config review:** so sánh nexus.vmoptions, Jetty files, service scripts và custom JVM flags với target distribution.
11. **Rehearsal:** backup, chạy migrator và upgrade trên clone; ghi thời gian, logs, warnings và các post-upgrade tasks.
12. **Functional tests:** test Maven/npm/Docker, proxy fetch, LDAP, TLS, search, REST API, CI publish và metrics.
13. **Rollback drill:** khôi phục database/data/blob store về trước migration và khởi chạy source version trong môi trường cô lập.
14. **Approval:** hoàn thiện compatibility matrix với evidence và owner; chỉ cutover sau khi mọi blocker được giải quyết.

### Phiếu nghiệm thu

| Mã | Điều kiện PASS | Bằng chứng |
| --- | --- | --- |
| UP-MAT-01 | Ghi đúng Nexus source/target version | Version/build inventory |
| UP-MAT-02 | Xác định Java thực tế và runtime bundled/external | Process command/startup evidence |
| UP-MAT-03 | Java target có trong compatibility matrix | Matrix record |
| UP-MAT-04 | Database hiện tại và target được xác định | DB config/DBA confirmation |
| UP-MAT-05 | OrientDB không còn trước target 3.71+ | Migration evidence |
| UP-MAT-06 | H2 export/import checkpoint đúng version nếu áp dụng | Export/import records |
| UP-MAT-07 | PostgreSQL supported version, pg_trgm và owner/schema đạt | DBA evidence |
| UP-MAT-08 | OS và CPU architecture được hỗ trợ | OS/package compatibility |
| UP-MAT-09 | Service user, shell và file descriptors đạt | OS command output |
| UP-MAT-10 | Disk/temp capacity đủ cho migration và backup | Capacity worksheet |
| UP-MAT-11 | Java truststore/CA được kiểm thử trên target | TLS/LDAP/proxy tests |
| UP-MAT-12 | S3-compatible storage qua SDK v2 được xác minh | Storage vendor/test evidence |
| UP-MAT-13 | Custom Jetty/JVM/service config đã được review | Config diff |
| UP-MAT-14 | Backup/restore rehearsal thành công | Restore report |
| UP-MAT-15 | Cutover/rollback và post-upgrade validation có owner | Approved runbook |

**Câu hỏi tự kiểm tra:** Vì sao Nexus 3.71+ buộc rời OrientDB và Java 8/11? Java bundle từ 3.87 thay đổi điều gì? Vì sao truststore cũ không tự kế thừa? H2 1.x cần checkpoint nào trước khi import vào H2 2.x? Vì sao import H2 phải hoàn thành trước khi vượt 3.87.1? pg_trgm và database owner có vai trò gì? Vì sao Linux OS có thể chạy được nhưng vẫn chưa đủ để kết luận supported? File descriptor limit ảnh hưởng Nexus thế nào? S3-compatible storage cần test gì khi SDK đổi sang 2.x? Downgrade binary có phải rollback hợp lệ không?

Người học đạt yêu cầu khi lập được compatibility matrix có evidence cho Java, database, OS/CPU, storage và integration; chọn đúng đường migration; rehearsal được backup/restore; đồng thời giải thích được các thay đổi breaking trước khi phê duyệt cutover.

## 13. Tài liệu tham khảo chính thức

- [Sonatype — Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): pre-upgrade checklist, backup, upgrade, validation và rollback.
- [Sonatype — Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): các mốc version có procedure bắt buộc.
- [Sonatype — Upgrading to Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): rời OrientDB, Java 17/21 và H2 migration path.
- [Sonatype — Java Runtime Compatibility Matrix](https://help.sonatype.com/en/java-compatibility-matrix.html): Java compatibility theo Nexus version và database.
- [Sonatype — Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java và external runtime.
- [Sonatype — Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html): migrator prerequisites, database workflows, resources và recovery.
- [Sonatype — Nexus Repository System Requirements](https://help.sonatype.com/en/sonatype-nexus-repository-system-requirements.html): OS, architecture, database, file descriptors, memory và disk.
- [Sonatype — Download](https://help.sonatype.com/en/download.html): nền tảng và kiến trúc distribution.
