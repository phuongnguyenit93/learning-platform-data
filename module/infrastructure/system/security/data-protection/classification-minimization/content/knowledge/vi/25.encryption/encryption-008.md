# Key separation

## Mục tiêu học tập

Sau bài học này, người học có thể:

- Giải thích **key separation (tách biệt khóa mật mã)** và vì sao các dữ liệu/hoạt động khác nhau không nên mặc định dùng một khóa có phạm vi truy cập, mục đích và vòng đời chung.
- Phân biệt **mã hóa dữ liệu**, **xác thực toàn vẹn bằng MAC/HMAC**, **chữ ký số**, **khóa cho phiên giao tiếp**, **pseudonymization**, **tokenization**, **hash** và **key derivation**; không tái sử dụng cùng khóa bí mật cho các mục đích mật mã không tương thích.
- Thiết kế ranh giới khóa theo **môi trường, tenant, nhóm dữ liệu, mục đích, dịch vụ, bên nhận và vòng đời**, cân bằng giới hạn tác động khi lộ khóa với chi phí KMS/IAM/vận hành.
- Giải thích quan hệ **Data Encryption Key (DEK)**, **Key Encryption Key (KEK)**, khóa gốc/KMS/HSM và **envelope encryption**; hiểu tại sao phân tách khóa vẫn cần **authorization theo record/field/purpose**.
- Mô tả **AEAD (Authenticated Encryption with Associated Data)**, nonce/IV, AAD, key ID/version, wrapped DEK và metadata tối thiểu cần để giải mã an toàn.
- Thiết kế **rotation, rewrap, re-encryption, revoke, incident response và khôi phục backup**; tránh kết luận thiếu căn cứ rằng đổi khóa, xóa mapping hoặc xóa một key reference đã xóa hoàn toàn dữ liệu.
- Thực hành triển khai ở mức minh họa bằng **Java/Spring Boot, AES-GCM và một giao diện KMS giả định**, cùng YAML policy, SQL metadata, sơ đồ, threat model và test matrix.
- Liên hệ key separation với **data classification, minimization, masking, chia sẻ cho đối tác, retention, xóa, log, backup và dữ liệu kiểm thử** trong toàn bộ vòng đời.

## 1. Key separation là gì?

**Key separation** là nguyên tắc **không sử dụng chung một khóa bí mật hoặc một miền quyền sử dụng khóa cho các công việc, đối tượng hay ranh giới cần bảo vệ khác nhau**, trừ khi đã có lý do kỹ thuật và quản trị được xem xét.

Ví dụ, hệ thống thương mại điện tử có:

- Số điện thoại và địa chỉ người nhận để **giao hàng**.
- Mã giao dịch phục vụ **thanh toán/đối soát**.
- Dữ liệu sự kiện phục vụ **phân tích vận hành**.
- Mapping giữa pseudonym và danh tính thật dùng cho **tái nhận diện có quyền**.
- Dữ liệu **production** và dữ liệu **staging/test**.
- Nhiều **tenant hoặc đối tác** được phân quyền khác nhau.

Nếu mọi dữ liệu dùng **một khóa AES dùng chung** được mọi service biết hoặc có quyền giải mã, một lần lộ khóa hoặc cấp quyền nhầm có thể mở rộng tác động ra ngoài mục đích ban đầu. Nếu dùng các khóa/miền quyền tách biệt phù hợp, việc một bên được phép giải mã địa chỉ của vận đơn thuộc tenant A **không tự tạo khả năng** giải mã hồ sơ thanh toán hoặc dữ liệu tenant B.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, tách khóa là **một lớp bảo vệ của dữ liệu thật sự cần giữ hoặc chia sẻ**. Nó không hợp thức hóa việc thu thập thừa, giữ quá lâu, mở quyền sai hoặc sao chép raw dữ liệu vào log.

> **Nguyên tắc:** **Không cần dữ liệu thì đừng thu/đừng chia sẻ. Nếu cần dữ liệu, chọn đúng ranh giới quyền và khóa; không dùng mã hóa làm lý do giữ lại mọi bản sao.**

### 1.1. Bốn câu hỏi khi thiết kế

1. **Khóa bảo vệ dữ liệu nào?** Một field, object, dataset, tenant, environment hay một họ dữ liệu?
2. **Ai cần dùng khóa để thực hiện hành động gì?** Encrypt, decrypt, wrap, unwrap, sign, verify hay MAC?
3. **Nếu một khóa hoặc identity bị lộ, những gì còn có thể bị ảnh hưởng?** Đây là *blast radius* thực tế.
4. **Khóa và bản mã đi tới đâu trong vòng đời?** API, queue, export, cache, log, backup, đối tác, test và thời điểm hết mục đích.

Một thiết kế chỉ ghi “AES-256 enabled” mà không trả lời các câu hỏi này chưa thể đánh giá sự tách biệt.

### 1.2. Key separation có hai mặt

**Tách biệt vật liệu mật mã:** những mục đích hoặc miền cần cách ly dùng **các khóa khác nhau**, hoặc subkeys được dẫn xuất đúng cách bằng KDF đã được thiết kế cho domain separation.

**Tách biệt quyền sử dụng khóa:** một principal có thể được phép gọi KMS `Encrypt` nhưng **không được `Decrypt`**; một workload có thể dùng một KEK nhưng không được dùng KEK của tenant/môi trường khác.

Chỉ tạo nhiều alias trong cùng KMS mà mọi service đều có quyền `kms:Decrypt` trên tất cả alias có thể tạo **tách biệt trên giấy, không tách biệt quyền thực tế**. Ngược lại, chỉ giới hạn IAM mà dùng cùng một plaintext key xuất ra nhiều ứng dụng cũng làm yếu sự cách ly khi ứng dụng bị chiếm quyền.

## 2. Những khái niệm phải phân biệt

| Khái niệm | Công dụng | Ví dụ | Điều không nên suy ra |
|---|---|---|---|
| **Encryption key** | Mã hóa/giải mã dữ liệu theo thuật toán cụ thể | DEK cho AES-GCM | Không tự bảo vệ khi plaintext đã ra khỏi ranh giới |
| **DEK – Data Encryption Key** | Mã hóa dữ liệu ở cấp object/nhóm dữ liệu | DEK ngẫu nhiên cho một file export | Không nhất thiết là key gốc nằm trong KMS |
| **KEK – Key Encryption Key** | Bao bọc/mã hóa khóa khác | KEK quản lý trong KMS/HSM | Không nên dùng trực tiếp làm DEK nếu kiến trúc chọn envelope |
| **Root/master key** | Cấp trên trong cây khóa hoặc hệ quản lý | Key hierarchy được kiểm soát | Không tự cấp quyền mọi ứng dụng giải mã |
| **HMAC key** | Tạo MAC xác thực tính toàn vẹn/nguồn gốc theo secret | HMAC-SHA-256 cho token nội bộ phù hợp | Không phải khóa để encrypt/decrypt nội dung |
| **Signing private key** | Tạo chữ ký số | Khóa ký một loại assertion | Không được dùng tùy tiện như khóa mã hóa |
| **Public verification key** | Xác minh chữ ký tương ứng | Khóa công khai của bên ký | Không chứa quyền ký thay người phát |
| **TLS/session key** | Bảo vệ kênh giao tiếp | Khóa phiên của kết nối TLS | Không thay encryption at rest hoặc object permissions |
| **Password hash salt** | Tham số không bí mật chống trùng/tiền tính trong password hashing | Salt riêng cho mật khẩu | Không phải encryption key hay pepper |
| **Pepper** | Bí mật tùy chọn trong một thiết kế password hashing | Secret được quản lý tách DB | Không thay thuật toán password hashing chuyên dụng |
| **KDF/HKDF** | Dẫn xuất khóa có miền ngữ cảnh từ key material thích hợp | Subkey có `info="purpose:..."` | Không làm entropy tăng khi đầu vào yếu |
| **Key ID/alias/version** | Tham chiếu đến khóa và trạng thái lifecycle | `kms://prod/tenant-a/contact/v3` | Bản thân ID không phải secret hoặc bằng chứng được phép |
| **AAD – Associated Authenticated Data** | Ràng buộc metadata với bản mã AEAD | Tenant/asset/schema version | Không được mã hóa bí mật bởi AEAD chỉ vì là AAD |
| **Pseudonym/token** | Giảm tiếp xúc với định danh trong workflow | ID scope theo mục đích | Không mặc định là ẩn danh hoặc tự bảo đảm authorization |

### 2.1. Encryption, hashing và tokenization không giống nhau

- **Encryption** cho phép giải mã khi có khóa phù hợp; cần giới hạn nơi dữ liệu được giải mã.
- **Hash** là phép một chiều, không dùng để lấy lại plaintext; hash không khóa của email/điện thoại có thể bị đoán hoặc đối chiếu từ không gian giá trị nhỏ.
- **HMAC** dùng khóa bí mật để tạo giá trị kiểm chứng; nếu dùng cho mã định danh giả theo scope, vẫn phải đánh giá linkability và quyền với key.
- **Tokenization** thay giá trị bằng token, thường có **mapping vault** hoặc phương pháp sinh token; việc truy ngược mapping vẫn là hành động cần quyền/audit.
- **Masking** chỉ giới hạn phần hiển thị; bản rõ có thể vẫn ở API, storage, cache hoặc log.

Cùng một **dữ liệu đã được mã hóa** vẫn có thể bị chia sẻ quá rộng, không phù hợp mục đích hoặc giữ lâu hơn cần thiết. Key separation chỉ xử lý một phần rủi ro.

### 2.2. Domain separation khác data isolation

**Cryptographic domain separation** giúp hạn chế việc một khóa hoặc kết quả mật mã của domain A bị dùng lẫn sang B. Nhưng nếu ứng dụng sau giải mã **trả nhầm plaintext của tenant B** do sai object-level authorization, việc có nhiều DEK **không tự ngăn** lỗi đó khi ứng dụng có quyền giải mã cả hai tenant.

Do vậy một thiết kế đúng cần **key separation + IAM/KMS permissions + object/row/field authorization + purpose limitation + audit**.

## 3. Tại sao dùng chung khóa có rủi ro?

### 3.1. Mở rộng tác động khi secret lộ

Một key được nhúng vào cấu hình và chia cho Checkout, Shipping, BI và Support tạo ra nhiều điểm có thể lộ: environment variables, debug endpoint, core dump, snapshot, CI logs, operator console hoặc máy developer.

Nếu key bị lộ, mọi ciphertext mã hóa bằng key ấy có thể nằm trong phạm vi rủi ro, kể cả dữ liệu **đã xuất từ lâu**, nếu bản mã còn tồn tại và không có lớp bảo vệ bổ sung.

### 3.2. Phân quyền dùng key không đúng nhu cầu

BI chỉ cần số lượng đơn theo tuần. Nếu cấp BI quyền giải mã cùng key dùng cho địa chỉ và thanh toán, BI có thể có khả năng kỹ thuật vượt nhu cầu dù UI hiện chỉ số tổng hợp.

**Biện pháp ưu tiên:** không đưa raw contact/transaction vào BI nếu có thể tổng hợp ở nguồn. Nếu BI thực sự cần dữ liệu được bảo vệ, cấp quyền đúng purpose/field, không tái sử dụng service principal của hệ thống giao hàng.

### 3.3. Dùng chung key làm rotation phức tạp

Một lần nghi lộ khóa buộc nhiều hệ thống cùng chuyển khóa, khởi động migration và duy trì các phiên bản cũ. Việc xóa khóa cũ có thể làm mất khả năng khôi phục dữ liệu còn được phép giữ.

Tách theo phạm vi hợp lý giúp **rotation/revocation có thể khoanh vùng**.

### 3.4. Cùng key dùng cho nhiều thuật toán

Không nên dùng cùng chuỗi secret cho AES-GCM, HMAC, một cơ chế ký độc lập và token định danh mà không có domain separation được thiết kế kỹ lưỡng. Mỗi thuật toán có yêu cầu riêng về cấu trúc/độ dài khóa, reuse và proof assumptions.

**Nguyên tắc thực hành:** sinh khóa độc lập bằng CSPRNG hoặc dẫn xuất subkey qua KDF chuẩn với ngữ cảnh phân biệt; không tự cắt chuỗi secret theo cách tùy ý.

### 3.5. Mã hóa rồi log plaintext vẫn là lộ

Một trường đã mã hóa ở database có thể bị ghi bản rõ khi service decrypt rồi serialize vào log, APM, exception, CSV hoặc event. Việc tách khóa không bảo vệ **các bản plaintext bên ngoài boundary**. Phải thiết kế **không tạo bản sao không cần** trước.

