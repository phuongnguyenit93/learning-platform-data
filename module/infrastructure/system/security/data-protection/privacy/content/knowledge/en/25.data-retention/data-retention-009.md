# Đồng bộ chính sách lưu trữ giữa hệ thống

## 1. Vấn đề: xóa ở hệ thống chính nhưng dữ liệu vẫn còn khắp nơi

Một nền tảng học trực tuyến quy định **tiến độ học** chỉ được giữ trong thời hạn phù hợp với mục đích cung cấp dịch vụ và các nghĩa vụ áp dụng. Một học viên kết thúc tài khoản, dữ liệu ở database chính được xử lý theo chính sách, nhưng:

- **Data warehouse** tiếp tục giữ các sự kiện học tập cũ.
- **Search index** vẫn trả kết quả từ hồ sơ đã không còn được phép sử dụng.
- **Cache/CDN** còn response gắn với tài khoản.
- **Queue và dead-letter** chứa thông điệp sẽ được xử lý khi worker chạy lại.
- **Backup/snapshot** có khả năng khôi phục dữ liệu từ thời điểm trước khi xóa.
- **Email processor** vẫn giữ danh sách người nhận và lịch sử gửi.
- **Error tracker** có log chứa email hoặc nội dung form.
- **Feature store/AI** còn nhãn và embedding liên kết người học.
- **Báo cáo CSV** từng xuất ra bộ phận vận hành chưa được xử lý.

Nếu chỉ áp thời hạn trên một bảng dữ liệu gốc, chính sách lưu trữ sẽ không được thực thi xuyên vòng đời. **Đồng bộ chính sách lưu trữ giữa hệ thống** là năng lực bảo đảm **mỗi bản thể và luồng xử lý dữ liệu** áp dụng thời hạn, mốc bắt đầu, mục đích, ngoại lệ hợp lệ, mức tiếp cận và hành động hết hạn nhất quán với một **quyết định quản trị có thẩm quyền**, dù công nghệ và bên nhận khác nhau.

Bài thuộc chương **Lưu trữ và thời hạn** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, phục vụ mục tiêu bảo vệ quyền riêng tư trong toàn bộ vòng đời: xác định mục đích, giảm thu thập, minh bạch, quyền chủ thể, Privacy by Design, chia sẻ dữ liệu, lưu giữ/xóa và đánh giá tác động quyền riêng tư.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân biệt **retention policy, disposal, deletion, restriction, archival, backup và legal hold**.
2. Xác định **retention trigger** và thời điểm hết hạn theo mục đích, loại dữ liệu và luật, không tự đặt một TTL chung.
3. Thiết kế **canonical retention policy** có version/owner, mapping tới từng data product và hệ thống.
4. Lập bản đồ **copies và descendants** ở database, replica, log, cache, queue, BI, export, AI, vendor và backup.
5. Chuyển chính sách nghiệp vụ thành **enforcement contract** cho từng hệ thống.
6. Thiết kế **orchestration**, event/outbox, batch reconciliation, idempotency và xác nhận kết quả đa hệ thống.
7. Quản trị **legal hold, hạn chế xử lý, quyền xóa, những nghĩa vụ giữ hợp lệ và mâu thuẫn giữa policies**.
8. Kiểm chứng đồng bộ qua **restore, retry, error handling, stale cache, offline clients và vendor acknowledgments**.
9. Xây **monitoring, KPI, incident response, policy-change review và PIA/DPIA** theo rủi ro.
10. Đánh giá tính hiệu quả bằng **bằng chứng dữ liệu không còn được xử lý ngoài phạm vi** thay vì chỉ dựa vào trạng thái ticket.

> **Giới hạn pháp lý:** GDPR được nêu làm ví dụ nguyên tắc chứ không tạo ra một thời hạn lưu chung áp dụng cho mọi nước hoặc hoạt động. Luật Việt Nam và các nước, nghĩa vụ chứng từ, giáo dục, thuế, tranh chấp và hợp đồng có thể yêu cầu điều kiện khác nhau. Một quyết định xóa, giữ, ẩn danh hoặc hạn chế phải được xem theo **mục đích, loại dữ liệu, cơ sở/điều kiện xử lý và nghĩa vụ hiện hành**. Không dùng ví dụ kỹ thuật trong bài để tự kết luận một thời hạn pháp lý cụ thể.

## 2. “Đồng bộ” không có nghĩa tất cả hệ thống phải xóa cùng một giây

Trong hệ thống phân tán, một record có thể tồn tại ở nhiều trạng thái và vòng đời khác nhau.

| Hệ thống | Bản dữ liệu | Khả năng áp dụng retention |
| --- | --- | --- |
| Primary relational DB | Record nghiệp vụ | Có thể xóa/cập nhật theo hàng và policy |
| Read replica | Bản đồng bộ | Theo replication + kiểm tra lag |
| Cache/CDN | Bản response/fragment | TTL, invalidation hoặc purge |
| Search index | Document/chunk | Delete/update index và kiểm tra consistency |
| Message queue | Event chứa dữ liệu | TTL, consumer gate, purge/replay controls |
| Data warehouse | Raw event, fact, materialized view | Partition expiry, row-level deletion, refresh |
| Object storage | File upload và versions | Lifecycle rules, delete all applicable versions |
| Backup | Snapshot/PITR | Hạn backup, bảo vệ truy cập, restore reconciliation |
| SaaS vendor | Bản sao ở bên xử lý | Contract, API, rights workflow, proof/limitations |
| Audit/security log | Metadata phục vụ an toàn/giải trình | Retention và quyền riêng biệt, tối thiểu hóa |
| AI data | Prompt, output, embedding, feature | Hạn riêng, lineage và xóa/hạn chế liên quan |
| Local export | File đã tải/in/chuyển | Export control, endpoint/recipient governance |

**Nhất quán về chính sách** nghĩa là các hệ thống phải thực thi **đúng nghĩa vụ, đúng trạng thái, đúng độ trễ được kiểm soát và có bằng chứng**, chứ không phải mọi dạng dữ liệu đều có một kỹ thuật xóa giống nhau.

### 2.1. Ví dụ độ trễ có kiểm soát

Một hệ thống cache có TTL ngắn và bị vô hiệu hóa khi quyền thay đổi; một kho backup có vòng quay snapshot theo chính sách được duyệt và cơ chế restore reconciliation; một vendor có quy trình xóa trong khoảng nghĩa vụ được xác định. Ba cơ chế có thể khác nhau, nhưng tất cả phải **phù hợp với yêu cầu xử lý và không dùng dữ liệu sau khi đã mất quyền/mục đích** ngoài điều kiện hợp lệ.

### 2.2. Tránh hai cực đoan

- **“Cứ xóa ngay mọi thứ”** có thể làm hỏng chứng từ, backup, legal hold hoặc khả năng khôi phục hợp lệ.
- **“Cứ giữ vì sau này có thể cần”** làm tăng bản sao, mục đích thứ cấp, chi phí và rủi ro.

Mục tiêu là **giữ đủ, đúng lý do, trong thời hạn có thể giải trình và xử lý khi không còn cần**.

## 3. Các thuật ngữ phải tách bạch

| Thuật ngữ | Bản chất | Sai lầm thường gặp |
| --- | --- | --- |
| **Retention** | Quy tắc giữ dữ liệu cho mục đích/nghĩa vụ trong khoảng hợp lệ | Coi mọi record có cùng TTL |
| **Retention schedule** | Bảng loại dữ liệu, trigger, thời hạn, disposal và ngoại lệ | Chỉ viết trong PDF rồi không áp dụng |
| **Expiry/expiration** | Thời điểm hoặc điều kiện dữ liệu hết thời hạn sử dụng/lưu | Chỉ kiểm tra theo ngày tạo |
| **Deletion/erasure** | Loại bỏ dữ liệu trong phạm vi cần và khả thi theo nghĩa vụ | Xóa primary rồi tuyên bố toàn bộ đã xóa |
| **Disposal** | Quy trình xử lý cuối vòng đời: xóa, hủy, ẩn danh hiệu quả hoặc biện pháp thích hợp | Đồng nhất tất cả với soft-delete |
| **Archival** | Chuyển sang lưu trữ riêng vì mục đích/nghĩa vụ | Gọi “archive” để tiếp tục dùng cho marketing |
| **Restriction** | Giới hạn một số hoạt động xử lý theo điều kiện | Coi hạn chế luôn phải xóa |
| **Legal hold** | Tạm giữ dữ liệu khi có nghĩa vụ/yêu cầu hợp lệ | Dùng nhãn hold vô hạn không có owner |
| **Backup retention** | Hạn/lịch giữ snapshot và dữ liệu khôi phục | Xóa backup tùy tiện gây mất khả năng DR |
| **Immutable record** | Tài liệu được bảo vệ chống sửa/xóa trong phạm vi nhất định | Tưởng immutable miễn mọi nghĩa vụ privacy |
| **Pseudonymization** | Thay định danh bằng mã, vẫn có thể liên kết | Tuyên bố đã vô danh |
| **Anonymization** | Làm dữ liệu không còn nhận dạng cá nhân theo tiêu chí và bối cảnh phù hợp | Chỉ hash email rồi gọi anonymous |
| **Data lineage** | Quan hệ nguồn–biến đổi–đích | Chỉ theo dõi bảng gốc |
| **Retention orchestration** | Điều phối thực thi chính sách qua hệ thống | Tin một cron job là đủ |
| **Deletion tombstone** | Dấu trạng thái để ngăn tái xuất hiện sau đồng bộ/restore | Giữ tombstone chứa full hồ sơ vô hạn |
| **Reconciliation** | Đối chiếu chính sách và trạng thái thực tế, sửa sai lệch | Xem queue gửi thành công là đã xong |

### 3.1. “Không được sử dụng nữa” khác “không tồn tại”

Khi dữ liệu đang phải giữ vì nghĩa vụ hợp lệ nhưng không được dùng cho mục đích khác, cần **giới hạn quyền và workflow**, không mặc nhiên phá bản ghi. Ngược lại, việc không dùng record ở UI không có nghĩa đã xử lý retention nếu nó vẫn được nhân bản và truy vấn ở warehouse.

## 4. Nguyên tắc pháp lý và Privacy by Design

Trong phạm vi GDPR, một số điều khoản minh họa cho retention governance:

- **Điều 5(1)(b):** giới hạn mục đích.
- **Điều 5(1)(c):** tối thiểu hóa dữ liệu.
- **Điều 5(1)(e):** giới hạn lưu giữ; dữ liệu được giữ ở dạng cho phép nhận dạng không lâu hơn mức cần cho mục đích, với quy tắc cụ thể cho một số hoạt động lưu lâu hơn trong điều kiện luật.
- **Điều 5(1)(f):** bảo vệ tính toàn vẹn và bí mật.
- **Điều 5(2):** trách nhiệm giải trình.
- **Điều 6 và Điều 9** khi liên quan: căn cứ/điều kiện cho hoạt động xử lý.
- **Điều 12–18, 21:** quyền và thủ tục liên quan; trong đó Điều 17 quy định quyền xóa trong những trường hợp và ngoại lệ cụ thể, Điều 18 về hạn chế xử lý.
- **Điều 25:** bảo vệ dữ liệu ngay từ thiết kế và mặc định, bao gồm thời gian lưu.
- **Điều 28(3)(g):** trong quan hệ controller–processor thuộc phạm vi, quy định xử lý trả lại/xóa khi kết thúc cung cấp dịch vụ theo lựa chọn của controller, trừ trường hợp luật phù hợp yêu cầu lưu.
- **Điều 30:** hồ sơ hoạt động xử lý, với thông tin về khoảng thời gian dự kiến xóa các nhóm dữ liệu khi có thể theo điều kiện áp dụng.
- **Điều 32:** biện pháp bảo mật phù hợp rủi ro.
- **Điều 35:** DPIA khi hoạt động có khả năng dẫn đến rủi ro cao theo luật áp dụng.

### 4.1. Không có “GDPR bắt xóa mọi dữ liệu sau 30 ngày”

Không tự đặt một thời hạn bất biến. Thời hạn phụ thuộc **loại dữ liệu, mục đích, căn cứ/điều kiện, nhu cầu có thể chứng minh và các nghĩa vụ khác**. Một event kỹ thuật, chứng từ tài chính và hồ sơ kết quả học không nhất thiết cùng thời hạn.

### 4.2. Ngoại lệ cần có cơ sở và giới hạn

Một legal hold hợp lệ hoặc nghĩa vụ giữ có thể làm dữ liệu cần tồn tại lâu hơn thời hạn thông thường; nhưng dữ liệu được giữ phải **giới hạn mục đích, quyền truy cập, thời điểm xem lại và lý do**. Không dùng một cờ “hold=true” tự tạo để giữ toàn bộ dữ liệu vô hạn.

### 4.3. Minh bạch phải gắn thực tế

Nếu thông báo quyền riêng tư mô tả một khoảng lưu hoặc tiêu chí xác định thời hạn, nhưng warehouse và vendor giữ lâu hơn đáng kể mà không có điều kiện phù hợp, vấn đề không chỉ là cron job lỗi mà còn là **minh bạch, hợp đồng và quyền của chủ thể**.

## 5. Retention policy có nhiều chiều, không chỉ thời hạn

Một chính sách nên trả lời:

1. **What:** Loại dữ liệu/nhóm trường nào?
2. **Whose:** Dữ liệu của ai, tenant nào, độ tuổi/vai trò nào nếu cần?
3. **Why:** Mục đích xử lý và nghĩa vụ nào?
4. **When starts:** Thời điểm bắt đầu tính hạn?
5. **How long:** Thời hạn hoặc tiêu chí xác định?
6. **What changes:** Điều kiện gia hạn, rút, kết thúc, sửa?
7. **Where:** Hệ thống/bản sao nào có liên quan?
8. **What action:** Xóa, lưu có hạn chế, tổng hợp, ẩn danh hiệu quả, trả lại?
9. **Exceptions:** Legal hold, nghĩa vụ giữ, tranh chấp hoặc điều kiện hợp pháp khác?
10. **Who approves:** Owner và người có thẩm quyền?
11. **How to verify:** Kết quả và chứng cứ nào?
12. **How to notify/rights:** Người dùng và processor/subprocessor được điều phối ra sao?

### 5.1. Không chọn thời hạn dựa duy nhất ngày tạo

Tiến độ học có thể cần tính từ **kết thúc quan hệ học hoặc một sự kiện nghiệp vụ được duyệt**. Một file debug có thể tính từ thời điểm **log được tạo**. Hồ sơ yêu cầu quyền có thể cần thời hạn riêng theo nghĩa vụ giải trình. Một record cập nhật hằng ngày không nên được giữ vô hạn chỉ vì **updated_at liên tục thay đổi**.

### 5.2. Nhiều bản sao nhưng một nguyên tắc xử lý

Một hồ sơ đã hết mục đích và không có lý do giữ hợp lệ cần được xem tại **primary, downstream ETL, search, vendor và bản sao**. Phương thức thực hiện có thể khác, nhưng không được giữ một bản copy tiện lợi cho mục đích cũ rồi gọi đó là “ngoại lệ kỹ thuật”.

## 6. Data classification và mục đích là đầu vào bắt buộc

Retention không thể xác định đúng chỉ bằng tên bảng. Một bảng **users** có thể chứa:

- Email liên hệ tài khoản.
- Tùy chọn thông báo.
- Điểm xác thực tài khoản.
- Dữ liệu phục vụ hóa đơn.
- Ghi chú hỗ trợ có thể nhạy cảm.
- Metadata đăng nhập.
- Trạng thái thực hiện quyền.
- Nhãn được suy diễn từ hành vi.

Các trường có thể có **mục đích, chủ thể, nghĩa vụ và thời hạn khác nhau**. Thiết kế một lịch “users giữ 5 năm” cho mọi trường thường khó chứng minh necessity.

### 6.1. Phân lớp khi cần

