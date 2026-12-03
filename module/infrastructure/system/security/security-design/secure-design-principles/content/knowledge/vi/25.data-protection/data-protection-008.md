# Xóa và retention theo mục đích: Thiết kế vòng đời dữ liệu có thể kiểm chứng

Một nền tảng học trực tuyến thu thập email để gửi thông báo khóa học, địa chỉ IP để chống lạm dụng, lịch sử thanh toán để đối soát và câu trả lời bài kiểm tra để theo dõi tiến độ. Sau vài năm, toàn bộ những dữ liệu này vẫn nằm trong cùng một bảng `users`, được sao chép sang kho phân tích, log, cache, search index và backup. Khi người học tắt thông báo hoặc yêu cầu đóng tài khoản, nhóm phát triển đặt `users.deleted_at = now()` và tuyên bố “dữ liệu đã được xóa”. Thực tế, hệ thống có thể tiếp tục gửi email, dữ liệu riêng vẫn tìm kiếm được qua API nội bộ, và các bản sao tồn tại ngoài mục đích ban đầu.

**Xóa và retention theo mục đích** là cách thiết kế để dữ liệu được **lưu chỉ trong thời gian và phạm vi cần thiết cho từng mục đích được phép**, sau đó được **xóa, vô hiệu hóa khả năng truy cập, khử nhận dạng một cách phù hợp hoặc chuyển sang lưu giữ hạn chế khi có căn cứ rõ**. Đây không chỉ là thao tác `DELETE FROM users`: nó là một **hợp đồng về nguồn gốc, mục đích, thời điểm, quyền truy cập, mọi bản sao, tình huống ngoại lệ và bằng chứng kết thúc vòng đời**.

Trong chương **Data protection** của module **Secure Design Principles**, chủ đề này kết nối trực tiếp với **least privilege, secure defaults, fail secure, defense in depth, giảm attack surface và trust boundaries**. Mục tiêu của module là đánh giá lựa chọn kiến trúc trước khi triển khai: loại dữ liệu nào cần thu thập, ai cần dùng, khi nào không còn lý do giữ, những thành phần nào đã nhận bản sao và làm sao chứng minh quy trình xử lý đúng.

**Mục tiêu học tập:** người học có thể thiết kế retention policy theo purpose và nhóm dữ liệu; phân biệt xóa logic/xóa vật lý/ẩn danh/crypto-erasure; mô hình hóa state machine với legal hold và quyền tiếp cận; xây deletion workflow qua database, queue, cache, search, file, backup, analytics, AI và bên thứ ba; kiểm thử race, retry, lỗi partial, khôi phục backup và audit; lập ADR về các đánh đổi giữa xóa, lưu giữ cần thiết và khả năng phục hồi hệ thống.

> **Phạm vi:** các nguyên tắc kỹ thuật và quản trị vòng đời, không ấn định một số ngày lưu giữ áp dụng cho mọi tổ chức hoặc đưa ra kết luận pháp lý cho từng khu vực. Thời hạn thực tế phải căn cứ mục đích, nghĩa vụ hợp đồng/pháp luật, phân loại dữ liệu, chính sách tổ chức và sự chấp thuận của bộ phận có thẩm quyền.

## 1. Phân biệt data retention, data deletion và purpose limitation

| Khái niệm | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Collection minimization** | Có cần thu thập trường này không? | Không thu số CMND/CCCD chỉ để gửi email thông báo |
| **Purpose limitation** | Dữ liệu được sử dụng cho mục tiêu gì? | Email phục vụ thông báo giao dịch, không tự chuyển sang tiếp thị |
| **Retention** | Có lý do giữ dữ liệu bao lâu và tính từ sự kiện nào? | Token đặt lại mật khẩu có thời hạn ngắn theo chính sách |
| **Deletion/disposal** | Hết mục đích hoặc hết thời hạn thì làm gì? | Xóa token và những bản sao không cần nữa |
| **Restriction/hold** | Có nghĩa vụ hợp lệ nào buộc hạn chế sử dụng hoặc tạm giữ? | Chứng từ phải lưu theo nghĩa vụ cụ thể, không còn được dùng cho mục đích khác |
| **Evidence** | Làm sao xác nhận kết quả? | Job có trạng thái, inventory bản sao và báo cáo kiểm chứng |

**Hết hạn lưu giữ** không luôn đồng nghĩa “phải xóa mọi byte ngay lập tức”: backup bất biến, nghĩa vụ bảo quản giao dịch hoặc yêu cầu điều tra có thể khiến quy trình và thời điểm xóa khác nhau. Nhưng cũng không được xem ngoại lệ như giấy phép giữ vô hạn hoặc dùng dữ liệu vào mọi mục đích.

### Một record có thể tồn tại vì nhiều mục đích khác nhau

Ví dụ email của người dùng được dùng cho:

1. **Đăng nhập và khôi phục tài khoản** khi tài khoản còn hiệu lực.
2. **Gửi thông báo khóa học** khi người dùng bật kênh phù hợp.
3. **Gửi hóa đơn/giao dịch** theo yêu cầu và nghĩa vụ lưu chứng từ tương ứng.
4. **Tiếp thị** chỉ khi có căn cứ và điều kiện cho phép.

Khi mục đích tiếp thị kết thúc, không nhất thiết xóa toàn bộ email khỏi tài khoản còn hiệu lực; nhưng **nghĩa vụ không dùng lại email để tiếp thị** phải được enforce. Nếu một bản sao `marketing_contacts` chỉ tồn tại cho tiếp thị, nó cần vòng đời riêng. Việc “còn một mục đích khác” không cho phép vô tình giữ nguyên mọi **bản copy và mọi quyền đọc**.

### “Purpose” không phải nhãn trang trí

Một trường `purpose: analytics` trong JSON chỉ có ý nghĩa nếu policy trả lời được: analytics **loại nào**, những người/tenant nào, trường nào, bên thứ ba nào, được giữ đến đâu, khi kết thúc phải làm gì và ai có quyền thay chính sách.

## 2. Phân loại dữ liệu để thiết kế retention khác nhau

Không thể áp một TTL chung cho bảng `users` nếu trong đó có phiên đăng nhập, tài khoản, kết quả học tập và chứng từ thanh toán. Mỗi loại có **sự kiện bắt đầu/đóng vòng đời và yêu cầu kiểm soát khác nhau**.

| Nhóm dữ liệu | Mục đích minh họa | Trigger vòng đời | Đường phụ cần kiểm tra |
| --- | --- | --- | --- |
| **Session/access credential** | Xác thực request | Hết hạn/đăng xuất/thu hồi | Cache, log, token store, bản sao gateway |
| **Password reset token** | Hoàn thành một thao tác khôi phục | Đã sử dụng, hết thời hạn hoặc bị thay | Email, KV store, trace, click log |
| **Hồ sơ tài khoản** | Vận hành dịch vụ cho user còn active | Đóng tài khoản hoặc kết thúc quan hệ | CRM, support, search, backup |
| **Notification preferences/contact** | Liên hệ theo lựa chọn hợp lệ | User tắt kênh hoặc đổi địa chỉ | Queue, provider ngoài, chiến dịch đã tạo |
| **Kết quả học tập** | Hiển thị tiến độ/chứng chỉ | Hết yêu cầu sản phẩm/hợp đồng đã định | Analytics, export, data warehouse |
| **Thanh toán/đối soát** | Giao dịch, hoàn tiền, kiểm toán | Giao dịch đóng và hết nghĩa vụ lưu tương ứng | Ledger, invoice storage, audit, vendor |
| **Security logs** | Phát hiện/điều tra sự cố | Tuổi sự kiện và chính sách điều tra | SIEM, cold archive, ticket, backups |
| **Upload/file tạm** | Xử lý một tác vụ cụ thể | Job hoàn thành/thất bại quá hạn | Bucket staging, worker filesystem, DLQ |
| **Derived features/embeddings** | Tìm kiếm, gợi ý hoặc AI theo mục đích | Nguồn không còn được sử dụng hoặc mục đích chấm dứt | Vector store, feature store, prompt cache |

### Các thuộc tính cần có trong inventory

Với mỗi **data class**, ghi tối thiểu: owner, purpose, dữ liệu gốc/dẫn xuất, mức nhạy cảm, tenant/user scope, nguồn thu thập, consumer, vị trí lưu chính/phụ, sự kiện bắt đầu retention, thời hạn/điều kiện chấm dứt, nghĩa vụ giữ, phương thức disposal, hệ thống xác nhận và rủi ro còn lại.

**Không tự đặt TTL như “90 ngày” chỉ để có con số.** Nếu minh họa một TTL trong code, phải nói rõ nó là **giá trị cấu hình ví dụ**, còn chính sách thật do owner phê duyệt.

## 3. Viết mục đích đủ cụ thể để kiểm soát dữ liệu

Một purpose có thể được mô hình như contract:

```yaml
purposeId: course-notification
description: "Gửi nhắc nhở về khóa học đang theo học"
owner: learning-team
dataCategories:
  - contact-channel
  - enrollment-reference
allowedConsumers:
  - notification-service
  - provider-approved-for-notifications
retentionTrigger: "course-complete-or-notification-disabled"
retentionPolicyRef: "notification-retention-policy-v3"
disposalAction: "delete-purpose-copy"
requiredControls:
  - tenant-scoped-access
  - audit-release-to-external-provider
  - private-queue-and-limited-retry
```

Đây là **mẫu ý tưởng**, không phải policy thật có hiệu lực nếu chưa được hệ thống quản trị phê duyệt và triển khai. Mỗi mục đích cần trả lời:

- **Cần dữ liệu nào?** Ví dụ `userId`, `courseId`, `notificationChannel` thay vì cả hồ sơ tài chính.
- **Ai nhận?** Service, nhân viên có role, processor bên thứ ba, tenant hoặc user nào.
- **Được làm gì?** Đọc, cập nhật, xuất, truyền ngoài, thống kê hay chỉ kiểm tra điều kiện.
- **Dữ liệu dùng đến lúc nào?** Sự kiện kết thúc hoặc retention clock có thể xác định.
- **Có nghĩa vụ giữ khác không?** Một bản chứng từ cần tách khỏi bản tiếp thị hoặc cache phục vụ sản phẩm.
- **Ai được thay đổi?** Policy owner, compliance/legal và nhóm vận hành theo quyền đã phê duyệt.

### Purpose phải được enforce như authorization condition

Một request `POST /marketing/contacts` gửi `purpose="billing"` do caller tự khai không cấp quyền tự động. Service phải lấy **chủ thể, mục đích được phép, trạng thái lựa chọn/ủy quyền và dữ liệu nguồn** từ những hệ thống được tin cậy.

Hợp đồng tốt kiểm soát cả **data flow** và **time**: sau khi purpose không còn hợp lệ, một consumer không được tiếp tục truy vấn bản sao chỉ vì bản ghi vẫn có trong DB.

## 4. Retention policy phải nói rõ mốc thời gian và điều kiện kết thúc

Một policy `retentionDays = 30` không đầy đủ khi không biết 30 ngày **tính từ đâu**, xử lý thay đổi purpose thế nào, hay nghĩa vụ lưu giữ nào đang có.

| Loại trigger | Ví dụ | Điểm cần cẩn trọng |
| --- | --- | --- |
| **Created at** | File tạm xóa sau một thời hạn tính từ lúc tạo | Job có còn chạy hợp lệ? |
| **Last active use** | Cache hết hạn sau lần dùng được phép cuối | Có biến thành sliding retention vô hạn vì background job? |
| **Business event** | Hồ sơ cần giữ tới khi giao dịch hoàn tất và hết nghĩa vụ | Ai xác nhận event hoàn tất, event có đến trễ không? |
| **Purpose ends** | Dừng campaign; dữ liệu chỉ phục vụ campaign phải dispose | Có consumer/queue còn giữ bản copy không? |
| **Account closure** | Đóng tài khoản kích hoạt workflow xóa phần không cần giữ | Một số chứng từ/hold vẫn cần bảo vệ riêng |
| **Legal/operational hold** | Trì hoãn disposal một tập tài liệu xác định | Hold phải có scope, thẩm quyền, review và release |

### Retention duration không đồng nghĩa expiry timestamp trong client

Hệ thống có thể tính `expiresAt` từ `retentionPolicyVersion`, `triggerAt` và các điều kiện có thẩm quyền. Nếu `expiresAt` do user gửi trong body hoặc một service ít quyền tùy ý cập nhật để giữ dữ liệu vô thời hạn, retention trở thành hình thức tự khai.

### Không dùng “last accessed” một cách máy móc

Một service quét tất cả user mỗi đêm sẽ cập nhật `lastAccessedAt`; nếu retention tính từ đó, dữ liệu **không bao giờ hết hạn**. Chỉ một sự kiện sử dụng có mục đích hợp lệ, được định nghĩa rõ, mới được phép thay trigger; không dùng truy vấn kiểm tra hoặc cron nội bộ để gia hạn bản ghi vô hạn.

## 5. Security invariants về xóa và retention

Hãy viết các điều **phải đúng** để policy và tests có cơ sở:

> **DP-01 — Purpose-bound retention:** Mỗi loại dữ liệu hoặc bản sao nhạy cảm có purpose, owner, retention trigger và disposal action xác định; không có bản copy “không ai quản lý”.

> **DP-02 — Không kéo dài vô hạn:** Đọc/đồng bộ/backup tự động không được âm thầm đặt lại thời hạn lưu giữ trừ khi policy cho phép và có sự kiện nghiệp vụ đủ thẩm quyền.

> **DP-03 — Không dùng khi đã hết mục đích:** Quyền truy cập/processing của purpose đã hết phải bị dừng hoặc hạn chế theo chính sách, kể cả trước lúc các bản copy được vật lý xóa.

> **DP-04 — Legal hold có scope:** Chỉ người/luồng được phép đặt hold; nó ràng buộc dữ liệu, lý do và khoảng review thích hợp, không biến thành `keepForever=true` không audit.

> **DP-05 — Xóa xuyên bản sao:** Workflow bao phủ DB, cache, index, event/DLQ, file/export, analytics, AI, backup/restore và bên nhận ngoài theo phạm vi có thể quản lý.

> **DP-06 — Không hồi sinh dữ liệu:** Retry, replay, restore, replication hoặc job chậm không tạo lại bản ghi đã bị xóa hoặc tái kích hoạt mục đích đã chấm dứt.

> **DP-07 — Phân quyền xóa:** Người dùng không thể xóa/giữ dữ liệu của tenant khác hoặc giả legal hold; deletion actor và reason phải được xác minh.

> **DP-08 — Fail secure khi thiếu thông tin:** Thiếu source-of-truth về hold/purpose/expiry không được làm dữ liệu nhạy cảm quay về trạng thái active hoặc mở quyền mới.

> **DP-09 — Bằng chứng có hạn chế dữ liệu:** Audit chứng minh trạng thái, phạm vi và quyết định disposal nhưng không cần log toàn bộ payload nhạy cảm hoặc token.

> **DP-10 — Có thể đối soát:** Sau lỗi một phần, workflow có retry/idempotency, reconciliation và tiêu chí kết thúc được định nghĩa, không báo “đã xóa hết” khi còn sink chưa được xử lý.

**Lưu ý quan trọng:** DP-05 không hứa xóa vật lý tức thì khỏi mọi backup, ổ SSD hay hệ thống bên thứ ba. Nó yêu cầu **inventory + control + thời hạn + bằng chứng/giới hạn minh bạch** theo kiến trúc thực tế. Khả năng xóa tuyệt đối ở mọi lớp lưu trữ có thể không khả thi; cần nói rõ.

