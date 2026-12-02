# Retention exception: Quản trị ngoại lệ thời hạn lưu giữ dữ liệu

> **Chương:** Retention liên kết  
> **Chủ đề:** Retention exception  
> **Phạm vi:** Thiết kế ngoại lệ có kiểm soát khi lịch lưu giữ chuẩn không thể áp dụng nguyên trạng, gắn với mục đích xử lý, phân loại dữ liệu, mức tối thiểu cần giữ, quyền truy cập, masking, xóa, bản sao, log, backup, dữ liệu thử nghiệm và các bên nhận trong toàn bộ vòng đời.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích **retention exception** và phân biệt nó với **retention schedule**, **legal/preservation hold**, **xóa sớm**, **trì hoãn kỹ thuật**, **access exception** và **ngoại lệ cho mục đích xử lý**.
2. Xác định khi nào một ngoại lệ là cần thiết, ai có thẩm quyền xác nhận, vì sao **không được giữ mọi dữ liệu vô thời hạn** chỉ bằng một nhãn hold.
3. Thiết kế **exception record** có mục đích, phạm vi tài sản/bản ghi/field, cơ sở hoặc căn cứ đã được xác minh, owner, người phê duyệt, mốc hiệu lực, điều kiện kết thúc, lịch review và bằng chứng.
4. Tính trạng thái retention sau khi xét **lịch chuẩn, nhiều ngoại lệ, trạng thái tranh chấp, nghĩa vụ bảo toàn, xóa theo yêu cầu, xóa sớm và bản sao có vòng đời riêng**, không dùng phép so sánh ngày đơn giản khi các yêu cầu mâu thuẫn.
5. Phân biệt **giữ dữ liệu** với **tiếp tục được phép sử dụng hoặc chia sẻ dữ liệu**; biết cách bảo vệ dữ liệu đang được giữ theo ngoại lệ bằng masking, giới hạn quyền và purpose.
6. Triển khai ngoại lệ cho database, cache, event, queue/DLQ, logs, search, export, archive, backup, dữ liệu phi cấu trúc, nhà cung cấp ngoài và môi trường thử nghiệm.
7. Áp dụng **policy-as-code**, trạng thái workflow, event version, outbox, idempotency, kiểm toán và đối soát để thực thi, kết thúc ngoại lệ và ngăn dữ liệu quá hạn được khôi phục từ backup.
8. Thiết kế bộ kiểm thử, chỉ số cảnh báo, tình huống thực hành và tiêu chí nghiệm thu để bảo đảm ngoại lệ không biến thành cơ chế hợp thức hóa lưu giữ quá mức.

## 1. Retention exception là gì?

**Retention** là chính sách quy định dữ liệu được giữ **vì mục đích nào, bắt đầu tính từ sự kiện nào, tới khi nào và xử lý ra sao khi hết thời gian cần thiết**. **Retention exception** là **quyết định có phạm vi và thẩm quyền** điều chỉnh hoặc tạm thay đổi một phần quy tắc retention chuẩn vì hoàn cảnh được xác định, ví dụ nghĩa vụ bảo toàn chứng cứ đã được xác minh, yêu cầu xử lý tranh chấp, sự cố cần điều tra, xóa sớm một bản sao không cần thiết hoặc trì hoãn kỹ thuật cần biện pháp bù trừ.

Ngoại lệ không có nghĩa là **dữ liệu luôn phải giữ lâu hơn**. Nó có thể:

- **Tạm ngừng một bước xóa dự kiến** đối với chính xác các đối tượng cần giữ.
- **Giảm thời gian lưu** khi mục đích kết thúc sớm và không có yêu cầu giữ áp dụng.
- **Giữ một bản chứng cứ tối thiểu** nhưng xóa hoặc hạn chế các bản phục vụ vận hành.
- **Chuyển dữ liệu sang khu vực giữ riêng có quyền rất hẹp** mà không còn phục vụ nghiệp vụ thường ngày.
- **Ghi nhận một sai lệch vận hành tạm thời** khi chưa thể xóa vật lý ngay, kèm rủi ro, khắc phục và mốc kiểm tra; không biến giới hạn kỹ thuật thành lý do giữ vô hạn.

Một ngoại lệ đáng tin phải trả lời: **Ngoại lệ đối với rule nào? Cho tài sản/bản ghi/bản sao nào? Vì sao cần? Ai cho phép? Quyền sử dụng còn hay không? Khi nào được xem xét lại? Hết ngoại lệ thì xử lý thế nào?**

### 1.1. Ví dụ ngắn

Một đơn giao hàng đã hoàn tất; ghi chú giao hàng thông thường đáng ra được xóa theo lifecycle đã duyệt. Sau đó phát sinh một tranh chấp đã được xác minh, có thể cần **giữ một phần bằng chứng giao nhận** trong một khoảng phụ thuộc quy trình giải quyết. Nếu đội vận hành gắn nhãn “hold” cho **toàn bộ CustomerProfile** và tiếp tục cấp cho mọi nhân viên xem số điện thoại, địa chỉ, ghi chú, ảnh giấy tờ thì phạm vi có thể vượt nhu cầu.

Thiết kế phù hợp hơn là **xác định chính xác tài liệu hoặc sự kiện phục vụ tranh chấp**, đưa phần cần giữ vào phạm vi bảo vệ có thẩm quyền, ghi rõ điều kiện review và tiếp tục xóa/hạn chế các field, file hoặc bản sao không liên quan.

### 1.2. Mục tiêu kép

Retention exception phải đồng thời bảo đảm:

1. **Không xóa sai** tài sản cần được giữ vì nghĩa vụ, tranh chấp hoặc mục đích được duyệt.
2. **Không giữ quá mức** những dữ liệu và bản sao không chịu ngoại lệ.

Hai mục tiêu này không mâu thuẫn nếu chính sách được mô hình hóa **theo phạm vi và purpose**, thay vì bật một cờ toàn cục trên người dùng.

## 2. Retention schedule chuẩn là điểm xuất phát

Trước khi xử lý ngoại lệ, cần biết **baseline retention rule** của từng loại dữ liệu. Một quy tắc thông thường có thể gồm:

| Thành phần | Câu hỏi |
| --- | --- |
| Asset/category | Dữ liệu gì: đơn hàng, ảnh, log, ghi chú, bản OCR, file export? |
| Purpose | Vì sao còn cần giữ? |
| Trigger event | Bắt đầu hoặc kết thúc chu kỳ từ sự kiện nào? |
| Duration/rule | Lịch đã được phê duyệt, không suy đoán theo loại file |
| Owner | Ai chịu trách nhiệm chính sách? |
| Action at expiry | Xóa, giảm chi tiết, ẩn, lưu trữ riêng hay review? |
| Copies | Các bản sao nào nằm trong phạm vi? |
| Classifications | Dữ liệu nhạy cảm đến mức nào? |
| Legal/policy basis | Nguồn nghĩa vụ hoặc căn cứ được chuyên trách xác minh |
| Evidence | Làm sao chứng minh đã thực thi? |

Ví dụ về cấu trúc, **không sử dụng thời hạn pháp lý giả định**:

~~~yaml
retention_policy:
  id: delivery-note-lifecycle
  version: 3
  asset_category: personal.delivery_instructions
  purpose: active_delivery_support
  trigger: verified_delivery_task_completed
  duration_ref: approved_delivery_note_duration
  expiry_action: delete_active_value
  owner: delivery_data_owner
  copy_review_required: true
~~~

Giá trị **duration_ref** phải được giải ra từ quyết định đã duyệt của tổ chức. Bài này không ấn định số ngày cho các loại hồ sơ; thời hạn thực tế phụ thuộc vào mục đích, dữ liệu, nghĩa vụ và phạm vi áp dụng.

### 2.1. Retention liên kết nhiều chính sách

Một tài sản có thể phục vụ hai mục đích được chấp thuận với vòng đời khác nhau, nhưng điều đó **không mặc nhiên cho phép giữ và sử dụng toàn bộ tài sản tới mốc dài nhất**. Cần xem:

- mục đích nào còn hiệu lực;
- field/bản ghi nào cần cho mỗi mục đích;
- có thể tách một bản chứng từ hạn chế thay vì giữ toàn bộ profile không;
- trường nào không còn cần cho bất kỳ mục đích được duyệt nào;
- quyền truy cập và chia sẻ nào phải ngừng ngay dù dữ liệu vẫn đang được giữ.

## 3. Các loại ngoại lệ retention cần phân biệt

| Loại ngoại lệ | Tình huống | Hướng xử lý chính |
| --- | --- | --- |
| **Preservation/legal hold** | Có yêu cầu bảo toàn đã được xác minh theo quy trình/thẩm quyền | Tạm hoãn xóa phần dữ liệu thuộc scope, giữ chứng cứ |
| **Investigation hold** | Sự cố an ninh hoặc điều tra có căn cứ | Giữ evidence tối thiểu và hạn chế truy cập, review định kỳ |
| **Dispute/case preservation** | Khiếu nại/tranh chấp cụ thể | Giữ hồ sơ/sự kiện liên quan case, không giữ cả dataset |
| **Operational recovery exception** | Khôi phục sau lỗi nghiêm trọng đòi bản khôi phục tạm thời | Cô lập bản sao, TTL/cleanup và quyền rõ |
| **Early disposal exception** | Mục đích chấm dứt sớm hoặc bản sao không còn cần | Rút ngắn giữ khi không có nghĩa vụ bảo toàn áp dụng |
| **Accuracy correction** | Bản ghi sai cần ngừng dùng; chứng cứ sửa có thể cần riêng | Sửa/xóa active, giữ evidence hẹp nếu có căn cứ |
| **Technical deletion delay** | Backup bất biến hoặc hệ thống cũ chưa hỗ trợ xóa từng record | Ghi deviation, giới hạn truy cập, khắc phục, không gọi là đã xóa hoàn tất |
| **Regulatory/contractual conflict review** | Hai nguồn yêu cầu giữ/xóa có vẻ mâu thuẫn | Chuyên trách xác minh, không tự chọn rule theo tên |
| **Exception to export-copy lifecycle** | File cần được giữ cho vụ việc thay vì hết hạn thông thường | Giữ đúng file/version cần, không mở quyền download chung |

