# Ngăn gửi nhầm email: Thiết kế DLP theo người nhận, nội dung và vòng đời chia sẻ

> **Chương:** Data loss prevention  
> **Chủ đề:** Ngăn gửi nhầm email  
> **Bối cảnh mô-đun:** SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION — Thiết kế chính sách phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm đến xác định mục đích sử dụng và phạm vi chia sẻ. Áp dụng masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **email gửi nhầm người nhận**, **gửi nhầm tệp/nội dung**, **mở rộng người nhận ngoài dự kiến** và **email lừa đảo/giả mạo**.
2. Phân tích rủi ro từ **To, Cc, Bcc, Reply all, Forward, autocomplete, alias, distribution list, external forwarding, tên miền tương tự và người liên hệ trùng tên**.
3. Dùng **inventory, classification, purpose, field-level minimization và recipient authorization** để quyết định có được gửi nội dung nào cho ai.
4. Thiết kế kiểm soát tại **người soạn, API, pre-send service, mail gateway, attachment/file link, queue và delivery provider**; hiểu giới hạn của từng điểm.
5. Lựa chọn **warn, require confirmation, approval, quarantine, block, recipient-specific projection** theo risk/context thay vì chặn mọi thư có chữ giống dữ liệu nhạy cảm.
6. Hiểu các giới hạn của **TLS, S/MIME, OpenPGP, SPF, DKIM, DMARC, undo-send, message recall, link expiration và revoke**.
7. Thiết kế **policy-as-code, schema cảnh báo không chứa raw PII, Java/Spring Boot minh họa, state machine, chống race/duplicate, monitoring và kiểm thử**.
8. Điều phối **ứng phó sau gửi nhầm** bằng cách giảm phơi lộ, xác minh người nhận, đối soát bản sao, giữ chứng cứ tối thiểu và xử lý retention theo phạm vi.
9. Phân biệt **đã chặn trước gửi**, **đã nhận ACK từ provider**, **đã đến server đích**, **đã được đọc** và **đã xóa tại người nhận**; không suy diễn từ một tín hiệu đơn lẻ.

## 1. “Gửi nhầm email” là gì?

**Gửi nhầm email** xảy ra khi nội dung hoặc tệp được truyền tới **người nhận không đúng, không được phép, không còn cần dữ liệu, hoặc qua kênh/mục đích không phù hợp**; cũng có trường hợp người nhận đúng nhưng **tệp, trường dữ liệu hoặc mức độ chi tiết không đúng**. Lỗi này có thể do thao tác vô ý, hệ thống tự mở rộng danh sách người nhận, thiết kế workflow thiếu bước xác minh, hoặc hành vi cố ý cần điều tra riêng.

Ví dụ một nhân viên Support cần gửi **mã trạng thái đơn hàng** cho đối tác giao nhận nhưng đính kèm CSV có số điện thoại, địa chỉ và ghi chú khách hàng của nhiều đơn. Dù địa chỉ email đối tác đúng, nội dung gửi **vẫn vượt purpose và scope được duyệt**.

Tư duy cốt lõi:

**Gửi đúng người không đủ; phải gửi đúng dữ liệu, đúng mục đích, đúng kênh, đúng thời điểm và với quyền phù hợp.**

### 1.1. Các câu hỏi phải trả lời

- Ai đang khởi tạo thư, qua ứng dụng/tài khoản nào?
- Recipient thực tế là ai, gồm To/Cc/Bcc, mailing list và forward nếu biết?
- Người nhận được phép xem **những field, bản ghi, phiên bản file** nào?
- Purpose thực sự là gì; có thể chỉ gửi status, reference hoặc aggregate?
- Dữ liệu nào có nhãn Confidential/Restricted, có dữ liệu chưa phân loại hay không?
- Có file, link, inline image, history, trích dẫn hoặc metadata chứa thông tin không?
- Điểm kiểm soát có thể ngăn trước delivery không, hay chỉ ghi nhận sau sự kiện?
- Nếu đã gửi, phạm vi phơi lộ và bản sao nào có thể đối soát?

## 2. Mô hình các kiểu gửi nhầm

| Tình huống | Ví dụ | Nguy cơ |
| --- | --- | --- |
| Chọn sai liên hệ do autocomplete | Chọn địa chỉ gần giống khi nhập vài ký tự | Dữ liệu đến người ngoài scope |
| Trùng display name | Hai người đều hiển thị “Minh” | Người dùng nhìn tên thay vì địa chỉ thật |
| Domain gần giống | partner.example và partnerr.example | Gửi tới tổ chức khác hoặc domain giả |
| Reply all | Thư có nhiều người; trả lời kèm hồ sơ riêng | Lộ cho người không cần |
| Forward nguyên chuỗi | Gửi cả lịch sử email/attachment cũ | Lộ PII và thông tin nội bộ |
| Nhầm To/Cc/Bcc | Đưa danh sách người cần ẩn địa chỉ vào To | Lộ quan hệ/danh sách người nhận |
| Group/list động | Gửi tới alias có thành viên mới | Phạm vi thực khác tên nhóm |
| Auto-forward | Mailbox cá nhân tự chuyển thư ra ngoài | Dữ liệu đi qua kênh khó kiểm soát |
| Tệp đính kèm sai | Chọn file tên gần giống, bản cũ chưa redact | Lộ raw records |
| Gửi đúng file sai khách hàng | Chọn invoice của tenant khác | Cross-tenant exposure |
| Link chia sẻ mở rộng | Dán link “anyone with link” | Truy cập ngoài danh sách định trước |
| Nội dung body sai | Copy/paste số tài khoản hoặc thông tin case khác | Dữ liệu nằm trong thân thư |
| Gửi đến recipient đã mất nhiệm vụ | Đối tác cũ còn trong danh bạ | Vượt thời gian/mục đích |
| Template/merge sai mapping | Email của A nhưng data row của B | Lộ hàng loạt theo batch |
| Job gửi tự động cấu hình sai | Scheduled report gửi toàn dataset tới danh sách rộng | Sai phạm vi lớn, không có bước người xem |
| Compromised account | Kẻ chiếm quyền dùng hộp thư hợp lệ | Không chỉ là “nhầm” do thao tác |

DLP phải đối phó **nhiều cơ chế lỗi**, không chỉ bắt chuỗi email “lạ” hoặc regex trong attachment.

## 3. Threat model: Tài sản, actor, recipient và ranh giới

Một luồng thư gồm nhiều thực thể:

~~~text
Authenticated sender
    -> Composer / CRM / notification service
    -> Recipient directory + policy
    -> Draft body / history / attachments / file links
    -> Pre-send DLP + authorization
    -> Outbox / queue / mail gateway
    -> Sending provider / SMTP relay
    -> Recipient domain / mailbox / forward rules
    -> Recipient device, local copies, downloads, backups
~~~

**Ranh giới tổ chức không đồng nghĩa ranh giới quyền.** Một người trong cùng domain có thể không có quyền xem hồ sơ. Một người ngoài domain vẫn có thể là đối tác được phê duyệt đúng scope.

Các tài sản cần đánh giá:

- Contact, địa chỉ, nội dung free text, dữ liệu định danh, chứng từ, bí mật truy cập.
- File CSV/XLSX, PDF, ảnh/scan, file nén, email history, log export.
- Danh sách người nhận và các quan hệ (Cc/Bcc/list membership).
- URL có token, attachment IDs, object versions, signed links.
- Evidence, DLP scan results, quarantine copies và email audit metadata.

### 3.1. Đặc thù rủi ro khi email đã ra ngoài

Một khi nội dung được phát cho máy chủ bên nhận, **người gửi thường không còn quyền kỹ thuật tuyệt đối** để thu hồi bản sao tại hộp thư, file tải, bản forward, archive hoặc backup của bên nhận. Vì thế **pre-send enforcement** quan trọng hơn chỉ dựa vào cơ chế thu hồi sau gửi.

## 4. Dữ liệu nào cần được bảo vệ?

DLP không thể xử lý tốt nếu không biết dữ liệu có gì và vì sao được dùng. Đối với mỗi field/asset, cần:

| Thuộc tính | Ví dụ | Tại sao cần |
| --- | --- | --- |
| Data category | personal.contact, identity.document, credential | Phân loại tác hại và phương án bảo vệ |
| Sensitivity label | Internal, Confidential, Restricted | Quy tắc egress ban đầu |
| Source/owner | Order Service, case owner | Xác minh dữ liệu đáng tin |
| Tenant/subject scope | Tenant A, order X | Ngăn gửi nhầm record |
| Purpose | active_delivery, support_resolution | Tránh chia sẻ vì tiện |
| Allowed recipient | Partner đã được duyệt cho đơn X | Không mặc định domain allowlist rộng |
| Allowed fields | orderRef, status, relayRef | Hạn chế nội dung |
| Retention/lifecycle | task complete, expired, hold | Biết còn cần xử lý hay không |
| Derived copies | PDF, OCR, thumbnail, report | Tránh chỉ bảo vệ DB |
| Control coverage | API, email gateway, client, provider | Biết điểm có thể chặn |

**Không cần thu một field thì không nên thu để rồi chỉ trông chờ DLP che nó.** Nếu đối tác chỉ cần trạng thái giao, bỏ phone/address khỏi payload trước khi tạo email.

## 5. Recipient authorization khác kiểm tra định dạng email

Một địa chỉ hợp lệ về cú pháp **không đồng nghĩa** người nhận được phép xem dữ liệu.

~~~text
Cú pháp hợp lệ?                  Có
Mailbox/domain có thể tồn tại?  Có thể
Recipient được xác minh?        Chưa chắc
Còn thuộc đối tác được duyệt?   Chưa chắc
Có quyền xem case/order X?     Chưa chắc
Được nhận field Restricted?    Phải kiểm tra
Purpose hiện còn hợp lệ?        Phải kiểm tra
Được tiếp tục chuyển tiếp?     Phải đánh giá riêng
~~~

