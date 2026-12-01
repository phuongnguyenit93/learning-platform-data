# Deletion rule: thiết kế quy tắc xóa dữ liệu liên kết với chính sách retention

## 1. Deletion rule là gì?

Trong chương **Retention liên kết**, **deletion rule** là quy tắc xác định **khi nào một dữ liệu đủ điều kiện để xử lý xóa, xóa đối tượng nào, bằng phương thức nào, có ngoại lệ hợp lệ nào, ai chịu trách nhiệm và làm sao chứng minh việc thực thi**. Rule biến lịch lưu giữ được phê duyệt thành hành vi kỹ thuật có thể kiểm tra, thay vì chỉ là lời hứa “dữ liệu sẽ được xóa khi không còn cần”.

Giả sử cửa hàng trực tuyến có địa chỉ giao nhận của một đơn hàng. Địa chỉ cần cho việc giao tại nhà và có thể còn được sử dụng trong một giai đoạn hỗ trợ hoặc nghĩa vụ liên quan đã được xác định. Khi các mục đích cần giữ không còn và không có ngoại lệ hợp lệ, một deletion rule có thể đánh dấu bản ghi thuộc phạm vi, ngừng phục vụ ở API, xóa dữ liệu từ kho nghiệp vụ cùng những bản sao thuộc quyền kiểm soát, thông báo các hệ thống dẫn xuất và lưu **bằng chứng tối thiểu về kết quả**.

Một deletion rule không đơn giản là:

- Một câu lệnh SQL DELETE chạy định kỳ không kiểm tra quyền hay mục đích.
- Một TTL ở Redis hoặc cấu hình lifecycle ở object storage.
- Một nút “Ẩn khỏi giao diện” hay cờ soft_deleted.
- Một thao tác masking hoặc pseudonymization rồi coi dữ liệu đã biến mất.
- Một lệnh xóa bản ghi chính và mặc định dữ liệu đã biến mất khỏi backup, log, cache, export, công cụ hỗ trợ và thiết bị bên nhận.

Trong module **SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION**, quy tắc xóa phải gắn với **kiểm kê, phân loại, mục đích xử lý, giới hạn thu thập/lưu/chia sẻ, masking, retention, dữ liệu thử nghiệm, log, bản sao và toàn bộ vòng đời**. Giảm dữ liệu ngay từ lúc thu thập và sử dụng giúp giảm số nơi phải xóa về sau.

> **Thông điệp chính:** Deletion rule phải xóa **đúng dữ liệu, đúng thời điểm, đúng phạm vi** sau khi xem xét mọi căn cứ/ngoại lệ giữ dữ liệu còn hiệu lực; đồng thời **không xóa nhầm dữ liệu đang cần hợp lệ** và không khẳng định đã xóa toàn bộ khi chưa có bằng chứng trên các hệ thống liên quan.

### Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **retention policy, retention schedule, deletion eligibility, deletion rule, deletion job, erasure request và disposal evidence**.
2. Thiết kế rule có **điểm bắt đầu tính thời hạn, trigger, điều kiện, scope, phương thức xóa, ngoại lệ và kết quả kiểm chứng**.
3. Liên kết rule với **purpose-to-field mapping, nhãn phân loại, data inventory và data map**.
4. Xử lý nhiều mục đích giữ dữ liệu, legal hold, dữ liệu lịch sử, nghĩa vụ lưu và thay đổi quyền một cách có kiểm soát.
5. Thực thi xóa tại database, cache, search index, file, event, log, export, backup, staging và các bên nhận trong phạm vi thực tế.
6. Thiết kế job **idempotent, an toàn khi chạy lại, có retry và reconciliation** trên hệ phân tán.
7. Viết policy-as-data, SQL/pseudocode và bài kiểm thử đủ để chứng minh **không xóa quá sớm, không giữ quá lâu và không phục hồi dữ liệu trái chính sách**.

## 2. Các khái niệm liên quan nhưng không đồng nghĩa

| Khái niệm | Trả lời câu hỏi gì? | Ví dụ |
| --- | --- | --- |
| **Processing purpose** | Dữ liệu được xử lý vì mục đích cụ thể nào? | Hoàn tất đơn vật lý và xử lý yêu cầu giao hàng. |
| **Retention policy** | Tổ chức đặt nguyên tắc lưu giữ và xử lý hết hạn như thế nào? | Chỉ lưu khi còn mục đích/điều kiện hợp lệ, có owner và kiểm soát ngoại lệ. |
| **Retention schedule** | Từng nhóm dữ liệu, mục đích, mốc bắt đầu, thời hạn và điều kiện kết thúc ra sao? | Thời hạn được phê duyệt tính từ một mốc nghiệp vụ xác định. |
| **Deletion rule** | Khi nào và với đối tượng nào phải kích hoạt hành động xóa? | Khi một hồ sơ kết thúc mọi nhu cầu giữ hợp lệ và không còn hold. |
| **Deletion eligibility** | Bản ghi cụ thể đã đủ điều kiện xóa **ở thời điểm đánh giá** chưa? | Hồ sơ đã hết hạn, không còn mục đích khác hay hold. |
| **Deletion job** | Thành phần nào thực thi, theo lô, retry, theo dõi lỗi ra sao? | Worker quét các bản ghi đủ điều kiện rồi xử lý theo policy version. |
| **Erasure request** | Yêu cầu xử lý/xóa từ chủ thể có thẩm quyền được tiếp nhận và thẩm định thế nào? | Người dùng đề nghị xóa hồ sơ; không tự bypass nghĩa vụ giữ dữ liệu khác. |
| **Legal hold / approved hold** | Có lý do hợp lệ khiến một phạm vi dữ liệu chưa được xóa không? | Giữ một số dữ liệu liên quan đến tranh chấp đã được người có thẩm quyền quyết định. |
| **Tombstone/deletion marker** | Cách hệ thống biểu diễn việc dữ liệu không còn được dùng/phải ngăn tái tạo? | Mã tham chiếu và version xóa tối thiểu cho consumer đồng bộ. |
| **Deletion evidence** | Có bằng chứng gì về quyết định và các thao tác đã thực hiện? | Mã rule, thời điểm, hệ thống đích, kết quả và ngoại lệ chưa hoàn tất. |

**Retention schedule là quy tắc chính sách; deletion job là cơ chế thực thi.** Một job chạy đúng giờ vẫn có thể sai nếu lấy nhầm trường mốc thời gian, bỏ qua legal hold hoặc quên một bản sao. Ngược lại, lịch retention có nội dung đúng nhưng không gắn với quy trình kiểm tra sẽ không tạo ra xóa tự động đáng tin cậy.

**Một yêu cầu xóa không nhất thiết là lệnh xóa vô điều kiện.** Hệ thống phải xác minh đối tượng, quyền yêu cầu, mục đích/điều kiện đang còn hiệu lực và các nghĩa vụ áp dụng; các quy tắc cụ thể phụ thuộc bối cảnh pháp lý và nghiệp vụ. Không lấy nội dung bài làm kết luận pháp lý cho một quốc gia hoặc một nhóm dữ liệu cụ thể.

## 3. Cấu trúc một deletion rule có thể vận hành

Một rule tốt nên được đọc như một hợp đồng có thể thử nghiệm:

| Thuộc tính | Ý nghĩa | Giá trị minh họa |
| --- | --- | --- |
| **rule_id, version** | Định danh và phiên bản để tái hiện quyết định. | DEL-DELIVERY-TEMP-001:v2 |
| **owner** | Người chịu trách nhiệm mục đích và kết quả. | delivery_operations |
| **purpose_ref** | Mục đích sử dụng mà dữ liệu gắn với. | order.physical_delivery |
| **asset/field scope** | Tài sản, trường, bản sao nào thuộc rule. | temporary_delivery_export, delivery_address |
| **subject/tenant scope** | Phạm vi chủ thể, tenant, record, đối tác. | Chỉ bản xuất do hệ thống quản lý cho đơn tương ứng. |
| **retention_ref** | Tham chiếu lịch đã phê duyệt. | approved-delivery-export-schedule |
| **start event/time basis** | Mốc nào làm đồng hồ retention bắt đầu. | export_delivery_confirmed_at |
| **duration/deadline source** | Thời hạn lấy từ đâu; mốc cuối tính như thế nào. | Tra lịch theo loại dữ liệu và quy tắc áp dụng. |
| **eligibility** | Các điều kiện đồng thời phải đạt. | Hết thời hạn, không có active hold hoặc purpose khác. |
| **prohibition/exception** | Điều kiện phải dừng/hạn chế xóa. | approved legal hold theo đúng phạm vi. |
| **action** | Xóa trường, bản ghi, object hoặc dẫn xuất theo cách nào. | Delete managed export; invalidate cache; notify consumer. |
| **dependencies** | Trình tự và ràng buộc với hệ thống khác. | Kiểm tra không còn workflow đang dùng bản xuất. |
| **evidence** | Metadata tối thiểu để biết diễn tiến và kết quả. | rule_ref, asset_ref, attempt, status, system_ref. |
| **retry/failure** | Cách khắc phục lỗi từng bước. | Retry có giới hạn, dead-letter được bảo vệ, escalation. |
| **review triggers** | Khi nào phải thẩm định lại rule. | Mục đích, loại bản sao, schema hoặc retention đổi. |

**Hạn lưu phải lấy từ lịch được phê duyệt**, không nên tự đưa một số ngày vào mỗi service rồi để chúng mâu thuẫn. Một thời hạn minh họa trong code hoặc bài tập chỉ có ý nghĩa làm rõ phép tính, không phải mốc bắt buộc theo pháp luật.

### Phát biểu bằng ngôn ngữ nghiệp vụ

**Chưa đủ:** “Xóa dữ liệu cũ hơn 90 ngày”.

**Tốt hơn:** “Với **bản xuất tạm được quản lý bởi hệ thống** phục vụ đối tác vận chuyển, nếu thời hạn tính từ mốc xác nhận tạo bản xuất đã hết theo lịch được duyệt, không còn mục đích sử dụng hợp lệ, không có hold áp đúng object và quyền thực thi đã được xác minh, worker phải ngừng cung cấp liên kết và yêu cầu xóa object/bản cache liên quan. Worker ghi kết quả từng hệ thống, retry lỗi và chỉ đánh dấu hoàn tất sau khi đủ xác nhận trong phạm vi kiểm soát; bản sao phía đối tác được xử lý theo nghĩa vụ và chứng cứ riêng.”

Phát biểu sau xác định **asset, mục đích, mốc thời gian, điều kiện, hành động, bằng chứng và giới hạn**. Con số 90 ngày nếu sử dụng trong một ví dụ phải được thay bằng thời hạn thực sự đã được thẩm định.

## 4. Deletion eligibility: điều kiện cần trước khi xóa

Trong trường hợp có nhiều nhu cầu sử dụng, điều kiện “retention_deadline đã qua” thường **chưa đủ**. Hãy kiểm tra:

1. **Đúng tài sản và scope:** record, trường, tenant, bản sao nào; tránh chọn cả khách hàng khi chỉ định xóa bản export tạm.
2. **Mốc retention đã đủ:** dựa trên thời điểm nghiệp vụ chính xác, lịch có hiệu lực và cách tính ngày/giờ rõ ràng.
3. **Mục đích còn hiệu lực:** còn purpose khác được phép cần cùng dữ liệu đó không?
4. **Nghĩa vụ/hold:** có yêu cầu giữ dữ liệu cụ thể đã được phê duyệt không?
5. **Trạng thái giao dịch:** xóa có phá vỡ xử lý đang diễn ra hoặc làm mất toàn vẹn dữ liệu không?
6. **Quyền thực thi:** deletion worker có được phép tác động lên đúng tenant/object không?
7. **Bản sao và phụ thuộc:** có kế hoạch/cache/event/export để không tái tạo dữ liệu đã xóa không?
8. **Version hiện hành:** nội dung/trạng thái có thay đổi giữa lúc đưa vào hàng đợi và khi xóa không?

### Công thức logic minh họa

~~~text
eligible_for_deletion(record, rule, now) =
    record_matches_rule_scope
    AND retention_period_has_ended_as_defined_by_approved_schedule
    AND no_other_valid_retention_purpose_for_target_data
    AND no_applicable_active_hold_for_target_scope
    AND workflow_allows_selected_deletion_action
    AND authority_and_version_checks_pass
~~~

Nếu một điều kiện **không thể xác minh**, thường cần trạng thái **HOLD_FOR_REVIEW/UNKNOWN** trong luồng có ảnh hưởng lớn, không mặc định PASS rồi xóa. Quy tắc “không xóa nhầm” và “không giữ quá hạn” phải được cân bằng bằng **quy trình xử lý exception có hạn**, không biến mọi lỗi kiểm tra thành lý do giữ vô thời hạn.

## 5. Mốc bắt đầu tính retention và thời gian hết hạn

