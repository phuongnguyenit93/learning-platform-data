# KMS, khóa mã hóa và phân tách quyền quản lý khóa

## 1. Mục tiêu và bối cảnh

Trong một hệ thống sử dụng **Alibaba Cloud**, dữ liệu có thể được lưu ở Object Storage Service (OSS), ApsaraDB RDS, ổ đĩa Elastic Block Storage của ECS hoặc được xử lý trong ACK, Function Compute và các dịch vụ tích hợp sự kiện. Ngay cả khi dữ liệu đã mã hóa, ứng dụng vẫn có thể bị lộ thông tin nếu người có quyền đọc dữ liệu đồng thời được phép giải mã; ngược lại, một quản trị viên vô tình xóa khóa có thể khiến dữ liệu hợp lệ không còn khả năng phục hồi.

**Key Management Service (KMS)** là dịch vụ quản lý vòng đời khóa mật mã và cung cấp các thao tác mật mã phục vụ ứng dụng hoặc dịch vụ đám mây tích hợp. KMS giúp bảo vệ, phân quyền, xoay vòng và theo dõi cách dùng khóa. Tuy nhiên, mức độ an toàn cuối cùng phụ thuộc vào việc thiết kế quyền truy cập dữ liệu, quyền sử dụng khóa, danh tính workload và quy trình vận hành.

Bài thuộc chương **Bảo vệ dữ liệu và bí mật** của module **CLOUD_PROVIDERS_ALIBABA**, gắn với việc thiết kế và vận hành hạ tầng an toàn, có thể mở rộng, giám sát được và kiểm soát chi phí. Sau bài học, người học có thể:

- Phân biệt dữ liệu gốc, **data encryption key (DEK)**, **key encryption key (KEK)**, KMS key và secret ứng dụng.
- Chọn loại khóa KMS phù hợp với SSE của dịch vụ Alibaba Cloud hoặc mã hóa do ứng dụng tự thực hiện.
- Mô tả **envelope encryption**, quy trình tạo và giải mã DEK, và metadata cần lưu để giải mã về sau.
- Thiết kế **separation of duties (SoD)**: người quản trị khóa, người sử dụng khóa, người quản trị dữ liệu, người kiểm toán và người phê duyệt xóa khóa.
- Phân biệt kiểm soát bằng **RAM policy**, **key policy** và **Application Access Point (AAP)** theo cách kết nối đến KMS.
- Xây dựng kế hoạch xoay vòng, ngừng sử dụng, khôi phục, ghi log và kiểm thử từ chối truy cập.

## 2. Mã hóa dữ liệu và quản lý khóa giải quyết vấn đề nào?

### 2.1. Mã hóa không thay thế phân quyền

Hãy xét ứng dụng Spring Boot lưu PDF hóa đơn trong một OSS bucket. Bật SSE-KMS giúp bảo vệ nội dung object khi lưu trữ. Nhưng nếu API cho phép người dùng A tải object của người dùng B, OSS vẫn có thể trả về dữ liệu đã được giải mã cho một yêu cầu hợp lệ theo IAM. Vì thế cần ít nhất ba lớp độc lập:

1. **Phân quyền nghiệp vụ:** người dùng nào được xem hóa đơn nào, tenant nào sở hữu dữ liệu nào.
2. **Phân quyền dữ liệu:** role nào được đọc/ghi bucket, object, bảng RDS hoặc backup.
3. **Phân quyền sử dụng khóa:** role nào được gọi thao tác tạo DEK, mã hóa, giải mã hoặc quản trị khóa.

Nguyên tắc là **chỉ cấp đúng quyền cần thiết** và kiểm tra những quyền không được cấp. KMS bảo vệ vật liệu khóa và kiểm soát thao tác mật mã; KMS không tự quyết định quyền sở hữu hóa đơn hoặc đơn hàng.

### 2.2. Thuật ngữ phải tách bạch

| Thuật ngữ | Vai trò | Ví dụ |
| --- | --- | --- |
| Plaintext | Dữ liệu chưa mã hóa | PDF hóa đơn, số định danh khách hàng |
| Ciphertext | Dữ liệu đã mã hóa | File mã hóa trong OSS, trường nhạy cảm đã mã hóa trong DB |
| DEK / data key | Khóa đối xứng trực tiếp mã hóa nội dung | Khóa AES-256 riêng cho một file hoặc một nhóm bản ghi |
| KEK / wrapping key | Khóa dùng để bảo vệ DEK, thường là một KMS key | KMS key của ứng dụng hóa đơn |
| Customer Master Key (**CMK**) | Khóa do khách hàng tạo và quản trị vòng đời trong KMS | Khóa CMK dành riêng cho dữ liệu hóa đơn production |
| Default key / service key | Khóa mặc định phục vụ mã hóa phía server của các dịch vụ Alibaba Cloud | Khóa mặc định mà OSS sử dụng khi bật SSE-KMS |
| Secret | Giá trị bí mật ứng dụng, không đồng nghĩa khóa KMS | Mật khẩu RDS, token bên thứ ba, API credential |
| Alias | Tên tham chiếu thuận tiện tới khóa | Alias theo ứng dụng và môi trường; phải kiểm soát quyền đổi alias |
| Key version | Phiên bản vật liệu khóa được sinh khi rotation | Các phiên bản cũ vẫn cần thiết để giải mã dữ liệu cũ |

**Mấu chốt:** người có quyền xem metadata của khóa không nhất thiết được phép dùng khóa để giải mã; người có quyền dùng khóa cũng không nên mặc định có quyền vô hiệu hóa hoặc xóa khóa. Quyền giải mã **một mình** chưa đủ đọc dữ liệu nếu principal không truy cập được ciphertext, nhưng việc kết hợp hai quyền sẽ tạo ra đường truy cập rõ ràng tới plaintext.

### 2.3. Ba mục tiêu bảo mật khi chọn khóa

- **Confidentiality:** tránh để dữ liệu bị đọc trái phép; quản lý quyền truy cập ciphertext và thao tác giải mã.
- **Integrity:** chống sửa ciphertext/metadata và kiểm tra tính toàn vẹn bằng thuật toán có xác thực như AES-GCM khi ứng dụng tự mã hóa.
- **Availability:** giữ khả năng dùng khóa khi cần; tránh mất khóa, xóa nhầm, hết hạn vật liệu khóa hoặc phụ thuộc một đường kết nối KMS duy nhất.

