# Xóa theo chủ thể trên nhiều hệ thống

> **Chương:** Xóa và hủy dữ liệu  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập, thông báo minh bạch và quyền của chủ thể, đến Privacy by Design, chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Backend/Data Engineer, Platform/SRE, IAM/Security, Product/Data Owner, Privacy/Legal, đội xử lý yêu cầu quyền, Vendor Management và QA.  
> **Kết quả cần đạt:** Thiết kế được quy trình **xác định đúng chủ thể → xác định đúng dữ liệu và các bên nhận → quyết định phạm vi được xóa → thực thi nhất quán qua nhiều hệ thống → ngăn dữ liệu tái sinh → đối chiếu kết quả và giải trình**.

> **Phạm vi và cảnh báo:** Đây là hướng dẫn kỹ thuật–quản trị, không phải tư vấn pháp lý hay quyền tự động xóa mọi hồ sơ của một người. Điều kiện phát sinh quyền xóa, lý do từ chối hoặc giới hạn, nghĩa vụ lưu giữ, thời hạn phản hồi và yêu cầu đối với các bên xử lý phải được Privacy/Legal xác minh theo luật có hiệu lực, vai trò và hoạt động cụ thể. Identifier, dữ liệu, cấu hình và thời hạn trong ví dụ đều giả lập.

## 1. Bài toán: xóa tài khoản chưa chắc đã xóa dữ liệu của người đó

Một học viên trên nền tảng học trực tuyến yêu cầu xóa dữ liệu cá nhân. Bộ phận hỗ trợ xác minh yêu cầu và kỹ sư chạy lệnh xóa dòng trong bảng `users`; giao diện không còn tài khoản. Nhưng:

- Bảng `course_progress` vẫn giữ lịch sử học gắn với một mã học viên nội bộ.
- Data warehouse còn raw events cùng device ID hoặc email đã hash.
- Search index và cache vẫn có bản sao của tên, email và nội dung hồ sơ.
- Một ticket hỗ trợ có ảnh đính kèm và thông tin người thân.
- Hàng đợi gửi email còn message có contact của học viên.
- Vendor email/analytics đã nhận dữ liệu, có thể có subprocessor.
- Bản backup cũ còn dữ liệu và có thể khôi phục vào production.
- Một mô hình gợi ý còn feature, embedding hoặc output liên kết với người học.

Một nút “Delete account” chạy thành công không chứng minh đã hoàn tất **xóa theo chủ thể trên nhiều hệ thống**.

### Ba câu hỏi khác nhau

1. **Ai là chủ thể và dữ liệu nào liên quan đến họ?** Cần identity resolution và data lineage, không chỉ một primary key.
2. **Dữ liệu nào được phép hoặc phải xóa/hạn chế, dữ liệu nào phải giữ theo ngoại lệ hợp lệ?** Cần quyết định phạm vi theo dataset, trường, mục đích và quyền của người khác.
3. **Các hệ thống đã thực hiện và xác minh đến đâu?** Cần điều phối, xử lý thất bại một phần, vendor, backup, audit và chống tái sinh.

### Nguyên tắc xuyên suốt

**Xóa đúng người, đúng phạm vi, đúng dữ liệu và đúng nơi; không đánh đồng gửi lệnh với hoàn thành, không xóa nhầm người khác và không giữ thừa vì một ngoại lệ hẹp.**

## 2. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt xóa tài khoản, xóa dữ liệu cá nhân, hạn chế xử lý, de-identification và hủy phương tiện lưu.
2. Thiết kế bước xác minh chủ thể/người đại diện và ánh xạ identifier giữa nhiều hệ thống, kể cả khi dùng tên, email, khóa giả danh và nhiều tenant.
3. Lập **deletion scope** theo từng mục đích, dataset, bản ghi, trường, chủ thể khác và điều kiện giữ hợp lệ.
4. Xây data map gồm database, cache, search, queue/DLQ, log, warehouse, file, cloud, backup, SaaS, bên xử lý phụ và dữ liệu dẫn xuất.
5. Điều phối các tác vụ xóa/hạn chế bằng workflow bền vững, có idempotency, version, retry, reconciliation và kiểm soát race condition.
6. Xử lý khác nhau giữa `DELETE_REQUESTED`, `ACKNOWLEDGED`, `EXECUTED`, `PARTIAL`, `VERIFIED` và `EXCEPTION_APPROVED`.
7. Bảo vệ thông tin audit mà không biến bằng chứng xóa thành một bản sao dữ liệu cá nhân mới.
8. Kiểm thử các tình huống nhầm người, sai tenant, bỏ sót hệ thống, xóa nhầm thông tin người khác, restore và replay.

## 3. Thuật ngữ: xóa là một tập quyết định, không phải một câu SQL

| Thuật ngữ | Diễn giải | Điều không được tự suy |
| --- | --- | --- |
| **Data subject** | Người có dữ liệu cá nhân liên quan | Không nhất thiết có tài khoản hoặc một ID toàn hệ thống |
| **Erasure/deletion** | Xóa dữ liệu cá nhân trong phạm vi thích hợp | Một SQL `DELETE` không tự xóa mọi bản sao |
| **Account deletion** | Đóng/xóa danh tính sử dụng sản phẩm | Không chứng minh dữ liệu ở vendor hoặc kho khác đã được xử lý |
| **Logical/soft delete** | Đánh dấu record đã bị xóa/ẩn trong ứng dụng | Raw data vẫn có thể tồn tại và truy cập |
| **Hard delete** | Loại bỏ record khỏi data store theo cơ chế cụ thể | Storage vật lý, snapshot và downstream có thể còn |
| **Erasure by key destruction** | Làm dữ liệu đã mã hóa trở nên không thể giải mã trong điều kiện thiết kế phù hợp | Không hiệu quả nếu có plaintext, key copy hoặc metadata nhận diện khác |
| **De-identification** | Giảm/loại yếu tố nhận diện | Pseudonymization không mặc nhiên là anonymization |
| **Anonymization** | Xử lý để dữ liệu không còn là dữ liệu cá nhân theo chuẩn và rủi ro áp dụng | Hash một identifier không đủ để kết luận |
| **Deletion scope** | Danh sách dữ liệu và thao tác được duyệt cho một chủ thể/case | Không phải “xóa mọi dòng trùng email” |
| **Deletion manifest** | Hồ sơ có kiểm soát mô tả các đích, tác vụ và kết quả | Không nên chứa toàn bộ hồ sơ cần xóa |
| **Deletion ledger** | Dữ liệu tối thiểu để chống tái sinh và đối chiếu xóa | Ledger cũng có mục đích, quyền và retention |
| **Legal hold** | Yêu cầu giữ dữ liệu theo căn cứ có thẩm quyền và phạm vi xác định | Không hợp thức hóa giữ toàn bộ hồ sơ mãi mãi |
| **Downstream processor** | Bên hoặc hệ thống nhận dữ liệu để xử lý theo quan hệ liên quan | HTTP ACK không chứng minh mọi bản sao downstream đã xóa |
| **Reconciliation** | Đối chiếu kế hoạch, lệnh và kết quả thực | Không thay việc điều tra các điểm không quan sát được |

### Xóa không đồng nghĩa hủy phương tiện lưu

Xóa một hồ sơ trong ứng dụng khác với vệ sinh/hủy ổ đĩa trước khi tái sử dụng hoặc loại bỏ. Thiết bị lưu dùng chung, cloud object versioning, snapshots và các hệ thống bất biến có cơ chế khác nhau; chọn cách xóa/hủy dựa trên **mô hình lưu trữ, loại dữ liệu, quyền truy cập và yêu cầu áp dụng**, không dùng một lệnh cho mọi nơi.

## 4. Phải xác định **chủ thể**, không chỉ tài khoản

Một người có thể xuất hiện dưới nhiều hình thức:

- Học viên tạo hai tài khoản bằng các email khác nhau.
- Một tài khoản từng thay email hoặc số điện thoại.
- Thiết bị có cookie/device ID trước khi người dùng đăng nhập.
- Người nhận hàng hoặc người được nhắc đến trong ticket không có account.
- Người học dùng tài khoản do trường học quản lý.
- Một record chứa nhiều chủ thể: người mua, người nhận, người bảo lãnh hoặc người giám hộ.
- Vendor có `external_customer_id` khác ID trong ứng dụng.
- Data warehouse chỉ giữ `pseudonymous_user_ref` hoặc một mapping key riêng.
- Một identifier từng bị tái sử dụng hoặc bị hợp nhất sai.

**Định danh chủ thể** là vấn đề tìm quan hệ có bằng chứng giữa người thực, những identifier và các record liên quan, không chỉ search tất cả bảng theo email đang dùng.

### Ba lỗi thường gặp

**Lỗi 1 — Chỉ tra email hiện tại:** Bỏ sót lịch sử dưới email cũ, order reference, vendor ID, anonymous analytics ID.

**Lỗi 2 — Xóa mọi record trùng một chuỗi:** Có thể xóa nhầm người khác vì ID cục bộ, số điện thoại hoặc tên không duy nhất.

**Lỗi 3 — Tự gộp hai người thành một:** Một identity graph không có bằng chứng đầy đủ làm xóa nhầm dữ liệu của chủ thể thứ ba.

## 5. Tiếp nhận yêu cầu và xác minh người có thẩm quyền

Không phải mọi lệnh xóa đều do chính người dùng nhập trong giao diện. Yêu cầu có thể đến từ người đại diện, phụ huynh/người giám hộ theo trường hợp, bộ phận pháp chế, quản trị viên trường học hoặc chính sách retention.

### 5.1. Quy trình tối thiểu

1. Ghi nhận yêu cầu, kênh nhận và thời điểm theo quy trình.
2. Xác định **người yêu cầu**, chủ thể dữ liệu và quan hệ đại diện.
3. Xác minh phù hợp mức rủi ro và dữ liệu sẽ bị tác động; không thu thập thêm giấy tờ vô tội vạ.
4. Xác định **quyền và loại yêu cầu**: xóa, hạn chế, rút lựa chọn, đóng account hay retention.
5. Xác minh phạm vi mà requester có thẩm quyền yêu cầu.
6. Chuyển Privacy/Legal đánh giá những điều kiện, nghĩa vụ hoặc ngoại lệ cần thiết.
7. Tạo case có trạng thái, owner và mốc theo dõi theo luật/quy trình áp dụng.
8. Không thực thi tác vụ phá hủy trên dữ liệu thật trước khi xác định scope cần thiết.

### 5.2. Xác minh không phải thu thập mọi giấy tờ

Một yêu cầu từ session đã xác thực với tín hiệu phù hợp có thể cần cách kiểm tra khác một yêu cầu qua email lạ đòi xuất/xóa hồ sơ người khác. Chọn yếu tố xác minh theo rủi ro, tránh lưu giấy tờ định danh mới nếu không cần.

### 5.3. Không được giả định “tài khoản quản trị trường học sở hữu mọi dữ liệu học viên”

Một trường có thể quản lý quyền truy cập nhưng các quyền của học viên, người giám hộ và vai trò các bên còn phụ thuộc điều kiện và luật. Phải kiểm tra quan hệ đại diện, phạm vi, dữ liệu của giáo viên/người khác và quyền được thực hiện.

### 5.4. Khi chưa xác minh được

Ghi nhận và xử lý theo quy trình an toàn; không tự động xóa dữ liệu của người không liên quan. Cũng không âm thầm bỏ yêu cầu: có owner, trạng thái cần xác minh, kênh bổ sung thông tin phù hợp và thời hạn theo quy định áp dụng.

## 6. Identity resolution: lập bản đồ một người qua nhiều hệ thống

### 6.1. Các khóa thường gặp

| Hệ thống | Khóa cục bộ | Cách liên kết đáng tin hơn |
| --- | --- | --- |
| Identity provider | `idp_subject` | Liên kết phiên/tài khoản đã xác minh |
| Learning API | `learner_id` | Quan hệ IDP–learner được kiểm soát |
| Billing | `billing_customer_ref` | Mapping theo hợp đồng/giao dịch và tenant |
| Support | `support_requester_ref` | Mapping case, actor và đối tượng liên quan |
| Analytics | `analytics_user_ref`, `device_ref` | Event mapping có nguồn/điều kiện được review |
| CRM | `crm_contact_id` | Mapping do integration tạo có audit |
| Notification vendor | `recipient_id` | Subscription/recipient mapping và bên nhận |
| File storage | `object_key` | Object ownership/metadata được kiểm chứng |
| Warehouse | `subject_sk` hoặc bút danh | Lineage/crosswalk phù hợp, không đoán bằng text |

### 6.2. Mapping có độ tin cậy khác nhau

- **Đã xác minh:** Link do hệ thống danh tính tạo hoặc sự kiện nghiệp vụ có thẩm quyền.
- **Có căn cứ nhưng cần kiểm tra:** Link qua bản ghi giao dịch/đại diện hoặc crosswalk chịu giới hạn.
- **Suy đoán:** Trùng tên, email cũ, thiết bị dùng chung hoặc IP trùng.
- **Mâu thuẫn:** Một ID ánh xạ tới nhiều người khác nhau hoặc tenant khác nhau.

Không biến link suy đoán thành lệnh xóa phá hủy tự động. Với trường hợp xung đột, tạo **REVIEW_REQUIRED** và xác minh lại.

### 6.3. Một canonical subject reference cần scope

Khóa toàn hệ thống như `subject_ref` hữu ích, nhưng phải đi kèm **tenant/context, nguồn xác thực và quan hệ**. Không được lấy `subject_ref` do client gửi rồi xóa mọi bảng chỉ vì giống một chuỗi.

### 6.4. Mapping cũng có vòng đời

Bảng crosswalk có thể chứa dữ liệu liên kết cá nhân nhạy cảm. Sau khi hoàn thành yêu cầu, cần quyết định phần mapping nào còn cần cho trách nhiệm giải trình, chống tái sinh hoặc nghĩa vụ khác, giới hạn truy cập và retention của chính bảng đó.

## 7. Tenant isolation và chống xóa nhầm người

Trong SaaS đa tenant, nhiều hệ thống có ID cục bộ như `learner_id=1042`. Hai trường khác nhau hoàn toàn có thể có cùng ID. Một lệnh xóa chỉ theo ID là nguy hiểm.

### Bất biến phải bảo vệ

1. **Requester → subject:** người yêu cầu có thẩm quyền với chủ thể nào?
2. **Subject → tenant:** chủ thể nằm trong ngữ cảnh/quan hệ tenant nào?
3. **Record → subject:** bản ghi có liên quan đến chủ thể với vai trò gì?
4. **Record → tenant:** dữ liệu thuộc tenant, khóa học và nguồn nào?
5. **Operation → scope:** được xóa trường, record hay chỉ hạn chế xử lý?
6. **Downstream → same scope:** vendor ID được ánh xạ đúng người và đúng tenant?

### Ví dụ không an toàn

~~~sql
-- KHÔNG DÙNG: learner_id có thể trùng giữa tenant, và chưa xét scope pháp lý.
DELETE FROM course_progress WHERE learner_id = 1042;
~~~

### Mô hình tư duy an toàn hơn

~~~text
trusted_case
  └─ verified_subject
     └─ authorized_tenant/context
        └─ dataset-specific record mappings
           └─ approved field/row operation
              └─ scoped deletion at each destination
~~~

Ngay cả khi query có thêm tenant_id, **vẫn phải kiểm tra dữ liệu thuộc phạm vi quyết định xóa**, không chỉ dựa vào quyền database của service account.

### Test bắt buộc

Tạo hai tenant giả có cùng `learner_id`; một case được phê duyệt ở tenant A phải không xóa bất cứ record nào của tenant B. Xác minh cả search index, warehouse và vendor, không chỉ database chính.

## 8. Dữ liệu của một người có thể nằm trong record chung

Một ticket hỗ trợ của học viên A đề cập học viên B. Một order của A có thông tin người nhận C. Một cuộc trò chuyện lớp học có hàng trăm người tham gia.

### Các lựa chọn có thể cần xem

