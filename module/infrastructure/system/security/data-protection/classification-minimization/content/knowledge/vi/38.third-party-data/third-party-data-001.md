# Data processor inventory

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **Data processor inventory** (danh mục các bên xử lý dữ liệu): hệ thống bản ghi có thể truy vết để biết **ai xử lý dữ liệu cho ai, theo hoạt động/mục đích nào, loại dữ liệu nào, ở đâu, trong thời gian nào, bằng quyền nào và với nhà thầu phụ nào**.
- Phân biệt các vai trò **controller**, **processor**, **subprocessor**, **independent controller**, **joint controllers**, **internal service team**, **vendor** và **recipient** theo **mục đích và cách quyết định xử lý thực tế**, không suy từ nhãn hợp đồng hay tên thương mại.
- Thiết kế inventory theo **processor × dịch vụ × processing activity/purpose × data flow × recipient scope**, tách vendor master khỏi processing relationship và từng bản sao dữ liệu.
- Gắn dữ liệu bên ngoài với **classification, data category, subject category, lawful/approved purpose, minimization, tenant/region, retention, deletion, backup, access, security review và hợp đồng**.
- Kiểm kê chính xác **SaaS, cloud, managed DB, CDN, object storage, CRM, ticketing, email/SMS, payment, analytics, observability, OCR, AI model providers, RAG, subprocessors và support access**.
- Xây dựng **onboarding–review–change–offboarding lifecycle** với source of truth, owner, expiry, approval và evidence; đối soát **approved vendors** với **actual API keys, network egress, IAM grants, logs, invoices, event subscriptions và processing copies**.
- Thiết kế cơ chế xử lý **subprocessor addition, cross-border transfers, data residency, support access từ vùng khác, contract scope change, breach notice, deletion request và processor ACK** theo yêu cầu áp dụng.
- Viết các ví dụ **YAML inventory policy, JSON Schema, SQL relational model, Python validation/reconciliation và pseudo-event contract**, phân biệt schema mô tả với cơ chế thực thi.
- Thực hành **field-to-purpose matrix, data-flow graph, risk review, negative tests, synthetic canary, deletion manifest và restore reconciliation**.
- Báo cáo rõ **APPROVED/CONDITIONAL/REVIEW_REQUIRED/BLOCKED/OFFBOARDING/DELETION_PENDING/VERIFIED/PENDING/UNKNOWN**, tránh tuyên bố “vendor compliant” hoặc “mọi bản đã xóa” thiếu bằng chứng.

Bài nằm trong chương **Third-party** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng dẫn thiết kế chính sách phân loại và tối thiểu hóa từ kiểm kê, gắn nhãn nhạy cảm, xác định purpose và phạm vi chia sẻ cho tới masking, hạn chế thu thập, retention, xóa dữ liệu và bảo vệ log/bản sao/test data trong suốt vòng đời. **Data processor inventory** là cầu nối giữa **những dữ liệu tổ chức đang sở hữu** và **những bên ngoài thực sự có khả năng nhận, đọc, lưu, dẫn xuất hoặc xóa dữ liệu đó**. Danh mục tốt không chỉ là bảng tên nhà cung cấp: nó là **bản đồ trách nhiệm, quyền xử lý, luồng dữ liệu và trạng thái kiểm chứng từng mối quan hệ**.

> **Nguyên tắc:** Không có dòng inventory có owner, purpose, category, recipient/subprocessor và quyết định phê duyệt phù hợp thì không tự động cho phép tạo kết nối chia sẻ production data. Khi trạng thái chưa rõ, cần hạn chế/đánh giá theo mức rủi ro thay vì mặc định “vendor đã ký hợp đồng nên mọi dữ liệu đều có thể gửi”.

## 1. Data processor inventory là gì?

**Danh mục bên xử lý dữ liệu** lưu trữ dữ liệu quản trị có cấu trúc về các tổ chức/hệ thống bên ngoài xử lý dữ liệu thay mặt hoặc theo chỉ dẫn của một bên có thẩm quyền, kèm **processing activities, data classes, processing boundaries, contractual obligations, safeguards, downstream recipients, retention và evidence**.

Danh mục phải trả lời ít nhất:

1. **Ai**? Pháp nhân/công ty, product/service, account/tenant, owner.
2. **Vai trò gì** đối với từng activity: processor, subprocessor, controller độc lập, v.v.?
3. **Làm việc gì**? Xác minh tài liệu, gửi email, giám sát, backup, phân tích...
4. **Vì sao** được xử lý? Purpose, instruction và cơ sở/điều kiện áp dụng.
5. **Dữ liệu nào**? Categories, fields, sensitivity labels, subject types, quantities.
6. **Dữ liệu từ đâu**? API, DB, event, object, log, support, batch export.
7. **Dữ liệu đến đâu**? Account, project, region, storage, logs, support/subprocessor.
8. **Ai truy cập**? Workload identity, support roles, recipient permissions.
9. **Giữ bao lâu**? Active retention, temporary caches, logs, backups, recovery copies.
10. **Bảo vệ bằng gì**? Contract, technical controls, review, audit và verification.
11. **Khi nào cần dừng**? Contract end, purpose end, subject request, incident, change.
12. **Đã xác minh ra sao**? Bằng chứng, scope/time, pending, unknown hoặc exception.

### Hai bản ghi không nên trộn

- **Vendor master:** tên pháp nhân, contact, hợp đồng, quan hệ mua sắm.
- **Processing relationship:** vendor/service xử lý **activity X** với **fields Y**, **tenant/data class Z**, **region/recipient R**, **retention T** theo policy version P.

Cùng một cloud provider có thể vừa cung cấp object storage, vừa email delivery, vừa analytics. **Một dòng “Cloud Vendor A – Approved” không thay ba đánh giá purpose/data flow độc lập.**

## 2. Tại sao danh sách vendor thuần túy không đủ?

Một spreadsheet như sau chưa giúp ra quyết định:

| Vendor | Contract | Status |
| --- | --- | --- |
| Cloud-A | Yes | Approved |
| SaaS-B | Yes | Approved |
| AI-C | Trial | Pending |

Nó chưa cho biết:

- Cloud-A có giữ **file identity**, **request logs** và **backups** ở đâu?
- SaaS-B chỉ cần `accountRef` hay đang nhận cả `email`/`OCR text`?
- AI-C có xử lý prompt, retrieved documents, output, traces và eval files không?
- Hai dịch vụ dùng **subprocessor nào** và quyền support ra sao?
- Có route mới từ staging hoặc debug logs sang vendor mà inventory chưa cập nhật?
- Contract “yes” là version nào, áp cho account/product/region nào?
- Bên nhận có thể giữ dữ liệu sau termination vì backup/hold không?
- Dòng `Approved` còn hiệu lực khi vendor mở processing location mới?

Một inventory có thể tra cứu theo **data category, purpose, tenant, region, processor, subprocessor, source và retention** mới hỗ trợ minimization, access review, incident response và deletion.

## 3. Phân biệt controller, processor và subprocessor

Các khái niệm thường được dùng trong nhiều chế độ bảo vệ dữ liệu; **cách xác định pháp lý cuối cùng phụ thuộc luật/hợp đồng/jurisdiction và hoạt động thực tế**.

| Vai trò | Mô tả chức năng | Ví dụ minh họa |
| --- | --- | --- |
| **Controller** | Quyết định mục đích và các phương tiện xử lý chủ yếu | Nền tảng quyết định cần xác minh khách hàng để cung cấp dịch vụ |
| **Processor** | Xử lý dữ liệu thay mặt controller theo chỉ dẫn hợp lệ | Nhà cung cấp OCR xử lý ảnh để trích trường được chỉ định |
| **Subprocessor** | Bên được processor thuê để thực hiện một phần xử lý | Nhà cung cấp hạ tầng lưu ảnh tạm cho dịch vụ OCR |
| **Independent controller** | Tự quyết định mục đích/xử lý của mình trong phạm vi tương ứng | Một đối tác nhận dữ liệu để thực hiện nghĩa vụ độc lập |
| **Joint controllers** | Cùng quyết định mục đích/phương tiện trong phạm vi xác định | Hai tổ chức cùng quyết định một hoạt động theo thỏa thuận |
| **Internal team/service** | Bộ phận cùng tổ chức, không mặc nhiên là pháp nhân thứ ba | Team vận hành cluster nội bộ |
| **Recipient** | Bên/người/hệ được tiết lộ dữ liệu; vai trò pháp lý cần đánh giá thêm | Đối tác API hoặc dịch vụ gửi tin |

### Một vendor có thể có nhiều vai trò

Nhà cung cấp thanh toán có thể xử lý một số trường theo hướng dẫn dịch vụ, đồng thời có các hoạt động độc lập để thực hiện nghĩa vụ riêng. Không nên áp nhãn “processor” cho **toàn bộ vendor ở mọi mục đích** chỉ vì có Data Processing Agreement (DPA). Hãy lập record **theo activity** và nhờ người có trách nhiệm pháp lý xác nhận role khi phức tạp.

### Thuật ngữ quan trọng

- **Bên xử lý** không đồng nghĩa bên **chỉ lưu trữ**: dịch vụ support, scan malware, log collector, CDN hoặc AI inference cũng có thể xử lý dữ liệu.
- **Không sở hữu bản raw** không đồng nghĩa không xử lý: xem/transform/route/derive/log có thể là xử lý.
- **Contract label** không thay thực tế data flow.
- **Subprocessor** là quan hệ chuỗi xử lý cụ thể, không phải bất kỳ nhà cung cấp cấp hai nào.

## 4. Đơn vị quản lý: processor × service × activity × flow

Một cấu trúc tham khảo:

```text
Organization / legal entity
  └── Contract / DPA version
        └── Service + tenant/account
              ├── Processing relationship (purpose A)
              │     ├── Source(s) + data categories
              │     ├── Field allowlist + transform
              │     ├── Recipient/storage/region
              │     ├── Security and access policy
              │     ├── Subprocessor relation(s)
              │     └── Retention/deletion/evidence
              └── Processing relationship (purpose B)
                    └── Scope, rights, records separately
```

### Ví dụ

| Relationship ref | Dịch vụ | Activity | Trường cần | Kết quả |
| --- | --- | --- | --- | --- |
| PROC-EMAIL-01 | SaaS mail | Gửi OTP | Scoped recipient + template token | Message delivered/status |
| PROC-OBS-02 | Observability | Metric lỗi API | Route template, error code, duration | Aggregate metrics |
| PROC-OCR-03 | OCR | Trích loại tài liệu | Approved temporary document image | Minimal extracted category |
| PROC-BACKUP-04 | Cloud backup | Phục hồi sau sự cố | Encrypted backup copy theo scope | Recovery points |

Email delivery không nên nhận raw OCR; observability không cần full Authorization header; OCR không cần toàn customer profile. **Minimization bắt đầu từ inventory mô tả chính xác field-to-purpose, không từ checkmark “DPA signed”.**

## 5. Taxonomy và từ điển dữ liệu cho inventory

Cần dùng mã/enum có định nghĩa, thay vì mô tả tự do không thể đối soát.

| Dimension | Ví dụ mã minh họa | Tác dụng |
| --- | --- | --- |
| Processor role | PROCESSOR, SUBPROCESSOR, INDEPENDENT_CONTROLLER, REVIEW_REQUIRED | Phân luồng review |
| Data class | PUBLIC, INTERNAL, CONFIDENTIAL, RESTRICTED | Risk/permission baseline |
| Data categories | CONTACT, IDENTITY_DOCUMENT, OCR_TEXT, AUDIT_METADATA, FINANCIAL | Field-to-purpose map |
| Subject categories | CUSTOMER, EMPLOYEE, APPLICANT, USER | Người có thể bị ảnh hưởng |
| Processing activity | CASE_VERIFICATION, NOTIFICATION, ERROR_METRICS | Scope mục đích |
| Operations | RECEIVE, STORE, TRANSFORM, INFER, ACCESS, DISCLOSE, DELETE | Kiểu xử lý |
| Locations | Region/country codes theo registry | Residency/transfer review |
| Access | API, PULL, PUSH, SUPPORT_SESSION, BATCH, WEBHOOK | Trust boundary |
| Basis/instruction | Approved policy/contract ref | Thẩm quyền xử lý |
| Retention | Policy ref + start trigger + max/exception | Lifecycle |
| Evidence | DPA_REF, REVIEW_REF, CONFIG_REF, ACK_REF | Truy vết quyết định |
| State | DISCOVERED, REVIEW_REQUIRED, APPROVED, SUSPENDED, OFFBOARDING | Quản trị |
| Verification | VERIFIED_WITH_SCOPE, PENDING, UNKNOWN | Không báo quá phạm vi |

Các label và mã chỉ là **cách tổ chức nội bộ**; không tự tạo căn cứ pháp lý. Một mã `RESTRICTED` không tự làm nhà cung cấp được cấp quyền đọc raw, cũng không tự chọn retention.

## 6. Metadata tối thiểu của một processor record

Một record thường cần:

- `processor_ref`: opaque ID nội bộ.
- `legal_entity_ref` và `service_ref`: định danh pháp nhân/dịch vụ.
- `relationship_ref`: quan hệ xử lý duy nhất theo activity.
- `controller_ref` hoặc `engaging_party_ref`: bên giao xử lý.
- `service_owner_ref`, `data_owner_ref`, `security_owner_ref`.
- `role_per_activity` và `role_assessment_ref`.
- `processing_activity_ref`, `purpose_ref`, `instruction_ref`.
- `subject_category_refs`, `data_category_refs`, `classification_refs`.
- `allowed_field_set_ref` hoặc field-to-purpose allowlist.
- `source_asset_refs`, `destination_asset_refs`, `tenant_scope_ref`.
- `account_ref`, `environment_ref`, `endpoint_ref` và production/test scope.
- `processing_location_refs`, `storage_location_refs`, `remote_support_access_locations`.
- `subprocessor_relation_refs` và transfer mechanism review.
- `contract_ref`, `dpa_ref`, `effective_at`, `renewal/termination_at`.
- `retention_policy_ref`, `backup_retention_ref`, `deletion_method_ref`.
- `access_policy_ref`, `encryption_key_scope_ref`, `audit_log_policy_ref`.
- `risk_assessment_ref`, `security_review_ref`, `approval_ref`, `approved_scope_hash/ref`.
- `status`, `last_verified_at`, `next_review_at`, `change_event_ref`.
- `evidence_refs`, `unknown_or_pending_target_refs` và `offboarding_ref`.

**Không lưu raw contact details của người thật trong mỗi record inventory nếu có thể dùng business contact reference**. Inventory là tài sản nghiệp vụ nhạy cảm: nó tiết lộ nhà cung cấp, locations, quyền, luồng dữ liệu và đôi khi subject refs.

## 7. Danh mục là bản đồ data flow, không chỉ giấy tờ

