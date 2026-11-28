# Encryption at rest (mã hóa dữ liệu lưu trữ)

## Mục tiêu học tập

Sau bài học này, bạn có thể:

- Giải thích encryption at rest và xác định dữ liệu nào cần được bảo vệ khi lưu trữ.
- Phân biệt mã hóa ổ đĩa, mã hóa ở tầng lưu trữ, mã hóa database, mã hóa trường và mã hóa backup.
- Thiết kế mô hình data encryption key (DEK), key encryption key (KEK) và envelope encryption.
- Quản lý khóa qua các giai đoạn tạo, lưu, cấp quyền, sử dụng, rotation, thu hồi và hủy.
- Đánh giá vai trò của KMS, HSM, quyền truy cập, audit và phân tách trách nhiệm.
- Kiểm thử khả năng khôi phục, xử lý sự cố khóa và xác minh phạm vi bảo vệ dữ liệu.

## 1. Encryption at rest là gì?

Encryption at rest (mã hóa dữ liệu lưu trữ) là việc biến dữ liệu đang được lưu trên thiết bị hoặc dịch vụ lưu trữ thành dạng không thể đọc được nếu không có khóa giải mã phù hợp. Mục tiêu là giảm khả năng kẻ tấn công đọc dữ liệu khi lấy được bản sao ổ đĩa, snapshot, backup, object, file hoặc thiết bị lưu trữ.

Dữ liệu lưu trữ xuất hiện ở nhiều nơi:

- Ổ đĩa hệ điều hành, volume máy chủ, container volume và thiết bị di động.
- Database, data warehouse, cache, search index và message broker có lưu trữ bền vững.
- Object storage, file share, archive, snapshot và bản sao dự phòng.
- Log, telemetry, crash dump, export, báo cáo và file tạm.
- Secret store, cấu hình, bản sao database và dữ liệu staging.
- Artifact, package, image layer và dữ liệu lưu trong hệ thống CI/CD.

Mã hóa at rest bảo vệ dữ liệu khi nó nằm trên phương tiện lưu trữ hoặc bản sao bị lấy ra khỏi môi trường truy cập bình thường. Khi ứng dụng đọc dữ liệu, dữ liệu thường được giải mã để xử lý. Vì vậy, mã hóa at rest không tự ngăn người dùng hoặc dịch vụ có quyền hợp lệ đọc dữ liệu, không thay thế phân quyền và không bảo vệ đầy đủ trước workload đã bị chiếm quyền trong lúc dữ liệu đang được sử dụng.

Trong module SECURITY_SECURITY_DESIGN_ATTACK_SURFACE, cần xem vị trí lưu trữ và bản sao dữ liệu là tài sản trong attack surface. Một database được mã hóa vẫn có thể bị lộ qua export, backup, log hoặc snapshot không cùng chính sách. Phân tích phải theo dữ liệu từ nguồn tạo, nơi lưu, bản sao, người truy cập và quy trình khôi phục.

## 2. Mục tiêu bảo vệ và giới hạn

Mã hóa at rest có thể giảm các rủi ro như:

- Kẻ tấn công lấy được ổ đĩa, thiết bị, snapshot hoặc backup nhưng không có khóa.
- Nhân sự hoặc nhà cung cấp truy cập trực tiếp phương tiện lưu trữ ngoài phạm vi ứng dụng.
- Bản sao dữ liệu bị đặt nhầm vị trí hoặc chia sẻ ngoài dự kiến.
- Thiết bị bị mất, thanh lý hoặc tái sử dụng mà dữ liệu chưa được xóa an toàn.
- File tạm, export hoặc archive bị sao chép khỏi vùng lưu trữ chính.

Mã hóa at rest không tự giải quyết các trường hợp sau:

- Ứng dụng hoặc tài khoản được phép đọc dữ liệu bị xâm nhập.
- Kẻ tấn công lấy được cả dữ liệu đã mã hóa và khóa hoặc quyền gọi KMS.
- Dữ liệu bị lộ qua API, màn hình, log, cache đã giải mã hoặc bản export không được mã hóa.
- Người có quyền hợp lệ sử dụng dữ liệu sai mục đích.
- Dữ liệu bị sửa đổi nếu cơ chế mã hóa không cung cấp xác thực toàn vẹn hoặc ứng dụng không kiểm tra tính toàn vẹn.
- Khóa bị mất khiến dữ liệu không thể khôi phục.

Do đó, encryption at rest cần kết hợp với phân loại dữ liệu, kiểm soát truy cập, quản lý khóa, audit, backup, bảo vệ runtime và quy trình xóa dữ liệu.

## 3. Xác định phạm vi dữ liệu cần mã hóa

Trước khi chọn công nghệ, lập bản đồ dữ liệu và bản sao:

