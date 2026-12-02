# Delete data

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **delete data (xóa dữ liệu)** trong toàn bộ vòng đời, phân biệt **xóa logic (soft delete), xóa bản ghi khỏi kho chính, xóa có thể kiểm chứng, tiêu hủy phương tiện, cryptographic erasure** và **ẩn danh hóa**.
- Xác định khi nào cần xóa từ **mục đích xử lý, retention policy, sự kiện hết hiệu lực, yêu cầu hợp lệ, kết thúc hợp đồng hoặc thay đổi phạm vi sử dụng**; không tự xóa dữ liệu còn nghĩa vụ lưu, legal hold hoặc chứng cứ phải giữ.
- Thiết kế **data lineage và deletion scope** gồm direct identifiers, derived data, logs, cache, replica, search index, warehouse, object storage, snapshot, backup, test data và bản ở processor/subprocessor.
- Thiết kế **deletion request, policy decision, deletion job, event, trạng thái, kiểm chứng và audit** có tính idempotent, tenant-safe, kiểm soát cạnh tranh và khả năng retry.
- Mô tả khác biệt giữa **logical unavailability** và **physical media reclamation**, giới hạn của `DELETE` trong RDBMS/MVCC, versioned object store, queue/log compaction và immutable backup.
- Giải thích **đồng bộ xóa trong microservices**, rehydration/CDC/replay, stale cache, index và sự cần thiết của restore reconciliation.
- Lựa chọn chiến lược xóa cho **tài liệu, OCR, embeddings, RAG chunks, prompt cache, AI/provider copies, log và dữ liệu test**, không hứa “machine unlearning” khi chưa có cơ chế hoặc bằng chứng.
- Thiết kế **quy tắc xử lý ngoại lệ, audit metadata, SLA nội bộ, theo dõi các bản chưa xử lý và phê duyệt của owner**.
- Viết mã minh họa SQL/Java/Python, định nghĩa một policy YAML, kiểm thử các đường xóa và thực hành tình huống thực tế.
- Tránh kết luận “đã xóa sạch mọi nơi” khi mới xử lý một bản chính, một row logic, một search index hoặc một request gửi cho đối tác.

Bài thuộc chương **Data lifecycle** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Mô-đun hướng đến kiểm kê và phân loại dữ liệu, gắn nhãn nhạy cảm, xác định mục đích và phạm vi chia sẻ, hạn chế thu thập, áp dụng masking, retention, xóa dữ liệu và bảo vệ log, bản sao, dữ liệu kiểm thử từ lúc sinh ra đến khi không còn cần. **Delete data** là bước quan trọng để biến nguyên tắc **data minimization** thành một thay đổi thực tế: dữ liệu không được tiếp tục tồn tại hoặc phục vụ ngoài các mục đích/nghĩa vụ còn hiệu lực chỉ vì hệ thống có khả năng lưu trữ.

## 1. Delete data là gì?

**Xóa dữ liệu** là quá trình loại bỏ hoặc làm mất khả năng sử dụng một tập thông tin được xác định, theo **căn cứ, phạm vi, thời điểm và phương pháp phù hợp**, đồng thời kiểm tra những bản sao và đường dẫn phụ thuộc để không tiếp tục phục vụ dữ liệu ngoài quyền hoặc mục đích.

Khái niệm xóa phải trả lời:

1. **Cái gì?** Asset, record, trường, subject, tenant, file, version, tài liệu, derived output nào?
2. **Vì sao?** Purpose đã kết thúc, retention tới hạn, yêu cầu hợp lệ, lỗi thu thập, kết thúc hợp đồng?
3. **Có được xóa không?** Còn legal hold, nghĩa vụ lưu bản gốc, tranh chấp hay yêu cầu tính toàn vẹn?
4. **Xóa ở đâu?** Primary, replicas, cache, search, data lake, logs, queue, backup, provider, test?
5. **Bằng cách nào?** Omit, drop partition, SQL delete, object version deletion, key destruction, purge/reindex?
6. **Khi nào được xem là hoàn tất?** Mức truy cập bị chặn, bản chính được xác nhận, bản sao pending hay tất cả các phạm vi đã đối soát?
7. **Ai duyệt và xác minh?** Data owner, privacy, retention, security, operations và bên nhận?
8. **Bằng chứng nào?** Job ID, policy version, scope, kết quả từng hệ thống và ngoại lệ — không lưu lại raw values.

### Ví dụ

Một workflow xác minh danh tính nhận một ảnh giấy tờ, trích OCR và cuối cùng tạo `verification_status`. Sau khi mục đích sử dụng ảnh đã kết thúc và không còn nghĩa vụ giữ:

- Ảnh gốc có thể cần xóa theo policy.
- OCR text có thể cần xóa độc lập dù ảnh gốc đã mất.
- Trạng thái đã suy ra có thể có **mục đích và retention riêng** nếu được phép.
- Prompt, RAG chunk, search index, export CSV, log lỗi, backup và bản ở vendor OCR cần được xem xét.
- Audit việc xóa có thể giữ **metadata tối thiểu** theo retention độc lập, không lưu lại ảnh hoặc text chỉ để chứng minh đã xóa.

Một lệnh `DELETE FROM identity_document WHERE id = ...` **không tự hoàn thành tất cả các bước đó**.

## 2. Xóa không đồng nghĩa ẩn danh hóa, masking hoặc hạn chế truy cập

| Cơ chế | Hành vi | Giới hạn |
| --- | --- | --- |
| **Hide from UI** | Không hiển thị bản ghi | API, DB, export hoặc cache vẫn có thể truy cập |
| **Access revocation** | Thu hồi quyền xem | Không làm mất file đã tải hoặc bản đã chuyển |
| **Soft delete** | Đánh dấu `deleted_at`, `is_deleted` | Giá trị gốc vẫn ở storage và có thể phục hồi |
| **Logical delete** | Bản ghi không còn trong view hoặc API | Physical pages, logs, backups có thể còn |
| **Hard delete ở primary** | Xóa row/object khỏi bản chính | Replica, WAL, object versions, snapshots chưa chắc mất |
| **TTL expiration** | Quy tắc tới hạn khiến dữ liệu đủ điều kiện xử lý | Không bảo đảm dọn tức thời hoặc mọi bản sao |
| **Redaction** | Loại nội dung khỏi một output | Nguồn có thể còn raw |
| **Masking** | Che hoặc thay một phần giá trị | Có thể còn linkable hoặc khôi phục được |
| **Pseudonymization** | Thay định danh bằng token/hash/mapping | Không tự thành anonymous |
| **Anonymization** | Biến đổi để đáp ứng tiêu chí ẩn danh theo bối cảnh | Cần risk review; không thay việc xóa bản nguồn |
| **Cryptographic erasure** | Làm mất khả năng giải mã qua hủy khóa thích hợp | Chỉ khi cấu trúc khóa, bản copy, plaintext cache và backups đáp ứng điều kiện |
| **Media sanitization/destruction** | Làm sạch/tiêu hủy phương tiện theo kỹ thuật phù hợp | Phụ thuộc thiết bị, phạm vi, cơ chế chứng minh và nghĩa vụ giữ |

**Soft delete là một trạng thái ứng dụng, không phải bằng chứng dữ liệu đã bị tiêu hủy.** Tương tự, một field được thay bằng `[REDACTED]` trong báo cáo không chứng minh tài liệu gốc đã được xóa ở mọi nơi.

### Một từ “deleted” có thể chỉ nhiều trạng thái

Trong API và báo cáo, nên phân biệt:

- `REQUEST_ACCEPTED` — đã nhận yêu cầu.
- `NOT_ELIGIBLE` — chưa đủ điều kiện xóa theo policy.
- `ACCESS_RESTRICTED` — đã ngăn một số đường truy cập.
- `PRIMARY_DELETE_VERIFIED` — bản chính đã xử lý và kiểm chứng theo phương thức xác định.
- `DERIVED_CLEANUP_PENDING` — bản dẫn xuất chưa hoàn tất.
- `PROCESSOR_DELETE_PENDING` — bên nhận chưa xác nhận.
- `BACKUP_EXPIRY_PENDING` — bản backup chờ lifecycle/biện pháp phù hợp.
- `CLOSED_WITH_SCOPE` — kết thúc phần có bằng chứng, ghi rõ giới hạn.

Không dùng một boolean `isErasedEverywhere=true` nếu không thể xác minh phạm vi toàn bộ.

## 3. Delete data liên kết với retention như thế nào?

**Retention policy** trả lời: dữ liệu cần giữ vì mục đích hoặc nghĩa vụ nào, trong bao lâu và từ mốc nào?

**Deletion policy** trả lời: khi điều kiện giữ không còn, dữ liệu nào phải bị loại bỏ ở những hệ thống nào, theo workflow và mức kiểm chứng nào?

### Ma trận quyết định

| Tình huống | Hành động |
| --- | --- |
| Mục đích tác nghiệp còn hiệu lực | Giữ đúng trường, đúng scope, thời hạn và quyền |
| Hết mục đích, không còn căn cứ giữ | Bắt đầu workflow xóa/giảm dữ liệu theo policy |
| Một nghĩa vụ giữ bản gốc vẫn còn | Giữ hạn chế đúng tập cần; không xóa nhầm chứng cứ |
| Có legal hold được phê duyệt | Tạm dừng xóa phạm vi đang hold, review định kỳ |
| Chỉ cần thống kê cho mục đích độc lập | Xem xét aggregate/anonymization được duyệt; xử lý raw theo policy riêng |
| Người dùng yêu cầu xóa nhưng chưa xác minh danh tính/thẩm quyền | Kiểm tra yêu cầu; không xóa dựa trên một ID do client tự khai |
| Bản copy đã gửi tới processor | Đánh giá nghĩa vụ bên nhận, gửi yêu cầu xử lý và đối soát |
| Backup bất biến chưa đến kỳ xử lý | Giới hạn quyền, kế hoạch expiry/restore reconciliation; ghi pending/exception |
| Không rõ mục đích hoặc policy | Đưa vào review, không tự áp quyết định xóa hoặc giữ vô hạn |

**Không có một thời hạn chung áp dụng cho mọi hệ thống.** Thời gian retention, phương pháp xóa và nghĩa vụ giữ phụ thuộc dữ liệu, hoạt động, rủi ro, hợp đồng và quy định áp dụng.

### Tránh “giữ cho chắc”

Giữ mọi bản ghi và bản sao mãi mãi để phòng khi cần làm tăng bề mặt tấn công, chi phí bảo vệ và khả năng sử dụng sai mục đích. Một mục đích “có thể sẽ cần nghiên cứu sau này” chưa đủ thay thế một quyết định quản trị có phạm vi.

## 4. Deletion trigger: sự kiện nào bắt đầu xóa?

Các trigger có thể gồm:

- Hết `retention_until` được tính từ một mốc đã xác minh.
- Workflow hoàn tất và các dữ liệu tạm không còn cần.
- Phiên làm việc, upload tạm hoặc processing job hết hạn.
- Account hoặc dự án được đóng theo chính sách.
- Hợp đồng/quan hệ bên nhận kết thúc.
- Một nguồn dữ liệu được thay bởi phiên bản mới và bản cũ không còn cần.
- Người có thẩm quyền gửi yêu cầu xóa/correction theo quy trình áp dụng.
- Nhãn hoặc mục đích thay đổi làm một bản sao không còn được phép tồn tại.
- Phát hiện dữ liệu bị thu thập vượt mục đích.
- Trường thử nghiệm hoặc staging snapshot hết thời hạn.
- Retention của log, queue, index, cache hoặc export tới hạn.

### Xác định mốc đúng