| Cấu trúc dữ liệu | Vấn đề | Hướng xử lý cần review |
| --- | --- | --- |
| Record sở hữu một chủ thể | Có thể xác định scope rõ | Xóa theo record/field và ràng buộc hợp lệ |
| Record có người mua + người nhận | Xóa của A có thể ảnh hưởng quyền/nghĩa vụ về C | Tách trường, giữ phần có căn cứ, hạn chế phần thừa |
| Ticket có free text về người thứ ba | Không thể xóa theo một ID duy nhất | Redaction/manual review có kiểm soát |
| Shared classroom conversation | Một message có nhiều người | Xét quyền và nghĩa vụ từng bên, giải pháp theo trường hợp |
| File đính kèm chứa giấy tờ nhiều người | Metadata không phản ánh toàn bộ nội dung | Tìm dữ liệu trong phạm vi khả thi và review |
| Aggregate nhóm nhỏ | Xóa một phần có thể ảnh hưởng khả năng suy luận | Đánh giá mức nhận diện/khả năng tính lại |

### Tránh “xóa cả bảng cho chắc”

Yêu cầu của một người không tự cấp quyền phá hủy thông tin hợp lệ của người khác. Ngược lại, sự tồn tại của người khác trong một record không tự cho phép giữ mọi dữ liệu của requester. Cần cơ chế **partial deletion, masking, tách record hoặc hạn chế truy cập** phù hợp kết luận của người có thẩm quyền.

## 9. Kiểm kê dữ liệu theo chủ thể: đi từ data inventory tới data lineage

**Data inventory** trả lời dữ liệu đang được lưu ở đâu. **Data lineage** cho biết bản ghi xuất hiện, được copy, chuyển đổi, join, tạo feature hoặc gửi bên nhận như thế nào. Khi xóa theo người, cần cả hai.

### Chín loại điểm đến dễ bị bỏ sót

1. **Operational databases:** primary, replicas, partition, sharded DB.
2. **Search và cache:** index, CDN, session store, distributed cache.
3. **Messages:** outbox, event bus, queue, dead-letter queue, replay buffer.
4. **Analytics:** raw events, warehouse, data lake, BI extracts, notebooks.
5. **Files:** ảnh, audio, scan, object versioning, attachment, archive.
6. **Logs:** access logs, traces, error reports, support audit, client telemetry.
7. **Vendors:** CRM, notification, analytics, cloud, AI API, subprocessor.
8. **Backup/DR:** snapshots, immutable backups, restored environments.
9. **Derived data:** features, embeddings, profiling scores, model artifacts, generated content.

### Metadata cần giữ trong inventory

| Trường | Mục đích |
| --- | --- |
| dataset_ref | Định danh nguồn rõ |
| system_owner | Người có trách nhiệm thực thi và xác minh |
| subject_mapping_ref | Cách tìm dữ liệu đúng người |
| tenant_scope | Ràng buộc khách hàng/đơn vị |
| purpose_ids | Mục đích sử dụng và điều kiện |
| retention_policy_ref | Thời hạn và ngoại lệ |
| deletion_capability | Xóa trường, record, partition, key, redaction, hạn chế |
| downstream_refs | Nơi nhận/điểm sao chép |
| backup_restore_ref | Tác động khi phục hồi |
| verification_method | Cách biết tác vụ thật sự được thực hiện |
| known_limitations | Điểm không thể quan sát hoặc xóa trực tiếp |

Không giữ raw PII trong bảng inventory để “dễ truy vết”. Dùng mã tham chiếu có kiểm soát và phân quyền.

## 10. Sơ đồ luồng dữ liệu cho một chủ thể giả lập

~~~mermaid
flowchart LR
    U["Chủ thể / người đại diện"] --> CASE["DSAR case + identity verification"]
    CASE --> RES["Trusted subject resolver"]
    RES --> MAP["Subject + data lineage map"]
    MAP --> DB[("Operational DB")]
    MAP --> IDX[("Search / cache")]
    MAP --> EV["Queue / DLQ"]
    MAP --> WH[("Warehouse / lake")]
    MAP --> FS["File / object storage"]
    MAP --> LOG[("Logs / telemetry")]
    MAP --> AI["Features / AI artifacts"]
    MAP --> VEN["Vendor / subprocessor"]
    MAP --> BK[("Backup / restore")]
    CASE --> POL["Purpose, retention, legal holds"]
    POL --> DEC["Approved deletion scope"]
    DEC --> ORC["Deletion orchestrator"]
    ORC --> DB
    ORC --> IDX
    ORC --> EV
    ORC --> WH
    ORC --> FS
    ORC --> LOG
    ORC --> AI
    ORC --> VEN
    ORC --> BK
    ORC --> AUD["Per-system outcomes + reconciliation"]
~~~

**Sơ đồ minh họa luồng cần xem xét, không khẳng định mọi hệ thống đều hỗ trợ xóa một cá nhân ngay lập tức.** Với backup, logs bất biến hoặc dữ liệu đã phân phối cho controller độc lập, phương án có thể khác nhau; cần quyết định theo phạm vi, kỹ thuật và luật áp dụng.

## 11. Quyết định xóa: mục đích, quyền, retention và nghĩa vụ giữ

Từ khóa “xóa” trong yêu cầu không thể thay thế quyết định về phần dữ liệu được xóa. Một trường email có thể được dùng cho tài khoản, thông báo khóa học và marketing; một bản ghi giao dịch có thể cần giữ trong phạm vi nghĩa vụ riêng. Quy trình phải phân biệt **quyền sử dụng dữ liệu cho từng mục đích** và **khả năng tiếp tục lưu phần dữ liệu cần thiết**.

### Ma trận quyết định minh họa

| Nhóm dữ liệu | Tình huống | Quyết định cần đánh giá |
| --- | --- | --- |
| Tài khoản đã đóng | Không còn nhu cầu xác thực | Xóa thông tin chỉ phục vụ tài khoản nếu không có lý do giữ khác |
| Marketing audience | Người dùng rút lựa chọn trong hoạt động đang dựa trên đồng ý | Dừng xử lý mới; xử lý bản sao theo mục đích và điều kiện áp dụng |
| Chứng từ giao dịch | Có nghĩa vụ lưu trữ hợp lệ | Giữ phần bắt buộc, bảo vệ và không dùng cho mục đích đã kết thúc |
| Ticket có tranh chấp | Có hold/ngoại lệ được phê duyệt | Bảo toàn đúng scope, giới hạn quyền và review khi hold kết thúc |
| Clickstream thô | Không còn cần cho chức năng | Xóa hoặc biến đổi theo rule đã được duyệt, kể cả bản sao |
| Log an ninh | Còn cần theo chính sách bảo mật phù hợp | Giữ metadata cần thiết, không giữ raw payload thừa |
| Dữ liệu liên quan người khác | Một record chung | Xóa/chỉnh trường của requester trong giới hạn quyền của người khác |
| Vendor independent controller | Bên nhận có mục đích độc lập | Đánh giá quan hệ và cách phối hợp, không tự giả định có quyền ra lệnh xóa |

### Không chọn một đáp án cho toàn bộ hồ sơ

Quyết định có thể là một tổ hợp:

- **DELETE:** loại bỏ phần dữ liệu có thể và cần xóa.
- **RESTRICT:** hạn chế truy cập hoặc xử lý trong khi giải quyết ngoại lệ/điều kiện.
- **REDACT:** loại trường liên quan người cần xóa khỏi record có nhiều chủ thể.
- **RETAIN_SCOPED:** tiếp tục giữ phần có căn cứ riêng, với purpose/access rõ.
- **REVIEW_REQUIRED:** chưa đủ bằng chứng về định danh, quyền hoặc nghĩa vụ.
- **NOT_APPLICABLE:** dataset không chứa dữ liệu của chủ thể trong phạm vi đã được xác minh.

**Không dùng NOT_APPLICABLE để che dấu việc chưa tìm được dữ liệu.** Khi không biết mapping hoặc không có logs đủ để kiểm tra, trạng thái đúng hơn là `UNVERIFIED` hoặc `REVIEW_REQUIRED`.

## 12. Xóa theo yêu cầu chủ thể khác với xóa theo lịch retention

| Khía cạnh | Xóa theo yêu cầu quyền | Xóa theo retention |
| --- | --- | --- |
| Trigger | Yêu cầu đã tiếp nhận/xác minh và đánh giá | Rule theo mục đích, thời gian hoặc sự kiện |
| Chủ thể | Có requester/đại diện và quyền cần xem | Record/dataset đến hạn theo policy |
| Quyết định | Có thể có điều kiện/ngoại lệ riêng | Theo duration/end condition/hold |
| Scope | Chủ thể và loại dữ liệu của yêu cầu | Tập dữ liệu/field theo purpose |
| Workflow | Case, phản hồi, deadline theo luật áp dụng | Scheduler, job, drift monitor |
| Bằng chứng | Case outcomes và phối hợp downstream | Rule/version, execution và reconciliation |
| Rủi ro chính | Xóa nhầm hoặc bỏ sót người | Giữ quá hạn hoặc xóa khi chưa đến hạn |

### Nên dùng chung những gì?

Cả hai có thể dùng **data inventory, subject resolver, data deletion adapters, policy engine, audit, reconciliation và restore guard**. Tuy nhiên, không dùng một nút “delete subject everywhere” thiếu quyết định quyền/ngoại lệ để phục vụ cả hai.

### Xóa tài khoản không tự bằng yêu cầu xóa dữ liệu

Tính năng sản phẩm “Đóng tài khoản” có thể có thông báo và điều kiện riêng. Không giả định người dùng đã đồng ý hủy mọi chứng chỉ, giao dịch hoặc dữ liệu thuộc nghĩa vụ giữ; đồng thời không để đóng tài khoản chỉ xóa giao diện mà bỏ mục đích/lifecycle của dữ liệu không còn cần.

## 13. Legal hold, ngoại lệ lưu giữ và nguyên tắc không xóa quá mức

Một `legal_hold` có thể phản ánh yêu cầu bảo toàn dữ liệu cho tranh chấp hoặc nghĩa vụ hợp lệ, nhưng phải là **quyết định có căn cứ, phạm vi, owner, hiệu lực và điều kiện review**. Nó không phải cờ “giữ mãi mọi dữ liệu”.

### Thuộc tính cần lưu trong hold registry

| Thuộc tính | Giải thích |
| --- | --- |
| hold_ref | Mã tham chiếu không tiết lộ hồ sơ |
| basis/reason | Lý do được người có thẩm quyền xác minh |
| scope | Chủ thể, case, dataset, field, time range |
| owner/approver | Người chịu trách nhiệm |
| effective_at | Thời điểm có hiệu lực |
| release_condition | Điều kiện giải phóng/review |
| permitted_use | Mục đích còn được xử lý trong thời gian hold |
| access_controls | Giới hạn quyền và nơi lưu |
| review_state | Đang hiệu lực, cần review hoặc đã giải phóng |

### Khi gặp hold

Không xóa phá hủy dữ liệu đang được yêu cầu giữ hợp lệ. Nhưng **cũng không tiếp tục marketing/export dữ liệu chỉ vì còn giữ bản ghi**. Phải tách dữ liệu đang được bảo toàn khỏi các hoạt động đã hết điều kiện.

### Khi hold được giải phóng

Chạy lại đánh giá retention và quyền cho scope tương ứng. Nếu không còn lý do giữ, đưa dữ liệu vào workflow xử lý kết thúc phù hợp; không tự biến release thành KEEP_FOREVER.

### Khi không xác minh được hold

Hệ thống không nên xóa bừa dữ liệu có nguy cơ phải giữ, cũng không coi sự cố hold-service là cho phép dùng tiếp mọi mục đích. Có thể **hạn chế xử lý, giữ tạm trong scope tối thiểu, tạo review có owner và escalation**; giới hạn thời gian/sự cần thiết theo quyết định có thẩm quyền.

## 14. Cơ chế xóa, hạn chế, ẩn danh hóa và hủy

### 14.1. Physical/logical deletion

Trong database, `DELETE` có thể loại dòng khỏi cấu trúc truy vấn nhưng page, WAL/redo log, replica hoặc backup có thể vẫn tồn tại cho đến các bước quản lý storage của nền tảng. Phải hiểu **ngữ nghĩa thực** của engine và bản sao.

### 14.2. Soft delete

Một trường `deleted_at` chỉ thay đổi khả năng hiển thị hoặc logic truy vấn nếu mọi đường truy cập tôn trọng nó. Một admin, report hoặc data export có thể vẫn lấy dữ liệu. Soft delete có thể là trạng thái trung gian hữu ích, không tự được trình bày là đã xóa hoàn toàn.

### 14.3. Redaction

Trong ticket hoặc hồ sơ nhiều người, có thể cần bỏ tên/email/attachment liên quan chủ thể cụ thể mà vẫn giữ phần phục vụ người khác. Redaction phải xem bản gốc, bản sao, cache, search và khả năng suy luận từ ngữ cảnh còn lại.

### 14.4. Crypto-erasure

Phá hủy khóa có thể làm dữ liệu đã được mã hóa không thể giải mã khi **khóa được cô lập đủ tốt, không còn bản sao hoặc plaintext hữu ích, tất cả bản sao liên quan dùng khóa đó và không còn đường khôi phục**. Nếu nhiều chủ thể chia một khóa hoặc vendor vẫn lưu plaintext thì cách này có thể không phù hợp cho xóa một người.

### 14.5. Anonymization

Mục tiêu là dữ liệu không còn nhận diện người theo tiêu chí/rủi ro áp dụng. Việc xóa cột `email`, hash `user_id` hoặc xóa mapping chính chưa tự chứng minh điều này; cần xem quasi-identifiers, dữ liệu phụ và khả năng tái nhận diện.

### 14.6. Media sanitization

Ổ đĩa, thiết bị cũ, tape, vùng lưu vật lý hoặc môi trường được tái sử dụng cần quy trình sanitize/dispose theo kỹ thuật/độ nhạy phù hợp, có bằng chứng nếu cần. Đây là **một lớp khác** với xóa một chủ thể trong cơ sở dữ liệu đa người dùng.

### Chọn biện pháp theo mục tiêu

| Tình huống | Biện pháp cần cân nhắc | Kiểm chứng |
| --- | --- | --- |
| Một row riêng chủ thể | Xóa scoped row + downstream propagation | Không còn trong query/index thích hợp |
| Record có nhiều chủ thể | Field-level redaction hoặc tái cấu trúc | Dữ liệu người khác được bảo toàn hợp lệ |
| Dữ liệu chỉ cần hạn chế vì hold | Restrict + deny secondary use | Quyền truy cập và purpose được chặn |
| Analytics có thể bỏ nhận diện thực sự | Anonymization sau đánh giá | Re-identification risk review |
| Backup mã hóa theo khóa riêng | Crypto-erasure khi kiến trúc bảo đảm | Quản lý key/copies và restore test |
| Thiết bị hết vòng đời | Sanitization/disposal phù hợp | Hồ sơ xử lý phương tiện |

## 15. Chu trình xử lý yêu cầu: từ tiếp nhận đến xác minh

Một workflow nhiều hệ thống nên có các bước rõ và trạng thái không nhập nhằng.

1. **RECEIVED:** ghi nhận yêu cầu và deadline theo quy định áp dụng.
2. **IDENTITY_VERIFICATION:** xác minh chủ thể hoặc người đại diện.
3. **SCOPE_DISCOVERY:** xác định hệ thống, identifier và bản sao liên quan.
4. **POLICY_REVIEW:** review quyền, mục đích, retention, hold, người khác và ngoại lệ.
5. **APPROVED_PLAN:** lập deletion manifest đã được duyệt theo từng nơi/operation.
6. **RESTRICT_PROCESSING:** ngăn luồng dùng/xuất không còn được phép ngay khi cần.
7. **EXECUTING:** điều phối tác vụ, ghi trạng thái từng đích, idempotent retry.
8. **RECONCILING:** đối chiếu kết quả nội bộ và bên nhận, xử lý PARTIAL/UNVERIFIED.
9. **RESPONSE_REVIEW:** xác định kết quả có thể thông báo, ngoại lệ và điểm còn mở.
10. **CASE_CLOSED:** chỉ đóng theo tiêu chí hoàn thành được phê duyệt, không chỉ vì job cuối cùng trả 200.

### Trạng thái không nên đồng nghĩa

