# Delete message: xóa thông điệp đúng phạm vi và truyền yêu cầu xóa an toàn trong vòng đời dữ liệu

## 1. Delete message là gì?

Trong chương **Data deletion**, cụm từ **Delete message** có hai ngữ nghĩa kỹ thuật dễ bị trộn lẫn:

1. **Xóa bản thân một thông điệp** (message as data): loại bỏ hoặc hạn chế khả năng truy cập tới nội dung chat, email, thông báo, tin nhắn nội bộ, message broker payload, bản đính kèm và các dẫn xuất liên quan khi điều kiện xóa đã thỏa.
2. **Gửi thông điệp yêu cầu/thông báo xóa** (message about deletion): một **deletion command/request/event** giúp các thành phần của hệ thống phối hợp xóa dữ liệu của một đối tượng, ví dụ database, search index, cache, object storage, analytics và các consumer.

Hai nghĩa này liên quan nhưng **không đồng nhất**. Một event **MessageDeletionRequested** không phải bằng chứng message đã được xóa; một API **DELETE /messages/{id}** trả thành công cũng không tự chứng minh dữ liệu đã biến mất khỏi log, bản sao, notification previews, replica hay backup.

**Ví dụ:** người dùng yêu cầu xóa một đoạn hội thoại hết mục đích. Backend phải xác minh ai có quyền xóa, bản ghi có thuộc phạm vi yêu cầu không, có quy định retention hoặc legal hold đang áp dụng không; sau đó hệ thống có thể đánh dấu ẩn/xóa tại nguồn, phát lệnh xóa tới search và cache, xử lý file đính kèm, và ghi trạng thái thực hiện của từng target. Nếu một bản sao nằm ở bên nhận ngoài phạm vi điều khiển, trạng thái phải phản ánh **đã yêu cầu/đã xác nhận/chưa kiểm chứng**, không hứa mọi bản copy đã được xóa.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, chủ đề này liên hệ với **kiểm kê và phân loại dữ liệu, tối thiểu hóa thu thập/xử lý/chia sẻ, masking, retention, xóa dữ liệu và bảo vệ log, backup, dữ liệu kiểm thử**. Xóa message là một tác vụ về **quyền, tính đúng đắn phân tán và bằng chứng vòng đời**, không đơn thuần là một câu lệnh SQL.

> **Nguyên tắc cốt lõi:** Xác định **đúng dữ liệu cần xóa, đúng người có quyền yêu cầu, đúng điều kiện retention**, rồi thực thi **xóa hoặc hạn chế truy cập tại từng nơi dữ liệu thực sự tồn tại**, với kết quả rõ ràng, không phát tán thêm plaintext trong quá trình xóa.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **business message, deletion request, deletion command, deletion event, tombstone, acknowledgment**.
2. Phân biệt **hide, archive, soft delete, logical delete, hard delete, purge, cryptographic erasure** và giới hạn thực tế.
3. Thiết kế **message inventory và deletion scope** cho content, attachments, thread, recipients, cache, broker, search, analytics, backup.
4. Kiểm tra **actor, tenant, owner, participant, purpose, retention, legal hold và system authority** trước khi xóa.
5. Xây luồng **request → authorize → policy evaluate → record intent → execute per target → reconcile → audit**.
6. Thiết kế **idempotent delete command**, transactional outbox/inbox, state machine, retry và dead-letter handling.
7. Hiểu **Kafka tombstone/log compaction**, queue acknowledgment, replay và sự khác biệt giữa **logical visibility** và **physical erasure**.
8. Bảo vệ **metadata xóa, logging, key management, backup restore và downstream recipients**.
9. Viết ví dụ **YAML, JSON, SQL, Java/Spring Boot, Mermaid và Gherkin** cho bài toán xóa message.
10. Kiểm chứng bằng **negative tests, coverage metrics, case study và checklist vận hành**.

## 2. Phân loại message và đối tượng có thể bị xóa

**Message** là một đối tượng dữ liệu có thể xuất hiện ở nhiều tầng. Không được giả định xóa một row sẽ tự xóa mọi biểu diễn khác.

| Message type | Nội dung và nơi có thể tồn tại | Ý nghĩa xóa cần làm rõ |
| --- | --- | --- |
| **Chat/direct message** | Text, sender, recipient, thread, media, reactions, edit history. | Xóa cho người gửi, xóa cho mọi participant, hay xóa ở backend khi đủ điều kiện? |
| **Support ticket message** | Hội thoại khách–agent, nội dung tự do, tệp đính kèm, audit/case history. | Điều kiện giữ hồ sơ hỗ trợ và quyền truy cập sau khi đóng case. |
| **Email** | Hộp thư nguồn và đích, SMTP relay, gateway, archive, recipient local copies. | Xóa ở server nguồn khác hoàn toàn với xóa email đã phát ra ngoài. |
| **Push/SMS notification** | Payload gửi provider, template, device preview, gateway logs. | Xóa nội dung ứng dụng không thể xóa chắc chắn notification đã tới thiết bị. |
| **Event broker message** | Topic/queue, consumer offsets, DLQ, retry, materialized views. | Chặn phát lại, hết retention, xử lý derived records và tombstone. |
| **Audit/security event** | Metadata truy cập, action, correlation, retention. | Không xóa tùy tiện bằng quyền xóa chat; retention/evidence độc lập. |
| **Exported transcript** | CSV/PDF, object storage, downloads, printer, partner portal. | Bản xuất là copy có lifecycle và trách nhiệm riêng. |
| **Index/preview/summary** | Search snippet, embedding, notification preview, AI-generated summary. | Derived content có thể chứa dữ liệu từ message đã xóa. |
| **Message deletion command** | Control plane/outbox/topic/inbox. | Không nên chứa raw message body, chỉ scope/ref đủ để thực thi. |
| **Deletion audit/receipt** | Quyết định, target outcomes và timestamp. | Giữ metadata tối thiểu theo policy, không giữ nội dung bị xóa. |

### Dữ liệu ngoài body vẫn có thể nhạy cảm

**Sender/recipient identifiers, thời điểm liên hệ, địa điểm, group membership, message length, subject, file name, reaction history và correlation ID** có thể tiết lộ quan hệ/hành vi. Không chỉ xóa **body** rồi tuyên bố toàn bộ thông điệp đã được loại bỏ nếu metadata và preview vẫn có khả năng nhận diện.

### Message của hệ thống khác message nghiệp vụ

Một event **DELETE_REQUESTED** có thể cần tồn tại lâu hơn nội dung message bị xóa để **ngăn resurrection khi restore**. Nhưng event kiểm soát này vẫn phải có **retention tối thiểu có căn cứ, access control và không chứa plaintext**; không biến ledger xóa thành một bản sao PII mới vô thời hạn.

## 3. Delete, hide, archive, soft delete và purge khác nhau thế nào?

| Hành động | Tác động | Điều chưa được chứng minh |
| --- | --- | --- |
| **Hide for me** | Không còn hiển thị trong UI của một người. | Backend hoặc người nhận khác đã xóa. |
| **Remove from conversation view** | Loại khỏi một timeline/thread. | File attachment, search index và edit history bị xóa. |
| **Archive** | Chuyển khỏi luồng hoạt động thường ngày. | Data đã bị erasure; retention đã kết thúc. |
| **Mask/redact response** | Che hoặc loại nội dung khỏi bản hiển thị/phát hành. | Bản gốc trong kho còn tồn tại không. |
| **Soft delete** | Đặt flag/trạng thái, thường giữ bytes để undo/retention. | Physical delete đã xảy ra. |
| **Logical delete/tombstone** | Báo một key/object không còn hợp lệ ở view/query/consumer. | Log segments/replica/backup đã purge. |
| **Hard delete** | Xóa row/object khỏi một target vật lý/quản lý. | Mọi target, backup, export cũng đã xóa. |
| **Purge** | Loại dữ liệu khỏi phạm vi storage theo một quy trình có độ bao phủ xác định. | External/downloaded copies có thể nằm ngoài tầm kiểm soát. |
| **Crypto-erasure** | Làm dữ liệu không thể giải mã nếu điều kiện key scope và copy được đáp ứng. | Không có plaintext copy, shared-key impact hoặc bản key khác. |
| **Revoke access** | Chặn các lần đọc/tải mới theo permission/grant. | Dữ liệu trước đó recipient đã tải bị thu hồi. |

### Từ ngữ trong UI phải phản ánh đúng semantics

Nếu UI hiển thị **“Xóa với tôi”**, backend không nên ghi nhận trạng thái **“erased for all”**. Nếu feature **“Xóa với mọi người”** chỉ ẩn nội dung trên client do hệ thống không thể xác minh bản offline, phải giải thích đúng phạm vi kiểm soát, không hứa xóa trên mọi thiết bị/bản sao.

### Soft delete là trạng thái, không phải kết quả cuối

Soft delete có thể cần cho một khoảng **undo** hoặc giữ theo nghĩa vụ, nhưng khi retention kết thúc, phải có **purge pipeline** cho bản ghi, file và các bản sao được quản trị. Một cột **deleted=true** tồn tại vô hạn không đáp ứng yêu cầu physical erasure nếu policy đòi xóa.

## 4. Delete message trong vòng đời dữ liệu

Một message có thể đi qua chuỗi:

~~~mermaid
flowchart LR
    C["Create / collect minimal content"] --> V["Validate purpose + classification"]
    V --> S[("Primary message store")]
    S --> D["Deliver / share to authorized recipients"]
    D --> R[("Recipient copies / device")]
    S --> I[("Search / cache / preview")]
    S --> B[("Backup / replica")]
    S --> A["Archive under retention"]
    A --> P{"Delete trigger + holds evaluated"}
    P -- "Not yet eligible" --> H["Restrict use / hold / schedule"]
    P -- "Eligible" --> X["Delete orchestration / tombstone"]
    X --> S
    X --> I
    X --> B
    X -. "Follow-up" .-> R
    X --> L[("Minimal deletion ledger")]
~~~

**Không nên diễn giải mũi tên X → B là “xóa tức thì mọi backup”.** Backup có thể xử lý theo retention/lifecycle hoặc crypto-erasure có điều kiện; restore phải áp current deletion ledger trước khi phục vụ lại.

### Triggers thường gặp

| Trigger | Ví dụ | Cần kiểm tra |
| --- | --- | --- |
| **User request** | Người gửi xóa một chat message. | Chính sách ai được xóa, scope và bản copy của người nhận. |
| **Retention expiry** | Thông báo tạm hết thời hạn. | Quy định về hold/obligation khác, phiên bản record. |
| **Purpose ended** | Ticket đã đóng và hết thời hạn hợp lệ. | Không giữ raw message vì analytics/debug “dự phòng”. |
| **Consent/processing-condition change** | Mục đích phụ trợ không còn được phép. | Có nghĩa vụ/mục đích độc lập nào cần giữ? |
| **Security incident** | Lộ token/secret trong message. | Contain, rotate secret, log/index cleanup và incident evidence. |
| **Data quality/correction** | Thông tin sai cần thu hồi hoặc thay thế. | Cần correction/update hay deletion; downstream recipients. |
| **Environment cleanup** | Test fixture, staging import hết nhu cầu. | Test keys, copies, snapshots, logs, CI artifacts. |
| **Administrative policy** | Purge nội dung theo schedule được duyệt. | Thẩm quyền quản trị, audit và bảo vệ chống xóa trái phép. |

**Một yêu cầu “xóa” có thể đụng nhiều mục đích/lịch giữ khác nhau**. Không tự coi yêu cầu đến là lệnh xóa ngay mọi bytes mà không đánh giá nghĩa vụ, quyền và hold; đồng thời không dùng lý do “cần audit” để giữ nguyên nội dung quá thời hạn.

## 5. Định nghĩa scope xóa trước khi gửi lệnh

Thiết kế xóa cần xác định **đúng object, version, người nhận và các dẫn xuất**. Một request chỉ chứa **message_id** có thể thiếu ngữ cảnh khi ID được dùng lại giữa tenant hoặc data được lưu ở nhiều phiên bản.

| Chiều scope | Câu hỏi |
| --- | --- |
| **Tenant** | Message thuộc tenant nào? Actor có quyền trong tenant đó không? |
| **Conversation/thread** | Chỉ một message hay cả thread? Có reply, quote và linked conversation không? |
| **Message ref + version** | Xóa bản gốc, phiên bản chỉnh sửa hay mọi revision liên quan? |
| **Requester/actor** | Ai yêu cầu? Người gửi, recipient, data owner, retention worker hay admin có ủy quyền? |
| **Action** | Hide for me, delete for all participants, purge after retention, revoke public link? |
| **Purpose/legal state** | Có retention hết hạn, active hold, nghĩa vụ giữ độc lập không? |
| **Payload categories** | Body, metadata, attachments, previews, indexes, embeddings, audit refs? |
| **Targets** | Primary DB, replicas, cache, search, object storage, broker, analytics, recipients, backups. |
| **Recipient scope** | Message đã được gửi/forward/export tới những người hay hệ nào? |
| **Allowed timing** | Có undo window hay phải xóa ngay tại target cụ thể? |
| **Verification** | Mỗi target báo gì, SLA, retry, unknown/external copy status? |

### Không mặc định thread-level delete từ message-level request

Xóa một message của **conversation X** không tự cho phép xóa toàn bộ thread hoặc nội dung do người khác tạo. Một account admin cũng không nhất thiết có quyền xóa chứng cứ thuộc hold mà không qua quy trình độc lập.

### Pseudonymous ID vẫn phải được bảo vệ

**message_ref, conversation_ref và subject_ref** có thể liên kết đến người thật. Deletion command nên tránh **raw phone/email/message body**, nhưng vẫn cần classification, access control, retention và log minimization cho metadata tham chiếu.

## 6. Authorization: ai được phép xóa?

Quyền xóa khác với quyền đọc/chỉnh sửa. Một actor có quyền **xem message** không mặc nhiên được **xóa message do người khác gửi**; một service có quyền SQL DELETE không mặc nhiên được quyền xóa bất kỳ tenant nào.

### Ma trận hành động minh họa

| Actor/workload | Hành động có thể được cấp | Điều kiện |
| --- | --- | --- |
| **Người gửi** | Hide/delete own message theo chính sách sản phẩm. | Authenticated owner, giới hạn thời gian/tính năng, conversation membership nếu cần. |
| **Người nhận** | Hide for self hoặc delete local copy trong phạm vi mình quản lý. | Không biến thành delete-for-everyone nếu không được quyền. |
| **Moderator/administrator** | Xử lý vi phạm hoặc yêu cầu hợp lệ theo phạm vi quản trị. | Authority, case, SoD/audit, không vượt retention/hold cấm. |
| **Retention worker** | Purge những bản ghi đã đủ điều kiện. | Policy schedule, trusted workload identity, target scope/version. |
| **Privacy/data-deletion workflow** | Thực thi xóa theo yêu cầu đã thẩm định. | Decision/approval nguồn đáng tin, tenant/subject mapping. |
| **Search index consumer** | Loại document được tombstone khỏi index. | Chỉ index ownership + scope đúng; không tự xóa DB nguồn. |
| **Attachment storage worker** | Xóa object/version theo record mapping. | Object ownership, shared-reference checks, retention. |
| **Partner integration** | Xử lý delete notice có xác thực, scope được phép. | Contract, incoming message authenticity, local lifecycle checks. |

### Rủi ro IDOR/BOLA

API như **DELETE /messages/M-123** mà chỉ tra **WHERE message_ref = 'M-123'** có thể cho actor xóa bản ghi của tenant khác. Phải ràng buộc **tenant, conversation membership, sender/permission, action scope và current policy** tại backend, không tin ID khó đoán.

### Service credential không phải business permission

