# Vận hành Broker với lưu trữ bền vững, sao lưu và phục hồi

## 1. Vì sao Pact Broker cần được vận hành như một hệ thống có trạng thái?

Pact Broker là nơi các nhóm consumer và provider chia sẻ hợp đồng, kết quả xác minh và thông tin phát hành. Nó giúp trả lời những câu hỏi quan trọng trước khi triển khai:

- Consumer version nào đã công bố Pact?
- Provider version nào đã xác minh Pact đó?
- Verification thành công hay thất bại?
- Ứng dụng version nào đang được ghi nhận ở staging hoặc production?
- Có thể triển khai candidate version tới environment đích không?

Những dữ liệu này tạo thành bằng chứng tương thích giữa các ứng dụng. Nếu Broker mất dữ liệu, nhóm có thể mất lịch sử Pact, verification, branch, deployment và release metadata. Khi đó, lệnh `can-i-deploy` có thể không đủ thông tin để đưa ra quyết định đáng tin cậy, dù các ứng dụng vẫn đang chạy.

**Pact Broker không chỉ là một trang web để xem file Pact. Nó là một kho trạng thái phục vụ quyết định tích hợp và triển khai.** Vì vậy, vận hành Broker cần có lưu trữ bền vững, backup có thể kiểm chứng, quy trình restore, giám sát và kiểm soát thay đổi.

Trong module `ENGINEERING_VALIDATION_TESTING_TOOL_CONTRACT_TESTING`, chúng ta thực hành contract testing cho Java/Spring bằng Pact, Pact Broker và Spring Cloud Contract; từ consumer interaction đến provider verification, quản lý version, phát hiện breaking change và CI/CD. Bài này tập trung vào độ bền dữ liệu và khôi phục dịch vụ Broker.

Sau bài này, bạn có thể:

1. Xác định dữ liệu nào cần được bảo vệ trong Pact Broker.
2. Tách vòng đời ứng dụng Broker khỏi vòng đời database và cấu hình.
3. Chọn backup strategy phù hợp với RPO/RTO.
4. Tạo logical backup và hiểu khi nào cần physical backup/PITR.
5. Khôi phục Broker vào môi trường cô lập và xác minh dữ liệu.
6. Lập kế hoạch disaster recovery, cutover và rollback.
7. Giữ secrets, database credentials và encryption keys an toàn.
8. Tích hợp backup/restore evidence vào quy trình vận hành.

## 2. Kiến trúc cần bảo vệ

Trong triển khai production phổ biến, Pact Broker chạy như một ứng dụng web và sử dụng database để lưu trạng thái. PostgreSQL thường là lựa chọn phù hợp cho môi trường production; database và cấu hình lưu trữ phải được chọn theo hướng dẫn của phiên bản Broker đang triển khai.

Kiến trúc khái quát:

```mermaid
flowchart LR
    A[Consumer CI] --> B[Pact Broker application]
    C[Provider CI] --> B
    D[Release pipeline] --> B
    B --> E[(Persistent database)]
    B --> F[Optional external storage]
    G[Backup system] --> E
    G --> F
    G --> H[Encrypted offsite backup]
```

Các thành phần có vòng đời khác nhau:

| Thành phần | Vai trò | Cách bảo vệ |
|---|---|---|
| Pact Broker application/container | Xử lý API và giao diện | Có thể dựng lại từ image/version đã pin |
| Database | Lưu trạng thái Pact Broker | Persistent volume, backup, replication và restore |
| External file/object storage nếu được cấu hình | Lưu nội dung/artifact theo cấu hình triển khai | Backup hoặc snapshot nhất quán cùng database |
| Configuration | URL, database connection, auth, TLS, webhook và policy | Version hóa phần không bí mật, backup an toàn |
| Secrets | Password, token, signing/encryption key, certificate private key | Secret manager và bản sao khôi phục được kiểm soát |
| DNS/TLS/network | Cho phép CI và người dùng truy cập Broker | IaC, certificate renewal và runbook |

Container image không phải nơi lưu dữ liệu lâu dài. Nếu xóa container và tạo container mới, dữ liệu phải còn nguyên nhờ database/storage bên ngoài container.

### Những dữ liệu Broker có giá trị vận hành

Tùy phiên bản và cấu hình, database của Broker có thể chứa:

- Pact content và các version của Pact.
- Consumer/provider participant và version metadata.
- Provider verification results.
- Branches, tags và thông tin chọn version.
- Environments, deployment và release records.
- Webhook/configuration state được quản lý trong Broker.
- Các quan hệ và metadata cần để hiển thị matrix, history và compatibility.

Đừng chỉ backup các file Pact JSON mà bỏ database. Một tập Pact file rời không tái tạo đầy đủ quan hệ version, verification và deployment mà Broker cần để đưa ra quyết định.

Nếu deployment có cấu hình storage ngoài database, cần xác định chính xác dữ liệu nào nằm ở đó và backup nó cùng thời điểm nhất quán với database.

## 3. Phân loại dữ liệu: persistent, reproducible và secret

Trước khi thiết kế backup, phân loại dữ liệu:

| Nhóm | Ví dụ | Có thể tạo lại? | Yêu cầu |
|---|---|---|---|
| Contract/evidence | Pact content, verification results | Không nên giả định có thể tạo lại đầy đủ | Backup bền vững |
| Release state | Deployment/environment records | Có thể tái nhập một phần nhưng dễ sai lịch sử | Backup và kiểm soát restore |
| Application image | Pact Broker image | Có thể pull/build lại nếu pin version | Lưu version/digest |
| Runtime config | Broker URL, database settings, TLS config | Có thể tái tạo từ IaC | Version hóa và backup an toàn |
| Secrets | DB password, API token, private key | Không thể lấy lại từ log | Secret manager, escrow/rotation policy |
| Operational evidence | Backup logs, restore reports, alert history | Không nên phụ thuộc Broker database | Lưu ngoài Broker |

