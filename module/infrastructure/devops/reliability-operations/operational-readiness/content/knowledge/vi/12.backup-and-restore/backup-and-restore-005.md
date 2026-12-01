# Bảo vệ bản sao lưu bằng kiểm soát quyền và mã hóa phù hợp

Bản sao lưu chỉ có giá trị khi dữ liệu được bảo vệ khỏi truy cập trái phép, sửa đổi, mã hóa phá hoại hoặc xóa nhầm, đồng thời vẫn có thể truy cập để khôi phục khi xảy ra sự cố. Nếu tài khoản ứng dụng có thể xóa backup, nếu cùng một credential quản lý cả production lẫn kho backup, hoặc nếu khóa mã hóa bị mất, bản sao lưu có thể không còn hữu ích đúng lúc cần phục hồi. Vì vậy, kiểm soát quyền và mã hóa phải được thiết kế cùng vòng đời backup, restore và ứng phó sự cố.

Trong module **DEVOPS_RELIABILITY_OPERATIONS_OPERATIONAL_READINESS**, khả năng backup/restore là một phần của đánh giá readiness về dữ liệu, bảo mật, phục hồi và bàn giao vận hành. Bài học này trình bày cách xác định mối đe dọa đối với backup, tách biệt danh tính và phạm vi quyền, áp dụng least privilege, MFA và dual control, bảo vệ bản sao bằng immutability/retention, mã hóa dữ liệu khi truyền và khi lưu, quản lý vòng đời khóa, rồi chứng minh có thể restore trong điều kiện an toàn. Trọng tâm là bảo vệ cả dữ liệu backup, metadata/catalog, bản sao ngoài vùng và khóa cần để giải mã.

## 1. Vì sao backup cần lớp bảo vệ riêng?

Backup thường chứa dữ liệu có giá trị tương đương hoặc cao hơn dữ liệu production: bản ghi khách hàng, giao dịch, thông tin định danh, cấu hình, log, snapshot database hoặc file hệ thống. Backup có thể tập trung dữ liệu từ nhiều hệ thống và tồn tại lâu hơn dữ liệu đang hoạt động. Nếu quyền truy cập hoặc mã hóa yếu, kho backup trở thành mục tiêu hấp dẫn cho kẻ tấn công.

Các tình huống rủi ro thường gặp:

- Credential của production bị đánh cắp và được dùng để xóa backup hoặc thay đổi retention.
- Tài khoản backup có quyền quản trị rộng, đồng thời có thể xóa cả bản sao immutable hoặc sửa policy.
- Một người vừa tạo backup, vừa phê duyệt xóa và thay đổi khóa mà không có kiểm soát độc lập.
- Backup được truyền qua mạng không mã hóa hoặc lưu trên storage không mã hóa.
- Khóa mã hóa bị xóa, hết hạn, disable hoặc mất quyền truy cập khiến backup không thể giải mã.
- Kẻ tấn công mã hóa dữ liệu production rồi ghi đè hoặc xóa bản sao backup có thể truy cập bằng cùng danh tính.
- Bản backup được sao chép sang tài khoản/vùng khác nhưng quyền và policy vẫn kế thừa từ production.
- Bản backup cũ giữ dữ liệu nhạy cảm lâu hơn retention policy hoặc không được xóa theo yêu cầu.
- Backup job báo thành công nhưng snapshot chưa hoàn tất, catalog sai hoặc key reference không còn hợp lệ.

Do đó, mục tiêu bảo vệ backup cần bao phủ ít nhất bốn thuộc tính:

| Thuộc tính | Câu hỏi cần trả lời | Kiểm soát tiêu biểu |
|---|---|---|
| **Confidentiality** | Ai có thể đọc hoặc giải mã backup? | Least privilege, encryption, key access policy, audit. |
| **Integrity** | Ai có thể sửa, ghi đè hoặc thay thế backup? | Immutability, checksum, versioning, separation of duties. |
| **Availability / recoverability** | Backup và khóa có thể truy cập khi cần restore không? | Replication, isolated account, key recovery, restore exercise. |
| **Retention / deletion governance** | Bản sao được giữ và xóa đúng chính sách không? | Retention lock, lifecycle policy, approval và audit trail. |

Mã hóa bảo vệ tính bí mật nhưng không tự ngăn người có quyền xóa object. Immutability hạn chế sửa/xóa trong một khoảng thời gian nhưng không tự bảo đảm backup có thể giải mã hoặc dữ liệu bên trong chính xác. Cần phối hợp nhiều lớp.

## 2. Xác định phạm vi và mối đe dọa

Trước khi chọn công nghệ, hãy lập bản đồ những gì cần bảo vệ và ai có thể tác động đến chúng. Phạm vi không chỉ là file backup; còn có snapshot, transaction log, backup catalog, encryption key, policy, lịch chạy, replication target và tài khoản quản trị.

### 2.1. Tài sản cần bảo vệ

| Tài sản | Giá trị / tác động nếu bị xâm phạm | Câu hỏi kiểm soát |
|---|---|---|
| Backup data | Lộ dữ liệu, mất khả năng khôi phục hoặc phục hồi dữ liệu sai. | Được mã hóa, bất biến và xác minh integrity ra sao? |
| Snapshot / volume copy | Có thể chứa toàn bộ filesystem hoặc database. | Ai tạo, mount, copy, share hoặc xóa snapshot? |
| Transaction log / WAL / binlog | Cần cho point-in-time recovery; có thể chứa thay đổi nhạy cảm. | Được bảo vệ và lưu liên tục như backup full không? |
| Backup catalog / metadata | Chứa vị trí, thời gian, version, key reference và quan hệ chuỗi backup. | Có thể bị sửa để làm mất dấu hoặc trỏ sai bản backup không? |
| Encryption keys | Mất khóa có thể khiến dữ liệu không thể giải mã. | Ai quản lý, rotate, disable, delete và recover khóa? |
| Backup policy / schedule | Quyết định nội dung, thời điểm và retention. | Ai có quyền sửa lịch, scope, retention và destination? |
| Backup credentials | Cho phép đọc/ghi/xóa hoặc điều phối backup. | Credential có tách khỏi production và được quản lý an toàn không? |
| Restore environment | Nơi dữ liệu được giải mã và đưa trở lại hệ thống. | Có cô lập, giới hạn quyền và kiểm tra malware/integrity không? |
| Replication target | Bản sao ở tài khoản, vùng hoặc hệ thống khác. | Có độc lập về danh tính, policy và khả năng xóa không? |

