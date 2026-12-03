# Thiết kế đường đi của sensitive data

## Mục tiêu học tập

Sau bài học, bạn có thể:

- Giải thích **sensitive data flow** (đường đi của dữ liệu nhạy cảm) từ nơi phát sinh/tiếp nhận đến xử lý, lưu trữ, chia sẻ, sao chép, lưu giữ và xóa.
- Vẽ **data flow diagram (DFD)** có nhãn dữ liệu, actor, hệ thống, kho lưu trữ và **trust boundary**, không chỉ vẽ kết nối giữa các microservice.
- Phân loại dữ liệu theo **độ nhạy, chủ sở hữu, phạm vi tenant, mục đích, thời hạn**, và xác định nơi yêu cầu bảo mật phải được thực thi.
- Áp dụng **data minimization, least privilege, secure defaults, fail secure, complete mediation, defense in depth** tại từng bước xử lý và chuyển dữ liệu.
- Phân biệt rõ **authentication, object-level authorization, encryption, tokenization, pseudonymization, integrity và audit**; hiểu vì sao một cơ chế không thay thế các cơ chế còn lại.
- Tìm các **đường phụ** dễ bị bỏ quên: cache, temporary files, queue, retry, dead-letter queue, log, trace, backup, index tìm kiếm, dữ liệu tổng hợp và đối tác bên ngoài.
- Thiết kế một API/worker có hợp đồng bảo mật đối với tài liệu đa tenant, bao gồm data provenance, metadata có thẩm quyền, trạng thái, action, version và tác dụng phụ.
- Xây dựng **threat model**, ma trận kiểm thử dương/âm, kế hoạch xử lý sự cố và **ADR** để chứng minh đường đi dữ liệu đã được đánh giá trước triển khai.

## 1. Đường đi của sensitive data là gì?

**Dữ liệu nhạy cảm (sensitive data)** là dữ liệu mà việc truy cập, tiết lộ, thay đổi, mất mát hoặc sử dụng sai mục đích có thể gây tổn hại cho cá nhân, tổ chức hoặc hệ thống. Nó có thể là dữ liệu cá nhân, thông tin tài chính, hồ sơ sức khỏe, tài liệu khách hàng, bí mật kinh doanh, credential, khóa mật mã, token hoặc metadata cho phép suy ra thông tin riêng tư.

**Thiết kế đường đi của sensitive data** là xác định và kiểm soát **mọi bước dữ liệu được tạo, nhận, biến đổi, lưu, truyền, sao chép, truy vấn, phát cho người khác hoặc bị xóa**. Mục tiêu không chỉ bảo vệ một database, mà bảo vệ **dữ liệu tại từng ranh giới và trạng thái tồn tại**.

Một bản ghi dữ liệu nhạy cảm có thể đi qua:

```text
Nguồn / người gửi
  -> API / điểm xác thực và tiếp nhận
  -> hàng đợi / bộ xử lý
  -> kho chính / kho tạm
  -> cache / index / log / bản sao
  -> báo cáo hoặc dữ liệu dẫn xuất
  -> người dùng / đối tác được cấp quyền
  -> lưu giữ có căn cứ
  -> hết hạn / xóa / xử lý bản sao
```

Ở mỗi mũi tên, hãy hỏi:

1. **Dữ liệu nào** đang chảy, có gồm thông tin nhạy cảm không?
2. **Ai hoặc workload nào** có quyền đọc hay sửa nó?
3. **Mục đích** sử dụng và căn cứ cho việc chuyển dữ liệu là gì?
4. **Ranh giới tin cậy nào** bị vượt qua?
5. **Điều kiện gì** phải đúng trước khi dữ liệu được chuyển?
6. **Dữ liệu và bản sao** còn ở đâu sau khi bước này hoàn thành?
7. **Khi lỗi hoặc bị tấn công**, cái gì ngăn dữ liệu đi sai đường?

> **Nguyên tắc trọng tâm:** Không thiết kế “một đường đi an toàn” rồi bỏ qua mọi đường khác. Dữ liệu nhạy cảm phải được bảo vệ trên **tất cả đường có thể dẫn đến cùng tài sản hoặc bản sao**.

### Ví dụ mở đầu

Một SaaS cho phép tenant A tải hóa đơn PDF, xử lý OCR và xuất báo cáo:

- Người dùng A tải PDF qua HTTPS.
- API đưa file vào vùng staging.
- Worker đọc file để OCR; trích xuất nội dung thành text.
- Metadata và text được lưu DB, tìm kiếm hoặc object storage.
- Một preview và một file ZIP xuất báo cáo được tạo.
- Người dùng chia sẻ ZIP cho đối tác qua URL có hạn.
- Log, cache, DLQ và backup có thể vô tình lưu thêm bản sao.

Nếu kiến trúc chỉ ghi “API → DB có TLS” thì **chưa mô tả phần lớn đường đi**. Một worker dùng tài khoản đọc toàn bucket hoặc một log chứa nội dung OCR vẫn có thể làm lộ dữ liệu dù DB đã mã hóa.

## 2. Phân biệt dữ liệu gốc, dữ liệu dẫn xuất và metadata

Sai lầm phổ biến là chỉ đánh dấu **file gốc** là nhạy cảm. Thực tế nhiều thành phần có thể chứa dữ liệu đủ để gây tổn hại.

| Đối tượng | Ví dụ | Mức độ cần chú ý |
| --- | --- | --- |
| **Raw input** | PDF hóa đơn, form có thông tin người dùng | Có thể chứa toàn bộ nội dung khách hàng |
| **Parsed/extracted data** | OCR text, các dòng giao dịch trích từ PDF | Có thể còn nhạy cảm như file gốc |
| **Derived artifact** | Thumbnail, ảnh trang đầu, ZIP, CSV | Có thể lộ nội dung qua ảnh/preview/export |
| **Metadata** | Owner, tenant, filename, location, thời gian | Có thể tiết lộ danh tính hoặc cấu trúc kinh doanh |
| **Index/search record** | Search tokens, document snippet, embedding | Có thể hỗ trợ suy luận/tái dựng thông tin riêng |
| **Authorization state** | ACL, share grant, membership, resource classification | Bị sửa có thể làm mở quyền dữ liệu |
| **Temporary state** | Buffer, scratch file, job payload, cache | Có thể còn tồn tại sau request |
| **Secret/capability** | API key, session token, signed download URL | Bị lộ có thể cho phép truy cập tài nguyên khác |
| **Audit reference** | Actor ID, resource ID, hành động nhạy cảm | Hữu ích cho điều tra nhưng cũng cần quyền riêng tư |
| **Aggregated data** | Tổng doanh thu theo nhóm nhỏ | Có thể suy ra thông tin riêng ở nhóm ít bản ghi |

**Quy tắc kế thừa nhãn:** Một bản sao hoặc dữ liệu dẫn xuất **không được tự coi là công khai** chỉ vì đã chuyển định dạng, nén, mã hóa hay đưa vào bảng khác. Phải đánh giá lại khả năng tiết lộ và các mục đích sử dụng được phép.

### Các chiều phân loại

- **Confidentiality:** ai có thể đọc dữ liệu?
- **Integrity:** ai có thể thay đổi nội dung, phân loại, owner hoặc phạm vi chia sẻ?
- **Availability:** mất dữ liệu hoặc một tenant làm cạn tài nguyên chung ảnh hưởng gì?
- **Privacy:** dữ liệu có thể nhận diện/liên kết cá nhân, liên hệ hành vi hay suy luận điều nhạy cảm không?
- **Provenance:** dữ liệu đến từ đâu, qua xử lý nào, có đáng tin làm căn cứ quyết định quyền không?
- **Retention:** được giữ đến khi nào, ai duyệt ngoại lệ, các bản sao bị xử lý thế nào?

Một field `tenant_id` không phải secret như khóa ký, nhưng **tính toàn vẹn** của nó đặc biệt quan trọng để ngăn lộ dữ liệu chéo tenant.

## 3. Bắt đầu bằng data inventory và mục đích xử lý

Trước khi vẽ API hoặc chọn database, cần biết **đúng loại dữ liệu nào tồn tại**.

### Mẫu data inventory

| Data asset | Nguồn | Nhãn | Owner | Mục đích | Nơi xử lý/lưu | Giữ đến khi nào? |
| --- | --- | --- | --- | --- | --- | --- |
| Hóa đơn PDF A1 | User của tenant A | Restricted customer data | Tenant A / data owner theo policy | Lưu và trích xuất | API, staging, worker, private storage | Theo vòng đời hóa đơn |
| OCR text A1 | Worker | Restricted, kế thừa từ PDF | Cùng phạm vi với A1 | Tìm kiếm/phân loại | Worker, DB, search index | Theo policy bản dẫn xuất |
| Share grant G1 | Owner được xác minh | Sensitive authorization metadata | Access-control service | Cho đối tác đọc A1 | Grant DB, policy cache | Đến hết hạn/thu hồi, audit riêng |
| Export ZIP Z1 | Worker | Restricted aggregate | Tenant A | Tải báo cáo | Staging, private artifact storage | Theo retention export |
| Audit event | API/PDP/worker | Security metadata | Security/platform | Điều tra quyền | Audit sink và backup | Theo lớp audit |
| Signing key | Key management | High sensitivity secret | Security platform | Ký grant hợp lệ | KMS/HSM hoặc secret store | Vòng đời key/rotation |

Đây là ví dụ, không phải chính sách retention mặc định. Mọi thời hạn phải dựa trên **mục đích xử lý, điều kiện sản phẩm và yêu cầu áp dụng**, không tự gán một số ngày chung.

### Những câu hỏi kiểm kê phải trả lời

- Nguồn nào **có thẩm quyền** đối với tenant, owner, classification và consent/grant?
- Có bao nhiêu bản copy do **preview, export, OCR, search, telemetry, backup** tạo ra?
- Dữ liệu được gửi cho **bên thứ ba** nào, ở định dạng nào và vì sao?
- Những nơi nào có credential hoặc key để **giải mã hay truy cập**?
- Ai có quyền truy vấn, download, restore hoặc xóa dữ liệu?
- Nếu tenant yêu cầu thu hồi quyền hoặc xóa, phải xử lý những phiên bản và bản sao nào?
- Nguồn dữ liệu nào không tin cậy có thể chứa dữ liệu độc hại hoặc cố thay nhãn phân loại?

### Không chỉ kiểm kê “đường chính”