1. Xác định loại dữ liệu và mức nhạy cảm: công khai, nội bộ, cá nhân, tài chính, bí mật kinh doanh, thông tin xác thực hoặc dữ liệu được quản lý theo hợp đồng.
2. Xác định nơi dữ liệu được tạo, xử lý, lưu và truyền giữa các dịch vụ.
3. Liệt kê bản sao: replica, cache, snapshot, backup, export, archive, log, search index và file tạm.
4. Xác định ai có thể truy cập dữ liệu, ai có thể truy cập khóa và các hệ thống trung gian có thể giải mã.
5. Xác định thời gian lưu, vùng địa lý, yêu cầu khôi phục và thời hạn xóa.
6. Ghi nhận trách nhiệm giữa đội ứng dụng, nền tảng, cloud provider, DBA và đội quản lý khóa.

### Ma trận phạm vi mã hóa

| Loại dữ liệu/lưu trữ | Câu hỏi cần xác minh | Kiểm soát thường dùng |
|---|---|---|
| Disk/volume | Toàn bộ volume có được mã hóa và khóa được bảo vệ không? | Full-disk hoặc volume encryption. |
| Database | Data file, transaction log, temp file, replica và snapshot có được bảo vệ không? | TDE, mã hóa storage hoặc mã hóa trường. |
| Object/file storage | Object, version, multipart upload và bản sao có cùng chính sách không? | Server-side encryption hoặc client-side encryption. |
| Backup/archive | Backup có được mã hóa độc lập và khóa có thể khôi phục không? | Backup encryption, key escrow có kiểm soát và immutable backup. |
| Log/telemetry | Log có chứa token, dữ liệu cá nhân hoặc nội dung nhạy cảm không? | Giảm dữ liệu, mã hóa storage, quyền truy cập và retention. |
| Cache/search index | Bản sao đã giải mã có tồn tại trong cache hoặc index không? | Storage encryption, field minimization và TTL. |
| File tạm/export | File được tạo ở đâu, tồn tại bao lâu và bị xóa thế nào? | Encrypted temporary storage, access control và secure deletion phù hợp. |
| Secret/configuration | Secret có được lưu plaintext trong file, repo hoặc state không? | Secret manager, envelope encryption và audit. |

Không mặc định rằng “database đã bật encryption” nghĩa là mọi bản sao đều được bảo vệ. Cần đọc phạm vi tính năng cụ thể của nền tảng và xác minh snapshot, export, replica, log cùng backup.

## 4. Các lớp mã hóa at rest

### 4.1 Mã hóa ổ đĩa và volume

Mã hóa ở lớp block device bảo vệ dữ liệu trên volume hoặc thiết bị lưu trữ. Hệ điều hành hoặc nền tảng quản lý việc giải mã khi volume được gắn và sử dụng. Cách này hữu ích cho ổ đĩa máy chủ, laptop, VM và volume cloud.

Ưu điểm là ít yêu cầu thay đổi ứng dụng và có thể bao phủ nhiều file cùng lúc. Tuy nhiên, dữ liệu đã giải mã vẫn có thể được đọc bởi process hoặc principal có quyền trên máy. Mã hóa volume cũng không nhất thiết bao phủ export, log gửi sang hệ thống khác hoặc bản sao được tạo ở tầng ứng dụng.

### 4.2 Mã hóa ở tầng lưu trữ hoặc dịch vụ

Object storage, file service, managed database và cloud platform thường cung cấp server-side encryption. Nhà cung cấp mã hóa dữ liệu trước khi ghi xuống storage và quản lý một phần vòng đời khóa theo lựa chọn cấu hình.

Ưu điểm là triển khai rộng, dễ tích hợp và có thể tự động áp dụng cho object mới. Cần xác minh default encryption, hành vi với object cũ, replication, cross-region copy, versioning, snapshot và export. Tên tính năng giống nhau giữa các nhà cung cấp không bảo đảm phạm vi giống nhau.

### 4.3 Mã hóa database

Transparent Data Encryption (TDE) hoặc tính năng tương đương mã hóa data file, transaction log và một số thành phần lưu trữ của database. Ứng dụng thường không phải thay đổi query. Cần kiểm tra rõ temp file, dump, backup, replica, log, cache và các bản export có nằm trong phạm vi hay không.

TDE không ngăn người dùng có quyền SQL đọc dữ liệu qua query hợp lệ. Nếu yêu cầu giảm khả năng DBA hoặc quản trị nền tảng đọc một số trường nhạy cảm, có thể cần mã hóa ở tầng ứng dụng hoặc mã hóa trường với khóa được tách khỏi database.

### 4.4 Mã hóa ở tầng ứng dụng hoặc trường dữ liệu

