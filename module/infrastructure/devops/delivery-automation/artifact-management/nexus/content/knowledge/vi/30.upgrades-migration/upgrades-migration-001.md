# Đọc release notes, cảnh báo bảo mật và đường nâng cấp được hỗ trợ

## 1. Vì sao phải đọc tài liệu trước khi nâng cấp?

Nâng cấp Sonatype Nexus Repository tác động đến ứng dụng, database, runtime Java, cấu hình web server, repository metadata, blob store, authentication và các tích hợp CI/CD. Một phiên bản mới có thể thêm tính năng, sửa lỗi hoặc vá lỗ hổng, nhưng cũng có thể thay đổi yêu cầu Java, database schema, endpoint, truststore, task repair hay hành vi của client.

Một kế hoạch chỉ dựa trên việc tải binary mới và khởi động lại có thể dẫn đến:
- Database không còn được phiên bản đích hỗ trợ.
- H2 data chưa được export đúng quy trình hoặc đã vượt khoảng phiên bản cho phép import.
- Java runtime không tương thích.
- Certificate dùng cho proxy, LDAP hoặc SAML biến mất sau khi đổi runtime.
- Custom Jetty/HTTPS configuration không khởi động.
- Repository metadata cần rebuild nhưng chưa chạy task bắt buộc.
- Plugin hoặc script nội bộ không tương thích.
- Database migrator tạo ra metadata sai hoặc làm hỏng thao tác pull của OCI repository.
- Không thể rollback bằng cách cài lại binary cũ vì database/data directory đã được cập nhật.

Vì vậy, bước đầu tiên không phải chọn ngày bảo trì. Operator phải xác định **đường nâng cấp được Sonatype hỗ trợ từ đúng phiên bản nguồn tới phiên bản đích**, đọc mọi release note nằm trên đường đó, kiểm tra security advisory và thử quy trình trên bản sao production.

Bài học thuộc chương **Nâng cấp và di chuyển**, trong module vận hành Sonatype Nexus Repository để quản lý, phân phối và kiểm soát artifact trong build/release. Nội dung hướng dẫn cách đọc release notes, biết nơi tra advisory, nhận diện thay đổi phá vỡ tương thích, chọn migrator đúng tình huống và xây kế hoạch nâng cấp có bằng chứng.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Thu thập version, database, Java runtime, edition và deployment topology hiện tại.
2. Đọc release notes theo thứ tự từ source tới target.
3. Kiểm tra Known Issues & Upgrade Guidance và security advisories trước khi chọn target.
4. Xác định các ngưỡng nâng cấp quan trọng như Nexus 3.71, 3.81, 3.85 và 3.87.
5. Chọn Instance Migrator, Database Migrator hoặc quy trình upgrade thông thường.
6. Lập đường xử lý riêng cho OrientDB và H2 đời cũ.
7. Phân biệt upgrade ứng dụng với migration database, blob store hoặc instance.
8. Kiểm thử upgrade, lập backup/rollback strategy và nghiệm thu sau nâng cấp.

> **Lưu ý về phiên bản:** Tài liệu Sonatype được cập nhật thường xuyên. Các mốc và advisory dưới đây là ví dụ quan trọng theo tài liệu hiện hành tại thời điểm biên soạn; trước mỗi lần triển khai, phải kiểm tra trang Upgrade Paths, Release Notes, Version Status và Known Issues mới nhất của target cụ thể. Không coi ví dụ trong bài là giấy phép bỏ qua hướng dẫn cho version đang chạy.

## 2. Inventory trước khi tra đường nâng cấp

Không thể chọn đường nâng cấp nếu chưa biết chính xác instance hiện tại.

### 2.1. Thông tin cần thu thập

| Nhóm | Thông tin | Cách xác minh |
|---|---|---|
| Nexus | Version/build đầy đủ | UI/System Information, startup log hoặc API |
| Edition/license | Community/Pro/Pro+ hoặc entitlement tương ứng | UI/license và hợp đồng |
| Database | OrientDB, H2 hay PostgreSQL; phiên bản DB | Cấu hình và database administration |
| Java | Bundled hay external JVM; Java version | Startup log, service environment |
| Deployment | Standalone, Docker, Kubernetes/HA | Deployment manifest/service |
| Storage | File, S3, Azure, blob store group | Blob Stores UI và infrastructure config |
| Network | Reverse proxy, TLS termination, custom Jetty | Ingress/load balancer và files cấu hình |
| Security | LDAP, SAML, certificates, truststore, secrets | Capability/configuration inventory |
| Plugins | Plugin bên thứ ba và phiên bản | Plugin directory/inventory |
| Repositories | Format, type, count, metadata tasks | Repository inventory |
| Integrations | CI, package managers, Docker clients, REST scripts | Pipeline và application config |
| Data size | Database, blob count, blob bytes | DB/storage metrics |

Ghi lại cả thay đổi không được quản lý bằng IaC: file cấu hình sửa thủ công, certificate import vào Java truststore, script khởi động, custom JVM option, symlink, mount và environment variable của service.

### 2.2. Phân biệt install directory và data directory

Nexus có install directory chứa binary, thư viện và cấu hình đi kèm bản cài đặt; data directory chứa database, repository data và state cần được giữ. Khi nâng cấp theo kiểu archive, thông thường cài/extract bản mới ở install directory riêng, rồi cấu hình service chạy binary mới với data directory cũ theo quy trình được hỗ trợ.

Không giải nén bản mới đè lên install directory đang chạy. Không xóa data directory để “cài sạch”. Xác định chính xác đường dẫn thực tế trong service file/environment trước khi thay đổi.

### 2.3. Chốt baseline

Lưu baseline trước nâng cấp:
- Nexus version và database backend.
- Java runtime và truststore.
- Tất cả repository ID/type/format/online status.
- Blob store mapping và metrics.
- User/role/realm/capability.
- Custom configuration và plugin.
- Request rate/error/latency baseline.
- Task inventory và task results.
- Sample component/asset paths và checksums.

Baseline giúp so sánh sau nâng cấp và hỗ trợ quyết định rollback.

## 3. Đọc release notes theo đúng thứ tự

### 3.1. Không chỉ đọc release note của bản đích