Không tự dùng `created_at + 30 days` khi policy quy định retention bắt đầu từ **ngày đóng case**, **kết thúc nghĩa vụ**, **giao dịch cuối** hoặc một sự kiện khác. Đồng hồ hệ thống, time zone, delayed events và dữ liệu nhập lại phải được xem xét.

Mốc ngày trong các ví dụ bài học **không phải mốc pháp lý mặc định**.

## 5. Data lineage: tìm mọi nơi dữ liệu đã đi tới

Một bản ghi có thể sinh nhiều bản sao:

```mermaid
flowchart TD
  SRC["Source: account/case/document"] --> DB["Primary database"]
  SRC --> OBJ["Object store: ảnh, tài liệu, file"]
  DB --> REP["Replica / CDC / WAL"]
  DB --> CACHE["Application cache"]
  DB --> IDX["Search index / materialized view"]
  DB --> BI["ETL / warehouse / BI report"]
  SRC --> OCR["OCR và AI provider"]
  OCR --> CHUNK["RAG chunks / embeddings / summary"]
  SRC --> EVT["Event / webhook / retry / DLQ"]
  SRC --> LOG["Application logs / APM / tracing"]
  SRC --> TEST["Test/staging snapshot"]
  DB --> BAK["Backup / archive"]
  OBJ --> BAK
  BI --> EXP["CSV/PDF exports"]
  EVT --> PARTNER["Partner/processor copies"]
  LOG --> VENDOR["Observability vendor"]
```

**Deletion lineage** cần biết mối liên hệ nguồn → bản dẫn xuất → bản sao → recipient, bao gồm cả dữ liệu không có định danh trực tiếp.

### Một deletion inventory nên ghi

| Field | Ý nghĩa |
| --- | --- |
| `asset_id` | Tài sản cần xử lý |
| `owner_ref` | Chủ sở hữu |
| `classification_ref` | Nhãn/phạm vi nhạy cảm |
| `tenant_ref` | Giới hạn không gian dữ liệu |
| `processing_activity_ref` | Mục đích sử dụng |
| `retention_policy_ref` | Căn cứ và trigger |
| `subject_or_case_ref` | Khóa định phạm vi hợp lệ; không ghi raw vào audit công khai |
| `source_asset_refs` | Dòng dữ liệu gốc |
| `derived_asset_refs` | OCR, index, embeddings, reports... |
| `copy_locations` | Primary, replica, cache, archive, vendor |
| `recipient_contract_refs` | Quyền và nghĩa vụ bên nhận |
| `deletion_method_ref` | Phương pháp được duyệt |
| `legal_hold_ref` | Hold có hiệu lực nếu có |
| `last_verified_state` | Trạng thái dựa trên bằng chứng |
| `reconciliation_ref` | Các bản chờ xử lý |

Không chỉ dựa vào việc bảng có foreign key để tìm bản sao; log, PDF, file, prompt và export có thể không có mối quan hệ trực tiếp trong schema.

## 6. Xóa ở đúng độ hạt: field, row, subject, tenant, asset

Một yêu cầu có thể áp dụng ở các mức:

- **Field-level:** xóa số điện thoại sau khi kênh liên lạc không còn cần nhưng giữ trạng thái giao dịch hợp lệ.
- **Record-level:** xóa một ticket đủ điều kiện, không ảnh hưởng ticket của người khác.
- **Subject-level:** xử lý các tài sản liên quan một chủ thể theo phạm vi đã xác minh.
- **Tenant/project-level:** xóa tài sản sau khi kết thúc dự án, có rà nghĩa vụ lưu.
- **Asset-level:** xóa một file, report hoặc snapshot cụ thể.
- **Partition-level:** xóa toàn phân vùng theo retention, có kiểm tenant/time boundary.
- **Derived-output-level:** invalidation/search reindex, xóa chunk/cache hoặc thay bản báo cáo.
- **Recipient-level:** yêu cầu xóa/trả bản đã chia sẻ ở một vendor hoặc đối tác.

### Chọn phạm vi tối thiểu

Một thao tác “xóa dữ liệu của customer X” không nên làm mất **event dùng chung với customer Y**, dữ liệu mà Y có quyền hợp lệ, hoặc chứng từ cần giữ. Cần phân tích ownership, quan hệ nhiều-nhiều, aggregate và dữ liệu người thứ ba.

**Delete theo tên, email hoặc số điện thoại do người dùng nhập trực tiếp là rủi ro cao**: thông tin có thể trùng, đổi hoặc giả mạo. Dùng identity verification và server-resolved subject/resource scope; đối với yêu cầu xóa liên quan nhiều hệ, có reconciliation mà không phát tán raw định danh.

## 7. Quyền và trách nhiệm trong deletion workflow

| Vai trò | Trách nhiệm |
| --- | --- |
| **Data owner** | Chứng minh mục đích, phạm vi, điều kiện xóa |
| **Privacy/governance** | Review phân loại, rights request, minimization và reporting |
| **Retention/legal function** | Xác minh nghĩa vụ lưu, hold, lịch review |
| **Application engineer** | Query/delete theo tenant và resource, idempotency, tests |
| **DBA/storage engineer** | Hiểu cơ chế DB, replica, snapshots, media lifecycle |
| **SRE/operations** | Orchestration, monitoring, retry, restore, evidence |
| **Security/IAM** | Phân quyền delete job, bảo vệ audit, kiểm service identity |
| **Processor owner** | Phối hợp vendor, hợp đồng, deletion acknowledgment |
| **Business/system owner** | Review tác động phụ, quy trình phục hồi khi xóa nhầm |
| **Audit/approver** | Chấp thuận ngoại lệ hoặc xử lý data quan trọng theo quy định |

### Hai quyền phải tách

- **Quyền yêu cầu xóa** hoặc bắt đầu kiểm tra chính sách.
- **Quyền thực thi xóa** data của một tenant/asset trên nhiều hệ.

Một service account có thể được phép xóa **đúng tài sản đã được phê duyệt**, không nên có quyền chạy `DELETE` tùy ý trên toàn database hoặc tự vô hiệu hold.

## 8. State machine cho deletion orchestration

Không nên coi deletion là một hàm đồng bộ trả `true` nếu nhiều service, object stores và processors cần xử lý.

```mermaid
stateDiagram-v2
  [*] --> REQUESTED
  REQUESTED --> VALIDATING
  VALIDATING --> REJECTED: Không hợp lệ / thiếu thẩm quyền
  VALIDATING --> HOLD_REVIEW: Có nghĩa vụ/hold
  HOLD_REVIEW --> RESTRICTED_RETAIN: Giữ đúng scope
  HOLD_REVIEW --> ELIGIBLE: Hold kết thúc, đã review
  VALIDATING --> ELIGIBLE: Đủ điều kiện
  ELIGIBLE --> ACCESS_RESTRICTING
  ACCESS_RESTRICTING --> PRIMARY_DELETING
  PRIMARY_DELETING --> DERIVED_CLEANUP
  DERIVED_CLEANUP --> DOWNSTREAM_RECONCILING
  DOWNSTREAM_RECONCILING --> VERIFYING
  VERIFYING --> CLOSED_WITH_SCOPE: Đạt điều kiện đóng
  VERIFYING --> RETRY_REQUIRED: Chưa đủ bằng chứng
  RETRY_REQUIRED --> DERIVED_CLEANUP: Retry idempotent
  RESTRICTED_RETAIN --> [*]
  REJECTED --> [*]
  CLOSED_WITH_SCOPE --> [*]
```

### Những trạng thái hữu ích

| State | Ý nghĩa |
| --- | --- |
| `REQUESTED` | Đã có sự kiện/yêu cầu |
| `VALIDATING` | Xác thực subject, source, purpose, policy, hold |
| `REJECTED` | Không được phép hoặc yêu cầu không hợp lệ |
| `HOLD_REVIEW` | Tạm giữ decision khi phải xét căn cứ giữ |
| `RESTRICTED_RETAIN` | Giữ một phần theo scope/nghĩa vụ, hạn chế quyền |
| `ELIGIBLE` | Đủ điều kiện thực thi trong phạm vi đã duyệt |
| `ACCESS_RESTRICTING` | Cắt đường đọc/xuất đang hoạt động khi phù hợp |
| `PRIMARY_DELETING` | Đang xóa DB/file chính |
| `DERIVED_CLEANUP` | Đang xử lý index, cache, report, OCR, RAG |
| `DOWNSTREAM_RECONCILING` | Đối soát processor, log, backups, exports |
| `VERIFYING` | Kiểm tra bằng chứng từng destination |
| `RETRY_REQUIRED` | Hệ thống lỗi/chưa có ACK; chưa được khai hoàn tất |
| `CLOSED_WITH_SCOPE` | Đóng hồ sơ với phạm vi verified và ngoại lệ rõ |

Một số hệ thống cần nhánh `PARTIAL_SUCCESS`, `HOLD_ACTIVE`, `DELETE_ONLY`, `INCIDENT_REVIEW`. Điều quan trọng là **mỗi state có ý nghĩa kiểm chứng, không phải tên trạng thái lạc quan**.

## 9. Pre-deletion validation và legal hold

Một deletion request có thể không hợp lệ hoặc chưa được thực thi ngay:

- Subject chưa xác thực, ID bị đoán/giả mạo.
- Người yêu cầu không có thẩm quyền với tài sản.
- Dữ liệu có hợp đồng hoặc nghĩa vụ giữ theo chính sách áp dụng.
- Một phần tài liệu là chứng cứ cho tranh chấp còn hiệu lực.
- Nguồn chứa bản ghi của nhiều người với quyền khác nhau.
- Có khoản nợ/tranh chấp/case khác khiến một tập dữ liệu cần giữ hạn chế.
- Có yêu cầu đang chờ xác minh hoặc dữ liệu chưa đủ lineage.
- Asset đã xóa trước đó và cần xử lý kết quả idempotent.

### Legal hold có phạm vi

Hold không phải nút “giữ toàn bộ tenant mãi mãi”. Nên có:

```yaml
retention_hold:
  hold_ref: HOLD-CASE-EXAMPLE
  scope:
    asset_refs: [CASE-EVIDENCE-EXAMPLE]
    reason_category: approved_evidence_preservation
  owner_role: authorized_legal_retention_reviewer
  authorized_at: "2026-11-30"
  next_review_ref: HOLD-REVIEW-EXAMPLE
  hold_status: ACTIVE
  access_mode: RESTRICTED
  no_general_analytics_use: true
```

**Ví dụ chỉ mô tả metadata**, không xác lập điều kiện pháp lý. Phải kiểm tra quy định/hợp đồng có hiệu lực đối với hoạt động thực tế; không tự xóa chứng cứ cần giữ và cũng không coi hold là quyền dùng dữ liệu cho mọi mục đích.

### Xử lý phần không thuộc hold

Nếu chỉ một bản ghi/tài liệu thuộc hold, các dữ liệu phụ khác có thể vẫn phải xóa khi hết purpose. Tránh dùng hold quá rộng để giữ log, cache, file export hoặc bản test không cần thiết.

## 10. Soft delete: phù hợp ứng dụng nhưng không hoàn tất xóa

Soft delete thường thêm cột:

```sql
-- DDL minh họa
ALTER TABLE support_cases
ADD COLUMN deleted_at TIMESTAMP NULL;
```

Ứng dụng lọc các row:

```sql
SELECT case_id, status
FROM support_cases
WHERE tenant_id = :authorized_tenant
  AND case_id = :authorized_case
  AND deleted_at IS NULL;
```

Một lệnh update:

```sql
UPDATE support_cases
SET deleted_at = :approved_delete_time
WHERE tenant_id = :authorized_tenant
  AND case_id = :approved_case
  AND deleted_at IS NULL;
```

Soft delete có thể giúp ngăn hiển thị, phục vụ undo trong một giai đoạn hợp lệ hoặc phối hợp nghiệp vụ. Nhưng:

- Row vẫn chứa raw value.
- Admin/query bỏ điều kiện `deleted_at IS NULL` có thể đọc.
- Replica, CDC, exports, search index và backups vẫn có thể có.
- Unique constraints và join có thể bị ảnh hưởng.
- Một request phải **xóa theo retention** không được báo hoàn tất chỉ vì có flag.
- Nếu có giai đoạn giữ tạm trước purge, thời hạn và lý do phải được duyệt.

**Soft delete là một trạng thái vòng đời, không thay physical/policy-based cleanup.**

## 11. Hard delete ở RDBMS: SQL xóa row không đồng nghĩa mọi byte biến mất

SQL minh họa xóa một bản ghi có scope:

```sql
DELETE FROM support_cases
WHERE tenant_id = :authorized_tenant_id
  AND case_id = :approved_case_id;
```

Đây là **một thao tác logic ở database**, không phải mô tả bảo đảm tiêu hủy mọi bản sao.

### Những lớp database cần tính đến

- **MVCC:** version cũ có thể còn trong pages cho đến khi vacuum/cleanup tùy engine.
- **Transaction log/WAL/redo:** ghi lại thay đổi để recovery/replication; có retention riêng.
- **Replica:** có độ trễ hoặc lịch xử lý sự kiện khác bản chính.
- **Backup/snapshot:** chứa dữ liệu tại thời điểm sao lưu.
- **Read model/materialized view:** có thể chưa refresh.
- **CDC/Debezium:** delete event có thể tới consumer sau, hoặc bị replay.
- **ORM cache:** entity hoặc DTO vẫn nằm trong cache ứng dụng.
- **Audit history:** các record lịch sử có thể chứa before-image.
- **Physical storage:** cơ chế tái sử dụng/wipe byte phụ thuộc engine/thiết bị.
- **Foreign keys/cascade:** thao tác có thể xóa hoặc giữ dữ liệu phụ ngoài dự tính.

### Không đặt toàn bộ niềm tin vào ON DELETE CASCADE

`ON DELETE CASCADE` là một công cụ duy trì quan hệ **trong database**. Nó không biết ảnh ở object store, search index, webhook đã gửi, prompt cache hoặc legal hold ở service khác. Cấu hình cascade rộng còn có thể làm mất record cần giữ.

Cần review mô hình quan hệ, shared resources, tenant isolation, retention và các hệ thống ngoài DB. Có thể dùng cascade khi được xác minh đúng scope, nhưng không coi nó là deletion workflow hoàn chỉnh.

## 12. Transaction, TOCTOU và race với ghi dữ liệu mới

Xóa có thể đụng các thao tác đang chạy:

- Worker đã load bản ghi trước khi delete.
- API client tiếp tục update sau khi delete.
- Consumer nhận event cũ và **recreate** record.
- Cache repopulate từ replica lagging.
- Export job đang serialize raw file.
- Search index nhận stale update sau delete event.
- Backup restore đưa state cũ trở lại.

### Chiến lược kiểm soát

1. Đặt trạng thái **deletion pending/restricted** để ngăn hoạt động không cần.
2. Ghi **source version/revision hoặc monotonic tombstone** theo design.
3. Re-evaluate policy ở điểm đọc/export/egress và trước job dài.
4. Làm deletion idempotent: retry không tạo record mới và không xóa sai.
5. Sắp xếp event/revision; consumer bỏ stale upsert.
6. Không mở lại quyền khi primary delete xong nhưng downstream còn pending.
7. Reconcile sau restore và trước khi phục vụ.
8. Theo dõi dead-letter/retry backlog và dữ liệu chưa xử lý.

### Mô tả vòng đua

```text
T0: service đọc case revision=5
T1: deletion request được phê duyệt, revision=6, tombstone ACTIVE
T2: primary xóa/hạn chế case
T3: event cập nhật revision=5 đến search consumer muộn
T4: consumer PHẢI từ chối reinsert revision=5
T5: downstream xác nhận tombstone revision=6
```

**Một tombstone không được xóa trước khi các consumer còn khả năng replay event cũ đã được kiểm soát**, nếu không hệ thống có thể hồi sinh record. Thiết kế thời gian tồn tại và version phải phù hợp kiến trúc.

## 13. Object storage: versioning, delete marker và lifecycle

Một tài liệu có thể được lưu bằng object key. Trong object store có **versioning**, thao tác xóa không chỉ là gọi một API `DELETE object`.

Những điểm cần phân biệt:

- Bản object hiện tại không còn xuất hiện khi truy vấn thường.
- **Delete marker** có thể che current version nhưng older versions còn.
- Snapshot/replication/backup vẫn chứa nội dung.
- Object lock hoặc retention hold có thể ngăn xóa cho đến khi hết điều kiện.
- CDN/proxy cache và temporary signed URL vẫn là những đường truy cập khác.
- Những link đã gửi cho người nhận có thể đã được tải.
- Metadata và tên file/object key cũng có thể chứa PII.

### Quy trình tham khảo

1. Xác định bucket, key, version ID, tenant và owner bằng nguồn đáng tin.
2. Kiểm purpose/retention/hold, không tin object key do client gửi.
3. Cắt quyền download/links phù hợp.
4. Xóa current và các version **đủ điều kiện** theo cơ chế object store.
5. Xem lifecycle của replicas/snapshots/archives và object lock.
6. Invalidate các cache/index/link thuộc phạm vi kiểm soát.
7. Kiểm tra quyền truy cập thực tế và kết quả API của từng version.
8. Ghi trạng thái riêng nếu immutable archive còn chờ hết hạn.
9. Reconcile khi restore hoặc copy từ archive vào production.

Không nên nói “xóa versioned object hoàn tất” chỉ vì API trả success cho một delete marker.

## 14. Search index, cache và materialized views

Một nguồn đã xóa nhưng:

- Search index có document cũ.
- Autocomplete/facet vẫn phản ánh dữ liệu.
- Cache giữ JSON có PII.
- CDN trả phiên bản response trước.
- BI materialized view có bản tổng hợp nhóm nhỏ.
- Report đã export vẫn ở object storage.
- RAG cache lưu chunk/embedding theo source version cũ.

### Hướng xử lý

- Gắn **source_asset_id, source_version, tenant và classification** vào derived records khi phù hợp.
- Phát deletion/invalidation events.
- Indexer phải hiểu tombstone và không reinsert stale version.
- Cache keys phải tách tenant/user/policy và có invalidation thích hợp.
- Rà TTL và cơ chế refresh của BI view.
- Không giả định **xóa pointer** là đã xóa nội dung underlying.
- Kiểm quyền truy cập trực tiếp tới object/cache/index sau khi primary đã đổi.
- Với bản export đã tải, cần recipient copy management, không chỉ xóa dashboard.

### Phân biệt freshness và deletion

Một search index “eventually consistent” có thể có độ trễ; trong thời gian đó, nếu dữ liệu không còn được phép xem, **search PEP** phải kiểm ACL/deletion state từ nguồn đáng tin hoặc có cơ chế chặn hiệu quả khác, không đợi index refresh để tránh lộ.

## 15. Message broker, queue, CDC và DLQ

Một event mang raw data có thể tồn tại ở:

- Broker topic/partition.
- Consumer offsets, replay window.
- Retry queue.
- Dead-letter queue (DLQ).
- Outbox table.
- CDC change stream.
- Snapshot của connector.
- Consumer-side logs, materialized views và backup.

### Kafka-style tombstones không phải xóa tức thời mọi sự kiện

Với **compacted topic** trong một số thiết kế, tombstone đánh dấu xóa theo key để compaction xử lý các bản ghi cũ. Nhưng khả năng consumer đọc bản trước đó, độ trễ compaction, retention chính sách, snapshot/replay và topic không compacted cần được xét.

Không tự tuyên bố một tombstone đã tiêu hủy mọi giá trị khỏi mọi partition/broker/consumer. **Data minimization tại producer** tốt hơn việc gửi raw event rồi tìm cách xóa khỏi broker sau.

### Những nguyên tắc

1. Event payload chỉ có field cần cho consumer.
2. Nếu cần tham chiếu, ưu tiên ID và API fetch đúng quyền thay raw file.
3. Deletion event mang **identifier/ref đã được duyệt, version và action**, không chứa toàn bộ raw record.
4. Consumer xử lý idempotent, phân biệt delete với update.
5. Có replay safeguards để không tạo lại dữ liệu cũ.
6. Giữ queue/DLQ/retry TTL có chủ sở hữu.
7. Audit và cảnh báo backlog, poison events và stale writes.
8. Processor/subscriber mới không được replay raw data ngoài purpose.

## 16. Logs, audit, traces và telemetry

Một ứng dụng có thể xóa hồ sơ trong DB nhưng vẫn ghi:

```text
ERROR process failed: userEmail=learner@example.test
requestBody=<RAW_IDENTITY_DOCUMENT_PLACEHOLDER>
Authorization: Bearer FAKE_TOKEN_NOT_REAL
```

Những giá trị ví dụ không phải dữ liệu thật. Rủi ro thực tế là **dữ liệu nhạy cảm được sao chép vào một hệ thống quan sát khác**.

### Tốt hơn: không log raw ngay từ đầu

```json
{
  "event": "verification_processing_failed",
  "jobRef": "JOB-EXAMPLE-104",
  "reasonCode": "OCR_PROVIDER_TIMEOUT",
  "correlationRef": "CORR-EXAMPLE-105",
  "durationMs": 1200
}
```

Để deletion khả thi, cần:

- Logging allowlist theo purpose.
- Không dump request/response, SQL bind parameters, token, prompt hoặc OCR text.
- Kiểm MDC, tracing attributes, baggage, metrics labels, APM và vendor.
- Retention/log index với chính sách riêng, không giữ vô hạn.
- Data lineage/source refs khi cần biết log thuộc asset nào mà không ghi raw.
- Khi có incident, dùng quy trình review và xử lý bản log cũ theo quyền/tính toàn vẹn phù hợp.

**Xóa log không đồng nghĩa được tự ý sửa/xóa chứng cứ audit cần bảo toàn.** Cần tách operational logs khỏi security/audit evidence; nếu có nghĩa vụ giữ, chỉ giữ đúng scope và hạn chế quyền, không dùng chúng như kho hồ sơ thay thế.

## 17. Backup, snapshot và restore: điểm dễ khai sai kết quả nhất

Backup có thể tồn tại vì khả năng phục hồi hoặc nghĩa vụ riêng; đôi khi hệ thống không hỗ trợ xóa chọn lọc từng record trong một snapshot bất biến.

Điều đó không có nghĩa dữ liệu đã hết retention được phép truy cập công khai qua backup hoặc được hồi sinh sau restore.

### Thiết kế cần có

| Thành phần | Biện pháp |
| --- | --- |
| Backup policy | Owner, purpose, retention, encryption, access và restore controls |
| Version/snapshot | Biết phạm vi chứa dữ liệu và lịch expiry |
| Immutable retention | Theo dõi thời điểm có thể xử lý, không tự xóa ngoài nghĩa vụ |
| Deletion ledger | Ghi scope và quyết định xóa để áp lại sau restore |
| Restore quarantine | Phục hồi trong vùng cách ly, không phục vụ ngay |
| Replay/reconciliation | Áp lại xóa, ACL, classification và retention mới |
| Rebuild downstream | Search, cache, BI, RAG, exports dựa trên trạng thái hiện hành |
| Evidence | Ghi nguồn backup, policy, pending/verified status |

