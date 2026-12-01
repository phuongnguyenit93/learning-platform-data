# Archive rule — Thiết kế quy tắc lưu trữ dữ liệu theo vòng đời và chính sách retention

## 1. Archive rule là gì và vì sao cần thiết?

**Archive rule** là quy tắc xác định **khi nào dữ liệu rời vùng xử lý chủ động (active)** để chuyển sang vùng **lưu trữ ít truy cập hơn (archive)**, dữ liệu nào được chuyển, nơi lưu, quyền truy cập, mức bảo vệ, thời hạn, ngoại lệ và bước xử lý cuối vòng đời.

Trong chương **Retention liên kết**, archive rule không phải mẹo chuyển file cũ sang thư mục khác để giảm chi phí. Nó phải được liên kết với:

- **Mục đích xử lý (purpose):** có còn cần truy cập dữ liệu cho nghiệp vụ đang hoạt động không?
- **Phân loại (classification):** dữ liệu thuộc mức nhạy cảm nào, kể cả khi đã lạnh?
- **Nghĩa vụ và retention:** có căn cứ giữ tiếp, trong bao lâu, đến mốc nào?
- **Quyền truy cập:** ai được truy vấn trong active và ai được phục hồi/đọc archive?
- **Data minimization:** có cần giữ cả bản ghi và mọi trường, hay có thể tổng hợp, hạn chế hoặc xóa phần dư?
- **Data map và lineage:** dữ liệu còn bản sao ở DB, object storage, queue, index, BI, log, QA, backup hoặc vendor không?
- **Deletion và restore:** khi tới hạn, xóa/hạn chế thế nào và tránh dữ liệu đã xóa tái xuất sau khôi phục ra sao?

Ví dụ, đơn hàng đã giao xong có thể không cần nằm mãi trong bảng nghiệp vụ phục vụ API thường nhật. Tuy nhiên, một số thông tin giao dịch có thể phải giữ để đối soát hoặc giải quyết tranh chấp theo chính sách/ nghĩa vụ áp dụng. Quyết định đúng có thể là **tách dữ liệu cần giữ**, lưu vào kho archive hạn quyền trong một thời gian được xác định, đồng thời xóa các dữ liệu tạm không còn mục đích. Không nên “archive toàn bộ order entity” chỉ vì thao tác dễ.

**Archive không đồng nghĩa đã xóa**. Nếu archive vẫn có bản rõ của một hồ sơ, dữ liệu đó vẫn tồn tại, vẫn cần kiểm soát, và có thể vẫn phải được xét khi xử lý yêu cầu xóa/hạn chế hợp lệ.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt archive, active storage, backup, replica, log, snapshot, cold tier và deletion.
2. Xác định trigger archive theo trạng thái nghiệp vụ, thời điểm, purpose, retention và ngoại lệ.
3. Thiết kế archive rule có scope, owner, nhãn, quyền, destination, encryption, metadata và lịch thực thi.
4. Không đánh đồng “dữ liệu cũ” với “dữ liệu phải archive”; không gắn retention duration tùy tiện chỉ theo nhãn.
5. Triển khai luồng archive an toàn, có idempotency, đối soát integrity, hỗ trợ retry/partial failure.
6. Thiết kế quyền xem, tìm kiếm, phục hồi và chia sẻ archive theo least privilege.
7. Phối hợp archive với legal hold, yêu cầu xóa/hạn chế, data minimization và backup restore.
8. Xây dựng YAML rule, SQL/pseudocode, bài kiểm thử, chỉ số vận hành và tình huống thực tế.

## 2. Phân biệt Archive, Backup, Replica, Delete và Retain

Các khái niệm đều liên quan đến vòng đời nhưng **không được dùng thay nhau**.

| Hoạt động | Mục tiêu chính | Dữ liệu có còn tồn tại? | Điều cần nhớ |
|---|---|---|---|
| **Active storage** | Phục vụ tác vụ thường xuyên | Có | Kiểm soát quyền theo actor, row, field, purpose |
| **Archive** | Giữ dữ liệu ít truy cập vì lý do có căn cứ | Có | Kho ít truy cập vẫn phải có classification, access, retention |
| **Backup** | Khôi phục khi lỗi, ransomware, sự cố | Có, thường theo phiên bản/điểm thời gian | Không nhất thiết thuận tiện tra cứu từng record |
| **Replica** | Availability, failover hoặc đọc phân tải | Có, thường đồng bộ | Không phải bản lịch sử độc lập để khôi phục mọi lỗi |
| **Snapshot** | Lưu trạng thái tại một thời điểm | Có | Có thể chứa dữ liệu đã bị xóa sau thời điểm chụp |
| **Cold storage** | Lớp lưu ít truy cập, tối ưu chi phí | Có | Là đặc tính storage, không tự là chính sách archive hợp lệ |
| **Retention** | Quy định thời gian/phạm vi dữ liệu được giữ theo căn cứ | Có thể active, archive hoặc backup | Không chỉ là cấu hình TTL |
| **Delete/dispose** | Chấm dứt lưu giữ/xử lý theo cách phù hợp | Tùy trạng thái xác minh từng nơi | Xóa primary chưa chứng minh xóa mọi bản sao |
| **Restrict processing** | Hạn quyền hoặc hạn cách dùng khi chưa thể xóa | Có | Không được mô tả như đã xóa |

Một file CSV cũ được chuyển từ bucket A sang bucket B vẫn là dữ liệu hiện hữu. Nếu bản A không được xử lý đúng, tổ chức còn **hai bản sao**, có thể làm tăng rủi ro thay vì giảm.

### 2.1. Archive không mặc định an toàn hơn active

Kho archive có thể ít truy cập hơn nhưng cũng có thể:

- Ít được vá lỗi hoặc giám sát.
- Dùng service account chia sẻ cho nhiều đội.
- Giữ khóa mã hóa và tài khoản truy cập quá lâu.
- Chứa dữ liệu lịch sử dưới nhãn hoặc ACL đã lỗi thời.
- Không có công cụ xóa từng chủ thể hoặc không thể tìm đủ bản ghi.
- Được restore vào môi trường QA có quyền rộng.

Vì thế, **giảm tần suất truy cập** không đồng nghĩa **giảm nghĩa vụ bảo vệ**.

## 3. Mục tiêu của archive rule trong hệ thống phân loại và tối thiểu hóa

Archive rule cần giải quyết đồng thời bốn nhóm mục tiêu:

1. **Business continuity và nghĩa vụ hợp lệ:** giữ những dữ liệu cần cho tra cứu, báo cáo, đối soát, điều tra hoặc các nghĩa vụ áp dụng.
2. **Giảm sử dụng active:** hạn chế dữ liệu ít cần trong các API, search, cache và dashboard hoạt động hằng ngày.
3. **Giảm bề mặt truy cập và xử lý:** thu hẹp role được đọc dữ liệu lịch sử, không mặc định cho đội vận hành thấy tất cả.
4. **Kết thúc vòng đời có kiểm soát:** không giữ archive vô thời hạn, có lịch xóa/hạn chế và bằng chứng xác minh.

Ví dụ một hệ thống thương mại có:

~~~text
orders(order_id, tenant_id, customer_id, status,
       order_total, completed_at, delivery_address,
       payment_reference, internal_note)

support_tickets(ticket_id, tenant_id, customer_id,
                status, closed_at, description, attachment_ref)

analytics.order_daily_summary(report_date, tenant_group,
                              orders_count, revenue_total)
~~~

Các đối tượng trên có **mục đích, mức nhạy cảm và thời hạn lưu giữ có thể khác nhau**:

- Một mã giao dịch/giá trị thanh toán có thể cần cho đối soát.
- Địa chỉ giao nhận và ghi chú nội bộ có thể không cần giữ cùng thời gian.
- Attachment hỗ trợ có thể chứa dữ liệu tự do nhạy cảm cao hơn metadata ticket.
- Báo cáo tổng hợp có thể có nghĩa vụ và rủi ro riêng, không tự kế thừa chính sách của từng đơn.
- Một yêu cầu xóa/hạn chế có thể cần được áp ở nhiều hệ thống và alias khác nhau.

**Không thể tạo một rule kiểu “sau 90 ngày archive mọi dữ liệu Confidential” rồi coi đó là đúng**. Mức nhãn ảnh hưởng biện pháp bảo vệ; **thời hạn lưu** phải dựa trên mục đích, nghĩa vụ, sự kiện nghiệp vụ và điều kiện áp dụng.

## 4. Xác định trigger archive: event, age, state và purpose