Điểm quan trọng là backup database không thay thế backup cấu hình và secrets. Ngược lại, lưu Docker Compose hoặc Kubernetes manifest cũng không bảo vệ Pact/verification data nếu database volume bị mất.

## 4. Thiết kế persistent database

Trong production, không lưu database bên trong filesystem layer có thể bị xóa cùng container. Dùng managed database hoặc database service có persistent volume, backup policy và monitoring rõ ràng.

Ví dụ kiến trúc Docker Compose minh họa:

```yaml
services:
  pact-broker:
    image: pactfoundation/pact-broker:<pinned-version>
    environment:
      PACT_BROKER_DATABASE_URL: <injected-from-secret-manager>
      PACT_BROKER_BASE_URL: https://contracts.example.internal
    ports:
      - "9292:9292"
    depends_on:
      - broker-db

  broker-db:
    image: postgres:<pinned-major-version>
    environment:
      POSTGRES_DB: pact_broker
      POSTGRES_USER: pact_broker
      POSTGRES_PASSWORD: <injected-from-secret-manager>
    volumes:
      - broker-postgres-data:/var/lib/postgresql/data

volumes:
  broker-postgres-data:
```

Đây là cấu trúc minh họa, không phải production-ready deployment manifest. Image tag, environment variable names, database URL format và port cần khớp với Pact Broker version/distribution đang dùng. Không commit password thật vào file Compose.

### Quy tắc với volume

- Dùng named volume hoặc persistent disk có lifecycle độc lập với container.
- Không chạy lệnh xóa volume khi chỉ muốn recreate Broker application.
- Có chính sách snapshot/backup cho volume.
- Theo dõi dung lượng và filesystem health.
- Xác định cách attach volume khi phục hồi sang host/cluster khác.
- Mã hóa volume hoặc disk theo tiêu chuẩn bảo mật của tổ chức.

`depends_on` chỉ giúp điều phối khởi động container theo Compose; nó không thay thế health check, database readiness hoặc cơ chế retry connection của Broker.

### Managed database hay tự vận hành?

| Lựa chọn | Ưu điểm | Trách nhiệm còn lại |
|---|---|---|
| Managed PostgreSQL | Có thể có backup, patching, HA và monitoring tích hợp | Cấu hình retention, restore test, quyền truy cập và DR |
| PostgreSQL tự quản lý | Kiểm soát topology, version và storage | Backup, replication, patch, failover và restore do đội vận hành đảm nhận |
| SQLite/local DB | Đơn giản cho demo hoặc môi trường nhỏ | Cần đánh giá concurrency, durability và quy mô trước khi dùng production |

Chọn theo quy mô, SLA và năng lực vận hành. Không dùng database demo chỉ vì container khởi động nhanh.

## 5. Xác định RPO và RTO trước khi chọn backup

Backup strategy phải xuất phát từ mức mất dữ liệu và thời gian gián đoạn chấp nhận được.

- **RPO (Recovery Point Objective):** lượng dữ liệu tối đa có thể mất, tính theo thời gian.
- **RTO (Recovery Time Objective):** thời gian tối đa để khôi phục dịch vụ về mức sử dụng được.

Ví dụ mục tiêu minh họa:

| Mức vận hành | RPO mục tiêu | RTO mục tiêu | Chiến lược gợi ý |
|---|---:|---:|---|
| Lab/dev | 24 giờ | 1 ngày | Backup định kỳ, restore thủ công |
| Team shared | 4 giờ | 4 giờ | Daily backup + incremental/WAL tùy DB |
| Production quan trọng | 15 phút | 1 giờ | Base backup + WAL/PITR hoặc managed PITR, standby phù hợp |

Các con số là ví dụ để thiết kế, không phải SLA mặc định của Pact Broker. Tổ chức phải xác định mục tiêu dựa trên tác động khi mất verification/deployment history, chi phí và khả năng vận hành.

### RPO/RTO không phải chỉ số trên tài liệu

Muốn biết có đạt mục tiêu hay không, cần đo:

- Thời điểm backup cuối cùng có thể restore thành công.
- Độ trễ WAL/replication nếu dùng PITR/standby.
- Thời gian dựng database và Broker application.
- Thời gian xác minh Broker truy cập được, dữ liệu đủ và release gate hoạt động.
- Thời gian chuyển DNS/traffic hoặc cập nhật CI credentials.

Nếu backup chạy mỗi đêm nhưng restore mất hai ngày, hệ thống không đạt RTO bốn giờ dù backup job luôn xanh.

## 6. Chọn loại backup phù hợp với database

Với PostgreSQL, thường kết hợp logical backup và physical backup/PITR tùy yêu cầu:

| Cơ chế | Mô tả | Phù hợp |
|---|---|---|
| Logical backup (`pg_dump`) | Xuất schema/data ở mức logic | Portable backup, migration và restore một database |
| Global objects (`pg_dumpall --globals-only`) | Lưu roles và global database objects | Khôi phục users/roles/permissions cần thiết |
| Physical/base backup | Sao chép data files theo cơ chế PostgreSQL | Phục hồi toàn instance hoặc PITR |
| WAL archiving | Lưu write-ahead logs liên tục | Khôi phục đến một thời điểm cụ thể |
| Managed snapshot/PITR | Nhà cung cấp quản lý snapshot/log backup | Giảm thao tác hạ tầng nếu restore được kiểm thử |

Logical backup hữu ích cho Broker database riêng. Physical backup và WAL/PITR phù hợp khi RPO thấp hoặc cần khôi phục cả instance. Hai cách có thể bổ sung nhau.

### Logical backup không phải file database đang chạy

Không sao chép tùy tiện thư mục data của PostgreSQL khi server đang hoạt động rồi coi đó là backup hợp lệ. Dùng công cụ backup được PostgreSQL hỗ trợ hoặc snapshot nhất quán theo quy trình storage/database.

## 7. Tạo logical backup với PostgreSQL

Ví dụ `pg_dump` ở định dạng custom:

```bash
pg_dump \
  --host <db-host> \
  --username <backup-user> \
  --dbname pact_broker \
  --format custom \
  --file pact-broker-2026-12-12.dump
```