Một worker có quyền DB DELETE trên bảng message để phục vụ retention không được sử dụng API công khai để xóa theo **tenant/message ID do client tự khai**. Cần **trusted decision record/deletion manifest** và IAM hẹp cho đúng workload. Tránh **confused deputy**: service quyền cao bị caller ít quyền điều khiển để xóa dữ liệu của người khác.

## 7. Purpose, retention và legal hold trước khi xóa

Xóa là một phần của **data minimization**, nhưng cũng cần tôn trọng các **điều kiện giữ hợp lệ** đã được xác lập. Quy tắc cụ thể phụ thuộc tổ chức, loại dữ liệu và quy định áp dụng; không có một thời hạn hoặc lý do giữ áp dụng cho mọi quốc gia và mọi loại message.

| Trạng thái | Quyết định đúng hướng |
| --- | --- |
| **Retention hết hạn, không còn hold/điều kiện giữ** | Bắt đầu purge theo deletion plan và SLA đã duyệt. |
| **Đang trong undo window hợp lệ** | Có thể soft delete/hide và hẹn hard delete sau hạn, theo policy. |
| **Có legal/investigation hold đúng phạm vi** | Không phá dữ liệu thuộc hold; hạn chế truy cập và review, giữ reason/expiry. |
| **Message còn cần cho một mục đích độc lập hợp lệ** | Đánh giá tách mục đích/các bản copy; không dùng lại cho purpose đã kết thúc. |
| **Chỉ requester mất quyền truy cập** | Có thể revoke access mà chưa phải erasure của record thuộc nghĩa vụ giữ. |
| **Message chứa secret bị lộ** | Contain và rotate/revoke credential; xóa content/copies theo incident/retention policy. |
| **Data test không còn cần** | Xóa test message, attachment, logs/snapshots; tránh đưa data thật vào test ngay từ đầu. |
| **Không xác minh được identity hoặc record scope** | Không thực thi destructive delete; yêu cầu kiểm tra bổ sung và ghi trạng thái. |

### Hold khác quyền tiếp tục sử dụng

Một hold có thể giữ message để phục vụ case hoặc nghĩa vụ cụ thể, **không tạo quyền xem/chia sẻ cho mọi nhân viên**. Khi hold kết thúc, hệ thống phải **đánh giá lại lịch xóa**, tránh để trạng thái hold cũ tồn tại vĩnh viễn không người quản lý.

### Xóa một phần theo purpose không nhất thiết xóa mọi bản

Ví dụ một support note không còn được phép dùng cho personalization nhưng một bản ghi riêng vẫn cần giữ cho quy trình khiếu nại đang mở. Cần phân biệt **hạn chế xử lý theo purpose**, **xóa bản sao phụ**, và **retention đúng scope**. Không dùng ngoại lệ này để giữ raw content trong logs hoặc analytics không liên quan.

## 8. Classification và dữ liệu nhạy cảm trong delete flow

Không chỉ dữ liệu nguồn cần nhãn; **deletion request, manifest, audit ledger, DLQ và backup metadata** cũng có thể mang thông tin nhạy cảm.

| Dữ liệu | Rủi ro | Giảm thiểu |
| --- | --- | --- |
| **Raw message body** | Chứa PII, bí mật, nội dung tự do khó dự đoán. | Không đưa vào deletion event; chỉ dùng ID/scope đáng tin. |
| **Attachment file/name** | Tên và nội dung có thể chứa thông tin cá nhân. | Object_ref có kiểm soát, không log filename nhạy cảm. |
| **Participant list** | Tiết lộ quan hệ nhóm và lịch sử liên lạc. | Chỉ lưu ref cần điều phối; hạn đọc và retention. |
| **Deletion reason** | Có thể tiết lộ sự cố hoặc dữ liệu sức khỏe/tài chính. | Reason code; case detail trong kho có quyền khi cần. |
| **Audit timestamp** | Cho biết hành vi của một người. | Metadata tối thiểu, IAM, retention riêng. |
| **Tombstone keys** | Có thể chứa phone/email nếu chọn key sai. | Dùng opaque/keyed ID phù hợp; không đặt raw email/phone trong broker key. |
| **Snapshot/dead-letter copy** | Có thể giữ nguyên payload dù primary đã xóa. | Không nhúng raw, đặt TTL/ACL và xử lý theo deletion plan. |

### Nhãn Restricted không cho quyền xóa tùy tiện

Tài liệu Restricted/secret cần xử lý đặc biệt, nhưng **nhãn cao không tự cho phép bất kỳ admin nào xóa ngay**. Một secret bị lộ cần **rotate/revoke tại hệ quản lý secret**; việc xóa tin nhắn chứa secret không tự vô hiệu hóa token đã bị sao chép.

## 9. Data map và inventory cho một message

Giả sử một message được gửi qua ứng dụng hỗ trợ, hệ thống có thể phát sinh:

~~~mermaid
flowchart TD
    UI["Sender / authenticated client"] --> API["Messaging API"]
    API --> DB[("Messages DB")]
    DB --> IX[("Search / vectors / summaries")]
    DB --> CACHE[("Cache / preview")]
    DB --> OUT["Outbox / event broker"]
    OUT --> NOTI["Notification service"]
    OUT --> A[("Analytics derivative")]
    NOTI --> DEV["Recipient device / push provider"]
    API --> ATT[("Attachment object storage")]
    DB -. "Backup" .-> BK[("Backup / replica")]
    ATT -. "Object versions" .-> VER[("Snapshots / versions")]
    DB --> EXP[("Exports / transcripts")]
    API -. "Audit metadata" .-> AUD[("Audit service")]
    EXP --> REC["External recipient"]
~~~

**Một lệnh xóa tại DB chỉ chạm một nút trong sơ đồ.** Cần xác định vị trí của **revision history, attachment thumbnails, embeds, notification previews, DLQ, offline client, exports và logs**. Một số target không nằm trong quyền kiểm soát trực tiếp; policy phải ghi rõ **managed vs external** và mức bằng chứng có thể thu thập.

### Inventory tối thiểu cho deletion targets

| Field | Ví dụ |
| --- | --- |
| **source_asset_ref** | support-messages |
| **deletion_subject_ref** | message-demo-042 hoặc group/thread theo scope |
| **tenant_ref** | tenant-demo-A |
| **primary_owner** | messaging-service |
| **target_ref** | messages-db, search, cache, attachment-store, analytics-view |
| **target_type** | primary, derived, replica, backup, external |
| **copy/version semantics** | row version, object version, index document ID |
| **deletion method** | hard delete, tombstone, eviction, lifecycle, recipient request |
| **verification method** | readback, target receipt, lifecycle report, external acknowledgment |
| **retention/hold policy** | schedule ref, exclusions, hold state |
| **owner and SLA** | người phụ trách, ngưỡng điều phối và escalation |

## 10. Semantics của hành động xóa trong sản phẩm chat

Trong giao diện người dùng, các nút thường mang ý nghĩa khác nhau:

| Hành động UI | Thực thi backend cần rõ |
| --- | --- |
| **Delete for me** | Ẩn/xóa trong view hoặc bản copy thuộc người dùng; không xóa content cho người nhận khác nếu không được cấp. |
| **Delete for everyone** | Theo policy, ngừng hiển thị trong các view thuộc quản lý và xử lý bản sao managed; không bảo đảm xóa ảnh chụp/offline copies. |
| **Delete entire conversation** | Xác định scope theo người dùng hoặc shared thread; tránh xóa message của participant khác khi không có quyền. |
| **Auto-delete after TTL** | Scheduler/purge job thực thi theo timer hợp lệ, không chỉ che UI lúc hết hạn. |
| **Delete attachment** | Kiểm tra reference count/ownership, object versions, previews và link. |
| **Delete notification** | Xóa in-app record; push/email/SMS đã gửi có thể nằm ngoài khả năng thu hồi. |
| **Delete exported transcript** | Xóa bản export trong managed store, link/quyền và versions; partner download riêng. |

### Thu hồi quyền khác xóa nội dung

Nếu một user rời nhóm chat, **revoke membership** có thể ngăn họ truy cập message mới, nhưng không xóa mọi message lịch sử và các bản họ đã tải. Nếu cần xóa do retention, phải khởi chạy **deletion workflow** với scope rõ, không trộn membership revoke với physical purge.

### Chú ý message references

Một message có thể bị **quoted/replied to**, forward hoặc tóm tắt trong một message khác. Xóa bản gốc không tự xóa content đã được **copy vào quote**. Cần chính sách **lineage, derived copy và quyền các participant** để quyết định xử lý đối tượng liên quan, tránh xóa nhầm nội dung được tạo độc lập.

## 11. Deletion request, command, event, tombstone và receipt

Một **delete message** trong kiến trúc event-driven có thể mang nhiều ý nghĩa. **Tên event và trạng thái phải diễn đạt đúng thực tế**:

| Loại message | Bản chất | Tên minh họa | Điều không nên suy |
| --- | --- | --- | --- |
| **Deletion request** | Một bên đề nghị xóa, đang chờ xác minh. | MessageDeletionRequested | Không phải lệnh bắt buộc thực thi ngay. |
| **Authorized deletion command** | Điều phối một target thực hiện tác vụ sau quyết định quyền/policy. | DeleteMessageAtSearchIndex | Không phải bằng chứng target đã hoàn tất. |
| **Deletion initiated event** | Một workflow đã bắt đầu hoặc tombstone ở nguồn đã được ghi. | MessageDeletionInitiated | Không có nghĩa mọi copy đã biến mất. |
| **Target deletion acknowledgment** | Target báo kết quả cụ thể. | MessageDeletedFromSearchIndex | Không xác minh cache/backup/recipient ngoài target. |
| **Aggregate workflow outcome** | Hệ điều phối tổng hợp trạng thái và evidence. | MessageDeletionReconciled | Phải nêu rõ managed-target coverage và outstanding copies. |
| **Tombstone** | Marker biểu thị key/record đã bị xóa hoặc không hợp lệ theo semantics storage/broker. | Key with null value hoặc DB tombstone row | Không đảm bảo purge bytes tức thì. |
| **Incident-related deletion hold** | Quyết định chưa xóa vì có retention/hold hợp lệ. | DeletionDeferredByHold | Không có nghĩa người dùng còn được đọc raw content. |

### Ngữ nghĩa “message” trong tên sự kiện

Tên **DeleteMessage** có thể bị hiểu là xóa một **chat message**, hoặc là một **message yêu cầu xóa một đối tượng khác**. Vì vậy contract nên dùng **asset_type, subject_ref, target, action, version** và tên sự kiện cụ thể. Ví dụ:

~~~text
Business record:
  type = SUPPORT_MESSAGE
  record_ref = MSG-DEMO-042

Control command:
  type = DELETE_ASSET_FROM_TARGET
  asset_type = SUPPORT_MESSAGE
  target = SEARCH_INDEX
  operation_ref = DEL-DEMO-042

Outcome:
  type = TARGET_DELETION_COMPLETED
  target = SEARCH_INDEX
  result = CONFIRMED_WITH_SCOPE
~~~

### Tránh event “Deleted” không có scope

Nếu chỉ primary database đã soft delete, không nên phát **MESSAGE_ERASED_EVERYWHERE**. Có thể phát **SOURCE_VISIBILITY_REVOKED** hoặc **DELETION_WORKFLOW_STARTED** theo hành động thực tế; consumer chỉ phát **TARGET_DELETE_CONFIRMED** khi hoàn thành đúng target và phương pháp xác minh.

## 12. Quy trình end-to-end: từ yêu cầu đến xóa có thể đối soát

1. **Intake:** ghi request_ref và action do actor yêu cầu, không chép raw body vào yêu cầu xóa.
2. **Authenticate:** xác minh actor hoặc retention workload từ identity đáng tin.
3. **Authorize object/action:** tenant, conversation relation, ownership, moderator authority và target scope.
4. **Evaluate policy:** purpose, retention, hold, incident handling, undo window, action semantics.
5. **Build deletion manifest:** đúng message/version, attachments, derived targets, recipients và retention exclusions.
6. **Record decision/intention:** lưu deletion ledger và source visibility state bằng thao tác nhất quán với outbox khi phù hợp.
7. **Publish commands:** gửi các lệnh xóa theo target tới worker đã cấp quyền, không đưa message raw vào broker.
8. **Execute idempotently:** mỗi worker kiểm tra target/tenant/version, áp soft/hard delete/evict/tombstone theo policy.
9. **Collect acknowledgments:** ghi status/evidence/method/time cho từng target, kể cả PARTIAL, UNKNOWN, DEFERRED.
10. **Reconcile:** retry có giới hạn, xử lý DLQ, backup schedule, restore guards và external recipients.
11. **Complete with scope:** công bố trạng thái phản ánh **những target đã xác minh**, không gộp “đã gửi request” thành “đã xóa”.
12. **Retain minimal evidence:** bảo vệ/deletion ledger theo retention riêng và review định kỳ.

~~~mermaid
flowchart TD
    R["Delete request: opaque refs"] --> ID["Authenticate actor/workload"]
    ID --> AUTH{"Object/action authorized?"}
    AUTH -- "No" --> DENY["Deny without deleting"]
    AUTH -- "Yes" --> POL["Evaluate retention, purpose, legal hold"]
    POL --> DEC{"Eligible now?"}
    DEC -- "No" --> DEF["Defer/restrict with reason and review date"]
    DEC -- "Yes" --> MAN["Build versioned deletion manifest"]
    MAN --> INT[("Durable deletion intent + outbox")]
    INT --> PUB["Dispatch per-target commands"]
    PUB --> DB["Primary DB"]
    PUB --> IDX["Search/cache"]
    PUB --> FILE["Attachments/object versions"]
    PUB --> DER["Analytics/derived outputs"]
    PUB --> EXT["Recipient follow-up"]
    DB --> LED[("Target outcome ledger")]
    IDX --> LED
    FILE --> LED
    DER --> LED
    EXT --> LED
    LED --> REC{"All in-scope targets reconciled?"}
    REC -- "No" --> RET["Retry / DLQ / owner escalation"]
    RET --> LED
    REC -- "Yes" --> DONE["Report scoped completion + limitations"]
    DENY -. "Safe metadata" .-> LED
    DEF -. "Deferred metadata" .-> LED
~~~

**Không coi sơ đồ là lời hứa có distributed transaction.** Source DB, broker, search, storage và partner thường có failure/consistency riêng. Deletion coordinator cần xử lý **at-least-once delivery, partial success và retry** mà không xóa nhầm bản ghi mới.

## 13. State machine: không dùng một cờ deleted cho mọi nơi

~~~mermaid
stateDiagram-v2
    [*] --> RECEIVED
    RECEIVED --> REJECTED: insufficient_authority_or_scope
    RECEIVED --> DEFERRED: valid_retention_or_hold
    RECEIVED --> AUTHORIZED: authorized_and_eligible
    DEFERRED --> AUTHORIZED: policy_revalidated_after_release
    AUTHORIZED --> INTENT_RECORDED: manifest_and_outbox_committed
    INTENT_RECORDED --> IN_PROGRESS: commands_dispatched
    IN_PROGRESS --> PARTIAL: some_targets_failed_or_pending
    IN_PROGRESS --> VERIFIED_MANAGED: target_evidence_complete
    PARTIAL --> IN_PROGRESS: retry_with_same_operation_scope
    PARTIAL --> ESCALATED: retry_exhausted
    ESCALATED --> IN_PROGRESS: approved_remediation
    VERIFIED_MANAGED --> EXTERNAL_PENDING: external_copy_follow_up_needed
    VERIFIED_MANAGED --> COMPLETED_SCOPED: no_external_requirement
    EXTERNAL_PENDING --> COMPLETED_SCOPED: scoped_obligations_reconciled
    EXTERNAL_PENDING --> COMPLETED_WITH_LIMITATIONS: unverified_external_copies
    REJECTED --> [*]
    COMPLETED_SCOPED --> [*]
    COMPLETED_WITH_LIMITATIONS --> [*]