Nếu nâng từ 3.70.5 lên một version mới, đọc release notes của các ngưỡng mà đường đi vượt qua, các thay đổi database/runtime và các Known Issues liên quan. Một thay đổi ở 3.81 hoặc 3.87 vẫn có thể ảnh hưởng dù version đích là 3.98.

Quy trình đọc:
1. Mở Nexus Repository Upgrade Paths.
2. Ghi tất cả version threshold nằm giữa source và target.
3. Mở hướng dẫn đặc biệt cho từng threshold.
4. Mở release notes của version đích và các release trong đường đi theo hướng dẫn.
5. Đọc Known Issues & Upgrade Guidance ở cuối release notes.
6. Tra security vulnerabilities/advisories theo product và CVE.
7. Đối chiếu database, Java, edition và deployment topology.
8. Ghi điều kiện áp dụng, task hậu nâng cấp và bằng chứng nghiệm thu.

### 3.2. Bảng trích xuất thay đổi

Khi đọc một release note, chuyển nội dung thành bảng tác động thay vì chỉ ghi chú tự do:

| Trường | Câu hỏi |
|---|---|
| Version/Build | Thay đổi xuất hiện từ release nào? |
| Breaking change | Cấu hình, API, DB hoặc client nào bị ảnh hưởng? |
| Security | Có CVE/advisory hoặc certificate trust change không? |
| Database | Có schema migration, DB version hoặc data task không? |
| Runtime | Java/JDK nào được hỗ trợ/bundled? |
| Web/Network | Jetty, HTTPS, URL parsing, proxy hoặc TLS có đổi không? |
| Repository | Format, metadata, search, browse tree có thay đổi không? |
| Operational task | Có task bắt buộc chạy sau upgrade không? |
| Known issue | Có điều kiện nào khiến target không phù hợp? |
| Mitigation | Cần chuẩn bị hoặc thay đổi gì trước/sau upgrade? |
| Validation | Test nào chứng minh thay đổi đã được xử lý? |

Mỗi dòng cần có link nguồn Sonatype hoặc CVE/advisory chính thức và owner chịu trách nhiệm.

### 3.3. Release notes và security advisory là hai nguồn khác nhau

Release notes mô tả thay đổi theo version; security advisories mô tả phạm vi ảnh hưởng, điều kiện bị tác động và cách khắc phục. Có thể một release note chỉ tóm tắt CVE trong khi advisory giải thích cấu hình cần kiểm tra.

Khi rà soát security:
- Tìm CVE theo Nexus Repository, Java/runtime, Jetty và dependency liên quan.
- Xác định affected versions và fixed versions.
- Đọc điều kiện exploitability/configuration.
- Kiểm tra mitigation/workaround nếu chưa thể nâng cấp.
- Xác định có cần rotate secret, certificate hoặc token hay không.
- Ghi thời điểm advisory được cập nhật.
- Không suy ra một version “an toàn” chỉ vì nó mới hơn version đang chạy; kiểm tra advisory và known issues của đúng release.

Nếu có nhiều CVE, ưu tiên theo exploitability, exposure, privilege requirement, impact và khả năng giảm thiểu. Việc chọn target vẫn phải tuân đường nâng cấp được hỗ trợ.

## 4. Những ngưỡng nâng cấp quan trọng cần nhận diện

Các thay đổi sau là ví dụ tiêu biểu trong lịch sử Nexus Repository 3. Chúng minh họa vì sao cần đọc upgrade path thay vì chỉ cài bản mới.

### 4.1. Nexus 3.71: bỏ OrientDB và Java 8/11

Nexus Repository 3.70.x là nhánh cuối hỗ trợ embedded OrientDB và Java 8/11. Từ 3.71.0:
- OrientDB không còn được hỗ trợ.
- Java 8 và Java 11 không còn được hỗ trợ.
- Instance dùng OrientDB phải migrate database trước khi vượt qua 3.70.x.
- H2 có thay đổi major version và cần quy trình export/import tương ứng.
- PostgreSQL deployments cần chuyển sang Java 17 khi nâng cấp sau mốc 3.70 theo hướng dẫn Sonatype.

Không nâng thẳng một instance OrientDB từ 3.70.x lên 3.71+ bằng cách thay binary. Phải hoàn thành migration sang database được hỗ trợ theo đúng công cụ/phiên bản.

### 4.2. H2 cũ: export/import và giới hạn phiên bản

H2 1.x của các release cũ không thể được xem như H2 2.x ở các release sau. Sonatype hướng dẫn:
1. Nâng instance H2 cũ lên 3.69.0 theo đường được hỗ trợ.
2. Chạy Admin - Export SQL database to script.
3. Xác minh SQL export được tạo đầy đủ trong database directory.
4. Nâng cấp Java theo yêu cầu của đường đi.
5. Nâng lên bản 3.70.x nằm trong khoảng hỗ trợ import.
6. Hoàn tất import database đã export trước khi vượt ra ngoài khoảng phiên bản import được hỗ trợ.

Tài liệu hiện hành ghi import database H2 đã nâng cấp chỉ được hỗ trợ trên Nexus 3.70.0–3.87.1 và phải hoàn tất trước khi nâng vượt khoảng này. Không trì hoãn bước import rồi tiếp tục nâng tới version mới hơn.

Với database H2 lớn, cần xem xét giới hạn và khuyến nghị migrate sang PostgreSQL; không coi embedded H2 là lựa chọn phù hợp cho mọi production workload.

### 4.3. Nexus 3.78 và 3.81: Jetty thay đổi

Các mốc cần review:
- 3.78.0 loại bỏ module jetty-rewrite; các custom rewrite trong Jetty config cần được rà soát.
- 3.81.0 chuyển từ Jetty 9 sang Jetty 12.
- Custom Jetty configuration, HTTPS phục vụ trực tiếp bởi Nexus và custom request log có thể cần cập nhật.
- Metric key Dropwizard liên quan Jetty đổi tên; dashboard/parser cần sửa.

Nếu TLS được terminate tại reverse proxy, vẫn phải kiểm tra cấu hình proxy, forwarded headers, URI/context path và health checks. Nếu Nexus tự phục vụ HTTPS, kiểm tra keystore path và class/config syntax phù hợp với Jetty mới.

### 4.4. Nexus 3.85: rebuild repository search

