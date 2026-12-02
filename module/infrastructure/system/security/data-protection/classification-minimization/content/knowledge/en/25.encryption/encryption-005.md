# Field-level encryption: mã hóa cấp trường gắn với phân loại và tối thiểu hóa dữ liệu

**Field-level encryption (mã hóa cấp trường)** là việc mã hóa **giá trị của một trường dữ liệu được chọn** — chẳng hạn số định danh, số tài khoản hoặc thông tin liên hệ — thay vì chỉ dựa vào mã hóa toàn bộ ổ đĩa, bảng hoặc kết nối mạng. Mục tiêu là tạo thêm **ranh giới bảo vệ giữa nơi lưu trữ và nơi thật sự được phép sử dụng giá trị gốc**: một người có quyền đọc bản sao database hoặc backup không nhất thiết có khả năng đọc nội dung nhạy cảm nếu họ không có quyền giải mã và không thể tiếp cận khóa.

Bài thuộc chương **Encryption** của module `SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION`. Phạm vi module là thiết kế chính sách **phân loại và tối thiểu hóa dữ liệu** từ kiểm kê, nhãn nhạy cảm, mục đích xử lý/phạm vi chia sẻ đến **masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử** trong toàn bộ vòng đời. Trong phạm vi ấy, mã hóa cấp trường là **một biện pháp bảo vệ phần dữ liệu phải tồn tại**, không phải lý do để thu thập thêm, giữ lâu hơn, truy cập rộng hơn hoặc bỏ qua quyền của người dùng.

> **Thông điệp cốt lõi:** **Chỉ thu thập và giữ trường cần thiết; nếu bắt buộc lưu trường nhạy cảm thì bảo vệ bằng kiểm soát truy cập và mã hóa phù hợp; chỉ giải mã khi có action, mục đích, người nhận và phạm vi được phép.** Mã hóa không đồng nghĩa ẩn danh, không tự ngăn lộ dữ liệu trong ứng dụng đang giải mã và không thay căn cứ xử lý dữ liệu.

**Mục tiêu học tập:** Phân biệt field-level encryption với TLS, TDE, masking, tokenization và hashing; chọn trường cần mã hóa bằng threat model; hiểu AEAD/AES-GCM, nonce và AAD; thiết kế envelope encryption và KMS; thực hiện mã hóa/giải mã ở service với kiểm tra quyền; quản lý tìm kiếm, key rotation, migration, log, cache, backup, retention và xóa; kiểm thử lỗi kỹ thuật và misuse; cuối cùng xây chính sách triển khai theo record type, classification và purpose.

## 1. Vì sao một database đã bật mã hóa ổ đĩa vẫn cần bảo vệ thêm?

Các lớp mã hóa khác nhau bảo vệ **những ranh giới khác nhau**:

| Lớp | Bảo vệ khi nào? | Không tự bảo vệ điều gì? |
| --- | --- | --- |
| **TLS in transit** | Dữ liệu truyền trên kết nối được cấu hình an toàn. | Không bảo vệ plaintext sau khi server nhận/giải mã. |
| **Disk/volume encryption** | Thiết bị lưu trữ bị mất hoặc dữ liệu trên ổ được đọc ngoài cơ chế hợp lệ. | Người có quyền đọc qua hệ điều hành/database đang hoạt động vẫn thấy nội dung. |
| **Transparent Data Encryption (TDE)** | File dữ liệu, một số dạng backup/page theo cơ chế DB. | Query hợp lệ của DB thường trả plaintext cho principal được phép. |
| **Backup encryption** | File hoặc snapshot backup ngoài phiên khôi phục. | Người có quyền giải mã/restore và đọc DB có thể thấy dữ liệu. |
| **Field-level encryption** | Các cột/thuộc tính cụ thể vẫn ở dạng ciphertext ở nơi lưu và trên những nhánh xử lý không giải mã. | Application được phép giải mã, log plaintext, XSS hoặc endpoint trả dữ liệu sai quyền. |
| **Client-side/end-to-end encryption** | Có thể thu hẹp tập thành phần trung gian biết plaintext, tùy key ownership. | Client đã được giải mã và điểm cuối bị xâm nhập vẫn có nguy cơ. |

Ví dụ: bảng `customers` có `email` và `national_identifier`. TDE bảo vệ file database trên ổ. Nhưng nếu một bản dump SQL bị lấy từ phiên DB có quyền, nó có thể chứa plaintext. Nếu ứng dụng đã mã hóa `national_identifier` **trước khi INSERT**, một bản dump từ DB có thể chỉ thấy ciphertext của trường đó. Điều kiện là **khóa giải mã không nằm cùng phạm vi bị lộ** và bên tấn công không có quyền gọi service giải mã.

**Không nên hứa rằng mã hóa cấp trường sẽ chặn mọi DBA hoặc kẻ chiếm quyền ứng dụng.** DBA có thể không đọc được ciphertext nếu không có khóa, nhưng có thể thay dữ liệu hoặc tạo điều kiện khai thác; attacker có quyền chạy code ở service được phép giải mã có thể truy xuất plaintext. Phải xác định threat model thực tế.

## 2. Threat model trước khi chọn thuật toán

Không bắt đầu bằng câu “mã hóa hết mọi cột bằng AES”. Hãy mô tả tài sản, đối thủ, đường đi của plaintext và quyền truy cập.

| Câu hỏi | Ví dụ cần ghi |
| --- | --- |
| **Tài sản nào?** | Số định danh, tài khoản nhận hoàn tiền, địa chỉ, bí mật tích hợp, nội dung hồ sơ. |
| **Nằm ở đâu?** | Source DB, replica, warehouse, index, event, log, backup, cache, export. |
| **Ai cần giá trị gốc?** | Payment service, nhân viên có action riêng, một connector đã được duyệt. |
| **Ai không cần giá trị gốc?** | Analytics, tester, người xem dashboard, DB reader không có quyền giải mã. |
| **Đối thủ có thể làm gì?** | Lấy snapshot DB, đọc log, khai thác SQL injection, chiếm service, truy cập cloud IAM. |
| **Khóa ở đâu?** | KMS/HSM, dịch vụ được ủy quyền, client; ai có khả năng unwrap/decrypt? |
| **Đầu ra nào có thể rò?** | JSON response, stack trace, tracing, cache, BI export, log, clipboard. |
| **Cần tác vụ nào trên ciphertext?** | Đọc lại, so khớp chính xác, join, tìm kiếm prefix, sort, aggregate. |
| **Cần xóa/rotate thế nào?** | Xóa theo record, theo tenant, theo phiên bản khóa và backup. |

### Ba threat model thường gặp

1. **Lộ database/backup nhưng chưa lộ khóa**: mã hóa cấp trường ở application có thể giảm đáng kể khả năng đọc nội dung được chọn.
2. **Người dùng có API permission sai hoặc object-level authorization bị bypass**: mã hóa **không giúp** nếu API giải mã và trả plaintext; cần RBAC/ABAC, PEP, field projection và kiểm thử.
3. **Application hoặc KMS identity bị chiếm**: bên tấn công có thể lợi dụng quyền giải mã, nên phải giới hạn key usage, action, lượng truy cập, mạng và cảnh báo; không coi mã hóa là “vẫn an toàn” trong tình huống này.

Mỗi mục tiêu cần đo bằng **đường tấn công cụ thể**. “Database được mã hóa” là mô tả cấu hình, không phải kết luận dữ liệu đã được tối thiểu hóa hay không thể rò rỉ.

## 3. Phân biệt encryption, hashing, masking, tokenization và anonymization

| Kỹ thuật | Có lấy lại dữ liệu gốc không? | Cách dùng thường gặp | Giới hạn |
| --- | --- | --- | --- |
| **Encryption** | Có, khi có khóa và quyền. | Lưu một giá trị nhạy cảm cần đọc lại. | Vẫn có plaintext khi giải mã; phải quản lý khóa. |
| **One-way cryptographic hash** | Thiết kế không để đảo trực tiếp; nhưng giá trị ít khả năng đoán có thể bị vét cạn. | Kiểm tra integrity hoặc so khớp theo thiết kế. | Không dùng hash nhanh thông thường để lưu password; dùng password hashing/KDF chuyên dụng. |
| **HMAC/blind index** | Không giải mã từ chỉ mục, nhưng có thể bị phân tích tần suất và dò giá trị qua quyền/oracle. | Tìm kiếm so khớp chính xác khi thiết kế được duyệt. | Rò equality, khó với trường có miền nhỏ, cần khóa riêng. |
| **Masking/redaction** | Hiển thị một phần hoặc loại bỏ nội dung trong bản đầu ra. | View cho Support, export cần giảm thông tin. | Che ở UI không ngăn API nhận plaintext; mask không tự là ẩn danh. |
| **Tokenization** | Tùy thiết kế, vault có thể map token về giá trị gốc. | Thay payment identifier hoặc reference ở các service không cần gốc. | Mapping/vault vẫn cần bảo vệ và quyền truy cập. |
| **Pseudonymization** | Có thể liên kết lại qua mapping hoặc dữ liệu khác. | Analytics theo cá thể dưới kiểm soát. | Không tự làm dữ liệu trở thành anonymous. |
| **Anonymization có đánh giá** | Mục tiêu là loại khả năng nhận diện theo bối cảnh và tiêu chí phù hợp. | Báo cáo/dataset không còn cần danh tính. | Chỉ băm/mã hóa một trường không đủ để kết luận đã ẩn danh. |

**Mã hóa không tự xóa dữ liệu.** Ciphertext của một người, kèm khóa hoặc khả năng giải mã, vẫn có thể là dữ liệu cá nhân cần áp purpose, quyền và retention. Nếu tác vụ chỉ cần số lượng đơn theo ngày, hãy **không đưa email/số định danh vào dataset**, thay vì “mã hóa chúng để tiện có thể dùng sau này”.

### Password và secret không phải bài toán mã hóa mọi thứ giống nhau

Mật khẩu đăng nhập người dùng thông thường cần **password hashing có salt và tham số chống dò phù hợp**, không phải AES reversible để ứng dụng “đọc lại password”. Với API key/credential thật sự cần sử dụng lại, có thể dùng secret manager/vault và chính sách truy cập riêng; không tự biến bảng dữ liệu khách thành nơi lưu mọi secret.

## 4. Chọn field theo classification, purpose và khả năng sử dụng

Mã hóa cấp trường có chi phí: quản lý khóa, giám sát, migration, tìm kiếm khó hơn và plaintext vẫn hiện diện ở thành phần được ủy quyền. Hãy chọn dựa trên **rủi ro và nhu cầu thực**.