| Data class | Mục đích minh họa | Trigger minh họa | Lưu ý |
| --- | --- | --- | --- |
| Account contact | Vận hành tài khoản | Kết thúc quan hệ hoặc sự kiện phù hợp | Có thể còn nghĩa vụ riêng |
| Learning progress | Tiếp tục học/cấp kết quả | Sự kiện hoàn tất/đóng hồ sơ theo policy | Phân biệt raw events và kết quả cần lưu |
| Assignment content | Nộp/chấm bài | Hoàn tất nhiệm vụ và nghĩa vụ liên quan | Có dữ liệu người thứ ba |
| Support ticket | Giải quyết yêu cầu | Case closure/điều kiện liên quan | Free text có thể nhạy cảm |
| Transactional email log | Theo dõi gửi/khắc phục lỗi | Thời điểm gửi/đóng vấn đề | Không cần giữ full body nếu metadata đủ |
| Security logs | Bảo đảm an toàn/điều tra | Event timestamp | Cần xem nghĩa vụ và rủi ro riêng |
| Optional analytics | Đo lường được duyệt | Event capture/điều kiện được đánh giá | Không tự thừa hưởng thời hạn từ core service |
| Billing records | Chứng từ/đối soát | Mốc nghiệp vụ theo luật | Không tự xóa theo account closure |
| DSAR evidence | Chứng minh thực hiện quyền | Case resolution hoặc mốc phù hợp | Metadata tối thiểu |
| AI prompt/feature | Trả lời/gợi ý theo mục đích | Session/feature lifecycle | Có thể chứa dữ liệu suy diễn |

**Không có số năm/ngày cố định trong bảng** vì chính sách phải dựa vào đánh giá cụ thể của tổ chức.

## 7. Xác định trigger và retention clock chính xác

Một số loại sự kiện mở đầu đồng hồ lưu giữ:

- **Record created:** khi event/log hình thành.
- **Business transaction completed:** khi giao dịch kết thúc.
- **Course completed:** khi khóa học kết thúc.
- **Account closed:** khi quan hệ dịch vụ đóng.
- **Case closed:** khi giải quyết xong ticket.
- **Contract terminated:** khi xử lý theo hợp đồng kết thúc.
- **Last necessary use:** chỉ khi có tiêu chí rõ, tránh gia hạn vô hạn.
- **Consent-related state change:** khi hoạt động dựa trên sự đồng ý thay đổi theo điều kiện.
- **Legal obligation event:** một mốc theo luật áp dụng.
- **Disposition approval:** khi hoàn tất đánh giá xác minh điều kiện xử lý.
- **Superseded version:** khi tài liệu/đối tượng được thay phiên bản.

### 7.1. Sai lầm của updated_at

~~~text
record.created_at = 2024-01-01
record.last_user_action_at = 2024-07-01
record.last_internal_etl_at = 2026-11-30

Sai nếu retention trigger = updated_at mà ETL liên tục ghi lại
→ hồ sơ không bao giờ hết hạn dù người dùng đã ngừng hoạt động.
~~~

Nên tách **business-relevant trigger** khỏi thời điểm đồng bộ, truy vấn, sửa metadata hoặc chạy backfill kỹ thuật.

### 7.2. Khi thời điểm bắt đầu chưa rõ

Không tự suy ra một mốc làm dữ liệu được giữ lâu hơn không giới hạn. Tạo trạng thái **RETENTION_TRIGGER_UNKNOWN**, gắn owner để bổ sung hoặc xử lý theo chính sách an toàn đã được duyệt. Với dữ liệu nhạy cảm, tránh fail-open thành lưu vô hạn.

### 7.3. Thay đổi timezone và precision

Đồng bộ hệ thống phải quy định **timestamp normalization**, ví dụ lưu thời điểm chuẩn có timezone, không dùng một local date mơ hồ để tính expiry trong nhiều region. Với luật dựa trên ngày dương lịch hoặc sự kiện nghiệp vụ, logic cần thể hiện rõ **ngày, timezone thẩm quyền, boundary và điều kiện**.

## 8. Canonical retention schedule: một nguồn chính sách có thẩm quyền

Một **retention schedule chuẩn** là bộ quyết định đã được đánh giá và phiên bản hóa về từng data class/use case. Nó không nhất thiết nằm trong một database duy nhất, nhưng phải có **nguồn sự thật/owner được công nhận** và cơ chế phân phối tới nơi thực thi.

~~~yaml
# Mẫu cấu trúc, không đặt thời hạn pháp lý cho tổ chức thật.
policy_id: learning-progress-retention
policy_version: 4
data_class: learner_progress
purpose_ids:
  - resume_learning
  - course_assessment
scope:
  subject_categories:
    - enrolled_learners
  tenant_applicability: per_contract_and_law
retention:
  trigger: course_record_finalized
  duration: APPROVED_DURATION_REQUIRED
  calculation: calendar_or_instant_rule_to_be_specified
  timezone: configured_legal_business_timezone
disposition:
  primary: delete_or_permitted_anonymize_as_assessed
  downstream: propagate_and_reconcile
  backup: managed_expiry_and_restore_reconciliation
conditions:
  legal_hold: reviewable_only_when_valid
  restrictions: enforce_purpose_specific_limits
  rights_requests: evaluated_separately_under_applicable_law
systems:
  expected:
    - transactional_db
    - progress_event_stream
    - warehouse
    - search_index
    - managed_backups
accountability:
  owner: learner_data_owner
  legal_privacy_review: required
  technical_owners: per_system
  policy_approval_ref: controlled_reference
monitoring:
  drift_detection: enabled
  evidence: metadata_only
  missing_mapping: fail_as_coverage_gap
change_triggers:
  - purpose_change
  - new_dataset_or_field
  - new_vendor_or_region
  - legal_change
  - retention_trigger_change
  - new_rights_or_hold_workflow
~~~

**APPROVED_DURATION_REQUIRED** là placeholder chưa được phép đưa vào production. Canonical schedule cần có giá trị hoặc tiêu chí thật sau đánh giá, không được “lấy đại 90 ngày”.

### 8.1. Chính sách cấp tổ chức và ngoại lệ tenant

Một SaaS nhiều trường học có thể xử lý dưới nhiều hợp đồng và luật. Cần mapping **data product + purpose + jurisdiction/tenant scope**, thay vì một chính sách toàn cục tự áp cho mọi khách hàng nếu điều kiện khác nhau.

### 8.2. Đánh giá thay đổi có hiệu lực theo thời gian

Một policy v4 thay v3 phải xác định **effective_from**, phạm vi record cũ/mới và cách chuyển đổi; không tự kéo dài hạn đã hết hoặc xóa trước khi đánh giá nghĩa vụ đang áp dụng.

## 9. Ma trận hệ thống × dữ liệu × policy

Một bản đồ thực thi tối thiểu:

| Data product | Nguồn | Downstream | Cơ chế thực thi | Owner |
| --- | --- | --- | --- | --- |
| Learning progress | Relational DB | Search, warehouse, backup | Row/partition disposal, index update, backup lifecycle | Data/platform |
| Contact info | Profile service | Email vendor, support | Case/subject-scoped deletion/retention contract | Product/vendor |
| Assignment files | Object storage | Preview, CDN, backup | Object/version lifecycle, cache purge | Storage/product |
| Support tickets | Support app | SaaS, logs, analytics | Field-specific policy, vendor coordination | Support/privacy |
| Login events | Identity service | SIEM, warehouse | Log policy, aggregation and archive | Security |
| Optional analytics | Event collector | Queue, lake, BI | Producer/consumer purpose gate, partition limits | Analytics |
| AI context | Retrieval service | Model API, prompt logs, vector | Prompt limits, data lineage, provider terms | AI/platform |
| Billing | Finance service | Accounting processor, archive | Obligation-specific retention and access | Finance/legal |

### 9.1. Không có mapping là một rủi ro

Nếu canonical policy quy định xử lý cuối vòng đời nhưng warehouse không có cách tìm record liên quan, chương trình phải ghi **COVERAGE_GAP**, không coi warehouse “đã đồng bộ” vì data lake không có giao diện xóa.

### 9.2. Không chỉ mapping nơi lưu

Cần map **hệ thống sinh bản mới**, chẳng hạn ETL job có thể nạp lại record đã xóa từ snapshot. Hệ thống upstream và consumer phải bảo đảm **không tái tạo dữ liệu ngoài phạm vi hợp lệ**.

## 10. Retention topology và copy lineage

~~~mermaid
flowchart TD
    A[Canonical retention policy / versions] --> P[Policy mapping service]
    P --> O[Retention orchestrator]
    DB[(Primary data)] --> REP[(Read replica)]
    DB --> Q[Event queue / DLQ]
    DB --> SEARCH[(Search index)]
    Q --> WH[(Warehouse / BI)]
    DB --> OBJ[(Object / attachment)]
    DB --> BK[(Backup / snapshot)]
    DB --> API[External processor payload]
    API --> VEND[(Vendor copies)]
    WH --> AI[(AI features / derived data)]
    O --> DB
    O --> SEARCH
    O --> WH
    O --> OBJ
    O --> Q
    O --> VEND
    O --> BK
    O --> AI
    O --> AUD[Minimal evidence / reconciliation]
~~~

Trong sơ đồ, một mũi tên từ orchestrator tới hệ thống thể hiện **lệnh/đánh giá trạng thái**; không hàm ý mọi hệ thống đều hỗ trợ xóa trực tiếp từng bản ghi. Với backup, orchestrator có thể quản lý **hạn snapshot và quy trình restore**, không xóa ngay từng byte nếu không phù hợp.

### 10.1. Liên kết bằng identity mapping có kiểm soát

Primary có **learner_ref**, vendor có **contact_ref**, warehouse có **analytics_subject_ref**. Để thực hiện quyền hoặc retention, cần ánh xạ tối thiểu và có quyền, tránh gửi toàn bộ bảng danh tính cho mọi bên nhận.

### 10.2. Dữ liệu dẫn xuất là hậu duệ cần đánh giá

Một prediction hoặc feature được tính từ dữ liệu hết mục đích có thể vẫn liên quan cá nhân. Khi gốc cần xóa/hạn chế, phải xem **hậu duệ, mục đích mới, điều kiện tiếp tục và nghĩa vụ** thay vì mặc định “đã tính ra thì giữ mãi”.

## 11. Phân tách policy layer và execution layer

Một kiến trúc tốt có ít nhất ba lớp:

1. **Policy authority:** Nơi quyết định chính sách theo data class, purpose, luật/hợp đồng, quyền và ngoại lệ.
2. **Execution adapters:** Mỗi hệ thống biết cách áp quyết định, hạn chế quyền, xóa, aggregate hoặc quản trị backups.
3. **Reconciliation/evidence:** Kiểm tra kết quả trên các systems và theo dõi những nơi chưa thể xác minh.

~~~mermaid
flowchart TD
    A[Data owner + privacy/legal assessment] --> B[Canonical schedule]
    B --> C[Versioned policy decision]
    D[Subject rights and valid holds] --> C
    C --> E[Retention job orchestration]
    E --> F[DB / object / search adapters]
    E --> G[Warehouse / queue / AI adapters]
    E --> H[Vendor / processor workflows]
    E --> I[Backup/restore policy]
    F --> J[Per-system outcomes]
    G --> J
    H --> J
    I --> J
    J --> K[Reconciliation and risk owner]
    K --> L{Policy fulfilled?}
    L -->|Yes| M[Closed with bounded evidence]
    L -->|No| N[Retry / remediation / exception review]
    N --> E
~~~

### 11.1. Policy registry không nên là nơi chứa raw hồ sơ

Để đánh giá thời hạn, có thể cần **data category, subject reference, trigger time, policy version, hold/restriction status**. Không copy cả dữ liệu học viên vào registry; quyền đọc registry cũng phải quản trị.

### 11.2. Execution adapters phải tuyên bố năng lực thật

Một vendor không hỗ trợ xóa từng record trong backup có thể đưa ra **retention lifecycle và giới hạn phục hồi**. Adapter phải báo rõ **SUPPORTED, NOT_SUPPORTED, ASYNCHRONOUS, MANUAL_REVIEW, UNKNOWN**, không trả SUCCESS giả.

## 12. Quy tắc ưu tiên khi có nhiều yêu cầu lưu giữ

Cùng một record có thể thuộc:

- Mục đích học tập đã kết thúc.
- Một nghĩa vụ chứng từ cần giữ.
- Một legal hold có thẩm quyền.
- Một yêu cầu xóa của chủ thể.
- Một yêu cầu hạn chế xử lý.
- Một mốc kết thúc hợp đồng với processor.

Cần **decision framework theo luật/hợp đồng** chứ không lấy MAX/ MIN thời hạn mọi trường một cách máy móc.

### 12.1. Ví dụ tách bản ghi theo mục đích

Một profile chứa **địa chỉ email học tập** và **dữ liệu hóa đơn**. Khi tài khoản đóng, có thể cần xử lý địa chỉ email phục vụ học khác với dữ liệu chứng từ phải giữ theo nghĩa vụ. Hệ thống nên **tách trường/data product và quyền truy cập**, không giữ toàn bộ profile vì một mục đích còn hiệu lực.

### 12.2. Không dùng luật giữ chứng từ để giữ mọi dữ liệu hành vi

Nếu phải giữ chứng từ giao dịch, điều đó không tự làm hợp lệ việc giữ **clickstream, ghi chú sức khỏe hoặc full support chat**. Ngoại lệ phải gắn **đúng tập dữ liệu và mục đích**.

### 12.3. Không tự xóa khi đang có nghĩa vụ bảo toàn hợp lệ

Một quyết định xóa cần kiểm tra **hold scope và quyền thực hiện**. Tuy nhiên, việc đặt hold phải có lý do, owner, thời điểm xem lại; tránh trạng thái “giữ vì có thể có tranh chấp trong tương lai” không giới hạn.

## 13. Legal hold: đồng bộ ngoại lệ nhưng không làm vỡ privacy

**Legal hold** là cơ chế tạm đình chỉ một số hành động disposal khi có lý do/ nghĩa vụ hợp lệ, ví dụ tranh chấp hay yêu cầu của cơ quan có thẩm quyền trong phạm vi phù hợp.

### 13.1. Một hold record nên có

| Field | Vì sao cần |
| --- | --- |
| Hold ID | Tham chiếu độc lập |
| Authority/valid basis | Biết lý do và thẩm quyền |
| Scope | Data class, subject/record set, khoảng thời gian |
| Action restrictions | Việc nào bị dừng, việc nào còn cho phép |
| Start/effective time | Thời điểm bắt đầu có hiệu lực |
| Review/expiry trigger | Không kéo dài vô hạn |
| Owner/approver | Trách nhiệm ra quyết định |
| Notice/confidentiality handling | Nghĩa vụ và bảo vệ thông tin |
| Systems to apply | Primary, archive, vendor, backup ... |
| Evidence | Ghi nhận áp dụng/thu hồi hold |
| Release process | Xác minh hết lý do, tính lại disposal |

### 13.2. Legal hold không phải role để xem mọi dữ liệu

Giữ một bản ghi không làm nó tự có thể được dùng cho analytics hoặc marketing. Cần **segregated access, purpose binding và audit**; tránh kết hợp hold với quyền export rộng.

### 13.3. Khi hold được tháo

Không mặc định xóa ngay mọi dữ liệu liên quan; **tính lại policy hiện hành, các lý do giữ khác và yêu cầu của chủ thể**, rồi ra quyết định disposal phù hợp. Nếu không còn căn cứ giữ, thực thi theo lịch và chứng minh.

### 13.4. Tranh chấp về điều kiện

Kỹ sư không nên tự diễn giải hợp đồng để quyết định giữ bao lâu; gửi quyết định pháp lý/chuyên môn cho người có thẩm quyền và thể hiện trong policy machine-readable có kiểm soát.

## 14. Hạn chế xử lý khác với kết thúc thời hạn lưu

Một số tình huống cần **giữ lại nhưng giới hạn sử dụng**. Ví dụ record đang được kiểm tra tính chính xác hoặc có quyền/ngoại lệ pháp lý khác.

### 14.1. Policy phải giới hạn hành động

~~~text
record_state: RETAINED_RESTRICTED
permitted_actions: according_to_valid_legal_assessment
blocked_actions:
  - optional_marketing
  - training_ai_for_unapproved_purpose
  - unrelated_analytics
  - unrestricted_export
retention_status: separate_from_access_status
review_trigger: condition_resolved_or_legal_event
~~~

### 14.2. Không chỉ tắt hiển thị ở frontend

Một record bị hạn chế trong API nhưng warehouse, ETL hoặc vendor vẫn tiếp tục dùng cho mục đích bị chặn là **restriction propagation failure**. Cần cùng hệ thống policy orchestration hoặc cơ chế điều phối đáng tin.

### 14.3. Access controls là lớp thực thi của retention

Nếu một bản backup cần giữ nhưng không được query thường xuyên, **IAM/JIT/SoD và restore controls** là phần bảo vệ. Retention không chỉ là một timestamp.

## 15. Thiết kế trạng thái vòng đời dữ liệu