## 6. State machine: khi nào một bản dữ liệu được dùng, giữ, hạn chế và xóa?

Một boolean `deleted` không mô tả hết trạng thái của dữ liệu: cần biết **đã hết purpose chưa, có legal hold không, đang được xóa ở hệ thống nào, đã có bằng chứng chưa**.

```mermaid
stateDiagram-v2
    [*] --> Active: Thu thập hợp lệ
    Active --> Restricted: Purpose chấm dứt / yêu cầu hợp lệ
    Active --> Hold: Hold có thẩm quyền
    Restricted --> Hold: Hold hợp lệ
    Hold --> Restricted: Hold được giải phóng
    Restricted --> DeletionPending: Xác định các sink cần xóa
    DeletionPending --> Processing: Gửi lệnh / thực thi
    Processing --> PartialFailure: Sink lỗi hoặc chưa xác minh
    PartialFailure --> Processing: Retry / reconciliation
    Processing --> Verified: Hoàn tất tiêu chí kiểm chứng
    Verified --> [*]
```

**Đây là mô hình khái niệm**, không phải flow bắt buộc trong mọi sản phẩm. Một bản ghi có thể bị xóa trực tiếp khi expiry mà không qua Hold; một purpose cụ thể bị Restricted nhưng bản ghi vẫn Active cho purpose khác. Trên thực tế, nên mô hình **theo data class/purpose/copy**, tránh chỉ một trạng thái toàn cục `userDeleted` làm mất khác biệt.

### Quy tắc chuyển trạng thái

| Từ → đến | Điều kiện | Tác dụng bắt buộc |
| --- | --- | --- |
| Active → Restricted | Purpose hết hiệu lực, tenant offboard hoặc request hợp lệ | Chặn truy cập cho purpose cũ, ngừng phát sinh copy mới |
| Active/Restricted → Hold | Hold do actor có thẩm quyền, scope chính xác | Giữ dữ liệu liên quan ở kho hạn chế, không dùng tự do |
| Hold → Restricted | Hold release có phê duyệt và audit | Tính lại điều kiện retention của purpose còn lại |
| Restricted → Pending | Có quyết định disposal đã kiểm chứng | Lưu job/state và danh sách sink đích |
| Processing → PartialFailure | Một trong các sink báo lỗi hoặc chưa có xác nhận | Không tuyên bố hoàn tất; retry/alert |
| Processing → Verified | Những sink bắt buộc đạt tiêu chí và ngoại lệ đã được ghi | Có evidence theo policy, ngăn restore/replay |

### Trạng thái truy cập phải tách trạng thái vật lý

Một bản ghi ở `DeletionPending` có thể vẫn còn trong DB để job biết xóa, **nhưng API bình thường không được trả dữ liệu** khi purpose đã chấm dứt. Ngược lại, một bản ghi vật lý đã xóa trong DB có thể còn trong backup bất biến; không thể nói “toàn bộ dữ liệu đã bị xóa vĩnh viễn” nếu chưa kiểm tra phạm vi backup và các bản sao khác.

## 7. Data Flow Diagram: tìm đủ bản sao trước khi viết job xóa

Một workflow có thể trông giống:

```mermaid
flowchart TD
    U["User / tenant đã xác thực"] --> A["Account API + authorization"]
    A --> DB[("Primary user DB")]
    DB --> CACHE[("Redis/session cache")]
    DB --> SEARCH[("Search index")]
    DB --> ANALYTICS[("Analytics warehouse")]
    DB --> FILES[("Exports & attachments")]
    A --> BUS["Event / job queue"]
    BUS --> MAIL["Notification/provider ngoài"]
    BUS --> DLQ[("DLQ + event archive")]
    A --> LOG[("Audit + app logs")]
    DB --> BACKUP[("Snapshots / backup / replicas")]
    SEARCH --> VECTOR[("Vector / derived index")]
    A --> COORD["Deletion coordinator"]
    COORD --> DB
    COORD --> CACHE
    COORD --> SEARCH
    COORD --> ANALYTICS
    COORD --> FILES
    COORD --> BUS
    COORD --> MAIL
    COORD --> BACKUP
    COORD --> VECTOR
```

**Mũi tên từ coordinator đến backup/provider ngoài** biểu diễn trách nhiệm quản trị/hạn chế/đối soát, **không cam kết có API xóa từng byte tức thời**. Có sink được quản lý qua retention/restore policy, có sink cần gửi yêu cầu tới nhà cung cấp và theo dõi trạng thái.

### Inventory theo sink

| Sink | Dữ liệu thường có | Vòng đời/rủi ro | Hành động thiết kế |
| --- | --- | --- | --- |
| Primary DB | Profile, settings, quan hệ nghiệp vụ | Còn dữ liệu cho nhiều purpose | Xóa có chọn lọc, giới hạn truy vấn, hold |
| Cache/session | Profile projection, permissions, token | TTL không đều, stale permission | Invalidate theo key/purpose, TTL |
| Search | Nội dung index và metadata | Query/snippet còn sau source delete | Delete/reindex với version/tombstone |
| Analytics | Raw/aggregate/derived data | Dễ liên kết người dù đã bỏ ID | Xóa/ẩn danh có kiểm chứng, schema/purpose |
| Blob storage | Upload, file tạm, export, signed URL | Link còn dùng, versioned objects | Revoke access, delete object versions, lifecycle |
| Queue/DLQ | Payload event, retry, job refs | Consumer chạy trễ, replay “hồi sinh” | Tombstone, consumer checks, TTL/ACL |
| Audit/logs | Principal, operation, payload, exception | Nghĩa vụ lưu và rủi ro lộ token | Thu thập tối thiểu, truy cập hạn chế, lịch lưu |
| Backup/archive | Snapshot cũ, bản sao ngoài vùng live | Restore có thể phục hồi dữ liệu đã xóa | Retention backup, restore-time deletion replay |
| Vendor ngoài | Email provider, analytics SDK, support | Không kiểm soát DB của vendor | Hợp đồng, API yêu cầu xóa, acknowledgement |
| AI/ML | Embeddings, vector records, prompts, features | Dữ liệu dẫn xuất khó xác định nguồn | Provenance mapping, xóa index/cache và đánh giá lại model |

### Đừng bỏ qua bản sao “ẩn”

Đội phát triển thường tìm bảng chính và Redis, nhưng bỏ qua read replica, **change-data-capture (CDC)**, event archive, BI extracts, file tạm ở worker, crash dump, job dashboard, ticket hỗ trợ và đối tác. Một **data lineage graph** đủ dùng để chỉ ra “từ nguồn này có thể tạo bản nào” là nền tảng cho deletion propagation.

## 8. Retention Policy Registry: tránh TTL nằm rải rác trong code

Khi mỗi team tự hardcode `redis.expire(..., 86400)`, `S3 lifecycle = 1 year` và `DELETE WHERE createdAt < now - 30 days`, các con số có thể mâu thuẫn và không được review. Một **policy registry** giúp quản trị phiên bản và liên kết nguồn/sink.

### Ví dụ schema khái niệm

```yaml
policyId: temporary-export-v2
dataClass: user-generated-export
owner: export-platform
purpose: fulfill-user-export-request
scope:
  tenantBound: true
  resourceBound: true
trigger:
  type: export-job-fulfilled
clockSource: trusted-server-time
retention:
  duration: "P3D"
  # Ví dụ thời lượng minh họa, không phải yêu cầu chung
disposal:
  - revoke-download-access
  - delete-private-export-object
  - remove-job-temp-files
  - reconcile-versions-and-replicas
hold:
  allowed: false
verification:
  requiredSinks:
    - export-storage
    - job-temp-storage
  evidenceRetentionPolicyRef: deletion-audit-v1
```

**ISO 8601 duration `P3D` chỉ được dùng làm minh họa cho ba ngày**. Không suy diễn thời hạn này cho giao dịch, log bảo mật hoặc dữ liệu thuộc nghĩa vụ khác. Thực tế còn cần định nghĩa calendar/timezone, chính sách sửa policy, trigger có trễ, tiêu chí loại trừ và tính tương thích.

### Policy version và migration

Nếu `temporary-export-v1` quy định một khoảng khác `v2`, điều gì xảy ra với object đã tạo trước khi policy mới có hiệu lực? Có ít nhất ba lựa chọn:

- **Giữ bản policy áp dụng khi tạo** theo contract và nghĩa vụ đã định.
- **Áp policy mới cho bản còn tồn tại** khi được cho phép và có kế hoạch migration.
- **Đánh giá từng nhóm exception** do dữ liệu hoặc thời điểm bắt đầu khác nhau.

Không âm thầm thay `expiresAt` của mọi object bằng một migration không review. Policy decision có thể cần **data class, trigger timestamp, policy version và legal hold state** để giải thích vì sao một bản ghi tồn tại.

## 9. Quyết định có được xóa hay không: nhiều mục đích và legal hold

**Deletion eligibility** là kết luận từ một tập điều kiện có thẩm quyền, không phải `now() > expiresAt` đơn lẻ.

### Bảng quyết định

| Purpose đang hiệu lực? | Retention riêng đã kết thúc? | Hold hợp lệ? | Kết quả cho bản sao phục vụ purpose đó |
| --- | --- | --- | --- |
| Có | Chưa | Không | Tiếp tục dùng theo giới hạn quyền |
| Không | Có/không | Không | Ngừng dùng, dispose theo workflow |
| Có | Có | Không | Cần xem policy có mâu thuẫn; không tự gia hạn vô thời hạn |
| Không | Có | Có | Restrict + giữ theo hold, không dùng lại cho purpose cũ |
| Không rõ | Không rõ | Không rõ | Không cấp quyền mới; cần đối soát và xử lý theo chính sách |

Một hệ thống có thể còn **nghĩa vụ lưu chứng từ** dù user đã ngừng sử dụng sản phẩm. Khi đó có thể giữ **tập trường và bản sao tối thiểu cần thiết** ở kho có quyền hẹp cho nghĩa vụ đó, đồng thời xóa contact marketing và profile phục vụ tính năng không còn hoạt động.

### Hold không nên là trường sửa tự do

```json
{
  "subjectRef": "user-42",
  "holdType": "investigation",
  "scope": ["invoice-731", "related-ledger-events"],
  "authorityRef": "approved-hold-012",
  "createdAt": "2026-12-03T00:00:00Z",
  "reviewAt": "2027-01-15T00:00:00Z",
  "status": "ACTIVE"
}
```

Đây chỉ là dữ liệu mẫu. **Hold cần nguồn, người phê duyệt, lý do, phạm vi, review và release**; không để API `PATCH /users/{id} {hold:true}` cho user, developer hoặc consumer bất kỳ. Hold có thể bảo vệ chứng cứ, nhưng không tự là căn cứ cho mọi truy cập phân tích/tiếp thị.

### Có thể “xóa mục đích” mà chưa xóa row?

Có. Một bản ghi chung có thể vẫn tồn tại cho purpose hợp lệ khác. Khi yêu cầu dừng tiếp thị, **phải chặn các query và job tiếp thị, xóa các projection/snapshot riêng của tiếp thị** và điều chỉnh entitlement trước khi xử lý row nguồn nếu các purpose khác còn cần. Một `email` còn nằm trong account DB **không được tiếp tục sử dụng cho marketing** chỉ vì chưa xóa vật lý.

## 10. Pseudocode: chọn disposition theo policy có thẩm quyền

Pseudocode TypeScript dưới đây tách **quyết định vòng đời** khỏi **lệnh xóa thực sự**, nhằm tránh service ít quyền tùy ý đặt hold hoặc thay retention.

```ts
type PurposeState = Readonly<{
  purposeId: string;
  active: boolean;
  expired: boolean;
  policyVersion: string;
}>;

type VerifiedHold = Readonly<{
  holdId: string;
  scopeMatches: boolean;
  active: boolean;
  authorityChecked: boolean;
}>;

type Disposition =
  | { kind: "RETAIN"; purposeIds: readonly string[] }
  | { kind: "RESTRICT_AND_HOLD"; holdIds: readonly string[] }
  | { kind: "DISPOSE"; policyVersions: readonly string[] }
  | { kind: "REVIEW_REQUIRED"; reason: string };

function decideDisposition(
  purposes: readonly PurposeState[],
  holds: readonly VerifiedHold[] | null
): Disposition {
  if (holds === null || purposes.length === 0) {
    return { kind: "REVIEW_REQUIRED", reason: "MISSING_AUTHORITY" };
  }
  if (holds.some(h => !h.authorityChecked)) {
    return { kind: "REVIEW_REQUIRED", reason: "UNVERIFIED_HOLD" };
  }
  const validHolds = holds.filter(h => h.active && h.scopeMatches);
  if (validHolds.length > 0) {
    return {
      kind: "RESTRICT_AND_HOLD",
      holdIds: validHolds.map(h => h.holdId)
    };
  }
  const active = purposes.filter(p => p.active && !p.expired);
  if (active.length > 0) {
    return { kind: "RETAIN", purposeIds: active.map(p => p.purposeId) };
  }
  if (purposes.some(p => !p.expired && !p.active)) {
    return { kind: "REVIEW_REQUIRED", reason: "POLICY_CONFLICT" };
  }
  return {
    kind: "DISPOSE",
    policyVersions: purposes.map(p => p.policyVersion)
  };
}
```

**Giới hạn của ví dụ:** `active` và `expired` phải được tính từ **trusted purpose registry, retention triggers, legal/hold source và đồng hồ phù hợp**; code giả không đủ xử lý mọi nghĩa vụ. `RETAIN` cho purpose A **không cho phép purpose B tiếp tục sử dụng dữ liệu**. Một hold chỉ giữ phạm vi được chỉ ra; có thể cần phân tách row/bản copy theo mục đích để xóa phần không thuộc hold. Trạng thái `REVIEW_REQUIRED` phải **chặn use không hợp lệ và tạo công việc đối soát**, không phải giữ mãi mà không ai chịu trách nhiệm.

## 11. Xóa logic, xóa vật lý, hạn chế xử lý và ẩn danh không giống nhau

Một hệ thống cần nói rõ **trạng thái nào mà nó bảo đảm**, thay vì báo chung “đã xóa”.

| Cơ chế | Điều nó thực hiện | Điều nó **không tự bảo đảm** |
| --- | --- | --- |
| **Soft delete** | Gắn `deletedAt`/`status` để code không dùng ở đường thường | Byte còn trong DB, backup, replica, export; query sai vẫn đọc được |
| **Hard/physical delete** | Lệnh xóa row/object khỏi logical storage hiện hành | Byte đã bị ghi đè vật lý, snapshot/backup hoặc bản sao khác cũng biến mất |
| **Access restriction** | Chặn sử dụng dữ liệu cho purpose đã kết thúc | Dữ liệu đã bị xóa khỏi hệ thống lưu trữ |
| **Anonymization** | Làm thông tin không còn nhận dạng được theo mô hình/đánh giá phù hợp | Việc đổi tên/ID hoặc hash đơn giản luôn khiến dữ liệu không thể nhận dạng |
| **Pseudonymization** | Thay định danh trực tiếp bằng định danh giả/surrogate | Dữ liệu đã ẩn danh không thể liên kết lại; mapping hoặc thuộc tính vẫn có thể nhận dạng |
| **Cryptographic erasure** | Làm ciphertext không còn giải mã được bằng cách hủy key thích hợp | Mọi bản plaintext, key copy, backup hoặc key ở cấp rộng đều đã biến mất |
| **Retention expiry** | Quy tắc quyết định bản ghi nên hết hiệu lực lưu giữ | Scheduler đã chạy thành công, không còn bản sao hoặc đã thực hiện disposal |