| Trạng thái | Chứng minh được | Không tự chứng minh |
| --- | --- | --- |
| RECEIVED | Case đã được tiếp nhận | Chủ thể đã được xác minh |
| APPROVED_PLAN | Scope được quyết định | Đã xóa dữ liệu |
| COMMAND_SENT | Lệnh đã gửi tới adapter/vendor | Bên nhận đã thực hiện |
| ACKNOWLEDGED | Bên nhận chấp nhận lệnh | Đã xóa mọi bản sao |
| EXECUTED | Tác vụ báo chạy tại nơi cụ thể | Đã hoàn tất ở các nơi khác |
| PARTIAL | Có nơi thành công, nơi chưa thành công | Toàn case đã hoàn tất |
| EXCEPTION_APPROVED | Một phần còn giữ theo quyết định cụ thể | Mọi hoạt động sử dụng dữ liệu còn được phép |
| VERIFIED | Đã đối chiếu đúng tiêu chí cho phạm vi xác định | Không có bất kỳ bản sao chưa biết nào trên toàn thế giới |

## 16. Kiến trúc tham chiếu: orchestration xuyên hệ thống

~~~mermaid
flowchart TD
    IN["DSAR intake / retention trigger"] --> AUTH["Identity & scope verification"]
    AUTH --> POLICY["Purpose / rights / hold decision"]
    POLICY --> PLAN["Versioned deletion manifest"]
    PLAN --> ORC["Durable orchestrator"]
    ORC --> DB["DB adapter"]
    ORC --> CACHE["Cache / search adapter"]
    ORC --> WH["Warehouse / data lake adapter"]
    ORC --> Q["Queue / stream controls"]
    ORC --> FS["File / object adapter"]
    ORC --> V["Vendor operation"]
    ORC --> BK["Backup restore guard"]
    ORC --> ML["Derived data / ML review"]
    DB --> R["Per-destination status"]
    CACHE --> R
    WH --> R
    Q --> R
    FS --> R
    V --> R
    BK --> R
    ML --> R
    R --> REC["Reconciliation + evidence"]
    REC --> RESP["Case owner / response"]
    REC -.-> ORC
~~~

### Chia trách nhiệm giữa control plane và data plane

- **Control plane:** quy tắc, case, quyền, danh sách đích, trạng thái, bằng chứng và quyết định.
- **Data plane:** nơi dữ liệu được đọc/ghi/xóa thực sự, gồm cả vendor, cache, logs và backup.

**Không tạo nút DELETE_ALL với quyền admin ở tất cả storage.** Orchestrator phát lệnh đúng phạm vi đến adapters có quyền nhỏ nhất, mỗi nơi xác minh target và báo kết quả.

### Không có distributed transaction thống nhất mọi vendor

Một cơ sở dữ liệu có thể commit trong transaction; một email provider có thể phản hồi bất đồng bộ; backup có thể chỉ hết hạn theo snapshot lifecycle. Vì vậy, cần thiết kế **saga/workflow bền vững với partial failure và reconciliation**, không giả định một transaction ACID bao phủ tất cả.

## 17. Deletion manifest: kế hoạch bất biến theo phiên bản

Trước khi thực thi, tạo manifest mô tả **cái gì được phép xử lý**, không phải danh sách PII thô.

| Trường | Tác dụng |
| --- | --- |
| case_ref | Mã case có thẩm quyền |
| verified_subject_ref | Chủ thể đã xác minh trong scope |
| tenant/context_ref | Ranh giới tenant và quan hệ |
| policy_decision_ref | Quyết định quyền/ngoại lệ có version |
| manifest_version | Chống thay đổi scope âm thầm giữa workflow |
| destination_ref | Hệ thống hoặc vendor cụ thể |
| dataset_ref/record_mapping_ref | Mục tiêu có thể xác minh |
| operation | DELETE, REDACT, RESTRICT, RETAIN_SCOPED, REVIEW |
| allowed_fields/record_scope | Hạn chế tác vụ |
| hold/exception_ref | Lý do giữ phần dữ liệu theo scope |
| adapter_ref | Thành phần thực thi có owner |
| deadline/priority | Theo quy trình và luật áp dụng |
| idempotency_ref | Chống thực thi trùng |
| status/evidence_ref | Phân biệt ACK, EXECUTED, VERIFIED |

### Không có subject_ref là đủ

Nếu manifest chỉ có `subject_id` và `delete=true`, một worker có quyền lớn có thể xóa quá nhiều. Mỗi adapter phải biết **tenant, dataset, record mapping, operation, fields và policy version** có thẩm quyền.

### Manifest cũng có thể chứa thông tin liên kết

Dù chỉ lưu references, manifest vẫn có thể liên kết tới người. Cần bảo vệ bằng IAM, mã hóa phù hợp, hạn chế người truy cập, audit và retention riêng. Không giữ mã liên kết nhận diện lâu vô thời hạn chỉ để đơn giản hóa chống replay.

## 18. Durable workflow: chuẩn bị, thực thi và xác nhận

### Quy trình ba lớp

**Prepare:** xác minh identity, subject graph, dữ liệu và quyền, xây plan, có thể dry-run thống kê metadata khi thao tác rủi ro cao.

**Execute:** phát tác vụ đến đúng adapter, có unique operation ID, trạng thái từng nơi, retry có giới hạn và giám sát.

**Verify:** kiểm tra kết quả ở phạm vi có thể quan sát, ghi ngoại lệ và điểm còn mở, xác định việc nào phải escalation hoặc thông báo cho chủ thể.

### Vì sao cần workflow bền vững?

Nếu một process xóa database rồi crash trước khi gọi vendor, hệ thống có thể mất thông tin phải gọi vendor. Cần lưu trạng thái workflow bền vững trước hoặc gắn với transaction/outbox khi có thể, để restart không bỏ sót việc.

### Saga thay vì all-or-nothing

Không thể “rollback” mọi thao tác xóa như giao dịch thanh toán: file đã hủy hoặc vendor đã xóa có thể không thể khôi phục hợp lệ. Cần xác định rõ bước **không thể đảo ngược**, quyền phê duyệt trước thao tác, preview, phạm vi, failure strategy và kết quả sau từng bước.

### Idempotency và hạn retry

Lệnh xóa trùng nên không gây tác động mới ngoài dự kiến; lệnh xóa một người không được biến thành lệnh xóa người khác khi key bị trùng. Retry phải gắn **case, destination, tenant, resource/operation và version**, không retry vô hạn không giám sát.

## 19. Tombstone và deletion ledger: ngăn dữ liệu tái sinh

**Tombstone** là tín hiệu cho biết một dữ liệu/đối tượng đã bị xóa hoặc không được khôi phục như trước. Một **deletion ledger** có thể lưu trạng thái tối thiểu theo subject/dataset/version để ngăn event, replica hoặc backup cũ đưa dữ liệu trở lại.

### Tại sao cần?

1. CDC job có thể replay INSERT cũ sau khi xóa.
2. Offline mobile client có thể đồng bộ hồ sơ từ cache cũ.
3. Warehouse job có thể backfill dữ liệu từ snapshot lịch sử.
4. DR restore có thể khôi phục record đã xóa.
5. Vendor callback có thể cập nhật lại một profile đã ngừng xử lý.

### Tombstone cần scope và version

Một tombstone toàn cục của `email=abc@example.test` có thể xung đột với người khác dùng lại địa chỉ. Cần ràng buộc **verified subject, tenant/context, data version, purpose và source** theo kiến trúc; không dùng mỗi email/phone làm khóa tombstone.

### Khi tái đăng ký hợp lệ

Một người có thể tạo tài khoản mới về sau. Phải phân biệt **data cũ đã bị xóa** với **dữ liệu mới có hoạt động/điều kiện xử lý riêng**, tránh tombstone chặn mọi tương tác của người đó vô thời hạn. Cần policy cho re-registration, version và retention của ledger.

### Không biến ledger thành bản hồ sơ ẩn

Ledger nên giữ metadata/keys tối thiểu cần để chống tái sinh trong phạm vi và khoảng thời gian được duyệt. Hạn chế quyền, mã hóa, kiểm soát tra cứu; nếu dùng hashed identifiers, nhớ rằng hash ổn định vẫn có thể là dữ liệu cá nhân.

## 20. Race condition và TOCTOU giữa xác minh và xóa

**Time-of-check to time-of-use (TOCTOU)**: quyết định ở một thời điểm nhưng thao tác xảy ra sau khi trạng thái dữ liệu, mapping, legal hold hoặc quyền đổi.

### Ví dụ

- 09:00, case được phê duyệt để xóa dữ liệu thuộc tài khoản cũ.
- 09:10, một legal hold hợp lệ áp dụng cho một chứng từ cụ thể.
- 09:30, worker chạy theo manifest phiên bản cũ và xóa chứng từ mà không kiểm tra trạng thái mới.

Hoặc một phiên bản khác:

- Account A bị xóa, nhưng một event đến trễ từ queue dựng lại CRM contact cũ.
- Một job retention và một DSAR worker cùng thao tác trên cùng record, gây lỗi hoặc xóa ngoài scope.
- Mapping external ID được thay khi hệ thống hợp nhất hai tài khoản.

### Kiểm soát

1. Version mọi policy, hold, subject mappings và manifest.
2. Revalidate những điều kiện có thể đổi **gần thời điểm side effect**.
3. Dùng optimistic concurrency/transaction, lock hoặc compare-and-set phù hợp.
4. Phân vùng idempotency theo case–destination–operation–subject/version.
5. Đảm bảo CDC/ETL consumer áp dụng tombstone/version trước khi replay.
6. Với thao tác không thể đảo ngược, có guardrails và review khi phạm vi rủi ro cao.
7. Khi phát hiện mâu thuẫn, chuyển REVIEW_REQUIRED hoặc hạn chế thay vì xóa bừa.

### Recheck không thể là if ở đầu job

Một check ở đầu worker không bảo đảm điều kiện không đổi trong thời gian gọi 20 vendor và 12 bảng. Thiết kế phù hợp có thể cần trạng thái workflow, transaction, version binding và kiểm tra lại tại từng adapter.

## 21. Xóa trong relational database: khóa, quan hệ và transaction

Trong PostgreSQL, MySQL hoặc SQL Server, dữ liệu có thể nằm ở bảng nghiệp vụ, bảng phụ, materialized view, replication, audit trail và dữ liệu phân vùng theo tenant. Lệnh xóa cần được xây **từ mapping có thẩm quyền**.

### 21.1. Trước khi xóa

1. Xác minh subject và tenant từ case, không từ tham số người gọi tự khai.
2. Lấy danh sách record IDs thuộc scope đã được phê duyệt.
3. Xác định quan hệ khóa ngoại, cascade, trigger và stored procedures.
4. Kiểm tra những record chung hoặc cần bảo toàn theo nghĩa vụ.
5. Kiểm tra hold, policy version và concurrency ngay trước tác vụ.
6. Dùng role chỉ có quyền cần thiết với bảng, tenant và operation tương ứng.
7. Chuẩn bị bằng chứng số lượng/ID tham chiếu tối thiểu, không xuất raw PII.
8. Đặt transaction/lock và kiểm soát retry theo giới hạn phù hợp.

### 21.2. Cascading delete: vừa hữu ích vừa nguy hiểm

`ON DELETE CASCADE` có thể xóa những bản ghi con đúng quan hệ, nhưng cũng có thể loại các record có giá trị đối với người khác hoặc nghĩa vụ khác. Không mặc định rằng khóa ngoại tương đương phạm vi được phép xóa về mặt nghiệp vụ.

### 21.3. Sự khác nhau giữa row deletion và field redaction

Trong shared record, có thể cần cập nhật một field hoặc tách dữ liệu. Ví dụ một đơn hàng có số điện thoại của người nhận và thông tin giao dịch của người mua; xóa toàn bộ order theo số điện thoại của một người là không hợp lý nếu không có quyết định rõ.

### 21.4. Replicas, WAL và storage semantics

Một transaction commit ở primary có thể được replicate, nhưng WAL/redo logs, snapshots hoặc backup vẫn tồn tại cho đến lifecycle tương ứng. Cần phân biệt **không còn trong live query** với **đã được xử lý ở mọi tầng lưu trữ**.

### 21.5. Kiểm chứng an toàn

Dùng query đếm hoặc existence check theo scope và quyền phù hợp sau commit; đối chiếu với các adapter khác. Không ghi dump từng hàng đã xóa vào log để “chứng minh”; metadata và số lượng theo nhóm được bảo vệ có thể phù hợp hơn.

## 22. Xóa trong NoSQL, key-value, document và graph database

### 22.1. Document store

Một document có thể chứa toàn bộ array người nhận hoặc các đối tượng lồng nhau. Xóa document chỉ theo owner ID có thể xóa cả dữ liệu cần giữ cho người khác; cập nhật nested fields có thể tạo bản version mới còn giữ dữ liệu cũ.

### 22.2. Key-value/cache

Các khóa có thể chứa identifier, ví dụ `tenant:learner:progress`, nhưng không được xây lệnh wildcard từ input tùy ý. Nên lưu index/key registry hoặc mapping có kiểm soát. Một cache TTL tự hết hạn chưa giải quyết vấn đề **dữ liệu tiếp tục được đọc trong lúc còn cache**, và TTL có thể được gia hạn bởi tác vụ khác.

### 22.3. Graph database

Một node người dùng có liên kết tới lớp, giáo viên, thành viên khác. Xóa node cùng tất cả cạnh một cách mù quáng có thể phá vỡ quan hệ hợp lệ hoặc xóa dữ liệu người khác. Định nghĩa rõ node/edge nào là dữ liệu của requester, node nào là shared entity và liên kết nào cần redaction.

### 22.4. Eventual consistency

Một deletion API có thể trả success trước khi mọi replica/index hội tụ. Cần theo dõi **độ trễ, consistency contract, thời điểm có thể xác minh, trạng thái tạm thời và đường đọc có thể còn dữ liệu**. Không tự kết luận VERIFIED chỉ từ một response ở một node.

### 22.5. Tombstone lifecycle

Một số hệ NoSQL dùng tombstone và compaction để thực hiện xóa. Đánh giá grace period, repair, TTL và nguy cơ replica cũ làm sống lại dữ liệu; cấu hình phải phù hợp với mục tiêu bảo vệ và vận hành, không tự xóa tombstone quá sớm để tiết kiệm dung lượng.

## 23. Search index, cache, CDN và bản sao phục vụ đọc

Một hồ sơ đã bị xóa trong database chính nhưng kết quả tìm kiếm còn hiển thị tên, ảnh hoặc đoạn trích có thể vẫn tiết lộ dữ liệu.

### Danh sách cần kiểm tra

| Nơi | Dữ liệu có thể còn | Cách xử lý |
| --- | --- | --- |
| Search index | Document, tokens, snippets, suggestion | Delete/update theo document mapping và confirm refresh |
| Query cache | Kết quả API/search cũ | Invalidate theo scoped key/version |
| CDN/edge cache | Ảnh, trang hồ sơ, thumbnail | Purge đúng object/URL và kiểm tra TTL |
| Browser/mobile cache | Offline record, local storage | Cơ chế client refresh/invalidation khi thích hợp |
| Session store | Email, profile claims, access tokens | Revoke/expire và làm mới authorization |
| Materialized views | Tổng hợp có subject ID | Recompute/update/partition handling |

### Không tin mỗi TTL

Nếu mục đích đã kết thúc hoặc việc xóa đang có hiệu lực, để cache phục vụ dữ liệu cũ chỉ vì TTL còn dài có thể không phù hợp. Cần khả năng invalidate hoặc tạm chặn ở access layer, với nghĩa vụ cụ thể đã được review.

### Kiểm chứng từ đường đọc thật

Kiểm thử qua endpoint/API/search thông thường và đường đọc có thẩm quyền khác, không chỉ xem delete API trả 200. Tránh việc test trực tiếp với dữ liệu người thật không thuộc phạm vi.

### Cache miss không tự là bằng chứng xóa vĩnh viễn

Hệ thống có thể tái nạp cache từ warehouse/backup hoặc job cũ. Cần kiểm tra cơ chế producer và deletion ledger/version để không tạo bản sao mới.

## 24. Data warehouse, data lake, ETL và BI export

Trong hệ phân tích, một người có thể xuất hiện dưới nhiều khóa: `learner_sk`, `account_id`, cookie, device ID, lịch sử email, `session_ref` và bảng aggregate.

### 24.1. Dữ liệu thô và dữ liệu dẫn xuất