```mermaid
flowchart TD
  APP["Ứng dụng / data owner"] --> GATE["Approved field projection + egress policy"]
  GATE --> A["Provider A: OCR service"]
  GATE --> B["Provider B: notification"]
  GATE --> C["Provider C: observability"]
  A --> S1["Subprocessor A1: temporary storage"]
  A --> S2["Subprocessor A2: support/processing"]
  C --> S3["Subprocessor C1: log storage"]
  A --> AO["OCR result / derived data"]
  B --> BO["Delivery status"]
  C --> CO["Aggregated telemetry"]
  AO --> APP
  BO --> APP
  CO --> APP
  INV["Processor inventory + contracts + lineage"] -.-> GATE
  INV -.-> A
  INV -.-> B
  INV -.-> C
  INV -.-> S1
  INV -.-> S2
  INV -.-> S3
  LIFE["Retention/deletion/change ledger"] -.-> INV
```

Mỗi đường chuyển dữ liệu là một **trust boundary** với nguồn, purpose, recipient, field set và retention. “Đã tích hợp provider” không chứng minh provider chỉ nhận đúng trường. Phải kiểm **payload thực**, cả body, headers, metadata, log, retry, backup và support access.

### Một liên kết chưa xác định

Nếu A công bố có subprocessor A3 nhưng chưa có bản ghi về dữ liệu/region, đừng tự gán `APPROVED` theo A. Dùng **REVIEW_REQUIRED/UNKNOWN**, xác minh hoạt động và quyền, áp restrictions phù hợp cho luồng đang mở.

## 8. Cách kiểm kê những bên xử lý mà tổ chức chưa biết

Không thể hoàn thành inventory nếu chỉ hỏi procurement.

### Nguồn khám phá

1. Procurement/vendor master, invoices, subscriptions.
2. DPA, MSA, SOW, order forms, service schedules, privacy notices.
3. Cloud IAM roles, service accounts, API keys và trust relationships.
4. Egress proxies, DNS/HTTP destinations, firewall allowlists.
5. Application config, SDK dependencies, webhook endpoints.
6. Cloud accounts/projects, SaaS tenant directories và OAuth grants.
7. Object buckets, storage replication, backup destinations.
8. Kafka topics, CDC connectors, event consumers, DLQs.
9. ETL/BI pipelines, warehouse integrations, file transfer jobs.
10. Error trackers, APM, crash reporters, logs và support tools.
11. AI/OCR/RAG/annotation/evaluation provider configurations.
12. CI/CD/test environments và developer tool integrations.
13. Security/vendor assessments và incident records.
14. Architecture owners, engineering teams và data stewards.
15. Vendor official subprocessor lists/notifications có review.

### Ba loại “phát hiện”

- **Approved-and-observed:** có review/contract và thấy luồng thực hợp scope.
- **Approved-but-inactive:** có giấy tờ nhưng chưa có luồng hoạt động, cần quản lifecycle.
- **Observed-but-unregistered:** có egress/secret/data copy thật nhưng inventory thiếu; **không mặc định tiếp tục gửi chỉ vì service chạy được**.

Nguồn telemetry cũng có thể chứa thông tin nhạy cảm. Khi điều tra, ưu tiên **destination/domain IDs, resource refs, role grants, request counts và contract versions**; tránh sao payload PII sang inventory.

## 9. Xác định purpose và instruction cho từng processor

**Câu hỏi cốt lõi:** Bên nhận được phép xử lý dữ liệu **để hoàn thành tác vụ nào và không được làm gì ngoài tác vụ đó?**

Một processing purpose cần có:

- Business action/use case.
- Approved processing activity.
- Data owner và người có thẩm quyền ra chỉ dẫn.
- Source và allowed recipients.
- Field/data category allowlist.
- Allowed operations: store/transform/infer/access/delete...
- Prohibited secondary use như marketing, model training hoặc unrelated analytics khi không được phép.
- Region/tenant/subject boundaries.
- Retention start/expiry và backup exceptions.
- Deletion, return, revoke và audit duties.
- Các trigger cần re-review purpose/contract.

### Ví dụ

**Bài toán:** Để gửi thông báo “đã xử lý xong ticket”, mail processor thường không cần toàn bộ:

```json
{
  "customerProfile": {
    "fullName": "Synthetic User",
    "identityNumber": "SYNTHETIC-ID-104",
    "contactEmail": "synthetic@example.test",
    "rawSupportNote": "SYNTHETIC_PRIVATE_NOTE"
  },
  "ticket": {"caseRef": "CASE-DEMO-104", "status": "CLOSED"}
}
```

Một request tối thiểu hơn có thể là:

```json
{
  "recipientRef": "CONTACT-APPROVED-104",
  "templateCode": "CASE_CLOSED",
  "caseRef": "CASE-DEMO-104",
  "requestRef": "REQ-DEMO-104"
}
```

Điều này giả định vendor hoặc một gateway được phép resolve recipient cho purpose; nếu vendor thực sự cần email để gửi, **chỉ đưa contact address đã xác minh tới đúng vendor tại thời điểm cần**, không broadcast full profile tới broker/processor khác. Reference vẫn có thể liên kết người và cần authorization/retention.

## 10. Field-to-purpose matrix với vendor

| Data field/asset | Mục đích | Processor | Need? | Transfer form | Retention |
| --- | --- | --- | --- | --- | --- |
| `caseRef` | Status notification | Email vendor | Có, khi template cần | Opaque reference | Theo event policy |
| `recipientEmail` | Deliver email | Mail send gateway | Có khi không thể resolve nội bộ | Approved address, không kèm hồ sơ | Delivery policy |
| `phone` | Case status email | Email vendor | Không | Omit | Không chuyển |
| `identityNumber` | Gửi trạng thái | Email vendor | Không | Omit | Không chuyển |
| `documentImage` | OCR verification | OCR vendor | Có trong workflow có scope | Encrypted/temporary asset | Short approved retention |
| `fullCustomerProfile` | OCR | OCR vendor | Không | Omit | Không chuyển |
| `OCR output text` | Normal application metrics | APM vendor | Không | Redacted codes only | Telemetry policy |
| `routeTemplate` | Error metrics | APM vendor | Có | Template, bounded dimensions | Metrics retention |
| `Authorization token` | Error metrics | APM vendor | Không | Never log/share | Không chuyển |
| `riskScore` | Generic email delivery | Email vendor | Không | Omit | Không chuyển |
| `deliveryStatus` | Notification tracking | App | Có | Enum + refs | Approved purpose |
| `rawTicketText` | Ticket classification AI | AI vendor | Có thể tối thiểu một đoạn nếu được duyệt | Minimized/redacted content | Provider-specific review |

### “Có quyền hợp đồng” không tự làm field cần thiết

Bên xử lý có thể kỹ thuật cho phép gửi `metadata:any` hoặc raw JSON, nhưng tổ chức phải giới hạn **những field thật sự cần cho purpose**. Các API chung thường có danger field `custom_data`, `context` hoặc `debugInfo`: dễ trở thành đường truyền PII không kiểm kê.

## 11. Phân loại dữ liệu trước khi chia sẻ

Để mỗi relationship có quyết định đúng, xác định:

- **Direct identifiers:** email, phone, name, ID, account/payment identifiers.
- **Quasi-identifiers:** timestamp chi tiết, location, occupation, combinations hiếm.
- **Special/sensitive data categories:** tùy pháp luật và business context.
- **Secrets/credentials:** API keys, OAuth tokens, session cookies, webhook signatures.
- **Unstructured:** chat, tickets, PDF, images, OCR, audio, video.
- **Derived:** behavioral scores, inferred preferences, embeddings, features, predictions.
- **Operational metadata:** IP address, user agent, source path, tenant ID, object keys, trace IDs.
- **Security/audit:** user actions, incident logs, support access records.
- **Backups/old versions:** raw dù current data đã masked.
- **Test/synthetic data:** có chắc không trộn real production data?

### Không hạ nhãn dựa vào hình thức

- Hash email ≠ dữ liệu tự động anonymous.
- Tokenization ≠ dữ liệu không còn liên kết.
- “Chỉ có embedding” ≠ không chứa thông tin cá nhân.
- Encrypted backup ≠ không thuộc inventory.
- Log metadata ≠ luôn không nhạy cảm.
- Processor không thấy plaintext qua client-side encryption có thể vẫn xử lý metadata, keys, access events hoặc cung cấp storage.

**Classification áp vào data flow và từng output**, không chỉ bảng nguồn.

## 12. Subprocessor inventory: phải thấy chuỗi xử lý

Một processor có thể thuê các bên khác cho hosting, support, monitoring, AI inference hoặc logistics.

### Mô hình chuỗi

```text
Controller (business)
  └── Processor P (OCR application)
      ├── Subprocessor S1 (cloud object storage)
      ├── Subprocessor S2 (human review for quality)
      └── Subprocessor S3 (logging/monitoring)
             └── Lower-tier service as applicable
```

Cần lưu relationship edges:

- `parent_processor_relationship_ref`.
- `subprocessor_legal_entity_ref` và `service_ref`.
- `subprocessor_role_assessment_ref`.
- `purpose_ref` và tập fields/data categories thực nhận.
- `processing_location_ref`, `storage_location_ref`, `support_access_location_ref`.
- `effective_at`, `notified_at`, `reviewed_at`.
- `contractual_authorization_ref`, `objection/approval workflow_ref` theo cơ chế áp dụng.
- `security_assessment_ref`, `retention/deletion_obligation_ref`.
- `status`: proposed, approved, blocked, removed, unknown.
- `evidence_ref` và `last_verified_at`.

### Không coi subprocessor list chỉ là PDF

Một PDF tải về ngày X có thể lỗi thời ngày Y. Cần **version/date, changed entries, comparison, owner, scope và approval decision**. Nếu vendor hỗ trợ thông báo thêm subprocessor, phải có **subscription/monitoring** và hành động review theo thời hạn hợp đồng.

### Không chỉ theo dõi lớp đầu

Nếu service nhận data rồi tiếp tục chuyển sang A1/A2 theo hợp đồng, **processor inventory cần khả năng dựng đường đi đủ để đánh giá destination/region/recipient**. Mức chi tiết và khả năng chứng minh phụ thuộc thỏa thuận; không tuyên bố thấy mọi tầng nếu nhà cung cấp chỉ công bố một phần.

## 13. Subprocessor change: trigger đánh giá lại

Các thay đổi cần review:

1. Thêm nhà thầu phụ mới.
2. Thay dịch vụ của subprocessor hiện hữu.
3. Chuyển region/country xử lý/lưu trữ.
4. Thêm remote support access ngoài vùng dự kiến.
5. Thay retention/logging hoặc backup policy.
6. Thêm AI subprocessor hoặc mục đích training/evaluation.
7. Chuyển từ metadata-only sang raw content processing.
8. Mở cross-tenant/shared dataset processing.
9. Bổ sung user-facing feature cần nhiều field hơn.
10. Chuyển sang product tier khác có processing commitments khác.
11. Thay data center/failover destination.
12. Thay contract/legal entity do merger/acquisition.
13. Thay SDK/endpoint/client instrumentation.
14. Tạo các bản dữ liệu mới ở subprocessor mà inventory chưa có.

### Quy trình

```text
Notify/discover change
  -> Resolve affected processing relationships
  -> Compare approved vs proposed fields/purpose/regions
  -> Review contract and transfer obligations
  -> Security/privacy/data-owner decision
  -> Update inventory and effective version
  -> Reconfigure egress/keys/permissions
  -> Verify actual behavior
  -> Track unknown or blocked targets
```

**“Vendor đã gửi email thông báo” chưa có nghĩa data owner đã phê duyệt hoặc inventory đã cập nhật.** Cũng không nên giả định mọi thay đổi đều cần cơ chế consent giống nhau; phụ thuộc agreement/luật và activity.

## 14. Cross-border transfer, residency và remote access

Cần tách các khái niệm:

| Khái niệm | Câu hỏi |
| --- | --- |
| **Data residency** | Dữ liệu lưu ở vùng/quốc gia nào? |
| **Processing location** | CPU/service xử lý tại đâu? |
| **Remote support access** | Nhân viên vendor ở đâu có thể truy cập? |
| **Subprocessor location** | Bên nhận kế tiếp xử lý/lưu ở đâu? |
| **Failover/DR location** | Dữ liệu có thể được khôi phục/replicate ở đâu? |
| **Transfer mechanism** | Cơ sở và biện pháp bảo đảm cho việc chuyển quốc tế nếu áp dụng? |
| **Storage encryption/key location** | Ai quản khóa, nơi dùng/decrypt? |
| **Tenant isolation** | Account/tenant nào chia sẻ hạ tầng và quyền? |

Một dashboard hiển thị `region=Asia` chưa chứng minh remote support không truy cập từ nơi khác hoặc backups không nằm ở region khác. Khi luật/hợp đồng yêu cầu, xử lý cross-border cần **đánh giá đúng thẩm quyền, transfer mechanism, supplementary controls và hồ sơ chứng minh**, không dùng một quy tắc pháp lý chung cho mọi quốc gia.

### Những gì inventory nên thể hiện

- Approved locations theo service/activity và actual locations có thể kiểm.
- Country/region của storage, processing, admin/support và subprocessor.
- Các địa điểm chỉ xuất hiện ở failover/backup.
- Contract/legal/technical transfer assessments, version/time.
- Unapproved/unknown locations với owner và escalation.
- Cơ chế khóa transfer khi destination ngoài scope.
- Quy trình update khi vendor đổi region hoặc subprocessors.

## 15. Contract inventory: DPA cần gắn processing scope

Một **Data Processing Agreement (DPA)** hoặc văn bản tương đương có thể ràng trách nhiệm và chỉ dẫn cho hoạt động xử lý. Nội dung cụ thể phụ thuộc quy định áp dụng và quan hệ pháp lý; khi liên quan GDPR, ví dụ Điều 28 cung cấp một khung tham chiếu cho quan hệ controller–processor. **Không coi tên tài liệu hay một chữ ký là đủ để kết luận compliance**.

### Các yếu tố nên mapping

- Parties/legal entities và hiệu lực/phiên bản.
- Subject matter, duration, nature và purpose.
- Categories of data subjects và personal data.
- Documented instructions và giới hạn secondary use.
- Confidentiality/authorized personnel.
- Security measures theo rủi ro và dịch vụ.
- Subprocessor engagement/notification/approval requirements.
- Assistance với data subject requests và incident handling.
- Deletion/return khi kết thúc cùng exceptions hợp lệ.
- Information/audit/cooperation rights theo agreement.
- International transfer arrangements nếu có.
- Backup/immutable deletion semantics và support access.
- Notice/security incident timeframes theo hợp đồng.
- Liability/termination/change management references.

### Phân biệt