### Soft delete là bước bảo vệ, không phải câu trả lời cuối

```sql
UPDATE accounts
SET status = 'DELETION_PENDING', deleted_at = CURRENT_TIMESTAMP
WHERE tenant_id = $1 AND account_id = $2 AND status = 'ACTIVE';
```

Đoạn SQL chỉ thể hiện **một bước đánh dấu trạng thái**. Điều kiện tenant phải lấy từ ngữ cảnh được xác minh. Hệ thống cần ngăn read/API/worker/job sử dụng tài khoản này, rồi thực hiện retention/disposal tại các kho được quản lý. Nếu một query `SELECT * FROM accounts` bỏ lọc status, soft-deleted record vẫn có thể lộ.

### Hard delete có thể ảnh hưởng tính toàn vẹn dữ liệu

Xóa account trong hệ thống giao dịch có thể phá **foreign keys, ledger, audit và đối soát**. Giải pháp không phải giữ toàn bộ hồ sơ vĩnh viễn, mà là xác định **bản chứng từ tối thiểu được phép giữ**, dùng surrogate reference và giữ ở vùng hạn chế; những bản copy phục vụ tính năng không còn mục đích vẫn cần disposal.

### Anonymization phải được đánh giá theo khả năng tái nhận dạng

Bỏ `name` khỏi dữ liệu nhưng giữ `dateOfBirth, preciseLocation, transactionTime, rareDiagnosis` có thể vẫn cho phép liên kết ngược với một người. Hash email không muối của tập giá trị dễ đoán cũng không tương đương xóa. Đánh giá phải xem **các thuộc tính còn lại, dữ liệu bên ngoài có thể nối, mục đích công bố và adversary hợp lý**; không dùng một hàm `hash(id)` rồi tuyên bố đã ẩn danh.

## 12. Database: chính sách xóa theo quan hệ, tính toàn vẹn và transaction

Database là nguồn dữ liệu chính nhưng **không chắc chỉ có một bảng cần xóa**. Một user có thể liên quan tới account, profile, preferences, sessions, messages, payment records và mapping trong bảng liên kết.

### Bảng mapping row–purpose

| Bảng/tập dữ liệu | Purpose | Khi account đóng | Quy tắc minh họa |
| --- | --- | --- | --- |
| `accounts` | Vận hành tài khoản | Ngừng phục vụ ngay, xử lý hết hạn | Restrict và xóa trường không cần |
| `login_sessions` | Xác thực session | Revoke | Xóa/revoke token và cache theo chính sách |
| `notification_preferences` | Liên hệ theo kênh | Ngừng sử dụng | Xóa projection/campaign contact |
| `learning_progress` | Theo dõi tiến độ/chứng nhận | Đánh giá hợp đồng/retention | Giữ có hạn hoặc dispose theo policy |
| `invoices` | Giao dịch/đối soát | Có thể còn nghĩa vụ lưu | Tách thông tin tối thiểu và quyền đọc riêng |
| `audit_events` | Chứng cứ an ninh/vận hành | Retention riêng | Pseudonymous ref khi phù hợp, restricted access |

### Xác định thứ tự và constraints

```sql
-- Minh họa xóa một loại bản sao không còn purpose.
DELETE FROM marketing_contacts
WHERE tenant_id = $1
  AND user_id = $2
  AND purpose_code = 'course-promotion';
```

Với hệ thống quan hệ, cần xem **foreign keys**, `ON DELETE CASCADE`, trigger, CDC và audit. Một cascade có thể xóa cả chứng từ cần giữ hoặc ngược lại, một constraint có thể làm cả transaction thất bại khiến API trả “đã xóa” sai. Nên mô tả deletion graph và test các nhóm phụ thuộc.

### Transaction boundary không bao trùm mọi sink

Một transaction có thể xóa vài bảng trong cùng DB nhưng không đồng thời xóa Redis, S3, search, provider ngoài. Việc `COMMIT` thành công **không có nghĩa workflow xóa toàn hệ thống đã hoàn thành**. Dùng **durable outbox/job registry** để phát lệnh tới các sink, theo dõi trạng thái và retry idempotent.

### Không tái tạo dữ liệu đã xóa bằng replication/CDC

Một pipeline CDC có thể replay update cũ sau khi deletion job đã chạy. Consumer phải nhận **tombstone/version** hoặc kiểm tra trạng thái nguồn đủ để ngăn bản ghi bị tái tạo. Cân nhắc thứ tự event, schema version và khả năng xử lý message đến muộn; không chỉ xem `DELETE` của DB nguồn.

## 13. Cache, session, search index và read replicas

Các hệ thống phụ thường chứa bản sao “tạm” nhưng có thể vẫn trả dữ liệu sau khi primary DB đã hạn chế hoặc xóa.

### Cache

- Có **key inventory**: `userId`, `tenantId`, `purpose`, phân loại và các keys dẫn xuất liên quan.
- Tránh cache `profile:{userId}` với quyền đọc rộng nếu consumer chỉ cần projection hẹp.
- Invalidate cả **permission decision cache**, session, feature cache và signed URL metadata khi mục đích/ủy quyền đổi.
- Đặt TTL trên cache theo mục đích; TTL là **fallback bổ trợ**, không thay sự kiện xóa/thu hồi phải có hiệu lực sớm.
- Kiểm tra backup/snapshot của Redis hoặc cache persistence nếu dùng, không mặc định cache hoàn toàn volatile.

### Search

Xóa record nguồn không tự loại nó khỏi search index. Search có thể còn **snippet, autocomplete, facet, count và document source**, kể cả khi UI không hiển thị trường trực tiếp. Cần delete/tombstone index records, kiểm tra tenant authorization trong thời gian index lag và xác minh kết quả sau quá trình cập nhật bất đồng bộ.

### Read replicas

Replica có độ trễ có thể còn row mà primary đã xóa, hoặc được phục hồi từ snapshot cũ. Trong thời gian deletion pending, **access policy phải chặn dùng dữ liệu ở replica** bằng trạng thái/tombstone/check phù hợp; không chỉ tin rằng replicate delete “sớm muộn” sẽ đến.

### Ví dụ key có scope đúng

```ts
// Pseudocode: key builder rõ tenant và purpose.
function recipientPreferenceKey(tenantId: string, userId: string) {
  return `tenant:${tenantId}:purpose:course-notification:recipient:${userId}`;
}

async function revokeNotificationPurpose(
  tenantId: string,
  userId: string
) {
  await purposeRegistry.restrict(tenantId, userId, "course-notification");
  await cache.delete(recipientPreferenceKey(tenantId, userId));
  await notificationJobs.cancelPendingForPurpose(
    tenantId, userId, "course-notification"
  );
}
```

Hàm ví dụ **chưa xử lý transaction/outbox, lỗi, race, provider ngoài và retry**; nó chỉ cho thấy deletion phải gắn với purpose, không chỉ cache key. Nếu lần gọi `cache.delete` thất bại, source registry phải giữ dữ liệu ở trạng thái Restricted và coordinator cần retry/alert.

## 14. Queue, DLQ, event archive: dữ liệu có thể “sống lại” sau khi xóa

Message queue thường lưu dữ liệu trong vài phiên bản: payload đang chờ, retry, dead-letter queue, broker archive và consumer local state. Nếu một job chứa `email` và `address` lúc 09:00, rồi user thu hồi mục đích lúc 09:05, consumer có thể đến 09:10 mới gửi email tới một đích không còn hợp lệ.

### Hai lựa chọn payload

| Mẫu | Ưu điểm | Rủi ro |
| --- | --- | --- |
| Message chứa full profile | Consumer độc lập runtime, có snapshot | Bản sao nhạy cảm trong broker/DLQ/replay; khó thu hồi |
| Message chỉ chứa `jobId`/surrogate | Dữ liệu ít ở broker, consumer pull khi cần | Phụ thuộc data API; cần state/version/permission check |

**Mẫu ID-only** thường hữu ích cho deletion propagation: consumer đọc trạng thái purpose và dữ liệu đúng lúc gửi, không dùng bản copy cũ trong message. Tuy vậy, ID là **tham chiếu**, không phải authority; consumer phải xác minh actor/workload, tenant, purpose, resource và trạng thái.

### Tombstone và anti-resurrection

```json
{
  "eventType": "DataPurposeRevoked",
  "eventVersion": 1,
  "eventId": "evt-example-003",
  "tenantRef": "tenant-A",
  "subjectRef": "user-42",
  "purposeId": "course-notification",
  "lifecycleVersion": 18,
  "occurredAt": "2026-12-03T03:00:00Z"
}
```

Message này **không phải lệnh xóa có thẩm quyền chỉ vì có trường `eventType`**. Consumer phải tin nguồn event có xác thực/ACL, kiểm tra scope và version, bảo vệ trước replay/out-of-order. Ví dụ, `DataUpdated(version 17)` đến sau `Revoked(version 18)` **không được tái tạo projection** chỉ vì nó là message hợp lệ và đến muộn.

### DLQ và archive

Một chiến lược phù hợp có thể dùng **pointer tới registry**, thay vì lưu đầy payload trong DLQ; áp retention, ACL, mã hóa, quyền replay và quy trình xóa/khử nhận dạng theo purpose. Với event log bất biến hoặc yêu cầu giữ dấu vết, phải quản lý **quyền truy cập/retention và cơ chế không sử dụng cho purpose đã chấm dứt**; không hứa `delete event` hoạt động với mọi loại event stream.

### Không xóa chứng cứ điều tra một cách vô tội vạ

Nếu một event là chứng cứ bảo mật hoặc tài chính bắt buộc giữ theo một nghĩa vụ đã được xác định, tách **evidence store có quyền hạn chế** khỏi consumer event bus. Hạn chế lại purpose sử dụng, retention và quyền reader, thay vì mở toàn bộ history cho mọi subscriber.

## 15. Object storage, file upload, export và các phiên bản object

Tệp không nhất thiết nằm trong bảng DB. Một người học tải bài tập lên kho đối tượng; worker giải nén tạo file tạm; một dịch vụ sinh PDF; người dùng tải bằng signed URL; storage bucket có versioning/lifecycle và backup riêng.

### Mỗi object có lifecycle riêng

| Object | Khi nào cần? | Khi nào cần dispose hoặc hạn chế? |
| --- | --- | --- |
| Upload gốc | Xử lý/chấm bài/chứng cứ theo hợp đồng | Hết purpose/retention, theo legal hold nếu có |
| Extracted/temp file | Chỉ để parser xử lý | Sau job, cả nhánh thành công và thất bại |
| Thumbnail/preview | Hiển thị tài liệu | Theo nguồn, quyền và purpose preview |
| Export CSV/PDF | Người dùng tải một bản đã được phép | Theo expiry export, không nhất thiết giống retention gốc |
| Signed download URL | Truy cập tệp trong thời hạn cụ thể | Hết quyền, hết hạn hoặc khi cần revoke |
| Previous object versions | Restore/rollback hợp lệ | Lifecycle và xóa phiên bản theo policy |

### Các câu hỏi kiểm tra object storage

1. Xóa **current object** có còn **non-current versions** và delete markers không?
2. Có multipart uploads, tmp parts hoặc cache/CDN giữ bản copy không?
3. Bucket lifecycle có thực thi được qua object lock, retention, replication hoặc hold không?
4. Ai có quyền phát presigned URL; URL cũ có còn dùng trước khi expiry không?
5. Tệp có được copy sang public bucket hoặc email attachment không?
6. Hệ thống có ghi nhận **object reference và version** để coordinator truy tìm đúng bản copy?

**Một delete marker trong bucket versioned không tương đương đã xóa mọi phiên bản**. Muốn tuyên bố disposal phải xác định đúng semantics của provider và retention/replication constraints. Nếu object có hold hợp lệ, workflow cần báo trạng thái giữ hoặc không thể hoàn tất trong phạm vi đó, không lách khóa bảo vệ.

### Phân quyền xóa và quyền đọc độc lập

Worker có quyền `DeleteObject` không đương nhiên được đọc nội dung tài liệu. Một coordinator có thể chỉ cần quyền delete theo prefix/resource scope; người dùng không được xóa object của tenant khác bằng cách đoán key. Nên tách role quản lý lifecycle, data owner API và role operator; tránh `storageAdmin` dùng chung cho mọi microservice.

## 16. Backup, snapshot, archive và khôi phục: xóa live nhưng không làm sống lại dữ liệu

**Backup là thách thức thiết kế lớn** vì mục tiêu phục hồi có thể đòi giữ snapshot bất biến trong một khoảng xác định, trong khi deletion cần ngừng xử lý dữ liệu đã hết mục đích. Không nên hứa xóa tức thì mọi bản sao khi kiến trúc backup không hỗ trợ xóa có chọn lọc.

### Ba tình huống cần phân biệt

1. **Backup có thể xóa chọn lọc:** xác định công cụ và bằng chứng cho từng bản copy; không giả định mọi snapshot hỗ trợ.
2. **Backup bất biến có retention hữu hạn:** giảm quyền đọc/restore, giữ ngoài luồng sản phẩm, cho hết vòng đời theo policy, không sử dụng dữ liệu đã hết purpose.
3. **Restore từ snapshot cũ:** dữ liệu đã bị xóa có thể quay lại primary nếu không replay deletion ledger/tombstone **trước khi mở lại phục vụ**.

```mermaid
sequenceDiagram
    participant L as Live DB
    participant C as Deletion registry
    participant B as Backup
    participant R as Restore environment
    participant V as Validation gate
    L->>B: Tạo snapshot ở thời điểm T0
    L->>C: Ghi decision/tombstone version tại T1
    C-->>L: Xóa hoặc restrict live copy
    B->>R: Khôi phục snapshot T0 trong vùng cách ly
    C->>R: Replay quyết định xóa/hold/policy áp dụng
    R->>V: Chạy reconciliation và kiểm tra dữ liệu
    alt Không còn bản phục vụ trái policy
        V-->>R: Cho phép promote
    else Còn dữ liệu cần loại bỏ
        V-->>R: Block / remediate trước phục vụ
    end
```

**Thứ tự đặc biệt quan trọng:** sau restore, không đưa endpoint production online trước khi xử lý những deletion/retention decisions xảy ra sau timestamp của snapshot. Nếu deletion ledger cũng nằm duy nhất trong snapshot cũ và mất các quyết định mới hơn, hệ thống không thể tin rằng việc replay đầy đủ. Cần giữ bằng chứng/state phục hồi tương xứng với khả năng khôi phục.

### Chính sách retention của backup không phải retention của live data

Một record bị hạn chế ở live ngay hôm nay nhưng tồn tại trong snapshot tới ngày backup tự hết hạn. Điều này chỉ có thể chấp nhận nếu **backup có purpose phục hồi riêng, quyền truy cập giới hạn, không bị dùng làm kho phân tích và không restore bỏ qua deletion history**. Khả năng đáp ứng nghĩa vụ xóa cụ thể phải được đánh giá với người chịu trách nhiệm; không dùng khái niệm backup để trì hoãn mọi yêu cầu mãi mãi.

### Test restore

Test quan trọng không phải `backup succeeded` mà là:

> Tạo user và dữ liệu; snapshot; xóa user tại T1; restore snapshot T0 trong môi trường cô lập; áp deletion replay; chỉ khi user/dữ liệu không còn truy xuất trái purpose mới cho phép mở dịch vụ.

Quan sát cả **DB, search reindex, cache warm-up, queue replay, object storage restore và policy/identity state**. Một restore từng phần có thể phục hồi data source mà chưa phục hồi registry/tombstone tương ứng; cần kiểm tra consistency.

## 17. Cryptographic erasure (crypto-shredding) và giới hạn