### 5.1. Quyền cần xét theo từng người nhận

Một email gửi cho ba người có thể cần **ba mức chi tiết khác nhau**. Nếu dữ liệu nhạy cảm và không thể bảo đảm mọi recipient được phép nhận cùng body/attachment, phải **tách thư hoặc giảm nội dung xuống mức chung được phép**, không lấy quyền cao nhất của một recipient làm mức cho tất cả.

### 5.2. Người nhận nội bộ không mặc định có quyền

Một distribution list nội bộ có thể gồm cả nhân viên ngoài nhóm dự án. Cùng domain không bảo đảm cùng tenant, cùng case hoặc cùng need-to-know. Một exception theo domain phải được review về scope.

## 6. To, Cc, Bcc và tác động bảo mật

| Trường | Ý nghĩa giao tiếp | Rủi ro dữ liệu |
| --- | --- | --- |
| To | Người nhận chính | Gửi sai địa chỉ hoặc ngoài case |
| Cc | Người nhận bản sao | Mở rộng disclosure ngoài nhiệm vụ |
| Bcc | Người nhận ẩn với các recipient thông thường | Có thể gây hiểu sai phạm vi và lộ email addresses nếu dùng sai |
| Reply-To | Địa chỉ phản hồi | Có thể dẫn phản hồi chứa dữ liệu sang nơi khác |
| From/Sender | Định danh hiển thị và kỹ thuật của người gửi | Có thể bị giả mạo hoặc bị chiếm quyền |
| Mailing list | Một địa chỉ đại diện nhiều người | Membership có thể thay đổi không quan sát được |
| Forward rule | Chuyển tiếp tự động | Bản sao đến domain khác ngoài dự kiến |

### 6.1. Bcc không phải phương án DLP

Bcc giúp hạn chế **việc các người nhận nhìn thấy danh sách người nhận khác** trong một số ngữ cảnh, nhưng **không làm nội dung tự được phép chia sẻ**. Nếu một địa chỉ trong Bcc là không có quyền, thư vẫn bị gửi nhầm.

### 6.2. Không tự đưa toàn bộ khách hàng vào To/Cc

Khi gửi thông báo hàng loạt, nên dùng cơ chế **gửi từng người** hoặc service gửi hàng loạt có recipient isolation được xác minh. Một danh sách email tự nó có thể là dữ liệu cá nhân; lộ danh sách dù body không nhạy cảm vẫn là rủi ro.

### 6.3. Reply-To phải được đánh giá

Một email hiển thị From đúng nhưng Reply-To khác có thể khiến nhân viên gửi tài liệu trong câu trả lời đến người không được phép. Luồng reply phải kiểm tra **recipient cuối**, không chỉ tên người hiển thị.

## 7. Autocomplete, danh bạ và tên miền tương tự

Autocomplete giảm thao tác nhưng có thể tạo lỗi:

- Liên hệ cũ được ưu tiên vì từng gửi nhiều lần.
- Hai người có cùng tên, khác công ty.
- Địa chỉ gần giống, tên miền khác một ký tự.
- Alias bị chuyển chủ sở hữu.
- Đối tác đã kết thúc hợp đồng nhưng vẫn ở danh bạ.
- Unicode/punycode làm domain nhìn giống domain tin cậy.
- Mailbox người nhận đã được đổi tuyến hoặc chuyển tiếp.

### 7.1. UX nên làm gì?

- Hiển thị **địa chỉ thực**, không chỉ display name, khi gửi tài liệu nhạy cảm.
- Làm nổi bật người nhận **ngoài tổ chức / chưa được phê duyệt / mới xuất hiện**.
- Với recipient rủi ro, yêu cầu xác nhận **đúng danh tính và purpose**, không chỉ bấm Yes lần hai.
- Phân biệt **đối tác được duyệt cho nhiệm vụ hiện tại** với “đã từng trao đổi”.
- Không lưu một allowlist vĩnh viễn chỉ vì người dùng đã vượt cảnh báo một lần.
- Hỗ trợ tìm contact từ **directory có nguồn tin cậy** và owner rõ.
- Với IDN, hiển thị domain theo chính sách UX chống nhầm lẫn, không dựa hình thức tên để xác minh quyền.

### 7.2. Canonicalization có giới hạn

Có thể chuẩn hóa domain bằng quy tắc kỹ thuật phù hợp, nhưng **không tùy tiện lowercase, xóa dấu chấm, bỏ plus tag hoặc đổi Unicode của local-part rồi coi hai mailbox là một**. Cách phân phối địa chỉ phụ thuộc provider; canonicalization sai có thể biến recipient khác nhau thành cùng identity. Quyết định quyền phải dựa **trusted recipient identity/registry**, không so chuỗi email thô tùy tiện.

## 8. Distribution list, group alias và thành viên động

Một địa chỉ như team@partner.example có thể đại diện hàng chục thành viên, cả người ngoài case. Danh sách có thể được mở rộng:

- ngay trong mail client;
- tại máy chủ gửi;
- tại provider/list service bên nhận;
- bởi forward rules sau khi thư đến.

### 8.1. Phân biệt biết danh sách và không biết danh sách

**Group do tổ chức quản lý:** có thể resolve membership và kiểm tra permission từng thành viên tại thời điểm gửi, nếu connector được tin cậy và dữ liệu có đủ độ mới.

**External distribution list:** có thể **không biết thành viên thực tế**. Với dữ liệu nhạy cảm, cần review điều kiện chia sẻ với đối tác, dùng **secure portal hoặc recipient-specific access** thay gửi raw attachment tới một alias không kiểm soát được.

### 8.2. Membership thay đổi giữa kiểm tra và giao

Nếu pre-send xác minh group ở T1 nhưng job gửi sau nhiều giờ, thành viên có thể khác ở T2. Với mức rủi ro cao, cần **resolve/reauthorize gần thời điểm dispatch**, snapshot audience có kiểm soát hoặc dùng link truy cập có authorization mỗi lần mở.

## 9. Reply all, Forward và email history

Một câu trả lời có thể gửi cả **nội dung cũ được trích dẫn, chữ ký, liên kết và file đính kèm trước đó** tới recipient mới.

### 9.1. Những nội dung thường bị bỏ sót

- Inline quoted text với dữ liệu khách hàng cũ.
- Email addresses và chữ ký cá nhân của người trong thread.
- Attachment giữ từ thư trước.
- File version chưa redacted.
- Message headers bị forward chứa metadata.
- Link tới tài liệu vẫn hoạt động.
- Screenshot nhúng dưới dạng inline image.
- Nội dung nhạy cảm bị ẩn/thu gọn trên giao diện nhưng vẫn nằm trong MIME body.

### 9.2. Phương án thiết kế

- Với forward đến recipient mới, **kiểm tra toàn bộ body/MIME payload và attachments**, không chỉ dòng người dùng vừa nhập.
- Có tùy chọn **forward summary/projection** thay toàn thread.
- Khi reply all, nêu rõ **đối tượng nhận mới** và lý do thư chứa dữ liệu nhạy cảm.
- Không tự cho phép forwarding vì người gửi có quyền đọc email gốc.
- Nếu có link/file, revalidate quyền của recipient mới, không coi URL có sẵn trong thread là grant.

## 10. Kiểm tra nội dung body, subject, template và chữ ký

Gửi nhầm không chỉ nằm trong file. Email body có thể chứa raw phone, địa chỉ, tài liệu nhận dạng, mã xác thực, token hoặc thông tin case khác. Subject có thể chứa tên người, tình trạng sức khỏe hoặc mã hồ sơ nhạy cảm.

### 10.1. Template với placeholder

Một luồng gửi email tự động có thể chọn đúng địa chỉ nhưng map sai:

~~~text
template:
  recipientEmail = customer.email
  orderRef       = order.ref
  supportCase    = supportCase.ref
  attachmentRef  = report.objectRef

BUG:
  recipientEmail lấy từ row A
  attachmentRef lấy từ row B
~~~

Đây là **cross-record/cross-tenant data leak** dù recipient email được xác minh đúng cho row A. Cần ràng buộc **recipient identity–subject/tenant–resource** ở server và kiểm tra attachment thuộc đúng business context.

### 10.2. Không gửi raw token trong thư

Link đặt lại mật khẩu hoặc xác nhận tài khoản có thể dùng token có vòng đời riêng; không đưa token vào log, ticket hoặc analytics. Với dữ liệu nhạy cảm, chỉ phát **capability tối thiểu, thời hạn, recipient binding và hành vi truy cập được kiểm soát** theo thiết kế được duyệt.

### 10.3. Nội dung đa ngôn ngữ và mã hóa ký tự

Regex chỉ biết định dạng tiếng Anh có thể bỏ sót PII trong tiếng Việt hoặc ảnh. MIME, HTML entities, quoted-printable, base64 encoding và nhiều charset cũng có thể khiến scanner sai. Dùng parser thư được bảo trì, không tìm regex trực tiếp trên bytes raw rồi tuyên bố coverage hoàn toàn.

## 11. Attachment: Phân loại tệp và bản sao dẫn xuất

Một email có thể mang:

- CSV/TSV/XLSX chứa nhiều sheet, hidden rows, formulas, comments, pivot cache.
- PDF có text layer, form fields, annotations, metadata, embedded attachments.
- Ảnh có text, QR, thumbnail, EXIF/location và nội dung được OCR.
- ZIP/archives nhiều tầng, file mã hóa, password-protected attachments.
- Document templates có tracked changes, comments hoặc phiên bản cũ.
- Screenshot, log bundle, database dump hoặc code chứa secrets.
- Tệp có tên “public” nhưng nội dung Restricted.

### 11.1. Cần kiểm tra những gì?