### 2.2. Các kịch bản đe dọa

Hãy xem xét cả lỗi vô ý, lỗi cấu hình, tài khoản nội bộ bị xâm phạm và tấn công có chủ đích.

| Kịch bản | Cách xảy ra | Hậu quả có thể có |
|---|---|---|
| Ransomware | Kẻ tấn công dùng quyền production để mã hóa dữ liệu và xóa/ghi đè backup. | Không còn bản sạch để phục hồi. |
| Credential compromise | Access key, token hoặc session của backup operator bị đánh cắp. | Đọc, tải, xóa hoặc thay đổi backup theo quyền được cấp. |
| Insider misuse | Người có quyền xóa backup hoặc hạ retention ngoài quy trình. | Mất bản sao cần cho điều tra/khôi phục. |
| Policy misconfiguration | Bucket/container mở công khai hoặc policy cho phép principal quá rộng. | Rò rỉ dữ liệu hoặc phá hoại backup. |
| Key loss / key deletion | KMS key bị xóa hoặc quyền decrypt bị thu hồi. | Backup còn tồn tại nhưng không thể giải mã. |
| Replication propagation | Backup bị xóa ở nguồn và thao tác xóa được replicate sang đích. | Nhiều bản sao cùng mất. |
| Retention failure | Lifecycle rule xóa sớm hoặc retention lock không được áp dụng. | Không giữ đủ lịch sử cần thiết. |
| Restore compromise | Backup độc hại hoặc đã bị sửa được đưa vào production. | Phục hồi xong nhưng tái nhiễm hoặc làm sai dữ liệu. |

Threat model nên ghi actor, quyền ban đầu, đường truy cập, tài sản bị ảnh hưởng, lớp kiểm soát hiện có, khả năng phát hiện và phương án phục hồi. Với dữ liệu critical, cần đánh giá cả trường hợp tài khoản quản trị production bị chiếm quyền.

## 3. Kiến trúc bảo vệ backup và nguyên tắc tách biệt

Một thiết kế an toàn thường tách backup khỏi môi trường production ở cấp danh tính, quyền, tài khoản hoặc subscription, network và miền quản trị. Mức tách biệt phụ thuộc nền tảng và yêu cầu tổ chức, nhưng cần giảm khả năng một sự cố ở production đồng thời phá hủy mọi bản backup.

### 3.1. Tách control plane và data plane

- **Data plane:** dữ liệu backup, snapshot, log và các bản sao được lưu.
- **Control plane:** policy, schedule, catalog, identity, key policy, retention và thao tác quản trị.

Nếu cùng một tài khoản hoặc role có thể đọc/ghi/xóa dữ liệu và thay đổi mọi policy, attacker có thể vừa phá dữ liệu vừa vô hiệu hóa kiểm soát. Nên tách vai trò vận hành backup khỏi vai trò quản trị retention, key và account security.

### 3.2. Tách miền quản trị

Các phương án có thể gồm:

- Backup vault hoặc storage account riêng với production account.
- Project/subscription/account riêng cho backup.
- Replication sang region hoặc hệ thống lưu trữ độc lập.
- Backup copy do dịch vụ quản lý hoặc tài khoản khác sở hữu.
- Quyền quản trị backup không dùng chung credential với application runtime.
- Kênh quản trị tách biệt hoặc hạn chế network path đến vault.

Không phải tổ chức nào cũng cần một tài khoản hoàn toàn độc lập cho từng workload. Điều cần chứng minh là credential của ứng dụng hoặc operator production không thể tự ý xóa mọi bản backup, thay đổi retention và xóa key mà không có lớp phê duyệt khác.

### 3.3. Mô hình tham khảo

```mermaid
flowchart LR
    subgraph PROD[Production account / environment]
      APP[Application / Database]
      AGENT[Backup agent / service identity]
      APP --> AGENT
    end
    subgraph VAULT[Isolated backup account / vault]
      INGEST[Backup ingest endpoint]
      STORE[(Encrypted immutable backup)]
      CATALOG[(Backup catalog / metadata)]
      INGEST --> STORE
      INGEST --> CATALOG
    end
    subgraph SECURITY[Security control plane]
      IAM[Identity and approval]
      KMS[KMS / HSM key management]
      AUDIT[Audit and alerting]
    end
    AGENT -->|Scoped write / append| INGEST
    KMS --> STORE
    IAM --> INGEST
    IAM --> KMS
    STORE --> AUDIT
    CATALOG --> AUDIT
    subgraph RECOVERY[Isolated recovery environment]
      RESTORE[Restore identity / operator]
      CLEAN[Quarantine and validation]
      TARGET[Recovery target]
      RESTORE --> CLEAN --> TARGET
    end
    STORE -->|Approved read / restore| CLEAN
    KMS -->|Authorized decrypt| CLEAN
```

Sơ đồ thể hiện các miền trách nhiệm. Cách kết nối và quyền cụ thể tùy nhà cung cấp; cần xác minh backup agent chỉ có quyền cần thiết, restore identity có thể đọc đúng bản sao, và key policy cho phép giải mã trong tình huống phục hồi được phê duyệt.

### 3.4. Nguyên tắc 3-2-1 và bản sao bất biến

Quy tắc 3-2-1 thường được diễn giải là giữ nhiều bản sao, trên ít nhất hai loại phương tiện hoặc miền lưu trữ, và có ít nhất một bản sao ngoài site/chính môi trường. Nhiều tổ chức mở rộng thành 3-2-1-1-0: có thêm một bản sao offline hoặc immutable và không còn lỗi chưa được xác minh qua kiểm tra restore/integrity. Đây là hướng dẫn thiết kế, không thay thế phân tích RPO/RTO, threat model hoặc yêu cầu pháp lý.

Một bản sao ngoài vùng nhưng dùng cùng credential quản trị, cùng key và cùng policy xóa có thể không độc lập trước một cuộc tấn công. Đánh giá independence phải xem cả dữ liệu, identity, control plane, key management và khả năng xóa lan truyền.

## 4. Kiểm soát quyền truy cập theo least privilege

Least privilege nghĩa là mỗi principal chỉ có quyền cần thiết để thực hiện nhiệm vụ được giao, trong đúng phạm vi và thời gian cần thiết. Với backup, nên phân tách quyền tạo, ghi, đọc, restore, thay đổi retention, xóa và quản lý khóa.

### 4.1. Phân biệt các principal