Lưu global roles/objects riêng:

```bash
pg_dumpall \
  --host <db-host> \
  --username <backup-user> \
  --globals-only \
  --file pact-broker-globals-2026-12-12.sql
```

Ví dụ này là hướng dẫn vận hành; không chạy trong lúc soạn bài. Dùng credential được cấp quyền backup tối thiểu cần thiết. Tránh truyền password trực tiếp trong command line vì có thể xuất hiện trong process list hoặc log; ưu tiên secret manager, `.pgpass` được bảo vệ hoặc cơ chế credential của nền tảng.

### Kiểm tra file backup

Xem danh mục archive:

```bash
pg_restore --list pact-broker-2026-12-12.dump
```

Kiểm tra:

- Command kết thúc thành công.
- File có dung lượng hợp lý, không phải 0 byte.
- Archive đọc được và có schema/data entries mong đợi.
- Checksum được tạo và lưu cùng metadata backup.
- Backup được mã hóa trước khi chuyển ra nơi lưu trữ bên ngoài.

`pg_restore --list` chỉ xác nhận archive có thể được đọc ở mức cấu trúc; nó chưa chứng minh restore thành công hoặc dữ liệu Broker đầy đủ.

### Metadata đi kèm backup

Lưu manifest backup gồm:

- Timestamp bắt đầu/kết thúc.
- Database name và PostgreSQL major version.
- Pact Broker application version.
- Source environment/cluster identifier.
- Backup type và tool version.
- Checksum và encryption key identifier (không lưu key).
- WAL start/end position nếu dùng physical/PITR.
- Kết quả backup job và nơi lưu.

Không đặt credentials, password hoặc private key vào manifest.

## 8. Backup nhất quán khi có nhiều nơi lưu dữ liệu

Nếu toàn bộ trạng thái Broker nằm trong PostgreSQL, một logical backup database có thể là phần chính của backup set. Nhưng nếu deployment còn lưu dữ liệu ở object storage, file volume hoặc một dịch vụ ngoài khác, backup từng thành phần ở thời điểm tùy ý có thể tạo ra trạng thái không nhất quán.

Ví dụ:

1. Broker ghi metadata tham chiếu một artifact vào database.
2. File/object tương ứng được ghi vào storage ngoài.
3. Backup database chạy sau bước 1 nhưng trước bước 2.
4. Restore database thấy tham chiếu nhưng file không có trong backup.

Hoặc tình huống ngược lại: storage snapshot mới hơn database backup, chứa object mà metadata được restore chưa biết đến.

### Nguyên tắc tạo backup set

- Liệt kê mọi thành phần có dữ liệu bền vững.
- Xác định quan hệ giữa database và external storage.
- Dùng snapshot/backup theo cơ chế tạo điểm nhất quán của nền tảng.
- Nếu không có transaction xuyên nhiều hệ thống, ghi lại thời điểm và quy trình quiesce/maintenance phù hợp.
- Lưu manifest chứa ID snapshot và timestamp của từng thành phần.
- Kiểm tra restore cả bộ, không chỉ restore riêng database.

Không mặc định mọi Pact Broker deployment đều dùng external object storage. Chỉ đưa thành phần đó vào backup plan nếu cấu hình thực tế của deployment có sử dụng.

### Có cần dừng Broker khi backup?

Với PostgreSQL, `pg_dump` tạo một snapshot nhất quán theo cơ chế của PostgreSQL và thường không cần dừng ứng dụng cho logical backup thông thường. Physical snapshot/volume backup cần tuân thủ cơ chế snapshot nhất quán của database và storage provider. Nếu có external storage, cần thêm quy tắc đồng bộ riêng.

Đừng dừng dịch vụ theo thói quen nếu không cần; cũng đừng snapshot raw database files đang hoạt động mà không theo quy trình hỗ trợ. Hãy chọn phương pháp theo loại backup và tài liệu database/storage đang dùng.

## 9. Mã hóa, retention và lưu bản sao ngoài failure domain

Backup chỉ có ích khi còn truy cập được sau sự cố, nhưng cũng có thể chứa dữ liệu nội bộ về API, consumer, provider và release. Vì vậy, phải bảo vệ cả tính sẵn sàng lẫn tính bí mật.

### Mã hóa

- Mã hóa khi truyền từ database tới backup destination.
- Mã hóa backup tại nơi lưu bằng encryption key được quản lý.
- Hạn chế quyền đọc/restore theo vai trò.
- Không đặt key cạnh backup file theo cách cùng một sự cố có thể làm lộ cả hai.
- Theo dõi key rotation và khả năng giải mã backup cũ.
- Kiểm thử restore bằng key được quản lý theo quy trình khôi phục.

Nếu key bị mất, backup mã hóa có thể không dùng được. Nếu key bị lộ, attacker có thể đọc dữ liệu backup. Key management vì vậy là một phần của disaster recovery.

### Retention

Ví dụ policy minh họa:

| Loại backup | Retention ví dụ | Mục đích |
|---|---:|---|
| Daily logical backup | 14 ngày | Khôi phục nhanh sự cố gần đây |
| Weekly backup | 8 tuần | Khôi phục lỗi phát hiện muộn |
| Monthly archive | 12 tháng | Điều tra và yêu cầu audit |
| WAL/PITR window | 7–30 ngày | Khôi phục tới thời điểm trước lỗi |

Retention thực tế phụ thuộc quy định bảo mật, chi phí, RPO/RTO và vòng đời dữ liệu. Không giữ backup vô thời hạn nếu không có nhu cầu; không xóa bản backup cuối cùng còn đáp ứng retention.

### 3-2-1 và failure domain

Một cách thiết kế dễ nhớ:

- Có ít nhất 3 bản dữ liệu.
- Dùng 2 loại phương tiện/lớp lưu trữ khác nhau nếu phù hợp.
- Có ít nhất 1 bản ở failure domain khác hoặc offsite.

