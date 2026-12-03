# Tokenization và pseudonymization

Một nền tảng SaaS lưu thông tin khách hàng để quản lý thanh toán, phân tích tần suất mua hàng và hỗ trợ người dùng. Ứng dụng cần lưu tên, email, mã khách hàng, phương thức thanh toán và lịch sử giao dịch. Nhóm phân tích chỉ cần nhận biết những giao dịch nào thuộc cùng một khách hàng; họ không cần email hay số thẻ. Nhóm hỗ trợ có thể cần xem địa chỉ liên hệ của một khách hàng cụ thể sau khi được phân quyền. Nếu toàn bộ database, sự kiện queue và bản export đều chứa dữ liệu gốc, chỉ một dashboard bị chia sẻ nhầm hoặc một credential analytics bị lộ cũng có thể làm lộ dữ liệu nhận dạng.

Hai kỹ thuật thường được xem xét là **tokenization** (thay giá trị nhạy cảm bằng token đại diện) và **pseudonymization** (xử lý để dữ liệu không còn trực tiếp gắn với một cá nhân cụ thể nếu không có thông tin bổ sung được kiểm soát riêng). Chúng giúp **giảm nơi dữ liệu nhận dạng xuất hiện** và hạn chế người hay hệ thống có thể liên kết bản ghi với danh tính thật. Tuy nhiên, chúng **không tự biến dữ liệu thành vô hại**, không mặc nhiên làm dữ liệu ẩn danh và không thay thế phân quyền, mã hóa, quản lý khóa hoặc chính sách lưu giữ.

Ví dụ: thay email của khách hàng bằng mã ngẫu nhiên customer_tok_Q3... trong các sự kiện analytics có thể giảm lộ email. Nhưng nếu một nhân viên có thể gọi API detokenize(customer_tok_Q3...) để lấy email mà không cần quyền, token chỉ trở thành một đường truy cập gián tiếp tới dữ liệu gốc. Nếu mã đại diện cố định được gửi tới nhiều nhà cung cấp, các bên có thể liên kết hoạt động của cùng người dùng qua nhiều bộ dữ liệu dù không biết tên thật.

Bài **“Tokenization và pseudonymization”** thuộc chương **Data protection**, trong mô-đun **Secure Design Principles**. Trọng tâm không phải chỉ là gọi hàm sinh token, mà là **thiết kế ranh giới tin cậy, phạm vi liên kết, quyền tái nhận dạng, bảo vệ kho ánh xạ và kiểm thử đường lộ dữ liệu**. Nội dung liên hệ với đặc quyền tối thiểu, mặc định an toàn, phòng vệ chiều sâu, fail secure, giảm attack surface và đánh giá quyết định kiến trúc trước khi triển khai.

Sau bài này, người học có thể phân biệt tokenization, pseudonymization, anonymization, masking, hashing và encryption; thiết kế token vault/broker và định danh giả có khóa theo mục đích; phân tích rủi ro tái nhận dạng qua liên kết dữ liệu; bảo vệ các luồng API, event, log, warehouse và bên thứ ba; đồng thời xây dựng bộ kiểm thử, checklist và ADR cho một hệ thống thực tế.

## 1. Bắt đầu từ mục tiêu: giảm dữ liệu nhận dạng ở nơi không cần thiết

Mục tiêu của bảo vệ dữ liệu không chỉ là tránh đọc trộm khi truyền hoặc lưu. Một câu hỏi thiết kế quan trọng hơn là: **thành phần này có cần biết dữ liệu nhận dạng gốc để làm công việc của nó không?**

Ví dụ cùng một đơn hàng:

| Thành phần | Nhu cầu thực tế | Dữ liệu có thể trao |
|---|---|---|
| Checkout | Thực hiện giao dịch thanh toán. | Token phương thức thanh toán hoặc thao tác qua nhà cung cấp được phép. |
| Order database | Nối đơn hàng với hồ sơ nội bộ. | Customer reference có phạm vi, không cần lưu số thẻ gốc. |
| Fraud service | Phát hiện quy luật bất thường. | Pseudonym ổn định trong phạm vi được duyệt cùng thuộc tính cần thiết. |
| Product analytics | Đếm khách quay lại. | Pseudonym theo mục đích analytics; không cần email đầy đủ. |
| Customer support | Liên hệ khách hàng khi có ticket. | Dữ liệu liên hệ qua một luồng có phân quyền, không expose rộng. |
| Notification worker | Gửi thông báo. | Reference đến người nhận và quyền gọi notification broker. |
| External vendor | Xử lý một báo cáo cụ thể. | Chỉ các trường thuộc hợp đồng dữ liệu với vendor. |
| SRE/log aggregation | Điều tra lỗi. | Request ID, mã lỗi, opaque reference; không cần số thẻ hay token giải mã. |

**Data minimization** là điểm xuất phát. Chỉ token hóa dữ liệu sau khi đã hỏi có thực sự cần thu thập hoặc lưu dữ liệu đó không. Không lưu dữ liệu nhạy cảm luôn có thể giảm rủi ro hơn việc thu thập rồi tìm cách che nó.

### 1.1. Hai câu hỏi thiết kế riêng biệt

1. **Giá trị gốc được lưu ở đâu, ai cần xem lại?**
2. **Những thành phần khác cần giữ mối quan hệ nào giữa các bản ghi?**

Tokenization thường tập trung vào việc thay dữ liệu bằng một đại diện và quản lý đường tham chiếu/quy đổi. Pseudonymization tập trung vào khả năng giảm liên kết trực tiếp với cá nhân và kiểm soát **thông tin bổ sung** cần thiết để nhận diện lại. Hai khái niệm có thể chồng lấp: một hệ thống dùng token ngẫu nhiên và kho ánh xạ được cách ly có thể là **một cách thực hiện pseudonymization**.

### 1.2. Không tuyên bố “an toàn” chỉ vì field không còn tên/email

Một dataset chỉ chứa pseudonym, lịch sử di chuyển, thời gian giao dịch và các mẫu hành vi hiếm có thể vẫn đủ để **suy ra người cụ thể** bằng cách liên kết với nguồn bên ngoài. Rủi ro phụ thuộc vào dữ liệu còn lại, phạm vi liên kết, khả năng của người nhận và quyền truy cập thông tin bổ sung.

## 2. Tokenization là gì?

**Tokenization** thay một giá trị có ý nghĩa nhạy cảm bằng **token đại diện** mà thành phần thông thường có thể dùng để tham chiếu hoặc giao tiếp mà không cần giữ giá trị gốc. Quan hệ giữa token và dữ liệu gốc có thể nằm trong một **token vault**, trong hệ thống của nhà cung cấp, hoặc được xác lập bằng một cơ chế kỹ thuật chuyên dụng.

Ví dụ minh họa:

~~~text
Original customer email:    linh.nguyen@example.test
Token trong order system:   cust_tok_4Qj9wYv2s7Rk...
Vault mapping:              cust_tok_4Qj9... -> email gốc

Order API:  dùng cust_tok_4Qj9... để gắn đơn hàng với customer
Analytics:  dùng token/ID được cấp riêng cho mục đích thống kê
Support:    yêu cầu xem email qua broker có kiểm tra quyền
~~~

Token không nên bộc lộ giá trị gốc qua phép tính dễ đoán. Trong mô hình **random vault tokenization**, token thường là một chuỗi được sinh bằng bộ tạo số ngẫu nhiên mật mã với không gian đủ lớn, được kiểm tra không trùng và gắn đúng scope. Có những hệ thống tokenization khác nhau, nhưng **không có một thuật toán tokenization chung mang bảo đảm giống nhau cho mọi sản phẩm**.

### 2.1. Reversible và non-reversible theo hợp đồng

- **Reversible/vault-based:** bên được phép có thể gọi detokenization để lấy giá trị gốc, thông qua kho ánh xạ hoặc nhà cung cấp. Việc hoàn nguyên phải là một quyền đặc biệt.
- **Irreversible từ góc nhìn ứng dụng:** hệ thống tiêu thụ chỉ có token và không có đường lấy giá trị gốc qua API của nó. Tuy vậy, có thể vẫn có ánh xạ ở hệ thống khác.
- **Một chiều không có bảng ánh xạ:** giá trị đại diện được tính bằng biến đổi có khóa, ví dụ HMAC. Thường thích hợp cho pseudonym ổn định, nhưng không phải mặc nhiên là một sản phẩm token vault.

Thuật ngữ “tokenization không thể đảo ngược” đôi khi được nhà cung cấp dùng theo nghĩa sản phẩm riêng. Khi review phải hỏi **ai có thể khôi phục hoặc suy ra dữ liệu bằng bất kỳ cách nào**, không chỉ dựa vào nhãn marketing.

### 2.2. Token không phải mật khẩu và không luôn là bí mật

Một opaque customer token chỉ dùng như tham chiếu có thể không tự cấp quyền. Nhưng một **payment token, reset token hoặc presigned URL** có thể là *bearer capability*: ai sở hữu nó có thể thực hiện một số thao tác. Không thể kết luận token bị lộ là vô hại chỉ vì chuỗi token không chứa số thẻ hoặc email.

## 3. Pseudonymization là gì?

**Pseudonymization** là xử lý dữ liệu cá nhân sao cho dữ liệu sau xử lý **không thể được quy cho một người cụ thể nếu không dùng thông tin bổ sung**, với yêu cầu thông tin bổ sung được giữ riêng và có biện pháp kỹ thuật/tổ chức thích hợp để ngăn gắn lại khi không được phép. Đây là cách diễn giải thực hành thường được sử dụng trong các khung bảo vệ dữ liệu; yêu cầu pháp lý cụ thể cần đánh giá theo quy định áp dụng.

Ví dụ dataset analytics:

~~~text
Raw:
  user_email, order_id, total, date
  linh.nguyen@example.test, ord-11, 350000, 2026-11-10
  linh.nguyen@example.test, ord-12, 120000, 2026-11-15

Pseudonymized for one analytics purpose:
  customer_pseudonym, order_id, total, date
  ps_8eh4..., ord-11, 350000, 2026-11-10
  ps_8eh4..., ord-12, 120000, 2026-11-15

Additional information kept separately:
  key/mapping allowing authorized re-identification, nếu tồn tại
~~~

Analytics có thể xác định hai đơn thuộc cùng một khách hàng **trong phạm vi đã cho phép**, không cần nhận email. Tuy nhiên, nếu pseudonym ổn định qua nhiều nguồn hoặc dataset còn những thuộc tính nhận dạng khác, việc tái nhận diện vẫn có thể khả thi.

### 3.1. Pseudonymization là thuộc tính của cả hệ thống