Một state machine giúp tránh nhầm “đã gửi lệnh xóa” với “đã xử lý xong”.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> RETAINED_RESTRICTED: valid restriction/hold
    RETAINED_RESTRICTED --> ACTIVE: reviewed legitimate return
    ACTIVE --> ELIGIBLE_FOR_DISPOSITION: trigger + policy criteria
    RETAINED_RESTRICTED --> ELIGIBLE_FOR_DISPOSITION: hold released + eligible
    ELIGIBLE_FOR_DISPOSITION --> DISPOSITION_REQUESTED: authorized action
    DISPOSITION_REQUESTED --> PARTIALLY_COMPLETED: some adapters pending
    PARTIALLY_COMPLETED --> VERIFIED_COMPLETE: all applicable outcomes reconciled
    DISPOSITION_REQUESTED --> VERIFIED_COMPLETE: all verified
    DISPOSITION_REQUESTED --> EXCEPTION_REVIEW: failure/exception
    PARTIALLY_COMPLETED --> EXCEPTION_REVIEW: unresolved gaps
    EXCEPTION_REVIEW --> DISPOSITION_REQUESTED: repaired and retried
    VERIFIED_COMPLETE --> [*]
~~~

### 15.1. Hai trục trạng thái

Có thể cần tách:

- **Legal/business state:** Được dùng, bị hạn chế, bắt buộc giữ, đã hết mục đích.
- **Technical copy state:** Có trong primary, index pending, vendor acknowledged, backup retained under policy, verified deleted.

Một cờ **deleted=true** thường không đủ mô tả cả hai.

### 15.2. Trạng thái cần liên kết theo policy version

Hành động được quyết định dưới v3 có thể thực thi lúc v4 đã có hiệu lực. Cần biết liệu **quyết định cũ còn hợp lệ, có cần re-evaluate hay chuyển workflow**, không im lặng áp một lịch lỗi thời.

## 16. Event-driven retention và outbox pattern

Một số sự kiện nghiệp vụ tác động thời hạn:

- Course completed.
- Account closure finalized.
- Support case closed.
- Contract terminated.
- Legal hold issued/released.
- Subject right request approved.
- Purpose retired.
- Policy version activated.
- Data product migrated/offboarded.

### 16.1. Vì sao event-driven giúp đồng bộ?

Thay vì mọi kho tự đoán “record này hết hạn chưa?” dựa vào timestamp nội bộ, **sự kiện nghiệp vụ đã được kiểm chứng** có thể làm các service cập nhật policy state.

~~~mermaid
sequenceDiagram
    participant APP as Business service
    participant OB as Transactional outbox
    participant BUS as Event bus
    participant RET as Retention orchestrator
    participant DB as DB/Search/Warehouse
    participant VEN as Vendor adapter
    APP->>APP: Hoàn tất sự kiện nghiệp vụ
    APP->>OB: Ghi outbox cùng giao dịch
    OB->>BUS: Publish event có id/version
    BUS->>RET: Consume, validate, dedupe
    RET->>RET: Resolve policy/holds/rights
    RET->>DB: Scoped disposal/restriction tasks
    RET->>VEN: Bounded vendor instruction
    DB-->>RET: Evidence/outcome
    VEN-->>RET: Ack/execution evidence
    RET->>RET: Reconcile, escalate gaps
~~~

### 16.2. Transactional outbox giảm một kiểu mất sự kiện

Nếu hệ thống cập nhật database “tài khoản đóng” nhưng publish event thất bại, downstream không biết phải xử lý. Ghi **business state và outbox record trong cùng giao dịch** khi công nghệ cho phép rồi publish có retry giúp giảm sự bất nhất. Không tự coi outbox đảm bảo exactly-once xuyên tất cả hệ thống.

### 16.3. Dedupe và idempotency

Consumer phải xử lý nhiều lần cùng **event_id + policy_version + scope**, không tạo lệnh xóa ngoài phạm vi hoặc đổi trạng thái sai. Việc xóa có thể idempotent nhưng một vendor callback bị gọi lặp vẫn cần quản lý.

### 16.4. Event không mang raw dữ liệu thừa

Một retention event thường chỉ cần **record/subject references đã giới hạn, data class, trigger, policy version, action và correlation ID**. Không đẩy full hồ sơ cá nhân vào event bus chỉ để yêu cầu xử lý cuối vòng đời.

## 17. Batch retention: cần cho những dữ liệu không có sự kiện đầy đủ

Không phải hệ thống legacy nào cũng phát event. Có thể cần **scheduled scan** theo policy:

~~~text
for each data_product with retention_policy:
    select eligible records or partitions
    exclude records with valid scoped holds or other conditions
    create bounded disposition tasks
    require system-specific authorized execution
    collect result and reconcile
    alert when scan coverage or execution fails
~~~

### 17.1. Batch không tự chứng minh mọi record đã được xem

Một query chỉ quét **active partition** có thể bỏ quên dữ liệu trong archive hoặc failed shards. Cần theo dõi **scan coverage, số bản ghi không đánh giá được, partition inventory và thời điểm kiểm tra**.

### 17.2. Backfill phải tuân policy hiện hành

Một job re-ingest dữ liệu lịch sử có thể làm sống lại record hết hạn. Cần **retention-aware ingestion filter**, không mặc định mọi input file từ backup có thể nạp lại.

### 17.3. Giới hạn tải và đảm bảo hệ thống hoạt động

Disposal jobs hàng loạt có thể gây lock, mất index hoặc ảnh hưởng DR. Có thể dùng **batch size, rate limits, partition drop theo điều kiện, checkpoint/resume**, nhưng không lấy tải hệ thống làm lý do giữ dữ liệu quá hạn không có kế hoạch.

## 18. Retention orchestration ở nhiều nơi: trạng thái thực thi

Một coordinator có thể phát lệnh đến từng adapter:

| Adapter | Đầu vào tối thiểu | Outcome có thể có |
| --- | --- | --- |
| Primary DB | Subject/record refs, data class, policy action | DELETED, RESTRICTED, NOT_FOUND, BLOCKED_BY_HOLD |
| Search index | Document refs/index generation | REMOVED, REINDEX_PENDING, FAILED |
| Warehouse | Partition/subject refs, scope | DELETED, AGGREGATED, PENDING_COMPACTION |
| Object storage | Object/version refs | DELETE_ISSUED, VERSION_RETAINED, VERIFIED_REMOVED |
| Cache/CDN | Key/tag scopes | INVALIDATED, TTL_PENDING, FAILURE |
| Queue | Message IDs/purpose and TTL | PURGED, EXPIRED, CONSUMER_RESTRICTED |
| AI/vector | Index/embedding/feature refs | REMOVED, REBUILD_REQUIRED, MANUAL_REVIEW |
| Vendor | Contract-scoped subject mapping | ACKNOWLEDGED, EXECUTED, EXCEPTION, UNKNOWN |
| Backup | Snapshot class, policy and restore rules | UNDER_APPROVED_LIFECYCLE, EXPIRED, RECONCILE_ON_RESTORE |

### 18.1. Đồng bộ kết quả phải hiểu ngữ nghĩa adapter

**NOT_FOUND** có thể là kết quả đúng nếu dữ liệu thực sự không tồn tại, nhưng phải xác minh **đúng ID, tenant, dataset và không còn bản sao trong scope**. **ACKNOWLEDGED** chỉ là nhận yêu cầu, không chứng minh đã xóa.

### 18.2. Không gửi lệnh xóa theo ID trôi nổi

Một vendor dùng ID **contact-123** có thể trùng giữa tenants. Retention workflow phải ràng buộc **subject, tenant, recipient, purpose và identity mapping**, tránh xóa nhầm dữ liệu người khác hoặc làm lộ một cá nhân không liên quan.

## 19. Chính sách cho primary DB và read replicas

Primary database thường là **system of record**, nhưng read replicas tạo bản sao vật lý có thể có replication lag.

### 19.1. Quy trình hợp lý

1. Xác định record đủ điều kiện disposal và exceptions.
2. Thực thi có thẩm quyền trên primary.
3. Kiểm tra replication propagation/lag theo công nghệ.
4. Đảm bảo query layer không trả bản replica stale khi privacy state đã đổi.
5. Kiểm tra log/change stream có thể tái xuất dữ liệu.
6. Ghi evidence và trạng thái replica theo kỳ kiểm chứng.

### 19.2. Tránh race condition

Một request đọc được kiểm tra quyền trước khi dữ liệu hết hạn, nhưng response trả sau khi retention state đã bị khóa. Thiết kế nên có **version hoặc kiểm tra tại thời điểm sử dụng** cho thao tác nhạy cảm, thay vì một cache quyền vô hạn.

### 19.3. Soft delete có mục đích riêng

Một cột **deleted_at** có thể dùng để ngăn hiển thị và kích hoạt xử lý; nhưng nếu dữ liệu cá nhân vẫn được giữ lâu và truy vấn từ tools nội bộ thì **soft delete không tự là erasure**. Cần state/hạn xử lý vật lý hoặc biện pháp phù hợp được đánh giá.

## 20. Object storage, versions và tài liệu đính kèm

File có thể có bản gốc, thumbnail, preview, transcoded media, phiên bản cũ, metadata và object replication.

### 20.1. Một tài liệu có nhiều hậu duệ

~~~mermaid
flowchart TD
    A[Uploaded assignment PDF] --> B[(Original object)]
    B --> C[Preview image]
    B --> D[OCR text index]
    B --> E[CDN cache]
    B --> F[Backup/version]
    D --> G[Search result snippet]
    D --> H[AI retrieval chunk]
~~~

Chỉ xóa file gốc nhưng giữ preview, OCR/index và AI chunk có thể làm dữ liệu tiếp tục bị lộ hoặc xử lý.

### 20.2. Kiểm tra object versioning

Một “delete marker” có thể khiến object không thấy ở listing mặc định trong khi phiên bản cũ còn theo policy. Phải hiểu **version IDs, replication, retention locks, object lifecycle và restore**. Không tuyên bố xóa hết chỉ từ kết quả GET 404.

### 20.3. Signed URL và quyền tải

Một link download có thể còn hợp lệ sau khi record bị hạn chế; cần **TTL, revocation hoặc authorization tại download** theo rủi ro. Hủy link không tự thu hồi file đã được tải.

## 21. Cache, CDN và session: thời hạn dữ liệu khác thời hạn đăng nhập

Một cache có thể giữ thông tin cá nhân theo TTL ngay cả khi hệ thống nguồn đã xóa/hạn chế.

### 21.1. Kiểm soát cần xem

- Cache key theo subject/tenant và data classification.
- Không public-cache dữ liệu cá nhân khi không phù hợp.
- TTL phù hợp mục đích và mức nhạy cảm.
- Invalidation trên sự kiện quyền/xóa/hạn chế.
- CDN purge và edge propagation.
- Service worker/browser offline cache.
- Session/token revocation khi account closure.
- Test account switch và quyền stale.
- Không log raw cache entries vào telemetry ngoài scope.

### 21.2. TTL 10 phút không có nghĩa luôn an toàn

Nếu dữ liệu nhạy cảm bị trả cho người sai do cache key lỗi, mười phút cũng có thể gây hại. Cache phải **đúng quyền và isolation**, không chỉ giữ ngắn.

### 21.3. Không dùng cache như archive không kiểm soát

Một cache dài ngày để tăng hiệu năng nhưng không hỗ trợ quyền/xóa cần đánh giá. **Dữ liệu nhanh hơn** không tự là lý do giữ thêm bản sao ngoài mục đích.

## 22. Queue, dead-letter và event replay

Streaming systems thường lưu bản sao tạm:

- Kafka hoặc event log theo retention riêng.
- Message queue và DLQ.
- Retry table, event archive.
- Change Data Capture.
- Consumer checkpoint state.
- Schema-registry history (thường không có raw record nhưng cần xem).
- Producer/consumer debug logs.

### 22.1. Vì sao đồng bộ retention khó với append-only log?

Một record có thể còn trong event log ngay cả khi primary đã xóa, theo segment retention/compaction. Cần phân biệt **hạn event log, consumer được phép xử lý, delete tombstone, quyền query và bản sao downstream**.

### 22.2. Consumer cần kiểm tra privacy state

Nếu event cũ về học viên A được replay sau khi hoạt động tùy chọn mất điều kiện, consumer không nên tự tạo profile phân tích mới. Cần **purpose/time validity và policy-aware replay**, không coi sự kiện đã lưu là giấy phép dùng vô hạn.

### 22.3. Tombstone phải có thời hạn và scope

Một deletion tombstone tối thiểu có thể giúp ngăn re-ingest, nhưng nếu chứa email/full profile và giữ vĩnh viễn, nó trở thành bản sao cá nhân mới. Cần **lý do lưu, field minimization, quyền và disposal** của chính tombstone.

## 23. Data warehouse, BI và analytics

Warehouse là nơi “đã xóa ở app nhưng vẫn còn ở đây” thường gặp vì data pipelines được thiết kế theo mô hình append-only.

### 23.1. Các dạng dữ liệu cần phân biệt

| Dạng | Ví dụ | Xem xét |
| --- | --- | --- |
| Raw event | Click, lesson ID, user ID, timestamp | Subject/purpose, TTL và quyền |
| Staging table | Bản copy ETL trung gian | Hạn ngắn, dọn lỗi/retry |
| Curated table | Dữ liệu được biến đổi cho báo cáo | Vẫn có thể cá nhân |
| Materialized view | View đã vật lý hóa | Refresh sau disposal |
| Aggregate | Tỷ lệ hoàn thành theo lớp | Rủi ro nhóm nhỏ/suy ngược |
| Export | CSV/XLSX gửi email hoặc tải xuống | Bên nhận và thời hạn riêng |
| Feature table | Nhãn/xác suất về cá nhân | Data lineage, mục đích mới |
| Notebook cache | Kết quả query trong môi trường phân tích | Hạn, scope và cleanup |

### 23.2. Không gọi dữ liệu pseudonymized là ẩn danh mặc nhiên

Bảng chỉ có **hashed_user_id** vẫn có thể liên kết với các event và bảng mapping. Khi retention hết, đánh giá việc cần **xóa record theo subject, tổng hợp phù hợp hoặc ẩn danh hiệu quả** theo luật.

### 23.3. Partition expiry khác user-level erasure

Một partition theo tháng có thể giúp xóa toàn bộ sự kiện sau thời hạn, nhưng yêu cầu xóa một cá nhân theo luật có thể cần **đường row/subject-level** khác. Đừng tuyên bố partition TTL xử lý mọi quyền.

### 23.4. Bảo vệ việc rebuild

Một warehouse được tạo lại từ archive có thể hồi sinh dữ liệu đã disposed. Cần có **deletion/restriction ledger, ingestion filters và reconciliation** trong pipeline.

## 24. Logs, metrics, traces và mục đích an toàn

Logs có mục đích riêng và có thể cần giữ để hỗ trợ an toàn, vận hành hoặc giải trình trong phạm vi phù hợp. Nhưng không nên kéo dài vì lý do “debug tương lai” nếu không có nhu cầu có thể chứng minh.

### 24.1. Những loại log cần lịch riêng

- Authentication and access logs.
- Security event/audit logs.
- Application error logs.
- Network/API gateway logs.
- Distributed traces.
- Product analytics events.
- Support diagnostic logs.
- Cloud platform operational logs.
- Vendor delivery histories.
- AI provider request logs.

### 24.2. Giảm dữ liệu trước khi lưu

Không đưa password, session token, OTP, nguyên body form, health_note, email trong metric labels hoặc free-text nhạy cảm vào log theo mặc định. **Minimization at source** làm giảm nợ retention và các bản sao cần xử lý quyền sau này.

### 24.3. Audit của việc xóa cũng cần retention

Một sự kiện “disposition completed” có thể lưu **policy ID, rule, system, count, timestamp, status, evidence reference** mà không giữ toàn bộ dữ liệu đã xử lý. Audit phải có **purpose, quyền, retention và cơ chế bảo vệ độc lập**.

## 25. Backup, PITR và restore: bài toán sống còn của đồng bộ retention

Backup phục vụ khả năng phục hồi và an toàn dữ liệu nhưng có thể chứa **bản snapshot của record đã bị xóa hoặc hạn chế**. Các hệ thống backup khác nhau về độ granular, cơ chế lưu và khả năng xóa từng record.

### 25.1. Những câu hỏi cần trả lời

