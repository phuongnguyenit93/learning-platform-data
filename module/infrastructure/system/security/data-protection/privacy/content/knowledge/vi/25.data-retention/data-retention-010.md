# Kiểm tra dữ liệu quá hạn

## 1. Mục tiêu học tập

Sau bài học này, bạn có thể:

1. Giải thích **dữ liệu quá hạn (overdue/expired data)** trong quản trị thời hạn lưu giữ và phân biệt dữ liệu *đến hạn xem xét* với dữ liệu *phải xóa ngay theo quyết định đã được xác minh*.
2. Xây dựng **quy tắc retention** theo loại dữ liệu, mục đích, chủ thể, sự kiện bắt đầu tính hạn, thời lượng/tiêu chí kết thúc và ngoại lệ được phê duyệt.
3. Thiết kế quy trình **kiểm tra dữ liệu quá hạn** định kỳ, theo sự kiện và bằng công cụ: khám phá dữ liệu, tính hạn, đối chiếu trạng thái và xử lý sai lệch.
4. Phát hiện dữ liệu quá hạn ở **cơ sở dữ liệu, file/object storage, cache, log, message queue, data warehouse, BI, backup, SaaS, vendor và dữ liệu phát sinh từ AI**.
5. Phân biệt **hết hạn theo chính sách**, **hết mục đích**, **yêu cầu quyền chủ thể**, **legal hold**, nghĩa vụ lưu theo luật và ngoại lệ cần thẩm quyền.
6. Áp dụng **data lineage, deletion propagation, policy versioning, dry-run, phê duyệt, thực thi theo lô và bằng chứng kiểm chứng** để giảm rủi ro xóa sai lẫn giữ thừa.
7. Thực hành với **SQL lọc ứng viên, JavaScript đánh giá điều kiện, YAML cấu hình chính sách, JSON sự kiện, Mermaid workflow**, ma trận kiểm thử, tình huống và checklist.
8. Định nghĩa **KPI, owner, RACI, cảnh báo và cơ chế escalation** để kiểm tra không chỉ phát hiện dữ liệu quá hạn mà còn **khắc phục thực tế và phòng tái diễn**.
9. Kết nối kiểm tra quá hạn với **Privacy by Design, tối thiểu hóa, giới hạn mục đích, minh bạch, quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư**.

> **Tư tưởng cốt lõi:** Một bản ghi cũ không mặc nhiên là dữ liệu cần xóa; một bản ghi mới cũng có thể đã **không còn mục đích xử lý**. “Kiểm tra dữ liệu quá hạn” nghĩa là so sánh **sự tồn tại thực tế của dữ liệu** với **mục đích, quy tắc và điều kiện lưu giữ còn hiệu lực**, rồi đưa ra quyết định có thể giải thích và kiểm chứng. Đếm bản ghi hết hạn mới là bước đầu; phải quản trị cả **ngoại lệ, bản sao, thực thi và bằng chứng**.

**Phạm vi:** Bài thuộc chương *Lưu trữ và thời hạn* của mô-đun `SECURITY_DATA_PROTECTION_PRIVACY` về quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân. Các thời hạn, lịch chạy, ngưỡng và biểu mẫu trong bài là **ví dụ thiết kế**, không phải mốc pháp luật bắt buộc chung. Tại Việt Nam hoặc quốc gia khác, phải xác minh **quy định đang có hiệu lực theo hoạt động, loại dữ liệu, nghĩa vụ lưu, vai trò và thẩm quyền** trước khi quyết định xóa, giữ, ẩn danh hay thông báo.

## 2. “Dữ liệu quá hạn” là gì?

**Dữ liệu quá hạn** trong một chương trình lưu giữ là dữ liệu đã vượt **mốc hoặc điều kiện lưu giữ được xác định áp dụng** nhưng vẫn còn tồn tại hoặc tiếp tục được xử lý ở nơi không còn được phép/không còn cần thiết. Trong thực hành, cần phân biệt những trạng thái:

| Trạng thái | Ý nghĩa | Hành động tiếp theo |
| --- | --- | --- |
| **Trong hạn** | Chưa tới mốc kết thúc phù hợp; mục đích và điều kiện khác vẫn đáp ứng | Bảo vệ, giới hạn quyền, tiếp tục giám sát |
| **Sắp đến hạn** | Gần mốc kết thúc theo ngưỡng cảnh báo nội bộ | Chuẩn bị xử lý, xác nhận owner và downstream |
| **Đến hạn xem xét** | Có dấu hiệu hết một quy tắc nhưng điều kiện/ngoại lệ cần xác minh | Đánh giá tự động theo rule hoặc chuyển review |
| **Đủ điều kiện xử lý hết hạn** | Policy/luật và các điều kiện loại trừ đã được xác minh | Xóa, hủy định danh, archive/hạn chế theo quyết định phù hợp |
| **Quá hạn chưa khắc phục** | Đã đến hạn và biện pháp cần thiết chưa được thực thi/kiểm chứng | Finding, owner, ưu tiên, hạn xử lý và escalation |
| **Được giữ theo ngoại lệ** | Có căn cứ/điều kiện lưu tiếp, phạm vi và thời điểm review rõ | Hạn chế sử dụng, bảo vệ, rà định kỳ |
| **Không xác định** | Không biết mục đích, retention clock, nguồn dữ liệu hoặc căn cứ lưu | Mở finding; không tự xóa hàng loạt hay giữ vô hạn |

### 2.1. Ví dụ đơn giản

Một dịch vụ gửi thông báo học tập giữ **delivery log** theo lịch do tổ chức phê duyệt. Nếu mốc được xác định là `expires_at=2026-12-01T00:00:00Z`, tới thời điểm đó bản log cần được **đánh giá xử lý theo policy**. Nhưng có thể tồn tại một sự kiện điều tra hợp lệ, nghĩa vụ lưu hoặc tình trạng dữ liệu chưa được xác minh; hệ thống không nên tự ra lệnh xóa chỉ vì so sánh hai chuỗi ngày.

### 2.2. Cũ, ít dùng và quá hạn không giống nhau

- **Old:** được tạo từ lâu.
- **Unused:** ít hoặc không được truy cập.
- **Expired:** quy tắc/căn cứ lưu liên quan đã kết thúc.
- **Unnecessary:** không còn cần cho mục đích phù hợp.
- **Incorrect:** dữ liệu sai hoặc lỗi thời về nội dung.
- **Orphaned:** không xác định được owner, nguồn, mục đích hoặc quan hệ.

Các tính chất có thể trùng nhau nhưng **không thể dùng một thuộc tính thay tất cả**.

## 3. Vì sao cần kiểm tra dữ liệu quá hạn?

Lưu dữ liệu cá nhân sau khi hết mục đích/điều kiện có thể làm tăng:
- **Nguy cơ lộ lọt:** bản ghi cũ vẫn có thể bị truy cập, đánh cắp hoặc xuất sang bên khác.
- **Nguy cơ sử dụng sai mục đích:** dữ liệu cũ bị dùng cho marketing, profiling hoặc AI training không được đánh giá.
- **Khả năng ảnh hưởng chủ thể:** hồ sơ lỗi thời khiến quyết định về học viên, phụ huynh hoặc nhân viên sai.
- **Phạm vi sự cố:** nhiều bản sao cũ làm tăng số người, hệ thống và vendor phải điều tra.
- **Khó thực hiện quyền:** yêu cầu xóa/hạn chế phải tìm qua cache, warehouse, backup, SaaS và AI outputs.
- **Chi phí vận hành:** lưu trữ, backup, indexing, bảo vệ, audit và bảo trì.
- **Trách nhiệm giải trình yếu:** không chứng minh được vì sao một hồ sơ vẫn tồn tại hoặc đã được xử lý đến đâu.

Nhưng **xóa quá sớm** cũng có rủi ro: mất dữ liệu cần thiết cho dịch vụ, nghĩa vụ pháp luật, quyền của cá nhân, điều tra đang được cho phép hoặc bảo toàn bằng chứng. Quy trình tốt phải giảm **cả rủi ro giữ thừa lẫn rủi ro xóa sai**.

### 3.1. Nguyên tắc cân bằng

**Data minimization** không có nghĩa “xóa tất cả ngay lập tức”. Nó đòi hỏi **không giữ lâu hơn cần thiết cho mục đích và điều kiện áp dụng**, đồng thời thiết kế được cách lưu tiếp khi có nghĩa vụ/ngoại lệ hợp lệ và kiểm soát riêng cho phần đó.

## 4. Retention period, retention clock và disposal action

Một quy tắc lưu giữ đầy đủ không chỉ chứa `duration_days=365`.

| Thành phần | Câu hỏi |
| --- | --- |
| **Data category** | Loại dữ liệu nào và độ nhạy cảm ra sao? |
| **Purpose** | Giữ để làm gì? Có nhiều mục đích không? |
| **Record scope** | Bản ghi, hồ sơ, tenant, từng trường hay toàn dataset? |
| **Clock trigger** | Bắt đầu đếm từ tạo bản ghi, kết thúc hợp đồng, sự kiện cuối, tuổi của người liên quan hay sự kiện khác? |
| **Duration / criterion** | Bao lâu, hoặc điều kiện nào đánh dấu hết nhu cầu? |
| **Expiry computation** | Cách tính mốc với múi giờ, sự kiện và version? |
| **Legal/contractual constraints** | Có nghĩa vụ lưu, ngoại lệ hoặc quyền khác? |
| **Disposition** | Xóa, hủy định danh có kiểm chứng, giới hạn/archive hay hành động khác? |
| **Propagation** | Các bảng phụ, file, cache, log, vendor, backup có quan hệ gì? |
| **Verification** | Làm sao chứng minh đã xử lý đúng phạm vi? |
| **Accountability** | Owner, người phê duyệt, nơi lưu bằng chứng và lần rà lại? |

### 4.1. Retention clock là thời điểm nào?

Các mốc có thể gặp:
- `created_at`: khi bản ghi được tạo.
- `updated_at`: khi một sự kiện được phép làm mới thời hạn thực sự xảy ra.
- `account_closed_at`: khi tài khoản/hợp đồng kết thúc.
- `course_completed_at`: khi khóa học kết thúc.
- `last_service_activity_at`: khi một hoạt động nghiệp vụ có ý nghĩa diễn ra.
- `consent_withdrawn_at`: khi rút đồng ý với mục đích nhất định.
- `case_closed_at`: khi một vụ việc hỗ trợ hoàn thành.
- `contract_terminated_at`: khi quan hệ vendor kết thúc.
- `legal_hold_released_at`: khi nghĩa vụ giữ riêng được giải tỏa, nếu policy tính lại theo mốc đó.
- **Sự kiện/điều kiện đặc biệt** được xác định trong chính sách.

Không có một mốc “last modified” đúng cho mọi dữ liệu.

### 4.2. Đừng dùng `updated_at` một cách máy móc

Một job kỹ thuật tự cập nhật `updated_at` mỗi ngày có thể **vô tình kéo dài retention vô hạn**. Clock trigger phải gắn với **sự kiện nghiệp vụ được chấp nhận**, không phải bất kỳ thao tác ghi nào.

## 5. Retention rule theo loại dữ liệu và mục đích

Một hệ thống học tập có thể có:

| Dữ liệu | Mục đích minh họa | Clock trigger có thể xem | Lưu ý |
| --- | --- | --- | --- |
| Hồ sơ tài khoản | Vận hành dịch vụ | Kết thúc tài khoản/quan hệ | Có nghĩa vụ khác? |
| Tiến độ học | Hiển thị tiến độ và hỗ trợ học tập | Kết thúc dịch vụ hoặc sự kiện nghiệp vụ | Tránh biến mọi lần xem trang thành gia hạn |
| Bài làm/điểm | Đánh giá học tập | Mốc học vụ hoặc kết thúc quan hệ | Có yêu cầu ngành/hợp đồng không? |
| Email giao dịch | Gửi thông báo/chẩn đoán | Khi gửi hoặc kết thúc vụ việc | Phân biệt payload với log lỗi |
| Ticket hỗ trợ | Giải quyết và đối soát khiếu nại | Đóng ticket/hoàn tất nghĩa vụ | File đính kèm và AI summary |
| Security logs | Phát hiện/điều tra an ninh | Thời điểm event hoặc đóng incident | Hạn chế raw PII |
| Analytics tùy chọn | Đo trải nghiệm | Thu event/hết mục đích/rút lựa chọn theo điều kiện | Khác marketing |
| Billing/invoice | Thanh toán và nghĩa vụ liên quan | Sự kiện giao dịch/kỳ kế toán | Không dùng lịch xóa UI tùy tiện |
| Dữ liệu marketing | Liên hệ mục đích tiếp thị | Sự kiện/lựa chọn thích hợp | Consent và suppression list |
| Backup | Khôi phục dịch vụ | Snapshot time/rotation policy | Restore và quyền xóa |
| AI feature vectors | Dự đoán/hỗ trợ học | Mục đích dữ liệu nguồn hoặc model lifecycle | Có thể liên kết cá nhân |

Đây là **bảng gợi ý phân tích**, không ấn định kỳ lưu chính xác. Với mỗi loại, phải xác định luật/hợp đồng và nhu cầu thực tế.

### 5.1. Cùng một bảng chứa nhiều mục đích

Bảng `users` có email cho đăng nhập, thông báo giao dịch và marketing. Khi người dùng rút lựa chọn marketing, **không tự suy phải xóa email phục vụ đăng nhập**; nhưng cũng không được để bản email ở marketing export vì tài khoản vẫn hoạt động.

Hãy quản lý **phạm vi xử lý theo mục đích**, có thể gồm bảng riêng, flags, views, access policy và dòng dữ liệu downstream.

## 6. Một sơ đồ vòng đời phát hiện dữ liệu quá hạn

```mermaid
flowchart TD
    A["Đăng ký dataset và owner"] --> B["Định nghĩa mục đích, luật và policy"]
    B --> C["Xác định clock trigger và expiry"]
    C --> D["Quét dữ liệu và bản sao theo lịch/sự kiện"]
    D --> E{"Đủ metadata, rule và quyền?"}
    E -- "Không" --> F["Finding: metadata/policy không rõ; escalation"]
    E -- "Có" --> G{"Đến mốc/đã hết điều kiện?"}
    G -- "Chưa" --> H["Giữ trong phạm vi, hẹn review"]
    G -- "Có" --> I{"Có legal hold/ngoại lệ áp dụng?"}
    I -- "Chưa xác định" --> F
    I -- "Có, được xác minh" --> J["Giữ hạn chế, ghi lý do, lần rà lại"]
    I -- "Không" --> K["Tạo disposal plan và dry-run"]
    K --> L["Kiểm tra scope/duyệt theo mức rủi ro"]
    L --> M["Thực thi xóa/ẩn danh/archive hợp lệ"]
    M --> N["Kiểm chứng origin + downstream + audit"]
    N --> O{"Đủ bằng chứng?"}
    O -- "Có" --> P["Đóng finding; lưu bằng chứng tối thiểu"]
    O -- "Không" --> Q["Finding vẫn mở, retry/escalation"]
    Q --> N
    F --> D
    J --> D
```

Sơ đồ là **quy trình khái niệm**. Không cho phép chương trình tự xóa nếu điều kiện bất định; nhưng cũng không biến trạng thái “chưa rõ” thành **lý do giữ vô hạn**. Cần có owner, hạn đánh giá và biện pháp giảm rủi ro tạm thời.

## 7. Những lớp dữ liệu phải được kiểm kê

Đừng chỉ quét bảng chính trong ứng dụng. Một record có thể tạo nhiều bản sao:

1. **OLTP database:** bảng chính, bảng lịch sử, soft-delete rows, audit fields.
2. **Object storage:** PDF, video, attachment, avatar, exports, các object versions.
3. **Cache:** Redis, CDN edge, browser/service worker, materialized caches.
4. **Queues:** message broker, retry, dead-letter queue (DLQ), event replay logs.
5. **Application/access logs:** request metadata, exception stack, payload debug.
6. **Data lake/warehouse:** ETL snapshots, partitions, staging, temporary tables.
7. **BI/notebooks:** dashboard extracts, CSV, query results, local notebooks.
8. **Search/vector indexes:** search documents, embeddings, similarity stores.
9. **AI systems:** prompts, completions, summaries, feature stores, feedback, training artifacts.
10. **Backup/replicas/snapshots:** database backups, object versions, DR replicas.
11. **Third-party processors:** CRM, email, SaaS support, payment, analytics, cloud.
12. **Client devices:** offline cache, downloaded files, push notifications.
13. **Support/admin workflows:** screenshots, session recordings, exported diagnostics.
14. **Data derived from source:** scores, inferred categories, aggregated views still linkable.
15. **Legacy systems:** hệ thống cũ chưa tắt hoặc bản migration.

### 7.1. Data lineage là điều kiện của kiểm tra hoàn chỉnh

```mermaid
flowchart LR
    U["Học viên"] --> APP["Ứng dụng"]
    APP --> DB["Hồ sơ / tiến độ"]
    APP --> TICKET["Ticket hỗ trợ"]
    DB --> CACHE["Cache"]
    DB --> WH["Warehouse / BI"]
    DB --> OBJ["File / export"]
    DB --> BK["Backups"]
    DB --> AI["Feature/embedding/AI output"]
    TICKET --> SAAS["SaaS / subprocessor"]
    APP --> LOG["Logs / telemetry"]
    P["Retention policies + lineage"] -.-> DB
    P -.-> WH
    P -.-> OBJ
    P -.-> AI
    P -.-> SAAS
    P -.-> LOG
```

Khi kiểm tra quá hạn của bản ghi gốc, phải biết các bản sao **giữ vì mục đích riêng hay chỉ lặp lại mục đích cũ**, ai là owner, và phải xóa/hạn chế ở đâu theo quy tắc áp dụng.

### 7.2. “Chưa tìm thấy” không có nghĩa “không tồn tại”

Nếu chưa tích hợp quét SaaS hoặc notebook, không được báo **100% dữ liệu được kiểm tra** chỉ dựa vào phần database nhìn thấy. Hãy báo coverage có kiểm chứng và khoảng trống.

## 8. Metadata tối thiểu cho một record có thể kiểm tra

Một bản ghi phục vụ retention automation có thể cần:

| Field | Ý nghĩa |
| --- | --- |
| `record_ref` | Định danh tham chiếu có thể truy vết |
| `subject_ref` / `tenant_ref` | Liên hệ chủ thể và phạm vi khi cần |
| `data_category` | Loại dữ liệu |
| `purpose_refs` | Các mục đích được đánh giá |
| `policy_id` / `policy_version` | Quy tắc áp dụng |
| `clock_event_type` | Sự kiện bắt đầu tính hạn |
| `clock_event_at` | Thời điểm sự kiện đáng tin |
| `expires_at` | Mốc tính từ policy đã đánh giá |
| `processing_state` | Active/restricted/pending_disposal/deleted... |
| `legal_hold_refs` | Hold/ngoại lệ có thẩm quyền |
| `lineage_refs` | Bản sao và bên nhận liên quan |
| `owner_ref` | Người/đơn vị quản lý dữ liệu |
| `last_reviewed_at` | Mốc đã đánh giá |
| `disposition_ref` | Quyết định xử lý và bằng chứng |

**Đây không phải danh sách bắt buộc của mọi luật**, chỉ là hướng dẫn kiến trúc. Nếu lưu thêm định danh nhằm phục vụ kiểm tra, vẫn phải **giới hạn truy cập, mục đích và thời hạn**.

### 8.1. Metadata sai tạo ra quyết định sai

Một `expires_at` đã được lưu không tự đúng. Cần biết nó được tính từ clock nào, policy nào, mục đích nào và có cần cập nhật khi sự kiện nghiệp vụ thay đổi không.

### 8.2. Không cần lưu toàn bộ hồ sơ để kiểm tra retention

Worker quét thường chỉ cần **record ID, policy ref, status và date fields**, không cần đọc tên, số giấy tờ, bài làm hoặc nội dung chat.

## 9. Chính sách lưu giữ phải có version và nguồn thẩm quyền

Một bảng cấu hình hữu ích có thể gồm:
- `policy_id` và `version`.
- `effective_from`, `effective_to` khi áp dụng.
- Phạm vi dataset, mục đích, category, tenant/jurisdiction.
- Clock trigger, điều kiện và cách tính.
- Disposal action và xử lý ngoại lệ.
- Owner, người có thẩm quyền phê duyệt.
- Review cadence và trigger đánh giá lại.
- Liên kết nghĩa vụ pháp luật/hợp đồng đã được thẩm định.
- Migration plan khi policy thay đổi.
- Bằng chứng implementation/test.

### 9.1. Khi policy mới ngắn hơn policy cũ

Không nên tự tính lại rồi **xóa hàng triệu bản ghi ngay** nếu chưa xem:
1. Policy có hiệu lực cho dữ liệu cũ không?
2. Có nghĩa vụ giữ hoặc legal hold?
3. Mục đích và data categories đã được phân loại đúng?
4. Downstream có đồng bộ?
5. Cần thông tin/thủ tục pháp lý nào?
6. Có dry-run, rollback ở mức quy trình và owner phê duyệt không?

Giữ dữ liệu theo policy cũ vô thời hạn cũng không phải giải pháp mặc định. Cần **kế hoạch chuyển tiếp có kiểm soát**.

### 9.2. Khi policy mới dài hơn

Phải có **lý do và điều kiện cho việc lưu lâu hơn**. Không dùng việc sửa file cấu hình để tự hợp thức hóa sử dụng dữ liệu đã hết mục đích hoặc được thu theo thông tin cũ.

## 10. Tính ngày hết hạn: đừng chỉ cộng số ngày tùy ý

### 10.1. Tình huống dễ sai

- “Một năm sau khi tạo” có nghĩa **12 tháng theo lịch** hay **365 ngày**?
- Ngày cuối tháng cộng một tháng sẽ ra ngày nào?
- Mốc tính từ ngày hoàn thành hay ngày cấp chứng chỉ?
- Timestamp nguồn đang ở UTC hay giờ địa phương?
- Sự kiện muộn đến sau xử lý batch có thay clock không?
- Khi record được sửa, có được reset đồng hồ?
- Chuyển timezone tạo chênh ngày và thời điểm nào?
- Một số ngày nghỉ/cuối tuần có ảnh hưởng thời hạn luật không?
- Có nhiều policy theo jurisdiction và loại hoạt động không?
- Một hold được giải tỏa thì clock có cần tính lại không?

### 10.2. Định nghĩa đủ rõ

Ví dụ một rule nội bộ minh họa:

> “Lưu metadata lỗi giao thư trong 30 ngày **kể từ thời điểm phát sinh sự kiện gửi**, quy đổi về UTC. Sau hạn và không có hold hợp lệ, tạo ứng viên xóa. Không tính lại hạn chỉ vì cập nhật trạng thái retry. Lịch chạy và ngưỡng xử lý theo SLA vận hành.”

Số **30 ngày chỉ dùng làm ví dụ**, không phải yêu cầu chung. Cần xác định tiêu chí nghiệp vụ và luật thật trước khi dùng.

### 10.3. Thời gian phải có nguồn đáng tin

Trong worker server-side, dùng đồng hồ UTC được quản lý, tránh tin `expires_at` do client tự khai. Nếu database và worker có độ lệch, cần xác định **nguồn thời gian chuẩn** và cách đối soát.

## 11. Mỗi mục đích có thể có một hạn khác nhau

Một email xuất hiện ở:
- Bảng tài khoản để đăng nhập.
- Hệ thống thông báo giao dịch.
- Danh sách marketing tùy chọn.
- Ticket hỗ trợ.
- Bản ghi an ninh về đăng nhập.
- Báo cáo phân tích đã liên kết định danh.

**Không nên gộp retention theo tên trường “email”.** Hãy xem **mỗi bản sao, hoạt động, mục đích và nghĩa vụ**.

### 11.1. Mục đích ngừng trước khi đến hạn định sẵn

Ví dụ công ty ngừng một tính năng analytics, nhưng policy vẫn nói “giữ event 12 tháng”. Việc ngừng mục đích có thể làm dữ liệu **không còn cần thiết sớm hơn mốc định sẵn**, trừ khi có điều kiện lưu khác. Cần đánh giá sự kiện kết thúc mục đích và xử lý phù hợp.

### 11.2. Mục đích khác không cho tự dùng lại

Nếu dữ liệu cần lưu để xử lý tranh chấp, điều đó **không tự cho phép dùng dữ liệu đó để marketing hoặc huấn luyện AI**. Phải tách khả năng truy cập và hạn chế xử lý.

### 11.3. Không giữ cả bảng chỉ vì một trường cần lưu

Nếu cần giữ mã giao dịch để đáp ứng nghĩa vụ độc lập, hãy cân nhắc **tách bản ghi, giảm trường, tokenization hoặc mô hình retention theo purpose**, thay vì giữ toàn bộ hồ sơ nhận diện/ghi chú cá nhân.

## 12. Phân biệt legal hold, operational hold và policy exception

### 12.1. Legal hold

Một yêu cầu bảo toàn dữ liệu do tranh chấp, thủ tục hay nghĩa vụ khác có thẩm quyền. Không được tự tuyên bố mọi ticket “có thể kiện tụng” là legal hold vô thời hạn.

### 12.2. Operational hold

Có thể cần tạm giữ để xử lý **sự cố, khôi phục, đối soát dữ liệu hoặc điều tra được cho phép**, với owner và giới hạn. Loại hold này không tự đồng nghĩa có căn cứ pháp lý giữ mọi dữ liệu ngoài mục đích.

### 12.3. Exception được phê duyệt

Ví dụ dịch vụ cần thêm thời gian di chuyển một lượng lớn bản ghi sang cơ chế xóa mới. Đây là **khoảng trống cần khắc phục và quản trị**, không phải gia hạn vô hạn một quy tắc lưu đã hết.

### 12.4. Metadata hold quan trọng

| Thuộc tính | Ví dụ ý nghĩa |
| --- | --- |
| `hold_ref` | Định danh ngoại lệ |
| `hold_type` | Legal/operational/exception |
| `case_ref` | Vụ việc và phạm vi |
| `authorized_by` | Người có thẩm quyền xác nhận |
| `purpose_and_basis_ref` | Lý do/điều kiện đã được đánh giá |
| `affected_records_ref` | Tập bản ghi liên quan |
| `started_at` | Thời điểm có hiệu lực |
| `review_due_at` | Lịch rà lại |
| `release_condition` | Điều kiện giải tỏa |
| `allowed_operations` | Chỉ xử lý cần cho hold |
| `evidence_ref` | Bằng chứng trong hệ thống tin cậy |

### 12.5. Tránh xóa thiếu và giữ thừa

Hold cho **một giao dịch** không tự giữ toàn bộ tài khoản, mọi bài làm và toàn bộ học viên cùng lớp. Tính **phạm vi liên quan** cần được người có thẩm quyền xác nhận.

## 13. Xung đột giữa các quy tắc cần giải quyết như thế nào?

Một bản ghi có thể chịu:
- Hạn lưu nghiệp vụ.
- Nghĩa vụ giữ theo luật.
- Legal hold.
- Yêu cầu xóa của cá nhân.
- Hạn chế xử lý theo quyền chủ thể.
- Hạn lưu theo hợp đồng với vendor.
- Quy định dữ liệu trẻ em/nhạy cảm.
- Quy tắc sao lưu/khôi phục.

### 13.1. Không có phép so sánh “lấy ngày xa nhất” cho mọi trường hợp

Chọn `max(expiry_dates)` có thể kéo dài cả **những trường/mục đích không còn được phép**. Chọn `min(expiry_dates)` có thể xóa dữ liệu cần lưu cho một nghĩa vụ hợp lệ.

Cần:
1. Phân loại dữ liệu và từng hoạt động.
2. Xác minh **nghĩa vụ phải giữ** và khả năng giới hạn phạm vi.
3. Xác định mục đích nào chấm dứt và không được dùng tiếp.
4. Tách trường/bản sao hoặc **restricted archive** khi phù hợp.
5. Đưa xung đột chưa rõ cho owner/privacy/legal review.
6. Ghi quyết định và thời điểm đánh giá lại.

### 13.2. Trường hợp không chắc chắn

Không tự xóa dữ liệu có dấu hiệu nghĩa vụ lưu, nhưng cũng **không thể giữ thừa mà không có hạn review**. Có thể áp dụng biện pháp tạm thời như chặn truy cập nghiệp vụ không cần, hạn chế export, mở finding và theo dõi deadline.

## 14. Đến hạn chưa phải hành động xóa ngay

Có thể chọn một trong nhiều cách xử lý theo hoạt động:

| Hành động | Ý nghĩa | Khi cân nhắc |
| --- | --- | --- |
| **Hard delete** | Loại bản ghi ở hệ thống hoạt động theo khả năng kỹ thuật | Dữ liệu hết hạn, không còn điều kiện giữ |
| **Secure disposal** | Xóa/hủy theo quy trình, kể cả media phù hợp | Thiết bị, object hoặc bản sao cần xử lý |
| **Anonymization** | Biến đổi để không còn liên quan cá nhân theo tiêu chí thực tế và bối cảnh | Khi chỉ cần thống kê và có thể thực hiện đúng |
| **Pseudonymization** | Giảm khả năng nhận diện, vẫn có thể liên kết | Biện pháp bảo vệ, **không tự là xóa/ẩn danh hoàn chỉnh** |
| **Restricted archive** | Giữ vì nghĩa vụ đã đánh giá, giới hạn sử dụng | Nghĩa vụ lưu có hiệu lực |
| **Erase field/part** | Chỉ bỏ những trường không còn cần | Một phần record vẫn phục vụ mục đích hợp lệ |
| **Suppress processing** | Ngừng mục đích/đối tượng xử lý | Khi cần hạn chế trước khi quyết định xóa |
| **Quarantine for review** | Giới hạn thao tác khi chưa rõ điều kiện | Dữ liệu thiếu metadata/hold chưa rõ |

### 14.1. Soft delete chưa phải xóa dữ liệu

Đặt `deleted_at` chỉ ẩn bản ghi khỏi giao diện nếu database vẫn chứa PII. Cần biết:
- Dữ liệu được giữ theo mục đích nào trong giai đoạn soft delete?
- Khi nào thực sự hard delete/ẩn danh?
- Có API khác vẫn đọc được bản ghi không?
- Row còn trong backup/warehouse/index không?
- Có quy trình bảo vệ và quyền chủ thể tương ứng không?

### 14.2. Archive không phải kho giữ vô hạn

Một bảng `archive_users` vẫn xử lý dữ liệu cá nhân. Nó cần **owner, mục đích, phân quyền, hạn hoặc tiêu chí kết thúc, kiểm tra quá hạn và cơ chế xóa**.

## 15. Thiết kế kiểm tra theo vòng quét, không theo trực giác

Một chương trình kiểm tra có thể gồm bốn loại hoạt động:

1. **Scheduled scan:** quét ứng viên theo lịch.
2. **Event-driven evaluation:** đánh giá khi account đóng, ticket kết thúc, consent rút hoặc vụ việc được giải tỏa.
3. **Policy-change backfill:** tính lại eligibility khi rule hợp lệ thay đổi, có dry-run và phê duyệt.
4. **On-demand investigation:** kiểm tra theo yêu cầu quyền chủ thể, sự cố, audit hoặc phản ánh.

### 15.1. Cùng một record có thể được đánh giá nhiều lần

Worker phải **idempotent**, có khóa job/evaluation ID và trạng thái tránh chạy xóa nhiều lần gây lỗi lan truyền. Nếu một job retry, phải biết bản ghi đã xử lý đến bước nào.

### 15.2. Batch size và rate limit

