# Xác định dữ liệu, cấu hình và khóa cần có để khôi phục

## Mục tiêu học tập

Sau bài học, người học có thể:

- Lập danh mục đầy đủ dữ liệu, cấu hình, metadata và bí mật cần thiết để khôi phục một dịch vụ.
- Phân biệt dữ liệu có thể tái tạo với dữ liệu phải sao lưu, cũng như phân biệt bản sao dữ liệu với thông tin cần để giải mã và sử dụng bản sao đó.
- Xác định các khóa mã hóa, chứng thư, thông tin xác thực và quyền truy cập cần có trong quy trình khôi phục.
- Sắp xếp thứ tự phục hồi giữa hạ tầng, danh tính, khóa, dữ liệu, cấu hình và ứng dụng.
- Thiết kế kiểm tra tính đầy đủ của bộ tài liệu khôi phục và diễn tập restore theo RTO/RPO.
- Bảo vệ bản sao lưu và bí mật trong suốt quá trình lưu trữ, vận chuyển và khôi phục.

## 1. Khôi phục thành công cần nhiều hơn một bản sao dữ liệu

Một bản backup có thể tồn tại và đọc được nhưng vẫn không đủ để đưa dịch vụ trở lại hoạt động. Dữ liệu có thể được mã hóa bằng một khóa không còn truy cập được; database có thể thiếu log giao dịch để phục hồi đến thời điểm yêu cầu; ứng dụng có thể không có cấu hình endpoint; hoặc tài khoản phục hồi không có quyền truy cập storage, KMS hay hạ tầng đích.

Vì vậy, cần xem khả năng khôi phục như một tập hợp phụ thuộc có liên hệ với nhau. Một dịch vụ thường cần ít nhất:

1. **Dữ liệu:** database, object/file storage, message hoặc event cần giữ, dữ liệu nghiệp vụ và metadata.
2. **Cấu hình:** phiên bản ứng dụng, schema, tham số runtime, network, DNS, policy, topology và cấu hình phụ thuộc.
3. **Khóa và danh tính:** khóa giải mã, quyền KMS, chứng thư, thông tin xác thực, tài khoản dịch vụ và quyền truy cập cần thiết.
4. **Hạ tầng và công cụ:** compute, storage, network, image/package, IaC, backup catalog và công cụ restore tương thích.
5. **Bằng chứng và quy trình:** manifest, thời điểm backup, checksum, thứ tự phục hồi, người chịu trách nhiệm, kết quả kiểm tra và runbook.

Thiếu một thành phần trong chuỗi có thể làm toàn bộ quy trình bị dừng. Ví dụ, backup database có thể hoàn chỉnh nhưng không giải mã được vì key encryption key (KEK) đã bị xóa; hoặc dữ liệu được khôi phục nhưng ứng dụng không khởi động vì thiếu certificate và cấu hình kết nối tới dependency.

## 2. Bắt đầu từ yêu cầu khôi phục của dịch vụ

Trước khi lập danh mục, xác định dịch vụ cần phục hồi và kết quả tối thiểu phải đạt. Phạm vi không chỉ là “máy chủ chạy lại” mà là luồng nghiệp vụ quan trọng có thể hoàn tất đúng.

Hãy xác định:

- **Service boundary:** thành phần nào thuộc dịch vụ, thành phần nào là dependency dùng chung.
- **Critical user journeys:** thao tác nào phải hoạt động trước, thao tác nào có thể phục hồi sau.
- **RTO (Recovery Time Objective):** thời gian mục tiêu để khôi phục dịch vụ tới trạng thái phục vụ theo cam kết.
- **RPO (Recovery Point Objective):** mức mất dữ liệu tối đa có thể chấp nhận, thường thể hiện bằng khoảng thời gian dữ liệu.
- **Recovery scope:** khôi phục một bảng, một database, một region, một cluster hay toàn bộ dịch vụ.
- **Consistency requirement:** dữ liệu giữa database, object storage, broker và hệ thống phụ thuộc phải nhất quán ở mức nào.
- **Recovery authority:** ai được phép kích hoạt restore, truy cập khóa và phê duyệt thao tác có ảnh hưởng tới dữ liệu.