1. Backup loại nào: snapshot, PITR, immutable archive, geo-replica?
2. Nằm ở vùng và tài khoản nào?
3. Chu kỳ tạo, retention và số phiên bản?
4. Có những data categories nào?
5. Ai có quyền đọc/restore, ai giữ khóa?
6. Có phải dữ liệu vẫn được dùng cho mục đích khác không?
7. Làm sao ngăn phục hồi record phải xóa/hạn chế?
8. Có legal hold/retention lock hợp lệ nào?
9. Khi backup hết hạn, cách xử lý/chứng minh ra sao?
10. Nếu cần offboarding vendor, có các bản backup cấp dưới nào?
11. Khôi phục vào staging có tạo bản sao ngoài scope?
12. Có diễn tập deletion/restriction reconciliation không?

### 25.2. Restore reconciliation

~~~mermaid
flowchart TD
    A[Restore snapshot vào môi trường cách ly] --> B[Đồng bộ policy và rights-state ledger hiện hành]
    B --> C[Áp lại deletion/restriction/hold scopes]
    C --> D[Kiểm tra data classes và tenant ownership]
    D --> E{Bản dữ liệu có thể được phục vụ theo policy?}
    E -->|Không| F[Loại/hạn chế và thử lại]
    F --> D
    E -->|Có| G[Mở hệ thống đúng quyền]
    G --> H[Kiểm tra search, queue, cache và downstream]
~~~

### 25.3. Không tự tuyên bố “xóa tức thì mọi backup” nếu công nghệ không hỗ trợ

Có thể cần **vòng đời backup đã đánh giá, cách ly quyền, không cho truy vấn thường xuyên và reconciliation khi restore**. Tính phù hợp với yêu cầu pháp lý phải được xác định cụ thể; đây không phải giấy phép giữ backup vô hạn.

### 25.4. Không tắt backup khi chưa có phương án DR

Một yêu cầu privacy không tự biện minh xóa toàn bộ backups khiến dữ liệu còn cần thiết bị mất. Phải lựa chọn **biện pháp đồng bộ có tỷ lệ hợp lý**, xét an toàn, nghĩa vụ và tính cần thiết.

## 26. Subprocessor, vendor và các hệ thống bên ngoài

Retention policy thường yếu nhất ở nơi **không thuộc quyền quản trị trực tiếp**: hệ thống email, support SaaS, analytics provider, cloud backup, AI API và các subprocessor của họ.

### 26.1. Mỗi bên nhận có vòng đời riêng

| Bên nhận | Dữ liệu thường có | Câu hỏi retention |
| --- | --- | --- |
| Email service | Email, template, delivery status, đôi khi message body | Có cần giữ raw content, logs, suppression list bao lâu và vì sao? |
| Support SaaS | Tickets, attachments, customer identifiers | Case đóng rồi giữ gì, bên nào có quyền xem? |
| Cloud storage provider | Objects, versions, replicas, backups | Lifecycle/region/restore được áp thế nào? |
| Analytics SDK/provider | Events, IDs, session metadata | TTL/choice/derived segments có đồng bộ? |
| Model provider | Prompts, outputs, logs, usage/safety signals | Inference vs training, retention/cấu hình, subprocessor? |
| Data enrichment vendor | IDs, results/labels, linkage tables | Purpose và thời gian giữ nguồn/kết quả là gì? |
| Notification queue vendor | Recipient, queued payload, retry/delivery logs | Queue, DLQ và logs có được dọn? |
| Identity provider | Accounts, authentication/activity logs | Hạn account khác security evidence ra sao? |

### 26.2. Hợp đồng phải hỗ trợ khả năng thực thi

Trong quan hệ processor thuộc phạm vi GDPR, yêu cầu theo **Điều 28** và hợp đồng tương ứng phải được xem, gồm xử lý dữ liệu theo chỉ dẫn, hỗ trợ quyền và việc trả/xóa khi kết thúc dịch vụ theo điều kiện luật. Với subprocessor, cần xem **nghĩa vụ flow-down**, contact, evidence, retention và trách nhiệm của từng tầng.

### 26.3. ACK không phải VERIFY

Một API trả **202 Accepted** nghĩa là đã tiếp nhận yêu cầu; một email vendor nói “ticket closed” chưa đủ chứng minh dữ liệu đã bị xử lý ở **primary, logs, backup, subprocessor hoặc feature store**. Record cần thể hiện **thực thi tới đâu, phạm vi được kiểm, ngoại lệ và giới hạn bằng chứng**.

### 26.4. Không thể ra lệnh cho mọi controller độc lập

Khi dữ liệu đã chuyển hợp lệ cho một **controller độc lập**, nghĩa vụ, mục đích và khả năng yêu cầu xóa khác với một processor được chỉ dẫn. Policy orchestration cần **role assessment, rights/legal handling và communication** tương ứng, không giả lập rằng mọi bên nhận đều là subprocessor có API delete.

## 27. Cross-border retention và đồng bộ phạm vi dữ liệu

Dữ liệu có thể được xử lý xuyên biên giới qua:

- Cross-region replication và DR.
- Cloud logs và vendor monitoring.
- Subprocessor ở nước khác.
- Support remote access.
- AI model API và data processing locations.
- Exports của đối tác hoặc nhân sự.
- CDN, backup và analytics pipelines.

### 27.1. Retention phải nối với điều kiện chuyển dữ liệu

Một bản sao backup được đánh giá về transfer khi tạo, nhưng sau đó vendor thay khu vực lưu và retention. Cần **change trigger** để kiểm tra điều kiện pháp lý/hợp đồng và cập nhật bản đồ dữ liệu. Không mặc định một SCC/DPA cho phép mọi thời gian lưu và mọi mục đích.

### 27.2. Không đồng nhất residency với tính hợp pháp

Một data product ở đúng quốc gia nhưng được giữ vô hạn vẫn có thể không phù hợp với nguyên tắc retention. Một backup ngoài quốc gia theo cơ chế hợp lệ vẫn cần **mục đích/retention/security/rights**. Cần xem hai trục riêng.

### 27.3. Retention schedule theo tenant/jurisdiction

Một SaaS nhiều tổ chức có thể chịu nhiều nghĩa vụ. Hệ thống nên hỗ trợ **policy scope theo tenant/data category/purpose**, với owner và bằng chứng. Không để khách hàng A thay retention toàn hệ thống cho khách hàng B nếu không có cơ sở/thẩm quyền.

## 28. DSAR: quyền xóa không chỉ là một retention timer

Một yêu cầu của chủ thể dữ liệu có thể làm phát sinh hoạt động **xóa, hạn chế hoặc xử lý theo luật**, trước khi hết lịch retention thông thường, nhưng có thể có ngoại lệ hoặc nghĩa vụ giữ hợp lệ.

### 28.1. Luồng xem xét và thực thi

~~~mermaid
sequenceDiagram
    participant DS as Data subject
    participant C as Controller/privacy workflow
    participant R as Retention policy service
    participant O as Orchestrator
    participant S as Internal systems
    participant V as Vendor/processor
    DS->>C: Yêu cầu xóa/hạn chế
    C->>C: Xác minh danh tính/thẩm quyền và phạm vi
    C->>R: Đánh giá nghĩa vụ/ngoại lệ
    R-->>C: Quyết định theo data class và mục đích
    C->>O: Yêu cầu có scope/version
    O->>S: Tasks theo hệ thống
    O->>V: Bounded instructions nếu phù hợp
    S-->>O: Kết quả và evidence
    V-->>O: Trạng thái và giới hạn
    O-->>C: Reconciliation
    C-->>DS: Phản hồi đúng luật và thực tế
~~~

### 28.2. Không chuyển giấy tờ định danh cho mọi adapter

Adapter thường chỉ cần **subject_ref được map an toàn, policy action, scope, case ID và deadline** theo nghiệp vụ; không gửi bản scan giấy tờ/medical info sang vendor để họ định vị record.

### 28.3. Không để một hệ thống thiếu adapter làm mất dấu vụ việc

Ghi **PENDING_VENDOR, MANUAL_REVIEW, VERIFIED_COMPLETE, VALID_HOLD** hoặc trạng thái khác rõ. Một case có ba hệ thống hoàn tất và một vendor chưa xử lý **không nên được đóng giả là toàn bộ hoàn tất**.

### 28.4. Xóa toàn bộ không phải lúc nào cũng là quyết định đúng

Với một phần dữ liệu phải giữ theo luật, controller có thể cần giữ với **mục đích/quyền bị hạn chế**. Quyết định phải do người có thẩm quyền đánh giá, và logic kỹ thuật phải tách **retain_allowed, use_allowed, disclose_allowed** theo action.

## 29. Pseudonymization và anonymization trong xử lý cuối vòng đời

Một tổ chức có thể muốn giữ một số insight sau khi mục đích lưu hồ sơ cá nhân kết thúc. Có thể xem **tổng hợp hoặc ẩn danh hiệu quả** trong trường hợp hợp pháp phù hợp.

### 29.1. Không coi hash ID là xóa dữ liệu cá nhân

~~~text
email: student041@example.invalid
hashed_email: deterministic_hash_of_email
~~~

Nếu hash có thể được so khớp từ danh sách email, kết nối với events hoặc lưu cùng dữ liệu khác, nó vẫn có khả năng liên quan cá nhân. **Hashing không tự tạo anonymity**, và pseudonymized dữ liệu thường vẫn nằm trong phạm vi bảo vệ dữ liệu cá nhân theo GDPR.

### 29.2. Dữ liệu tổng hợp cũng cần đánh giá

Một thống kê hoàn thành của **lớp chỉ có một học viên** có thể làm lộ kết quả của người đó. Khi chuyển dữ liệu thành aggregate, xem **kích thước nhóm, liên kết với dữ liệu khác, truy vấn chồng lấn và khả năng suy ngược**.

### 29.3. Lifecycle của bảng mapping

Nếu đã pseudonymize, có thể vẫn giữ bảng mapping subject ↔ token. Chính bảng này cần **mục đích, quyền truy cập, thời hạn, phân vùng và cách xử lý**; không được giấu trong một dịch vụ vô thời hạn.

### 29.4. Tài liệu hóa quyết định

Nếu chọn retention bằng phép ẩn danh thay xóa, cần evidence rằng **khả năng nhận dạng đã được đánh giá phù hợp với luật/bối cảnh**, không chỉ chạy một hàm kỹ thuật rồi đặt cờ **is_anonymous=true**.

## 30. AI, vector search và dữ liệu suy diễn

Các hệ thống AI có thể tạo dữ liệu ngoài bảng truyền thống:

- Chat history và prompt context.
- Stored model request/response.
- Retrieval cache.
- Vector embeddings và chunks.
- Feature tables.
- Classification/risk labels.
- Evaluation sets hoặc fine-tuning datasets.
- Model-generated summaries.
- Tool-call logs và artifacts.
- Provider safety/monitoring logs.
- Data retention của downstream AI vendors.

### 30.1. Vì sao xóa một đoạn chat chưa đủ?

Một bản tóm tắt hoặc embedding từ chat có thể còn liên kết tới chủ thể, truy xuất ở RAG và tạo output mới. Cần **lineage từ tài liệu nguồn đến chunk/index/feature/output có ý nghĩa**, đánh giá mục đích và adapter xử lý liên quan.

### 30.2. Inference và training có thể có retention khác

Phải biết model/provider có dùng dữ liệu cho **trả lời request, monitoring an toàn, analytics riêng hoặc huấn luyện** theo điều kiện nào. Không tự áp retention chính sách chat UI cho tất cả các hoạt động của bên nhận.

### 30.3. Không huấn luyện lại mọi model một cách máy móc

Khi quyền/xóa/retention tác động tới dữ liệu từng dùng trong model, cần đánh giá **nghĩa vụ cụ thể, khả năng nhận dạng, lưu trữ, model artifacts, biện pháp khắc phục và rủi ro**. Không thể mặc định mọi model luôn có API xóa cá nhân hoặc mọi yêu cầu dẫn đến retraining, cũng không được tự bỏ qua dữ liệu suy diễn.

### 30.4. Policy cho RAG index

Một RAG index có thể giữ **ACL, subject/tenant, data source, lifecycle state và data version**. Khi nguồn bị xóa hoặc hạn chế, index nên có cơ chế **remove/rebuild/suppress** trước khi tiếp tục retrieval sai mục đích.

## 31. Consent, withdrawal và thay đổi mục đích

Một dữ liệu được xử lý cho purpose A có thể mất điều kiện tiếp tục xử lý theo một sự kiện, như rút đồng ý trong trường hợp hoạt động dựa trên đồng ý.

### 31.1. Không gom mọi hoạt động vào một retention rule

~~~text
core_learning_progress      -> purpose/condition A
optional_product_analytics  -> purpose/condition B
optional_marketing          -> purpose/condition C
security_access_logs        -> purpose/condition D
billing_records             -> purpose/condition E
~~~

Rút lựa chọn marketing có thể yêu cầu dừng xử lý cho mục đích tương ứng trong khi một số dữ liệu khác được giữ theo nghĩa vụ riêng. **Không dùng cờ consent_all** để xóa bừa hoặc giữ toàn bộ.

### 31.2. Events đang queue

Một event analytics tùy chọn được tạo trước khi rút đồng ý có thể đến consumer sau đó. Các quy tắc về xử lý tiếp phải được **xác định theo luật và mục đích**, thực thi ở producer/consumer/replay; không tự coi event trong queue là giấy phép lưu và dùng vô hạn.

### 31.3. Không dùng một căn cứ khác như công tắc giữ mọi thứ

Khi điều kiện của một hoạt động không còn, không thể tùy tiện đổi nhãn purpose sang “security” để giữ dữ liệu mà không xem mục đích, tính cần thiết và nghĩa vụ thật.

## 32. Chính sách cần gắn với hệ thống qua retention contracts

Một **retention contract** là giao diện giữa canonical schedule và execution adapter.

~~~yaml
# Mẫu contract cho một dataset downstream.
contract_id: warehouse-progress-retention-v3
canonical_policy_ref: learning-progress-retention-v4
data_product: learner_progress
system: analytics_warehouse
data_scope:
  tenant: per_controller_contract
  categories:
    - progress_events
  copies:
    - raw_event_table
    - curated_progress_table
    - materialized_reports
trigger_source: verified_business_event
actions:
  on_expiry:
    - prohibit_new_processing_outside_valid_purpose
    - expire_or_delete_applicable_records
    - refresh_derived_views_and_index_if_needed
    - reconcile_downstream_exports_with_owner
  on_restriction:
    - apply_purpose_specific_query_controls
  on_hold:
    - protect_exact_scoped_records_from_disposition
  on_hold_release:
    - reevaluate_against_current_policy
evidence:
  - policy_version
  - execution_job_reference
  - affected_partition_or_record_count
  - failure_and_exception_codes
  - last_reconciliation_time
limits:
  backups: governed_by_separate_backup_contract
owner: data_platform_team
state: requires_approval_and_implementation
~~~

### 32.1. Mỗi hệ thống có quyền báo không hỗ trợ

Nếu hệ thống không hỗ trợ subject-level deletion, cần **risk gap, phương án thay thế, lịch xử lý, có thể tách dữ liệu theo partition/subject hay không và quyền/hạn chế**. Không ghi SUPPORTED chỉ vì API có endpoint tên “delete”.

### 32.2. Contract cần kiểm tra được

Một hợp đồng kỹ thuật có thể có **schema, version, test fixtures, điều kiện PASS/FAIL và evidence**. Văn bản không tự thực thi nên phải có integration tests.

## 33. Policy versioning và triển khai không làm mất nghĩa vụ

Một chính sách v4 có thể khác v3 về **trigger, loại dữ liệu, time period, exception, vendor, purpose hoặc vùng xử lý**.

### 33.1. Những trường nên phiên bản hóa

| Trường | Tại sao |
| --- | --- |
| policy_id/version | Xác định quyết định nào đã áp dụng |
| effective_from | Không áp sai thời điểm |
| data class/field scope | Biết nhóm record bị tác động |
| trigger semantics | Tránh reset clock do migration |
| retention rule | So điều kiện cũ/mới |
| jurisdiction/contract scope | Tránh áp quy tắc tenant A cho B |
| disposal action | Delete, restrict, archive, anonymize |
| hold/exception evaluation | Xử lý ngoại lệ |
| systems/contract versions | Bảo đảm downstream cập nhật |
| approval reference | Accountability |
| migration/backfill plan | Đối chiếu bản cũ |
| rollback semantics | Không phục hồi dữ liệu đã disposed |
| monitoring/test evidence | Biết tính đúng sau deploy |

### 33.2. Không đổi hiệu lực một chiều mà không review

Giảm thời hạn có thể ảnh hưởng nghĩa vụ giữ; tăng thời hạn có thể ảnh hưởng tính cần thiết và thông báo. **Cả hai** có thể phải qua review theo rủi ro.

### 33.3. Policy version không thay thời điểm event

