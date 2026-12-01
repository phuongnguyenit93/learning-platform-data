# Audit thao tác label

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **audit thao tác label** là gì, vì sao việc gắn, sửa, nâng, hạ hoặc xóa nhãn thủ công cần có lịch sử kiểm chứng được, và phân biệt **audit trail** với nhãn hiện tại, log kỹ thuật hoặc hệ thống lưu phiên bản file.
- Nhận diện đầy đủ các sự kiện cần ghi: đề nghị gắn nhãn, phê duyệt, từ chối, áp dụng, thay đổi phạm vi, override đề xuất tự động, bulk update, lỗi áp dụng và thay đổi do khắc phục sự cố.
- Thiết kế event schema có **actor, asset/field, nhãn cũ–mới, lý do, mục đích, chính sách, quyền, phê duyệt, thời gian, kết quả và correlation ID** mà không sao chép nội dung nhạy cảm vào audit.
- Xây dựng workflow **phân tách người đề xuất–người duyệt**, kiểm tra đồng thời (optimistic concurrency), ghi sự kiện nhất quán và phát hiện hành vi hạ nhãn bất thường.
- Áp dụng data lineage để xem một lần đổi nhãn ảnh hưởng thế nào đến **API, bản export, log, backup, dữ liệu thử nghiệm, processor và AI/RAG**.
- Lập chính sách truy cập, lưu giữ, bất biến/tamper-evidence, giám sát và kiểm thử cho audit trail, đồng thời nhận biết giới hạn của từng biện pháp.
- Thiết kế quy trình xử lý sai nhãn hoặc thay đổi nhãn không có thẩm quyền trong khuôn khổ quản trị dữ liệu và quyền riêng tư.

Bài thuộc chương **Phân loại thủ công** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Trong mô-đun này, tổ chức kiểm kê và phân loại dữ liệu để giới hạn mục đích sử dụng, phạm vi chia sẻ, áp dụng masking, tối thiểu hóa, retention, xóa và bảo vệ mọi bản sao. **Audit thao tác label** là lớp trách nhiệm giải trình cho quyết định của con người trong toàn bộ quy trình đó.

## 1. Audit thao tác label là gì?

**Label** là nhãn mô tả thuộc tính quản trị của dữ liệu, ví dụ mức bí mật `PUBLIC`, `INTERNAL`, `CONFIDENTIAL`, `RESTRICTED` theo **một chính sách phân loại giả định của tổ chức**. Trong quản trị thủ công, data owner hoặc người được ủy quyền có thể gắn, xác nhận, sửa hoặc đề nghị hạ/nâng nhãn sau khi xem xét nội dung và mục đích.

**Audit thao tác label** là chuỗi bản ghi có kiểm soát cho biết **đã có hành động nào đối với nhãn, ai thực hiện, vào lúc nào, trên phạm vi nào, dựa theo lý do và quyền nào, kết quả ra sao**, đủ để rà soát trách nhiệm, phát hiện đổi nhãn trái phép và xác định các hệ thống chịu ảnh hưởng.

Ví dụ: một báo cáo hỗ trợ chứa thông tin khách hàng đang được gắn `CONFIDENTIAL`. Một nhân viên muốn hạ thành `INTERNAL` để đưa vào dashboard rộng hơn. Audit cần cho biết ai đề nghị, nội dung thay đổi, bằng chứng đã redaction/tổng hợp, ai phê duyệt, nhãn nào thực sự được áp dụng và bản xuất nào chịu tác động. Nếu không có lịch sử, người kiểm toán chỉ thấy `INTERNAL` và khó biết liệu việc hạ nhãn đã hợp lệ.

**Điểm mấu chốt:** audit không tự động làm một quyết định đúng. Nó tạo khả năng **truy vết, đối chiếu và kiểm tra** quyết định; quyền thực thi, kiểm soát mục đích và giảm dữ liệu vẫn cần được triển khai độc lập.

### Phân biệt bốn loại thông tin

| Thông tin | Câu hỏi chính | Ví dụ |
| --- | --- | --- |
| **Current classification state** | Nhãn hiện tại của tài sản là gì? | `RESTRICTED`, policy version 4 |
| **Label-change audit trail** | Nhãn đã bị đề xuất/duyệt/đổi khi nào, vì sao, bởi ai? | `CONFIDENTIAL → RESTRICTED` qua review |
| **Access audit log** | Ai đọc, xuất, sửa hoặc xóa dữ liệu? | API export bị chặn do không có quyền |
| **Content/data version history** | Nội dung dữ liệu đã đổi thế nào? | Bản PDF đã được redaction trong version 3 |

Bốn nguồn có liên quan nhưng không tương đương. Một bản ghi access audit không thay thế quyết định phê duyệt hạ nhãn; một lịch sử commit cũng không tự chứng minh người thay đổi có thẩm quyền theo chính sách. Nên liên kết chúng bằng **asset ID, version, policy version, request ID và correlation ID**, không sao chép raw dữ liệu giữa các nơi.

## 2. Vì sao thay đổi nhãn thủ công cần audit?

Nhãn thường tham gia vào nhiều quyết định:

- **Access control:** ai được xem bản gốc, bản che, sửa hoặc export.
- **Data minimization:** API và job có phải loại trường hoặc tạo bản redaction trước khi chia sẻ không.
- **Data sharing:** bên nhận, compartment, tenant, processor/subprocessor nào được phép tiếp cận.
- **Purpose limitation:** dữ liệu có được sử dụng trong một hoạt động xử lý cụ thể không.
- **Dữ liệu dẫn xuất:** OCR text, summary, search index và embedding có cần được giữ nhãn/bảo vệ tương ứng không.
- **Data lifecycle:** quyền giữ, xóa, quản lý bản sao, audit và backup theo chính sách liên quan.

Khi một nhãn được hạ sai, quyền đọc hoặc đường export có thể được nới ngoài ý định. Khi một nhãn được nâng nhưng downstream không cập nhật, các bản sao vẫn có thể bị lộ. Khi tài sản mất nhãn, hệ thống có thể rơi vào trạng thái không đủ metadata để quyết định quyền.

Audit cần giúp trả lời:

1. Ai đã nhận trách nhiệm với thay đổi?
2. Hành động được yêu cầu hay thực thi? Có khác nhau không?
3. Bản dữ liệu và **phạm vi** nào chịu ảnh hưởng?
4. Chính sách nào có hiệu lực tại thời điểm đó?
5. Có chứng cứ rằng việc nâng/hạ nhãn được xem xét đúng thẩm quyền không?
6. Các hệ thống downstream có nhận và thực thi thay đổi chưa?
7. Có truy cập/chia sẻ dữ liệu trong khoảng giữa thay đổi và đồng bộ không?
8. Quyết định còn hợp lệ sau khi schema, nguồn, purpose hoặc bên nhận thay đổi không?

Không nên chỉ lưu “last_modified_by”. Trường đó thường bị ghi đè sau mỗi lần sửa và không thể tái dựng toàn bộ quyết định.

## 3. Phạm vi thao tác nào phải có audit?

Mọi thao tác thay đổi **trạng thái có ý nghĩa bảo mật** nên được xét ghi lại. Không phải mọi lần mở form, rê chuột hoặc xem nhãn đều là sự kiện thay đổi nhãn; các thao tác xem nhạy cảm có thể thuộc **access audit** riêng.