Đối với hệ thống cloud, bản backup ở bucket cùng tài khoản/quyền quản trị với production có thể vẫn bị xóa bởi cùng một credential bị chiếm quyền. Cân nhắc account/project khác, immutable retention/object lock và quyền xóa tách biệt.

### Immutable backup

Với môi trường quan trọng, dùng retention lock hoặc cơ chế chống sửa/xóa trong thời gian policy quy định. Tách quyền tạo backup khỏi quyền xóa backup; ghi audit log khi có thao tác thay đổi retention hoặc access policy.

## 10. Backup configuration và secrets riêng với database

Khôi phục database nhưng không có cấu hình/credentials phù hợp vẫn có thể khiến Broker không khởi động hoặc CI không kết nối được.

Các cấu hình cần lưu:

- Pact Broker image/version và deployment manifests.
- Database host/name/connection options (không lưu password dạng rõ).
- Public/base URL mà CI và webhook sử dụng.
- TLS certificates và certificate chain.
- Authentication/authorization configuration.
- Webhook endpoints và các integration settings.
- Network policy, DNS, ingress và load balancer configuration.
- External storage endpoint/bucket nếu có.

Secrets phải được lưu trong secret manager hoặc hệ thống escrow có kiểm soát. Backup policy cần trả lời:

1. Ai có quyền phục hồi secret khi primary secret manager gặp sự cố?
2. Có thể truy cập secret manager từ disaster recovery region không?
3. Key/certificate hết hạn trong lúc DR thì xử lý thế nào?
4. Khi rotate DB password, deployment và restore procedure cập nhật ra sao?
5. Làm sao khôi phục quyền truy cập cho CI mà không chia sẻ secret qua chat/log?

Không backup secret bằng cách ghi vào cùng repository với manifest. Không in environment variables có credentials ra console khi điều tra.

### URL và TLS khi phục hồi

Broker restore sang host hoặc region khác có thể có hostname khác. Trước khi chuyển CI:

- Kiểm tra public/base URL và callback/webhook URL.
- Cấp TLS certificate hợp lệ cho hostname đích.
- Kiểm tra DNS, ingress và firewall.
- Cập nhật secret/config của CI bằng quy trình được quản lý.
- Xác nhận consumer/provider publish Pact và verification vào cùng Broker instance.

Không chuyển traffic chỉ vì trang giao diện mở được; API và authentication mà pipeline dùng cũng phải hoạt động.

## 11. Giám sát database và dung lượng

Một backup gần đây không giúp nếu database đã hết disk hoặc connection pool cạn khiến Broker không thể ghi verification.

Theo dõi tối thiểu:

| Tín hiệu | Điều cần phát hiện |
|---|---|
| Database availability | Broker có kết nối được database không? |
| Connection count/pool saturation | Có cạn kết nối hoặc connection leak không? |
| Disk usage | Volume sắp hết dung lượng không? |
| Database size/growth | Tăng trưởng có bất thường không? |
| Query latency/locks | Giao dịch có chậm hoặc bị khóa không? |
| Backup age | Backup gần nhất có vượt ngưỡng không? |
| Backup duration/size | Backup có đột ngột ngắn, nhỏ hoặc thất bại không? |
| WAL/archive lag | PITR có còn trong RPO mục tiêu không? |
| Restore test age | Lần restore drill gần nhất khi nào? |
| Broker API health | Consumer/provider CI có gọi API được không? |

### Cảnh báo nên có

- Backup job thất bại hoặc không tạo artifact.
- Backup gần nhất cũ hơn RPO.
- WAL archiving hoặc replication lag vượt ngưỡng.
- Disk free thấp.
- Database connection failures tăng.
- Broker API 5xx hoặc latency tăng.
- Restore test quá hạn theo lịch.
- Certificate sắp hết hạn.

Không chỉ cảnh báo khi backup job trả non-zero. Job có thể trả thành công nhưng tạo file rỗng, snapshot sai volume hoặc bản backup không giải mã/restore được. Cần kiểm tra kích thước, checksum, archive readability và restore drill.

## 12. Backup theo lịch và xác minh kết quả

Một backup job nên thực hiện theo chuỗi:

```text
1. Resolve source database/cluster and Broker version
2. Create database backup or managed snapshot
3. Capture required global objects and external storage snapshot
4. Encrypt and transfer backup to protected destination
5. Calculate checksum and write manifest
6. Verify archive/snapshot metadata
7. Emit backup success/failure metric and alert
8. Apply retention policy
```

Ví dụ scheduler có thể gọi `pg_dump`, upload file và ghi manifest. Tuy nhiên, backup automation cần được triển khai bằng công cụ vận hành được tổ chức phê duyệt; bài này không cung cấp một script production dùng chung vì credentials, database topology, encryption và storage policy phụ thuộc môi trường.

### Backup success criteria

Chỉ đánh dấu backup thành công khi:

- Lệnh/snapshot hoàn tất.
- Artifact xuất hiện ở destination được bảo vệ.
- Kích thước và checksum được ghi nhận.
- Archive/snapshot metadata đọc được.
- Encryption/retention policy được áp dụng.
- Manifest chỉ ra source, version, thời điểm và loại backup.
- Alert/monitoring nhận được trạng thái job.

Backup job xanh không thay thế restore test. Restore test mới chứng minh quy trình có thể sử dụng artifact.

## 13. Khôi phục database từ logical backup

Restore phải được thực hiện trong môi trường cô lập trước, trừ khi đang xử lý sự cố production theo runbook đã được phê duyệt.

### Chuẩn bị môi trường

1. Dựng PostgreSQL instance hoặc database mới.
2. Chọn PostgreSQL version tương thích với backup và quy trình restore đã kiểm chứng.
3. Tạo role/permissions cần thiết.
4. Khôi phục global objects nếu cần.
5. Tạo database đích với encoding/locale phù hợp.
6. Xác minh disk capacity và quyền filesystem.
7. Giữ Broker application chưa nhận traffic trong lúc restore.

Ví dụ tạo database:

```sql
CREATE ROLE pact_broker LOGIN;
CREATE DATABASE pact_broker OWNER pact_broker;
```

Đây chỉ là minh họa. Trong production, dùng password/role provisioning qua secret manager và nguyên tắc least privilege; không tạo role login không password rồi đưa ra môi trường thật.

### Restore archive

Khôi phục archive custom bằng `pg_restore`:

```bash
pg_restore \
  --host <target-db-host> \
  --username <restore-user> \
  --dbname pact_broker \
  --no-owner \
  --exit-on-error \
  pact-broker-2026-12-12.dump
```

Tùy cách backup roles/owners, có thể cần restore global objects hoặc map owner/privileges tương ứng. `--no-owner` không tự tạo đầy đủ quyền ứng dụng; phải cấu hình grants/ownership sau restore theo policy.

### Không restore đè ngay lên production

Trước tiên restore vào database riêng và Broker instance riêng. Điều này giúp xác nhận:

- Archive hợp lệ.
- Schema/data restore thành công.
- Broker application version tương thích.
- API đọc Pact và verification được.
- Environment/deployment records có ý nghĩa.
- CI có thể xác thực vào Broker phục hồi.

Chỉ sau khi các kiểm tra này đạt mới lên kế hoạch cutover.

## 14. Xác minh dữ liệu sau restore

Database restore thành công về mặt kỹ thuật chưa đủ. Cần kiểm tra Broker có thể sử dụng dữ liệu đã phục hồi.

### Kiểm tra ở tầng database

- Database mở được và không có lỗi restore.
- Schema/migration state phù hợp với Broker application version.
- Roles, ownership và grants cho Broker user đúng.
- Không có lỗi encoding/locale.
- Database có dung lượng và index hợp lý.
- Không còn transaction/connection bất thường sau restore.

### Kiểm tra ở tầng Pact Broker

Khởi động Broker instance cô lập với:

- Broker application version đã được ghi trong backup manifest.
- Database vừa restore.
- Configuration tương ứng.
- Secrets được cấp qua secret manager.
- Base URL/TLS của môi trường test riêng.

Sau đó xác minh:

1. Trang/API Broker phản hồi health check.
2. Có thể đăng nhập bằng tài khoản test phù hợp.
3. Danh sách Pacticipants và versions có dữ liệu mong đợi.
4. Mở được Pact content đại diện.
5. Verification history có dữ liệu.
6. Branch/tag/environment/deployment records có thể đọc.
7. Webhook/configuration cần thiết còn hiện diện hoặc được khôi phục.
8. Consumer/provider test account có thể gọi API cần thiết.
9. can-i-deploy có thể chạy trên một cặp version đã biết trong môi trường cô lập.

Không chạy can-i-deploy trên production chỉ để kiểm tra restore. Dùng staging/DR Broker và test participants hoặc dữ liệu đã được xác định an toàn.

### Đối chiếu số liệu

Chọn một số mẫu có giá trị:

- Một Pact consumer/provider cũ.
- Một Pact gần thời điểm backup.
- Một provider verification PASS.
- Một verification FAIL có lịch sử.
- Một branch và deployment record.

Đối chiếu ID/version/timestamp với backup manifest hoặc báo cáo trước backup. Không cần đọc thủ công toàn bộ Pact database; cần có kiểm tra đại diện và quy trình audit phù hợp.

## 15. Point-in-time recovery với WAL

Logical backup thường phục hồi về thời điểm tạo dump. Nếu cần khôi phục tới một thời điểm ngay trước thao tác xóa/sửa nhầm, PostgreSQL có thể dùng base backup cùng WAL archive để point-in-time recovery (PITR).

Mô hình:

```mermaid
flowchart LR
    A[Base backup at T0] --> C[Restore database files]
    B[WAL archive T0 to T2] --> C
    C --> D[Replay WAL]
    D --> E[Stop at target time T1]
    E --> F[Recovered database]
```

Trong đó T1 nằm giữa T0 và T2, trước sự kiện lỗi. PITR chỉ khả thi nếu:

- Có base backup hợp lệ.
- WAL liên tục từ base backup tới thời điểm mục tiêu.
- Archive được lưu an toàn và không bị thiếu segment.
- Có cấu hình recovery phù hợp với PostgreSQL version.
- Đội vận hành biết cách xác định target time/LSN.

### PITR không phải nút undo

Chọn target time sai có thể khôi phục sau khi dữ liệu đã bị xóa hoặc trước khi giao dịch quan trọng hoàn tất. Cần phối hợp timestamp từ audit log, CI event, database log và người vận hành để chọn thời điểm.

### Khi nào dùng PITR thay vì logical restore?

| Tình huống | Cách khôi phục phù hợp |
|---|---|
| Chỉ cần restore bản dump sang môi trường test | Logical backup |
| Mất toàn bộ database instance | Base/physical backup và WAL hoặc managed restore |
| Xóa nhầm Pacticipant/deployment metadata gần đây | PITR tới trước thời điểm xóa, sau đó kiểm tra dữ liệu |
| Cần clone database cho audit | Snapshot/backup được hỗ trợ và restore cô lập |
| Cần di chuyển schema/version | Backup rồi migration theo quy trình nâng cấp, không coi PITR là migration |

Nếu chỉ một phần dữ liệu bị xóa, PITR thường khôi phục cả database tới một thời điểm; các giao dịch hợp lệ sau thời điểm đó cũng có thể bị mất. Có thể cần restore sang database phụ rồi trích xuất/đối chiếu dữ liệu theo quy trình được kiểm soát thay vì thay production ngay.

## 16. Quy trình disaster recovery

Một runbook DR phải xác định ai quyết định chuyển vùng, nơi lấy backup, cách dựng Broker và cách chuyển CI traffic.

Quy trình tổng quát:

```text
1. Declare incident and identify failure domain
2. Freeze destructive changes and record incident timeline
3. Select last known-good backup / PITR target
4. Provision database and Broker in recovery environment
5. Restore database and any required external storage
6. Restore configuration and retrieve secrets
7. Start Broker with compatible application version
8. Validate data, API, auth and representative can-i-deploy
9. Switch DNS/ingress/CI configuration
10. Monitor publish, verification and release-gate traffic
11. Reconcile deployment/environment records
12. Keep original source isolated until recovery is accepted
```

