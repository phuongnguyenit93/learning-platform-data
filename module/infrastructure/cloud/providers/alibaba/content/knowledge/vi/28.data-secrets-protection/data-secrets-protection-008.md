# Mã hóa dữ liệu trên OSS, cloud disk và database trên Alibaba Cloud

## 1. Mục tiêu bài học và bối cảnh

Trong mô-đun **CLOUD_PROVIDERS_ALIBABA**, người học thiết kế và vận hành ứng dụng trên Alibaba Cloud, từ tài khoản, RAM, VPC, ECS, OSS và cơ sở dữ liệu đến container, serverless, bảo mật, giám sát và kiểm soát chi phí. Bài thuộc chương **Bảo vệ dữ liệu và bí mật**, tập trung vào mã hóa **dữ liệu lưu trữ (data at rest)** trên **Object Storage Service (OSS)**, **ECS cloud disk** và **managed database** như ApsaraDB RDS.

Sau bài học, người học có thể:

1. Phân biệt mã hóa **at rest**, **in transit** và **in use**; xác định loại rủi ro được giảm thiểu.
2. Giải thích cơ chế **envelope encryption** và vai trò của **Key Management Service (KMS)**, data encryption key (DEK), key encryption key (KEK) và customer master key (CMK).
3. Cấu hình và xác minh **SSE-OSS**, **SSE-KMS**, hiểu khi nào cần **client-side encryption**, đặc biệt đối với object cũ.
4. Tạo **encrypted ECS disk**, xử lý disk chưa mã hóa bằng snapshot/image và kiểm tra mã hóa sau restore.
5. Phân biệt mã hóa **cloud disk của RDS** với **Transparent Data Encryption (TDE)** và mã hóa cấp cột/ứng dụng; đọc được giới hạn theo database engine, edition và version.
6. Thiết kế quyền sử dụng key, giám sát, chi phí, backup/restore và quy trình tránh mất dữ liệu khi khóa KMS bị vô hiệu hóa hoặc xóa.

**Tình huống xuyên suốt:** dịch vụ Java Spring Boot `order-service` chạy trên ECS hoặc ACK; hóa đơn và ảnh sản phẩm nằm trong OSS; file import tạm nằm trên cloud disk; dữ liệu đơn hàng nằm trong RDS MySQL. Doanh nghiệp cần bảo vệ dữ liệu trước truy cập trái phép ở tầng lưu trữ, đồng thời vẫn cho phép ứng dụng hợp lệ đọc/ghi và có khả năng khôi phục sau sự cố.

> Nguyên tắc: mã hóa lưu trữ là một lớp phòng thủ. Người có quyền đọc object hoặc thực hiện truy vấn database vẫn có thể nhận dữ liệu rõ. Mã hóa phải đi kèm RAM policy, xác thực, phân quyền, TLS, bảo vệ mạng, logging và backup.

## 2. Mã hóa giải quyết rủi ro nào?

| Rủi ro | Biện pháp chủ đạo | Vẫn phải bổ sung |
| --- | --- | --- |
| Bản sao disk, snapshot, image hoặc object bị tiếp cận trực tiếp | OSS SSE, encrypted cloud disk, TDE | Kiểm soát chia sẻ và vòng đời snapshot/backup |
| Dữ liệu bị nghe lén khi truyền tới OSS/RDS | HTTPS, TLS và xác minh endpoint | Mã hóa at rest tại nơi nhận |
| Ứng dụng bị chiếm và gọi API đọc dữ liệu có quyền | Phân quyền ứng dụng, RAM/DB least privilege | Audit, hạn chế egress, phát hiện bất thường |
| SQL injection, IDOR, thông tin khách hàng bị đọc qua SQL hợp lệ | Prepared statements, object-level authorization | TDE không ngăn được dữ liệu trả về hợp lệ |
| Lộ tài khoản quản trị/key | IAM/RAM, role tạm thời, MFA, KMS key policy | Rotation, thu hồi credentials, audit |
| Xóa hoặc disable key đang dùng | Danh mục tài nguyên phụ thuộc key, deletion protection, quy trình change | Restore test và quản lý backup key |
| Xóa nhầm, ransomware, lỗi ứng dụng | Snapshot, backup, versioning, replication, PITR khi sản phẩm hỗ trợ | Encryption **không phải** bản sao khôi phục |

### 2.1. Ba trạng thái dữ liệu

- **At rest:** ciphertext lưu trên object/block storage/database file; ví dụ SSE-KMS, mã hóa ESSD hoặc TDE.
- **In transit:** dữ liệu đi qua mạng được bảo vệ bằng HTTPS/TLS và xác minh chứng chỉ/định danh máy chủ.
- **In use:** dữ liệu đã được giải mã trong bộ nhớ hoặc được database/ứng dụng xử lý; SSE và TDE thông thường không giữ plaintext bị che khỏi chính thành phần được phép xử lý.

```mermaid
flowchart LR
    Client["Ứng dụng Java / người dùng"] -->|"TLS/HTTPS"| Service["OSS hoặc RDS API/Engine"]
    Service -->|"Mã hóa trước khi lưu"| Disk[("Object, block storage hoặc DB files")]
    Disk -->|"Giải mã khi được phép"| Service
    Service -->|"Plaintext cho người gọi hợp lệ"| Client
    KMS["KMS / key management"] -. "Bảo vệ data key" .-> Service
```

Với dữ liệu nhạy cảm mà bên lưu trữ không được thấy plaintext, cân nhắc **client-side encryption** trước upload hoặc mã hóa cột phía ứng dụng. Cần đánh giá khả năng tìm kiếm, sắp xếp, truy vấn, key rotation và restore, vì các chức năng này có thể trở nên khó hơn.

## 3. Envelope encryption và KMS

Để mã hóa nhiều dữ liệu lớn, dịch vụ lưu trữ thường không dùng trực tiếp một CMK để mã hóa toàn bộ nội dung. Thay vào đó:

1. Sinh **DEK**: khóa đối xứng dùng để mã hóa các byte dữ liệu.
2. Mã hóa DEK bằng **KEK**, thường là một KMS key/CMK phù hợp.
3. Lưu **ciphertext** và **encrypted DEK** (hoặc metadata tương đương) bên cạnh tài nguyên.
4. Khi dữ liệu được đọc, thành phần có quyền sử dụng KMS giải mã DEK rồi giải mã dữ liệu ở tầng được thiết kế.

