# Dữ liệu cần sao lưu ngoài realm export

## Mục tiêu và phạm vi

Một file realm export có thể chứa nhiều cấu hình danh tính, nhưng không phải bản sao phục hồi đầy đủ của hệ thống Keycloak. Nếu database mất, registry không còn image cũ, kho bí mật không truy cập được hoặc private key TLS không còn, có file JSON chưa chắc giúp dịch vụ đăng nhập hoạt động lại đúng và an toàn.

Bài mở đầu chương **Sao lưu và nâng cấp** giúp bạn:

- Phân biệt realm export, backup database và bộ tài sản phục hồi hệ thống.
- Kiểm kê dữ liệu, khóa, bí mật, cấu hình và artifact ngoài export.
- Xây dựng một backup set có phiên bản và các phụ thuộc nhất quán.
- Bảo vệ bản sao như tài sản an ninh có giá trị cao.
- Định nghĩa điều kiện restore thành công và thử các luồng quan trọng.
- Xử lý nguy cơ phục hồi lại quyền, phiên hoặc credential đã bị thu hồi.

Ví dụ sử dụng Keycloak làm nền tảng danh tính tập trung cho nhiều ứng dụng OIDC/SAML, có LDAP, SMTP và IdP ngoài. Nội dung áp dụng cho hạ tầng bảo mật chung, độc lập ngôn ngữ/framework ứng dụng. Cách backup cụ thể phải theo release, database và topology được tổ chức chọn.

## 1. Realm export giải quyết phần nào?

### 1.1. Export là biểu diễn dữ liệu theo một cơ chế

Keycloak có export/import qua CLI và một số chức năng qua Admin Console. Phạm vi, dữ liệu nhạy cảm và điều kiện nhất quán không giống nhau. Không nên gọi mọi file tải từ giao diện là “backup toàn bộ realm”.