Ứng dụng mã hóa một số trường trước khi ghi database hoặc storage. Cách này có thể giới hạn khả năng đọc dữ liệu của người chỉ có quyền truy cập storage. Đổi lại, ứng dụng phải quản lý khóa, nonce/IV, version, rotation, tìm kiếm và xử lý dữ liệu đã mã hóa.

Mã hóa trường có thể ảnh hưởng tới sort, filter, index, join và analytics. Nếu cần tìm kiếm, phải thiết kế riêng cách xử lý; không tự tạo cơ chế deterministic encryption hoặc searchable encryption nếu chưa đánh giá rò rỉ mẫu và khả năng suy luận.

### 4.5 Mã hóa backup và archive

Backup thường có phạm vi dữ liệu rộng, tồn tại lâu và được sao chép qua nhiều môi trường. Cần mã hóa backup ngay khi tạo, bảo vệ khóa tách biệt, giới hạn quyền restore và kiểm tra khả năng khôi phục. Snapshot hoặc archive được chia sẻ cho đội khác cần giữ policy và metadata về nguồn gốc, thời hạn cùng mức nhạy cảm.

## 5. Mô hình khóa: DEK và KEK

Mã hóa an toàn phụ thuộc vào quản lý khóa. Một mô hình phổ biến là:

- **Data Encryption Key (DEK):** khóa dùng trực tiếp để mã hóa dữ liệu hoặc một đơn vị dữ liệu.
- **Key Encryption Key (KEK):** khóa dùng để mã hóa/bọc DEK. KEK thường được quản lý trong KMS hoặc HSM.
- **Ciphertext:** dữ liệu đã mã hóa.
- **Wrapped DEK:** DEK được mã hóa bằng KEK để có thể lưu cùng metadata hoặc dữ liệu.

Mô hình envelope encryption hoạt động như sau:

1. Ứng dụng hoặc dịch vụ yêu cầu KMS tạo DEK hoặc cung cấp một DEK phù hợp.
2. Dùng DEK để mã hóa dữ liệu bằng thuật toán được phê duyệt.
3. Dùng KEK trong KMS để bọc DEK.
4. Lưu ciphertext, wrapped DEK, key identifier, algorithm/version và metadata cần thiết.
5. Khi đọc, principal được phép yêu cầu KMS mở wrapped DEK; dùng DEK để giải mã dữ liệu.
6. Xóa DEK khỏi bộ nhớ khi không còn cần; tránh ghi DEK plaintext vào log, file tạm hoặc crash dump.

```mermaid
flowchart LR
    A[Plaintext data] --> B[DEK]
    B --> C[Encrypt data]
    A --> C
    C --> D[Ciphertext]
    B --> E[KEK trong KMS/HSM]
    E --> F[Wrapped DEK]
    D --> G[(Storage)]
    F --> G
    G --> H[Authorized reader]
    H --> I[KMS unwrap DEK]
    I --> J[Decrypt trong ứng dụng]
    G --> J
```

Envelope encryption giúp tách khóa dữ liệu khỏi khóa gốc. Có thể tạo DEK riêng theo object, tenant, database hoặc nhóm dữ liệu để giới hạn phạm vi ảnh hưởng. Cách chia khóa cần cân bằng giữa cô lập, chi phí vận hành, hiệu năng và số lượng khóa cần quản lý.

### Thuộc tính cần lưu cùng ciphertext

Lưu metadata đủ để giải mã và kiểm tra đúng ngữ cảnh:

- Key ID hoặc key version, không lưu KEK plaintext.
- Thuật toán và phiên bản định dạng mã hóa.
- Nonce/IV và authentication tag theo yêu cầu thuật toán.
- Wrapped DEK và encryption context nếu KMS hỗ trợ.
- Định danh tenant, object hoặc mục đích sử dụng cần thiết để ràng buộc ngữ cảnh.
- Version của schema hoặc format để hỗ trợ migration.

Metadata không được dùng để tiết lộ bí mật. Khi dùng AEAD, các trường cần ràng buộc nhưng không cần mã hóa có thể được đưa vào Additional Authenticated Data (AAD) theo thiết kế thư viện và giao thức.

## 6. Chọn thuật toán và chế độ mã hóa

Ưu tiên thuật toán hiện đại, thư viện được duy trì và chế độ mã hóa phù hợp với loại dữ liệu. Với mã hóa dữ liệu ứng dụng, authenticated encryption như AES-GCM hoặc ChaCha20-Poly1305 thường được dùng khi thư viện và nền tảng hỗ trợ đúng cách. Chế độ này cung cấp cả tính bí mật và xác thực toàn vẹn cho ciphertext.

Với mã hóa block device, nền tảng có thể sử dụng chế độ được thiết kế cho sector hoặc block storage, chẳng hạn XTS. Cần hiểu XTS bảo vệ tính bí mật của block nhưng không tự cung cấp xác thực toàn vẹn cho dữ liệu; không dùng nó thay cho AEAD ở tầng ứng dụng.