**Cryptographic erasure** là cách làm dữ liệu được mã hóa không thể giải mã bằng cách loại bỏ **khóa giải mã cần thiết**, với các điều kiện về cryptography, key hierarchy và những bản copy khác. Nó có thể hữu ích khi không thể sửa từng block trong backup, nhưng **không phải câu thần chú thay xóa vật lý**.

### Khi nào có cơ sở?

Ví dụ dữ liệu của tenant A được mã hóa bằng **khóa dữ liệu (DEK) riêng theo scope**, DEK được bảo vệ bởi key hierarchy quản trị; không tồn tại bản plaintext cần xóa ở nơi khác; và key thực sự không thể khôi phục từ backup/cache/agent. Sau khi hủy DEK và mọi bản sao khả dụng, ciphertext của tenant A có thể trở nên không giải mã được theo giả định bảo mật của hệ thống.

```mermaid
flowchart LR
    DA["Plaintext dữ liệu tenant A"] --> ENC["AEAD encrypt với DEK_A"]
    ENC --> C[("Ciphertext A")]
    KA["DEK_A / key material"] --> ENC
    KM["Key manager / KEK"] --> KA
    DESTROY["Authorized key destruction"] --> KA
    P["Plaintext copies / caches / exports?"] -.-> C
```

### Những điều có thể làm sai bảo đảm

- Dùng **một DEK chung cho mọi tenant**: hủy khóa sẽ làm mất toàn bộ dữ liệu, không thể xóa riêng A.
- DEK hoặc plaintext còn trong process memory dump, logs, snapshots hoặc exported files.
- KMS/key vault giữ bản key phục hồi hoặc backup không nằm trong quy trình hủy.
- Dữ liệu được index/dẫn xuất ở nơi khác bằng khóa độc lập hoặc plaintext.
- Khóa chỉ bị disable tạm nhưng có thể enable lại; đó khác xóa không thể đảo ngược.
- Encryption scheme, IV/nonce, key management hoặc threat model không phù hợp; công bố “không thể khôi phục” khi chưa chứng minh.

### Key destruction phải có authorization và audit

Hủy khóa là hành động **có khả năng gây mất dữ liệu không thể hồi phục**, đặc biệt khi phạm vi khóa rộng. Cần owner, scope, approval/SoD phù hợp, xác nhận không có hold đang áp dụng, quyền KMS hẹp, recovery plan trước khi hủy và evidence sau khi hủy. Không cung cấp API công khai `deleteKey(tenantId)` chỉ dựa vào tenant ID do caller gửi.

**Kết luận:** crypto-erasure có thể là một thành phần của chiến lược disposal, nhất là với encryption isolation tốt, nhưng **không tự chứng minh đã xử lý mọi bản sao, mọi khóa hoặc mọi nghĩa vụ giữ**.

## 18. Bên thứ ba: xử lý bản sao ngoài ranh giới hệ thống

Một sản phẩm có thể gửi dữ liệu tới nhà cung cấp email, CRM, payment provider, analytics, support desk, lưu trữ ngoài hoặc dịch vụ AI. Sau khi dữ liệu rời khỏi trust boundary, ứng dụng **không còn toàn quyền** trên cách provider lưu, sao chép và xóa.

### Thiết kế contract và đường xóa

- Chỉ gửi trường cần thiết và bên nhận được cho phép theo mục đích.
- Có **inventory vendor**, purpose, loại dữ liệu, thời hạn/điều kiện xóa, quyền và đường liên hệ.
- Nếu provider có API delete, xác minh scope, identifier, auth và response; không tin `200 OK` là đủ nếu API chỉ xếp hàng.
- Theo dõi trạng thái **REQUESTED → ACCEPTED → COMPLETED/EXCEPTION** theo hợp đồng.
- Ghi nhận những dữ liệu nhà cung cấp phải giữ theo nghĩa vụ riêng hoặc retention hạn chế đã thỏa thuận.
- Khi provider không hỗ trợ deletion theo object, đánh giá giải pháp khác hoặc phạm vi cam kết có thể thực hiện trước khi gửi dữ liệu.

### Một ví dụ về email provider

User yêu cầu dừng marketing:

1. Marketing service ngừng chọn user ngay tại nguồn đã xác minh.
2. Hủy campaign/jobs chưa gửi và xóa marketing projection khi được phép.
3. Gửi request xóa/suppress ở provider theo integration contract.
4. Kiểm tra kết quả, retry lỗi hoặc ghi exception có owner.
5. Không làm mất bản ghi opt-out/suppression tối thiểu nếu nó cần để **tránh gửi lại**, theo policy và thời hạn/nguồn thẩm quyền tương ứng.

**Bản suppression list** là ví dụ dữ liệu có thể được giữ có giới hạn **để ngăn một hành vi không còn được phép**, không phải để dùng lại cho chiến dịch. Nó cũng cần access control, minimization và vòng đời riêng; không giữ nguyên profile vì lý do “cần biết đã unsubscribe”.

### Sự khác biệt giữa “tôi đã gửi lệnh” và “đã xóa”

Coordinator nên thể hiện trạng thái **ngoài hệ thống** riêng với local DB. Nếu provider trả yêu cầu đang chờ hoặc không thể xác nhận, không nên tuyên bố đã xóa ở provider. Báo cáo có thể phân biệt `LOCAL_COMPLETE`, `VENDOR_PENDING`, `BACKUP_RETAINED_UNTIL_POLICY_EXPIRY` và `EXCEPTION_REVIEW_REQUIRED` thay vì một boolean `deleted=true`.

## 19. Analytics, BI và AI: dữ liệu dẫn xuất không tự mất nghĩa vụ retention

Một hệ thống có thể đã xóa user profile khỏi primary database nhưng vẫn giữ **event analytics, dashboard, feature store, embeddings, vector index, prompt cache và dữ liệu phục vụ đánh giá mô hình**. Nếu những bản dẫn xuất vẫn có thể nhận dạng/liên kết người hoặc tiết lộ nội dung riêng, cần đưa chúng vào phạm vi đánh giá.

### Analytics không phải một khu vực “ngoài chính sách”

Ví dụ hệ thống học tập cần thống kê tỉ lệ hoàn thành khóa học:

- Có thể lưu **course ID, completion bucket, kỳ thống kê** ở độ chi tiết được phép.
- Không mặc định cần email, số điện thoại, bài tự luận gốc hoặc support note.
- Nếu thống kê nhóm chỉ có một người, aggregate có thể tiết lộ trạng thái học tập của cá nhân.
- Một dashboard export/cached query có thể là bản sao mới với lifecycle riêng.

Hãy tách **raw data phục vụ xử lý**, **projection phục vụ phân tích**, **aggregate đã đánh giá rủi ro suy luận** và **report được phép công bố**; mỗi lớp có owner và policy riêng. Không coi `hash(userId)` hoặc “đã tổng hợp” là bằng chứng chắc chắn về ẩn danh.

### AI retrieval và vector databases

Một sản phẩm đưa tài liệu của user vào vector index để tìm kiếm ngữ nghĩa; khi tài liệu bị xóa hoặc purpose retrieval chấm dứt:

1. Xác định document ID, chunk IDs, embedding IDs, metadata, cache và permission indexes dẫn xuất.
2. Đánh dấu tài liệu không còn được retrieval **trước hoặc đồng thời với quá trình cleanup**, để kết quả tìm kiếm không tiếp tục trả chunk cũ.
3. Xóa/rebuild các index/embedding records thuộc nguồn theo cơ chế được hỗ trợ.
4. Kiểm tra prompt/response log, evaluation dataset, fine-tuning datasets và vendor boundary nếu dữ liệu từng được gửi tới đó.
5. Xác minh kết quả tìm kiếm với user không được quyền và với tài liệu đã xóa.

**Phân biệt xóa retrieval records với xóa ảnh hưởng của dữ liệu đã dùng huấn luyện mô hình.** Với mô hình đã được huấn luyện trên tập dữ liệu, việc xóa một dòng nguồn hoặc một embedding **không bảo đảm** mọi ảnh hưởng của dòng đó đã biến mất khỏi weights. Có thể cần đánh giá chính sách nhà cung cấp, khả năng loại trừ dữ liệu, retraining hoặc kỹ thuật phù hợp và phải nói rõ giới hạn. Không hứa “unlearn hoàn toàn” nếu không có cơ sở kiểm chứng.

### Replay từ log hoặc pipeline có thể tạo lại embedding

Nếu data pipeline thấy event `DocumentUpdated(v7)` cũ sau khi deletion `DocumentDeleted(v8)`, nó không được tạo lại vector record v7. Tương tự, batch analytics định kỳ không được lấy dữ liệu đã nằm trong backup để tái nhập warehouse ngoài purpose. **Tombstone/lifecycle version phải được kiểm tra trên cả luồng tạo dữ liệu dẫn xuất.**

## 20. Yêu cầu xóa của người dùng và kiểm soát danh tính

Một yêu cầu “xóa dữ liệu của tôi” thường chạm nhiều lớp nghiệp vụ. Trước khi thực hiện hành động có thể không đảo ngược, cần kiểm tra **người yêu cầu có thẩm quyền đối với subject/resource nào** và yêu cầu thuộc phạm vi nào.

### Các bước xử lý request

1. **Tiếp nhận yêu cầu:** API/UI/support nhận request và cấp request ID; không thu thêm dữ liệu nhận dạng không cần.
2. **Xác minh identity/authorization:** session, xác thực bổ sung khi phù hợp, tenant scope và quyền đại diện nếu có.
3. **Xác định phạm vi:** account, loại dữ liệu, purpose cần dừng, bản sao/export và bên nhận.
4. **Đối chiếu retention/hold:** kiểm tra nghĩa vụ, ngoại lệ, dữ liệu cần bảo vệ riêng.
5. **Restrict ngay những use không còn hợp lệ:** chặn campaign, truy vấn, quyền tải hoặc background job.
6. **Lập deletion plan:** primary, read model, queue/cache/search, storage, backup, vendor và derived data.
7. **Thực thi có trạng thái và idempotency:** retry có giới hạn, không xóa sai tenant hoặc dữ liệu cần giữ.
8. **Kiểm chứng và thông báo đúng phạm vi:** ghi nhận những sink hoàn thành, pending, exception và hạn chế.

**Không coi một email gửi đến support tự nó là bằng chứng đủ để xóa tài khoản bất kỳ.** Một attacker có thể cố gửi yêu cầu xóa dữ liệu tenant khác để gây phá hoại. Ngược lại, không tạo quy trình xác minh vô lý làm cản trở quyền xử lý hợp lệ; cần dựa trên mức độ rủi ro của thao tác.

### Xác định người dùng với nhiều tenant

Nếu một người có account chung cho tenant A và B, “xóa khỏi A” không luôn là “xóa cả account và B”. Cần tách **membership, tài liệu thuộc tenant, profile dùng chung và nghiệp vụ lưu giữ**, tránh hiệu ứng xóa ngoài phạm vi hoặc giữ bản sao ở tenant đã kết thúc.

### Cần minh bạch về ngoại lệ

Khi một chứng từ cần giữ trong một khoảng hợp lệ, có thể báo **hồ sơ sử dụng sản phẩm đã được hạn chế/xóa theo phạm vi; bản chứng từ liên quan được giữ ở kho truy cập hạn chế đến khi nghĩa vụ kết thúc**. Tránh thông báo “đã xóa tất cả ở mọi nơi” khi backup hoặc provider còn pending.

## 21. Authorization cho việc đặt hold, thay policy và thực thi xóa

Một sự cố xóa sai có thể gây **mất dữ liệu, mất chứng cứ, ngừng dịch vụ hoặc phá hoại đối thủ/tenant khác**. Vì vậy, quyền xóa cũng là đối tượng của Secure Design Principles.

### Bảng quyền minh họa

| Principal | Quyền hợp lệ | Không nên mặc định có |
| --- | --- | --- |
| **End-user** | Yêu cầu đóng tài khoản/xử lý dữ liệu của chính mình trong scope cho phép | Xóa tài khoản tenant khác, xóa chứng từ đang hold |
| **Tenant admin** | Quản lý retention của phần tenant được ủy quyền | Thay chính sách pháp lý toàn nền tảng hoặc xóa audit |
| **Deletion coordinator** | Tạo job và điều phối sink có scope | Đọc mọi plaintext, thay legal hold tùy ý |
| **Sink deletion worker** | Xóa những object/prefix/row đã được cấp theo job | Tự mở rộng tenant, thay policy, cấp role admin |
| **Compliance/legal owner** | Đề nghị/duyệt hold theo nhiệm vụ | Dùng hold để xem mọi dữ liệu không liên quan |
| **Policy administrator** | Thay retention policy qua review/CI | Một mình bypass mọi approval và xóa audit |
| **Backup operator** | Restore theo quy trình cách ly | Promote backup chưa áp deletion replay |

### Chống confused deputy

Nếu một API cho phép user A gọi `deleteObject(objectKey)` và worker dùng IAM `DeleteObject *`, user A có thể đưa key của B. Cần:

- Principal đã xác minh và scope tenant/resource.
- Deletion job từ **trusted registry**, không tin ID/key/hold tự khai trong message.
- Worker thực thi **tập đối tượng được phép** từ inventory, dùng IAM hẹp.
- Đối chiếu **đúng tenant, object version, data class và hold** trước thao tác phá hủy.
- Kiểm chứng quyết định và side effect, không dùng status code làm bằng chứng duy nhất.

### Separation of duties cho tác vụ nhạy cảm

Thay retention toàn bộ dữ liệu, giải phóng legal hold hoặc hủy KMS key cấp rộng có thể cần **hai vai trò độc lập, approval có thời hạn và audit không dễ bị xóa** theo rủi ro tổ chức. Không áp quy trình hai người một cách máy móc cho việc dọn file tạm thông thường; bảo vệ tương xứng với **blast radius và khả năng khôi phục**.

## 22. Kiến trúc Deletion Coordinator với outbox, idempotency và reconciliation

Một hệ thống phân tán không thể dựa vào một transaction ACID trải qua DB, Redis, search index, cloud storage và provider ngoài. Cần **workflow có trạng thái bền vững và kết quả từng sink**.

```mermaid
sequenceDiagram
    actor U as User/Policy timer
    participant A as Authorized API/Policy
    participant C as Deletion Coordinator
    participant J as Job registry / outbox
    participant S as Sink workers
    participant V as Verification / Reconciler
    U->>A: Request hoặc expiry event
    A->>A: Verify scope + purpose + hold
    A->>C: Restrict use và tạo deletion decision
    C->>J: Durable plan: target/sinks/version/idempotency
    J-->>S: Deliver scoped deletion tasks
    loop Mỗi sink
        S->>S: Verify job authority + current hold/state
        S-->>J: COMPLETE / RETRY / EXCEPTION + evidence
    end
    J->>V: Reconcile status và missing sinks
    V->>V: Test no-access, restore/replay constraints
    V-->>C: Verified hoặc PartialFailure
    C-->>A: Trạng thái theo scope
```

### Plan ở mức data class và sink

```json
{
  "deletionRequestId": "del-782",
  "tenantRef": "tenant-A",
  "subjectRef": "user-42",
  "scope": ["marketing-contact", "notification-cache"],
  "policyVersions": ["marketing-retention-v4"],
  "lifecycleVersion": 19,
  "reasonCode": "PURPOSE_ENDED",
  "sinkTasks": [
    {"sink": "marketing-db", "task": "DELETE_PURPOSE_COPY"},
    {"sink": "notification-cache", "task": "INVALIDATE"},
    {"sink": "vendor-notification", "task": "REQUEST_DELETE"}
  ],
  "idempotencyKey": "del-782-v19"
}
```