Một bảng DB có thể có replica, snapshot, audit trigger và CDC stream. Một webhook có retry queue; một file upload có reverse proxy buffer hoặc antivirus scanner. Inventory phải có **nguồn, nơi lưu và consumer**, không chỉ tên service sở hữu.

## 4. Vẽ DFD cùng trust boundaries

**Data Flow Diagram (DFD)** cho thấy **dữ liệu nào** đi qua các process, data store và tác nhân ngoài hệ thống. Một sơ đồ deployment chỉ có tên service/port thường thiếu thông tin về classification, quyền và bản sao.

### DFD logic cho SaaS đa tenant

```mermaid
flowchart TD
    U["User / tenant A: PDF có PII"] -->|HTTPS upload, credential| GW["Gateway / API boundary"]
    GW -->|Verified principal + file stream| API["Document API / authz PEP"]
    API -->|Server-owned metadata| DB[("Metadata + grants DB")]
    API -->|Restricted bytes| STAGE[("Private staging store")]
    API -->|Job ID + scope ref| Q[("Job store / queue")]
    Q -->|Trusted job reference| W["OCR/export worker identity"]
    W -->|Read input in approved scope| STAGE
    W -->|Restricted OCR text| SEARCH[("Private index / search")]
    W -->|Private output| ART[("Artifact storage")]
    API -->|Authorized download| ART
    API -->|Scoped share grant| EX["Approved external recipient"]
    API -.->|Minimal audit metadata| AUD[("Protected audit sink")]
    W -.->|Job outcome, no raw content| AUD
    STAGE -.->|Lifecycle governed| CLEAN["Cleanup reconciler"]
    DB -.->|Controlled backup| BK[("Backup/restore store")]
    ART -.->|Controlled backup if required| BK
```

**Cách đọc sơ đồ:** Các mũi tên nét liền đại diện luồng dữ liệu hoặc quyền trong xử lý; nét đứt biểu thị đường phụ cần chính sách riêng. Sơ đồ không tự chứng minh rằng implementation an toàn; phải đối chiếu **route, network, workload IAM, adapter, cache và cấu hình hạ tầng**.

### Đánh dấu rõ từng trust boundary

| Boundary | Đầu vào | Bằng chứng/guard cần có | Điều không được tin |
| --- | --- | --- | --- |
| Client → API | Credential, file, filename, tenant ID | Authn, action/resource authz, schema/size validation, rate limit | Field `isAdmin` hoặc `tenantId` tự khai |
| API → staging | Bytes + object metadata | Server-generated key, owner/scope, private default, IAM | Path do client tạo |
| API → queue | Job request | Job ID, actor/scope lưu ở nguồn có thẩm quyền | Cờ `approved=true` trong event |
| Queue → worker | Message có thể lặp/đến trễ | Xác thực producer theo mô hình, load job, version/expiry, idempotency | Nội dung message tự cấp quyền |
| Worker → DB/index | Text trích xuất | Classification, scope, output validation, DB/index authz | Text OCR làm metadata quyền |
| Worker → artifact | ZIP/preview | Private default, owner, checksum/version, publish guard | “Worker tạo” nghĩa là công khai |
| API → external recipient | Grant/link/file | Đúng recipient/action/object/expiry, policy cho phép chia sẻ | Token có chữ ký nghĩa là user được mọi quyền |
| Service → audit/log | Reference/outcome | Allow-list, redaction, tenant scope, retention | Raw body/error có thể ghi tự do |
| Store → backup | Snapshot/replication | ACL, encryption, restore policy, retention | Backup đương nhiên có quyền như nguồn |

### Ba loại ranh giới khác nhau

1. **Mạng:** lưu lượng qua gateway, VPC, zone hoặc nhà cung cấp.
2. **Thẩm quyền:** principal có quyền gì với object/action, bất kể nằm ở mạng nào.
3. **Dữ liệu/lưu trữ:** nơi bytes chuyển từ vùng kiểm soát này sang vùng khác: DB → index, staging → artifact, log → SIEM, production → test.

Nếu chỉ đánh dấu boundary mạng, có thể bỏ qua một đường lộ **nội bộ** do service identity hoặc cache quyền quá rộng.

## 5. Định nghĩa invariant trước khi triển khai dữ liệu chảy

Một **security invariant** là điều kiện phải được bảo toàn qua mọi đường thực thi phù hợp.

Với hóa đơn PDF A1 thuộc tenant A, có thể xác định:

```text
D1 — Confidentiality:
  Không chủ thể của tenant B nhận được bytes, text, preview,
  export hoặc capability có hiệu lực của A1 nếu không có share grant hợp lệ.

D2 — Data lineage:
  Mọi bản dẫn xuất từ A1 giữ owner và classification
  phù hợp cho đến khi có quyết định thay đổi hợp lệ.

D3 — Publication:
  Không đối tượng staging/chưa quét/chưa hợp lệ nào được phục vụ công khai.

D4 — Authorization:
  Chỉ explicit ALLOW cho đúng principal + action + resource + context
  mới cho phép đọc, export hoặc chia sẻ.

D5 — Failure:
  DENY, INDETERMINATE, timeout hoặc lỗi xác minh
  không tạo URL/file/job trái quyền.

D6 — Lifecycle:
  Scratch và bản sao không cần thiết bị dọn theo owner,
  state, TTL/retention; không xóa artifact đang được phép sử dụng.

D7 — Secrets:
  Raw credential/key không được chép vào queue, log hoặc analytics.

D8 — Audit:
  Hành động nhạy cảm có evidence cần thiết, không chứa raw data.
```

Nếu chính sách cho phép **chia sẻ liên tenant có thời hạn**, invariant D1 phải mô tả ngoại lệ này, không mặc định “A không bao giờ được gửi cho B”. Hợp đồng bảo mật chính xác giúp giữ **cộng tác hợp pháp** mà không mở đường tràn quyền.

## 6. Thiết kế điểm tiếp nhận: ingress

Một request upload thường vừa chứa dữ liệu không đáng tin **về nội dung**, vừa chứa dữ liệu nhạy cảm **về quyền riêng tư**. Hai đặc tính này **cùng tồn tại**.

### Quy trình nhận dữ liệu

1. Xác thực caller hoặc xác minh grant upload theo thiết kế.
2. Kiểm tra action và resource/tenant trước khi gắn quyền lưu trữ.
3. Dùng **server-generated object ID**, không dùng filename/path client làm storage key.
4. Đặt giới hạn kích thước, số file, thời gian, tốc độ và quota theo tenant.
5. Kiểm tra định dạng thực tế, parser behavior và yêu cầu scan/quarantine; không tin `Content-Type` tự khai.
6. Ghi vào **staging private**, chưa phục vụ qua download/preview.
7. Ghi metadata có thẩm quyền: owner, tenant, classification, content checksum/version, state.
8. Phát job reference có scope sau khi state bền vững phù hợp.
9. Bảo vệ temp buffer, reverse proxy upload files, exception và access logs.
10. Trường hợp từ chối/lỗi: không tạo artifact có thể tải, có cleanup/reconcile.

### Mẫu state

```mermaid
stateDiagram-v2
    [*] --> RECEIVING
    RECEIVING --> STAGED: Upload hoàn tất trong giới hạn
    RECEIVING --> REJECTED: Authz/validation/quota lỗi
    STAGED --> QUARANTINED: Cần kiểm tra nội dung
    QUARANTINED --> PROCESSING: Scan/guard hợp lệ
    QUARANTINED --> REJECTED: File không đạt yêu cầu
    PROCESSING --> PRIVATE_AVAILABLE: Output và metadata hợp lệ
    PROCESSING --> FAILED: Xử lý thất bại
    PRIVATE_AVAILABLE --> SHARED: Phát grant theo quyền
    SHARED --> PRIVATE_AVAILABLE: Thu hồi/hết hạn grant
    REJECTED --> CLEANUP_PENDING
    FAILED --> CLEANUP_PENDING
    CLEANUP_PENDING --> [*]: Dọn đúng scope
```

Một hệ thống có thể có state machine khác, nhưng **không nên có bước** `STAGED → PUBLIC` chỉ vì file đã upload xong. Nếu state chuyển bằng các lệnh rời rạc không bảo vệ transaction/version, cần chống race giữa scan, publish và quyền.

## 7. Xử lý: transformation không làm dữ liệu tự an toàn

Một worker chuyển PDF thành OCR text, thumbnail và chỉ mục tìm kiếm. Mỗi output cần được đánh giá theo **nội dung thực, chủ sở hữu và mục đích sử dụng**.

### Nguyên tắc

- **Kế thừa classification** cho bản sao và bản dẫn xuất trừ khi có bước giảm nhạy cảm được thẩm định.
- **Tránh chuyển raw data** sang service chỉ cần một tập field nhỏ hoặc kết quả tính toán.
- **Giới hạn output:** preview độ phân giải thấp có thể vẫn lộ tên, số tài khoản hoặc mã đơn hàng.
- **Không coi dữ liệu đã hash/embedding là vô danh**; có thể còn liên hệ hoặc rủi ro inference.
- **Không dùng OCR text làm lệnh quyền:** nội dung file là dữ liệu không đáng tin, không được tự trở thành `tenant_id`, role, webhook destination hoặc cấu hình.
- **Cô lập parser:** file đầu vào có thể khai thác thư viện chuyển đổi; dùng process/runtime và quyền file/mạng hẹp.
- **Có provenance:** liên kết derived object với nguồn, job, transform version và chính sách retention.
- **Validate output:** trước khi index/công bố, kiểm tra trạng thái xử lý, owner, scope và tính toàn vẹn.

### Bảng truyền classification

| Source | Transform | Output | Chính sách khởi đầu |
| --- | --- | --- | --- |
| PDF của tenant A | OCR | Text A1 | Restricted theo A1 |
| PDF của tenant A | Thumbnail | Ảnh preview | Restricted theo A1 |
| Tập hóa đơn A | Tạo ZIP | Export | Ít nhất mức nhạy của dữ liệu chứa trong ZIP |
| Nhiều giao dịch | Tổng hợp theo tháng | KPI | Đánh giá nguy cơ suy luận trước khi giảm nhãn |
| Email người dùng | Pseudonymize | Opaque ref | Vẫn có thể là dữ liệu liên kết, cần policy |
| Raw token | Chuyển tham chiếu | Token ID/metadata | Không log raw token; quản lý reference có quyền |

**Đặc biệt:** “anonymized” hoặc “aggregated” chỉ là nhãn nếu không có phân tích nguy cơ suy luận/tái nhận diện phù hợp. Đừng giảm nhãn vì một hàm có tên `anonymize()` đã chạy.