Các nguyên tắc thực hành:

- Không tự thiết kế thuật toán, chế độ mã hóa hoặc protocol crypto.
- Không dùng ECB cho dữ liệu có cấu trúc lặp.
- Với AEAD, bảo đảm nonce/IV không bị tái sử dụng dưới cùng một khóa theo yêu cầu thuật toán.
- Dùng thư viện crypto có API an toàn, xử lý lỗi và quản lý nonce rõ ràng.
- Không hardcode khóa hoặc đặt khóa cùng nơi với ciphertext nếu cần tách quyền.
- Xác minh tính toàn vẹn khi giải mã; từ chối dữ liệu có authentication tag không hợp lệ.
- Chọn kích thước khóa và thuật toán theo baseline tổ chức, nền tảng và yêu cầu pháp lý hiện hành.
- Đánh giá hiệu năng, khả năng tương thích và kế hoạch thay đổi thuật toán trong vòng đời dữ liệu.

Không nên tự đặt thuật toán hoặc kích thước khóa trong tài liệu triển khai nếu chưa xác định tiêu chuẩn và nền tảng cụ thể. Sử dụng cấu hình được phê duyệt và tài liệu chính thức của thư viện/KMS đang vận hành.

## 7. KMS, HSM và phân tách trách nhiệm

Key Management Service (KMS) cung cấp API tạo, lưu, bọc, mở khóa, rotation và audit. Hardware Security Module (HSM) bảo vệ thao tác khóa trong phần cứng được thiết kế chuyên dụng. Tùy nền tảng, KMS có thể sử dụng HSM phía sau hoặc cung cấp nhiều mức bảo vệ.

Khi thiết kế KMS/HSM, cần xác định:

- Ai có thể tạo, import, disable, enable, rotate, schedule deletion hoặc sử dụng khóa.
- Principal nào được phép encrypt/decrypt hoặc wrap/unwrap; giới hạn theo key, resource, tenant và encryption context.
- Ứng dụng nào được gọi KMS và trong điều kiện nào.
- Quản trị khóa có tách khỏi quản trị dữ liệu và quản trị ứng dụng không.
- Audit event được gửi tới đâu, ai có thể xóa log và retention bao lâu.
- Quy trình break-glass, phê duyệt hai người và khôi phục khi KMS hoặc region gặp sự cố.
- Khóa có được sao lưu, replicate hoặc escrow theo chính sách không.

### Nguyên tắc phân tách trách nhiệm

Người quản trị storage không nhất thiết cần quyền giải mã. Người vận hành ứng dụng có thể cần quyền dùng một khóa cụ thể nhưng không cần quyền quản trị hoặc xóa khóa. Người quản trị KMS không nên mặc nhiên có quyền đọc dữ liệu ứng dụng. Tách vai trò giúp giảm nguy cơ một tài khoản bị chiếm có thể vừa lấy ciphertext vừa lấy quyền giải mã.

Encryption context hoặc policy condition có thể ràng buộc việc dùng khóa với account, tenant, workload hoặc loại tài nguyên. Cần xác minh KMS thực sự kiểm tra điều kiện đó và ứng dụng không thể tự đặt context tùy ý để vượt policy.

## 8. Vòng đời khóa

Khóa phải được quản lý từ lúc tạo đến khi hủy:

1. **Tạo:** dùng KMS/HSM hoặc nguồn entropy được phê duyệt; gán owner, mục đích, scope và metadata.
2. **Phân phối:** chỉ cấp khóa hoặc quyền sử dụng qua kênh và principal được xác thực; không gửi khóa qua email, chat hoặc log.
3. **Lưu trữ:** giữ KEK trong KMS/HSM; bảo vệ DEK plaintext trong bộ nhớ trong thời gian ngắn nhất có thể.
4. **Sử dụng:** giới hạn encrypt/decrypt theo workload, dữ liệu, môi trường và mục đích.
5. **Giám sát:** audit thao tác, cảnh báo usage bất thường và rà soát quyền định kỳ.
6. **Rotation:** tạo phiên bản khóa mới, chuyển dữ liệu hoặc bọc lại DEK theo kế hoạch.
7. **Thu hồi/disable:** ngăn sử dụng khóa khi có dấu hiệu lộ lọt hoặc khi principal không còn cần.
8. **Hủy:** chỉ xóa khóa khi đã xác nhận hết nhu cầu giải mã, retention và legal hold; hiểu rõ thời gian chờ xóa của KMS.

### Rotation khác re-encryption

