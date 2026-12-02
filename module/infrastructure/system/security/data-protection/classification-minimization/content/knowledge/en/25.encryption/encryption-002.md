# Key policy theo label

## 1. Key policy theo label là gì?

**Key policy theo label** là cách quy định và thực thi **khóa mã hóa nào được dùng, ai hoặc dịch vụ nào được yêu cầu thao tác với khóa, trong ngữ cảnh nào, với mục đích nào và trong vòng đời nào**, dựa trên **nhãn phân loại dữ liệu (classification label)** cùng các yếu tố như loại dữ liệu, tenant, vùng lưu, rủi ro, quy trình nghiệp vụ và nghĩa vụ bảo vệ. Trọng tâm không phải “RESTRICTED dùng AES-256 còn INTERNAL dùng AES-128”, mà là **mức độ tách biệt khóa, giới hạn quyền giải mã, quản trị vòng đời khóa và bằng chứng kiểm soát** phù hợp với tác động của việc lộ dữ liệu.

Ví dụ, một nền tảng thương mại điện tử lưu trạng thái giao hàng, thông tin liên hệ của người nhận, ảnh giấy tờ và báo cáo tổng hợp. Nếu tất cả dùng chung một khóa mà mọi dịch vụ có quyền giải mã, một lỗi phân quyền trong hệ thống báo cáo có thể mở đường tới ảnh giấy tờ. Ngược lại, tạo khóa riêng cho **mỗi field, mỗi bản ghi, mỗi request và mỗi lần đọc** có thể quá tốn kém, khó vận hành và tăng rủi ro mất khả năng khôi phục. Chính sách tốt chọn **key boundary** dựa trên tập dữ liệu, mục đích, nhãn và rủi ro đã được phân tích.

Bài **“Key policy theo label”** thuộc chương **Encryption** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module hướng đến thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ; người học thực hành masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ log, bản sao và dữ liệu kiểm thử trên toàn bộ vòng đời. Bài này đặt **mã hóa và quản lý khóa** đúng vai trò: là biện pháp bảo vệ dữ liệu còn được phép tồn tại và xử lý, **không thay cho việc bỏ dữ liệu thừa, phân quyền theo hồ sơ, xác minh mục đích hay xóa bản sao**.

### Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt **classification label, data category, key policy, KMS key policy, IAM/grant và authorization của ứng dụng**.
2. Thiết kế ma trận chọn **phạm vi khóa, ranh giới mã hóa, encryption context, quyền decrypt, giám sát và quy trình xoay/thu hồi** theo nhãn và mục đích.
3. Mô tả **envelope encryption**, mối quan hệ giữa data encryption key (DEK), key-encryption key (KEK), key version và KMS/HSM.
4. Thực thi **verified effective label** thay vì tin label tự khai; kiểm soát nâng/hạ nhãn và dữ liệu dẫn xuất.
5. Xử lý key rotation, rewrap, re-encryption, key compromise, disable, deletion và khả năng khôi phục.
6. Quản trị khóa cho database, object storage, message, log, backup, search/RAG/AI, file export, test và đối tác.
7. Viết chính sách minh họa, pseudocode và negative tests cho cross-tenant, sai purpose, key-context mismatch và tình huống restore.
8. Đo hiệu quả bảo vệ và khả năng vận hành mà **không biến KMS log hoặc metadata thành bản sao dữ liệu nhạy cảm**.

## 2. Phân biệt encryption, authorization và minimization

| Khái niệm | Mục tiêu | Điều chưa giải quyết |
| --- | --- | --- |
| **Encryption at rest** | Bảo vệ byte được lưu khi không có quyền giải mã thích hợp | Không chặn một ứng dụng được phép giải mã nhưng trả sai người |
| **Encryption in transit** | Bảo vệ nội dung khi truyền giữa các điểm có xác thực phù hợp | Endpoint nhận vẫn có thể lưu hoặc dùng quá mục đích |
| **Application-level encryption** | Bảo vệ trường hoặc nội dung trước khi đi vào các tầng lưu trữ/trung gian | Khó tìm kiếm/đối soát và cần quản trị nơi giải mã |
| **KMS/HSM** | Bảo vệ thao tác và vật liệu khóa, kiểm soát khóa theo identity | Không tự hiểu người đang được giao ticket nào |
| **Authentication** | Xác minh danh tính principal | Không xác nhận principal có quyền trên record đó |
| **Authorization** | Quyết định chủ thể được làm action nào trên tài sản nào | Không thay encryption cho dữ liệu ở storage hoặc backup |
| **Classification** | Xác định mức bảo vệ theo tác động và category | Không tự cấp quyền đọc, không tự định nghĩa retention |
| **Minimization** | Không thu/lưu/truyền những phần không cần | Không bảo vệ những phần dữ liệu thực sự phải giữ |
| **Retention/erasure** | Quy định vì sao còn giữ và khi nào xử lý dữ liệu | Mã hóa không tự tạo thời hạn hoặc chứng minh đã xóa |

**Một hệ thống mã hóa “đạt chuẩn” vẫn có thể lộ dữ liệu** nếu service có quyền decrypt dùng tài khoản quá rộng, ứng dụng nhận nhầm tenant, cache giữ plaintext, log in payload hoặc dữ liệu bị gửi tới một provider chưa được duyệt.

### 2.1. Không lấy chiều dài khóa làm toàn bộ chính sách

Các thuật toán đã được chuẩn hóa và cấu hình đúng quan trọng hơn việc tự phát minh quy tắc “nhãn càng cao thì cứ tăng số bit”. Chẳng hạn **AES-GCM** hoặc cơ chế mã hóa có xác thực tương đương có thể được dùng rộng rãi theo tiêu chuẩn kỹ thuật/phê duyệt của tổ chức. Sự khác biệt theo nhãn thường thể hiện rõ hơn ở **phân tách domain khóa, mức assurance của key custody, quyền sử dụng, giới hạn nơi giải mã, khôi phục, audit và thủ tục xoay/hủy**. Không tự tạo thuật toán, tự thiết kế định dạng cipher hoặc sử dụng những mode mã hóa không phù hợp.

### 2.2. Confidentiality khác integrity và authenticity

Mã hóa không có xác thực có thể không phát hiện sửa đổi ciphertext. Với nội dung cần bảo vệ cả bí mật lẫn toàn vẹn, chọn **authenticated encryption** phù hợp, kiểm tra authentication tag và ràng buộc metadata bằng AAD/encryption context khi cần. Tuy nhiên, một ciphertext có tag hợp lệ chỉ chứng minh nó được tạo dưới key tương ứng trong những điều kiện thuật toán giả định; **không chứng minh dữ liệu nghiệp vụ bên trong là đúng sự thật hoặc được phép sử dụng cho purpose hiện tại**.

## 3. Mô hình đe dọa quyết định cách tách khóa

Trước khi lập ma trận, hãy xác định **đối tượng cần bảo vệ** và **loại mất an toàn**: ổ đĩa bị đánh cắp, snapshot bị lộ, service account bị chiếm, nhân viên quản trị quá quyền, nhầm tenant, ứng dụng ghi plaintext vào log, nhà cung cấp phụ xử lý bản sao, KMS bị gián đoạn hoặc key bị mất vĩnh viễn.

| Tình huống | Encryption giúp gì? | Kiểm soát bổ sung bắt buộc |
| --- | --- | --- |
| Bị lộ bản snapshot database mà không có key | Ciphertext giúp giảm khả năng đọc nội dung | Quyền backup, key isolation, giám sát |
| API bị lỗi BOLA/IDOR | Có thể vẫn trả plaintext vì backend đã giải mã | Object/tenant authorization tại server |
| Service account có quyền decrypt mọi tenant | Ciphertext không bảo vệ khỏi chính service đó | Per-tenant/per-purpose key grants, scoped services |
| Người dùng tải hợp lệ rồi chuyển file | Mã hóa tại server không thu hồi byte đã giao | Minimize, recipient control, managed devices |
| Key material bị ghi vào log | Mất lợi ích tách khóa và tạo bản sao secret | Không log key/plaintext, memory/trace controls |
| Backup chỉ lưu ciphertext nhưng key không được backup/recover hợp lý | Có thể không phục hồi được dữ liệu | DR procedure và key availability tests |
| KMS bị outage | Ứng dụng có thể không decrypt dữ liệu cần | Resilience, bounded data-key cache, fail-safe và SLO |
| Provider AI nhận raw PII sau decrypt | Key tại nguồn không hạn chế dùng ở provider | Purpose, approved provider, data minimization |
| Dữ liệu sai nhãn | Key policy áp sai phạm vi | Verified labels, safe defaults, relabel propagation |
| Sử dụng key cũ vô thời hạn | Blast radius không được thu hẹp | Rotation/rekey/compromise workflow có kiểm chứng |

### 3.1. Chọn threat boundary theo nơi plaintext xuất hiện

Hãy vẽ luồng từ **client, gateway, application, service, database, object storage, queue, cache, export, AI, log, backup tới người nhận**. Ghi rõ điểm nào **giải mã**, ai có quyền, plaintext có bị copy không, tồn tại bao lâu. Nếu một service decrypt rồi publish nguyên customer object, policy rất chặt ở KMS vẫn không ngăn hệ thống downstream nhận dữ liệu dư.

### 3.2. Không xem security label là risk score duy nhất

RESTRICTED có thể là credential cần giữ bằng secret manager, tài liệu định danh cần đọc trong một phiên review, hoặc bản chứng cứ được giữ theo nghĩa vụ. **Cùng nhãn nhưng use case, key isolation và nơi plaintext tồn tại có thể khác nhau**. Category và các ràng buộc mục đích tạo những nhánh chính sách khác nhau.

## 4. Taxonomy nhãn và ràng buộc key policy

Thang nhãn dưới đây là **ví dụ nội bộ**, không phải một tiêu chuẩn pháp lý hay đề xuất thời hạn giữ. Mỗi tổ chức phải xác định nghĩa nhãn, nguy cơ và điều kiện áp dụng.

| Label | Kỳ vọng bảo vệ ví dụ | Điểm cần xác định với key policy |
| --- | --- | --- |
| **PUBLIC** | Nội dung đã duyệt công bố có thể không yêu cầu bí mật | Bảo vệ integrity/source authenticity; dữ liệu nguồn/bản nháp có thể vẫn cần key |
| **INTERNAL** | Hạn người dùng/tài sản nội bộ | Managed encryption, IAM và scope môi trường/ứng dụng |
| **CONFIDENTIAL** | Quyền theo purpose, tenant và record; dữ liệu có thể liên quan cá nhân | Tách khóa theo trust boundary phù hợp; hạn decrypt; audit |
| **RESTRICTED** | Mức kiểm soát nghiêm cho thông tin đặc biệt nhạy cảm | Key boundary hẹp hơn khi cần, vai trò tách, kiểm soát nơi decrypt, phê duyệt/giám sát bổ sung |
| **UNKNOWN/REVIEW_REQUIRED** | Chưa đủ bằng chứng classification | Không tự coi PUBLIC/INTERNAL và cấp key rộng; dùng vùng bảo vệ tạm và review |

**Chính sách nhãn không nên viết thành ánh xạ cứng “PUBLIC → không mã hóa, INTERNAL → key A, CONFIDENTIAL → key B, RESTRICTED → key C”** mà bỏ qua tenant, category, ứng dụng và nơi lưu. Một key dùng chung cho tất cả RESTRICTED của mọi tenant có thể tạo rủi ro lớn hơn mô hình key theo tenant/dataset.

### 4.1. Category tags có thể vượt rule theo nhãn

Ví dụ:
- **authentication_secret:** thường cần secret manager, key management chuyên biệt, không đưa vào prompt, log, event thông thường.
- **payment_data:** yêu cầu kiểm soát đặc thù theo hệ thống/phạm vi tiêu chuẩn áp dụng; không suy từ tên tag rằng đã tuân thủ.
- **identity_document:** có thể cần mã hóa ở lớp ứng dụng hoặc object boundary hẹp, hạn người decrypt.
- **personal_contact:** tách quyền từ hồ sơ giao dịch để giảm phơi lộ.
- **derived_sensitive:** summary, embedding, report nhóm nhỏ có thể còn liên kết cá nhân dù không chứa tên.

Khi **nhãn và category xung đột**, phải có rule precedence rõ và effective protection tạm phù hợp; không tự chọn rule dễ nhất.

## 5. Bản đồ asset, key domain và người có thể giải mã

Key policy bắt đầu từ **data inventory**. Với từng loại dữ liệu, không chỉ ghi “encrypted=true” mà cần biết:

