# Delete export

Trong chương **Data deletion** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, **Delete export** là quy trình **ngừng cung cấp và xử lý xóa các bản dữ liệu đã xuất** (*export artifacts*), cùng những bản sao và dữ liệu dẫn xuất thuộc phạm vi quản trị, khi chúng không còn được phép hoặc không còn cần thiết cho mục đích đã được phê duyệt. Một export có thể là CSV, XLSX, PDF, JSON, file nén, gói chứng từ, ảnh, tệp tải từ BI, file đặt trong object storage, attachment email, dữ liệu chuyển cho đối tác hoặc kết quả truy vấn được lưu thành download. **Xóa export không đồng nghĩa tự động xóa dữ liệu nguồn**; ngược lại, xóa bản ghi nguồn cũng không tự xóa được những file từng được gửi đi.

Một ví dụ dễ thấy: bộ phận hỗ trợ giao hàng tạo CSV gồm tên khách, số điện thoại và địa chỉ để xử lý sự cố. Nhiệm vụ kết thúc nhưng file vẫn nằm trên laptop, cloud drive, link chia sẻ, thư đính kèm và bản copy của đối tác. Nếu ứng dụng chỉ xóa bản ghi trong bảng orders hoặc chỉ ẩn nút Download thì **những bản xuất này vẫn có thể tồn tại**. Quy trình Delete export phải xác định đối tượng và người nhận, trạng thái đã tải/chia sẻ, căn cứ giữ hoặc xóa, quyền thực thi, các bản sao có thể kiểm soát và bằng chứng thực sự nhận được.

Nội dung gắn với mô tả module: kiểm kê và phân loại dữ liệu, giảm thu thập và chia sẻ, masking/redaction, retention và xóa, bảo vệ log, bản sao và dữ liệu kiểm thử trong toàn bộ vòng đời. **Không có một thời hạn lưu, công nghệ xóa hay nghĩa vụ pháp lý chung cho mọi hệ thống.** Các chính sách, ngưỡng, role và ví dụ dưới đây phục vụ học tập; thời hạn giữ và căn cứ xử lý cần được data owner và các đầu mối có thẩm quyền phê duyệt theo bối cảnh thực.

> **Nguyên tắc:** Một export là **một tài sản dữ liệu có vòng đời riêng**. Trước khi xuất phải biết *ai, vì sao, trường nào, bản ghi nào, kênh nào, người nhận nào và giữ đến khi nào*; khi xóa phải biết *đã chấm dứt quyền, đã xóa ở đâu, còn bản sao nào và bằng chứng/giới hạn nào*. Không tuyên bố “đã xóa hoàn toàn” chỉ vì một file biến mất khỏi danh sách hoặc một link đã bị thu hồi.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **Delete export** và phân biệt với **delete source record, revoke link, expire signed URL, hide UI, delete object, delete version, purge cache, redact file**.
2. Xác định các loại export được tạo từ API, BI, data warehouse, log, báo cáo, email, cloud storage, đối tác và AI.
3. Thiết kế **export registry** có owner, business purpose, record/field scope, classification, recipients, lineage, timestamps, expiration và deletion state.
4. Xác định **triggers** xóa export theo task closure, retention expiry, revoke access, data correction/deletion request, policy change và incident.
5. Xử lý những ngoại lệ giữ có căn cứ như **approved retention obligations, legal hold, active dispute**, đồng thời tránh giữ vô hạn.
6. Thiết kế quy trình **revoke → locate copies → evaluate holds → delete eligible copies → verify → record outcomes** với trạng thái rõ.
7. Phân biệt **logical deletion, physical erasure, object version deletion và cryptographic erasure** và giới hạn mỗi cơ chế.
8. Xử lý link, CDN, browser cache, local downloads, email attachments, spreadsheets, shared drives, backups, partner copies và derived datasets.
9. Bảo vệ metadata, log và bằng chứng xóa để chúng không tạo thêm bản sao nhạy cảm.
10. Xây pseudocode, YAML policy, SQL, Java/Spring Boot cho export deletion, idempotency, safe retries và concurrency.
11. Viết kiểm thử về quyền, tenant, retention, versioning, partial failure, pending external confirmation, restore/replay và audit.
12. Đánh giá thành công theo **phạm vi đã xác minh**, không đồng nhất request “Delete” với kết quả đã xóa ở mọi nơi.

## 2. Export là một tài sản, không phải chỉ một nút Download

Một ứng dụng có thể sinh bản export bằng cách chạy report job, serialize query kết quả và trả file về trình duyệt. Nhưng thời điểm server tạo file chỉ là **bước đầu của vòng đời**:

- Export được tạo trong memory, temp directory hoặc object storage.
- Backend ghi job record và cấp download URL hoặc streaming response.
- Browser tải xuống máy hoặc lưu trong download history.
- Người dùng đưa file vào cloud drive, email/chat hoặc BI workspace.
- Đối tác nhận và có thể tạo bản sao mới.
- Một scheduler có thể cache, duplicate, snapshot hoặc backup export.
- File hoặc dữ liệu được nhập lại vào một hệ thống khác.
- Một link hoặc permission có thể tồn tại lâu hơn purpose.

**Ranh giới quản trị thay đổi ở mỗi bước.** Hệ thống tạo export có thể xóa object gốc và thu hồi link của mình, nhưng thường không thể tự xóa bản mà người dùng đã lưu trên một thiết bị ngoài quản lý hoặc bản sao do đối tác tạo.

### 2.1. Cần kiểm kê loại output

| Loại export | Nơi thường xuất hiện | Rủi ro |
|---|---|---|
| CSV/TSV | Browser Downloads, object storage, cloud drive | Mở bằng nhiều công cụ; dễ copy |
| XLSX | Thiết bị, mailbox, shared folder, BI | Hidden worksheets, formulas, cached values |
| PDF | Download, email, print, case system | Text layer, metadata, attachments, version history |
| JSON/JSONL | API client, job artifact, data lake | Raw fields/nested objects, logging |
| ZIP/archive | Tệp tổng hợp, partner transfer | Dữ liệu nhiều tệp, encrypted/uninspectable |
| Query snapshot | BI warehouse, temp table/materialized view | Truy vấn và sao lại không thấy như file |
| Image/screenshot | Chat, support tickets, session replay | Chứa dữ liệu đã hiển thị |
| Message/attachment export | Email, chat, ticket | Người nhận có thể chuyển tiếp |
| ML/AI export | Prompt/context snapshot, dataset, vector index | Người nhận/provider và retention riêng |
| Log/debug export | Incident ticket, CI artifact | Secrets và thông tin cá nhân ngoài mục đích |

### 2.2. Export có thể chứa dữ liệu không hiển thị

Một bảng UI chỉ hiện masked phone nhưng nút Export của grid library có thể lấy raw row model. Vì vậy **xóa export không thay việc ngăn tạo export thừa ở nguồn**. Người chỉ được VIEW_MASKED không tự có quyền EXPORT_RAW.

### 2.3. Export được dùng lại là copy mới

Một CSV được tải rồi nhập vào spreadsheet khác hoặc upload sang SaaS tạo một nhánh lineage mới. Khi xử lý deletion phải xem phạm vi quản lý và quyền liên quan tới nhánh đó.

## 3. Delete export khác những hành động nào?

| Hành động | Điều thực sự làm | Không chứng minh điều gì |
|---|---|---|
| **Ẩn nút Download** | Không còn hiển thị UI action | Object/URL cũ đã bị vô hiệu |
| **Revoke share ACL** | Người nhận có thể không mở được link nữa | Các bản đã tải đã bị xóa |
| **Expire signed URL** | Token truy cập hết hạn theo cơ chế | Không còn bản sao file khác |
| **Delete export job row** | Bỏ metadata job khỏi bảng | Blob hoặc file đã bị xóa |
| **Delete current object** | Xóa version đang chỉ tới | Previous versions/replicas đã bị xóa |
| **Delete all eligible versions** | Xử lý các version được phép | Backup/caches/recipient copies đã hết |
| **Purge CDN/cache** | Gỡ cache ở phạm vi hỗ trợ | Browser/local/offline copies đã hết |
| **Delete local file** | Xóa tại thiết bị có quyền kiểm soát | Có bản khác hoặc phục hồi vật lý bất khả |
| **Delete source data** | Xử lý dữ liệu ở nguồn | Những export từng tạo đã bị thu hồi |
| **Redact exported document** | Tạo bản giảm dữ liệu cho phát hành | Original export đã biến mất |
| **Crypto-erasure** | Hủy khóa để làm ciphertext không đọc được trong điều kiện xác định | Mọi plaintext/backup khóa/copy đều không tồn tại |
| **Delete export end-to-end** | Điều phối xóa và đối soát các bản sao trong phạm vi | Tuyệt đối mọi bản đã từng được nhìn/tải đều bị xóa |

### 3.1. Unlink không mặc nhiên là secure erase

Xóa path hoặc database reference có thể khiến file không còn truy cập theo đường cũ, nhưng bytes, backups, version history hoặc blocks có thể còn. Mức chứng minh phụ thuộc nền tảng, storage semantics, yêu cầu áp dụng và điều kiện kiểm chứng.

### 3.2. Chặn quyền truy xuất là một bước riêng

Khi có yêu cầu xóa hợp lệ hoặc sự cố, thường cần **chặn tạo download mới và revoke quyền** càng sớm càng phù hợp, trước khi job xóa các bản sao. Việc này giảm phơi nhiễm tiếp diễn nhưng không đủ để báo disposed.

### 3.3. Không xóa nguồn chỉ vì export hết hạn

Một báo cáo CSV có thể hết hạn giữ trong khi source transaction còn nghĩa vụ lưu khác. Xóa export theo TTL không tự cấp quyền xóa bảng source.

## 4. State machine của export từ tạo đến disposition

~~~mermaid
stateDiagram-v2
    [*] --> Requested
    Requested --> Generating: actor/purpose/scope verified
    Generating --> Ready: payload + manifest verified
    Generating --> Failed: generation failure
    Ready --> Shared: approved delivery
    Ready --> Expired: export TTL reached
    Shared --> Expired: sharing purpose ended
    Shared --> RevocationPending: revoke or incident
    Expired --> RevocationPending: scheduled cleanup
    RevocationPending --> CopiesDiscovered: revoke grants and enumerate
    CopiesDiscovered --> HoldReview: evaluate retention/hold
    HoldReview --> DeletionPending: eligible copies
    HoldReview --> Held: approved scoped hold
    Held --> HoldReview: hold released / reevaluate
    DeletionPending --> VerifyDeletion: execute idempotently
    VerifyDeletion --> PartiallyDeleted: some copies unconfirmed
    PartiallyDeleted --> DeletionPending: retry / follow up
    VerifyDeletion --> Disposed: all in-scope deletions verified
    Disposed --> [*]