Quy định lưu giữ dữ liệu, vị trí region, khóa do ai sở hữu, khả năng phục hồi, giới hạn độ trễ và chi phí thao tác mật mã cũng ảnh hưởng đến thiết kế.

## 3. Chọn khóa và cơ chế mã hóa trong Alibaba Cloud KMS

Theo cách phân loại KMS hiện hành, có **default keys** phục vụ mã hóa phía server của dịch vụ tích hợp và **CMK** do khách hàng tạo để quản lý linh hoạt hơn. Đối với CMK, có thể chọn mức bảo vệ bằng phần mềm, phần cứng HSM hoặc các tùy chọn khóa bên ngoài theo phạm vi tính năng hiện có.

| Lựa chọn | Trường hợp phù hợp | Quyền kiểm soát và đánh đổi |
| --- | --- | --- |
| SSE-OSS | Cần mã hóa object tại nơi lưu, chưa có nhu cầu quản lý KMS key riêng | OSS quản lý khóa; ít thao tác vận hành nhất |
| SSE-KMS với default/service key | Cần mã hóa tại chỗ bằng khóa mặc định cho dịch vụ cloud tích hợp | Triển khai thuận tiện; quyền quản trị, thay đổi và phạm vi dùng khóa có giới hạn |
| KMS CMK bảo vệ bằng phần mềm | Cần chính sách khóa riêng, audit, rotation, mã hóa trong ứng dụng | Chủ động hơn về vòng đời và phân quyền; phát sinh chi phí instance/khóa/call |
| KMS CMK bảo vệ bằng HSM | Yêu cầu bảo vệ khóa bằng phần cứng hoặc tiêu chí tuân thủ đặc biệt | Cần cấu hình HSM/instance và cân nhắc độ sẵn sàng, chi phí |
| Khóa bên ngoài / BYOK | Tổ chức có quy trình sở hữu vật liệu khóa hoặc yêu cầu hybrid | Phải quản lý nguồn vật liệu, phụ thuộc bên ngoài, thủ tục phục hồi và khả năng tích hợp |

**Không đồng nhất các lựa chọn:** default key phục vụ mã hóa của các dịch vụ Alibaba Cloud; để ứng dụng tự gọi API mật mã và quản lý DEK, thông thường cần một **CMK thích hợp** trong KMS instance. Không nên đưa mật khẩu DB vào vị trí được thiết kế cho KMS key; muốn quản lý mật khẩu và rotation phải xem **KMS Secrets Manager** cùng với quyền đọc secret.

### 3.1. Mã hóa tại nơi lưu, trên đường truyền và tại ứng dụng

| Vị trí bảo vệ | Cơ chế thường gặp | Điều còn phải xử lý |
| --- | --- | --- |
| **At rest** trong OSS | SSE-OSS hoặc SSE-KMS | Ai được GetObject? Quyền KMS có phù hợp? Object cũ có được mã hóa chưa? |
| **At rest** của RDS/ổ đĩa | Tính năng encryption của dịch vụ, tùy loại/edition | Quyền truy vấn DB, sao lưu, snapshot, cấu hình khóa và tác động khóa bị vô hiệu hóa |
| **In transit** | HTTPS/TLS, kết nối DB qua TLS | Chứng chỉ, xác thực hai phía nếu cần, nơi kết thúc TLS |
| **Application level** | Mã hóa trường dữ liệu hoặc file bằng DEK trước khi ghi | Quản lý DEK/nonce/tag/metadata, thiết kế tìm kiếm, độ trễ và quyền giải mã |

Bật mã hóa của bucket hay DB không làm thay đổi logic **xác thực và phân quyền nghiệp vụ**. Đối với dữ liệu cần cô lập theo tenant, cân nhắc khóa hoặc chính sách khóa riêng theo nhóm dữ liệu nếu yêu cầu và chi phí cho phép.

## 4. Envelope encryption: bảo vệ dữ liệu bằng hai lớp khóa

### 4.1. Tại sao không gọi KMS để mã hóa mọi byte?

Nếu ứng dụng phải gửi toàn bộ một file nhiều megabyte tới KMS để mã hóa, khối lượng truyền, chi phí, quota và độ trễ sẽ tăng. **Envelope encryption** dùng một DEK ngẫu nhiên để mã hóa dữ liệu tại nơi xử lý, sau đó nhờ một KMS key bảo vệ DEK. KMS quản lý khóa gốc, còn ứng dụng không cần lưu DEK ở dạng rõ lâu dài.

~~~mermaid
flowchart LR
  KMS["Alibaba Cloud KMS<br/>CMK / KEK"]
  APP["Ứng dụng Spring Boot<br/>ACK / ECS / Function Compute"]
  STORE[("OSS / RDS<br/>ciphertext + wrapped DEK + metadata")]
  KMS -->|"GenerateDataKey: DEK rõ + DEK đã bọc"| APP
  APP -->|"AES-GCM mã hóa nội dung cục bộ"| STORE
  STORE -->|"Ciphertext và wrapped DEK"| APP
  APP -->|"Decrypt(wrapped DEK, tham số)"| KMS
  KMS -->|"DEK rõ sau kiểm tra quyền"| APP
  APP -->|"AES-GCM giải mã, xác minh tag"| APP
~~~

**Luồng mã hóa:**

1. Ứng dụng được xác thực gọi **GenerateDataKey** trên một CMK thích hợp, yêu cầu DEK có độ dài phù hợp (chẳng hạn 32 byte cho AES-256).
2. KMS trả về **DEK dạng rõ** để mã hóa tại ứng dụng và **DEK đã mã hóa** bằng CMK. Với giao diện API tương ứng, lưu cả thông số liên quan như thuật toán, IV và AAD cần cho việc giải mã DEK sau này.
3. Ứng dụng dùng DEK rõ với thư viện mật mã tin cậy, ví dụ **AES-256-GCM**, tự sinh nonce/IV thích hợp cho lần mã hóa nội dung, kiểm tra không tái sử dụng nonce với cùng khóa, và tạo ciphertext cùng authentication tag.
4. Ghi **ciphertext nội dung**, wrapped DEK, ID khóa KMS, metadata thuật toán, IV/nonce và tag. Không lưu DEK rõ vào database, object metadata hoặc log.
5. Giải phóng/ghi đè bản sao plaintext DEK trong bộ nhớ trong giới hạn ngôn ngữ và thư viện thực tế; giảm thời gian tồn tại của secret, không giả định garbage collection đồng nghĩa xóa an toàn.