**Không phải mọi tình huống này đều là “legal hold”.** Hold theo yêu cầu pháp lý cần được xác minh bởi người có thẩm quyền; một ticket support, nhãn “critical” hoặc cờ “investigation=true” không tự biến thành nghĩa vụ pháp lý.

### 3.1. Quyền và retention là hai chiều

Một dữ liệu được bảo toàn không tự tiếp tục được dùng cho marketing, phân tích, phát webhook hoặc hiển thị cho nhân viên. Trạng thái **RETAIN_FOR_EVIDENCE** thường cần đi kèm **RESTRICT_ORDINARY_USE** nếu mục đích vận hành ban đầu đã kết thúc.

## 4. Điều gì không phải retention exception hợp lệ?

Những câu trả lời thường không đủ:

- “Để lại vì sau này có thể cần.”
- “Dữ liệu đã mã hóa nên giữ bao lâu cũng được.”
- “Backup không xóa được nên xem như miễn retention.”
- “Data warehouse có dung lượng lớn.”
- “Một nhân viên đã đồng ý cho giữ.”
- “Tất cả trường của CustomerProfile đều liên quan.”
- “Có ticket mở, vậy không cần ngày review.”
- “Cứ đánh dấu legal_hold=true trong database.”
- “Giữ ở staging để dễ debug.”
- “Người dùng chưa gửi yêu cầu xóa nên giữ vô hạn.”

Một ngoại lệ phải có **nhu cầu chứng minh được, người phê duyệt thích hợp, phạm vi tối thiểu, biện pháp bảo vệ và cơ chế rà soát/đóng**. Nếu thiếu, trạng thái phù hợp có thể là **NEEDS_REVIEW**, không phải tự động kéo dài lưu giữ.

## 5. Mô hình quyết định: baseline, exception và dữ liệu thực tế

Một sai lầm phổ biến là đặt **retentionUntil = MAX(baseDeadline, exceptionDeadline)**. Cách này chỉ phù hợp một số trường hợp thời hạn đã được xác nhận, không xử lý được:

- Hold có hiệu lực cho **một số record/field**, không phải toàn bộ asset.
- Hold có **điều kiện giải tỏa**, chưa có ngày kết thúc cố định.
- Một yêu cầu xóa sớm có thể mâu thuẫn với nghĩa vụ giữ tài liệu riêng.
- Quyền sử dụng có thể hết trước thời gian lưu.
- Những bản sao có policy khác nhau.
- Dữ liệu sai cần ngừng dùng ngay dù evidence cần giữ.
- Hai nguồn nghĩa vụ có thẩm quyền khác nhau cần xem xét, không tự lấy ngày xa nhất.

### 5.1. Phân tách bốn quyết định

Với từng **asset + version + field/record scope + copy + purpose**, xác định:

1. **May retain?** Có căn cứ để giữ không?
2. **Must preserve?** Có nghĩa vụ hoặc hold ngăn xóa trong một scope không?
3. **May use/disclose?** Dữ liệu còn được đọc, xử lý, chia sẻ cho mục đích nào?
4. **Eligible to delete now?** Có thể xóa bản sao này tại thời điểm hiện tại không?

Ví dụ một ảnh chứng từ có thể **must preserve** cho vụ việc, nhưng **may use for marketing = false** và **may expose to support = false**. Nếu không tách các chiều này, một ngoại lệ giữ có thể vô tình nới rộng quyền truy cập.

### 5.2. Quyết định được tính theo bản sao

~~~text
Primary DB / document object
  -> baseline policy A
  -> exception E (nếu thuộc scope)

Operational cache
  -> lifecycle ngắn riêng
  -> không tự kế thừa E nếu cache không cần chứng cứ

Audit/evidence vault
  -> purpose và quyền khác
  -> chỉ giữ phần chứng cứ đã duyệt

Export file / recipient copy
  -> policy và người nhận riêng
  -> cần review E riêng, không auto giữ mọi file
~~~

Nếu một hold yêu cầu giữ bản gốc, điều đó không tự yêu cầu **mọi cache, log và snapshot phân tích** cũng giữ theo hold.

## 6. Đơn vị áp dụng ngoại lệ: Asset, record, field, version và copy

Một ngoại lệ có thể quá rộng nếu chỉ gắn cho người hoặc tenant.

| Phạm vi | Ví dụ | Rủi ro nếu dùng quá rộng |
| --- | --- | --- |
| Toàn dataset | Một kho log của một sự kiện đã duyệt | Vô tình giữ log người không liên quan |
| Tenant | Một tập tài sản thuộc đơn vị cụ thể | Giữ nhiều nghiệp vụ ngoài case |
| Subject | Hồ sơ một người | Giữ mọi trường/bản sao dù chỉ cần một chứng từ |
| Record/case | Một đơn hàng đang tranh chấp | Hẹp hơn nhưng vẫn có trường thừa |
| Field/category | Chỉ bằng chứng giao nhận, không thông tin tiếp thị | Cần bảo đảm mapping đúng |
| File/document | Đúng file và version cần bảo toàn | Chứa metadata/attachment thừa cần review |
| Event/time range | Sự kiện trong khoảng điều tra đã xác minh | Mốc quá rộng làm giữ log không liên quan |
| Derived copy | Một bảng feature hoặc báo cáo có dữ liệu liên quan | Cần lineage để xác định phạm vi |
| Storage location | Object tại bucket/partition | Không đồng nhất mọi object trong bucket có cùng nghĩa vụ |

**Định danh exception** cần liên kết với một **scope selector có thể kiểm tra**, không chỉ mô tả tự do. Với dữ liệu đã đổi ID hoặc merge, phải quản lý lineage để không bỏ sót hoặc áp nhầm người khác.

### 6.1. Scope tối thiểu

Một tranh chấp về **chuyến giao A** không mặc định đòi giữ **mọi chuyến, toàn bộ số liên hệ của khách hàng, mọi dữ liệu sức khỏe và mọi phản hồi chăm sóc**. Owner và chuyên trách cần chọn **tài liệu/field thực sự có giá trị chứng cứ**.

## 7. Liên kết exception với mục đích và nhóm dữ liệu

Một exception có thể cần metadata:

| Thuộc tính | Giải thích |
| --- | --- |
| exception_id | Định danh ổn định, không chứa tên người |
| baseline_policy_ref/version | Lịch chuẩn đang bị điều chỉnh |
| exception_type | Preservation, shorten, technical delay... |
| authoritative_basis_ref | Quyết định/căn cứ đã được xác minh |
| approved_purpose | Mục đích cụ thể của ngoại lệ |
| owner / approver | Vai trò chịu trách nhiệm và phê duyệt |
| asset_selector | Dataset, record, field, version, thời gian |
| copy_selector | Kho/bản sao nào thực sự chịu tác động |
| data_category / label | Nhóm và mức nhạy cảm, provenance |
| effective_from | Khi nào ngoại lệ bắt đầu có hiệu lực |
| review_due | Khi nào phải xem lại, không nhất thiết là ngày tự xóa |
| release_condition | Điều kiện chấm dứt, người xác nhận |
| retention_action | Pause, restrict, shorten, preserve subset... |
| access_obligations | Masking, tách kho, cấm dùng/chia sẻ |
| downstream_obligations | Thông báo/đối soát recipient và bản sao |
| approval_evidence_ref | Chỉ tham chiếu, không sao chép tài liệu gốc rộng quyền |
| change_history | Ai, lúc nào, policy version, lý do |

Không cần chép toàn bộ chứng từ hoặc dữ liệu chủ thể vào bản ghi exception. Metadata như caseRef/assetRef vẫn có thể liên kết cá nhân, nên phải được phân loại, giới hạn quyền và retention.

## 8. Workflow phê duyệt ngoại lệ

Một quy trình có thể tổ chức:

~~~mermaid
flowchart TD
    A[Đề nghị exception] --> B[Xác định baseline + tài sản/copy]
    B --> C[Chứng minh purpose và căn cứ]
    C --> D[Giảm scope và chọn hành động]
    D --> E[Đánh giá tác động/nhãn/người nhận]
    E --> F{Có thẩm quyền và bằng chứng?}
    F -->|Không| G[NEEDS_REVIEW hoặc từ chối]
    F -->|Có| H[Phê duyệt có điều kiện]
    H --> I[Gắn rule/version và enforce]
    I --> J[Verify tại source, copy và ACL]
    J --> K[Review theo trigger và lịch]
    K --> L{Điều kiện giữ còn hiệu lực?}
    L -->|Có| M[Gia hạn có chứng cứ, thu hẹp nếu được]
    M --> K
    L -->|Không| N[Release exception]
    N --> O[Tính lại retention baseline và các exception khác]
    O --> P[Delete/restrict theo policy, đối soát bản sao]
    P --> Q[Audit và xác minh kết quả]
~~~

### 8.1. Ai quyết định?