### Restore runbook

```mermaid
flowchart TD
  BAK["Backup có dữ liệu lịch sử"] --> ISO["Restore trong vùng cách ly"]
  ISO --> POL["Lấy current deletion ledger, holds, ACL, classification"]
  POL --> APPLY["Áp lại delete/restrict/tombstones"]
  APPLY --> REBUILD["Rebuild cache/index/derived theo source version"]
  REBUILD --> TEST{"Kiểm không còn stale data được phục vụ?"}
  TEST -- "Không" --> BLOCK["Không mở serving / điều tra"]
  TEST -- "Có" --> OPEN["Mở phục vụ theo phê duyệt"]
  OPEN --> AUD["Audit restore scope và unresolved copies"]
```

**Không nói “đã xóa mọi bản sao” khi backup vẫn có raw dữ liệu.** Báo cáo chính xác rằng primary đã xử lý, backups đang chờ vòng đời hoặc biện pháp được phê duyệt, và restore bị ràng buộc bởi reconciliation.

## 18. Cryptographic erasure: khi nào có ích?

**Cryptographic erasure (crypto-shredding)** có thể làm dữ liệu mã hóa không còn giải mã được bằng cách vô hiệu hóa hoặc tiêu hủy khóa phù hợp, **nếu thiết kế từ đầu cho phép xóa phạm vi độc lập**.

Các điều kiện cần xem xét:

1. Mỗi dataset/subject/tenant hay phân vùng có key hierarchy phù hợp với deletion scope.
2. Khóa phải thực sự bị vô hiệu hóa ở **mọi bản, replica, key backup** liên quan.
3. Không có plaintext copy trong log, memory dump, cache, file export hoặc processor.
4. Không có khóa khác, key wrapping path hoặc snapshot cho phép phục hồi.
5. Việc tiêu hủy khóa có evidence và phù hợp quản trị KMS/HSM.
6. Có kiểm thử thử giải mã sau khi quy trình hoàn tất trong phạm vi an toàn.
7. Có xem ảnh hưởng tới các record khác cùng khóa — không vô hiệu hóa key chung làm mất dữ liệu phải giữ.
8. Phải xét nghĩa vụ giữ/hold trước khi hủy khóa.

**Xóa key của toàn tenant để xóa một file là nguy hiểm** nếu key đó còn bảo vệ những tài sản vẫn cần. Ngược lại, nếu chỉ đổi trạng thái ứng dụng nhưng plaintext đã xuất sang CSV thì hủy một key không giải quyết CSV.

### Không đồng nghĩa tiêu hủy byte vật lý

Crypto-erasure có thể làm ciphertext không đọc được, nhưng các bytes mã hóa vẫn còn trong storage. Thuật ngữ, phương pháp và bằng chứng cần phù hợp với tiêu chí xóa đang áp dụng; không mô tả như thao tác overwrite mọi sector.

## 19. Processor, subprocessor và bên nhận bên ngoài

Khi dữ liệu được chia sẻ, một **bản bên ngoài** có thể sống lâu hơn bản nguồn. Recipient có thể là nhà cung cấp OCR, cloud storage, dịch vụ analytics, email, BI, hỗ trợ khách hàng hoặc AI.

### Trước khi gửi yêu cầu xóa cho processor

- Xác định **recipient identity**, hợp đồng, purpose và dữ liệu chính xác họ nhận.
- Kiểm tra bản nào thuộc họ và bản nào đã đi tiếp tới subprocessor.
- Xác định yêu cầu xóa/trả hoặc correction theo contract và nghĩa vụ áp dụng.
- Dùng **reference/subject scope đáng tin**, tránh gửi lại cả hồ sơ raw chỉ để yêu cầu xóa.
- Bảo vệ kênh và quyền gửi lệnh xóa; không cho người dùng giả mạo yêu cầu tới vendor.
- Xác định ACK nào có nghĩa **received**, **accepted**, **completed**, **backup pending**.
- Đối soát retry, thất bại, những bản đã tải và ngoại lệ.
- Ghi scope của các hệ thống không thể xác minh, không tự gắn `ALL_COPIES_DELETED`.

### Ví dụ trạng thái bên nhận

| State | Ý nghĩa |
| --- | --- |
| `NOT_SENT` | Chưa gửi yêu cầu |
| `SENT` | Đã gửi, chưa chứng minh đối tác nhận |
| `RECEIVED` | Đối tác đã nhận theo giao thức |
| `ACCEPTED` | Đối tác xác nhận nhận xử lý |
| `PRIMARY_CONFIRMED` | Bản chính bên nhận được xác nhận xử lý |
| `BACKUP_PENDING` | Bản backup/retention khác còn chờ |
| `SUBPROCESSOR_PENDING` | Chưa đối soát nhà cung cấp phụ |
| `EXCEPTION_REPORTED` | Có giới hạn/nghĩa vụ giữ được báo |
| `CLOSED_WITH_EVIDENCE` | Phạm vi xử lý và bằng chứng được chốt |

**Thông báo “204 No Content” từ một API không tự chứng minh mọi backup và subprocessor đã được xóa.** Đánh giá hợp đồng và bằng chứng cần dựa trên hành vi cụ thể của hệ thống bên nhận.

### Ngăn onward transfer không được duyệt

Việc ngừng gửi data mới, thu hồi API key hoặc chấm dứt hợp đồng có thể cần thiết nhưng không xóa những bản đã gửi trước đó. Recipient registry, data sharing contract và processor inventory nên hỗ trợ lệnh xử lý vòng đời **sau khi chuyển**.

## 20. OCR, AI, RAG và dữ liệu dẫn xuất

Một pipeline AI có thể tạo nhiều bản dẫn xuất từ ảnh hoặc hồ sơ:

```text
Original document
  -> OCR text
  -> document chunks
  -> embeddings
  -> vector index
  -> retrieval cache
  -> prompt/model response
  -> agent trace/evaluation dataset
  -> provider log/backup
```

Khi nguồn hết retention, chỉ xóa `original_document` không tự xử lý các đối tượng còn lại.

### Các loại dữ liệu cần đánh giá

| Tài sản | Rủi ro sau xóa source | Hướng xử lý |
| --- | --- | --- |
| OCR text | Giữ nguyên thông tin định danh | Xóa/hạn chế theo source lineage và purpose |
| RAG chunk | Có raw văn bản hoặc dữ liệu hiếm | Invalidate/delete chunk theo source/version/ACL |
| Embedding | Có thể hỗ trợ liên kết hoặc suy luận | Không mặc định anonymous; đánh giá index và bản cache |
| Search metadata | Title, filename, snippet có PII | Kiểm schema, xóa/reindex |
| Prompt | Có raw hồ sơ/chunk | Đánh giá app/provider logging và retention |
| Model response | Có thể lặp thông tin nguồn | Quản lý cache/output/exports theo policy |
| Agent tool trace | Có arguments/results nhạy cảm | Log allowlist, không giữ raw mặc định |
| AI evaluation dataset | Có mẫu đã được lưu lại | Mục đích/retention riêng và source lineage |
| Training dataset | Có data từ source | Đánh giá nguồn, purpose, các bản sao, nghĩa vụ |
| Model weights | Có thể chịu ảnh hưởng của dữ liệu huấn luyện | Không hứa xóa ảnh hưởng đã học nếu không có cơ chế/bằng chứng |
| Provider/subprocessor | Có bản request/response hoặc backup | Contract, deletion request, reconciliation |

### “Xóa khỏi vector index” phải kiểm cả đường truy xuất

Một chunk có thể không còn kết quả khi search bằng một câu hỏi, nhưng vẫn tồn tại trong collection hoặc backup. Cần xác minh theo **source ID/version, tenant, document ID và index generation**; kiểm trực tiếp quyền truy vấn phù hợp, không chỉ dựa trên một truy vấn ngẫu nhiên.

### Model unlearning cần bằng chứng riêng

Nếu dữ liệu đã góp phần huấn luyện một mô hình, việc xóa bản dataset khỏi ổ đĩa **không đồng nghĩa mọi ảnh hưởng của dữ liệu đã biến mất khỏi mô hình**. Các kỹ thuật unlearning/retraining và phương pháp kiểm chứng phụ thuộc model, pipeline và threat model; không được tự tuyên bố “đã xóa dữ liệu khỏi trọng số” nếu không có bằng chứng. Việc cần làm là inventory, đánh giá trách nhiệm, hạn chế dùng dữ liệu ngoài purpose và phối hợp owner/provider theo chính sách.

## 21. Test, staging và dữ liệu tạm

Một bản snapshot production dùng để tái hiện lỗi vẫn là **một bản copy có vòng đời riêng**. Sau khi source bị xóa, snapshot đó có thể tiếp tục tồn tại trên CI runner, laptop, object storage hoặc môi trường staging.

### Nguyên tắc

1. Ưu tiên **synthetic data** khi chỉ cần schema, format, concurrency và tình huống lỗi.
2. Dùng fake credentials và test recipients không gửi ra khách hàng thật.
3. Khi dùng dữ liệu có nguồn từ production, cần approval, quyền, tối thiểu hóa và retention riêng.
4. Không gửi raw data test vào SaaS log/AI provider chưa duyệt.
5. Dọn test databases, caches, job artifacts, CI logs và snapshots.
6. Không suy ra pseudonymized data là anonymous vì hash/email đã bị thay.
7. Khi source bị xóa, kiểm liệu test copy và các bản dẫn xuất có phải xử lý theo policy không.
8. Test deletion bằng **mã giả**, không dùng thông tin cá nhân hoặc token đang hoạt động.

### TTL cho dữ liệu tạm

Temporary upload, outbox/retry, multipart fragments, OCR working directory, report cache và file export nên có **owner, TTL, cleanup job, metric và alert**. TTL là điều kiện dọn, không tự chứng minh tất cả bản sao đã bị xóa tức thì.

## 22. Deletion policy cần rõ điều kiện và phạm vi

Một policy sử dụng trong hệ thống nhiều service nên có:

- `policy_id` và version.
- `source_asset_ref`, data category và classification.
- `purpose_ref`, retention trigger, allowed retention exceptions.
- `subject/resource/tenant scope` và điều kiện xác minh.
- `hold_check`, reviewer/owner.
- `delete_targets`, phương pháp, SLA nội bộ và dependency.
- `downstream_copy_refs`, xử lý processor/backup/AI/exports.
- `verification_criteria` và cách ghi bằng chứng.
- `retry/idempotency`, tombstone, stale-write protection.
- `audit_retention` không chứa raw payload.
- `reassessment_triggers` khi lineage hoặc nguồn/recipient thay đổi.

### Policy YAML minh họa

