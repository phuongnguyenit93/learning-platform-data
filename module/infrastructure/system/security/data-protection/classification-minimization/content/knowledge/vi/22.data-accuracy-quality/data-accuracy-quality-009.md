# Correction workflow

## Mục tiêu học tập

Sau bài học, người học có thể:

- Giải thích **correction workflow** là quy trình phát hiện, xác minh, quyết định, sửa và kiểm chứng dữ liệu không chính xác hoặc không còn phù hợp với mục đích xử lý.
- Phân biệt **accuracy, validity, completeness, consistency, timeliness, uniqueness và provenance**, không đánh đồng “đúng định dạng” với “đúng sự thật”.
- Xác định **nguồn có thẩm quyền (source of truth)** và chủ sở hữu quyết định cho từng field/tài sản trước khi sửa.
- Phân biệt **correction (sửa), annotation (ghi chú/đính chính), contest/dispute (tranh chấp), retraction (thu hồi kết luận), reclassification (đổi nhãn), deletion (xóa)** và **rectification request** của người có dữ liệu liên quan.
- Thiết kế luồng **intake → xác thực và đánh giá → xác minh bằng chứng → phê duyệt → cập nhật có kiểm soát → lan truyền → đối soát → đóng yêu cầu**.
- Thực thi thay đổi an toàn với **revision/optimistic concurrency, idempotency, transactional outbox**, audit metadata và xử lý lỗi một phần.
- Quản lý sửa dữ liệu ở **API, database, cache, index, BI/ETL, event, log, backup, processor và AI/RAG** mà không tự nhân bản raw dữ liệu nhạy cảm.
- Xác định quyền theo **purpose, need-to-know, tenant, action, nhãn phân loại**, đồng thời áp dụng minimization, retention, xóa và bảo vệ bằng chứng sửa.
- Thiết kế metric, test, tình huống khắc phục sự cố và bài thực hành mô phỏng workflow hoàn chỉnh.

Bài thuộc chương **Accuracy và chất lượng** của mô-đun **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**. Trong mô-đun này, dữ liệu được kiểm kê, gắn nhãn nhạy cảm, giới hạn mục đích và phạm vi chia sẻ; hệ thống giảm thu thập, masking, retention, xóa và bảo vệ log, bản sao, dữ liệu thử nghiệm trong toàn bộ vòng đời. Correction workflow kết nối **chất lượng dữ liệu** với **trách nhiệm quản trị**: sửa sai không chỉ là cập nhật một cột mà là đảm bảo các quyết định và nơi sử dụng dữ liệu **không tiếp tục dựa trên thông tin đã biết là sai**.

## 1. Correction workflow là gì?

**Correction workflow** là quy trình có kiểm soát để **tiếp nhận một nghi vấn về độ chính xác, xác định tài sản/giá trị liên quan, kiểm tra nguồn và bằng chứng, đưa ra quyết định đúng thẩm quyền, sửa hoặc chú giải dữ liệu và kiểm tra tác động ở mọi đích dùng liên quan**.

Ví dụ, trong hệ thống hỗ trợ:

- Khách hàng thông báo **email liên lạc trong ticket bị nhập nhầm**.
- Dịch vụ OCR đọc sai một ký tự trên giấy tờ.
- Quy trình tự động gán `verification_status = VERIFIED` dù bằng chứng chưa đủ.
- Báo cáo BI vẫn hiển thị số liệu từ bản ghi bị phát hiện trùng.
- Trợ lý AI/RAG tiếp tục trích một kết luận cũ dù nguồn đã được đính chính.

Một lệnh `UPDATE support_cases SET ...` có thể sửa được database nguồn, nhưng **chưa đủ** để kết luận workflow hoàn tất: cache, search index, báo cáo, file export, processor hoặc các bản dẫn xuất vẫn có thể mang giá trị cũ.

> Correction workflow phải trả lời được: **ai đề nghị sửa điều gì, căn cứ nào được dùng, ai có quyền quyết định, điều gì đã thực sự thay đổi, những hệ thống nào đã nhận thay đổi, và phần nào vẫn chưa kiểm chứng?**

### Không phải mọi sai lệch đều có một “giá trị đúng” duy nhất

Ngày sinh từ hồ sơ nguồn có thể đối chiếu bằng chứng nhất định; một ý kiến, lời khai, đánh giá rủi ro hay nội dung hội thoại lại có thể là **thông tin theo nguồn và thời điểm**, không có một sự thật khách quan duy nhất trong hệ thống.

Vì vậy, correction workflow có thể quyết định:

- **Sửa giá trị** khi chứng cứ đủ tin cậy.
- **Bổ sung nguồn hoặc chú giải** khi dữ liệu là nhận định/tranh chấp.
- **Đánh dấu chưa xác minh** để ngăn tự động dùng làm quyết định.
- **Thu hồi một kết luận đã được tạo sai** thay vì viết đè lên chứng cứ gốc.
- **Từ chối đề nghị sửa**, ghi lý do có thể giải thích và quy trình xem xét lại.
- **Xóa hoặc giảm dữ liệu** nếu giá trị không còn cần cho mục đích hợp lệ, theo chính sách áp dụng.

## 2. Accuracy và các chiều chất lượng dữ liệu

**Accuracy** có thể hiểu là mức độ một dữ liệu thể hiện đúng thực tế, đối tượng hoặc sự kiện được mô tả **trong ngữ cảnh và tại thời điểm phù hợp**. Không thể kiểm tra mọi field chỉ bằng regex hoặc kiểu dữ liệu.

| Chiều chất lượng | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Accuracy** | Giá trị phản ánh đúng đối tượng/sự kiện không? | Địa chỉ trong hồ sơ có đúng địa chỉ được người có thẩm quyền xác nhận? |
| **Validity** | Giá trị tuân schema, định dạng, phạm vi hợp lệ không? | `2026-02-30` là ngày không hợp lệ |
| **Completeness** | Có đủ trường cần thiết cho activity không? | Đơn hàng thiếu trạng thái cần để giao |
| **Consistency** | Các hệ/field có mâu thuẫn không? | Nguồn là `CANCELED`, cache lại ghi `ACTIVE` |
| **Timeliness/Currency** | Giá trị còn phù hợp tại thời điểm sử dụng không? | Địa chỉ giao hàng đã đổi sau khi đặt hàng |
| **Uniqueness** | Có nhiều bản ghi trùng cho cùng thực thể không? | Một yêu cầu được nhập hai lần |
| **Integrity** | Quan hệ, khóa và trạng thái có nhất quán không? | Ticket tham chiếu customer ID không tồn tại |
| **Provenance/Lineage** | Giá trị xuất phát từ đâu, đã qua xử lý nào? | OCR từ file version 3, model version M |
| **Relevance** | Dữ liệu có cần cho mục đích đang xử lý không? | Ảnh giấy tờ gốc không cần cho màn hình chỉ xem status |

**Validity ≠ accuracy.** Email `sample@example.test` có định dạng hợp lệ trong ví dụ nhưng không chứng minh đó là kênh liên hệ đúng của khách hàng. **Consistency ≠ accuracy**: hai hệ cùng lặp một giá trị sai vẫn nhất quán nhưng không đúng.

### Chất lượng không cho phép thu thập vô hạn

Không nên lý giải “cần dữ liệu chính xác” để thu thêm mọi giấy tờ, hình ảnh, vị trí hoặc định danh. Chỉ thu bằng chứng **tương xứng với giá trị cần xác minh, mức rủi ro và mục đích được duyệt**; không giữ raw evidence dài hơn nhu cầu hoặc nghĩa vụ.

## 3. Phân biệt correction với các thao tác lân cận

| Thao tác | Ý nghĩa | Điều cần chú ý |
| --- | --- | --- |
| **Correction** | Sửa một giá trị được xác định là sai | Xác minh nguồn, phạm vi, thời điểm hiệu lực và tác động |
| **Rectification request** | Yêu cầu người liên quan sửa thông tin về họ | Xác minh người yêu cầu/đại diện và xử lý theo quy định áp dụng |
| **Annotation** | Thêm giải thích, điều kiện, nguồn hoặc cảnh báo | Hữu ích với hồ sơ có diễn giải/phát biểu đang tranh chấp |
| **Dispute/contest** | Đánh dấu thông tin đang bị thách thức | Có thể cần hạn chế dùng để quyết định khi chưa giải quyết |
| **Retraction** | Thu hồi một kết luận/công bố không còn hợp lệ | Không xóa sạch chứng cứ lịch sử khi vẫn cần cho đối soát |
| **Reclassification** | Đổi nhãn bảo vệ của tài sản | Không đồng nghĩa đổi nội dung hay xác nhận tính đúng |
| **Deletion/erasure** | Xóa dữ liệu theo mục đích và điều kiện áp dụng | Không phải mọi yêu cầu sửa đều được đáp ứng bằng xóa |
| **Data enrichment** | Bổ sung thuộc tính mới từ nguồn khác | Có thể làm tăng lượng dữ liệu; cần mục đích và đánh giá riêng |
| **Normalization** | Chuẩn hóa biểu diễn | Không được tự đổi ý nghĩa hoặc nội dung được xác nhận |
| **Deduplication/merge** | Gộp các thực thể/bản ghi được xác định trùng | Rủi ro merge nhầm hai người; cần kiểm soát và phục hồi |

Ví dụ, chuẩn hóa số điện thoại sang định dạng quốc tế không chứng minh số đó thuộc về người dùng. Một model tăng confidence sau khi huấn luyện lại không tự chứng minh OCR text cũ đã sai hay đúng. Một bản ghi bị yêu cầu correction không tự động được phép chuyển nhãn từ `RESTRICTED` xuống `INTERNAL`.

### Sửa dữ liệu không đồng nghĩa thay đổi lịch sử