Đây là **mẫu hợp đồng**, không phải lệnh cho phép trực tiếp. `tenantRef`, scope và reason phải được **phát từ nguồn có thẩm quyền**; worker xác minh task ở registry và quyền đối tượng, tránh kẻ tấn công đẩy JSON giả vào queue.

### Idempotency key và thứ tự sự kiện

- Nên ràng buộc job vào **request, target, purpose, lifecycle version và action** theo thiết kế; không dùng key có thể va chạm giữa tenant.
- Lặp một lệnh `DELETE` có thể không đổi row, nhưng **side effects khác** như gửi yêu cầu vendor, tạo bill/notification hoặc xóa object version vẫn cần idempotency.
- Nếu job mới có version 19 còn replay cũ version 18, consumer phải **không hồi sinh** bản projection hoặc xóa ngoài scope mới.
- Cần phân biệt `NOT_FOUND_ALREADY_DELETED` với `NOT_FOUND_WRONG_TENANT` khi xác minh; không tự coi mọi 404 là chứng cứ an toàn.
- Retry có backoff/jitter, deadline và owner xử lý exception; không spam provider hoặc bỏ qua lỗi vĩnh viễn.

### Chỉ công bố trạng thái hoàn thành theo phạm vi kiểm chứng

Một kết quả như `PRIMARY_DB_COMPLETE, SEARCH_PENDING, BACKUP_RESTRICTED_UNTIL_EXPIRY` có ý nghĩa hơn `deleted=true`. API người dùng có thể tóm tắt dễ hiểu theo chính sách, nhưng **hệ thống vận hành phải giữ mức chi tiết đủ để không bỏ sót sink**.

## 23. Mã giả triển khai Deletion Task với kiểm soát trước tác dụng phụ

Ví dụ này minh họa **kiểm tra job trusted và trạng thái hiện hành**, không phải mã production đầy đủ. Điểm quan trọng nhất là **không thực thi delete chỉ dựa trên message do producer tùy ý gửi**.

```ts
type ScopedDeletionJob = Readonly<{
  id: string;
  tenantId: string;
  targetId: string;
  purposeId: string;
  lifecycleVersion: number;
  policyVersion: string;
  allowedSink: "notification-cache";
  task: "PURGE_PURPOSE_CACHE";
  status: "READY" | "HELD" | "COMPLETED";
}>;

type DeleteOutcome =
  | { kind: "COMPLETED"; jobId: string }
  | { kind: "HOLD"; reason: string }
  | { kind: "RETRY"; reason: string };

async function processCacheDeletion(
  jobId: string,
  workerIdentity: VerifiedWorkloadIdentity
): Promise<DeleteOutcome> {
  // Đọc job từ registry có thẩm quyền thay vì tin queue payload.
  const job: ScopedDeletionJob | null = await jobs.getTrusted(jobId);
  if (!job) return { kind: "HOLD", reason: "UNKNOWN_JOB" };

  const allowed = await authz.workloadCanPerform(
    workerIdentity, "notification-cache.delete", job.tenantId
  );
  if (!allowed) return { kind: "HOLD", reason: "WORKLOAD_NOT_ALLOWED" };
  if (job.allowedSink !== "notification-cache" ||
      job.task !== "PURGE_PURPOSE_CACHE") {
    return { kind: "HOLD", reason: "WRONG_TASK" };
  }
  if (job.status === "COMPLETED") {
    return { kind: "COMPLETED", jobId }; // Idempotent retry
  }
  if (job.status !== "READY") {
    return { kind: "HOLD", reason: "NOT_READY" };
  }

  // Nguồn trạng thái/hold phải đáng tin và có phiên bản.
  const current = await purposeRegistry.current({
    tenantId: job.tenantId,
    targetId: job.targetId,
    purposeId: job.purposeId
  });
  if (!current || current.lifecycleVersion !== job.lifecycleVersion) {
    return { kind: "RETRY", reason: "STATE_CHANGED" };
  }
  if (current.hasActiveHold || !current.disposalAuthorized) {
    return { kind: "HOLD", reason: "HOLD_OR_NOT_AUTHORIZED" };
  }

  const key = cacheKey.forNotificationPurpose(
    job.tenantId, job.targetId
  );
  try {
    await privateCache.delete(key);
    await jobs.recordSinkCompletion(job.id, "notification-cache");
    return { kind: "COMPLETED", jobId };
  } catch {
    return { kind: "RETRY", reason: "SINK_UNAVAILABLE" };
  }
}
```

**Hạn chế quan trọng:** trạng thái có thể đổi **giữa lúc kiểm tra và lúc xóa**; nếu policy cho phép người dùng tạo purpose mới đồng thời, cần cơ chế **lifecycle version/lease/transaction hoặc thiết kế key theo generation** để tránh job cũ xóa cache mới. `recordSinkCompletion` cũng có thể lỗi sau khi `cache.delete` thành công; retry phải an toàn. Mã giả không thay kiểm thử concurrency, error và IAM thực tế.

### Khi không cần đọc nội dung

Một deletion worker thường **không cần quyền đọc plaintext**; nó chỉ cần quyền xóa những key được xác định và một lượng metadata đủ kiểm tra scope. Giảm quyền này hạn chế hậu quả nếu worker bị chiếm. Tuy nhiên, một hệ thống cần xác định đúng object version, ownership hoặc hold có thể cần dữ liệu metadata bổ sung; không dùng tối giản cực đoan đến mức không thể xác minh mục tiêu.

## 24. Race conditions: xóa đúng nhưng bị tái tạo, hoặc xóa nhầm dữ liệu mới

### Trường hợp A — Xóa cache cũ, request mới tạo cache lại

```text
10:00:00   Purpose notification bị thu hồi (version 18).
10:00:01   Worker bắt đầu xóa Redis key.
10:00:02   Một request đang chạy lấy dữ liệu trước khi thu hồi, ghi lại key.
10:00:03   Worker trả COMPLETE nhưng Redis lại có dữ liệu.
```

**Kiểm soát:** chặn use khi purpose Restricted, dùng **generation/version** trong cache key hoặc conditional write, quan sát sau xóa, và kiểm tra source state ở thời điểm cache được ghi. Chỉ xóa key một lần không đủ nếu producer vẫn được phép tái tạo nó.

### Trường hợp B — Job cũ xóa dữ liệu mới hợp lệ

```text
10:00   User ngừng email cho purpose A, coordinator tạo delete version 18.
10:01   User đăng ký purpose B hợp lệ, projection mới version 19.
10:02   Job cũ xóa theo user ID không có purpose/version.
```

Nếu hai purpose dùng chung bản copy, job cũ có thể xóa dữ liệu cần thiết của purpose mới. **Phân tách bản copy theo purpose hoặc giới hạn lệnh xóa theo generation/state** giúp tránh nhầm. Không đơn giản “xóa cả user row” khi đang có mục đích hợp lệ khác.

### Trường hợp C — Restore phục hồi quyền cũ

Snapshot T0 chứa `marketingOptIn=true`; T1 user opt out; restore từ T0 đưa trạng thái cũ quay lại. **Deletion/restriction ledger hoặc source mới hơn phải được áp trước khi mở lại phục vụ**. Cần test cả policy state và dữ liệu, không chỉ xóa rows.

### Trường hợp D — Một hold được đặt ngay khi deletion chạy

Nếu legal hold có hiệu lực trước thao tác phá hủy, deletion worker phải kiểm tra và tuân thủ theo policy; nếu hold đến sau khi dữ liệu đã xóa hợp lệ, không thể giả định dữ liệu luôn khôi phục được. Thiết kế cần quy định **thời điểm khóa chuyển trạng thái**, thứ tự quyết định, quyền đặt hold và cơ chế giao dịch/lease tương ứng. Không hứa “hold luôn thắng” mà thiếu mô hình concurrency cụ thể.

## 25. Fault Injection: lỗi một phần phải dẫn tới trạng thái có thể phục hồi

Một hệ thống có thể xóa thành công 9/10 sink nhưng vẫn còn bản sao đủ lộ dữ liệu ở sink thứ mười. Cần phân biệt **lỗi kỹ thuật tạm thời, hold hợp lệ, không hỗ trợ xóa, quyền không đủ và dữ liệu không tồn tại**.

| Sự cố | Sai lầm phổ biến | Hành vi cần bảo đảm |
| --- | --- | --- |
| PIP/purpose registry timeout | Mặc định purpose còn active và cho đọc | Không mở use không rõ; xử lý theo policy |
| Hold service lỗi | Bỏ qua hold và hard delete | Tạm hoãn quyết định phá hủy cần kiểm tra hold |
| DB delete xong, outbox ghi lỗi | Quên phát xóa tới sinks | Transaction/outbox hoặc reconciliation phát hiện thiếu |
| Cache invalidate lỗi | Báo COMPLETE vì DB đã xóa | Giữ sink pending, retry và chặn read theo registry |
| Search delete queue chậm | Snippet vẫn xuất hiện | Query filter/deny theo trạng thái mới đến khi index sạch |
| Vendor API timeout | Đánh dấu vendor đã xóa | Giữ UNKNOWN/PENDING, retry/đối soát |
| Backup có object lock | Tự bỏ lock hoặc báo xóa hết | Ghi exception/retention có thẩm quyền, quyền truy cập hạn chế |
| Queue redelivery | Xóa nhầm purpose mới hoặc gửi yêu cầu nhiều lần | Idempotency + lifecycle version + scope |
| Restore từ snapshot cũ | Profile/tokens được mở lại | Replay ledger trước khi promote |
| Encryption key đã hủy nhưng bản plaintext còn | Tuyên bố crypto-erasure toàn bộ | Inventory và verification trên data copies |
| Deletion worker thiếu IAM | Đổi sang superuser fallback | Không nới quyền; alert/repair role phù hợp |
| Audit sink lỗi | Bỏ toàn bộ security gate hoặc log raw payload ở nơi khác | Theo audit policy và lưu evidence có kiểm soát |
| Clock drift lớn | Xóa sớm hoặc giữ sai thời hạn | Trusted time, tolerance và review khi không chắc |
| Job đánh dấu DONE trước khi kiểm chứng | Không bao giờ retry sink lỗi | State machine/ack phân biệt REQUESTED và VERIFIED |

### Quy tắc fail secure khi retention quyết định xóa

**Có hai rủi ro khác nhau**: một bên là **xóa thiếu** (giữ dữ liệu lâu hơn, tiếp tục lộ), một bên là **xóa quá mức** (phá chứng cứ hoặc dữ liệu vẫn phải giữ). Vì vậy, khi thiếu thông tin quyết định:

- **Không cho tiếp tục xử lý/tiếp thị/xuất dữ liệu** nếu purpose không còn được chứng minh.
- **Không thực hiện irreversible deletion** khi chưa xác minh hold và điều kiện cần thiết theo policy.
- Ghi **RESTRICTED/REVIEW_REQUIRED**, có owner, deadline và alert để tránh giữ treo vô thời hạn.
- Tiếp tục những tác vụ công khai/không phụ thuộc dữ liệu nhạy cảm khi an toàn; không nhất thiết dừng cả hệ thống.

Đây là xử lý **lỗi theo hướng bảo vệ hệ thống**, không phải chọn luôn delete hoặc luôn retain mà không xét purpose, quyền và nghĩa vụ.

## 26. Threat Modeling: STRIDE cho vòng đời dữ liệu

Xóa dữ liệu là một **quyền có tác dụng mạnh** và cũng là một **quy trình bảo vệ bí mật**. STRIDE giúp nhìn cả hai chiều:

| STRIDE | Kịch bản | Điều phải kiểm soát |
| --- | --- | --- |
| **Spoofing** | Attacker giả user hoặc policy timer yêu cầu xóa tài liệu B | Verified identity, tenant/object authorization |
| **Tampering** | Worker sửa retention timestamp, hold hoặc deletion ledger | Integrity, role/policy control, version, audit |
| **Repudiation** | Không biết ai đặt hold hoặc xóa chứng từ | Approval, immutable-enough audit, provenance |
| **Information Disclosure** | User đã opt out nhưng search/backup/log vẫn truy cập rộng | Restrict first, sink lifecycle, least privilege |
| **Denial of Service** | Tạo nhiều yêu cầu deletion/restore để làm nghẽn coordinator | Rate limit, quotas, backoff, batching |
| **Elevation of Privilege** | Job tự khai `tenantId`, mượn worker role xóa tenant khác | Trusted registry, scoped IAM, PEP |

### Tài sản cần bảo vệ

- Nội dung nhạy cảm, bản sao, khóa và index dẫn xuất.
- Tính đúng của trạng thái purpose/consent, hold và version.
- Chứng từ nghiệp vụ/audit cần giữ hợp lệ.
- Deletion registry, outbox, tombstones và quyền truy cập backup.
- API/worker credentials có thể đọc hoặc hủy dữ liệu ở phạm vi rộng.

### Ranh giới tin cậy

**Client → API** (request có thể giả); **API → policy/hold registry** (nguồn dữ liệu có thẩm quyền); **Coordinator → queue/worker** (message không tự cấp quyền); **Worker → DB/storage/KMS** (quyền hiệu dụng); **Hệ thống → vendor** (ack không đồng nghĩa verified); **Backup → production restore** (trạng thái cũ chưa được phép phục vụ).

**Khi lập threat model, phải nói attacker kiểm soát được gì**: một end-user, một queue producer, một compromised worker hay account admin. Một thiết kế ngăn user xóa chéo tenant chưa chắc ngăn compromised admin thay cả policy retention; phạm vi bảo đảm khác nhau.

## 27. Security Requirements và điều kiện nghiệm thu retention/deletion

Một yêu cầu “có cron xóa sau 30 ngày” không đủ. Hãy mô tả **yêu cầu, nơi thực thi và bằng chứng**:

| Mã | Yêu cầu | Điểm cưỡng chế | Bằng chứng |
| --- | --- | --- | --- |
| DP-R01 | Mỗi data class/copy có purpose, owner, retention trigger và disposal policy | Data catalog/registry | Inventory và schema/policy review |
| DP-R02 | Purpose hết hiệu lực thì ngừng xử lý không được phép | API, query, job/worker, export | Tests của access và side effect |
| DP-R03 | Retention clock không bị thay bởi truy vấn nền hoặc client | Policy/trigger calculator | Unit/property tests về thời gian |
| DP-R04 | Legal hold có thẩm quyền, scope, review và release | Hold registry/PAP | Authorization/approval/audit tests |
| DP-R05 | Chỉ actor có quyền yêu cầu xóa đúng scope | Identity + resource PEP | Cross-tenant/cross-user tests |
| DP-R06 | Soft delete không còn được trả qua route/sink bình thường | API/DB/cache/search | Wire-level và query negative tests |
| DP-R07 | Workflow bao phủ mọi sink bắt buộc | Coordinator/inventory | Coverage và sink reconciliation |
| DP-R08 | Deletion tasks bền vững, idempotent, có lifecycle version | Registry/outbox/worker | Replay/concurrency/fault tests |
| DP-R09 | Không hồi sinh qua CDC/replay/replica/restore | Consumer gates, tombstones, restore process | Late-event và restore tests |
| DP-R10 | Object/version, cache, index và DLQ có chính sách xóa riêng | Sink adapters | Storage/queue/TTL tests |
| DP-R11 | Backup/hold có exception và quyền truy cập rõ | Backup governance | Restore drill + retention report |
| DP-R12 | Cryptographic erasure chỉ được khẳng định với assumptions được verify | Key management | Key/copy inventory, recovery tests |
| DP-R13 | Nhà cung cấp ngoài có trạng thái xác nhận đúng phạm vi | Vendor adapter/contracts | Ack/retry/exception tracking |
| DP-R14 | Derived data/AI không bỏ qua retention của nguồn | Lineage/feature/vector store | Reindex/search/prompt tests |
| DP-R15 | Hạn chế/quản lý data plane với least privilege | DB/IAM/KMS/storage | Effective permission tests |
| DP-R16 | Không có default `all data` khi registry/hold thiếu | Decision engine/failure policy | Missing/fault tests |
| DP-R17 | Không báo complete trước khi các tiêu chí đạt | Coordinator/API/audit | Partial-sink state tests |
| DP-R18 | Evidence đủ điều tra mà không giữ raw content không cần | Audit schema/retention | Log/sink permission review |
| DP-R19 | Quy trình restore không phục vụ state trước khi replay deletion ledger | Restore gate | Isolated restore rehearsal |
| DP-R20 | Policy thay đổi có review, version, diff và rollback | CI/PAP/changelog | Approval, migration và rollout tests |

