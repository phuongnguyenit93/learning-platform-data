# Envelope encryption và lựa chọn khóa do khách hàng quản lý trên Alibaba Cloud

## 1. Bối cảnh và mục tiêu bài học

Trong module `CLOUD_PROVIDERS_ALIBABA`, một ứng dụng Java hoặc Spring Boot có thể chạy trên ECS, ACK hoặc serverless; lưu file trong OSS, đọc/ghi dữ liệu vào cơ sở dữ liệu trong VPC và trao đổi sự kiện với các dịch vụ khác. Đường truyền HTTPS chỉ bảo vệ dữ liệu **đang truyền**. Khi dữ liệu đã nằm trên object storage, ổ đĩa, snapshot hoặc bản sao lưu, hệ thống cần thêm bảo vệ **dữ liệu lưu trữ (encryption at rest)** cùng cơ chế quản lý khóa độc lập.

Bài học thuộc chương **Bảo vệ dữ liệu và bí mật**, tập trung vào hai quyết định:

1. **Envelope encryption (mã hóa phong bì):** dùng khóa dữ liệu (Data Encryption Key – DEK) để mã hóa nội dung ngay tại nơi xử lý, rồi dùng khóa bảo vệ khóa (Key Encryption Key – KEK) trong **Alibaba Cloud Key Management Service (KMS)** để mã hóa DEK.
2. **Lựa chọn khóa do khách hàng quản lý:** khi nào dùng khóa dịch vụ mặc định, khi nào cần customer master key (CMK) với vòng đời và chính sách riêng; cách chọn loại khóa, phân quyền, rotation, backup và chi phí.

Sau bài học, người học có thể vẽ đường đi của khóa rõ ràng, tích hợp KMS vào một luồng mã hóa Java AES-GCM, cấu hình SSE-KMS cho OSS theo chính sách, xử lý metadata và rotation đúng cách, đánh giá rủi ro khi khóa bị vô hiệu hóa/xóa và kiểm chứng giải mã qua các tình huống lỗi.

**Tình huống xuyên suốt:** ứng dụng `document-api` trên ACK nhận tài liệu người dùng, lưu bản mã vào OSS và metadata vào database trong VPC. Dữ liệu cần bảo mật theo tenant, audit được quyền dùng khóa và phục hồi được khi ứng dụng chuyển Pod. Ví dụ dưới đây giả định Java 21 và KMS instance đã được phép sử dụng; tên khóa, vùng, quyền, quota và giá chỉ là minh họa, phải kiểm tra trong tài khoản thật.

## 2. Hiểu đúng key hierarchy: KEK, DEK và CMK

### 2.1. Vì sao không mã hóa mọi tài liệu trực tiếp bằng KMS?

Dữ liệu có thể là file 100 MB, video 3 GB hoặc hàng triệu bản ghi nhỏ. Nếu truyền toàn bộ nội dung đến API `Encrypt`/`Decrypt` của KMS, ứng dụng tăng độ trễ mạng, chi phí và lượng dữ liệu đi qua dịch vụ bảo mật; các API còn có giới hạn kích thước mỗi lần gọi. **Envelope encryption** chỉ gửi một **DEK nhỏ** tới KMS; dữ liệu được mã hóa bằng thư viện mật mã tại nơi sử dụng.

| Khái niệm | Vị trí/vòng đời | Vai trò |
| --- | --- | --- |
| **Plaintext** | Chỉ xuất hiện ở thành phần có quyền xử lý dữ liệu | Dữ liệu trước mã hóa |
| **DEK plaintext** | RAM của tiến trình mã hóa/giải mã; tồn tại ngắn | Mã hóa nội dung bằng AES-256-GCM |
| **Encrypted DEK / wrapped DEK** | Lưu cạnh ciphertext và metadata | Cho phép khôi phục DEK qua KMS khi được cấp quyền |
| **KEK/CMK trong KMS** | KMS bảo vệ key material; ứng dụng tham chiếu bằng KeyId | Bọc/mở DEK, quản lý quyền và rotation |
| **Data ciphertext** | OSS, database, backup hoặc ổ đĩa | Nội dung đã mã hóa, không đọc được nếu thiếu DEK |
| **Encryption metadata** | Cùng đối tượng hoặc bảng metadata có tính toàn vẹn | Định danh KeyId, thuật toán, IV/nonce, AAD, version |

Trong thuật ngữ Alibaba Cloud, **CMK (customer master key)** là khóa chính được quản lý trong KMS. CMK có thể do khách hàng tạo/quản lý hoặc là loại khóa mặc định dùng cho dịch vụ cloud. Vì vậy không được suy rằng mọi khóa có tên "CMK" đều cho phép ứng dụng tự gọi `GenerateDataKey`. Cần phân biệt **loại key**, nơi lưu key, đối tượng được phép sử dụng và API hỗ trợ.

### 2.2. Đường đi dữ liệu khi mã hóa

```mermaid
sequenceDiagram
    autonumber
    participant App as Ứng dụng Java
    participant KMS as Alibaba Cloud KMS
    participant OSS as OSS/Database
    App->>KMS: GenerateDataKey(KeyId, 32 bytes, AAD tùy chọn)
    KMS-->>App: DEK plaintext + wrapped DEK + metadata
    Note over App: Sinh IV ngẫu nhiên, AES-256-GCM mã hóa dữ liệu tại máy
    App->>OSS: Lưu data ciphertext + wrapped DEK + IV + KeyId + metadata
    Note over App: Xóa tham chiếu/buffer DEK plaintext sớm nhất có thể
```

**Luồng giải mã:**

```mermaid
sequenceDiagram
    autonumber
    participant App as Ứng dụng Java
    participant Store as OSS/Database
    participant KMS as Alibaba Cloud KMS
    App->>Store: Đọc ciphertext + metadata
    Store-->>App: Data ciphertext, encrypted DEK, KeyId, IV, AAD...
    App->>KMS: Decrypt(encrypted DEK, key/algorithm/IV/AAD)
    KMS-->>App: DEK plaintext nếu quyền và trạng thái khóa hợp lệ
    Note over App: AES-256-GCM xác thực tag rồi giải mã dữ liệu
    App-->>App: Trả plaintext qua đường đi đã được phân quyền
```

**KMS không cần đọc plaintext tài liệu.** Nó tham gia vào việc bảo vệ **khóa dữ liệu**. Điều này giúp mã hóa khối lượng lớn mà không gửi toàn bộ file đến KMS. Ngược lại, ứng dụng vẫn là điểm mà plaintext xuất hiện và phải tự bảo vệ RAM, log, temporary files, quyền đọc đối tượng và kết quả trả về.

### 2.3. Công thức chi phí/độ trễ ở mức ý tưởng