**Luồng giải mã:**

1. Trước tiên xác thực người gọi và kiểm tra quyền đọc **đúng bản ghi/tenant**.
2. Ứng dụng tải ciphertext cùng wrapped DEK và metadata cần thiết.
3. Với danh tính được cấp quyền, gọi **Decrypt** của KMS để mở wrapped DEK.
4. Sử dụng DEK rõ và các tham số AES-GCM đã lưu để giải mã; thư viện phải kiểm tra authentication tag trước khi trả plaintext.
5. Loại bỏ DEK rõ khỏi bộ nhớ theo khả năng thực tế, và chỉ ghi log metadata cần thiết để truy vết, không ghi plaintext/DEK.

Mô hình lưu trữ khái niệm:

~~~json
{
  "schemaVersion": 1,
  "kmsKeyId": "KEY_ID",
  "kmsCiphertextDataKey": "<base64-wrapped-dek>",
  "kmsCiphertextAlgorithm": "<algorithm-returned-by-kms>",
  "kmsCiphertextIv": "<base64-iv-returned-by-kms>",
  "kmsCiphertextAad": "<aad-used-with-kms-if-applicable>",
  "dataAlgorithm": "AES-256-GCM",
  "dataNonce": "<base64-unique-nonce>",
  "dataAuthTag": "<base64-auth-tag>",
  "encryptedPayload": "<base64-ciphertext>"
}
~~~

Đây là **mô hình metadata**, không phải định dạng phản hồi cố định của mọi phiên bản KMS SDK. Với API như GenerateDataKey trên KMS 3.0, cần bảo toàn **CiphertextBlob, Iv, Algorithm và Aad** theo yêu cầu của API. Dữ liệu nhạy cảm trong AAD hoặc metadata cũng phải được bảo vệ riêng. Khi triển khai, chỉ lưu những trường thực sự cần và chuẩn hóa định dạng/phiên bản để bảo đảm tương thích lâu dài.

### 4.2. Pseudocode an toàn về mặt luồng xử lý

~~~text
function encryptInvoice(invoice, authenticatedTenant):
    assert invoice.tenantId == authenticatedTenant
    assert callerHasBusinessPermission(invoice)
    dataKey = kms.generateDataKey(keyId=INVOICE_KEY, length=32)
    try:
        nonce = secureRandomNonceForAESGCM()
        cipher, tag = aes256gcmEncrypt(
            plaintext=invoice.pdfBytes,
            key=dataKey.plaintext,
            nonce=nonce,
            aad=bindMetadata(invoice.tenantId, invoice.id)
        )
        save(cipher, tag, nonce, dataKey.encryptedKey,
             dataKey.kmsDecryptParameters, INVOICE_KEY)
    finally:
        bestEffortClear(dataKey.plaintext)

function decryptInvoice(invoiceId, caller):
    assert callerHasBusinessPermission(invoiceId)
    stored = loadCiphertextAndMetadata(invoiceId)
    dataKey = kms.decrypt(stored.encryptedKey,
                          stored.kmsDecryptParameters)
    try:
        return aes256gcmDecryptAndVerify(
            stored.cipher, stored.tag, stored.nonce,
            dataKey.plaintext, boundMetadata(invoiceId)
        )
    finally:
        bestEffortClear(dataKey.plaintext)
~~~

Pseudocode tách hai lớp metadata: **thông số dùng để KMS mở wrapped DEK** và **thông số dùng để AES-GCM mã hóa payload**. Không trộn IV của hai thao tác. Dữ liệu AAD dùng trong mã hóa và giải mã phải khớp, nếu không sẽ thất bại kiểm tra tính xác thực.

### 4.3. Khi nào ứng dụng không cần tự triển khai envelope encryption?

Nếu chỉ cần bảo vệ object trong OSS ở trạng thái lưu trữ, **SSE-KMS** thường giảm số bước mã hóa ở tầng ứng dụng: dịch vụ cloud quản lý DEK và thực hiện mã hóa/giải mã phía server. Tự triển khai application-level encryption chỉ khi mô hình đe dọa hoặc yêu cầu tuân thủ cần lớp bảo vệ bổ sung (ví dụ: bảo vệ dữ liệu khỏi người có quyền trực tiếp đọc object tại service). Cách này tăng độ phức tạp của tìm kiếm, chia sẻ, backup, rotation và phục hồi.

## 5. Phân tách quyền quản lý khóa (separation of duties)

### 5.1. Các vai trò và đường truy cập

Tổ chức nên tách **người có quyền thay đổi khóa** khỏi **người có quyền dùng khóa**, **người quản trị dữ liệu** và **người kiểm toán**. Ví dụ kiến trúc quản trị production:

| Vai trò | Được phép | Không được phép theo thiết kế |
| --- | --- | --- |
| **KMS Key Administrator** | Tạo, gán chính sách, theo dõi và quản trị vòng đời những khóa được giao | Gọi giải mã/GenerateDataKey thay cho ứng dụng, đọc dữ liệu nghiệp vụ |
| **Crypto User — ứng dụng hóa đơn** | GenerateDataKey/Decrypt chỉ trên CMK hóa đơn; thao tác OSS trên đúng bucket/prefix | Tạo/xóa/disable khóa, xem dữ liệu tenant ngoài quyền nghiệp vụ |
| **OSS/RDS Data Operator** | Quản trị dữ liệu, backup hoặc chỉ thao tác cần thiết trong môi trường phụ trách | Toàn quyền giải mã mọi CMK hoặc sửa chính sách KMS |
| **Security Auditor** | Xem inventory, trạng thái, key policy, bản ghi ActionTrail/SLS phù hợp | Thay policy, sử dụng khóa để giải mã hoặc xóa log |
| **Approver / Break-glass** | Phê duyệt thao tác rủi ro cao, khôi phục quyền khi có sự cố với kiểm soát bổ sung | Hoạt động thường trực bằng quyền quản trị tối cao |