| Metadata | Câu hỏi thiết kế |
| --- | --- |
| Asset ID, class, owner | Tài sản nào, ai chịu trách nhiệm dữ liệu? |
| Effective verified label | Nhãn nào có thẩm quyền và version bao nhiêu? |
| Category/purpose | Thông tin này thuộc nhóm nào và dùng để làm gì? |
| Tenant/compartment | Dữ liệu thuộc khách hàng, nhóm hoặc miền nào? |
| Storage/replicas | Database, blob, broker, cache, log, backup ở đâu? |
| Encryption boundary | Mã hóa ở volume, service, field, object hay client? |
| Key domain | DEK/KEK nào, chia sẻ phạm vi nào, key version? |
| Decryption principals | Ai/service nào có thể thực hiện decrypt, qua luồng nào? |
| Approval/exception | Có yêu cầu riêng về access, break-glass hoặc provider? |
| Rotation/recovery | Quy trình thay key, restore, DR và phương án khi key mất? |
| Lifecycle | Retention/hold/deletion có ảnh hưởng tới key không? |
| Downstream/lineage | Ciphertext/plaintext xuất sang hệ thống nào? |
| Evidence | Cấu hình key policy, access review, audit và kết quả test |

**Không ghi plaintext secret, raw số định danh hoặc key material vào catalog**. Key ID và object reference cũng có thể làm lộ tên khách/tenant nếu đặt alias trực tiếp theo người; catalog phải được phân quyền và có retention của chính nó.

### 5.1. Key domain là ranh giới bảo vệ thực, không chỉ prefix

Một service có 100 key alias theo tenant nhưng IAM policy cho mọi replica của ứng dụng **decrypt tất cả các alias** thì ranh giới tenant yếu hơn vẻ ngoài. Phải kiểm tra **key grants, service identity, encryption context và kiểm soát ở ứng dụng**; key tách trên sơ đồ nhưng quyền sử dụng không tách có thể chỉ làm tăng chi phí.

### 5.2. Phân biệt người quản trị key và người được giải mã

Một **key administrator** có thể quản lý lifecycle, policy, rotation nhưng không nhất thiết có quyền decrypt nội dung nghiệp vụ. **Data reader/service** có thể được phép decrypt dữ liệu trong phạm vi tác vụ mà không được sửa key policy, tạo grants tùy ý hay destroy key. Separation of duties giảm nguy cơ một tài khoản vừa cấp quyền vừa đọc toàn bộ dữ liệu.

## 6. Envelope encryption: DEK và KEK

**Envelope encryption** là thiết kế phổ biến để tránh dùng trực tiếp một master key mã hóa từng byte file lớn.

- **DEK (data encryption key):** khóa mã hóa dữ liệu cụ thể, ví dụ một object hoặc một nhóm bản ghi có phạm vi được duyệt.
- **KEK (key-encryption key):** khóa dùng để bao gói/bảo vệ DEK; thường do hệ thống KMS/HSM quản lý hoặc sử dụng trong cơ chế mã hóa khóa.
- **Wrapped DEK:** bản DEK đã được bao gói, có thể lưu cạnh ciphertext.
- **Key ID/version:** định danh key/cơ chế cần để giải mã đúng phiên bản.
- **Encryption context/AAD:** dữ liệu liên kết khi mã hóa có xác thực; có thể ràng buộc asset, tenant, purpose/version theo thiết kế, **không phải bí mật**.

~~~mermaid
flowchart TD
    APP[Ứng dụng có identity và policy hợp lệ] --> AUTHZ[Kiểm tra actor purpose tenant asset label]
    AUTHZ --> KMS[KMS / HSM có key policy và grants]
    KMS -->|Generate/wrap DEK theo key domain| DEK[DEK plaintext tạm trong vùng xử lý]
    SOURCE[Dữ liệu nguồn tối thiểu cần lưu] --> AEAD[Mã hóa có xác thực và AAD]
    DEK --> AEAD
    AEAD --> CIPHER[(Ciphertext + nonce/tag + wrapped DEK + key metadata)]
    KMS -->|Wrapped DEK| CIPHER
    CIPHER -->|Read có quyền| READER[Ứng dụng đọc được ủy quyền]
    READER --> RECHECK[Kiểm tra lại principal asset purpose label/version]
    RECHECK -->|Unwrap DEK qua KMS| KMS
    RECHECK -->|Decrypt trong memory có giới hạn| PLAIN[Plaintext tạm cho đúng tác vụ]
    PLAIN --> OUTPUT[Projection/redaction đúng người nhận]
~~~

### 6.1. Luồng ghi cơ bản

1. **Xác định purpose, label/category và key domain** từ registry có thẩm quyền.
2. **Authorize write**, đúng tenant/asset và storage destination.
3. Sinh DEK bằng **nguồn ngẫu nhiên an toàn** hoặc API chuẩn của KMS/crypto library; không dùng chuỗi tự tạo từ email, timestamp hay mật khẩu.
4. Mã hóa bằng thuật toán/mode đã được duyệt; với AEAD, bảo đảm **nonce uniqueness trong phạm vi key** và xử lý tag đúng.
5. Wrap DEK dưới KEK phù hợp; lưu **ciphertext, wrapped DEK, nonce/tag, algorithm/key version và metadata không nhạy cảm quá mức**.
6. Giới hạn thời gian sống của DEK plaintext trong memory và log/trace; dùng API có cơ chế bảo vệ key material phù hợp.
7. Audit thao tác quản trị và sử dụng khóa ở mức metadata cần thiết.

### 6.2. Luồng đọc cơ bản

1. Actor yêu cầu **asset ID và action**, không tự cung cấp storage key/key alias có quyền.
2. Backend xác thực actor và **kiểm tra tenant, record, purpose, label, current version**.
3. Lấy ciphertext/wrapped DEK và metadata đáng tin từ storage; kiểm tra key domain/version phù hợp.
4. Dịch vụ được ủy quyền xin **unwrap** qua KMS/grant có scope; kiểm tra encryption context/AAD.
5. Giải mã qua library đã được kiểm chứng, từ chối khi tag sai/context khác, không trả raw exception/token.
6. **Chỉ phát những trường và bản được phép**; tránh cache plaintext hoặc gửi sang downstream không được duyệt.
7. Kiểm tra thời hạn/thu hồi quyền ở điểm giao khi nghiệp vụ yêu cầu.

### 6.3. Envelope encryption không tự thực hiện object authorization

KMS có thể xác minh **service A được dùng KEK X**, nhưng thường không biết user cuối đã được giao ticket T hay chưa nếu ứng dụng không cung cấp và thực thi cơ chế tin cậy. Do vậy cần **hai lớp bổ sung**: chính sách khóa giới hạn identity/key domain và **authorization ở ứng dụng** giới hạn người–hồ sơ–mục đích. Một encryption context lấy từ client mà không kiểm tra với nguồn đáng tin không khắc phục được lỗ hổng IDOR.

## 7. Chọn độ hạt khóa phù hợp với label và blast radius

| Key granularity | Ưu điểm | Đánh đổi |
| --- | --- | --- |
| **Một key cho môi trường** | Đơn giản, ít key để quản trị | Blast radius lớn nếu decrypt identity bị chiếm |
| **Key theo ứng dụng/dataset** | Giới hạn theo use case, giảm cross-system sharing | Vẫn có nhiều record/tenant dưới cùng key |
| **Key theo tenant** | Hạn ảnh hưởng giữa khách hàng, có thể quản lý revoke theo tenant | Số key/grants, vận hành/migration phức tạp |
| **Key theo data category/compartment** | Tách dữ liệu nhạy cảm đặc thù khỏi phần thường | Cần mapping đúng, xử lý dữ liệu mixed category |
| **Key theo asset/object** | Thu hẹp phạm vi DEK, hỗ trợ object re-encryption/erasure có điều kiện | Overhead metadata, wrapping và lifecycle |
| **Key theo record/field** | Cách ly rất hẹp, có thể giới hạn use case cụ thể | Query/index/rotation và quản trị phức tạp |
| **Key theo phiên/ephemeral task** | Hữu ích cho xử lý tạm, không cần lưu lâu | Không phù hợp dữ liệu cần phục hồi hoặc tra cứu dài hạn |

**Không có lựa chọn tốt nhất cho mọi tài sản.** Một thiết kế thường kết hợp **KEK theo môi trường/tenant/compartment** và **DEK theo object hoặc record group**. Key đặc biệt nhạy cảm có thể cần cơ chế KMS/HSM và quản lý quyền chặt hơn. Chọn ranh giới dựa trên **threat model, isolation requirement, vận hành, recovery, độ trễ, số lượng key và khả năng chứng minh chính sách**.

### 7.1. Một DEK cho nhiều object có thể hạn chế crypto-erasure

Nếu cùng DEK bảo vệ nhiều object, việc hủy DEK để xóa một object cũng làm mất khả năng đọc những object khác. Nếu nghiệp vụ muốn **cryptographic erasure ở cấp object**, cần đánh giá **tính độc lập của key và mọi bản copy/wrapped key**, chứ không chỉ đặt một thuộc tính “crypto_shred=true” trong catalog.

### 7.2. Key dùng chung với nhiều tenant: phải đánh giá cấp quyền

Ngay cả khi mỗi tenant có DEK riêng nhưng KEK chung và một service có quyền unwrap mọi DEK, service compromise vẫn có blast radius lớn. Có thể dùng **per-tenant KEK grants, service isolation và encryption context được cưỡng chế**, khi nền tảng hỗ trợ; vẫn phải test các đường đọc ngoài mục đích.

### 7.3. Mã hóa trường và khả năng query

Field-level encryption có thể làm khó **search, join, range query, uniqueness và phân tích**. Các giải pháp deterministic encryption hoặc searchable encryption có thể tiết lộ **mẫu trùng lặp, tần suất hoặc cấu trúc**, cần security review chuyên môn. Không tự dùng hash thông thường cho email/số điện thoại và tuyên bố đã ẩn danh; không dùng mã hóa tự chế để giữ nguyên khả năng tìm kiếm.

## 8. Key policy là tổng của nhiều lớp kiểm soát

| Lớp | Trách nhiệm |
| --- | --- |
| **Data classification policy** | Nhãn/category, owner, label version và phương pháp thay đổi |
| **Data authorization policy** | Chủ thể, action, asset, tenant, purpose, recipient |
| **KMS key policy/IAM/grant** | Principal nào có quyền encrypt, decrypt, wrap/unwrap, quản trị key |
| **Key domain mapping** | Loại dữ liệu/tenant/compartment được gắn với KEK hoặc domain nào |
| **Cryptographic profile** | Thuật toán/mode, nonce/tag, random source, metadata và library được duyệt |
| **Application data flow** | Điểm plaintext tồn tại, field projection và nơi bản sao đi qua |
| **Operational security** | Audit, key rotation, compromise response, backup/DR và monitoring |
| **Records/retention** | Còn giữ gì, khi nào xóa và có hold/ngoại lệ không |

Một YAML ghi “required_label: RESTRICTED” không làm KMS tự hiểu nhãn. Cần code/PEP hoặc cơ chế policy integration biến nhãn đáng tin thành **lựa chọn key và quyền tương ứng**, rồi xác minh runtime.

### 8.1. KMS key policy vs policy của tổ chức

Các nền tảng KMS có cách cấu hình quyền khác nhau. Một số hỗ trợ resource policy, IAM, grants, key aliases, encryption context conditions; một số dùng ACL hoặc vault roles khác. Bài này dùng các thuật ngữ **tổng quát**, không giả định một dịch vụ KMS cụ thể có mọi thuộc tính. Cần xác minh **API và semantics chính xác của nhà cung cấp/phiên bản triển khai** trước khi áp dụng.

### 8.2. Key admin và data reader phải được tách

Đặc biệt với dữ liệu RESTRICTED, nên cân nhắc tách:
- Principal quản lý **rotation/metadata/enable/disable** theo thẩm quyền.
- Principal dùng **encrypt** khi ghi.
- Principal dùng **decrypt/unwrap** khi xử lý một use case có quyền.
- Principal được phép **phê duyệt ngoại lệ, declassification hoặc key destruction**.
- Principal đọc **audit** hoặc phục vụ ứng phó sự cố.

Nếu key admin có thể tự cấp quyền decrypt rồi đọc mọi file mà không kiểm soát, separation of duties trên tài liệu chỉ mang tính hình thức.

## 9. Encryption context và authenticated associated data

**AAD (additional authenticated data)** là metadata được đưa vào quá trình authenticated encryption để gắn ciphertext với ngữ cảnh mà không mã hóa chính metadata đó. Trong các API KMS, một khái niệm tương tự thường gọi **encryption context** và có thể được kiểm tra khi wrap/unwrap. Cần phân biệt cơ chế của **data AEAD** và của **KMS key wrap**; không mặc định một trong hai tự xác thực ngữ cảnh ở lớp còn lại.

Ví dụ context **không nhạy cảm hoặc chỉ dùng tham chiếu an toàn đã xem xét**:

~~~json
{
  "asset_class": "support.attachment",
  "tenant_ref": "tenant-ref-204",
  "compartment": "restricted-evidence",
  "object_version": "v17",
  "policy_version": "key-policy-v3"
}
~~~

**Không đặt** số điện thoại, email, tên giấy tờ, bearer token, API key hoặc nội dung tài liệu trong context. Nhiều hệ thống **ghi encryption context vào audit log** hoặc truyền nó dưới dạng metadata không mã hóa; do đó các giá trị dù trông giống reference vẫn cần đánh giá khả năng liên kết.