| Sự kiện | Khi phát sinh | Điều cần lưu |
| --- | --- | --- |
| `LABEL_PROPOSED` | Người dùng đề nghị gắn/đổi nhãn | Nhãn dự kiến, nhãn trước, lý do, người đề nghị, asset version |
| `LABEL_ASSIGNED` | Gắn nhãn lần đầu thành công | Nhãn, scope, rule/policy, actor, kết quả |
| `LABEL_CONFIRMED` | Reviewer xác nhận nhãn đã gắn | Quyết định, người duyệt, bằng chứng, version |
| `LABEL_UPGRADE_REQUESTED` | Đề nghị nâng mức bảo vệ | Nhãn cũ/mới, nguyên nhân như phát hiện dữ liệu nhạy cảm |
| `LABEL_DOWNGRADE_REQUESTED` | Đề nghị hạ mức bảo vệ | Mục đích chia sẻ, bằng chứng giảm nhạy cảm, người chịu trách nhiệm |
| `LABEL_CHANGE_APPROVED` | Người có thẩm quyền đồng ý | Người/role phê duyệt, scope và điều kiện |
| `LABEL_CHANGE_REJECTED` | Yêu cầu bị từ chối | Lý do từ chối hoặc mã quyết định, không chép nội dung nhạy cảm |
| `LABEL_CHANGE_APPLIED` | Nhãn trong nguồn có thẩm quyền đã đổi | Revision mới, nhãn trước/sau, transaction/correlation ID |
| `LABEL_CHANGE_FAILED` | Áp dụng không thành công | Nguyên nhân kỹ thuật an toàn, có/không đổi trạng thái |
| `LABEL_SCOPE_CHANGED` | Đổi nhãn cấp file sang field/record hoặc đổi compartment | Đối tượng và granularity, scope cũ/mới |
| `LABEL_OVERRIDE_REQUESTED` | Con người muốn sửa đề xuất của classifier | Gợi ý máy, lý do override, evidence |
| `LABEL_OVERRIDE_APPLIED` | Override được phê duyệt và áp dụng | Quyết định và rule/model version nguồn gốc |
| `LABEL_BULK_CHANGE_REQUESTED` | Đề nghị thay đổi hàng loạt | Phạm vi query/snapshot, số tài sản dự kiến, owner |
| `LABEL_BULK_CHANGE_COMPLETED` | Hoàn tất tác vụ hàng loạt | Số thành công/thất bại, batch ID, liên kết từng mục |
| `LABEL_RESTORED` | Khôi phục phân loại đúng sau sai lệch | Nguyên nhân, revision/căn cứ phê duyệt |
| `LABEL_RETIRED` | Hủy áp dụng nhãn theo chính sách | Lý do, asset lifecycle, biện pháp bảo vệ thay thế |

Tên event chỉ là **mẫu từ vựng quản trị**. Hệ thống có thể dùng tên khác nhưng cần phân biệt **đề nghị**, **quyết định**, **thực thi** và **kết quả**, tránh tạo một sự kiện `UPDATED` không thể giải thích.

**Thao tác bị từ chối** (ví dụ người không đủ quyền đề nghị hạ `RESTRICTED`) cũng nên có bản ghi security decision hoặc attempted-change audit được bảo vệ. Phải đánh dấu rõ `DENIED`/`FAILED` thay vì làm như nhãn đã thay đổi.

## 4. Nội dung tối thiểu của một audit event

Một event tốt cần đủ để **giải thích và xác minh**, không phải tái lưu nội dung file hoặc giá trị các trường nhạy cảm.

| Nhóm | Trường gợi ý | Mục đích |
| --- | --- | --- |
| Event | `event_id`, `event_type`, `schema_version` | Định danh duy nhất, diễn giải nhất quán |
| Thời gian | `occurred_at`, `recorded_at` | Phân biệt thời điểm thao tác và thời điểm log nhận |
| Actor | `actor_id`, `actor_role`, `actor_type`, `delegation_ref` | Biết ai/ngữ cảnh dịch vụ nào thực hiện |
| Đối tượng | `asset_id`, `asset_type`, `resource_path_ref` | Trỏ tới tài sản mà không lưu payload |
| Phạm vi | `field_ref`, `record_scope_ref`, `tenant_id`, `compartments` | Biết đổi nhãn toàn bảng, một trường hay một hồ sơ |
| Thay đổi | `old_label`, `new_label`, `label_scheme_version` | Truy vết giá trị nhãn và định nghĩa có hiệu lực |
| Phiên bản | `expected_revision`, `result_revision` | Tránh ghi đè thay đổi đồng thời |
| Điều kiện | `activity_id`, `purpose_ref`, `reason_code` | Giải thích vì sao xử lý và phục vụ mục đích nào |
| Phê duyệt | `review_id`, `approver_id`, `approval_state`, `conditions_ref` | Chứng minh đường quyết định hợp lệ |
| Kiểm soát | `policy_decision`, `policy_version`, `authz_scope_ref` | Truy vết kết quả đánh giá quyền |
| Kết quả | `outcome`, `error_code`, `applied_at` | Phân biệt hoàn tất, từ chối, lỗi |
| Tương quan | `request_id`, `correlation_id`, `batch_id` | Nối từ UI/API/job tới event, downstream và log |
| Chứng cứ | `evidence_ref`, `previous_event_ref`, `integrity_ref` | Liên kết review, tamper-evidence theo thiết kế |
| Vận hành | `producer_service`, `environment`, `origin` | Biết event sinh từ đâu và vùng nào |

**Không ghi:** số giấy tờ thật, nội dung hồ sơ, ảnh scan, mật khẩu, token truy cập, raw prompt/response, hoặc toàn bộ nội dung document vào audit chỉ để chứng minh đã đổi nhãn. Các ID, field path hoặc reason code cũng có thể là dữ liệu liên quan cá nhân; cần bảo vệ và giảm chi tiết theo mục đích.

### Hai loại thời gian phải phân biệt

- `occurred_at`: thời gian ứng dụng xác định thao tác đã xảy ra hoặc quyết định được đưa ra.
- `recorded_at`: thời gian hệ thống audit nhận/ghi bền event.

Chênh lệch có thể xảy ra do mạng, queue, retry hoặc đồng hồ lệch. Không dùng mỗi timestamp để suy thứ tự tuyệt đối; cần **revision, event ID, sequence/transaction ID** cùng quy tắc đồng bộ thời gian. Khi thay đổi từ hệ thống offline, có thể cần cả thời điểm đề xuất, chấp thuận và áp dụng.

## 5. Nhãn cũ–mới phải đầy đủ cả scope

Thang mức bí mật ví dụ:

```text
PUBLIC < INTERNAL < CONFIDENTIAL < RESTRICTED
```

Thứ tự giúp nhận biết **tăng/giảm mức bí mật** khi cùng một hierarchy, nhưng nhãn quản trị có thể có nhiều chiều. Nhãn `(CONFIDENTIAL, {PROJECT-ALPHA})` và `(CONFIDENTIAL, {PROJECT-BETA})` không tương đương về phạm vi chia sẻ; đổi từ Alpha sang Beta là thay đổi quyền tiềm ẩn dù `level` giữ nguyên.

Vì vậy, event có thể cần ghi:

- `old_level` và `new_level` theo **cùng classification scheme/version**.
- `old_compartments` và `new_compartments`.
- `old_tenant_scope` và `new_tenant_scope` nếu có thay đổi hợp lệ về tài sản.
- `field_scope` hoặc `record_scope` khi đổi granularity.
- `old_review_status` và `new_review_status` ở chiều trạng thái quản trị riêng.
- `policy_version` và `reason` khi đổi thang nhãn hoặc ý nghĩa của một code.

**Không ghi “nâng nhãn” chỉ vì rank tăng mà bỏ qua việc một compartment bị bỏ.** Một thay đổi vừa tăng level nhưng mở rộng người nhận có thể vẫn là thay đổi nhạy cảm cần review.

### Nhãn không thay thế quyền hoặc retention

Các nhãn `PUBLIC`/`RESTRICTED` mô tả mức bảo vệ theo chính sách minh họa. **Purpose, tenant, access entitlement, retention và business criticality** là những chiều độc lập. Nhân viên có clearance cao vẫn cần đúng nhiệm vụ; file đã hạ nhãn không tự cho phép marketing hoặc training AI; đổi nhãn không tự tăng hoặc giảm thời hạn lưu.

## 6. Chu trình review và phê duyệt thay đổi thủ công

Một quy trình an toàn phân biệt **đề xuất** với **áp dụng**. Tùy rủi ro, người đề xuất có thể cần phê duyệt độc lập, đặc biệt với hạ nhãn, tăng phạm vi chia sẻ, thay tenant/compartment hoặc override cảnh báo từ detector tự động.