| Trường minh họa | Purpose nào có thể cần | Thiết kế gợi ý | Lưu ý |
| --- | --- | --- | --- |
| `national_identifier` | Hồ sơ xác minh được duyệt. | Encrypt nếu phải lưu và đọc lại, tách quyền decrypt. | Không đưa vào analytics/log. |
| `bank_account_number` | Thực hiện hoàn tiền hoặc payout. | FLE/tokenization và quyền hẹp. | Dùng provider vault khi phù hợp; không tự lưu thêm nếu không cần. |
| `delivery_phone` | Liên hệ khi giao hàng. | Có thể encrypt hoặc dùng token/managed contact; giải mã chỉ trong luồng giao. | Sau giao có thể hết purpose; xét retention riêng. |
| `delivery_address` | Giao đúng đơn. | Encrypt trường nhạy cảm khi threat model yêu cầu, projection theo carrier. | Địa chỉ có thể bị lộ qua manifest/print label nếu không kiểm soát. |
| `support_note` | Giải quyết ticket cụ thể. | Tối thiểu hóa nội dung, loại secret, cân nhắc encrypted payload. | Free text khó phát hiện PII; search/index cần thiết kế riêng. |
| `payment_reference` | Đối soát giao dịch. | Token/reference hoặc encrypt theo đánh giá, chỉ lộ cho Finance. | Không tự mặc định giống dữ liệu thẻ thanh toán. |
| `aggregate_daily_count` | Dashboard đã duyệt. | Có thể không cần FLE nếu không nhạy cảm theo đánh giá. | Nhóm nhỏ vẫn có thể tạo rủi ro suy luận. |
| `session_token` | Xác thực phiên. | Quản lý bằng thiết kế token/credential chuyên biệt. | Không lưu dạng plaintext trong log; encrypt không thay revoke. |

**Nhãn `CONFIDENTIAL` hay `RESTRICTED` là tín hiệu cần bảo vệ**, không phải một thuật toán. Có trường cần **xóa hẳn** hơn là mã hóa. Với một hồ sơ đa purpose, các thành phần như hóa đơn, contact giao nhận và debug trace có thể có **retention khác nhau**.

## 5. Chọn vị trí mã hóa và ranh giới plaintext

Tài sản vẫn có thể rò nếu mã hóa quá muộn hoặc giải mã quá sớm.

### Mã hóa tại ứng dụng trước khi lưu

```mermaid
flowchart LR
    INPUT["Nguồn nhập có kiểm soát"] --> VALID["Validate, minimize, authorize collection"]
    VALID --> ENC["App service: encrypt sensitive field"]
    KMS[("KMS / key policy")] --> ENC
    ENC --> DB[("DB: ciphertext + safe metadata")]
    DB --> READ["Authorized service read"]
    KMS --> READ
    READ --> PDP["Purpose + record + field permission"]
    PDP --> DEC["Decrypt inside trusted boundary"]
    DEC --> OUT["Minimal approved response"]
```

Luồng trên nhằm minh họa; **quyền phải được kiểm tra trước khi dùng khóa hoặc trả dữ liệu**, và không được coi decrypt như một operation vô điều kiện. Đường write cũng phải đảm bảo không lưu bản plaintext ở ORM cache, audit table, queue hoặc exception trước khi mã hóa.

### Các vị trí phổ biến

| Vị trí mã hóa | Mặt mạnh | Cẩn trọng |
| --- | --- | --- |
| Client/device trước khi gửi | Server trung gian có thể không thấy plaintext nếu key ownership phù hợp. | Recovery, sharing, search và key management khó hơn; client bị chiếm vẫn rò. |
| Application/service | Kiểm soát field và purpose, ciphertext lưu ở DB. | Service có thể giải mã; log, memory dump, API và search index phải bảo vệ. |
| ORM converter/interceptor | Tăng tính nhất quán ở nhiều repository. | Dễ có đường bypass qua raw query/ETL hoặc bị giải mã tự động cho caller thiếu quyền. |
| Database column encryption function | Có thể tích hợp SQL, giản tiện với một số nghiệp vụ. | DB có thể thấy khóa/plaintext; superuser, UDF, backup/log, role cần review kỹ. |
| TDE/disk | Bảo vệ storage/backup theo năng lực sản phẩm. | Không thay được FLE khi muốn DB reader chỉ thấy ciphertext. |

**TDE + FLE + TLS** có thể cùng tồn tại vì bảo vệ các ranh giới khác nhau. Nhưng nhiều lớp mã hóa **không sửa được** lỗi `GET /customers/{id}` thiếu object authorization hoặc service ghi plaintext vào log.

## 6. Kiến trúc envelope encryption và KMS

**Envelope encryption** thường dùng:

- **Data Encryption Key (DEK):** khóa đối xứng dùng để mã hóa giá trị/tập giá trị.
- **Key Encryption Key (KEK):** khóa bảo vệ/wrap DEK, thường do KMS/HSM quản lý.
- **Encrypted DEK (wrapped DEK):** có thể lưu cạnh ciphertext mà không lưu DEK plaintext.
- **Key ID/version:** tham chiếu tới khóa/phiên bản dùng để unwrap hoặc giải mã.
- **Policy/IAM:** xác định workload nào được `GenerateDataKey`, `Decrypt`/unwrap, rotate, disable, audit.

```mermaid
flowchart TD
    A["Ứng dụng được ủy quyền"] --> B["KMS: nhận DEK plaintext + wrapped DEK theo chính sách"]
    B --> C["AES-GCM encrypt field values bằng DEK"]
    C --> D[("DB: ciphertext + nonce + wrapped DEK + key ref")]
    D --> E["Reader đã qua authorization"]
    E --> F["KMS unwrap DEK theo IAM"]
    F --> G["AES-GCM decrypt + verify tag/AAD"]
    G --> H["Chỉ trả trường được phép"]
```

Sơ đồ **không hàm ý mỗi lần mã hóa phải gọi KMS**; một triển khai có thể cache DEK trong khoảng thời gian/ngữ cảnh được kiểm soát hoặc dùng DEK theo record, field, tenant hay batch. Quyết định phụ thuộc quy mô, giới hạn API KMS, blast radius, rotation và mô hình tin cậy.

### Phân tách quyền

- Service ghi có thể được cấp khả năng **encrypt** nhưng không nhất thiết được giải mã mọi field.
- Service đọc nên được kiểm tra **action + purpose + tenant/record/field scope** trước khi dùng quyền decrypt.
- DBA chỉ có quyền query DB không đồng nghĩa có quyền KMS unwrap.
- Người quản trị KMS không tự có quyền xem/đọc hồ sơ nghiệp vụ.
- Operator có quyền restore backup không tự có quyền đưa bản restore vào môi trường dev hoặc export plaintext.

**Không lưu plaintext DEK và ciphertext cùng một nơi không được bảo vệ.** Nếu khóa master được đặt trong environment variable chung của mọi service hoặc trong source repository, phân tách ranh giới sẽ bị suy yếu nghiêm trọng.

## 7. AEAD: tính bí mật và xác thực nội dung mã hóa

Một primitive phù hợp phổ biến để mã hóa giá trị là **authenticated encryption with associated data (AEAD)**, ví dụ **AES-GCM** thông qua thư viện mật mã được kiểm chứng.

AEAD cung cấp hai yếu tố khi được dùng đúng:

1. **Confidentiality:** không đọc được plaintext nếu không có khóa.
2. **Integrity/authentication của ciphertext và AAD:** thay đổi ciphertext/AAD sai sẽ khiến xác thực thất bại với xác suất bỏ qua rất nhỏ theo cấu hình phù hợp.

**GCM không tự ngăn replay**: một ciphertext hợp lệ của bản ghi cũ vẫn có thể được gắn lại nếu hệ thống không kiểm tra record version, lifecycle state hoặc chống dùng lại ciphertext. GCM cũng không tự chứng minh chủ thể đang giải mã được ủy quyền.

### Cấu trúc payload

```text
encrypted_field = {
  format_version,
  algorithm_id,           # e.g. AES-256-GCM
  key_reference,          # không phải khóa plaintext
  nonce_or_iv,            # lưu public được; phải dùng đúng quy tắc duy nhất
  ciphertext_with_tag,    # tag xác thực thường gắn vào output AEAD
  optional_wrapped_dek,
  metadata_for_aad_rebuild
}
```

Thuật toán, format version và key reference phải được **kiểm tra bằng allowlist**; không để client tự chọn “no encryption”. Với AES-GCM, cấu hình ví dụ thường dùng **nonce 96 bit (12 byte)** và **tag 128 bit**. Nonce không cần bí mật nhưng **tuyệt đối không được tái sử dụng với cùng key**; tái sử dụng có thể phá bảo mật nghiêm trọng.

Không thiết kế primitive mật mã mới, không tự thay đổi các tham số dựa trên suy đoán; chọn thư viện, provider và mode theo chính sách mật mã của hệ thống.

## 8. AAD: ràng buộc ciphertext với ngữ cảnh đáng tin

**Associated Authenticated Data (AAD)** là dữ liệu **được xác thực nhưng không mã hóa**. Dùng AAD có thể khiến một ciphertext không thể bị thay sang record, tenant hoặc field khác mà vẫn giải mã hợp lệ trong ngữ cảnh được kiểm tra.

Ví dụ AAD theo một giá trị được lưu:

```text
aad_v1 = canonical_encode({
  tenant_ref: "tenant_demo",
  stable_record_ref: "customer_demo_027",
  field_id: "bank_account_number",
  field_schema_version: 3,
  encryption_domain: "customer_payout"
})
```

**Điều kiện quan trọng:**

- AAD phải được xây từ **metadata đáng tin bên server**, không từ `tenant_id` tùy ý trong HTTP body.
- Encoding phải **canonical và không mơ hồ**, ví dụ length-prefix hoặc CBOR canonical theo định nghĩa; không ghép chuỗi thiếu delimiter.
- AAD phải có tính **ổn định**: nếu record ID/tenant/field name đổi, ciphertext cũ sẽ không giải mã bằng AAD mới; cần migration có kiểm soát.
- Không đưa toàn bộ thông tin nhạy cảm vào AAD vì **AAD không bí mật**.
- Không dùng AAD thay cho record-level authorization: AAD bảo vệ liên kết ciphertext–ngữ cảnh, **không quyết định ai được xem**.
- Nếu yêu cầu chống replay hoặc rollback, cần kiểm tra **version/sequence ở nguồn sự thật đáng tin**; chỉ GCM tag hợp lệ không đủ.

### Nonce uniqueness và giới hạn sử dụng khóa

Có thể tạo nonce ngẫu nhiên 96 bit bằng CSPRNG cho workload có quy mô/phân chia khóa thích hợp, nhưng **rủi ro va chạm tăng theo số lần mã hóa dưới cùng key**. Tại lưu lượng lớn hoặc hệ thống đa writer, cần giới hạn số encryption/key, cơ chế cấp nonce phù hợp và kế hoạch rotation dựa trên khuyến nghị của thư viện/chính sách áp dụng. **Không chỉ tuyên bố “12 byte random là luôn an toàn vô hạn”.**

Nonce **không phải password hoặc secret**; vẫn phải được lưu nguyên vẹn để giải mã. Không dùng timestamp, record ID hoặc bộ đếm local thiếu đồng bộ làm nonce nếu không chứng minh được **duy nhất trong toàn miền sử dụng của cùng key**.

## 9. Thiết kế schema lưu field ciphertext

Bảng nguồn không nên chỉ có một cột `encrypted=true`. Mỗi field nhạy cảm cần metadata phù hợp để giải mã, rotate và truy nguyên mà không lưu plaintext.

Ví dụ JSON cho một trường:

```json
{
  "enc_version": 1,
  "algorithm": "AES-256-GCM",
  "key_ref": "kms_key_ref_demo_v4",
  "nonce_b64": "BASE64_RANDOM_NONCE_PLACEHOLDER",
  "ciphertext_tag_b64": "BASE64_CIPHERTEXT_PLACEHOLDER",
  "aad_schema": "customer_payout_aad_v1"
}
```

**Giá trị Base64 là placeholder, không phải ciphertext hợp lệ.** Trong hệ thống thật cần quản lý cả wrapped DEK/DEK reference nếu dùng envelope encryption. Key ID không phải key. Không lưu AAD nhạy cảm nguyên văn trong payload nếu việc đó làm lộ metadata không cần thiết; chỉ lưu cách tái dựng AAD từ nguồn đáng tin.

### PostgreSQL schema minh họa

```sql
CREATE TABLE protected_customer_fields (
    tenant_ref TEXT NOT NULL,
    customer_ref TEXT NOT NULL,
    field_id TEXT NOT NULL,
    record_version BIGINT NOT NULL,
    encryption_format SMALLINT NOT NULL,
    algorithm_id TEXT NOT NULL,
    key_ref TEXT NOT NULL,
    wrapped_dek BYTEA,
    nonce BYTEA NOT NULL,
    ciphertext_and_tag BYTEA NOT NULL,
    aad_schema TEXT NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL DEFAULT now(),
    PRIMARY KEY (tenant_ref, customer_ref, field_id),
    CHECK (octet_length(nonce) = 12),
    CHECK (octet_length(ciphertext_and_tag) >= 16)
);
```

Đây là **lược đồ minh họa**, chưa đủ làm hệ thống sản xuất: khóa ngoại, policy tenant/RLS, validation algorithm/key state, rotation, idempotency, source binding, ACL, backups, encrypted search và version concurrency cần bổ sung. `ciphertext_and_tag` có thể dài hơn plaintext do tag; kích thước cột/index cần thiết kế.

**Không thể lấy `CHECK (octet_length(nonce)=12)` làm bằng chứng nonce không trùng.** Tính duy nhất phụ thuộc toàn bộ quá trình sinh nonce dưới từng DEK, không chỉ trong một bảng.

## 10. Phạm vi khóa: key theo service, tenant, record hay field?

| Granularity | Ưu điểm | Nhược điểm và trade-off |
| --- | --- | --- |
| Một DEK dùng cho nhiều field/record | Ít metadata và KMS operations. | Blast radius lớn, cần kiểm soát nonce/rotation rất chặt. |
| DEK theo tenant | Tách miền khách, dễ quản trị một số trường hợp. | Tenant lớn có lưu lượng cao; key compromise ảnh hưởng nhiều record. |
| DEK theo record | Giới hạn phạm vi nếu lộ một DEK, hỗ trợ quản lý per-record. | Overhead metadata/wrapping và lifecycle lớn hơn. |
| DEK theo field/record | Blast radius nhỏ, có thể hỗ trợ loại bỏ khóa có phạm vi hẹp. | Rất nhiều key/material references, phức tạp vận hành. |
| Tách key theo purpose/domain | Phân biệt fulfillment, finance, identity verification. | Cần quản lý key policy, identity và migration đồng bộ. |

Không có một lựa chọn đúng cho mọi dự án. **Key granularity phải đi cùng access model, throughput, chi phí KMS, kế hoạch xóa, backup và rotation**, không dựa duy nhất vào mức nhạy cảm.

### Nên giữ những gì trong metadata?

- `encryption_format_version`, `algorithm_id` được allowlist.
- `key_ref` và wrapped DEK nếu dùng.
- `nonce`, ciphertext và tag.
- `aad_schema_version`, record/field reference đáng tin.
- `rotation_state` hoặc migration version nếu cần.
- `retention/source lineage` và owner/purpose tham chiếu.
- **Không** lưu raw DEK, plaintext, HMAC secret hay KMS credential cạnh ciphertext.

### Policy metadata gắn với trường dữ liệu

Thay vì để mỗi developer tự quyết định trường nào được decrypt, có thể quản lý một **field-protection registry** liên kết classification, purpose, key domain, AAD schema và action. Ví dụ **YAML mang tính thiết kế**, không phải policy chạy ngay trong KMS hay Spring Boot:

```yaml
field_protection_policy:
  id: customer_payout_fields_v3
  owner: finance_data_governance
  status: APPROVED
  asset_ref: customer_payout
  classification: RESTRICTED
  field_id: bank_account_number
  purpose_refs:
    - PAYOUT_EXECUTION
    - APPROVED_PAYOUT_INVESTIGATION
  storage:
    format_version: 1
    algorithm: AES-256-GCM
    envelope_key_domain: payout_customer_domain
    aad_schema: customer_payout_aad_v1
    nonce_policy_ref: approved_unique_nonce_strategy
  permissions:
    encrypt_workload_refs:
      - payout_write_service
    decrypt_actions:
      - EXECUTE_APPROVED_PAYOUT
      - VIEW_PAYOUT_ACCOUNT_EXCEPTION
    default_disclosure: OMIT
    raw_export_allowed: false
  indexing:
    equality_lookup: DISABLED
  lifecycle:
    retention_policy_ref: payout_record_retention_v2
    crypto_erasure_review_required: true
  review_triggers:
    - purpose_change
    - field_or_schema_change
    - key_policy_change
    - data_recipient_change
```

**Không lấy YAML do client gửi làm authority.** Registry phải có owner, approver, version và quyền sửa; service xác minh các tham chiếu từ nguồn đáng tin. `nonce_policy_ref` chỉ có giá trị khi đã có chiến lược sinh nonce thực thi và kiểm chứng; `algorithm` là lựa chọn bắt buộc trong allowlist. Một trường có nhãn cao nhưng **không cần lưu** vẫn nên bị loại ở bước minimization thay vì mặc định cho phép thu thập sau khi encrypt.



## 11. Mã hóa và giải mã bằng Java JCE: một primitive minh họa

Đoạn dưới minh họa **AES-GCM với nonce 12 byte, tag 128 bit và AAD**. Đây là thành phần mật mã **độc lập**, không phải luồng nghiệp vụ đầy đủ: caller vẫn phải lấy `SecretKey` an toàn từ key service, tạo **AAD canonical** từ metadata đáng tin, xác minh quyền và không log plaintext.

```java
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class FieldAead {
    private static final int NONCE_BYTES = 12;
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    public record EncryptedField(
            String algorithm, String keyRef,
            String nonceB64, String ciphertextTagB64) {}

    public static EncryptedField encrypt(
            byte[] plaintext, byte[] trustedCanonicalAad,
            SecretKey dek, String trustedKeyRef
    ) throws GeneralSecurityException {
        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce); // uniqueness under same key must be managed

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, dek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(trustedCanonicalAad);
        byte[] ciphertextAndTag = cipher.doFinal(plaintext);

        return new EncryptedField(
                "AES-256-GCM",
                trustedKeyRef,
                Base64.getEncoder().encodeToString(nonce),
                Base64.getEncoder().encodeToString(ciphertextAndTag)
        );
    }

    public static byte[] decrypt(
            EncryptedField field, byte[] trustedCanonicalAad,
            SecretKey authorizedDek
    ) throws GeneralSecurityException {
        if (!"AES-256-GCM".equals(field.algorithm())) {
            throw new GeneralSecurityException("Unsupported format");
        }
        byte[] nonce = Base64.getDecoder().decode(field.nonceB64());
        if (nonce.length != NONCE_BYTES) {
            throw new GeneralSecurityException("Invalid nonce");
        }

        byte[] encrypted = Base64.getDecoder()
                .decode(field.ciphertextTagB64());
        if (encrypted.length < TAG_BITS / 8) {
            throw new GeneralSecurityException("Invalid payload");
        }

        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, authorizedDek,
                new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(trustedCanonicalAad);
        return cipher.doFinal(encrypted); // verifies authentication tag
    }
}
```

**Giới hạn và bổ sung bắt buộc:**

1. `SecretKey` phải tương ứng **khóa AES-256** theo chính sách; mã không tự kiểm tra `dek.getEncoded().length` (một số provider không cho export key).
2. `trustedKeyRef` phải liên kết đúng DEK/KEK, không lấy từ client để chọn một key tùy ý. Quá trình unwrap/authorization **không có trong snippet**.
3. `trustedCanonicalAad` phải xác minh cùng record/tenant/field theo cấu trúc chuẩn ổn định; không dùng dữ liệu HTTP tự khai.
4. Nonce ngẫu nhiên chỉ là **một chiến lược**; cần giới hạn usage/key và chính sách uniqueness trên toàn bộ writers.
5. Khi GCM tag sai, `doFinal` ném lỗi xác thực (ví dụ `AEADBadTagException`). Không trả một phần plaintext hoặc fallback sang plaintext.
6. `Base64.getDecoder()` có thể ném `IllegalArgumentException` vì input sai; code gọi phải xử lý theo lỗi định dạng mà **không lộ nội dung payload**.
7. Cần giới hạn kích thước input, kiểm tra payload version/algorithm/key state, tránh resource exhaustion.
8. Plaintext tồn tại trong buffer/heap trong khoảng xử lý; Java `byte[]` có thể được xóa best-effort sau dùng nhưng không bảo đảm xóa mọi bản sao trong JVM/GC. Không giữ plaintext trong entity/cache/traces lâu hơn cần.
9. Không dùng `String` tùy tiện cho secret cực nhạy cảm nếu có lựa chọn xử lý byte buffer phù hợp; vẫn phải xét crash dump, heap snapshot và quản lý session.
10. Không tự sinh key từ password bằng `new SecretKeySpec(password.getBytes(), "AES")`. Cần secret/key management chuyên dụng và KDF nếu có bài toán password-derived key riêng.

**Điểm học:** Primitive mã hóa đúng là **một phần nhỏ** của field-level encryption; tính đúng đắn toàn hệ thống phụ thuộc ranh giới plaintext, quyền decrypt, key management, data flow và disposal.

## 12. Phân quyền decrypt khác với quyền đọc ciphertext

Một người có `SELECT` cột ciphertext không nhất thiết có quyền giải mã. Ngược lại, nếu service giải mã rồi trả dữ liệu cho tất cả người có `READ`, mã hóa cấp trường **không giúp bảo vệ trước lỗ hổng API**.

### Mô hình hai quyết định

1. **Read ciphertext permission:** service được truy cập record ở dạng lưu trữ hay không?
2. **Decrypt and disclose permission:** subject/action/purpose/field nào được phép xem hoặc nhận plaintext?

| Chủ thể | Đọc ciphertext | Dùng DEK/KMS decrypt | Nhận plaintext |
| --- | --- | --- | --- |
| DB backup operator | Có thể cần truy cập backup. | Không mặc định. | Không mặc định. |
| Shipping adapter | Chỉ các shipment được giao. | Có thể cần cho contact trong workflow. | Chỉ field/contact cần giao. |
| Finance report worker | Dữ liệu đối soát đúng scope. | Chỉ field thật sự cần cho tác vụ. | Không mặc định có full customer profile. |
| Analytics aggregator | Thường không cần trường encrypted PII. | Không nên cấp mặc định. | Không. |
| Support view summary | API lấy trường summary. | Không cần decrypt contact nếu chỉ xem status. | Không. |
| Support exception action | Một record/ticket được duyệt. | Có thể cấp decrypt thông qua service có kiểm soát. | Chỉ đúng trường, thời gian và người nhận. |
| KMS administrator | Quản trị policy/key lifecycle. | Không tự có quyền đọc data plane. | Không mặc định. |

