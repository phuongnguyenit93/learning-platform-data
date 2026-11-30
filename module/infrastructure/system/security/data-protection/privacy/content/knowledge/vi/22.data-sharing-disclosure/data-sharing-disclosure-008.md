# Kiểm soát đường truyền và định dạng

Một trường đối tác yêu cầu nền tảng học tập gửi kết quả kiểm tra của học viên. Nhóm vận hành xuất một tệp Excel chứa họ tên, email, điểm, nội dung bài làm, ghi chú hỗ trợ và mã học viên; nén ZIP có mật khẩu rồi gửi qua email cho đầu mối từng làm việc với trường. Trong quá trình này, email có thể chuyển nhầm người, mật khẩu có thể được gửi cùng kênh, tệp có thể chứa cột ẩn, dữ liệu ngoài phạm vi và các ô công thức do đầu vào không tin cậy. **Tệp được “mã hóa” nhưng việc tiết lộ dữ liệu vẫn có thể sai người nhận, sai mục đích, sai phạm vi hoặc chứa nội dung không an toàn.**

Một tình huống khác: kỹ sư dùng HTTPS và API token hợp lệ để gửi JSON từ `learning_service` sang nhà cung cấp phân tích. Payload dùng `SELECT *` từ bảng học viên, tự mang theo một trường ghi chú sức khỏe vừa được thêm. TLS bảo vệ đường truyền khỏi nghe lén thích hợp, **không bảo đảm rằng dữ liệu được phép chia sẻ, đúng schema, đúng quyền, không bị lưu trong log hoặc không được dùng sai mục đích tại đích**.

Bài thuộc chương **Chia sẻ và tiết lộ dữ liệu** của module **SECURITY_DATA_PROTECTION_PRIVACY**, tập trung vào **kiểm soát đường truyền và định dạng** khi cung cấp dữ liệu cá nhân cho bộ phận nội bộ, đối tác, processor, controller khác hoặc chính chủ thể dữ liệu. Chủ đề liên hệ với xác định mục đích, giảm thu thập, Privacy by Design, thông báo minh bạch, lựa chọn/đồng ý khi áp dụng, giới hạn truy cập, lưu giữ/xóa và đánh giá tác động quyền riêng tư trong **toàn bộ vòng đời dữ liệu**.

> **Nguyên tắc:** Một lần chia sẻ chỉ đạt yêu cầu khi **đúng cơ sở/mục đích, đúng nguồn và người nhận, đúng trường và đối tượng dữ liệu, đúng kênh/định dạng, đúng bảo vệ kỹ thuật, đúng vòng đời**. **HTTPS, SFTP, file ZIP có mật khẩu, PDF hoặc CSV đều chỉ giải quyết một phần**; không phương tiện nào tự hợp thức hóa việc chia sẻ.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **kiểm soát đường truyền** với **kiểm soát định dạng và nội dung**, nhận diện phần nào thuộc tính bí mật, toàn vẹn, xác thực, khả dụng và quyền riêng tư.
2. Mô tả luồng chia sẻ `source → transform → approve → transmit → receive → use → retain/delete`, nêu rõ các ranh giới tin cậy và điểm kiểm soát.
3. Kiểm tra mục đích, vai trò bên gửi/bên nhận, điều kiện pháp lý, phạm vi đồng ý hoặc ngoại lệ khi áp dụng **trước khi truyền**.
4. Chọn kênh phù hợp cho API HTTPS, webhook, SFTP, upload portal, email, liên kết tải, message broker, warehouse share và luồng xuất dữ liệu cho chủ thể.
5. Giải thích TLS, mTLS, OAuth/short-lived token, chữ ký yêu cầu, checksum, chữ ký số, mã hóa đầu-cuối, chống replay, xác thực đối tác và quản lý khóa.
6. Thiết kế allowlist schema, field projection, phân loại dữ liệu, kiểm tra MIME/file signature và giới hạn kích thước/độ sâu.
7. Nhận diện rủi ro riêng của CSV/XLSX, PDF, JSON/XML, ZIP, Parquet và các tệp có metadata, trường ẩn, công thức, macro hoặc payload lồng nhau.
8. Thiết kế quy trình export/download bảo vệ tenant, đối tượng, trường dữ liệu, người nhận, thời hạn link, quyền hủy và audit tối thiểu.
9. Theo dõi bản sao ở đầu nhận, bên xử lý, cache, queue, log, kho tạm và backup; phối hợp yêu cầu truy cập, sửa, hạn chế và xóa khi áp dụng.
10. Kiểm thử đường sai: gửi nhầm người, sai chứng thư, payload thừa, replay webhook, CSV injection, ZIP bomb, cross-tenant, link hết hạn và vendor không xác minh xóa.

## 2. “Đường truyền” và “định dạng” là hai lớp khác nhau

**Đường truyền** (*transport/channel*) trả lời: dữ liệu đi từ đâu đến đâu, qua phương thức nào, chủ thể kỹ thuật nào đang gửi/nhận, được bảo vệ chống nghe lén/sửa đổi/giả mạo ra sao, ai có thể truy cập bản sao trên đường đi.

**Định dạng** (*format/representation*) trả lời: dữ liệu được biểu diễn bằng cấu trúc nào, những trường và metadata nào nằm trong nội dung, kiểu dữ liệu có đáng tin không, có dữ liệu ẩn/đính kèm hay nội dung có thể gây thực thi khi mở bằng công cụ khác không.

| Câu hỏi | Kiểm soát đường truyền | Kiểm soát định dạng |
| --- | --- | --- |
| Bên nhận có đúng là đối tác được duyệt? | Xác thực endpoint, định danh tổ chức, mTLS/token | Metadata recipient/dataset phù hợp, không tự tin tên file |
| Dữ liệu có bị nghe lén hoặc sửa giữa đường? | TLS, xác minh certificate, integrity, bảo vệ link | Hash/chữ ký dữ liệu khi cần đối chiếu toàn vẹn đầu-cuối |
| Có gửi sai trường không? | Channel không tự kiểm soát được | Schema allowlist, projection, redact, validation |
| Có lộ dữ liệu ẩn không? | Không | Sheet ẩn, PDF metadata, JSON nested field, ZIP file phụ |
| Người nhận có truy cập sau khi quyền hết hạn? | Token/URL expiry, revoke, access gate | Bản sao đã tải cần retention và nghĩa vụ riêng |
| Có thể đưa dữ liệu ngoài scope vào ứng dụng người nhận? | Hạn chế recipient, gateway | Content-type, parser, safe serialization |
| Có giảm dữ liệu tối thiểu không? | Không phải thuộc tính của HTTPS | Field selection, aggregation, identity scope |

**An toàn truyền tải ≠ hợp lệ về quyền riêng tư**. Một tệp sạch về virus cũng chưa chắc được phép chia sẻ; một payload đúng mục đích vẫn cần kênh an toàn.

## 3. Các dạng chia sẻ cần phân biệt

Một “người nhận” có thể là người trong tổ chức, đơn vị pháp lý khác, nhà cung cấp theo chỉ dẫn hoặc chính chủ thể dữ liệu.

| Luồng | Ví dụ | Điểm cần xác định |
| --- | --- | --- |
| Nội bộ cùng tổ chức | Học vụ gửi danh sách đúng lớp cho người phụ trách | Role, purpose, tenant, field, retention |
| Giữa các tổ chức | Trường chuyển điểm sang đơn vị cấp chứng chỉ | Vai trò của từng bên, điều kiện cung cấp/tiếp nhận |
| Tổ chức → processor | Nền tảng gửi email dịch vụ qua nhà cung cấp | Chỉ dẫn, hợp đồng, subprocessor, xóa dữ liệu |
| Controller → controller khác | Chuyển kết quả cho bên tuyển dụng dùng riêng | Mục đích, căn cứ, thông báo và nghĩa vụ độc lập |
| Tổ chức → chủ thể | Trả bản sao theo yêu cầu quyền | Xác minh, phạm vi cá nhân, thông tin người khác |
| Tổ chức → hệ thống phân tích/AI | Điểm, sự kiện, prompt, feature | Mục đích mới, dữ liệu tối thiểu, model/vendor |
| Dịch vụ → dịch vụ cùng tổ chức | Event chuyển từ learning sang warehouse | Service identity, purpose binding, schema/consumer |
| Backup/migration | Di chuyển data center và bản sao | Region, retention, quyền quản trị, đích và restore |

**Một nhãn “nội bộ” không tự đủ**: tài khoản BI, thư mục chia sẻ và email công ty vẫn có thể khiến dữ liệu cá nhân đến người không có nhiệm vụ. **Một nhãn “processor” cũng không đủ** nếu nhà cung cấp quyết định dùng dữ liệu cho mục đích riêng.

## 4. Khung pháp lý và nghĩa vụ nền tảng

### 4.1. Việt Nam

**Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** có hiệu lực từ **01/01/2026**, cùng **Nghị định 356/2025/NĐ-CP** hướng dẫn thi hành, là những nguồn quan trọng khi đánh giá hoạt động chia sẻ và tiết lộ dữ liệu cá nhân ở Việt Nam. Những khía cạnh cần đối chiếu theo hoạt động cụ thể:

- Mục đích, phạm vi và điều kiện xử lý dữ liệu; sự đồng ý khi là điều kiện áp dụng, đồng ý theo từng mục đích và khả năng chứng minh.
- Quy định về **cung cấp dữ liệu cá nhân cho tổ chức/cá nhân khác**, bao gồm những trường hợp cần sự đồng ý và những trường hợp có quy định pháp luật khác áp dụng.
- Quyền chủ thể và trách nhiệm của các bên khi dữ liệu được chuyển, lưu giữ, sử dụng hoặc thực hiện quyền.
- Yêu cầu bảo vệ dữ liệu theo tính chất/nhóm dữ liệu, hoạt động liên quan dữ liệu nhạy cảm, trẻ em và bối cảnh đặc thù.
- Đánh giá tác động xử lý/chuyển dữ liệu khi nghĩa vụ thực tế phát sinh; biện pháp kỹ thuật, tổ chức và quản lý bên nhận.

**Điều 9, Điều 15 và Điều 19** của Luật là các điểm cần tra cứu về sự đồng ý, cung cấp dữ liệu và các trường hợp xử lý không cần đồng ý theo điều kiện tương ứng. **Không được suy rằng mọi hoạt động chia sẻ đều phải xin lại consent**, cũng không được mặc định có hợp đồng hoặc dùng HTTPS thì được miễn điều kiện cần thiết. Phải phân loại rõ việc chia sẻ nào, bên nào, hoạt động và luật nào áp dụng.

### 4.2. GDPR

Khi **GDPR** thuộc phạm vi áp dụng, cần đánh giá theo trường hợp:

- **Điều 5**: hợp pháp, công bằng, minh bạch, giới hạn mục đích, dữ liệu tối thiểu, chính xác, lưu giữ có giới hạn, toàn vẹn/bảo mật và trách nhiệm giải trình.
- **Điều 6** (và **Điều 9** với nhóm dữ liệu đặc biệt khi liên quan): căn cứ/điều kiện cho hoạt động xử lý.
- **Điều 13–14**: nghĩa vụ thông tin về bên nhận/nhóm bên nhận, mục đích và các nội dung liên quan.
- **Điều 25, 32**: Privacy by Design/Default, biện pháp kỹ thuật và tổ chức phù hợp rủi ro.
- **Điều 26, 28**: phân định nghĩa vụ giữa các controller cùng quyết định và hợp đồng với processor theo trường hợp.
- **Điều 33–34**: nghĩa vụ liên quan thông báo vi phạm dữ liệu cá nhân khi điều kiện áp dụng.
- **Chương V**: chuyển dữ liệu cá nhân ra ngoài EEA trong trường hợp thuộc phạm vi.

**GDPR và luật Việt Nam không đồng nhất** về điều kiện, phạm vi hay thủ tục. Các kiểm soát TLS, schema và DLP giúp giảm rủi ro kỹ thuật **nhưng không thay căn cứ pháp lý, hợp đồng hoặc hồ sơ đánh giá tác động**.

### 4.3. Chuẩn thực hành kỹ thuật

- **RFC 8446 (TLS 1.3):** bảo vệ truyền thông bằng phiên mã hóa được xác thực.
- **NIST SP 800-52 Rev. 2:** hướng dẫn sử dụng và cấu hình TLS phù hợp bối cảnh hệ thống.
- **OWASP API Security Top 10** và các cheat sheet về transport layer, file upload, API authorization: giảm rủi ro xác thực sai, object-level access, xử lý file và lộ dữ liệu.
- **NIST Privacy Framework:** khung quản lý rủi ro quyền riêng tư trong vòng đời dữ liệu.

Đây là **tham chiếu kỹ thuật**, không phải quy tắc khẳng định mọi hệ thống bắt buộc cùng một cipher, định dạng hay công cụ.

## 5. Mô hình đầu-cuối: chia sẻ là một *workflow*, không là “Send” một lần

```mermaid
flowchart TD
    A["Đề xuất chia sẻ: business purpose + recipient"] --> B["Legal / Privacy / Data Owner Review"]
    B --> C{"Điều kiện xử lý và phạm vi đã rõ?"}
    C -->|"Chưa"| D["Không gửi; bổ sung căn cứ hoặc thu hẹp phạm vi"]
    C -->|"Có"| E["Lọc người, tenant, trường, thời gian"]
    E --> F["Serialize an toàn theo schema có version"]
    F --> G["Quét/kiểm tra payload, độ nhạy, integrity"]
    G --> H["Chọn kênh + xác thực người nhận"]
    H --> I["Truyền có mã hóa/xác thực/chống replay phù hợp"]
    I --> J["Đích xác minh người gửi và kiểm tra nội dung"]
    J --> K["Lưu/chỉ dùng đúng mục đích, retention, access"]
    K --> L["Đối soát nhận, audit tối thiểu, rights/expiry"]
    L --> M["Trả/xóa/hạn chế khi kết thúc theo điều kiện"]
```