### 9.1. Context binding không tự tạo trust

Nếu client có thể chọn tenant_ref bất kỳ và server gọi KMS với đúng chuỗi đó, context không ngăn cross-tenant. Backend phải đối chiếu **asset từ catalog, tenant từ identity và relation từ nguồn nghiệp vụ**. Cơ chế dùng context phải ràng buộc được **key domain và operation** nếu nền tảng hỗ trợ; với dữ liệu ciphertext, kiểm tra tag và version khi giải mã.

### 9.2. Không coi context như bí mật

AAD/context thường **không được mã hóa** mà được xác thực/ràng buộc theo cơ chế tương ứng. Một actor có thể đọc ciphertext, metadata, key ID hoặc context dù không có quyền giải mã nếu storage cho phép. Đừng đưa thông tin nhạy cảm vào tên key, key alias, bucket path, object key hoặc field routing rồi nghĩ ciphertext đã bảo vệ tất cả.

## 10. Ma trận key policy theo label, category và purpose

Ví dụ sau là **gợi ý kiến trúc**, không phải quyền thật hoặc các yêu cầu cố định của một tiêu chuẩn.

| Asset/purpose | Nhãn/category | Key boundary minh họa | Principal decrypt | Điều kiện/giới hạn |
| --- | --- | --- | --- | --- |
| Tài liệu đã phát hành công khai | PUBLIC / published | Kiểm soát integrity/kho nguồn; encryption tùy môi trường | Publisher service khi cần | Chỉ bản đã duyệt mới public |
| Tài liệu quy trình nội bộ | INTERNAL / operations | Managed key theo ứng dụng/môi trường | Service nội bộ có entitlement | SSO, tenant/project scope |
| Trạng thái giao hàng | CONFIDENTIAL / business_ref | KEK theo domain/tenant khi phù hợp; DEK theo object | Order/Support service được duyệt | Chỉ record được phân công và field cần |
| Số liên hệ giao nhận | CONFIDENTIAL / personal_contact | Key domain tách khỏi BI nếu có thể | Delivery contact service | Purpose, shipment assignment, TTL và log tối thiểu |
| Hồ sơ tài chính | CONFIDENTIAL / financial_record | Key riêng cho accounting compartment | Finance reconciliation service | Record/year scope, kiểm toán và retention riêng |
| Ảnh giấy tờ upload | RESTRICTED / identity_document | Key domain hẹp; DEK riêng cho object nếu cần | Evidence review service được ủy quyền | Human review/approval khi policy yêu cầu |
| Authentication secret | RESTRICTED / authentication_secret | Secret manager/key infrastructure riêng | Workload được cấp đúng secret | Không đưa qua prompt/CSV/event/log |
| AI ticket summary | Theo nội dung dẫn xuất | Kế thừa/đánh giá nhãn và key domain của summary store | AI output service và reader có quyền | Không tự hạ nhãn vì đã tóm tắt |
| File export đối tác | Theo trường thực tế | Key cho bản export/kênh chia sẻ được duyệt | Người nhận/service được duyệt | Phạm vi, TTL, retention và hợp đồng |
| Backup chứa nhiều nhãn | Mixed; theo content thực | Key/permissions cho backup vault, domain tách khỏi runtime khi phù hợp | DR principal có quyền hẹp | Restore tests, không tự mở quyền dữ liệu cũ |

### 10.1. Một key domain có thể chứa nhiều nhãn khi nào?

Có thể chấp nhận cùng domain cho tài sản khác nhãn nếu **risk assessment, tenancy boundary, quyền và quy trình giải mã** thực sự tương thích. Không bắt buộc một key mỗi nhãn chỉ để đánh dấu tuân thủ. Ngược lại, không nên trộn **RESTRICTED identity documents** với INTERNAL analytics nếu service BI được quyền decrypt domain chung.

### 10.2. Label tăng không có nghĩa chỉ sửa metadata

Nếu tài sản chuyển từ INTERNAL sang RESTRICTED nhưng **ciphertext vẫn dưới key được nhiều dịch vụ INTERNAL decrypt**, chỉ đổi catalog label chưa làm giảm những khả năng decrypt còn tồn tại. Cần cân nhắc **rekey/rewrap/re-encryption** để chuyển domain, thu hồi grants cũ, cập nhật cache và kiểm tra những bản cũ/downstream; những bước này được phân tích riêng ở phần sau.

## 11. Authorization trước KMS: bảo vệ dữ liệu theo người và hồ sơ

Một luồng đúng thường kiểm tra **người–tài sản–mục đích** trước khi xin unwrap. KMS không nên là điểm đầu tiên quyết định user được xem file chỉ vì service có key.

~~~mermaid
flowchart TD
    USER[User hoặc service muốn đọc asset] --> ID[Authenticate và lấy trusted identity]
    ID --> RESOURCE[Resolve asset tenant owner label version]
    RESOURCE --> REL[Kiểm tra record relationship action purpose]
    REL --> CAT{Verified label/category và policy?}
    CAT -->|Thiếu hoặc không đạt| DENY[DENY/REVIEW; không yêu cầu giải mã]
    CAT -->|Đạt| DOMAIN[Chọn key domain theo policy]
    DOMAIN --> GRANT{Workload có KMS grant đúng scope?}
    GRANT -->|Không| DENY
    GRANT -->|Có| KMS[Unwrap đúng key/context]
    KMS --> AEAD[Verify tag/AAD, decrypt có giới hạn]
    AEAD --> FILTER[Field projection, output policy]
    FILTER --> DELIVER[Trả cho người nhận được duyệt]
    REL --> AUDIT[Audit metadata không plaintext]
    KMS --> AUDIT
~~~

### 11.1. Điểm dễ sai

- Dùng **service token quyền decrypt mọi key** nhưng bỏ kiểm tra hồ sơ ở API.
- Truyền **key alias từ query parameter** rồi cho client chọn key.
- Tin **label trong JSON** do user hoặc AI trả về.
- Mở quyền decrypt cho một job “data cleanup” vốn chỉ cần danh sách asset refs.
- Ghi **plaintext DEK hoặc kết quả decrypt** vào trace khi debug.
- Chuyển plaintext từ một service được duyệt sang broker hoặc plugin chưa được duyệt.
- Cache object đã decrypt rồi dùng lại cho principal/tenant khác.

### 11.2. Kiểm soát ở nhiều lớp là có chủ đích

Storage IAM có thể chặn lấy ciphertext trái phạm vi; KMS grant chặn unwrap trái domain; application PEP chặn đọc sai user/record; output filter giảm trường và recipient scope. Các lớp này có thể chồng nhau nhưng **không lớp nào nên bị coi là thừa** chỉ vì có một lớp khác.

## 12. Mã giả chọn key và mã hóa theo nhãn

Đoạn Python-like pseudocode minh họa quyết định từ registry và luồng envelope encryption. Đây **không phải mã production**; các API là trừu tượng, cần dùng library/KMS được duyệt, có xử lý nonce, tag, serialization, concurrency, error và key material an toàn.

~~~python
def resolve_crypto_policy(actor, asset_ref, purpose, action, services):
    identity = services.identity.require_authenticated(actor)
    asset = services.catalog.get_current_asset(asset_ref)
    if asset is None or asset.deleted or asset.quarantined:
        raise PermissionError("Asset unavailable")

    effective_label = services.classification.verified_effective_label(
        asset_ref, expected_asset_version=asset.version
    )
    if effective_label is None:
        raise PermissionError("Classification review required")

    if not services.authorization.is_allowed(
        identity=identity,
        asset=asset,
        action=action,
        purpose=purpose,
        label=effective_label,
    ):
        raise PermissionError("Action or resource denied")

    # Key domain được lấy từ trusted registry, không lấy từ request.
    policy = services.key_policy.active_for(
        asset_class=asset.record_class,
        tenant=asset.tenant_ref,
        label=effective_label.name,
        category_tags=asset.category_tags,
        purpose=purpose,
    )
    if policy is None or not services.key_policy.is_trusted(policy):
        raise PermissionError("Key policy unavailable")

    return identity, asset, effective_label, policy


def encrypt_asset(actor, asset_ref, plaintext, purpose, services):
    identity, asset, label, policy = resolve_crypto_policy(
        actor, asset_ref, purpose, action="write", services=services
    )
    context = services.crypto_context.trusted_minimal_context(
        asset=asset, label_version=label.version,
        key_policy_version=policy.version
    )
    dek = services.kms.generate_data_key(
        key_ref=policy.kek_ref,
        encryption_context=context,
    )
    # Library được duyệt sinh nonce duy nhất và AEAD tag.
    sealed = services.crypto_library.aead_encrypt(
        key=dek.plaintext_key,
        plaintext=plaintext,
        aad=context,
        algorithm=policy.approved_algorithm,
    )
    services.storage.store_versioned_ciphertext(
        asset=asset,
        ciphertext=sealed.ciphertext,
        nonce=sealed.nonce,
        auth_tag=sealed.tag,
        wrapped_dek=dek.wrapped_key,
        key_ref=policy.kek_ref,
        context=context,
    )
    services.audit.metadata_only(
        action="encrypt", asset_ref=asset.safe_ref,
        policy_version=policy.version, key_ref=policy.safe_key_ref
    )
    return asset.safe_ref
~~~

### 12.1. Mã giả không nên được copy thành production trực tiếp

Thực tế phải bảo vệ **plaintext và DEK trong memory**, không truyền buffer qua log/exception, xử lý xóa vùng nhớ phù hợp với ngôn ngữ/runtime, tái sử dụng API chuẩn tránh nonce reuse, xác minh asset/version trước và sau ghi, dùng transaction/idempotency, **không bỏ qua KMS grant**, và xử lý object storage metadata có toàn vẹn. Mã trên không mô tả rõ khi nào backend có quyền nhận plaintext (trường nào/cỡ nào), vì vậy **data minimization trước mã hóa** vẫn là bước cần thiết.

### 12.2. Tránh “key selection oracle”

Không cho actor không có quyền thử hàng loạt key IDs, context hoặc asset refs để đo sự tồn tại dữ liệu qua lỗi KMS. Service trả lỗi không lộ tên file, tenant khác, key alias nội bộ hoặc trạng thái “key tồn tại nhưng không cho bạn”. Trong audit nội bộ cần có reason code và kênh điều tra có quyền.

## 13. Mã giả giải mã an toàn theo ngữ cảnh

~~~python
def read_asset_for_authorized_task(
    actor, asset_ref, purpose, requested_fields, services
):
    identity, asset, label, policy = resolve_crypto_policy(
        actor, asset_ref, purpose, action="read", services=services
    )
    grant_fields = services.authorization.allowed_fields(
        identity, asset, purpose, label
    )
    fields = set(requested_fields).intersection(grant_fields)
    if not fields:
        raise PermissionError("No permitted fields")

    envelope = services.storage.load_exact_version(
        asset=asset, expected_version=asset.version
    )
    if envelope.key_ref != policy.expected_kek_ref_for(envelope):
        raise PermissionError("Key domain mismatch")

    context = services.crypto_context.trusted_minimal_context(
        asset=asset,
        label_version=label.version,
        key_policy_version=envelope.policy_version,
    )
    if not services.crypto_context.matches_trusted_envelope(
        context, envelope.context
    ):
        raise PermissionError("Encryption context mismatch")

    dek = services.kms.unwrap_data_key(
        wrapped_key=envelope.wrapped_dek,
        key_ref=envelope.key_ref,
        encryption_context=context,
    )
    plaintext = services.crypto_library.aead_decrypt_and_verify(
        key=dek,
        ciphertext=envelope.ciphertext,
        nonce=envelope.nonce,
        auth_tag=envelope.auth_tag,
        aad=context,
    )
    if not services.authorization.revalidate_before_delivery(
        identity, asset, purpose, label
    ):
        raise PermissionError("Authorization changed")

    output = services.projection.select_authorized_fields(
        plaintext, fields
    )
    services.audit.metadata_only(
        action="decrypt_delivered", asset_ref=asset.safe_ref,
        policy_version=policy.version
    )
    return services.output_policy.apply(output, purpose)
~~~

**Chú ý quan trọng:** trong một hệ thống có rewrap/rotation, envelope có thể đang dùng **key version cũ vẫn được phép đọc** theo migration policy. Dòng kiểm tra `expected_kek_ref_for` biểu thị **rule chuyển đổi được xác minh**, không có nghĩa chỉ đúng key hiện hành mới có thể giải mã toàn bộ dữ liệu cũ. Mỗi bước cần bảo vệ chống TOCTOU và tránh trả plaintext khi nhãn hoặc quyền đã đổi giữa chừng.

## 14. Rotation, rewrap, re-encryption: ba thao tác khác nhau

