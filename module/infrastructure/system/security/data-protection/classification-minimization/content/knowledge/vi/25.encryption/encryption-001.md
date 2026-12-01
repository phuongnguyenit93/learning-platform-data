# Encryption theo mức nhạy cảm: thiết kế bảo vệ dữ liệu dựa trên phân loại

## 1. Tại sao cần mã hóa theo mức nhạy cảm?

**Encryption theo mức nhạy cảm** là cách chọn và áp dụng **phạm vi mã hóa, vị trí mã hóa, mô hình quản lý khóa và quy trình giải mã** dựa trên **mức tác động của dữ liệu, mục đích sử dụng, người cần truy cập và các nguy cơ thực tế**. Đây không phải quy tắc “dữ liệu nhãn cao dùng thuật toán mạnh, nhãn thấp dùng thuật toán yếu”; hệ thống hiện đại nên có **mức bảo vệ mật mã cơ bản an toàn cho mọi luồng cần bảo vệ**, sau đó tăng mức **phân tách khóa, kiểm soát giải mã, phạm vi mã hóa, bằng chứng và quản trị** đối với dữ liệu nhạy cảm hơn.

Ví dụ, một hệ thống đặt hàng lưu **mã đơn, trạng thái, tên người nhận, số điện thoại, địa chỉ giao, ghi chú hỗ trợ và mã truy cập kỹ thuật**. Dữ liệu có thể xuất hiện ở database, bộ nhớ ứng dụng, Redis, queue, log, file export, backup và API gửi đối tác. Việc “database đã bật mã hóa ổ đĩa” chỉ giảm một số nguy cơ mất dữ liệu ở tầng lưu trữ, **không** tự chặn nhân viên hoặc service có quyền SELECT quá rộng, lỗi log plaintext hay đối tác được nhận những trường không cần.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, mã hóa phải gắn với chuỗi **kiểm kê → xác định mục đích → phân loại/gắn nhãn → giảm thu thập/lưu/chia sẻ → mã hóa và phân quyền → retention/xóa → kiểm chứng bản sao**. Dữ liệu không cần cho mục đích nên **không thu thập hoặc không chuyển tới thành phần đó**, thay vì giữ tất cả rồi chỉ bọc bằng encryption.

> **Nguyên tắc xuyên suốt:** Mức nhạy cảm định hướng **bộ kiểm soát phù hợp và quyền giải mã**, nhưng **không thay** tính hợp pháp của xử lý, row/field authorization, hạn chế mục đích, data minimization, quản lý bản sao hoặc xóa dữ liệu.

### Sau bài này, người học có thể

1. Phân biệt **encryption, hashing, tokenization, masking, encoding** và chữ ký số.
2. Từ nhãn dữ liệu, mục đích và threat model chọn lớp bảo vệ **in transit, at rest, field/application-level, backup** và khi dữ liệu được sử dụng.
3. Thiết kế ma trận **classification × data field × threat × control × decrypt authority**.
4. Hiểu **AEAD, nonce, authenticated data, envelope encryption, DEK/KEK, KMS/HSM**, key rotation và revocation.
5. Áp dụng mã hóa mà không đưa khóa/giá trị plaintext vào log, cache, message hoặc các hệ thống không cần dùng.
6. Đánh giá tenant isolation, tìm kiếm dữ liệu đã mã hóa, hiệu năng và fail-safe behavior.
7. Kết nối encryption với **retention, deletion, backup/restore, export, quyền chia sẻ và dữ liệu thử nghiệm**.
8. Kiểm thử được các cam kết bảo vệ mà không tuyên bố quá khả năng của cơ chế mật mã.

## 2. Mã hóa làm được gì và không làm được gì?

**Mã hóa** dùng thuật toán và khóa để biến **plaintext** thành **ciphertext**; người/tiến trình có quyền giải mã và khóa phù hợp có thể khôi phục plaintext. Mật mã hiện đại phù hợp còn cần bảo vệ **tính toàn vẹn/xác thực** để ngăn sửa ciphertext không bị phát hiện, chẳng hạn qua **Authenticated Encryption with Associated Data (AEAD)**.

| Cơ chế | Bảo vệ chính | Không bảo đảm |
| --- | --- | --- |
| **Encryption** | Tính bí mật với bên không có quyền/khóa giải mã; AEAD bảo vệ thêm tính toàn vẹn của dữ liệu được xác thực. | Người được cấp khóa không dùng sai mục đích; plaintext không xuất hiện ở log/UI. |
| **TLS** | Bảo vệ đường truyền giữa các đầu cuối TLS được xác minh theo cấu hình. | Dữ liệu an toàn khi đã được giải mã tại endpoint, proxy hay service nhận. |
| **Hash mật mã** | Tạo dấu vân tay một chiều phục vụ integrity/đối chiếu có điều kiện. | Che an toàn các giá trị ít khả năng như số điện thoại nếu chỉ băm trực tiếp. |
| **Password hashing chuyên dụng** | Lưu bộ xác minh mật khẩu mà không cần lưu mật khẩu gốc; dùng thuật toán chống đoán mật khẩu phù hợp. | Thay thế mã hóa cho dữ liệu cần khôi phục plaintext. |
| **HMAC** | Chứng minh tính toàn vẹn/xác thực dựa trên khóa bí mật chung. | Che plaintext; nội dung gốc vẫn lộ nếu gửi kèm không mã hóa. |
| **Digital signature** | Kiểm tra chữ ký bằng khóa công khai và nguồn gốc theo cơ chế ký. | Tự bảo mật nội dung tài liệu đã ký. |
| **Tokenization** | Thay giá trị bằng token, có thể truy cập bảng ánh xạ theo quyền. | Token không thể liên kết với cá nhân hoặc không thể đảo ngược trong mọi hệ thống. |
| **Masking/redaction** | Chỉ lộ phần cần thiết hoặc loại phần thông tin khỏi đầu ra. | Giá trị gốc đã biến mất khỏi database/backup nếu thao tác thực hiện muộn. |
| **Base64/URL encoding** | Biểu diễn byte thành dạng dễ truyền/lưu. | **Không phải mã hóa bảo mật**; ai cũng có thể giải mã định dạng. |

**Mã hóa không thay xóa dữ liệu.** Nếu đã hết mục đích giữ, việc tiếp tục duy trì ciphertext và khóa truy cập chỉ vì dữ liệu “không đọc trực tiếp được” vẫn cần được đánh giá theo retention và các nghĩa vụ áp dụng.

### Ba loại nguy cơ cần phân biệt

- **Mất thiết bị/disk/snapshot:** mã hóa lưu trữ có thể giảm khả năng kẻ lấy bản lưu đọc dữ liệu.
- **Xâm nhập service có quyền giải mã:** kẻ tấn công có thể lấy plaintext khi ứng dụng đọc; cần hạn chế quyền, mục đích, scope và giám sát.
- **Chia sẻ sai đối tác hoặc log nhầm:** ciphertext sẽ không giúp nếu ứng dụng giải mã rồi tự gửi giá trị gốc cho bên nhận không có quyền.

Do vậy **encryption controls phải đi cùng authorization, policy, logging và threat modeling**.

## 3. Phân loại dữ liệu là đầu vào cho quyết định mật mã

Giả sử tổ chức có bốn mức nhãn **Public, Internal, Confidential, Restricted**. Đây là **taxonomy minh họa**, không phải một tiêu chuẩn bắt buộc cho mọi tổ chức. Cần xác định nhãn bằng dữ liệu thực và tác động nếu bị lộ, sửa, mất hoặc dùng sai.

| Nhãn minh họa | Nội dung ví dụ | Cách tư duy mã hóa và quyền |
| --- | --- | --- |
| **Public** | Tài liệu đã được duyệt công bố, thông số sản phẩm công khai. | Vẫn dùng TLS/bảo vệ tính toàn vẹn và bảo vệ kho vận hành khi thích hợp; không nhầm Public với quyền sửa hoặc quản trị khóa. |
| **Internal** | Hướng dẫn nội bộ, dashboard vận hành không công bố. | Bảo vệ truyền/lưu, quyền theo nhóm công việc, khóa managed và audit phù hợp. |
| **Confidential** | Thông tin liên hệ/địa điểm giao, dữ liệu hợp đồng và hồ sơ khách. | Tối thiểu hóa field, mã hóa at rest/in transit; cân nhắc mã hóa tại ứng dụng hoặc field để tách quyền đọc ở các tầng; hạn chế decrypt và exports. |
| **Restricted** | Secret, thông tin xác thực, khóa riêng hoặc dữ liệu có tác động rất cao theo policy. | Tránh lưu/luân chuyển nếu không cần; dùng hệ quản lý secret/khóa chuyên dụng, giới hạn quyền/khả năng giải mã, isolation và quy trình giám sát nghiêm ngặt. |

**Không suy rằng mọi dữ liệu Public phải truyền không mã hóa**, vì TLS còn bảo vệ **tính toàn vẹn, tính xác thực của endpoint và dữ liệu khác trên kết nối**. **Không suy rằng cứ Confidential là cần một thuật toán “mạnh gấp đôi”**; khác biệt thường nằm ở **nơi giải mã và ai giữ khóa**.

### Nhãn của trường và nhãn của bản ghi

Một order có thể chứa **mã đơn Internal**, **địa chỉ Confidential**, **ghi chú free-text chưa phân loại đầy đủ**, và **token Restricted**. Không nên dùng duy nhất nhãn tổng thể của bảng để kết luận mọi field có cùng rủi ro. Nhãn **tài sản kết hợp** còn có thể cao hơn mức của từng trường riêng lẻ do khả năng liên kết và quy mô.

### Dữ liệu chưa phân loại

Không có nhãn hoặc quét nhãn chưa đủ bao phủ **không có nghĩa là Public**. Trạng thái phù hợp thường là **được bảo vệ tạm theo chính sách**, hạn chế chia sẻ/giải mã cho tới khi owner hoặc hệ kiểm tra đáng tin phân loại. Không tự lấy nhãn do người dùng gửi để mở decrypt cho một tệp chưa được review.

## 4. Xây threat model trước khi chọn lớp mã hóa

Một quy tắc “AES-256 cho mọi bảng” chưa trả lời được **ai có thể đọc plaintext, từ đâu và ở giai đoạn nào**.

### Câu hỏi threat model

1. **Asset:** những field, file, log, khóa hoặc bản sao nào cần bảo vệ?
2. **Data flow:** dữ liệu đi qua client, gateway, service, DB, broker, cache, BI, backup và bên nhận nào?
3. **Adversary:** rủi ro mất ổ cứng, tài khoản DB bị lộ, operator có quyền rộng, service bị chiếm, proxy, đối tác hay người dùng sai quyền?
4. **Trust boundary:** dữ liệu được giải mã ở đâu, máy nào có khóa, service nào truy cập KMS?
5. **Purpose:** ai cần plaintext và trong khoảng thời gian nào? Có thể xử lý ở nguồn hoặc chỉ cung cấp mã tham chiếu không?
6. **Impact:** nếu mất một record, cả bảng hoặc khóa của một tenant thì hậu quả khác nhau ra sao?
7. **Constraints:** yêu cầu search/index, latency, batch, high availability, recovery và khả năng xóa?
8. **Evidence:** làm sao chứng minh encryption thực thi và quyền/khóa được kiểm soát mà không log bí mật?

### Bảng nguy cơ – kiểm soát

| Nguy cơ | Lớp bảo vệ có ích | Giới hạn cần biết |
| --- | --- | --- |
| Ổ đĩa/snapshot bị lấy. | Storage encryption/TDE, backup encryption, khóa bảo vệ ngoài môi trường bị lộ khi phù hợp. | DB/app đang chạy với quyền hợp lệ vẫn có thể đọc dữ liệu. |
| Nghe lén kết nối API/DB. | TLS, xác minh chứng chỉ/hostname, cấu hình chuẩn, mTLS khi cần xác thực service hai chiều. | TLS có thể kết thúc ở load balancer; đoạn tiếp theo cần kiểm soát riêng. |
| Tài khoản DB đọc quá nhiều cột. | Column/application-level encryption với khóa không cấp cho DB role đó, cùng least privilege. | Nếu app bị chiếm và có decrypt permission, plaintext vẫn lộ. |
| File export cho đối tác bị chặn trên đường. | TLS và/hoặc file encryption cho recipient được xác minh, kiểm soát key. | Không giải quyết field over-sharing khi recipient được giải mã. |
| Mất backup. | Encryption backup, phân quyền restore, quản lý KMS và lịch giữ. | Key bị lộ hoặc backup phục hồi vào vùng quyền rộng vẫn rủi ro. |
| Log chứa thông tin khách. | **Không log raw data**; lọc trường, quyền audit, storage encryption. | Mã hóa kho log không sửa lỗi overlogging. |
| Xóa dữ liệu đã hết hạn. | Deletion rule, purge bản sao, có thể crypto-erasure khi thiết kế đủ điều kiện. | Không thể tuyên bố xóa nếu khóa/bản plaintext khác vẫn còn. |

