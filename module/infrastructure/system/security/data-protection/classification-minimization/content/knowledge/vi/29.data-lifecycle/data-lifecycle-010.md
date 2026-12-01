# Lifecycle owner: Người chịu trách nhiệm quản trị vòng đời dữ liệu từ tạo lập đến xử lý kết thúc

Một nền tảng đặt lịch lưu thông tin liên hệ của khách hàng để xác nhận cuộc hẹn, tạo ticket hỗ trợ, gửi sự kiện tới analytics, ghi logs và sao lưu dữ liệu. Sau khi sản phẩm được chuyển cho đội mới, retention policy vẫn ghi “90 ngày sau khi đóng ticket” nhưng không rõ **ai có trách nhiệm xác nhận ticket đã hết mục đích, ai theo dõi bản sao ở vendor, ai phê duyệt ngoại lệ, ai kiểm chứng job xóa và ai trả lời khi audit phát hiện dữ liệu quá hạn**.

Một hệ thống có nhiều job tự động không đồng nghĩa với một hệ thống được quản trị. **Lifecycle owner** là vai trò điều phối và chịu trách nhiệm giải trình về việc dữ liệu thuộc phạm vi của mình **được thu thập, xử lý, chia sẻ, lưu giữ, lưu trữ dài hạn và xử lý kết thúc theo mục đích/chính sách đã phê duyệt**, với bằng chứng và cơ chế chuyển giao khi thay đổi hệ thống hay tổ chức. Vai trò này **không có nghĩa một người phải tự chạy mọi lệnh xóa**, cũng **không tự trao quyền** để xem mọi dữ liệu cá nhân hoặc quyết định bất chấp nghĩa vụ lưu giữ.

Bài học thuộc chương **Data lifecycle** của module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Module tập trung vào phân loại và tối thiểu hóa dữ liệu từ kiểm kê, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ đến masking, hạn chế thu thập, retention, xóa dữ liệu, bảo vệ logs, bản sao và dữ liệu kiểm thử suốt vòng đời. Vai trò lifecycle owner nối các kiểm soát này thành một **chuỗi trách nhiệm có thể vận hành và kiểm chứng**.

> **Lưu ý học thuật:** “Lifecycle owner” không phải tên chức danh được định nghĩa giống hệt nhau trong mọi tổ chức, luật hay framework. Một tổ chức có thể gọi là data lifecycle steward, data product owner, information asset owner hoặc giao trách nhiệm này cho data owner. Bài sử dụng **một mô hình tổ chức minh họa**: có người chịu trách nhiệm điều phối vòng đời trên mỗi asset/data product được xác định; việc phân quyền quyết định cần tuân theo cơ cấu và yêu cầu pháp lý áp dụng.

Sau bài học, người học có thể:

- Giải thích **ownership, accountability, stewardship, technical custody, execution và approval** trong toàn bộ vòng đời.
- Phân biệt **lifecycle owner** với data owner, system owner, privacy/legal, security, processor/vendor, DBA, SRE và retention executor.
- Xác định **đơn vị dữ liệu cần có owner**, bao gồm record, dataset, data product, log, export, search index, AI/RAG artifact, backup và bản vendor.
- Lập **lifecycle inventory**, purpose/label registry, lineage, retention trigger, dữ liệu dẫn xuất, record scope và bên nhận.
- Thiết kế **trạng thái lifecycle** từ collection/active tới retention-only, archive, hold, pending deletion và deletion verified.
- Xây **RACI**, ownership transfer, exception/hold workflow, runbook lỗi xóa, policy YAML và ví dụ SQL, JSON, Mermaid, pseudocode/Java.
- Đo chất lượng ownership qua các **SLO, kiểm thử quyền và tính đầy đủ của deletion evidence**.
- Tránh trường hợp mọi nhóm “đều có trách nhiệm” nhưng **không ai chịu trách nhiệm cuối** khi dữ liệu bị giữ hoặc chia sẻ quá mục đích.

## 1. Bài toán thực tế: dữ liệu vẫn tồn dù không ai còn sử dụng

Giả sử hệ thống đặt lịch có các thành phần:

| Nơi lưu/xử lý | Dữ liệu | Mục đích chính | Rủi ro khi thiếu owner |
|---|---|---|---|
| Booking DB | Email, giờ hẹn, status | Đặt lịch/xác nhận | Không cập nhật retention khi mục đích thay đổi |
| Support DB | Ticket, free text | Giải quyết sự cố | Ticket đóng nhưng ghi chú vẫn được dùng rộng |
| Event broker | Sự kiện đặt lịch | Đồng bộ nghiệp vụ | Message/DLQ tồn quá hạn |
| Logs/traces | Mã lỗi, correlation metadata | Chẩn đoán | Raw PII lọt vào log và không được xử lý |
| BI warehouse | Các bản sao và aggregate | Thống kê | Dataset mới có email nhưng không có người quản |
| Search/RAG | OCR, chunks, embeddings | Tìm kiếm/hỗ trợ | Khi source xóa, index chưa được reprocess |
| Object storage | Attachments, exports | Tài liệu hỗ trợ | File tạm không có expiry |
| Backup/DR | Snapshot đa hệ thống | Phục hồi | Restore làm tái xuất hiện dữ liệu đã xóa |
| Notification vendor | Recipient và delivery events | Gửi thông báo | Không biết downstream retention |
| Test/staging | Fixtures và có thể copy production | Kiểm thử | Bản dữ liệu thật tồn lâu, thiếu kiểm soát |

Khi tất cả nhóm nghĩ “đội database sẽ lo xóa”, **chính sách có thể bị đứt tại từng điểm dữ liệu rời khỏi database**. Một lifecycle owner phải biết **dữ liệu đã đi đâu, ai chịu trách nhiệm cho mỗi bản và bằng chứng nào có thể thu được**, kể cả khi bản sao do nhóm hoặc vendor khác quản lý.

### 1.1. Phân biệt ownership và vận hành

Lifecycle owner **chịu trách nhiệm bảo đảm có quyết định, người thực hiện và kiểm chứng**, nhưng:

- Không nhất thiết trực tiếp quản lý database.
- Không tự động có quyền truy vấn plaintext nhạy cảm.
- Không đơn phương đặt một thời hạn lưu mới trái thỏa thuận hoặc nghĩa vụ.
- Không được tự hủy backup hoặc legal-hold records để “đạt KPI”.
- Không thể bảo đảm xóa dữ liệu đã bị bên thứ ba sao chép nếu không có quyền kiểm chứng.
- Không thay privacy/legal trong việc diễn giải luật cụ thể.

**Trách nhiệm giải trình không đồng nghĩa quyền kỹ thuật không giới hạn.**

## 2. Vòng đời dữ liệu và điểm cần quyết định

Một mô hình khái niệm:

~~~mermaid
flowchart LR
    A["Đề xuất thu thập: purpose + scope"] --> B["Collect / Create"]
    B --> C["Classify + label + catalog"]
    C --> D["Use / Process"]
    D --> E["Share / Derive"]
    D --> F["Retain active"]
    E --> F
    F --> G{"Purpose và retention review"}
    G -- "Còn cần hợp lệ" --> D
    G -- "Chỉ giữ theo nghĩa vụ" --> H["Retention-only / restricted archive"]
    G -- "Hết điều kiện giữ" --> I["Pending disposal"]
    H --> J{"Hold hoặc requirement?"}
    J -- "Còn" --> H
    J -- "Hết" --> I
    I --> K["Delete / anonymize theo approved method"]
    K --> L["Verify source + copies + evidence"]
    L --> M["Closed / verified hoặc partial review"]
~~~

Đây là **chu trình quản trị**, không phải mô hình trạng thái bắt buộc của mọi sản phẩm. Một tổ chức có thể bổ sung **quarantine, restore, correction, suspension, legal hold, incident, migration**.

### 2.1. Những câu hỏi lifecycle owner cần trả lời theo từng giai đoạn

| Giai đoạn | Câu hỏi quyết định | Loại bằng chứng |
|---|---|---|
| Trước thu thập | Trường nào cần và purpose nào cho phép? | Data specification, review |
| Collection | Có thu thập ngoài scope, SDK/log tự thu không? | API schema, sampling/contract tests |
| Classification | Nhãn có đúng category/mức độ không? | Label policy, catalog |
| Active processing | Ai được đọc/sửa/xuất theo purpose? | RBAC/ABAC decisions, tests |
| Sharing | Bên nhận, data schedule và giới hạn sử dụng là gì? | Recipient register, DSA, transfer record |
| Derived data | Có AI/RAG/BI/cache/log copy mới không? | Data lineage, DAG, inventory |
| Retention | Trigger tính hạn từ sự kiện nào? | Policy version, source event |
| Archive | Ai được truy cập trong retention-only? | Restricted access rules |
| Hold | Ai có thẩm quyền mở/gỡ, phạm vi nào? | Hold case/approval |
| Disposal | Xóa/anonymize ở đâu, theo phương án nào? | Execution manifest |
| Verification | Bản sao/backup/vendor đã được xử lý tới đâu? | Reconciliation, restore tests, attestations |
| Closure | Còn exceptions và unverified dependencies không? | Evidence report, owner sign-off |

**Một job chạy thành công không chứng minh toàn bộ vòng đời đúng.** Ví dụ DB xóa xong nhưng full-text index, attachment, export và vendor copies chưa xử lý.

## 3. Lifecycle owner khác ai?

Không có một tên gọi thống nhất tuyệt đối, vì vậy doanh nghiệp phải viết **role charter** rõ ràng.

| Vai trò | Trách nhiệm điển hình | Không nên bị mặc định phải làm |
|---|---|---|
| **Data owner** | Quyết định mục đích dữ liệu, business value, data access và điều kiện sử dụng theo thẩm quyền | Tự cấu hình mọi cron xóa |
| **Lifecycle owner** | Điều phối quyết định và bằng chứng xuyên collect–use–share–retain–delete; bảo đảm có người thực hiện | Tự làm privacy counsel hoặc DBA |
| **Data steward** | Duy trì catalog, data quality, labels, lineage và metadata | Tự đổi retention không được phê duyệt |
| **System/service owner** | Bảo đảm thành phần ứng dụng tuân thủ contract/lifecycle | Quyết định quyền dùng data ngoài purpose |
| **Technical custodian/DBA** | Lưu, backup, restore, execute runbooks được duyệt | Tự kết luận dữ liệu hết nghĩa vụ giữ |
| **Security owner** | Classification, least privilege, encryption, DLP, incident | Một mình quyết định căn cứ pháp lý |
| **Privacy/legal/compliance** | Tư vấn, review yêu cầu pháp lý/hợp đồng/hold theo thẩm quyền | Tự sửa hệ thống storage hoặc data pipeline |
| **Retention/policy owner** | Duy trì quy tắc, trigger, policy versions được phê duyệt | Tự chứng nhận mọi hệ thống đã xóa |
| **Deletion executor** | Chạy xóa/ẩn danh/cleanup theo manifest và guardrails | Xóa bất cứ dữ liệu nào do mình chọn |
| **Auditor** | Kiểm tra độc lập evidence và exceptions | Là người duy nhất thực thi các job |
| **Vendor/processor owner** | Quản trị cam kết, bên nhận và bằng chứng xử lý ngoài tổ chức | Tuyên bố vendor đã xóa khi không có evidence |
| **Incident lead** | Điều phối containment, assessment, remediation | Bỏ qua retention/hold khi điều tra |

### 3.1. Ví dụ ranh giới quyết định

**Data owner** xác định ticket cần cho mục đích hỗ trợ và phê duyệt quy tắc nghiệp vụ. **Privacy/legal** xác minh điều kiện lưu/hold áp dụng. **Lifecycle owner** bảo đảm quy tắc được đăng ký, có mapping sang tất cả bản sao, có executor, có kiểm thử và evidence. **DBA/SRE** triển khai job đúng quyền. **Auditor** xem liệu kết quả và ngoại lệ có được chứng minh.

Một người có thể mang nhiều “mũ” trong nhóm nhỏ, nhưng phải phân biệt **trách nhiệm và approval** để tránh tự cấp quyền và tự chứng nhận trong trường hợp rủi ro cao.