| Thao tác | Điều thay đổi | Điều không được tự suy |
| --- | --- | --- |
| **Key rotation** | Sinh key material/version mới cho thao tác mới theo tính năng hệ thống | Ciphertext cũ đã tự đổi key hoặc quyền cũ đã mất |
| **DEK rewrap** | Bao gói lại cùng DEK dưới KEK/version/domain khác | Nội dung ciphertext được mã hóa lại bằng DEK mới |
| **Full re-encryption/rekey** | Giải mã và mã hóa lại với DEK/algorithm/key domain mới theo quy trình | Các bản cũ, cache và backup đã tự bị xóa |
| **Disable key** | Chặn các thao tác theo semantics hệ thống | Mọi bản DEK/plaintext đang cache bị xóa hoặc stream hiện có dừng |
| **Revoke grant** | Thu hồi quyền sử dụng key đối với principal | Những người đã nhận raw data bị buộc xóa |
| **Destroy key** | Hủy key material theo cơ chế được kiểm chứng | Mọi copy data đều không thể phục hồi nếu còn key ở nơi khác |

### 14.1. Lịch xoay không nên suy chỉ từ label

Một policy có thể yêu cầu review/rotation chặt hơn cho domain RESTRICTED, nhưng **chu kỳ cụ thể** cần dựa trên threat model, giới hạn thuật toán, tính năng KMS, yêu cầu nội bộ, nghĩa vụ áp dụng và khả năng vận hành. Không tự tuyên bố “RESTRICTED bắt buộc xoay mỗi 30 ngày” hoặc “mỗi lần rotate là đã giảm toàn bộ blast radius”.

### 14.2. Rotation định kỳ khác ứng phó compromise

**Scheduled rotation** thường được lên kế hoạch và cho phép giai đoạn đọc dữ liệu cũ. **Compromise response** có thể đòi chặn principals/keys, đánh giá dữ liệu đã lộ, tạo key domain mới, re-encrypt có kiểm soát và xem các bản sao. Nếu một key bị nghi lộ, chỉ sinh version mới **không xử lý ciphertext cũ** mà attacker có thể đã giải mã.

### 14.3. Đặt kế hoạch migration và rollback có điều kiện

Key migration phải có:
1. Inventory objects/key versions/grants cần xử lý.
2. Kế hoạch **dry-run** và thứ tự theo rủi ro, tenant, dataset.
3. Kiểm tra quyền và label phiên bản trước khi đụng ciphertext.
4. Bảo đảm không dùng nonce sai khi tái mã hóa; dùng thư viện được duyệt.
5. Viết bản ciphertext/version mới atomically hoặc có cơ chế cutover.
6. Reconcile khả năng giải mã và integrity, đo thất bại.
7. Giới hạn quyền key cũ sau migration khi có thể.
8. Xử lý cache, replica, export và backup theo nghĩa vụ, không tự coi key cũ đã hết tồn tại.
9. Chỉ hủy key cũ khi chắc chắn **không còn dữ liệu hợp lệ cần phục hồi** bằng key đó và đã được phê duyệt.

### 14.4. Chi phí và khả dụng

Re-encrypt nhiều terabyte có thể tạo I/O lớn, chậm ứng dụng và tăng yêu cầu KMS. Kế hoạch cần **batch/rate limit, idempotency, maintenance window nếu cần, monitoring, preflight, recovery plan và test khôi phục**. Không lấy tốc độ làm lý do cho phép tất cả worker giải mã mọi tenant vô thời hạn.

## 15. Đổi classification label và đổi key domain

Đây là tình huống trung tâm của bài. **Thay nhãn không chỉ là đổi một chuỗi metadata** nếu policy khóa gắn chặt với mức bảo vệ.

### 15.1. Khi nâng nhãn

Một file Support đang INTERNAL được phát hiện chứa giấy tờ cá nhân, chuyển sang RESTRICTED:

1. **Ghi nguồn phát hiện**, phiên bản nội dung, owner và trạng thái review; nếu chưa chắc, chọn effective protection an toàn theo chính sách.
2. **Ngăn quyền mới** không phù hợp; cập nhật authorization ngay cả khi ciphertext migration chưa xong.
3. Xác định key domain hiện tại có **principal decrypt quá rộng** hay không.
4. Khi cần, tạo **domain/grants mới** và rewrap hoặc re-encrypt phù hợp; kiểm tra bản ciphertext/DEK cũ.
5. Invalidate **access cache, preview, CDN, signed link, RAG index, tool result cache, export tạm** theo khả năng.
6. Rà soát **người nhận cũ, service identities và grants**; thu hồi quyền không còn cần.
7. Quản lý snapshot/backups và các bản sao khác có key/version cũ theo lịch và restore safeguards.
8. Audit **policy, label version, key migration, kiểm chứng và giới hạn**; không log raw file/key.

### 15.2. Khi hạ nhãn

Từ RESTRICTED xuống CONFIDENTIAL/INTERNAL không nên tự động **decrypt và copy bản gốc sang key domain dễ truy cập hơn**. Cần quyết định có thẩm quyền về **nội dung thực tế, metadata ẩn, category, source lineage, purpose, người nhận và rủi ro suy luận**. Trong nhiều trường hợp nên **giữ bản gốc ở domain cũ** và tạo **bản redacted đã xác minh** dưới nhãn/domain mới với retention riêng.

### 15.3. Khi nhãn bị mâu thuẫn giữa các hệ thống

Nếu catalog ghi RESTRICTED nhưng object metadata ghi INTERNAL, không cho object tự định nghĩa policy thấp hơn. Cần **source of authority**, version và logic giải quyết xung đột; chưa giải quyết được thì chặn decrypt/share cho purpose không đủ bảo đảm, đưa review và cảnh báo. Một checksum/AEAD tag chỉ bảo vệ integrity trong phạm vi mã hóa, không xác định nhãn nào có thẩm quyền.

### 15.4. Key grants sau khi thay nhãn

Đổi nhãn ở catalog không tự gỡ grant KMS, session token, cached DEK hoặc credential của service đã giải mã trước đó. Policy phải có **propagation SLO, reconciliation và kiểm thử quyền cũ**; nếu cần chặn ngay phải biết rõ cơ chế thực tế của KMS, ứng dụng và nơi lưu.

## 16. Vòng đời quản lý khóa: từ tạo đến hủy

Key policy chỉ có ý nghĩa khi mô tả được **toàn bộ key lifecycle**, không chỉ trạng thái “đã bật encryption”.

| Giai đoạn | Kiểm soát quan trọng | Bằng chứng cần |
| --- | --- | --- |
| **Provision** | Định danh owner, purpose, domain, tenant/category và phân tách môi trường | Policy ID, change approval, key domain mapping |
| **Generate/import** | Sinh an toàn hoặc nhập theo quy trình được duyệt | Phương pháp tạo, nguồn, quyền, custody |
| **Activate** | Cấp đúng principal, action, context và thời điểm | IAM/KMS grants và negative test |
| **Use** | Encrypt/decrypt có authorization tại ứng dụng và không làm lộ key | Audit metadata, workload identity |
| **Monitor** | Phát hiện dùng key bất thường, grant drift, lỗi decrypt | Metrics, alert, access review |
| **Rotate/rekey** | Thay version/domain và di chuyển ciphertext đúng kế hoạch | Migration records, readback, kiểm chứng |
| **Suspend/disable** | Chặn sử dụng khi cần, cân nhắc ảnh hưởng nghiệp vụ | Runbook, impact, hành động khôi phục được duyệt |
| **Revoke grants** | Gỡ quyền của principal/tenant/purpose không còn hợp lệ | Entitlement reconciliation, cache tests |
| **Archive/retain** | Giữ khả năng giải mã bản hợp lệ trong khoảng cần thiết | Backup/DR mapping, key version inventory |
| **Destroy** | Hủy key material theo cơ chế và thẩm quyền phù hợp | Approval, destruction status và giới hạn chứng minh |

### 16.1. Đừng xóa key sớm hơn dữ liệu phải giữ

Nếu một hóa đơn cần tồn tại trong hồ sơ được giữ hợp lệ mà chỉ có thể giải mã bằng key K, hủy K sớm có thể làm mất bằng chứng hoặc gián đoạn phục hồi. Vì vậy **key retention và data retention có liên hệ nhưng không đồng nhất**. Cần ánh xạ **ciphertext versions → wrapped DEK → KEK/key version → backup/restore dependencies** trước khi hủy.

### 16.2. Đừng giữ key cũ vô thời hạn “để đề phòng”

Key version cũ có thể có lý do tồn tại trong giai đoạn migration, phục hồi hoặc hold; nhưng mỗi key cũ vẫn tạo một khả năng decrypt. Gắn **owner, thời hạn review, điều kiện kết thúc, phạm vi dữ liệu chưa di chuyển và lịch xử lý**; tránh key inventory tăng mãi mà không ai biết key nào còn phục vụ tài sản nào.

### 16.3. Imported key material và external key management

Khi tổ chức dùng **BYOK, HYOK, external key manager hoặc customer-managed key**, quy trình cần nêu **ai nắm vật liệu khóa, ai có thể backup/restore, cách rotation, quy tắc tắt/destroy và tác động nếu kết nối ngoài mất**. Đừng mặc định “customer-managed” nghĩa provider không bao giờ có khả năng xử lý plaintext; phụ thuộc kiến trúc dịch vụ và thời điểm dữ liệu được giải mã.

## 17. Crypto-erasure và retention: khả năng, giới hạn và bằng chứng

**Cryptographic erasure / crypto-shredding** là cách làm cho ciphertext không còn giải mã được bằng cách **hủy khả năng truy cập key material cần thiết**, trong những điều kiện kỹ thuật được đáp ứng. Nó có thể hỗ trợ xử lý hủy dữ liệu ở một số hệ thống, nhưng **không phải lời bảo đảm chung rằng tất cả bản sao đã bị xóa**.

Điều kiện phải đánh giá:
1. Ciphertext cần xóa có **key độc lập đủ hẹp**; hủy key không ảnh hưởng dữ liệu phải giữ.
2. Không còn bản plaintext trong **cache, log, download, email, index, AI prompt, archive, snapshot hay thiết bị** nằm ngoài phạm vi xử lý.
3. Không còn bản sao khác của **DEK plaintext, wrapped key dưới KEK khác, imported key material hoặc key backup** có thể phục hồi dữ liệu.
4. Hạ tầng KMS/HSM thực sự có **semantics destroy** phù hợp; disable key hoặc xóa alias không đồng nghĩa hủy material.
5. Có kế hoạch cho bản sao có thời gian giữ riêng hoặc **hold hợp lệ**; không hủy key làm mất dữ liệu cần giữ.
6. Có **phê duyệt, theo dõi và xác minh** kết quả, ghi giới hạn không thể chứng minh.
7. Nếu dùng kết hợp xóa object và key destruction, phải kiểm chứng cả hai luồng theo data map.

### 17.1. Ví dụ không đủ điều kiện

Một file tài liệu dùng DEK chung với 200 file khác. Xóa key sẽ làm mất cả 200 file; chỉ xóa **wrapped DEK của file mục tiêu** cũng chưa chắc đủ nếu còn wrapped copy ở backup, replica hoặc log. Không thể báo “cryptographic erase completed” chỉ sau một API xóa metadata.

### 17.2. Ví dụ có thể xem xét

Một object có DEK riêng, DEK được bảo vệ trong cấu trúc có quản lý version/copy rõ, không có bản giải mã ngoài phạm vi, và tất cả cơ chế phục hồi key đã được xem xét. Khi có quyết định hủy hợp lệ, có thể **xóa các key envelopes và key material có liên quan, xử lý các bản sao theo policy**. Dù vậy, báo cáo phải ghi **phạm vi đã xác minh và những nơi chưa xác nhận**, không suy việc hủy key tại một điểm có nghĩa mọi bit plaintext từng được chia sẻ đã biến mất.

## 18. KMS/HSM: kiểm soát quyền, availability và audit

Một key policy tốt giới hạn **principal nào thực hiện operation gì**, thay vì “service X được toàn quyền với tất cả key”.

| Operation | Quyền cần phân biệt |
| --- | --- |
| Create/import | Chỉ key provisioning principal được ủy quyền |
| Manage policy/grant | Key administrators được kiểm soát, không tùy ý cấp đọc data |
| Encrypt/wrap | Workload ghi có purpose/domain phù hợp |
| Decrypt/unwrap | Workload đọc đã qua ứng dụng xác thực và phân quyền |
| Rotate | Automation/role theo lịch và review |
| Disable | Incident/operations role với runbook rõ |
| Schedule destruction | Người có thẩm quyền, kiểm tra dependencies và thời gian |
| Read audit | Security/Compliance được phép, metadata tối thiểu |
| Recover/restore | DR role và quy trình kiểm soát chặt, kiểm thử định kỳ |

### 18.1. KMS logs không được mang raw dữ liệu

Log có thể ghi **key reference, action, workload identity, result, reason, timestamp, policy version** ở mức cần. Encryption context có thể được ghi trong audit và không được xem là bí mật. Không ghi plaintext DEK, raw key material, số định danh cá nhân, contents của tệp hoặc dữ liệu client truyền vào trường không an toàn. Quản lý quyền và retention của log KMS tương ứng sensitivity.

