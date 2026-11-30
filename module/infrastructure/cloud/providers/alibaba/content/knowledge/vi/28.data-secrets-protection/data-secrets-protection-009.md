# Quản lý quyền giải mã và kiểm toán sử dụng khóa trên Alibaba Cloud

## 1. Mục tiêu học tập và tình huống thực tế

Mã hóa bảo vệ dữ liệu ở trạng thái lưu trữ và trong quá trình xử lý theo thiết kế. Nhưng một hệ thống sử dụng mã hóa vẫn có thể làm lộ dữ liệu nếu ứng dụng hoặc danh tính không có thẩm quyền được phép gọi API **giải mã**. Vì vậy, quản trị khóa không dừng ở việc tạo khóa và bật mã hóa. Cần trả lời được **ai có quyền giải mã dữ liệu nào, qua đường nào, vào thời điểm nào, có bằng chứng nào cho việc sử dụng khóa và làm sao thu hồi quyền an toàn**.

Trong chương **Bảo vệ dữ liệu và bí mật** của module `CLOUD_PROVIDERS_ALIBABA`, bài học kết nối **Key Management Service (KMS)**, **Resource Access Management (RAM)**, **Application Access Point (AAP)**, **ActionTrail**, **Simple Log Service (SLS)** và các dịch vụ dữ liệu như OSS, RDS, ECS, ACK. Đây là nền tảng để xây dựng ứng dụng trên Alibaba Cloud an toàn, có khả năng vận hành, kiểm toán và kiểm soát chi phí.

Tình huống xuyên suốt: hệ thống Spring Boot `billing-api` chạy trên ACK lưu hóa đơn ở OSS. Nội dung hóa đơn được mã hóa bằng data key, còn data key được bảo vệ bằng KMS key. Chỉ workload được phê duyệt mới có quyền giải mã. Nhóm bảo mật cần phát hiện bất kỳ lần gọi `Decrypt` bất thường hoặc thay đổi quyền sử dụng khóa. Ví dụ dùng tên tài nguyên và tài khoản giả định, không cung cấp credential thật.

Sau bài học, người học có thể:

1. Phân biệt KMS key, key version, data key (DEK), encryption context, secret và bản mã.
2. Thiết kế quyền `Encrypt`, `Decrypt`, `GenerateDataKey`, `ReEncrypt` theo nguyên tắc **least privilege** và **separation of duties**.
3. Phân biệt mô hình phân quyền RAM/key policy trên KMS service endpoint với AAP policy trên KMS instance endpoint.
4. Thiết kế luồng **envelope encryption** và bảo vệ vòng đời plaintext DEK trong ứng dụng Java.
5. Thu thập, tra cứu, cảnh báo và lưu giữ bằng chứng truy cập khóa qua ActionTrail và audit log thích hợp.
6. Kiểm thử truy cập hợp lệ, bị từ chối, rotation, thu hồi quyền và tác động tới dữ liệu cũ.

## 2. Phân biệt khóa, dữ liệu và quyền sử dụng khóa

| Khái niệm | Vai trò | Lưu ý bảo mật |
| --- | --- | --- |
| **KMS key / CMK** | Khóa gốc do KMS quản lý để bảo vệ dữ liệu hoặc data key | Quyền dùng khóa cần hạn chế theo danh tính, tài nguyên và ngữ cảnh |
| **Key ID** | Danh tính của khóa trong KMS | Key ID không phải một bí mật và không thay thế kiểm soát quyền |
| **Key version** | Phiên bản vật liệu khóa được dùng cho thao tác mật mã | Rotation tạo phiên bản mới theo khả năng loại khóa; bản mã cũ có thể cần phiên bản cũ |
| **DEK (data encryption key)** | Khóa dùng để mã hóa dữ liệu nghiệp vụ thực tế | Chỉ được xuất hiện ở dạng plaintext trong phạm vi xử lý cần thiết; không ghi log |
| **Encrypted DEK** | DEK được bọc/mã hóa bằng KMS key | Có thể lưu cạnh ciphertext để giải mã về sau, nhưng không tự cấp quyền giải mã |
| **Encryption context** | Cặp key/value ràng buộc vào thao tác mã hóa đối xứng ở API hỗ trợ | Là metadata xác thực bổ sung; không phải nơi chứa secret hoặc PII |
| **Secret (Secrets Manager)** | Giá trị nhạy cảm như mật khẩu DB, API token, credential | `GetSecretValue` là đường truy cập khác với trực tiếp `kms:Decrypt` |
| **RAM role / AAP ClientKey** | Danh tính và cơ chế cấp quyền gọi KMS | Cần phân biệt mô hình xác thực của endpoint được dùng |

Mã hóa đối xứng và bất đối xứng có loại khóa cùng API khác nhau. Ví dụ `kms:Decrypt` dành cho luồng giải mã đối xứng tương ứng; giải mã bất đối xứng có `kms:AsymmetricDecrypt`. Không áp `Decrypt` đối xứng lên mọi khóa hoặc giả định khóa dùng để ký số cũng cho phép giải mã.

### 2.1. Envelope encryption

Thay vì gửi toàn bộ hóa đơn lớn qua KMS để mã hóa trực tiếp, ứng dụng có thể dùng **envelope encryption**:

```mermaid
sequenceDiagram
    participant A as billing-api
    participant K as Alibaba Cloud KMS
    participant O as OSS
    A->>K: GenerateDataKey (KMS key, context)
    K-->>A: plaintext DEK + encrypted DEK
    A->>A: Mã hóa hóa đơn bằng DEK, tạo nonce/IV và auth tag
    A->>O: Lưu ciphertext + encrypted DEK + metadata
    A->>A: Hủy tham chiếu plaintext DEK và buffer nhạy cảm sớm nhất có thể
    Note over A,O: Khi cần đọc hóa đơn
    A->>O: Đọc ciphertext + encrypted DEK + metadata
    O-->>A: Dữ liệu đã mã hóa
    A->>K: Decrypt (encrypted DEK, context tương ứng)
    K-->>A: plaintext DEK nếu được phép
    A->>A: Giải mã & xác minh authentication tag
```

Các lợi ích: KMS key không cần rời khỏi KMS trong mô hình thông thường; mỗi object có thể dùng DEK riêng; dữ liệu lớn được xử lý bằng mã hóa cục bộ. Điểm nguy hiểm: **KMS trả về plaintext DEK cho caller có quyền**, vì vậy người gọi phải bảo vệ DEK trong bộ nhớ, không lưu vào file tạm/heap dump/log và hạn chế tuổi thọ của buffer. Với ngôn ngữ Java, việc xóa hết mọi bản sao khỏi heap không thể bảo đảm tuyệt đối, nhất là khi dùng `String`; ưu tiên API hỗ trợ `byte[]`/buffer có thể dọn và giảm số bản sao.