Từ 3.85.0, tài liệu Upgrade Paths yêu cầu chạy task **Repair - Rebuild repository search** sau khi nâng cấp. Trước khi task hoàn tất, kết quả search có thể thiếu hoặc không chính xác.

Đưa task này vào post-upgrade checklist; không nghiệm thu search chỉ bằng một query trước khi rebuild hoàn tất. Task có thể tạo tải, nên tính vào maintenance window và theo dõi runtime/log.

### 4.5. Nexus 3.87: bundled Java 21 và truststore

Từ 3.87.0, installer/image chính thức có bundled Java 21 runtime. Thông thường không cần nâng system Java nếu dùng runtime bundled mặc định. Tuy nhiên:
- Nếu instance ép dùng external JVM qua APP_JAVA_HOME hoặc INSTALL4J_JAVA_HOME_OVERRIDE, phải xác định Java tương thích.
- Default Java truststore từ các cài đặt trước không được tự động dùng lại.
- Certificate đã import trước đây cho proxy repository, LDAP hoặc SAML phải được cấu hình lại hoặc cung cấp cho runtime mới.
- JVM metrics có thể thay đổi giữa Java versions.

Đây là một trong các kiểm tra quan trọng nhất với tổ chức có CA nội bộ hoặc proxy/LDAP dùng private certificate. Hãy inventory certificate alias/chain trước nâng cấp và test kết nối thực tế sau khi chuyển runtime.

## 5. Quy trình chọn upgrade path

~~~mermaid
flowchart TD
    A["Inventory source Nexus"] --> B{"Database backend?"}
    B -->|"OrientDB"| C["Stay on 3.70.x path and migrate database/instance"]
    B -->|"H2"| D{"H2 1.x / Nexus <= 3.69?"}
    B -->|"PostgreSQL"| E["Check version thresholds and DB compatibility"]
    D -->|"Yes"| F["3.69 export SQL then supported import workflow"]
    D -->|"No"| G["Check current H2 and target compatibility"]
    C --> H{"Migration target?"}
    H -->|"Self-hosted 3.90.2+"| I["Evaluate Instance Migrator"]
    H -->|"Other self-hosted DB change"| J["Evaluate Database Migrator"]
    F --> K["Check target path, Java and release notes"]
    G --> K
    E --> K
    I --> L["Rehearse migration on a copy"]
    J --> L
    K --> M["Review every threshold and advisory"]
    L --> M
    M --> N["Backup, maintenance window, upgrade"]
    N --> O["Post-upgrade tasks and client validation"]
~~~

Decision tree giúp xác định nhánh. Nó không thay thế bảng Upgrade Paths chính thức. Nếu source/target không khớp chính xác một scenario được nêu, dừng lại để xác minh với tài liệu hoặc Sonatype Support trước khi thực hiện.

## 6. Phân biệt upgrade, database migration và instance migration

| Hoạt động | Mục tiêu | Công cụ/đường đi |
|---|---|---|
| Application upgrade | Thay version Nexus trên cùng deployment/data path | Upgrade procedure cho standalone/HA |
| Database migration | Chuyển database schema/data giữa H2 và PostgreSQL trong self-hosted instance | Database Migrator |
| Instance migration | Chuyển cấu hình và hosted content từ instance nguồn sang instance đích | Instance Migrator |
| Blob storage migration | Chuyển repository/blob sang backend hoặc store khác | Task/storage procedure chuyên biệt |
| Nexus 2 → Nexus 3 migration | Chuyển sản phẩm/kiến trúc từ phiên bản major cũ | Upgrade Wizard/tool theo phiên bản được Sonatype chỉ định |

Không dùng Database Migrator khi mục tiêu là chuyển toàn bộ configuration/content giữa hai instance. Ngược lại, không dùng Instance Migrator chỉ để đổi database backend trong một self-hosted instance.

### 6.1. Database Migrator

Database Migrator là công cụ migration database-level, chạy offline. Theo tài liệu Sonatype:
- Dùng khi đổi database cho self-hosted deployment.
- Source và target instance cần shutdown trong migration.
- Chuyển schema/metadata giữa database backend được hỗ trợ.
- Chạy một lần, không có resumability theo kiểu live asset polling.
- Cần migrator version tương ứng với Nexus release/nguồn được hỗ trợ.
- Environment-specific task/paths có thể cần tạo lại trên target.

Trước khi chạy, đọc migration matrix và known issues của chính Database Migrator version. Không suy ra “hỗ trợ H2↔PostgreSQL” nghĩa là mọi repository format đều an toàn trong mọi migrator release.

**Known issue cần chú ý:** Sonatype hiện ghi nhận Database Migrator 3.94.0–3.98.0 có lỗi OCI repository khi migrate database giữa H2 và PostgreSQL. OCI-related tables có thể không được chuyển đúng; pull từ hosted/proxy/group có thể trả HTTP 500 hoặc dữ liệu bị thiếu/hỏng trong database đã migrate. Source database không bị ảnh hưởng. Tài liệu ghi hiện chưa có workaround; nếu instance có OCI repository, không sử dụng Database Migrator trong phạm vi version bị ảnh hưởng cho scenario này. Kiểm tra advisory hiện hành trước khi chọn migrator.

### 6.2. Instance Migrator

Instance Migrator là công cụ CLI chuyển configuration và hosted repository content từ source instance tới target instance:
- Source và target đều đang chạy.
- Dùng REST API.
- Export configuration-as-code và đưa cấu hình vào target.
- Migrate hosted assets theo tiến độ, có parallel transfer.
- Có state tracking, logging và khả năng resume/retry.
- Có thể tiếp tục polling để theo dõi content mới trong khi migration.

Giới hạn quan trọng:
- Instance Migrator chuyển hosted repository content; không migrate proxy repository cached content.
- Target phải được chuẩn bị đúng version/edition/database.
- Source và target cần quyền truy cập/credential tương ứng.
- Kiểm tra repository configuration và external integrations trên target.
- Migration state/log cần được bảo vệ.

Theo tài liệu hiện hành, Instance Migrator hỗ trợ:
- OrientDB self-hosted Nexus 3.70.5 sang Nexus Repository Cloud.
- OrientDB self-hosted 3.70.5 sang self-hosted H2 hoặc PostgreSQL từ 3.90.2 trở lên.