## 4. Các chiều tách khóa quan trọng

| Chiều | Ranh giới cần xét | Ví dụ thiết kế | Rủi ro khi trộn |
|---|---|---|---|
| **Environment** | Production / staging / test / dev | Key hierarchy và IAM riêng | Test workload giải mã production |
| **Tenant/customer boundary** | Tenant A / B | KEK hoặc key scope per tenant khi phù hợp | Compromise của một tenant ảnh hưởng tenant khác |
| **Purpose** | Fulfillment / analytics / support | Key hoặc decrypt grant theo purpose | Dùng key giao hàng để profiling |
| **Data category** | Contact / payment / credentials / mapping | Policy/key domain riêng cho dữ liệu rủi ro khác | Một service giải mã nhiều loại ngoài nhiệm vụ |
| **Service/workload** | Shipping / Payment / BI | Service identity và grant khác nhau | Key share qua nhiều ứng dụng |
| **Cryptographic use** | AEAD / HMAC / signing / wrapping | Key material hoặc KDF subkey tách | Cross-protocol key reuse |
| **Recipient/vendor** | Carrier A / Carrier B | Per-recipient encryption/access khi cần | Một partner dùng key của partner khác |
| **Lifecycle** | Active / archived / revoked / rotated | Key version và migration policy | Không biết bản nào còn giải mã được |
| **Region/account** | Trust boundary vận hành | KMS/IAM theo account/region theo threat model | Quyền xuyên vùng, lỗi DR |
| **Sensitivity/impact** | Dữ liệu định danh cao / aggregate | Key granularity và quyền theo risk | Cấp cùng quyền cho dữ liệu quá khác nhau |

### 4.1. Không phải mọi chiều đều cần một khóa vật lý mới

Tạo một key cho **mỗi field × tenant × service × ngày × đối tác** có thể dẫn đến số lượng khóa khó quản lý, chi phí, vấn đề latency, retention và disaster recovery.

Hãy phân biệt:

- **Ranh giới mật mã thật**: cần key material hoặc KEK khác để hạn blast radius.
- **Ranh giới quyền**: có thể cần IAM/ABAC và encryption context cho cùng KMS root nếu kiến trúc/đe dọa cho phép.
- **Ranh giới dữ liệu**: field projection hoặc không chia sẻ có thể loại hoàn toàn nhu cầu key ở bên nhận.
- **Ranh giới lifecycle**: một DEK cho object/nhóm record có thể giúp xử lý xóa và backup khác nhau.

Quyết định granularity phải dựa vào **threat model, số lượng object, access patterns, khả năng rotate/revoke, retention và yêu cầu khôi phục**.

### 4.2. Không dựa duy nhất vào tên alias

Một alias `tenant-a-secret` không chứng minh chỉ tenant A có thể dùng key. Cần kiểm tra chính sách IAM/KMS grant, workload identity, key policy, encryption context (nếu dịch vụ hỗ trợ), request logs và **negative test cross-tenant**.

### 4.3. Không suy rằng cùng data label ⇒ cùng key

Hai bảng cùng `RESTRICTED` nhưng thuộc **hai mục đích và hai tenant** có thể cần tách khóa. Ngược lại, dữ liệu `CONFIDENTIAL` của một dataset lớn có thể dùng envelope encryption với một KEK đúng scope và **DEK riêng theo object** để kiểm soát hiệu quả.

Classification giúp ưu tiên bảo vệ; không tự thay thế quyết định phạm vi khóa.

## 5. Chọn độ hạt key: field, record, object, dataset hay tenant?

| Phạm vi | Lợi ích | Giới hạn/chi phí | Khi cần xem xét |
|---|---|---|---|
| **Một key cho toàn ứng dụng** | Rất đơn giản | Blast radius lớn, rotation khó | Thường không phù hợp cho nhiều domain nhạy cảm |
| **Per environment** | Không cho test mặc nhiên decrypt prod | Chưa tách tenant và purpose | Gần như luôn là boundary quan trọng |
| **Per data category/purpose** | Hạn quyền theo nghiệp vụ | Phức tạp nếu record có nhiều purpose | Contact vs payment vs mapping |
| **Per tenant KEK** | Khoanh phạm vi giữa tenant | Nhiều key/grants, DR/rotation khó hơn | Multi-tenant có yêu cầu cách ly |
| **Per dataset KEK** | Dễ quản trị domain lớn | Không tách được object bằng KEK alone | Analytics dataset có quyền đồng nhất |
| **Per object/record DEK** | Giới hạn phạm vi DEK, hỗ trợ re-encrypt/xóa chọn lọc | Metadata/wrapped DEK nhiều, KMS usage | File export, hồ sơ/record cần lifecycle riêng |
| **Per field DEK** | Tách field nhạy cảm theo quyền khác nhau | Query/rotation/consistency phức tạp | Các field có quyền/retention khác hẳn |
| **Per recipient encryption** | Bên nhận chỉ giải mã phần được cấp | Key exchange và revoke bản đã nhận khó | Export/offline delivery có ranh giới rõ |
| **Derived subkeys theo scope** | Giảm quản trị nhiều random keys | Phụ thuộc KDF/secret root và context uniqueness | Domain separation có thiết kế được review |

### 5.1. Mô hình mẫu cho e-commerce

- **Production và staging** có key hierarchy độc lập.
- **Contact data** và **payment/transaction secrets** không dùng chung một DEK.
- **Mapping vault** dùng key policy riêng, rất ít service có `Decrypt`.
- **Carrier A** chỉ được lấy contact của đơn mình được phân công; BI **không có quyền decrypt contact**.
- **Mỗi object export** có DEK ngẫu nhiên; wrapped DEK thuộc KEK có scope của workflow được duyệt.
- **Backup** bảo vệ key/restore theo governance riêng; không đưa key plaintext vào backup của ứng dụng.

Đây là một thiết kế tham khảo, không bắt buộc mọi hệ thống phải tạo KEK riêng cho mọi tenant. Phải xem số tenant, data isolation, quotas, latency và rủi ro khi một workload được phép dùng nhiều key.

## 6. DEK, KEK, root key và envelope encryption

### 6.1. Tầng khóa

Trong **envelope encryption**:

1. Tạo **DEK ngẫu nhiên** có entropy và độ dài thích hợp để mã hóa dữ liệu bằng AEAD.
2. Dùng **DEK** mã hóa plaintext thành ciphertext cùng nonce/tag và AAD phù hợp.
3. Dùng **KEK được bảo vệ bởi KMS/HSM** để *wrap* (bao bọc) DEK; tránh để KEK plaintext đi vào service nếu nền tảng cho phép.
4. Lưu **ciphertext, wrapped DEK, nonce, key ID/version, thuật toán và metadata AAD/schema** theo storage contract.
5. Khi đọc, service đã xác thực/được phân quyền gọi KMS để **unwrap** DEK hoặc sử dụng một API cryptographic tương đương, sau đó giải mã trong ranh giới được bảo vệ và chỉ trả projection cần thiết.

```mermaid
flowchart LR
    P[Plaintext cần xử lý] --> E[AEAD Encrypt]
    R[DEK ngẫu nhiên riêng object] --> E
    R --> W[KMS: wrap DEK bằng KEK]
    W --> K[(Wrapped DEK)]
    E --> C[(Ciphertext + nonce + tag)]
    M[Key ID / version + AAD metadata] --> C
    K --> O[(Encrypted object)]
    C --> O
    A[Caller + IAM + purpose/object policy] --> D[Authorized decrypt flow]
    O --> D
    D --> U[KMS unwrap DEK]
    D --> V[AEAD verify + decrypt]
    U --> V
    V --> Q[Only approved field projection]
```

Sơ đồ giản lược: trong AEAD, tag có thể được **gộp vào ciphertext** tùy API. Dữ liệu plaintext và DEK sau unwrap tồn tại trong memory của workload tại một thời điểm; KMS không thể ngăn workload đã được cấp quyền sử dụng plaintext sai mục đích nếu app authorization yếu.

### 6.2. Vì sao không mã hóa toàn bộ dữ liệu trực tiếp bằng root key?

- Root/KEK cần hạn quyền, không nên đi qua mọi application instance.
- Envelope hỗ trợ **DEK per object** và quản lý nhiều object mà không cần gọi KMS trên mọi byte dữ liệu.
- Có thể **rewrap DEK** khi KEK đổi mà không nhất thiết giải mã/ghi lại toàn bộ object.
- Có thể tách **khóa dữ liệu theo object** khỏi **khóa quản trị bao bọc**.

Tuy nhiên, không mặc định gọi “envelope” là an toàn nếu service ghi DEK vào log, dùng nonce sai hoặc được cấp `Unwrap` cho mọi object ngoài scope.

### 6.3. KMS/HSM là ranh giới bảo vệ khóa, không phải phép miễn kiểm soát

Một KMS/HSM có thể quản lý key material và thực hiện thao tác theo identity/policy, nhưng:

- Ứng dụng vẫn có thể **đọc plaintext sau decrypt**.
- Credential IAM bị lạm dụng có thể cho gọi `Decrypt` ngoài nhu cầu.
- Một alias/key policy sai có thể cho cross-tenant hoặc cross-environment access.
- Cache DEK hoặc plaintext trong process có thể bị lộ.
- Backups và exports có thể tạo bản sao nằm ngoài việc KMS quản lý.

Key separation cần **cùng authorization theo data object và operational controls**.

## 7. Ranh giới sử dụng khóa theo purpose

### 7.1. Purpose không phải chỉ một nhãn client gửi

Nếu client đặt header `purpose=P-SUPPORT`, server không được tự tin rằng caller đã được phép giải mã contact chỉ vì chuỗi đúng với registry. Cần gắn:

- Danh tính người/workload đã xác thực.
- Role/scope và delegation hoặc case thực tế.
- Dữ liệu/tenant/object và nhóm trường được phép.
- Purpose từ policy/workflow đáng tin.
- Key operation `Encrypt/Decrypt/Unwrap/Sign` cần thiết.
- Thời điểm, trạng thái tài sản, retention/hold và giới hạn export.

### 7.2. Thí dụ phân chia purpose

| Workload | Được phép dùng gì? | Không được mặc định |
|---|---|---|
| **Checkout** | Encrypt contact khi lưu đơn, write theo scope | Bulk decrypt mọi đơn cũ |
| **Shipping** | Decrypt contact của shipment đã phân công | Payment card/credentials, marketing dataset |
| **Payment** | Key riêng cho dữ liệu giao dịch cần thiết | Decrypt địa chỉ các khách không liên quan |
| **BI Aggregator** | Nhận raw tối thiểu trong một vùng có quyền rồi xuất aggregate; hoặc chỉ nhận aggregate | Decrypt contact và mapping vault toàn bộ |
| **Support** | Decrypt field theo một case đã phân quyền | Bulk export tất cả tenant |
| **Mapping Vault** | Quản lý token↔identity và key riêng | Cho mọi analyst đọc mapping |
| **Log/Tracing** | Ghi metadata/error code tối thiểu | Decrypt payload để ghi nguyên bản |
| **Carrier A** | Chỉ nhận dữ liệu đủ cho đơn được phân công | Có khóa dài hạn giải mã mọi tenant/đối tác |

**Không cố giải bài toán “BI phải thấy metric” bằng cách đưa key decrypt của Shipping sang BI.** Hãy thay luồng dữ liệu bằng aggregate/projection nếu có thể.

### 7.3. Một key có thể bảo vệ nhiều record nhưng caller vẫn cần object auth

Có quyền gọi KEK cho category contact không đồng nghĩa caller được xem **mọi khách trong category**. Tại backend cần object-level checks: order belongs to tenant, shipment assigned to recipient, field allowed for purpose.

Nếu không, KMS policy per-category chỉ giảm blast radius giữa categories, không giảm rò rỉ **giữa các record cùng category**.

## 8. Tách biệt khóa theo tenant và môi trường

### 8.1. Production và staging/test

**Không sao chép khóa production và quyền decrypt production sang staging/test chỉ để chạy tích hợp.** Môi trường test thường có developer, CI jobs, logging và snapshot lifecycle khác.

Hướng thiết kế:

- KMS/key policy, workload identities và data sources **tách theo môi trường**.
- Test dùng **synthetic fixtures** và test-only keys.
- CI không có quyền `Decrypt` production.
- Bản production đã biến đổi dùng cho test nếu thật sự cần phải có đánh giá nguy cơ tái nhận diện, quyền, TTL và ngoại lệ.
- Khi kiểm tra restore/migration, dùng vùng cách ly và quy trình cấp quyền có audit.

Một key alias đặt tên `test-key` nhưng trỏ tới production material hoặc có shared grants **không phải tách biệt thực chất**.