Một giao dịch đã có chứng từ hoặc một sự kiện kiểm toán có thể cần bảo toàn sự kiện gốc và **ghi nghiệp vụ điều chỉnh/đính chính** thay vì ghi đè. Trong các hệ thống như ledger, append-only logs hay tài liệu có giá trị chứng cứ, việc giữ lịch sử phải theo **mục đích, nghĩa vụ và quyền truy cập**, không mặc nhiên lưu cả hai giá trị mãi mãi.

## 4. Nguồn phát hiện lỗi và cách tiếp nhận

Một nghi vấn có thể đến từ:

- Người có dữ liệu liên quan, người được ủy quyền hoặc bộ phận hỗ trợ.
- Data steward hoặc business owner phát hiện sai khi đối soát.
- Schema validator, quality rules, referential integrity, duplicate detector.
- Dữ liệu đối chiếu từ hệ thống nguồn có thẩm quyền.
- OCR, parser hoặc model tự động có confidence thấp.
- Mâu thuẫn giữa database, cache, BI, search index hoặc API.
- Incident review sau một quyết định sai, export sai hoặc sai nhãn.
- Yêu cầu điều chỉnh từ processor hoặc hệ thống tích hợp theo workflow đã duyệt.

**Một tín hiệu là ứng viên, không phải bằng chứng kết luận.** Quality monitor có thể nhầm “giá trị khác thường” thành “sai”. Trước khi sửa phải xác minh đối tượng, nguồn và ý nghĩa của field.

### Intake tối thiểu

Một correction request cần có **tham chiếu**, không cần sao chép toàn bộ hồ sơ:

| Trường | Vai trò |
| --- | --- |
| `correction_request_id` | Định danh idempotent và truy vết |
| `asset_id` / `field_ref` | Xác định chính xác dữ liệu liên quan |
| `source_record_version` | Giá trị/version người đề nghị đã xem |
| `requester_ref` / `requester_type` | Người dùng, người đại diện, steward hoặc service |
| `request_channel` | Portal, support, internal review, quality alert |
| `reason_code` | Lý do chung: typo, stale, duplicate, OCR mismatch... |
| `proposed_value_ref` | Tham chiếu an toàn tới giá trị đề nghị khi cần |
| `evidence_ref` | Link tới bằng chứng đã được kiểm soát |
| `purpose_ref` | Mục đích cần chỉnh sửa, tránh mở việc tái sử dụng |
| `detected_at` / `submitted_at` | Thời gian phát hiện và tiếp nhận |
| `priority/risk` | Mức ảnh hưởng để ưu tiên xử lý |
| `correlation_id` | Liên kết workflow, API, worker và downstream |

Không đưa ảnh giấy tờ, raw số định danh, mật khẩu, bản OCR đầy đủ hay token vào **event bus chung, ticket hỗ trợ hoặc audit**. Nếu cần bằng chứng nhạy cảm, tách vào kho có quyền riêng, retention riêng và chỉ gửi tham chiếu tới người được duyệt.

## 5. Source of truth: sửa ở đâu?

Hệ thống có thể lưu cùng dữ liệu trong **form, operational DB, MDM, CRM, data warehouse, search index, cache và export**. Nếu mỗi nơi tự sửa giá trị, một luồng đồng bộ cũ có thể ghi đè kết quả mới.

Trước khi cập nhật cần biết:

1. **Field nào** được sửa và thuộc thực thể nào?
2. **Nguồn nào có thẩm quyền** cho field đó trong activity này?
3. Giá trị được tạo bởi **người dùng, nhân viên, sensor, OCR, model hay phép tính**?
4. Quy tắc ưu tiên khi hai nguồn mâu thuẫn là gì?
5. Bản ghi nguồn đã được **chốt/signed/commit** hay đang trong draft?
6. Các tài sản dẫn xuất và bên nhận nào đang dùng giá trị đó?
7. Nếu nguồn ban đầu đã sai, sửa tại **nguồn thật** hay phải ghi thêm correction event và đối soát?

### Ví dụ quyền sở hữu theo field

| Field | Nguồn có thẩm quyền ví dụ | Người quyết định | Không nên tự làm |
| --- | --- | --- | --- |
| Email liên hệ cho ticket | Hồ sơ liên hệ đã xác minh theo workflow | Account/data owner tùy chính sách | Copy từ một CSV cũ chưa đối chiếu |
| Trạng thái đơn hàng | Order lifecycle service | Order owner | Sửa trực tiếp dashboard BI |
| Kết quả xác minh | Verification workflow đã duyệt | Reviewer/verification owner | Cho agent hỗ trợ sửa để đóng ticket |
| OCR text | Output parser gắn nguồn/version | Document-processing owner | Coi confidence cao là sự thật cuối |
| `verification_status` | Quyết định cuối có kiểm chứng | Authorized reviewer | Đồng bộ ngược từ OCR text bất kỳ |
| Thống kê BI | Output được tính từ nguồn đã xác định | Analytics owner | Viết đè số báo cáo mà không sửa nguồn lỗi |
| Nhãn phân loại | Classification/governance source | Data owner theo policy | Gắn public để dễ sửa hoặc chia sẻ |

“Master data” không tự có thẩm quyền với mọi field. Có thể một CRM là nguồn liên hệ hiện tại còn hệ thống order lưu **địa chỉ giao tại thời điểm đặt hàng** như một sự kiện lịch sử. Việc người dùng đổi địa chỉ mới **không đồng nghĩa** được ghi đè chứng từ giao hàng cũ.

## 6. Quy trình correction end-to-end

Một workflow có thể chia thành các bước:

1. **Receive:** tiếp nhận yêu cầu, gắn mã, chống lặp và xác nhận đã nhận.
2. **Authenticate/authorize:** xác thực chủ thể và quyền yêu cầu/đại diện, kiểm tra tenant và scope; không hỏi quá nhiều bằng chứng.
3. **Locate:** xác định asset, field, source version và các hoạt động sử dụng.
4. **Triage:** phân loại rủi ro, ảnh hưởng tới quyết định đang chạy và mức ưu tiên.
5. **Review evidence:** đối chiếu nguồn đáng tin và tính hợp lệ của chứng cứ, ghi khi chưa đủ.
6. **Select resolution:** sửa giá trị, annotation, đánh dấu tranh chấp, thu hồi kết luận, xóa hoặc từ chối có giải thích.
7. **Approve:** người đúng thẩm quyền duyệt, tách nhiệm vụ với trường rủi ro cao khi policy yêu cầu.
8. **Apply:** cập nhật tại nguồn có thẩm quyền với revision/transaction phù hợp.
9. **Propagate:** phát sự kiện, cập nhật materialized view, cache/index, dữ liệu dẫn xuất và các đích đã chia sẻ.
10. **Verify:** đối soát phiên bản và kết quả downstream, kiểm tra không còn phục vụ giá trị cũ ngoài phạm vi được phép.
11. **Notify/close:** thông báo người yêu cầu khi thích hợp, lưu quyết định và những ngoại lệ/pending.
12. **Prevent recurrence:** sửa rule nhập liệu, parser, mapping, contract, nguồn thời gian hoặc quy trình gây sai.

### Sơ đồ xử lý

```mermaid
flowchart TD
  A["Tiếp nhận correction request"] --> B["Xác minh người yêu cầu, tenant, scope"]
  B --> C{"Yêu cầu hợp lệ và xác định được tài sản?"}
  C -- "Không" --> X["DENIED / NEEDS_INFORMATION; ghi outcome an toàn"]
  C -- "Có" --> D["Triage tác động và kiểm tra source-of-truth"]
  D --> E["Đối chiếu bằng chứng/provenance/version"]
  E --> F{"Đủ chứng cứ để quyết định?"}
  F -- "Chưa" --> G["DISPUTED / NEEDS_INFORMATION; hạn chế dùng nếu cần"]
  G --> E
  F -- "Có" --> H["Chọn sửa / chú giải / thu hồi / xóa / từ chối"]
  H --> I{"Thẩm quyền và policy được đáp ứng?"}
  I -- "Không" --> J["REJECTED / REVIEW_REQUIRED"]
  I -- "Có" --> K["Apply theo expected revision + transaction"]
  K --> L{"Commit thành công?"}
  L -- "Không" --> M["CONFLICT / FAILED; không tuyên bố đã sửa"]
  L -- "Có" --> N["Applied event + outbox"]
  N --> O["Lan truyền source lineage và recipient"]
  O --> P["Đối soát từng đích và kiểm tra residual risk"]
  P --> Q["Thông báo/đóng với scope đã xác minh"]
```

### Không dùng một event “UPDATED” cho mọi trạng thái

Nên phân biệt `REQUESTED`, `UNDER_REVIEW`, `APPROVED`, `APPLIED`, `PROPAGATION_PENDING` và `COMPLETED`. Một yêu cầu đã được người phụ trách đồng ý **chưa chắc database đã commit**; một database đã sửa **chưa chắc bên nhận đã cập nhật**.

## 7. Trạng thái và chuyển trạng thái

Mô hình trạng thái phù hợp giúp các API, UI, scheduler và auditor không đọc nhầm.