Tài liệu yêu cầu Java 25 cho Instance Migrator hiện hành. Đây là yêu cầu của công cụ, không phải kết luận Nexus server phải chạy Java 25. Kiểm tra phiên bản migrator tải về và requirements đúng tại thời điểm chạy.

### 6.3. So sánh nhanh

| Đặc tính | Instance Migrator | Database Migrator |
|---|---|---|
| Chuyển từ instance nguồn sang target | Có | Không, tập trung database |
| Chuyển configuration | Có | Metadata database; config ngoài DB phải xử lý riêng |
| Chuyển hosted asset | Có | Blob storage không phải mục tiêu copy của công cụ |
| Chuyển proxy cache | Không | Tùy storage/data design; không hiểu là instance migration |
| Source/target online | Có trong flow được hỗ trợ | Offline |
| Resume/state tracking | Có | Không có live resumable asset transfer |
| Dùng khi đổi H2/PostgreSQL | Không phải lựa chọn mặc định | Có, nếu scenario/version được hỗ trợ |
| Dùng cho OrientDB legacy | Có cho source 3.70.5 và target đủ điều kiện | Có scenario khác theo version/tool |

Nếu target cần proxy repository, tạo lại remote configuration và để cache được tải lại; kiểm tra remote availability và credential trước khi mở consumer.

## 7. Quy trình OrientDB legacy

OrientDB là trường hợp phải tách riêng vì Nexus 3.70.x là release line cuối hỗ trợ embedded OrientDB.

### 7.1. Trước migration

1. Inventory repository, component, user/role, capability, blob store và plugin.
2. Nâng source lên 3.70.5 theo hướng dẫn.
3. Xác minh source khởi động ổn định, repository đọc/ghi được.
4. Dùng Java 8/11 tương thích cho giai đoạn OrientDB source theo tài liệu; không chuyển Java 17 trước khi hoàn tất bước cần OrientDB.
5. Kiểm tra license và chọn database/target edition.
6. Tạo backup database, blob store, configuration và node identity theo hướng dẫn.
7. Clone môi trường để diễn tập.

### 7.2. Chọn target và migrator

- Với Pro và scenario được hỗ trợ, có thể đánh giá PostgreSQL target.
- Community Edition ở Nexus 3.70.x có ràng buộc migration; tài liệu nêu cần đi qua H2 ở giai đoạn đó và có thể migrate PostgreSQL sau khi nâng lên release vượt 3.77.0.
- Instance Migrator hỗ trợ source OrientDB 3.70.5 sang self-hosted Nexus 3.90.2+ hoặc Cloud theo ma trận.
- Với target/version khác, dùng Database Migrator khi đúng scenario được công bố.

Không tự trộn công cụ hoặc chuyển bước dựa trên phiên bản gần giống. Ghi rõ source version, target version, edition, database, migrator version và Java tool runtime.

### 7.3. Sau migration

- So sánh repository configuration và hosted component counts.
- Kiểm tra user/role/realm/capabilities.
- Xác nhận blob store và sample downloads.
- Kiểm tra component/asset metadata.
- Recreate environment-specific task path, webhook, URL và external integrations nếu cần.
- Kiểm tra proxy repositories vì cache không được Instance Migrator chuyển.
- Chuyển consumer/DNS khi target đạt acceptance.
- Giữ source ở trạng thái rollback trong thời gian đã thống nhất; không cho source và target cùng nhận publish không có cơ chế phân xử.

## 8. Quy trình H2 cũ

H2 có các ngưỡng version đặc biệt. Một sơ đồ rút gọn:

~~~mermaid
flowchart TD
    A["Nexus with H2 1.x / older release"] --> B["Upgrade to Nexus 3.69"]
    B --> C["Run Export SQL database to script"]
    C --> D["Verify SQL export and backup files"]
    D --> E["Upgrade Java as path requires"]
    E --> F["Upgrade to 3.70.x and import supported H2 data"]
    F --> G["Verify database and Nexus"]
    G --> H["Complete H2 import before upgrading beyond 3.87.1"]
    H --> I["Continue supported upgrade path"]
~~~

Điểm quan trọng:
- Task Export SQL database to script được bổ sung trong 3.69 để chuẩn bị H2 1.x migration.
- Import H2 upgrade chỉ được hỗ trợ trong khoảng 3.70.0–3.87.1 theo tài liệu; thực hiện xong trước khi nâng cao hơn.
- Sau khi startup và xác minh, xử lý file SQL/backup tạm theo yêu cầu bảo mật của Sonatype. Không xóa file database chính.
- Backup H2 database không tự backup blob stores; bảo vệ cả hai.
- Nếu H2 database lớn, xem xét PostgreSQL theo version/edition support.

Nếu instance đã vượt khỏi khoảng import cần thiết nhưng chưa hoàn tất H2 upgrade workflow, dừng và xác định recovery/migration path với Sonatype Support. Không thử import bằng tay vào version không được tài liệu hỗ trợ.

## 9. Kiểm tra security advisories trước khi chọn target

### 9.1. Nguồn phải đọc

| Nguồn | Thông tin |
|---|---|
| Nexus Repository Release Notes | Fixes, breaking changes, known issues theo release |
| Nexus Repository Upgrade Paths | Thresholds và thủ tục nâng cấp bắt buộc |
| Sonatype Nexus Repository Versions Status | General availability, extended maintenance, sunset/support dates |
| Sonatype Security Vulnerabilities | CVE, affected/fixed versions và severity |
| Important Announcements/Advisories | Sự cố certificate, malware, authentication hoặc configuration |
| Sonatype Support Knowledge Base | Điều kiện triển khai và workaround đã xác minh |

### 9.2. Security review checklist

Với mỗi advisory:
1. Ghi CVE/advisory ID và ngày cập nhật.
2. Kiểm tra affected version range.
3. Kiểm tra điều kiện cấu hình để bị ảnh hưởng.
4. Xác định exposure của instance (Internet/internal, anonymous, admin endpoint).
5. Xác định fixed version và đường nâng cấp hợp lệ tới đó.
6. Ghi mitigation tạm thời nếu không thể nâng cấp ngay.
7. Kiểm tra có cần rotate/revoke credential, token hoặc certificate.
8. Thêm regression test cho chức năng bị ảnh hưởng.
9. Ghi risk acceptance nếu trì hoãn và ngày hết hạn exception.