~~~

### 4.1. Các trạng thái phải phân biệt

- **Expired**: đã đến hạn theo policy, chưa chứng minh xóa.
- **AccessRevoked**: ngăn truy cập theo kênh được kiểm soát, chưa xóa file.
- **DeletionPending**: job đã nhận và chưa hoàn tất.
- **Held**: một phần hoặc toàn export có căn cứ giữ theo case/record scope.
- **PartiallyDeleted**: có bản đã xóa, có bản còn pending/không kiểm chứng.
- **DisposedWithinVerifiedScope**: những bản được xác định và nằm trong phạm vi kiểm soát đã xử lý và xác minh theo policy.
- **UnknownExternalCopies**: có thể còn bản phía ngoài quản trị, không được ghi thành 0 bản sao.

### 4.2. Không xóa metadata trước khi hoàn tất

Nếu xóa registry row sớm, service có thể mất record of copies, recipient, object versions và trạng thái evidence. Metadata hậu xóa vẫn cần tối thiểu hóa và retention riêng, nhưng **không nên tiêu hủy dấu vết cần điều phối ngay giữa job**.

### 4.3. State machine cần idempotency

Delete job có thể retry sau timeout. Yêu cầu xóa cùng object/version phải an toàn khi chạy lại và không biến lỗi mạng thành "đã xóa" khi API phản hồi chưa rõ.

## 5. Export inventory và data map

Để xóa, trước tiên phải biết **những export nào có thể tồn tại ở đâu**. Export inventory không phải chỉ là danh sách filenames.

### 5.1. Metadata tối thiểu

- exportRef và sourceAssetRef có thể liên kết.
- Source dataset/schema/version và query/report version.
- Người tạo, approved purpose, job/approvalRef.
- Record/field scope hoặc reference đến approved manifest.
- Classification level, compartments, obligation tags.
- Target storage, objectRef/version, region/tier.
- Người nhận hoặc recipient boundary, shareRef/linkRef.
- Thời điểm tạo, phát hành, tải, hết purpose/TTL.
- Retention rule/clock và legal hold refs.
- Encryption/key policy và method of deletion nếu cần.
- Copies có thể quản lý: caches, derivatives, replicas, temp, exported BI tables.
- Trạng thái xóa, actual outcome, verification evidence và limitation.

### 5.2. Không ghi raw phone/email vào filename hoặc metadata chung

Tệp như export-0901234567-customer.csv khiến logs, object listings và ticket có dữ liệu cá nhân. Dùng opaque exportRef, recordRef có scope và bảng mapping được bảo vệ.

### 5.3. Danh sách bản sao phải phân loại theo khả năng kiểm soát

| Nhóm | Ví dụ | Năng lực thường có |
|---|---|---|
| **Owned/managed** | Export blob và staging của ứng dụng | Có thể revoke/delete/verify trực tiếp |
| **Managed but separate** | Corporate cloud drive, endpoint quản lý, BI | Cần connector/đội owner và bằng chứng |
| **Recipient-controlled** | Partner SaaS, mailbox người nhận | Cần yêu cầu/xác nhận qua quy trình |
| **Unknown/unmanaged** | File đã tải về thiết bị cá nhân, bản forward | Khó xác minh; báo hạn chế, không hứa xóa |
| **Backup/immutable** | Snapshot hoặc backup rotation | Chính sách xử lý theo version/rotation/hold |

### 5.4. Chỉ số lượng export chưa đủ

Một export có thể chứa hàng triệu records; số file nhỏ không đồng nghĩa rủi ro nhỏ. Ngược lại hàng trăm export chỉ chứa aggregated metrics có profile khác. Registry cần metadata đủ cho impact và disposal scope mà không thu lại raw values.

## 6. Export lineage: mô hình đồ thị bản sao

Một luồng có thể như sau:

~~~mermaid
flowchart TD
    A["Source orders / governed fields"] --> B["Approved export job"]
    B --> C["Staging artifact"]
    C --> D["Primary export blob"]
    D --> E["Signed link / share grant"]
    D --> F["CDN/cache copy"]
    E --> G["Managed browser download"]
    G --> H["Local managed device"]
    H --> I["Corporate cloud drive"]
    I --> J["Email attachment"]
    J --> K["External recipient / partner"]
    I --> L["Spreadsheet derived report"]
    D --> M["Backup / replicas"]
    L --> N["BI snapshot / analytics"]
    B --> O["Job audit and manifest"]
~~~

### 6.1. Một cạnh là một hành động có ngữ cảnh

Ghi data source, destination, timestamp, actor/recipient, action, representation (raw/masked/aggregate), approval và retention boundary phù hợp. Không cần lưu từng thao tác xem màn hình nếu không phục vụ purpose, nhưng **phát hành/tạo bản sao** nên có dấu vết trong phạm vi có thể.

### 6.2. Lineage không thể đầy đủ tuyệt đối

Một người có thể sao chép bằng thiết bị ngoài hoặc gửi file ngoài kênh quản lý. Registry là **mô hình những bản được biết/quan sát và có thể kiểm chứng**, không phải tuyên bố mọi bản trên thế giới.

### 6.3. Bản tổng hợp vẫn cần review

Một derived report hoặc pseudonymous data không tự là Public. Có thể còn linkability, small-group inference hoặc identifiers ẩn trong metadata.

### 6.4. Xóa theo đồ thị có thứ tự

Khi có yêu cầu deletion, phải xác định các downstream copies đang quản lý, kiểm tra hold/retention từng nhánh, đánh dấu kết quả thực thi theo copyRef và không vô tình xóa nhánh chưa được phép.

## 7. Những nguyên tắc giảm rủi ro ngay từ lúc tạo export

**Delete export tốt nhất là hạn chế tạo ra các bản export không cần thiết.**

### 7.1. Field-level projection

Không dùng SELECT * hoặc serialize full entity cho báo cáo chỉ cần số lượng đơn. Đưa ra DTO/file schema allowlist theo actor, purpose, record scope và recipient.

### 7.2. Chọn representation đúng

- Nếu chỉ cần xác nhận số cuối phone: xuất masked, nếu policy cho phép.
- Nếu chỉ cần phân tích xu hướng: aggregated metrics sau inference review.
- Nếu không cần field: omit.
- Nếu cần raw cho nhiệm vụ hợp lệ: cấp action EXPORT_RAW riêng với scope và TTL.
- Nếu secret/credential không được phép xuất: deny, không chỉ mask bằng CSS.

### 7.3. Default expiry và access control

Một export nên có deadline/retention rule được phê duyệt từ khi tạo. Nếu policy chưa xác định, không tự tạo raw export vô thời hạn. Link được scoped và tồn tại tối thiểu theo workflow.

### 7.4. Không pre-generate full export cho mọi user

Một dashboard chỉ cần hiện 20 dòng không nên tự materialize toàn bộ raw CSV mỗi khi mở trang. Export cần hành động có quyền và purpose riêng.

### 7.5. Không coi CSV masked là anonymous

Dữ liệu có orderRef, last-four phone hoặc tổ hợp thời gian/vùng vẫn có thể liên kết; cần classification và retention cho output.

## 8. Phân loại export và nhãn sau chuyển đổi

Một export mang data label từ source hoặc do data owner đánh giá lại theo transformation và recipient.

### 8.1. C/I/A của export

| Chiều | Câu hỏi | Quyết định cần xem |
|---|---|---|
| Confidentiality | Nếu file lọt người không có quyền, ảnh hưởng gì? | Encryption, access, scope, deletion |
| Integrity | File có bị sửa hoặc thiếu dòng/cột không? | Checksums, manifest, version |
| Availability | Có bắt buộc giữ để đối soát hoặc điều tra không? | Retention/hold, recovery |
| Obligation | Có mục đích/đối tác/nghĩa vụ giới hạn giữ/chia sẻ? | Recipient, deadline, evidence |

### 8.2. Export có thể nhạy cảm hơn do tổng hợp

Một raw order view ít field có thể bị join thành dữ liệu định danh sâu. Một bảng tổng hợp theo nhóm nhỏ có thể làm lộ thông tin mà từng dòng không có direct identifier. Cần inference review trước khi đánh giá nhãn output.

### 8.3. Label bị mất khi đổi định dạng

Download CSV thường không giữ custom labels của DB; PDF/ZIP cũng có thể làm mất metadata. Export registry phải gắn classification vào **managed metadata/catalog** và policy enforcement, không trông đợi nội dung file tự mang nhãn an toàn.

### 8.4. Unknown label là tình trạng cần xử lý

Không tự gắn Public cho file không có label. Đánh giá nguồn, detector, data owner hoặc áp baseline bảo thủ theo policy.

## 9. Triggers kích hoạt Delete export

Một export có thể cần xóa theo nhiều tác nhân khác nhau:

| Trigger | Ví dụ | Điều cần xem |
|---|---|---|
| **TTL/retention expiry** | File tải tạm hết hạn | Policy time, hold |
| **Purpose completed** | Ticket/giao dịch/đối soát đóng | Có record family còn cần giữ? |
| **User request hợp lệ** | Yêu cầu xóa bản sao dữ liệu | Identity, scope, exceptions |
| **Access revoked** | Nhân viên đổi team, partner hết hợp đồng | Revoke link, review copies |
| **Correction** | File chứa địa chỉ/số liệu sai | Thu hồi phiên bản cũ, xử lý replacement |
| **Label raised** | Output nay được đánh giá Restricted | Thu hẹp quyền, tìm bản sao |
| **Policy change** | Cấm export raw trường mới | Revoke old artifacts, update process |
| **Incident** | Public link lộ | Contain nhanh, đánh giá exposure |
| **Project closure** | Workspace không còn purpose | Disposition theo loại tài sản |
| **Retention reconciliation** | Phát hiện artifacts không có owner | Review và disposition |
| **Provider/offboarding** | Vendor kết thúc nhiệm vụ | Confirm deletion/return theo thỏa thuận |

### 9.1. Trigger không thay decision

Một nhân viên nghỉ việc không tự cấp quyền cho hệ thống xóa chứng cứ đang hold. Một người dùng nhấn Delete cũng không thể xóa hồ sơ có nghĩa vụ giữ hợp lệ mà không theo quy trình.

### 9.2. Trigger event phải có nguồn tin cậy