Nếu course_record_finalized xảy ra ở t1, hệ thống warehouse triển khai retention v4 ở t2 không nên tự dùng t2 làm ngày bắt đầu mọi record, trừ khi có quyết định có thẩm quyền và phương pháp hợp lệ.

### 33.4. Rollback version không làm hồi sinh dữ liệu

Khi một disposal hợp lệ đã thực hiện, rollback application code không được tự restore các bản record từ snapshot ngoài điều kiện. Cần tách **policy decision, execution history và data restore state**.

## 34. Cấu trúc dữ liệu của retention orchestrator

Một command nên đủ định danh và giới hạn scope nhưng không mang raw hồ sơ:

~~~json
{
  "command_id": "disposal-command-synthetic-041",
  "policy_ref": "learning-progress-retention-v4",
  "decision_ref": "decision-synthetic-041",
  "action": "delete_scoped_records",
  "data_product": "learner_progress",
  "tenant_ref": "tenant-example-a",
  "subject_ref": "subject-pseudonymous-041",
  "trigger_ref": "course-closure-example-01",
  "effective_at": "2026-11-30T03:00:00Z",
  "hold_evaluation_ref": "hold-check-synthetic-041",
  "destination_adapter": "progress-search",
  "requested_outcome": "REMOVED_OR_VALID_EXCEPTION",
  "request_version": 1
}
~~~

### 34.1. Cách không nên làm

~~~json
{
  "command": "delete",
  "full_learner_profile": {
    "email": "learner041@example.invalid",
    "health_note": "SYNTHETIC_PRIVATE_NOTE",
    "grades": [55, 72, 81]
  }
}
~~~

Command thứ hai tạo thêm bản copy dữ liệu cá nhân trong bus, log và vendor integration dù chỉ để yêu cầu xóa.

### 34.2. ID mapping phải bảo vệ

Một **subject_ref** không tự vô danh. Có thể liên kết trong hệ thống. Cần role, TTL, logging tối thiểu và retention phù hợp cho command history/identity mapping.

## 35. Pseudocode tính eligibility và tạo tasks

~~~javascript
// Pseudocode đào tạo, thiếu nhiều chi tiết production.
async function evaluateDisposition(recordMeta, policyVersion, context) {
  const policy = await policyRegistry.getApproved(policyVersion);

  if (!policy.appliesTo(recordMeta.dataClass, recordMeta.tenantRef)) {
    return { action: "REVIEW", reason: "POLICY_SCOPE_MISMATCH" };
  }

  const trigger = await businessEventStore.getVerifiedTrigger(
    recordMeta.subjectRef,
    policy.retention.trigger
  );

  if (!trigger) {
    return { action: "REVIEW", reason: "TRIGGER_NOT_VERIFIED" };
  }

  const scopedHolds = await holdRegistry.getCurrentApplicableHolds(
    recordMeta.dataClass,
    recordMeta.subjectRef,
    recordMeta.tenantRef
  );

  const decision = await authorizedPolicyEvaluator.decide({
    policy,
    trigger,
    scopedHolds,
    rightsState: context.verifiedRightsState,
    legalConditions: context.reviewedLegalConditions,
    now: context.trustedClock
  });

  if (!decision.actionable) {
    return { action: decision.action, reason: decision.reason };
  }

  return {
    action: decision.dispositionAction,
    policyVersion,
    scope: decision.exactScope,
    decisionRef: decision.auditRef
  };
}
~~~

### 35.1. Điều nào bắt buộc thuộc nguồn có thẩm quyền?

- Business event có thật và đúng subject/tenant.
- Policy đã phê duyệt.
- Quyết định pháp lý/exception đã được đánh giá.
- Hold/restriction còn hiệu lực.
- Thời điểm chuẩn.
- Subject mapping và record scope.

Không cho client tự gửi **hold=false** hoặc **purpose=security** để thay đổi kết quả.

### 35.2. Không dùng việc thiếu hold data làm giấy phép xóa

Nếu hệ thống giữ nghĩa vụ pháp lý gặp lỗi, có thể cần **pause và escalation** thay vì tự xóa ngay. Nhưng lỗi hold service không thể là lý do để lưu dữ liệu vĩnh viễn; cần SLA recovery và audit.

## 36. Execution plan với idempotency và retry

~~~javascript
// Pseudocode minh họa, không dùng production nguyên mẫu.
async function executeDisposition(task, adapter) {
  const key = [
    task.decisionRef,
    task.adapterId,
    task.scopeHash,
    task.policyVersion
  ].join(":");

  if (await completedTaskStore.hasVerifiedOutcome(key)) {
    return completedTaskStore.getOutcome(key);
  }

  const freshDecision = await policyEngine.revalidateAtExecution(task);

  if (!freshDecision.canExecute) {
    return outcome("PAUSED", freshDecision.reason);
  }

  const result = await adapter.applyScopedDisposition({
    action: freshDecision.action,
    dataProduct: freshDecision.dataProduct,
    subjectRef: freshDecision.subjectRef,
    tenantRef: freshDecision.tenantRef,
    scopeVersion: freshDecision.version
  });

  await outcomeStore.recordWithoutRawPersonalData({
    key,
    adapter: adapter.name,
    status: result.status,
    evidenceRef: result.sanitizedEvidenceRef
  });

  return result;
}
~~~

### 36.1. Idempotency không đồng nghĩa exactly-once

Queue có thể giao lặp event. Nếu adapter đã xóa record nhưng ACK bị mất, retry có thể nhận **NOT_FOUND**. Cần kiểm tra ngữ nghĩa **đã xử lý đúng record** thay vì coi NOT_FOUND bất kể scope là thành công.

### 36.2. Revalidate trước khi thao tác có tác động lớn

Giữa lúc tạo lệnh và lúc chạy, legal hold có thể được ban hành hoặc policy đổi. Với hành động xóa không thể đảo, cần thiết kế **time-of-check/time-of-use**, trạng thái/version và quyền phê duyệt theo mức rủi ro.

### 36.3. Partial failures là trạng thái bình thường

Một hệ thống có thể thành công, một vendor timeout, một warehouse cần compaction. Coordinator phải **ghi per-adapter outcomes, retry có kiểm soát, dead-letter và escalation**, không trả một cờ DONE toàn cục khi còn outstanding scopes.

### 36.4. Không phá dữ liệu khi input trùng ID

Khóa idempotency cần bao gồm **tenant, data product, action/decision và version** phù hợp; tránh một lệnh xóa subject A tình cờ áp sang B vì numeric ID trùng.

## 37. Reconciliation định kỳ: vì sao event-driven vẫn chưa đủ?

Event có thể mất, subscriber có thể chết, SDK/vendor có thể xử lý dữ liệu ngoài đường orchestration hoặc một hệ thống clone mới được tạo.

### 37.1. Đối chiếu hai phía

- **Policy → Systems:** Với data class X, những adapter/copies nào bắt buộc có?
- **Systems → Policy:** Mỗi dataset/copy đang tồn tại có policy ID, owner, trigger và hạn không?

Nếu một table hoặc bucket mới có PII nhưng không có retention mapping, đó là **unmapped copy**, không nên chờ DSAR đầu tiên mới nhận ra.

### 37.2. Mẫu trạng thái reconciliation

~~~yaml
reconciliation_run: synthetic-2026-11-30
policy_registry_version: snapshot-ref-v4
scope:
  environments: [test_synthetic_environment]
  data_products: [learner_progress]
observed_adapters:
  - transactional_db
  - search_index
  - analytics_warehouse
  - email_processor
  - managed_backup
results:
  transactional_db: VERIFIED
  search_index: VERIFIED
  analytics_warehouse: FAILED_STALE_PARTITION
  email_processor: ACKNOWLEDGED_NOT_VERIFIED
  managed_backup: UNDER_APPROVED_RETENTION_WITH_RESTORE_RECONCILIATION
coverage:
  missing_adapters:
    - legacy_export_bucket
overall: NOT_FULLY_VERIFIED
owners:
  - data_platform
  - vendor_management
next_actions:
  - fix_stale_warehouse_partition
  - verify_processor_deletion
  - inventory_legacy_export_bucket
~~~

### 37.3. Số bản ghi còn lại cần được diễn giải đúng

Nếu count giảm từ 100 xuống 0 có thể là tín hiệu tốt, nhưng cần kiểm tra **đúng tenant/partition, bản sao dẫn xuất, cache, replica và điều kiện giữ hợp lệ**. Không chỉ dùng COUNT(*) một bảng thay cho verification.

## 38. “Tombstone” và ngăn dữ liệu bị tái tạo

Một record đã được disposed có thể xuất hiện lại vì:

- Reprocessing event log.
- Rebuilding warehouse từ snapshot cũ.
- Restoring backup.
- Vendor resynchronization.
- Offline mobile uploads.
- Late CDC events.
- Data science notebook backfill.
- Search reindex từ raw archive.

### 38.1. Privacy state ledger

Một **privacy state ledger** có thể ghi nhận action đã được xác minh cho subject/data scope để consumer nhận biết điều kiện hiện hành.

~~~text
decision_ref: DISP-EXAMPLE-041
scope: subject_ref + data_product + tenant_ref
state: DISPOSED_OR_RESTRICTED_PER_DECISION
policy_version: 4
effective_time: verified_event_time
allowed_replay: according_to_policy
retention_of_ledger: separately_assessed
~~~

### 38.2. Ledger có thể là dữ liệu cá nhân

Dù chỉ có subject_ref và action, ledger vẫn có khả năng liên kết cá nhân. Cần **purpose, quyền truy cập, retention và minimization** cho chính ledger. Không tạo một danh sách “những người đã yêu cầu xóa” không thời hạn cho mọi service.

### 38.3. Khi nguồn backup được phục hồi

Không để bản restored public query trước khi reconcile. Có thể chạy **quarantine restore → apply privacy state → verify → authorize reopening**.

## 39. Multi-tenant: không áp nhầm chính sách của khách hàng này cho khách hàng khác

Một SaaS có thể phục vụ:

- Trường A với thời hạn chứng từ và hợp đồng riêng.
- Trường B thuộc nước khác có điều kiện khác.
- Nhóm người học trẻ em và nhóm người học người lớn.
- Dữ liệu do trường làm controller và dữ liệu do nền tảng tự quyết định mục đích khác nhau.

### 39.1. Decision key có thể gồm

~~~text
(data_product,
 purpose,
 controller_scope,
 tenant_ref,
 data_subject_category,
 applicable_rule_set,
 valid_exception_set,
 policy_effective_version)
~~~

Đây là cấu trúc khái niệm; không nhất thiết mọi trường đều làm chính sách khác nhau. Chỉ dùng những thuộc tính cần thiết và đáng tin.

### 39.2. Không “lấy thời hạn dài nhất” cho toàn hệ thống

Một tenant có nghĩa vụ giữ đặc biệt không cho phép kéo dài dữ liệu của tenant khác. Ngược lại, xóa theo policy tenant A không được vô tình xóa record còn cần giữ hợp lệ của B.

### 39.3. Policy segmentation phải áp dụng tới downstream

Warehouse gộp dữ liệu nhiều tenant là thách thức: khi tenant A hết hạn, không thể chỉ drop partition chung nếu B còn nghĩa vụ giữ. Có thể cần **subject/tenant partitioning, row-level deletion, re-aggregation hoặc kiến trúc lưu tách ngay từ đầu**.

## 40. Trẻ em, người dễ bị tổn thương và dữ liệu đặc biệt

Retention dài với dữ liệu nhạy cảm có thể tăng khả năng tiết lộ, kỳ thị hoặc sử dụng ngoài mục đích. Cần xem tính cần thiết và khả năng giảm dữ liệu.

### 40.1. Ví dụ lĩnh vực giáo dục

Một thông tin **“cần dùng phụ đề trong lớp”** có thể phục vụ bố trí hỗ trợ; không nhất thiết cần giữ **chẩn đoán và lịch sử trao đổi y tế** ở mọi hệ thống giảng dạy. Khi mục đích hỗ trợ kết thúc hoặc thay đổi, policy có thể cần giới hạn nhiều hơn so với kết quả học tập cần cho một nghĩa vụ hợp lệ.

### 40.2. Trẻ em có thể chuyển nhóm quyền theo thời gian

Tuổi và tư cách đại diện có thể thay đổi; retention và quyền truy cập phải xét **loại dữ liệu, mục đích, thẩm quyền và luật**. Không duy trì vô thời hạn danh sách phụ huynh có quyền nhận mọi dữ liệu vì một quan hệ cũ.

### 40.3. Bản copy free text khó kiểm soát

Support notes, assignment text, chat hoặc AI prompts có thể chứa thông tin nhạy cảm về nhiều người. **Field-level TTL** của một cột message có thể chưa đủ; cần đánh giá **nội dung, source và người thứ ba** theo mức rủi ro.

## 41. Kiểm soát truy cập khi dữ liệu chờ disposal

Một bản ghi hết mục đích nhưng chưa xóa được ở một system có thể vẫn tồn tại. Cần giới hạn **use while pending**.

### 41.1. Những biện pháp bù trừ có thể có

- Chặn query ngoài workflow disposal/legal hold.
- JIT access cho remediation.
- Ngừng index/search hiển thị.
- Hạn export/đối tác.
- Hạn chế pipeline reuse.
- Mã hóa và giới hạn key access.
- Quarantine dataset hoặc partition khi phù hợp.
- Giám sát và audit quyền đã sử dụng.
- Giảm thời gian tồn đọng và có escalation.

### 41.2. Không gọi “quarantine” là xóa

Quarantine có thể giảm khả năng tiếp cận, nhưng data vẫn tồn tại. Cần **owner, thời hạn, mục đích hợp lệ, phương án kết thúc và bằng chứng**.

### 41.3. Thao tác bảo mật không thay căn cứ lưu giữ

Khi dữ liệu không còn lý do hợp lệ để giữ, việc chỉ mã hóa không tự thay nghĩa vụ disposal. Ngược lại, khi phải giữ hợp lệ, encryption và access restriction giúp giảm tác động nhưng vẫn phải có policy retention.

## 42. Đồng bộ SLA và SLO: điều gì nên đo?

Một policy có thể quy định **thời gian xử lý theo nghĩa vụ cụ thể**, nhưng không nên tự chọn một ngưỡng rồi tuyên bố là “luật yêu cầu”.

### 42.1. Các mốc cần tách

| Mốc | Ý nghĩa |
| --- | --- |
| Business trigger timestamp | Sự kiện làm bắt đầu đồng hồ |
| Eligibility timestamp | Khi dữ liệu đủ điều kiện xử lý cuối vòng đời |
| Decision approved timestamp | Khi phạm vi và ngoại lệ được quyết định |
| Job queued timestamp | Khi lệnh được phát |
| Adapter started/acknowledged | Hệ thống nhận và bắt đầu |
| Adapter executed | Đã chạy hành động |
| Verification timestamp | Đã chứng minh trong scope |
| Backup expiry milestone | Đã tới vòng đời snapshot có liên quan |
| Rights response milestone | Thời điểm phản hồi chủ thể theo luật |
| Case closed timestamp | Hoàn tất/phần ngoại lệ đã rõ |

### 42.2. Ví dụ SLO nội bộ cần tùy chỉnh

- Phát hiện retention mismatch trên data products quan trọng.
- Tỷ lệ adapter có outcome verified thay vì chỉ acknowledged.
- Độ trễ từ eligibility tới execution theo từng data class.
- Số records/copies quá hạn không có exemption hợp lệ.
- Thời gian xử lý vendor backlog.
- Tỷ lệ restore test bảo đảm không reintroduce disposed data.
- Tỷ lệ policies có owner/effective version/mapping.
- Tỷ lệ unknown copies được phân loại.
- Số permissions vẫn cho truy cập dữ liệu pending disposal.

**Không gán con số giả định thành SLA pháp lý**. Deadline do luật/hợp đồng/policy được đánh giá quyết định.

## 43. Giám sát drift: policy đúng nhưng hạ tầng đã đổi

Những thay đổi cần trigger review:

- Tạo bảng/cột dữ liệu cá nhân mới.
- Đổi mục đích hoặc loại dữ liệu thu thập.
- Thay retention trigger hoặc TTL.
- Thêm topic, queue, DLQ, event archive.
- Thay backup policy, snapshot, cloud region.
- Thêm vendor/subprocessor.
- Đổi SDK có auto-capture.
- Tạo search/vector index mới.
- Thêm AI prompt logs hoặc training use case.
- Thêm BI report/export target.
- Thay chính sách legal hold.
- Đổi quyền DSAR hoặc account closure workflow.
- Thay timezone/calculation engine.
- Đổi data source/migration/restore architecture.
- Thay access scope cho dữ liệu lưu lâu.
- Thay chính sách anonymization.
- Phát hiện dữ liệu nhiều người trong free text.
- Bắt đầu phục vụ tenant/controller mới.