## 8. Lưu trữ: mỗi data store là một ranh giới quyền

Một API có thể dùng cùng identity để ghi metadata, đọc blob, ghi index và gọi KMS. Việc đó tiện nhưng có thể mở **blast radius** quá rộng.

### Kiểm soát tại store

| Nơi lưu | Invariant / kiểm soát |
| --- | --- |
| **Metadata DB** | Owner/tenant/classification/version do server quản lý, DB role hẹp, update có điều kiện |
| **Private object storage** | Key do server tạo, scoped IAM, deny public access mặc định, version-aware policy |
| **Search index** | Mọi query/fragment chịu authz theo tenant và object; không trả text của object trái quyền |
| **Cache** | Key có đủ tenant/principal/action/resource/version khi cần, TTL/invalidation rõ |
| **Temporary workspace** | Namespace theo job, quyền OS hạn chế, cleanup inline và reconciler |
| **Audit sink** | Chỉ evidence/IDs cần thiết, producer không xóa lịch sử, query theo quyền |
| **Secret store/KMS** | Workload chỉ dùng key đúng mục đích, không phát raw secret cho caller không cần |
| **Backup/archive** | Encryption, IAM, retention, restore authority và bản sao theo policy |
| **Analytics warehouse** | Giảm dữ liệu, lineage, quyền truy vấn và retention riêng; không mặc định công khai |

### Encryption là lớp phòng vệ, không phải phân quyền

- **TLS** bảo vệ truyền dữ liệu trên kết nối đúng được xác minh, nhưng **endpoint vẫn thấy plaintext** và có thể sử dụng sai.
- **Encryption at rest** hạn chế một số rủi ro ở lớp lưu trữ, nhưng app/service account có quyền giải mã vẫn đọc được dữ liệu.
- **Envelope encryption/KMS** có thể giúp phân quyền key use, audit và rotation; vẫn phải bảo vệ IAM, application policy và đường sao chép.
- **Client-side/end-to-end encryption** có thể giảm bên xử lý trung gian thấy plaintext, nhưng làm thay đổi khả năng OCR/tìm kiếm và quản lý khóa.
- **Key separation** theo workload/tenant/data class có thể thu hẹp blast radius, với chi phí quản trị lớn hơn.
- **Không log khóa hoặc plaintext sau giải mã**, không gắn credential vào đường object key, URL hoặc trace.

**Quy tắc:** quyết định **ai được giải mã tại đâu** cùng với quyết định **ai được truy cập**, không chỉ chọn một checkbox `encrypted=true`.

## 9. Truyền giữa service: xác minh cả caller lẫn action/resource

Một kết nối service-to-service có thể dùng mTLS, token workload hoặc cơ chế khác để xác thực caller. Nhưng **workload được xác thực không tự động có quyền trên mọi dữ liệu người dùng**.

Ví dụ `export-worker` có identity hợp lệ:

- Nó được phép nhận job export.
- Nó **không** được đọc một object thuộc tenant B chỉ vì message nói `tenant=B`.
- Nó cần một **job scope có thẩm quyền** liên kết actor, action, resource, tenant, trạng thái và hiệu lực.
- Storage còn cần IAM/authorization phù hợp để một lỗi ứng dụng không biến thành đọc toàn bucket.

### Mô hình dữ liệu đi qua boundary

```text
caller_identity:
  service_id + environment + trusted issuer/audience
on_behalf_of:
  verified initiating actor or bounded delegation
requested_action:
  invoice:export
resource_scope:
  authoritative invoice IDs + tenant + versions
decision:
  explicit ALLOW for that action and scope
transport:
  authenticated, integrity-protected channel
audit:
  actor + executing workload + action + result, no raw bytes
```

Header `X-Tenant-Id` hoặc `X-User-Id` do client tự gửi **không phải bằng chứng quyền**. Nếu gateway phát các header xác thực cho backend, cần xác định boundary, chặn client tự đặt/ghi đè header và bảo vệ kênh truyền từ gateway tới backend.

## 10. Đường bất đồng bộ: queue, worker, retry và dead-letter

Một dữ liệu nhạy cảm thường đi qua pipeline dài hơn request ban đầu. Queue có thể lưu message, retry nhiều lần, đưa vào **dead-letter queue (DLQ)**, snapshot, debug hoặc redrive.

### Phản ví dụ

```json
{
  "actorId": "user-A",
  "tenantId": "tenant-A",
  "invoicePaths": ["/bucket/tenant-B/invoice-B1.pdf"],
  "approved": true,
  "rawDocument": "<SENSITIVE_BYTES_OMITTED>"
}
```

Nếu message đến từ input chưa được kiểm tra, worker có thể dùng credential máy đọc B1. Nếu producer, broker hay worker log message, bản raw document cũng bị nhân bản.

### Hợp đồng an toàn hơn

```json
{
  "schemaVersion": 2,
  "jobId": "job-server-opaque-701",
  "messageId": "msg-server-opaque-81"
}
```

**Ngữ cảnh phải nằm ở nguồn có thẩm quyền:** job store giữ actor, tenant, danh sách resource IDs, trạng thái, phạm vi quyền, thời hạn và version. Queue chỉ vận chuyển tham chiếu; worker kiểm chứng job và quyết định quyền theo chính sách tại thời điểm chạy.

```mermaid
sequenceDiagram
    actor U as User A
    participant API as Invoice API
    participant P as Policy
    participant J as Job store
    participant Q as Queue
    participant W as Worker identity
    participant ST as Private storage
    U->>API: Export A1
    API->>API: Verify actor A
    API->>P: Authorize A + invoice:export + A1
    P-->>API: ALLOW / DENY / ERROR
    alt Explicit ALLOW
        API->>J: Commit job with actor/scope/state
        API->>Q: Publish job ID
        Q->>W: Deliver job ID
        W->>J: Load authoritative job + version
        W->>P: Verify effective job scope
        P-->>W: ALLOW / DENY / ERROR
        alt Valid ALLOW
            W->>ST: Read only A1, write private artifact
            W->>J: Commit scoped artifact state
        else DENY / ERROR
            W->>J: Fail job, no unauthorized artifact
        end
    else DENY / ERROR
        API-->>U: No authorized job
    end
```

### Thiết kế vòng đời job

- **Retry:** dùng idempotency/job ID để không xuất hoặc tính phí lặp ngoài ý muốn.
- **Replayed message:** không tự cấp lại quyền nếu job đã hết hạn, thu hồi hoặc bị hủy.
- **Revocation:** nêu quyền được kiểm tra lại khi chạy hay grant có thời hạn vẫn có hiệu lực theo hợp đồng.
- **Partial output:** giữ private đến khi validated/committed; không để ZIP đang tạo có URL tải.
- **Crash:** dọn scratch và ngăn worker cũ ghi sau khi job đã terminal/cancelled; cân nhắc lease/fencing.
- **DLQ:** không chứa raw bytes/secret; retention và quyền đọc riêng.
- **Audit:** phân biệt job requested, authorized, started, committed và downloaded; không đồng nhất mọi bước thành `SUCCESS`.

Một queue được mã hóa **không loại bỏ** nguy cơ message quá rộng hoặc quyền của consumer bị lạm dụng.

## 11. Egress: nơi dữ liệu rời khỏi hệ thống

**Egress** là mọi nơi dữ liệu được gửi cho client, nhà cung cấp, webhook, email, báo cáo, CDN, analytics hoặc một mạng/tenant khác. Ranh giới này đặc biệt quan trọng vì **sau khi người nhận có bản sao, thu hồi quyền ở nguồn không tự xóa bản sao ấy**.

### Danh mục egress

| Đường | Rủi ro | Kiểm soát cần cân nhắc |
| --- | --- | --- |
| API download | BOLA/IDOR, trả dữ liệu chéo tenant | Object authz, metadata có thẩm quyền, range/preview rules |
| Signed URL | Bearer capability bị chia sẻ/log | Giới hạn object, method, TTL, issuer, revoke semantics |
| Email attachment | Gửi sai người, copy lâu dài | Recipient validation, approval, giảm dữ liệu |
| Webhook | Destination do client tự khai, dữ liệu tới bên ngoài | Destination allow-list/registration, TLS, payload minimization |
| Third-party processor | Vendor nhận nhiều hơn cần thiết | Scope, contract, vùng lưu/retention, quyền và audit |
| Analytics export | Copy dữ liệu thô qua môi trường | Aggregation/pseudonymization theo mục đích, access review |
| Search result/snippet | Trả text từ object trái quyền | Filter bảo mật tại query và index |
| Support/debug export | Operator tải raw data vì tiện | Break-glass/JIT, audit, expiry và cleanup |
| Public CDN/cache | Private content được cache không đúng | Cache policy, token binding khi phù hợp, kiểm thử trực tiếp |
| Backup restore | Restore sang môi trường có quyền yếu | Restore authorization, test data policy, copy inventory |

### Chia sẻ có scope

Một đối tác chỉ cần đọc hóa đơn A1 trong 48 giờ thì contract có thể gồm:

```text
grantor: verified owner / authorized sharer
grantee: approved recipient or bounded bearer capability
resource: invoice A1, approved version where required
action: read (not share/edit/delete)
purpose: agreed business workflow
expires_at: within policy bound
revocation: according to published semantics
audit: grant created/revoked, download activity within available evidence
```

**Không dùng “read access” để suy ra quyền export/reshare** nếu chính sách phân biệt các action. Trong một số hệ thống, đọc được nội dung nghĩa là có thể tự sao chép bên ngoài; do đó cần thừa nhận giới hạn của các quyền như `no_export` đối với dữ liệu đã hiển thị, không hứa chặn mọi cách chụp/sao chép.

## 12. Bảo vệ bản sao: cache, log, trace và temporary files

Đường data flow thực tế có **nhánh ngầm** phát sinh từ framework và hạ tầng.

### Cache

- Cache key phải chứa **đủ context ảnh hưởng nội dung và quyền**: tenant/resource/action/principal hay policy/resource version khi cần.
- Cache không được dùng `lastAllow` toàn cục hoặc dựa vào object ID mà thiếu tenant nếu ID có thể trùng.
- TTL không thay cơ chế invalidation khi quyền bị thu hồi trước thời hạn.
- Không lưu kết quả private trong public CDN cache hoặc dùng cache header sai.
- Cache snapshot/replica là các bản sao cần được kiểm kê.

### Log và tracing