Với mỗi tài liệu sử dụng **một DEK riêng**:

```text
Encrypt document ≈ 1 lần GenerateDataKey + mã hóa cục bộ + lưu metadata
Decrypt document ≈ 1 lần Decrypt wrapped DEK + giải mã cục bộ

Số lần KMS gọi không nhất thiết tỉ lệ với số MB dữ liệu.
Nếu mã hóa 10.000 object với DEK riêng, có thể phát sinh khoảng
10.000 lần sinh DEK và các lần unwrap khi thực sự đọc object.
```

Có thể dùng chiến lược cache DEK/unwrap trong phạm vi rất hẹp khi có yêu cầu throughput, nhưng phải cân nhắc tăng bề mặt rủi ro và chính sách TTL. **Không dùng chung một DEK cho mọi tenant hoặc toàn bộ đời ứng dụng** chỉ vì muốn giảm số API call.

## 3. Lựa chọn giữa khóa mặc định và khóa khách hàng quản lý

### 3.1. Các tùy chọn KMS liên quan

Theo mô hình KMS hiện hành, cần phân biệt:

| Phương án | Quản lý khóa và phạm vi | Thích hợp khi | Hạn chế |
| --- | --- | --- | --- |
| **SSE-OSS** | OSS quản lý toàn bộ quá trình mã hóa/khóa lưu trữ | Cần bảo vệ dữ liệu tại OSS, ít yêu cầu quản trị khóa | Không có vòng đời CMK riêng cho ứng dụng |
| **SSE-KMS bằng khóa dịch vụ mặc định** | OSS tích hợp KMS và chọn khóa mặc định do dịch vụ quản lý | Muốn bật SSE-KMS nhanh mà không tạo key riêng | Ít quyền kiểm soát chính sách/vòng đời hơn |
| **SSE-KMS bằng CMK khách hàng chọn** | Khách hàng tạo/chọn khóa KMS tương thích, OSS sử dụng theo quyền | Cần audit, phân tách quyền, thu hồi hoặc rotation theo dữ liệu | Thêm quản trị quyền, chi phí và nguy cơ mất truy cập nếu key bị disable |
| **Envelope encryption của ứng dụng** | Ứng dụng sinh DEK qua KMS, tự mã hóa; dùng software/hardware key trong KMS instance | Muốn mã hóa **trước khi** ghi OSS/database hoặc kiểm soát theo tenant/object | Phải quản metadata, mã hóa an toàn và vòng đời giải mã |
| **Customer-provided key/BYOK** | Khách hàng nhập key material hợp lệ vào KMS | Có yêu cầu nguồn gốc khóa, governance hoặc compliance | Phức tạp về key material, khả năng recovery và rotation |

**Điểm quan trọng:** loại **default service key/default CMK** của KMS chỉ phục vụ mã hóa phía các sản phẩm cloud tương ứng; **ứng dụng tự quản không thể mặc định dùng loại khóa đó cho API envelope encryption**. Theo tài liệu KMS về envelope encryption, ứng dụng tự quản cần khóa **software-protected** hoặc **hardware-protected** trong KMS instance, key specification và interface phù hợp.

### 3.2. Khi nào thực sự cần CMK do khách hàng kiểm soát?

Chọn customer-managed key khi có nhu cầu đã được xác định, chẳng hạn:

- Phân tách khóa giữa **production/staging**, tenant có quy định riêng hoặc lớp dữ liệu nhạy cảm.
- Cho phép **tách nhiệm vụ**: quản trị KMS, vận hành ứng dụng, kiểm toán và người đọc dữ liệu không cùng có toàn quyền.
- Cần chính sách riêng về **key usage**, disable, deletion protection, rotation, backup và audit.
- Quy định bắt buộc dùng **hardware-protected key/HSM**, BYOK hoặc các kiểm soát cụ thể.
- Cần bằng chứng trong ActionTrail về các thao tác sử dụng và quản trị key, theo phạm vi sự kiện được ghi.

Không tạo một CMK cho **mỗi object**: envelope encryption đã giải quyết điều này bằng **DEK riêng cho mỗi object**. Thông thường chọn CMK ở cấp ứng dụng, môi trường, domain dữ liệu hoặc tenant lớn khi cần phân tách quyền/rủi ro. Số lượng CMK nên phản ánh ranh giới quản trị, không phản ánh số file.

### 3.3. Software-protected, hardware-protected và imported key material

| Tiêu chí | Software-protected | Hardware-protected (HSM) | BYOK/imported |
| --- | --- | --- | --- |
| Mục tiêu | Độ linh hoạt và chi phí hợp lý cho nhiều ứng dụng | Bảo vệ key material bằng HSM, yêu cầu tuân thủ cao hơn | Chứng minh nguồn sinh key material do khách hàng kiểm soát |
| Vận hành | Tạo/quản lý KMS instance, access và lifecycle | Cần KMS hardware instance, quota và khả năng HSM | Cần quy trình nhập, backup và thay vật liệu khóa |
| Rotation | Có thể hỗ trợ tự động/thủ công tùy loại key | Theo loại instance/key và chính sách hỗ trợ | Một số kiểu nhập chỉ hỗ trợ thao tác thủ công |
| Chi phí | Phụ thuộc instance, key và API usage | Thường yêu cầu tài nguyên HSM và phí cao hơn | Phụ thuộc loại key/instance và vận hành bên ngoài |
| Rủi ro | Sai quyền hoặc mất key làm mất khả năng giải mã | Thêm yêu cầu quản trị và phục hồi HSM | Mất key material hoặc quy trình nhập sai có thể không phục hồi |

Không đánh giá mức độ an toàn chỉ theo nhãn “hardware” hoặc “BYOK”. Kết quả còn phụ thuộc identity, quyền, key usage audit, luồng mã hóa, xử lý plaintext trong ứng dụng và khả năng phục hồi.

## 4. Chọn mã hóa phía dịch vụ hay phía ứng dụng

### 4.1. OSS SSE-KMS: trường hợp không cần tự viết cryptography

Nếu mục tiêu chỉ là **bảo vệ dữ liệu lưu trữ trong OSS**, server-side encryption với OSS/KMS thường đơn giản và ít lỗi tích hợp hơn:

1. Chọn bucket và region phù hợp, bật default SSE-KMS hoặc đặt thuộc tính SSE-KMS theo object.
2. Nếu chọn khóa riêng, cung cấp **CMK ID** tương thích; kiểm tra IAM/RAM policy và quyền thực tế của OSS/service.
3. OSS tiếp nhận **plaintext qua HTTPS**, sau đó mã hóa trước khi lưu; khi tải xuống, OSS tự giải mã và trả plaintext cho client đã được phép.
4. Truy vấn thuộc tính response/bucket để xác nhận SSE-KMS đã áp dụng; kiểm tra thao tác CopyObject, multipart upload và workflow tạo object có giữ thuộc tính đúng hay không.