Nhiều sai sót xảy ra vì dùng **created_at** cho mọi loại dữ liệu. Với những hồ sơ khác nhau, mốc bắt đầu có thể là:

- **Khi thu thập:** cấu hình, bản tạm hoặc log được tạo theo mục đích ngắn hạn.
- **Khi giao dịch hoàn tất:** một số dữ liệu gắn với trạng thái kết thúc giao dịch.
- **Khi chấm dứt quan hệ:** dữ liệu chỉ đủ điều kiện xét xóa sau mốc chấm dứt quan hệ đã xác định.
- **Khi yêu cầu được xử lý:** một hồ sơ yêu cầu có thời hạn tính từ lúc kết thúc tác vụ.
- **Khi bản xuất được tạo hoặc được phát hành:** export có lịch riêng, khác dữ liệu nguồn.
- **Theo kỳ đóng sổ hoặc sự kiện đã phê duyệt:** với nhóm dữ liệu có quy tắc nghiệp vụ/điều kiện lưu đặc biệt.

Không có một mốc đúng cho tất cả. Owner cần ghi **tên sự kiện, nguồn sự kiện đáng tin, timezone, cách xác nhận mốc, điều kiện thay đổi/correction và lịch hiệu lực**.

### Bốn thời điểm cần phân biệt

| Thời điểm | Ý nghĩa |
| --- | --- |
| **business_event_at** | Sự kiện nghiệp vụ thực sự diễn ra, được xác minh theo nguồn. |
| **record_created_at** | Bản ghi được tạo trong hệ thống. |
| **retention_eligible_at** | Sớm nhất khi bản ghi đạt điều kiện hết thời gian theo lịch, chưa tính các hold khác. |
| **deletion_due_at / deadline** | Mốc mà policy yêu cầu hoàn tất hành động theo cơ chế áp dụng; có thể khác mốc đủ điều kiện ban đầu. |
| **deleted_at / outcome_at** | Thời điểm một thao tác thực thi được xác nhận; cần biết nó thuộc hệ thống nào. |

**Đủ điều kiện xóa và đã xóa là hai trạng thái khác nhau.** Một job có thể chọn dữ liệu đúng nhưng thất bại khi xóa một bản sao; không được ghi “completed” chỉ vì đã tính được retention_eligible_at.

### Tính toán thời hạn không được nhập nhằng

Ví dụ **giả định** một quy tắc thời gian là “30 ngày sau sự kiện đóng bản tạm”. Nếu chọn **30 × 24 giờ** và mốc sự kiện là UTC, có thể tính theo một duration. Nhưng nếu schedule yêu cầu **30 ngày lịch ở một timezone nghiệp vụ**, phép tính có thể khác quanh thay đổi giờ mùa hè. Với thời hạn tính theo **tháng/năm lịch**, cũng cần xác định cách xử lý ngày cuối tháng và năm nhuận.

**Không cộng một số giây cố định cho mọi lịch.** Nên dùng kiểu thời gian có timezone/mốc rõ, lưu schedule version và kiểm thử biên. Không dùng thời gian client tự gửi làm mốc tin cậy cho hành động xóa có hậu quả lớn.

## 6. Nhiều mục đích cùng sử dụng một trường: không xóa quá sớm, không giữ vô hạn

Một trường **contact_email** có thể cùng lúc phục vụ thông báo giao dịch, hỗ trợ còn hoạt động và một chương trình tiếp thị riêng nếu điều kiện xử lý phù hợp. Việc ngừng một mục đích **không tự chứng minh phải xóa ngay mọi bản copy** nếu có nhu cầu/điều kiện giữ hợp lệ khác. Nhưng một nhu cầu giữ cho giao dịch **cũng không tự cho phép tiếp tục dùng địa chỉ cho tiếp thị**.

### Mô hình purpose-specific retention

| Tài sản/trường | Mục đích | Điều kiện kết thúc | Hành động cần xem |
| --- | --- | --- | --- |
| Email nhận thông báo đơn. | Thông tin giao dịch. | Theo lịch và nghĩa vụ đã duyệt của hồ sơ đơn. | Ngừng xử lý/giới hạn sau giai đoạn tương ứng; xóa khi hết mọi căn cứ liên quan. |
| Email dành cho tiếp thị tùy chọn. | Gửi nội dung tiếp thị phù hợp điều kiện. | Khi mục đích/điều kiện không còn hiệu lực hoặc theo lịch áp dụng. | Ngừng sử dụng mục đích tiếp thị, xử lý bản sao riêng. |
| Địa điểm giao tại nhà. | Thực hiện đơn vật lý. | Theo kết thúc giao và các điều kiện giữ liên quan. | Xóa/giảm trường theo vòng đời; giữ phần cần nếu có lý do hợp lệ. |
| Mã tỉnh đã tổng hợp. | Báo cáo theo khu vực. | Theo retention của dataset dẫn xuất và rủi ro suy luận. | Đánh giá dữ liệu tổng hợp có còn liên kết tới cá nhân không. |
| Bản xuất tạm cho đối tác. | Cung cấp dữ liệu một lần cho tác vụ cụ thể. | Hết thời gian truy cập hoặc hết tác vụ theo lịch. | Thu hồi link, xóa bản managed, theo dõi downstream. |

### Vì sao “giữ đến hạn xa nhất” không phải lúc nào cũng đủ?

Giả sử trường email nằm trong bảng chung và có **hai mục đích**. Giữ một copy cho nghĩa vụ giao dịch đến một hạn xa hơn **có thể hợp lệ**, nhưng nếu dùng chính copy đó để tiếp tục quảng cáo sau khi điều kiện tiếp thị kết thúc thì **purpose limitation đã bị phá vỡ**. Cần giới hạn quyền/truy vấn theo purpose, hoặc tách dữ liệu thành các bản/quan hệ phục vụ mục đích khác nhau khi hữu ích.

**Không tự chia nhỏ rồi xóa một cột đang cần cho toàn vẹn giao dịch**. Hãy dùng purpose-to-field mapping, data map và owner để quyết định chỗ nào giữ, giảm độ chi tiết hoặc xóa. Với tập dữ liệu đã tổng hợp, phải đánh giá **khả năng liên kết và nhóm nhỏ**, không tự hạ nhãn chỉ vì không còn tên.

### Biểu diễn các mục đích còn hiệu lực

~~~text
asset: customer_contact_ref_042
purpose_links:
  - purpose: transactional_order_notification
    state: ACTIVE_UNTIL_APPROVED_CONDITION
    retention_ref: order_schedule
  - purpose: optional_marketing
    state: ENDED
    retention_ref: marketing_schedule
deletion_decision:
  marketing_use: STOP_NOW_WHEN_REQUIRED_BY_APPLICABLE_CONDITION
  transactional_copy: EVALUATE_ITS_OWN_ELIGIBILITY
~~~

Đây là mẫu logic. Tránh lưu lại địa chỉ email thực vào rule registry chỉ để mô tả mối quan hệ.

## 7. Classification và deletion rule: hai mục tiêu hỗ trợ nhau

**Nhãn phân loại** trả lời dữ liệu cần được bảo vệ theo mức tác động nào. **Deletion rule** trả lời dữ liệu có thể hoặc phải được xử lý hết hạn như thế nào. Hai thứ liên quan nhưng **không thể suy trực tiếp từ nhau**.

| Ví dụ | Classification | Deletion implication |
| --- | --- | --- |
| Public product catalog đã công bố. | Có thể thuộc phạm vi công khai theo phiên bản. | Vẫn phải có retention/update/unpublish phù hợp; Public không nghĩa giữ mãi. |
| Địa chỉ giao hàng. | Có thể Confidential theo policy. | Giới hạn đúng mốc/purpose và bản sao; nhãn cao không tự xác định số ngày. |
| Token kỹ thuật đã hết hiệu lực. | Có thể Restricted/high impact. | Cần cơ chế thu hồi, xử lý tại kho credential và các bản sao theo chính sách; không giữ chỉ vì nhãn cao. |
| Log/audit liên kết với người dùng. | Có thể nhạy cảm dù ít field. | Lịch riêng và metadata tối thiểu, không nhân bản hồ sơ nguồn vào log. |
| Báo cáo tổng hợp theo tỉnh/tháng. | Phụ thuộc nhóm nhỏ/linkability/recipient. | Dataset dẫn xuất có mục đích và lịch riêng; không tự gắn với retention của từng địa chỉ nguồn. |

**Nhóm dữ liệu Restricted không có thời hạn lưu dài hơn hoặc ngắn hơn một cách tự động.** Hạn giữ phải đến từ purpose, nghĩa vụ và lịch được phê duyệt; nhãn ảnh hưởng **biện pháp bảo vệ trong thời gian còn tồn tại và khi xử lý xóa**.

### Aggregate impact khi tích lũy bản sao

Một export tạm có ít trường nhưng hàng triệu dòng có thể có tác động lớn. Một log chỉ chứa record_ref và timestamp có thể vẫn cho phép liên kết với hành vi. Cần xét **quy mô, khả năng ghép nguồn và bên có thể đọc** khi chọn ưu tiên xóa và bằng chứng lưu lại.

## 8. Legal hold, tranh chấp và ngoại lệ giữ dữ liệu

Một **hold** là trạng thái giới hạn việc xóa đối với dữ liệu thuộc phạm vi cụ thể vì một lý do được người có thẩm quyền đánh giá. Nó không phải lệnh “giữ mọi dữ liệu của công ty vô thời hạn”.

### Một hold có thể bao gồm

- **hold_id**, người tạo, người phê duyệt và lý do theo mã/nguồn chính sách.
- **asset/subject/tenant/case scope**: những bản ghi/trường/bản sao nào thật sự liên quan.
- **thời điểm hiệu lực**, điều kiện rà soát và trạng thái còn hiệu lực.
- **quyền truy cập** cho dữ liệu đang giữ và biện pháp hạn chế dùng cho mục đích khác.
- **ngoại lệ không được phép vượt** theo chính sách/điều kiện áp dụng.
- **quy trình kết thúc hold** để đánh giá lại eligibility, không tự kéo dài vô tận.

### Những phản ví dụ

**Sai:** “Có một tranh chấp với một đơn nên giữ toàn bộ customer database, log và backup mãi mãi”.

**Đúng hướng:** “Hold chỉ áp cho các bản ghi, tài liệu và khoảng thời gian liên quan tới case đã được thẩm định; các dữ liệu khác vẫn tuân lịch xóa bình thường. Khi hold được gỡ, đánh giá lại rule theo lịch hiện hành và các lý do giữ khác”.

### Thứ tự đánh giá khi có xung đột

~~~text
1. Xác minh object/tenant/subject và policy version hiện hành.
2. Xác định mọi mục đích và nghĩa vụ giữ có hiệu lực trên phạm vi đó.
3. Kiểm tra các hold được phê duyệt, thời hạn và phạm vi chính xác.
4. Xác định hành động được phép: delete, restrict use, hold for review.
5. Nếu phải chờ, ghi reason code và ngày rà soát tiếp theo.
6. Không biến hold của một mục đích thành quyền sử dụng cho mục đích khác.
~~~

**Không đặt một precedence pháp lý áp cho mọi quốc gia hay mọi ngành.** Căn cứ, nghĩa vụ, yêu cầu xóa và ngoại lệ phải được đội chịu trách nhiệm pháp lý/quyền riêng tư thẩm định. Worker kỹ thuật cần triển khai decision contract **đã được phê duyệt**, không tự suy ra từ tên rule.

## 9. Deletion không chỉ có một dạng kỹ thuật

| Phương thức | Mô tả | Điều cần phân biệt |
| --- | --- | --- |
| **Hard delete** | Xóa đối tượng/hàng/trường khỏi kho đang hoạt động theo thao tác của hệ quản trị. | Lệnh thành công không chứng minh dữ liệu đã bị loại khỏi WAL, replica, snapshot, backup hoặc ổ đĩa vật lý. |
| **Field-level delete** | Xóa hoặc vô hiệu hóa riêng trường không còn purpose trong một record còn hợp lệ. | Cần bảo toàn schema, quan hệ, quyền và bất biến nghiệp vụ. |
| **Soft delete** | Đánh dấu record không còn khả dụng theo một trạng thái. | Raw data vẫn tồn tại, có thể bị admin/query/search đọc; không tự là erasure. |
| **Logical access revocation** | Thu hồi quyền xem/tải/dùng dữ liệu. | Bản copy bên nhận đã tải có thể còn tồn tại. |
| **Anonymization** | Biến đổi để dữ liệu không còn nhận diện cá nhân theo tiêu chuẩn/đánh giá áp dụng. | Đây là yêu cầu rất cao; pseudonymization, masking hoặc băm ID không tự đạt ẩn danh. |
| **Pseudonymization/tokenization** | Thay định danh bằng mã có khả năng liên kết/khôi phục trong bối cảnh. | Dữ liệu vẫn có thể liên kết và cần protection/retention. |
| **Cryptographic erasure** | Làm dữ liệu mã hóa không còn giải mã được bằng cách xử lý khóa thích hợp trong kiến trúc được thẩm định. | Không hiệu quả nếu khóa còn bản sao, dữ liệu còn plaintext, dùng chung khóa với dữ liệu cần giữ hoặc có kênh giải mã khác. |
| **Object lifecycle deletion** | Đặt quy tắc hết hạn/xóa object ở kho tệp. | Object version, delete marker, replica, multipart upload và backup có vòng đời riêng. |
| **Cache invalidation/expiry** | Ngừng phục vụ một entry cache hoặc hết TTL. | TTL/eviction không chứng minh dữ liệu đã mất khỏi persistence hay backup. |