### 3.2. Accountability không nhất thiết là một người duy nhất cho toàn tổ chức

Có thể có lifecycle owner ở cấp **data product/dataset** và các owner phụ trách từng system/sink. Điều quan trọng là **trong một phạm vi và loại quyết định xác định phải biết rõ ai là người accountable cuối**, không có lỗ hổng “team A tưởng team B đang lo”.

## 4. RACI và cơ chế phê duyệt

Một ma trận RACI minh họa:

- **R – Responsible:** trực tiếp thực hiện.
- **A – Accountable:** chịu trách nhiệm quyết định/kết quả trong scope.
- **C – Consulted:** phải tham vấn.
- **I – Informed:** được thông báo.

| Hoạt động | Lifecycle owner | Data owner | Eng/SRE | Security | Privacy/legal | Vendor owner |
|---|---|---|---|---|---|---|
| Kiểm kê các bản dữ liệu | **A** | C | **R** | C | I | R cho bản vendor |
| Đặt purpose hợp lệ | C | **A/R** | C | C | C | I |
| Gắn nhãn/phân loại | **A** điều phối | C | R | C | C | I |
| Đề xuất retention trigger | **R** điều phối | **A** nghiệp vụ | C | C | C | C |
| Phê duyệt retention/hold pháp lý | C | A tùy policy | I | C | **C/A theo thẩm quyền** | I |
| Áp dụng hạn chế retention-only | **A** điều phối | C | **R** | C | C | I |
| Chạy job deletion/cleanup | **A** cho workflow | C | **R** | C | C | R phần vendor |
| Kiểm chứng dữ liệu dẫn xuất | **A** | I | **R** | C | C | R phần ngoài |
| Yêu cầu vendor xử lý bản sao | **A** điều phối | C | I | C | C | **R** |
| Review exception/coverage gap | **A** | C | R | C | C | C |
| Đóng vòng đời asset | **A** theo charter | C | R evidence | C | C | C |

**Lưu ý về RACI:** bảng minh họa cố ý tách **A theo kết quả vòng đời** với **A đối với quyết định nghiệp vụ/pháp lý**. Khi chuyển thành tài liệu tổ chức thật, cần xác định **A cuối của mỗi quyết định trong scope**, tránh cùng một ô hoạt động có hai người phê duyệt mơ hồ. Một số tổ chức có thể đặt A retention ở Records Management thay vì data owner.

### 4.1. Khi có xung đột

Nếu product team muốn giữ log lâu hơn vì tiện debug nhưng policy chỉ cho một khoảng ngắn, lifecycle owner không tự thay policy để thỏa mong muốn. Cần:

1. Ghi nhu cầu và mục đích mới.
2. Đánh giá mức dữ liệu thật sự cần; có thể chỉ giữ metrics tổng hợp.
3. Tham vấn data owner, security/privacy và records/legal theo thẩm quyền.
4. Cập nhật policy/version/expiry nếu được phê duyệt.
5. Thay đổi executor và downstream phù hợp.
6. Lưu evidence, không cho “ngoại lệ bằng email riêng” thiếu dấu vết.

## 5. Đơn vị nào cần có lifecycle owner?

Không nhất thiết gán một owner cho từng row, nhưng mỗi **đơn vị quản trị** phải có ownership rõ:

- **Domain/data product:** booking events, support tickets, customer contact.
- **Dataset/table/collection:** primary contacts, support records, analytics views.
- **Object class:** attachments, exports, reports, OCR source.
- **Data pipeline:** ETL, CDC, event stream, queue, DLQ, BI transformations.
- **Derived copies:** search index, RAG chunks, embeddings, materialized views.
- **Operational copies:** logs, traces, snapshots, cache, backups, staging.
- **External transfers:** vendor exports, processor/subprocessor datasets.
- **Policy exceptions:** legal hold, retention override, incident preservation.
- **Decommissioned systems:** dữ liệu được migrate hoặc chuyển vào archive.

### 5.1. Bản dữ liệu và bản tài sản không giống nhau

Một **data asset** có thể tồn tại ở nhiều hệ thống với **source of truth**, bản tạm, bản sao và dữ liệu dẫn xuất. Owner có thể chịu trách nhiệm tổng thể, nhưng cần **execution owners** cho từng sink.

Ví dụ:

~~~text
Booking Contact Data Product -- Lifecycle owner: Data Governance A
├── Primary PostgreSQL          -- Technical custodian: Booking Team
├── Notification work queue     -- Custodian: Messaging Team
├── Audit/telemetry projection  -- Custodian: Platform Team
├── BI aggregate                 -- Custodian: Analytics Team
├── Search/RAG index             -- Custodian: Search/AI Team
├── Backup/DR snapshots          -- Custodian: Infrastructure Team
└── Vendor delivery copies       -- Contract owner: Vendor Team
~~~

**Ownership tổng thể không có nghĩa lifecycle owner có quyền root trên tất cả hệ thống.** Cần **contract, event, API và evidence** để phối hợp.

### 5.2. Data source không phải nguồn duy nhất về lineage

Một file PDF sinh từ nhiều nguồn, hoặc một aggregate chứa dữ liệu của nhiều domain, có thể có **co-ownership** về nội dung. Phải xác định một accountable owner cho **data product đầu ra**, còn upstream owners xác nhận quyền sử dụng và xử lý phụ thuộc.

## 6. Role charter cho lifecycle owner

Một **role charter** nên quy định:

| Thuộc tính | Cần ghi |
|---|---|
| Role identifier | Ví dụ `lifecycle-owner/booking-contact` |
| Scope | Dataset, tenant, region, purpose, data categories |
| Named accountable person/team | Địa chỉ liên hệ nhóm có trực được, không chỉ tên cựu nhân viên |
| Reporting line | Sponsor và cơ chế escalation |
| Mandate | Điều phối data inventory, state transitions, retention/deletion evidence |
| Decision rights | Những thay đổi được duyệt, những quyết định cần approver khác |
| Exclusions | Không tự hủy legal hold, không tự giải mã toàn bộ dữ liệu |
| Dependencies | Data owner, privacy, security, SRE, vendors, backup owners |
| Cadence | Review định kỳ theo rủi ro, trigger theo sự kiện |
| Required evidence | Asset register, lineage, jobs, outcomes, exceptions |
| On-call/incident | Ai nhận khi deletion job fail hoặc data leak |
| Handover procedure | Chuyển giao khi owner/team thay đổi |
| Success criteria | Coverage, compliance evidence, remediation backlog |

### 6.1. Không chỉ ghi tên người mà không có cách liên hệ

Một asset ghi **owner = Nguyen** là thiếu bền vững. Cần stable team/role reference, deputy/escalation, tổ chức còn hiệu lực và trách nhiệm chuyển giao khi nhân sự thay đổi. Người sở hữu thực tế có thể thay đổi; ownership record phải có **effective time/version**.

### 6.2. Khi owner vắng mặt

Cần owner dự phòng hoặc escalation. Nếu không có chủ thể có thẩm quyền, áp chính sách mặc định hạn chế khi cần, không tự gia hạn giữ dữ liệu hoặc tự xóa dữ liệu có nghĩa vụ bằng phỏng đoán.

## 7. Lifecycle inventory: metadata tối thiểu nhưng hữu ích

Một bảng quản lý asset có thể có:

| Field | Ý nghĩa | Ví dụ giả |
|---|---|---|
| `asset_ref` | ID ổn định của data asset | `booking/contact-records` |
| `parent_source_ref` | Nguồn lineage | `booking/appointments` |
| `lifecycle_owner_ref` | Người/chức năng accountable | `team/data-governance` |
| `technical_custodian_ref` | Team vận hành system | `team/booking-platform` |
| `data_owner_ref` | Người duyệt mục đích | `team/booking-business` |
| `purpose_refs` | Các mục đích được duyệt | `BOOKING_CONFIRMATION` |
| `classification_ref` | Nhãn/mức dữ liệu | `CONFIDENTIAL` |
| `data_categories` | Loại nội dung | `PERSONAL_CONTACT_EMAIL` |
| `retention_policy_ref` | Quy tắc, không phải số ngày tùy ý | `BOOKING_CONTACT_RETENTION_V2` |
| `retention_trigger_ref` | Sự kiện bắt đầu tính hạn | `CASE_CLOSED_VERIFIED` |
| `state` | Trạng thái thực | `ACTIVE` |
| `hold_refs` | Hold có thẩm quyền | `hold-case-demo-8` |
| `copy_location_refs` | Các nơi có bản sao | `booking-db,backup,index` |
| `vendor_recipient_refs` | Recipient được quản trị | `approved-notification-vendor` |
| `deletion_executor_ref` | Owner thao tác kỹ thuật | `team/retention-jobs` |
| `last_reviewed_at` | Mốc rà soát | Theo hệ thống thực |
| `policy_version` | Revision | `3` |
| `evidence_manifest_ref` | Kết quả xử lý | `lifecycle-job-demo-20` |

**Metadata này cũng có thể nhạy cảm**: ID khách hàng, service map, copy locations, vendor và trạng thái hold tiết lộ cấu trúc nghiệp vụ. Không dump raw PII vào spreadsheet inventory để tiện review.

### 7.1. Inventory không chỉ là danh sách bảng DB

Các bản cần theo dõi có thể nằm trong:

- Redis cache và session store.
- Kafka/event broker, topic retention, dead-letter queue.
- CDN/object versions.
- Observability logs, traces và replay.
- Data warehouse/BI.
- Search index và embedding/vector store.
- Files trong CI, test reports, crash dumps.
- Email attachments và vendor exports.
- Backup set/snapshot/restore staging.
- Offsite/offline media trong phạm vi tổ chức.

Lifecycle owner phải biết **phạm vi đã kiểm kê** và **khoảng trống chưa chứng minh**, không tuyên bố toàn diện chỉ vì primary database đã được thống kê.

## 8. Mục đích xử lý và hạn chế thu thập là trách nhiệm xuyên suốt

Một lỗi phổ biến: lifecycle owner chỉ được mời họp khi cần xóa dữ liệu. Khi ấy hàng chục bản sao đã phát sinh không kiểm soát.

### 8.1. Review trước khi tạo field

Khi product đề xuất thêm trường `secondaryEmail`, cần hỏi:

1. Dịch vụ nào thật sự cần?
2. Mục đích nào đã được duyệt?
3. Có thể dùng mã tham chiếu/khẳng định thay cho địa chỉ không?
4. Có cần lưu vĩnh viễn hay chỉ trong phiên làm việc?
5. Có nguồn khác đã chứa dữ liệu này không?
6. Các SDK, logs, BI và event payload có tự copy field mới không?
7. Nhãn và quyền truy cập cần thay đổi gì?
8. Retention trigger nào gắn với field?
9. Có deletion/correction propagation khi field đổi không?
10. Ai là owner cho các bản dẫn xuất và bên nhận?

**Ngăn bản sao mới** thường rẻ và an toàn hơn lập hàng chục deletion jobs sau đó.

### 8.2. Xác định field–purpose matrix

| Dữ liệu | Gửi xác nhận | BI monthly count | SRE troubleshooting | Vendor diagnostics |
|---|---|---|---|---|
| Email | Cần ở delivery boundary đã duyệt | Không cần | Không cần | Không cần khi chỉ sửa lỗi kỹ thuật |
| Appointment time | Có thể cần | Bucket theo tháng | Có thể dùng window | Không cần trong nhiều case |
| Error code | Chỉ khi xử lý lỗi | Có thể aggregate | Cần | Có thể cần |
| Free-text notes | Chỉ khi workflow cần và có quyền | Không cần | Không cần | Không mặc định |
| Tenant reference | Nội bộ để enforce | Aggregate/segmentation đã duyệt | Chỉ safe ref | Theo data schedule |
| Raw auth token | Không nên đưa vào payload gửi | Không | Không | Không |

Nếu một sink không cần email, **field omission ở nguồn** tốt hơn chờ một downstream tự masking. Lifecycle owner cần điều phối sửa data contract và kiểm thử tác động.

## 9. Data classification, labeling và sensitivity review