1. Tệp có thuộc **đúng tenant/case/order** và phiên bản được phê duyệt?
2. Có cần gửi cả tệp hay chỉ một phần/trạng thái?
3. File label/category có nguồn xác minh?
4. Có nội dung ẩn hoặc dẫn xuất chứa raw data?
5. DLP scanner có đọc được định dạng thực tế không?
6. Tệp đã bị redaction thực hay chỉ che một lớp UI?
7. Recipient có quyền xem toàn bộ tệp/embedded objects không?
8. Khi không scan được, policy xử lý **UNSCANNABLE** ra sao?
9. Sau scan, file có bị thay bytes/version trước khi gửi không?
10. Có bản copy của tệp trong quarantine, log, queue hoặc provider không?

### 11.2. Quét file trước khi gửi nhưng chống TOCTOU

Nếu scanner kiểm tra file version 2, còn mailer lấy version 3 từ object store khi dispatch, kết quả quét không còn áp dụng. Dùng **immutable artifact reference, content digest, object generation/version và revalidation** phù hợp để buộc **đúng bytes đã được kiểm tra mới được phát**.

### 11.3. Tệp mã hóa/password-protected

Nếu scanner không thể đọc nội dung, không được suy **scanNegative=true**. Trạng thái phải là **UNSCANNABLE/INCONCLUSIVE**, rồi xử lý warn, quarantine, approval hoặc block theo rủi ro và nhiệm vụ. Không tự đòi người dùng gửi mật khẩu qua cùng email không được bảo vệ.

## 12. File link và quyền tải thay vì gửi attachment

Một cách giảm khả năng lộ file vĩnh viễn trong email là gửi **đường dẫn tới cổng bảo vệ** thay vì attachment raw. Nhưng link cũng có rủi ro.

| Loại link | Rủi ro | Cách giảm |
| --- | --- | --- |
| Public link | Ai có URL có thể xem | Không dùng cho dữ liệu nhạy cảm nếu chưa được duyệt |
| Bearer signed URL | Có thể chuyển tiếp và dùng tới khi hết điều kiện | TTL/khả năng revoke thực tế, scope hẹp |
| Authenticated portal link | Chỉ người đã xác thực/được cấp quyền | Recheck actor–record–purpose khi mở |
| One-time capability | Hạn lượt hoặc điều kiện riêng | Race/replay, không mặc định tuyệt đối |
| Link tới thư mục | Có thể lộ nhiều tài liệu | Cấp đúng file/field/version |
| Link với quyền tải | Tạo bản copy ở người nhận | Xem có chỉ cần viewer/review không |
| Link gắn partner identity | Giảm nhầm chia sẻ | Kiểm tra alias/group và forwarding |

### 12.1. Thu hồi link không phải thu hồi file đã tải

Nếu người nhận đã tải CSV/PDF, **đổi ACL hoặc hết hạn link chỉ ngăn những lần truy cập mới trong scope được quản lý**. Không tuyên bố đã xóa file ở laptop, mailbox backup hoặc một hệ thống forward khác.

### 12.2. Không dùng key object khó đoán làm quyền

URL có path dài hoặc object key ngẫu nhiên không thay authorization. Với tài liệu Restricted, backend/object access layer cần xem **ai đang yêu cầu, quyền còn hiệu lực và purpose hợp lệ không**.

## 13. Kiến trúc ngăn gửi nhầm email trước khi phát

Một pipeline có thể bố trí:

~~~mermaid
flowchart TD
    A[Người dùng / service tạo email] --> B[Trusted identity + tenant + purpose]
    B --> C[Resolve recipients To/Cc/Bcc + groups]
    C --> D[Authorize recipient với resource/field]
    D --> E[Check body, attachments, links, labels]
    E --> F[Classify + DLP detections + context]
    F --> G{Policy decision}
    G -->|DENY| H[BLOCK + metadata audit]
    G -->|REVIEW| I[Quarantine / approval workflow]
    G -->|WARN| J[Display risk + validated confirmation]
    G -->|ALLOW| K[Pin message + attachments + recipients]
    J --> K
    I -->|Approved with scoped version| K
    K --> L[Queue / send boundary revalidation]
    L --> M[Mail gateway / delivery provider]
    M --> N[Actual submission/delivery status]
    H --> O[DLP alert/triage]
    I --> O
    M --> O
    N --> O
~~~

### 13.1. Đường được duyệt phải đi qua PEP thực sự

Một UI hiện cảnh báo không đủ nếu user có thể gọi API gửi email trực tiếp, automation dùng SMTP credential khác hoặc job dùng service account không có check tương tự. Đặt **enforcement tại server/gateway** cho những luồng được kiểm soát; client warning là lớp hỗ trợ người dùng.

### 13.2. Quản trị coverage

Liệt kê tất cả đường gửi: web app, CRM, support ticketing, marketing tool, webhook→email, batch job, mobile, SMTP relay, shared mailbox, third-party SaaS, printer-to-email, scanner-to-email. Những đường không có PEP cần **blind spot report, owner và phương án bảo vệ thay thế**.

## 14. Pre-send, mail gateway và post-send monitoring

| Thời điểm | Có thể biết | Có thể làm | Giới hạn |
| --- | --- | --- | --- |
| Composer/pre-send | Người gửi, người nhận, draft, metadata | Warn, block, chỉnh recipient/projection | Có thể thiếu toàn bộ MIME/forward expansion |
| Backend send API | Actor, business context, attachment refs | Authorize, scan, hold queue | Các kênh khác có thể bypass |
| Mail gateway trước egress | MIME bytes, recipient envelope, delivery route | Quarantine/block nếu trong path | Không nhất thiết biết tenant/case purpose |
| Provider submission | Provider accepted/rejected | Ghi submission result | ACK không nghĩa đã đọc |
| Remote delivery result | Một số tín hiệu delivered/bounced | Điều tra phạm vi | Không chứng minh không có forward/copy |
| Sau gửi | Logs, recipient feedback, link access | Containment, revoke link, outreach | Không có quyền xóa mọi bản copy bên nhận |

### 14.1. PEP decision khác outcome

**requestedAction=BLOCK** là ý định từ policy. **actualOutcome=BLOCKED_VERIFIED** chỉ khi có bằng chứng từ PEP. Khi timeout hoặc nguồn xác nhận chưa rõ, ghi **UNKNOWN/INCONCLUSIVE**, không tự đếm là đã chặn.

### 14.2. Không tin client-only confirmation

Nếu user tick “Tôi hiểu” trên UI nhưng request gửi payload khác ngay sau đó, xác nhận không còn giá trị. Confirmation/approval cần gắn **message digest, recipient set, attachments, purpose, policy version và giới hạn thời gian**, sau đó kiểm tra lại trước dispatch.

## 15. Recipient-specific minimization: Gửi ít hơn trước khi kiểm tra DLP

Ví dụ hệ thống giao hàng:

| Recipient/purpose | Dữ liệu cần thiết | Không nên gửi |
| --- | --- | --- |
| Khách hàng xem cập nhật | orderRef, status, thông tin liên quan chính đơn của họ | Hồ sơ khách khác |
| Courier đang được giao | shipmentRef, điểm giao đủ dùng, contact relay | Tất cả contact của tenant |
| Support theo case | caseRef, trạng thái, contact masked khi cần | CSV toàn bộ khách hàng |
| Finance đối soát | orderRef, số tiền và trường được duyệt | Ghi chú giao hàng và ảnh định danh |
| Analytics nhận báo cáo | Tổng hợp theo vùng/thời gian | Raw email/phone/address |
| Reviewer có case | Chính xác chứng cứ hoặc bản đã redact | Mọi file trong bucket |
| Provider email notification | Recipient và nội dung tối thiểu để phát | Toàn OrderEntity |
| Người ngoài không được duyệt | Không gửi dữ liệu nhạy cảm | Kể cả bản masked tiết lộ record tồn tại |

**Một email cho nhiều recipient khác quyền** nên tách thành **những thông điệp hoặc đường truy cập riêng**, thay vì gửi attachment raw cho cả nhóm để “mọi người tự xem phần của mình”.

### 15.1. Chọn OMIT/STATUS/RELAY/MASK/RAW

- **OMIT:** không gửi field.
- **STATUS_ONLY:** gửi kết quả nghiệp vụ đã duyệt.
- **RELAY_REF:** hỗ trợ liên hệ mà không tiết lộ raw contact.
- **MASKED:** chỉ phần được phép để xác minh, vẫn có thể là dữ liệu cá nhân.
- **RAW:** yêu cầu quyền và purpose cụ thể.
- **AGGREGATE:** thông tin tổng hợp, vẫn cần kiểm tra nhóm nhỏ và liên kết.

## 16. Phân tích DLP theo cả content và context

Một detector chỉ tìm regex số điện thoại sẽ không đủ. Kết hợp:

| Tín hiệu | Thế mạnh | Giới hạn |
| --- | --- | --- |
| Data label từ catalog | Ánh xạ classification nhanh | Nhãn có thể thiếu/sai |
| Exact Data Match | Match nguồn đã đăng ký | Index/mapping cần bảo vệ |
| Document fingerprint | Phát hiện bản tài liệu nhạy cảm | Nội dung chỉnh sửa mạnh có thể giảm match |
| Regex + validation | Phát hiện định dạng số/tài khoản | False positives, thiếu context |
| OCR/attachment parse | Tìm dữ liệu trong ảnh, PDF | False negatives, file khó đọc |
| Recipient/domain trust | Phân biệt external và approved | Domain không chứng minh từng user có quyền |
| Actor assignment/purpose | Biết nhiệm vụ còn hợp lệ | Cần nguồn quyền đáng tin |
| Row/tenant lineage | Chặn gửi record của người khác | Mapping sai tạo lỗi nghiêm trọng |
| Volume/projection | Tìm bulk export không cần | Một record vẫn có thể rất nhạy cảm |
| File link permissions | Phát hiện public share | Signed link có giới hạn riêng |
| Behavioral context | Tần suất gửi bất thường | Không tự kết luận cố ý |