**Mỗi hành động cần định nghĩa kết quả mong đợi theo kho cụ thể.** Ví dụ, xóa file ở object store có versioning có thể chỉ tạo delete marker nếu không xử lý các phiên bản cũ. Xóa trong một bảng có foreign key cascade có thể tác động nhiều object; phải xem rủi ro xóa quá phạm vi.

### Không đồng nhất “delete” với “không còn hiển thị”

~~~text
User interface: không thấy hồ sơ
Database: vẫn còn row với deleted=true
Cache: còn payload cũ
Search index: còn snippet
Backup: chứa snapshot cũ
External export: đã được tải xuống
~~~

Chỉ UI biến mất **không chứng minh hoàn tất deletion rule**. Tuy nhiên, có hệ thống hợp lệ dùng **soft delete như bước đầu** để chặn truy cập ngay, sau đó hard delete theo lộ trình được kiểm soát; phải theo dõi cả hai mốc.

## 10. Quy trình trạng thái của một deletion job

Thay vì coi xóa là một lần bấm nút, nên coi đây là **quy trình có trạng thái và có thể chạy lại**.

~~~mermaid
stateDiagram-v2
    [*] --> ACTIVE
    ACTIVE --> CANDIDATE: deadline_reached
    CANDIDATE --> NOT_ELIGIBLE: other_purpose_or_hold
    NOT_ELIGIBLE --> CANDIDATE: review_at_next_checkpoint
    CANDIDATE --> APPROVED: policy_and_version_checks_pass
    CANDIDATE --> NEEDS_REVIEW: incomplete_evidence
    NEEDS_REVIEW --> CANDIDATE: authorized_review_completed
    APPROVED --> RESTRICTED: stop_new_use_when_required
    RESTRICTED --> EXECUTING: enqueue_scoped_delete
    EXECUTING --> PARTIAL: downstream_step_failed
    PARTIAL --> EXECUTING: retry_idempotently
    EXECUTING --> VERIFYING: required_steps_report_success
    VERIFYING --> PARTIAL: reconciliation_finds_remaining_copy
    VERIFYING --> COMPLETED: verified_for_defined_scope
    COMPLETED --> [*]
~~~

Đây là **mô hình minh họa**, không bắt buộc mọi dữ liệu phải qua mọi trạng thái. Một lệnh xóa ở kho đơn giản có thể kết thúc nhanh; hệ phân tán hoặc có bản sao có thể cần nhiều bước và chờ xác nhận.

### Vì sao cần PARTIAL?

Database nguồn có thể xóa thành công nhưng search index hoặc object store lỗi. Nếu đánh dấu hoàn tất ngay sau SQL, hệ thống báo sai. Nếu gọi lại toàn bộ quy trình và không thiết kế idempotency, job có thể gây lỗi do record nguồn đã mất hoặc phát hành message không còn đúng. Trạng thái **PARTIAL + checkpoint** cho phép tiếp tục đúng phần chưa hoàn thành.

### Cần phân biệt kết quả

- **ELIGIBLE:** đủ điều kiện để xử lý tại thời điểm đánh giá, chưa xóa.
- **EXECUTING:** có tác vụ đang chạy.
- **PARTIAL:** ít nhất một bước đã xong nhưng chưa đủ scope.
- **COMPLETED_FOR_MANAGED_SCOPE:** đã xác minh trên các hệ thống nằm trong phạm vi kiểm soát định nghĩa.
- **EXTERNAL_FOLLOW_UP:** còn trách nhiệm của bên nhận hoặc ngoại lệ chưa xác nhận.
- **HOLD_FOR_REVIEW:** chưa được phép thực thi hoặc bằng chứng chưa đủ.

Không đưa trạng thái **COMPLETED** nếu vẫn thiếu một thao tác mà policy đã xác định là bắt buộc. Nhưng cũng không gắn vô hạn trạng thái PARTIAL vì một bản sao ngoài quyền kiểm soát **không thể xác nhận tuyệt đối**; cần định nghĩa rõ nghĩa vụ, giới hạn bằng chứng và trạng thái downstream.

## 11. Data inventory và data map cho việc xóa

Một deletion rule không có data map sẽ bỏ sót bản sao. Trước khi triển khai cần nối **asset nguồn → thành phần xử lý → dữ liệu dẫn xuất → bên nhận → điểm lưu → retention owner**.

~~~mermaid
flowchart TD
    A["Purpose registry + retention schedule"] --> R["Deletion rule và eligibility"]
    S[("DB nguồn")] --> R
    R --> W["Deletion orchestrator"]
    W --> S
    W --> C[("Cache / Redis")]
    W --> I[("Search index")]
    W --> O[("Object/file store")]
    W --> E["Events / consumers / derived stores"]
    E --> D[("Data warehouse / analytics")]
    W --> X["External recipients: revoke/contract follow-up"]
    S -. "Snapshot / restore" .-> B[("Backup")]
    O -. "Version / replica" .-> V[("Object versions / replicas")]
    W --> K[("Minimal audit / checkpoint")]
    B --> T["Restore reconciliation"]
    T --> R
    V --> T
    E --> T
~~~

### Các điểm phải nhận diện

| Vị trí | Có thể chứa gì? | Câu hỏi xóa |
| --- | --- | --- |
| **Database nguồn** | Record, trường, history, audit row. | Hard/field delete nào; foreign keys/cascade ra sao? |
| **Redis/in-memory cache** | Full DTO, response, query result, token. | Key nào liên quan, TTL/invalidation, persistence? |
| **Search engine** | Index, snippet, facet, tokenized fields. | Xóa document hay update field; reindex có tạo lại không? |
| **Object storage** | Export, attachment, ảnh, tài liệu, version. | Xóa current version hay tất cả versions thuộc scope? |
| **Message broker** | Event body, retry, DLQ, replay log. | Có thể xóa hoặc cần policy hạn chế dùng và retention broker? |
| **Data warehouse** | Bảng raw/derived, materialized view, data mart. | Dòng nào thuộc subject/asset; dữ liệu tổng hợp có còn cá nhân không? |
| **Logs/traces** | Request body, key, token, error payload. | Có thể tránh ghi từ đầu; retention/xóa theo kho log thế nào? |
| **Backup/replica** | Snapshot ở các mốc thời gian. | Lịch, mã hóa, quyền và việc xử lý sau restore? |
| **Staging/test** | Bản sao hoặc fixture của dữ liệu nguồn. | Có dữ liệu thật không, ai phê duyệt, xóa ở đâu? |
| **External recipient** | File tải về, database đối tác, backup bên nhận. | Ai chịu trách nhiệm, điều kiện dùng/xóa, bằng chứng và giới hạn? |
| **Browser/CDN/offline** | HTTP cache, service worker, IndexedDB, bản tải về. | Hệ thống kiểm soát tới đâu; có thể revoke hay purge lớp nào? |

**Không phải mọi thứ đều thuộc phạm vi một job.** Một worker có thể xóa được Redis và DB nguồn, nhưng không có quyền xóa trên thiết bị của khách hoặc backup của đối tác. Cần ghi rõ **đơn vị chịu trách nhiệm, cơ chế hợp đồng/đồng bộ và mức chứng cứ thực tế**.

## 12. Trình tự xóa ở hệ có quan hệ phụ thuộc

Nếu xóa parent row trước, child table hoặc event có thể trở thành dữ liệu mồ côi; nếu dùng cascade không kiểm soát, có thể xóa các bản ghi thuộc **mục đích khác đang hợp lệ**.

### Lập dependency graph

~~~text
order
  |-- delivery_address_snapshot
  |-- shipment
  |     |-- shipment_status_events
  |     |-- carrier_assignment
  |-- support_case
  |-- payment_reference
  |-- temporary_partner_export
~~~

Đây là sơ đồ **quan hệ nghiệp vụ minh họa**, không có nghĩa cứ xóa order thì xóa tất cả child. **Payment reference, support case và shipment events** có thể có mục đích/lịch khác nhau; cần kiểm tra từng asset.

### Ba chiến lược

1. **Xóa ở cấp field:** xóa delivery_address_snapshot khỏi một phần dữ liệu hết mục đích nhưng giữ order_ref và trạng thái cần cho mục đích còn hiệu lực.
2. **Xóa theo tập có chủ đích:** xóa bản export tạm, token link và cache index cùng scope khi bản export hết thời hạn.
3. **Xóa theo quan hệ:** khi toàn bộ aggregate đã hết mọi nhu cầu giữ và policy cho phép, dùng transaction/cascade có kiểm soát, xác nhận row count và ràng buộc.

**Tránh xóa theo chuỗi suy diễn mơ hồ** như “subject yêu cầu xóa địa chỉ → cascade toàn bộ tài khoản, mọi đơn, mọi chứng từ”. Rule phải định nghĩa đúng phạm vi và tác động trước khi chạy.

### Quy tắc với dữ liệu dẫn xuất

Nếu bảng báo cáo chứa chỉ số tổng hợp mà không còn khả năng liên kết cá nhân theo đánh giá đáng tin, retention của đầu ra có thể khác nguồn. Nếu dữ liệu dẫn xuất còn customer_ref hoặc tổ hợp nhận diện được, phải tiếp tục xem nó là dữ liệu liên quan và đưa vào data map. Không dùng từ **anonymized** cho một dataset chỉ thay ID bằng hash.

## 13. Policy-as-data: YAML minh họa deletion rule

Ví dụ dưới đây mô tả **quy tắc cho bản export tạm do hệ thống quản lý**. Tất cả giá trị thời hạn và chính sách là **giả định học tập**; hệ thống thật phải tham chiếu schedule và điều kiện đã được phê duyệt.

~~~yaml
rule_id: DEL-TEMP-EXPORT-001
rule_version: 2
service_name: SECURITY_DATA_PROTECTION_CLASSIFICATION_MINIMIZATION
business_owner: delivery_operations
technical_owner: data_lifecycle_platform
purpose_ref: assigned_delivery_fulfillment
asset:
  id: temporary_partner_delivery_export
  source_asset_ref: order_delivery_records
  classification_ref: approved_delivery_classification
  tenant_scope: from_trusted_asset_registry
  subject_scope: derived_from_export_manifest
retention:
  schedule_ref: approved_temporary_export_schedule
  start_event: export_ready_confirmed
  clock_source: trusted_server_event
  time_semantics: schedule_defined_timezone_and_calendar
  deadline_source: resolved_from_approved_schedule
eligibility:
  - schedule_deadline_reached
  - no_active_purpose_requiring_this_managed_export
  - no_approved_hold_covering_the_asset_version
  - managed_object_version_matches_evaluated_version
  - no_unresolved_prohibition_for_this_action
on_missing_evidence: hold_for_review_with_expiry
actions:
  - revoke_managed_download_grants
  - stop_new_transfer_jobs
  - delete_managed_export_object_versions_in_scope
  - invalidate_managed_cache_entries
  - reconcile_search_and_manifest_references
  - notify_approved_downstream_processors_when_required
  - verify_required_managed_scope_steps
distributed_behavior:
  idempotency_key_parts:
    - rule_id
    - asset_ref
    - asset_version
    - deletion_generation
  retry: bounded_with_backoff
  partial_failure: retain_checkpoint_and_escalate
  after_restore: reconcile_against_current_deletion_ledger
audit:
  store_raw_payload: false
  fields:
    - deletion_job_ref
    - rule_id
    - rule_version
    - asset_ref
    - scoped_target_system
    - step_outcome
    - reason_code
    - evaluated_at
    - completed_at
  retention_ref: approved_deletion_evidence_schedule
exceptions:
  require_authorized_approval: true
  require_asset_scope_and_reason: true
  review_before_expiry: true
  never_override_non_overridable_requirement: true
review_triggers:
  - purpose_changed
  - schedule_changed
  - content_or_classification_changed
  - new_cache_or_export_destination
  - backup_architecture_changed
  - new_partner
  - storage_schema_changed
~~~

**YAML là mẫu quản trị, không tự xóa dữ liệu.** Giá trị như **delete_managed_export_object_versions_in_scope** phải được triển khai thành adapter cụ thể, với quyền, thông số và phép kiểm chứng. **Trạng thái hold_for_review_with_expiry** cần owner và lịch xử lý tiếp; nếu không, nó dễ trở thành lý do giữ dữ liệu vô thời hạn.