| State | Nghĩa | Lưu ý |
| --- | --- | --- |
| `SUBMITTED` | Yêu cầu được tiếp nhận | Giá trị hiện tại chưa đổi |
| `IDENTITY_REVIEW` | Cần xác minh quyền người yêu cầu | Không gửi tiết lộ bổ sung qua phản hồi |
| `NEEDS_INFORMATION` | Thiếu bằng chứng/asset scope | Không tự ghi giá trị do người đề nghị cung cấp |
| `UNDER_REVIEW` | Reviewer đánh giá | Có thể đánh dấu disputed |
| `DISPUTED` | Độ đúng đang bị tranh chấp | Quyết định sử dụng tạm theo mức rủi ro |
| `APPROVED` | Phương án được duyệt | **Chưa** đồng nghĩa đã áp dụng |
| `REJECTED` | Không chấp thuận thay đổi | Có lý do và đường xem xét lại nếu phù hợp |
| `APPLYING` | Hệ thống đang cập nhật | Cần idempotency và kiểm soát concurrency |
| `CONFLICT` | Revision/source đổi trong khi chờ | Phải đánh giá lại, tránh overwrite mù |
| `APPLIED` | Đã commit tại nguồn có thẩm quyền | Chưa chứng minh mọi nơi đã đồng bộ |
| `PROPAGATION_PENDING` | Các hệ phụ đang xử lý | Có monitoring và timeout/escalation |
| `PARTIALLY_PROPAGATED` | Có hệ nhận, có hệ lỗi | Ghi scope đã xong và cần xử lý |
| `VERIFIED` | Kết quả phù hợp tiêu chí kiểm tra đã đặt | Bằng chứng không chứa raw payload |
| `CLOSED` | Workflow kết thúc theo scope giải trình | Không đóng sai nếu còn rủi ro trọng yếu chưa xử lý |
| `CANCELED/SUPERSEDED` | Yêu cầu bị thay thế hoặc rút hợp lệ | Không tự đảo ngược dữ liệu đã áp dụng |

### State machine minh họa

```mermaid
stateDiagram-v2
  [*] --> SUBMITTED
  SUBMITTED --> IDENTITY_REVIEW
  IDENTITY_REVIEW --> NEEDS_INFORMATION: Thiếu xác minh
  NEEDS_INFORMATION --> IDENTITY_REVIEW: Bổ sung
  IDENTITY_REVIEW --> UNDER_REVIEW: Đủ quyền
  UNDER_REVIEW --> DISPUTED: Sự thật đang tranh chấp
  DISPUTED --> UNDER_REVIEW: Bằng chứng mới
  UNDER_REVIEW --> REJECTED: Không được duyệt
  UNDER_REVIEW --> APPROVED: Đã quyết định
  APPROVED --> APPLYING
  APPLYING --> CONFLICT: Revision đổi
  CONFLICT --> UNDER_REVIEW: Xem xét lại
  APPLYING --> APPLIED: Commit thành công
  APPLIED --> PROPAGATION_PENDING
  PROPAGATION_PENDING --> VERIFIED: Reconciliation đạt
  PROPAGATION_PENDING --> PARTIALLY_PROPAGATED: Có đích lỗi
  PARTIALLY_PROPAGATED --> PROPAGATION_PENDING: Retry/khắc phục
  VERIFIED --> CLOSED
  REJECTED --> CLOSED
  CLOSED --> [*]
```

Đây là **mô hình tham khảo**. Với hệ thống thực cần thêm `EXCEPTION`, `HELD`, `FAILED` hoặc `CANCELED` theo workflow; tránh cho một thay đổi đã `APPLIED` bị “rút lại” bằng cách chỉ xóa event mà không có nghiệp vụ điều chỉnh.

## 8. Xác minh người yêu cầu và bảo vệ quyền riêng tư

Khi có người yêu cầu sửa một hồ sơ, không nên chỉ kiểm tra họ biết `customer_id` hoặc số điện thoại. Cần xác minh họ có thẩm quyền đối với hồ sơ và hành động, đồng thời **không thu thêm giấy tờ nhạy cảm vượt nhu cầu**.

### Các nguồn yêu cầu

- **Data subject/khách hàng:** yêu cầu về thông tin liên quan tới họ theo cơ chế được hỗ trợ.
- **Người đại diện được ủy quyền:** phải xác minh ủy quyền trong phạm vi cho phép.
- **Nhân viên vận hành:** chỉ được đề nghị/sửa những field thuộc nhiệm vụ.
- **Data steward/owner:** phê duyệt thay đổi theo phân công.
- **Automated rule/model:** phát hiện sai lệch, thường là **candidate** cần review tùy rủi ro.
- **Processor:** có thể cung cấp đề nghị hoặc correction notice theo hợp đồng, nhưng không tự là nguồn thẩm quyền cho mọi dữ liệu.

### Phòng tránh các kiểu lạm dụng

1. **BOLA/IDOR:** kẻ gọi sửa hồ sơ người khác bằng cách đổi record ID.
2. **Mass assignment:** API nhận toàn entity và cho sửa `verification_status`, `risk_score` hoặc `classification` không thuộc quyền.
3. **Cross-tenant update:** tham số tenant do client tự khai.
4. **Social engineering:** yêu cầu đổi email để chiếm quyền nhận thông báo hoặc khôi phục tài khoản.
5. **Privilege escalation:** tài khoản support được sửa giá trị do reviewer chuyên trách quyết định.
6. **Evidence exfiltration:** bắt người yêu cầu tải lên giấy tờ thừa qua kênh ticket rộng quyền.
7. **Replay:** gửi lại request correction cũ sau khi bản ghi đã đổi hoặc yêu cầu bị thu hồi.
8. **Confused deputy:** một service nhận yêu cầu từ user rồi dùng quyền hệ thống sửa nguồn ngoài scope.

Đối với thay đổi có ảnh hưởng tới quyền tài khoản, thanh toán hoặc quyết định nhạy cảm, cần kiểm tra rủi ro và có thể yêu cầu xác minh bổ sung phù hợp; **không tạo quy tắc “mọi chỉnh sửa đều phải tải ảnh giấy tờ”** nếu không có căn cứ.

## 9. Bằng chứng và provenance: xác minh mà không thu quá mức

Cần phân biệt:

- **Giá trị do người dùng khai báo:** có thể là nguồn phù hợp cho sở thích hoặc liên hệ cá nhân, nhưng không tự là chứng cứ cho mọi trường.
- **Giá trị từ hệ thống nguồn:** có phiên bản, thời gian, owner và giới hạn tin cậy.
- **Tài liệu chứng cứ:** cần đánh giá authenticity, phạm vi và mức dữ liệu cần xem.
- **Kết quả OCR/ML:** có confidence và provenance; không mặc nhiên chính xác.
- **Dữ liệu suy luận/tổng hợp:** có thể thay đổi khi đầu vào hoặc thuật toán đổi; không nên ghi đè lên nguồn gốc.

### Hồ sơ provenance hữu ích

| Thuộc tính | Mục đích |
| --- | --- |
| `source_asset_ref` | Tài sản nguồn |
| `source_version` | Phiên bản nội dung đã dùng |
| `capture_method` | User entry, API, OCR, import, manual reviewer... |
| `captured_at` | Thời điểm ghi nhận |
| `effective_at` | Thời điểm giá trị có hiệu lực trong nghiệp vụ |
| `verified_by` / `review_ref` | Người hoặc workflow xác minh |
| `evidence_ref` | Tham chiếu đến bằng chứng được phân quyền |
| `transform_version` | Parser/model/rule đã tạo giá trị |
| `confidence` | Tín hiệu hỗ trợ, không phải chân lý |
| `classification` / `purpose_ref` | Điều kiện bảo vệ và sử dụng |

**Không lưu toàn bộ tài liệu hai lần** trong request và audit để tạo “bằng chứng”. Nếu cần so sánh giá trị cũ/mới nhạy cảm, dùng kho thay đổi được phân quyền và retention; audit thông thường chỉ lưu **field ref, version, reason, decision và evidence ref**.

### Khi hai nguồn mâu thuẫn

Không tự chọn `last-write-wins` cho mọi field. Có thể cần một rule:

- Ưu tiên nguồn đã được xác minh cho activity cụ thể.
- Ưu tiên giá trị theo **effective time** khi xem sự kiện lịch sử.
- Ghi trạng thái **conflicted/disputed** thay vì tự sửa.
- Nhờ owner hoặc reviewer đúng thẩm quyền xác minh.
- Ghi lý do vì sao một nguồn có độ tin cậy cao hơn trong trường hợp đó.

Ví dụ địa chỉ giao hàng tại thời điểm đơn hoàn thành và địa chỉ liên hệ hiện tại không cần phải trùng nhau; mâu thuẫn biểu kiến có thể không phải lỗi.

## 10. Chọn chiến lược correction theo loại dữ liệu

### Trường liên hệ cập nhật thường xuyên

Email hoặc số điện thoại phục vụ hỗ trợ có thể được sửa khi người có thẩm quyền xác minh. Tuy nhiên **thay email đăng nhập** có thể ảnh hưởng khôi phục tài khoản và thông báo bảo mật; cần workflow riêng với bước xác minh phù hợp.

### Trường ghi lại sự kiện lịch sử

Trạng thái giao dịch, biên nhận hoặc thông tin đã chốt có thể cần **correction record** hoặc event điều chỉnh để giữ tính giải trình. Không giả định được viết đè lịch sử vì một thông tin hiện tại đã khác.

### Kết quả suy luận/OCR

Nếu OCR sai ký tự, cần xác định:
- Source image/version chính xác.
- Parser/model version sinh OCR text.
- Người có quyền review.
- Output nào được tạo từ OCR đó.
- Có cần sửa raw OCR text, tạo **reviewed transcription** hay chỉ cập nhật kết quả xác minh.

Một reviewer sửa output OCR không có nghĩa phải sửa ảnh nguồn. Một ảnh nguồn có vấn đề cũng không tự chứng minh bản dịch/summary đã sai theo cùng cách.

### Bản ghi trùng

Merge trùng **không chỉ là xóa một hàng**. Có thể liên quan quan hệ ticket, lịch sử đơn, ACL, tenant và ID bên ngoài. Tránh gộp hai người chỉ vì trùng tên/điện thoại; cần đánh giá identity resolution, rollback/compensating plan và quyền của từng thực thể.

### Trường không còn cần cho mục đích

Đừng sửa một field mà tổ chức **không còn cần thu/lưu** nếu phương án tốt hơn là chấm dứt thu thập và xóa/hạn chế theo retention. Correction không được biến thành lý do giữ thêm bản gốc hoặc evidence vô hạn.

## 11. Mẫu hồ sơ correction bằng YAML