**Phân tách IAM/KMS và application authorization:** Điều kiện app có thể xét tenant, assignment và purpose; KMS IAM xét service principal, key và encryption context theo tính năng provider. Nếu KMS chỉ thấy `service_role` mà không biết người dùng cuối, **application phải kiểm soát quyền trước khi dùng role giải mã**, giám sát số lần decrypt và không đưa plaintext vào kênh ngoài phạm vi.

### Vì sao masking nên xảy ra trước khi giải mã khi có thể?

Nếu UI chỉ cần last-four digits của số tài khoản, có thể duy trì **hint được thiết kế và phân loại riêng** nếu hợp lệ, thay vì giải mã toàn bộ giá trị cho mọi request. Tuy nhiên hint có thể là dữ liệu cá nhân/liên kết, cần purpose và retention; không tạo hint khi không cần.

## 13. Service decrypt trong Spring Boot: authorization trước khi lộ giá trị

Một flow tốt:

- Xác minh **actor identity, tenant và record assignment**.
- PDP đánh giá action `VIEW_PAYOUT_ACCOUNT` hoặc `CONTACT_CARRIER`, purpose, key domain và field.
- PEP chỉ cấp đường decrypt khi decision `PERMIT` và obligations đã thỏa.
- Giải mã trong service có quyền hẹp, tránh serialize `Entity` chứa plaintext.
- Tạo **DTO chỉ trường được phép**; không đưa plaintext sang log/event/cache.
- Kiểm tra grant/record version ngay trước disclose khi có yêu cầu chống TOCTOU.

Pseudocode Spring Boot:

```java
PayoutAccountView getPayoutAccount(
        AuthenticatedActor actor, String payoutRef) {

    PayoutMetadata meta = payoutRepository.loadAuthorizedMetadata(
        actor.verifiedTenant(), payoutRef
    );

    if (meta == null ||
        !recordAuthorization.canViewPayout(actor, meta)) {
        throw new AccessDeniedException("Resource unavailable");
    }

    PolicyDecision decision = pdp.evaluate(
        DataUseRequest.forField(
            actor.subjectRef(),
            actor.verifiedTenant(),
            meta.recordRef(),
            meta.recordVersion(),
            "VIEW_PAYOUT_ACCOUNT",
            "APPROVED_PAYOUT_WORKFLOW",
            "bank_account_number"
        )
    );

    if (!decision.permitsAction() ||
        !decision.allMandatoryObligationsSupported()) {
        throw new AccessDeniedException("Action denied");
    }

    EncryptedFieldValue stored = payoutRepository.loadEncryptedField(
        meta.recordRef(), meta.recordVersion(), "bank_account_number"
    );

    // Key reference is verified against trusted encryption metadata.
    // AAD is rebuilt from stable server-side record/tenant/field metadata.
    byte[] plaintext = authorizedFieldCrypto.decryptForDecision(
        stored, meta, decision
    );

    try {
        return payoutViewFactory.minimumApprovedView(plaintext, decision);
    } finally {
        java.util.Arrays.fill(plaintext, (byte) 0); // best effort only
    }
}
```

**Ví dụ là pseudocode về luồng quyền**, không phải Spring component hoàn chỉnh. `minimumApprovedView` không được giữ reference buffer sau khi xóa, và chuỗi/DTO trả ra vẫn chứa giá trị cần bảo vệ ở client. Không mô tả `Arrays.fill` như bảo đảm xóa mọi byte đã tồn tại trong JVM; cần hạn chế crash dump và heap access.

### Chống lạm dụng quyền decrypt

- Đặt **rate/quota** cho decrypt theo action/tenant/subject khi phù hợp.
- Phân biệt `VIEW_MASKED`, `VIEW_FULL`, `EXPORT` và `DECRYPT_BULK`.
- Re-evaluate khi role, ticket, record owner, label hoặc retention state đổi.
- Không cho client lựa chọn `key_ref` hoặc `aad` để tạo “decrypt oracle”.
- Ghi audit metadata, reason code, decision ID; không log plaintext, DEK hoặc encryption context nhạy cảm.
- Với hành động cực nhạy cảm, cân nhắc step-up authentication, dual control hoặc reviewer theo policy.
- Nếu KMS/permission service không dùng được, **không fallback trả plaintext lưu tạm**.

## 14. Các giới hạn của field-level encryption trong database và API

Mã hóa cấp trường làm mất khả năng xử lý trực tiếp một số thao tác SQL trên plaintext.

| Nhu cầu | Vì sao khó? | Lựa chọn thiết kế |
| --- | --- | --- |
| `WHERE email = ?` | AES-GCM dùng nonce tạo ciphertext khác nhau cho cùng plaintext. | Blind index/token được thiết kế riêng nếu thật sự cần equality. |
| `LIKE '%abc%'` / prefix | Ciphertext không bảo toàn chuỗi. | Search index riêng có quyền/giảm dữ liệu, hoặc không hỗ trợ truy vấn này. |
| `ORDER BY encrypted_field` | Giá trị mã hóa không giữ thứ tự plaintext. | Dùng trường sắp xếp ít nhạy cảm hơn hoặc thiết kế query chuyên dụng có review. |
| `SUM/AVG` | DB không đọc được số gốc để tổng hợp. | Tạo aggregate phục vụ mục đích từ luồng được phép, rồi lưu output tối thiểu. |
| `JOIN ON encrypted_field` | Ciphertext randomized không có equality ổn định. | Dùng surrogate reference/token nội bộ. |
| Unique email/phone | DB không xác định trùng từ ciphertext randomized. | Unique trên blind index có rủi ro leakage được đánh giá. |
| Search in documents | OCR/index plaintext có thể lộ dữ liệu đã bảo vệ ở source. | Search schema/ACL, redact/index tối thiểu hoặc không index field đó. |
| Bulk export | Cần decrypt nhiều record tại cùng lúc. | Separate action + approvals, quotas, per-record authorization và export controls. |

**Không tạo lại bản plaintext ở một bảng search để “lấy lại tính năng”** mà không quản trị quyền, classification và retention; như vậy làm mất mục tiêu phân tách của encryption.

## 15. Blind index cho equality search: ích lợi và rủi ro

**Blind index** là một giá trị xác định cho phép so khớp một số trường đã được mã hóa, thường dựa trên **HMAC với khóa chỉ mục riêng** và biểu diễn đầu vào chuẩn hóa.

Ví dụ ý tưởng:

```text
encrypted_email = AEAD_Encrypt(enc_key, email, trusted_aad)
normalized_email = approved_normalize(email)
email_lookup = HMAC(index_key, domain || normalized_email)

Store:
  encrypted_email, email_lookup, encryption_key_ref, index_key_version
```

Đây là **sơ đồ logic**, không phải hàm duy nhất đúng cho mọi hệ thống:

- **Index key phải tách khỏi encryption key**, có domain separation và quản lý như secret.
- Chuẩn hóa (case, Unicode, khoảng trắng, số điện thoại quốc tế) là **quyết định nghiệp vụ**; chuẩn hóa sai có thể làm hai giá trị khác nhau trùng hoặc bỏ sót giá trị cần tìm.
- HMAC output có thể được dùng làm index với length và collision policy phù hợp; không tự cắt xuống vài byte cho “tiết kiệm” nếu chưa phân tích rủi ro.
- Cùng input cho ra cùng index nên rò **equality và tần suất**. Không tự coi blind index là ẩn danh.
- Với miền giá trị **nhỏ/đoán được** (giới tính, mã vùng, boolean, vài mã trạng thái), equality/frequency leakage đặc biệt đáng ngại và không nên được hợp thức hóa chỉ vì dùng HMAC.
- Kẻ có quyền dùng HMAC/decrypt như một **oracle** có thể dò giá trị thông qua thử nghiệm; phải kiểm soát khả năng query và số lượng request.
- Key rotation của blind index có thể cần **rebuild** cho nhiều record và giai đoạn chuyển tiếp.

**Ưu tiên surrogate ID** trong hệ thống nội bộ khi có thể. Nếu chỉ cần join đơn hàng với khách, dùng `customer_ref` đúng scope thay vì tìm cách join bằng email đã mã hóa. Nếu business không cần equality lookup trên PII, **đừng tạo thêm blind index**.

## 16. Vì sao deterministic encryption không phải “bật lên để query được”

Một số công nghệ hỗ trợ mã hóa **deterministic** để cùng plaintext sinh cùng ciphertext. Điều này có thể giúp equality query nhưng:

- Làm lộ quan hệ **hai ciphertext có cùng giá trị**.
- Với trường có miền nhỏ hoặc phân bố đặc trưng, có thể lộ thông tin qua tần suất/giả định.
- Có thể chịu tấn công khi kẻ tấn công kiểm soát giá trị đầu vào và quan sát ciphertext.
- Không tự hỗ trợ prefix/range/sort an toàn.
- Cần primitive và mode được đánh giá cho use case, **không tự dùng GCM với nonce cố định** để tạo deterministic behavior.

**Tái dùng nonce AES-GCM là nguy hiểm và không phải thiết kế mã hóa xác định.** Nếu yêu cầu tìm kiếm theo equality, trước tiên thử surrogate reference, tokenizer/vault hoặc blind index với threat model rõ; chỉ dùng deterministic encryption được thiết kế chuyên dụng khi đã đánh giá leakage và được phê duyệt.

### Không sử dụng “order-preserving encryption” như giải pháp miễn phí

Các kỹ thuật cố giữ thứ tự/so sánh có thể làm lộ cấu trúc đáng kể của dữ liệu và phức tạp về bảo mật. Với reporting/analytics, thường tốt hơn là **xử lý trong một ranh giới được phép rồi xuất kết quả tổng hợp tối thiểu**, thay vì cố bắt ciphertext hỗ trợ mọi phép SQL.

## 17. Thiết kế event, API và service boundary để ciphertext không bị giải mã bừa bãi

Một event `customer_updated` không nên gửi cả `national_identifier` raw chỉ vì source service có quyền giải mã. Consumer thống kê thường chỉ cần metadata khác.

```mermaid
flowchart TD
    SRC[("DB: encrypted identity field")] --> CORE["Identity service có decrypt quyền hẹp"]
    CORE -->|"Scoped authorized use"| OPS["Approved business operation"]
    CORE -->|"Minimal reference event"| BUS["Event bus"]
    BUS --> ANA["Analytics consumer: no raw PII"]
    CORE --> AUD[("Audit: ref + outcome only")]
    CORE --> IDX[("Optional controlled lookup index")]
    SRC --> BK[("Encrypted backup / replica")]
```

**Các điểm cần review**:

1. Web/API response: có trả plaintext hoặc hint ngoài scope không?
2. Message broker: event có mang raw field hay ciphertext/metadata đủ để liên kết cá nhân không?
3. Dead-letter queue: có lưu payload mã hóa nhưng kèm plaintext do exception handler không?
4. Retry/replay: có quyền giải mã ở consumer mới chưa được duyệt không?
5. Search/warehouse: có tạo bản plaintext trong staging table hoặc index không?
6. Tracing: có gắn field vào span baggage hoặc query parameter không?
7. Data export/backup: có vô tình lưu dữ liệu đã decrypt ra CSV/Excel không?
8. Non-production: có copy key hoặc ciphertext cùng key IAM vào staging không?