### Một rule có thể áp ở nhiều nơi nhưng phải có adapter riêng

Quyết định chung “bản export này đã hết hạn” có thể dẫn tới các thao tác khác nhau: xóa object ở storage, thu hồi download grant ở collaboration service, invalidate key Redis, cập nhật search index và thông báo đối tác. **Không dùng một lệnh DELETE chung** cho các hệ có ngữ nghĩa lưu và xóa khác nhau.

## 14. SQL: chọn candidate an toàn trước khi xóa

Đừng chạy **DELETE FROM orders WHERE created_at &lt; cutoff** cho mọi hồ sơ. Cần lọc đúng **asset/tenant/mốc lịch** và tránh xóa khi active hold hoặc mục đích khác còn hợp lệ.

### 14.1. Tách candidate và decision

Giả sử bảng **managed_exports** chứa các bản xuất tạm có **retention_due_at được tính từ schedule đã duyệt**. Bảng **export_holds** chứa hold có phạm vi được xác minh. SQL giả định:

~~~sql
-- Truy vấn ứng viên: chỉ những bản xuất mà thời điểm dự kiến đã tới.
-- Không tự khẳng định đây là danh sách được phép xóa cuối cùng.
SELECT
    e.tenant_ref,
    e.export_ref,
    e.asset_version,
    e.retention_schedule_ref,
    e.retention_due_at
FROM managed_exports AS e
WHERE e.tenant_ref = :authorized_tenant
  AND e.lifecycle_state = 'ACTIVE'
  AND e.retention_due_at <= :trusted_now
ORDER BY e.retention_due_at, e.export_ref;
~~~

Kết quả này **chưa kiểm tra mọi purpose, hold, quyền, thay đổi version và dependency**. Chỉ được dùng để **xếp ứng viên**, sau đó đánh giá rule hiện hành. Các tham số tenant và thời gian phải từ nguồn tin cậy, không để caller tự đặt tenant khác hoặc giả định thời gian hệ thống không được đồng bộ.

### 14.2. Loại candidate có hold đang hiệu lực

~~~sql
-- SQL minh họa: chỉ xét đúng scope/phiên bản đã được chính sách xác minh.
SELECT
    e.tenant_ref,
    e.export_ref,
    e.asset_version
FROM managed_exports AS e
WHERE e.tenant_ref = :authorized_tenant
  AND e.lifecycle_state = 'ACTIVE'
  AND e.retention_due_at <= :trusted_now
  AND NOT EXISTS (
    SELECT 1
    FROM export_holds AS h
    WHERE h.tenant_ref = e.tenant_ref
      AND h.export_ref = e.export_ref
      AND h.asset_version = e.asset_version
      AND h.active = TRUE
      AND h.effective_at <= :trusted_now
      AND (h.expires_at IS NULL OR h.expires_at > :trusted_now)
  );
~~~

**NOT EXISTS không thay toàn bộ chính sách legal hold.** Có thể có hold áp ở cấp subject, case, dataset hoặc hệ lưu khác mà bảng export_holds không thể hiện. Cần **một nguồn quyết định hold đã được quản trị**, và cân nhắc dữ liệu thay đổi giữa truy vấn với thao tác xóa.

### 14.3. Chuyển trạng thái có kiểm tra version

~~~sql
-- Ví dụ optimistic concurrency: không chọn lại bằng id rồi xóa mù.
UPDATE managed_exports
SET lifecycle_state = 'DELETE_PENDING',
    state_version = state_version + 1
WHERE tenant_ref = :authorized_tenant
  AND export_ref = :approved_export_ref
  AND asset_version = :evaluated_asset_version
  AND state_version = :expected_state_version
  AND lifecycle_state = 'ACTIVE'
  AND retention_due_at <= :trusted_now;
~~~

Kiểm tra số hàng cập nhật. **0 hàng** có thể nghĩa là record đã đổi trạng thái, không tồn tại, thiếu phạm vi hoặc xung đột version; không kết luận “đã xóa” từ số hàng 0. Sau khi chuyển trạng thái, worker còn phải thực thi các adapter xóa, kiểm tra hold/purpose theo thiết kế giao dịch và xử lý rollback/khôi phục.

### 14.4. Không xóa dựa vào dữ liệu không đáng tin

Các giá trị **retention_due_at** có thể đã được tính sai hoặc bị nhập thủ công. Cần lưu **schedule_ref, version, start_event** và có quy trình đối soát trước khi xóa số lượng lớn. Một lỗi schedule có thể làm hàng triệu object thành ứng viên cùng lúc.

## 15. Pseudocode deletion orchestrator: đánh giá lại trước khi thực thi

Deletion orchestration cần an toàn khi chạy lại, không nhân bản raw payload vào queue, và kiểm tra current policy/hold trước khi thao tác phá hủy.

~~~text
function runDeletionCandidate(candidateRef, jobRef, trustedNow):
    asset = assetRegistry.loadCurrentMetadata(candidateRef)
    if asset is missing:
        return reconcileAlreadyDeletedOrMissing(candidateRef, jobRef)

    if not executionIdentity.canDelete(asset.tenant, asset.assetType):
        return DENY_AND_ESCALATE("unauthorized_deletion_scope")

    rule = deletionRegistry.resolveCurrentRule(asset.type, asset.purposeLinks)
    if rule is missing or rule.hasUnresolvedConflict:
        return HOLD_FOR_REVIEW("rule_unavailable_or_ambiguous")

    schedule = retentionRegistry.resolveApprovedSchedule(rule, asset)
    if schedule is missing or not schedule.hasTrustedStartEvent:
        return HOLD_FOR_REVIEW("retention_basis_unverified")

    currentPurposes = purposeRegistry.activeRetentionPurposes(asset)
    currentHolds = holdRegistry.applicableApprovedHolds(asset, trustedNow)
    decision = eligibilityEngine.evaluate(
        asset, rule, schedule, currentPurposes, currentHolds, trustedNow
    )
    if decision is not ELIGIBLE:
        return persistMinimalDecision(jobRef, decision)

    checkpoint = deletionLedger.claimIfCurrent(
        asset.ref, asset.version, rule.version, jobRef
    )
    if checkpoint is CONFLICT:
        return REEVALUATE_LATER("asset_or_policy_changed")

    revokeAccessForApprovedScope(asset, decision)
    stopNewCopiesForApprovedScope(asset, decision)

    for each target in approvedDeletionTargets(asset, decision):
        if checkpoint.isVerified(target):
            continue
        result = deletionAdapter(target).deleteIdempotently(
            asset.ref, asset.version, decision, jobRef
        )
        checkpoint.recordSafeOutcome(target, result)

    if checkpoint.allRequiredTargetsVerified():
        return COMPLETED_FOR_DEFINED_SCOPE
    return PARTIAL_WITH_RETRY_AND_OWNER
~~~

Pseudocode mô tả **mô hình trách nhiệm**, không phải code có thể gọi trực tiếp. Trên hệ phân tán cần xác định **transaction boundaries, quyền worker, bảo vệ ledger, retry, tính nhất quán của hold và event**. Không thể đạt tính nguyên tử giữa DB, object store, message broker và đối tác chỉ nhờ một vòng for.

### Vì sao cần deletion ledger?

Ledger lưu **rule/version/asset reference/target/outcome**, giúp:

- Phát hiện job đã chạy và **không lặp thao tác không cần**.
- Tìm mục tiêu chưa hoàn thành sau lỗi hoặc restart.
- Không tự tạo lại dữ liệu sau một bản restore cũ.
- Có bằng chứng cho audit mà không phải lưu lại raw data bị xóa.

Ledger cũng có rủi ro riêng tư nếu mã tham chiếu có thể liên kết với cá nhân; phải có **scope, quyền, retention, hạn chế export và không lưu plaintext nhạy cảm**. Không biến ledger thành một bản sao dài hạn của hồ sơ nguồn.

## 16. Java/Spring Boot: điều phối deletion theo policy

Trong Spring Boot, nên tách **đánh giá eligibility**, **chuyển trạng thái có điều kiện**, **đưa tác vụ vào outbox** và **adapter xóa ở từng kho**. Gộp mọi việc vào một phương thức có thể dẫn đến tình trạng DB commit thành công trong khi xóa S3/Redis thất bại, hoặc ngược lại.

### 16.1. Kiểu dữ liệu quyết định

~~~java
package com.example.lifecycle;

import java.time.Instant;

public record DeletionDecision(
    String assetRef,
    long assetVersion,
    String ruleRef,
    boolean eligible,
    String reasonCode,
    Instant evaluatedAt
) {}
~~~

Đối với nghiệp vụ thật, record này cần thêm **phạm vi tenant, purpose, hold và thông tin version phù hợp**, hoặc liên kết tới một object quyết định đáng tin; ví dụ chỉ minh họa tránh truyền raw dữ liệu cá nhân trong đối tượng quyết định.

### 16.2. Tạo yêu cầu xóa có kiểm tra và outbox trong transaction

~~~java
package com.example.lifecycle;

import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class DeletionSchedulingService {

    private final ApprovedDeletionPolicy policy;
    private final ManagedExportRepository exports;
    private final DeletionOutboxRepository outbox;

    public DeletionSchedulingService(
        ApprovedDeletionPolicy policy,
        ManagedExportRepository exports,
        DeletionOutboxRepository outbox
    ) {
        this.policy = policy;
        this.exports = exports;
        this.outbox = outbox;
    }

    @Transactional
    public void scheduleIfEligible(
        TrustedDeletionWorkerIdentity worker,
        String tenantRef,
        String exportRef
    ) {
        worker.requireAuthorizedTenant(tenantRef);

        // Kiểm tra trong phạm vi giao dịch/khóa hoặc version phù hợp.
        ManagedExportMeta current =
            exports.lockAndLoadMetadata(tenantRef, exportRef);

        DeletionDecision decision = policy.evaluateCurrent(current);
        if (!decision.eligible()) {
            exports.recordSafeDecision(current, decision.reasonCode());
            return;
        }

        // Thay trạng thái chỉ nếu object/policy chưa đổi.
        exports.markDeletePendingIfVersionMatches(
            tenantRef, exportRef, decision.assetVersion()
        );

        // Outbox cùng transaction với state change, chỉ chứa metadata.
        outbox.insertIfAbsent(
            tenantRef,
            exportRef,
            decision.assetVersion(),
            decision.ruleRef(),
            "DELETE_MANAGED_EXPORT"
        );
    }
}
~~~

**ApprovedDeletionPolicy, ManagedExportRepository, DeletionOutboxRepository, TrustedDeletionWorkerIdentity, ManagedExportMeta** là các thành phần giả định. Ví dụ **không biên dịch độc lập**, không tự triển khai một chính sách retention. Phương thức **markDeletePendingIfVersionMatches** phải **kiểm tra số hàng cập nhật**, và giao dịch phải kiểm soát việc hold hoặc purpose thay đổi giữa đánh giá và commit theo kiến trúc; nếu không, có thể xảy ra TOCTOU.

### 16.3. Tại sao dùng outbox?

Giả sử DB đặt **DELETE_PENDING** rồi worker gửi lệnh xóa object bên ngoài. Hai thao tác này không nằm tự nhiên trong một transaction ACID chung. Nếu service crash sau commit nhưng trước khi gửi lệnh, **outbox cùng transaction** giúp một worker khác có thể tiếp tục. Adapter xử lý message phải **idempotent** và có checkpoint, vì event có thể được gửi lại.

Outbox không làm các hành động ở các dịch vụ trở thành nguyên tử. Khi cần tính nhất quán mạnh hoặc tránh xóa nhầm, thiết kế có thể cần **claim có khóa, version checks, business-level freeze hoặc reconciliation**. Không dùng outbox làm lý do bỏ qua current hold/purpose check ở điểm thực sự xóa.

### 16.4. Một scheduler không nên xóa trực tiếp mọi ứng viên

~~~java
import org.springframework.scheduling.annotation.Scheduled;
import org.springframework.stereotype.Component;

@Component
public class DeletionCandidateScanExample {

    private final DeletionCandidateCoordinator coordinator;

    public DeletionCandidateScanExample(
        DeletionCandidateCoordinator coordinator
    ) {
        this.coordinator = coordinator;
    }

    @Scheduled(fixedDelayString = "${deletion.scan.delay.ms:60000}")
    public void scan() {
        // Giới hạn số candidate mỗi lần, không load full customer object.
        coordinator.enqueueNextApprovedBatch();
    }
}
~~~

**DeletionCandidateCoordinator** là thành phần giả định; **@Scheduled** chỉ thực thi nếu scheduling được bật trong ứng dụng và cấu hình hợp lệ. Chu kỳ một phút là ví dụ kỹ thuật, **không phải SLA xóa chung**. Khi có nhiều instance, cần bảo vệ tránh quét/xử lý cạnh tranh (lease, claim, idempotency, transaction và monitoring), chứ không tin một scheduler không bao giờ chạy trùng.