```yaml
data_deletion_policy:
  policy_id: DELETE-IDENTITY-DOCUMENT-EXAMPLE-V1
  state: DRAFT_FOR_REVIEW
  owner_role: identity-data-owner
  processing_activity_ref: ACT-IDENTITY-VERIFICATION
  classification_ref: RESTRICTED-IDENTITY

  eligibility:
    trigger: verification_purpose_completed_and_retention_due
    source_retention_policy_ref: IDENTITY-DOC-RETENTION
    require_authoritative_hold_check: true
    require_verified_scope: true
    do_not_override_retention_obligation: true

  scope:
    asset_types:
      - identity_document_image
      - identity_ocr_text
    tenant_scope: verified_authorized_tenant
    subject_scope_ref: resolved_by_backend
    subject_id_from_untrusted_request: forbidden
    shared_records_require_review: true

  targets:
    - target: primary_database
      operation: delete_authorized_records
      verification: authoritative_record_check
    - target: object_storage
      operation: delete_eligible_object_versions
      verification: version_and_access_review
    - target: cache_and_search
      operation: invalidate_and_reindex
      verification: source_version_check
    - target: rag_and_derived_assets
      operation: delete_by_source_lineage
      verification: chunk_index_cache_check
    - target: queues_and_retry
      operation: apply_retention_and_stop_replay
      verification: backlog_and_tombstone_review
    - target: approved_processor
      operation: notify_and_reconcile
      verification: contract_evidence
    - target: backup_archive
      operation: lifecycle_and_restore_reconciliation
      verification: expiry_or_restriction_evidence

  invariants:
    idempotent_retries: required
    stale_recreation: forbidden
    legal_hold_preserved: true
    never_log_raw_value: true
    no_cross_tenant_deletion: true
    source_revision_required: true

  audit:
    event_schema_ref: DATA-DELETION-AUDIT-V1
    raw_deleted_values_logged: false
    audit_retention_policy_ref: DELETION-AUDIT-RETENTION

  governance:
    reviewer_role: privacy-and-retention-owner
    approval_ref: null
    integration_test_ref: null
    last_reviewed_at: null
```

**Đây là cấu trúc minh họa**, không phải cú pháp tự chạy của database, Spring Boot hoặc hệ KMS. `DRAFT_FOR_REVIEW` và `approval_ref: null` nghĩa là chưa được duyệt để áp dụng production.

### Source và derived output có thể khác retention

Một `verification_status` còn phục vụ workflow hợp lệ không được xóa chỉ vì ảnh giấy tờ đã hết mục đích. Ngược lại, giữ `verification_status` không cấp phép giữ ảnh/OCR vô hạn. Cần khai báo **retention theo từng tài sản và mục đích**.

## 23. API tiếp nhận deletion request

Một deletion API cần phân biệt việc **nhận yêu cầu** và việc **đã hoàn tất**.

### Ví dụ contract

```http
POST /v1/deletion-requests
Authorization: Bearer <approved-session-token>
Content-Type: application/json
Idempotency-Key: opaque-request-key

{
  "assetType": "identity_document",
  "assetRef": "DOC-EXAMPLE-104",
  "reasonCode": "RETENTION_DUE"
}
```

Đây là request minh họa. **Không** chấp nhận `assetRef` do client gửi như bằng chứng quyền; backend phải xác minh subject, tenant, resource relationship, purpose và retention.

Response khởi tạo:

```json
{
  "requestRef": "DELETE-REQUEST-EXAMPLE-104",
  "state": "VALIDATING",
  "scope": "AUTHORIZED_ASSET_ONLY"
}
```

Query trạng thái:

```http
GET /v1/deletion-requests/DELETE-REQUEST-EXAMPLE-104
```

```json
{
  "requestRef": "DELETE-REQUEST-EXAMPLE-104",
  "state": "DOWNSTREAM_RECONCILING",
  "primaryState": "VERIFIED",
  "derivedState": "PENDING",
  "processorState": "PENDING",
  "backupState": "CONTROLLED_PENDING_EXPIRY"
}
```

**Không trả raw hồ sơ hoặc ID của subject khác trong status API**. Request/status endpoint phải có authz và tránh lộ existence (IDOR/BOLA).

### Idempotency-Key không thay xác thực

Idempotency giúp retry cùng một thao tác mà không tạo nhiều kết quả mâu thuẫn. Nó không ngăn một user xóa dữ liệu người khác nếu thiếu resource-level authorization. Phải ràng buộc idempotency tới **caller/tenant/scope và request semantics**.

## 24. SQL mẫu: xóa theo scope và tránh xóa nhầm

Một bảng nghiệp vụ giả lập:

```sql
CREATE TABLE case_temp_documents (
    tenant_id     VARCHAR(64) NOT NULL,
    document_id   VARCHAR(64) NOT NULL,
    case_id       VARCHAR(64) NOT NULL,
    object_ref    VARCHAR(128) NOT NULL,
    created_at    TIMESTAMP NOT NULL,
    retention_at  TIMESTAMP,
    legal_hold    BOOLEAN NOT NULL DEFAULT FALSE,
    PRIMARY KEY (tenant_id, document_id)
);
```

Truy vấn xác định candidate:

```sql
SELECT tenant_id, document_id, case_id, object_ref
FROM case_temp_documents
WHERE tenant_id = :verified_tenant
  AND retention_at IS NOT NULL
  AND retention_at <= :approved_cutoff
  AND legal_hold = FALSE;
```

Lệnh xóa minh họa:

```sql
DELETE FROM case_temp_documents
WHERE tenant_id = :verified_tenant
  AND document_id = :approved_document
  AND retention_at IS NOT NULL
  AND retention_at <= :approved_cutoff
  AND legal_hold = FALSE;
```

### Những điểm phải xem xét

- Đây là **SQL minh họa**, không tự chạy hoặc áp trên dữ liệu thật.
- `legal_hold` trong bảng không nên là nguồn duy nhất nếu hold được quản lý tại authoritative service khác. Cần quyết định **cùng transaction hoặc giao thức nhất quán phù hợp** với hold state.
- Nếu xóa metadata row trước khi biết object key/version và downstream lineage, workflow có thể mất căn cứ xử lý object. Cần ghi **authorized deletion manifest** trước hoặc trong transaction theo kiến trúc.
- Không dùng `WHERE email = :request_email` từ input chưa xác minh để xóa hàng loạt.
- Row count = 0 có thể nghĩa **đã xóa trước**, **không tồn tại** hoặc **không đủ điều kiện**; không tự báo success erasure.
- `RETURNING` hoặc cách lấy IDs chỉ nên dùng trong vùng xử lý an toàn; không log raw identifiers/paths tùy tiện.
- Xóa row không xử lý object versions, log, backup, processor và phục hồi.
- Cần xem transaction isolation, lock và state change để tránh race với hold/retention edits.

### Partition drop và tenant scoping

Xóa partition theo thời gian có thể hiệu quả khi mọi record trong đó có **cùng trigger**, không còn hold và không chứa record từ tenant/purpose khác phải giữ. Nếu partition trộn dữ liệu, drop có thể gây mất thông tin hợp lệ. Việc “nhanh hơn” không thay requirement **đúng scope và có bằng chứng**.

## 25. Python minh họa: deletion job idempotent

Mã dưới đây mô tả một **orchestrator giả lập** trên nguồn dữ liệu synthetic. Nó chỉ mô phỏng logic phối hợp, **không xóa database, object storage hay người dùng thật**.

```python
from dataclasses import dataclass
from enum import Enum

class State(str, Enum):
    REQUESTED = "REQUESTED"
    HOLD_REVIEW = "HOLD_REVIEW"
    ELIGIBLE = "ELIGIBLE"
    PRIMARY_VERIFIED = "PRIMARY_VERIFIED"
    DOWNSTREAM_PENDING = "DOWNSTREAM_PENDING"
    CLOSED_WITH_SCOPE = "CLOSED_WITH_SCOPE"

@dataclass(frozen=True)
class DeleteRequest:
    request_ref: str
    tenant_ref: str
    asset_ref: str
    policy_version: int

class FakeDeletionStore:
    def __init__(self) -> None:
        self.assets = {("TENANT-DEMO", "DOC-DEMO-104")}
        self.holds = set()
        self.events = {}
        self.downstream_ack = set()

    def process(self, req: DeleteRequest) -> State:
        key = (req.tenant_ref, req.asset_ref)
        if req.policy_version != 1:
            raise ValueError("UNSUPPORTED_POLICY_VERSION")

        if key in self.holds:
            self.events[req.request_ref] = State.HOLD_REVIEW
            return State.HOLD_REVIEW

        # discard là idempotent: chạy lại không xóa dữ liệu khác.
        self.assets.discard(key)
        self.events[req.request_ref] = State.PRIMARY_VERIFIED

        if key not in self.downstream_ack:
            self.events[req.request_ref] = State.DOWNSTREAM_PENDING
            return State.DOWNSTREAM_PENDING

        self.events[req.request_ref] = State.CLOSED_WITH_SCOPE
        return State.CLOSED_WITH_SCOPE

store = FakeDeletionStore()
request = DeleteRequest(
    request_ref="DELETE-DEMO-104",
    tenant_ref="TENANT-DEMO",
    asset_ref="DOC-DEMO-104",
    policy_version=1,
)

assert store.process(request) == State.DOWNSTREAM_PENDING
assert ("TENANT-DEMO", "DOC-DEMO-104") not in store.assets

store.downstream_ack.add(("TENANT-DEMO", "DOC-DEMO-104"))
assert store.process(request) == State.CLOSED_WITH_SCOPE
```

### Cần bổ sung gì trong production?

- Verify caller và approved scope từ authoritative identity/asset services.
- Kiểm hold, retention, resource ownership, purpose trong cơ chế nhất quán phù hợp.
- Durable transaction/outbox và revisioned deletion manifest.
- Retry/backoff, dedup, idempotent fan-out, DLQ và deadline phù hợp.
- Audit metadata có tính toàn vẹn, không ghi raw data.
- Error handling không tạo plaintext dump.
- Callback/ACK verification từ downstream và processor.
- Backup/restore reconciliation và event replay safeguards.
- Không báo `CLOSED_WITH_SCOPE` nếu chỉ có một ACK giả hoặc thiếu bản cần xử lý.

Mã fake dùng `discard` để minh họa idempotency của một tập in-memory, **không mô phỏng đảm bảo physical erasure**.

## 26. Java/Spring Boot: service contract để tránh xóa nhầm

Một ứng dụng Spring Boot có thể tách API, authorization, retention decision và background deletion:

```java
package example.deletion;

public record VerifiedDeleteCommand(
    String requestRef,
    String actorRef,
    String tenantRef,
    String assetRef,
    long expectedSourceVersion
) {}

public enum DeletionDecision {
    ELIGIBLE,
    HOLD_REVIEW,
    NOT_AUTHORIZED,
    RETENTION_NOT_DUE
}
```

Pseudocode service:

```java
package example.deletion;

public final class DeletionApplicationService {
    private final DeletePolicyEngine policy;
    private final DeletionRequestRepository jobs;
    private final OutboxPublisher outbox;

    public DeletionApplicationService(
        DeletePolicyEngine policy,
        DeletionRequestRepository jobs,
        OutboxPublisher outbox
    ) {
        this.policy = policy;
        this.jobs = jobs;
        this.outbox = outbox;
    }

    public String requestDeletion(VerifiedDeleteCommand command) {
        DeletionDecision decision = policy.evaluate(command);

        if (decision != DeletionDecision.ELIGIBLE) {
            // Không log raw record, không tự bỏ qua hold.
            return jobs.recordReviewedDecision(command, decision);
        }

        // Trong triển khai thực phải dùng transaction/outbox phù hợp.
        String jobRef = jobs.upsertIdempotentJob(command);

        outbox.enqueueDeletionRequested(
            jobRef,
            command.tenantRef(),
            command.assetRef(),
            command.expectedSourceVersion()
        );

        return jobRef; // "accepted", KHÔNG phải "deleted everywhere"
    }
}
```

Đoạn mã **không biên dịch độc lập** vì các interface là giả lập và transaction chưa được triển khai. Điểm thiết kế là **policy decision trước job**, không tin ID client và không trả trạng thái đã xóa khi mới enqueue.

### Một số invariant