Nếu KEK được rotate, có thể re-wrap các DEK bằng KEK mới mà không cần mã hóa lại toàn bộ dữ liệu, tùy mô hình envelope encryption và KMS. Nếu DEK bị rotate, dữ liệu được mã hóa bằng DEK cũ cần được giải mã và mã hóa lại hoặc chuyển đổi theo thiết kế. Việc rotate key không tự động bảo đảm mọi ciphertext cũ đã dùng khóa mới.

Lưu key version và metadata đủ để đọc dữ liệu cũ trong thời gian retention. Không xóa khóa cũ trước khi xác nhận dữ liệu, backup, archive và replica đã được chuyển đổi hoặc đã hết hạn lưu.

## 9. Backup, snapshot, replica và khôi phục

Backup là một phần của phạm vi encryption at rest. Một chiến lược đầy đủ cần trả lời:

- Backup được mã hóa bằng khóa nào và khóa nằm ở account hoặc hệ thống nào?
- Quyền tạo, đọc, tải xuống, chia sẻ và restore backup thuộc principal nào?
- Snapshot tự động, cross-region copy và export có kế thừa encryption policy không?
- Khóa có sẵn khi cần restore ở region hoặc account DR không?
- Khóa backup có phụ thuộc cùng một account bị xâm nhập với hệ thống production không?
- Có thể khôi phục trong khi KMS chính không khả dụng không?
- Có kiểm tra định kỳ việc restore và xác minh tính toàn vẹn không?

Tách quyền backup và quyền xóa backup; dùng immutable hoặc retention lock khi phù hợp. Tách khóa hoặc account phục hồi khỏi đường quản trị production để giảm khả năng kẻ tấn công xóa cả dữ liệu và khả năng khôi phục.

Một backup được mã hóa nhưng không thể truy cập khóa khi khôi phục là backup không đáp ứng mục tiêu phục hồi. Kiểm thử restore phải xác minh cả quyền KMS, key version, encryption context, định dạng dữ liệu và ứng dụng có thể đọc dữ liệu sau giải mã.

## 10. Mã hóa theo loại lưu trữ

### 10.1 Cloud object storage

- Bật default encryption và kiểm tra object cũ đã tồn tại trước khi bật policy.
- Chọn provider-managed key hoặc customer-managed key theo yêu cầu kiểm soát và audit.
- Giới hạn quyền đọc object, quyền sử dụng khóa và quyền thay đổi bucket policy.
- Xác minh replication, versioning, inventory report, access log và export có cùng mức bảo vệ.
- Dùng bucket policy hoặc organization policy để từ chối upload không đáp ứng yêu cầu khi nền tảng hỗ trợ.
- Kiểm tra quyền public access và chia sẻ cross-account độc lập với encryption.

### 10.2 Database và data warehouse

- Xác minh data file, transaction log, temp storage, replica, snapshot và backup.
- Tách role ứng dụng, DBA, backup operator và key administrator.
- Dùng field-level encryption cho trường có yêu cầu bảo vệ cao hơn TDE, khi phù hợp với truy vấn và hiệu năng.
- Giới hạn quyền export, dump và tạo snapshot; audit các thao tác này.
- Không đưa plaintext nhạy cảm vào query log, slow log, error report hoặc telemetry.
- Kiểm thử rotation và restore trên bản sao trước khi áp dụng production.

### 10.3 File system, disk và container volume

- Bật encryption cho volume và thiết bị có dữ liệu nhạy cảm.
- Kiểm tra ephemeral disk, swap, hibernation file, crash dump và file tạm.
- Bảo vệ key unlock và boot process; tránh lưu credential giải mã cạnh volume.
- Dùng volume encryption cho persistent volume và xác minh snapshot/clone.
- Không giả định container image hoặc writable layer được bảo vệ giống volume; kiểm tra registry, node storage và runtime cache.
- Khi thanh lý hoặc tái sử dụng thiết bị, áp dụng quy trình cryptographic erase hoặc secure sanitization phù hợp.

### 10.4 Log, cache và export

- Giảm hoặc loại bỏ dữ liệu nhạy cảm khỏi log trước khi lưu.
- Mã hóa log storage và giới hạn quyền truy vấn/tải xuống.
- Đặt TTL, access control và encryption cho cache có dữ liệu nhạy cảm.
- Tạo export trong vùng tạm có mã hóa, giới hạn người nhận và tự động hết hạn.
- Theo dõi bản sao dữ liệu được tạo bởi BI, analytics, support và troubleshooting.

## 11. Provider-managed, customer-managed và client-side encryption