### 5.1. Những điểm bắt buộc phải có owner

1. **Data owner** chịu trách nhiệm tập dữ liệu và độ chính xác.
2. **Business/purpose owner** giải thích mục đích và nhu cầu chia sẻ.
3. **Privacy/Legal** đánh giá điều kiện pháp lý và quyền khi liên quan.
4. **Security/Engineering** thiết kế và thực thi kênh, schema, authorization, logs.
5. **Receiving owner / vendor owner** chịu trách nhiệm đích nhận, hợp đồng, sử dụng, retention.
6. **Support/DSAR owner** điều phối khi cá nhân yêu cầu truy cập/sửa/xóa/hạn chế.
7. **Operations/SRE** giám sát availability, chuyển giao và xử lý lỗi mà không lấy quyền truy cập nội dung mặc định.

Một tổ chức nhỏ có thể gộp chức danh, nhưng không được để một việc chuyển dữ liệu **không ai kiểm soát nội dung và nơi đến**.

## 6. Sáu cổng kiểm soát trước khi gửi

| Cổng | Câu hỏi cần trả lời | Bằng chứng gợi ý |
| --- | --- | --- |
| **Purpose/legality** | Mục đích, điều kiện và bên nhận được đánh giá chưa? | Review reference, scope, phiên bản notice/consent khi áp dụng |
| **Recipient/role** | Đích nhận là ai, ở đâu, vai trò gì, có quyền không? | Registry đối tác, hợp đồng, tenant/role, recipient ID |
| **Minimization** | Đã loại trường/bản ghi/metadata thừa chưa? | Field allowlist, dataset snapshot schema, sample synthetic |
| **Content/format** | Định dạng, encode, file, metadata có an toàn không? | Schema validation, malware/content scans, checksum |
| **Transport/auth** | Kênh, chứng thư, khóa/token, expiry, anti-replay đạt không? | Protocol policy, endpoint identity, client/server test |
| **Lifecycle/evidence** | Người nhận giữ bao lâu, xử lý quyền và sự cố thế nào? | Retention, DSAR contact, audit/ack và offboarding |

**Một kiểm soát mạnh không bù được một kiểm soát thiếu.** Ví dụ chữ ký số không sửa được việc ký **tệp chứa cột sức khỏe ngoài mục đích**.

## 7. Mối đe dọa cần mô hình hóa theo từng đoạn

| Giai đoạn | Mối đe dọa | Biện pháp |
| --- | --- | --- |
| Chuẩn bị dữ liệu | Chọn nhầm lớp/tenant, export thừa cột | Source authorization, projection, approval |
| Serialize | Trường mới tự lọt vào JSON/CSV | Allowlist và contract version |
| Lưu tạm | File plaintext trên shared drive | Storage access, encryption, TTL |
| Xác định đích | Email/URL giả, sai người nhận | Recipient registry, xác minh ngoài băng khi cần |
| Kết nối | MITM, chứng thư sai, downgrade | TLS đúng cấu hình, hostname verification |
| Xác thực ứng dụng | API key lộ, role quá rộng | Scoped short-lived tokens, mTLS khi phù hợp |
| Message/webhook | Giả mạo, replay, thứ tự sai | Signatures, timestamps, nonce/idempotency |
| Nội dung file | CSV injection, macro, file giả MIME | Content validation, format-aware sanitization |
| Đích nhận | Log payload, truy cập rộng, chuyển tiếp | Processing restrictions, DPA/contract, audit |
| Sau nhận | Giữ mãi, dùng sai mục đích, không phối hợp xóa | Retention, lineage, DSAR/reconciliation |
| Khôi phục | Backup đưa lại dữ liệu đã hạn chế/xóa | Restore rights replay và kiểm tra hồi phục |

**Threat model phải có người bị ảnh hưởng.** Không chỉ hỏi “attacker đọc được không?”, còn hỏi “người nhận hợp pháp có thể dùng dữ liệu ngoài mục đích, lộ dữ liệu người khác hay giữ quá lâu không?”.

## 8. Xác thực đúng **bên nhận** trước khi mã hóa/truyền

Một channel dùng TLS không giải quyết trường hợp bạn gửi an toàn tới **nhầm đối tác**.

Các biện pháp:

- **Recipient registry:** ID tổ chức pháp lý, vai trò, mục đích, endpoint/domain, đầu mối, thỏa thuận, hạn rà soát.
- **Allowlist endpoint phù hợp:** không cho người gọi tự điền URL tùy ý khi gửi payload nhạy cảm.
- **Out-of-band verification:** khi thêm hoặc đổi endpoint/email cho dữ liệu rủi ro cao, xác minh qua kênh đáng tin khác, không chỉ tin email yêu cầu thay.
- **Tenant binding:** một job export của Trường A không được đổi người nhận sang Trường B.
- **Domain/IP:** kiểm tra domain và certificate chain/hostname; IP allowlist là lớp bổ sung, không thay xác thực danh tính.
- **Cơ chế change approval:** đổi webhook URL, vendor region, khóa, subprocessor hoặc tài khoản nhận phải qua review phù hợp.
- **Phân loại đích:** email dịch vụ, CRM, đối tác học vụ, AI API không dùng chung quyền “external_share”.

Không đưa thông tin cá nhân vào query parameter URL để tiện xác thực: URL thường nằm trong log, history, proxy, referrer và công cụ giám sát.

## 9. HTTPS và TLS: kênh mã hóa nhưng cần xác thực đúng

**TLS (Transport Layer Security)** bảo vệ dữ liệu **trên chặng kết nối**, cung cấp các thuộc tính bảo mật như bí mật và toàn vẹn với cấu hình phù hợp. Với HTTPS, ứng dụng cần xác thực server certificate và hostname theo chuỗi tin cậy.

### 9.1. Những điều cần làm

- Ưu tiên **TLS 1.3** khi hệ sinh thái hỗ trợ; khi cần TLS 1.2, cấu hình phiên bản/cipher phù hợp chính sách và hướng dẫn hiện hành, loại bỏ cấu hình yếu/không hỗ trợ.
- Bật **certificate verification và hostname validation** ở mọi client.
- Bảo vệ khóa máy chủ, tự động gia hạn certificate và giám sát lỗi/expiry.
- Không gửi dữ liệu nhạy cảm qua HTTP plaintext rồi redirect sau.
- Không tắt kiểm tra chứng thư trong production bằng các cờ kiểu `verify=false`.
- Kiểm tra proxy, load balancer, TLS termination và kết nối từ proxy tới service sau termination.
- Đặt API auth và object authorization **ở tầng ứng dụng**, không chỉ dựa vào TLS.
- Không đặt token, email, ID cá nhân hoặc dữ liệu nhạy cảm trong URL nếu có cách phù hợp hơn.

### 9.2. TLS kết thúc ở đâu?

```mermaid
flowchart LR
    C["Client"] -->|"HTTPS/TLS"| L["Ingress / Load Balancer"]
    L -->|"Kết nối nội bộ cũng phải được bảo vệ phù hợp"| S["Application Service"]
    S -->|"mTLS/TLS khi cần"| V["Vendor API"]
    S --> LOG["Audit/Trace: không ghi payload thừa"]
```

Khi TLS kết thúc ở load balancer, payload có thể xuất hiện tại proxy, WAF, log hoặc đường nội bộ khác. Cần đánh giá **mọi hop**, không suy rằng một biểu tượng ổ khóa trên trình duyệt bảo vệ end-to-end đến database hoặc vendor.

### 9.3. Mã hóa đường truyền khác mã hóa đầu-cuối

TLS bảo vệ giữa hai endpoint TLS của một chặng. **End-to-end payload encryption**, nếu cần, có thể bảo vệ nội dung khỏi các trung gian mà không có khóa giải mã. Nhưng nếu bên nhận không đủ quyền sử dụng dữ liệu, mã hóa đầu-cuối cũng không hợp thức hóa việc nhận. **Quản trị khóa** (người giữ, luân chuyển, thu hồi, khôi phục) là một phần bắt buộc của thiết kế.

## 10. mTLS, OAuth và API credentials: mỗi kỹ thuật có vai trò

| Biện pháp | Cung cấp gì | Không tự cung cấp |
| --- | --- | --- |
| TLS server-authenticated | Bảo vệ kênh và xác thực server | Quyền từng bản ghi hoặc mục đích |
| **mTLS** | Xác thực cả hai đầu TLS khi thiết kế đúng | Tự suy ra client được đọc mọi data |
| OAuth 2.0 token | Ủy quyền ứng dụng theo scope và lifetime | Căn cứ pháp lý để xử lý dữ liệu |
| JWT (được xác thực đúng) | Claims về principal/scopes | Quyền cập nhật theo từng bản ghi hoặc consent mới |
| HMAC request signature | Xác thực payload khi hai bên giữ khóa phù hợp | Bảo mật nội dung nếu không mã hóa |
| Digital signature | Xác thực và kiểm tra tính toàn vẹn khi triển khai đúng | Dữ liệu được phép chia sẻ |
| IP allowlist | Giảm bề mặt kết nối từ nguồn | Danh tính ứng dụng hoặc data scope |
| VPN/private link | Tách đường đi khỏi internet công cộng | Field minimization, DSAR hoặc recipient legitimacy |

### 10.1. Token cần scope theo mục đích và tài nguyên

Ví dụ service gửi thông báo học tập cần quyền `notification.send_course_update`, không dùng token `read_all_students_and_grades`. Access token nên có lifetime ngắn theo bối cảnh, chỉ cấp cho client/recipient cần thiết; refresh token và secret cần bảo vệ và luân chuyển.

**Token hợp lệ nhưng chưa đủ:** nếu một API trả mọi hồ sơ theo `studentId` mà không kiểm tra chủ thể/tenant, token chỉ xác minh người gọi, không chặn Broken Object Level Authorization (BOLA).

## 11. Webhook: chống giả mạo, phát lại và gửi sai nguồn

Webhook hữu ích để bên xử lý thông báo trạng thái yêu cầu xóa, thay đổi ghi danh hay hoàn tất chứng chỉ. Nhưng URL webhook thường bị scan; kẻ tấn công hoặc một nguồn cấu hình sai có thể gửi lại event cũ.

### 11.1. Luồng nhận an toàn

1. Chỉ nhận tại endpoint cho đối tác đã duyệt, không tự đăng ký gửi toàn bộ dữ liệu nhạy cảm.
2. Xác minh TLS/certificate và nguồn tin cậy.
3. Giới hạn dung lượng request, content-type, tốc độ và cấu trúc.
4. Kiểm tra **chữ ký trên raw body**, sử dụng khóa phù hợp; không parse rồi serialize lại trước khi kiểm tra nếu sẽ làm thay đổi bytes ký.
5. Kiểm tra timestamp với cửa sổ thời gian được cấu hình và nonce/event ID để giảm replay.
6. Đối chiếu source ID/tenant/purpose, schema version, loại sự kiện.
7. Dùng idempotency key để tránh tạo bản ghi trùng khi retry.
8. Không coi `ErasureRequested` là `ErasureCompleted`; kiểm tra loại event và bằng chứng.
9. Ghi log tối thiểu, không lưu toàn payload vào error log.
10. Từ chối/đưa xử lý lỗi có hạn, không trả thông tin cá nhân của bên khác trong response.

### 11.2. Chữ ký không thay thế phép xem phạm vi

Một webhook được ký hợp lệ bởi đối tác A vẫn có thể chứa sự kiện của tenant B do lỗi phía họ. Gateway phải kiểm tra **cả tính xác thực nguồn lẫn hợp lệ của tài nguyên/tenant**, không chỉ HMAC pass.

## 12. SFTP và file transfer: mã hóa kênh không kiểm tra nội dung

**SFTP chạy trên SSH** khác với FTP plaintext và không đồng nghĩa FTPS. Dùng SFTP cần xác thực host key và giới hạn tài khoản theo thư mục/chức năng.

Checklist:

- Xác minh **SSH host key fingerprint** từ nguồn tin cậy khi thiết lập/đổi host.
- Dùng tài khoản/service key riêng theo đối tác; quyền upload/download tối thiểu.
- Cách ly thư mục mỗi đối tác và mỗi tenant; không dùng một thư mục share công cộng.
- Giới hạn loại file, dung lượng, số lượng, tên và đường dẫn.
- Áp dụng antivirus/content scanning và allowlist schema trước import.
- Có atomic rename/manifest hoặc giao thức đánh dấu hoàn tất để không đọc file đang ghi dở.
- Tạo checksum/manifest khi cần xác nhận tệp nhận đủ và không lẫn bản.
- Đặt TTL cho file staging, dữ liệu lỗi và bản sao.
- Đối soát ack bên nhận **khác** với kết luận đã xử lý nghiệp vụ.

### 12.1. Mã hóa tệp bổ sung

Nếu một file cần mã hóa **ở mức payload**, có thể sử dụng giải pháp mật mã phù hợp (ví dụ cơ chế mã hóa bằng khóa công khai, envelope encryption được quản trị đúng). Nhưng phải quản lý recipient key, rotation, thời hạn truy cập và kênh trao khóa; **không dùng file ZIP có mật khẩu yếu làm giải pháp duy nhất cho dữ liệu rủi ro cao**, và không gửi mật khẩu cùng email như thói quen.

## 13. Email: kênh tiện nhưng dễ sai người và tạo bản sao

Email có thể được truyền bằng TLS giữa máy chủ nếu được cấu hình, nhưng **không tự bảo đảm nội dung chỉ có người nhận dự kiến đọc được**, cũng không tự xóa bản đính kèm ở hộp thư trung gian.