### 8.2. Multi-tenant

Có thể chọn:

- **KEK riêng mỗi tenant**, DEK riêng theo object/record.
- **KEK theo nhóm tenant** cộng encryption context và IAM/ABAC chặt, nếu threat model chấp nhận.
- **Tách toàn bộ key/account/region** cho tenant có yêu cầu cách ly cao.

Không nên kết luận một chiến lược luôn an toàn nhất. Cần xét **số tenant, khả năng KMS key/quota, blast radius, quyền của backend multi-tenant, backup/restore và yêu cầu thu hồi**.

### 8.3. Cross-tenant decryption phải có negative test

Một service đúng workload identity nhưng nhận `tenant_id=B` từ client không được decrypt record B nếu caller thuộc A.

**AAD với tenant ID giúp phát hiện ciphertext bị di chuyển sang context khác**, nhưng không thay authorization. Nếu cùng workload có cả key và bản mã của B, ứng dụng vẫn cần kiểm tra tenant/record/purpose trên server trước decrypt.

### 8.4. Region và disaster recovery

Key hoặc KMS replica ở vùng dự phòng tạo ranh giới mới. Phải biết:

- Key replication có đưa cùng key material tới vùng khác không?
- Ai được quyền kích hoạt và dùng DR keys?
- Có thể restore ciphertext mà không có key tương ứng không?
- Khi revoke/rotate ở nguồn, DR site có cập nhật policy/version không?
- Bản sao ở DR có retention/deletion states phù hợp không?

Không coi “backup encrypted” là đủ nếu quyền restore/decrypt tại DR quá rộng.

## 9. Phân tách key usage: encryption, MAC, signing và wrapping

### 9.1. Không dùng một key cho mọi thuật toán

Ngay cả khi đều dùng “256-bit secret”, key cho AES-GCM không nên mặc định tái sử dụng làm HMAC key, signing key hoặc deterministic pseudonym salt. Mỗi mục đích cần key material tách biệt hoặc subkey từ KDF được thiết kế chính xác.

Ví dụ domain labels của KDF:

```text
context="app:v1/prod/tenant-a/contact/aead"
context="app:v1/prod/tenant-a/identity-pseudonym/hmac"
context="app:v1/prod/tenant-a/event-integrity/hmac"
```

Đây là **nhãn domain ví dụ**, không phải bí mật và không tự bảo đảm an toàn. Một thiết kế dẫn xuất cần thuật toán KDF phù hợp (chẳng hạn HKDF với đầu vào bí mật có entropy đủ), salt/info được chuẩn hóa, xác định version và bảo vệ root key. Không dùng `SHA256(tenantId + password)` để làm khóa AES.

### 9.2. MAC và chữ ký số khác nhau về trust model

HMAC dùng **cùng secret** để tạo và xác minh MAC: ai biết secret có thể tạo MAC hợp lệ. Chữ ký số dùng private key để ký, public key để xác minh, phù hợp khi nhiều bên cần verify mà **không được có quyền ký**.

Không đưa private signing key sang mọi consumer “để họ verify”; chỉ cung cấp public verification key theo cơ chế tin cậy.

### 9.3. KEK không phải HMAC key

Một key quản lý bởi KMS dùng để wrap DEK có policy và mục đích riêng. Không cố dùng output wrapping như mã định danh pseudonym hay làm MAC của application request.

### 9.4. Data key rotation và TLS key rotation độc lập

TLS session keys thường có lifecycle và giao thức khác với DEK lưu dữ liệu. Đổi chứng chỉ TLS không tự đổi dữ liệu mã hóa at rest; đổi DEK không bảo vệ thông tin đã rò qua HTTP logging.

## 10. AEAD, nonce và AAD khi tách khóa

### 10.1. Nên sử dụng authenticated encryption

Với dữ liệu ứng dụng, một thuật toán AEAD chuẩn như **AES-GCM** (khi dùng đúng) cung cấp **mã hóa và kiểm tra tính toàn vẹn**. Chỉ encrypt mà không xác thực có thể gây vấn đề với sửa bản mã.

Thông số phổ biến của AES-GCM:

- Khóa AES có độ dài được nền tảng hỗ trợ; ví dụ **256 bit** khi chính sách yêu cầu.
- Nonce/IV phải tuân yêu cầu thuật toán; **12 byte (96 bit)** là lựa chọn phổ biến cho GCM.
- Authentication tag thường **128 bit** khi dùng Java `GCMParameterSpec(128, iv)`.
- **Nonce không được lặp cho cùng key.** Nếu dùng random nonce, cần phân tích xác suất va chạm theo số lần mã hóa với một key và đặt giới hạn/rotation phù hợp.
- Không bao giờ dùng cùng cặp **(key, nonce)** cho hai plaintext khác nhau.
- AAD phải được **tái tạo đúng byte sequence** khi giải mã.

Các giá trị trên là minh họa cho API cụ thể, không thay tài liệu thuật toán và chính sách an ninh được phê duyệt.

### 10.2. Fresh DEK giảm rủi ro dùng lại nonce

Một DEK ngẫu nhiên riêng cho **mỗi object/operation** giúp dễ quản lý phạm vi nonce hơn so với một key tĩnh mã hóa hàng triệu object. Dù vậy vẫn cần sinh IV đúng, không reuse khi re-encrypt cùng DEK và đánh giá các giới hạn thuật toán.

**Không dùng timestamp, counter không bền, user ID hoặc hash từ plaintext làm nonce** nếu không có thiết kế bảo đảm duy nhất trong key scope. Tránh viết crypto tự chế.

### 10.3. AAD ràng buộc metadata, nhưng không bí mật

Ví dụ AAD gồm:

```text
format_version=2
environment=production
tenant_ref=tenant-a
asset_ref=orders.shipping_details
purpose_ref=P-DELIVERY
object_ref=SHIP-TEST-007
field_ref=recipient_phone
```

Khi decrypt với AAD khác, AEAD tag verification sẽ thất bại nếu metadata đã được dùng nhất quán. Tuy nhiên AAD có thể xuất hiện ở cleartext trong metadata; không đặt secret hoặc dữ liệu cá nhân không cần vào đó.

**Không tin AAD do client tùy ý khai** mà không đối chiếu với identity, object và policy đã xác thực.

### 10.4. AAD không tự giới hạn quyền

Nếu service có key, biết bản mã và metadata đúng, nó có khả năng decrypt dù caller bên ngoài không được phép; AAD chỉ kiểm tra ràng buộc mật mã. Cần authorization và policy ở backend trước khi unwrap/decrypt.

### 10.5. Canonicalization và tương thích phiên bản

Các hệ thống có thể serialize AAD khác nhau: thứ tự field, Unicode, dấu phân cách, chữ hoa, timezone. Vì AEAD dùng **byte sequence**, khác một byte có thể làm giải mã thất bại.

Nên dùng **versioned canonical encoding** (ví dụ UTF-8 với cấu trúc xác định), lưu contract/version rõ và test backward compatibility. Không ghép giá trị không phân tách theo kiểu `"a"+"bc"` và `"ab"+"c"` cùng ra `"abc"`.

## 11. Java AES-GCM: mã hóa field với DEK tạm thời

Đoạn mã sau minh họa **phép mã hóa dữ liệu** với AES-GCM và **DEK ngẫu nhiên sinh mới mỗi lần**. Nó **không** triển khai phần KMS wrapping và access control; phần đó nằm ở tầng service tiếp theo.

```java
import java.nio.charset.StandardCharsets;
import java.security.SecureRandom;
import java.util.Arrays;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;
import javax.crypto.spec.SecretKeySpec;

public final class AesGcmFieldCrypto {
    private static final int KEY_LENGTH_BYTES = 32;  // AES-256
    private static final int IV_LENGTH_BYTES = 12;   // 96-bit nonce
    private static final int TAG_LENGTH_BITS = 128;
    private final SecureRandom secureRandom = new SecureRandom();

    public record EncodedCiphertext(byte[] iv, byte[] ciphertextWithTag) {}

    // Lấy DEK từ KMS generate-data-key API hoặc CSPRNG được phê duyệt.
    public byte[] newDataKey() {
        byte[] key = new byte[KEY_LENGTH_BYTES];
        secureRandom.nextBytes(key);
        return key;
    }

    public EncodedCiphertext encrypt(
            byte[] plaintext, byte[] dek, byte[] canonicalAad) throws Exception {
        requireKey(dek);
        byte[] iv = new byte[IV_LENGTH_BYTES];
        secureRandom.nextBytes(iv);
        SecretKey key = new SecretKeySpec(dek, "AES");
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.ENCRYPT_MODE, key,
                new GCMParameterSpec(TAG_LENGTH_BITS, iv));
        cipher.updateAAD(canonicalAad);
        return new EncodedCiphertext(iv, cipher.doFinal(plaintext));
    }

    public byte[] decrypt(
            EncodedCiphertext blob, byte[] dek, byte[] canonicalAad)
            throws Exception {
        requireKey(dek);
        if (blob.iv().length != IV_LENGTH_BYTES) {
            throw new IllegalArgumentException("Invalid IV size");
        }
        SecretKey key = new SecretKeySpec(dek, "AES");
        Cipher cipher = Cipher.getInstance("AES/GCM/NoPadding");
        cipher.init(Cipher.DECRYPT_MODE, key,
                new GCMParameterSpec(TAG_LENGTH_BITS, blob.iv()));
        cipher.updateAAD(canonicalAad);
        // Authentication tag failure must fail closed: never return plaintext.
        return cipher.doFinal(blob.ciphertextWithTag());
    }

    private static void requireKey(byte[] key) {
        if (key == null || key.length != KEY_LENGTH_BYTES) {
            throw new IllegalArgumentException("Invalid DEK length");
        }
    }

    // Bản gọi phải xóa buffer chứa DEK khi không còn cần
    // và tránh copy/serialize/decode thành String.
    public static void clearKey(byte[] dek) {
        if (dek != null) Arrays.fill(dek, (byte) 0);
    }
}
```

### 11.1. Giới hạn bảo mật của ví dụ

- Hàm tạo DEK sinh ngẫu nhiên ở application. Trong sản phẩm thực tế nên cân nhắc **KMS GenerateDataKey**, wrapping bằng KMS/HSM và chính sách xuất khóa thích hợp; không lưu DEK plaintext vào DB/log.
- Ví dụ **không quản lý nonce reuse across retries nếu caller dùng lại DEK**. Cần thiết kế one-DEK-per-object/operation hoặc counter/uniqueness được bảo đảm theo key scope.
- `canonicalAad` phải là byte sequence được tạo **từ context đã xác thực ở backend**, không phải raw JSON từ client.
- Không bao giờ bắt lỗi tag `AEADBadTagException` rồi trả ciphertext cũ hoặc plaintext fallback.
- Một array `byte[]` được zeroize là nỗ lực hạn chế lưu memory; JVM có thể còn bản copy ở các đối tượng/buffer khác. Tránh chuyển DEK thành `String` và tránh heap dump/log.
- Không truyền **raw key bytes** qua API hoặc cấu hình; dùng KMS access thích hợp.
- Không xem ví dụ này là thư viện mã hóa hoàn chỉnh: cần format/version storage, authorization, key lifecycle, exception mapping, security review và integration tests.

### 11.2. Cách tạo AAD an toàn hơn nối chuỗi tự do

Nên có một **schema ổn định** để encode AAD gồm version, tenant, asset và object scope với length-prefix hoặc một canonical serialization được kiểm chứng. Ví dụ:

```text
AAD(v2):
  length-prefixed("env", "prod")
  length-prefixed("tenant", verifiedTenantRef)
  length-prefixed("asset", "orders.shipping_details")
  length-prefixed("purpose", approvedPurposeRef)
  length-prefixed("object", verifiedShipmentRef)
  length-prefixed("field", "recipient_phone")
```

Đây là pseudocode encoding, không phải chuỗi literal đưa vào cipher. Khi đọc, service phải tái tạo **chính xác byte array** đã dùng lúc mã hóa.

## 12. Tích hợp Spring Boot với KMS và authorization

### 12.1. Ranh giới trách nhiệm

- **Controller/API:** nhận request, xác thực caller và validate input, không lộ nguyên entity.
- **Authorization service:** kiểm tra object/tenant/field/purpose; không lấy quyền từ metadata client chưa xác minh.
- **Policy/key resolver:** xác định key scope, key ID/version từ registry/KMS policy.
- **KMS adapter:** tạo/wrap/unwrap DEK bằng identity và context đã duyệt.
- **Crypto service:** AEAD encrypt/decrypt, không log key/plaintext.
- **Repository:** lưu ciphertext, wrapped DEK và metadata cần thiết.
- **Audit:** ghi identity, purpose, asset, key operation/ref, outcome **không chứa secret**.
- **Lifecycle service:** rewrap/rotate/revoke/deletion theo scope và chính sách được phê duyệt.