Phân tách này phải có hiệu lực **qua tất cả cơ chế cấp quyền**, không chỉ qua tên nhóm. Một IAM/RAM policy cấp rộng có thể làm hỏng ý định phân tách đã đặt trong key policy. Người được quyền đổi key policy hoặc tag dùng để cấp quyền là nhóm có rủi ro đặc biệt cao, vì họ có thể tạo đường truy cập mới.

~~~mermaid
flowchart TB
  APPROVER["Người phê duyệt / break-glass"]
  ADMIN["Key Admin<br/>quản trị vòng đời"]
  CRYPTO["Ứng dụng<br/>thao tác mật mã"]
  DATA["Data Operator<br/>quản trị storage/DB"]
  AUD["Auditor<br/>đọc log và policy"]
  KEY[("KMS CMK<br/>invoice-prod")]
  DB[("OSS/RDS dữ liệu")]
  LOG[("ActionTrail / SLS")]
  APPROVER -.->|"duyệt thao tác rủi ro cao"| ADMIN
  ADMIN -->|"manage key, no decrypt"| KEY
  CRYPTO -->|"GenerateDataKey / Decrypt"| KEY
  CRYPTO -->|"đọc/ghi theo scope"| DB
  DATA -->|"quản trị dữ liệu được giao"| DB
  AUD -->|"review events"| LOG
  KEY -.->|"management/usage logs theo hỗ trợ"| LOG
~~~

Hãy thử đặt câu hỏi kiểm toán: nếu tài khoản ứng dụng bị chiếm, attacker có thể xóa key không? Nếu tài khoản Key Admin bị chiếm, attacker có thể đọc hóa đơn không? Nếu account có quyền xóa backup, có đủ quyền để xóa luôn key hoặc xóa log không? Câu trả lời chỉ tin cậy sau khi thử với **danh tính thật và đường truy cập thật**.

### 5.2. RAM policy, key policy và AAP không phải một cơ chế duy nhất

Trong Alibaba Cloud KMS, cơ chế ủy quyền phụ thuộc đường vào KMS:

| Cơ chế | Gắn vào đâu? | Dùng trong trường hợp nào? |
| --- | --- | --- |
| **RAM identity policy** | RAM user, group hoặc RAM role | Quy định API/action và tài nguyên KMS mà danh tính được phép gọi |
| **KMS key policy** | Một CMK trong KMS instance | Cho phép/không cho phép principal quản lý hoặc dùng chính khóa đó qua **KMS service endpoint** |
| **AAP permission policy** | Application Access Point trong KMS | Giới hạn key/secret, thao tác và nguồn truy cập khi ứng dụng dùng **KMS instance endpoint** theo cơ chế AAP |
| **OSS/RDS policy và quyền DB** | Bucket/object, DB account hoặc tài nguyên cloud khác | Quy định ai đọc/ghi ciphertext hay kết quả được dịch vụ giải mã |

Theo tài liệu KMS về **key policy** cập nhật năm 2026:

- Với RAM user/role **cùng account**, truy cập qua KMS service endpoint được **allow nếu RAM policy *hoặc* key policy cho phép**, miễn không có **explicit deny**. Đừng mặc định rằng phải đồng thời allow ở cả hai nơi.
- Với principal **khác account**, cần cả key policy của account sở hữu khóa **và** RAM policy của account bên ngoài cho phép; explicit deny vẫn có ưu tiên.
- **Key policy của KMS instance không điều khiển đường KMS instance endpoint**; đường này được đánh giá theo **AAP permission policy** tương ứng.

Vì vậy, một bản thiết kế SoD đúng phải rà soát **toàn bộ grant hiệu lực**, bao gồm policy gắn trực tiếp, group/role, trust policy, key policy, AAP/client key, role của dịch vụ và khả năng assume role. Sau mỗi thay đổi, dùng tài khoản thử nghiệm để chứng minh quyền được cấp và quyền bị từ chối.

### 5.3. Key policy có vai trò Administrator và User

Giao diện cấu hình key policy cho CMK hỗ trợ các nhóm quyền phổ biến:

- **Administrator**: quản trị key, không bao gồm thao tác mật mã trong role mặc định này.
- **User**: dùng key cho các thao tác mật mã, không bao gồm quản trị vòng đời trong role mặc định này.
- **Cross-account User**: cho danh tính ngoài account dùng các thao tác mật mã khi cấu hình cho phép.

Việc chọn role trong key policy chỉ là **một phần** của kiểm soát hiệu lực. Nếu principal cùng account vẫn được RAM cấp quyền rộng, phải thu hẹp RAM policy hoặc dùng explicit deny được thiết kế có chủ đích; không xem nhóm Administrator/User mặc định là một “hàng rào” đủ nếu tồn tại grant khác. Tránh thay đổi policy bằng tài khoản root cho công việc hằng ngày.

### 5.4. Ví dụ RAM policy chỉ cho dùng một khóa

Đoạn JSON sau là **mẫu minh họa cho RAM role ứng dụng** gọi KMS service endpoint. Thay REGION_ID, ACCOUNT_ID, KEY_ID bằng giá trị thật; kiểm tra lại API/ARN và đường truy cập trước khi triển khai:

~~~json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": [
        "kms:GenerateDataKey",
        "kms:Decrypt"
      ],
      "Resource": [
        "acs:kms:REGION_ID:ACCOUNT_ID:key/KEY_ID"
      ]
    }
  ]
}
~~~

Đây là **allowlist cho thao tác mật mã**; không cấp **kms:CreateKey**, **kms:DisableKey**, **kms:ScheduleKeyDeletion**, **kms:UpdateKeyPolicy** hay quyền giải mã trên các key khác. Với workload chỉ ghi dữ liệu, cân nhắc chỉ cấp **GenerateDataKey**; với workload chỉ đọc, cân nhắc **Decrypt**. Các SDK có thể cần thêm quyền xem metadata theo cách gọi cụ thể. Nếu ứng dụng dùng **alias**, cần xét quyền đối với tài nguyên alias tương ứng và hạn chế người được đổi alias. Không tự mở rộng mọi resource thành dấu sao để “sửa lỗi AccessDenied”.

**Lưu ý:** một RAM role có thể nhận quyền bổ sung từ policy khác. JSON trên không khẳng định principal chắc chắn không thể thực hiện thao tác còn lại. Phải kiểm tra key policy, toàn bộ RAM grant, quyền trust/assume role và đường AAP nếu có. Không dùng policy RAM làm cấu hình thay thế cho AAP khi thực tế ứng dụng dùng KMS instance endpoint.