```mermaid
flowchart TD
  A["Người dùng đề nghị gắn/đổi label"] --> B["Xác minh actor, quyền, mục đích, asset version"]
  B --> C{"Đề nghị có đủ thông tin?"}
  C -- "Không" --> D["NEEDS_INFORMATION / audit yêu cầu bổ sung"]
  D --> B
  C -- "Có" --> E["Đánh giá thay đổi level, scope và hệ quả"]
  E --> F{"Cần phê duyệt độc lập?"}
  F -- "Có" --> G["Owner / privacy / security review"]
  F -- "Không theo policy" --> H["Kiểm tra policy và điều kiện"]
  G --> H
  H --> I{"Được chấp thuận?"}
  I -- "Không" --> J["REJECTED / DENIED; ghi kết quả"]
  I -- "Có" --> K["Áp nhãn theo revision hiện tại"]
  K --> L{"Transaction thành công?"}
  L -- "Không" --> M["FAILED / CONFLICT; giữ nhãn cũ"]
  M --> E
  L -- "Có" --> N["APPLIED + event nhất quán"]
  N --> O["Thông báo lineage/downstream, kiểm chứng"]
  O --> P["Theo dõi audit, điều kiện, retention và tái review"]
```

### Phân tách nhiệm vụ

Ví dụ một nhân viên cần dùng báo cáo để trình bày cho đối tác nên yêu cầu tạo **bản redaction hoặc aggregate**, không tự sửa nhãn bản gốc từ `RESTRICTED` xuống `PUBLIC`. Người đề xuất mô tả mục đích, data owner xác nhận nội dung, privacy/security đánh giá điều kiện khi liên quan và người có thẩm quyền phê duyệt quyết định trên **bản output cụ thể**.

Không cần áp quy tắc “hai người duyệt mọi thao tác” nếu tổ chức có thiết kế dựa trên rủi ro; nhưng **trường hợp hạ nhãn nhạy cảm và ngoại lệ quyền** cần đường phê duyệt, chứng cứ và kiểm soát xung đột lợi ích rõ. Người có vai trò kỹ thuật admin không mặc định được tự phê duyệt hạ nhãn.

### Trạng thái review so với trạng thái áp dụng

| Trạng thái | Ý nghĩa | Hệ quả |
| --- | --- | --- |
| `DRAFT` | Yêu cầu mới tạo | Nhãn hiện tại chưa đổi |
| `SUBMITTED` | Gửi để đánh giá | Cần lưu actor và scope đề xuất |
| `NEEDS_INFORMATION` | Thiếu bằng chứng | Không nới quyền bằng giả định |
| `UNDER_REVIEW` | Reviewer đang xem | Hạn chế theo nhãn/policy đang có |
| `APPROVED` | Thay đổi được cho phép theo scope | **Chưa có nghĩa** đã ghi nhãn thành công |
| `REJECTED` | Yêu cầu bị từ chối | Không áp nhãn đề xuất |
| `APPLIED` | State trong nguồn có thẩm quyền đã cập nhật | Ghi result revision và downstream status |
| `FAILED` / `CONFLICT` | Không thể áp đúng phiên bản | Giữ trạng thái thực tế, xử lý lại có review khi cần |
| `SUPERSEDED` | Yêu cầu/approval cũ bị thay thế | Không áp quyết định lỗi thời |

Cần tránh **đồng nhất `APPROVED` với `APPLIED`**, và tránh hiển thị “đã đồng bộ tất cả” khi chỉ vừa cập nhật nhãn ở data catalog.

## 7. Ví dụ hồ sơ sự kiện audit bằng YAML

Ví dụ sau là **dữ liệu giả lập** phục vụ thiết kế. Không có số định danh, token, ảnh hồ sơ hoặc thông tin cá nhân thật; các ID, role và policy không đại diện cho sản phẩm hay quy định pháp lý cụ thể.

```yaml
event_id: EVT-LABEL-CHANGE-EXAMPLE-001
event_type: LABEL_CHANGE_APPLIED
schema_version: 1
occurred_at: "2026-11-30T10:15:42+07:00"
recorded_at: "2026-11-30T10:15:43+07:00"

actor:
  actor_ref: USER-EXAMPLE-REVIEWER-04
  actor_type: human
  role_at_time: authorized-data-steward
  acting_on_behalf_of: null

target:
  asset_id: ASSET-SUPPORT-REPORT-001
  asset_type: exported_report
  field_scope: "all"
  tenant_id: TENANT-EXAMPLE-A
  source_version: 7

change:
  old:
    confidentiality_level: RESTRICTED
    compartments: [CUSTOMER-SUPPORT]
    review_status: APPROVED
  new:
    confidentiality_level: CONFIDENTIAL
    compartments: [CUSTOMER-SUPPORT]
    review_status: APPROVED
  classification_scheme_version: "CLASSIFICATION-V2"
  expected_revision: 11
  result_revision: 12

decision:
  processing_activity_id: ACT-SUPPORT-WEEKLY-REPORT
  purpose_ref: "approved-internal-summary"
  reason_code: VERIFIED_REDACTION_AND_AGGREGATION
  review_id: REVIEW-EXAMPLE-2026-014
  approval_state: APPROVED
  approver_ref: USER-EXAMPLE-APPROVER-02
  evidence_ref: EVIDENCE-REDACTION-TEST-2026-014
  policy_version: "LABEL-CHANGE-POLICY-V4"
  policy_decision: ALLOW

execution:
  outcome: APPLIED
  request_id: REQ-EXAMPLE-778
  correlation_id: CORR-EXAMPLE-778
  producer_service: classification-service
  environment: production
  downstream_reconciliation: PENDING

integrity:
  previous_event_ref: EVT-LABEL-CHANGE-EXAMPLE-000
  integrity_evidence_ref: AUDIT-STORE-RECORD-EXAMPLE-01

privacy:
  raw_data_payload_in_audit: false
  retention_policy_ref: AUDIT-RECORD-RETENTION
```

**Quan trọng:** `approval_state: APPROVED` trong hồ sơ mẫu chỉ là thông tin minh họa; phải liên kết review và bằng chứng tồn tại thật, được xác minh. `downstream_reconciliation: PENDING` nghĩa là **chưa khẳng định toàn bộ bản dẫn xuất đã cập nhật**. Khi audit event được ghi, không tự coi log đã bất biến hoặc chống sửa thành công chỉ vì có trường `integrity_evidence_ref`.

### Hồ sơ yêu cầu bị từ chối

```yaml
event_id: EVT-LABEL-CHANGE-DENIED-EXAMPLE
event_type: LABEL_DOWNGRADE_REQUESTED
target:
  asset_id: ASSET-IDENTITY-DOCUMENT-EXAMPLE
  field_scope: "all"
change:
  old_level: RESTRICTED
  requested_level: PUBLIC
decision:
  outcome: DENIED
  reason_code: MISSING_AUTHORIZATION_AND_PURPOSE_REVIEW
  policy_version: "LABEL-CHANGE-POLICY-V4"
  review_id: null
execution:
  label_state_changed: false
privacy:
  raw_data_payload_in_audit: false
```

Sự kiện bị từ chối cũng cần có **actor và timestamp trong triển khai thực tế**; mẫu rút gọn chỉ minh họa cách thể hiện kết quả `DENIED`. Event denial không phải trạng thái mới của tài sản. Nhãn thực vẫn là `RESTRICTED`.

## 8. Audit trail phải tương thích với dữ liệu và chính sách có phiên bản

Một event không thể giải thích đầy đủ nếu không biết định nghĩa nhãn tại thời điểm xảy ra. Ví dụ thang phân loại năm trước có `SENSITIVE`, năm nay được tách thành `CONFIDENTIAL` và `RESTRICTED`. Khi đọc event cũ, không thể tự áp ý nghĩa hiện tại cho mã cũ.

Cần lưu hoặc tham chiếu được:

- `classification_scheme_id` và `scheme_version` khi nhãn là một phần của hierarchy.
- `policy_version` quyết định người nào được gắn, sửa, hạ/nâng.
- `resource_version` hoặc revision của tài sản/metadata trước và sau áp dụng.
- `schema_version` của chính audit event để các chương trình đọc dữ liệu cũ.
- `transform_version` nếu nhãn mới dựa trên OCR, redaction, model output hoặc aggregation.
- `evidence_version` và phạm vi của review được phê duyệt.
- `downstream_status` nếu cần phân biệt “catalog đã cập nhật” và “tất cả nơi thực thi đã đồng bộ”.

Đừng diễn giải event theo một policy hiện tại duy nhất. Khi migration taxonomy, nên ghi **sự kiện riêng** để giải thích vì sao nhãn cũ được ánh xạ sang nhãn mới. Nếu thay đổi chỉ là rename mã hiển thị mà không đổi quyền, vẫn cần đảm bảo lịch sử có thể đọc đúng.