RTO và RPO cần gắn với một điểm đo cụ thể. Mốc kết thúc RTO nên là lúc luồng nghiệp vụ quan trọng hoạt động đúng, không phải lúc VM hoặc pod vừa khởi động. RPO cần được xác minh bằng timestamp và transaction/event đã được xác nhận trước sự cố, sau đó đối chiếu với dữ liệu đã phục hồi.

## 3. Lập danh mục dữ liệu cần khôi phục

### 3.1 Dữ liệu nghiệp vụ chính

Liệt kê các nguồn dữ liệu tạo nên trạng thái mà người dùng hoặc hệ thống phụ thuộc vào:

| Nhóm dữ liệu | Ví dụ | Câu hỏi cần trả lời |
| --- | --- | --- |
| Database giao dịch | Đơn hàng, thanh toán, tài khoản, tồn kho, trạng thái workflow | Backup ở mức nào? Có cần point-in-time recovery (PITR) không? |
| Object/file storage | Tệp người dùng, tài liệu, ảnh, export, tệp đính kèm | Có versioning, retention và inventory object không? |
| Message và event | Queue, topic, event log, dead-letter queue | Có thể phát lại từ nguồn không? Offset/checkpoint nào cần lưu? |
| Search/index | Search index, materialized view, cache phân tán | Có thể tái tạo từ nguồn chính hay phải backup? |
| Metadata | Schema, migration version, sequence, ownership, mapping | Có cần metadata để đọc đúng dữ liệu sau restore không? |
| Dữ liệu định danh | User, role, group, service account, policy | Có thể đồng bộ lại từ identity provider hay phải phục hồi riêng? |
| Dữ liệu vận hành | Job schedule, checkpoint, cursor, watermark | Khôi phục đến đâu để tránh bỏ sót hoặc xử lý trùng? |

Với mỗi nguồn, ghi owner, vị trí, kích thước, tốc độ thay đổi, chính sách backup, tần suất, retention, mã hóa, phụ thuộc và cách kiểm tra sau restore.

### 3.2 Phân biệt dữ liệu nguồn và dữ liệu có thể tái tạo

Không phải mọi dữ liệu đều cần backup theo cùng cách. Một search index có thể được tạo lại từ database, trong khi transaction ledger hoặc tệp người dùng có thể không có nguồn thay thế. Phân loại giúp chọn chiến lược phù hợp:

- **Authoritative data:** nguồn dữ liệu có thẩm quyền; cần bảo vệ và khôi phục theo RPO.
- **Derived data:** dữ liệu có thể tái tạo từ nguồn chính; cần ghi lại phiên bản logic, checkpoint và quy trình tái tạo.
- **Ephemeral data:** cache hoặc dữ liệu tạm có thể tạo lại; cần xác định tác động khi mất và thời gian làm nóng lại.
- **Operational state:** offset, cursor, checkpoint, job state; có thể không phải dữ liệu người dùng nhưng ảnh hưởng tính đúng khi tiếp tục xử lý.

Không mặc định một loại dữ liệu là có thể tái tạo chỉ vì nó được gọi là cache hoặc index. Hãy xác minh nguồn tạo lại, thời gian tái tạo, tính nhất quán và khả năng nguồn đó vẫn còn sau cùng một sự cố.

### 3.3 Transaction log và điểm phục hồi

Full backup thường là một điểm nền. Để khôi phục đến một thời điểm gần hơn, database có thể cần transaction log, write-ahead log (WAL), binlog hoặc archive log kể từ điểm nền đó. Nếu thiếu một đoạn log hoặc không có metadata liên kết đúng thứ tự, PITR có thể không thực hiện được.

Danh mục backup cần ghi:

- Backup ID, loại backup và thời điểm bắt đầu/kết thúc.
- Database/system ID, schema version và định danh nguồn.
- Điểm nhất quán hoặc checkpoint của backup.
- Dải WAL/binlog/archive log cần thiết để phục hồi.
- Thứ tự áp dụng log và thời điểm kết thúc PITR được phép.
- Checksum, kích thước, trạng thái upload và vị trí lưu.