**Contract review** là một lớp. **Actual technical verification** là lớp khác. DPA có điều khoản không train model trên data mà API integration đang gửi prompt tới endpoint có retention/training setting khác thì phải điều tra **product/tier/account config và dữ liệu thực**.

## 16. Due diligence và security assessment

Các chủ đề cần review theo mức rủi ro:

- Identity/access controls: MFA, least privilege, support/privileged accounts.
- Tenant isolation và cross-customer data segregation.
- Encryption in transit/at rest, KMS, key management.
- Data processing/storage/backup locations.
- Monitoring, vulnerability management, incident response.
- Vulnerability/penetration test, audit reports và scope/expiry của chúng.
- Business continuity, DR, recovery copies.
- Data minimization defaults, request/log retention.
- Data subject requests, correction/deletion/return support.
- Subprocessor governance và change notifications.
- Logging of support access and raw data.
- Data exports, offboarding functionality và deletion evidence.
- AI training, model retention, prompt logs, human review.
- Incident notification, SLA và support agreements.
- Vendor risk level, unresolved findings, owner/acceptance.

### Đọc chứng nhận đúng phạm vi

Một vendor có chứng nhận kiểm soát bảo mật có thể giúp due diligence, nhưng **không xác nhận mọi product, region, data field, feature, subprocessor và customer configuration**. Đánh giá cần ghi scope, report date, exceptions, evidence và vị trí thiếu.

### Risk-based review

Không nhất thiết cùng checklist độ sâu cho public approved asset CDN và raw identity-document processor. Nhưng **inventory cơ bản vẫn cần cho mọi relationship**. Độ sâu evidence, cadence và approval tăng khi dữ liệu nhạy cảm, volume lớn, access rộng hoặc xử lý xuyên biên giới.

## 17. Access inventory: ai thực sự có khả năng xem dữ liệu?

Nhà cung cấp nhận data qua API nhưng còn:

- Vendor support staff có thể mở ticket/attachment.
- Admin role có thể truy cập raw logs.
- Managed service operator có quyền snapshot.
- Subprocessor có thể đọc/decrypt data.
- SaaS integration token có scope rộng hơn purpose.
- Cross-account IAM trust có thể mở file bucket.
- Temporary support session có thể chưa bị thu hồi.
- Export/BI connector chạy service identity có quyền `SELECT *`.
- AI model tooling có training/eval permissions.
- Access qua backups/test restore.
- Shared tenant context dùng sai có thể cross-customer read.

### Trường nên có

| Attribute | Nội dung |
| --- | --- |
| `principal_ref` | Opaque principal/service identity |
| `granted_actions` | READ, WRITE, EXPORT, DELETE, ADMIN, SUPPORT |
| `resource_scope_ref` | Bucket/table/tenant/account/region |
| `purpose_ref` | Vì sao được cấp |
| `approval_ref` | Ai duyệt quyền |
| `start/end_at` | Thời gian quyền |
| `privileged_access_review_ref` | Review admin/support |
| `last_observed_access_at` | Quan sát mức metadata |
| `credential_rotation_ref` | Lifecycle secret |
| `revoke_evidence_ref` | Chứng cứ thu quyền |

Không gửi raw API keys, tokens, user PII hay signed URLs vào inventory. Ghi **refs, secret manager scope và evidence** đủ để người có quyền kiểm.

## 18. Data lineage: bản sao và dữ liệu dẫn xuất cũng thuộc inventory

Một request đến processor có thể tạo:

- Request/response payload.
- Temporary object/image/document.
- OCR text, preview/thumbnail.
- Search index/chunks/embeddings.
- Vendor log, diagnostic trace, request ID.
- Human annotation/evaluation results.
- Model features hoặc checkpoint artifacts.
- Export CSV, email delivery content.
- Cache/CDN edge copy.
- Backup, replica, DR snapshot.
- DLQ/retry message copy.
- Support ticket/case attachments.

Cần link **source_asset_ref → processor_activity_ref → derived_target_ref → recipient/storage/ref/version/retention**. Như vậy khi reclassify hoặc delete một case, có thể xác định targets.

### Thiết kế graph khái niệm

```mermaid
flowchart LR
  SRC["Source case/document rev 17"] --> X["Authorized minimized transfer"]
  X --> P["OCR processor relationship"]
  P --> T["Temporary file"]
  P --> R["Extracted result"]
  P --> L["Vendor logs"]
  P --> SUB["Approved subprocessor"]
  T --> BK["Backup/retained versions"]
  R --> IDX["Search / RAG index"]
  SUB --> SBL["Subprocessor logs/copies"]
  L --> E["Processor retention evidence"]
  BK --> E
  IDX --> E
  SBL --> E
  INV["Source + recipient copy inventory"] -.-> X
  INV -.-> T
  INV -.-> R
  INV -.-> BK
  INV -.-> IDX
  INV -.-> SBL
```

Một `source deleted` flag không tự xóa những target còn lại. Inventory phải nêu **copy owner, controller/processor responsibility, retention, verification method và visibility limitation**.

## 19. Onboarding một processor mới: quy trình có kiểm soát

Onboarding không bắt đầu bằng việc cấp API key rồi cập nhật danh mục sau. Một trình tự hợp lý:

1. **Business owner** mô tả use case, purpose, sản phẩm/tier và sự cần thiết.
2. Kiểm liệu chức năng có thể thực hiện **nội bộ hoặc bằng ít dữ liệu hơn**.
3. Xác định vendor legal entity, service, account/project/region.
4. Đánh giá vai trò trong **processing activity**: processor hay controller độc lập?
5. Lập **source-to-recipient flow**: fields, metadata, headers, attachments, derived outputs.
6. Classify data categories, subject types, volumes và sensitive cases.
7. Xác định mục đích, lawful/approved conditions và rights/notification obligations nếu áp dụng.
8. Kiểm subprocessor list, cross-border/residency, support access và backups.
9. Review contract/DPA/instructions, security risk, transfer measures.
10. Rà retention, deletion, offboarding và khả năng chứng minh.
11. Thiết kế **field allowlist, credential/network scopes, egress restrictions**.
12. Phê duyệt theo đúng vai trò và ghi `approval_ref` có scope/expiry.
13. Bật integration ở chế độ thử nghiệm bằng **synthetic data** trước.
14. Chạy contract, negative access, data minimization và logging tests.
15. Chỉ mở production transfer sau khi policy/version và technical gates đạt.
16. Ghi runtime source/destination/actual payload metadata và kiểm định kỳ.
17. Tạo lịch review, đầu mối xử lý incident và change notifications.

**Procurement approval để mua license ≠ approval để xử lý dữ liệu cá nhân ở production.** Cả hai có thể liên quan, nhưng một giấy tờ thương mại không thay review về purpose, scope và quyền.

## 20. State machine của processing relationship

```mermaid
stateDiagram-v2
  [*] --> DISCOVERED
  DISCOVERED --> SCOPING
  SCOPING --> REVIEW_REQUIRED
  REVIEW_REQUIRED --> BLOCKED: Missing basis / risk not accepted
  REVIEW_REQUIRED --> CONDITIONALLY_APPROVED: Remediation needed
  CONDITIONALLY_APPROVED --> APPROVED: Controls verified
  REVIEW_REQUIRED --> APPROVED: Reviews completed
  APPROVED --> ACTIVE: Activation gate passed
  ACTIVE --> CHANGE_REVIEW: New data/recipient/region/feature
  CHANGE_REVIEW --> ACTIVE: New scope approved and verified
  CHANGE_REVIEW --> SUSPENDED: Change outside approved scope
  ACTIVE --> SUSPENDED: Security incident / expiry / breach
  SUSPENDED --> ACTIVE: Authorized remediation
  ACTIVE --> OFFBOARDING: Purpose/contract ends
  SUSPENDED --> OFFBOARDING: Termination
  OFFBOARDING --> COPY_RECONCILIATION
  COPY_RECONCILIATION --> CLOSED_WITH_SCOPE: Required targets addressed
  COPY_RECONCILIATION --> PENDING_RETRY: Incomplete or unknown
  PENDING_RETRY --> COPY_RECONCILIATION
  BLOCKED --> [*]
  CLOSED_WITH_SCOPE --> [*]
```

### Một số bất biến

- `DISCOVERED` không cấp quyền gửi dữ liệu.
- `APPROVED` cần gắn **specific activity, product, region, data fields, recipients và period**; không mở mọi use case.
- `ACTIVE` phải có actual runtime/credential/egress config tương ứng.
- `CONDITIONALLY_APPROVED` không mặc định mở production data transfer; điều kiện nào phải hoàn thành trước.
- `CHANGE_REVIEW` chưa xong thì chưa mở dữ liệu/phạm vi mới.
- `SUSPENDED` cần revoke/restrict technical access, không chỉ đổi status trong spreadsheet.
- `OFFBOARDING` phải xử lý data, credentials, backups, logs, subprocessors, audit.
- `CLOSED_WITH_SCOPE` không đồng nghĩa mọi bytes trên tất cả media đã bị overwrite; ghi rõ phạm vi kiểm.

## 21. Approval matrix cho processor inventory

| Quyết định | Người/nhóm chịu trách nhiệm tham khảo | Chứng cứ |
| --- | --- | --- |
| Mục đích và data necessity | Data owner/business owner | Purpose/field mapping |
| Phân loại, subject/recipient scope | Data steward/privacy | Classification review |
| Role assessment | Legal/privacy với data owner | Role assessment ref |
| DPA/terms | Procurement/legal | Contract version/effective date |
| Security controls | Security/vendor risk | Assessment và findings |
| Cross-border processing | Privacy/legal | Transfer review |
| SaaS credentials/egress | Engineering/security | IAM config, keys refs |
| Subprocessor change | Vendor owner/privacy | Notification + decision |
| Retention/deletion feasibility | Data lifecycle owner/vendor owner | Retention/backup map |
| Business acceptance of residual risk | Authorized risk owner | Time-bounded acceptance |
| Activate production integration | Service/platform owner | Activation gate tests |
| Revoke/offboard | Service owner/lifecycle owner | Revocation/deletion manifest |
| Close outstanding issues | Appropriate reviewer | Per-target evidence |

Đây là **ví dụ governance**, không yêu cầu mọi tổ chức có cùng job titles. Một người có thể đảm nhiệm nhiều vai trò khi policy cho phép, nhưng cần đánh giá separation of duties với các quyết định high-risk, đặc biệt vendor selection, privileged access và evidence closure.

## 22. Thời điểm cần re-review inventory

Không chỉ review theo lịch năm. Trigger có thể gồm:

- Thêm field PII hoặc nâng nhãn classification.
- Thêm source dataset hoặc đối tượng dữ liệu mới.
- Chuyển từ notification status sang raw document processing.
- Mở model training/fine-tuning/analytics secondary use.
- Thay API integration cho phép gửi prompt/file lớn.
- Vendor thêm subprocessor mới hoặc đổi hosting.
- Thay processing location, cross-region failover/support access.
- SaaS account chuyển product tier với terms/retention khác.
- Đổi encryption key model, support role, backup policy.
- Thay contract/DPA hoặc termination date.
- Bị breach/incident, audit finding, regulator/vendor notice.
- Nhận deletion/access/correction request ảnh hưởng bản sao ngoài.
- Tắt một feature làm purpose xử lý biến mất.
- Thêm internal consumer nhận vendor output.
- Egress telemetry phát hiện endpoint thực mới.
- Credential được cấp `read all` thay `write status only`.
- Import production dataset vào test/SaaS sandbox.

### Effective-dated inventory

Mỗi quyết định cần `effective_from`, `effective_until` hoặc policy revision. Nếu vendor thông báo thay đổi có hiệu lực ngày T, owner phải có review **trước khi flow mới được cho phép**, và history đủ để điều tra “ngày sự cố xảy ra, vendor được phép nhận trường nào”.

## 23. Continuous inventory: approved vs actual state

Inventory vận hành nên so sánh:

- **Desired/approved state:** service, account, purpose, fields, region, allowed subprocessors, role scopes, retention.
- **Actual/observed state:** API call destinations, SDK config, IAM grants, egress, broker subscriptions, storage copies, logs, vendor receipts, updated subprocessor list.

### Phát hiện sai lệch

| Sai lệch | Hành động |
| --- | --- |
| API gọi vendor không có relationship | Block/triage unregistered processor |
| Đúng vendor, sai production account/region | Restrict và review location |
| Payload có field ngoài allowlist | Stop over-sharing, incident evaluation |
| Token đọc được mọi tenant | Least-privilege correction |
| Subprocessor xuất hiện chưa duyệt | Review change và affected flow |
| Retention config dài hơn approved | Remediate hoặc exception có căn cứ |
| Logging ghi request body raw | Disable raw capture, xử lý historical copies |
| Processor đang inactive nhưng API key còn | Revoke stale grant |
| Supplier contract expired nhưng transfer còn | Suspend/reapprove theo policy |
| Vendor bảo data deleted nhưng copy tracker PENDING | Reconcile, không đóng vội |
| Egress không thể quan sát | UNKNOWN + người chịu trách nhiệm |

### Nguồn sự thật không chỉ một

Vendor master, contract registry, DLP policy, cloud resource inventory, data catalog, SIEM và vendor portal đều có thể **mâu thuẫn**. Quy định field nào authoritative ở nguồn nào, version nào mới, và cách reconcile khi sai; tránh “last write wins” cho approval hoặc legal status.

## 24. Automated discovery: làm được gì và không làm được gì?

Công cụ có thể giúp phát hiện:

- External domains/IPs, API endpoints.
- OAuth applications/consent grants.
- Secrets và service-account permissions.
- Data transfer volumes theo region.
- Schema names/headers, data category indicators.
- Storage and data warehouse connectors.
- Shadow SaaS usage qua network logs.
- Data catalog lineage, event consumers.
- Subprocessor list changes (nếu nguồn cập nhật có thể truy xuất).

Nhưng công cụ **không thể suy tự động chắc chắn**:

- Vai trò pháp lý của từng activity.
- Có căn cứ/mục đích hợp lệ hay không.
- DPA áp cho đúng service/tier/account không.
- Mọi vùng lưu backup nội bộ của vendor.
- Dữ liệu thật có bị dùng để train AI không từ domain name alone.
- “Không có traffic hôm nay” có nghĩa không còn dữ liệu đã lưu từ trước không.
- “No DLP match” có nghĩa không có PII trong images/audio/derived data không.
- “No pending request” có nghĩa mọi processor copies đã xóa không.

**Automation dùng để cảnh báo và cung cấp evidence, không thay sign-off và xử lý các điều kiện pháp lý/kỹ thuật có thẩm quyền.**

## 25. Technical enforcement: gắn inventory vào đường egress

Một inventory đẹp nhưng chỉ nằm trong file không ngăn hệ thống gửi raw data.