### 16.1. Confidence và severity là hai chiều

Scanner match chính xác một mẫu trên file demo có thể **confidence cao** nhưng severity thấp. Ngược lại file Restricted gửi tới recipient ngoài tổ chức trong điều kiện scanner không đọc được có thể **severity cao** dù nội dung chưa xác định. Không đặt quy tắc “confidence thấp → luôn ALLOW”.

### 16.2. Unknown/Unscannable không là Negative

Nếu file mã hóa hoặc scanner timeout, ghi **UNSCANNABLE/ERROR/UNKNOWN**. Chính sách phải định nghĩa fail behavior cho từng loại nhãn/kênh, không chuyển lỗi scanner thành chứng cứ file an toàn.

## 17. Ma trận quyết định: Cho gửi, cảnh báo, phê duyệt hay chặn

Ví dụ rubric tham khảo:

| Tình huống | Quyết định gợi ý | Vì sao |
| --- | --- | --- |
| Gửi status tối thiểu tới khách đúng record | ALLOW | Scope và purpose hợp lệ |
| Người nhận ngoài tổ chức nhưng đối tác đã duyệt đúng file | ALLOW hoặc REVIEW theo nhãn | Đúng authorization, không mặc định cấm external |
| Người nhận mới, body Internal ít rủi ro | WARN + xác nhận ngữ cảnh | Giảm sai autocomplete |
| Tệp Confidential gửi distribution list không rõ membership | REVIEW/QUARANTINE | Không xác minh đúng từng recipient |
| Restricted document đến người chưa có quyền | BLOCK | Không phát raw ngoài authorization |
| Export vượt số record được giao | BLOCK hoặc REQUIRE_APPROVAL | Need-to-know và bulk scope |
| Scanner không đọc được file nhạy cảm | QUARANTINE/REVIEW | Không suy NEGATIVE |
| Reply all thêm người không thuộc case | BLOCK/REQUIRE_RECIPIENT_REMOVAL | Mở rộng phạm vi |
| Link “anyone with link” chứa contact | BLOCK hoặc đổi quyền theo policy | Public egress |
| Tác vụ khẩn cấp được phê duyệt với recipient xác minh | Scope-limited exception | Không phá nhiệm vụ thiết yếu |

**Chính sách tổ chức quyết định action cụ thể**; ví dụ trên không phải quy định pháp lý bắt buộc và không bảo đảm phù hợp mọi tổ chức.

### 17.1. Warning fatigue

Cảnh báo hiện mọi thư sẽ bị bỏ qua theo thói quen. Cần ưu tiên **điểm quyết định có thể hành động**: nêu đúng recipient/dữ liệu/rủi ro, cho phép sửa, dùng ngôn ngữ dễ hiểu và theo dõi override có lý do.

### 17.2. Không dùng “tôi hiểu rủi ro” làm quyền

Một user tự gõ lý do không thể cấp quyền gửi raw document tới người không được phép. Với dữ liệu nhạy cảm, exception cần **approval có thẩm quyền, scope/recipient/version và expiry**, không phải một nút bypass chung.

## 18. Bảo mật email: TLS, SPF/DKIM/DMARC, S/MIME và OpenPGP

Các cơ chế này giải quyết **những loại rủi ro khác nhau**.

| Cơ chế | Hỗ trợ | Không giải quyết |
| --- | --- | --- |
| **TLS/STARTTLS giữa máy chủ** | Bảo vệ một chặng truyền khi được thương lượng/xác minh đúng | Gửi đúng người hay bảo vệ plaintext ở endpoint |
| **MTA-STS/DANE trong triển khai phù hợp** | Tăng chính sách xác thực/bảo vệ kết nối SMTP theo năng lực tương thích | Không tự cấp quyền recipient trên từng record |
| **SPF** | Công bố máy chủ được phép gửi cho domain theo cơ chế của SPF | Không ngăn sender nội bộ gửi nhầm người |
| **DKIM** | Ký một số thành phần thư để recipient có thể kiểm tra theo cấu hình | Không mã hóa nội dung hoặc xác minh purpose |
| **DMARC** | Policy/reporting dựa vào alignment của các cơ chế nhận thực domain | Không chống mọi spoofing và không ngăn lỗi autocomplete |
| **S/MIME** | Mã hóa/ký thư từ đầu đến cuối theo mô hình chứng thư/khóa được quản trị | Không bảo đảm chọn đúng certificate/recipient |
| **OpenPGP email** | Mã hóa/ký dựa trên key và trust model tương ứng | Không tự xác minh đúng recipient hoặc khóa |
| **Attachment encryption/password** | Bảo vệ khi chưa có khóa/mật khẩu phù hợp | Sai người nhận cùng mật khẩu vẫn xem được; metadata vẫn lộ |

### 18.1. Mã hóa không sửa lỗi chọn nhầm người

Một file được mã hóa cho **khóa công khai của recipient nhầm** vẫn có thể được recipient đó giải mã. TLS cũng chỉ giúp thư đến máy chủ đích an toàn hơn; **đích sai vẫn là đích sai**.

### 18.2. Key/certificate recipient

Nếu tổ chức dùng S/MIME/OpenPGP, phải xác minh **khóa/chứng chỉ gắn đúng identity và policy**. Sai certificate mapping hoặc public key bị thay có thể khiến email đến không đúng bên hoặc không ai đọc được. Mã hóa đầu cuối có thể hạn chế khả năng quét content tại gateway; phải thiết kế DLP **trước khi mã hóa** trong boundary đáng tin hoặc dùng phương án đã duyệt.

### 18.3. SPF/DKIM/DMARC không phải DLP egress policy

Các giao thức xác thực nguồn thư giúp giảm một số dạng giả mạo email và bảo vệ domain, nhưng **không kiểm tra user có được phép gửi medical record cho khách hàng X không**. Cần cả recipient/purpose authorization riêng.

## 19. Undo send, recall và giới hạn khi thư đã gửi

Nhiều client có nút **Undo Send**. Trong một số thiết kế, đây là khoảng **trì hoãn phát thật** để người dùng kịp hủy; sau khi provider/SMTP đã phát, khả năng hủy phụ thuộc hệ thống.

**Message recall** có thể có điều kiện trong cùng hệ sinh thái mail, nhưng **không bảo đảm** xóa khỏi mọi mailbox, forwarding destination, archive, thiết bị hoặc email client ngoài tổ chức.

### 19.1. Những điều không nên hứa

- “Nhấn recall là recipient chưa đọc.”
- “Xóa trong Sent Items là email biến mất tại người nhận.”
- “Email bị bounce nghĩa là không có bản sao ở đâu.”
- “Provider accepted nghĩa là tất cả recipient đã đọc.”
- “Signed URL hết hạn thì file đã tải tự bị xóa.”
- “Email có password thì người nhận nhầm không thể xem.”

Cần phản ánh **trạng thái kỹ thuật mà tổ chức có thể xác minh**, không đánh đồng action request với outcome.

## 20. Async queue, batch email và Time-of-check/Time-of-use

Hệ thống có thể kiểm tra email ở T1 nhưng phát ở T3:

~~~text
T1: User tạo thư tới partner được phê duyệt
T2: User rời case, recipient bị revoke hoặc file được cập nhật
T3: Job lấy attachment mới và gửi
T4: Provider accepted
~~~

Nếu chỉ dùng kết quả ALLOW ở T1, nội dung có thể không còn hợp lệ ở T3.

### 20.1. Ràng buộc quyết định vào artifact bất biến

Một **send intent** nên ghi:

- sender/workload trusted identity;
- tenant, purpose, action, business case;
- canonical recipient identity set (To/Cc/Bcc) theo nguồn tin cậy;
- attachment refs kèm **version/digest**, links với policy;
- body/MIME digest hoặc immutable snapshot;
- classification/category, approved projection;
- policy decision version, approval reference và validity;
- trạng thái submission/delivery riêng;
- idempotency key và lifecycle.

### 20.2. Kiểm tra lại trước dispatch

Trước gửi, worker xác minh **quyền actor/recipient còn hiệu lực, artifact không đổi, approval còn đúng scope và policy hiện hành**. Với thư nhạy cảm, nếu kiểm tra không được, không tự fail-open raw payload.

### 20.3. Exactly-once gửi thư không tự có

Retry khi timeout có thể gửi trùng thư. Idempotency/outbox giúp giảm duplicate trong hệ thống nguồn, nhưng nếu provider đã nhận mà ACK thất lạc, trạng thái có thể chưa rõ. Dùng provider message reference, reconcile và chính sách retry, **không khẳng định exactly-once end-to-end vô điều kiện**.

## 21. State machine cho mail send và DLP review

~~~text
DRAFT
  -> PRE_SEND_VALIDATION
  -> POLICY_EVALUATED
       -> BLOCKED
       -> NEEDS_RECIPIENT_CORRECTION
       -> QUARANTINED_FOR_REVIEW
       -> APPROVED_FOR_SUBMISSION
             -> QUEUED
             -> REVALIDATING
             -> SUBMITTING
             -> PROVIDER_ACCEPTED / SUBMISSION_REJECTED / UNKNOWN
             -> DELIVERY_CONFIRMED / BOUNCED / UNKNOWN
             -> CASE_CLOSED (khi đã có kết luận phù hợp)

Phát hiện sau gửi:
PROVIDER_ACCEPTED hoặc DELIVERY_CONFIRMED
  -> SUSPECTED_MISDELIVERY
  -> EXPOSURE_ASSESSMENT
  -> CONTAINMENT_ACTIONS
  -> RECIPIENT_RECONCILIATION
  -> VERIFIED_REMEDIATION / PARTIALLY_REMEDIATED / UNRESOLVED