## 9. Thiết kế ghi bền và nhất quán

Audit cho label không nên chỉ dùng `logger.info("label changed")` rồi mong mọi bản ghi đến được nơi lưu. Lỗi có thể xảy ra giữa lúc cập nhật nhãn và lúc gửi event, hoặc khi request retry khiến có nhiều bản ghi khó hiểu.

### Kiểu thiết kế cơ bản

```mermaid
sequenceDiagram
  participant U as Người thao tác
  participant API as Classification API
  participant DB as Metadata DB
  participant O as Outbox
  participant W as Event Publisher
  participant AU as Audit Store
  participant DS as Downstream

  U->>API: Đề nghị đổi nhãn + expected revision
  API->>API: Authn/authz, purpose, approval, policy check
  API->>DB: Transaction: kiểm tra revision + đổi nhãn
  API->>O: Ghi event vào outbox cùng transaction
  DB-->>API: Commit thành công hoặc conflict
  API-->>U: Applied / conflict / denied
  W->>O: Đọc event chưa phát hành
  W->>AU: Gửi event có event_id
  AU-->>W: Xác nhận nhận bền
  W->>DS: Thông báo phiên bản nhãn mới
  DS-->>W: Trạng thái xử lý
```

Sơ đồ chỉ mô tả **ý tưởng transactional outbox**: lưu thay đổi metadata và event chờ phát trong một transaction ở cùng biên giao dịch. Outbox giúp giảm nguy cơ “đổi nhãn thành công nhưng không có dấu vết để phát”, song không tự bảo đảm đầu nhận chỉ nhận đúng một lần. Publisher có thể retry, nên Audit Store và downstream cần **deduplicate theo event ID** và quy tắc xử lý idempotent.

Nếu metadata DB và audit store nằm ở các hệ thống độc lập, **không mặc định atomicity xuyên hệ thống**. Phải thiết kế giao thức, reconciliation và theo dõi tình trạng “metadata đã đổi nhưng audit chưa nhận”, đồng thời xác định điều kiện fail-safe dựa trên mức rủi ro.

### Khi nào yêu cầu ghi audit đồng bộ?

Với hành động rủi ro cao như **hạ nhãn dẫn tới mở quyền chia sẻ**, tổ chức có thể đặt điều kiện **không cho phép thay đổi có hiệu lực nếu không có bằng chứng audit bền** theo thiết kế của hệ thống. Cách hiện thực phụ thuộc kiến trúc, độ sẵn sàng audit store và khả năng giao dịch. Với hành động khác, có thể sử dụng outbox và kiểm tra phát event trong thời hạn vận hành đã xác định.

Không chỉ ghi “commit DB thành công” rồi báo người dùng “mọi hệ thống đã đồng bộ”. Nên thể hiện trạng thái `APPLIED_TO_SOURCE`, `AUDIT_DELIVERY_PENDING` hoặc `DOWNSTREAM_PENDING` khi phù hợp để đánh giá được rủi ro.

## 10. Xử lý đồng thời, retry và bulk update

### Optimistic concurrency

Giả sử hai reviewer mở cùng tài sản ở revision 12. Reviewer A nâng nhãn do phát hiện thông tin nhạy cảm; reviewer B từ màn hình cũ đề nghị hạ nhãn. Nếu chỉ dùng thao tác update không có điều kiện, yêu cầu của B có thể **ghi đè thay đổi A** mà không nhận ra tình huống.

Giải pháp minh họa:

- Mỗi tài sản có `classification_revision`.
- Client gửi `expected_revision` lấy từ snapshot được kiểm tra.
- Server so sánh revision hiện tại và áp **compare-and-set** trong transaction.
- Nếu khác, trả `CONFLICT` và yêu cầu tải lại trạng thái, xem xét lại quyết định/approval.
- Audit ghi yêu cầu xung đột và việc trạng thái **không được thay đổi**.

Không tự retry một **hành động hạ nhãn** với revision mới mà không xem lại thẩm quyền, purpose và điều kiện, vì approval có thể chỉ áp cho trạng thái cũ.

### Idempotency và việc gửi lặp

Nếu kết nối timeout sau khi server commit, client có thể gửi lại cùng request. Dùng `operation_id`/idempotency key do server đối chiếu với actor, asset, mục tiêu và payload để trả lại kết quả trước đó thay vì tạo thêm một thay đổi. Audit store cũng nên dùng `event_id` ổn định để chống bản ghi lặp từ queue.

### Bulk update

Một nút “đổi nhãn 10.000 tài sản” cần:

1. Snapshot phạm vi đối tượng hoặc query đã được phê duyệt.
2. Số bản ghi dự kiến, nhãn/compartment/purpose cũ và mới.
3. Phê duyệt phù hợp với **rủi ro từng nhóm tài sản**, không lách review bằng bulk.
4. Batch ID, người chạy, policy version và lý do.
5. Event cho batch **và** khả năng truy vấn kết quả từng tài sản.
6. Báo cáo thành công, thất bại, conflict, đối tượng bị bỏ qua và downstream pending.
7. Cơ chế tạm dừng, rà soát hoặc khắc phục khi phát hiện sai phạm vi.

Chỉ ghi “bulk changed 10.000 labels” không giúp xác định chính xác tài sản nào đã thay đổi. Không cần đưa danh sách định danh cá nhân thô vào một audit event khổng lồ; nên lưu tham chiếu đến tập asset IDs đã bảo vệ và bản ghi theo lô được phân quyền.

## 11. Pseudocode áp nhãn có audit và kiểm soát quyền

Ví dụ sau là **mã giả Python**, mô tả nguyên tắc. Không có cơ sở dữ liệu hoặc hệ thống IAM thật và không được xem như mã production.

```python
def apply_label_change(actor, request, repo, policy, approvals, audit_outbox):
    """Apply one authorized change and record a durable outbox event."""
    if not actor.is_authenticated:
        return {"status": "DENIED"}

    with repo.transaction() as tx:
        asset = tx.get_asset_for_update(request.asset_id)

        if asset is None:
            return {"status": "NOT_FOUND"}

        if asset.revision != request.expected_revision:
            # Ghi attempted/conflict event qua kênh có kiểm soát nếu policy yêu cầu.
            return {"status": "CONFLICT", "current_revision": asset.revision}

        if not policy.can_propose_and_apply(
            actor=actor,
            asset=asset,
            action="change_label",
            requested_label=request.new_label,
            purpose=request.purpose,
            destination=request.destination,
        ):
            return {"status": "DENIED"}

        if not approvals.is_valid_for_exact_change(
            review_id=request.review_id,
            actor=actor,
            asset=asset,
            from_label=asset.label,
            to_label=request.new_label,
            purpose=request.purpose,
            policy_version=policy.version,
        ):
            return {"status": "REVIEW_REQUIRED"}

        old = asset.label
        asset.label = request.new_label
        asset.revision += 1

        event = {
            "event_id": ids.stable_event_id(request.operation_id),
            "event_type": "LABEL_CHANGE_APPLIED",
            "asset_id": asset.id,
            "old_label": old,
            "new_label": asset.label,
            "old_revision": request.expected_revision,
            "new_revision": asset.revision,
            "actor_ref": actor.audit_ref,
            "reason_code": request.reason_code,
            "review_ref": request.review_id,
            "policy_version": policy.version,
            "operation_id": request.operation_id,
            "outcome": "APPLIED",
            # Tuyệt đối không nhúng file/data payload hoặc token vào event.
        }

        tx.update(asset)
        tx.insert_outbox(event)

    return {"status": "APPLIED", "revision": asset.revision}
```

### Giới hạn và yêu cầu bổ sung khi triển khai

- Hàm kiểm tra quyền và approval phải xác minh **role, asset, action, tenant, compartment, purpose, scope, thời hạn và xung đột lợi ích**, không chỉ so tên role.
- Dấu vết `DENIED`, `CONFLICT` hoặc lỗi cần thiết kế ghi riêng nếu transaction thay nhãn không được commit. Đừng ghi một event từ transaction đã rollback rồi báo đã thay đổi.
- `ids.stable_event_id` phải dựa vào operation ID được xác thực, không cho client chiếm cùng key để làm giả tác vụ của người khác.
- Transaction outbox không tự chứng minh Audit Store đã nhận; cần monitoring và reconciliation cho quá trình phát.
- Phải chuẩn hóa `old/new label` theo classification scheme/version; nhãn không hợp lệ phải bị từ chối.
- Khi thay đổi **đồng thời nội dung tài sản**, cần quyết định scope của approval có gắn với content version/hash hay không, tránh phê duyệt bản đã được redaction nhưng áp vào file mới khác nội dung.
- Kênh khẩn cấp (*break-glass*) nếu có phải có điều kiện riêng, log đầy đủ, thời hạn và review sau sự kiện; không biến thành đường bỏ qua audit.