**Không nhầm SSE-KMS với mã hóa end-to-end:** OSS nhận plaintext ở server để mã hóa. Nếu yêu cầu dữ liệu rời ứng dụng **đã ở dạng ciphertext** (ví dụ dữ liệu cực nhạy cảm hoặc tenant-controlled encryption), cần mã hóa phía client trước khi upload.

Ví dụ các header OSS khi upload một object bằng SSE-KMS:

```http
PUT /reports/2026-11.pdf HTTP/1.1
Host: example-bucket.oss-ap-southeast-1.aliyuncs.com
x-oss-server-side-encryption: KMS
x-oss-server-side-encryption-key-id: <valid-cmk-id>
Authorization: <signed-request>
Content-Type: application/pdf

<binary body>
```

Đây là **mẫu mô tả header**; yêu cầu OSS thật phải được ký đúng bằng SDK hoặc công cụ chính thức. Không copy một header Authorization giả và coi đã có thể chạy. Nếu bucket đã cấu hình default SSE, không phải lần upload nào cũng cần chỉ định CMK bằng header.

### 4.2. Client-side envelope encryption trong ứng dụng

Khi cần ngăn dịch vụ lưu trữ tiếp cận plaintext hoặc mã hóa theo tenant, ứng dụng mã hóa cục bộ trước:

```text
User -> HTTPS -> Java API -> [AES-GCM plaintext -> ciphertext]
                               |
                            KMS: DEK + wrapped DEK
                               |
                 +-------------+-------------+
                 |                           |
              OSS object                metadata DB
              ciphertext                version, key-id,
                                        wrapped-DEK, IV, AAD
```

Có thể bật **SSE-KMS của OSS thêm một lớp** cho object vốn đã được mã hóa phía client; khi đó mỗi lớp có metadata, quyền và thao tác khôi phục riêng. Cần đánh giá giá trị thực tế và chi phí thay vì áp dụng hai lớp một cách tự động.

### 4.3. ECS, RDS và các dịch vụ khác

ECS disks/snapshots, RDS/PolarDB và một số dịch vụ khác tích hợp KMS cho encryption at rest. Mã hóa disk bảo vệ dữ liệu trên media do cloud quản lý nhưng **không bảo đảm dữ liệu đã mã hóa trong ứng dụng trước khi DB nhận**. Một truy vấn hợp lệ bằng identity DB vẫn có thể đọc plaintext. Tùy mục tiêu:

- **Disk/database SSE:** bảo vệ khi dữ liệu được lưu ở hạ tầng tương ứng; dịch vụ xử lý plaintext theo thiết kế của sản phẩm.
- **Application-level encryption:** cột/field/file được mã hóa trước khi lưu; tăng tính phân tách nhưng ảnh hưởng search, index, sort, migration và nghiệp vụ.
- **TLS in transit:** bắt buộc khi dữ liệu hoặc wrapped DEK đi qua mạng; không thay SSE hay client-side encryption.

## 5. Chuẩn bị KMS đúng ranh giới và danh tính

### 5.1. Key và endpoint

Đối với **ứng dụng tự quản trên ECS/ACK**, chuẩn bị:

1. Chọn **region** chứa KMS instance gần ứng dụng, cân nhắc yêu cầu residency, latency, HA/DR và kết nối VPC.
2. Chọn **software/hardware key management instance** được sản phẩm hỗ trợ, rồi tạo **symmetric key** cho AES wrapping, xác định key specification (ví dụ `Aliyun_AES_256`).
3. Bật chính sách quyền sử dụng cho đúng **một ứng dụng/môi trường**; hạn chế quyền `GenerateDataKey` và `Decrypt` trên key được phép thay vì cấp toàn bộ key hoặc quyền xóa.
4. Chọn cơ chế xác thực được SDK hỗ trợ: **RAM role/STS** qua OpenAPI hoặc **Application Access Point (AAP)** ở integration sử dụng KMS instance API. Các phiên bản tài liệu có khuyến nghị khác nhau theo API; xem documentation dành cho **gateway, SDK và authentication** đang dùng, không ghép ngẫu nhiên.
5. Kiểm tra ứng dụng có mạng và TLS hợp lệ tới endpoint KMS; bảo vệ certificate/credentials trong secret manager và không log tham số nhạy cảm.

**Tài liệu KMS theo luồng 2026 phân biệt KMS OpenAPI và KMS instance API.** Một số trang mẫu dùng KMS instance SDK và AAP; hướng tích hợp mới có thể ưu tiên Alibaba Cloud SDK + RAM role. Khi chọn API/SDK, kiểm tra kỹ **support for rotation và key versions** trong chính loại API đó thay vì mặc định hành vi giống nhau.

### 5.2. Ma trận quyền tối thiểu

| Identity | Quyền KMS điển hình | Quyền dữ liệu | Quyền tránh cấp |
| --- | --- | --- | --- |
| `document-writer` | GenerateDataKey trên CMK dùng để viết | PutObject vào bucket/namespace thuộc tenant được cấp quyền | DeleteKey, DisableKey, đọc mọi object |
| `document-reader` | Decrypt wrapped DEK đúng key và scope | GetObject cho object được phép | GenerateDataKey trên mọi key, KMS admin |
| `key-admin` | Quản lý policy, rotation, trạng thái key theo thay đổi được duyệt | Không cần đọc plaintext tài liệu | Thực hiện yêu cầu business decrypt |
| `auditor` | Read-only metadata, logs và policy | Thường không cần GetObject/plaintext | Dùng key cho cryptographic operations |
| `backup-operator` | Quyền sao lưu/khôi phục được phê duyệt | Dữ liệu backup mã hóa theo scope | Quản trị IAM và đọc dữ liệu nghiệp vụ tùy ý |

Đây là thiết kế tham khảo; **key policy, RAM policy và AAP permission policy** có phạm vi áp dụng khác nhau. Quyền dùng key **không tự cấp quyền đọc OSS object**; quyền đọc dữ liệu **không tự cấp quyền Decrypt** trong trường hợp mã hóa phía ứng dụng. Dùng hai lớp quyền cùng nhau để tránh vượt ranh giới tenant.

### 5.3. Gắn tenant và object vào AAD

AES-GCM hỗ trợ **Additional Authenticated Data (AAD)**. AAD là dữ liệu không mã hóa nhưng được xác thực cùng bản mã, giúp phát hiện kẻ tấn công tráo metadata hoặc chuyển ciphertext sang object/tenant khác. Chẳng hạn:

```text
aad = "v1|tenant:tenant-a|object:invoice-2026-0007"
```