Với thuật toán AEAD như AES-GCM, lưu nonce/IV và authentication tag đúng cách, không tái sử dụng nonce với cùng DEK. Encryption context mà KMS dùng để bọc DEK là một phần khác với AAD được thư viện mã hóa dữ liệu sử dụng; nếu muốn ràng buộc tenant/document ở cả hai tầng, phải thiết kế và truyền các giá trị tương thích rõ ràng.

### 2.2. Tại sao ciphertext không tự bảo vệ dữ liệu?

Giả sử một RAM role có `kms:Decrypt` trên mọi khóa và quyền đọc mọi object OSS. Nếu credential của role bị lộ, kẻ tấn công có thể lấy encrypted DEK rồi gọi KMS để giải mã. Cần giới hạn **đồng thời**: khả năng đọc ciphertext, quyền gọi KMS, khóa cụ thể, ngữ cảnh phù hợp và quyền trong ứng dụng. Mã hóa at rest chỉ có ý nghĩa khi các đường cấp quyền giải mã được kiểm soát.

## 3. Xác định ranh giới và luồng truy cập trước khi cấp quyền

```mermaid
flowchart LR
    U[User đã xác thực] --> G[API Gateway / Spring Security]
    G --> P[billing-api được ủy quyền]
    P -->|Đọc ciphertext| O[(OSS: hóa đơn)]
    P -->|Decrypt encrypted DEK| K[Alibaba Cloud KMS]
    K -->|Plaintext DEK nếu được phép| P
    K -. sự kiện / audit .-> T[ActionTrail và KMS instance audit]
    T --> S[SLS / OSS audit archive]
    X[Workload ngoài phạm vi] -. bị từ chối .-> K
    Y[Quản trị khóa] -->|Quản trị policy / rotation| K
```

Một quyền giải mã chỉ nên được cấp sau khi trả lời tối thiểu:

| Câu hỏi | Ví dụ với `billing-api` |
| --- | --- |
| Ai yêu cầu? | RAM role hoặc AAP dành riêng cho production `billing-api` |
| Khóa nào? | KMS key chuyên dùng cho hóa đơn production |
| Hành động nào? | `Decrypt` để đọc; `GenerateDataKey` cho luồng ghi nếu cần |
| Dữ liệu nào? | Chỉ encrypted DEK gắn với tenant/tài liệu đã được ứng dụng cho phép |
| Từ đâu? | Workload private được phê duyệt; endpoint và mạng phù hợp |
| Ai quản lý khóa? | Vai trò quản trị khác với vai trò ứng dụng giải mã |
| Chứng cứ? | ActionTrail/audit log, log ứng dụng đã redaction, correlation ID |
| Khi có sự cố? | Thu hồi vai trò, vô hiệu credential/AAP, cô lập workload và điều tra lịch sử |

Lưu ý **tenant trong JWT và tenant của KMS là hai cấp quyền khác nhau**. RAM role không tự kiểm tra quyền người dùng cuối đối với invoice. Spring Boot vẫn phải xác thực principal, kiểm tra membership tenant và quyền đối tượng trước khi truy xuất OSS/KMS.

## 4. Phân quyền trên KMS service endpoint: RAM và key policy

Alibaba Cloud KMS hỗ trợ kiểm soát quyền theo hành động như `kms:Encrypt`, `kms:Decrypt`, `kms:GenerateDataKey`, `kms:ReEncryptFrom`, `kms:ReEncryptTo` và quyền quản trị. **RAM policy** là chính sách dựa trên danh tính; **key policy** là chính sách gắn với chính khóa KMS trong KMS instance. Chúng tác động ở những lớp khác nhau và phải xem đồng thời khi đánh giá quyền thực tế.

Theo tài liệu Alibaba Cloud, **key policy áp dụng khi truy cập khóa qua KMS service endpoint**. Khi ứng dụng sử dụng **KMS instance endpoint**, cơ chế cho phép truy cập khóa nằm ở **AAP permission policy** tương ứng. Không lấy kết quả kiểm tra RAM/key policy của một endpoint rồi mặc định kết quả ấy đúng cho endpoint kia.

### 4.1. Ma trận vai trò tối thiểu

| Vai trò | Quyền ví dụ | Không nên cấp |
| --- | --- | --- |
| `billing-writer` | `GenerateDataKey`, có thể `Encrypt` nếu use case cần | `Decrypt` nếu không có nghiệp vụ đọc; `ScheduleKeyDeletion` |
| `billing-reader` | `Decrypt` trên đúng key cần đọc | `CreateKey`, `DisableKey`, `PutKeyPolicy` và quyền admin rộng |
| `key-security-admin` | Quản lý policy, rotation, metadata theo quy trình | Quyền giải mã dữ liệu nghiệp vụ thường xuyên |
| `auditor` | Xem metadata cần thiết và audit trail | `Decrypt`, `GenerateDataKey`, đọc plaintext secret |
| `ci-deployer` | Quyền deploy cấu hình theo môi trường và thời điểm | Quyền vĩnh viễn giải mã dữ liệu production |

Phân tách **quản trị khóa** và **sử dụng khóa** giảm tác động khi một danh tính bị lộ. Trong vận hành thật phải xem cả quyền ngầm định qua role chaining, policy khác, resource policy và đường cross-account; chỉ xem một policy riêng có thể bỏ sót quyền hiệu lực.

### 4.2. Ví dụ RAM custom policy giới hạn `Decrypt`

Mẫu sau minh họa permission của **RAM role dùng KMS service API**, được gắn với một khóa cụ thể. Các placeholder phải được thay bằng region, account và key ID thật; chính sách này chỉ là một phần của hệ thống phân quyền.

```json
{
  "Version": "1",
  "Statement": [
    {
      "Effect": "Allow",
      "Action": ["kms:Decrypt"],
      "Resource": [
        "acs:kms:ap-southeast-1:<ACCOUNT_ID>:key/<KEY_ID>"
      ]
    }
  ]
}
```

Ví dụ này chỉ cho phép **hành động giải mã trên một key** theo RAM; không bảo đảm ứng dụng không thể đọc dữ liệu tenant khác nếu toàn bộ encrypted DEK được đưa cho role. Phải kết hợp authorization ứng dụng và chính sách key/AAP phù hợp. Không cấp `Resource: "*"` hoặc `kms:*` cho workload nếu có thể thu hẹp xuống ARN và hành động cần thiết.