| Principal / vai trò | Nhiệm vụ | Quyền có thể cần | Quyền nên bị giới hạn |
|---|---|---|---|
| Backup service identity | Tạo bản sao theo lịch. | Đọc dữ liệu nguồn, gửi backup đến vault, ghi metadata cần thiết. | Không tự xóa bản sao cũ, thay retention lock hoặc xóa KMS key. |
| Backup operator | Theo dõi job và xử lý lỗi backup. | Xem trạng thái, retry job, xem log và metadata. | Không mặc nhiên có quyền tải toàn bộ dữ liệu hoặc xóa vault. |
| Restore operator | Thực hiện restore được phê duyệt. | Đọc bản backup, yêu cầu decrypt và ghi vào recovery target. | Không thay đổi retention/key policy hoặc truy cập production không cần thiết. |
| Vault administrator | Quản lý cấu hình vault, retention và replication. | Thay đổi policy theo quy trình và phê duyệt. | Không dùng chung với application runtime; thao tác nhạy cảm cần audit/approval. |
| Key administrator | Quản lý key lifecycle và policy. | Tạo/rotate/enable/disable key theo kiểm soát. | Không tự ý đọc backup hoặc dùng key để giải mã dữ liệu nghiệp vụ. |
| Security auditor | Rà soát policy và log. | Read-only policy, audit event và cấu hình. | Không có quyền thay đổi backup/key. |
| Break-glass operator | Xử lý sự cố khẩn cấp. | Quyền tạm thời, giới hạn và được ghi nhận. | Không dùng thường xuyên; cần phê duyệt và rà soát sau sự kiện. |

### 4.2. Tách quyền theo thao tác

Một ma trận quyền nên phân biệt:

- `CreateBackup`: khởi tạo backup hoặc snapshot.
- `WriteBackup`: ghi dữ liệu backup vào đích được chỉ định.
- `List/Describe`: xem danh sách và metadata.
- `ReadBackup`: đọc nội dung backup.
- `RestoreBackup`: khởi tạo restore vào target được phép.
- `ChangeRetention`: thay đổi thời gian giữ hoặc retention lock.
- `DeleteBackup`: xóa bản sao sau khi đủ điều kiện.
- `ManageVault`: thay đổi policy, replication, lifecycle hoặc access.
- `ManageKey`: tạo, rotate, disable, schedule deletion hoặc sửa key policy.
- `Decrypt`: dùng khóa để giải mã trong một context được phép.

Không nên gộp tất cả vào một role `BackupAdmin` gán cho nhiều người hoặc service. Nếu nền tảng chỉ cung cấp role tổng hợp, hãy tạo lớp kiểm soát bổ sung như approval, privileged access management, immutable retention hoặc account boundary.

### 4.3. Ví dụ ma trận quyền

| Principal | Create/write | Read/restore | Delete | Retention/key admin |
|---|---:|---:|---:|---:|
| Backup service | Có, theo source/destination được chỉ định | Không mặc định | Không | Không |
| Backup operator | Retry hoặc trigger job theo policy | Metadata/log cần thiết | Không | Không |
| Restore operator | Ghi vào recovery target | Có, theo ticket/approval | Không | Không |
| Vault administrator | Theo nhiệm vụ | Theo nhiệm vụ | Chỉ qua quy trình riêng | Có kiểm soát/approval |
| Key administrator | Không | Không mặc định | Không | Có kiểm soát/approval |
| Security auditor | Không | Read-only policy/audit | Không | Không |

Ma trận là ví dụ. Một số nền tảng yêu cầu quyền đọc hoặc decrypt để thực hiện backup/restore; cần phân tích quyền hiệu lực và tách quyền ở cấp nhỏ nhất mà nền tảng hỗ trợ.

### 4.4. Tách quyền ghi và quyền xóa

Một backup agent thường cần ghi bản sao mới nhưng không cần xóa bản sao cũ. Nếu cùng identity có quyền `PutObject` và `DeleteObject`, credential bị xâm phạm có thể xóa cả backup. Hãy ưu tiên append-only/write-only scope, object versioning, retention lock hoặc vault policy hạn chế xóa.

Quyền xóa nên được cấp cho một vai trò riêng, chỉ thực hiện sau khi retention hết hạn và có approval/audit. Với dữ liệu critical, có thể yêu cầu dual control: một người yêu cầu, một người độc lập phê duyệt.

### 4.5. MFA và privileged access

Các thao tác nhạy cảm như xóa backup, thay retention, disable key, sửa trust policy hoặc thay đổi vault access nên yêu cầu xác thực mạnh và quy trình privileged access phù hợp. MFA cần được áp dụng cho người dùng quản trị; service identity nên dùng workload identity, certificate hoặc cơ chế credential ngắn hạn thay vì access key dài hạn.

Nếu nền tảng hỗ trợ just-in-time access, cấp quyền admin trong thời gian ngắn, có ticket/approval và tự động thu hồi. Rà soát quyền định kỳ và ngay sau khi người dùng đổi vai trò hoặc rời tổ chức.

### 4.6. Break-glass access

Break-glass là quyền khẩn cấp khi luồng truy cập thông thường không khả dụng. Quy trình cần nêu điều kiện kích hoạt, người phê duyệt, credential retrieval, thời hạn, phạm vi, audit, thông báo và hậu kiểm. Credential khẩn cấp phải được bảo vệ riêng, kiểm tra định kỳ và không dùng cho công việc thường ngày.

Không nên dựa vào một tài khoản break-glass duy nhất mà không kiểm tra khả năng truy cập khi hệ thống IAM chính bị lỗi. Đồng thời, cần tránh tạo một tài khoản khẩn cấp không được giám sát có quyền xóa mọi backup và key.

## 5. Immutability, retention lock và bảo vệ khỏi xóa/sửa

Immutability hạn chế việc sửa đổi hoặc xóa backup trong một khoảng thời gian. Tùy nền tảng, cơ chế có thể là WORM (Write Once Read Many), object lock, vault lock, immutable snapshot, retention policy được khóa hoặc bản sao offline.

### 5.1. Retention và immutable period

Retention xác định thời gian cần giữ bản sao. Retention cần dựa trên:

- RPO/RTO và số điểm khôi phục cần có.
- Tần suất backup full/incremental và thời gian lưu transaction log.
- Yêu cầu nghiệp vụ, hợp đồng, audit và pháp lý.
- Thời gian phát hiện sự cố hoặc ransomware có thể kéo dài.
- Chi phí storage và yêu cầu xóa dữ liệu khi hết hạn.