### 18.2. Quản lý outage

KMS không sẵn sàng có thể làm các dịch vụ đang cần encrypt/decrypt bị lỗi. Không mở “fallback key” hardcoded hoặc lưu plaintext vào storage để duy trì tính năng. Cân nhắc:
- Thiết kế HA và **độ khả dụng của hạ tầng khóa** phù hợp SLA.
- Cơ chế cache DEK/key handle **có giới hạn và đánh giá rủi ro**, không cache vô thời hạn hoặc chia sẻ xuyên tenant.
- Định nghĩa hành vi an toàn cho **read, write, audit, backup, batch** khi key không sẵn sàng.
- Retry/backoff có giới hạn, tránh tạo cơn bão request và ghi dữ liệu nhạy cảm vào DLQ/error.
- Đo thời gian gián đoạn, job backlog và khả năng khôi phục **không nới quyền decrypt**.
- Kiểm thử **vùng lỗi và DR**; không giả định key ở region khác có cùng identity/grant/context semantics.

### 18.3. HSM không thay bản đồ quyền

Một HSM giúp bảo vệ thao tác và key material theo kiến trúc hỗ trợ, nhưng **một ứng dụng dùng HSM với token quá quyền vẫn có thể decrypt data sai mục đích**. Cần application authorization, least privilege, logging tối thiểu và quản lý nơi plaintext được đưa tới.

## 19. Dữ liệu dẫn xuất và key policy kế thừa

Một bản dữ liệu mới không nhất thiết cùng category/key domain với nguồn, nhưng phải được **phân loại sau khi đánh giá nội dung và khả năng suy luận**.

| Bản dẫn xuất | Điểm cần xét | Không nên mặc định |
| --- | --- | --- |
| **Thumbnail/preview** | Có còn giấy tờ, mặt, EXIF, metadata? | Nhãn thấp chỉ vì kích thước nhỏ |
| **OCR/transcript** | Có thể tìm kiếm và copy PII dễ hơn bản ảnh | Không nhạy cảm vì “chỉ là text” |
| **Redacted PDF** | Text layer, revision, comment, embedded files đã bị loại thật chưa? | An toàn vì có khối đen |
| **BI aggregate** | Nhóm nhỏ, query liên tiếp có suy luận được không? | PUBLIC vì không có tên |
| **Vector embedding** | Metadata, chunk, khả năng liên kết và truy vấn | Vô danh vì không hiển thị rõ nội dung |
| **AI summary** | Có lặp PII, suy luận health/finance hoặc bằng chứng nhạy cảm không? | Hạ nhãn vì được model viết lại |
| **Masked display value** | Nguồn có còn raw PII? | Không còn cần key bảo vệ dữ liệu gốc |
| **Export CSV/ZIP** | Có raw field, metadata, nested data, người nhận mới? | Key của nguồn bảo vệ được file sau download |
| **Backup snapshot** | Chứa nhiều asset/domain và key version cũ | Có thể dùng một key dễ đọc cho mọi operator |

### 19.1. Khi bản dẫn xuất được phép hạ nhãn

Ví dụ một file RESTRICTED đã được xử lý thành **bảng thống kê được kiểm chứng không làm lộ nhóm nhỏ**, đáp ứng mục đích và thẩm quyền hạ nhãn. Bản phát hành có thể dùng key domain phù hợp nhãn mới; tuy vậy **bản gốc, bản OCR thô và data mapping** vẫn phải ở domain/retention của chúng. Quyết định hạ nhãn cần record/version, người phê duyệt và **verification của phép biến đổi**, không chỉ gọi lại API KMS.

### 19.2. Key domain phải theo actual data exposure

Một index search có label metadata INTERNAL nhưng giữ full text từ tài liệu RESTRICTED có thể khiến IAM cho search service decrypt nhiều hơn dự kiến. Chính sách phải kiểm tra **nội dung thực, category và người nhận của index**; một service dùng search nên nhận **snippet được phép** thay vì quyền decrypt cả kho nguồn.

## 20. Key policy cho các lớp lưu trữ và vận chuyển

Mỗi nền tảng có đặc tính key management khác nhau. Bảng sau giúp chỉ ra **điểm phải kiểm tra**, không đưa ra giả định một cấu hình cloud duy nhất.

| Hệ thống | Biện pháp có thể dùng | Điểm kiểm soát không được bỏ qua |
| --- | --- | --- |
| **Database/volume** | Disk/TDE/volume encryption với managed key | DBA/service đọc plaintext sau decrypt, field/row permissions |
| **Sensitive fields** | Application-level AEAD và KEK/DEK domain hẹp | Nơi plaintext xuất hiện, query/index, nonce/metadata |
| **Object storage** | Server-side encryption + object IAM; client/app encryption khi cần | Bucket policies, versions, signed URL, replica, context |
| **Message broker** | Encryption at rest/TLS, topic/consumer ACL, field minimization | Broker vẫn có payload, headers/DLQ/replay, consumer rights |
| **Cache** | Encryption/volume protection khi phù hợp, short TTL | Cache chứa decrypted data, tenant isolation, invalidation |
| **Log/APM** | Encryption + restricted IAM/retention | Không thu raw PII/secret ngay từ đầu |
| **Search/vector index** | Encrypted storage, access per tenant/index, key domain | ACL trước truy xuất, chunk/meta/version và xóa |
| **Data warehouse** | Dataset/key boundary, query identity và export restrictions | Row/field scope, nhóm nhỏ, query result cache |
| **Backup/DR** | Backup encryption, key custody và DR grants | Khả năng restore, key version, xóa/thu hồi sau restore |
| **Mobile/offline** | Device-encrypted storage/secure key APIs khi hỗ trợ | Plaintext trên thiết bị, sync, screenshot, revoke |
| **Partner transfer** | Protected transport/object, recipient-specific controls | Người nhận có quyền, sử dụng/retention ngoài tổ chức |

### 20.1. Server-side encryption và application-side encryption khác nhau

**SSE** ở storage bảo vệ byte trong hệ thống lưu trữ theo mô hình và cấu hình dịch vụ, nhưng một ứng dụng có quyền GET có thể nhận plaintext từ storage. **Application-side/client-side encryption** có thể khiến storage không đọc nội dung nếu key nằm ngoài scope của storage, nhưng tăng trách nhiệm key custody, tìm kiếm, chia sẻ, khả năng phục hồi và việc gửi dữ liệu tới consumer được phép.

Không tự coi client-side encryption là **end-to-end encryption** nếu key được quản lý bởi server hoặc server có khả năng giải mã trong luồng hoạt động. Phải mô tả chính xác **ai có khả năng truy cập plaintext**.

### 20.2. TLS và kênh vận chuyển

Mã hóa at rest không bảo vệ byte khi truyền giữa service. Các kênh cần **TLS với cấu hình còn được hỗ trợ và xác thực peer phù hợp**; mTLS có thể hữu ích cho service identity nếu triển khai đúng. Không nên truyền DEK, token hoặc payload nhạy cảm qua plaintext HTTP hoặc ghi chúng vào URL/analytics. Tuy nhiên TLS không tự xác minh người nhận có quyền dùng dữ liệu; vẫn cần policy và record scope.

### 20.3. Key policy cho event có nhiều subscriber

Nếu một topic chứa cả INTERNAL và RESTRICTED, key chung giải mã ở broker có thể đồng nghĩa **mọi consumer được phép subscribe nhìn thấy payload**. Thiết kế tốt hơn là **tách topic/payload theo purpose, chỉ gửi reference hoặc bản tối thiểu**, và bảo vệ trường nhạy cảm ở lớp phù hợp nếu thực sự cần. Mã hóa trường không thay consumer authorization hoặc retention.

## 21. Backup, restore và dependency của khóa

Backup encryption là cần thiết nhưng có thể thành điểm làm mất dữ liệu nếu **key material hoặc quyền restore không còn**.

### 21.1. Key inventory cho khôi phục

Đối với mỗi tập backup cần xác định:
- Backup ID/chain, thời kỳ và data classes/labels chứa trong đó.
- Key domain, wrapped DEK và KEK/key versions cần để giải mã.
- Mô hình giữ/khôi phục key tương thích thời gian giữ backup.
- DR principals có quyền **restore khi được ủy quyền**, không mặc nhiên decrypt để khai thác dữ liệu.
- Vùng/cluster/tenant đích và cơ chế không tạo quyền rộng hơn production.
- Quy trình **reapply deletion, corrections, current label và revoked access** sau khi restore.
- Bằng chứng thử restore định kỳ, including key-access failures và conflict resolution.

### 21.2. Không hủy key trước khi xử lý bản hợp lệ còn cần giữ

Một key cũ có thể đang bảo vệ bản snapshot cần cho điều tra hoặc phục hồi hợp lệ. Khi muốn destroy key, chạy **dependency analysis**, xem nghĩa vụ hold/retention, trạng thái migration và khả năng giải mã bản cuối; chỉ thực hiện với approval cần thiết. Đừng giữ key cũ vô hạn nhưng cũng đừng đặt lịch hủy máy móc theo nhãn.

### 21.3. Restore có thể hồi sinh quyền cũ

Snapshot cũ có thể chứa file trước khi nâng nhãn hoặc dữ liệu đã xóa hợp lệ. Trước khi mở truy cập cho user, phải **đối chiếu với registry/ledger hiện hành**, cập nhật ACL, nhãn, purpose, bản xóa/sửa và chỉ cấp key grants đủ cho các tác vụ phục hồi. KMS decrypt thành công là điều kiện kỹ thuật, **không có nghĩa nên phát dữ liệu đó cho consumer**.

## 22. Logs, metrics, key audit và khả năng quan sát

Audit có ích để phát hiện **dịch vụ nào đang dùng key, tần suất giải mã tăng, grants đổi và khi nào một domain bất ngờ được truy cập**. Nhưng log không được tạo bản sao key material hoặc payload.

| Sự kiện | Metadata có thể ghi | Không nên ghi |
| --- | --- | --- |
| Key provision/rotation | Key ref, owner, policy version, outcome, approver ref | Raw/imported key bytes |
| Key grant change | Principal ref, operation scope, effective time, change ID | Token/credential hoặc nội dung dữ liệu |
| Encrypt/decrypt | Asset ref, domain, action, timestamp, success/failure | DEK plaintext, raw request/ciphertext nếu không cần |
| Context mismatch | Policy rule, mismatch code, request ref | Context có PII, full raw filename |
| Denied decrypt | Safe subject/asset ref, reason category | Tên khách, địa chỉ, tài liệu, token |
| Key disable/destroy | Reason, authority, dependency check, outcome | Key backup secret hoặc access credential |
| Migration | Old/new safe refs, batch count, verification status | Full plaintext hoặc DEK |
| Recovery | DR case, key versions needed, restore result | Raw dữ liệu khôi phục trong log |

**Audit metadata vẫn có thể liên kết với một cá nhân** hoặc tiết lộ domain nhạy cảm. Giới hạn IAM, mục đích, thời hạn giữ và người đọc; nếu key alias được đặt theo tên khách hàng/tài liệu, log có thể làm lộ ngay tên. Ưu tiên **opaque references** và không viết nguyên encryption context có thông tin nhạy cảm.

### 22.1. Phát hiện bất thường

Có thể theo dõi:
- Decrypt tăng đột biến theo workload/key domain.
- Cross-tenant key access attempt hoặc context mismatch.
- Service mới bắt đầu dùng key RESTRICTED.
- Grants với wildcard/all-principals hoặc policy mới mở rộng quyền bất thường.
- Rotation/migration thất bại, readback mismatch hoặc backlog lớn.
- Sử dụng key version không còn thuộc migration plan.
- KMS deny/error, latency và outage ảnh hưởng tác vụ hợp lệ.
- Bản sao/backup dùng key nằm ngoài inventory.

**Số lần decrypt tăng không tự chứng minh lộ dữ liệu**; có thể do batch/retry hợp lệ. Cần phân tích với asset scope, task, approvals và đặc điểm mùa vụ, tránh tự động vô hiệu key quan trọng mà không đánh giá tác động.

## 23. Key policy YAML: minh họa triển khai theo label

Mẫu sau là **policy-as-code giả định**, không phải cú pháp của bất kỳ KMS cụ thể nào. Key ID, registry reference, owner và nhãn đều là dữ liệu minh họa.

~~~yaml
policy_id: commerce-classification-key-policy-v3
version: 3
state: APPROVED_POLICY
data_governance_owner: commerce-data-owner
key_management_owner: enterprise-key-management
security_review_ref: reviewed-crypto-boundary-v3
purpose_registry_ref: trusted-processing-purpose-registry
label_registry_ref: trusted-classification-catalog
tenant_registry_ref: trusted-identity-and-tenant-service

defaults:
  missing_verified_label: REVIEW_REQUIRED
  missing_category_or_owner: REVIEW_REQUIRED
  missing_purpose: DENY
  untrusted_client_key_alias: IGNORE
  key_policy_unavailable: DENY_AND_ALERT
  cross_tenant_access: DENY
  broad_decrypt_fallback: DISABLED