Khi dùng **cross-account**, cần đồng thời kiểm tra trust của RAM role, resource/key policy cho danh tính ở account còn lại và RAM permissions phía caller. Khóa của tài khoản A không tự cấp quyền cho tài khoản B chỉ vì B biết Key ID.

### 4.3. Encryption context để ràng buộc ngữ cảnh

Với các thao tác mã hóa đối xứng hỗ trợ `EncryptionContext`, ứng dụng có thể gửi metadata như:

```json
{
  "application": "billing-api",
  "environment": "prod",
  "tenant": "alpha",
  "purpose": "invoice-dek"
}
```

Khi giải mã, phải cung cấp context tương ứng với thao tác mã hóa ban đầu theo yêu cầu của API. KMS còn hỗ trợ điều kiện policy theo `kms:EncryptionContext:<key>` hoặc các context key được hỗ trợ để hạn chế thao tác nếu request không có context như mong đợi. Ví dụ, quyền chỉ có hiệu lực khi `environment=prod` có thể là một lớp bảo vệ bổ sung.

**Hai giới hạn cần hiểu:**

1. Encryption context là **thông tin do caller cung cấp**, không phải bằng chứng caller sở hữu tenant đó. Nếu vai trò có quyền rộng và có thể tự chọn `tenant=beta`, policy chỉ kiểm tra context không đủ để ngăn truy cập chéo tenant. Cần chia key/role theo ranh giới phù hợp hoặc thêm kiểm soát đối tượng độc lập.
2. Encryption context **không dùng chứa bí mật**. Các cặp key/value cần được coi là metadata có thể xuất hiện trong request metadata hoặc hệ thống quan sát theo cách dịch vụ xử lý; không đưa mật khẩu, token, dữ liệu định danh nhạy cảm vào context.

Không thay đổi context tùy tiện sau khi đã mã hóa hàng triệu bản ghi mà không lập kế hoạch tương thích: việc giải mã dữ liệu cũ có thể thất bại nếu ứng dụng không còn tái tạo được context phù hợp.

## 5. KMS instance endpoint: AAP, ClientKey và quyền chuyên dụng

Với ứng dụng tự quản lý truy cập **KMS instance endpoint**, Alibaba Cloud cung cấp **Application Access Point (AAP)** cùng cơ chế xác thực như ClientKey theo cấu hình SDK. Ở đường này, quyền sử dụng khóa phụ thuộc **AAP permission policy** và phạm vi tài nguyên mà AAP được phép truy cập; đây là cơ chế cần kiểm tra ngoài các quyền quản trị để tạo/cập nhật AAP.

```mermaid
flowchart LR
    A[Spring Boot app] -->|ClientKey / nhận dạng ứng dụng| B[AAP]
    B --> C{Permission policy}
    C -->|RBAC + resource + network allow| D[KMS instance endpoint]
    C -->|không có quyền| E[Forbidden / NoPermission]
    D --> F[KMS key / Secret]
```

### 5.1. Tạo AAP theo mức quyền tối thiểu

1. Chọn KMS instance chứa khóa mà `billing-api` phải dùng, cấu hình endpoint/private network có khả năng truy cập từ workload.
2. Tạo **network access rule** giới hạn nguồn kết nối nếu mô hình và region hỗ trợ.
3. Tạo **permission policy** của AAP với RBAC permission cần thiết, ví dụ `CryptoServiceKeyUser`, và chỉ chọn `key/<KEY_ID>` hoặc danh sách khóa cho phép trong **Accessible Resources**.
4. Tạo một AAP **riêng cho từng ứng dụng hoặc vùng nhạy cảm**, gắn permission policy trên và phương thức xác thực phù hợp. Nếu dùng ClientKey, bảo vệ cả file credential và password, tránh ghi vào image, Git hoặc log.
5. Thiết lập chu kỳ xoay ClientKey, thử thay credential và thu hồi credential cũ trước khi hết hạn; không để tất cả ứng dụng chia sẻ một ClientKey.
6. Gọi API đọc metadata hoặc thao tác mật mã trong lab để xác nhận đủ quyền, sau đó chạy negative test với key không được chọn.

**Cảnh báo cấu hình:** Chế độ **Quick Creation** của AAP có thể mặc định cho phép `key/*` và `secret/*` trong KMS instance. Điều này tiện thử nghiệm nhưng không phù hợp với mục tiêu cô lập tài nguyên của production nếu chưa thu hẹp policy. Ưu tiên luồng tạo AAP với **permission policy chỉ định rõ accessible resources**.

Khi nhận lỗi `Forbidden.NoPermission` trên instance SDK, kiểm tra AAP RBAC permission, resource scope, network rule và credential. Khi `GetSecretValue` thất bại, có thể ứng dụng được phép đọc secret nhưng **chưa được phép dùng khóa giải mã secret**. Đọc thông báo lỗi và audit thay vì cấp quyền `key/*` để chữa nhanh.

### 5.2. So sánh hai đường truy cập

| Khía cạnh | KMS service endpoint | KMS instance endpoint |
| --- | --- | --- |
| Cách gọi phổ biến | Alibaba Cloud OpenAPI/SDK qua service endpoint | Instance SDK qua KMS instance endpoint |
| Quản lý caller | RAM identity/role và token theo cơ chế tương ứng | AAP + ClientKey/phương thức nhận dạng được hỗ trợ |
| Quyền trên khóa | RAM policy và key policy theo điều kiện áp dụng | AAP permission policy, RBAC và accessible resources |
| Giới hạn mạng | Endpoint và chính sách truy cập mạng phù hợp | Endpoint riêng, network access rule của AAP khi cấu hình |
| Điểm cần kiểm tra | Quyền hiệu lực của role, resource, condition, cross-account | Đúng AAP, đúng key scope, ClientKey còn hạn và quyền crypto |

KMS có các biến thể API/SDK và cách gọi khác nhau theo sản phẩm, phiên bản và cấu hình. Khi vận hành thật phải đối chiếu **endpoint, SDK và chính sách của chính đường gọi** trước khi xử lý lỗi permission.

## 6. Phân quyền với OSS, RDS và secret khác gì `kms:Decrypt`?

Trong kiến trúc ứng dụng, **quyền giải mã trực tiếp** và **quyền đọc dữ liệu được một dịch vụ tích hợp KMS giải mã phía dịch vụ** không phải lúc nào cũng có cùng mô hình phân quyền.