Mã hóa là **một lớp của defense in depth**, không phải một câu trả lời duy nhất cho mọi hàng của bảng.

## 5. Dữ liệu ở ba trạng thái: in transit, at rest và in use

### 5.1. In transit – trên đường truyền

Áp dụng cho kết nối **browser ↔ API**, **API ↔ API**, **application ↔ database**, **worker ↔ broker**, **service ↔ object store** và **đối tác**. Sử dụng **TLS với xác minh endpoint và cấu hình được quản trị**; với một số kênh service-to-service, **mTLS** giúp hai phía xác thực danh tính bằng chứng chỉ, nhưng không tự xác định quyền đối với field/row hay mục đích.

### 5.2. At rest – khi lưu trữ

Bao gồm ổ đĩa, bảng DB, object storage, volume, cache persistence, snapshot và backup. Có thể sử dụng **volume encryption, TDE/database encryption, object storage encryption, backup encryption** và lớp ứng dụng bổ sung khi threat model yêu cầu.

### 5.3. In use – khi đang xử lý

Phần lớn ứng dụng cần **giải mã dữ liệu trong bộ nhớ** để hiển thị hoặc tính toán. Disk encryption và TLS **không giữ plaintext bí mật khỏi tiến trình có quyền**, debugger, memory dump hoặc lỗi log của ứng dụng đó. Các kỹ thuật như xử lý trong môi trường thực thi được bảo vệ có thể hữu ích trong kiến trúc đặc biệt, nhưng cần threat model, xác minh tính năng và giới hạn; không mặc định “data in use encrypted” chỉ vì DB được mã hóa.

### Bản đồ luồng dữ liệu minh họa

~~~mermaid
flowchart LR
    U["Client đã xác thực"] -->|"TLS"| G["Gateway / API"]
    G -->|"TLS + quyền actor"| S["Business service"]
    S -->|"TLS"| D[("Database + at-rest encryption")]
    S -->|"TLS"| C[("Cache + at-rest protection")]
    S -->|"TLS"| Q[("Message broker")]
    S -->|"TLS"| O[("Object storage / export")]
    D -. "Snapshot" .-> B[("Encrypted backup")]
    S -->|"Policy + minimal DTO + TLS"| P["Approved partner"]
    S --> K["KMS / secrets access"]
    K -. "Key authorization + audit" .-> A[("Minimal security audit")]
    S -. "Metadata only" .-> A
~~~

**Sơ đồ minh họa:** cách kết nối và những lớp bảo vệ cụ thể cần kiểm tra ở triển khai thật. TLS tới gateway không tự chứng minh mọi đoạn gateway → service đều được bảo vệ; backup đã mã hóa không đồng nghĩa chỉ người được duyệt có quyền restore.

## 6. Ma trận control theo nhãn và vị trí

Mỗi tổ chức nên xây **control matrix có owner**, không dừng ở câu “mọi dữ liệu được mã hóa”. Bảng sau minh họa cách tăng mức **kiểm soát**, không phải quy định pháp lý hoặc cấu hình cố định.

| Lớp | Public | Internal | Confidential | Restricted |
| --- | --- | --- | --- | --- |
| **Đường truyền** | TLS baseline khi truyền qua hệ thống. | TLS và xác minh service/recipient. | TLS, policy recipient, hạn chế payload và audit. | TLS/mTLS khi phù hợp, xác thực chặt, không truyền secret ngoài kênh chuyên dụng. |
| **Kho nguồn** | Mã hóa nền tảng và integrity theo chính sách. | Storage/TDE + quyền hẹp. | Storage/TDE; xem thêm app/field encryption khi threat model cần. | Kho chuyên dụng hoặc field encryption, isolation và decrypt privilege chặt. |
| **Khóa** | Nền tảng managed key theo nhu cầu. | Managed KMS, quyền phân vai. | KMS/HSM phù hợp, phân quyền decrypt, rotation/lifecycle. | Key isolation nghiêm ngặt, hạn chế export và dual-control khi policy yêu cầu. |
| **Cache** | Không tự cache nhầm nội dung private. | TTL, phân quyền, cache at rest. | Chỉ cache field cần, isolation, TTL và invalidation. | Tránh cache plaintext nếu không có nhu cầu được duyệt. |
| **Logs/traces** | Metadata phù hợp. | Không log secret. | Không log raw PII/payload; audit có quyền. | Không ghi khóa, token, secret dù log storage được mã hóa. |
| **Exports/partners** | Bản được duyệt; integrity và recipient check. | Allowlist field/row và kênh phù hợp. | Recipient/purpose grant, data minimization, mã hóa file nếu cần. | Đường chia sẻ đặc biệt hoặc cấm theo policy, có approval và scope rõ. |
| **Backup/restore** | Encryption và lịch phù hợp. | Encryption/restore ACL. | KMS access hạn chế, kiểm tra sau restore. | Isolation/khóa/phục hồi được thử nghiệm, deletion reconciliation. |

**Mấu chốt:** với mức Confidential, bổ sung **field encryption không nên được quyết định chỉ vì tên nhãn**, mà cần trả lời rủi ro mà TDE và authorization hiện tại chưa chặn được. Với Restricted, trước tiên phải hỏi **có nên lưu field đó trong ứng dụng này hay giao nó cho một service chuyên dụng**.

## 7. Disk encryption, TDE và application-level encryption khác nhau thế nào?

| Lớp | Nơi thực hiện | Bảo vệ tốt khỏi | Không tự bảo vệ khỏi |
| --- | --- | --- | --- |
| **Full-disk/volume encryption** | Thiết bị hoặc storage layer. | Mất ổ, snapshot vật lý trong điều kiện khóa không bị lộ. | DB/app/user được phép đọc dữ liệu đang mounted. |
| **TDE (Transparent Data Encryption)** | Database engine/storage của DB. | Trộm file dữ liệu, một số bản backup/storage theo thiết kế. | SQL SELECT của tài khoản có quyền, query log và exporter. |
| **Column encryption trong DB** | Cơ chế database/extension. | Có thể giới hạn một số dạng truy cập cột và file lưu. | DBA/DB function có decrypt privilege, tùy mô hình giữ khóa. |
| **Application/field-level encryption** | Service mã hóa trước khi ghi DB. | DB reader không có khóa giải mã và một số môi trường dump dữ liệu. | Service có khóa/decrypt permission bị chiếm; log plaintext trước mã hóa. |
| **Client-side/end-to-end encryption** | Client mã hóa trước khi gửi; server trung gian thiếu khả năng giải mã theo mô hình. | Server trung gian không có khóa đọc nội dung. | Metadata, endpoint cuối bị chiếm, key distribution/backup sai; nhiều tính năng server-side có thể không chạy được. |

**Chọn lớp theo adversary.** Nếu nguy cơ chính là snapshot lưu trữ bị lộ, mã hóa storage đúng thiết kế có thể đã giải quyết phần lớn nhu cầu. Nếu mục tiêu là **DB operators và analytics jobs không được đọc số định danh đầy đủ**, field encryption ở ứng dụng với quyền KMS tách biệt có thể bổ sung giá trị, nhưng phải thử tác động lên tìm kiếm, reporting và rotation.

### “Mã hóa hai lần” không thay thế phân quyền

TDE và field encryption có thể cùng tồn tại, nhưng nếu một service account có quyền lấy hết ciphertext **và** gọi KMS decrypt toàn bộ các khóa thì rủi ro của tài khoản đó vẫn lớn. Cần giới hạn **decrypt grants theo purpose/tenant/service**, thực thi row/field authorization và giám sát bất thường.

## 8. AEAD: mã hóa đồng thời kiểm tra tính toàn vẹn

Với payload lưu hoặc truyền qua môi trường có thể bị sửa, nên cân nhắc **authenticated encryption**, ví dụ **AES-GCM** hoặc một AEAD được nền tảng và kiến trúc phê duyệt. AEAD trả **ciphertext và authentication tag**; quá trình decrypt phải kiểm tra tag trước khi dùng plaintext.

### Các khái niệm

- **Key:** khóa mã hóa; cần được sinh/lưu/cấp quyền theo cơ chế phù hợp.
- **Nonce/IV:** giá trị phải tuân yêu cầu thuật toán; đối với AES-GCM, **không được tái sử dụng cặp key + nonce** cho hai thông điệp khác nhau.
- **Plaintext:** giá trị gốc cần bảo mật.
- **Ciphertext:** nội dung đã mã hóa, không có nghĩa không còn nhạy cảm.
- **Authentication tag:** chứng cứ kiểm tra tính toàn vẹn/xác thực gắn với key và các byte đầu vào.
- **AAD (Additional Authenticated Data):** dữ liệu không mã hóa nhưng được xác thực, ví dụ tenant ID, record ID, field ID, format version; sai AAD phải dẫn tới decrypt fail.
- **Key ID/algorithm version:** metadata hỗ trợ chọn khóa và migrate, không nên tùy ý tin metadata do caller khai.

### Quy tắc thực hành trọng yếu

1. **Không tự thiết kế thuật toán mật mã** hay kết hợp primitives theo suy đoán.
2. **Dùng AEAD đã được thư viện/nền tảng hỗ trợ và được review**; không mặc định CBC không có MAC là đủ.
3. **Nonce phải duy nhất theo key**. Với AES-GCM thường dùng nonce 96 bit; random nonce từ CSPRNG có xác suất va chạm tăng khi số lần mã hóa tăng, nên cần đánh giá ngưỡng và chính sách xoay khóa; với khối lượng lớn có thể cần thiết kế đếm/cấp phát nonce duy nhất một cách đáng tin.
4. **Không dùng plaintext làm IV**, không dùng cùng nonce cố định và không dùng clock timestamp làm nonce nếu không chứng minh tính duy nhất.
5. **Không lưu khóa trong code/config file công khai**, không trả khóa qua API hoặc ghi vào log.
6. **Dùng AAD cho context ổn định** để chống copy ciphertext sang tenant/record/field khác mà không bị phát hiện, nhưng phải lưu/khôi phục đúng metadata.
7. **Decrypt fail phải là lỗi bảo vệ**: không tự trả về plaintext một phần hoặc bỏ qua tag.

### Sơ đồ AEAD cho một field

~~~mermaid
sequenceDiagram
    participant APP as Approved App Service
    participant KMS as Key Management Service
    participant DB as Encrypted Database
    APP->>KMS: Request allowed key operation with identity/context
    KMS-->>APP: Authorized key material or wrapped DEK per design
    APP->>APP: AEAD encrypt(value, unique nonce, AAD)
    APP->>DB: Store ciphertext, nonce, tag, key_ref, format_version
    APP->>DB: Read encrypted envelope for allowed record
    DB-->>APP: Encrypted envelope and metadata
    APP->>KMS: Request allowed unwrap/decrypt operation
    KMS-->>APP: Authorized result
    APP->>APP: AEAD decrypt + verify tag and AAD
    APP-->>APP: Use plaintext only in approved operation
~~~

**Sơ đồ là mô hình**, không quy định KMS luôn trả raw key. Một số dịch vụ hỗ trợ **encrypt/decrypt trực tiếp**, một số cung cấp wrapped data key cho ứng dụng mã hóa local. Với dữ liệu rất nhạy cảm, khả năng **không xuất raw key khỏi HSM** hoặc giới hạn môi trường xử lý có thể quan trọng.

## 9. Encryption envelope và quản lý khóa tập trung

**Envelope encryption** thường dùng hai lớp khóa:

- **DEK (Data Encryption Key):** mã hóa dữ liệu thực ở cấp đối tượng/tập bản ghi/partition phù hợp.
- **KEK (Key Encryption Key):** bảo vệ DEK (wrap/unwrap) và thường được quản lý bởi KMS/HSM theo chính sách.

Thay vì mã hóa mọi payload trực tiếp bằng một khóa master lâu dài, service có thể dùng DEK để mã hóa bằng AEAD, lưu **ciphertext + encrypted DEK + key reference + metadata**, rồi dùng KMS cho phép unwrap khi một request có quyền cần xử lý plaintext.

### Luồng minh họa

~~~mermaid
flowchart TD
    P["Plaintext field được phép xử lý"] --> E["AEAD với DEK"]
    R["CSPRNG / key-generation policy"] --> D["DEK đủ mạnh"]
    D --> E
    D --> W["Wrap DEK bằng KEK qua KMS/HSM"]
    K["KMS: KEK + IAM/key policy"] --> W
    E --> C[("Ciphertext + nonce + tag + AAD metadata")]
    W --> B[("Wrapped DEK + KEK reference")]
    C --> S[("Data store")]
    B --> S
    S --> A["Authorized decrypt service"]
    A --> K
    A --> V["AEAD verify tag + AAD"]
    V --> U["Use minimal plaintext for approved purpose"]
~~~

### Ưu điểm