AAD cần **ổn định**, được tạo từ dữ liệu có nguồn đáng tin và tái tạo **byte-for-byte giống nhau** khi giải mã. Không gán ngẫu nhiên AAD mới ở bước đọc. Nếu AAD chứa tên tenant hoặc ID business, giá trị đó **có thể hiện ở metadata**, không nên chứa PII hoặc bí mật.

**Tách hai IV khác nhau:**

- `wrapIv` từ **KMS GenerateDataKey**: dùng khi KMS bọc DEK bằng KEK.
- `dataIv` do **ứng dụng tự sinh**: dùng AES-GCM mã hóa dữ liệu.
  
Hai IV không thể thay thế nhau. Chúng có thể đều dài 12 byte trong AES-GCM nhưng được dùng bởi hai thao tác riêng.

## 6. Quy trình envelope encryption chi tiết

### 6.1. Sinh DEK

Trong luồng **GenerateDataKey** hiện hành của KMS, ứng dụng gửi `KeyId` và `NumberOfBytes=32` để yêu cầu DEK AES-256, có thể gửi `Aad` nếu API hỗ trợ. KMS trả:

- `Plaintext`: DEK chưa mã hóa, chỉ tồn tại trong RAM ứng dụng.
- `CiphertextBlob`: DEK được KMS bọc bằng KEK.
- `KeyId`, `Iv`, `Algorithm` và thông tin `Aad` cần cho giải mã, theo cấu trúc của API/SDK.

Lưu **encrypted DEK** và **thông số wrapping**. Tài liệu KMS nhấn mạnh phải giữ lại `CiphertextBlob`, `Iv`, `Algorithm` và `Aad` đã dùng: thiếu metadata có thể khiến không giải mã được dù CMK vẫn tồn tại.

Trong đa số trường hợp không cần gọi API KMS `Encrypt` cho file lớn; dùng DEK và thư viện AES-GCM cục bộ. Với một số trường dữ liệu rất ngắn, direct KMS encryption có thể phù hợp nhưng cần kiểm tra giới hạn dữ liệu, network cost và throughput.

### 6.2. Local AES-256-GCM

AES-GCM là **AEAD** (Authenticated Encryption with Associated Data): vừa giữ bí mật vừa kiểm tra toàn vẹn của plaintext và AAD. Thông số thường dùng:

| Thành phần | Giá trị ví dụ | Bất biến an toàn |
| --- | --- | --- |
| Thuật toán | `AES/GCM/NoPadding` | Dùng triển khai crypto chuẩn có kiểm chứng |
| DEK | 32 byte (256-bit) | Sinh ngẫu nhiên, không tự tạo từ mật khẩu đơn giản |
| `dataIv` | 12 byte ngẫu nhiên | **Không tái sử dụng nonce với cùng DEK** |
| GCM tag | 128 bit | Không giảm tag length tùy tiện |
| AAD | Byte UTF-8 có schema rõ | Khi giải mã phải trùng tuyệt đối |
| Ciphertext | `ciphertext || authentication tag` | Chỉ trả plaintext nếu tag xác thực thành công |

Một DEK **mới cho mỗi object/version** làm giảm nguy cơ reuse IV giữa các object. Khi mã hóa nhiều chunk/record dưới cùng DEK, phải có chiến lược nonce/counter không trùng trên mọi chunk, kể cả sau retry/crash; ví dụ trong bài mã hóa mỗi object bằng một `doFinal`.

### 6.3. Java 21: lớp AES-GCM nối với KMS qua adapter