| Tầng | Ví dụ | Câu hỏi xóa |
| --- | --- | --- |
| Raw landing | Sự kiện JSON chưa chuẩn hóa | Có thể định danh subject thế nào? |
| Bronze | Event đã parse nhưng còn raw fields | Xóa record/partition/file nào? |
| Silver | Bảng được join và chuẩn hóa | Mapping subject và derived keys ra sao? |
| Gold | Aggregate/dashboard | Còn dữ liệu cá nhân hoặc khả năng suy luận không? |
| BI extract | CSV, notebook, workbook, emailed report | Ai đang giữ bản sao và bao lâu? |
| Historical snapshots | Time travel, versioned tables, CDC | Bao lâu bản cũ còn được phục hồi? |

### 24.2. Partition deletion không luôn là subject deletion

Xóa cả partition theo ngày có thể ảnh hưởng hàng nghìn người không thuộc yêu cầu. Ngược lại, xóa một row ở table live có thể không tác động tới file/version cũ trong object storage. Cần hiểu storage model và khả năng rewrite/compaction/vacuum theo sản phẩm sử dụng.

### 24.3. Backfill có thể tái sinh dữ liệu

Một ETL job đọc raw snapshot cũ để rebuild warehouse sau khi source đã xóa chủ thể. Nếu không biết tombstone/ledger, nó có thể tái nhập thông tin đã xóa. **Kế hoạch xóa phải đi cùng data pipeline change**, không chỉ cập nhật một bảng đích.

### 24.4. Không giữ raw events vì aggregate vẫn cần

Nếu mục đích thống kê được đáp ứng bằng tổng hợp đã đánh giá mức nhận diện, không tự giữ toàn bộ event chi tiết vô thời hạn. Quy tắc giữ/xóa của raw và aggregate có thể khác, nhưng phải chứng minh nhu cầu và điều kiện xử lý.

### 24.5. Bản export ngoài hệ thống

Notebooks, local CSV, shared BI dashboard, attachment email và file tải xuống có thể không xuất hiện trong data catalog chuẩn. Cần chính sách ngăn tạo bản sao vô quản trị, phát hiện export và xử lý có phạm vi; khi không thể xác minh hãy ghi giới hạn thay vì tuyên bố đã xóa toàn bộ.

## 25. Queue, stream, outbox và dead-letter queue

Một sự kiện lưu lúc 09:00 có thể được xử lý lại lúc 23:00. Nếu đến 10:00 đã có quyết định ngừng xử lý hoặc xóa một chủ thể trong scope, consumer cũ có thể tiếp tục tạo bản sao.

### Bất biến

**Một event cũ không được vượt qua quyết định mới chỉ vì nó đã được enqueue trước.**

### Những nơi phải xem

- Producer outbox có lưu raw PII không?
- Stream có retention, replay và consumer group nào?
- Queue pending/delayed có message liên quan subject không?
- Dead-letter queue có thể được redrive bởi operator không?
- Consumer có cache policy cũ hoặc không kiểm tra scope hiện tại không?
- Retry có idempotent, version và destination binding không?
- Event schema có chứa identifier có thể liên kết lại không?

### Cách làm

1. Giảm payload trước khi đưa vào outbox; ưu tiên reference nếu contract và quyền pull cho phép.
2. Mang purpose, tenant, schema/version và resource reference đủ kiểm soát.
3. Chặn producer/consumer thực hiện hoạt động đã kết thúc theo scope.
4. Đối chiếu event và deletion ledger/subject status tại điểm side effect.
5. Hạn chế/loại những message quá hạn theo chính sách phù hợp.
6. Bảo vệ queue/DLQ như nơi lưu dữ liệu cá nhân: IAM, encryption, retention, audit.
7. Có playbook safe replay, không cho phép phát lại mọi event cũ không qua revalidation.

### Event sourcing có gì khác?

Với event-sourced system, lịch sử bất biến là nền tảng để dựng trạng thái. Không nên tự tuyên bố `DeleteUser` event xóa các event trước. Cần xem liệu có thể redact payload, crypto-erase được thiết kế đúng, tách PII khỏi immutable event, giới hạn retention hoặc một phương án đáp ứng nghĩa vụ đã được phê duyệt.

### Không dùng lý do “event bất biến” để miễn trách nhiệm

Một kiến trúc khó xóa cần được xem từ thiết kế trước khi thu thập. Có thể cần tái cấu trúc event, tham chiếu tới dữ liệu nằm ở store hỗ trợ xóa hoặc cách bảo vệ khác; độ khó kỹ thuật không tự là căn cứ để giữ vô thời hạn.

## 26. Logs, traces, monitoring và audit

Log có thể chứa raw request body, IP, user ID, email, text tự do hoặc token. Nếu một yêu cầu xóa chỉ chạy trên bảng nghiệp vụ, dữ liệu cá nhân trong monitoring vẫn có thể tồn tại.

### Phân biệt mục đích

| Loại log | Purpose có thể có | Kiểm soát |
| --- | --- | --- |
| Security audit | Phát hiện truy cập trái phép, điều tra | Metadata tối thiểu, quyền hẹp, retention được duyệt |
| Error trace | Debug lỗi | Không ghi raw PII, TTL theo nhu cầu |
| Product clickstream | Phân tích tương tác | Giảm dữ liệu, purpose/choice gate |
| Data-access audit | Trách nhiệm giải trình truy cập | Truy vết operation, không serialize hồ sơ |
| DSAR workflow audit | Chứng minh yêu cầu được xử lý | Case ref, action, outcome, exception ref |

### Không nên xử lý bằng cách xóa mọi audit

Audit có thể cần cho một mục đích và nghĩa vụ riêng; xóa sạch mọi chứng cứ theo một subject ID có thể làm mất khả năng giải trình hợp lệ. Nhưng audit không được trở thành chỗ **lưu bản sao đầy đủ của hồ sơ đã xóa**. Tối thiểu hóa theo mục đích và phân quyền là cần thiết.

### Khi log không thể xóa theo một subject

Một số hệ thống log append-only chỉ hỗ trợ retention theo index/partition. Cần đánh giá loại dữ liệu, thời hạn và biện pháp tại thời điểm ghi; có thể giảm PII tại nguồn, hạn chế truy cập, thiết kế index/partition và xử lý theo vòng đời đã được duyệt. Không cam kết “xóa từng dòng log ngay” khi không có cơ chế thực.

### Tác vụ xóa cũng không nên ghi lại dữ liệu đã xóa

Không in các hàng/JSON đã xóa vào debug log, support ticket hoặc chat. Ghi metadata như `case_ref`, `dataset_ref`, `operation_ref`, số lượng, thời điểm, policy version và status trong phạm vi đủ.

## 27. File/object storage và dữ liệu trong attachment

Ảnh hồ sơ, audio cuộc gọi, PDF, scan, file support và chứng từ thường có:

- Object keys và metadata.
- Versioning và delete markers.
- Thumbnail, preview hoặc OCR/embedding.
- CDN cache và signed URL.
- Replica, backup hoặc archive.
- Link trong ticket, search index và BI export.

### Xóa object không đồng nghĩa xóa mọi version

Trong object storage có versioning, lệnh xóa object có thể chỉ tạo delete marker; các version cũ còn tồn tại theo policy. Cần xem tính năng thực tế, quyền xóa version/retention lock và các nghĩa vụ giữ.

### Link đã phát hành cũng là rủi ro

Một pre-signed URL chưa hết hạn hoặc CDN cache có thể cho truy cập ngay cả khi database không còn dòng. Cần xem thu hồi token/link, cache invalidation, origin access và khả năng thực tế của provider.

### File nhiều người

Một file đính kèm có thể là biên bản có nhiều chữ ký hoặc hình của hai người; xóa nguyên file theo một requester có thể phá dữ liệu người khác. Cần quyết định redaction, tách file, hạn chế quyền hoặc giữ phần có căn cứ.

### Xác minh

Test bằng object/key synthetic, xem kết quả qua đường đọc thực và phiên bản storage; kiểm tra thumbnail/search/CDN/backup theo scope. Không ghi path chứa PII hoặc link còn truy cập được vào log công khai.

## 28. SaaS, vendor và subprocessor: không nhầm vai trò

Một CRM, email provider, công cụ analytics, helpdesk, AI SaaS hay cloud processor có thể lưu dữ liệu dưới ID riêng và chuyển tiếp cho subprocessor.

### Ma trận câu hỏi

| Nhóm | Câu hỏi |
| --- | --- |
| Vai trò | Vendor là processor theo chỉ dẫn, controller độc lập hay có nhiều hoạt động? |
| Contract | Có cơ chế hỗ trợ quyền, retention, xóa và bằng chứng theo quan hệ áp dụng không? |
| Identifier | External ID nào xác định đúng người/tenant/dataset? |
| API | DELETE chỉ xóa contact, hay cả events, activities, exports và attachments? |
| Subprocessor | Bên nào còn bản sao, ở đâu và do ai điều phối? |
| Kết quả | Vendor trả ACK, COMPLETED hay bằng chứng gì? |
| Ngoại lệ | Có nghĩa vụ lưu riêng, hoặc dữ liệu của người khác không? |
| Thời hạn | Quy trình xóa và phản hồi tuân thủ lịch nào theo thỏa thuận/luật? |
| Offboarding | Dữ liệu sau kết thúc hợp đồng được trả/xóa, quyền/token thu hồi chưa? |

### Một DELETE API không có nghĩa “xóa người ở mọi sản phẩm”

Một lệnh `DELETE /contacts/{id}` có thể chỉ xóa contact trong một workspace. Event logs, campaigns, attachment, training datasets hoặc bản copy ở subprocessor có thể có vòng đời khác. Phải xem tài liệu và thực tế contract, không chỉ dựa vào tên endpoint.

### Không xuất full profile để vendor tự tìm bản ghi cần xóa

Hãy dùng external reference đã được ánh xạ có thẩm quyền, operation có scope, authentication và kênh được bảo vệ. Đừng gửi giấy tờ/ảnh định danh hay toàn bộ hồ sơ cho mọi vendor chỉ để họ “tìm giúp”.

### ACK không phải hoàn tất

HTTP 200/202 hoặc email xác nhận nhận lệnh chỉ là một mốc. Case cần theo dõi **trạng thái thực hiện, những nơi còn dữ liệu, ngoại lệ và bằng chứng hợp lý**. Khi không thể xác minh toàn chuỗi, ghi PARTIAL/UNVERIFIED với owner.

## 29. Backup, disaster recovery và nguyên tắc không tái sinh

Backup có thể bất biến trong một thời gian hoặc chứa nhiều chủ thể chung một snapshot. Không được tự hứa sẽ xóa một record khỏi mọi snapshot ngay lập tức nếu không có khả năng/điều kiện rõ ràng; cũng không dùng khó khăn kỹ thuật để giữ backup mãi.

### Ba việc phải tách

1. **Active environment:** xóa/hạn chế đúng scope trong hệ thống đang phục vụ.
2. **Backup lifecycle:** retention, quyền truy cập, encryption, immutable settings và expiry theo quy định được duyệt.
3. **Restore guard:** áp lại các quyết định đã xảy ra sau snapshot để không phát dữ liệu cũ trở lại.

### Một kịch bản restore đúng hơn

~~~mermaid
flowchart TD
    A["Khôi phục snapshot"] --> B["Môi trường cô lập<br/>không gửi egress tùy tiện"]
    B --> C["Nạp deletion/choice/hold decisions<br/>có version mới nhất"]
    C --> D["Đối chiếu đối tượng và bản ghi<br/>có rủi ro tái sinh"]
    D --> E["Reapply hoặc restrict<br/>theo scope hợp lệ"]
    E --> F["Kiểm tra index, cache,<br/>queue và credentials"]
    F --> G{"Negative tests đạt?"}
    G -->|"Không"| H["Giữ cô lập, điều tra"]
    G -->|"Có"| I["Mở lại dịch vụ có kiểm soát"]
~~~

### Mối nguy bổ sung

Restore IAM, token hoặc policy snapshot cũ có thể làm sống lại **quyền truy cập đã thu hồi**. Vì vậy, không chỉ cần guard dữ liệu; cần guard identity, vendor routes, event queues và cấu hình purpose.

### Bằng chứng backup có giới hạn

Có thể ghi backup retention policy, danh sách snapshot, trạng thái bảo vệ, lịch hết hạn và restore test; không tự nói mọi bản sao đã xóa vật lý nếu provider không cho kiểm chứng. Những giới hạn này phải được đánh giá và thông tin theo quy định áp dụng.

## 30. Dữ liệu dẫn xuất, feature store, embedding và mô hình AI

Một pipeline có thể dùng dữ liệu học viên để tính score gợi ý, tạo embedding, fine-tune model hoặc tóm tắt ticket. Dữ liệu nguồn đã xóa không đồng nghĩa mọi dẫn xuất không còn liên quan cá nhân.

### Phân loại theo khả năng nhận diện và vai trò

| Artifact | Ví dụ | Vấn đề cần review |
| --- | --- | --- |
| Feature có subject ref | `learner_ref → dropout_score` | Xóa/giới hạn theo subject mapping |
| Embedding | Vector từ ticket hoặc hồ sơ | Có thể liên kết hoặc suy đoán thông tin nguồn |
| Model prediction | Score lưu trong CRM | Dữ liệu cá nhân dẫn xuất còn đang được dùng |
| Fine-tuned model | Model học từ nhiều hồ sơ | Khả năng ghi nhớ/tái tạo, lựa chọn retrain/unlearning |
| Prompt/completion logs | Raw chat/support text | Retention, vendor và subprocessor |
| Evaluation dataset | Mẫu dùng kiểm thử | Có dữ liệu thật hay synthetic, ai truy cập? |
| Aggregate/report | Tỷ lệ theo nhóm | Khả năng suy luận từ nhóm nhỏ |

### Không tuyên bố “machine unlearning” bằng một lệnh API

Các kỹ thuật unlearning, retraining hoặc xóa feature/model artifact có điều kiện và giới hạn khác nhau. Cần **đánh giá phạm vi pháp lý, tính nhận diện, khả năng thực thi và bằng chứng**, không khẳng định xóa một row trong feature store tự xóa thông tin mà model có thể đã học.

### Nguyên tắc giảm rủi ro

1. Không gửi PII thừa vào training/prompt ngay từ đầu.
2. Tách identity mapping khỏi feature khi phù hợp.
3. Ghi lineage từ nguồn tới feature/model/version.
4. Có policy về training logs, checkpoints, input/output và retention.
5. Đánh giá quyền và các yêu cầu liên quan trong trường hợp model không hỗ trợ xóa trực tiếp.
6. Hạn chế sử dụng dữ liệu sau quyết định xóa/hạn chế theo scope.
7. Nêu rõ điểm chưa thể xác minh, chủ sở hữu và biện pháp bổ sung.

## 31. Privacy-preserving evidence: chứng minh đúng nhưng không giữ lại dữ liệu cần xóa

Một tổ chức có thể cần bằng chứng để chứng minh quá trình tiếp nhận và xử lý quyền. Song nếu “bằng chứng xóa” chứa toàn bộ dữ liệu trước khi xóa, nó lại trở thành một **bản sao cá nhân mới**.

### 31.1. Bản ghi kết quả tối thiểu

| Trường | Giá trị minh họa | Rủi ro nếu dùng sai |
| --- | --- | --- |
| case_ref | `case-demo-301` | Có thể liên kết tới người, cần bảo vệ |
| destination_ref | `progress-db` | Không gửi tên DB/endpoint nhạy cảm công khai |
| dataset_ref | `DS-COURSE-PROGRESS` | Không chứa raw record |
| manifest_version | `v4` | Chứng minh chính sách nào được áp dụng |
| operation | `DELETE_SCOPED` | Phân biệt xóa/redact/restrict |
| attempt_ref | `op-demo-13` | Truy vết idempotency |
| outcome | `EXECUTED`, `PARTIAL`, `VERIFIED` | Không tự chuyển trạng thái khi thiếu evidence |
| affected_count | Một số lượng có kiểm soát | Nhóm rất nhỏ có thể cần hạn chế quyền xem |
| executed_at | Thời điểm theo nguồn đáng tin | Không tự quyết hạn pháp lý từ timestamp này |
| policy_ref | `purpose-review-v4` | Có thể mở lại quyết định nếu policy đổi |
| evidence_ref | ID báo cáo/trace có phân quyền | Không nhúng file/raw PII vào field |
| exception_ref | Lý do giữ phần theo scope | Không tiết lộ lý do tranh chấp nhạy cảm ngoài quyền |