- **Data owner** xác nhận tính cần thiết của tài sản cho nghiệp vụ.
- **Legal/compliance hoặc chuyên trách có thẩm quyền** xác minh yêu cầu bảo toàn, tranh chấp hay điều kiện đặc thù nếu áp dụng.
- **Security/privacy** đánh giá quyền, tác động, nhãn và khả năng tiết lộ.
- **System owner/SRE** xác nhận nơi lưu, kiểm soát kỹ thuật và tính khả thi.
- **Recipient owner** xác nhận phần copy bên nhận và thời hạn của bên nhận.

Không phải mọi ngoại lệ đều cần một hội đồng nhiều người. Mức phê duyệt nên tỷ lệ với **ảnh hưởng và quy trình tổ chức**, nhưng không cho một actor tự cấp **hold trên dữ liệu của người khác** chỉ bằng việc sửa field.

### 8.2. Khẩn cấp không đồng nghĩa tự động hợp lệ vô hạn

Trong một sự cố đang diễn ra, có thể cần **biện pháp bảo vệ tạm thời** theo quy trình đã phê duyệt trước khi hoàn tất review. Nhưng nó phải có **phạm vi, giới hạn quyền, chủ trách nhiệm, mốc đánh giá ngay sau đó** và không thay thế kết luận chính thức về nghĩa vụ giữ.

## 9. Các trạng thái exception

Một state machine giúp tránh nhầm **đề nghị giữ** với **hold đang có hiệu lực**:

~~~text
DRAFT
  -> REQUESTED
  -> UNDER_REVIEW
  -> APPROVED
  -> ACTIVE
  -> REVIEW_DUE
  -> RELEASE_PENDING
  -> RELEASED
  -> CLOSED

Nhánh khác:
REQUESTED -> REJECTED
UNDER_REVIEW -> NEEDS_EVIDENCE
ACTIVE -> SUPERSEDED_BY_SCOPED_EXCEPTION
ACTIVE -> ESCALATED_CONFLICT
RELEASE_PENDING -> RECONCILIATION_FAILED -> RETRY_OR_ESCALATE
~~~

**Không phải trạng thái REVIEW_DUE tự động xóa nghĩa vụ bảo toàn đang còn hiệu lực.** Nó là dấu hiệu phải có người xem lại. Với trường hợp có ngày kết thúc được quyết định rõ, có thể cấu hình tự thay đổi trạng thái **nếu quy trình và thẩm quyền cho phép**, nhưng không lấy ngày review thay cho ngày kết thúc một yêu cầu bảo toàn.

### 9.1. Chống evergreen exception

Một ngoại lệ “ACTIVE” không nên mất khỏi radar vì người phụ trách nghỉ việc hoặc ticket chưa đóng. Cần:

- owner và người thay thế;
- review_due/nhắc việc;
- tuổi ngoại lệ;
- trạng thái chứng cứ mới;
- lý do mỗi lần giữ tiếp;
- mức độ giảm scope sau từng review;
- cảnh báo khi thiếu approver hoặc điều kiện giải tỏa.

Mục tiêu không phải **xóa khi tới hạn review bằng mọi giá**, mà là **ngăn việc giữ quá mức không còn được ai kiểm soát**.

## 10. Xung đột nhiều quy tắc retention

Một tài sản có thể đồng thời chịu:

- baseline policy của hồ sơ giao dịch;
- exception bảo toàn một số chứng từ;
- yêu cầu xóa/hạn chế theo điều kiện áp dụng;
- policy riêng của log vận hành;
- retention của file export;
- chính sách về sự cố an ninh;
- quyền sử dụng bị thu hồi.

### 10.1. Không dùng “policy có ngày xa nhất luôn thắng”

Giả sử hồ sơ giao dịch A cần giữ một phần, nhưng **địa chỉ giao thô** đã hết mục đích, và một file staging không có căn cứ giữ. Nếu sử dụng ngày xa nhất để giữ mọi bản sao, dữ liệu sẽ bị kéo dài ngoài phạm vi.

Thay vì một số duy nhất, hệ thống nên tính **tập nghĩa vụ và trạng thái trên từng đơn vị dữ liệu**:

~~~text
Decision for asset/copy/purpose:
    preserve_obligations: [...]
    applicable_baseline_policies: [...]
    permitted_uses: [...]
    deletion_requests_or_early_disposal: [...]
    unresolved_conflicts: [...]
    effective_action: RETAIN_RESTRICTED | RETAIN_ACTIVE |
                      DELETE_ELIGIBLE | REVIEW_REQUIRED
~~~

### 10.2. Thứ tự kiểm tra được gợi ý

1. Xác thực asset, version, chủ thể và bản sao.
2. Xác định tất cả policies và exceptions **thực sự nằm trong scope**.
3. Kiểm tra trạng thái hiệu lực, authority và release.
4. Nếu có nghĩa vụ bảo toàn đã xác minh, **không tự xóa phần thuộc phạm vi bảo toàn**.
5. Tách các trường/bản sao không liên quan để tiếp tục áp baseline.
6. Kiểm tra mục đích sử dụng: hold **không tự cho phép phục vụ dữ liệu rộng**.
7. Nếu yêu cầu xóa mâu thuẫn với nghĩa vụ, chuyển reviewer có thẩm quyền; áp biện pháp hạn chế thích hợp trong thời gian chờ.
8. Nếu không còn yêu cầu giữ và đến mốc, lập kế hoạch xóa/reduce/correct theo policy.
9. Ghi decision/evidence và điều cần kiểm tra lại.

Đây là **quy trình ra quyết định**, không phải lời khẳng định về thứ bậc pháp luật ở bất kỳ khu vực nào.

## 11. Retention exception và yêu cầu xóa dữ liệu

Khi một cá nhân yêu cầu xóa, có thể có nhiều kết quả:

| Bối cảnh | Phương án xem xét | Lưu ý |
| --- | --- | --- |
| Dữ liệu không cần và không có yêu cầu giữ áp dụng | Xóa ở nguồn/bản sao hợp lệ | Xác minh chủ thể và phạm vi |
| Một phần hồ sơ cần giữ cho nghĩa vụ đã xác minh | Giữ phần đó với quyền hạn chế; xóa phần khác | Không giữ toàn profile |
| Có tranh chấp về quyền hoặc scope | Review và hạn chế sử dụng phù hợp | Không xóa hay từ chối mù |
| Dữ liệu sai được gắn nhầm người | Unlink/correct để tránh xóa nhầm tài sản của người khác | Xác minh cả hai chủ thể |
| File export đã tải bởi bên nhận | Dừng chia sẻ mới, thông báo/đối soát theo thẩm quyền | Không hứa xóa file client ngay |
| Backup không hỗ trợ xóa từng mục ngay | Ghi phạm vi và lịch backup; bảo vệ và reconcile restore | Không gọi kết quả xóa “toàn bộ” khi chưa chứng minh |

Quyền và nghĩa vụ cụ thể **phụ thuộc quy định và chính sách áp dụng**. Một exception không tự động là lý do từ chối mọi yêu cầu của chủ thể, và yêu cầu xóa cũng không tự động hủy mọi nghĩa vụ bảo toàn.

### 11.1. Xóa sớm có thể là kết quả tốt hơn

Một bản ghi ghi chú giao hàng chỉ được dùng một lần, không còn purpose, có thể cần **chấm dứt lưu sớm** trong khi hồ sơ đơn chính vẫn có nghĩa vụ lưu. Hãy mô hình hóa **early disposal** như một quyết định đúng phạm vi, không rút ngắn trái yêu cầu bảo toàn tài sản khác.

## 12. Tách lưu giữ khỏi quyền đọc, chia sẻ và khai thác

Khi một file nằm trong preservation hold, câu hỏi **ai được xem?** phải tách khỏi **có phải giữ không?**

| Hành động | Trường hợp giữ cho chứng cứ |
| --- | --- |
| Giữ file gốc trong vault có quyền | Có thể cần trong scope đã xác minh |
| Nhân viên vận hành xem raw file hàng ngày | Không tự cần |
| Gửi lại qua webhook cho đối tác | Không tự cho phép |
| Dùng file để analytics/AI training | Không tự cho phép |
| Copy sang staging để debug | Không tự cho phép |
| Chia sẻ một trích đoạn cho reviewer | Chỉ đúng người, mục đích, thời điểm |
| Masking khi hiển thị | Có thể dùng để giảm tiết lộ nếu đáp ứng nhiệm vụ |
| Lưu log mỗi lần truy cập | Nên là metadata tối thiểu, tránh sao chép evidence thô |
| Thu hồi quyền khi case đóng | Phải đánh giá ngay, độc lập với lịch hủy file |

### 12.1. Evidence vault

Với ngoại lệ nhạy cảm, có thể dùng **kho chứng cứ riêng**:

- danh mục tài sản và checksum/phiên bản;
- ACL hẹp và tách chức năng khỏi giao diện nghiệp vụ;
- mã hóa, bảo vệ khóa và audit theo threat model;
- không index nội dung raw vào search công khai;
- chỉ phục vụ xem theo case/purpose đã duyệt;
- review trạng thái hold/retention định kỳ;
- không cho mọi người tải file gốc chỉ vì biết đường dẫn.

Không bắt buộc mọi hệ thống phải có một sản phẩm vault riêng; điều quan trọng là **phân vùng quyền và mục đích có thể thực thi**.

## 13. Data minimization ngay trong ngoại lệ

Một ngoại lệ cũng phải tuân thủ nguyên tắc **đủ và cần**.

### 13.1. Thu hẹp theo loại thông tin

Ví dụ tranh chấp về thời điểm giao hàng có thể cần:

- mã đơn;
- thời điểm trạng thái đã ghi nhận;
- chứng từ giao nhận cụ thể;
- actor có liên quan và metadata phù hợp.

Nó không mặc nhiên cần:

- mọi thông tin thanh toán;
- toàn bộ lịch sử hỗ trợ khách hàng;
- dữ liệu sức khỏe không liên quan;
- raw access token;
- mọi ảnh hoặc tệp đính kèm từ những đơn khác;
- bản sao của mọi email khách hàng.

### 13.2. Phân tách chứng cứ tối thiểu

Nếu hợp lệ, có thể tạo một **bản trích có kiểm soát** thay giữ dataset cho mục đích vận hành. Nhưng nếu giá trị chứng cứ đòi **bản gốc**, không tự redact hoặc sửa một tài liệu bất biến làm mất tính toàn vẹn. Có thể giữ bản gốc trong khu vực chặt và phát bản đã che cho mục đích review khác.

### 13.3. Không tự hạ nhãn

Một file lưu vì hold vẫn có thể là Restricted; chuyển sang archive hoặc backup không làm thông tin bớt nhạy cảm. Masking/pseudonymization có thể giảm tiết lộ cho bản phát hành, nhưng lineage và khả năng liên kết cần đánh giá trước khi thay classification.

## 14. Lịch review và điều kiện release

**Review date** khác **release date**, và **release** khác **delete**.

| Khái niệm | Ý nghĩa |
| --- | --- |
| effective_from | Exception bắt đầu áp dụng |
| review_due | Mốc người có thẩm quyền phải xem lại |
| release_condition | Điều kiện để hủy hold/ngoại lệ |
| released_at | Mốc đã có quyết định release hợp lệ |
| deletion_eligible_at | Mốc/tình trạng có thể thực thi xóa sau khi xét mọi rule |
| actual_deleted_at | Bằng chứng xử lý ở một kho cụ thể |
| verified_at | Kiểm tra bản sao/đường đọc theo phạm vi |

### 14.1. Sau release, không tự xóa ngay mà không đánh giá

Khi hold kết thúc:

1. Kiểm tra có hold/exception hoặc baseline khác còn hiệu lực không.
2. Tính lại action theo từng copy và purpose.
3. Nếu tới hạn và không có nghĩa vụ giữ, bắt đầu xóa/reduce.
4. Nếu baseline vẫn cho phép giữ, tiếp tục đúng mục đích được duyệt, không kéo dài vì hold cũ.
5. Thu hồi quyền reviewer không còn cần.
6. Gửi sự kiện release/correction tới consumer, kiểm tra bản sao.
7. Ghi evidence đóng exception và kết quả áp policy.

**Hết hold không tự hủy một chứng từ đang chịu lịch lưu khác**, và cũng không có nghĩa mọi bản sao đã được xử lý.

## 15. Ngoại lệ tạm thời do hạn chế kỹ thuật

Một hệ thống có thể không hỗ trợ xóa từng row trong backup bất biến, data lake append-only hoặc một dịch vụ đã ngừng bảo trì. Đây là **khoảng cách thực thi (implementation gap)** cần quản trị, không phải giấy phép giữ vô thời hạn.

### 15.1. Mẫu deviation

~~~yaml
deviation_id: RET-TECH-DEMO-014
affected_store: backup_snapshot_archive
issue: fine_grained_delete_not_supported
data_scope_ref: scoped_deletion_request_set
baseline_policy_ref: approved_customer_data_retention
owner_role: backup_platform_owner
risk_owner_role: data_protection_owner
compensating_controls:
  - isolate_backup_access
  - prohibit_non_recovery_use
  - reconcile_deletions_before_restore_go_live
  - follow_approved_backup_lifecycle
review_due_ref: approved_technical_remediation_review
remediation_plan_ref: BACKUP-CAPABILITY-DEMO
status: TRACKED_DEVIATION
~~~

Không đưa thông tin cá nhân gốc vào deviation. Mốc review phải được chọn bởi owner, không tự dùng một lịch vô hạn. Khi giải pháp thay đổi, cập nhật trạng thái và kiểm chứng bản sao thực tế.

### 15.2. Biện pháp bù trừ không thay kết quả xóa

Mã hóa và hạn chế quyền có thể giảm tác động trong thời gian chờ, nhưng **không đồng nghĩa đã xóa**. Báo cáo cần trung thực:

- Đã xóa khỏi active database.
- Chưa xử lý vật lý bản immutable backup trước khi hết vòng đời.
- Có hạn chế truy cập và quy trình không tái phát sau restore.
- Có kế hoạch/owner và bước kiểm chứng còn mở.

## 16. Phân biệt legal hold, security incident và business case

Tên của case không quyết định tính hợp lệ của hold. Cần phân loại:

**Preservation/legal hold:** có căn cứ bảo toàn được cơ quan/bộ phận có thẩm quyền xác minh, phạm vi và điều kiện release rõ. Một khi còn hiệu lực, không tự gỡ chỉ do một timer.

**Security incident evidence:** lưu đủ bằng chứng phục vụ điều tra hoặc nghĩa vụ đã xác minh. Không tự giữ toàn bộ logs chứa dữ liệu người khác nếu chỉ một nhóm sự kiện liên quan. Khi incident đóng, xem lại nhu cầu và disposition.

**Business dispute:** một khiếu nại nghiệp vụ có thể yêu cầu lưu đúng sự kiện/chứng từ để giải quyết; không mặc nhiên có cùng hệ quả pháp lý với một legal hold.

**Product debugging:** thường chỉ nên cần dữ liệu giả, log metadata và tham chiếu chẩn đoán; không biến “bug chưa sửa” thành lý do giữ hồ sơ thật vô hạn.

### 16.1. Khi case mâu thuẫn

Nếu security muốn giữ, product muốn xóa và privacy nhận yêu cầu từ chủ thể, cần **cơ chế giải quyết xung đột bởi người có thẩm quyền**, có biện pháp hạn chế dùng trong thời gian review và ghi nhận phạm vi tạm. Không dùng trạng thái cuối cùng của ticket Jira hoặc mức độ ưu tiên sự cố làm chuẩn pháp lý.

## 17. Liên kết với data inventory và lineage

Không thể biết phạm vi exception nếu không biết dữ liệu đang ở đâu.

~~~mermaid
flowchart TD
    A[Asset và field inventory] --> B[Baseline retention policy]
    B --> C[Exception registry có scope]
    C --> D[Policy decision per asset/copy]
    D --> E[Active database]
    D --> F[Cache, search, materialized views]
    D --> G[Event, DLQ, analytics]
    D --> H[Export, object, attachment]
    D --> I[Backup, restore]
    D --> J[External recipient]
    E --> K[Evidence và trạng thái thực thi]
    F --> K
    G --> K
    H --> K
    I --> K
    J --> K
    K --> L[Review, release và reconciliation]
~~~

### 17.1. Thông tin lineage tối thiểu

Với asset gốc, cần biết:

- dữ liệu được thu từ nguồn/actor nào;
- phiên bản schema và nhãn;
- các phép biến đổi đã tạo ra dữ liệu dẫn xuất;
- bản export đã phát và người nhận;
- nơi lưu cache, index, file tạm, log, event, backup;
- retention policy và exception thực sự áp cho mỗi nơi;
- bằng chứng có/không có dữ liệu ở thời điểm kiểm chứng.

**Không tự nhân bản dữ liệu gốc vào inventory để dễ truy vết.** Dùng assetRef/manifest/locator với quyền phù hợp.

## 18. Database: Mô hình hóa scope và thực thi an toàn

Có thể tách các bảng/record logic:

~~~text
retention_policy(
  policy_ref, version, asset_category, purpose,
  trigger_ref, duration_ref, expiry_action, owner
)

retention_exception(
  exception_ref, baseline_policy_ref, type, state,
  basis_ref, purpose_ref, effective_from,
  review_due, release_condition_ref,
  approval_ref, policy_version
)

exception_scope(
  exception_ref, asset_ref, record_selector_ref,
  field_selector_ref, version_selector_ref,
  copy_selector_ref
)

retention_decision(
  asset_ref, copy_ref, decision_version,
  effective_action, policy_refs, evaluated_at
)

retention_execution(
  execution_ref, decision_version, target_ref,
  action, state, verified_at, evidence_ref
)
~~~

Đây là mô hình tham khảo. Không nên coi danh sách bảng là bắt buộc; quan trọng là **phân biệt rule, ngoại lệ, quyết định hiệu lực và kết quả xử lý**.

### 18.1. SQL minh họa để chặn xóa khi có hold còn hiệu lực

~~~sql
-- Minh họa logic phạm vi cơ bản.
-- Phải kiểm tra owner, copy, field selector, thời gian,
-- approval và những chính sách khác trong ứng dụng thật.
SELECT r.record_ref
FROM candidate_retention_deletes AS r
WHERE r.deletion_eligible = TRUE
  AND NOT EXISTS (
    SELECT 1
    FROM approved_exception_scopes AS s
    JOIN retention_exceptions AS e
      ON e.exception_ref = s.exception_ref
    WHERE s.record_ref = r.record_ref
      AND s.copy_ref = r.copy_ref
      AND e.state = 'ACTIVE'
      AND e.exception_type = 'PRESERVE'
  );
~~~

Query không đủ thay thế quyết định pháp lý/policy; nếu scope theo field, version hoặc predicate động, logic phải xét đầy đủ. Đặc biệt **không đặt quyền xóa chỉ dựa một cờ client**.

### 18.2. Tính nhất quán khi đặt hold và chạy deletion