Đây là ví dụ **minh họa logic mật mã cục bộ** có thể được dùng như lớp nghiệp vụ. `KmsGateway` là interface trừu tượng, phải được triển khai bằng **Alibaba Cloud SDK/API đúng phiên bản** trước khi chạy. Mục đích là phân tách logic mã hóa chuẩn với các chi tiết phiên bản SDK.

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class EnvelopeCrypto {
    private static final SecureRandom RANDOM = new SecureRandom();
    private static final Base64.Encoder B64 = Base64.getEncoder();
    private static final Base64.Decoder B64D = Base64.getDecoder();

    private static final int DATA_KEY_BYTES = 32;
    private static final int DATA_IV_BYTES = 12;
    private static final int GCM_TAG_BITS = 128;

    // Kết quả của KMS GenerateDataKey, chuyển kiểu bytes đúng theo SDK.
    public record GeneratedKey(
        String keyId,
        byte[] plaintextDek,
        byte[] wrappedDek,
        String wrapAlgorithm,
        byte[] wrapIv,
        byte[] wrapAad
    ) {}

    public interface KmsGateway {
        GeneratedKey generateDataKey(
            String keyId, int numberOfBytes, byte[] wrapAad
        ) throws Exception;

        byte[] decryptWrappedKey(
            String keyId, byte[] wrappedDek, String wrapAlgorithm,
            byte[] wrapIv, byte[] wrapAad
        ) throws Exception;
    }

    // Mọi metadata cần giải mã được lưu cùng ciphertext.
    // Các trường nhạy cảm như object/tenant vẫn phải kiểm soát truy cập.
    public record Envelope(
        int schemaVersion,
        String keyId,
        String wrapAlgorithm,
        String wrappedDekB64,
        String wrapIvB64,
        String wrapAadB64,
        String dataIvB64,
        String dataAadB64,
        String ciphertextB64
    ) {}

    public static Envelope encrypt(
        byte[] plaintext,
        String keyId,
        byte[] aad,
        KmsGateway kms
    ) throws Exception {
        // Dùng cùng AAD ở wrapping để gắn DEK với context của object.
        GeneratedKey key = kms.generateDataKey(
            keyId, DATA_KEY_BYTES, aad
        );

        byte[] dek = key.plaintextDek();
        byte[] iv = new byte[DATA_IV_BYTES];
        RANDOM.nextBytes(iv);

        try {
            if (dek == null || dek.length != DATA_KEY_BYTES) {
                throw new IllegalStateException("KMS returned invalid DEK");
            }
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                Cipher.ENCRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(GCM_TAG_BITS, iv)
            );
            cipher.updateAAD(aad);
            byte[] ciphertext = cipher.doFinal(plaintext);

            return new Envelope(
                1,
                key.keyId(), key.wrapAlgorithm(),
                B64.encodeToString(key.wrappedDek()),
                B64.encodeToString(key.wrapIv()),
                B64.encodeToString(key.wrapAad()),
                B64.encodeToString(iv),
                B64.encodeToString(aad),
                B64.encodeToString(ciphertext)
            );
        } finally {
            // Best effort: Java và JCE có thể còn các bản copy trong heap.
            if (dek != null) Arrays.fill(dek, (byte) 0);
        }
    }

    public static byte[] decrypt(
        Envelope stored,
        byte[] expectedAad,
        KmsGateway kms
    ) throws Exception {
        if (stored.schemaVersion() != 1) {
            throw new IllegalArgumentException("Unsupported envelope schema");
        }
        byte[] recordedAad = B64D.decode(stored.dataAadB64());

        // Ràng buộc object/tenant do bên gọi tin cậy xác định.
        if (!java.security.MessageDigest.isEqual(
                recordedAad, expectedAad)) {
            throw new SecurityException("AAD does not match requested object");
        }

        byte[] dek = kms.decryptWrappedKey(
            stored.keyId(),
            B64D.decode(stored.wrappedDekB64()),
            stored.wrapAlgorithm(),
            B64D.decode(stored.wrapIvB64()),
            B64D.decode(stored.wrapAadB64())
        );

        try {
            if (dek == null || dek.length != DATA_KEY_BYTES) {
                throw new SecurityException("Unwrapped DEK has wrong length");
            }
            Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
            cipher.init(
                Cipher.DECRYPT_MODE,
                new SecretKeySpec(dek, "AES"),
                new GCMParameterSpec(
                    GCM_TAG_BITS, B64D.decode(stored.dataIvB64()))
            );
            cipher.updateAAD(expectedAad);

            // AEADBadTagException nếu ciphertext/AAD/tag đã thay đổi.
            return cipher.doFinal(B64D.decode(stored.ciphertextB64()));
        } finally {
            if (dek != null) Arrays.fill(dek, (byte) 0);
        }
    }

    public static byte[] makeAad(String tenantId, String objectId) {
        // Production: chuẩn hóa/validate ID trước và dùng encoding
        // không mơ hồ (ví dụ length prefix hoặc canonical JSON).
        return ("v1|tenant:" + tenantId + "|object:" + objectId)
            .getBytes(StandardCharsets.UTF_8);
    }
}
```

**Điều kiện để tích hợp production:**

- Triển khai `KmsGateway` bằng SDK được hỗ trợ, mapping đúng `Plaintext`, `CiphertextBlob`, `Iv`, `Algorithm`, `Aad`; kiểm tra biểu diễn bytes/base64 trong **đúng SDK**.
- Đảm bảo `key.wrapAad` chính là AAD được KMS xác nhận, không tự suy đoán từ input nếu SDK có thay đổi.
- Không truyền `Envelope` raw đến người không có quyền. `wrappedDek` không phải plaintext nhưng cho phép giải mã khi đi kèm quyền KMS.
- Mẫu dùng `byte[]`, thích hợp để minh họa với file nhỏ. Với file lớn, phải chọn **authenticated streaming encryption/chunking** có hỗ trợ chính thức và schema nonce/tag rõ; không tải file nhiều GB vào heap Java.
- `MessageDigest.isEqual` so sánh byte AAD nhưng không thay kiểm tra authorization tenant trước khi gọi KMS/OSS. Đảm bảo `tenantId/objectId` được lấy từ server-side authorization context thay vì chấp nhận từ JSON không xác thực.
- Dù gọi `Arrays.fill` sau khi dùng, Java heap/JCE/provider có thể giữ bản sao DEK; đây chỉ là giảm thời gian tồn tại theo khả năng của JVM, không bảo đảm **zeroization** tuyệt đối.

### 6.4. KMS SDK adapter và vòng đời response

Pseudocode sau mô tả phần mapping; cú pháp SDK thực tế sẽ khác giữa **OpenAPI** và **instance API**, và có thể yêu cầu AAP/client key hoặc RAM role:

```text
generateDataKey(keyId, 32, wrappingAad):
    resp = KMS.GenerateDataKey(
        KeyId=keyId,
        NumberOfBytes=32,
        Aad=wrappingAad
    )
    return (
        resolvedKeyId=resp.KeyId,
        plaintextDek=resp.Plaintext,
        wrappedDek=resp.CiphertextBlob,
        wrapAlgorithm=resp.Algorithm,
        wrapIv=resp.Iv,
        wrapAad=wrappingAad
    )

decryptWrappedKey(stored):
    resp = KMS.Decrypt(
        KeyId=stored.keyId,
        CiphertextBlob=stored.wrappedDek,
        Algorithm=stored.wrapAlgorithm,
        Iv=stored.wrapIv,
        Aad=stored.wrapAad
    )
    return resp.Plaintext
