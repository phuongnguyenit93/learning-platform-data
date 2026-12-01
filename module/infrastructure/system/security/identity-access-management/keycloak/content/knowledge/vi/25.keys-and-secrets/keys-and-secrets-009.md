# Bảo vệ bản sao lưu chứa khóa và thông tin xác thực

Bản sao lưu của hệ thống danh tính có thể chứa khả năng đăng nhập và khả năng tạo danh tính được tin cậy, chứ không chỉ chứa dữ liệu phục vụ khôi phục. Nếu một bản sao lưu chứa private key ký realm hoặc client secret bị đọc trái phép, kẻ tấn công có thể gây ảnh hưởng đến hệ thống đang chạy dù không truy cập được máy chủ Keycloak hiện tại.

Bài học thuộc chương **Khóa và bí mật**, trình bày cách kiểm kê dữ liệu nhạy cảm, thiết kế lưu trữ và quyền giải mã, kiểm chứng khả năng khôi phục, đồng thời tránh làm sống lại credential đã bị thu hồi. Nội dung áp dụng cho Keycloak triển khai trên máy chủ, container, nền tảng điều phối hoặc hạ tầng đám mây, không phụ thuộc ngôn ngữ ứng dụng tích hợp.

Sau bài học, người học có thể:

- Xác định loại bí mật và dữ liệu danh tính có thể xuất hiện trong các dạng backup.
- Phân biệt mã hóa, kiểm tra toàn vẹn, bất biến và khả năng khôi phục.
- Thiết kế quyền tạo, đọc, giải mã, khôi phục và xóa bản sao lưu.
- Thực hiện diễn tập restore mà không kết nối nhầm với môi trường thật.
- Xử lý rủi ro backup bị lộ và rủi ro khôi phục lại khóa hoặc quyền đã bị thu hồi.

## 1. Vì sao backup Keycloak cần mức bảo vệ cao?

Keycloak là điểm tập trung quản lý người dùng, client, role, group, phiên và quan hệ tin cậy với các hệ thống khác. Backup có thể tập hợp dữ liệu mà ở trạng thái vận hành thường được chia cho nhiều tài khoản và thành phần khác nhau.

Một tài khoản ứng dụng bình thường không đọc được password hash hoặc client secret của ứng dụng khác. Nhưng một file dump cơ sở dữ liệu có thể chứa cả hai nhóm dữ liệu đó. Nếu private key ký realm cũng nằm trong phạm vi backup, người có file có thể sở hữu một phần cốt lõi của miền tin cậy.

Do đó, không phân loại backup đơn thuần là “tệp vận hành”. Cần phân loại theo dữ liệu nhạy cảm nhất mà nó thực sự chứa.

### Tính chất bảo mật khác nhau của các trường dữ liệu

| Dữ liệu có thể xuất hiện | Hậu quả nếu bị đọc trái phép | Lưu ý |
|---|---|---|
| Private key ký của realm | Có thể giả mạo chữ ký mà các bên nhận còn tin | Phụ thuộc key provider và nơi lưu private key thực tế |
| Client secret, mật khẩu service account liên quan | Có thể mạo danh client theo các phương thức và quyền được cấu hình | Việc đổi secret hiện tại không xóa bản sao trong backup cũ |
| Password hash và tham số băm | Cho phép thử đoán mật khẩu ngoại tuyến | Hash không phải plaintext nhưng vẫn là dữ liệu nhạy cảm |
| Seed hoặc secret của OTP | Có thể ảnh hưởng tính độc lập của yếu tố xác thực đó | Không đánh đồng với public key của WebAuthn/passkey |
| Credential WebAuthn phía máy chủ | Lộ public key, định danh và metadata liên quan | Private key của authenticator thường nằm ở authenticator, không tự xuất hiện trong backup Keycloak |
| Secret của identity provider, LDAP bind hoặc SMTP | Có thể mở đường truy cập hệ thống ngoài Keycloak | Phạm vi phụ thuộc cấu hình và loại provider |
| Dữ liệu người dùng, group, role và thuộc tính | Lộ thông tin cá nhân, cơ cấu tổ chức và quyền truy cập | Có thể hỗ trợ tấn công có chủ đích |
| Phiên và trạng thái token lưu bền | Có thể ảnh hưởng đánh giá phiên, thu hồi và khả năng refresh sau restore | Phụ thuộc phiên bản, chế độ lưu phiên và phạm vi backup |
| Cấu hình provider hoặc kho bí mật | Có thể chứa secret trực tiếp hoặc tham chiếu đến secret ngoài | Tham chiếu không đồng nghĩa có đủ vật liệu để phục hồi |