| Mô hình | Ai quản lý khóa chính | Đặc điểm | Cần lưu ý |
|---|---|---|---|
| Provider-managed key | Nhà cung cấp dịch vụ | Dễ triển khai, thường có mã hóa mặc định và ít vận hành khóa. | Khả năng kiểm soát, audit và policy có thể hạn chế theo dịch vụ. |
| Customer-managed key (CMK/CMEK) | Khách hàng quản lý policy và vòng đời trong KMS; nhà cung cấp vận hành hạ tầng KMS. | Kiểm soát quyền dùng khóa, rotation, disable và audit tốt hơn. | Sai policy hoặc xóa khóa có thể làm gián đoạn toàn bộ dữ liệu phụ thuộc. |
| Bring your own key (BYOK) | Khách hàng tạo hoặc nhập key material theo cơ chế dịch vụ hỗ trợ. | Cho phép kiểm soát nguồn tạo khóa hoặc yêu cầu riêng. | Cần bảo vệ quy trình import, backup, rotation và tương thích. |
| Hold your own key (HYOK) | Khách hàng giữ khóa trong hệ thống riêng và chỉ cấp quyền giải mã theo thiết kế. | Có thể giảm phụ thuộc vào KMS của nhà cung cấp. | Tăng độ phức tạp, độ trễ, khả năng sẵn sàng và trách nhiệm vận hành. |
| Client-side encryption | Ứng dụng phía client mã hóa trước khi gửi tới dịch vụ. | Nhà cung cấp storage có thể chỉ thấy ciphertext. | Khó tìm kiếm, chia sẻ, khôi phục và quản lý khóa trên nhiều thiết bị. |

Không có mô hình nào luôn tốt nhất. Chọn dựa trên phân loại dữ liệu, threat model, yêu cầu kiểm soát, khả năng vận hành, khôi phục và trách nhiệm của từng bên.

## 12. Ví dụ thực tế: mã hóa object storage bằng envelope encryption

Một ứng dụng lưu hồ sơ khách hàng trong object storage. Yêu cầu là chỉ workload thuộc dịch vụ hồ sơ được giải mã; quản trị storage có thể quản lý object nhưng không mặc nhiên có quyền đọc plaintext.

Luồng thiết kế:

1. Workload identity của dịch vụ hồ sơ được xác thực và chỉ có quyền gọi encrypt/decrypt trên một key trong KMS.
2. Ứng dụng yêu cầu DEK; KMS trả DEK plaintext dùng trong bộ nhớ và wrapped DEK.
3. Ứng dụng mã hóa nội dung hồ sơ bằng AEAD, dùng metadata phù hợp làm AAD.
4. Ứng dụng lưu ciphertext, nonce, tag, wrapped DEK, key ID/version và object metadata.
5. Khi đọc, ứng dụng kiểm tra quyền người dùng trên hồ sơ trước khi yêu cầu KMS unwrap DEK.
6. Ứng dụng xác minh authentication tag và giải mã; nếu tag sai, từ chối dữ liệu và ghi audit event.
7. Khi rotate KEK, re-wrap DEK theo quy trình; khi rotate DEK, chuyển đổi ciphertext có kiểm soát.

```mermaid
sequenceDiagram
    participant App as Hồ sơ service
    participant KMS
    participant Store as Object storage
    App->>KMS: Tạo DEK / yêu cầu bọc DEK
    KMS-->>App: DEK plaintext + wrapped DEK
    App->>App: AEAD encrypt dữ liệu
    App->>Store: Ciphertext + wrapped DEK + metadata
    Store-->>App: Ciphertext + wrapped DEK
    App->>KMS: Unwrap DEK (principal được phép)
    KMS-->>App: DEK plaintext
    App->>App: Xác thực tag và decrypt
```

Ví dụ này vẫn cần kiểm tra phân quyền ở ứng dụng. Nếu người dùng có quyền đọc hồ sơ thông qua API, ứng dụng sẽ giải mã để trả dữ liệu. Encryption at rest không ngăn một tài khoản người dùng hợp lệ hoặc ứng dụng bị xâm nhập đọc dữ liệu mà principal đó được phép truy cập.

## 13. Kiểm soát truy cập và audit khóa

Chính sách KMS nên theo least privilege:

- Tách `Encrypt`, `Decrypt`, `GenerateDataKey`, `ReEncrypt`, `Describe`, `Rotate`, `Disable` và `ScheduleKeyDeletion` theo vai trò.
- Giới hạn resource/key cụ thể, account, region, environment, workload identity và encryption context.
- Tránh quyền decrypt wildcard cho toàn bộ ứng dụng hoặc nhóm vận hành.
- Dùng credential ngắn hạn và workload identity; tránh access key tĩnh trong cấu hình.
- Yêu cầu phê duyệt nhiều người cho thao tác phá hủy hoặc thay đổi quan trọng khi nền tảng hỗ trợ.
- Gửi audit log tới hệ thống độc lập; giới hạn ai có thể tắt logging hoặc xóa log.
- Cảnh báo decrypt volume lớn bất thường, principal mới dùng key, key policy thay đổi và thao tác xóa khóa.