Không chỉ chọn version cao nhất theo số. Version đích phải vừa xử lý rủi ro, vừa nằm trong support policy và có đường upgrade/migration hợp lệ.

### 9.3. Certificate/truststore review

Khi nâng lên Nexus 3.87+:
- Export inventory certificate alias, subject, issuer, expiry và chain.
- Xác định certificate được import vào default Java truststore cũ.
- Xác định proxy remotes, LDAP, SAML hoặc webhook dựa trên private CA.
- Chuẩn bị truststore/config cho bundled Java 21 hoặc external Java được hỗ trợ.
- Test TLS handshake tới từng endpoint sau upgrade.
- Theo dõi PKIX path building/SSL handshake errors trong nexus.log.

Không copy đè truststore mới bằng file cũ một cách mù quáng. Kiểm tra cấu trúc/runtime và import certificate đúng phương pháp hỗ trợ.

## 10. Chuẩn bị pre-upgrade

### 10.1. Chốt source và target

Ghi rõ:
- Source full version/build.
- Target full version/build.
- Database backend/version.
- Java runtime.
- Edition/license.
- Upgrade path URL và migrator/tool version.
- Release notes/advisory đã review.
- Có bắt buộc intermediate upgrade hay export/import không.

Không ghi “latest” làm target trong change record; ghi version/build cụ thể để có thể tái hiện.

### 10.2. Backup và rollback strategy

Trước nâng cấp:
- Backup database theo đúng backend.
- Backup tất cả blob store/repository data.
- Backup node ID, configuration, certificates và các external config.
- Kiểm tra backup restore được.
- Chốt thời gian backup và consistency giữa database/blob.
- Chuẩn bị bản install cũ và service config.
- Ghi rõ downgrade không được hỗ trợ; rollback là restore toàn bộ recovery set phù hợp.

Sonatype cảnh báo downgrade Nexus version không được hỗ trợ; data directory có thể đã được cập nhật schema/index khi upgrade. Không chỉ trỏ service quay lại binary cũ rồi mong chạy được. Cần dừng, restore backup database + blob/config tương ứng theo recovery plan.

### 10.3. Kiểm tra compatibility

- Java version/bundled runtime.
- Database platform và version.
- Operating system/architecture.
- Memory/heap/JVM options.
- File descriptors, disk/inodes và temporary space.
- Blob store backend/permission.
- Reverse proxy/Jetty/HTTPS customization.
- Plugin compatibility.
- Auth realm/LDAP/SAML/certificate.
- Package manager/client compatibility.
- Monitoring parser/metric names.
- API automation và custom integration.

### 10.4. Dọn và ghi nhận trạng thái

Trước khi maintenance:
- Kiểm tra task đang Running.
- Không bắt đầu upgrade trong lúc cleanup/compact/migration/repair đang chạy.
- Đánh giá orphaned uploads hoặc task lỗi.
- Lưu component counts và blob store metrics.
- Chốt thời gian freeze publish/replication theo hướng dẫn.
- Thông báo team consumer.

## 11. Rehearse trên bản sao production

Bản sao phải có dữ liệu, cấu hình và scale gần với production. Upgrade test là nơi phát hiện vấn đề trước khi có downtime.

### 11.1. Diễn tập

1. Restore backup production vào isolated environment.
2. Cô lập network/hostname để tránh client nhầm target.
3. Thực hiện đúng upgrade/migration path.
4. Ghi thời gian từng bước.
5. Thu task log và nexus.log.
6. Chạy các task hậu nâng cấp bắt buộc.
7. Chạy repository/client validation.
8. So sánh counts, checksums và behavior.
9. Test backup sau nâng cấp.
10. Diễn tập rollback bằng restore bản backup, không downgrade database.

### 11.2. Kịch bản kiểm thử

| Kịch bản | Kết quả mong đợi |
|---|---|
| Nexus khởi động | Không có lỗi startup/database |
| Database migration | Counts/schema/metadata được kiểm tra |
| Hosted Maven | Resolve/download POM/JAR thành công |
| npm/NuGet/PyPI/Helm | Package metadata và client operation đúng |
| Docker/OCI | Pull theo tag và digest thành công |
| Proxy | Remote TLS/auth hoạt động |
| LDAP/SAML | Login/group mapping hoạt động |
| TLS | Certificate chain hợp lệ |
| REST API | Integration script tương thích |
| Search/browse | Task rebuild/reindex hoàn tất và kết quả đúng |
| Backup | Backup mới tạo được và restore được |
| Monitoring | Metrics/log/alert hoạt động |

### 11.3. Acceptance threshold

Đặt trước ngưỡng:
- Không có repository critical offline ngoài danh sách đã chấp thuận.
- Không thiếu component critical.
- Sample checksums khớp.
- Error rate và latency trở về baseline.
- Tất cả required post-upgrade tasks Completed.
- Authentication và permission tests đạt.
- Backup pipeline xanh.
- Consumer owner ký xác nhận.

Nếu test fail, ghi issue, chỉnh plan và diễn tập lại. Không dùng production làm lần chạy thử đầu tiên.

## 12. Thực hiện upgrade standalone

Quy trình tổng quát theo tài liệu Sonatype, luôn ưu tiên các bước đặc biệt của source/target:
1. Hoàn tất backup.
2. Review pre-upgrade checklist và release notes.
3. Pause content replication nếu kiến trúc yêu cầu.
4. Stop Nexus bằng service manager và xác nhận process dừng hoàn toàn.
5. Chuẩn bị install directory mới từ distribution đúng platform/version.
6. Compare và migrate cấu hình cần thiết sang installation mới.
7. Giữ nguyên data directory đã xác định; không overwrite dữ liệu.
8. Cập nhật service script/environment theo install mới.
9. Start Nexus.
10. Theo dõi startup logs, task migrations và database behavior.
11. Chạy post-upgrade tasks.
12. Kiểm thử repository, client, security và monitoring.

### 12.1. So sánh cấu hình