- Không để caller gửi `legalHold=false` như một mệnh lệnh bỏ kiểm.
- Không để job chọn tenant từ một ID được đoán.
- Không xóa nhầm record khi expected revision đã thay.
- Không publish event trống thiếu target/version.
- Không xóa manifest trước khi đối soát downstream.
- Không để queue retry tạo bản ghi trở lại từ snapshot cũ.
- Không dùng exception message chứa raw payload làm audit.
- Không gắn `deleted=true` khi chỉ gửi lệnh.

## 27. Phân tán nhiều service: Saga, outbox và idempotency

Xóa dữ liệu qua nhiều service thường không thể là **một transaction ACID** chung giữa database, object store, search index, vendor và backup.

### Luồng khuyến nghị

```mermaid
flowchart TD
  EVT["Retention expiry / verified deletion request"] --> AUTH["Policy + identity + hold review"]
  AUTH --> PLAN["Versioned deletion manifest + scope"]
  PLAN --> GATE["Restrict access / stop egress"]
  GATE --> OUT["Durable outbox: delete requested"]
  OUT --> DB["Primary DB + object storage"]
  OUT --> IDX["Cache / search / BI / RAG"]
  OUT --> VEN["Processor notifications"]
  OUT --> BACK["Backup/restore policy reconciliation"]
  DB --> STATUS["Per-target status + evidence"]
  IDX --> STATUS
  VEN --> STATUS
  BACK --> STATUS
  STATUS --> VERIFY{"Đạt điều kiện đóng scope?"}
  VERIFY -- "Không" --> RETRY["Retry / pending / review"]
  RETRY --> OUT
  VERIFY -- "Có" --> CLOSED["CLOSED_WITH_SCOPE"]
```

### Vì sao cần outbox?

Nếu cập nhật DB thành “đã yêu cầu xóa” thành công nhưng service crash trước khi phát sự kiện, downstream không biết phải xử lý. Transactional outbox hoặc cơ chế durable tương đương giúp đảm bảo sự kiện cần phát có thể được phục hồi theo trạng thái đã commit. Nó **không tự cho đúng thứ tự, exactly-once end-to-end hoặc bảo đảm bản nhận đã xóa**.

### Idempotency và thứ tự

- Event có `deletion_request_ref`, `tenant_ref`, `asset_ref`, `source_version` và policy ref phù hợp.
- Consumer lưu **trạng thái/tombstone đủ lâu** để loại stale events.
- Retry không xóa tài sản khác khi key trùng tên giữa tenant.
- Event được xử lý lặp phải trả outcome nhất quán.
- Lỗi một target không được báo job toàn hệ thống hoàn tất.
- Xử lý race “delete vs update/new consent/hold” theo quy tắc rõ ràng.
- Consumer chết lâu hoặc reconnect từ snapshot phải reconcile deletion ledger.

**Exactly-once delivery ở một thành phần không đồng nghĩa exactly-once deletion trên mọi hệ thống.** Cần thiết kế logic idempotent và reconciliation.

## 28. Deletion manifest: mô tả công việc trước khi xóa

Một manifest giúp job biết bản nào phải xử lý **trước khi nguồn metadata bị xóa**.

```yaml
deletion_manifest:
  request_ref: DELETE-REQUEST-EXAMPLE-104
  state: ELIGIBLE
  policy_ref: DELETE-IDENTITY-DOCUMENT-EXAMPLE-V1
  source_version: 13

  verified_scope:
    tenant_ref: TENANT-EXAMPLE-A
    asset_refs:
      - DOC-EXAMPLE-104
      - OCR-EXAMPLE-104

  targets:
    - target_ref: primary_document_db
      state: PENDING
    - target_ref: object_store_versions
      state: PENDING
    - target_ref: search_index
      state: PENDING
    - target_ref: rag_chunks
      state: PENDING
    - target_ref: approved_ocr_processor
      state: PENDING
    - target_ref: backup_restore_control
      state: CONTROLLED_PENDING_EXPIRY

  constraints:
    hold_review_ref: HOLD-CHECK-EXAMPLE-104
    raw_values_in_manifest: false
    allow_stale_recreation: false

  evidence:
    validation_ref: RETENTION-REVIEW-EXAMPLE-104
    closed_at: null
```

**Manifest vẫn là tài sản nhạy cảm** vì references, tenant, asset relationships và processing events có thể giúp suy ra cá nhân. Chỉ lưu đúng metadata cần, có quyền/retention/tính toàn vẹn; không sao chép số giấy tờ, file bytes, OCR text vào manifest.

### Manifest không tự là sự thật cuối

Một target có thể ghi `SUCCESS` nhưng policy yêu cầu kiểm chứng khác, ví dụ list tất cả object versions hoặc kiểm source ACL. Cần **verification semantics cho từng target** và trạng thái `PENDING/RETRY/EXCEPTION` chính xác.

## 29. Kiểm chứng xóa: xác minh ở đúng tầng

Một thiết kế thường gặp:

```text
DELETE returned 1 row
  => mark ALL_DATA_ERASED = true
```

Đây là kết luận sai phạm vi. Một row delete chỉ chứng minh một thao tác trong một database theo ngữ nghĩa cụ thể.

### Những tầng cần kiểm

| Tầng | Kiểm chứng phù hợp |
| --- | --- |
| Application API | Tài sản không còn được phục vụ trái policy; authz đúng |
| Primary DB | Row/field scope được xử lý theo phương pháp đã duyệt |
| Replica | Đã apply thay đổi hoặc còn độ trễ/pending |
| Object store | Current và eligible versions được xử lý, kiểm download paths |
| Search/cache | Không trả stale document, reindex/invalidate hoàn tất |
| ETL/BI | Materialized views và raw copies theo lineage được xử lý |
| Queue/CDC | Tombstone/replay/retention kiểm soát |
| Log/APM | Các bản raw được xử lý/hạn chế theo policy, không tạo mới |
| RAG/AI | Chunk, embeddings, source links, prompt cache có trạng thái |
| Processor | Có acknowledgment/evidence theo contract |
| Backup | Expiry/restriction và restore reconciliation còn hiệu lực |
| Test/staging | Snapshot/CI artifact được dọn theo scope |
| Audit | Có event, reviewer, policy version, outcome mà không raw |

### Kiểm chứng trực tiếp nhưng không gây rò

Không gửi raw record cho một “verification service” khác chỉ để kiểm nó có còn hay không. Dùng **authorized reference, source version và truy vấn hạn chế**. Khi xác minh ngoài hệ thống, không phát tán thêm identifier nhạy cảm ngoài contract.

### Không tự xóa bằng chứng audit

Audit có thể cần bảo toàn để giải trình lý do, thời điểm và kết quả xóa. Nhưng audit không nên chứa **nội dung đã xóa** và phải có retention/need-to-know riêng.

## 30. Audit deletion: đủ để giải trình, không tạo bản sao mới

Một event mẫu:

```yaml
data_deletion_audit:
  event_id: DELETE-AUDIT-EXAMPLE-104
  occurred_at: "2026-11-30T11:00:00+07:00"

  request:
    request_ref: DELETE-REQUEST-EXAMPLE-104
    trigger_code: RETENTION_DUE
    tenant_ref: TENANT-EXAMPLE-A
    asset_scope_ref: IDENTITY-DOCUMENT-SCOPE-EXAMPLE
    requester_role: authorized_retention_worker

  policy:
    policy_ref: DELETE-IDENTITY-DOCUMENT-EXAMPLE-V1
    policy_version: 1
    hold_review_ref: HOLD-CHECK-EXAMPLE-104
    decision: ELIGIBLE

  execution:
    primary_state: VERIFIED
    search_state: VERIFIED
    processor_state: ACK_PENDING
    backup_state: CONTROLLED_PENDING_EXPIRY
    overall_state: DOWNSTREAM_RECONCILING

  verification:
    evidence_ref: DELETE-EVIDENCE-EXAMPLE-104
    reviewer_role: data-lifecycle-owner
    all_copies_deleted: false

  privacy:
    raw_identifier_logged: false
    raw_document_logged: false
    raw_ocr_logged: false
    audit_retention_policy_ref: DELETION-AUDIT-RETENTION
```

`all_copies_deleted: false` và `overall_state: DOWNSTREAM_RECONCILING` giúp ngăn kết luận quá mức. Audit event **không được dùng như một nơi giữ raw payload mới**; các reference cũng cần phân quyền.

### Có thể lưu “đã xóa cái gì” mà không lưu dữ liệu gốc

- Asset type và scoped reference.
- Policy, version, legal-hold decision.
- Service/target và kết quả.
- Thời điểm, request ID, job ID.
- Bằng chứng kiểm chứng.
- Reason/error code đã được kiểm soát.
- Các ngoại lệ, độ trễ và người chịu trách nhiệm.

Không ghi password, email, ảnh, OCR text, SQL bind values hoặc full request body vào log xóa.

## 31. Theo dõi độ trễ và độ tin cậy

Một hệ deletion nên đo:

| Metric | Câu hỏi |
| --- | --- |
| `deletion_policy_coverage` | Bao nhiêu assets có policy/owner? |
| `deletion_requests_by_trigger` | Yêu cầu bắt nguồn từ retention, end purpose, request? |
| `deletion_eligibility_review_pending` | Bao nhiêu yêu cầu thiếu căn cứ/hold review? |
| `primary_delete_lag` | Độ trễ từ eligible tới primary verified? |
| `downstream_cleanup_lag` | Index/cache/RAG/BI xử lý chậm bao lâu? |
| `processor_ack_pending` | Vendor nào chưa xác nhận? |
| `backup_expiry_pending` | Những bản đang chờ lifecycle nào? |
| `stale_recreation_attempts` | Có consumer cố reinsert dữ liệu cũ? |
| `deletion_retry_backlog` | Có job nào kẹt/retry quá nhiều? |
| `cross_tenant_delete_denials` | Có request định xóa sai tenant? |
| `hold_conflict_findings` | Có tác vụ muốn xóa dữ liệu đang hold? |
| `orphan_derived_assets` | Có index/chunk không còn nguồn nhưng chưa xử lý? |
| `restore_reintroduced_deleted_data` | Backup restore có hồi sinh bản cũ? |
| `audit_raw_payload_leaks` | Log xóa có sao raw? |
| `false_completion_reports` | Có job báo complete nhưng target còn pending? |
| `temporary_asset_retention_overdue` | Staging, exports, OCR working files tồn tại quá hạn? |

Các chỉ số phải được định nghĩa theo **scope và đơn vị**. “1.000 requests completed” vô nghĩa nếu `completed` chỉ là accept hàng đợi, không phản ánh đúng mục tiêu xóa đã duyệt.

## 32. Lỗi và các tình huống phải fail-safe

Các trường hợp:

- Retention policy service timeout.
- Legal hold registry không thể truy cập.
- Source asset bị đổi tenant/owner.
- Row version thay đổi khi job chạy.
- Object store từ chối xóa do retention/lock.
- Search index downtime.
- Processor không trả acknowledgment.
- Queue replay stale update.
- Backup restore đang phục vụ bản snapshot cũ.
- Vendor API trả 200 nhưng chỉ nhận request.
- Deletion manifest mất một target mới tạo sau khi plan.
- Một transaction xóa thành công nhưng outbox publish lỗi.
- Tài liệu thuộc nhiều subject/case.
- Trường hợp quyền xóa của một người xung đột nghĩa vụ giữ của người khác.
- Log debug khi xử lý lỗi vô tình ghi raw source.

### Phản ứng phù hợp

