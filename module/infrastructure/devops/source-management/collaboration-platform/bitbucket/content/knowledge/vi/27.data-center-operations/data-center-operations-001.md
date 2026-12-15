# Phân tách dữ liệu Git, cơ sở dữ liệu và cấu hình cần bảo vệ trong Bitbucket Data Center

Một bản sao của thư mục cài đặt Bitbucket không đủ để khôi phục một instance Data Center. Dữ liệu Git, metadata của pull request, cấu hình, khóa mã hóa và các thành phần phụ trợ nằm ở **những vị trí lưu trữ khác nhau**. Nếu chỉ sao lưu database, repository có thể thiếu; nếu chỉ sao lưu home directory, trạng thái PR, người dùng và quyền có thể không khớp; nếu mất khóa mã hóa, các secret đã lưu có thể không giải mã được sau khi restore.

Bài thuộc chương **Vận hành Data Center** của mô-đun **COLLABORATION_BITBUCKET**. Nội dung giúp quản trị viên phân loại đúng tài sản của Bitbucket Data Center, chọn phương pháp backup nhất quán và xây dựng thứ tự phục hồi cho hệ thống cộng tác phát triển gồm Git repositories, branches, pull requests, code review, permissions, integrations và CI/CD.

> **Phạm vi:** Bitbucket **Data Center tự quản lý**. Trong cluster, cần phân biệt `BITBUCKET_HOME` riêng trên từng application node với thư mục `shared` được mount chung. Nếu dùng Bitbucket Mesh, dữ liệu repository nằm trên các Mesh nodes và phải bảo vệ home directory của **từng Mesh node**. Đường dẫn và tên file dưới đây là ví dụ; kiểm tra đúng phiên bản, topology và tài liệu Atlassian trước khi áp dụng.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **Git repository data**, **database metadata**, **shared/local home**, **Mesh data**, **configuration** và **derived data**.
2. Xác định dữ liệu nào nằm trong filesystem, database và hệ thống bên ngoài.
3. Giải thích vì sao Git repository và database phải được sao lưu ở trạng thái nhất quán.
4. Lập inventory các tệp cấu hình cần bảo vệ, đặc biệt `bitbucket.properties`, encryption keys và secured configuration.
5. Phân biệt dữ liệu nguồn cần backup với cache/search index có thể tái tạo.
6. Chọn chiến lược **Zero Downtime Backup**, **DIY Backup** hoặc snapshot khi dừng hệ thống theo khả năng của hạ tầng.
7. Thiết kế backup cho shared home, database và từng Mesh node.
8. Bảo vệ khóa mã hóa, chứng chỉ, private keys, thông tin kết nối và secrets trong kho backup.
9. Lập thứ tự restore để tránh khởi động Bitbucket với database và filesystem thuộc hai thời điểm khác nhau.
10. Hiểu vai trò và giới hạn của **integrity checker** sau khi phục hồi.
11. Xây dựng manifest, RPO/RTO, retention và kiểm thử restore định kỳ.
12. Phân biệt “đã có bản backup” với “đã chứng minh có thể phục hồi instance”.

## 2. Bản đồ dữ liệu của Bitbucket Data Center

Atlassian xác định ba nguồn dữ liệu cốt lõi cần được sao lưu nhất quán:

- **Home directory trên filesystem:** chứa repository data, log files, plugins và các dữ liệu/cấu hình liên quan.
- **Home directory của từng Mesh node:** cần sao lưu nếu Bitbucket Mesh được dùng để lưu trữ repository.
- **Database:** chứa pull requests, comments, users, groups, permissions và metadata khác.

Ngoài ba nguồn này, phải kiểm kê các cấu hình và khóa mã hóa, hệ thống xác thực bên ngoài, chứng chỉ, load balancer, DNS, proxy, secret manager và các tích hợp mà instance cần để hoạt động.

### Ma trận phân loại

| Nhóm dữ liệu | Nội dung điển hình | Nơi lưu | Phương pháp bảo vệ |
| --- | --- | --- | --- |
| **Git repository data** | Git objects, commits, refs, branches, tags và repository metadata trên filesystem. | Shared home trong kiến trúc truyền thống; Mesh node homes nếu dùng Mesh. | Snapshot/backup filesystem nhất quán. |
| **Collaboration metadata** | PRs, comments, review activity, users, groups, permissions và trạng thái liên quan. | Database Bitbucket. | Database snapshot, dump hoặc point-in-time recovery. |
| **Application configuration** | `bitbucket.properties`, cấu hình shared home, plugin data và secured settings. | Shared home và một số đường dẫn cài đặt/node-local. | Backup file/config có version và quyền hạn chế. |
| **Encryption material** | Encryption keys, secured data và secret configuration. | Các thư mục/file trong shared home. | Backup mã hóa, kiểm soát truy cập nghiêm ngặt và bản sao phục hồi khóa. |
| **Mesh repository data** | Repository replicas và dữ liệu phục vụ Git operations. | Home directory của từng Mesh node. | Backup nhất quán từng node theo quy trình hỗ trợ. |
| **Search index** | Index phục vụ project, repository và code search. | Remote OpenSearch data directory. | Thường có thể rebuild từ home và database; giữ cấu hình kết nối. |
| **Installation/runtime config** | `server.xml`, SSH server keys, TLS certificates, JVM options, service definitions. | Installation directory, OS, secret store hoặc nền tảng hạ tầng. | Configuration management và backup riêng. |
| **External dependencies** | Database server, LDAP/AD, SAML IdP, SMTP, proxy, load balancer, DNS, monitoring. | Hệ thống bên ngoài Bitbucket. | Backup/DR theo chính sách của từng hệ thống. |

**Điểm cần nhớ:** Git data và database metadata có liên hệ chặt chẽ. Một PR được đánh dấu merged trong database phải khớp với trạng thái commit/ref trong repository. Hai bản sao riêng lẻ đều đọc được chưa có nghĩa chúng ghép lại thành một instance nhất quán.

## 3. Hiểu `BITBUCKET_HOME`, installation directory và shared home

Không được nhầm thư mục cài đặt chương trình với nơi lưu dữ liệu.

| Thành phần | Vai trò | Có nên bảo vệ? |
| --- | --- | --- |
| **Installation directory** | Chứa ứng dụng Bitbucket, thư viện và cấu hình runtime tùy phiên bản. | Có thể cài lại đúng version; phải lưu các customizations và config đã thay đổi. |
| **`BITBUCKET_HOME` trên single-node** | Home directory chứa dữ liệu instance. | Có; gồm dữ liệu persistent và các cấu hình quan trọng. |
| **Local home trên mỗi cluster node** | Home riêng của từng application node; chứa logs, caches, temporary files và dữ liệu node-local. | Kiểm kê; bảo vệ logs/config cần cho vận hành, còn cache/temp thường có thể tạo lại. |
| **`${BITBUCKET_HOME}/shared` trong cluster** | Shared home được các application nodes mount qua cùng một đường dẫn. | Bắt buộc; đây là một trong những nguồn dữ liệu chính của instance. |
| **Mesh node home** | Dữ liệu repository và Mesh logs của từng Mesh node. | Bắt buộc nếu sử dụng Mesh; phải tính tất cả các node. |