Nếu một job deletion đang quét file thì hold vừa được duyệt, hai luồng có thể race. Hệ thống cần **precondition/version, transaction hoặc coordination phù hợp** tại điểm chọn và xóa, cùng audit quyết định. Một snapshot policy quá cũ có thể gây xóa khi exception đã active.

## 19. Policy-as-code cho retention exception

Ví dụ pseudo YAML sau mô tả chính sách; **không phải cú pháp sẵn có của một engine**:

~~~yaml
policy_id: retention_exception_governance
version: 3

defaults:
  unknown_asset_or_owner: review_required
  unapproved_new_exception: no_override
  unverified_preservation_basis: specialist_review
  expired_review_date: escalate_owner
  retention_exception_grants_access: false
  disclose_raw_data_in_audit: false

exception_types:
  PRESERVATION_HOLD:
    require:
      - verified_basis_ref
      - authorized_approver
      - scoped_asset_selector
      - review_due
      - release_condition
      - restricted_access_policy
    on_apply:
      - pause_eligible_disposal_within_scope
      - block_unapproved_ordinary_use
      - record_minimal_evidence
    on_release:
      - recalculate_all_applicable_retention
      - reconcile_copies_and_acl

  EARLY_DISPOSAL:
    require:
      - confirmed_purpose_end
      - no_conflicting_preservation_obligation
      - owner_approval
      - scoped_copy_selector
    on_apply:
      - schedule_authorized_deletion
      - verify_active_and_secondary_copies

  TECHNICAL_DEVIATION:
    require:
      - limitation_and_affected_store
      - compensating_controls
      - remediation_owner
      - review_due
    on_apply:
      - prevent_unauthorized_use
      - track_unresolved_delete_scope
      - reconcile_after_restore
    never_claim_fully_deleted_until_verified: true

enforcement:
  bind_to_policy_version: true
  verify_scope_before_disposition: true
  idempotent_execution: true
  copy_level_result_tracking: true
  minimize_audit_payload: true
  require_recheck_on_restore: true
  deny_unreviewed_scope_expansion: true
~~~

### 19.1. Chính sách bảo toàn không tự tạo quyền sử dụng

Field **retention_exception_grants_access=false** diễn đạt một nguyên tắc quan trọng: ngoại lệ chỉ thay đổi **disposition** trong scope cho phép; **read_raw, export, share_external, model_training** vẫn phải được phê duyệt độc lập.

## 20. Thuật toán ra quyết định có nhiều ngoại lệ

Giả mã dưới đây minh họa cách đánh giá, không tự thay thế quy trình pháp lý hoặc engine của tổ chức:

~~~text
function evaluateRetention(assetRef, copyRef, timeNow):
    asset = resolveTrustedAssetAndVersion(assetRef)
    copy = resolveManagedCopy(copyRef, asset)
    baselines = loadApplicableApprovedRetentionRules(asset, copy)
    exceptions = loadApplicableApprovedExceptions(
        asset, copy, timeNow
    )

    if asset unknown or owner missing or policy conflict:
        return REVIEW_REQUIRED_WITH_RESTRICTED_USE

    validated = []
    for exception in exceptions:
        if not verifiedAuthorityScopeAndState(exception):
            raiseReviewFinding(exception)
            continue
        validated.add(exception)

    obligations = derivePreservationObligations(validated, asset, copy)
    permittedUses = intersectAuthorizedPurposesAndRecipients(
        asset, copy, baselines, validated
    )

    if conflictingVerifiedRequirements(baselines, validated):
        return REVIEW_REQUIRED_WITH_NO_UNAPPROVED_DELETION

    if obligations require preservation:
        return RETAIN_RESTRICTED(
            preserveOnly = obligations.scopedData,
            access = permittedUses,
            nextReview = obligations.reviewEvents
        )

    disposition = evaluateBaselineAndEarlyDisposal(
        baselines, validated, asset, copy, timeNow
    )

    if disposition eligible for deletion:
        return DELETE_ELIGIBLE_WITH_COPY_RECONCILIATION

    return RETAIN_UNTIL_REVIEWED_RULE_APPLIES

# Quy trình thực tế cần xử lý:
# - xung đột có thẩm quyền, field/record scope,
# - concurrency, immutable stores, thời điểm trigger,
# - quyền của chủ thể và ngoại lệ pháp lý phù hợp.
~~~

### 20.1. Tại sao không tự dùng MAX(deadline)?

Một hold không có ngày kết thúc có thể chỉ có **release condition và review schedule**. Việc biến nó thành date giả sẽ dẫn tới **xóa nhầm** hoặc **giữ vĩnh viễn**. Trong những trường hợp có nhiều lịch số học đã xác nhận, ngày có thể là một yếu tố tính toán; nhưng quyết định cuối vẫn phụ thuộc scope, điều kiện và quyền.

### 20.2. Fail-safe không đồng nghĩa vô thời hạn

Khi registry lỗi, một hệ thống có thể **tạm hoãn hành động phá hủy không thể đảo ngược** để tránh xóa sai. Nhưng không để chế độ tạm đó trở thành exception vĩnh viễn; cần cảnh báo, owner, kiểm tra lại và khôi phục đánh giá ngay khi có thể. Với dữ liệu hết mục đích, phải hạn chế sử dụng trong lúc chưa xác minh.

## 21. Event và hệ thống phân tán: Áp dụng/giải tỏa hold

Một hệ thống có nhiều service cần phát tín hiệu thay đổi retention để downstream biết **bản sao nào phải giữ, dừng dùng hoặc được xử lý sau release**.

Ví dụ event tối thiểu:

~~~json
{
  "eventType": "RetentionExceptionActivated",
  "exceptionRef": "RET-EX-DEMO-021",
  "assetScopeRef": "SCOPE-DEMO-ORDER-09",
  "decisionVersion": 7,
  "action": "PRESERVE_SCOPED_EVIDENCE",
  "policyRef": "retention-exception-governance-v3"
}
~~~

Không mang chứng từ gốc hoặc giá trị cá nhân vào event. AssetScopeRef có thể liên kết dữ liệu nhạy cảm, cần quyền broker, retention và recipient cụ thể.

### 21.1. Outbox và idempotency

- Lưu state exception và outbox trong transaction phù hợp.
- Consumer xử lý event theo **exceptionRef + decisionVersion/eventRef**.
- Duplicate không tạo nhiều hold hoặc nhiều bản sao.
- Event release cũ không được gỡ một hold mới hơn.
- Khi consumer thất bại, giữ target ở **PENDING** và retry có kiểm soát.
- Reconcile trạng thái thực tế giữa producer và target.

### 21.2. Thứ tự sự kiện

~~~text
ExceptionActivated(v7)
ExceptionScopeNarrowed(v8)
ExceptionReleased(v9)

Consumer nhận v7, v9, rồi v8.
Không được để v8 tái kích hoạt hold đã release ở v9.
~~~

Version chỉ an toàn khi **nguồn event đáng tin** và trạng thái có rule xử lý. Không tự tin version lớn từ client không có quyền.

### 21.3. Release không có nghĩa “delete everything”

Một event release có thể chỉ yêu cầu consumer **tính lại retention**. Nếu nguồn vẫn có baseline giữ hợp lệ hoặc hold khác, consumer không được xóa mù. Nếu đã tới hạn và không có nghĩa vụ giữ, consumer mới tiếp tục disposition theo rule đã duyệt.

## 22. Cache, search index và materialized views

Ngoại lệ giữ không đồng nghĩa cache phải giữ dữ liệu để phục vụ UI.

| Kho | Vấn đề | Kiểm soát |
| --- | --- | --- |
| Cache ứng dụng | Dữ liệu thô vẫn truy cập được khi nghiệp vụ hết hạn | Invalidate/hạn TTL ngay theo purpose |
| Search index | Chỉ mục có raw text của chứng từ giữ | Loại hoặc phân vùng kết quả theo quyền; review index retention |
| Materialized view | Dataset cũ tiếp tục xuất báo cáo | Recompute/giảm scope khi purpose chấm dứt |
| Client offline cache | Bản sao trên thiết bị | Policy theo nhiệm vụ, đồng bộ và cleanup |
| Session store | Giá trị tạm chứa field nhạy cảm | TTL riêng, không kéo dài vì legal hold ở nguồn |
| CDN | File đã cache vẫn tải được | Purge/cache-control và phân phối theo quyền |

Nếu một bản gốc phải được bảo toàn, có thể giữ nó trong kho chứng cứ mà **xóa raw cache dùng cho truy cập thường ngày**, trừ khi bản cache có nghĩa vụ riêng đã được đánh giá.

## 23. Logs, traces, audit và sự cố an ninh

Logs thường có retention riêng và chứa thông tin ngoài dự kiến: raw request, token, địa chỉ, phone, file payload, stack trace và dữ liệu của người khác.

### 23.1. Bảo toàn evidence không có nghĩa giữ toàn bộ log không liên quan

Khi điều tra một sự cố, hãy xác định:

- thời gian sự kiện liên quan;
- hệ thống, actor, resource, correlation IDs;
- dòng log/metadata nào cần chứng minh điều gì;
- nhóm dữ liệu nhạy cảm xuất hiện trong log;
- liệu có thể giữ bản trích có chain-of-custody thay vì toàn bộ log;
- quyền reviewer, lịch review, điều kiện release;
- logging pipeline có đang tiếp tục ghi raw payload không.

Nếu cần bảo toàn log nguyên bản theo nghĩa vụ đã xác minh, giữ trong kho/ACL phù hợp và vẫn **ngừng thu thập raw không cần cho tương lai**.