Ví dụ: OSS server-side encryption sử dụng khóa quản lý qua KMS. Quyền đọc object thường đi qua OSS API, OSS policy và các điều kiện tích hợp KMS của dịch vụ. Đừng giả định rằng chỉ có `oss:GetObject` là đủ trong mọi kiểu SSE-KMS, hoặc rằng caller luôn phải tự gọi `kms:Decrypt` trực tiếp; cần xem tài liệu của cơ chế SSE, tài khoản/role được dịch vụ dùng và key policy liên quan. Tương tự, RDS encryption at rest có quy trình quản lý và phụ thuộc KMS khác với ứng dụng tự bọc DEK.

| Tình huống | Điểm cần kiểm soát | Dấu vết cần xem |
| --- | --- | --- |
| Spring Boot gọi `Decrypt` trực tiếp để mở DEK | KMS endpoint policy, key ID, encryption context, RAM/AAP | KMS events/audit, log ứng dụng với correlation ID |
| Đọc object OSS sử dụng SSE-KMS | OSS permission, key use policy theo mô hình tích hợp, service role | OSS access/data events và KMS audit phù hợp |
| ApsaraDB RDS mã hóa storage/backup | Quyền quản trị RDS/KMS theo tích hợp, key lifecycle | RDS events, KMS key events, ActionTrail |
| Spring Boot lấy DB password từ KMS Secrets Manager | `GetSecretValue`, secret policy/AAP và key decrypt cần thiết | Secret access events, audit của KMS/AAP |
| Workload trong ACK dùng role riêng | ServiceAccount/workload identity hoặc credential được phê duyệt | STS/RAM audit, KMS events và Kubernetes audit |

Đặc biệt, **Secrets Manager** lưu và quản lý phiên bản của secret; quyền truy xuất giá trị secret phải được cấp đúng chức năng. Việc chỉ cấp `kms:Decrypt` **không đồng nghĩa được phép `GetSecretValue`**, và ngược lại một secret đọc được có thể vẫn gặp lỗi khi thiếu quyền giải mã bằng khóa nền.

## 7. Ví dụ tích hợp Java: thiết kế lớp giải mã an toàn

Để không phụ thuộc một phiên bản SDK trong tài liệu kiến thức, đoạn dưới mô tả **interface của ứng dụng**. Phần triển khai adapter dùng SDK Alibaba Cloud được chọn (service OpenAPI hoặc instance SDK) phải xử lý endpoint, authentication, error code và retry theo tài liệu của phiên bản đó. **Mã sau là ví dụ thiết kế, không phải chương trình hoàn chỉnh có thể chạy ngay**.

```java
public interface DataKeyUnwrapper {
    // Kết quả là plaintext DEK; caller phải kiểm soát vòng đời buffer.
    byte[] decryptDataKey(byte[] encryptedDataKey,
                          java.util.Map<String, String> encryptionContext);
}

public record AuthorizedInvoice(String tenantId, String invoiceId,
                                String objectKey) {}

public final class InvoiceDecryptService {
    private final DataKeyUnwrapper kmsAdapter;
    private final InvoiceCiphertextStore store;

    public InvoiceDecryptService(DataKeyUnwrapper kmsAdapter,
                                 InvoiceCiphertextStore store) {
        this.kmsAdapter = kmsAdapter;
        this.store = store;
    }

    public byte[] readInvoice(AuthorizedInvoice authorized) {
        // AuthorizedInvoice phải được tạo sau khi Spring Security
        // đã kiểm tra principal, tenant và quyền đối với invoiceId.
        EncryptedInvoice invoice = store.load(authorized.objectKey());
        java.util.Map<String, String> ctx = java.util.Map.of(
            "application", "billing-api",
            "environment", "prod",
            "tenant", authorized.tenantId(),
            "purpose", "invoice-dek"
        );

        byte[] dek = kmsAdapter.decryptDataKey(invoice.wrappedDek(), ctx);
        try {
            // decryptAndVerify dùng AEAD và xác minh tag trước khi trả plaintext.
            return invoice.decryptAndVerify(dek);
        } finally {
            java.util.Arrays.fill(dek, (byte) 0);
        }
    }
}
```

`InvoiceCiphertextStore`, `EncryptedInvoice` và `decryptAndVerify` là kiểu/hàm giả định để minh họa ranh giới trách nhiệm. `AuthorizedInvoice` cũng phải được tạo từ kết quả **authorization thật**, không thể lấy trực tiếp từ JSON request mà không kiểm tra. Khi triển khai, validate object key theo tenant, tránh object substitution và giữ nonce/tag/encryption context nhất quán. Nếu API gọi KMS thất bại, không fallback trả dữ liệu đã mã hóa sai định dạng hoặc tự bỏ qua xác thực.

### 7.1. Quy tắc bảo vệ DEK và log

- Không log `plaintext`, `dataKey`, `encryptedDataKey` nguyên vẹn, token, ClientKey hoặc `GetSecretValue` response.
- Không đưa plaintext vào HTTP response nếu caller không có quyền hoặc đang qua kênh không được bảo vệ; dùng TLS, validate content type và giới hạn kích thước response.
- Không cache plaintext DEK vô thời hạn. Nếu dùng data-key caching, phải tính tới thời gian hiệu lực, thay đổi quyền, kho bộ nhớ, nguy cơ lộ thông tin và ảnh hưởng khi thu hồi quyền.
- Không retry vô hạn với lỗi `AccessDenied`/`Forbidden`: đó là lỗi chính sách hoặc danh tính, không phải transient network error. Với throttling hoặc lỗi tạm thời, dùng backoff có giới hạn và timeout.
- Không trả lỗi KMS chi tiết (Key ID/stack trace/credential metadata) về client; ghi lỗi đã redaction với `trace_id`, mã lỗi và thời điểm cho audit nội bộ.

### 7.2. Bảo vệ khi có nhiều tenant

Một ứng dụng chung có thể dùng cùng role/khóa cho mọi tenant, nhưng ranh giới dữ liệu khi đó phụ thuộc rất nhiều vào kiểm tra ứng dụng. Với dữ liệu nhạy cảm, cân nhắc **key riêng theo tenant/vùng**, RAM role/AAP scope riêng hoặc encryption context có policy condition phù hợp. Quyết định này tăng chi phí và công sức quản trị key lifecycle, nhưng giảm blast radius. Khi cần thu hồi một tenant, không nên giải quyết bằng cách `DisableKey` chung nếu thao tác sẽ làm gián đoạn nhiều tenant khác.

## 8. Kiểm toán sử dụng khóa: cần thu những gì?