~~~

Đây là **mô hình logic cho workflow**. Một target có thể có trạng thái:

| Target outcome | Ý nghĩa |
| --- | --- |
| **NOT_APPLICABLE** | Có evidence rằng target không từng giữ dữ liệu trong scope, không cần delete. |
| **PENDING** | Đã lên kế hoạch/queue, chưa thực thi. |
| **DEFERRED_BY_POLICY** | Chưa đủ điều kiện vật lý xóa (ví dụ backup schedule/hold), đã xác định owner/expiry. |
| **DELETION_REQUEST_ACCEPTED** | Target tiếp nhận lệnh, chưa xác nhận xóa. |
| **CONFIRMED_NOT_SERVABLE** | Không còn phục vụ dữ liệu tại truy vấn/API được xác minh. |
| **PHYSICAL_PURGE_CONFIRMED** | Target được xác nhận purge theo kỹ thuật/coverage đã định nghĩa. |
| **FAILED_RETRYABLE** | Lỗi tạm thời cần retry. |
| **FAILED_PERMANENT** | Lỗi cần xử lý vận hành/thiết kế. |
| **UNKNOWN** | Không có bằng chứng đủ; không tự báo success. |
| **EXTERNAL_ACKNOWLEDGED** | Recipient xác nhận theo contract; không nhất thiết chứng minh không còn mọi offline copy. |

**“CONFIRMED_NOT_SERVABLE” khác “PHYSICAL_PURGE_CONFIRMED”.** Ví dụ search đã loại document khỏi kết quả nhưng dữ liệu có thể còn trong segment chưa merge hoặc snapshot; cần chọn evidence tương ứng.

### Tombstone ledger có thể cần bền hơn message

Nếu xóa xong rồi xóa luôn **mọi dấu vết deletion intent**, một restore/consumer replay có thể đưa bản cũ trở lại. Giữ **tombstone/version hoặc deletion ledger tối thiểu theo thời hạn được phê duyệt** để chống resurrection, nhưng không giữ raw content hoặc metadata quá mức.

## 14. Deletion manifest: ranh giới tác vụ bất biến

**Deletion manifest** là danh sách chính xác những target cần thao tác, phiên bản đối tượng và phương pháp phù hợp. Nó ngăn worker biến một request xóa một message thành **DELETE tất cả message của tenant**.

~~~yaml
manifest_ref: deletion-manifest-demo-042
manifest_version: 1
operation_ref: deletion-op-demo-042
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
asset_type: SUPPORT_MESSAGE
tenant_ref: tenant-demo-A
conversation_ref: conversation-demo-12
message_ref: message-demo-042
asset_version: 7
requested_action: DELETE_FOR_EVERYONE_WHERE_MANAGED
purpose_ref: approved_message_retention_end
policy_ref: message_deletion_policy:v3
requester_ref: retention-worker-demo-02
eligible_after: "2026-12-01T00:00:00Z"
scope:
  include:
    - primary_message_body
    - managed_edit_versions
    - message_search_documents
    - managed_cache_and_previews
    - message_owned_attachments
    - derived_summaries_containing_prohibited_content
  exclude_or_handle_separately:
    - independent_audit_evidence_under_approved_schedule
    - data_under_valid_specific_hold
    - external_recipient_offline_copies
targets:
  - target_ref: messages-db
    method: policy_scoped_purge
  - target_ref: search-index
    method: delete_by_authorized_document_ref
  - target_ref: cache
    method: invalidate_scoped_keys
  - target_ref: attachment-store
    method: purge_owned_objects_and_versions
  - target_ref: notification-previews
    method: remove_managed_previews
  - target_ref: backup-lifecycle
    method: verify_retention_and_restore_reconciliation
  - target_ref: external-recipient-follow-up
    method: request_acknowledgment_if_required
verification:
  require_target_outcomes: true
  do_not_claim_unverified_physical_erasure: true
  audit_payload: metadata_only
~~~

**YAML là ví dụ tài liệu quản trị**, không phải cú pháp một deletion platform. Các ID/field là giả. Target list phải được tạo từ **inventory/lineage đáng tin**; client không được sửa manifest sau approval hoặc đưa target tùy ý nhằm xóa dữ liệu khác.

### Không nhầm manifest với bộ nhớ plaintext

Manifest nên chứa **opaque refs, version, classification category, target và policy**, không chép **message body, participant emails, access token, DEK hoặc file attachment**. Nếu cần truy cập nội dung để xác định derived copies, thực hiện trong vùng có quyền và ghi kết quả tối thiểu.

## 15. Deletion command contract: an toàn và idempotent

Một deletion command cần đủ dữ liệu để target xác minh **tính xác thực, quyền phạm vi, phiên bản và tránh replay sai**, nhưng không cần body message.

~~~json
{
  "schema": "DeleteMessageCommand:v2",
  "operation_ref": "delete-op-demo-042",
  "manifest_ref": "deletion-manifest-demo-042",
  "target_ref": "search-index",
  "tenant_ref": "tenant-demo-A",
  "asset_type": "SUPPORT_MESSAGE",
  "message_ref": "message-demo-042",
  "asset_version": 7,
  "policy_ref": "message_deletion_policy:v3",
  "decision_ref": "authorized-delete-decision-demo-042",
  "requested_action": "REMOVE_MANAGED_INDEX_DERIVATIVES",
  "issued_at": "2026-12-01T00:00:00Z",
  "correlation_ref": "delete-trace-demo-042"
}
~~~

### Đặc tính bắt buộc

1. **Authenticated producer:** consumer chỉ nhận command từ deletion coordinator/workload có quyền, kiểm tra source/trust phù hợp.
2. **Schema version:** nâng version có compatibility plan; unknown fields/actions không tự trở thành delete-all.
3. **Scope binding:** tenant, message, asset version, target, action, policy/decision/manifest refs.
4. **Idempotency:** một **operation_ref + target_ref + asset version** được áp dụng nhiều lần phải không làm xóa thêm đối tượng khác.
5. **Current checks:** nếu record đã thay version/tái tạo ID, target không xóa sai bản mới.
6. **No raw payload:** không gửi body/contact/full attachment trong event để tránh tạo copy mới.
7. **Audit outcome:** target trả trạng thái chính xác; không ghi “completed” khi mới nhận command.
8. **Retry-safe:** command có thể đến nhiều lần, sai thứ tự hoặc chậm sau restore; consumer phải xử lý có điều kiện.

### Thời hạn command và idempotency key

Không nên chỉ đặt **TTL 5 phút** rồi bỏ lệnh nếu target mất mạng dài hơn: cần queue/DLQ và ledger đảm bảo công việc còn pending. Đồng thời không để một command cũ có thể xóa record mới chỉ vì ID trùng. **Operation scope và version** là điều kiện an toàn thiết yếu hơn một TTL tùy tiện.

## 16. Deletion result event và status API

Khi một target nhận command, nên phát **receipt có kết quả cụ thể**, không nhét dữ liệu vừa xóa vào response.

~~~json
{
  "schema": "DeletionTargetOutcome:v2",
  "operation_ref": "delete-op-demo-042",
  "target_ref": "search-index",
  "tenant_ref": "tenant-demo-A",
  "asset_type": "SUPPORT_MESSAGE",
  "asset_version": 7,
  "outcome": "CONFIRMED_NOT_SERVABLE",
  "verification_method": "authorized_index_query",
  "attempt": 2,
  "occurred_at": "2026-12-01T00:01:00Z",
  "reason_code": "INDEX_DOCUMENT_REMOVED",
  "correlation_ref": "delete-trace-demo-042"
}
~~~

### Status API cho requester

API có thể trả **202 Accepted** khi đã xác thực/chấp nhận yêu cầu bất đồng bộ, kèm **operation_ref**, nhưng **202 không nghĩa dữ liệu đã xóa**. Một status endpoint có thể trả:

~~~json
{
  "operation_ref": "delete-op-demo-042",
  "state": "PARTIAL",
  "in_scope_targets": 6,
  "managed_targets_confirmed": 4,
  "managed_targets_pending": 1,
  "targets_deferred_by_policy": 1,
  "external_follow_up": "PENDING_IF_REQUIRED",
  "message": "Đã nhận yêu cầu; kết quả chi tiết được giới hạn theo quyền."
}
~~~

**Số lượng và tên target cũng có thể là metadata nhạy cảm.** Response cho user thường nên có **trạng thái tổng hợp**, còn chi tiết target/evidence dành cho operator có quyền. Tránh lộ sự tồn tại của message tenant khác qua lỗi “không tìm thấy” khác biệt không cần thiết.

### HTTP semantics

- **202 Accepted:** workflow đã được tiếp nhận để xử lý, chưa hoàn tất.
- **204 No Content:** chỉ dùng khi endpoint đã hoàn tất hành động theo đúng **định nghĩa scope của API**, không suy ra global physical purge nếu chỉ ẩn UI.
- **404/403 hoặc generic response:** chọn theo mô hình bảo mật để tránh ID enumeration; không xác nhận sai bản ghi ngoài quyền.
- **409 Conflict/423 Locked nếu phù hợp:** có thể biểu diễn hold/version conflict, nhưng thông báo ra ngoài cần an toàn và không làm lộ reason nhạy cảm.

**API DELETE nên có idempotent business semantics**, nhưng điều này không có nghĩa mọi call lặp lại đều phải trả cùng mã HTTP; quan trọng là **không tạo side effect sai/mở rộng scope**.

## 17. SQL: primary delete và guard theo tenant/version

### 17.1. Lưu message theo khóa ràng buộc tenant

~~~sql
-- SQL gần PostgreSQL; schema ví dụ, không phải migration chạy sẵn.
CREATE TABLE support_messages (
    tenant_ref VARCHAR(80) NOT NULL,
    conversation_ref VARCHAR(80) NOT NULL,
    message_ref VARCHAR(100) NOT NULL,
    sender_ref VARCHAR(100) NOT NULL,
    body_ciphertext BYTEA,
    body_encryption_version INTEGER,
    row_version BIGINT NOT NULL DEFAULT 1,
    lifecycle_state VARCHAR(24) NOT NULL DEFAULT 'ACTIVE',
    deleted_at TIMESTAMPTZ,
    PRIMARY KEY (tenant_ref, message_ref),
    CHECK (lifecycle_state IN (
      'ACTIVE', 'DELETE_PENDING', 'DELETED_LOGICAL', 'HELD'
    ))
);
~~~

Một **logical tombstone** có thể giữ tenant/message/version và trạng thái, không cần giữ raw body. Nhưng nếu có hold hợp lệ, policy có thể yêu cầu giữ ciphertext trong **kho hạn chế quyền** đến khi hết hold. Không viết trigger xóa hết mọi message của thread nếu request chỉ định một message.

### 17.2. Chuyển sang không phục vụ trước khi purge

~~~sql
-- Chỉ chạy sau khi đã kiểm tra actor, tenant, action và lifecycle policy.
UPDATE support_messages
SET lifecycle_state = 'DELETE_PENDING',
    deleted_at = :trusted_now,
    row_version = row_version + 1
WHERE tenant_ref = :authorized_tenant_ref
  AND conversation_ref = :authorized_conversation_ref
  AND message_ref = :authorized_message_ref
  AND row_version = :expected_row_version
  AND lifecycle_state = 'ACTIVE';
~~~

**Affected rows = 1** chỉ chứng minh DB state chuyển trạng thái. Query đọc thông thường phải **lọc lifecycle_state**, đồng thời cache/search cần được invalidated. Nếu số rows là 0, cần xử lý **already deleted, version mismatch, wrong tenant hoặc concurrent update** theo reason code có quyền, không tự retry bằng một câu DELETE thiếu điều kiện.

### 17.3. Purge đúng bản ghi sau policy recheck

~~~sql
-- Ví dụ vật lý xóa đúng tenant/message/version đã xác minh.
DELETE FROM support_messages
WHERE tenant_ref = :authorized_tenant_ref
  AND conversation_ref = :authorized_conversation_ref
  AND message_ref = :authorized_message_ref
  AND row_version = :expected_delete_pending_version
  AND lifecycle_state = 'DELETE_PENDING';
~~~

**Không khẳng định purge đã hoàn tất toàn hệ** chỉ vì DELETE ảnh hưởng 1 row. Backup, replica lag, index, file và external copies có các outcome riêng. Về thứ tự, một số thiết kế có thể **ghi durable deletion ledger và outbox trước khi hard delete** để tránh mất thông tin cần điều phối; không xóa nguồn tham chiếu trước khi tạo manifest/copy inventory.

### 17.4. Không dùng unsafe delete

~~~sql
-- Tuyệt đối không dùng cho scoped message deletion:
-- DELETE FROM support_messages WHERE message_ref = :id;
-- DELETE FROM support_messages WHERE tenant_ref = :tenant;
-- TRUNCATE support_messages;
~~~

Các câu trên thiếu scope hoặc có phạm vi quá rộng. Với batch purge, cần **approved manifest, giới hạn batch, tenant isolation, checkpoint và review** để tránh xóa ngoài chính sách.

## 18. SQL: deletion ledger, per-target status và outbox

Một schema minh họa khác giữ workflow và kết quả riêng khỏi message content:

~~~sql
CREATE TABLE deletion_operations (
    operation_ref VARCHAR(100) PRIMARY KEY,
    tenant_ref VARCHAR(80) NOT NULL,
    asset_type VARCHAR(60) NOT NULL,
    message_ref VARCHAR(100) NOT NULL,
    asset_version BIGINT NOT NULL,
    manifest_ref VARCHAR(100) NOT NULL,
    decision_ref VARCHAR(100) NOT NULL,
    policy_ref VARCHAR(100) NOT NULL,
    status VARCHAR(40) NOT NULL,
    created_at TIMESTAMPTZ NOT NULL,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE deletion_target_outcomes (
    operation_ref VARCHAR(100) NOT NULL,
    target_ref VARCHAR(100) NOT NULL,
    tenant_ref VARCHAR(80) NOT NULL,
    outcome VARCHAR(40) NOT NULL,
    attempt_count INTEGER NOT NULL DEFAULT 0,
    verification_method VARCHAR(100),
    updated_at TIMESTAMPTZ NOT NULL,
    PRIMARY KEY (operation_ref, target_ref)
);

CREATE TABLE deletion_outbox (
    outbox_ref VARCHAR(100) PRIMARY KEY,
    operation_ref VARCHAR(100) NOT NULL,
    target_ref VARCHAR(100) NOT NULL,
    command_type VARCHAR(100) NOT NULL,
    schema_version INTEGER NOT NULL,
    published_at TIMESTAMPTZ
);
~~~

**Deletion outbox ở đây chỉ lưu command metadata**; nếu cần payload có version, có thể lưu serialized command **không chứa raw body** và kiểm soát quyền. Một implementation thực phải có **FK/index, tenant constraints, schema retention, lease/backoff, uniqueness/idempotency, transactional commit, encryption, access policy và integrity** phù hợp.

### Transactional outbox pattern

Trong **cùng transaction DB**, lưu **deletion intent/state** và **outbox record**. Outbox relay gửi command tới broker; nếu relay gửi lặp, consumer phải idempotent. Sau khi publish, update published_at có thể thất bại, gây duplicate dispatch — đó là hành vi cần được **tính trước**, không coi lỗi hệ thống.

### Consumer inbox/idempotency

Một target worker có thể lưu **operation_ref + target_ref + asset_version** đã xử lý và outcome. Khi command lặp:

- Nếu đã CONFIRMED cùng scope, trả lại outcome mà **không xóa thêm dữ liệu**.
- Nếu còn PENDING/UNKNOWN, kiểm tra trạng thái target và **reconcile**.
- Nếu asset version không khớp current record, **không xóa phiên bản mới**.
- Nếu command đến từ source không tin cậy hoặc scope sai, **reject** và ghi security event tối thiểu.

Không tự ghi “idempotency key dùng vĩnh viễn” mà không có thiết kế retention; khi ledger hết hạn cần có **versioned tombstone, restore guard hoặc cách khác** ngăn replay cũ trong thời gian broker/backup có thể phát lại.

## 19. Spring Boot: nhận yêu cầu xóa có kiểm tra quyền

Ví dụ sau minh họa một **application service** tách **authorization**, **lifecycle decision**, **manifest**, **durable intent**, **dispatch** và **audit**. Đoạn code sử dụng các abstraction giả định để diễn đạt trách nhiệm, **không biên dịch độc lập** nếu chưa định nghĩa type và hạ tầng.

### 19.1. Request DTO tối thiểu

~~~java
package com.example.deletion;

public record DeleteMessageRequest(
    String conversationRef,
    String messageRef,
    String actionRef,
    String reasonCode
) {}

public record DeletionReceipt(
    String operationRef,
    String status,
    String correlationRef
) {}
~~~

**Không nhận tenant_ref, actor_ref, is_admin, approved hoặc target SQL từ client rồi tin ngay.** Backend lấy actor/tenant từ session/workload identity, kiểm tra conversation/message current owner và action. Không chép message body vào reasonCode hay audit.

### 19.2. Application service và transactional intent

~~~java
package com.example.deletion;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DeleteMessageApplicationService {

    private final MessageDeletionAuthorization authorization;
    private final MessageLifecyclePolicy lifecyclePolicy;
    private final DeletionManifestPlanner planner;
    private final DeletionOperationRepository operations;
    private final DeletionOutboxRepository outbox;
    private final SafeDeletionAudit audit;

    public DeleteMessageApplicationService(
        MessageDeletionAuthorization authorization,
        MessageLifecyclePolicy lifecyclePolicy,
        DeletionManifestPlanner planner,
        DeletionOperationRepository operations,
        DeletionOutboxRepository outbox,
        SafeDeletionAudit audit
    ) {
        this.authorization = authorization;
        this.lifecyclePolicy = lifecyclePolicy;
        this.planner = planner;
        this.operations = operations;
        this.outbox = outbox;
        this.audit = audit;
    }

    @Transactional
    public DeletionReceipt requestDelete(
        TrustedActor actor,
        DeleteMessageRequest request
    ) {
        // Verified actor + tenant + conversation + message + action.
        AuthorizedMessageScope scope =
            authorization.requireCurrentPermission(actor, request);

        // Read trusted lifecycle/retention/hold state, not client flags.
        DeletionDecision decision =
            lifecyclePolicy.evaluateCurrent(scope);

        if (!decision.isEligibleForRequestedAction()) {
            audit.recordSafeDecision(scope, decision.reasonCode());
            return operations.recordDeferredOrDenied(scope, decision);
        }

        // Immutable plan: exact message version and owned copies.
        DeletionManifest manifest =
            planner.buildScopedManifest(scope, decision);

        // Persist operation and outbox records transactionally.
        DeletionReceipt receipt =
            operations.recordIntentIfAbsent(
                scope, decision, manifest
            );
        outbox.enqueueTargetsIfAbsent(
            receipt.operationRef(), manifest
        );
        audit.recordSafeDecision(scope, "DELETE_INTENT_RECORDED");
        return receipt;
    }
}
~~~

**Abstractions giả định:** TrustedActor, MessageDeletionAuthorization, AuthorizedMessageScope, MessageLifecyclePolicy, DeletionDecision, DeletionManifestPlanner, DeletionManifest, DeletionOperationRepository, DeletionOutboxRepository, SafeDeletionAudit. Cần cấu hình **DB transaction manager, object/version constraints, idempotency key, concurrency handling, audit consistency** ở implementation. Nếu **audit.recordSafeDecision** dùng một sink ngoài transaction, không nên giả định nó sẽ commit nguyên tử với DB; cân nhắc **audit outbox** riêng hoặc transaction-compatible ledger.

### 19.3. Controller trả Accepted thay vì hứa Erased

~~~java
package com.example.deletion;

import org.springframework.http.ResponseEntity;
import org.springframework.web.bind.annotation.DeleteMapping;
import org.springframework.web.bind.annotation.PathVariable;
import org.springframework.web.bind.annotation.RestController;

@RestController
public class DeleteMessageControllerExample {

    private final DeleteMessageFacade facade;

    public DeleteMessageControllerExample(DeleteMessageFacade facade) {
        this.facade = facade;
    }

    @DeleteMapping("/api/conversations/{conversationRef}/messages/{messageRef}")
    public ResponseEntity<DeletionReceipt> delete(
        @PathVariable String conversationRef,
        @PathVariable String messageRef
    ) {
        DeletionReceipt receipt =
            facade.requestWithVerifiedCurrentActor(
                conversationRef, messageRef, "DELETE_FOR_SELF"
            );
        return ResponseEntity.accepted().body(receipt);
    }
}
~~~

**DeleteMessageFacade** là abstraction giả định. Endpoint thật cần **authentication, appropriate CSRF protection nếu cookie session, rate limiting, object authorization**, và phải phản ánh semantics **DELETE_FOR_SELF** khác **DELETE_FOR_ALL**. **202 Accepted** ở ví dụ có nghĩa workflow đã nhận yêu cầu, **không phải tất cả target đã purge**.

### Điểm quan trọng về transaction

Một transaction DB có thể ghi **intent và outbox** nhưng không bao trùm **message broker, object storage, search, partner API và device copies**. Đừng giữ transaction đang mở khi gọi các target mạng, cũng không chuyển ngoại lệ async thành một kết quả synchronous xóa thành công giả.

## 20. Consumer xóa theo target và idempotency

Worker có quyền xóa phải kiểm tra **trusted producer, tenant, target, asset version và operation policy** trước khi thao tác. Nó không nên nhận một raw SQL string hoặc arbitrary object key từ deletion command.

### Mã Java minh họa

~~~java
package com.example.deletion;

import org.springframework.stereotype.Service;

@Service
public class SearchIndexDeleteWorker {

    private final VerifiedDeletionCommandVerifier verifier;
    private final DeletionInbox inbox;
    private final AuthorizedSearchIndex index;
    private final DeletionOutcomePublisher outcomes;

    public SearchIndexDeleteWorker(
        VerifiedDeletionCommandVerifier verifier,
        DeletionInbox inbox,
        AuthorizedSearchIndex index,
        DeletionOutcomePublisher outcomes
    ) {
        this.verifier = verifier;
        this.inbox = inbox;
        this.index = index;
        this.outcomes = outcomes;
    }

    public void handle(DeleteMessageCommand command) {
        VerifiedTargetDeleteScope scope =
            verifier.requireValidCommandForTarget(
                command, "search-index"
            );

        // Claim by operation + target + version. Duplicate is safe.
        DeletionClaim claim = inbox.claimOrReadExisting(scope);
        if (claim.isAlreadyVerified()) {
            outcomes.publishExistingSafeOutcome(scope, claim);
            return;
        }

        // Verify the indexed document belongs to this exact scope
        // and do not delete a new document with a reused identifier.
        IndexDeletionOutcome result =
            index.deleteAuthorizedVersion(scope);

        inbox.recordScopedOutcome(scope, result);
        outcomes.publishSafeOutcome(scope, result);
    }
}
~~~

**Abstractions giả định:** VerifiedDeletionCommandVerifier, DeletionInbox, AuthorizedSearchIndex, DeleteMessageCommand, VerifiedTargetDeleteScope, DeletionClaim, IndexDeletionOutcome, DeletionOutcomePublisher. Cần handle **database claim transaction, retries, consumer concurrency, service failure, message ordering, token/command integrity** trong hệ thống thật.

### Không gọi “not found” là đủ trong mọi trường hợp

Nếu index document **không tồn tại** tại target, outcome có thể là **NOT_APPLICABLE** hoặc **CONFIRMED_NOT_SERVABLE** theo evidence và current index state. Nhưng nếu document bị **rebuild từ source/event cũ ngay sau đó**, kết luận xóa bền vững sẽ sai. Cần **source tombstone, replay guard và reindex policy**.

### Lỗi trong lúc publish outcome

Nếu index đã xóa nhưng gửi acknowledgment lỗi, command sẽ được retry. Worker idempotent phải **đối soát trạng thái index** và trả outcome tương đương thay vì xóa không kiểm soát hoặc coi target thất bại vĩnh viễn. Nếu cần exactly-once ở phạm vi xử lý nào đó, phải nêu rõ **phạm vi đảm bảo**, không khẳng định exactly-once xuyên mọi storage và mạng.

## 21. Kafka tombstone: delete marker không đồng nghĩa erasure tức thì

Trong **Kafka log-compacted topic**, một record có **key không null** và **value null** thường được gọi **tombstone**. Nó có vai trò báo rằng bản giá trị của key đó đã bị xóa ở **compacted view**, để consumer/materialized state cũng loại key. **Tombstone không bảo đảm mọi bytes của record cũ đã biến mất ngay lập tức khỏi log segments hoặc backups**.

### Ví dụ logic

~~~text
topic: message-current-state
key: tenant-A/message-demo-042

offset 100: value={message_state_version: 5, status: ACTIVE}
offset 115: value={message_state_version: 6, status: ACTIVE}
offset 130: value=null    <-- tombstone for this key

Consumer materialized view:
  remove key tenant-A/message-demo-042
~~~

**Đây là representation minh họa**, không khuyến nghị để raw phone/email trong key. Trong Kafka thực tế, tombstone có semantics cụ thể theo **cleanup.policy=compact**, thời gian giữ tombstone và hành vi compactor. Cần xem phiên bản/thiết lập của hệ thống mình vận hành; **không dựa vào tombstone để đáp ứng yêu cầu xóa backup ngay tức thì**.

### Bốn giới hạn phải hiểu

1. **Compaction là asynchronous:** record cũ có thể còn trong log cho đến khi segment/compaction thỏa điều kiện.
2. **Consumer offline/replay:** consumer lag quá lâu hoặc không xử lý đúng tombstone có thể giữ state cũ.
3. **Topic khác không bị xóa tự động:** một consumer đã copy raw message vào topic/snapshot/search/analytics riêng cần deletion command tại target đó.
4. **Keys/headers/metadata:** tombstone xóa một key khỏi view, không tự bảo vệ dữ liệu nhạy cảm đã được ghi trong key, header hoặc broker logs.

### Topic retention vs compaction

- **Retention-based deletion** loại segments theo thời gian/kích thước cấu hình; không cho xóa chính xác một message business theo arbitrary key ngay lập tức.
- **Log compaction** hướng tới giữ trạng thái mới nhất theo key và tombstone; không bảo đảm physical erasure với SLA cụ thể trừ khi có evidence/vận hành hỗ trợ.
- **DeleteRecords hoặc administrative topic deletion** có phạm vi khác, có thể ảnh hưởng nhiều records/consumer; không dùng như lời giải mặc định để xóa một business message.

**Tombstone là một phần của thiết kế deletion propagation**, không phải bằng chứng đầy đủ của xóa dữ liệu ở mọi nơi.

## 22. Queue, retry, DLQ và message broker khác

Không phải broker nào cũng có Kafka tombstone semantics. Với hệ **work queue**, message thường được xử lý qua **delivery, acknowledgment, visibility/lease, retry và dead-letter**.

### Acknowledgment không phải business deletion

Nếu một worker **ack** một command khỏi queue, nghĩa là broker có thể không phát lại message đó theo delivery semantics; **không chứng minh object nghiệp vụ đã bị xóa**. Ngược lại, xóa một message **trên queue** có thể chỉ xóa **bản event chờ xử lý**, còn dữ liệu ở DB, search hoặc recipient vẫn tồn tại.

### Vấn đề thường gặp

| Tình huống | Rủi ro | Cách giảm |
| --- | --- | --- |
| **Ack trước khi target delete thành công** | Mất lệnh, target còn dữ liệu. | Durable inbox/outbox, ack sau xử lý hoặc có recovery ledger. |
| **Retry nhiều lần** | Double side effects hoặc xóa nhầm version mới. | Idempotency và version-bound target operation. |
| **DLQ không có retention** | Metadata/payload xóa tồn tại lâu, command không được chạy. | DLQ owner, alerts, access, TTL và redrive runbook. |
| **Message out of order** | Event cũ ghi lại nội dung sau tombstone. | Version gating, deletion ledger/source state và replay controls. |
| **Replay nguyên bản raw event** | Tái tạo nội dung đã xóa vào cache/index. | Consumers kiểm tra current deletion state trước materialization. |
| **Queue chứa raw message body** | Lệnh xóa trở thành bản copy PII mới. | Opaque refs + target scope; fetch có quyền khi cần. |
| **Broker backup restore** | Lệnh xóa mất, content cũ hồi sinh. | Restore reconciliation và durable ledger. |

### Backoff và poison messages

Nếu target không khả dụng, dùng **retry có giới hạn, exponential backoff có jitter khi phù hợp, alert và DLQ**, không retry quá nhanh gây tải lớn. Một lệnh có schema sai hoặc tenant không khớp thường cần **quarantine/reject và security review**, không retry vô hạn như lỗi mạng tạm thời.

### Không xóa một queue để xóa một business record

Purge queue có thể làm **mất lệnh cho các records khác** và phá quy trình nghiệp vụ. Xóa message nghiệp vụ phải đi qua **manifest và target-specific deletion**, không dùng administrative queue purge rộng để đáp ứng yêu cầu một bản ghi.

## 23. Search index, cache, preview và embedding

Một message có thể được **index, trích đoạn, nhúng vector, cache hoặc tóm tắt**. Xóa DB row nhưng search vẫn trả snippet là một **lỗi xóa dữ liệu xuyên vòng đời**.

### Những biểu diễn cần kiểm kê

| Derived target | Ví dụ | Cách xác minh phù hợp |
| --- | --- | --- |
| **Full-text index** | Document chứa body, subject, keywords. | Delete theo document ref/version, query/index admin evidence. |
| **Autocomplete/snippet** | Đoạn text lộ nội dung message. | Rebuild/invalidate từ nguồn sau delete, kiểm tra test marker. |
| **Redis/application cache** | Message DTO, conversation timeline, permission decision. | Invalidate tenant/conversation/message keys; xác minh cache miss. |
| **CDN/HTTP cache** | Response chat, attachment preview. | Purge đúng key/path và cache headers, không chỉ TTL ngầm. |
| **Vector database/embedding** | Vector gắn nguồn message, metadata, chunks. | Delete/update theo source_ref/chunk lineage, kiểm tra search không trả nội dung cũ. |
| **AI-generated summary** | Tóm tắt hội thoại chứa trích dẫn message. | Xác định phần dẫn xuất chứa dữ liệu bị xóa; redact/delete/rebuild theo policy. |
| **Notification preview** | Text trong in-app inbox hoặc push history. | Xóa bản managed, xem giới hạn provider/device. |
| **Analytics materialized view** | Các field hoặc count theo message/participant. | Recompute/adjust theo policy; không xóa aggregate độc lập nếu không cần. |

### Embedding không mặc định vô hại

Embedding có thể mang thông tin về nội dung nguồn hoặc cho phép suy luận khi kết hợp metadata/truy vấn. Không tự coi vector là **anonymous** hay có thể giữ vô hạn sau khi message gốc bị xóa. Cần policy về **lineage, key/chunk identifiers, retention, update/delete và test khả năng phục vụ dữ liệu cũ**.

### Cache key/tenant isolation

Một cache key **message:42** dùng chung nhiều tenant có thể xóa nhầm hoặc trả nhầm dữ liệu. Dùng **tenant-aware opaque key** và tránh raw email/phone trong key. Purge theo **message_ref + tenant + version** khi cần; không gọi **flush-all** chỉ để xóa một message của một user.

### Read repair và stale data

Ngay khi primary state là **DELETE_PENDING**, endpoint public nên **không trả message nữa** theo semantics được duyệt. Nếu một cache miss kích hoạt read từ replica lag rồi đưa message vào cache lại, cần **deletion guard** ở read path và version check để ngăn resurrection.

## 24. Attachments, thumbnails, object versions và shared references

File đính kèm có thể tồn tại trong **object storage, preview renderer, thumbnail service, virus-scanning cache, signed URL, CDN, backup và bản download**.

### Một attachment có thể được chia sẻ bởi nhiều message

Nếu hệ thống dùng **content-addressed/deduplicated storage**, hai message có thể tham chiếu cùng object. Xóa attachment khi message A bị xóa có thể làm hỏng message B vẫn còn mục đích giữ hợp lệ. Vì vậy:

1. Xác định **ownership và reference graph** trước khi purge.
2. Loại **reference của message bị xóa** theo scope.
3. Chỉ xóa shared object khi **không còn tham chiếu hợp lệ** và retention/hold cho object đã thỏa.
4. Xử lý **object versions, replica, thumbnail, preview và indexes**.
5. Thu hồi **managed access tokens/URLs** nhưng không tuyên bố xóa download trước đó.
6. Ghi kết quả **per object/per target** và reconcile để tránh orphan data.

### Signed URL không thay xóa

Một signed URL hết hạn có thể ngăn truy cập mới trong kênh được kiểm soát, **không xóa bytes của object** hoặc bản recipient đã tải. Ngược lại, xóa object chính nhưng còn **version cũ công khai** vẫn có nguy cơ phục hồi nội dung. Cần storage lifecycle và quyền version-access phù hợp.

### Xóa file không cần tải về để kiểm tra

Worker có thể xóa theo **trusted object refs** và evidence, không nên tải full attachment vào memory/log chỉ để xác nhận file có tồn tại. Nếu cần xác minh content để phân biệt shared refs, thực hiện với **metadata/lineage** trong vùng tin cậy trước.

### Tên file và URL cũng có thể nhạy cảm

Tránh đặt **customer email, phone, diagnosis, ticket subject** trực tiếp vào object key/path; path xuất hiện trong access logs, audit và backup listing. Với deletion event, chỉ gửi opaque object refs, không danh sách URL có token.

## 25. Email, SMS, push và tin nhắn trên thiết bị

**Không thể áp một lời hứa xóa giống nhau cho mọi kênh.** Một tin nhắn đã rời ứng dụng tới **email, SMS, push provider, hệ điều hành hoặc thiết bị người dùng** có thể nằm ngoài khả năng điều khiển trực tiếp của source.

| Kênh | Source có thể làm | Không thể tự bảo đảm |
| --- | --- | --- |
| **In-app chat** | Ẩn/xóa managed records/views, invalidate cache và thông báo clients. | Screenshot hoặc offline copy của participant đã nhận. |
| **Email nội bộ được quản trị** | Xử lý mailbox/retention theo authority, archive và hold scope. | Thu hồi toàn bộ bản gửi ra bên ngoài và mọi client sync. |
| **Email ngoài tổ chức** | Yêu cầu recipient xóa, revoke portal link nếu dùng, phối hợp theo contract. | Xóa chắc chắn trong mọi inbox/backup của recipient. |
| **SMS** | Xóa application logs/inbound records, yêu cầu provider xử lý theo contract khi có thể. | Xóa tin nhắn đã nhận trên điện thoại người khác. |
| **Push notification** | Xóa in-app notification và hạn chế các future pushes. | Thực thi xóa ở mọi OS notification center hoặc screenshot. |
| **Webhook/event tới đối tác** | Gửi deletion notice có xác thực, nhận outcome. | Consumer thực thi đúng nếu không có enforcement/contract/evidence. |

### “Recall message” cần điều kiện kỹ thuật

Một số ứng dụng có chức năng **recall/delete for everyone**, nhưng semantics phụ thuộc app, kết nối thiết bị, offline state và bản sao đã tạo. Không viết tài liệu kỹ thuật khẳng định xóa ở mọi endpoint trừ khi **khả năng kiểm soát và test thực tế** chứng minh điều đó.

### Xóa nội dung nhưng giữ evidence có giới hạn

Với khiếu nại/sự cố, có thể cần giữ một **audit event/case evidence** theo chính sách riêng. Nếu phải giữ bản gốc dưới một hold hợp lệ, nên **cô lập quyền và mục đích**; không giữ plaintext trong general chat logs để “tiện điều tra”.

## 26. Backup, snapshot và restore chống resurrection

Backup thường không hỗ trợ xóa chính xác một message khỏi mọi snapshot ngay khi nhận yêu cầu; một số bản snapshot là bất biến trong thời hạn giữ. Cần **kế hoạch deletion/reconciliation** phù hợp thay vì tuyên bố “xóa khỏi tất cả backup” khi chưa có evidence.

### Bốn lớp cần kiểm soát

1. **Live data:** ngừng phục vụ message ngay theo semantics của action/policy.
2. **Replica/search/cache:** invalidation, tombstone, eventual consistency bounds và monitoring.
3. **Backup/snapshot:** lifecycle, encryption/key retention, quyền phục hồi và expiry khi đủ điều kiện.
4. **Restore:** phải áp **current deletion ledger/tombstones và policy** trước khi đưa restored data phục vụ API hoặc consumers.

### Restore scenario

~~~text
T0  MSG-042 tồn tại trong primary DB và backup snapshot S1.
T1  Retention kết thúc, deletion operation DEL-042 được duyệt.
T2  Primary + search bị purge, source ledger lưu tombstone v7.
T3  Một sự cố khiến hệ thống restore từ snapshot S1.
T4  Nếu phát lại dữ liệu mà chưa áp DEL-042, MSG-042 có thể xuất hiện.
T5  Restore pipeline replays current deletion ledger/guards,
    giữ message hidden và purge các target bị phục hồi.
~~~

### Thực hành cần có

- **Deletion ledger** phải có khả năng sống sót/đối soát qua disaster recovery trong thời hạn cần thiết, không phụ thuộc duy nhất vào backup cũ.
- Khi restore, **không đưa endpoint public lên trước khi reapply current permission/deletion state** theo kế hoạch.
- Test **restore từ backup chứa một message đã xóa** với synthetic fixture.
- Nếu backup chứa PII ngoài retention được cho phép, owner phải có **lịch hết hạn/purge/key handling** có căn cứ.
- **Không copy production snapshots sang staging** mà bỏ qua classification, masking và mục đích.
- Không coi việc xóa một key encryption duy nhất là giải pháp khi key đang bảo vệ nhiều hồ sơ hợp lệ.

### Không lạm dụng DELETE request để xóa audit chống gian lận

Một restore cần đúng **deletion state**, nhưng không nhất thiết xóa mọi metadata evidence thuộc mục đích giữ độc lập. Audit và deletion ledger cũng phải có **quyền/retention riêng**, không tự phá bằng một API của user.

## 27. Cryptographic erasure: áp dụng khi nào và giới hạn

**Cryptographic erasure** có thể làm dữ liệu mã hóa không thể đọc nếu **vật liệu khóa cần thiết đã được hủy/không còn khả năng truy cập**, nhưng chỉ hữu hiệu khi các điều kiện kỹ thuật được chứng minh.

### Điều kiện cần đánh giá

| Điều kiện | Tại sao quan trọng |
| --- | --- |
| **Dữ liệu thực sự được mã hóa mạnh, toàn diện ở các bản cần erasure** | Nếu có plaintext logs/exports, xóa key không giải quyết. |
| **DEK scope phù hợp** | Hủy key bảo vệ nhiều message còn retention sẽ phá dữ liệu hợp lệ khác. |
| **Không còn bản DEK/KEK có thể dùng** | Cached/plaintext key material, backup key, replicas hoặc key escrow có thể tồn tại. |
| **Không còn alternate decryption path** | Partner có raw plaintext hoặc key khác vẫn đọc được. |
| **Key destruction là irreversible theo thực tế nền tảng** | Disable/revoke grant có thể được bật lại; không đồng nhất với destruction. |
| **Retention/hold đã thỏa** | Không phá nghĩa vụ giữ dữ liệu còn hiệu lực. |
| **Audit evidence phù hợp** | Ghi key scope, operation outcome, limitation, không ghi raw key. |

### Revoke, rewrap và rotate khác nhau

- **Revoke KMS Decrypt grant:** hạn chế key operation mới; không chắc chặn local DEK đã unwrap.
- **KEK rewrap/rotation:** thay lớp bảo vệ DEK; không làm DEK cũ vô hại nếu đã lộ.
- **DEK rotation/re-encrypt:** tạo DEK mới cho ciphertext, có chi phí và quản lý version.
- **Key destruction:** có thể hỗ trợ erasure khi scope/copies/restore đáp ứng; không phải công cụ xóa từng message khi DEK dùng chung.

### Nên đặt crypto-erasure ở đúng tầng

Nếu một message có **DEK riêng, không plaintext copy, không shared key dependency và khóa được hủy đúng**, crypto-erasure có thể là một phần của deletion strategy. Nhưng trên thực tế vẫn cần **metadata/index/cache/attachments/recipient copies cleanup** và không nên gọi đó là xóa toàn hệ khi evidence còn thiếu.

## 28. Deletion notice cho đối tác và bản sao ngoài tổ chức

Khi message đã được chia sẻ cho partner/consumer, hệ thống nguồn có thể gửi **deletion notice** theo contract. Notice không phải lệnh xóa tùy ý được áp đặt qua một endpoint public.

### Contract cho downstream deletion notice

~~~json
{
  "schema": "DownstreamDeletionNotice:v1",
  "notice_ref": "notice-demo-042",
  "deletion_operation_ref": "delete-op-demo-042",
  "recipient_ref": "approved-partner-demo-01",
  "source_asset_ref": "support-message-share-demo",
  "tenant_scope_ref": "tenant-demo-A",
  "shared_copy_ref": "recipient-copy-demo-042",
  "source_asset_version": 7,
  "required_action": "STOP_PROCESSING_AND_DELETE_IF_ELIGIBLE",
  "purpose_ref": "approved_case_processing",
  "issued_at": "2026-12-01T00:00:00Z",
  "acknowledgment_required": true,
  "correlation_ref": "delete-trace-demo-042"
}
~~~

Notice phải được gửi bằng **kênh xác thực và ký/xác minh khi phù hợp**, có **recipient identity và copy_ref** đáng tin; không yêu cầu partner gửi raw copy ngược lại để chứng minh xóa.

### Các kết quả cần phân biệt

| Downstream status | Ý nghĩa |
| --- | --- |
| **NOTICE_SENT** | Source đã gửi notice, chưa chắc partner đã nhận. |
| **NOTICE_ACCEPTED** | Recipient gateway tiếp nhận, chưa chắc xóa. |
| **DELETION_SCHEDULED** | Partner đã lên kế hoạch theo retention/hold và có mốc review. |
| **DELETION_ACKNOWLEDGED** | Partner xác nhận xóa theo phạm vi đã định nghĩa. |
| **DEFERRED_WITH_REASON** | Có lý do/điều kiện giữ hợp lệ cần review. |
| **NO_VERIFIABLE_ACK** | Không có bằng chứng đủ; không giả success. |
| **OUT_OF_DIRECT_CONTROL** | Offline copies/devices nằm ngoài enforcement của nguồn. |

### Copy registry và onward sharing

Một message có thể được **forwarded/quoted/exported** sang recipient khác. Nếu contract cho phép onward sharing theo điều kiện, cần có **chain of recipients/copy ownership** hoặc cách follow-up phù hợp. Nếu source không biết hết bản sao, phải ghi rõ **giới hạn thực tế**, không tuyên bố xóa mọi bản toàn cầu.

### Không để deletion notice thành kênh rò dữ liệu

Không gửi **message body, raw phone/email, full participant list hay attachment** vào notice. Opaque refs vẫn có thể là metadata nhạy cảm; áp **classification, IAM, TLS, retention và logging minimization** cho đường notice.

## 29. Policy-as-data cho Delete message

Một **deletion policy** cần mô tả **action semantics, actor authority, retention gates, target coverage, evidence và deletion timing**. Ví dụ YAML dưới đây minh họa governance, **không tự tạo quyền hay thực thi xóa**.

~~~yaml
policy_id: scoped_message_deletion
policy_version: 3
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
owners:
  data: messaging_data_owner
  security: data_protection_team
  application: messaging_platform
  retention: records_lifecycle_owner
default_decision: deny
asset_scope:
  types:
    - SUPPORT_MESSAGE
    - IN_APP_CHAT_MESSAGE
    - MANAGED_NOTIFICATION
  environments:
    - production
actions:
  DELETE_FOR_SELF:
    require_authenticated_participant: true
    physical_erasure_implied: false
    scope: actor_specific_view_or_copy
  DELETE_FOR_EVERYONE_WHERE_MANAGED:
    require_authorized_sender_or_moderation_case: true
    check_current_conversation_policy: true
    no_guarantee_for_external_offline_copies: true
  PURGE_AFTER_RETENTION:
    require_trusted_retention_workload: true
    require_retention_eligibility: true
    prohibit_purge_while_valid_hold_applies: true
required_checks:
  - authenticated_actor_or_workload
  - trusted_tenant_conversation_and_message_scope
  - permitted_action_for_current_actor
  - current_message_version
  - approved_retention_and_processing_conditions
  - legal_or_investigation_hold_check
  - source_and_derived_copy_inventory
  - no_non_overridable_prohibition
manifest:
  immutable_after_decision: true
  include_targets_from_trusted_inventory: true
  limit_to_authorized_tenant_message_and_version: true
  exclude_raw_message_body: true
  include_owned_attachments_and_previews_if_applicable: true
execution:
  durable_intent_and_transactional_outbox: required
  trust_and_schema_validation: required
  target_inbox_idempotency: required
  target_result_tracking: required
  retry_with_backoff_and_escalation: required
  fail_closed_on_unknown_actor_scope_or_policy: true
  prevent_replay_resurrection: true
  prohibit_unbounded_bulk_delete: true
evidence:
  minimum_target_result:
    - target_ref
    - operation_ref
    - asset_version
    - outcome
    - verification_method
    - occurred_at
  store_raw_content: false
  store_raw_keys_or_credentials: false
  audit_retention_ref: approved_deletion_evidence_schedule
copy_lifecycle:
  source_logical_visibility: immediate_after_accepted_transition_if_policy
  managed_cache_and_index: scoped_invalidation_and_verification
  attachments: owner_and_shared_reference_aware
  backups: approved_retention_and_restore_reconciliation
  external: contract_based_notice_ack_and_scope_limitation
review_triggers:
  - new_message_type_or_attachment_storage
  - new_search_or_embedding_pipeline
  - recipient_or_partner_changed
  - retention_or_hold_policy_changed
  - broker_or_backup_configuration_changed
  - repeated_deletion_target_failures
  - data_leak_or_replay_resurrection_incident
~~~

### Đối chiếu policy với các điểm thực thi

| Policy concern | Nơi thực thi cần có |
| --- | --- |
| **Actor/action** | Authentication + application authorization + trusted service roles. |
| **Tenant/message/version** | Domain service, repository query, deletion manifest, consumer verifier. |
| **Retention/hold** | Lifecycle/policy service với nguồn trạng thái cập nhật. |
| **Durable deletion intent** | DB transaction với outbox/ledger. |
| **Target execution** | DB/search/cache/object/broker/partner-specific workers. |
| **Idempotency/replay** | Inbox/operation ledger, tombstone/version checks, restore reconciliation. |
| **Audit** | Safe event/ledger per target, protection and retention. |
| **External copies** | Recipient registry/contract, notice, acknowledgment, limitations. |

**Việc YAML có dòng fail_closed hoặc store_raw_content=false không chứng minh hệ thống thực thi thật.** Cần **contract tests, source inspection, runtime audit và drills** cho từng đường.

## 30. Audit deletion: bằng chứng mà không giữ lại nội dung cần xóa

Một bài toán khó là **chứng minh đã xóa nhưng không ghi lại dữ liệu bị xóa** vào log/audit. Cách tiếp cận là giữ **minimal reference, decision, target outcome, timing và verification method**, không giữ raw body/attachment.

### Event minh họa

~~~json
{
  "event_ref": "deletion-audit-demo-042",
  "operation_ref": "delete-op-demo-042",
  "decision_ref": "authorized-delete-decision-demo-042",
  "actor_ref": "retention-worker-demo-02",
  "workload_ref": "messaging-deletion-coordinator",
  "tenant_scope_ref": "tenant-demo-A",
  "asset_type": "SUPPORT_MESSAGE",
  "message_ref": "message-demo-042",
  "asset_version": 7,
  "policy_ref": "scoped_message_deletion:v3",
  "action": "PURGE_AFTER_RETENTION",
  "target_ref": "attachment-store",
  "outcome": "PHYSICAL_PURGE_CONFIRMED",
  "verification_method": "managed_object_version_inventory",
  "correlation_ref": "delete-trace-demo-042",
  "occurred_at": "2026-12-01T00:02:00Z"
}
~~~

**Toàn bộ ID là giả.** Các refs và timestamps vẫn có thể liên kết tới cá nhân/hoạt động nhạy cảm. Vì vậy audit phải có **classification, IAM, encryption, integrity, retention và delete schedule** riêng; không tự coi metadata là dữ liệu công khai.

### Không dùng audit của một target để kết luận mọi target

DB ghi **DELETE affected 1 row** không chứng minh Search, Cache, Attachments hoặc external recipient đã xóa. Kafka ghi **tombstone** không xác minh một vector DB downstream đã xóa chunks. Một target báo **HTTP 202** chỉ chứng minh tiếp nhận request theo ngữ nghĩa endpoint, không chứng minh purge hoàn tất.

### Bằng chứng khác nhau theo target

| Target | Evidence có thể dùng | Giới hạn |
| --- | --- | --- |
| **Primary DB** | Scoped row state/readback/query, operation ID. | Physical pages/backups không tự được chứng minh. |
| **Search index** | Index query by source_ref/version không còn trả content. | Snapshot/segments/reindex path riêng. |
| **Cache** | Cache key invalidation/miss, TTL policy. | Replica/other cache/previous client memory. |
| **Object storage** | Object/version listing/access test, lifecycle job receipt. | External downloads và storage backup khác. |
| **Broker** | Tombstone processed, topic retention/consumer offsets. | Raw records có thể còn trong log segments/backups. |
| **Partner** | Scoped deletion acknowledgment hoặc contractual report. | Không bảo đảm mọi offline device copy bị xóa. |
| **Backup** | Snapshot lifecycle/restore tests/ledger reconciliation. | Không giả định tức thì với backup bất biến. |

### Data minimization cho security evidence

Không in full **message body, email/phone, attachment name chứa PII, access token, key material hay ciphertext không cần** vào stacktrace, tracing, dead-letter hoặc incident ticket. Nếu cần evidence raw theo một case hợp lệ, lưu trong **kho riêng có approval, mục đích và retention**, không phải general application logs.

## 31. Metrics và SLO: theo dõi quá trình xóa thật

**Số lượng API DELETE trả 200/202** không đo hiệu quả xóa xuyên vòng đời. Cần theo dõi từ request đến target outcomes, có cả **unknown và deferred**.

| Metric | Ý nghĩa | Không suy ra |
| --- | --- | --- |
| **Deletion requests received** | Số request theo asset/action/tenant. | Tất cả hợp lệ hoặc đều cần hard delete. |
| **Authorization denial rate** | Tỷ lệ bị từ chối vì actor/scope/policy. | Có tấn công nếu chỉ dựa vào số deny. |
| **Eligible vs held/deferred** | Trường hợp có thể xóa và trường hợp cần giữ. | Hold hợp lệ nghĩa là raw data được dùng tự do. |
| **Managed target coverage** | Bao nhiêu target có trong inventory/manifest so với tổng target đã biết. | Không có shadow copies ngoài inventory. |
| **Logical non-servability latency** | Thời gian từ decision đến API/index không còn trả content. | Physical bytes đã được xóa. |
| **Target purge latency** | Thời gian đến physical purge theo evidence của target. | Bản sao ngoài target đó cũng đã purge. |
| **Pending/retry/DLQ age** | Lệnh xóa chưa hoàn tất có tồn quá lâu không. | Lệnh ở DLQ không tự xử lý. |
| **Tombstone consumption lag** | Consumer đã xử lý các deletion marker tới đâu. | Broker log segments đã physical erase. |
| **Restore resurrection test coverage** | Restore cũ có reapply ledger không. | Mọi backup/copy đều được bao phủ nếu chỉ test một snapshot. |
| **External deletion follow-up** | Notices/acks/pending/unverifiable copies. | Ack đồng nghĩa xóa mọi offline copies. |
| **Over-retained deletion evidence** | Ledger/log/quarantine giữ quá lịch. | Cần giữ bản raw đến khi xong audit. |
| **Deletion outcome reconciliation** | Tỷ lệ operations có kết quả đủ theo scope. | Thiếu evidence mà vẫn được gọi 100% success. |

### Công thức minh họa

~~~text
managed_target_confirmation_rate =
    count(managed_targets_with_required_confirmed_outcome)
    / count(managed_targets_required_by_approved_manifests)

reconciled_operation_rate =
    count(operations_with_all_required_target_outcomes_reconciled)
    / count(eligible_operations_in_defined_cohort)

oldest_pending_age =
    now - min(created_at of pending_in_scope_operations)

logical_visibility_delay =
    timestamp(first_confirmed_nonservable_state)
    - timestamp(authorized_deletion_intent)
~~~

Khi mẫu số 0, dùng **NO_DATA/NOT_APPLICABLE** thay vì tự báo 100%. Phải định nghĩa **scope, time window, target set, evidence method và known gaps**. Với external copies không kiểm chứng, báo **PARTIAL/UNKNOWN** thay vì ép vào chỉ số hoàn thành.

### SLO cần gắn đúng trạng thái

Có thể định nghĩa SLO **ngừng phục vụ content trong ứng dụng trong một khoảng thời gian** và SLO **xóa managed targets theo schedule** riêng. **Backup expiry** hoặc **external recipient follow-up** có thể có thời hạn khác và không nên bị giấu sau một trạng thái “done” chung.

## 32. Failure modes, security incident và safe behavior

Xóa dữ liệu là thao tác có thể không thể đảo ngược; một lệnh xóa giả hoặc quá rộng cũng nguy hiểm như một lần lộ dữ liệu. Vì vậy cần **bảo vệ chống unauthorized destruction** đồng thời bảo đảm **không giữ thừa dữ liệu**.

### Bảng lỗi và phản ứng

| Tình huống | Phản ứng đúng hướng |
| --- | --- |
| **User không có object permission** | Deny, không xóa, phản hồi không lộ message của tenant khác. |
| **Delete command giả** | Reject tại consumer, audit nguồn/scope, xử lý security event. |
| **Missing retention policy** | Hold/review; không hard-delete theo phỏng đoán, không giữ vô hạn không owner. |
| **Legal hold đang active** | Deferred/restricted theo đúng hold, không phá evidence. |
| **Manifest thiếu derived target** | Báo coverage gap, cập nhật inventory/plan và remediation. |
| **Primary DB deleted, outbox chưa publish** | Relay/retry từ durable outbox; không mất deletion intent. |
| **Duplicate command** | Idempotency check, không xóa message mới cùng ID. |
| **Out-of-order events** | Version/tombstone guard, chống materialize lại content cũ. |
| **Search unavailable** | Retry có backoff, mark PARTIAL; nonservable guard ở read path. |
| **Object storage lỗi delete version** | Partial outcome, retry/escalation, không báo full purge. |
| **DLQ tăng không owner** | Alert, manual review, redrive có kiểm soát, retention policy. |
| **KMS/key unavailable** | Không bỏ auth hay dùng key hardcoded; chọn phương pháp phù hợp target và report. |
| **Audit sink lỗi** | Durable metadata buffer/outbox hoặc safe hold theo risk policy; không log raw. |
| **Partner không acknowledgment** | External pending/unknown, contract follow-up, không tự success. |
| **Restore tái xuất hiện message** | Tạm ngừng read/egress cần thiết, reapply ledger và điều tra root cause. |
| **Bulk delete quá scope** | Ngừng jobs, khoanh vùng affected records, bảo vệ evidence và incident/recovery workflow. |

### Runbook khi phát hiện message đã xóa xuất hiện lại

1. **Contain** các endpoint/consumer reindexing hoặc job đang tái tạo bản cũ theo mức cần thiết.
2. **Xác định version và source** tái xuất hiện: replica, search rebuild, event replay, backup restore, cache hoặc partner sync.
3. **Đối chiếu deletion ledger/manifest**: operation, thời điểm, actor/policy, target outcomes và gaps.
4. **Ngăn future resurrection** bằng tombstone/version guard trước khi cleanup hiện trạng.
5. **Xóa lại target cần thiết** theo scope có quyền, tránh dùng bulk admin delete ngoài manifest.
6. **Kiểm tra audit/incident impact**: dữ liệu đã được phục vụ lại cho ai, kênh nào, có bản copy mới không.
7. **Sửa root cause**: ordering, replay, restore, key scope, failed event, race, stale cache.
8. **Regression tests và evidence**: chứng minh các lệnh cũ không re-create, trạng thái target được cập nhật trung thực.

### Không dùng sự cố để xóa bằng chứng trái quy trình

Một incident có thể khiến phải **contain message chứa secret**, rotate token và hạn chế truy cập. Không tự xóa mọi log/audit liên quan chỉ để “dọn sạch”, vì có thể cần giữ metadata/evidence đúng policy để điều tra. Điều quan trọng là **cô lập, tối thiểu hóa và lưu giữ có căn cứ**.

## 33. Threat model: rò rỉ và phá hủy dữ liệu trong delete pipeline

Delete pipeline có rủi ro hai chiều: **không xóa đủ** làm lộ/giữ thừa dữ liệu; **xóa quá quyền** làm mất dữ liệu hợp lệ hoặc phá chứng cứ.

| Threat | Kịch bản | Control |
| --- | --- | --- |
| **Unauthorized deletion** | Caller đoán message ID rồi xóa tenant khác. | Per-object/tenant authorization, safe response, audit. |
| **Privilege escalation via worker** | Caller yêu cầu deletion service dùng DB admin quyền cao. | Trusted manifest, producer verification, narrow IAM. |
| **Bulk/wildcard deletion** | Command có target “all messages”. | Scope allowlist, batch approval, hard safety checks. |
| **Replay of stale deletion command** | Command v2 đến sau message ref được tái sử dụng cho v5. | Asset/version binding, unique IDs, version guard. |
| **Deletion bypass** | Client chỉ ẩn UI, server vẫn phục vụ qua API khác. | PEP/read path controls, deletion ledger. |
| **Reconstruction** | Consumer replays old event sau tombstone. | Tombstone/version-aware materialization. |
| **Sensitive deletion metadata** | Event chứa email/phone trong key/log. | Opaque refs, metadata minimization, ACL/retention. |
| **Evidence tampering** | Operator sửa outcome thành COMPLETED dù target lỗi. | Role separation, protected audit, reconciliation. |
| **Backdoor retention** | Backup/export/test tiếp tục giữ data vô thời hạn. | Copy inventory, schedule, delete/restore guard. |
| **Compromised recipient** | External copy không bị xóa hoặc forward. | Recipient contract, notice/ack, incident response, report limits. |
| **Concurrency race** | Edit/restore chạy cùng purge. | Version checks, state machine, transaction boundaries. |
| **Denial of service by mass-delete** | Bot lặp request phá workload hoặc xóa nhầm. | Rate limits, permission, quotas, anomaly detection. |

### Principle of least authority

Target **search-index** chỉ cần quyền xóa **document thuộc scope được quản trị**, không cần quyền xóa DB hoặc object storage. **Attachment worker** chỉ nên xóa object đã đối chiếu ownership/ref count. **Retention coordinator** cần quyền quyết định/điều phối, không nhất thiết phải đọc mọi plaintext.

### Separation of duties và break-glass

Với một **high-impact bulk deletion**, có thể cần **người duyệt độc lập, change review, dry run/manifest preview, rate cap và giám sát**. Nếu phải dùng break-glass để ngừng lộ dữ liệu nghiêm trọng, vẫn cần **incident scope, expiry, approval/hậu kiểm và hard prohibitions**, không trao permanent delete-all grant.

## 34. Ma trận kiểm thử Delete message

Kiểm thử cần có **positive, negative, failure, consistency, timing, restore và retention**. Mỗi trường hợp sử dụng **fixture dữ liệu giả**, không xóa content thật trong môi trường production chỉ để chứng minh code hoạt động.

| Nhóm | Kịch bản | Kết quả kỳ vọng |
| --- | --- | --- |
| **Delete own message** | Sender có quyền xóa message trong scope hợp lệ. | Đúng action semantics; operation/evidence được ghi. |
| **Delete for me** | Recipient yêu cầu ẩn message trong view cá nhân. | Không xóa message của participant khác nếu không được phép. |
| **Delete for everyone** | Sender/moderator được cấp action rộng hơn. | Managed views bị xử lý đúng, external offline copies không bị hứa xóa tuyệt đối. |
| **No authentication** | Caller không có identity hợp lệ. | Deny, không phát command. |
| **Wrong sender** | Một participant cố xóa message do người khác tạo. | Deny nếu policy không cấp quyền. |
| **Wrong tenant** | Tenant A gửi message_ref thuộc tenant B. | Deny trước state change; không leak metadata. |
| **Wrong conversation** | Message_ref đúng nhưng conversation_ref không khớp. | Không xóa, không sửa cross-thread. |
| **Missing object relation** | Caller không thuộc conversation nhưng biết ID. | Deny. |
| **Admin out of scope** | Admin của team A cố xóa thread team B. | Deny theo authority, không tự tin global role. |
| **Active retention** | Message còn nghĩa vụ giữ. | Restrict/defer đúng policy, không hard-purge trái điều kiện. |
| **Valid legal hold** | Record thuộc case có hold. | Không phá dữ liệu thuộc hold, audit reason tối thiểu. |
| **Hold released** | Hold kết thúc; retention đã hết. | Đánh giá lại và tiếp tục workflow theo policy. |
| **Already deleted** | Cùng request gửi lại. | Idempotent, không xóa thêm record khác. |
| **Stale row version** | Command cho v5 trong khi record current v7. | Không xóa v7; reconcile/deny phù hợp. |
| **Message ID reused** | New object mang cùng string ID nhưng khác version/identity. | Không bị lệnh xóa cũ ảnh hưởng. |
| **Duplicate commands** | Broker gửi cùng command hai lần. | Consumer an toàn, outcome nhất quán. |
| **Out-of-order events** | MessageUpdated v4 đến sau tombstone v7. | Không materialize lại raw message. |
| **One target unavailable** | DB xóa, search outage. | Workflow PARTIAL, retry/escalate; không full success. |
| **Outbox relay crashes** | Intent đã commit, message chưa publish. | Relay phục hồi và dispatch, không mất deletion intent. |
| **Outbox duplicate publish** | Publish thành công nhưng update flag thất bại. | Inbox idempotency, không xóa quá scope. |
| **DLQ accumulated** | Target job bị lỗi liên tục. | Alert, owner, controlled redrive, không giữ command vô hạn. |
| **Kafka compacted topic** | Tombstone được gửi cho một key. | Materialized view loại key; không báo physical purge segments ngay. |
| **Kafka consumer lag** | Consumer offline rồi quay lại. | Reconcile deletes theo retention/version, không revive bản cũ. |
| **Non-compacted topic** | Dùng retention-only topic cho business content. | Không kỳ vọng tombstone per-key tự xóa mọi message. |
| **Queue ack before success** | Worker ack rồi target fail. | Durable ledger/retry vẫn giữ pending deletion. |
| **Cache race** | Cache miss lấy từ replica lag sau source delete. | Read path/deletion guard không phục vụ raw message. |
| **Search snippet** | Original doc xóa nhưng snippet/index cache còn. | Snippet bị invalidated, query trả đúng trạng thái. |
| **Vector chunks** | Message tạo nhiều embeddings/chunks. | Xóa/điều chỉnh derived entries theo lineage. |
| **AI summary** | Summary chứa nguyên đoạn message đã xóa. | Xem policy và xử lý summary phù hợp; không silently leak. |
| **Shared attachment** | Hai messages trỏ cùng object. | Xóa reference của message A, không xóa object còn dùng bởi B. |
| **Attachment versions** | File có nhiều versions/thumbs/previews. | Đánh giá/xử lý tất cả target versions trong scope. |
| **Link expires** | Signed URL hết hạn nhưng object còn. | Không báo file đã bị purge nếu chỉ revoke access. |
| **Email outside org** | Tin đã gửi tới external mailbox. | Source/managed targets được xử lý; external follow-up/limitations rõ. |
| **Push device offline** | Client chưa nhận deletion update. | Managed backend không phục vụ message; không hứa xóa screenshot/device offline. |
| **Secret accidentally sent** | Message chứa token giả bị đánh dấu. | Rotate/revoke token theo runbook; xóa content không được coi là đủ. |
| **Audit no raw body** | Fixture chứa marker nhận diện giả. | Marker không xuất hiện trong audit/log/DLQ. |
| **Deletion metadata privacy** | Event key chứa phone giả. | Test fail; thay bằng opaque key/ref. |
| **Backup restore** | Restore snapshot trước khi xóa. | Reapply current deletion ledger trước khi phục vụ. |
| **Backup immutable** | Snapshot chưa thể physical purge ngay theo plan. | DEFERRED_WITH_POLICY + lifecycle evidence, không giả xóa. |
| **Crypto-erasure shared DEK** | Key bảo vệ nhiều message còn hợp lệ. | Không hủy key gây mất dữ liệu ngoài scope. |
| **Partner acknowledgment missing** | Source gửi deletion notice, partner chưa phản hồi. | EXTERNAL_PENDING/UNKNOWN, không full success. |
| **Unauthorized deletion command** | Caller forged event tới worker. | Reject theo producer IAM/trust và manifest scope. |
| **Bulk delete attempt** | Request xóa mọi tenant hoặc hàng triệu records. | Authorization/change review/quotas, ngăn wildcard. |
| **Unknown derived target** | Hệ có thêm search pipeline mới chưa inventory. | Coverage gap được báo, không tuyên bố hoàn tất mọi nơi. |
| **Audit retention expires** | Ledger đủ thời gian giữ có căn cứ. | Cleanup theo policy không làm revive dữ liệu cũ. |
| **Temporary test data** | Staging fixture và CI artifacts. | Xóa đúng env, không tác động production, không còn raw data thật. |

### Quan sát kiểm thử phải đến từ target thực tế

Một test **DELETE API returns 202** chỉ xác minh tiếp nhận workflow. Để kiểm chứng từng loại kết quả, phải quan sát **primary readback, search, cache, object versions, queue/consumer, target ledger, recipient status và restore guard** phù hợp với target. Nếu không có quyền kiểm chứng một bản ngoại vi, đánh dấu **NOT_VERIFIABLE**, không tự suy PASS.

### Kiểm tra negative side effects

Với ca thiếu quyền, ngoài assert HTTP status cần kiểm tra **không có DB state change, outbox entry, deletion command, object delete call hay audit chứa raw PII**. Một unauthorized DELETE đã thực thi rồi mới trả 403 vẫn là lỗi nghiêm trọng.

## 35. Gherkin: tiêu chí nghiệm thu

~~~gherkin
Feature: Authorized and auditable deletion of messages

  Scenario: A participant can hide a message only for themselves
    Given a message belongs to a conversation with multiple participants
    And the requester is authorized for DELETE_FOR_SELF only
    When the requester deletes the message for themselves
    Then the requester's view is updated
    And other participants' authorized views remain unchanged
    And no global purge is reported

  Scenario: An unauthorized actor cannot delete another tenant's message
    Given tenant A's actor knows a message reference owned by tenant B
    When the actor submits a delete request for that reference
    Then the request is denied before any data mutation
    And no deletion command is emitted to downstream targets

  Scenario: A valid hold defers a physical purge
    Given an approved retention rule would otherwise purge the message
    But a valid specific hold still applies
    When the retention worker evaluates deletion eligibility
    Then physical purge is deferred for the held scope
    And the reason and next review are recorded with safe metadata
    And unrelated copies are handled according to their own policies

  Scenario: Deletion intent survives broker downtime
    Given the primary database can commit deletion intent and outbox
    And the broker is unavailable
    When an authorized deletion is requested
    Then a durable pending deletion operation remains
    And the outbox relay can dispatch it after recovery
    And the API does not claim every target is already purged

  Scenario: Duplicate commands are idempotent
    Given a target already processed deletion operation X for message version 7
    When the same trusted command is delivered again
    Then the target returns its existing scoped outcome
    And no unrelated record is deleted

  Scenario: An old command cannot delete a recreated message
    Given an old delete command targets version 5 of message M
    And the current message with reference M is a distinct version 9
    When the command reaches the target
    Then version and identity guards reject a destructive action on version 9
    And the result is recorded for reconciliation

  Scenario: A late event cannot recreate deleted content
    Given a durable deletion tombstone exists for message M version 7
    And the search consumer has applied the deletion
    When a delayed MessageUpdated event for version 4 is replayed
    Then the consumer does not reinsert the deleted message
    And the index remains nonservable for that content

  Scenario: Attachments use reference-aware deletion
    Given two valid messages refer to the same managed attachment object
    When one message is deleted
    Then only its authorized reference is removed
    And the attachment bytes are not destroyed while another valid reference remains

  Scenario: Search and previews follow source deletion
    Given a message body appears in search snippets and an in-app preview
    And its managed deletion is authorized
    When the target deletion workers finish
    Then the message is not returned by the managed source API
    And the affected search and preview targets no longer serve the content
    And their outcomes are recorded separately

  Scenario: Tombstone does not assert immediate physical erasure
    Given a Kafka compacted topic contains previous records for a message key
    When a tombstone for the key is published
    Then consumers apply the logical deletion according to their contract
    And the system does not claim all log segments and backups are instantly purged

  Scenario: External recipient follow-up is distinct from source deletion
    Given an external recipient previously downloaded a message transcript
    When the source completes deletion of managed targets
    Then the recipient is notified as required by contract
    And its acknowledgment or unknown state is tracked separately
    And deletion of offline copies is not claimed without evidence

  Scenario: Restore cannot resurrect a deleted message
    Given a backup contains a message that was deleted after the backup
    And the current deletion ledger records its deletion scope
    When the old backup is restored
    Then current deletion state is reconciled before serving data
    And the deleted message does not reappear in the active view

  Scenario: Deletion evidence does not preserve raw message content
    Given a synthetic message body includes a distinctive test marker
    When the deletion workflow executes and records outcomes
    Then audit and deletion command events contain only approved metadata
    And the test marker is not copied into general logs or dead-letter payloads
~~~

**Các scenario là acceptance criteria**, không khẳng định đã được chạy trong module thực. Cần triển khai test fixtures/observability tương ứng, dùng **key và dữ liệu giả của môi trường kiểm thử**, không tạo bản sao production message trong CI.

## 36. Tình huống xuyên suốt: xóa một message trong nền tảng hỗ trợ đa tenant

### 36.1. Bối cảnh

Một nền tảng hỗ trợ khách hàng đa tenant lưu:

~~~text
tenant_ref, conversation_ref, message_ref, message_version,
sender_ref, participant_refs, body_ciphertext, body_key_ref,
attachment_refs, created_at, edited_at, lifecycle_state,
retention_ref, hold_ref
~~~

Các thành phần:

- **Support API**: hiển thị thread cho khách và agent có quyền.
- **Messages DB**: bản nguồn, revisions và lifecycle state.
- **Search + Vector Index**: tìm kiếm, phân đoạn và tóm tắt liên quan nội dung.
- **Redis + Preview Service**: cache timeline và nội dung trích đoạn.
- **Attachment Store**: object, thumbnails và versioning.
- **Broker**: sự kiện cập nhật, notification và deletion commands.
- **Email/Push Provider**: thông báo đã gửi cho người nhận.
- **Audit/Deletion Ledger**: quyết định, outcomes và retention evidence.
- **Backup/Disaster Recovery**: snapshots của DB, object và event state.
- **Partner Portal**: một số cuộc hội thoại đã được xuất/đồng bộ theo mục đích.

Một khách yêu cầu **xóa message M-DEMO-042** vì họ đã vô tình gửi **một mã xác thực giả trong bài tập**. Message đã được hiển thị cho support agent, tạo thumbnail attachment, index vào search, có preview trong in-app notification và đã được include trong một transcript export.

### 36.2. Thiết kế sai ban đầu

~~~text
DELETE /messages/M-DEMO-042
    -> DELETE FROM messages WHERE id = 'M-DEMO-042'
    -> return HTTP 200 "Deleted everywhere"
~~~

**Các vấn đề:**

1. Không kiểm tra **tenant/conversation owner/actor**.
2. Không xét **retention và legal hold**.
3. Không xử lý **search, vector chunks, cache, attachment, preview, export**.
4. Không có **deletion manifest/operation ledger**; mất nguồn để reconcile.
5. Broker có thể replay **MessageCreated** cũ rồi tái tạo index.
6. Không phân biệt **source-managed copy** với email/recipient offline copy.
7. Không có evidence để chứng minh “Deleted everywhere”; lời hứa đó không chính xác.
8. Xóa một mã xác thực khỏi message **không vô hiệu hóa mã/token đã bị lộ** nếu còn dùng được.

### 36.3. Quy trình mục tiêu

**Bước A — Xác thực và phân loại yêu cầu:** backend xác minh requester thuộc tenant, có quyền phù hợp với message/case; quyết định **DELETE_FOR_EVERYONE_WHERE_MANAGED** hay **DELETE_FOR_SELF**. Message được xét classification, retention và hold. Nếu là secret thật, kích hoạt **credential rotation/revocation + incident workflow** phù hợp.

**Bước B — Không tiếp tục phục vụ:** chuyển trạng thái source theo policy sang **DELETE_PENDING/DELETED_LOGICAL** và bảo đảm các endpoint đọc không trả body nữa trong scope được duyệt, kể cả qua replica/cache path.

**Bước C — Lập manifest:** giữ opaque refs cho **DB revisions, search doc, vector chunks, Redis keys, notification preview, attachment refs/versions, managed export, backup schedule và external follow-up**.

**Bước D — Durable commands:** trong transaction có outbox, ghi **operation_ref + target/asset version**; relay gửi commands đến workers có quyền.

**Bước E — Xóa theo target:** mỗi worker xử lý idempotently, trả **CONFIRMED_NOT_SERVABLE, PHYSICAL_PURGE_CONFIRMED, DEFERRED_BY_POLICY hoặc UNKNOWN** phù hợp. Attachment được kiểm tra **shared reference**; export/recipient offline được xử lý riêng.

**Bước F — Reconcile:** theo dõi retry/DLQ, consumer replay guards, backup restore reconciliation, partner notices/acks, và audit metadata không chứa body.

**Bước G — Thông báo kết quả đúng scope:** người dùng nhận trạng thái kiểu **“Nội dung không còn hiển thị trong các khu vực ứng dụng được quản lý; một số bản sao/nguồn bên ngoài được xử lý theo chính sách tương ứng”** khi điều đó thực sự được xác minh, thay vì “xóa khỏi mọi thiết bị”.

### 36.4. Sequence diagram

~~~mermaid
sequenceDiagram
    actor U as Authorized requester
    participant API as Support API / Policy
    participant DB as Messages DB and ledger
    participant OB as Transactional outbox
    participant Q as Broker
    participant T as Target workers
    participant X as Search / Cache / Attachments
    participant R as Recipient follow-up
    participant AUD as Scoped outcome audit
    U->>API: Delete message M with action
    API->>API: Verify actor, tenant, relation and retention
    API->>DB: Write scoped deletion intent and visibility state
    DB->>OB: Commit target commands with the intent
    API-->>U: 202 Accepted, operation reference
    OB->>Q: Publish deletion commands
    Q->>T: Deliver target-specific command
    T->>T: Validate issuer, scope, version and idempotency
    T->>X: Delete/invalidate exact managed representation
    X-->>T: Target-scoped outcome
    T->>AUD: Record safe outcome, no plaintext
    T-->>Q: Acknowledge after durable processing
    T->>DB: Update operation/target status
    DB->>R: Issue recipient notice when required
    R-->>DB: Acknowledgment or pending/unknown
    U->>API: Get deletion operation status
    API->>DB: Read authorized summary
    API-->>U: Verified managed outcomes and pending limits
~~~

**Sơ đồ là mô hình khái niệm**, không khẳng định **DB → outbox → broker** có một global transaction. Outbox record phải được commit **cùng dữ liệu DB phù hợp**, relay/consumer dùng idempotency; flow thực tế có thể ghi audit trước/sau bước khác và dùng inbox.

### 36.5. Các biến thể phải tính

| Biến thể | Cách xử lý |
| --- | --- |
| **Message đang bị hold hợp lệ** | Không hard purge trái quy định; cô lập access theo đúng purpose, đặt status deferred. |
| **Agent muốn xóa toàn bộ thread** | Không kế thừa quyền từ xóa message; cần scope/authorization/approval riêng. |
| **Attachment dùng chung** | Không phá dữ liệu vẫn có legitimate reference; xóa riêng ref/copy phù hợp. |
| **Search worker offline** | PARTIAL + retry và API read guard; không báo all targets complete. |
| **Command v5 đến sau message v8** | Version/identity check, tránh xóa v8. |
| **Backup chứa message cũ** | Restore phải apply tombstone/ledger trước public serving. |
| **Recipient đã chụp ảnh màn hình** | Không thể cam kết thu hồi; incident/communication theo policy nếu cần. |
| **Delete audit quá hạn** | Giữ đủ evidence cần thiết theo lịch riêng, rồi xóa metadata đúng hạn. |

### 36.6. Dấu hiệu bài toán được giải quyết tốt

Hệ thống có thể trả lời: **ai yêu cầu, xóa action nào, trên message/version nào, vì purpose/retention gì, target nào đã xác nhận, target nào còn deferred, external copy nào không kiểm chứng được, khi restore liệu dữ liệu có sống lại không**. Nếu chỉ trả lời **“DELETE query đã chạy”**, thiết kế còn thiếu.

## 37. Bài tập thực hành: Delete message trong nền tảng đặt lịch đa tenant

### 37.1. Đề bài

Một nền tảng đặt lịch có chat giữa khách, nhân viên hỗ trợ và cơ sở cung cấp dịch vụ. Mỗi message gồm:

~~~text
message_ref, tenant_ref, conversation_ref, sender_ref,
participant_refs, body, attachment_refs, message_version,
created_at, last_edited_at, lifecycle_state,
retention_ref, hold_ref
~~~

Hạ tầng có **PostgreSQL, Redis, Kafka topic có và không có compaction, Search Index, Vector Store, Object Storage, Push Provider, Audit, Backup và Partner API**. Một số message có thể chứa **số điện thoại, địa chỉ, ghi chú tự do hoặc secret gửi nhầm**. System có lựa chọn **Delete for me, Delete for everyone, Auto-delete after retention**.

Thiết kế hiện tại:

~~~text
1. DELETE /messages/{id} chỉ kiểm tra role USER.
2. SQL DELETE chỉ lọc message_ref, không lọc tenant.
3. API trả ngay "erased everywhere".
4. Nếu search worker lỗi, hệ thống bỏ qua.
5. Kafka event mang toàn bộ message body "để consumer biết xóa gì".
6. Nếu xuất hiện lỗi, worker retry không version check.
7. Cache lưu full DTO với key chỉ theo message_ref.
8. File attachment bị xóa dù một message khác còn tham chiếu.
9. Push notification chứa đoạn preview raw, không có copy map.
10. Audit lưu nguyên body trước khi DELETE.
11. Restore backup cũ làm message xuất hiện trở lại.
12. Retention hold chỉ là một checkbox frontend.
13. DLQ không có owner hoặc retention.
14. Một admin có thể TRUNCATE toàn bảng để "dọn nhanh".
~~~

### 37.2. Nhiệm vụ của người học

1. Phân biệt ba action **DELETE_FOR_SELF, DELETE_FOR_EVERYONE_WHERE_MANAGED, PURGE_AFTER_RETENTION** và quyền tương ứng.
2. Lập **data map** của message từ DB tới search, vector, Redis, attachments, push, Kafka, export, partner và backup.
3. Xác định **classification/retention/hold** cần kiểm tra cho message và từng bản sao.
4. Viết **deletion request contract** chỉ có references, action, reason code; actor/tenant phải resolve tin cậy.
5. Nêu vì sao **role USER** không thể thay per-message/tenant/conversation authorization.
6. Thiết kế **immutable deletion manifest** theo message version, owned attachments và derived targets.
7. Tạo **state machine** phân biệt request, authorized, deferred, in progress, partial, confirmed và external pending.
8. Mô tả **transactional outbox** và vì sao không gửi Kafka trước khi DB intent commit nếu không có chiến lược consistency.
9. Thiết kế **consumer inbox** có idempotency theo operation + target + asset version.
10. Giải thích **Kafka tombstone** khi dùng log compaction, và giới hạn của tombstone đối với physical erase.
11. Viết **SQL tenant/version guards** cho chuyển trạng thái và purge; không dùng DELETE thiếu WHERE tenant.
12. Viết **Spring service** kiểm tra policy trước khi lập lệnh, và **target worker** kiểm tra trusted producer.
13. Thiết kế **search/vector/cache deletion** có lineage; tránh nội dung cũ xuất hiện qua index rebuild.
14. Xử lý **shared attachment** và storage object versions/thumbnail/ref counts.
15. Nêu khả năng/giới hạn khi xóa **email, push và recipient offline copies**.
16. Đề xuất **copy/target outcome ledger** không lưu raw message body nhưng hỗ trợ reconciliation.
17. Thiết kế **backup restore guard** để không resurrect message đã xóa.
18. Đánh giá **crypto-erasure** nếu message được mã hóa bằng shared DEK và nếu dùng per-message DEK.
19. Lập **ít nhất 15 test cases**, gồm unauthorized tenant, holds, duplicate/out-of-order command, cache race, missing search target, shared attachment, replay và restore.
20. Định nghĩa **metrics/SLO** cho nonservable latency, managed target confirmation, pending DLQ và external follow-up.
21. Viết **incident runbook** khi một message đã xóa lại được tìm thấy trên search.
22. Đề xuất **hậu kiểm admin/bulk delete** và cách bảo vệ khỏi xóa hàng loạt trái thẩm quyền.

### 37.3. Phương án tham khảo

| Use case | Quyết định | Phạm vi |
| --- | --- | --- |
| **Người nhận chọn Delete for me** | Ẩn view/bản copy thuộc người nhận. | Không xóa message của participant khác. |
| **Sender chọn Delete for everyone** | Nếu policy cho phép, xóa/ẩn các managed copies và dẫn xuất liên quan. | Không bảo đảm xóa ảnh chụp/offline/download của recipient. |
| **Retention worker purge** | Xóa sau khi purpose/retention hết và không có hold hợp lệ. | Target manifest, object versions, index, cache, backup plan. |
| **Message chứa secret** | Contain/rotate token và delete theo scope. | Xóa message không đủ vô hiệu hóa secret đã rò. |
| **Search rebuild** | Kiểm tra deletion ledger/version trước materialization. | Không reinsert message đã tombstone. |
| **External partner transcript** | Gửi deletion notice có xác thực nếu contract yêu cầu. | Track ack/unknown; không tuyên bố xóa offline copies. |

### 37.4. Tiêu chí đánh giá

Một lời giải tốt **không chỉ là câu lệnh DELETE**. Nó phải thể hiện **hạn quyền đúng actor/message/tenant, retention/hold, xóa theo target, idempotency, chống resurrection, audit không giữ body, bảo vệ secret, trách nhiệm external recipients và kết quả có thể kiểm chứng**.

## 38. Những anti-pattern phải tránh

| Anti-pattern | Hậu quả | Sửa theo hướng |
| --- | --- | --- |
| Xóa UI rồi báo “đã xóa vĩnh viễn”. | Backend/copy vẫn tồn tại. | Mô tả action đúng, target outcomes riêng. |
| Một cờ **deleted=true** được xem là physical purge. | Over-retention. | Purge pipeline và readback/retention evidence. |
| API DELETE chỉ dựa trên message ID. | Cross-tenant/IDOR. | Tenant/conversation/actor/action/version checks. |
| Người có quyền đọc được mặc định quyền xóa. | Xóa nội dung không thuộc sở hữu. | Separate delete authorization. |
| Admin/worker có wildcard DELETE mọi tenant. | Blast radius lớn, rủi ro phá dữ liệu. | Least privilege + approved manifest + SoD. |
| Không check legal hold/retention. | Phá dữ liệu cần giữ hoặc giữ quá hạn. | Lifecycle decision trước delete. |
| Client tự gửi **is_admin=true** hoặc **force_delete=true**. | Privilege escalation. | Server-derived trusted identity and policy. |
| Deletion command chứa raw body/contact. | Tạo một bản sao PII mới trong broker/log. | Opaque refs/metadata tối thiểu. |
| Event tên **DeletedEverywhere** khi mới nhận request. | Báo cáo sai, che target failures. | State/event names theo fact. |
| Outbox và DB state commit tách rời không recovery. | Mất lệnh hoặc mất thông tin điều phối. | Transactional outbox, relay và monitoring. |
| Consumer không idempotent. | Retry có thể xóa thêm object mới. | Operation + target + version guard/inbox. |
| Bỏ qua out-of-order update sau tombstone. | Message bị tái tạo. | Version-aware materialization. |
| Tombstone Kafka được coi xóa mọi log segment ngay. | False erasure claim. | Hiểu compaction/retention, target evidence. |
| Ack queue được coi đã xóa DB. | Task có thể thất bại mà broker không retry. | Durable target outcome ledger. |
| DLQ không có owner/SLA. | Deletion pending không được xử lý. | Alerts, retention và redrive runbook. |
| Flush toàn Redis để xóa một key. | Ảnh hưởng tenants khác, mất cache không cần. | Scoped keys và policy-aware invalidation. |
| Index delete không có source version guard. | Rebuild/replay làm dữ liệu xuất hiện lại. | Tombstone + lineage + reindex checks. |
| Embedding được coi anonymous và giữ mãi. | Derived leakage/linkability. | Vector/chunk retention/deletion theo source. |
| Summary vẫn quote text của message đã xóa. | Dữ liệu còn ở derived output. | Track lineage, rebuild/redact khi policy yêu cầu. |
| Xóa shared attachment khi một message bị xóa. | Phá dữ liệu hợp lệ của message khác. | Ref graph/reference-aware deletion. |
| Chỉ revoke signed URL rồi báo object deleted. | Object/versions vẫn tồn tại. | Separate access revocation, object purge evidence. |
| “Delete for everyone” hứa xóa screenshot. | Vượt khả năng kiểm soát kỹ thuật. | Nêu phạm vi managed/external trung thực. |
| Chỉ xóa primary DB mà bỏ backup. | Restore làm message sống lại. | Backup lifecycle + restore reconciliation. |
| Revoke KMS grant được gọi crypto-erasure. | DEK cache/other keys/copies vẫn đọc được. | Key destruction scope và evidence đúng. |
| Hủy shared KEK để xóa một message. | Mất khả năng phục hồi dữ liệu hợp lệ. | Per-message/key hierarchy review. |
| Xóa incident audit để không còn dữ liệu. | Mất evidence cần thiết, che giấu sự cố. | Audit retention độc lập + minimization. |
| Audit lưu full message body để chứng minh xóa. | Kho PII thứ hai. | Safe metadata, protected evidence. |
| Partner notice được coi là deletion acknowledgment. | Không biết recipient đã làm gì. | Per-recipient status và follow-up. |
| Retry không kiểm tra asset version. | Lệnh cũ xóa record mới. | Immutable scope + current version guard. |
| Restore backup xong phục vụ API ngay. | Stale data/grants trở lại. | Apply current ledger/policy trước serving. |
| Dùng test snapshot production không mask. | Phát tán PII vào môi trường thấp hơn. | Synthetic fixtures và test keys riêng. |
| KPI chỉ đếm số HTTP DELETE thành công. | Bỏ qua partial, unknown và bản sao. | Target metrics, coverage và reconciled outcomes. |
| Xóa một message kéo theo toàn thread do join thiếu. | Destructive collateral damage. | Exact tenant/conversation/message scope. |
| Không đánh giá nội dung free-text/attachments. | Nội dung nhạy cảm vẫn trong snippet/file. | Data map và derived copy inventory. |

## 39. Checklist thiết kế và vận hành Delete message

### A. Xác định semantics và quyền

1. **“Delete message” là xóa nội dung hay thông điệp điều phối xóa?** Tên API/event đã rõ chưa?
2. **Action nào đang được yêu cầu?** Hide for self, delete for everyone, purge hay revoke access?
3. **Actor/workload có được xác thực tin cậy không?** Không tin tự khai role/tenant?
4. **Conversation/message đúng tenant và object permission không?** Có IDOR/BOLA tests?
5. **Message version và current state đã được cố định chưa?** Không xóa record mới từ stale command?
6. **Có retention, hold hoặc nghĩa vụ giữ nào áp dụng không?** Có owner và review date?
7. **Phân loại content/attachments và purpose đã xác định chưa?** Không giữ raw ngoài mục đích?
8. **User-facing thông báo có mô tả đúng phạm vi xóa không?** Không hứa xóa screenshot/offline?

### B. Lập kế hoạch và command

9. **Inventory đã bao quát mọi managed target chưa?** DB, cache, search, vector, preview, attachments, event, logs, backup?
10. **Có recipient/external copy map không?** Biết giới hạn quan sát và contract?
11. **Manifest bất biến theo message/tenant/version/action chưa?** Không nhận arbitrary target/key từ caller?
12. **Command có chỉ refs và metadata tối thiểu không?** Không đưa raw body vào broker?
13. **Producer và target worker có xác thực/quyền hẹp không?**
14. **Durable intent và outbox có cùng transaction phù hợp không?**
15. **Inbox/idempotency có chống command trùng/replay không?**
16. **Có version/tombstone guard chống late updates và restore không?**
17. **Có rate/batch limits/SoD cho bulk deletion không?**

### C. Xóa và xác minh target

18. **Primary read path có ngừng phục vụ theo policy ngay không?** Không bị cache/replica stale?
19. **Purge DB có đúng tenant/conversation/message/version không?**
20. **Search index và snippet có được cập nhật/xóa không?**
21. **Vector chunks/AI summaries có được rà theo lineage không?**
22. **Redis/CDN/preview có scoped invalidation không?**
23. **Attachments và object versions được xử lý theo ownership/ref count không?**
24. **Event broker có kiểm soát tombstone/compaction/replay không?** Không tự coi ack = business delete?
25. **Queue/retry/DLQ có owner, hạn giữ và monitoring không?**
26. **Từng target có outcome/evidence độc lập không?** Pending/unknown/deferred không bị gộp success?
27. **Đã xác định physical erasure vs not-servable khác nhau không?**
28. **Backup/snapshot/restore có deletion reconciliation không?**
29. **Crypto-erasure có đánh giá DEK/KEK scope và plaintext copies không?**

### D. Quyền bên nhận, audit và vận hành

30. **Email/SMS/push đã gửi có được phân biệt với in-app copy không?**
31. **External deletion notice có identity, scope, authentication và contract không?**
32. **Recipient acknowledgment/unknown/out-of-control được ghi trung thực không?**
33. **Audit có actor, operation, policy, target, outcome và correlation nhưng không raw body không?**
34. **Audit/deletion ledger có retention và IAM riêng không?**
35. **Có SLO cho nonservable state và managed purge, không gộp backup/external không?**
36. **Có cảnh báo partial/failed/oldest pending/DLQ age không?**
37. **Có runbook khi phát hiện resurrection hoặc unauthorized deletion không?**
38. **Có kiểm thử wrong tenant, wrong version, duplicate, out-of-order, shared attachment không?**
39. **Có restore drill với snapshot chứa message đã xóa không?**
40. **Có test không lộ raw content trong log/trace/event/CI artifacts không?**
41. **Khi thêm target/new consumer/new message type có review inventory và policy không?**
42. **Khi không có đủ evidence, kết quả có báo PARTIAL/UNKNOWN không?** Không claim erasure tuyệt đối?

## 40. Tổng kết

**Delete message** trong **Data deletion** là bài toán gồm cả **xóa bản thân thông điệp** và **điều phối các lệnh/sự kiện xóa** để những nơi đã lưu hoặc dẫn xuất dữ liệu xử lý đúng vòng đời. Một câu lệnh SQL, một cờ **deleted=true**, một Kafka tombstone, một queue acknowledgment hay một link hết hạn đều **chỉ giải quyết một phần phạm vi**, không tự chứng minh dữ liệu đã biến mất ở mọi target.

Thiết kế đúng bắt đầu từ **ngữ nghĩa action rõ ràng**, **actor/tenant/message authorization**, **purpose, retention và legal hold**, rồi lập **immutable deletion manifest**, ghi **durable intent/outbox**, thực thi các **target commands idempotent theo version**, đối soát **per-target outcomes** và bảo vệ **deletion ledger/audit metadata**. Phải xử lý **cache, search/vector summaries, attachments, object versions, event replay, DLQ, backup restore và downstream recipients** theo khả năng kiểm soát thực tế.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, xóa là bước hoàn tất cam kết **không giữ hoặc chia sẻ dữ liệu quá nhu cầu**. Điều quan trọng không phải chỉ có thao tác Delete trên giao diện, mà là **message không còn được sử dụng trái mục đích, các bản sao quản lý được xử lý đúng hạn, những ngoại lệ/hold có căn cứ, restore không làm dữ liệu sống lại và bằng chứng không tạo thêm một kho nội dung nhạy cảm**. Khi một bản copy nằm ngoài khả năng xác minh, hệ thống phải **nói rõ giới hạn** thay vì công bố một kết quả xóa tuyệt đối không có cơ sở.