Lifecycle owner phải bảo đảm data category/classification không bị mất qua transform:

~~~mermaid
flowchart TD
    A["Source dataset + labels + purpose"] --> B["CDC/event"]
    B --> C["Analytics projection"]
    B --> D["Search / OCR"]
    B --> E["Notification payload"]
    C --> F["Derived output classification review"]
    D --> F
    E --> G["Recipient/contract constraints"]
    F --> H["Retention + ACL + deletion lineage"]
    G --> H
    H --> I["Owner review + evidence"]
~~~

### 9.1. Khi dữ liệu biến đổi

- **Masked email** không tự thành anonymous.
- **HMAC/token** có thể vẫn liên kết được.
- **Aggregates** vẫn có rủi ro nhóm nhỏ.
- **Embeddings** có thể chứa dấu vết nguồn hoặc thông tin suy luận.
- **PDF/scan** có hidden metadata hoặc OCR text.
- **Encrypted ciphertext** vẫn có vòng đời, không thay purpose/minimization.

Phân loại lại đầu ra cần đánh giá theo **nội dung còn lại và khả năng liên kết**, không dựa vào tên file hay một bộ lọc đơn giản.

### 9.2. Unknown label

Nếu không biết dữ liệu nhạy cảm tới đâu, không nên mặc định được export/retention dài hơn. Đánh dấu **RESTRICT_AND_REVIEW** hoặc cơ chế tương đương theo chính sách, gắn owner và thời hạn xử lý ambiguity.

## 10. Retention: quy tắc, mốc kích hoạt và trạng thái

**Retention** không chỉ là một con số ngày. Một quy tắc tối thiểu có:

- Đối tượng và purpose.
- Trigger event hoặc effective date có nguồn tin cậy.
- Duration/condition theo policy đã phê duyệt.
- Clock/timezone/cutoff semantics.
- Hold/exception precedence.
- Hành động ở hạn: archive, anonymize, delete, review.
- Phạm vi copies và processors.
- Người duyệt thay đổi.
- Cơ chế verify và evidence.
- Cách xử lý lỗi, missing trigger và orphan records.

### 10.1. Ví dụ lỗi do xác định sai trigger

Nếu quy định “sau khi ticket đóng” nhưng ứng dụng dùng thời điểm **ticket tạo** để tính hạn, dữ liệu có thể bị xóa khi case còn mở, hoặc giữ lâu hơn dự kiến.

Một quy tắc logic:

~~~text
retention_eligibility =
    source_record.isClosedVerified
    AND ageSinceApprovedTrigger >= approvedRetentionWindow
    AND noActiveHold
    AND noOtherCurrentRetentionObligation
    AND allPolicyInputsAreVerified
~~~

Dòng trên chỉ mô tả điều kiện; không ấn định thời gian giữ. **Không được tự đoán retention nếu trigger chưa rõ**. Điều kiện pháp lý/nghiệp vụ phải do vai trò có thẩm quyền xác định.

### 10.2. Bảng chuyển trạng thái

| State | Được xử lý theo mục đích nào? | Lifecycle owner cần làm gì |
|---|---|---|
| **DRAFT/PROPOSED** | Chưa cấp quyền sử dụng | Kiểm tra purpose, field và người chịu trách nhiệm |
| **ACTIVE** | Purpose nghiệp vụ đã duyệt | Theo dõi label, access, sharing, copies |
| **CLOSED_PENDING_RETENTION** | Nghiệp vụ kết thúc, chờ xác minh hạn | Xác nhận trigger/source event |
| **RETENTION_ONLY** | Chỉ mục đích lưu giữ được phép | Bảo đảm ACL/purpose bị hạn chế |
| **ARCHIVED_RESTRICTED** | Lưu dài hạn theo điều kiện | Quyền, encryption, restore, metadata |
| **ON_HOLD** | Bảo toàn theo quyết định hợp lệ | Scope, approver, review/expiry |
| **ELIGIBLE_FOR_DISPOSAL** | Đủ điều kiện xem xét xóa | Xác minh không còn obligation |
| **PENDING_DELETION** | Đã lập manifest xử lý | Giao executor và giám sát |
| **DELETION_PARTIAL** | Một số nơi xử lý, số khác lỗi/chưa rõ | Theo dõi backlog, không đóng |
| **DELETION_VERIFIED** | Bằng chứng xử lý đủ trong scope định nghĩa | Ghi evidence và closure |
| **UNKNOWN/QUARANTINED** | Không thể xác định rõ | Hạn chế, review và escalation |

**Không khẳng định hoàn tất xóa khi chỉ DB trả “0 rows affected”**; phải xem có đúng record scope, chính sách và downstream không.

## 11. Legal hold và ngoại lệ retention

**Legal hold / preservation requirement** có thể yêu cầu giữ dữ liệu đáng lẽ sắp xóa. Việc áp dụng tùy loại hồ sơ, phạm vi và yêu cầu có thẩm quyền. Một lifecycle owner cần **phối hợp**, không tự sáng tạo hoặc bỏ qua hold.

### 11.1. Quy trình hold có kiểm soát

~~~mermaid
flowchart TD
    A["Data approaching disposal"] --> B["Check verified hold registry"]
    B --> C{"Có hold/obligation hiện hành?"}
    C -- "Có" --> D["Restrict to preservation purpose"]
    D --> E["Record scope + owner + review date"]
    E --> F["Periodic hold review"]
    F --> B
    C -- "Không" --> G["Confirm disposal eligibility"]
    G --> H["Approved deletion manifest"]
    H --> I["Execution + copy verification"]
~~~

### 11.2. Thông tin hold tối thiểu

- Hold case reference.
- Người/cơ quan có thẩm quyền theo policy.
- Asset/record scope, tenant/period.
- Reason category được phép lưu; không cần trích toàn bộ tài liệu mật.
- Start/effective time và review.
- Restriction on use/access.
- Các copies hoặc vendor cần bảo toàn.
- Điều kiện release.
- Người phê duyệt release.
- Audit event và evidence.

### 11.3. Những điều không được làm

- Không tự gỡ hold chỉ để đạt mục tiêu deletion SLA.
- Không biến hold thành quyền truy cập toàn bộ dữ liệu cho mọi người.
- Không tự kéo dài hold không review.
- Không xóa dữ liệu trước khi xác minh nghĩa vụ.
- Không dùng hold làm lý do tái sử dụng dữ liệu cho marketing/AI ngoài purpose.

Khi không chắc nghĩa vụ nào áp dụng, lifecycle owner cần đưa vào **REVIEW/RESTRICTED** với owner và quyết định có thẩm quyền, không đoán.

## 12. Archive không phải “cứ giữ nhưng ít người biết”

**Archival** là một trạng thái lưu giữ có kiểm soát. Không nên coi archive là thư mục không ai quản lý.

Một archive cần:

- Purpose và retention policy rõ.
- Owner/custodian và vị trí lưu.
- Classification và chính sách encryption/key lifecycle.
- Quyền hạn chế hơn active nếu chỉ để lưu nghĩa vụ.
- Index/catalog đủ để tìm và xử lý khi đến hạn.
- Integrity/recovery test.
- Kiểm soát exports, restores, copies.
- Deletion/hold semantics riêng.
- Review định kỳ về dữ liệu còn cần giữ.

### 12.1. Không “archive” chỉ bằng cách chuyển database sang bucket

Chuyển dữ liệu sang object storage mà **không có TTL/hold/owner/tracking** có thể chỉ kéo dài tồn tại dưới dạng khó kiểm tra hơn. Nếu lifecycle owner không biết cấu trúc bucket, object versions hoặc backup, việc archive có thể làm data minimization tệ hơn.

### 12.2. Retention-only phải hạn chế purpose

Một bản ghi hỗ trợ hết nhiệm vụ chăm sóc khách hàng nhưng còn phải lưu chứng cứ **không tự được phép dùng cho phân tích hành vi hay huấn luyện AI**. ACL và processing contracts phải phản ánh trạng thái mới.

## 13. Deletion: trách nhiệm từ quyết định đến bằng chứng

Deletion cần nhiều lớp:

1. **Determine eligibility:** có hết mục đích và nghĩa vụ giữ không?
2. **Scope:** asset/record/version nào, bản copy nào?
3. **Approve:** ai phê duyệt quyết định theo policy?
4. **Execute:** ai chạy deletion/crypto erasure/anonymization?
5. **Propagate:** index, cache, DLQ, export, vendor, backup?
6. **Verify:** mỗi bên báo kết quả gì, đã đối soát chưa?
7. **Close/review:** hoàn thành, partial hay blocker?
8. **Monitor relapse:** restore/CDC/ETL có tái tạo dữ liệu không?

### 13.1. Sơ đồ xóa có điều phối

~~~mermaid
flowchart TD
    A["Approved deletion request / retention event"] --> B["Lifecycle owner validates scope and policy"]
    B --> C{"Hold/obligation conflict?"}
    C -- "Có/không rõ" --> D["BLOCK + review"]
    C -- "Không" --> E["Versioned deletion manifest"]
    E --> F["Primary store executor"]
    E --> G["Cache/events/search executor"]
    E --> H["BI/RAG derived executor"]
    E --> I["Vendor/data sharing owner"]
    E --> J["Backup/restore safeguards"]
    F --> K["Collect outcomes"]
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L{"Evidence đủ theo scope?"}
    L -- "Không" --> M["PARTIAL + retry/escalate"]
    M --> K
    L -- "Có" --> N["Owner sign-off + verified closure"]
~~~

### 13.2. Vì sao cần deletion manifest?

Một manifest nên chứa **scope, policy/trigger versions, affected systems, actions, idempotency, expected counts/checks, execution owner và trạng thái từng nơi**. Nó không cần chứa toàn bộ raw PII của các record.

### 13.3. Không làm yếu bằng chứng

- `REQUEST_ACCEPTED`: yêu cầu đã được ghi nhận.
- `ELIGIBLE`: điều kiện xét xóa đủ theo thông tin hiện có.
- `EXECUTED_PRIMARY`: primary báo xóa thành công.
- `PROPAGATION_PENDING`: bản dẫn xuất còn chờ.
- `VENDOR_ACKNOWLEDGED`: bên nhận xác nhận đã tiếp nhận yêu cầu, chưa nhất thiết xóa.
- `VERIFIED`: đã có bằng chứng đủ trong phạm vi xác định.
- `PARTIAL/UNKNOWN`: chưa đủ hoặc có nơi thất bại.

**Không chuyển vendor_acknowledged thành vendor_deleted_verified** nếu chỉ nhận email “đã nhận yêu cầu”.

## 14. Backup, snapshots và khôi phục dữ liệu

Backup phục vụ phục hồi sự cố nhưng cũng chứa bản dữ liệu mà primary đã xóa. Một lifecycle owner phải phối hợp DR owner để có **chính sách phục hồi không tái mở dữ liệu đã hết quyền**.

### 14.1. Những câu hỏi bắt buộc

- Backup nằm ở region/storage/vendor nào?
- Backup retention và quyền truy cập nào đã được phê duyệt?
- Có thể xóa từng record hay chỉ theo backup set?
- Có key dependency và legal hold không?
- Có test restore chứng minh backup đọc được khi cần?
- Khi restore có **tombstone/deletion ledger** hoặc quyết định hiện hành được áp lại không?
- Snapshot có chứa logs/raw exports/temporary files không?
- Ai phụ trách kiểm tra khi backup set hết vòng đời?

### 14.2. Không tự hủy snapshot để báo tuân thủ

Tùy kiến trúc, backup có thể không hỗ trợ xóa từng record ngay. Cần đánh giá và ghi rõ **giới hạn kỹ thuật, quyền truy cập hẹp, thời hạn/chính sách backup, biện pháp xử lý khi restore và căn cứ có thẩm quyền**. Không thể tự tuyên bố mọi bản sao đã được xóa tức thời nếu thực tế không có bằng chứng.

### 14.3. Runbook restore có chính sách hiện hành

Một restore có thể cần:

1. Cách ly môi trường phục hồi.
2. Đọc danh sách các quyết định deletion/correction/revocation mới hơn snapshot.
3. Áp dụng lại theo source of truth có thẩm quyền.
4. Kiểm tra data authorization hiện tại.
5. Vô hiệu hóa pipeline cũ không còn purpose.
6. Chỉ mở phục vụ sau validation và approval.
7. Ghi evidence về restore scope.

**Khôi phục thành công hạ tầng không đồng nghĩa đã khôi phục đúng chính sách dữ liệu.**

## 15. Data lineage và bản dữ liệu dẫn xuất

Một dữ liệu contact có thể tạo nhiều bản và dạng mới:

~~~mermaid
flowchart TD
    A["Booking DB: contact email"] --> B["Notification queue"]
    A --> C["Analytics ETL"]
    A --> D["Support ticket reference"]
    A --> E["Operational log context"]
    C --> F["Warehouse raw staging"]
    C --> G["Aggregate data product"]
    D --> H["Attachments and OCR"]
    H --> I["Search chunks/index"]
    I --> J["RAG context / AI cache"]
    A --> K["Backup / snapshots"]
    B --> L["Approved vendor"]
    F --> M["Export / BI materialization"]
    G --> N["Aggregated output review"]
    L --> O["Recipient/subprocessor copies"]
~~~

### 15.1. Upstream deletion không tự lan truyền

Nếu contact được xóa ở primary nhưng **ETL vẫn chứa raw email**, deletion propagation phải xử lý warehouse. Nếu index đã tạo từ ticket, reindex/purge phải gắn source lineage. Nếu vendor đã nhận plaintext, upstream key rotation không làm bản vendor biến mất.

### 15.2. Lifecycle owner cần hợp đồng với downstream

Mỗi consumer nên xác định:

- Đầu vào nào và field/purpose nào được phép.
- Source/asset references và versioning.
- Classification/category được kế thừa/đánh giá lại ra sao.
- Retention và cách tính trigger.
- Quy trình correction/deletion.
- Error/retry/DLQ semantics.
- Bản sao/backup và vendor.
- Owner và evidence callback.

### 15.3. AI/RAG có đặc thù

OCR text, chunks, embeddings, prompt cache và model responses có thể là bản dẫn xuất. Lifecycle owner cần phối hợp AI team về:

- Không đưa raw data không cần vào ingest/prompt.
- Giữ source references, ACL và classification.
- Xóa/reprocess theo source và purpose.
- Ràng buộc bên nhận model/provider.
- Chế độ lưu/log/training theo thỏa thuận áp dụng.
- Kiểm soát truy cập trước retrieval và output.
- Đánh giá những phần không thể chứng minh đã xóa.

**Không giả định embeddings luôn ẩn danh hoặc xóa source là xóa mọi dấu vết dẫn xuất.**

## 16. Sharing và trách nhiệm đối với bên ngoài

Khi dữ liệu rời môi trường tổ chức, ownership không biến mất. Điều phối cần:

| Chủ đề | Câu hỏi |
|---|---|
| Recipient/purpose | Bên nhận là ai, dùng dữ liệu để làm gì? |
| Fields/records | Mức tối thiểu nào được chuyển? |
| DSA/contract | Có giới hạn sử dụng, sharing tiếp, retention, return/delete không? |
| Subprocessors | Có chuyển tiếp hay xử lý ở bên thứ ba nữa không? |
| Security | Encryption, access, incident contact và audit? |
| Lifecycle | Có thông báo correction/deletion/expiry không? |
| Evidence | Bằng chứng nào chứng minh bên nhận đã xử lý? |
| Change | Khi hợp đồng kết thúc hoặc vendor đổi, ai kiểm tra bản sao? |

### 16.1. Ngoại lệ “vendor xử lý giúp” không thay trách nhiệm

Một vendor có thể là executor/custodian cho một bản sao nhưng lifecycle owner nội bộ vẫn cần **biết contract owner, cơ chế gửi yêu cầu và trạng thái xử lý** trong phạm vi tổ chức chịu trách nhiệm.

### 16.2. Không cho vendor nhận payload rộng để thuận tiện

Nếu vendor chỉ cần error code, việc chuyển toàn bộ ticket/email rồi yêu cầu “đừng xem” là không đủ. Owner phải phối hợp tạo **vendor-safe projection**, policy ở export gateway và evidence ở recipient.

### 16.3. Kết thúc hợp đồng

Cần đánh giá những bản export, backups, subprocessor copies và access tokens còn tồn. **Thu hồi link tải không đồng nghĩa thu hồi bản file đã tải**. Đánh dấu đã giải quyết từng mục theo chứng cứ thực tế và quyền hợp đồng.

## 17. Ownership transfer: khi team hoặc sản phẩm thay đổi

Một sự cố ownership thường xảy ra khi đổi team, hợp nhất hệ thống hoặc nhân viên rời tổ chức. Nhiều tổ chức cập nhật service owner trong dashboard nhưng không chuyển **retention, holds, vendor obligations và deletion backlog**.

### 17.1. Checklist chuyển giao

1. Danh sách asset/data product, purpose và classification.
2. Retention rules, triggers và effective versions.
3. Active holds và những hạn chế quyền.
4. Lineage, hệ thống/bản sao/vendor.
5. Deletion jobs, schedules, failures, open exceptions.
6. Backup/restore dependencies và DR owner.
7. Access controls, key management, secrets/credentials ownership.
8. Runbooks, SLOs, dashboards, alerting và escalation.
9. Incident history còn ảnh hưởng lifecycle.
10. Approval/authority boundaries.
11. Evidence manifests và audit contact.
12. Ngày bắt đầu/kết thúc quyền owner cũ và owner mới.

### 17.2. Tránh giai đoạn không ai chịu trách nhiệm

Thiết kế **effective-dated ownership** hoặc chuyển tiếp có xác nhận:

~~~text
ASSET booking/contact:
  lifecycle_owner_old = team-a
  lifecycle_owner_new = team-b
  handover_status = ACCEPTED
  effective_from = approved_time
  open_exceptions = [tracked refs]
  old_owner_access_revocation = scheduled_and_verified
~~~

Không nên cập nhật owner field trước rồi mới tìm người nhận trách nhiệm sau. **Ownership acceptance** cần minh bạch, có escalation nếu bị treo.

### 17.3. Decommissioning không xóa accountability

Khi đóng hệ thống cũ, cần quyết định: migrate dữ liệu nào, archive gì, delete gì, backup giữ ra sao, ai giữ khả năng giải mã và các vendor copy đi đâu. Đóng application deployment không đủ để tuyên bố đóng vòng đời dữ liệu.

## 18. Chính sách lifecycle owner dưới dạng YAML

Một policy **không chỉ ghi hạn lưu**, mà cần nối trách nhiệm, data scope, trigger, nghĩa vụ/hold, các bản sao và cách kiểm chứng. YAML sau là schema **minh họa cho học tập**, không phải cấu hình mặc định của Spring Boot hoặc một nền tảng data governance cụ thể.

~~~yaml
policy_id: BOOKING_CONTACT_LIFECYCLE_V1
module: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
state: APPROVED_EXAMPLE
policy_version: 1

asset:
  ref: booking/contact-records
  source_of_truth_ref: booking/appointments
  classification_ref: BOOKING_DATA_LABELS_V3
  categories:
    - PERSONAL_CONTACT_EMAIL
    - CUSTOMER_CONTACT_METADATA
  purpose_refs:
    - BOOKING_CONFIRMATION
    - VERIFIED_SUPPORT_CONTACT

ownership:
  accountable_lifecycle_owner_ref: team/data-governance
  business_data_owner_ref: team/booking-business
  technical_custodian_ref: team/booking-platform
  retention_approver_ref: role/retention-authority
  legal_hold_approver_ref: role/preservation-authority
  deletion_executor_ref: service/retention-executor
  backup_owner_ref: team/infrastructure
  external_copy_owner_ref: team/vendor-management
  escalation_owner_ref: team/security-governance
  on_missing_owner: RESTRICT_AND_ESCALATE
  ownership_transfer_requires_acceptance: true

retention:
  rule_ref: BOOKING_CONTACT_RETENTION_APPROVED_V2
  trigger_ref: VERIFIED_PURPOSE_END_EVENT
  require_verified_trigger: true
  require_current_policy: true
  require_hold_and_obligation_check: true
  on_ambiguous_trigger: BLOCK_DISPOSAL_AND_REVIEW
  on_other_approved_purpose: RETAIN_FOR_THAT_PURPOSE_ONLY
  after_business_use: RETENTION_ONLY

copy_registry:
  required: true
  copy_owners:
    - ref: booking-primary-db
      owner_ref: team/booking-platform
    - ref: notification-queue
      owner_ref: team/messaging
    - ref: analytics-staging
      owner_ref: team/analytics
    - ref: search-rag-index
      owner_ref: team/search-ai
    - ref: backup-snapshots
      owner_ref: team/infrastructure
    - ref: approved-notification-vendor
      owner_ref: team/vendor-management
  unknown_copy: REGISTER_RESTRICT_AND_REVIEW

disposal:
  approval_required_by_policy: true
  versioned_manifest_required: true
  current_state_recheck_before_execute: true
  idempotent_execution: true
  per_copy_result_required: true
  on_partial_failure: RETRY_AND_ESCALATE
  on_unknown_dependency: DO_NOT_DECLARE_VERIFIED
  audit_payloads: FORBIDDEN
  verification_required: true

backup_restore:
  backup_policy_ref: BOOKING_BACKUP_LIFECYCLE_V3
  restore_requires_current_deletion_ledger: true
  restore_requires_current_authorization: true
  preserve_valid_hold: true
  uncontrolled_backup_destruction: FORBIDDEN

sharing:
  recipient_registry_ref: APPROVED_RECIPIENTS_V2
  data_schedule_required: true
  vendor_deletion_followup_required: true
  unknown_subprocessor_copy: ESCALATE

audit:
  store_raw_personal_data: false
  store_raw_secrets: false
  store_asset_scope_ref: true
  store_policy_and_ownership_version: true
  store_outcomes_and_evidence_refs: true
  retention_policy_ref: LIFECYCLE_AUDIT_V2

review_triggers:
  - new_sensitive_field
  - new_processing_purpose
  - new_pipeline_or_copy
  - new_vendor_or_recipient
  - retention_or_hold_change
  - ownership_transfer
  - backup_restore_change
  - incident_or_policy_violation
~~~

### 18.1. Những gì YAML không tự chứng minh

Ngay cả khi file khai báo đầy đủ, còn phải xác minh ở runtime:

- Owner và approver thực sự còn nhận trách nhiệm.
- Trigger retention được tạo và tiêu thụ đúng.
- Quyền ACTIVE đã được hạn chế khi chuyển RETENTION_ONLY.
- Primary và downstream copies đều có executor.
- Backup/restore áp lại các quyết định mới.
- Vendor xác nhận/xử lý các bản nhận trước đây.
- Job hoàn tất trong phạm vi, không chỉ cron báo success.
- Các asset/fields mới không vượt khỏi registry.

**Policy as code phải được nối với enforcement, monitoring và evidence**, không trở thành tài liệu không ai thực hiện.

### 18.2. Những phiên bản cần phân biệt

| Version | Mục đích |
|---|---|
| Policy version | Quy tắc về purpose, retention và disposal |
| Ownership version | Ai accountable tại thời điểm quyết định |
| Source version | Trạng thái record/dataset thực |
| Copy manifest version | Bản sao/destination nào thuộc scope |
| Deletion execution version | Run đã thực hiện và retry |
| Evidence version | Kết quả đối soát/kiểm chứng |

Không dùng một trường chung `version=3` cho tất cả rồi suy đoán khi xảy ra lỗi.

## 19. SQL: metadata registry và truy vấn governance

Một mô hình metadata đơn giản với PostgreSQL:

~~~sql
CREATE TABLE governed_data_asset (
    asset_ref TEXT PRIMARY KEY,
    domain_ref TEXT NOT NULL,
    lifecycle_owner_ref TEXT NOT NULL,
    data_owner_ref TEXT NOT NULL,
    technical_custodian_ref TEXT NOT NULL,
    classification_ref TEXT NOT NULL,
    retention_policy_ref TEXT NOT NULL,
    state TEXT NOT NULL,
    asset_version BIGINT NOT NULL,
    policy_version INTEGER NOT NULL,
    last_reviewed_at TIMESTAMPTZ,
    updated_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE asset_copy_dependency (
    asset_ref TEXT NOT NULL REFERENCES governed_data_asset(asset_ref),
    copy_ref TEXT NOT NULL,
    copy_kind TEXT NOT NULL,
    technical_owner_ref TEXT NOT NULL,
    verification_state TEXT NOT NULL,
    last_verified_at TIMESTAMPTZ,
    PRIMARY KEY (asset_ref, copy_ref)
);

CREATE TABLE lifecycle_evidence_event (
    event_ref TEXT PRIMARY KEY,
    asset_ref TEXT NOT NULL REFERENCES governed_data_asset(asset_ref),
    from_state TEXT NOT NULL,
    to_state TEXT NOT NULL,
    policy_version INTEGER NOT NULL,
    source_version BIGINT NOT NULL,
    manifest_ref TEXT,
    approval_ref TEXT,
    decision_code TEXT NOT NULL,
    verification_state TEXT NOT NULL,
    occurred_at TIMESTAMPTZ NOT NULL
);
~~~

Các bảng này chỉ là **phác thảo schema**, chưa có toàn bộ constraints, audit controls, encryption/partitioning, per-record hold policy hoặc transactional outbox. Chúng không phải nơi lưu DEK plaintext, email thật hay nội dung file trong một event log.

### 19.1. Phát hiện asset chưa có review theo chính sách

~~~sql
SELECT
    asset_ref,
    lifecycle_owner_ref,
    state,
    last_reviewed_at
FROM governed_data_asset
WHERE last_reviewed_at IS NULL
   OR last_reviewed_at < :approved_review_cutoff
ORDER BY last_reviewed_at NULLS FIRST;
~~~

Tham số `approved_review_cutoff` phải từ policy. Kết quả là **danh sách cần review**, không phải tập dữ liệu tự động đủ điều kiện xóa.

### 19.2. Bản sao chưa đủ chứng cứ

~~~sql
SELECT
    asset_ref,
    copy_ref,
    copy_kind,
    technical_owner_ref,
    verification_state
FROM asset_copy_dependency
WHERE verification_state IN ('UNKNOWN', 'PARTIAL', 'OWNER_MISSING')
ORDER BY asset_ref, copy_ref;
~~~

Đây chỉ là các bản **đã được inventory**. Nếu pipeline tạo bản mới mà không đăng ký thì query vẫn không phát hiện; lifecycle owner cần kiểm tra data catalog, deployment changes và actual sink.

### 19.3. Báo cáo backlog theo owner

~~~sql
SELECT
    lifecycle_owner_ref,
    state,
    COUNT(*) AS asset_count
FROM governed_data_asset
GROUP BY lifecycle_owner_ref, state
ORDER BY lifecycle_owner_ref, state;
~~~

Một owner quản nhiều asset RETENTION_ONLY chưa chắc làm sai: có thể tồn nghĩa vụ lưu. Phải phân tích **điều kiện và evidence**, không chấm điểm bằng trạng thái thô.

### 19.4. Câu SQL xóa sai

~~~sql
-- PHẢN VÍ DỤ: không chạy để áp retention.
DELETE FROM appointments
WHERE created_at < :arbitrary_cutoff;
~~~

Vấn đề: `created_at` có thể không phải approved trigger, record còn ACTIVE hoặc có hold; thao tác không tính tenant/scope/dependencies và không có evidence. Cần **approved manifest, verified trigger, hold check, source version và execution owner** trước khi quyết định xóa.

## 20. Pseudocode: review điều kiện chuyển vòng đời

~~~text
reviewLifecycle(assetRef, recordScope, targetState):
    actor = trustedServiceIdentity()
    asset = catalog.requireVerifiedAsset(assetRef)
    owner = ownershipRegistry.requireEffectiveOwner(assetRef)
    policy = retentionRegistry.requireApprovedPolicy(asset.retentionRef)

    if not authorization.canReview(actor, asset, recordScope):
        return DENY("UNAUTHORIZED_REVIEW")

    if owner is missing or policy is missing:
        return REVIEW("MISSING_OWNER_OR_POLICY")

    source = sourceRegistry.getVerifiedState(assetRef, recordScope)
    if source is missing or source.retentionTriggerUnknown:
        return REVIEW("UNVERIFIED_TRIGGER")

    if purposeRegistry.hasCurrentApprovedPurpose(asset, recordScope):
        return KEEP_ACCORDING_TO_PURPOSE

    hold = holdRegistry.checkCurrentScope(assetRef, recordScope)
    if hold.active or hold.unknown:
        return RESTRICT_AND_REVIEW("HOLD_OR_OBLIGATION")

    eligibility = policyEngine.evaluateCurrent(
        policy, source, recordScope, trustedClock.now()
    )
    if eligibility != ELIGIBLE:
        return eligibility

    copies = lineageRegistry.requireCompleteDependencies(
        assetRef, recordScope
    )
    if copies.incomplete:
        return REVIEW("COPY_COVERAGE_GAP")

    manifest = createVersionedDisposalManifest(
        assetRef,
        recordScope,
        sourceVersion = source.version,
        policyVersion = policy.version,
        ownershipVersion = owner.version,
        dependencyRefs = copies.refs
    )

    auditMetadataOnly(manifest)
    return submitForAuthorizedExecution(manifest)
~~~

**Pseudocode không phải code production**. Nó cố ý chưa tự xóa dữ liệu tại bước review; còn cần approval, execution authorization, concurrency guards và verification.

### 20.1. Tại sao không tin data từ client?

Một người dùng có thể tự chọn `retentionExpired=true` hoặc `classification=PUBLIC`. Các trường này **không thể thay source of truth** từ policy registry, hold registry và verified business state. Không cho client chỉ định tenant/record scope tùy ý rồi dùng quyền executor để xóa toàn bộ.

### 20.2. Trigger không đồng nhất giữa các hồ sơ

- Booking không thành công, booking đã hoàn tất và booking đang tranh chấp có thể có điều kiện khác nhau.
- Ticket đóng chưa chắc hết mọi nghĩa vụ; có thể có hold hoặc yêu cầu hỗ trợ tiếp.
- Source event có thể tới muộn hoặc bị replay.
- Thay đổi policy có thể đòi đánh giá lại dữ liệu cũ, không tự thay đổi mọi mốc một cách mù.

Lifecycle owner cần kiểm soát **semantic của trigger**, không chỉ lập lịch cron.

## 21. Pseudocode: disposal coordinator idempotent

~~~text
executeDisposal(manifestRef):
    manifest = manifestRegistry.requireApproved(manifestRef)
    assertTrustedExecutorAndAuthorizedScope(manifest)

    if manifest.status == VERIFIED:
        return ALREADY_VERIFIED

    currentSource = sourceRegistry.getCurrentVersion(
        manifest.assetRef, manifest.recordScope
    )
    if currentSource != manifest.expectedSourceVersion:
        return BLOCK_AND_REEVALUATE("SOURCE_CHANGED")

    currentHold = holdRegistry.checkCurrentScope(
        manifest.assetRef, manifest.recordScope
    )
    if currentHold.active or currentHold.unknown:
        return BLOCK_AND_REVIEW("HOLD_STATUS_CHANGED")

    results = []
    for copy in manifest.approvedCopyDependencies:
        if copy.executorMissing:
            results.add(UNKNOWN_OWNER)
            continue

        response = sendScopedIdempotentCommand(
            copy.executorRef,
            manifest.scope,
            manifest.action,
            manifest.idempotencyKeyFor(copy)
        )
        results.add(verifyCopyOutcome(copy, response))

    evidenceStore.recordMetadataOnly(manifestRef, results)

    if results.allVerifiedForApprovedScope:
        ownerReview.signOff(manifestRef)
        return VERIFIED

    if results.anyFailed:
        scheduleBoundedRetryAndEscalation(manifestRef)
        return PARTIAL

    return UNKNOWN_PENDING_RECONCILIATION
~~~

### 21.1. Retry không được mở rộng scope

Lệnh retry cần **idempotency key gắn manifest, operation và copy**, tránh:

- Xóa nhầm record mới có ID trùng.
- Chạy lại job với policy cũ.
- Mở rộng recipient bằng một event bị replay.
- Đếm nhiều lần cùng một outcome.
- Tạo hàng loạt bản export để làm chứng cứ.

Một job trả HTTP 200 hoặc “accepted” chưa chứng minh backup/index/vendor đã xử lý.

### 21.2. Tách trách nhiệm khỏi quyền thực thi

Lifecycle owner có thể xem status, yêu cầu review, điều phối và ký nhận evidence theo role; **chỉ executor** có thẩm quyền giới hạn được chạy disposal thực. Những lệnh hủy không thể đảo ngược còn có thể cần phê duyệt độc lập tùy data class và risk.

## 22. Java/Spring Boot: tách review khỏi execution

Ví dụ Java tập trung vào **quyền, scope và status**, dùng interface giả định, chưa phải ứng dụng đầy đủ.

~~~java
@Service
public final class LifecycleReviewService {
    private final AssetCatalog assets;
    private final OwnershipRegistry owners;
    private final HoldRegistry holds;
    private final RetentionPolicyRegistry policies;
    private final ReviewRequestRepository requests;

    public LifecycleReviewService(
            AssetCatalog assets,
            OwnershipRegistry owners,
            HoldRegistry holds,
            RetentionPolicyRegistry policies,
            ReviewRequestRepository requests) {
        this.assets = assets;
        this.owners = owners;
        this.holds = holds;
        this.policies = policies;
        this.requests = requests;
    }

    @PreAuthorize("hasAuthority('lifecycle:review:request')")
    public ReviewResult requestReview(
            Authentication principal,
            String assetRef,
            String approvedScopeRef) {

        VerifiedActor actor = VerifiedActor.from(principal);
        VerifiedAsset asset = assets.requireVisibleInScope(
                actor, assetRef, approvedScopeRef);

        EffectiveOwner owner = owners.requireCurrent(assetRef);
        if (!owner.canCoordinate(actor)) {
            throw new AccessDeniedException("WRONG_LIFECYCLE_OWNER");
        }

        ApprovedRetentionPolicy rule =
                policies.requireCurrent(asset.retentionPolicyRef());

        HoldCheck hold = holds.checkVerified(
                assetRef, approvedScopeRef);

        if (!hold.isVerified() || hold.isActive()) {
            return ReviewResult.pending("HOLD_REVIEW_REQUIRED");
        }

        // Không xóa dữ liệu trong endpoint review.
        return requests.createVersionedReview(
                actor.safeRef(),
                asset.safeRef(),
                approvedScopeRef,
                asset.currentVersion(),
                owner.assignmentVersion(),
                rule.version()
        );
    }
}
~~~

Các thành phần là **interface minh họa**. Production cần actual authentication/authorization, hold recheck ở executor, data/tenant scope, transactional outbox hoặc tương đương, retries, approval và evidence. `owner.canCoordinate` **không phải quyền tự xóa**.

### 22.1. Định hình API theo quyền khác nhau

~~~text
POST /lifecycle/assets/{assetRef}/reviews
  -> owner/reviewer tạo yêu cầu

POST /lifecycle/reviews/{reviewRef}/approve
  -> authority duyệt scope theo policy

POST /lifecycle/manifests/{manifestRef}/execute
  -> trusted executor; không cấp cho mọi owner

GET /lifecycle/manifests/{manifestRef}
  -> owner/auditor được phép đọc metadata

POST /lifecycle/assets/{assetRef}/handover
  -> owner mới chấp nhận chuyển giao
~~~

Không sử dụng user-supplied ownerRef hoặc tenantId để mở quyền. API cũng cần kiểm tra version và current policy ở server.

## 23. Audit/evidence: không biến sự kiện thành kho dữ liệu nhạy cảm

Một event có thể ghi:

~~~json
{
  "eventName": "lifecycle_disposal_review",
  "eventTime": "2026-11-30T08:30:00Z",
  "assetRef": "booking/contact-records",
  "scopeRef": "closed-bookings-demo-batch",
  "ownerRef": "team/data-governance",
  "policyRef": "BOOKING_CONTACT_RETENTION_APPROVED_V2",
  "policyVersion": 3,
  "sourceVersion": 12,
  "holdCheck": "VERIFIED_NO_ACTIVE_HOLD",
  "manifestRef": "manifest-demo-42",
  "copyCoverage": {
    "expected": 6,
    "verified": 4,
    "partial": 1,
    "unknown": 1
  },
  "result": "PARTIAL",
  "nextAction": "RECONCILE_MISSING_COPIES"
}
~~~

Nếu mới **4/6 dependencies được kiểm chứng**, không được ghi **VERIFIED** chỉ vì primary đã hoàn tất. Các references vẫn có thể là dữ liệu nhạy cảm/có khả năng liên kết nên cần quyền và retention riêng.

### 23.1. Các trạng thái evidence nên phân biệt

- **REQUESTED:** đã yêu cầu.
- **APPROVED:** có quyết định được phê duyệt cho scope.
- **EXECUTED_PRIMARY:** thao tác chính chạy thành công.
- **COPY_PENDING:** đang chờ downstream.
- **VENDOR_ACKNOWLEDGED:** bên nhận xác nhận đã nhận yêu cầu, chưa chứng minh xóa.
- **VERIFIED:** đủ chứng cứ theo scope đã xác định.
- **PARTIAL/FAILED/UNKNOWN:** còn thiếu, lỗi hoặc không thể xác minh.
- **BLOCKED_BY_HOLD:** nghĩa vụ giữ hiện hành.
- **EXCEPTION_REVIEW:** cần quyết định theo thẩm quyền.

Không gửi raw email, full document, access token hoặc key material vào audit event để “làm chứng cứ”.

## 24. KPI và SLO cho lifecycle owner

| Chỉ số | Ý nghĩa | Cảnh báo khi diễn giải |
|---|---|---|
| Asset có accountable owner | Không có data product “vô chủ” | Owner phải còn hoạt động, nhận trách nhiệm |
| Tỷ lệ có retention/purpose policy | Rule coverage | Config không chứng minh thực thi |
| Classification completeness | Nhãn/category đúng | Unknown không tự là PUBLIC |
| Source lineage coverage | Biết nguồn và downstream | Bản sao chưa inventory có thể bị bỏ sót |
| Số retention trigger chưa xác minh | Độ tin cậy mốc bắt đầu | Không tự xóa theo created_at |
| Eligible deletion backlog | Lượng thật sự đủ điều kiện còn chờ | Phân biệt hold hợp lệ |
| Verified disposal rate | Có chứng cứ hoàn tất trong scope | Primary-only không đồng nghĩa đủ |
| Partial/unknown copy backlog | Khoảng trống cần xử lý | Có owner/escalation không? |
| Hold review freshness | Hold có thẩm quyền và review | Không tự bỏ hold vì KPI |
| Backup restore policy tests | Khả năng áp lại deletion/ACL | Có thử thực hay chỉ tài liệu? |
| Vendor copy evidence | Trách nhiệm downstream | Attestation có mức chứng cứ riêng |
| Handover completeness | Chuyển đội không mất nghĩa vụ | Có acceptance và pending items? |
| Exceptions with expiry/reviewer | Không có ngoại lệ bị quên | Xem mức rủi ro |
| Retention-only access violations | Data bị dùng ngoài scope | Không nhầm quyền decrypt với quyền use |
| Data field minimization adoption | Field không cần được bỏ ở producer | Schema drift có kiểm soát? |
| Audit data minimization | Không lưu PII thừa trong evidence | Log có raw payload hay không |
| Restore recontamination events | Snapshot làm hồi sinh dữ liệu | Áp lại ledger/policy |

### 24.1. Không chạy theo số lượng xóa

Một KPI “xóa toàn bộ record quá N ngày” sẽ tạo rủi ro nếu N không phải policy thật, hoặc còn hold/mục đích khác. **Số lượng xóa không chứng minh tính hợp lệ của từng quyết định**. Dùng metrics theo cohort đủ điều kiện và từng trạng thái evidence.

### 24.2. Review theo rủi ro

Một SECRET dataset có nhiều vendors và long-lived backups cần mức chú ý khác một aggregate không còn định danh. Cần đánh giá chất lượng sở hữu theo rủi ro và độ phức tạp; không xếp hạng cá nhân bằng raw numbers.

## 25. Quyền của lifecycle owner: đủ quản trị, không phải super-admin

| Permission minh họa | Role/phạm vi | Nguyên tắc |
|---|---|---|
| `lifecycle:asset:read_metadata` | Owner/steward/auditor | Không tự cấp quyền đọc plaintext |
| `lifecycle:review:request` | Owner theo asset | Chỉ gửi yêu cầu, chưa xóa |
| `lifecycle:policy:propose` | Data owner/lifecycle owner | Cần approver theo charter |
| `lifecycle:retention:approve` | Authority được chỉ định | Quyết định theo policy |
| `lifecycle:hold:manage` | Preservation authority | Case và record scope cụ thể |
| `lifecycle:deletion:execute` | Workload executor | Chỉ manifest hợp lệ và còn hiệu lực |
| `lifecycle:deletion:verify` | Reviewer/custodian | Đủ chứng cứ, tránh self-certification |
| `lifecycle:handover:accept` | Owner mới | Có effective date/version |
| `lifecycle:exception:review` | Role có thẩm quyền | Có expiry/escalation |
| `lifecycle:evidence:read` | Owner/auditor | Audit metadata, retention riêng |

Chỉ có trách nhiệm accountablity **không phải lý do cấp quyền** decrypt mọi dữ liệu hoặc delete mọi nguồn.

## 26. Multi-tenant: owner phải giới hạn từng scope

Một retention job xử lý nhiều tenant cần:

- Source tenant/record association được xác minh server-side.
- Ownership/policy theo asset và các nghĩa vụ riêng nếu có.
- Hold và state hiện hành theo từng scope.
- Phân quyền executor không vượt manifest.
- Log và evidence không tiết lộ dữ liệu tenant khác.
- Dữ liệu aggregate dùng chung có lifecycle riêng.
- Deletion request từ tenant không mặc định hủy toàn bộ security audit records có nghĩa vụ khác.
- Các job retry không tự áp policy của tenant A cho tenant B.

### 26.1. Phản ví dụ bulk SQL

~~~sql
-- KHÔNG DÙNG cho xoá vì status=CLOSED chưa đủ retention eligibility.
DELETE FROM support_tickets
WHERE status = 'CLOSED';
~~~

Ngoài thiếu trigger/hold, query bỏ tenant, purpose, source version, downstream và evidence. Lifecycle owner cần phối hợp triển khai **scope-bound and versioned decisions** thay vì chỉ bổ sung một điều kiện ngày.

## 27. Runbook: các sự cố lifecycle thường gặp

### 27.1. Primary xóa nhưng RAG/search vẫn trả email

1. Hạn chế truy vấn bản dẫn xuất đang sai quyền.
2. Xác định source asset/version và index/chunk IDs theo lineage.
3. Kiểm tra deletion event, consumer lag, DLQ và cache.
4. Giao search/AI owner reprocess/purge theo manifest.
5. Verify negative retrieval trên dữ liệu canary phù hợp.
6. Kiểm tra restore/reindex có thể tái tạo dữ liệu cũ không.
7. Ghi `PARTIAL` tới khi xử lý bản dẫn xuất trong scope có chứng cứ.
8. Cập nhật runbook và detection alerts.

### 27.2. Owner rời nhóm, không ai review retention

1. Ghi `OWNER_MISSING`, giới hạn thao tác mở rộng rủi ro.
2. Escalate tới sponsor/data owner.
3. Bổ nhiệm owner mới và handover có acceptance.
4. Chuyển giao policy, holds, vendor/backup dependencies, open incidents.
5. Cập nhật alert destinations và review cadence.
6. Thu hồi quyền không còn hợp lệ của owner cũ.
7. Không tự xóa/giữ vô hạn chỉ vì ownership bị thiếu.

### 27.3. DR restore làm hồi sinh dữ liệu đã xóa

1. Cách ly restore, chưa mở public/API.
2. Lấy current deletion/correction/permission ledger.
3. Áp lại các quyết định theo source of truth và policy.
4. Rebuild/reconcile cache, search index, BI khi cần.
5. Test quyền, retention-only restrictions và canary.
6. Kiểm chứng backup/key/restore consistency.
7. Chỉ mở phục vụ sau approval.
8. Cập nhật DR procedures và audit.

### 27.4. Vendor không xác nhận xóa bản sao

1. Ghi `VENDOR_PENDING/UNKNOWN` chứ không phải VERIFIED.
2. Xác định transfer IDs, scope, data schedule và subprocessors.
3. Giao contract owner tiếp tục theo thỏa thuận.
4. Hạn chế transfer mới nếu rủi ro và thẩm quyền cho phép.
5. Nhờ privacy/legal đánh giá nghĩa vụ/tác động theo bối cảnh.
6. Yêu cầu evidence/attestation và ghi mức độ đáng tin.
7. Đưa vào exception backlog nếu chưa thể xác minh.
8. Review vendor lifecycle design khi đóng issue.

### 27.5. Retention trigger sai dẫn tới xóa sớm

1. Dừng job và retries.
2. Giữ audit metadata, khoanh vùng cohort affected.
3. Kiểm tra nghĩa vụ/khả năng restore theo thẩm quyền.
4. Khôi phục nếu được phép, cần thiết và có phương án an toàn.
5. Sửa trigger semantics và điều kiện eligibility.
6. Test case còn ACTIVE, hold active, purpose thay đổi.
7. Cập nhật approval, code, policy, canary test.
8. Ghi postmortem và closure đúng evidence.

**Nguyên tắc chung:** lifecycle owner điều phối việc xác minh **kết quả thật và các phụ thuộc**, không thay thế quyền kỹ thuật của mọi system owner, cũng không biến UNKNOWN thành VERIFIED để đóng báo cáo.

## 28. Bộ kiểm thử Lifecycle owner theo vòng đời thực tế

Một bài kiểm thử đúng không chỉ hỏi **job đã chạy chưa** mà phải xác minh **owner có thẩm quyền, lifecycle state hợp lệ, policy/hold đúng và mọi copy trong scope được xử lý đúng**.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| T01 | Asset mới không có owner | RESTRICT/REVIEW, không tự coi hợp lệ |
| T02 | Owner reference trỏ người đã rời công ty | Escalate và yêu cầu reassignment |
| T03 | Owner cũ và mới cùng thao tác trong thời gian handover | Áp effective version và scope |
| T04 | Ownership transfer chưa có acceptance | Không tự hoàn tất chuyển giao |
| T05 | Nhân viên không thuộc team đòi review asset | Deny |
| T06 | Owner có quyền metadata nhưng thử đọc raw PII | Không tự có quyền |
| T07 | Lifecycle owner gọi deletion executor trực tiếp không có manifest | Deny |
| T08 | User tự gửi `lifecycleOwnerRef` giả | Không tin dữ liệu client |
| T09 | Policy chưa được phê duyệt | Không dùng để xóa production |
| T10 | Mục đích xử lý mới chưa review | Không tự mở quyền/retention |
| T11 | API thêm field `alternateEmail` | Inventory/category/purpose review được kích hoạt |
| T12 | Một pipeline mới tạo BI raw copy | Copy owner/retention/lineage phải đăng ký |
| T13 | Dữ liệu nhãn UNKNOWN | Không tự coi PUBLIC |
| T14 | Masking email một phần | Không tự đánh dấu output anonymous |
| T15 | HMAC token được tạo | Có key/purpose/retention/lineage policy |
| T16 | Aggregate nhóm quá nhỏ | Đánh giá rủi ro suy luận trước chia sẻ |
| T17 | Ticket CLOSED nhưng còn purpose khác | Không đủ điều kiện disposal |
| T18 | Retention trigger dùng `created_at` sai | Test fail; đúng event phải được xác minh |
| T19 | Record chưa có trigger event | Không suy đoán hạn |
| T20 | Trigger event đến muộn/replay | Idempotency và state nhất quán |
| T21 | Case đóng rồi mở lại | Quyết định cũ bị re-evaluate |
| T22 | Retention policy thay khi job đang chạy | Executor recheck version |
| T23 | Active legal hold theo record | Chặn disposal và bảo vệ access |
| T24 | Hold status UNKNOWN do registry lỗi | Không tự xóa |
| T25 | Hold đã release nhưng còn obligation khác | Vẫn không xóa khi chưa đủ điều kiện |
| T26 | Hold có phạm vi hẹp | Không mặc định mở quyền mọi hồ sơ |
| T27 | Dữ liệu chuyển RETENTION_ONLY | Giới hạn processing purpose |
| T28 | Actor cũ dùng dữ liệu archive cho marketing | Deny |
| T29 | Archive giữ file không có TTL/owner | Review/exception, không tính verified |
| T30 | Data eligibility chỉ theo age | Test phát hiện thiếu policy/state |
| T31 | Bulk job dùng tenant do client gửi | Chặn cross-tenant |
| T32 | Manifest record scope sai | Deny và không chạy deletion |
| T33 | Manifest còn source version cũ | Block/re-evaluate |
| T34 | Deletion job retry sau timeout | Idempotent, không xóa vượt scope |
| T35 | Deletion job chạy song song | Không nhân đôi/hỏng state |
| T36 | Primary DB đã xóa | Chỉ ghi primary outcome, không tự complete |
| T37 | Cache còn record | PARTIAL cho tới khi xử lý đúng |
| T38 | Kafka DLQ còn payload | Có xử lý theo event/retention policy |
| T39 | CDC replays record sau xóa | Không hồi sinh dữ liệu trái quyền |
| T40 | Search index còn chunks | Reindex/purge và xác minh |
| T41 | OCR/embeddings đã tạo | Có lineage và disposal evaluation |
| T42 | AI provider cache chưa có evidence | UNKNOWN/REVIEW, không claim deleted |
| T43 | BI raw staging giữ email ngoài purpose | Review và xử lý theo policy |
| T44 | Vendor nhận yêu cầu xóa | `ACKNOWLEDGED`, chưa tự là VERIFIED |
| T45 | Vendor chưa báo subprocessor copy | GAP cần review |
| T46 | File export từng tải về | Không coi thu hồi link = thu hồi file |
| T47 | Backup chứa bản dữ liệu cũ | Kiểm tra backup policy và restore safeguards |
| T48 | Xóa key trước khi phục hồi backup còn bắt buộc | Chặn theo dependency review |
| T49 | Restore snapshot trước deletion | Reapply deletion/current ACL trước phục vụ |
| T50 | Restore làm hồi sinh tài liệu đã xóa | Test fail và remediate |
| T51 | Test/staging dùng bản production không được duyệt | Phát hiện và chuyển xử lý |
| T52 | Dữ liệu log chứa raw PII dù primary đã xóa | Có remediation/retention riêng |
| T53 | Một copy không có owner | Không đánh dấu full coverage |
| T54 | Executor trả 200 nhưng verify thất bại | PARTIAL/FAILED |
| T55 | Bảng audit chứa raw email | Test fail và giảm dữ liệu audit |
| T56 | Policy engine unavailable | Không tự fail-open với disposal nhạy cảm |
| T57 | Owner mới chưa nhận runbook và backlog | Handover incomplete |
| T58 | Handover làm mất alert route | Monitoring test phát hiện |
| T59 | Decommission application nhưng object storage còn dữ liệu | Chưa close lifecycle |
| T60 | Đổi vendor hoặc DSA | Review recipient/retention/return obligations |
| T61 | Người dùng yêu cầu xóa nhưng có nghĩa vụ còn hiệu lực | Review scope/obligations; không hủy bừa |
| T62 | Một mục đích hết nhưng mục đích khác còn | Không cho dùng theo mục đích đã hết |
| T63 | Actor có role owner giả mạo qua request | Verified IdP/ownership registry bắt lỗi |
| T64 | Deletion logs để lộ danh sách record IDs nhạy cảm | Audit minimization phát hiện |
| T65 | Chưa xác minh copy outside production | UNKNOWN thay vì VERIFED |
| T66 | Cập nhật classification không propagate tới event | Downstream contract test fail |
| T67 | Owner mới có quyền delete mọi tenant | Least privilege review fail |
| T68 | Data quality correction tạo bản ETL mới | Data map/retention được cập nhật |
| T69 | SLO deletion vượt hạn vì vendor pending | Alert/escalation với root cause |
| T70 | Backup job tự tạo bản mới sau data deletion | Recontamination test phát hiện |
| T71 | Password/key lifecycle thay đổi | Check khả năng decrypt dữ liệu bắt buộc lưu |
| T72 | Approval/hold release hết hiệu lực | Không dựa vào cached authorization |
| T73 | Evidence chỉ có số rows affected | Không đủ chứng minh end-to-end |
| T74 | Anonymized output vẫn liên kết cá nhân qua context | Không tự hạ classification |
| T75 | Dữ liệu không còn purpose nhưng vẫn trong notification retry | Review queue/TTL/deletion |
| T76 | Data asset split/merge giữa teams | Mapping owner/policy cho output và upstream |
| T77 | Emergency incident preservation | Phân biệt incident hold và quyền processing |
| T78 | Bulk review có data subject identifiers | Không log raw list ngoài scope |
| T79 | Một test pass trên DB nhưng chưa test vendor | Chỉ PASS theo phạm vi, không toàn hệ thống |
| T80 | Source mới từ SDK chưa được inventory | Không tự gắn owner/retention mặc định |

### 28.1. Phân biệt test cấp độ

**Unit tests:** state machine, eligibility rule, hold precedence, policy/version resolution.

**Integration tests:** source event → manifest → executor → status/evidence, và identity/record-scope authorization.

**End-to-end tests:** test thật ở primary, cache, index, queue, BI, backup restore, vendor test sink khi có thể.

**Governance tests:** lifecycle owner còn hoạt động, handover, approval chain, exception review, evidence retention.

**Negative tests:** attempt xóa sai tenant, dùng approval cũ, bỏ qua hold, vượt manifest hoặc claim complete từ status mơ hồ.

### 28.2. Dùng fixture giả lập

Không xuất danh sách khách hàng thật vào file test hoặc ticket chỉ để kiểm chứng deletion. Dùng **synthetic IDs, email theo miền ví dụ, data subject giả và downstream test endpoints**. Với dữ liệu production nếu audit bắt buộc, cần quyền, scope và bảo vệ phù hợp; ưu tiên metadata, aggregate và test canary.

### 28.3. Kết quả PASS phải có phạm vi

Ví dụ:

~~~text
Test: T40
Asset: booking/support-ticket-demo
Scope: search-index test tenant
Policy version: 3
Action: source deletion event -> remove index chunks
Evidence: source reference no longer retrievable by authorized test query
Status: VERIFIED_FOR_TEST_INDEX_ONLY
Limitations: vendor copies and backups not tested
~~~

Không đổi **VERIFIED_FOR_TEST_INDEX_ONLY** thành **VERIFIED_ALL_COPIES** trong báo cáo tổng hợp.

## 29. Tình huống xuyên suốt: Lifecycle owner của dữ liệu liên hệ đặt lịch

**Bối cảnh giả định:** Nền tảng có Spring Boot API, PostgreSQL, Redis, Kafka, BI, object storage, notification vendor, full-text search, RAG chatbot và backup/DR. Tập dữ liệu **booking/contact** chứa email để xác nhận lịch và xử lý ticket hỗ trợ. Nhãn là **CONFIDENTIAL / PERSONAL_CONTACT_EMAIL** theo taxonomy giả định.

### 29.1. Tổ chức đã thiết kế owner nhưng vẫn có khoảng trống

Trước khi cải tiến:

- Data owner là booking business team.
- Service owner là engineering.
- Privacy review retention đã thực hiện.
- Cron dọn một số row cũ trong DB.
- Kafka DLQ không có retention owner.
- RAG index không gắn source deletion event.
- BI raw staging giữ email nhưng chỉ cần count.
- Vendor có contract nhưng chưa có cơ chế xóa bản đã export.
- Backup restore chưa áp lại deletion ledger.
- Khi nhân viên phụ trách nghỉ việc, không có owner nhận backlog.

**Vấn đề cốt lõi:** có nhiều người chịu trách nhiệm cục bộ, nhưng thiếu một accountable lifecycle owner điều phối **chuỗi trạng thái và các bản sao**.

### 29.2. Thiết kế lại ownership

| Thành phần | Accountable / Responsible theo mô hình |
|---|---|
| Data product booking/contact | Lifecycle owner accountable về workflow |
| Purpose, allowed uses | Data owner quyết định theo thẩm quyền |
| Classification | Data owner + security + steward review |
| Retention rule | Retention authority/pháp lý tùy tổ chức phê duyệt |
| Primary deletion | Booking team executor |
| Redis/Kafka | Platform/messaging executors |
| BI staging/aggregate | Analytics custodian |
| Search/RAG | Search/AI team executor |
| Backup/restore | Infrastructure/DR owner |
| Vendor copies | Vendor contract owner |
| Evidence and escalation | Lifecycle owner điều phối, auditor kiểm tra độc lập |

### 29.3. Phân loại bản sao theo purpose

| Bản dữ liệu | Dữ liệu nên chứa | Tình trạng vòng đời |
|---|---|---|
| Notification delivery payload | Email đúng người nhận + chi tiết cần để gửi | Short-lived theo workflow |
| Appointment summary | ID tham chiếu, thời gian, trạng thái | Theo purpose hiển thị đã duyệt |
| BI monthly count | Tháng và số lượng | Aggregate, review khả năng suy luận |
| SRE telemetry | Error code, route template, latency | Không raw email |
| Vendor diagnostic report | Error code/service version | Chỉ fields trong data schedule |
| Support case | Nội dung cần giải quyết case | Retention theo trigger/hold |
| RAG searchable chunk | Nội dung đã giảm PII, ACL/lineage | Reindex khi source đổi/xóa |
| Backup snapshot | Dữ liệu theo DR policy | Restore safeguards và hạn lưu riêng |

### 29.4. Một chu trình deletion hoàn chỉnh

Giả sử case đã kết thúc và đến điều kiện xem xét xử lý:

1. Lifecycle owner xác nhận asset ownership và scope.
2. Data owner/policy authority xác nhận purpose/retention rule.
3. Source state có verified event/trigger.
4. Hold/other obligation check không có blocker.
5. Hệ thống lập manifest gồm primary, Redis, Kafka, BI, search, vendor và backup policy.
6. Executors xử lý theo quyền của mình; không phát raw payload ra audit.
7. Các hệ thống gửi per-copy outcomes.
8. Search báo đã purged; BI báo xóa raw staging; primary báo completed.
9. Vendor mới xác nhận nhận yêu cầu, chưa có đủ evidence.
10. Manifest giữ **PARTIAL**, lifecycle owner escalation theo contract.
11. Sau khi các conditions/evidence trong scope đã đủ, reviewer đóng VERIFIED.
12. Restore tests tiếp tục đảm bảo snapshot cũ không tái mở dữ liệu trái policy.

**Bước 10 là điểm quan trọng:** Owner không đổi trạng thái chỉ để dashboard xanh.

### 29.5. Kịch bản ownership transfer giữa hai nhóm

Một product chuyển từ Team A sang Team B. Handover packet phải gồm asset inventory, copy map, retention/hold policies, manifest pending, vendor contract, DR plan và alerts. Team B **accept** trên registry; Team A bị thu hồi quyền không còn hợp lệ; audit lưu effective ownership. Không có acceptance thì phải escalation thay vì ghi owner mới một cách hình thức.

## 30. Những sai lầm phổ biến của Lifecycle owner

1. **Ghi owner trên giấy nhưng không có phạm vi hay escalation.**
2. **Nhầm data owner với DBA và giao toàn bộ deletion cho DBA.**
3. **Coi trách nhiệm giải trình là quyền truy cập mọi plaintext.**
4. **Đặt retention bằng một con số áp cho mọi dữ liệu.**
5. **Không xác định event bắt đầu tính retention.**
6. **Dùng ngày tạo khi chính sách dựa trên ngày đóng.**
7. **Không xem purpose khác còn hiệu lực trước deletion.**
8. **Bỏ qua legal hold vì job đến hạn.**
9. **Giữ dữ liệu retention-only nhưng tiếp tục dùng cho marketing/AI.**
10. **Không có owner cho queue, DLQ và cache.**
11. **Chỉ inventory primary database, bỏ logs/BI/exports.**
12. **Quên OCR/chunks/embeddings và AI cache.**
13. **Cho rằng encryption hoặc key rotation là deletion.**
14. **Cho rằng masking một phần làm dữ liệu ẩn danh.**
15. **Không phân loại lại derived data theo nội dung thật.**
16. **Để downstream tự suy ra retention từ source mà không có contract.**
17. **Không kiểm soát snapshot/backup key dependencies.**
18. **Đóng hệ thống nhưng để object storage/archive tồn không owner.**
19. **Tự disable backup/key khi chưa kiểm tra DR/hold.**
20. **Tin job SUCCESS = mọi bản sao đã xử lý.**
21. **Đếm rows affected = VERIFIED end-to-end.**
22. **Bỏ qua vendor/subprocessors và file đã tải.**
23. **Tin thu hồi shared link là xóa mọi bản recipient.**
24. **Không ghi trạng thái PARTIAL/UNKNOWN khi thiếu evidence.**
25. **Gửi raw email/record dump vào audit để “chứng minh”.**
26. **Không có cơ chế idempotency khi executor retry.**
27. **Không recheck source version trước thao tác không thể đảo.**
28. **Chạy bulk DELETE dựa vào tenant ID client tự khai.**
29. **Không tách quyền review, approve, execute và verify.**
30. **Dùng service account có quyền xóa mọi tài sản.**
31. **Không kiểm thử restore làm tái xuất hiện dữ liệu.**
32. **Không chuyển giao holds, backlog, alerts khi owner đổi.**
33. **Owner nghỉ việc nhưng registry vẫn gán họ và mọi job tiếp tục.**
34. **Không có owner cho data product aggregate nhiều nguồn.**
35. **Thêm field/SDK/BI export mà không review lifecycle.**
36. **KPI chỉ đo số row đã xóa, bỏ qua dữ liệu bị giữ thừa.**
37. **So sánh owner theo volume mà không xét data risk.**
38. **Một ngoại lệ retention không có thời hạn và reviewer.**
39. **Cho rằng vendor đã xử lý chỉ vì trả lời đã nhận yêu cầu.**
40. **Tự tuyên bố hoàn tất dù scope kiểm tra chỉ gồm test DB.**
41. **Không phân quyền metadata inventory và evidence.**
42. **Xóa record quá sớm vì sai timezone/cutoff/trigger.**
43. **Không xử lý deletion replay/CDC hồi sinh bản cũ.**
44. **Không cập nhật policy khi pháp lý/hợp đồng thay đổi.**
45. **Đặt mọi nghĩa vụ lên một cá nhân mà không có nhóm/dự phòng.**

## 31. Bài tập thực hành: thiết kế Lifecycle owner có trách nhiệm đầu-cuối

**Đề bài:** Một hệ thống đa tenant có booking, support, notification, analytics, logs, backup và AI/RAG. Tổ chức đang có dữ liệu quá hạn, một legal hold, nhiều bản export vendor và một thay đổi ownership. Hãy thiết kế hệ thống quản trị vòng đời cho dữ liệu **booking/contact** mà không tự thêm retention duration không được phê duyệt.

### Nhiệm vụ 1 — Xác định vai trò

Soạn role charter của lifecycle owner: phạm vi, thẩm quyền, exclusions, backup owner, cadence, trigger review và KPI. Phân biệt với data owner, retention approver, SRE, vendor owner và auditor.

### Nhiệm vụ 2 — Ma trận RACI

Xây RACI cho collection approval, classification, purpose, retention trigger, legal hold, archive, deletion, search-index purge, backup restore, vendor closure và handover. Không để quyết định có nhiều người accountable mơ hồ.

### Nhiệm vụ 3 — Asset/copy inventory

Vẽ primary DB → queue → logs → BI raw/aggregate → PDF exports → vendor → OCR/index/chunks/embeddings → backup. Đánh dấu `KNOWN`, `UNKNOWN`, `UNVERIFIED` với owner từng nơi.

### Nhiệm vụ 4 — Field-purpose matrix

Xác định contact email, appointment time, status, free-text notes, error code cần cho các purpose xác nhận lịch, support, analytics, SRE và vendor diagnostics tới mức nào.

### Nhiệm vụ 5 — Lifecycle states

Thiết kế state transition từ ACTIVE → RETENTION_ONLY/ARCHIVED → ELIGIBLE_FOR_DISPOSAL → PENDING_DELETION → VERIFIED, với trường hợp ON_HOLD và PARTIAL.

### Nhiệm vụ 6 — Retention rules

Viết rule theo `trigger_ref`, `approved_policy_ref`, `hold`, `purpose`, `copy_scope`; không tự chọn N ngày. Nêu cách xử lý trigger đến muộn hoặc sai.

### Nhiệm vụ 7 — YAML policy

Soạn file minh họa mapping owners, categories, purpose, copy registry, deletion manifest, backup restore và review triggers. Giải thích tại sao YAML không chứng minh runtime enforcement.

### Nhiệm vụ 8 — SQL metadata

Viết schema hoặc truy vấn báo cáo asset không có owner, copy chưa có custodian và deletion PARTIAL. Nêu cách bảo vệ metadata khỏi lộ tenant/customer.

### Nhiệm vụ 9 — Deletion orchestrator

Viết pseudocode có trusted owner/policy check, record scope, holds, source version, idempotency, per-copy outcomes và owner signoff.

### Nhiệm vụ 10 — Backup/restore

Thiết kế test khôi phục snapshot trước khi xóa một record: cách áp deletion ledger, current ACL và điều kiện mới cho mở API.

### Nhiệm vụ 11 — Dữ liệu dẫn xuất AI/RAG

Thiết kế source lineage, ACL và deletion propagation cho OCR, chunks, embeddings, prompt cache. Không tự coi embedding là anonymous.

### Nhiệm vụ 12 — Vendor

Một vendor đã nhận file có email, hợp đồng kết thúc. Lập checklist xác định scope, quyền, subprocessor, yêu cầu return/delete, bằng chứng và trạng thái UNKNOWN/PARTIAL khi thiếu xác nhận.

### Nhiệm vụ 13 — Ownership handover

Giả định lifecycle owner nghỉ việc. Thiết kế handover packet, thời điểm chuyển, người nhận, revocation, dashboard và escalation khi owner mới chưa accept.

### Nhiệm vụ 14 — Incident

Chọn một trong ba sự cố: index còn dữ liệu, backup hồi sinh record, hoặc xóa sớm do sai trigger. Viết runbook containment → assessment → authorized remediation → verify → prevent recurrence.

### Nhiệm vụ 15 — Test cases

Viết ít nhất **18 tình huống kiểm thử**, bao gồm cross-tenant, active hold, unknown trigger, changed source version, new field, unknown copy, vendor ACK, backup restore, retry, owner transfer và audit minimization.

### Nhiệm vụ 16 — KPI

Đề xuất cách đo asset ownership coverage, copy coverage, verified disposal, hold freshness, partial backlog, restore test và policy drift; giải thích cách tránh KPI xóa dữ liệu làm sai nghĩa vụ.

### Gợi ý đánh giá kết quả

- Có **một accountable owner rõ trong scope**, cùng executor/custodian cho từng bản sao.
- Purpose và retention được **phê duyệt**, không tự suy thời hạn từ tên bảng.
- Deletion được xét **sau** khi kiểm tra hold/other obligation.
- Bản dữ liệu ở vendor/AI/backup có **lineage và trạng thái có thể đối soát**.
- Output báo **PARTIAL** khi chưa đầy đủ, không tự đóng vì cron báo success.
- Ownership handover có **acceptance** và không mất alerts/pending issues.
- Audit chỉ ghi metadata cần thiết.
- Restore không tái mở dữ liệu đã bị hạn chế hoặc xóa.

## 32. Checklist nghiệm thu Lifecycle owner

- [ ] Mỗi data asset/data product có lifecycle owner đã nhận trách nhiệm.
- [ ] Có role charter, phạm vi và thẩm quyền rõ.
- [ ] Có sponsor/escalation và owner dự phòng.
- [ ] Lifecycle owner khác quyền delete/admin toàn hệ thống.
- [ ] Data owner, privacy/legal, security, SRE, vendor owner có RACI rõ.
- [ ] Ownership có version/effective date và quy trình handover.
- [ ] Source, derived copies, cache, log, queue, BI, backup và vendor đã được inventory.
- [ ] Mỗi copy có custodian/recipient và retention contract khi cần.
- [ ] Purpose/data category/classification được ghi và review.
- [ ] Field không cần đã bị bỏ khỏi luồng downstream.
- [ ] Thêm field/new SDK/new vendor/new AI pipeline kích hoạt review.
- [ ] Retention rule có approved trigger và thời điểm hiệu lực.
- [ ] Không tự chọn retention duration khi thiếu căn cứ.
- [ ] State transitions có phân biệt ACTIVE, RETENTION_ONLY, ON_HOLD và disposal.
- [ ] Retention-only data không mở lại quyền xử lý đã hết purpose.
- [ ] Hold scope, authority, review/release được kiểm chứng.
- [ ] Archive có owner, ACL, encryption và deletion semantics.
- [ ] Deletion eligibility kiểm tra source version, purpose, hold và scope.
- [ ] Executor dùng manifest được duyệt, quyền giới hạn và idempotency.
- [ ] Review/approve/execute/verify phân quyền đúng.
- [ ] Có kết quả riêng cho primary, cache, events, BI, search, AI và vendor.
- [ ] Outcome PARTIAL/UNKNOWN không tự được tính VERIFIED.
- [ ] Có phương án xử lý backup và restoration decisions sau snapshot.
- [ ] Legal hold không bị tự hủy để đạt KPI.
- [ ] AI/RAG dữ liệu dẫn xuất có lineage và policy truy cập/deletion.
- [ ] Vendor/subprocessor có owner/contract và bằng chứng xử lý.
- [ ] Audit không chứa raw PII, tokens, secrets hoặc full data dumps.
- [ ] Evidence lưu theo scope và retention phù hợp.
- [ ] KPI đo chất lượng ownership, coverage và verified outcomes.
- [ ] Có monitoring deletion failures, orphan assets, stale owners và overdue exceptions.
- [ ] Có runbook incident cho deletion fail, xóa sớm và restore lỗi.
- [ ] Handover bao gồm policy, holds, backlog, alerts và quyền.
- [ ] Decommission application đi kèm decommission dữ liệu và các copies.
- [ ] Test có positive, negative, integration và end-to-end.
- [ ] Kiểm chứng phân biệt test-scope PASS với production-wide verification.
- [ ] QA chuyên môn, luật và điều kiện hợp đồng được xử lý ở bước review riêng.

**Ghi nhớ:** *Lifecycle owner* là **người/nhóm accountable điều phối và kiểm chứng toàn bộ vòng đời dữ liệu trong một phạm vi xác định**, từ thu thập tối thiểu, phân loại, mục đích, chia sẻ và sử dụng đến retention-only, archival, hold, deletion và xử lý bản sao. Họ không tự động có quyền đọc/xóa mọi dữ liệu hay thay thế data owner, security, privacy/legal, DBA hoặc vendor. Một mô hình tốt có **RACI, owner/custodian theo asset, retention trigger được duyệt, lineage đầy đủ, deletion manifest và per-copy evidence, backup restore safeguards và ownership handover**. Chỉ gọi một vòng đời là hoàn thành khi kết quả trong **phạm vi đã xác minh** thật sự đủ, còn mọi gap phải được ghi **PARTIAL/UNKNOWN** với người chịu trách nhiệm và hành động tiếp theo.