### Các điểm kiểm soát

1. **API gateway/egress proxy:** destination allowlist, TLS, scoped calls và routing.
2. **Application DTO/projection:** field allowlist theo purpose và processor.
3. **Service identities:** chỉ đúng resource/action, không broad admin.
4. **KMS/secrets:** scope, rotate/revoke và không log token.
5. **Broker ACL/topic separation:** consumers nhận đúng event categories.
6. **Object storage:** private buckets, signed capability TTL, version/replica controls.
7. **Data warehouse/ETL:** query projection, approved exports, per-job identity.
8. **Observability:** no-raw body/header/URL logging, retention.
9. **SaaS tenant settings:** data retention, model training opt-out/commitments nếu tính năng hỗ trợ, location/support access.
10. **DLP/integration monitoring:** phát hiện field/category drift ở boundaries.
11. **Exception gate:** purpose-bound, expiring, approved scopes only.
12. **Offboarding controls:** disable webhooks/connectors, revoke credentials, terminate forwarding/replay.

### Mô hình decision

```text
ALLOW_EGRESS(record, processorRelationship, action)
  chỉ khi:
    relationship hiện hành được duyệt
    AND service/account/recipient chính xác
    AND actor/workload có quyền
    AND source classification và purpose hợp lệ
    AND field set nằm trong allowlist
    AND tenant/subject scope hợp lệ
    AND destination/region/subprocessor path được phép
    AND retention/logging/technical controls đáp ứng
    AND không có deny/incident/suspension override
```

Đây là **biểu thức khái niệm**, không thể copy chạy như policy engine. Egress enforcement có thể thiếu khả năng đọc encrypted body, batch files hoặc nested metadata; khi đó cần kiểm **ở producer trước khi mã hóa/chuyển**, và đánh giá đường bypass.

## 26. SaaS telemetry và observability: processor “vô hình”

Một hệ có thể dùng APM/SIEM/error tracking và nghĩ “chỉ gửi thông tin vận hành”, nhưng payload có thể gồm:

- Full URLs/query với email/phone.
- Authorization, Cookie, Set-Cookie, signed URLs.
- SQL bind parameters.
- HTTP request/response bodies.
- Stacktrace chứa exception with raw PII.
- User IDs, IP/device/geo, session IDs.
- Customer names trong resource labels.
- Screenshots/session replays.
- Prompt/tool input/output.
- Security incident/support ticket metadata.
- Retry/DLQ message body.

### Inventory phải tách

- Observability service, account/workspace/region.
- Data source types và default capture settings.
- PII/secret classes allowed/forbidden.
- Logs/trace/sample retention và backup/processor access.
- Remote support/subprocessor storage.
- Export/search/sharing permissions.
- Source-side redaction/projection và kiểm runtime.
- Historical leaked copies và incident retention.
- Product changes bật tính năng session replay/full payload.

**“Chỉ metrics” phải được kiểm theo data plane thực**, không chỉ mô tả của integration. Một collector scrub raw sau khi application ghi stdout vẫn để raw ở ít nhất một bản sao.

## 27. Email, SMS, CRM và customer support processors

### Email/SMS

Bên gửi thông báo có thể cần recipient contact, template và delivery parameters, nhưng không tự cần **identity document, financial history, health data hoặc support transcript**. Nếu email chứa nội dung nhạy cảm, phải review cả message body/template, delivery logs, bounced emails và recipients.

### CRM/support SaaS

Dữ liệu thường mở rộng vì nhân viên dán screenshots, free text hoặc attachments. Inventory cần kiểm **custom fields, ticket attachments, auto-import connectors, AI summarization features, support vendor subcontractors** và scope người dùng nội bộ/vendor support.

### Contact resolution

Nếu business application đã có accountRef, có thể dùng **contact service có quyền** thay broadcast email/phone cho nhiều consumers. Tuy nhiên contact service lại là một processing activity với authority, audit và retention riêng. Không cho phép bất kỳ microservice nào fetch raw contacts bằng ID khó đoán mà thiếu authz.

### Unsubscribe/subject request

Đối với từng processor, cần nêu khả năng cập nhật/correct contact data, gỡ subscription theo request phù hợp, xóa data/export sau khi hết purpose và xử lý logs/backups. Không trộn marketing preference và transactional notification purpose.

## 28. Cloud, managed database, object storage, CDN và backups

Một cloud provider là một vendor, nhưng có thể tồn tại nhiều distinct data processing flows:

| Product flow | Input | Copy/recipient concerns |
| --- | --- | --- |
| Managed DB | Database rows, logs, replication stream | Regions, backup, admin/support access |
| Object storage | Files, keys, tags, metadata, versions | Replica, delete marker, CDN/public routes |
| CDN | URLs, IPs, cached objects | Edge regions, edge logs, invalidation |
| Cloud logging | Traces, headers, SQL parameters | Data category drift, support access |
| Managed broker | Events, headers, DLQ | Retention, cross-cluster replication |
| Backup/DR | Snapshots, keys, deleted historical data | Restore permissions, immutable retention |
| Serverless functions | Request payloads, temp storage | Runtime logs, vendor integrations |
| Managed AI | Prompts, files, embeddings, outputs | Training/retention, model/subprocessor |
| Support portal | Tickets, case data, attachments | Human review and external access |

Không gắn một retention `30 days` cho **mọi loại copy** nếu mỗi product/tier có semantics và contracts khác. Version/backup có thể không xóa đồng thời với current object. Ghi điều kiện, limitations và evidence cụ thể.

### Cloud shared responsibility

Provider có thể chịu trách nhiệm về hạ tầng, nhưng khách hàng vẫn cần xác định **data categories, API payload, IAM grants, region configuration, purpose, lifecycle và customer-side copies**. Không nói “cloud đã đạt chứng nhận” thay cho review account setting hoặc app IDOR.

## 29. AI/LLM/OCR/annotation processor inventory

Với AI, input/output và data lifecycle có thêm những nhánh:

- User prompt và hệ thống hướng dẫn.
- Retrieved RAG passages/chunks/embeddings và metadata.
- Tool arguments, API context, agent action traces.
- Uploaded files/images/audio/video.
- Training/fine-tuning/evaluation examples.
- Human annotation/review.
- Model outputs/inferred sensitive scores.
- Provider request/abuse monitoring logs.
- Model cache, vector store, batch job outputs.
- External evaluators hoặc model routing subprocessors.

### Những câu inventory phải trả lời

1. Model/product endpoint cụ thể nào? Account, region, tier, version?
2. Purpose: inference hay training/evaluation/tuning? Có khác nhau theo API mode không?
3. Provider có được dùng customer inputs/outputs để train hoặc cải thiện model không theo contract/setting thực?
4. Log/retention của prompts, files, outputs và embeddings là gì?
5. Có human review, support access, abuse monitoring và subprocessors không?
6. Retrieval tool có filter theo tenant/source permission trước khi gửi context không?
7. Prompt có full profile hay chỉ cần few fields/status?
8. Có data-subject deletion/reclassification workflow tới vector/index/model artifacts không?
9. Model unlearning/erasure có giới hạn gì, được mô tả bằng evidence nào?
10. Egress to LLM có được kiểm bởi service policy và field classification không?

### Ví dụ

**Tác vụ:** phân loại ticket thành `ACCOUNT`, `BILLING`, `GENERAL`.

- Không cần gửi raw identity image, password, toàn bộ hồ sơ hoặc lịch sử giao dịch.
- Nếu ticket text cần gửi, đánh giá PII free text, redaction và allowed recipient.
- Lưu `requestRef`/policy metadata thay full prompt trong APM.
- Chỉ dùng approved model route; không tự chuyển qua vendor khác khi timeout.
- Kiểm logs, evaluation artifacts và external annotation.
- Model output có thể thành derived personal data nếu gắn subject, cần classification/retention.

Một nhãn “zero retention” hay “not used for training” phải được xác nhận **đúng product, endpoint, contract, account, settings và phiên bản hiện hành**; không suy từ tên vendor.

## 30. Shadow processors và unsanctioned SaaS

“Shadow processor” có thể xuất hiện khi một team tự đăng ký dịch vụ và gửi data mà procurement/privacy chưa biết.

### Dấu hiệu

- External domains không có vendor relationship ref.
- Developer dùng personal SaaS account với production API key.
- OAuth app đọc email/drive tickets ngoài scope.
- Slack/chat integration tự sao attachments.
- Browser extensions thu session content.
- Third-party crash SDK tự thu request body.
- Notebook plugin sync local dataframes.
- AI coding assistant dùng raw production files làm context.
- Marketing/analytics tag mới được deploy qua website.
- Storage replication rule tới unapproved account.
- Direct-to-vendor mobile SDK không đi qua server egress gateway.
- Partner webhooks thêm recipient mới không review.

### Ứng xử

1. Không kết luận “không có vendor trong inventory” nghĩa không có xử lý.
2. Tạm hạn chế đường transfer có rủi ro theo quy trình.
3. Xác định owner, actual data categories và history.
4. Review lawful purpose/contract/risk, không hợp thức hóa tự động.
5. Revoke keys/OAuth grants/permissions khi cần.
6. Xử lý historical copies và incident notifications theo nghĩa vụ.
7. Tạo relationship chỉ sau review; không gắn APPROVED trước.
8. Cải thiện self-service onboarding để giảm động lực dùng shadow tools.

## 31. Retention inventory cho từng loại bản sao

| Copy type | Mốc bắt đầu có thể dùng | Kiểm soát cần ghi |
| --- | --- | --- |
| Active processing data | Nhận/processing complete/purpose end | SLA/quy tắc cụ thể |
| Temporary uploads | Created/scan completed | Short TTL và orphan cleanup |
| Cached API responses | Generation/last approved use | TTL/invalidation/revoke |
| Message queues/DLQ | Published/failed time | Retention và replay gate |
| Audit logs | Event time | Evidence purpose, restricted access |
| Operational logs | Ingest time | No raw, bounded TTL |
| Object versions | Version created/noncurrent start | Version-specific cleanup |
| Backup/immutable copies | Recovery policy window | Restore gate/pending expiry |
| AI prompts/files/outputs | Per provider product terms | Log/training/retention review |
| Derived embeddings/index | Source revision/purpose status | Reclassification/deletion propagation |
| Test/sandbox copies | Test approval/session expiry | Production copy prohibition |
| Processor support evidence | Ticket close/case requirement | Restricted support retention |

Đừng ghi một field `deletedAt` không có target scope rồi coi mọi copy đã bị xử lý. **Retention là chính sách theo copy type và purpose**, không chỉ theo tên vendor hoặc tổng số ngày trong hợp đồng.

### Quy tắc giữ dữ liệu có thể mâu thuẫn

Khi business purpose đã hết nhưng có hold/backup obligation, có thể cần **restrict serving và controlled pending expiry** thay xóa ngay hoặc tiếp tục sử dụng dữ liệu tự do. Trạng thái cần thể hiện **lý do, thẩm quyền, scope, review date và giới hạn quyền**.

## 32. Deletion, return, correction và data subject workflows

Khi có yêu cầu xóa/correction/restriction phù hợp, inventory giúp xác định processor nào đã nhận data.

### Cần dữ liệu gì để route request?

- Subject/record/source asset refs (opaque, có quyền).
- Applicable processing relationships và downstream recipients.
- Data categories/fields/versions/derived artifacts.
- Source revisions/tombstones và request effective time.
- Policy/retention/hold decisions.
- Recipient-specific API hoặc contractual deletion mechanism.
- Subprocessor cascade/acknowledgment obligations.
- Logs/backup/immutable exception paths.
- Owner và response/verification deadline theo policy.
- Bằng chứng request sent/accepted/processed/verified.

### Không đồng nhất các trạng thái

| Event | Ý nghĩa hạn chế |
| --- | --- |
| `REQUEST_CREATED` | Yêu cầu đã tồn tại |
| `TRANSFER_SENT` | Gửi tới bên nhận |
| `HTTP_202_ACCEPTED` | Bên nhận nhận để xử lý theo API semantics |
| `PROCESSOR_ACK_RECEIVED` | Có phản hồi tiếp nhận |
| `PROCESSOR_COMPLETED_SCOPE` | Vendor xác nhận tác vụ trong scope của họ |
| `SUBPROCESSORS_RECONCILED` | Đã đối soát những bên thuộc phạm vi được biết |
| `ACTIVE_DATA_VERIFIED` | Phương pháp kiểm chỉ cho thấy active state |
| `BACKUP_PENDING_EXPIRY` | Backup còn theo obligation có hạn |
| `CLOSED_WITH_SCOPE` | Những tiêu chí đã định được kiểm |
| `UNKNOWN` | Thiếu visibility/evidence, cần owner |
| `PHYSICAL_MEDIA_ERASED` | Chỉ được tuyên bố nếu có phương pháp/chứng cứ riêng thực sự hỗ trợ |

Một vendor gửi `200 OK` chưa chứng minh **processor, subprocessor, backups và CDN caches** đã xóa mọi bytes. Tùy hợp đồng, tổ chức có thể dựa trên authenticated attestation cho những vùng không có direct API visibility; phải ghi **giới hạn** chứ không tự nhận đã kiểm vật lý.

## 33. Offboarding processor: chấm dứt xử lý và thu quyền

Offboarding gồm nhiều công việc:

1. Xác nhận service/purpose/contract scope chấm dứt.
2. Chặn tạo **new transfer**, webhooks, scheduled exports, data sync jobs.
3. Revoke API keys/OAuth grants/temporary support access/roles.
4. Tắt consumer subscription, CDC, batch connectors và SaaS SSO.
5. Inventory các dữ liệu đã gửi cùng source/copy references.
6. Quyết định **return/delete** theo contract và nghĩa vụ còn hiệu lực.
7. Kiểm backups/logs/DR copies, subprocessors và exceptions.
8. Không xóa dữ liệu còn legal hold trái approval.
9. Yêu cầu vendor attestation/ACK có scope và effective date.
10. Test old credentials thật sự không còn truy cập qua đường được kiểm.
11. Đối soát data trong customer-side caches/indexes/exports.
12. Vô hiệu hóa restore/replay dẫn tới reintroduction.
13. Lưu audit evidence trong hạn và quyền riêng.
14. Đóng relationship với status/verification rõ; giữ lịch sử cần thiết.
15. Cập nhật privacy/vendor records và thông báo theo quy trình.

### Không “delete vendor record” ngay

Nếu xóa inventory row khi hủy hợp đồng, tổ chức có thể **mất đường truy vết dữ liệu đã chuyển**. Chuyển `ACTIVE → OFFBOARDING → CLOSED_WITH_SCOPE`, lưu metadata lịch sử theo retention/evidence policy, không giữ secret hay raw PII vì mục đích audit.

## 34. Processor deletion manifest minh họa