Một cột được đổi tên userHash không đủ. Phải xem:

- Ai đang giữ khóa, salt bí mật hoặc bảng ánh xạ?
- Có trường nào khác còn trực tiếp nhận dạng không?
- Có thể nối nhiều dataset lại để đoán người đó không?
- Người nhận biết những thông tin bên ngoài nào?
- Có log, backup, event hay đường API nào trả lại dữ liệu gốc?
- Quyền truy cập của analytics, support và operator có thực sự tách biệt?

Một bản ghi là pseudonymized đối với một consumer chỉ khi các điều kiện liên kết/nhận dạng được kiểm soát theo mô hình đã xét.

### 3.2. Pseudonymized data thường vẫn cần bảo vệ như dữ liệu cá nhân

Không nên mặc định nó đã thành **anonymous data**. Việc còn khả năng tái nhận dạng qua thông tin bổ sung hoặc liên kết dữ liệu đồng nghĩa nhiều nghĩa vụ riêng tư và bảo mật vẫn có thể áp dụng. Không chuyển dữ liệu giả danh rộng rãi hoặc giữ vĩnh viễn chỉ vì đã đổi identifier.

## 4. Phân biệt các kỹ thuật thường bị nhầm

| Kỹ thuật | Mục tiêu chính | Khả năng khôi phục/liên kết | Sai lầm phổ biến |
|---|---|---|---|
| **Tokenization** | Thay giá trị bằng đại diện, giảm nơi giữ dữ liệu gốc. | Có thể qua vault/broker; tùy hợp đồng. | Coi mọi token không nhạy cảm. |
| **Pseudonymization** | Giảm liên kết trực tiếp với cá nhân, kiểm soát thông tin bổ sung. | Có thể tái nhận dạng hoặc suy ra trong một số điều kiện. | Gọi dữ liệu giả danh là ẩn danh. |
| **Encryption** | Bảo vệ tính bí mật bằng khóa và thuật toán thích hợp. | Có khóa thích hợp thì giải mã được. | Coi ciphertext tự loại bỏ rủi ro nhận dạng. |
| **Hashing** | Tạo digest theo hàm băm; nhiều mục đích khác nhau. | Không có phép giải mã trực tiếp, nhưng có thể đoán input miền nhỏ. | Hash email/phone không khóa rồi tuyên bố anonymous. |
| **Keyed HMAC** | Xác thực/toàn vẹn hoặc tạo giá trị có khóa khó đoán nếu không có khóa. | Pseudonym ổn định theo input/key; khó tính từ điển khi key được bảo vệ. | Dùng chung key và scope cho mọi dataset. |
| **Masking/redaction** | Che hoặc loại bỏ trường khi trình bày/chia sẻ. | Tùy mức che và nguồn còn lại. | Chỉ che ở frontend nhưng response còn raw value. |
| **Truncation/generalization** | Giảm độ chính xác dữ liệu. | Có thể vẫn nhận dạng qua tổ hợp thuộc tính. | Giữ quá nhiều quasi-identifiers. |
| **Anonymization** | Loại bỏ khả năng nhận dạng đạt mức phù hợp với tiêu chí/rủi ro áp dụng. | Phải được đánh giá theo bối cảnh, không chỉ bỏ tên. | Gắn nhãn anonymous sau một phép thay chuỗi. |

### 4.1. Ví dụ: hash email không tự là ẩn danh

Email đến từ một không gian có thể đoán hoặc thu thập. Nếu lưu SHA-256 của email chuẩn hóa mà không có bí mật, attacker có thể hash danh sách email đã biết rồi so sánh. **Digest dài 256 bit không đồng nghĩa dữ liệu gốc có entropy 256 bit**.

### 4.2. Mã hóa và tokenization có thể dùng cùng nhau

Token vault có thể lưu dữ liệu gốc dưới dạng encrypted-at-rest, còn token nằm ở database ứng dụng. Encryption bảo vệ giá trị trong vault; tokenization giảm mức phát tán giá trị gốc. Hai lớp có **mục tiêu và ranh giới khác nhau**, nên cần kiểm thử riêng.

### 4.3. Format-preserving không phải bằng chứng an toàn

Một token có cùng độ dài/định dạng với số thẻ hoặc số điện thoại có thể giúp tương thích hệ thống cũ, nhưng cũng có thể gây nhầm token với dữ liệu thật, làm lộ đặc điểm input hoặc tạo yêu cầu kiểm soát phức tạp. Format-preserving encryption là một lớp kỹ thuật mật mã riêng; **không mặc định đồng nhất FPE với mọi tokenization**. Đánh giá theo hệ thống cung cấp và yêu cầu nghiệp vụ cụ thể.

## 5. Threat model: ai cần bị ngăn xem và liên kết dữ liệu?

Việc chọn công nghệ phụ thuộc vào đối thủ và tài sản cần bảo vệ, không chỉ danh sách thuật toán.

| Kịch bản đe dọa | Mục tiêu attacker | Điều cần bảo vệ |
|---|---|---|
| **DB ứng dụng bị đọc trái quyền** | Lấy email/phone/payment value từ hàng triệu hàng. | Giảm raw values trong DB; tách mapping/key. |
| **Analyst truy cập quá rộng** | Nhận dạng người từ dataset thống kê. | Pseudonym theo purpose, tối thiểu hóa quasi-identifiers. |
| **Consumer event/queue bị chiếm** | Đọc PII trong topic hoặc DLQ. | Event schema tối thiểu; token thay dữ liệu gốc. |
| **Token vault credential bị lộ** | Detokenize hàng loạt token. | IAM, rate limit, per-resource authz, dual control nếu cần. |
| **App service bị chiếm** | Dùng khả năng detokenize bằng quyền service. | Scope và mục đích giới hạn; audit, network policy, blast radius. |
| **Vendor nhận dữ liệu sai hợp đồng** | Liên kết dữ liệu hoặc nhận dạng khách hàng. | Pseudonym riêng vendor và hợp đồng xử lý/retention. |
| **External dataset linkage** | Suy ra ai là ps_123 từ lịch sử giao dịch. | Giảm các trường hiếm, tính liên kết và mức chi tiết. |
| **Operator/quyền control plane** | Thay mapping, cấp quyền key hoặc export vault. | Separation of duties, IAM và audit độc lập. |
| **Backup/telemetry bị lộ** | Đọc raw values còn trong bản sao. | Bao phủ pipeline, logs, backups, retention. |

### 5.1. Bảo vệ thông tin gốc khác bảo vệ quyền hoàn nguyên

- **Raw data protection:** hạn chế nơi có email/số thẻ/định danh thật.
- **Re-identification protection:** hạn chế đường từ token/pseudonym về người cụ thể.
- **Linkage protection:** hạn chế nối nhiều hoạt động/dataset thành một hồ sơ.
- **Capability protection:** ngăn token đại diện bị dùng trực tiếp như quyền thao tác nếu nhà cung cấp coi token là bearer credential.

Đánh giá cả bốn, vì có trường hợp dữ liệu gốc không lộ nhưng **hồ sơ hành vi riêng tư** vẫn được ghép nối trái mục đích.

## 6. Chọn ranh giới: dữ liệu gốc được nhìn thấy ở đâu?

Một pipeline tối thiểu cần lập bản đồ **data lineage** từ lúc tiếp nhận đến khi xóa.

~~~mermaid
flowchart LR
    C["Client / import source"]
    IN["Ingress: authn + validation"]
    TOK["Tokenization service / broker"]
    V[("Restricted token vault")]
    APP[("App DB: scoped token references")]
    EVT["Events / worker"]
    ANA[("Analytics: purpose-scoped pseudonyms")]
    SUP["Authorized support workflow"]
    K["KMS / key policy"]
    C -->|"Raw sensitive input"| IN
    IN -->|"Validated raw field"| TOK
    TOK -->|"Protected mapping / encrypted value"| V
    TOK -->|"Token only"| APP
    APP -->|"Minimal event reference"| EVT
    APP -->|"Approved transformed fields"| ANA
    SUP -->|"Authorized detokenize request"| TOK
    TOK -->|"Policy-checked lookup"| V
    TOK --> K
~~~

**Lưu ý:** ingress, tokenization service và support path vẫn có lúc nhìn thấy plaintext. Nếu raw input qua CDN, API gateway, tracing hoặc error handler, dữ liệu có thể xuất hiện ở các điểm đó trước khi được token hóa. Một sơ đồ architecture tốt phải ghi **điểm plaintext**, không chỉ vị trí database.

### 6.1. Boundary record cho từng lần chuyển dữ liệu

Ví dụ đường API → tokenization service:

~~~text
Source principal:    customer-api-prod
Destination:         tokenization-broker-prod
Input classification: customer contact PII, raw email
Purpose:             issue token for contact_reference
Transport:           authenticated TLS / workload identity
AuthZ:               action contact.tokenize for tenant A
Allowed output:      scoped token, not raw value to other consumers
Vault/KMS access:    tokenization broker only, not all app services
Failures:            no fallback to storing raw email in app DB
Audit:               actor/service, tenant, purpose, token ref, outcome
Retention:           vault policy, not infinite by default
Tests:               cross-tenant, denied service, log sentinel, outages
~~~

Nên lập record tương tự cho đường broker → analytics, broker → support, vault → backup và export → vendor. **Biết đích nhận dữ liệu** quan trọng ngang việc bảo vệ dữ liệu khi đang lưu.

## 7. Kiến trúc token vault: thành phần và trách nhiệm

**Token vault** là nơi lưu quan hệ token ↔ giá trị gốc hoặc tham chiếu tới giá trị gốc, trong mô hình tokenization có khả năng hoàn nguyên.

### 7.1. Các thành phần có thể có

1. **Ingress/token issuer:** nhận input đã kiểm tra, áp dụng normalization/validation, quyết định token scope.
2. **Token generator:** sinh token bằng CSPRNG đủ entropy, kiểm tra uniqueness trong phạm vi thiết kế.
3. **Vault storage:** lưu mapping và metadata owner, purpose, tenant, version, timestamps, lifecycle.
4. **Encryption/KMS:** bảo vệ giá trị gốc và key; cấp quyền Decrypt/Sign đúng thành phần.
5. **Policy enforcement:** xác minh principal, action, resource, purpose, tenant và authorization obligations.
6. **Detokenization API:** trả raw value chỉ cho caller được phép, với giới hạn và audit.
7. **Rotation/revocation:** đổi key, vô hiệu token, cập nhật mapping, quản lý retention.
8. **Audit/anomaly detection:** theo dõi việc token được tạo, dùng, detokenize, export hoặc xóa bất thường.
9. **Backup/recovery:** bản sao của vault cũng có phân quyền và vòng đời thích hợp.