### 31.2. Ba mức chứng cứ

1. **Decision evidence:** Ai đã duyệt scope/ngoại lệ trên cơ sở nào?
2. **Execution evidence:** Adapter nào thực hiện thao tác, lúc nào, với kết quả gì?
3. **Verification evidence:** Có kiểm tra hậu quả trên data plane hoặc được vendor xác nhận theo hợp đồng và phạm vi nào?

Một lần gọi API thành công có thể thuộc mức 2 nhưng chưa đủ mức 3. Không tự nói “không còn dữ liệu ở đâu cả” nếu hệ thống chưa có inventory/observability đầy đủ.

### 31.3. Kiểm soát ledger/audit riêng

Hạn chế quyền đọc, quản lý retention, mã hóa khi phù hợp, giám sát xuất dữ liệu, phân quyền theo case và không để nhân viên Support truy vấn mọi deletion ledger để suy ra lịch sử người dùng.

### 31.4. Quyền của chủ thể đối với audit

Audit có thể vẫn là dữ liệu cá nhân hoặc dữ liệu liên kết; việc giữ nó phải có mục đích/điều kiện và thời hạn riêng được xem xét. Không tuyên bố dữ liệu trong audit nằm ngoài mọi quyền chỉ vì phục vụ kiểm toán.

## 32. Phân biệt xác minh kết quả với kiểm chứng tuyệt đối

### 32.1. Ba phạm vi kiểm chứng

| Mức | Ví dụ | Kết luận phù hợp |
| --- | --- | --- |
| **Read-path verification** | Query UI/API/DB không còn trả record thuộc scope | Không còn truy cập qua những đường đã test |
| **Storage adapter verification** | DB transaction, object version delete và warehouse compaction đã xác nhận | Đã thực thi tại những storage được kiểm tra |
| **End-to-end reconciliation** | Vendor, subprocessor, queue, backup plan và data lineage được đối chiếu | Hoàn thành trong phạm vi đã được xác minh, còn ghi rõ ngoại lệ |

### 32.2. Negative evidence có giới hạn

Không tìm thấy record ở một query chưa chứng minh record không nằm ở nơi khác. Một vendor có thể không trả dữ liệu qua API nhưng vẫn giữ một bản audit hoặc backup theo contract/law. Khi thiếu khả năng kiểm tra, cần ghi giới hạn và kế hoạch xử lý.

### 32.3. Xác minh không được tự tạo rủi ro

Không tái thu thập hồ sơ cá nhân, tải full database dump hay gửi PII qua chat chỉ để “test đã xóa chưa”. Dùng subject reference đã xác minh, canary synthetic, metadata, result counts và các phương pháp bảo vệ phù hợp.

### 32.4. Khi nào đóng case?

Do policy/Privacy Operations quyết định dựa trên phạm vi yêu cầu, các ngoại lệ được chấp thuận, kết quả downstream, pháp luật và những điểm chưa thể xác minh. Nếu còn hệ thống quan trọng ở trạng thái PARTIAL mà chưa có resolution, không tự gắn VERIFIED chỉ để kịp KPI.

## 33. Định nghĩa hợp đồng giữa orchestrator và adapters

Một adapter không nên nhận một yêu cầu chung chung kiểu “delete user by email”, mà nhận một **operation contract** có scope và quyền rõ ràng.

### Input cần thiết

| Trường | Ý nghĩa |
| --- | --- |
| operation_ref | Idempotency và trace cho adapter |
| case_ref/decision_ref | Có quyết định được phê duyệt |
| verified_subject_ref | Liên kết đúng chủ thể |
| tenant_ref | Không tác động tenant khác |
| destination/dataset_ref | Giới hạn resource |
| record_mapping_ref | Danh sách/điều kiện record từ nguồn tin cậy |
| operation_type | DELETE, REDACT, RESTRICT hoặc KEEP_WITH_EXCEPTION |
| field_scope | Không xóa dữ liệu người khác hoặc nghĩa vụ còn giữ |
| policy/manifest_version | Tránh dùng quyết định cũ |
| deadline/priority | Theo quy trình |
| expected_result | Semantics của adapter và khả năng verify |

### Output cần thiết

- `ACCEPTED`: đã nhận và ghi tác vụ, chưa chắc đã thực thi.
- `EXECUTED`: đã chạy thao tác tại phạm vi adapter.
- `PARTIAL`: một phần dữ liệu/đường xử lý bị lỗi hoặc chưa xác minh.
- `NOT_APPLICABLE`: không tìm thấy dữ liệu trong phạm vi có kiểm chứng.
- `EXCEPTION`: không thực hiện một phần do quyết định giữ được duyệt.
- `REVIEW_REQUIRED`: scope/mapping/policy không rõ, không thể xóa an toàn.
- `VERIFIED`: đạt tiêu chí kiểm chứng được xác định cho adapter.

### Giao diện kỹ thuật không thay quyết định pháp lý

Adapter chỉ thực thi operation được phê duyệt trong giới hạn quyền kỹ thuật. Không đặt trong adapter một rule tự quyết “mọi yêu cầu xóa luôn được cho phép” hay “mọi hóa đơn luôn được giữ” mà không có nguồn chính sách và người chịu trách nhiệm.

## 34. Mẫu YAML: deletion manifest theo chủ thể

Tệp minh họa sau **chưa được phê duyệt để xử lý dữ liệu thật**. Các giá trị PENDING/DEMO không phải xác nhận quyền, nghĩa vụ hoặc khả năng kỹ thuật.

~~~yaml
manifest_id: "DEL-DEMO-2026-003"
manifest_version: 1
service_name: "SECURITY_DATA_PROTECTION_PRIVACY"
module_area: "data-deletion-disposal"
request:
  case_ref: "case-demo-301"
  request_type: "ERASURE_REVIEW"
  requester_verification: "PENDING"
  representative_authority: "REVIEW_IF_APPLICABLE"
  received_at: "2026-11-30T09:00:00+07:00"
  deadline_ref: "APPROVED_CASE_POLICY_REQUIRED"
subject:
  verified_subject_ref: "subject-demo-A"
  tenant_ref: "tenant-demo-01"
  identity_mapping_ref: "trusted-subject-crosswalk"
  mapping_state: "PENDING_VERIFICATION"
  protect_other_data_subjects: true
scope_decision:
  rights_review_ref: "PENDING_PRIVACY_REVIEW"
  purpose_review_ref: "PENDING"
  retention_review_ref: "PENDING"
  legal_hold_review_ref: "PENDING"
  decision_status: "NOT_APPROVED_FOR_EXECUTION"
  allow_delete_only_after_scope_approval: true
  rule_version_binding: true
data_map:
  inventory_version_ref: "PENDING"
  required_destinations:
    - "learning-db"
    - "search-index"
    - "course-warehouse"
    - "event-queue-and-dlq"
    - "support-files"
    - "vendor-notification"
    - "backup-restore-policy"
    - "derived-feature-store"
operations:
  - destination_ref: "learning-db"
    dataset_ref: "DS-LEARNER-PROGRESS"
    tenant_scope: "verified_tenant"
    record_mapping_ref: "PENDING"
    operation_type: "DELETE_SCOPED"
    field_scope: "PENDING"
    adapter_ref: "retention-worker-db"
    idempotency_ref: "demo-db-op-301"
    status: "WAITING_FOR_APPROVAL"
  - destination_ref: "transaction-db"
    dataset_ref: "DS-TRANSACTION"
    operation_type: "RETAIN_SCOPED_IF_VALID"
    exception_ref: "PENDING_LEGAL_REVIEW"
    access_restriction_ref: "PENDING"
    status: "REVIEW_REQUIRED"
  - destination_ref: "vendor-notification"
    dataset_ref: "DS-MARKETING-AUDIENCE"
    operation_type: "DELETE_OR_RESTRICT_PER_APPROVAL"
    external_mapping_ref: "PENDING"
    delivery_state: "NOT_SENT"
    verification_ref: "PENDING"
execution_controls:
  workload_identity_ref: "svc-privacy-deletion-demo"
  least_privilege: true
  revalidate_before_side_effect: true
  use_durable_workflow: true
  bounded_retry: true
  idempotent_operations: true
  prevent_replay_and_restore_resurrection: true
  dry_run_for_high_risk_scope: true
  audit_metadata_only: true
verification:
  per_destination_outcomes_required: true
  acknowledge_not_equal_verified: true
  partial_failure_owner: "Privacy Operations"
  known_unknowns: []
approval:
  privacy_legal: "PENDING"
  data_owner: "PENDING"
  security_review: "PENDING"
  execution_authorization: "DENY"
  case_close_authorization: "DENY"
review_triggers:
  - "identity_or_tenant_mapping_changed"
  - "legal_hold_changed"
  - "new_dataset_or_recipient_discovered"
  - "vendor_result_incomplete"
  - "restore_or_replay"
  - "policy_version_changed"
~~~

### Đọc mẫu theo từng khối

1. `request` ghi loại yêu cầu và trạng thái xác minh.
2. `subject` mô tả chủ thể, tenant và mapping có nguồn đáng tin.
3. `scope_decision` chứa quyền, purpose, retention và hold cần review.
4. `data_map` xác định tất cả đích, không chỉ database chính.
5. `operations` là các hành động **khác nhau** theo dataset, field và ngoại lệ.
6. `execution_controls` phòng xóa nhầm, thực thi trùng và dữ liệu tái sinh.
7. `verification` yêu cầu kết quả ở từng nơi thay vì một boolean chung.
8. `approval` đặt DENY khi chưa có quyết định; không tự dùng mẫu với production.

### Điều mẫu này không thay thế

Không thay **thủ tục quyền**, danh sách dữ liệu thật, hồ sơ pháp lý, API vendor, schema storage, tình huống hold, luật áp dụng hoặc test. Khi nguồn quyền không rõ, không tự sửa `execution_authorization` thành ALLOW để chạy thử.

## 35. Giả mã TypeScript: phê duyệt và thực thi theo scope

Đoạn mã sau là **pseudocode** thể hiện các bất biến; các hàm phụ thuộc chưa được triển khai, không phải một hệ thống xóa production hoàn chỉnh.

~~~typescript
type Operation = "DELETE" | "REDACT" | "RESTRICT" | "RETAIN_SCOPED";

type DeletionIntent = {
  caseRef: string;
  verifiedSubjectRef: string;
  tenantRef: string;
  destinationRef: string;
  datasetRef: string;
  mappingRef: string;
  fields: string[];
  operation: Operation;
  manifestVersion: number;
  idempotencyRef: string;
};

type Decision =
  | { kind: "ALLOW"; policyVersion: number }
  | { kind: "REVIEW"; reason: string }
  | { kind: "BLOCK"; reason: string };

async function authorizeScopedDeletion(
  workload: VerifiedWorkloadIdentity,
  intent: DeletionIntent
): Promise<Decision> {
  if (!await verifyCaseAndActorAuthority(intent.caseRef)) {
    return { kind: "BLOCK", reason: "CASE_UNVERIFIED" };
  }

  if (!await verifyTrustedSubjectTenantMapping(intent)) {
    return { kind: "REVIEW", reason: "IDENTITY_MAPPING_UNVERIFIED" };
  }

  const manifest = await loadApprovedImmutableManifest(intent.caseRef);
  if (!manifest || manifest.version !== intent.manifestVersion) {
    return { kind: "REVIEW", reason: "MANIFEST_STALE_OR_UNAPPROVED" };
  }

  if (!await verifyWorkloadPermission(workload, intent)) {
    return { kind: "BLOCK", reason: "WORKLOAD_NOT_AUTHORIZED" };
  }
  if (!manifest.allowsExactScope(intent)) {
    return { kind: "BLOCK", reason: "OUTSIDE_APPROVED_SCOPE" };
  }

  const conditions = await checkCurrentPurposesHoldsAndRights(intent);
  if (conditions !== "SATISFIED") {
    return { kind: "REVIEW", reason: "CONDITIONS_UNVERIFIED" };
  }

  return { kind: "ALLOW", policyVersion: manifest.policyVersion };
}

async function executeDeletionStep(
  workload: VerifiedWorkloadIdentity,
  intent: DeletionIntent
) {
  let decision: Decision;
  try {
    decision = await authorizeScopedDeletion(workload, intent);
  } catch {
    decision = { kind: "REVIEW", reason: "DEPENDENCY_FAILURE" };
  }
  await auditDecisionMetadataOnly(intent, decision);
  if (decision.kind !== "ALLOW") {
    return { state: "NOT_EXECUTED" };
  }

  // Trong production, uniqueness/idempotency cần được bảo đảm bền vững.
  const existing = await getDurableOutcomeIfExists(intent.idempotencyRef);
  if (existing) return existing;

  // Recheck/version-binding gần thao tác để chống race và hold mới.
  return executeViaScopedAdapterWithVersionCheck(
    workload, intent, decision.policyVersion
  );
}
~~~

### Lưu ý trước production

- Phải có **authenticity của request/manifest** và workload identity, không tin input client.
- `getDurableOutcomeIfExists` đơn thuần chưa đủ chống hai worker chạy đồng thời; cần unique constraint/atomic claim hoặc transaction.
- Adapter phải kiểm tra resource/tenant/field từ nguồn đáng tin và quyền DB/storage tương ứng.
- Trước side effect, xử lý race/TOCTOU với hold, policy, subject mapping và quyền thay đổi.
- Thao tác bất đồng bộ cần durable outbox/inbox hoặc cơ chế tương tự và retry có giới hạn.
- Việc trả trạng thái `EXECUTED` chưa tự là `VERIFIED`; phải reconciliation theo storage semantics.
- Không đưa full PII vào payload workflow hoặc audit; các references cũng cần bảo vệ.
- Đây không có đầy đủ crypto, transactions, rate limiting, error handling, lawful-review workflow hay vendor-specific implementation.

## 36. SQL minh họa: tìm đúng phạm vi trước thao tác phá hủy

Không chạy SQL sản xuất chỉ dựa trên tài liệu học. Các ví dụ minh họa **kiểm tra scope với dữ liệu giả và tham số từ nguồn đã xác minh**.

~~~sql
-- Dataset giả; các tham số phải đến từ manifest/case có thẩm quyền,
-- không trực tiếp từ tenant_id hoặc subject_id do client tự khai.
SELECT
    progress_id,
    tenant_id,
    learner_id,
    course_id
FROM course_progress
WHERE tenant_id = :verified_tenant
  AND learner_id = :verified_learner
ORDER BY progress_id;

-- Preview metadata theo phạm vi, không in ra trường PII:
SELECT COUNT(*) AS scoped_rows
FROM course_progress
WHERE tenant_id = :verified_tenant
  AND learner_id = :verified_learner;

-- Chưa ra lệnh DELETE: cần kiểm tra quan hệ người khác, hold,
-- policy version, foreign keys/cascade và các bản sao downstream.
~~~

### Vì sao không cung cấp lệnh `DELETE` chạy thật?

Một lệnh SQL ngắn không thể tự giải quyết identity verification, legal hold, data subject overlap, race và replication. Trong thực tế, thao tác phá hủy cần **plan, scope, test, quyền nhỏ nhất, transaction và bằng chứng**, không chạy thủ công với email hoặc ID đoán được.

### Ràng buộc một request với nhiều tenant

Nếu cùng người có quan hệ với hai tenant, không tự quyết có thể xóa dữ liệu ở cả hai chỉ vì email giống nhau. Cần xác minh quan hệ, vai trò của các bên và quyết định scope theo từng tenant/hoạt động.

## 37. Sơ đồ trạng thái per-destination