**Encrypt once at write** không có nghĩa mọi bước sau đó an toàn; khi service có quyền giải mã, mọi **egress path** phải được kiểm soát.

## 18. Dữ liệu phi cấu trúc: JSON, documents và nested fields

Một trường JSON có thể chứa cấu trúc lồng nhau, nhiều field với classification khác nhau. “Mã hóa nguyên document” và “mã hóa một field” tạo trade-off khác.

| Tình huống | Hướng thiết kế | Lưu ý |
| --- | --- | --- |
| JSON chứa email, phone, preferences | Encrypt trường nhạy cảm được chọn hoặc tách bảng theo purpose. | Schema version và canonical path quan trọng cho AAD. |
| Support note tự do | Giảm nội dung nhập, lọc/đánh dấu secret, xem xét encrypt toàn note nếu cần. | Không có field taxonomy cố định; full-text search phức tạp. |
| PDF hợp đồng | Encrypt object hoặc một cấu phần theo kiến trúc file, tạo bản chia sẻ redacted. | PDF metadata, text layer và bản preview vẫn có thể lộ PII. |
| XLSX export | Tránh tạo raw workbook nếu chỉ cần projection. | Hidden sheets, pivot caches, external links và comment. |
| OCR và thumbnail | Được tạo từ tài liệu đã được bảo vệ. | Phải có classification, ACL, retention, deletion riêng. |
| Vector embeddings | Chứa biểu diễn của văn bản nguồn. | Không mặc định là anonymous; indexing/retrieval có thể tiết lộ thông tin. |

Nếu mã hóa cả nội dung file tại object storage, application/worker xử lý preview/OCR có thể cần decrypt; output đó phải được bảo vệ **tương đương hoặc phù hợp theo classification sau review**. **Mã hóa file nguồn nhưng công khai preview/OCR là anti-pattern nghiêm trọng.**

### AAD cho nested field

Không gắn AAD vào JSON path biến đổi tùy ý nếu schema có rename/move; nên có **stable semantic field ID** và schema version. Khi tách một tài liệu hoặc chuyển tenant, cần **giải mã hợp lệ theo AAD cũ, xác minh quyền và mã hóa lại theo AAD mới**. Không copy ciphertext và sửa metadata ngoài để “move field” mà không kiểm tra tag.

## 19. Data minimization vẫn là bước trước encryption

Quy trình đúng về mặt nguyên tắc:

1. **Xác định purpose** cần field nào, ở giai đoạn nào.
2. **Giảm thu thập** và tránh tạo bản sao nếu không cần.
3. **Phân loại data category/label**, xác định owner và kênh chia sẻ.
4. **Đánh giá threat model** cho phần dữ liệu phải lưu.
5. **Mã hóa ở ranh giới phù hợp**, với key/purpose/tenant binding.
6. **Kiểm tra quyền giải mã ở mỗi action**, trả projection/aggregate/hint.
7. **Quản lý retention, xóa, bản sao và key lifecycle**.
8. **Kiểm thử** không có đường lưu hoặc xuất plaintext trái scope.

### Ví dụ nghiệp vụ

Bộ phận Analytics chỉ muốn biết tỉ lệ hoàn tiền theo tuần. Thay vì copy cả `customer_name`, `bank_account` và `support_notes` rồi mã hóa tất cả:

- Dùng data contract chỉ có `week`, `refund_count`, `paid_count`, `amount_minor`, `currency` với scope và aggregation đã review.
- Nếu một giao dịch cần kiểm tra riêng, dùng **drill-down action** theo record với authorization riêng.
- Không mặc định cấp decrypt key cho warehouse hay BI query role.
- Không lưu email/phone “cho tiện join về sau” nếu purpose đã xác định không cần.

**Không thu thập vẫn ít rủi ro hơn thu rồi mã hóa** khi dữ liệu thật sự không cần. Mã hóa cấp trường là biện pháp bổ sung cho phần dữ liệu không thể bỏ.

## 20. KMS/HSM: quản trị khóa và quyền sử dụng

Các vấn đề quản trị bắt buộc:

| Kiểm soát | Mục tiêu |
| --- | --- |
| Key generation | Khóa đủ mạnh từ nguồn ngẫu nhiên tin cậy, đúng provider/algorithm. |
| Key storage | Không hardcode hoặc commit khóa vào git/config; tránh lưu chung với ciphertext. |
| IAM/key policy | Giới hạn `encrypt`, `decrypt/unwrap`, `rotate`, `disable`, `delete` theo service/role. |
| Environment isolation | Prod, staging, test dùng miền khóa/identity tách; không copy khóa prod vào dev. |
| Key purpose/domain | Khóa của identity verification không tự phục vụ analytics. |
| Key rotation | Có version, migration/read-compatibility, rollback và telemetry. |
| Key backup/recovery | Có kế hoạch khôi phục khóa để không làm mất dữ liệu cần giữ. |
| Deletion/destruction | Quy trình phê duyệt, điều kiện pháp lý/DR và bằng chứng; không hủy tùy tiện. |
| Audit | Ghi key ref/action/subject/result tối thiểu, không plaintext/key/token. |
| Alerting | Decrypt đột biến, grant mới, KMS policy drift, key disabled bất thường. |

**Quyền truy cập KMS không đồng nhất với quyền đọc dữ liệu:** KMS kiểm tra principal và chính sách khóa, application kiểm tra user/tenant/record/purpose. Muốn hạn chế rủi ro “service được phép giải mã mọi thứ”, cân nhắc key granularity, biệt lập dịch vụ theo domain và khả năng giới hạn encryption context trên provider phù hợp.

### Khi khóa không sẵn sàng

Nếu KMS timeout, không nên:

- Bỏ mã hóa và ghi plaintext xuống DB.
- Dùng một key dự phòng hardcode trong code.
- Bỏ kiểm tra quyền và đọc từ plaintext cache.
- Ghi raw sensitive input vào DLQ để retry.

Thay vào đó, phân loại lỗi và thực hiện **retry/backoff có giới hạn**, job pending/quarantine và cơ chế vận hành rõ ràng; fail secure cho tác vụ nhạy cảm, đo availability, tránh vô tình mất dữ liệu hoặc tạo dữ liệu chưa được bảo vệ.

## 21. Key rotation: rewrap và re-encrypt khác nhau

**Key rotation** có ít nhất hai tình huống:

1. **Đổi KEK/wrapping key**: có thể **rewrap encrypted DEK** mà không cần mã hóa lại mọi field, nếu cơ chế KMS/provider và policy cho phép.
2. **Đổi DEK/data key**: phải **giải mã rồi mã hóa lại** ciphertext với DEK mới, nonce mới và AAD phù hợp; đây là thao tác nhạy cảm hơn.

Một hệ thống cũng có thể dùng KMS key có version được provider hỗ trợ và tiếp tục giải mã ciphertext cũ bằng key material phù hợp cho đến khi migration diễn ra. Không tự suy “bấm Rotate trong console thì mọi bản ghi dùng khóa mới” — điều đó phụ thuộc primitive và cách quản lý DEK.

### Workflow rotate DEK theo phiên bản

```mermaid
flowchart TD
    A["Inventory records by key_ref/version"] --> B["Approve rotation policy & risk"]
    B --> C["Dry run / subset / backup recovery plan"]
    C --> D["Read old ciphertext + trusted AAD"]
    D --> E["Authorized decrypt with old DEK"]
    E --> F["Encrypt under new DEK + fresh unique nonce"]
    F --> G["Atomic/conditional update expected record version"]
    G --> H["Verify decrypt, tag, AAD and payload invariants"]
    H --> I{"All records & copies migrated?"}
    I -- "Không" --> J["Track pending / retry / reconcile"]
    J --> D
    I -- "Có" --> K["Confirm retention & recovery dependencies"]
    K --> L["Retire old key only after authorized review"]
```

**Không hủy key cũ ngay khi chuyển cấu hình write sang key mới**, vì các bản ghi cũ, queue, cache, exports hoặc backup còn cần giải mã theo nghĩa vụ/khả năng restore. Đồng thời không giữ key cũ vĩnh viễn mà không có owner, scope và review.

### Dual read / single write

Một pattern migration là **ghi mới bằng key version mới**, đồng thời **đọc nhiều version được cho phép** trong giai đoạn chuyển tiếp. Reader dựa vào `key_ref` đáng tin để chọn key, **không thử mọi key tùy ý** hoặc bỏ kiểm tra định dạng khi decrypt thất bại.

Cần giám sát % bản ghi theo phiên bản, lỗi tag/AAD, throughput KMS, latency, số bản vẫn cần key cũ, và kiểm thử restore của snapshot cũ.

## 22. Thay đổi AAD, đổi tenant/record ID và schema migrations

AAD ràng buộc ciphertext vào ngữ cảnh. Khi đổi:

- Mã `field_id` hoặc tên trường.
- Stable record identifier.
- Tenant sau một tác vụ di chuyển dữ liệu có thẩm quyền.
- Cấu trúc AAD/format version.
- Encryption domain và key policy.

…thì **không thể chỉ sửa metadata** rồi kỳ vọng decrypt thành công. Cần có **migration có kiểm soát**:

1. Kiểm tra người/service có quyền trên nguồn và đích.
2. Đọc ciphertext với **trusted old AAD** và old key ref.
3. Giải mã tại boundary được phép.
4. Mã hóa lại với **new AAD** và key/nonce mới theo chính sách.
5. Ghi atomically với expected version hoặc transaction phù hợp.
6. Kiểm tra decrypt test, integrity và format v mới, không log plaintext.
7. Reconcile index, search, backup/read-compatibility, versions.
8. Chỉ retire AAD/format cũ sau khi dữ liệu và recovery requirements đã được đánh giá.

**Không gắn AAD vào field mutable như display name** nếu thay đổi tên làm hàng triệu bản ghi không còn decrypt được. Nên sử dụng **ID ổn định có quản lý vòng đời**, và thiết kế quy trình thay đổi ID thật sự.

## 23. Lỗi migration dữ liệu plaintext sang encrypted fields

Một hệ thống cũ thường có cột `bank_account_number_plain`; triển khai FLE trên production cần kế hoạch không làm rò hoặc mất dữ liệu.

### Quy trình backfill minh họa

1. **Inventory**: xác định tất cả trường/source/replica/export/log/index chứa plaintext.
2. **Threat model và quyền**: chỉ cho migration worker có scope, thời hạn, identity riêng.
3. **Chuẩn bị schema** cho encrypted field và version; DB migration không tự sao chép plaintext ra audit.
4. **Dual-write có kiểm soát** hoặc transaction strategy ngăn lệch giữa giá trị cũ/mới.
5. **Backfill theo batch** với rate limit, key usage limit, nonce correctness, idempotency.
6. **Compare** bằng phép kiểm chứng chỉ tại boundary có quyền, không xuất dump plaintext để so bên ngoài.
7. **Switch reads** sang ciphertext, đặt guard chặn đường read plaintext cũ.
8. **Remove plaintext fields** và những đường ghi cũ sau khi xác minh cutover.
9. **Reconcile copies**: cache, index, event, search, warehouse, ETL, export, staging, logs.
10. **Backup/restore plan**: hiểu rằng snapshot trước cutover **còn có plaintext**, phải bảo vệ và xử lý theo lịch/restore isolation.
11. **Key/version monitoring**: đo lỗi giải mã, backlog và quy trình rollback an toàn.