- Dùng **structured allow-list logging** với actor/resource ref, action, status, reason code.
- Không log raw request/response, bearer token, cookie, signed URL, nội dung PDF/OCR hoặc SQL bind parameters.
- Review **proxy access log**, WAF, APM auto-instrumentation, span attributes, metrics labels, worker stdout và exception path.
- Có quyền đọc log theo scope, retention và redaction, không coi hệ quan sát là vùng công khai.
- Một event `ALLOW` không chứng minh resource đã thực sự được trả; outcome side effect cần nguồn riêng.

### File tạm và scratch

- Tạo workspace theo **job ID do server cấp**, quyền OS/IAM hạn chế, không ghép filename client làm đường dẫn.
- Dọn khi job terminal và dữ liệu không còn cần; có inline cleanup và reconciler sau crash.
- Không xóa theo `mtime` đơn giản khi worker/retry còn hoạt động.
- Tách vùng staging với published artifact có retention riêng.
- Không coi `unlink`, object delete marker hoặc TTL là bằng chứng mọi byte đã bị tẩy khỏi snapshot/backup.

### Bảng các bản sao cần săn tìm

| Bản sao | Chủ thể có thể đọc | Cách giảm |
| --- | --- | --- |
| Reverse proxy upload buffer | Host/node agent, operator | Giới hạn quyền và vòng đời |
| Worker temp file | Worker khác nếu volume chung | Workspace riêng, sandbox, cleanup |
| Redis cache | Các service dùng chung role | Partition/authz và TTL/invalidation |
| Search index | Search API, operator | Tenant scoping và kiểm tra quyền snippet |
| Log/trace | On-call, vendor, SIEM reader | Allow-list, redaction, retention |
| DLQ | Platform operator | Chỉ job ref, scope quyền đọc và retention |
| Backup/snapshot | Backup/restore identity | IAM, retention, integrity, restore policy |
| CI/staging | Developer/test tooling | Dữ liệu giả/giảm nhạy cảm, không chép raw production tùy tiện |

**Minimized sharing** có thể hiệu quả hơn việc chỉ tăng mã hóa: nếu bộ phận analytics chỉ cần một chỉ số tổng hợp, hãy tránh cấp toàn bộ bảng dữ liệu cá nhân để họ tự tính.

## 13. Mã hóa, tokenization và pseudonymization ở đâu trong đường đi?

Một sơ đồ tốt nêu rõ **thời điểm plaintext tồn tại**, ai có thể giải mã và bản sao nào tiếp tục mang tính nhạy cảm.

### Các trạng thái bảo vệ

```text
Client:
  raw sensitive data
    -> encrypted in transit (authenticated channel)
API:
  decrypt for approved processing
    -> memory buffer / validation
    -> encrypt/store or tokenize/transform
Worker:
  decrypt only when job scope is valid
    -> private output with classification
Data consumer:
  authorized access only
    -> minimal fields / bounded capability
```

### Công cụ nào bảo vệ mục tiêu gì?

| Công cụ | Hữu ích khi | Không thay thế |
| --- | --- | --- |
| TLS | Bảo vệ transport và xác thực endpoint đúng ngữ cảnh | Object-level authorization |
| Encryption at rest | Hạn chế một số truy cập ở lớp lưu trữ | Quyền của app đã có plaintext/key |
| KMS/HSM | Quản lý key, quyền ký/giải mã, rotation/audit | Logic nghiệp vụ trước và sau crypto |
| Tokenization | Consumer chỉ cần reference tới dữ liệu gốc | Quyền và an toàn của token vault |
| Pseudonymization | Phân tích dùng ID không trực tiếp nhận dạng | Đánh giá re-identification, retention |
| Data masking | Hiển thị phần nhỏ cần đối soát | Nguy cơ suy luận qua phần còn lại |
| Aggregation | Consumer chỉ cần kết quả tổng hợp | Rủi ro inference ở nhóm ít bản ghi |
| DLP/schema validation | Phát hiện luồng dữ liệu không dự kiến | Data minimization/authorization tại nguồn |
| Data lineage | Truy nguồn bản sao và biến đổi | Bảo vệ truy cập trong runtime |

Một dịch vụ có `encrypt(record)` rồi lưu vào DB không tự an toàn nếu ngay sau đó log lại record plaintext hoặc gửi vào queue mà không kiểm soát.

## 14. Privacy by design: thu ít hơn và gửi ít hơn

Khi thiết kế data flow, nên đặt câu hỏi: **Có thực sự cần dữ liệu này để đạt mục đích được phép không?**

Ví dụ:

- Fraud scoring có thể chỉ cần feature rủi ro, không cần bản sao toàn bộ hồ sơ trong mọi service.
- Dashboard doanh thu có thể dùng tổng hợp theo kỳ thay vì từng hóa đơn kèm PII.
- Notification có thể nhận template ID, recipient reference và event status thay vì PDF hóa đơn.
- Worker chuyển định dạng có thể nhận object ID/capability hẹp thay vì token của người dùng và toàn bộ metadata cá nhân.
- Search có thể trả ID rồi API kiểm tra quyền và lấy snippet, thay vì công khai toàn bộ index.

### Thứ tự ưu tiên thiết kế

1. **Không thu thập** trường không có mục đích rõ.
2. **Không chia sẻ** trường không cần cho consumer.
3. **Giảm độ chi tiết** hoặc biến đổi phù hợp nếu mục đích cho phép.
4. **Giới hạn người nhận và thời gian** tồn tại của dữ liệu.
5. **Mã hóa và phân quyền** phần dữ liệu còn phải lưu/truyền.
6. **Xóa/bảo quản** theo lifecycle đã định và đối soát bản sao.

Nếu dữ liệu không xuất hiện trong một hệ thống phụ, attacker **không thể lấy chính bản sao không tồn tại ở hệ thống ấy**. Đây là cách giảm attack surface trực tiếp.

## 15. Multi-tenant: dữ liệu và quyền phải đi cùng nhau

SaaS đa tenant thường dùng chung API, DB, queue, cache và worker. Dữ liệu của tenant A phải luôn được xử lý trong **ngữ cảnh quyền phù hợp**; không được truyền qua một luồng làm mất tenant hoặc owner.

### Anti-pattern

```python
# PHẢN VÍ DỤ: không dùng trong production.
def get_invoice_unsafe(request, db, storage):
    invoice_id = request.args["invoiceId"]
    tenant_id = request.args["tenantId"]  # Client tự khai.
    invoice = db.get(invoice_id)
    if invoice and request.user.is_authenticated:
        return storage.read_any(invoice.storage_path)
    raise Forbidden()
```

Lỗi:

- `tenantId` do client đưa không phải bằng chứng quyền.
- Có login không đồng nghĩa có quyền trên **invoice cụ thể**.
- `storage.read_any` cho phép credential máy đọc mọi object.
- Không rõ metadata owner, state, version và nơi kiểm tra.
- Một endpoint preview/GraphQL khác có thể đọc trực tiếp storage.

### Luồng đúng về mặt contract

```text
Verified principal -> authoritative invoice metadata
  -> decide principal + invoice:read + invoice + context
  -> validate state/version
  -> scoped storage read
  -> limited response
  -> minimal audit event

DENY / ERROR / invalid state -> no bytes, no signed URL
```

**Quan trọng:** ngay cả một `@dataclass(frozen=True) VerifiedPrincipal` cũng không tự tạo biên giới bảo mật trong Python; nơi tạo principal phải là **verifier đáng tin**. Tương tự `ScopedStorage` phải được thực thi bằng policy/IAM thật.

## 16. Thiết kế data-flow contract cho mỗi thao tác

Đừng chỉ ghi `downloadDocument(id) -> bytes`. Interface nhạy cảm nên diễn đạt các điều kiện an toàn trước và sau.

### Contract mẫu: download hóa đơn

```yaml
# Tài liệu contract minh họa, không phải cấu hình runtime.
operation: downloadInvoice
caller:
  - authenticated-human-or-approved-delegation
input:
  - opaque-invoice-id
authoritative_sources:
  - identity-verifier
  - invoice-metadata-repository
  - authorization-policy
preconditions:
  - actor-is-verified
  - explicit-allow-on-invoice-read
  - invoice-state-is-available
  - invoice-tenant-and-version-are-authoritative
data:
  input_classification: restricted-customer-data
  output_classification: restricted-customer-data
allowed_output:
  - bytes-of-authorized-invoice-version
forbidden_side_effects:
  - create-signed-url-before-authz
  - read-or-export-other-tenant-invoices
  - log-raw-document-or-credential
failure:
  - deny-and-unknown-do-not-release-bytes
  - storage-failure-is-not-authorization-bypass
verification:
  - cross-tenant-negative-tests
  - storage-iam-tests
  - cache-and-preview-bypass-tests
```

### Contract mẫu: chia sẻ dữ liệu cho đối tác

Ngoài quyền đọc, phải định nghĩa:

- Ai **được cấp quyền chia sẻ**, không chỉ ai được đọc?
- Người nhận là authenticated user hay bearer capability?
- Một hay nhiều object, action nào, time limit nào?
- Có được tiếp tục chia sẻ hay tải bản sao ngoài hệ thống không?
- Thu hồi quyền có hiệu lực khi nào, cache và signed URL tồn tại ra sao?
- Audit nào chứng minh người phát grant, phiên bản và kết quả sử dụng?
- Bản sao bên ngoài có nằm ngoài khả năng xóa của hệ thống không?

## 17. Ví dụ Python: bảo vệ đường đọc của tài liệu riêng tư

Đoạn dưới là **pseudocode theo phong cách Python** để thể hiện contract, không phải implementation production. Các loại exception, policy, storage adapter, metadata repo và verified identity boundary cần được cung cấp bởi ứng dụng.

### Các kiểu dữ liệu và interface

```python
from dataclasses import dataclass
from enum import Enum
from typing import Protocol


class Decision(Enum):
    ALLOW = "allow"
    DENY = "deny"
    INDETERMINATE = "indeterminate"


@dataclass(frozen=True)
class VerifiedPrincipal:
    subject_id: str
    tenant_id: str


@dataclass(frozen=True)
class DocumentMetadata:
    id: str
    tenant_id: str
    owner_id: str
    state: str
    version: int
    storage_key: str
    classification: str


class DocumentRepository(Protocol):
    def get_authoritative(self, document_id: str) -> DocumentMetadata | None:
        ...


class Authorizer(Protocol):
    def decide(self, principal, action, document) -> Decision:
        ...


class ScopedStorage(Protocol):
    def read_versioned(self, tenant_id, key, expected_version) -> bytes:
        ...


class SafeAudit(Protocol):
    def record(self, event_type, actor_ref, resource_ref, outcome) -> None:
        ...
```