Không kết luận một backup “không chứa mật khẩu” rồi coi nó an toàn. Password hash có thể bị thử đoán ngoại tuyến; private key, OTP secret và client secret lại có đặc tính khác với password hash.

## 2. Phân biệt các dạng bản sao

Một chiến lược có thể bao gồm nhiều loại bản sao với phạm vi và tính nhất quán khác nhau.

### 2.1. Bản sao lưu cơ sở dữ liệu

Cơ sở dữ liệu lưu nhiều cấu hình và dữ liệu danh tính của Keycloak. Một backup nhất quán của cơ sở dữ liệu là thành phần quan trọng của kế hoạch khôi phục, nhưng không mặc nhiên chứa mọi thứ cần thiết.

Phải xác minh riêng:

- Khóa được lưu trong cơ sở dữ liệu hay nằm ở hệ thống ngoài.
- Các secret được lưu trực tiếp hay được tra cứu từ nguồn khác.
- Phiên nào được lưu bền trong cấu hình đang chạy.
- Các thành phần LDAP, identity provider và hạ tầng ngoài có cần bản sao hoặc kế hoạch khôi phục riêng không.

Backup cơ sở dữ liệu Keycloak không tự sao lưu cơ sở dữ liệu người dùng tại LDAP hoặc hệ thống identity provider bên ngoài.

### 2.2. Realm export

Realm export có thể phục vụ chuyển dữ liệu hoặc hỗ trợ một số quy trình khôi phục, nhưng không được mặc định tương đương full backup của một hệ thống đang hoạt động.

Nội dung export phụ thuộc cách xuất, tùy chọn, phiên bản và loại dữ liệu. Cần kiểm tra thực tế xem có người dùng, credential, cấu hình provider hay các trường nhạy cảm nào. Không suy rằng tệp JSON là dữ liệu đã được làm sạch.

Một cấu hình hiển thị secret dưới dạng dấu sao trong giao diện hoặc một API không chứng minh mọi dạng export đều đã loại bỏ secret. Ngược lại, một bản export thiếu dữ liệu nào đó cũng không chứng minh database backup thiếu dữ liệu đó.

### 2.3. Snapshot máy ảo, volume và container host

Snapshot có thể chứa nhiều hơn cơ sở dữ liệu:

- Tệp cấu hình, keystore và secret được mount.
- Bản sao dump hoặc export tạm chưa được dọn.
- Log, crash dump và dữ liệu chẩn đoán.
- Thông tin truy cập dịch vụ hạ tầng.
- Artifact provider tùy chỉnh hoặc cấu hình triển khai.

Snapshot có mã hóa vẫn cần kiểm soát ai được tạo bản sao, chia sẻ, gắn volume hoặc khởi động máy từ snapshot đó.

### 2.4. Backup của secret manager hoặc nền tảng điều phối

Nếu credential nằm trong secret manager, nền tảng điều phối hoặc cấu hình hạ tầng, backup của những hệ thống này là một phần của miền bảo vệ.

Ví dụ, dữ liệu secret trong manifest hoặc bản sao lưu control plane có thể cho phép lấy mật khẩu cơ sở dữ liệu hoặc credential dịch vụ. Việc chỉ mã hóa database dump Keycloak không bảo vệ những đường lấy bí mật này.

### 2.5. Bản sao dùng cho phát triển và hỗ trợ

Một database copy dùng để tái hiện lỗi vẫn là bản sao nhạy cảm. Đổi hostname hoặc xóa vài tên người dùng không loại bỏ private key, password hash, OTP seed và client secret.