Mẫu giả lập sau cho một trường kết quả trích xuất tài liệu. ID, nguồn và trạng thái chỉ dùng để minh họa, không phải dữ liệu cá nhân thật hay một hồ sơ đã được duyệt.

```yaml
correction_request:
  request_id: CORR-REQ-EXAMPLE-014
  schema_version: 1
  state: APPROVED
  submitted_at: "2026-11-30T09:00:00+07:00"
  received_at: "2026-11-30T09:00:01+07:00"

  requester:
    actor_ref: USER-EXAMPLE-004
    requester_type: authorized_case_reviewer
    verified_relationship_ref: CASE-REVIEW-ASSIGNMENT-014

  target:
    asset_id: CASE-EXAMPLE-104
    asset_type: verification_record
    field_ref: verification_status
    tenant_ref: TENANT-EXAMPLE-A
    current_revision_at_submission: 12
    classification_ref: CASE-RESTRICTED-V2

  proposed_resolution:
    action: CORRECT_VALUE
    old_value_code: PENDING_REVIEW
    new_value_code: NEEDS_FURTHER_REVIEW
    reason_code: PRIOR_VERIFICATION_RESULT_NOT_SUPPORTED
    purpose_ref: ACT-REVIEW-IDENTITY-CASE
    effective_at: "2026-11-30T09:05:00+07:00"
    evidence_ref: RESTRICTED-REVIEW-EVIDENCE-EXAMPLE-014
    raw_document_in_request: false

  verification:
    source_of_truth_ref: VERIFICATION-REVIEW-SERVICE
    source_document_version_ref: DOCUMENT-VERSION-EXAMPLE-3
    reviewer_ref: AUTHORIZED-REVIEWER-EXAMPLE-002
    review_decision: APPROVED
    policy_version: CORRECTION-POLICY-V3

  execution:
    expected_revision: 12
    result_revision: null
    applied_at: null
    source_apply_status: NOT_YET_APPLIED

  propagation:
    downstream_assets:
      - CASE-STATUS-CACHE
      - SUPPORT-SEARCH-INDEX
      - APPROVED-CASE-PARTNER
    reconciliation_state: NOT_STARTED

  audit:
    correlation_id: CORR-TRACE-EXAMPLE-014
    raw_identity_document_logged: false
    retention_policy_ref: CORRECTION-AUDIT-RETENTION
```

**Lưu ý:** `state: APPROVED` không đồng nghĩa `APPLIED`; ở ví dụ này `result_revision: null` và `source_apply_status: NOT_YET_APPLIED` thể hiện rõ chưa cập nhật dữ liệu nguồn. Nếu trường cần sửa là thông tin nhạy cảm nguyên văn, thay `old_value_code`/`new_value_code` bằng **tham chiếu tới khu vực được phân quyền**, không đưa raw giá trị vào queue hoặc nhật ký dùng chung.

### Mẫu dành cho tranh chấp chưa kết luận

```yaml
correction_request:
  request_id: CORR-DISPUTED-EXAMPLE-015
  state: DISPUTED
  target:
    asset_id: CASE-EXAMPLE-105
    field_ref: external_claimed_event_time
  resolution:
    action: ANNOTATE_PENDING_EVIDENCE
    reason_code: SOURCES_DISAGREE
    source_a_ref: EVIDENCE-EXAMPLE-A
    source_b_ref: EVIDENCE-EXAMPLE-B
    original_value_preserved_only_if_required: true
    authorized_use_restrictions_ref: DISPUTED-DATA-USE-POLICY
  audit:
    raw_evidence_logged: false
```

“Đang tranh chấp” không phải kết luận người yêu cầu đúng, cũng không tự cho phép xóa sự kiện gốc. Nếu một quyết định gây tác động lớn đang dựa trên giá trị đó, cần xem xét **tạm dừng hoặc dùng quy tắc thận trọng**, theo policy và tình huống.

## 12. Concurrent correction và bảo vệ revision

Giả sử hai reviewer cùng mở hồ sơ revision 8.

- Reviewer A phát hiện giá trị nguồn sai và sửa sang revision 9.
- Reviewer B vẫn giữ màn hình revision 8 rồi gửi yêu cầu sửa theo hiểu biết cũ.

Nếu backend dùng `UPDATE ... WHERE id = ?` mà không kiểm tra revision, B có thể vô tình **ghi đè correction A**.

### Compare-and-set / optimistic locking

```sql
-- Ví dụ kỹ thuật với giá trị giả và cú pháp SQL phổ biến.
-- Thực hiện trong transaction, các quyền được kiểm tra ở service/DB.
UPDATE verification_records
SET verification_status = :approved_new_status,
    revision = revision + 1,
    updated_at = :server_time
WHERE record_id = :authorized_record_id
  AND tenant_id = :authorized_tenant_id
  AND revision = :expected_revision;
```

Nếu số hàng cập nhật = 0, không tự nhận thành công; cần phân biệt **không tồn tại/không có quyền/conflict** theo chính sách disclosure của API, rồi trả kết quả phù hợp. Không retry một correction có tác động cao với revision mới mà bỏ qua review, vì bằng chứng và approval có thể chỉ đúng cho phiên bản trước.

### Nguy cơ TOCTOU

Ngay cả khi reviewer được phân công tại thời điểm mở form, **quyền, nhãn hoặc mục đích có thể đổi** trước lúc apply. Cần kiểm tra lại điều kiện tại commit hoặc dùng transaction/version phù hợp. Quyền `read_masked` không cho phép sửa raw identity hoặc đổi kết luận xác minh.

### Idempotency

Client có thể timeout sau commit rồi gửi lại cùng correction request. Dùng `operation_id` hoặc idempotency key liên kết **actor, asset, request/version và payload** để trả kết quả cũ thay vì tăng revision nhiều lần. Cần bảo vệ key khỏi reuse chéo user/tenant.

## 13. Tính nhất quán của update và audit: transactional outbox

Một workflow có thể cập nhật database xong nhưng gửi sự kiện đến downstream thất bại. Nếu chỉ log “sửa xong” và không có hệ thống theo dõi, index/cache/processor có thể tiếp tục dùng dữ liệu cũ.

### Mô hình tham khảo

```mermaid
sequenceDiagram
  participant R as Reviewer
  participant API as Correction API
  participant DB as Authoritative DB
  participant OB as Transactional Outbox
  participant PUB as Publisher
  participant DS as Downstream
  participant AU as Audit

  R->>API: Apply approved correction + expected revision
  API->>API: Authz, approval, evidence, policy version
  API->>DB: Begin transaction + compare-and-set
  API->>OB: Ghi correction event cùng transaction
  DB-->>API: Commit / conflict
  API-->>R: APPLIED_TO_SOURCE / CONFLICT
  PUB->>OB: Đọc event chờ phát
  PUB->>DS: Event ID + source version + field/asset refs
  DS-->>PUB: ACK / retry / error
  PUB->>AU: Ghi metadata delivery và reconciliation
```

**Transactional outbox** hữu ích khi metadata và outbox cùng biên transaction, nhưng **không tự bảo đảm exactly-once delivery** tới downstream. Publisher có thể gửi lặp; consumer cần **idempotent update, dedup theo event ID, kiểm tra source revision và policy**.

### Không đẩy raw giá trị nhạy cảm vào event chung

Một event correction thường chỉ cần:

```json
{
  "eventId": "CORRECTION-EVENT-EXAMPLE-014",
  "eventType": "DATA_CORRECTION_APPLIED",
  "assetRef": "CASE-EXAMPLE-104",
  "fieldRef": "verification_status",
  "sourceRevision": 13,
  "classificationRef": "CASE-RESTRICTED-V2",
  "correctionRequestRef": "CORR-REQ-EXAMPLE-014",
  "occurredAt": "2026-11-30T09:15:00+07:00"
}
```

Consumer được phép có thể **re-fetch field từ nguồn có kiểm soát** bằng service identity và action riêng. Không nên gửi ảnh giấy tờ, OCR text hoặc full before/after image tới tất cả subscriber chỉ để thông báo dữ liệu đã đổi.

### Trường hợp downstream cần giá trị mới

Nếu hợp đồng event thật sự yêu cầu một giá trị, chỉ gửi **trường được phê duyệt cho đúng bên nhận**, theo label, purpose, tenant, destination và retention. Một event tối thiểu không tự là anonymous hoặc an toàn nếu `assetRef` cho phép liên kết dữ liệu cá nhân.

## 14. Pseudocode: correction an toàn từ request tới nguồn

Đoạn Python dưới đây là **mã giả để thảo luận thiết kế**, không phải implementation production. Nó minh họa kiểm tra quyền, bằng chứng, revision, update, outbox và trạng thái.

```python
def apply_correction(request_id, actor, repository, policy, approvals):
    request = repository.load_correction_request(request_id)
    if request is None:
        return {"status": "NOT_FOUND_OR_DENIED"}

    if not actor.is_authenticated:
        return {"status": "DENIED"}

    with repository.transaction() as tx:
        correction = tx.lock_correction_request(request_id)
        target = tx.load_authoritative_asset(correction.asset_id)

        if target is None:
            return {"status": "NOT_FOUND_OR_DENIED"}

        if not policy.can_correct(
            actor=actor,
            asset=target,
            field=correction.field_ref,
            purpose=correction.purpose_ref,
            action=correction.resolution_action,
        ):
            return {"status": "DENIED"}

        if not approvals.valid_for_exact_source_version(
            correction.review_ref, target.id,
            correction.field_ref, target.revision,
            correction.purpose_ref
        ):
            return {"status": "REVIEW_REQUIRED"}

        if target.revision != correction.expected_revision:
            return {"status": "CONFLICT"}

        new_value = tx.resolve_approved_value_securely(
            correction.approved_value_ref
        )

        tx.update_field_conditionally(
            asset_id=target.id,
            field_ref=correction.field_ref,
            expected_revision=target.revision,
            approved_value=new_value,
        )

        event = {
            "event_id": stable_event_id(correction.operation_id),
            "event_type": "DATA_CORRECTION_APPLIED",
            "asset_ref": target.id,
            "field_ref": correction.field_ref,
            "source_revision": target.revision + 1,
            "request_ref": correction.id,
            "policy_version": policy.version,
            "reason_code": correction.reason_code,
            "raw_value_in_event": False
        }

        tx.record_correction_applied(correction.id)
        tx.insert_outbox(event)

    return {"status": "APPLIED_TO_SOURCE"}
```