### 23.2. Ví dụ audit exception

~~~json
{
  "event": "retention.exception.approved",
  "exceptionRef": "RET-EX-DEMO-021",
  "exceptionType": "PRESERVATION_HOLD",
  "scopeRef": "SCOPE-DEMO-ORDER-09",
  "basisRef": "APPROVAL-DEMO-015",
  "policyVersion": "v3",
  "reviewState": "ACTIVE",
  "copyCountReviewed": 4
}
~~~

Không log toàn bộ chứng từ bị giữ, danh sách khách hàng hoặc giá trị hồ sơ. Ngay cả ID và số lượng cũng có thể mang thông tin, nên phân quyền audit và giới hạn thời hạn.

## 24. Export, file, ảnh, PDF và dữ liệu phi cấu trúc

Một exception có thể liên quan chính xác **một phiên bản file**:

- PDF chứng từ, text layer và annotations;
- ảnh gốc và EXIF/thumbnail;
- OCR text, bounding boxes, bản crop;
- file CSV/XLSX export, sheet ẩn và metadata;
- attachment email/helpdesk;
- ZIP chứa nhiều file;
- bản được lưu trên laptop hoặc đối tác.

### 24.1. Phân biệt file gốc và bản phát hành

Ví dụ bản PDF gốc cần giữ vì tranh chấp, nhưng nhóm hỗ trợ chỉ cần **bản đã loại trường nhạy cảm** để giải thích trạng thái. Có thể giữ bản gốc trong vault và phát bản redacted có quyền riêng. Đừng che bằng overlay rồi nghĩ text layer đã bị xóa; bản redacted phải được kiểm chứng.

### 24.2. File export không tự chịu cùng hold với nguồn

Nếu một đơn thuộc preservation hold, không mặc nhiên cần giữ **mọi CSV đã xuất** hoặc mọi file tạm dùng để tạo báo cáo. Cần quyết định **bản nào là chứng cứ**, bản nào chỉ là bản sao dẫn xuất không cần, người nhận nào có thẩm quyền giữ.

### 24.3. File đã tải không tự thu hồi

Hết hạn signed URL hoặc xóa object chỉ chặn một số lượt tải mới; file trên máy người nhận có thể vẫn tồn tại. Với ngoại lệ release hoặc xóa, phải có **quy trình thông báo/đối soát người nhận** trong phạm vi có thể, không tuyên bố toàn bộ file ngoài tổ chức biến mất.

## 25. Backup và restore: Giữ đúng, không làm sống lại dữ liệu quá hạn

Backup thường có retention theo bản snapshot, không hỗ trợ xóa từng trường ngay trong bản bất biến. Một exception không nên biến backup thành kho dữ liệu nghiệp vụ thứ hai.

### 25.1. Các trạng thái cần phân biệt

- **Active data:** dữ liệu được phục vụ cho nhiệm vụ hiện tại.
- **Preserved evidence:** bản cần bảo toàn, quyền rất hẹp.
- **Recoverable backup:** bản phục hồi có vòng đời riêng, không dùng thường ngày.
- **Deleted from active:** giá trị đã bị xóa/loại khỏi nguồn đang hoạt động.
- **Deletion pending in backup:** bản backup chưa hết lifecycle hoặc chưa áp xử lý được.
- **Deletion reconciled after restore:** giá trị quá hạn không được tái phục vụ sau phục hồi.

### 25.2. Quy trình restore

~~~text
Restore vào vùng kiểm soát
    -> Khôi phục retention policy + exception registry
    -> Đồng bộ release, deletion và correction decisions mới nhất
    -> Áp các scope restrictions và tombstone cần thiết
    -> Rebuild cache/index/read models đúng state
    -> Kiểm chứng không tái phục vụ dữ liệu quá hạn
    -> Chỉ sau đó mở traffic cho hệ thống khôi phục
~~~

Nếu exception đã release sau thời điểm snapshot, restore không được tự tái kích hoạt nó. Ngược lại, nếu hold mới đã được duyệt sau snapshot, hệ thống khôi phục cần biết trước khi disposal. Registry/chứng cứ điều khiển không nên nằm duy nhất trong một bản backup đã lỗi thời.

### 25.3. Không hứa xóa tuyệt đối khi chưa kiểm chứng

Nếu có bản immutable backup chưa thể sửa ngay, báo cáo rõ **phạm vi active đã xóa, backup còn đến hết lifecycle, kiểm soát bù trừ và kế hoạch restore reconciliation**. Quy trình này không tự giải quyết mọi yêu cầu pháp lý; cần người có thẩm quyền đánh giá khi có xung đột.

## 26. Data warehouse, analytics, AI và dữ liệu dẫn xuất

Một ngoại lệ giữ bản chứng từ không tự cho phép dùng chứng từ đó để:

- huấn luyện mô hình AI;
- profiling khách hàng;
- thử nghiệm một hệ thống mới;
- nhân bản sang feature store;
- làm dữ liệu mẫu cho hội thảo;
- xuất raw data cho dashboard không liên quan.

### 26.1. Retention theo dẫn xuất

Một bảng aggregate, token, embedding hoặc feature vector có thể vẫn liên kết với người. Nếu nguồn được giữ vì hold nhưng bản dẫn xuất không cần, có thể cần xóa/giảm/hạn chế bản dẫn xuất theo policy riêng.

Nếu một kết quả phân tích là chứng cứ liên quan vụ việc đã duyệt, cần **xác minh tính cần và phạm vi giữ của chính kết quả đó**, không tự gắn hold toàn bộ warehouse.

### 26.2. Khi retention yêu cầu xóa dữ liệu từng dùng huấn luyện

Xóa hàng nguồn không bảo đảm mọi ảnh hưởng trong mô hình đã biến mất. Cần đánh giá lineage, dữ liệu huấn luyện, khả năng xử lý mô hình, trách nhiệm provider và phương án phù hợp với kỹ thuật/điều kiện áp dụng. **Không hứa machine unlearning hoàn toàn nếu chưa có bằng chứng**.

### 26.3. Dữ liệu kiểm thử

Staging/CI không được tự kế thừa một preservation exception của production làm lý do giữ snapshot dữ liệu thật. Ưu tiên **synthetic fixtures**. Nếu ngoại lệ phải dùng dữ liệu thật, cần phạm vi, owner, quyền, masking, thời hạn và cleanup riêng được duyệt.

## 27. Recipient và đối tác: Ngoại lệ có thể phải thông báo thế nào?

Một bên nhận đã có dữ liệu từ nguồn có thể đang giữ theo lifecycle khác. Khi scope thay đổi:

| Tình huống | Điều cần xem xét |
| --- | --- |
| Tạo preservation hold tại nguồn | Recipient có trách nhiệm bảo toàn phần nào không? Xác minh theo điều kiện riêng |
| Thu hẹp hold | Recipient có thể giải tỏa một phần không? |
| Release hold | Bên nhận cần áp baseline/exception của họ ra sao? |
| Xóa sớm dữ liệu ngoài nhu cầu | Có cần yêu cầu xóa hoặc dừng xử lý ở consumer không? |
| Thay provider | Bên cũ còn file, backup, logs gì? |
| Recipient có subprocessor | Nghĩa vụ và bằng chứng sẽ truyền tới đâu? |
| Recipient trả 200 cho webhook | ACK không phải bằng chứng mọi bản sao đã xử lý |
| Bên nhận có nghĩa vụ giữ riêng | Không tự xóa theo lệnh nguồn nếu conflict chưa được xác minh |

### 27.1. Thông điệp tối thiểu

~~~json
{
  "eventType": "RetentionScopeDecisionChanged",
  "decisionRef": "RET-DEC-DEMO-104",
  "assetScopeRef": "SCOPE-DEMO-ORDER-09",
  "decisionVersion": 9,
  "action": "RECALCULATE_RETENTION",
  "policyRef": "retention-exception-governance-v3"
}
~~~

Không phát kèm file thô hoặc dữ liệu nhạy cảm nếu recipient chỉ cần biết có quyết định mới. Mỗi recipient phải xác minh quyền, action, scope và version trước khi áp.

### 27.2. Trạng thái đối soát

~~~text
NOTIFIED -> ACKNOWLEDGED -> APPLIED -> VERIFIED
                 |
                 +-> REVIEW_REQUIRED / EXCEPTION_CONFLICT
NOTIFIED -> UNREACHABLE -> RETRY_OR_ESCALATE
~~~

**VERIFIED** chỉ ở phạm vi evidence có được. Không khẳng định đã xóa tất cả nếu đối tác chưa xác nhận hoặc không quan sát được bản đã tải.

## 28. Governance: Các vai trò và phân tách trách nhiệm

| Vai trò | Trách nhiệm chính |
| --- | --- |
| Data owner | Xác nhận nhu cầu, scope và tính tối thiểu |
| Retention policy owner | Duy trì baseline và loại dữ liệu áp dụng |
| Legal/compliance chuyên trách | Xác minh cơ sở/điều kiện giữ đặc thù khi cần |
| Security/privacy | Đánh giá tác động, quyền, nhãn và giới hạn chia sẻ |
| System owner | Triển khai, tránh race/restore và xác minh bản sao |
| Backup owner | Quản lý lifecycle backup và reconciliation sau restore |
| Recipient owner | Quản lý dữ liệu/bản sao downstream và xác nhận xử lý |
| Requester | Cung cấp lý do/evidence, không tự duyệt vượt quyền |
| Reviewer độc lập | Kiểm tra phạm vi và ngoại lệ quá hạn khi rủi ro cao |
| Audit function | Kiểm tra quyết định và kết quả dựa vào metadata phù hợp |