~~~

### 21.1. Phân biệt trạng thái được xác minh

- **BLOCKED_VERIFIED:** PEP xác nhận không phát qua target được kiểm soát.
- **PROVIDER_ACCEPTED:** provider đã nhận yêu cầu gửi, không đồng nghĩa delivered/read.
- **DELIVERY_CONFIRMED:** chỉ trong phạm vi tín hiệu delivery đáng tin.
- **READ/OPEN:** nếu có telemetry hợp lệ, vẫn không chứng minh người thật đã đọc hay chưa.
- **RECIPIENT_DELETION_CONFIRMED:** chỉ theo bằng chứng và scope có được; không bao phủ mọi bản forward.
- **UNKNOWN:** thiếu tín hiệu, không được tự ghi thành success.

## 22. Java/Spring Boot: Đặt policy ở server boundary

Đoạn Java sau biểu diễn **một luồng quyết định trước gửi**, không phải ứng dụng độc lập có thể biên dịch ngay. Các dịch vụ identity, resolver, detector, queue và policy đều là interface giả định cần hiện thực an toàn.

~~~java
public record EmailSendCommand(
    String caseRef,
    String purposeRef,
    java.util.List<String> recipientRefs,
    String bodyDraftRef,
    java.util.List<String> attachmentVersionRefs
) {}

public record SendDecision(
    String policyRef,
    String version,
    String action,
    String reasonCode
) {}

public interface EmailPolicyGateway {
    SendDecision evaluate(
        AuthenticatedActor actor,
        TrustedEmailEnvelope envelope);
}

public final class SensitiveEmailSendService {
    private final RecipientDirectory recipients;
    private final BusinessCaseRepository cases;
    private final ImmutableDraftStore drafts;
    private final EmailPolicyGateway policy;
    private final AuthorizedEmailOutbox outbox;

    public SensitiveEmailSendService(
            RecipientDirectory recipients,
            BusinessCaseRepository cases,
            ImmutableDraftStore drafts,
            EmailPolicyGateway policy,
            AuthorizedEmailOutbox outbox) {
        this.recipients = recipients;
        this.cases = cases;
        this.drafts = drafts;
        this.policy = policy;
        this.outbox = outbox;
    }

    public String requestSend(
            AuthenticatedActor actor, EmailSendCommand cmd) {
        // Actor và tenant được xác thực ở server, không từ request.
        var businessCase = cases.requireActorCanSend(
            actor, cmd.caseRef(), cmd.purposeRef());

        // Resolve từng recipient theo nguồn tin cậy;
        // xác minh To/Cc/Bcc/group membership theo hợp đồng.
        var audience = recipients.resolveAndAuthorize(
            actor, businessCase, cmd.recipientRefs());

        // Dựng snapshot immutable: body, attachment versions và digest.
        var envelope = drafts.createTrustedSendSnapshot(
            actor, businessCase, audience,
            cmd.bodyDraftRef(), cmd.attachmentVersionRefs());

        // Policy kiểm tra classification, purpose,
        // recipient, content và egress capability.
        var decision = policy.evaluate(actor, envelope);

        if (!"ALLOW".equals(decision.action())) {
            // Review/block phải được xử lý qua workflow riêng.
            throw new AccessDeniedException("Send requires review");
        }

        // Outbox có version và worker cần revalidate khi dispatch.
        return outbox.enqueueVersionedSendIntent(envelope, decision);
    }
}
~~~

### 22.1. Những phần cần bổ sung ở production

- Xác minh authorization trên từng case/record/field và từng recipient.
- MIME parser an toàn, giới hạn kích thước, attachment OCR/scanning.
- Idempotency, transaction/outbox, replay/retry, race handling.
- Recipient expansion/identity resolution và versioning.
- Approval/warn/quarantine workflow có phản hồi người dùng.
- Mail provider credentials, TLS/policy và kết quả submission.
- Không log raw attachment, headers chứa secrets hoặc token.
- Revalidate tại thời điểm worker gửi, không chỉ khi request API.
- Test client bypass, queue, file change và provider failure.

### 22.2. Frontend warning không thay server enforcement

Người dùng có thể gọi API trực tiếp hoặc job không dùng UI. **Security-critical decision** cần nằm ở backend/PEP có quyền thực thi, không ở JavaScript của browser.

## 23. Policy-as-code: Chặn gửi nhầm theo recipient và dữ liệu

Mẫu YAML là **pseudo-policy cho mục đích học tập**, không phải cấu hình của một vendor:

~~~yaml
policy_id: prevent_email_misdelivery
version: 4
taxonomy_ref: approved_classification_v2

defaults:
  unknown_sender_or_tenant: deny
  unknown_recipient_identity: review
  unknown_label: restrict_sensitive_egress
  missing_purpose: deny_raw_personal_data
  unscannable_restricted_attachment: quarantine
  unverified_group_expansion: review
  unapproved_external_recipient: deny_sensitive_payload
  raw_payload_in_alert_or_audit: forbidden

rules:
  - id: R_RECIPIENT_SCOPE
    require:
      - sender_can_act_on_case
      - every_recipient_authorized_for_scope
      - all_to_cc_bcc_reviewed
      - recipient_resolution_current
      - no_unapproved_forward_target_when_known
    otherwise: REQUIRE_CORRECTION_OR_APPROVAL

  - id: R_SENSITIVE_ATTACHMENT
    when:
      label_any: [Confidential, Restricted]
      channel: outbound_email
    require:
      - immutable_attachment_version_verified
      - all_recipients_allowed_for_attachment
      - scan_result_acceptable
      - approved_business_purpose
    otherwise: BLOCK_OR_QUARANTINE

  - id: R_BULK_EXPORT
    when:
      attachment_category_any:
        - personal.contact
        - personal.delivery_note
      row_scope_exceeds_assignment: true
    decision: BLOCK

  - id: R_CONTACT_MINIMIZATION
    when:
      recipient_purpose: active_delivery
    allowed_fields:
      - shipmentRef
      - deliveryStatus
      - scopedContactRelayRef
    prefer: RECIPIENT_SPECIFIC_PROJECTION

  - id: R_APPROVED_EXCEPTION
    require:
      - authorized_approval_ref
      - approved_recipient_set
      - exact_data_scope_and_artifact_digest
      - validity_and_review
    decision: ALLOW_WITH_SCOPED_EVIDENCE

enforcement:
  reauthorize_at_queue_dispatch: true
  compare_snapshot_and_attachment_digests: true
  do_not_treat_provider_ack_as_read_receipt: true
  require_pep_outcome_for_verified_block: true
  restrict_raw_evidence_access: true
  audit_metadata_only: true
~~~

### 23.1. Scope của exception

Một exception được phê duyệt cho **case A + recipient R + attachment version V** không cho phép cùng user gửi **case B + file mới**. Phải gắn quyết định với **recipient set, asset version, purpose, expiry và người duyệt**.

## 24. Giả mã bộ kiểm tra pre-send

~~~text
function evaluateOutboundEmail(senderSession, draftRef):
    sender = authenticateTrustedSender(senderSession)
    draft = loadVersionedDraft(draftRef, sender.tenant)
    recipients = resolveActualRecipients(
        draft.to, draft.cc, draft.bcc, draft.groupRefs
    )

    if recipients unresolved:
        return REVIEW_UNVERIFIED_RECIPIENTS

    case = loadTrustedBusinessContext(draft.caseRef)
    if not authorizeSenderForCaseAndAction(sender, case, SEND_EMAIL):
        return BLOCK_UNAUTHORIZED_SENDER

    content = parseSafeMimeAndAttachments(draft)
    if content.scanStatus == UNSCANNABLE:
        return evaluateUnscannablePolicy(content, case)

    requiredScope = deriveMinimumDataForPurpose(case, recipients)
    if content.hasFieldsOutside(requiredScope):
        return REQUIRE_PROJECTION_OR_BLOCK

    for recipient in recipients:
        if not authorizedRecipientForAssetPurposeFields(
            recipient, case, content.fields, sender.tenant
        ):
            return BLOCK_OR_REVIEW_RECIPIENT

    findings = detectSensitiveData(content, case.classification)
    decision = evaluatePolicy(
        sender, recipients, content, findings, case.purpose
    )

    if decision requiresApproval:
        storeScopedReviewWithoutRawInAlert(decision)
        return QUARANTINED

    if decision denies:
        emitMinimalDlpAlert(decision, PEP_BLOCK_VERIFIED_IF_CONFIRMED)
        return BLOCKED

    snapshot = freezeMessageRecipientsAndArtifactVersions(draft)
    enqueueWithPolicyVersionAndIdempotency(snapshot, decision)
    return QUEUED_FOR_REVALIDATION

# Worker: revalidate scope, recipient set, artifact digest và
# policy trước khi submit; không coi QUEUED là DELIVERED.
~~~

### 24.1. Không tự convert “review” thành ALLOW khi timeout

Nếu engine không liên hệ được directory/label registry, với dữ liệu nhạy cảm nên dùng hành vi an toàn đã phê duyệt (quarantine/deny/retry). Đồng thời cần **đường xử lý tác vụ thiết yếu** có thẩm quyền, không gây gián đoạn vô hạn thiếu owner.

## 25. DLP alert và evidence khi phát hiện gửi nhầm

Alert phải đủ để triage mà không tạo thêm bản sao email chứa dữ liệu cá nhân.