### 13.1. Kiểm soát với dữ liệu cá nhân

- Kiểm tra người nhận bằng danh bạ/recipient registry, đặc biệt khi autocomplete tên tương tự.
- Giảm trường, giới hạn phạm vi và dùng báo cáo tổng hợp nếu đủ.
- Tránh CC/BCC làm lộ danh sách liên hệ ngoài mục đích.
- Với tài liệu rủi ro cao, ưu tiên cổng tải được xác thực và có hạn thay vì đính kèm trực tiếp.
- Xác minh địa chỉ đích mới hoặc thay đổi bất thường qua kênh thứ hai theo mức rủi ro.
- Nếu bắt buộc gửi file, chọn bảo vệ nội dung/kênh phù hợp và quản lý khóa độc lập.
- Không đặt dữ liệu nhạy cảm trong **subject**, tên file hoặc phần preview.
- Áp dụng chính sách email forwarding, retention, DLP và xử lý gửi nhầm.
- Bản sao trên mail server, thiết bị người nhận và archive phải nằm trong đánh giá vòng đời.

**Bấm “Recall message” không phải bằng chứng mọi bên nhận đã mất quyền đọc**. Khi gửi sai, thực hiện quy trình sự cố: giới hạn tác động, xác định dữ liệu và bên nhận, đánh giá nghĩa vụ pháp lý và khắc phục, thay vì chỉ nhờ xóa email.

## 14. Cổng tải, object storage và liên kết có chữ ký

Một cách khác là đặt file trong kho tạm quản lý, người nhận tải qua cổng có xác thực.

```mermaid
flowchart TD
    A["Approved export request"] --> B["Field/tenant/recipient check"]
    B --> C["Tạo file tối thiểu, mã hóa và TTL"]
    C --> D["Object storage: private ACL"]
    D --> E["Portal: xác thực người tải và authorization"]
    E --> F{"Đúng người + còn hiệu lực + approval?"}
    F -->|"Không"| G["Deny + minimal audit"]
    F -->|"Có"| H["One-time/short-lived download capability"]
    H --> I["Download + checksum/manifest"]
    I --> J["Dọn file tạm và kiểm tra retention"]
```

### 14.1. Signed URL không có nghĩa “chỉ đúng người” nếu là bearer link

Một URL có chữ ký thường là **bearer capability**: ai có link còn hiệu lực có thể tải nếu kho không kiểm tra thêm danh tính. Trong trường hợp nhạy cảm, cần **cổng xác thực, recipient binding, TTL ngắn và kiểm soát lộ link**. Khi tạo URL:

- Không ghi URL vào log/chat/ticket/analytics.
- Giới hạn object/path, method, expiry và headers theo khả năng nền tảng.
- Không dùng prefix public bucket cho file chứa dữ liệu cá nhân.
- Không thay quyền file bằng tên UUID khó đoán.
- Không tự nhúng email hay mã cá nhân vào URL hoặc path.
- Xóa object tạm theo retention, kể cả link đã hết hạn.
- Không tuyên bố thu hồi được **bản sao đã tải** khi chỉ revoke URL.

### 14.2. Dùng tệp tạm theo tác vụ, không dùng file dùng chung

Một file `all_students_latest.csv` được ghi đè hằng ngày vừa tăng nguy cơ dùng sai phiên bản, vừa khiến một link cũ có thể trỏ đến dữ liệu **mới và rộng hơn**. Nên bind mỗi export với immutable job ID, schema version, scope và recipient riêng.

## 15. Event bus, queue và streaming: đường truyền ít thấy trên UI

Hệ thống event có thể gửi dữ liệu cá nhân qua Kafka, Pub/Sub, SQS hoặc nền tảng tương tự. TLS là một lớp; cần kiểm tra **producer identity, topic ACL, consumer groups, retention, DLQ, replay và hợp đồng schema**.

| Đối tượng | Kiểm soát |
| --- | --- |
| Producer | Chỉ phát event được duyệt và đúng nhóm trường |
| Topic/stream | Quyền publish/subscribe theo nhóm và purpose |
| Consumer | Quyền đọc đúng event/tenant, không mặc định broadcast |
| Payload | Loại bỏ email, token, bài nộp và dữ liệu nhạy cảm khi không cần |
| Dead-letter queue | Quyền hẹp, TTL, không giữ payload lỗi vô hạn |
| Replay | Respect consent/rights state và policy version |
| Observability | Log event ID, status; không log full body mặc định |
| Downstream | Không tự thêm consumer AI/CRM vào luồng học vụ |
| Retention | Thời hạn event và snapshot riêng theo mục đích |

### 15.1. Topic phân tách chưa đủ nếu event chứa trường thừa

Một topic `course_metrics` có ACL hẹp nhưng payload lại chứa email, lịch sử điểm và nội dung bài nộp; consumer vẫn nhận nhiều hơn nhu cầu. Cần **kiểm soát nội dung ở producer** và **schema allowlist ở cả consumer**, không chỉ ACL.

## 16. Ranh giới nhiều tenant và nơi xử lý dữ liệu

Một trường A được cấp file của trường A, không có quyền lấy bảng điểm trường B. Ở kiến trúc nhiều tenant, lỗi có thể xuất hiện trong:

- Query chọn dữ liệu có `tenantId` lấy từ tham số client.
- Job batch ghép danh sách ID từ nhiều tenant.
- Object key, folder hoặc URL thiếu tenant scoping.
- Cache/signed URL dùng cùng key cho hai người nhận.
- Event subscription không lọc tenant.
- Tài khoản vendor có quyền toàn bộ các tổ chức.
- Tệp ZIP chứa nhiều thư mục tenant vô tình được nén chung.

**Tenant kiểm tra ở backend và điểm lấy dữ liệu**, không chỉ tên file hoặc metadata khai báo. Không dùng email làm ID duy nhất xuyên tenant. Nếu chuyển dữ liệu qua cloud hoặc người nhận ở nước khác, cần đánh giá **pháp luật và điều kiện chuyển dữ liệu**, kể cả backup, truy cập từ xa và subprocessor, không chỉ dựa trên vị trí endpoint đầu tiên.

## 17. *Content minimization*: bỏ trường thừa trước khi serialize

Nếu mục đích là **thông báo lịch thi**, có thể chỉ cần một địa chỉ liên hệ cần thiết, khóa và mốc lịch. Không cần đưa điểm các năm, ngày sinh đầy đủ hoặc nội dung ghi chú hỗ trợ vào payload.

| Trường nguồn | Gửi để thông báo lịch thi? | Quyết định minh họa |
| --- | --- | --- |
| `recipient_ref` theo scope | Có thể cần | ID ngắn theo tenant/mục đích |
| `contact_email` | Có thể cần tùy kênh | Chỉ khi điều kiện/khả năng gửi phù hợp |
| `exam_datetime` | Cần | Trường cốt lõi |
| `course_ref` | Có thể cần | Mã nội bộ không tiết lộ quá nhiều |
| `full_date_of_birth` | Không đương nhiên | Loại khỏi export |
| `previous_scores` | Không cần | Loại |
| `health_notes` | Không cần | Không serialize |
| `support_ticket_text` | Không cần | Không serialize |
| `marketing_profile` | Khác mục đích | Không được dùng theo mặc định |
| `consent_evidence_raw` | Không cần gửi | Giữ reference ở hệ thống kiểm soát nếu áp dụng |

### 17.1. Trường mới trong DB không được tự tràn sang tệp

Không viết `SELECT *` rồi `JSON.stringify(row)` hoặc export một object đầy đủ với ý nghĩ “frontend sẽ bỏ trường thừa”. **Serializer phải chọn đúng cột/kiểu dữ liệu**, schema phải từ chối field lạ, và regression tests phải kiểm tra payload thực tế sau khi schema nguồn thay đổi.

## 18. Định dạng JSON: cấu trúc rõ nhưng vẫn có thể *over-share*

JSON thường thấy trong REST API, webhook và message payload. Các điểm cần bảo vệ:

- **Schema contract có version:** danh sách trường, kiểu, giới hạn độ dài, enum, nested depth, max items và behavior với field không biết.
- **Unknown fields:** từ chối hoặc xử lý fail-safe tùy contract; không tự đưa vào dynamic map rồi lưu.
- **Đường nhạy cảm lồng nhau:** `student.profile.contact.phone`, `metadata.notes` hoặc `debug.rawRequest` thường bị bỏ quên.
- **Khóa định danh:** tránh gắn ID/PII ở URL, log hoặc headers không cần.
- **Numbers/dates:** timestamp timezone rõ, tránh nhầm đơn vị điểm và sửa hồ sơ sai.
- **Unicode/encoding:** thống nhất UTF-8, kiểm tra ký tự điều khiển và invalid encoding theo parser.
- **JSON arrays lớn:** giới hạn batch và pagination; đừng để một token xem một hồ sơ thành quyền tải danh sách.
- **Client-supplied purpose/tenant:** chỉ là yêu cầu, phải xác minh ở backend.