Immutable period cần đủ dài để phát hiện và ứng phó sự cố nhưng không được đặt tùy tiện. Quá ngắn có thể để attacker xóa bản sao trước khi phát hiện; quá dài có thể xung đột với retention/deletion policy hoặc làm tăng chi phí và lưu dữ liệu quá mức.

### 5.2. Governance mode và compliance mode

Một số object storage cung cấp chế độ retention với mức bảo vệ khác nhau. Chế độ governance có thể cho phép principal đặc biệt bỏ qua retention nếu có quyền phù hợp; chế độ compliance có thể ngăn cả administrator xóa hoặc rút ngắn retention trước khi hết hạn. Tên gọi và semantics tùy nhà cung cấp.

Reviewer phải xác minh hành vi thực tế của nền tảng, principal nào có thể bypass, policy có thể bị thay đổi hay không và thao tác có audit. Không chỉ dựa vào nhãn “immutable” trong giao diện.

### 5.3. Versioning và delete protection

Versioning giữ nhiều phiên bản của object nhưng không tự bảo vệ mọi phiên bản khỏi việc xóa vĩnh viễn. Delete marker hoặc lifecycle rule có thể làm dữ liệu khó truy cập dù object version vẫn tồn tại. Cần kiểm tra quyền xóa version, quyền xóa marker, retention lock và hành vi lifecycle.

### 5.4. Replication không đồng nghĩa với backup độc lập

Replication giúp duy trì bản sao ở nơi khác nhưng có thể replicate cả thao tác xóa, ghi đè hoặc dữ liệu đã mã hóa. Để chống phá hoại, cần kết hợp destination policy, retention lock, identity tách biệt và khả năng phục hồi từ một điểm trước sự cố.

### 5.5. Backup offline hoặc air-gapped

Offline/air-gapped backup giảm khả năng bị truy cập từ mạng production. Có thể là media tháo rời được lưu an toàn hoặc vault có control plane tách biệt và chỉ mở theo quy trình. Cần cân bằng giữa mức cô lập và khả năng khôi phục kịp thời; offline backup cũng cần kiểm kê, kiểm tra media, quản lý khóa và restore test.

## 6. Mã hóa backup khi lưu trữ và khi truyền

Mã hóa cần được áp dụng ở các giai đoạn phù hợp: dữ liệu đang truyền từ nguồn đến vault, dữ liệu đang lưu trên storage, dữ liệu được replicate và dữ liệu được đọc trong quá trình restore. Cần xác định nơi mã hóa diễn ra và ai kiểm soát khóa.

### 6.1. Encryption in transit

Kết nối giữa backup agent, backup server, vault, object storage, KMS và recovery environment cần được bảo vệ bằng giao thức mã hóa phù hợp như TLS. Cần xác minh:

- Endpoint và hostname được xác thực đúng.
- TLS version/cipher phù hợp chính sách tổ chức.
- Certificate chain và trust store hợp lệ.
- Với mTLS, cả hai phía xác minh danh tính và quyền.
- Không có đường truyền phụ hoặc giao thức fallback gửi dữ liệu rõ.
- Credential/token không bị ghi vào URL, log hoặc command history.

Nếu backup được gửi qua mạng riêng, vẫn cần đánh giá encryption in transit. Network isolation không thay thế mã hóa vì traffic có thể đi qua proxy, peering hoặc hạ tầng dùng chung.

### 6.2. Encryption at rest

Encryption at rest bảo vệ dữ liệu trên storage media hoặc tầng lưu trữ. Cần xác minh backup được mã hóa bằng cơ chế nào, phạm vi nào được bao phủ và key có tách biệt với dữ liệu không.

Các cách thường gặp:

- **Server-side encryption (SSE):** storage service mã hóa object/volume khi lưu và giải mã khi principal được phép đọc.
- **Client-side encryption:** backup client mã hóa trước khi gửi đến storage; storage nhận ciphertext.
- **Database/native backup encryption:** công cụ database mã hóa backup stream hoặc file backup.
- **Volume/snapshot encryption:** nền tảng mã hóa volume hoặc snapshot theo key policy.

Server-side encryption có thể giảm phức tạp cho client nhưng storage service vẫn tham gia giải mã khi đọc. Client-side encryption tạo thêm lớp tách biệt nhưng làm tăng trách nhiệm quản lý key, format, metadata và tương thích restore. Chọn phương án theo threat model và khả năng vận hành.

### 6.3. Encryption scope

Đừng chỉ kiểm tra file backup chính. Cần xem cả:

- Incremental/differential backup và transaction log.
- Snapshot, replica, archive và exported copy.
- Backup catalog, manifest, index và metadata có chứa dữ liệu nhạy cảm.
- Temporary file, staging area và local cache của backup agent.
- File restore tạm thời, dump và dữ liệu được giải nén.
- Bản sao hỗ trợ debug hoặc gửi cho nhà cung cấp.

Metadata cũng có thể tiết lộ tên khách hàng, cấu trúc hệ thống, vị trí database, account ID hoặc thời điểm hoạt động. Cần phân loại và giới hạn truy cập phù hợp.

## 7. Quản lý khóa mã hóa

Khóa mã hóa là một phần của khả năng phục hồi. Backup có thể còn nguyên vẹn nhưng không thể giải mã nếu key bị xóa, disable, mất quyền truy cập hoặc không còn metadata để tìm đúng key version.

### 7.1. KMS, HSM và key ownership

Key Management Service (KMS) hỗ trợ tạo, lưu, sử dụng và quản lý vòng đời khóa. Hardware Security Module (HSM) cung cấp môi trường phần cứng được bảo vệ để thực hiện thao tác mật mã. Cần xác định ai sở hữu key, ai quản lý policy, ai có quyền encrypt/decrypt và ai có quyền disable/delete.

Không nhất thiết mọi workload cần HSM riêng. Yêu cầu phụ thuộc độ nhạy cảm dữ liệu, chính sách, threat model, quy định và nền tảng. Quan trọng là khóa không bị lưu cùng backup theo cách khiến attacker đọc được cả hai khi một nơi bị xâm phạm.

### 7.2. Envelope encryption

Envelope encryption là mô hình phổ biến: dữ liệu được mã hóa bằng data encryption key (DEK); DEK được mã hóa tiếp bằng key encryption key (KEK) hoặc key trong KMS. Backup lưu ciphertext và encrypted DEK; khi restore, principal được phép yêu cầu KMS unwrap/decrypt DEK rồi giải mã dữ liệu.