```mermaid
flowchart TD
    Plain["Plaintext"] --> Enc["Encrypt với DEK"]
    DEK["Data encryption key (DEK)"] --> Enc
    Enc --> Cipher["Ciphertext lưu trữ"]
    KEK["KMS key / CMK (KEK)"] --> Wrap["Wrap DEK"]
    DEK --> Wrap
    Wrap --> EDEK["Encrypted DEK"]
    Cipher --> Read["Read có quyền"]
    EDEK --> Read
    KEK -. "KMS cho phép unwrap" .-> Read
```

Đây là **mô hình khái niệm**; luồng chi tiết khác nhau giữa OSS, ECS và database. Điểm chung là quyền truy cập dữ liệu và quyền sử dụng khóa có thể là **hai ranh giới riêng**.

### 3.1. Service-managed key so với customer-managed key

| Tiêu chí | Service-managed key | Customer-managed KMS key / CMK |
| --- | --- | --- |
| Quản lý | Dịch vụ cloud quản lý vòng đời | Doanh nghiệp kiểm soát key, policy và một phần lifecycle |
| Thiết lập | Đơn giản, thường được console tạo/tích hợp sẵn | Chọn/tạo key đúng region, ủy quyền service role |
| Khả năng xóa/tắt | Service key thường không cho user tự xóa/tắt | Có thể bị disable hoặc schedule deletion |
| Phù hợp | Nhu cầu mã hóa cơ bản | Tuân thủ, key isolation, audit và lifecycle control |
| Rủi ro vận hành | Ít sai sót khi quản trị key | Mất quyền giải mã khi policy sai, key mất hiệu lực hoặc bị xóa |
| Chi phí | Có lựa chọn miễn phí | Tùy loại key, KMS instance và số API operations |

Đừng nhầm "customer-managed key" với "key chỉ tồn tại trên máy của khách hàng". KMS key được lưu và quản trị trong dịch vụ KMS; nếu tự giữ vật liệu khóa hoặc dùng BYOK, còn phải hiểu chính sách nhập/xoay vòng key material.

**Quy tắc vùng:** resource ở region nào cần key tương thích ở region đó. Sao chép dữ liệu sang region khác không có nghĩa key, policy, quyền decrypt và bản sao backup tự trở nên khả dụng ở đích.

### 3.2. Tính sẵn sàng của key là tính sẵn sàng của dữ liệu

Khóa được dùng để mã hóa OSS object, disk, snapshot hoặc DB **là một phụ thuộc sản xuất**. Nếu CMK bị disable, chờ xóa, hết hiệu lực do cấu hình/phí hoặc bị xóa vật liệu key, hệ thống có thể không giải mã được dữ liệu. Với ECS, tài liệu cảnh báo mất khả năng truy cập disk/snapshot/image; với RDS MySQL TDE, khóa không khả dụng có thể chặn restore hoặc làm instance không lên được sau restart.

Trước khi đổi hoặc xóa key, phải biết **những resource nào đang dùng key đó**, kiểm tra key association, có kế hoạch restore và có người phê duyệt theo quy trình. Xóa key không phải cách thử nghiệm xóa dữ liệu an toàn.

## 4. OSS: SSE-OSS, SSE-KMS và client-side encryption

### 4.1. Ba cách bảo vệ object

**SSE-OSS (Server-Side Encryption with OSS-managed keys):** OSS mã hóa object bằng AES-256 trước khi lưu, tự quản lý key và tự giải mã khi `GetObject` hợp lệ. Phù hợp với dữ liệu cần mã hóa mặc định, triển khai đơn giản, không có yêu cầu tự quản lý CMK.

**SSE-KMS:** OSS dùng key được KMS quản lý; có thể là default service key hoặc CMK chỉ định. Phù hợp khi cần kiểm soát, audit và quản trị key. Người/role thao tác với object mã hóa SSE-KMS cần đủ quyền OSS **và** quyền KMS liên quan theo tài liệu sản phẩm.

**Client-side encryption:** SDK/ứng dụng mã hóa object **trước khi upload**, lưu ciphertext và encrypted data-key metadata trên OSS, giải mã sau khi download tại client. Phù hợp khi muốn dữ liệu không đi vào OSS ở dạng rõ; cần quản trị key/metadata chặt chẽ vì mất chúng có thể khiến object không thể giải mã.

| Tính chất | SSE-OSS | SSE-KMS | Client-side encryption |
| --- | --- | --- | --- |
| Nơi thực hiện encryption | OSS | OSS với key do KMS quản lý | Ứng dụng trước khi gửi |
| Ai giải mã khi có quyền | OSS tự giải mã | OSS + KMS permission | Client |
| Ai quản lý key | OSS | Service key hoặc CMK của tổ chức | Client / KMS kết hợp ứng dụng |
| Bảo vệ metadata object | Không được coi là mã hóa riêng metadata | **Không mã hóa metadata** cùng nội dung object | Theo định dạng SDK, metadata giải mã phải được bảo toàn |
| Độ phức tạp | Thấp | Trung bình | Cao |
| Rủi ro đáng chú ý | OSS read quyền quá rộng | Sai quyền KMS, key bị disable | Mất key hoặc encrypted metadata |

**Chú ý:** Object key, tên tệp, custom metadata, HTTP headers có thể tiết lộ thông tin; không để mật khẩu, số giấy tờ, token hoặc số thẻ vào tên object và metadata chỉ vì đã bật SSE-KMS.

### 4.2. Bật bucket default encryption

Trong **OSS Console**, chọn đúng region/bucket, mở phần **Data Security / Server-side Encryption** (tên menu có thể đổi theo phiên bản UI), chọn một phương thức:

- **SSE-OSS / AES256** nếu chỉ cần mã hóa server-side mặc định.
- **SSE-KMS / KMS** và default service key hoặc CMK theo chính sách quản trị khóa.

Có thể cấu hình bằng `PutBucketEncryption`. Payload XML ví dụ cho SSE-KMS (cần request OSS API được ký đúng; đây **không phải lệnh HTTP hoàn chỉnh**):

```xml
<ServerSideEncryptionRule>
  <ApplyServerSideEncryptionByDefault>
    <SSEAlgorithm>KMS</SSEAlgorithm>
    <KMSMasterKeyID>YOUR_KMS_KEY_ID</KMSMasterKeyID>
  </ApplyServerSideEncryptionByDefault>
</ServerSideEncryptionRule>
```

Với SSE-OSS:

```xml
<ServerSideEncryptionRule>
  <ApplyServerSideEncryptionByDefault>
    <SSEAlgorithm>AES256</SSEAlgorithm>
  </ApplyServerSideEncryptionByDefault>
</ServerSideEncryptionRule>
```

`KMSMasterKeyID` chỉ dùng với thuật toán `KMS`; cần key hợp lệ cùng region và role/identity được cấp quyền thích hợp. Một object vẫn có thể chỉ định phương thức mã hóa riêng khi upload/copy và **giá trị cấp object có thể ghi đè bucket default**. Vì thế policy mặc định chỉ là bước đầu, cần kiểm tra từng nhóm object quan trọng.

### 4.3. Mã hóa riêng một request upload

Trong `PutObject` có thể dùng header tương ứng:

```http
# Phương thức SSE-OSS
x-oss-server-side-encryption: AES256
```

```http
# Phương thức SSE-KMS
x-oss-server-side-encryption: KMS
x-oss-server-side-encryption-key-id: YOUR_KMS_KEY_ID
```

Các đoạn này minh họa **header**, không đủ để thực hiện upload nếu thiếu endpoint, chữ ký, body và các header chuẩn. Trong ứng dụng thực tế, ưu tiên SDK/OSS API tương thích. Không đưa AccessKey vào mã nguồn hoặc ví dụ commit lên Git.

### 4.4. Dữ liệu cũ không tự mã hóa lại

**Điểm cần nhớ nhất về OSS:** thay đổi/bật default encryption của bucket **không áp dụng ngược cho object đã tồn tại**. Muốn mã hóa object cũ, phải lập kế hoạch `CopyObject`/re-upload/overwrite với encryption mới rồi **kiểm tra object sau xử lý**.

Nếu bucket bật **Versioning**, cần cân nhắc cả các version cũ, bản sao lifecycle/replication và quyền đọc từng version. Đừng xóa bản gốc trước khi xác nhận checksum, metadata, version và khả năng giải mã của bản mới. Khi replication xuyên region, kiểm tra key và policy của cả hai bucket, quy tắc giữ encryption scheme và quyền KMS.

### 4.5. Xác minh OSS encryption đúng cách

Hai mức cần kiểm:

1. **Cấu hình mặc định:** `GetBucketEncryption` hoặc console cho biết bucket hiện dùng `KMS`/`AES256`; chưa chứng minh các object lịch sử.
2. **Thuộc tính object thực tế:** `HeadObject` hoặc response `GetObject` với header `x-oss-server-side-encryption` và key ID nếu có.

Ví dụ phản hồi **giả lập**:

```http
HTTP/1.1 200 OK
x-oss-server-side-encryption: KMS
x-oss-server-side-encryption-key-id: YOUR_KMS_KEY_ID
```

Bằng chứng audit phải lấy từ response thật. Thử download bằng role có quyền và role thiếu quyền. Với SSE-KMS và CMK tự quản, cần thử phân biệt **OSS access denied** và **KMS decrypt permission denied**; không cấp `kms:*` rộng để khắc phục lỗi test.

**Giới hạn quan trọng:** SSE là mã hóa **ở tầng lưu trữ**. Nếu bucket bị công khai `GetObject` hoặc role đọc object có quyền quá rộng, chủ thể hợp lệ tại tầng OSS vẫn có thể nhận plaintext. Bucket policy/RAM và private access vẫn cần thiết.

### 4.6. Khi nào chọn client-side encryption?

Chọn khi yêu cầu nghiệp vụ hoặc chính sách đòi dữ liệu **đã được mã hóa trước khi đến cloud provider**, ví dụ tệp cực nhạy cảm. Alibaba Cloud có OSS SDK hỗ trợ mã hóa phía client theo envelope encryption. Khi dùng:

- Mỗi object có DEK và metadata giải mã liên quan, cần backup/bảo vệ.
- CMK của client hoặc KMS-managed CMK cần được quản trị, xoay vòng và kiểm tra khôi phục.
- Không tự viết định dạng mật mã, IV/nonce, mode AES hay crypto protocol mới khi đã có SDK được hỗ trợ.
- Thử download/decrypt, copy object và migration với metadata đúng trước khi chấp nhận vận hành.
- Vẫn dùng HTTPS để bảo vệ authentication headers và các thông tin metadata trên đường truyền.

## 5. ECS cloud disk encryption

Cloud disk là block storage sử dụng bởi ECS. Khi bật **disk encryption**, hệ thống mã hóa dữ liệu lưu trên disk với data key được KMS bảo vệ, đồng thời giải mã tự động cho filesystem/ứng dụng hợp lệ. Không cần sửa code Java để đọc/ghi file trên encrypted disk.

### 5.1. Tạo system disk và data disk mã hóa

Tại ECS Console, trong quá trình tạo instance hoặc tạo standalone disk:

1. Chọn đúng **region**, **zone**, instance family và loại disk có hỗ trợ encryption.
2. Bật **Encryption** trên **System Disk** và/hoặc **Data Disk** cần bảo vệ.
3. Chọn service key `alias/acs/ecs` hoặc một customer-managed KMS key được phép dùng.
4. Nếu dùng CMK, cấp ủy quyền cho ECS theo hướng dẫn, ví dụ service role `AliyunECSDiskEncryptDefaultRole`.
5. Tạo tài nguyên, xác minh thuộc tính `Encrypted`, key ID và đọc/ghi file trên disk bình thường.

Các API như `RunInstances` hoặc `CreateDisk` có tham số `Encrypted` và `KMSKeyId`. Ví dụ **sơ đồ tham số**, không phải request API đầy đủ:

```text
CreateDisk:
  Encrypted = true
  KMSKeyId  = <valid-region-key-id>
  ZoneId    = <supported-zone>
  DiskCategory = <supported-ESSD-category>
```

Theo tài liệu ECS tháng 10/2026, encrypted disks áp dụng cho **ESSD-series** phù hợp và có giới hạn instance type, region. Cần tra lại loại disk và khả năng sử dụng CMK ở region hiện hành; không giả định mọi cloud disk, local disk hay ECS family đều dùng được cùng cấu hình.

### 5.2. Disk hiện hữu chưa mã hóa phải chuyển thế nào?

Một **ECS cloud disk chưa mã hóa không thể được bật encryption trực tiếp tại chỗ**. Quy trình thay thế:

**Data disk:**