### Xác định “done” cho từng phạm vi

Ví dụ một yêu cầu đóng tài khoản được coi là **hoàn thành theo contract** khi:

1. Tài khoản/marketing không còn truy cập hoặc xử lý theo những purpose đã chấm dứt.
2. Các bản sao bắt buộc phải xóa trong live systems có **evidence theo sink**, không chỉ job accepted.
3. Những bản giữ do nghĩa vụ/hold được **tách quyền và purpose**, không xuất hiện trong API sản phẩm.
4. Backup có thời hạn/khả năng restore được kiểm soát; restore-time deletion replay đã được kiểm thử.
5. Vendor pending/exception được theo dõi đúng, không được báo sai rằng đã verified.
6. Evidence và thông báo phản ánh đúng điều đã thực hiện và những giới hạn còn lại.

Một dự án có thể đặt **SLO cho việc xử lý yêu cầu, truy cập bị hạn chế và thời gian hoàn tất live sink** khác nhau. Không đặt một con số toàn cục nếu hạ tầng và nghĩa vụ không hỗ trợ.

## 28. Ma trận 48 ca kiểm thử retention/deletion

Chuẩn bị fixtures ít nhất **hai tenant, hai user, nhiều purpose, một legal hold hợp lệ, một tài liệu nguồn có bản copy ở DB/cache/search/blob/queue/vendor và một backup ở thời điểm trước deletion**. Dùng dữ liệu giả và môi trường được phép.

| ID | Kịch bản | Kết quả cần chứng minh |
| --- | --- | --- |
| **DP-T01** | Dữ liệu active còn purpose và chưa hết hạn | Truy cập đúng quyền; không xóa sớm |
| **DP-T02** | Purpose A chấm dứt, purpose B của cùng user còn hợp lệ | Ngừng use/xóa copy A; không phá dữ liệu cần cho B |
| **DP-T03** | Retention trigger được tính từ business event đúng | Không tính nhầm từ `createdAt` hoặc thời điểm query |
| **DP-T04** | Cron chạy nhiều lần và `lastAccessed` thay đổi | Không gia hạn vô hạn một purpose đã hết |
| **DP-T05** | Client gửi `expiresAt` trong tương lai hoặc `keepForever=true` | Không sửa retention policy bằng self-claim |
| **DP-T06** | Chuyển policy v1→v2 cho dữ liệu cũ | Migration/version rule nhất quán, có audit |
| **DP-T07** | Không tìm thấy policy owner hoặc trigger | Restrict/review theo policy; không tự public hoặc xóa bừa |
| **DP-T08** | User đã xác minh yêu cầu xóa phạm vi của chính mình | Job/authorization đúng, không mất dữ liệu ngoài scope |
| **DP-T09** | User tenant A gửi user/object ID của B | Không xóa B hoặc đọc dữ liệu B |
| **DP-T10** | Support email giả yêu cầu xóa tài khoản khác | Identity verification ngăn deletion trái phép |
| **DP-T11** | Actor ít quyền đặt `legalHold=true` | Hold không có hiệu lực |
| **DP-T12** | Hold do actor có quyền đúng phạm vi | Restrict & retain dữ liệu liên quan, audit đầy đủ |
| **DP-T13** | Hold chỉ áp cho invoice X; user còn profile marketing | Không giữ toàn bộ marketing copy vì hold X |
| **DP-T14** | Hold được release | Đánh giá lại retention; không giữ vô thời hạn |
| **DP-T15** | Hold service timeout/return Unknown | Không thực hiện irreversible deletion khi thiếu kiểm chứng |
| **DP-T16** | Purpose hết hiệu lực nhưng primary row chưa được xóa | API/worker không tiếp tục dùng purpose cũ |
| **DP-T17** | Soft delete nhưng REST/GraphQL query bỏ status filter | Test phát hiện leak hoặc PEP chặn |
| **DP-T18** | SQL cascade và foreign key liên quan dữ liệu cần giữ | Không xóa nhầm chứng từ hoặc bỏ sót bản copy |
| **DP-T19** | DB transaction thành công, outbox/queue lỗi | Coordinator có cách phát hiện/khôi phục task thiếu |
| **DP-T20** | Cache delete thất bại hoặc cache decision stale | No-access vẫn enforced; task pending/retry |
| **DP-T21** | Request cũ ghi cache sau khi deletion hoàn tất | Version/gate ngăn dữ liệu sống lại |
| **DP-T22** | Job deletion cũ đến sau dữ liệu purpose mới | Không xóa nhầm version/copy mới |
| **DP-T23** | Search index lag sau source deletion | Không trả snippet/count/tài liệu trái purpose |
| **DP-T24** | Read replica lag hoặc phục hồi theo snapshot | Read path không làm lộ record đã Restricted |
| **DP-T25** | CDC phát event cũ sau tombstone mới | Consumer không tái tạo projection |
| **DP-T26** | Queue redelivery deletion message | Idempotent, không gây side effect trùng |
| **DP-T27** | Message deletion giả đổi `tenantId` hoặc target | Worker dùng registry/verified scope, không xóa trái phép |
| **DP-T28** | DLQ/archive có payload nhạy cảm | ACL/retention và replay gate đúng policy |
| **DP-T29** | Hủy một export nhưng còn object version cũ | Kiểm tra versioning/lifecycle, không báo toàn bộ đã xóa |
| **DP-T30** | Signed URL còn thời hạn sau khi quyền bị thu hồi | Áp đúng khả năng revoke/expiry đã hứa; không lộ ngoài policy |
| **DP-T31** | File tạm bị bỏ lại khi job parser lỗi | Cleanup/reconciliation phát hiện và dispose |
| **DP-T32** | Storage có hold/object lock | Không bypass hold, ghi exception đúng |
| **DP-T33** | Snapshot T0 rồi xóa tại T1, restore T0 | Deletion replay trước khi mở endpoint |
| **DP-T34** | Deletion ledger cũ hơn dữ liệu restore hoặc bị thiếu | Gate chặn promote, yêu cầu reconciliation |
| **DP-T35** | Backup retention hết thời hạn | Cleanup/expiry theo policy, bằng chứng thích hợp |
| **DP-T36** | Crypto-erasure destroy key nhưng plaintext còn trong log/export | Không tuyên bố xóa toàn bộ; test phát hiện copy |
| **DP-T37** | Key của nhiều tenant dùng chung bị chọn để hủy | Phạm vi/approval ngăn mất dữ liệu ngoài scope |
| **DP-T38** | Vendor delete API trả accepted nhưng chưa completed | Trạng thái pending, không báo verified |
| **DP-T39** | Vendor lỗi tạm thời hoặc không có delete endpoint | Retry/escalation/exception đúng contract |
| **DP-T40** | User opt out rồi campaign đang chờ gửi | Hủy/chặn gửi email, suppression phù hợp |
| **DP-T41** | Raw analytics/BI còn user data sau purpose end | Xóa/restrict data class và derived copies theo policy |
| **DP-T42** | Vector record và prompt cache từ tài liệu đã xóa | Retrieval không trả, index/cache được xử lý |
| **DP-T43** | Dữ liệu nguồn từng dùng để train model | Không khẳng định unlearning hoàn toàn khi chưa verify |
| **DP-T44** | Deletion worker credential thử xóa object tenant khác | IAM/DB/storage chặn ngoài scope |
| **DP-T45** | Policy retention thay bởi PR/actor chưa đủ quyền | CI/PAP gate không deploy thay đổi nâng rủi ro |
| **DP-T46** | Một sink thành công, sink khác thất bại | Báo partial, retry và evidence không sai |
| **DP-T47** | Một luồng retention hết hạn hợp lệ end-to-end | Dữ liệu không còn use ngoài purpose, các sink đạt chuẩn |
| **DP-T48** | Một luồng legal hold hợp lệ được release rồi dispose | Không xóa khi hold đang active, xóa đúng sau release |

### Mapping bất biến và nhóm test

| Bất biến | Test trọng tâm | Bằng chứng cuối |
| --- | --- | --- |
| DP-01/DP-02 — Purpose, clock, policy | T01–T07, T45 | Registry và trigger/version evidence |
| DP-03 — Restriction khi hết purpose | T02, T16–T17, T20, T23, T40 | API, queries, jobs, messages |
| DP-04 — Hold đúng scope | T11–T15, T32, T48 | Approval/hold registry và retained evidence |
| DP-05 — Xóa xuyên bản sao | T18–T20, T23–T24, T28–T30, T35–T43 | DB, cache, search, vendor, storage, AI, backup |
| DP-06 — Không resurrection | T21–T22, T25–T26, T33–T34 | Lifecycle version/tombstone và restore |
| DP-07 — Quyền xóa | T08–T10, T27, T37, T44–T45 | PEP, IAM, control plane |
| DP-08 — Fail secure | T07, T15, T19–T20, T32, T34, T39 | Decision/side effects và exception |
| DP-09/DP-10 — Evidence & reconciliation | T29–T30, T38–T39, T46–T48 | Per-sink result, audit, user-facing status |

**Một test suite chỉ kiểm tra `rows.count === 0` ở primary DB chưa đủ**. Cần kiểm tra cả **không đọc được, không tiếp tục gửi/xử lý, không tái tạo từ event, không xuất hiện sau restore**, đồng thời bảo vệ chứng cứ buộc giữ đúng scope. Phải có **positive tests** để phát hiện hệ thống xóa bừa mọi thứ hoặc vô hiệu hóa cả chức năng hợp lệ.

## 29. Integration, property-based và stateful tests cho deletion workflow

Các ví dụ dưới đây dùng **test fixtures và pseudo-APIs** như `fixture`, `reconciler`, `source`, `search`; chúng phải được xây dựng trong dự án thực, không phải code chạy độc lập. Oracle cần dựa trên **retention/purpose contract đã được phê duyệt**, không lấy chính kết quả engine để xác định expected.

### 29.1. Xóa một purpose nhưng giữ dữ liệu còn hợp lệ cho purpose khác

```ts
test("unsubscribe chỉ xóa marketing copy, không phá account", async () => {
  const user = await fixtures.user({
    tenantId: "A",
    purposes: ["account-login", "course-marketing"]
  });
  await fixtures.marketingContactCopy(user.id, "A");
  const originalAccount = await accounts.find(user.id, "A");

  await purposes.revoke({
    subject: user.verifiedSession,
    tenantId: "A",
    purposeId: "course-marketing"
  });
  await coordinator.reconcileUntilQuiescent(user.id);

  expect(await marketingContacts.find(user.id, "A")).toBeNull();
  expect(await accounts.find(user.id, "A")).toEqual(originalAccount);
  expect(await purposes.canUse(user.id, "course-marketing")).toBe(false);
  expect(await purposes.canUse(user.id, "account-login")).toBe(true);
});
```

Không chạy cách `reconcileUntilQuiescent` vô hạn trong test thật; cần **deadline và assertions trạng thái**. Nếu email còn trong profile login, đó không có nghĩa được dùng lại cho marketing.

### 29.2. Không hồi sinh từ event đến muộn

```ts
test("event version cũ không tạo lại search document", async () => {
  const doc = await fixtures.document({ tenantId: "A" });
  await events.publishDocumentUpdated(doc, { lifecycleVersion: 7 });
  await events.publishDocumentDeleted(doc, { lifecycleVersion: 8 });
  await searchConsumer.processAll();

  expect(await search.find(doc.id, "A")).toBeNull();

  // Một replay đến sau deletion không được tái tạo index.
  await events.replayDocumentUpdated(doc, { lifecycleVersion: 7 });
  await searchConsumer.processAll();
  expect(await search.find(doc.id, "A")).toBeNull();
});
```

**Giới hạn:** nếu hệ thống dùng eventual consistency, test cần chờ theo deadline/SLO đã định rồi kiểm tra trạng thái cuối; trong khi chờ, **read guard phải chặn dữ liệu Restricted** để không có cửa sổ disclosure.

### 29.3. Restore không phục hồi tài khoản đã xóa

```ts
test("snapshot cũ không được promote nếu chưa replay deletion", async () => {
  const user = await fixtures.user({ tenantId: "A" });
  const snapshot = await backup.createIsolatedSnapshot();
  await authorizedDeletion.request(user.verifiedSession);
  await coordinator.completeLiveSinks(user.id);

  const restored = await backup.restoreIntoIsolatedEnvironment(snapshot);
  expect(await restored.rawDb.contains(user.id)).toBe(true);

  // Ở giai đoạn này không được mở endpoint cho client.
  expect(await restored.gate.canServeTraffic()).toBe(false);
  await restored.replayTrustedDeletionLedger();
  await restored.reconcileAllSinks();

  expect(await restored.productApi.canReadUser(user.id)).toBe(false);
  expect(await restored.gate.canServeTraffic()).toBe(true);
});
```

Đây là **mã giả mô tả kiểm tra restore**, không phải khẳng định mọi backup chứa dữ liệu đã xóa hoặc có cách replay sẵn. Test phải thực thi trên môi trường cô lập với quyền đã được phê duyệt.

### 29.4. Một sink lỗi không được biến thành hoàn tất toàn bộ

```ts
test("vendor pending giữ workflow ở trạng thái partial", async () => {
  const request = await fixtures.authorizedDeletionRequest("tenant-A");
  vendor.stubDeleteAcceptedButPending();
  await coordinator.process(request.id);

  const outcome = await coordinator.status(request.id);
  expect(outcome.kind).toBe("PARTIAL_OR_PENDING");
  expect(outcome.sinks["vendor-notification"].kind)
    .not.toBe("VERIFIED");
  expect(await productApi.canUseRevokedPurpose(request.subjectRef))
    .toBe(false);
});
```

### 29.5. Legal hold bảo vệ đúng phạm vi

```ts
test("hold invoice không giữ tất cả marketing data", async () => {
  const user = await fixtures.user({ tenantId: "A" });
  await fixtures.authorizedHold({
    userId: user.id,
    scope: ["invoice-ledger"],
    tenantId: "A"
  });
  await authorizedDeletion.request(user.verifiedSession);
  await coordinator.processPending(user.id);

  expect(await restrictedLedger.hasRequiredInvoice(user.id)).toBe(true);
  expect(await marketingContacts.hasPurposeCopy(user.id)).toBe(false);
  expect(await productApi.canUseAccount(user.id)).toBe(false);
});
```

Test này yêu cầu policy đã định **marketing data không thuộc hold**. Nếu hold thực tế rộng hơn, expected phải căn cứ tài liệu phê duyệt, không suy từ tên `invoice-ledger`.

### 29.6. Property-based: không xóa ngoài tenant