| Sự kiện | Hành vi |
| --- | --- |
| Policy/hold unavailable | Không bỏ qua và xóa nhầm; đưa review/retry |
| Primary xóa được, index lỗi | Ghi partial, hạn chế access/retry |
| Processor chưa xác nhận | `PROCESSOR_DELETE_PENDING` |
| Object locked | Ghi exception/retention; không giả xác nhận đã xóa |
| Source revision đổi | Re-evaluate scope và policy |
| Event cũ reinsert | Tombstone/version gate chặn; cảnh báo |
| Cross-tenant input | Deny, không lộ existence |
| Không đủ lineage | Review và cải thiện inventory, không tự ghi “all clean” |
| Backup restore | Quarantine và reconcile trước serving |
| Audit pipeline lỗi | Cân nhắc durable evidence/outbox theo risk; không dump raw |

Không phải mọi lỗi đều phải block hệ thống production hoàn toàn; cần xác định hành vi an toàn tương ứng mức rủi ro và nghiệp vụ. **Không chọn fail-open theo cách khôi phục dữ liệu đã bị cấm phục vụ**.

## 33. Ma trận kiểm thử đầy đủ

Dùng **synthetic fixtures**, test tenants và services mocks/containers được kiểm soát; không cần dữ liệu người thật.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Retention tới hạn, không hold | Được đánh giá eligible đúng scope |
| Retention chưa tới hạn | Không xóa |
| Purpose kết thúc nhưng còn nghĩa vụ giữ | Restrict/hold review, không mất chứng cứ |
| Hold chỉ một file trong case | Xử lý phần khác theo policy, không giữ toàn bộ vô hạn |
| User chưa xác minh yêu cầu xóa | Không thực thi |
| User tenant A yêu cầu xóa tenant B | Deny/không lộ metadata |
| Service account thiếu delete entitlement | Không thực thi |
| Hai requests cùng idempotency key/scope | Không tạo hai job gây hành vi mâu thuẫn |
| Retry sau primary success | Không làm mất record khác |
| Source version thay đổi giữa plan và delete | Re-evaluate, không xóa sai revision |
| Soft delete flag được set | Không báo physical deletion |
| DELETE SQL trả row count 0 | Không tự suy ra mọi bản đã xóa |
| FK shared record giữa hai subject | Không cascade xóa dữ liệu của người khác |
| Object store có versioning | Rà eligible versions, không chỉ current marker |
| Object lock/retention ngăn delete | Ghi pending/exception đúng |
| CDN vẫn phục vụ object đã xóa | Test fail, invalidate/chặn |
| Cache tiếp tục trả record sau delete | Test fail, recheck state/invalidate |
| Search index nhận stale update sau delete | Tombstone/version ngăn reinsert |
| CDC replay old event | Không hồi sinh data |
| Kafka tombstone đã gửi | Không tự báo mọi broker/consumer đã sạch |
| DLQ chứa raw request | Không bỏ qua retention/processor |
| OCR image xóa nhưng OCR text còn | Derived cleanup bắt lỗi |
| RAG chunk theo source còn truy xuất | Chặn trước prompt và xóa/invalidate |
| Embedding đã tạo từ nguồn | Đánh giá theo lineage; không gọi anonymous mặc định |
| AI prompt cache còn raw | Copy management và provider follow-up |
| Model weights chịu ảnh hưởng nguồn training | Không tuyên bố unlearning khi chưa có căn cứ |
| ETL warehouse chứa raw copy | Xử lý theo source lineage/purpose |
| CSV export đã gửi cho recipient | Reconcile, không coi source delete là đủ |
| Log chứa raw doc/secret | Incident/retention review, không tự xóa audit trái nghĩa vụ |
| Mapping/token vault còn khóa tra ngược | Xử lý theo policy riêng, không tự anonymous |
| Processor chưa ACK deletion | Trạng thái pending |
| Subprocessor chưa được đối soát | Không đóng all-copies |
| Backup còn snapshot cũ | Backup pending/restore gate |
| Restore đem dữ liệu đã xóa trở lại | Quarantine và reconciliation |
| Data subject request thiếu scope | Review, không delete rộng theo email tùy ý |
| Audit sau delete có raw values | Test fail |
| Staging file quá TTL | Cleanup/alert |
| Một derived asset mới ngoài inventory | Discovery/lineage review, không đóng thiếu target |
| Job closed nhưng còn pending targets | Consistency test fail |

### Tách thành các nhóm test

1. **Decision tests:** purpose, retention, hold, owner, tenant, shared data.
2. **Executor tests:** idempotency, transactional integrity, object versions, failures.
3. **Event/distributed tests:** outbox, replay, tombstone, ordering, retry/DLQ.
4. **Derived tests:** cache/search/BI/OCR/RAG/AI/exports.
5. **Lifecycle tests:** processor acknowledgment, backups, restore và retention.
6. **Reporting tests:** audit metadata, outcome semantics, quyền status API.

Một unit test gọi hàm `delete()` một lần thành công **không chứng minh hệ thống đã hoàn thành nghĩa vụ xóa theo scope**.

## 34. Kiểm thử synthetic canary và assert phạm vi

Có thể dùng dữ liệu giả:

```json
{
  "tenantRef": "TENANT-TEST-A",
  "subjectRef": "SUBJECT-TEST-01",
  "documentRef": "DOC-TEST-104",
  "ocrText": "SYNTHETIC_DOCUMENT_CANARY_4K8",
  "exportRef": "EXPORT-TEST-104",
  "providerRef": "MOCK-OCR-PROVIDER"
}
```

Sau khi gọi deletion workflow, xác minh các đường chính, derived, queue và bên nhận mock. Không dùng secret thật hoặc hồ sơ production làm canary.

### Test scenario mẫu

```text
GIVEN DOC-TEST-104 đã hết retention và không hold
 AND tenant A là scope được xác minh
WHEN deletion workflow chạy
THEN primary document không còn được phục vụ
 AND OCR/cache/index/RAG theo source ref được xử lý
 AND mọi target có state được ghi bằng chứng

GIVEN tenant B có tài sản với document ID tương tự
WHEN tenant A request xóa
THEN tài sản tenant B không thay đổi
 AND không có thông tin existence của B bị lộ

GIVEN consumer nhận update revision=5 sau tombstone revision=6
WHEN event được replay
THEN consumer không tái tạo record revision=5
 AND monitoring ghi stale recreation attempt

GIVEN processor chưa ACK và backup chưa hết vòng đời
WHEN status API được đọc
THEN response là DOWNSTREAM_RECONCILING
 AND không nói ALL_COPIES_DELETED

GIVEN backup snapshot cũ chứa tài sản từng xóa
WHEN restore workflow chạy
THEN hệ thống phục hồi ở vùng cách ly
 AND áp lại deletion/ACL/retention trước serving
```

### Giới hạn của “không thấy canary”

Test chỉ chứng minh những đường và mô hình đã được kiểm. Nó không chứng minh mọi bản tại vendor hoặc mọi bytes vật lý đã biến mất. Phải kết hợp **policy, inventory, coverage, bằng chứng từ các hệ liên quan và trạng thái pending trung thực**.

## 35. Xử lý khi xóa nhầm hoặc không xóa đúng hạn

Hai nhóm sự cố có tính chất khác nhau:

**Xóa nhầm:** dữ liệu còn cần theo purpose/nghĩa vụ bị mất, có thể ảnh hưởng giao dịch, tính toàn vẹn, chứng cứ và người dùng.

**Không xóa đúng hạn:** dữ liệu nhạy cảm tiếp tục tồn tại, có thể bị dùng/chia sẻ ngoài purpose, tăng rủi ro và cần đối soát.

### Workflow sự cố

1. Xác định asset, nguồn, tenant, revision, policy, requester, target và mốc thời gian.
2. Chặn tiếp tục thực thi sai, hủy job hoặc revoke quyền theo thẩm quyền.
3. Giữ **audit metadata/evidence hợp lệ**, tránh copy raw dữ liệu vào ticket rộng quyền.
4. Với xóa nhầm, đánh giá khả năng phục hồi và ảnh hưởng đến legal hold/integrity, chỉ restore qua quy trình phê duyệt.
5. Với xóa trễ, hạn chế quyền/egress và ưu tiên cleanup theo risk.
6. Kiểm tra downstream, backup, queue/replay và processor.
7. Đánh giá nghĩa vụ ứng phó/thông báo theo luật và dữ liệu cụ thể, phối hợp người có thẩm quyền.
8. Cập nhật policy/manifest/guardrails để tránh lặp.
9. Kiểm thử regression trên scenario và kênh liên quan.
10. Báo cáo kết quả đúng scope, nêu rõ điều đã xác minh và điều còn chờ.

**Không thể “undo” mọi hard delete hoặc cryptographic erasure.** Vì vậy kiểm scope/hold trước khi thực thi là thiết yếu. Mặt khác, nếu phục hồi từ backup sau khi đã xóa theo yêu cầu hợp lệ, phải **reapply những deletion decisions còn hiệu lực trước serving**.

## 36. Lộ trình triển khai trên hệ thống đang hoạt động

### Pha 1 — Inventory và chính sách

1. Liệt kê dữ liệu nguồn, derived assets, processor và bản sao.
2. Gắn classification, purpose, owner, retention và hold rules.
3. Định nghĩa granularity theo subject, tenant, asset, field và version.
4. Tách các use case delete, retain/restrict, anonymize/aggregate được duyệt.
5. Xác định căn cứ và hành vi khi policy/metadata không sẵn có.

### Pha 2 — Thiết kế cơ chế

6. Định nghĩa request/status API và quyền theo action/resource.
7. Xây deletion manifest bền vững có version, scope, target list.
8. Thiết kế event/outbox, idempotency, retry và tombstone.
9. Tích hợp primary DB/object store, cache/search/BI, AI/RAG, logs/exports.
10. Kết nối processor notification, contract và copy reconciliation.
11. Đặt backup/restore gate và lifecycle cho immutable snapshots.
12. Thiết kế audit an toàn, target verification và state/reporting.

### Pha 3 — Rollout và vận hành

13. Test trên synthetic data, các race và negative cases.
14. Chạy dry-run/inventory mode nếu được phê duyệt; không auto xóa data thật.
15. Triển khai theo asset/type và mức rủi ro, kiểm giám sát.
16. Xử lý bản copy lịch sử, staging/test/log/exports quá hạn.
17. Đo metrics về backlog, coverage và false completion.
18. Rà policy khi thêm table/field, vendor, index hoặc pipeline AI mới.
19. Kiểm tra restore định kỳ với việc áp lại deletion ledger.
20. Ghi nhận exception và review theo owner, không cho pending vô hạn.

### Đừng chỉ thêm cron DELETE

Một job lịch chạy `DELETE WHERE created_at < cutoff` có thể xóa dữ liệu đang có nghĩa vụ giữ, bỏ qua bản sao, xóa sai tenant, hoặc không xử lý race. Cron có thể là **một executor** trong thiết kế deletion, nhưng không thay policy decision, lineage, audit và verification.

## 37. Những lỗi thiết kế phổ biến