1. Quiesce ứng dụng hoặc đưa filesystem về trạng thái nhất quán để tránh snapshot sai.
2. Tạo snapshot của disk cũ.
3. Copy snapshot thành **encrypted snapshot**, chọn KMS key phù hợp.
4. Tạo **encrypted disk mới** từ encrypted snapshot.
5. Attach, mount, kiểm tra dữ liệu và quyền trên ECS test, sau đó chuyển đổi trong maintenance window.
6. Chỉ xóa disk cũ khi đã có bằng chứng backup và rollback.

**System disk:**

1. Tạo custom image từ instance.
2. Copy image và chọn encryption.
3. Khởi tạo ECS mới hoặc thay thế system disk từ image mã hóa theo quy trình được hỗ trợ.
4. Kiểm tra boot, driver, application, secrets, network và smoke test.

Disk **đã mã hóa không thể chuyển thành chưa mã hóa ngay trên chính resource đó**. Khi cần trạng thái khác, phải tạo bản sao theo quy trình hỗ trợ và đánh giá hậu quả bảo mật.

### 5.3. Snapshot, image, copy và key lifecycle

Snapshot của encrypted cloud disk thường được mã hóa; các disk/image tạo từ snapshot mã hóa cũng phải được xác minh encryption/key riêng. Khi copy/share cross-region hoặc cross-account:

- Xem key nào được chọn tại đích, quyền service role/CMK và khả năng copy encrypted snapshot.
- Xác minh **restore** từ snapshot đã mã hóa; có snapshot không đồng nghĩa dữ liệu còn giải mã được khi key mất.
- Giữ key/source snapshots theo retention cần thiết, tránh tắt key khi vẫn có bản sao phụ thuộc.
- Kiểm tra tính nhất quán ứng dụng, đặc biệt database chạy bên trong ECS tự quản lý.

```mermaid
flowchart LR
  D["Encrypted ECS disk"] --> S["Encrypted snapshot"]
  S --> Copy["Encrypted snapshot copy"]
  Copy --> New["New encrypted disk"]
  K["KMS key / policy"] -. "Cần cho giải mã" .-> D
  K -. "Cần cho phục hồi" .-> New
```

Disk encryption không giữ plaintext bí mật trước người có quyền root trên ECS đang chạy, không bảo vệ HTTP traffic tự động và không mã hóa file khi ứng dụng copy nó sang object storage chưa bật SSE.

## 6. Database: cloud disk encryption, TDE và column encryption

ApsaraDB RDS là dịch vụ managed. Hai cơ chế chính bảo vệ **dữ liệu khi lưu** là:

- **RDS cloud disk encryption:** mã hóa block storage chứa dữ liệu DB. Ứng dụng và database engine không cần thay đổi cú pháp query.
- **Transparent Data Encryption (TDE):** database engine mã hóa dữ liệu file trước khi ghi xuống storage; có thể áp cho database/table/index tùy engine và edition.

Ngoài ra còn có **TLS/SSL** bảo vệ kết nối ứng dụng–DB và **mã hóa cột/always-confidential** trong những tính năng DB nhất định.

| Cơ chế | Tầng áp dụng | Đơn vị bảo vệ | App query hợp lệ nhận plaintext? | Lưu ý |
| --- | --- | --- | --- | --- |
| RDS cloud disk encryption | Block storage | Toàn bộ data disk của instance | Có | Snapshot, loại disk và key tùy instance; không phải TDE |
| RDS MySQL TDE | Database engine | Bảng được bật mã hóa | Có | Bật TDE instance chưa tự xử lý mọi bảng cũ |
| RDS PostgreSQL TDE | Database engine | Bảng/index theo hỗ trợ | Có | Yêu cầu engine/minor/cloud disk tương thích |
| RDS SQL Server TDE | Database engine | Database được chọn | Có | Certificate/key hierarchy và disable behavior khác MySQL |
| Column/client-side encryption | Field hoặc payload | Cột/giá trị được chọn | Tùy thiết kế giải mã | Có thể thay driver/ứng dụng và cách truy vấn |
| TLS/SSL connection | Network transport | Phiên kết nối | Có sau TLS | Phải xác thực certificate và hostname |

### 6.1. RDS cloud disk encryption

Đối với RDS MySQL sử dụng cloud disk, tài liệu tháng 8/2026 nêu mã hóa disk có AES-256, không cần sửa code và **snapshot backups kế thừa encryption**. Tuy nhiên có điều kiện cần đọc **trước khi kích hoạt**:

- Primary instance phải có loại storage được hỗ trợ; có ràng buộc đối với read-only instances đang gắn.
- Với **general-purpose instance**, thường chỉ hỗ trợ service-managed key; **dedicated instance** có thêm lựa chọn customer-managed keys theo giới hạn hiện hành.
- Có thể bật disk encryption cho một số **instance hiện hữu** nếu đáp ứng điều kiện. Quá trình bật trên instance đang chạy hoặc đổi key có thể gây gián đoạn ngắn; cần bảo đảm tự kết nối lại.
- **Không thể disable disk encryption** sau khi đã bật.
- Theo hướng dẫn sản phẩm hiện tại, sau khi bật disk encryption trên RDS MySQL có các giới hạn với **point-in-time backup** và **download backup files**. Phải đối chiếu yêu cầu PITR/backup của hệ thống trước khi bật; không suy rằng mọi hình thức backup vẫn giữ nguyên.
- Nếu khóa KMS trả phí hết hiệu lực hoặc bị disable/delete, RDS có thể không khả dụng.

Do các giới hạn này khác theo engine, edition và bản cập nhật, không dùng một playbook chung cho mọi RDS. Đối với hệ thống đã có read replicas hoặc yêu cầu PITR nghiêm ngặt, hãy xác minh điều kiện và khả năng phục hồi **trước** thay đổi.

### 6.2. TDE của RDS MySQL: cấu hình và phạm vi

Tài liệu Alibaba Cloud tháng 9/2026 nêu TDE cho **MySQL 5.6/5.7/8.0** với minor engine từ mức quy định, chủ yếu **High-availability Edition** hoặc **Cluster Edition**; service phải được phép truy cập KMS. Điểm quan trọng:

1. Trong **RDS Console → Instance → Data Security → TDE**, bật TDE theo engine/edition hỗ trợ và chọn service key hoặc CMK phù hợp.
2. **Việc bật TDE có thể khởi động lại/chuyển đổi primary instance**, gây gián đoạn ngắn; lập maintenance window và bật reconnect logic.
3. **TDE sau khi bật trên RDS MySQL không thể tắt và key đã chọn không thể thay theo tài liệu**. Không áp kết luận này cho SQL Server và các engine khác.
4. **Bảng MySQL đã tồn tại không tự được mã hóa** khi chỉ bật trạng thái TDE; cần chạy DDL riêng theo cú pháp engine.

Ví dụ với RDS MySQL **5.7/8.0 đã bật TDE**:

```sql
-- Chỉ chạy khi instance, bảng và engine đáp ứng điều kiện.
-- Thực hiện ở staging; đánh giá lock/CPU/I/O và backup trước DDL.
ALTER TABLE shopdb.orders ENCRYPTION='Y';

-- Kiểm tra thuộc tính bảng sau thao tác.
SHOW CREATE TABLE shopdb.orders;
```

Với MySQL 5.6, Alibaba Cloud dùng cú pháp `ALTER TABLE ... ENGINE=InnoDB, BLOCK_FORMAT=ENCRYPTED`. Không sao chép DDL này sang PostgreSQL, SQL Server hoặc database chưa kích hoạt TDE.

TDE bảo vệ file/bản sao dữ liệu được chọn nhưng người dùng SQL có quyền hợp lệ vẫn đọc được rows dưới dạng rõ. Không dùng TDE để thay prepared statements, database least privilege, RBAC trong ứng dụng, phân vùng VPC hay khóa kết nối.

### 6.3. Khác biệt theo engine

**RDS PostgreSQL:** TDE có điều kiện về PostgreSQL major/minor, dùng cloud disk và phiên bản có hỗ trợ. Tài liệu 2026 nêu yêu cầu PostgreSQL 10 trở lên, minor phù hợp và read-only replicas cũng phải đáp ứng điều kiện. Phạm vi mã hóa bảng/index, cú pháp và cách bật khác MySQL.

**RDS SQL Server:** TDE vận hành ở database engine SQL Server và có key hierarchy riêng (service master key, database master key, certificate/key). Một số kịch bản hỗ trợ disable TDE bằng giải mã lại database, nhưng việc này tốn CPU/I/O và có thể kéo dài; không suy rằng MySQL cũng tắt TDE được.

**PolarDB:** cũng có TDE nhưng là dịch vụ/cơ chế cấu hình theo cluster và engine. Dùng tài liệu PolarDB riêng; không dùng quy trình RDS để thao tác trực tiếp.

### 6.4. TLS cho kết nối Java Spring Boot đến RDS

Một ví dụ `application.yml` dùng **MySQL Connector/J** với mục tiêu xác minh certificate/hostname:

```yaml
spring:
  datasource:
    url: jdbc:mysql://rds-private.example.internal:3306/shopdb?sslMode=VERIFY_IDENTITY
    username: ${DB_USERNAME}
    password: ${DB_PASSWORD}
```

Đây là ví dụ minh họa: hostname là placeholder. Với RDS thật phải sử dụng **endpoint có certificate khớp**, CA/truststore đáng tin cậy và tùy chọn JDBC đúng phiên bản. `sslMode=VERIFY_IDENTITY` yêu cầu xác minh cả server identity; cấu hình sẽ lỗi nếu chứng chỉ/hostname/truststore không phù hợp. Cần thử staging trước khi bật tùy chọn ép TLS trên RDS production.

Đồng thời:

- Dùng private endpoint, IP allowlist/security group giới hạn vào workload.
- Cấp database user đúng quyền; không dùng root/admin để phục vụ request thường.
- Đọc credentials từ Secrets Manager/secret injection hoặc cơ chế triển khai phù hợp, không ghi plaintext vào repository.
- Luân chuyển credential theo quy trình không gây gián đoạn, giám sát failed login và connection errors.
- Đảm bảo backup/restore và audit của RDS theo yêu cầu tuân thủ.

## 7. Thiết kế hệ thống đơn hàng có mã hóa từng lớp

```mermaid
flowchart TB
  Web["Người dùng"] -->|"HTTPS"| ALB["ALB / API Gateway"]
  ALB --> App["Spring Boot order-service<br/>ECS/ACK"]
  App -->|"OSS API over TLS"| OSS[("OSS private bucket<br/>SSE-KMS invoices")]
  App -->|"Database TLS"| RDS[("RDS MySQL<br/>TDE hoặc disk encryption")]
  App -->|"Read/write files"| Disk[("ECS encrypted ESSD")]
  KMS["KMS key / service keys"] -. "Protect keys" .-> OSS
  KMS -. "Protect keys" .-> Disk
  KMS -. "Protect keys" .-> RDS
  Logs["ActionTrail / KMS audit / SLS / Cloud Config"] -. "Observability" .-> OSS
  Logs -. "Observability" .-> RDS
```

Với **hóa đơn** cần kiểm soát key riêng: OSS SSE-KMS, bucket private, RAM role đọc/ghi `invoices/*` và hạn chế KMS key. Với **ảnh công khai**: SSE-OSS có thể đủ cho at-rest, nhưng cần quyết định quyền tải công khai và CDN một cách độc lập. Với **disk tạm**, bật encrypted ESSD từ khi tạo instance. Với **RDS**, chọn disk encryption hay TDE dựa trên engine/version, yêu cầu backup/DR, granularity và khả năng dừng dịch vụ.

**Không có cơ chế nào thay vai trò của cơ chế khác:** TLS của ALB không bảo đảm data file trên RDS mã hóa; TDE trên RDS không bảo vệ object OSS; OSS SSE-KMS không bảo đảm application log chứa hóa đơn trên ECS disk đã mã hóa.

### 7.1. Bảng quản lý ranh giới và quyền

| Resource mẫu | Người cần sử dụng | Encryption | Quyền tối thiểu | Khôi phục |
| --- | --- | --- | --- | --- |
| `oss://shop-invoices/invoices/*` | `order-service`, bộ phận hóa đơn | SSE-KMS với CMK | OSS read/write đúng prefix + KMS access cần thiết | Download/decrypt và restore bản đã version |
| `oss://shop-images/*` | uploader, người xem được phép | SSE-OSS | Upload hạn chế, policy đọc theo nghiệp vụ | Object replication / versioning |
| `ecs-order-data` | ứng dụng trên ECS | Encrypted ESSD | Chỉ instance/role và OS principals thích hợp | Snapshot encrypted → disk test |
| `rds-shop-mysql` | order-service | TDE hoặc RDS disk encryption | DB account chỉ đủ query, key service role | DB backup/restore test |
| KMS CMK của hóa đơn | Storage service và security admin | Key governance | key-use theo workload, admin quản lý lifecycle | Key still available khi restore |