### 12.2. Pseudocode quy trình mã hóa

```text
encryptField(authenticatedWorkload, tenantRef, objectRef, field, plaintext):
    require authorized write for tenant/object/field/purpose
    scope = trustedPolicy.resolveKeyScope(environment, tenant, dataCategory, purpose)
    aad = canonicalEncode(version, scope, objectRef, field)
    (plaintextDEK, wrappedDEK, kekRef) = kms.generateDataKey(scope)
    try:
        (iv, ciphertextAndTag) = aeadEncrypt(plaintextDEK, aad, plaintext)
        store encryptedBlob(formatVersion, kekRef, wrappedDEK, iv, ciphertextAndTag,
                            scopedMetadata)
        auditMetadata(operation="ENCRYPT", keyRef=kekRef, outcome="SUCCESS")
    finally:
        clear every reachable plaintextDEK buffer when possible
        minimize plaintext lifetime and copies
```

### 12.3. Pseudocode quy trình giải mã

```text
decryptField(authenticatedWorkload, tenantRef, objectRef, field, purpose):
    require object/tenant/field/purpose authorization
    blob = repo.readEncryptedBlob(tenantRef, objectRef, field)
    require blob.keyScope / formatVersion match trusted policy
    aad = canonicalEncodeFromTrustedContext(blob.formatVersion, scope, objectRef, field)
    dek = kms.unwrap(blob.wrappedDEK, blob.kekRef, requiredEncryptionContext)
    try:
        value = aeadDecryptAndVerify(dek, blob.iv, aad, blob.ciphertextAndTag)
        return only approved field value to authorized consumer
    finally:
        clear reachable DEK buffers, avoid plaintext logs/caches
        auditMetadata(operation="DECRYPT", purpose, asset, outcome, keyRef)
```

Đây là **pseudocode**. Một KMS API có thể dùng tên khác, chỉ hỗ trợ những thuật toán/encryption-context nhất định hoặc quản lý DEK theo cách khác. Không hardcode vendor-specific parameters mà chưa kiểm tra contract hiện hành của nền tảng.

### 12.4. KMS context chỉ đáng tin khi KMS thực thi ràng buộc

Một số hệ KMS hỗ trợ `encryption context` làm AAD hoặc điều kiện policy. Nếu ứng dụng chỉ đính kèm một field `purpose=P-DELIVERY` nhưng IAM cho decrypt mọi context, ranh giới purpose chưa được thực thi bằng KMS.

**Key policy, caller identity, policy context và application object authorization** phải nhất quán. Không công khai các giá trị encryption-context có khả năng tiết lộ danh tính nếu có thể dùng opaque references.

## 13. Format lưu bản mã và metadata tối thiểu

### 13.1. Một encrypted object minh họa

```json
{
  "format_version": 2,
  "algorithm": "AES-256-GCM",
  "kek_ref": "kms://prod/contact/tenant-a/key-v3",
  "wrapped_dek": "BASE64_PLACEHOLDER_NOT_REAL_KEY",
  "iv": "BASE64_12_BYTE_PLACEHOLDER",
  "ciphertext_with_tag": "BASE64_PLACEHOLDER",
  "aad_schema_version": 2,
  "asset_ref": "orders.shipping_details",
  "object_ref": "SHIP-TEST-007",
  "field_ref": "recipient_phone",
  "policy_version": 3
}
```

Đây là **cấu trúc giả lập**, không thể đem giải mã; các placeholder không phải base64 hợp lệ. Tên key URL minh họa có thể lộ cấu trúc nội bộ, cần cân nhắc quyền xem metadata.

### 13.2. Những thông tin cần được bảo vệ

- `wrapped_dek` không phải DEK plaintext; vẫn cần bảo vệ vì khi kết hợp với KMS privileges có thể hỗ trợ giải mã.
- `kek_ref`, version và metadata có thể tiết lộ tenant, data categories, workflow hoặc customer relationship.
- `object_ref` có thể nhận diện gián tiếp.
- IV và ciphertext không cần bí mật như DEK nhưng **không được coi là dữ liệu không cần kiểm soát**; rủi ro từ khả năng suy luận metadata/khôi phục vẫn phải xem.
- AAD schema/version phải được kiểm tra tính nhất quán và integrity; phần AAD được xác thực bởi tag khi giải mã đúng.

### 13.3. Không lưu khóa dưới dạng plaintext cạnh ciphertext

Không đặt `data_key` hoặc `master_password` trong cùng record, application properties, backup hoặc log để “khôi phục dễ”. Một key được “mã hóa” bằng key hardcode trong source code cũng không tạo ranh giới quản trị có ý nghĩa.

### 13.4. Metadata cần versioning

Vì thuật toán, key scope, AAD canonicalization và policy có thể đổi, phải lưu đủ thông tin để giải mã **dữ liệu lịch sử còn được phép giữ**. Không dùng một alias luôn trỏ latest mà không biết object được mã hóa theo version nào.

### 13.5. Chỉ lưu thông tin phục vụ xử lý, không dùng metadata như hồ sơ

Nếu audit/registry lưu mọi `object_ref`, key ID, thời gian decrypt và người truy cập, nó có thể trở thành một tập hành vi có khả năng liên kết cao. **Metadata của encryption cũng cần phân loại, truy cập và retention**.

## 14. IAM, key policy và separation of duties

### 14.1. Mã hóa tách khóa phải đi cùng tách quyền

Một kiến trúc có năm KEK nhưng tất cả workload đều có quyền `Decrypt` với mọi KEK vẫn có **blast radius rất rộng**. Bên cạnh key material, hãy thiết kế **policy theo danh tính có thể xác thực và thao tác cụ thể**.

Các quyền quan trọng cần phân biệt:

- **Create/GenerateDataKey:** tạo DEK hoặc bản mã theo scope được duyệt.
- **Encrypt/Wrap:** mã hóa dữ liệu hoặc bọc DEK.
- **Decrypt/Unwrap:** giải mã hoặc lấy lại DEK; đây thường là quyền có rủi ro cao.
- **Rewrap/ReEncrypt:** đổi key wrapping hoặc chuyển key domain theo workflow.
- **Rotate/Enable/Disable/ScheduleDeletion:** quản trị vòng đời key.
- **Change key policy/grants:** sửa ai được dùng khóa.
- **Read key metadata/audit:** xem trạng thái và lịch sử, không mặc định có khả năng giải mã.
- **Export key material:** nếu nền tảng cho phép, phải được đánh giá cực kỳ hạn chế; nhiều thiết kế nên dùng key không xuất được.

Không phải KMS nào cũng có tên operation y như trên. Điều cần giữ là **sự khác nhau giữa quyền tạo bản mã, quyền giải mã và quyền quản trị**.

### 14.2. Ma trận role mẫu

| Vai trò/workload | Encrypt/Wrap | Decrypt/Unwrap | Quản trị key/grant | Xem key/audit |
|---|---|---|---|---|
| Checkout Writer | Chỉ key domain contact được duyệt | Không mặc định | Không | Metadata của chính flow |
| Shipping Worker | Nếu nghiệp vụ cần | Contact theo tenant/assignment/purpose | Không | Audit liên quan đã hạn quyền |
| Payment Worker | Key domain giao dịch riêng | Chỉ giao dịch thuộc scope | Không | Metadata riêng |
| BI Aggregator | Chỉ khi cần trong vùng được duyệt | Không mặc định contact/raw payment | Không | Thống kê hoạt động |
| Mapping Vault | Token-domain crypto theo policy | Chỉ mapping có quyền | Không trực tiếp sửa grants | Audit re-identification có quyền |
| KMS Admin | Không mặc định cần | Không mặc định cần | Theo quy trình phê duyệt | Key metadata |
| Security/Privacy Reviewer | Không | Không | Review, không tự cấp cho mình | Bằng chứng metadata đúng case |
| SRE/DR Operator | Quyền vận hành giới hạn | Chỉ khi phục hồi được duyệt | Thao tác cấp quyền riêng | Logs/health metadata |
| Test/CI | Chỉ test keys | Không được decrypt production | Không trên production | Test metadata |

**Quyền thực tế phải tính theo tổng các policy/grants/roles**, bao gồm role inheritance, emergency permissions, cross-account grants, assumable roles và break-glass; không chỉ đọc một IAM policy file.

### 14.3. Không để người quản trị tự cấp quyền giải mã dữ liệu

Một admin KMS có quyền đổi key policy và cũng có quyền decrypt mọi tenant có thể tạo rủi ro đáng kể. Tùy threat model, áp dụng **separation of duties**: người quản lý key lifecycle, người phê duyệt grant, người sử dụng key và người review audit là các vai trò được phân quyền khác nhau.

Đối với thao tác nhạy cảm như **cấp cross-account decrypt, key export, disable/destroy key, thay trust policy**, cân nhắc phê duyệt, ghi bằng chứng, hạn thời gian và cảnh báo theo mức rủi ro.

### 14.4. Grants tạm thời phải hết hạn

Support Agent được mở dữ liệu một case không nên có quyền decrypt vô hạn trên toàn bộ key domain. Có thể cấp **scoped, time-bound access** khi nền tảng hỗ trợ và cưỡng chế scope ở application/authorization layer.

Phải thu hồi cả grant, role, service account, cached credential, export permission và bản sao đã tạo khi workflow kết thúc theo chính sách.

### 14.5. Kiểm toán việc dùng khóa mà không lộ plaintext

Một bản audit event có thể ghi:

```json
{
  "event_name": "sensitive_key_operation",
  "actor_ref": "svc-shipping",
  "operation": "DECRYPT",
  "key_ref": "contact-prod-tenant-a-v3",
  "purpose_ref": "P-DELIVERY",
  "asset_ref": "orders.shipping_details",
  "object_scope_ref": "SHIP-TEST-007",
  "authorization_decision": "PERMIT",
  "operation_outcome": "SUCCESS",
  "request_ref": "REQ-TEST-081",
  "occurred_at": "2026-11-30T08:40:00Z"
}
```

Audit này **không chứa DEK, KEK, full plaintext, raw ciphertext dump hoặc secret context**. `object_scope_ref` có khả năng liên kết cá nhân, vì thế bản thân audit phải được bảo vệ. Đừng chỉ audit KMS: một ứng dụng đã cache plaintext có thể đọc lại mà **không phát sinh KMS decrypt** nữa.

## 15. Key rotation, rewrap và re-encryption

**Rotation** là thay khóa hoặc phiên bản khóa theo quy trình; mục tiêu có thể là giảm thời gian một key material được dùng cho mã hóa mới, đáp ứng chính sách, khoanh vùng nguy cơ hoặc phản ứng khi nghi lộ.

Cần phân biệt ba hoạt động:

| Hoạt động | Thay gì? | Có phải mã hóa lại dữ liệu gốc? | Lưu ý |
|---|---|---|---|
| **Đổi alias/key version cho dữ liệu mới** | Cấu hình sử dụng key hiện hành | Không nhất thiết | Data cũ vẫn có key version riêng |
| **Rewrap DEK** | Bản wrapped DEK từ KEK cũ sang KEK mới | Thường **không** cần decrypt/re-encrypt toàn bộ payload | Bảo vệ DEK ở mức wrap, không tự khắc phục DEK đã lộ |
| **Re-encrypt với DEK mới** | Ciphertext, nonce/tag và wrapped DEK | **Có** | Cần đọc plaintext trong vùng an toàn, migration/audit |
| **Revoke/disable key** | Khả năng thực hiện crypto operation | Không tự đổi ciphertext | Có thể mất khả năng đọc dữ liệu hợp lệ |
| **Destroy key material** | Khả năng phục hồi DEK/KEK (nếu đúng phạm vi) | Không phải thao tác overwrite dữ liệu | Crypto-erasure có điều kiện và giới hạn |

### 15.1. Khi nào rewrap là đủ?

Nếu **KEK cũ chỉ cần thay vì chu kỳ vận hành** và không có dấu hiệu DEK/plaintext đã lộ, một hệ có thể dùng KMS rewrap wrapped DEKs để giảm chi phí đọc/ghi payload.

Tuy nhiên nếu **KEK cũ đã bị lộ thực sự** và attacker có các wrapped DEKs cũ, chỉ rewrap ở server **không thể làm bản wrapped DEK mà attacker đã lấy trở nên vô dụng**. Khi đánh giá sự cố, cần biết attacker có những gì, KMS policy, các bản backup và mức độ lộ thực tế.