Không nên chạy một câu `DELETE` khổng lồ trên production khi chưa kiểm tra:
- Số dòng dự kiến.
- Tác động khóa bảng/replica.
- Cascade và foreign keys.
- Vận hành và backup.
- Khả năng rollback/khắc phục lỗi.
- Đường xuất sang vendor.
- Giám sát SLA và retry.

Thực hiện theo lô có kiểm soát giúp phân tách **phát hiện, quyết định, thực thi và xác minh**.

## 16. Một vòng kiểm tra theo từng dataset

```mermaid
flowchart TD
    A["Scheduler / trigger"] --> B["Lấy policy version và owner"]
    B --> C["Chọn data scope và thời gian chuẩn"]
    C --> D["Quét metadata, xác định ứng viên"]
    D --> E["So sánh clock, purpose và quyền"]
    E --> F{"Metadata đủ tin cậy?"}
    F -- "Không" --> G["Mở finding; yêu cầu bổ sung/điều tra"]
    F -- "Có" --> H{"Hold/ngoại lệ hợp lệ?"}
    H -- "Có" --> I["Giữ hạn chế; hẹn review"]
    H -- "Không" --> J["Dry-run và mô phỏng tác động"]
    J --> K["Phê duyệt/automated gate theo chính sách"]
    K --> L["Thực thi đúng phạm vi"]
    L --> M["Verify origin + downstream"]
    M --> N{"Đạt?"}
    N -- "Không" --> O["Retry/escalation, không đóng finding"]
    N -- "Có" --> P["Ghi kết quả và evidence tối thiểu"]
    O --> M
```

### 16.1. Vì sao cần dry-run?

Dry-run giúp ước lượng:
- Bao nhiêu record bị ảnh hưởng.
- Nhóm dữ liệu/người dùng/tenant nào.
- Có bản ghi đang được dùng hay hold không.
- Có quan hệ cascade không.
- Những bản sao/vendor nào sẽ nhận yêu cầu xử lý.
- Việc áp dụng policy version có đúng phạm vi không.

Dry-run chỉ là **bước thẩm định**, không phải bằng chứng dữ liệu đã xóa.

## 17. Cách phân loại các kết quả của một lần quét

| Result code minh họa | Diễn giải | Cách xử lý |
| --- | --- | --- |
| `NOT_DUE` | Chưa đến hạn | Theo dõi lần kế tiếp |
| `DUE_ELIGIBLE` | Đã đến hạn, các điều kiện cho phép đã xác minh | Đưa vào disposal plan |
| `BLOCKED_BY_LEGAL_HOLD` | Có hold hợp lệ áp dụng | Giới hạn xử lý; review hold |
| `BLOCKED_BY_RETENTION_DUTY` | Có nghĩa vụ giữ riêng | Tách phạm vi dữ liệu cần giữ |
| `PURPOSE_CONFLICT` | Nhiều mục đích/điều kiện chưa thống nhất | Privacy/data owner review |
| `UNKNOWN_POLICY` | Không xác định rule đúng | Điều tra, không auto-delete |
| `MISSING_CLOCK_EVENT` | Thiếu sự kiện tính hạn đáng tin | Xác minh nguồn |
| `INVALID_TIMESTAMP` | Lỗi định dạng hoặc thời gian | Chặn auto-decision, sửa data |
| `DOWNSTREAM_PENDING` | Đã xử lý origin nhưng bản sao chưa xác minh | Giữ finding mở |
| `DISPOSITION_FAILED` | Gặp lỗi khi xóa/hủy/ẩn danh | Retry có kiểm soát, escalation |
| `VERIFIED_COMPLETED` | Đã kiểm tra phạm vi và hậu quả cần thiết | Đóng theo quy trình |

### 17.1. Không đánh đồng “bị chặn” với “không còn vấn đề”

`BLOCKED_BY_LEGAL_HOLD` có thể hợp lý, nhưng nếu hold không có owner hoặc đã quá lịch review, chính **ngoại lệ đó** cần finding riêng.

### 17.2. “Unknown policy” cần mức ưu tiên

Nếu một bucket chứa dữ liệu nhạy cảm nhưng không ai biết retention, đó không phải tập dữ liệu “không cần quét”. Nó cần **inventory, owner, hạn xử lý và biện pháp giảm quyền tạm thời**.

## 18. SQL phát hiện ứng viên: chỉ SELECT, chưa DELETE

Ví dụ minh họa theo **PostgreSQL** giả định có bảng `retained_records` chứa:
- `record_ref`, `tenant_ref`, `data_category`.
- `expires_at` dạng `timestamptz`.
- `processing_state`, `policy_version`.
- `legal_hold_active` là boolean.
- `restriction_review_pending` là boolean.

Một truy vấn ứng viên:

```sql
-- PostgreSQL minh họa: chỉ phát hiện ứng viên, không tự xóa.
-- :as_of_utc và :batch_size là parameters của ứng dụng.
SELECT
    r.record_ref,
    r.tenant_ref,
    r.data_category,
    r.policy_version,
    r.expires_at
FROM retained_records AS r
WHERE r.processing_state = 'active'
  AND r.expires_at IS NOT NULL
  AND r.expires_at <= CAST(:as_of_utc AS timestamptz)
  AND r.legal_hold_active IS FALSE
  AND r.restriction_review_pending IS FALSE
ORDER BY r.expires_at ASC, r.record_ref ASC
LIMIT :batch_size;
```

### 18.1. Truy vấn này **chưa** là cổng xóa production

Ngay cả nếu trả 1.000 bản ghi, cần:
- Xác minh `expires_at` phản ánh đúng mục đích/policy/clock.
- Xác minh trạng thái hold và luật liên quan từ nguồn có thẩm quyền.
- Xem các bản sao, quan hệ cascade và dữ liệu người khác.
- Kiểm tra policy còn hiệu lực và có áp dụng hồi tố không.
- Xác minh ràng buộc quyền của cá nhân và yêu cầu đang xử lý.
- Cố định snapshot/transaction hoặc kiểm tra lại eligibility khi thực thi.
- Ghi danh sách theo phạm vi và checksum/count phù hợp, không xuất toàn bộ PII.
- Có authorization và approval gate theo mức rủi ro.

### 18.2. NULL chưa bao giờ đồng nghĩa “không có hold”

`IS FALSE` khác với `COALESCE(legal_hold_active, FALSE)`. Trong ví dụ, trạng thái `NULL` là **không xác định** và không được đưa vào auto-delete. Phải có luồng điều tra metadata thiếu.

### 18.3. Truy vấn nên tránh trả PII thừa

Người chạy job phát hiện thường chỉ cần ID, timestamp, policy và category; **không cần `SELECT *` hoặc tên, email, bài làm, số giấy tờ**.

## 19. Truy vấn kiểm tra metadata thiếu và ngoại lệ

Cũng trên schema giả định, tìm các bản ghi cần điều tra:

```sql
-- PostgreSQL: danh sách cần rà metadata, không phải danh sách xóa.
SELECT
    r.record_ref,
    r.tenant_ref,
    r.data_category,
    CASE
      WHEN r.policy_version IS NULL THEN 'MISSING_POLICY'
      WHEN r.expires_at IS NULL THEN 'MISSING_EXPIRY'
      WHEN r.legal_hold_active IS NULL THEN 'UNKNOWN_HOLD'
      WHEN r.restriction_review_pending IS NULL THEN 'UNKNOWN_RESTRICTION'
      ELSE 'OTHER_REVIEW'
    END AS finding_reason
FROM retained_records AS r
WHERE r.processing_state = 'active'
  AND (
    r.policy_version IS NULL
    OR r.expires_at IS NULL
    OR r.legal_hold_active IS NULL
    OR r.restriction_review_pending IS NULL
  )
ORDER BY r.record_ref
LIMIT :batch_size;
```

### 19.1. Vì sao cần truy vấn riêng?

Nếu dashboard chỉ báo “hôm nay có 100 bản ghi đã đến hạn”, nó có thể che **10.000 record không có `expires_at`**, vốn không bao giờ xuất hiện trong bộ lọc quá hạn.

### 19.2. Không sửa dữ liệu thiếu bằng ngày giả

Đừng tự gán `expires_at=NOW()+100 years` để làm dashboard sạch. Một trường chưa biết phải có **quy trình làm rõ**, không phải tạo giả định giữ lâu.

### 19.3. Bảo vệ việc chạy truy vấn

Job phát hiện dùng service account read-only trên metadata, thông qua connection an toàn, có rate limit, query audit và quyền theo dataset. Tách account **quét ứng viên** khỏi account **thực thi xóa** khi có thể để giảm rủi ro.

## 20. Cấu hình YAML minh họa cho một kiểm tra retention

Một file mô tả chính sách có thể phục vụ đối chiếu giữa data owner, privacy, security và engineering:

```yaml
retention_policy:
  policy_id: EMAIL_DELIVERY_LOG_RETENTION
  policy_version: "3.0"
  owner_ref: NOTIFICATION_DATA_OWNER
  processing_activity_ref: TRANSACTIONAL_EMAIL_DIAGNOSTICS
  data_categories:
    - delivery_event_metadata
  scope:
    environments:
      - production
    subject_categories:
      - learner
    permitted_operations_during_retention:
      - troubleshoot_delivery
      - investigate_authorized_incident
  clock:
    trigger_event: email_delivery_attempt_occurred
    timestamp_field: delivery_attempt_at
    timezone: UTC
    example_duration: P30D
    warning_before: P5D
  disposition:
    preferred_action: delete_when_eligible
    dry_run_required: true
    batch_limit_example: 500
    recheck_eligibility_before_execution: true
  guards:
    require_known_policy_version: true
    require_reliable_clock_event: true
    require_hold_decision: true
    require_purpose_reconciliation: true
    require_authorized_execution: true
  downstream:
    - notification_database
    - email_vendor_delivery_logs
    - observability_pipeline
    - warehouse_delivery_events
    - backup_restore_controls
  verification:
    require_origin_evidence: true
    require_downstream_evidence_or_documented_exception: true
    incomplete_verification_state: finding_open
  release_state: draft_unapproved
```

**Đây là cấu hình minh họa, không phải YAML chạy được trong một sản phẩm cụ thể và không phải thời hạn luật định.** `P30D` biểu thị ví dụ 30 ngày theo cú pháp duration kiểu ISO 8601, nhưng phải xác minh hệ thống nhận dạng và cộng thời gian đúng. `release_state: draft_unapproved` nghĩa là chưa thể dùng để quyết định xóa dữ liệu production.

### 20.1. Đừng sao chép rule sang mọi dataset

Log email giao dịch, log an ninh, hóa đơn, tiến độ học, video cá nhân hoặc dữ liệu phục vụ quyền chủ thể có **mục đích và nghĩa vụ khác nhau**. Mỗi nhóm cần rule riêng hoặc cách kế thừa đã được đánh giá.

### 20.2. Ranh giới policy-as-code

File cấu hình giúp kiểm toán và version hóa, nhưng không tự xác nhận:
- Cơ sở lưu có hợp lệ.
- Clock event có đúng thực tế.
- Legal hold đã được nhập đủ.
- Worker xóa có quyền phù hợp.
- Những bản sao downstream đã được xử lý.
- Logs và backup có retention được thực thi.

Cần **bằng chứng từ vận hành** và đầu mối chịu trách nhiệm.

## 21. JavaScript đánh giá dữ liệu đến hạn một cách thận trọng

Một service giả định nhận metadata đã được lấy từ hệ thống đáng tin và đưa ra **quyết định sàng lọc**, chưa thực thi xóa.

```javascript
function evaluateRetention(record, policy, context) {
  const review = (reason) => ({
    state: "REVIEW_REQUIRED",
    reason,
    deleteAuthorized: false
  });

  if (!record || !policy || !context) {
    return review("MISSING_INPUT");
  }

  if (policy.releaseState !== "approved" ||
      policy.version !== record.policyVersion) {
    return review("UNVERIFIED_POLICY");
  }

  if (record.recordState !== "active" ||
      record.dataCategory !== policy.dataCategory) {
    return review("OUT_OF_POLICY_SCOPE");
  }

  if (record.holdState !== "none" &&
      record.holdState !== "active") {
    return review("HOLD_STATE_UNKNOWN");
  }

  if (record.holdState === "active") {
    if (!record.holdAuthorized || !record.holdReviewAt) {
      return review("HOLD_REQUIRES_VALIDATION");
    }
    return {
      state: "BLOCKED_BY_HOLD",
      reason: "AUTHORIZED_HOLD_ACTIVE",
      deleteAuthorized: false
    };
  }

  if (record.otherRetentionDuty === "unknown" ||
      record.otherRetentionDuty == null) {
    return review("RETENTION_DUTY_UNVERIFIED");
  }
  if (record.otherRetentionDuty === "active") {
    return {
      state: "BLOCKED_BY_DUTY",
      reason: "OTHER_RETENTION_DUTY",
      deleteAuthorized: false
    };
  }
  if (record.otherRetentionDuty !== "none") {
    return review("INVALID_DUTY_STATE");
  }

  if (record.purposeReconciled !== true ||
      record.downstreamMapped !== true ||
      record.dispositionValidated !== true) {
    return review("RECONCILIATION_INCOMPLETE");
  }

  const isUtcInstant = (value) =>
    typeof value === "string" &&
    /^\d{4}-\d{2}-\d{2}T\d{2}:\d{2}:\d{2}(?:\.\d+)?Z$/.test(value) &&
    Number.isFinite(Date.parse(value));

  if (!isUtcInstant(record.expiresAt) ||
      !isUtcInstant(context.asOfUtc)) {
    return review("INVALID_UTC_TIMESTAMP");
  }

  const expiry = Date.parse(record.expiresAt);
  const asOf = Date.parse(context.asOfUtc);

  if (expiry > asOf) {
    return {
      state: "NOT_DUE",
      reason: "BEFORE_EXPIRY",
      deleteAuthorized: false
    };
  }

  return {
    state: "DUE_ELIGIBLE_FOR_REVIEW",
    reason: "EXPIRY_REACHED_NO_KNOWN_HOLD",
    deleteAuthorized: false,
    recordRef: record.recordRef,
    policyVersion: policy.version
  };
}
```

### 21.1. Vì sao `deleteAuthorized` luôn là `false`?

Đây là **bộ máy phát hiện và sàng lọc**, không phải **điểm phê duyệt xóa**. Kể cả khi record hết hạn, cần:
- Kiểm tra scope và trạng thái ngay trước khi ghi thay đổi.
- Xem các ngoại lệ và sự kiện mới.
- Thực hiện dry-run/approval theo ngưỡng.
- Thực thi idempotent, quyền riêng và audit.
- Xác minh origin và downstream.
- Quản lý lỗi, retry và hold release.

### 21.2. Hạn chế của mã ví dụ

- Regex chỉ kiểm tra cấu trúc timestamp UTC phổ biến, không phải mọi lịch/thời gian hợp lệ.
- `Date.parse` không thay rule cộng ngày/tháng theo pháp luật hoặc lịch nghiệp vụ.
- `record.policyVersion` có thể đã lỗi thời sau thay đổi policy.
- Metadata `holdState` và `purposeReconciled` phải từ **nguồn tin cậy**, không do người dùng tự truyền.
- Một record có nhiều mục đích có thể cần **xử lý từng phần**, không chỉ một cờ boolean.
- Cần kiểm tra đồng thời, idempotency, legal hold updates và dữ liệu phụ thuộc.
- Không dùng trực tiếp để xóa production khi chưa thiết kế policy engine/authorization/transaction và kiểm thử đầy đủ.

### 21.3. Test trạng thái tri-state

- `none`: đã kiểm tra và không có hold.
- `active`: hold đang có hiệu lực.
- `unknown`: chưa biết, **không được hiểu như none**.

Sự khác biệt này phòng **xóa nhầm** khi hệ thống hold tạm không truy cập được.

## 22. Kiểm tra ngay trước khi xóa: tránh TOCTOU

**Time-of-check to time-of-use (TOCTOU)** là tình huống trạng thái thay đổi giữa lúc quét và lúc thực thi.