- **Tách phạm vi khóa:** có thể chọn DEK theo đối tượng, tenant hoặc nhóm nhạy cảm thay vì một khóa dùng cho tất cả.
- **Giảm trực tiếp dùng master key** vào mã hóa khối lượng lớn.
- **KMS kiểm soát IAM, audit và key lifecycle**, khi được cấu hình đúng.
- **Hỗ trợ rotate KEK** bằng rewrap trong một số thiết kế mà không nhất thiết giải mã/re-encrypt toàn bộ dữ liệu.

### Các giới hạn quan trọng

Rewrap DEK **không tương đương** rotate DEK hoặc thay đổi ciphertext của dữ liệu. Nếu **DEK hoặc plaintext đã lộ**, có thể cần **re-encrypt với DEK mới** và xử lý dữ liệu/khóa cũ theo tình huống. Nếu service được cấp quyền **unwrap mọi DEK**, envelope encryption chưa tự tạo isolation theo tenant.

**Không lưu DEK plaintext cạnh ciphertext** và đừng giữ decrypted DEK trong cache lâu hơn cần thiết. Key material xuất hiện trong memory vẫn cần hạn chế crash dump, debug, swap/telemetry và quy trình ứng cứu.

## 10. Thiết kế key hierarchy theo mức tác động

Một hệ thống có thể chia khóa theo **môi trường, tenant, nhóm tài sản, mục đích hoặc bản ghi**, tùy rủi ro và khả năng vận hành.

| Scope khóa | Lợi ích | Rủi ro/chi phí |
| --- | --- | --- |
| **Một khóa cho toàn hệ thống** | Đơn giản, dễ thao tác ban đầu. | Blast radius lớn, khó phân quyền/rotate/crypto-erasure chính xác. |
| **Theo môi trường** | Tách dev/staging/prod, tránh test giải mã dữ liệu production. | Vẫn có thể quá rộng trong mỗi môi trường. |
| **Theo tenant** | Giảm phạm vi nếu một tenant hoặc key bị lộ; giúp áp quyền theo tenant. | Quản trị key, backup, migration và KMS request phức tạp hơn. |
| **Theo dataset/purpose** | Phù hợp mức nhạy cảm và thời hạn xử lý của nhóm dữ liệu. | Một field dùng nhiều purpose dễ có xung đột; cần mapping rõ. |
| **Theo record/object DEK** | Có thể cô lập và xử lý từng đối tượng tốt hơn trong kiến trúc phù hợp. | Tăng số encrypted DEK, metadata, rotation và overhead vận hành. |

**Một khóa riêng cho mỗi field không phải luôn tốt nhất**, nếu không có hệ thống cấp phát/restore/rotation đủ tin cậy. Độ chi tiết phải tương xứng threat model. Một khóa tách rất nhỏ nhưng policy KMS cho mọi service gọi decrypt mọi khóa thì **không đạt isolation thực**.

### Các mốc trong key lifecycle

1. **Generate:** sinh từ nguồn entropy/thuật toán được phê duyệt, không tự đặt khóa từ password đơn giản.
2. **Activate và grant:** cấp quyền encrypt/decrypt/unwrap theo vai trò/service, mục đích, tenant và môi trường.
3. **Use:** theo dõi hoạt động, giới hạn access và cách key xuất hiện trong memory.
4. **Rotate:** theo lịch/rủi ro/sự kiện; phân biệt rewrap KEK và re-encrypt DEK.
5. **Revoke/disable:** chặn sử dụng tiếp khi không còn cần hoặc nghi compromise, cân nhắc tác động availability.
6. **Archive/recover:** nếu cần giải mã dữ liệu vẫn phải giữ hợp lệ, có recovery plan được kiểm soát.
7. **Destroy:** khi không còn yêu cầu dùng khóa và mọi dữ liệu liên quan đã được đánh giá vòng đời; kiểm tra backup/replica.

**Không xóa khóa ngay để “khẩn cấp hoàn tất retention”** nếu khóa còn dùng cho dữ liệu đang có nghĩa vụ giữ, hoặc nếu không biết bản nào đang chia sẻ khóa đó.

## 11. Mã hóa theo field: quyết định dựa trên purpose và độ nhạy cảm

Một màn hình trạng thái đơn thường chỉ cần **order_ref, status, updated_at**, không cần plaintext của số điện thoại, địa chỉ hoặc ghi chú hỗ trợ. Đó là vấn đề **minimization**, có thể giải quyết trước khi quyết định mã hóa field.

### Ví dụ mapping

| Field | Nhãn giả định | Use case cần plaintext | Hướng bảo vệ |
| --- | --- | --- | --- |
| **order_ref** | Internal/Confidential tùy khả năng liên kết. | Tra cứu đúng đơn theo quyền. | TLS, TDE/storage, không lộ qua URL/log ngoài phạm vi; không tự coi ID là vô hại. |
| **delivery_status** | Internal/Confidential tùy ngữ cảnh. | Khách/nhân viên được phép xem. | TDE + RBAC/ABAC; hạn chế row/tenant và cache. |
| **recipient_phone** | Confidential. | Liên hệ khi giao theo phương thức được duyệt. | Tối thiểu hóa; cân nhắc app/field AEAD nếu rủi ro DB reader; restrict decrypt. |
| **delivery_address** | Confidential. | Carrier đang được phân công giao tại địa điểm. | Cân nhắc field AEAD, key isolation, không gửi cho báo cáo chỉ cần tỉnh. |
| **free_text_note** | Unknown/Confidential tùy nội dung. | Hỗ trợ có thẩm quyền khi có nhu cầu. | Giới hạn thu thập; phân loại, mã hóa phù hợp và hạn chế search/log. |
| **password** | Restricted theo kiểm soát xác thực. | **Không cần khôi phục plaintext** để kiểm tra đăng nhập. | **Password hashing chuyên dụng**, không lưu password có thể giải mã. |
| **API secret/private key** | Restricted. | Service được ủy quyền sử dụng secret. | Secret manager/HSM/KMS, hạn chế export/decrypt, rotation; tránh cho vào bảng thông thường. |
| **province_code** | Có thể Internal hoặc dẫn xuất. | Báo cáo theo tỉnh. | Giảm từ địa chỉ chi tiết; đánh giá nhóm nhỏ, ngăn liên kết dữ liệu. |

**Không coi nhãn của từng trường là bất biến tuyệt đối.** Một delivery_status đơn lẻ có thể không nhạy cảm, nhưng đi kèm customer_ref và vị trí chính xác có thể tạo ra dữ liệu Confidential. Mức nhạy cảm của **record, export và dataset kết hợp** phải được review theo quy mô và khả năng tái nhận diện.

### Tại sao field-level encryption có thể hữu ích?

Nếu người phân tích được phép chạy câu SQL trên DB nhưng không được đọc số điện thoại thực, việc ứng dụng mã hóa phone trước khi lưu và chỉ cấp decrypt cho **service giao hàng** có thể tạo thêm ranh giới, miễn là DB analyst không truy cập key, service hoặc log plaintext. Đây là một khả năng thiết kế, **không phải đảm bảo** trong mọi mô hình phân quyền.

## 12. Search, index và định danh trong hệ thống mã hóa

Mã hóa ngẫu nhiên an toàn thường khiến **hai giá trị plaintext giống nhau tạo ciphertext khác nhau**, vì nonce khác nhau. Điều này giúp tránh lộ phép so sánh đơn giản, nhưng khiến **query equality, LIKE, prefix search, sort và GROUP BY** trên ciphertext không còn hoạt động như trên plaintext.

### Những phương án và đánh đổi

| Nhu cầu | Phương án có thể xem | Rủi ro phải đánh giá |
| --- | --- | --- |
| Tra cứu một ID chính xác. | Dùng ID nội bộ ổn định không phải secret, index theo ID, mã hóa field nhạy cảm riêng. | ID có thể liên kết cá nhân và làm lộ sự tồn tại object nếu API thiếu auth. |
| Equality search trên giá trị nhạy cảm. | Có thể dùng blind index/HMAC có khóa cho dạng chuẩn hóa theo policy. | Dữ liệu ít entropy/dễ đoán có thể bị suy luận qua tần suất; quản lý khóa index và tenant scope. |
| Đếm theo vùng. | Tạo **province_code** riêng từ luồng hợp lệ và chỉ dùng field dẫn xuất cần thiết. | Nhóm nhỏ/linkability và độ chính xác của phép tách địa chỉ. |
| Prefix/fuzzy search tên/địa chỉ. | Thiết kế dịch vụ tìm kiếm có quyền, có thể giữ index riêng được bảo vệ nếu thật sự cần. | Index tạo **bản plaintext/dẫn xuất nhạy cảm mới**, cần retention và xóa. |
| Sort hoặc analytics trên dữ liệu nhạy cảm. | Thực hiện tính toán trong vùng tin cậy được phép, hoặc giảm độ chi tiết/tổng hợp ở nguồn. | Service xử lý phải có quyền decrypt và không đẩy dữ liệu thô ra kho phân tích. |
| Query trực tiếp trên deterministic ciphertext. | Chỉ cân nhắc khi thuật toán/chế độ bảo mật và rủi ro leakage đã được chuyên gia thẩm định. | **Lộ equality/frequency**; không coi AES-GCM với nonce cố định là deterministic encryption an toàn. |

**Không tái sử dụng nonce của AES-GCM để làm ciphertext có thể so sánh.** Đây là lỗi mật mã nghiêm trọng, không phải một cách tối ưu query hợp lệ.

### Blind index không phải ẩn danh

HMAC trên số điện thoại có khóa tốt có thể hạn chế việc người chỉ thấy index đoán trực tiếp nếu không có khóa; nhưng **tần suất và tương quan** vẫn có thể lộ và người có khả năng truy vấn/khóa có thể khai thác. Dùng **tenant scoping, query permissions, chống enumeration và key separation**. Không lập luận “có hash nên dữ liệu không còn cần retention”.

## 13. Multi-tenant encryption và ranh giới giải mã

Trong hệ SaaS nhiều tenant, một lỗi lọc tenant ở API có thể làm data của tenant B được trả cho A. Encryption theo tenant có thể tăng phòng vệ nếu A **không bao giờ được cấp quyền dùng khóa B**, nhưng **không thay** kiểm tra quyền object/tenant.

### Mẫu quyết định

~~~text
actor = verifiedIdentity()
record = loadAuthorizedRecord(actor.tenant, requestedRecordRef)
requirePermission(actor, "READ_DELIVERY_CONTACT", record)
requireApprovedPurpose(actor, record, "assigned_delivery")
envelope = loadCiphertext(record.tenant, record.ref, "recipient_phone")
keyContext = bind(actor.serviceIdentity, record.tenant, record.version)
plaintext = decryptWithApprovedKey(envelope, keyContext)
return minimalRecipientDto(plaintext, allowedFieldsOnly)
~~~

Pseudocode minh họa **luồng quyết định**, không phải API có thể dùng trực tiếp. Nếu service sử dụng chung key policy cho mọi tenant và **caller có thể tự đặt tenant**, encryption không giải quyết cross-tenant access.

### AAD có thể ngăn một kiểu chuyển ciphertext sai chỗ

Khi mã hóa một field, có thể đưa **tenant_ref, record_ref, field_id và envelope_version ổn định** vào AAD. Nếu attacker hoặc lỗi dữ liệu copy ciphertext từ tenant A sang tenant B mà không cập nhật AAD đúng và không có khóa phù hợp, decrypt sẽ không vượt xác minh tag. Tuy nhiên, **AAD không phải authorization**, không ngăn người có quyền decrypt đúng record gửi plaintext cho người nhận trái quyền.

### Đổi tenant/record hoặc khóa

Nếu một bản ghi **thực sự được chuyển quyền sở hữu hợp lệ**, có thể cần giải mã theo context cũ và mã hóa lại theo context/key mới, hoặc dùng thiết kế migration có quyền và audit. Không tự sửa tenant_ref trong DB rồi kỳ vọng ciphertext đã ràng buộc với AAD cũ vẫn giải mã được.

## 14. Key access phải dựa vào nhiệm vụ, không chỉ classification label

Một service có quyền đọc bản ghi không nhất thiết cần **Decrypt** mọi field. Với data minimization, nên tách **read metadata**, **read encrypted envelope**, **decrypt field** và **export plaintext** thành các khả năng có thể kiểm tra riêng.