### Cấu trúc khái niệm

```text
Bitbucket installation directory
├── bin/
├── conf/
│   └── server.xml              # nếu được tùy chỉnh ở version/deployment này
└── lib/

Application node 1
└── BITBUCKET_HOME/
    ├── caches/                 # thường tái tạo được
    ├── log/                    # log theo retention
    ├── tmp/                    # temporary
    └── shared/  ───────────────┐
                                │
Application node 2              │
└── BITBUCKET_HOME/             │
    ├── caches/                 │
    ├── log/                    │
    ├── tmp/                    │
    └── shared/  ───────────────┤
                                │
                         Shared filesystem
                         └── shared/
                             ├── bitbucket.properties
                             ├── keys/
                             ├── secured/
                             ├── secrets-config.yaml
                             ├── configuration / plugin data
                             └── repository data (nếu không dùng Mesh)
```

Sơ đồ chỉ thể hiện các nhóm đường dẫn thường gặp. Nội dung chính xác của home directory thay đổi theo phiên bản, plugin và kiến trúc. **Trong cluster, chỉ thư mục `shared` được mount chung; các thư mục home còn lại là node-local.** Không mount toàn bộ `BITBUCKET_HOME` của một node lên các node khác.

### Vì sao cần tách?

- Nếu backup nhầm installation directory mà bỏ home directory, bạn chỉ giữ chương trình mà không giữ dữ liệu.
- Nếu chỉ sao lưu local home của một cluster node, bạn có thể bỏ qua shared home và dữ liệu của các node khác.
- Nếu copy toàn bộ local cache/temp, backup có thể lớn hơn nhưng không tăng đáng kể khả năng phục hồi.
- Nếu bỏ shared config hoặc encryption keys, database và repository có thể còn nguyên nhưng Bitbucket không hoạt động đúng khi khởi động.

## 4. Git repository data: bảo vệ nội dung mã và lịch sử

Git repository data là phần cần thiết để phục hồi hoạt động quản lý source code:

- Commit objects, trees và blobs.
- Branch references và tags.
- Merge commits và lịch sử phát triển.
- Repository-level Git data do Bitbucket quản lý.
- LFS objects hoặc dữ liệu mở rộng nếu kiến trúc/phiên bản sử dụng chúng.
- Các dữ liệu repository được lưu trong shared home hoặc Mesh.

### Không chỉ sao lưu working tree

Một bản ZIP của nhánh mặc định hoặc một bản copy thư mục source code chỉ giữ nội dung nhìn thấy tại một thời điểm. Nó có thể bỏ mất:

- Các nhánh release/hotfix.
- Tags được dùng để phát hành.
- Commit history và refs không nằm trên default branch.
- Dữ liệu repository nội bộ mà Bitbucket cần để vận hành.
- Các metadata và cấu hình nằm ngoài Git.

Đối với Bitbucket Data Center, hãy dùng phương pháp backup được Atlassian hỗ trợ cho **home directory/repository storage**, không thay thế bằng việc tự copy một working tree.

### Kiểm tra repository sau restore

Khi cần điều tra corruption của một repository cụ thể, Git có thể cung cấp kiểm tra object database:

```bash
# Chạy trong bản sao repository được quản trị viên xác định.
git fsck --full

# Kiểm tra refs của repository.
git show-ref

# Xem một số commit gần nhất.
git log --all --oneline -20
```

Các lệnh này là công cụ chẩn đoán Git; chúng **không kiểm tra database metadata**, không thay thế backup và không tự sửa mọi dạng hỏng repository. Integrity checker của Bitbucket cũng không phát hiện tất cả lỗi nội bộ của Git objects.

## 5. Database: metadata cộng tác và trạng thái nghiệp vụ

Database chứa dữ liệu không thể tái tạo chỉ bằng cách lấy Git repository về:

- Pull request và trạng thái PR.
- Comments, review activity và thông tin người tham gia.
- Users, groups và permissions được Bitbucket quản lý.
- Trạng thái và metadata của repository/project.
- Các liên kết và cấu hình nghiệp vụ được lưu trong database theo phiên bản.
- Dữ liệu hỗ trợ tích hợp và ứng dụng theo thiết kế của Bitbucket.

### Vì sao phải sao lưu database cùng filesystem?

Giả sử một người merge PR trong lúc backup:

1. Git repository ghi nhận merge commit và cập nhật target branch.
2. Database cập nhật PR thành trạng thái Merged và lưu merge activity.
3. Nếu filesystem snapshot được tạo trước merge nhưng database snapshot được tạo sau merge, database có thể nói PR đã merge trong khi repository snapshot chưa có commit đó.
4. Khi restore, người dùng có thể thấy PR và Git refs không khớp.

Trường hợp ngược lại cũng có thể xảy ra: repository đã có commit nhưng database snapshot vẫn giữ trạng thái PR cũ.

### Phân biệt dữ liệu trong và ngoài database

| Dữ liệu | Nguồn chính | Lưu ý |
| --- | --- | --- |
| PR/comments/review metadata | Bitbucket database | Phải backup cùng thời điểm với home directory. |
| Repository commits/refs | Filesystem hoặc Mesh | Database dump không chứa toàn bộ Git objects. |
| Local users/groups | Bitbucket database theo cấu hình | Cần bảo vệ cả cấu hình đồng bộ và quyền. |
| LDAP/AD users | External directory | Database Bitbucket không thay thế backup của directory server. |
| SAML identity provider | External IdP | Lưu cấu hình, certificate và quy trình khôi phục IdP riêng. |
| Jira issue data | Jira database/service | Không nằm trong Bitbucket database; backup theo chính sách Jira. |

### Database backup phải theo vendor

Dùng công cụ và quy trình được hỗ trợ cho database đang triển khai, ví dụ:

- PostgreSQL: logical dump hoặc snapshot/PITR theo yêu cầu.
- SQL Server: backup/differential/log backup theo chính sách DBA.
- Oracle: RMAN hoặc snapshot theo cấu hình được hỗ trợ.

Không tự copy thư mục data của database đang chạy như một cách backup thông thường. Không dùng một lệnh dump đơn lẻ mà không phối hợp thời điểm với filesystem snapshot của Bitbucket.

## 6. Cấu hình ứng dụng và khóa mã hóa

Cấu hình quyết định Bitbucket kết nối database, xác thực người dùng, phục vụ Git và giải mã secret. Một số file cấu hình nằm trong shared home; một số customizations nằm trong installation directory hoặc hệ thống bên ngoài.