Nếu dịch vụ ghi đồng thời vào nhiều hệ thống, ví dụ database và object storage, cần xác định cách tạo một điểm khôi phục nhất quán giữa chúng. Snapshot riêng lẻ ở hai thời điểm khác nhau có thể tạo ra tham chiếu tới object chưa tồn tại hoặc object không còn được database tham chiếu.

### 3.4 Dữ liệu phải giữ quan hệ với nhau

Hãy ghi nhận các quan hệ như:

- Database row tham chiếu tới object key hoặc file version.
- Order/payment/event có cùng transaction ID hoặc correlation ID.
- Message offset tương ứng với checkpoint trong database.
- User/tenant ID gắn với policy và encryption context.
- Schema version tương thích với phiên bản ứng dụng có thể đọc dữ liệu.

Sau restore, không chỉ kiểm tra từng nguồn riêng. Cần đối soát quan hệ giữa các nguồn và xác minh bất biến nghiệp vụ, chẳng hạn không có đơn hàng tham chiếu tới tệp đã mất, không có sự kiện đã xử lý nhưng checkpoint chưa cập nhật và không có giao dịch bị nhân đôi.

## 4. Lập danh mục cấu hình và phần mềm cần khôi phục

Dữ liệu chỉ có thể được ứng dụng sử dụng nếu môi trường đích có cấu hình tương thích. Cấu hình quan trọng cần được quản lý có phiên bản, có thể truy xuất và có quy trình tái tạo.

| Nhóm cấu hình | Nội dung cần lưu hoặc tái tạo | Rủi ro nếu thiếu |
| --- | --- | --- |
| Application release | Image digest, package version, source revision, runtime version | Phiên bản mới không đọc được schema hoặc dữ liệu cũ. |
| Database | Engine/version, extension, parameter group, schema migration, collation, timezone | Restore không tương thích hoặc truy vấn cho kết quả khác. |
| Network | VPC/VNet, subnet, route, firewall/security group, private endpoint | Ứng dụng không kết nối được storage, database hoặc KMS. |
| DNS và service discovery | Zone, record, resolver, endpoint, TTL và cách chuyển đổi | Client tiếp tục truy cập địa chỉ cũ hoặc không tìm thấy dependency. |
| Compute/container | Cluster, namespace, deployment, resource requests/limits, autoscaling | Workload không khởi động hoặc thiếu capacity. |
| Storage | Bucket, volume, mount, lifecycle, versioning, replication | Dữ liệu không sẵn sàng hoặc bị ghi đè sai. |
| IAM/policy | Role, permission, trust relationship, service identity | Quy trình restore không có quyền đọc backup hoặc dùng khóa. |
| Observability | Log routing, metric, alert, dashboard, trace exporter | Không thể xác minh dịch vụ sau khi phục hồi. |
| Scheduler/integration | Cron, webhook, queue subscription, endpoint và feature flag | Job chạy trùng, bị bỏ lỡ hoặc gọi nhầm hệ thống. |

Ưu tiên lưu cấu hình dưới dạng code hoặc artifact có version, ví dụ Infrastructure as Code, deployment manifest và migration scripts. Ghi phiên bản provider/module và thứ tự áp dụng. Với cấu hình không thể tái tạo hoàn toàn từ code, ghi rõ nơi lưu bản sao và người chịu trách nhiệm.

Không đưa secret trực tiếp vào repository hoặc manifest backup. Manifest nên chứa tên tham chiếu, version hoặc resource identifier của secret, cùng hướng dẫn lấy nó từ secret manager sau khi danh tính phục hồi đã sẵn sàng.

## 5. Xác định khóa, chứng thư và bí mật cần có

### 5.1 Vì sao khóa là một phần của khả năng khôi phục

Backup được mã hóa chỉ hữu ích khi tổ chức còn khả năng giải mã nó. Khóa có thể được quản lý bởi KMS/HSM, secret manager hoặc một hệ thống quản lý khóa riêng. Nếu KMS nằm trong cùng failure domain với dữ liệu backup, một sự cố vùng hoặc tài khoản có thể khiến cả backup lẫn khóa không truy cập được.