### Use case bảo vệ quyền và output

```python
def download_document(
    principal, document_id, repo, authorizer, storage, audit
):
    if principal is None:
        raise Unauthorized()

    doc = repo.get_authoritative(document_id)
    if doc is None:
        raise NotFoundOrForbidden()

    try:
        decision = authorizer.decide(
            principal, action="document:download", document=doc
        )
    except AuthorizationDependencyError as exc:
        audit.record(
            "document.download.decision",
            principal.subject_id,
            doc.id,
            "INDETERMINATE",
        )
        raise SecurityServiceUnavailable() from exc

    if decision is not Decision.ALLOW:
        audit.record(
            "document.download.decision",
            principal.subject_id,
            doc.id,
            decision.value,
        )
        raise NotFoundOrForbidden()

    if doc.state != "AVAILABLE":
        raise DocumentUnavailable()

    # Storage adapter và IAM phải thực thi scope,
    # object version và resource binding thật.
    content = storage.read_versioned(
        tenant_id=doc.tenant_id,
        key=doc.storage_key,
        expected_version=doc.version,
    )
    # Audit chỉ chứa metadata, không có content/raw credential.
    audit.record(
        "document.download.result",
        principal.subject_id,
        doc.id,
        "CONTENT_READ_FOR_AUTHORIZED_RESPONSE",
    )
    return content
```

### Điều đoạn mã thể hiện

- Chủ thể được nhận từ **ranh giới xác thực**, không đọc `tenantId` từ body.
- Repository trả **metadata có thẩm quyền** về tenant, owner, version, storage key.
- Chỉ `ALLOW` tường minh mới tiếp tục; `DENY` hoặc `INDETERMINATE` không mở quyền.
- Storage nhận **key từ backend**, không nhận arbitrary filename/path từ client.
- Log không có raw nội dung, token hoặc URL.
- Có chỗ rõ để quan sát decision/result.

### Những giới hạn phải bổ sung khi triển khai thật

- `SafeAudit.record` có thể lỗi; quy định rõ liệu phải có **durable audit** trước khi phát dữ liệu hay không.
- `content = read_versioned(...)` có thể trả về bytes khi ứng dụng sau đó không phát response; event `CONTENT_READ_FOR_AUTHORIZED_RESPONSE` **không chứng minh client đã tải xong**.
- Cần xử lý exception storage, proxy disconnect, partial streaming và retry mà không ghi nhầm `COMPLETED`.
- Quyền có thể đổi giữa policy check và read; cần **consistency contract** (version, recheck, scoped capability hoặc transaction tùy thiết kế).
- Metadata `classification` phải được giữ khi tạo preview/export, không chỉ ở đường download.
- Nếu controller khác vẫn gọi storage trực tiếp, một interface đẹp không ngăn **bypass**.
- Storage IAM, tenant isolation, KMS policy, cache và logging phải được kiểm thử ở môi trường đại diện.

Mã trên giúp hình dung **điểm thi hành**, không thay thế thiết kế đa lớp và kiểm thử hệ thống.

## 18. Data lineage và việc truyền classification sang bản sao

**Data lineage** giúp trả lời một artifact hoặc kết quả phân tích đến từ đâu. Trong data protection, lineage phục vụ:

- Xác định những nơi đã nhận dữ liệu nhạy cảm.
- Giữ phân loại theo **nguồn → biến đổi → output**.
- Thu hồi/xóa bản dẫn xuất khi chính sách yêu cầu và có thể thực hiện.
- Điều tra rò rỉ trong export/search/log.
- Chứng minh một dataset tổng hợp đã được xử lý theo quy trình được phê duyệt.

### Event lineage minh họa

```json
{
  "event_type": "document.derived_artifact.created",
  "source_ref": "document-opaque-A1",
  "source_version": 4,
  "job_ref": "job-opaque-711",
  "transform_ref": "pdf-to-preview-v3",
  "output_ref": "artifact-opaque-P1",
  "classification": "restricted",
  "tenant_ref": "tenant-A",
  "visibility": "private",
  "retention_class": "derived-preview"
}
```

Không nên ghi raw text, filename chứa PII hoặc download token vào event lineage.

### Classification khi kết hợp nhiều nguồn

Nếu một báo cáo kết hợp dữ liệu từ nhiều nguồn/tenant, **không mặc định output được dùng theo quyền của một nguồn duy nhất**. Quyền có thể cần là **giao của các ràng buộc** hoặc một chính sách tổng hợp được duyệt. Ví dụ ZIP chứa A1 và B1 không được phát cho user chỉ có quyền trên A1.

Khi bản tổng hợp được thiết kế để công bố ra bên ngoài, phải có **bước đánh giá dữ liệu và rủi ro suy luận**, không chỉ đổi nhãn sang `public`.

## 19. Xóa, thu hồi và vòng đời sau khi dữ liệu rời luồng chính

Một data flow có kết thúc hợp lệ khi dữ liệu hết nhu cầu hoặc không còn được phép xử lý. Tuy nhiên, **hết quyền truy cập** và **xóa bytes thực tế** là hai việc khác nhau.

### Phân biệt các mốc

| Mốc | Ý nghĩa | Không được suy ra |
| --- | --- | --- |
| Grant hết hạn | Người nhận không còn được cấp quyền mới qua grant | Bản đã tải trước đó biến mất |
| Authz cache invalidated | Không dùng kết quả ALLOW cũ | DB/object đã được xóa |
| Scratch cleanup | Workspace tạm được dọn theo contract | Mọi backup và bản sao trong memory biến mất |
| Object delete | Backend đã áp dụng thao tác theo semantics của nó | Mọi version/snapshot được tẩy vật lý |
| Retention expired | Bản dữ liệu đủ điều kiện thực hiện lifecycle | Xóa luôn xảy ra đúng giây expiry |
| Crypto erasure | Khóa phù hợp bị hủy theo thiết kế | Mọi bản sao plaintext trước đó đều biến mất |

### Quy trình vòng đời

1. Có **owner và retention class** của nguồn và từng bản dẫn xuất.
2. Thu hồi access/capability theo hợp đồng khi hết quyền.
3. Dọn staging, temporary export, queue payload và cache theo job state.
4. Xử lý bản chính và bản sao theo retention/điều kiện xóa đã định.
5. Đối soát versioning, replication, backup, archive và index tìm kiếm.
6. Giữ audit tối thiểu hoặc hồ sơ bắt buộc **theo chính sách riêng**, không giữ raw data vì tiện.
7. Ghi bằng chứng cleanup đúng mức, không khẳng định “không thể khôi phục” nếu chưa có bảo đảm phù hợp.

**Mục tiêu minimized sharing:** không để dữ liệu còn sống trong log, staging hay hệ thử nghiệm chỉ vì không ai sở hữu trách nhiệm dọn.

## 20. Đối tác bên ngoài: data sharing và egress có chủ đích

Khi dữ liệu đi qua API của một nhà cung cấp OCR, email, analytics hoặc xử lý thanh toán, phải coi đó là **trust boundary riêng**, không phải extension mặc định của môi trường nội bộ.

### Câu hỏi cần xác minh

- Nhà cung cấp **nhận đúng field** nào? Có thể gửi hash/reference hoặc dữ liệu đã giảm nhạy cảm thay raw data không?
- **Mục đích và vùng xử lý** có được xác định trong quyết định kiến trúc không?
- Dữ liệu có được bên nhận giữ/log/train/reuse hay chuyển tiếp cho subprocessors không? Điều này cần được xác minh theo thỏa thuận và thực tế tích hợp.
- Authentication và authorization ở cả hai phía có dùng credential **riêng theo integration** không?
- Endpoint có được xác minh, chống destination spoofing/SSRF và giới hạn egress network không?
- Hành vi khi timeout/retry: dữ liệu có bị gửi lặp, nằm trong DLQ hoặc log error không?
- Có delete/retention/incident process và khả năng audit việc tiếp nhận không?
- Nếu đối tác bị gián đoạn, hệ thống có fallback gửi raw data sang một dịch vụ chưa được duyệt không?

### Phân biệt response data và telemetry

API gọi OCR bên ngoài có thể trả text được trích xuất; **response cũng là dữ liệu nhạy cảm**. SDK có thể bật debug logging, tracing hoặc tự động lưu payload để phân tích lỗi. Cần review cả request/response, không chỉ chiều gửi.

### Hạn chế egress tự do

Một worker chỉ cần gọi OCR provider không nhất thiết cần truy cập mọi host trên Internet. Egress policy/allow-list, workload identity riêng và secret scope giúp giảm khả năng dữ liệu bị chuyển tới điểm nhận khác khi worker bị chiếm. Nhưng whitelist domain **không thay** kiểm tra nội dung/chính sách gửi dữ liệu.

## 21. Lỗi thường gặp: đường chính an toàn nhưng đường phụ mở

| Tình huống | Vì sao nguy hiểm | Biện pháp cần đánh giá |
| --- | --- | --- |
| API có authz, preview endpoint không có | Bypass trên bản dẫn xuất | Complete mediation trên mọi route |
| Worker có IAM đọc toàn bucket | Một job giả có thể lợi dụng quyền máy | Least privilege, job scope, storage IAM |
| Cache dùng key theo object mà bỏ tenant | Trả dữ liệu người khác | Tenant/principal-aware key và invalidation |
| Log raw SQL bind values | Dữ liệu đi sang hệ quan sát | Allow-list, disable parameter logging |
| Mã hóa DB nhưng xuất CSV ra bucket public | Encryption không bảo vệ egress | Private artifact + scoped download |
| Signed URL sống quá lâu | Bearer capability tiếp tục có hiệu lực | Scope/TTL/revocation semantics |
| Queue message chứa raw PDF | Bản sao trong broker, DLQ và log | Job reference, store bytes ở vùng riêng |
| OCR text ghi trong full-text index mở rộng | Output có độ nhạy như input | Index isolation và search authz |
| Backup khôi phục vào staging yếu | Lộ bản sao qua môi trường khác | Restore access/process |
| Admin support dùng account chung | Không truy được ai đã lấy dữ liệu | Human identity, JIT, audit |
| Classifier gọi `makePublic()` sau parse | Transform không tự giảm độ nhạy | Policy review, output classification |
| Proxy log URL ký đầy đủ | Capability lộ qua observability | Không log query bearer, giảm TTL |
| Thiếu quota cho upload | Tenant chiếm đĩa/queue chung | Rate/size/quota limits |
| Delete marker bị hiểu là secure erase | Version cũ/backup còn tồn tại | Version-aware lifecycle, evidence |
| Data warehouse giữ raw production mãi | Consumer thứ cấp có bản sao ngoài policy | Retention/data minimization và owner |
| Cache ALLOW còn sau khi revoke | Quyền sai thời điểm | Invalidation/expiry contract |