### Những file Atlassian yêu cầu đặc biệt bảo vệ

| Đường dẫn tương đối | Nội dung | Hậu quả nếu mất |
| --- | --- | --- |
| `${BITBUCKET_HOME}/shared/keys` | Encryption keys. | Bitbucket có thể không giải mã được secrets đã mã hóa. |
| `${BITBUCKET_HOME}/shared/secured` | Secured configuration data bổ sung. | Mất dữ liệu cấu hình bảo mật cần cho hoạt động. |
| `${BITBUCKET_HOME}/shared/secrets-config.yaml` | Cấu hình liên quan encrypted secrets. | Không thể khôi phục đầy đủ cách Bitbucket xử lý encrypted secrets. |
| `${BITBUCKET_HOME}/shared/bitbucket.properties` | Cấu hình các thuộc tính của Bitbucket, gồm một số thông tin kết nối và runtime. | Instance có thể khởi động sai cấu hình hoặc không kết nối đúng dependency. |

**Không được bỏ qua `shared/keys`, `shared/secured` hoặc `shared/secrets-config.yaml` chỉ vì đã backup database.** Atlassian cảnh báo mất các file này có thể khiến Bitbucket không hoạt động do không truy cập được encrypted secrets.

### Các cấu hình ngoài shared home cần inventory

- `server.xml` và các customizations của application container nếu có.
- `config/ssh-server-keys.pem` hoặc SSH server key files theo version/deployment.
- TLS certificates, private keys và truststore.
- JVM options, heap settings, service unit và startup environment.
- Reverse proxy, load balancer, DNS, firewall và SSH/HTTP endpoints.
- Cấu hình SMTP, LDAP/AD, SAML/SSO, OAuth và application links.
- Database endpoint, driver và connection settings.
- Marketplace apps/plugins và version tương thích.
- Cấu hình backup, monitoring, log forwarding và alert routing.

Đường dẫn có thể thay đổi giữa các phiên bản và cách cài đặt. Duy trì một inventory có version, owner và nguồn cấu hình; không đoán đường dẫn theo một máy chủ mẫu.

## 7. Bảo vệ secrets mà vẫn có thể khôi phục

Backup cấu hình thường chứa thông tin nhạy cảm. Cần bảo vệ đồng thời **nội dung mã hóa** và **khả năng giải mã**.

### Nguyên tắc

1. Giữ encryption keys và secured configuration theo đúng quy trình backup được phê duyệt.
2. Mã hóa backup khi truyền và khi lưu.
3. Giới hạn quyền đọc backup cho nhóm quản trị được chỉ định.
4. Lưu key recovery material ở vị trí an toàn, có kiểm soát truy cập và quy trình dual control nếu chính sách yêu cầu.
5. Không ghi password, token, private key hoặc secret value vào manifest, log backup hay ticket.
6. Ghi tham chiếu đến secret manager, owner, rotation date và cách cấp lại credential.
7. Kiểm tra quyền file và owner sau restore.
8. Kiểm tra giải mã secrets trong môi trường phục hồi trước khi đưa hệ thống về production.

### Backup manifest không chứa secret value

```yaml
# Mẫu inventory do tổ chức tự thiết kế, không phải cấu hình Bitbucket.
configuration:
  bitbucket_properties:
    backed_up: true
    path: shared/bitbucket.properties
  encryption_keys:
    backed_up: true
    path: shared/keys
    storage_class: restricted-encrypted
  secured_configuration:
    backed_up: true
    path: shared/secured
  secrets_config:
    backed_up: true
    path: shared/secrets-config.yaml
external_secrets:
  provider: approved-secret-manager
  recovery_reference: vault://platform/bitbucket/restore
  secret_values_in_manifest: false
```

Không sử dụng `vault://...` như địa chỉ thật; đó chỉ là định dạng minh họa. Manifest cần cho biết **secret được quản lý ở đâu**, không chứa chính secret.

## 8. Local home và shared home: backup gì, tái tạo gì?

Trong cluster, mỗi application node có local home riêng và cùng truy cập shared home.

| Thành phần | Ví dụ | Cách xử lý |
| --- | --- | --- |
| Shared repository data | Git repositories khi không dùng Mesh | Backup nhất quán cùng database. |
| Shared configuration | `bitbucket.properties`, secured settings, encryption keys | Backup đầy đủ và mã hóa. |
| Shared plugin data | Dữ liệu plugin đã cài | Backup; ghi version/plugin inventory. |
| Local logs | Application logs từng node | Retention/audit riêng; giữ theo yêu cầu điều tra. |
| Local cache | SCM cache, application cache | Thường tái tạo được; không coi là dữ liệu nguồn. |
| Temporary files | `tmp`, transient work files | Thường không cần phục hồi; xác minh trước khi loại trừ. |
| Node-specific config | JVM options, service settings, local certificates | Backup hoặc quản lý bằng configuration management. |

**Không áp dụng một danh sách exclude chung cho mọi phiên bản.** Một thư mục tên `cache` có thể tái tạo được, nhưng một plugin có thể lưu dữ liệu persistent ở vị trí riêng. Kiểm tra plugin documentation và home directory layout của phiên bản đang chạy trước khi loại trừ.

## 9. Nếu sử dụng Bitbucket Mesh

Khi Bitbucket Mesh quản lý repositories, repository data được lưu trên Mesh nodes. Atlassian yêu cầu backup **home directory của từng Mesh node**, nơi chứa repository data và Mesh logs.

### Inventory Mesh

| Tài sản | Cần lưu |
| --- | --- |
| Mesh node identity | Tên/ID node, địa chỉ, version và trạng thái. |
| Mesh home | Repository data và Mesh logs. |
| Node configuration | Cấu hình service, storage và network. |
| Replication state | Metadata cần thiết để kiểm tra tình trạng replicas theo công cụ hỗ trợ. |
| Credentials/certificates | Tham chiếu secret và chứng chỉ cần cho giao tiếp. |
| Bitbucket-side configuration | Mesh connection/configuration trong instance. |

### Yêu cầu backup

- Xác định toàn bộ Mesh nodes đang lưu repository.
- Sao lưu home directory của từng node theo quy trình được hỗ trợ.
- Đồng bộ thời điểm backup Mesh với shared home và database.
- Kiểm tra dung lượng, checksum/integrity và trạng thái repository replicas.
- Diễn tập phục hồi Mesh node và kiểm tra clone/fetch/push.
- Không chỉ backup một Mesh node rồi giả định toàn bộ repository đã được bảo vệ.

Atlassian DIY Backup mô tả rằng khi sử dụng Mesh để lưu repositories, backup scripts cần chạy trên **mỗi Mesh node** tại giai đoạn backup dữ liệu.

## 10. Search index và dữ liệu có thể tái tạo

Bitbucket Data Center có thể dùng remote OpenSearch cho search. Search indexes nằm trong data directory của OpenSearch.