### 18.1. JSON Schema minh họa có allowlist

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "Exam schedule notification",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "tenantRef",
    "recipientRef",
    "examAt",
    "courseRef"
  ],
  "properties": {
    "tenantRef": { "type": "string", "minLength": 1 },
    "recipientRef": { "type": "string", "minLength": 1 },
    "courseRef": { "type": "string", "minLength": 1 },
    "examAt": { "type": "string", "format": "date-time" }
  }
}
```

**Giới hạn:** JSON Schema không tự xác định lawful basis, người nhận, quyền object hoặc consent; nhiều validator cần cấu hình **format validation** thực sự thay vì chỉ coi `format` là annotation. Mỗi API vẫn phải kiểm tra tenant/purpose và nội dung được duyệt. Không dùng schema metadata do client gửi để quyết định mình được phép đọc thêm cột nào.

## 19. CSV và TSV: *text* nhưng không luôn an toàn khi mở

CSV/TSV đơn giản để trao đổi bảng, nhưng thường bị mở bằng spreadsheet và xử lý bởi parser khác nhau. Rủi ro gồm:

- **CSV formula injection:** một ô bắt đầu bằng ký tự mà phần mềm bảng tính diễn giải như công thức (ví dụ `=`, `+`, `-`, `@`), hoặc có ký tự điều khiển/khoảng trắng khiến biện pháp lọc ngây thơ bị vượt qua.
- **Delimiter confusion:** dấu phẩy, chấm phẩy, tab hoặc xuống dòng trong nội dung dẫn đến tách cột sai nếu không quote đúng.
- **Encoding issues:** BOM, UTF-8, mã ký tự khác khiến tên/địa chỉ bị lỗi hoặc ghép sai người.
- **Spreadsheet type inference:** mã học viên có zero đầu, số dài, ngày tháng hoặc mã khoa học bị chuyển kiểu.
- **Headers ngoài contract:** cột mới như `health_note` được nhập mà không review.
- **Dữ liệu người khác:** ghi chú tự do chứa thông tin liên quan nhiều cá nhân.
- **File extension giả:** `grades.csv.exe` hoặc file nội dung khác mang đuôi CSV.
- **Không có provenance:** file mất nguồn, thời điểm, điều kiện chia sẻ.

### 19.1. Quy tắc xuất CSV

1. Chọn cột được phép **trước** khi tạo file.
2. Dùng thư viện CSV có quote/escape đúng theo dialect thống nhất; không tự nối chuỗi bằng dấu phẩy.
3. Dùng UTF-8 và hướng dẫn công cụ nhận đúng encoding, delimiter, kiểu cột.
4. Bảo toàn mã định danh kiểu **text** để tránh mất số 0 đầu hoặc tự đổi ngày/kiểu.
5. Khi target là Excel/Sheets, dùng **phòng vệ formula-injection phù hợp ứng dụng đích**, kiểm tra xử lý prefix, tab/control, quote và kết quả mở thực tế; không coi HTML escape hoặc thêm dấu nháy một cách máy móc là bảo đảm.
6. Coi bản CSV là **dữ liệu không tin cậy** ở đầu nhận; không thực thi công thức.
7. Không đặt thông tin cá nhân trong tên file, log upload hoặc manifest công khai.
8. Kiểm tra mọi dòng/cột đúng tenant, trường và mục đích, không chỉ header.

**CSV hợp lệ cú pháp không đồng nghĩa dữ liệu đúng scope hoặc an toàn khi mở trong bảng tính.** Chạy test với các phiên bản công cụ nhận, không chỉ test rằng parser trả về đúng số cột.

## 20. Excel/XLSX: sheet, công thức, macro, liên kết và dữ liệu ẩn

Một tệp `.xlsx` có thể gồm nhiều sheet, cả những sheet bị ẩn, tên cột tùy ý, metadata, công thức, liên kết ngoài, comment, tên người sửa hoặc nội dung ngoài vùng đang nhìn thấy. Đừng chỉ nhìn bản preview để kết luận file không chứa dữ liệu cá nhân.

### 20.1. Kiểm tra trước khi xuất/nhận

| Đối tượng | Rủi ro | Kiểm soát |
| --- | --- | --- |
| Hidden/very hidden sheets | Bảng khác vẫn chứa hồ sơ cá nhân | Rà và loại sheet ngoài scope |
| Hidden rows/columns | Dữ liệu vẫn nằm trong file | Loại cột/hàng bằng thao tác dữ liệu, không chỉ ẩn |
| Formula cells | Tham chiếu dữ liệu, nội dung nguy hiểm khi mở | Chỉ xuất value cần thiết; disable/escape khi phù hợp |
| External links/connections | Gọi tới nguồn ngoài hoặc chứa connection info | Loại/bất hoạt liên kết không cần |
| Pivot caches/charts | Bản sao dữ liệu ở cache | Rà dữ liệu kèm và nguồn pivot |
| Comments/notes | Ghi chú cá nhân, PII | Loại hoặc giảm trong phạm vi cho phép |
| Document properties | Tên tác giả, account, path | Scrub metadata phù hợp |
| Macro-enabled files | Nội dung có thể chạy khi người nhận mở | Tránh dùng mặc định; chỉ chấp nhận theo quy trình |
| Duplicate tab copies | Dữ liệu của tenant khác còn trong workbook | Kiểm kê từng sheet, không tin tên file |
| Type coercion | Số 0 đầu/ID dài bị đổi | Dùng cell type text có kiểm chứng |

**Đổi đuôi file .xlsm sang .xlsx không phải phương pháp quét macro hoặc làm sạch nội dung.** Dùng công cụ đọc/ghi tin cậy, quy tắc chấp nhận định dạng và kiểm tra nội dung file thực tế.

### 20.2. Ví dụ sai lầm thường gặp

Nhân viên học vụ xóa một sheet “Nội dung nhạy cảm” bằng thao tác *Hide* để không hiện khi gửi cho trường. Đó chỉ là thay đổi giao diện; dữ liệu vẫn có thể đọc khi unhide hoặc dùng thư viện parse. **Cần tạo workbook mới từ các trường được phép**, không gửi nguyên file rồi che bớt.

## 21. PDF và tài liệu: nhìn thấy ít hơn những gì file chứa

Một PDF báo cáo có thể chứa:

- Trang không liên quan nhưng bị bỏ sót;
- Chú thích, bookmarks, attachment, embedded files;
- Metadata tác giả, phần mềm, đường dẫn hoặc thời gian;
- Text có thể copy được đằng sau lớp hình ảnh;
- Nội dung vẫn tìm được sau khi vẽ hình chữ nhật đen che lên;
- Font, form fields, hidden layers hoặc các revision của cấu trúc PDF;
- Mã QR/đường liên kết lộ ID hoặc token;
- Chữ ký số/timestamp cần xác minh khi tính toàn vẹn quan trọng.

### 21.1. Redaction phải loại nội dung, không chỉ che hình

**Phản mẫu:** vẽ hình chữ nhật màu đen lên số định danh trong PDF và xuất lại. Text có thể vẫn tồn tại, tìm được hoặc copy được. **Quy trình redaction đúng** phải loại bỏ nội dung nhạy cảm khỏi cấu trúc file, xử lý metadata/attachment liên quan và kiểm tra lại cả hiển thị lẫn lớp văn bản/đối tượng bằng công cụ thích hợp.

Nếu PDF có chữ ký số, việc sửa hoặc redaction có thể khiến chữ ký cũ không còn xác minh được; cần có quy trình tạo bản phù hợp và giải thích trạng thái xác nhận. Không tự thay chứng từ gốc đang cần bảo toàn bằng một file đã chỉnh mà không quản lý nguồn.

### 21.2. Chuyển PDF thành ảnh không tự làm hết dữ liệu cá nhân

Hình ảnh vẫn có nội dung nhận diện, mã QR, hình mặt hoặc bảng điểm. Một trang bị chụp thành ảnh có thể cần cùng mục đích, quyền và retention. OCR hoặc AI parser là hoạt động xử lý tiếp; nếu đưa lên vendor, phải đánh giá luồng mới.

## 22. XML và định dạng có cấu trúc phức tạp

Một số hệ thống học vụ hoặc cổng trao đổi văn bản dùng XML. Cần kiểm tra:

- Schema XSD **không tự thay kiểm tra quyền** và field minimization;
- Không bật external entity hoặc network resolution không cần: **XXE** có thể khiến parser truy cập tài nguyên ngoài dự kiến;
- Giới hạn kích thước, số node, nesting, entity expansion để giảm DoS;
- Dùng parser an toàn, không tự xây XML bằng nối chuỗi;
- Tránh giải mã HTML/XML theo nhiều lớp khiến nội dung vượt filter;
- Có allowlist namespace/element/attribute theo contract;
- Không tin file extension hoặc MIME do bên gửi khai báo;
- Khi ký XML, phải quan tâm canonicalization và vùng dữ liệu thực sự được ký, tránh nhầm một phần ký với toàn tài liệu.

**Ví dụ:** Một tệp `result.xml` có trường `<student privateNote="...">` ở attribute ngoài schema cũ; nếu importer chỉ đọc những phần cần nhưng vẫn lưu toàn bộ raw blob không thời hạn, dữ liệu thừa vẫn bị thu và có thể rò rỉ.

## 23. ZIP, archive và file nhị phân

Nén tệp có thể tiết kiệm băng thông nhưng tạo bề mặt tấn công:

| Vấn đề | Ví dụ | Kiểm soát |
| --- | --- | --- |
| Zip Slip/path traversal | Entry `../../private/file` | Chuẩn hóa và kiểm tra path sau giải nén trong sandbox |
| Archive bomb | File nhỏ giải nén thành khối lượng khổng lồ | Giới hạn uncompressed total bytes, số entry, tỉ lệ, độ sâu |
| Nested archive | ZIP bên trong ZIP nhiều tầng | Giới hạn recursion và loại file được phép |
| Symlink/hardlink | Entry dẫn ra ngoài thư mục | Không follow đường dẫn không được cho phép |
| Encrypted archive | Không quét được nội dung nếu không giải mã | Quy trình nhận khóa và scan sau giải mã hợp lệ |
| Executable disguised | File `grades.pdf.exe` | MIME/magic byte và allowlist, không tin tên |
| Duplicate names | Hai entry tên giống nhau | Quy tắc collision rõ, tránh ghi đè |
| Permission bits | Khôi phục file có quyền mở rộng | Áp quyền được kiểm soát, không kế thừa máy gửi |
| Hidden metadata | Tên file chứa người, lớp, ID | Sanitization và manifest giảm dữ liệu |
| Parser vulnerabilities | Thư viện giải nén lỗi | Dependency updates và sandbox |

### 23.1. Quy trình an toàn

Chỉ giải nén **sau khi** kiểm tra quyền nhận file, giới hạn đầu vào và xử lý nội dung trong vùng cách ly phù hợp; thiết lập quota CPU/disk/time, không có quyền ghi vào đường dẫn hệ thống và không thực thi file. Scan malware/sensitive data khi đã có khả năng đọc hợp pháp; không giữ cả archive và nội dung đã giải nén vô thời hạn chỉ vì thuận tiện.

**File ZIP có mật khẩu không thể thay thế quyền chia sẻ:** người có mật khẩu vẫn có thể đọc mọi file trong ZIP, bao gồm những người không thuộc scope nếu gói chứa nhiều tenant.

## 24. Parquet, Avro, ORC và chia sẻ dữ liệu phân tích

Định dạng cột/binary thường chứa schema, row groups, metadata hoặc thống kê cột. Một file Parquet có thể chứa **nhiều hàng và cột nhạy cảm hơn kết quả truy vấn hiển thị**, đặc biệt khi export trực tiếp từ warehouse.

Các kiểm soát:

- Đọc schema thực tế, không chỉ tên bảng/view.
- Chỉ export field whitelist và hàng thuộc đúng tenant, purpose, kỳ.
- Kiểm tra row group/statistics metadata có thể làm lộ thông tin ngoài mong muốn khi file được chia sẻ.
- Không mặc định pseudonym là anonymized; xem khả năng nối với crosswalk.
- Kiểm tra schema evolution: cột mới không tự được cấp cho mọi consumer.
- Giới hạn quyền đọc object bucket và query API; role “analyst read” không tự là quyền xuất file.
- Kiểm tra file có nén/mã hóa và lớp bảo vệ thực tế; format binary **không đồng nghĩa mã hóa**.
- Quản lý snapshot, file version, compaction, vacuum, retention và deletion semantics của lakehouse.
- Không nhầm kết quả “đã xóa row trong catalog” với mọi object vật lý và backup đã được xử lý.
- Phân biệt chia sẻ bảng qua warehouse với chia sẻ bản copy không thể thu hồi.

### 24.1. Cẩn trọng với đối tượng phân tích có khả năng suy luận

Báo cáo aggregate của nhóm chỉ có hai học viên có thể tiết lộ điểm theo hoàn cảnh dù không chứa ID. Tùy rủi ro cần ngưỡng nhóm, review truy vấn chồng lấp hoặc kỹ thuật bảo vệ thống kê phù hợp. **Không coi một file không có trường email là file vô danh chắc chắn.**

## 25. Format allowlist và Content-Type không được tin một mình

Một file upload có thể có:

- Tên `marks.csv` nhưng nội dung là ZIP hoặc executable;
- Header `Content-Type: application/pdf` do client tự điền dù bytes không phải PDF;
- Hai phần mở rộng, Unicode confusable hoặc path traversal;
- Nội dung đa định dạng (*polyglot*) mà mỗi parser hiểu khác nhau;
- Kích thước trên header khác kích thước thực;
- MIME khai báo đúng nhưng chứa macro/script/attachment nguy hiểm;
- File được parse đúng nhưng dữ liệu không hợp pháp về mục đích.

### 25.1. Những lớp kiểm tra ở đầu gửi và đầu nhận

1. **Business intake policy:** file này có được phép gửi/nhận cho mục đích này không?
2. **Protocol:** method, endpoint, authentication, signature và content length.
3. **Size/quantity limits:** bytes, số trang, số dòng, số cột, số entry, nesting, decompression.
4. **Extension + MIME + magic bytes:** phối hợp dấu hiệu, không tin một trường.
5. **Parser strictness:** an toàn với encoding, overflow, unknown fields, external entity và lỗi.
6. **Schema field-level:** kiểu, cột, tenant, ID, nguồn và độ mới.
7. **Content security:** malware, công thức, active content, metadata/attachment, sensitive data.
8. **Storage:** quarantine hợp lệ, encryption/ACL, TTL, không công khai.
9. **Post-validation release:** chỉ chuyển dữ liệu đã pass vào sink/mục đích được duyệt.
10. **Audit/result:** chỉ ghi status/metadata cần, tránh sao chép nội dung vào log.

**Quarantine vẫn là một hình thức lưu/xử lý**, cần điều kiện hợp pháp để nhận và kiểm tra. Nếu nguồn không đủ điều kiện, không dùng “quarantine vĩnh viễn” làm lý do nhận về trước rồi xem sau.

## 26. Toàn vẹn và tính xác thực: checksum, MAC và chữ ký

Các thuật ngữ này không giống nhau:

| Công cụ | Điều có thể kiểm tra | Giới hạn |
| --- | --- | --- |
| Checksum/cryptographic hash | Bytes file có giống giá trị đối chiếu không | Nếu attacker thay được cả file và hash, không xác minh nguồn |
| HMAC/MAC | Toàn vẹn và tính xác thực giữa bên giữ secret | Quản lý secret, luân chuyển, không tự chứng minh mục đích |
| Chữ ký số | Tính toàn vẹn và liên kết với khóa ký đã tin cậy | Phải xác minh chứng thư/khóa và phạm vi bytes được ký |
| TLS | Tính bí mật/toàn vẹn của một phiên truyền phù hợp | Không bảo vệ khi file đã nằm ở nguồn/đích |
| Hash trong manifest | Đối chiếu file nhận đủ phiên bản | Manifest phải được bảo vệ và gắn với batch/tenant |
| Timestamp + nonce | Giảm replay, phân biệt request cũ | Cần cửa sổ hiệu lực, trạng thái nonce/idempotency |
| Application ACK | Bên nhận xác nhận một giai đoạn | Không tự chứng minh đã dùng đúng purpose hay xóa |

### 26.1. Khi nào dùng manifest?

Với batch chứng chỉ được chuyển mỗi đêm, một **manifest** có thể chứa `batchId`, nguồn, người nhận, purpose ID, schema version, số file, số dòng, digest, timestamp và chính sách/phiên bản. Không cần ghi họ tên/email học viên vào tên file hay manifest khi có cách tham chiếu đủ dùng.

Quy trình:

1. Bên gửi tạo file theo schema và scope đã duyệt.
2. Bên gửi tính digest của **bytes thực** và ký manifest nếu yêu cầu tính xác thực đầu-cuối.
3. Bên nhận xác minh nguồn/khóa, manifest, timestamp và idempotency.
4. Bên nhận tính lại digest, đối chiếu số file/row/schema, từ chối lệch.
5. Chỉ ghi vào hệ thống đích sau validation; trả ACK theo các trạng thái nhận, kiểm tra và xử lý **riêng biệt**.

**Hash một file có chứa dữ liệu trái mục đích không làm file đó được phép chia sẻ**. Chữ ký bảo đảm “ai ký bytes này” theo mô hình tin cậy, không bảo đảm người ký có thẩm quyền pháp lý để tiết lộ dữ liệu.

## 27. Mã hóa nội dung và quản trị khóa

Mã hóa bản tin/file có thể giúp bảo vệ khi dữ liệu bị lộ trong lưu tạm hoặc vận chuyển qua nhiều bên trung gian. Cần thiết kế:

- **Mô hình khóa:** mỗi đối tác/loại file/mục đích có cơ chế phù hợp, không dùng một mật khẩu chung cho mọi export.
- **Người có quyền giải mã:** chỉ recipient được phép, xác minh danh tính và giữ key.
- **Rotation/revocation:** khóa hết hạn, người nhận rời đơn vị hoặc credential lộ được xử lý thế nào.
- **Key storage:** KMS/HSM hoặc kho khóa phù hợp, không hardcode trong source, wiki hay log.
- **Authenticated encryption:** dùng thuật toán/cơ chế được đánh giá để phát hiện sửa đổi, không tự xây mật mã mới.
- **Envelope encryption:** tách data encryption key và key-encryption key khi thích hợp.
- **Backup/recovery:** dữ liệu và khóa cần được bảo vệ; nếu mất khóa có thể mất khả năng khôi phục.
- **Scope:** không lấy “mã hóa toàn bộ file” làm thay thế field minimization hoặc quyền từng đối tượng.

**Không dùng thuật toán lỗi thời hoặc mật khẩu do tên trường/ngày sinh tạo thành**. Nếu phải truyền mật khẩu để mở file, kênh trao đổi và xác minh người nhận phải độc lập/phù hợp với rủi ro; không gửi cùng file trong cùng cuộc hội thoại mà không có bảo đảm bổ sung.

### 27.1. Không lẫn encryption với anonymization

Người có khóa vẫn giải mã được hồ sơ, nên dữ liệu đã mã hóa **vẫn có thể là dữ liệu cá nhân** và chịu nghĩa vụ tương ứng. Pseudonymization cũng không tự tương đương anonymization nếu còn đường liên kết tới danh tính.

## 28. Malware scanning, DLP và kiểm tra nội dung nhạy cảm

**Malware scanning** phát hiện một số tệp độc hại; **DLP (Data Loss Prevention)** hỗ trợ nhận diện/chặn luồng tiết lộ dữ liệu trái chính sách. Không công cụ nào tự chứng minh mục đích hợp lệ hoặc không có dữ liệu bị lộ.

| Kiểm soát | Có thể làm gì | Điểm mù |
| --- | --- | --- |
| Antivirus/malware scanner | Phát hiện mẫu/hoạt động nguy hiểm | Mã độc mới, file mã hóa chưa giải mã |
| Content type/magic | Phát hiện mismatch cơ bản | File hợp định dạng vẫn có dữ liệu thừa |
| DLP pattern matching | Nhận dạng ID, email, token, số theo pattern | False positive/negative, không hiểu mọi ngữ cảnh |
| Data classification/labels | Định hướng policy và tuyến chia sẻ | Nhãn sai hoặc không được cưỡng chế |
| Schema allowlist | Chặn trường ngoài contract | Giá trị trong trường hợp lệ vẫn có thể sai scope |
| Egress proxy | Kiểm soát domain/endpoint outbound | Payload bên trong không luôn đọc/hiểu được |
| Human review có giới hạn | Phân tích ngoại lệ và ngữ cảnh | Người review cũng có thể tiếp cận PII ngoài nhu cầu |
| Runtime tests | Chứng minh payload và recipient thật | Chỉ bao phủ kịch bản được thử |

### 28.1. Không tạo thêm lộ dữ liệu khi dùng scanner

Nếu đưa file thật lên một dịch vụ quét bên ngoài, đó **cũng là một luồng chia sẻ dữ liệu**. Cần đánh giá nhà cung cấp, vai trò, dữ liệu nào được gửi, retention và địa điểm xử lý. Khi có thể, dùng scanner do tổ chức quản lý, scan ở vùng được phép và chỉ đưa mẫu tối thiểu/giả lập vào kiểm thử.

## 29. Xử lý lỗi, retry và quan sát hệ thống

Lỗi transfer là nơi thường xuất hiện rò rỉ: service log nguyên HTTP request body, exception in JSON, file path chứa email hoặc nội dung CSV để debug.

### 29.1. Log nên có gì?

| Có thể hữu ích | Tránh theo mặc định |
| --- | --- |
| Transfer ID, batch/job ID | Full CSV/JSON/PDF |
| Sender/recipient registry reference | API token, key, signed URL |
| Purpose ID, policy/schema version | Full name/email/ID cá nhân không cần |
| Kênh và trạng thái xác minh | Certificate private key, passphrase |
| Số bản ghi/bytes được xử lý | Raw support note, health data |
| Digest/manifest ref nếu cần | File đính kèm hoặc dump memory |
| Thời điểm, retry count, error category | Header Authorization, cookie |
| Trạng thái từng đích theo quy trình | Nội dung dữ liệu của người khác trong lỗi |

Một digest của file không thay thế nguyên tắc giảm dữ liệu: với dataset nhỏ/đoán được, hash có thể hỗ trợ suy luận. Cần đánh giá mục đích, quyền truy cập và retention của bằng chứng.

### 29.2. Retry phải idempotent và không làm rộng phạm vi

Khi gửi lại batch sau timeout:

- Chỉ retry đúng **batch, version, recipient và purpose** đã duyệt.
- Không tự đổi endpoint sang host khác “cho chạy được”.
- Không xóa validation để tránh lỗi.
- Dùng idempotency key/nonce để tránh ghi trùng.
- Re-check token/policy/consent/rights theo điều kiện tại thời điểm chạy.
- Không giữ full payload trong DLQ vô thời hạn.
- Phân biệt transport ACK, validation ACK và business processing ACK.
- Khi bị từ chối vì pháp lý/purpose, **không retry tự động liên tục** như lỗi mạng.

## 30. Data contract chia sẻ có ràng buộc kênh và định dạng

Một hợp đồng dữ liệu giúp tránh tình trạng các nhóm tự chọn file/phương thức gửi, thêm cột hoặc thay người nhận mà không review.

```yaml
shareContractId: exam-schedule-disclosure-v2
owner: education_operations
purpose:
  id: approved_exam_schedule_notification
  reviewRef: PRIVACY-REVIEW-REQUIRED
  noticeRef: NOTICE-VERIFIED-BY-OWNER