~~~json
{
  "alertRef": "EMAIL-DLP-DEMO-014",
  "eventRef": "SEND-ATTEMPT-DEMO-031",
  "senderRef": "USER-DEMO-019",
  "tenantRef": "TENANT-DEMO-1",
  "caseRef": "CASE-DEMO-041",
  "recipientCount": 3,
  "destinationClass": "EXTERNAL_UNAPPROVED",
  "assetRefs": ["EXPORT-DEMO-022"],
  "dataCategories": ["personal.contact", "delivery.note"],
  "policyRef": "prevent_email_misdelivery-v4",
  "ruleRefs": ["R_RECIPIENT_SCOPE", "R_SENSITIVE_ATTACHMENT"],
  "requestedAction": "BLOCK",
  "enforcementOutcome": "BLOCKED_VERIFIED",
  "confidenceBand": "HIGH",
  "severity": "HIGH",
  "evidenceRef": "EVIDENCE-DEMO-015",
  "status": "OPEN_FOR_TRIAGE"
}
~~~

**Mã và số lượng chỉ minh họa.** Trong thực tế, recipientRef, caseRef và counts cũng có thể liên kết cá nhân; cần quyền, retention, audit. Không lưu full To/Cc/Bcc, body, token hoặc attachment raw vào SIEM log chung theo mặc định.

### 25.1. Evidence và diễn biến

Một evidence record có thể tham chiếu **frozen MIME digest, attachment object version, recipient set hash/reference, policy version, PEP response và provider message reference**. Nếu cần giữ raw MIME để điều tra, cần **vault có quyền, mục đích, chain-of-custody và retention riêng**, không gửi bản raw trong ticket.

### 25.2. DLP alert không chứng minh đã mất dữ liệu

Nếu pre-send block, có thể chưa có thông tin nào được phát qua đường đó. Nếu provider ACK mà remote delivery status chưa biết, exposure assessment vẫn phải xác minh. Đừng gắn sự cố cho người dùng chỉ từ một rule match.

## 26. Triage và quyết định trong trường hợp cảnh báo gửi nhầm

Một workflow:

~~~mermaid
flowchart TD
    A[Email send observation / DLP alert] --> B[Kiểm tra source, policy, thời điểm]
    B --> C[Recipient set và dữ liệu thuộc scope nào?]
    C --> D{Email đã phát?}
    D -->|BLOCKED_VERIFIED| E[Đánh giá lỗi workflow/rule]
    D -->|UNKNOWN| F[Reconcile gateway/provider/queue]
    D -->|ACCEPTED/DELIVERED| G[Exposure assessment + containment]
    F --> G
    E --> H{Authorized hoặc false positive?}
    H -->|Yes| I[Đóng có lý do + cải tiến UX/rule]
    H -->|No| J[Khắc phục policy/permission]
    G --> K[Đối soát recipient và bản sao, evidence hẹp]
    K --> L[Escalate theo mức tác động và thẩm quyền]
    J --> M[Verify remediation]
    L --> M
    M --> N[Đóng với outcome và phạm vi kiểm chứng]
    I --> N
~~~

### 26.1. Tách ba kết luận

1. **Policy violation?** Thư có vượt recipient/purpose/field policy không?
2. **Was data exposed?** Đường egress nào thật sự phát nội dung?
3. **What can be remediated?** Có thể chặn link, thu hồi token, liên hệ recipient, xóa bản sao nào và có evidence tới đâu?

Ba câu trả lời có thể khác nhau. Gửi sai nhưng pre-send đã block vẫn là lỗ hổng workflow cần cải tiến, không phải bằng chứng recipient đã thấy nội dung.

## 27. Ứng phó sau khi email đã gửi sai

Một playbook thực hành:

1. **Báo ngay theo quy trình nội bộ**, không gửi forward raw email tới nhóm đông người để “nhờ kiểm tra”.
2. **Đóng băng thông tin phạm vi:** sender, recipient set đã biết, thời gian, asset/file version, message/provider reference.
3. Xác định **trạng thái thực tế**: draft, queued, provider accepted, delivered, bounced, accessed link, unknown.
4. Nếu chưa phát, **cancel/quarantine ở queue/gateway** theo quyền, xác minh outcome.
5. Nếu là link do tổ chức quản lý, **thu hồi grant/đổi ACL/khóa lượt tải mới** và kiểm tra đã ai truy cập; không xóa chứng cứ cần bảo toàn.
6. Nếu có bearer token/secret trong thư, đánh giá **revoke/rotate credential** với phạm vi đúng, bảo đảm dịch vụ hợp lệ có phương án thay thế.
7. Xem mức nhạy cảm, số chủ thể, loại dữ liệu, tính công khai và khả năng recipient tiếp tục chia sẻ.
8. Liên hệ recipient qua **kênh được duyệt** khi phù hợp; yêu cầu không dùng, không chuyển tiếp và xử lý bản sao theo trách nhiệm.
9. Không đòi người nhận xác nhận bằng cách **gửi lại dữ liệu nhạy cảm** hoặc ảnh chụp có raw PII.
10. Security/privacy/legal/data owner xác minh nghĩa vụ thông báo và retention **theo phạm vi luật/chính sách thực tế**, không suy áp dụng cho mọi trường hợp.
11. Theo dõi **ACK, applied, verified, unknown** của recipient riêng.
12. Sửa nguồn lỗi: mapping case, autocomplete, attachment picker, group policy, user training hoặc connector coverage.
13. Kiểm tra **forwards, shared mailbox, provider logs, export artifacts, downstream copies** theo khả năng/thẩm quyền.
14. Đóng case với **giới hạn kiểm chứng rõ**, không tuyên bố thu hồi tuyệt đối khi không có bằng chứng.

### 27.1. Không tự xóa mail/log chứng cứ

Khi nghi ngờ sự cố, xóa mọi thư ngay để “không còn dữ liệu” có thể làm mất bằng chứng cần phân tích hoặc nghĩa vụ bảo toàn. Cần **hạn quyền, lưu phần cần theo retention/hold đã được xác minh, xử lý phần thừa**.

### 27.2. Khi gửi sai người có thiện chí

Lời đề nghị không mở, không forward và xóa bản sao có thể giúp giảm phơi lộ. Tuy nhiên, **lời xác nhận của recipient không tự chứng minh không còn mọi bản**. Phải ghi phạm vi có thể xác nhận, ví dụ recipient nói đã xóa khỏi mailbox nhưng không chứng minh backup/forward.

## 28. Trách nhiệm của người gửi và đội hệ thống

| Vai trò | Trách nhiệm |
| --- | --- |
| Người gửi | Xác minh recipient và tệp, nêu mục đích, báo sai sót kịp thời |
| Data owner | Chốt scope dữ liệu cần chia sẻ, nhãn và recipient được duyệt |
| IAM/Directory owner | Danh bạ, group/alias lifecycle, membership và quyền |
| Mail platform owner | Client/gateway/queue policies, delivery logs, routing |
| DLP engineer | Detector, content scanner, tuning false positives/negatives |
| App/API owner | Output projection, case/tenant authorization, attachment mapping |
| Security/SOC | Triage, containment theo quyền, correlation |
| Privacy/data protection | Đánh giá phạm vi thông tin cá nhân và ứng phó theo chính sách |
| Legal/compliance | Xác minh nghĩa vụ cụ thể, preservation/notification nếu áp dụng |
| Partner owner | Làm việc với recipient/provider và onward sharing |
| SRE/operations | Monitoring, rollback, delivery/retry và diễn tập sự cố |

### 28.1. Tránh trách nhiệm mơ hồ

Không thể yêu cầu “người dùng cẩn thận hơn” rồi bỏ qua lỗi **attachment mapping hoặc thiếu authorization trong API gửi tự động**. Cần kiểm soát kỹ thuật, UX, governance và owner cụ thể cho từng đường.

## 29. False positives, ngoại lệ và cải tiến UX

Một policy có thể cảnh báo nhầm vì file synthetic, domain mới được duyệt hoặc dữ liệu đã redact. Khi xử lý:

- Xác minh label, source, purpose, recipient identity và content classification.
- Phân biệt **false match**, **approved exception**, **đúng cảnh báo nhưng business flow cần sửa**.
- Cập nhật rule với version và negative/positive regression tests.
- Không tạo allowlist toàn domain vĩnh viễn để “hết cảnh báo”.
- Exception cần **sender/recipient/case/asset/action/field/time** scope, người duyệt và điều kiện chấm dứt.
- Thống kê override và phản hồi người dùng, nhưng không suy động cơ qua một cú click.
- Khi bị cảnh báo thường xuyên vì nghiệp vụ hợp lệ, cải thiện **recipient-specific report** hoặc secure portal, không chỉ tăng mức chặn.

### 29.1. Phê duyệt có thể thay đổi theo file version

Nếu file được chỉnh sửa sau khi phê duyệt, approval cũ không mặc nhiên cho phép phát. Cần gắn approval với **artifact digest/version và recipient set**.

### 29.2. Người nhận mới không phải lúc nào cũng sai

Một đối tác mới được phê duyệt có thể cần được gửi hợp lệ. DLP nên hỗ trợ **workflow xác minh/phê duyệt** thay blanket BLOCK mọi external recipient; đồng thời không lấy “đã từng gửi” làm tiêu chí đủ để ALLOW.

## 30. Privacy-by-design của chính hệ thống DLP/email

Hệ thống bảo vệ email cũng xử lý dữ liệu nhạy cảm:

- Raw MIME, attachments trong quarantine.
- Recipient addresses, contact graph và email history.
- AI/ML scan outputs, OCR text và excerpts.
- DLP alerts/case notes và logs của nhân viên.
- Provider message IDs, delivery/engagement telemetry.
- Credential hoặc secrets bị phát hiện.

### 30.1. Nguyên tắc

1. **Minimize collection:** chỉ lấy metadata hoặc content cần kiểm tra.
2. **Segregate evidence:** raw MIME/attachment trong kho riêng có ACL/retention.
3. **Purpose limitation:** người xem alert không tự có quyền đọc mọi email.
4. **Data quality:** nhận diện nhầm người/tenant phải được sửa, không chỉ che UI.
5. **Audit appropriately:** xem raw phải có lý do và kiểm toán tối thiểu.
6. **Limit secondary use:** không tự dùng email body để đào tạo mô hình hoặc phân tích nhân viên ngoài mục đích được duyệt.
7. **Retain/dispose:** alerts, evidence, queued messages, quarantine, logs và backups có lịch riêng.
8. **Explain warnings:** người dùng hiểu điều cần sửa mà không lộ thông tin của bên khác.