Theo tài liệu Atlassian, các index này **không bắt buộc phải đưa vào backup** vì có thể xây dựng lại từ dữ liệu trong home directory và database.

| Tài sản | Vai trò | Quyết định backup |
| --- | --- | --- |
| Repository data | Source of truth cho Git | Bắt buộc. |
| Database | Source of truth cho collaboration metadata | Bắt buộc. |
| Mesh homes | Source of truth cho Git data khi dùng Mesh | Bắt buộc nếu dùng Mesh. |
| OpenSearch indexes | Dữ liệu dẫn xuất để tìm kiếm | Có thể rebuild; backup riêng nếu yêu cầu RTO đặc biệt. |
| Cache | Tăng hiệu năng | Thường tái tạo được. |
| Logs | Điều tra và audit | Lưu theo retention/security policy riêng. |

Không backup index nhưng phải bảo đảm có:

- Cấu hình kết nối OpenSearch.
- Credentials/certificate để Bitbucket kết nối.
- Phiên bản và cấu hình cluster search.
- Dung lượng và kế hoạch rebuild index.
- Monitoring để biết indexing đã hoàn tất và kết quả tìm kiếm đã đầy đủ.

**Có thể rebuild không đồng nghĩa phục hồi tức thời.** Trong khi index được tạo lại, người dùng có thể thấy search thiếu kết quả hoặc phản hồi chậm. Atlassian cũng mô tả phương án snapshot search ở tần suất thấp để rút ngắn thời gian rebuild cho hệ thống lớn. Đưa thời gian rebuild vào RTO nếu search là chức năng quan trọng.

Khi search server offline hoặc index chưa cập nhật, **core Bitbucket vẫn có thể tiếp tục hoạt động**; chức năng bị ảnh hưởng là search. Kết quả có thể chưa đầy đủ cho tới khi index rebuild xong.

## 11. Các hệ thống bên ngoài cũng cần bảo vệ

Bitbucket không phải một ứng dụng độc lập. Một số cấu hình quan trọng và dữ liệu nguồn nằm ngoài `BITBUCKET_HOME` và database.

| Hệ thống | Ví dụ phụ thuộc | Phương án bảo vệ |
| --- | --- | --- |
| Database service | PostgreSQL, SQL Server, Oracle | Backup/PITR, credentials và endpoint config. |
| Identity provider | LDAP/AD, SAML IdP | Backup directory/IdP theo owner; lưu metadata kết nối và certificates. |
| Network edge | Load balancer, reverse proxy, DNS, firewall | Configuration-as-code và backup cấu hình. |
| Certificates | TLS, SSH host keys, truststore | Backup private key có kiểm soát; theo dõi expiry. |
| Secret manager | Credentials, API tokens, signing secrets | Replication/backup riêng và recovery procedure. |
| Email | SMTP server, relay | Lưu cấu hình, credentials reference và DNS. |
| Jira/Confluence | Issue/project links, application links | Backup theo sản phẩm sở hữu dữ liệu. |
| CI/CD | Bamboo, Jenkins, runners, build agents | Backup config, credentials reference, jobs và plugin versions. |
| Monitoring/logging | Metrics, alerts, log collectors | Backup dashboards, alert rules và routing config. |

Một số Marketplace apps ghi dữ liệu ra vị trí riêng ngoài các nguồn core của Bitbucket. Inventory từng plugin, hỏi nhà cung cấp vị trí lưu persistent data và backup/restore riêng; không giả định snapshot shared home và database bao phủ mọi dữ liệu do plugin tạo.

Nếu Bitbucket được khôi phục nhưng LDAP/IdP, DNS hoặc database endpoint chưa hoạt động, người dùng vẫn có thể không đăng nhập hoặc không dùng được hệ thống. Vì vậy, kế hoạch khôi phục phải có **dependency map** và owner cho từng hệ thống.

## 12. Vì sao filesystem và database phải nhất quán?

Bitbucket liên tục ghi vào database và filesystem. Một thao tác như merge PR có thể cập nhật cả hai nguồn trong cùng một workflow.

### Ví dụ snapshot lệch thời điểm

```text
10:00:00  Backup database bắt đầu
10:00:30  Developer merge PR #42
10:01:00  Database snapshot hoàn tất
10:02:00  Filesystem snapshot hoàn tất

Database backup:
  PR #42 = MERGED

Filesystem backup:
  Merge commit của PR #42 chưa được ghi vào target ref
```

Khi restore, metadata và repository có thể không khớp. Integrity checker có thể phát hiện một số dạng mismatch giữa database và home directory, nhưng **không thể tạo lại mọi thông tin chưa tồn tại trong bản backup**.

### Nguyên tắc

- Chụp snapshot database và filesystem ở cùng một điểm thời gian hoặc càng sát nhau càng tốt.
- Nếu database hỗ trợ point-in-time recovery (PITR), khôi phục database về đúng thời điểm filesystem snapshot.
- Nếu dùng DIY Backup, phải thực hiện bước lock/drain/latch để bảo đảm Bitbucket ngừng thay đổi dữ liệu trong khoảng chụp snapshot cuối.
- Nếu dùng Mesh, thêm home của từng Mesh node vào cùng kế hoạch consistency.
- Ghi lại snapshot ID/time cho từng nguồn trong manifest.

Không dùng một bản `rsync` chạy liên tục trên repository đang được ghi rồi gọi đó là backup nhất quán. Atlassian cảnh báo việc sao chép filesystem trong khi repository thay đổi có thể gây corruption; replication cần công nghệ snapshot/replication bảo đảm tính nguyên tử và toàn vẹn dữ liệu.

## 13. Chọn chiến lược backup

Atlassian mô tả hai chiến lược chính cho Bitbucket Data Center: **Zero Downtime Backup** và **DIY Backup**.

| Tiêu chí | Zero Downtime Backup | DIY Backup |
| --- | --- | --- |
| Downtime khi backup | Không cần khóa ứng dụng nếu đáp ứng điều kiện kỹ thuật. | Khóa Bitbucket trong thời gian ngắn để tạo snapshot nhất quán. |
| Filesystem | Cần atomic block-level snapshot. | Dùng snapshot hoặc công cụ filesystem/database phù hợp. |
| Database | Snapshot/PITR cùng thời điểm với home snapshot. | Dump/snapshot sau khi ứng dụng đã drain/latch. |
| Mức độ tự động hóa | Cần script điều phối snapshot và restore theo vendor. | Cần tùy biến script theo database, filesystem và topology. |
| Phù hợp | Hệ thống có snapshot/PITR được hỗ trợ và cần backup thường xuyên. | Hệ thống chấp nhận maintenance lock ngắn. |

### 13.1. Zero Downtime Backup

Điều kiện quan trọng:

1. Shared home nằm trên volume có thể tạo **atomic block-level snapshots**, ví dụ EBS, LVM, NetApp, XFS hoặc ZFS theo tài liệu và hỗ trợ của nền tảng.
2. Database có thể tạo snapshot hoặc PITR về cùng thời điểm với snapshot filesystem.
3. Quy trình điều phối và khôi phục đã được kiểm thử.
4. Nếu dùng Mesh, từng Mesh home cũng phải được xử lý theo chiến lược snapshot nhất quán.

Zero Downtime Backup không có nghĩa có thể copy thư mục đang chạy tùy ý. Điểm quan trọng là snapshot của filesystem và database được khớp về thời gian và tính nhất quán.

### 13.2. DIY Backup

Quy trình mẫu của Atlassian có thể:

1. Chuẩn bị trước bằng incremental/differential copy khi Bitbucket còn hoạt động.
2. Lock instance vào maintenance mode.
3. Drain và latch các kết nối database/filesystem.
4. Tạo bản backup cuối cùng của database và filesystem.
5. Nếu dùng Mesh, chạy backup trên từng Mesh node.
6. Thông báo backup hoàn tất và unlock Bitbucket.
7. Archive các bản backup và lưu ở vị trí an toàn.

Atlassian cung cấp script mẫu, nhưng cần điều chỉnh cho database, storage và hệ điều hành cụ thể. Không coi ví dụ là script drop-in cho mọi môi trường; kiểm tra credential, quyền, đường dẫn, logging và cơ chế unlock trước khi chạy.

### 13.3. Snapshot khi dừng toàn bộ instance

Nếu không có snapshot/lock strategy phù hợp, tổ chức có thể lên maintenance window, dừng tất cả application nodes và snapshot home/database theo quy trình được hỗ trợ. Với cluster, không được chỉ dừng một node rồi copy shared data trong khi node khác tiếp tục ghi.

## 14. Lịch backup, retention và RPO/RTO

Atlassian khuyến nghị trong tài liệu Data recovery and backups:

- Backup **ít nhất hằng ngày**.
- Retain backup **ít nhất một tháng**.
- Lưu backup ở **offsite location**.
- Thường xuyên restore vào staging để kiểm tra chiến lược backup.

Đây là baseline; hệ thống quan trọng có thể cần chu kỳ ngắn hơn.

### Ma trận lịch mẫu

| Tài sản | Tần suất minh họa | Retention | Kiểm tra |
| --- | --- | --- | --- |
| Shared home / Git data | Hằng ngày hoặc theo RPO | Theo chính sách, ít nhất baseline đã duyệt | Snapshot status, Git integrity. |
| Database | Cùng thời điểm với filesystem snapshot; có thể thêm log/PITR | Theo RPO/RTO và audit | Restore DB và so sánh trạng thái. |
| Mesh node homes | Cùng lịch với home/database | Theo chính sách Git storage | Kiểm tra từng node và repository replicas. |
| Encryption keys/config | Khi thay đổi và cùng backup định kỳ | Theo key recovery policy | Kiểm tra khả năng giải mã trong môi trường test. |
| External config | Khi thay đổi + snapshot định kỳ | Theo version/control policy | Rebuild cấu hình từ source of truth. |
| Search config | Khi thay đổi | Theo môi trường | Kết nối lại và rebuild index. |
| Logs | Theo retention/audit | Theo compliance | Kiểm tra log collector và quyền truy cập. |

### RPO và RTO

- **RPO (Recovery Point Objective):** lượng thay đổi tối đa có thể chấp nhận mất. Ví dụ RPO 15 phút yêu cầu backup/replication và database recovery đáp ứng mốc đó.
- **RTO (Recovery Time Objective):** thời gian tối đa để đưa Bitbucket trở lại hoạt động. Ví dụ RTO 4 giờ phải tính cả database, filesystem, Mesh, secrets, DNS, login và kiểm thử.
- **RCO (Recovery Cost Objective):** mức chi phí tổ chức chấp nhận cho giải pháp DR nếu sử dụng trong business continuity plan.

Đặt RPO/RTO riêng cho Git, database, Mesh, configuration và external identity. Nếu database được backup mỗi 5 phút nhưng filesystem chỉ mỗi ngày, toàn instance vẫn không đạt RPO 5 phút.

## 15. Thiết kế quy trình backup theo dependency

### Trước khi backup

- Ghi version/build của Bitbucket và topology.
- Xác nhận trạng thái application nodes, database, shared home, Mesh và search.
- Kiểm tra dung lượng backup target và snapshot quota.
- Xác định thời điểm backup và maintenance window nếu có.
- Xác nhận quyền của backup service account.
- Kiểm tra key material và secret references có trong phạm vi backup.
- Ghi backup ID và thời điểm UTC.
- Thông báo owner của CI/release nếu cần lock Bitbucket.

### Trong khi backup

- Chạy đúng quy trình Zero Downtime hoặc DIY đã phê duyệt.
- Ghi snapshot ID của database và filesystem.
- Xác nhận database và filesystem được snapshot ở thời điểm nhất quán.
- Nếu dùng Mesh, kiểm tra từng Mesh node hoàn tất backup.
- Ghi lỗi, retries và component nào chưa hoàn tất.
- Không unlock/đánh dấu complete trước khi trạng thái backup được xác nhận.

### Sau backup

- Kiểm tra archive/snapshot tồn tại và có kích thước hợp lý.
- Ghi checksum/manifest và đẩy bản sao ra offsite.
- Mã hóa dữ liệu và kiểm tra ACL.
- Kiểm tra job logs, snapshot IDs và retention policy.
- Tạo cảnh báo nếu bất kỳ nguồn bắt buộc nào bị thiếu.
- Đưa một bản vào lịch restore test định kỳ.

## 16. Thứ tự khôi phục khi có sự cố

Khôi phục Bitbucket phải khôi phục **đúng phiên bản và đúng trạng thái dữ liệu**. Không khởi động ứng dụng trước khi home/database/configuration đã sẵn sàng.

### Trình tự tham khảo

```mermaid
flowchart TD
    A["Declare incident / chọn restore point"] --> B["Stop Bitbucket trên tất cả application nodes"]
    B --> C["Stop remote search nếu runbook yêu cầu"]
    C --> D["Khôi phục shared home / Git data"]
    D --> E["Khôi phục database tại cùng thời điểm"]
    E --> F{"Có dùng Mesh?"}
    F -->|"Có"| G["Khôi phục home của từng Mesh node"]
    F -->|"Không"| H["Tiếp tục"]
    G --> H
    H --> I["Khôi phục config, encryption keys và certificates"]
    I --> J["Kiểm tra ownership, permissions và dependency"]
    J --> K["Start Bitbucket theo runbook"]
    K --> L["Chạy integrity check nếu cần"]
    L --> M["Rebuild search index nếu cần"]
    M --> N["Smoke test Git, PR, permissions, integrations"]
    N --> O["Mở lại traffic và theo dõi"]
```