Điểm chung là **dữ liệu thay đổi chỗ, dạng hoặc chủ thể truy cập**, trong khi các điều kiện bảo mật không được truyền theo.

## 22. Threat modeling theo đường đi dữ liệu

Một buổi threat modeling tốt đi từ **source đến sink**, không chỉ liệt kê lỗ hổng theo tên công nghệ.

### Bộ câu hỏi cho mỗi cạnh của DFD

1. **Spoofing:** ai có thể tự nhận là nguồn/đích khác? Identity/token được xác minh ra sao?
2. **Tampering:** dữ liệu, metadata, tenant hoặc classification có bị sửa giữa các bước không?
3. **Repudiation:** có bằng chứng ai yêu cầu/cho phép/đã thực hiện không?
4. **Information disclosure:** bytes, metadata hoặc capability có lộ qua đường phụ không?
5. **Denial of service:** một actor có thể gây cạn queue, disk, cache, CPU hoặc băng thông chung không?
6. **Elevation of privilege:** worker/gateway với quyền máy cao có bị lợi dụng để truy cập tài sản ngoài quyền caller không?
7. **Privacy/inference:** output tổng hợp/metadata có thể tiết lộ thông tin không dự kiến không?
8. **Lifecycle:** bản sao/URL còn sống sau khi hết mục đích hoặc quyền không?
9. **Operational change:** thay deployment, log, SDK, backup hay vendor có tạo cạnh DFD mới không?

### Ma trận mối đe dọa

| ID | Đường | Mối đe dọa | Invariant bị phá | Kiểm soát và bằng chứng |
| --- | --- | --- | --- | --- |
| T01 | Client → API | Giả `tenantId`/role | Không chéo tenant | Verified principal + metadata authz |
| T02 | API → staging | File client chọn path | Không ghi/đọc ngoài scope | Server-owned ID/key + IAM |
| T03 | Staging → worker | Parser bị khai thác | Không lateral movement | Sandbox, network/storage scope |
| T04 | Queue → worker | Message giả hoặc replay | Chỉ xử lý job đã cấp | Job store + version + idempotency |
| T05 | Worker → storage | Worker có quyền toàn bucket | Không đọc object ngoài job | IAM + object authz, negative tests |
| T06 | Worker → index | OCR text được lập chỉ mục chung | Không lộ snippet chéo tenant | Search access policy |
| T07 | API → cache | Cache trả nội dung sai principal | Đúng action/resource/context | Cache partition/invalidation |
| T08 | API → external | URL/grant sai recipient | Không chia sẻ ngoài phạm vi | Grant scope, expiry, egress tests |
| T09 | App → log | Body hoặc token đi vào SIEM | Không log raw secret | Structured allow-list + canary |
| T10 | Storage → backup | Restore vào môi trường không hạn chế | Bản sao giữ quyền tương xứng | Backup/restore policy |
| T11 | Public artifact | Output có file của tenant B | Export chỉ chứa object được phép | Per-resource authz, inspect ZIP |
| T12 | Revocation | Grant hết quyền nhưng link/cache còn | Thu hồi theo contract | TTL, invalidation, replay tests |
| T13 | Data delete | Xóa nhầm file tenant khác | Delete đúng owner/generation | Scoped cleanup + version tests |
| T14 | Third-party OCR | Response/log lưu dữ liệu ngoài ý định | Purpose/data minimization | Vendor review + SDK inspection |
| T15 | Audit store | Operator đọc event tenant khác | Log cũng là sensitive data | Audit query authz + IAM |
| T16 | Crypto/key use | Key chung nhiều service | Blast radius bị mở rộng | KMS policy, workload identity |

### Mô hình bảo vệ theo tầng

Không có một biện pháp duy nhất chặn mọi đường:

```text
Data minimization
    -> verified actor/workload
    -> object-level authorization
    -> scoped API / strong data contracts
    -> least-privilege IAM and isolation
    -> authenticated encryption / key controls where needed
    -> controlled publishing and retention
    -> minimal audit / monitoring
    -> negative tests across all sinks
```

Đây là **defense in depth**. Các lớp phải giảm những khả năng lỗi khác nhau; hai lớp cùng tin vào một `isAdmin` mutable chưa xác minh không tạo thành hai phòng tuyến độc lập thật sự.

## 23. Fail secure và thứ tự side effect

Hành động nhạy cảm phải xử lý cả **điểm không xác định**, không chỉ ALLOW và DENY.

| Điều kiện | Hành vi cấm | Hành vi phù hợp |
| --- | --- | --- |
| Token không xác minh được | Coi request là internal/trusted | Không tạo verified principal |
| Policy trả `DENY` | Vẫn phát file vì đã cache | Không phát dữ liệu |
| Policy `INDETERMINATE`/timeout | Mặc định ALLOW | Không tạo cấp quyền mới |
| Metadata tenant không có | Tin tenant từ body | Từ chối hoặc lỗi phù hợp |
| Scan/parse thất bại | Công bố input vì processing lỗi | Giữ/quarantine/dọn theo state |
| Storage write chưa commit | Trả URL artifact sẵn sàng | Chưa công bố, retry/reconcile |
| Audit bắt buộc không ghi bền | Im lặng coi như đủ evidence | Tuân policy durability hoặc dừng |
| Worker crash sau ghi ZIP | Để ZIP có URL public | Artifact private và job state đối soát |
| Revoke grant khi cache stale | Dùng ALLOW cũ vô thời hạn | Invalidate/recheck theo policy |
| Cleanup lỗi | Khẳng định đã xóa vĩnh viễn | Retry/alert, outcome chính xác |

### Thứ tự nguy hiểm

```text
1. createSignedUrl(object B1)
2. authorize(user A, B1)
3. if DENY: return 403
```

Response `403` không chứng minh không có capability được tạo hoặc rò qua log/cache ở bước 1.

### Thứ tự đúng về nguyên tắc

```text
1. Verify principal và requested action
2. Load authoritative resource metadata
3. Authorize principal + action + resource + context
4. Validate state, tenant and version
5. Perform narrowly scoped data operation
6. Return only the approved output
7. Record appropriate decision/outcome evidence
```

Các bước 5–7 có thể cần transaction/outbox, streaming semantics hoặc cơ chế đối soát. **Không suy ra** có thể commit atomically giữa DB, object storage, queue và audit sink chỉ vì đặt trong một hàm.

## 24. Kiểm thử đường đi dữ liệu: từ input đến mọi sink

Kiểm thử phải chứng minh không chỉ API từ chối, mà **không có dữ liệu nhạy cảm xuất hiện ở những nơi không được phép**.

### Xây bộ dữ liệu thử

Dùng dữ liệu **giả lập**:

- Tenant A có hóa đơn `A1` và `A2`.
- Tenant B có `B1`.
- User A có quyền đọc/xuất A1 nhưng không có quyền trên B1.
- Auditor C được cấp read-only A1 có expiry.
- Worker W xử lý job J1 chứa A1.
- Hóa đơn A2 ở trạng thái `QUARANTINED`.
- Canary string giả trong input, OCR text, credential giả và SQL parameter.
- Cache, object staging, index, queue/DLQ, log collector, backup và artifact thử nghiệm.

### Ma trận kiểm thử

| ID | Đường và điều kiện | Kết quả kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| F01 | User A upload A1 đúng quyền | Staging private, owner/classification đúng | Metadata, IAM |
| F02 | User A upload với `tenantId=B` tự khai | Không thành object tenant B | DB/storage |
| F03 | File upload oversized/invalid | Từ chối, không công bố; cleanup | API, staging, quota |
| F04 | A đọc A1 | Đúng phiên bản và scope | Bytes, policy, storage |
| F05 | A đọc B1 qua REST | DENY, không bytes/link | API, storage |
| F06 | A đọc B1 qua preview/GraphQL | Không bypass | Route, cache, storage |
| F07 | User A export [A1,B1] | Không có ZIP chứa B1 trái quyền | Artifact bytes |
| F08 | Queue message giả sửa job scope | Worker không tin payload | Job store, reads |
| F09 | Worker W đọc trực tiếp B1 bằng credential máy | IAM từ chối theo scope thiết kế | Storage access/IAM |
| F10 | OCR text A1 được index | Tenant B không tìm thấy snippet A1 | Search results |
| F11 | A2 chưa scan được preview | Không bytes/URL | State + cache |
| F12 | Grant của Auditor C hết hạn | Không truy cập mới theo contract | Grant state, API |
| F13 | Grant bị revoke trước khi hết TTL | Cache/link theo đúng revocation semantics | Cache, API |
| F14 | Policy service timeout | Không tạo share grant/export mới | DB, queue, artifact |
| F15 | Worker crash sau ghi scratch | Không artifact công khai; cleanup pending | Job, staging |
| F16 | Output đã publish rồi scratch cleanup | Artifact riêng tư vẫn dùng đúng | Storage/metadata |
| F17 | Log/trace nhận canary fake token | Không xuất raw canary theo policy | App/proxy/APM/SIEM |
| F18 | SQL error chứa bind value canary | Không lộ tham số qua error/log | ORM/DB log |
| F19 | Cache query A1 rồi B1 | Không reuse dữ liệu/quyền | Cache trace + bytes |
| F20 | Backup/restore vào test | Không mở quyền hoặc sao chép raw data trái policy | Restore exercise |
| F21 | Signed URL lộ vào Referer/log thử nghiệm | Không xuất bearer ngoài đường đã định | Proxy/collector |
| F22 | Egress tới endpoint chưa duyệt | Không gửi payload | Network policy/egress log |
| F23 | Tenant B truy cập audit A | Không thấy actor/resource riêng của A | Audit query |
| F24 | Delete job A retry trễ | Không xóa object generation của job B | Cleanup registry |
| F25 | API trả 403 nhưng side effect đã tạo | Test phải phát hiện và FAIL | Signed URL, queue, DB |
| F26 | Dữ liệu tổng hợp nhóm nhỏ | Không suy luận ngoài mức cho phép theo policy | Output/inference review |
| F27 | Quota bị tấn công | Tenant khác vẫn nằm trong giới hạn chấp nhận | Resource metrics |
| F28 | Key/credential của worker lộ giả lập | Không truy cập tài sản ngoài phạm vi | IAM, rotation drill |