```mermaid
flowchart TD
    P[Backup plaintext] --> D[Generate DEK]
    D --> E[Encrypt backup with DEK]
    D --> W[Wrap DEK with KEK / KMS]
    E --> S[(Backup ciphertext)]
    W --> M[(Encrypted DEK + metadata)]
    S --> R[Restore principal]
    M --> R
    R --> K[KMS authorization and unwrap]
    K --> DEK[DEK in protected memory]
    S --> DEC[Decrypt backup]
    DEK --> DEC
    DEC --> V[Integrity and content validation]
```

DEK cần được bảo vệ trong bộ nhớ và xóa khỏi vùng sử dụng khi hoàn tất theo khả năng runtime. Không ghi plaintext DEK hoặc key material vào log, file tạm không bảo vệ hay ticket. Metadata cần lưu key ID/version và thuật toán cần thiết để restore biết cách giải mã.

### 7.3. Key policy và separation of duties

Tách quyền:

- Tạo/rotate key.
- Thay đổi key policy hoặc grant.
- Sử dụng key để encrypt.
- Sử dụng key để decrypt.
- Disable key.
- Schedule/cancel deletion.
- Xem audit log.

Backup service có thể cần quyền encrypt hoặc generate data key nhưng không nhất thiết cần quyền decrypt mọi backup. Restore role có thể cần decrypt trong phạm vi vault, account, key và recovery workflow được phê duyệt. Key administrator không nên mặc nhiên có quyền đọc toàn bộ backup data.

### 7.4. Rotation và versioning

Key rotation thay đổi key material hoặc tạo key version mới theo chính sách. Cần hiểu semantics của nền tảng: một số KMS hỗ trợ rotation trong cùng key ID, một số hệ thống tạo key mới và cần re-encrypt dữ liệu hoặc cập nhật reference. Backup cũ có thể vẫn cần key version cũ để giải mã.

Trước khi rotate:

1. Liệt kê backup còn trong retention và key version đang bảo vệ chúng.
2. Xác minh restore path có thể truy cập key cũ và key mới.
3. Xác định cách rewrap DEK hoặc re-encrypt nếu cần.
4. Kiểm tra policy, principal và audit sau rotation.
5. Restore thử một bản backup được mã hóa trước và sau rotation.
6. Chỉ retire key cũ khi không còn backup cần nó hoặc đã hoàn tất re-encryption và có bằng chứng.

Không xóa key chỉ vì đã tạo key mới. Retention của backup và retention của key phải được liên kết trong inventory.

### 7.5. Disable, revoke và delete key

Disable key có thể làm gián đoạn restore ngay cả khi key chưa bị xóa. Schedule deletion có thể có thời gian chờ nhưng sau khi xóa, dữ liệu được mã hóa bằng key đó có thể không thể khôi phục. Các thao tác này cần phê duyệt độc lập, cảnh báo và kiểm tra backup dependency trước khi thực hiện.

### 7.6. Khả năng truy cập KMS trong thảm họa

KMS có thể nằm trong một account, region hoặc control plane khác với backup vault. Trong thảm họa, IAM, network hoặc KMS endpoint có thể không truy cập được. Cần xác minh:

- Key tồn tại và được hỗ trợ ở region cần restore.
- Restore identity có thể xác thực và được phép decrypt.
- Key policy/resource policy không phụ thuộc hoàn toàn vào production account đã bị cô lập.
- Có quy trình phục hồi quyền quản trị khi IAM chính lỗi.
- Có bản sao/replica key hoặc cơ chế multi-region theo thiết kế nếu yêu cầu.
- Các dependency của KMS (network, DNS, identity provider) nằm trong kế hoạch recovery.

Không xuất hoặc lưu bản plaintext key như cách dự phòng tùy tiện. Nếu tổ chức cần cơ chế escrow hoặc key recovery, phải được thiết kế, phê duyệt và bảo vệ bằng dual control, audit và quy trình thử.

## 8. Bảo vệ dữ liệu và khóa trong quá trình restore

Restore là lúc backup được giải mã và đưa vào môi trường có thể truy cập. Vì vậy, cần kiểm soát cả nguồn backup, danh tính restore, target, network, dữ liệu tạm và bước xác minh trước khi kết nối lại production.

### 8.1. Restore vào môi trường cô lập

Khi nghi ngờ ransomware, compromise hoặc dữ liệu bị sửa, không restore trực tiếp vào production đang bị xâm phạm. Hãy dùng recovery environment cô lập để:

- Kiểm tra nguồn, timestamp, version và chain backup.
- Xác minh checksum/signature/integrity metadata.
- Quét malware hoặc dấu hiệu compromise theo quy trình.
- Xác minh key reference và giải mã bằng restore identity.
- Chạy consistency check và reconciliation.
- Xác nhận dữ liệu phù hợp với điểm khôi phục.
- Chỉ kết nối lại production sau khi có phê duyệt.

### 8.2. Kiểm soát dữ liệu tạm

File giải mã, dump database, temporary volume và staging copy có thể chứa dữ liệu nhạy cảm ở dạng plaintext. Cần giới hạn quyền, mã hóa storage, đặt TTL, xóa an toàn theo nền tảng và ghi audit. Tránh lưu tạm trên laptop hoặc workspace dùng chung không được phê duyệt.

### 8.3. Restore identity

Restore identity nên tách khỏi backup writer và application runtime. Quyền đọc backup và decrypt chỉ được cấp trong scope cần thiết, theo ticket/approval và thời hạn. Restore target nên là môi trường đã được phê duyệt; không cấp quyền ghi rộng vào production trước khi dữ liệu được kiểm tra.

### 8.4. Kiểm tra tính toàn vẹn sau giải mã

Mã hóa bảo vệ tính bí mật nhưng không chứng minh nội dung đúng. Sau khi giải mã, cần kiểm tra checksum hoặc authenticated encryption tag, backup manifest, database consistency, row count/record range, application invariant và reconciliation theo yêu cầu. Với bản backup incremental, cần xác minh đầy đủ chuỗi phụ thuộc từ base/full đến log/segment cuối.

## 9. Quy trình thiết lập bảo vệ backup

### Bước 1: Phân loại dữ liệu và xác định yêu cầu

Ghi loại dữ liệu, criticality, sensitivity, RPO/RTO, retention, khu vực lưu trữ và yêu cầu pháp lý/hợp đồng. Xác định bản sao nào cần immutable, offline hoặc cross-account.

### Bước 2: Lập threat model và phạm vi

Liệt kê backup data, catalog, policy, identity, key, replication target và recovery environment. Xác định actor, đường tấn công và tác động nếu mỗi thành phần bị xâm phạm.