Audit event nên cho biết principal, key ID, operation, thời điểm, nguồn gọi và kết quả. Tránh log key material, plaintext hoặc dữ liệu nhạy cảm. Khi điều tra, liên kết KMS audit với access log của storage, database và ứng dụng để xác định ai vừa lấy ciphertext vừa có quyền giải mã.

## 14. Xử lý sự cố khóa

Khi nghi ngờ khóa bị lộ hoặc quyền sử dụng khóa bị lạm dụng:

1. Xác định key ID/version, loại khóa, dữ liệu và workload phụ thuộc.
2. Bảo toàn audit log và xác định principal, thời điểm, operation cùng phạm vi truy cập.
3. Đánh giá có cần disable key hoặc thu hồi quyền ngay không; dự đoán tác động tới ứng dụng, backup và restore.
4. Tạo khóa mới hoặc phiên bản mới theo quy trình đã kiểm thử.
5. Re-wrap DEK hoặc re-encrypt dữ liệu theo mức độ lộ lọt; không giả định rotate KEK tự xử lý mọi DEK.
6. Thu hồi credential và policy bị lạm dụng; kiểm tra bản sao, export, snapshot và dữ liệu đã giải mã.
7. Kiểm thử đọc/ghi, restore và tính toàn vẹn bằng khóa mới.
8. Chỉ hủy khóa cũ sau khi xác nhận yêu cầu retention, legal hold và khả năng phục hồi.

Nếu chỉ có một principal không còn được phép dùng khóa, có thể thu hẹp policy thay vì rotate toàn bộ dữ liệu. Nếu key material bị lộ, cần xem xét phạm vi ciphertext đã được bảo vệ bằng khóa đó và quy trình thay khóa tương ứng. Quyết định phải dựa trên bằng chứng sự cố và khả năng phục hồi.

## 15. Kiểm thử encryption at rest

Kiểm thử nên bao phủ cấu hình, quyền, tính toàn vẹn và khôi phục:

| Nhóm kiểm tra | Ca kiểm thử | Kết quả mong đợi |
|---|---|---|
| Coverage | Tạo object, snapshot, backup, export và replica. | Mọi bản sao thuộc phạm vi đều được mã hóa theo policy. |
| Unauthorized access | Principal storage không có quyền decrypt thử đọc plaintext. | Không thể lấy plaintext hoặc gọi KMS trái phép. |
| Key policy | Workload không thuộc dịch vụ thử gọi decrypt. | KMS từ chối và ghi audit. |
| Integrity | Thay đổi ciphertext, nonce, tag hoặc AAD. | Giải mã thất bại; ứng dụng không trả dữ liệu sai. |
| Rotation | Rotate KEK/DEK trong môi trường thử nghiệm. | Dữ liệu mới và cũ được đọc theo kế hoạch; key version được quản lý. |
| Backup restore | Khôi phục backup ở môi trường hoặc region DR. | Có quyền và khóa cần thiết; dữ liệu khôi phục đọc được. |
| Key disable/deletion | Mô phỏng disable hoặc lịch xóa khóa. | Hành vi và cảnh báo đúng; không vô tình mất khả năng phục hồi. |
| Audit | Thực hiện encrypt/decrypt và thay đổi policy. | Log đủ principal, key, operation, thời điểm và kết quả. |
| Performance | Đo latency, throughput và KMS quota. | Nằm trong mục tiêu vận hành; có cache key an toàn nếu thiết kế yêu cầu. |

Không chỉ kiểm tra biểu tượng “encryption enabled” trong console. Hãy xác minh dữ liệu mới, dữ liệu cũ, bản sao, policy và hành vi khi thiếu quyền hoặc thiếu khóa.

## 16. Sai lầm thường gặp

| Sai lầm | Vì sao nguy hiểm | Cách cải thiện |
|---|---|---|
| Coi bật disk encryption là đủ | Backup, export, log và snapshot có thể nằm ngoài phạm vi. | Lập bản đồ mọi bản sao và xác minh từng lớp lưu trữ. |
| Lưu khóa cạnh ciphertext | Kẻ lấy được bản sao có thể lấy luôn khóa. | Tách KEK vào KMS/HSM và giới hạn quyền sử dụng. |
| Dùng một khóa cho mọi ứng dụng | Một khóa bị lộ ảnh hưởng nhiều hệ thống và tenant. | Chia scope theo workload, môi trường và dữ liệu. |
| Rotate khóa nhưng xóa khóa cũ ngay | Backup hoặc archive cũ có thể không giải mã được. | Kiểm kê dữ liệu phụ thuộc và kiểm thử migration/restore trước khi hủy. |
| Nghĩ KMS thay thế authorization | Principal có quyền decrypt vẫn có thể đọc dữ liệu ngoài mục đích. | Kết hợp policy KMS với kiểm tra quyền ở ứng dụng và storage. |
| Không kiểm tra backup restore | Có ciphertext nhưng thiếu khóa hoặc metadata để khôi phục. | Diễn tập restore định kỳ cùng KMS/key version. |
| Tự triển khai crypto | Dễ sai nonce, tag, key derivation hoặc xử lý lỗi. | Dùng thư viện và API crypto được duy trì, có review. |
| Log plaintext hoặc key | Log trở thành đường rò rỉ dữ liệu và khóa. | Khử nhạy cảm, giới hạn log và kiểm tra telemetry. |
| Xem mã hóa at rest là bảo vệ runtime | Dữ liệu được giải mã khi ứng dụng sử dụng. | Kết hợp least privilege, isolation, monitoring và data access controls. |