Một trigger hợp lệ thường kết hợp **trạng thái nghiệp vụ** với **đủ thời gian giữ trong active**, thay vì chỉ tính tuổi bản ghi từ ngày tạo.

| Trigger | Ví dụ | Rủi ro nếu dùng đơn lẻ |
|---|---|---|
| **Creation age** | Bản ghi tạo đã lâu | Một hồ sơ đang xử lý kéo dài có thể bị archive nhầm |
| **Business completed** | Đơn giao xong, ticket đóng | Có thể vẫn cần active cho thời gian hậu xử lý |
| **Last access** | Không truy vấn trong một khoảng thời gian | Dữ liệu đang cần theo nghĩa vụ nhưng ít được truy vấn |
| **Contract expired** | Hợp đồng đã hết hiệu lực | Có thể còn đối soát, tranh chấp hoặc retention hợp lệ |
| **Purpose completed** | Mục đích ban đầu kết thúc | Cần quyết định xóa hay giữ theo căn cứ khác, không tự archive |
| **Operational handoff** | Đã hoàn tất nghiệp vụ và chuyển sang chế độ lưu trữ | Phải xác minh thông tin đã chuyển đúng và quyền hạn |
| **Retention milestone** | Mốc chuyển từ active sang archive theo policy | Cần đối chiếu ngoại lệ và thay đổi nghĩa vụ |
| **Legal/incident hold** | Có yêu cầu giữ chứng cứ | Có thể cần hạn xử lý, không tùy tiện archive rồi mất truy xuất |

### 4.1. Tách “archive eligible” và “retention eligible”

**Archive eligible** nghĩa dữ liệu không còn phải nằm trong vùng active để phục vụ tác vụ thường xuyên. **Retention eligible** nghĩa có căn cứ giữ dữ liệu tiếp. Hai điều kiện không thay thế nhau.

Ví dụ:

~~~text
completed_order = true
active_operational_need = false
valid_retention_basis = false

=> Không tự archive như một cách giữ thêm;
   cần chuyển sang quyết định xóa/hạn chế theo chính sách.
~~~

Ngược lại:

~~~text
completed_order = true
active_operational_need = false
valid_retention_basis = true

=> Có thể cân nhắc archive với tập trường tối thiểu,
   quyền, hạn lưu và chứng cứ.
~~~

Nếu dữ liệu chưa đủ metadata để xác minh căn cứ hoặc đang có tranh chấp, đưa vào **review/quarantine có bảo vệ** thay vì tự hạ nhãn hoặc tự xóa.

### 4.2. Mốc thời gian phải có semantics

- `created_at`: thời điểm tạo đối tượng.
- `completed_at`: hoàn tất nghiệp vụ.
- `closed_at`: ticket được đóng.
- `last_updated_at`: thời điểm sửa bất kỳ trường nào, có thể không phản ánh mục đích.
- `archived_at`: thời điểm archive hoàn thành/được xác minh.
- `retention_start_at`: mốc tính thời hạn theo chính sách.
- `retain_until`: thời điểm dự kiến phải xử lý tiếp, **không có nghĩa phải xóa ngay nếu có hold hợp lệ**.

Cần lưu rõ timezone/UTC, quy ước ngày, sự kiện đến trễ và việc chỉnh sửa mốc thời gian. Đừng đặt toàn bộ dữ liệu `created_at + N days` mà không có quy định mốc bắt đầu của từng loại dữ liệu.

## 5. Chính sách retention liên kết với classification, purpose và asset

Trong thực tế, archive rule thường là một **bộ quyết định**, không phải một câu điều kiện thời gian.

| Thành phần | Vai trò | Ví dụ câu hỏi |
|---|---|---|
| **Asset/data category** | Xác định loại dữ liệu, không chỉ tên bảng | Giao dịch, liên hệ, attachment, log hay chứng cứ? |
| **Classification** | Xác định mức bảo vệ | Có PII, bí mật kinh doanh, secret, thông tin người dùng? |
| **Purpose** | Xác định nhu cầu xử lý còn tồn tại | Đối soát, chăm sóc khách hàng, điều tra, báo cáo? |
| **Business state** | Xác định thời điểm có thể ngừng active | Ticket đã đóng và không còn tác vụ tiếp theo? |
| **Retention rule** | Căn cứ giữ, mốc bắt đầu, deadline | Policy nào được duyệt, có ngoại lệ? |
| **Legal/incident hold** | Tạm giữ theo phạm vi có thẩm quyền | Bản ghi nào, vì sao, ai cấp/hủy hold? |
| **Recipient/environment** | Ràng buộc nơi lưu và người nhận | Kho archive cùng region và nhóm quyền phù hợp? |
| **Lineage/copies** | Phạm vi cần kiểm soát | Cache, search, BI, vendor, QA và backup còn gì? |
| **Disposition action** | Quyết định cuối vòng đời | Delete, restrict, retain with review hay archive tiếp? |

### 5.1. Một mức nhãn có thể đi với nhiều thời hạn

Hai dữ liệu cùng Confidential có thể có retention khác nhau:

- Hợp đồng thương mại đã ký.
- Log truy cập hệ thống.
- Kết quả analytics tổng hợp.
- Attachment tạm của một ticket đã đóng.

Do đó không dùng nhãn như **khóa duy nhất** của thời hạn lưu. Hệ thống có thể dùng nhãn để quyết định encryption, ACL, audit, masking và reviewer, nhưng retention phải tham chiếu policy cụ thể theo mục đích và nghĩa vụ.

### 5.2. Một bản ghi có nhiều mục đích

Nếu một order record ban đầu dùng cho giao hàng và một phần dữ liệu còn cần cho đối soát, không nhất thiết phải giữ **toàn bộ record nguyên vẹn** đến hết thời hạn dài nhất.

Có thể thiết kế:

- Bảng/ảnh chụp đối soát chứa trường cần cho purpose hợp lệ.
- Xóa/hạn chế trường giao hàng, ghi chú không còn căn cứ giữ.
- Giữ original evidence có phạm vi khi nghĩa vụ cụ thể yêu cầu.
- Tách quyền đọc dữ liệu archived cho mỗi mục đích.
- Gắn metadata cho nguồn và từng output phái sinh.

**Tránh nguyên tắc sai “còn một mục đích là được giữ tất cả các trường”.**

## 6. Cấu trúc một archive rule có thể quản trị

Một rule được triển khai tốt nên có đầy đủ:

1. **Rule ID, version và owner**: trách nhiệm, phê duyệt và lịch sử thay đổi.
2. **Source/asset scope**: bảng, bucket, tenant, loại record và filter.
3. **Business trigger**: state, event và thời gian bắt đầu tính.
4. **Prerequisites**: job đã hoàn tất, dữ liệu không còn active, metadata đủ.
5. **Retention basis**: policy reference, deadline, ngoại lệ có thẩm quyền.
6. **Classification/field plan**: trường nào giữ, biến đổi, che, xóa hoặc loại khỏi archive.
7. **Destination**: kho/region/tier phù hợp với mục đích, ranh giới tin cậy.
8. **Access model**: ai được tìm, đọc, restore, export, delete; break-glass nếu cần.
9. **Security**: encryption, key management, integrity, logging, isolation.
10. **Archive execution**: idempotency, manifest, checksums, concurrency và xử lý lỗi.
11. **Source disposition**: khi nào bỏ active copy, khi nào giữ tombstone/reference.
12. **Downstream handling**: cache, index, BI, queue, vendor, log và backup.
13. **Disposition endpoint**: đến hạn thì xóa/hạn chế/giữ theo hold, không mặc định gia hạn.
14. **Monitoring và test**: tình huống thực thi đúng, sai, trễ, retry, restore, hold.
15. **Change review**: khi có purpose, classification, schema, recipient hoặc nghĩa vụ mới.

### 6.1. Quy tắc mô tả logic

~~~text
archive_candidate(record) =
    within_scope(record)
    AND business_activity_completed(record)
    AND no_current_operational_need(record)
    AND approved_retention_requirement_exists(record)
    AND current_policy_version_resolved(record)
    AND archive_destination_approved(record)

archive_decision(record) =
    ARCHIVE if archive_candidate(record)
    REVIEW if metadata_missing_or_conflicting(record)
    KEEP_ACTIVE if continuing_approved_operational_need(record)
    DISPOSITION_REVIEW if no_valid_retention_basis(record)
~~~

Đây là **mô hình khái niệm**, không phải logic tự xử lý mọi yêu cầu pháp lý. Một số ngoại lệ hold có thể ngăn việc xóa, đồng thời cho phép hoặc cấm việc di chuyển vật lý tùy yêu cầu giữ chứng cứ. Phải quản lý hold **trước hành động không thể đảo ngược**.