### Bước 3: Chọn kiến trúc tách biệt

Chọn vault/account/project/region, network path và control plane phù hợp. Xác minh sự cố hoặc credential production không thể tự xóa tất cả bản sao.

### Bước 4: Thiết kế identity và quyền

Tạo service identity cho backup, operator, restore, vault admin, key admin, auditor và break-glass. Cấp quyền theo thao tác và scope; tách write/delete, retention/key administration.

### Bước 5: Thiết lập immutability và retention

Chọn retention theo yêu cầu, cấu hình object/vault lock, versioning và delete protection. Kiểm tra principal có thể bypass hoặc thay đổi policy.

### Bước 6: Thiết lập encryption và key management

Bật encryption in transit/at rest, chọn SSE/client-side/native encryption phù hợp, thiết lập KMS/HSM policy, rotation, key version metadata và recovery access.

### Bước 7: Kiểm tra replication và bản sao độc lập

Xác minh destination có policy, identity và retention độc lập. Kiểm tra delete propagation, key dependency, cross-region/account access và trạng thái replication.

### Bước 8: Kiểm thử quyền và khả năng phục hồi

Thực hiện positive/negative permission test, thử xóa/sửa trong môi trường test, restore với restore identity, decrypt bằng key đúng và kiểm tra integrity. Không thử phá hủy trên dữ liệu production.

### Bước 9: Thiết lập giám sát và runbook

Theo dõi backup failure, policy change, delete attempt, key disable/delete, unusual read/download, replication lag và retention expiry. Xác định người nhận cảnh báo và escalation.

### Bước 10: Lưu bằng chứng và đưa vào ORR

Liên kết policy, identity matrix, encryption configuration, key lifecycle, immutable proof, audit event và restore test với tiêu chí nghiệm thu. Ghi rõ giới hạn hoặc ngoại lệ cần decision owner chấp nhận.

## 10. Bằng chứng cần có trong hồ sơ ORR

| Nhóm | Bằng chứng | Điều reviewer cần xác minh |
|---|---|---|
| Backup inventory | Danh sách dataset, backup type, location, owner, retention và key reference. | Phạm vi backup và trách nhiệm đã rõ. |
| Isolation | Account/project/vault topology, network boundary và replication design. | Backup có miền bảo vệ độc lập phù hợp. |
| IAM/RBAC | Role/policy, principal, resource scope và permission matrix. | Least privilege, separation of duties và không có quyền dư thừa nguy hiểm. |
| MFA / privileged access | MFA policy, JIT/PAM workflow, approval và break-glass record. | Thao tác nhạy cảm được kiểm soát. |
| Immutability | Retention lock/object lock/vault lock configuration và test. | Backup không thể bị sửa/xóa trước hạn bởi principal thông thường. |
| Encryption in transit | TLS configuration, endpoint verification và mTLS policy nếu có. | Backup traffic được bảo vệ và peer được xác thực. |
| Encryption at rest | Storage encryption policy, algorithm/provider và scope. | Các bản sao và metadata cần thiết được mã hóa. |
| Key management | KMS/HSM policy, key owner, rotation, version, deletion protection. | Khóa được bảo vệ và còn khả năng truy cập trong recovery. |
| Audit and alert | Audit logs, alert rule, routing test và retention. | Hành động nhạy cảm được phát hiện và truy vết. |
| Restore test | Restore record, key/decrypt result, integrity check và RPO/RTO. | Có thể phục hồi thực tế, không chỉ có backup job thành công. |
| Lifecycle | Retention/deletion policy, legal hold và cleanup procedure. | Dữ liệu được giữ/xóa đúng chính sách. |
| Runbook | Quy trình backup compromise, key issue, restore và escalation. | Người trực có thể xử lý theo các bước đã thử. |

Evidence cần có nguồn, thời điểm, account/region/vault, principal, phiên bản policy và reviewer. Không đính kèm backup plaintext, private key, access token hoặc password. Dùng metadata và kết quả kiểm thử đã che dữ liệu nhạy cảm.

### 10.1. Mẫu backup protection inventory

```yaml
backup_asset:
  id: BAK-ORD-001
  source: order-service-primary
  data_classification: confidential
  criticality: critical
  backup_type:
    - full
    - incremental
    - transaction_log
  destination:
    vault: commerce-recovery-vault
    account: isolated-backup-account
    region: recovery-region
  retention:
    policy: order-data-retention
    immutable: true
    immutable_days: 35
  encryption:
    in_transit: tls
    at_rest: customer_managed_kms_key
    key_reference: kms/order-backup-key/version-7
  identities:
    writer: order-backup-service
    restore: recovery-operator-role
    vault_admin: backup-vault-admin
    key_admin: security-key-admin
  recovery:
    rpo: "5 minutes"
    rto: "30 minutes"
  owner: commerce-data-owner
  last_restore_test: "2026-11-15"
```

Đây là metadata minh họa. Tên account, region, key reference, retention và RPO/RTO phải lấy từ thiết kế đã được phê duyệt. Không ghi secret value hoặc key material vào inventory.

### 10.2. Mẫu access review

| Principal | Scope | Quyền | Lý do | Owner | Rà soát gần nhất |
|---|---|---|---|---|---|
| `order-backup-service` | Order DB → Order Vault | Read source, write new backup | Tạo backup theo lịch | Data Platform | YYYY-MM-DD |
| `recovery-operator-role` | Order Vault → Recovery Project | List/read/restore, decrypt via approved key | Restore được phê duyệt | Recovery Lead | YYYY-MM-DD |
| `backup-vault-admin` | Recovery Vault | Manage retention theo approval | Quản trị vault | Backup Platform | YYYY-MM-DD |
| `security-key-admin` | Backup KMS key | Rotate/manage policy theo dual control | Quản lý key | Security | YYYY-MM-DD |
| `security-auditor` | Vault/KMS audit | Read-only | Kiểm tra tuân thủ | Security Assurance | YYYY-MM-DD |

Rà soát cần bao gồm group membership và policy kế thừa, không chỉ role gắn trực tiếp. Nếu một principal có quyền qua nhiều đường, quyền hiệu lực là tổng hợp của các policy và điều kiện liên quan.

## 11. Ví dụ xuyên suốt: bảo vệ backup của hệ thống đơn hàng

Giả sử Order Service lưu dữ liệu trong managed database, tạo full backup hằng ngày và transaction log liên tục để hỗ trợ point-in-time recovery. Bản backup được sao chép sang một vault trong account riêng và một region khác. Database chứa dữ liệu khách hàng và trạng thái giao dịch nên được phân loại confidential/critical theo chính sách nội bộ.