### Các bước cụ thể

1. Xác định restore point được phê duyệt và xác nhận manifest của cả database/filesystem.
2. Ngăn người dùng và CI tiếp tục ghi vào instance đang lỗi.
3. Dừng tất cả Bitbucket application nodes theo hướng dẫn của phiên bản.
4. Dừng search service nếu quy trình restore yêu cầu.
5. Chuẩn bị restore target theo hướng dẫn công cụ; không ghi đè một home/database đang chứa dữ liệu cần giữ.
6. Restore shared home/filesystem snapshot.
7. Restore database snapshot hoặc PITR về **cùng thời điểm**.
8. Nếu dùng Mesh, restore home directory của từng Mesh node theo quy trình.
9. Khôi phục `bitbucket.properties`, encryption keys, secured configuration, certificates và các cấu hình bên ngoài.
10. Kiểm tra owner/group, file permissions, mount points, database connection và version compatibility.
11. Start Bitbucket theo trình tự chính thức.
12. Chạy integrity checker nếu có khả năng database và home không nhất quán.
13. Rebuild search index nếu cần.
14. Kiểm tra Git operations, PR, comments, permissions, SSH/HTTP, webhooks và CI integration.
15. Chỉ mở lại traffic production sau khi smoke tests và owner xác nhận đạt.

**Không restore trực tiếp lên một home directory/database đang chứa dữ liệu cần giữ.** Tạo restore target đúng quy trình, xác minh trước khi ghi đè và có phê duyệt của người sở hữu dữ liệu.

## 17. Integrity checker: làm được gì và không làm được gì?

Bitbucket Data Center có integrity checker để tìm và xử lý một số khác biệt giữa **database** và **home directory**, ví dụ PR được đánh dấu Merged nhưng merge commit không có trên target ref trong bản snapshot.

Theo tài liệu Atlassian, có thể kích hoạt qua thuộc tính trong shared `bitbucket.properties`:

```properties
# Chỉ là ví dụ cho restore theo hướng dẫn Atlassian.
disaster.recovery=true
```

Sau khi restore và integrity check hoàn tất, tắt lại:

```properties
disaster.recovery=false
```

Thực hiện theo hướng dẫn của đúng version và runbook; không bật tùy tiện trên production đang có thay đổi.

### Checker có thể hỗ trợ

- Phát hiện một số mismatch giữa trạng thái PR trong database và repository state trong home directory.
- Điều chỉnh một số trường hợp PR merge/reopen để khôi phục tính nhất quán.
- Hỗ trợ phục hồi metadata liên quan repository/PR sau snapshot lệch thời điểm.

### Checker không thể

- Khôi phục thông tin không tồn tại trong database hoặc home snapshot.
- Bù lại các commit/PR/comments được tạo sau restore point.
- Thay thế backup database và filesystem.
- Phát hiện mọi lỗi nội bộ của Git objects hoặc tự sửa mọi dạng repository corruption.
- Thay thế `git fsck` khi nghi ngờ repository bị hỏng bên trong.

Nếu repository corruption không phải do mismatch giữa database và home, cần kiểm tra Git repository cụ thể, lưu log và làm theo hướng dẫn phục hồi repository hoặc liên hệ Atlassian Support.

## 18. Bảo mật và quản trị quyền đối với backup

Backup Bitbucket có thể chứa toàn bộ source code, lịch sử PR, thông tin người dùng và secret encryption material. Bản sao lưu phải được coi là **tài sản có độ nhạy cảm tương đương hoặc cao hơn hệ thống production**.

### Kiểm soát bắt buộc

- Mã hóa khi truyền và khi lưu.
- Tách quyền backup operator, restore operator và người có quyền đọc archive.
- Hạn chế quyền filesystem/database service account theo least privilege.
- Dùng MFA và audit cho kho backup.
- Lưu bản sao offsite hoặc account/project tách biệt với production.
- Áp dụng immutable retention nếu nền tảng hỗ trợ.
- Không để encryption keys và backup data cùng một vùng quyền truy cập không kiểm soát.
- Không ghi token/password/private key vào log hoặc manifest.
- Theo dõi truy cập, download, restore và xóa backup.
- Xoay vòng credential theo policy, nhưng giữ quy trình phục hồi các secret cũ cần thiết cho restore.

### Rủi ro nếu bảo vệ không đúng

| Sai sót | Hậu quả |
| --- | --- |
| Backup bucket công khai hoặc ACL quá rộng | Rò rỉ source code và dữ liệu nội bộ. |
| Backup encrypted nhưng mất encryption keys | Không giải mã được secured secrets. |
| Keys được lưu cùng archive với quyền giống nhau | Một sự cố tài khoản có thể làm lộ cả dữ liệu và chìa khóa. |
| Restore account có quyền admin dùng chung | Khó audit và tăng blast radius. |
| Manifest chứa token/password | Lộ credential qua log hoặc báo cáo. |
| Không có immutable/offsite copy | Attacker hoặc thao tác nhầm có thể xóa cả production và backup. |

## 19. Manifest mô tả chính xác những gì đã được bảo vệ

Mỗi lần backup nên có một manifest giúp người trực biết snapshot nào thuộc cùng một restore point.

### Ví dụ manifest JSON

```json
{
  "backup_id": "bbdc-prod-20261215T010000Z",
  "bitbucket": {
    "version": "11.0.x",
    "topology": "cluster",
    "application_nodes": 3,
    "mesh_enabled": true
  },
  "restore_point": {
    "timestamp_utc": "2026-12-15T01:00:00Z",
    "database_snapshot_id": "db-snapshot-reference",
    "shared_home_snapshot_id": "shared-home-snapshot-reference",
    "mesh_nodes": [
      "mesh-01-snapshot-reference",
      "mesh-02-snapshot-reference",
      "mesh-03-snapshot-reference"
    ]
  },
  "configuration": {
    "bitbucket_properties": "backed-up",
    "encryption_keys": "backed-up-restricted",
    "secured_configuration": "backed-up-restricted",
    "secrets_config": "backed-up-restricted",
    "external_config_bundle": "config-revision-abc123"
  },
  "validation": {
    "snapshot_consistency": "verified",
    "integrity_check": "not_run",
    "restore_test": "scheduled"
  }
}
```

Đây là schema minh họa do tổ chức tự thiết kế, không phải định dạng chuẩn của Bitbucket. Không ghi ID giả hoặc `verified` nếu chưa có bằng chứng. Nếu một thành phần không backup được, ghi rõ `missing`, `not_applicable` hoặc `failed` thay vì đánh dấu toàn bộ instance `complete`.

### Các trường cần có