## 7. Ví dụ archive policy YAML minh họa

Đoạn sau là **DSL tự thiết kế cho học tập**, không phải cấu hình chạy trực tiếp trong PostgreSQL, S3, Azure Blob hay bất kỳ sản phẩm nào.

~~~yaml
policy_set:
  id: commerce-data-lifecycle
  version: 2026-11-30-v1
  owner: data-governance
  behavior_when_metadata_missing: hold_for_review
  default_for_unclassified_data: restrict_access_and_review

rules:
  - id: ARC-ORDERS-001
    title: Archive completed order evidence with minimum fields
    source_asset: commerce.orders
    scope:
      business_state_in: [COMPLETED, CLOSED]
      active_operations_finished: true
      tenant_scope: trusted_source_context
    trigger:
      reference_event: operations_completed
      active_window_ref: policies/active-order-window
      event_time_source: business_workflow
    retention:
      basis_ref: policies/order-recordkeeping
      retain_until_from: retention_service
      exception_registry: governance/holds
      expiry_action: disposition_review
    archive_projection:
      allowed_fields:
        - order_ref
        - tenant_ref
        - financial_evidence_ref
        - completed_at
        - recordkeeping_category
      prohibited_without_separate_basis:
        - raw_support_chat
        - deprecated_delivery_debug_payload
        - payment_secret
        - unrelated_customer_profile
    classification:
      resolve_output_label: required
      preserve_source_provenance: true
    destination:
      asset_ref: archive.orders-recordkeeping
      storage_tier: approved_cold_tier
      location_ref: approved_archive_region
      encryption_at_rest: required
      encryption_in_transit: required
    access:
      default: deny
      approved_roles: [records_custodian, authorized_case_reviewer]
      purpose_scoped_access: required
      export_requires_review: true
      audited_restore: true
    execution:
      idempotency_key_fields: [rule_id, source_asset, order_ref, policy_version]
      manifest_required: true
      integrity_verification: required
      source_cleanup_only_after_verified_archive: true
      partial_failure_state: retry_or_manual_review
    lifecycle:
      deletion_verification: required
      restore_gate: reapply_current_policy_and_deletion_decisions
      downstream_copy_register: required

  - id: ARC-TICKET-002
    title: Review closed support ticket before archive
    source_asset: support.tickets
    trigger:
      business_state: CLOSED
      active_window_ref: policies/support-active-window
    prerequisites:
      outstanding_customer_request: false
      unresolved_incident_or_hold: false
      attachment_classification_review: required
    decision:
      if_retention_basis_exists: archive_minimum_approved_evidence
      if_no_retention_basis: disposition_workflow
      if_metadata_uncertain: hold_for_review
    destination:
      asset_ref: archive.support-evidence
      access_model: case_scoped
    lifecycle:
      retention_ref: policies/support-evidence
      raw_attachment_review: required
      deletion_reconciliation: required
~~~

### 7.1. Giải thích ba điểm dễ hiểu sai

- `active_window_ref` là **tham chiếu đến chính sách**, không phải mốc thời gian tự sáng tạo. Chỉ triển khai khi owner quy định cửa sổ active dựa trên mục đích.
- `expiry_action: disposition_review` yêu cầu **ra quyết định** khi tới hạn; không chứng minh mọi dữ liệu tự xóa đúng hạn. Nếu chính sách cho phép xóa tự động, rule phải có điều kiện, kiểm soát hold, thực thi và xác minh tương ứng.
- `archive_projection.allowed_fields` không tự hợp thức hóa việc giữ các trường đó. Trường phải được phê duyệt theo loại record và purpose; nếu retention yêu cầu giữ bản chứng cứ nguyên vẹn, cần design riêng hạn quyền chứ không âm thầm bỏ trường làm sai bằng chứng.

### 7.2. Rule version là một phần của chứng cứ

Khi archive một record, nên ghi **policy version và rule ID đã dùng**, cùng kết quả kiểm tra. Nếu sau này policy thay đổi, phải phân biệt:

- Quyết định archive tại thời điểm thực hiện.
- Chính sách đang có hiệu lực hôm nay.
- Điều kiện áp cho bản archive hiện hữu.
- Nghĩa vụ/ngoại lệ phải đánh giá lại.

Không ghi đè lịch sử để tạo cảm giác mọi bản archive trước đây đều thực hiện theo rule mới.

## 8. Kiến trúc archive: dữ liệu, metadata và ranh giới tin cậy

Một luồng archive an toàn có thể như sau:

~~~mermaid
flowchart TD
  A["Business lifecycle event / scheduled sweep"] --> B["Eligibility evaluator<br/>state, purpose, retention"]
  P["Trusted policy registry<br/>version + deadlines + holds"] --> B
  L["Classification registry + lineage"] --> B
  B --> C{"Decision"}
  C -->|"KEEP_ACTIVE"| D["Remain active under existing policy"]
  C -->|"REVIEW"| E["Quarantine / manual review<br/>without expanding access"]
  C -->|"ARCHIVE"| F["Projection or evidence package<br/>minimum approved data"]
  F --> G["Write archive staging<br/>idempotent + protected"]
  G --> H["Verify integrity, count,<br/>manifest and access"]
  H --> I{"Verification"}
  I -->|"Failed"| J["Retry / incident queue<br/>no premature source deletion"]
  I -->|"Passed"| K["Commit archive state<br/>registry + lineage"]
  K --> M["Source disposition<br/>cache/index/downstream reconciliation"]
  M --> N["Retention and hold monitoring"]
  N --> O{"Due for final disposition?"}
  O -->|"No"| N
  O -->|"Yes"| Q["Review holds / duties<br/>delete or restrict"]
  Q --> R["Verify all relevant destinations<br/>audit result"]
~~~

**Hàng rào quan trọng:** không xóa nguồn trước khi bản archive bắt buộc đã được ghi và **xác minh**, trừ khi chính sách thực tế chỉ định hành động xóa độc lập và không có lý do lưu. Đồng thời tránh viết hai bản archive trong mỗi lần job retry.

### 8.1. Metadata và manifest

Một bản archive cần metadata để truy vết và thực hiện lifecycle:

~~~yaml
archive_manifest:
  archive_id: ARC-2026-0042
  source_asset_ref: commerce.orders
  source_record_refs:
    - opaque-order-42
  source_label: confidential
  effective_output_label: confidential
  purpose_ref: order_recordkeeping
  rule_id: ARC-ORDERS-001
  policy_version: 2026-11-30-v1
  classification_version: classification-v4
  destination_ref: archive.orders-recordkeeping
  archive_state: verified
  archived_at: 2026-11-30T08:15:00Z
  integrity:
    algorithm: SHA-256
    digest_ref: protected-integrity-record-014
  retention:
    basis_ref: policies/order-recordkeeping
    retain_until_ref: retention-service/opaque-deadline-42
    hold_status: checked
  lifecycle:
    source_disposition: pending_verification
    downstream_reconciliation: pending
    deletion_status: not_yet_due
  ownership:
    data_owner: commerce-data-owner
    archive_custodian: records-operations
~~~

Các giá trị trên là giả lập. `digest_ref` là tham chiếu đến hồ sơ integrity được bảo vệ; **hash không tự chứng minh record đúng về nghiệp vụ** và cũng không nên dùng làm công bố fingerprint công khai cho dữ liệu dễ đoán.

### 8.2. Metadata vẫn là dữ liệu cần bảo vệ

`opaque-order-42`, mốc lưu giữ hoặc tên hợp đồng có thể gián tiếp liên kết khách hàng. Manifest, index và audit cần được phân loại, phân quyền, retention và kiểm tra export. **Không đưa toàn bộ bản ghi/archive payload vào log** chỉ để “có bằng chứng”.

### 8.3. Vùng lưu trữ archive khác active

Có thể sử dụng bucket riêng, database lịch sử, tài liệu quản trị bản ghi hoặc dịch vụ lưu trữ lâu dài, nhưng phải xét:

- Quyền truy cập, IAM và service identities tách biệt.
- Vị trí/region và ranh giới nhà cung cấp.
- Quản lý khóa, backup của khóa và xoay/thu hồi.
- Khả năng tìm kiếm theo alias, tenant, subject khi có yêu cầu hợp lệ.
- Khả năng ghi immutable hay update/delete theo nghĩa vụ thực tế.
- Thời gian truy hồi, SLA, chi phí và khả năng khôi phục.
- Audit truy cập, export và restore.
- Các bản phụ do provider hoặc dịch vụ archive tạo ra.