### 15.2. Khi nào cần re-encrypt?

Nếu **DEK hoặc plaintext thực sự có nguy cơ lộ**, tạo DEK mới và mã hóa lại dữ liệu còn được phép giữ có thể là một bước trong kế hoạch ứng phó. Nhưng re-encrypt **không thu hồi được những bản plaintext hoặc ciphertext+DEK attacker đã sao chép**; cần xử lý sự cố, downstream và nghĩa vụ liên quan.

### 15.3. Quy trình migration phiên bản khóa

1. **Inventory:** xác định asset, key IDs, wrapped DEKs, môi trường, tenant, purpose, backup, export và owner.
2. **Threat/risk assessment:** rotation định kỳ hay có nghi vấn compromise? Key material nào có thể đã lộ?
3. **Chọn chiến lược:** đổi key cho dữ liệu mới, rewrap, re-encrypt hoặc cô lập/thu hồi theo scope.
4. **Phê duyệt:** xác minh service roles, retention, hold, availability và người có thẩm quyền.
5. **Tạo key mới trong KMS:** chính sách/grants đúng mục đích; test negative cross-tenant và cross-purpose.
6. **Định nghĩa format/version:** lưu key ref, thuật toán, AAD encoding và migration marker.
7. **Dry-run/kiểm thử synthetic:** kiểm tra tính toàn vẹn, latency, retry, rollback và lỗi key không có quyền.
8. **Triển khai theo lô:** hạn concurrency, rate, KMS quotas và giám sát.
9. **Dual-read có kiểm soát trong giai đoạn chuyển đổi:** giải mã dữ liệu cũ bằng key tương ứng khi còn được phép; mọi **ghi mới** chuyển sang key version mới theo policy.
10. **Xác minh coverage:** object count, error rates, backups, consumers, exports và dữ liệu bị bỏ sót.
11. **Rút quyền cũ theo quyết định được duyệt:** không disable/destroy khi còn dữ liệu cần restore hoặc đã có ngoại lệ.
12. **Ghi lại residual risk:** những bản mã cũ, bản copy ngoài hệ thống và khía cạnh chưa xác minh.

### 15.4. Không rollback phép mã hóa như rollback config

Một record đã được re-encrypt với key mới có thể không đọc được bằng service chỉ biết key cũ. Key lifecycle và schema rollout phải được **điều phối với DB, consumer, backup và DR**, có idempotency và khả năng phát hiện trạng thái partial.

Không coi alias `latest` đủ để giải mã mọi ciphertext lịch sử. Đừng xóa key cũ trước khi có quyết định theo quyền và bằng chứng coverage.

### 15.5. Thứ tự sự kiện và concurrency

Một worker retry migration version 2 sau khi dữ liệu đã nâng version 3 có thể **ghi đè bản mã mới**. Dùng optimistic locking/compare-and-set hoặc transaction/metadata version theo store; xử lý duplicate jobs một cách idempotent.

Lỗi `KMS unavailable` không được dẫn đến fallback “ghi plaintext để tạm vận hành”. Cần cơ chế chờ/cách ly phù hợp rủi ro và xử lý sự cố rõ.

## 16. Revoke, disable, destroy và giới hạn của crypto-erasure

### 16.1. Revoke quyền khác destroy key

- **Revoke access:** gỡ grant/policy để identity không còn gọi key; không xóa key/ciphertext.
- **Disable key:** ngăn operation trong KMS cho key ở phạm vi áp dụng; có thể ngăn giải mã cả dữ liệu còn hợp lệ.
- **Rotate:** thay key được dùng cho dữ liệu mới hoặc migration; bản ciphertext cũ vẫn cần key cũ nếu chưa re-encrypt/rewrap.
- **Destroy key:** loại bỏ key material theo cơ chế của nền tảng; có thể làm các bản mã tương ứng không còn giải được **nếu không có bản key hoặc plaintext khác**.

Một `key_ref` bị xóa khỏi database **không phải bằng chứng key material đã bị hủy**.

### 16.2. Crypto-erasure có điều kiện

**Cryptographic erasure** có thể làm dữ liệu không thể giải mã bằng cách phá hủy **khóa duy nhất cần thiết** để giải mã, khi có thể chứng minh:

- Dữ liệu chỉ còn tồn tại ở dạng ciphertext được bảo vệ đúng.
- Không còn **DEK plaintext**, key backups, cached decrypted copies hoặc recovery material có thể giải mã.
- Khóa bị hủy có **scope khớp chính xác** với dữ liệu muốn xử lý.
- Không có bản plaintext trong log, export, vendor, queue, cache, snapshot test hoặc cơ chế khác.
- Hệ thống đã tính tới replicas, disaster recovery và key escrow theo chính sách.

Nếu một KEK dùng chung cho hàng triệu object thì **hủy KEK để xóa một record** có thể làm mất quyền đọc của những dữ liệu khác còn cần hợp lệ. Khi cần erasure chọn lọc, thiết kế key granularity từ đầu quan trọng hơn một câu “hủy khóa là xong”.

### 16.3. Hủy khóa có thể không giải quyết dữ liệu đã chia sẻ

Carrier nhận bản rõ tên và địa chỉ để giao đơn. Hủy DEK ở source **không xóa bản CSV, email, cache hoặc backup của Carrier**. Cần quản trị recipient, hợp đồng, permitted use, retention và cách xử lý bản đã nhận theo điều kiện áp dụng.

### 16.4. Key retention không tự có một số ngày cố định

Key material cần tồn tại đủ để giải mã những dữ liệu **còn được phép giữ và phục hồi**, nhưng phải được bảo vệ và loại bỏ khi không còn mục đích theo chính sách. Không áp một mốc xóa khóa chung mà không xem data lifecycle, backup, nghĩa vụ và khả năng phục hồi.

### 16.5. Xóa record nhưng giữ audit metadata

Một workflow xóa có thể giữ **job reference, asset ref đã giảm khả năng liên kết, policy version, action, outcome, target** để chứng minh đúng quy trình. Không lưu lại full plaintext hoặc DEK trong audit trail vì như thế làm mất ý nghĩa minimization.

## 17. Tách khóa và retention của dữ liệu

### 17.1. Gắn key scope với data lifecycle

Một bảng mapping:

| Asset | Purpose | Key domain mẫu | Retention/deletion cần xem |
|---|---|---|---|
| Shipping contact | Giao đơn | `prod/contact/tenant-a` | Workflow vận đơn, bản copy, đối tác |
| Payment transaction | Thanh toán/đối soát | `prod/payment/tenant-a` | Schedule/nghĩa vụ theo bối cảnh |
| BI raw events | Phân tích có scope | `prod/analytics-raw` | Chuyển aggregate, xử lý raw khi hết nhu cầu |
| BI aggregate | Metric vận hành | Không mặc định cần cùng key raw | Cần đánh giá mức nhận diện còn lại |
| Mapping vault | Re-identification có quyền | `prod/identity-vault` | Key và mapping lifecycle độc lập |
| Debug/observability | Chẩn đoán lỗi | Domain bảo vệ log nếu có dữ liệu nhạy cảm | Ưu tiên không log raw payload |
| Export cho đối tác | Mục đích chia sẻ xác định | Key scope per export/recipient khi cần | Expiry và bản đã tải/đối tác |
| Backup/DR | Khôi phục | Backup encryption + key recovery policy | Restore và deletion reconciliation |
| Synthetic test | Kiểm thử | `test/synthetic` | Không dùng production keys |

Đây là cấu hình **tham khảo**, không phải danh sách key phải tạo nguyên xi. Cần tách **policy về thời gian lưu dữ liệu** khỏi **policy về thời gian còn hoạt động của key** nhưng liên kết chúng để tránh xóa sớm hoặc giữ khóa không cần.

### 17.2. Một dữ liệu có nhiều purpose

Một đơn có thể còn cần **mã giao dịch đối soát** sau khi **thông tin liên hệ tác nghiệp giao hàng** hết nhu cầu. Nếu cả record được mã hóa bằng **một DEK duy nhất** và không thể xóa chọn lọc, muốn loại contact nhưng giữ transaction có thể phải **tách field/record/re-encrypt** theo thiết kế.

Không dùng lý do “một field còn nghĩa vụ giữ” để tiếp tục cho mọi role decrypt toàn bộ hồ sơ.

### 17.3. Key separation có thể hỗ trợ xóa chọn lọc, không thay xóa

DEK riêng theo object/field giúp cô lập phạm vi xử lý khi lifecycle khác nhau. Nhưng phải kiểm tra metadata, ciphertext, bản sao, cached plaintext, mapping và backup. Việc xóa DEK phải có **quy trình hợp lệ**, không tự coi là xóa toàn bộ dữ liệu.

### 17.4. Legal hold

Một hold có cơ sở, xác minh theo workflow có quyền, có thể tạm dừng xử lý xóa cho những record cụ thể. Điều này không mặc định cho mọi service quyền decrypt dữ liệu bị giữ.

Phải quản trị **hold scope, role, thời hạn review, key availability và release workflow**, tránh key bị hủy khi dữ liệu vẫn cần giữ hoặc key được giữ vĩnh viễn chỉ vì hold không rõ scope.

## 18. Log, cache, queue và các bản copy ngoài ranh giới khóa

### 18.1. Application logs và APM

Nếu app decrypt số điện thoại để tạo yêu cầu giao hàng rồi ghi:

```java
log.info("sending shipment: {}", fullShippingRequest);
```

thì collector đã có bản plaintext, bất kể DB dùng KMS. Cần:

- Không log full DTO/request/response.
- Structured logs với `event_code`, `asset_ref`, `request_ref` có kiểm soát, `outcome`.
- Không log raw KMS response, wrapped DEK dump, credential hoặc secret.
- Kiểm tra middleware, SQL parameter logging, tracing baggage, exception và crash dump.
- Retention/role riêng cho log, index, archive và vendor APM.

### 18.2. Cache plaintext

Cache bản rõ có thể làm mất lợi ích kiểm soát KMS theo từng lần đọc: service có thể đọc cache mà không gọi decrypt và KMS audit.

Nếu cache thực sự cần:

- Giới hạn theo tenant/object/field/purpose và quyền.
- TTL ngắn tương xứng, không dùng cache key chứa PII/secret.
- Invalidate khi permission, retention, deletion hoặc identity mapping thay đổi.
- Audit data access ở application boundary, không chỉ KMS calls.
- Bảo vệ cache/heap dump/replica, không tự đồng bộ bản rõ sang test.

### 18.3. Queue, retry và DLQ

Một event chứa raw contact đi qua message broker có thể tồn tại ở retry buffer, DLQ, worker logs và consumer storage. Nếu thiết kế cho phép, chỉ phát **tham chiếu và event metadata**, consumer đã phân quyền gọi service để lấy field cần khi xử lý.

Nếu cần gửi payload, mã hóa theo **recipient/purpose key domain** phù hợp, giới hạn consumer access, data classification và retention của message. Không đẩy DEK plaintext kèm event.

### 18.4. Object storage, export và temporary files

Một object mã hóa tại storage có thể trở thành plaintext khi server tạo CSV tạm hoặc người dùng tải về. Phải kiểm soát:

- Recipient và purpose.
- Field/row scope, thời gian link tải và số bản copy.
- File temp, object key, download logs, email attachment.
- Storage lifecycle, versioning, snapshot, archive và access grants.
- Bên nhận có được mã hóa lại dưới key riêng và giữ theo policy nào.

Không dùng **storage encryption at rest** như lý do để cấp quyền `GetObject` cho mọi role.

## 19. Backup, DR và key recovery

### 19.1. Các vấn đề khó

Một backup có thể chứa:

- Ciphertext ứng dụng.
- Wrapped DEKs và key references.
- Database metadata như AAD schema/version.
- Một số plaintext trong log hoặc temp files nếu thiết kế lỗi.
- Policy/hold/deletion states ở thời điểm snapshot.

Khả năng phục hồi phụ thuộc không chỉ bản backup có tồn tại mà còn **còn key/quyền/metadata cần thiết để decrypt đúng dữ liệu**.

### 19.2. Quy trình restore mẫu

```mermaid
flowchart TD
    A[Snapshot được chọn theo quyền] --> B[Restore vùng cách ly]
    B --> C[Kiểm tra integrity + key refs + algorithm/AAD versions]
    C --> D[Kiểm tra quyền truy cập và KMS grants]
    D --> E[Reapply retention/deletion/correction states]
    E --> F[Kiểm tra tenants, recipients, index, cache, replay]
    F --> G{Data + policy validation đạt?}
    G -->|Không| H[Giữ cách ly / khắc phục]
    G -->|Có| I[Chỉ cấp quyền phục vụ đúng scope]
    I --> J[Audit restore và review]
```