### 43.1. Runtime detection cần bao phủ manual changes

CI/CD có thể chặn PR sai nhưng admin vẫn tạo snapshot thủ công hoặc vendor thay retention từ xa. Cần **policy reconciliation trên thực tế, inventory event, vendor notifications và access logs**.

### 43.2. Không kết luận “không có drift” nếu scanner thiếu quyền

Kết quả scan không thấy tài nguyên có thể do **không có quyền truy cập account mới, API timeout, network lỗi hoặc collector ngừng chạy**. Phải báo **COVERAGE_GAP**, không coi zero findings = pass.

## 44. CI/CD gate cho retention-aware systems

~~~mermaid
flowchart TD
    A[PR: schema/API/vendor/infra change] --> B[Detect data lifecycle impact]
    B --> C[Map new data class / purpose / copies]
    C --> D[Resolve approved policy/version]
    D --> E[Assess retention and rights controls]
    E --> F[Generate adapter contracts/tests]
    F --> G{Mandatory tests and review pass?}
    G -->|No| H[Block release / remediation]
    G -->|Yes| I[Deploy policy-bound config]
    I --> J[Runtime reconciliation + evidence]
    J --> K[Review on drift/incident]
~~~

### 44.1. Những test quan trọng khi thêm nguồn dữ liệu

- Có canonical policy ID?
- Có owner?
- Có business trigger được xác minh?
- Có scope tenant/subject?
- Có disposal action và right/hold handling?
- Có retention của primary và copies?
- Có consumer/warehouse/AI adapter?
- Có backup/restore reconciliation?
- Có vendor flow-down/retention contract nếu nhận dữ liệu?
- Có tests không tái tạo disposed records?
- Có monitoring và coverage?

### 44.2. Không sử dụng “sẽ bổ sung sau” cho dữ liệu nhạy cảm không có kiểm soát

Tùy rủi ro và luật, một nguồn mới chưa có retention mapping có thể cần **block release** hoặc dùng biện pháp tạm có thẩm quyền/giới hạn rõ. Không để status PENDING kéo dài khi dữ liệu thật tiếp tục được nhân bản.

## 45. Ma trận kiểm thử tích hợp retention theo hệ thống

| Test ID | Tình huống | Kỳ vọng |
| --- | --- | --- |
| RET-01 | Course completion event hợp lệ | Tính trigger đúng theo policy |
| RET-02 | updated_at bị ETL thay | Không reset retention clock |
| RET-03 | Thiếu business trigger | REVIEW/COVERAGE_GAP, không giữ vô hạn mặc định |
| RET-04 | Policy v4 thay v3 | Có migration/effective date theo quyết định |
| RET-05 | Tenant A/B có policy khác | Không áp nhầm |
| RET-06 | Record có legal hold hợp lệ | Không dispose trái hold |
| RET-07 | Hold hết được giải phóng | Re-evaluate current policy |
| RET-08 | Lệnh xóa bị giao lặp | Idempotent và đúng scope |
| RET-09 | Vendor timeout sau đã thực thi | Retry không xóa sai record |
| RET-10 | Warehouse adapter thất bại | Overall không được báo VERIFIED_COMPLETE |
| RET-11 | Search index còn stale document | Không cho truy xuất trái policy |
| RET-12 | Cache chưa invalidated | Không trả stale personal response |
| RET-13 | CDN cache lẫn tenant | Cô lập quyền và TTL đúng |
| RET-14 | Event replay sau disposal | Không hồi sinh dữ liệu trái điều kiện |
| RET-15 | Dead-letter queue có payload cá nhân | Được kiểm tra lifecycle/TTL |
| RET-16 | Primary deleted, replica lag | Reconciliation theo trạng thái thực |
| RET-17 | Soft delete nhưng raw record vẫn query được | Không tuyên bố erased nếu chưa đáp ứng |
| RET-18 | Object version tồn tại sau delete marker | Version-aware check |
| RET-19 | PDF preview và OCR index chưa xóa | Trace descendants |
| RET-20 | Data warehouse materialized view chưa refresh | Không leak record stale |
| RET-21 | Analytics data chỉ pseudonymized | Không tự coi anonymous |
| RET-22 | Model feature store giữ label cá nhân | Có policy/lineage và action phù hợp |
| RET-23 | Vendor chỉ ACK delete | Chưa VERIFIED |
| RET-24 | Vendor giữ log lâu hơn contract | Trigger remediation/review |
| RET-25 | Restore snapshot trước khi xóa | Reconcile trước khi phục vụ |
| RET-26 | Clone production sang staging | Retention/rights/access/TTL riêng |
| RET-27 | New subprocessor của vendor | Điều kiện flow-down/retention được xem |
| RET-28 | New cloud backup region | Contract/transfer/retention review |
| RET-29 | Scanner không có quyền account | Coverage gap, không PASS |
| RET-30 | Legal hold được tạo trong lúc job chờ | Revalidate trước action |
| RET-31 | Consent tùy chọn thay giữa queue và consume | Respect current applicable conditions |
| RET-32 | Quyền hạn chế xử lý | Chặn purpose/action bị hạn chế ở mọi nơi |
| RET-33 | Account close nhưng billing record cần giữ | Tách field/purpose hợp pháp |
| RET-34 | Dữ liệu người thứ ba trong support ticket | Review redaction/rights phù hợp |
| RET-35 | Backup hết hạn theo lifecycle | Xác minh expiry đúng scope |
| RET-36 | Xóa tombstone ledger trước khi backfill | Không reintroduce dữ liệu |
| RET-37 | Policy deletion bị rollback code | Không phục hồi disposed data trái rule |
| RET-38 | Unauthorized analyst export | Không tạo copy ngoài scope |
| RET-39 | Thay đổi timezone | Boundary tính hạn vẫn đúng |
| RET-40 | Multiple data sources share subject ID | Không xóa nhầm tenant/person khác |

### 45.1. Test bằng dữ liệu giả lập

Tạo **hai tenant, một người có hold hợp lệ giả, một record đã hết hạn, một log chứa marker nhạy cảm giả, một backup snapshot mô phỏng và một vendor test adapter**. Không lấy raw production data để thử xóa hoặc restore.

### 45.2. Tách policy unit tests với end-to-end

Một hàm tính **eligible=true** có thể đúng nhưng event bus không gửi lệnh tới warehouse. Cần **unit tests cho policy, integration tests cho adapters, end-to-end tests cho copies/rights và failure tests cho retry/restore**.

## 46. Given–When–Then cho failure paths

### 46.1. Dữ liệu không sống lại sau restore

~~~gherkin
Feature: Retention survives backup restoration

Scenario: An old snapshot contains a disposed learner record
  Given synthetic learner A has a verified lawful disposal outcome
  And a controlled snapshot was created before that outcome
  When the snapshot is restored into an isolated recovery environment
  Then the current privacy state ledger is reconciled
  And learner A is not re-exposed contrary to the applicable decision
  And the test records policy, snapshot and restore versions
~~~

### 46.2. Legal hold được tôn trọng

~~~gherkin
Scenario: Valid hold prevents scoped disposal
  Given an approved legal hold applies to record class X and subject A
  And regular retention eligibility is reached
  When the disposition orchestrator evaluates record A
  Then the prohibited disposal action is not executed
  And unrelated records are not retained solely because of the hold
  And the hold gets reviewed according to its approved process
~~~

### 46.3. Vendor acknowledgement không hoàn thành case

~~~gherkin
Scenario: Vendor accepts deletion but has not verified execution
  Given a valid scoped deletion instruction was sent to processor V
  And V responds with an acknowledgement
  When the orchestrator reconciles the case
  Then V remains ACKNOWLEDGED_PENDING_EXECUTION
  And the overall case is not falsely marked verified
  And a permitted follow-up is scheduled under its workflow
~~~

### 46.4. Không dùng timestamp do client tự tạo để kéo dài

~~~gherkin
Scenario: Background synchronization must not reset retention
  Given the approved retention trigger is course_record_finalized
  And a synthetic learner has no new applicable business event
  When a background ETL updates a technical timestamp
  Then the original approved trigger remains unchanged
  And no unauthorized retention extension occurs
~~~

### 46.5. Xử lý hệ thống không có policy mapping

~~~gherkin
Scenario: A new personal-data table lacks a retention policy mapping
  Given a new table stores an approved synthetic personal-data marker
  And no policy/adapter is registered for that data class
  When release validation runs
  Then the change is blocked or escalated by the documented risk gate
  And the table is reported as UNMAPPED_RETENTION_SCOPE
  And no success status is fabricated
~~~

## 47. KPI vận hành và chất lượng đồng bộ

| KPI | Mục tiêu đánh giá | Cẩn trọng |
| --- | --- | --- |
| Tỷ lệ data products có retention policy được duyệt | Coverage | Cần kiểm tra áp vào copies |
| Tỷ lệ copies có execution adapter | Enforcement | Adapter có thể chưa thực sự chạy |
| Tỷ lệ verified dispositions | Kết quả | Không đồng nhất ACK và VERIFIED |
| Số records quá hạn không có hold/exemption | Retention debt | Cần scope và phân loại |
| Tuổi các findings chưa khắc phục | Rủi ro tồn đọng | Xếp theo tác động người dùng |
| Tỷ lệ thiếu trigger/owner | Metadata gap | Không dùng blank thành infinite |
| Số policy/contract version mismatches | Drift | Phải xem cả vendor và runtime |
| Tỷ lệ DSAR case đầy đủ downstream | Rights effectiveness | Một vendor pending = chưa đầy đủ |
| Restore tests PASS theo data class | Khả năng chống resurrection | Test đúng snapshot/policy version |
| Tỷ lệ vendor deletion verified | Chain effectiveness | Bằng chứng vendor có giới hạn |
| Tỷ lệ queue/DLQ có lifecycle | Copy coverage | Có thể cần đo replay |
| Số legal holds quá hạn review | Exception hygiene | Không ép tháo hold trái luật |
| Số dữ liệu nhạy cảm trong logs ngoài contract | Source minimization | Không lưu raw field vào metric |
| Số retention events mất/delayed | Orchestration reliability | Phải theo source và consumer |
| Số dữ liệu tái xuất hiện sau dispose | Failure severity | Cần containment |
| Tỷ lệ scanner coverage gaps | Độ tin cậy kết luận | 0 findings không có nghĩa 0 copies |
| Số downstream mới chưa policy mapping | Architecture governance | Phải khắc phục trước xử lý thật |
| Số incident privacy từ retention failure | Tác động thực | Không làm đẹp KPI bằng cách không ghi nhận |

### 47.1. Không biến tỷ lệ PASS thành kết luận tuân thủ tổng quát

Một công ty có 98% adapters verified nhưng 2% còn lại là **hồ sơ y tế/trẻ em** ở vendor chưa được kiểm có thể phải ưu tiên xử lý. Báo cáo gồm **severity, data class, affected subjects, evidence limitations và owner**.

### 47.2. Dùng biểu đồ với ngữ cảnh

Có thể vẽ theo **time-to-disposal, unresolved adapters và policy drift**, nhưng không hiển thị danh sách cá nhân hoặc health data trong dashboard công khai.

## 48. Risk register cho đồng bộ retention

| ID | Kịch bản | Hậu quả đối với cá nhân | Kiểm soát/owner |
| --- | --- | --- | --- |
| RR-01 | Xóa primary nhưng warehouse còn raw records | Dữ liệu tiếp tục được dùng ngoài mục đích | Lineage + warehouse adapter, data platform |
| RR-02 | Support ticket nhạy cảm ở vendor giữ vô hạn | Tiết lộ riêng tư, khó thực hiện quyền | DPA/TTL, vendor owner |
| RR-03 | Backup restore hồi sinh record đã xóa | Dữ liệu tái sử dụng ngoài kỳ vọng | Restore reconciliation, backup team |
| RR-04 | CDC thêm cột nhạy cảm vào data lake | Lan truyền dữ liệu vượt scope | Schema/field gate, data engineering |
| RR-05 | Legal hold chung giữ cả dữ liệu không liên quan | Giữ quá mức và quyền bị cản | Scoped hold review, legal/privacy |
| RR-06 | Retention trigger reset mỗi ETL | Giữ vô hạn không chủ đích | Verified business trigger, product team |
| RR-07 | DSAR chỉ ACK của vendor | Người dùng tưởng yêu cầu hoàn tất | Verified outcomes, privacy operations |
| RR-08 | AI feature tồn tại sau xóa chat | Dữ liệu suy diễn tiếp tục dùng | AI lineage/adapter, AI team |
| RR-09 | Cache trả record đã hạn chế | Lộ thông tin sai quyền | Invalidation/authorization, platform |
| RR-10 | Queue replay sau rút consent | Hoạt động tùy chọn tiếp diễn trái điều kiện | Consumer purpose gate, event team |
| RR-11 | Xóa nhầm chứng từ bắt buộc giữ | Mất tài liệu, ảnh hưởng quyền/khả năng chứng minh | Legal hold/legal obligation checks, finance/legal |
| RR-12 | Xóa nhầm tenant do ID trùng | Mất dữ liệu của người khác | Tenant binding, engineering |
| RR-13 | Vendor thay retention/region không báo | Luồng ra ngoài phạm vi đánh giá | Change controls, vendor governance |
| RR-14 | Local export không được dọn | Dữ liệu ngoài IAM và retention | Export controls, endpoint/security |
| RR-15 | Monitoring lưu raw hồ sơ để chứng minh xóa | Tạo bản sao mới chứa PII | Metadata-only evidence, privacy/security |
| RR-16 | Scanner không thấy account mới | Kết luận sai rằng tất cả đã xử lý | Coverage monitoring, cloud platform |
| RR-17 | Policy rollback phục hồi quyền/dữ liệu cũ | Resurrection và mục đích sai | Immutable decision history, SRE |
| RR-18 | Ẩn danh giả bằng hashed ID | Vẫn theo dõi/nhận dạng người học | Anonymization review, analytics/privacy |

### 48.1. Đánh giá likelihood và impact

Không chỉ chấm “số bản ghi tồn đọng”. Cần xem **nhóm chủ thể, độ nhạy, thời gian, ai còn quyền, khả năng tái định danh, bên nhận, hậu quả và khả năng khắc phục**. Một lượng nhỏ dữ liệu sức khỏe có thể nghiêm trọng hơn nhiều log kỹ thuật tổng hợp.

### 48.2. Risk acceptance có giới hạn

Một owner không thể “chấp nhận rủi ro” để bỏ yêu cầu pháp lý bắt buộc. Nếu có ngoại lệ vận hành hợp lệ, phải ghi **cơ sở, scope, compensating controls, thời hạn xem lại, residual risk và approval**.

## 49. Incident response khi retention đồng bộ sai

Một sự cố retention có thể không phải lúc nào cũng là một **personal data breach** theo định nghĩa luật, nhưng có thể gây tác động privacy và cần khắc phục kịp thời.

### 49.1. Các kiểu phát hiện

- Dữ liệu quá hạn vẫn hiển thị.
- Vendor còn bản ghi sau khi tuyên bố đã xóa.
- Backup restore làm hồ sơ cũ hoạt động trở lại.
- Legal hold bị bỏ qua khiến chứng từ mất.
- Xóa nhầm tenant khác.
- Luồng marketing dùng dữ liệu đã mất điều kiện.
- Warehouse đang chứa dữ liệu người học ngoài mục đích.
- SDK/event tracker vẫn gửi raw data vào logs.
- Data subject nhận thông tin không chính xác rằng mọi copy đã bị xóa.

### 49.2. Quy trình phản ứng

~~~mermaid
flowchart TD
    A[Phát hiện mismatch] --> B[Phân loại: over-retention, wrong deletion, resurrection]
    B --> C[Contain rủi ro, giữ evidence tối thiểu]
    C --> D[Xác định data class, subjects, systems, thời gian]
    D --> E[Kiểm tra legal obligations, rights, contracts]
    E --> F[Privacy/legal/security đánh giá tác động]
    F --> G[Remediate primary và descendants]
    G --> H[Vendor coordination và backups/replay]
    H --> I[Kiểm thử regression/verification]
    I --> J[Thông báo/hỗ trợ khi có nghĩa vụ]
    J --> K[Đóng case với owner và evidence]
~~~

### 49.3. Không xóa log điều tra một cách bừa bãi