~~~mermaid
stateDiagram-v2
    [*] --> DISCOVERED
    DISCOVERED --> REVIEW_REQUIRED: Chưa rõ mapping, quyền hoặc hold
    DISCOVERED --> APPROVED: Scope được quyết định
    REVIEW_REQUIRED --> APPROVED: Review hoàn tất
    APPROVED --> QUEUED: Durable task được tạo
    QUEUED --> EXECUTING: Adapter claim operation
    EXECUTING --> ACKNOWLEDGED: Bên nhận chỉ chấp nhận
    EXECUTING --> EXECUTED: Thao tác thực thi tại đích
    EXECUTING --> PARTIAL: Một phần lỗi
    ACKNOWLEDGED --> EXECUTED: Outcome được cung cấp
    ACKNOWLEDGED --> PARTIAL: Không xác minh được trong phạm vi
    PARTIAL --> QUEUED: Retry hoặc remediation có kiểm soát
    EXECUTED --> VERIFIED: Data-plane reconciliation đạt
    APPROVED --> EXCEPTION: Giữ đúng phạm vi có căn cứ
    VERIFIED --> [*]
    EXCEPTION --> [*]
~~~

### Tổng hợp case từ kết quả từng đích

| Đích 1 | Đích 2 | Đích 3 | Trạng thái case |
| --- | --- | --- | --- |
| VERIFIED | VERIFIED | VERIFIED | Có thể đánh giá đóng theo scope nếu không còn việc mở |
| VERIFIED | PARTIAL | VERIFIED | PARTIAL; phải xử lý đích 2 |
| VERIFIED | ACKNOWLEDGED | VERIFIED | Chưa đủ bằng chứng để gọi toàn bộ VERIFIED |
| EXCEPTION hợp lệ | VERIFIED | VERIFIED | Có thể kết luận theo scope kèm ngoại lệ và thông tin thích hợp |
| VERIFIED | UNKNOWN | VERIFIED | UNVERIFIED/REVIEW_REQUIRED |
| WRONG_SUBJECT | Bất kỳ | Bất kỳ | Incident nghiêm trọng, không đóng case bình thường |

Trạng thái phải phản ánh thực tế, có metadata về bằng chứng và giới hạn. Không dùng `NOT_APPLICABLE` thay cho `UNKNOWN` khi chưa tra được dữ liệu.

## 38. Runbook xử lý thất bại một phần, timeout và kết quả không rõ

### 38.1. Các loại lỗi

| Lỗi | Ví dụ | Hành vi cần thiết |
| --- | --- | --- |
| Identity mapping conflict | Một external ID trỏ tới hai chủ thể | Dừng thao tác phá hủy, chuyển review |
| Policy/hold unavailable | Không xác minh được ngoại lệ | Hạn chế xử lý ngoài scope và escalation; không xóa bừa |
| DB permission denied | Adapter thiếu quyền của dataset | Không tự cấp admin; sửa quyền qua review |
| Timeout sau gửi | Vendor có thể đã xóa nhưng chưa ACK | Idempotency và kiểm tra outcome, tránh gửi lệnh khác phạm vi |
| Partial storage failure | Index xóa, warehouse lỗi | Giữ PARTIAL, retry đúng đích và owner |
| Payload/schema mismatch | Vendor đổi API | Dừng/đánh giá contract, không gửi full hồ sơ để debug |
| Job duplicate | Hai worker cùng nhận task | Atomic claim và idempotency per destination |
| Stale manifest | Scope đã được sửa | Revalidate version và chặn lệnh cũ |
| Restore/replay | Snapshot/event tạo lại dữ liệu | Restore guard và áp tombstone |
| Vendor unresponsive | Không có trạng thái xác minh | Escalation theo quan hệ hợp đồng/luật, ghi UNVERIFIED |

### 38.2. Trình tự xử lý

1. Ghi nhận `operation_ref`, `destination_ref`, outcome và phiên bản.
2. Xác định có nguy cơ **xóa nhầm** hay **không xóa khi phải xóa**.
3. Nếu có nguy cơ xóa nhầm, dừng các tác vụ liên quan và bảo vệ dữ liệu chưa bị tác động.
4. Đối chiếu trạng thái mới nhất ở nguồn đáng tin, kể cả hold và mapping.
5. Kiểm tra vendor/data-plane có thể đã thực hiện chưa dù HTTP timeout.
6. Retry **cùng operation ID** theo hợp đồng nếu an toàn và cần thiết.
7. Theo dõi tất cả đích khác; một đích lỗi không tự hủy bằng chứng thành công của đích khác.
8. Kích hoạt Privacy Operations/Legal khi có nguy cơ deadline hoặc quyền bị ảnh hưởng.
9. Khắc phục nguyên nhân và kiểm thử hồi quy.
10. Đóng từng task/case theo tiêu chí đã được phê duyệt, ghi rõ điểm không thể xác minh.

### 38.3. Khi workflow bị treo lâu

Không đơn giản tăng retry vô hạn. Xác định deadline, rủi ro lưu giữ, quyền đang bị ảnh hưởng, dữ liệu có còn bị dùng không, khả năng chuyển sang phương án khác và trách nhiệm vendor. Trong thời gian chưa hoàn tất, có thể cần **ngăn processing ngoài phạm vi** nếu yêu cầu có hiệu lực, nhưng không tự mở quyền hoặc xóa tài liệu đang có nghĩa vụ giữ.

### 38.4. Bảo vệ dữ liệu trong công cụ hỗ trợ xử lý lỗi

Không copy full profile hoặc ảnh giấy tờ vào issue tracker/chat để “chứng minh lỗi”. Dùng case reference, metadata, dữ liệu tổng hợp hoặc synthetic reproduction và đường truy cập có phân quyền theo nhu cầu.

## 39. Sự cố xóa nhầm người hoặc xóa ngoài phạm vi

Xóa nhầm có thể gây mất chứng từ, phá quan hệ lớp học, xóa dữ liệu người thứ ba, vi phạm nghĩa vụ giữ hoặc làm người dùng mất tài khoản/dịch vụ. Đây có thể là **sự cố tính toàn vẹn và quyền riêng tư**, không chỉ lỗi chức năng.

### Dấu hiệu

- Số record bị xóa vượt xa preview được duyệt.
- Lệnh xóa ảnh hưởng tenant khác hoặc external IDs lạ.
- Nhiều hệ thống đồng loạt báo mismatch.
- Người dùng không yêu cầu xóa bị mất dữ liệu hoặc truy cập.
- Dataset có legal hold bị tác động.
- Vendor báo thao tác bulk delete thay vì scoped operation.

### Runbook

1. **Contain:** Tạm dừng workflow/adapter có nguy cơ và chặn các lệnh tiếp theo.
2. **Preserve evidence:** Lưu metadata phiên bản, lệnh, mapping và truy cập trong phạm vi tối thiểu.
3. **Assess:** Xác định chủ thể, tenant, record, nơi nào bị tác động, dữ liệu còn và quyền người khác.
4. **Coordinate:** Security, Data, SRE và Privacy/Legal xác minh nghĩa vụ, quyền và ảnh hưởng.
5. **Restore if appropriate:** Chỉ phục hồi theo quyết định có thẩm quyền, trong môi trường kiểm soát và có restore guard.
6. **Avoid secondary harm:** Không dùng bản backup cũ khôi phục luôn dữ liệu người khác đã xóa hợp lệ.
7. **Reconcile:** Kiểm tra dữ liệu và permission sau phục hồi; vendor cùng tham gia khi liên quan.
8. **Communicate/report:** Quyết định báo cáo/thông báo theo luật và tình tiết thực tế, không tự ấn định một hạn chung.
9. **Fix:** Sửa scope, queries, identity mapping, approvals, test và chính sách quyền.
10. **Review:** Xác định residual risk và chủ sở hữu việc chưa xử lý.

### Không có nút UNDO chung

Một số dữ liệu đã bị hủy vật lý hoặc bên nhận xóa không thể khôi phục. Không vì thiếu rollback mà bỏ qua yêu cầu xóa hợp lệ, nhưng phải thiết kế **cơ chế xác minh trước thao tác không đảo ngược** và phản ứng khi thao tác sai.

## 40. Case study A — Học viên xóa tài khoản nhưng dữ liệu vẫn ở nhiều nơi

### Bối cảnh

Học viên Mai yêu cầu xóa dữ liệu. Ứng dụng có các hệ thống:

- Identity provider (`idp_sub`).
- Learning API (`learner_id`).
- Course progress DB.
- Certificate register.
- Support helpdesk.
- Search, warehouse, analytics SDK.
- Email/notification vendor.
- Backup và feature store.

Mai từng đổi email và có hai thiết bị. Helpdesk lưu email cũ, analytics dùng `device_ref`, còn email vendor dùng recipient ID riêng.

### 40.1. Những gì không nên làm

`DELETE users WHERE email = current_email` rồi trả lời “đã xóa toàn bộ thông tin”. Cách này bỏ sót liên kết email cũ, vendor, feature store và có thể xóa sai nếu email đã bị người khác dùng lại.

### 40.2. Thiết kế xử lý

| Giai đoạn | Việc làm |
| --- | --- |
| Verify | Xác minh requester và những account/alias thuộc Mai |
| Discover | Ánh xạ `idp_sub`, `learner_id`, `device_ref`, `recipient_id` |
| Legal review | Certificate/giao dịch/hold/record chung có giữ hợp lệ không? |
| Restrict | Ngăn marketing/personalization mới theo phạm vi cần ngừng |
| Execute | DB, search, warehouse, files, vendor, queue/feature adapter |
| Restore guard | Prevent old backfill/backup/message reinsertion |
| Verify | Từng đích có kết quả và hạn chế được ghi nhận |
| Respond | Thông tin trung thực về phần đã xử lý, phần giữ hợp lệ theo quy trình |

### 40.3. Tình huống khó

Một `device_ref` dùng chung với người thân. Không được xóa mọi dữ liệu của thiết bị theo suy đoán. Chỉ những event có mapping được xác minh hoặc phạm vi phù hợp mới đi vào kế hoạch; phần mơ hồ cần review/biện pháp khác.

### 40.4. Test chấp nhận

1. Học viên khác cùng tên không bị tác động.
2. Email cũ được xử lý khi có mapping đáng tin.
3. Người dùng cùng thiết bị vẫn giữ dữ liệu hợp lệ của mình.
4. Analytics warehouse không còn dữ liệu theo scope đã duyệt.
5. Vendor không nhận lại thông tin từ queue cũ.
6. Chứng chỉ được giữ/xóa đúng quyết định và không dùng cho marketing.
7. Backup restore không hồi sinh profile đã xử lý.
8. Không có raw PII trong audit deletion case.

**Bài học:** Tài khoản, email và thiết bị chỉ là những dấu vết nhận diện; **chủ thể được xác minh và mối quan hệ với bản ghi** mới là nền tảng xác định phạm vi.

## 41. Case study B — Xóa nhầm nhiều tenant vì khóa cục bộ

### Bối cảnh

Một SaaS phục vụ trường A và B, mỗi trường đánh số học viên riêng. Khi trường A đề nghị xóa tài khoản `learner_id=1042`, worker dùng quyền database toàn cục và xóa mọi hàng có learner_id đó. Học viên có cùng số ở trường B bị mất điểm.

### Root causes

| Vấn đề | Tác động |
| --- | --- |
| `learner_id` không unique toàn hệ thống | Lệnh match sai người |
| Tenant lấy từ client hoặc không được kiểm tra | Không có boundary |
| Service account có quyền DELETE toàn DB | Một lỗi logic có blast radius lớn |
| Không dry-run theo scope | Không biết expected_count |
| Cascade trên bảng phụ | Thiệt hại lan rộng |
| Không kiểm tra per-tenant outcome | Chỉ thấy job “success” |

### Biện pháp

1. Resolver lấy trusted subject–tenant mapping từ case.
2. Manifest ghi tenant, dataset, record scope và operation được phê duyệt.
3. Adapter kiểm tra tenant/record relationships trước khi xóa.
4. Quyền database bị giới hạn tối đa khả thi, có row/tenant restrictions.
5. Preview count và đối chiếu expected scope cho thao tác rủi ro cao.
6. Kiểm tra foreign key/cascade, shared records và audit.
7. Nếu phát hiện xóa nhầm, dừng workflow và kích hoạt incident runbook.

### Negative tests

Tạo hai tenant giả có cùng `learner_id`, cùng email giả nhưng subject khác; khi xóa theo case A, dữ liệu B phải không bị xóa tại cả DB, search, warehouse và vendor. Đồng thời, A không thể tự thay tenant bằng input HTTP để xóa B.

**Bài học:** “Xóa mọi row có cùng ID” không phải “xóa theo chủ thể”.

## 42. Case study C — Một ticket gồm người mua và người nhận

### Bối cảnh

An đặt đơn hàng cho Bình. Ticket Support chứa email của An, số điện thoại/địa chỉ của Bình và đoạn hội thoại với nhân viên hỗ trợ. Bình yêu cầu xóa phần dữ liệu của mình trong phạm vi được đánh giá.

### Những câu hỏi phải xem

1. Bình có phải chủ thể của các trường contact, địa chỉ và ticket không?
2. Thẩm quyền và quyền của Bình trong bối cảnh record chung là gì?
3. Đơn hàng/chứng từ nào có nghĩa vụ giữ hợp lệ?
4. Đoạn hội thoại còn thông tin của An hoặc người hỗ trợ nào?
5. Vendor giao vận đã nhận dữ liệu nào và theo vai trò gì?
6. Có attachment và bản sao search/BI cần xử lý không?

### Quyết định minh họa

| Thành phần | Operation có thể phù hợp sau review |
| --- | --- |
| Phone Bình trong contact đã hết mục đích | REDACT/DELETE theo scope |
| Chứng từ phải giữ theo nghĩa vụ riêng | RETAIN_SCOPED và hạn chế secondary use |
| Ticket có hội thoại của nhiều người | Selective redaction hoặc phương án phù hợp |
| Shipment vendor | Điều phối theo quan hệ/contract và nghĩa vụ từng bên |
| Search index | Reindex sau redaction, kiểm tra snippet/preview |
| Backup | Lifecycle/restore guard theo chính sách |

### Hai lỗi cần tránh

- **Xóa toàn bộ đơn hàng:** mất thông tin về An hoặc nghĩa vụ hợp lệ.
- **Không làm gì:** giữ mọi thông tin Bình chỉ vì đơn hàng còn tồn tại.

### Test

Sau redaction, thông tin Bình không còn xuất hiện trong các đường đọc thuộc scope; thông tin được giữ hợp lệ của An không bị hỏng. Không dùng kết quả “support ticket vẫn tồn tại” để kết luận Bình chưa được xử lý.

## 43. Case study D — Event cũ và restore làm hồ sơ tái sinh

### Bối cảnh

Một học viên đã hoàn tất quy trình xóa hợp lệ tại production. Hai ngày sau, Data Team rebuild warehouse từ bản snapshot cũ, còn một worker email replay DLQ chứa event trước khi xóa. Hệ thống tạo lại contact và gửi thông báo tới địa chỉ cũ.

### Hai đường tái sinh

~~~mermaid
flowchart LR
    OLD[("Old snapshot")] --> ETL["ETL backfill"]
    ETL --> WH[("Warehouse profile")]
    EVT["Old queued event"] --> WORK["Email worker"]
    WORK --> V["Vendor contact"]
    DEL["Approved deletion<br/>version + scoped tombstone"] -.-> ETL
    DEL -.-> WORK
    DEL -.-> V
~~~

### Những gì hệ thống thiếu

- ETL không biết deletion ledger/version.
- Worker không recheck subject/purpose trước side effect.
- DLQ retention và redrive không được review.
- Vendor không được điều phối xóa hoặc không có outcome.
- Restore runbook chỉ test database checksum.

### Thiết kế cải tiến

1. Deletion manifest tạo tombstone theo scope với version có thẩm quyền.
2. CDC/ETL/backfill áp dụng quyết định mới trước khi nhập dữ liệu.
3. Queue consumers recheck condition/subject state và chặn event cũ.
4. Vendor requests có recipient mapping và idempotency.
5. Restore ở môi trường cô lập, apply deletion/choice/hold state rồi mới mở egress.
6. Audit và reconciliation phát hiện một bản ghi cũ xuất hiện ở đích.
7. Test cả người đăng ký lại hợp lệ: không chặn dữ liệu mới chỉ vì tombstone dữ liệu cũ.

### Kết quả mong đợi

Một snapshot hoặc event cũ không được làm sống lại dữ liệu đã xử lý xóa hợp lệ. Dữ liệu mới được thu thập/được phép xử lý sau đó phải được phân biệt về version và purpose, tránh khóa người dùng vô thời hạn.