**Không hủy cột plaintext ngay nếu dữ liệu mã hóa chưa được kiểm chứng có thể đọc đúng**, nhưng cũng không để nó tồn tại lâu vô thời hạn “đề phòng”. Xác định rõ thời gian overlap, owner, access restriction và điều kiện kết thúc migration.

### Idempotency khi retry

Nếu migration worker lặp lại cùng record, không mã hóa lần thứ hai trên ciphertext rồi ghi đè không tương thích. Cần **state/version marker** và conditional update; nếu record thay đổi khi worker đang migrate, re-read/re-evaluate thay vì thay thế giá trị mới bằng dữ liệu cũ.

## 24. Plaintext trong bộ nhớ, cache, log, trace và crash dump

Trường dữ liệu đã mã hóa ở DB vẫn có thể xuất hiện ở nhiều nơi sau decrypt:

| Nơi xuất hiện | Ví dụ rò rỉ | Kiểm soát |
| --- | --- | --- |
| JVM heap / crash dump | `String` hoặc DTO chứa dữ liệu đầy đủ trong snapshot. | Hạn chế vòng đời, quyền heap dump, chính sách crash artifacts và retention. |
| Application log | `logger.debug("customer={}", entity)`. | Không log raw entity; structured metadata tối thiểu. |
| Exception handler | Stack trace in request body/ciphertext/key ref quá chi tiết. | Error code an toàn, không phát nội dung vào client/log. |
| Tracing/APM | Span attribute chứa phone, email, URL key. | Filter/redact sensitive attributes; không trace payload. |
| Cache | Value plaintext được serialize vào Redis/shared cache. | Tránh cache plaintext; nếu cần có scope, TTL, quyền và mã hóa phù hợp. |
| Message/event | Producer đưa decrypted field vào topic analytics. | Schema allowlist, consumer purpose và quyền. |
| Export | CSV/XLSX/PDF ngoài scope mang raw value. | Chỉ tạo bản dẫn xuất cần, đúng recipient và retention. |
| Search/OCR | Index được build từ raw plaintext. | Loại field hoặc quản lý index có ACL/retention đúng. |
| Test/staging | Mã hóa ở prod nhưng clone cùng key vào dev. | Tách môi trường, key/IAM, ưu tiên synthetic. |
| CI/build artifacts | Fixture, console log, failure snapshot. | Test dùng synthetic; kiểm soát log, artifact retention. |

**Ví dụ structured audit** (không chứa plaintext):

```json
{
  "event": "sensitive_field_decrypt_denied",
  "actor_ref": "support_demo_8",
  "tenant_ref": "tenant_demo",
  "record_ref": "customer_demo_027",
  "field_id": "bank_account_number",
  "action": "VIEW_PAYOUT_ACCOUNT",
  "decision_ref": "decision_demo_91",
  "reason_code": "PURPOSE_NOT_APPROVED",
  "outcome": "DENIED"
}
```

Các ID có thể liên kết cá nhân; audit vẫn có classification và retention riêng. Đừng log raw key material, encryption context chứa PII, token, tiền tố/đuôi dữ liệu ngoài nhu cầu hoặc toàn bộ `encrypted_field` chỉ để điều tra lỗi. Có thể ghi algorithm, version, operation ID, latency và loại lỗi đã được phân loại.

### Lỗi xác thực tag phải được xử lý như sự cố dữ liệu

Khi AES-GCM authentication tag không hợp lệ, nguyên nhân có thể là ciphertext bị sửa, AAD sai, key sai, corruption hoặc bug migration. **Không bỏ qua lỗi và trả chuỗi rỗng như giá trị hợp lệ**, không thử ECB/CBC thay thế, không bỏ kiểm tra tag. Fail securely, ghi metadata, cô lập record cần điều tra và theo dõi data integrity theo nghiệp vụ.

## 25. Backup, replica và DR: mã hóa cấp trường có giải quyết tất cả không?

Mã hóa cấp trường có thể làm ciphertext tiếp tục được bảo vệ trong **replica, dump, backup hoặc object export** khi các đường này không giải mã. Tuy nhiên rủi ro vẫn có thể nằm ở:

- Backup của **hệ thống trước khi migration** còn chứa plaintext.
- Backup của **key service/config** chứa credential hoặc quyền unwrap.
- Replica/warehouse được ETL **giải mã trước khi đồng bộ**.
- KMS key bị vô hiệu hóa hoặc mất khả năng phục hồi trong khi snapshot còn cần đọc.
- DR environment được cấp quyền decrypt quá rộng để “restore cho nhanh”.
- Replay event cũ đưa raw plaintext hoặc trạng thái quyền cũ trở lại sau recovery.
- Search index và preview chứa plaintext, không được mã hóa như field ở DB.

### Restore reconciliation

Giả sử ngày D0 tạo snapshot có ciphertext dưới key v1; ngày D1 người dùng yêu cầu xóa hợp lệ và record bị xử lý, ngày D2 hệ thống khôi phục từ D0. Nếu mở API ngay, record có thể **tái xuất hiện** và service có key v1 có thể lại giải mã.

Quy trình phải:

1. Restore vào **môi trường cô lập**, hạn chế IAM/KMS decrypt theo kế hoạch DR.
2. Kiểm tra key version và quyền decrypt cần thiết để xác minh integrity/restore.
3. Áp lại **deletion/restriction ledger** và những policy/role/label changes sau snapshot.
4. Reconcile search, index, cache, event, exports và các bản phát sinh.
5. Thực hiện restore drill có tình huống field AES-GCM tag sai, key bị disable, record đã xóa.
6. Chỉ mở đường phục vụ khi cả **data integrity, permissions, retention và encryption** đạt.

**Không được hủy key cũ chỉ vì key mới đang dùng cho write** khi dữ liệu hợp lệ trong recovery window vẫn cần giải mã. Ngược lại, không giữ key không còn cần vĩnh viễn mà thiếu owner/retention hoặc tách quyền.

## 26. Retention, deletion và crypto-erasure

Khi một record hết mục đích, ciphertext **không được coi là “đã xóa”** chỉ vì không nhìn thấy nội dung. Retention áp cho **bản mã, key references, token mappings, search index, export, log, backup và bản sao** theo từng căn cứ, record type và khả năng liên kết.

### Những hành động khác nhau

| Hành động | Điều xảy ra | Giới hạn |
| --- | --- | --- |
| Xóa ciphertext record/field | Bản mã biến mất khỏi source đang phục vụ. | Bản sao/backup/index có thể còn. |
| Revoke quyền decrypt | Principal không được dùng KMS/app decrypt nữa. | Key vẫn tồn tại, người khác có quyền có thể decrypt. |
| Disable key | Chặn một số operation theo provider/policy. | Có thể reversible; không đồng nghĩa destroy. |
| Destroy DEK/KEK | Mục tiêu làm dữ liệu dưới key không thể giải mã (crypto-erasure). | Phụ thuộc **mọi bản sao của key/material**, backup/escrow và phạm vi key. |
| Remove blind index/token mapping | Giảm khả năng tìm/liên kết giá trị. | Các bản khác vẫn có thể liên kết. |
| Restrict access | Giữ hồ sơ nhưng dừng mục đích truy cập không được phép. | Không phải deletion. |
| Delete export/derived copy | Xóa một bản sao trong phạm vi quản trị. | Bên nhận đã tải có thể còn file. |

**Crypto-erasure (xóa bằng hủy khóa)** có thể hữu ích nếu phạm vi key rất hẹp và **chứng minh được mọi bản giải mã key không còn sẵn có**, bao gồm bản backup, wrapped DEK, cache, escrow và cơ chế phục hồi. **Hủy một KEK chung có thể làm mất toàn bộ tenant/dataset**; không dùng để xóa một cá nhân nếu nhiều record hợp lệ cùng chia sẻ key. Hủy key cũng có thể phá nghĩa vụ bảo toàn, DR và khả năng điều tra.

Một chiến lược có thể kết hợp **xóa record, xử lý bản dẫn xuất và tiêu hủy per-record DEK** khi được duyệt; vẫn phải đánh giá nguồn dữ liệu và điều kiện pháp lý áp dụng. Không tự khẳng định “crypto-shredding luôn tương đương xóa dữ liệu theo mọi luật” hoặc “Ciphertext không còn là dữ liệu cá nhân”.

### Lược đồ quản trị bản sao

```mermaid
flowchart TD
    S["Source encrypted field"] --> REP[("Replica / backup / snapshot")]
    S --> IDX[("Controlled index / blind index")]
    S --> APP["Authorized decrypt at service"]
    APP --> EXP[("Minimal export artifact")]
    APP --> LOG[("Audit metadata only")]
    APP --> CACHE[("Avoid plaintext cache")]
    S --> DELETE["Retention/disposition coordinator"]
    DELETE --> IDX
    DELETE --> REP
    DELETE --> EXP
    DELETE --> AUD["Verification and restore reconciliation"]
```

Sơ đồ minh họa **những nơi có khả năng giữ dữ liệu**, không có nghĩa backup có thể xóa từng record ngay. Khi không thể chỉnh snapshot bất biến, cần retention được duyệt và **re-apply deletion/restriction sau restore** trước serving.

## 27. Bảo vệ file export và chia sẻ sau decrypt

Một user được phép giải mã một field trong ứng dụng không mặc nhiên được **export file có field ấy**. Quyền export phải xét độc lập:

| Yếu tố | Câu hỏi |
| --- | --- |
| Action | `VIEW_HINT`, `VIEW_FULL`, `EXPORT_SUBSET`, `SHARE_EXTERNAL` có khác nhau không? |
| Recipient | Có danh tính/kênh đã duyệt, có thể chuyển tiếp link không? |
| Rows | Chỉ record thuộc tenant/case/period nào? |
| Fields | Có thể bỏ số tài khoản/phone hoặc chỉ gửi token/hint không? |
| Version | Bản export có được kiểm tra đúng artifact version sau khi decrypt không? |
| Format | CSV/PDF/XLSX có field ẩn, formula injection, metadata ngoài scope không? |
| Storage | File được tạo private ngay từ đầu, có encryption/ACL/retention phù hợp? |
| Link | Hết hạn, revoke, grant vs artifact deletion có semantics rõ? |
| Copies | Cache, CDN, download, recipient-side copy và backup đã được xem xét? |

**Hệ thống có FLE trong DB nhưng sinh `full-customers.csv` plaintext và gửi qua bearer link dài hạn đã làm rò mục tiêu bảo vệ.** Nếu đối tác chỉ cần tham chiếu giao dịch để xác nhận thanh toán, hãy gửi token/reference được phê duyệt thay giá trị ngân hàng gốc.

## 28. Tác động lên hiệu năng và khả năng vận hành

Field-level encryption tạo overhead ở các khâu **CPU, payload metadata, KMS, query/index, key lifecycle và support/debugging**. Hiệu năng cần được đo theo tác vụ thật:

| Thành phần | Tác động có thể có | Cách kiểm soát |
| --- | --- | --- |
| Encrypt/decrypt | CPU và bộ nhớ, chi phí copy buffer. | Benchmark theo field size và throughput, tránh decrypt khi chỉ cần aggregate. |
| KMS calls | Network latency, throttling, chi phí, availability dependency. | Envelope encryption, cache DEK có kiểm soát, hạn TTL, quota theo policy. |
| DB storage | Nonce/tag/version và wrapped DEK tăng dung lượng. | Chọn key granularity hợp lý, schema rõ. |
| Index/search | Randomized ciphertext không hỗ trợ equality/range như plaintext. | Re-design query, surrogate ID hoặc index chuyên dụng có threat model. |
| Backup/DR | Cần bảo toàn key versions và restore metadata. | Runbook, restore drill, tách quyền và retention. |
| Rotation | Backfill, dual read, migration và kiểm chứng lớn. | Canary, idempotency, throughput cap, monitoring. |
| Incident response | Khó chẩn đoán nếu chỉ có ciphertext. | Audit metadata và synthetic repro, không log raw data. |

**Không đặt mục tiêu giảm latency bằng cách decrypt mọi field sẵn rồi cache plaintext trên toàn ứng dụng**. Có thể tối ưu bằng **giảm dữ liệu cần decrypt, tái thiết kế projection, dùng token/reference, gom batch hợp lý** và phân tích số lần gọi KMS theo risk.

### Availability và consistency

Nếu KMS không sẵn sàng, nhiều nghiệp vụ có thể thất bại. Do đó cần kế hoạch recovery, giới hạn KMS usage, backoff và cách hiển thị lỗi. Nhưng **availability không phải lý do để tắt mã hóa hoặc bỏ tag verification**. Nếu record encrypt được nhưng không thể decrypt do key missing, cần quarantine/review theo tính quan trọng của nghiệp vụ, không tự ghi đè dữ liệu bằng null.

## 29. Threat detection và audit cho dữ liệu đã mã hóa

KPI chỉ đếm “bao nhiêu field encrypted” **không đủ**. Cần biết quyền, đường giải mã và rò plaintext thực tế.

| Chỉ số / tín hiệu | Ý nghĩa | Khi cần điều tra |
| --- | --- | --- |
| `encrypted_field_coverage` | Tỷ lệ field/asset bắt buộc đã mã hóa ở source và bản mới. | Trường nhạy cảm còn plaintext hoặc format không hợp lệ. |
| `plaintext_copy_inventory_coverage` | Các bản event/log/export/index có được kiểm kê? | Copy mới không owner hoặc không encryption/ACL. |
| `kms_decrypt_by_service_purpose` | Số operation theo domain/identity. | Decrypt tăng cao ngoài lịch nghiệp vụ. |
| `raw_field_view_attempts` | Tần suất yêu cầu xem giá trị đầy đủ. | Support role gọi raw contact không có ticket. |
| `aead_authentication_failures` | Tag/AAD/key mismatch và corruption. | Đột biến trong migration hoặc dữ liệu có dấu hiệu bị sửa. |
| `nonce_reuse_or_generation_errors` | Lỗi chiến lược nonce/key usage limits. | Cần xử lý nghiêm trọng; không tiếp tục dùng key bị ảnh hưởng mà không review. |
| `key_version_distribution` | Tỷ lệ ciphertext theo key/format versions. | Old key còn phụ thuộc bất thường hoặc migration dừng. |
| `kms_policy_drift` | Key policy/IAM thay đổi ngoài approval. | Principal mới có quyền decrypt rộng. |
| `field_scope_violations` | API/export trả field ngoài obligation. | Mapper/DTO/schema thay đổi gây lộ. |
| `decrypt_denied_rate` | Request không đủ purpose/tenant/action. | Lạm dụng hoặc policy config sai. |
| `plaintext_log_findings` | Synthetic markers xuất hiện trong log/traces. | Mã hóa ở DB nhưng log raw payload. |
| `restore_integrity_failure` | Snapshot/keys/record state không khớp sau restore. | Không mở serving trước khi xử lý. |
| `expired_sensitive_artifacts` | File/derived copy còn sau retention. | Cleanup và key deletion/reconciliation. |

**Audit tối thiểu**, ví dụ:

```json
{
  "event": "field_decryption_enforced",
  "actor_ref": "payment_service_demo",
  "asset_ref": "customer_payout",
  "record_ref": "customer_demo_027",
  "field_id": "bank_account_number",
  "purpose_ref": "PAYOUT_EXECUTION",
  "policy_version": 12,
  "key_ref": "payout_key_domain_v4",
  "outcome": "PERMIT"
}
```

Không lưu plaintext, raw DEK, token, bearer URL hoặc full ciphertext trong audit. Key ref và record ref vẫn có thể tiết lộ metadata; áp access/retention riêng và giới hạn scope xem audit.

## 30. Kiểm thử: positive, negative, tamper và lifecycle

Kiểm thử phải xác minh **encrypt/decrypt primitive, quyền sử dụng và toàn bộ đường lưu/đầu ra**. Dùng dữ liệu giả có marker rõ thay hồ sơ thật.

| Test case | Đầu vào / hành vi | Kỳ vọng |
| --- | --- | --- |
| **AEAD roundtrip** | Encrypt và decrypt cùng key/AAD. | Nhận đúng bytes ban đầu. |
| **Ciphertext tamper** | Sửa một byte ở ciphertext. | Tag verification fail; không trả dữ liệu. |
| **Tag tamper** | Sửa tag cuối output. | Decrypt bị từ chối. |
| **AAD tenant mismatch** | Dùng ciphertext tenant A với AAD tenant B. | Decrypt fail. |
| **AAD field mismatch** | Copy ciphertext field `bank_account` sang `phone`. | Decrypt fail nếu AAD binding đúng. |
| **AAD schema migration** | Đọc bằng AAD cũ sau schema đổi. | Hỗ trợ version/migrate đúng; không tự dùng AAD sai. |
| **Nonce uniqueness** | Stress/multiple writers theo key usage design. | Strategy không vi phạm uniqueness constraints và giới hạn key. |
| **Unsupported algorithm** | Client/db record chứa `algorithm=NONE`. | Fail securely, không plaintext fallback. |
| **Key disabled/missing** | Reader không lấy được DEK. | Controlled error/quarantine, không xóa dữ liệu tùy ý. |
| **Key role isolation** | DB reader không có KMS permission. | Không giải mã được nội dung nhạy cảm. |
| **Authorized but wrong purpose** | Actor được xem status, xin decrypt raw account. | Deny. |
| **Cross-tenant API** | User tenant A gọi record B. | Từ chối trước disclose, không rò resource existence ngoài quyền. |
| **Stale approval** | Policy/label/assignment đổi sau khi grant. | Re-evaluate, không dùng quyền stale để decrypt. |
| **Masking obligation fail** | DTO projection không thực thi được. | Không trả raw full field. |
| **Blind index frequency** | Dataset giá trị dễ đoán/trùng nhiều. | Review leakage risk, không tuyên bố anonymous. |
| **Blind index key rotation** | Đổi index key. | Rebuild/migrate có version; equality query không mất/sai logic. |
| **Key rotation while read** | Concurrent access và migration. | Version-aware/idempotent, không mất dữ liệu mới. |
| **Backfill partial** | Job lỗi giữa batch. | Retry an toàn, không double encrypt hoặc giữ plaintext vô hạn. |
| **Raw export attempt** | User có quyền view summary thử `EXPORT_ALL`. | Deny/review, không tạo file. |
| **Event/log leak** | Synthetic marker trong payload đầu vào. | Không xuất hiện plaintext trong log, DLQ, tracer và event ngoài scope. |
| **Object metadata** | Export file có text layer/comment ẩn. | Không phát hành nếu chứa thông tin ngoài scope. |
| **Backup pre-migration** | Restore snapshot còn cột plaintext. | Môi trường cô lập, kiểm soát/dọn/migrate trước phục vụ. |
| **Restore deleted record** | Snapshot chứa dữ liệu đã xóa hợp lệ. | Reapply deletion/restriction trước phục vụ. |
| **Crypto-erasure key scope** | Hủy một DEK dùng chung. | Guard phát hiện sẽ ảnh hưởng record còn nghĩa vụ. |
| **KMS unavailable** | Network timeout trong encrypt/decrypt. | Không lưu plaintext hoặc fallback key hardcoded. |
| **Malformed Base64** | Input field không decode được. | Lỗi định dạng an toàn, không làm lộ nội dung. |
| **Data minimization** | Job analytics chỉ cần tổng doanh thu. | Không decrypt PII và không lưu raw customer field. |

### Bất biến bảo mật

```text
A. Sensitive field plaintext never reaches unapproved storage or consumer.
B. Encrypt operations use approved AEAD mode and unique nonce per key.
C. Decrypt succeeds only with valid key, tag, trusted AAD and authorization.
D. Approval of VIEW_SUMMARY never implies VIEW_RAW or EXPORT.
E. No mandatory field or tenant scope is bypassed by DB/ORM/worker shortcuts.
F. KMS failure never triggers plaintext fallback or hardcoded emergency key.
G. Rotation/migration preserve integrity, versions and recovery dependencies.
H. Deletion/restriction propagate to controllable derived copies and restores.
I. Logging, tracing and audit do not contain plaintext or usable secrets.
J. Field-level encryption never justifies unnecessary collection or retention.
```

**Lưu ý:** Test nonce uniqueness bằng random sampling không thể **chứng minh tuyệt đối** không va chạm; phải review chiến lược nonce, entropy, volume cap, parallel writers và giới hạn key song song với test.

## 31. Anti-pattern và nhầm lẫn thường gặp

**“Bật TDE là có field-level encryption.”** TDE bảo vệ file storage nhưng database query có quyền có thể trả plaintext.

**“Dữ liệu AES ở DB nên API nào cũng được trả full.”** Nếu service decrypt và trả người không được phép, FLE không chặn data leak.

**“Mã hóa mọi dữ liệu có nghĩa là tối thiểu hóa.”** Dữ liệu không cần thì không thu thập/không chuyển/không lưu, thay vì chỉ encrypt.

**“Dùng cùng một nonce AES-GCM cho cùng một account để search được.”** Reuse nonce dưới cùng key phá an toàn; không phải cơ chế tìm kiếm.

**“Bỏ tag check khi hệ thống quá tải.”** Tắt AEAD verification làm dữ liệu không còn được xác thực.

**“AAD là secret, lưu số điện thoại trong AAD cũng không sao.”** AAD có xác thực nhưng **không mã hóa**.

**“Khóa ở env var là tách khỏi ciphertext đủ rồi.”** Nếu mọi service/CI log/backup có cả env và DB, ranh giới yếu; ưu tiên key service/IAM có kiểm soát.

**“Đã encrypt field thì blind index không rò gì.”** Equality, frequency và query oracle có thể lộ thông tin.

**“Hash phone bằng SHA-256 là anonymize.”** Số điện thoại có thể bị dò hoặc liên kết lại; hash nhanh không đủ bảo vệ miền nhỏ và không tự ẩn danh.