**Lưu ý về cấu hình:** thuộc tính **deletion.scan.delay.ms** chỉ là ví dụ; cần khai báo hoặc xác nhận giá trị mặc định trong cấu hình ứng dụng. Không sử dụng ví dụ để triển khai production mà thiếu các thành phần bảo vệ.

## 17. Xóa ở database: transaction, scope và tính toàn vẹn

**Xóa nhầm một record** có thể nghiêm trọng như **không xóa record quá hạn**. Vì thế tránh các lệnh không có WHERE chính xác hoặc dùng danh sách candidate cũ mà không revalidate.

### 17.1. Xóa một bản payload theo trạng thái đã được phê duyệt

~~~sql
-- Ví dụ SQL: managed_export_payloads chỉ chứa bản payload đã được
-- DeletionSchedulingService chấp thuận trong ledger.
DELETE FROM managed_export_payloads
WHERE tenant_ref = :authorized_tenant
  AND export_ref = :approved_export_ref
  AND asset_version = :approved_asset_version
  AND lifecycle_state = 'DELETE_APPROVED';
~~~

Điều kiện **DELETE_APPROVED** phải được tạo bởi một quy trình tin cậy, không do client gửi. Số hàng bị xóa phải được đối chiếu với kỳ vọng; **0 hàng không tự chứng minh job hoàn thành**. Cần bảo đảm payload và ledger **không bị xóa cùng lúc** nếu việc đó làm mất khả năng retry những adapter khác.

### 17.2. Xóa một trường thay vì cả record

~~~sql
-- Giả định rule đã xác định chỉ phần delivery note hết mục đích;
-- các điều kiện hold/purpose khác đã được kiểm tra và khóa thích hợp.
UPDATE order_delivery_details
SET optional_delivery_note = NULL,
    record_version = record_version + 1
WHERE tenant_ref = :authorized_tenant
  AND order_ref = :approved_order_ref
  AND record_version = :expected_record_version
  AND lifecycle_state = 'NOTE_DELETE_APPROVED';
~~~

Không có nghĩa cứ đổi sang NULL là đã xóa khỏi mọi dạng lịch sử vật lý của database, WAL/backup hoặc audit. Nếu schema yêu cầu NOT NULL hay dữ liệu dẫn xuất cần trường đó, phải thiết kế thay đổi đồng bộ với nghiệp vụ, không phá constraint để “xóa nhanh”.

### 17.3. Cascading delete

**ON DELETE CASCADE** có thể tiện cho một aggregate mà mọi child cùng vòng đời, nhưng **không tự phù hợp** với bảng audit, chứng từ hoặc child có purpose/retention riêng. Trước khi bật:

1. Vẽ quan hệ PK/FK và phạm vi tenant.
2. Xác định child nào thật sự cùng thời hạn và điều kiện giữ.
3. Kiểm tra row count và side effect trong fixture.
4. Thử với hold áp một phần và với một child có retention khác.
5. Kiểm tra hành vi outbox, event, index và downstream consumer.

### 17.4. Transaction không bao phủ hết hệ thống

DB transaction có thể đảm bảo tính nhất quán giữa **trạng thái nguồn và outbox trong cùng DB**. Nó **không tự commit/rollback** xóa object ở kho tệp, bản Redis, hệ BI hoặc dữ liệu đối tác. Cần **saga/process manager, retry idempotent và reconciliation** tùy độ phức tạp.

## 18. Distributed deletion: replay, retry và không cho dữ liệu “sống lại”

Ở hệ có event/CDC, xóa một bản ghi ở nguồn có thể tạo thông điệp **tombstone** để consumer xóa bản sao. Tuy nhiên, một event cũ có thể được phát lại sau khi consumer đã nhận lệnh xóa, khiến dữ liệu đã xóa **được tạo lại**.

### Tình huống

~~~text
T1: Profile event v8 được ghi ở broker.
T2: Profile đạt điều kiện xóa và hệ thống phát deletion marker v9.
T3: Consumer nhận deletion marker, xóa bản dẫn xuất.
T4: Một job replay dữ liệu cũ gửi lại profile event v8.
T5: Consumer không kiểm tra version, tạo lại hồ sơ v8.
~~~

**Đây là lỗi resurrection**: một deletion rule có thể được thực thi một lần nhưng dữ liệu không ở trạng thái đã xóa bền vững. Cần ngăn **write/replay cũ vượt deletion generation hoặc phiên bản đã xử lý**.

### Các biện pháp cần cân nhắc

- Dùng **asset_ref + version/deletion_generation** để xác định event cũ hơn một lệnh xóa có hiệu lực.
- Consumer kiểm tra thứ tự/version hoặc **deletion ledger/tombstone** trước khi tái tạo record.
- Khi chuyển dữ liệu sang hệ khác, truyền **deletion event chỉ chứa metadata cần thiết**, không đưa raw payload vào tombstone.
- Đặt **ACL và retention** cho broker, retry, dead-letter queue và dữ liệu replay.
- Dùng **idempotency key** để lặp lại thao tác xóa không tạo side effect ngoài dự kiến.
- Khi callback từ đối tác trễ, phải kiểm tra quyền/purpose/record state hiện hành trước khi ghi mới.
- Với hệ có eventual consistency, định nghĩa **khoảng trễ cho phép và điều kiện hoàn tất**, không hứa xóa tức thời toàn cầu.

### Tombstone cũng có hạn retention

Giữ một tombstone chứa mã có thể liên kết cá nhân vĩnh viễn là một dạng giữ dữ liệu. Nhưng xóa marker quá sớm có thể khiến **replay phục hồi hồ sơ**. Cần thiết kế độ dài marker/ledger theo **horizon replay, backup restore, nghĩa vụ và mức rủi ro**, sử dụng mã tối thiểu, quản lý khóa và expiry. Không có một TTL tombstone chung cho mọi kiến trúc.

### At-least-once deletion là bình thường

Trong hệ bất đồng bộ, cùng lệnh xóa có thể đến nhiều lần. Adapter nên trả **ALREADY_ABSENT hoặc DONE_FOR_CURRENT_VERSION** nếu dữ liệu đúng scope đã được xóa, đồng thời xác minh version/tenant phù hợp. Không đánh dấu thành công khi object đã bị thay bằng một phiên bản mới **không thuộc lệnh xóa**.

## 19. Cache, CDN, browser, search index và materialized view

Xóa ở DB chưa đủ nếu **bản cache hoặc chỉ mục vẫn phục vụ nội dung**.

### Cache trong ứng dụng/Redis

Cache key có thể chứa mã tham chiếu hoặc các field nhận diện thô. Dùng thiết kế key có scope và mapping đủ để invalidate, nhưng không tạo một reverse index chứa toàn bộ PII chỉ để dễ xóa. **TTL giúp giới hạn thời gian phục vụ**, không chứng minh payload đã biến mất khỏi dump/replica/backup.

### Search index

Chỉ mục có thể chứa **trường ẩn, snippet và token**. Khi xóa/chỉnh một field, index cần update/delete tương ứng; nếu reindex đọc từ một snapshot cũ, nó có thể tạo lại giá trị đã xóa. Kiểm tra quyền tìm kiếm và preview sau deletion, không chỉ endpoint detail.

### CDN và HTTP cache

Purge ở CDN thường chỉ áp vào những edge/path/key thuộc phạm vi nhà cung cấp; có thể có thời gian lan truyền. Một response **Cache-Control: no-store** giúp yêu cầu cache tuân thủ không lưu response nhạy cảm, nhưng **không thu hồi dữ liệu đã được tải hoặc sao chép trước đó**. Đừng nhầm **no-cache** (được lưu nhưng phải revalidate) với no-store.

### Browser/service worker/offline

Dữ liệu có thể nằm trong Cache API, IndexedDB hoặc bản tải về. Logout và xóa tài khoản có thể kích hoạt ứng dụng xóa vùng lưu do mình quản lý khi thích hợp, nhưng **không bảo đảm xóa mọi bản sao vật lý** trên thiết bị người dùng, ảnh chụp hoặc bản backup của thiết bị.

### Materialized views

Một bảng tổng hợp vẫn có thể chứa customer_ref, nhóm nhỏ hoặc kết hợp giúp nhận diện người. Trước khi quyết định “không cần xóa theo subject”, phải đánh giá **khả năng liên kết và vai trò đầu ra**. Materialized view có thể refresh từ nguồn còn chứa dữ liệu quá hạn nếu lineage không được kiểm soát.

## 20. Object storage, versioning và tài liệu đính kèm

Object storage thường có semantics khác database. Xóa **current object** ở kho có versioning có thể chỉ tạo **delete marker**, còn phiên bản cũ và các bản replicate vẫn tồn tại.

### Rule cần nhận diện

- **Bucket/container/namespace** và quyền tenant.
- **Object key không chứa PII không cần thiết**, nếu có thể.
- **Object version ID**, delete marker và quy tắc versioning.
- **Storage lifecycle rule**, multipart upload chưa hoàn thành và temporary upload.
- **Replication/multi-region**, quyền và thời điểm đồng bộ.
- **Metadata và preview**, thumbnail, OCR text hoặc searchable content.
- **Presigned URL/download grant**, session và download copy phía người nhận.
- **Backup và archive tier**, quy trình truy cập/phục hồi.

Một đối tượng “đã xóa” với API listing thông thường nhưng vẫn đọc được bằng version ID không đáp ứng định nghĩa hoàn tất nếu policy yêu cầu xóa mọi version thuộc scope.

### Quy trình minh họa

~~~text
1. Xác định object_ref + tenant + approved version set.
2. Recheck hold/purpose và quyền, ngăn cấp link mới.
3. Thu hồi grant/link do hệ thống kiểm soát.
4. Xóa đúng những object versions thuộc scope được duyệt.
5. Xử lý preview/thumbnail/OCR/index và replica theo policy.
6. Kiểm tra kết quả tại kho; ghi status từng bước.
7. Theo dõi bản copy bên nhận và backup theo nghĩa vụ riêng.
~~~

Không dùng wildcard xóa cả prefix chứa dữ liệu của tenant hoặc mục đích khác chỉ vì các object có tên tương tự nhau.

## 21. Backup và restore: giới hạn của xóa tức thời

Backup có nhiệm vụ phục hồi sau sự cố. Xóa một object trong production **không tự động xóa bản của object đó khỏi mọi snapshot**. Việc xóa từng record bên trong backup có thể không khả thi hoặc có thể phá vỡ tính toàn vẹn của bộ backup.

### Mô hình kiểm soát hợp lý

| Mục tiêu | Cơ chế cần xem |
| --- | --- |
| Hạn chế truy cập dữ liệu đã hết purpose trong backup. | Mã hóa, quyền hẹp, giám sát restore, không sử dụng backup như một nguồn báo cáo thường xuyên. |
| Giới hạn thời gian lưu backup. | Lịch riêng, số phiên bản, lifecycle, nghĩa vụ và owner được phê duyệt. |
| Tránh tái tạo dữ liệu đã xóa khi restore. | **Deletion ledger/tombstone/reconciliation** sau khôi phục trước khi mở truy cập phù hợp. |
| Xác nhận bản backup đã hết hạn được xử lý. | Bằng chứng từ lịch backup, lifecycle và quy trình kiểm tra. |
| Bảo vệ thông tin đã xóa khỏi môi trường thử nghiệm. | Không copy raw backup sang staging; dùng fixture giả hoặc quy trình được thẩm định. |

### Kịch bản restore cần kiểm thử

1. Ngày A, hồ sơ có dữ liệu giao cũ.
2. Ngày B, dữ liệu đạt điều kiện xóa và bị xóa khỏi DB nguồn.
3. Ngày C, một backup tạo trước ngày B được restore.
4. Nếu mở ứng dụng ngay, người dùng hoặc consumer có thể đọc lại dữ liệu đã xóa.

Do đó quy trình khôi phục nên **đối soát với policy và ledger xóa hiện hành trước khi phục vụ dữ liệu**. Có thể cần áp lại deletion events, làm sạch cache/index, kiểm tra quyền hoặc hạn chế mở truy cập cho tới khi khắc phục. Không tự xóa dữ liệu đang thuộc legal hold hoặc nghĩa vụ khác dựa trên ledger lỗi thời; reconciliation phải xét version và quy tắc còn hiệu lực.

### Cryptographic erasure cần điều kiện nghiêm ngặt

Xóa khóa chỉ tương đương không thể giải mã đối với dữ liệu **nếu** mọi bản cần xóa đều được mã hóa đúng, khóa áp riêng phù hợp, không còn plaintext hoặc khóa/bản sao khác có thể khôi phục. Nếu nhiều bản ghi cùng dùng khóa, xóa khóa có thể khiến dữ liệu vẫn cần giữ trở nên không thể đọc. **Không coi “key deleted” là bằng chứng tuyệt đối** mà chưa đánh giá key hierarchy, HSM/KMS, replication và dữ liệu xuất plaintext.