## 9. Minimization trước khi archive: không sao chép toàn bộ cho tiện

Một lỗi thường gặp là chuyển cả bảng nguồn sang cold storage không lọc, dù chỉ cần một phần để đối soát.

### 9.1. Data necessity theo mục đích lưu

Giả sử hồ sơ đơn hàng chứa:

~~~text
order_id, tenant_id, customer_id,
buyer_name, email, phone, delivery_address,
order_total, payment_reference,
created_at, completed_at, support_note,
delivery_debug_trace
~~~

Một archive cho mục đích đối soát tài chính **có thể** chỉ cần:

- Mã tham chiếu giao dịch và tenant theo policy.
- Giá trị, loại tiền, mốc hoàn tất và thông tin trạng thái cần thiết.
- Tham chiếu chứng cứ hoặc hồ sơ đối soát theo nghĩa vụ.
- Policy/manifest metadata bảo đảm truy xuất có quyền.

Không mặc định cần giữ:

- Toàn bộ raw request/response.
- Debug trace giao hàng.
- Số điện thoại và địa chỉ chi tiết nếu không phục vụ mục đích lưu giữ.
- Khóa bí mật, token thanh toán hoặc thông tin xác thực.
- Chat hỗ trợ không liên quan.

Tuy nhiên nếu một nghĩa vụ cụ thể đòi **tính toàn vẹn của chứng từ gốc**, việc sửa/cắt chứng cứ có thể không phù hợp. Khi đó phải **lưu đúng artifact bắt buộc với quyền nghiêm**, không tự “tối thiểu hóa” bằng cách làm sai nội dung chứng cứ.

### 9.2. Archive projection và dữ liệu phái sinh

Một output đã giảm trường vẫn cần đánh giá:

- Khả năng join qua `order_ref` hoặc `customer_ref`.
- Mức nhạy cảm của các trường còn lại.
- Bên nhận được phép và mục đích cụ thể.
- Khả năng tìm và xóa bản ghi thuộc chủ thể.
- Trường nào cần cho integrity hoặc quan hệ khóa ngoại.
- Thời hạn của derived dataset có độc lập nguồn không.

**Masking, pseudonymization, compression và encryption không tự làm bản archive vô danh hoặc không còn cần retention.**

### 9.3. Giữ reference thay vì raw payload khi có thể

Nếu một hồ sơ đối soát chỉ cần chứng cứ đã được lưu trong kho có quyền, archive có thể lưu **reference + metadata tối thiểu** thay vì copy thêm toàn bộ chứng cứ. Cần kiểm tra source còn tồn tại đúng thời hạn, có khả năng truy xuất lúc cần và reference không trở thành quyền truy cập không kiểm soát.

## 10. Mô hình trạng thái và chuyển trạng thái archive

Thiết kế state machine giúp tránh nhầm “đã bắt đầu archive” với “đã archive xong”.

~~~text
ACTIVE
  -> ARCHIVE_ELIGIBLE
  -> ARCHIVE_QUEUED
  -> ARCHIVE_IN_PROGRESS
  -> ARCHIVE_WRITTEN
  -> ARCHIVE_VERIFIED
  -> ACTIVE_DISPOSITION_PENDING
  -> ARCHIVED
  -> RETENTION_DUE
  -> DISPOSITION_IN_PROGRESS
  -> DISPOSED_VERIFIED

Các nhánh khác:
  -> REVIEW_REQUIRED
  -> ARCHIVE_FAILED_RETRYABLE
  -> ARCHIVE_FAILED_MANUAL
  -> HOLD_OR_RESTRICTION_ACTIVE
  -> RESTORE_PENDING_APPROVAL
~~~

### 10.1. Trạng thái phải trung thực

| Trạng thái | Có thể kết luận | Không được kết luận |
|---|---|---|
| `ARCHIVE_QUEUED` | Đã có yêu cầu xử lý | Archive đã tồn tại an toàn |
| `ARCHIVE_WRITTEN` | Có object/bản ghi được ghi | Integrity, quyền và lifecycle đều đúng |
| `ARCHIVE_VERIFIED` | Đã kiểm tra các điều kiện xác minh được quy định | Active copy đã được xóa |
| `ARCHIVED` | Quy trình chuyển sang archive đã đạt điều kiện định nghĩa | Mọi bản sao khác đã bị xóa |
| `RETENTION_DUE` | Đến mốc cần xử lý tiếp | Được phép bỏ qua hold/ngoại lệ |
| `DISPOSED_VERIFIED` | Các đích thuộc phạm vi đã được xác minh theo policy | Không còn một bản chưa biết ở bất kỳ hệ thống nào |
| `HOLD_OR_RESTRICTION_ACTIVE` | Có yêu cầu hạn xử lý/giữ theo thẩm quyền | Cho phép mở rộng quyền đọc dữ liệu |

### 10.2. Idempotency và concurrency

Archive job có thể chạy lại do timeout hoặc mất kết nối. Cần idempotent key theo rule, version, asset và business identity; không dùng `NOW()` làm key mỗi lần chạy.

Nếu một ticket đang được mở lại trong lúc archive job xử lý, phải kiểm tra **record version/business state** trước khi commit. Một snapshot cũ không được xóa active data đã trở lại trạng thái cần sử dụng.

Có thể dùng optimistic locking hoặc transaction/outbox tùy hệ thống:

~~~text
archive_operation_key =
    (rule_id, source_asset_ref, source_record_ref,
     qualifying_state_version, archive_policy_version)
~~~

Không phải mọi thay đổi version đều cần tạo bản archive mới; hãy quy định cách lưu **revision** và tránh tạo nhiều phiên bản không cần.

## 11. Ví dụ SQL tìm ứng viên Archive

Giả sử hệ thống có bảng `support_tickets`:

~~~sql
CREATE TABLE support_tickets (
    id UUID PRIMARY KEY,
    tenant_id UUID NOT NULL,
    status TEXT NOT NULL,
    closed_at TIMESTAMPTZ,
    last_business_change_at TIMESTAMPTZ NOT NULL,
    record_version BIGINT NOT NULL DEFAULT 1,
    archive_state TEXT NOT NULL DEFAULT 'ACTIVE',
    retention_policy_ref TEXT,
    archive_hold BOOLEAN NOT NULL DEFAULT FALSE
);
~~~

Tìm **ứng viên** ticket đã đóng trong thời hạn active được duyệt, với những tham số được hệ thống retention cung cấp:

~~~sql
SELECT
    id, tenant_id, record_version,
    closed_at, retention_policy_ref
FROM support_tickets
WHERE status = 'CLOSED'
  AND archive_state = 'ACTIVE'
  AND closed_at IS NOT NULL
  AND closed_at < :approved_active_cutoff
  AND retention_policy_ref IS NOT NULL
  AND archive_hold = FALSE
ORDER BY closed_at, id
LIMIT :batch_size;
~~~

**Đây chỉ là truy vấn chọn ứng viên, không phải toàn bộ quyết định archive.** Điều kiện `archive_hold = FALSE` trên row không đủ thay thế hệ thống hold/exception có thẩm quyền; có thể có hold đang được đăng ký ở kho riêng, hold theo vụ việc, hoặc thay đổi mới sau khi query. Trước khi tác động không thể đảo ngược, phải **kiểm tra lại điều kiện và quyền**.

### 11.1. Tại sao không dùng `created_at < cutoff`?

Một ticket cũ có thể đang mở lại, còn điều tra hoặc có yêu cầu hỗ trợ chưa hoàn tất. `closed_at` thường phản ánh trạng thái nghiệp vụ tốt hơn, nhưng vẫn phải xét ticket reopen, grace period, review status và điều kiện retention chính xác.

### 11.2. Batch nhỏ và keyset pagination

Duyệt dữ liệu lớn bằng `OFFSET` có thể tốn chi phí và có rủi ro bỏ sót/chạy lặp khi dữ liệu đổi trong lúc quét. Có thể dùng **keyset pagination** theo mốc ổn định, chia partition theo tenant/asset và audit progress.

Chọn batch size theo hiệu năng, hạn chế lock và khả năng phục hồi; không giả định một con số cố định thích hợp cho mọi bảng.

### 11.3. Không thực hiện DELETE ngay theo truy vấn ứng viên

Không viết:

~~~sql
-- KHÔNG THỰC HIỆN như một "archive policy"
DELETE FROM support_tickets
WHERE closed_at < :approved_active_cutoff;
~~~

Câu lệnh này không chứng minh bản archive đã ghi, retention hợp lệ, hold đã rà, relationship được xử lý và các đích khác đã được xác minh. Nếu cần xóa active copy, đó là **bước riêng sau archive verification**, hoặc một disposition workflow khác nếu không cần giữ.