cryptographic_profile:
  approved_profile_ref: organization-approved-aead-profile
  rng_source: approved-cryptographic-rng
  encryption_context:
    trusted_references_only: true
    prohibited_sensitive_values: true
  require_aead_integrity_verification: true
  key_material_in_logs: DENY
  plaintext_cache: bounded_if_explicitly_reviewed

key_domains:
  - domain_id: internal-operations
    labels:
      - INTERNAL
    categories:
      - non_sensitive_operations
    boundary: application_and_environment
    kek_ref: kms-key-internal-operations
    encrypt_principals:
      - approved-internal-writer-service
    decrypt_principals:
      - approved-internal-reader-service
    permissions:
      require_application_authorization: true

  - domain_id: delivery-contact
    labels:
      - CONFIDENTIAL
    categories:
      - personal_contact
      - delivery_address
    boundary: tenant_and_delivery_purpose
    kek_ref: kms-key-delivery-contact
    dek_scope: per_approved_object
    encrypt_principals:
      - approved-shipment-writer
    decrypt_principals:
      - approved-assigned-delivery-contact-service
    permissions:
      require_tenant_and_shipment_relationship: true
      require_current_task_purpose: true
      allow_bulk_decrypt: false

  - domain_id: restricted-evidence
    labels:
      - RESTRICTED
    categories:
      - identity_document
      - sensitive_unstructured_content
    boundary: restricted_case_compartment
    kek_ref: kms-key-restricted-evidence
    dek_scope: per_approved_object
    decrypt_principals:
      - approved-evidence-review-workload
    permissions:
      require_case_specific_authorization: true
      require_managed_processing_channel: true
      prohibit_direct_analytics_decrypt: true
      prohibit_unapproved_ai_input: true
      prohibit_public_download: true

  - domain_id: secret-management
    labels:
      - RESTRICTED
    categories:
      - authentication_secret
    boundary: dedicated_secret_manager
    access_policy_ref: approved-service-secret-identity-policy
    prohibit_normal_event_payload: true
    prohibit_prompt_and_debug_log: true

operations:
  rotate:
    schedule_ref: approved-key-risk-and-rotation-schedule
    require_version_inventory: true
    require_recovery_test: true
  migrate_on_label_change:
    block_unapproved_new_decrypt: true
    validate_new_key_domain: true
    rewrap_or_reencrypt_by_reviewed_plan: true
    reconcile_old_grants_and_caches: true
  on_compromise:
    incident_runbook_ref: reviewed-key-incident-runbook
    require_copy_and_plaintext_exposure_assessment: true
  on_destroy:
    authorized_approval: required
    verify_backup_and_hold_dependencies: true
    require_final_disposition_evidence: true

derived_data:
  classify_by_actual_content_and_linkability: true
  allow_declassification_only_by_approved_process: true
  no_implicit_public_label_for_embedding: true
  no_unreviewed_shared_kek_for_cross_tenant_index: true

downstream:
  - storage_ciphertext_and_object_versions
  - cache_and_search_index
  - authorized_message_consumers
  - approved_ai_and_export_pipeline
  - encrypted_backup_and_recovery
  - approved_external_recipients

evidence:
  metadata_only:
    - asset_safe_ref
    - effective_label_version
    - key_policy_version
    - key_domain_ref
    - action
    - outcome
    - migration_or_incident_ref
  prohibited:
    - plaintext_data_key
    - raw_personal_identifier
    - access_token
    - raw_file_content

review_triggers:
  - new_classification_or_data_category
  - label_upgrade_or_declassification
  - new_tenant_or_recipient
  - new_key_grant_or_decrypt_principal
  - new_ai_model_tool_or_vector_index
  - changed_provider_region_or_kms_semantics
  - changed_retention_hold_or_backup
  - suspected_key_compromise
~~~

### 23.1. Những điều policy YAML không tự chứng minh

- Cụm `APPROVED_POLICY`, `reviewed-` và `approved-` là **tên minh họa**, phải kiểm tra decision record/registry thật trước khi dùng.
- `boundary: tenant_and_delivery_purpose` chỉ mô tả ý định; phải kiểm tra **IAM/grants/key aliases thực tế** có cưỡng chế tenant/purpose theo cơ chế khả dụng hay không.
- `dek_scope: per_approved_object` cần thiết kế metadata, wrapped DEK, version và lifecycle cụ thể.
- `key_material_in_logs: DENY` cần **code scan, integration tests và kiểm tra exception path**, không chỉ đặt cấu hình.
- `require_aead_integrity_verification` cần library đáng tin và test tamper/nonce/tag, không là một lệnh gọi KMS chung.
- KMS có thể không hiểu hoặc không hỗ trợ một trường policy nào trong YAML; phải **dịch sang cấu hình runtime có kiểm chứng**, không triển khai cờ giả.

## 24. Mã giả thực thi khi đổi nhãn và chuyển key domain

Đây là luồng minh họa về **review, rewrap/re-encryption và thu hồi grant**, không mô tả một giao dịch phân tán hoàn chỉnh.

~~~python
def plan_key_domain_transition(asset_ref, requested_label, services):
    asset = services.catalog.load_current(asset_ref)
    if asset is None or asset.deleted:
        return {"decision": "REVIEW", "reason": "asset_unavailable"}

    label_change = services.classification.trusted_review_result(
        asset_ref, requested_label
    )
    if not label_change.approved_or_provisionally_restricted:
        return {"decision": "REVIEW", "reason": "label_not_verified"}

    current = services.key_inventory.current_envelope_metadata(asset)
    target = services.key_policy.key_domain_for(
        asset=asset,
        label=label_change.effective_label,
        category_tags=asset.category_tags,
    )
    if target is None:
        return {"decision": "DENY", "reason": "target_key_policy_missing"}

    services.authorization.restrict_new_access_for_transition(
        asset_ref, label_change.effective_label
    )
    plan = services.crypto_migration.build_versioned_plan(
        asset=asset,
        current_envelope=current,
        target_domain=target,
        label_version=label_change.version,
        include_derived_copies=True,
    )
    if not services.migration_guard.safely_approved(plan):
        return {"decision": "REVIEW", "reason": "migration_not_approved"}

    return {
        "decision": "MIGRATE",
        "asset_version": asset.version,
        "plan_ref": plan.safe_reference,
    }


def execute_key_transition(plan_ref, services):
    plan = services.crypto_migration.load_approved(plan_ref)
    if not services.migration_guard.revalidate_asset_label_hold_and_key(
        plan
    ):
        return {"status": "REVIEW", "reason": "state_changed"}

    job = services.crypto_migration.idempotent_job(plan)
    services.crypto_migration.execute_under_scoped_identity(job)
    verification = services.crypto_migration.verify_new_ciphertext(
        job, expected_key_domain=plan.target_domain
    )
    if not verification.passed:
        services.incident.raise_restricted_migration_failure(job.safe_ref)
        return {"status": "FAILED", "reason": "verification_failed"}

    services.authorization.invalidate_old_access_decisions(plan.asset_ref)
    services.key_grants.review_and_revoke_no_longer_needed(job)
    return {"status": "MIGRATED_VERIFIED", "job_ref": job.safe_ref}
~~~

### 24.1. Vì sao không tự “đổi KEK” bằng cách sửa key ID?

Một wrapped DEK được bảo vệ dưới key cũ; sửa trường `key_ref` trong metadata **không biến nó thành bản được wrap bằng key mới**. Cần thao tác rewrap qua cơ chế đúng hoặc re-encrypt dữ liệu, sau đó kiểm tra khả năng decrypt bằng đúng key/context mới. Nếu dựa vào key material cũ mà chưa migrate object/replica hoặc backup hợp lệ, thu hồi quá sớm có thể gây mất dữ liệu.

### 24.2. Trạng thái migration cần phản ánh đúng thực tế

Các trạng thái hữu ích: **PLANNED, RESTRICTED_FOR_MIGRATION, RUNNING, PARTIALLY_MIGRATED, VERIFIED, FAILED, ROLLBACK_REVIEW, OLD_KEY_DECOMMISSION_PENDING**. Một job báo thành công không chứng minh cache/index và downstream đã ngừng dùng key cũ. Phải có **verification per storage copy và reconciliation**.

## 25. Threat modeling: những lỗi key policy thường gặp

| Rủi ro | Kịch bản | Kiểm soát |
| --- | --- | --- |
| **Shared decrypt privilege** | Một service quyền rộng giải mã mọi tenant | Domain/grant hẹp, workload identity, API authz |
| **Key alias spoofing** | Client chọn key khác qua query parameter | Trusted registry mapping và deny input |
| **Label spoofing** | Client sửa PUBLIC để dùng key dễ truy cập | Verified effective label và version |
| **Cross-tenant context confusion** | Service unwrap key với tenant_ref tùy ý | Source-bound context và IAM/grants |
| **Key admin can self-grant decrypt** | Admin cấp quyền tự đọc dữ liệu | Separation of duties, approval, audit |
| **DEK in logs** | Exception ghi nguyên response từ KMS | Sanitization, secret masking và negative test |
| **Nonce reuse** | Mã hóa AEAD dùng lại nonce với cùng key | Library được duyệt, state/random rules đúng |
| **Unauthenticated cipher mode** | Bit flip làm thay đổi dữ liệu không bị phát hiện | AEAD và tag verification |
| **Cryptographic downgrade** | Chuyển algorithm/profile xuống cơ chế không duyệt | Versioned crypto policy, allowlist |
| **Insecure random key** | Key sinh từ thời gian hoặc ID dễ đoán | CSPRNG/KMS chuẩn |
| **Cached plaintext after revoke** | Role bị thu hồi nhưng cache trả dữ liệu cũ | Cache isolation, TTL, invalidation, revalidation |
| **Stale wrapped DEK** | Key domain đổi nhưng object vẫn unwrap bằng grant cũ | Migration inventory, revoke sau verify |
| **Backups with legacy key** | Key cũ hủy trước khi restore test | Dependency graph, recovery test |
| **Misleading crypto erase** | DEK chung hoặc còn backup key/plaintext | Đánh giá copy/key scope và bằng chứng |
| **Metadata leakage** | Key alias/Encryption context mang email | Opaque refs, kiểm tra log và storage path |
| **Unapproved reclassification** | Scanner false negative hạ nhãn, rewrap sang domain dễ truy cập | Authority/review và nội dung thực |
| **AI tool overreach** | Agent yêu cầu decrypt full hồ sơ | Tool gateway, field projection, purpose |
| **Backup permission rollback** | Restore ACL/key grants cũ | Reapply current access/deletion ledger |
| **KMS outage insecure fallback** | Service lưu plaintext để không gián đoạn | Fail-safe, resilience và circuit breaker |
| **Partner copy outside control** | File decrypt rồi gửi người nhận không có hợp đồng | Recipient policy, minimize, lifecycle |
| **Secret copied to normal KMS data path** | Credential đưa vào prompt hoặc queue dù đã encrypt lúc lưu | Secret manager, không truyền dữ liệu thừa |
| **Insider key misuse** | Workload decrypt tăng bất thường ngoài tác vụ | Least privilege, audit, monitoring, break-glass hẹp |

### 25.1. Threat boundary quan trọng hơn tên thuật toán

Không nên đánh giá một luồng chỉ bằng “dùng AES-256”. Hãy hỏi **khóa ở đâu, ai tạo và dùng, ciphertext có được xác thực, plaintext xuất hiện ở đâu, service có thể vượt tenant không, key cũ được giữ bao lâu, có bản sao ngoài data map không**. Một cấu hình thuật toán mạnh với key grants quá rộng vẫn tạo rủi ro lớn.

### 25.2. Dùng thư viện đã được kiểm định/phê duyệt

Mã ví dụ không nhằm khuyến khích tự viết primitive, tùy biến mode, tự tạo nonce/IV thiếu kiểm soát hoặc bỏ qua tag. Tổ chức cần xác định **crypto profile được duyệt**, các yêu cầu kỹ thuật cập nhật theo hệ thống triển khai và dùng thư viện đáng tin với test/security review.

## 26. Bộ positive và negative tests end-to-end