Ví dụ:
1. 08:00: scanner đánh dấu hồ sơ A hết hạn.
2. 08:05: nhận thông báo một legal hold hợp lệ cho hồ sơ A.
3. 08:10: deletion worker dùng danh sách cũ và xóa A.

Lỗi không nằm ở công thức tính hạn mà ở **thiếu recheck và phối hợp trạng thái**.

### 22.1. Các biện pháp có thể dùng

- Lưu `eligibility_version` hoặc `record_version` cùng quyết định.
- Recheck policy, hold và record state trước thao tác.
- Dùng transaction và conditional update/delete khi dữ liệu nằm cùng nguồn.
- Với nhiều hệ thống, thiết kế propagation/acknowledgment và giới hạn sai số được đánh giá.
- Tạm dừng job khi nguồn hold/policy không xác định.
- Ghi quyết định actor, thời điểm, policy version và idempotency key.
- Có cơ chế retry nhưng không bypass guard.

### 22.2. SQL conditional update minh họa

```sql
-- PostgreSQL: trạng thái trung gian, CHƯA xóa dữ liệu.
-- Phải có authorizer/policy engine đánh giá các điều kiện khác.
UPDATE retained_records AS r
SET processing_state = 'pending_disposal'
WHERE r.record_ref = :record_ref
  AND r.processing_state = 'active'
  AND r.expires_at <= CAST(:as_of_utc AS timestamptz)
  AND r.legal_hold_active IS FALSE
  AND r.restriction_review_pending IS FALSE
  AND r.policy_version = :expected_policy_version
RETURNING r.record_ref, r.policy_version;
```

**Giới hạn:** Conditional update này chỉ kiểm tra **những thuộc tính trong cùng bảng**. Nó không xác nhận mục đích, nghĩa vụ lưu ở hệ thống khác, downstream, quyền thực thi hoặc trạng thái legal hold đồng bộ từ nguồn bên ngoài. Cần cổng quyết định độc lập và phối hợp transaction/saga phù hợp.

## 23. Tách ba vai trò: scanner, approver và disposer

### 23.1. Scanner

Nhiệm vụ:
- Tìm metadata và eligibility.
- Chạy theo lịch/sự kiện.
- Tạo danh sách ứng viên/finding.
- Không cần đọc raw PII hoặc cấp quyền xóa.

### 23.2. Approver / policy gate

Nhiệm vụ:
- Xác nhận chính sách và phạm vi.
- Xem ngoại lệ/hold.
- Đánh giá tác động và số lượng.
- Phê duyệt hoặc từ chối theo ngưỡng/rủi ro.
- Ghi version và lý do.

Không phải tất cả các bản ghi ít rủi ro đều cần phê duyệt thủ công; có thể xây **automated gate đã được thẩm định**, nhưng phải bảo đảm kiểm soát.

### 23.3. Disposer / deletion worker

Nhiệm vụ:
- Nhận lệnh đã được xác minh.
- Dùng credential scope nhỏ.
- Recheck trạng thái phù hợp.
- Thực thi thao tác đúng loại tài nguyên.
- Ghi kết quả tối thiểu và retry có kiểm soát.
- Không tự sửa policy để làm cho lệnh được chấp nhận.

### 23.4. Verifier

Nhiệm vụ:
- Đối chiếu trạng thái origin.
- Theo dõi downstream propagation.
- Kiểm tra file/object versions và quyền truy cập còn hoạt động.
- Đánh giá kết quả vendor/backup.
- Đóng finding khi đủ bằng chứng.
- Báo lỗi còn mở, thay vì tự xác nhận.

### 23.5. Tách danh tính không nhất thiết tách người nếu cùng owner

Một người có hai service account scanner/disposer vẫn có khả năng lạm dụng nếu tự duyệt tất cả và xóa audit. Cần xem **SoD (segregation of duties)** theo rủi ro, IAM, log độc lập và kiểm tra hậu kiểm.

## 24. Quy trình xử lý dữ liệu hết hạn theo lô

```mermaid
flowchart TD
    A["Scanner tìm ứng viên"] --> B["Snapshot IDs + policy version"]
    B --> C["Dry-run: count, impact, dependencies"]
    C --> D{"Scope/guard đủ điều kiện?"}
    D -- "Không" --> E["Review queue; không tự xóa"]
    D -- "Có" --> F["Approval/automated gate"]
    F --> G["Tạo job có idempotency key"]
    G --> H["Recheck record/policy/hold"]
    H --> I{"Vẫn đủ điều kiện?"}
    I -- "Không" --> J["Skip + mở finding nếu cần"]
    I -- "Có" --> K["Xóa/hạn chế/ẩn danh đúng quyết định"]
    K --> L["Phát sự kiện downstream cần thiết"]
    L --> M["Theo dõi ACK và kiểm chứng"]
    M --> N{"Toàn phạm vi đã xong?"}
    N -- "Chưa" --> O["Retry/escalation có kiểm soát"]
    O --> M
    N -- "Có" --> P["Đóng job; audit metadata tối thiểu"]
```

### 24.1. Một job cần idempotency

Nếu worker chết sau khi xóa origin nhưng trước khi ACK, retry không nên:
- Tạo dữ liệu lại.
- Xóa sai record do ID được tái sử dụng.
- Gửi thông báo sai cho cá nhân.
- Xóa nhầm bản sao thuộc tenant khác.
- Vượt qua hold mới xuất hiện.

Có thể dùng **stable record reference + policy version + operation ID**, trạng thái và quy tắc idempotency đã thiết kế, nhưng không giữ định danh trong log quá lâu ngoài nhu cầu.

### 24.2. Giới hạn lệnh “DELETE ALL”

Một câu lệnh không có điều kiện đối với dữ liệu thật có thể gây sự cố nghiêm trọng. Quy trình nên có:
- Count và giới hạn lô.
- Sample **metadata không nhạy cảm** để rà.
- Kiểm soát target dataset/tenant.
- Alarm khi số bản ghi bất thường.
- Recheck eligibility.
- Quyền thực thi giới hạn.
- Hậu kiểm và khả năng dừng job.

## 25. Cơ sở dữ liệu quan hệ: cascade, foreign keys và soft delete

### 25.1. Quan hệ dữ liệu có thể phức tạp

Một học viên có:
- Bản ghi tài khoản.
- Progress, submissions, quiz scores.
- Đăng ký khóa học.
- Tin nhắn và ticket.
- Mã giao dịch tham chiếu.
- Event logs và audit trail.
- File và bản sao ở hệ thống phân tích.

Xóa một row `users` có thể **không xóa** bản sao; đồng thời `ON DELETE CASCADE` có thể xóa **quá nhiều** dữ liệu nếu quan hệ chưa được đánh giá.

### 25.2. Những câu hỏi trước khi xóa

1. Quan hệ có dữ liệu của **nhiều chủ thể** không?
2. Có tài liệu vẫn cần giữ theo nghĩa vụ riêng không?
3. Có dữ liệu dùng chung của nhóm/lớp?
4. Có sự kiện audit cần giữ để giải trình trong thời hạn phù hợp?
5. Có bảng history, materialized view, CDC stream không?
6. Có service khác sở hữu bản sao?
7. Có index/search cache cần cập nhật không?
8. Có thể xóa **trường nhận diện** mà giữ chỉ số nghiệp vụ thích hợp không?

### 25.3. Kỹ thuật có thể áp dụng

- Retention partitions theo tháng/kỳ khi chính sách phù hợp.
- Row-level conditional deletion.
- Tách bảng dữ liệu có hạn khác nhau.
- Referential integrity checks.
- Outbox/CDC event để xử lý downstream.
- Transactional tombstone khi cần ngăn dữ liệu quay lại.
- Đối chiếu row count theo trước/sau.

**Partition drop** có thể xóa nhanh nhưng chỉ an toàn khi **mọi record trong partition đều thuộc phạm vi đủ điều kiện**, không có hold/ngoại lệ hoặc mục đích khác. Không tự dùng vì hiệu năng.

## 26. Object storage: phiên bản, file ẩn và các bản sao

Dữ liệu quá hạn không chỉ là row. Trong object storage có thể có:
- Ảnh căn cước hoặc tài liệu xác minh.
- PDF kết quả học.
- Video/ghi âm.
- CSV xuất hỗ trợ.
- File đính kèm ticket.
- Object thumbnail và biến thể đã chuyển mã.
- Object versions hoặc delete markers.
- Multipart uploads chưa hoàn thành.
- Replication qua vùng hoặc bucket khác.

### 26.1. Xóa object key không chắc xóa mọi version

Ở object storage có versioning, thao tác delete mặc định **có thể tạo delete marker** còn các phiên bản cũ tồn tại. Phải thiết kế **version lifecycle** và quyền truy cập phiên bản theo nhu cầu/điều kiện.

### 26.2. Không dùng object key chứa PII không cần

`/students/person@example.test/report.pdf` có thể đưa email vào object metadata, logs và link. Nên dùng **reference khó đoán** cùng authorization, giới hạn log và kiểm soát link.

### 26.3. Lifecycle rule có thể bị sai phạm vi

Một rule xóa tất cả file sau N ngày theo upload time có thể xóa **file có nghĩa vụ giữ tính từ sự kiện khác**, hoặc giữ file thừa nếu một object được copy/rename làm mới timestamp. Cần xác định clock và category trong metadata đáng tin.

### 26.4. Kiểm chứng

- Object không còn được truy cập ngoài phạm vi.
- Xử lý đúng versions và replicas theo kế hoạch.
- CDN cache/signed URL bị chặn hoặc purge phù hợp.
- Thumbnail/converted outputs được xử lý.
- Log/export có retention riêng.
- Có bằng chứng lệnh và kết quả, không ghi raw file trong audit.

## 27. Cache và CDN: TTL không thay kiểm tra quá hạn

Một record đã quá hạn ở origin có thể vẫn còn:
- Redis/app cache.
- CDN edge hoặc tiered cache.
- Browser cache.
- Service worker/offline cache.
- Proxy cache.
- Materialized response.

### 27.1. Khi xóa origin

Cần xét:
1. Cập nhật authorization/purpose ở origin.
2. Invalidate cache keys và variants liên quan.
3. Ngăn cache miss tạo lại bản cũ.
4. Kiểm tra TTL, stale-while-revalidate và fallback khi origin lỗi.
5. Xử lý signed URLs và public share links.
6. Kiểm tra token/cookie liên quan.
7. Rà access logs và bản tải về theo phạm vi quyền.

### 27.2. Purge ACK không phải “đã xóa mọi thứ”

Một phản hồi purge thành công thường chứng minh **hệ thống nhận/thực hiện một loại yêu cầu** ở phạm vi cụ thể, không tự chứng minh mọi edge, log, browser, export hoặc backup đã hết dữ liệu. Phải có bước verification phù hợp.

### 27.3. Cache không được thành nơi giữ dữ liệu không owner

Nếu chưa có owner, purpose và retention cho cache cá nhân, đó là một **lỗ hổng quản trị dữ liệu**, không thể chỉ dựa vào cấu hình `TTL=3600` để bỏ qua.

## 28. Log, telemetry và security evidence

### 28.1. Các log dễ bị quên

- Application/debug logs.
- Reverse proxy/CDN/WAF logs.
- Database query/error logs.
- Access audit, IAM/PAM session metadata.
- API gateway logs.
- Tracing/observability.
- SIEM/security events.
- Payment/vendor delivery logs.
- Support session recordings.
- Crash dumps, error reporting SDK.

Log có thể chứa IP, token, URL, user ID, nội dung form, request body hoặc thông tin nhân viên.

### 28.2. Log có mục đích và retention riêng

Một log an ninh có thể cần lưu để phát hiện/điều tra trong phạm vi hợp lệ, nhưng không thể vì mục đích an ninh mà **giữ raw credentials, mọi request body hoặc mọi event vô hạn**.

Cần:
- Allowlist field.
- Redaction trước khi ingest.
- Phân tầng quyền và retention.
- Hạn chế export ra vendor.
- Rà log archiving, cold storage và DLQ.
- Kiểm chứng lifecycle của index/partition.
- Đánh giá nhu cầu giữ bằng chứng incident khi có hold.

### 28.3. Không tự xóa audit evidence cần thiết

Nếu đang có vụ điều tra hoặc nghĩa vụ lưu có thẩm quyền, cần cách **giữ đúng scope và hạn chế truy cập**. Ngược lại không giữ toàn bộ log thường lệ vô thời hạn chỉ vì “có thể một ngày dùng để điều tra”.

### 28.4. Audit trail của việc xóa cũng có retention

Kết quả disposal cần bằng chứng nhưng audit có thể chứa `record_ref` liên kết cá nhân. Hãy giữ **metadata tối thiểu và thời hạn được phê duyệt**, tránh tạo kho PII mới vô thời hạn chỉ để chứng minh PII cũ đã xóa.

## 29. Message queue, retries và dead-letter queue

Một luồng sự kiện gửi email hoặc phân tích có thể tạo:
- Producer event.
- Broker message.
- Consumer retry.
- Dead-letter queue.
- Replayable topic.
- Temporary storage của vendor.
- Data warehouse được consumer cập nhật.

### 29.1. Dữ liệu hết hạn trước khi job được gửi

Giả sử sự kiện analytics tùy chọn được queue khi mục đích còn đủ điều kiện, nhưng người dùng rút lựa chọn trước lúc consumer chạy. Cần **kiểm tra trạng thái hiện hành khi thực thi** theo thiết kế và luật áp dụng; không mặc định “đã ở queue thì cứ gửi”.

### 29.2. DLQ có thể sống lâu hơn dữ liệu gốc

Một message bị lỗi có thể nằm trong DLQ nhiều tháng. Nếu payload chứa PII, cần:
- Owner/retention rõ.
- Giới hạn quyền đọc/replay.
- Chống đưa dữ liệu đã xóa trở lại khi replay.
- Xóa/hạn chế theo điều kiện.
- Kiểm tra bản sao trong monitoring hoặc vendor.

### 29.3. Ưu tiên event không chứa nội dung nhạy cảm thừa

Nếu consumer có thể lấy dữ liệu còn hợp lệ theo reference, cân nhắc giảm payload nhạy cảm trong queue. Nhưng reference vẫn có thể là dữ liệu liên quan cá nhân và cần bảo vệ.

### 29.4. Idempotent replay không đồng nghĩa được phép replay

Một event tái phát không gây lỗi kỹ thuật vẫn có thể **không còn điều kiện xử lý**. Cần xét purpose/rights/retention state trước khi replay.

## 30. Warehouse, lake, BI và dữ liệu phân tích

### 30.1. Những bản sao thường bị giữ thừa

- Partition đã ingest từ năm trước.
- Raw/staging tables.
- Transformation intermediate.
- Materialized views.
- Dashboard extracts.
- Downloaded CSV.
- Notebook result sets.
- Data science feature store.
- Search index/vector embedding.
- Snapshot từ batch/model training.

### 30.2. Không đồng nhất xóa nguồn với xóa phân tích

CDC/ETL có thể truyền một **delete event** từ OLTP, nhưng:
- Consumer không xử lý delete.
- Warehouse là append-only.
- Bảng staging không được dọn.
- Data mart giữ ID bền vững.
- File export đã tải không có owner.
- Notebook cache có bản sao.
- BI dashboard cache không được invalidate.

### 30.3. Đặt retention ở từng tầng

| Tầng | Mục đích | Kiểm soát |
| --- | --- | --- |
| Raw ingestion | Nạp/đối soát | Hạn ngắn theo nhu cầu, scope chặt |
| Curated tables | Phân tích được phê duyệt | Field minimization, policy và lineage |
| Aggregated output | Báo cáo | Đánh giá khả năng nhận diện lại, không mặc định anonymous |
| Feature store | Phục vụ mô hình | Source lineage, expiry, purpose, recomputation |
| Exports/notebooks | Làm việc tạm | Owner, hạn, kiểm kê và dọn bản sao |
| Backups | Khôi phục | Rotation và restore safeguards |