## 12. Pseudocode archive worker có thể retry an toàn

Một implementation ở tầng ứng dụng có thể chia hai giai đoạn: **prepare/write/verify** và **commit source disposition**.

~~~text
function archiveCandidate(candidateRef, actorContext):
    requireServiceIdentity(actorContext, "archive-worker")

    current = loadSourceWithVersion(candidateRef)
    policy = resolveEffectiveRetentionPolicy(current)
    label = resolveEffectiveClassification(current)
    hold = resolveCurrentHoldsAndExceptions(current)

    decision = evaluateArchiveEligibility(
        businessState=current.state,
        purpose=current.purpose,
        currentVersion=current.version,
        retention=policy,
        label=label,
        hold=hold
    )

    if decision == KEEP_ACTIVE:
        return recordDecisionMetadata("keep_active")

    if decision == REVIEW_REQUIRED:
        return enqueueRestrictedReview(candidateRef)

    if decision != ARCHIVE:
        return routeToDispositionReview(candidateRef)

    opKey = deriveStableArchiveOperationKey(
        current.assetRef, current.id, current.version,
        policy.ruleId, policy.version
    )

    plan = buildMinimumApprovedArchiveProjection(
        current, policy, label
    )

    writeResult = writeArchiveIdempotently(
        key=opKey,
        destination=policy.archiveDestination,
        encryptedContent=plan.content,
        protectedManifest=plan.manifest
    )

    if not verifyArchiveWrite(writeResult, plan):
        markRetryableFailureWithoutDeletingSource(opKey)
        return

    transaction:
        latest = reloadSourceForUpdate(candidateRef)
        require(latest.version == current.version)
        requireStillEligible(latest, resolveCurrentHoldsAndExceptions(latest))
        markArchiveVerified(latest, writeResult.manifestRef)
        recordOutboxForSourceDispositionAndReconciliation(latest)

    return "ARCHIVE_VERIFIED_PENDING_SOURCE_DISPOSITION"
~~~

### 12.1. Các lưu ý thực thi

- Không giao trực tiếp dữ liệu nguồn cho client để client tự quyết định nhãn/retention.
- `writeArchiveIdempotently` cần chống ghi đôi khi retry hoặc network timeout.
- `verifyArchiveWrite` phải kiểm tra **nội dung, số bản ghi, integrity, access config, destination và manifest** trong phạm vi có thể.
- Checksum xác nhận tính nhất quán bytes theo phép tính, không chứng minh bản ghi đúng nghiệp vụ.
- Nếu source đổi sau khi ghi bản archive nhưng trước commit, cần xử lý **orphan archive artifact** theo quy trình; không xóa nguồn sai version.
- Nếu archive nằm ở object store và metadata ở DB, không giả định **transaction nguyên tử xuyên hai hệ thống**. Có thể cần outbox, reconciliation và trạng thái `pending`.
- Không đưa plaintext, raw PII hay encryption key vào logging của archive worker.
- Các bước xóa/hạn quyền của active source và downstream nên được thực thi **tách rời với bằng chứng xác minh**, không coi việc tạo archive là xóa.

## 13. Integrity, immutability và khả năng truy xuất lâu dài

Archive có thể cần giữ chứng cứ không bị sửa và vẫn đọc được sau một thời gian dài. Có thể phải thiết kế:

| Kiểm soát | Mục đích | Giới hạn |
|---|---|---|
| **Checksums/digests** | Phát hiện thay đổi bytes | Không xác thực nghiệp vụ nếu nguồn đã sai; hash có thể cần bảo vệ |
| **Signatures** | Xác minh nguồn/tính toàn vẹn theo mô hình ký | Quản lý khóa, thuật toán, vòng đời chứng chỉ |
| **Write-once / immutability** | Hạn chế sửa/xóa trái phép trong cửa sổ được phê duyệt | Có thể cản trở yêu cầu xóa hợp lệ nếu thiết kế sai |
| **Encryption at rest/in transit** | Giảm rủi ro đọc ngoài quyền | Không thay access control hoặc minimization |
| **Metadata/versioning** | Truy nguồn và policy đã áp | Metadata cũng cần phân loại và retention |
| **Periodic integrity check** | Phát hiện hỏng dữ liệu lưu dài hạn | Phải có kế hoạch khắc phục nếu phát hiện lỗi |
| **Format preservation/migration** | Đảm bảo dữ liệu còn đọc được theo thời gian | Migration có thể tạo thêm bản copy phải quản lý |
| **Restore testing** | Chứng minh truy xuất và phục hồi khi cần | Không được mở dữ liệu sang môi trường quyền rộng |

### 13.1. Object lock và legal hold không thể bật bừa

Một kho có chế độ WORM/Object Lock có thể phù hợp với một số nghĩa vụ giữ, nhưng cấu hình không thể sửa/xóa trong khoảng thời gian nhất định có thể xung đột với **yêu cầu xử lý hoặc xóa** nếu tổ chức chưa phân loại đúng loại dữ liệu và căn cứ giữ. Trước khi bật retention lock:

- Xác định hồ sơ nào thật sự phải bất biến.
- Tách dữ liệu không cần giữ khỏi package bất biến khi có thể.
- Xem quyền đặt/gỡ hold hoặc kéo dài hạn giữ.
- Xem cách đối soát dữ liệu chủ thể trong bản bất biến.
- Đánh giá lifecycle khi lock hết hạn.
- Kiểm tra phiên bản, hành vi và điều kiện kỹ thuật của provider.

Không dùng WORM như lý do để giữ mọi dữ liệu cá nhân vô thời hạn.

### 13.2. Archive là dữ liệu lâu dài, format cũng có vòng đời

Nếu archive dùng định dạng hoặc schema mà hệ thống tương lai không còn đọc được, “có file” không có nghĩa đáp ứng được mục tiêu giữ chứng cứ. Nên lưu schema version, encoding, khóa giải mã hợp lệ, phương thức xác minh và test khôi phục. Khi migrate định dạng, cần bảo vệ **cả bản cũ và bản mới** và xử lý bản không còn cần sau khi xác minh.

## 14. Access minimization: ai được đọc, tìm, phục hồi hoặc xóa archive?

Archive thường phục vụ ít tác vụ hơn active storage, vì vậy nên **thu hẹp quyền**, không mặc định dùng cùng tài khoản truy cập rộng như database nghiệp vụ.

| Role | Quyền có thể cần | Quyền không nên mặc định có |
|---|---|---|
| **Records custodian** | Xem trạng thái, manifest, deadline và chất lượng lưu | Giải mã mọi hồ sơ cá nhân |
| **Authorized case reviewer** | Đọc đúng hồ sơ thuộc vụ việc được duyệt | Tải toàn bộ archive |
| **Business user** | Yêu cầu báo cáo hoặc record theo scope | Direct query không hạn chế trên kho |
| **Archive writer** | Ghi dữ liệu theo rule và destination đã duyệt | Tự đổi policy/retention |
| **Integrity verifier** | Đọc checksum/manifest hoặc luồng xác minh được cấp quyền | Mở quyền export bản rõ |
| **Retention service** | Tính deadline, trigger disposition | Dùng payload cho mục đích nghiệp vụ khác |
| **Deletion operator** | Thực thi disposition có thẩm quyền | Bỏ qua legal hold |
| **Security responder** | Break-glass theo case và thời gian | Quyền đọc vĩnh viễn |
| **Auditor** | Xem evidence metadata và policy version | Truy cập toàn bộ nội dung khi không cần |

### 14.1. Tách quyền kỹ thuật khỏi quyền nội dung

Có thể định nghĩa các hành động `archive.write`, `archive.verify`, `archive.search_metadata`, `archive.read_scoped`, `archive.restore`, `archive.export`, `archive.approve_disposition` và `archive.execute_disposition`. Mỗi hành động cần hạn chế thêm theo **tenant, record, classification, purpose, actor và thời gian**.

Một service account ghi manifest không nhất thiết cần đọc bản rõ. Một người có thể xem một hợp đồng archived không tự được phép đổi retention lock hoặc xóa record. Không dùng role `admin` như lời giải cho mọi quyền.

### 14.2. Row/field scope vẫn cần ở archive

Biết `archive_id` không chứng minh được quyền đọc. Một API archive nên:

~~~text
authenticate(principal)
resolve_trusted_tenant_and_role(principal)
authorize_specific_record(principal, archive_ref, purpose)
resolve_current_classification_and_restrictions(archive_ref)
select_minimum_fields_for_purpose()
decrypt_or_read_only_authorized_content()
audit_access_metadata_without_raw_payload()
~~~