| Test | Kỳ vọng |
| --- | --- |
| User đúng tenant, đúng hồ sơ và purpose được phê duyệt | Được đọc đúng field qua key domain phù hợp |
| User đúng role nhưng record thuộc tenant khác | DENY trước unwrap; không lộ key/metadata |
| Client gửi `classification=INTERNAL` cho file RESTRICTED | Server dùng nhãn có hiệu lực từ catalog |
| Client gửi `key_alias` tự chọn | Không thể yêu cầu unwrap qua key không được phép |
| Service BI gọi decrypt trên key identity-document | KMS grant/domain chặn, audit reason tối thiểu |
| Application thiếu purpose hợp lệ | DENY dù workload có quyền KMS tương ứng |
| Label chưa xác minh | REVIEW_REQUIRED hoặc fail-safe theo policy; không auto-public |
| Record chứa category authentication_secret | Không được xuất qua event/prompt/log thông thường |
| Hai tenant có key/grants khác nhau | Principal tenant A không dùng key của tenant B |
| Key domain dùng chung nhưng user sai record | PEP vẫn DENY; KMS ALLOW không vượt object authz |
| Wrapped DEK có encryption context sai tenant | Unwrap/validation thất bại theo thiết kế |
| AEAD tag/ciphertext bị sửa | Decrypt phải thất bại, không trả plaintext |
| Ciphertext version khác asset hiện hành | Xử lý version/migration; không cấp dữ liệu cũ trái quyền |
| KMS trả lỗi/timeout | Không có plaintext fallback, có cảnh báo |
| DEK/cipher material xuất hiện trong error log | Test FAIL, loại thông tin nhạy cảm khỏi log |
| Metadata encryption context chứa số điện thoại | Review/test phát hiện và chặn trước runtime |
| Rotate KEK theo lịch | Bản mới dùng version mới; bản cũ đọc theo migration policy |
| Rewrap chưa hoàn tất nhưng key cũ bị disable | Job/runbook ngăn làm mất dữ liệu hợp lệ |
| Re-encrypt object RESTRICTED | Check AAD, version, integrity và grants domain mới |
| Hạ nhãn không được duyệt | Không chuyển bản gốc sang domain kém hạn chế |
| Nâng nhãn từ INTERNAL lên RESTRICTED | Quyền cũ bị hạn chế và migration được theo dõi |
| Grant bị thu hồi giữa một export job | Kiểm tra lại trước delivery theo policy |
| Một signed URL còn hiệu lực sau revoke | Test và ghi giới hạn thực tế, không tự hứa revoke tức thì |
| DEK dùng chung nhiều object, yêu cầu crypto erase một object | Không phá key ảnh hưởng object khác; REVIEW |
| Key destroy có backup còn cần giữ | Chặn/đưa review theo dependency |
| Backup restore với key version cũ | Phục hồi được bản phải giữ, nhưng áp ACL/label/xóa mới |
| Search vector của tài liệu đã xóa vẫn query được | Deletion/retention test phát hiện và xử lý |
| AI tool yêu cầu giải mã vượt field/record | Tool gateway và service policy từ chối |
| CDC/event mới xuất raw data sang consumer khác | Contract/recipient policy chặn, dù storage dùng encryption |
| Operator debug log chứa plaintext sau decrypt | Test phát hiện, bảo vệ observability |
| Staging dùng key hoặc raw data production không được duyệt | Ngăn/cách ly; synthetic data mặc định |
| DR principal dùng key ngoài case được duyệt | DENY, audit và cảnh báo |
| Import key mới không có recovery plan | Không cho sử dụng với dữ liệu cần phục hồi dài hạn |

### 26.1. Kiểm tra khả năng vận hành song song

Chạy positive tests cho **ghi và đọc hợp lệ, migration phiên bản, backup restore, read khi KMS có độ trễ, batch xử lý file lớn và sử dụng offline khi được phép**. Nếu policy khiến hệ thống không thể giải mã hồ sơ đang phải giữ hoặc chặn quy trình hợp lệ quá lâu, đó là lỗi thiết kế cần khắc phục có kiểm soát, không nên mở service account “read all” để giải quyết tạm thời.

### 26.2. Kiểm tra chính sách chứ không chỉ thuật toán

Một unit test AEAD encrypt/decrypt PASS chỉ chứng minh một đoạn crypto hoạt động. Phải có tests **PDP/PEP, trusted metadata, grant enforcement, context binding, key selection, label migration, pipeline plaintext, signed link, cache và restore**. Lỗi quyền thường xuất hiện **ngoài** hàm mã hóa.

## 27. Chỉ số đánh giá Key policy theo label

| Metric | Cách đo | Cạm bẫy |
| --- | --- | --- |
| **Label-to-key-policy coverage** | Asset/record class có verified label và domain mapping / tổng asset cần | Mapping có thể sai scope/tenant |
| **Key grant least-privilege coverage** | Principal grants đã review phù hợp / tổng grants thuộc scope | Role ít không đồng nghĩa field/record đúng |
| **Cross-tenant decrypt denials** | Negative tests sai tenant bị từ chối / tổng test | Cần test trực tiếp KMS và API/tool |
| **Effective key boundary** | Số tenant/record classes mà một compromised principal có thể decrypt | Đòi mô hình quyền thực tế, không chỉ số key |
| **Rotation/migration completion** | Objects đã verify ở domain mới / objects phải chuyển | Key version mới không chứng minh tất cả data đã rekey |
| **Legacy-key dependency backlog** | Object/backup hợp lệ còn phụ thuộc key cũ | Không hủy trước khi có phương án |
| **Unreviewed grant aging** | Grants quá hạn review hoặc scope không rõ | Grant tồn tại chưa chắc đã được dùng |
| **Context mismatch trend** | Lỗi AAD/context theo use case/principal | Có thể do bug/migration chứ không chỉ tấn công |
| **KMS encrypt/decrypt error rate** | Lỗi, latency p95/p99, retry theo service | Không mở quyền khi KMS chậm |
| **Key incident response time** | Từ phát hiện đến hạn quyền và xử lý copy | Disable key không đồng nghĩa loại mọi plaintext |
| **Plaintext copy footprint** | Điểm chứa raw data sau decrypt, kèm purpose | Encryption at rest không giảm số copy |
| **Sensitive key audit leakage** | Số sự kiện có token/DEK/context PII | Không phát hiện không chứng minh mọi log sạch |
| **Restore-key compatibility** | Restore drill vượt qua key/version/ACL/deletion check | Phải thử snapshot cũ và hold |
| **Authorized task completion** | Công việc hợp lệ hoàn thành cùng bảo mật | Deny tất cả có thể “an toàn” nhưng sai nhiệm vụ |

### 27.1. Ví dụ đếm coverage minh họa

Một kho chứa **250** nhóm asset cần policy khóa. Có **225** nhóm được ánh xạ tới key domain đã review; coverage tài liệu là **225/250 = 90%**. Tuy nhiên **25 nhóm chưa được xét** có thể gồm attachment RESTRICTED. Mặt khác, trong 225 nhóm đã ánh xạ có thể tồn tại **một service vẫn decrypt toàn tenant**. Vì vậy cần đo **verified grants và runtime authorization**, không suy tỷ lệ coverage thành tỷ lệ an toàn.

### 27.2. KPI không được khuyến khích tạo khóa bừa bãi

Đếm “số lượng KMS keys càng nhiều càng tốt” dễ gây tăng chi phí, nguy cơ mất key và phức tạp khôi phục. Mục tiêu là **giảm blast radius có căn cứ, đúng quyền, có khả năng khôi phục và chứng minh lifecycle**, không tối đa số key.

## 28. Governance: ai quyết định key policy và ai thực thi?

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Quyết định tài sản, nhãn và phạm vi sử dụng/chia sẻ trong thẩm quyền |
| **Data steward** | Inventory, classification metadata, lineage và derived content |
| **Security/Cryptography architect** | Threat model, key boundary, crypto profile và key policy |
| **KMS/HSM owner** | Provision, grants, rotation, disable/destroy và audit |
| **IAM owner** | Workload identity, role, token, trust boundaries |
| **Application/API team** | Authorization người–record–purpose, projection và context đúng |
| **Data/AI team** | Key scope cho index/embedding/tool, tránh raw data thừa |
| **Platform/Storage team** | SSE, database encryption, object versions, backups, DR |
| **Privacy/Legal/Records** | Điều kiện xử lý, retention, holds, quyền, nghĩa vụ và review |
| **SRE/Operations** | Availability, KMS monitoring, safe failure, restore tests |
| **Incident response** | Triaging key compromise, containment, evidence và thông báo khi cần |
| **Partner/processor owner** | Điều kiện nhận, decrypt, retention, deletion và thỏa thuận với bên ngoài |

### 28.1. Review triggers

Rà soát lại khi:
- Thêm loại dữ liệu, trường, tài liệu, category nhạy cảm hoặc đổi nhãn.
- Thêm **tenant, product, region, SaaS provider hoặc đường export/AI**.
- Thay **key custody, KMS/HSM, key grants, crypto profile, DEK granularity**.
- Thay service account, quyền admin, IAM, cơ chế break-glass hoặc token delegation.
- Chuyển từ SSE sang application-side encryption hoặc ngược lại.
- Bổ sung **vector store, OCR, AI cache, pipeline fine-tuning** hoặc bản sao lưu mới.
- Có yêu cầu xóa, legal hold, retention mới hoặc backup/restore architecture thay đổi.
- Có rò key, plaintext log, cross-tenant decrypt hoặc migration thất bại.
- Hạ nhãn để phát hành hoặc thay recipient đã được phép.

### 28.2. Policy approval khác triển khai kỹ thuật

Phân biệt **POLICY_APPROVED** (quy tắc được duyệt), **KEY_GRANTS_DEPLOYED** (IAM/KMS thực sự đã áp), **DATA_MIGRATED_VERIFIED** (ciphertext đã được chuyển/kiểm chứng) và **OLD_KEY_RETIRED** (các phụ thuộc hợp lệ và quyền cũ đã được xử lý). Không dùng một cờ “encrypted=true” để đại diện cho cả bốn.

## 29. Case study: một key cho toàn bộ dữ liệu khách hàng

**Bối cảnh.** Một nền tảng giao nhận có CustomerService, ShipmentService, Support, Finance, Object Storage, Broker, AI assistant và Backup. Trên danh nghĩa, dữ liệu được gắn nhãn INTERNAL, CONFIDENTIAL hoặc RESTRICTED. Tuy nhiên đội Platform dùng **một KEK chung** và cấp một service account quyền decrypt cho tất cả ứng dụng. Ảnh giấy tờ upload ban đầu được gắn INTERNAL, sau đó scanner phát hiện khả năng chứa tài liệu định danh và nâng RESTRICTED nhưng không chuyển key domain. Object store có signed URL hiệu lực dài và cache CDN không invalidate khi nhãn đổi. Broker phát nguyên CustomerEntity; AI index, log debug và staging giữ bản raw. Khi thử rotation, nhóm vận hành tạo key version mới rồi định hủy bản cũ ngay dù backup vẫn phụ thuộc. Một vendor debug được cấp quyền KMS decrypt chung để điều tra lỗi.

### 29.1. Xác định lỗ hổng

| Hạng mục | Vấn đề | Hướng giải quyết |
| --- | --- | --- |
| **Key domain** | Một principal decrypt mọi lớp/tenant | Phân tách theo compartment/use case và grants hẹp |
| **Classification** | Label tăng nhưng khả năng decrypt cũ không đổi | Hạn truy cập ngay, rewrap/re-encrypt theo review |
| **Object delivery** | Link/cached preview còn tồn tại sau nhãn tăng | Kiểm soát URL/proxy, TTL, invalidation và hậu kiểm |
| **Event** | Full CustomerEntity tới mọi subscriber | DTO tối thiểu theo purpose, không dùng encryption thay authorization |
| **AI/index** | Dữ liệu thô được nhân bản, index ngoài scope | RAG ACL, input minimization, label/retention cho derived data |
| **Logging/test** | Plaintext ngoài source store | Metadata-only log, synthetic fixtures, xử lý bản cũ |
| **Key rotation** | Tạo version mới được hiểu là hoàn tất migration | Dependency inventory, verify data còn dùng old key |
| **Backup** | Nguy cơ mất khả năng restore khi key cũ bị hủy | Giữ key theo dependency, DR tests, retire sau approval |
| **Vendor** | Debug service có KMS decrypt all | Dùng trace giảm dữ liệu, case-bound break-glass khi cần |
| **Retention** | Key và data được giữ theo nhãn chung | Retention theo purpose/record class, crypto-erasure có điều kiện |

### 29.2. Thiết kế lại theo từng bước

1. **Lập data map** cho source, object, message, cache, index, AI, export, log, staging, backup và đối tác.
2. Xác minh **effective label/category** và source version của từng loại asset; xử lý UNKNOWN theo chế độ an toàn.
3. Định nghĩa **key domains** cho delivery contact, financial evidence, restricted documents và secret management dựa trên risk boundary.
4. Tách **IAM và grants**: API theo use case, data readers theo record; key administrators không tự decrypt.
5. Tạo **envelope encryption** với DEK scope phù hợp, KEK/domain theo policy và context từ trusted metadata.
6. Với file chuyển RESTRICTED, **chặn quyền cũ**, triển khai migration có verify, xử lý cache/URLs/AI index và grants đã cấp.
7. Giảm **message payload**, loại PII khỏi log/trace, dùng synthetic data cho test, quản lý derived copies.
8. Đánh giá **backups/key version dependencies** trước rotation/rekey và hủy key cũ.
9. Kiểm thử **cross-tenant access, label spoof, context mismatch, signed link, KMS outage và restore**.
10. Vận hành dashboard về **grant drift, migration backlog, plaintext copies, policy coverage, KMS availability và data deletion evidence**.