Khi có sự cố, có thể cần giữ chứng cứ tối thiểu theo nghĩa vụ; ghi nhận **legal hold/incident scope** phù hợp, thay vì xóa mọi dấu vết hoặc copy raw dữ liệu ra một spreadsheet không bảo vệ.

### 49.4. Không tự tuyên bố “breach” chỉ vì job trễ

Cần phân biệt **policy non-compliance, security incident, personal data breach và data loss** theo tình huống và luật, nhất là khi một hành động xóa nhầm cũng có thể ảnh hưởng **tính sẵn sàng/toàn vẹn**.

## 50. PIA/DPIA cho thay đổi retention architecture

Khi thiết kế/đổi policy, nhất là với dữ liệu nhạy cảm, trẻ em, AI, profiling, giám sát liên tục hoặc nhiều bên nhận, cần sàng lọc **PIA/DPIA theo điều kiện luật**.

### 50.1. Các câu hỏi đánh giá

1. Dữ liệu nào có thể nhận dạng cá nhân, kể cả nhãn suy diễn?
2. Mục đích nào thực sự cần giữ mỗi field?
3. Có thể giữ **aggregate/kết quả** thay raw records không?
4. Trigger/thời hạn dựa trên nhu cầu/nghĩa vụ nào?
5. Bản copy nào nằm trong vendor, cloud, logs, backup, AI?
6. Cơ chế xóa/hạn chế có thực thi ở từng nguồn không?
7. Có thể hạn quyền truy cập khi phải giữ lâu?
8. Có rủi ro dữ liệu hồi sinh qua restore/replay?
9. Có vùng/bên nhận thay đổi điều kiện chuyển quốc tế?
10. Quyền và minh bạch của người dùng được đáp ứng ra sao?
11. Khi một adapter thất bại, ai chịu trách nhiệm?
12. Có evidence để giải trình mà không giữ thêm raw data?

### 50.2. Không làm DPIA chỉ vì một checkbox compliance

DPIA (khi áp dụng) cần phân tích **tính cần thiết/tương xứng, rủi ro với quyền và tự do, biện pháp giảm và rủi ro còn lại**, không chỉ mô tả cron schedule. PIA nội bộ có thể dùng với những thay đổi chưa tới ngưỡng DPIA nhưng vẫn đáng đánh giá.

### 50.3. Các phương án thay thế

- Không thu một field không cần.
- Không sao chép sang analytics hoặc vendor.
- Giữ kết quả tối thiểu thay raw events.
- Tách các mục đích với retention/rights riêng.
- Hạn quyền archive và backup.
- Dùng lifecycle tự động thay thao tác thủ công.
- Cải thiện lineage và điều phối deletion.
- Chọn vendor hỗ trợ kiểm chứng và offboarding.
- Từ chối use case nếu không chứng minh điều kiện hợp lệ.

## 51. Tình huống xuyên suốt: LearnFlow đồng bộ retention qua tám hệ thống

### 51.1. Bối cảnh

**LearnFlow** là nền tảng giả định cung cấp dịch vụ học trực tuyến cho nhiều trường. Trong một số hoạt động, trường giữ vai trò controller và LearnFlow xử lý thay; ở những hoạt động khác cần đánh giá role riêng. Dữ liệu gồm:

- Hồ sơ tài khoản và liên hệ.
- Tiến độ, bài nộp, điểm, chứng chỉ.
- Ticket hỗ trợ và nội dung tự do.
- Log đăng nhập và sự cố.
- Event analytics tùy chọn.
- Hệ thống gợi ý bài và AI chatbot.
- Chứng từ thanh toán.
- DSAR/rights requests.

Kiến trúc gồm: primary DB, object storage, search index, event queue, warehouse, email provider, AI provider, backup/DR và hệ thống log.

### 51.2. Hiện trạng có vấn đề

| ID | Phát hiện | Tác động |
| --- | --- | --- |
| LF-01 | Mỗi team định nghĩa TTL riêng | Lưu sai mục đích/thời hạn |
| LF-02 | Cron xóa theo updated_at | ETL reset clock, giữ dữ liệu vô hạn |
| LF-03 | Warehouse không có subject-delete adapter | Bản copy tiếp tục analytics |
| LF-04 | Search index chỉ rebuild mỗi vài tuần | Dữ liệu hết hạn vẫn được tìm |
| LF-05 | Email vendor chỉ ACK deletion | Không thể chứng minh thực thi |
| LF-06 | Queue replay event sau khi mục đích tùy chọn kết thúc | Dữ liệu được dùng trở lại |
| LF-07 | Backup restore không chạy quyền/xóa ledger | Hồ sơ đã disposed tái xuất hiện |
| LF-08 | Legal hold chỉ là comment trong ticket | Không kiểm tra được phạm vi/thời hạn |
| LF-09 | AI embeddings không có source refs | Không truy ra hậu duệ |
| LF-10 | DSAR UI báo DONE khi DB chính đã xóa | Mô tả sai kết quả |
| LF-11 | Cùng policy cho mọi tenant dù hợp đồng khác | Nguy cơ xóa/giữ sai |
| LF-12 | Debug logs giữ raw health_note | Bản sao nhạy cảm ngoài purpose |
| LF-13 | Một BI export còn trên drive nhân viên | Bản sao ngoài kiểm soát |
| LF-14 | Policy v2 và v3 cùng chạy trong production | Mismatch giữa services |

### 51.3. Bước 1: thống nhất canonical schedule

Mỗi data product có **policy ID, purpose, trigger, approved retention criterion, disposition, exception, legal conditions, owner, effective version**. Không ghi ngay một thời hạn chung cho mọi service.

### 51.4. Bước 2: lập copy graph

~~~mermaid
flowchart TD
    A[(Learner primary DB)] --> B[(Read replica)]
    A --> C[Progress events]
    C --> D[(Warehouse)]
    C --> E[(DLQ)]
    A --> F[(Search index)]
    A --> G[Files]
    G --> H[Preview / OCR / CDN]
    A --> I[Email payload]
    I --> J[(Email processor records)]
    A --> K[AI feature generation]
    K --> L[(Vector/feature store)]
    A --> M[(Backup / DR)]
    A --> N[Support logs]
    N --> O[(Error tracker vendor)]
    D --> P[BI export]
~~~

### 51.5. Bước 3: mapping adapter và gaps

| Copy | Execution | Verification | Gap cần giải quyết |
| --- | --- | --- | --- |
| Primary DB | Scoped row/field disposition | Query and policy state | Trigger sai |
| Read replica | Replication propagation | Lag/authorized query | Có thể stale |
| Search | Document removal/reindex | Synthetic subject query | Chậm rebuild |
| Warehouse | Subject/partition disposal | SQL/count/lineage | Adapter thiếu |
| Event queue | TTL, replay gates | Queue configuration/test | Replay ngoài purpose |
| Email vendor | Contract-scoped request | Exec evidence/vendor report | ACK chưa đủ |
| AI/vector | Source-linked removal/rebuild | Synthetic retrieval test | Thiếu lineage |
| Backup | Lifecycle/restore reconciliation | Isolated restore drill | Chưa có rights ledger |
| Files/CDN | Object/version/preview purge | File/link/cache tests | Bản preview bị sót |
| Logs | Log schema/retention job | Test marker/metadata scan | Raw fields thừa |
| BI exports | Distribution/recipient rules | Export registry/endpoint review | Local copies chưa rõ |

### 51.6. Bước 4: thiết kế luồng xử lý

Một sự kiện **course_record_finalized** được ghi cùng outbox; orchestrator kiểm tra policy/hold/tenant rồi phát task. Các adapter xác nhận riêng. Sau đó reconciliation phát hiện bản còn ở search/warehouse/vendor. Case chỉ đóng khi **các obligations trong scope được xác minh** hoặc có ngoại lệ hợp lệ rõ.

### 51.7. Bước 5: giải quyết backup và legal hold

Backup không nhất thiết xóa từng row ngay nhưng phải có **approved lifecycle, quyền cách ly và restore reconciliation**. Legal hold phải có scope/owner/review, không giữ toàn bộ tài khoản vì một trường chứng từ cần bảo toàn.

### 51.8. Bước 6: kiểm thử trước khi go-live

- Hai tenants có policy khác.
- Record hết hạn và record có hold hợp lệ.
- ETL thay timestamp kỹ thuật.
- Warehouse adapter bị tắt.
- Search index stale.
- Queue giao lặp, retry và replay.
- Vendor trả ACK nhưng chưa execute.
- Restore từ snapshot chứa dữ liệu đã disposed.
- AI vector index còn source chunk cũ.
- CDN/preview giữ file cũ.
- BI export chứa hidden sheet/metadata.
- Chính sách đổi phiên bản giữa job.

### 51.9. Quyết định Go/No-go

**No-go** nếu hệ thống rủi ro cao mới thu/nhân bản dữ liệu cá nhân nhưng không có policy mapping/rights path, hoặc còn cơ chế xử lý sai có thể gây xóa nhầm dữ liệu bắt buộc giữ hay tiếp tục dùng dữ liệu nhạy cảm ngoài mục đích. Với gaps đã biết, cần **ngăn luồng mới, biện pháp tạm có thẩm quyền hoặc đổi thiết kế**, không chỉ tạo ticket sau deploy.

### 51.10. Bằng chứng kết quả

Một gói chứng cứ phải cho thấy **policy version, chủ thể/dataset giả lập, trigger, quyết định, các adapters, outcomes, cleanup bản cũ, restore test và unknown gaps**. Không sao chép toàn bộ hồ sơ thật vào tài liệu QA.

## 52. Tình huống phụ: thay policy khiến dữ liệu bị giữ lâu hơn

Một nhóm phân tích đề nghị đổi dữ liệu hành vi từ “phân tích kết thúc trong một thời hạn đã duyệt” sang “giữ vĩnh viễn để huấn luyện AI trong tương lai”.

### 52.1. Câu hỏi phải trả

- Mục đích mới có cụ thể, cần thiết và hợp lệ không?
- Có cơ sở/điều kiện xử lý phù hợp không?
- Dữ liệu đang có được thu cho mục đích nào?
- Có trường nhạy cảm hoặc trẻ em?
- Có thể dùng aggregate hoặc synthetic data không?
- Có phải cập nhật privacy notice/consent hoặc quyền?
- Có vendor/model processor và subprocessor nào?
- Retention ở primary, warehouse, feature store và provider ra sao?
- Có cần PIA/DPIA hoặc transfer assessment?
- Policy version có cho áp dụng hồi tố không và theo điều kiện nào?

### 52.2. Không thay duration để né mục đích

Một trường **retention_duration=infinite** không thể trở thành quyết định hợp lệ nếu chỉ do engineering đổi YAML. Phải có đánh giá nghiệp vụ/pháp lý và giới hạn tương xứng.

## 53. Tình huống phụ: xóa nhầm dữ liệu phải giữ hợp lệ

Một disposal job chọn tất cả record account_closed rồi xóa cả chứng từ tài chính đang có nghĩa vụ lưu.

### 53.1. Root cause

- Dùng một **account-level TTL** cho dữ liệu nhiều mục đích.
- Không có legal/business classification.
- Không có adapter-specific policy.
- Job không kiểm tra điều kiện/hold.
- Không có dry-run và review theo rủi ro.
- Không có backup/recovery plan đúng scope.

### 53.2. Bài học

Retention không phải “xóa càng sớm càng tốt” bằng mọi giá. Nó là **đúng mục đích, đúng luật, đúng loại dữ liệu, đúng thời điểm và đúng hành động**, bao gồm giữ có hạn chế khi cần.

## 54. Tình huống phụ: quyền xóa đã thực hiện nhưng dữ liệu xuất hiện lại

Một học viên yêu cầu xóa theo điều kiện hợp lệ. Primary DB đã xử lý, search index và AI features được cập nhật, nhưng tuần sau hệ thống restore từ snapshot cũ để khôi phục lỗi và mở dữ liệu chưa qua reconciliation.

### 54.1. Vì sao sai?

Backup được xem như bản nguồn sự thật bất biến mà không nhận biết **quyết định privacy sau thời điểm snapshot**. Restore có thể gây **resurrection**, tiếp tục truy vấn và chia sẻ ngoài phạm vi.

### 54.2. Sửa thiết kế

- Có **privacy state ledger** được bảo vệ và đồng bộ sau backup.
- Restore ban đầu vào môi trường cách ly.
- Áp lại action xóa/hạn chế đã được quyết định.
- Kiểm tra theo subject/data class/tenant.
- Chỉ đưa hệ thống vào phục vụ sau verification.
- Rà soát những downstream đã tái nhận dữ liệu sai, không chỉ primary.

## 55. Checklist xây chương trình đồng bộ retention

### A. Policy và tính hợp lệ

- [ ] Data classes và purposes được định nghĩa.
- [ ] Có owner, căn cứ/nghĩa vụ/điều kiện được xem theo luật.
- [ ] Có trigger nghiệp vụ rõ, không chỉ updated_at kỹ thuật.
- [ ] Có thời hạn/tiêu chí xác định và disposition được duyệt.
- [ ] Legal hold, restriction và rights requests có logic riêng.
- [ ] Có policy version, effective date và rollback semantics.
- [ ] Có contract/jurisdiction scope theo tenant khi cần.
- [ ] Có minh bạch về thời hạn hoặc tiêu chí theo điều kiện luật.
- [ ] Đã đánh giá sự cần thiết, giảm dữ liệu và PIA/DPIA khi phù hợp.

### B. Mapping và kiến trúc

- [ ] Data copy graph từ source đến descendants.
- [ ] Primary, replicas, backup và PITR có mapping.
- [ ] Search, object versions, preview, cache/CDN có mapping.
- [ ] Queues, retry, DLQ và streaming logs có lifecycle.
- [ ] Warehouses, BI, exports và notebooks có retention.
- [ ] Error trackers/logs/metrics/traces được giảm dữ liệu và quản lý.
- [ ] AI prompts, features, embeddings và vendor logs được đánh giá.
- [ ] Processors/subprocessors có trách nhiệm/retention contract.
- [ ] Mỗi copy có owner, policy và evidence/unknown state.
- [ ] Có xử lý restoration và re-ingestion.

### C. Thực thi và testing

- [ ] Có execution adapter hoặc gap được quản lý.
- [ ] Events sử dụng trusted trigger, outbox khi thích hợp.
- [ ] Có idempotency, retry, dedupe và error handling.
- [ ] Lệnh có scope data product/subject/tenant/purpose.
- [ ] Revalidation trước thao tác nhạy cảm/không thể hoàn tác.
- [ ] Không gửi full PII trong retention commands/audit.
- [ ] Có per-system outcomes, ACK tách VERIFIED.
- [ ] Có integration/E2E/failure/restore tests.
- [ ] Có CI/CD guardrails khi schema/vendor/region đổi.
- [ ] Có continuous reconciliation và coverage báo rõ.

### D. Vận hành và quyền

- [ ] DSAR có xác minh và áp dụng đúng data classes/ngoại lệ.
- [ ] Có cơ chế xử lý restriction xuyên downstream.
- [ ] Có valid holds với review/release.
- [ ] Có retention cho log/audit/ledger của chính orchestration.
- [ ] Có offboarding vendor và return/delete process.
- [ ] Có backup restore drill và re-exposure tests.
- [ ] Có escalation cho vendor/manual/system failure.
- [ ] Có owner, SLA/SLO theo nghĩa vụ được đánh giá.
- [ ] Có risk register, incident playbook và closure evidence.
- [ ] Không báo DONE khi còn adapter không được xác minh.
- [ ] Không dùng ngoại lệ để giữ dữ liệu ngoài mục đích vô hạn.

## 56. Những hiểu lầm phổ biến