### 30.4. Dữ liệu tổng hợp chưa chắc vô danh

Một bảng chỉ có 1–2 học viên hoặc kết hợp đặc trưng hiếm có thể **tiết lộ thông tin cá nhân**. Kiểm tra quá hạn cần biết output có còn liên quan người và liệu các biện pháp giảm dữ liệu có thực sự đủ.

## 31. AI và dữ liệu phát sinh: hết hạn dữ liệu gốc chưa chắc hết tất cả dấu vết

Một workflow AI có thể tạo:
- Prompt/input chứa PII.
- Response và summary.
- Embeddings/vector index.
- Feature vectors.
- Label/score về cá nhân.
- Human feedback.
- Fine-tuning dataset.
- Training logs và checkpoints.
- Model artifact có nguy cơ chứa thông tin liên quan cá nhân.
- AI vendor logs/backups.

### 31.1. Hãy phân biệt dữ liệu dẫn xuất gắn cá nhân với mô hình chung

Một `risk_of_dropout_score` gắn `learner_ref` rõ ràng thuộc loại dữ liệu có thể liên quan cá nhân. Một mô hình thống kê tổng quát **không tự động phải xóa toàn bộ** khi một record nguồn hết hạn; tuy nhiên cần đánh giá liệu model/artifact có khả năng tiết lộ, ghi nhớ hoặc chứa dữ liệu cá nhân hay không, các quyền/điều kiện áp dụng và khả năng xử lý kỹ thuật.

### 31.2. Không hứa “untrain” như thao tác một nút

Xóa một embedding hoặc bản ghi training không tự chứng minh mô hình đã không còn khả năng chứa thông tin đó. Cần đánh giá **data provenance, model lifecycle, nghĩa vụ/quyền cụ thể và biện pháp khả thi**; trong một số trường hợp có thể cần retrain hoặc giải pháp khác, nhưng không có quy tắc kỹ thuật duy nhất.

### 31.3. Khi đưa dữ liệu hết hạn vào training job

Trước khi chạy training:
- Kiểm tra data eligibility theo mục đích tại thời điểm sử dụng.
- Lọc records/fields hết hạn hoặc bị hạn chế.
- Xác định quyền của bên nhận/model vendor.
- Không biến retention của training cache thành vô hạn.
- Ghi dataset version và bằng chứng chọn dữ liệu.
- Kiểm soát export và access của notebook.
- Có cơ chế xử lý nếu phát hiện dữ liệu không phù hợp sau training.

### 31.4. Dữ liệu của trẻ em và inference nhạy cảm

Một mô hình suy đoán hoàn cảnh gia đình, sức khỏe hoặc khả năng học có thể tạo dữ liệu nhạy cảm về học viên dù input là metadata tương đối đơn giản. Cần **quản trị mục đích và thời hạn riêng cho output**, không chỉ input.

## 32. Bản sao ở nhà cung cấp và bên xử lý tiếp

Tổ chức có thể gửi dữ liệu cho:
- CRM/helpdesk SaaS.
- Dịch vụ gửi email/SMS.
- Cloud hosting/logging.
- Analytics SDK.
- Nhà cung cấp thanh toán.
- AI API/fine-tuning.
- Đối tác hỗ trợ nghiệp vụ.
- Subprocessor của những nhà cung cấp này.

### 32.1. Mỗi luồng cần biết ai chịu trách nhiệm

Một vendor registry nên có:
- Pháp nhân/vendor ID và activity.
- Controller/processor/recipient role assessment.
- Data categories/subject categories.
- Mục đích, chỉ dẫn và hợp đồng.
- Nơi xử lý/truy cập từ xa.
- Retention và deletion method.
- Subprocessors.
- Kênh quyền chủ thể và incident.
- Bằng chứng khi xóa/trả hoặc hết hợp đồng.
- Đầu mối chịu trách nhiệm và review triggers.

### 32.2. Khả năng xóa downstream phải được đánh giá trước khi gửi

Không nên đưa dữ liệu nhạy cảm sang vendor rồi mới phát hiện **không có cách tìm/xóa/xác minh trong phạm vi nghĩa vụ**. Procurement, product, legal và security cần xem retention ngay khi chọn dịch vụ.

### 32.3. DPA không thay retention thực tế

Một hợp đồng ghi “xóa khi yêu cầu” cần đi cùng cơ chế thực hiện và bằng chứng. Đừng coi **vendor response “accepted”** là xác nhận hoàn tất ở mọi lớp.

### 32.4. Vendor không còn sử dụng vẫn có thể giữ dữ liệu

Tắt API key/đổi provider không tự xóa data, backups hoặc log ở provider cũ. Quy trình **exit** cần có scope, hạn, người chịu trách nhiệm, bằng chứng và trạng thái còn mở.

## 33. Backup, snapshot và khôi phục

### 33.1. Backup là lớp có đặc tính khác production

Backup được thiết kế để **khôi phục trạng thái trong quá khứ**. Không phải mọi kiến trúc có thể xóa một record ngay lập tức khỏi toàn bộ snapshot mà vẫn giữ toàn vẹn phục hồi. Phải đánh giá:
- Chu kỳ rotation và tiêu chí giữ.
- Mã hóa/khóa và quyền truy cập.
- Địa điểm/nhà cung cấp backup.
- Khả năng search/extract dữ liệu cá nhân.
- Snapshot bất biến, versioning hoặc WORM/immutability khi có.
- Chính sách xóa/hạn chế theo luật áp dụng.
- Quy trình restore rồi **reapply changes** đã xảy ra sau snapshot.

### 33.2. Một mô hình phòng “hồi sinh dữ liệu”

```mermaid
flowchart TD
    A["Backup snapshot ở thời điểm T0"] --> R["Restore sang môi trường kiểm soát"]
    B["Sau T0: deletion/restriction events"] --> L["Event ledger / reconciled state"]
    R --> C["Cô lập dữ liệu phục hồi"]
    L --> D["Reapply deletion/rights/policy changes"]
    C --> D
    D --> E["Kiểm chứng không hồi sinh dữ liệu/role đã thu hồi"]
    E --> F{"Pass?"}
    F -- "Có" --> G["Chỉ lúc này mở lại phục vụ"]
    F -- "Không" --> H["Giữ cô lập, xử lý blocker"]
```

### 33.3. Không xóa event ledger theo cách làm mất khả năng bảo vệ quyền

Nếu cần giữ một sổ thay đổi tối thiểu để **ngăn dữ liệu bị phục hồi sai**, cần xác định mục đích, scope, hạn và bảo vệ riêng. Không tự giữ toàn bộ dữ liệu cá nhân trong “ledger” để giải quyết vấn đề.

### 33.4. Kiểm tra quá hạn cho backup không giống quét row trong snapshot

Có thể đánh giá theo **backup set, thời điểm, rotation và restore safeguards**; tuy nhiên phải biết khả năng đáp ứng quyền và nghĩa vụ cụ thể. Không tuyên bố “đã xóa tất cả backup” chỉ vì production record không còn.

## 34. Dữ liệu trẻ em, nhóm dễ bị tổn thương và rủi ro cao

### 34.1. Những dữ liệu cần ưu tiên kiểm tra

- Hồ sơ học tập, kết quả đánh giá chi tiết.
- Ghi chú tư vấn tâm lý/sức khỏe.
- Tài liệu phụ huynh cung cấp.
- Biometric/identity verification khi có.
- Event tracking/profiling.
- AI inference về khả năng, nhu cầu hoặc hành vi.
- Thông tin người bảo hộ/người thân.
- File upload và ticket có nội dung tự do.

### 34.2. “Giữ phòng khi cần sau này” là một tín hiệu rủi ro

Nếu không chứng minh được nhu cầu và điều kiện, thu dữ liệu nhạy cảm để “dự phòng nghiên cứu/AI sau này” hoặc giữ vô hạn **không phải chương trình retention tốt**.

### 34.3. Trẻ em có nhiều mốc và quyền khác nhau

Khi trẻ lớn lên, quan hệ giáo dục, quyền của cá nhân và vai trò người đại diện có thể thay đổi theo pháp luật cụ thể. Không mặc định một công thức `age_at_collection + 18` là expiry chung. Cần đánh giá clock, loại dữ liệu, mục đích và điều kiện quyền.

### 34.4. Đừng để scanner lộ thêm dữ liệu nhạy cảm

Một worker chỉ cần metadata không nên export toàn bộ hồ sơ trẻ em vào file CSV để “kiểm tra retention” rồi để file nằm trên laptop. Thiết kế checker theo **least privilege** và dùng mã tham chiếu phù hợp.

## 35. Quyền của chủ thể dữ liệu khác lịch retention thường lệ

Một cá nhân có thể yêu cầu xóa, sửa, hạn chế, phản đối hoặc rút sự đồng ý trong phạm vi luật áp dụng. Lịch retention là **một đường xử lý theo chính sách**, nhưng yêu cầu quyền có thể là **trigger riêng**.

### 35.1. Không bắt người dùng chờ đến lần chạy batch sau nếu luật yêu cầu xử lý khác

Thời hạn và cách thực hiện quyền phụ thuộc chế độ áp dụng. Không lấy “job retention chạy mỗi quý” làm lý do mặc định kéo dài giải quyết yêu cầu hợp lệ.

### 35.2. Không hứa xóa khi đang có nghĩa vụ giữ được thẩm định

Một số trường hợp cần giữ phần dữ liệu theo nghĩa vụ, nhưng có thể phải **hạn chế sử dụng cho mục đích khác**, tách dữ liệu hoặc giải thích phạm vi theo luật.

### 35.3. Xóa theo yêu cầu và xóa vì quá hạn cần thống nhất

Nếu request xóa được chấp thuận, cần tạo event hoặc lệnh giúp các hệ thống downstream hiểu:
- `subject_ref` và data scope.
- Mục đích bị ảnh hưởng.
- Loại thao tác.
- Thời điểm/phiên bản.
- Quyền và yêu cầu giữ hợp lệ còn lại.
- Nơi phải thực thi/kiểm chứng.
- Bằng chứng và phản hồi.

Không dùng một biến `user_deleted=true` để tự chứng minh mọi bản sao và mục đích đã xử lý.

### 35.4. Quyền phản đối/hạn chế có thể đến trước hạn xóa

Một hệ thống có thể còn nghĩa vụ lưu tối thiểu nhưng **không còn được phép dùng cho profiling/marketing** trong bối cảnh cụ thể. Khi kiểm tra dữ liệu quá hạn, cần phân biệt **data existence** với **processing permission**.

## 36. Bằng chứng kiểm chứng: xóa xong hay chỉ đã gửi lệnh?

### 36.1. Chuỗi trạng thái có thể dùng

```mermaid
flowchart LR
    A["ELIGIBLE_REVIEWED"] --> B["DISPOSAL_APPROVED"]
    B --> C["JOB_QUEUED"]
    C --> D["ORIGIN_APPLIED"]
    D --> E["DOWNSTREAM_PENDING"]
    E --> F["DOWNSTREAM_APPLIED"]
    F --> G["VERIFIED_COMPLETE"]
    E --> H["FAILED_OR_EXCEPTION"]
    H --> I["RETRY / OWNER ESCALATION"]
    I --> E
```

### 36.2. Thế nào là bằng chứng đủ?

Tùy dataset/hệ thống:
- Before/after counts đối với scope xác định.
- Transaction/operation ID.
- Policy and data category version.
- Object delete/version status.
- Kết quả negative test truy cập lại bằng reference giả.
- Vendor ACK và bằng chứng cụ thể theo hợp đồng.
- Queue/warehouse/search index reconciliation.
- Backup lifecycle/restore safeguards.
- Exception list còn mở và người chịu trách nhiệm.
- Chỉ số retry và thời gian khắc phục.

### 36.3. Không lưu toàn bộ PII để làm bằng chứng xóa PII

Audit có thể chỉ chứa **record reference được bảo vệ, category, action, policy, thời điểm, status và evidence ref**. Nếu cần thêm thông tin, phải có mục đích và kiểm soát riêng.

### 36.4. Không đánh dấu `VERIFIED_COMPLETE` nếu còn downstream chưa xử lý

Nếu origin đã xóa nhưng vendor báo lỗi hoặc object versions còn tồn tại trong phạm vi phải xử lý, job cần **trạng thái partial/pending và finding mở**, không tự hoàn thành để làm đẹp báo cáo.

## 37. Mẫu JSON cho audit event của retention

```json
{
  "event_id": "RETENTION-CHECK-EXAMPLE-041",
  "evaluated_at": "2026-12-02T03:00:00Z",
  "activity_ref": "TRANSACTIONAL_EMAIL_DIAGNOSTICS",
  "dataset_ref": "NOTIFICATION_DELIVERY_EVENTS",
  "record_ref": "REC-EXAMPLE-042",
  "policy_id": "EMAIL_DELIVERY_LOG_RETENTION",
  "policy_version": "3.0",
  "clock_event_ref": "DELIVERY-ATTEMPT-EXAMPLE",
  "expiry_at": "2026-12-01T00:00:00Z",
  "hold_check": "verified_none",
  "other_duty_check": "verified_none",
  "eligibility": "DUE_ELIGIBLE_FOR_REVIEW",
  "action_decision": "PENDING_APPROVAL",
  "origin_state": "NOT_STARTED",
  "downstream_state": "NOT_STARTED",
  "verified_complete": false,
  "owner_ref": "NOTIFICATION_DATA_OWNER"
}
```

Đây là **metadata giả, không phải dữ liệu người thật**. Sự kiện `eligibility=DUE_ELIGIBLE_FOR_REVIEW` **không chứng minh đã xóa** và `hold_check=verified_none` chỉ có nghĩa nếu được lấy từ nguồn có thẩm quyền và tại thời điểm phù hợp.

### 37.1. Event không có mục đích giữ sẽ tự trở thành rủi ro

Audit event cũng có `record_ref`. Nên định rõ retention và quyền xem của audit, không giữ chúng mãi chỉ để chứng minh đã xóa dữ liệu nghiệp vụ.

## 38. Phân loại rủi ro và ưu tiên xử lý findings

Không phải mọi record quá hạn đều có cùng tác động.

| Tín hiệu rủi ro | Ý nghĩa |
| --- | --- |
| Dữ liệu trẻ em hoặc sức khỏe | Có thể gây hậu quả cao |
| Hồ sơ định danh/financial | Dễ bị lạm dụng khi lộ |
| Dữ liệu rất lớn hoặc nhiều tenant | Phạm vi sự cố tiềm năng rộng |
| Raw data ở vendor/chuyển vùng | Nhiều bên nhận và khả năng xử lý tiếp |
| Có thể public/export | Dễ sao chép không kiểm soát |
| Không có policy/owner | Khó biết phạm vi nghĩa vụ |
| Legal hold không được review | Rủi ro giữ thừa hoặc xóa sai |
| Downstream không phản hồi | Khó xác minh đã xử lý |
| Dữ liệu dùng cho AI/profiling | Dữ liệu dẫn xuất và quyền phức tạp |
| Bản sao có credential/token | Nguy cơ security bổ sung |
| Khả năng khôi phục từ backup | Rủi ro hồi sinh sau xóa |
| Kiểm tra nhiều kỳ liên tiếp thất bại | Rủi ro hệ thống/ownership |

### 38.1. Kết quả ưu tiên không thay nghĩa vụ luật

Một finding được chấm “low severity” không làm cho một nghĩa vụ pháp lý bắt buộc tự mất hiệu lực. Priority chỉ giúp sắp thứ tự công việc, còn **nghĩa vụ/điều kiện vẫn phải đáp ứng**.

### 38.2. Không tự dùng ngày tồn tại làm mức rủi ro duy nhất

Một log địa chỉ IP quá hạn hai ngày có thể khác một file hồ sơ trẻ em bị công khai một giờ. Cần xét **khả năng tiếp cận, tính nhạy cảm, quy mô, mục đích và ảnh hưởng đến cá nhân**.