### 11.1. Identity design

- Backup service identity chỉ đọc database backup interface và ghi bản backup mới vào vault được chỉ định.
- Backup operator xem job status và log, có thể retry theo quy trình nhưng không xóa bản sao.
- Restore operator đọc backup và ghi vào recovery project; quyền decrypt được cấp theo ticket/approval.
- Vault administrator thay đổi retention policy theo dual control.
- Key administrator quản lý KMS key độc lập với backup operator.
- Security auditor chỉ đọc policy và audit event.

### 11.2. Encryption và key lifecycle

Backup traffic dùng TLS đến vault. Storage mã hóa at rest bằng KMS key riêng cho backup. Mỗi backup metadata lưu key ID/version cần thiết để giải mã. Rotation được thử bằng cách restore một bản backup cũ và một bản mới. Key cũ chỉ được retire sau khi không còn backup trong retention cần sử dụng key đó hoặc đã re-encrypt và xác minh đầy đủ.

### 11.3. Immutability và replication

Vault bật retention lock cho thời gian đã được owner phê duyệt. Backup identity không có quyền xóa object hoặc thay retention. Replication destination có policy riêng và không cho production identity xóa bản sao. Nhóm kiểm tra thao tác delete từ principal production trong môi trường thử nghiệm để chứng minh bị từ chối.

### 11.4. Restore exercise

Trong diễn tập, restore operator nhận approval, đọc bản backup được chọn, dùng KMS decrypt theo policy, restore vào recovery environment cô lập và chạy integrity/reconciliation. Nhóm đo RTO/RPO, kiểm tra dữ liệu và ghi audit event. Sau diễn tập, dữ liệu tạm được xử lý theo cleanup policy và quyền tạm thời được thu hồi.

## 12. Giám sát và cảnh báo bảo vệ backup

Backup protection cần có observability cho cả công việc định kỳ và thay đổi quyền/policy. Các tín hiệu nên theo dõi:

- Backup job thất bại, không chạy đúng lịch hoặc thời gian hoàn tất bất thường.
- Backup size giảm/tăng bất thường so với baseline.
- Object/snapshot bị xóa, overwrite hoặc retention bị thay đổi.
- Principal mới được cấp quyền đọc, decrypt, delete hoặc manage vault.
- Policy bucket/vault/key thay đổi ngoài change window.
- Key bị disable, schedule deletion hoặc policy bị sửa.
- Số lượng backup ngoài retention hoặc replication lag tăng.
- Unusual download/read volume hoặc truy cập từ network/location bất thường.
- Restore thất bại do key, permission, catalog hoặc integrity.
- Audit log ingestion bị gián đoạn hoặc retention sắp hết.

### 12.1. Cảnh báo phải đến được người có trách nhiệm

Alert cần có severity, tài sản, principal, thao tác, thời điểm, nguồn log và runbook. Cảnh báo xóa backup hoặc disable key cần được định tuyến đến security/on-call và backup owner. Kiểm tra alert routing bằng test event, không chỉ xác nhận rule đã tồn tại.

### 12.2. Bảo vệ audit log

Audit log về quyền, key và backup cần được lưu ở nơi có quyền truy cập độc lập, hạn chế sửa/xóa và retention phù hợp. Nếu attacker có thể xóa backup và audit log bằng cùng một principal, khả năng điều tra sẽ giảm mạnh. Cần ghi nhận cả thao tác thành công lẫn bị từ chối đối với hành động nhạy cảm.

## 13. Runbook khi nghi ngờ backup bị xâm phạm

Khi phát hiện hành động bất thường, ưu tiên bảo vệ các bản sao còn sạch và ngăn thao tác phá hoại tiếp diễn. Runbook cần được điều chỉnh theo nền tảng và thẩm quyền tổ chức.

### Bước 1: Xác nhận tín hiệu

Kiểm tra audit event, principal, source IP/workload, thời điểm, tài nguyên và hành động. Phân biệt backup job bình thường, thay đổi được phê duyệt và thao tác không mong muốn.

### Bước 2: Kích hoạt incident process

Thông báo security incident lead, backup owner và service owner theo escalation. Ghi lại incident ID, timeline và người ra quyết định.

### Bước 3: Cô lập danh tính bị nghi ngờ

Thu hồi/disable session hoặc credential theo quy trình; dừng backup agent hoặc pipeline bị xâm phạm khi cần. Tránh vô hiệu hóa nhầm identity phục hồi duy nhất mà chưa có phương án thay thế.

### Bước 4: Bảo vệ bản sao còn lại

Kiểm tra vault/replica khác, immutable period và account boundary. Hạn chế thao tác delete/retention change; yêu cầu approval bổ sung nếu cần. Không chạy replication hoặc cleanup mù quáng khi chưa hiểu delete propagation.

### Bước 5: Bảo vệ key

Kiểm tra key usage, policy, disable/delete event và principal có quyền decrypt. Nếu key bị nghi ngờ lộ, phối hợp security để đánh giá rotation/re-encryption; không xóa key cũ trước khi có kế hoạch giữ khả năng giải mã backup hiện có.

### Bước 6: Xác định bản backup đáng tin cậy

Chọn điểm khôi phục trước thời điểm compromise dựa trên backup catalog, audit, integrity metadata và điều tra. Không chỉ chọn bản mới nhất nếu có khả năng nó đã bị mã hóa hoặc sửa đổi.

### Bước 7: Restore trong môi trường cô lập

Dùng restore identity được phê duyệt, decrypt theo key policy, kiểm tra malware/integrity/consistency và đối soát dữ liệu trước khi đưa vào production.

### Bước 8: Hậu kiểm và khôi phục kiểm soát

Thu hồi quyền tạm, rotate credential bị ảnh hưởng, rà soát policy, lưu audit/evidence và thực hiện post-incident review. Xác minh lại lịch backup, immutability, key access và alert routing.

## 14. Điều kiện nghiệm thu cho bảo vệ backup