| Hiểu lầm | Cách hiểu đúng |
| --- | --- |
| “Retention chỉ là một cron job xóa hàng cũ.” | Cần quyết định nghiệp vụ và điều phối copies/rights. |
| “Một TTL cho toàn bộ users table là đơn giản và đủ.” | Nhiều field có mục đích và nghĩa vụ khác nhau. |
| “Luật bắt buộc mọi dữ liệu sau 30 ngày phải xóa.” | Không có một hạn chung cho mọi activity; phải kiểm tra luật. |
| “Ngày updated_at là mốc tốt cho mọi thứ.” | ETL/backfill có thể reset và giữ vô hạn. |
| “Xóa trên primary nghĩa là đã xóa.” | Warehouse, cache, search, backup, vendor có vòng đời khác. |
| “Soft delete nghĩa là erasure.” | Dữ liệu vẫn có thể được lưu/truy cập. |
| “Backup phải xóa mọi row ngay khi có yêu cầu.” | Xem luật, kỹ thuật, retention và restore reconciliation. |
| “Backup có thể giữ vô hạn để phòng hờ.” | Phải có necessity, lifecycle và điều kiện giữ. |
| “Legal hold cho một hóa đơn giữ toàn bộ clickstream.” | Hold phải scope và purpose-specific. |
| “Đặt hold=true không cần owner.” | Hold cần thẩm quyền, lý do, review và release. |
| “Restriction luôn giống deletion.” | Có thể giữ nhưng cấm một số hoạt động. |
| “Đã ẩn email là đã anonymous.” | ID, hash, event kết hợp vẫn có thể liên kết. |
| “Aggregate luôn không còn dữ liệu cá nhân.” | Nhóm nhỏ/truy vấn chồng lấn có thể suy ngược. |
| “Một service nhận command nghĩa là đã thực thi.” | ACK khác executed/verified. |
| “Vendor ký DPA thì tự xử lý đúng TTL.” | Cần kiểm tra contract, config, logs và kết quả. |
| “Đóng DSAR khi DB xóa là đủ.” | Phải xét downstream và hợp đồng/ngoại lệ. |
| “Hệ thống không hỗ trợ delete thì cứ giữ.” | Cần gap, mitigation, đổi thiết kế hoặc dừng luồng. |
| “Event bus exactly-once nên không cần dedupe.” | Phân tán vẫn có retry/replay và failures. |
| “Policy version mới tự sửa tất cả bản cũ.” | Cần migration/backfill và reconciliation. |
| “Rollback code có thể phục hồi record đã xóa.” | Phải tôn trọng decisions hiện hành và restore controls. |
| “Cloud bucket trống trong scan nghĩa là không có dữ liệu.” | Cần kiểm tra coverage và phân loại. |
| “Chỉ giữ log để an toàn thì không cần privacy.” | Logs vẫn chứa PII; cần purpose, hạn và quyền. |
| “Tombstone không phải dữ liệu cá nhân.” | Có thể liên kết với subject và cần retention riêng. |
| “AI vectors không thuộc retention vì không có email.” | Có thể liên kết/suy diễn dữ liệu cá nhân. |
| “Lưu lâu hơn cho AI training là thay cấu hình.” | Mục đích, căn cứ, quyền và privacy review cần xem. |
| “Đã mã hóa dữ liệu quá hạn thì không cần xóa.” | Mã hóa giảm rủi ro chứ không thay disposition hợp lệ. |
| “Mọi trường hợp xóa là tốt nhất.” | Có nghĩa vụ giữ/hạn chế hợp lệ và bảo đảm dữ liệu. |
| “Mọi hệ thống phải xóa đúng cùng một mili giây.” | Cần bounded consistency, đúng nghĩa vụ và bằng chứng. |
| “Vì vendor ở nước khác nên áp GDPR SCC cho mọi luật.” | Quy định transfer riêng theo từng khuôn khổ. |
| “Đã có dashboard xanh là compliant.” | Cần biết phạm vi quan sát, unknown và dữ liệu còn. |
| “Số records hết hạn bằng 0 chứng minh đã xử lý mọi bản sao.” | Cần lineage, adapters, evidence, restore và vendor verification. |
| “Nếu thông báo quyền riêng tư ghi retention thì hệ thống tự đúng.” | Documentation phải khớp hành vi thực tế. |

## 57. Câu hỏi tự kiểm tra

**Câu 1.** Vì sao chỉ xóa database chính không đủ để chứng minh retention đã đồng bộ?

**Gợi ý:** Còn search, warehouse, queue, cache, backup, vendor, AI, exports và các bản sao khác.

**Câu 2.** Tại sao dùng updated_at làm retention trigger có thể gây giữ dữ liệu vô hạn?

**Gợi ý:** Đồng bộ kỹ thuật cập nhật timestamp mà không có sự kiện nghiệp vụ mới.

**Câu 3.** Một support case có nghĩa vụ giữ một phần chứng cứ nhưng chứa cả nội dung không liên quan. Giữ full ticket vô hạn được không?

**Gợi ý:** Cần đánh giá phạm vi và mục đích giữ hợp lệ, tách hoặc hạn chế phần dữ liệu phù hợp.

**Câu 4.** Policy registry đã ghi duration nhưng warehouse không có adapter. Có thể nói đã triển khai không?

**Gợi ý:** Không, phải ghi coverage gap, có biện pháp và xử lý.

**Câu 5.** Sự khác nhau giữa ACKNOWLEDGED và VERIFIED là gì?

**Gợi ý:** Nhận yêu cầu khác với thực thi được kiểm chứng đúng phạm vi.

**Câu 6.** Vì sao phải giữ policy version trong disposition event?

**Gợi ý:** Phải biết quyết định áp dụng khi nào/cho scope nào, tránh drift khi chính sách đổi.

**Câu 7.** Legal hold có thể cho phép marketing sử dụng dữ liệu được giữ không?

**Gợi ý:** Không tự động; hold liên quan nghĩa vụ giữ, không tạo mục đích mới.

**Câu 8.** Khi legal hold kết thúc, có nên xóa ngay tất cả dữ liệu từng bị hold?

**Gợi ý:** Re-evaluate retention và các điều kiện/nghĩa vụ khác trước.

**Câu 9.** Một queue replay event sau khi người học đổi lựa chọn tùy chọn. Cần kiểm tra gì?

**Gợi ý:** Purpose, điều kiện hiện hành, consumer gate, quyền và retention của event.

**Câu 10.** Dữ liệu đã xóa ở primary bị restore từ snapshot cũ. Control nào giúp tránh tái hiển thị?

**Gợi ý:** Privacy state ledger, isolated restore và reconciliation trước khi cho phục vụ.

**Câu 11.** Hash email có tự giúp dữ liệu giữ lâu trở thành vô danh không?

**Gợi ý:** Không; có thể tái liên kết.

**Câu 12.** Vì sao một partition TTL trong data lake không xử lý mọi DSAR?

**Gợi ý:** DSAR có thể cần xử lý một subject trước khi partition hết hạn.

**Câu 13.** Một công ty dùng cùng retention cho dữ liệu học và hóa đơn. Vấn đề?

**Gợi ý:** Mục đích/nghĩa vụ khác; cần phân loại dữ liệu và tách quy tắc.

**Câu 14.** Khi vendor không có API xóa từng item, kết luận đúng là gì?

**Gợi ý:** Ghi giới hạn kỹ thuật, hợp đồng/retention/restore, điều kiện pháp lý và phương án xử lý; không báo SUCCESS giả.

**Câu 15.** Một model embedding được tạo từ chat cá nhân. Có thể bỏ khỏi data copy graph vì không còn câu chữ gốc không?

**Gợi ý:** Không mặc định; xem khả năng liên kết/suy diễn và mục đích.

**Câu 16.** Tại sao phải kiểm tra quyền truy cập khi dữ liệu đang chờ xử lý cuối vòng đời?

**Gợi ý:** Không được tiếp tục sử dụng ngoài mục đích trong thời gian chưa xóa được.

**Câu 17.** Scanner không thể đọc một cloud account mới. Zero findings có phải PASS?

**Gợi ý:** Không; cần UNKNOWN/COVERAGE_GAP.

**Câu 18.** Policy v4 có thời hạn ngắn hơn v3. Có thể áp ngay cho mọi dữ liệu đang giữ không?

**Gợi ý:** Cần xem effective date, nghĩa vụ, data classes, migration và luật/hợp đồng.

**Câu 19.** Xóa nhầm dữ liệu đang phải giữ có thể gây privacy risk không?

**Gợi ý:** Có; có thể ảnh hưởng tính sẵn sàng, quyền và nghĩa vụ của cá nhân/tổ chức.

**Câu 20.** Retention KPI nào thể hiện hiệu quả hơn số cron jobs đã chạy?

**Gợi ý:** Verified disposition theo data class/copy, overdue obligations, downstream rights, restore success và coverage.

## 58. Bài tập tổng hợp: xây RetentionSync cho nền tảng StudyCore

**Bối cảnh:** **StudyCore** là nền tảng giả định phục vụ nhiều trường. Một số khách hàng có chính sách xử lý theo hợp đồng riêng. Hệ thống có:

1. Account/Profile service.
2. Learning Progress service.
3. Assignment file storage và preview/OCR.
4. Transactional database + read replica.
5. Message queue, event log và DLQ.
6. Search index.
7. Data warehouse/BI.
8. Cloud backup/PITR.
9. Support SaaS.
10. Email processor và subprocessor.
11. Error monitoring và security logs.
12. AI chatbot/model API và vector store.
13. DSAR/rights workflow.
14. Finance/billing record archive.
15. Admin export và employee endpoints.

Dữ liệu cá nhân gồm email, tiến độ, điểm, chứng chỉ, tài liệu bài nộp, support chat, dữ liệu hỗ trợ tiếp cận có thể nhạy cảm, sự kiện truy cập, nhãn AI và chứng từ. Từng loại có thể có mục đích và điều kiện giữ khác nhau; **không cho sẵn thời hạn số học**.

### Những phát hiện ban đầu

- Một cron job dùng **updated_at** cho mọi bảng.
- Warehouse và vector store không được nhắc trong retention schedule.
- Processor email chỉ hỗ trợ ticket xóa thủ công.
- Backup có snapshot nhiều ngày và chưa test khôi phục quyền xóa.
- Legal hold chỉ là tag trong issue tracker, không map tới data class.
- Một service mới lưu prompt trong log.
- Có Data Retention Policy PDF nhưng không có version gắn với code.
- Không có owner cho object versions/preview cache.
- DSAR UI báo hoàn tất sau khi account row bị soft-delete.
- ETL có thể re-ingest toàn bộ file lịch sử.
- Một số tenant có hợp đồng giữ/điều kiện riêng.
- Finance cần giữ một số chứng từ trong khi account closure workflow xóa mọi thứ.
- Một vendor đã đổi log retention mà không báo owner.
- Report export nằm trong collaboration drive không có cleanup.
- Dữ liệu analytics tùy chọn tiếp tục được xử lý từ queue sau thay đổi lựa chọn.

### Nhiệm vụ thực hành

1. **Data inventory:** Liệt kê data classes và các mục đích/nhóm chủ thể liên quan.
2. **Policy requirements:** Xác định điều kiện pháp lý/hợp đồng/nghiệp vụ cần làm rõ trước chọn duration.
3. **Retention triggers:** Đề xuất trigger cho profile, progress, ticket, logs, analytics, finance và AI.
4. **Canonical schedule:** Thiết kế YAML có policy_id/version, scope, trigger, duration placeholder, disposition và owner.
5. **Per-tenant rules:** Thiết kế lựa chọn rule khi các controllers/tenants có điều kiện khác nhau.
6. **Copy graph:** Vẽ nguồn–replica–cache–index–queue–warehouse–AI–vendor–backup–exports.
7. **Mapping table:** Liệt kê từng adapter, năng lực, hạn chế và evidence.
8. **Legal hold:** Thiết kế scope, authority, expiry/review, release và access restriction.
9. **Restriction vs erasure:** Nêu những trường hợp cần giới hạn xử lý thay vì xóa bừa.
10. **Trigger quality:** Giải thích vì sao updated_at gây sai và cách xác minh business event.
11. **Outbox/event bus:** Mô tả event-driven propagation, dedupe, idempotency và retry.
12. **Batch and reconciliation:** Xác định cách phát hiện những hệ thống không nhận event hoặc có bản copy mới.
13. **Queue replay:** Thiết kế cách ngăn dữ liệu ngoài purpose được tái xử lý.
14. **Primary/replica/search:** Mô tả cách xác minh khi xóa ở nguồn nhưng index/cache còn.
15. **Object versions:** Xử lý thumbnails, previews, comments và file versions.
16. **Warehouse:** Đề xuất deletion/partition policies và xử lý materialized views.
17. **AI:** Thiết kế source-linked index/feature retention, prompt logs và vendor requirements.
18. **Backup:** Thiết kế lifecycle, key access và restore reconciliation không làm sống lại dữ liệu đã disposed.
19. **Vendor:** Đề xuất contract, API, verified statuses, rights support và offboarding.
20. **DSAR:** Lập case có verified subject, purpose, exceptions và outcomes theo adapter.
21. **Privacy-safe audit:** Chọn metadata cần chứng minh mà không giữ full raw data.
22. **CI/CD:** Chặn feature có dữ liệu mới nhưng chưa có retention mapping.
23. **Monitoring:** Chọn tối thiểu mười metrics phản ánh over-retention và coverage.
24. **Testing:** Viết ít nhất 25 test về policy conflict, replay, stale index, retries, backup, vendor, AI, timezone và tenant.
25. **Incident drill:** Xử lý tình huống một deleted learner được khôi phục từ backup rồi gửi nhầm email.
26. **Risk register:** Nêu ít nhất mười rủi ro và tác động cụ thể lên cá nhân.
27. **PIA/DPIA:** Xác định các trigger đánh giá và phương án data minimization.
28. **Change migration:** Thiết kế cách chuyển từ retention v3 sang v4 mà không xóa nhầm hoặc giữ quá hạn.
29. **Go/no-go:** Xác định các điều kiện phải hoãn release hoặc hạn chế luồng xử lý.
30. **Evidence package:** Mô tả bằng chứng kỹ thuật và pháp lý, phạm vi kiểm và điều chưa thể xác minh.

### Sản phẩm bàn giao đề xuất

- Một **retention policy registry** minh họa với ít nhất tám data classes.
- Một **copy/lineage graph**.
- Một **ma trận policy–system–adapter–outcome**.
- Một **legal hold decision workflow**.
- Một **retention event/command schema**.
- Một **test plan** có cả positive, negative, failure và restore scenarios.
- Một **DSAR reconciliation report** mô phỏng.
- Một **dashboard KPI** không chứa raw dữ liệu cá nhân.
- Một **risk register và remediation roadmap**.
- Một **kết luận Go/No-go** có phạm vi, bằng chứng và người có thẩm quyền.

### Tiêu chí đạt

Bài làm phải chứng minh **một quyết định lưu giữ/xóa/hạn chế có thể được diễn giải và thực thi nhất quán** ở từng bản sao có liên quan, với **policy version, trigger, điều kiện, exception, owner, kỹ thuật xử lý và evidence**. Không được hứa “xóa trên primary là hoàn tất”, không xóa bừa dữ liệu đang cần giữ hợp lệ, không giữ dữ liệu vô hạn vì thiếu metadata, không coi vendor ACK là verified và không làm sống lại dữ liệu từ backup/replay. Phương án phải ưu tiên **tối thiểu hóa từ nguồn và phòng ngừa bản sao thừa**, chứ không chỉ tạo thêm cron jobs.

## 59. Ghi nhớ

**Đồng bộ chính sách lưu trữ giữa hệ thống** là bài toán vừa **quản trị nghiệp vụ/pháp lý**, vừa **kiến trúc dữ liệu phân tán**, vừa **quản lý vòng đời và quyền của chủ thể**. Chính sách không kết thúc ở một bảng retention schedule: nó phải được gắn tới **những bản thể dữ liệu thật** trong primary, replica, search, object storage, cache, queue, warehouse, logs, backup, AI, export và nhà cung cấp.

Cách tiếp cận vững chắc là bắt đầu từ **data class và purpose**, quyết định **trigger, thời hạn/tiêu chí, hành động disposal, quyền, legal hold và ngoại lệ** có thẩm quyền, rồi phát hành **canonical policy có version**. Mỗi hệ thống cần **retention contract/adapter**, event-driven hoặc batch execution, idempotency, verification và reconciliation, kể cả khi xử lý copy ở vendor hoặc chỉ có vòng đời backup thay vì xóa từng record tức thời.

**Đừng nhầm dữ liệu “không nhìn thấy ở UI” với đã xóa; đừng nhầm “đã gửi lệnh” với hoàn tất; đừng coi rollback/restore như giấy phép hồi sinh dữ liệu; và đừng giữ toàn bộ hồ sơ vì một nghĩa vụ chỉ liên quan một phần.** Khi phát hiện sai lệch, phải đánh giá tác động tới cá nhân, giảm tiếp tục xử lý ngoài scope, khắc phục cả bản sao và đường tái tạo, kiểm thử và lưu bằng chứng tối thiểu.

Mục tiêu cuối cùng là **mỗi loại dữ liệu chỉ tồn tại và được sử dụng trong thời gian, mục đích và phạm vi có thể chứng minh là phù hợp; những hệ thống và bên nhận khác nhau cùng tôn trọng quyết định đó, kể cả khi quyền, luật, dữ liệu hoặc hạ tầng thay đổi**.