Danh mục khóa phải chỉ ra loại khóa, mục đích, owner, nơi quản lý, key ID/version, trạng thái, chính sách rotation, quyền sử dụng và quy trình phục hồi. Không ghi giá trị khóa bí mật vào tài liệu, log hoặc file manifest.

### 5.2 Các loại khóa và bí mật thường cần

| Loại | Mục đích | Điều cần chuẩn bị khi restore |
| --- | --- | --- |
| Data encryption key (DEK) | Mã hóa dữ liệu hoặc backup cụ thể | Xác định DEK được bọc (wrapped) bởi KEK nào và metadata/context cần để giải mã. |
| Key encryption key (KEK) / KMS key | Mã hóa hoặc giải mã DEK | Key ID, version, region/account, policy, trạng thái key và quyền decrypt cần thiết. |
| Database credential | Ứng dụng hoặc công cụ restore kết nối database | Secret reference, rotation/version và danh tính được phép sử dụng. |
| Storage credential | Đọc/ghi backup, snapshot hoặc object | Role/policy, bucket/container, endpoint và quyền cần thiết. |
| TLS certificate/private key | Xác thực và mã hóa kết nối | Certificate chain, private key reference, trust store và thời hạn hiệu lực. |
| Signing key | Ký token, artifact hoặc message | Key version, public key tương ứng và cách giữ tương thích với token/dữ liệu cũ. |
| API key/service token | Kết nối dịch vụ bên ngoài | Secret reference, scope, expiry, rotation và quy trình cấp lại. |
| Recovery/break-glass credential | Khôi phục khi identity provider hoặc hệ thống quản lý secret gặp sự cố | Quy trình truy cập khẩn cấp, dual control, audit và nơi lưu an toàn độc lập. |

Một số hệ thống dùng envelope encryption: dữ liệu được mã hóa bằng DEK, rồi DEK được mã hóa bằng KEK trong KMS. Khi restore, cần cả ciphertext, encrypted DEK, key identifier, encryption context và quyền gọi thao tác decrypt. Chỉ có file dữ liệu và tên KMS key chưa chắc đã đủ nếu key đã bị disable, schedule deletion hoặc policy không cho phép principal phục hồi sử dụng.

### 5.3 Khôi phục quyền truy cập khóa

Hãy kiểm tra các trường hợp:

- KMS hoặc HSM còn truy cập được từ region/tài khoản phục hồi không?
- Key có được replicate hoặc có kế hoạch disaster recovery được hỗ trợ chính thức không?
- Key version cũ còn hoạt động để giải mã backup được tạo trước lần rotation không?
- Principal dùng trong restore có quyền decrypt đúng key và đúng encryption context không?
- Nếu identity provider chính bị lỗi, break-glass identity có thể lấy quyền tối thiểu cần thiết không?
- Có hai người hoặc hai vai trò độc lập phê duyệt thao tác nhạy cảm theo chính sách không?
- Có cảnh báo và audit log cho việc sử dụng khóa trong quá trình restore không?

Không tự ý export hoặc sao chép private key/KMS material để “dự phòng”. Dùng cơ chế backup, replication, escrow hoặc recovery được nhà cung cấp và chính sách bảo mật hỗ trợ. Nếu có bản sao khóa ngoại tuyến, phải kiểm soát quyền, mã hóa, phân tách trách nhiệm và kiểm tra khả năng truy cập theo quy trình đã phê duyệt.

### 5.4 Chứng thư và trust chain

Chứng thư hết hạn hoặc thiếu CA chain có thể làm dịch vụ đã khôi phục không kết nối được với dependency. Ghi lại certificate reference, issuer/CA, subject/SAN, thời hạn, vị trí trust store và quy trình cấp lại. Private key cần được bảo vệ như bí mật có giá trị cao; manifest chỉ nên lưu identifier hoặc version.