source:
  system: course_exam_service
  tenantScope: school-A
recipient:
  registryRef: authorized-notification-processor
  roleReviewRef: PROCESSOR-ROLE-REVIEW
  authorizedPurpose: approved_exam_schedule_notification
data:
  subjectGroups: [registered_learners]
  allowlistFields:
    - tenantRef
    - recipientRef
    - courseRef
    - examAt
  excludedFields:
    - fullDateOfBirth
    - assessmentScore
    - healthNotes
    - rawSupportTicket
  maxRecordsPerBatch: 500
  dataClassReview: REQUIRED
format:
  type: application/json
  schemaRef: exam-schedule-notification-schema-v2
  rejectUnknownFields: true
  maxPayloadBytes: 2097152
transport:
  channel: https
  minimumProtocolPolicyRef: TLS-POLICY-CURRENT
  recipientIdentityRef: APPROVED-ENDPOINT-REGISTRY
  requestAuthentication: short_lived_scoped_token
  replayProtection: timestamp_and_idempotency
  requestSignature: optional_per_contract_review
security:
  logging: metadata_only
  temporaryObjectTTLRef: EXPORT-TTL-POLICY
  recipientAcknowledgement: required_when_applicable
lifecycle:
  destinationRetentionRef: PROCESSOR-RETENTION-APPROVED
  rightsChannelRef: RIGHTS-SYNC-CHANNEL
  expiryAction: delete_or_restrict_as_applicable
governance:
  approvalStatus: proposed_example_only
  requiredChangeReview:
    - new_recipient
    - new_field
    - new_purpose
    - new_transport
    - new_format
    - new_region
    - retention_change
```

**Đây là cấu hình giả lập**, không phải bằng chứng đã đủ căn cứ pháp lý. Tập policy thực phải nằm ở nơi có kiểm soát, có người phê duyệt và phiên bản; không cho bên gửi tự chỉnh `approvalStatus` hoặc `recipientIdentityRef` trong request để tự tạo quyền.

## 31. Ví dụ TypeScript: kiểm tra trước khi truyền

Một sender nên chỉ phát payload sau khi đã có **quyết định hợp lệ từ registry tin cậy**. Hàm sau minh họa **kiểm tra kỹ thuật** cho kênh, người nhận, tenant, purpose, format và trường dữ liệu; **không tự đưa ra kết luận pháp lý**.

```ts
type ShareContract = {
  contractId: string;
  approved: boolean;
  senderId: string;
  recipientId: string;
  tenantId: string;
  purposeId: string;
  dataClass: "ordinary_personal" | "sensitive_personal";
  allowedFields: readonly string[];
  allowedFormat: "json" | "csv";
  approvedChannel: "https" | "sftp";
  expiresAtMs: number;
};

type ShareRequest = {
  authenticatedSenderId: string;
  recipientId: string;
  tenantId: string;
  purposeId: string;
  format: "json" | "csv";
  channel: "https" | "sftp";
  fields: readonly string[];
  dataClass: ShareContract["dataClass"];
};

type ShareDecision =
  | { allow: true; contractId: string }
  | { allow: false; reason: string };

function validateShareScope(
  contract: ShareContract,
  request: ShareRequest,
  nowMs: number,
): ShareDecision {
  if (!contract.approved || nowMs >= contract.expiresAtMs) {
    return { allow: false, reason: "contract_not_active" };
  }
  if (request.authenticatedSenderId !== contract.senderId) {
    return { allow: false, reason: "sender_mismatch" };
  }
  if (request.recipientId !== contract.recipientId) {
    return { allow: false, reason: "recipient_mismatch" };
  }
  if (request.tenantId !== contract.tenantId) {
    return { allow: false, reason: "tenant_mismatch" };
  }
  if (request.purposeId !== contract.purposeId) {
    return { allow: false, reason: "purpose_mismatch" };
  }
  if (request.dataClass !== contract.dataClass) {
    return { allow: false, reason: "data_class_mismatch" };
  }
  if (
    request.format !== contract.allowedFormat ||
    request.channel !== contract.approvedChannel
  ) {
    return { allow: false, reason: "format_or_channel_denied" };
  }
  const allowed = new Set(contract.allowedFields);
  if (
    request.fields.length === 0 ||
    new Set(request.fields).size !== request.fields.length ||
    request.fields.some((field) => !allowed.has(field))
  ) {
    return { allow: false, reason: "field_scope_denied" };
  }
  return { allow: true, contractId: contract.contractId };
}
```

### 31.1. Điều ví dụ này chưa làm

- Không xác minh **điều kiện pháp lý** cho nội dung hoặc quyền của chủ thể; đó là review và policy riêng.
- Không xác minh identity của recipient qua TLS/OAuth; `recipientId` phải được bind bởi endpoint registry tin cậy.
- Không đọc payload và đảm bảo các key thực tế trùng `request.fields`. Phải parse/serialize theo schema được duyệt, kiểm tra **bytes cuối cùng**.
- Không kiểm tra row-level/tenant trong nguồn dữ liệu, trạng thái consent hoặc rights tại thời điểm sử dụng.
- Không kiểm tra checksum, ký số, retry, payload size, token scope, log, thời hạn file hay virus; cần các lớp khác.
- Không áp dụng trực tiếp cho export nhiều tenant; những trường hợp đó cần review riêng và phân vùng batch.
- Chữ `approved` trong biến ví dụ không thể được client tự cung cấp; production cần server-side registry có audit.
- Quyền view một record không tự thành quyền export toàn dataset.

**Mục tiêu:** người học hiểu **nơi đặt chốt** và những phần cần tích hợp, không nhầm đoạn code với thư viện mật mã hoặc giải pháp pháp lý sẵn sàng dùng.

## 32. Ví dụ Vitest: kiểm tra từ chối sai kênh và nội dung

```ts
import { describe, expect, it } from "vitest";

const contract: ShareContract = {
  contractId: "exam-notice-demo",
  approved: true,
  senderId: "course-exam-service",
  recipientId: "authorized-processor",
  tenantId: "school-A",
  purposeId: "exam_schedule_notice",
  dataClass: "ordinary_personal",
  allowedFields: ["tenantRef", "recipientRef", "courseRef", "examAt"],
  allowedFormat: "json",
  approvedChannel: "https",
  expiresAtMs: 2000000000000,
};

const valid: ShareRequest = {
  authenticatedSenderId: "course-exam-service",
  recipientId: "authorized-processor",
  tenantId: "school-A",
  purposeId: "exam_schedule_notice",
  dataClass: "ordinary_personal",
  fields: ["tenantRef", "recipientRef", "courseRef", "examAt"],
  format: "json",
  channel: "https",
};

const nowMs = 1900000000000;