### 5.5. Danh tính workload: ECS, ACK và Function Compute

- Với **ECS**, ưu tiên dùng instance RAM role và token ngắn hạn thay vì AccessKey cố định trong file cấu hình.
- Với **ACK**, sử dụng cơ chế liên kết danh tính Pod/service account với RAM role như **RRSA** khi phù hợp; không để nhiều Pod nhận quyền từ node role quá rộng.
- Với **Function Compute**, dùng role thực thi và quyền tối thiểu cho các dịch vụ đích; xác nhận phạm vi quyền và dạng credential theo runtime.
- Nếu dùng **KMS Instance SDK** qua instance endpoint, ứng dụng có thể sử dụng **AAP/client key** theo tài liệu phiên bản SDK. Client key là credential nhạy cảm cần bảo quản và rotation; không nhầm nó với CMK hoặc DEK.

Tách role theo **ứng dụng, môi trường và nhóm dữ liệu**: role của API production không được giải mã dữ liệu staging hoặc backup ngoài phạm vi; role CI/CD chỉ được quyền phát hành cần thiết, không mặc định có quyền dùng mọi key.

## 6. Vòng đời khóa: từ tạo đến xóa an toàn

### 6.1. Các trạng thái quan trọng

Mỗi CMK cần một mục trong **key inventory** gồm: key ID/alias, region, môi trường, loại khóa, owner, mục đích, các hệ thống phụ thuộc, mức độ dữ liệu nhạy cảm, chính sách IAM/AAP, lịch rotation, log và kế hoạch ngừng sử dụng.

| Giai đoạn | Công việc | Kiểm soát cần có |
| --- | --- | --- |
| **Tạo khóa** | Chọn loại key, region, instance/HSM nếu cần, owner và policy | Xác minh chỉ principal dự kiến được tạo và cấu hình key |
| **Kích hoạt** | Chọn workflow được phép dùng CMK | Kiểm thử sử dụng key đúng mục đích, xác nhận sai principal bị từ chối |
| **Vận hành** | Theo dõi số lần gọi, lỗi, chi phí, grant và truy vấn audit | Cảnh báo khi có gọi Decrypt bất thường hoặc policy thay đổi |
| **Rotation** | Tạo phiên bản khóa mới theo hỗ trợ từng loại key | Thử giải mã dữ liệu cũ và mã hóa dữ liệu mới; xác minh dependency |
| **Disable** | Ngừng dùng key tạm thời theo thủ tục có phê duyệt | Xác định hệ thống nào sẽ lỗi và đường rollback |
| **Schedule deletion** | Đặt lịch xóa khi bảo đảm không còn dữ liệu cần giải mã | Có bằng chứng inventory, kiểm thử phục hồi, phê duyệt và thời gian chờ |
| **Deleted** | Key đã bị xóa hẳn | Dữ liệu cần key này có thể không thể giải mã vĩnh viễn |

Không coi việc tắt key là bước “dọn dẹp” vô hại. Một key phục vụ OSS, DB, snapshot, image, dữ liệu lưu trữ lâu năm hoặc nhiều account có thể còn được dùng ở những luồng hiếm gặp như phục hồi sự cố.

### 6.2. Rotation có và không làm gì?

Đối với những key type hỗ trợ, rotation tạo **key version mới** và sử dụng version mới cho các thao tác mã hóa mới; **key ID/alias không đổi**. Các phiên bản cũ được giữ để giải mã dữ liệu đã mã hóa bằng chúng. Rotation **không đồng nghĩa với tự mã hóa lại ciphertext lịch sử**. Muốn chuyển dữ liệu cũ sang một key/key version mới, cần quy trình re-encryption hoặc migration phù hợp và có kiểm thử.

Không phải loại khóa nào cũng hỗ trợ cùng cách rotation:

- Khóa phần mềm **đối xứng do KMS tạo** hỗ trợ rotation theo lịch hoặc thủ công trong phạm vi dịch vụ hiện hành.
- Khóa dùng **imported key material**, khóa bất đối xứng và khóa bảo vệ bằng HSM có giới hạn rotation khác; cần tra cứu bảng hỗ trợ của loại khóa cụ thể.
- **Default keys** có cơ chế rotation và điều kiện dịch vụ/chi phí riêng. Không áp dụng giả định của CMK trong KMS instance cho service key mặc định.

Trong ứng dụng tự mã hóa theo envelope encryption, cần bảo đảm metadata ánh xạ đúng wrapped DEK đến key, và kiểm thử decrypt dữ liệu từ **trước và sau** rotation. Với **OSS SSE-KMS**, khi đổi khóa trong cấu hình bucket, object đã tồn tại vẫn sử dụng khóa cũ; không được xóa khóa cũ chỉ vì bucket đã trỏ sang khóa mới.

### 6.3. Disable và xóa khóa: nguy cơ mất dữ liệu vĩnh viễn

KMS yêu cầu **lên lịch xóa**, với thời gian chờ từ **7 đến 366 ngày** cho các khóa được phép xóa theo tài liệu hiện hành. Trong thời gian pending deletion, khóa không khả dụng; nếu cần có thể hủy lịch xóa trước khi hết hạn. Khi xóa hoàn tất, khóa không thể khôi phục và dữ liệu phụ thuộc có thể mất khả năng giải mã. **Service key** do dịch vụ quản lý không thuộc nhóm có thể tùy ý xóa.

Checklist an toàn trước khi lập lịch xóa:

1. Xác định tất cả bucket, object, bản ghi, snapshot, backup, ứng dụng và account đang phụ thuộc key, kể cả dữ liệu lưu trữ lâu.
2. Kiểm tra log sử dụng key; hiểu rằng **không có log gần đây không chứng minh key không còn được dùng**.
3. Dừng sử dụng key cho thao tác mã hóa mới; nếu phù hợp, thử disable trong thời gian có giám sát và khả năng khôi phục.
4. Hoàn tất migration/re-encryption cần thiết, thử khôi phục từ backup và giải mã mẫu dữ liệu thực tế.
5. Yêu cầu phê duyệt độc lập, áp dụng thời gian chờ, đặt cảnh báo cho ScheduleKeyDeletion/DisableKey/CancelKeyDeletion và ghi biên bản.