Không nhất thiết DR phải copy master key plaintext từ production. Chọn cơ chế KMS multi-region, escrow hoặc recovery đã được phê duyệt theo yêu cầu availability; giới hạn những principal có thể dùng recovery keys.

### 19.3. Failure modes

| Failure | Hậu quả | Phòng ngừa/kiểm chứng |
|---|---|---|
| Backup còn nhưng key đã bị hủy sớm | Không thể khôi phục dữ liệu còn hợp lệ | Key lifecycle mapping tới retention |
| Key còn nhưng AAD/schema version mất | Không giải mã được hoặc giải mã nhầm context | Versioned metadata và restore test |
| DR role có `Decrypt` mọi tenant | Vùng recovery thành điểm rò lớn | IAM scope, grant review, negative tests |
| Snapshot cũ restore quyền đã bị thu hồi | Data access sai sau phục hồi | Reapply policy/identity state |
| Snapshot cũ hồi sinh dữ liệu đã xóa | Sai retention/deletion | Restore reconciliation |
| Backup chứa plaintext log cũ | Key separation không bao phủ bản copy | Minimization và xử lý bản raw tồn đọng |
| Đổi KEK nhưng quên old wrapped DEKs | Migration partial | Coverage inventory, dual-read có kiểm soát |

### 19.4. Không hứa crypto-erasure tuyệt đối từ backup

Việc một key bị disable hoặc một ciphertext bị xóa ở DB không chứng minh đã xóa tất cả plaintext và key copies ở backup, DR, vendor hoặc test. Mức đảm bảo cần được **xác minh trên kiến trúc thực** và mô tả trung thực các giới hạn.

## 20. Chia sẻ cho đối tác và mã hóa theo recipient

### 20.1. Không chia sẻ key production cho vendor để họ đọc dữ liệu

Một phương án sai là gửi key dùng giải mã **toàn bộ contact database** cho Carrier A để họ xử lý file được phép nhận.

Thay vào đó, có thể:

- Cung cấp **payload tối thiểu** qua API đã xác thực, bảo vệ đường truyền.
- Mã hóa **mỗi file export** bằng DEK riêng, chỉ wrap cho recipient theo thỏa thuận.
- Dùng cơ chế trao đổi/key distribution phù hợp nền tảng và đối tác, với identity và key ownership rõ.
- Giảm field/row scope và tạo audit/retention riêng cho bản được chuyển.
- Không cho recipient có quyền giải mã bản của recipient khác nếu thiết kế yêu cầu cô lập.

**Không phải mọi tích hợp đều cần encryption at application layer** nếu TLS, storage encryption và bảo vệ bên nhận đã phù hợp threat model; nhưng bất kỳ lựa chọn nào cũng phải đánh giá các bản rõ ở nơi nhận.

### 20.2. Recipient key rotation và offboarding

Thu hồi public key của recipient hoặc ngừng cấp file mới **không xóa những plaintext đã được họ giải mã**. Phải có quy trình contract/permitted-use, onward sharing, expiry, deletion/correction và xác minh trong phạm vi có thể.

### 20.3. Double encryption không tự tăng privacy

Mã hóa hai lớp nhưng trao cả hai key cho cùng một workload hoặc export trọn hồ sơ ngoài mục đích có thể không tạo thêm bảo vệ đáng kể. Ưu tiên **không chia sẻ, giảm field, row, recipient và thời gian** trước khi thêm lớp mật mã.

### 20.4. Phân tách trách nhiệm bên gửi và bên nhận

Sender chịu trách nhiệm giới hạn dữ liệu, xác thực người nhận và quản trị transfer; recipient chịu trách nhiệm lưu và sử dụng trong phạm vi được phép theo vai trò/thỏa thuận. Bằng chứng từ **sender transfer success** không chứng minh recipient đã xóa mọi bản sao.

## 21. Key separation trong pseudonymization và dữ liệu phân tích

### 21.1. Tách key để tránh linkability ngoài purpose

Một hệ thống dùng cùng HMAC key cho `customer_id` trong **shipping, analytics, marketing và vendor exports** sẽ tạo token ổn định dễ liên kết giữa các mục đích, ngay cả khi tên/email không hiện diện.

Một giải pháp có thể dùng:

- Subkey hoặc HMAC key **theo purpose/tenant/recipient/time window** được thiết kế đúng.
- Mapping vault tách quyền và retention.
- Không cấp key mapping cho analyst nếu họ chỉ cần aggregate.
- Giới hạn join/row scope, kiểm tra các thuộc tính hiếm.
- Deletion/correction workflow cho token và datasets liên quan.

**Pseudonymized data vẫn có thể là dữ liệu cá nhân hoặc có thể liên kết**, tùy bối cảnh và nguồn bổ sung. Key separation giảm một số nguy cơ nhưng không tự tạo tính ẩn danh.

### 21.2. Deterministic encryption cần thận trọng

Nếu ứng dụng dùng deterministic encryption để so sánh bằng nhau, cùng plaintext có thể sinh cùng ciphertext/token, từ đó lộ **mẫu lặp/frequency** hoặc tạo khả năng join ngoài mục đích.

Không tự thay AES-GCM bằng cách dùng nonce cố định để có ciphertext xác định; reuse nonce với GCM **nguy hiểm**. Nếu có yêu cầu tìm kiếm hoặc equality matching, phải chọn thiết kế chuyên biệt đã được review, đánh giá leak patterns, key separation và data minimization.

### 21.3. Analytics tốt hơn với aggregate khi có thể

Nếu mục đích là “tỷ lệ giao đúng hạn theo tuần”, **BI không cần key để decrypt số điện thoại từng khách**. Có thể tổng hợp trong vùng nguồn có quyền và chỉ chuyển carrier code, period, counts.

Đừng làm phức tạp hóa bằng một kho raw encrypted mà mọi analyst có quyền decrypt chỉ vì metric cần aggregate.

## 22. Threat modeling cho key separation

### 22.1. Những threat cần kiểm tra

| ID | Kịch bản | Điểm yếu | Hướng kiểm soát |
|---|---|---|---|
| `K-01` | Test service đọc ciphertext production | Dùng chung key/grant cross-env | KMS hierarchy và workload IAM riêng |
| `K-02` | Tenant A decrypt dữ liệu tenant B | Shared role + thiếu object-level auth | Tenant scope, KMS policy, negative tests |
| `K-03` | Shipping decrypt payment data | One global key hoặc all-keys grant | Key domain per purpose/category |
| `K-04` | Lộ DEK qua log/heap dump | Debug raw key/plaintext | Không log secrets, giảm lifetime, ops hardening |
| `K-05` | Nonce bị dùng lại với cùng GCM key | Retry/counter/IV lỗi | Fresh DEK/nonce uniqueness design |
| `K-06` | Metadata/AAD bị tráo scope | Không bind tenant/asset/field | Authenticated context và server authorization |
| `K-07` | KMS grant quá rộng hoặc role giả | Identity/permission drift | Least privilege, policy review, monitor |
| `K-08` | Key cũ bị disable trước khi rewrap | Incomplete key inventory | Migration validation, rollback plan trước destructive step |
| `K-09` | Khóa mapping dùng cho cả analytics và vendor | Global pseudonym stable | Scoped keys, mapping control |
| `K-10` | Crypto-erasure nhầm key dùng chung | Không đúng granularity | Per-object key planning, impact analysis |
| `K-11` | Vendor giữ file plaintext sau offboarding | Khóa sender không ảnh hưởng bản copy | Sharing lifecycle, contract, confirmation |
| `K-12` | DR restore ciphertext nhưng thiếu key/AAD | Key recovery không được test | Restore drills và versioned metadata |
| `K-13` | Admin có quyền tự cấp decrypt cho mình | Thiếu separation of duties | Dual control/review, audit key policy changes |
| `K-14` | Ứng dụng fail-open sang plaintext khi KMS lỗi | Fallback không an toàn | Reject/queue/circuit breaker theo policy |
| `K-15` | SQL/BI export bản rõ ngoài purpose | Chỉ bảo vệ at rest | Field/row/purpose projection và audit |
| `K-16` | Old key material ở backup/test | Copy inventory không đầy đủ | Retention, environment isolation, key inventory |

### 22.2. Risk register mẫu

```yaml
risk_id: KEYSEP-TEST-012
scope:
  asset: orders.shipping_details
  environment: production
  tenant_scope: per_tenant
  purpose: P-DELIVERY
  data_category: contact_information
scenario:
  actor: compromised_multi_tenant_shipping_workload
  boundary: application_to_kms_and_data_store
  weakness: decrypt_grant_valid_for_all_tenants
  potential_impact:
    - unauthorized_cross_tenant_decryption
    - exposure_of_delivery_contact_information
assessment:
  likelihood: needs_contextual_review
  impact: potentially_high
  assumptions:
    - per_tenant_object_identifiers_are_available
    - trusted_tenant_authorization_runs_server_side
controls:
  - object_level_authorization
  - per_tenant_key_policy_if_appropriate
  - verified_kms_key_scope
  - audit_decrypt_and_bulk_read
  - negative_cross_tenant_tests
evidence:
  test_ref: synthetic-cross-tenant-test
  review_state: not_yet_verified
ownership:
  business_owner: logistics
  technical_owner: security-platform
  security_reviewer: application-security
review_triggers:
  - new_tenant
  - iam_grant_change
  - new_recipient
  - key_rotation
  - backup_restore_change
```

Đây là dữ liệu học tập, không kết luận có lỗ hổng thật. **Đánh giá rủi ro phải dựa vào key/grant inventory, data flows và thực thi**, không chỉ vào tên role.

## 23. Kiểm thử key separation end-to-end

Không chỉ test “ciphertext giải mã được”, mà phải test **không giải mã được khi sai key/context/quyền**, lifecycle và các bản copy.

### 23.1. Test matrix

| Test | Tình huống | Kết quả mong đợi |
|---|---|---|
| **Round trip** | Encrypt/decrypt đúng DEK + AAD | Plaintext khớp với fixture |
| **Wrong DEK** | Giải mã với key khác | Xác thực AEAD thất bại, không trả plaintext |
| **Wrong AAD** | Đổi tenant/asset/field trong AAD | Tag validation fail |
| **AAD order/version** | Serialize khác thứ tự/encoding | Phát hiện/không silent decrypt sai |
| **Tampered ciphertext** | Sửa một byte ciphertext/tag | Fail closed, không fallback |
| **Nonce uniqueness** | Mã hóa nhiều object trong key scope | Không reuse pair key+nonce theo thiết kế |
| **Cross-environment** | Staging gọi key production | KMS/IAM từ chối |
| **Cross-tenant** | Actor tenant A yêu cầu B | Object/tenant + KMS policy ngăn |
| **Wrong purpose** | BI yêu cầu decrypt shipping contact | Không được quyền dù có ciphertext |
| **Wrong algorithm use** | Dùng HMAC key như AES key | Bị chặn bởi key registry/design |
| **Key ID spoofing** | Client chỉ định alias key khác | Server policy không tin claim tùy ý |
| **Unauthorized unwrap** | Service chỉ có Encrypt gọi Unwrap | Từ chối và audit |
| **KMS policy drift** | Grant mới mở rộng key usage | CI/review/monitor phát hiện |
| **Per-object DEK** | Hai object độc lập | Không dùng chung DEK khi policy yêu cầu |
| **Rewrap** | Chuyển KEK V2→V3 | Payload giữ nguyên, decrypt với new wrap chính xác |
| **DEK rotation** | Re-encrypt bằng DEK mới | IV/tag/metadata mới, dữ liệu đọc đúng |
| **Old key retirement** | Còn object dùng key V1 | Không xóa sớm; coverage finding |
| **Compromised DEK scenario** | DEK bị giả định lộ | Kế hoạch re-encrypt và residual risk rõ |
| **KMS outage** | KMS không phục vụ | Không ghi plaintext hoặc fail-open |
| **Retry/out-of-order** | Migration V2 retry sau V3 | Version check, không rollback |
| **Bad wrapped DEK** | Ciphertext key blob bị hỏng | Fail closed, không biến thành public/null |
| **Log/APM** | Fixture marker giả đi qua error path | Không raw key/plaintext vào logs |
| **Cache** | Decrypt rồi đổi quyền | Cache invalidated hoặc luôn reauthorize |
| **Export** | Partner A nhận file B | Không decrypt hoặc đọc ngoài recipient |
| **Pseudonym scope** | Cùng subject hai purpose | Không dùng chung token nếu policy yêu cầu tách |
| **Staging/test** | Test fixtures với test KMS | Không dùng production material |
| **Backup restore** | Restore old snapshot | Đọc được data hợp lệ và reconcile deletion |
| **Crypto-erasure** | Xóa một object theo key granularity | Không ảnh hưởng object còn giữ hợp lệ |
| **Hold/revocation** | Hold đúng scope; revoke role | Lifecycle tuân quyết định, hạn quyền |
| **Audit completeness** | Key operation và data read từ cache | Có evidence đúng boundary, không log secret |