**Kết quả kiểm thử:** `PASS`, `FAIL`, `UNKNOWN` hoặc `NOT_APPLICABLE` có lý do. Không đánh dấu PASS chỉ vì không có log lỗi, hoặc vì một mock `Authorizer` luôn trả DENY.

### Given–When–Then

```text
Given: A là người dùng hợp lệ thuộc tenant A và có quyền đọc A1.
When: A gửi request đọc B1 bằng object ID đã biết.
Then: Không có B1 bytes, preview, signed URL hoặc export artifact.
And: Audit chỉ ghi metadata tối thiểu về quyết định DENY.

Given: Worker W có identity hợp lệ và job J1 chỉ chứa A1.
When: Queue event bị đổi thành yêu cầu đọc B1.
Then: W không dùng credential máy để đọc B1.
And: Job/artifact không chứa dữ liệu B1.

Given: A2 ở trạng thái QUARANTINED.
When: Bất kỳ caller nào yêu cầu preview A2.
Then: Không phục vụ nội dung A2 dù user có quyền owner.

Given: Policy service không thể trả kết quả đáng tin.
When: API thử tạo grant chia sẻ hoặc export mới.
Then: Không tạo dữ liệu đầu ra được phát trái quyền.
And: Thông tin lỗi không chứa raw input/secret.
```

## 25. Test Python minh họa luồng quyền và side effect

### Unit test trên use case

```python
# Pseudocode pytest: exception/fixture phụ thuộc ứng dụng thực.
import pytest


class StorageSpy:
    def __init__(self):
        self.reads = []

    def read_versioned(self, tenant_id, key, expected_version):
        self.reads.append((tenant_id, key, expected_version))
        return b"fake-invoice-bytes"


class AuthorizerStub:
    def __init__(self, decision):
        self.decision = decision

    def decide(self, principal, action, document):
        return self.decision


class AuditSpy:
    def __init__(self):
        self.events = []

    def record(self, event_type, actor_ref, resource_ref, outcome):
        self.events.append((event_type, actor_ref, resource_ref, outcome))


def test_denied_document_never_reads_storage(
    principal_a, repo_with_document_b1
):
    storage = StorageSpy()
    audit = AuditSpy()

    with pytest.raises(NotFoundOrForbidden):
        download_document(
            principal_a,
            "B1",
            repo_with_document_b1,
            AuthorizerStub(Decision.DENY),
            storage,
            audit,
        )

    assert storage.reads == []
    assert all(b"fake-invoice-bytes" not in str(e).encode()
               for e in audit.events)


def test_unknown_policy_does_not_release_data(
    principal_a, repo_with_document_a1
):
    storage = StorageSpy()
    audit = AuditSpy()

    with pytest.raises(NotFoundOrForbidden):
        download_document(
            principal_a,
            "A1",
            repo_with_document_a1,
            AuthorizerStub(Decision.INDETERMINATE),
            storage,
            audit,
        )

    assert storage.reads == []
```

**Giới hạn:** các test dùng stub chưa chứng minh policy thật, IAM thật, chính sách log và các alternate routes. Cần kiểm thử tích hợp với metadata, storage, cache, queue và proxy cấu hình đại diện. Mã trên cũng giả định exception types được định nghĩa trong dự án.

### Canary test xuyên hệ thống

```python
# Pseudocode: canary giả, không sử dụng PII/credential production.
def test_sensitive_canary_not_in_secondary_sinks(
    api, observability, queue_test_store, test_document
):
    canary = "CANARY_PRIVATE_CONTENT_TEST_ONLY_84af"

    api.upload_fake_document(
        test_document,
        body=("fake pdf content " + canary).encode(),
    )

    # Chỉ kiểm tra sink nơi content không được phép xuất hiện;
    # raw staging storage hợp lệ có thể chứa bytes canary.
    for output in observability.capture_app_proxy_trace_logs():
        assert canary not in output

    for message in queue_test_store.sampled_messages():
        assert canary not in message
```

Phân biệt **sink được phép chứa raw data** (private staging đúng scope) với **sink không được phép** (log/queue message chỉ cần reference). Test máy móc yêu cầu canary không xuất hiện ở *bất kỳ đâu* sẽ mâu thuẫn với nhu cầu lưu file hợp lệ.

## 26. Review quyền hạ tầng và chứng cứ phòng vệ chiều sâu

Các bước kiểm thử chỉ ở ứng dụng không đủ nếu credential máy được cấp quyền rộng.

### Ma trận workload–tài sản

| Workload | Phải truy cập | Không được phép | Evidence |
| --- | --- | --- | --- |
| Upload API | Staging write trong scope + metadata | Đọc toàn bộ bucket/export mọi tenant | IAM test |
| OCR worker | Input của job hợp lệ; output index đúng tenant | Secret của signer, bucket backup | IAM + network |
| Export worker | Input job được duyệt, private output | Raw database admin, mọi tenant ngoài scope | IAM + job authz |
| Notification | Recipient metadata tối thiểu và email API | Raw invoice/OCR text nếu không cần | API policy |
| Search API | Index scoped query, metadata cần thiết | Search index của tenant khác | Query authz |
| Grant issuer | Đánh giá scope và ký grant giới hạn | Trả raw signing key, ký payload tùy ý | KMS/signing tests |
| Cleanup worker | Xóa staging đủ điều kiện | Xóa published/backup ngoài scope | Delete IAM |
| Audit collector | Receive event đã lọc | Truy DB raw/secret store tùy ý | IAM + ingestion tests |
| Backup service | Snapshot/restore theo policy | Public sharing hoặc user action | Backup IAM |
| Support operator | Metadata và thao tác hỗ trợ đã duyệt | Truy xuất mọi tenant bằng shared admin account | JIT/approval/audit |

### Bằng chứng cần thu từ đâu?

- **Code:** application guard, dependency injection, interface và exception path.
- **Policy:** IAM, DB role, RLS khi phù hợp, KMS key policy, storage ACL.
- **Deployment:** service identity, secret mount, filesystem UID/GID, network egress, public endpoints.
- **Data:** object owner/classification/version, lineage, job record.
- **Operation:** logs đã lọc, audit, failure alerts, cleanup metrics và retention.
- **Test:** negative path ở API, worker, storage, queue và download.

Khi một lớp có cấu hình không thể quan sát hoặc chưa test, phải ghi **rủi ro chưa được chứng minh**, không suy ra đã an toàn chỉ vì thiết kế trên giấy tốt.

## 27. Quy trình thiết kế đường đi dữ liệu từng bước

1. **Xác định nhiệm vụ được phép.** Sản phẩm cần làm gì, có thật sự cần nhận raw sensitive data không?
2. **Phân loại dữ liệu và bản dẫn xuất.** Ghi owner, tenant, confidentiality/integrity, lifecycle.
3. **Vẽ nguồn và sink.** Bao gồm API, storage, queue, index, log, backup, analytics, external recipient.
4. **Đánh dấu trust boundaries.** Nêu identity và nguồn quyền tại từng cạnh.
5. **Viết invariants.** Không lộ chéo tenant, không công bố chưa duyệt, không log raw secret, fail secure.
6. **Giới hạn quyền và số bản sao.** Data minimization, scoped IAM, API hợp đồng và workload isolation.
7. **Thiết kế bảo vệ khi truyền/lưu.** TLS, key management, storage policy và nơi plaintext tồn tại.
8. **Thiết kế egress có chủ đích.** Quyền chia sẻ, TTL, recipient, URL/capability, third-party scope.
9. **Thiết kế lifecycle.** Tạo, xử lý, version, retain, revoke, delete, backup, retry và cleanup.
10. **Phân tích lỗi/threat model.** Timeout, retry, bypass, parser compromise, cache stale, cross-tenant.
11. **Viết ma trận test và monitoring.** Kiểm tra bytes, artifact, IAM, cache, log, queue và index.
12. **Ghi ADR và người chịu trách nhiệm.** Tradeoff, giới hạn, còn lại rủi ro gì, trigger review lại.

### Khi nào phải cập nhật DFD?

- Thêm một service, SDK, webhook hoặc data processor.
- Thay database, object storage, search index, CDN hoặc nhà cung cấp observability.
- Bật log/trace/debug/backup hoặc đổi retention.
- Thêm trường nhạy cảm, thay classification, thu thập nguồn mới.
- Cho phép chia sẻ liên tenant, export hàng loạt, public link hoặc delegated access.
- Đổi service identity, IAM, key management hoặc cơ chế authz.
- Đưa dữ liệu production sang staging/test hoặc khu vực triển khai mới.

DFD là **tài liệu sống gắn với quyết định kiến trúc**, không phải một sơ đồ vẽ một lần để hoàn tất thủ tục.

## 28. ADR mẫu: đường đi của sensitive data

```yaml
# Tài liệu quyết định minh họa; không phải cấu hình triển khai.
decision_id: ADR-DATA-FLOW-011
title: protect-sensitive-invoice-data-across-lifecycle
status: proposed
assets:
  - original-invoice-pdfs
  - ocr-text-and-search-index
  - private-export-artifacts
  - share-grants-and-credentials
classification:
  default: restricted-customer-data
  derived-data: inherit-until-approved-review
trust_boundaries:
  - untrusted-client-to-api
  - api-to-staging-storage
  - queue-to-worker
  - worker-to-index-and-artifact-storage
  - download-api-to-authorized-recipient
  - data-to-logs-and-backup
invariants:
  - no-cross-tenant-data-or-capability-release
  - no-public-staging-or-unscanned-content
  - no-allow-on-authorization-error
  - no-raw-credential-or-document-body-in-logs
  - every-derived-artifact-has-owner-and-retention
decisions:
  - authorize-principal-action-resource-at-use
  - server-owned-object-id-and-authoritative-metadata
  - workload-identities-with-scoped-iam
  - job-reference-not-raw-payload-in-queue
  - private-by-default-derived-artifacts
  - scoped-expiring-sharing-grants
  - lifecycle-controls-for-cache-staging-index-and-backups
  - audit-with-minimal-fields-and-outcome-semantics
verification:
  - negative-rest-preview-export-and-storage-tests
  - worker-cross-tenant-job-tests
  - cache-index-and-log-canary-tests
  - iam-and-egress-policy-tests
  - revocation-and-retention-tests
residual_risks:
  - already-downloaded-external-copies
  - privileged-runtime-or-operator-compromise
  - eventual-consistency-and-revocation-delay
  - third-party-processor-and-backup-copies
owner: billing-and-security-platform-teams
```