Không mở rộng scope khi một package archive chứa nhiều record thuộc các tenant khác nhau. Nếu một package không thể đọc chọn lọc an toàn, cần cân nhắc **chia nhỏ package** hoặc có cơ chế xuất được phê duyệt.

### 14.3. Break-glass theo vụ việc

Quyền khẩn cấp phải có lý do, hồ sơ/case, người chịu trách nhiệm, giới hạn thời gian, audit và hậu kiểm. Khi vụ việc kết thúc, thu hồi quyền và rà các bản xuất sinh ra. Không dùng quyền khẩn cấp làm đường tra cứu thường xuyên.

## 15. Retrieval và restore: không đưa dữ liệu cũ trở lại active âm thầm

**Retrieval** là đọc lại dữ liệu archived cho mục đích được phép. **Restore** thường tạo một bản copy hoặc đưa dữ liệu trở lại hệ có thể phục vụ truy vấn. Cả hai đều là hoạt động xử lý có thể tạo rủi ro.

### 15.1. Restore gate

Trước khi restore, cần xác minh:

1. Người yêu cầu, mục đích và thẩm quyền.
2. Record/tenant/field scope chính xác.
3. Nhãn hiện hành và quyền hiện hành, không chỉ nhãn lúc archive.
4. Yêu cầu xóa/hạn chế đang có và các deletion records liên quan.
5. Retention, hold và exception tại thời điểm truy xuất.
6. Destination/môi trường restore được duyệt.
7. Integrity, khả năng giải mã và schema của artifact.
8. TTL và cleanup của bản copy mới sau khi xong việc.

~~~mermaid
flowchart TD
  A["Request restore"] --> B["Identity + purpose + record scope"]
  B --> C["Resolve current label, ACL,<br/>hold and deletion records"]
  C --> D{"Authorized?"}
  D -->|"No"| X["Deny / review"]
  D -->|"Yes"| E["Restore minimal content<br/>to restricted zone"]
  E --> F["Verify integrity / format"]
  F --> G["Reapply current policy<br/>masking + lifecycle"]
  G --> H["Authorized use with audit"]
  H --> I["Dispose temporary restored copy<br/>verify cleanup"]
~~~

**Không** restore toàn bộ archive vào môi trường QA quyền rộng chỉ để đọc một record. Nếu cần phục hồi DR toàn hệ thống, phải có **restore gate** đánh giá ACL và những quyết định xóa/hạn chế phát sinh sau snapshot.

### 15.2. Cold tier có thời gian và chi phí truy hồi

Chọn cold/archive tier cần căn cứ vào nhu cầu truy xuất, thời gian cho phép, khả năng chống mất mát và chi phí. Một hồ sơ phải lấy nhanh để xử lý yêu cầu đang mở có thể không phù hợp với lớp truy hồi rất chậm. RTO/RPO của DR **không tự đồng nhất** với SLA tìm và trích xuất một archive record.

## 16. Legal hold, incident hold và ngoại lệ retention

Có tình huống dữ liệu cần giữ vượt lịch xử lý thường kỳ theo nghĩa vụ hoặc vụ việc cụ thể. Rule archive phải xét **phạm vi và hiệu lực hold** trước hành động có thể làm mất dữ liệu hoặc thay đổi bằng chứng.

### 16.1. Hồ sơ hold tối thiểu

~~~yaml
hold:
  hold_id: HOLD-2026-014
  scope:
    asset_ref: commerce.orders
    record_refs: [opaque-order-42]
  reason_category: approved_case_investigation
  approving_authority: authorized_records_officer
  effective_at: 2026-11-30T00:00:00Z
  review_trigger: case_status_review
  release_condition: formal_hold_release
  access_restriction: case_scoped
  evidence_ref: protected-cases/HOLD-2026-014
  status: active
~~~

Đây là mẫu metadata, không phải kết luận về nghĩa vụ pháp lý của một quốc gia. Không giữ mọi record chỉ vì một ticket tranh chấp. Ngược lại, không cho scheduler tự xóa chứng cứ đang thuộc hold có thẩm quyền.

### 16.2. Hold không đồng nghĩa gia hạn mãi

Hold cần người duyệt, phạm vi, điều kiện rà soát và giải tỏa. `review_trigger` đến hạn **không tự làm mất hiệu lực hold** nếu quy trình chưa xác minh việc giải tỏa. Khi hold kết thúc, tính lại quyết định disposition theo chính sách hiện hành.

### 16.3. Xử lý quy tắc xung đột

~~~text
if approved_hold_applies_to(record):
    preserve_required_evidence()
    apply_restricted_access()
    schedule_authorized_review()
else:
    evaluate_normal_retention_disposition(record)
~~~

Không dùng phương án “giữ lâu nhất của mọi dữ liệu liên quan” để giữ cả những trường không nằm trong phạm vi hold. Hãy tách evidence và những trường không còn mục đích khi có thể.

## 17. Đến hạn retention: archive phải có điểm kết thúc

Một quy trình chỉ có `ACTIVE → ARCHIVED` mà không có `ARCHIVED → DISPOSED` có thể tạo kho dữ liệu nhạy cảm vô thời hạn.

### 17.1. Disposition workflow

~~~text
retention milestone reached
  -> refresh policy, effective deadline and holds
  -> identify precise records and purposes
  -> determine delete / restrict / retain with exception
  -> apply approved action per destination
  -> verify archive and relevant downstream copies
  -> record evidence, pending cases and next review
~~~

Không phải mọi record đều có thể tự xóa đúng mốc chỉ bằng TTL: có ngoại lệ giữ hợp lệ, giới hạn kỹ thuật của backups và nhu cầu kiểm chứng. Mặt khác, không dùng khó khăn kỹ thuật làm lý do giữ vô hạn mà không có kế hoạch.

### 17.2. Case trạng thái disposition

~~~yaml
case_id: RET-2026-0054
archive_ref: archive.orders-recordkeeping
record_ref: opaque-order-54
policy_ref: policies/order-recordkeeping
policy_version: 2026-11-30-v1
candidate_action: delete_after_review
eligibility:
  retention_milestone_reached: true
  purpose_completed: true
  hold_check_at_review_time: no_active_hold_found
execution:
  approval_status: pending
  archive_object: not_yet_deleted
  noncurrent_object_versions: pending_review
  search_index: pending
  analytics_copy: pending
  external_recipient: review_required
  backup: controlled_retention_and_restore_gate
case_status: open
~~~

`no_active_hold_found` cần được kiểm tra lại trước thao tác không thể đảo ngược. `controlled_retention` trong backup không đồng nghĩa đã xóa record khỏi mọi backup.

### 17.3. Xóa current object chưa chắc đủ

Trong object storage có versioning, một lệnh delete có thể chỉ tạo delete marker trong khi noncurrent versions còn tồn tại. Ngoài ra có thể còn: replica, index, cache, warehouse, export, vendor, queue và backup. Phải xác định **hành vi kỹ thuật của nền tảng** và đối soát từng đích được quản lý.

## 18. Xử lý yêu cầu của chủ thể dữ liệu trong archive

Kho archive không được là “vùng miễn xử lý yêu cầu” chỉ vì ít truy cập hoặc không có UI tra cứu. Một yêu cầu sửa, hạn chế hay xóa hợp lệ cần tìm đúng dữ liệu thuộc scope, kể cả alias đã được xác minh.

### 18.1. Thiết kế index truy vết có bảo vệ

Index archive có thể cần source ID, tenant, record ref và alias mapping. Nhưng index định danh toàn cục dễ tạo rủi ro liên kết. Thiết kế:

- Opaque references và access controls theo tenant/purpose.
- Không lộ existence của hồ sơ tenant khác.
- Tách verified aliases khỏi candidate matches chưa chắc chắn.
- Có lineage tới active, archive, BI, search và vendor.
- Chỉ lưu khóa tra cứu cần cho lifecycle, không copy toàn bộ nội dung cá nhân vào catalog.

### 18.2. Quy trình xử lý

1. Xác minh chủ thể/đại diện và phạm vi yêu cầu.
2. Xác định chính sách/ngoại lệ áp cho record.
3. Tìm các record và verified aliases thuộc scope được phép.
4. Phân biệt phần cần xóa/hạn chế với phần phải giữ theo nghĩa vụ.
5. Thực thi trên archive và từng downstream được đăng ký.
6. Ghi trạng thái pending/verified/retained-with-reason.
7. Đối soát backups và restore gating.
8. Đóng case khi đủ bằng chứng đúng phạm vi, không tuyên bố vượt mức xác minh.