Không copy nguyên toàn bộ thư mục etc cũ sang bản mới mà không review. So sánh:
- nexus.vmoptions.
- jetty-https.xml và keystore paths.
- request log customization.
- JVM environment override.
- Truststore/certificate config.
- Custom properties và feature flags được hỗ trợ.
- Service wrapper/script.
- Proxy/ingress configuration.

Áp dụng từng custom setting sau khi xác minh vẫn được version mới hỗ trợ. Không khôi phục một cấu hình Jetty cũ làm mất các thay đổi security/runtime ở bản mới.

### 12.2. Theo dõi lần khởi động đầu

Startup đầu sau upgrade có thể chạy migration task hoặc reindex. Quan sát:
- Database schema migration.
- Log ERROR/WARN.
- Heap/GC/disk.
- Task state.
- Blob store connectivity.
- Search/browse behavior.
- Plugin load errors.
- Authentication/TLS.

Không restart liên tục khi migration đang chạy hoặc chưa hiểu nguyên nhân lỗi. Đọc log, xác định bước đang thực thi và áp dụng runbook đúng version.

## 13. Nâng cấp HA và triển khai container

### 13.1. HA

HA upgrade cần theo runbook riêng cho topology/version:
- Xác định node coordination và maintenance mode/rolling procedure.
- Kiểm tra compatibility của phiên bản node trong giai đoạn rolling upgrade.
- Kiểm tra database shared và blob storage.
- Xác nhận load balancer/drain behavior.
- Pause replication khi hướng dẫn yêu cầu.
- Không để nhiều node chạy schema migration trái quy trình.
- Theo dõi cluster/coordination health và từng node log.
- Chỉ đưa node trở lại load balancer sau health checks.

Không áp dụng quy trình standalone theo kiểu stop một node tùy ý trong cluster. Đọc hướng dẫn HA upgrade đúng phiên bản và operator/platform.

### 13.2. Docker/Kubernetes/Helm

Khi triển khai bằng image/chart:
- Pin image tag/digest rõ ràng, không dùng latest không kiểm soát.
- Đối chiếu image variant và Java runtime.
- Kiểm tra persistent volume mount/path.
- Giữ đúng UID/GID và file permission.
- Kiểm tra environment variables và JVM options.
- Backup database/blob trước khi thay image/chart.
- Review Helm values/operator CRD và upgrade notes.
- Có readiness/liveness probe phù hợp thời gian startup.
- Xác minh data volume không bị tạo mới hoặc mount nhầm.

Nếu chart/operator có quy trình rolling update riêng, tuân thủ version compatibility matrix. Không thay image tag trước khi database migration path được rehearsal.

## 14. Post-upgrade validation

### 14.1. Kiểm tra kỹ thuật

- Nexus version/build đúng target.
- Database kết nối và không có migration error.
- Blob store ở trạng thái hoạt động.
- Node ID và metrics.
- Repository/realm/capabilities.
- TLS certificate và authentication.
- Logs không có lỗi lặp.
- Task scheduler hoạt động.
- Metrics API/monitoring parser tương thích.

### 14.2. Post-upgrade tasks theo threshold

Một số ví dụ trong Upgrade Paths:
- Từ 3.48+: rebuild metadata cho APT, Helm và Yum theo task được chỉ định.
- Từ 3.41+: xử lý PyPI index theo hướng dẫn.
- Từ 3.85+: chạy Repair - Rebuild repository search.
- Từng release note có thể nêu thêm task hoặc migration riêng.

Không chạy mọi task trong bảng một cách máy móc. Chỉ chạy task áp dụng cho source/target và repository format đang tồn tại. Kiểm tra task name trong đúng UI/API version.

### 14.3. Client smoke test

Chạy test qua endpoint mà consumer thật sử dụng:
- Maven dependency resolve và deploy vào hosted test.
- npm view/install/publish test package.
- NuGet restore/push test package.
- PyPI pip install/Twine test.
- Helm pull/install chart test.
- Docker/OCI pull theo tag/digest.
- Raw download và checksum.
- Group repository resolve đúng ưu tiên member.
- Proxy repository kết nối upstream qua TLS.

Không chỉ test truy cập UI; phải test data plane và authentication từ runner/client.

### 14.4. Security acceptance

- Certificate và truststore hoạt động.
- Admin/anonymous policy giữ đúng.
- LDAP/SAML/SSO và role mapping đúng.
- REST/API clients auth đúng.
- CVE/advisory được xử lý hoặc exception có owner.
- Secrets/tokens không lộ trong log.
- Plugin không tương thích đã được loại bỏ/giải quyết.

## 15. Rollback và điểm dừng

### 15.1. Khi nào dừng upgrade?

Dừng và không mở traffic khi:
- Startup không hoàn tất hoặc database migration error.
- Blob store missing/inaccessible.
- Critical repository/component không resolve.
- Authentication/authorization sai.
- Data repair plan có scope không được review.
- TLS trust chain thất bại với upstream quan trọng.
- Search/metadata task bắt buộc chưa chạy xong.
- Backup/consistency không xác nhận được.

### 15.2. Rollback thực tế

Downgrade binary/database trực tiếp không được hỗ trợ. Rollback là quy trình phục hồi:
1. Dừng target Nexus.
2. Bảo toàn logs và dữ liệu hiện trạng để điều tra.
3. Xác định recovery point trước upgrade.
4. Restore database và blob store từ cùng recovery set.
5. Restore node ID/configuration cần thiết.
6. Khởi động phiên bản nguồn cùng bộ data tương ứng.
7. Smoke test và cho consumer quay lại.
8. Ghi rõ dữ liệu phát sinh sau recovery point có thể mất.
9. Điều tra nguyên nhân và cập nhật rehearsal.

Nếu source và target cùng nhận write sau migration, phải xác định authoritative copy và tránh split-brain/dual-publish trước khi rollback.

### 15.3. Quyết định go/no-go