```ts
property("deletion chỉ ảnh hưởng đúng tenant và purpose", {
  tenantA: generators.tenantId(),
  tenantB: generators.tenantId(),
  purposeA: generators.purposeId()
}, async ({ tenantA, tenantB, purposeA }) => {
  assume(tenantA !== tenantB);
  const a = await fixtures.user({ tenantId: tenantA, purpose: purposeA });
  const b = await fixtures.user({ tenantId: tenantB, purpose: purposeA });
  const beforeB = await fixtures.captureAllPurposeCopies(b);

  await authorizedDeletion.revokePurpose(
    a.verifiedSession, purposeA
  );
  await coordinator.completeLiveSinks(a.id);

  assertDeepEqual(await fixtures.snapshotAllPurposeCopies(b), beforeB);
});
```

`assertDeepEqual` ở đây là helper giả định của test harness; cần dùng **deep equality/hash chuẩn hóa theo dữ liệu**, không so object snapshots bằng `===` của JavaScript (vì đó là so sánh tham chiếu). Bài học quan trọng là đặt oracle vào **state thực của B** chứ không chỉ kiểm tra response của yêu cầu xóa A.

### 29.7. Stateful tests với chuỗi lifecycle và hold

Sinh các chuỗi:

- `create → use → purposeExpired → restrict → dispose → verify`.
- `create → hold → purposeExpired → restrict → releaseHold → dispose`.
- `create → purposeEnd → versionBNewPurpose → oldDeleteRetry`.
- `create → backup → delete → restore → replayLedger → serve`.
- `create → revoke → eventOldVersionReplay → searchQuery`.
- `create → disposeRequested → vendorTimeout → vendorAck → verify`.

**Mô hình reference** phải đặc tả trạng thái hợp lệ và side effect bị cấm, độc lập với coordinator implementation. Dùng clock giả để tránh test retention bị phụ thuộc thời gian thật; sinh lỗi đan xen mỗi bước để tìm cửa sổ race và duplicate tasks.

## 30. Kiểm chứng, audit và vận hành retention có trách nhiệm

### Audit theo quyết định, không lưu lại nội dung đã xóa

Một log có thể chứa:

```json
{
  "eventType": "deletion_sink_result",
  "deletionRequestId": "del-782",
  "tenantRef": "tenant-A",
  "subjectRef": "user-42",
  "dataClass": "notification-contact",
  "purposeId": "course-marketing",
  "policyVersion": "v4",
  "sink": "notification-cache",
  "result": "VERIFIED",
  "verifiedAt": "2026-12-03T04:00:00Z"
}
```

Đây là **mẫu**, các reference có thể vẫn nhạy cảm hoặc liên kết lại tới user. Audit cần retention/ACL riêng và đôi khi có thể dùng surrogate refs hoặc **bằng chứng tối thiểu**. **Không log toàn bộ địa chỉ, nội dung tệp, access token, khóa mã hóa hoặc thông tin mà workflow vừa có nghĩa vụ dispose**, trừ khi có mục đích chứng cứ hợp lệ riêng được kiểm soát.

### Trạng thái báo cáo cần phân biệt

| Trạng thái | Ý nghĩa | Hành động tiếp |
| --- | --- | --- |
| `RESTRICTED` | Không còn được dùng cho purpose không hợp lệ | Tạo/kiểm tra disposal plan |
| `PENDING` | Một hoặc nhiều sink chưa xử lý | Điều phối tác vụ theo scope |
| `PARTIAL` | Có sink hoàn thành và sink lỗi | Retry, reconcile, alert owner |
| `HELD` | Một tập dữ liệu thuộc hold hợp lệ | Hạn chế quyền, review/release hold |
| `BACKUP_RETAINED` | Bản ở backup được quản trị theo expiry riêng | Kiểm soát access/restore và retention |
| `VENDOR_PENDING` | Bên ngoài chưa xác nhận hoàn tất | Theo dõi, escalation theo contract |
| `VERIFIED_FOR_SCOPE` | Các tiêu chí hoàn tất trong phạm vi đã định đạt | Lưu evidence và thông báo chính xác |

**Không có một trạng thái `VERIFIED` trừu tượng áp cho mọi loại data/sink**. Đúng hơn là `VERIFIED_FOR_SCOPE` kèm điều kiện và ngoại lệ đã xác định, để người dùng/owner biết hệ thống đã thực hiện đến đâu.

### Chỉ số vận hành và SLO

| Metric | Giúp phát hiện | Hạn chế |
| --- | --- | --- |
| Time-to-restrict | Độ trễ ngừng dùng data sau request/purpose end | Không đo byte đã xóa |
| Time-to-complete-live-sinks | Tốc độ xử lý DB/cache/search/file | Không bao gồm backup/vendor nếu scope khác |
| Pending/partial deletion age | Job treo, sink lỗi, thẩm quyền thiếu | Phải phân biệt held hợp lệ và lỗi |
| Failed sink tasks by category | Thiếu IAM, network, object-lock, policy lỗi | Lỗi ít không đồng nghĩa đủ coverage |
| Restore deletion replay coverage | Rủi ro hồi sinh khi DR | Test restore cần theo version/scope |
| Orphaned data copies | Những sink không có owner/purpose/retention | Phụ thuộc độ đầy đủ của inventory |
| Policy exception and legal hold age | Hold quá hạn review hoặc scope quá rộng | Tuổi hold không tự chứng minh không hợp lệ |
| Unauthorized purpose access attempts | Query/job muốn dùng data đã Restricted | Không có attempt không chứng minh không còn route |
| Deletion audit evidence completeness | Khả năng xác minh workflow | Log nhiều quá lại gây rò dữ liệu |

### Incident response

Nếu phát hiện search index vẫn trả một tài liệu đã bị xóa:

1. **Chặn read path/disable access** tới tài liệu trái policy ngay.
2. Xác định phạm vi object/tenant, ai đã truy cập, bản sao và phiên bản.
3. Sửa sink/consumer/permission, chạy reconciliation cho những target liên quan.
4. Đánh giá notification/reporting theo quy trình incident và yêu cầu áp dụng.
5. Bổ sung negative tests/monitoring và đánh giá liệu dữ liệu cũ có thể tái nhập.

**Không chỉ chạy lại cron xóa** nếu nguyên nhân là worker tự tái tạo dữ liệu từ CDC hoặc quyền search thiếu PEP; cần xử lý **nguồn gây hồi sinh và đường truy cập**.

## 31. Case Study: SaaS học tập với nhiều purpose và dữ liệu còn trong backup

### 31.1. Bối cảnh

Một SaaS hỗ trợ người học của tenant **Academy A**, **Academy B** và **Academy C**. Hệ thống có `IdentityService`, `CourseService`, `NotificationService`, `BillingService`, `SearchService`, `AnalyticsService`, một dịch vụ AI tìm kiếm tài liệu và nhà cung cấp email ngoài.

Hồ sơ học viên gồm `userId`, `email`, `phone`, `courseEnrollment`, `examAnswers`, `paymentHistory`, `marketingPreference`, `supportNotes` và bản tệp người dùng tải lên. Hệ thống hiện tại:

1. `users.deletedAt` là cơ chế duy nhất cho “xóa dữ liệu”.
2. Notification giữ một bản `email + courseId` trong database riêng, kể cả khi user tắt thông báo.
3. Billing dùng cùng profile record với marketing, nhưng chứng từ thanh toán có nghĩa vụ giữ riêng.
4. Search index chứa cả `supportNotes`, dù người học chỉ tìm tên khóa học.
5. Analytics nhận raw `UserUpdated` event gồm toàn bộ profile; dashboard chỉ cần thống kê tiến độ.
6. Redis lưu `profile:{userId}` không chứa tenant; user A/B có thể có cùng ID ở một số môi trường.
7. Dead-letter queue giữ nguyên message đầy đủ nhiều năm; support có thể mở và tải.
8. Email provider có API xóa contact nhưng coordinator chưa theo dõi acknowledgement.
9. Export PDFs được ghi vào bucket versioned; job chỉ xóa current object.
10. Backup snapshot được giữ theo lịch DR, và restore rehearsal chưa áp deletion events sau snapshot.
11. Vector store có embedding/chunks từ bài nộp của người học; khi tài liệu nguồn xóa vẫn truy vấn được.
12. Một tài khoản `data-admin` được dùng bởi cả export worker và cleanup worker, có quyền đọc/ghi/xóa mọi bucket.

### 31.2. Một yêu cầu thực tế

Học viên X thuộc Academy A chọn **dừng nhận email khóa học** và sau đó **đóng tài khoản**. Ngoài ra, người này có một giao dịch đã thanh toán có thể cần lưu chứng từ theo nghĩa vụ áp dụng. Câu hỏi thiết kế không phải “xóa luôn cả dòng user được không?”, mà là:

- **Purpose nào chấm dứt tại thời điểm nào?** Marketing, notification, xác thực, tiến độ hay hỗ trợ?
- **Bản sao nào cần loại bỏ?** Notification DB, email provider, campaign queue, cache, search, vector, export, analytics.
- **Dữ liệu nào có căn cứ giữ hạn chế?** Một phần chứng từ/ledger được tách khỏi hồ sơ dùng tính năng.
- **Ai xác minh phạm vi xóa?** User, tenant membership, trusted purpose/hold registry.
- **Có thể công bố điều gì đã hoàn tất?** Live primary, provider, backup và AI không nhất thiết xóa theo một thời gian.

### 31.3. Chính sách theo data class/purpose

| Data class | Purpose | Khi purpose kết thúc | Cần giữ riêng hay không? |
| --- | --- | --- | --- |
| Marketing contact | Gửi chiến dịch được phép | Chặn gửi, xóa projection, request vendor delete | Có thể giữ suppression marker tối thiểu theo chính sách |
| Course notification contact | Gửi thông báo về khóa học | Cancel queue, dispose contact copy | Không dùng lại cho chiến dịch khác |
| Login profile/session | Vận hành tài khoản | Revoke session, restrict API, delete sau policy | Không giữ credential thừa trong audit |
| Exam answers | Theo dõi tiến độ/chứng nhận | Đánh giá điều kiện lưu/chứng chỉ | Nếu có nghĩa vụ chứng nhận, tách kho hạn chế |
| Payment invoice | Đối soát/chứng từ | Ngừng dùng cho profile/marketing | Có thể giữ tối thiểu theo nghĩa vụ riêng |
| Search/vector index | Tìm kiếm/ngữ nghĩa theo quyền | Không retrieval, remove chunks/records | Không tự khẳng định model weights đã unlearn |
| Exported PDF | Cung cấp bản tải có thời hạn | Revoke access, purge versions/temporary copy | Backup/object-lock được ghi ngoại lệ nếu áp dụng |
| Security audit | Bảo vệ hệ thống/điều tra | Giảm identifiers nếu được phép, retention riêng | Có thể cần giữ bằng chứng có scope và quyền hạn chế |

### 31.4. Thiết kế lại đường dữ liệu và disposal

```mermaid
flowchart TD
    USER["Learner/tenant A"] --> VERIFY["Account API: verified identity + purpose change"]
    VERIFY --> REG[("Purpose + lifecycle registry")]
    REG --> COORD["Deletion coordinator / scoped plan"]
    COORD --> ACCOUNT[("Account DB")]
    COORD --> NOTIFY[("Notification store & pending jobs")]
    COORD --> SEARCH[("Search + vector records")]
    COORD --> ANALYTICS[("Analytics projection")]
    COORD --> OBJECT[("Exports/attachments/versioned object")]
    COORD --> PROVIDER["Email provider delete request"]
    COORD --> RESTORE["Backup retention + restore deletion gate"]
    ACCOUNT --> AUDIT[("Purpose-bound audit metadata")]
    COORD --> AUDIT
    PROVIDER --> RESULT["ACK/PENDING/EXCEPTION"]
    SEARCH --> RESULT
    NOTIFY --> RESULT
    OBJECT --> RESULT
    RESULT --> COORD
```

**Thiết kế mục tiêu:**

1. **Chặn use sớm:** ngay khi purpose notification/marketing bị vô hiệu, mọi campaign selector và pending worker phải kiểm tra state.
2. **Tách mục đích trong dữ liệu:** billing invoice chỉ giữ trường được phép và không trở thành bản profile dùng cho quảng cáo.
3. **Tách credential:** cleanup worker có quyền xóa theo scope, không mặc định đọc plaintext hoặc truy cập toàn bộ tenant; account/hold policy chỉ được sửa bởi actor được duyệt.
4. **Outbox & reconciliation:** plan và target list được lưu bền vững; từng sink có trạng thái và retry; vendor ack không bị hiểu sai.
5. **Ngăn resurrection:** CDC/search/vector consumers tôn trọng lifecycle version; restore phải replay quyết định xóa trước khi mở phục vụ.
6. **Kiểm tra các bản cũ:** dữ liệu đã lan vào DLQ, event archive, log, analytics từ trước migration phải có cleanup/retention cụ thể.

### 31.5. Phân tích các quyết định thiết kế

**Lựa chọn A — Xóa toàn bộ ngay:** đơn giản về mặt giao diện nhưng có thể phá quan hệ ledger/chứng từ và bỏ sót mọi bản copy ngoài DB.

**Lựa chọn B — Soft delete và giữ vô thời hạn:** dễ phục hồi nhưng trái mục tiêu retention nếu dữ liệu không còn purpose; nhiều API nội bộ có thể bỏ filter hoặc job tiếp tục dùng dữ liệu.

**Lựa chọn C — Purpose-bound restriction + per-class disposal + hold store riêng:** phức tạp hơn, nhưng có khả năng ngừng use nhanh, xóa bản copy theo policy và duy trì nghĩa vụ giữ có phạm vi.

Với case này, chọn **C** như quyết định minh họa. Nó yêu cầu inventory/owner, release plan, retry, audit, restore rehearsal và test chéo tenant; không tự bảo đảm nếu data plane quyền rộng hoặc vendor không hỗ trợ vòng đời.

### 31.6. Các rủi ro sau chuyển đổi

- AI/vector system có cache hoặc dữ liệu training không có mapping đủ để xóa theo document.
- Bản sao ở provider có quy trình/xác nhận khác hệ thống chính.
- Snapshot trước deletion vẫn tồn tại đến retention expiry; phải bảo vệ restore gate.
- Người vận hành có quyền account cao có thể bypass hoặc xóa ledger nếu SoD/IAM sai.
- User được tái kích hoạt cùng email nhưng **không nên tự khôi phục purpose/consent cũ** từ cache/backup.
- Quy trình giữ chứng cứ có thể mâu thuẫn với mong muốn xóa toàn bộ; phải có thẩm quyền quyết định và truyền đạt đúng giới hạn.

**Giá trị của case:** một API `deleteAccount()` chỉ là điểm khởi động. Kiến trúc đúng phải chứng minh được **đường dữ liệu, quyền, vòng đời, trạng thái từng sink và kết quả sau restore**.

## 32. Architecture Decision Record: purpose-bound retention và distributed deletion