## 39. Cảnh báo theo SLO và trạng thái, không chỉ số bản ghi

Một chương trình giám sát nên phân biệt:

- `overdue_detected_count`: số lượng ứng viên quá hạn.
- `overdue_unverified_count`: số lượng chưa xử lý/kiểm chứng.
- `overdue_age_distribution`: đã quá hạn bao lâu trong từng nhóm.
- `unknown_policy_count`: dữ liệu không có rule.
- `missing_clock_count`: metadata thiếu nguồn thời gian.
- `hold_review_overdue_count`: hold chưa được rà lại đúng lịch nội bộ.
- `disposition_failed_count`: job lỗi.
- `downstream_pending_count`: bản sao chưa xác nhận.
- `verified_disposal_count`: đã kiểm chứng hoàn thành.
- `coverage_ratio`: tỷ lệ dataset/luồng được kiểm tra trên tổng scope đã xác định.
- `restore_replay_defect_count`: lần restore tạo lại dữ liệu/quyền không được phép.

### 39.1. Mốc cảnh báo là quyết định nội bộ theo rủi ro

Có thể cảnh báo khi:
- Job không chạy đúng lịch.
- Số ứng viên tăng bất thường.
- Retention policy bị mất owner/version.
- Nhiều bản ghi không có `expires_at`.
- Phát hiện raw PII trong log đã quá hạn.
- Vendor xóa chậm hơn thỏa thuận hoặc nghĩa vụ áp dụng.
- Có hold review quá hạn.
- Tập dữ liệu mới chưa được đưa vào inventory.
- Backup restore làm lộ record đã xử lý.
- Một đợt policy migration tạo số lượng quá lớn.

### 39.2. Đừng tối ưu “0 expired records” bằng cách che dữ liệu

Một dashboard sạch có thể do:
- Ngừng quét.
- Đổi rule thành giữ 100 năm.
- Chuyển toàn bộ bản ghi sang trạng thái archived không kiểm tra.
- Xóa `expires_at` bị lỗi.
- Không tính DLQ/warehouse/vendor.
- Tự đóng finding khi chỉ gửi lệnh xóa.

**Chất lượng chương trình nằm ở độ bao phủ, quyết định đúng và khả năng kiểm chứng**.

## 40. Ma trận RACI cho quản lý dữ liệu quá hạn

**RACI** là công cụ phân vai nội bộ: **R – Responsible** (thực hiện), **A – Accountable** (chịu trách nhiệm cuối trong quy trình), **C – Consulted** (tham vấn), **I – Informed** (được thông tin). Nó **không chuyển nghĩa vụ pháp luật** của tổ chức/những bên có vai trò xử lý theo luật áp dụng.

| Công việc | Data/Product owner | Engineering/Data platform | Security/IAM | Privacy/Legal | Vendor manager | DPO khi có |
| --- | --- | --- | --- | --- | --- | --- |
| Định nghĩa mục đích và danh mục dữ liệu | A/R | C | C | C | I | C |
| Đề xuất clock trigger và disposal rule | A/R | R/C | C | C | I | C |
| Xác minh yêu cầu pháp luật/nghĩa vụ lưu | C | I | C | A/R | C | C/giám sát |
| Đăng ký dataset và data lineage | A/R | R | C | C | C | I |
| Triển khai scanner và bảng findings | C | A/R | R/C | C | I | I |
| Phê duyệt xóa số lượng lớn/nhạy cảm | A theo thẩm quyền | R/C | C | C | C | C |
| Quản lý legal hold/exception | C | R/C | C | A/R theo tính chất | C | C |
| Thực thi xóa/hạn chế/ẩn danh | C | A/R | C | C | R với vendor | I |
| Xác minh backup/restore safeguards | C | A/R | R | C | R/C | I |
| Xử lý quyền chủ thể downstream | A/R | R | C | R/C | R | C |
| Điều tra retention failure/sự cố | C | R | R | R | C | C |
| Rà lại vendor retention và exit | R/C | R | R/C | C | A/R | I |
| Báo cáo findings/KPI và cải tiến | A/R | R | C | C | C | C |

### 40.1. Người quản lý dữ liệu không nhất thiết có quyền xóa production

Data owner hiểu **mục đích và phạm vi**, nhưng technical disposer thực hiện bằng quyền được giới hạn. Khi dữ liệu nhạy cảm/quy mô lớn, **tách người phê duyệt khỏi người thực thi và người xác minh** thường giúp giảm rủi ro.

### 40.2. Legal hold không chỉ là checkbox của developer

Một yêu cầu bảo toàn phải có **thẩm quyền, phạm vi, lý do và lịch rà lại**. Engineering thực thi trạng thái theo nguồn có thẩm quyền, không tự giải thích luật để bật/tắt hold.

### 40.3. Vendor chịu trách nhiệm phần dữ liệu họ xử lý trong phạm vi thỏa thuận/pháp luật

Không thể coi việc gửi API deletion tới SaaS là kết quả cuối nếu chưa đối soát **scope, subprocessor, status và bằng chứng cần thiết**. Vai trò pháp lý và trách nhiệm cụ thể theo hoạt động.

## 41. Ma trận kiểm thử dữ liệu quá hạn

| Tình huống | Cách kiểm thử bằng dữ liệu giả | Kết quả mong đợi |
| --- | --- | --- |
| Bản ghi chưa đến hạn | `expires_at` sau `as_of` | `NOT_DUE`, không xóa |
| Bản ghi đúng hạn và không hold | Metadata/policy hợp lệ | Ứng viên review, không tự vượt approval |
| Hold đang có hiệu lực | `holdState=active` với bằng chứng | Không xóa; review hold |
| Trạng thái hold không rõ | `holdState=unknown` hoặc thiếu | Finding, không mặc định false |
| Thiếu `expires_at` | Metadata không đầy đủ | `MISSING_CLOCK_EVENT`/finding |
| Sai định dạng ngày | Timestamp rỗng/không hợp lệ | Không auto-delete |
| Clock bị reset vì update kỹ thuật | Chạy nightly metadata update | Retention không kéo dài sai |
| Nhiều mục đích | Marketing hết, tài khoản còn hợp lệ | Chỉ hạn chế/xóa phạm vi marketing |
| Chính sách phiên bản cũ | Record version không khớp | Review/migration theo quyết định |
| Policy rút ngắn kỳ lưu | Batch rất lớn | Dry-run, approval và kiểm tra ảnh hưởng |
| Policy kéo dài | Có mục đích/điều kiện mới? | Không tự giữ lâu ngoài phạm vi |
| Hold tới sau khi scanner chạy | Recheck trước delete | Không xóa bản mới bị hold |
| Job chạy lại sau lỗi | Reuse operation ID | Idempotent, không xóa sai record |
| Cascade nhiều bảng | Dữ liệu có quan hệ liên cá nhân | Chỉ xử lý đúng scope, không xóa hồ sơ liên quan |
| Object có version | Xóa key chứa nhiều phiên bản | Kiểm tra toàn bộ phạm vi versions theo policy |
| CDN cache | Origin xóa, cache còn | Purge/deny và verification |
| Queue bị delay | Event hết mục đích trước khi gửi | Không xử lý trái điều kiện |
| DLQ lưu lâu | Event lỗi chứa ID giả | Lifecycle và quyền được kiểm tra |
| Warehouse append-only | Source delete event đã phát | Downstream được reconcile |
| BI CSV export | File giả đã xuất ra workspace | Owner, hạn, thu hồi/xóa theo phạm vi |
| AI embeddings | Xóa hồ sơ nguồn | Đánh giá/xử lý vector/feature/output phù hợp |
| Backup restore | Snapshot trước khi xóa | Không hồi sinh dữ liệu/quyền đã xử lý |
| SaaS vendor báo lỗi | API delete thất bại | Finding vẫn mở, retry/escalation |
| Vendor ACK không có evidence | Response `accepted` | Không đánh dấu hoàn thành vô điều kiện |
| Data scanner mất quyền | Quét trả lỗi permission | Coverage failure được báo, không tính “không có quá hạn” |
| Dữ liệu không có owner | Dataset cũ không người quản lý | Escalation và controls tạm |
| Trẻ em/nhạy cảm | File giả có metadata sensitive | Ưu tiên review, không lộ raw content trong audit |
| Bằng chứng xóa có PII | Audit chứa full email | Giảm metadata, retention riêng |
| Khả năng xử lý hợp lệ | Bản ghi trong hạn, dịch vụ cần | Positive test không làm hỏng nghiệp vụ |

### 41.1. Test dương, âm và regression

- **Positive:** Dữ liệu trong hạn có mục đích vẫn sử dụng đúng chức năng; bản ghi đủ điều kiện được xử lý theo workflow.
- **Negative:** Hold/unknown/mục đích xung đột không bị auto-delete; dữ liệu hết hạn không được tiếp tục dùng sai mục đích.
- **Regression:** Sau cập nhật policy, schema, ETL, backup restore, vendor API và IAM, các bảo vệ vẫn hoạt động.

### 41.2. Kiểm thử phải tránh tạo bản sao PII thật

Không copy production database xuống laptop để kiểm tra retention trừ khi có một phương án được thẩm định và điều kiện phù hợp. **Dữ liệu giả hoặc tập kiểm thử được quản lý** thường là cách ưu tiên.

## 42. Tình huống thực hành 1: Ticket hỗ trợ quá hạn nhưng vẫn còn file

### 42.1. Bối cảnh

Nền tảng học tập đóng một ticket hỗ trợ đăng nhập. Chính sách giả định tính hạn cho nội dung hỗ trợ từ `case_closed_at`. Hệ thống xóa row ticket khi đến hạn, nhưng ảnh chụp màn hình trong object storage và bản tóm tắt AI vẫn tồn tại.

### 42.2. Các nguồn cần rà

- Ticket database và bản history.
- Attachments trong object storage và object versions.
- Search index.
- AI summary/embedding hoặc vendor AI logs.
- Support SaaS và subprocessor.
- Export/ảnh chụp của nhân viên support.
- CDN/cache và log nếu file từng được chia sẻ.
- Backup/restore safeguards.

### 42.3. Phương án

1. Định nghĩa clock theo ticket close event có thẩm quyền.
2. Tách metadata cần thiết cho audit với raw attachment.
3. Quét bản gốc và lineage theo `ticket_ref`.
4. Phân loại hold, nghĩa vụ lưu và trạng thái quyền.
5. Xóa/hạn chế từng lớp theo quyết định phù hợp.
6. Theo dõi vendor/AI downstream, không tự coi ACK là xong.
7. Kiểm tra file không còn truy cập qua signed URL.
8. Ghi evidence ref và finding còn mở nếu vẫn có bản sao chưa xác minh.

**Bài học:** Xóa hàng trong database **không tự bao phủ file, vector, vendor hoặc bản copy đã xuất**.

## 43. Tình huống thực hành 2: Cập nhật `updated_at` khiến dữ liệu không bao giờ hết hạn

### 43.1. Bối cảnh

Một service lưu delivery logs của thông báo. Rule được triển khai bằng `expires_at = updated_at + 30 ngày`. Mỗi đêm job housekeeping cập nhật trạng thái bản ghi, làm `updated_at` tăng và hạn mới bị đẩy ra vô hạn.

### 43.2. Phân tích

- **Clock trigger sai:** trạng thái cập nhật kỹ thuật không phải sự kiện đủ để gia hạn.
- **Dữ liệu quá hạn bị ẩn:** Dashboard không thấy bản ghi nào già hơn 30 ngày theo `updated_at`.
- **Rủi ro:** Raw log/PII tăng dần, chi phí bảo mật và phạm vi sự cố rộng.
- **Lỗ hổng kiểm soát:** Không có test khi event kỹ thuật làm thay đổi clock.

### 43.3. Cách sửa

- Dùng `delivery_attempt_at` đáng tin, không đổi vì housekeeping.
- Có `clock_event_type`, `clock_event_at` và `policy_version`.
- Tính lại expiry bằng quy trình có dry-run, phân tích data lineage và ngoại lệ.
- Test rằng retry hoặc nightly update **không tự gia hạn retention**.
- Xác minh bản ghi cũ được xử lý đúng, không tự xóa khi chưa kiểm tra hold.
- Kiểm tra downstream log archive/warehouse có cùng lỗi không.

**Bài học:** Một bug về metadata thời gian có thể khiến quy trình “chạy mỗi đêm” vẫn **không kiểm tra quá hạn hiệu quả**.

## 44. Tình huống thực hành 3: Legal hold cho một học viên

### 44.1. Bối cảnh

Một vụ việc liên quan kết quả học của học viên A yêu cầu bảo toàn một số bài làm và tài liệu cụ thể. Nhân viên vận hành đánh dấu `legal_hold=true` cho **toàn bộ database**, bao gồm dữ liệu của mọi học viên và cả các bản log không liên quan.

### 44.2. Sai ở đâu?

- Hold không có scope chính xác.
- Kéo dài dữ liệu không liên quan ngoài nhu cầu.
- Có thể tiếp tục mở quyền truy cập nghiệp vụ không cần.
- Không có mốc review/giải tỏa.
- Không thể giải thích vì sao dữ liệu quá hạn của người khác vẫn tồn tại.

### 44.3. Phương án

1. Xác định thẩm quyền và mục đích bảo toàn theo vụ việc.
2. Ràng buộc hold với **record set/field/purpose liên quan**.
3. Tách restricted archive hoặc cơ chế giữ được kiểm soát.
4. Giới hạn truy cập, không dùng dữ liệu cho mục đích khác.
5. Rà `holdReviewAt` và sự kiện release.
6. Quét lại những bản ghi không nằm trong hold.
7. Sau giải tỏa, đánh giá retention eligibility theo rule áp dụng.
8. Audit quyết định với metadata tối thiểu.

**Bài học:** Hold hợp lệ phải **đúng phạm vi và có trách nhiệm**, không phải nút “giữ tất cả vô thời hạn”.

## 45. Tình huống thực hành 4: Dữ liệu marketing hết mục đích, tài khoản vẫn hoạt động

### 45.1. Bối cảnh

Học viên vẫn có tài khoản để học tập, nhưng rút lựa chọn nhận marketing. Tổ chức lưu email trong login database, CRM marketing, analytics export và một danh sách loại trừ gửi tin.

### 45.2. Bài toán

- Email trong tài khoản có thể vẫn cần cho chức năng xác thực.
- Email trong danh sách marketing có thể không còn được dùng cho tiếp thị.
- Danh sách suppression có thể có mục đích riêng để **tránh gửi lại**, nhưng phải được tối thiểu hóa và đánh giá retention.
- Bản export CSV và dữ liệu vendor có thể cần dừng xử lý/xóa theo phạm vi.
- Dữ liệu thống kê đã phân nhóm cần xem còn liên hệ người dùng không.

### 45.3. Phương án

1. Phân tách purpose flags với nguồn thẩm quyền đáng tin.
2. Khi có sự kiện rút lựa chọn, chặn xử lý marketing theo điều kiện áp dụng.
3. Xác định loại bản sao cần xóa/hạn chế ngay hoặc theo lịch phù hợp.
4. Không xóa email login nếu vẫn có mục đích/nghĩa vụ hợp lệ.
5. Tối thiểu hóa suppression data và hạn lưu riêng.
6. Gửi downstream events tới CRM/analytics vendors.
7. Kiểm tra queued campaigns và scheduled exports.
8. Có bằng chứng từng hệ thống đã đổi trạng thái.

**Bài học:** Quá hạn theo **mục đích** không đồng nghĩa phải xóa toàn bộ dữ liệu cùng giá trị ở mọi hệ thống, nhưng **không được giữ và dùng bản sao ngoài mục đích**.

## 46. Tình huống thực hành 5: Data warehouse lưu bản ghi đã xóa

### 46.1. Bối cảnh

Ứng dụng xóa hồ sơ học viên theo workflow hợp lệ. Warehouse nạp dữ liệu một chiều vào bảng append-only, search index và BI extract mỗi đêm. Không có delete event hoặc quy trình reconcile.