### Giới hạn cần giải quyết khi triển khai

- `field_ref` **không được** dùng làm tên cột SQL động chưa qua allowlist.
- `approved_value_ref` phải được phân quyền và kiểm tra gắn đúng request/asset/version, không lấy từ client tùy ý.
- Cần xử lý **zero-row update** và các ngoại lệ transaction đúng trạng thái, không phát `APPLIED` sau rollback.
- Hàm trả ở trong transaction phải có quy tắc rõ về ghi **attempted/denied/conflict audit** độc lập; rollback không thể được xem là đã giữ sự kiện nếu không có thiết kế riêng.
- Outbox event nên được ghi **atomic với thay đổi nguồn**, còn bên nhận vẫn có thể chậm/lỗi.
- Mỗi lần correction cần kiểm tra quyền của **người yêu cầu, người phê duyệt và người áp dụng**, cùng khả năng xung đột lợi ích.
- Nếu dữ liệu có tính lịch sử/bút toán, thay `update_field_conditionally` bằng **correction event/compensating transaction** phù hợp; không sửa trực tiếp tài sản có ràng buộc bất biến.
- Không ghi raw dữ liệu nhạy cảm trong exception, tracing hoặc analytics.

## 15. Correction scope: sửa field, bản ghi hay kết luận?

Một đề nghị “email sai” có thể được áp trên:

- **Profile email hiện hành**.
- **Email liên hệ của ticket cụ thể**.
- **Bản snapshot email tại thời điểm đặt hàng**.
- **Email dùng để xác thực tài khoản**.
- **Email đã được gửi cho processor/đối tác**.
- **Các bản email trong log, export và BI**.

Không nên ghi đè tất cả vì chúng có **mục đích và ý nghĩa thời gian khác nhau**.

### Ví dụ thay đổi địa chỉ

Khách hàng đã đặt hàng trong quá khứ tại địa chỉ A, nay chuyển đến B. **Địa chỉ hiện tại** cần đổi sang B sau xác minh; **địa chỉ giao của đơn đã hoàn thành** có thể vẫn phản ánh đúng sự kiện lịch sử A. Nếu đơn còn đang giao, địa chỉ đích cần một workflow thay đổi riêng, có tác động tới đơn vị vận chuyển và điều kiện thực hiện.

### Effective time và recorded time

Có thể cần lưu:

- `valid_from` / `valid_to`: giá trị có hiệu lực trong thế giới nghiệp vụ.
- `recorded_at`: thời điểm hệ thống ghi nhận hoặc sửa.
- `source_version`: bản nguồn được sử dụng khi ra quyết định.

Ví dụ địa chỉ có hiệu lực từ ngày 1 nhưng được hệ thống nhận ngày 3. Truy vấn “địa chỉ tại ngày 2” và “hệ thống biết gì tại ngày 2” là hai câu hỏi khác. **Bitemporal data** có thể hữu ích trong những hệ thống có yêu cầu lịch sử, nhưng không phải lý do mặc định lưu mọi before/after giá trị cá nhân vô thời hạn.

## 16. Lan truyền correction qua data lineage

Một giá trị sai hiếm khi ở một nơi. Hệ thống có thể có **các bản sao và dẫn xuất**.

```mermaid
flowchart TD
  SRC["Nguồn có thẩm quyền + revision"] --> COR["Correction được áp + event"]
  COR --> CACHE["Cache / session / CDN"]
  COR --> API["API view / export"]
  COR --> IDX["Search index / OCR / RAG"]
  COR --> BI["ETL / BI / materialized view"]
  COR --> EVT["Event / webhook / DLQ"]
  COR --> PROC["Processor / đối tác đã nhận"]
  COR --> BK["Backup / archive / test"]
  CACHE --> VER["Reconcile version, scope, outcome"]
  API --> VER
  IDX --> VER
  BI --> VER
  EVT --> VER
  PROC --> VER
  BK --> VER
  VER --> CLOSE["Đóng khi đáp ứng tiêu chí và ghi pending"]
```

### Ma trận tác động

| Đích | Rủi ro sau correction | Hướng xử lý |
| --- | --- | --- |
| **Read replica** | Đọc giá trị cũ do replication lag | Theo dõi phiên bản và độ trễ; chặn quyết định nhạy cảm khi stale |
| **Cache/session** | Tiếp tục trả thông tin sai | Invalidate theo key có tenant/asset/version; TTL dự phòng |
| **Search index** | Trả snippet hoặc bộ lọc dựa giá trị cũ | Reindex/remove, kiểm tra kết quả tìm kiếm |
| **API response** | DTO lấy từ source khác hoặc query cũ | Kiểm tra contract, field, source of truth |
| **CSV/PDF export** | Bản đã phát hành vẫn sai | Correction notice hoặc thay bản export theo khả năng và nghĩa vụ |
| **Event/webhook** | Consumer giữ state cũ | Event điều chỉnh theo contract và idempotency |
| **ETL/data warehouse** | Raw/curated report sai | Backfill có scope, version và báo cáo impact |
| **BI aggregate** | Số lượng/tỷ lệ cũ sai | Recompute và giải thích kỳ/snapshot đã chỉnh |
| **OCR/AI summary** | Kết luận dựa trên nguồn cũ | Re-evaluate output, invalidate cache, rà model/prompt |
| **RAG chunk** | Retrieval trích dữ liệu sai | Xác minh nguồn/ACL, reindex hoặc chặn chunk cũ |
| **Backup/restore** | Phục hồi giá trị sai cũ | Replay correction và deletion/ACL sau restore |
| **Processor** | Bên ngoài dùng dữ liệu cũ | Thông báo sửa theo hợp đồng, theo dõi xác nhận và hạn chế |
| **Test/staging** | Dataset cũ chứa thông tin sai hoặc thật | Ưu tiên synthetic; xử lý bản production đã sao chép nếu có |
| **Log/audit** | Chứa raw giá trị sai | Không chỉnh sửa lịch sử một cách che giấu; hạn chế, xử lý retention theo policy |

**Không coi “cache đã hết TTL” là bằng chứng mọi copy đã đúng.** Cần biết user/recipient có thể đã tải giá trị cũ trước đó và giới hạn kỹ thuật để thông báo hoặc thu hồi theo từng kênh.

## 17. Lan truyền mà không tạo một nguồn sai khác

### Hướng đi ưu tiên

Nguồn có thẩm quyền **quyết định** phiên bản mới; những hệ còn lại **nhận thông báo và tự đồng bộ theo contract**. Tránh để mỗi consumer đưa ra “giá trị đúng” riêng rồi gửi ngược về nguồn khi không có thiết kế hòa giải.

Ví dụ:

```text
Source revision 21 = PENDING_REVIEW
Correction approved and applied
Source revision 22 = NEEDS_FURTHER_REVIEW

Search index 21       -> stale, reindex
Cache 21              -> invalidate
BI snapshot 21        -> recompute/annotate
Partner copy 21       -> correction notice, await acknowledgment
RAG chunk source v21  -> block/reindex before retrieval
```

Một event revision 21 tới trễ **không được ghi đè** revision 22. Consumer cần kiểm tra event ID, source revision, ordering và quyền. Với queue at-least-once, một correction có thể được nhận nhiều lần; idempotent consumer cần tránh ghi thêm nhiều bản hay rollback về giá trị cũ.

### Bản sao không thể sửa trực tiếp

Một file PDF đã được tải, email đã gửi hoặc báo cáo đã công bố không thể luôn được chỉnh sửa “tại chỗ”. Có thể cần:

- Phát **bản sửa mới** có ID/version.
- Gửi thông báo đính chính cho người nhận được xác định.
- Đánh dấu bản cũ là **superseded** ở nơi còn kiểm soát.
- Hạn chế/quản lý link và bản export tạm.
- Ghi phạm vi đã thông báo, bên nhận chưa xác nhận và rủi ro còn lại.

Không hứa “correction đã lan đến mọi nơi” nếu bên thứ ba, bản offline hoặc backup không có xác nhận.

## 18. Dữ liệu đang tranh chấp và xử lý quyết định nhạy cảm

Trong một số workflow, **dùng dữ liệu chưa chắc đúng để ra quyết định** có thể gây hậu quả lớn hơn việc sửa chậm.

Ví dụ status xác minh bị nghi là `VERIFIED` sai; nếu downstream tự cho phép chia sẻ dữ liệu hoặc thực hiện giao dịch vì status đó, correction workflow cần **giảm rủi ro đang diễn ra** trong lúc review.

Các biện pháp tùy chính sách và mức ảnh hưởng:

1. Đánh dấu field/record là `DISPUTED` hoặc `REVIEW_REQUIRED`.
2. Giới hạn một số hành động dựa vào giá trị đang bị tranh chấp.
3. Chuyển quyết định sang review người có thẩm quyền khi cần.
4. Hiển thị mức độ chắc chắn/nguồn theo cách không tiết lộ thông tin ngoài quyền.
5. Giữ riêng giá trị nguồn và ý kiến/correction claim, không gộp chúng thành “sự thật” chưa xác minh.
6. Sau quyết định, ghi lý do và thực hiện cập nhật/notification/kiểm tra tác động.

Không nên để một người chỉ cần gửi correction request bất kỳ là có thể vô hiệu hóa mọi hoạt động của người khác. **Cơ chế hạn chế tạm thời** phải dựa vào rủi ro, xác minh và chống lạm dụng, không tự là một quyền admin.