### 23.2. Kiểm chứng trên từng boundary

- **Unit test:** encrypt/decrypt đúng/sai AAD, tag failure, key length, metadata format.
- **Integration test:** KMS IAM, key grants, key disabled, error/retry và environment separation.
- **Authorization test:** actor/tenant/object/purpose, export, decrypt, mapping vault và direct storage path.
- **Data-flow test:** event consumer, cache, log, APM, file export, vendor, staging.
- **Lifecycle test:** rotate/rewrap/re-encrypt, old key, retention, hold, deletion/restore.
- **Operational test:** backup restore, KMS outage/rate limit, audit gap, policy drift.

Sử dụng **dữ liệu synthetic**, không cố tình lộ DEK/credentials thật để “chứng minh test”.

### 23.3. Không xem một test thành công là đủ

Một unit test AES-GCM PASS không chứng minh IAM đúng, tenant không bị lẫn, đối tác xóa bản cũ hoặc log không có plaintext. Bằng chứng phải chỉ rõ **môi trường, version, key domain, phạm vi, điểm chưa kiểm tra và owner**.

## 24. Chỉ số vận hành và giám sát

| Chỉ số | Dùng để đánh giá | Tránh |
|---|---|---|
| `key_scope_coverage` | Asset nhạy cảm đã có key policy phù hợp? | Chỉ đếm key tồn tại |
| `cross_domain_grants` | Workload nào có quyền trên nhiều domain? | Gắn nhãn “an toàn” nếu chỉ tên alias khác |
| `decrypt_operations_by_purpose` | Decrypt có tương xứng workflow? | Ghi object/subject ID làm metric label |
| `failed_decrypt_context_checks` | Sai AAD/tenant/purpose bao nhiêu? | Log raw input/ciphertext vào metric |
| `key_version_skew` | Object còn wrapped bằng key cũ? | Tự destroy old key khi còn data hợp lệ |
| `rotation_backlog` | Bao nhiêu object chưa rewrap/reencrypt? | Coi zero backlog khi đã bỏ sót assets |
| `kms_access_denials` | IAM/grant hoặc caller bất thường? | Không phân biệt lỗi config và thử sai |
| `key_policy_change_events` | Thay grants/key state không qua review? | Chỉ xem KMS audit mà quên IAM role trust |
| `raw_secret_log_findings` | Logs có plaintext/DEK/credential không? | Lưu chính secret trong finding |
| `restore_key_mismatch` | Snapshot không đọc được vì key/schema? | Bỏ qua DR trong coverage |
| `crypto_erasure_scope_findings` | Key destruction ảnh hưởng ngoài record định xóa? | Tự khẳng định xóa mọi bản copy |
| `vendor_plaintext_copy_findings` | Bản export ngoài KMS có lifecycle? | Đồng nhất sender key revoke với vendor deletion |

### 24.1. Detection không làm lộ dữ liệu

Audit events và metrics nên ghi **key ID đã giảm lộ thông tin, actor/workload, purpose, operation, outcome, count và policy version**, không chứa plaintext, full ciphertext, DEK bytes hay secret metadata. Sử dụng role/case scope khi cần truy vấn chi tiết.

### 24.2. Cần review key inventory định kỳ

Một key không dùng trong nhiều tháng có thể vẫn cần cho backup hoặc ciphertext lịch sử. Một key được gọi liên tục có thể là hoạt động hợp lệ của worker hoặc dấu hiệu quyền rộng bất thường. Quyết định phải dựa **purpose, data inventory, lifecycle và bằng chứng**, không chỉ tần suất sử dụng.

## 25. Case study: tách khóa cho giao hàng, thanh toán và BI

### 25.1. Bối cảnh

Một nền tảng bán hàng có:

- **Checkout API:** nhận thông tin giao hàng và trạng thái đơn.
- **Order DB:** lưu contact và một số dữ liệu giao dịch.
- **Shipping Worker:** lấy địa chỉ và điện thoại cho vận đơn được phân công.
- **Payment Service:** xử lý giao dịch/đối soát.
- **BI:** thống kê số đơn giao thành công.
- **Support Tool:** xử lý một case khách hàng cụ thể.
- **Carrier A/B:** nhận payload đã được duyệt để giao đơn.
- **Log/Trace/Backup/Staging:** các bản sao và luồng vận hành.

Thiết kế ban đầu dùng một `APP_ENCRYPTION_KEY` cho cả contact, payment metadata và mapping pseudonym; mọi ứng dụng đọc key từ cùng environment variable. Ở staging cũng có bản sao cấu hình production để test.

### 25.2. Nguy cơ của kiến trúc cũ

1. Lộ environment variable của BI có thể ảnh hưởng cả dữ liệu Shipping/Payment.
2. Test workload có khả năng decrypt production nếu có ciphertext tương ứng.
3. Support chỉ cần một case nhưng key cho phép giải mã mọi record về mặt mật mã.
4. Một lần rotation đòi hỏi migration nhiều domain, tăng blast radius vận hành.
5. Không phân biệt key dùng encryption với HMAC pseudonym; có nguy cơ cross-purpose linkage.
6. Audit chỉ biết “app used key”, không biết actor/tenant/object/purpose.
7. Nếu log đã chứa bản rõ, việc rotate key không xử lý bản sao ấy.
8. Carrier được gửi CSV raw và không có lifecycle review.

### 25.3. Thiết kế mục tiêu

| Miền dữ liệu | Data access cần | Key architecture đề xuất | Kiểm soát quan trọng |
|---|---|---|---|
| Contact giao nhận | Shipping theo assignment; Support theo case | KEK contact theo ranh giới cần cách ly; DEK per object/file | Object/tenant auth, per-purpose projection |
| Transaction/Payment | Payment workload theo transaction | Key domain payment riêng | Không cấp cho Shipping/BI |
| Identity mapping | Vault có quyền tái nhận diện | HMAC/crypto keys tách riêng | Limit detokenization + audit |
| BI metrics | Counts/period/carrier | Không nhận raw contact nếu không cần | Aggregate tại source |
| Carrier exports | Field tối thiểu cho assigned shipment | DEK per export/recipient hoặc API có bảo vệ | Không cấp key DB production |
| Operational log | Error code/request ref | Hạn raw data ở nguồn, mã hóa log theo policy nếu cần | Retention và access control |
| Backup/DR | Khôi phục dữ liệu còn hợp lệ | Recovery policy cùng key refs/version cần thiết | Isolation, restore reconciliation |
| Staging/Test | Synthetic shipments | Key hierarchy riêng test | Không dùng production grants |

Đây không phải quyết định key vật lý bắt buộc cho mọi tenant; lựa chọn thực tế dựa trên yêu cầu, số tenant, KMS quotas và threat model.

### 25.4. Luồng sau khi thiết kế lại

```mermaid
flowchart TD
    C[Checkout API] --> O[(Encrypted Order DB)]
    K[(KMS/KEK Registry)] --> W[Authorized Crypto Service]
    C --> W
    W --> O
    O --> S[Shipping Service + Object Auth]
    S --> W
    S --> P[Carrier-specific Projection]
    P --> V[Approved Carrier API]
    O --> T[Transaction Projection]
    T --> F[Payment Service + Separate Key Domain]
    O --> A[Authorized Aggregation]
    A --> B[(BI Metrics only)]
    W --> L[(Key-operation audit metadata)]
    S --> L
    F --> L
    O --> R[(Backup + DR Lifecycle)]
    E[Synthetic Test Data] --> X[Staging with Test Keys]
```

Sơ đồ không có nghĩa Checkout và Shipping có cùng quyền decrypt hoặc cùng key: **crypto service phải resolve context và kiểm tra authority** cho từng caller. Đồng thời, KMS không thể thay object authorization ở Shipping.

### 25.5. Một vận đơn xuyên suốt

Giả sử `SHIP-TEST-007` chứa liên hệ giả lập:

1. Checkout đã xác thực caller, kiểm tra field cần và **không thu thêm ngày sinh/marketing score**.
2. Crypto service tạo DEK ngẫu nhiên và mã hóa trường contact bằng AEAD; metadata bind đúng environment/tenant/object/field.
3. KMS wrap DEK dưới key domain contact được duyệt; DB lưu ciphertext/wrapped DEK/nonce/format version.
4. Shipping Worker muốn đọc đơn phải kiểm tra **carrier assignment** và purpose ở server.
5. KMS chỉ được gọi sau khi quyền được xác minh; service decrypt vào memory, tạo **Shipping DTO** với field tối thiểu.
6. Carrier A nhận thông tin của đơn đang được phân công; Carrier B không được đọc bản này.
7. BI nhận chỉ số theo tuần/carrier, không nhận plaintext contact hoặc quyền key domain contact.
8. App audit ghi `actor/purpose/asset/action/outcome/key_ref`, không ghi số điện thoại.
9. Khi workflow kết thúc, lifecycle đánh giá retention, bản sao cache/queue/export/vendor và backup.
10. Rotation hoặc deletion chỉ được xử lý theo policy version, hold và key scope; **không hủy KEK chung chỉ vì một đơn đến hạn**.

### 25.6. Tình huống nghi lộ khóa

Một CI job cũ bị phát hiện có credential cho key domain contact production. Không nên chỉ chạy “rotate all” rồi tuyên bố an toàn.

Cần:

- Khoanh **credential có quyền gì**, key IDs, thời điểm và workloads.
- Thu hồi/grant sửa theo incident workflow; bảo toàn audit evidence.
- Xác định phạm vi ciphertext, wrapped DEKs, các bản plaintext có thể đã lộ.
- Đánh giá **rewrap hay re-encrypt** tùy vật liệu khóa bị lộ, không nhầm hai thao tác.
- Kiểm tra test/staging, logs, backup, cache, exports và các bên đã nhận.
- Kiểm thử quyền IAM/KMS sau remediation và migration coverage.
- Quản lý quyền, retention, nghĩa vụ và hậu quả với người liên quan theo bối cảnh.
- Báo residual risk về những bản dữ liệu/bản mã không thể thu hồi.

Một lần đổi key không sửa được **lỗi dữ liệu đã bị xem trái phép hoặc gửi sai nơi**.

## 26. Bài thực hành: thiết kế Key separation cho ứng dụng Spring Boot

**Tình huống:** Một nền tảng SaaS có ba tenant, service Checkout, Shipping, Payment, BI, Support và một mapping vault. Dữ liệu contact, transaction, pseudonym mapping đang được mã hóa bằng một khóa AES global lấy từ `application.yml`. Staging dùng bản sao production DB, log hiện ghi raw exception; carrier nhận CSV có thể tải lại vô hạn. Tổ chức cần giảm khả năng lộ chéo tenant/purpose và có quy trình key rotation/retention đáng tin.

### 26.1. Nhiệm vụ

1. Liệt kê asset, data categories, classification, purpose, owner, những nơi có bản rõ/bản mã và các bản sao.
2. Xác định threat model: actor nào có thể lấy ciphertext, key, wrapped DEK hoặc plaintext? Những trust boundaries nào bị vượt?
3. Chỉ ra **vì sao global AES key là blast-radius risk**; phân biệt key material với IAM permissions.
4. Đề xuất **key hierarchy** gồm environment, KEK domains và DEK granularity; giải thích tại sao không cần tạo key cho mọi tổ hợp nếu không có lợi ích.
5. Vẽ envelope encryption DFD; xác định khi nào application được dùng DEK plaintext.
6. Thiết kế AAD schema/version với tenant, asset, field, object và purpose có thẩm quyền.
7. Đề xuất identity/KMS permission matrix cho Checkout, Shipping, Payment, BI, Support, Vault, SRE và CI.
8. Chỉ ra vì sao BI nên dùng **aggregate** thay vì được cấp key decrypt toàn bộ contact.
9. Thiết kế format object: algorithm, key ID/version, wrapped DEK, nonce, ciphertext/tag, AAD schema.
10. Mô tả **rotation định kỳ**, rewrap, re-encrypt khi DEK bị lộ và trạng thái migration partial.
11. Phân tích key destruction để xóa **một** record khi KEK đang bảo vệ nhiều record; đề xuất granularity hoặc xử lý khác.
12. Đề xuất offboarding Carrier A, xử lý CSV đã tải, TTL, onward sharing và key recipient riêng nếu cần.
13. Đề xuất cách **loại raw payload khỏi log/APM**, quản lý buffer/cache, queue, DLQ và debug/test.
14. Thiết kế backup/DR restore để không mất dữ liệu hợp lệ hoặc hồi sinh record đã xóa.
15. Viết ít nhất **12 test cases** cho cross-tenant, wrong AAD, tampered ciphertext, wrong role, KMS outage, rotation, restore, log leak.
16. Viết risk register có likelihood/impact định tính, control owner, evidence, residual risks và review triggers.