```

KMS OpenAPI có thể khác KMS instance API về kiểu parameter, authentication và version semantics. Đừng dùng phương thức của một client để giải mã ciphertext được tạo theo format khác mà chưa kiểm tra tài liệu tương thích.

## 7. Thiết kế nơi lưu ciphertext và metadata

### 7.1. Tối thiểu cần lưu gì?

Một object mã hóa phía ứng dụng phải có **metadata đủ để giải mã độc lập với Pod cụ thể**:

```json
{
  "schema_version": 1,
  "object_id": "invoice-2026-0007",
  "tenant_id": "tenant-a",
  "kms_key_id": "key-example-id",
  "wrap_algorithm": "AES_GCM",
  "wrap_iv_base64": "<from-kms-response>",
  "wrap_aad_base64": "<exact-bytes-used-with-kms>",
  "wrapped_dek_base64": "<kms-ciphertext-blob>",
  "data_algorithm": "AES-256-GCM",
  "data_iv_base64": "<fresh-12-byte-iv>",
  "data_aad_base64": "<canonical-object-aad>",
  "ciphertext_location": "oss://private-bucket/encrypted/tenant-a/object-007",
  "ciphertext_checksum_sha256": "<checksum-of-ciphertext>",
  "created_at": "2026-11-29T00:00:00Z"
}
```

Đây là dữ liệu **minh họa**, không phải format JSON chính thức của KMS. Chọn lưu metadata cạnh object trong OSS hay DB theo khả năng atomically commit và cơ chế rollback. Nếu dùng hai hệ thống, chuẩn bị xử lý upload thành công nhưng DB commit thất bại (orphan object), hoặc DB commit trước khi object tồn tại.

**Mất `wrapped_dek` hoặc `wrapIv` có thể khiến bản mã không giải mã được**, dù khóa KMS vẫn còn. Backup ciphertext và metadata phải bảo toàn quan hệ giữa chúng. Ngoài SHA-256 checksum cho kiểm tra lưu trữ, **GCM authentication tag** mới là kiểm tra tính toàn vẹn mật mã của dữ liệu khi giải mã; checksum không thay authentication.

### 7.2. Chống tráo đổi ciphertext giữa tenant

Ngay cả khi mỗi object dùng một DEK, kẻ có quyền sửa metadata có thể thử đổi liên kết object. Thiết kế phòng vệ:

1. Identity đã xác thực phải được map tới `tenantId` được phép đọc.
2. Metadata object ID/tenant ID từ storage phải được đối chiếu với nguồn identity tin cậy.
3. Dùng AAD chứa context đã chuẩn hóa; khi giải mã tính lại `expectedAad` từ quyền/server state, không tin AAD từ chính file là đủ.
4. Kiểm tra GCM tag trước khi trả plaintext cho client.
5. Không hiển thị stack trace/crypto exception raw trong HTTP error vì có thể lộ thông tin nội bộ.

**Nguyên tắc:** mã hóa không thay kiểm soát quyền truy cập. Một tài khoản có `kms:Decrypt` và `oss:GetObject` rộng có thể giải mã tài liệu dù storage được mã hóa đúng cách.

## 8. Key rotation, rewrap và xóa khóa

### 8.1. Rotation của CMK khác rotation của DEK

**CMK rotation** tạo phiên bản key material mới trong KMS, giữ nguyên **KeyId**; các phiên bản cũ còn cần thiết để giải mã dữ liệu đã bọc trước đó. KMS xác định version phù hợp khi giải mã theo metadata/ciphertext và cơ chế API.

**DEK rotation** hoặc **re-encryption** thay khóa mã hóa dữ liệu của từng object. Nó không tự xảy ra chỉ vì CMK đã rotate.

| Thao tác | Điều thay đổi | Dữ liệu có cần đọc/ghi lại? |
| --- | --- | --- |
| **Rotate CMK** | Version của KEK trong KMS | Thông thường ciphertext hiện có không phải mã hóa lại ngay; KMS phải giữ version cũ |
| **Rewrap DEK** | Bọc cùng DEK bằng KEK/key version khác | Thay `wrappedDek` và metadata; không nhất thiết mã hóa lại body |
| **Re-encrypt object** | DEK mới và data ciphertext mới | Có; đọc plaintext trong vùng tin cậy rồi mã hóa/lưu lại |
| **Disable key** | Chặn cryptographic operations qua key | Dữ liệu cũ có thể không giải mã được cho đến khi enable lại |
| **Delete key** | Hủy hẳn key material sau thời gian chờ | Dữ liệu phụ thuộc vào key có thể **mất khả năng giải mã vĩnh viễn** |

Không nhầm **rotate** với **delete**. Chỉ xóa CMK sau khi đã xác định không còn dữ liệu/backup hoặc wrapped DEK nào phụ thuộc; thử **disable trước**, theo dõi ảnh hưởng, đối chiếu key association và application logs.

### 8.2. Lưu ý về SDK và key version

Các phiên bản KMS có **OpenAPI `GenerateDataKey` / `Decrypt`** và **KMS instance SDK `AdvanceGenerateDataKey` / `AdvanceDecrypt`**. Tài liệu về rotation và API có những mô tả phụ thuộc interface/phiên bản: không nên suy rằng mọi lời gọi `GenerateDataKey` qua mọi SDK **tự động** sử dụng version mới. Hãy kiểm tra rõ loại key, interface, key version và kết quả mã hóa sau rotation ở staging. Đặc biệt khi dùng BYOK/imported material, hỗ trợ rotation tự động có thể bị giới hạn.

Kiểm thử:

1. Mã hóa object `A` trước rotation và ghi `KeyId`/metadata.
2. Rotate theo khả năng của key ở staging; không xóa version cũ.
3. Mã hóa object `B` sau rotation, xác nhận version/behavior theo tài liệu của API đang dùng.
4. Giải mã cả `A` và `B` bằng cùng ứng dụng và quyền hiện tại.
5. Nếu muốn retire key cũ, lên kế hoạch **rewrap/re-encrypt** dữ liệu theo lô nhỏ có checkpoint và rollback; không xóa khóa giữa chừng.

### 8.3. Backup, DR và chia sẻ qua tài khoản/region

Đặt lịch backup theo tính năng của KMS instance/loại key và kiểm thử restore. Một KMS instance software và hardware có **phạm vi backup khác nhau**; hardware key material có thể thuộc quy trình HSM backup riêng. Không giả định backup database hoặc OSS **đã** chứa KMS key material.

Với cross-region DR hoặc cross-account, kiểm tra:

- Tài khoản/vùng nào có key, key policy/RAM/AAP và quyền truy cập hợp lệ?
- Key có thể được restore/replicate theo cơ chế được hỗ trợ hay không? Không giả định KeyId cùng tên giữa region tương đương cùng key material.
- Cần rewrap dưới key đích trước khi chuyển dữ liệu không?
- RTO/RPO ứng dụng có tính thời gian KMS khôi phục/quota/API availability?
- Nếu KEK bị mất và không có bản backup hợp lệ, backup ciphertext **không đủ** để khôi phục plaintext.

## 9. Lỗi thường gặp khi tích hợp envelope encryption

| Dấu hiệu | Nguyên nhân khả dĩ | Cách khoanh vùng |
| --- | --- | --- |
| `AccessDenied` ở `GenerateDataKey` | RAM/key policy/AAP chưa cấp quyền hoặc KeyId sai | Kiểm tra identity hiện tại, scope resource, policy và region |
| `Decrypt` thất bại dù key tồn tại | Sai `CiphertextBlob`/`Iv`/`Algorithm`/`Aad` | Đối chiếu metadata nguyên gốc và API đã tạo ciphertext |
| `AEADBadTagException` ở Java | Ciphertext, data IV hoặc AAD bị đổi; DEK không đúng | Đánh dấu integrity failure, không trả plaintext, kiểm tra object version |
| Phát hiện file bị tráo tenant | Server dùng AAD từ dữ liệu không tin cậy | Xác định tenant từ identity, tính expected AAD độc lập |
| Không giải mã sau rotation | API/SDK/version bất tương thích hoặc key bị disable | Kiểm tra key state, SDK, version và thử old/new object |
| Không giải mã sau xóa key | Key material bị hủy vĩnh viễn | Khôi phục chỉ khả thi nếu có backup key đúng và khả năng restore được hỗ trợ |
| `KMS unavailable / throttling` | Network, DNS, IAM, quota, service incident | Retry giới hạn có jitter, timeout, circuit breaker và observability |
| Ứng dụng tăng heap khi mã hóa | Đọc toàn bộ file vào `byte[]` | Streaming/chunked AEAD; backpressure và file size limits |
| File bị lộ trong log | Log plaintext, DEK, token hoặc full request | Xóa log nguy hiểm, quản lý incident, sửa logging policy |
| Chi phí KMS cao | Sinh/unwrap key quá thường xuyên hoặc không batch hợp lý | Đo calls/object, latency, cache policy và billing |
| SSE-KMS OSS trả sai key | Region/key ID/authorization không tương thích | Kiểm tra bucket region, CMK, headers và IAM/OSS permission |
| Không truy vấn được dữ liệu sau app-level encryption | DB/OSS chỉ lưu ciphertext | Thiết kế field search/index riêng, tránh giải mã toàn bộ dataset |

### 9.1. Retry không được làm mất tính toàn vẹn

Với timeout của `GenerateDataKey`, ứng dụng **không nên tiếp tục mã hóa khi chưa có DEK hợp lệ**. Khi retry, có thể nhận một DEK mới; mỗi object version cần metadata tương ứng. Với `Decrypt`, chỉ retry các lỗi transient đã phân loại (network/5xx/throttling) trong deadline; không retry vô hạn khi `InvalidCiphertext`, `AccessDenied` hoặc authentication tag sai.

Nếu ứng dụng upload ciphertext thành công nhưng DB metadata fail, cần **idempotency key/object version** và cleanup an toàn. Đừng ghi đè file trước khi đã lưu metadata giải mã tương ứng.

## 10. Tối ưu hiệu năng, chi phí và khả năng quan sát

### 10.1. Sizing và throughput

KMS call thường chỉ trao đổi DEK nhỏ, trong khi AES-GCM local có chi phí CPU/I/O phụ thuộc kích thước file. Đo riêng:

- Latency `GenerateDataKey` và `Decrypt` p50/p95/p99.
- Tỷ lệ KMS lỗi 4xx/5xx, throttling, timeout, số retry.
- Tốc độ mã hóa/giải mã MB/s, mức dùng CPU và peak memory.
- Số DEK/object, số KMS calls, cache hits (nếu có), cost per 1.000 objects.
- Lượng data stored và metadata overhead, phí OSS/DB.
- Số object không giải mã được, integrity failures và tỷ lệ key policy denial.

Giảm số lần KMS gọi bằng **caching** có thể cải thiện độ trễ nhưng tạo rủi ro: DEK plaintext sống lâu hơn, bị đọc từ memory dump hoặc bị dùng lại sai phạm vi. Không chia sẻ DEK qua nhiều tenant hay lưu vào Redis/disk ở dạng plaintext. Nếu bắt buộc cache, dùng TTL ngắn, bound theo identity/tenant, giới hạn số bản ghi, đánh giá chính sách của đội bảo mật và không bỏ check authorization.

### 10.2. Logging và audit

| Nên ghi | Không nên ghi |
| --- | --- |
| Request ID/correlation ID, key **ID** đã được phép hiển thị, region, operation, outcome | Plaintext tài liệu |
| KMS API latency, error code đã chuẩn hóa, request ID của provider | DEK plaintext |
| Object ID đã pseudonymize, tenant ID đã phân loại, schema version | API AccessKey, client key, AAP secret, headers chứa credentials |
| Rotation event, key status change, access denial, count | Ciphertext đầy đủ/wrapped DEK trong log công khai |
| Audit ActionTrail/RAM theo chính sách | Raw request body, PII và stack trace nhạy cảm |

Key ID **không phải** bí mật tương đương key material nhưng vẫn là metadata nhạy cảm về hạ tầng; chỉ dùng ở những nơi cần thiết. Giám sát dùng CloudMonitor/SLS/ActionTrail theo tính năng và region; xác minh sự kiện KMS nào được audit trước khi dùng kết quả làm bằng chứng tuân thủ.

### 10.3. Ước lượng chi phí

Không dùng một mức giá chung cho mọi KMS instance. Chi phí phụ thuộc **loại instance software/hardware, quota key/version, request volume, HSM, backup và network**, ngoài chi phí OSS/database.

Ví dụ thuần tính toán: mỗi ngày hệ thống mã hóa 100.000 object mới và giải mã trung bình mỗi object 2 lần:

```text
GenerateDataKey ≈ 100,000 calls/ngày
Decrypt         ≈ 200,000 calls/ngày
Tổng            ≈ 300,000 KMS operations/ngày
30 ngày         ≈ 9,000,000 operations/tháng
```

Con số này chưa tính retry, rotate/rewrap, cache hoặc thao tác của dịch vụ tích hợp. Lấy số API calls thực tế và bảng giá KMS của region/edition để dự trù; tính thêm chi phí data encryption phía app (CPU) và lưu ciphertext/metadata.

## 11. Quy trình triển khai an toàn trên Alibaba Cloud

### 11.1. Kiến trúc đề xuất cho `document-api`

```mermaid
flowchart TD
    C["Client HTTPS đã xác thực"] --> G["Gateway / API auth"]
    G --> A["document-api trên ACK: authorization & AES-GCM"]
    A <-->|"GenerateDataKey / Decrypt, TLS"| K["KMS instance + CMK"]
    A -->|"ciphertext + object version"| O["Private OSS bucket"]
    A -->|"metadata + wrapped DEK"| D["RDS trong VPC"]
    A --> M["SLS/CloudMonitor: metric & audit, không ghi plaintext"]
    K --> T["ActionTrail/KMS audit"]
    O --> B["Backup/replication policy"]
    D --> B