## 44. RACI: phân định ai được quyết định, ai được thực thi

**R = thực hiện; A = chịu trách nhiệm cuối; C = tham vấn; I = được thông tin.** Bảng chỉ để định hướng: tổ chức phải điều chỉnh theo pháp nhân, luật, hợp đồng và phạm vi hoạt động. Khi một hàng chứa nhiều loại quyết định, cần tách hàng thành nhiệm vụ cụ thể để **mỗi quyết định có một A rõ ràng**.

| Công việc | Privacy/Legal | Product/Data Owner | Security/IAM | Engineering/Data | SRE/Platform | Ops/QA/Vendor |
| --- | --- | --- | --- | --- | --- | --- |
| Tiếp nhận và theo dõi yêu cầu quyền | C | I | I | I | I | A/R Privacy Operations |
| Xác minh chủ thể/đại diện theo quy trình | C | I | C | C | I | A/R Privacy Operations |
| Quyết định quyền/ngoại lệ theo luật | A/R | C | C | C | I | C |
| Xác định các dataset và mục đích liên quan | C | A/R | C | R kỹ thuật | C | C |
| Duy trì subject mapping và data lineage | C | C | C | A/R | R | C |
| Xác định deletion scope sau quyết định | C/A cho phạm vi pháp lý | A cho nhu cầu dữ liệu riêng | C | R thiết kế | C | C |
| Thiết kế policy/identity và quyền job | C | C | A tiêu chuẩn bảo mật | R triển khai | R hạ tầng | C |
| Xây adapter và workflow bền vững | C | C | C | A/R | R hỗ trợ | R kiểm thử |
| Quản trị backup, restore guard | C | C | C | R tích hợp | A/R | R kiểm thử |
| Điều phối vendor/subprocessor | C/A phạm vi nghĩa vụ | C | C | R API/integration | C | R Vendor Management |
| Xác minh kết quả per-destination | C | C | C | R evidence | R evidence | A/R QA/Ops |
| Triage xóa nhầm/lộ dữ liệu kỹ thuật | C | I | A/R kỹ thuật | R | R | R điều phối |
| Quyết định nghĩa vụ báo cáo/thông báo | A/R | C | C cung cấp bằng chứng | C | C | C |
| Phê duyệt đóng case theo chính sách | C về điều kiện | I | I | C | I | A/R Privacy Operations |

### Những trách nhiệm không nên nhầm

- **Privacy/Legal** xác định điều kiện, phạm vi quyền, ngoại lệ và nghĩa vụ pháp lý.
- **Product/Data Owner** xác định dữ liệu/mục đích nghiệp vụ và nguồn dữ liệu.
- **Security/IAM** kiểm soát danh tính, least privilege, bảo vệ thông tin và sự cố.
- **Engineering/Data** triển khai mapping, adapters, idempotency, version, lineage và kiểm tra data-plane.
- **SRE/Platform** vận hành backup, snapshot, restore, queue, identity hạ tầng và monitoring.
- **Privacy Operations/QA/Vendor Management** tiếp nhận yêu cầu, theo dõi, kiểm thử, vendor outcomes và phản hồi theo trách nhiệm.

Một nhóm nhỏ có thể giao nhiều vai trò cho cùng người, nhưng **không được để người viết lệnh phá hủy tự phê duyệt mọi scope rủi ro cao mà không có kiểm soát tương xứng**.

## 45. Những sai lầm thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| Coi “delete account” là xóa toàn bộ dữ liệu | Bỏ sót nhiều hệ thống | Subject-centric inventory và downstream workflow |
| Chỉ dùng email hiện tại để tìm dữ liệu | Bỏ email cũ, vendor ID, device ref | Trusted identity mapping có history |
| Tìm theo trùng tên hoặc IP | Xóa nhầm chủ thể | Chỉ dùng mapping đã xác minh hoặc review |
| Xóa theo ID cục bộ không có tenant | Cross-tenant deletion | Tenant/subject binding phía server |
| Tự xóa mọi bản ghi khi requester là quản trị viên | Có thể vượt quyền đại diện | Xác minh actor, subject và phạm vi quyền |
| Xóa nguyên document chung cho nhiều người | Mất dữ liệu của người khác | Field-level redaction/review |
| Giữ toàn bộ vì còn một chứng từ | Over-retention | Tách purpose/field và hạn chế secondary use |
| Legal hold không có owner/release | Giữ dữ liệu vô hạn | Hold scope, review, release và audit |
| Tin soft delete là đã xóa | Raw data còn truy cập qua API/BI | Phân biệt hidden/restricted/erased |
| Ghi full hồ sơ vào deletion audit | Tạo bản sao PII mới | Metadata tối thiểu, quyền hẹp |
| Chỉ xóa primary DB | Search, warehouse, vendor còn dữ liệu | Lineage và adapters per destination |
| Quên object version/thumbnail/CDN | File vẫn truy cập được | Version-aware deletion, cache purge |
| Quên queue/DLQ | Event cũ tạo lại bản sao | TTL/recheck/tombstone/idempotency |
| Backfill warehouse từ snapshot cũ | Resurrection | Apply deletion decisions trước nhập |
| Restore backup rồi mở egress ngay | Hồ sơ đã xóa sống lại, token cũ hoạt động | Restore guard và negative tests |
| Cho worker quyền DELETE toàn hệ thống | Blast radius lớn | Least privilege theo tenant/dataset/operation |
| Không kiểm tra policy/hold trước side effect | Xóa sai sau khi điều kiện đổi | Version/recheck và transaction phù hợp |
| Retry với operation ID mới mỗi lần | Lệnh trùng hoặc tác động lệch | Durable idempotency |
| Hệ thống trả 202 nên đóng case | Vendor chưa thực thi | Outcome reconciliation |
| Vendor không phản hồi thì tự coi NOT_APPLICABLE | Giấu điểm chưa xác minh | PARTIAL/UNVERIFIED và escalation |
| Xóa dữ liệu nguồn và coi AI model sạch | Feature/embedding/model có thể còn liên quan người | ML lineage và phương án phù hợp |
| Stable hash được gọi là anonymous | Có thể liên kết danh tính | Re-identification review |
| Không biết nơi lưu nhưng ghi “xóa hết” | Tuyên bố không có căn cứ | Disclosure giới hạn và kế hoạch khắc phục |
| Một case vừa xóa vừa giữ mọi thứ | Quyết định scope mâu thuẫn | Operations theo dataset/field/purpose |
| Không có dry-run trên thao tác rủi ro cao | Dễ xóa nhầm hàng loạt | Preview, expected count, approval |
| Không theo dõi SLA/deadline | Yêu cầu bị kẹt ở vendor | Case owner, alerts và escalation |
| Không quản lý người không có account | Bỏ dữ liệu người nhận hàng/người được nhắc | Multi-subject mapping |
| Không quản lý re-registration | Tombstone chặn dữ liệu mới vĩnh viễn | Version/purpose separation |
| Chỉ test đơn vị hàm DELETE | Không chứng minh search/cache/vendor | Integration tests và evidence |
| Xem deletion ledger là ngoài luật | Lưu stable IDs mãi mãi | Retention, minimization, access controls |
| Dùng luật của một khu vực cho mọi nơi | Sai quyền, ngoại lệ và thời hạn | Privacy/Legal review theo chế độ áp dụng |

### Bốn điều cần nhớ

**Không có identity mapping đáng tin → không thể xóa đúng người. Không có policy review → không biết xóa được gì. Không có lineage → không thể xử lý đủ nơi. Không có evidence → không thể khẳng định đã hoàn tất.**

## 46. Ma trận kiểm thử xóa theo chủ thể trên nhiều hệ thống

Hãy dùng dữ liệu giả và môi trường được phép, không cố xóa dữ liệu thật của người khác để kiểm thử. Với thao tác phá hủy, cần kết hợp test logic, integration, data-plane và kiểm chứng sau khi chạy.

| Mã | Tình huống kiểm thử | Kết quả mong đợi |
| --- | --- | --- |
| DEL-01 | Yêu cầu chưa xác minh requester | Không xóa dữ liệu, case được theo dõi |
| DEL-02 | Người đại diện thiếu thẩm quyền cho scope | BLOCK/REVIEW, không xóa |
| DEL-03 | Subject có email cũ và mới | Mapping đáng tin tìm đúng dữ liệu liên quan |
| DEL-04 | Hai người trùng tên | Không tự gộp/xóa nhầm |
| DEL-05 | Số điện thoại đã chuyển người dùng | Không xóa người mới vì giá trị trùng |
| DEL-06 | Hai tenant cùng learner_id | Chỉ tác động tenant trong case |
| DEL-07 | Client đổi tenant_id trong request | Không mở rộng scope |
| DEL-08 | Hai account cùng subject nhưng quan hệ chưa chứng minh | REVIEW_REQUIRED thay vì auto-delete |
| DEL-09 | Thiết bị dùng chung của hai học viên | Không xóa toàn bộ events của người thứ hai |
| DEL-10 | Subject không có account nhưng nằm trong ticket | Có cách nhận diện/review theo record |
| DEL-11 | Ticket gồm requester và người khác | Redaction/xóa đúng phần, bảo vệ quyền người khác |
| DEL-12 | Chứng từ còn nghĩa vụ giữ hợp lệ | RETAIN_SCOPED; không dùng cho purpose đã kết thúc |
| DEL-13 | Legal hold mới có hiệu lực trước job | Recheck ngăn xóa phần đang hold |
| DEL-14 | Hold bị giải phóng | Review lại retention, không KEEP_FOREVER |
| DEL-15 | Hold registry timeout | Không xóa bừa, không cho processing ngoài scope |
| DEL-16 | Không tìm thấy policy version | REVIEW_REQUIRED, không thực thi phá hủy |
| DEL-17 | Manifest bị sửa bởi workload không có quyền | Từ chối |
| DEL-18 | Policy đổi giữa plan và execute | Version binding/recheck ngăn thao tác cũ |
| DEL-19 | Deletion worker thử xóa dataset ngoài quyền | Từ chối ở data-plane |
| DEL-20 | Foreign-key cascade ảnh hưởng record người khác | Test phát hiện và chặn thiết kế sai |
| DEL-21 | DB row xóa xong nhưng replica còn trễ | Không gắn VERIFIED sớm |
| DEL-22 | Search index còn snippet cũ | Adapter reindex và verify |
| DEL-23 | Cache phục vụ hồ sơ đã xóa | Invalidate hoặc chặn theo policy |
| DEL-24 | CDN còn thumbnail/signed URL | Purge/expire và kiểm chứng phạm vi |
| DEL-25 | Object versioning giữ version cũ | Xử lý theo lifecycle/ngoại lệ có evidence |
| DEL-26 | File đính kèm chứa dữ liệu nhiều người | Không hủy ngoài scope |
| DEL-27 | Warehouse có subject surrogate key | Xóa qua mapping đúng, không dựa raw email |
| DEL-28 | BI notebook lưu export cũ | Inventory và remediation có owner |
| DEL-29 | CDC job backfill sau deletion | Ledger/version ngăn tái nhập |
| DEL-30 | Queue event cũ được replay | Không tạo vendor contact đã xử lý xóa |
| DEL-31 | Event arrives out of order | Không đảo ngược quyết định mới |
| DEL-32 | DLQ redrive từ một tenant khác | Recipient/tenant/scope vẫn được xác minh |
| DEL-33 | Hai worker nhận cùng deletion task | Atomic claim, idempotent outcome |
| DEL-34 | Timeout sau khi vendor đã thực hiện | Reconcile thay vì xóa scope khác |
| DEL-35 | Vendor chỉ trả ACK | Không gắn VERIFIED |
| DEL-36 | Vendor subprocessor báo partial | Case PARTIAL/escalation |
| DEL-37 | Vendor là controller độc lập | Chuyển review vai trò, không giả định quyền ra lệnh |
| DEL-38 | Backup restore bản cũ | Không hồi sinh dữ liệu đã xóa trong scope |
| DEL-39 | Restore IAM/secret cũ | Không mở lại quyền hoặc job không còn hợp lệ |
| DEL-40 | Model feature chứa subject_ref | Xóa/hạn chế theo lineage khi áp dụng |
| DEL-41 | Embedding được gọi “anonymous” nhưng còn linkable | Review mức nhận diện, không tự cho PASS |
| DEL-42 | Xóa raw PII nhưng audit ghi cả payload | Test redaction/audit phát hiện |
| DEL-43 | Operation đã xóa bị gửi lại | Không nhân đôi tác động hoặc xóa record mới |
| DEL-44 | Người cũ đăng ký tài khoản mới hợp lệ | Tombstone cũ không chặn dữ liệu mới ngoài phạm vi |
| DEL-45 | Một record có cả purpose marketing và transaction | Không giữ toàn bộ marketing vì transaction |
| DEL-46 | Request chỉ đòi xóa một loại dữ liệu | Không mở rộng ngoài yêu cầu/quyết định |
| DEL-47 | Một dataset không tìm thấy do thiếu mapping | UNVERIFIED, không NOT_APPLICABLE tùy tiện |
| DEL-48 | Lỗi log/trace làm lộ request body | Không phát sinh bản sao PII trong audit |
| DEL-49 | Xóa với policy engine unavailable | Fail-safe, có review, không KEEP_FOREVER âm thầm |
| DEL-50 | Deletion case deadline có nguy cơ trễ | Alert và owner escalation theo quy trình |
| DEL-51 | Phục hồi dữ liệu xóa nhầm từ backup | Không tái sinh các deletion hợp lệ khác |
| DEL-52 | Search reindex chưa xong nhưng DB đã xóa | Trạng thái phản ánh chờ hội tụ |
| DEL-53 | Object storage trả 204 nhưng version cũ còn | Không gắn verified physical erasure |
| DEL-54 | Notification vendor lưu contact ở nhiều audience | Scope và API vendor được kiểm tra |
| DEL-55 | Đổi region/processor khi case chưa hoàn thành | Reassessment của đích và lineage |
| DEL-56 | Event source bất biến có payload PII | Có phương án xử lý theo architecture và review, không chỉ append DeleteEvent |
| DEL-57 | Một tenant bị xóa nhưng trường khác giữ hồ sơ theo quan hệ riêng | Không xóa dữ liệu khác tenant thiếu thẩm quyền |
| DEL-58 | Wrong subject discovered mid-workflow | Containment/incident, không tự hoàn tất |
| DEL-59 | Cơ chế xóa không hỗ trợ một field | PARTIAL/REVIEW, xem redesign/mitigation |
| DEL-60 | Case hoàn thành các đích nhưng còn unknown nơi lưu | Không tuyên bố “xóa tuyệt đối mọi nơi” |

### Thông tin phải có cho mỗi test

| Thuộc tính | Nội dung |
| --- | --- |
| test_id | Mã và phiên bản |
| preconditions | Subject/tenant giả, policy, hold, data map |
| operation | Request hoặc job cần kiểm tra |
| expected_result | Kết quả ở từng storage, đường đọc và downstream |
| actual_result | Thực tế quan sát, không tự suy |
| evidence_ref | Trace/log được bảo vệ, count, adapter outcome |
| negative_assertion | Những record không được mất hoặc không được tái sinh |
| owner/status | PASS, FAIL, PARTIAL, UNVERIFIED và người xử lý |

**Chỉ PASS khi điều cần kiểm tra đã được quan sát trong phạm vi đủ.** Việc không thấy lỗi trong log không chứng minh job không có đường bypass.

## 47. Bài tập thực hành theo mức độ tăng dần

### Bài tập A — Một học viên có ba identifier

Một học viên giả có `idp_sub=A100`, `learner_id=42`, email cũ và mới, `device_ref=D1` dùng chung với một người khác; CRM dùng `crm_contact_id=C900`.

**Yêu cầu:**

1. Vẽ identity graph với nguồn bằng chứng cho từng liên kết.
2. Đánh dấu link nào tin cậy và link nào cần review.
3. Lập deletion scope theo tenant, subject và các hệ thống.
4. Viết năm negative tests, bao gồm “thiết bị dùng chung”.
5. Giải thích vì sao tìm theo email hiện tại không đủ, nhưng xóa toàn bộ device_ref cũng sai.

**Gợi ý:** Sử dụng subject resolver và mapping có thẩm quyền; không lấy similarity score làm căn cứ phá hủy dữ liệu người khác.