Một request từ client có expiresAt hoặc reasonCode do user tự nhập không tạo căn cứ xóa. Backend phải tính từ policy, verified workflow và authority.

### 9.3. TTL có timezone và event semantics

Retention có thể tính từ ngày export phát hành, case đóng hay delivery completed. Phải xác định timestamp, timezone, calendar arithmetic, late updates và policy version; không tự lấy created_at cho mọi trường hợp.

## 10. Retention, legal hold và xung đột cần giải quyết

**Không nên xóa export trước khi xác minh nó có đang thuộc phạm vi giữ hợp lệ**, và không nên giữ vô hạn chỉ vì có khả năng xảy ra yêu cầu pháp lý sau này.

### 10.1. Record family và export có thể khác đồng hồ

Nguồn order evidence có thể còn thời hạn giữ, nhưng một raw CSV tải ra để xử lý ticket có thể hết hạn sớm hơn. Cần tách **retention của hồ sơ gốc** và **retention của file export**.

### 10.2. Legal hold có phạm vi

Một hold có thể áp cho một bộ chứng từ/đối tượng, không tự áp mọi file và mọi lần export cùng tenant. Cần caseRef, authority, scope, start, review/release và evidence; hold không tạo quyền đọc rộng.

### 10.3. Không tự động max(duration)

Khi nhiều nghĩa vụ hoặc yêu cầu xóa xung đột, có thể cần đánh giá cụ thể. Không dùng công thức chọn hạn dài nhất cho mọi trường hợp mà bỏ qua purpose limitation và phạm vi.

### 10.4. Deletion job khi gặp hold

Nếu copyRef có hold active: đánh dấu HELD, áp quyền hạn chế, không thực thi destructive delete trong phạm vi bị giữ; với các copy ngoài hold vẫn đánh giá/xử lý riêng nếu hợp lệ.

### 10.5. Release hold

Khi hold được gỡ, re-evaluate export TTL và các obligation còn lại. Một export đã hết purpose có thể cần disposition thay vì tự hồi Active.

## 11. Quyền và trách nhiệm trong xóa export

| Actor/role | Nhiệm vụ | Không tự được phép |
|---|---|---|
| Data owner | Phê duyệt purpose/retention/scope | Thao tác ngoài quy trình |
| Data steward | Catalog và lineage quality | Xem raw mọi export |
| Export service | Tạo file theo approved request | Export tất cả dữ liệu qua service account |
| Deletion service | Xử lý delete theo policy | Bỏ qua hold hoặc xóa asset ngoài scope |
| Security responder | Contain khi có incident | Giữ forensic bản sao vô thời hạn |
| Privacy/Legal reviewer | Đánh giá obligations/holds theo thẩm quyền | Cấp quyền read toàn doanh nghiệp mặc định |
| Storage administrator | Quản lý bucket/versions | Business permission đọc mọi payload |
| Partner custodian | Xử lý bản đã nhận theo nghĩa vụ | Tự sửa chính sách nguồn |
| Auditor | Xem evidence metadata phù hợp | Tải raw export để “kiểm tra” nếu không cần |

### 11.1. DELETE là action riêng

Một actor được xem hoặc tải file không tự được xóa nó thay data owner. Tách VIEW/EXPORT/SHARE/REVOKE/DELETE/OVERRIDE_HOLD và audit riêng.

### 11.2. Multi-tenant isolation

DELETE /exports/{ref} phải xác minh export thuộc tenant/scope được phép, không tin path ID hoặc tenantId do client khai. Không cho user tenant A xóa export của tenant B.

### 11.3. Không dùng admin bypass để tăng tốc

Một service được dùng quyền storage root để xóa bulk có thể gây sự cố trên nhiều tenants. Hạn chế phạm vi workload identities, tách execution plan và review cao hơn cho bulk/cross-tenant.

## 12. Export registry: schema minh họa

Một dữ liệu có thể có nhiều export artifacts và một export có nhiều copies.

~~~text
ExportJob
  exportRef
  sourceAssetRef
  sourceVersion / dataSnapshotRef
  actorRef / tenantRef / approvedPurposeRef
  fieldProfileRef / recordScopeRef
  classification / obligations / policyVersion
  createdAt / publishedAt / expiresAt
  state

ExportCopy
  copyRef / exportRef
  destinationType / controlledLocationRef
  objectVersionRef / ownerRef / recipientBoundary
  shareGrantRef / copyCreatedAt
  retentionRuleRef / holdRefs
  knownCopyState / lastVerifiedAt
  deletionOutcome / deletionEvidenceRef

ExportDeletionJob
  deletionRef / exportRef
  triggerType / requestCaseRef
  authorizedActorRef / approvedPolicyVersion
  idempotencyKey
  planState / executionState / completedAt
  limitations / evidenceRef
~~~

### 12.1. Không lưu raw dữ liệu trong registry

Một bảng registry chứa toàn customer phone hoặc JSON payload làm index sẽ trở thành bản sao mới. Dùng IDs opaque, metadata tối thiểu và controlled mapping nếu cần tìm theo subject.

### 12.2. Track trạng thái từng copy

Không ghi một boolean deleted=true cho export nếu blob đã xóa nhưng partner copy chưa xác nhận và backup vẫn đang xử lý theo lịch. Dùng copy-level outcomes và roll-up có nghĩa.

### 12.3. Field labels có thể đổi

Khi một trường nguồn được nâng nhãn, registry phải giúp tìm export cũ có field profile đó để đánh giá lại access/deletion, chứ không chỉ kiểm tra export mới.

## 13. Manifest và bằng chứng xuất phát

Manifest có thể mô tả file mà không giữ raw bytes:

~~~json
{
  "exportRef": "EXP-DEMO-2048",
  "sourceAssetRef": "orders",
  "tenantRef": "TENANT-OPAQUE",
  "purposeRef": "APPROVED_SUPPORT_RECONCILIATION",
  "fieldProfileRef": "MASKED_SUPPORT_V2",
  "schemaVersion": "export-orders-v3",
  "classification": "CONFIDENTIAL",
  "objectRef": "CONTROLLED-OPAQUE-OBJECT",
  "objectVersions": ["OPAQUE-VERSION-1"],
  "copyRefs": [
    "COPY-PRIMARY",
    "COPY-MANAGED-CLOUD"
  ],
  "createdAt": "2026-11-30T08:00:00Z",
  "retentionRuleRef": "APPROVED-EXPORT-TTL",
  "deletionState": "ACTIVE",
  "contentDigestRef": "APPROVED-DIGEST-EVIDENCE"
}
~~~

### 13.1. Manifest không tự chứng minh mọi copy đã biết

Nếu người dùng có thể download rồi forward ngoài hệ thống, registry chỉ ghi những hành động/copies mà hệ thống quan sát hoặc bên nhận xác nhận. Có thể dùng destination receipts và contractual obligations để tăng khả năng theo dõi, nhưng không cam kết tuyệt đối.

### 13.2. Checksum phục vụ tính toàn vẹn, không thay deletion verification

Checksum đúng xác minh file đúng bytes; nó không xác minh mọi bản sao đã xóa. Khi xóa cần API outcomes, version enumeration, registry state và policy evidence riêng.

### 13.3. Linkability của metadata

Ngay cả exportRef, tenantRef, purposeRef có thể nhạy cảm khi ghép với catalog. Phân quyền truy vấn registry và áp retention cho metadata sau xóa.

## 14. Kiến trúc Delete export tổng thể

~~~mermaid
flowchart TD
    A["Trigger: TTL, case, incident, consent/rights workflow"] --> B["Deletion request intake"]
    B --> C["Authenticate requester and verify purpose"]
    C --> D["Load export registry and current policy"]
    D --> E["Enumerate known copies and lineage"]
    E --> F["Evaluate retention, hold and recipient scope"]
    F --> G{"Decision per copy"}
    G -->|Held / legal constraint| H["Restrict and retain with review"]
    G -->|Delete eligible| I["Revoke links/grants, stop new downloads"]
    G -->|Unknown ownership| J["Review / contact custodian"]
    I --> K["Delete source blob versions and managed copies"]
    K --> L["Purge caches, derivatives, indexes where applicable"]
    L --> M["Verify actual outcomes and pending copies"]
    H --> M
    J --> M
    M --> N["Persist minimal evidence / limitation report"]
    N --> O{"All verified in-scope copies resolved?"}
    O -->|Yes| P["DISPOSED_WITHIN_VERIFIED_SCOPE"]
    O -->|No| Q["PARTIAL / PENDING_EXTERNAL / HELD"]
~~~

### 14.1. Ưu tiên giảm phơi nhiễm mới

Revoke link/download endpoint và ngăn export job mới chạy trong khi xử lý incident hoặc deletion trigger hợp lệ. Nhưng phải xem legal hold và purpose: một số hồ sơ cần tiếp tục được lưu trong kho hạn quyền.

### 14.2. Deletion job phải có plan và bằng chứng

Không thực thi một vòng lặp "delete mọi objectRef" không có policy. Với mỗi copy cần intended action, method, scope, status, error/retry và actual outcome.

### 14.3. Không xóa "bằng mọi giá" khi thiếu dữ kiện

Nếu không xác định được owner/copyRef hoặc hold state, phải review, không tự bỏ qua các bản sao hoặc tự xóa dữ liệu có nghĩa vụ giữ.

## 15. Source deletion và export deletion có liên quan nhưng độc lập

Tình huống nguồn là bảng orders, export là file CSV.

### 15.1. Khi chỉ xóa export

File CSV hết hạn nhưng đơn hàng còn cần cho reconciliation. Hệ thống xóa file và copies đủ điều kiện, giữ dữ liệu gốc theo retention riêng.

### 15.2. Khi xóa source

Một yêu cầu xóa bản ghi hợp lệ có thể yêu cầu rà tất cả bản copy của record đã được xuất. Export registry cần biết record scope/lineage để xác định những file chứa record, đồng thời xem các nghĩa vụ giữ độc lập.

### 15.3. Khi source correction

Số điện thoại sai đã được sửa. File cũ chứa giá trị sai cần thu hồi/thay thế trong kênh được quản lý, không chỉ sửa DB. Nếu file đã ra bên ngoài, cần quy trình thông báo/correction/deletion theo thẩm quyền và phạm vi.

### 15.4. Khi xuất lại file

Replacement export là asset mới với exportRef, profile, recipients và TTL mới. Không lấy việc tạo bản đúng làm bằng chứng bản sai đã bị xóa.

## 16. Object storage và versioning: xóa một tên chưa đủ