### Trước khi cutover

- Đảm bảo backup set và encryption key sẵn có.
- Xác nhận database restore thành công.
- Xác nhận Broker version/configuration.
- Xác nhận TLS certificate và DNS.
- Kiểm tra user/role và credentials của CI.
- Chạy smoke test Pact publish/verification trong môi trường DR bằng participant test.
- Xác nhận không có hai Broker instance độc lập cùng nhận writes từ pipeline.

### Sau cutover

- Theo dõi publish Pact và verification results.
- Theo dõi can-i-deploy failures/Unknown.
- Xác minh deployment records phản ánh environment thực tế.
- Kiểm tra webhook delivery và integration endpoints.
- Ghi nhận thời gian recovery thực tế so với RTO.
- Lập kế hoạch đưa backup job và monitoring về trạng thái bình thường.

Không mở write traffic đồng thời trên Broker cũ và Broker phục hồi nếu không có cơ chế đồng bộ/HA được thiết kế. Hai database độc lập sẽ phân nhánh lịch sử Pact và verification.

## 17. Cutover, rollback và dữ liệu phát sinh trong thời gian gián đoạn

Khi Broker bị gián đoạn, consumer/provider CI có thể:

- Không publish được Pact.
- Không publish được verification.
- Không chạy được can-i-deploy.
- Vẫn build/test local nhưng thiếu release evidence.

Không nên tự động bỏ qua compatibility gate chỉ vì Broker đang unavailable. Tổ chức cần policy riêng cho emergency release, có approval, audit và giới hạn phạm vi; không biến lỗi hạ tầng thành mặc định PASS.

### Xử lý dữ liệu phát sinh khi Broker gián đoạn

Nếu CI vẫn tạo Pact/test report trong thời gian Broker offline:

1. Lưu artifact Pact và build metadata an toàn trong CI artifact store.
2. Lưu provider verification report và provider version.
3. Không giả lập deployment record trong Broker chưa phục hồi.
4. Sau khi Broker hoạt động, publish lại theo version bất biến.
5. Kiểm tra Pact content và verification được liên kết đúng.
6. Chạy lại can-i-deploy trước release tiếp theo.

Không tái sử dụng application version cho nội dung khác. Nếu pipeline tạo nhiều Pact content cho cùng version trong sự cố, cần xử lý theo policy version immutability trước khi publish.

### Rollback Broker application

Nếu sự cố do nâng cấp Broker application:

- Giữ database backup/snapshot trước migration.
- Xác định migration có thay đổi schema hay data không.
- Chỉ rollback application image nếu version cũ tương thích với database schema hiện tại.
- Nếu migration không tương thích ngược, cần restore database snapshot hoặc dùng quy trình downgrade được hỗ trợ.
- Không chạy Broker version cũ trên database mới chỉ dựa vào giả định.

## 18. Nâng cấp Pact Broker và database có kiểm soát

Nâng cấp Broker application có thể đi kèm database migrations. Trước khi nâng cấp:

1. Đọc release notes và compatibility requirements của Broker version đích.
2. Kiểm tra PostgreSQL version được hỗ trợ.
3. Tạo backup database và configuration.
4. Xác minh backup bằng restore test.
5. Chạy thử migration trên bản clone gần production.
6. Đo thời gian migration và downtime.
7. Chuẩn bị rollback/restore plan.
8. Thực hiện nâng cấp trong maintenance window nếu cần.
9. Kiểm tra API, Pact content, verification và can-i-deploy sau upgrade.

### Vì sao phải kiểm tra restore trước upgrade?

Backup chưa từng restore có thể thiếu roles, sai encoding, thiếu external storage hoặc không giải mã được. Nếu phát hiện vấn đề sau khi migration production đã thay đổi schema, khả năng phục hồi sẽ khó hơn.

### Tách upgrade database và Broker application

Không nâng cả database major version, Broker application và hệ điều hành cùng một lúc nếu không có lý do và kế hoạch kiểm thử rõ. Thay đổi từng lớp giúp xác định nguyên nhân nếu có lỗi.

## 19. Bảo mật và quyền vận hành

Pact Broker có thể lưu hợp đồng chứa URL, field names, ví dụ payload và thông tin tích hợp nội bộ. Backup có thể nhạy cảm tương đương database production.

Nguyên tắc:

- Dùng service account riêng cho backup/restore.
- Least privilege cho read, write, publish, administer và delete.
- Tách quyền backup khỏi quyền xóa backup.
- Bảo vệ secret manager và encryption keys.
- Mã hóa đường truyền database/backup storage khi phù hợp.
- Audit các thao tác restore, record deployment, xóa data và đổi retention.
- Không đưa Pact payload nhạy cảm vào log hoặc backup manifest.
- Có quy trình cấp quyền khẩn cấp và thu hồi sau incident.

### Restore có thể làm lộ dữ liệu cũ

Database backup có thể chứa Pact hoặc metadata đã bị xóa khỏi Broker hiện tại. Khi restore sang môi trường mới, dữ liệu cũ có thể xuất hiện trở lại. Vì vậy:

- Giới hạn quyền truy cập DR Broker.
- Không mở public access chỉ để kiểm tra.
- Áp dụng cùng chính sách data retention/authorization.
- Sau restore, kiểm tra dữ liệu nào được phép đưa trở lại production.
- Nếu có yêu cầu xóa dữ liệu theo policy, cần xác định cách áp dụng lại sau recovery.

## 20. Restore drill: kiểm tra khả năng phục hồi theo lịch

Một restore drill là lần thực hành phục hồi có kiểm soát từ backup thật vào môi trường cô lập. Nó chứng minh cả quy trình, quyền truy cập, key và tài liệu hướng dẫn.

Lịch gợi ý:

| Môi trường | Tần suất minh họa |
|---|---|
| Lab/dev | Sau khi thay đổi backup procedure |
| Shared team Broker | Hàng quý |
| Production quan trọng | Hàng tháng hoặc theo yêu cầu RTO/audit |

Tần suất thực tế do policy và rủi ro quyết định. Sau mỗi lần thay đổi PostgreSQL, Broker image, secret manager, storage provider hoặc encryption key, cần cân nhắc chạy lại drill sớm.

### Kịch bản drill

1. Chọn một backup set gần đây.
2. Xác nhận checksum và giải mã bằng key hợp lệ.
3. Dựng database cô lập.
4. Restore database và external storage nếu có.
5. Dựng Broker version/config tương ứng.
6. Xác minh participant, Pact, verification, environment và deployment records.
7. Chạy API smoke test và can-i-deploy test an toàn.
8. Đo RTO và xác định điểm restore/RPO thực tế.
9. Ghi lại lỗi, người xử lý và thời gian.
10. Xóa môi trường drill theo quy trình bảo mật sau khi lưu report.

### Những gì cần ghi trong report

- Backup identifier và timestamp.
- Broker/PostgreSQL version.
- Restore target và environment.
- Checksum/decryption result.
- Thời gian bắt đầu/kết thúc từng bước.
- Các kiểm tra dữ liệu đã thực hiện.
- Kết quả API/auth/can-i-deploy.
- RPO/RTO đo được.
- Blocker và action item.

Restore drill không phải Content QA của các hợp đồng; nó xác minh khả năng khôi phục dữ liệu và dịch vụ vận hành.

## 21. High availability không thay thế backup

Replication và high availability (HA) giúp giảm downtime khi node/database gặp sự cố. Nhưng replication thường sao chép cả thao tác xóa nhầm, ghi sai hoặc corruption logic sang replica.

| Cơ chế | Giúp xử lý | Không thay thế |
|---|---|---|
| Database standby/replication | Failover khi primary host hỏng | Backup lịch sử độc lập |
| Multi-zone database | Giảm rủi ro một zone lỗi | Offsite backup và PITR |
| Snapshot | Khôi phục trạng thái tại thời điểm snapshot | WAL liên tục nếu cần point-in-time |
| Logical backup | Restore dữ liệu logic | HA/failover tức thời |
| WAL/PITR | Khôi phục đến thời điểm trước lỗi | Quy trình dựng Broker/config/network |

Một thiết kế production thường cần cả HA lẫn backup/restore. Đừng xóa backup cũ chỉ vì database đã có replica.

## 22. Runbook nhanh cho các sự cố thường gặp

| Sự cố | Dấu hiệu | Hành động đầu tiên |
|---|---|---|
| Broker container mất | UI/API không truy cập được, DB còn healthy | Dựng lại application từ image đã pin, giữ nguyên persistent database |
| Database volume mất | Broker không kết nối hoặc DB không khởi động | Dừng writes, xác định backup/snapshot gần nhất, restore vào instance mới |
| Database corruption | Query lỗi, dữ liệu không đọc được | Cô lập primary, chọn PITR/backup trước thời điểm lỗi |
| Xóa nhầm metadata | Pacticipant/record biến mất | Xác định thời điểm và phạm vi; cân nhắc PITR sang instance phụ để trích xuất |
| Encryption key mất | Backup tồn tại nhưng không giải mã được | Kích hoạt key recovery/escrow; không xóa hoặc ghi đè backup |
| Broker URL/DNS lỗi | CI không publish hoặc verify được | Kiểm tra DNS/TLS/ingress và endpoint, chưa cần restore DB nếu DB khỏe |
| DB credentials sai/hết hạn | Connection/auth failures | Khôi phục/rotate secret và cập nhật deployment an toàn |
| Disk đầy | Write failures, latency tăng | Dừng tăng tải không cần thiết, mở rộng disk/giải phóng theo retention policy, xác minh DB |
| Backup job không chạy | Backup age vượt RPO | Sửa scheduler/permissions/storage và tạo backup mới |
| Restore thất bại | Archive/roles/schema không khớp | Dùng bản backup khác hoặc điều chỉnh restore mapping trong môi trường cô lập |

### Quy tắc ưu tiên khi sự cố xảy ra

1. Bảo vệ dữ liệu còn nguyên; tránh thao tác phá hủy.
2. Xác định failure domain và thời điểm bắt đầu.
3. Chọn recovery point theo RPO và tính toàn vẹn.
4. Restore vào môi trường cô lập.
5. Xác minh Broker và evidence.
6. Chuyển traffic có kiểm soát.
7. Cập nhật deployment/configuration metadata và ghi incident report.

Không chạy các lệnh xóa volume, reset database hoặc migration thử nghiệm trên primary khi chưa có recovery point xác nhận.

## 23. Duy trì contract workflow trong lúc Broker gián đoạn

Broker downtime ảnh hưởng đến chia sẻ contract và release evidence, nhưng không nhất thiết mọi hoạt động phát triển phải dừng. Cần phân biệt build/test nội bộ với quyết định triển khai.

Trong thời gian Broker không truy cập:

- Consumer vẫn có thể chạy test local và lưu Pact artifact trong CI.
- Provider vẫn có thể chạy unit/integration tests.
- Provider verification có thể tạo report cục bộ nếu đã có Pact artifact, nhưng chưa có Broker record cho tới khi publish thành công.
- Release gate cần giữ trạng thái chưa xác định nếu không thể hỏi Broker, trừ khi có emergency policy được phê duyệt.
- Không đánh dấu can-i-deploy PASS bằng cách bỏ qua bước hoặc hard-code exit code.

Sau khi Broker phục hồi:

1. Publish các Pact artifact chưa được publish với đúng consumer versions.
2. Publish provider verification results với đúng provider versions.
3. Kiểm tra không có version bị tái sử dụng với nội dung khác.
4. Đồng bộ environment/deployment records với hệ thống thực tế.
5. Chạy lại can-i-deploy trước release tiếp theo.