| Actor/service | Tác vụ | Quyền có thể cần | Quyền không nên mặc định |
| --- | --- | --- | --- |
| **Order status API** | Hiển thị trạng thái đơn. | Đọc status đúng tenant/object. | Decrypt địa chỉ, phone, payment hoặc secret. |
| **Carrier delivery service** | Giao đơn được phân công. | Decrypt dữ liệu giao cần theo field/row/purpose. | Decrypt toàn bộ hồ sơ khách và các tenant khác. |
| **Analytics job** | KPI theo tỉnh/tháng. | Dữ liệu dẫn xuất/tổng hợp được duyệt. | Decrypt toàn bộ địa chỉ/phone để đếm. |
| **Support service** | Xử lý case có thẩm quyền. | Truy cập giới hạn theo case và field cần. | Decrypt toàn bộ DB vì role = support. |
| **Database operator** | Vận hành, backup, tối ưu schema. | Quản trị hạ tầng, monitoring theo quyền. | Tự động có KMS decrypt vào plaintext kinh doanh. |
| **Security/key operator** | Quản trị khóa và audit. | Quản lý policy/rotation có phân tách vai trò. | Vừa duyệt mọi purpose vừa trích xuất toàn bộ plaintext không kiểm soát. |

**Có khả năng gọi KMS không đồng nghĩa được giải mã mọi record.** KMS IAM có thể chỉ ràng buộc theo key/service/environment; authorization theo từng object/field có thể cần enforced trong service và data layer. Nếu có dịch vụ decrypt tập trung, nó phải **kiểm tra ngữ cảnh tin cậy và audit**, không làm “decrypt oracle” nhận ciphertext bất kỳ rồi trả plaintext.

## 15. Ví dụ Java: mã hóa field bằng AES-GCM

Ví dụ dưới đây dùng **Java 17+**, các API **javax.crypto** và **java.security.SecureRandom** có trong JDK. Mục đích là cho thấy cách dùng thư viện mật mã ở mức tối thiểu: **nonce mới, tag được kiểm tra, AAD ràng buộc ngữ cảnh, key không nằm trong payload**.

**Giả định:** key AES được cung cấp từ cơ chế **KMS/envelope encryption đã xác thực**; code **không** mô tả cách nhận khóa an toàn ở production. Để đơn giản hóa, mỗi field dùng một key có độ dài hợp lệ. Đối với dữ liệu quy mô lớn, phải thiết kế **nonce uniqueness, envelope/key scope, ciphertext format migration và quyền KMS** theo khối lượng thực tế.

### 15.1. Envelope chứa ciphertext, không chứa raw key

~~~java
package com.example.security;

public record EncryptedField(
    String formatVersion,
    String keyRef,
    String nonceBase64,
    String ciphertextAndTagBase64
) {}
~~~

Tag được JCE nối vào đầu ra của **Cipher.doFinal** trong chế độ GCM; ví dụ dùng tên **ciphertextAndTag** để tránh hiểu nhầm phần tag không được lưu. **keyRef** là tham chiếu tới khóa/wrapped DEK trong registry được quản trị, **không** phải chính khóa. Khi triển khai, cần thêm metadata định dạng/AAD/asset version và nguồn tin cậy để chọn đúng key.

### 15.2. Class sử dụng AES-GCM

~~~java
package com.example.security;

import java.io.ByteArrayOutputStream;
import java.io.DataOutputStream;
import java.io.IOException;
import java.nio.charset.StandardCharsets;
import java.security.GeneralSecurityException;
import java.security.SecureRandom;
import java.util.Base64;
import javax.crypto.Cipher;
import javax.crypto.SecretKey;
import javax.crypto.spec.GCMParameterSpec;

public final class FieldAeadExample {

    private static final String ALGORITHM = "AES/GCM/NoPadding";
    private static final int NONCE_BYTES = 12; // 96 bits
    private static final int TAG_BITS = 128;
    private static final SecureRandom RANDOM = new SecureRandom();

    private FieldAeadExample() {}

    public static EncryptedField encrypt(
        String plainValue,
        SecretKey dek,
        String keyRef,
        String tenantRef,
        String recordRef,
        String fieldId
    ) throws GeneralSecurityException {
        if (plainValue == null || dek == null || keyRef == null) {
            throw new IllegalArgumentException("Missing encryption input");
        }

        byte[] nonce = new byte[NONCE_BYTES];
        RANDOM.nextBytes(nonce);

        Cipher cipher = Cipher.getInstance(ALGORITHM);
        cipher.init(Cipher.ENCRYPT_MODE, dek,
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(tenantRef, recordRef, fieldId));

        byte[] encrypted = cipher.doFinal(
            plainValue.getBytes(StandardCharsets.UTF_8)
        );
        return new EncryptedField(
            "AES-GCM-v1",
            keyRef,
            Base64.getEncoder().encodeToString(nonce),
            Base64.getEncoder().encodeToString(encrypted)
        );
    }

    public static String decrypt(
        EncryptedField envelope,
        SecretKey authorizedDek,
        String tenantRef,
        String recordRef,
        String fieldId
    ) throws GeneralSecurityException {
        if (envelope == null || authorizedDek == null
            || !"AES-GCM-v1".equals(envelope.formatVersion())) {
            throw new GeneralSecurityException("Invalid encrypted field");
        }

        final byte[] nonce;
        final byte[] ciphertextAndTag;
        try {
            nonce = Base64.getDecoder().decode(envelope.nonceBase64());
            ciphertextAndTag = Base64.getDecoder().decode(
                envelope.ciphertextAndTagBase64()
            );
        } catch (IllegalArgumentException ex) {
            throw new GeneralSecurityException("Invalid envelope", ex);
        }

        if (nonce.length != NONCE_BYTES || ciphertextAndTag.length < 16) {
            throw new GeneralSecurityException("Invalid envelope length");
        }

        Cipher cipher = Cipher.getInstance(ALGORITHM);
        cipher.init(Cipher.DECRYPT_MODE, authorizedDek,
            new GCMParameterSpec(TAG_BITS, nonce));
        cipher.updateAAD(aad(tenantRef, recordRef, fieldId));

        // AEAD tag verification is part of doFinal.
        // On failed authentication, do not use or expose plaintext.
        byte[] plain = cipher.doFinal(ciphertextAndTag);
        return new String(plain, StandardCharsets.UTF_8);
    }

    private static byte[] aad(
        String tenantRef,
        String recordRef,
        String fieldId
    ) {
        if (tenantRef == null || recordRef == null || fieldId == null) {
            throw new IllegalArgumentException("Missing AAD context");
        }
        try {
            ByteArrayOutputStream output = new ByteArrayOutputStream();
            DataOutputStream stream = new DataOutputStream(output);
            writeComponent(stream, tenantRef);
            writeComponent(stream, recordRef);
            writeComponent(stream, fieldId);
            stream.flush();
            return output.toByteArray();
        } catch (IOException impossibleForMemoryStream) {
            throw new IllegalStateException("AAD encoding failed",
                impossibleForMemoryStream);
        }
    }

    private static void writeComponent(
        DataOutputStream stream,
        String value
    ) throws IOException {
        byte[] encoded = value.getBytes(StandardCharsets.UTF_8);
        stream.writeInt(encoded.length);
        stream.write(encoded);
    }
}
~~~

**Giải thích:**

1. **SecureRandom** sinh nonce mới cho mỗi lần encrypt; điều kiện an toàn của GCM là **không lặp nonce với cùng key**, vì vậy phải có cơ chế kiểm soát xác suất va chạm/giới hạn số thông điệp cho key. Không sao chép code rồi dùng cùng một DEK mãi mãi cho mọi bản ghi/tenant.
2. **GCMParameterSpec(128, nonce)** chọn tag 128 bit và nonce 96 bit; tag là phần của đầu ra Cipher.doFinal theo provider hỗ trợ.
3. **AAD có độ dài từng thành phần** tránh nhập nhằng do ghép chuỗi tenant/record/field bằng dấu phân cách. Đổi tenant/field/record khi decrypt sẽ dẫn tới tag fail nếu không dùng cùng context.
4. Đầu ra dùng **Base64 để lưu byte**, không coi Base64 là lớp bảo mật. Key được tách khỏi envelope.
5. **Decrypt không log plaintext** và phải xử lý GeneralSecurityException như thất bại xác thực/định dạng phù hợp; không fallback trả ciphertext hoặc dữ liệu chưa xác thực cho người dùng.

### 15.3. Những gì ví dụ cố ý chưa thực hiện

- Không tự tạo/sao lưu/rotation **DEK, KEK** hoặc KMS policy.
- Không định nghĩa **keyRef resolution, tenant authorization và field-level permission** trong lời gọi decrypt.
- Không giải quyết nhu cầu **streaming dữ liệu lớn**, bảo vệ heap dump, zeroization đáng tin trong môi trường Java hay memory lifetime.
- Không bảo đảm nonce ngẫu nhiên 96 bit không va chạm ở khối lượng cực lớn; phải thẩm định usage limits theo kiến trúc.
- Không quản lý **key version**, field schema migration, data retention, legal hold, backup hoặc test hiệu năng.
- Không thay các phép kiểm tra **access control** trước decrypt hoặc trước trả response.

### 15.4. Không hardcode key trong code

~~~java
// KHÔNG NÊN:
// String secret = "1234567890123456";
// byte[] key = secret.getBytes(StandardCharsets.UTF_8);

// ĐÚNG HƯỚNG:
// AuthorizedKeyHandle handle = kms.resolveForPurpose(
//     trustedActor, tenantRef, fieldId, approvedPurpose);
// SecretKey dek = handle.useAuthorizedDataKey();
// FieldAeadExample.encrypt(value, dek, handle.keyRef(), ...);
~~~

**AuthorizedKeyHandle** là một abstraction gợi ý, không phải lớp Java có sẵn. Trong thiết kế thực tế, ưu tiên **SDK và cơ chế key management được kiểm chứng**, tránh đưa raw key tới nơi không cần.

## 16. Định dạng ciphertext và phiên bản mã hóa

Ciphertext không nên được lưu như một chuỗi không có metadata. Khi thuật toán, key hoặc AAD format đổi, hệ thống cần biết cách **giải mã dữ liệu cũ hợp lệ và migrate**.

### JSON envelope minh họa

~~~json
{
  "format_version": "AES-GCM-v1",
  "asset_ref": "delivery-contact-demo-042",
  "field_id": "recipient_phone",
  "key_ref": "kms-key-reference-demo",
  "wrapped_dek_ref": "wrapped-dek-reference-demo",
  "nonce_b64": "BASE64_NONCE_PLACEHOLDER",
  "ciphertext_and_tag_b64": "BASE64_CIPHERTEXT_PLACEHOLDER",
  "aad_contract": "tenant-record-field:v1"
}
~~~

Placeholder chỉ minh họa **schema**, không phải ciphertext hợp lệ. **tenant, record, field và AAD contract** phải được lấy từ dữ liệu và registry đáng tin để xác minh; attacker không được tùy ý thay metadata hay chỉ định key của tenant khác.

### Các bước khi đổi định dạng

1. Xác định các record/field dùng phiên bản cũ.
2. Đánh giá **threat và migration strategy**: rewrap, re-encrypt, lazy re-encrypt khi đọc hoặc batch có phạm vi.
3. Đảm bảo cả writer và reader hiểu rõ **format_version**; không fallback xuống thuật toán yếu nếu không được phê duyệt.
4. Dùng **record/field/tenant metadata** để bảo vệ chống nhầm AAD hoặc sai key.
5. Kiểm thử decrypt dữ liệu cũ cần giữ, decrypt fail với context sai, và không làm lộ plaintext trong migration/log.
6. Chỉ nghỉ hưu key/version cũ khi dữ liệu còn cần giải mã đã được chuyển đổi hoặc đã hết vòng đời.

**Cẩn trọng với key rotation:** Thay keyRef mà không rewrap/re-encrypt tương ứng có thể làm dữ liệu hợp lệ **không thể giải mã**. Ngược lại, giữ key cũ vô thời hạn sau khi mọi dữ liệu liên quan đã xóa làm tăng phạm vi quản trị không cần thiết.

## 17. TLS: mã hóa đường truyền theo mọi mức nhạy cảm

TLS thường là nền tảng bảo vệ cho dữ liệu trên mạng. Có thể áp dụng **TLS hiện đại và cấu hình được phê duyệt**, ưu tiên phiên bản/cipher suite an toàn được nền tảng hỗ trợ; kiểm tra cụ thể theo sản phẩm và tiêu chuẩn đang áp dụng thay vì copy tùy tiện một danh sách thuật toán cũ.

### Những lỗi cấu hình thường gặp

- Client **bỏ qua xác minh certificate/hostname** để kết nối “cho nhanh”.
- TLS chỉ bật từ browser đến gateway, còn gateway → service/database chạy plaintext trên mạng không được kiểm soát.
- Service nhận certificate nhưng không kiểm tra danh tính chính xác của endpoint.
- Dùng **mTLS** rồi cho mọi service có chứng chỉ được đọc mọi bản ghi, không có object authorization.
- Đưa token, session hoặc dữ liệu cá nhân vào query string/URL, khiến access log và analytics lưu lâu dù đường truyền có TLS.
- Proxy, API gateway hoặc APM lưu **request/response body plaintext** sau khi TLS termination.
- Không xác minh kênh tới **object storage, broker, cache, KMS hoặc partner endpoint**.