Object storage có thể hỗ trợ versioning, delete marker, lifecycle rules, replication, retention locks và legal holds; ngữ nghĩa khác nhau theo nền tảng.

### 16.1. Các đối tượng phải xác định

- Current object version.
- Non-current/previous versions.
- Delete markers.
- Multipart upload parts hoặc staging artifacts.
- Replicated object versions.
- Derived thumbnails/previews.
- Storage inventory/cached metadata.
- Archive/cold restore temporary objects.
- Retention/object lock/legal hold state.

### 16.2. Delete marker không mặc nhiên xóa version bytes

Trong kho có versioning, gọi DELETE theo key có thể chỉ tạo delete marker; previous versions vẫn tồn tại và có thể được restore bằng quyền thích hợp. Cần **version-aware deletion plan** và chứng cứ thực của API.

### 16.3. Replication không chắc đồng bộ trạng thái xóa như kỳ vọng

Cross-region/tenant replication có thể có semantics riêng về deletion, object lock và retention. Test trên topology thật trước khi tuyên bố xóa được ở mọi vùng.

### 16.4. WORM và legal hold

Nếu version đang bị khóa hợp lệ, không cố bypass. Mark HELD/RETENTION_BLOCKED, thu hẹp access, ghi owner/schedule và xử lý khi có thẩm quyền; không coi khả năng không xóa là lỗi kỹ thuật đơn giản.

### 16.5. Không nên tạo export raw trong immutable store mặc định

Vì export thường có TTL ngắn hơn hồ sơ nguồn, đẩy mọi file tạm vào WORM nhiều năm có thể làm lifecycle xung đột. Tách các bản cần làm chứng cứ khỏi bản tải tạm và thiết kế record family phù hợp.

## 17. Download, browser cache, CDN và signed links

Khi người dùng tải export qua trình duyệt, hệ thống thường quản lý **server object** và **quyền tải tiếp**, nhưng không chắc kiểm soát được bản đã lưu trên thiết bị.

### 17.1. Tải và thu hồi là hai sự kiện khác nhau

- **Chưa tải:** thu hồi link trước khi người nhận download có thể chặn việc phát bản sao qua đường đó.
- **Đang tải:** revoke sau khi response bắt đầu không tự thu hồi bytes đã truyền.
- **Đã tải:** xóa server blob không xóa file trong Downloads của người nhận.
- **Đã copy:** một nhánh lineage mới cần xử lý/xác nhận riêng.

### 17.2. Nhiều tầng cache

| Tầng | Dữ liệu có thể tồn tại | Kiểm soát |
|---|---|---|
| Application | Byte array, file temporary | TTL, cleanup |
| Proxy/CDN | Cached HTTP response | Header, purge và verification |
| Browser | HTTP cache, download, history | Chính sách cache; không hứa xóa bản local |
| Service worker | Offline Cache API | Không cache raw trái purpose, clear có kiểm chứng |
| Endpoint | Downloads, sync folder, clipboard | Managed cleanup nếu khả thi |
| Preview | Thumbnail, extracted text | Lifecycle và quyền riêng |

### 17.3. HTTP headers không thay disposition

Cache-Control: no-store có thể giúp tránh lưu response, nhưng không bảo đảm ngăn mọi browser extension, recording hay bản người nhận tự lưu. Khi cần xóa, kiểm tra cache/derivative thực.

### 17.4. Signed URL là bearer capability

Một link có token có thể được chuyển tiếp khi còn hạn. TTL ngắn, resource scope và quyền phát hành giúp giảm phơi nhiễm; trong sự cố có thể cần revoke tại điểm phục vụ. Không ghi bearer URL nguyên dạng vào logs hoặc audit.

## 18. Email attachment, mailboxes và ticket systems

Một export gửi qua email có thể được lưu trong Sent, Inbox, mail archive, forward, local download, ticket attachments và hệ thống bảo mật.

### 18.1. Những trường hợp cần phân biệt

- Mailbox thuộc tổ chức quản lý: có thể dùng workflow/admin tools được phê duyệt.
- Email gửi ngoài tổ chức: cần recipient follow-up, không thể cưỡng chế xóa mọi bản.
- Forward đã xảy ra: phạm vi có thể không còn quan sát đủ.
- Mail compliance archive: có retention/hold độc lập.
- Ticket copy: preview và attachments có thể tiếp tục tồn tại.

### 18.2. Thu hồi email không phải remote delete toàn cục

Một chức năng recall có thể có điều kiện và giới hạn. Không coi request recall thành bằng chứng đã xóa khỏi mọi recipient, thiết bị hay backups.

### 18.3. Giảm tạo attachments

Khi phù hợp, dùng managed link theo exact recipient/TTL thay vì attach raw CSV. Tuy nhiên, người nhận vẫn có thể download và tạo bản sao; chia sẻ có giới hạn không thay toàn bộ deletion workflow.

### 18.4. Chứng cứ của recipient

Lưu scoped request, caseRef, timestamp, người xác nhận, phạm vi họ xác nhận và những ngoại lệ. **Recipient-reported deletion** là một mức bằng chứng, không tự đồng nghĩa kiểm chứng kỹ thuật tất cả bản sao.

## 19. Cloud drive, collaboration và file versions

Một file trong cloud drive có thể có current version, old versions, recycle bin, link grants, sync clients, preview/OCR và retention policy.

### 19.1. Checklist loại bản

- Chính xác file ID và versions trong scope.
- Shared link, direct grant, inherited group permissions.
- Local synced copies trên thiết bị quản lý.
- Preview/index/thumbnail.
- Recycle bin và cách restore.
- Replicas và provider retention.
- Copies tạo bởi chat hoặc collaboration tool.

### 19.2. Xóa vào Trash chưa là xóa vật lý

Ghi kết quả thực, ví dụ MOVED_TO_TRASH, VERSION_DELETED, RETENTION_BLOCKED hoặc PENDING_SYNC. Một UI không còn hiển thị file không chứng minh bản bytes đã được disposed.

### 19.3. Sync có thể chậm hoặc không bao phủ

Cloud service có thể đồng bộ xóa vào managed devices, nhưng laptop offline hoặc bản copy ngoài thư mục sync có thể còn. Kết hợp endpoint controls và xác nhận khi có khả năng.

### 19.4. Hiệu lực quyền trước khi xóa

Nếu file đang public/anyone-with-link, ưu tiên containment bằng thu hẹp share grants theo thẩm quyền, rồi đánh giá xóa và bản sao. Việc ngăn tải mới không thu hồi file đã tải.

## 20. BI, spreadsheet và materialized exports

Một export có thể là workbook, cached extract, query snapshot hoặc materialized data mart thay vì một file duy nhất.

| Đối tượng | Bản có thể còn |
|---|---|
| Scheduled report | Email, file trên drive |
| Workbook | Hidden worksheets, pivot caches, formulas |
| BI extract | Workspace cache, local cache |
| Materialized view | Warehouse table/storage |
| CSV imported | Bảng mới ở staging/test |
| Notebook | Dataframe, output cells, artifacts |
| PDF preview | Thumbnail, index |
| Dashboard link | Access grants, cached results |

### 20.1. Dữ liệu nguồn thay đổi không tự sửa file cũ

Một khách sửa phone trong database không cập nhật CSV đã gửi. Khi correction/deletion trigger áp dụng, cần tìm export và downstream copies có chứa dữ liệu cũ, xử lý theo căn cứ.

### 20.2. Hidden sheet có thể chứa raw

UI cho thấy cột masked không chứng minh workbook/CSV chỉ chứa masked. Khi tạo, replacement hoặc xóa, inspect cấu trúc file và cache theo phạm vi.

### 20.3. Output tổng hợp vẫn cần classification

Một report theo nhóm nhỏ có thể tiết lộ dữ liệu qua liên kết. Không tự coi anonymous chỉ vì bỏ phone/email.

## 21. Partner, vendor và recipient-controlled copies

Khi export sang bên ngoài, deletion thường là **yêu cầu có phạm vi và xác nhận theo thỏa thuận**, không phải lệnh kỹ thuật bảo đảm xóa mọi nơi.

### 21.1. Thông tin cần quản trị khi chia sẻ

- Identity của pháp nhân/workload nhận.
- Exact asset, fields, records và purpose được phép.
- Kênh, ngày gửi và retention/deletion obligations.
- Downstream subprocessors/recipients nếu có.
- Có thể kiểm tra xóa kỹ thuật hay chỉ nhận statement.
- Cơ chế xử lý hold/retention exception của recipient.
- Escalation khi không phản hồi.

### 21.2. Yêu cầu có scope

~~~json
{
  "requestRef": "PARTNER-DELETE-DEMO-2048",
  "exportRefs": ["EXP-DEMO-2048"],
  "recipientRef": "APPROVED-PARTNER-OPAQUE",
  "reason": "APPROVED_PURPOSE_COMPLETED",
  "scope": "APPROVED_EXPORT_ARTIFACTS_AND_DERIVATIVES",
  "responseCaseRef": "CONTROLLED-CASE-OPAQUE"
}
~~~

### 21.3. Trạng thái xác nhận

Phân biệt REQUESTED, ACKNOWLEDGED, RECIPIENT_REPORTED_DELETED, TECHNICALLY_VERIFIED_IF_SUPPORTED, RETENTION_EXCEPTION, NO_RESPONSE và UNKNOWN_DOWNSTREAM. Không map mọi trường hợp thành true/false đơn giản.

### 21.4. Nghĩa vụ giữ riêng

Recipient có thể có nghĩa vụ lưu hồ sơ độc lập. Nếu có xung đột, cần owner/Legal/Privacy review theo phạm vi thực; không tự phá hủy chứng cứ hợp lệ.

## 22. AI, RAG, data science và training exports

Các tệp đã gửi sang provider, notebook, vector store hoặc evaluation datasets là các bản export hoặc dẫn xuất cần kiểm kê.

### 22.1. Bề mặt phổ biến

- Uploaded files và prompt/context snapshots.
- Tool results hoặc retrieved document chunks.
- Provider logs, traces, data processing stores.
- Embeddings/vector index và doc references.
- Notebooks/Parquet/pickle, model evaluation data.
- Training checkpoints hoặc derived artifacts khi áp dụng.

### 22.2. Delete uploaded file không đồng nghĩa delete mọi derivatives

Provider APIs và terms có thể quy định các lớp dữ liệu/retention khác nhau. Cần kiểm chứng cụ thể file, logs, indexes, evaluation/training artifacts và downstream recipients; không tự tuyên bố xóa khỏi model khi chỉ xóa dataset file.

### 22.3. Minimize trước gửi