## 12. Bảo vệ tính toàn vẹn của audit trail

Audit là bằng chứng vận hành quan trọng và có thể chứa metadata về con người hoặc quy trình nhạy cảm. Cần bảo vệ **bí mật, toàn vẹn và sẵn sàng** của chính audit store.

| Mục tiêu | Biện pháp tham khảo | Giới hạn cần hiểu |
| --- | --- | --- |
| **Hạn chế sửa/xóa** | Append-only ở tầng ứng dụng, quyền viết riêng, WORM/immutability khi phù hợp | Không tự ngăn mọi thay đổi bởi admin có quyền hạ tầng hoặc trong giai đoạn trước lưu |
| **Phát hiện sửa** | Chuỗi hash, chữ ký/MAC, đối chiếu snapshot, chứng cứ ngoài vùng tin cậy | Hash chỉ có ý nghĩa khi bảo vệ điểm neo/khóa và tính liên tục sự kiện |
| **Kiểm soát truy cập** | Least privilege, tách người đổi nhãn với người quản trị audit | Admin cấu hình có thể cần quyền vận hành nhưng không cần đọc payload nhạy cảm |
| **Mã hóa** | Bảo vệ lúc lưu/truyền, quản trị khóa, rotation thích hợp | Mã hóa không chứng minh ai sửa log hay tính đầy đủ của sự kiện |
| **Đồng bộ thời gian** | Clock sync, sequence/revision/event timestamp | Vẫn cần xử lý lệch thời gian, retry và sự kiện đến không đúng thứ tự |
| **Độ tin cậy thu thập** | Transactional outbox, queue durability, idempotency, reconciliation | Queue có thể trễ hoặc lỗi; cần quan sát delivery lag và sự kiện mất |
| **Bằng chứng ngoài hệ** | Bản ghi kiểm tra tính toàn vẹn định kỳ, phân quyền độc lập | Không nên tự tuyên bố “không thể sửa” khi chưa kiểm chứng mô hình tin cậy |
| **Khôi phục** | Backup có kiểm soát, restore test, xác minh chain/event count | Restore audit store phải giữ sự kiện mới và không mở cửa ghi sửa |

### Hash chain minh họa

Một cách hỗ trợ **tamper-evidence** là liên kết event theo thứ tự trong một stream:

```text
event_hash_i = HASH(
    canonical(event_id, asset_id, old, new, actor_ref,
              policy_version, outcome, sequence_i)
    + previous_event_hash
)

event_1 --> event_2 --> event_3 --> ...
```

Nếu một event cũ bị sửa nhưng chuỗi hash được lưu và kiểm tra đúng, sự thay đổi có thể bị phát hiện. Tuy nhiên, một attacker có quyền thay toàn bộ chuỗi và **điểm neo (anchor)** có thể tính lại hash; vì vậy cần xem xét **khóa HMAC/chữ ký, anchor độc lập, quản trị khóa và giám sát việc thiếu event**. Hash chain **không tự đảm bảo tính đầy đủ** nếu một sự kiện chưa từng được ghi hoặc đã bị chặn trước khi tới store.

Không đưa raw secret hoặc dữ liệu cá nhân vào canonical payload chỉ để tính hash. Audit có thể dùng metadata đã kiểm soát; nếu cần chứng minh nội dung của tài liệu, có thể lưu tham chiếu/digest phù hợp với chính sách và bảo vệ nguy cơ suy luận qua fingerprint.

## 13. Privacy của audit: lưu đủ nhưng không quá mức

Audit nhằm quản trị dữ liệu nhưng bản thân nó cũng **là dữ liệu cần quản trị**. Nó có thể chứa actor ID, IP, lịch sử quyết định, asset ID, tên field và liên kết đến hồ sơ cá nhân; trong một số ngữ cảnh, các trường đó có thể liên quan đến con người, hành vi công việc hoặc dữ liệu khách hàng.

Nguyên tắc minimization:

- Ghi **ID có kiểm soát** thay vì họ tên, email hoặc số định danh trực tiếp khi đủ dùng.
- Chỉ lưu `reason_code` và link tới hồ sơ review phân quyền; không sao chép ảnh, PDF, OCR, raw prompt hay toàn bộ hội thoại.
- Ghi old/new **label**, không ghi old/new **field value**.
- Với tài sản có tên file nhạy cảm (ví dụ chứa họ tên), dùng `asset_id` thay vì path raw khi có thể.
- Giới hạn `IP address` hoặc device details khi không cần cho trách nhiệm giải trình và điều tra.
- Tách **audit evidence** khỏi nội dung dữ liệu thật; liên kết bằng tham chiếu có hạn chế quyền.
- Định nghĩa retention, điều kiện xóa hoặc hạn chế truy cập audit theo chính sách/ nghĩa vụ áp dụng, không tự giữ vĩnh viễn vì “dùng làm bằng chứng”.
- Hạn chế việc xuất audit ra monitoring hoặc công cụ analytics; đánh giá vendor/processor khi có.

### Retention của audit khác retention của nguồn

Audit có thể cần giữ để giải thích quyết định trong thời gian quy định, nhưng **không suy trực tiếp** từ nhãn `RESTRICTED` của tài sản, cũng không tự phải xóa cùng lúc với file gốc. Cần căn cứ mục đích và nghĩa vụ áp dụng, xác định mức chi tiết nào còn cần giữ, có thể giảm hoặc ẩn danh hóa trường nào, ai được quyền xem, và khi nào xử lý kết thúc.

Khi có yêu cầu xóa hoặc thay đổi quyền của chủ thể dữ liệu, cần đánh giá **mối liên hệ giữa audit, dữ liệu gốc, nghĩa vụ chứng minh và quyền cá nhân** theo quy định áp dụng. Không tùy tiện sửa/xóa lịch sử cho đẹp; cũng không dùng lý do “audit” để giữ mọi thông tin cá nhân không cần thiết.

## 14. Từ thay đổi nhãn đến lineage và các bản dẫn xuất

Một thao tác đổi nhãn thủ công trên file nguồn có thể ảnh hưởng những tài sản sinh ra từ file đó:

```mermaid
flowchart LR
  SRC["File/tài sản nguồn"] --> LABEL["Đổi nhãn có audit"]
  LABEL --> CATALOG["Catalog: revision mới"]
  CATALOG --> MAP["Data lineage / impact graph"]
  MAP --> OCR["OCR text / preview"]
  MAP --> SEARCH["Chunk, embedding, search index"]
  MAP --> REPORT["Báo cáo / BI / export"]
  MAP --> CACHE["Cache, summary, AI output"]
  MAP --> COPIES["Log, backup, processor copies"]
  OCR --> CHECK["Đánh giá lại nhãn, quyền và purpose"]
  SEARCH --> CHECK
  REPORT --> CHECK
  CACHE --> CHECK
  COPIES --> CHECK
  CHECK --> STATUS["Ghi trạng thái đồng bộ và bằng chứng"]
```

**Không giả định đổi nhãn nguồn có nghĩa mọi dẫn xuất sẽ luôn dùng đúng nhãn mới ngay lập tức.** Cần xác định:

- Dẫn xuất nào vẫn giữ nguyên nội dung nhạy cảm (OCR, dịch, bản scan, chunk).
- Dẫn xuất nào có **mục đích và đánh giá riêng** (ví dụ báo cáo tổng hợp đã được duyệt).
- Những nơi nào lưu snapshot hoặc kết quả cũ (BI export, signed URL, cache, backup, vendor).
- Ai chịu trách nhiệm cập nhật ACL/label khi nguồn được nâng, hạ, thu hồi quyền hoặc xóa.
- Khoảng chờ nào chấp nhận được và thao tác nào phải bị chặn trong lúc downstream pending.
- Event nào chứng minh từng hệ đã xử lý hoặc thất bại khi áp chính sách mới.