Không bắt buộc dùng một microservice chuyên dụng nếu nhu cầu nhỏ. Nhưng **ranh giới quyền phải có thật**: nếu toàn bộ ứng dụng chia sẻ credential đọc vault hoặc raw database, việc đặt tên module TokenVault không tự giới hạn hậu quả khi process bị chiếm.

### 7.2. Các quyền nên tách

| Principal | Năng lực có thể cần | Năng lực không nên mặc nhiên có |
|---|---|---|
| Order API | Tạo token hoặc kiểm tra reference đúng tenant. | Detokenize mọi contact/payment value. |
| Analytics worker | Nhận purpose-scoped pseudonym. | Gọi raw contact lookup hoặc export mapping. |
| Support broker | Detokenize field cụ thể sau policy. | Full-vault batch export không kiểm soát. |
| Vault service | Ghi/đọc mapping theo policy nội bộ. | Thay IAM/control-plane trust roots. |
| KMS client | Encrypt/Decrypt/MAC đúng key và purpose. | Quản trị mọi key hoặc thay policy. |
| Auditor | Đọc audit metadata đúng phạm vi. | Đọc raw secret hoặc xóa audit. |
| Backup service | Sao lưu/khôi phục theo quy trình. | Thường xuyên đọc plaintext toàn hệ thống. |

### 7.3. Một kho ánh xạ trung tâm cũng là mục tiêu giá trị cao

Token vault tập trung khả năng khôi phục dữ liệu, có thể tạo **blast radius lớn khi bị chiếm**. Vì vậy cần data-at-rest encryption, workload identity, network isolation, rate limits, access review, immutable/audited configuration, backup protection và kiểm thử khả năng xâm nhập gián tiếp qua API.

## 8. Sinh token: ngẫu nhiên, ổn định hay theo phạm vi?

Có nhiều thiết kế token tùy nhu cầu liên kết giữa bản ghi.

### 8.1. Random token per issued reference

Mỗi lần cấp có thể tạo một token ngẫu nhiên khác nhau. Đặc tính:

- Ít bộc lộ quan hệ bằng phép so sánh token nếu không tái sử dụng.
- Có thể tăng số mapping; cần xử lý idempotency khi request gửi lại.
- Nếu cùng giá trị cần được gom nhóm, phải có cơ chế liên kết trong vault hoặc trong workflow được phép.
- Token phải có đủ entropy và kiểm tra collision qua unique constraint.
- Không lấy token bằng counter dễ đoán nếu token có giá trị như capability.

### 8.2. Stable token per value and scope

Có thể muốn cùng email trong **một tenant và một purpose** trả cùng token để join dữ liệu. Khi đó mapping nên ràng buộc scope, canonicalization và policy; không tự dùng chung token toàn nền tảng.

Ví dụ:

~~~text
Raw identity:       linh.nguyen@example.test
Tenant A + orders:  tok_ord_A_...
Tenant A + fraud:   tok_frd_A_...
Tenant B + orders:  tok_ord_B_...

Các token khác nhau hạn chế việc join dữ liệu giữa các purpose/tenant.
Không suy ra rằng mọi định danh khác nhau đều làm mọi thuộc tính khác
trở nên không liên kết được: timestamps và hành vi vẫn có thể lộ quan hệ.
~~~

### 8.3. Deterministic tokenization cần phân tích frequency leakage

Nếu cùng input tạo cùng token, người có dataset có thể thấy tần suất, thứ tự và quan hệ lặp. Đối với trường miền nhỏ (giới tính, mã vùng, mã trạng thái, ZIP hẹp), frequency có thể tiết lộ thông tin ngay khi không có key. **Đừng dùng deterministic token cho mọi field chỉ vì dễ join.**

### 8.4. Cần tránh collision và ambiguity

Một token phải phân biệt được token type, tenant hoặc namespace trong mô hình xử lý. Nếu token được dùng như foreign key, uniqueness/integrity phải được bảo đảm trong storage. Không để một token ở tenant A vô tình resolve sang giá trị của B do lookup thiếu scope.

## 9. Thiết kế API tokenize/detokenize có hợp đồng rõ

Các operation cần phân biệt **phát token**, **kiểm tra trạng thái token**, **hoàn nguyên**, **thu hồi** và **xóa**. Một API getRawValue(token) quá tổng quát với service account mạnh là đường cấp quyền rộng.

### 9.1. Operation-level contract

| Operation | Principal được phép | Input đáng tin cần có | Output/side effect |
|---|---|---|---|
| tokenizeContact | Ingest/CRM service được duyệt. | Verified tenant, field type, purpose, validated raw value. | Scoped contact token; lưu mapping. |
| resolvePaymentToken | Payment connector được phép. | Payment operation hợp lệ, account/merchant, policy. | Thực hiện payment operation hoặc trả giá trị theo contract nhà cung cấp. |
| detokenizeContact | Support workflow được phê duyệt. | Actor, tenant, ticket, resource ownership, purpose, field. | Raw value đúng một trường, có audit. |
| issueAnalyticsPseudonym | Analytics transformation service. | Approved dataset/purpose, stable source identity. | Purpose-scoped pseudonym không trả raw contact. |
| revokeToken | Owner/policy admin có quyền phù hợp. | Token, tenant, reason và lifecycle state. | Vô hiệu token theo semantics đã ghi. |
| deleteMapping | Data lifecycle process được phép. | Record ownership, retention/hold checks. | Xử lý mapping và bản sao theo chính sách. |

### 9.2. Kiểu dữ liệu minh họa

~~~typescript
type VerifiedWorkload = Readonly<{
  workloadId: string;
  environment: "prod" | "staging";
  trustDomain: string;
}>;

type TokenizeContactInput = Readonly<{
  tenantId: string;
  customerId: string;
  purpose: "contact-storage";
  rawEmail: string;
}>;

type IssuedContactToken = Readonly<{
  token: string;
  tenantId: string;
  purpose: "contact-storage";
  version: number;
}>;

async function tokenizeContact(
  caller: VerifiedWorkload,
  input: TokenizeContactInput
): Promise<IssuedContactToken> {
  // Pseudocode: caller phải được xây từ mTLS/platform identity.
  // validate tenant/customer ownership, caller permission và purpose.
  return tokenBroker.issueForVerifiedContact(caller, input);
}
~~~

Chữ ký TypeScript **không tự kiểm chứng caller hoặc input**. Production phải bảo vệ nguồn VerifiedWorkload, xác minh tenant/customer theo store có thẩm quyền, lọc field và chống abuse. Một type tên Verified không phải bằng chứng nếu caller có thể tự cast object.

### 9.3. Thiết kế lỗi có nghĩa rõ

- INVALID_INPUT: field/email không đúng hợp đồng.
- DENIED: caller không có quyền tạo/hoàn nguyên token.
- TOKEN_NOT_FOUND_OR_NOT_ACCESSIBLE: không lộ thông tin tồn tại nếu chính sách yêu cầu.
- WRONG_PURPOSE/WRONG_TENANT: không dùng token ngoài phạm vi.
- REVOKED/EXPIRED: token không còn hợp lệ theo lifecycle.
- CONFLICT: dữ liệu/mapping thay đổi hoặc race.
- DEPENDENCY_UNAVAILABLE: vault/KMS/policy lỗi; không lưu raw field ở fallback.

## 10. Sinh random token an toàn: ví dụ có giới hạn

Với token là **opaque reference**, một thiết kế đơn giản dùng CSPRNG của runtime và kho mapping với uniqueness. Chọn số byte đủ lớn theo quy mô/lifetime/threat model; ví dụ 24 byte ngẫu nhiên (192 bit) là một khoảng không gian rất lớn khi được tạo đúng.

~~~typescript
import { randomBytes } from "node:crypto";

function newOpaqueToken(): string {
  // Dùng RNG mật mã được runtime cung cấp.
  const random = randomBytes(24).toString("base64url");
  return "ct1_" + random;
}

async function issueUniqueToken(mapping: TokenMapping) {
  for (let attempt = 0; attempt < 3; attempt++) {
    const token = newOpaqueToken();
    try {
      // DB unique constraint là chốt kiểm tra collision.
      await vault.insertUniqueToken(token, mapping);
      return token;
    } catch (error) {
      if (!isUniqueTokenCollision(error)) throw error;
    }
  }
  throw new Error("TOKEN_ISSUANCE_UNAVAILABLE");
}
~~~

**Mã minh họa:** cần giới hạn đúng cấu trúc token, xác định token version/namespace, mã hóa mapping ở nơi lưu, xác minh policy trước issue và tránh log mapping raw. Retry collision minh họa không thay transaction/idempotency nghiệp vụ. Không sử dụng Math.random(), timestamp hay sequence đơn thuần nếu token cần chống đoán.

### 10.1. Token reference hay bearer capability?

Nếu biết token **chỉ cho phép tìm một bản ghi sau authorization**, token là reference; việc token không đoán được là defense-in-depth. Nếu biết token **đủ để thao tác/tải**, đó là capability; cần xem audience, action, TTL, giới hạn truyền tiếp và thu hồi. Cả hai không nên được log đại trà khi có khả năng liên kết tới dữ liệu nhạy cảm.

### 10.2. Không dùng token như nguồn quyết định tenant

Một prefix dạng tok_tenantA_ có thể hữu ích cho định tuyến nhưng không tự chứng minh caller thuộc tenant A. Nguồn tenant phải từ verified identity và resource metadata. Vault lookup phải gắn token với tenant từ mapping có thẩm quyền, không tin prefix do client tự gửi.

## 11. Pseudonym ổn định bằng keyed HMAC: nguyên tắc thiết kế

Khi hệ thống phân tích cần giữ quan hệ “các bản ghi thuộc cùng chủ thể” trong một phạm vi, có thể dùng **HMAC với secret key được bảo vệ**, kết hợp domain separation.

Ví dụ:

~~~text
pseudonym = Encode(
  HMAC-SHA-256(
    purpose-specific-secret,
    canonical(identity_namespace, stable_subject_id, tenant, purpose)
  )
)

Trong cùng key + scope, cùng identity -> cùng pseudonym.
Khác key/scope -> thường cho pseudonym khác.
Không thể suy ra "anonymous" chỉ vì không có email hoặc userId.
~~~

Cần phân biệt: một HMAC đã tạo không tự cho phép *giải mã* để lấy identity. Nếu tổ chức giữ bảng subject ↔ pseudonym hoặc nguồn user ID để thử tính lại dưới key, vẫn có khả năng liên kết/nhận dạng. **Pseudonymization vẫn cần quản lý key, nguồn bổ sung và mức độ liên kết**.

### 11.1. Domain separation và key separation