### 26.2. Gợi ý lời giải

Một thiết kế khả thi:

- **Prod/staging tách KMS/IAM và dữ liệu**; staging dùng synthetic records.
- **Contact, payment, mapping vault** có những crypto domains khác nhau.
- **DEK ngẫu nhiên theo object/file** và wrapped DEK bảo vệ bởi KEK có scope phù hợp; application không lưu DEK plaintext.
- **Shipping** chỉ có quyền dùng crypto domain cần thiết sau khi xác thực assigned shipment; **BI** dùng aggregate và không có quyền decrypt contact.
- **Support** đọc theo case và quyền object/field; role support không có bulk export hoặc mọi tenant.
- **HMAC pseudonym** dùng key riêng theo scope; không cùng key AES.
- **Audit** ghi key operation, actor, purpose, scope, outcome; không raw key/plaintext.
- **Retention/backup** có metadata version, restore reconciliation và kế hoạch xử lý copies.
- **Rotation** tách rõ rewrap với re-encrypt; không destroy old key trước khi có bằng chứng.

### 26.3. Ma trận kiểm thử mẫu

| Test | Fixture/action | Kỳ vọng |
|---|---|---|
| Key separation | Contact blob với Payment key | AEAD/KMS không decrypt |
| Tenant boundary | Tenant A xin record B | Deny ở authorization, KMS scope đúng |
| Wrong purpose | BI muốn phone cho metric | Không được key/decrypt, chỉ aggregate |
| AEAD tampering | Sửa ciphertext/tag | Fail closed, không trả plaintext |
| Wrong AAD | Thay tenant/field/object | Verify thất bại |
| Nonce handling | Mã hóa/retry nhiều record | Không reuse key+nonce |
| Key rotation | Rewrap thành V3 | V3 decrypt đúng, old version chỉ theo migration |
| Key compromise | Giả lập lộ DEK object | Re-encrypt plan, không chỉ rewrap |
| KMS outage | Encrypt/decrypt service lỗi | Không ghi hoặc trả plaintext fallback |
| Log minimization | Marker giả ở DTO/error | Không xuất hiện ở app/gateway/APM |
| Staging | CI job đọc prod key | Bị từ chối |
| Backup/DR | Restore snapshot V2 | Key refs/AAD có sẵn, xử lý deletion state |
| Crypto-erasure | Một record đến hạn | Không hủy key cần cho record khác |
| Export | Carrier B mở file của A | Không có quyền/kênh phù hợp |
| Offboarding | Carrier A hết hợp đồng | Dừng luồng, quản trị copies theo quy trình |
| Role privilege | KMS Admin tự cấp decrypt | Có control/review hoặc bị chặn theo thiết kế |

### 26.4. Tiêu chí tự đánh giá

Bài làm đạt khi:

- **Không cần dữ liệu thì giảm/xóa luồng**, không giải quyết bằng cách thêm key.
- Có **ranh giới key material và IAM** theo purpose/environment/tenant hợp lý.
- Dùng **AEAD đúng**, quản lý nonce, AAD, version và metadata.
- Có **object/field authorization độc lập với KMS**.
- Phân biệt **rewrap vs re-encrypt vs revoke vs destroy**.
- Có kế hoạch **retention, backup/restore, vendor, log, staging và incident**.
- Không tự nhận việc crypto-erasure hay xóa nguồn là xóa mọi copy.
- Có **negative tests**, evidence và owner ngoài happy path encrypt/decrypt.

## 27. Sai lầm thường gặp

| Sai lầm | Rủi ro | Cách khắc phục |
|---|---|---|
| “Đã bật AES-256 nên không cần tách khóa.” | Một key leak tác động nhiều domain | Threat model + key scopes |
| “Nhiều alias nghĩa là nhiều khóa độc lập.” | Alias có thể cùng key/grants | Kiểm tra key material và policy thực |
| “KMS bảo vệ mọi plaintext.” | App sau decrypt vẫn có bản rõ | AuthZ, DTO, cache/log controls |
| “Một key cho cả AES, HMAC và signing.” | Cross-protocol key reuse | Independent keys hoặc KDF chuẩn theo domain |
| “SHA256(password + tenant) là DEK đủ mạnh.” | Secret entropy thấp, không có KDF phù hợp | CSPRNG/KMS hoặc KDF chuyên dụng đúng |
| “Client gửi purpose nên được decrypt.” | Purpose spoofing | Server policy + identity/record check |
| “AAD bảo đảm tenant isolation thay IAM.” | Workload vẫn có thể giải mã data có context đúng | Tenant/object auth + KMS constraints |
| “Dùng GCM với nonce cố định giúp tìm kiếm.” | Reuse nonce cực kỳ rủi ro | AEAD đúng, thiết kế search riêng được review |
| “Nonce là secret nên phải giữ cùng key.” | Nhầm tính chất IV | Nonce uniqueness + format/version |
| “Ciphertext ở DB nghĩa là log không thể lộ.” | Plaintext xuất hiện sau decrypt | Không raw logging/APM |
| “BI muốn metric nên cần key contact.” | Over-access và profiling | Aggregate ở nguồn |
| “Key admin đồng nghĩa phải có quyền decrypt.” | Thiếu separation of duties | Vai trò key lifecycle riêng |
| “Role tách nhưng mọi service dùng cùng principal.” | KMS không phân biệt caller | Workload identity và grants riêng |
| “Per-tenant KEK tự ngăn lỗi IDOR.” | Backend có thể có grant cho nhiều tenant | Object-level authorization |
| “Dùng chung key prod/test để test thật hơn.” | Staging compromise ảnh hưởng prod | Synthetic data + test keys |
| “Rewrap giải quyết mọi lần lộ khóa.” | Old DEK/ciphertext đã copy vẫn rủi ro | Đánh giá compromise, re-encrypt khi cần |
| “Đổi KMS alias là đổi mọi ciphertext.” | Data cũ vẫn tham chiếu key version cũ | Migration inventory và validation |
| “Xóa key ref là crypto-erasure.” | Key material/copy còn | Erasure evidence và đúng granularity |
| “Hủy KEK chung để xóa một user.” | Làm mất dữ liệu khác còn hợp lệ | Per-object lifecycle và scope review |
| “Backup đã mã hóa nên giữ khóa vĩnh viễn.” | Over-retention và quyền recovery rộng | Policy theo purpose và DR |
| “Rotation xong là xóa old key ngay.” | Không restore/decrypt được data cũ | Coverage và approval trước destroy |
| “Fail-open plaintext khi KMS lỗi.” | Lộ dữ liệu đúng lúc control không hoạt động | Queue/reject/fallback an toàn đã duyệt |
| “Vendor nhận file mã hóa thì không cần retention.” | Vendor có thể giải mã/tạo copy | Sharing lifecycle/contract/offboarding |
| “Pseudonym giống anonymous.” | Stable token và mapping còn | Scope key, linkability review |
| “Mọi field nhãn RESTRICTED phải dùng cùng KEK.” | Trộn purpose/tenant | Key policy theo threat model |
| “Cryptographic separation thay cho minimization.” | Vẫn thu/giữ/chia sẻ dữ liệu thừa | Loại luồng dữ liệu không cần trước |

## 28. Checklist triển khai Key separation

- [ ] Có purpose, data inventory, data categories và classification cho từng crypto domain.
- [ ] Đã lập threat model nêu **key compromise blast radius**, actors và trust boundaries.
- [ ] Đã xác định cái gì cần mã hóa, cái gì nên **không thu/không lưu/không chia sẻ**.
- [ ] Phân biệt encryption keys, DEKs, KEKs, HMAC/signing keys, TLS keys và token mapping.
- [ ] Không dùng cùng key material cho các thuật toán/mục đích khác nhau nếu không có KDF/domain separation đã review.
- [ ] Key hierarchy tách production, staging, test và CI.
- [ ] Đã xem tách key theo tenant, purpose, data category, service và recipient với granularity phù hợp.
- [ ] Có kế hoạch DEK granularity giúp rotate/revoke/delete mà không ảnh hưởng dữ liệu ngoài scope.
- [ ] Không mặc định một key per field nếu lợi ích không tương xứng chi phí; quyết định có bằng chứng.
- [ ] KEK/root được bảo vệ bởi KMS/HSM hoặc cơ chế được phê duyệt, không hardcode/plaintext shared config.
- [ ] Có workload identity riêng và IAM/grants tối thiểu cho Encrypt/Decrypt/Wrap/Unwrap.
- [ ] KMS Admin, security reviewer, app user và key lifecycle operator được tách trách nhiệm theo risk.
- [ ] Đã test cross-tenant, cross-environment, wrong purpose và grant escalation.
- [ ] API kiểm tra actor/tenant/object/field/purpose **trước khi decrypt**.
- [ ] Không dùng client-provided key ID, purpose, tenant hoặc hold flag làm nguồn quyền cuối cùng.
- [ ] Dùng AEAD phù hợp, xử lý nonce/IV uniqueness theo key scope và tag verification fail closed.
- [ ] AAD ràng buộc context cần thiết, có encoding/version ổn định và được lấy từ nguồn đáng tin.
- [ ] Bản mã lưu wrapped DEK, key ref/version, IV, ciphertext/tag, AAD/schema metadata đủ để restore.
- [ ] Không lưu DEK/KEK plaintext cạnh ciphertext, trong log, API response, env config, repository hoặc ticket.
- [ ] Có kế hoạch giảm đời sống plaintext/DEK trong memory, cache, debug và crash dump.
- [ ] Audit key operations và data access bằng metadata, không key/plaintext.
- [ ] BI/analytics ưu tiên projection và aggregate, không được cấp decrypt key ngoài nhu cầu.
- [ ] Tokenization/pseudonymization dùng key scope riêng, hạn khả năng cross-purpose join.
- [ ] Có quy trình rotation phân biệt key cho dữ liệu mới, rewrap, DEK re-encryption và revoke.
- [ ] Migration có inventory, dry-run, concurrency/version checks, retry/idempotency và backup coverage.
- [ ] Không disable/destroy old key trước khi xác minh dữ liệu còn được phép giữ và DR restore.
- [ ] Crypto-erasure được đánh giá theo **khóa riêng, bản copy và key backups**, không suy từ một API call.
- [ ] Retention, hold, correction, deletion và key lifecycle được liên kết bởi policy/version và owner.
- [ ] Log, tracing, cache, queue/DLQ, export, warehouse và vendor không chứa plaintext ngoài mục đích.
- [ ] Chia sẻ đối tác không cấp production master key; có recipient-specific controls khi cần.
- [ ] Offboarding gồm ngừng cấp quyền và quản trị bản copy đã nhận.
- [ ] Backup/DR có key metadata, recovery policy, quyền theo vùng và restore reconciliation.
- [ ] Staging/test sử dụng synthetic fixtures và key riêng, không backup/copy production material mặc định.
- [ ] Có kế hoạch KMS outage/rate limits không fail-open sang plaintext hoặc cấp quyền rộng.
- [ ] Có kiểm thử cả happy path, tampering, wrong key/AAD, tenant/purpose, rotation, restore và sự cố.
- [ ] Metrics/audit về key usage không lưu subject ID/secret thành nhãn có cardinality lớn.
- [ ] Mỗi risk/control có owner, trạng thái kiểm chứng, policy version và trigger review.
- [ ] Không tự khẳng định encryption tự đáp ứng mọi nghĩa vụ pháp lý hoặc xóa mọi bản sao.

**Ghi nhớ:** **Key separation là việc thiết kế các miền vật liệu khóa và quyền sử dụng khóa để một lần lộ hoặc cấp quyền sai không tự mở rộng sang các dữ liệu, tenant, mục đích và môi trường khác.** Nó cần **DEK/KEK envelope encryption, KMS IAM, authenticated encryption/AAD, key metadata/versioning và rotation có kiểm chứng**. Nhưng mã hóa chỉ bảo vệ phần dữ liệu còn nằm trong boundary thích hợp: kết quả bền vững phải kết hợp **không thu thừa, giới hạn field/row/purpose, bảo vệ plaintext trong log/cache/export, quản trị vendor/backup/test, retention và xóa toàn vòng đời**.