Các đường dẫn và tên trong bảng là **minh họa**, không phải tài nguyên thật. Trong môi trường sản xuất, bổ sung region, key ID, owner, retention, key state, account và ngày restore test gần nhất.

## 8. Vận hành key: quyền, rotation, deletion và audit

### 8.1. Tách nhiệm vụ

- **Application identity:** chỉ có quyền dùng object/disk/database phục vụ nghiệp vụ; nếu SSE-KMS/CMK cần thêm KMS permission, chỉ cấp mức cần thiết.
- **Key administrator:** quản lý key lifecycle, policy, rotation và dependency, không mặc nhiên được đọc toàn bộ dữ liệu nghiệp vụ.
- **Security auditor:** xem cấu hình và audit logs, không tự có quyền `kms:Decrypt` hoặc `oss:GetObject` cho mọi dữ liệu.
- **Backup operator:** đủ quyền restore tới môi trường kiểm thử và sử dụng key tương ứng theo quy trình, không có quyền xóa toàn bộ backup.

Sử dụng RAM roles hoặc STS temporary credentials thay vì AccessKey dài hạn. Với ECS CMK, ủy quyền service role `AliyunECSDiskEncryptDefaultRole` theo console; với RDS và OSS, dùng service role/permissions riêng phù hợp từng thao tác.

### 8.2. Rotation không đồng nghĩa mã hóa lại tất cả byte

Một đợt rotation có thể thay phiên bản bảo vệ DEK hoặc tạo key mới cho dữ liệu mới; việc di chuyển **dữ liệu cũ** sang key mới có thể cần re-encryption/copy theo đặc tính service. Vì vậy runbook cần ghi:

1. Key IDs và dữ liệu/tài nguyên nào đang phụ thuộc mỗi key.
2. Cách rotate hỗ trợ trong đúng service.
3. Mức độ thay đổi key trên object, snapshot, disk, DB backups và cross-region replica.
4. Ai được phép bật/tắt/revoke quyền key, change window và rollback.
5. Kết quả thử giải mã/restore sau khi rotate.

### 8.3. Cảnh báo nghiêm trọng: disable hoặc xóa CMK

KMS cho phép **schedule deletion** cho key do người dùng quản lý; key khi đã vào trạng thái chờ xóa không thể thực hiện crypto operations. Khi hoàn tất xóa key vĩnh viễn, dữ liệu dùng key đó thường không còn khả năng giải mã.

**Runbook khi thấy key có trạng thái Disabled / Pending Deletion:**

1. Đánh giá key ID, region, thay đổi do principal nào thực hiện từ ActionTrail/KMS audit.
2. Dừng các thao tác phá hủy tiếp theo, báo owner/đội vận hành.
3. Tìm toàn bộ bucket objects, disks, snapshots, images và DB/backup phụ thuộc.
4. Theo chính sách khôi phục, kích hoạt lại key hoặc hủy lịch xóa nếu còn trong khoảng cho phép và có thẩm quyền.
5. Thử một request `GetObject` SSE-KMS, mount disk snapshot và restore DB trên môi trường test.
6. Kiểm tra dữ liệu và cập nhật control/alert ngăn tái diễn.

Không thử xóa key thật để chứng minh DR; nên mô phỏng **thiếu quyền decrypt** bằng role test, để dữ liệu production không bị nguy hiểm.

## 9. Backup, replication và khả năng phục hồi

Mã hóa và sao lưu là hai mục tiêu khác nhau: bản backup chỉ có ích khi **tồn tại, toàn vẹn và giải mã/restore được**.

| Loại dữ liệu | Đầu vào backup | Bằng chứng cần có |
| --- | --- | --- |
| OSS SSE-KMS | Object hiện hành và versions cần giữ | Restore hoặc download bằng role hợp lệ; metadata và key còn hiệu lực |
| ECS encrypted disk | Snapshot, image và bản copy | Tạo disk mới, attach và so sánh hash/file |
| RDS TDE | DB backup hoặc snapshot hỗ trợ | Restore vào instance test, query thử và xác minh key |
| RDS disk encrypted | Snapshot backup theo edition/cơ chế | Tạo instance khôi phục; xem giới hạn PITR/download backup |
| Client-side encrypted object | Ciphertext + encrypted DEK metadata + key | Client decrypt và kiểm tra checksum đúng |

**Cross-region/cross-account:** không giả định key được sao chép cùng object/disk. Xem lựa chọn key tại region/account đích, quyền của người nhận và các giới hạn chia sẻ/copy. Đặc biệt, RDS MySQL TDE cross-region restore phụ thuộc loại storage; cross-region backup có thể được hỗ trợ trong khi restore ở một số cấu hình lại bị giới hạn.

**RPO/RTO:** thiết kế giá trị mục tiêu riêng cho hệ thống. Nếu key không hoạt động hoặc quyền KMS bị thu hồi, thời gian khôi phục có thể tăng nhiều hơn dự tính dù backup hoàn chỉnh.

## 10. Hiệu năng, chi phí và kiểm toán

### 10.1. Hiệu năng và gián đoạn

| Lớp | Tác động cần đo | Ví dụ rủi ro vận hành |
| --- | --- | --- |
| OSS SSE-OSS | Thời gian upload/download, request failures | Object cũ chưa mã hóa; bucket policy sai |
| OSS SSE-KMS | KMS permission, chi phí API/key, latency | `AccessDenied` do key không hoạt động |
| OSS client-side encryption | CPU, RAM, streaming, metadata size | SDK thiếu key, không giải mã sau copy |
| ECS encrypted disk | I/O và startup, snapshot restore | Disk không mount khi key không khả dụng |
| RDS disk encryption | Restart/switchover theo trạng thái instance, backup limits | Read replica và PITR không đáp ứng chính sách |
| RDS MySQL TDE | CPU, DDL trên bảng lớn, thời gian switchover | Connection timeout, DDL lock |

TDE của RDS MySQL có thể làm tăng CPU và gây chuyển đổi instance; không dùng con số overhead cố định để hứa hiệu năng. Đo p95/p99 latency, CPU, memory/I/O và thời gian kết nối lại trên staging có tải đại diện.

### 10.2. Chi phí