## 19. Correction và dữ liệu lịch sử: retention, provenance, audit

Correction workflow thường muốn lưu “giá trị trước và sau” để giải thích quyết định. Nhưng lưu hai bản raw vĩnh viễn có thể **tăng dữ liệu** và trái mục tiêu minimization.

### Tách ba vùng

1. **Current authoritative state:** giá trị hiện được dùng trong workflow.
2. **Restricted correction evidence/history:** metadata/bằng chứng còn cần để kiểm toán hoặc đối soát theo mục đích và retention được duyệt.
3. **Operational audit:** event ID, actor, asset/field ref, reason, outcome, version, timestamp, không chứa payload nhạy cảm.

Với field nhạy cảm, audit thường **không cần nguyên old/new values**. Có thể tham chiếu tới bản ghi evidence có quyền riêng và thời hạn riêng, hoặc ghi mã trạng thái không nhạy cảm khi đủ. Bản gốc của chứng từ bất biến có thể cần giữ vì mục đích độc lập, nhưng không mặc nhiên cho nhóm support đọc.

### Khi nào nên xóa thay vì sửa?

Nếu field đã được thu không có purpose còn hiệu lực và không có nghĩa vụ giữ phù hợp, ưu tiên chấm dứt thu thập và **xóa/giảm dữ liệu** thay vì tốn công “sửa cho đúng” rồi tiếp tục giữ không cần thiết. Với dữ liệu còn phải lưu, có thể hạn chế quyền, không tiếp tục chia sẻ hoặc dùng trong AI training ngoài mục đích.

### Yêu cầu xóa và yêu cầu sửa khác nhau

Một cá nhân có thể đề nghị sửa một giá trị sai, đề nghị xóa dữ liệu hoặc cả hai. Workflow phải xác định **phạm vi và điều kiện pháp lý áp dụng** cho từng yêu cầu; không tự cho rằng tất cả trường hợp đều phải xóa ngay hoặc đều phải giữ vì “cần audit”.

## 20. Correction trong AI, OCR và RAG

Một pipeline AI có thể sản sinh thông tin không chính xác hoặc suy luận không được hỗ trợ bởi nguồn. Khi một kết quả bị sửa, cần nhìn cả **dữ liệu đầu vào, phép biến đổi, model, output và các bản lưu**.

### Các tầng cần xem xét

| Tầng | Ví dụ lỗi | Correction thích hợp |
| --- | --- | --- |
| **Input/source** | Form nhập sai ngày | Xác minh và sửa nguồn có thẩm quyền |
| **OCR/transcription** | Nhầm ký tự, bỏ dòng | Rà source version, tạo bản OCR đã review |
| **Extraction** | Map nhầm field giữa hai người | Sửa mapping, gắn provenance, replay có kiểm soát |
| **Classification** | Nhãn hoặc category sai | Workflow đổi nhãn có approval/audit riêng |
| **Derived status** | `verification_status` tính từ OCR lỗi | Recompute/review theo logic và quyền |
| **RAG index** | Chunk cũ hoặc thiếu ACL | Reindex/remove và filter quyền trước prompt |
| **Prompt/tool result** | Serialize raw record ngoài purpose | Thu hẹp projection, kiểm tra tool authorization |
| **Model answer** | Tóm tắt sai hoặc kết luận không có nguồn | Đính chính output nếu còn lưu/chia sẻ, đánh giá nguồn |
| **Analytics/training set** | Dữ liệu sai được đưa vào tập eval/train | Đánh giá purpose, provenance, cách sửa/loại tập dữ liệu |

### Không hứa một nút xóa sẽ “sửa model”

Sửa nguồn và xóa một chunk RAG **không đồng nghĩa** có thể xóa một ảnh hưởng khỏi mọi model đã huấn luyện. Nếu dữ liệu đã được sử dụng để training/evaluation, cần quy trình riêng theo nguồn, mô hình, nhà cung cấp và cam kết liên quan; không tuyên bố đã loại bỏ mọi ảnh hưởng khi chưa xác minh.

### Quy trình sửa nội dung RAG

1. Xác định `source_asset_id`, `source_version`, `chunk_id` và index version.
2. Kiểm tra source đã sửa và nhãn/ACL hiện hành.
3. Chặn hoặc đánh dấu stale chunk trước retrieval nếu sai lệch có rủi ro.
4. Re-chunk/re-embed hoặc remove theo policy.
5. Invalidate cache liên quan subject/tenant/purpose/source version.
6. Test câu hỏi tái hiện bằng **dữ liệu giả**, không cần in raw hồ sơ production vào log.
7. Chỉ công bố hoàn tất khi truy vấn đã xác minh đúng quyền, source và version.

## 21. Correction khi đã chia sẻ cho processor hoặc đối tác

Một tổ chức có thể là bên gửi dữ liệu cho nhà cung cấp OCR, dịch vụ giao hàng, email, CRM, BI hoặc đối tác xác minh. Khi thông tin bị sửa tại nguồn, cần xem **bên nhận có còn dùng giá trị sai và họ có trách nhiệm gì**.

### Transfer correction contract

Một hợp đồng hoặc quy trình tích hợp nên xác định:

- Field và dữ liệu nào đã được gửi theo mục đích nào.
- Bên nhận nào đang giữ bản copy, log, archive hay subprocessor copy.
- Có cơ chế **correction notice/update event** và cách kiểm tra identity/authorization của bên gửi không?
- Người nhận cập nhật vào nơi nào, có cần thời hạn xử lý và retry không?
- Trường hợp bên nhận đã dùng dữ liệu sai để ra quyết định hoặc phát sinh bản xuất thì xử lý ra sao?
- Quyền truy cập/retention của **giá trị cũ** trong lịch sử bên nhận.
- Bằng chứng nhận, áp dụng, từ chối, lỗi hoặc không thể xử lý.
- Những giới hạn với bản offline, lưu trữ bất biến và quyền của downstream.

Không đưa nguyên ảnh giấy tờ hoặc full before/after data vào webhook correction chỉ vì cần truyền thông báo. Dùng **asset ref/version, field code và hợp đồng cụ thể**, cho phép bên nhận đã duyệt lấy giá trị tối thiểu qua API có quyền khi cần.

## 22. Backup, restore và tránh resurrect dữ liệu sai

Một bản backup có thể chứa giá trị cũ đã được sửa ở production. Nếu restore snapshot mà không đối soát, hệ thống có thể **phục hồi dữ liệu sai**, phát event cũ và tái đồng bộ sai sang cache/BI/processor.

### Runbook restore theo nguyên tắc

1. Restore trong vùng cách ly; chưa mở endpoint hoặc job phát dữ liệu ra ngoài.
2. Đọc trạng thái correction và deletion/ACL **hiện hành** từ nguồn đáng tin còn có thể truy cập.
3. Áp migration và replay/đối soát những correction hợp lệ đã xảy ra sau snapshot.
4. Xử lý event ordering; không cho revision cũ ghi đè correction mới.
5. Reindex/invalidate cache, BI và RAG theo version.
6. Kiểm tra quyền, retention và thay đổi classification trước khi mở phục vụ.
7. Ghi những điều chưa thể phục hồi/đối soát, không tuyên bố mọi dữ liệu đã đúng khi thiếu bằng chứng.

Không nên sửa trực tiếp mọi bản backup cũ nếu kiến trúc và nghĩa vụ không cho phép; cần **chế độ hạn chế, thời hạn backup và quy trình reconciliation khi restore**. Correction trail phải đủ để phục hồi trạng thái đúng mà không lưu raw dữ liệu nhạy cảm trong audit không cần thiết.

## 23. Audit: chứng minh quyết định mà không lộ dữ liệu

Một correction event nên đủ giải thích:

- Ai tạo yêu cầu và người đó có quan hệ/thẩm quyền gì?
- Tài sản, field, tenant, nhãn và purpose nào?
- Source version và policy version nào?
- Ai đã đánh giá/duyệt và dựa trên bằng chứng tham chiếu nào?
- Loại resolution: sửa, chú giải, thu hồi, xóa, từ chối?
- Commit có thành công không, result revision là gì?
- Downstream nào đã ack, đích nào pending hoặc lỗi?
- Khi nào yêu cầu được tiếp nhận, áp dụng và đóng?
- Trường hợp nào bị retry/conflict hoặc quyết định bị thay thế?

### Mẫu audit metadata

```yaml
event_id: CORR-AUDIT-EXAMPLE-014
event_type: DATA_CORRECTION_APPLIED
occurred_at: "2026-11-30T09:15:00+07:00"
actor_ref: REVIEWER-EXAMPLE-002
requester_ref: USER-EXAMPLE-004

target:
  asset_ref: CASE-EXAMPLE-104
  field_ref: verification_status
  tenant_ref: TENANT-EXAMPLE-A
  classification_ref: CASE-RESTRICTED-V2

decision:
  correction_request_ref: CORR-REQ-EXAMPLE-014
  reason_code: UNSUPPORTED_PREVIOUS_STATUS
  review_ref: CASE-REVIEW-EXAMPLE-014
  policy_version: CORRECTION-POLICY-V3

execution:
  expected_revision: 12
  result_revision: 13
  outcome: APPLIED_TO_SOURCE
  propagation_state: PENDING

privacy:
  raw_identity_document_logged: false
  old_new_sensitive_values_logged: false
  evidence_retention_ref: CORRECTION-REVIEW-RETENTION
  audit_retention_ref: CORRECTION-AUDIT-RETENTION
```

**`APPLIED_TO_SOURCE` không phải `PROPAGATION_VERIFIED`.** Audit cần bảo vệ tính toàn vẹn và quyền đọc; người tạo correction không nên có quyền tự sửa/xóa audit để che dấu hành vi. Mọi retained actor/asset ID có thể là metadata liên quan cá nhân, cũng cần retention và minimization.

### Không dùng audit làm hồ sơ dữ liệu gốc thứ hai