Không dùng một key và input string cho mọi tenant, mục đích và môi trường. Nên có **key/policy theo purpose**, hoặc cơ chế derivation chuẩn được quản lý bởi key service, với input được mã hóa không mơ hồ. Một key production không được mặc nhiên dùng ở staging.

### 11.2. Chọn identifier nguồn

Nếu dùng email làm nguồn HMAC, normalization sai hoặc email thay đổi có thể tạo pseudonym mới; email còn có rủi ro bị tái sử dụng. Khi có **stable internal subject ID** đáng tin, việc dùng nó theo namespace có thể bền hơn cho một purpose cụ thể. Không dùng source ID đến từ client tự khai làm identity duy nhất.

### 11.3. Canonicalization là một phần của security contract

Ví dụ email có thể khác chữ hoa/thường hoặc cách hiển thị; không nên tự suy rằng mọi địa chỉ email có thể lower-case toàn bộ một cách đúng với mọi hệ thống. Hãy chuẩn hóa theo chính sách định danh của sản phẩm và nơi phát hành, kiểm thử input Unicode/whitespace/format và **không gộp hai người khác nhau thành một danh tính**.

## 12. Ví dụ HMAC có scope và encoding không nhập nhằng

Đoạn sau minh họa cách tách phạm vi tenant/purpose và input danh tính bằng length-prefix, thay vì ghép chuỗi tùy tiện:

~~~typescript
import { createHmac } from "node:crypto";

type PseudonymScope = Readonly<{
  tenantId: string;
  purpose: "product-analytics" | "fraud-monitoring";
  issuer: string;
  subjectId: string;
}>;

function lengthPrefix(parts: readonly string[]): Buffer {
  const buffers: Buffer[] = [];
  for (const item of parts) {
    const data = Buffer.from(item, "utf8");
    const size = Buffer.alloc(4);
    size.writeUInt32BE(data.length, 0);
    buffers.push(size, data);
  }
  return Buffer.concat(buffers);
}

function pseudonymizeWithKey(
  scope: PseudonymScope,
  secretKey: Buffer
): string {
  // Chỉ caller tin cậy được nhận secretKey, không đưa vào browser.
  const bytes = lengthPrefix([
    "customer-pseudonym/v1",
    scope.tenantId,
    scope.purpose,
    scope.issuer,
    scope.subjectId
  ]);
  const digest = createHmac("sha256", secretKey).update(bytes).digest();
  return "ps1_" + digest.toString("base64url");
}
~~~

**Điều kiện để ví dụ an toàn hơn trong production:**

- secretKey do hệ quản lý khóa cấp, có entropy và quyền HMAC phù hợp; không hard-code hoặc log key.
- Mỗi purpose/trust domain có key scope tách biệt hoặc cơ chế dẫn xuất key được thiết kế đúng.
- issuer + subjectId có nguồn xác thực, không phải trường tùy ý từ input browser.
- Output không bị cắt ngắn tùy tiện; nếu giới hạn độ dài phải phân tích collision.
- Key version và rotation policy phải nhất quán với định danh đã phát hành.
- Không cấp API pseudonymize arbitraryEmail cho người dùng ít quyền vì có thể bị dùng như **oracle để đoán danh tính**.
- HMAC không giảm khả năng liên kết các lần xuất hiện **trong cùng key/scope**; đó chính là tính năng cần kiểm soát.
- Dù key không bị lộ, thuộc tính giao dịch còn lại vẫn có thể cho phép re-identification.

### 12.1. Vì sao không chỉ dùng SHA-256?

Với miền input nhỏ hoặc đoán được như email, phone hoặc customer code, hash không khóa có thể bị so sánh với danh sách giá trị ứng viên. HMAC với key bí mật giúp cản cách dò trực tiếp khi attacker chỉ có dataset đầu ra, **nhưng không bảo vệ nếu key hoặc oracle tính HMAC bị lộ**.

### 12.2. Password hashing là bài toán khác

Mật khẩu cần thuật toán password hashing chuyên dụng có muối và tham số chi phí phù hợp như Argon2id trong bối cảnh thích hợp; **không dùng HMAC pseudonymization của user ID như cơ chế lưu password**, và không dùng hash password làm định danh analytics. Hai mục tiêu, threat model và cách rotation khác nhau.

## 13. Linkability: đánh đổi quan trọng nhất của pseudonymization

Một pseudonym ổn định giúp hệ thống thống kê cùng user qua nhiều thời điểm. Tính ổn định đó cũng là **khả năng theo dõi** nếu scope quá rộng.

### 13.1. Ba mức liên kết

| Thiết kế | Lợi ích | Rủi ro |
|---|---|---|
| **Pseudonym ngẫu nhiên theo mỗi sự kiện** | Khó join trực tiếp các sự kiện bằng ID. | Không đếm repeat users nếu thiếu cơ chế liên kết riêng. |
| **Pseudonym ổn định theo một purpose/tenant** | Phân tích hành vi trong phạm vi đã duyệt. | Dễ lập hồ sơ dài hạn trong purpose đó. |
| **Pseudonym ổn định toàn nền tảng và vendor** | Dễ join mọi dataset. | Cross-purpose tracking và linkability lớn. |

Một thiết kế tốt chọn **scope nhỏ nhất vẫn đáp ứng nhu cầu nghiệp vụ**, chứ không mặc nhiên dùng một globalCustomerHash cho mọi hệ thống.

### 13.2. Thay định danh không làm mất quasi-identifiers

Một record gồm thời gian mua hàng chính xác tới giây, địa điểm hiếm, thiết bị, nghề nghiệp và tổng giao dịch rất khác thường có thể xác định cá nhân từ dữ liệu công khai. Hãy xem khả năng **singling out, linkage, inference, frequency và membership inference** theo dữ liệu thực.

### 13.3. Các biện pháp bổ sung

- Bớt hoặc tổng quát hóa các trường thời gian/địa lý không cần.
- Giới hạn dataset, thời gian truy vấn, quyền export và retention.
- Xem xét ngưỡng kích thước nhóm, kiểm soát truy vấn và kỹ thuật privacy-enhancing khác khi cần.
- Không xem một ngưỡng k-anonymity hay biến đổi duy nhất là bảo đảm tuyệt đối.
- Khi yêu cầu chia sẻ thống kê rộng, có thể nghiên cứu **differential privacy** hoặc cơ chế phù hợp khác dựa trên threat model, không thay bằng đổi tên ID.

## 14. Bảo vệ detokenization: nơi dữ liệu nhạy cảm quay trở lại

**Detokenization** là operation có rủi ro cao vì biến một reference thành dữ liệu gốc. Một endpoint có thể an toàn về mặt TLS, nhưng nếu workload với access token hợp lệ gọi được mọi token thì hệ thống vẫn mất kiểm soát.

### 14.1. Điều kiện cần trước khi hoàn nguyên

1. Caller được xác thực là **human hoặc workload principal** đúng trust domain.
2. Caller có quyền **detokenize field type cụ thể** cho **purpose cụ thể**.
3. Tài nguyên liên quan thực sự thuộc tenant và phạm vi của requester.
4. Token còn hợp lệ, không revoked và đúng tenant/purpose/format.
5. Operation có lý do nghiệp vụ hoặc ticket/approval theo mức nhạy cảm.
6. Chỉ trả đúng trường cần thiết và cho đúng recipient/caller.
7. Không trả raw value qua log, tracing hoặc error.
8. Rate limit, quota và giám sát hành vi detokenize hàng loạt.
9. Audit actor, executor, subject/resource reference, outcome mà không ghi plaintext.
10. Khi policy/identity/vault không xác định, **không mặc định cho phép**.

### 14.2. Mã giả PEP

~~~typescript
async function detokenizeForSupport(
  principal: VerifiedSupportPrincipal,
  request: {
    tenantId: string;
    customerId: string;
    token: string;
    field: "email" | "phone";
    ticketId: string;
  }
): Promise<string | DeniedResult> {
  const customer = await customerRepo.getTrustedAuthMetadata(
    request.customerId
  );
  if (!customer || customer.tenantId !== request.tenantId) {
    return { kind: "NOT_FOUND_OR_DENIED" };
  }

  const decision = await policy.evaluate({
    actor: principal,
    action: "customer.contact.detokenize",
    resource: customer,
    field: request.field,
    purpose: "support-ticket",
    ticketId: request.ticketId
  });

  if (decision.effect !== "ALLOW") {
    return { kind: "NOT_FOUND_OR_DENIED" };
  }

  const entry = await vault.getByTokenAndScope({
    token: request.token,
    tenantId: customer.tenantId,
    customerId: customer.id,
    field: request.field,
    purpose: "contact-storage"
  });

  if (!entry || entry.revoked) return { kind: "NOT_FOUND_OR_DENIED" };

  await audit.recordDetokenizationWithoutValue({
    actor: principal.subjectId,
    customerId: customer.id,
    tokenRef: entry.auditReference,
    ticketId: request.ticketId
  });
  return vault.decryptAuthorizedField(entry, request.field);
}
~~~

Đây là **mã giả giáo dục**. Implementation thật phải xử lý exception, TOCTOU, kiểu DeniedResult, obligations, audit failure và chủ quyền nguồn principal; tránh trả chuỗi raw qua response nếu workflow chỉ cần gửi email qua một notification broker. Đặc biệt, phải thiết kế việc tạo record audit và trả dữ liệu sao cho không có đường **đã hoàn nguyên nhưng bỏ audit bắt buộc**.

### 14.3. Trả raw value hay thực thi một operation?

Nếu hệ thống hỗ trợ chỉ cần **gửi SMS/email hoặc charge payment**, đôi khi tốt hơn là broker thực hiện action đã được phê duyệt **mà không trả số điện thoại/thẻ cho caller**. Đây là cách giảm quyền và giảm số bản sao dữ liệu gốc ở các service.

## 15. Không lẫn detokenization với authorization để dùng dữ liệu

Một ví dụ: caller được quyền xem email để xử lý ticket nhưng không được quyền xuất danh sách email 100.000 khách hàng. Detokenization batch là một capability khác với detokenize một trường trên một record. Một service được phép dùng token thanh toán cho giao dịch do người dùng chấp thuận **không tự có quyền charge bất kỳ số tiền hoặc merchant nào**.

### 15.1. Confused deputy trong token broker

Nếu worker có quyền Decrypt ở KMS và caller ít quyền có thể yêu cầu worker decrypt token tùy ý, worker trở thành **confused deputy**. Phải kiểm tra action/resource/amount/tenant/purpose, không chỉ mTLS hoặc service name.

### 15.2. Identity propagation không phải tự khai userId