OSS SSE-OSS thường miễn phí phần mã hóa, nhưng OSS storage/request/transfer vẫn tính theo thông thường. OSS SSE-KMS với custom CMK hoặc KMS instance có thể phát sinh phí; default service key có chính sách phí khác. Encrypted ECS disk thường dùng cùng cách tính phí disk với disk thường, trong khi KMS key loại tự quản có thể phát sinh phí riêng theo gói. RDS disk encryption và TDE có thể không thu phụ phí riêng cho thao tác encryption nhưng vẫn có chi phí RDS capacity, backup, CPU/I/O và KMS paid key. Kiểm tra **bảng giá mới nhất theo region, edition và key type**, không suy ra miễn phí toàn bộ vì một tùy chọn "Encrypt" hiển thị giá 0.

### 10.3. Audit và phát hiện drift

- **Cloud Config:** kiểm tra bucket có default encryption phù hợp; rule `oss-default-encryption-kms` giám sát yêu cầu SSE-KMS trên bucket, nhưng **không chứng minh object cũ** đã mã hóa.
- **ActionTrail:** kiểm tra thay đổi encryption settings, IAM/RAM permissions, KMS key lifecycle, backup/snapshot sharing.
- **KMS Security Audit:** theo tính năng/gói để giám sát key access, lỗi decrypt và bất thường.
- **OSS logs / RDS audit:** liên kết hành vi đọc dữ liệu và database queries.
- **Asset inventory:** lập danh sách encryption status, key ID, region, retention, owner và ngày restore test.

Mẫu cảnh báo: bucket mới được tạo thiếu encryption policy, CMK được đặt lịch xóa, KMS permission failures tăng, RDS connection errors tăng sau bật TDE, encrypted snapshot được chia sẻ ra ngoài account không mong muốn.

## 11. Bài thực hành từng bước

### 11.1. Đầu vào

Giả sử ba resource trong **môi trường thử nghiệm**:

- OSS bucket `shop-invoices-lab` có object `invoices/sample.pdf` (file giả) và vài object cũ chưa mã hóa.
- ECS data disk `disk-order-lab` cho service import/export tạm; một disk mới và một disk cũ chưa bật encryption.
- RDS MySQL instance `rds-shop-lab` chứa bảng `shopdb.orders` giả lập, engine/version/edition được ghi rõ.

**Không dùng dữ liệu khách hàng thật hoặc KMS key production** cho lab.

### 11.2. Phần A – OSS

1. Kiểm tra region, bucket ACL/policy và encryption rule hiện tại.
2. Chọn SSE-OSS hoặc SSE-KMS theo yêu cầu key management; bật bucket default encryption bằng console/SDK.
3. Upload object mới, dùng `HeadObject` để xem `x-oss-server-side-encryption` và key ID (nếu có).
4. Chọn object upload **trước thời điểm bật rule**; chứng minh nó chưa tự thay đổi encryption.
5. Copy/re-upload object cũ theo phương án an toàn; đọc metadata lại và so checksum.
6. Thử download với role được cấp và role thiếu quyền, ghi loại lỗi cụ thể.

**Kết quả nộp:** bucket rule, metadata object mới/cũ, kết quả thử permissions, một đoạn giải thích tại sao bucket default policy không đủ làm bằng chứng toàn bộ object đã mã hóa.

### 11.3. Phần B – ECS

1. Tạo **encrypted ESSD** bằng service key hoặc CMK phù hợp region.
2. Xem thuộc tính disk `Encrypted`, key ID, type, region; attach vào ECS test và ghi file dữ liệu giả.
3. Snapshot disk, tạo encrypted disk mới từ snapshot, attach vào ECS khác hoặc volume test.
4. So sánh checksum/nội dung sau restore, ghi lại vai trò của KMS key trong quy trình.
5. Viết runbook chuyển disk cũ chưa mã hóa: snapshot → encrypted snapshot copy → encrypted disk → chuyển mount và verify.

**Kết quả nộp:** thuộc tính disk/snapshot và bằng chứng restore hoặc quy trình migration có downtime/rollback rõ ràng.

### 11.4. Phần C – RDS

1. Ghi engine version, minor version, edition, loại storage, number of read replicas và yêu cầu PITR/backup.
2. So sánh tính phù hợp của RDS disk encryption và TDE; chỉ chọn tính năng mà instance lab hỗ trợ.
3. Với TDE MySQL được hỗ trợ, bật TDE ở staging và chạy DDL mã hóa **bảng giả lập** theo đúng version.
4. Kiểm tra table/instance encryption status, kết nối Java qua TLS và thử query dữ liệu.
5. Thực hiện backup/restore theo cơ chế hỗ trợ, ghi lại giới hạn PITR/download backup nếu chọn disk encryption.
6. Đo thời gian gián đoạn, retry/reconnect và hiệu năng khi thao tác.

**Kết quả nộp:** bảng điều kiện hỗ trợ, trạng thái encryption, kết quả truy vấn và restore test.

### 11.5. Phần D – Key governance

Thiết kế bảng:

| Resource | Region | Mã hóa | Key ID/type | Ai được decrypt | Backup/key dependency | Owner |
| --- | --- | --- | --- | --- | --- | --- |
| OSS hóa đơn | ... | SSE-KMS | ... | ... | ... | ... |
| ECS disk | ... | Encrypted disk | ... | ... | ... | ... |
| RDS | ... | Disk encryption/TDE | ... | ... | ... | ... |

Nêu cách xử lý hai sự cố: **`KMS AccessDenied`** khi đọc OSS object và **CMK Pending Deletion** khi snapshot/backup vẫn phụ thuộc key. Mô tả cách tìm nguyên nhân, khôi phục quyền/trạng thái key theo đúng thẩm quyền và kiểm tra restore sau khắc phục.

### 11.6. Tiêu chí đánh giá

| Tiêu chí | Đạt khi |
| --- | --- |
| Hiểu lý thuyết | Phân biệt at-rest, in-transit, in-use, SSE-OSS, SSE-KMS, TDE, disk encryption |
| OSS | Có bằng chứng cho object mới và phương án xử lý object cũ |
| ECS | Giải thích và xác minh encrypted disk + snapshot/restore |
| Database | Lựa chọn đúng engine/edition và biết giới hạn TDE/disk encryption |
| Quản lý khóa | Biết key dependency, least privilege và rủi ro xóa CMK |
| Khôi phục | Có restore test hoặc kế hoạch restore có thể thực thi |
| Chi phí | Phân biệt phí tài nguyên chính và phí KMS/key/operations |