In nguyên JSON trước/sau, ảnh giấy tờ, OCR text, mật khẩu hoặc access token vào audit có thể tạo **một bản sao nhạy cảm khó xóa và rộng quyền hơn nguồn**. Nếu phải giữ bằng chứng, tách kho restricted evidence theo policy và chỉ tham chiếu từ audit.

## 24. Kiểm thử workflow: dữ liệu đúng, quyền đúng, lịch sử đúng

Dùng dữ liệu giả và identity/service account test. Các ca kiểm thử nên gồm **được phép, bị từ chối, cạnh tranh, lỗi một phần và phục hồi**.

| Kịch bản | Kỳ vọng |
| --- | --- |
| Chủ thể hợp lệ yêu cầu sửa email liên hệ của hồ sơ được phép | Tiếp nhận, xác minh, đối chiếu source; không tự sửa nhầm email đăng nhập |
| Người ngoài tenant gửi request cho case tenant khác | `DENY`, không lộ thông tin hồ sơ |
| Client tự sửa field `verification_status` bằng mass assignment | Chặn vì action/role/field không được phép |
| Request có bằng chứng chưa xác minh | `NEEDS_INFORMATION` hoặc `DISPUTED`, không ghi đè |
| OCR confidence thấp nhưng model đề xuất giá trị mới | Candidate cần review tùy risk, không tự coi đúng |
| Owner duyệt correction trên source version 12 | Áp đúng asset/field/version; tạo revision 13 |
| Approval cũ được dùng khi source đã lên revision 14 | `CONFLICT/REVIEW_REQUIRED`, không overwrite |
| Hai reviewer sửa cùng revision | Chỉ update thỏa CAS commit; bên sau conflict |
| Client timeout rồi gửi lại cùng operation ID | Idempotency: không tạo correction lặp |
| DB commit nhưng publisher chưa gửi event | Outbox còn event, backlog/lag được theo dõi |
| Publisher gửi trùng event | Consumer dedup và không ghi bản sao/rollback sai |
| Event revision thấp đến sau revision cao | Không thay state mới bằng dữ liệu cũ |
| Search index chưa reindex | Không phục vụ kết quả stale cho use case nhạy cảm ngoài policy |
| RAG tiếp tục trả chunk sai sau correction | Test phát hiện, chặn/reindex/invalidate |
| BI report sau correction vẫn dùng số cũ | Recompute/annotate theo kỳ và provenance |
| Bên nhận đã tải CSV bản cũ | Ghi version và quy trình thông báo/đính chính, không hứa sửa file offline |
| Processor không xác nhận correction notice | `PARTIALLY_PROPAGATED` hoặc pending, có escalation |
| Source được sửa nhưng snapshot backup chứa bản cũ | Restore test phải replay correction trước serving |
| Correction ghi raw số định danh vào log | Contract logging test thất bại |
| Hệ thống giữ raw old/new mãi trong audit | Privacy/retention review phải ngăn mặc định này |
| Hai hồ sơ trùng tên được đề xuất merge | Không merge chỉ theo tên, cần identity evidence |
| Hệ thống nhận request sửa hành vi lịch sử đúng thời điểm | Không overwrite sự kiện, xem correction/annotation |
| Client gắn `classification=PUBLIC` trong payload correction | Server không tin client classification; đánh giá nhãn riêng |
| Source-of-truth không sẵn sàng | Review/retry theo policy, không chọn giá trị “mới nhất” từ cache |
| Field không còn purpose được duyệt | Cân nhắc xóa/hạn chế thay vì tiếp tục sửa và giữ |
| Requester rút đề nghị sau khi đã apply | Không xóa event; xem workflow điều chỉnh mới |
| Cùng case nhưng một field nằm trong object JSON nested | Chỉ field được duyệt được sửa; không nhận cả object |
| Correction thành công, nhưng audit event ghi outcome failed | Reconcile state/event, cảnh báo tính nhất quán |

### Bộ assertion dạng pseudocode

```text
GIVEN correction được duyệt trên asset revision 12
WHEN apply transaction commits
THEN authoritative revision == 13
 AND allowed field matches approved decision
 AND transactional outbox contains event with revision 13
 AND no raw sensitive values appear in audit

GIVEN requester lacks relation to target asset
WHEN correction endpoint is called
THEN authoritative state is unchanged
 AND denied attempt is recorded according to policy
 AND no sensitive metadata leaks in response

GIVEN downstream index still contains source revision 12
WHEN a query requiring current verified data arrives
THEN stale content is blocked or appropriately restricted
 AND reconciliation remains pending

GIVEN backup snapshot predates revision 13
WHEN restored service is prepared for traffic
THEN correction and current access/deletion policies are reconciled
 BEFORE affected data is served
```

### Không kiểm thử chỉ qua response

Một API trả `200 OK` không chứng minh DB commit đúng, event không bị mất, data mart đã cập nhật hoặc backup không resurrect lỗi. Cần integration tests qua repository/query, event/outbox, consumer, index và đối soát version.

## 25. Chỉ số chất lượng và vận hành correction

| Metric | Câu hỏi |
| --- | --- |
| `correction_requests_received` | Có bao nhiêu yêu cầu theo loại field/nguồn và kênh? |
| `request_identity_verified_rate` | Bao nhiêu request được xác minh quyền đúng? |
| `correction_review_latency` | Từ tiếp nhận đến quyết định mất bao lâu? |
| `correction_apply_latency` | Từ approval đến cập nhật nguồn mất bao lâu? |
| `propagation_lag` | Các downstream nhận revision mới sau bao lâu? |
| `pending_downstream_count` | Có bao nhiêu đích chưa đồng bộ/ack? |
| `stale_values_served_after_correction` | Có trường hợp tiếp tục phục vụ dữ liệu cũ sai không? |
| `reopened_or_recorrected_cases` | Tỷ lệ sửa lại một field nhiều lần do nguồn lỗi? |
| `unauthorized_correction_attempts` | Có bao nhiêu request sai quyền/tenant/action? |
| `merge_or_duplicate_errors` | Có phát hiện gộp nhầm/trùng gây ảnh hưởng không? |
| `data_quality_rule_false_alerts` | Rule phát hiện sai có làm tốn review không? |
| `unverified_automatic_fixes` | Số tác vụ tự sửa khi không đủ policy/evidence |
| `raw_sensitive_value_in_audit` | Audit/log có chứa payload không nên lưu không? |
| `correction_retention_exceptions` | Bằng chứng/lịch sử bị kéo dài ngoài policy bao nhiêu? |
| `processor_correction_ack_pending` | Bên nhận nào chưa xác nhận chỉnh sửa? |
| `restore_reintroduced_wrong_value` | Restore có làm giá trị sai quay lại không? |

Mỗi KPI cần định nghĩa **scope, nguồn dữ liệu, owner và cách đo không thu dư**. Đừng đánh giá thành công bằng “càng nhiều bản ghi sửa càng tốt”: nhiều correction có thể phản ánh nguồn lỗi liên tục. Đồng thời “ít yêu cầu correction” có thể do người dùng **không có kênh thông báo sai**.

### Ưu tiên theo tác động

Không tự dùng một SLA cố định cho mọi field. Một typo ở note ít dùng và một trạng thái xác minh sai đang điều khiển quyền truy cập có mức ảnh hưởng khác nhau. Chính sách cần xác định **rủi ro, tốc độ phản ứng, tiêu chí đóng và điều kiện thông báo** tương xứng, đối chiếu các yêu cầu hiện hành nếu có.

## 26. Quản trị vai trò và phê duyệt

| Vai trò | Trách nhiệm |
| --- | --- |
| **Requester/data subject** | Nêu sai lệch và tài sản liên quan, cung cấp chứng cứ cần thiết nếu phù hợp |
| **Support/intake agent** | Tiếp nhận có minimization, hướng dẫn và chuyển đúng owner |
| **Business/data owner** | Xác định source-of-truth, quyết định nghiệp vụ, phạm vi field |
| **Data steward** | Quản lý inventory, provenance, quality rules, lineage |
| **Privacy function khi liên quan** | Xem yêu cầu dữ liệu cá nhân, minimization, retention, điều kiện xử lý |
| **Security/IAM** | Kiểm tra authn/authz, tenant, role, lạm dụng request, log/audit |
| **Engineering/API owner** | Implement validation, CAS, transaction/outbox, API contract |
| **Downstream/BI owner** | Reindex/recompute/backfill/ack, kiểm tra bản dẫn xuất |
| **Processor/vendor owner** | Liên hệ bên ngoài, theo dõi correction notice và bản sao |
| **Reviewer có thẩm quyền** | Chấp thuận/từ chối theo policy, đặc biệt với sửa nhạy cảm |
| **Operations/SRE** | Monitoring, retry, restore reconciliation và xử lý sự cố |

**Phân tách nhiệm vụ** cần dựa trên rủi ro: với thay đổi có thể mở quyền, tác động tài chính hoặc kết luận xác minh, người đề nghị và người duyệt có thể cần độc lập theo policy. Không mặc định một admin database được quyền sửa nội dung nghiệp vụ hoặc kết luận bảo mật chỉ vì họ có khả năng kỹ thuật.

### Điều kiện thay đổi policy

Khi thêm một field mới, model mới hoặc processor mới, cần kiểm tra **ai có thẩm quyền xác nhận độ đúng và correction sẽ lan truyền đi đâu**. Nếu không có owner và rule phục hồi, đừng tạo trường nhạy cảm mới rồi mặc định “sửa bằng ticket thủ công”.

## 27. Những lỗi thiết kế thường gặp