Một request từ gateway sang broker có thể kèm userId, nhưng broker chỉ được tin vào **ngữ cảnh được bảo vệ** bởi gateway hoặc token/delegation có nguồn xác minh phù hợp. Nếu backend có thể bị gọi trực tiếp với X-User-Id: admin, mọi chính sách per-user có thể bị bypass.

### 15.3. Khác biệt 403/404 và timing

Nếu người không có quyền có thể thử token và phân biệt “token này tồn tại” với “token kia không tồn tại”, họ có thể suy metadata. Cân nhắc lỗi chung theo chính sách và rate limiting; đánh giá side channels theo rủi ro, không hứa loại hết mọi khác biệt thời gian.

## 16. Multi-tenant và purpose separation

Trong SaaS nhiều tenant, một token của tenant A không nên resolve được bằng principal tenant B, kể cả khi hai tenant nhập cùng số điện thoại hoặc email.

### 16.1. Chọn khóa lookup

Một token vault có thể dùng composite key:

~~~text
tenant_id
+ purpose
+ data_type
+ token_value
+ optional customer/resource binding
+ version/lifecycle

Lookup phải kiểm tra cả phạm vi; không chỉ token_value.
Caller-provided tenant_id không tự là nguồn có thẩm quyền.
~~~

Cấu trúc thực tế tùy mô hình sản phẩm. Nếu cần uniqueness toàn cục hoặc shared identity, phải ghi **lý do được phép liên kết cross-tenant** và ai được thực hiện.

### 16.2. Cùng dữ liệu gốc nhưng khác tenant

Hai khách hàng có cùng email trong hai tenant có thể là cùng người hoặc hai account khác nhau. Không tự hợp nhất thông tin hoặc cấp quyền nối bản ghi chỉ vì email tương ứng. Pseudonymization theo tenant/purpose giúp giảm **unintended cross-tenant correlation**.

### 16.3. Môi trường staging và production

Không sử dụng chung key HMAC hoặc token vault production với môi trường test nếu không có lý do và kiểm soát đặc biệt. Dữ liệu test nên giả lập, không cần raw PII của khách hàng thực. Điều này còn hạn chế việc test log/export tạo bản sao dữ liệu nhận dạng.

## 17. Event, queue và analytics pipeline

Một trong những lợi ích lớn của tokenization là giảm PII phát tán qua event-driven systems. Nhưng **biến đổi phải xảy ra trước khi dữ liệu đi vào topic/subscriber rộng**, nếu không raw value đã được sao chép tới nhiều nơi.

### 17.1. Anti-pattern: full entity event

~~~json
{
  "eventType": "OrderCreated",
  "orderId": "order-17",
  "customer": {
    "email": "linh.nguyen@example.test",
    "phone": "+84 900 000 000",
    "paymentPan": "EXAMPLE_ONLY_DO_NOT_USE_REAL_CARD_DATA"
  },
  "total": 350000
}
~~~

Thông điệp có thể được đọc bởi nhiều consumer, DLQ, replay tool, data lake và backup. Một số consumer chỉ cần biết orderId và token/customer reference.

### 17.2. Event tối thiểu sau transform

~~~json
{
  "eventType": "OrderCreated",
  "schemaVersion": 2,
  "eventId": "evt-99",
  "orderId": "order-17",
  "customerRef": "ct1_Q3k...",
  "analyticsPseudonymRef": "ps1_H8e...",
  "total": 350000
}
~~~

**Chỉ là ví dụ minh họa.** Không phải consumer nào cũng nên nhận cả customerRef lẫn analyticsPseudonymRef, vì kết hợp hai định danh có thể tạo **bridge để tái liên kết giữa các purpose**. Thiết kế theo schema riêng cho từng audience và topic; giảm trường dư và phân quyền subscriber.

### 17.3. Consumer provenance

Một event có tenantId và pseudonym đúng định dạng không chứng minh nó được tạo từ nguồn tin cậy. Consumer cần broker ACL, workload identity, registry/owner checks, schema version và authorization theo resource. Không vì đã ẩn danh tính gốc mà bỏ kiểm tra quyền đối với side effect.

### 17.4. CDC và data lake

Change Data Capture có thể sao chép cột gốc tới lake trước khi tầng API token hóa. Pipeline cần xác định **chỗ transform chính xác**, bảo vệ schema evolution, retention và quyền truy cập raw zone. Nếu mới thêm cột nationalId vào DB, một connector CDC cấu hình copy-all có thể gây rò dù API public không trả cột đó.

## 18. Logging, telemetry, search và browser exposure

Những đường dữ liệu ít được chú ý thường làm suy yếu thiết kế.

### 18.1. Logs và traces

- Không log raw input trước bước tokenize nếu không có yêu cầu/chính sách cụ thể.
- Không ghi bảng ánh xạ token ↔ original value vào cùng một log event.
- Không đưa secret, token có khả năng detokenize, card value hoặc email vào trace attributes.
- Không dùng pseudonym ổn định toàn hệ thống làm metric label public hoặc correlation ID để bên quan sát ghép hành vi.
- Error và exception không nên serialize raw request, HTTP Authorization header hoặc toàn bộ entity.
- Log retention, quyền đọc, vendor observability và support bundle có cơ chế bảo vệ riêng.

### 18.2. API, browser và frontend masking

Nếu backend trả raw email/phone/card rồi frontend thay bằng dấu sao, **dữ liệu gốc vẫn đã tới browser** và có thể bị đọc trong network tab, extension, analytics hoặc lỗi XSS. Nếu UI chỉ cần last four digits hoặc nhãn định danh, hãy phát **masked representation từ server** qua output schema cho purpose đó.

### 18.3. Search index và feature store

Search/autocomplete có thể lưu email nguyên bản, text snippet hoặc token toàn cục. Review index fields, suggesters, query logs và role của hệ thống search. Với feature store/ML pipeline, kiểm tra khả năng join theo pseudonym, membership inference và dữ liệu huấn luyện/đánh giá, không chỉ bảng nguồn.

### 18.4. Backup chứa dữ liệu gốc vẫn là dữ liệu gốc

Xóa raw field khỏi primary DB không xóa bản sao trong backup, snapshot, old analytics export hay dead-letter topic. Cần retention/erasure policy phù hợp, quyền backup riêng và quy trình incident khi bản sao cũ bị truy cập.

## 19. Trường hợp thanh toán: local token và provider token

Thanh toán là use case dễ hình dung, nhưng cần phân biệt các loại token và phạm vi tuân thủ.

### 19.1. Mô hình giảm dữ liệu thẻ trong ứng dụng

Một ứng dụng có thể để **provider/PSP được phép** thu và giữ dữ liệu thẻ, còn backend chỉ nhận provider payment method token/reference. Lợi ích có thể là giảm số chỗ ứng dụng xử lý giá trị gốc, nhưng cần xem cách frontend thu thập, network path, webhook, logs, error và quyền dùng provider token.

~~~mermaid
flowchart LR
    C["Cardholder / browser"]
    PSP["Approved payment provider"]
    APP["Merchant backend"]
    DB[("Merchant DB: payment method ref")]
    PAY["Payment operation broker"]
    C -->|"Provider-controlled collection flow"| PSP
    PSP -->|"Scoped payment ref"| APP
    APP --> DB
    APP -->|"Approved amount/order/customer"| PAY
    PAY -->|"Merchant-authenticated charge/refund"| PSP
~~~

Đây là một kiến trúc minh họa; cách thu thập và mức tác động tới phạm vi tiêu chuẩn thanh toán **phụ thuộc tích hợp thực tế và tiêu chuẩn áp dụng**. Không tuyên bố rằng mọi tokenization đều tự loại bỏ toàn bộ nghĩa vụ PCI hoặc các yêu cầu khác.

### 19.2. Provider token có thể là capability

Một payment method token có thể cho phép sử dụng phương thức thanh toán trong tài khoản merchant nhất định. Dù token không chứa số thẻ, **nó có thể gây hại nếu bị dùng để charge trái phép**. Bảo vệ merchant credentials, thao tác charge/refund, amount, currency, customer consent, idempotency và audit như các năng lực nhạy cảm.

### 19.3. Format, expiry và lifecycle không giống PAN

Không giả định token có cùng đặc tính độ dài, kiểm tra checksum, hạn dùng hoặc tính hợp lệ toàn cầu của thẻ gốc. Token có thể chỉ dùng trong một merchant, một device, một domain hoặc một loại transaction. Thiết kế phải theo **hợp đồng nhà cung cấp**, không parse token như card number nếu không được quy định.

## 20. Case study: SaaS phân tích mua hàng và hỗ trợ khách hàng

Giả sử nền tảng có hai tenant A và B, mỗi bên lưu order, contact và payment methods. Bộ phận analytics cần biết khách quay lại và tổng chi tiêu; support đôi khi phải liên hệ khách hàng; fraud engine cần phân tích hành vi trong phạm vi được duyệt; vendor nhận thống kê theo tuần.

### 20.1. Kiến trúc ban đầu

~~~mermaid
flowchart TD
    U["Customer"]
    API["Order API"]
    DB[("Shared DB: email, phone, payment fields")]
    Q["Shared event bus: full Customer DTO"]
    ANA["Analytics + vendor exports"]
    SUP["Support UI: raw DB query"]
    OBS["Logs and tracing with request bodies"]
    U --> API
    API --> DB
    API --> Q
    Q --> ANA
    SUP --> DB
    API --> OBS
~~~

Nguy cơ:

1. Một service hoặc analyst đọc database nhận quá nhiều PII.
2. Topic chứa full DTO; consumer và DLQ có thể giữ bản sao lâu dài.
3. Support có raw DB query; không có purpose/field-level authorization.
4. Vendor được cấp customerHash toàn cục, có thể ghép hành vi qua nhiều dự án.
5. PII lộ trong request logs/trace trước cả khi được transform.
6. Worker xử lý data tenant A rồi dùng cache/session context cho B.
7. Khi xóa khách hàng, raw backup/mapping vẫn tồn tại không có retention policy.

### 20.2. Kiến trúc đích

~~~mermaid
flowchart TD
    U["Customer / authenticated user"]
    API["Ingress: data validation + purpose policy"]
    TOK["Token broker: scope-aware issuance"]
    V[("Encrypted vault: restricted mapping")]
    APP[("Orders: customer reference, no raw contact")]
    EVT["Purpose-specific events"]
    ANA["Analytics: tenant/purpose pseudonym"]
    FRD["Fraud: separate purpose pseudonym"]
    SUP["Support: ticket, actor, field authorization"]
    OUT["Notification/payment brokers"]
    K[("Managed keys and policy")]
    AUD[("Protected audit")]
    U --> API
    API --> TOK
    TOK --> V
    TOK --> K
    TOK --> APP
    APP --> EVT
    EVT --> ANA
    EVT --> FRD
    SUP -->|"Authorized use or detokenize"| TOK
    TOK --> OUT
    TOK --> AUD
    SUP --> AUD