Không nhất thiết phải phục hồi nguyên certificate cũ nếu có thể cấp certificate mới theo quy trình. Điều cần đảm bảo là ứng dụng, client, proxy và dependency tin cậy chain mới, DNS/SAN khớp endpoint và các tích hợp có thể xác thực lẫn nhau.

## 6. Recovery manifest: một bản kê có thể kiểm tra

Một recovery manifest tập hợp thông tin để người vận hành biết phải lấy gì, từ đâu, phiên bản nào, phụ thuộc vào khóa nào và xác minh bằng cách nào. Manifest không chứa giá trị bí mật.

Ví dụ cấu trúc rút gọn:

```yaml
recovery_manifest:
  service: order-service
  environment: production
  manifest_version: 3
  recovery_objectives:
    rto_minutes: 60
    rpo_minutes: 5
  application:
    image_digest: "sha256:<image-digest>"
    config_revision: "<config-revision>"
  data_sources:
    - name: orders-db
      type: database
      backup_id: "<backup-id>"
      consistency_point: "<timestamp-or-log-position>"
      transaction_logs: "<log-range-or-catalog-reference>"
      encryption_key_ref: "kms://<account>/<region>/<key-id>#<version>"
    - name: order-attachments
      type: object-storage
      backup_id: "<backup-id>"
      versioning: enabled
      encryption_key_ref: "kms://<account>/<region>/<key-id>#<version>"
  dependencies:
    - identity-provider
    - kms
    - private-dns
    - secrets-manager
  secret_references:
    - name: orders-db-restore-credential
      version: "<secret-version>"
    - name: service-tls-certificate
      version: "<certificate-version>"
  validation:
    checksum: required
    database_integrity_check: required
    business_reconciliation: required
```

Các giá trị trong ví dụ chỉ minh họa. Hãy dùng schema và identifier thực tế của tổ chức. Không đặt password, token, private key hoặc DEK dạng rõ vào manifest. Manifest cũng cần có owner, thời điểm tạo, nguồn metadata và cách xác minh tính toàn vẹn.

### 6.1 Kiểm tra manifest có đủ thông tin

Một manifest có thể được kiểm tra tự động hoặc thủ công theo các câu hỏi:

1. Mỗi nguồn dữ liệu quan trọng có backup ID và điểm nhất quán không?
2. Có đủ transaction log hoặc checkpoint để đạt RPO không?
3. Mỗi backup được mã hóa có tham chiếu tới key/version còn giải mã được không?
4. Secret reference có phiên bản và owner rõ ràng không?
5. Có application image, schema migration và cấu hình tương thích không?
6. Có hạ tầng, network, DNS, IAM và storage để tạo môi trường đích không?
7. Có runbook, thứ tự restore và tiêu chí xác nhận không?
8. Có thể truy cập manifest và catalog backup khi hệ thống chính không hoạt động không?

Nếu một tham chiếu không còn hợp lệ, phải đánh dấu blocker và xử lý trước khi cần khôi phục thật. Đừng đợi tới khi có sự cố mới phát hiện key version đã bị xóa hoặc backup catalog nằm trong hệ thống không thể truy cập.

## 7. Thứ tự khôi phục và các phụ thuộc

Khôi phục thường cần một thứ tự để thành phần sau có thể sử dụng thành phần trước. Một luồng tham khảo:

```text
Recovery access và quyền khẩn cấp
              |
              v
       Network / DNS / IAM
              |
              v
       KMS / HSM / secrets
              |
              v
    Storage và backup catalog
              |
              v
  Database / object / event data
              |
              v
 Schema, migration và cấu hình ứng dụng
              |
              v
      Deploy ứng dụng / workers
              |
              v
  Kiểm tra nghiệp vụ và mở traffic
```

Thứ tự thực tế có thể khác tùy kiến trúc. Ví dụ, identity provider có thể là dịch vụ ngoài vẫn hoạt động; một số dữ liệu cần được khôi phục trước network policy đầy đủ; hoặc KMS cần được truy cập qua endpoint độc lập. Hãy lập đồ thị phụ thuộc cho dịch vụ cụ thể thay vì áp dụng sơ đồ mẫu một cách máy móc.

Một số điểm cần quyết định trước:

- Có cần khôi phục DNS hoặc private endpoint trước khi đọc backup không?
- KMS có nằm trong cùng tài khoản hoặc region bị ảnh hưởng không?
- Có thể tạo principal phục hồi khi IAM chính chưa hoạt động không?
- Database restore cần schema, extension hoặc parameter group nào?
- Ứng dụng có thể khởi động ở chế độ read-only hoặc maintenance trong lúc đối soát không?
- Khi nào cho phép consumer xử lý message mới để tránh đọc dữ liệu trước khi database sẵn sàng?
- Cách chuyển traffic và ngăn ghi đồng thời vào cả nguồn cũ lẫn nguồn phục hồi là gì?

## 8. Kiểm tra tính nhất quán và khả năng sử dụng sau restore

Một bản backup hợp lệ về mặt checksum vẫn có thể không đáp ứng nghiệp vụ. Cần nhiều lớp xác minh:

| Lớp kiểm tra | Ví dụ | Bằng chứng |
| --- | --- | --- |
| File/object integrity | Đọc được file, kích thước và checksum khớp. | Hash, catalog và kết quả restore log. |
| Database integrity | Database mở được, cấu trúc và index hợp lệ, log được áp dụng đúng. | Integrity check, migration state, transaction/log position. |
| Configuration integrity | Endpoint, policy, schema và phiên bản cấu hình đúng. | Config revision, IaC plan/apply record, smoke test. |
| Cryptographic access | Có thể giải mã backup bằng key version dự kiến. | KMS audit event, decrypt test trên dữ liệu kiểm thử. |
| Application behavior | Luồng nghiệp vụ quan trọng hoàn tất đúng. | Synthetic transaction, API assertion, log/trace. |
| Cross-system consistency | Database, object, event và checkpoint tham chiếu đúng nhau. | Reconciliation report, duplicate/missing record count. |

Đối soát nên kiểm tra số lượng bản ghi, tổng giá trị hoặc checksum logic, khoảng ID/time, foreign key, object reference, transaction status và event offset. Chọn assertion theo nghiệp vụ; chỉ so sánh row count có thể bỏ qua trường hợp số lượng giống nhau nhưng nội dung khác.

Nếu restore vào môi trường mới, giữ môi trường ở chế độ cô lập cho đến khi xác minh xong. Tránh để worker gửi email, thu tiền, gọi webhook thật hoặc phát event ra hệ thống production khi đang kiểm tra bản phục hồi. Dùng sandbox hoặc chặn side effect theo runbook.

## 9. Diễn tập restore để chứng minh bộ dữ liệu và cấu hình là đầy đủ

Backup job thành công chỉ chứng minh quá trình tạo bản sao đã chạy theo cơ chế của nó. Diễn tập restore mới chứng minh tổ chức có thể sử dụng backup, khóa, cấu hình và công cụ để khôi phục.

Một bài diễn tập có thể thực hiện theo các bước:

1. **Chọn kịch bản:** mất một database, mất object storage, mất region hoặc cần PITR tới một thời điểm cụ thể.
2. **Chọn điểm khôi phục:** lấy backup ID, transaction log range và recovery manifest tương ứng.
3. **Xác nhận quyền:** kiểm tra recovery identity, KMS access, secret reference và audit.
4. **Tạo môi trường cô lập:** chuẩn bị network, storage, database và compute theo cấu hình đã version.
5. **Khôi phục dữ liệu:** áp dụng full/incremental backup và log theo đúng thứ tự; ghi lại thời gian và lỗi.
6. **Khôi phục cấu hình và ứng dụng:** dùng image/config revision tương thích; chạy migration theo kế hoạch.
7. **Kiểm tra tính toàn vẹn:** checksum, database integrity, object reference, event/checkpoint và khóa giải mã.
8. **Chạy kiểm thử nghiệp vụ:** thực hiện các luồng critical ở chế độ an toàn, kiểm tra kết quả và side effect.
9. **Đo RTO/RPO:** xác định mốc bắt đầu/kết thúc theo điều kiện phục vụ; đối chiếu transaction đã xác nhận trước sự cố với điểm dữ liệu phục hồi.
10. **Ghi gap và cải thiện:** ghi thành phần thiếu, quyền thiếu, key không truy cập được, thời gian vượt mục tiêu và người chịu trách nhiệm khắc phục.