Một sự kiện `LABEL_CHANGE_APPLIED` có thể sinh việc `PROPAGATION_REQUESTED` tới downstream. Khi mỗi hệ xác nhận, nên lưu `PROPAGATION_ACKNOWLEDGED` hoặc trạng thái tương đương; khi lỗi hoặc quá thời hạn, cảnh báo và áp cơ chế hạn chế phù hợp. **Không biến audit chính thành kho chứa toàn bộ payload job.**

### Khi nguồn được hạ nhãn

Không được tự động hạ nhãn tất cả dẫn xuất. Một báo cáo được redaction có thể ít nhạy cảm nhưng OCR text vẫn chứa dữ liệu nguồn; ngược lại, một phép JOIN hoặc AI inference có thể tạo đầu ra nhạy cảm hơn. Quyết định cấp nhãn từng output cần đánh giá nội dung, purpose, tenant và khả năng tái định danh, với lịch sử riêng.

## 15. Kết nối audit với policy engine và điểm xuất dữ liệu

Audit nhãn chỉ có ý nghĩa vận hành khi **policy enforcement** thực sự tham chiếu nhãn mới ở các điểm nhạy cảm.

| Điểm thực thi | Rủi ro khi dùng nhãn cũ | Kiểm soát cần đánh giá |
| --- | --- | --- |
| API/GraphQL | Trả trường `RESTRICTED` theo policy `INTERNAL` | Lấy metadata có thẩm quyền, kiểm tra field/resource/action |
| Object download | Signed URL còn hợp lệ sau nâng nhãn | TTL ngắn theo rủi ro, revocation/reauthorization khi khả thi |
| CSV/PDF export | Bản export đã phát hành có scope quá rộng | Ghi output asset/version và người nhận, kiểm tra redaction |
| Event/webhook | Consumer nhận field mới nhạy cảm hơn | Contract/field allowlist và destination policy |
| Data warehouse | Bảng curated/index dùng nhãn stale | Lineage, reclassification và quyền BI |
| Log/monitoring | Debug ghi raw dữ liệu sau nhãn mới | Sanitizer tại nguồn, kiểm tra collector |
| Backup/restore | Snapshot phục hồi nhãn/ACL cũ | Reconcile quyết định hiện tại trước khi phục vụ |
| Test/staging | Bản production bị hạ nhãn theo môi trường | Không tự coi staging an toàn; dùng synthetic khi phù hợp |
| OCR/AI/RAG | Chunk/summary không còn đúng ACL | Reindex/invalidate và filter quyền trước prompt |
| Processor/subprocessor | Bên nhận tiếp tục xử lý theo scope cũ | Rà soát hợp đồng, purpose, vùng xử lý và hạn chế/xóa khi cần |

**Nhãn không tự cho phép mục đích mới.** Kể cả sau khi hạ nhãn bằng thủ tục hợp lệ, bên nhận vẫn phải có quyền theo hành động, tenant, compartment, purpose và điều kiện chia sẻ. Một review hạ nhãn có thể chỉ áp cho **bản export cụ thể**, không phải tất cả cách tái sử dụng dữ liệu.

## 16. Kiểm soát hành vi bất thường bằng audit

Audit trail cho phép phát hiện các mẫu đáng chú ý mà một event đơn lẻ có thể không thể hiện rủi ro.

### Dấu hiệu nên cân nhắc giám sát

- Một actor **liên tục hạ nhãn** ngay trước khi xuất dữ liệu.
- Nhiều tài sản từ `RESTRICTED` chuyển thành `PUBLIC` trong thời gian ngắn.
- Một người tự **đề nghị và phê duyệt** cùng thay đổi dù policy yêu cầu tách nhiệm vụ.
- Thay compartment/tenant làm tăng phạm vi người nhận nhưng không có review tương ứng.
- Đổi nhãn trong giờ hoặc môi trường bất thường, từ tài khoản ít khi dùng.
- Tỷ lệ `DENIED`/`CONFLICT` tăng hoặc nhiều lần thử chuyển nhãn liên tiếp.
- Bulk job thay đổi ngoài snapshot/phạm vi đã được phê duyệt.
- Catalog đổi nhãn nhưng **không có audit event**, hoặc audit có event `APPLIED` nhưng state không khớp.
- Downstream không xác nhận nâng nhãn và vẫn phục vụ dữ liệu ngoài quyền.
- Luồng `break-glass` được sử dụng lặp lại mà không có post-review.

Không kết luận actor gian lận chỉ từ một dấu hiệu. Các tín hiệu cần được **đối chiếu ngữ cảnh, lịch trực, ticket thay đổi, phiên bản policy và điều kiện nghiệp vụ**, đồng thời quản lý quyền riêng tư của nhân viên trong quá trình giám sát theo chính sách và quy định áp dụng.

### Ma trận cảnh báo minh họa

| Rule | Tín hiệu | Ưu tiên xử lý gợi ý |
| --- | --- | --- |
| `DOWNGRADE_WITHOUT_REVIEW` | Hạ nhãn rủi ro cao không có approval hợp lệ | Hạn chế/điều tra ngay theo chính sách |
| `RAPID_BULK_RELABEL` | Khối lượng lớn trong cửa sổ ngắn | Xác minh batch, owner, phạm vi |
| `SELF_APPROVAL_CONFLICT` | Đề xuất và phê duyệt bởi cùng actor khi bị cấm | Chặn/đưa đánh giá lại |
| `MISSING_AUDIT_EVENT` | State revision tăng nhưng audit/outbox không đối ứng | Reconcile và kiểm tra tính toàn vẹn |
| `STALE_DOWNSTREAM_POLICY` | Nhãn đã nâng nhưng search/BI còn quyền cũ | Giới hạn điểm xuất, xử lý propagation |
| `BREAK_GLASS_NO_REVIEW` | Dùng ngoại lệ nhưng quá hạn hậu kiểm | Chuyển cấp tới người giám sát |
| `LABEL_TAXONOMY_DRIFT` | Dịch vụ dùng phiên bản hierarchy cũ | Migration/config review và test |

Không nên đặt số ngưỡng tùy tiện cho mọi tổ chức. Cần hiệu chỉnh theo quy mô, loại tài sản, mức rủi ro và tỷ lệ cảnh báo sai; giám sát phải đi cùng đường phản ứng thực tế.

## 17. Đối soát audit với trạng thái thực tế

Một hệ thống có thể có audit event đầy đủ nhưng metadata state bị cập nhật ngoài API. Ngược lại, state đúng nhưng event bị mất do queue lỗi. Vì vậy, cần **reconciliation** định kỳ hoặc theo sự kiện.

Các bước minh họa:

1. Lấy danh sách asset và `classification_revision` từ nguồn metadata có thẩm quyền, trong phạm vi đọc được phép.
2. Tìm event `LABEL_CHANGE_APPLIED` tương ứng cho từng revision; kiểm tra old/new label và scope.
3. Đối chiếu event với decision/review/approval theo policy version tại thời điểm áp dụng.
4. Xác minh không có lỗ hổng sequence, event duplicate chưa deduplicate hoặc event được ghi sau một lần rollback.
5. Kiểm tra đối tượng downstream áp nhãn/policy đúng version và ghi trạng thái pending/failure.
6. Lưu **kết quả đối soát và sai lệch** dưới dạng metadata, không cần sao chép raw dữ liệu nguồn.
7. Chuyển bất thường đến owner/security/privacy theo mức rủi ro, ghi việc khắc phục và retest.

### Dựng lại lịch sử

Nếu dùng event sourcing để xác định nhãn hiện tại, cần bắt đầu từ snapshot/historical baseline đáng tin cậy rồi áp các event `APPLIED` đúng thứ tự và version. Các event `PROPOSED` hoặc `REJECTED` **không** làm đổi state. Những event cũ có schema/taxonomy khác phải được diễn giải theo version.

Nếu audit chỉ là hệ thống ghi bằng chứng ngoài luồng, **không mặc định** event log là nguồn chân lý chính; cần định nghĩa rõ mối quan hệ giữa catalog, event store và security logs. Dựng lại sai thứ tự hoặc áp một event denied như thay đổi thành công có thể tạo phân loại sai nghiêm trọng.

## 18. Quy trình xử lý thao tác label không hợp lệ