## 31. Retention, backup và bản sao gửi email

| Bản sao | Điểm cần quản trị |
| --- | --- |
| Draft và autosave | Có thể chứa dữ liệu nhạy cảm trước gửi |
| Queue/outbox | Raw MIME hoặc reference, TTL và quyền worker |
| Quarantine | Evidence có thể giữ raw attachment |
| Sent Items | Bản sao ở mailbox người gửi |
| Gateway/provider logs | Có thể chứa headers và payload theo cấu hình |
| Recipient mailbox | Thường ngoài quyền kiểm soát trực tiếp của nguồn |
| Local download/forward | Có thể tồn tại không quan sát được |
| Search/index/preview | Bản dẫn xuất từ body/file |
| Backup/snapshot | Khôi phục dữ liệu hoặc ACL cũ |
| Incident case/evidence vault | Có purpose và hold riêng nếu được duyệt |
| Staging/test | Không tự sao chép email production để tái hiện lỗi |

### 31.1. Retention không được kéo dài chỉ vì có alert

Một DLP alert chỉ cần metadata có thể không cần giữ full MIME lâu. Nếu có sự cố/preservation hold được xác minh, phạm vi giữ phải đúng dữ liệu/chứng cứ, không “giữ mọi email của người liên quan vô thời hạn”.

### 31.2. Restore cần đối soát

Sau restore mailbox/gateway/queue/attachment store, phải đối soát **revoke, policy version, deleted data, recipient scopes và queued jobs** trước khi mở đường gửi tự động để tránh thư đã bị hủy hoặc dữ liệu quá hạn được phát lại.

## 32. Bộ kiểm thử end-to-end

| Test case | Kết quả mong đợi |
| --- | --- |
| Gửi status tối thiểu cho đúng khách/đúng order | ALLOW đúng scope |
| Autocomplete chọn nhầm người trùng tên | Cảnh báo/deny theo recipient authorization |
| External partner đúng domain nhưng user không được duyệt | Không ALLOW theo domain |
| Reply all thêm người ngoài case | Reevaluate toàn recipient set và body |
| Bcc có recipient ngoài phạm vi | Kiểm tra Bcc như các recipient khác |
| Mailing list mới thêm thành viên | Re-resolve hoặc review trước dispatch |
| Alias trỏ sai tenant | Không phát asset chéo tenant |
| Forward thread chứa raw quoted text | DLP quét toàn MIME/body |
| Template map file row B với email row A | Chặn vì record–recipient mismatch |
| CSV có sheet ẩn/nhóm thông tin không cần | Quét/projection đúng format |
| PDF có black overlay nhưng text layer raw | Không coi redacted hoàn tất |
| Email chứa inline image có thông tin cá nhân | Detector/OCR hoặc review theo scope |
| ZIP nhiều cấp không scan được | UNSCANNABLE, không NEGATIVE |
| Encrypted attachment | Áp policy riêng, không giả định an toàn |
| Link public tới Restricted asset | Block hoặc đổi quyền theo policy |
| Link authenticated portal tới recipient được duyệt | Recheck tại lúc mở |
| Signed URL còn hạn sau revoke | Kiểm tra storage/proxy enforcement thực |
| Người nhận Bcc không được phép | Không phát dù không hiển thị trong thread |
| Reply-To bất thường | Kiểm tra đường phản hồi, UI cảnh báo phù hợp |
| Client gửi request bỏ qua warning | Backend vẫn enforce policy |
| SMTP path không qua gateway chính | Phát hiện blind spot hoặc hạn credentials |
| Provider ACK lost rồi retry | Không gửi trùng mù, reconcile message reference |
| Job queued trước actor revoke | Worker reauthorize trước gửi |
| Attachment đổi version sau scan | Digest mismatch → không gửi artifact mới |
| User gửi grant/label giả trong request | Không tin client metadata |
| Scanner timeout | Không tự chuyển ALLOW với dữ liệu nhạy cảm |
| Policy BLOCK nhưng gateway không ACK | Outcome UNKNOWN, điều tra |
| Rule false positive với fixture synthetic | Có review và regression, không tắt rule global |
| Same email gửi người nhận có quyền khác nhau | Tách thư/projection hoặc không gửi raw |
| Tệp có secret/API token | Block/review và xử lý credential theo authority |
| Email đã sent và recall thất bại | Playbook after-send, không hứa thu hồi |
| Evidence được nhân viên mở ngoài case | Vault từ chối raw |
| Email logs có raw PII | Scanner/test phát hiện, giảm ghi thừa |
| Backup restore khôi phục job cũ | Reconcile và không gửi lại |
| Dữ liệu test/CI | Synthetic, không email tới recipient thật |
| User cần gửi khẩn cấp | Scoped exception đúng thẩm quyền |
| Accessibility cảnh báo | Dễ hiểu và cho phép chỉnh recipient/attachment |

### 32.1. Given–When–Then

~~~text
Given:
  - email tới đúng địa chỉ khách A
  - attachment lại chứa hóa đơn của tenant B
When:
  - hệ thống kiểm tra mail trước dispatch
Then:
  - chặn vì asset–recipient/case mismatch
  - không coi địa chỉ cú pháp hợp lệ là đủ quyền
  - audit chỉ metadata và reference an toàn

Given:
  - hai người có cùng display name
  - một người ở domain đối tác chưa duyệt
When:
  - user dùng autocomplete chọn người nhận
Then:
  - UI hiển thị address thực và destination class
  - backend kiểm tra recipient identity/purpose
  - nếu không hợp lệ, không phát tài liệu nhạy cảm

Given:
  - pre-send policy ALLOW file version V2
  - worker nhận file version V3 sau khi queue
When:
  - worker chuẩn bị gửi
Then:
  - digest/version không khớp, revalidate hoặc block
  - không dùng approval V2 cho V3

Given:
  - gateway requestedAction=BLOCK
  - không nhận confirmation PEP
When:
  - dashboard tổng hợp sự kiện
Then:
  - outcome=UNKNOWN, không tính verified blocked
  - điều tra queue/provider/recipient evidence

Given:
  - email đã delivered tới recipient sai
When:
  - gửi yêu cầu recall và revoke file link
Then:
  - ngăn truy cập mới trong scope được quản lý
  - không tuyên bố mailbox/file đã tải tự biến mất
  - theo dõi recipient confirmation và remaining risk
~~~

## 33. Chỉ số quan sát và kiểm soát chất lượng

| Metric | Câu hỏi | Giới hạn diễn giải |
| --- | --- | --- |
| Wrong-recipient attempts detected | Đã phát hiện bao nhiêu trường hợp? | Nhiều alert không chắc nhiều sai phạm |
| Pre-send block verified | Bao nhiêu luồng bị chặn thật tại PEP? | Cần target và outcome rõ |
| Unknown delivery/outcome | Có bao nhiêu trường hợp thiếu evidence? | Không tự coi là thành công |
| False positive rate | Bao nhiêu cảnh báo sai? | Phụ thuộc tập có ground truth |
| False negative coverage tests | Kênh/formats nào bị bỏ sót? | Không đo được FN từ alert queue riêng |
| Recipient correction rate | Warning giúp sửa địa chỉ/file? | Không chứng minh mọi lỗi đều được chặn |
| Override/approval scope | Có exception nào quá rộng? | Cần owner và expiry |
| Time to contain after-send | Phát hiện tới bước giảm phơi lộ bao lâu? | Containment khác deletion |
| External group blind spots | Có alias không resolve membership? | Không có alert chưa chắc an toàn |
| Sensitive file version mismatch | Có TOCTOU khi gửi? | Cần artifact pinning |
| Bulk export after revoke | Job còn gửi khi quyền hết? | Theo permission version |
| Raw payload in audit/SIEM | Alert có tạo bản sao nhạy cảm? | Detection scanner có FN |
| Recipient acknowledgment status | Bên nhận nào chưa phản hồi? | ACK không là bằng chứng mọi bản copy đã xóa |
| Restore replay incidents | Backup có làm gửi lại email cũ? | Cần diễn tập và đối soát |
| Legitimate workflow interruption | Chặn nhầm gây ảnh hưởng nhiệm vụ? | Giảm warning fatigue, cải thiện projection |

### 33.1. Đo theo severity và channel

Một email chứa secret tới public mailbox cần ưu tiên khác thông báo Internal gửi nhầm trong cùng nhóm. Tách số liệu **theo data category, channel, actual outcome, purpose và tác động**. Không tối ưu chỉ theo số alert đóng càng nhanh càng tốt.

## 34. Case study: Gửi nhầm báo cáo giao vận cho đối tác

Hệ thống thương mại có:

~~~text
orders(
  order_ref, tenant_ref, customer_ref, status,
  delivery_address, recipient_phone,
  delivery_note, completed_at
)

support_cases(
  case_ref, tenant_ref, order_ref,
  assigned_support_ref, state
)

email_send_intents(
  intent_ref, sender_ref, case_ref,
  recipient_set_ref, body_version_ref,
  attachment_versions_ref, policy_version, state
)

export_artifacts(
  artifact_ref, tenant_ref, dataset_ref,
  data_classification, object_version_ref,
  content_digest, created_by
)

dlp_email_alerts(
  alert_ref, intent_ref, rule_refs, severity,
  requested_action, enforcement_outcome, status
)
~~~

### 34.1. Hiện trạng