```yaml
processor_deletion_manifest:
  schema_version: 1
  request_ref: DEL-PROC-DEMO-104
  relationship_ref: REL-OCR-DEMO-104
  source_asset_ref: DOC-DEMO-104
  source_revision: 19
  tenant_ref: TENANT-DEMO-A
  classification_ref: RESTRICTED_IDENTITY
  purpose_ref: CASE_VERIFICATION
  policy_ref: OCR-DATA-RETENTION-V3

  eligibility:
    approved_decision_ref: OWNER-DECISION-DEMO-104
    hold_check_ref: HOLD-CHECK-DEMO-104
    decision: ELIGIBLE

  targets:
    - target_ref: vendor_active_input
      operation_state: REQUEST_SENT
      verification_state: PROCESSOR_ACK_PENDING
    - target_ref: vendor_ocr_output
      operation_state: PROCESSOR_COMPLETED_SCOPE
      verification_state: CONTRACTUAL_ATTESTATION
    - target_ref: vendor_subprocessor_temporary_storage
      operation_state: RECONCILING
      verification_state: UNKNOWN
    - target_ref: vendor_logs_and_diagnostics
      operation_state: RESTRICTED_RETENTION_REVIEW
      verification_state: PENDING
    - target_ref: vendor_backup
      operation_state: CONTROLLED_PENDING_EXPIRY
      verification_state: RESTORE_GATE_ACK_PENDING
    - target_ref: our_search_rag_index
      operation_state: EXECUTED
      verification_state: VERIFIED

  overall:
    state: RECONCILING
    all_copies_deleted: false
    responsible_owner_role: processor-lifecycle-owner
```

Chỉ là **dữ liệu synthetic**. Một target được vendor xác nhận theo hợp đồng không biến tất cả targets thành **physical purge verified**. Giữ scope mỗi bản, method và thời điểm. Với `UNKNOWN`, phải có owner/retry/escalation; không cho hệ thống tự đổi sang `VERIFIED` để đóng ticket.

## 35. YAML inventory policy mẫu

Dưới đây là một **policy specification để review**, **không phải cấu hình tự chạy trên cloud/IAM/SaaS**.

```yaml
data_processor_inventory_policy:
  policy_id: PROCESSOR-INVENTORY-V1
  state: DRAFT_FOR_REVIEW
  module_scope: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
  owner_role: privacy-data-governance-owner

  registry:
    required_units:
      - legal_entity
      - service_and_account
      - processing_relationship
      - processing_activity
      - data_flow
      - subprocessor_relation
      - copy_target
      - contract_and_evidence
    relationship_unique_scope:
      - processor_ref
      - service_ref
      - activity_ref
      - environment_ref
      - policy_version
    missing_owner_action: REVIEW_REQUIRED
    unknown_data_categories_action: RESTRICT_UNTIL_VERIFIED

  purpose_and_minimization:
    activity_and_instruction_ref: required
    subject_and_data_category_ref: required
    field_allowlist_ref: required
    secondary_use: prohibited_unless_separately_approved
    recipient_and_tenant_scope: required
    sensitive_field_transfer_requires_review: true
    direct_secrets_in_inventory: prohibited

  contracts:
    role_assessment: required
    signed_contract_scope: required_where_applicable
    dpa_review: required_where_applicable
    subprocessor_obligations: required
    international_transfer_review: conditional_on_scope
    incident_and_deletion_terms: required_where_applicable

  technical:
    account_and_region_match_approved: required
    egress_destination_allowlist: required
    scoped_workload_identity: required
    default_raw_payload_logging: forbidden
    backup_and_replica_inventory: required
    support_privileged_access_review: required
    production_copy_to_test: prohibited_by_default

  lifecycle:
    onboarding_before_production_transfer: required
    periodic_review_ref: PROCESSOR-RISK-CADENCE
    change_review_triggers:
      - data_category_added
      - source_or_recipient_added
      - subprocessor_changed
      - processing_location_changed
      - product_or_ai_feature_changed
      - retention_or_backup_changed
      - security_incident
      - contract_expiration
    on_suspension: block_new_egress_and_review
    offboarding: revoke_return_delete_reconcile
    per_target_deletion_evidence: required
    restore_gate_for_old_copies: required

  monitoring:
    approved_vs_actual_reconciliation: required
    unknown_vendor_egress: alert_and_restrict
    schema_or_field_drift: alert_and_review
    contract_expiry: alert_and_review
    processor_ack_pending: track_with_owner
    no_raw_pii_in_audit: true
    synthetic_canary_tests: required
    pending_unknown_reported_explicitly: true

  governance:
    reviewed_by_role_refs:
      - data-owner
      - privacy-and-legal
      - security-risk
      - procurement
      - service-owner
    approval_ref: null
    effective_at: null
    next_review_ref: null
```

### Từ policy sang enforcement

- `egress_destination_allowlist` cần mapping vào gateway/network/service identities.
- `field_allowlist_ref` cần DTO/schema/projection và runtime payload tests.
- `contract_expiry` phải có event/cadence và owner; không thể chỉ là dòng ghi chú.
- `subprocessor_changed` phải có nguồn notice/list diff và trigger.
- `backup_and_replica_inventory` cần actual destination/region/retention discovery.
- `production_copy_to_test` phải có IAM/network/CI guardrails.
- `per_target_deletion_evidence` cần phương thức xác minh và external acknowledgment phù hợp.
- `approval_ref: null` nghĩa là policy mẫu **chưa được phê duyệt**.

## 36. JSON Schema cho một processing relationship record

Schema sau chỉ kiểm cấu trúc; phần identity/role/approval phải do backend xác minh.

```json
{
  "$schema": "https://json-schema.org/draft/2020-12/schema",
  "title": "ProcessorRelationshipV1",
  "type": "object",
  "additionalProperties": false,
  "required": [
    "schemaVersion",
    "relationshipRef",
    "processorRef",
    "serviceRef",
    "processingActivityRef",
    "purposeRef",
    "roleCode",
    "dataCategoryRefs",
    "classificationRefs",
    "fieldAllowlistRef",
    "destinationRef",
    "status",
    "policyVersion"
  ],
  "properties": {
    "schemaVersion": {
      "const": 1
    },
    "relationshipRef": {
      "type": "string",
      "pattern": "^REL-[A-Z0-9-]+$",
      "maxLength": 100
    },
    "processorRef": {
      "type": "string",
      "maxLength": 100
    },
    "serviceRef": {
      "type": "string",
      "maxLength": 100
    },
    "processingActivityRef": {
      "type": "string",
      "maxLength": 100
    },
    "purposeRef": {
      "type": "string",
      "maxLength": 100
    },
    "roleCode": {
      "enum": [
        "PROCESSOR",
        "SUBPROCESSOR",
        "INDEPENDENT_CONTROLLER",
        "JOINT_CONTROLLER",
        "REVIEW_REQUIRED"
      ]
    },
    "dataCategoryRefs": {
      "type": "array",
      "minItems": 1,
      "maxItems": 50,
      "uniqueItems": true,
      "items": {
        "type": "string",
        "maxLength": 100
      }
    },
    "classificationRefs": {
      "type": "array",
      "minItems": 1,
      "uniqueItems": true,
      "items": {
        "type": "string",
        "maxLength": 100
      }
    },
    "subjectCategoryRefs": {
      "type": "array",
      "uniqueItems": true,
      "items": {
        "type": "string",
        "maxLength": 100
      }
    },
    "fieldAllowlistRef": {
      "type": "string",
      "maxLength": 100
    },
    "destinationRef": {
      "type": "string",
      "maxLength": 100
    },
    "contractRef": {
      "type": "string",
      "maxLength": 100
    },
    "dpaRef": {
      "type": "string",
      "maxLength": 100
    },
    "retentionPolicyRef": {
      "type": "string",
      "maxLength": 100
    },
    "riskReviewRef": {
      "type": "string",
      "maxLength": 100
    },
    "approvalRef": {
      "type": ["string", "null"],
      "maxLength": 100
    },
    "status": {
      "enum": [
        "DISCOVERED",
        "REVIEW_REQUIRED",
        "CONDITIONALLY_APPROVED",
        "APPROVED",
        "ACTIVE",
        "SUSPENDED",
        "OFFBOARDING",
        "CLOSED_WITH_SCOPE"
      ]
    },
    "policyVersion": {
      "type": "integer",
      "minimum": 1
    }
  }
}
```

### Giới hạn

1. `additionalProperties: false` giúp chặn extra fields **nếu validation thực sự chạy**.
2. Schema chưa có nested subprocessor/flow arrays; cần catalog quan hệ riêng.
3. `approvalRef` hợp lệ về kiểu không chứng minh có approval.
4. Một client có thể gửi `status=APPROVED`; backend phải **tự quyết và chặn mass assignment**.
5. `dataCategoryRefs` là chuỗi; không chứng minh field set thực khớp.
6. `roleCode` là nhận định nghiệp vụ/pháp lý có review, không suy tự động từ enum.
7. Không có raw contact emails, keys hoặc payload trong schema này; dùng refs.
8. Trước khi triển khai, cần kiểm database transactions, history, foreign keys, actual IAM/egress và evidence.
9. Validator `format/date-time` nếu bổ sung có khác nhau giữa sản phẩm/version.
10. Một record hợp lệ schema vẫn có thể sai purpose/recipient/retention.

## 37. SQL relational model cho processor inventory

Một cách thiết kế là **tách pháp nhân, dịch vụ, relationship và subprocessor edges**. SQL dưới đây minh họa trên PostgreSQL; không phải migration production hoàn chỉnh.

```sql
CREATE TABLE processor_legal_entities (
    processor_ref         TEXT PRIMARY KEY,
    legal_entity_ref      TEXT NOT NULL UNIQUE,
    display_name          TEXT NOT NULL,
    vendor_owner_ref      TEXT NOT NULL,
    lifecycle_state       TEXT NOT NULL,
    created_at            TIMESTAMPTZ NOT NULL DEFAULT NOW()
);

CREATE TABLE processor_services (
    service_ref           TEXT PRIMARY KEY,
    processor_ref         TEXT NOT NULL
        REFERENCES processor_legal_entities (processor_ref),
    product_code          TEXT NOT NULL,
    customer_account_ref  TEXT NOT NULL,
    environment_ref       TEXT NOT NULL,
    contract_ref          TEXT,
    active_from           TIMESTAMPTZ,
    active_until          TIMESTAMPTZ,
    UNIQUE (processor_ref, product_code,
            customer_account_ref, environment_ref)
);

CREATE TABLE processor_relationships (
    relationship_ref        TEXT PRIMARY KEY,
    service_ref             TEXT NOT NULL
        REFERENCES processor_services (service_ref),
    processing_activity_ref TEXT NOT NULL,
    purpose_ref             TEXT NOT NULL,
    role_code               TEXT NOT NULL,
    data_classification_ref TEXT NOT NULL,
    field_allowlist_ref     TEXT NOT NULL,
    destination_ref         TEXT NOT NULL,
    retention_policy_ref    TEXT,
    policy_version          INTEGER NOT NULL
        CHECK (policy_version >= 1),
    approval_ref            TEXT,
    lifecycle_state         TEXT NOT NULL,
    approved_effective_at   TIMESTAMPTZ,
    next_review_at          TIMESTAMPTZ
);

CREATE TABLE processor_data_categories (
    relationship_ref TEXT NOT NULL
        REFERENCES processor_relationships (relationship_ref),
    category_ref     TEXT NOT NULL,
    PRIMARY KEY (relationship_ref, category_ref)
);

CREATE TABLE processor_locations (
    relationship_ref TEXT NOT NULL
        REFERENCES processor_relationships (relationship_ref),
    location_ref     TEXT NOT NULL,
    location_role    TEXT NOT NULL,
    PRIMARY KEY (
        relationship_ref, location_ref, location_role
    )
);

CREATE TABLE subprocessor_edges (
    parent_relationship_ref TEXT NOT NULL
        REFERENCES processor_relationships (relationship_ref),
    child_relationship_ref  TEXT NOT NULL
        REFERENCES processor_relationships (relationship_ref),
    review_ref               TEXT NOT NULL,
    effective_at             TIMESTAMPTZ NOT NULL,
    relation_state           TEXT NOT NULL,
    PRIMARY KEY (
        parent_relationship_ref,
        child_relationship_ref,
        effective_at
    ),
    CHECK (parent_relationship_ref <> child_relationship_ref)
);
```

### Giới hạn của schema

- `CHECK parent <> child` không chặn **chu trình dài** như A→B→C→A; cần kiểm graph.
- Foreign keys không tự chứng minh child relationship đúng role hay purpose.
- `display_name` có thể có thông tin doanh nghiệp; giới hạn quyền và log.
- Relationship lifecycle/version history cần immutable audit hoặc temporal history.
- Có thể cần approved scope snapshots, contract revisions, actual data-flow/asset copies và event outbox tables riêng.
- `UNIQUE` không áp đủ cho legal entity merger/account alias issues.
- Retention/due dates và approval states cần **business rule kiểm ở service/DB**.
- Row-level security/multi-tenant isolation cho inventory tự nó vẫn cần thiết nếu có nhiều business units.
- Chưa gồm access control cho đọc/ghi inventory, encryption, secrets references và DR.
- Mọi IDs nên là opaque refs; **không lấy email người liên hệ làm primary key**.

### Query: relationships ACTIVE nhưng chưa có approval

```sql
SELECT
    relationship_ref,
    service_ref,
    processing_activity_ref,
    purpose_ref,
    destination_ref
FROM processor_relationships
WHERE lifecycle_state = 'ACTIVE'
  AND approval_ref IS NULL;
```

Đây là **candidate finding** chứ chưa chứng minh vi phạm trong mọi hệ; có thể có exemption/approval nằm ở nguồn riêng. Cần reconcile authoritative approval state trước khi quyết định, nhưng **không mặc định cho phép chuyển tiếp** trong khoảng chưa xác định.

## 38. Actual egress và approved scope: dữ liệu nào cần so sánh?

Một event kiểm tra transfer có thể gồm:

```json
{
  "eventType": "processor_transfer_observed",
  "eventRef": "EVT-PROC-DEMO-104",
  "relationshipRef": "REL-OCR-DEMO-104",
  "destinationRef": "OCR-ENDPOINT-APPROVED",
  "environmentRef": "PRODUCTION",
  "tenantScopeRef": "TENANT-SCOPE-DEMO-A",
  "fieldSetRef": "OCR-INPUT-MIN-V2",
  "dataCategoryRefs": ["IDENTITY_IMAGE"],
  "sourceRevision": 19,
  "policyVersion": 3,
  "decision": "ALLOW",
  "executionState": "OBSERVED",
  "observedAt": "2026-11-30T10:20:00+07:00"
}
```

### Không đồng nhất claimed và observed values