## 22. Log và audit: tránh tạo thêm dữ liệu để chứng minh đã xóa

Để chứng minh deletion rule được thực thi, nhiều nhóm muốn lưu lại **bản gốc trước/sau khi xóa**. Cách này có thể làm mục tiêu tối thiểu hóa thất bại.

### Audit event tối thiểu

~~~json
{
  "deletion_job_ref": "del-job-demo-204",
  "rule_ref": "DEL-TEMP-EXPORT-001:v2",
  "asset_ref": "managed-export-demo-042",
  "asset_version": 7,
  "tenant_scope_ref": "tenant-demo-a",
  "target_system": "managed_object_storage",
  "step": "DELETE_APPROVED_OBJECT_VERSIONS",
  "decision": "ELIGIBLE",
  "outcome": "VERIFIED_FOR_MANAGED_SCOPE",
  "attempt": 2,
  "evaluated_at": "2026-11-30T07:30:00Z",
  "completed_at": "2026-11-30T07:31:00Z",
  "reason_code": "retention_expired_no_applicable_hold",
  "correlation_ref": "corr-demo-920"
}
~~~

**Dữ liệu hoàn toàn giả**. Mã tham chiếu và timestamp vẫn có thể liên kết với con người hoặc giao dịch; audit cần **nhãn, quyền, retention và hạn chế export** riêng. Không ghi **địa chỉ, tên, token, raw payload, số điện thoại hoặc secret** để chứng minh một bản xóa đã xảy ra nếu metadata đủ.

### Audit outcome phải cụ thể

| Outcome | Nghĩa |
| --- | --- |
| **NOT_ELIGIBLE** | Không đủ điều kiện xóa theo rule hiện hành. |
| **HOLD_FOR_REVIEW** | Thiếu bằng chứng hoặc có ngoại lệ cần thẩm định. |
| **DELETE_SCHEDULED** | Đã lên lịch, chưa xóa. |
| **STEP_SUCCEEDED** | Một adapter/đích cụ thể báo thành công. |
| **STEP_FAILED_RETRYABLE** | Một bước chưa hoàn thành và có kế hoạch thử lại. |
| **PARTIAL** | Có bước hoàn tất và bước chưa hoàn tất. |
| **VERIFIED_FOR_MANAGED_SCOPE** | Những mục tiêu được policy xác định trong phạm vi quản lý đã được đối soát. |
| **EXTERNAL_FOLLOW_UP_REQUIRED** | Còn nghĩa vụ/theo dõi với bên nhận ngoài khả năng chứng minh trực tiếp. |

**Không ghi VERIFIED_FOR_MANAGED_SCOPE như “toàn bộ bản sao trên thế giới đã bị xóa”.** Bản tải về hoặc cache của bên nhận có thể nằm ngoài kiểm soát; cần nói rõ giới hạn kỹ thuật và trách nhiệm hợp đồng.

### Retention của chính deletion evidence

Một hệ thống cần bằng chứng trách nhiệm nhưng không phải **mãi mãi**. Chính sách phải xác định giữ **loại metadata nào, bao lâu, ai đọc và khi nào hết purpose**. Khi bằng chứng hết hạn, nó cũng cần deletion rule phù hợp, tránh vòng lặp giữ mọi audit vô thời hạn.

## 23. Quyền xóa và yêu cầu từ chủ thể dữ liệu

Có hai luồng khác nhau nhưng liên quan: **xóa định kỳ theo lịch** và **xử lý yêu cầu xóa** của người/cá nhân/tổ chức theo quy định và chính sách áp dụng.

### Luồng xóa định kỳ

Hệ thống xác định candidate theo schedule và mục đích; đánh giá eligibility, thực thi, kiểm chứng, cập nhật ledger và xử lý bản sao.

### Luồng tiếp nhận yêu cầu

1. Tiếp nhận yêu cầu qua kênh phù hợp, xác minh danh tính/quyền trong mức cần thiết.
2. Xác định **subject/tenant/record scope**; tránh thu thập thêm chứng từ định danh không cần chỉ để xử lý yêu cầu đơn giản.
3. Đối chiếu các hệ thống/tài sản liên quan trong data inventory.
4. Đánh giá điều kiện xử lý, nghĩa vụ giữ, hold và các trường hợp ngoại lệ hợp lệ.
5. Quyết định **delete, restrict use, retain with justification, request clarification** hoặc các hành động khác theo cơ chế đã phê duyệt.
6. Thực thi từng scope, đồng bộ bản sao và thông tin bên nhận khi cần.
7. Phản hồi người yêu cầu theo phạm vi và thời hạn áp dụng, không tiết lộ hồ sơ của bên thứ ba.
8. Lưu metadata tối thiểu về quyết định, trạng thái và thông báo.

### Không suy ra hai cực đoan

**Không phải** mọi yêu cầu xóa đều được thực thi tức thì và vô điều kiện, vì có thể có nghĩa vụ giữ hoặc điều kiện xử lý khác. **Cũng không phải** mọi bản ghi trong lịch sử giao dịch đều được giữ vô hạn với lý do chung “cần cho kiểm toán”. Quyết định phải có **mục đích, phạm vi, lịch và ngoại lệ có căn cứ được xem xét riêng**.

### Subject matching là rủi ro lớn

Xác định bản ghi thuộc một người chỉ từ **tên hoặc số điện thoại** có thể gây lỗi trùng người. Một trường hợp khác là một người có nhiều tài khoản, tenant hoặc role. Cần quy trình đối chiếu đủ tin cậy để **không xóa dữ liệu của người khác**, đồng thời không tạo một kho định danh mới không cần thiết. Dữ liệu của bên thứ ba trong free-text hoặc attachment cũng cần được xem xét trong phạm vi khả thi.

## 24. Multi-tenant, quyền thực thi và phòng tránh xóa vượt phạm vi

Một deletion worker có quyền xóa dữ liệu số lượng lớn là **thành phần nhạy cảm**, dù nó không phải người dùng cuối.

### Biện pháp phòng vệ

- **Least privilege:** service identity chỉ có quyền với kho và thao tác cần; tách người duyệt policy với người vận hành job khi phù hợp.
- **Tenant scoping:** tenant_ref, dataset scope và khóa đối tượng phải được xác minh ở nguồn tin cậy.
- **Strong authorization:** API trigger xóa không cho client tự gửi một tenant khác hoặc lệnh wildcard.
- **Batch limits:** giới hạn số bản ghi/lần; đo tác động, có cơ chế dừng khẩn cấp.
- **Version/concurrency:** không xóa một phiên bản mới được tạo sau khi candidate được đánh giá.
- **Separation of duties:** thay schedule hoặc tắt hold cần kiểm soát thay đổi/đánh giá quyền.
- **Immutable policy evidence phù hợp:** bảo vệ audit chống sửa trái phép nhưng vẫn tôn trọng retention dữ liệu audit.
- **Incident response:** nếu phát hiện xóa vượt phạm vi, dừng job, bảo vệ metadata và thực hiện quy trình khôi phục có kiểm soát.

### Không biến quyền admin thành quyền bỏ qua tất cả hold

Một tài khoản có thể quản trị database nhưng **không được tự coi mình có quyền quyết định giữ/xóa theo pháp lý**. Phân quyền cấu hình, phê duyệt, thực thi và review cần rõ. Nếu có quy trình khẩn cấp, phải được thiết kế từ trước với scope, người phê duyệt, audit và hậu kiểm phù hợp.

### Tính đúng đắn khi xóa hàng loạt

Nếu batch chọn 50.000 candidate do lỗi cấu hình thay vì 500, **độ lệch so với baseline** nên kích hoạt kiểm tra hoặc pause theo policy. Không có một ngưỡng chung; chọn dựa trên quy mô và tác động. Đừng tự động xóa toàn bộ hàng mà một query bất thường trả về chỉ vì SQL hợp lệ.

## 25. Cách đo hiệu lực của deletion rule

Đo **số hàng đã xóa** không đủ. Một job có thể xóa rất nhiều nhưng sai đối tượng, hoặc báo thành công dù chưa xóa cache và snapshot.

| Metric | Giải thích | Điều cần tránh |
| --- | --- | --- |
| **Eligibility coverage** | Tỷ lệ asset thuộc rule được đánh giá theo đúng schedule. | Bỏ qua những kho khó quét rồi tuyên bố coverage 100%. |
| **Past-due backlog** | Dữ liệu đã tới deadline nhưng chưa hoàn thành theo policy. | Tính bản hold hợp lệ là lỗi không phân biệt. |
| **Deletion completion latency** | Thời gian từ eligibility/due tới outcome theo scope. | Dùng latency thấp để che missing targets. |
| **Partial failure rate** | Các job có ít nhất một bước chưa hoàn tất. | Mark complete khi chỉ DB thành công. |
| **Hold aging** | Thời gian hold/exception tồn tại và lịch review. | Giữ vô thời hạn do trạng thái “pending”. |
| **Unexpected deletion rate** | Tỷ lệ record bị xóa sai scope được phát hiện. | Coi 0 incident được báo là bằng chứng tuyệt đối không sai. |
| **Reappearance after deletion** | Bản ghi bị tái tạo bởi replay/restore/batch. | Chỉ kiểm tra API ngay sau DELETE. |
| **Downstream reconciliation coverage** | Bao nhiêu hệ thống/bản sao đã được xử lý/đối soát. | Đồng nhất “sent deletion event” với “consumer đã xóa”. |
| **Data-copy inventory coverage** | Tỷ lệ đường lưu có owner, retention và adapter. | Chỉ quản lý bảng chính, bỏ qua export/log/test. |
| **Evidence privacy leakage** | Số lần audit/ticket/log chứa raw payload không cần. | Đo bằng cách thu thêm dữ liệu nhạy cảm mới. |

### Định nghĩa mẫu số rõ ràng

~~~text
eligible_assets = số asset đạt điều kiện theo rule tại checkpoint
evaluated_assets = số asset thực sự được kiểm tra
completed_assets = số asset đã verified cho scope được định nghĩa
held_assets = số asset có hold hợp lệ đang hiệu lực
partial_assets = số asset còn bước bắt buộc chưa xong

completion_rate =
    completed_assets / eligible_assets
    (nếu eligible_assets > 0 và cách tính cohort đã xác định)
~~~

**Không đưa held_assets vào nhóm “đã xóa”** để làm đẹp completion rate. Cũng không mặc định mọi held asset là vi phạm, nếu hold đã được duyệt và còn hiệu lực. Nếu cohort thay đổi trong lúc job chạy, phải xác định **thời điểm chốt cohort** để kết quả không dao động mơ hồ.

### SLA/SLO tùy theo policy

Không có một SLA xóa chung cho mọi ngành. Có loại dữ liệu đòi xử lý rất nhanh khi mất quyền, loại khác theo kỳ công bố hoặc backup lifecycle. Định nghĩa **thời gian phản hồi yêu cầu, thời gian ngừng truy cập, thời gian xóa nguồn, thời gian đối soát bản sao và thời gian xử lý ngoại lệ** theo cách tách biệt.

## 26. Kiểm thử: chứng minh không xóa nhầm và không giữ quá hạn

Kiểm thử deletion rule phải bao gồm **positive, negative, boundary, race, failure và restore**, dùng dữ liệu giả và không gọi thao tác phá hủy trên production ngoài quy trình được phê duyệt.