Với **BYOK/imported material**, phải quản lý riêng vòng đời vật liệu khóa bên ngoài. Nếu key bị xóa hẳn, việc nhập cùng vật liệu vào một key mới cũng không bảo đảm giải mã dữ liệu đã gắn với key ID cũ; phải xác minh phương án phục hồi và không dựa vào khả năng “tạo lại” key.

## 7. Áp dụng KMS cho OSS, RDS, ECS và ứng dụng

### 7.1. Ví dụ: bucket hóa đơn SSE-KMS với CMK riêng

Giả sử nhóm vận hành bucket **invoices-prod** lưu PDF hóa đơn và sử dụng CMK **invoice-prod-key**. Cấu hình mục tiêu:

- Bucket mặc định **private**; chặn public access tại phạm vi phù hợp; HTTPS được yêu cầu ở tầng truyền.
- Bật **SSE-KMS** dùng đúng CMK đã chọn. Kiểm tra object mới được ghi cùng header/cấu hình mã hóa mong muốn.
- **Ứng dụng phát hành hóa đơn** có quyền PutObject theo prefix, cùng quyền KMS cần cho luồng upload được hỗ trợ.
- **Ứng dụng tải hóa đơn** có quyền GetObject theo prefix và **kms:Decrypt** trên CMK tương ứng; API vẫn phải kiểm tra tenant trước khi trả file.
- **Key Admin** quản trị rotation và policy nhưng không được dùng GetObject/Decrypt thông qua role quản trị khóa.
- **Auditor** có quyền đọc sự kiện KMS và lịch sử thay đổi bucket/key, không có quyền đọc plaintext hóa đơn.

Trong SSE-KMS của OSS, quyền KMS có thể khác giữa thao tác **cấu hình bucket**, **upload** và **download**. Ví dụ tài liệu OSS nêu upload vào bucket mã hóa bằng CMK có thể cần **GenerateDataKey** và **Decrypt** cùng quyền mô tả khóa; tải object cần quyền giải mã tương ứng. Không giả định chỉ cần GetObject là đủ khi CMK policy được kiểm soát chặt.

Quan trọng: **bật hoặc đổi phương pháp mã hóa mặc định của bucket không tự mã hóa lại object đã có**. Cần rà soát object lịch sử và lập kế hoạch sao chép/rewrite theo yêu cầu dữ liệu. SSE-KMS mã hóa **nội dung object**, không mặc nhiên mã hóa metadata; tránh đặt thông tin nhạy cảm vào object key hoặc metadata.

### 7.2. Ví dụ: trường dữ liệu nhạy cảm trong RDS

Một ứng dụng có thể bật encryption-at-rest của RDS theo khả năng phiên bản dịch vụ, đồng thời mã hóa một số trường nhạy cảm tại ứng dụng bằng envelope encryption:

~~~text
HTTP caller
    |
    v
Spring Boot API -- kiểm tra authorization theo tenant
    |
    +--> KMS CMK -> GenerateDataKey / Decrypt DEK
    |
    +--> AES-GCM mã hóa/giải mã trường nhạy cảm
    |
    +--> RDS lưu ciphertext, wrapped DEK, metadata
~~~

Cần đánh giá điểm đánh đổi: mã hóa tại ứng dụng có thể làm mất khả năng tìm kiếm/sắp xếp trực tiếp trên trường; triển khai index phụ, tokenization hoặc dạng dữ liệu tìm kiếm phải được đánh giá riêng về rò rỉ thông tin. Chỉ dùng thuật toán và thư viện mật mã được duyệt, không tự thiết kế thuật toán mã hóa.

### 7.3. Phân vùng môi trường và sự cố

Một phương án dễ vận hành là **key riêng cho production và non-production**, và phân tách hơn nữa theo ứng dụng hoặc độ nhạy khi có lý do rõ ràng. Đối với hệ thống nhiều account/region, xem xét khóa, chính sách cross-account, dịch vụ hỗ trợ copy/replication, quota, chi phí và nơi dữ liệu được giải mã. Không mặc định ciphertext gắn với một key/region có thể mở được ở mọi region.

Với hệ thống event-driven, worker nhận event có thể cần quyền Decrypt dù API chính không dùng khóa; thêm worker vào inventory và kiểm thử riêng. Khi dùng autoscaling, đo lượng gọi KMS trong giờ cao điểm và giảm gọi lặp bằng thiết kế envelope encryption phù hợp, không lưu DEK plaintext vô thời hạn để tiết kiệm quota.

## 8. Audit, phát hiện bất thường và vận hành

### 8.1. Truy vết quản trị khác với truy vết thao tác mật mã

**ActionTrail** ghi các loại sự kiện quản trị KMS và một số luồng sử dụng khóa được hỗ trợ. **Simple Log Service (SLS)** được dùng cho bản ghi thao tác mật mã trong các ứng dụng tự quản lý với KMS instance và log client key khi phù hợp. Cách tra cứu phụ thuộc key type, endpoint và loại sự kiện.

Theo tài liệu KMS cập nhật năm 2026:

- **Quản lý key/secret** trong KMS instance: tra qua ActionTrail.
- **Thao tác mã hóa với cloud service tích hợp**: có thể tra qua ActionTrail theo loại sự kiện được hỗ trợ.
- **Thao tác mật mã của ứng dụng dùng KMS instance**: tra qua SLS/KMS.
- **Đọc secret**: nguồn log thay đổi theo KMS service endpoint hay KMS instance endpoint.
- Truy vấn sự kiện miễn phí trong ActionTrail thông thường có **cửa sổ 90 ngày**; log KMS trên SLS có thể có **cửa sổ 180 ngày** theo tài liệu. Nếu cần lưu lâu, cấu hình phân phối và retention phù hợp, kiểm tra chi phí.

Điều tra cần kết hợp **identity, thời điểm, key ID, API, source IP, outcome và correlation ID** của ứng dụng. Tránh đưa plaintext, token, secret hay DEK vào log. Quyền đọc hoặc xóa audit log phải được tách khỏi role ứng dụng và role vận hành dữ liệu khi có thể.

### 8.2. Các cảnh báo nên có