```

**Chặng ghi:**

1. Xác thực user/tenant và kiểm tra quyền tạo object.
2. Lấy context canonical và giới hạn kích thước/loại file.
3. Tạo DEK qua KMS với CMK đã được duyệt; thu đầy đủ response metadata.
4. Mã hóa AES-GCM tại ứng dụng, bảo vệ buffer plaintext và DEK.
5. Upload ciphertext sang bucket private; tạo metadata với object version và wrapped DEK theo giao dịch/idempotency.
6. Chỉ xác nhận upload thành công khi metadata và ciphertext đồng bộ; theo dõi orphan cleanup.
7. Ghi metric/trace không có dữ liệu bí mật.

**Chặng đọc:**

1. Xác thực identity và authorization đối với tenant/object.
2. Đọc metadata đã được kiểm tra, lấy ciphertext đúng object version.
3. KMS unwrap DEK với tham số chính xác.
4. Tính AAD kỳ vọng từ server-side context, xác thực AES-GCM tag và giải mã.
5. Trả dữ liệu qua TLS; không cache plaintext công khai; xóa buffer chứa dữ liệu nhạy cảm khi có thể.

### 11.2. Checklist trước production

- [ ] CMK đúng loại **software/hardware trong KMS instance** nếu dùng self-managed envelope; không dùng nhầm default service key.
- [ ] Có người sở hữu key, vùng lưu trữ, chính sách quyền RAM/AAP, alias/version, lịch rotation và deletion protection.
- [ ] Mỗi object/version có DEK và data IV đúng, AES-GCM tag/AAD được kiểm tra, metadata đầy đủ.
- [ ] Backend bảo vệ tenant và object authorization trước khi giải mã; credential được cấp qua cơ chế an toàn.
- [ ] OSS bucket private, TLS và quyền dữ liệu tối thiểu; RDS/database metadata có backup và transaction logic.
- [ ] KMS unavailable/throttling/timeouts có retry giới hạn, alert và thông báo lỗi an toàn.
- [ ] Có test disable/enable, rotation, restore/DR trên staging; không thực hiện delete key trên production để thử.
- [ ] Không log DEK/plaintext, có retention/audit và kế hoạch ứng phó lộ credential.
- [ ] Đã đo KMS call volume, CPU, memory, p95 và chi phí; có room cho ECS/ACK scale-out.

## 12. Bài thực hành và tiêu chí nghiệm thu

### Bài A — giải thích key hierarchy

Vẽ sơ đồ KEK/DEK với 3 object, mỗi object có một DEK 256-bit; một CMK dùng chung bảo vệ 3 DEK. Ghi rõ thứ gì nằm trong KMS, thứ gì nằm trong RAM ứng dụng và thứ gì được lưu trong OSS/DB. Giải thích vì sao một CMK dùng chung không đồng nghĩa cùng DEK cho các tài liệu.

### Bài B — Java AES-GCM và metadata

1. Dùng interface `KmsGateway` trong ví dụ, tạo **fake gateway chỉ dùng trong unit test** với khóa wrapping test; tuyệt đối không copy key test vào production.
2. Mã hóa một chuỗi UTF-8 dài có tiếng Việt và Unicode; giải mã phải đúng byte-for-byte.
3. Thử sửa 1 byte `ciphertext`, 1 byte `dataIv` và đổi `expectedAad`: tất cả phải thất bại an toàn.
4. Đảm bảo JSON metadata serialize/deserialize không đổi byte IV/AAD/wrapped key; test qua lần restart process.
5. Nếu có tài khoản KMS phù hợp, triển khai adapter thật dùng OpenAPI/SDK và key test trong KMS instance; xác nhận provider RequestId/latency và không log DEK.

### Bài C — SSE-KMS OSS

1. Tạo bucket test private, bật SSE-KMS với default key hoặc CMK đã được duyệt.
2. Upload một object nhỏ và kiểm tra thuộc tính SSE từ console/response.
3. Thử truy cập bằng principal không có quyền GetObject; phân biệt từ chối đọc object với từ chối KMS Decrypt.
4. So sánh SSE-KMS với ứng dụng tự mã hóa trước khi gửi: OSS có thấy plaintext ở đường nhận request hay không, ai phải quản metadata?

### Bài D — rotation và vận hành

1. Tạo object `A` trước rotation trong staging.
2. Nếu key hỗ trợ, rotate hợp lệ; tạo object `B`, giải mã cả hai.
3. Trên môi trường test, thử **disable rồi enable key** để xác minh hậu quả khi gọi Decrypt; **không xóa key đang bảo vệ dữ liệu thật**.
4. Đo p95 KMS latency, tổng operations và số lỗi; ước lượng monthly API volume từ tải dự kiến.
5. Viết runbook cho các trường hợp `AccessDenied`, sai AAD, metadata mất, API 5xx, disable key và cross-region DR.

**Đạt yêu cầu** khi người học chứng minh được ciphertext + wrapped DEK + IV/AAD/KeyId có thể giải mã sau khi restart và sau rotation theo cơ chế hỗ trợ; sai AAD/ciphertext bị từ chối; lựa chọn CMK phù hợp ứng dụng so với khóa SSE mặc định; có kế hoạch phân quyền, backup, retention, khôi phục và quản lý chi phí.

## 13. Câu hỏi ôn tập

1. Khác biệt giữa **DEK**, **KEK/CMK**, **wrapped DEK** và **data ciphertext** là gì?
2. Vì sao không gửi file 1 GB vào `KMS.Encrypt` mà dùng envelope encryption?
3. OSS SSE-KMS bảo vệ ở bước nào? Nó có thay thế client-side encryption không?
4. Default service key có thể được ứng dụng Java tự quản dùng cho mọi API envelope encryption không?
5. Đổi `dataIv` hoặc `Aad` khi giải mã GCM có hậu quả gì?
6. Tại sao cần lưu cả `CiphertextBlob`, `Iv`, `Algorithm` và `Aad` từ KMS?
7. Khi CMK rotate, ciphertext cũ có tự được mã hóa lại bằng DEK mới không?
8. Vì sao **xóa CMK** nguy hiểm hơn rotate, và vì sao backup ciphertext không đủ?
9. Hai role có `oss:GetObject` và `kms:Decrypt` riêng biệt giúp giảm rủi ro ra sao?
10. Khi traffic tăng gấp 10 trên ACK, số KMS API calls, CPU và chi phí thay đổi thế nào?

## Tài liệu tham khảo chính thức

- [Alibaba Cloud KMS — Use envelope encryption](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/use-envelope-encryption): KEK/DEK và hướng dẫn tích hợp ứng dụng.
- [KMS — GenerateDataKey](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/generatedatakey-2): `Plaintext`, `CiphertextBlob`, `Iv`, `Algorithm` và `Aad`.
- [KMS — Decrypt](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/decrypt-2): thao tác mở DEK và yêu cầu tham số phải khớp.
- [KMS — Key management types](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/overview-of-key-management): default/service keys, software/hardware CMKs và API integration.
- [KMS — Key rotation](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/configure-key-rotation): rotation policy, key versions và phạm vi hỗ trợ.
- [KMS — Manage keys](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/manage-keys-2): key state, deletion protection và scheduled deletion.
- [KMS — How KMS works with RAM](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/how-kms-works-with-ram): kiểm soát quyền API/resource.
- [KMS — Manage AAPs](https://www.alibabacloud.com/help/en/kms/key-management-service/manage-aaps-1): identity, resource scope và network rules theo SDK.
- [KMS — Backup management](https://www.alibabacloud.com/help/en/kms/key-management-service/backups): khả năng sao lưu KMS software/hardware instance.
- [OSS — Data encryption](https://www.alibabacloud.com/help/en/oss/user-guide/data-encryption/): SSE-OSS, SSE-KMS và client-side encryption.
- [OSS — Server-side encryption](https://www.alibabacloud.com/help/en/oss/user-guide/server-side-encryption-8): cách OSS tích hợp với CMK.
- [NIST SP 800-38D — Galois/Counter Mode (GCM)](https://csrc.nist.gov/pubs/sp/800/38/d/final): nguyên tắc AEAD, nonce và authentication tag.

*Bài được biên soạn theo tài liệu tham khảo đến **29/11/2026**. Trước khi triển khai production, hãy xác minh region, key/instance type, OpenAPI so với instance API, chính sách rotation, RAM/AAP permissions, quota và bảng giá hiện hành. Nội dung học thuật sẽ tiếp tục được đánh giá ở vòng Content QA của quy trình.*