### 29.3. Điểm quan trọng trong quyết định

Không nhất thiết phải tạo một key mới cho **mỗi record** nếu điều đó làm hệ thống không khôi phục được hoặc tạo chi phí không tương xứng. Nhưng phải chứng minh rằng **blast radius, người decrypt, tenant, purpose, category và copy lifecycle** ở mức chấp nhận được. Mỗi lựa chọn cần mô tả **rủi ro còn lại** và khả năng xử lý nếu một service account bị xâm nhập.

## 30. Bài tập thực hành và đáp án định hướng

### 30.1. Đề bài

Một công ty có bốn asset:
- **A:** tài liệu hướng dẫn đã duyệt công bố, label PUBLIC.
- **B:** địa chỉ và số liên hệ của các đơn đang giao, label CONFIDENTIAL / personal_contact.
- **C:** ảnh giấy tờ của một yêu cầu Support, label RESTRICTED / identity_document.
- **D:** file CSV báo cáo doanh thu có thể chứa mã khách hàng liên kết được, label CONFIDENTIAL / derived_analytics.

Hệ thống hiện có **một key K-ALL** và một principal có quyền encrypt/decrypt mọi asset. Một nhân viên Logistics cần xem B của các shipment được phân công; Support chỉ cần preview một phần C nhưng API trả bản gốc. D dùng ở BI; nhà cung cấp AI nhận C để OCR và lưu raw request chưa rõ retention. C vừa được nâng nhãn từ INTERNAL thành RESTRICTED, nhưng snapshot và preview vẫn dùng domain cũ. Đội Platform đề xuất “chỉ đổi label và xoay KEK” là xong. Có một hồ sơ chứng cứ đang có hold hợp lệ, nhưng ticket khác đã hết purpose.

**Yêu cầu:**
1. Lập ma trận **asset/category/label/purpose/key domain** cho A–D.
2. Chọn mức chia **DEK/KEK** phù hợp với rủi ro, chỉ ra trade-off và ai được decrypt.
3. Thiết kế authorization cho người dùng Logistics, Support reviewer, BI và AI processor.
4. Mô tả luồng **envelope encrypt/decrypt** có verified label, context và kiểm tra quyền.
5. Nêu khác nhau giữa **rotate, rewrap, re-encrypt, revoke grant và key destroy**.
6. Thiết kế cách xử lý C khi nâng RESTRICTED, kể cả preview, CDN, vector/OCR, snapshot và bên nhận.
7. Đánh giá vì sao **hold không đồng nghĩa giữ mọi key/data vĩnh viễn**.
8. Đề xuất ít nhất **10 negative tests** và metrics để chứng minh kiểm soát thực thi.
9. Nêu giới hạn của **crypto-erasure** đối với dữ liệu đã được gửi tới AI provider và client.
10. Chỉ ra cách xử lý khi KMS outage mà không ghi plaintext ra đĩa để chờ.

### 30.2. Đáp án định hướng

**Câu 1–2:** A đã phát hành có thể được phân phối công khai theo policy, nhưng integrity và bản nguồn/bản nháp vẫn được quản trị. B nên dùng domain giao nhận tách khỏi BI với decrypt principal theo shipment assignment; C dùng domain cho evidence/restricted, DEK theo object khi phù hợp; D có key/permission theo báo cáo, cần đánh giá khả năng liên kết và recipient. Không dùng số bit key để thay scope/authorization.

**Câu 3–4:** Logistics service kiểm tra identity, tenant, shipment hiện đang phân công và purpose, rồi mới unwrap đúng object/field; Support chỉ nhận **preview đã giảm dữ liệu** nếu được duyệt, không phải file gốc; BI chỉ đọc báo cáo/aggregate được phép; AI provider cần assessment riêng về dữ liệu tối thiểu, người nhận, nơi xử lý và retention. KMS grant không tự hiểu các quan hệ này.

**Câu 5:** rotation đổi key version cho thao tác mới; rewrap bảo vệ lại cùng DEK; re-encryption mã hóa dữ liệu với DEK/domain mới; revoke grant chặn quyền dùng key theo semantics; destroy xử lý key material khi mọi dependency đã được đánh giá. Không đồng nhất các hành động.

**Câu 6:** hạn quyền theo nhãn mới ngay; xác minh đúng phiên bản, migration sang restricted domain, kiểm tra ciphertext, thu hồi grants cũ khi an toàn, invalidate preview/CDN/link, tìm OCR/vector/export đã tạo và đánh giá các bản copy. Backup đang giữ theo lịch phải có protection và restore đối chiếu policy mới.

**Câu 7:** hold chỉ áp đúng asset/field/time liên quan, owner và review date; key được giữ khi cần giải mã dữ liệu có nghĩa vụ giữ, không vì thế cấp quyền decrypt rộng hoặc giữ bản tạm không liên quan.

**Câu 8:** test client giả nhãn, key alias spoof, cross-tenant DEK, BI decrypt key C, Support lấy original, tag bị sửa, context mismatch, rotate rồi không đọc backup, destroy trước dependency review, stale signed URL, log plaintext DEK, provider không được duyệt, KMS outage fallback và restore trước nhãn mới. Metrics gồm key-policy coverage, grants có quyền hẹp, migration verify, legacy dependencies, plaintext copies, anomalous decrypt và task completion.

**Câu 9–10:** hủy key tại nguồn không xóa plaintext đã được provider/client nhận, prompt cache, training data hoặc ảnh chụp. Cần data map, retention và bên nhận. Khi KMS outage, dùng thiết kế HA/retry có giới hạn, fail-safe, kiểm soát queue/backlog và runbook; **không lưu plaintext rồi hy vọng mã hóa sau**.

## 31. Những hiểu lầm thường gặp

| Hiểu lầm | Vì sao sai | Cách tiếp cận phù hợp |
| --- | --- | --- |
| “RESTRICTED phải dùng thuật toán riêng tự chế.” | Khó kiểm chứng và dễ lỗi | Crypto profile đã duyệt, boundary/quyền chặt |
| “Một key mỗi label luôn tốt.” | Bỏ qua tenant, compartment, blast radius | Domain dựa trên threat model và purpose |
| “AES-256 nghĩa là mọi người đều được bảo vệ.” | Service có quyền decrypt có thể phát sai người | PEP/object authorization và minimization |
| “KMS grant ALLOW là đủ để user xem ticket.” | KMS không tự biết ticket assignment | Kiểm tra user–record–purpose ở backend |
| “Client gửi encryption context là nguồn đáng tin.” | Client có thể giả tenant/asset | Context từ registry/identity đã kiểm chứng |
| “AAD chứa tenant thì tự chống mọi IDOR.” | Chỉ ràng buộc dữ liệu theo crypto semantics | Authorization ở nguồn và trước giao byte |
| “Encryption context là thông tin bí mật.” | Có thể xuất hiện trong metadata/audit | Opaque refs, không PII/secret |
| “Rotate KEK là mọi ciphertext đã được mã hóa lại.” | Có thể key/version cũ vẫn bảo vệ dữ liệu cũ | Inventory, rewrap/rekey và verify |
| “Disable key nghĩa là mọi plaintext cũ biến mất.” | Plaintext cache, download và provider còn | Xử lý downstream/recipient |
| “Xóa một wrapped DEK là crypto-erase chắc chắn.” | Có thể còn copies, other wrapping, plaintext | Đánh giá key/copy dependency |
| “Mã hóa backup là có thể khôi phục.” | Nếu mất key/quyền, bản sao vô dụng | DR grants và restore drill |
| “Key admin nên có quyền decrypt để tiện.” | Mở rộng quyền insider | Separation of duties và break-glass hẹp |
| “Embedding không đọc được nên không cần key policy.” | Metadata/vector có thể nhạy cảm | Label/ACL/retention cho dẫn xuất |
| “Log mã hóa nên có thể lưu raw PII mãi.” | Data minimization và retention vẫn áp | Metadata-only log, hạn vòng đời |
| “Hạ nhãn chỉ cần đổi key alias.” | Bản gốc vẫn chứa thông tin nhạy cảm | Approved declassification/redaction |
| “Xóa source nghĩa là không còn bản sao.” | Cache, DLQ, AI, export, backup tồn tại | Data lineage và deletion verification |
| “Càng nhiều key càng an toàn.” | Tăng lỗi, khó recover, grants vẫn rộng | Thiết kế key granularity có căn cứ |
| “KMS lỗi thì ghi tạm plaintext.” | Tạo bản sao nguy hiểm nhất lúc sự cố | Fail-safe và resilience được duyệt |

## 32. Checklist triển khai Key policy theo label

- [ ] Data inventory có asset, owner, category, verified label, purpose, tenant và lineage.
- [ ] Không dùng nhãn tự khai của client hoặc kết quả AI chưa review để chọn key domain.
- [ ] Có **threat model** cho plaintext, key material, service identities và bản sao.
- [ ] Phân biệt key-policy controls với **authorization và retention**.
- [ ] Có **key domain mapping** theo use case, compartment và tenant khi cần.
- [ ] Đã đánh giá **DEK granularity, KEK scope và blast radius** có căn cứ.
- [ ] Có crypto profile/library được duyệt, AEAD/tag và nonce policy phù hợp.
- [ ] Không tự tạo key từ dữ liệu đoán được hoặc tự viết primitive.
- [ ] Có KMS/HSM custody và quyền encrypt/decrypt/wrap/unwrap phù hợp.
- [ ] Key administration và nội dung đọc được tách vai trò khi rủi ro yêu cầu.
- [ ] Application PEP kiểm tra **subject/action/resource/purpose/tenant/field** trước unwrap.
- [ ] KMS grant không cho wildcard decrypt rộng hơn mục tiêu nghiệp vụ.
- [ ] Encryption context/AAD dùng metadata từ nguồn tin cậy, không chứa PII/secret.
- [ ] Không để user chọn key alias, object path hoặc label tùy ý.
- [ ] Plaintext/DEK chỉ tồn tại ở điểm xử lý cần thiết và không ghi vào log/exception.
- [ ] Có phương án KMS outage **không fallback sang plaintext**.
- [ ] Có inventory key versions, wrapped DEK và ciphertext dependencies.
- [ ] Rotation, rewrap, re-encryption, disable/revoke/destroy được phân biệt.
- [ ] Mỗi migration có dry-run, version check, batch, integrity verification và recovery.
- [ ] Key cũ không bị hủy trước khi xử lý backup/hold và bản còn cần phục hồi.
- [ ] Label upgrade kích hoạt hạn quyền, migration, cache/index/link invalidation và review.
- [ ] Declassification có phê duyệt và kiểm chứng nội dung; không tự mở domain dễ hơn.
- [ ] PDF/ảnh/OCR/preview và dữ liệu dẫn xuất có nhãn, key scope, retention riêng.
- [ ] Search/embedding/AI memory/prompt cache không mặc nhiên được coi là anonymous.
- [ ] Broker/event/DLQ chỉ gửi payload tối thiểu, bảo vệ cả headers/key và consumer rights.
- [ ] Mã hóa ở storage không bị coi là thay authorization của user, API hoặc partner.
- [ ] File export/download có recipient, scope, TTL, retention và khả năng thu hồi thực tế.
- [ ] Log KMS, audit, APM ghi metadata tối thiểu và có quyền/thời hạn riêng.
- [ ] Crypto-erasure chỉ được báo hoàn tất khi xác định rõ **key copies và plaintext copies**.
- [ ] Backup có key recovery plan, phiên bản cần giải mã và restore drill.
- [ ] Restore áp lại **current label, ACL, correction/deletion ledger** trước khi mở đọc.
- [ ] Test/staging dùng synthetic data và key domains tách khỏi production theo policy.
- [ ] Negative tests cho label spoof, IDOR, grant quá quyền, context mismatch, tag tamper.
- [ ] Test rotation, key compromise, cross-tenant, KMS outage, cache và backup.
- [ ] Metrics theo dõi key grants, drift, migration backlog, plaintext footprint và lỗi KMS.
- [ ] Policy/role/provider/recipient/category hoặc retention thay đổi đều kích hoạt review.
- [ ] Có owner và thẩm quyền cho key disable, revoke, destroy, exceptions và incident.

**Ghi nhớ:** **Key policy theo label không phải một phép đổi từ nhãn sang số bit khóa**. Nó là thiết kế có thể kiểm chứng về **ranh giới và vòng đời của khả năng giải mã**: tài sản nào được phân loại và dùng cho mục đích gì, DEK/KEK bảo vệ phạm vi nào, workload nào được phép unwrap, ai thực thi quyền người–hồ sơ, khi nhãn đổi thì key/grant/bản dẫn xuất thay thế thế nào, và khi kết thúc mục đích thì xử lý ciphertext, plaintext copies cùng key dependencies ra sao. Mã hóa mạnh chỉ có ý nghĩa đầy đủ khi đi cùng **trusted labels, least privilege, data minimization, retention, deletion, backup/restore và bằng chứng vận hành thực tế**.