Hướng dẫn hiện hành nêu CLI export không bao gồm user/admin events, persisted sessions, workflow state và revoked tokens. Tính nhất quán của export không được bảo đảm nếu các node tiếp tục thay đổi dữ liệu; tài liệu yêu cầu quy trình dừng phù hợp trước CLI export. Xem [Keycloak: Importing and exporting realms](https://www.keycloak.org/server/importExport).

Một export bỏ qua user theo tùy chọn càng không thể được dùng như bản sao danh tính đầy đủ. Partial export ở giao diện có phạm vi khác và có thể che giá trị nhạy cảm; chuỗi đã che không phải credential để khôi phục.

### 1.2. Không suy từ tên file

Để biết artifact có gì, ghi:

```text
Cơ chế tạo: CLI / Admin Console / công cụ khác
Release và tùy chọn
Realm/phạm vi được chọn
Có/không dữ liệu người dùng theo quy trình
Điều kiện nhất quán lúc tạo
Những dữ liệu không được cơ chế bao phủ
Cách bảo vệ và cách thử import
```

Một file lớn hoặc có tên `full-backup.json` không chứng minh đầy đủ. Cũng không được mặc định file export là đã an toàn để đưa vào Git vì một số trường trên UI hiển thị dấu che.

### 1.3. Vai trò đúng của export

Export có thể hữu ích cho migration, dựng cấu hình hoặc một số kịch bản phục hồi trong phạm vi đã kiểm chứng. Nó nên được đặt cạnh backup/database/configuration strategy, không thay toàn bộ các phần đó.

Nếu tổ chức chọn một quy trình export/import cho mục tiêu cụ thể, phải chấp nhận và thử những giới hạn của mục tiêu đó, không giữ nguyên lời hứa bảo toàn mọi phiên và lịch sử như một bản restore đầy đủ.

## 2. Bộ phục hồi cần ba nhóm tài sản

```mermaid
flowchart LR
    D[Dữ liệu bền và trạng thái cần giữ] --> R[Hệ thống khôi phục được]
    A[Artifact và cấu hình tương thích] --> R
    K[Khóa, bí mật và quyền truy cập phụ thuộc] --> R
    R --> V[Kiểm chứng đăng nhập, token, quyền và tích hợp]
```

Cần biết cả **giá trị** lẫn **khả năng truy cập giá trị**. Có một tham chiếu Vault mà không có quyền đọc không đủ; có backup đã mã hóa mà mất khóa giải mã cũng không đủ.

Một số tài sản có thể tái tạo từ nguồn được quản lý thay vì sao chép file nguyên trạng. Điều kiện là nguồn đó tồn tại, có thể truy cập khi sự cố xảy ra và việc tái tạo đã được đo trong RTO.

## 3. Database: nền tảng của trạng thái bền

### 3.1. Phạm vi cần kiểm kê

Database có thể chứa dữ liệu người dùng, client, role, group, realm, cấu hình, credential/khóa theo provider, các trạng thái phiên và dữ liệu khác theo phiên bản/tính năng. Events chỉ có trong nguồn tương ứng khi thực sự được cấu hình lưu; listener bên ngoài có kho riêng.

Không chọn vài bảng nhìn có vẻ quan trọng rồi dump riêng mà coi là backup hỗ trợ. Quan hệ schema, metadata migration và tính nhất quán transaction cần được giữ bằng phương pháp của database được chọn.

Hướng dẫn nâng cấp yêu cầu backup database theo tài liệu của hệ quản trị; xem [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/).

### 3.2. Backup database nhất quán khác copy thư mục

Dùng cơ chế backup/snapshot/PITR được database hoặc dịch vụ managed hỗ trợ. Xác định:

- Backup có nhất quán transaction không?
- Điểm thời gian nào có thể khôi phục?
- Cần full backup, incremental hoặc log chain nào?
- Dữ liệu/schema, quyền, cấu hình và khóa mã hóa nào nằm ngoài artifact?
- Restore cần phiên bản engine hoặc điều kiện tương thích nào?

Không copy trực tiếp file database đang hoạt động bằng công cụ file thông thường rồi giả định nó nhất quán. Không coi snapshot của một volume là đủ nếu phương pháp database cần phối hợp/log bổ sung.

### 3.3. Không áp quy tắc CLI export cho mọi loại backup

Yêu cầu dừng các node để bảo đảm CLI export không đồng nghĩa mọi backup database đều bắt buộc phải tắt Keycloak. Database có thể có phương pháp backup online nhất quán được hỗ trợ.

Chọn theo tài liệu engine/dịch vụ và thử restore. Nếu dùng cửa sổ dừng để đạt một điểm nhất quán cho kế hoạch cụ thể, ghi rõ phạm vi dừng và cách khởi động lại.

### 3.4. Replica không thay backup

Replica hỗ trợ một số mục tiêu sẵn sàng, nhưng xóa nhầm hoặc dữ liệu hỏng về logic có thể được sao chép. Backup/PITR giải quyết khả năng quay lại một trạng thái đã biết.

Database HA cũng không thay kiểm soát quyền xóa backup. Nếu cùng một credential có thể sửa production và xóa mọi bản sao, phạm vi phục hồi có thể bị mất cùng một sự cố.

## 4. Session và trạng thái không được export bao phủ

### 4.1. Phân biệt dữ liệu bền và dữ liệu tạm

Tùy release và chế độ, user/client/offline session cùng các trạng thái khác có thể được lưu ở database hoặc một cơ chế state tương ứng. Những dữ liệu chỉ ở bộ nhớ không tự có mặt trong database backup.

Ghi rõ:

| Trạng thái | Câu hỏi phục hồi |
|---|---|
| Phiên SSO/user/client lưu bền | Backup có bao phủ và phù hợp policy sau restore không? |
| Offline access | Grant và dữ liệu phía client/nguồn ngoài còn khớp không? |
| Authentication flow đang dở | Có chấp nhận người dùng phải bắt đầu lại không? |
| Login failure/replay/revocation state | Nằm ở đâu trong release/topology, restore có thể làm cũ trạng thái nào? |
| Workflow/extension state | Có nguồn dữ liệu ngoài hoặc store riêng không? |

Không đưa ra lời hứa “mọi người vẫn đăng nhập như cũ” chỉ dựa vào việc user record còn. Cũng không cố chụp mọi bộ nhớ cache như một phương pháp chung nếu kiến trúc không hỗ trợ phục hồi chúng theo cách đó.

### 4.2. Phục hồi trạng thái cũ có tác động an ninh

Một backup trước lúc thu hồi quyền có thể chứa role hoặc grant cũ. Một session đã bị kết thúc sau thời điểm backup có thể xuất hiện lại trong trạng thái được khôi phục nếu cơ chế đó được backup bao phủ.

Cần kế hoạch đối chiếu những thay đổi an ninh sau điểm restore: khóa bị lộ, credential đã xoay, quyền đã thu hồi, tài khoản bị vô hiệu hóa và yêu cầu riêng tư đã xử lý.

Đăng xuất ở Keycloak không tự làm mọi API xác minh JWT cục bộ bỏ token cũ ngay. Khi cần rút quyền khẩn cấp sau restore, phải phối hợp nơi thực sự chấp nhận token theo thiết kế, không chỉ thay trạng thái database.

## 5. Artifact và cấu hình server ngoài database

### 5.1. Giữ phiên bản có thể tái tạo

Bộ phục hồi cần biết:

- Bản phân phối và release Keycloak.
- Image digest hoặc artifact checksum được phê duyệt.
- Build options và feature flags.
- Các thành phần tùy chỉnh đã đóng gói.
- Phiên bản Operator/CRD nếu dùng.
- Môi trường nền và điều kiện tương thích cần thiết.

Không chỉ lưu một tag `latest` hoặc đường tải bên ngoài không có kế hoạch duy trì. Nếu registry gốc không khả dụng trong sự cố, phải biết artifact còn ở đâu và ai có quyền lấy.

### 5.2. Cấu hình có hiệu lực đến từ nhiều nguồn

Tệp `keycloak.conf` chưa chắc là nguồn duy nhất. CLI, environment, nguồn bí mật và cấu hình do nền tảng sinh có thể ghi đè. Xem [Keycloak: Configuring Keycloak](https://www.keycloak.org/server/configuration).

Sao lưu hoặc tái tạo được:

| Thành phần | Ví dụ |
|---|---|
| File/config được quản lý | Database host, hostname, TLS paths, logging |
| Runtime arguments | Những tham số triển khai thực tế |
| Environment không nhạy cảm | Giá trị theo môi trường và mapping |
| Secret references | Tên/alias/version và cách phân giải |
| Build metadata | Engine/tính năng và artifact tương ứng |
| Chính sách vận hành | Queue, pool, cache và cấu hình topology được hỗ trợ |

Không dump mọi environment có secret vào một file “backup cấu hình” đọc rộng. Tách giá trị bí mật khỏi metadata của backup set.

### 5.3. Theme và provider/extension

Theme, template email, tài nguyên giao diện và provider tùy chỉnh có thể ảnh hưởng đăng nhập/MFA/federation. Một database restore không tự cung cấp các file hoặc image chứa chúng.

Giữ source/artifact được quản lý, checksum, dependency và hướng dẫn build/deploy tương ứng. Việc có source không bảo đảm build được ngay khi dependency bên ngoài không còn; tùy RTO, cần giữ artifact đã được phê duyệt.

Không tự sao chép một provider cũ sang release mới rồi coi là phục hồi tương thích. Phải theo đường nâng cấp và kiểm thử chức năng thực tế.

## 6. Khóa, chứng thư và kho bí mật

### 6.1. Khóa ký realm

Xác định vật liệu khóa nằm trong database, file provider, kho ngoài hay thiết bị quản lý khóa. Không mặc định export nào cũng chứa đầy đủ private key hoặc mọi tham chiếu cần thiết.

Nếu nguồn khóa ở ngoài, cần kế hoạch phục hồi **khả năng sử dụng khóa** theo cơ chế của nguồn đó. Với khóa không được phép export, không tìm cách xuất trái chính sách; dựa vào backup/HA/recovery được nhà cung cấp hỗ trợ và quyền được ủy quyền.

Khôi phục realm nhưng mất khóa phù hợp có thể ảnh hưởng xác minh/đăng nhập, token/cookie hoặc trust đã cấu hình. Thay khóa bằng một cặp mới là một quyết định xoay/khôi phục tin cậy, không phải cách thay file tương đương không có tác động.

### 6.2. TLS server, client và trust material

Cần có hoặc tái cấp được:

- Chứng thư/private key tại proxy hoặc listener Keycloak.
- Chứng thư/private key client cho mTLS nếu có.
- CA/truststore phù hợp database, LDAP, IdP hoặc peer.
- Cấu hình hostname/SAN và vị trí kết thúc TLS.
- Cơ chế cấp mới, thời hạn và quyền truy cập CA/kho khóa.

Chứng thư công khai có thể tái cấp trong một số thiết kế, nhưng quá trình đó cần nằm trong RTO và được thử. Không giả định private key cũ còn an toàn nếu sự cố có khả năng xâm phạm.

### 6.3. Mật khẩu và client secret ngoài realm export

Ví dụ các credential cần kiểm kê:

| Credential | Nguồn cần đối chiếu khi restore |
|---|---|
| Database account | Database và kho cấp credential hiện hành |
| LDAP bind | Directory account và quyền thực tế |
| SMTP | Dịch vụ mail/tài khoản gửi |
| OIDC IdP client secret | Bản đăng ký client tại IdP ngoài |
| Secret cho extension | Hệ thống đích và provider tương ứng |
| Registry/backup access | IAM và kho artifact/backup |

Một tham chiếu `${vault...}` trong cấu hình không phải bản sao giá trị. Một Secret Kubernetes được khôi phục từ tuần trước có thể chứa credential đã bị nguồn thu hồi hôm qua.

Không lưu vô hạn mọi phiên bản bí mật chỉ để tiện rollback. Xác định những version cần giữ theo mục tiêu, bảo vệ chúng và không tự hồi sinh credential đã bị lộ/thu hồi.

### 6.4. Tránh vòng phụ thuộc khi khôi phục

Nếu người vận hành phải đăng nhập qua chính Keycloak đang hỏng mới lấy được backup hoặc secret, quy trình có vòng phụ thuộc. Nếu khóa giải mã backup chỉ nằm trong cluster đã mất, có thể không giải mã được bản sao.

Thiết kế quyền khẩn cấp, nguồn khóa và đường truy cập độc lập phù hợp, được giới hạn và kiểm toán. Thử trong diễn tập thay vì chỉ ghi “liên hệ admin”.

## 7. Hạ tầng và các nguồn dữ liệu bên ngoài

### 7.1. Những gì cần tái tạo được

```text
DNS và hostname công khai/private
Load balancer, ingress, proxy routes và TLS mode
NetworkPolicy/firewall/egress và đường quản trị
Namespace, service account, RBAC và secret distribution
Resources, replicas, placement, health checks và drain
Database endpoint, HA/failover và backup policy
Monitoring, alert routing và kênh audit
```

Nếu hạ tầng đã được quản lý bằng mã, giữ revision, backend state/lock và quyền truy cập nguồn. Repository còn nhưng state hoặc credential triển khai mất có thể khiến thời gian phục hồi tăng đáng kể.

Với Kubernetes Operator, lưu CR/CRD/version và các tài nguyên bên ngoài do quy trình sở hữu. Không coi có Operator là đã có backup database tự động hoặc đã sao lưu mọi Secret.

### 7.2. LDAP/IdP ngoài không nằm trọn trong Keycloak

Keycloak có thể giữ cấu hình và bản biểu diễn local, nhưng tài khoản nguồn, credential nguồn, mapper hoặc trạng thái ở IdP/LDAP thuộc hệ thống khác.

Cần phối hợp backup/recovery và thứ tự phục hồi theo thẩm quyền từng bên. Không dùng database Keycloak để ghi đè toàn bộ directory, cũng không giả định tài khoản nguồn có thể được tái tạo đầy đủ từ bản local.

### 7.3. Ứng dụng và log/SIEM

Portal/API có thể giữ session, hồ sơ nghiệp vụ, client credential và bản sao claim. SIEM/event listener có dữ liệu riêng. Database backup Keycloak không bao phủ chúng.

Xác định cần khôi phục đồng bộ ở mức nào để tránh mapping subject/tenant hoặc trust bị lệch. Không khôi phục một hệ thống danh tính cũ rồi mở traffic mà chưa đánh giá ứng dụng đang giữ trạng thái mới hơn.

## 8. Tạo backup set có tính nhất quán

### 8.1. Manifest metadata, không chứa secret thật

Ví dụ mô tả ý định, không phải schema công cụ backup:

```yaml
backupSetId: learning-identity-set-042
keycloak:
  release: "<release-da-pin>"
  imageDigestRef: "<artifact-da-phe-duyet>"
  configurationRevision: "<revision-cau-hinh>"
  realmExportRef: "<export-neu-co>"
database:
  engineVersionRef: "<phien-ban-da-kiem-chung>"
  recoverablePointRef: "<diem-phuc-hoi-hoac-log-chain>"
  backupArtifactRef: "<tham-chieu-ban-sao>"
externalDependencies:
  secretVersionInventoryRef: "<metadata-duoc-bao-ve>"
  keyProviderRecoveryRef: "<ke-hoach-khoi-phuc-khoa>"
  infrastructureRevision: "<revision-ha-tang>"
validation:
  lastRestoreDrillRef: "<bao-cao-dien-tap>"
```

Chỉ lưu tham chiếu/metadata an toàn phù hợp quyền đọc. Vị trí backup, account hoặc topology cũng có thể nhạy cảm và cần giới hạn người xem.

### 8.2. Không cần mọi nguồn cùng timestamp, nhưng phải giải thích được quan hệ

Database, cấu hình và secret có thể có vòng đời khác nhau. Điều cần chứng minh là bộ khôi phục tương thích và đủ để hoạt động đúng ở điểm phục hồi đã chọn.

Ví dụ:

1. Backup DB lúc 10:00 ghi nhận cấu hình IdP/client của thời điểm đó.
2. IdP ngoài xoay credential lúc 10:10 và thu hồi cũ.
3. Mất hệ thống lúc 10:20.

Khôi phục DB 10:00 không làm credential cũ có hiệu lực trở lại ở IdP. Quy trình phải cấp secret hiện hành/được tạo mới đúng bản đăng ký và xác minh, không chỉ chép lại mọi file cũ.

### 8.3. Điểm có thể phục hồi khác giờ job hoàn tất

Một job hoàn tất lúc 11:55 có thể tạo artifact cho điểm dữ liệu 11:30. RPO cần dựa vào điểm phục hồi hiệu lực và độ liên tục log chain, không chỉ nhìn thời gian file mới được ghi.

RTO phải bao gồm lấy quyền/khóa, tải artifact, restore, dựng hạ tầng, cấp secret, kiểm tra và mở traffic. Thời gian restore DB riêng chưa phải thời gian dịch vụ danh tính trở lại đúng chức năng.

## 9. Bảo vệ backup như nguồn quyền truy cập lớn

### 9.1. Bí mật và dữ liệu cá nhân

Backup có thể chứa dữ liệu xác thực, khóa, role, liên kết danh tính và thông tin cá nhân. Cấp quyền đọc backup có thể trao khả năng tiếp cận dữ liệu vượt xa một màn hình Admin Console đã che.

Cần mã hóa phù hợp, quyền tối thiểu, audit, retention và tiêu hủy bản tạm. Bảo vệ cả metadata và khóa giải mã. Không đặt bản duy nhất ở cùng failure domain với production rồi gọi là phương án disaster recovery.

### 9.2. Chống mất hoặc sửa mọi bản sao cùng lúc

Đánh giá tách quyền ghi/xóa backup khỏi quyền vận hành thường ngày. Có thể dùng cơ chế chống sửa/xóa, bản sao độc lập hoặc chính sách tương đương theo yêu cầu; chọn và thử theo hệ thống lưu trữ thực tế.

Checksum giúp phát hiện thay đổi/lỗi truyền trong phạm vi của nó. Một checksum nằm cạnh artifact và ai cũng có thể sửa không tự chứng minh nguồn đáng tin. Giữ nguồn metadata hoặc xác thực artifact phù hợp mô hình đe dọa.

### 9.3. Backup trong diễn tập không phải dữ liệu staging thông thường

Khôi phục production vào nơi có quyền rộng có thể làm lộ credential và dữ liệu thật, kể cả sau đó mới xóa bớt. Môi trường diễn tập cần cách ly, kiểm soát người truy cập và ngăn gọi hệ thống thật ngoài ý định.

Tắt/định tuyến email thử, kiểm soát egress và phân biệt issuer/hostname trong diễn tập. Không vô tình gửi email reset hoặc ghi LDAP production từ bản restore dùng để kiểm tra.

## 10. Restore drill: chứng minh bằng chức năng và quyền

### 10.1. Trước khi mở dịch vụ

1. Chọn backup set và xác nhận tính toàn vẹn/khả năng giải mã.
2. Dựng môi trường/DB tương thích theo runbook.
3. Cấp artifact, cấu hình và phụ thuộc bí mật đúng phạm vi.
4. Kiểm tra schema/version và mọi nguồn state liên quan.
5. Đối chiếu quyết định an ninh/riêng tư xảy ra sau điểm backup.
6. Thử luồng và quyền trước khi chuyển traffic theo quy trình.

Không lấy việc process start hoặc health xanh làm tiêu chí duy nhất.

### 10.2. Ma trận kiểm chứng

| Phép thử | Điều cần chứng minh |
|---|---|
| Truy cập endpoint | DNS/proxy/TLS/hostname đúng, không dùng đường yếu |
| Login local | Credential và flow đại diện hoạt động |
| MFA/khôi phục nếu dùng | Phương thức và dữ liệu cần thiết được phục hồi đúng |
| OIDC token/refresh | Client, secret, issuer, audience và session policy phù hợp |
| SAML nếu dùng | Metadata, key/trust và tương quan giao thức đúng |
| Role/group/tenant | Quyền đúng, truy cập chéo tenant bị từ chối |
| LDAP/IdP ngoài | Mapping/link/credential khớp nguồn hiện hành |
| SMTP | Chỉ gửi tới đích thử trong diễn tập, flow hoạt động |
| Session/offline access | Hành vi đúng mục tiêu chấp nhận, không hứa bảo toàn ngoài phạm vi |
| Logs/events | Nguồn có trong kế hoạch truy cập được theo policy |
| Node mới/failover | Cấu hình và secret không phụ thuộc một node cũ |
| Quyền đã thu hồi/tài khoản đã xử lý | Không được hồi sinh ngoài ý định sau restore |

Dùng tài khoản thử đã chuẩn bị, không ghi token/OTP/private key vào báo cáo. Với dữ liệu thật trong diễn tập, quy trình truy cập phải đúng phạm vi và được bảo vệ.

### 10.3. Đo và cải thiện runbook

Ghi thời gian từng giai đoạn, điểm cần người can thiệp, phụ thuộc không có sẵn và lỗi. Cập nhật RTO/RPO từ kết quả, không chỉ giữ mục tiêu dự kiến.

Thử lại khi thay database, Keycloak release, provider, nguồn secret hoặc kiến trúc backup. Một restore drill cũ không bao phủ tự động mọi thay đổi sau đó.

## 11. Sao lưu trước nâng cấp và phương án quay lại

### 11.1. Giữ cả installation và database tương thích

Hướng dẫn nâng cấp yêu cầu giữ installation/configuration/themes và backup database. Schema sau nâng cấp có thể không còn tương thích với server cũ; Keycloak không cung cấp rollback schema chung để chỉ đổi image là quay lại được. Xem [Keycloak Upgrading Guide](https://www.keycloak.org/docs/latest/upgrading/).

Vì vậy, phương án rollback cần xét artifact, cấu hình, dữ liệu và secret cùng nhau. Chỉ cho phép rolling update khi đường phiên bản cụ thể được hỗ trợ.

### 11.2. Quay lại điểm cũ có thể mất thay đổi mới

Backup trước nâng cấp không chứa những thay đổi sau đó. Chúng có thể là người dùng mới, password vừa đổi, role vừa thu hồi hoặc credential ngoài vừa xoay.

Khi chọn restore, cần đánh giá tác động mất dữ liệu và an ninh, phối hợp hệ thống ngoài và đối chiếu thay đổi quan trọng. Đừng tự nhập lại các thay đổi nhạy cảm bằng dữ liệu không được xác minh.

### 11.3. Không mở lại vật liệu đã bị lộ

Nếu nguyên nhân sự cố là private key hoặc credential bị lộ, backup chứa giá trị đó không làm nó an toàn trở lại. Tạo vật liệu mới, rút tin cậy/thu hồi ở nơi cần thiết và cập nhật các bên nhận theo kế hoạch.

Nếu restore vì sự cố xâm nhập, lựa chọn điểm sạch, artifact và quyền truy cập phải là một phần của ứng cứu. Không chỉ phục hồi dịch vụ nhanh rồi để nguyên đường xâm nhập.

## 12. Bài tập áp dụng

Một nhóm lưu realm JSON hằng ngày và database snapshot hằng tuần. Khi mất cluster, họ phát hiện:

- JSON là partial export từ Admin Console.
- Registry không còn image chứa theme/provider tùy chỉnh.
- Realm dùng Vault reference nhưng quyền lấy secret không được dựng lại.
- TLS private key nằm trong một Secret cluster đã mất.
- Database snapshot được chụp trước khi một tài khoản quản trị bị thu hồi quyền.
- IdP ngoài đã đổi client secret sau snapshot.

**Yêu cầu:** xác định những tài sản thiếu và kế hoạch phục hồi cần bổ sung.

**Hướng phân tích:**

1. Xác định phạm vi JSON, không dùng partial export thay bản backup đầy đủ. Database snapshot cần được kiểm tra tính nhất quán/restoreability.
2. Giữ artifact tùy chỉnh hoặc nguồn có khả năng build trong RTO, cùng release/digest/build metadata.
3. Khôi phục nguồn secret, workload identity/RBAC và resolver/mapping, không chỉ chuỗi tham chiếu.
4. Khôi phục hoặc tái cấp TLS với private key/hostname đúng theo chính sách, thử bắt tay mới.
5. Đối chiếu quyền đã thu hồi trước khi mở truy cập, cùng những session/token có tác động theo kiến trúc.
6. Cấp credential IdP hiện hành/được tạo mới phù hợp, không dùng lại secret đã bị nguồn thu hồi.
7. Diễn tập login, MFA, token, quyền tenant, federation và node mới; đo toàn bộ thời gian tới lúc dịch vụ đúng chức năng.

Mẫu inventory tối thiểu:

```text
Dữ liệu hoặc tài sản:
Nguồn sở hữu và nơi lưu:
Cơ chế backup/tái tạo được hỗ trợ:
Artifact/version/điểm phục hồi:
Khóa/quyền/secret phụ thuộc:
Điều kiện nhất quán và giới hạn:
Retention, mã hóa và quyền xóa/đọc:
Cách restore và thứ tự phụ thuộc:
Tiêu chí kiểm chứng chức năng/an ninh:
Lần diễn tập gần nhất, thời gian và chủ sở hữu:
```

Bộ sao lưu đủ dùng phải khôi phục được **trạng thái**, **phần mềm/cấu hình** và **quan hệ tin cậy** của hệ thống danh tính. Realm export là một artifact hữu ích trong bộ đó; tính đầy đủ chỉ được chứng minh khi các phụ thuộc ngoài nó cũng có nguồn phục hồi và một restore drill đạt mục tiêu đã định.