ACL phải được thực thi trước RAG retrieval và model call. Chỉ gửi approved fields và purpose cần; scrub logs/exports trong vùng tin cậy theo policy để giảm những nơi sau đó phải xóa.

### 22.4. Embeddings không tự Public

Vector và ID tham chiếu có thể mang tín hiệu liên kết. Khi xóa source theo policy, xem cả vector index, metadata, caches và khả năng restore từ snapshot.

## 23. Backups, immutable archives và crypto-erasure

### 23.1. Backup không được bỏ qua khỏi data map

Một CSV tải tạm có thể đã được backup cùng server hoặc user home. Khi tạo export, tránh lưu raw artifact vào backup lâu dài nếu không cần; khi đã tồn tại, xác định rotation/restore controls.

### 23.2. Immutable snapshots không tự xóa theo record

Nếu snapshot không hỗ trợ xóa một file an toàn, có thể cần hạn chế access, quản trị retention/rotation và tái áp deletion registry khi restore theo policy hợp lệ. Không khẳng định physical deletion tức thì khi chưa có bằng chứng.

### 23.3. Legal hold/object lock

Version đang chịu hold cần status HELD với caseRef, owner/review date; không cố bypass trái thẩm quyền. Khi hold được release, reevaluate expiry và các nghĩa vụ khác.

### 23.4. Crypto-erasure có điều kiện

Hủy khóa có thể khiến ciphertext không thể giải mã khi mọi bản sao đều dùng khóa bị hủy và không còn plaintext/escrow/backup keys. Nếu shared key bảo vệ nhiều tài sản, hủy bừa key để xóa một export có thể gây mất dữ liệu hợp lệ.

### 23.5. Restore phải áp tombstones

Một backup cũ có thể chứa file mà hệ thống hiện hành đã dispose. Khi phục hồi, revalidate deletion registry, labels, permission và retention trước khi publish; không tự mở lại quyền download.

## 24. Field-level deletion trong một export nhiều mục đích

Một export có thể chứa nhiều record families/fields có retention khác nhau, làm khó xóa theo scope.

### 24.1. Tách record family khi tạo

Ví dụ:
- Chứng từ hoàn tất đơn: giữ theo approved schedule.
- Contact export cho support: TTL theo ticket.
- Incident evidence: case/hold riêng.
- Debug bundle: không giữ raw nếu không cần.
- Aggregated report: output risk review.

Không trộn chúng vào một file ZIP rồi lấy thời hạn dài nhất cho mọi trường.

### 24.2. Thay export một phần

Nếu một field/record trong file phải xóa nhưng phần khác có căn cứ giữ, có thể tạo **replacement export** đã giảm dữ liệu rồi revoke/xử lý bản cũ, cập nhật recipients và lineage. Khi file cần giữ nguyên làm chứng cứ, phải dùng correction/addendum và quy trình records management đúng thẩm quyền.

### 24.3. Không tự mask và gọi đã xóa

Thay điện thoại bằng dấu sao trong file mới không xóa original export, version history hoặc bản đã tải. Cần thực hiện disposition cho những bản có scope.

## 25. YAML policy-as-code minh họa Delete export

Mẫu YAML sau **không phải cú pháp của cloud provider hay file INFO của bài**, chỉ mô tả những điều kiện cần triển khai và kiểm thử.

~~~yaml
policy_id: DELETE-EXPORT-LIFECYCLE-EXAMPLE
version: 1
state: illustrative_not_approved
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION

governance:
  accountable_owner_role: source_data_owner
  operator_role: export_lifecycle_service
  security_review: for_high_risk_incidents
  privacy_legal_review: when_applicable
  independent_review:
    - hold_override
    - cross_tenant_bulk_delete
    - retention_schedule_change

export_generation:
  source_record_and_field_authorization: required
  separate_export_permission: required
  approved_purpose_and_recipient: required
  minimize_projection: true
  forbidden_raw_credential_fields: true
  schema_allowlist: required
  register_each_managed_export: true
  object_names_no_personal_data: true
  link_lifetime: approved_short_duration

known_copy_categories:
  - primary_object_and_versions
  - staging_and_retry_files
  - replica_regions
  - managed_cloud_shares
  - managed_downloads_when_observable
  - cache_preview_and_search_indexes
  - report_bi_and_email_attachments
  - partner_or_model_provider_copies
  - relevant_backup_and_archive_states

retention:
  source_and_export_schedules_separate: true
  export_clock: approved_by_record_family_and_purpose
  unresolved_schedule: HOLD_FOR_OWNER_REVIEW
  approved_hold_scope_required: true
  release_hold_reevaluates_expiration: true

delete_trigger:
  authenticate_and_authorize: true
  enumerate_copies_and_classification: true
  revoke_new_access_where_authorized: true
  recheck_hold_before_destructive_action: true
  execute_idempotently_per_copy: true
  verify_actual_provider_outcome: true
  unresolved_external: PENDING_OR_UNKNOWN
  never_mark_deleted_before_verification: true

storage:
  version_aware_disposition: true
  replication_state_checked: true
  staging_cleanup: true
  cache_and_index_cleanup: when_applicable
  no_raw_payload_or_url_tokens_in_logs: true

recipient_followup:
  track_scoped_request_and_response: true
  distinguish_reported_and_verified: true
  escalate_no_response: by_approved_process

restore:
  deletion_tombstones_before_publish: true
  reapply_current_classification_and_acl: true
  prevent_disposed_exports_from_reappearing: true

result_states:
  - DISPOSED_WITHIN_VERIFIED_SCOPE
  - PARTIALLY_DELETED
  - HELD
  - PENDING_EXTERNAL_CONFIRMATION
  - UNKNOWN_UNMANAGED_COPIES
  - RETRY_REQUIRED
  - FAILED

evidence:
  fields:
    - deletion_ref
    - export_ref
    - copy_ref
    - policy_version
    - actual_outcome
    - verified_at
    - controlled_evidence_ref
    - outstanding_limitations
  default_full_payload: prohibited
  retention_policy: approved_audit_evidence_schedule
  access: restricted_authorized_reviewers

review_triggers:
  - new_export_field_or_format
  - new_recipient_or_provider
  - new_cache_or_replication_location
  - classification_or_obligation_change
  - retention_or_hold_change
  - untracked_copy_incident
~~~

### 25.1. YAML khai báo không tự xóa

Cần thực thi qua IAM, policy service, provider APIs, durable jobs, per-copy outcomes và tests. Một flag delete=true không thay bằng chứng.

### 25.2. Pending metadata không được kéo dài vô hạn

Nếu thiếu retention rule, cần có owner và deadline review phù hợp; không mặc định giữ file mãi chỉ vì policy resolver gặp lỗi.

## 26. SQL: các bảng registry minh họa

Cấu trúc dưới đây không phải migration production hoàn chỉnh; cần thêm constraints, indexes, type/timestamps, tenant isolation, transaction design và audit theo môi trường.

~~~sql
CREATE TABLE export_jobs (
    export_ref          VARCHAR(120) PRIMARY KEY,
    tenant_ref          VARCHAR(120) NOT NULL,
    source_asset_ref    VARCHAR(200) NOT NULL,
    purpose_ref         VARCHAR(200) NOT NULL,
    field_profile_ref   VARCHAR(200) NOT NULL,
    classification      VARCHAR(80) NOT NULL,
    retention_rule_ref  VARCHAR(200) NOT NULL,
    policy_version      VARCHAR(80) NOT NULL,
    created_at          TIMESTAMP NOT NULL,
    expires_at          TIMESTAMP,
    state               VARCHAR(60) NOT NULL
);

CREATE TABLE export_copies (
    copy_ref             VARCHAR(120) PRIMARY KEY,
    export_ref           VARCHAR(120) NOT NULL,
    destination_category VARCHAR(80) NOT NULL,
    controlled_object_ref VARCHAR(240),
    object_version_ref   VARCHAR(200),
    recipient_ref        VARCHAR(160),
    hold_state           VARCHAR(40) NOT NULL,
    deletion_state       VARCHAR(60) NOT NULL,
    last_verified_at     TIMESTAMP,
    evidence_ref         VARCHAR(200),
    FOREIGN KEY (export_ref) REFERENCES export_jobs(export_ref)
);

CREATE TABLE export_deletion_jobs (
    deletion_ref        VARCHAR(120) PRIMARY KEY,
    export_ref          VARCHAR(120) NOT NULL,
    requested_by_ref    VARCHAR(120) NOT NULL,
    trigger_category    VARCHAR(80) NOT NULL,
    policy_version      VARCHAR(80) NOT NULL,
    state               VARCHAR(60) NOT NULL,
    requested_at        TIMESTAMP NOT NULL,
    completed_at        TIMESTAMP,
    FOREIGN KEY (export_ref) REFERENCES export_jobs(export_ref)
);
~~~

### 26.1. Không lưu export payload trong registry

Bảng chỉ cần refs và metadata. RecipientRef/tenantRef có thể liên kết tới cá nhân, vẫn cần hạn quyền và retention.

### 26.2. Trạng thái copy khác export state

Một export có thể có primary blob đã xóa nhưng partner vẫn PENDING; không map thành export.deleted=true.

## 27. SQL: chọn các export hết hạn để lập kế hoạch

~~~sql
SELECT
    e.export_ref,
    e.tenant_ref,
    e.source_asset_ref,
    e.policy_version,
    e.expires_at
FROM export_jobs e
WHERE e.tenant_ref = :verified_tenant_ref
  AND e.state IN ('READY', 'SHARED', 'EXPIRED')
  AND e.expires_at IS NOT NULL
  AND e.expires_at <= :trusted_now
  AND NOT EXISTS (
      SELECT 1 FROM export_copies c
      WHERE c.export_ref = e.export_ref
        AND c.hold_state IN ('ACTIVE_HOLD', 'HOLD_UNKNOWN')
  )
ORDER BY e.expires_at, e.export_ref;
~~~

### 27.1. Query chỉ sinh ứng viên

Nó dùng cách bảo thủ bỏ qua export có copy bị hold. Một hệ thống có thể xóa **những copy ngoài hold** bằng plan theo copy nếu policy cho phép. Không dùng một câu SELECT thay toàn bộ quyền xóa.

### 27.2. Không tự tính TTL từ created_at cho mọi hồ sơ

Retention có thể bắt đầu khi ticket đóng, case kết thúc hay report bị revoke. expiresAt phải được tính từ trigger và schedule được duyệt.

### 27.3. Revalidation bắt buộc trước delete

Hold, version, recipient hoặc ACL có thể đổi giữa SELECT và hành động phá hủy. Dùng locking/optimistic concurrency và policy check hiện hành.