| Tín hiệu | Điều cần điều tra | Hành động |
| --- | --- | --- |
| Thay đổi key policy/RAM policy/AAP | Principal mới có khả năng quản trị hoặc giải mã | Review thay đổi, xác minh ticket/phê duyệt, rollback nếu trái phép |
| DisableKey hoặc ScheduleKeyDeletion | Ứng dụng có nguy cơ mất khả năng giải mã | Dừng quy trình xóa, xác minh dependency và owner |
| Decrypt tăng đột biến | Dữ liệu có thể bị đọc hàng loạt hoặc workload lỗi retry | Khoanh vùng danh tính, IP/endpoint, ứng dụng và lưu lượng |
| Lỗi access denied ở KMS tăng | Policy bị đổi, sai key/region, credential hết hạn | Kiểm tra log KMS, role, key state, AAP/client key và khôi phục cấu hình |
| Quota/QPS hoặc latency tăng | Chậm API, hệ thống hàng đợi tích tụ | Tối ưu tần suất gọi, backoff và quota trong phạm vi cho phép |
| Client key AAP sắp hết hạn | Mất khả năng truy cập KMS instance endpoint | Rotation trước hạn và kiểm thử cutover |

Khi thiết lập cảnh báo phải biết **độ phủ log thật**. Không kết luận “không có thao tác Decrypt” chỉ vì dashboard thiếu dữ liệu từ endpoint đang dùng.

### 8.3. Quy trình ứng phó khi credential bị lộ

Khi nghi ngờ role/credential truy cập KMS bị chiếm:

1. Thu thập và bảo vệ log liên quan, đối chiếu các thao tác GetObject/DB/KMS của danh tính nghi vấn.
2. Thu hồi hoặc hạn chế credential/role/client key bị lộ; xác nhận ảnh hưởng tới ứng dụng để tránh cắt dịch vụ không kiểm soát.
3. Đánh giá phạm vi dữ liệu có thể bị đọc: **quyền KMS + quyền ciphertext + quyền nghiệp vụ**.
4. Rotation, re-encryption hoặc cấp key mới nếu mô hình sự cố yêu cầu; không cho rằng rotation tự thu hồi dữ liệu plaintext đã rò rỉ.
5. Kiểm tra lại RAM policy/key policy/AAP, mã ứng dụng, pipeline và các đường giả mạo credential.
6. Ghi nhận mốc thời gian, dữ liệu bị ảnh hưởng, quyết định phục hồi và bằng chứng kiểm chứng.

## 9. Kiểm thử phân tách quyền và độ bền của khóa

Kiểm thử nên được tiến hành trong môi trường được cho phép với dữ liệu thử nghiệm, có đường rollback và owner xác nhận. Quan sát **kết quả bị từ chối** là bắt buộc, vì policy trông đúng trên giấy có thể bị một grant khác ghi đè.

| Kiểm thử | Kỳ vọng | Bằng chứng |
| --- | --- | --- |
| Ứng dụng gọi GenerateDataKey/Decrypt với CMK được cấp | Thành công và ghi log theo đường API phù hợp | Request ID, log thành công, thời điểm và role |
| Ứng dụng gọi Decrypt trên CMK của dịch vụ khác | Bị từ chối | Log AccessDenied, danh tính và policy hiệu lực |
| Ứng dụng gọi DisableKey/ScheduleKeyDeletion | Bị từ chối | Log từ chối và IAM review |
| Key Admin cố gọi Decrypt và đọc object hóa đơn | Bị từ chối theo thiết kế SoD | Kiểm thử kết hợp KMS và OSS |
| Auditor cố thay policy, đọc secret hoặc giải mã | Bị từ chối | Kết quả test/ActionTrail |
| Ứng dụng dùng một AAP khác | Không được sử dụng key ngoài scope | AAP policy + log truy cập |
| File/record mã hóa trước rotation | Giải mã được nếu key/version cũ còn khả dụng | Test data trước/sau rotation |
| Key bị disable trong bài diễn tập | Ứng dụng thất bại có kiểm soát, phục hồi được khi re-enable | Runbook, kết quả kiểm thử, thời gian phục hồi |
| Object SSE-KMS cũ sau khi đổi CMK mặc định | Vẫn cần khóa cũ hoặc re-encryption chủ động | Kiểm tra metadata/CMK và bài test tải lại |
| Xem log quản trị và crypto usage | Tìm đúng sự kiện tại nơi thực tế ghi log | Link tra cứu/timestamp/key ID, retention |

**Tiêu chí hoàn thành**: có key inventory, ma trận quyền đã được phê duyệt, bằng chứng kiểm thử allow/deny theo từng principal, tài liệu rotation/deletion, cảnh báo và runbook phục hồi. Một cấu hình chỉ được xem là đáp ứng yêu cầu khi đã kiểm tra **bằng role thực tế và endpoint thực tế**.

## 10. Bài thực hành: thiết kế KMS cho ứng dụng hóa đơn

**Bối cảnh:** doanh nghiệp vận hành Spring Boot API trên ACK, lưu hóa đơn trong OSS và thông tin đơn hàng trên RDS. API có luồng phát hành hóa đơn, luồng tải hóa đơn và một worker xử lý sự kiện. Security team muốn tách người quản trị khóa, người dùng khóa và người xem audit. Hệ thống cần rotation có kiểm soát, không mất khả năng đọc hóa đơn cũ.

Thực hiện theo trình tự:

1. **Vẽ kiến trúc:** người dùng → ALB/API → RDS/OSS; API/worker → KMS; luồng audit → ActionTrail/SLS. Ghi rõ IAM role và endpoint KMS được dùng.
2. **Chọn cơ chế:** so sánh SSE-KMS với CMK riêng và application-level envelope encryption; nói rõ dữ liệu nào cần cơ chế nào và lý do.
3. **Thiết kế khóa:** đặt tên, owner, region, environment, key type, ứng dụng phụ thuộc, alias, lịch rotation và quy trình disable/deletion.
4. **Thiết kế SoD:** lập ma trận role Key Admin, API, worker, Data Operator, Auditor, Approver; xác định quyền KMS, OSS, DB, ActionTrail/SLS và khả năng assume role.
5. **Viết chính sách:** tạo RAM policy chỉ cho API dùng CMK hóa đơn; cấu hình key policy hoặc AAP tùy endpoint; loại bỏ grant rộng và xác minh không có đường leo thang.
6. **Kiểm thử:** phát hành và tải hóa đơn đúng tenant; từ chối tải chéo tenant; từ chối Decrypt trên key khác; từ chối thao tác xóa/disable key của API; kiểm tra log quản trị và crypto usage.
7. **Diễn tập vòng đời:** tạo dữ liệu thử trước rotation, xoay key theo khả năng dịch vụ, tạo dữ liệu mới, kiểm tra decrypt cả hai; lập kế hoạch ngừng dùng key cũ mà không làm mất dữ liệu.
8. **Lập hồ sơ bàn giao:** key inventory, ảnh chụp hoặc bản trích chính sách không chứa secret, bằng chứng test, rủi ro còn lại, owner và chi phí/quota ước lượng.