describe("secure disclosure scope", () => {
  it("allows only the approved scope", () => {
    expect(validateShareScope(contract, valid, nowMs))
      .toEqual({ allow: true, contractId: "exam-notice-demo" });
  });

  it("denies another tenant", () => {
    expect(validateShareScope(
      contract,
      { ...valid, tenantId: "school-B" },
      nowMs,
    )).toEqual({ allow: false, reason: "tenant_mismatch" });
  });

  it("denies a different recipient even with HTTPS", () => {
    expect(validateShareScope(
      contract,
      { ...valid, recipientId: "unapproved-ai-vendor" },
      nowMs,
    )).toEqual({ allow: false, reason: "recipient_mismatch" });
  });

  it("does not reuse one purpose for another", () => {
    expect(validateShareScope(
      contract,
      { ...valid, purposeId: "marketing_segmentation" },
      nowMs,
    )).toEqual({ allow: false, reason: "purpose_mismatch" });
  });

  it("denies newly added sensitive fields", () => {
    expect(validateShareScope(
      contract,
      { ...valid, fields: [...valid.fields, "healthNotes"] },
      nowMs,
    )).toEqual({ allow: false, reason: "field_scope_denied" });
  });

  it("denies a channel or format not approved", () => {
    expect(validateShareScope(
      contract,
      { ...valid, format: "csv", channel: "sftp" },
      nowMs,
    )).toEqual({ allow: false, reason: "format_or_channel_denied" });
  });

  it("denies inactive or expired contracts", () => {
    expect(validateShareScope(
      { ...contract, approved: false },
      valid,
      nowMs,
    )).toEqual({ allow: false, reason: "contract_not_active" });
    expect(validateShareScope(
      contract,
      valid,
      contract.expiresAtMs,
    )).toEqual({ allow: false, reason: "contract_not_active" });
  });
});
```

Các bài test là **ví dụ minh họa, không được khẳng định đã chạy**. Trong triển khai, cần thêm integration tests cho endpoint/certificate và identity thật, serialization cuối cùng, tenant query, data minimization, mime/parser, CSV injection, signed URL, malware/quarantine, vendor acknowledgement và quyền chủ thể xuyên hệ thống.

## 33. Sau khi nhận: dùng, lưu, chia sẻ lại và thực hiện quyền

Một lần truyền thành công **chưa kết thúc nghĩa vụ bảo vệ dữ liệu**. Đích có thể lưu vào database, cache, logs, file staging, warehouse, gửi cho subprocessor, tạo AI feature hoặc snapshot. Các bản sao cần quản lý theo cùng **phạm vi mục đích và vai trò thực tế**, với điều kiện và retention của từng hoạt động.

| Giai đoạn tại đích | Câu hỏi cần trả lời | Bằng chứng |
| --- | --- | --- |
| Receive | Bên nhận xác thực đúng nguồn và scope chưa? | Verified receipt ID |
| Validate | Schema, checksum, tenant, data class và purpose đúng chưa? | Validation status |
| Import | Dữ liệu chỉ vào hệ thống đã duyệt chưa? | Sink mapping, job status |
| Use | Có consumer mới dùng ngoài mục đích không? | Access/purpose policy |
| Retain | File, log, backup giữ theo rule nào? | Retention policy/version |
| Change | Dữ liệu sửa/consent đổi có được đồng bộ không? | Versioned event và reconciliation |
| Rights | Ai thực hiện truy cập, cung cấp, sửa, hạn chế, phản đối, xóa? | Workflow/trạng thái từng bên |
| End | Hết mục đích hoặc hợp đồng thì trả/xóa/hạn chế thế nào? | Confirmation/verification theo scope |

### 33.1. Không nhầm ba mức xác nhận

- **Transport ACK:** bytes đã đến endpoint hoặc máy chủ.
- **Validation ACK:** nội dung được xác minh theo schema, checksum, nguồn và điều kiện kỹ thuật.
- **Processing ACK:** bản ghi đã được nhận vào chức năng nghiệp vụ theo scope.
- **Lifecycle/rights completion:** các yêu cầu liên quan vòng đời/quyền đã được xử lý và đối soát ở những nơi phải thực hiện.

Nếu vendor báo “HTTP 200” nhưng chưa xác minh schema, không kết luận dữ liệu đã được xử lý đúng. Nếu vendor trả “Deletion request received”, không kết luận **đã xóa xong**.

### 33.2. Sửa và xóa sau khi chuyển

Ví dụ một trường gửi bản sao chứng chỉ có tên học viên viết sai. Khi thông tin được đính chính, cần xác định ai có quyền sửa nguồn, bên nhận nào phải cập nhật, có nghĩa vụ giữ bản lịch sử không và cách đối soát. Nếu chủ thể yêu cầu xóa dữ liệu được gửi để quảng cáo, phải phân biệt hoạt động có thể phải dừng với chứng từ học vụ còn lý do xử lý độc lập. **Không có một lệnh “undo transfer” phổ quát**: file đã tải có thể tồn tại; quản trị bên nhận và hợp đồng phối hợp là thiết yếu.

### 33.3. Backup, DLQ và replay

Trong hệ thống sự kiện, một quyền xóa được phê duyệt có thể đã xóa row tại nguồn nhưng **DLQ/replay job** sau đó gửi lại bản cũ cho bên nhận. Cần có version/tombstone/restriction guard ở điểm xuất và điểm nhập, cùng quy trình restore áp dụng lại các quyết định quyền có hiệu lực. **Lưu một cờ deleted ở DB chính không tự vô hiệu dữ liệu trong file đã xuất hoặc backup của processor.**

## 34. Xử lý sự cố gửi sai người, sai payload hoặc sai kênh

Một sự cố chia sẻ có thể đến từ nhầm email, sai endpoint, đường truyền plaintext, file không được làm sạch, key lộ hoặc recipient chuyển tiếp ngoài mục đích. Nên có runbook theo **mức tác động đối với người bị ảnh hưởng**, không chỉ mức độ nghiêm trọng kỹ thuật.

### 34.1. Các bước phản ứng

1. **Phát hiện và báo cáo sớm:** người phát hiện ghi thời điểm, transfer/job ID, bên nhận theo registry, loại dữ liệu và tín hiệu sai; không đăng nguyên file vào kênh công khai.
2. **Giới hạn tác động:** tạm dừng luồng, thu hồi token/link nếu phù hợp, chặn consumer, yêu cầu bên nhận không sử dụng/chia sẻ tiếp theo quy trình.
3. **Bảo toàn bằng chứng tối thiểu:** policy version, checksum/manifest, bytes/số bản ghi, endpoint, trạng thái download/recipient acknowledgement; không tự ý xóa chứng cứ cần cho điều tra.
4. **Xác định phạm vi:** bao nhiêu người, loại dữ liệu, người nhận thật, có file đã tải/forward, có thông tin trẻ em/nhạy cảm không.
5. **Đánh giá nghĩa vụ:** Privacy/Legal/Security xem mức rủi ro và thời hạn/điều kiện thông báo theo luật thực sự áp dụng. Nhân viên không tự kết luận nghĩa vụ chỉ vì “đã xin bên nhận xóa”.
6. **Khắc phục:** sửa data contract, endpoint registry, sender/recipient validation, export permission, UI xác nhận hoặc kênh gửi.
7. **Phối hợp sau sự cố:** lấy trạng thái xử lý và bằng chứng từ bên nhận, theo dõi hành động còn mở.
8. **Diễn tập lại:** kiểm thử tình huống tương tự bằng dữ liệu giả lập và cập nhật chương trình đào tạo.

### 34.2. Không hứa điều không chứng minh được

Có thể ghi nhận “đã thu hồi quyền truy cập link” khi đúng; **không nên nói “không ai đã đọc file”** nếu chưa có bằng chứng phù hợp. Ngay cả khi provider có access log, log không phải bảo đảm tuyệt đối rằng dữ liệu chưa được xem qua các đường khác. Báo cáo trung thực về phạm vi đã biết, điều chưa rõ và hành động tiếp theo.

## 35. Release gate và kiểm soát liên tục

### 35.1. Những thay đổi phải kích hoạt đánh giá lại

- Thêm cột, độ nhạy, loại đối tượng hoặc số lượng dữ liệu.
- Đổi người nhận, webhook URL, email hộp thư, region hoặc subprocessor.
- Chuyển format từ aggregate JSON sang CSV raw/Excel.
- Bật field mới trong API response hoặc nested object.
- Chuyển từ báo cáo chất lượng sang AI/marketing/đối tác khác.
- Tăng retention của staging, topic, file, log hoặc object storage.
- Thay authentication/token, TLS termination, certificate, secrets hoặc key.
- Thay thiết kế consent, quyền hoặc dữ liệu chủ thể có trạng thái đặc biệt.
- Bật chức năng export/download/file forwarding mới.
- Di chuyển từ SFTP sang cloud shared bucket hoặc từ portal sang email.
- Đổi parser/serializer, spreadsheet library, archive utility, API gateway.
- Phát hiện export lặp, lỗi tenant, false-negative DLP hoặc incident.

### 35.2. Các cổng trong CI/CD và runtime

| Cấp kiểm thử | Nên phát hiện | Ví dụ |
| --- | --- | --- |
| Static/schema review | Trường/format mới, code serialize toàn object | PR diff và data contract |
| Unit | Purpose/tenant/recipient/field checks | Hàm từ chối sai scope |
| API integration | TLS/auth, response và endpoint | Network payload đúng whitelist |
| File integration | CSV/Excel/PDF/ZIP thật | Không có dữ liệu ẩn, formula execution risk |
| Object storage | ACL, signed URL expiry, link sharing | Chỉ đúng principal tải |
| Event/queue | ACL, replay, DLQ, retry | Không phát lại dữ liệu bị hạn chế |
| Vendor sandbox | Schema contract, ACK và errors | Bên nhận không log full payload |
| Restore/tabletop | Rights/retention và incident | Quyền vẫn hiệu lực sau snapshot |
| Production monitoring | Schema/purpose drift, key expiry | Alert/tạm dừng khi vi phạm |

**Không chạy thử an ninh trên hồ sơ cá nhân thật khi không có điều kiện và biện pháp phù hợp.** Ưu tiên synthetic data, tenant giả lập, tài khoản kiểm thử và contract fixture. Nếu cần kiểm thử trên production, phải có scope và biện pháp giảm rủi ro riêng.

## 36. Ma trận kiểm thử kiểm soát đường truyền và định dạng

Các tình huống sau dùng làm danh mục kiểm thử cho người học và đội triển khai; **không phải tất cả đều áp dụng nguyên vẹn cho mọi kênh**.

| ID | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| SHARE-01 | Truyền file chứa email qua HTTP plaintext | Từ chối theo transport policy |
| SHARE-02 | HTTPS dùng chứng thư không tin cậy | Client không bỏ qua certificate validation |
| SHARE-03 | Certificate hợp lệ cho domain khác | Hostname mismatch bị từ chối |
| SHARE-04 | Client cấu hình `verify=false` để “sửa lỗi” | Test/config review báo lỗi |
| SHARE-05 | TLS kết thúc ở proxy, chặng sau không được bảo vệ phù hợp | Review và giảm rủi ro đoạn nội bộ |
| SHARE-06 | mTLS client hợp lệ nhưng không được cấp quyền dataset | Application authorization từ chối |
| SHARE-07 | Token API còn hiệu lực nhưng scope không cho export | Từ chối action-level |
| SHARE-08 | Token/service account của tenant A gọi dữ liệu B | Backend chặn cross-tenant |
| SHARE-09 | Tên đối tác trong request khác recipient registry | Từ chối/chuyển review |
| SHARE-10 | Người vận hành tự thay webhook URL sang host lạ | Change approval/endpoint allowlist chặn |
| SHARE-11 | Đối tác đổi email người nhận sau phê duyệt | Khóa recipient và reapproval khi cần |
| SHARE-12 | File mã hóa nhưng chứa trường sức khỏe ngoài mục đích | Field/purpose validation fail |
| SHARE-13 | HMAC header bị sửa sau khi ký | Signature verification fail |
| SHARE-14 | HMAC đúng nhưng tenant trong event sai | Tenant/business gate fail |
| SHARE-15 | Gửi lại webhook cùng event ID | Idempotency không tạo bản ghi lặp |
| SHARE-16 | Replay event cũ với timestamp ngoài cửa sổ | Anti-replay từ chối |
| SHARE-17 | Parser serialize lại JSON trước khi verify raw-body HMAC | Kiểm tra đúng bytes và phát hiện mismatch |
| SHARE-18 | Tên file có traversal `../` | Từ chối/chuẩn hóa an toàn |
| SHARE-19 | SFTP host key bị thay bất ngờ | Không tự bỏ qua host identity |
| SHARE-20 | SFTP account của đối tác A đọc thư mục B | ACL/chroot hoặc isolation chặn |
| SHARE-21 | Batch chưa upload xong được ETL import | Manifest/atomic completion ngăn |
| SHARE-22 | File import bị đổi bytes nhưng manifest cũ | Digest/signature đối chiếu thất bại |
| SHARE-23 | Bên gửi gửi hash trong cùng kênh không được xác thực | Không coi hash đơn lẻ là proof of origin |
| SHARE-24 | Email autocomplete chọn người ngoài hợp đồng | Recipient verification và cảnh báo/chặn |
| SHARE-25 | Mật khẩu ZIP gửi cùng email đính kèm | Policy yêu cầu cơ chế bảo vệ phù hợp hơn |
| SHARE-26 | CC lộ email của nhiều học viên | Không gửi danh sách ngoài phạm vi |
| SHARE-27 | File chứa PII được gửi tới mailbox chung rộng quyền | Recipient/access review fail |
| SHARE-28 | Signed URL sống lâu hơn hợp đồng cho phép | Expiry/cleanup policy fail |
| SHARE-29 | Signed URL được chuyển tiếp cho người khác | Cân nhắc portal auth/recipient binding |
| SHARE-30 | Đã revoke link nhưng người nhận tải file trước đó | Không tuyên bố đã thu hồi bản sao đã tải |
| SHARE-31 | Object bucket mặc định public | Storage ACL test fail |
| SHARE-32 | Link URL chứa email học viên/query token | Không ghi PII/secret vào URL |
| SHARE-33 | JSON serializer tự gửi cột `healthNotes` mới | Unknown-field allowlist chặn |
| SHARE-34 | JSON có nested `debug.rawRequest` nhạy cảm | Schema/content review phát hiện |
| SHARE-35 | Client khai purpose hợp lệ nhưng backend không xác minh | Deny trusted-purpose mismatch |
| SHARE-36 | Batch export có ID từ hai tenant | Xác minh từng record, không chỉ header |
| SHARE-37 | CSV chứa giá trị bắt đầu bằng `=` khi mở bảng tính | Không cho thực thi công thức từ data không tin cậy |
| SHARE-38 | CSV có newline/quote/delimiter trong trường | Parser round-trip đúng cột và dữ liệu |
| SHARE-39 | Mã học viên có số 0 đầu bị spreadsheet làm mất | Xuất/nhập text không sai định danh |
| SHARE-40 | CSV thiếu encoding contract | Không tự nhập sai tên hoặc ghép người |
| SHARE-41 | Excel có hidden sheet của trường khác | Không gửi file chứa sheet ngoài scope |
| SHARE-42 | Workbook chứa liên kết ngoài/pivot cache nhạy cảm | Loại/giới hạn nội dung không cần |
| SHARE-43 | File `.xlsm` có macro nhưng đổi tên `.xlsx` | Nhận dạng nội dung, không tin extension |
| SHARE-44 | PDF dùng hình chữ nhật che số định danh | Redaction text/object check fail |
| SHARE-45 | PDF còn attachment/metadata chứa email và tên riêng | Metadata/attachment scan phát hiện |
| SHARE-46 | PDF chữ ký số mất hiệu lực sau thay đổi | Không tuyên bố chữ ký cũ còn hợp lệ |
| SHARE-47 | XML parser bật external entity | Parser hardening test fail |
| SHARE-48 | XML có element/attribute ngoài XSD cho phép | Từ chối hoặc xử lý an toàn theo contract |
| SHARE-49 | ZIP chứa `../../outside.txt` | Giải nén sandbox không viết ra ngoài |
| SHARE-50 | ZIP nhỏ nhưng giải nén gấp nhiều lần quota | Giới hạn uncompressed size/recursion |
| SHARE-51 | Archive có executable disguised | File allowlist/content scan chặn |
| SHARE-52 | Parquet export theo view nhưng file chứa cột raw thêm | Kiểm tra schema/row groups và scope |
| SHARE-53 | Dữ liệu giả danh được gọi là vô danh tuyệt đối | Đánh giá linkability và mapping |
| SHARE-54 | Dashboard aggregate nhóm chỉ một học viên | Disclosure guard chặn suy luận |
| SHARE-55 | Data contract đổi từ tổng hợp sang row-level mà không review | Schema/purpose change gate chặn |
| SHARE-56 | Event consumer mới là marketing CRM | Không tự cho đọc topic học vụ |
| SHARE-57 | DLQ giữ payload cá nhân vô thời hạn | TTL/ACL và cleanup test fail |
| SHARE-58 | Log ghi nguyên Authorization header hoặc signed URL | Redaction test fail |
| SHARE-59 | Retry tự đổi endpoint sau lỗi mạng | Không cho failover sang đích chưa duyệt |
| SHARE-60 | Vendor ACK HTTP 200 nhưng schema lỗi | Không coi business processing thành công |
| SHARE-61 | Vendor báo đã nhận yêu cầu xóa, chưa xác nhận hoàn tất | Rights workflow còn pending |
| SHARE-62 | Restore khôi phục file đã xử lý quyền xóa | Rights reapply/reconciliation |
| SHARE-63 | Học viên A yêu cầu bản sao, export cả bài nhóm của B | Loại/bảo vệ thông tin người khác |
| SHARE-64 | Có certificate ký nhưng chữ ký không phủ file phụ | Kiểm tra phạm vi chữ ký/manifest |
| SHARE-65 | Người nhận chuyển file sang AI vendor ngoài thỏa thuận | Downstream-use governance chặn/khắc phục |
| SHARE-66 | Cloud storage region/remote support đổi | Đánh giá khu vực và điều kiện chuyển dữ liệu |
| SHARE-67 | File scanner ngoài tổ chức nhận bản nhạy cảm không review | Chặn/đánh giá riêng processor và mục đích |
| SHARE-68 | Người dùng có quyền view nhưng gọi export toàn kho | Export authorization riêng, volume và purpose |
| SHARE-69 | Content-Type khai PDF nhưng bytes khác | MIME/magic/parser verification |
| SHARE-70 | Công cụ trả lỗi đầy đủ nội dung file gửi | Error response/log minimization |
| SHARE-71 | File upload đúng schema nhưng chứa dữ liệu trẻ em ngoài scope | Legal/data-class gate không cho dùng |
| SHARE-72 | Signed URL được ghi vào telemetry ứng dụng | Scanner/logging phát hiện capability leak |

### 36.1. Kỳ vọng đối với bộ test

Mỗi case nên có **dữ liệu giả lập, actor, recipient, source, tenant, purpose, loại dữ liệu, transport, format, policy/schema version, thao tác, expected result, evidence và owner**. Cần kiểm tra **cả bytes/file thật và downstream**, không chỉ trạng thái HTTP 200. Một test qua được ở nguồn không đủ nếu người nhận lưu bản sao ngoài scope.

## 37. Case study xuyên suốt: chuyển kết quả thi cho đơn vị cấp chứng chỉ

### 37.1. Bối cảnh

Nền tảng A quản lý học viên của ba trường X, Y, Z. Sau kỳ thi cuối khóa, A phải cung cấp cho tổ chức C dữ liệu cần để đối chiếu chứng chỉ. Hệ thống hiện có:

- `identity_service`: tài khoản, email, số điện thoại;
- `assessment_service`: điểm, mã bài thi, kết luận đạt/chưa đạt;
- `submission_store`: bài làm, file, ảnh;
- `support_service`: ticket, trong đó có ghi chú nhạy cảm;
- `event_bus`: trạng thái thi;
- `export_worker`: tạo CSV/XLSX/PDF/ZIP;
- `portal_storage`: file tạm và signed URL;
- `certificate_partner_api`: endpoint HTTPS của đơn vị C;
- `rights_orchestrator`: xử lý sửa, cung cấp và xóa dữ liệu theo điều kiện.

Một nhân viên học vụ muốn “gửi hết cho chắc” và lấy `SELECT *` từ ba bảng, tạo Excel có sheet ẩn chứa ghi chú hỗ trợ, nén ZIP bằng mật khẩu. Ban đầu file được gửi qua email đính kèm. Một đồng nghiệp đề xuất dùng API HTTPS với token của bên C nhưng chưa định nghĩa schema; một người khác muốn thêm marketing CRM vào luồng để quảng cáo chứng chỉ.

### 37.2. Phân loại trước khi chọn kênh

| Câu hỏi | Cần làm rõ |
| --- | --- |
| Mục đích thật | Xác minh/cấp chứng chỉ, không mặc định quảng cáo |
| Vai trò A và C | Ai quyết định mục đích và lưu giữ, ai là processor/controller? |
| Dữ liệu cần | ID theo scope, kết quả đủ, trạng thái/phiên bản và chứng chỉ nếu cần |
| Dữ liệu không cần | Ghi chú hỗ trợ, ngày sinh đầy đủ, sức khỏe, bài làm chi tiết nếu không cần |
| Nhóm chủ thể | Người học thuộc trường nào, có trẻ em/nhạy cảm không? |
| Điều kiện xử lý | Quyền chuyển và quyền tiếp nhận theo luật, thỏa thuận, notice |
| Người nhận | Endpoint/tài khoản C đã được duyệt, có thay đổi gần đây không? |
| Kênh | API có hợp đồng schema hay portal có quyền và TTL, không gửi tùy tiện |
| Format | JSON whitelist hoặc file cấu trúc tối thiểu, không copy workbook gốc |
| Vòng đời | Khi sửa điểm/thu hồi chứng chỉ, C nhận cập nhật và xử lý thế nào? |

### 37.3. Kiến trúc đề xuất

```mermaid
flowchart TD
    S["Assessment Source of Truth"] --> P["Purpose/Legal/Recipient Gate"]
    P --> Q{"Scope đã được duyệt?"}
    Q -->|"Không"| STOP["Từ chối hoặc yêu cầu thu hẹp"]
    Q -->|"Có"| E["Extractor: đúng trường + đúng tenant"]
    E --> V["Schema/quality/format validation"]
    V --> C["Checksum/manifest + log tối thiểu"]
    C --> T["HTTPS có auth hoặc portal/SFTP phù hợp"]
    T --> R["Recipient C: verify auth + schema + digest"]
    R --> ACK["Receive/validate/process ACK riêng"]
    R --> DB[("Certificate Records with retention")]
    DB --> RIGHTS["Correction/rights synchronization"]
    RIGHTS --> S
    ACK --> AUD["Reconciliation và audit"]
    RIGHTS --> AUD