### Bài tập B — Hai trường học có cùng mã học viên

Trường A và B đều có `student_id=105`. Admin của A yêu cầu xóa dữ liệu học viên thuộc A. Worker có quyền DELETE toàn cơ sở dữ liệu.

**Yêu cầu:** Thiết kế ràng buộc actor–tenant–subject, permission của worker, manifest, preview count, database predicate và các ca test tại DB/search/warehouse.

**Gợi ý:** Một service token hợp lệ không chứng minh actor có quyền trên dữ liệu tenant B; mọi adapter cần kiểm tra scope phía server.

### Bài tập C — Ticket có nhiều chủ thể

Ticket của An có tên và contact của Bình, ảnh giấy tờ của C, nội dung do nhân viên Support viết. Bình yêu cầu xóa dữ liệu thuộc mình.

**Yêu cầu:**

1. Lập bảng trường–chủ thể–mục đích.
2. Nêu phương án selective redaction/retention hoặc review.
3. Xác định ticket, attachment, OCR, search snippet, backup và vendor.
4. Thiết kế cách verify mà không xuất lại full ticket.
5. Nêu trường hợp nào phải chuyển Privacy/Legal thay vì xóa cả record.

**Gợi ý:** Bản ghi chung không có một “owner” duy nhất cho mọi trường. Cần bảo vệ quyền của từng người theo phạm vi.

### Bài tập D — Vendor phản hồi 202 nhưng không xóa toàn bộ

Một processor email nhận yêu cầu xóa contact. Response 202 Accepted; sau đó UI vendor không hiển thị contact, nhưng chiến dịch cũ, event analytics và subprocessor chưa được đối chiếu.

**Yêu cầu:** Thiết kế operation contract, idempotency ID, trạng thái SENT/ACK/EXECUTED/VERIFIED, đường kiểm chứng và escalation. Phân biệt việc processor nhận chỉ dẫn với trách nhiệm riêng của controller độc lập.

**Gợi ý:** Cần xác minh phạm vi từng sản phẩm/đích; không đưa yêu cầu thành COMPLETED vì một API trả thành công.

### Bài tập E — Queue và data lake làm dữ liệu tái sinh

Một hồ sơ đã bị xóa hợp lệ. ETL thực hiện backfill từ snapshot cũ, còn DLQ replay event tiếp thị đã lưu trước quyết định xóa.

**Yêu cầu:** Thiết kế tombstone có version/tenant, nguồn sự thật, consumer recheck, test replay, cách ngăn re-registration hợp lệ bị ảnh hưởng và retention của ledger.

**Gợi ý:** Key tombstone chỉ có email hoặc tên là chưa đủ; nhiều consumer cần kiểm tra trạng thái mới nhất trước side effect.

### Bài tập F — Xóa nhầm vì cascade và legal hold

Một lệnh xóa parent account làm tự động xóa cả bảng thanh toán và ticket có hold. Một yêu cầu mới chỉ được duyệt xóa dữ liệu profile.

**Yêu cầu:** Phân tích foreign key/cascade, đề xuất thay đổi model, cách preview, sự phân tách quyền giữa runtime và migration, incident runbook và test restore khi xóa nhầm.

**Gợi ý:** Transaction thành công không chứng minh scope nghiệp vụ đúng. Hold có hiệu lực phải được kiểm tra gần tác vụ.

### Bài tập G — Dữ liệu đã đưa vào mô hình gợi ý

Raw progress, selected interests và ticket text được đưa vào feature store; model tạo `dropout_score` gắn learner_ref. Một học viên yêu cầu xóa theo quyền đang xem xét.

**Yêu cầu:** Vẽ lineage tới feature, embedding, training dataset, model checkpoints, outputs và vendor; đánh giá có thể xử lý từng nơi ra sao, giới hạn của model unlearning và thông tin nào chưa đủ để tuyên bố VERIFIED.

**Gợi ý:** Đừng dùng cách “xóa bảng source” để kết luận model không còn thông tin cá nhân; cũng không mặc định mọi aggregate đều là PII.

### Bài tập H — Hoàn thiện quy trình từ yêu cầu tới response

Một người dùng gửi yêu cầu xóa dữ liệu. Có sáu destination: primary DB, search, warehouse, support files, vendor và backup. DB/search đã VERIFIED; warehouse PARTIAL, vendor ACK, support đang review vì record chung, backup có restore guard chưa test.

**Yêu cầu:**

1. Lập bảng trạng thái từng destination và aggregate state.
2. Xác định owner/escalation cho các điểm mở.
3. Đề xuất việc gì phải chặn trong lúc chờ.
4. Nêu bằng chứng cần trước khi đóng từng task.
5. Viết phản hồi trung thực cho chủ thể theo hướng được Privacy/Legal duyệt; không nói “đã xóa mọi nơi”.

**Gợi ý:** Scope hợp lệ và trạng thái thực mới là cơ sở phản hồi, không phải một dòng COMPLETED ở dashboard.

### Thang tự đánh giá

Với mỗi tiêu chí, chấm **0 = chưa có; 1 = có mô tả nhưng thiếu chủ thể/scope/evidence; 2 = có quyết định, owner và kiểm chứng rõ**.

| Tiêu chí | Đạt 2 điểm khi |
| --- | --- |
| Subject identity | Mapping có nguồn và xử lý xung đột/tenant |
| Rights/retention review | Phân biệt delete, restrict, redact và giữ ngoại lệ |
| Full data lineage | DB, logs, cache, queue, vendor, backup, derived |
| Workflow bền vững | Version, idempotency, retry, PARTIAL và restore guard |
| Security | Identity quyền nhỏ nhất, không xóa nhầm người |
| Evidence/governance | Per-system outcomes, owner, audit tối thiểu, phản hồi đúng |

Mục tiêu tự học gợi ý **10/12 điểm** và có ít nhất ba negative tests được xác minh ở data-plane. Điểm số không có giá trị thay cho phê duyệt pháp lý hoặc kiểm toán production.

## 48. Checklist thiết kế và nghiệm thu xóa theo chủ thể

### A. Người yêu cầu và chủ thể

- [ ] Case có mã, thời điểm, owner và quy trình theo dõi deadline thích hợp.
- [ ] Requester và quyền đại diện được xác minh theo mức rủi ro.
- [ ] Không thu thêm giấy tờ không cần thiết để thực hiện quyền.
- [ ] Subject resolver có mapping đáng tin từ identity provider tới các hệ thống.
- [ ] Có rà soát email cũ, account cũ, vendor IDs và bút danh khi liên quan.
- [ ] Không suy luận xóa theo trùng tên, IP hoặc shared device.
- [ ] Subject và tenant được ràng buộc phía server, không tin client input.
- [ ] Bản ghi có nhiều chủ thể được phân loại để không xóa nhầm.
- [ ] Điểm xung đột mapping có người phụ trách review.

### B. Quyết định phạm vi

- [ ] Yêu cầu là xóa, hạn chế, rút lựa chọn, đóng account hay retention đã được phân biệt.
- [ ] Purpose/condition và quyền liên quan được Privacy/Legal xem xét khi cần.
- [ ] Nghĩa vụ lưu riêng/hold có phạm vi, lý do, owner và review/release.
- [ ] Dữ liệu còn phải giữ không bị tiếp tục dùng cho purpose đã kết thúc.
- [ ] Xác định field, record, dataset và operation phù hợp.
- [ ] Không có lệnh “xóa toàn bộ hồ sơ” thiếu xác nhận scope.
- [ ] Quyết định có policy/manifest version, người phê duyệt và audit.
- [ ] Khi policy/hold/identity chưa rõ, có REVIEW_REQUIRED và hạn chế xử lý phù hợp.

### C. Inventory và tất cả nơi lưu

- [ ] Primary, replica, indexes, cache, CDN và materialized views đã được xét.
- [ ] Queue, outbox, delayed tasks, DLQ và replay buffers đã nằm trong kế hoạch.
- [ ] Raw/derived warehouse, data lake, BI exports và notebooks được rà soát.
- [ ] Files, attachment, thumbnails, object versioning và signed URLs đã được xét.
- [ ] Logs/traces/audit có retention và data minimization riêng.
- [ ] CRM, marketing, notification, support, cloud, AI vendors và subprocessors được ghi nhận.
- [ ] Backup/DR, snapshot và môi trường restore được quản lý.
- [ ] ML features, embeddings, predictions và model artifacts được đánh giá mức liên kết.
- [ ] Những điểm chưa biết được ghi UNKNOWN với owner, không đánh dấu đã xóa.

### D. Thực thi và bảo mật

- [ ] Orchestrator lưu workflow bền vững, không mất trạng thái khi crash.
- [ ] Adapter có identity/quyền nhỏ nhất theo operation/dataset/tenant.
- [ ] Mọi side effect được kiểm tra bởi manifest được phê duyệt và version thích hợp.
- [ ] Có idempotency và atomic claim/race protection.
- [ ] Có recheck khi hold, purpose, mapping hoặc policy thay đổi.
- [ ] Xóa ở record/field level không gây cascade ngoài phạm vi.
- [ ] Chạy dry-run/preview và review trước thao tác rủi ro cao.
- [ ] Retry có giới hạn, biết khi nào không an toàn để retry.
- [ ] Không serialize full PII vào workflow event, log hoặc support chat.
- [ ] Có cơ chế ngăn consumer/ETL/backfill/restore tái tạo dữ liệu cũ.
- [ ] Offline client và endpoint đọc không tiếp tục phục vụ dữ liệu đã bị xử lý.

### E. Kiểm chứng và phản hồi

- [ ] Có trạng thái per-destination, không chỉ một checkbox toàn case.
- [ ] Phân biệt SENT, ACK, EXECUTED, PARTIAL, EXCEPTION, VERIFIED.
- [ ] Vendor và subprocessor được phối hợp theo vai trò/hợp đồng liên quan.
- [ ] Đã kiểm tra đường đọc và storage semantics tại nơi phù hợp.
- [ ] Có bằng chứng về những nơi chưa thể kiểm chứng.
- [ ] Audit tối thiểu không giữ hồ sơ đã xóa trái mục đích.
- [ ] Có test wrong tenant, wrong subject, shared records, hold, retry và restore.
- [ ] Có người chịu trách nhiệm incident, SLA, escalation và residual risk.
- [ ] Trả lời chủ thể chỉ theo kết quả/scope đã được xác minh và quy định áp dụng.
- [ ] Case không bị đóng khi còn điểm PARTIAL quan trọng chưa xử lý/đánh giá.

### Câu hỏi nghiệm thu cuối

Một reviewer độc lập phải truy vết được:

**Requester authority → Verified subject + tenant → Identifier mappings → Data inventory/lineage → Purpose/retention/hold decisions → Approved per-destination manifest → Scoped operations → Replay/restore guard → Evidence per destination → Exception review → Case response**.

Nếu thiếu một mắt xích, hãy ghi **PENDING/UNVERIFIED** cùng owner và biện pháp, không tuyên bố đã xóa hoàn tất.

## 49. Tài liệu tham khảo và hướng mở rộng

### Quy định và hướng dẫn pháp lý

1. **GDPR, Regulation (EU) 2016/679**, đặc biệt Điều 5 (nguyên tắc xử lý, giới hạn mục đích và lưu giữ), Điều 12–15 về minh bạch/quyền liên quan, **Điều 17** (quyền xóa và các điều kiện/ngoại lệ), Điều 18 (hạn chế xử lý), Điều 19 (thông báo việc sửa/xóa/hạn chế tới các bên nhận trong phạm vi áp dụng), Điều 28 (bên xử lý), Điều 32 (bảo mật). [EUR-Lex — GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **Pháp luật bảo vệ dữ liệu cá nhân Việt Nam và văn bản hướng dẫn hiện hành**, bao gồm quy định về quyền chủ thể, trách nhiệm của các bên, điều kiện và việc xóa/giữ trong phạm vi áp dụng. Cần kiểm tra đúng phiên bản có hiệu lực và quy định chuyên ngành cho từng hồ sơ. [Công báo Chính phủ](https://congbao.chinhphu.vn/), [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/).
3. **Quy định chuyên ngành** về kế toán, chứng từ, giao dịch, y tế, giáo dục, lao động hoặc tranh chấp có thể tạo các điều kiện giữ hồ sơ khác nhau. Không lấy một hạn lưu ví dụ trong bài làm quy định chung; phải hỏi Privacy/Legal theo đối tượng và hoạt động.

### Khuôn khổ kỹ thuật

4. **NIST Privacy Framework** — quản trị rủi ro quyền riêng tư trên vòng đời xử lý và chia sẻ: [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
5. **NIST SP 800-88 — Guidelines for Media Sanitization** — hướng dẫn lựa chọn phương pháp và bằng chứng vệ sinh/hủy phương tiện lưu tùy loại dữ liệu, kỹ thuật và hệ thống. Cần kiểm tra revision hiện hành trước triển khai: [NIST SP 800-88 series](https://csrc.nist.gov/pubs/sp/800/88).
6. **NIST SP 800-53 — Security and Privacy Controls** — các nhóm kiểm soát truy cập, kiểm toán, bảo vệ dữ liệu, hệ thống và trách nhiệm: [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).
7. **OWASP Cheat Sheet Series** — thực hành access control, logging, secrets, API security và bảo vệ dữ liệu đầu vào/đầu ra: [OWASP Cheat Sheets](https://cheatsheetseries.owasp.org/).
8. **Hướng dẫn chính thức của cloud, database và vendor đang dùng** — kiểm tra thật các khả năng xóa version/snapshot, compaction, queue TTL, search refresh, key destruction, vendor erasure API và data retention. Một tính năng có tên “delete” ở hai nhà cung cấp có thể có ngữ nghĩa rất khác nhau.

**Cách dùng nguồn:** Luật và chính sách quyết định phạm vi/quyền/nghĩa vụ; tài liệu kỹ thuật hỗ trợ implementation và verification. Không dùng một mẫu SQL, YAML, API response hoặc chứng nhận bảo mật để tự kết luận một yêu cầu xóa đã được xử lý hợp pháp và đầy đủ trên mọi nơi.

## 50. Tổng kết: xóa theo người là một hệ thống kiểm soát vòng đời

**Xóa theo chủ thể trên nhiều hệ thống không phải một câu SQL và cũng không kết thúc tại trang quản lý tài khoản.** Nó bắt đầu bằng định danh người có thẩm quyền, xác định đúng dữ liệu và quan hệ giữa các chủ thể, xem mục đích/retention/ngoại lệ, rồi đưa quyết định có phạm vi đến từng nơi dữ liệu đã được sao chép, chia sẻ hoặc dẫn xuất.

Một kiến trúc tốt cần có **subject resolver đáng tin; dữ liệu được map đến đúng nguồn/tenant; deletion manifest được phê duyệt; adapters có quyền nhỏ nhất; workflow bền vững; tombstone/version và restore guard; theo dõi vendor; bằng chứng per-location; xử lý PARTIAL/UNKNOWN có owner**. Đặc biệt, dữ liệu được giữ theo ngoại lệ không được mặc nhiên tiếp tục phục vụ hoạt động đã hết mục đích.

### Thực hành ngay

Trong một hệ thống thử, hãy chọn một chủ thể giả có **ít nhất hai identifier và hai tenant có cùng ID cục bộ**, lập data map gồm **database, search, queue, warehouse, vendor và backup**, xây manifest với một trường cần xóa, một trường phải giữ theo scope, một record chung với người khác. Viết tối thiểu **tám negative tests**, gồm wrong-tenant, mapping conflict, legal hold, duplicate job, vendor ACK chưa thực thi, DLQ replay và restore snapshot. Ghi kết quả từng nơi là **EXECUTED, VERIFIED, PARTIAL, EXCEPTION hoặc UNVERIFIED** đúng theo bằng chứng.

Khi có thể trả lời bằng dữ liệu kiểm chứng được **“đúng người nào, xóa dữ liệu nào ở hệ thống nào, giữ phần nào vì lý do gì, có thể tái sinh không và ai xác minh kết quả?”**, bạn đã biến *Privacy by Design* thành **năng lực xóa và hủy dữ liệu theo chủ thể, xuyên nhiều hệ thống, có trách nhiệm và có thể giải trình**.