### 10.1. Mẫu ma trận quyền cho bài thực hành

| Principal | Manage key | GenerateDataKey | Decrypt | OSS object | Read audit |
| --- | --- | --- | --- | --- | --- |
| Key Admin | Chỉ key được giao | Không | Không | Không | Có thể xem metadata quản trị được giao |
| API tạo hóa đơn | Không | Có trên invoice CMK | Theo luồng cần | Put/Get đúng prefix và tenant nghiệp vụ | Không |
| Worker tải/xử lý hóa đơn | Không | Nếu thực sự cần | Có trên invoice CMK | Get đúng prefix | Không |
| Data Operator | Không | Không | Không | Quản trị dữ liệu đúng phạm vi | Không |
| Auditor | Không | Không | Không | Không | Có, read-only |

Bảng này là **mục tiêu thiết kế**. Trong thực tế SSE-KMS có thể yêu cầu quyền KMS bổ sung theo thao tác OSS cụ thể; cần kiểm tra API và policy hiệu lực chứ không áp đặt một tập quyền cứng nhắc. Cũng cần kiểm soát principal có thể cấp lại quyền cho chính mình.

### 10.2. Câu hỏi kiểm tra

1. Tại sao người có quyền đọc dữ liệu OSS nhưng không có quyền giải mã CMK có thể vẫn gặp lỗi khi tải object SSE-KMS?
2. Vì sao **xoay phiên bản CMK** không đồng nghĩa tất cả object cũ đều dùng phiên bản mới?
3. Ở cùng Alibaba Cloud account, chỉ có key policy deny theo ý định nhưng RAM policy vẫn allow thì quyền được đánh giá ra sao? Explicit deny ảnh hưởng thế nào?
4. Phân biệt đường truy cập KMS service endpoint và KMS instance endpoint khi kiểm tra policy.
5. Nếu hệ thống backup dữ liệu còn giữ object được mã hóa bằng CMK cũ, có thể xóa CMK ngay sau khi đổi alias sang key mới không?
6. Khi KMS Decrypt thành công nhưng API từ chối truy cập hóa đơn khác tenant, trách nhiệm kiểm soát nào đang hoạt động?

## 11. Lỗi thiết kế thường gặp

- **Dùng một CMK và một role cho mọi ứng dụng:** phạm vi ảnh hưởng tăng mạnh khi credential bị lộ hoặc key bị disable.
- **Cấp kms:* trên mọi resource:** cho phép principal vận hành mở rộng quyền hoặc phá hủy khả năng giải mã; cần thu hẹp action/resource và rà soát điều kiện.
- **Chỉ xem key policy, bỏ qua RAM/AAP:** có thể bỏ sót grant hiệu lực do cách KMS đánh giá theo endpoint.
- **Lưu plaintext DEK hoặc mật khẩu vào log:** mã hóa trên ổ đĩa không bảo vệ dữ liệu đã xuất ra log; phải lọc và hạn chế quyền đọc log.
- **Coi rotation là re-encryption lịch sử:** dữ liệu cũ vẫn phụ thuộc key/version cũ trừ khi có migration phù hợp.
- **Xóa key theo ngày hết hạn dự án mà không kiểm tra backup:** có thể làm mất khả năng khôi phục sau sự cố nhiều tháng hoặc nhiều năm sau.
- **Bật SSE-KMS nhưng không kiểm tra quyền API và metadata:** vẫn có thể lộ dữ liệu do phân quyền bucket hoặc endpoint ứng dụng sai; object cũ và metadata cần được xét riêng.
- **Chỉ có cảnh báo mà không có owner/runbook:** không xác định được ai phải phản ứng khi key bị vô hiệu hóa hoặc client key hết hạn.

## 12. Tài liệu Alibaba Cloud tham khảo

Các đường dẫn dưới đây là tài liệu chính thức để xác minh loại khóa, phiên bản API, điều kiện theo region/edition và chính sách tại thời điểm triển khai:

1. [Understanding KMS keys — loại key và khả năng sử dụng](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/overview-of-key-management).
2. [Use envelope encryption — cách tạo, bọc và giải mã DEK](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/use-envelope-encryption).
3. [GenerateDataKey — yêu cầu và metadata của API](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/generatedatakey-2).
4. [How KMS works with RAM — điều khiển quyền theo danh tính](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/how-kms-works-with-ram).
5. [Key policy overview — quy tắc đánh giá cùng account, cross-account và endpoint](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/overview-of-key-policies).
6. [Configure a key policy — vai trò Administrator/User](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/modify-a-key-policy).
7. [Examples of custom RAM policies](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/sample-custom-permission-policies).
8. [Overview of Application Access Points](https://www.alibabacloud.com/help/en/kms/key-management-service/aap-overview).
9. [Key rotation — phiên bản khóa và phạm vi hỗ trợ](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/configure-key-rotation).
10. [Key management FAQs — disable, schedule deletion và dữ liệu phụ thuộc](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/key-management-faq).
11. [OSS server-side encryption — SSE-KMS, quyền và object cũ](https://www.alibabacloud.com/help/en/oss/user-guide/server-side-encryption-8).
12. [Query usage records for keys and secrets — ActionTrail và SLS](https://www.alibabacloud.com/help/en/kms/key-management-service/use-cases/query-usage-records-for-kms-keys-and-secrets).

**Kết quả mong đợi:** học viên không chỉ bật được SSE-KMS mà còn chứng minh được **ai quản trị khóa, ai được phép giải mã, khóa nào đang bảo vệ dữ liệu nào, điều gì xảy ra sau rotation/disable và làm sao phục hồi khi có sự cố**. Thiết kế KMS chỉ hoàn chỉnh khi quyền sử dụng dữ liệu và quyền sử dụng khóa được kiểm chứng độc lập, cùng với vòng đời và trách nhiệm vận hành rõ ràng.