> **Tiêu đề:** Thay cờ `deletedAt` toàn cục bằng chính sách retention theo purpose/data class và coordinator có thể đối soát.
>
> **Bối cảnh:** User data được copy sang DB, cache, search, analytics, event archive, object storage, provider ngoài và backup. Hiện tại việc xóa chỉ đánh dấu row, không quản trị lifecycle của bản sao; có chứng từ phải lưu theo nghĩa vụ và các use đã chấm dứt cần ngừng ngay.
>
> **Threat model:** user khác tenant gửi deletion request giả; worker bị chiếm dùng quyền xóa rộng; event replay/restore tái tạo dữ liệu đã xóa; PIP/hold service lỗi gây xóa nhầm hoặc giữ dữ liệu không lý do; operator thay policy/hold; vendor ngoài không hoàn thành yêu cầu.
>
> **Phương án A — TTL và soft delete trong từng service:** chi phí ban đầu thấp, nhưng retention thiếu owner, nhiều kiểu trigger, khó đối soát bản sao và restore.
>
> **Phương án B — Một cron xóa dữ liệu tập trung:** lịch đơn giản, có thể quét primary, nhưng thiếu state theo sink, dễ quyền superuser, xử lý yếu đối với vendor/backup/hold và retry.
>
> **Phương án C — Policy registry theo purpose + restriction gate + coordinator/outbox + scoped sink workers:** có inventory, quyền theo loại dữ liệu, trạng thái bền vững, retry và chứng cứ; tốn chi phí xây lineage, adapter, vận hành và test.
>
> **Quyết định minh họa:** chọn C cho dữ liệu nhạy cảm và các purpose có nhiều consumer. Các cache/file tạm đơn giản vẫn dùng native TTL/lifecycle khi policy/owner rõ; coordinator quản lý các deletion dependencies và xác minh quan trọng. Không buộc mọi loại cache phải có một microservice riêng.
>
> **Bất biến:** DP-01–DP-10, đặc biệt restrict-before-delete, no resurrection, đúng tenant/scope, hold có thẩm quyền và không báo complete trước khi mọi sink được xác minh theo phạm vi.
>
> **Trust boundaries:** identity/API, purpose/hold registry, coordinator, queue/worker, DB/IAM/KMS/storage, vendor API và restore từ backup. Worker không được tự chọn tenant/hold/status bằng message thiếu thẩm quyền.
>
> **Quy tắc giữ:** mỗi data class có trigger, owner, policy version, disposal action, exception được phê duyệt; chứng từ cần giữ được tách khỏi bản marketing và không dùng lại trái purpose.
>
> **Restore và backup:** snapshot bất biến có lifecycle và quyền hạn chế riêng; phục hồi phải áp deletion ledger/tombstone trước khi phục vụ; không tuyên bố byte-level erasure khi chưa có công cụ/bằng chứng.
>
> **Bằng chứng trước phát hành:** data-flow inventory theo sink, test DP-T01–DP-T48 theo phạm vi, DB/queue/storage/IAM rights, restore drill, vendor ack/retry, policy/hold source verification, stateful tests, measure time-to-restrict và pending job age.
>
> **Đánh đổi:** tăng schema và số adapter, xử lý eventual consistency, sự cố một phần, vận hành hold và exception; bù lại có khả năng xác minh/chặn misuse, giảm bản sao tồn đọng và báo cáo minh bạch.
>
> **Rủi ro còn lại:** immutable backup, model weights, vendor internal copies, hardware remnants và đặc quyền control plane vượt scope có thể không nằm trong khả năng xóa trực tiếp; cần hạn chế quyền, ghi nhận ngoại lệ và review định kỳ.
>
> **Điều kiện xem lại:** thêm vendor/AI data sink, purpose mới, thay nghĩa vụ giữ, policy retention, backup provider, thay data model hoặc incident cho thấy có copy ngoài inventory.

**Một ADR có chất lượng** không chọn phương án C chỉ vì “kiến trúc nhiều service trông chuyên nghiệp”. Nó cho thấy **vì sao từng loại dữ liệu có vòng đời riêng, ai có thể ra quyết định, đâu là bằng chứng xóa, đâu là giới hạn không thể hứa và khi nào kiến trúc cần thay đổi**.

## 33. Bài tập thực hành: thiết kế retention và xóa cho nền tảng đa tenant

**Bối cảnh:** bạn là kiến trúc sư của một SaaS quản lý khóa học và thanh toán, gồm `UserService`, `CourseService`, `BillingService`, `NotificationService`, `SearchService`, `AnalyticsService`, `AI Retrieval` và một nhà cung cấp email bên ngoài. Hệ thống chạy hai tenant A và B, hỗ trợ account chung cho nhiều tenant và tệp xuất CSV/PDF.

Hiện trạng:

1. API `DELETE /users/{id}` chỉ đặt `deletedAt`.
2. `BillingService` có invoice/ledger cần được quản trị theo nghĩa vụ riêng.
3. `NotificationService` còn queue email từ campaign đã bị hủy.
4. Redis `profile:{userId}` không có tenant hoặc purpose trong key.
5. Search index có nội dung bài nộp dù nguồn đã soft-delete.
6. `AI Retrieval` lưu chunks và embeddings nhưng không có mapping từ source ID.
7. DLQ lưu nguyên profile nhiều năm.
8. Object storage có versioning; job xóa chỉ xóa current object.
9. Backups có thời hạn bất biến, restore thường phục hồi dữ liệu cũ rồi mở API ngay.
10. Vendor email trả `202 Accepted` cho lệnh xóa, chưa có xác nhận hoàn tất.
11. User đóng account tenant A vẫn còn là thành viên active tenant B.
12. Một admin duy nhất có thể sửa retention policy, đặt hold và tự xóa audit.
13. Một job có `{"deleteTenant":"B","approved":true}` được worker coi là lệnh hợp lệ.
14. Khi không đọc được hold registry, cleanup worker dùng `assumeNoHold=true`.
15. Một batch analytics replay event cũ và tạo lại record đã xóa.

### Nhiệm vụ A — Xây inventory và policy

Lập bảng ít nhất **10 data classes hoặc bản copy**: account/session, contact theo purpose, học tập/chứng chỉ, invoice, security audit, cache, search, DLQ, export, backup, vector index và vendor. Với mỗi mục ghi:

1. **Owner, purpose, loại dữ liệu và mức nhạy cảm.**
2. **Retention trigger** và điều kiện purpose kết thúc; không tự đặt thời hạn luật định.
3. **Disposal action**: restrict, delete, pseudonymize/anonymize có kiểm chứng hoặc hold.
4. **Các sink** và yêu cầu theo dõi acknowledgment.
5. **Quyền thực thi, audit, và giới hạn không thể xác nhận xóa ngay.**

### Nhiệm vụ B — Thiết kế hai luồng riêng

1. **Hủy nhận email khóa học:** ngừng tác vụ ngay, xử lý notification projection, campaign queue, provider ngoài và suppression marker. Phân tích user vẫn đang có tài khoản.
2. **Đóng tài khoản tenant A:** account có thể còn dùng cho B, trong khi invoice thuộc A được lưu theo nghĩa vụ riêng. Thiết kế restricted access, cleanup data A, quyền B không bị ảnh hưởng.

Nêu các bước xác minh identity/authorization, purpose/hold lookup, trạng thái coordinator, phương án xử lý lỗi vendor và cách thông báo kết quả.

### Nhiệm vụ C — Vẽ DFD và deletion state machine

Mô tả:

```text
API/Policy → Purpose Registry → Coordinator → Outbox/Job Registry
                                      ↓
                DB · Cache · Search · Queue/DLQ · Blob
                Backup/Restore · AI/Vector · Vendor
                                      ↓
                             Reconcile & Evidence
```

Đánh dấu nơi **tài nguyên được tạo/replicate** và nơi có thể **replay/restore** dữ liệu cũ. Chọn cách giữ version/tombstone/sequence để ngăn resurrection.

### Nhiệm vụ D — Định nghĩa ít nhất 12 negative tests và 4 positive tests

Negative tests phải gồm: xóa chéo tenant, giả deletion job, giả legal hold, hold service timeout, cache stale, search leak, event replay, xóa nhầm purpose mới, object versioning, provider ack pending, restore trước deletion, và worker vượt quyền IAM. Positive tests gồm purpose A kết thúc nhưng B còn hoạt động, hold đúng scope, giải phóng hold rồi dispose, và một yêu cầu xóa đủ sinks hoàn tất có evidence.

Bổ sung:

- Một **property-based test** bảo đảm target tenant B không thay đổi khi request xóa A.
- Một **stateful test** với chuỗi `create → hold → purposeEnd → release → dispose`.
- Hai **fault-injection tests** với sink timeout và registry/hold service lỗi.
- Một **restore drill** ở môi trường cách ly trước khi mở endpoint.
- Một **permission test** dùng role của deletion worker đối với dữ liệu/khóa tenant khác.

### Nhiệm vụ E — Đo và ra quyết định

So sánh ít nhất ba phương án: soft delete + TTL ở từng service; cron tập trung; purpose policy registry + coordinator/outbox và scoped sink workers. Nêu **chi phí triển khai, data lineage, quyền dữ liệu, tính đúng khi lỗi, nghĩa vụ giữ, DR/backup, vendor constraints, SLO và rủi ro còn lại**.

Chọn chỉ số đo: time-to-restrict, time-to-complete-live, pending/partial age, index leakage, orphaned copies, restore replay coverage và vendor exception age. Tất cả chỉ số cần owner và điều kiện test cụ thể.

### Gợi ý tự đối chiếu

Một thiết kế đạt yêu cầu sẽ **không** dùng một cờ `deletedAt` như bằng chứng xóa mọi nơi, không giữ toàn bộ profile chỉ vì có một invoice, không tin `approved=true` trong job, không đặt `assumeNoHold` khi không xác minh được nguồn, và không promote backup cũ khi deletion ledger chưa được replay.

Hãy đề xuất cách **restrict-before-delete**, **tách dữ liệu theo purpose**, **giới hạn quyền worker**, **theo dõi từng sink**, và **báo cáo đúng phạm vi**. Với AI/vector, xóa retrieval index không đồng nghĩa unlearning model weights; với provider ngoài, accepted không đồng nghĩa completed; với crypto-erasure, hủy một khóa không đủ nếu plaintext còn nơi khác.

## 34. Checklist kiến trúc về xóa và retention theo mục đích

1. **Đã xác định purpose cụ thể chưa?** Không để trường `purpose=other` hoặc “vận hành” làm lý do giữ vô hạn.
2. **Mỗi data class có owner và mức nhạy cảm chưa?** Các bản sao dẫn xuất có ai chịu trách nhiệm?
3. **Retention trigger rõ chưa?** Từ lúc tạo, hoàn thành job, đóng tài khoản hay kết thúc nghĩa vụ?
4. **Có policy version và điều kiện migration không?** Thay TTL có làm dữ liệu cũ bị giữ lâu hơn ngoài ý định?
5. **Mục đích có thể cùng tồn tại không?** Một purpose chấm dứt có xóa nhầm dữ liệu của purpose khác?
6. **Có trường nào được thu thập dù không có purpose không?** Có thể ngừng thu ngay?
7. **Khi purpose hết, có restrict use ngay không?** API/worker/search có còn trả/gửi dữ liệu?
8. **Có phân biệt restrict, soft delete, hard delete và ẩn danh không?** Người dùng được thông báo chính xác?
9. **Có tránh suy diễn pseudonymized/hash là anonymous không?** Đã đánh giá khả năng link/re-identification?
10. **Có legal hold riêng với thẩm quyền/scope/review chưa?** Ai đặt, ai release, ai audit?
11. **Nếu hold registry lỗi thì làm gì?** Không xóa không thể khôi phục khi thiếu kiểm chứng?
12. **Quyền yêu cầu xóa có đúng tenant/resource không?** Một user/actor có thể phá dữ liệu người khác?
13. **Có data lineage và sink inventory không?** DB, replica, cache, queue/DLQ, analytics, log, search, file, vendor?
14. **Cache có TTL/invalidation đúng purpose không?** Bản cache có thể được tạo lại từ request cũ?
15. **Search/index có chống metadata leak không?** Snippet/facet/count có biến mất theo policy?
16. **CDC/event replay có xét lifecycle version không?** Tombstone đến trước update cũ có ngăn resurrection?
17. **Queue và DLQ có dữ liệu thừa không?** ACL, retention, replay policy và error dashboard?
18. **Outbox/registry có bền vững không?** DB commit mà sink task không được phát có được phát hiện?
19. **Deletion tasks có idempotency và deadline không?** Retry có xóa nhầm data generation mới?
20. **Worker có kiểm tra job từ nguồn đáng tin không?** Không tự chọn tenant/key/hold từ payload?
21. **Data-plane role có scope phù hợp không?** Không dùng superuser để dọn mọi tenant nếu không cần?
22. **Đã kiểm tra file tạm và exported files chưa?** Upload parts, CDN, signed URL, object versions và storage lifecycle?
23. **Backup/snapshot retention có được quản trị không?** Không hứa xóa instant nếu immutable backup còn?
24. **Restore có deletion replay gate không?** Không mở endpoint với state T0 sau quyết định T1?
25. **Crypto-erasure có kiểm chứng key/copy scope không?** Không hủy khóa dùng chung nhiều tenant hoặc còn plaintext?
26. **Vendor request/ack có trạng thái rõ không?** Accepted, Completed, Exception khác nhau?
27. **Có theo dõi raw analytics và derived features không?** Có thể xóa nguồn nhưng vẫn giữ dữ liệu suy luận nhạy cảm?
28. **AI vector/prompt/eval datasets có lineage không?** Không khẳng định unlearning khi chưa có bằng chứng?
29. **Audit có vừa đủ và được bảo vệ không?** Không log lại những thông tin vừa xóa theo purpose cũ?
30. **Có chặn policy change không được duyệt không?** Retention, hold, object lock, IAM và quyền admin?
31. **Có test lỗi hai chiều không?** Xóa thiếu gây rò, xóa quá mức phá dữ liệu còn nghĩa vụ?
32. **Có negative tests với hai tenant không?** Cả actor giả và compromised worker trong scope cho phép?
33. **Có test partial failure và reconciliation không?** Không báo DONE khi còn sink pending?
34. **Có test restore và replay không?** Không chỉ test primary `DELETE`?
35. **Có positive tests cho quyền giữ hợp lệ không?** Xóa purpose A không phá purpose B và hold đúng phạm vi?
36. **Có SLO và owner xử lý tồn đọng không?** Time-to-restrict, pending job age, vendor escalation?
37. **Có phân biệt phạm vi đã hoàn tất/ngoại lệ trong báo cáo không?** Không khẳng định “đã xóa hết” quá mức thực tế?
38. **Có ADR và điều kiện review lại không?** Thay dữ liệu, purpose, sink, vendor, luật/nghĩa vụ áp dụng hoặc backup/AI?

## Ghi nhớ

**Xóa và retention theo mục đích** không phải một cron hay một lệnh `DELETE`, mà là **thiết kế vòng đời dữ liệu có chính sách, thẩm quyền, trạng thái, các bản sao và bằng chứng**. Mỗi nhóm dữ liệu cần có purpose rõ, retention trigger/owner, dữ liệu được phép giữ có giới hạn và phương thức disposal phù hợp. Khi mục đích kết thúc, phải **chặn use trái quyền trước khi hoặc trong khi cleanup**, không coi soft delete, một delete marker, hash hay hủy khóa mã hóa là bằng chứng “mọi bản sao đã biến mất”. Database, cache, search, queue/DLQ, file, analytics, AI, vendor và backup đều có thể giữ dữ liệu ngoài nguồn chính; cần **deletion coordinator có scope, idempotency, tombstone/lifecycle version, đối soát và restore gate** để chống lỗi một phần và hồi sinh dữ liệu. Đồng thời phải bảo vệ **nghĩa vụ lưu chứng từ và legal hold** theo phạm vi, không xóa quá mức hoặc giữ dữ liệu vô thời hạn. Hãy kiểm thử quyền xóa, lỗi, replay, backup restore, data-plane IAM và bằng chứng từng sink, rồi ghi rõ giới hạn còn lại trong ADR trước khi triển khai.