### Ví dụ cấu hình ứng dụng

~~~yaml
# Cấu hình mang tính định hướng, không phải mẫu triển khai đủ cho production.
outbound_security:
  partner_api:
    require_tls: true
    verify_hostname: true
    trust_material_source: approved_trust_store
    require_approved_recipient_identity: true
    log_request_body: false
  internal_service_calls:
    require_tls: true
    require_mtls_where_approved: true
    enforce_service_identity_and_business_authorization: true
  database:
    require_tls: true
    verify_server_identity: true
~~~

Đây không phải thuộc tính cấu hình chuẩn của Spring Boot hoặc một TLS SDK cụ thể. Muốn áp dụng phải chuyển nó sang cấu hình chính xác của framework/driver/cloud và **kiểm thử handshake, trust chain, rotation và failure behavior**.

### TLS không bảo vệ sau giải mã

Một webhook gửi địa chỉ qua HTTPS tới đối tác được phép giải mã ngay tại endpoint. Nếu đối tác lưu nguyên payload vào log hoặc chuyển tiếp cho consumer khác, TLS không ngăn việc này. **Contract dữ liệu, hạn chế field/row, retention và audit** vẫn cần thiết.

## 18. Dữ liệu mã hóa trong API, event và chia sẻ đối tác

**Đừng gửi dữ liệu không cần thiết rồi dùng encryption để hợp thức hóa.** Một đối tác giao hàng có thể cần thông tin giao cho những đơn được phân công, không cần lịch sử mua hoặc payment details.

### Một event quá rộng

~~~json
{
  "event_type": "ORDER_UPDATED",
  "order_ref": "ORD-DEMO-041",
  "status": "IN_TRANSIT",
  "recipient_phone": "0000000000",
  "delivery_address": "Dia chi gia lap",
  "internal_note": "Khong can cho consumer"
}
~~~

Cho dù event topic, disk broker và kết nối đều mã hóa, **mọi consumer có quyền đọc event** vẫn có thể nhận thông tin dư. Message body có thể đi vào retry, DLQ, log và data lake.

### Event có data contract tối thiểu

~~~json
{
  "event_type": "ORDER_STATUS_CHANGED",
  "event_version": 2,
  "order_ref": "ORD-DEMO-041",
  "status": "IN_TRANSIT",
  "occurred_at": "2026-11-30T08:00:00Z"
}
~~~

Thông tin liên hệ nên đi qua một **luồng có scope và approval riêng**, có thể kết hợp field encryption hoặc file encryption khi threat model cho thấy cần bảo vệ thêm giữa các bên trung gian. Không dùng chung key với mọi recipient nếu muốn cô lập quyền giải mã.

### Khi nào cần end-to-end hoặc recipient-specific encryption?

Nếu dữ liệu đi qua dịch vụ trung gian **không được phép đọc nội dung**, mã hóa dành riêng cho bên nhận có thể hợp lý, với cơ chế quản lý/định danh khóa công khai và xác nhận recipient. Nhưng end-to-end encryption có thể làm **server-side search, DLP content scanning, malware inspection hoặc khôi phục dữ liệu** khó khăn hơn. Thiết kế cần cân đối với mục đích, threat model và khả năng thực thi; không tự tuyên bố E2EE chỉ vì service mã hóa file ở server rồi giữ khóa tại cùng server.

### Bên nhận có khả năng giải mã

Một khi recipient hợp lệ được cấp quyền lấy plaintext, **encryption không buộc họ xóa đúng hạn hoặc không sử dụng sai mục đích**. Cần hợp đồng/xác nhận xử lý phù hợp, row/field scope, kiểm tra khả năng chia sẻ tiếp và trách nhiệm incident.

## 19. Data at rest ở cache, log, queue, export và bản sao

**Mã hóa DB nguồn không kéo theo mã hóa mọi nơi mà dữ liệu đã đi qua**. Bảng kiểm sau giúp kết nối encryption với data map.

| Điểm lưu | Rủi ro chính | Biện pháp và kiểm chứng |
| --- | --- | --- |
| **Database chính** | Snapshot/file data và SQL reader. | TDE/storage encryption; authorization; field AEAD nếu threat model yêu cầu; test decrypt boundary. |
| **Redis/cache** | Payload plaintext trong RAM, RDB/AOF, replica, dump. | Tối thiểu hóa field, TTL, quyền, TLS, persistence encryption; tránh cache plaintext Restricted nếu không có nhu cầu. |
| **Object storage** | File export và version cũ có thể bị đọc. | Server-side/client-side encryption theo threat, IAM, version lifecycle, presigned link scope. |
| **Message broker/DLQ** | Event body, retry và replay tồn tại ngoài nguồn. | Transport/storage encryption, ACL consumer, schema tối thiểu, retention. |
| **Search index** | Token, snippet, trường chưa mã hóa để tìm kiếm. | Kiểm tra index schema, quyền, dữ liệu dẫn xuất, deletion/reindex. |
| **Logs/traces** | Plaintext do debug hoặc exception. | **Không ghi raw data**, cấu hình redaction, giới hạn truy cập, retention; encryption of logs chỉ là lớp thêm. |
| **Backup/replica** | Bản sao giữ dữ liệu/khóa theo lịch khác. | Encryption, key restore, access separation, lifecycle, restore rehearsal. |
| **Analytics** | Raw data hoặc join keys vượt mục đích báo cáo. | Chỉ truyền projection/aggregate; bảo vệ index và BI export, đánh giá nhóm nhỏ. |
| **Staging/test** | Dữ liệu production và key prod bị tái sử dụng. | Fixture giả, key/env tách biệt, không cấp prod KMS decrypt cho staging. |
| **Browser/endpoint** | Local cache, service worker, download, clipboard. | Không gửi field không cần, cache-control phù hợp, quyền phiên, hiểu giới hạn của revoke. |
| **Partner** | Recipient có plaintext và các bản sao downstream. | Hợp đồng xử lý, scope, mã hóa kênh/file, key recipient, retention và xác nhận khi phù hợp. |

**Không dùng encryption để che dấu over-retention.** Một file backup đã mã hóa vẫn cần lịch giữ, owner và cách xử lý khi hết hạn; một cache ciphertext vẫn có thể là nguồn dữ liệu có thể giải mã được.

## 20. Encryption, masking và tokenization ở từng trust boundary

Một dữ liệu có thể đi qua nhiều biến đổi:

~~~mermaid
flowchart TD
    A[("Nguồn có phone + address")] --> B["Purpose + classification"]
    B --> C{"Use case cần field nào?"}
    C -- "Không cần" --> D["Omit field / projection"]
    C -- "Chỉ cần vùng" --> E["Generalize thành province_code"]
    C -- "Cần tham chiếu" --> F["Token/reference có quyền"]
    C -- "Cần plaintext có điều kiện" --> G["AEAD-encrypted storage"]
    G --> H["Verified actor/recipient + field authorization"]
    H --> I["Decrypt ở vùng tin cậy đúng lúc"]
    I --> J["Minimal DTO + approved secure channel"]
    E --> K["Aggregated report với small-group checks"]
    D --> L["Không tạo bản sao dư"]
    F --> M["Token mapping có quyền/retention riêng"]
~~~

### Ba quyết định không nên đảo thứ tự

1. **Có cần field đó không?** Nếu không cần thì bỏ khỏi query/response/collection.
2. **Có cần giá trị đầy đủ không?** Nếu chỉ cần phân loại, mã vùng hoặc token, giảm độ chi tiết trước khi chia sẻ.
3. **Ai thực sự cần giải mã và ở đâu?** Khi cần plaintext, dùng encryption và quyền phù hợp tới điểm cần sử dụng.

Không giả định “encrypted data không cần classification”: ciphertext vẫn có thể bị giải mã, liên kết metadata, bị giữ sai lịch hoặc bị sử dụng qua service có decrypt grant.

### Ví dụ chăm sóc khách hàng

Một nhân viên hỗ trợ chỉ cần xác nhận **đã có kênh liên lạc**. Backend có thể trả boolean hoặc loại kênh thay vì phone/email đầy đủ. Nếu cần xác minh một phần, có thể trả giá trị masking phù hợp. Việc service hỗ trợ có quyền hiển thị masked phone **không tự chứng minh** service đó nên có quyền KMS decrypt raw phone trong mọi đường xử lý.

## 21. Retention, deletion và khả năng crypto-erasure

**Encryption lifecycle phải phục vụ deletion lifecycle**, không đi ngược. Khi dữ liệu hết mục đích giữ, cần áp dụng deletion rule lên source, cache, export, logs, search, message, backup và đối tác theo điều kiện.

### Crypto-erasure là gì?

**Cryptographic erasure** dựa vào việc làm dữ liệu mã hóa **không còn khả năng giải mã bằng khóa khả dụng**. Kỹ thuật này có thể hữu ích nếu vật lý không thể xóa từng byte trong một backup hoặc object lớn, nhưng chỉ có hiệu lực khi đáp ứng điều kiện thiết kế chặt.

### Các điều kiện cần đánh giá

1. **Mọi bản dữ liệu cần xử lý đều thực sự được mã hóa** bằng hệ khóa liên quan.
2. **Không còn bản plaintext ở kho khác, log, export, cache hoặc downstream** không được xử lý.
3. **Khóa và mọi bản sao/backup của khóa** được quản lý; không còn cách khôi phục thông qua KMS, HSM, escrow hoặc snapshot khác.
4. **Key scope đủ hẹp** để không làm mất dữ liệu vẫn có nghĩa vụ giữ hợp lệ.
5. **DEK và KEK hierarchy** rõ: xóa một KEK dùng chung có thể phá hủy dữ liệu khác; xóa một DEK chỉ có ý nghĩa nếu không có bản DEK đã unwrap ở nơi khác.
6. **Bằng chứng và khả năng kiểm thử** đủ cho yêu cầu của tổ chức; không suy “disable key” luôn tương đương destroy key.
7. **Quy trình khôi phục** không vô tình đưa khóa đã xử lý hoặc bản plaintext trở lại.

### Soft delete, revoke và crypto-erasure khác nhau

| Hành động | Điều xảy ra | Điều chưa được chứng minh |
| --- | --- | --- |
| **Soft delete** | Ứng dụng đánh dấu không phục vụ record. | Raw data đã rời DB/backup. |
| **Revoke decrypt** | Service không còn quyền gọi decrypt theo policy hiện hành. | Khóa đã bị hủy hoặc quyền không thể được cấp lại. |
| **Disable key** | Có thể tạm ngăn dùng key qua một hệ thống quản lý. | Không có bản sao khóa/kênh decrypt khác; key đã bị destroy. |
| **Destroy isolated key** | Dữ liệu chỉ có thể mở bằng key này có thể trở nên không thể giải mã nếu mọi điều kiện được thỏa. | Mọi bản plaintext hoặc dữ liệu cùng key đã được xử lý đúng. |
| **Physical/logical purge** | Xóa dữ liệu ở những kho được quản lý theo chính sách. | Không còn bản sao ngoài phạm vi quản lý. |

**Không giữ ciphertext vô thời hạn chỉ vì đã hủy key**, trừ khi có cơ sở và retention phù hợp. Cần ghi rõ ngữ nghĩa và giới hạn trong chính sách xóa, thay vì dùng thuật ngữ crypto-erasure làm bằng chứng chung.

## 22. Backup/restore và trách nhiệm của khóa

Backup phục vụ khôi phục, vì vậy một hệ thống có thể có **backup mã hóa được** nhưng **không thể restore** nếu key bị xóa/không truy cập được. Ngược lại, một hệ thống restore thành công vào môi trường ít quyền hơn có thể làm lộ dữ liệu đã được bảo vệ.

### Câu hỏi thiết kế

- Backup dùng **key nào**, cùng key với production hay key đã tách phù hợp?
- Ai có quyền **restore backup và gọi KMS decrypt**? Hai quyền này có cần phân tách không?
- Khóa cũ cần giữ bao lâu để khôi phục dữ liệu **còn retention hợp lệ**?
- Key rotation có giữ khả năng giải mã các snapshot cần thiết không?
- Khi một record đã được xóa, quy trình restore có **reconcile deletion ledger** trước khi phục vụ lại không?
- Backup ở region/tenant khác có nghĩa vụ hoặc giới hạn truy cập nào?
- Có bài test **khóa không dùng được, key revoked, KMS outage, restore data với key version cũ** chưa?

### Kịch bản tái xuất hiện

~~~text
T1: Phone field được mã hóa với DEK v3 và tồn tại trong backup.
T2: Deletion rule xóa phone ở DB nguồn; bản ghi xóa được ledger ghi lại.
T3: Restore một backup tạo từ T1.
T4: Nếu ứng dụng mở truy cập mà chưa reconcile, phone có thể xuất hiện lại.
~~~