### 46.2. Rủi ro

- Phân tích vẫn dùng bản ghi đã hết mục đích.
- Dashboard có thể hiển thị thông tin nhận diện cá nhân.
- Notebook/CSV đã copy ngoài vùng quản lý.
- AI model hoặc feature store dùng lại dữ liệu cũ.
- Khó thực hiện quyền vì origin báo đã xóa.

### 46.3. Thiết kế

```mermaid
flowchart LR
    A["Origin disposal decision"] --> B["Outbox / event có version"]
    B --> C["Warehouse ingestion"]
    B --> D["Search/vector index"]
    B --> E["BI/cache/materialized view"]
    B --> F["Vendor/AI processing"]
    C --> G["Reconciliation status"]
    D --> G
    E --> G
    F --> G
    G --> H{"Tất cả trong scope đã kiểm chứng?"}
    H -- "Không" --> I["Finding mở + retry/escalation"]
    H -- "Có" --> J["Verified complete + audit"]
```

### 46.4. Hành động

- Tạo data lineage cho từng bảng và extract.
- Thiết kế delete/restriction events có idempotency.
- Chặn backfill/replay làm sống lại bản ghi không được phép.
- Đối chiếu warehouse/search/BI bằng reference được bảo vệ.
- Kiểm tra owner của notebook và download.
- Phân biệt output tổng hợp còn liên hệ người dùng với dữ liệu đã ẩn danh thật.
- Báo evidence và số hệ thống chưa kiểm chứng.

**Bài học:** Một kiến trúc phân tích **chỉ đồng bộ INSERT/UPDATE mà không đồng bộ DELETE/restriction** rất dễ giữ dữ liệu quá hạn.

## 47. Tình huống thực hành 6: Restore backup làm hồi sinh hồ sơ

### 47.1. Bối cảnh

Một học viên đã được xử lý yêu cầu xóa theo điều kiện áp dụng. Hai tuần sau, sự cố database khiến hệ thống restore snapshot trước thời điểm xóa. Một API cũ lại trả về hồ sơ của học viên.

### 47.2. Phân tích

- Snapshot chứa trạng thái trước khi deletion event.
- Restore chưa apply lại event/right restrictions xảy ra sau snapshot.
- App mở lại serving trước khi xác minh dữ liệu/permission.
- Audit chỉ theo dõi xóa origin chứ không kiểm tra restore.

### 47.3. Quy trình ngăn tái diễn

1. Quản lý retention và rotation của backup theo nghĩa vụ/khả năng kỹ thuật.
2. Lưu ledger/sự kiện tối thiểu về những thay đổi cần reapply.
3. Khôi phục trong môi trường cô lập.
4. Reapply deletion/restriction/role revocation sau mốc snapshot.
5. Chạy reconciliation/negative tests với hồ sơ giả.
6. Chỉ mở serving sau khi kiểm chứng.
7. Ghi mốc backup, policy version, event window và kết quả.
8. Khi phát hiện dữ liệu đã phục vụ sai, điều tra ảnh hưởng và nghĩa vụ.

**Bài học:** Backup có thể được lưu theo tiêu chí riêng, nhưng **restore phải không làm mất hiệu lực những quyết định hạn chế/xóa đã được áp dụng** trong phạm vi nghĩa vụ.

## 48. Tình huống thực hành 7: Vendor nhận yêu cầu xóa nhưng không xác minh

### 48.1. Bối cảnh

Một SaaS gửi email giữ delivery logs. Hệ thống nội bộ đánh dấu `deletion_status=done` ngay khi API bên vendor trả `202 Accepted`. Sau một tháng, nhân viên vendor vẫn tra cứu được log liên quan học viên trong support console.

### 48.2. Sai lệch

- `Accepted` nghĩa yêu cầu được nhận vào quy trình, không nhất thiết đã thực thi.
- Dữ liệu có thể ở production, log archive, support exports, backup hoặc subprocessor.
- Bằng chứng hoàn tất chưa được xác định theo hợp đồng.
- Hệ thống nội bộ đóng finding quá sớm.
- Có thể có lỗi scope/record mapping giữa hai bên.

### 48.3. Khắc phục

- Phân biệt `REQUESTED`, `ACCEPTED`, `EXECUTED`, `VERIFIED`.
- Xác định phạm vi dữ liệu, ID mapping và các lớp vendor.
- Có correlation/ref và deadline phù hợp theo điều kiện.
- Poll/callback theo API hoặc thu bằng chứng contractually agreed.
- Retry/escalation khi quá hạn, không gửi xóa vô hạn gây mất kiểm soát.
- Test bằng dữ liệu giả trên dịch vụ/vendor theo phạm vi được phép.
- Duy trì finding mở tới khi có bằng chứng đủ.
- Đánh giá nguyên nhân gốc và điều khoản/cơ chế đã thiết kế.

**Bài học:** **Lệnh xóa được chấp nhận ≠ dữ liệu đã được xóa và kiểm chứng**.

## 49. Tình huống thực hành 8: Dữ liệu trẻ em còn ở AI feature store

### 49.1. Bối cảnh

Nền tảng học từng tạo feature `learning_support_risk_score` để hỗ trợ cá nhân hóa cho học viên. Tính năng đã ngừng, nhưng feature store, vector search và một số notebook cũ vẫn chứa record theo `learner_ref`.

### 49.2. Điều cần đánh giá

- Mục đích còn tồn tại không?
- Dữ liệu có cần giữ theo nghĩa vụ khác đã thẩm định không?
- Score/embedding có liên kết được về cá nhân?
- Những dữ liệu nào ở vendor AI, log và training artifacts?
- Đối tượng là trẻ em hoặc nhóm nhạy cảm?
- Quyền của cá nhân đối với dữ liệu nguồn và dữ liệu dẫn xuất?
- Có thể xóa/hạn chế feature, index và notebook mà không ảnh hưởng nghĩa vụ giữ khác?
- Nếu model được huấn luyện bằng dữ liệu, liệu có rủi ro ghi nhớ/tiết lộ liên quan cá nhân?

### 49.3. Phương án

1. Xác định feature lineage và mục đích đã ngừng.
2. Ngăn pipeline sinh thêm dữ liệu cho mục đích đó.
3. Quét feature store/vector index bằng reference tin cậy.
4. Đánh giá retention/rights ở AI vendor và outputs.
5. Xử lý bản sao đủ điều kiện; không dùng “model là vô danh” như giả định.
6. Đánh giá ảnh hưởng tới model artifacts và các phương án kỹ thuật khả thi.
7. Kiểm tra notebook, data exports và backup.
8. Ghi kết quả trung thực, không hứa “untrain” khi chưa chứng minh.

**Bài học:** Dữ liệu phát sinh từ AI có thể là **một lớp dữ liệu cá nhân cần kiểm tra quá hạn**, khác với bản gốc và có thách thức xác minh riêng.

## 50. Kế hoạch triển khai chương trình kiểm tra dữ liệu quá hạn

Một đội mới bắt đầu có thể triển khai theo bốn giai đoạn, ưu tiên dữ liệu rủi ro cao.

### 50.1. Giai đoạn A – Khám phá và gắn trách nhiệm

- Kiểm kê dataset/owner và mục đích.
- Vẽ bản đồ từ nguồn tới warehouse, backup, vendor, cache, AI.
- Phân loại dữ liệu cá nhân, trẻ em, nhạy cảm và dữ liệu dẫn xuất.
- Tìm những hệ thống không có policy hoặc thiếu event clock.
- Sàng lọc những nơi lưu giữ rộng không rõ mục đích.
- Tạo danh mục finding ưu tiên.

**Đầu ra:** Data map, coverage scope và danh sách khoảng trống có owner.

### 50.2. Giai đoạn B – Quy tắc và kiểm tra an toàn

- Xây retention matrix có nguồn thẩm quyền.
- Định nghĩa trigger, expiry, ngoại lệ và disposal.
- Version hóa policy và chuẩn hóa timestamp.
- Chạy scanner **read-only**, tạo candidate và unknown buckets.
- Dry-run và review những nhóm có nguy cơ xóa sai.
- Tách scanner/approver/disposer, kiểm soát IAM.
- Tạo unit/negative tests bằng dữ liệu giả.

**Đầu ra:** Có thể phát hiện và giải thích vì sao một record là ứng viên.

### 50.3. Giai đoạn C – Thực thi và xác minh đa hệ thống

- Tạo job theo lô có recheck/approval/idempotency.
- Đưa deletion/restriction events tới downstream.
- Tích hợp object versions, cache, queue, warehouse và SaaS.
- Quản lý backup restore safeguards.
- Tạo evidence schema và trạng thái `VERIFIED_COMPLETE` khi đủ.
- Báo exception và retry failures có owner.
- Kiểm thử sự cố và data subject rights workflows.

**Đầu ra:** Không chỉ phát hiện mà còn xử lý và chứng minh trong phạm vi.

### 50.4. Giai đoạn D – Cải tiến và quản trị thay đổi

- Chạy định kỳ và theo sự kiện với SLO phù hợp.
- Xử lý nguyên nhân metadata thiếu, policy drift, orphaned datasets.
- Đánh giá lại khi tính năng/luật/vendor thay đổi.
- Audit quyền của workers và lưu giữ audit events.
- Diễn tập restore, vendor exit và xử lý dữ liệu AI.
- Báo cáo coverage, số finding chưa xử lý và hiệu quả remediation.
- Dùng Privacy by Design để **ngăn tạo bản sao không cần ngay từ đầu**.

**Đầu ra:** Chương trình có thể giải thích **đã quét phạm vi nào, quyết định ra sao, còn bản sao/ngoại lệ gì và ai chịu trách nhiệm**.

### 50.5. Khi nào cần sàng lọc đánh giá tác động quyền riêng tư (PIA/DPIA)?

Một thay đổi retention có thể cần được **sàng lọc PIA/DPIA hoặc thực hiện đánh giá tác động tương ứng** theo luật áp dụng và mức độ rủi ro, nhất là khi:

- Xử lý dữ liệu **trẻ em, sức khỏe, sinh trắc hoặc nhóm dễ bị tổn thương** ở quy mô hay điều kiện có tác động đáng kể.
- Kéo dài kỳ lưu, chuyển dữ liệu sang **vendor, subprocessor hoặc khu vực mới**, hoặc cho mục đích phân tích/AI mới.
- Triển khai một deletion worker có thể ảnh hưởng hàng triệu record, nhiều tenant hoặc nhiều hệ thống không thể khôi phục đơn giản.
- Dùng dữ liệu dẫn xuất, **profiling** hoặc model artifacts mà khả năng thực hiện quyền/xóa chưa rõ.
- Chuyển chính sách từ xóa từng record sang partition drop, archive hoặc ẩn danh với rủi ro nhận diện lại.
- Không có dữ liệu lineage/owner/clock chính xác, khiến việc giữ thừa hoặc xóa nhầm khó kiểm soát.

Một đánh giá hữu ích cần mô tả **mục đích và tính cần thiết, dữ liệu/chủ thể, các đường bản sao, rủi ro cho cá nhân, nghĩa vụ pháp lý, các phương án giảm dữ liệu, biện pháp bảo vệ, rủi ro còn lại, người phê duyệt và trigger rà lại**. Không tự coi PIA/DPIA là chỉ một mẫu biểu hoặc một điểm số; nội dung và việc phải thực hiện phụ thuộc chế độ pháp luật áp dụng.

## 51. Checklist: Kiểm tra dữ liệu quá hạn trong thực tế

- [ ] Có inventory dữ liệu cá nhân và owner theo dataset.
- [ ] Retention policy được gắn với **mục đích, loại dữ liệu và nghĩa vụ** cụ thể.
- [ ] Clock trigger được định nghĩa; không mặc định dùng `updated_at`.
- [ ] Có nguồn thời gian UTC đáng tin và quy tắc cộng thời gian rõ.
- [ ] Policy có phiên bản, ngày hiệu lực và người có thẩm quyền phê duyệt.
- [ ] Có đánh giá các mục đích khác nhau dùng cùng dữ liệu.
- [ ] Có logic xử lý khi mục đích ngừng trước expiry định sẵn.
- [ ] Không kéo dài retention chỉ vì job housekeeping cập nhật bản ghi.
- [ ] Có logic cho pháp luật, legal hold và operational hold theo phạm vi.
- [ ] Hold có owner, lý do, lịch rà, điều kiện release và quyền truy cập hạn chế.
- [ ] `NULL` hoặc trạng thái hold unknown không được coi như không có hold.
- [ ] Metadata thiếu được báo finding, không tự gán kỳ lưu giả.
- [ ] Scanner đọc **metadata tối thiểu**, không dump raw PII.
- [ ] Scanner/approver/disposer có quyền và trách nhiệm tách phù hợp.
- [ ] Có scheduled scan và event-driven triggers quan trọng.
- [ ] Có dry-run, giới hạn batch, ước lượng tác động và kiểm soát an toàn.
- [ ] Có recheck policy/hold khi thực thi để tránh TOCTOU.
- [ ] Deletion jobs có idempotency và cơ chế retry/escalation.
- [ ] Không có lệnh xóa hàng loạt production thiếu điều kiện đã thẩm định.
- [ ] Đã xem foreign keys, cascade, shared records và bảng history.
- [ ] Soft delete có mục đích/hạn và bước disposition cuối rõ.
- [ ] Archive có owner, hạn, quyền truy cập và kiểm tra quá hạn riêng.
- [ ] Object storage versions, delete markers, thumbnails và replicas được xét.
- [ ] CDN/cache/signed URLs được invalidate/purge đúng phạm vi khi cần.
- [ ] Có retention cho logs, WAF samples, telemetry và audit.
- [ ] Không để raw token, OTP, cookie hoặc PII thừa trong log.
- [ ] Queues, retries, DLQ và replay có retention/rights logic.
- [ ] Warehouse/staging/BI/notebooks/CSV exports có owner và lifecycle.
- [ ] Search/vector indexes, AI embeddings, outputs và training artifacts được xem theo khả năng liên hệ cá nhân.
- [ ] Xem retention của dữ liệu trẻ em/nhạy cảm theo luật và tác động.
- [ ] Vendor/subprocessor có cơ chế xóa/trả, scope và bằng chứng được đánh giá.
- [ ] Không đánh dấu done chỉ vì vendor trả `202 Accepted`.
- [ ] Backup có rotation, quyền và restore safeguards; đã test không hồi sinh record.
- [ ] Yêu cầu quyền chủ thể có luồng riêng, không chờ batch quá hạn không phù hợp.
- [ ] Phân biệt xóa với hạn chế xử lý và nghĩa vụ giữ còn hiệu lực.
- [ ] Có quyền truy cập/giữ evidence metadata tối thiểu với retention riêng.
- [ ] Đã kiểm thử test dương, âm, cross-tenant và metadata thiếu bằng dữ liệu giả.
- [ ] Có KPI về coverage, overdue, unknown, failed, pending và verified.
- [ ] Có alert khi scanner/job không chạy hoặc số ứng viên đột biến.
- [ ] Có owner, deadline, escalation cho finding chưa xử lý.
- [ ] Không tính dataset không quét như “không có bản ghi quá hạn”.
- [ ] Không đóng finding khi origin đã xóa nhưng downstream chưa được kiểm chứng.
- [ ] Có change control cho policy, schema, clock, vendor, AI và chức năng mới.
- [ ] RACI và quyết định thẩm quyền được tài liệu hóa.
- [ ] Có diễn tập khắc phục khi phát hiện xóa nhầm hoặc giữ thừa.
- [ ] Chỉ báo cáo đã hoàn tất theo **phạm vi và bằng chứng thực tế**, không theo checkbox.

## 52. Những hiểu nhầm thường gặp

**“Dữ liệu cũ là dữ liệu phải xóa ngay.”** Không đúng. Phải xem mục đích, clock, nghĩa vụ giữ và ngoại lệ hợp lệ.