Nếu ứng dụng đã được emergency deploy trong thời gian Broker downtime, phải ghi nhận exception/audit và kiểm tra compatibility ngay khi Broker hoạt động. Không tạo deployment record giả để che việc release gate chưa chạy.

## 24. Bài thực hành: backup và phục hồi một Broker lab

Mục tiêu là chứng minh dữ liệu Pact/verification còn dùng được sau khi dựng lại Broker application và restore database.

### Chuẩn bị

1. Dùng một Pact Broker lab riêng, không dùng production.
2. Cấu hình PostgreSQL với persistent volume.
3. Publish ít nhất một Pact từ consumer sample.
4. Chạy provider verification và xác nhận có result.
5. Ghi nhận Pacticipant/version, branch và deployment metadata mẫu.
6. Lưu Broker image version, database version và config cần để dựng lại.

### Backup

1. Tạo logical backup database bằng công cụ PostgreSQL phù hợp.
2. Lưu global objects/roles nếu cần.
3. Mã hóa và chuyển backup sang storage riêng.
4. Tạo checksum và manifest.
5. Xác nhận archive có thể đọc.
6. Ghi thời điểm backup và version của Broker/database.

### Phục hồi

1. Dựng PostgreSQL instance mới trong network cô lập.
2. Restore roles/database và logical backup.
3. Dựng Broker application bằng image version tương ứng.
4. Inject credentials từ secret manager.
5. Dùng hostname/TLS riêng cho DR lab.
6. Khởi động Broker và kiểm tra health/API.
7. Mở Pact đã publish trước backup.
8. Kiểm tra provider verification result.
9. Kiểm tra branch/environment/deployment metadata.
10. Chạy can-i-deploy với participant/version test trong môi trường cô lập.
11. Ghi lại thời gian restore và kết quả.

### Mô phỏng lỗi và phục hồi

Sau khi đã xác nhận backup:

- Xóa container Broker application rồi dựng lại từ image đã pin; xác minh database data vẫn còn.
- Trong một môi trường lab riêng, restore backup vào database khác và so sánh dữ liệu đại diện.
- Nếu có PITR, thử khôi phục tới thời điểm trước một thay đổi metadata đã tạo trong lab.
- Thử khôi phục cấu hình/secrets theo quy trình DR.

Không xóa persistent volume của môi trường duy nhất chứa dữ liệu lab trước khi có backup đã restore thành công.

### Ma trận ghi nhận

| Kiểm tra | Kết quả cần ghi |
|---|---|
| Backup archive | Thành công/thất bại, kích thước, checksum |
| Database restore | Thành công/thất bại, thời gian |
| Broker startup | Health/API response |
| Pact content | Participant/version và interaction mẫu còn đọc được |
| Verification history | PASS/FAIL record còn hiện diện |
| Deployment metadata | Environment/version đúng |
| can-i-deploy | Kết quả với cặp version đã biết |
| RPO thực tế | Thời điểm dữ liệu mới nhất phục hồi được |
| RTO thực tế | Tổng thời gian tới khi Broker sẵn sàng |

Không ghi PASS nếu chỉ container khởi động mà không xác minh dữ liệu và API.

## 25. Checklist vận hành

### Persistence

- [ ] Broker application không lưu dữ liệu duy nhất trong container filesystem.
- [ ] Database/storage có persistent lifecycle độc lập.
- [ ] Đã xác định mọi thành phần external storage nếu có.
- [ ] Broker image và PostgreSQL version được pin.
- [ ] Volume, disk và database capacity được giám sát.

### Backup

- [ ] Có RPO/RTO được phê duyệt.
- [ ] Logical backup hoặc physical/PITR phù hợp mục tiêu.
- [ ] Global roles/permissions được bảo vệ.
- [ ] Backup set nhất quán với external storage nếu có.
- [ ] Backup được mã hóa, có checksum và manifest.
- [ ] Có offsite/immutable copy và retention policy.
- [ ] Backup job có alert khi thất bại hoặc quá hạn.

### Restore và DR

- [ ] Restore đã được thử trong môi trường cô lập.
- [ ] Có Broker version/configuration tương thích với database backup.
- [ ] Secrets/encryption keys có quy trình recovery.
- [ ] Pact content và verification history được xác minh.
- [ ] Branch, environment và deployment records được kiểm tra.
- [ ] Có runbook cutover, rollback và xử lý downtime.
- [ ] RPO/RTO thực tế được đo và báo cáo.

### Governance

- [ ] Backup/restore có owner và quyền hạn rõ.
- [ ] Thao tác restore, retention và xóa có audit.
- [ ] Broker URL/TLS/credentials được bảo vệ.
- [ ] CI không bỏ qua can-i-deploy khi Broker unavailable.
- [ ] Artifact/version được deploy khớp build đã verify.
- [ ] Sau DR, deployment records được đồng bộ với thực tế.

## 26. Câu hỏi tự đánh giá

1. Vì sao Pact Broker database quan trọng hơn container filesystem?
2. Những dữ liệu nào mất đi có thể làm can-i-deploy thiếu bằng chứng?
3. Logical backup khác physical backup/PITR thế nào?
4. Vì sao backup database và external storage phải nhất quán?
5. RPO và RTO được đo bằng dữ liệu nào?
6. Vì sao replication không thay thế backup?
7. Sau khi restore database, cần kiểm tra những dữ liệu Broker nào?
8. Vì sao không nên record deployment trước khi rollout thành công?
9. Nếu Broker downtime, vì sao không được coi can-i-deploy unavailable là PASS?
10. Làm sao chứng minh artifact deploy là artifact đã được provider verification?

**Điểm cốt lõi:** độ bền của Pact Broker phụ thuộc vào database/storage, cấu hình, secrets và khả năng phục hồi đã được diễn tập. Backup chỉ đáng tin khi có checksum, được lưu ngoài failure domain và đã restore thành công. Sau phục hồi, phải xác minh Pact, verification, version, environment và can-i-deploy trước khi đưa Broker trở lại làm nguồn quyết định release.