| Nhóm kiểm thử | Tình huống với fixture giả | Kỳ vọng |
| --- | --- | --- |
| **Before deadline** | Asset còn thời hạn theo lịch hiện hành. | Không đánh dấu ELIGIBLE, không xóa. |
| **Exactly at deadline** | Clock đến mốc đã được định nghĩa inclusive/exclusive. | Quyết định đúng ngữ nghĩa thời gian, không chênh lệch một đơn vị. |
| **Calendar arithmetic** | Mốc cuối tháng/năm nhuận hoặc timezone đổi giờ. | Deadline khớp schedule đã phê duyệt. |
| **Wrong start event** | created_at và business_closed_at khác nhau. | Dùng mốc nghiệp vụ đúng, không dùng created_at mù. |
| **Other valid purpose** | Marketing hết hạn nhưng transactional purpose còn hiệu lực. | Dừng dùng cho marketing; không xóa nhầm dữ liệu giao dịch cần giữ. |
| **Hold active** | Hold bao đúng asset/version còn hiệu lực. | Không xóa dữ liệu thuộc scope hold, ghi review checkpoint. |
| **Hold outside scope** | Hold ở một case khác cùng tenant. | Không chặn xóa toàn tenant một cách không cần thiết. |
| **Hold expires/released** | Hold được gỡ có thẩm quyền. | Re-evaluate và tiếp tục nếu mọi điều kiện đều đạt. |
| **Missing rule/reference** | Rule registry hoặc start_event không sẵn sàng. | Không delete mù; hold/retry/escalate có thời hạn. |
| **Cross-tenant** | Hai tenant có export_ref giống nhau. | Chỉ xử lý asset thuộc tenant đã xác minh. |
| **Changed version** | Asset v7 được duyệt, trước khi xóa đã thành v8. | Không xóa v8 bằng quyết định v7, re-evaluate. |
| **Deletion idempotency** | Worker nhận cùng lệnh hai lần. | Không có side effect sai, outcome nhất quán. |
| **Concurrent jobs** | Hai instance claim một asset. | Một thao tác logic được điều phối; checkpoint không xung đột. |
| **Database failure** | Transaction lỗi trước commit. | Không ghi “đã xóa” và không mất lệnh cần retry. |
| **External adapter failure** | DB thành công nhưng object store lỗi. | PARTIAL, giữ checkpoint và retry đúng target. |
| **Cache stale** | Cache vẫn có payload sau khi DB xóa. | Không tiếp tục phục vụ; adapter xử lý và đối soát. |
| **Search reindex** | Index được xây từ snapshot cũ sau khi xóa. | Không tái tạo snippet của dữ liệu đã xóa. |
| **Event replay** | Event cũ v8 tới sau deletion v9. | Consumer từ chối resurrection. |
| **Retry/DLQ** | Delete event bị gửi lại hoặc nằm ở dead-letter. | Retry an toàn và có quyền/retention riêng. |
| **Versioned object** | Object có nhiều versions/delete marker. | Xóa đúng versions thuộc scope, không chỉ current pointer. |
| **Backup restore** | Restore bản cũ có record đã xóa. | Reconcile ledger/policy trước khi phục vụ data. |
| **Downstream partner** | Bản export đã gửi cho đối tác. | Theo dõi trách nhiệm/xác nhận phù hợp, không tuyên bố xóa tất cả khi chưa có bằng chứng. |
| **Audit minimization** | Record giả chứa chuỗi đánh dấu như secret. | Ledger/log/ticket chỉ có metadata cần, không chứa raw value. |
| **Retention of evidence** | Audit event vượt hạn riêng của nó. | Có rule xử lý evidence, không lưu vô hạn. |
| **New field/schema** | Source thêm trường nhạy cảm hoặc điểm sao chép mới. | Test contract/lineage phát hiện cần update rule/data map. |

### Đo đúng kết quả

Không chỉ assert **HTTP 200 hoặc DELETE trả 1 hàng**. Test nên đọc trạng thái từ **những hệ thống trong managed scope**, tìm dữ liệu giả trong cache/index/object version/derived table, kiểm tra không có resurrection sau replay/restore và đối chiếu audit checkpoint.

Đối với kho không cho kiểm tra trực tiếp từng byte, có thể dùng **bằng chứng API/trạng thái nhà cung cấp và kiểm soát backup lifecycle**. Phải nêu giới hạn của phép kiểm thử thay vì khẳng định chắc chắn đã xóa mọi bản vật lý.

## 27. Gherkin: các tiêu chí nghiệm thu

~~~gherkin
Feature: Purpose-aligned deletion rules

  Scenario: An active purpose prevents premature deletion
    Given a contact field has an expired optional marketing purpose
    And an approved transactional purpose still requires its managed copy
    When the deletion eligibility engine evaluates the field
    Then use for the ended marketing purpose is stopped as required
    And the transactional copy is not deleted without its own eligibility
    And the decision records only necessary metadata

  Scenario: An approved hold prevents scoped deletion
    Given an export has reached its retention deadline
    And an approved hold applies to this export version
    When a scheduled deletion job runs
    Then this export is not deleted while the hold remains applicable
    And the hold is scheduled for authorized review
    And unrelated exports are not retained because of this hold

  Scenario: A deletion retry is idempotent
    Given a managed export was deleted from its object storage
    And the deletion event is delivered again
    When the deletion adapter processes the repeated command
    Then the existing completed step stays verified
    And no unrelated object version is deleted
    And the job does not duplicate sensitive payloads in logs

  Scenario: A failed cache deletion produces a partial outcome
    Given a record is eligible under the approved deletion rule
    And database deletion succeeds
    But the cache adapter fails
    When the orchestrator records the deletion outcome
    Then the job state is partial rather than completed
    And the failed target is retried under bounded recovery policy

  Scenario: Replaying old events cannot resurrect deleted data
    Given a deletion marker at version nine has been processed
    When an older create event at version eight is replayed
    Then the consumer does not recreate the deleted data
    And the replay is recorded using minimal metadata

  Scenario: Backup restore does not bypass deletion history
    Given a backup predates an approved deletion
    When the backup is restored for service recovery
    Then current deletion decisions are reconciled before data is served
    And stale permissions or exports are not silently reactivated

  Scenario: A request to erase data is evaluated by scope
    Given a verified subject requests deletion of their data
    And different records have different active purposes and holds
    When the request is evaluated
    Then the system applies each approved rule to its correct scope
    And it does not delete other subjects' records
    And it does not claim full completion while required actions remain
~~~

Những kịch bản là **tiêu chí nghiệm thu dự kiến**, không phải kết quả đã chạy. Khi viết integration tests, nên dùng fixture giả và mock/adapter kiểm thử để tránh xóa thật các tài sản không thuộc phạm vi.

## 28. Rollout và vận hành deletion rule an toàn

**Đổi một rule xóa** có thể gây tác động lớn hơn đổi một rule đọc. Vì vậy cần triển khai theo giai đoạn, có kiểm tra trước khi bật thao tác phá hủy.

### Giai đoạn 1 — Inventory và thiết kế

- Xác định assets, owner, field/purpose mapping, labels và bản sao.
- Thẩm định retention schedule, start_event, nghĩa vụ và ngoại lệ.
- Xác định hành động xóa cho từng kho; phân biệt scope managed và external.
- Chuẩn hóa reason codes và version của rule để audit/điều tra.

### Giai đoạn 2 — Dry run không phá hủy

- Chạy **eligibility engine ở chế độ chỉ đánh giá**, không xóa dữ liệu.
- Tính số candidate theo tenant/loại tài sản/kỳ.
- So sánh với mẫu review của owner, đặc biệt **trường hợp gần deadline và có hold**.
- Kiểm tra việc tính thời gian, lịch version và các phụ thuộc.
- Không đưa full customer profile vào báo cáo dry run; dùng metadata/aggregate có quyền.

**Dry run không chứng minh adapter xóa đúng.** Nó chỉ giúp phát hiện rule chọn ứng viên sai trước khi thực thi.

### Giai đoạn 3 — Giới hạn phạm vi và bật enforcement

- Bật với **asset class hoặc tenant thử nghiệm có dữ liệu giả** trước.
- Xác minh từng adapter và ledger, thử idempotency/retry/partial failure.
- Có **max batch size, rate limit, kill switch, cảnh báo bất thường**.
- Bật dần với các asset đã được phê duyệt, có bảng theo dõi tình trạng.
- Nếu cần dual-run policy version, bảo đảm không có **hai rule cùng xóa chồng lấn không kiểm soát**.

### Giai đoạn 4 — Đối soát liên tục

- Theo dõi backlog, hold aging, adapter success và resurrection sau replay.
- Rà soát những mục tiêu chưa có adapter hoặc chưa xác nhận downstream.
- Kiểm thử restore định kỳ bằng dữ liệu giả, xem quyền và ledger sau phục hồi.
- Review rule khi thêm SDK, kênh chia sẻ, đối tác hoặc loại dữ liệu mới.

### Rollback không phải khôi phục bừa dữ liệu đã xóa

Khi phát hiện policy sai, có thể **tạm dừng các thao tác xóa tiếp theo**, sửa logic, xử lý incident và đánh giá khả năng khôi phục theo thẩm quyền. Không tự restore toàn bộ bản dữ liệu đã xóa đúng chính sách chỉ để “rollback code”; việc khôi phục có thể tái tạo dữ liệu đã hết quyền giữ hoặc đã có yêu cầu xóa hợp lệ.

## 29. Tình huống xuyên suốt: xóa bản xuất giao vận và hồ sơ liên quan

### 29.1. Bối cảnh

Một hệ thống thương mại điện tử có:

- **orders**: mã đơn, thời điểm, trạng thái và dữ liệu giao dịch.
- **delivery_details**: địa điểm và thông tin liên lạc phục vụ giao.
- **managed_partner_exports**: file xuất tạm cho carrier, lưu trong object storage.
- **carrier_download_grants**: quyền/đường link đối tác.
- **Redis/cache và search index**: tham chiếu hoặc preview nội dung export.
- **audit/deletion ledger**: metadata về việc cấp quyền/xóa.
- **backup và data warehouse**: bản sao có vòng đời riêng.

Khi một bản xuất đủ thời hạn theo lịch nội bộ, nhóm kỹ thuật đề xuất chạy:

~~~sql
-- Đây là ANTI-PATTERN: cố xóa dữ liệu nguồn từ điều kiện export.
DELETE FROM orders
WHERE created_at < :some_cutoff;
~~~

### 29.2. Vì sao sai?

1. **Sai asset:** rule về bản export tạm nhưng lại xóa bảng orders nguồn.
2. **Sai mốc:** created_at có thể không phải mốc retention của export.
3. **Không xét purpose:** order có thể còn nghĩa vụ hoặc mục đích giữ hợp lệ.
4. **Không xét hold:** một case đang review có thể cần giữ đúng vài bản ghi.
5. **Không giới hạn tenant/scope:** điều kiện quá rộng có nguy cơ ảnh hưởng nhiều bên.
6. **Không có version/approval:** dữ liệu mới đổi sau khi tính cutoff vẫn có thể bị xóa.
7. **Không xử lý bản sao:** file, link, cache và đối tác vẫn tồn tại.
8. **Không có evidence:** chỉ biết số hàng DB bị xóa, không biết thực thi rule hoàn chỉnh.

### 29.3. Một flow phù hợp hơn

~~~mermaid
sequenceDiagram
    participant SCH as Schedule/Rule Registry
    participant W as Deletion Worker
    participant DB as Managed Export DB
    participant OBJ as Object Storage
    participant C as Cache/Search
    participant P as Partner Follow-up
    participant L as Deletion Ledger
    W->>SCH: Resolve approved retention + start event
    SCH-->>W: Versioned rule and deadline
    W->>DB: Load current export metadata and relevant holds
    DB-->>W: Asset scope, version, purpose/hold status
    W->>L: Claim eligible deletion generation
    L-->>W: Scoped claim accepted
    W->>DB: Revoke managed grant / mark DELETE_PENDING
    W->>OBJ: Delete approved object versions
    OBJ-->>W: Outcome for managed versions
    W->>C: Invalidate managed cache/index
    C-->>W: Outcome / remaining targets
    W->>P: Request downstream handling when required
    P-->>W: Ack or pending external evidence
    W->>L: Record per-target status and reconciliation
~~~

Sơ đồ là **mẫu ý tưởng**, không giải quyết mọi race/transaction bằng một chuỗi tuần tự đơn giản. Cần thiết kế kiểm tra lại quyền, xử lý retry và thứ tự commit theo hệ thống thật.

### 29.4. Các kết quả có thể xảy ra

| Tình huống | Kết quả đúng hướng |
| --- | --- |
| Export đến hạn, không còn purpose/hold. | Thu hồi link, xóa bản managed theo rule, đối soát cache/index và cập nhật ledger. |
| Export đến hạn nhưng hold áp đúng version. | Hold theo scope và lịch review; không mở rộng sang toàn customer database. |
| Export xóa thành công, Redis lỗi. | PARTIAL; không nói hoàn tất. |
| Carrier đã tải bản export. | Theo dõi theo điều kiện với bên nhận; không thể “xóa download” bằng thu hồi link. |
| Cùng lúc xuất file phiên bản mới cho một purpose hợp lệ. | Không xóa phiên bản mới bằng claim của phiên bản cũ; cần rule/retention riêng. |
| Backup chứa export đã xóa. | Giữ backup theo chính sách đã duyệt và ngăn resurrection khi restore. |
| Báo cáo tổng hợp chỉ chứa tỉnh và số đếm. | Đánh giá linkability và retention của dataset dẫn xuất, không tự gắn với quyền của export. |

## 30. Bài tập thực hành: xây deletion rule cho nền tảng đặt lịch

### 30.1. Đề bài

Một nền tảng đặt lịch đa tenant lưu:

~~~text
appointment_ref, tenant_ref, location_code, service_type,
appointment_time, appointment_status, customer_ref,
contact_email, contact_phone, optional_note,
created_at, completed_at, cancelled_at, updated_at
~~~

Ngoài bảng **appointments**, hệ thống có:

1. **notification_jobs** để nhắc lịch qua kênh đã chọn.
2. **temporary_calendar_exports** tạo file ICS/CSV chia sẻ với cơ sở phụ trách.
3. **Redis** cache thông tin lịch và một phần liên hệ.
4. **search index** cho nhân viên tiếp nhận đặt lịch.
5. **analytics** báo cáo lượt hẹn theo cơ sở/tuần.
6. **audit log** truy cập/lỗi và deletion ledger.
7. **object storage** có versioning và backup theo lịch.
8. **staging** trước đây từng copy dữ liệu sản xuất.
9. **một dispute case** có thể áp hold cho một số appointment.