Để tránh kết quả lạc quan giả, hãy diễn tập trong điều kiện gần với tình huống cần bảo vệ: không dựa vào cache hoặc credential còn sẵn trong môi trường production, không dùng một người có quyền đặc biệt không tồn tại trong quy trình thực tế và không bỏ qua bước cấp quyền hoặc giải mã.

## 10. Ví dụ: khôi phục dịch vụ đơn hàng sau sự cố vùng

Giả sử dịch vụ đơn hàng sử dụng database được mã hóa bằng KMS, object storage chứa tệp đính kèm, broker giữ event và ứng dụng chạy trong Kubernetes. Sau sự cố vùng, cần khôi phục ở vùng khác.

**Bộ thông tin cần chuẩn bị:**

- Backup database, WAL/binlog và điểm consistency để đạt RPO.
- Backup/version của object storage và quan hệ object key với record trong database.
- Event retention, offset hoặc checkpoint và cách replay an toàn.
- Image digest, schema migration, cấu hình runtime và manifest triển khai.
- Network, private DNS, endpoint database/storage và IAM role cho môi trường mới.
- KMS key reference/version cùng quyền decrypt tại vùng phục hồi.
- Secret reference cho database, broker và TLS certificate; quy trình cấp mới nếu secret cũ không còn hợp lệ.
- Recovery identity độc lập và runbook để truy cập backup catalog khi identity chính gặp sự cố.

**Thứ tự kiểm tra:**

1. Dùng recovery identity truy cập môi trường đích và backup catalog.
2. Tạo network, IAM và endpoint cần thiết để truy cập KMS/storage.
3. Xác minh key còn khả dụng và principal có thể giải mã một artifact kiểm thử.
4. Khôi phục database và áp dụng log tới điểm đã chọn; khôi phục object theo version tương ứng.
5. Khôi phục broker/event checkpoint theo chiến lược replay đã xác định.
6. Deploy ứng dụng đúng image/config revision; xác minh kết nối và certificate.
7. Giữ worker hoặc external side effect ở chế độ an toàn; đối soát order, payment, attachment và event.
8. Chạy synthetic checkout/read flow, sau đó mới mở traffic theo kế hoạch.

Nếu database restore thành công nhưng KMS không truy cập được, RTO sẽ bị kéo dài dù bản backup nguyên vẹn. Nếu database và object storage được khôi phục ở hai thời điểm không tương thích, record có thể tham chiếu tới tệp thiếu. Nếu broker replay từ offset sai, event có thể bị mất hoặc xử lý trùng. Những trường hợp này phải được kiểm tra như một phần của bài diễn tập, không chỉ kiểm tra trạng thái từng dịch vụ.

## 11. Bảo vệ backup, khóa và tài liệu phục hồi

Backup thường tập trung dữ liệu có giá trị cao, do đó phải được bảo vệ như dữ liệu production. Khóa và credential có thể còn nhạy cảm hơn bản backup vì chúng cho phép giải mã hoặc truy cập hệ thống.

Các nguyên tắc chính:

- Mã hóa backup khi truyền và khi lưu; kiểm tra cơ chế mã hóa thực tế, không chỉ dựa vào nhãn cấu hình.
- Tách quyền tạo backup, xóa backup, quản lý key và thực hiện restore theo nguyên tắc least privilege.
- Dùng retention lock, immutability hoặc bản sao tách biệt theo chính sách để giảm nguy cơ xóa/sửa do lỗi hoặc ransomware.
- Giữ backup và khả năng truy cập khóa trong failure domain độc lập khi yêu cầu DR cần điều đó.
- Theo dõi key rotation, disable và deletion schedule; không xóa key version cũ khi backup còn phụ thuộc vào nó.
- Ghi audit cho thao tác đọc backup, decrypt, restore, thay đổi policy và sử dụng break-glass identity.
- Không đưa password, token, private key hoặc nội dung bí mật vào Markdown, ticket, log hay manifest.
- Đặt thời hạn lưu và quy trình hủy an toàn cho artifact restore tạm thời.