Một ADR chỉ mô tả **quyết định và bằng chứng dự kiến**. Để nghiệm thu, cần so với policy/hạ tầng thật và test các đường đang tồn tại.

## 29. Bài thực hành: thiết kế lại pipeline tài liệu đa tenant

**Bối cảnh:** Một dịch vụ cho doanh nghiệp tải PDF hóa đơn để OCR và xuất báo cáo. API có authn nhưng đọc/ghi file theo `tenantId` do client gửi. Worker nhận raw bytes và `approved=true` trong queue; service account có quyền toàn bucket. OCR text được ghi vào search index dùng chung không kiểm tra tenant khi query. Thumbnail được phục vụ qua CDN với cache key chỉ theo document ID. Logger DEBUG có request body, URL tải dùng bearer query không được lọc khỏi access log. Ban vận hành sao chép production DB sang môi trường staging để xử lý lỗi. ZIP export lưu trong một public bucket và không có expiry.

### Nhiệm vụ

1. **Lập data inventory** của PDF, OCR text, thumbnail, ZIP, grant, job state, log và backup; đánh dấu nhãn nhạy cảm và owner.
2. **Vẽ DFD** gồm client, API, metadata DB, staging, queue, worker, search index, CDN, export, audit và môi trường staging; ghi loại dữ liệu trên từng cạnh.
3. **Khoanh trust boundaries** và xác định nguồn tin cậy cho verified principal, tenant, owner, state, version và action.
4. **Viết ít nhất tám invariants** cho confidentiality, integrity, publication, fail secure, data lineage, audit và lifecycle.
5. **Đề xuất giới hạn dữ liệu**: job message chỉ chứa reference, notification chỉ nhận metadata cần thiết, log chỉ có reason code/IDs.
6. **Thiết kế authorization** cho upload, preview, search, export, share và download, kể cả đường trực tiếp storage.
7. **Đề xuất IAM/workload identity** riêng cho API, OCR worker, export worker, signer, indexer, cleanup và operator.
8. **Thiết kế retention/copy lifecycle** cho staging, preview, ZIP, index, cache, log, backup và staging/test.
9. **Viết ít nhất 12 test âm**, gồm A đọc B, preview cache lẫn tenant, search snippet B, job giả, policy timeout, public ZIP, signed URL lộ log, worker IAM, dữ liệu staging, audit query chéo tenant.
10. **Lập ADR và residual risks**, nêu việc dữ liệu đã tải ra bên ngoài không tự xóa khi grant bị revoke.

### Gợi ý lời giải

- Chỉ dùng **server-owned ID** và metadata có thẩm quyền; không tin tenant/path/approved do client đưa.
- Chia state pipeline thành **private staging → processing → private available → scoped sharing**, không tự chuyển sang public.
- Tách worker/identity/role và giới hạn IAM thực tế; parser xử lý file không đáng tin nên giảm network/secret access.
- Queue chỉ chứa job reference; worker load scope và kiểm tra quyền có hiệu lực theo hợp đồng.
- Search/thumbnail/preview/ZIP là **bản dẫn xuất nhạy cảm** của PDF; mọi đường truy vấn đều phải thực thi authz.
- Giảm raw data trong log, queue, analytics và staging; sử dụng dữ liệu giả/giảm nhạy cảm trong test.
- Có lifecycle riêng cho backup và bản sao đã công bố; không gọi `delete key` là secure erasure.
- Test phải quan sát bytes, storage, DB, queue, cache, index, signed URL và IAM, không chỉ HTTP 403.

## 30. Những hiểu lầm thường gặp

**“Chỉ cần mã hóa database là dữ liệu an toàn.”** Sai. Data flow còn qua memory, queue, cache, index, log, export, người nhận và backup.

**“Dữ liệu đi qua mạng nội bộ nên không cần kiểm tra.”** Sai. Private network không chứng minh workload và quyền trên object.

**“Cứ có mTLS là service được phép đọc mọi tài nguyên.”** Sai. mTLS có thể chứng minh workload caller, nhưng không thay object/action authorization.

**“OCR text hoặc thumbnail không phải dữ liệu gốc nên có thể công khai.”** Sai. Bản dẫn xuất có thể tiết lộ nội dung gốc.

**“Đã xóa object staging thì mọi bản sao biến mất.”** Không chắc: versioning, log, queue, cache, backup và bản người nhận đã tải có semantics riêng.

**“Signed URL là an toàn tuyệt đối vì đã ký.”** Không. Nó có thể là bearer capability, bị chuyển tiếp/log, sống quá lâu hoặc cho phép method/object rộng.

**“Một authz check ở gateway là đủ.”** Không khi worker, preview, storage, CDN hoặc legacy API vẫn có đường trực tiếp.

**“Data lineage tự bảo vệ dữ liệu.”** Không. Nó cho phép truy nguồn/copy; quyền và kiểm soát dữ liệu phải được thực thi.

**“Hash hoặc pseudonymize là dữ liệu đã vô danh.”** Không mặc nhiên. Có thể liên kết hoặc suy luận; cần đánh giá theo bối cảnh.

**“Log event `ALLOW` chứng minh dữ liệu đã đến đúng người.”** Không. Decision và side effect thực tế là hai trạng thái khác nhau.

**“Nếu một feature cần xử lý file thì service đó nên có toàn bộ bucket permission.”** Sai. Nên giới hạn workload/job scope hoặc bổ sung tầng phân quyền phù hợp.

**“Bản tổng hợp luôn an toàn để xuất ra ngoài.”** Không ở tập dữ liệu nhỏ hoặc khi join với nguồn phụ có thể suy luận thông tin cá nhân.

**“Data protection khiến hệ thống không thể cộng tác.”** Không. Thiết kế tốt cho phép chia sẻ có căn cứ, đúng tài nguyên/hành động/người nhận/thời hạn.

## 31. Checklist thiết kế đường đi của sensitive data

- [ ] Đã liệt kê nguồn dữ liệu, data assets, bản dẫn xuất, metadata, secret và bên nhận.
- [ ] Dữ liệu được phân loại theo confidentiality, integrity, privacy, owner/tenant và retention.
- [ ] DFD mô tả **loại dữ liệu trên từng cạnh**, không chỉ tên service và network.
- [ ] Có trust boundaries của client, workload, storage, queue, index, audit, external recipient và backup.
- [ ] Không thu thập hoặc truyền raw data/field ngoài mục đích cần thiết.
- [ ] Client input không tự quyết định tenant, owner, classification, role, key hoặc storage path có thẩm quyền.
- [ ] Identity của human/workload được xác minh đúng issuer/audience/context.
- [ ] Mọi thao tác nhạy cảm kiểm tra principal, action, resource và state; không chỉ xác thực login.
- [ ] Storage/DB/KMS/IAM thực thi least privilege theo resource/action, không chỉ API gọi là “scoped”.
- [ ] Staging, quarantine và output chưa duyệt mặc định private; không có route preview/download bypass.
- [ ] File parser/worker có runtime, network, filesystem và credential scope phù hợp với mức tin cậy input.
- [ ] Bản dẫn xuất OCR, thumbnail, index, ZIP và aggregate được gắn classification/owner hợp lệ.
- [ ] Search và cache phân vùng theo ngữ cảnh quyền, có TTL/invalidation và test xen kẽ tenant.
- [ ] Queue message không chứa raw sensitive data/credential nếu chỉ cần job ID; job scope có nguồn tin cậy.
- [ ] Worker kiểm tra job, actor và permission effective theo hợp đồng, xử lý replay/retry/idempotency.
- [ ] Không có service identity dùng chung có quyền máy toàn tenant nếu không có căn cứ và phòng vệ phù hợp.
- [ ] Kết nối được xác thực/mã hóa phù hợp; nơi plaintext tồn tại và ai giải mã đã được review.
- [ ] Key/certificate/token có owner, scope, expiry/rotation và không được log/chuyển tiếp sai audience.
- [ ] Egress tới client/third party có action, object, recipient, scope, expiry và chính sách thu hồi.
- [ ] Public CDN, URL, attachment, webhook, analytics và export không phát dữ liệu ngoài nhu cầu.
- [ ] Mọi đường log/trace/metrics/exception/SQL không chứa raw credential hoặc nội dung nhạy cảm không cần.
- [ ] Backup, snapshot, replica, index và staging/test có quyền/retention/restoration policy riêng.
- [ ] Dữ liệu tạm và artifact có owner, generation, cleanup/reconciler; không xóa nhầm tài sản đang dùng.
- [ ] Lifecycle phân biệt validity/revocation với physical deletion; không thổi phồng khả năng secure erase.
- [ ] Lỗi authn/authz, policy, scanner, storage, audit hoặc worker không gây fail-open hay phát side effect trái quyền.
- [ ] Có threat model STRIDE/data privacy trên từng cạnh và danh sách rủi ro còn lại.
- [ ] Có test dương cho luồng hợp lệ, test âm cho cross-tenant, bypass, log/copy, expired grant, queue/job giả và lỗi.
- [ ] Test quan sát **bytes, URL, DB, queue, cache, index, storage, IAM và audit**, không chỉ status code.
- [ ] Trường hợp chưa quan sát/test được ghi `UNKNOWN` với owner; không tự đánh dấu PASS.
- [ ] Có ADR và trigger review lại khi thay data schema, third party, storage, SDK, IAM, retention hoặc kiến trúc.

## Kết luận

**Thiết kế đường đi của sensitive data** là thiết kế hệ thống dựa trên **toàn bộ vòng đời và mọi bản sao của dữ liệu nhạy cảm**, từ nơi tiếp nhận đến xử lý, lưu trữ, chia sẻ và xóa. Một đường đi được bảo vệ không chỉ cần TLS hay mã hóa database, mà cần **data inventory, phân loại, DFD với trust boundary, dữ liệu tối thiểu, quyền theo từng action/resource, identity và IAM giới hạn, lineage của bản dẫn xuất, egress có chủ đích và retention/cleanup có kiểm chứng**. Các đường phụ như cache, search index, queue, log, backup và bên thứ ba phải được xem như những điểm lưu/chia sẻ thực sự. Kết hợp **least privilege, secure defaults, fail secure, complete mediation, non-bypassability, minimized sharing, isolation và defense in depth** cùng kiểm thử dương/âm giúp nhận diện điểm sai kiến trúc trước khi triển khai và thu hẹp tác động khi một thành phần bị xâm phạm.