## 28. SQL: ghi outcome chính xác

~~~sql
UPDATE export_copies
SET deletion_state = 'DELETE_VERIFIED',
    last_verified_at = :verified_at,
    evidence_ref = :controlled_evidence_ref
WHERE copy_ref = :copy_ref
  AND export_ref = :export_ref
  AND deletion_state = 'DELETE_PENDING'
  AND hold_state = 'NO_ACTIVE_HOLD';
~~~

Cần kiểm tra row-count và chỉ update sau khi đã có **kết quả provider được xác minh**; SQL transaction không bao phủ object storage hoặc cloud provider APIs.

### 28.1. Không coi 404 là bằng chứng duy nhất

404 có thể do thiếu quyền, region sai, version marker hoặc object ID không hợp lệ. Verification phải biết semantics provider và exact copy/version.

### 28.2. Mức xác nhận của đối tác

RECIPIENT_REPORTED_DELETED có thể hợp lệ để đóng bước hợp đồng theo policy, nhưng khác TECHNICALLY_VERIFIED. Báo cáo cần tách hai mức.

## 29. Java/Spring Boot: data contracts của deletion service

~~~java
import java.time.Instant;
import java.util.List;

public record VerifiedDeletionActor(
    String principalRef, String tenantRef, String purposeRef
) {}

public record DeleteExportRequest(
    String exportRef, String requestCaseRef, String triggerCategory
) {}

public record ExportCopyDescriptor(
    String copyRef, String destinationCategory,
    String controlledLocationRef, String objectVersionRef,
    String retentionRuleRef, String holdState
) {}

public enum CopyDispositionStatus {
    DELETE_VERIFIED,
    HELD,
    PENDING_EXTERNAL_CONFIRMATION,
    UNKNOWN_UNMANAGED,
    RETRY_REQUIRED,
    FAILED
}

public record CopyDispositionResult(
    String copyRef,
    CopyDispositionStatus status,
    String evidenceRef
) {}

public record DeleteExportReport(
    String deletionRef, String exportRef,
    List<CopyDispositionResult> outcomes,
    String overallStatus, Instant evaluatedAt
) {}
~~~

### 29.1. Caller không được quyết định quyền bằng reasonCode

RequestCaseRef và triggerCategory phải được xác minh trên server với workflow có thẩm quyền. TenantRef lấy từ verified identity, không tin input do caller tự chọn.

### 29.2. Metadata vẫn là dữ liệu có kiểm soát

ControlledLocationRef có thể trỏ tới file nhạy cảm hoặc URL bearer; không in nguyên object vào logs. Audit chỉ ghi opaque refs và state.

## 30. Java/Spring Boot: orchestration minh họa

Service sau chỉ trình bày **hợp đồng giữa authorization, registry, copy policy, adapter và audit**. Nó không phải implementation production đầy đủ.

~~~java
import java.time.Instant;
import java.util.ArrayList;
import java.util.List;
import org.springframework.stereotype.Service;

@Service
public final class ExportDeletionService {
    private final ExportDeleteAuthorizer auth;
    private final ExportDeletionPolicy policy;
    private final ExportCopyRegistry registry;
    private final ControlledCopyRemover remover;
    private final SafeDeletionAudit audit;

    public ExportDeletionService(
        ExportDeleteAuthorizer auth,
        ExportDeletionPolicy policy,
        ExportCopyRegistry registry,
        ControlledCopyRemover remover,
        SafeDeletionAudit audit
    ) {
        this.auth = auth;
        this.policy = policy;
        this.registry = registry;
        this.remover = remover;
        this.audit = audit;
    }

    public DeleteExportReport delete(
        VerifiedDeletionActor actor,
        DeleteExportRequest request
    ) {
        if (!auth.mayDelete(actor, request)) {
            throw new SecurityException("EXPORT_DELETE_DENIED");
        }

        ManagedExportRecord export = registry.findWithinTenant(
            actor.tenantRef(), request.exportRef()
        );

        if (export == null) {
            throw new SecurityException("NOT_FOUND_OR_DENIED");
        }

        String deletionRef = registry.startOrResumeJob(
            actor, export, request
        );

        registry.markRevocationPending(export, deletionRef);

        List<CopyDispositionResult> outcomes = new ArrayList<>();

        for (ExportCopyDescriptor copy : registry.knownCopies(export)) {
            CopyDeleteDecision decision = policy.evaluateCurrent(
                actor, export, copy, request
            );

            if (decision.isHeld() || decision.isUnknown()) {
                outcomes.add(new CopyDispositionResult(
                    copy.copyRef(),
                    CopyDispositionStatus.HELD,
                    decision.controlledEvidenceRef()
                ));
                continue;
            }

            if (!decision.mayDelete()) {
                outcomes.add(new CopyDispositionResult(
                    copy.copyRef(),
                    CopyDispositionStatus.FAILED,
                    decision.controlledEvidenceRef()
                ));
                continue;
            }

            CopyDispositionResult actual = remover.deleteAndVerify(
                export, copy, decision, deletionRef
            );
            registry.recordOutcome(deletionRef, actual);
            outcomes.add(actual);
        }

        String aggregate = registry.aggregateConservatively(
            deletionRef, outcomes
        );
        audit.recordMetadataOnly(deletionRef, export.exportRef(), aggregate);

        return new DeleteExportReport(
            deletionRef, export.exportRef(),
            outcomes, aggregate, Instant.now()
        );
    }
}

interface ExportDeleteAuthorizer {
    boolean mayDelete(VerifiedDeletionActor a, DeleteExportRequest r);
}

interface ExportDeletionPolicy {
    CopyDeleteDecision evaluateCurrent(
        VerifiedDeletionActor a, ManagedExportRecord e,
        ExportCopyDescriptor c, DeleteExportRequest r
    );
}

interface ExportCopyRegistry {
    ManagedExportRecord findWithinTenant(String tenantRef, String exportRef);
    String startOrResumeJob(
        VerifiedDeletionActor a, ManagedExportRecord e,
        DeleteExportRequest r
    );
    void markRevocationPending(ManagedExportRecord e, String deletionRef);
    List<ExportCopyDescriptor> knownCopies(ManagedExportRecord e);
    void recordOutcome(String deletionRef, CopyDispositionResult result);
    String aggregateConservatively(
        String deletionRef, List<CopyDispositionResult> results
    );
}

interface ControlledCopyRemover {
    CopyDispositionResult deleteAndVerify(
        ManagedExportRecord e, ExportCopyDescriptor c,
        CopyDeleteDecision d, String deletionRef
    );
}

interface SafeDeletionAudit {
    void recordMetadataOnly(
        String deletionRef, String exportRef, String overallStatus
    );
}

interface ManagedExportRecord {
    String exportRef();
}

interface CopyDeleteDecision {
    boolean isHeld();
    boolean isUnknown();
    boolean mayDelete();
    String controlledEvidenceRef();
}
~~~

### 30.1. Các giới hạn của ví dụ

- markRevocationPending mới ghi trạng thái, **không phải revoke grant tại provider**.
- HOLD và UNKNOWN được gộp an toàn trong ví dụ; production nên tách UNKNOWN_NEEDS_REVIEW.
- Không có saga/transaction, rate limit, retries, CSRF và fine-grained audit đầy đủ.
- Không mô tả việc delete trên từng provider hoặc cách xác minh version/replicas.
- Một method tên deleteAndVerify không tự bảo đảm đã verified nếu implementation chỉ gửi API request.

### 30.2. Crash consistency

Nếu object bị xóa nhưng process crash trước khi ghi state, retry phải kiểm tra provider và reconcile đúng version/operationRef; không báo thất bại vĩnh viễn vì object không còn tồn tại.

### 30.3. Không log payload

Deletion không cần đưa toàn bộ raw CSV vào exception, audit hoặc metrics. Nếu verification phải đọc bytes, giới hạn nơi xử lý, người đọc và thời hạn.

## 31. Pseudocode: xóa từng bản sao rồi roll-up

~~~text
function deleteExport(actor, exportRef, triggerRef):
    principal = authenticate(actor)
    export = registry.loadWithinTenant(
        principal.verifiedTenant, exportRef
    )

    if export.unavailableOrUnauthorized():
        return DENY_OR_NOT_FOUND

    trigger = workflow.resolveApprovedDeletionTrigger(
        principal, export, triggerRef
    )
    if not trigger.authorized():
        return DENY

    job = registry.startOrResumeIdempotently(
        exportRef, trigger.ref, currentPolicy.version
    )

    grants.revokeNewDownloadsAndSharesWhereAuthorized(export)
    graph = lineage.enumerateKnownCopies(export)

    if graph.coverageUnknown():
        job.addLimitation("UNOBSERVED_DOWNSTREAM")

    for copy in graph.copies:
        state = policy.revalidateCurrentCopy(
            copy, trigger, legalHoldRegistry
        )

        if state.hasApprovedHold():
            job.record(copy, "HELD", state.holdRef)
            continue

        if state.requiresRecipientAction():
            job.record(copy, recipientWorkflow.requestDeletion(copy))
            continue

        if not state.isManaged():
            job.record(copy, "UNKNOWN_UNMANAGED")
            continue

        if not state.authorizedToDelete():
            job.record(copy, "REVIEW_REQUIRED")
            continue

        outcome = adapter.deleteVersionAwareAndVerify(copy)
        job.record(copy, outcome.actualState)

    job.aggregateBasedOnEvidence()
    audit.persistMetadataOnly(job)

    if job.hasPendingOrUnknownCopies():
        return PARTIALLY_DELETED_WITH_LIMITATIONS

    return DISPOSED_WITHIN_VERIFIED_SCOPE
~~~

### 31.1. Không có giao dịch xuyên mọi nơi

Email, object store, browser và vendor là nhiều hệ thống độc lập. Cần durable job, per-copy state, audit và reconciliation, không thể coi xóa atomic.

### 31.2. UNKNOWN là kết quả cần hiển thị

Đừng bỏ copy không kiểm chứng khỏi report. Ghi owner, limitation và next action, không khẳng định đã xóa tất cả.

## 32. Concurrency, TOCTOU và idempotency

### 32.1. Hold được tạo sau khi lập plan

Recheck immediately before destructive action, dùng optimistic locking/transactions phù hợp. Không xóa object đã chuyển sang hold hợp lệ chỉ vì ban đầu hold=false.

### 32.2. Download đang diễn ra

Một response có thể đã gửi bytes trước khi revoke. Không suy server chặn xong nghĩa là người dùng chưa nhận được file; đối chiếu access logs/connection events trong phạm vi quan sát được.