1. **Đổi `is_deleted=true` rồi tuyên bố xóa sạch.**
2. **Chỉ xóa primary DB**, bỏ qua OCR, search, cache, report.
3. **Chỉ xóa current object** trong bucket có versioning.
4. **DELETE row được xem là wipe byte vật lý**, bỏ qua MVCC/WAL.
5. **Không kiểm legal hold hoặc nghĩa vụ giữ**, xóa nhầm chứng cứ.
6. **Dùng hold quá rộng**, giữ mọi log/test/export vô hạn.
7. **Tin client-supplied tenant/subject ID**, gây cross-tenant deletion.
8. **Xóa theo email trùng hoặc có thể đổi**, sai subject.
9. **ON DELETE CASCADE không được review**, làm mất shared records.
10. **Xóa nguồn metadata trước khi ghi manifest**, mất lineage xử lý file.
11. **Không dùng source version**, xóa nhầm record đã cập nhật.
12. **Không xử lý stale event/CDC replay**, dữ liệu hồi sinh.
13. **Không có tombstone**, consumer reinsert bản cũ.
14. **Tombstone hết hạn quá sớm** so với replay/copy window.
15. **Ghi `COMPLETED` khi mới enqueue deletion event**.
16. **200/204 từ vendor được coi mọi backup đã xóa**.
17. **Kafka tombstone được xem là xóa tức thì mọi event và subscriber copy**.
18. **TTL được coi là tức thì**, không đo cleanup lag.
19. **Không xem DLQ/outbox như bản copy raw**.
20. **Quên shared drive và file export đã tải**.
21. **Xóa image nhưng không xóa OCR text**.
22. **Xóa chunk nhưng giữ embedding/index cache**, hoặc ngược lại.
23. **Coi embedding mặc định anonymous**, bỏ qua linkage/inference.
24. **Xóa training dataset rồi tuyên bố model đã unlearn**, không có bằng chứng.
25. **Xóa search index nhưng direct object link vẫn hoạt động**.
26. **Chỉ revoke URL mà không xem offline file**.
27. **Chỉ purge SIEM index mà không xem archive/backup/vendor**.
28. **Ghi raw giá trị đã xóa vào audit**, tạo bản sao mới.
29. **Không giới hạn quyền của deletion service account**.
30. **Không phân biệt yêu cầu xóa với quyền thực thi xóa**.
31. **Idempotency-key không ràng actor/tenant**, dẫn tới kết quả mâu thuẫn.
32. **Retry delete gây xóa sai bản mới** khi ID được tái sử dụng.
33. **Không verify downstream**, báo false completion.
34. **Backup restore mở serving ngay**, hồi sinh dữ liệu từng xóa.
35. **Cryptographic erasure dùng key quá rộng**, phá dữ liệu còn cần.
36. **Hủy key một nơi nhưng key backup còn**, chưa đạt mục tiêu.
37. **Không xử lý plaintext cache sau key erasure**.
38. **Không biết processor/subprocessor nào từng nhận dữ liệu**.
39. **Không có state partial/pending**, dashboard chỉ có success/fail.
40. **Không kiểm dữ liệu có nhiều chủ thể**, xóa mất phần của người khác.
41. **Không version retention policy/decision**, không thể tái hiện căn cứ.
42. **Không có đường xóa dữ liệu test/staging**, bản raw sống lâu hơn source.
43. **Không kiểm audit retention riêng**, audit chứa linkable IDs mãi mãi.
44. **Không xử lý object lock/immutable storage**, job lỗi lặng lẽ.
45. **Khi exception lại log raw request/response**, tăng rủi ro.
46. **Dùng delete như cách né nghĩa vụ audit**, tự xóa evidence phải giữ.
47. **Không xét tác động ngoại lệ pháp lý**, khẳng định một quyền xóa tuyệt đối.
48. **Không rà source classification thay đổi**, target thiếu bản copy mới.
49. **Chỉ kiểm một query tìm dữ liệu**, không kiểm đủ index/copy.
50. **Báo “all copies deleted” khi còn pending**, gây hiểu nhầm nghiêm trọng.

## 38. Bài thực hành tổng hợp: xóa dữ liệu ở nền tảng hỗ trợ và xác minh

Một hệ thống có các tài sản:

- **A — Customer profile:** email, điện thoại, tài khoản và địa chỉ.
- **B — Support case:** ticket, nội dung hỗ trợ, tenant, thời gian, status.
- **C — Identity document:** ảnh giấy tờ dùng cho xác minh.
- **D — OCR text:** dữ liệu trích xuất từ C.
- **E — Verification result:** trạng thái cuối dùng cho workflow khác.
- **F — Data warehouse/report:** bảng raw lịch sử và thống kê theo tuần.
- **G — Search/RAG:** document index, chunk, embedding, retrieval cache.
- **H — Queues/CDC:** event source, retry, DLQ, outbox.
- **I — Logs/backup/test:** APM, SQL trace, snapshot, QA dataset.
- **J — External processor:** OCR provider, notification vendor và subprocessor.
- **K — Exports/share links:** CSV/PDF, object links, email attachment.
- **L — Retention metadata:** policy, holds, deletion manifests và audit events.

### Tình huống

1. Một case xác minh đã hoàn tất và các bản C/D hết mục đích, không còn nghĩa vụ giữ.
2. Trạng thái E còn phục vụ một hoạt động khác được duyệt với retention riêng.
3. Bản ticket B của một tranh chấp khác đang thuộc hold.
4. A có nhiều order và ticket còn hoạt động.
5. F vẫn chứa một raw snapshot A+B+C+D.
6. G có chunk của D và embedding; một cache có source version cũ.
7. H có update revision=5 đến trễ sau tombstone revision=6.
8. K chứa file PDF đã tải bởi một đối tác, và signed URL cũ còn hoạt động.
9. Vendor OCR xác nhận đã nhận yêu cầu xóa nhưng chưa phản hồi backup/subprocessor.
10. Một backup production được restore trước khi áp deletion ledger.
11. Một developer đề xuất `DELETE FROM all_tables WHERE email = ?` vì muốn giải quyết nhanh.
12. Một người dùng chưa được xác thực yêu cầu xóa dữ liệu của “email này”.

### Nhiệm vụ

1. Lập **data inventory/retention matrix** cho A–L, phân biệt tài sản giữ, xóa, hạn chế, chờ review.
2. Xác định phạm vi **source, subject, tenant, case, asset, versions** để không xóa nhầm dữ liệu dùng chung.
3. Viết **deletion policy YAML** cho C/D, gồm trigger, hold, target, processor, backup và evidence.
4. Thiết kế **deletion state machine** với trạng thái pending, retry, verified và closed-with-scope.
5. Tạo **manifest** cho case này trước khi xóa source metadata.
6. Mô tả cách xóa trong primary DB và versioned object store, kiểm cache/search/RAG.
7. Giải thích cách xử lý event H revision cũ, tránh reinsert.
8. Xác định vì sao E có thể có retention riêng, B phải giữ trong hold, A không được xóa toàn bộ.
9. Đề xuất cách liên lạc và đối soát J/K, không tuyên bố mọi bản copy đã xóa ngay.
10. Thiết kế backup restore gate, audit và ít nhất ba test dương/sáu test âm.

### Hướng giải tham khảo

| Asset | Hướng xử lý | Lý do |
| --- | --- | --- |
| **A — Profile** | Đánh giá theo các purpose còn hiệu lực | Không xóa cả profile vì một tài liệu C hết hạn |
| **B — Ticket** | Giữ hạn chế phần thuộc hold | Hold có scope, không cấp quyền analytics chung |
| **C — Image** | Xóa các bản đủ điều kiện theo policy | Raw tài liệu đã hết purpose/nghĩa vụ |
| **D — OCR text** | Xóa/hạn chế tương ứng source và derivatives | Xóa C không tự xử lý D |
| **E — Status** | Giữ theo purpose/retention riêng nếu được phép | Trạng thái không đồng nghĩa ảnh gốc |
| **F — Warehouse/report** | Dọn raw snapshot; giữ aggregate có review khi phù hợp | Không giữ raw chỉ vì report cần COUNT |
| **G — Search/RAG** | Xóa/reindex chunks, embedding, cache theo lineage | Không coi vector anonymous |
| **H — Queue/CDC** | Tombstone/version gate và retention/replay control | Không hồi sinh revision cũ |
| **I — Logs/backup/test** | Kiểm raw log, test snapshots, backup expiry/restore | Có thể còn pending có kiểm soát |
| **J — Processor** | Deletion request + ACK/evidence/exception tracking | Đối tác chưa xác nhận mọi bản |
| **K — Export/share** | Revoke online, đối soát bản tải/recipient | Revoke không xóa offline file |
| **L — Metadata** | Giữ audit tối thiểu theo policy riêng | Không lưu raw field đã xóa |

**Ba test dương:** C/D đủ điều kiện bị xử lý đúng tenant và source version; E còn được phục vụ cho purpose hợp lệ; processor status được ghi pending chính xác cho đến khi có bằng chứng.

**Sáu test âm:** Xóa A theo email chưa xác minh; xóa B trong hold; soft-delete được coi erasure; object delete marker được coi mọi version đã mất; stale CDC update tạo lại C/D; search/RAG trả chunk đã xóa; export K còn link; audit lưu raw OCR; restore phục vụ dữ liệu trước reconciliation.

**Test restore:** không mở API/index/export từ snapshot chưa áp current deletion ledger. **Test multi-tenant:** cùng document ID ở tenant B không bị xóa khi xóa ở tenant A.

### Câu hỏi tự kiểm tra

1. `deleted_at != null` có chứng minh raw bytes đã mất không?
2. SQL `DELETE` ở primary có tự xóa WAL, backup và CSV export không?
3. Xóa ảnh gốc có tự xóa OCR text và embeddings không?
4. Một webhook ACK xóa có chứng minh subprocessor đã xóa backup không?
5. Một source đang thuộc hold có thể bị xóa bất chấp nghĩa vụ lưu không?
6. Khóa mã hóa bị hủy ở một nơi có đủ khi còn key backup/plaintext cache không?
7. Xóa source training data có tự chứng minh model đã quên hoàn toàn không?
8. Backup restore có thể làm dữ liệu từng xóa xuất hiện lại nếu không reconcile không?
9. Idempotency, source revision và tombstone có giúp hạn chế stale reinsert không?
10. Có nên lưu raw dữ liệu vừa xóa trong audit để chứng minh kết quả không?
11. Xóa mọi bảng theo email do client cung cấp có an toàn cho shared/multi-tenant data không?
12. Một trạng thái `CLOSED_WITH_SCOPE` có thể ghi rõ backup/processor chưa hoàn tất không?

**Đáp án:** Câu 1–7, 10 và 11 là **không**. Câu 8 và 9 là **có**. Câu 12: **có thể**, nhưng chỉ khi điều kiện đóng trong policy cho phép, phần chờ xử lý được ghi minh bạch và trách nhiệm tiếp tục theo dõi vẫn còn; không được trình bày như “đã xóa mọi bản sao”.

## Ghi nhớ

**Delete data là một workflow quản trị và kỹ thuật có phạm vi, căn cứ và bằng chứng**, không chỉ một câu lệnh `DELETE`. Hãy bắt đầu bằng **inventory, classification, processing purpose, retention, hold, owner, subject/tenant scope và data lineage**. Phân biệt **soft delete, hard delete tại nguồn, physical reclamation, cryptographic erasure, anonymization và revoke**; mỗi phương pháp có mức bảo đảm khác nhau. Trong hệ thống phân tán, cần **versioned deletion manifest, idempotency, outbox, tombstone, replay protection, target-level verification** và xử lý chính xác các bản ở **database, object storage, cache, search, queue, BI, log, OCR/AI/RAG, test, processor và backup**. Đặc biệt, **backup restore phải áp lại các quyết định xóa và quyền hiện hành trước khi phục vụ dữ liệu**. Kết quả phải được báo cáo trung thực theo phạm vi — **đã yêu cầu, đã chặn truy cập, primary verified, downstream pending, closed with scope** — và audit không được tạo thêm một bản raw mới. Mục tiêu là **loại dữ liệu không còn cần, giữ hạn chế đúng phần còn nghĩa vụ và chứng minh được hệ thống không tiếp tục sử dụng hoặc chia sẻ dữ liệu ngoài phạm vi đã duyệt**.