Ưu tiên dữ liệu tổng hợp hoặc bản đã khử nhạy cảm theo quy trình được kiểm chứng. Nếu phải dùng dữ liệu thật trong điều tra, áp dụng quyền truy cập, mã hóa và thời gian lưu tương ứng với dữ liệu thật.

## 3. Bắt đầu bằng bản kê phạm vi backup

Trước khi chọn công cụ, hãy lập danh mục rõ ràng:

| Thành phần | Nơi lưu nguồn | Có secret/dữ liệu nhạy cảm? | Cần để restore? | Chủ sở hữu |
|---|---|---|---|---|
| Database Keycloak | Hệ quản trị cơ sở dữ liệu | Có | Có | Đội dữ liệu và danh tính |
| Cấu hình triển khai | Kho cấu hình | Có thể có hoặc có tham chiếu | Có | Đội nền tảng |
| Secret truy cập database | Secret manager | Có | Có | Đội nền tảng |
| Private key/keystore ngoài | Kho khóa tương ứng | Có hoặc chỉ có tham chiếu | Tùy thiết kế | Đội quản lý khóa |
| Provider tùy chỉnh | Kho artifact | Có thể có logic nhạy cảm | Tùy triển khai | Đội phát triển |
| LDAP/IdP ngoài | Hệ thống ngoài | Có | Cần kế hoạch phụ thuộc | Đội sở hữu hệ thống ngoài |
| Cấu hình TLS/DNS/gateway | Hạ tầng | Có thể có | Có | Đội hạ tầng |

Với mỗi nhóm bản sao, ghi thêm:

- Mức phân loại, thời gian giữ và vị trí được phép lưu.
- Ai có quyền tạo, đọc, giải mã, restore, xóa hoặc thay chính sách retention.
- Khóa mã hóa nào được dùng và cách khôi phục quyền dùng khóa.
- Chu kỳ backup, RPO và RTO mà quy trình đã kiểm chứng.
- Phương pháp kiểm tra toàn vẹn và lần restore thành công gần nhất.

**RPO** là mức mất dữ liệu theo thời gian có thể chấp nhận. **RTO** là thời gian mục tiêu để khôi phục dịch vụ. Hai chỉ tiêu này phải bao gồm cả dữ liệu danh tính lẫn khả năng lấy lại cấu hình và khóa cần thiết.

## 4. Bốn thuộc tính phải thiết kế riêng

### 4.1. Tính bí mật

Ngăn người không có quyền đọc nội dung backup. Mã hóa là công cụ quan trọng, nhưng chỉ có giá trị khi đường lấy khóa giải mã cũng được bảo vệ.

### 4.2. Tính toàn vẹn và xác thực nguồn

Phát hiện backup bị hỏng hoặc bị thay thế. Một giá trị SHA-256 giúp phát hiện thay đổi khi giá trị tham chiếu được giữ đáng tin cậy. Nếu kẻ tấn công có thể sửa cả backup lẫn file checksum, một checksum đặt cạnh backup không đủ chứng minh nguồn gốc.

Có thể dùng cơ chế xác thực của định dạng mã hóa, manifest có chữ ký hoặc biện pháp kiểm chứng nguồn phù hợp. Đừng tự ghép thuật toán mật mã khi công cụ backup và nền tảng đã có cơ chế được thiết kế, kiểm thử cho mục đích này.

### 4.3. Khả năng chống xóa và sửa

Bất biến, versioning và quyền lưu trữ tách biệt giúp giảm rủi ro ransomware hoặc thao tác nhầm. Chúng không ngăn việc đọc trộm nếu người dùng vẫn có quyền đọc và giải mã.

Versioning cũng không tự bảo đảm không ai xóa được mọi phiên bản. Cần kiểm tra các quyền quản trị, khả năng đổi chính sách, thời hạn bảo vệ và đường truy cập đặc quyền.

### 4.4. Khả năng khôi phục