Một trường hợp: audit phát hiện nhân viên đã hạ nhãn tài liệu chứa dữ liệu định danh từ `RESTRICTED` xuống `INTERNAL` mà không có approval. Sau đó hệ thống export đã gửi bản nguyên vẹn tới một processor không được duyệt.

Hành động cần có thể gồm:

1. **Xác minh hiện trạng:** asset ID, revision, old/new scope, review/policy, quyền actor và những event liên quan.
2. **Giới hạn rủi ro đang diễn ra:** chặn export, thu hồi link/credential khi phù hợp, tạm dừng job hoặc nâng nhãn trở lại bằng **quy trình sửa có audit riêng**; không xóa lịch sử cũ.
3. **Xác định phạm vi phơi lộ:** truy vết access/export logs, API, queue, file, processor/subprocessor, BI, log và cache; không tạo thêm bản sao raw để điều tra.
4. **Phối hợp đúng vai trò:** data owner, business owner, security, privacy/legal và nhà cung cấp khi cần để xác định nghĩa vụ, biện pháp xử lý và yêu cầu thông báo theo pháp luật áp dụng.
5. **Khắc phục dữ liệu dẫn xuất:** reclassify/reindex, giới hạn người nhận, xử lý bản xuất hoặc dữ liệu đã truyền trong phạm vi có thể, xác minh retention/xóa.
6. **Xử lý nguyên nhân:** quyền đề nghị/duyệt thiếu chặt, thiếu compare-and-set, policy mismatch, đồng bộ nhãn chậm hoặc thiếu cảnh báo.
7. **Ghi bằng chứng và kiểm thử lại:** lưu event khắc phục, người có thẩm quyền, kết quả hạn chế đường dữ liệu và test chặn tái diễn.
8. **Đóng với sự thật kiểm chứng:** nếu còn bản backup/processor ngoài khả năng thu hồi tức thì, ghi rõ hạn chế, quyền và kế hoạch xử lý; không khẳng định “đã xóa mọi bản”.

Nếu có dấu hiệu gian lận, lạm dụng nội bộ hay sự cố dữ liệu cá nhân, áp dụng quy trình điều tra và nghĩa vụ thích hợp; bài học này **không thay thế đánh giá pháp lý** hoặc quyền quyết định của chức năng được ủy quyền.

## 19. Kiểm thử audit thao tác label

Cần kiểm thử cả trường hợp **thành công hợp lệ**, **bị chặn** và **sự cố một phần**, đồng thời xác minh audit không tạo rò rỉ mới.

| Kịch bản | Kết quả kỳ vọng |
| --- | --- |
| Data steward đủ quyền gắn nhãn lần đầu | Nhãn được áp, audit có actor, asset, revision, reason, result |
| Reviewer phê duyệt hạ nhãn bản redaction đã kiểm chứng | Chỉ bản output/version được hạ; evidence và approver có trong audit |
| Người đề nghị tự duyệt khi policy yêu cầu tách nhiệm vụ | `DENY`/`REVIEW`; không thay state, có attempted-change record |
| Người có quyền xem masked cố hạ nhãn file nguồn | `DENY` vì không có quyền change label |
| API client gửi `tenant_id`/`classification` giả | Server dùng metadata có thẩm quyền, từ chối bypass |
| Hai reviewer sửa cùng revision theo hai hướng khác nhau | Chỉ thay đổi hợp lệ đầu tiên commit; bên sau nhận `CONFLICT` |
| Request timeout rồi retry cùng operation ID | Không ghi thay đổi trùng; audit và state idempotent |
| Review được duyệt nhưng transaction DB thất bại | Không ghi event `APPLIED` sai, audit phản ánh trạng thái thất bại |
| Metadata commit nhưng Audit Store tạm không nhận | Event còn ở outbox, monitoring phát hiện lag, xử lý theo policy |
| Publisher gửi cùng event nhiều lần | Audit Store deduplicate theo event ID, giữ bằng chứng delivery |
| Batch 500 tài sản có 3 conflict | Báo batch và kết quả từng asset; không báo thành công toàn bộ |
| Nâng nhãn nguồn nhưng RAG chunk vẫn trả theo ACL cũ | Cảnh báo propagation, chặn hoặc hạn chế retrieval sai quyền |
| Đổi nhãn khác compartment nhưng rank bằng nhau | Trigger review quyền chia sẻ, không coi là “không đổi” |
| File PDF đã redaction nhưng text layer còn định danh | Test hạ nhãn thất bại; không áp approval |
| Đổi scheme version làm đổi ý nghĩa nhãn | Event migration có lý do và mapping; lịch sử đọc đúng version |
| Actor sửa nội dung audit cũ | Kiểm soát bất biến/tamper-evidence phát hiện theo mô hình tin cậy |
| Audit log chứa token hoặc tên file chứa PII | Sanitizer/contract test phát hiện; không ghi raw giá trị |
| Khôi phục snapshot cũ của catalog | Reconcile version/audit, không phục vụ với quyền cũ trái chính sách |
| Processor nhận file đã hạ nhãn cho mục đích chưa duyệt | `DENY/REVIEW` ở egress, không chỉ dựa label |
| Hết retention của audit record | Xử lý theo chính sách riêng, giữ bằng chứng cần thiết và ghi trạng thái |

### Bộ assertion tối thiểu

```text
Khi APPROVED + APPLIED:
  - state.revision tăng đúng một lần
  - old_label/new_label khớp transaction
  - event có event_id và approval_ref hợp lệ
  - audit không chứa raw data payload
  - downstream status được theo dõi

Khi DENIED / REJECTED / CONFLICT:
  - state giữ nguyên
  - kết quả không bị ghi thành LABEL_CHANGE_APPLIED
  - attempted-change event hoặc security decision được ghi theo policy

Khi hạ nhãn:
  - evidence áp đúng output version và scope
  - người phê duyệt có thẩm quyền, tách nhiệm vụ khi policy yêu cầu
  - egress/purpose/tenant vẫn được kiểm tra độc lập
```

### Chỉ số kiểm soát

- Tỷ lệ thay đổi nhãn **có đủ audit event**, owner, reason và policy version.
- Tỷ lệ hạ nhãn có review/evidence theo đúng phạm vi.
- Số lần tự duyệt, thao tác denied, conflict và bypass.
- Số state revision không đối ứng với event `APPLIED`.
- Độ trễ phát outbox và độ trễ áp chính sách ở downstream.
- Tỷ lệ xử lý thành công theo batch và tỷ lệ retry/dedup.
- Tỷ lệ audit không chứa payload nhạy cảm; số sự kiện lộ token/PII cần khắc phục.
- Tỷ lệ tài sản dẫn xuất có thể truy vết nhãn nguồn/version.
- Số cảnh báo hạ nhãn bất thường được xử lý, false-positive và thời gian khắc phục.

Các chỉ số là **tín hiệu quản trị**, không tự chứng minh mọi quyết định đúng hoặc đáp ứng mọi yêu cầu pháp lý. Cần kiểm tra mẫu sự kiện, quyền và tính đầy đủ theo phạm vi thực tế.

## 20. Những lỗi thiết kế thường gặp