Ngay cả khi backup được mã hóa tốt, dữ liệu có thể **resurrect** sau restore. Cần áp lại deletion decisions, kiểm tra purpose, quyền, tài sản version và cache/index. Nếu định dùng crypto-erasure, phải xét key backup/restore và những mục đích khác đang cần cùng key.

## 23. Key rotation, compromise và ứng cứu sự cố

Rotation là một phần của key lifecycle, nhưng **đổi khóa theo lịch không tự sửa việc lộ plaintext hoặc cấp quyền quá rộng**.

### Các loại sự kiện

| Sự kiện | Hướng xử lý theo quy trình |
| --- | --- |
| **Đến lịch rotate KEK** | Tạo/activate phiên bản phù hợp, rewrap DEK khi cần, giữ decrypt dữ liệu hợp lệ, kiểm thử backup. |
| **DEK nghi bị lộ** | Xác định asset/tenant/key scope, hạn chế quyền, đánh giá re-encrypt với DEK mới và các bản copy liên quan. |
| **KMS IAM bị cấp quá rộng** | Thu hẹp grant, rà audit, kiểm tra decrypt operations và blast radius. |
| **Service bị chiếm trong lúc có plaintext** | Không chỉ rotate key; xử lý token/service identity, memory/log, dữ liệu đã xuất và bên nhận. |
| **Khóa bị vô hiệu hóa nhầm** | Khôi phục theo thẩm quyền, kiểm tra integrity và tác động nghiệp vụ; không bỏ qua kiểm soát để nhanh hoạt động lại. |
| **Ngừng sử dụng một key** | Xác nhận không còn dữ liệu cần decrypt, backup cần restore hoặc hold liên quan trước khi destroy. |

### Không nhầm rewrap với re-encrypt

**Rewrap** thay đổi lớp bảo vệ DEK (KEK) nhưng không đổi chính DEK dùng mã hóa dữ liệu. **Re-encrypt** dùng khóa dữ liệu mới, thay đổi ciphertext và phải làm cẩn thận với AAD, nonce, version, transaction và khả năng rollback. Khi DEK đã lộ, rewrap DEK đó thường **không loại bỏ tác động của việc lộ DEK**.

### Quản trị thay đổi khẩn cấp

Một key policy mới có thể khiến service không giải mã được dữ liệu hợp lệ. Cần runbook, phê duyệt thích hợp, thứ tự deploy reader/writer, giám sát KMS errors và rollback **không tái cấp quyền quá rộng**. Không in raw key hoặc customer data vào ticket để điều tra.

## 24. KMS outage và trade-off giữa confidentiality và availability

Giả sử một service cần KMS để decrypt địa chỉ giao, nhưng KMS tạm không sẵn sàng.

### Phản ứng cần thiết kế theo use case

- **Không trả ciphertext như plaintext** hoặc tự bỏ kiểm tra tag.
- **Không dùng key hardcoded “dự phòng”** nằm trong source/biến môi trường chung để vượt KMS.
- **Không fail-open authorization** bằng cách cấp decrypt cho mọi actor.
- Có thể **retry bounded**, circuit breaker, degrade sang use case không cần field, hold/export later hoặc sử dụng cache key material ngắn hạn được phê duyệt nếu threat model và chính sách cho phép.
- Với hoạt động khẩn cấp quan trọng, cần **runbook riêng được thẩm định**; không tự tạo backdoor giải mã.
- Ghi metric **KMS unavailable, decrypt denied, wrong context, authentication failed** ở dạng metadata và reason code, không log key/ciphertext/plaintext ngoài nhu cầu được duyệt.

### Cache khóa: lợi ích và rủi ro

Giữ plaintext DEK trong memory một thời gian ngắn có thể giảm latency/KMS load nhưng tăng nguy cơ memory scraping và độ trễ thu hồi grant. Nếu cache key được cho phép, cần scope, expiry, isolation và invalidation; không tự dùng cache chung cho mọi tenant và không giả định Java có thể xóa sạch byte khỏi heap một cách chắc chắn.

## 25. Policy-as-data: ma trận mã hóa có thể review

Để tránh mỗi team tự đặt luật riêng, nên có **policy registry** mô tả mapping **label + asset + processing purpose + destination + key owner + controls**.

~~~yaml
# Ví dụ governance policy, KHÔNG phải cấu hình KMS chạy trực tiếp.
policy_id: encryption_by_sensitivity
policy_version: 3
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
business_owner: data_protection_governance
security_owner: application_security
scope:
  assets:
    - orders
    - delivery_contacts
    - support_notes
    - partner_exports
    - backups_and_derived_copies
  environments:
    - production
baseline:
  secure_transport: required
  endpoint_identity_verification: required
  managed_storage_encryption: required
  prohibit_plaintext_secrets_in_logs: true
  enforce_purpose_and_row_field_authorization: true
  deny_unknown_or_unapproved_recipient: true
classifications:
  Public:
    approved_publication_version_required: true
    baseline_controls_apply: true
  Internal:
    access_scope: approved_internal_roles_and_objects
    key_management: managed_kms_or_approved_platform
  Confidential:
    require_data_minimization: true
    review_application_level_encryption_by_threat_model: true
    decrypt_scope: authorized_service_purpose_field_and_tenant
    export_requires_verified_recipient: true
    audit_plaintext: false
  Restricted:
    prefer_not_collecting_or_dedicated_secret_store: true
    key_isolation_review: required
    plaintext_export: deny_unless_specific_approved_workflow
    decrypt_authority: strictly_scoped_and_reviewed
assets:
  delivery_contact:
    classification: Confidential
    purpose_ref: assigned_delivery_fulfillment
    fields:
      - recipient_phone
      - delivery_address
    storage:
      encryption: application_level_aead_with_managed_dek
      envelope_format_version: AES-GCM-v1
      key_ref_source: trusted_key_registry
      aad_contract: tenant_record_field_v1
    authorized_decrypt_services:
      - approved_delivery_service
    query_access:
      require_row_tenant_and_assignment_checks: true
    exports:
      field_contract_ref: approved_delivery_partner_contract
      omit_unneeded_fields: true
  order_status:
    classification: Internal
    storage:
      encryption: managed_platform_storage_encryption
    authorized_decrypt_services: []
key_lifecycle:
  create_and_rotate: approved_kms_procedure
  prevent_nonce_reuse_per_key: true
  separate_production_and_test_keys: true
  require_recovery_testing: true
  compromise_action: security_incident_workflow
deletion:
  retention_source: approved_asset_specific_schedule
  reconcile_after_restore: true
  crypto_erasure_requires_key_scope_and_copy_review: true
audit:
  log_raw_key: false
  log_raw_plaintext: false
  log_access_decision_and_key_ref_only_when_needed: true
  evidence_retention_ref: approved_crypto_audit_schedule
review_triggers:
  - new_data_category
  - label_changed
  - new_decrypt_service
  - new_partner_or_export_channel
  - key_scope_changed
  - crypto_format_migration
  - new_backup_or_cache_copy
  - incident_or_compromise
~~~

**YAML không tự tạo encryption.** Phải xác minh thực tế DB/TLS/KMS/API/adapter có được cấu hình đúng, encryption key policy có enforced, field thật được mã hóa và các service không được phép không thể giải mã. Đặt **algorithm: AES-GCM-v1** trong một metadata file nhưng service vẫn ghi plaintext là **không đạt**.

### Khi policy cho phép cấu hình ngoại lệ

Một workflow có thể cần dịch vụ đặc biệt decrypt Restricted field trong một scope rất hẹp. Ngoại lệ cần **reason, owner/approver, purpose, field/row/tenant, key grants, thời hạn, audit và điều kiện không thể vượt**. Không tạo **global_allow_decrypt=true** để giải quyết một case.

### Key ID không nhất thiết vô hại

Key reference có thể giúp suy ra tenant, tài sản hoặc sự kiện nhạy cảm. Audit cần dùng **mã tham chiếu phù hợp, hạn chế quyền và retention**; không nhất thiết đưa keyRef vào mọi log user-facing.

## 26. Kiểm chứng encryption: đừng chỉ kiểm tra cờ “enabled”

Một dashboard cloud báo **“Encryption: On”** thường cho biết một lớp nào đó đã bật, chứ **không chứng minh tất cả bản sao, đường truyền và quyền giải mã** đều phù hợp. Cần đo kết quả theo ranh giới.

### Các loại bằng chứng

| Ranh giới | Cần xác minh | Bằng chứng thích hợp |
| --- | --- | --- |
| **Client → API** | TLS, endpoint certificate, không dùng cấu hình bỏ verify. | Kiểm tra cấu hình/handshake và test từ client được kiểm soát. |
| **Service → database** | TLS kết nối và DB at-rest encryption. | Config driver/DB, key ownership và test kết nối không bảo vệ bị từ chối. |
| **Application field → DB** | Field nhạy cảm không lưu plaintext ở cột được bảo vệ. | Integration test với fixture và đọc raw field trong scope test. |
| **Ciphertext integrity** | Sai tag/nonce/AAD bị từ chối. | Negative test sửa một byte và đổi tenant/field context. |
| **KMS permission** | Chỉ service/purpose được cấp quyền unwrap/decrypt. | Test identity đúng/sai, IAM policy và audit metadata. |
| **Key rotation** | Dữ liệu cũ hợp lệ vẫn giải mã; dữ liệu mới dùng key/version được duyệt. | Migration/restore test với key versions và dataset giả. |
| **Export/event** | Chỉ field được phép, recipient đúng; không log plaintext. | Contract test kiểm tra serialized payload, topic ACL và log fixture. |
| **Backup** | Backup được mã hóa và khôi phục khi cần, không mở rộng quyền. | Restore rehearsal, quyền KMS/backup và post-restore reconciliation. |
| **Retention/deletion** | Key/ciphertext/bản copy được xử lý theo schedule. | Ledger, per-target outcome, version checks và exception report. |
| **Incident** | Có thể biết key/scope nào bị lộ và ngừng quyền. | KMS access audit, runbook và bảng phân tách tenant/asset. |

### Không dùng dữ liệu thật để chứng minh

Tạo fixture như **phone = 0000000000** hoặc một chuỗi đánh dấu không có giá trị thực; encrypt rồi đọc lại raw storage trong môi trường test để xác nhận không có plaintext. Không dump dữ liệu production hay raw key ra log để chụp hình “bằng chứng”. Cũng không chỉ so sánh ciphertext có khác plaintext hay không mà bỏ qua **integrity, khả năng decrypt đúng context, quyền KMS và copy ngoài DB**.

### Các trạng thái cần tách

- **CONFIGURED:** một lớp encryption đã khai báo.
- **ENFORCED:** request không phù hợp bị từ chối và dữ liệu thực đi qua cơ chế đã kiểm tra.
- **VERIFIED:** test/đối soát chứng minh lớp bảo vệ đúng scope.
- **PARTIAL:** còn kho/đường truyền/key grant chưa được xác minh.
- **EXCEPTION/UNKNOWN:** không đủ dữ kiện hoặc có đường phải review.

Không báo “mọi dữ liệu đã được mã hóa và bảo vệ” nếu chỉ biết cờ mã hóa của DB mà chưa kiểm tra backup, export và data flow.

## 27. Ma trận kiểm thử cho encryption theo mức nhạy cảm

### 27.1. Functional + negative + security tests