| ID | Điều kiện nghiệm thu | Bằng chứng |
|---|---|---|
| BAK-ISO-01 | Backup có miền lưu trữ/identity đủ độc lập để credential production không thể phá hủy mọi bản sao. | Account/vault topology, access test và replication policy. |
| BAK-IAM-02 | Backup writer chỉ có quyền đọc nguồn và ghi bản sao theo scope; không có quyền xóa/retention/key admin ngoài nhu cầu. | Effective permission review và negative test. |
| BAK-REST-03 | Restore identity có thể đọc/decrypt đúng backup và chỉ ghi vào recovery target được phép. | Restore exercise, IAM policy và audit event. |
| BAK-MFA-04 | Thao tác admin/delete/key/retention nhạy cảm có MFA hoặc privileged access/approval phù hợp. | MFA/PAM configuration và approval record. |
| BAK-IMM-05 | Bản sao critical được bảo vệ bằng immutability/retention lock theo thời gian đã duyệt. | Vault/object lock configuration và thử delete bị từ chối. |
| BAK-ENC-06 | Backup được mã hóa khi truyền và khi lưu theo chính sách; phạm vi bao gồm bản sao cần thiết. | TLS check, storage encryption configuration và inventory. |
| BAK-KEY-07 | Key có owner, policy, version, rotation và deletion protection; restore path truy cập được key. | KMS/HSM policy, audit và restore test qua key lifecycle. |
| BAK-AUD-08 | Thay đổi policy, quyền, key và thao tác đọc/xóa backup được ghi nhận và cảnh báo. | Audit log, alert rule và routing test. |
| BAK-RET-09 | Retention, lifecycle và deletion phù hợp yêu cầu; không xóa sớm và có kiểm soát khi hết hạn. | Retention policy, approval và lifecycle evidence. |
| BAK-REC-10 | Restore được thực hiện trong môi trường kiểm soát, giải mã và xác minh integrity theo RPO/RTO. | Restore record, decrypt result, checksum/consistency và reconciliation. |
| BAK-IR-11 | Có runbook xử lý credential compromise, backup deletion và key issue. | Runbook đã review/diễn tập và incident exercise record. |

Ngưỡng retention, RPO/RTO, thời gian immutable và cơ chế mã hóa phải dựa trên yêu cầu dịch vụ, chính sách và nền tảng. Không lấy ví dụ trong bài làm cấu hình mặc định. Tiêu chí chỉ đạt khi bằng chứng áp dụng đúng account, region, vault, identity và key được dùng cho production.

## 15. Những lỗi thường gặp

**Dùng cùng credential cho production và backup.** Nếu credential bị xâm phạm, attacker có thể tác động cả nguồn lẫn bản sao. Tách identity, scope và miền quản trị.

**Backup agent có quyền xóa backup cũ.** Quyền ghi không cần đi kèm quyền xóa. Dùng append-only scope và retention control.

**Mã hóa nhưng key không có kế hoạch phục hồi.** Dữ liệu còn ciphertext nhưng không thể decrypt. Quản lý key lifecycle cùng backup retention và thử restore.

**Rotate key rồi xóa key cũ ngay.** Backup cũ có thể còn phụ thuộc key version cũ. Kiểm tra inventory và restore trước khi retire.

**Bật replication rồi coi đó là backup độc lập.** Delete hoặc ransomware có thể lan sang đích. Kiểm tra delete propagation, identity và immutable retention.

**Có object versioning nghĩa là bất biến.** Principal có thể xóa version hoặc lifecycle có thể dọn dữ liệu. Kiểm tra retention lock và quyền xóa version.

**Chỉ mã hóa backup chính.** Log, catalog, staging file và bản sao có thể chứa dữ liệu nhạy cảm. Xác định encryption scope đầy đủ.

**Restore test chỉ kiểm tra job hoàn tất.** Cần chứng minh decrypt, integrity, consistency và ứng dụng dùng được dữ liệu sau restore.

**Admin có thể tự thay đổi policy và phê duyệt thao tác.** Thiếu separation of duties. Áp dụng dual control cho hành động phá hủy hoặc làm mất khả năng phục hồi.

**Audit log nằm cùng miền quyền với backup.** Attacker có thể xóa dấu vết. Lưu audit ở miền độc lập và kiểm tra khả năng truy cập.

**Break-glass không được thử.** Khi IAM chính lỗi, quyền khẩn cấp có thể không dùng được hoặc credential đã hết hạn. Kiểm tra theo lịch và hậu kiểm.

## 16. Checklist thực hành trước ORR

- [ ] Đã phân loại dữ liệu backup và xác định RPO/RTO, retention, sensitivity.
- [ ] Đã kiểm kê backup data, snapshot, log, catalog, policy, key và replication target.
- [ ] Backup vault/account có mức tách biệt phù hợp với production.
- [ ] Backup service identity tách khỏi application runtime và chỉ có quyền cần thiết.
- [ ] Quyền create/write, read/restore, delete, retention admin và key admin được phân tách.
- [ ] Người quản trị dùng MFA/PAM/JIT và dual control cho thao tác nhạy cảm.
- [ ] Break-glass access có owner, approval, expiry, audit và được kiểm tra.
- [ ] Backup critical có immutability/retention lock và test chống xóa/sửa.
- [ ] Replication không làm lan truyền xóa/ghi đè ngoài ý muốn; destination có policy độc lập.
- [ ] Backup traffic được bảo vệ bằng TLS và xác minh peer đúng.
- [ ] Backup, snapshot, log, catalog và dữ liệu tạm được mã hóa theo phạm vi yêu cầu.
- [ ] Key có owner, policy, version, rotation và deletion protection rõ ràng.
- [ ] Restore identity có thể decrypt backup trong recovery environment.
- [ ] Đã thử restore backup cũ và mới qua key rotation.
- [ ] Audit log ghi nhận và cảnh báo thao tác đọc, xóa, policy change và key change.
- [ ] Runbook xử lý credential compromise, ransomware, backup deletion và key loss đã được review/diễn tập.
- [ ] Restore exercise xác minh integrity/consistency và đạt mục tiêu RPO/RTO.
- [ ] Evidence có nguồn, timestamp, account/region/vault, principal, key version và reviewer.
- [ ] Finding/exception có owner, thời hạn, biện pháp giảm thiểu và người có thẩm quyền chấp nhận.

Backup chỉ thực sự sẵn sàng cho phục hồi khi dữ liệu được cô lập và bảo vệ khỏi sửa/xóa trái phép, quyền được phân tách theo nhiệm vụ, mã hóa được áp dụng đúng phạm vi, khóa còn khả năng truy cập trong thảm họa và quy trình restore đã được kiểm chứng. Các kiểm soát này cần được giám sát liên tục và rà soát khi thay đổi identity, vault, retention, key hoặc kiến trúc phục hồi để bản sao lưu vẫn đáng tin cậy khi production gặp sự cố.