### 28.1. Tránh xung đột lợi ích

Người yêu cầu giữ dữ liệu vì thuận tiện xử lý nghiệp vụ không nên tự đặt **hold rộng vô thời hạn** rồi tự gia hạn mà không có review. Tùy tác động, có thể cần **separation of duties** hoặc reviewer độc lập. Không có một số người phê duyệt cố định phù hợp mọi tổ chức.

## 29. Test matrix: Ngoại lệ có hiệu lực hay không?

| Test case | Kỳ vọng |
| --- | --- |
| Baseline tới hạn, không có exception | Bắt đầu disposition đúng rule |
| Exception mới REQUESTED | Không tự thành legal/preservation hold ACTIVE |
| Hold ACTIVE đã phê duyệt đúng record | Không xóa phần record/version thuộc scope |
| Hold của case A | Không giữ toàn bộ dữ liệu case B |
| Hold chỉ một field | Field khác vẫn theo baseline khi phù hợp |
| Hold có review_due đã qua | Cảnh báo/escalate, không tự giải tỏa khi còn nghĩa vụ |
| Hold được release | Tính lại baseline và các hold khác |
| Hai hold trên cùng asset | Release một không xóa dữ liệu còn chịu hold khác |
| Early disposal yêu cầu xóa dữ liệu có hold | Chuyển conflict/review, không xóa mù |
| Bản cache không nằm scope hold | Hết hạn/cleanup theo policy cache |
| Export cũ không được xác định là chứng cứ | Không tự kéo dài vì hold ở nguồn |
| Thêm field vào schema | Không tự nhận hold trên field mới nếu chưa review |
| Actor không có quyền tự bật cờ hold | API/worker từ chối |
| Exception ID gửi lặp | Idempotency, không tạo nhiều lần giữ |
| Scope thay đổi khi job deletion chạy | Version/precondition ngăn quyết định cũ |
| Event release đến trước event active cũ | Consumer không tái kích hoạt sai |
| Provider chỉ ACK webhook | Chưa ghi VERIFIED |
| Backup được restore từ snapshot cũ | Đồng bộ registry/decisions trước phục vụ |
| Technical deviation tồn tại lâu | Cảnh báo review và owner remediation |
| Test fixture chứa production data | Không tự hợp thức hóa vì có exception nguồn |
| Log chứa raw file giữ | Không tạo bản sao thừa khi audit/retry |
| PDF redacted có text layer | Bản phát hành phải được kiểm chứng |
| Quyền đọc đã hết nhưng hold còn | Không cho truy cập thường ngày |
| Chuyển purpose sang AI/analytics | Không tự cấp quyền từ ngoại lệ giữ |
| Không rõ owner hoặc basis | Review, không mở scope ngoài thẩm quyền |

### 29.1. Given–When–Then

~~~text
Given:
  - đơn ORDER-DEMO-09 có một chứng từ liên quan tranh chấp
  - exception đã phê duyệt chỉ bao gồm chứng từ đó
  - cache vận hành và deliveryNote không nằm trong hold
When:
  - baseline retention tới hạn
Then:
  - chứng từ được giữ trong phạm vi có quyền hạn chế
  - cache và deliveryNote được xử lý theo policy riêng
  - role vận hành không tự được xem raw chứng từ
  - audit ghi exceptionRef, scopeRef và disposition

Given:
  - hai preservation exceptions E1 và E2 có phạm vi chồng lấn
  - E1 vừa được release
When:
  - hệ thống tính lại retention
Then:
  - không xóa phần dữ liệu E2 vẫn yêu cầu giữ
  - quyền và scope được đánh giá lại theo trạng thái mới
  - chỉ bản eligible được đưa vào deletion queue

Given:
  - backup cũ chứa dữ liệu đã xóa khi hold release
When:
  - restore vào vùng phục hồi
Then:
  - áp registry quyết định mới nhất, hạn chế và tombstone
  - không mở read path chứa dữ liệu quá hạn trước reconcile
  - ghi evidence các target đã kiểm tra
~~~

Test cần đi qua **policy registry → PDP/PEP → DB deletion job → event/outbox → cache/search → archive/file → backup/restore → recipient**; unit test so sánh deadline không đủ để bảo đảm đúng retention.

## 30. Monitoring: Phát hiện ngoại lệ kéo dài và rủi ro lưu quá mức

| Metric | Câu hỏi | Thận trọng |
| --- | --- | --- |
| Số exception ACTIVE theo type/category | Ngoại lệ tập trung vào loại nào? | Số cao có thể do kiểm kê tốt hơn |
| Tỷ lệ exception có owner/basis/approver | Quyết định có đầy đủ trách nhiệm? | Metadata không thay xác minh authority |
| Số review_due bị quá | Có hold nào không ai xem lại? | Không tự hủy hold chỉ vì quá ngày |
| Tuổi exception theo mức rủi ro | Ngoại lệ nào tồn tại lâu bất thường? | Một nghĩa vụ dài có thể hợp lệ |
| Scope rows/fields/bytes chịu exception | Có giữ rộng hơn nhu cầu? | Một record nhỏ có thể rất nhạy cảm |
| Số exception đã thu hẹp sau review | Có chủ động minimization? | Không tối ưu theo số bản bị xóa |
| Số conflict chưa giải quyết | Có yêu cầu retention mâu thuẫn? | Cần ưu tiên theo tác động |
| Số bản sao đang pending disposition | Chỗ nào chưa xử lý được? | Backup/đối tác cần phân biệt trạng thái |
| Tỷ lệ release có recalculation | Có bỏ qua baseline/hold khác không? | Cần test runtime |
| Số lần restore hồi sinh data quá hạn | Quy trình phục hồi có lỗi? | Cần diễn tập an toàn |
| Số technical deviations chưa có plan | Rủi ro đang được kéo dài? | Phải có owner và bước khắc phục |
| Số incident logs/raw values ngoài scope | Evidence có bị nhân bản? | Giám sát không tự ghi raw content |
| Tỷ lệ VERIFIED từng copy | Có bằng chứng thực thi? | Không đánh đồng ACK với VERIFIED |

**Không tối ưu bằng cách đóng càng nhiều exception càng tốt** nếu làm mất chứng cứ cần giữ. Mục tiêu là **mọi exception có lý do, scope, quyền và vòng đời quản trị, đồng thời không làm dữ liệu ngoài scope bị giữ thừa**.

## 31. Tình huống thực hành: Tranh chấp đơn giao hàng và backup bất biến

Một nền tảng thương mại có các tài sản:

~~~text
orders(
  order_ref, tenant_id, customer_ref,
  status, amount, created_at, completed_at
)

delivery_details(
  order_ref, delivery_address, recipient_phone,
  delivery_note, updated_at
)

delivery_evidence(
  evidence_ref, order_ref, document_object_ref,
  captured_at, verification_state
)

support_cases(
  case_ref, order_ref, category, status, owner_ref
)
~~~

Các bản sao khác:

- **Primary DB** giữ đơn, contact và ghi chú;
- **Shipping cache** có địa chỉ và số liên hệ của chuyến đã giao;
- **Object storage** có một file PDF xác nhận giao;
- **Data warehouse** có bảng thống kê đơn và vùng;
- **CSV export** do Operations từng tải;
- **Audit/trace** ghi mã sự kiện, có nơi ghi dư field;
- **Backup bất biến** có snapshot trước một số cập nhật;
- **Đối tác vận chuyển** đã nhận một subset dữ liệu.

Tình huống:

1. Đơn **ORDER-DEMO-09** đã giao; deliveryNote sắp hết retention chuẩn.
2. Phát sinh tranh chấp về **thời điểm giao và chữ ký xác nhận**, có căn cứ cần review một tài liệu giao nhận.
3. Nhân viên Support đề nghị gắn **hold toàn bộ CustomerProfile** “cho chắc”.
4. Backup hiện không hỗ trợ xóa từng row trong snapshot cũ.
5. Một yêu cầu xóa liên quan dữ liệu contact không cần thiết cũng đang chờ xử lý.
6. Người duyệt lo dữ liệu hết hạn bị tái tạo sau restore.

### 31.1. Phân tích nhu cầu

| Tài sản/bản sao | Có trực tiếp liên quan tranh chấp? | Quyết định tham khảo |
| --- | --- | --- |
| Order reference và mốc giao | Có thể cần | Giữ đúng phần được duyệt |
| PDF xác nhận giao đúng version | Có thể là chứng cứ chính | Preservation hold có scope và ACL hẹp |
| Delivery note tự do | Chưa thấy liên quan | Xử lý theo baseline nếu không có căn cứ giữ |
| Recipient phone | Có thể chỉ cần trong liên hệ đang hoạt động | Không tự đưa vào hold |
| Toàn bộ CustomerProfile | Quá rộng | Không phê duyệt hold tổng thể chỉ vì một case |
| Shipping cache sau giao | Không phải kho chứng cứ mặc định | Cleanup theo cache policy |
| Data warehouse aggregate | Có thể không liên quan chứng từ | Không kéo retention toàn warehouse |
| CSV Operations đã tải | Bản sao riêng | Đánh giá có phải evidence hay chỉ export cũ |
| Backup snapshot | Bản phục hồi có lifecycle riêng | Technical controls + restore reconcile |
| Đối tác | Đã có dữ liệu phục vụ giao | Xác minh phạm vi chia sẻ/giữ riêng |