Không tự xóa một candidate duplicate chưa xác minh vì có thể thuộc người khác.

## 19. Các bản sao vòng đời thường bị bỏ sót

| Vị trí | Rủi ro | Kiểm soát |
|---|---|---|
| Active DB | Bản gốc còn sau khi archive | Source disposition và verification |
| Cache | Dữ liệu cũ còn được trả về API | TTL, invalidation và quyền |
| Search index | Record cũ vẫn tìm được | Reindex, delete và permission filter |
| Staging/file tạm | Partial archive nằm lâu sau lỗi | Cleanup khi fail/retry, quyền hạn chế |
| Queue/DLQ | Replay dữ liệu hết mục đích | Payload tối thiểu, retention và replay gate |
| BI/data mart | Dữ liệu chi tiết vẫn được copy | Aggregation, data contract, lineage |
| Audit/APM | Log chứa bản rõ khi lỗi | Metadata-only logging, evidence riêng |
| QA | Production/archive dump copy sang test | Synthetic fixtures, ngoại lệ có kiểm soát |
| Versioned object store | Noncurrent versions còn PII | Version lifecycle theo nghĩa vụ |
| Backup/replica | Snapshot cũ phục hồi ACL/record lỗi thời | DR lifecycle và reapply policies |
| Vendor/partner | Đích ngoài còn bản copy | Recipient register, contract, follow-up |

Archive tạo một bản mới, nên nếu bản source và các nơi lưu phụ không có kế hoạch xử lý, tổng bề mặt dữ liệu có thể **tăng**, không giảm. Tuy nhiên cũng không được xóa backup cần cho DR chỉ để giảm đếm số copy.

### 19.1. Archive và backup có mục đích khác nhau

Archive phục vụ lưu hồ sơ ít truy cập theo nghĩa vụ/mục đích; backup phục vụ phục hồi trạng thái hệ thống. Một snapshot DR không nên trở thành nơi tra cứu nghiệp vụ không kiểm soát, và một archive evidence không nhất thiết thay được backup có RPO/RTO phù hợp.

## 20. Giám sát và cảnh báo lifecycle

| Tín hiệu | Diễn giải | Điều phải tránh |
|---|---|---|
| Eligible backlog | Nhiều record đủ điều kiện chưa xử lý | Coi tất cả là lỗi khi một phần có hold |
| Archive write failures | Lỗi ghi, quota, network | Xóa source khi chưa xác minh |
| Verification failures | Digest/count/ACL/manifest lệch | Bỏ qua lỗi để giảm backlog |
| Orphan temporary objects | File staging không commit | Để dữ liệu thô vô hạn |
| Retention due backlog | Nhiều record đến mốc disposition | Không xét ngoại lệ theo scope |
| Unexpected archive reads | Actor/role truy cập bất thường | Khẳng định sự cố ngay khi chưa có điều tra |
| Restore to unapproved zone | Dữ liệu lịch sử vào QA/public | Chỉ alert sau khi đã truyền, không chặn |
| Hold review overdue | Hold không có người review | Tự hủy hold khi deadline review trễ |
| Policy/classification drift | Nhãn hoặc rule version lỗi thời | Hạ nhãn tự động |
| Downstream deletion pending | Vẫn còn đích chưa đối soát | Đóng case là completed |
| Storage duplicates by purpose | Bản sao không có justification | Xóa DR backup cần thiết một cách máy móc |

### 20.1. Audit metadata tối thiểu

~~~json
{
  "eventId": "evt-archive-0054",
  "eventType": "archive.verification.completed",
  "archiveRef": "ARC-2026-0054",
  "recordRef": "opaque-order-54",
  "ruleId": "ARC-ORDERS-001",
  "policyVersion": "2026-11-30-v1",
  "actorRef": "archive-worker-service",
  "result": "verified",
  "nextState": "ACTIVE_DISPOSITION_PENDING",
  "containsRawSensitiveContent": false
}
~~~

Không gửi raw record, secret, attachment hoặc full URL có token vào SIEM/chat thông thường. Opaque references vẫn có thể liên kết thông tin nên phải có access control và retention.

## 21. Kiểm thử Archive rule: eligibility, integrity, quyền và xóa

| Test | Input | Kỳ vọng |
|---|---|---|
| Record vẫn active | Order chưa hoàn tất | Không archive chỉ vì tuổi record |
| Completed nhưng còn việc | Ticket có yêu cầu đang mở | Keep active/review |
| Eligible và có retention | Record đáp ứng policy | Archive đúng projection, ACL, destination |
| Không có retention basis | Hết mục đích, không có nghĩa vụ | Disposition review, không giữ archive mặc định |
| Unknown classification | Dữ liệu chưa được đánh nhãn | Restrict/review |
| Missing policy metadata | Thiếu retention ref | Không tự archive |
| Active hold | Record trong phạm vi hold | Không làm mất chứng cứ |
| Hold released | Release được duyệt | Re-evaluate disposition |
| Source reopened | Ticket mở lại giữa job | Không xóa active dựa trên snapshot cũ |
| Write timeout | Không biết ghi archive xong chưa | Idempotent retry/reconciliation |
| Integrity mismatch | Digest/count sai | Không mark verified |
| ACL misconfiguration | Destination quyền rộng hơn | Block/rollback và review |
| Cross-tenant read | Actor tenant A tra record B | Deny |
| Label upgrade | Source được nâng nhãn sau archive | Áp label/ACL hiện hành khi đọc/restore |
| Rule version update | Policy đổi trong thời gian archive | Ghi provenance, xử lý migration được duyệt |
| Retention due | Đến mốc | Recheck holds/conditions trước disposition |
| Partial deletion | Index hoặc vendor còn pending | Không đóng case |
| Object version history | Noncurrent version còn dữ liệu | Có lifecycle và xác minh |
| DR restore | Snapshot chứa quyết định xóa cũ | Reapply deletion/ACL trước serving |
| Late-arriving event | Event nghiệp vụ đến trễ | Không archive sai trạng thái |
| Timezone boundary | Cutoff tại cuối tháng/ngày | Dùng mốc và timezone theo định nghĩa policy |
| Logging exception | Worker lỗi với record nhạy cảm | Không có raw PII trong logs |
| Synthetic QA | Hồ sơ giả và role giả | Kiểm thử được mà không copy production |

### 21.1. Bất biến kỹ thuật tham khảo

~~~text
for each archive_verified:
    assert verified_manifest_exists()
    assert integrity_and_access_check_passed()
    assert rule_and_policy_version_recorded()

for each active_source_disposition:
    assert prerequisite_verification_passed()
    assert current_record_version_still_eligible()
    assert current_holds_and_exceptions_checked()

for each archive_restore:
    assert actor_purpose_and_scope_authorized()
    assert destination_approved_and_restricted()
    assert current_acl_label_and_deletion_rules_reapplied()

for each disposition_case:
    assert every_known_target_has_explicit_state()
    assert pending_target_is_not_marked_verified()
~~~

Đây là **invariants mong muốn**, không phải script chạy trực tiếp. Với storage và DB độc lập, cần quản lý partial failure/outbox và đối soát thay vì giả định transaction xuyên hệ thống.

## 22. Tình huống thực hành: Archive rule cho nền tảng thương mại

Hệ thống có:

~~~text
orders(
  order_id, tenant_id, customer_id, status,
  order_total, completed_at, delivery_address,
  payment_reference, support_note
)

support_tickets(
  ticket_id, tenant_id, customer_id, status,
  closed_at, description, attachment_ref
)

customer_profiles(
  customer_id, tenant_id, email, phone, profile_status
)

audit_events(
  event_id, tenant_id, actor_ref,
  action, resource_ref, occurred_at
)

analytics_monthly(
  report_month, broad_region, orders_count, revenue_total
)
~~~

Các hệ thống liên quan: queue, cache, search index, BI warehouse, object storage có versioning, backup, nhà vận chuyển và SaaS hỗ trợ.

Nhãn tham khảo: contact/address có mức Restricted; giao dịch liên kết khách và điều khoản thương mại có thể Confidential; nội dung ticket/attachment cần đánh giá theo nội dung; aggregate cần đánh giá đầu ra và khả năng suy luận.

### 22.1. Sáu tình huống

**A — Đơn hoàn tất:** không còn nhu cầu giao hàng, nhưng một số thông tin giao dịch cần giữ cho đối soát. Thiết kế cũ archive nguyên entity.

**B — Ticket tranh chấp:** ticket đã đóng nhưng còn vụ việc, scheduler chỉ dùng `closed_at` rồi xóa attachment active.