Business owner đã phê duyệt **những retention schedule riêng** cho lịch hẹn, thông báo tạm, bản calendar export, audit và báo cáo. Bài tập **không cung cấp số ngày cụ thể**: người học phải dùng ký hiệu schedule_ref và giả định được ghi rõ, không tự suy thời hạn pháp lý.

### 30.2. Yêu cầu bài làm

1. Vẽ **data map** thể hiện từng tài sản, bản sao, điểm nhận, owner và khả năng xóa thực tế.
2. Lập **purpose-to-field mapping** cho đặt lịch, nhắc lịch, export lịch và báo cáo cơ sở/tuần.
3. Chọn **ba deletion rules** cho notification_jobs, temporary_calendar_exports và optional_note; nêu sự khác nhau về mốc bắt đầu thời hạn.
4. Với mỗi rule ghi **rule_id, version, schedule_ref, scope, eligible condition, not-eligible condition, action, owner, audit và review triggers**.
5. Giải thích vì sao appointment có **status CANCELLED** không tự chứng minh được phép xóa mọi dữ liệu trong hệ thống.
6. Xử lý trường hợp **contact_email** không còn dùng cho nhắc lịch nhưng vẫn có nhu cầu giữ hợp lệ ở một mục đích khác.
7. Thiết kế một **hold** cho case có hai appointment thuộc tenant A, bảo đảm không giữ toàn tenant hoặc tenant B.
8. Thiết kế query chọn candidate **theo tenant/retention_due_at**, đồng thời xử lý rule version và hold.
9. Mô tả hành động cho **file ICS/CSV có versioning, grant, Redis, search và backup**.
10. Xác định cách chống **retry tạo lại notification_jobs** sau khi một job cũ đã bị xóa.
11. Tạo một **deletion ledger tối thiểu** và phân biệt outcome của managed scope với follow-up của bên nhận.
12. Đề xuất ít nhất **mười test**: chưa tới hạn, đúng hạn, hold, đa mục đích, cross-tenant, stale version, retry, partial failure, backup restore, log leakage và delete evidence retention.
13. Xây một **dry-run report** có các chỉ số eligible, held, partial, unknown mà không chứa contact_email thật.
14. Mô tả điều gì cần làm khi rule chọn nhầm 10.000 hồ sơ làm ứng viên do lỗi start_event.
15. Giải thích vì sao **ẩn cuộc hẹn khỏi UI** không đủ thay thế deletion rule và khi nào soft delete chỉ là bước trung gian.

### 30.3. Gợi ý giải tham khảo

| Asset | Mục đích | Rule logic minh họa |
| --- | --- | --- |
| **notification_jobs** | Gửi nhắc lịch tại thời điểm được phép. | Khi job kết thúc/không còn cần, tính theo schedule, ngừng retry trái purpose; xóa payload theo lịch, giữ audit tối thiểu riêng. |
| **temporary_calendar_exports** | Tải/chia sẻ tạm lịch thuộc cơ sở được phân quyền. | Khi export hết hạn và không còn hold, revoke link, xóa object versions managed, invalidate preview/cache và theo dõi bên nhận. |
| **optional_note** | Ghi chú riêng phục vụ chuẩn bị cuộc hẹn. | Có thể xóa riêng field khi purpose kết thúc, giữ appointment_ref/trạng thái nếu vẫn còn nghĩa vụ; không tự xóa nguyên record. |
| **analytics counts** | Tổng lượt hẹn theo cơ sở/tuần. | Retention và kiểm tra khả năng suy luận của dataset dẫn xuất; không giữ dữ liệu cá nhân nguồn chỉ để duy trì bảng tổng hợp. |

**Ví dụ deadline chỉ để luyện kỹ thuật:** một rule cho bản export có thể được mô tả bằng “từ lúc export sẵn sàng tới deadline trong approved_calendar_export_schedule”, thay vì giả định một số ngày cố định. Với hold của một dispute, chỉ xét đúng **asset/version/case** liên quan, ghi reason code, lịch review và khi gỡ hold phải re-evaluate.

### 30.4. Ma trận chấm bài

| Tiêu chí | Biểu hiện đạt |
| --- | --- |
| **Rule correctness** | Đúng asset, mốc lịch, version, purpose và điều kiện ngoại lệ. |
| **Scope protection** | Tenant/record/field được giới hạn, không xóa lan. |
| **Retention alignment** | Không tự suy số ngày hoặc biến nhãn classification thành deadline. |
| **Deletion semantics** | Phân biệt field/hard/soft delete và dữ liệu vẫn còn trong backup/version. |
| **Distributed safety** | Idempotency, checkpoint, retry, không resurrection sau replay/restore. |
| **Evidence** | Outcome từng target, audit tối thiểu, không nói quá khả năng xóa downstream. |
| **Testing** | Có boundary, conflict, partial failure, unauthorized và negative cases. |
| **Operational review** | Dry run, bất thường khối lượng, owner, kill switch và lịch review. |

## 31. Anti-pattern thường gặp với deletion rule

| Sai lầm | Hậu quả | Cách khắc phục |
| --- | --- | --- |
| “Xóa mọi record quá 90 ngày”. | Không biết mốc, purpose, hold và scope; dễ xóa nhầm. | Liên kết schedule đã duyệt, start_event và điều kiện đầy đủ. |
| Dùng created_at cho mọi loại dữ liệu. | Xóa quá sớm hoặc giữ quá lâu. | Xác định mốc nghiệp vụ của từng asset. |
| Tính deadline theo timezone của client. | Sai ở chênh lệch múi giờ và lịch. | Mốc server/reference tin cậy, semantics rõ. |
| Coi nhãn Restricted nghĩa là giữ lâu. | Không tuân mục đích và minimization. | Nhãn bảo vệ dữ liệu, schedule quyết định vòng đời. |
| Bỏ qua mục đích khác đang còn hợp lệ. | Xóa dữ liệu vẫn cần và có thể làm sai giao dịch. | Purpose-aware eligibility ở cấp asset/field. |
| Giữ mọi dữ liệu vì một hold không rõ scope. | Over-retention diện rộng. | Hold được duyệt, giới hạn asset/case/version, review có hạn. |
| Có hold là giữ vĩnh viễn. | Backlog không được xử lý sau khi hết lý do. | Review, release và re-evaluate theo lịch. |
| Soft delete rồi công bố “đã xóa sạch”. | Raw data vẫn ở DB/log/backup. | Định nghĩa kết quả, các bước physical/managed deletion phù hợp. |
| TTL Redis được coi là deletion evidence. | Bản cache có thể còn trong snapshot/replica. | TTL + invalidate + policy persistence/backup. |
| Xóa object hiện tại nhưng quên version. | Phiên bản cũ có thể đọc được. | Quản lý versioning/replication đúng phạm vi. |
| Xóa nguồn nhưng quên search, exports và consumer. | Dữ liệu tiếp tục lộ hoặc được tái tạo. | Data map và adapter/reconciliation ở mọi target. |
| Không chống event replay. | Dữ liệu đã xóa sống lại. | Tombstone/version/deletion ledger có retention phù hợp. |
| Retry job không idempotent. | Side effect lặp, lỗi lan sang asset khác. | Operation key, version guard, checkpoint. |
| Ghi “completed” khi một adapter lỗi. | Báo cáo sai và dữ liệu còn tồn tại. | PARTIAL + bounded retry + verification. |
| Xóa evidence cùng payload rồi mất trạng thái. | Không thể chứng minh/retry. | Ledger metadata riêng, tối thiểu và retention rõ. |
| Audit sao chép giá trị trước/sau khi xóa. | Tạo kho PII lâu dài mới. | Chỉ lưu reference, rule, outcome khi đủ. |
| Xóa theo tên/điện thoại không đối chiếu. | Có thể xóa dữ liệu của người khác. | Subject/object matching có nguồn tin cậy. |
| Tự phục hồi backup để “khôi phục dịch vụ”. | Tái tạo dữ liệu đã xóa theo policy. | Reconciliation trước khi đưa dữ liệu ra phục vụ. |
| Copy production sang staging rồi quên xóa. | Tạo bản dữ liệu thật ở môi trường yếu. | Fixture giả; data map/retention cho mọi môi trường. |
| Đổi rule trực tiếp trên toàn production. | Nguy cơ xóa số lượng lớn sai scope. | Dry run, approval, canary, batch limit và kill switch. |
| Tin SQL DELETE trả 1 hàng là xóa mọi nơi. | Bỏ qua replication, backup và bên nhận. | Kiểm chứng từng target với giới hạn rõ ràng. |
| Giữ deletion ledger vô thời hạn. | Metadata liên kết cá nhân tích lũy. | Mục đích và lịch xóa riêng cho evidence. |

## 32. Checklist phê duyệt deletion rule

1. **Asset và owner đã rõ chưa?** Rule áp cho bảng, field, file, bản export hay dataset dẫn xuất nào?
2. **Purpose-to-field mapping đã có chưa?** Có mục đích còn hợp lệ cần cùng trường/bản ghi không?
3. **Schedule được duyệt chưa?** Không tự bịa số ngày hoặc lấy nhãn bảo mật làm thời hạn?
4. **Start event đúng chưa?** Created, completed, cancelled, published hay một mốc khác có nguồn tin cậy?
5. **Semantics thời gian rõ chưa?** UTC, ngày lịch, timezone, cuối tháng, ngưỡng bao gồm/loại trừ?
6. **Eligibility có đủ điều kiện chưa?** Purpose, tenant, record/field, quyền và active hold?
7. **Hold/exception có giới hạn chưa?** Owner, reason, asset scope, version, review và release?
8. **Có xác định phương thức xóa chưa?** Hard, field, soft transition, anonymization hay revoke?
9. **Dữ liệu dẫn xuất có data map không?** DB, cache, search, event, export, file, log, backup, test, đối tác?
10. **Có tránh xóa nhầm child không?** FK/cascade, referential integrity, nhiều purpose?
11. **Job có idempotency không?** Retry, duplicate command, concurrent worker và deletion generation?
12. **Có ngăn resurrection không?** CDC, event replay, restore, old snapshot và cache rehydration?
13. **Có kiểm soát phiên bản không?** Rule, schedule, source asset, hold và target object versions?
14. **Quyền worker có hẹp không?** Không wildcard tenant hoặc quyền admin không được duyệt?
15. **Có trạng thái PARTIAL và retry không?** Không gắn completed khi chỉ xóa một target?
16. **Bằng chứng là metadata tối thiểu chưa?** Không sao chép raw PII/secret vào audit hoặc ticket?
17. **Deletion evidence có retention riêng chưa?** Ledger không trở thành kho vĩnh viễn?
18. **Backup/restore có quy trình đối soát chưa?** Không tự phát lại dữ liệu đã xóa?
19. **Downstream follow-up có owner chưa?** Rõ giới hạn thu hồi dữ liệu đã tải/đối tác?
20. **Có kiểm thử boundary và negative cases không?** Chưa đến hạn, hold, scope khác, race và error?
21. **Có dry run và canary trước thao tác phá hủy không?** Khối lượng bất thường có dừng được?
22. **Có metric đúng mẫu số không?** Eligible, held, partial, unknown, completed theo policy?
23. **Có quy trình xử lý quyền xóa không?** Xác thực subject, điều kiện giữ và phản hồi theo thẩm quyền?
24. **Có rà khi mở thêm bản sao/SDK/đối tác không?** Không để data map và rule lỗi thời?
25. **Đã phân biệt xóa trong managed scope với xóa ở mọi nơi chưa?** Kết luận không vượt chứng cứ thực tế?

## 33. Tổng kết

**Deletion rule là tầng thực thi có trách nhiệm của retention policy.** Nó nối **mục đích xử lý, tài sản và trường dữ liệu, mốc lưu giữ, điều kiện giữ hợp lệ, hành động xóa, bản sao và bằng chứng** thành một quy trình có thể tự động hóa nhưng vẫn có owner và đường xử lý ngoại lệ.

Một quy tắc đúng không chỉ khiến dữ liệu biến mất khỏi màn hình: nó phải **xóa khi đã hết nhu cầu hợp lệ, tránh xóa nhầm khi còn nghĩa vụ, ngăn dữ liệu xuất hiện lại do replay/restore, xử lý lỗi từng đích và ghi lại kết quả thực tế mà không nhân bản hồ sơ nhạy cảm**. Khi gắn deletion rule với **classification, data minimization, masking, default deny sharing, log/backup/test protection và mục đích của từng bản dữ liệu**, tổ chức có thể thực thi vòng đời thông tin nhất quán hơn và giảm cả over-retention lẫn rủi ro xóa sai.