~~~

**Sơ đồ là lựa chọn thiết kế**, không chứng minh thực tế không còn đường thẳng vào vault/DB, logs hoặc hệ thống vendor. Phải kiểm tra IAM, network routes, transport, data schemas, key administration và thực tế quyền của mỗi workload.

### 20.3. Hợp đồng theo consumer

| Consumer | Identifier phù hợp | Có thể cần raw value? | Kiểm soát thêm |
|---|---|---|---|
| Order API | Scoped customer token/reference. | Chỉ ingress hoặc broker theo operation. | Tenant/owner/authz, input minimization. |
| Product analytics | Stable pseudonym tenant + product-analytics. | Không. | Quasi-identifier reduction, query/export limits. |
| Fraud service | Stable pseudonym khác theo fraud purpose. | Chỉ qua workflow được phê duyệt nếu cần. | Key separation, rate/role và audit. |
| Support | Ticket-scoped customer reference. | Email/phone cho ticket hợp lệ. | Field authz, detokenization PEP, logs no raw. |
| Notification | Contact operation broker. | Broker có thể xử lý raw recipient. | Approved template/recipient/tenant và quota. |
| Vendor | Dataset tối thiểu, vendor-specific pseudonym nếu cần. | Chỉ khi hợp đồng và policy cho phép. | Retention, recipient binding, linkage review. |
| SRE | Request ID, event/outcome. | Thường không. | Không log raw PII hoặc key/token có quyền. |

### 20.4. Quyền kỹ thuật phải khớp với hợp đồng

Nếu analyst không được biết email nhưng vẫn có quyền SELECT vault mapping, pseudonymization ở pipeline không có nhiều ý nghĩa. Nếu notification worker có API detokenize mọi customer mà không kiểm tra recipient, nó có thể thành đường xuất dữ liệu. Phải kết hợp data model với IAM/RLS, workload identity, policy, encryption và audit độc lập.

## 21. Retention, deletion và vòng đời token/pseudonym

Tokenization tạo thêm **artefact cần quản lý**: token, mapping, keys, index, audit, logs, cache, backup, exports và bản sao của vendor.

### 21.1. Lifecycle

~~~mermaid
flowchart LR
    A["Collect only needed data"]
    B["Validate + tokenize / pseudonymize"]
    C["Store under scoped access"]
    D["Use / join for approved purpose"]
    E["Review, rotate or revoke"]
    F["Delete / expire per policy"]
    G["Verify replicas, backups, recipients"]
    A --> B --> C --> D --> E --> F --> G
    D -->|"authorized detokenize"| C
~~~

### 21.2. Những trạng thái cần rõ

- ACTIVE: token/mapping được phép dùng trong scope.
- SUSPENDED: tạm ngừng một số operation.
- REVOKED: token/grant bị vô hiệu theo semantics của hệ thống.
- RETIRED: ngừng cấp mới, có thể còn record phục vụ migration/retention.
- DELETED: mapping và dữ liệu tương ứng đã được xử lý theo chính sách, kể cả bản sao có thể quản lý.
- LEGAL/OPERATIONAL HOLD: giữ một số dữ liệu theo điều kiện áp dụng, có kiểm soát quyền.

Không nên dùng một cột revoked = true rồi tuyên bố mọi bản sao đã biến mất. Đặc biệt **pseudonym đã phát tới vendor có thể vẫn tồn tại trong dataset của họ**.

### 21.3. Xóa mapping không tự bảo đảm anonymization

Ngay cả khi xóa bảng ánh xạ, tổ hợp hành vi/quasi-identifiers vẫn có thể tái nhận dạng; key hoặc bản sao mapping có thể tồn tại ở backup; token ổn định có thể được ghép với dữ liệu đã công bố. Tình trạng “anonymous” phải được đánh giá độc lập theo bối cảnh và dữ liệu thực, không suy ra từ thao tác DELETE.

## 22. Rotation và thay đổi thuật toán: bài toán liên kết lâu dài

Key rotation là yêu cầu quan trọng nhưng có ảnh hưởng trực tiếp đến tính ổn định của pseudonym.

### 22.1. Random vault tokens

Token có thể tiếp tục là reference sau khi **khóa mã hóa vault được xoay vòng**, nếu mapping được re-encrypt hoặc key version được quản lý đúng. Không nhất thiết đổi token công khai khi đổi encryption key, nhưng phải có kế hoạch về sự cố lộ token/mapping và quyền revoke.

### 22.2. HMAC pseudonym versioning

Pseudonym tạo bằng key K1 sẽ khác pseudonym tạo bằng K2. Nếu cần nối dữ liệu lịch sử, phải chọn một trong các cách có kiểm soát:

- Duy trì key version cũ trong thời hạn và phạm vi đã duyệt.
- Recompute pseudonyms từ nguồn authoritative trong một migration được giám sát.
- Dùng bridge mapping theo thời hạn/quyền giới hạn, rồi xóa nếu không cần.
- Chấp nhận đứt liên kết lịch sử để giảm rủi ro cross-period tracking.

Không nên tự nối dữ liệu giữa hai key version bằng một global mapping ai cũng đọc được; như vậy có thể vô hiệu mục tiêu **purpose separation**.

### 22.3. Key compromise khác yêu cầu rotation định kỳ

Khi key HMAC bị lộ, attacker có thể tính pseudonym cho các giá trị ứng viên nếu biết thuật toán/scope; đổi key về sau **không làm biến mất pseudonym cũ đã phát**. Cần điều tra phạm vi dữ liệu, quyền oracle, bản sao key, audit và khả năng tái nhận dạng từ những dataset đã lộ.

### 22.4. Quyền sửa key policy là đường gián tiếp

Một operator không được xem PII nhưng có quyền sửa IAM để cấp Decrypt cho service khác có thể chiếm khả năng khôi phục dữ liệu. Vì vậy phải review KMS key admin, key user, CI/CD deployer, vault policy editor và break-glass process theo **separation of duties**.

## 23. Fail secure và các lỗi nguy hiểm

Khi hệ thống tokenization/pseudonymization gặp sự cố, cách xử lý lỗi quyết định có làm lộ dữ liệu hay không.

| Lỗi | Fallback nguy hiểm | Hướng fail-secure |
|---|---|---|
| Vault unavailable khi ingest raw PII. | Lưu raw value vào app DB “tạm thời”. | Từ chối/đợi theo pipeline được duyệt; không mở đường raw ngoài contract. |
| KMS Decrypt lỗi. | Trả encrypted blob hoặc hard-coded backup key. | Không detokenize; lỗi có kiểm soát và audit. |
| Policy service timeout. | Cho phép support xem tất cả contact. | Không trả raw field khi chưa có ALLOW hợp lệ. |
| Token scope thiếu tenant. | Dò mapping toàn cục. | Từ chối hoặc yêu cầu scope từ nguồn có thẩm quyền. |
| HMAC key version không tìm được. | Tính hash không khóa để vẫn có ID. | Không tự giảm bảo vệ; kiểm soát migration/recovery. |
| Token collision hoặc unique constraint conflict. | Ghi đè mapping cũ. | Không ghi đè; retry issuance hoặc trả lỗi. |
| Event publisher không có transformed schema. | Publish full entity để giữ throughput. | Chặn phát dữ liệu quá phạm vi, retry an toàn. |
| Log serializer lỗi. | Log raw request để debug. | Log metadata tối thiểu và lỗi có kiểm soát. |
| Recipient vendor chưa được duyệt. | Gửi pseudonym mặc định cho mọi vendor. | Không xuất dataset ngoài hợp đồng/purpose. |
| User bị thu hồi quyền. | Dùng detokenization ALLOW cache vĩnh viễn. | Recheck/cache expiry/revocation theo policy. |
| Retention cleanup lỗi. | Bỏ qua không báo, tiếp tục backup vô hạn. | Đánh dấu trạng thái, cảnh báo và xử lý theo runbook. |

### 23.1. Không có ALLOW không có nghĩa mọi chức năng phải ngừng

Nếu detokenization phục vụ support lỗi, vẫn có thể cho phép các phép tổng hợp không cần dữ liệu gốc hoạt động nếu được thiết kế độc lập. Fail secure là **không phát dữ liệu/khả năng mới ngoài quyền khi thiếu bằng chứng**, không phải tắt mọi API.

### 23.2. Không được leak qua phản hồi lỗi

Một endpoint trả 403 nhưng kèm raw value ở stack trace, debug metadata hoặc log của downstream vẫn vi phạm mục tiêu. Review **output, side effect và bản sao dữ liệu**, không chỉ status code.

## 24. Kiểm thử kiến trúc: nhìn vào dữ liệu thực sự đi đâu

Một unit test thấy hàm tokenize() trả chuỗi token không chứng minh dữ liệu gốc không còn trong event, log hoặc warehouse. Cần kiểm thử **end-to-end với sentinel giả**, chính sách tenant và credential ít quyền.

### 24.1. Sentinel values

Tạo dữ liệu thử không giống secret thật:

~~~typescript
const sentinel = {
  email: "sentinel-customer-17@example.test",
  phone: "+84-000-TEST-17",
  note: "SENTINEL_PRIVATE_CONTACT_NOTE_17"
};

test("analytics pipeline không nhận raw contact fields", async () => {
  await orderHarness.createTestOrder({
    tenantId: "tenant-a",
    contact: sentinel
  });

  await pipelineHarness.runUntilIdle();
  const analytics = await warehouseHarness.readTestRows();

  const serialized = JSON.stringify(analytics);
  expect(serialized.includes(sentinel.email)).toBe(false);
  expect(serialized.includes(sentinel.phone)).toBe(false);
  expect(serialized.includes(sentinel.note)).toBe(false);
  expect(analytics.length).toBeGreaterThan(0);
});
~~~

Đây là pseudocode. Test cần kiểm tra raw fixture thực sự đi qua pipeline và output hợp lệ được ghi, tránh PASS giả vì job không chạy.

### 24.2. Re-identification oracle test

Một service ít quyền có thể hỏi broker “email này có token nào?” đủ nhiều lần để dò danh tính, dù không được detokenize. Cần test endpoint issuance/lookup theo rate, scope, purpose, caller authorization và **khả năng phân biệt input tồn tại**. Một token ngẫu nhiên có entropy cao không ngăn oracle trả kết quả cố định cho danh sách email.

### 24.3. Test phân tách purpose