- Backup ID và restore point UTC.
- Bitbucket version/build, topology và node inventory.
- Database snapshot ID/time.
- Shared home snapshot ID/time.
- Danh sách Mesh node snapshot IDs nếu dùng.
- Configuration revision và key recovery reference.
- Checksum, encryption, storage location và retention expiry.
- Backup job status, lỗi và retry.
- Restore test date, kết quả và RPO/RTO thực tế.

## 20. Tình huống: Git còn nhưng PR metadata không khớp sau restore

**Bối cảnh giả định:** Sau sự cố storage, nhóm restore Git repository từ snapshot 01:00 nhưng database được restore từ snapshot 01:10. Một PR được merge trong khoảng thời gian giữa hai snapshot.

| Thành phần | Restore point | Trạng thái |
| --- | --- | --- |
| Git repository | 01:00 | Chưa có merge commit của PR #42. |
| Database | 01:10 | PR #42 được ghi là Merged. |
| Shared configuration | 01:00 | Có đủ `bitbucket.properties` và encryption keys. |
| Mesh homes | 01:00 | Đồng bộ với Git snapshot. |

### Triệu chứng

- PR #42 hiển thị Merged.
- Target branch không có merge commit tương ứng.
- Người dùng không chắc có nên merge lại PR.
- CI status hoặc review activity có thể không khớp với lịch sử Git.

### Cách xử lý

1. Dừng thao tác ghi mới nếu còn nguy cơ làm trạng thái sai lệch thêm.
2. Ghi nhận snapshot IDs và timestamps của database, shared home và Mesh.
3. Đối chiếu PR #42, source/target refs và commit SHA.
4. Kiểm tra integrity checker theo hướng dẫn phiên bản đang chạy.
5. Nếu checker báo mismatch, lưu log và để quy trình được hỗ trợ xử lý.
6. Nếu dữ liệu thiếu nằm ngoài restore point, xác định có backup gần hơn hoặc transaction logs/PITR không.
7. Không tự tạo merge commit mới chỉ để làm PR hiển thị nhất quán trước khi xác minh repository state.
8. Sau khi xử lý, kiểm tra Git refs, PR status, comments, permissions và build integrations.

**Bài học:** Database và filesystem có thể đều khôi phục thành công về mặt kỹ thuật nhưng không thuộc cùng một thời điểm. Backup consistency quan trọng hơn việc chỉ nhìn thấy hai file backup tồn tại.

## 21. Lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra |
| --- | --- | --- |
| Git repositories có nhưng PR/comments bị thiếu. | Chỉ backup filesystem, không backup database hoặc DB snapshot quá cũ. | Kiểm tra DB snapshot ID/time và restore point. |
| PR hiển thị Merged nhưng target branch thiếu commit. | Database và home snapshot không nhất quán. | Kiểm tra thời gian snapshot, integrity checker và Git refs. |
| Bitbucket không giải mã được secured secrets sau restore. | Thiếu encryption keys hoặc secured config. | Kiểm tra `shared/keys`, `shared/secured`, `secrets-config.yaml`. |
| Cluster node khởi động nhưng không đọc được dữ liệu chung. | Shared home chưa mount hoặc mount sai path/permission. | Kiểm tra mount trên từng node và UID/GID. |
| Mesh repositories thiếu sau DR. | Chưa backup/restore home của tất cả Mesh nodes. | Đối chiếu Mesh node inventory và snapshot IDs. |
| Search không có kết quả sau restore. | Index chưa được rebuild hoặc OpenSearch config sai. | Kiểm tra remote search connectivity và indexing logs. |
| Restore test ghi nhầm vào production database. | Không tách môi trường và endpoint. | Dừng thao tác, incident response và kiểm tra DB target trước khi thử lại. |
| Git repository corruption nhưng integrity checker báo sạch. | Checker không kiểm tra mọi lỗi nội bộ Git objects. | Dùng `git fsck --full` trên repository liên quan. |
| Backup thành công nhưng restore thất bại. | Chưa test quyền, keys, version, DB compatibility hoặc ownership. | Thực hiện restore drill và ghi đầy đủ dependency. |
| Snapshot database và filesystem lệch nhiều phút. | Backup không có orchestration hoặc PITR. | Điều chỉnh quy trình để chụp gần cùng thời điểm. |
| Search rebuild quá lâu. | Index lớn, capacity hoặc indexing throughput không đủ. | Đo rebuild duration, disk/CPU và cập nhật RTO. |
| Không thể xác định backup nào dùng cho restore. | Thiếu manifest và snapshot IDs. | Bổ sung manifest, checksum và restore point UTC. |

## 22. Bài thực hành

**Bối cảnh sandbox:** Tổ chức `acme-dev` vận hành Bitbucket Data Center cluster gồm ba application nodes, external PostgreSQL database, shared NFS, ba Mesh nodes và remote OpenSearch. Bài thực hành chỉ dùng dữ liệu mô phỏng; không chạy restore trên production.

### Phần A — Phân loại tài sản

Phân loại các thành phần sau vào **filesystem/shared home**, **database**, **Mesh home**, **configuration/external** hoặc **rebuildable**:

1. Git commits và branches.
2. PR comments và approval activity.
3. User/group permissions.
4. `shared/keys`.
5. `shared/secured`.
6. `shared/secrets-config.yaml`.
7. `bitbucket.properties`.
8. Mesh repository data.
9. OpenSearch indexes.
10. Local application cache.
11. TLS private key.
12. Database transaction logs.
13. SMTP configuration.
14. External LDAP directory.
15. Git repository integrity data.

### Phần B — Kiểm tra consistency

Giả sử:

- Shared home snapshot: `2026-12-15T01:00:00Z`.
- Database snapshot: `2026-12-15T01:07:00Z`.
- Mesh node 1: `01:00:00Z`.
- Mesh node 2: `01:00:00Z`.
- Mesh node 3: `01:00:00Z`.

Trả lời:

1. Restore point này đã được chứng minh nhất quán chưa?
2. Điều gì có thể xảy ra nếu PR merge trong 7 phút lệch?
3. Database có thể PITR về thời điểm nào để khớp filesystem snapshot?
4. Vì sao không nên chỉ lấy database snapshot mới nhất?
5. Bản backup cần ghi trường nào để phát hiện vấn đề này?

### Phần C — Chọn chiến lược backup

Tổ chức có filesystem hỗ trợ atomic block-level snapshots và database hỗ trợ PITR. Họ cần backup mỗi giờ, không muốn maintenance downtime.

1. Zero Downtime Backup có phù hợp không?
2. Điều kiện snapshot cần đáp ứng là gì?
3. Nếu một Mesh node không hỗ trợ snapshot, phần đó phải được xử lý ra sao?
4. Nếu không thể tạo snapshot atomic, nên xem xét phương án nào?
5. Vì sao `rsync` đang chạy trên repository không đủ để khẳng định consistency?

### Phần D — Lập kế hoạch restore

Một sự cố làm mất shared storage. Database và ba Mesh node còn backup. Hãy viết trình tự:

- Ngăn các application nodes tiếp tục ghi.
- Restore shared home và configuration.
- Restore database về cùng thời điểm.
- Restore Mesh node homes.
- Khôi phục encryption keys/secured config.
- Khởi động và chạy integrity checks nếu cần.
- Rebuild search index.
- Test Git, PR, permissions, secrets, webhooks và CI integrations.

Nêu rõ ai chịu trách nhiệm cho database, storage, security keys và application.

### Phần E — Câu hỏi tự kiểm tra

1. Database có lưu Git commit objects không?
2. Shared home khác local home như thế nào?
3. Khi dùng Mesh, cần backup home của bao nhiêu node?
4. Những loại metadata nào nằm trong database?
5. Ba đường dẫn nào Atlassian yêu cầu bảo vệ để giải mã secrets?
6. Vì sao database và filesystem snapshot phải cùng thời điểm?
7. Zero Downtime Backup cần loại snapshot filesystem nào?
8. DIY Backup lock/drain Bitbucket để làm gì?
9. OpenSearch index có nhất thiết phải backup không?
10. Integrity checker có sửa được Git object corruption không?
11. Nếu database được restore mới hơn filesystem, rủi ro nào có thể xảy ra?
12. Vì sao một bản backup có checksum vẫn chưa đủ?
13. Vì sao phải backup TLS/SSH/config ngoài database và home?
14. Khi restore test, tại sao phải tách endpoint và database khỏi production?
15. Điều kiện nào để đánh dấu backup complete?

**Gợi ý:** (1) không; (2) shared dùng chung giữa cluster nodes, local riêng từng node; (3) tất cả Mesh nodes lưu repository; (4) PR/comments/users/groups/permissions; (5) `shared/keys`, `shared/secured`, `shared/secrets-config.yaml`; (6) để giữ trạng thái PR/Git nhất quán; (7) atomic block-level; (8) ngừng thay đổi và drain/latch kết nối; (9) thường có thể rebuild; (10) không; (11) PR status có thể không khớp refs; (12) checksum chỉ xác nhận byte không đổi, không xác nhận dữ liệu đầy đủ hoặc nhất quán; (13) đó là dependency bên ngoài; (14) tránh ghi nhầm/ảnh hưởng dữ liệu production; (15) tất cả nguồn bắt buộc có manifest, consistency, integrity và restore test theo phạm vi.

## 23. Checklist trước khi xác nhận dữ liệu đã được bảo vệ

- [ ] Đã xác định topology single-node hay cluster và vị trí `BITBUCKET_HOME`.
- [ ] Đã phân biệt installation directory, local home và shared home.
- [ ] Git repository data được backup từ đúng storage location.
- [ ] Database được backup bằng công cụ được hỗ trợ.
- [ ] Database snapshot và filesystem snapshot có restore point nhất quán.
- [ ] Nếu dùng Mesh, đã backup home directory của từng Mesh node.
- [ ] `shared/keys` đã được backup và có quy trình phục hồi khóa.
- [ ] `shared/secured` và `shared/secrets-config.yaml` đã được bảo vệ.
- [ ] `shared/bitbucket.properties` và cấu hình liên quan đã được lưu.
- [ ] `server.xml`, SSH/TLS keys, JVM/service config đã được inventory theo version.
- [ ] LDAP/AD, SAML, SMTP, database, proxy, load balancer và DNS có owner/backup riêng.
- [ ] Search index được phân loại đúng là dữ liệu có thể rebuild; đã có cấu hình OpenSearch.
- [ ] Backup được mã hóa, offsite và có ACL phù hợp.
- [ ] Manifest có snapshot IDs, timestamps, version, checksum và component status.
- [ ] Backup frequency, retention, RPO/RTO đã được phê duyệt.
- [ ] Có restore drill trong staging/sandbox.
- [ ] Đã kiểm tra Git repository integrity và PR/database consistency.
- [ ] Integrity checker được dùng đúng mục đích, không thay Git fsck.
- [ ] Sau restore, đã kiểm tra secrets, Git operations, PRs, permissions và integrations.
- [ ] Không đánh dấu complete nếu bất kỳ nguồn bắt buộc nào còn thiếu hoặc chưa xác minh.

## 24. Tài liệu Atlassian tham khảo

1. [Data recovery and backups — Bitbucket Data Center](https://confluence.atlassian.com/bitbucketserver/data-recovery-and-backups-776640050.html): các nguồn dữ liệu cốt lõi, encryption keys/configuration, backup frequency, retention và chiến lược backup.
2. [Bitbucket zero downtime backup — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/bitbucket-zero-downtime-backup-829920023.html): atomic block-level filesystem snapshots, database snapshot/PITR và restore.
3. [Bitbucket DIY Backup](https://confluence.atlassian.com/bitbucketserver/bitbucket-diy-backup-776640056.html): lock/drain/latch, backup home/database, Mesh node backup và ví dụ script.
4. [Install Bitbucket Data Center — 11.0](https://confluence.atlassian.com/bitbucketserver/install-bitbucket-data-center-872139817.html): local home, shared home, external database, NFS và cấu hình cluster.
5. [Running integrity checks in Bitbucket Data Center — 11.0](https://confluence.atlassian.com/bitbucketserver/running-integrity-checks-in-bitbucket-data-center-834210568.html): `disaster.recovery`, DB/home mismatch và giới hạn của integrity checker.
6. [Disaster recovery guide — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/disaster-recovery-guide-for-bitbucket-data-center-833940586.html): replication, standby system, RPO/RTO và phục hồi site.
7. [Configuration properties — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/configuration-properties-776640155.html): cấu hình `bitbucket.properties` và các thuộc tính hệ thống.
8. [Set the home directory — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/set-the-home-directory-776640890.html): vai trò của `BITBUCKET_HOME`, nội dung home và bảo vệ thư mục.
9. [Supported platforms — Data Center 11.0](https://confluence.atlassian.com/bitbucketserver/supported-platforms-776640981.html): phiên bản OS, Java, database và thành phần được hỗ trợ.

## Tổng kết

Để bảo vệ Bitbucket Data Center, hãy tách rõ **Git repository data trên filesystem, metadata trong database, home của từng Mesh node và cấu hình/khóa mã hóa**. Backup phải giữ được mối quan hệ giữa các nguồn dữ liệu tại cùng một restore point. Đặc biệt, bảo vệ `shared/keys`, `shared/secured` và `shared/secrets-config.yaml`; không coi OpenSearch index là nguồn dữ liệu gốc; và không dùng integrity checker thay cho Git integrity checks. Một chiến lược đáng tin cần có **snapshot nhất quán, mã hóa, offsite retention, manifest, RPO/RTO và restore drill**. Chỉ khi phục hồi được repository, PR metadata, secrets và các dependency cần thiết mới có thể xác nhận toàn bộ instance đã được bảo vệ.