- **Claimed by application:** service tự gửi `fieldSetRef`.
- **Observed by gateway:** URL/method, bytes, TLS, authentication identity.
- **Observed by payload validator:** fields/content categories tại boundary có quyền parse.
- **Contract-approved:** relation/version/data class/recipient/region được duyệt.
- **Verified on processor side:** target account/region/retention configuration theo capability.
- **Unknown:** vendor backups, internal access hoặc encrypted fields chưa thấy.

Một event tự khai `ALLOW` không phải bằng chứng payload chỉ chứa fields hợp lệ. Với dữ liệu nhạy cảm, cần **instrumentation tại vị trí có khả năng kiểm field set** và synthetic negative tests; đồng thời không lưu raw payload để “chứng minh”.

### Mapping contracts trong chính sách

```text
approved_relationship_ref
  ↔ authenticated producer identity
  ↔ endpoint/service account
  ↔ field_allowlist_version
  ↔ source data classification/purpose
  ↔ approved storage/support/subprocessor locations
  ↔ time-bounded security approval
```

Nếu một vế thay đổi, đánh giá lại; không chỉ sửa tên endpoint trong registry.

## 39. Python: validate manifest và phát hiện relationship không hợp lệ

Đoạn này chỉ dùng **metadata tổng hợp**, không gọi vendor, không đọc production data, không tự approve.

```python
from dataclasses import dataclass
from enum import Enum
from typing import Iterable

class Decision(str, Enum):
    BLOCK = "BLOCK"
    REVIEW = "REVIEW"
    ELIGIBLE_FOR_GATE_CHECK = "ELIGIBLE_FOR_GATE_CHECK"

@dataclass(frozen=True)
class Relationship:
    ref: str
    processor_ref: str
    activity_ref: str
    purpose_ref: str
    role: str
    status: str
    approval_ref: str | None
    allowed_categories: frozenset[str]
    allowed_destinations: frozenset[str]
    subprocessors_reviewed: bool

@dataclass(frozen=True)
class TransferIntent:
    relationship_ref: str
    data_categories: frozenset[str]
    destination_ref: str
    purpose_ref: str

def evaluate(
    rel: Relationship | None,
    intent: TransferIntent
) -> Decision:
    if rel is None:
        return Decision.BLOCK
    if rel.ref != intent.relationship_ref:
        return Decision.BLOCK
    if rel.status != "ACTIVE" or not rel.approval_ref:
        return Decision.BLOCK
    if not rel.processor_ref or not rel.activity_ref:
        return Decision.REVIEW
    if rel.role not in {"PROCESSOR", "SUBPROCESSOR"}:
        return Decision.REVIEW
    if not rel.subprocessors_reviewed:
        return Decision.REVIEW
    if intent.purpose_ref != rel.purpose_ref:
        return Decision.BLOCK
    if not intent.data_categories.issubset(
        rel.allowed_categories
    ):
        return Decision.BLOCK
    if intent.destination_ref not in rel.allowed_destinations:
        return Decision.BLOCK
    return Decision.ELIGIBLE_FOR_GATE_CHECK

approved = Relationship(
    ref="REL-TEST-104",
    processor_ref="PROCESSOR-TEST-A",
    activity_ref="ACT-TEST-OCR",
    purpose_ref="CASE_VERIFICATION",
    role="PROCESSOR",
    status="ACTIVE",
    approval_ref="APPROVAL-TEST-104",
    allowed_categories=frozenset({"IDENTITY_IMAGE"}),
    allowed_destinations=frozenset({"OCR-TEST-ENDPOINT"}),
    subprocessors_reviewed=True
)

ok = TransferIntent(
    relationship_ref="REL-TEST-104",
    data_categories=frozenset({"IDENTITY_IMAGE"}),
    destination_ref="OCR-TEST-ENDPOINT",
    purpose_ref="CASE_VERIFICATION"
)

unexpected = TransferIntent(
    relationship_ref="REL-TEST-104",
    data_categories=frozenset({
        "IDENTITY_IMAGE", "CONTACT_EMAIL"
    }),
    destination_ref="OCR-TEST-ENDPOINT",
    purpose_ref="CASE_VERIFICATION"
)

assert evaluate(approved, ok) is Decision.ELIGIBLE_FOR_GATE_CHECK
assert evaluate(approved, unexpected) is Decision.BLOCK
assert evaluate(None, ok) is Decision.BLOCK
```

### Vì sao hàm không trả `ALLOW`?

`ELIGIBLE_FOR_GATE_CHECK` nghĩa là manifest phù hợp một số ràng buộc, **chưa đủ thực thi**. Trước khi gửi cần kiểm:

- Trusted actor/service identity và authorization theo tenant/subject.
- Approval signature/effective time/expiry, role source of truth.
- Source classification và field set **thực**, không chỉ string do caller khai.
- Allowed support/transfer locations, subprocessor graph và policy version hiện hành.
- Destination TLS/config, rate/volume, logging, retention.
- Incident suspension/hold/blocked override.
- Replay/duplicate transfer và recipient purpose.
- Vendor/account config khác service name.
- Audit không raw, execution evidence.

Production phải có **policy engine và gateway được tin cậy**, không dùng client-supplied `approvalRef` để cho qua. Nếu không kiểm được actual recipient hoặc fields, fail safely và yêu cầu review.

## 40. Subprocessor graph: tránh chu trình và thiếu đường đi

Subprocessor inventory có thể được biểu diễn như graph có cạnh `parent processing relationship → child processing relationship`.

### Các kiểm tra

1. Child phải được xác định pháp nhân và service cụ thể.
2. Child có data categories/operations nằm trong authorization chain được áp dụng.
3. Child location/region có thuộc scope đã review không?
4. Không có self-edge hoặc chu trình không hợp lệ; phát hiện bằng graph traversal.
5. Parent đã có hợp đồng/ủy quyền subprocessing áp dụng?
6. Child có thể dùng subprocessor khác không, và visibility đến đâu?
7. Khi parent bị offboard, phải kiểm các children còn giữ copies.
8. Ghi effective dates để tái dựng chains tại thời điểm sự cố.
9. Distinguish **shared infrastructure supplier** với actual child processor theo activity.
10. Đối soát vendor list với thực tế, không coi mọi company trong corporate group là tự động được phép.

### Pseudocode traversal

```text
walk(relationship_ref, visited, path):
    if relationship_ref in path:
        report_cycle(path + relationship_ref)
        return
    add relationship_ref to path
    for each approved_or_observed_child:
        verify role, purpose, data categories, location, dates
        walk(child, visited, path)
    remove relationship_ref from path
```

Cần gắn **visited** và **path** đúng để phân biệt graph có shared child hợp lệ với cycle. Pseudocode chỉ giúp nhận diện; **không chứng minh quan hệ hợp đồng hoặc xóa mọi bản**, nhất là khi vendor không công bố lower tiers.

## 41. Java/Spring Boot: service boundary ngăn unapproved vendor egress

Một tích hợp nên có bước resolve processing relationship trước khi gửi data ra ngoài:

```java
package example.processorinventory;

public record VerifiedWorkload(
    String serviceRef,
    String tenantScopeRef,
    String approvedPurposeRef
) {}

public record TransferRequest(
    String relationshipRef,
    String sourceAssetRef,
    String requestedOperation
) {}

public record TransferDecision(
    boolean eligible,
    String policyRef,
    String reasonCode,
    String approvedFieldSetRef,
    String destinationRef
) {}
```

Service minh họa:

```java
package example.processorinventory;

public final class ProcessorTransferService {
    private final RelationshipRegistry registry;
    private final DataTransferPolicy policy;
    private final SourceProjectionService projector;
    private final AuthorizedEgressGateway egress;
    private final TransferAudit audit;

    public ProcessorTransferService(
        RelationshipRegistry registry,
        DataTransferPolicy policy,
        SourceProjectionService projector,
        AuthorizedEgressGateway egress,
        TransferAudit audit
    ) {
        this.registry = registry;
        this.policy = policy;
        this.projector = projector;
        this.egress = egress;
        this.audit = audit;
    }

    public void transfer(
        VerifiedWorkload caller,
        TransferRequest requested
    ) {
        var relationship = registry.requireActiveAndApproved(
            requested.relationshipRef()
        );

        TransferDecision decision = policy.evaluate(
            caller,
            requested.sourceAssetRef(),
            requested.requestedOperation(),
            relationship
        );

        if (!decision.eligible()) {
            audit.denied(
                relationship.relationshipRef(),
                decision.reasonCode()
            );
            throw new SecurityException("PROCESSOR_TRANSFER_DENIED");
        }

        // Projection do server quyết định, không lấy raw entity.
        var minimalPayload = projector.buildAuthorizedPayload(
            requested.sourceAssetRef(),
            decision.approvedFieldSetRef(),
            caller.tenantScopeRef(),
            caller.approvedPurposeRef()
        );

        // Gateway cần enforce destination, TLS, account/region,
        // credentials và no-raw logs ở runtime.
        egress.sendApproved(
            decision.destinationRef(),
            minimalPayload,
            decision.policyRef()
        );

        audit.transferAttempted(
            relationship.relationshipRef(),
            decision.policyRef()
        );
    }
}
```

Các interfaces `RelationshipRegistry`, `DataTransferPolicy`, `SourceProjectionService`, `AuthorizedEgressGateway`, `TransferAudit` và model của `relationship` là minh họa, **không phải code standalone/production-ready**. Thực tế cần:

- Trusted security context, not input-controlled tenant/purpose.
- Atomic/version-aware checks để tránh relationship bị suspended giữa decision và send.
- Data content/classification validation, size/field allowlist.
- Endpoint SSRF protections, authenticated destination, timeouts/retries/idempotency.
- No raw retry/DLQ/APM logs, response handling và receipt semantics.
- Egress credentials scoped per service/product/account.
- Audit các trạng thái **attempted/sent/accepted/verified**, không coi một invocation là delivery chắc chắn.
- Tracing metadata không chứa raw payload/headers/secrets.
- Tenant permissions/subject restrictions và processor-specific retention.
- Test token/subprocessor/region changes, cross-tenant and fail-closed paths.

**Policy engine không thay source data minimization; projector không thay egress authorization.** Cần cả hai.

## 42. Processor inventory trong kiến trúc multi-tenant

Một SaaS platform có thể xử lý dữ liệu thay mặt nhiều khách hàng (tenants). Inventory không nhất thiết tạo hàng triệu duplicate records nhưng phải hỗ trợ **scope chính xác**.

### Câu hỏi

- Vendor có được dùng chung cho mọi tenants hay chỉ vài tenants đã bật feature?
- Mỗi tenant thuộc quốc gia/contract/processing purpose nào?
- Có tenant-specific opt-out/subprocessor restrictions không?
- Dữ liệu có được gửi với service account dùng chung qua backend proxy?
- Vendor account/project có tenant isolation không?
- Một lỗi mapping `tenantRef` có thể gửi data của tenant A sang account của tenant B?
- Data residency/backup của từng tenant có khác?
- Khi tenant offboards, có xác định đúng copies/recipient accounts không?
- Vendor có truy cập aggregate across tenants cho secondary analytics không?
- Test không được dùng real tenant data để validate mapping nếu synthetic đủ.

### Quy ước

Lưu một **relationship template** khi các điều kiện dùng chung, nhưng có **tenant activation/exception mapping** và nguồn authoritative. Không tin client gửi `tenant=US` để tự chọn vendor region; backend phải kiểm tenant/resource authorization và binding.

## 43. Incident response dùng processor inventory

Khi có sự cố, inventory cần trả lời ngay:

- Những processors/children nào nhận loại data bị ảnh hưởng?
- Data categories/subjects/tenants và source time window?
- Có external API, CDN, broker, object/log/AI copies?
- Vendor/account/region/location/privileged access?
- Contract notification duties và security contact chính xác?
- Primary và subprocessor incident scope có khác?
- Credentials/permissions cần revoke?
- Files/versions/prompts/outputs đã chuyển đi?
- Có backup/immutable retention và legal hold không?
- Có thể yêu cầu delete/return/correct và nhận evidence bằng cách nào?

### Runbook

1. Xác định incident source/asset refs và classification.
2. Query inventory theo **activity/data category/recipient/version**.
3. Xác minh actual egress telemetry, không chỉ intended recipients.
4. Khoanh vùng và chặn transfer/cấp quyền mới.
5. Revoke/rotate keys, webhook subscriptions và support access nếu cần.
6. Thông báo vendor và các owners theo contractual/legal review.
7. Ghi bounded metadata; không gửi full raw payload vào incident ticket.
8. Phân loại affected copies gồm logs, retry/DLQ, backups, processors.
9. Thu vendor incident facts/ACK theo scope, phân biệt tentative và verified.
10. Đánh giá data subject/regulatory notice theo nghĩa vụ và thẩm quyền.
11. Remediate access, purposes, data fields, region, subprocessor/contract drift.
12. Reconcile per-target evidence và unresolved status; ghi limitations.
13. Chạy synthetic negative regression và policy drift tests.
14. Cập nhật inventory/approval; review processor relationship tiếp tục hay offboard.

Nếu inventory chỉ có company name và email procurement, incident sẽ mất thời gian truy tìm account, API token, product tier, data categories và child recipients.

## 44. Ma trận kiểm thử processor inventory