| Nhóm test | Fixture/điều kiện | Kết quả đạt |
| --- | --- | --- |
| **Encrypt/decrypt hợp lệ** | Giá trị giả UTF-8 chứa dấu tiếng Việt. | Giải mã đúng byte/nội dung sau round-trip được phép. |
| **Randomized encryption** | Encrypt hai lần cùng plaintext với key/context trong giới hạn test. | Nonce được tạo khác nhau và ciphertext thường khác; có kiểm soát uniqueness theo thiết kế. |
| **Tampered ciphertext** | Sửa một byte ciphertext/tag. | AEAD verification fail, không sử dụng plaintext. |
| **Tampered nonce** | Đổi nonce hoặc sai độ dài. | Fail an toàn, không fallback. |
| **Wrong key** | Dùng DEK khác. | Không decrypt thành công; không để lộ giá trị. |
| **Wrong AAD** | Thay tenant_ref, record_ref hoặc field_id. | Fail tag verification. |
| **Wrong tenant access** | Actor tenant A yêu cầu field B. | Deny trước decrypt, không gọi KMS cho scope ngoài quyền. |
| **Wrong field permission** | Status API đòi raw recipient_phone. | Deny hoặc không cung cấp field; không mở decrypt permission. |
| **Missing classification** | Asset chưa xác nhận nhãn. | Bảo vệ tạm, không tự mở export/decrypt vượt policy. |
| **Malformed envelope** | Base64 lỗi, thiếu keyRef/version, ciphertext ngắn. | Reject, không crash dump/raw data, reason code an toàn. |
| **Legacy ciphertext** | Record dùng format/key v1 còn retention hợp lệ. | Đọc được theo migration policy hoặc có lộ trình xử lý, không silent fallback yếu. |
| **Key rotation** | KEK mới, wrapped DEK cũ. | Rewrap/unwrap đúng, không mất dữ liệu đang cần. |
| **DEK compromise** | Mô phỏng thu hồi quyền và cần re-encrypt. | Kế hoạch cô lập scope, re-encrypt/incident và không tuyên bố rewrap đã giải quyết. |
| **KMS denied** | Identity thiếu quyền decrypt. | Fail closed cho thao tác nhạy cảm, không dùng backdoor key. |
| **KMS outage** | KMS tạm không sẵn sàng. | Retry/hold/degrade theo policy, không log plaintext/key. |
| **TLS identity** | Kết nối tới endpoint có certificate sai hostname. | Kết nối bị từ chối, không disable verify. |
| **Backend plaintext logging** | Fixture chứa chuỗi đánh dấu nhạy cảm giả. | Không xuất hiện trong logs/traces/tickets theo scope kiểm thử. |
| **Cache persistence** | Cache entry liên quan field nhạy cảm. | Quyền/TTL/encryption phù hợp; không có shared cache lộ dữ liệu. |
| **Event schema** | Consumer chỉ cần order status. | Không nhận full address/phone dù broker có encryption. |
| **Object export versions** | File export đã mã hóa có phiên bản cũ. | Bản managed và key/lifecycle theo policy; không lộ version cũ sai quyền. |
| **Backup restore** | Backup có dữ liệu/key cũ. | Restore theo quyền, giữ khả năng decrypt dữ liệu hợp lệ và reconcile deletion. |
| **Crypto-erasure** | DEK giả tách scope, không có bản copy ngoài thiết kế. | Chỉ kết luận trong scope kiểm chứng; không xóa key dùng chung cho dữ liệu cần giữ. |
| **Search blind index** | Các giá trị lặp theo tenant. | Equality search đúng theo contract, không cross-tenant/enumeration; leakage được review. |
| **Schema evolution** | Thêm field mới nhạy cảm vào entity. | Field không tự lọt API/log/export hay bị lưu plaintext trái policy. |
| **Performance under load** | Batch encrypt/decrypt kích thước realistic giả. | Đạt SLO được duyệt, không dùng nonce/key sai để tối ưu tốc độ. |
| **Least privilege** | DB analyst có quyền SELECT ciphertext nhưng không có KMS decrypt. | Không lấy plaintext qua đường được thử; xem xét đường vòng khác. |

**Không chỉ test thành công.** Một cơ chế cryptographic tốt phải **từ chối đúng** khi ciphertext, context, key, quyền, format hoặc kết nối bị sai.

### 27.2. Gherkin tiêu chí nghiệm thu

~~~gherkin
Feature: Sensitivity-aware encryption and controlled decryption

  Scenario: An authorized delivery worker decrypts only needed fields
    Given recipient phone is protected with application-level AEAD
    And the worker is assigned to the shipment in the correct tenant
    And the delivery purpose is approved
    When the delivery service requests the permitted contact field
    Then the service uses an approved key under its own identity
    And the decryption result is used only for the approved operation
    And unrelated purchase history is not loaded or exported

  Scenario: A database reader cannot decrypt a protected field
    Given the database stores an encrypted recipient phone
    And the reporting identity can query that encrypted column
    But the reporting identity has no approved decryption grant
    When the reporting identity tries to obtain the raw phone
    Then the key service denies its decryption operation
    And no raw phone is returned through another approved reporting path

  Scenario: Changing authenticated context invalidates ciphertext
    Given a field is encrypted with tenant and record bound to AAD
    When decryption uses another tenant or field context
    Then authenticated decryption fails
    And no partial plaintext is exposed in response or logs

  Scenario: Key service outage cannot bypass security controls
    Given a confidential field requires an authorized KMS operation
    And KMS becomes temporarily unavailable
    When an export attempts to decrypt the field
    Then the export follows the approved safe fallback
    And no static backup key or unapproved recipient is used

  Scenario: Backup restore respects deletion history
    Given a confidential field was deleted under a valid deletion rule
    And an older encrypted backup contains the field
    When the backup is restored
    Then current deletion decisions are reconciled before exposure
    And the field is not silently restored to active use

  Scenario: New fields cannot silently bypass classification
    Given an entity schema is extended with a sensitive property
    When the application builds an API and partner export
    Then the new property is not shared by default
    And its storage and key handling require a current policy mapping
~~~

Đây là **kịch bản kiểm thử dự kiến**, không phải tuyên bố đã chạy trên dự án thật. Nếu công cụ kiểm thử không quan sát được KMS hoặc storage provider, cần ghi **giới hạn chứng cứ** và dùng phương pháp xác minh thích hợp được cấp quyền.

## 28. Bảo vệ dữ liệu kiểm thử và môi trường phát triển

Kỹ thuật mã hóa dùng đúng ở production nhưng dev/staging có thể vô tình phá toàn bộ ranh giới nếu:

- Sao chép **database production** sang staging chỉ để test màn hình trạng thái.
- Dùng chung **production KMS key/decrypt identity** trong môi trường thử nghiệm.
- Ghi raw value hoặc secret khi debug encryption failure.
- Lưu khóa test trong repository rồi **tái sử dụng ở production**.
- Tạo payload thật để kiểm tra schema export thay vì dùng fixture giả.
- Restore bản dữ liệu đã hết retention vào phòng lab mà không có vòng đời xóa.

### Hướng kiểm thử phù hợp

1. Sử dụng **tập dữ liệu hoàn toàn nhân tạo**, bao gồm Unicode, chuỗi rỗng, bản ghi nhiều tenant và dữ liệu giả có nhãn khác nhau.
2. Dùng **key chỉ dành cho test**, không dùng quyền decrypt production.
3. Test failure bằng cách thay **AAD, nonce, ciphertext, keyRef và tenant** của fixture.
4. Dùng **contract tests** để bắt field mới không được phép trong export/event.
5. Test **backup restore và key rotation** bằng vùng dữ liệu có thể xóa an toàn.
6. Giới hạn snapshot/trace của test runner vì chúng có thể chứa plaintext từ fixture; dù là giả vẫn cần bảo đảm không chuyển secret thực vào kênh.

Không cần copy dữ liệu khách hàng thật để chứng minh **AES-GCM hoặc policy authorization** hoạt động đúng.

## 29. Tình huống xuyên suốt: bảo vệ dữ liệu giao nhận

### 29.1. Bối cảnh

Một nền tảng giao nhận có dữ liệu:

~~~text
order_ref, tenant_ref, customer_ref, delivery_status,
recipient_name, recipient_phone, delivery_address,
province_code, delivery_note, purchase_history,
support_history, api_integration_token, updated_at
~~~

Các thành phần:

- **Order Service:** quản lý đơn và trạng thái.
- **Delivery Service:** cần thông tin giao cho những đơn được phân công.
- **Customer Support:** hỗ trợ case được giao.
- **Analytics:** đếm số đơn theo tỉnh/tháng.
- **Partner API:** gửi dữ liệu tối thiểu cho carrier.
- **Storage:** database có TDE, Redis cache, object export, logs, backup.
- **KMS/Secrets Manager:** giữ khóa và credential tích hợp.

Nhóm kỹ thuật đề xuất: “Bật TDE và HTTPS cho toàn bộ hệ thống, coi như mọi trường đều được bảo vệ, cấp một key decrypt cho tất cả services để dễ vận hành”. Hãy đánh giá vì sao đề xuất này chưa đủ.

### 29.2. Nhận diện rủi ro

1. **Một key cho mọi service** có thể cho analytics hoặc status API đọc raw contact không cần.
2. **TDE không chặn SQL reader** đã có quyền SELECT lấy giá trị plaintext từ DB.
3. **TLS không chặn API tự gửi trường dư** cho carrier hoặc log body sau TLS termination.
4. **Redis có thể giữ full customer object** dù màn hình chỉ cần status.
5. **Integration token không nên được lưu như field thông thường** rồi cho mọi service decrypt.
6. **Analytics có thể tính KPI từ province_code** mà không cần raw delivery_address.
7. **Bản export đã tải** nằm ở bên nhận, không bị xóa khi database mã hóa hay khi thu hồi link.
8. **Backup/restore có thể tái tạo field đã xóa** nếu không reconcile deletion state.
9. **Free-text notes** có thể chứa PII/secret ngoài schema dự kiến, cần phân loại và giảm thu thập.
10. **Phân tách tenant và role** vẫn bắt buộc dù ciphertext đã ràng buộc AAD.

### 29.3. Thiết kế theo từng use case

| Use case | Đầu ra/field cần | Lớp bảo vệ bổ sung |
| --- | --- | --- |
| Khách xem trạng thái đơn. | order_ref, delivery_status, updated_at của đơn được quyền. | TLS, row/tenant authorization; không cấp decrypt contact. |
| Carrier thực hiện giao tại địa chỉ. | Đơn được phân công, thông tin giao cần cho phương thức giao. | App-level AEAD nếu threat model cần; decrypt có quyền theo carrier assignment; secure recipient channel. |
| Support giải quyết ticket. | Trường/contact cần trong đúng case. | Giới hạn role + case, audit decrypt, không mở toàn bộ profile. |
| Analytics theo tỉnh/tháng. | province_code, kỳ, trạng thái/tổng hợp. | Projection/aggregate, nhóm nhỏ, storage ACL; không cần raw address/phone. |
| Hệ thống tích hợp external API. | Secret để xác thực kết nối, không phải tài sản nghiệp vụ được chia sẻ. | Secret manager, chỉ service tích hợp được sử dụng, rotation và audit. |
| Export cho đối tác. | Field contract và hàng đúng assignment, hạn sử dụng. | Encrypt transport/file khi cần, recipient verification, link grant và deletion rule. |

### 29.4. Data flow mục tiêu

~~~mermaid
flowchart TD
    A[("Classified data inventory")] --> P["Purpose-to-field mapping"]
    P --> B["Field projection and access policy"]
    B --> E["AEAD protect Confidential fields"]
    K[("KMS / approved key registry")] --> E
    E --> DB[("Database / encrypted envelope")]
    DB --> S["Trusted delivery service"]
    K --> S
    S --> C{"Authorized tenant/assignment/purpose?"}
    C -- "No" --> X["Deny without plaintext"]
    C -- "Yes" --> M["Minimal decrypted fields"]
    M --> T["TLS + approved recipient"]
    DB --> R["Status and reporting projection"]
    R --> G["Aggregation + policy checks"]
    DB -. "Backup" .-> Z[("Encrypted backups")]
    DB -. "Retention" .-> D["Deletion + restore reconciliation"]
    T --> D
~~~

**Không coi sơ đồ là bảo đảm security tự động.** Thành phần thực tế cần xác minh **DB query, key grants, consent/điều kiện xử lý khi áp dụng, owner, export policy, logging và performance**.

### 29.5. Một tình huống sự cố

Giả sử sau khi deploy, error handler ghi nguyên **recipient_phone plaintext** khi service decrypt thất bại ở bước tiếp theo. **Encryption at rest vẫn đang bật**, nhưng dữ liệu đã vào log. Xử lý nên gồm:

1. Chặn đường ghi raw data, hạn chế truy cập log và bảo vệ bằng chứng cần thiết.
2. Xác định thời gian, phạm vi record, hệ thống lưu và người có quyền đọc log; không copy raw log vào ticket rộng.
3. Đánh giá nghĩa vụ incident và bên liên quan theo quy trình đã được duyệt.
4. Sửa code, thêm regression test bằng marker giả, xử lý log/bản sao theo retention và yêu cầu áp dụng.
5. Rà quyền decrypt: service có cần field này ở đường đang lỗi không? Nếu không, **bỏ quyền hoặc loại field khỏi query**.

**Đổi key đơn thuần không xóa plaintext đã được ghi ra log**. Đây là ví dụ vì sao data minimization, authorization, logging và encryption phải phối hợp.

## 30. Bài tập thực hành: encryption policy cho nền tảng đặt lịch đa tenant

### 30.1. Đề bài

Một nền tảng đặt lịch có các field:

~~~text
appointment_ref, tenant_ref, customer_ref, service_type,
location_code, appointment_time, appointment_status,
customer_name, contact_email, contact_phone,
free_text_note, payment_reference, auth_secret_ref
~~~

Hệ thống gồm API đặt lịch, service gửi nhắc qua email/SMS, dashboard vận hành, đối tác thanh toán, Redis cache, event broker, object storage export, backup và staging. Đội kỹ thuật đề xuất:

- Toàn bộ dữ liệu dùng **một DEK chung giữa mọi tenant**.
- Tắt TLS certificate verification ở staging nhưng staging có thể nhận dữ liệu production.
- Mã hóa phone bằng **AES-GCM với một nonce cố định** để tìm trùng dễ hơn.
- Cache nguyên AppointmentEntity ở Redis vì entry có TTL.
- Bật TDE, sau đó cho DB analyst có quyền KMS decrypt mọi field.
- Cho partner payment nhận nguyên appointment để giảm số contract.
- Lưu plaintext trong audit khi decrypt lỗi để điều tra.
- Hủy key cũ ngay sau rotation, kể cả các bản backup còn retention hợp lệ.