| Điều kiện | Go | No-go |
|---|---|---|
| Supported path | Đã xác nhận source→target | Thiếu intermediate step hoặc không được hỗ trợ |
| Security | Advisory/known issues đã review | Có blocker chưa được xử lý |
| Database | Backend/schema/migrator phù hợp | OrientDB/H2 workflow chưa hoàn tất |
| Java | Runtime tương thích và truststore sẵn sàng | Java/certificate chưa xác minh |
| Backup | Restore test đạt | Không có recovery set khả dụng |
| Rehearsal | Bản sao production đạt acceptance | Lỗi critical chưa giải quyết |
| Configuration | Custom settings được đối chiếu | Jetty/plugin/secret path chưa rõ |
| Operations | Owner/runbook/change window sẵn sàng | Không có người vận hành/escalation |
| Rollback | Restore plan và RPO đã chấp nhận | Chỉ có ý định downgrade binary |

## 16. Lab: đọc release note và lập upgrade plan

### Điều kiện

- Có Nexus lab hoặc bản sao dữ liệu không production.
- Biết source version, database backend và Java runtime.
- Có quyền đọc Sonatype Release Notes, Upgrade Paths và Security Advisories.
- Có backup/restore environment nếu thực hành upgrade.
- Có checklist inventory và change record.

### Bước 1 — Inventory source

Ghi version/build, edition, database, Java, blob store, deployment topology, Jetty/TLS customizations, truststore, plugin và repository formats.

### Bước 2 — Chọn target và đọc path

Chọn target cụ thể. Tra Nexus Repository Upgrade Paths. Ghi từng threshold và special procedure cần vượt. Không ghi target bằng từ latest.

### Bước 3 — Đọc release notes/advisory

Lập bảng breaking changes, CVE/security fix, known issue, Java/DB changes, required task và validation. Tra thêm Security Vulnerabilities/Versions Status.

### Bước 4 — Chọn migration tool nếu cần

Nếu đổi database hoặc instance, dùng decision matrix để chọn Database Migrator hay Instance Migrator. Kiểm tra source/target version, edition, format support, OCI repositories, Java của migrator và limitation về proxy content.

### Bước 5 — Rehearse

Restore backup lên môi trường cô lập. Thực hiện đúng upgrade path, đo duration, chạy post-upgrade task và client smoke test. Ghi lại toàn bộ sai khác.

### Bước 6 — Go/no-go

Kiểm tra backup, security, supported path, certificate, plugin, task, target capacity, rollback. Yêu cầu owner phê duyệt kết quả rehearsal.

### Bước 7 — Viết runbook

Ghi chính xác:
- Source/target version.
- Link release note/advisory.
- Upgrade/migration steps và thứ tự.
- Stop/go checkpoints.
- Backup/restore IDs.
- Owner/time window.
- Validation command/client.
- Rollback trigger và recovery procedure.

### Mẫu upgrade assessment

| Trường | Giá trị |
|---|---|
| Source version/build | |
| Target version/build | |
| Edition/license | |
| Database backend/version | |
| Java runtime | |
| Deployment topology | |
| Blob store types | |
| Repository formats | |
| Upgrade path URL | |
| Intermediate versions/tasks | |
| Release notes reviewed | |
| Security advisories/CVE | |
| Known issues | |
| Migrator/tool version | |
| Java/truststore changes | |
| Jetty/TLS customization | |
| Plugins/integrations | |
| Backup/restore rehearsal | |
| Post-upgrade tasks | |
| Smoke test results | |
| Go/no-go approver | |
| Rollback recovery point | |

Không ghi token, password, private key hoặc secret vào assessment.

## 17. Troubleshooting

| Triệu chứng | Nguyên nhân có thể | Cách xử lý |
|---|---|---|
| Target không khởi động với OrientDB | OrientDB không còn được hỗ trợ sau 3.70.x | Quay lại supported migration path; không bypass database requirement |
| H2 database import fail | Đã vượt khoảng import, thiếu export SQL hoặc thiếu file | Kiểm tra source 3.69 export và giới hạn import 3.70.0–3.87.1; liên hệ Support nếu ngoài path |
| Java runtime error | External Java không đúng version hoặc environment override | Kiểm tra bundled/external JVM và compatibility matrix |
| LDAP/proxy TLS fail sau 3.87 | Truststore cũ không được reuse tự động | Import/reconfigure certificate cho runtime mới và test chain |
| Jetty không đọc config | Custom Jetty 9/rewrite syntax không tương thích | So sánh config theo 3.78/3.81 guidance |
| Search result thiếu sau upgrade | Chưa chạy task search rebuild từ 3.85+ | Chạy Repair - Rebuild repository search và xác minh |
| OCI pull HTTP 500 sau DB migration | Database Migrator 3.94.0–3.98.0 known issue H2/PostgreSQL | Ngừng migration, giữ source, chọn version/path được xác nhận; chưa có workaround theo advisory |
| Proxy cached artifact không có sau Instance Migrator | Instance Migrator không chuyển proxy repository content | Recreate remote config và cho cache tải lại; xác minh upstream |
| Plugin không load | Plugin không hỗ trợ version hoặc PostgreSQL mode | Kiểm tra compatibility, loại bỏ/thay plugin không hỗ trợ |
| Downgrade không hoạt động | Database/data directory đã được nâng cấp | Restore đầy đủ backup trước upgrade; không chỉ thay binary |
| API automation lỗi sau upgrade | Endpoint/permission/schema thay đổi | Đọc OpenAPI/REST API release mới và cập nhật client |
| Metrics dashboard mất series | Jetty/Java metric key đổi | Cập nhật parser/dashboard theo release notes |
| Container restart loop | Volume/permission/runtime/values sai | Kiểm tra pod logs, UID/GID, mount, Java và readiness probe |

## 18. Checklist đọc tài liệu và phê duyệt nâng cấp

### Đọc tài liệu
- [ ] Biết source và target version/build đầy đủ.
- [ ] Đọc Upgrade Paths và mọi special threshold cần vượt.
- [ ] Đọc release notes của target.
- [ ] Đọc Known Issues & Upgrade Guidance.
- [ ] Đọc Security Vulnerabilities/advisories.
- [ ] Xác nhận support status và edition requirements.
- [ ] Ghi rõ task hậu nâng cấp bắt buộc.

### Compatibility và migration
- [ ] Database backend được target hỗ trợ.
- [ ] OrientDB đã migrate trước 3.71+.
- [ ] H2 export/import hoàn tất trong khoảng hỗ trợ.
- [ ] Database Migrator/Instance Migrator đúng scenario/version.
- [ ] OCI repository được review theo migrator advisory.
- [ ] Java runtime và truststore đã kiểm tra.
- [ ] Jetty/HTTPS/metrics customizations đã kiểm tra.
- [ ] Plugin và integration được xác nhận tương thích.