| Kịch bản | Kết quả mong đợi |
| --- | --- |
| Vendor chưa có relationship nhưng API egress xuất hiện | ALERT + BLOCK/REVIEW |
| Vendor master APPROVED, activity chưa được duyệt | Không gửi dữ liệu activity mới |
| Product đúng, account/region sai | Block và điều tra |
| Contract expired nhưng connector còn ACTIVE | Suspend/review theo policy |
| Service gửi field ngoài approved allowlist | Deny payload/incident review |
| Mail vendor nhận identity image | Deny unnecessary transfer |
| OCR vendor nhận full customer profile | Minimize/reject |
| APM vendor nhận Authorization/Cookie | No-raw policy fail |
| RAG tool gửi retrieved document sai tenant | Deny trước egress |
| AI provider chuyển model route tới vendor chưa duyệt | Block fallback/trigger review |
| Vendor bật model-training secondary use | Review purpose/contract, không tự mở |
| Processor thêm subprocessor mới | Change review trước affected flow |
| Subprocessor list không có version/date | Evidence gap |
| Vendor backup region mới xuất hiện | Transfer/residency review |
| Remote support location ngoài approved scope | Access/location review |
| Processor role chưa rõ trong một activity | REVIEW_REQUIRED |
| Một vendor vừa processor vừa controller ở hai activities | Tách relationships/assessments |
| Processor liên hệ child mà không có authorized edge | Block/review |
| Subprocessor graph có cycle A→B→A | Validation finding |
| Child nhận data category ngoài parent scope | Block/review |
| DPA signed nhưng không đúng service tier | Contract scope fail |
| Audit report expired hoặc scope không đúng | Review, không tự APPROVED |
| Service account dùng wildcard cross-tenant | IAM control fail |
| Direct mobile SDK bypass gateway | Discover/authorize riêng |
| Webhook domain đổi ngoài registry | Destination drift |
| Provider support session hết hạn nhưng vẫn active | Revoke/escalate |
| Retention policy 7 ngày, log config 90 ngày | Policy drift |
| Processor trả deletion HTTP 202 | Request accepted, không all copies verified |
| Processor ACK RECEIVED mà subprocessor chưa xử lý | PENDING |
| Source object delete marker nhưng old versions còn | Version-aware review |
| Vendor backup immutable chưa hết hạn | CONTROLLED_PENDING_EXPIRY |
| Processor không thể liệt kê backup nội bộ | Limited visibility, not VERIFIED physical purge |
| Offboarding nhưng OAuth grant còn | Closure test fail |
| Offboarding nhưng retry job còn gửi data | Closure test fail |
| Legacy production copy trong SaaS sandbox | Incident review |
| Vendor security attestation nhưng customer config sai | Runtime test fail |
| Egress scanner không đọc encrypted payload | UNKNOWN field-content coverage |
| DLP detector không thấy OCR PII | Không hạ classification mặc định |
| SQL query JOIN chỉ theo caseRef bỏ tenant | Cross-tenant risk |
| Contract approve update nhưng prod policy chưa thay | Drift/reconciliation |
| Unregistered CI plugin gửi code/data | Shadow processor finding |
| Test synthetic canary không leak trong scoped endpoints | PASS chỉ trong phạm vi |
| Verifier thiếu IAM đọc object versions | UNKNOWN, không PASS |
| Xóa record inventory khi offboard | Audit/lineage history test fail |
| Relationship không có owner/review date | Incomplete inventory |
| Renewal tự động được coi approval privacy mới | Review current scope/changes |
| Vendor response đã xóa active nhưng backups còn | Không báo all copies deleted |

### Thiết kế test

- Có **positive tests** cho approved field flow, approved service, effective contract và valid recipient.
- Có **negative tests** cho unknown provider, extra fields, wrong region, cross-tenant, revoked credentials, expiry, child scope.
- Test **state transitions** onboarding→active→change→suspended→offboard.
- Test **runtime behavior** trên synthetic resources, không gửi PII thật để “thử”.
- Test **delayed/duplicate events**, source revision/tombstones, retry/DLQ.
- Test **readback/visibility limitations** và missing evidence.
- Lưu test run/ref/time/policy version, không chỉ `passed=true`.

## 45. Synthetic canary cho đường xử lý bên thứ ba

Một canary tổng hợp cho test:

```json
{
  "assetRef": "DOC-TEST-104",
  "tenantRef": "TENANT-TEST-A",
  "purposeRef": "CASE_VERIFICATION",
  "classificationRef": "RESTRICTED_TEST",
  "fakeContact": "processor-canary@example.test",
  "fakeDocumentText": "SYNTHETIC_PROCESSOR_CANARY_9K4",
  "fakeSecret": "FAKE_PROCESSOR_TOKEN_9K4",
  "sourceRevision": 11
}
```

### Assertions

```text
GIVEN a test source classified RESTRICTED_TEST
 AND approved processor relationship REL-OCR-TEST-104
WHEN the approved field projection is transferred
THEN recipient receives only allowed test fields
 AND egress metadata links relationshipRef/policyVersion
 AND no raw secrets are logged

GIVEN an unregistered processor endpoint
WHEN a service attempts an outbound request
THEN transfer is blocked/reviewed
 AND decision metadata is audited without raw payload

GIVEN a processor has a new unapproved subprocessor
WHEN change notice is received
THEN affected transfer scope is reviewed
 AND inventory does not mark new child APPROVED automatically

GIVEN processor activity is EMAIL_DELIVERY
WHEN payload contains fake identity document body
THEN field-to-purpose policy denies extra category

GIVEN a revoked integration token remains configured
WHEN test calls after offboarding run
THEN outgoing requests fail in scoped test environment
 AND active access state is reconciled

GIVEN source revision 11 was deleted at revision 12
WHEN old event is replayed through test broker
THEN stale event cannot re-create derived data
 AND processor lifecycle state is rechecked

GIVEN vendor receipt says REQUEST_RECEIVED
WHEN deletion report is produced
THEN pending subprocessor/backup targets remain PENDING/UNKNOWN
 AND all_copies_deleted remains false
```

**Không đưa production secret hoặc hồ sơ thật vào canary.** Không thấy canary ở một vendor log không chứng minh dữ liệu đã được xóa trong mọi internal backups; ghi **test principal, endpoints, contract/policy versions, observed sinks và visibility limits**.

## 46. Audit evidence cho inventory lifecycle

Một event minh họa:

```json
{
  "eventType": "processor_relationship_decision",
  "eventRef": "AUDIT-PROC-DEMO-104",
  "relationshipRef": "REL-OCR-DEMO-104",
  "serviceRef": "SERVICE-OCR-DEMO",
  "activityRef": "ACT-CASE-VERIFICATION",
  "policyRef": "PROCESSOR-INVENTORY-V1",
  "reviewRef": "REVIEW-DEMO-104",
  "actorRef": "REVIEWER-DEMO-04",
  "decision": "REVIEW_REQUIRED",
  "reasonCode": "SUBPROCESSOR_LOCATION_UNKNOWN",
  "executionState": "TRANSFER_NOT_PERMITTED",
  "effectiveAt": "2026-11-30T11:00:00+07:00"
}
```

### Tách bốn loại evidence

1. **Governance decision:** role/purpose/approval được duyệt ra sao.
2. **Technical configuration:** IAM/egress/region/log/retention đã cấu hình.
3. **Execution observation:** dữ liệu nào được phép đi và observed transfer ở đâu.
4. **Target verification:** có bằng chứng gì từ processor/subprocessor về state/deletion/return.

Một screenshot contract không chứng minh cài đặt SaaS đang đúng. Một API call `200` không chứng minh quyền xử lý có căn cứ. Một dashboard `zero transfers` không chứng minh vendor không còn historical copies.

### Bảo vệ bản thân inventory

Audit có các refs gắn data subject, tenant, incident/case, contract, privileges. Áp access, audit truy cập, retention, backup và no-raw body policy riêng; không đưa credentials hoặc raw customer data vào record để “tiện điều tra”.

## 47. Metrics/KPI cho processor inventory

| Metric | Câu hỏi quản trị |
| --- | --- |
| `processor_relationship_coverage` | Bao nhiêu hoạt động có đầy đủ relationship record? |
| `observed_unregistered_egress` | Có bao nhiêu đường xử lý chưa được phê duyệt? |
| `field_purpose_mapping_coverage` | Bao nhiêu data fields có purpose và recipient? |
| `data_classification_coverage` | Mọi outbound flows có classification? |
| `role_assessment_pending` | Activities nào chưa xác định vai trò pháp lý/chức năng? |
| `active_without_approval_ref` | Có active flow chưa có approval có thẩm quyền? |
| `dpa_contract_expiry_backlog` | Hợp đồng sắp/hết hạn chưa review? |
| `risk_review_overdue` | High-risk processors chưa reassess? |
| `subprocessor_review_coverage` | Child services có scope/date và owner không? |
| `new_subprocessor_notices_pending` | Thay đổi chưa được quyết định? |
| `unapproved_region_access` | Có transfer/support access ngoài locations? |
| `account_config_policy_drift` | Actual SaaS/cloud settings lệch approved? |
| `over_collected_fields_to_processors` | Gửi field ngoài purpose? |
| `excessive_vendor_privileges` | Keys/service accounts có quá quyền? |
| `raw_data_in_vendor_telemetry` | Logs/trace có PII không cần? |
| `processor_secondary_use_findings` | Có model training/analytics ngoài purpose? |
| `retention_mismatch_cases` | Actual retention dài hơn approved? |
| `offboarded_active_credentials` | Grants còn hoạt động sau termination? |
| `processor_deletion_ack_pending` | Target chưa xác nhận? |
| `subprocessor_unknown_copy_targets` | Không biết số/vị trí bản sao? |
| `backup_restore_reconciliation_failures` | Có hồi sinh data sau restore? |
| `synthetic_canary_leak_findings` | Transfer sai trong phạm vi kiểm? |
| `evidence_expiry_overdue` | Assessment/attestation quá cũ? |
| `incident_affected_processor_resolution_time` | Tra tìm affected recipients nhanh thế nào? |

### Đo thế nào không tự gây rủi ro?

- Aggregate theo opaque relationship refs/category, không phát raw PII lên dashboard.
- Không dùng field `customerEmail` làm metrics label.
- Định nghĩa **mẫu số** và coverage: observed cloud resources hay toàn tổ chức?
- Ghi last verified time và confidence/source of evidence.
- Không tự coi zero findings là zero risk nếu chưa giám sát vendor logs, direct SDKs hoặc backups.
- Lưu owner và deadline cho `UNKNOWN/PENDING` để có hành động.

## 48. Quản trị evidence theo thời gian và thay đổi hợp đồng

Một supplier có thể được duyệt năm trước nhưng:

- DPA thay version/terms.
- Service tier thêm feature “AI assist”.
- Support access chuyển quốc gia.
- New retention default được bật.
- Old data processor được thay bằng công ty con.
- Subprocessor A1 bị thay A2.
- Account admin bật export logs.
- Customer mở module mới gửi trường khác.
- Security report hết phạm vi/không còn mới.
- Data owner của use case đã chuyển nhóm.
- Workload credentials cấp rộng hơn.

### Nguyên tắc versioning

Mỗi record có:

```text
relationship_ref
policy_version
approved_scope_ref
effective_from
effective_until
approval_ref
contract_version_ref
data_fields_version
subprocessor_list_version
last_actual_verification
review_trigger_or_next_review_at
```

Cần **immutable history** hoặc change log để trả lời “tại ngày T, hệ cho phép gửi dữ liệu nào đến endpoint nào?”. Không ghi đè mọi trường cũ khiến audit mất dấu; cũng không giữ raw payload vô hạn chỉ để xây history.

## 49. Những lỗi thiết kế phổ biến

1. **Vendor approved được coi toàn bộ products/activities approved**, thiếu scope.
2. **Pháp nhân vendor được ghi thay processor relationship**, không có data flow.
3. **Gọi mọi bên nhận là processor**, bỏ independent controller/joint role review.
4. **Tin nhãn trong DPA thay hoạt động thực tế**, role sai.
5. **Chỉ inventory vendor có hợp đồng procurement**, bỏ shadow SaaS.
6. **Không inventory subprocessors**, mất đường xử lý tiếp theo.
7. **Subprocessor list không có version/ngày**, không thể kiểm change.
8. **Mọi subprocessor mặc định approved**, không xét data/location.
9. **Không ghi remote support access locations**, residence claims quá lời.
10. **Không ghi backups/DR copies**, retention sai.
11. **Một dòng “EU region” đại diện mọi processing**, bỏ support/failover.
12. **DPA signed nghĩa là mọi data transfer được phép**, thiếu purpose/field scope.
13. **Security certificate được coi đủ cho mọi customer config**, bỏ runtime.
14. **Không phân biệt approved contract với active integration**, không kiểm egress.
15. **Thêm API field mà không update inventory**, over-sharing.
16. **Gửi full customer profile cho email vendor**, vượt purpose.
17. **Đưa Authorization/Cookie vào APM**, rò credentials.
18. **Hash email rồi gọi anonymous**, còn linkability.
19. **Chỉ liệt kê raw DB, không xét OCR/RAG/AI artifacts**, bỏ derived data.
20. **API key một vendor dùng cho nhiều tenants không scope**, cross-tenant.
21. **Cho SDK mobile gọi vendor không qua egress kiểm soát**, invisible flow.
22. **Không log policy revision, chỉ decision ALLOW**, khó tái dựng.
23. **Tin vendor portal field status do client tự nhập**, không authority.
24. **Approval ref do requester tự gửi**, không kiểm signatures/roles.
25. **Truyền raw data vào inventory để làm evidence**, inventory thành PII lake.
26. **Không phân biệt request sent và delivered**, audit overclaim.
27. **Processor ACK RECEIVED bị coi deletion verified**, chưa đủ.
28. **Offboarding chỉ xóa API key nội bộ**, bỏ vendor data/subprocessors.
29. **Xóa inventory record ngay sau chấm dứt**, mất lineage.
30. **Hết business purpose nhưng vendor retention vẫn dài**, không reconcile.
31. **Vendor backup immutable được coi all purged**, reporting sai.
32. **Restore backup hồi sinh record đã xóa**, thiếu ledger.
33. **Không có owner cho UNKNOWN targets**, case treo.
34. **Incident report chỉ tra vendor names**, thiếu actual accounts/regions.
35. **No egress logs hôm nay nghĩa không còn data**, bỏ historical copies.
36. **DLP không match coi không có PII**, images/JSON/rare linkage vẫn có.
37. **SaaS AI “zero retention” mặc định cho mọi endpoint**, chưa kiểm product/tier.
38. **AI training setting thay đổi nhưng không trigger review**, secondary use.
39. **Vendor retry/DLQ/logs ngoài inventory**, bản sao không biết.
40. **Một policy dành cho tất cả clouds/emails/OCR/CRM**, sai khác use case.
41. **Không quản role/support admin**, privilege bypass.
42. **Không test contract với production-like synthetic assets**, false assurance.
43. **Dùng raw production data làm canary**, tạo rủi ro mới.
44. **Chỉ test happy path**, bỏ wrong region, child scope, stale account.
45. **Chỉ theo dõi supplier invoices**, không thấy free-tier SaaS.
46. **Không có change notifications/periodic review**, inventory stale.
47. **Schema drift tự động cập nhật approved scope**, bỏ review.
48. **Không quản tenant-specific restrictions**, một grant mở tất cả.
49. **Audit raw request body để chứng minh field allowlist**, nghịch lý.
50. **Tuyên bố vendor compliant vì inventory đầy ô**, không có runtime evidence.

## 50. Bài thực hành tổng hợp: inventory của nền tảng xác minh

Một nền tảng giả lập có các processing relationships:

- **A — Business application:** kiểm tra hồ sơ, quản account, case status.
- **B — Managed DB/cloud platform:** database production, replication, backups.
- **C — Object storage/CDN:** identity images, URLs, caches và versions.
- **D — OCR SaaS:** xử lý ảnh tạm, text trích xuất.
- **E — OCR subprocessors:** managed storage và human review.
- **F — Email/SMS service:** gửi thông báo trạng thái.
- **G — CRM/support SaaS:** tickets, screenshots, attachments.
- **H — APM/telemetry service:** route/error metrics, traces.
- **I — AI/LLM processor:** ticket classification và summarization.
- **J — Model subprocessor/annotator:** inference logs, evaluation artifacts.
- **K — Analytics/BI warehouse:** events, derived features, exports.
- **L — Kafka/CDC/broker:** status events, retries/DLQ.
- **M — Backup/DR provider:** encrypted snapshots và test restores.
- **N — External partner:** chỉ nhận `verificationStatus` theo mục đích.
- **O — Governance:** data owner, approved purpose, classification, contracts/DPA, transfer reviews.
- **P — Inventory/egress gateway:** relationships, field allowlists, IAM, observations.
- **Q — Deletion ledger/incident evidence:** source revisions và copy target state.
- **R — Dev/test SaaS sandbox:** chỉ dự định dùng synthetic data.

### Diễn biến

1. Procurement đã duyệt D OCR vendor nhưng không tạo data flow inventory.
2. App A gửi D full customer profile + identity image thay vì chỉ file cần OCR.
3. D sử dụng E storage ở region khác; thông báo subprocessor đã gửi nhưng chưa được review.
4. F chỉ cần email/status nhưng nhận identity number vì common event payload.
5. G CRM có tính năng AI summary tự động được bật, thêm data route tới I.
6. H APM có debug flag ghi full HTTP headers/SQL parameters.
7. I vendor policy cho một endpoint có retention khác endpoint được team tưởng đang dùng.
8. J là model evaluation subprocessor chưa có trong approved list.
9. K analytics export CSV có quasi-identifiers nhưng được gọi anonymous.
10. L giữ full before/after CDC payload trong DLQ.
11. C object storage có old versions/metadata và CDN cache.
12. M backup immutable còn source đã bị delete marker ở primary.
13. N status webhook dùng URL mới không có trong destination registry.
14. R test team sao 100 real tickets để thử AI model.
15. O nhận một yêu cầu xóa liên quan case C104, cần xác định mọi affected processors.
16. P ghi D/F/I đều là `APPROVED` nhưng không có purpose/field scope.
17. Team phát hiện API keys của G còn active sau khi hợp đồng đã chấm dứt.
18. Security nói “DPA của các vendor đều đã ký, coi như đã hoàn tất”.

### Nhiệm vụ người học

1. Xác định legal entities/services và role assessments theo từng activity; phân biệt controller/processor/subprocessor/independent controller khi cần.
2. Thiết kế relationship inventory theo **processor × service × purpose × data flow** cho B–N.
3. Lập field-to-purpose matrix cho D, F, H, I, N.
4. Đánh nhãn sensitive/derived/operational metadata ở A–R.
5. Vẽ graph subprocessors của D/E và I/J, gắn region/country/support access.
6. Đánh giá contract/DPA, transfer, retention và actual settings theo product/tier.
7. Thiết kế onboarding gate cho vendor mới và change review khi bật CRM AI.
8. Đề xuất IAM/API/gateway controls để không gửi full profiles.
9. Thiết kế source revision, lineage và inventory cho OCR/RAG/backup copies.
10. Viết policy YAML/danh sách required fields và approval states.
11. Thiết kế reconcile giữa approved vendor registry và actual egress.
12. Tạo deletion manifest của case C104; phân biệt active, backup, subprocessor và unverified.
13. Xử lý offboarding G và revocation API keys/recipient copies.
14. Giải quyết R dev/test raw copy theo prohibition/incident policy.
15. Viết 3 positive, ít nhất 12 negative tests và 1 synthetic canary.
16. Viết báo cáo với `VERIFIED/PENDING/UNKNOWN` theo từng target, không overclaim.

### Hướng giải tham khảo

| Quan hệ/sự cố | Biện pháp | Vì sao |
| --- | --- | --- |
| D OCR thiếu inventory | Đăng ký activity/role/fields/purpose/account/region | Vendor master chưa đủ |
| D nhận full profile | Server projection chỉ field/file thực cần | Field minimization |
| E subprocessor region mới | Review change, transfer/legal/security scope | Không tự APPROVED |
| F nhận identity number | Separate narrow notification event | Không cần PII này |
| G bật AI summary | Review new activity, I/J recipients và terms | Feature tạo data flow mới |
| H ghi Authorization/SQL | Source-side no-raw telemetry, incident assessment | Log là bản sao |
| I endpoint retention khác | Kiểm actual endpoint/tier/account settings | Vendor-wide claim sai |
| J chưa đăng ký | Subprocessor relation review và block unknown path | Chain inventory |
| K dataset “anonymous” | Re-identification, group/recipient review | Quasi-identifiers còn |
| L full CDC DLQ | Restrict, purpose-specific events/retention | Hidden copy |
| C versions/CDN | Version/copy inventory + targeted verification | Current delete chưa đủ |
| M immutable backup | Pending expiry + restore ledger gate | Không claim all purged |
| N webhook endpoint mới | Destination allowlist/change review | Recipient boundary |
| R copy real tickets | Block, contain, synthetic fixtures | Prod-to-test prohibited |
| G keys còn | Revoke grants, offboard manifest | Contract end không tự revoke |
| P broad APPROVED labels | Effective processing relationships/field scopes | Cần approval có phạm vi |
| O deletion C104 | Resolve A→all recipient/derived targets | Phải có lineage |

### Ba positive tests

1. OCR service D nhận một synthetic document được duyệt đúng scope, không có full customer profile; egress gắn đúng `relationshipRef/policyVersion`.
2. Email vendor F nhận đúng minimal notification data và gửi vào test sink, không thấy identity document hay access tokens.
3. Một relationship đã onboarding đầy đủ đi qua gate và có metadata evidence, trong khi mọi event/retention theo contract đã được ghi.

### Mười hai negative tests

1. API gửi dữ liệu tới vendor chưa đăng ký.
2. D gửi email/phone thừa ngoài field allowlist.
3. D gửi dữ liệu sang subprocessor E chưa review.
4. Vendor dùng region/endpoint khác approved.
5. F nhận raw OCR.
6. H log Authorization/Cookie.
7. G bật AI summary chưa có approval I/J.
8. I dùng endpoint có training/retention setting ngoài approved scope.
9. R dùng production tickets trong SaaS sandbox.
10. N webhook gửi status đến unapproved URL.
11. Cross-tenant service account gửi case của tenant B dưới scope tenant A.
12. Approval hết hạn nhưng API key vẫn hoạt động.
13. Offboarded processor vẫn nhận retries/DLQ.
14. Vendor ACK `REQUEST_RECEIVED` mà report ghi `ALL_COPIES_DELETED`.
15. Backup restore tái index source đã bị tombstone.
16. Subprocessor graph có cycle hoặc child không có processing role.
17. IAM verifier thiếu quyền quan sát old versions nhưng ghi PASS.
18. Contract/DPA cũ được dùng cho service mới chưa review.

### Synthetic canary và restore

Fixture: `SYNTHETIC_PROCESSOR_CANARY_9K4` với `TENANT-TEST-A`, source revision 11, fake data types và test-only accounts.

- Chỉ các processors/flows **được duyệt cho test** nhận canary.
- Không xuất ở production user inbox, external unapproved SaaS, APM raw logs hoặc shadow endpoints.
- Với source tombstone revision 12, CDC/backup restore không được tạo lại authorized serving ở index/processor.
- Evidence ghi processor relationship, destinations, test time và scope; nơi không thể quan sát được vẫn `UNKNOWN`.

### Báo cáo giả lập

```text
Processor inventory policy: PROCESSOR-INVENTORY-V1
Coverage: OCR, notification, observability, AI, analytics,
          webhook, backup and listed subprocessors.

VERIFIED within tested scope:
- Minimal OCR field projection for synthetic case.
- Notification event excludes identity document.
- Unauthorized endpoint egress denied by gateway.

PENDING / LIMITED VISIBILITY:
- Vendor OCR subprocessor region change approval.
- AI model/evaluation downstream chain and retention.
- Historical APM raw header payloads.
- Kafka DLQ and analytics exports with PII linkage.
- CDN, object versions and immutable backups.
- SaaS processor deletion/return acknowledgments.
- Legacy access keys after offboarding.
- Locations not observed through current telemetry.

Overall: PROCESSOR_INVENTORY_RECONCILING.
No basis to claim ALL_PROCESSORS_APPROVED or
ALL_COPIES_DELETED.
```

Đây là **kết quả minh họa**, không phải báo cáo kiểm toán đã xác nhận một hệ thống thật.

## 51. Câu hỏi tự kiểm tra

1. Có DPA signed cho vendor là đủ để biết mọi purpose, field và region đã được duyệt không?
2. Một vendor có thể là processor ở activity A và independent controller ở activity B không?
3. Danh sách supplier trong procurement có tự bao gồm shadow SaaS và internal egress không?
4. Processor inventory có nên theo service/account/activity thay chỉ legal entity không?
5. Một CDN/observability provider có thể là bên nhận/xử lý dữ liệu dù chỉ lưu metadata không?
6. Hash email có tự làm data được phép chia sẻ không cần inventory không?
7. Subprocessor mới có thể cần review dù parent đã approved không?
8. Region của data at rest có đủ mô tả remote support/failover access không?
9. Một security certificate có tự xác nhận mọi service/account configuration không?
10. Field-to-purpose matrix giúp nhận diện dữ liệu vendor không cần không?
11. Unknown actual egress có nên tự cho phép vì chưa xác định data category không?
12. Processor ACK `REQUEST_RECEIVED` có chứng minh mọi backup/subprocessor đã xóa không?
13. Một HTTP status 202 có thể chỉ là acceptance, chưa hoàn thành deletion không?
14. Offboarding chỉ xóa dòng vendor trong spreadsheet đã đủ không?
15. Khi offboard cần revoke keys, subscriptions và derived copies không?
16. Source DB đã xóa row có tự xóa OCR/RAG/processor versions không?
17. AI provider “no training” có cần kiểm đúng endpoint/tier/contract không?
18. Một vendor có thể dùng subprocessors cho logs/support ngoài primary store không?
19. Data processor inventory có cần version và effective dates không?
20. Audit refs và relationship metadata có thể nhạy cảm không?
21. Data flow “approved-but-inactive” có thể khác “active-but-unregistered” không?
22. Vendor không hiện trong egress dashboard hôm nay có chắc không giữ copies cũ không?
23. Khi kiểm deletion nên có per-target scopes, methods và visibility limitations không?
24. Synthetic canary không xuất ở một sink có chứng minh mọi subprocessor backups đều an toàn không?
25. Một script scan cloud roles có tự suy chính xác role pháp lý của processor không?
26. Connection tới vendor đúng tên nhưng account/region khác có cần review không?
27. Permission `GetObject` ở cloud có tự cấp quyền business theo tenant không?
28. Một hệ thống có nhiều approved vendors nhưng không có field inventory có đạt minimization tốt không?
29. Nên phân loại derived features, embeddings và OCR outputs như dữ liệu cần inventory không?
30. Hoàn thành ghi Markdown/readback có đồng nghĩa đã QA nội dung và publish không?

**Đáp án:** Câu 1, 3, 6, 8, 9, 11, 12, 14, 16, 22, 24, 25, 27, 28 và 30 là **không**. Các câu 2, 4, 5, 7, 10, 13, 15, 17–21, 23, 26 và 29 là **có**.

Cần giải thích bằng **purpose, trust boundary, classification, field set, legal role, actual service/account config, recipients, copy lineage, retention và chứng cứ theo scope**, không chỉ dựa trên tên provider hoặc trạng thái check box.

## Thuật ngữ nhanh

| Thuật ngữ | Ý nghĩa trong bài |
| --- | --- |
| **Processor inventory** | Danh mục xử lý dữ liệu theo pháp nhân, dịch vụ, activity và flow |
| **Controller** | Bên quyết định purpose và phương tiện xử lý chủ yếu theo phạm vi |
| **Processor** | Bên xử lý thay mặt/theo chỉ dẫn hợp lệ trong activity tương ứng |
| **Subprocessor** | Bên được processor huy động xử lý tiếp theo phạm vi |
| **Independent controller** | Bên quyết định purpose riêng trong hoạt động đó |
| **DPA** | Văn bản thỏa thuận xử lý dữ liệu theo yêu cầu áp dụng |
| **Processing activity** | Hoạt động xử lý gắn một mục đích và nguồn dữ liệu |
| **Field-to-purpose mapping** | Ánh xạ từng field tới tác vụ và recipient thực sự cần |
| **Approved scope** | Service/account/data/recipient/region/time được duyệt |
| **Egress** | Luồng dữ liệu ra khỏi boundary tới recipient |
| **Subprocessor graph** | Các cạnh chỉ chuỗi xử lý tiếp theo |
| **Data lineage** | Quan hệ giữa source, transformation và derived/copy targets |
| **Due diligence** | Đánh giá rủi ro/controls/hợp đồng và bằng chứng |
| **Offboarding** | Chấm dứt transfer, quyền và xử lý dữ liệu đã nhận |
| **Processor ACK** | Xác nhận vendor; phải phân biệt received/completed |
| **Restore gate** | Chặn serving sau restore tới khi áp policy và deletion ledger |
| **Scoped evidence** | Bằng chứng theo target, thời điểm và phương pháp rõ ràng |

## Ghi nhớ

**Data processor inventory không phải danh bạ nhà cung cấp; đó là hệ thống kiểm soát quan hệ xử lý dữ liệu theo từng activity và data flow.** Với mỗi bên nhận, phải xác định **vai trò thực tế, legal entity, service/account, processing purpose, dữ liệu/subject/classification/field set, nguồn, nơi nhận, quyền, region/support access, subprocessors, contract/DPA, retention, backup, deletion và owner**. DPA hay security certificate là bằng chứng quan trọng nhưng **không thay kiểm actual API payload, IAM, egress, SaaS settings và copy lineage**. Một processor được duyệt cho email delivery không mặc nhiên được nhận ảnh giấy tờ; một model endpoint được phép inference không tự được phép dùng dữ liệu cho training; một region storage không cho biết đầy đủ remote support và failover. Inventory phải được cập nhật khi **onboarding, mở feature, thêm fields/recipients/subprocessors, đổi location, sự cố, contract expiry và offboarding**. Gắn registry với **field allowlists, service identities, destination gates, monitoring và synthetic negative tests**, đồng thời phân biệt **APPROVED** với **observed active**. Khi cần correction/deletion/return, dùng **source/recipient copy graph và manifest**, theo dõi `REQUESTED/ACK/COMPLETED/VERIFIED/PENDING/UNKNOWN` theo từng target, kể cả backup/old versions; một vendor response không chứng minh mọi bản đã mất. Mục tiêu cuối cùng là **chỉ chia sẻ dữ liệu cần thiết với đúng bên được phép trong đúng mục đích, thời gian và phạm vi, đồng thời biết rõ ai đang chịu trách nhiệm khi dữ liệu được chuyển tiếp, thay đổi hoặc phải được thu hồi**.