Tạo cùng một identity nguồn trong tenant A, purpose Analytics và Fraud; cùng một identity trong tenant B. Theo mô hình keyed/purpose scoped, các pseudonym cần khác nhau theo scope đã định, còn lặp lại trong **một scope** có thể ổn định nếu đó là yêu cầu phân tích. Kiểm tra trực tiếp contract, không chỉ độ dài token.

### 24.4. Quan sát side effect

Khi DENY detokenization, bảo đảm không có raw value trong response, event, audit hoặc telemetry, không có outbound webhook/notification mang dữ liệu, và không có đường phụ cấp capability ngoài quyền.

## 25. Ma trận kiểm thử Tokenization và pseudonymization

Các bài dưới đây là tình huống tham chiếu để chọn theo kiến trúc thật. Chỉ kiểm thử trong môi trường và phạm vi được cho phép; không dùng PII hoặc token thật làm fixture.

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **TP-01** | Ingest email/phone hợp lệ qua API. | App DB chỉ giữ reference theo contract; raw value nằm đúng boundary. |
| **TP-02** | Dữ liệu thiếu/sai validation hoặc tenant metadata. | Không issue mapping trái scope; không fallback raw. |
| **TP-03** | Token generator thử nhiều giá trị và DB collision giả lập. | Không trùng/ghi đè mapping; retry hoặc lỗi an toàn. |
| **TP-04** | Token được đoán hoặc sửa một ký tự. | Không có quyền truy cập raw value chỉ từ reference. |
| **TP-05** | Token tenant A gửi với principal tenant B. | Detokenization hoặc lookup bị từ chối. |
| **TP-06** | Token contact dùng trong purpose payment không được cấp. | WRONG_PURPOSE hoặc DENY, không lộ raw. |
| **TP-07** | User A không sở hữu customer resource. | Không xem email/phone dù token đúng. |
| **TP-08** | Support có quyền xem email nhưng không có quyền export batch. | Chỉ operation đúng field/resource được phép. |
| **TP-09** | Detokenization service không xác minh ticket/approval bắt buộc. | Policy test phát hiện, chặn operation. |
| **TP-10** | Policy trả DENY. | Không trả raw value hoặc protected side effect. |
| **TP-11** | Policy INDETERMINATE/timeout. | Không fail-open. |
| **TP-12** | Vault/KMS unavailable khi ingest. | Không lưu plaintext ở app DB/topic/log. |
| **TP-13** | Vault/KMS unavailable khi detokenize. | Không fallback sang key tĩnh hoặc bỏ mã hóa. |
| **TP-14** | Token revoked/expired. | Không dùng ngoài lifecycle contract. |
| **TP-15** | Hai caller đồng thời issue stable token cho cùng scope/input. | Mapping và uniqueness đúng, không race tạo sai liên kết. |
| **TP-16** | Hai tenant có email giống nhau. | Scope không trộn mapping/quyền của hai tenant. |
| **TP-17** | Cùng subject trong hai purpose HMAC. | Pseudonym tách theo contract. |
| **TP-18** | Cùng subject/purpose qua nhiều event. | Ổn định hoặc không ổn định đúng policy đã chọn. |
| **TP-19** | HMAC key của staging được dùng ở production. | Identity/key policy từ chối cross-environment. |
| **TP-20** | Caller gửi source subjectId/email do mình giả tạo. | Không thành danh tính có thẩm quyền nếu chưa xác minh. |
| **TP-21** | Attacker thử hash từ điển email trên dataset test. | Kiến trúc không dựa vào hash không khóa của low-entropy PII. |
| **TP-22** | Caller ít quyền gọi pseudonymize-oracle hàng loạt. | Authz/rate/anomaly checks hạn chế lạm dụng. |
| **TP-23** | Dataset còn timestamp/location cực hiếm. | Privacy review nhận diện khả năng linkage/inference. |
| **TP-24** | Token/pseudonym phát tới hai vendor khác nhau. | Không dùng global cross-vendor ID ngoài chính sách. |
| **TP-25** | Event schema thêm raw PII mới từ ORM. | Schema/consumer contract không tự phát raw field. |
| **TP-26** | CDC replicate thêm field restricted. | Pipeline/ACL kiểm soát trước data lake tiêu thụ. |
| **TP-27** | Log/tracing có sentinel email và mapping raw. | Không chứa dữ liệu trái policy. |
| **TP-28** | Browser chỉ cần masked contact. | Response không chứa raw field bị che bằng UI. |
| **TP-29** | Customer contact xuất hiện trong search index. | Index/search ACL và trường theo policy. |
| **TP-30** | DLQ hoặc support bundle có message cũ. | Dữ liệu gốc không bị phát tán ngoài retention/ACL. |
| **TP-31** | Payment provider token bị dùng cho amount/order khác. | Payment operation authorization và scope chặn. |
| **TP-32** | Token cho purpose A được chuyển thành URL/download capability. | Không tạo quyền nếu chưa có authorization riêng. |
| **TP-33** | User bị thu hồi quyền support sau khi cache ALLOW. | Detokenization tuân thủ revoke/TTL. |
| **TP-34** | KMS key rotation và vault re-encryption. | Mapping/token lifecycle đúng, không lộ raw khi chuyển key. |
| **TP-35** | HMAC key version đổi. | New pseudonym/bridge/migration đúng ADR, không join ngoài phép. |
| **TP-36** | Mapping xóa trong primary nhưng còn backup. | Xử lý retention/erasure theo policy, không tuyên bố xóa hoàn toàn sai. |
| **TP-37** | Tenant A cố truy cập backup hoặc key admin API. | IAM/control plane giới hạn quyền. |
| **TP-38** | Audit detokenization có raw value/token secret. | Audit chỉ giữ metadata cần thiết, có protection. |
| **TP-39** | User/support thực sự được quyền xem một field. | Good path trả đúng field, audit và scope; test không PASS giả. |
| **TP-40** | Analytics được phép nối các order trong một purpose. | Có thể join trong scope, không cần raw identifier. |
| **TP-41** | Kết hợp output analytics với public dataset mô phỏng. | Phân tích khả năng re-identification, không gọi anonymous mặc định. |
| **TP-42** | Service có mTLS hợp lệ nhưng không được phép detokenize. | Workload identity không thay field/action authorization. |

### 25.1. Test quan trọng nhất không phải “token trông ngẫu nhiên”

Một token dạng ct1_xxx có thể khó đoán nhưng nếu vault API cho phép mọi role gọi detokenize, dữ liệu vẫn lộ. Ngược lại, một pseudonym ổn định có thể đáp ứng analytics nhưng gây linkability nếu đặt ngoài scope. **Đánh giá thuộc tính cần có**, không chỉ regex hoặc entropy nhìn bằng mắt.

### 25.2. Test kết quả hợp lệ để tránh PASS giả

Khi chặn detokenize trái quyền, cần có test đối chứng principal được phép thật sự hoàn nguyên đúng một field và audit được tạo. Khi kiểm tra dữ liệu không lộ qua event, cần biết event đã thực sự phát và consumer có chạy. Khi kiểm tra analytics scope, phải có ít nhất một phép join hợp lệ trong purpose được duyệt.

## 26. Review checklist cho thiết kế trước triển khai

- [ ] Mục tiêu nghiệp vụ có thật sự cần thu thập/lưu dữ liệu gốc hay chỉ cần thống kê?
- [ ] Đã phân loại dữ liệu và lập inventory raw, token, pseudonym, mapping, key, metadata?
- [ ] Đã vẽ mọi điểm plaintext: browser/CDN/API, broker, vault, backup, logs, vendor?
- [ ] Có phân biệt tokenization, pseudonymization, encryption, hashing, masking và anonymization?
- [ ] Không tuyên bố pseudonymized data tự trở thành anonymous hoặc ngoài nghĩa vụ bảo vệ?
- [ ] Token là opaque reference hay bearer capability? Đã biết scope/TTL/quyền dùng?
- [ ] Token generator dùng CSPRNG, uniqueness và xử lý collision/race?
- [ ] Stable token/pseudonym chỉ liên kết trong tenant/purpose cần thiết?
- [ ] Canonicalization và identity source có thẩm quyền, không nhận self-asserted subject?
- [ ] HMAC key/domain separation/rotation, quyền key và oracle abuse được kiểm soát?
- [ ] Đã phân tích quasi-identifiers, frequency/linkage và re-identification với dữ liệu bổ sung?
- [ ] Vault và mapping có encryption, IAM, network restrictions, backup/restore security?
- [ ] Detokenize cần verified caller, object/field/purpose authorization, audit và rate limit?
- [ ] Không trả raw value khi chỉ cần thao tác notification/payment broker?
- [ ] Service account, DB role, KMS permissions và control plane không quá quyền?
- [ ] Message/CDC/analytics/search/cache/export không tự nhận full entity/raw PII?
- [ ] Logging, tracing, exception, browser và support tooling không leak raw/mapping/key?
- [ ] Vendor dùng contract/purpose/retention và pseudonym scope riêng phù hợp?
- [ ] Có chính sách revoke, key/version rotation, deletion và cả bản sao/backup?
- [ ] KMS/PDP/vault lỗi không dẫn tới plaintext fallback hoặc ALLOW?
- [ ] Có negative tests, good-path, concurrency, fault injection và linkage tests?
- [ ] Ghi rõ owner, assumptions, residual risks và điều kiện phải review lại trong ADR?

Review nên đánh giá **data lifecycle và capability lifecycle**, không chỉ bộ hàm sinh token. Những thay đổi như thêm consumer analytics, đổi schema event, mở detokenization batch, đổi key scope hoặc gửi dữ liệu cho vendor mới đều có thể thay đổi threat model.

## 27. ADR mẫu: Tokenization và pseudonymization cho SaaS nhiều tenant

~~~text
Tiêu đề:
  Bảo vệ customer contact và payment references qua token vault
  và purpose-scoped pseudonyms trong SaaS đa tenant.

Bối cảnh:
  Order API đang lưu email/phone trong database và full DTO trong event.
  Analytics/fraud/vendor không cần định danh gốc nhưng cần join một số order.
  Support đôi khi cần xem contact đã được duyệt.

Tài sản và threat model:
  Raw PII, payment references, token vault mapping, HMAC/KMS keys,
  analytics datasets, logs, backups, support access và vendor exports.
  Giả định app DB/topic/analyst có thể bị đọc trái quyền;
  vault service hoặc control plane có thể bị tấn công riêng.
  Không mặc định mọi token vô hại hoặc mọi pseudonym anonymous.