### 30.2. Yêu cầu

1. Tạo ma trận **field × classification × purpose × threat × encryption/control**; nêu lý do và giới hạn của từng lựa chọn.
2. Chỉ rõ **ít nhất tám** lỗi trong đề xuất, phân biệt lỗi mật mã, lỗi quyền và lỗi minimization.
3. Thiết kế **key hierarchy** cho production, tenant, field hoặc nhóm tài sản; giải thích trade-off về số key và khả năng restore.
4. Viết **policy envelope** cho contact_phone: algorithm/version, nonce, ciphertext/tag, keyRef, AAD context và giới hạn quyền.
5. Giải thích vì sao **AES-GCM nonce cố định** không được dùng để hỗ trợ equality search; đề xuất hai hướng tra cứu khác.
6. Thiết kế **hai DTO**: màn hình status và kênh nhắc lịch theo email/SMS, không thu cả hai kênh khi chỉ cần một.
7. Nêu cách phân tách **KMS encrypt/decrypt grants** giữa booking, notification, analytics và payment adapter.
8. Lập sơ đồ data flow giữa API, DB, Redis, broker, external export, log, backup và KMS.
9. Lập kế hoạch **rotate KEK và DEK**; phân biệt rewrap và re-encrypt, đánh giá ảnh hưởng backup.
10. Đề xuất cách xử lý khi một tenant chuyển sang môi trường/khu vực lưu khác mà dữ liệu đã gắn AAD tenant/record.
11. Tạo ít nhất **mười ca kiểm thử** gồm tamper tag, wrong tenant, key denied, TLS verify, policy fail, schema mới, cache/log leak, backup restore và decryption key rotation.
12. Mô tả xử lý khi **key hoặc plaintext trong log** bị lộ; không khẳng định chỉ rotate key là hoàn tất.
13. Xây retention/deletion flow cho **temporary calendar export**, bao gồm key/ciphertext versions, link, cache, bên nhận và backup.
14. Thiết kế một **quality metric dashboard** theo metadata: coverage, encrypt/decrypt denied, KMS errors, unexpected plaintext và policy exceptions, không ghi raw dữ liệu cá nhân.

### 30.3. Hướng giải tham khảo

| Hạng mục | Hướng làm đúng |
| --- | --- |
| **Màn hình status** | Truy vấn vài cột và row scope; không cần decrypt contact. |
| **Nhắc email** | Chỉ đọc địa chỉ email có điều kiện; không mặc định đòi phone. |
| **Nhắc SMS** | Chỉ đọc số điện thoại cần cho kênh được chọn, không lấy email nếu không dùng. |
| **Payment adapter** | Contract theo mục đích thanh toán; không gửi ghi chú hỗ trợ hoặc contact ngoài nhu cầu. |
| **Search** | Dùng mã định danh/đầu ra dẫn xuất hoặc blind index được review; không tái sử dụng nonce. |
| **Key management** | KMS/secret manager; quyền theo service/tenant/purpose; test recovery. |
| **Logs** | Reason code và metadata, không raw key, token, plaintext hoặc full envelope khi không cần. |
| **Retention** | Xóa bản export đã hết purpose theo rule, xem key scope, versions/backup và downstream. |

**Thẩm định bài làm** phải xem liệu phương án thực sự **giảm dữ liệu cần giải mã**, không chỉ chọn thuật toán mạnh và giữ mọi bản sao. Hệ thống đạt encryption audit nhưng vẫn có thể xử lý/chia sẻ quá nhiều dữ liệu cá nhân.

## 31. Các anti-pattern thường gặp

| Sai lầm | Rủi ro | Hướng khắc phục |
| --- | --- | --- |
| “Public không cần TLS”. | Dữ liệu/đường truyền có thể bị sửa hoặc giả mạo endpoint. | Dùng baseline transport security phù hợp và endpoint verification. |
| “Confidential nên dùng mã hóa tự viết”. | Lỗi crypto protocol, nonce, tag hoặc key management. | Dùng primitives/thư viện được phê duyệt và review. |
| Dùng Base64 làm “encryption”. | Nội dung dễ đọc lại. | Phân biệt encoding với confidentiality. |
| Hash trực tiếp số điện thoại rồi gọi ẩn danh. | Dễ đoán hoặc liên kết, có thể còn nhận diện. | Xét entropy, keyed token/index, purpose và quyền. |
| Mã hóa password bằng AES để so sánh đăng nhập. | Có thể khôi phục mật khẩu khi key lộ. | Dùng password hashing chuyên dụng (ví dụ Argon2id khi phù hợp). |
| AES-GCM dùng một nonce cố định. | Có thể phá nghiêm trọng bảo mật. | Nonce duy nhất per key, kiểm soát usage limit. |
| AES-CBC không có xác thực rồi bỏ qua lỗi. | Có thể bị sửa dữ liệu hoặc tấn công vào lỗi giải mã. | Dùng AEAD hoặc scheme được thẩm định có authentication. |
| Hardcode DEK/KEK trong source hoặc CI output. | Key lộ và khó rotation. | KMS/HSM/secret manager, quyền và log tối thiểu. |
| Key cùng một scope cho mọi tenant/field. | Blast radius lớn và khó revoke/xóa hẹp. | Đánh giá phân tách khóa theo threat model. |
| Service analytics có quyền decrypt mọi field. | Lộ PII ngoài purpose dù DB được mã hóa. | Least privilege + projection + purpose/tenant checks. |
| Dùng @JsonIgnore thay cho projection. | Full entity đã được load vào service. | Không load trường không cần từ nguồn. |
| Mã hóa full export rồi gửi đối tác không có quyền. | Encryption không giải quyết over-sharing. | Verified recipient, field/row allowlist và approved purpose. |
| Đặt secret vào SQL log/URL hoặc error trace. | Secret/PII bị nhân bản ngoài kho đã mã hóa. | Không log raw values, có regression tests. |
| TDE được coi là chặn DBA SELECT. | DB có thể giải mã cho reader có quyền. | Thêm policy DB và app-level encryption khi threat phù hợp. |
| TLS termination rồi không bảo vệ đoạn nội bộ. | Dữ liệu plaintext trên network phía sau gateway. | Bảo vệ mọi đoạn trust boundary cần thiết. |
| Tắt certificate verify vì môi trường test. | Mất xác thực endpoint, rủi ro MITM. | Dùng trust store/cert test đúng cách. |
| Key rotation là xóa ngay mọi key cũ. | Dữ liệu hợp lệ/backup không restore được. | Migration, kiểm thử recovery, key lifecycle rõ. |
| Rewrap DEK được coi là xử lý compromise DEK. | DEK đã lộ vẫn có thể giải mã ciphertext cũ. | Re-encrypt/new DEK khi có yêu cầu theo incident. |
| Không kiểm thử AAD sai tenant/field. | Ciphertext có thể bị dùng nhầm context nếu thiết kế yếu. | Bind AAD ổn định và negative tests. |
| Dùng encryption để bỏ qua retention. | Ciphertext và khóa tồn tại quá hạn. | Deletion rule và quản lý bản sao. |
| Xóa KEK dùng chung để xóa một người. | Có thể làm mất dữ liệu của nhiều người khác. | Scope key đúng và đánh giá crypto-erasure kỹ lưỡng. |
| Backup mã hóa nhưng restore ở vùng public. | Plaintext sau giải mã bị lộ. | Quyền restore, key policy và post-restore checks. |
| KMS timeout thì dùng key dự phòng hardcoded. | Tạo backdoor giải mã không kiểm soát. | Fail-safe fallback theo policy, không bypass. |
| Test bằng snapshot production không cần thiết. | Lan truyền dữ liệu thật và key prod sang staging. | Fixture giả, khóa test riêng và data minimization. |
| Dùng ciphertext có nhãn thấp hơn plaintext ngay lập tức. | Vẫn có key/metadata và khả năng giải mã. | Phân loại đầu ra theo rủi ro thực, không tự hạ nhãn. |

## 32. Checklist triển khai encryption theo mức nhạy cảm

1. **Asset/field được kiểm kê chưa?** Có biết nơi dữ liệu xuất hiện ở DB, API, cache, broker, file, log, backup, test và bên nhận?
2. **Purpose đã rõ chưa?** Trường nào không cần thu thập, tải hoặc chia sẻ?
3. **Nhãn đã xác minh chưa?** Không coi unlabeled = Public và không hạ nhãn đầu ra chỉ vì ciphertext.
4. **Threat model cụ thể chưa?** Muốn chặn disk theft, DB reader, service compromise hay gửi sai recipient?
5. **Mọi đường truyền có bảo vệ phù hợp không?** TLS, hostname/cert verification và các đoạn sau gateway?
6. **At-rest controls có thực thi không?** Database, object storage, backup, Redis persistence và replicas?
7. **Có cần field-level encryption không?** Đã chứng minh rủi ro mà TDE + quyền chưa giải quyết?
8. **AEAD được dùng đúng chưa?** Không tự làm crypto; có nonce duy nhất per key, tag và AAD ổn định?
9. **Quản lý key đã được thẩm định chưa?** DEK/KEK, KMS/HSM, key ownership, backup, grant và rotation?
10. **Key scope phù hợp tác động chưa?** Có tách production/test, tenant và purpose khi cần?
11. **Có giới hạn decrypt permission không?** Không cấp mọi role/service quyền giải mã mọi field?
12. **Có chống cross-tenant và IDOR không?** Kiểm tra object/field/recipient trước decrypt hoặc export?
13. **Plaintext chỉ xuất hiện lúc cần chưa?** Không đưa vào debug, exception, cache hoặc event rộng?
14. **Có dữ liệu không nên mã hóa mà nên loại bỏ không?** Tối thiểu hóa trước khi encrypt.
15. **Search/index đã được thiết kế an toàn chưa?** Không dùng AES-GCM nonce cố định hay hash không key với dữ liệu dễ đoán?
16. **Ciphertext có format/version không?** Biết keyRef, nonce, tag, AAD contract để migration?
17. **Có test tampering và wrong key/AAD chưa?** Không chỉ test round-trip thành công?
18. **KMS outage có safe fallback không?** Không có key hardcode hoặc fail-open quyền?
19. **KMS audit có tối thiểu không?** Đủ nhận diện lạm dụng, không ghi key/PII?
20. **Rotation và restore được thử chưa?** Không mất khả năng giải mã dữ liệu hợp lệ sau rewrap/re-encrypt?
21. **Crypto-erasure có đủ điều kiện không?** Scope key, bản sao, plaintext và backup đều được đánh giá?
22. **Có retention/deletion rule không?** Ciphertext, key material, audit và bản xuất không giữ vô hạn?
23. **Có ngăn resurrection sau restore không?** Ledger và current policy được reconcile?
24. **DLP/sharing policy có thực thi không?** Encryption không thay field/row/purpose grant cho đối tác?
25. **Có kiểm thử schema và recipient change không?** Field mới không tự xuất plaintext hoặc cấp decrypt?
26. **Có owner và review triggers không?** Thay key scope, dữ liệu, region, partner hoặc service đều được xem lại?

## 33. Tổng kết

**Encryption theo mức nhạy cảm** là bài toán **bảo vệ đúng ranh giới và đúng quyền giải mã**, không đơn thuần là chọn một thuật toán có con số bit lớn. Một thiết kế có trách nhiệm cần bắt đầu từ **mục đích, asset/field classification, tác động khi lộ dữ liệu và threat model**, sau đó phân lớp **TLS, storage/TDE, application-level AEAD, KMS/envelope encryption và key lifecycle** theo các nhu cầu đã xác định.

Dữ liệu nhạy cảm nhất không nhất thiết phải được mã hóa nhiều lần ở mọi nơi; trong nhiều trường hợp, lựa chọn bảo vệ tốt hơn là **không thu thập trường đó, không load raw record, không cấp decrypt permission hoặc không chia sẻ cho bên nhận không cần**. Khi thực sự cần dùng plaintext, phải có **quyền theo actor/tenant/object/field/purpose**, giới hạn nơi giải mã, ngăn log và cache không cần, và kiểm thử các lỗi mật mã lẫn lỗi phân quyền.

Kết hợp mã hóa với **phân loại, masking, data minimization, default deny sharing, retention/deletion, bảo vệ backup và dữ liệu kiểm thử** giúp kiểm soát dữ liệu xuyên suốt vòng đời. Điều cần được chứng minh cuối cùng không chỉ là **“encryption enabled”**, mà là **đúng dữ liệu được bảo vệ, đúng người có thể giải mã, không có bản sao plaintext ngoài mục đích và có quy trình thực tế khi quyền, khóa hoặc vòng đời thay đổi**.