**ActionTrail** ghi nhận các sự kiện quản lý của Alibaba Cloud, bao gồm các thao tác KMS được liệt kê như `Decrypt`, `GenerateDataKey`, `CreateKey`, `DisableKey`, `UpdateKey...`, `ScheduleKeyDeletion`, `CreateApplicationAccessPoint` và thay đổi policy. Dữ liệu sự kiện có thể cung cấp thời gian, actor, account, event name, region, source IP, user agent, key ID hoặc request ID trong những trường hợp API ghi lại metadata tương ứng.

Với **KMS instance**, còn có cấu hình **audit log chuyên dụng của instance** và khả năng đưa về SLS theo tính năng/sản phẩm được hỗ trợ. Cần phân biệt:

1. **ActionTrail:** sự kiện cloud API và thay đổi cấu hình; truy vấn theo account/region/event theo chính sách dịch vụ.
2. **KMS instance audit logs:** dữ liệu audit của thao tác trên instance nếu đã kích hoạt và cấu hình thu thập; cần kiểm tra độ bao phủ của chính endpoint và SDK được dùng.
3. **Application audit logs:** principal/tenant/invoice ID/decision của Spring Boot; chỉ app mới biết có kiểm tra authorization nghiệp vụ hay không.
4. **OSS/RDS data access logs:** hỗ trợ xác minh ai đã lấy ciphertext/object/dữ liệu tương ứng; các nguồn này có cơ chế kích hoạt riêng.

**Không mặc định một log chứng minh toàn bộ vòng đời giải mã.** Ví dụ ActionTrail cho thấy một role gọi `Decrypt` thành công, nhưng không cho biết user cuối có quyền đọc hóa đơn; cần ghép với log `billing-api` và object access logs. Ngược lại, sự kiện OSS `GetObject` không tự khẳng định có lời gọi KMS `Decrypt` độc lập từ client.

### 8.1. Sự kiện KMS cần ưu tiên theo dõi

| Event/API | Ý nghĩa kiểm toán | Gợi ý cảnh báo |
| --- | --- | --- |
| `Decrypt` / `AsymmetricDecrypt` | Một caller yêu cầu giải mã | Caller lạ, spike, key ngoài allowlist, nhiều lần bị từ chối |
| `GenerateDataKey` | Tạo DEK mới để mã hóa dữ liệu | Spike bất thường theo workload/key hoặc ngoài giờ |
| `ReEncrypt` | Thay đổi lớp mã hóa/bọc dữ liệu | Thao tác lạ với key nguồn/đích |
| `CreateKey`, `DisableKey`, `EnableKey` | Tạo hoặc đổi trạng thái khóa | Bất kỳ thay đổi production ngoài change window |
| `ScheduleKeyDeletion`, `CancelKeyDeletion` | Đặt lịch/cancel xóa khóa | Cảnh báo mức cao, bắt buộc review |
| `CreateApplicationAccessPoint`, `CreateClientKey`, `UpdateApplicationAccessPoint` | Tạo hoặc đổi quyền/truy cập AAP | AAP mới, quyền resource nới rộng, ClientKey phát hành |
| `CreatePolicy`, `Update...`/thay key policy | Thay permission hoặc điều kiện truy cập | Privilege escalation, thay đổi quản trị bất thường |
| `GetSecretValue` / cập nhật secret | Đọc/đổi secret theo hỗ trợ audit | Spike truy cập secret, actor ngoài vai trò sử dụng |

Tên event thực tế và cách biểu diễn có thể khác giữa API/service endpoint, instance SDK và phiên bản sản phẩm. Khi viết alert, nên lấy **event name từ log mẫu được xác minh**, không chép mù một tên thao tác quản trị chưa tồn tại ở nguồn log của hệ thống. `Decrypt` chỉ là thao tác kỹ thuật; một lượt đọc nghiệp vụ có thể không tạo một sự kiện Decrypt nếu plaintext DEK được cache, hoặc có nhiều lần gọi khi retry.

### 8.2. Cấu hình ActionTrail và lưu dài hạn

1. Mở **ActionTrail** và xem **Event Query** cho region liên quan. Tìm dịch vụ KMS hoặc event name như `Decrypt` theo khoảng thời gian đã định.
2. Kiểm tra chi tiết metadata của một event **lab**: `eventTime`, `eventName`, `userIdentity`, `sourceIpAddress`, `requestParameters`, `errorCode`, `requestId` nếu có. Không giả định mọi field luôn xuất hiện.
3. ActionTrail giữ lịch sử management events trong **90 ngày mặc định**. Nếu cần lưu lâu hơn, tạo **trail** đưa event tới **SLS Logstore** để tìm kiếm và cảnh báo hoặc **OSS bucket** để lưu trữ theo policy.
4. Với KMS instance, bật audit logging theo chức năng hỗ trợ; xác minh log đã tới đích bằng thao tác thành công và một thao tác bị từ chối trong lab.
5. Thiết lập retention cho Logstore/bucket theo yêu cầu nghiệp vụ và kiểm toán. Phân quyền nhóm audit riêng; hạn chế quyền thay đổi retention, xóa log hoặc thay cấu hình delivery.
6. Giám sát **delivery gaps**, độ trễ ingest và lỗi cấu hình trail. Một khoảng log trống có thể do mất pipeline, chưa chắc do không có thao tác sử dụng khóa.

Theo tài liệu ActionTrail, khi chưa có trail thích hợp, không thể dựa vào Event Query mặc định để điều tra sự kiện cũ hơn 90 ngày. Việc tạo trail **sau** sự cố không tự bảo đảm hồi phục lịch sử lâu hơn thời hạn đó; cần tính đến khả năng backfill và giới hạn của dịch vụ từ trước.

### 8.3. SLS query cho dữ liệu audit đã chuẩn hóa

Các event do ActionTrail và KMS instance xuất ra **có thể khác tên field**. Trước khi viết dashboard, hãy xem JSON thật, cấu hình parse và tạo field index. Ví dụ nhóm đã **chuẩn hóa** các event vào Logstore với schema sau:

```json
{
  "event_time": "2026-11-29T08:30:00Z",
  "event_name": "Decrypt",
  "actor": "acs:ram::<ACCOUNT_ID>:role/billing-reader",
  "key_id": "key-lab-invoices",
  "region": "ap-southeast-1",
  "result": "SUCCESS",
  "source_ip": "10.0.10.5",
  "request_id": "req-lab-1",
  "service": "kms"
}
```

Đây là **schema do nhóm thiết kế**, không phải khẳng định ActionTrail nguyên bản luôn có đúng các field này. Ví dụ SQL sau chỉ chạy khi Logstore hỗ trợ SQL analytics, các field đã được lập index đúng kiểu và dữ liệu đã được chuyển đổi theo schema này:

```sql
event_name:Decrypt |
SELECT actor, key_id, result, COUNT(*) AS total
GROUP BY actor, key_id, result
ORDER BY total DESC
LIMIT 100
```

Để quan sát quyền bị từ chối:

```sql
event_name:Decrypt and result:DENIED |
SELECT actor, key_id, source_ip, COUNT(*) AS attempts
GROUP BY actor, key_id, source_ip
ORDER BY attempts DESC
LIMIT 50
```

Những truy vấn này đếm **lượt event KMS được ghi và đưa vào Logstore**, không trực tiếp đếm số hóa đơn được giải mã. Trong thực tế một request có thể gọi `Decrypt` nhiều lần hoặc tái sử dụng kết quả từ cache. Nếu cần đối soát nghiệp vụ, ghép `trace_id`/correlation ID do ứng dụng quản lý và event KMS theo request/time window, nhưng không phụ thuộc vào việc các ID này tự xuất hiện giống hệt trong mọi dịch vụ.

### 8.4. Nguyên tắc bảo vệ log kiểm toán

- Không đưa plaintext DEK, secret value, token hoặc payload mật mã vào dashboard/log tập trung.
- Tách **nhóm có thể xem audit** khỏi nhóm có quyền thay policy hoặc xóa audit sink; kiểm soát quyền export dữ liệu.
- Lưu `eventTime` theo UTC hoặc có offset, ghi region/account/source chính xác để phân biệt instance.
- Bảo vệ bucket/Logstore: mã hóa, access policy, retention, backup/archival theo chính sách; giám sát hành động đổi TTL/xóa dữ liệu.
- Với tình huống cần bằng chứng lâu dài, cân nhắc cơ chế bảo quản phù hợp yêu cầu chứng cứ, tính toàn vẹn và quyền truy cập; chỉ bật audit mà không theo dõi delivery/retention chưa đủ.
- Đối soát định kỳ event bất thường với inventory key/role/AAP và thay đổi trong hệ thống CI/CD.

## 9. Cảnh báo hành vi sử dụng khóa bất thường

Cảnh báo nên dựa trên cả **event** và **ngữ cảnh**. Một đợt tăng `Decrypt` có thể do traffic hợp lệ hoặc do credential bị lạm dụng; cần so với baseline request rate, deployment, rotation, IP nguồn và tenant workload.

| Phát hiện | Định nghĩa minh họa | Xử lý ban đầu |
| --- | --- | --- |
| Giải mã từ identity không nằm trong allowlist | Actor dùng key production không thuộc nhóm app/ops đã duyệt | Xác minh policy, nguồn caller, thay đổi RAM/AAP gần nhất |
| Tỷ lệ `DENIED` tăng | Nhiều lỗi permission trên key nhạy cảm trong 5–15 phút | Kiểm tra deployment lỗi hay dò quyền/credential lạ |
| Decrypt từ mạng/vùng bất thường | Source IP, region hoặc endpoint khác baseline | Đối chiếu VPC, NAT, IP allowlist và tài khoản |
| Key policy/AAP nới quyền | Thêm principal, `key/*`, cập nhật network rule | Cảnh báo bảo mật và yêu cầu review |
| Schedule deletion/disable key | Bất kỳ thay đổi ngoài maintenance window | Kiểm tra ảnh hưởng dữ liệu, phục hồi nếu hợp lệ và còn khả năng |
| Decrypt ngoài giờ | Hoạt động khác chu kỳ vận hành | Đối chiếu batch job và on-call change |
| Audit stream ngừng có sự kiện | Không có dữ liệu khi traffic/KMS operations vẫn có | Kiểm tra trail, KMS instance audit, SLS và quyền delivery |

**Quan trọng:** Không tạo cảnh báo “mỗi Decrypt là một sự cố”. Nên dùng ngưỡng/allowlist dựa trên baseline, loại workload, SLO cảnh báo và tỷ lệ false positive. Nhưng các thao tác thay đổi quyền/xóa khóa production thường đáng được cảnh báo tức thời.

## 10. Rotation, disable và deletion: tác động đến quyền giải mã

**Key rotation** giúp hạn chế lượng dữ liệu mã hóa dưới một key version và thuận tiện vận hành kiểm soát vòng đời. Với khóa đối xứng KMS hỗ trợ rotation, KMS có thể sử dụng key version mới để mã hóa dữ liệu mới theo API/SDK tương ứng, trong khi dữ liệu cũ vẫn cần key material cũ để giải mã. **Rotation không tự mã hóa lại toàn bộ dữ liệu/DEK hiện có**.

| Thao tác | Điều có thể xảy ra | Việc cần xác minh |
| --- | --- | --- |
| Rotate key/version | Dữ liệu mới dùng version mới theo API hỗ trợ, dữ liệu cũ dùng version cũ | API/SDK và chính sách rotation cụ thể; kiểm thử giải mã dữ liệu cũ |
| Re-encrypt / rewrap DEK | Đổi key bảo vệ DEK sang key khác hoặc version phù hợp | Quyền `ReEncryptFrom`/`ReEncryptTo`, tính nhất quán metadata, rollback |
| Disable key | Các thao tác mật mã cần key có thể thất bại | Dependency nào bị ngừng đọc/ghi, phục hồi có thể bật lại không |
| Thu hồi quyền role/AAP | Caller bị từ chối ở những lần gọi sau theo cơ chế hiệu lực | Credential session/cache, các dịch vụ sử dụng role khác, đường truy cập thay thế |
| Schedule deletion | Bắt đầu giai đoạn chờ xóa theo chính sách KMS | Bản mã cũ còn phụ thuộc key không, backup cần key nào |
| Xóa key vĩnh viễn | Có thể mất khả năng giải mã không phục hồi | Không thực hiện nếu chưa bảo đảm dữ liệu và backup được xử lý |

Trước khi tắt/xóa khóa, phải lập **key dependency inventory**: OSS objects dùng SSE-KMS, encrypted DEK của ứng dụng, RDS encryption/backup, secrets và bản snapshot/archive. Việc xóa key có thể khiến cả dữ liệu sao lưu cũ không giải mã được. Đối với khóa dùng cho dịch vụ tích hợp, kiểm tra quyền thay đổi, chính sách sử dụng và hỗ trợ rotation của đúng loại key; đừng dùng một thao tác chung cho mọi KMS key.

### 10.1. Thu hồi khi nghi ngờ credential bị lộ

Ưu tiên các bước theo phạm vi ảnh hưởng:

1. Chặn đường truy cập nghi vấn qua RAM/AAP/ClientKey và network rule theo runbook, bảo đảm không làm gián đoạn những workload hợp lệ ngoài phạm vi.
2. Thu thập và bảo toàn ActionTrail/KMS instance audit/log ứng dụng, xác định actor, key, thời gian và dữ liệu có thể đã bị truy cập.
3. Rotate credential hoặc bí mật liên quan và phát hành danh tính có quyền tối thiểu; không coi rotate key tự khắc giải quyết việc lộ plaintext đã lấy ra.
4. Nếu nghi ngờ DEK hoặc dữ liệu đã giải mã bị lộ, đánh giá re-encrypt/re-wrap, thay secret và các biện pháp ứng cứu dữ liệu phù hợp.
5. Sau khi sửa chính sách, chạy negative tests và xác minh audit bắt được cả lượt bị từ chối.

Việc thu hồi quyền **không thể xóa bản plaintext đã bị lấy ra** trước đó và không nhất thiết thu hồi data key đã cache trong tiến trình. Giảm thời gian giữ plaintext trong bộ nhớ, đặt TTL cache và quy trình restart có kiểm soát là những biện pháp bổ sung.

## 11. Bài thực hành kiểm thử quyền và bằng chứng kiểm toán

**Đề bài:** xây dựng một luồng envelope encryption nhỏ cho hóa đơn giả lập trên Alibaba Cloud, với một danh tính được phép giải mã và một danh tính không được phép. Chỉ thao tác trong môi trường lab được phê duyệt, với khóa/dữ liệu giả; tránh thay policy hoặc trạng thái key đang bảo vệ dữ liệu production.

### 11.1. Chuẩn bị

1. Chọn region hỗ trợ KMS và tạo hoặc sử dụng **KMS key thử nghiệm** với quyền quản trị được duyệt.
2. Tạo bucket/prefix OSS lab để lưu ciphertext và encrypted DEK. Chặn public access và giới hạn quyền đọc/ghi.
3. Chọn **một đường truy cập** để thực hành: RAM role qua KMS service endpoint **hoặc** AAP/ClientKey qua KMS instance endpoint. Ghi rõ loại SDK và endpoint.
4. Tạo identity `billing-reader-test` chỉ có quyền sử dụng key lab và identity `untrusted-test` không có quyền đó. Không tạo AccessKey lâu dài nếu có thể dùng role/temporary credential phù hợp.
5. Bật ActionTrail/trail và KMS instance audit theo các khả năng áp dụng cho đường gọi đã chọn; xác nhận có thể tìm event trong ActionTrail/SLS.

### 11.2. Kiểm thử tích cực

- Gọi `GenerateDataKey` bằng identity có quyền, nhận DEK plaintext và bản encrypted DEK, mã hóa nội dung giả lập bằng AEAD cục bộ.
- Lưu `ciphertext`, `encrypted DEK`, `nonce`, `tag`, `algorithm`, `key ID` và context metadata cần thiết vào kho đúng quyền. **Không lưu plaintext DEK**.
- Gọi `Decrypt` bằng identity được phép và đúng context, giải mã cục bộ, xác minh dữ liệu khớp bản gốc.
- Ghi nhận event/time/request ID và cấu hình identity; kiểm chứng không có key material hoặc secret xuất hiện trong log.

### 11.3. Kiểm thử tiêu cực

| Phép thử | Kết quả mong đợi |
| --- | --- |
| Role/AAP không có quyền `Decrypt` gọi đúng key | Bị từ chối; có bằng chứng caller/key/time khi nguồn audit hỗ trợ |
| Identity hợp lệ gọi key ngoài allowlist | Bị từ chối bởi policy/AAP scope |
| Caller dùng context không khớp bản mã | Không giải mã thành công theo cơ chế cryptographic context của API |
| API chọn sai tenant/object key dù có quyền KMS | Ứng dụng từ chối ở lớp authorization trước bước giải mã |
| ClientKey hết hạn/thu hồi hoặc role hết session | Không còn quyền gọi hợp lệ sau thời gian hiệu lực tương ứng |
| Audit sink tạm ngừng trong lab | Phát hiện được ingestion/delivery gap và có quy trình xử lý |

Đừng đánh đồng mọi lỗi với deny chính sách: `InvalidCiphertext`, `Forbidden`, network timeout, key bị disable, context sai và SDK error phải được phân loại theo nguyên nhân. Nếu thử network deny, cần chứng minh đúng lớp chặn thay vì chỉ thấy request timeout vì máy chủ không chạy.

### 11.4. Kiểm thử thay đổi quyền và rollback

Với key lab, tạm giới hạn `Decrypt` của identity được phép và kiểm tra lời gọi mới bị từ chối; khôi phục policy về cấu hình đã review và kiểm tra lời gọi hợp lệ trở lại. Ghi timestamp và event thay policy. Không thử `ScheduleKeyDeletion` với key còn phụ thuộc dữ liệu cần giữ. Khi thực hành rotation, chỉ làm với key lab hỗ trợ rotation, chụp kết quả giải mã dữ liệu cũ trước và sau thay đổi.

### 11.5. Mẫu biên bản kết quả

```text
Module: CLOUD_PROVIDERS_ALIBABA
Chủ đề: Quản lý quyền giải mã và kiểm toán sử dụng khóa
Region / environment:           <...>
KMS key ID (đã rút gọn):        <...>
Key type / endpoint / SDK:     <symmetric; service hoặc instance; SDK version>
RAM role hoặc AAP:             <identity và phạm vi policy>
Allowed actions / resources:   <Decrypt, GenerateDataKey, key scope>
Context policy:                <cặp key/value không nhạy cảm>
OSS data / object scope:       <bucket/prefix lab>
Audit sink:                    <ActionTrail; KMS instance audit; SLS/OSS>
Events kiểm chứng:             <Decrypt, denied, policy change, request ID>
Retention / owner:             <số ngày và người quản trị audit>
Kết quả phép thử:              <positive/negative tests và bằng chứng>
Rotation / revocation:         <thao tác lab và ảnh hưởng>
Chi phí / tài nguyên:          <KMS instance, API calls, SLS/OSS, ...>
Đường rollback:                <policy/credential được phục hồi ra sao>
```

**Tiêu chí nghiệm thu:** identity hợp lệ giải mã được đúng dữ liệu lab; identity ngoài phạm vi bị từ chối; thay đổi policy có bằng chứng; nhóm tra được event sử dụng khóa qua đúng nguồn audit; không có plaintext secret/DEK trong log; retention và quyền đọc audit đã được xác định.

## 12. Các lỗi phổ biến cần tránh