Khả năng khôi phục không có nghĩa mọi bí mật phải được giữ nguyên mãi mãi. Có thể cấp credential hoặc certificate mới sau sự cố nếu quy trình thay thế được kiểm tra và tất cả thành phần phụ thuộc có thể cập nhật. Điều cần chứng minh là danh tính phục hồi có thể thực hiện bước cần thiết trong thời gian mục tiêu.

## 12. Những thiếu sót thường gặp

| Thiếu sót | Hậu quả | Cách phòng ngừa |
| --- | --- | --- |
| Chỉ backup database | Mất object, event, config hoặc trạng thái workflow liên quan. | Lập dependency inventory và đối soát cross-system. |
| Không giữ WAL/binlog cần thiết | Không thể PITR tới điểm mong muốn hoặc RPO bị vượt. | Kiểm tra retention, upload gap và restore chain. |
| Backup mã hóa nhưng thiếu key reference/version | Không giải mã được bản backup. | Lưu key metadata, kiểm tra quyền decrypt và diễn tập theo version cũ. |
| KMS nằm trong cùng failure domain | Mất dữ liệu và mất luôn khả năng giải mã khi một vùng gặp sự cố. | Thiết kế quyền truy cập và cơ chế DR khóa độc lập theo chính sách. |
| Không có recovery identity | Không thể truy cập backup khi identity provider chính gặp lỗi. | Chuẩn bị break-glass có kiểm soát, audit và diễn tập. |
| Không lưu image/config/schema version | Ứng dụng không tương thích dữ liệu vừa khôi phục. | Version hóa artifact và kiểm tra tương thích trước restore. |
| Restore từng hệ thống ở thời điểm khác nhau | Tham chiếu chéo không nhất quán. | Chọn consistency point và đối soát dữ liệu liên hệ. |
| Chỉ kiểm tra backup job thành công | Không biết restore có thực hiện được hay không. | Diễn tập restore định kỳ, đo RTO/RPO và ghi gap. |
| Manifest chứa secret dạng rõ | Tăng nguy cơ lộ credential và key. | Chỉ lưu secret reference/version; dùng secret manager và quyền tối thiểu. |

## 13. Checklist xác nhận bộ khôi phục

- [ ] Đã xác định service boundary, luồng nghiệp vụ quan trọng, RTO và RPO.
- [ ] Đã lập danh mục database, object, event, metadata, checkpoint và dữ liệu định danh.
- [ ] Đã phân loại authoritative, derived, ephemeral và operational state.
- [ ] Backup có điểm consistency, transaction log/checkpoint và checksum cần thiết.
- [ ] Có phiên bản image, schema migration, cấu hình runtime, IaC, network và DNS.
- [ ] Có KMS/HSM key reference/version, encryption context và quyền decrypt cần thiết.
- [ ] Có secret/certificate reference, trust chain và quy trình cấp lại khi cần.
- [ ] Có recovery identity/break-glass được kiểm soát và có thể truy cập backup catalog.
- [ ] Có thứ tự phục hồi và dependency graph được ghi trong runbook.
- [ ] Có kiểm tra file integrity, database integrity, cryptographic access và business reconciliation.
- [ ] Đã diễn tập restore trong môi trường cô lập và đo RTO/RPO thực tế.
- [ ] Không lưu giá trị bí mật dạng rõ trong manifest hoặc tài liệu.

## Kết luận

Muốn khôi phục được dịch vụ, cần chuẩn bị đồng bộ dữ liệu, transaction log, metadata, cấu hình, phiên bản ứng dụng, hạ tầng, danh tính và khóa giải mã. Recovery manifest giúp liên kết từng artifact với điểm phục hồi, key version, secret reference và bước xác minh. Diễn tập restore phải chứng minh có thể truy cập backup, giải mã, dựng môi trường tương thích, khôi phục dữ liệu nhất quán và hoàn tất luồng nghiệp vụ trong RTO/RPO đã cam kết.