### 32.3. Object version đổi

Delete theo exact version/expected metadata, không xóa nhầm replacement mới hoặc object cùng key nhưng version khác.

### 32.4. Hai jobs đồng thời

TTL cleanup và privacy deletion request có thể cùng yêu cầu xóa. Dùng idempotency key/job lock và reconciliation, tránh duplicate outcomes hoặc "job A tưởng job B đã xử lý".

### 32.5. Retry không khôi phục raw export

Nếu đã xóa một copy thành công rồi retry thất bại ở copy khác, không rollback bằng cách tái tạo export nhạy cảm. Tiếp tục disposition của những bản còn lại với partial-state evidence.

## 33. Bằng chứng xóa và mức độ xác minh

Đánh dấu **DELETED** ngay khi delete API nhận request là sai. Trạng thái phải phản ánh **bước thực sự đã xảy ra**, đúng copy/version/recipient và giới hạn quan sát được.

| Mức chứng cứ | Điều đã biết | Điều chưa thể khẳng định |
|---|---|---|
| REQUEST_ACCEPTED | Dịch vụ nhận yêu cầu | Xóa đã hoàn tất |
| PROVIDER_COMPLETED | Provider báo operation hoàn tất | Mọi replica/version/copy đều hết |
| VERSION_VERIFIED | Exact object version được xác minh theo semantics provider | Các bản ngoài version/scope đó |
| CACHE_INDEX_VERIFIED | Entry/preview trong hệ thống quản lý đã xử lý | Browser và local copies ngoài kiểm soát |
| ENDPOINT_REPORTED | Agent trên thiết bị quản lý báo kết quả | Thiết bị ngoài quản lý |
| RECIPIENT_REPORTED | Đối tác tuyên bố đã xóa theo scope | Chứng minh kỹ thuật toàn bộ bên nhận |
| PENDING_EXTERNAL | Đang đợi xác nhận | Kết quả cuối |
| UNKNOWN_UNMANAGED | Ngoài khả năng kiểm chứng | Không thể khẳng định xóa |

### 33.1. Evidence tối thiểu

Ghi deletionRef, exportRef, copyRef, policy/version, operatorRef, action, actual outcome, verification time và evidenceRef. Không lưu full CSV, phone, secret hoặc signed URL để "chứng minh đã xóa".

### 33.2. Không nhầm access denial với deletion

Một actor nhận 404 vì không có quyền có thể khiến object vẫn còn. Verification cần đủ quyền và cách phân biệt object missing, wrong region, access denied và delete marker.

### 33.3. Evidence cũng cần retention

Metadata sau xóa có thể được giữ theo lịch audit đã phê duyệt, nhưng không mặc định vô hạn. Không tiếp tục giữ raw export để kiểm toán nếu có thể dùng proof tối thiểu.

## 34. Tiếp nhận deletion request và quyền của chủ thể dữ liệu

Một yêu cầu đến từ TTL, workflow closure, incident, data owner hoặc người có quyền yêu cầu xử lý dữ liệu. Cần **xác minh đúng authority, identity, scope và obligations**, không tự hành động dựa trên một nút ở client.

### 34.1. Workflow

1. Xác minh requester và trigger hợp lệ.
2. Xác định source data/record category, trường/phiên bản liên quan.
3. Tra export registry và lineage trong quyền được cấp.
4. Xác định những copies có thể quản trị và bên nhận bên ngoài.
5. Đánh giá retention, legal hold, active disputes và các ngoại lệ.
6. Tạo plan theo copy, có owner, policy version và limitations.
7. Thu hồi truy cập mới khi được phép và cần containment.
8. Xử lý managed copies bằng adapter và kiểm chứng.
9. Gửi yêu cầu/xác nhận đến recipients ngoài phạm vi.
10. Cập nhật evidence, remaining copies, SLA và next steps.
11. Phản hồi status trung thực qua kênh đã được xác minh.

### 34.2. Tìm dữ liệu theo subject không được làm lộ thông tin

Không tạo một API cho mọi user tra tất cả export có phone/email cụ thể. Thực hiện controlled lookup trong dịch vụ có quyền, chỉ trả refs được phép.

### 34.3. Yêu cầu một record trong multi-record export

Có thể cần replacement đã xóa field/record được phép, revoke bản cũ và xử lý downstream. Không xóa toàn export chứa chứng từ hợp lệ mà không xem retention/hold.

### 34.4. Không có quyền xóa ngay phải báo đúng

Một export đang hold hợp lệ có thể cần hạn chế access nhưng chưa disposed; kết quả phải thể hiện scope và căn cứ, không tuyên bố đã xóa.

## 35. Metrics và cảnh báo vận hành

| Chỉ số | Vì sao quan trọng |
|---|---|
| % exports có owner/retention rule | Governance coverage |
| Số exports quá hạn chưa disposed | Cleanup backlog |
| % downloads/shares đã revoke sau trigger | Giảm phơi nhiễm mới |
| % managed copies có verified delete | Kết quả kỹ thuật |
| Số object versions/replicas còn pending | Versioning coverage |
| Số cache/preview/index entries còn | Derivative cleanup |
| Số partner deletion requests chưa ack | External dependency |
| Số copies unknown/unmanaged | Giới hạn kiểm chứng |
| Số holds chưa review | Over-retention |
| Thời gian từ trigger đến xử lý đầy đủ trong scope | End-to-end reliability |
| Số restore tái tạo disposed exports | Tombstone enforcement |
| Số log chứa raw export/bearer token | Evidence overcollection |
| Số cross-tenant delete attempts | Authorization monitoring |
| Số export schema changes chưa review | Data minimization drift |
| Số deletion jobs retry/partial | Vận hành và recovery |

### 35.1. Không chỉ đếm số file xóa

Một CSV chứa 100.000 contacts có thể quan trọng hơn nhiều tệp synthetic. Theo dõi classification, purpose, recipients, volume band và actual outcomes mà không làm lộ raw values.

### 35.2. Không có lỗi không đồng nghĩa xóa tốt

Một scheduler ngừng chạy có thể tạo 0 errors và 0 deletions. Đo eligible/expired cohorts, job liveness, queue age và số records pending.

## 36. Reliability, retry và lỗi từng copy

| Lỗi | Hướng xử lý |
|---|---|
| Provider timeout | Retry idempotent, không báo success |
| Access denied | Không bypass, sửa quyền theo change control |
| Copy not found | Verify exact ID/version/region |
| Object lock | HELD/RETENTION_BLOCKED, owner review |
| Cloud API async accepted | Poll hoặc callback; ghi Pending |
| CDN purge incomplete | Partial và tiếp tục verify |
| Recipient không phản hồi | Escalate theo quy trình |
| Job crash sau delete trước DB write | Reconcile provider state |
| Hai jobs trùng nhau | Idempotency/locking |
| Unknown copy owner | Review, không bỏ khỏi report |
| Backup restore tạo lại file | Contain/reapply tombstone |
| Schema mismatch | Dừng destructive step và review |

### 36.1. Không bỏ poison jobs

Một copy liên tục fail không được âm thầm biến mất khỏi queue. Có retry limits, case owner, reason category và escalation.

### 36.2. Không rollback bằng cách tái tạo raw export

Nếu primary object đã bị xóa nhưng replica còn, tiếp tục xử lý phần chưa xong. Tạo lại bản nhạy cảm để đồng bộ trạng thái là sai.

### 36.3. State cần bền vững

Lưu provider operation ID, copyRef/version, state, retry count, timestamp và controlled evidenceRef để resume sau restart, không chỉ giữ trong RAM.

## 37. Kiểm thử unit, integration và end-to-end

### 37.1. Unit

- Retention clock, time zone và trigger.
- Tenant/resource/action authorization.
- Hold scope và release.
- Copy-level state roll-up.
- Idempotency key và version consistency.
- Recipient request validation.
- Không có raw file/signed URL trong logs.
- Missing retention rule và Unknown states.

### 37.2. Integration

- Object store delete current/noncurrent version.
- Share revoke nhưng file còn.
- Recycle bin và provider async deletion.
- CDN cache hoặc search index delayed cleanup.
- Backup/restore và deletion tombstones.
- Partner callback không xác minh được.
- Concurrent hold/deletion.
- Job crash giữa API delete và DB outcome.
- Multiple tenants/service accounts.

### 37.3. End-to-end

Dùng synthetic CSV, XLSX và JSON với sentinel không thật; đăng ký export, tạo bản sao quản lý, revoke, delete từng version, verify cache/index/registry, thử restore và xác minh không phục vụ lại export đã disposed. **Không dùng dữ liệu khách hoặc secret production để thử xóa.**

### 37.4. Test quyền được giữ hợp lệ

Một export đang hold hoặc còn purpose/retention không được bị xóa sai. Test bảo vệ tính toàn vẹn/khả dụng cùng với kiểm tra không lộ dữ liệu.

## 38. Ma trận kiểm thử Delete export

| Test case | Kỳ vọng |
|---|---|
| Export hết TTL không có hold | Delete plan và verification đúng |
| Source record còn retention dài, export hết TTL | Xóa export, không xóa source |
| Thiếu retention schedule | Review, không tự đoán |
| Một copy bị hold, copy khác không | Xử lý theo từng scope |
| Hold release sau expiry | Reevaluate disposition |
| Actor tenant A xóa export tenant B | Deny/NotFound không lộ nội dung |
| User có VIEW không có DELETE | Deny |
| Client tự khai override hold | Không cấp quyền |
| Signed URL hết TTL, object còn | Không nói đã xóa object |
| Raw file đã tải về máy ngoài quản lý | Unknown limitation |
| CDN purge partial | Partial outcome |
| Service worker cache còn raw | Test phát hiện bản cache theo scope |
| Mail attachment được forward | External copies cần follow-up |
| Cloud drive chuyển vào Trash | Không tự coi physical erase |
| Object versioning có noncurrent version | Không mark fully deleted |
| Delete marker che key | Verify version-specific result |
| Replica khác region lag | Pending/partial |
| WORM lock đang giữ hợp lệ | HELD, không bypass |
| Search index còn OCR text | Derivative pending |
| XLSX có hidden worksheet | Test cấu trúc file |
| BI extract còn sau source delete | Lineage remediation |
| Recipient reported deletion | Mức chứng cứ đúng |
| Partner không phản hồi | Escalate, không mark done |
| AI file xóa nhưng embeddings/logs unknown | Report scope limitation |
| Backup chứa file cũ | Rotation/restore controls |
| Restore disposed export | Tombstone chặn publish |
| Delete API Accepted chưa hoàn tất | Pending |
| Job crash sau provider delete | Idempotent reconciliation |
| Hai jobs cùng copy | Không race tạo state sai |
| Hold xuất hiện trong lúc job chạy | Revalidate |
| Object version thay đổi khi delete | Expected version |
| File output chứa raw không được phép | Kiểm tra export minimization |
| Audit ghi bearer URL | Security regression fail |
| Export registry lộ cross-tenant | Authorization fail |
| Delete một subject trong file nhiều records | Scope/replace review |
| Mọi managed copies đã xóa, external unknown | Chỉ scoped completion |
| Expired nhưng legal hold active | Không destructive delete |
| Deletion log giữ raw CSV | Test fail |
| TTL timezone lệch | Expiration theo policy |
| Schema thêm confidential field | Review profile/old exports |
| Provider outage | Retry và status trung thực |