1. **Chỉ sửa UI:** backend, export và search vẫn giữ giá trị sai.
2. **Chỉ sửa database nguồn:** cache, BI, AI/RAG và processor không đồng bộ.
3. **Tin giá trị client tự gửi:** thiếu quyền, bằng chứng và nguồn có thẩm quyền.
4. **Tin giá trị đúng định dạng là đúng thực tế:** schema không xác minh ownership/nguồn.
5. **Coi model confidence cao là bằng chứng cuối cùng:** bỏ qua provenance và review.
6. **Dùng một source-of-truth cho mọi field:** không xét context, thời điểm và ownership.
7. **Ghi đè sự kiện lịch sử đã chốt:** mất tính giải trình hoặc làm sai đối soát.
8. **Giữ cả old/new raw vô hạn trong audit:** tăng rủi ro privacy và retention.
9. **Đánh đồng approval với applied:** phản hồi thành công trước commit hoặc khi transaction rollback.
10. **Không dùng optimistic concurrency:** sửa sau ghi đè sửa trước.
11. **Retry không idempotent:** lặp correction làm tăng revision và nhân bản thông báo.
12. **Không kiểm tra quyền tại apply:** reviewer hết phân công nhưng form cũ vẫn dùng được.
13. **Mass assignment ở API:** client sửa field nội bộ, label hoặc status ngoài quyền.
14. **Không phân biệt dispute và correction:** một người thắc mắc khiến hệ thống tự sửa theo ý họ.
15. **Làm giàu dữ liệu quá mức để xác minh:** yêu cầu ảnh/ID không cần thiết.
16. **Xem log như bản sao nguồn:** log chứa thông tin nhạy cảm và không được sửa đúng retention.
17. **Không kiểm soát event order:** revision cũ đến sau ghi đè revision mới.
18. **Không có source lineage:** không xác định output nào cần cập nhật.
19. **Reindex RAG nhưng không kiểm tra ACL:** trả đúng giá trị cho sai người.
20. **Gọi lại AI để “sửa” mà không giới hạn input:** gửi thêm dữ liệu không cần tới provider.
21. **Không thông báo bản export đã phát hành:** người nhận tiếp tục dùng bản sai.
22. **Tin processor đã sửa chỉ vì webhook 200:** chưa chắc application/backup của họ đã cập nhật.
23. **Không kiểm tra backup restore:** correction bị đảo ngược khi phục hồi.
24. **Chỉ theo dõi số request hoàn thành:** bỏ qua stale data vẫn phục vụ sau sửa.
25. **Sửa dữ liệu không còn cần giữ:** bỏ lỡ cơ hội minimization/xóa.
26. **Dùng một thời hạn giữ cho evidence và dữ liệu nguồn:** không theo purpose và nghĩa vụ riêng.
27. **Gộp hai hồ sơ bằng khóa yếu:** gây liên kết sai thông tin hai người/tenant.
28. **Không có cách xem xét lại khi request bị từ chối:** thiếu khả năng giải trình.
29. **Làm correction trực tiếp trong BI:** bản nguồn tiếp tục phát giá trị sai.
30. **Đóng khi primary đã apply nhưng downstream còn lỗi trọng yếu:** tạo nhận định hoàn tất không đúng phạm vi.

## 28. Bài thực hành tổng hợp: sửa dữ liệu từ OCR tới đối tác

Một nền tảng hỗ trợ và xác minh tài khoản lưu:

- **A — `customer_profile`:** email liên hệ, trạng thái tài khoản, tenant.
- **B — `identity_document`:** ảnh giấy tờ chỉ dùng trong activity xác minh đặc biệt.
- **C — `identity_ocr_text`:** kết quả OCR từ B, có thể chứa số định danh.
- **D — `verification_status`:** kết luận được reviewer phê duyệt.
- **E — `support_ticket`:** trạng thái, người được phân công và nội dung câu hỏi.
- **F — `search_index` và `rag_chunks`:** trích xuất từ E/C, có chunk nguồn cũ.
- **G — `analytics_report`:** số ca đã xác minh theo tuần, tính từ D.
- **H — `partner_webhook`:** gửi trạng thái D cho đối tác được duyệt.
- **I — `debug_log`, `backup`, `test_dataset` và `OCR processor`:** có thể giữ bản sao.
- **J — `correction_audit`:** ghi request, review, kết quả và downstream status.

Một khách hàng báo rằng email liên hệ ở A không còn đúng. Đồng thời reviewer phát hiện C có ký tự sai khiến kết luận D từ `PENDING_REVIEW` bị chuyển nhầm thành `VERIFIED`. H đã nhận `VERIFIED`; F còn chứa C cũ; G đã tính số liệu và I có bản nguồn cũ.

### Yêu cầu

1. Liệt kê **hai correction workflow riêng** cho email liên hệ và kết luận xác minh; giải thích khác biệt về thẩm quyền và bằng chứng.
2. Xác định source of truth cho A, B, C, D; loại giá trị nào là **sự kiện lịch sử**, loại nào là current state?
3. Thiết kế intake tối thiểu có ID, actor, tenant, asset/field, source revision, reason, evidence ref mà không lưu raw giấy tờ.
4. Mô tả khi nào correction nên là **UPDATE field**, khi nào cần **annotation/retraction/compensating event**.
5. Đề xuất trạng thái `DISPUTED` hoặc giới hạn sử dụng D khi kết luận có thể gây hậu quả trong lúc review.
6. Viết một update có `expected_revision` và giải thích xử lý conflict, idempotent retry và outbox.
7. Lập bảng downstream impact cho E, F, G, H, I, J; chỉ rõ kết quả nào cần ack/reindex/recompute và hạn chế xóa.
8. Đề xuất cách xử lý G đã xuất báo cáo và H đã nhận trạng thái sai, không hứa thu hồi mọi bản sao đã tải.
9. Thiết kế audit event không lưu raw B/C, xác định retention của evidence và khi nào được xóa.
10. Viết ba test dương, sáu test âm, một test event ordering và một test restore từ snapshot trước correction.

### Gợi ý giải

| Tài sản | Xử lý phù hợp | Quyền và giới hạn |
| --- | --- | --- |
| **A — Email** | Xác minh chủ thể/đại diện và sửa trường liên hệ thuộc workflow thích hợp | Không đồng nghĩa tự đổi email đăng nhập/khôi phục tài khoản |
| **B — Ảnh nguồn** | Không sửa chỉ vì OCR sai | Giữ/xóa theo purpose, retention, nhãn và quyền xác minh |
| **C — OCR** | Tạo bản transcription đã review hoặc correction gắn source version | Không đưa raw OCR vào log/event chung |
| **D — Kết luận** | Reviewer xác minh, thu hồi/đính chính status nếu sai | Không cho support agent tự sửa; cân nhắc hạn chế khi DISPUTED |
| **E — Ticket** | Refresh projection hoặc ghi correction notice phù hợp | Đúng tenant, assignment và need-to-know |
| **F — Search/RAG** | Chặn/reindex chunk stale, invalidate cache | Kiểm tra source version, classification, ACL trước prompt |
| **G — BI** | Recompute kỳ bị ảnh hưởng, ghi provenance/output version | Không tự công khai nhóm nhỏ hoặc raw records |
| **H — Partner** | Correction event theo contract tối thiểu, theo dõi ack | Không gửi ảnh B/C; không nói họ đã xóa mọi bản khi chưa kiểm tra |
| **I — Bản sao** | Kiểm kê retention, processor, test/backup; reconcile sau restore | Không xóa dữ liệu còn nghĩa vụ nhưng không mở quyền ngoài purpose |
| **J — Audit** | Actor/asset/version/reason/outcome/ack status | Không lưu toàn bộ old/new raw, B/C hoặc token |

**Ba test dương:** người có quyền sửa đúng email liên hệ; reviewer phê duyệt sửa D và transaction tạo revision/event; BI/RAG cập nhật đúng version sau khi nhận correction.

**Sáu test âm:** tenant khác gửi request; support tự sửa D; model tự ghi D không review; request stale revision; event cũ đến sau event mới; audit chứa ảnh B/OCR C; một bản log raw vẫn còn ở processor. **Test ordering:** revision 13 đến trước revision 12 không bị rollback. **Test restore:** snapshot với status cũ phải replay correction và chính sách truy cập/xóa trước khi mở phục vụ.

### Câu hỏi tự kiểm tra

- Giá trị vượt qua validation regex có chắc đúng thực tế không?
- Một yêu cầu đã được `APPROVED` có chứng minh database đã sửa không?
- OCR sai có tự làm ảnh nguồn sai không?
- Cùng email hiện tại mới có phải ghi đè email trong mọi giao dịch quá khứ không?
- Có thể sửa thẳng dashboard BI mà không xử lý nguồn không?
- Event `DATA_CORRECTION_APPLIED` có chứng minh processor đã cập nhật mọi bản không?
- Correction có cho phép giữ giá trị cũ và toàn bộ chứng cứ vô thời hạn không?
- Khi source đã sửa nhưng RAG chunk còn cũ, có được cho model đọc chunk rồi yêu cầu “đừng trả lời sai” không?

Cả tám câu trả lời đều là **không**. Cần xem **source, quyền, bằng chứng, phạm vi thời gian, quyết định thực thi và trạng thái downstream**.

## Ghi nhớ

**Correction workflow là chuỗi có thể kiểm chứng từ phát hiện sai lệch đến sửa/đính chính dữ liệu và xác nhận những nơi sử dụng đã cập nhật phù hợp.** Thiết kế tốt không chỉ xét field mới đúng định dạng mà còn xác minh **source of truth, provenance, người yêu cầu, thẩm quyền, evidence, asset version và effective time**. Việc áp dụng cần **CAS/transaction, idempotency, outbox và audit metadata**; việc lan truyền cần theo dõi **cache, index, BI, event, processor, backup, test và AI/RAG**. Một số giá trị phải được sửa, một số cần chú thích hoặc thu hồi kết luận; dữ liệu không còn purpose có thể cần được giảm hoặc xóa. Trong mọi trường hợp, **không tạo thêm bản sao raw không cần thiết, không che giấu lịch sử cần thiết và không tuyên bố hoàn tất vượt phạm vi đã được xác minh**.