## 17. Checklist rà soát encryption at rest

- [ ] Đã phân loại dữ liệu và lập bản đồ mọi nơi lưu trữ cùng bản sao.
- [ ] Volume, database, object, file, cache, log, snapshot, export và backup thuộc phạm vi đều được đánh giá.
- [ ] Mô hình mã hóa phù hợp với threat model và yêu cầu dữ liệu.
- [ ] Thuật toán và thư viện được phê duyệt; nonce/IV và authentication tag được xử lý đúng.
- [ ] DEK và KEK được tách; khóa gốc được bảo vệ trong KMS/HSM phù hợp.
- [ ] Key policy giới hạn principal, operation, resource, environment và encryption context.
- [ ] Quyền storage, quyền decrypt và quyền quản trị khóa được phân tách.
- [ ] Vòng đời khóa có owner, rotation, thu hồi, backup và quy trình hủy.
- [ ] Backup/replica/DR có khóa và metadata cần thiết để khôi phục.
- [ ] Audit log và cảnh báo theo dõi việc sử dụng khóa cùng thay đổi policy.
- [ ] Kiểm thử unauthorized access, tampering, rotation và restore đã đạt.
- [ ] Plaintext và key material không bị ghi vào log, file tạm hoặc artifact không được bảo vệ.
- [ ] Ngoại lệ có lý do, biện pháp bù trừ, owner và thời hạn xem xét.

## 18. Tự kiểm tra

**Tình huống 1:** Database đã bật TDE. Có thể kết luận backup export được bảo vệ giống database không?

**Gợi ý trả lời:** Không. Cần xác minh backup/export có được mã hóa riêng, khóa nào được dùng, ai có quyền tải xuống/restore và bản sao được lưu ở đâu. TDE có thể không bao phủ mọi dạng export hoặc bản sao.

**Tình huống 2:** Một object được mã hóa bằng DEK, DEK được bọc bằng KEK trong KMS. Quản trị viên storage có thể đọc plaintext chỉ nhờ quyền đọc object không?

**Gợi ý trả lời:** Không nếu thiết kế phân tách đúng và quản trị viên storage không có quyền unwrap DEK hoặc gọi decrypt. Tuy nhiên, cần kiểm tra quyền KMS, workload identity và ứng dụng có thể trả plaintext cho principal nào.

**Tình huống 3:** Tổ chức rotate KEK. Có nhất thiết phải giải mã và mã hóa lại toàn bộ dữ liệu không?

**Gợi ý trả lời:** Không phải lúc nào cũng cần. Với envelope encryption, có thể re-wrap DEK bằng KEK mới mà không mã hóa lại ciphertext, tùy kiến trúc và KMS. Nếu DEK bị lộ hoặc cần thay DEK, dữ liệu có thể cần re-encryption. Phải giữ khả năng đọc dữ liệu cũ trong thời gian chuyển đổi.

**Bài tập áp dụng:** Chọn một hệ thống lưu hồ sơ, dữ liệu giao dịch hoặc log. Vẽ đường đi từ dữ liệu plaintext tới database/object, backup, snapshot và export. Xác định lớp mã hóa, DEK/KEK, principal được phép decrypt, audit và quy trình rotation. Thiết kế ít nhất năm kiểm thử gồm đọc trái phép, sửa ciphertext, rotate khóa, restore backup và mất quyền KMS; ghi rõ bằng chứng cần thu thập.

## Kết luận

Encryption at rest giảm khả năng đọc dữ liệu khi bản sao lưu trữ bị lấy khỏi môi trường được bảo vệ, nhưng hiệu quả phụ thuộc vào phạm vi bao phủ và cách quản lý khóa. Cần theo dữ liệu qua database, object, volume, log, cache, snapshot và backup; tách DEK khỏi KEK; giới hạn quyền decrypt; duy trì audit và kiểm thử khôi phục. Mã hóa chỉ là một lớp trong bảo vệ dữ liệu, cần kết hợp với phân quyền, bảo vệ runtime, quản lý bản sao và quy trình xử lý sự cố khóa.