### 38.1. Không chỉ test UI

Thông báo “đã xóa” trên màn hình không đủ. Test API actual outcome, exact object versions, backups, caches, recipient states và registry.

### 38.2. Test với trạng thái không xác minh được

Một số bản đã được tải xuống thiết bị unmanaged không thể chứng minh xóa từ server. UI/case response phải nêu limitation thay vì coi là PASS tuyệt đối.

## 39. Case study: xóa CSV hỗ trợ giao hàng khi ticket đóng

### 39.1. Bối cảnh

Support tạo CSV gồm orderRef, status, recipient phone và địa chỉ cho một ticket. File được đặt trên object storage, có link tải, một bản vào cloud drive và một bản được gửi đối tác. Dữ liệu gốc còn trong Order Service theo retention riêng.

### 39.2. Thiết kế sai

Cron xóa row export_jobs khi ticket đóng, nhưng blob vẫn tồn tại, signed URL chưa revoke, cloud drive còn file, email attachment vẫn có và backup giữ snapshot. UI hiển thị “đã xóa” dù không có evidence.

### 39.3. Thiết kế cải tiến

1. Từ lúc xuất, dùng field profile tối thiểu và approved TTL.
2. Ghi exportRef, manifest, source/version, objectRef, copyRefs và recipients.
3. Event ticket closure từ nguồn tin cậy tạo deletion trigger.
4. Kiểm tra identity/case, retention, approved holds.
5. Revoke link/stop new downloads nếu được phép.
6. Xóa version trong managed object store, verify actual state.
7. Xử lý managed cloud copy, preview/search index và staging artifacts.
8. Đề nghị đối tác xóa đúng scope, ghi mức xác nhận.
9. Áp restore tombstones/backup rotation controls.
10. Ghi per-copy status; nếu partner chưa phản hồi, báo PENDING.
11. Chỉ kết luận phạm vi đã kiểm chứng, giữ audit tối thiểu.

### 39.4. Rút ra

Việc xóa hiệu quả phụ thuộc **xuất ít dữ liệu, đăng ký mọi bản được biết và không che giấu giới hạn**. Xóa nguồn, xóa file và ngừng người nhận tải là các hành động liên quan nhưng khác nhau.

## 40. Anti-pattern phổ biến

| Anti-pattern | Rủi ro | Cách sửa |
|---|---|---|
| Xóa registry row đầu tiên | Mất lineage/copy refs | Durable deletion workflow |
| Ẩn nút Download | Link cũ còn | Revoke grants |
| Signed URL hết hạn = file deleted | Blob/copies còn | Delete/verify separately |
| Xóa current object nhưng để version cũ | Dữ liệu vẫn tồn tại | Version-aware cleanup |
| Chuyển Trash rồi báo done | Có thể restore | Actual provider status |
| Xóa source coi export đã xóa | Bản sao ngoài nguồn còn | Export registry |
| Xóa export thì xóa luôn source | Phá retention đúng | Separate lifecycle |
| Bỏ retention/hold checks | Xóa sai chứng cứ | Revalidate per copy |
| Global TTL cho mọi loại export | Giữ thừa hoặc xóa sớm | Purpose/record family |
| Tin partner acknowledgement là proof tuyệt đối | Scope không kiểm chứng | Evidence levels |
| Xóa một file quên BI/AI/index | Derivatives còn | Lineage |
| Chỉ cache purge, không xóa local file | Bản tải vẫn còn | Nêu limitation |
| Log raw CSV để làm bằng chứng | Tạo bản nhạy cảm mới | Metadata-only evidence |
| Ghi token trong object key/log | Lộ bearer capability | Opaque refs |
| Retry không idempotent | State mâu thuẫn | Job state và reconcile |
| Bỏ job lỗi khỏi queue | Overdue export tồn tại | Escalation |
| Không kiểm tra tombstones khi restore | Hồi sinh file đã xóa | Restore gate |
| Xóa shared KMS key cho một file | Mất dữ liệu hợp lệ khác | Key scope review |
| Bắt client tự chọn tenant/hold | BOLA/authorization bypass | Trusted backend context |
| Báo universal erase | Khẳng định không kiểm chứng | Scoped outcomes |

## 41. Bài tập tình huống

### A. Link hết hạn nhưng CSV còn trong bucket

**Hỏi:** Có thể hiển thị “đã xóa export” không?

**Gợi ý:** Chưa. Link expired, file vẫn tồn tại; cần object/version deletion và verification.

### B. XLSX đã tải, server xóa thành công

**Hỏi:** Bản trên laptop unmanaged có chắc bị xóa không?

**Gợi ý:** Không. Chỉ báo managed scope và limitation.

### C. Export chứa hồ sơ đang legal hold

**Hỏi:** Có thể xóa toàn bộ file ngay?

**Gợi ý:** Xem scope hold, khả năng replacement/partial handling và thẩm quyền; không xóa chứng cứ hợp lệ.

### D. Provider delete trả 202 Accepted

**Hỏi:** Status nên là gì?

**Gợi ý:** Pending; poll/callback và verify actual outcome.

### E. Object version hiện tại bị xóa, version cũ còn

**Hỏi:** Có phải xóa hoàn toàn?

**Gợi ý:** Không. Enumerate noncurrent versions, holds và replicas.

### F. Source đã sửa phone nhưng CSV cũ còn trong BI

**Hỏi:** Quy trình correction cần gì?

**Gợi ý:** Lineage tìm old exports/caches, thu hồi/replacement, recipient follow-up.

### G. Đối tác nói đã xóa

**Hỏi:** Có thể đánh dấu TECHNICALLY_VERIFIED không?

**Gợi ý:** Chỉ khi có cơ chế xác minh phù hợp; nếu không, RECIPIENT_REPORTED_DELETED.

### H. Backup restore hồi sinh file

**Hỏi:** Thiếu cơ chế gì?

**Gợi ý:** Deletion registry/tombstone và policy revalidation trước publish.

### I. Deletion service ghi full export vào audit

**Hỏi:** Rủi ro?

**Gợi ý:** Audit tạo bản sao; lưu metadata tối thiểu.

### J. AI provider xóa upload nhưng giữ vector index

**Hỏi:** Có thể tuyên bố đã xóa toàn bộ không?

**Gợi ý:** Không. Xem provider scope/derivatives, logs và retention.

### K. Job fail rồi tự biến mất khỏi queue

**Hỏi:** Khả năng quản trị còn không?

**Gợi ý:** Cần durable state, retry/escalation và evidence.

### L. Người dùng tenant A gọi DELETE export của tenant B

**Hỏi:** Kiểm soát chính?

**Gợi ý:** Server verify tenant, action, record ownership và purpose; không tin exportRef.

## 42. Checklist triển khai Delete export

### 42.1. Trước khi xuất

- [ ] Asset/field inventory, owner, labels và purpose rõ.
- [ ] Record/field authorization, EXPORT permission riêng.
- [ ] Output projection tối thiểu, không raw secrets không cần.
- [ ] Có exportRef, object/version refs và registry/manifest.
- [ ] Có approved retention trigger/expiry và recipient scope.
- [ ] Không raw PII/token trong filenames, links và logs.
- [ ] Track managed downstream copies và approved partners.

### 42.2. Khi yêu cầu xóa

- [ ] Xác minh actor, tenant, action, case và trigger.
- [ ] Phân biệt xóa source hay export, whole file hay field/record.
- [ ] Reevaluate retention, hold và obligations per copy.
- [ ] Revoke new downloads/shares theo thẩm quyền.
- [ ] Enumerate primary object, versions, replicas và staging.
- [ ] Kiểm tra CDN/cache, managed drive, BI, email, local copies.
- [ ] Gửi scoped request tới external recipients khi áp dụng.
- [ ] Có idempotent job, version checks và safe retries.

### 42.3. Verification

- [ ] Không coi request accepted thành deletion complete.
- [ ] Có actual per-copy outcomes và evidenceRef.
- [ ] Không dùng 404 sai quyền làm proof duy nhất.
- [ ] Phân biệt deleted, held, pending, unknown và failed.
- [ ] Có follow-up cho unresolved copies và review overdue holds.
- [ ] Có restore/replay tombstone enforcement.
- [ ] Audit metadata không lưu raw file hoặc bearer tokens.
- [ ] Thông báo phạm vi và giới hạn đúng sự thật.

### 42.4. Kiểm thử và governance

- [ ] Synthetic unit/integration/E2E tests cho versioning/cache/recipient.
- [ ] Test cross-tenant, race với hold và concurrent jobs.
- [ ] Test provider timeouts, partial copies và crash recovery.
- [ ] Test nguồn vẫn tồn tại khi export hết hạn riêng.
- [ ] Test old exports khi schema/label/recipient thay đổi.
- [ ] Có metrics backlog, coverage và actual outcomes.
- [ ] Có incident runbook và deletion owner.
- [ ] Có rà soát định kỳ retention, backup và vendor obligations.

---

**Điểm cần ghi nhớ:** **Delete export** là xóa hoặc ngừng xử lý các **bản dữ liệu đã phát hành** theo phạm vi và nghĩa vụ được phép. Nó không chỉ là ẩn nút Download, hết hạn link, xóa một row hay xóa dữ liệu nguồn. Muốn làm đúng cần **export registry, lineage, classification, minimization, retention/hold, thao tác từng copy/version, audit và actual verification**; đồng thời kiểm tra cache, BI, email, backup, AI/provider và những nơi người nhận có thể tạo bản mới. **Chỉ báo đã xóa trong phạm vi có bằng chứng; nêu rõ các bản đang hold, pending hoặc không thể xác minh, và ngăn export đã disposition hồi sinh khi restore/replay.**