1. Nhân viên Support được giao **CASE-DEMO-041** của tenant A.
2. Cần thông báo tình trạng giao hàng cho đối tác đã phê duyệt xử lý **SHIP-DEMO-018**.
3. Trong danh bạ có hai người cùng display name: một người ở partner.example, một địa chỉ bên ngoài tương tự.
4. Nhân viên dùng autocomplete chọn nhầm recipient.
5. Report export được tạo từ bảng chung, chứa nhiều số liên hệ/địa chỉ và deliveryNote ngoài scope một chuyến.
6. Bản PDF “đã che” chỉ có overlay; text layer vẫn giữ raw.
7. Cc có một mailing list mà thành viên chưa được xác minh tại thời điểm gửi.
8. Một email cũ trong thread có file đính kèm khác.
9. Worker queue đang chờ; sau đó actor mất quyền case do chuyển nhiệm vụ.
10. Signed URL được dự kiến tạo sau khi email được chấp thuận.
11. Mail gateway đôi khi không phản hồi kết quả chặn vì timeout.
12. Provider logs, quarantine, backup và SIEM có bản sao metadata/attachment theo thiết kế cũ.

### 34.2. Phân tích nguyên nhân và điểm chặn

| Điểm | Rủi ro | Biện pháp |
| --- | --- | --- |
| Autocomplete | Chọn nhầm identity | Hiển thị address thực, check recipient registry |
| Cc mailing list | Membership chưa biết | Review/resolve trước dispatch, thay secure portal |
| File export | Vượt scope case/shipment | Tạo report chỉ gồm status/refs |
| PDF overlay | Text layer vẫn raw | Redact thực và kiểm chứng binary |
| Thread history | File cũ không còn đúng purpose | Forward summary thay full thread |
| Actor permission | Revoke giữa queue | Revalidate trước send |
| Signed URL | Có thể tiếp tục tải sau revoke | Link authenticated, ACL và lifecycle hẹp |
| Gateway timeout | Không biết block thật chưa | Outcome UNKNOWN, reconcile với provider |
| Logs/SIEM | Chứa bản sao nội dung thừa | Audit metadata, evidence vault |
| Backup | Restore có thể phát lại job | Reconcile state và idempotency |

### 34.3. Quy trình cải tiến

1. Định nghĩa email dành cho đối tác chỉ cần **shipmentRef, status và reference được phép**, không raw customer export.
2. Thêm recipient registry theo **identity + tenant + task/purpose**.
3. Tách To/Cc/Bcc và re-resolve mailing list; với external group không biết membership, chuyển sang secure portal.
4. Thay việc gửi CSV bằng **recipient-specific projection** do backend tạo.
5. Nếu phải phát PDF, tạo **redacted artifact thực**, kiểm tra text layer, metadata, object version.
6. DLP pre-send xác minh **sender, recipient set, purpose, label, attachment digest, links**.
7. Đặt policy BLOCK hoặc REVIEW khi recipient chưa được phép hoặc artifact không scan được.
8. Đưa **send intent bất biến** vào queue, worker revalidate assignment, recipient, file version trước dispatch.
9. Ghi outcome **BLOCKED_VERIFIED** chỉ khi PEP xác nhận; nếu timeout giữ UNKNOWN.
10. Không để gateway logging hoặc SIEM giữ full attachment; dùng evidenceRef nếu điều tra cần.
11. Nếu email đã gửi, kích hoạt playbook after-send, revoke đường tải có kiểm soát và đối soát recipient.
12. Test với dữ liệu giả và domain .example, không phát mail tới danh tính thật.
13. Theo dõi false positives, legitimate workflows, unknown outcomes và cải tiến UI/authorization.
14. Áp retention/cleanup đúng scope cho outbox, quarantine, logs, file và backups.

### 34.4. Mẫu email đầu ra tối thiểu

Email cho recipient đúng nhiệm vụ có thể chỉ chứa:

~~~text
Chủ đề: Cập nhật chuyến giao SHIP-DEMO-018

Trạng thái chuyến: Đang xử lý
Mã tham chiếu: SHIP-DEMO-018

Xem thông tin được phép tại cổng đối tác:
https://portal.partner.example/shipments/SHIP-DEMO-018

Lưu ý: URL minh họa, không chứa token thật. Cổng phải yêu cầu
xác thực, kiểm tra scope và quyền tại thời điểm truy cập.
~~~

Không gửi raw phone, địa chỉ của các đơn khác, full customer profile hoặc một attachment không cần. Link phải là **đường truy cập có quyền**, không giả định chỉ vì URL dài nên an toàn.

### 34.5. Các tình huống kiểm chứng

- Recipient đúng domain nhưng sai người/case vẫn bị từ chối raw export.
- Mailing list không xác minh được bị review thay vì ALLOW mặc định.
- Report hẹp được gửi hợp lệ không gặp cảnh báo thừa vì chỉ gửi status.
- PDF overlay chưa redact bị phát hiện trước dispatch.
- Worker không gửi khi actor đã mất quyền hoặc file digest đổi.
- Gateway timeout không được thống kê là chặn thành công.
- Email đã giao không được coi là thu hồi chỉ vì click recall.
- Recipient có link đã tải trước revoke vẫn phải đối soát bản sao riêng.
- Log/quarantine/SIEM không phát sinh bản raw ngoài scope.
- Restore queue không phát lại thư đã bị hủy/đã gửi.

### 34.6. Bài tập cho người học

1. Thiết kế policy cho **một recipient nội bộ, một partner được duyệt và một external chưa xác minh**.
2. Định nghĩa những field tối thiểu recipient giao vận cần nhận.
3. Quyết định trong tình huống **mailing list không thể expand** sẽ BLOCK hay REVIEW; nêu lý do.
4. Đề xuất cách gắn approval với attachment version và recipient set.
5. Mô tả test chứng minh một file PDF đã redact thực.
6. Viết timeline cho trường hợp gateway BLOCK timeout và provider ACK không rõ.
7. Phân biệt trạng thái **queue canceled, provider accepted, delivered, link accessed, recipient deleted**.
8. Xác định những evidence tối thiểu phải giữ khi điều tra đã gửi nhầm.
9. Chỉ ra các giới hạn của S/MIME/TLS nếu chọn sai public key hoặc email.
10. Đề xuất cách giảm warnings bằng thiết kế secure portal thay gửi raw attachment.

## 35. Checklist review trước khi triển khai

- **Inventory:** Đã biết file, field, email history, derived copies và owner.
- **Purpose:** Email có mục đích cụ thể; không gửi raw thừa.
- **Recipients:** To/Cc/Bcc/Reply-To được đánh giá, identity không chỉ dựa display name.
- **Directory:** Alias/group/membership có nguồn tin cậy và độ mới phù hợp.
- **Authorization:** Mỗi recipient được phép đúng case/tenant/field/action.
- **Attachments:** File đúng version/digest, scan được, không có hidden raw.
- **Links:** Không public mặc định; download được reauthorize và có lifecycle.
- **Body:** HTML/plaintext/MIME quoted history, subject và inline images được xem xét.
- **Classification:** Label/category/unknown/conflict được xử lý đúng.
- **DLP detector:** Regex/EDM/OCR/fingerprint có tests và false-negative review.
- **Policy:** ALLOW/WARN/REVIEW/QUARANTINE/BLOCK có điều kiện rõ.
- **PEP:** Có enforcement thật ở pre-send/backend/gateway, không chỉ UI.
- **Timeout:** UNKNOWN khác BLOCKED_VERIFIED; không fail-open nhạy cảm không duyệt.
- **Queue:** Revalidation sau role/recipient/file changes, idempotency.
- **Email crypto:** TLS/S-MIME/PGP không bị nhầm thành recipient authorization.
- **Undo/recall:** UX không hứa thu hồi tuyệt đối sau delivery.
- **Alerts:** Metadata tối thiểu; không gửi raw file vào SIEM/ChatOps.
- **Evidence:** Có vault, quyền, reason và retention riêng.
- **Incident:** Có playbook after-send và escalation tới owner thích hợp.
- **Recipients:** Xử lý external copies/ACK/VERIFIED trung thực.
- **Logs:** Không ghi plaintext body, secrets, headers nhạy cảm.
- **Retention:** Outbox, drafts, quarantine, logs, evidence, backup có disposition.
- **Test:** Synthetic fixtures, recipient variants, async race, PDF hidden layers.
- **Metrics:** Detection quality, unknown outcomes, verified blocks, legitimate impact.
- **Accessibility:** Cảnh báo dễ hiểu, người dùng có thể sửa địa chỉ/file.
- **Ownership:** Có owner cho policy, directory, mail gateway, app, partner, incident.

## 36. Tổng kết

**Ngăn gửi nhầm email** là bài toán **phân quyền và tối thiểu hóa dữ liệu trước khi truyền**, kết hợp thiết kế UX, identity, danh bạ, DLP, attachment/link governance, mail gateway và xử lý sự cố. Một thư gửi “đúng địa chỉ” vẫn có thể sai nếu **nội dung, người trong Cc/Bcc, mục đích, quyền, phiên bản file hoặc thời điểm** không phù hợp.

Chuỗi thực hành là **kiểm kê và phân loại → xác định dữ liệu tối thiểu → xác minh To/Cc/Bcc/group/recipient identity → kiểm tra purpose/tenant/record/field → scan body/MIME/attachment/link → quyết định ALLOW/WARN/REVIEW/BLOCK tại PEP → ràng buộc file/recipient phiên bản → revalidate trước dispatch → ghi outcome thực tế → triage sau sự kiện và đối soát bản sao → retention/audit/test**.

Thiết kế đạt yêu cầu khi **các đường gửi nhầm có thể được ngăn tại điểm còn kiểm soát được**, người nhận chỉ nhận dữ liệu thực sự cần và được phép, cảnh báo không tự tạo thêm bản sao nhạy cảm; đồng thời hệ thống **không phóng đại khả năng thu hồi thư đã giao, file đã tải hoặc dữ liệu đã được chuyển tiếp**.