**“Dữ liệu mới luôn trong hạn.”** Không chắc nếu mục đích kết thúc, quyền bị hạn chế hoặc nguồn thu không còn điều kiện.

**“Cứ thêm 365 ngày vào `created_at` là đủ.”** Không đúng với nhiều clock, nghĩa vụ hoặc cách tính năm/tháng.

**“`updated_at` là mốc retention phù hợp cho tất cả.”** Không đúng khi job kỹ thuật hoặc sự kiện không liên quan làm mới ngày.

**“Nếu một mục đích còn hợp lệ thì được giữ và dùng nguyên record cho mọi mục đích.”** Không. Cần giới hạn phạm vi xử lý theo từng mục đích.

**“Cứ lấy expiry xa nhất để khỏi xóa nhầm.”** Có thể giữ quá nhiều trường/mục đích không còn cần.

**“Cứ lấy expiry sớm nhất để tối thiểu hóa.”** Có thể xóa dữ liệu còn nghĩa vụ giữ.

**“Có legal hold nghĩa là giữ toàn bộ database vô thời hạn.”** Không; phải đúng thẩm quyền, phạm vi, lý do và review.

**“Hold = NULL nghĩa không có hold.”** Sai; đó có thể là trạng thái không xác định.

**“Một checkbox archived là đã xử lý dữ liệu quá hạn.”** Không nếu vẫn có dữ liệu và không có mục đích/hạn lưu thích hợp.

**“Soft delete nghĩa đã xóa dữ liệu cá nhân.”** Không tự động; row vẫn tồn tại.

**“Ẩn danh chỉ cần bỏ tên, email.”** Không đúng nếu vẫn có thể nhận diện qua kết hợp thuộc tính/ID.

**“Bút danh hóa tương đương xóa dữ liệu.”** Không; dữ liệu có thể còn liên hệ cá nhân.

**“SQL `SELECT` thấy hết hạn là có thể chạy `DELETE`.”** Không; còn policy, hold, lineage, approval, recheck và rights.

**“Scanner có quyền đọc mọi nội dung mới quét được.”** Không; thường chỉ cần metadata.

**“Một job chạy hằng đêm chứng minh retention đúng.”** Không nếu clock sai, scope thiếu hoặc job không thực thi.

**“Đã xóa row gốc nghĩa mọi dữ liệu biến mất.”** Không; có cache, warehouse, file, vendor, log và backup.

**“`ON DELETE CASCADE` luôn an toàn vì tự động.”** Không; quan hệ có thể chứa bản ghi với nghĩa vụ khác.

**“Object đã delete thì mọi version đều mất.”** Không chắc với versioning.

**“TTL cache là hạn lưu cho mọi bản sao.”** Không; logs, backup và browser khác TTL.

**“Purge CDN đủ hoàn tất quyền xóa.”** Không; phải xét các bản sao và phạm vi luật.

**“Một queue event có thể replay vô hạn vì đã hợp lệ lúc tạo.”** Không; điều kiện xử lý có thể thay đổi.

**“Dữ liệu warehouse chỉ để báo cáo nên không cần retention.”** Không; dữ liệu liên hệ cá nhân vẫn cần quản trị.

**“Embedding không phải dữ liệu cá nhân vì nhìn không giống hồ sơ.”** Không mặc định; vector có thể liên kết hoặc suy luận thông tin cá nhân.

**“Có thể bấm nút untrain để xóa chắc mọi thông tin khỏi mô hình.”** Không tự có giải pháp đồng nhất và bằng chứng như vậy.

**“Backup bất biến nghĩa không cần chính sách quyền riêng tư.”** Không; cần rotation, quyền, restore safeguards và điều kiện pháp lý.

**“Dữ liệu đã xóa không thể quay lại sau restore.”** Không đúng nếu snapshot cũ được phục hồi mà thiếu reconciliation.

**“Vendor xác nhận `accepted` nghĩa đã xóa toàn bộ.”** Không; cần xác định trạng thái và bằng chứng phù hợp.

**“Xóa ở origin là yêu cầu quyền của cá nhân đã được giải quyết.”** Chưa chắc nếu downstream còn thuộc phạm vi.

**“Đổi policy thành 100 năm để hết overdue là hợp lệ.”** Không; thay đổi retention phải có mục đích và điều kiện thích hợp.

**“Không có finding tức không có quá hạn.”** Không chắc nếu scanner không bao phủ hoặc job thất bại.

**“KPI càng nhiều dữ liệu đã xóa càng tốt.”** Không; xóa nhầm cũng gây hậu quả.

**“Lưu full PII trong audit để chứng minh đã xóa là tốt nhất.”** Không; tạo kho dữ liệu cá nhân mới.

**“DPO tự chịu mọi trách nhiệm về retention.”** Không; chức năng và trách nhiệm thuộc nhiều bên theo mô hình và luật.

**“Một PIA hoàn thành rồi thì không cần kiểm tra khi đổi vendor/AI.”** Không đúng; thay đổi có thể làm phát sinh dữ liệu và mục đích khác.

**“Một quy trình xóa tốt chỉ cần tác động đến storage.”** Không; phải xem mục đích, quyền, vận hành và người bị ảnh hưởng.

## 53. Câu hỏi tự kiểm tra

1. Dữ liệu “cũ” khác dữ liệu “quá hạn” thế nào?
2. Vì sao một record mới có thể đã không còn mục đích xử lý?
3. Retention clock là gì và kể năm sự kiện có thể bắt đầu tính hạn.
4. Vì sao không nên dùng `updated_at` nếu có nightly housekeeping?
5. Cần những thành phần nào để định nghĩa retention policy đầy đủ?
6. Một email tồn tại trong login, marketing và ticket. Có nên xóa mọi bản sao cùng lúc?
7. Khi mục đích marketing kết thúc nhưng dịch vụ học còn hoạt động, cần làm gì?
8. Legal hold khác operational hold ở điểm nào?
9. Vì sao legal hold phải có scope và lịch review?
10. `NULL` trong hold state nên được hiểu thế nào?
11. Có nên lấy `max(expiry_dates)` cho mọi mục đích?
12. Soft delete và hard delete khác nhau ra sao?
13. Pseudonymization có tự là anonymization không?
14. Nếu scanner thiếu `expires_at`, nên báo kết quả nào?
15. Vì sao không được gán ngày giả để giảm lỗi dashboard?
16. Mục đích của dry-run trước xử lý quá hạn là gì?
17. TOCTOU có thể gây xóa sai khi hold thay đổi thế nào?
18. Vì sao nên tách scanner khỏi disposer?
19. SQL `SELECT` ứng viên có thể tự bảo đảm lệnh xóa production an toàn không?
20. Dùng `IS FALSE` khác `COALESCE(x,FALSE)` ra sao khi xóa?
21. Vì sao `DELETE CASCADE` cần kiểm tra nghiệp vụ?
22. Xóa một object key có tự xóa mọi phiên bản không?
23. TTL và purge của CDN chưa đủ xử lý dữ liệu quá hạn vì sao?
24. Những log nào có thể chứa PII dù mục đích chỉ là bảo mật?
25. Một event trong DLQ có thể bị giữ quá hạn thế nào?
26. Vì sao replay event cũ có thể trái điều kiện xử lý mới?
27. Khi source đã xóa, warehouse có thể vẫn giữ dữ liệu theo đường nào?
28. Vì sao notebook CSV và BI extract cần owner?
29. Embedding, score hoặc AI summary có thể là dữ liệu cá nhân không?
30. Vì sao không hứa “untrain” mọi mô hình bằng một lệnh?
31. Một vendor trả `202 Accepted` cho delete request. Có được đóng finding?
32. Khi chấm dứt vendor, những thứ gì cần đối soát?
33. Backup restore có thể hồi sinh dữ liệu đã xóa như thế nào?
34. Làm thế nào kiểm chứng không hồi sinh dữ liệu sau restore?
35. Khi trẻ em là chủ thể dữ liệu, những rủi ro retention nào tăng lên?
36. Yêu cầu quyền chủ thể có thể cần xử lý khác lịch batch không?
37. Khi có nghĩa vụ giữ, có thể vẫn cần hạn chế thao tác nào?
38. Có thể dùng những bằng chứng gì để xác nhận đã thực thi disposition?
39. Một job đã xóa origin nhưng vendor chưa trả ACK. Trạng thái nào phù hợp?
40. Ba KPI nào giúp đo chất lượng hơn chỉ `overdue_detected_count`?
41. Vì sao `unknown_policy_count` rất quan trọng?
42. Khi policy thay đổi làm 1 triệu record thành ứng viên, cần làm gì trước xóa?
43. Khi chương trình báo 0 record quá hạn, bạn phải hỏi thêm điều gì?
44. Vì sao audit xóa vẫn cần retention?
45. Một hồ sơ có nhiều chủ thể cần lưu ý gì khi cascade?
46. Những trigger nào cần đánh giá lại policy?
47. Cần kiểm thử dạng âm nào để bảo vệ legal hold?
48. Khi phát hiện log chứa raw OTP, có nên chỉ chờ hết retention?
49. RACI nội bộ có chuyển nghĩa vụ controller sang developer không?
50. Nêu năm lớp dữ liệu phải quét ngoài database gốc.

**Gợi ý trả lời:**

1. Cũ là khoảng cách thời gian; quá hạn phụ thuộc quy tắc/mục đích/điều kiện lưu.
2. Mục đích chấm dứt hoặc quyền/hạn chế thay đổi trước hạn định.
3. Sự kiện bắt đầu đếm: tạo, đóng account, kết thúc khóa, đóng ticket, thực hiện giao dịch, rút lựa chọn tùy ngữ cảnh.
4. Cập nhật kỹ thuật có thể kéo dài retention vô hạn.
5. Category, purpose, clock, duration/criterion, luật/ngoại lệ, disposition, owner, downstream, evidence.
6. Không tự động; mỗi bản sao và mục đích cần quyết định riêng.
7. Dừng/giảm/xóa những bản sao marketing trong phạm vi, giữ email login nếu có điều kiện phù hợp.
8. Legal hold xuất phát từ nghĩa vụ/quá trình có thẩm quyền; operational hold phục vụ vận hành/sự cố được cho phép.
9. Tránh giữ thừa và quên giải tỏa.
10. Không xác định, cần review; không coi false.
11. Không; có thể giữ trường/mục đích quá mức.
12. Soft delete thường ẩn/đánh dấu; hard delete loại bản ghi ở lớp xử lý tương ứng.
13. Không; bút danh hóa vẫn có thể liên kết cá nhân.
14. Finding thiếu clock/expiry; không auto-delete.
15. Che sai lệch và kéo dài dữ liệu ngoài nhu cầu.
16. Xác định khối lượng, phạm vi, hold, cascade, downstream và approval.
17. Scanner đã đánh dấu trước khi hold xuất hiện, disposer dùng trạng thái cũ.
18. Giảm quyền rộng và lạm dụng; tạo phê duyệt/kiểm chứng độc lập.
19. Không; còn nhiều guard, law, purpose và trạng thái mới.
20. `IS FALSE` không chọn null; `COALESCE` có thể coi unknown như false.
21. Có thể xóa dữ liệu của người khác hoặc có nghĩa vụ giữ riêng.
22. Không chắc; versioning/delete marker có thể giữ dữ liệu cũ.
23. Không bao phủ logs, browser, backups, vendor và variants.
24. App, proxy, WAF, API, DB, SIEM, crash logs và session recordings.
25. Retry lỗi lâu, không có lifecycle và owner.
26. Mục đích/quyền có thể đã thay đổi.
27. Append-only ETL, staging, materialized view, CDC thiếu delete, export.
28. Bản sao có thể tồn tại ngoài dataset gốc với quyền và hạn khác.
29. Có khi liên kết hoặc suy luận về cá nhân.
30. Kiểu mô hình, artifacts và khả năng ghi nhớ khác nhau; cần đánh giá thực tế.
31. Không; mới accepted, cần theo dõi thực thi và bằng chứng.
32. Data, subprocessors, logs, backups, exports, IAM tokens, exit evidence.
33. Snapshot trước deletion event được restore mà chưa reapply thay đổi.
34. Cô lập restore, replay deletion/restriction ledger và negative tests.
35. Dữ liệu nhạy cảm, profiling, quyền đại diện, khả năng gây hại và bản sao.
36. Có; điều kiện và thời hạn pháp luật có thể khác lịch batch.
37. Marketing, profiling, export, truy cập nghiệp vụ ngoài mục đích giữ.
38. Operation ID, row count, object/version status, vendor evidence, negative tests, downstream reconcile.
39. Pending/partial, finding vẫn mở.
40. Coverage, verified completion, unknown policy, downstream pending, failed disposal.
41. Các record không có policy có thể không bao giờ xuất hiện trong tập quá hạn.
42. Dry-run, đánh giá hồi tố, hold, owner approval, batch limits, downstream plan.
43. Scanner có chạy và bao phủ đủ datasets, chính sách/clock có đúng không?
44. Audit chứa identifiers/PII và cần mục đích/hạn/giới hạn riêng.
45. Quan hệ shared data và nghĩa vụ giữ của nhiều người.
46. Đổi mục đích, luật, sản phẩm, dataset, clock, AI, vendor, subprocessor hoặc retention design.
47. Hold active/unknown, state update giữa quét/xóa, không auto-delete.
48. Không; cần khoanh và giảm rủi ro lộ credentials theo quy trình sự cố, đồng thời xử lý logs.
49. Không; RACI chỉ phân công công việc.
50. Object store, cache, logs, queues, warehouse/BI, AI, backups, SaaS và exports.

## 54. Ghi nhớ

- **Kiểm tra dữ liệu quá hạn là kiểm tra sự phù hợp giữa dữ liệu đang tồn tại và mục đích/quy tắc còn hiệu lực**, không chỉ tìm record cũ hơn một số ngày.
- **Retention clock cần sự kiện đáng tin và policy có version**; không dùng `updated_at` hoặc giá trị do client tự khai để kéo dài hạn một cách máy móc.
- **Nhiều mục đích, luật và legal holds cần được phân giải theo phạm vi.** Không dùng một mốc xa nhất/sớm nhất cho mọi dữ liệu hoặc coi hold unknown là không có.
- **Scanner, approver, disposer và verifier là những chức năng khác nhau.** Dry-run, giới hạn lô, recheck và idempotency giúp tránh xóa sai.
- **Kết quả đúng phải tính cả bản sao**, gồm database history, object versions, CDN/cache, log, DLQ, warehouse/BI, AI, backup, SaaS và vendor subprocessors.
- **Soft delete, pseudonymization, archive, purge ACK và vendor accepted** không tự chứng minh việc xóa hoàn tất trong mọi lớp.
- **Quyền chủ thể có thể đòi hỏi xử lý theo luồng riêng**; nghĩa vụ giữ nếu có không cho tự sử dụng dữ liệu vào mục đích không liên quan.
- **Backup/restore phải bảo toàn quyết định xóa/hạn chế trong phạm vi được áp dụng**, tránh hồi sinh dữ liệu sau sự cố.
- **Audit và việc giám sát cũng cần tối thiểu hóa và retention**; không tạo kho PII mới để chứng minh kho cũ đã xóa.
- **KPI phải phản ánh coverage và verified remediation**, không chạy theo số bản ghi xóa hoặc dashboard bằng 0; finding chưa có bằng chứng phải tiếp tục mở.
- **Privacy by Design xử lý nguyên nhân từ đầu:** không thu thừa, không tạo bản sao không owner, đặt hạn và cơ chế xóa ngay khi thiết kế hệ thống.

Câu hỏi kết thúc: **“Nếu hôm nay một kiểm tra phát hiện dữ liệu cá nhân đã hết mục đích hoặc vượt hạn lưu, tổ chức có thể giải thích vì sao record thuộc phạm vi, kiểm tra ngoại lệ nào, xử lý ở mọi bản sao ra sao và đưa ra bằng chứng gì để chứng minh đã hoàn tất — thay vì chỉ báo ‘job xóa đã chạy thành công’ — hay không?”**