Một backup được mã hóa đúng nhưng mất khóa giải mã là một backup không dùng được. Một file có checksum đúng nhưng dữ liệu không nhất quán vẫn có thể không khôi phục được hệ thống.

Khả năng khôi phục phải được chứng minh qua restore thử, với phiên bản phần mềm, schema và các thành phần phụ thuộc phù hợp.

## 5. Thiết kế mã hóa và quản lý khóa

Một kiến trúc phổ biến dùng mã hóa bao thư: mỗi backup hoặc nhóm dữ liệu được mã hóa bằng data encryption key; khóa dữ liệu được bảo vệ bằng khóa quản lý tại KMS/HSM hoặc hệ thống quản lý khóa tương ứng.

```mermaid
flowchart LR
    DB[(Dữ liệu Keycloak)] --> JOB[Job backup được giới hạn quyền]
    JOB --> ENC[Mã hóa bằng công cụ đã kiểm chứng]
    KMS[Hệ thống quản lý khóa] --> ENC
    ENC --> STORE[(Kho backup mã hóa)]
    RESTORE[Định danh restore có quyền giới hạn] --> STORE
    RESTORE --> KMS
    STORE --> ISO[Môi trường khôi phục cách ly]
    KMS --> ISO
```

Điểm cần thiết kế là **ai có thể kết hợp ciphertext với khả năng giải mã**. Mã hóa phía lưu trữ có thể bảo vệ ổ đĩa bị lấy ra, nhưng một tài khoản được phép tải object và giải mã theo chính sách hiện tại vẫn có thể đọc nội dung.

### Phân tách quyền

Có thể phân chia:

- Job backup đọc dữ liệu nguồn và ghi backup vào đích được chỉ định.
- Tài khoản giám sát chỉ đọc metadata và kết quả backup.
- Tài khoản restore có quyền đọc và giải mã theo phạm vi cần thiết.
- Người quản trị khóa quản lý vòng đời khóa, với quy trình hạn chế khả năng sử dụng tùy tiện.
- Người quản trị retention/xóa không mặc nhiên có quyền đọc plaintext.

Mức phân tách cụ thể phụ thuộc nền tảng. Không phải công cụ nào cũng hỗ trợ mọi tách biệt theo cùng cách, nên cần kiểm tra quyền hiệu lực thay vì chỉ tên role.

### Những cách làm làm mất tác dụng của mã hóa

- Lưu password giải mã trong cùng thư mục hoặc cùng object metadata mà người tải backup đọc được.
- Dùng một tài khoản rộng quyền để vừa lấy backup, vừa giải mã, vừa xóa log và thay retention.
- Tạo plaintext dump ở đĩa tạm không được bảo vệ rồi chỉ mã hóa sau khi sao chép xong.
- Đưa khóa giải mã vào command line, log pipeline hoặc tệp cấu hình dễ truy cập.
- Mã hóa bản chính nhưng để bản upload dở, bản tạm hoặc bản debug ở nơi công khai.

Nếu công cụ cần tạo tệp tạm, bảo vệ vị trí tạm, giới hạn quyền và quản lý thời gian tồn tại của nó. Trên SSD, snapshot hoặc storage có versioning, xóa file thông thường không phải bảo đảm dữ liệu không còn có thể phục hồi.

### Vòng đời khóa mã hóa backup

Khóa mã hóa backup khác với khóa ký realm bên trong backup. Xoay khóa ký realm không tự đổi khóa mã hóa backup; xoay khóa mã hóa backup cũng không làm private key ký realm bên trong hết hiệu lực.

Khi luân chuyển khóa mã hóa, phải bảo đảm backup còn trong thời gian giữ vẫn giải mã được theo chính sách. Không xóa khóa chỉ vì khóa đó không còn dùng để tạo backup mới.

Cần ghi nhận rõ những backup nào phụ thuộc phiên bản khóa nào. Trước khi hủy khóa, kiểm tra retention, yêu cầu khôi phục và bản sao của các khóa liên quan. Nếu dùng hủy khóa như cơ chế tiêu hủy dữ liệu, phải hiểu giới hạn do bản sao khóa, plaintext đã xuất và các bản sao nằm ngoài phạm vi quản lý.