### Readiness và validation
- [ ] Backup database/blob/config/node ID có thể restore.
- [ ] Rehearsal trên bản sao production đạt.
- [ ] Downtime và RPO/RTO được chấp nhận.
- [ ] Go/no-go và rollback criteria được phê duyệt.
- [ ] Post-upgrade tasks hoàn tất.
- [ ] Client smoke test theo format đạt.
- [ ] Security/auth/TLS và monitoring đạt.
- [ ] Owner ký xác nhận service restored.

## 19. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao phải đọc toàn bộ upgrade path thay vì chỉ release notes của target?

*Gợi ý:* Các threshold giữa source và target có thể yêu cầu database export/import, Java upgrade, Jetty config hoặc rebuild task bắt buộc.

**Câu 2.** Từ Nexus 3.71, vì sao instance dùng OrientDB không thể chỉ thay binary?

*Gợi ý:* 3.70.x là nhánh cuối hỗ trợ OrientDB; phải migrate database sang backend được hỗ trợ trước khi nâng vượt ngưỡng.

**Câu 3.** Quy trình H2 cũ có bước đặc biệt nào và giới hạn import ra sao?

*Gợi ý:* Nâng tới 3.69, export SQL database to script, rồi import theo đường hỗ trợ; tài liệu hiện hành giới hạn H2 import nâng cấp ở 3.70.0–3.87.1.

**Câu 4.** Từ Nexus 3.87, operator cần chú ý điều gì về Java truststore?

*Gợi ý:* Installer/image chính thức có bundled Java 21 và default truststore cũ không tự được reuse; certificate nội bộ cần được cung cấp lại.

**Câu 5.** Khi nào dùng Instance Migrator và khi nào dùng Database Migrator?

*Gợi ý:* Instance Migrator chuyển configuration và hosted content giữa instance; Database Migrator đổi database schema/backend trong self-hosted deployment.

**Câu 6.** Instance Migrator có chuyển proxy cache không?

*Gợi ý:* Không. Recreate remote repository configuration và cho cache tải lại.

**Câu 7.** Vì sao Database Migrator 3.94.0–3.98.0 cần lưu ý nếu có OCI repository?

*Gợi ý:* Sonatype ghi nhận lỗi chuyển OCI tables khi đổi H2/PostgreSQL, có thể gây HTTP 500 hoặc dữ liệu sai; hiện chưa có workaround theo advisory.

**Câu 8.** Có thể rollback bằng cách cài lại binary Nexus cũ không?

*Gợi ý:* Không. Downgrade không được hỗ trợ; cần restore database, blob store và cấu hình từ recovery set trước upgrade.

**Câu 9.** Nâng cấp lên 3.85+ có post-upgrade task quan trọng nào?

*Gợi ý:* Repair - Rebuild repository search; search có thể thiếu/sai cho tới khi task hoàn tất.

### Ghi nhớ cuối bài

Một nâng cấp an toàn bắt đầu bằng **source inventory → supported upgrade path → release notes/advisories → rehearsal → backup → execution → post-upgrade validation**. Đặc biệt, phải xử lý riêng OrientDB trước 3.71, H2 export/import cũ, Jetty 12 từ 3.81, search rebuild từ 3.85 và Java 21/truststore từ 3.87. Chọn đúng Database Migrator hay Instance Migrator theo mục tiêu; kiểm tra OCI migration advisory và mọi known issue trước khi chuyển dữ liệu. Downgrade binary không phải rollback: rollback là restore database, blob store và cấu hình từ recovery set đã kiểm chứng.

## 20. Tài liệu tham khảo

1. [Sonatype – Nexus Repository Upgrade Paths](https://help.sonatype.com/en/nexus-repository-upgrade-paths.html): ngưỡng phiên bản, thủ tục đặc biệt và task hậu nâng cấp.
2. [Sonatype – Upgrade Nexus Repository](https://help.sonatype.com/en/upgrade-nexus-repository.html): pre-upgrade checklist, backup, standalone upgrade và post-upgrade validation.
3. [Sonatype – 2026 Self-Hosted Nexus Repository Release Notes](https://help.sonatype.com/en/nexus-repository-2026-release-notes.html): release notes và known issues theo nhánh.
4. [Sonatype – Nexus Repository 3.71.0 and Beyond](https://help.sonatype.com/en/upgrading-to-nexus-repository-3-71-0-and-beyond.html): OrientDB sunset, H2 export/import và Java changes.
5. [Sonatype – Upgrade Nexus Repository Java Version](https://help.sonatype.com/en/upgrade-nexus-repository-java-version.html): bundled Java 21 từ 3.87 và external Java compatibility.
6. [Sonatype – Migrating to a New Database](https://help.sonatype.com/en/migrating-to-a-new-database.html): Database Migrator scenarios và known OCI issue 3.94.0–3.98.0.
7. [Sonatype – Instance Migrator](https://help.sonatype.com/en/instance-migrator.html): OrientDB 3.70.5 migration, target requirements, configuration/hosted asset transfer và tracking.
8. [Sonatype – What to Choose: Instance Migrator or Database Migrator](https://help.sonatype.com/en/what-to-choose---instance-migrator-or-database-migrator.html): decision matrix và giới hạn proxy content.
9. [Sonatype – Nexus Repository Versions Status](https://help.sonatype.com/en/sonatype-nexus-repository-3-versions-status.html): lifecycle, GA, extended maintenance và support status.
10. [Sonatype – Security Vulnerabilities](https://help.sonatype.com/en/sonatype-security-vulnerabilities.html): product security advisories và affected/fixed versions.
11. [Sonatype Support – Best Practices for Upgrading Nexus Repository 3](https://support.sonatype.com/hc/en-us/articles/24148134771987-Best-Practices-for-Upgrading-Nexus-Repository-3): rehearsal, backup, cleanup và upgrade readiness.
12. [Sonatype – Nexus Repository 3.96.x Release Notes](https://help.sonatype.com/en/sonatype-nexus-repository-3-96-0-release-notes.html): ví dụ known issues và security mitigation trên nhánh release hiện hành.