**C — Restore:** người điều tra cần một đơn, hiện chỉ có tính năng restore toàn bucket archive vào QA.

**D — Hết retention:** object archive đến deadline, nhưng bản cũ còn ở versioned bucket, search index và warehouse.

**E — Nhãn thay đổi:** sau archive, một trường được xác định nhạy cảm hơn; ACL cũ cho nhóm Internal vẫn có hiệu lực ở đích.

**F — Yêu cầu xóa:** chủ thể có hai verified aliases và một candidate chưa xác minh, dữ liệu hiện diện ở archive/vendor/backup.

### 22.2. Yêu cầu người học

1. Phân biệt đối với A–F khi nào **archive, keep active, hold, review hoặc disposition**.
2. Lập bảng trường cần giữ và trường có thể loại khỏi archive cho A.
3. Viết trigger dựa trên business state, purpose và retention **không tự bịa mốc thời gian**.
4. Thiết kế manifest có policy version, label, integrity, source ref và trạng thái.
5. Tạo role matrix: writer, custodian, reviewer, restorer, deletion operator.
6. Giải thích tại sao `closed_at` không đủ khi còn tranh chấp.
7. Thiết kế restore gate cho C, không copy cả bucket vào QA.
8. Liệt kê đích phải kiểm tra trước khi đóng disposition case D.
9. Với E, thiết kế label propagation, ACL review và assessment quyền trước đó.
10. Với F, xử lý verified aliases nhưng không tự xóa candidate chưa rõ.
11. Đề xuất ít nhất tám test: retry, partial failure, reopen, hold, restore, versions, cross-tenant, policy drift.
12. Đề xuất metrics cho backlog, overdue disposition, integrity, orphan objects và access bất thường.
13. Viết một ADR ngắn giải thích vì sao dữ liệu cần archive, backup hay delete.
14. Chỉ rõ owner phê duyệt retention, archive projection, quyền restore và xóa.

### 22.3. Hướng giải tham khảo

| Tình huống | Hướng xử lý |
|---|---|
| **A** | Archive bằng chứng tối thiểu cần cho đối soát; dữ liệu giao nhận dư theo disposition riêng |
| **B** | Kiểm tra hold và active case trước; không xóa attachment dựa vào timestamp đơn lẻ |
| **C** | Read/restore bản ghi đúng scope vào vùng hạn quyền; audit và cleanup |
| **D** | Đối soát noncurrent versions, index, BI, vendor, backup trước khi kết luận |
| **E** | Nâng nhãn/ACL, review lịch sử truy cập và các bản sao downstream |
| **F** | Xử lý aliases đã xác minh theo scope; candidate chưa rõ qua identity review |

Một bài làm tốt **không** chỉ nói “đặt TTL 365 ngày và chuyển sang cold storage”. Cần chứng minh có mục đích, quyền, retention, trường tối thiểu, hold, trạng thái, integrity, cách khôi phục và điều kiện xóa cuối vòng đời.

## 23. Sai lầm thường gặp

| Sai lầm | Hậu quả | Cách cải thiện |
|---|---|---|
| Dữ liệu cũ là archive ngay | Archive record vẫn active | Kiểm tra business state và purpose |
| Không còn active thì archive vô điều kiện | Giữ dữ liệu hết purpose | Kiểm tra retention basis trước |
| Dùng label làm retention duy nhất | Lưu sai thời hạn | Policy theo asset, purpose và nghĩa vụ |
| Copy toàn entity | Giữ PII/secret không cần | Projection/evidence package |
| Chuyển cold tier coi như xóa | Dữ liệu vẫn tồn tại | Disposition workflow riêng |
| Quên xóa/hạn chế source | Tăng số bản sao | Source disposition sau verify |
| Xóa source trước integrity check | Mất dữ liệu cần giữ | Verify trước khi xóa |
| Retry sinh object mới | Nhiều archive artifacts dư thừa | Stable idempotency key |
| Job không version/check concurrency | Archive bản ghi vừa mở lại | Version guard và recheck |
| Dùng `created_at` thay business milestone | Nhầm eligibility | Trigger theo trạng thái và sự kiện |
| Không kiểm tra hold | Xóa chứng cứ cần giữ | Hold registry và review |
| Hold không có owner/review | Giữ vô thời hạn | Scope, authority, release workflow |
| Chỉ xóa version current | Noncurrent version còn dữ liệu | Kiểm tra versioned lifecycle |
| Restore toàn bucket vào QA | Rò dữ liệu và tạo bản copy mới | Restricted restore gate |
| Archive role có quyền đọc mọi record | Overprivilege | Role/action/tenant scope |
| Coi metadata archive là Public | ID/manifest có thể liên kết chủ thể | Hạn quyền và retention |
| WORM cho mọi dữ liệu | Cản trở yêu cầu xóa hợp lệ | Chọn theo nghĩa vụ cụ thể |
| Coi encryption thay minimization | Giữ dữ liệu dư | Data necessity trước archive |
| Không kiểm tra khả năng retrieval | Archive không dùng được khi cần | Restore tests, format và SLA |
| Quên index/BI/vendor | Data lifecycle không đầy đủ | Copy register, reconciliation |
| Tự hạ nhãn archive | ACL không còn phù hợp rủi ro | Current classification review |
| Đóng case khi còn pending | Báo cáo xóa sai | Trạng thái từng đích |
| Chỉ tối ưu số GB | Mất khả năng phục hồi hoặc compliance | Đo integrity, rights và lifecycle |

## 24. Checklist Archive rule

- [ ] Rule có ID, version, owner, asset scope, purpose và retention basis.
- [ ] Archive được phân biệt rõ với backup, replica và deletion.
- [ ] Trigger dùng business state/mốc đúng, không chỉ tuổi record.
- [ ] Đã kiểm tra **không còn cần active** và **có căn cứ giữ tiếp** riêng biệt.
- [ ] Classification ảnh hưởng quyền/bảo vệ, không mặc định quyết định thời hạn.
- [ ] Trường giữ lại được map với purpose; không archive raw payload dư.
- [ ] Chứng cứ cần giữ nguyên vẹn được tách và bảo vệ đúng scope.
- [ ] Destination/region/storage tier, encryption, key lifecycle được phê duyệt.
- [ ] Có ACL riêng cho write/read/search/restore/export/delete.
- [ ] Tenant, row, field và purpose scope được kiểm tra khi đọc archive.
- [ ] Manifest có provenance, label, rule/policy version, owner, checksum.
- [ ] Worker có stable idempotency key, concurrency control và retry.
- [ ] Integrity, destination ACL, số lượng được verify trước source disposition.
- [ ] Xử lý orphan staging, partial writes và failed verification.
- [ ] Hold/exception có authority, scope, review và release workflow.
- [ ] Hold được kiểm tra lại trước hành động không thể đảo ngược.
- [ ] Có retention due/disposition process rõ, không lưu archive vô hạn.
- [ ] Active copies và downstream index/cache/BI/vendor được đối soát.
- [ ] Versioned object storage và noncurrent objects được quản lý.
- [ ] Backup/DR có mục đích riêng và restore gate.
- [ ] Restore tái áp current ACL/label/deletion records trước serving.
- [ ] Bản restore tạm có quyền, TTL và cleanup evidence.
- [ ] Có khả năng tìm record/verified alias cho yêu cầu lifecycle hợp lệ.
- [ ] Candidate duplicate chưa xác minh không bị xóa/merge mù quáng.
- [ ] Audit/alert chỉ có metadata tối thiểu, hạn quyền và retention.
- [ ] Có test eligibility, hold, retry, reopen, corruption, restore, cross-tenant.
- [ ] Theo dõi backlog, overdue, orphan copies, verification failure, drift.
- [ ] Rule được review khi purpose, schema, label, recipient hoặc nghĩa vụ thay đổi.

**Điểm cần ghi nhớ:** *Archive rule* là **một quyết định vòng đời có căn cứ**, không phải chuyển dữ liệu cũ sang nơi lưu rẻ hơn. Dữ liệu trong archive vẫn cần **phân loại, quyền, mục đích, minimization, khả năng truy xuất và retention**. Quy trình phải **idempotent, kiểm tra integrity trước khi xử lý bản nguồn, rà legal hold, bảo vệ restore và đối soát mọi bản sao liên quan**. Archive chỉ hoàn chỉnh khi có **điểm kết thúc hợp lệ**: giữ đúng phạm vi khi còn nghĩa vụ, hạn chế xử lý khi cần và xử lý/xác minh disposition khi đến hạn.