Kết luận không được đưa ra chỉ dựa tên field; cần owner/chuyên trách xác nhận **chứng từ nào thực sự liên quan** và nguồn nghĩa vụ giữ nếu có.

### 31.2. Mẫu exception record

~~~yaml
exception_ref: RET-EX-DEMO-021
type: PRESERVATION_HOLD
state: ACTIVE
baseline_policy_ref: approved_delivery_evidence_lifecycle
basis_ref: VERIFIED-CASE-DECISION-DEMO
case_ref: CASE-DEMO-035
purpose_ref: scoped_dispute_evidence_preservation
scope:
  tenant_ref: TENANT-DEMO
  order_ref: ORDER-DEMO-09
  evidence_refs:
    - EVIDENCE-DEMO-007
  document_versions:
    - VERSION-DEMO-3
  excluded_categories:
    - marketing_profile
    - unrelated_support_history
approval:
  owner_role: delivery_data_owner
  reviewer_role: authorized_dispute_reviewer
  record_ref: APPROVAL-DEMO-015
lifecycle:
  review_due_ref: approved_dispute_review_checkpoint
  release_condition_ref: verified_case_preservation_end
  after_release: recalculate_all_applicable_rules
controls:
  ordinary_business_use: restricted
  evidence_access: case_authorized_only
  export_raw: separate_authorization_required
  audit_payload: metadata_only
~~~

Tên ref và trạng thái là giả định học tập, không chứng minh một hold pháp lý thực tế. Trong hệ thống thật, **ACTIVE** chỉ có sau khi thẩm quyền/căn cứ được xác minh.

### 31.3. Quy trình xử lý đề xuất

1. Không chấp thuận yêu cầu hold toàn CustomerProfile nếu không có căn cứ và scope cụ thể.
2. Xác minh case, tài liệu/version và nguồn quyết định bảo toàn.
3. Đưa đúng chứng từ vào vùng có kiểm soát hoặc đánh dấu scope đủ chặt, giữ hash/provenance khi cần.
4. Tách quyền evidence khỏi quyền xem thông tin vận hành thông thường.
5. Cho deliveryNote và cache không liên quan tiếp tục lifecycle đã duyệt.
6. Đánh giá riêng yêu cầu xóa contact; nếu không có nghĩa vụ giữ và mục đích đã chấm dứt, xử lý theo policy.
7. Ghi rõ technical deviation cho backup bất biến: quyền, lifecycle, không tái phục vụ sau restore và owner.
8. Phát event metadata scope đến những consumer thực sự cần, không gửi chứng từ raw cho mọi service.
9. Xác nhận các bản export/đối tác có hay không chịu exception, không tự nới rộng scope.
10. Đặt review_due, release condition và reviewer có thẩm quyền.
11. Khi case kết thúc, release theo quyết định; tính lại baseline và những hold khác, không xóa mọi thứ ngay.
12. Đối soát source/cache/file/backup/recipient, ghi VERIFIED/PENDING theo bằng chứng thực tế.

### 31.4. Những lỗi cố ý cần kiểm thử

- Support tự gắn legal_hold=true bằng API thông thường.
- Hold một file vô tình chặn xóa toàn tenant.
- Job deletion chạy với snapshot cũ khi hold vừa active.
- Release đến consumer trước event activate cũ.
- Restore backup làm sống lại deliveryNote đã xóa.
- Tài liệu có hold nhưng vẫn được đưa vào job AI training.
- Cache hết hạn nhưng bản evidence bị xóa nhầm vì dùng chung TTL.
- Exception hết review_due bị engine tự release dù nghĩa vụ còn.
- Một second hold đang active nhưng cleanup sau release first hold vẫn xóa.
- Audit ghi full PDF/phone thay vì metadata.
- Đối tác chỉ trả ACK mà dashboard đánh dấu VERIFIED.
- Một technical deviation không có kế hoạch khắc phục và cứ tự gia hạn.

### 31.5. Tiêu chí nghiệm thu

- Hold chỉ gắn đúng tài sản/version và scope được phê duyệt.
- Dữ liệu ngoài scope tiếp tục được minimization/xóa theo policy phù hợp.
- Quyền read/export/share không tự mở rộng vì hold.
- Review_due được nhắc và đánh giá, không dùng làm auto release mặc định.
- Khi release, hệ thống tính lại toàn bộ rule, không xóa sai phần thuộc hold khác.
- Backup restore không tái phục vụ dữ liệu đã hết hạn trước khi reconciliation.
- File, cache, log, archive, test và bên nhận có trạng thái disposition rõ.
- Audit ghi ai duyệt, lý do, scope, policy version và kết quả, không nhân bản raw evidence.
- Kết quả case ghi chính xác target đã VERIFIED và phần còn PENDING.
- Có bộ regression test chống scope creep, stale decision và indefinite exception.

### 31.6. Câu hỏi tự kiểm tra

1. Retention exception khác retention schedule chuẩn ở đâu?
2. Vì sao preservation hold không có nghĩa tiếp tục được dùng dữ liệu cho marketing?
3. “Review due” và “release condition” khác nhau thế nào?
4. Tại sao không dùng MAX của mọi deadline để quyết định giữ toàn bộ profile?
5. Làm sao xác định một field/cache có thực sự thuộc scope hold?
6. Một case cần PDF chứng từ có tự phải giữ tất cả CSV cũ không?
7. Khi release E1 nhưng E2 còn active, hệ thống phải làm gì?
8. Đối với backup bất biến, phải báo cáo trạng thái xóa ra sao cho trung thực?
9. Vì sao ACK từ đối tác chưa đủ để ghi VERIFIED?
10. Những biện pháp nào ngăn một exception tồn tại vô hạn không có owner?
11. Nếu case đang mở nhưng người request không có thẩm quyền legal hold, xử lý thế nào?
12. Khi mục đích vận hành chấm dứt, có thể giữ bản gốc làm evidence nhưng xóa cache không?
13. Vì sao token/aggregate hoặc log metadata cũng cần phân loại và retention?
14. Test nào chứng minh hold không làm nới quyền truy cập raw?

## 32. Checklist review Retention exception

Trước khi kích hoạt hoặc gia hạn một exception, đối chiếu:

- **Baseline:** Đã xác định retention rule đang áp dụng và version.
- **Purpose:** Ngoại lệ phục vụ mục đích cụ thể, không chỉ “cần để dự phòng”.
- **Basis/authority:** Nguồn quyết định được xác minh bởi vai trò có thẩm quyền.
- **Type:** Preservation, early disposal hay technical deviation được phân biệt.
- **Owner:** Có người chịu trách nhiệm và người thay thế khi vắng.
- **Scope:** Chọn đúng record/field/version/copy/time, không giữ cả dataset theo mặc định.
- **Sensitivity:** Data category, classification và lineage đã được review.
- **Approval:** Có người phê duyệt phù hợp với tác động, tách khỏi requester khi cần.
- **Access:** Hold không tự mở quyền đọc, export hoặc chia sẻ.
- **Minimization:** Có thể tách chứng cứ tối thiểu khỏi dữ liệu nghiệp vụ không cần?
- **Effective state:** Đã phân biệt REQUESTED, ACTIVE, REVIEW_DUE, RELEASED.
- **Review:** Có review_due và cơ chế escalation nếu quá hạn.
- **Release:** Có release condition và người có quyền xác nhận.
- **Conflicts:** Yêu cầu xóa/giữ mâu thuẫn đã được review, không giải bằng date max mù.
- **Enforcement:** API/DB/jobs có version/precondition và chặn scope creep.
- **Downstream:** Event, warehouse, search, cache, provider, file đã được đối soát.
- **Backups:** Lifecycle và restore reconciliation được xác định.
- **Technical gap:** Có controls, remediation owner, review và báo cáo trung thực.
- **Nonproduction:** Không auto giữ dữ liệu thật trong staging/QA vì hold nguồn.
- **Audit:** Chỉ metadata cần, không chép raw evidence vào log.
- **Verification:** Có evidence thực thi per-copy và trạng thái PENDING/VERIFIED.
- **Change control:** Gia hạn, thu hẹp, chuyển owner hoặc kết thúc đều có version.
- **Exit action:** Sau release tính lại baseline/other holds và cleanup đúng scope.

## 33. Tổng kết

**Retention exception** là một cơ chế quản trị ngoại lệ đối với **lịch lưu giữ chuẩn**, không phải tấm vé giữ dữ liệu vô thời hạn. Nó có thể bảo toàn chứng cứ cần thiết, cho phép xử lý sớm bản sao không còn mục đích hoặc ghi nhận một hạn chế kỹ thuật có biện pháp bù trừ. Mọi exception đều phải có **căn cứ được xác minh, người chịu trách nhiệm, scope tối thiểu, quyền hạn chế, điều kiện review/release và bằng chứng thực thi**.

Chuỗi thực hành là **xác định baseline → xác minh lý do và thẩm quyền → thu hẹp asset/field/record/copy → phê duyệt → thực thi qua policy và version → giới hạn sử dụng/chia sẻ → theo dõi bản sao/log/backup/recipient → review và release → tính lại mọi rule còn áp dụng → xóa hoặc giữ đúng phần → xác minh kết quả**.

Một hệ thống đạt yêu cầu khi **không xóa nhầm dữ liệu phải được bảo toàn**, đồng thời **không giữ thừa hoặc dùng sai mục đích dữ liệu không thuộc ngoại lệ**, và kết quả tại từng kho/bản sao được ghi nhận trung thực, có thể kiểm chứng. Đây là cách liên kết **retention, phân loại, tối thiểu hóa, bảo mật và quyền riêng tư** trong cùng một vòng đời dữ liệu.