1. **Cấp `kms:*` cho mọi ứng dụng:** một credential lộ có thể quản trị và giải mã nhiều khóa. Chia vai trò và thu hẹp action/resource.
2. **Tin rằng có `kms:Decrypt` là đủ giải mã mọi dữ liệu:** còn quyền đọc ciphertext, key policy/AAP, context, loại khóa, trạng thái key và authorization nghiệp vụ.
3. **Nhầm key policy với AAP policy:** chọn đúng đường truy cập service hoặc instance endpoint để xem quyền thực sự.
4. **Tạo AAP Quick Creation rồi không thu hẹp `key/*`/`secret/*`:** mất cơ chế cô lập ứng dụng theo khóa/secret.
5. **Dùng encryption context làm tenant authorization duy nhất:** caller được phép có thể tự truyền context; vẫn phải xác minh principal và object thuộc tenant.
6. **Lưu plaintext DEK vào log hoặc cache vô thời hạn:** quyền bị thu hồi vẫn không xóa được plaintext đã xuất hiện ngoài KMS.
7. **Chỉ nhìn ActionTrail mà không kiểm tra KMS instance audit:** có thể thiếu nguồn bằng chứng cần thiết của đường instance SDK đang dùng.
8. **Mở trail sau sự cố và mong có lịch sử vô hạn:** Event Query mặc định có cửa sổ 90 ngày; lưu lâu cần cấu hình delivery trước.
9. **Đồng nhất key rotation với re-encrypt toàn bộ dữ liệu:** bản mã cũ vẫn cần key version cũ; phải thiết kế migration/re-wrap.
10. **Disable hoặc delete key trước khi kiểm kê dependency:** có thể làm mất khả năng đọc OSS object, RDS backup, secret hoặc encrypted DEK.
11. **Chỉ quan sát số `Decrypt` mà kết luận số hóa đơn đã đọc:** cache, retries và đường SSE-KMS có thể làm số event khác số thao tác nghiệp vụ.
12. **Lưu audit nhưng cho cùng admin xóa audit sink:** không đủ khả năng kiểm chứng độc lập; tách trách nhiệm audit/retention.

## 13. Câu hỏi tự kiểm tra

1. Vì sao khóa KMS vẫn an toàn trong KMS nhưng một role có `Decrypt` quá rộng lại gây lộ dữ liệu?
2. Trong envelope encryption, đâu là sự khác nhau giữa plaintext DEK, encrypted DEK, KMS key và ciphertext của hóa đơn?
3. Nếu một ứng dụng dùng KMS instance SDK với ClientKey, bạn sẽ tìm quyền ở RAM policy, key policy hay AAP permission policy? Khi nào phải xem nhiều lớp?
4. Tại sao nên tách vai trò quản trị key và vai trò có quyền giải mã dữ liệu?
5. Một identity có thể truyền `EncryptionContext: tenant=beta` dù thuộc tenant alpha. Để ngăn vượt tenant cần những kiểm soát nào khác?
6. Sự kiện ActionTrail `Decrypt` thành công chứng minh điều gì, và điều gì vẫn phải đối chiếu trong log ứng dụng?
7. Nếu quy định nội bộ yêu cầu lưu bằng chứng sử dụng khóa 365 ngày, ActionTrail mặc định có đủ không? Bạn sẽ tổ chức trail, Logstore, retention và phân quyền audit thế nào?
8. Khi rotate KMS key, vì sao ciphertext cũ vẫn giải mã được trong một số cấu hình và khi nào có nguy cơ mất khả năng giải mã?
9. Nhận được `Forbidden.NoPermission` từ instance SDK, bạn sẽ kiểm tra những thành phần nào trước khi thay chính sách?
10. KMS key bị nghi lạm dụng nhưng đang bảo vệ nhiều RDS backup và object OSS. Vì sao xóa key ngay có thể tạo thêm sự cố và cần xử lý theo thứ tự nào?

## 14. Tài liệu tham khảo chính thức

Các tài liệu dưới đây giúp kiểm tra tính năng cụ thể theo KMS key type, endpoint, region, SDK và khả năng cấu hình hiện hành:

- [Alibaba Cloud KMS — Key policy overview](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/overview-of-key-policies): quan hệ key policy, RAM và giới hạn theo endpoint.
- [Alibaba Cloud KMS — How KMS works with RAM](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/how-kms-works-with-ram): mô hình quyền KMS qua RAM.
- [Alibaba Cloud KMS — Examples of custom policies](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/sample-custom-permission-policies): mẫu action/resource scope theo use case.
- [Alibaba Cloud KMS — Condition keys](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/condition-key): điều kiện theo encryption context và thuật toán.
- [Alibaba Cloud KMS — Create an AAP](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/create-an-aap): ClientKey, permission policy, resource scope và network rules.
- [Alibaba Cloud KMS — Application access FAQ](https://www.alibabacloud.com/help/en/kms/key-management-service/developer-reference/application-access-faq): phân tích các lỗi quyền AAP và secret/key.
- [Alibaba Cloud KMS — Audit events](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/key-management-service-support-audited-event-description): sự kiện audit KMS qua ActionTrail.
- [Alibaba Cloud ActionTrail — Query KMS events](https://www.alibabacloud.com/help/en/kms/key-management-service/security-and-compliance/use-actiontrail-to-query-kms-event-logs-1): tra cứu danh tính, thời gian, nguồn và event.
- [Alibaba Cloud ActionTrail — Trail overview](https://www.alibabacloud.com/help/en/actiontrail/user-guide/trail-overview): phát hành event tới SLS/OSS để lưu lâu dài.
- [Alibaba Cloud KMS — Key rotation](https://www.alibabacloud.com/help/en/kms/key-management-service/user-guide/configure-key-rotation): rotation và khả năng dùng các key version.
- [Alibaba Cloud SLS — Log collection reference](https://www.alibabacloud.com/help/en/sls/cloud-product-configuration-considerations): nguồn audit log KMS instance và Logstore liên quan.

**Điểm cần ghi nhớ:** Quyền giải mã là một quyền có khả năng làm lộ dữ liệu, cần kiểm soát theo **identity + key + action + endpoint + resource + ngữ cảnh nghiệp vụ**. Alibaba Cloud KMS giúp bảo vệ vật liệu khóa, RAM/key policy hoặc AAP quyết định ai được sử dụng khóa, còn ActionTrail/KMS instance audit và log ứng dụng cung cấp bằng chứng kiểm toán. Cần kiểm thử cả đường được phép và bị từ chối, giữ lịch sử audit theo yêu cầu, đồng thời đánh giá tác động của rotation, thu hồi và xóa khóa lên dữ liệu hiện hữu.