### 11.7. Câu hỏi tự kiểm tra

1. Vì sao bật SSE-KMS hôm nay không đủ để kết luận mọi object cũ trong bucket đều đã được mã hóa?
2. Người có quyền `GetObject` phù hợp trên bucket dùng SSE-OSS có nhận được plaintext hay không?
3. Client-side encryption khác SSE-KMS về **nơi mã hóa** và **nơi giải mã** thế nào?
4. Tại sao không thể bật encryption trực tiếp cho một ECS data disk chưa mã hóa đang tồn tại?
5. Encrypted disk và encrypted snapshot phụ thuộc KMS key ra sao khi cần restore?
6. RDS cloud disk encryption khác TDE của RDS MySQL về tầng bảo vệ và phạm vi dữ liệu như thế nào?
7. Tại sao bật TDE trên MySQL instance chưa đủ để bảo đảm mọi bảng cũ mã hóa?
8. Vì sao bắt buộc đọc giới hạn backup/PITR của RDS trước khi bật disk encryption?
9. Nếu JDBC đã bật TLS nhưng không xác minh certificate của server, còn nguy cơ gì?
10. Vì sao một backup mã hóa có thể vô dụng nếu CMK đã bị xóa?
11. Key rotation có đồng nghĩa tự động re-encrypt toàn bộ dữ liệu cũ không?
12. Cần kiểm tra gì khi copy encrypted snapshot/object sang region khác?

## 12. Sai lầm thường gặp và cách tránh

**Nhầm 1 – "Đã bật bucket encryption thì tất cả object đều encrypted".** Hãy kiểm tra object mới và object cũ. Object cũ cần copy/re-upload; với versioning cần xét cả version lịch sử.

**Nhầm 2 – "Có KMS nên không cần cấp RAM đúng quyền".** KMS bảo vệ key; OSS, ECS và RDS vẫn cần IAM/RAM, database privileges, bucket policy, private network và TLS.

**Nhầm 3 – "TDE bảo mật dữ liệu trước cả user SQL hợp lệ".** TDE bảo vệ data file ở tầng database, nhưng query đã được cấp phép nhận plaintext; chống IDOR/SQL injection và kiểm soát quyền vẫn nằm trong ứng dụng/database.

**Nhầm 4 – "Snapshot xong là chắc chắn restore được".** Nếu key mất hiệu lực, restore vẫn có thể thất bại. Cần restore test với quyền và key tương ứng.

**Nhầm 5 – "RDS và ECS disk encryption giống nhau nên quy trình như nhau".** ECS không chuyển trực tiếp disk cũ bằng một switch; RDS có thể hỗ trợ bật trên instance cũ nhưng đi kèm edition/replica/backup constraints và gián đoạn.

**Nhầm 6 – "KMS key rotation là xóa key cũ rồi tạo key mới".** Xóa key có thể phá hủy quyền giải mã đối với encrypted data keys và backup. Rotation phải theo API/lifecycle của đúng sản phẩm.

**Nhầm 7 – "TLS đúng là không cần kiểm tra hostname".** TLS thiếu server identity verification có thể không chống được kẻ giả mạo endpoint; cấu hình CA/truststore đúng.

**Nhầm 8 – "Mã hóa miễn phí toàn bộ".** Service-key có thể không thu phí, nhưng OSS/DB/storage/backup/network vẫn được tính, còn CMK/KMS trả phí tùy loại.

## 13. Tài liệu chính thức Alibaba Cloud

Các đường dẫn sau hỗ trợ kiểm chứng cách cấu hình, giới hạn theo region/edition, tính năng cập nhật và giá:

1. [OSS – Data encryption](https://www.alibabacloud.com/help/en/oss/user-guide/data-encryption/): SSE-OSS, SSE-KMS, client-side encryption và TLS.
2. [OSS – Server-side encryption](https://www.alibabacloud.com/help/en/oss/user-guide/server-side-encryption-8): quyền KMS, object cũ và bucket default.
3. [OSS – PutBucketEncryption](https://www.alibabacloud.com/help/en/oss/developer-reference/putbucketencryption): API và XML rule.
4. [OSS – Client-side encryption](https://www.alibabacloud.com/help/en/oss/user-guide/client-side-encryption): bảo vệ key và metadata khi mã hóa tại client.
5. [ECS – Disk encryption](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-overview): tạo encrypted disk, chuyển disk cũ qua snapshot/image và giới hạn.
6. [ECS – Encryption-related permissions](https://www.alibabacloud.com/help/en/ecs/user-guide/encryption-related-permissions): service key và role cho CMK.
7. [RDS – Data encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/data-encryption): TLS, TDE, cloud disk và always-confidential.
8. [RDS MySQL – Disk encryption](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-the-disk-encryption-feature-for-an-apsaradb-rds-for-mysql-instance): instance, read replica, backup/PITR và key.
9. [RDS MySQL – Configure TDE](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-mysql/configure-tde-for-an-apsaradb-rds-for-mysql-instance): điều kiện, gián đoạn và DDL bảng.
10. [RDS PostgreSQL – TDE](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-postgresql/tde/): khả năng TDE theo engine.
11. [RDS SQL Server – TDE](https://www.alibabacloud.com/help/en/rds/apsaradb-rds-for-sql-server/configure-tde-for-an-apsaradb-rds-for-sql-server-instance): bảo vệ database và disable.
12. [KMS – Cloud services integrated with KMS](https://www.alibabacloud.com/help/en/kms/key-management-service/alibaba-cloud-services-that-can-be-integrated-with-kms): key support theo service.
13. [KMS – Key management FAQ](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/key-management-faq): key deletion và mất khả năng decrypt.
14. [Cloud Config – OSS default encryption with KMS](https://www.alibabacloud.com/help/en/cloud-config/latest/oss-default-encryption-kms): đánh giá configuration drift của bucket.

**Thông điệp thực hành:** chọn mã hóa theo đúng ranh giới và loại dữ liệu, cấu hình cho **dữ liệu mới lẫn dữ liệu đã tồn tại**, kiểm chứng encryption bằng thuộc tính resource/object thật, giữ KMS key khả dụng trong suốt retention và thường xuyên thử giải mã/restore. Một cờ `Encrypted` trên console là điểm bắt đầu của kiểm soát, không phải bằng chứng đã bảo vệ toàn bộ vòng đời dữ liệu.