**“KMS admin có quyền master key thì phải được xem mọi khách.”** Key admin và data plane access phải tách.

**“AES-256 bảo mật thì không cần rotation hay backup keys.”** Key lifecycle, nonce management và DR vẫn bắt buộc.

**“Key rotation ở KMS tự re-encrypt mọi row.”** KEK rotation, rewrap và DEK re-encryption là các operation khác nhau.

**“Xóa key luôn tương đương xóa một record.”** Phụ thuộc key granularity, bản sao key và dữ liệu vẫn cần giữ theo nghĩa vụ.

**“Ciphertext trong event/embedding không phải dữ liệu cần quản trị.”** Metadata và khả năng liên kết/quyền giải mã khiến các bản dẫn xuất vẫn cần kiểm soát.

**“Mã hóa ở DB nhưng lưu phone trong debug log được.”** Log là một bản sao plaintext khác, làm suy yếu mục đích.

**“Nếu KMS lỗi thì tạm ghi plaintext rồi mã hóa sau.”** Tạo cửa sổ rò rỉ và bản sao không kiểm kê; phải thiết kế fail secure.

**“Encrypt tại ORM converter giải quyết mọi đường xuất.”** Raw query, ETL, batch jobs, entity serialization, logs và index có thể bypass.

**“Đổi tenant chỉ cần thay tenant ID bên cạnh ciphertext.”** AAD binding sẽ không khớp; phải migration có kiểm soát.

## 32. Case study: mã hóa dữ liệu nhận hoàn tiền và liên hệ giao hàng

**Bối cảnh giả định:** Nền tảng thương mại điện tử lưu `orders`, `customer_profiles`, `refund_payouts`, `shipments`, `support_tickets` và `analytics_events`. Một phần dữ liệu được copy sang warehouse và môi trường test. Database có TDE và TLS. Hiện trạng:

- `refund_payouts.bank_account_number` đang lưu plaintext, có trong backup và bản dump lỗi.
- Một API `GET /customers/{id}` serialize nguyên entity, Support chỉ che tài khoản bằng CSS.
- Finance đôi khi export CSV toàn bộ người nhận hoàn tiền để đối soát, dù chỉ cần payment reference, số tiền và trạng thái.
- Shipping partner được cấp file manifest với phone/address của **nhiều đơn ngoài assignment**.
- Warehouse và DLQ lưu full customer updates.
- Nhà phát triển đề xuất mã hóa toàn bộ cột bằng AES-GCM, dùng nonce cố định theo `customer_id` để dễ tìm kiếm, và đặt key trong biến môi trường dùng chung ở staging.
- Một số hồ sơ có nghĩa vụ giữ; một số contact đã hết mục đích giao hàng; backup cần phục vụ DR.

### Nhiệm vụ

1. Viết **threat model** cho database dump, insider, application takeover và export.
2. Xác định **trường nào cần giữ/không cần**, chọn giữa omit, tokenization, masking và FLE.
3. Thiết kế key granularity theo purpose/tenant/record, chỉ ra ai có quyền decrypt.
4. Đề xuất schema ciphertext với `algorithm`, `key_ref`, `nonce`, `tag` và AAD.
5. Giải thích vì sao **nonce cố định theo customer ID** dưới một DEK có thể bị reuse nguy hiểm.
6. Thiết kế authorization cho `VIEW_PAYOUT_ACCOUNT` và `GET_ASSIGNED_SHIPMENT` ở cấp tenant/record/field/action.
7. Đề xuất equality search khi Finance cần tra một account cụ thể, có đánh giá blind index leakage.
8. Xây migration từ plaintext sang ciphertext, bao gồm backfill, dual-write, cutover và old backups.
9. Xác định những đường **plaintext vẫn rò** sau FLE: CSS masking, API, CSV, DLQ, warehouse, logs, test clones.
10. Viết kế hoạch rotation/recovery khi DEK hoặc KMS policy thay đổi.
11. Phân biệt xóa ciphertext record với revoke key, crypto-erasure và backup retention.
12. Đặt ít nhất tám negative tests và năm KPI để chứng minh hiệu quả mà không phá nghiệp vụ.

### Hướng giải tham khảo

| Vấn đề | Thiết kế phù hợp | Vì sao? |
| --- | --- | --- |
| Tài khoản nhận hoàn tiền | Nếu thực sự phải lưu để đọc lại, FLE AEAD với KMS, chỉ cho payout service decrypt. | DB dump không tự có plaintext/key, quyền theo purpose. |
| Finance đối soát | Export `payment_ref`, `amount_minor`, `currency`, `status` đúng kỳ. | Không cần account number raw trong báo cáo định kỳ. |
| Support UI | API server-side projection; chỉ trả summary/hint đã duyệt. | Che bằng CSS không ngăn network leak. |
| Carrier | Trả contact/address của assigned shipments qua API phù hợp. | Không cấp toàn bộ manifest khách khác. |
| Analytics | Aggregate/đúng field allowlist, loại phone/account và raw notes. | FLE không hợp thức hóa data copies thừa. |
| Non-production | Synthetic fixtures và key domain tách prod/staging. | Không mang cùng ciphertext + decrypt capability sang test. |
| Search theo account | Ưu tiên surrogate token/reference; nếu cần blind index, dùng HMAC key riêng và review leakage. | Randomized AEAD không hỗ trợ equality query. |
| Key rotation | Versioned ciphertext/DEK, new writes dùng key mới, migration có kiểm chứng. | Không làm mất hồ sơ/backup còn nghĩa vụ. |
| Retention/erasure | Xử lý source/derived copy, giữ bản cần theo nghĩa vụ, DR reconciliation. | Destroy shared KEK không thể dùng để xóa riêng một khách tùy ý. |

**Các negative tests tối thiểu:** Tag bị sửa; AAD tenant khác; nonce strategy vi phạm constraints; Support gọi raw account; unauthorized bulk export; schema mới tự xuất hiện trong DTO; KMS timeout dẫn tới plaintext fallback; DLQ giữ phone marker; old snapshot phục vụ record đã xóa; migration đọc v1/key mới sai; key deletion làm mất invoice còn nghĩa vụ.

**Chỉ tiêu thành công:** Mã hóa cấp trường phải chứng minh **bảo vệ đúng ranh giới lưu trữ và bản sao**, trong khi những service có quyền giải mã vẫn bị giới hạn theo action, purpose và record. Giảm dữ liệu thừa, kiểm soát log/export, và khả năng khôi phục/xóa là các điều kiện thành công ngang hàng với lựa chọn AES-GCM.

## 33. Checklist triển khai field-level encryption

- [ ] Có data inventory, field taxonomy, classification và purpose cho từng trường cần xét.
- [ ] Đã loại bỏ trường không cần trước khi quyết định encrypt.
- [ ] Có threat model về DB dump, backup, DBA, API, application compromise, KMS và egress.
- [ ] Phân biệt TLS/TDE/storage encryption với FLE ở app và client-side encryption.
- [ ] Với dữ liệu cần đọc lại, chọn AEAD primitive/thư viện được chấp thuận; không tự chế thuật toán.
- [ ] Có chiến lược **nonce uniqueness under same key**, key usage limits và kiểm thử đa writer.
- [ ] AAD được xây canonical từ tenant/record/field/context đáng tin, không chứa secret hoặc dữ liệu không cần.
- [ ] Có format/algorithm/key/AAD versions và metadata đủ cho decrypt/migration.
- [ ] Key references không phải raw keys; encrypted DEKs/KEKs được quản lý qua KMS/HSM hoặc dịch vụ phù hợp.
- [ ] Tách key domain theo purpose/tenant/record theo threat model và năng lực vận hành.
- [ ] IAM/KMS phân biệt quyền encrypt, decrypt/unwrap, rotation, disable/delete và audit.
- [ ] Application authorization kiểm tra subject/action/purpose/tenant/record/field trước decrypt.
- [ ] PEP thực thi ở API/DB/export, không chỉ CSS mask hoặc UI ẩn nút.
- [ ] Field không cần được omit; masked hint chỉ tạo khi tác vụ thật sự cần.
- [ ] Giới hạn decrypt số lượng lớn, quyền raw/export và usage anomaly.
- [ ] AES-GCM authentication failure phải fail securely, không bỏ tag hoặc fallback.
- [ ] Blind index dùng key/domain riêng và review equality/frequency leakage; không tự coi anonymous.
- [ ] Không dùng GCM nonce cố định hoặc tự xây deterministic/range-preserving crypto.
- [ ] Search/analytics/ML có architecture giảm dữ liệu, không tạo plaintext mirror ngoài mục đích.
- [ ] Event, CDC, DLQ, cache, search, OCR, preview, file export và tracing được kiểm tra đường plaintext.
- [ ] Java/ORM code không log raw entity, key, `String` sensitive hoặc crash artifact ngoài quyền.
- [ ] Prod/staging/test tách IAM, key domain và network; ưu tiên synthetic data.
- [ ] Migration/backfill có canary, idempotency, version guard, rollback và kế hoạch loại plaintext.
- [ ] Rotation phân biệt KEK rewrap với DEK re-encryption; key cũ chỉ retire khi không còn dependency hợp lệ.
- [ ] Key failure không gây lưu plaintext hoặc hardcoded fallback.
- [ ] Key backup/recovery và restore drill không phá availability/RPO/RTO.
- [ ] Retention áp cho ciphertext, token mapping, blind index và derived assets, không chỉ plaintext.
- [ ] Crypto-erasure chỉ được khẳng định khi phạm vi key/material và những bản copy đã đánh giá.
- [ ] Restore snapshot áp lại deletion/restriction, label, authorization và key state trước serving.
- [ ] Audit/metrics có reference và outcome tối thiểu; không ghi raw payload/key/token.
- [ ] Negative tests bao gồm tamper, AAD mismatch, stale version, cross-tenant, key disable, log leakage, old backup và bulk export.
- [ ] Có owner chịu trách nhiệm key lifecycle, access review, retention, incident response và periodic verification.

## 34. Tổng kết

**Field-level encryption** tạo ra một ranh giới bảo vệ bổ sung cho **các giá trị cụ thể cần được lưu và sử dụng**. Khi mã hóa tại đúng boundary, database, replica hoặc một số bản backup có thể giữ ciphertext thay vì plaintext; tuy nhiên các thành phần có quyền giải mã vẫn phải chịu kiểm soát **subject, action, purpose, tenant/record/field scope và thời gian**.

Thiết kế có chất lượng đòi hỏi kết hợp **threat model, data minimization, AEAD/nonce/AAD, key hierarchy và KMS, versioned ciphertext, authorization tại PEP, truy vấn/index có đánh giá leakage, rotation/migration, kiểm soát plaintext ở log/cache/export, retention và restore reconciliation**. Không có thuật toán AES nào tự đảm bảo an toàn nếu ứng dụng trả raw field trái quyền hoặc giữ dữ liệu thừa trong nhiều bản sao.

**Kết quả cuối không phải “mã hóa càng nhiều càng tốt”**, mà là **chỉ giữ dữ liệu cần thiết, mã hóa đúng phần cần bảo vệ, giải mã đúng mục đích và đúng người được phép, đồng thời quản lý khóa, bản sao và vòng đời để không tạo đường rò hoặc mất dữ liệu ngoài ý muốn**.