## 6. Tạo backup nhất quán và hạn chế dữ liệu tạm

Dùng phương pháp backup được hệ quản trị cơ sở dữ liệu hỗ trợ và bảo đảm mức nhất quán cần thiết. Copy tùy ý các file của database đang chạy có thể tạo một bản không khôi phục được.

Với cơ chế database snapshot hoặc point-in-time recovery, phải hiểu các log giao dịch, mốc phục hồi và thành phần phụ thuộc. Không ghép một snapshot database ở thời điểm này với cấu hình hoặc kho khóa không tương thích ở thời điểm khác rồi giả định chúng tạo thành trạng thái hợp lệ.

Một pipeline hợp lý có thể đi qua các giai đoạn:

1. Xác nhận đúng nguồn, đúng môi trường và đủ dung lượng/quyền.
2. Tạo bản sao theo phương pháp nhất quán được hỗ trợ.
3. Mã hóa, kiểm chứng kết quả và ghi manifest không chứa secret.
4. Chuyển tới kho lưu trữ đã giới hạn quyền.
5. Xác minh việc lưu thành công và chính sách bảo vệ có hiệu lực.
6. Dọn dữ liệu tạm theo chính sách và ghi trạng thái thực thi.

Nếu mã hóa hoặc upload thất bại, job không được báo “backup thành công” chỉ vì lệnh dump đã hoàn tất. Trạng thái thành công phải bao phủ artifact cuối cùng có thể sử dụng.

### Manifest phục vụ khôi phục

Một manifest có thể chứa:

```yaml
backupId: iam-prod-2026-11-30-0100
sourceEnvironment: production
createdAt: '2026-11-30T01:00:00Z'
backupType: database-consistent-backup
applicationVersion: '<phiên bản đã ghi nhận>'
databaseVersion: '<phiên bản đã ghi nhận>'
encryptionKeyReference: '<định danh khóa, không phải vật liệu khóa>'
retentionClass: '<chính sách áp dụng>'
restoreProcedureVersion: '<phiên bản quy trình>'
integrityEvidenceReference: '<tham chiếu bằng chứng toàn vẹn>'
```

Không ghi database password, client secret, private key hay bearer token vào manifest. Một số metadata như tên môi trường hoặc cấu trúc hệ thống cũng có thể nhạy cảm; quyền đọc manifest vẫn cần được xác định.

## 7. Phân quyền và theo dõi kho backup

Đánh giá các quyền theo hành động cụ thể:

| Hành động | Rủi ro | Biện pháp cần xem xét |
|---|---|---|
| Tạo hoặc ghi backup | Đưa dữ liệu ra sai đích hoặc thay bản sao tốt bằng bản giả | Giới hạn đích ghi, nguồn và định danh job |
| Liệt kê metadata | Lộ cấu trúc, lịch backup và tên môi trường | Quyền đọc metadata theo nhu cầu |
| Tải backup | Tạo bản sao ciphertext để tấn công hoặc sử dụng về sau | Hạn chế principal, điều kiện truy cập và audit |
| Giải mã | Đọc toàn bộ bí mật bên trong | Quyền riêng, thời hạn truy cập và kiểm soát ngữ cảnh |
| Restore | Làm lộ dữ liệu tại môi trường đích hoặc phục hồi quyền cũ | Môi trường cách ly và quy trình kiểm chứng |
| Xóa hoặc đổi retention | Phá khả năng phục hồi hoặc giữ dữ liệu quá lâu | Quyền quản trị tách biệt, bảo vệ thay đổi |
| Chia sẻ snapshot/object | Mở rộng phạm vi đọc sang tài khoản hoặc tổ chức khác | Chặn chia sẻ ngoài phạm vi, theo dõi policy |

Cảnh báo có giá trị khi phát hiện các thay đổi như:

- Một principal mới được cấp quyền tải hoặc giải mã backup.
- Tải dữ liệu hàng loạt hoặc dùng khóa giải mã ngoài lịch và ngữ cảnh dự kiến.
- Đổi bucket policy, public access, retention hoặc cơ chế chống xóa.
- Thay đổi hoặc vô hiệu khóa mà nhiều backup còn phụ thuộc.
- Backup không được tạo đúng hạn hoặc restore test liên tiếp thất bại.

Log audit cần được lưu ở nơi không dễ bị xóa cùng với kho backup. Log không được chứa plaintext bí mật dùng trong quá trình sao lưu hoặc khôi phục.

## 8. Restore thử phải được cách ly trước khi khởi động

Một bản khôi phục có thể chứa hostname, client secret, SMTP credential, LDAP bind credential và cấu hình identity provider thật. Nếu khởi động nó trong mạng có quyền truy cập production, nó có thể kết nối nhầm tới cơ sở dữ liệu, cluster, provider hoặc dịch vụ ngoài.

Do đó, cách ly phải được thiết lập **trước khi khởi động** bản khôi phục. Không dựa vào kế hoạch “khởi động rồi vào giao diện tắt kết nối” vì tác động có thể đã xảy ra.

### Trình tự diễn tập an toàn

1. Chuẩn bị môi trường đích có định danh, mạng và storage riêng.
2. Chặn đường vào production và đường ra ngoài không cần thiết.
3. Xác minh chuỗi kết nối database, thông số cluster/cache, DNS và cấu hình lưu trữ đều chỉ tới môi trường thử.
4. Lấy và giải mã backup bằng định danh được cấp quyền cho diễn tập.
5. Khôi phục database/cấu hình theo quy trình tương thích.
6. Thay hoặc vô hiệu các credential và kết nối ngoài trước khi mở những đường mạng tương ứng.
7. Khởi động trong phạm vi cách ly và kiểm tra chức năng bằng tài khoản/test client được phép.
8. Ghi thời gian phục hồi, dữ liệu bị thiếu và lỗi gặp phải; sau đó xử lý tài nguyên diễn tập theo chính sách.

Không đưa bản clone có cùng issuer production lên địa chỉ mà người dùng, API hoặc đối tác có thể vô tình tin. Một bản clone có private key production cũng cần được bảo vệ tương đương dữ liệu nguồn cho đến khi khóa và danh tính đã được thay theo mục đích thử nghiệm.

### Kiểm tra chức năng gì?

- Realm, client, role và group có đúng trạng thái dự kiến không.
- Tài khoản kiểm thử có đăng nhập được theo flow đã chọn không.
- Client kiểm thử có xác thực và lấy token đúng quyền không.
- MFA và federation được kiểm chứng bằng môi trường/phụ thuộc thử phù hợp.
- Các key provider và secret provider có lấy được vật liệu cần thiết không.
- Dữ liệu/phiên có phù hợp với RPO đã cam kết không.
- Việc phục hồi có làm lộ secret trong log, dashboard hoặc tệp tạm không.

Nếu private key nằm trong HSM/KMS ngoài và backup chỉ chứa tham chiếu, bài kiểm thử phải bao gồm khả năng dùng đúng khóa trong quy trình phục hồi. Backup database thành công không chứng minh đã phục hồi được chức năng ký.

## 9. Rủi ro đặc biệt: phục hồi lại bí mật và quyền đã thu hồi

Giả sử:

- Ngày 1: backup chứa client secret S0 và khóa ký K0.
- Ngày 5: S0 bị lộ, được thay bằng S1; K0 cũng được loại khỏi tập khóa tin cậy sau một sự cố riêng.
- Ngày 10: hệ thống được restore từ backup ngày 1.

Nếu không có bước đối chiếu, bản khôi phục có thể chấp nhận S0 trở lại hoặc đưa K0 trở lại nguồn public key được công bố. Một credential từng bị chặn có thể có hiệu lực trở lại.

Tương tự, backup cũ có thể phục hồi:

- Tài khoản quản trị đã bị khóa hoặc xóa.
- Role/group membership đã bị thu hồi.
- Identity provider không còn được tin cậy.
- Redirect URI hoặc client policy cũ có vấn đề.
- Session hoặc trạng thái liên quan đã bị thu hồi, nếu chúng nằm trong phạm vi dữ liệu khôi phục.

Đây là vấn đề an ninh của RPO: mất các thay đổi bảo mật gần đây có thể quan trọng hơn mất một số dữ liệu thông thường.

### Cần một nguồn đối chiếu ngoài trạng thái được phục hồi

Duy trì bản ghi được bảo vệ về các thay đổi bảo mật quan trọng, chẳng hạn:

- Public-key fingerprint hoặc định danh khóa đã bị loại bỏ vì lộ khóa.
- Client/credential cần thay trước khi mở lại dịch vụ.
- Tài khoản và quyền phải tiếp tục bị vô hiệu.
- Phiên hoặc phạm vi truy cập cần được xử lý lại.
- Mốc cấu hình an toàn và những thay đổi bắt buộc sau mốc backup.

Nguồn đối chiếu này không nên bị khôi phục lùi cùng chính database mà nó phải kiểm tra. Nó cần quyền truy cập và tính toàn vẹn phù hợp; không phải một tệp ghi chú công khai chứa secret cũ.

Trước khi đưa hệ thống restore trở lại phục vụ, áp dụng lại các thay đổi thu hồi bắt buộc, xác minh cấu hình và kiểm tra bên nhận. Việc tạo một khóa mới trên bản khôi phục vẫn phải đi kèm phân phối lòng tin và xử lý khóa cũ phù hợp.

## 10. Khi backup bị lộ

Phân loại sự cố theo dữ liệu thực tế có thể bị đọc, không chỉ theo tên file.

### Nếu chỉ có ciphertext bị lấy

Đánh giá thuật toán/công cụ mã hóa, cách bảo vệ khóa, quyền KMS, audit giải mã, khả năng khóa cũng bị lộ và những bản plaintext khác. Không tự kết luận “đã mã hóa nên không có sự cố”, cũng không tự kết luận mọi dữ liệu bên trong chắc chắn đã bị đọc.

### Nếu có khả năng plaintext bị đọc

Phạm vi điều tra có thể gồm:

- Private key ký: những realm, loại token/assertion và bên nhận còn tin khóa đó.
- Client secret: client, grant, service account và tài nguyên có thể bị truy cập.
- Password hash: thuật toán, tham số, mật khẩu yếu và phạm vi tài khoản cần xử lý.
- OTP secret: yếu tố MFA và quy trình đăng ký lại phù hợp.
- LDAP/SMTP/IdP credential: hệ thống ngoài và quyền tương ứng.
- Dữ liệu cá nhân: người dùng, thuộc tính và dữ liệu đã bị truy cập.

Không áp dụng cùng một biện pháp cho mọi nhóm. Thay client secret không chặn token giả ký bằng private key realm đã lộ; đổi mật khẩu người dùng không tự thu hồi mọi credential bên ngoài; xóa file backup công khai không thu hồi các bản đã được tải xuống.

### Các hành động nền tảng

1. Chặn đường truy cập trái phép và bảo toàn bằng chứng cần thiết.
2. Kiểm tra cả quyền lấy backup lẫn quyền giải mã và các tài khoản quản trị liên quan.
3. Xác định nội dung backup, khoảng thời gian và hệ thống có thể chịu ảnh hưởng.
4. Thay/thu hồi credential theo từng loại và xử lý lòng tin vào khóa bị lộ.
5. Điều tra token, phiên, đăng nhập và thay đổi nghiệp vụ có thể phát sinh.
6. Cập nhật quy trình backup, restore và nguồn đối chiếu thu hồi để tránh tái diễn.

Giữ bằng chứng sự cố theo quy trình không đồng nghĩa tiếp tục để dữ liệu nhạy cảm ở vị trí mà nhiều người có thể đọc.

## 11. Retention, xóa và bản sao ngoài kiểm soát trực tiếp