1. **Chỉ lưu nhãn hiện tại:** không có old/new, actor, lý do, approval và revision để truy vết.
2. **Dùng log ứng dụng có thể mất thay cho audit bền:** ghi `logger.info` nhưng không có transaction/outbox, reconciliation hoặc chống sửa theo rủi ro.
3. **Đồng nhất `APPROVED` với `APPLIED`:** người dùng tưởng đã cập nhật nhãn dù transaction lỗi hoặc downstream pending.
4. **Ghi raw tài liệu vào audit:** tạo kho bản sao nhạy cảm không cần thiết.
5. **Không lưu scheme/policy version:** lịch sử không thể diễn giải sau khi đổi tên hoặc trật tự label.
6. **Chỉ ghi level, bỏ compartment/tenant:** phát sinh thay đổi phạm vi chia sẻ mà audit không thể phát hiện.
7. **Cho người đề nghị tự duyệt mọi downgrade:** thiếu kiểm soát xung đột lợi ích.
8. **Đổi nhãn từ UI mà bypass API:** cập nhật catalog trực tiếp hoặc sửa DB không có cùng chính sách và event.
9. **Bỏ qua concurrency:** một reviewer dùng form cũ vô tình ghi đè quyết định nâng nhãn mới nhất.
10. **Không ghi kết quả denied/conflict:** bỏ sót dấu hiệu thử thay đổi trái phép hoặc lỗi phân quyền.
11. **Không theo dõi batch từng asset:** không xác định được phần nào đã thực sự thay đổi.
12. **Không xác minh event delivery:** metadata đổi xong nhưng Audit Store thiếu sự kiện.
13. **Nghĩ hash chain là bất biến tuyệt đối:** không bảo vệ anchor/khóa hoặc không phát hiện sự kiện chưa được ghi.
14. **Không nối data lineage:** đổi nhãn nguồn nhưng OCR, RAG, BI, cache và export vẫn dùng quyền cũ.
15. **Dùng nhãn để quyết định retention:** giữ/xóa dữ liệu theo rank thay vì mục đích và nghĩa vụ.
16. **Không bảo vệ audit store:** quyền admin rộng, export audit ra vendor và giữ vô hạn ID nhân viên/khách hàng.
17. **Cho phép downgrade để đáp ứng giới hạn hệ thống đích:** đúng giải pháp thường là lọc trường, redaction và phê duyệt bản xuất.
18. **Không đánh giá lại sau restore:** snapshot phục hồi nhãn cũ gây lộ hoặc từ chối sai.
19. **Coi nhãn là quyền chia sẻ hoàn chỉnh:** một tài sản `INTERNAL` vẫn phải xét tenant, nhiệm vụ, purpose và người nhận.
20. **Không kiểm thử các đường lỗi:** mọi thứ có vẻ đúng ở happy path nhưng retry, timeout hoặc queue lag làm mất dấu vết.

## 21. Bài thực hành tổng hợp

Một nền tảng hỗ trợ khách hàng có các tài sản:

- **A — Ảnh giấy tờ khách hàng:** được phân loại `RESTRICTED` phục vụ xác minh yêu cầu nhạy cảm.
- **B — OCR text:** sinh từ A; được lưu ở dịch vụ bên xử lý bên ngoài, có thể chứa số định danh.
- **C — `verification_status`:** kết quả xác minh dùng cho ticket.
- **D — Báo cáo tuần:** được tạo từ dữ liệu ticket, có số lượng theo đội và bộ lọc theo khách hàng.
- **E — RAG index:** chứa chunk/embedding từ ticket, chưa có đầy đủ ACL.
- **F — Audit Store:** ghi đổi label nhưng hiện lưu cả tên file, email actor và đôi lúc raw JSON response.

Một nhân viên muốn hạ nhãn A từ `RESTRICTED` xuống `INTERNAL` để chia sẻ với đối tác. Một data steward khác đề nghị tạo **bản report redaction** từ D để giảm thông tin. Trong lúc đó, người quản trị database đổi trực tiếp nhãn A mà không đi qua service, và RAG index vẫn có quyền cũ.

### Nhiệm vụ

1. Chỉ ra rủi ro của việc hạ nhãn A, và giải thích **vì sao quyền đọc hồ sơ hoặc clearance cao không cấp quyền tự hạ nhãn**.
2. Thiết kế ít nhất hai quy trình riêng: **hạ nhãn bản xuất D sau kiểm chứng** và **nâng/khôi phục nhãn A bị sửa sai**.
3. Nêu các event phải xuất hiện cho từng quy trình; phân biệt yêu cầu, quyết định, applied, denied và downstream acknowledgment.
4. Định nghĩa event schema tối thiểu: asset/ref, actor, old/new label và scope, revision, policy version, approval/evidence, purpose, outcome, timestamp và correlation.
5. Đề xuất cách phát hiện thay đổi A trực tiếp trong database khi thiếu audit; mô tả reconciliation và bước khắc phục.
6. Chỉ ra tác động tới B, C, D, E, F và các backup/processor copies. Loại dữ liệu nào không nên đưa vào audit?
7. Viết ba test dương, bốn test âm và một test sự cố delivery/restore.

### Gợi ý đáp án

| Tình huống | Hướng quyết định | Audit/evidence cần có |
| --- | --- | --- |
| Hạ nhãn file gốc A để dễ chia sẻ | Không tự cho phép; cân nhắc **bản xuất tối thiểu** nếu phù hợp mục đích/bên nhận | `LABEL_DOWNGRADE_REQUESTED` và quyết định `DENIED` hoặc `REVIEW_REQUIRED`, không đổi A nếu chưa được phép |
| Hạ nhãn bản redaction D | Có thể xem xét khi đã loại thông tin và kiểm tra khả năng suy luận | ID và version của bản D đã biến đổi, redaction test, approval, event `APPLIED` |
| Khôi phục A sau sửa DB trái quy trình | Hạn chế điểm xuất, điều tra, áp nhãn đúng qua đường được kiểm soát | Event khắc phục, old/new state, review/incident ref, policy và actor |
| B — OCR text | Có thể giữ dữ liệu định danh tương tự A | Reclassify/đánh giá quyền và processor, ghi propagation status |
| C — Trạng thái | Có thể ít thông tin hơn A nhưng vẫn có purpose/quyền riêng | Đánh giá phạm vi bản output, không tự hạ/nâng theo A |
| E — RAG index | Chunk chưa có ACL là rủi ro | Hạn chế retrieval, gắn source, tenant, label, policy và version |
| F — Audit Store | Lưu raw JSON/email gây phơi lộ dữ liệu | Sanitization, giảm trường, phân quyền, retention và xử lý log đã tồn tại |

**Test dương:** người có thẩm quyền gắn/nâng nhãn đúng revision và có event đầy đủ; bản redaction D được duyệt đúng version, chia sẻ đúng người nhận/purpose; người hỗ trợ được phân công xem dữ liệu masked theo policy mà không tải A gốc.

**Test âm:** người có quyền xem A cố hạ nhãn; người đề nghị tự duyệt khi bị cấm; account tenant khác thay nhãn; API dùng stale revision phải trả `CONFLICT`, không ghi đè quyết định mới. **Test sự cố:** metadata đã commit nhưng Audit Store chưa nhận event, outbox và cảnh báo phải phát hiện; khôi phục snapshot cũ phải đối chiếu lại revision và quyền hiện hành.

**Không đưa vào audit:** ảnh A, OCR text B, thông tin định danh trong nội dung file, token, raw JSON body, nội dung prompt hoặc bản scan. Chỉ giữ metadata audit tối thiểu và tham chiếu đến bằng chứng được phân quyền.

### Câu hỏi tự kiểm tra

- Một quyết định `APPROVED` nhưng chưa có `APPLIED` có chứng minh nhãn hiện tại đã thay đổi không?
- Nếu thang nhãn có compartment Alpha/Beta, hai tài sản `CONFIDENTIAL` có luôn được dùng chung không?
- Nếu cần retention riêng cho audit, có được dùng thời hạn giữ của file A làm mặc định không?
- Khi nhãn nguồn được nâng, phải kiểm tra những bản dẫn xuất và điểm xuất nào?
- Nếu hash chain hợp lệ nhưng một sự kiện bị chặn trước khi ghi, có thể kết luận lịch sử đầy đủ không?

Đáp án lần lượt: **không**; **không**; **không**; cần data lineage tới tài sản/processor/cache/log/backup và quyền; **không**, vì kiểm tra hash chưa đủ để chứng minh sự kiện không bị bỏ sót trước khi ghi.

## Ghi nhớ

**Audit thao tác label là lịch sử có thể kiểm chứng của các quyết định và hành động thay đổi phân loại dữ liệu thủ công.** Mỗi event cần ghi đúng **ai làm, trên tài sản/phạm vi nào, từ nhãn nào sang nhãn nào, vì sao, theo quyền/chính sách/phê duyệt nào, ở revision và thời điểm nào, kết quả thực sự ra sao**. Audit không được lưu raw nội dung nhạy cảm và phải được bảo vệ khỏi truy cập/sửa trái phép. Nhãn hiện tại, phê duyệt, event đã áp và trạng thái downstream cần được tách rõ. Khi đổi nhãn, cần đối chiếu lineage và áp lại kiểm soát tại API, export, OCR, RAG, log, backup, môi trường test và processor; retention và xóa luôn được quyết định theo mục đích/nghĩa vụ, không chỉ dựa vào mức nhãn.