```

### 37.4. So sánh ba lựa chọn

**Phương án 1 — Excel nén ZIP gửi email:** Có thể gây lỗi người nhận, sheet ẩn, macro/formula, mật khẩu và bản sao hộp thư. Chỉ cân nhắc nếu mục đích, dữ liệu, người nhận, format, cơ chế bảo vệ và chính sách thật sự cho phép; không là phương án mặc định “chắc chắn an toàn”.

**Phương án 2 — Portal riêng, file tải có hạn:** Cho phép xác thực người nhận và quản lý file tạm tốt hơn. Vẫn cần kiểm tra **nội dung file, link bị chuyển tiếp, bản đã tải, người nhận và retention**.

**Phương án 3 — API HTTPS với JSON schema whitelist:** Dễ tự động hóa, kiểm tra identity, purpose, tenant và chất lượng theo record. Vẫn cần token scope, field allowlist, rate limit, chứng cứ nhận và quyền ở bên C. **Một API gửi đúng JSON không tự bảo đảm nơi nhận không chuyển tiếp ngoài mục đích.**

### 37.5. Bộ chấp nhận trước go-live

1. Test nguồn dữ liệu X/Y/Z tách rõ; không có hồ sơ của trường khác.
2. File/API chỉ chứa trường được chứng minh cần cho chứng chỉ.
3. Không có ghi chú sức khỏe, nội dung bài làm, cột ẩn hoặc metadata không cần.
4. Kiểm tra điều kiện chia sẻ và thông tin minh bạch theo luật áp dụng.
5. Đích được xác thực/có trong registry, cùng mục đích và format đã duyệt.
6. TLS và chứng thư được xác minh qua mọi hop liên quan; token được scope và xoay vòng.
7. Manifest/digest/ACK chứng minh bản nhận đúng bytes/phiên bản khi cần.
8. Không có CSV formula injection hoặc PDF redaction lỗi khi format đó được dùng.
9. Không có log nguyên payload, mật khẩu, link hoặc token trong hệ thống.
10. Có test chỉnh sửa điểm, thu hồi chứng chỉ và đồng bộ quyền theo phạm vi.
11. File tạm, DLQ, vendor và backup có retention và cleanup.
12. Marketing/AI không thể subscribe hay tái sử dụng file theo mục đích chưa được duyệt.
13. Có điều kiện dừng khi nguồn/recipient/schema thay đổi hoặc test fail.
14. Sự cố gửi nhầm có đầu mối và runbook, không hứa có thể thu hồi mọi bản đã tải.

**Tiêu chuẩn kết luận:** “Đã chuyển thành công” chỉ đúng cho giai đoạn transport. “Chia sẻ đáp ứng kiểm soát” cần có **bằng chứng trước truyền, khi truyền, tại đầu nhận và sau khi tiếp nhận**, cùng hạn chế/rủi ro còn lại được ghi nhận.

## 38. Những phản mẫu phổ biến

| Phản mẫu | Vì sao sai | Biện pháp thay thế |
| --- | --- | --- |
| “Có HTTPS là đủ” | Không kiểm tra purpose, nội dung, người nhận | Legal/purpose/recipient + schema/transport gate |
| “Mã hóa ZIP rồi gửi ai cũng được” | Người nhận và phạm vi vẫn có thể sai | Recipient authorization và field minimization |
| “Mật khẩu cùng email cho tiện” | Mất lợi ích tách kênh và xác minh | Kênh trao khóa được bảo vệ phù hợp |
| “Tên file chứa tenant nên đúng tenant” | Tên là metadata dễ giả | Tenant từ backend/source query |
| “Đổi đuôi thành PDF là an toàn” | Nội dung/metadata/attachment vẫn còn | Format-aware validation |
| “Ẩn sheet Excel là đã xóa dữ liệu” | Bytes vẫn chứa sheet/cột | Tạo file mới từ whitelist |
| “Che chữ bằng ô màu trong PDF” | Text/đối tượng vẫn có thể đọc | Redaction đúng và xác minh |
| “CSV chỉ là text, không thể nguy hiểm” | Spreadsheet có thể diễn giải công thức | Format-specific sanitization và test |
| “JSON có TLS nên có thể SELECT *” | TLS không giảm payload | Explicit DTO/schema và reject unknown |
| “Content-Type do browser gửi là đáng tin” | Client có thể giả | Magic bytes, parser và chính sách |
| “Chỉ scan virus là đủ” | Sai purpose/field không phải malware | Kiểm tra privacy và schema riêng |
| “Có checksum nghĩa là bên nhận đáng tin” | Hash không xác thực nguồn nếu không bảo vệ | Signature/MAC và recipient review |
| “Webhook có HMAC thì tin mọi event” | Nội dung ký vẫn có thể sai tenant/role | Object/purpose/rights validation |
| “Vendor HTTP 200 là đã xóa dữ liệu” | 200 có thể là receipt | Business/lifecycle ACK riêng |
| “Signed URL hết hạn là file đã xóa” | Object/bản tải vẫn còn | Object TTL + downstream governance |
| “Read-only warehouse không xuất được” | SELECT có thể tạo bản sao | Export/egress policy |
| “Quarantine cho phép nhận dữ liệu bất kỳ” | Nhận/lưu cũng là xử lý | Condition gate trước tiếp nhận |
| “Đã ẩn email nên Parquet vô danh” | Có token/metadata và khả năng liên kết | Linkability review |
| “Kỹ sư đặt secret vào log để debug” | Log mở đường lộ mới | Safe logging và secrets management |
| “Lỗi mạng thì retry sang URL khác” | Có thể đổi người nhận/region | Fail closed; approved endpoint list |
| “Báo gửi nhầm qua email công cộng kèm file” | Làm lộ thêm bản sao | Incident channel có kiểm soát |

## 39. Checklist kiểm soát đường truyền và định dạng

- [ ] Đã xác định mục đích, điều kiện xử lý, nguồn và những người bị ảnh hưởng.
- [ ] Đã phân định vai trò, trách nhiệm bên gửi/bên nhận và bên xử lý tiếp theo.
- [ ] Có recipient registry, endpoint/địa chỉ nhận được xác minh; thay đổi đích có review.
- [ ] Thông báo, sự đồng ý hoặc ngoại lệ có bằng chứng khi điều kiện áp dụng đòi hỏi.
- [ ] Có field/record/time/tenant allowlist; **không** xuất full object hoặc `SELECT *` mặc định.
- [ ] Có data contract/version, schema, format, content-type, kích thước và retention.
- [ ] Có kiểm tra nhóm dữ liệu nhạy cảm, trẻ em và thông tin người thứ ba khi liên quan.
- [ ] Lựa chọn kênh HTTPS/SFTP/portal/queue/email theo rủi ro và nhiệm vụ.
- [ ] Client xác minh certificate/hostname, không bỏ qua TLS validation.
- [ ] Đã đánh giá TLS termination và đường hop sau proxy/load balancer.
- [ ] Token/credential được scope theo service, mục đích, người nhận, thời hạn; secret không nằm trong log.
- [ ] Với webhook, raw-body signature, timestamp, replay/idempotency và tenant policy được áp dụng khi cần.
- [ ] Với SFTP, host key, user isolation, quyền thư mục và batch completion được kiểm tra.
- [ ] Với email, địa chỉ/CC/BCC được xác minh; không lộ thông tin ở subject/filename.
- [ ] Với signed URL, object private, người tải đúng scope, TTL ngắn và cleanup tệp tạm.
- [ ] Không nhầm revoke URL với thu hồi bản sao đã tải.
- [ ] API/JSON kiểm tra schema field và nested data, không tin purpose/tenant từ client.
- [ ] CSV/TSV xử lý encoding, delimiter, type inference, formula injection.
- [ ] XLSX kiểm tra hidden sheets/rows, comments, formulas, external links, metadata.
- [ ] PDF redaction xóa nội dung thực, kiểm tra attachments/metadata và chữ ký khi có.
- [ ] XML dùng parser an toàn, giới hạn external entities, nesting và schema.
- [ ] ZIP/archive kiểm tra đường dẫn, kích thước sau giải nén, số entry, symlinks.
- [ ] Parquet/Avro/ORC xuất đúng schema, quyền object, thống kê metadata và retention.
- [ ] Có kiểm tra hash/signature/manifest theo yêu cầu integrity và nguồn tin cậy.
- [ ] Có cơ chế mã hóa payload/file và quản trị khóa khi cần, không tự làm mật mã.
- [ ] File staging/quarantine và dữ liệu giải nén có TTL, least privilege và quét phù hợp.
- [ ] DLP/malware scanner không tạo thêm luồng chia sẻ không được review.
- [ ] Log, lỗi, retry và DLQ không lưu full payload/token/link ngoài nhu cầu.
- [ ] Phân biệt transport receipt, validation, processing và rights completion.
- [ ] Có lineage/bên nhận/retention để xử lý sửa, hạn chế, phản đối, xóa khi áp dụng.
- [ ] Có kiểm tra restore/replay không làm dữ liệu bị hạn chế/xóa quay lại.
- [ ] Có runbook sự cố gửi nhầm, đầu mối, cách giảm tác động và đánh giá thông báo.
- [ ] Có test negative theo channel, file content, actor, tenant, purpose và recipient.
- [ ] Có giám sát khi schema, URL, certificate, region, recipient hoặc format đổi.
- [ ] Bằng chứng audit đủ giải trình, không chép lại toàn bộ dữ liệu cá nhân.

## 40. Câu hỏi tự kiểm tra và bài tập

### 40.1. Câu hỏi

1. Vì sao HTTPS không thể chứng minh một tập dữ liệu được phép chia sẻ?
2. Phân biệt đường truyền với định dạng bằng ví dụ gửi báo cáo chứng chỉ.
3. Khi một đối tác đổi domain nhận webhook, những kiểm tra nào phải thực hiện?
4. Khác biệt giữa server-authenticated TLS, mTLS, OAuth token và HMAC request signature?
5. TLS ở ingress có bảo vệ toàn bộ đường tới vendor sau proxy không?
6. Một bản ghi có đủ mã hóa nhưng chứa dữ liệu ngoài purpose, phải xử lý thế nào?
7. Vì sao checksum đơn lẻ không đủ xác minh người gửi?
8. Sự khác nhau giữa receipt ACK, validation ACK, processing ACK và erasure completion?
9. Tại sao file CSV có thể chứa công thức nguy hiểm dù chỉ là text?
10. Vì sao dùng “Add apostrophe” đơn giản có thể cần kiểm tra với spreadsheet đích?
11. Điều gì khiến mã học viên có số 0 đầu bị thay đổi khi import vào Excel?
12. Hidden sheet, pivot cache và metadata trong workbook có thể gây lộ dữ liệu nào?
13. Vì sao hình chữ nhật đen trong PDF không tự là redaction?
14. Những lỗi nào xảy ra nếu XML parser cho phép external entity không cần thiết?
15. Zip Slip và ZIP bomb khác nhau ở đâu?
16. Một Parquet không có cột email đã chắc là vô danh chưa?
17. Signed URL có thể bị chuyển tiếp và vì sao hết hạn link không đồng nghĩa xóa file?
18. Một exporter được quyền VIEW có tự được quyền EXPORT không?
19. Vì sao webhook có HMAC hợp lệ vẫn cần kiểm tra tenant và purpose?
20. Khi vendor nói “đã nhận lệnh xóa”, bước nào còn cần kiểm chứng?
21. Retry/backfill có thể khiến một quyết định rút consent mất hiệu lực thực tế thế nào?
22. DLP scanner có thể làm phát sinh một luồng chia sẻ dữ liệu mới ra sao?
23. Một tên file chứa email có thể lộ dữ liệu qua những nơi nào?
24. Khi nào nên yêu cầu ký manifest và quản lý khóa theo từng đối tác?
25. Một báo cáo thống kê nhóm nhỏ không chứa ID có thể vẫn tiết lộ cá nhân ra sao?
26. Tại sao file “đã được scan sạch virus” chưa chứng minh đúng mục đích?
27. Trong một sự cố gửi nhầm, vì sao nên giữ metadata tối thiểu thay vì copy file đi điều tra?
28. Những thay đổi nào kích hoạt lại review transport và format?
29. Làm sao chứng minh không có trường mới rò rỉ từ serializer sau migration?
30. Làm sao biết người nhận có thể dùng, lưu và xóa dữ liệu đúng phạm vi sau chuyển?

### 40.2. Bài tập tổng hợp

Nền tảng học tập A quản lý ba trường X, Y và Z. Đơn vị C được giao xác minh chứng chỉ; nhà cung cấp M gửi thông báo qua API; bộ phận Marketing muốn dùng danh sách điểm để phân nhóm quảng cáo. Tình trạng hiện tại:

- Một workflow gửi tệp Excel có hidden sheet qua email.
- Một luồng JSON dùng `SELECT *` từ `student_record`.
- Một webhook nhận `CertificateValidated` nhưng không kiểm tra chữ ký và nonce.
- Một object storage export link có thời hạn 30 ngày, ai có link đều tải được.
- Một data lake có Parquet chứa token học viên và có bảng crosswalk riêng.
- Một nhà cung cấp phản hồi “đã nhận yêu cầu xóa” nhưng chưa xác nhận xóa.
- Một dịch vụ logging lưu cả Authorization header và request body.

Hãy:

1. Lập bản đồ **nguồn → transform → kênh → định dạng → người nhận → downstream → retention** cho từng luồng.
2. Phân định **mục đích nào đã được xem xét, mục đích nào cần review riêng**, và vai trò các bên theo từng hoạt động.
3. Lập **bảng field allowlist** cho dữ liệu C cần để xác minh chứng chỉ; giải thích các trường bị loại.
4. Thiết kế kênh thay cho email workbook nguyên gốc: cổng tải hay API? Nêu tradeoff.
5. Xây recipient registry với identity, domain, credential, purpose, region, owner và mốc review.
6. Phác data contract YAML có schema version, format, limits, TLS/auth, ACK và retention.
7. Viết JSON Schema cho thông báo chứng chỉ có `additionalProperties: false`, giới hạn kiểu, độ dài và trường bắt buộc.
8. Mô tả kiểm tra raw-body signature, timestamp, nonce và idempotency cho webhook.
9. Thiết kế kiểm tra CSV formula injection, hidden Excel sheets, PDF metadata/redaction và ZIP bomb bằng file giả lập.
10. Viết **ít nhất 15 ca kiểm thử âm tính** cho sai endpoint, certificate, purpose, tenant, recipient, field, MIME và quyền download.
11. Mô tả manifest/hash/chữ ký nếu batch cần bảo đảm integrity đầu-cuối; nêu rõ checksum khác bằng chứng pháp lý.
12. Lập vòng đời file tạm, log, DLQ, warehouse và backup; xử lý xóa/hạn chế khi áp dụng.
13. Thiết kế quy trình điều tra tình huống gửi nhầm file ngoài tenant mà không sao chép dữ liệu thêm vào chat/ticket.
14. Đề xuất các CI checks và runtime alerts khi schema, URL, key, region hoặc consumer thay đổi.
15. Trình bày bằng chứng nào cho thấy **người nhận, nội dung, kênh và vòng đời** đã được kiểm soát, không chỉ “API trả 200”.

**Tiêu chí đánh giá:** Kết quả phải thể hiện rõ **mục đích/điều kiện, người gửi và bên nhận, dữ liệu tối thiểu, xác thực và bảo vệ mỗi hop, định dạng đã kiểm tra, không tạo bản sao thừa, quyền chủ thể và hậu kiểm**. Không chấp nhận lập luận “đã nén ZIP/đã dùng HTTPS nên xong”.

## 41. Ghi nhớ và tài liệu tham khảo

- **Kiểm soát đường truyền và định dạng là hai lớp bổ sung**, đều cần cùng với đánh giá mục đích và bên nhận.
- **Bảo mật kênh không hợp thức hóa nội dung.** HTTPS/mTLS, SFTP, chữ ký số, ZIP có mật khẩu không chứng minh quyền chia sẻ.
- **Dữ liệu ít nhất trước khi serialize:** chỉ gửi đúng trường, người, tenant, thời điểm và mục đích.
- **Xác minh bên nhận và từng hop:** endpoint, certificate/host key, service identity, token scope, người tải.
- **Định dạng cũng là bề mặt rủi ro:** CSV formula, Excel hidden sheet/macro, PDF metadata/redaction, XML XXE, ZIP path traversal/bomb, Parquet schema/metadata.
- **Integrity có nhiều lớp:** checksum giúp đối chiếu bytes, chữ ký/HMAC giúp xác thực theo khóa; không thay đánh giá pháp lý.
- **File tải và bên nhận tạo bản sao:** TTL link khác xóa object/bản sao đã tải; cần retention và phối hợp quyền.
- **Quyền chủ thể đi theo luồng liên quan:** sửa, hạn chế, phản đối, rút đồng ý và xóa phải đối soát giữa nguồn, đích và bên nhận khi áp dụng.
- **Audit tối thiểu, test âm tính, giám sát drift:** mọi luồng mới hoặc thay format/endpoint/recipient cần được xem xét lại theo mức rủi ro.

**Nguồn chính thức và tài liệu kỹ thuật để đối chiếu:**

1. [Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15](https://vanban.chinhphu.vn/?docid=214590&pageid=27160) — đặc biệt các quy định về sự đồng ý, cung cấp dữ liệu, trường hợp xử lý không cần đồng ý và quyền chủ thể.
2. [Nghị định 356/2025/NĐ-CP](https://vanban.chinhphu.vn/?docid=216387&pageid=27160) — văn bản hướng dẫn thi hành Luật Bảo vệ dữ liệu cá nhân.
3. [GDPR — Quy định (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/) — Điều 5–6, 9, 13–14, 25, 28, 32–34 và Chương V.
4. [RFC 8446 — The Transport Layer Security (TLS) Protocol Version 1.3](https://www.rfc-editor.org/rfc/rfc8446) — tiêu chuẩn kỹ thuật TLS 1.3.
5. [NIST SP 800-52 Rev. 2 — Guidelines for the Selection, Configuration, and Use of TLS Implementations](https://csrc.nist.gov/pubs/sp/800/52/r2/final) — hướng dẫn lựa chọn và cấu hình TLS.
6. [OWASP API Security Top 10](https://owasp.org/API-Security/) — rủi ro authorization và exposure trong API.
7. [OWASP File Upload Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/File_Upload_Cheat_Sheet.html) — kiểm tra file, giới hạn và cách ly.
8. [OWASP CSV Injection](https://owasp.org/www-community/attacks/CSV_Injection) — nguy cơ công thức trong phần mềm bảng tính.
9. [OWASP XML External Entity Prevention Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/XML_External_Entity_Prevention_Cheat_Sheet.html) — bảo vệ parser XML.
10. [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — khung tham chiếu tự nguyện về quản trị rủi ro quyền riêng tư.

Đây là **bài học về thiết kế và vận hành kiểm soát**, không phải kết luận pháp lý cho một lần chuyển dữ liệu cụ thể. Các quyết định về căn cứ, mục đích, bên nhận, nhóm dữ liệu, mức mã hóa, phương thức trao đổi và nghĩa vụ sau chia sẻ phải được đối chiếu theo luật và hệ thống thực tế.

**Câu hỏi cuối cùng trước khi bấm “Send/Export”:** “Nếu học viên hỏi **dữ liệu nào của tôi đã đi tới ai, qua kênh nào, trong định dạng nào, vì mục đích gì, ai có thể mở hoặc tải, khi nào được xóa và bằng chứng ở đâu**, hệ thống có trả lời chính xác mà không phải suy đoán không?”