Quyết định:
  - Chỉ thu thập field cần thiết.
  - Ingress gửi raw contact tới token broker được bảo vệ.
  - App DB giữ random scoped contact token, không lưu raw contact.
  - Vault mapping được mã hóa, IAM và audit riêng.
  - Analytics dùng pseudonym tenant + purpose + key version phù hợp.
  - Fraud dùng purpose/key khác; vendor nhận dataset riêng hạn chế.
  - Không dùng global user hash cho mọi hệ thống.
  - Payment operation dùng provider reference và scope quyền nghiệp vụ.
  - Support detokenize một field chỉ qua ticket/role/object policy.
  - Event, log, trace, CDC và export dùng schema tối thiểu.

Trust boundaries:
  B1 client -> ingress: raw data, validation/authentication.
  B2 ingress -> broker/vault: workload auth + scoped tokenize.
  B3 app DB -> analytics: transform theo purpose và kiểm soát join.
  B4 support -> detokenize broker: actor/field/resource authorization.
  B5 broker -> KMS: key-specific encryption/HMAC permissions.
  B6 SaaS -> vendor: data contract, retention, transport và privacy.
  B7 runtime -> logs/backups: least privilege và hạn lưu.
  B8 CI/CD -> IAM/keys/policy: separation of duties, audit.

Bất biến:
  Không raw PII trong app DB/event/log theo data contract.
  Token tenant A không resolve dưới quyền tenant B.
  Pseudonym hai purpose không tự trở thành cross-purpose join key.
  Không detokenize khi chưa có ALLOW theo actor/action/resource/field.
  Không fallback plaintext khi vault/KMS/policy lỗi.
  Token không tự là quyền; payment capability kiểm tra operation riêng.
  Audit không lưu raw data nhưng xác định được actor và outcome.

Lifecycle:
  Token issue/lookup/revoke/delete và key version rõ;
  rotation/re-encryption có migration/rollback có kiểm soát;
  retention của vault, events, exports, logs và backups được định nghĩa;
  vendor copies và hạn khả năng thu hồi được ghi trong risk register.

Bằng chứng:
  TP-01..TP-42 chọn theo use case thật, sentinel E2E,
  cross-tenant, cross-purpose, lookup oracle, detokenization authz,
  CDC/log leakage, key rotation, backup/retention và good-path tests.
  Review re-identification đối với quasi-identifiers của dataset.

Đánh đổi:
  Thêm latency và dependency của broker/vault, phức tạp rotation;
  analytics cần join chỉ trong purpose được duyệt;
  giảm số nơi lưu raw PII và blast radius khi DB/topic bị lộ.

Rủi ro còn lại:
  Endpoint/vault/KMS bị chiếm, insider detokenization abuse,
  behavioral re-identification, data vendor đã nhận,
  token payment có capability, key compromise và bản sao backup.

Owner:
  Data owner, Privacy/Security reviewer, Platform/KMS,
  Analytics, Support và Payment domain.
  Review lại khi thêm raw field, purpose, tenant model,
  vendor, detokenize API, key rotation hoặc new export pipeline.
~~~

## 28. Các ngộ nhận thường gặp

**“Tokenization và pseudonymization là cùng một thuật toán.”** Tokenization là cách thay giá trị bằng token đại diện; pseudonymization là cách giảm khả năng quy dữ liệu cho cá nhân khi không có thông tin bổ sung được tách và kiểm soát. Có thể chồng lấp, nhưng không đồng nghĩa.

**“Đã pseudonymize thì không còn là dữ liệu cá nhân.”** Vẫn có thể tái nhận dạng, nối dataset hoặc suy ra thông tin nhạy cảm. Nghĩa vụ bảo vệ cần được đánh giá theo quy định và bối cảnh.

**“Hash email bằng SHA-256 là ẩn danh.”** Email dễ đoán hơn không gian digest. Attacker có thể tính từ điển và đối chiếu nếu không có key hoặc biện pháp ngăn phù hợp.

**“HMAC pseudonym chắc chắn không thể nhận dạng.”** Kẻ có key hoặc oracle, mapping hoặc dataset liên kết có thể suy ra identity; quasi-identifiers còn lại vẫn gây rủi ro.

**“Token không có PII nên được log công khai.”** Một token có thể liên kết hành vi hoặc trực tiếp cấp quyền như bearer capability. Phải phân loại theo semantics thật.

**“Giữ token trong app DB nghĩa là raw PII không ở đâu khác.”** API gateway, logs, tracing, queue, CDC, backup hoặc vendor có thể giữ bản sao gốc.

**“Đã có vault thì ứng dụng được dùng một credential detokenize-all.”** Điều này biến vault thành proxy quyền rộng. Cần field/resource/purpose authorization và workload IAM.

**“Một global pseudonym giúp analytics tốt hơn nên luôn đúng.”** Nó cũng cho phép tracking xuyên purpose/tenant. Phải chọn scope tối thiểu phù hợp.

**“Key rotation không ảnh hưởng analytics.”** Đổi HMAC key thường đổi pseudonym. Cần version/migration hoặc chấp nhận mất khả năng nối lịch sử.

**“Xóa mapping làm dữ liệu chắc chắn anonymous.”** Bản sao, key cũ, đặc điểm hành vi và nguồn bên ngoài vẫn có thể tái nhận dạng.

**“Mã hóa token vault thay authorization.”** Encryption bảo vệ dữ liệu lưu trữ; bất kỳ principal có quyền Decrypt rộng vẫn có thể lộ dữ liệu.

**“Cùng email nghĩa là cùng customer ở mọi tenant.”** Cần phân biệt identity, tenant membership và các mục đích sử dụng dữ liệu.

**“Token payment không phải PAN nên an toàn nếu bị đánh cắp.”** Một số token có thể dùng để thực hiện charge hoặc truy cập payment method trong phạm vi nhất định. Phải bảo vệ operation và merchant credential.

**“Chỉ test output không có email là đủ.”** Cần test event, DLQ, logs, browser, backup, analytics joins, detokenization oracle, IAM và rủi ro re-identification.

**“Một response 403 là đủ chứng minh không lộ dữ liệu.”** Giá trị gốc có thể đã được ghi vào log/event hoặc gửi vendor trước response. Test phải quan sát side effect và các bản sao dữ liệu.

## 29. Câu hỏi tự đánh giá và bài tập

1. Tokenization khác pseudonymization về mục tiêu và cơ chế ở đâu?
2. Vì sao một token có thể là reference bình thường hoặc bearer capability nhạy cảm?
3. Một dataset chỉ có pseudonym và lịch sử giao dịch có thể vẫn nhận dạng được người bằng cách nào?
4. Pseudonymization khác anonymization như thế nào trong đánh giá rủi ro?
5. Vì sao hash email không khóa dễ bị dictionary attack dù digest dài?
6. HMAC có ích gì khi tạo pseudonym, và vì sao phải quản lý secret key?
7. Tại sao cùng HMAC key/purpose toàn nền tảng có nguy cơ tracking?
8. Domain separation bằng tenant và purpose giúp giảm loại liên kết nào?
9. Nếu email thay đổi hoặc có cách viết tương đương, canonicalization ảnh hưởng kết quả ra sao?
10. Vì sao stable internal subject ID thường là nguồn phù hợp hơn email trong một số use case?
11. Cùng dữ liệu gốc ở hai tenant có nên được cùng pseudonym không? Khi nào cần ngoại lệ?
12. So sánh random token per occurrence và stable token per scope về join, mapping và privacy.
13. CSPRNG, độ dài token và unique constraint bảo vệ những vấn đề gì?
14. Token format có thể thay cho object-level authorization không?
15. Kho mapping trở thành mục tiêu rủi ro cao như thế nào?
16. Bên nào nên giữ KMS Decrypt/HMAC quyền và ai không cần?
17. Nêu năm điều kiện authorization trước một request detokenization.
18. Vì sao support được xem email một khách hàng không tự được batch detokenize mọi khách hàng?
19. Khi chỉ cần gửi email, vì sao notification broker có thể tốt hơn trả raw email cho mọi caller?
20. Một service có mTLS hợp lệ có tự được detokenize tất cả không?
21. DFD nên đánh dấu các điểm raw data xuất hiện trước khi token hóa ra sao?
22. Một event đã token hóa nhưng chứa cả customerRef và analyticsPseudonymRef có thể tạo rủi ro gì?
23. Vì sao CDC copy-all có thể làm lộ cột mới dù REST API dùng DTO đúng?
24. Những đường nào ngoài database chính cần được rà soát khi xóa raw field?
25. Phân tích một cách re-identification dùng timestamp/địa điểm dù ID đã bị đổi.
26. Khi nào cần giảm độ chi tiết, giới hạn query hoặc kỹ thuật riêng tư bổ sung?
27. Một provider payment token có thể trao quyền gì? Quyền đó khác quyền biết card number thế nào?
28. Vì sao không được tuyên bố tokenization tự động đưa mọi môi trường ra ngoài phạm vi PCI?
29. Nếu vault unavailable lúc ingest, fallback nào vi phạm fail secure?
30. Nếu HMAC key version đổi, hãy nêu ba lựa chọn xử lý liên kết lịch sử.
31. Khi xóa mapping nhưng token đã xuất cho vendor, những rủi ro nào còn?
32. Hãy thiết kế ba negative tests cho cross-tenant detokenization và sai purpose.
33. Hãy thiết kế sentinel test chứng minh raw contact không xuất hiện trong topic, DLQ và logs.
34. Hãy viết test đối chứng ALLOW để chắc chắn broker thực sự hoạt động.
35. Hãy đề xuất ma trận audience–purpose–field cho analytics, fraud, support và vendor.
36. Lập một ADR ngắn cho token vault và HMAC pseudonym, chỉ rõ trust boundaries, owner, rotation và residual risks.

**Kết luận:** **Tokenization và pseudonymization** giúp giảm dữ liệu nhận dạng xuất hiện trong ứng dụng, event, analytics và tích hợp bằng cách thay giá trị gốc hoặc dùng đại diện theo phạm vi. Giá trị bảo mật của chúng không nằm ở chuỗi token “trông ngẫu nhiên”, mà nằm ở **data minimization, sự tách biệt kho ánh xạ/khóa, quyền hoàn nguyên, phạm vi liên kết, quản trị vòng đời và kiểm thử toàn bộ data flow**. Hệ thống tốt không coi pseudonym là anonymous mặc định, không dùng token làm authorization, không mở quyền khi vault/KMS lỗi và không bỏ qua dữ liệu đã xuất sang bên thứ ba. Khi kết hợp **least privilege, secure defaults, defense in depth, fail secure, trust-boundary review và kiểm thử leakage/re-identification**, thiết kế có thể giảm đáng kể blast radius mà vẫn đáp ứng nhu cầu nghiệp vụ hợp lệ.