Giữ backup lâu hơn làm tăng khả năng phục hồi theo thời gian, đồng thời tăng số lượng phiên bản chứa dữ liệu và secret cũ. Retention cần dựa trên mục tiêu phục hồi và yêu cầu dữ liệu của tổ chức.

Khi hết thời gian giữ, kiểm tra phạm vi xóa gồm:

- Các object version, snapshot và bản sao liên vùng.
- Bản sao tại hệ thống backup thứ hai.
- Tệp tạm, staging area và máy dùng để diễn tập.
- Artifact hoặc attachment được tạo trong quá trình hỗ trợ.
- Khóa mã hóa còn giữ vì các backup khác vẫn cần dùng.

Bản sao bất biến có thể chưa xóa được trước khi hết thời hạn đã đặt. Khi thiết kế, phải hiểu tác động của việc này tới nhu cầu xóa dữ liệu và xử lý sự cố; không hứa rằng có thể xóa ngay mọi bản sao.

Việc hủy backup không thay thế cho thu hồi credential khi đã có khả năng lộ. Một kẻ tấn công đã giữ private key hoặc secret vẫn giữ khả năng đó dù bản sao nguồn đã bị xóa.

## 12. Ví dụ thiết kế cho một nền tảng học tập

Một nền tảng có Keycloak dùng database riêng, secret manager lưu mật khẩu database và một provider dùng khóa ký ngoài database.

Thiết kế backup cần bảo vệ ba nhóm thay vì chỉ một file dump:

| Nhóm | Bảo vệ và phụ thuộc khôi phục |
|---|---|
| Backup database | Mã hóa, lưu trữ chống xóa, quyền đọc/giải mã giới hạn, restore nhất quán |
| Cấu hình và tham chiếu secret | Version hóa an toàn; không ghi secret trực tiếp; có cách phục hồi quyền truy cập secret manager |
| Khóa ký ngoài database | Có kế hoạch tính sẵn sàng/khôi phục phù hợp với nhà cung cấp khóa; kiểm thử khả năng ký sau restore |

Job backup chỉ được ghi tới đích quy định. Người theo dõi job không mặc nhiên có quyền giải mã. Việc restore sử dụng định danh riêng trong môi trường cách ly, với audit cho thao tác lấy backup và dùng khóa.

Trong diễn tập, nhóm phát hiện database restore thành công nhưng provider không truy cập được khóa ký do thiếu quyền hạ tầng. Kết quả này là một lỗi khôi phục cần sửa; không được báo hoàn thành chỉ vì Keycloak mở được trang quản trị.

Ở một diễn tập khác, bản backup chứa cấu hình client trước khi secret được thu hồi. Nguồn ghi nhận thay đổi bảo mật buộc nhóm thay credential liên quan trước khi mở dịch vụ. Nhờ đó, hệ thống không chấp nhận trở lại secret đã bị lộ.

## 13. Tiêu chí đánh giá một quy trình backup an toàn

Một quy trình đủ tin cậy cần có bằng chứng rằng:

- Đã biết dữ liệu nhạy cảm nào nằm trong từng loại bản sao.
- Dữ liệu được bảo vệ khi truyền, khi lưu và trong giai đoạn tạm.
- Quyền đọc backup và khả năng giải mã được kiểm soát theo nhu cầu.
- Backup không dễ bị xóa/sửa cùng với hệ thống nguồn.
- Có cách xác minh tính toàn vẹn và nguồn của artifact phục hồi.
- Khóa mã hóa còn khả dụng cho toàn bộ thời gian cần restore.
- Restore thử đã kiểm chứng chức năng danh tính và các phụ thuộc, trong môi trường cách ly.
- Những thu hồi credential và quyền gần đây được áp dụng lại trước khi phục vụ.
- Retention và việc dọn bản sao tạm được thực hiện có kiểm soát.

Bảo vệ backup Keycloak là bảo vệ một bản sao của miền tin cậy. Thiết kế chỉ hoàn chỉnh khi vừa ngăn đọc trái phép, vừa giữ khả năng khôi phục, đồng thời không đưa những bí mật và quyền đã bị loại bỏ trở lại hệ thống.