# Trách nhiệm của developer

Trong chương **Vai trò và trách nhiệm** của học phần **SECURITY_DATA_PROTECTION_PRIVACY**, developer là người biến những quyết định về bảo vệ quyền riêng tư thành **hành vi thực tế của phần mềm**. Một sản phẩm có thể tuyên bố “chúng tôi chỉ thu dữ liệu cần thiết” hoặc “người dùng có thể rút lại lựa chọn”, nhưng những tuyên bố ấy chỉ đúng khi biểu mẫu, API, SDK, hàng đợi, cơ sở dữ liệu, báo cáo, log và các hệ thống liên quan thực sự hoạt động như đã mô tả.

Ví dụ: nền tảng học tập có công tắc tắt phân tích tùy chọn. Frontend đổi trạng thái hiển thị thành “Tắt”, nhưng SDK đã khởi tạo trước khi đọc lựa chọn và một tác vụ nền vẫn chuyển sự kiện đến nhà cung cấp. Developer không thể coi phần việc quyền riêng tư đã hoàn thành chỉ vì giao diện đáp ứng. **Trách nhiệm kỹ thuật là kiểm soát đúng dữ liệu tại mọi điểm xử lý liên quan**, đồng thời báo cáo rõ các giả định, phụ thuộc và giới hạn của hệ thống.

Ngược lại, developer không nên tự nhận mình là người quyết định tất cả vấn đề pháp lý: dữ liệu có được dùng cho mục đích mới không, cơ sở xử lý nào phù hợp, thời hạn lưu giữ bắt buộc, hay nghĩa vụ thông báo tại mỗi quốc gia là những quyết định cần **Product/Business, Privacy/Legal, Security và người chịu trách nhiệm xử lý** cùng tham gia theo quy trình. Developer có trách nhiệm **đặt câu hỏi kịp thời, chỉ ra khả năng và rủi ro kỹ thuật, thực thi điều kiện đã được phê duyệt, kiểm thử và cung cấp bằng chứng**.

Bài học tập trung vào công việc hằng ngày của developer trong toàn bộ vòng đời dữ liệu cá nhân: **xác định mục đích, tối thiểu hóa thu thập, Privacy by Design, thông báo minh bạch, consent/lựa chọn, kiểm soát chia sẻ, lưu giữ, xóa, hỗ trợ quyền chủ thể và đánh giá tác động quyền riêng tư**.

> **Nguyên tắc trung tâm:** Developer không chỉ bảo vệ dữ liệu khỏi truy cập trái phép; developer còn phải giúp bảo đảm dữ liệu **được thu đúng phạm vi, dùng đúng mục đích, chia sẻ đúng nơi, giữ đúng thời hạn và có thể xử lý đúng quyền của cá nhân**. Khi yêu cầu thiếu rõ ràng, không tự mở rộng việc xử lý theo giả định “có dữ liệu thì dùng được”.

**Lưu ý pháp lý:** Quyền, điều kiện xử lý, nghĩa vụ thông báo, thời hạn và ngưỡng PIA/DPIA thay đổi theo pháp luật và ngữ cảnh. Bài này đưa ra khung thực hành kỹ thuật, không tự xác nhận rằng một cơ chế hoặc thời hạn cụ thể luôn đáp ứng mọi quy định.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Diễn giải trách nhiệm cụ thể của developer trong Privacy by Design, phân biệt với vai trò Product, Privacy/Legal, Security, Data, Operations và đơn vị chịu trách nhiệm xử lý.
2. Biến mục đích, phạm vi dữ liệu, retention, quyền và lựa chọn đã được đánh giá thành **user story, data contract, thiết kế API, kiểm soát và acceptance criteria**.
3. Nhận diện dữ liệu cá nhân không chỉ trong bảng người dùng mà còn ở **event, telemetry, log, cache, bản xuất, dữ liệu suy diễn, sao lưu và môi trường phát triển**.
4. Triển khai **data minimization** theo loại trường, mức chi tiết, tần suất, người nhận, thời gian và số bản sao.
5. Xây dựng **privacy by default**, kiểm soát trạng thái consent/lựa chọn tại đúng điểm phát sinh và chuyển dữ liệu, không chỉ ở giao diện.
6. Thiết kế việc truy cập, đính chính, xóa, hạn chế và xuất dữ liệu đúng chủ thể trong phạm vi quyền áp dụng.
7. Quản lý API, SDK và bên nhận để không gửi dữ liệu ngoài mục đích đã được xác định.
8. Bảo vệ dữ liệu trên môi trường dev/test, pipeline CI/CD, log, monitoring và quy trình xử lý sự cố.
9. Lập kiểm thử đường đi bình thường và trường hợp lỗi; ghi bằng chứng trong pull request và bàn giao vận hành.
10. Biết khi nào cần **chuyển vấn đề sang đánh giá mục đích, rủi ro hoặc PIA/DPIA**, thay vì tự sửa câu chữ thông báo hay tự mở phạm vi.

## 2. Developer chịu trách nhiệm điều gì, và không tự quyết điều gì?

Developer sở hữu chất lượng **thiết kế và thực thi kỹ thuật** trong phạm vi được giao. Trách nhiệm này bao gồm việc chủ động phát hiện khi tài liệu nghiệp vụ và thực tế code không khớp.

### 2.1. Những trách nhiệm developer thường trực tiếp thực hiện

- Hỏi rõ dữ liệu nào thật sự cần và mục đích nào sử dụng trường đó.
- Thiết kế API, schema, event và job chỉ xử lý trường được xác định.
- Triển khai kiểm soát truy cập theo **chủ thể, tài nguyên, mục đích và vai trò**, không chỉ trạng thái đã đăng nhập.
- Áp dụng trạng thái lựa chọn hoặc điều kiện xử lý được phê duyệt vào các hệ thống có liên quan.
- Giảm dữ liệu nhạy cảm trong log, lỗi, analytics, cache và môi trường test.
- Kiểm tra dữ liệu trước khi chuyển cho bên thứ ba.
- Thiết kế TTL, retention job, luồng xóa, điều kiện ngoại lệ và khả năng xử lý bản sao.
- Hỗ trợ truy vết dữ liệu nguồn đến dữ liệu tính toán/suy diễn, bản xuất và báo cáo.
- Viết test, review code, giám sát độ lệch và xử lý lỗi hoặc sự cố.
- Cập nhật tài liệu kỹ thuật, chủ sở hữu luồng và bằng chứng vận hành.

### 2.2. Những việc cần phối hợp hoặc phê duyệt

Developer **không đơn phương kết luận**:

- Một mục đích xử lý mới có căn cứ hợp lệ hay không.
- Dữ liệu nào được phép dùng lại từ mục đích cũ.
- Consent có phải cơ sở phù hợp cho hoạt động cụ thể không.
- Một yêu cầu xóa có được đáp ứng toàn bộ hay có ngoại lệ lưu giữ.
- Một nhà cung cấp hoặc chuyển giao dữ liệu có đáp ứng các điều kiện liên quan.
- Có bắt buộc thực hiện PIA/DPIA theo pháp luật hay không.
- Mức rủi ro còn lại có thể chấp nhận theo thẩm quyền tổ chức hay không.

Developer cần **cung cấp sự thật kỹ thuật**, nêu phương án giảm dữ liệu, điều kiện phụ thuộc và trạng thái chưa được phê duyệt. Nếu thiếu quyết định cần thiết, không coi sự im lặng là phép triển khai dữ liệu thật.

### 2.3. Một bảng phân định thực hành

| Câu hỏi | Developer chịu trách nhiệm chính về | Ai cần phối hợp/xác nhận? |
| --- | --- | --- |
| “Có cần thu địa chỉ IP để hiển thị tiến độ?” | Phân tích luồng kỹ thuật, phương án ít dữ liệu, phát hiện nơi đã thu. | Product/Business và Privacy/Legal xác định mục đích/điều kiện. |
| “SDK theo dõi có được chạy trước lựa chọn không?” | Thiết kế điểm chặn và kiểm thử client/server. | Privacy/Legal xác định điều kiện; Product/UX thiết kế lựa chọn. |
| “Ai xem được báo cáo lớp?” | RBAC/ABAC, kiểm tra tài nguyên, API và export. | Chủ sở hữu nghiệp vụ xác định phạm vi; Security/Privacy review. |
| “Giữ sự kiện bao lâu?” | Thực thi retention, TTL, xóa và kiểm tra bản sao. | Chủ sở hữu dữ liệu và Privacy/Legal quyết định lịch giữ/ngoại lệ. |
| “Người học có quyền yêu cầu bản sao gì?” | Tìm đúng bản ghi, xuất an toàn, hạn chế người thứ ba. | Nhóm xử lý quyền và Privacy/Legal quyết định phạm vi. |
| “Có thể gửi dữ liệu cho AI vendor?” | Mô tả payload, network flow, log, nơi xử lý kỹ thuật, các lựa chọn. | Vendor management, Security, Privacy/Legal, Business. |
| “Lỗi gửi dữ liệu cho sai người xử lý sao?” | Khoanh vùng, giảm tác động, bảo toàn bằng chứng và khắc phục kỹ thuật. | Incident response, Security, Privacy/Legal và người quyết định thông báo. |

Không phải mọi tổ chức có tên chức danh giống nhau. Quan trọng là **mỗi quyết định có người chịu trách nhiệm và developer không triển khai ngoài phạm vi chỉ vì không rõ ai phê duyệt**.

## 3. Phân biệt developer, security engineer và privacy officer

Các vai trò có vùng giao nhau nhưng trọng tâm khác nhau.

**Developer** xây dựng phần mềm và thực thi giới hạn xử lý trong code, cấu hình, dữ liệu, API và tự động hóa.

**Security engineer** tập trung vào mối đe dọa, kiểm soát truy cập, bảo mật, chống lạm dụng, phát hiện và ứng phó. Một số kiểm soát privacy cần sự hỗ trợ mạnh của Security.

**Privacy officer/DPO hoặc bộ phận privacy**, khi tổ chức có vai trò đó, hỗ trợ/giám sát hoặc tư vấn về nghĩa vụ, chính sách, quyền, đánh giá rủi ro và quản trị theo thẩm quyền thực tế. **Không mặc định DPO chịu trách nhiệm trực tiếp viết code hay một mình sở hữu mọi quyết định kinh doanh.**

**Product/Business** xác định vấn đề, mục đích, giá trị và sự cần thiết của hoạt động; phối hợp quyết định phương án trong giới hạn đã được đánh giá.

Một câu hỏi thiết kế có thể cần cả bốn:

> Product hỏi: “Chúng ta muốn đo hiệu quả khóa học.” Developer đề xuất thống kê theo khóa thay vì mọi click. Security xác định cách kiểm soát truy cập và truyền dữ liệu. Privacy/Legal xem mục đích, dữ liệu, căn cứ, minh bạch và quyền. Quyết định được ghi lại, rồi developer triển khai và test đúng phạm vi.

### 3.1. Không chuyển trách nhiệm cho một tài liệu

Một tài liệu được ghi “Privacy approved” không chứng minh code đã làm đúng. Ngược lại, test kỹ thuật đạt cũng không tự chứng minh hoạt động đáp ứng toàn bộ nghĩa vụ pháp lý. Phải nối **quyết định → yêu cầu → triển khai → kiểm thử → vận hành**.

## 4. RACI minh họa cho các hoạt động quyền riêng tư

RACI mô tả **R – Responsible** (thực hiện), **A – Accountable** (chịu trách nhiệm cuối cùng theo quy trình), **C – Consulted** (được tham vấn), **I – Informed** (được thông tin). Bảng dưới đây chỉ là **ví dụ tổ chức**, không quy định một sơ đồ chức danh duy nhất.

| Hoạt động | Product/Business | Developer | Privacy/Legal | Security | Operations/Data |
| --- | --- | --- | --- | --- | --- |
| Xác định mục đích tính năng | **A/R** | C | C | C | C |
| Thiết kế dữ liệu tối thiểu | A | **R** | C | C | C |
| Đánh giá điều kiện xử lý | A theo cơ chế quản trị | C | **R/C** theo thẩm quyền | C | I |
| Thiết kế data contract/API | C | **A/R** trong phạm vi kỹ thuật | C | C | C |
| Triển khai phân quyền và mã hóa | C | **R** | C | **A/C** theo cấu trúc | C |
| Cấu hình lựa chọn/consent | A về trải nghiệm/phạm vi | **R** kỹ thuật | C về điều kiện | C | C |
| Viết và duyệt notice | A về nội dung nghiệp vụ | C về sự thật hệ thống | **R/C** | C | I |
| Thực thi retention/xóa | A về nhu cầu | **R** kỹ thuật | C | C | **R** vận hành |
| Xử lý yêu cầu chủ thể | C | **R** hỗ trợ kỹ thuật | C theo quyền | C | **R** quản trị vụ việc |
| PIA/DPIA và phê duyệt rủi ro | A theo cơ chế | C/R cung cấp bằng chứng | **R/C** chuyên môn | C/R | C |
| Ứng phó lỗi tiết lộ dữ liệu | I/A theo thẩm quyền | **R** cô lập/khắc phục | C về nghĩa vụ | **R** điều phối kỹ thuật | R hỗ trợ |

**RACI phải được tùy chỉnh** để mỗi quyết định quan trọng có Accountable thực sự, không chỉ sao chép bảng. Nếu trách nhiệm pháp lý thuộc tổ chức ở vai trò kiểm soát dữ liệu, việc thuê nhà cung cấp hoặc giao task cho developer không tự chuyển hết trách nhiệm đó.

## 5. Trách nhiệm trải suốt vòng đời phát triển (SDLC)

Developer cần đưa privacy vào những quyết định hằng ngày, không chờ kiểm tra trước release.

| Giai đoạn | Developer cần làm | Bằng chứng có thể bàn giao |
| --- | --- | --- |
| **Discovery/refinement** | Hỏi rõ mục đích, dữ liệu, người dùng, người nhận, quyền và rủi ro. | Câu hỏi, giả định, danh mục trường, sơ đồ luồng sơ bộ. |
| **Requirements** | Định nghĩa data contract, ràng buộc mặc định, negative paths, tiêu chí chấp nhận. | User story, acceptance criteria, các yêu cầu PRIV-*. |
| **Architecture** | Thiết kế ranh giới dữ liệu, quyền truy cập, mã theo phạm vi, retention và luồng quyền. | ADR, data flow map, sơ đồ trust boundary. |
| **Implementation** | Thực thi schema, lọc trường, quyền, consent gates, TTL, log an toàn. | Code, cấu hình, migration, kiểm thử đơn vị. |
| **Review** | Kiểm tra dữ liệu mới, SDK, query, log, quyền và hành động có tác động. | Checklist PR, kết quả review, giải thích khác biệt. |
| **Test/release** | Test đường đi và từ chối, lỗi đồng bộ, export, cache, backfill, bên nhận. | Test report, kiểm tra triển khai và điều kiện phát hành. |
| **Operations** | Giám sát sai lệch, sự cố, retention job, DSAR, bản sao và drift. | Dashboard, alert, runbook, lịch đánh giá lại. |
| **Change/decommission** | Rà soát mục đích/bên nhận mới, xử lý dữ liệu và quyền khi ngừng tính năng. | Quyết định thay đổi, bằng chứng dọn, bản đồ phụ thuộc. |

Ở phương pháp Agile, những bước này lặp lại qua mỗi sprint. **Một tính năng chỉ sửa vài dòng code vẫn có thể tạo thay đổi quan trọng** nếu bổ sung trường dữ liệu hoặc bên nhận mới.

## 6. Bước đầu tiên: hiểu dữ liệu trước khi code

Trước khi tạo endpoint hoặc migration chứa dữ liệu cá nhân, developer nên biết ít nhất:

1. **Ai là chủ thể dữ liệu?** Học viên, giảng viên, phụ huynh, khách truy cập hay người được nhắc tới trong nội dung.
2. **Dữ liệu phát sinh từ đâu?** Người dùng nhập, API đối tác, theo dõi tự động hay kết quả suy diễn.
3. **Mục đích được đánh giá là gì?** Đăng nhập, tiến độ, chứng chỉ, hỗ trợ, thống kê hoặc tiếp thị.
4. **Những trường nào bắt buộc?** Từng trường phải có lý do cụ thể.
5. **Ai cần truy cập hoặc nhận?** Internal service, giảng viên, vendor, dashboard.
6. **Lưu giữ đến khi nào?** Chính sách/tiêu chí đã phê duyệt, ngoại lệ và điểm tính thời hạn.
7. **Có lựa chọn hoặc quyền nào cần hỗ trợ?** Thông báo, consent, rút lại, truy cập, đính chính, xóa.
8. **Có dữ liệu được tạo mới không?** Chỉ số tiến độ, điểm dự đoán, embedding, nhãn phân nhóm.
9. **Có ràng buộc pháp lý hoặc rủi ro chưa rõ?** Trẻ em, dữ liệu nhạy cảm, chuyển giao, profiling.
10. **Bản đồ phụ thuộc là gì?** Event bus, warehouse, log, cache, backup, nhà cung cấp.

Nếu các câu trả lời quan trọng còn là “chưa rõ”, **ghi nhận sự thiếu hụt, người phụ trách và điều kiện trước khi triển khai xử lý thật**. Không tự điền thời hạn 365 ngày hoặc gắn mục đích “analytics” chỉ để làm hợp đồng dữ liệu hợp lệ về mặt cú pháp.

## 7. Data minimization là trách nhiệm trong code

Một trong những cách developer bảo vệ dữ liệu hiệu quả nhất là **không thu, tạo, chuyển hoặc giữ dữ liệu không cần thiết**.

### 7.1. Sáu chiều tối thiểu hóa

- **Loại dữ liệu:** bỏ các trường không phục vụ mục đích.
- **Độ chính xác:** không lấy GPS chính xác nếu chỉ cần khu vực chung; không lấy timestamp mili giây nếu chỉ cần ngày.
- **Tần suất:** chỉ ghi sự kiện hoàn thành thay vì mọi chuyển động chuột.
- **Phạm vi chủ thể:** không thu toàn bộ lớp nếu chỉ cần thống kê một khóa.
- **Người nhận/bản sao:** chỉ chuyển trường cần thiết cho dịch vụ thực sự cần.
- **Thời hạn:** hạn chế dữ liệu thô và những bản sao không còn phục vụ mục đích.

### 7.2. Ví dụ chức năng tiến độ học tập

| Trường | Dùng để làm gì? | Cách developer cần xem xét |
| --- | --- | --- |
| Mã học viên nội bộ | Liên kết tiến độ đúng chủ thể. | Chỉ dùng trong phạm vi được xác định; không thay bằng email ở mọi event. |
| Mã bài học | Xác định bài hoàn thành. | Cần nếu mục đích theo dõi hoàn thành theo bài. |
| Trạng thái hoàn thành | Hiển thị tiến độ. | Cần; có thể chỉ ghi khi trạng thái thay đổi. |
| Thời gian hoàn thành | Đối soát/thống kê nếu cần. | Kiểm tra cần đến phút, giờ hay ngày. |
| Email | Gửi thông báo hoặc quản lý tài khoản. | Không tự đưa vào event tiến độ nếu mã nội bộ đủ. |
| Tọa độ GPS | Không cần cho chức năng cơ bản. | Không thu khi không có mục đích/điều kiện riêng. |
| Từng thao tác con trỏ | Không cần cho chức năng cơ bản. | Không bật chỉ vì SDK hỗ trợ. |
| Kết quả “nguy cơ bỏ học” | Mục đích suy diễn riêng. | Không tự tạo nếu chưa được review và đánh giá tác động. |

### 7.3. Giảm từ nguồn, không đợi ở warehouse

Nếu SDK thu và gửi dữ liệu cho nhà cung cấp trước rồi nhóm mới lọc ở kho nội bộ, việc lọc **không đảo ngược hoạt động thu/chuyển trước đó**. Developer cần kiểm soát tại điểm phát sinh sự kiện và trước mọi ranh giới chuyển dữ liệu.

### 7.4. Tối thiểu hóa cả dữ liệu dẫn xuất

Các trường được tính từ dữ liệu cá nhân có thể tiếp tục là dữ liệu cá nhân. Một nhãn “cần hỗ trợ” hoặc vector embedding có thể chứa tín hiệu về cá nhân dù không có email. Cần có mục đích, người nhận, retention và đường cập nhật/xóa riêng.

## 8. Thiết kế data contract và schema

Data contract làm rõ dữ liệu được phép xuất hiện ở một điểm xử lý. Developer nên ưu tiên **allowlist trường được duyệt** và kiểm soát schema thay vì nhận mọi field được client gửi rồi bỏ vào database.

### 8.1. Hợp đồng sự kiện minh họa

~~~yaml
event_contract:
  id: learning.lesson_completed.v1
  status: draft_requires_approval
  purpose: display_learning_progress
  subject_category: learner
  producer: learning_api
  allowed_fields:
    - learner_scoped_id
    - course_id
    - lesson_id
    - completed
    - completion_day
  disallowed_for_this_purpose:
    - raw_email
    - precise_gps
    - advertising_identifier
    - mouse_movement_history
    - unrelated_support_notes
  consumers:
    - progress_service
    - approved_course_reporting_service
  retention_ref: verified_progress_retention_required
  source_data_owner: assigned_product_owner
  privacy_review_ref: pending
  schema_review_ref: pending
  change_triggers:
    - new_field
    - new_consumer
    - new_purpose
    - changed_retention
~~~

Các giá trị pending/required thể hiện **điều kiện cần xác minh**, không phải phép phê duyệt. Một trường purpose ghi trong YAML không tự chứng minh việc xử lý được phép theo luật áp dụng.

### 8.2. Validation tại ranh giới

Nên kiểm tra:

- Kiểu dữ liệu, phạm vi giá trị, kích thước và định dạng.
- Trường không cho phép xuất hiện, kể cả trường “debug”.
- Định danh có phạm vi theo sản phẩm/lớp và trạng thái nguồn.
- Người gửi có quyền tạo sự kiện thay cho chủ thể không.
- Trường nhạy cảm có bị đưa vào lỗi xác thực/schema không.
- Version contract và consumer có tương thích với thay đổi không.
- Dữ liệu bị từ chối có bị ghi lại nguyên payload trong log hay dead-letter queue không.

**Từ chối payload dư nhưng ghi nguyên payload vào log** vẫn có thể tạo kho dữ liệu ngoài mục đích.

## 9. Privacy by default là hành vi hệ thống

**Privacy by default** đòi hỏi cấu hình ban đầu không mở hoạt động xử lý dư thừa hoặc chưa đáp ứng điều kiện cần thiết.

Ví dụ:

- Hồ sơ học tập không mặc định công khai cho mọi người.
- Báo cáo lớp chỉ hiển thị dữ liệu thuộc tài nguyên được phân quyền.
- Sự kiện phân tích tùy chọn chỉ được thu khi những điều kiện của mục đích đó đã được đáp ứng.
- Trường dữ liệu không được tự động thêm vào mọi đối tượng chỉ vì backend có cột đó.
- Bản xuất không mặc định chứa toàn bộ thông tin tài khoản.
- Kết quả suy diễn không tự truyền cho mọi nhân viên có quyền đăng nhập.

### 9.1. Không coi UI là điểm kiểm soát duy nhất

Tắt nút trên frontend chưa đủ nếu:

- SDK tự chạy khi ứng dụng khởi động.
- Backend vẫn phát event.
- ETL định kỳ lấy dữ liệu cũ để phân tích ngoài phạm vi.
- Một queue còn thông điệp chưa được kiểm tra.
- Cache lưu kết quả có thể hiện cho người không còn quyền.
- Bên thứ ba tiếp tục nhận dữ liệu sau thay đổi cấu hình.

Cần xác định **điểm thực thi (enforcement point)** và test từng điểm.

### 9.2. Xử lý trạng thái chưa xác định

Khi hệ thống không lấy được trạng thái lựa chọn hoặc quyền, không nên tự suy “chưa biết = đã cho phép” với hoạt động chỉ được phép khi có lựa chọn hợp lệ. Phương án xử lý lỗi phải được đánh giá theo chức năng và căn cứ áp dụng; không dùng một quy tắc “chặn mọi dịch vụ” hoặc “cho phép mọi thứ” cho toàn bộ hệ thống.

## 10. Trách nhiệm với consent và các lựa chọn của người dùng

Developer triển khai **cơ chế lựa chọn đúng với các điều kiện đã được xác định**; không tự quyết rằng mọi hoạt động cần consent hay rằng việc người dùng tiếp tục sử dụng là đủ.

### 10.1. Tách ba tầng

1. **Căn cứ/điều kiện xử lý theo mục đích:** kết quả đánh giá của người có thẩm quyền.
2. **Quyết định của người dùng khi có quyền lựa chọn:** đồng ý, từ chối, thay đổi hoặc rút lại; phạm vi và thời điểm.
3. **Chính sách thực thi kỹ thuật:** API, SDK, job và bên nhận chỉ xử lý trong điều kiện hợp lệ.

Cần có **purpose_id** rõ ràng. Một công tắc “Cho phép mọi thứ” không nên bao trùm các mục đích khác nhau nếu điều kiện áp dụng đòi hỏi tách bạch.

### 10.2. Những điểm developer phải kiểm thử

- Chưa có lựa chọn: hệ thống xử lý thế nào?
- Người dùng từ chối mục đích tùy chọn: SDK và API có ngừng thu/chuyển không?
- Người dùng bật lại: trạng thái nào có hiệu lực và từ khi nào?
- Rút lại: job, queue, cache, bên nhận đã được xử lý theo phạm vi/điều kiện chưa?
- Đổi tài khoản trên cùng thiết bị: trạng thái có bị áp cho sai người không?
- Mất kết nối tới hệ thống lựa chọn: có đường xử lý đã duyệt không?
- Khôi phục từ backup: trạng thái cũ có ghi đè quyết định mới không?
- Cập nhật notice: có tự chuyển mọi người thành “đã đồng ý” không?

**Thông báo quyền riêng tư và bằng chứng consent là hai đối tượng khác nhau.** Việc người dùng mở notice không tự chứng minh họ đã đồng ý với tất cả mục đích.

### 10.3. Mã giả kiểm soát sự kiện tùy chọn

~~~text
function publishOptionalAnalyticsEvent(event, subject, purpose):
    policy = loadApprovedProcessingPolicy(purpose)
    state = loadCurrentChoiceState(subject, purpose)

    if not policy.isApplicable:
        return NOT_PERMITTED

    if policy.requiresConsent and not state.isValidGrant:
        return NOT_PERMITTED

    payload = allowlistedFieldsForPurpose(event, purpose)

    if payload contains any unexpected field:
        return REJECT_AND_LOG_METADATA_ONLY

    return publishToApprovedConsumers(payload, purpose)
~~~

Mã giả minh họa tư duy kiểm soát, không phải mã production. Điều kiện xử lý thực tế có thể khác; cần dùng kết quả đánh giá và kiểm tra thời điểm, loại dữ liệu, bên nhận, lỗi mạng, race condition cũng như phiên bản chính sách.

## 11. Developer và việc hỗ trợ quyền của chủ thể dữ liệu

Quyền của chủ thể dữ liệu chỉ thực hiện được nếu hệ thống có **khả năng tìm đúng, hiểu đúng và xử lý đúng dữ liệu** ở các nơi liên quan. Các loại quyền và giới hạn cụ thể phụ thuộc luật áp dụng.

### 11.1. Quyền được biết và được cung cấp thông tin

Developer cung cấp sự thật kỹ thuật cho notice và nhóm xử lý quyền: những loại dữ liệu được ghi, nguồn, mục đích, người nhận, nơi lưu, dữ liệu suy diễn và đường thực thi. Không nên để một trang notice nói “không chia sẻ dữ liệu” khi SDK thực tế gửi sang vendor.

### 11.2. Quyền truy cập/nhận bản sao

Cần có công cụ truy vấn đúng chủ thể, xác minh phạm vi và tránh dữ liệu người thứ ba. Không xuất theo email tự khai nếu điều đó có thể ghép nhầm; không xuất mọi bảng join nếu có cột không thuộc quyền được đáp ứng.

### 11.3. Đính chính

Sửa một trường ở database chính chưa đủ nếu warehouse, search index, cache, dashboard và model sử dụng dữ liệu cũ. Cần có **lineage** và quy trình xác định nơi phụ thuộc để tính lại hoặc vô hiệu kết quả phù hợp.

### 11.4. Xóa/hạn chế

Cần phân biệt dữ liệu có thể xóa, dữ liệu phải giữ theo nghĩa vụ hợp lệ, dữ liệu ở hệ thống phụ thuộc và các trường hợp phải hạn chế sử dụng. Developer triển khai quyết định theo chính sách đã duyệt, không tự suy rằng “delete account” là xóa ngay mọi bản sao.

### 11.5. Rút consent hoặc phản đối

Tùy căn cứ và quyền áp dụng, cần bảo đảm trạng thái ảnh hưởng đến những điểm xử lý trong phạm vi. Một sự kiện rút lại không nên chỉ cập nhật bảng preference mà bỏ qua queue, batch job hoặc SDK.

## 12. Định danh đúng người và phân quyền đúng tài nguyên

Sai sót về định danh tạo rủi ro cả **tiết lộ sai** và **sửa/xóa nhầm dữ liệu**.

### 12.1. Định danh có phạm vi

Nếu hai trường có cùng mã học viên “1234”, không được ghép hai bản ghi chỉ theo mã đó. Cần dùng ID có phạm vi hoặc ánh xạ đáng tin cậy theo nguồn. Trùng tên, ngày sinh hoặc email cũng có giới hạn.

### 12.2. Authentication không bằng authorization

Người hướng dẫn đăng nhập hợp lệ không tự có quyền xem mọi lớp. Việc kiểm tra quyền phải dựa trên **vai trò, quan hệ với khóa/lớp, tài nguyên và mục đích** theo thiết kế.

### 12.3. Không đặt niềm tin vào client

Những tham số như learner_id, class_id hoặc is_admin gửi từ trình duyệt không thể tự là bằng chứng cấp quyền. Backend phải kiểm tra danh tính, quan hệ và chính sách truy cập tại mỗi endpoint.

### 12.4. Bản xuất và tác vụ nền cũng phải có quyền

Quy tắc trên trang dashboard phải được dùng ở API export, job, cache và báo cáo. Nhiều lỗ hổng không xuất hiện ở màn hình chính mà ở đường xuất CSV hoặc endpoint ít được test.

### 12.5. Xác minh người yêu cầu quyền

Khi DSAR liên quan dữ liệu cá nhân cụ thể, cần kiểm tra danh tính và thẩm quyền **tương xứng với mức rủi ro**. Không mặc định bắt người hỏi thông tin công khai gửi giấy tờ, cũng không dựa vào email hoặc mã học viên như bằng chứng duy nhất khi xuất dữ liệu nhạy cảm.

## 13. Retention, xóa dữ liệu và trách nhiệm với bản sao

Giới hạn lưu giữ không thể chỉ nằm trong văn bản chính sách. Developer cần thiết kế đường thực thi và **bằng chứng kiểm thử**.

### 13.1. Không tự chọn thời hạn

Đối với mỗi loại dữ liệu, cần một thời hạn hoặc tiêu chí đã được đánh giá: tài khoản, tiến độ, log bảo mật, bản ghi hỗ trợ, sự kiện analytics, dữ liệu suy diễn, bản xuất, backup, bằng chứng consent và hồ sơ yêu cầu quyền có thể khác nhau.

Developer xây cơ chế retention **theo chính sách được phê duyệt**, không tự đặt 30/90/365 ngày vì thuận tiện cho scheduler.

### 13.2. Phân biệt các điểm lưu

| Nơi lưu | Rủi ro nếu bỏ sót | Trách nhiệm developer |
| --- | --- | --- |
| Kho nghiệp vụ chính | Dữ liệu còn sau khi hết mục đích. | Thiết kế expiry/xóa và điều kiện ngoại lệ. |
| Data warehouse | Có bản sao hoặc dữ liệu phái sinh. | Truy vết ETL và quy tắc retention. |
| Search index | Kết quả cũ còn tra được. | Xử lý đồng bộ trạng thái. |
| Cache | Dữ liệu xóa vẫn được hiển thị. | Invalidation, TTL và kiểm tra truy cập. |
| Queue/dead-letter | Bản ghi có thể được phát lại. | Giới hạn payload, tuổi thông điệp và replay guard. |
| Log/trace | Có dữ liệu nhạy cảm ngoài nhu cầu. | Redaction, logging policy và lịch giữ. |
| Backup | Dữ liệu cũ có thể xuất hiện lại sau phục hồi. | Quy trình phục hồi, áp dụng lại trạng thái xóa/hạn chế. |
| Vendor/bản xuất | Dữ liệu ra ngoài hệ thống chính. | Xác định trách nhiệm, hỗ trợ thông báo/xóa theo điều kiện. |

### 13.3. Các bước thực thi một yêu cầu xóa

1. Nhận quyết định về phạm vi sau khi xác minh quyền và ngoại lệ hợp lệ.
2. Xác định bản ghi gốc, nguồn phụ thuộc và người nhận.
3. Chặn những job tái nhập hoặc tái tạo dữ liệu trong phạm vi phải xử lý.
4. Thực hiện xóa/hạn chế theo chính sách và hệ thống.
5. Xử lý dữ liệu phái sinh, cache, index, bản xuất và bên nhận theo nghĩa vụ.
6. Ghi kết quả và ngoại lệ cần giữ ở mức tối thiểu.
7. Kiểm tra khôi phục/replay không làm dữ liệu trở lại trạng thái bị cấm.
8. Bàn giao bằng chứng để phản hồi chủ thể.

Không nên đánh dấu “done” chỉ vì câu lệnh xóa ở một bảng trả về thành công.

## 14. Logging, tracing và monitoring cũng là xử lý dữ liệu

Log là nơi dễ phát sinh dữ liệu cá nhân **ngoài thiết kế**. Một lỗi 400 có thể ghi nguyên request body; một trace có thể chứa authorization header; một dead-letter queue có thể giữ payload nhạy cảm lâu hơn DB chính.

### 14.1. Những dữ liệu thường không nên đưa vào log theo mặc định

- Mật khẩu, OTP, session token, cookie hoặc khóa bí mật.
- Bản chụp giấy tờ và bằng chứng DSAR.
- Nội dung tự do từ ticket hỗ trợ hoặc bài làm nhạy cảm.
- Toàn bộ hồ sơ người dùng và dữ liệu người thứ ba.
- Email/địa chỉ/số điện thoại nếu không thật cần cho mục đích giám sát.
- Payload AI, prompt hoặc câu trả lời chứa dữ liệu cá nhân ngoài nhu cầu.
- Bảng ánh xạ định danh và trường có thể liên kết nhiều mục đích.

### 14.2. Logging an toàn hơn

- Dùng structured log có **allowlist trường**.
- Ghi mã lỗi, loại tác vụ, mã tương quan có phạm vi và trạng thái thay vì toàn payload.
- Che/mask hoặc bỏ dữ liệu nhạy cảm trước điểm log.
- Áp dụng role access cho logs; có lịch giữ thích hợp.
- Kiểm tra việc gửi log cho nhà cung cấp APM/SIEM.
- Test điều kiện lỗi, exception, retries và message queue.
- Tránh dùng cùng một mã theo dõi ổn định để liên kết không cần giữa nhiều mục đích.

### 14.3. Đừng để test làm lộ thêm dữ liệu

Khi kiểm thử log redaction, dùng dữ liệu giả để xác minh quy tắc. Không cần cố đưa thông tin thật của người dùng vào log để “chứng minh” cơ chế chặn hoạt động.

## 15. Security engineering hỗ trợ privacy như thế nào?

Developer thường cùng Security triển khai:

- Xác thực, phân quyền và nguyên tắc đặc quyền tối thiểu.
- Mã hóa khi truyền và lưu theo mức rủi ro.
- Quản lý khóa, bí mật, token và thời hạn phiên.
- Kiểm soát truy cập ở API, kho dữ liệu và hệ thống phân tích.
- Chống xuất hàng loạt hoặc truy cập không có thẩm quyền.
- Theo dõi thay đổi cấu hình và hành vi bất thường.
- Xử lý lỗ hổng và phản ứng sự cố.
- Phân tách môi trường, dịch vụ và phạm vi định danh.

Tuy vậy, **dữ liệu được mã hóa vẫn có thể là dữ liệu không cần thu**. Cần hỏi thêm “vì sao dữ liệu tồn tại” chứ không dừng ở “dữ liệu có được mã hóa không”.

### 15.1. Mô hình đe dọa riêng tư

Một threat model nên xem cả **lạm dụng có quyền**, ghép dữ liệu ngoài mục đích, nhận diện lại từ thống kê và quyết định sai từ dữ liệu suy diễn, không chỉ tấn công từ người bên ngoài.

Ví dụ: giảng viên có quyền vào dashboard nhưng truy cập báo cáo của khóa không phụ trách, hoặc một vendor có hai tập dữ liệu với cùng mã học viên nên liên kết hoạt động giữa các mục đích.

## 16. SDK, API, vendor và việc chia sẻ dữ liệu

Khi tích hợp nhà cung cấp, developer phải có **bảng sự thật kỹ thuật**: chính xác những trường nào đi ra ngoài, khi nào, theo đường nào, mục đích nào và đối tượng nào nhận.

### 16.1. Trước tích hợp

- Kiểm tra cấu hình mặc định của SDK và API.
- Liệt kê dữ liệu tự thu: định danh thiết bị, IP, timestamp, user agent, event, payload.
- Xác định có gửi dữ liệu trước khi user thao tác hoặc trước khi điều kiện được đáp ứng không.
- Kiểm tra các tên miền/endpoint và khu vực xử lý thực tế theo tài liệu và cấu hình có thể xác minh.
- Ghi rõ bên nhận, mục đích, chức năng và giới hạn payload.
- Phối hợp Vendor management/Privacy/Legal/Security khi điều kiện, hợp đồng hoặc chuyển giao cần rà soát.

### 16.2. Trong triển khai

- Lọc trường ở nguồn, không chỉ sau khi bên nhận đã nhận.
- Không đưa thông tin tài khoản đầy đủ vào SDK chỉ để gắn sự kiện.
- Ràng buộc mục đích và trạng thái lựa chọn khi phù hợp.
- Kiểm soát lỗi và retry để không gửi lại dữ liệu sau khi điều kiện đã thay đổi.
- Cấu hình quyền, khóa truy cập và dữ liệu lưu theo hợp đồng được đánh giá.
- Giữ bản đồ data flow cập nhật; không gắn thêm endpoint ngoài danh mục mà không review.

### 16.3. Sau tích hợp

- Kiểm thử mạng thực tế và payload theo các trạng thái.
- Rà soát khi vendor thay SDK, vùng xử lý hoặc dịch vụ phụ trợ.
- Theo dõi thay đổi phiên bản SDK và dependency.
- Kiểm tra hỗ trợ yêu cầu quyền, xóa và xử lý sự cố ở bên nhận.
- Không mặc định lời quảng cáo “privacy-first” của vendor là bằng chứng sản phẩm đã đáp ứng yêu cầu.

Một thay đổi nhỏ trong thư viện có thể thay đổi **người nhận hoặc loại dữ liệu**; đó là trigger review.

## 17. Frontend, UX và trách nhiệm minh bạch

Frontend developer cũng chịu trách nhiệm quan trọng: nơi người dùng nhập dữ liệu, nhận giải thích và thể hiện lựa chọn.

### 17.1. Đúng thông tin ở đúng điểm

- Biểu mẫu nêu trường cần thiết và trường tùy chọn một cách phù hợp.
- Thông tin ngắn tại điểm thu có đường tới notice đầy đủ, đúng phiên bản.
- Nếu một tính năng dùng dữ liệu mới hoặc dữ liệu suy diễn, người dùng có cách hiểu trước khi dùng theo điều kiện áp dụng.
- Cơ chế rút lại/thay đổi lựa chọn không bị giấu khó tìm.
- Không dùng màu sắc, vị trí hay quy trình gây hiểu nhầm để thúc đẩy đồng ý.

### 17.2. Không đánh đồng giao diện với sự thực thi

Một công tắc “không nhận email tiếp thị” phải liên kết với backend, hàng đợi, lịch gửi và bên nhận. Một nút “xóa dữ liệu” phải tạo yêu cầu có trạng thái và kết quả theo phạm vi, không chỉ ẩn tài khoản trên UI.

### 17.3. Accessibility và ngôn ngữ

Thông báo, kênh quyền và lựa chọn cần hỗ trợ bàn phím, trình đọc màn hình, thiết bị di động và ngôn ngữ phù hợp. Bản dịch không được làm thay đổi ý nghĩa quyền, mục đích hoặc lựa chọn. Developer phối hợp UX/Privacy để kiểm thử những điều này.

### 17.4. Tránh thu thập vô tình

Autofill, trường ẩn, telemetry form, crash reporting hoặc trình ghi lại phiên có thể thu giá trị nhạy cảm người dùng nhập. Cần xem cấu hình thật, che dữ liệu nhạy cảm và giới hạn công cụ theo mục đích, nhất là biểu mẫu hỗ trợ và quyền chủ thể.

## 18. Developer và dữ liệu suy diễn, analytics, AI

Nhóm phát triển không nên coi điểm số mô hình, embedding hay phân khúc người dùng là “không còn dữ liệu cá nhân” chỉ vì giá trị đã biến đổi.

### 18.1. Câu hỏi trước khi dùng model

1. Model được dùng để đạt mục đích cụ thể nào?
2. Dữ liệu nguồn nào cần thiết, có thể giảm ở bước nào?
3. Dữ liệu có liên quan trẻ em hoặc nhóm nhạy cảm không?
4. Model tạo ra những kết quả mới gì về cá nhân?
5. Kết quả chỉ gợi ý nội dung hay ảnh hưởng cơ hội/quyết định?
6. Ai nhìn thấy hoặc nhận kết quả, trong bao lâu?
7. Kết quả được cập nhật, sửa hoặc vô hiệu hóa khi dữ liệu nguồn sai thế nào?
8. Có vendor bên ngoài hoặc hoạt động huấn luyện/tái sử dụng cần đánh giá không?
9. Có test thiên lệch, sai lệch và tác động đến quyền lợi không?
10. Có cần PIA/DPIA hoặc đánh giá chuyên sâu theo pháp luật và rủi ro không?

### 18.2. Provenance và lineage

Nếu dữ liệu tiến độ của hai học viên bị ghép nhầm, model có thể tạo nhãn sai. Developer cần biết **đầu ra được tạo từ những nguồn nào** để sửa nguồn, tính lại kết quả, thu hồi bản xuất và rà soát người nhận.

### 18.3. Không mở rộng mục đích qua prompt

Một nhóm có thể định gửi dữ liệu đã có sang model với yêu cầu “phân tích sâu nhất có thể”. Điều đó không tự cho phép mô hình suy ra những thuộc tính hoặc tạo hồ sơ mới ngoài mục đích. Cần giới hạn input, task, output, retention và người sử dụng kết quả.

## 19. Môi trường phát triển, thử nghiệm và CI/CD

### 19.1. Dữ liệu test

Ưu tiên **dữ liệu giả, dữ liệu mô phỏng hoặc dữ liệu đã được giảm nhận diện và đánh giá phù hợp**. Không sao chép database production vào laptop/staging chỉ vì dễ tái hiện lỗi.

Nếu thực sự cần dữ liệu cá nhân trong môi trường thử nghiệm, phải có mục đích, điều kiện, phạm vi, phân quyền, thời hạn và biện pháp tương ứng được đánh giá. Không tự gọi một bản sao “ẩn danh” khi nó vẫn có bảng ánh xạ hoặc thuộc tính cho phép liên kết.

### 19.2. Bí mật và cấu hình

- Không commit token, mật khẩu hoặc khóa của hệ thống có dữ liệu cá nhân.
- Không đặt môi trường test dùng chung credential production khi chưa có cơ chế hợp lệ.
- Kiểm soát quyền của pipeline, bot và artifact.
- Không xuất payload cá nhân vào build logs, test report hoặc screenshot.
- Kiểm tra kho artifact và hệ thống phân tích lỗi của CI/CD có lưu trường gì.

### 19.3. Dữ liệu migration và backfill

Migration có thể tăng số bản sao hoặc di chuyển dữ liệu qua vùng mới. Trước khi chạy, developer cần xem:

- Dữ liệu được chọn có đúng phạm vi không?
- Có thêm trường hoặc làm thay đổi mục đích không?
- Lịch giữ và quyền có được giữ nguyên?
- Có đường rollback an toàn, hạn chế log và xử lý file tạm?
- Backfill có làm tái tạo dữ liệu đã xóa/hạn chế hoặc đã rút lựa chọn không?
- Ai phê duyệt thay đổi có ảnh hưởng đáng kể?

Một truy vấn backfill chạy thành công không tự chứng minh dữ liệu không bị xử lý sai mục đích.

## 20. Sơ đồ kỹ thuật: kiểm soát quyền riêng tư trong nền tảng học tập

Một luồng minh họa:

~~~mermaid
flowchart LR
    U["Học viên"] --> WEB["Web/Mobile và thông báo ngữ cảnh"]
    WEB --> AUTH["Dịch vụ xác thực và phân quyền"]
    WEB --> API["API học tập: schema và mục đích"]
    AUTH --> API
    API --> DB[("Dữ liệu tài khoản/tiến độ")]
    API --> EVT["Event producer có allowlist"]
    EVT --> BUS["Event bus / hàng đợi"]
    BUS --> JOB["Job tiến độ/analytics theo điều kiện"]
    JOB --> WH[("Kho báo cáo và dữ liệu phái sinh")]
    API --> CHOICE["Trạng thái lựa chọn theo mục đích"]
    CHOICE --> EVT
    CHOICE --> JOB
    JOB --> VENDOR["Nhà cung cấp đã được đánh giá"]
    DB --> RIGHTS["Dịch vụ thực hiện quyền"]
    WH --> RIGHTS
    RIGHTS --> U
    DB --> RET["Retention và xử lý xóa"]
    WH --> RET
    API --> LOG["Log tối thiểu và giám sát"]
~~~

**Điểm developer cần xác minh:**

- Web/mobile không gửi dữ liệu thừa hoặc khởi tạo SDK trái điều kiện.
- API kiểm tra chủ thể, tài nguyên, schema và phạm vi mục đích.
- Event producer lọc trường trước khi gửi, không ghi full payload vào lỗi.
- Job nền kiểm tra trạng thái và không tiếp tục xử lý ngoài điều kiện được áp dụng.
- Kho báo cáo có lineage, retention, quyền và cơ chế sửa dữ liệu phái sinh.
- Vendor chỉ nhận payload/điều kiện đã được đánh giá.
- Dịch vụ quyền trả dữ liệu đúng người, đúng phạm vi và xử lý bản sao.
- Retention không chỉ áp dụng database chính.
- Monitoring phát hiện sai lệch mà không tạo thêm log nhạy cảm.

Sơ đồ **không xác nhận** rằng mọi luồng đều có căn cứ hoặc quyền xử lý; nó là bản phác cần kiểm chứng với hệ thống thật.

## 21. Ví dụ mã giả: endpoint ghi tiến độ học

Một ví dụ về thứ tự kiểm soát:

~~~text
function completeLesson(request, authenticatedSubject):
    policy = loadApprovedPurposeAndDataPolicy("learning_progress")
    if policy is missing or inactive:
        return HOLD_PROCESSING_FOR_REVIEW

    if not canAccessCourse(authenticatedSubject, request.courseId):
        return FORBIDDEN_WITHOUT_PERSONAL_DETAILS

    event = {
        learnerScopedId: deriveAuthorizedLearnerId(authenticatedSubject),
        courseId: validateCourseId(request.courseId),
        lessonId: validateLessonId(request.lessonId),
        completed: true,
        completionDay: approvedDayPrecision(now())
    }

    if not matchesApprovedContract(event, policy):
        return REJECT_WITH_METADATA_ONLY_LOG

    saveProgressUnderApprovedRetention(event)
    publishOnlyToApprovedConsumers(event, policy)
    return MINIMAL_SUCCESS_RESPONSE
~~~

### 21.1. Điều ví dụ minh họa

- Người dùng không thể tự đưa learner ID của người khác rồi ghi tiến độ cho họ.
- Payload được xây từ **trường đã duyệt** thay vì sao chép nguyên request.
- Mục đích và cơ chế lưu giữ không được tự giả định.
- Phản hồi lỗi không tiết lộ thông tin cá nhân.
- Bên nhận phải có phạm vi được xác định.

### 21.2. Điều ví dụ chưa giải quyết

Mã giả không thay thế:

- Quy tắc xác thực và chống phát lại thực tế.
- Xác thực tính hợp lệ của một lần hoàn thành bài.
- Xử lý transaction, race condition, retry, idempotency.
- Hạn mức và bảo vệ chống lạm dụng.
- Cơ chế đính chính/xóa và đồng bộ warehouse/backup.
- Điều kiện pháp lý đã được đánh giá cho mục đích.
- Kiểm thử end-to-end.

Không dùng mã giả như mã production có thể triển khai ngay.

## 22. Quy trình quyền: thiết kế tìm và xử lý dữ liệu đa hệ thống

Một bài học quan trọng cho developer là yêu cầu quyền **không chỉ là thao tác trên bảng user**.

### 22.1. Dữ liệu cần xác định

| Nguồn | Ví dụ | Cách cần xem xét |
| --- | --- | --- |
| Tài khoản | Tên, email, trạng thái. | Định danh và nguồn xác minh. |
| Tiến độ | Sự kiện hoàn thành, chứng chỉ. | Dữ liệu theo khóa và lịch sử. |
| Phái sinh | Tỷ lệ, nhãn gợi ý. | Lineage và cập nhật sau sửa/xóa. |
| Phân tích | Event và phân khúc. | Mục đích, lựa chọn và thời hạn. |
| Hỗ trợ | Ticket, tệp đính kèm. | Nội dung người thứ ba và dữ liệu nhạy cảm. |
| Log | Dấu hiệu bảo mật. | Phạm vi quyền và ngoại lệ hợp lệ. |
| Vendor | Email, analytics, AI. | Trách nhiệm phối hợp và bằng chứng xử lý. |
| Backup | Bản sao phục hồi. | Chính sách giữ và cách xử lý khi restore. |

Không phải mọi dữ liệu đều được cung cấp/xóa nguyên trạng trong mọi yêu cầu; **phạm vi quyền và ngoại lệ** phải được đánh giá theo luật áp dụng.

### 22.2. Mã giả điều phối

~~~text
function processApprovedRightsAction(case):
    verifyCaseDecisionAndScope(case)
    verifyRequesterIdentityAndAuthorityAsRequired(case)

    targetRecords = locateSubjectRecordsWithVerifiedIdentityMapping(
        case.subjectReference,
        case.approvedScope
    )

    affectedSystems = mapDataLineageAndRecipients(targetRecords)
    actionPlan = applyApplicableRightsRules(affectedSystems, case)

    for each system in actionPlan:
        executeOnlyApprovedAction(system, case)
        recordMinimalStatusAndExceptions(system)

    validateDependentDataAndSafeDelivery(case)
    return actualVerifiedOutcomeForRightsTeam(case)
~~~

Cần kiểm tra các bước thực tế và khả năng phục hồi; không nên đánh dấu thành công khi vẫn còn job hoặc bên nhận chưa xử lý trong phạm vi cần thiết.

## 23. Acceptance criteria: viết điều kiện có thể kiểm thử

Các phát biểu như “hệ thống tuân thủ privacy” hoặc “dữ liệu được bảo vệ tốt” chưa đủ cho QA.

### 23.1. Điều kiện kiểm thử cho data minimization

~~~gherkin
Feature: Ghi tiến độ với dữ liệu tối thiểu

  Scenario: Học viên hoàn thành một bài
    Given học viên được xác thực và có quyền trong khóa hiện tại
    When hệ thống xác nhận bài học hoàn thành
    Then event chỉ chứa trường được duyệt cho tiến độ
    And không chứa email, vị trí chính xác hoặc định danh quảng cáo
    And những consumer chỉ nhận trường trong phạm vi đã phê duyệt

  Scenario: Client đưa thêm dữ liệu cá nhân
    Given client gửi payload có trường outsideApprovedContract
    When API kiểm tra request và hợp đồng dữ liệu
    Then trường ngoài hợp đồng không được lưu hoặc chuyển tiếp
    And log lỗi không chứa giá trị của trường bị loại
~~~

### 23.2. Điều kiện kiểm thử cho lựa chọn và phân quyền

~~~gherkin
Feature: Kiểm soát quyền và lựa chọn theo mục đích

  Scenario: Người dùng từ chối phân tích tùy chọn
    Given mục đích phân tích này cần consent hợp lệ
    And trạng thái hiện hành của học viên là declined
    When frontend mở và job analytics được kích hoạt
    Then SDK không thu sự kiện cho mục đích đó
    And API không phát sự kiện cho bên nhận tương ứng
    And job nền không xử lý dữ liệu ngoài điều kiện đã được duyệt

  Scenario: Giảng viên không thuộc khóa học
    Given giảng viên chỉ có quyền xem khóa A
    When giảng viên yêu cầu báo cáo khóa B
    Then API không trả dữ liệu của khóa B
    And chức năng tải báo cáo áp dụng cùng giới hạn quyền
~~~

### 23.3. Điều kiện kiểm thử cho retention và DSAR

~~~gherkin
Feature: Retention và quyền chủ thể xuyên hệ thống

  Scenario: Dữ liệu quá lịch giữ và không có ngoại lệ hợp lệ
    Given bản ghi đã vượt chính sách lưu giữ được phê duyệt
    When tác vụ expiry chạy
    Then hệ thống xử lý bản ghi theo chính sách đã duyệt
    And cập nhật trạng thái các dữ liệu phụ thuộc theo thiết kế
    And lưu bằng chứng thực thi tối thiểu

  Scenario: Dữ liệu nguồn được đính chính
    Given một chỉ số tiến độ phụ thuộc trạng thái hoàn thành sai
    When yêu cầu sửa nguồn được phê duyệt và thực hiện
    Then kết quả phụ thuộc được tính lại hoặc vô hiệu theo chính sách
    And không tiếp tục hiển thị kết quả lỗi thời ngoài điều kiện được duyệt
~~~

**Các scenario là minh họa**, không phải quy định xử lý pháp lý hoặc chính sách retention. Điều kiện chấp nhận thực tế phải phản ánh quyết định đã được đánh giá, kiến trúc, quyền và ngoại lệ của tổ chức.

## 24. Pull request và code review có góc nhìn privacy

Mỗi PR xử lý dữ liệu cá nhân nên có một số câu hỏi cụ thể, tương xứng với mức thay đổi.

### 24.1. Bảng câu hỏi review

| Câu hỏi | Ví dụ bằng chứng |
| --- | --- |
| PR có thêm trường mới, event hoặc nguồn dữ liệu không? | Schema diff, contract và lý do cần thiết. |
| Có thay đổi mục đích hoặc consumer không? | Decision record và phê duyệt tương ứng. |
| Có dữ liệu mới trong log, metric, trace hoặc crash report không? | Kiểm thử log, cấu hình và mẫu output giả. |
| Có chuyển dữ liệu tới service/vendor khác không? | Data flow và payload đã lọc. |
| Có ảnh hưởng trạng thái lựa chọn/consent không? | Test chưa lựa chọn, từ chối, rút lại, lỗi mạng. |
| Có ảnh hưởng phân quyền và export không? | Test truy cập chéo và tài nguyên. |
| Có ảnh hưởng retention, backfill hoặc backup không? | Lịch giữ, migration plan và test restore. |
| Có dữ liệu phái sinh/AI mới không? | Lineage, mục đích, người nhận, độ mới và tác động. |
| Có thay đổi notice hoặc quyền không? | Link yêu cầu/phiên bản và phản hồi nhóm sở hữu nội dung. |
| Có giả định hoặc điều kiện còn chờ phê duyệt không? | Ghi blocker, không gắn nhãn “done” giả. |

### 24.2. Một mẫu mô tả PR minh họa

~~~yaml
privacy_review:
  change_id: PR-EXAMPLE-104
  affects_personal_data: true
  purpose_reference: approved_progress_purpose_required
  new_fields:
    - lesson_completion_day
  new_recipients: []
  new_derived_outputs: []
  log_payload_review: required
  access_control_tests:
    - learner_course_scope
    - instructor_cross_course_denied
  choice_state_tests: not_applicable_to_this_processing_purpose_after_review
  retention_review: required
  data_flow_documentation: updated
  legal_privacy_escalation: determine_from_change
  unresolved_blockers:
    - confirm_completion_day_necessity
  release_eligible: false
~~~

Bản mẫu cố ý để trạng thái chưa giải quyết; developer phải báo đúng sự thật. Không nên cho pipeline tự kết luận “approved” chỉ vì một trường đã được điền.

## 25. Code review cần xem cả lỗi và đường đi phụ

Một phần lớn lỗi privacy xuất hiện khi xử lý ngoại lệ, chứ không phải đường người dùng bình thường.

### 25.1. Lỗi thường gặp

- Validation từ chối dữ liệu dư nhưng ghi **toàn bộ request body** vào log.
- Exception handler gửi stack trace kèm email và token sang công cụ ngoài.
- Queue retry phát lại event sau khi người dùng đã rút lựa chọn.
- Data export bỏ qua phân quyền vì gọi trực tiếp repository.
- Cache hoặc CDN vẫn trả báo cáo sau khi quyền bị thu hồi.
- Job backfill tái nhập dữ liệu đã được xử lý xóa.
- SDK được khởi tạo trước khi đọc chính sách/lựa chọn.
- Một field mới tự động đi vào mọi response qua serialization.
- Data migration tạo bản sao không có lịch giữ.
- AI prompt chứa thông tin hỗ trợ mà mục đích gợi ý không cần.
- Một tài khoản cũ có dữ liệu được ghép với tài khoản khác chỉ theo email.
- Bản sao staging vẫn nhận dữ liệu production dù tính năng đã tắt.

### 25.2. Nguyên tắc kiểm tra

**Dữ liệu đi đâu khi thành công? Dữ liệu đi đâu khi thất bại? Ai có quyền lúc retry, rollback, restore và khi tài khoản thay đổi?** Những câu hỏi này cần xuất hiện trong thiết kế và test.

## 26. Phân loại và báo cáo rủi ro: khi nào cần escalate?

Developer không cần tự thực hiện toàn bộ PIA/DPIA, nhưng cần nhận diện dấu hiệu để chuyển đúng nhóm **trước khi tác động xảy ra**.

### 26.1. Các tín hiệu đáng chú ý

- Thêm dữ liệu nhạy cảm hoặc dữ liệu liên quan trẻ em.
- Theo dõi hành vi chi tiết, liên tục hoặc ở quy mô mới.
- Kết hợp nhiều nguồn dữ liệu để tạo hồ sơ.
- Model suy diễn thuộc tính hoặc tự ra quyết định ảnh hưởng quyền lợi.
- Dữ liệu được dùng lại cho mục đích không trùng với mục đích ban đầu.
- Tăng thời gian lưu hoặc mở rộng người nhận.
- Vendor mới hoặc chuyển dữ liệu tới nơi xử lý khác.
- Một tính năng không thể thực hiện quyền xóa/đính chính trong phạm vi cần thiết.
- Rủi ro nhận diện sai hoặc nhận diện lại từ tập phân tích.
- Mâu thuẫn giữa code đang chạy và notice/consent được công bố.
- Một lỗi làm lộ dữ liệu của người khác hoặc xuất dữ liệu không đúng chủ thể.

### 26.2. Báo cáo rủi ro cần đủ thông tin

Gửi người có trách nhiệm:

1. Hoạt động hoặc thay đổi nào đang được đề xuất.
2. Loại dữ liệu, chủ thể và mục đích.
3. Nguồn, người nhận, thời hạn và luồng kỹ thuật dự kiến.
4. Điều kiện/đánh giá nào còn thiếu.
5. Hậu quả đối với cá nhân có thể xảy ra.
6. Phương án giảm dữ liệu hoặc thiết kế thay thế.
7. Kiểm soát hiện có, giới hạn và kết quả thử nghiệm.
8. Quyết định nào cần được đưa ra trước khi xử lý dữ liệu thật.

**Không tự chấp nhận rủi ro bằng cách ghi “low”** khi chưa biết ai chịu ảnh hưởng, ai nhận dữ liệu hoặc căn cứ xử lý ra sao.

## 27. Incident response: trách nhiệm của developer khi có lỗi privacy

Một sự cố có thể phát sinh do hack, cấu hình sai, bug, gửi dữ liệu nhầm hoặc hoạt động xử lý vượt phạm vi mà không có tấn công nào.

### 27.1. Khi phát hiện

- **Dừng hoặc giới hạn tác động** theo runbook và thẩm quyền, không tiếp tục phát dữ liệu vì cố hoàn thành batch.
- Ghi nhận sự kiện, thời gian, hệ thống liên quan và phạm vi có thể bị ảnh hưởng.
- Bảo toàn bằng chứng cần thiết một cách có kiểm soát, **không sao chép dữ liệu cá nhân tràn lan**.
- Thông báo nhóm Incident Response/Security/Privacy theo quy trình.
- Hỗ trợ xác định trường dữ liệu, người nhận, hệ thống, thời gian và số bản ghi thực tế.
- Kiểm tra dữ liệu đã đi tới queue, log, vendor, cache hoặc bản xuất nào.
- Khắc phục nguyên nhân, viết test hồi quy và theo dõi tác động sau sửa.

### 27.2. Không tự đưa kết luận về nghĩa vụ thông báo

Tổ chức có thể có nghĩa vụ thông báo cho cá nhân hoặc cơ quan theo pháp luật trong một số trường hợp. Developer nên cung cấp sự thật kỹ thuật và mốc thời gian, nhưng **không tự tuyên bố “không cần thông báo” chỉ vì lỗi đã được vá**.

### 27.3. Ví dụ

Một báo cáo lớp dùng bộ lọc sai khiến giảng viên xem dữ liệu của lớp khác. Việc vá query là cần thiết nhưng chưa đủ; cần biết ai có thể đã xem/tải, thời gian, các bản xuất, quyền thực tế và biện pháp hạn chế tái diễn.

## 28. Vận hành: đo đúng những điều quan trọng

Chỉ số nên phản ánh **chất lượng xử lý dữ liệu**, không chỉ số lượng PR đã tick checklist.

| Chỉ số | Ý nghĩa | Cách tránh hiểu sai |
| --- | --- | --- |
| **Tỷ lệ data contract có mục đích/owner** | Mức bao phủ kiểm soát dữ liệu. | Mẫu số phải gồm event, SDK, job và vendor. |
| **Số field ngoài allowlist bị chặn** | Phát hiện dữ liệu dư tại ranh giới. | Nhiều cảnh báo có thể do test tốt; cần phân loại nguồn. |
| **Số điểm truyền dữ liệu chưa được kiểm kê** | Khoảng trống data flow. | Không coi chưa phát hiện là bằng không. |
| **Test consent/choice theo trạng thái** | Khả năng tôn trọng lựa chọn. | Không chỉ test nút UI; gồm queue, job và SDK. |
| **Test truy cập chéo tài nguyên** | Ngăn xem dữ liệu không thuộc phạm vi. | Gồm API, export, cache, admin tools. |
| **Retention job coverage** | Kho có lịch giữ và cơ chế xử lý. | Gồm dữ liệu phái sinh và bản sao. |
| **DSAR fulfillment dependencies** | Khả năng tìm/đính chính/xóa đúng nơi. | Không chỉ tính DB chính. |
| **Log exposure findings** | Rủi ro dữ liệu nhạy cảm trong log. | Kiểm tra cả exception/APM. |
| **Privacy change reviews** | Thay đổi dữ liệu/mục đích qua review. | Tránh chỉ đếm review của UI story. |
| **Sự cố gửi nhầm hoặc gán sai** | Tác động thật tới cá nhân. | Theo dõi nguyên nhân và khắc phục. |
| **Kiểm soát có bằng chứng** | Biện pháp đã test hoạt động. | Không coi “đã thiết kế” là “đã vận hành”. |

**Không tạo thêm theo dõi từng cá nhân quá mức chỉ để đo chất lượng privacy.** Có thể dùng kết quả test, metadata hệ thống và các phép tổng hợp phù hợp.

## 29. Các tình huống thực hành của developer

### Tình huống A — SDK gửi dữ liệu trước khi người dùng lựa chọn

Một ứng dụng có công tắc tắt đo lường tùy chọn, nhưng SDK được khởi tạo ở màn hình splash và gửi định danh trước khi giao diện hiện ra.

**Câu hỏi:** Developer cần làm gì?

**Gợi ý:** Kiểm tra mục đích và điều kiện xử lý áp dụng, đưa kiểm soát vào **điểm trước khi SDK thu/chuyển**, test người mới, từ chối, rút lại, offline, khởi động lại và bên nhận; không chỉ sửa nhãn nút.

### Tình huống B — Thêm trường email vào event tiến độ

Nhà phân tích yêu cầu có email trong mọi event để truy vấn dễ hơn; hiện event đã có mã học viên nội bộ.

**Câu hỏi:** Có nên thêm ngay không?

**Gợi ý:** Hỏi mục đích, sự cần thiết và các cách join hạn chế quyền. Đánh giá dữ liệu sẽ lan sang event bus, warehouse, log và vendor. Nếu chưa có lý do/căn cứ được xác định, không mặc định thêm.

### Tình huống C — Dữ liệu nhạy cảm trong log

Một bug gây lỗi 500; hệ thống logging in toàn bộ payload hỗ trợ có thông tin người học.

**Câu hỏi:** Những việc nào cần làm ngoài vá lỗi 500?

**Gợi ý:** Xác định log đã chứa dữ liệu gì, nơi nhận/retention, quyền truy cập; giảm tác động và phối hợp đánh giá sự cố nếu cần. Sửa logging theo allowlist, thêm test và xử lý dữ liệu đã ghi theo quy trình.

### Tình huống D — Quyền xem của giảng viên

Giảng viên lớp A đổi tham số URL và xem được điểm của lớp B dù frontend chỉ hiển thị lớp A.

**Câu hỏi:** Sai sót nằm ở đâu?

**Gợi ý:** Backend thiếu kiểm tra authorization theo tài nguyên. Cần kiểm tra mọi API, export và cache, rà soát dữ liệu có thể đã lộ, viết test truy cập chéo lớp.

### Tình huống E — Yêu cầu xóa và warehouse

Người học xóa tài khoản thành công ở dịch vụ tài khoản; warehouse và bảng suy diễn vẫn giữ event có thể gắn với người này.

**Câu hỏi:** Trách nhiệm developer là gì?

**Gợi ý:** Tìm lineage, quyết định phạm vi xóa/ngoại lệ theo quy trình, thực hiện cơ chế đến nguồn phụ thuộc, kiểm tra cache/queue/backup/vendor và chỉ xác nhận trạng thái khi có bằng chứng.

### Tình huống F — Vendor AI thay đổi cách lưu

Nhà cung cấp AI bổ sung khả năng lưu request để cải thiện dịch vụ, còn code của nhóm vẫn gửi bài làm có dữ liệu cá nhân.

**Câu hỏi:** Có cần sửa phần mềm không?

**Gợi ý:** Kích hoạt review vendor, mục đích, điều kiện, payload và retention; cân nhắc lọc dữ liệu, điều chỉnh cấu hình hoặc tạm ngừng gửi trước khi đủ điều kiện. Không tự coi thay đổi của vendor là nằm ngoài trách nhiệm kỹ thuật.

### Tình huống G — Model tạo nhãn mới

Nhóm Data thêm nhãn “nguy cơ bỏ học” từ tiến độ và đưa lên dashboard của cố vấn, dù PRD trước chỉ có tỷ lệ hoàn thành.

**Câu hỏi:** Developer cần nêu gì?

**Gợi ý:** Đây là dữ liệu suy diễn và có thể là mục đích/tác động mới; cần review người nhận, tính chính xác, retention, quyền, minh bạch, căn cứ và PIA/DPIA khi cần. Không triển khai vì “chỉ thêm một cột”.

### Tình huống H — Ghép sai hai hồ sơ

Hai học viên khác trường có cùng mã nội bộ do trường cấp. Pipeline dùng mã đơn lẻ để ghép, làm một hồ sơ có điểm của cả hai.

**Câu hỏi:** Sửa thế nào để không tái diễn?

**Gợi ý:** Định danh có phạm vi, provenance, kiểm thử uniqueness, tách hồ sơ đã ghép nhầm, sửa kết quả phụ thuộc, rà soát đã xuất cho ai, cùng cơ chế quản lý thay đổi.

### Tình huống I — Bản dữ liệu thật trong CI

Một test tự động xuất dữ liệu production vào artifact công khai cho nhóm phát triển để tiện kiểm tra.

**Câu hỏi:** Biện pháp ưu tiên?

**Gợi ý:** Dừng đường lộ dữ liệu, đánh giá phạm vi và sự cố, chuyển sang dữ liệu giả hoặc kiểm soát phù hợp, phân quyền artifact và đặt lịch giữ. Không chỉ xóa artifact khỏi dashboard mà bỏ qua các bản sao.

### Tình huống J — Thêm debug flag

Developer thêm trường chứa request payload vào log tạm thời và dự định xóa sau hai tuần.

**Câu hỏi:** Có thể làm mà không review không?

**Gợi ý:** Cần xem dữ liệu cá nhân, mục đích, điều kiện, mức truy cập, thời hạn, cách bật/tắt và nơi nhận log; dùng metadata tối thiểu hoặc dữ liệu giả nếu được. Chữ “tạm thời” không tự khiến việc thu quá mức hợp lệ.

### Tình huống K — Chính sách lưu giữ chưa rõ

Product nói “cứ giữ dữ liệu tiến độ vô thời hạn để sau này cấp chứng chỉ”, nhưng chưa có đánh giá về nhu cầu hoặc thời hạn.

**Câu hỏi:** Developer nên xử lý backlog ra sao?

**Gợi ý:** Ghi blocker/điều kiện cần quyết định, đưa phương án giữ tối thiểu, thiết kế cơ chế có thể cấu hình; không tự tuyên bố “forever” là chính sách đã được phê duyệt.

### Tình huống L — Notice đã cập nhật nhưng dữ liệu khác thực tế

Trang quyền riêng tư ghi ứng dụng không gửi sự kiện cho bên quảng cáo, trong khi một SDK còn kết nối tới endpoint liên quan.

**Câu hỏi:** Sửa văn bản hay sửa hệ thống?

**Gợi ý:** Phải kiểm tra **luồng thực tế**, mục đích và điều kiện; ngăn xử lý không phù hợp, thông báo nhóm có thẩm quyền, đối chiếu lời hứa với cấu hình, kiểm thử sau khắc phục. Không chỉ thêm dòng chung để che sự sai lệch.

## 30. Câu hỏi tự kiểm tra

**Câu 1.** Tại sao developer không thể chỉ dựa vào việc có trang privacy notice?

*Gợi ý:* Notice mô tả, nhưng code và dữ liệu phải thực thi đúng; cần test SDK, API, job, log và bên nhận.

**Câu 2.** Developer có thể tự chọn căn cứ xử lý chỉ vì tính năng đang cần release không?

*Gợi ý:* Không. Cần phối hợp người có thẩm quyền và chỉ triển khai trong phạm vi đã được xác định.

**Câu 3.** Vì sao validation loại trường dư vẫn có thể vi phạm minimization?

*Gợi ý:* Nếu payload bị từ chối nhưng được ghi đầy đủ vào log hoặc dead-letter queue thì dữ liệu vẫn bị xử lý.

**Câu 4.** Nếu UI đã tắt phân tích nhưng job nền vẫn chạy, cơ chế có đạt không?

*Gợi ý:* Không đối với mục đích cần chặn theo trạng thái đó; enforcement phải xuyên các điểm xử lý.

**Câu 5.** Điều gì khác nhau giữa authentication và authorization?

*Gợi ý:* Xác thực ai đang thao tác, còn phân quyền xác định họ được làm gì đối với tài nguyên nào.

**Câu 6.** Vì sao chỉ xóa trong database chính chưa đủ để xác nhận xử lý yêu cầu quyền?

*Gợi ý:* Có kho phái sinh, log, cache, bản xuất, backup và bên nhận khác; cần đánh giá phạm vi và hệ quả.

**Câu 7.** Một nhãn AI được tạo từ dữ liệu học tập có thể là dữ liệu cá nhân không?

*Gợi ý:* Có thể, nếu liên quan đến cá nhân nhận diện được; cần mục đích, quyền, retention và lineage.

**Câu 8.** Privacy và security có thể mâu thuẫn không?

*Gợi ý:* Có tradeoff, ví dụ log bảo mật quá chi tiết. Cần thiết kế thu đủ cho bảo vệ nhưng giới hạn trường, quyền và thời gian.

**Câu 9.** Khi nào một PR nhỏ cần escalate?

*Gợi ý:* Khi làm thay đổi loại dữ liệu, mục đích, người nhận, dữ liệu suy diễn, retention, quyền hoặc tăng rủi ro.

**Câu 10.** Thế nào là “bằng chứng kỹ thuật” đủ tốt?

*Gợi ý:* Contract, test, cấu hình, data flow, log kiểm thử giả, kết quả quyền, lịch giữ và bằng chứng triển khai; không chỉ một checkbox trong PR.

## 31. Checklist cho developer trước khi merge và release

### 31.1. Mục đích, dữ liệu, kiến trúc

- [ ] Tôi biết **mục đích cụ thể** của thay đổi và quyết định áp dụng đã được xác định.
- [ ] Tôi đã xác định **chủ thể dữ liệu** và nguồn trực tiếp, gián tiếp hoặc dữ liệu phái sinh.
- [ ] Mỗi trường mới có lý do cần thiết; đã xem phương án không thu/giảm trường.
- [ ] Độ chi tiết, tần suất, người nhận và retention được giới hạn theo nhu cầu.
- [ ] Data contract và schema đã được kiểm tra; payload ngoài phạm vi không đi vào log.
- [ ] Có sơ đồ hoặc danh sách data flow liên quan: API, SDK, event, queue, warehouse, cache, log, backup và vendor.
- [ ] Không dùng lại dữ liệu cho mục đích mới mà chưa qua review tương ứng.
- [ ] Dữ liệu test/staging không bị sao chép từ production ngoài điều kiện được đánh giá.

### 31.2. Quyền, lựa chọn, minh bạch

- [ ] Quyền truy cập được kiểm tra trên backend theo chủ thể, vai trò và tài nguyên.
- [ ] Export, search, cache và job nền áp dụng cùng giới hạn cần thiết.
- [ ] Nếu mục đích dựa vào consent, hệ thống dùng trạng thái hợp lệ và hỗ trợ rút lại theo chính sách.
- [ ] Tôi đã test người dùng mới, từ chối, rút lại, đổi tài khoản, mất kết nối và retry khi phù hợp.
- [ ] Trạng thái UI, API, SDK, job và bên nhận không mâu thuẫn.
- [ ] Nội dung notice và thông báo ngữ cảnh đúng với dữ liệu/mục đích/bên nhận thực tế.
- [ ] Cơ chế lựa chọn hoặc thực hiện quyền dễ truy cập, không có thao tác gây hiểu lầm.
- [ ] Tôi có thể giải thích dữ liệu nằm ở đâu để hỗ trợ truy cập, đính chính, hạn chế và xóa.

### 31.3. Lưu giữ, chia sẻ, an toàn

- [ ] Chính sách giữ/xóa đã được phê duyệt hoặc được đánh dấu blocker rõ ràng.
- [ ] Dữ liệu phái sinh, log, cache, bản xuất và backup được xem xét trong vòng đời.
- [ ] Job retention có kiểm soát ngoại lệ, replay, khôi phục và bằng chứng.
- [ ] Vendor và SDK chỉ nhận trường, mục đích và cấu hình đã được xác định.
- [ ] Không có token, mật khẩu, OTP hoặc payload nhạy cảm trong code, log hay CI artifact.
- [ ] Có test truy cập chéo chủ thể, IDOR và các đường xuất dữ liệu.
- [ ] Các quyền và bảng ánh xạ danh tính được giới hạn theo nhu cầu.
- [ ] Tôi biết cách báo sự cố và dấu hiệu tăng rủi ro privacy.

### 31.4. Review, test và bàn giao

- [ ] Acceptance criteria gồm đường đi bình thường và **negative paths**.
- [ ] Có test tự động/thủ công cho schema, quyền, lựa chọn, log và retention phù hợp.
- [ ] Các thay đổi dữ liệu/mục đích/người nhận có người review tương ứng.
- [ ] Những giả định chưa được chứng minh không được viết như kết luận đã phê duyệt.
- [ ] Có owner chịu trách nhiệm theo dõi hệ thống sau release.
- [ ] Monitoring phát hiện drift nhưng không tạo thêm dữ liệu cá nhân quá mức.
- [ ] Cách rollback/backfill/restore không bỏ qua trạng thái xóa hoặc lựa chọn.
- [ ] PR, ADR, data inventory và tài liệu API được cập nhật theo phạm vi thay đổi.
- [ ] Nếu có rủi ro chưa xử lý, điều kiện chặn release được ghi rõ và tôn trọng.

## 32. Tóm tắt trách nhiệm theo một thay đổi cụ thể

Giả sử developer được giao: **“Thêm phân tích thời lượng học để gợi ý thời điểm nhắc học viên”**.

Một cách làm đầy đủ:

1. **Làm rõ mục đích:** nhắc học viên theo yêu cầu hay dùng dữ liệu cho quảng cáo/tuyển chọn?
2. **Làm rõ dữ liệu:** cần thời lượng tổng theo buổi hay mọi dấu mốc truy cập từng giây?
3. **Kiểm tra điều kiện:** nhóm Privacy/Legal/Business đã xác định căn cứ và lựa chọn nào chưa?
4. **Thiết kế tối thiểu:** chỉ trường, tần suất và độ chính xác cần thiết.
5. **Vẽ data flow:** frontend, event bus, warehouse, model, dịch vụ nhắc, vendor, log.
6. **Thiết kế quyền:** người học và người hướng dẫn được xem gì, trên tài nguyên nào?
7. **Thiết kế vòng đời:** giữ dữ liệu nguồn/kết quả bao lâu; xử lý khi sửa/xóa tài khoản ra sao?
8. **Thiết kế trải nghiệm:** thông báo đúng hoạt động, lựa chọn khi phù hợp và cách thay đổi.
9. **Viết test:** trạng thái chưa lựa chọn, từ chối, lỗi mạng, user khác, queue retry, log, retention.
10. **Kiểm tra phụ thuộc:** dữ liệu suy diễn mới hoặc vendor mới có cần review/PIA không?
11. **Chặn phát hành nếu thiếu điều kiện:** không tự gắn dấu approved trong backlog.
12. **Giám sát sau release:** có event mới, payload dư, lệch lựa chọn hoặc dữ liệu tồn tại quá hạn không?

Trách nhiệm developer được thể hiện ở **chất lượng câu hỏi, thiết kế dữ liệu, kiểm soát trong code, kiểm thử và khả năng truy vết**, không chỉ số dòng mã đã triển khai.

## 33. Tổng kết

**Developer là người biến yêu cầu bảo vệ quyền riêng tư thành hệ thống hoạt động đúng thực tế.** Trách nhiệm đó bao gồm data minimization, schema và data contract, privacy by default, phân quyền đúng tài nguyên, thực thi consent/lựa chọn khi áp dụng, hỗ trợ quyền của chủ thể, giới hạn chia sẻ, retention/xóa và kiểm soát log, SDK, AI, pipeline cũng như bản sao.

Developer phải **phối hợp và chuyển đúng vấn đề** cho Product/Business, Privacy/Legal, Security, Data, Operations và người có thẩm quyền, nhất là khi mục đích mới, nhóm dữ liệu mới hoặc rủi ro chưa được đánh giá. Developer không tự cấp cơ sở pháp lý cho một tính năng bằng cách viết code, nhưng cũng không thể thoái thác trách nhiệm kỹ thuật chỉ vì đã có một bản notice hoặc văn bản phê duyệt.

Trong **SECURITY_DATA_PROTECTION_PRIVACY**, trách nhiệm của developer xuyên suốt vòng đời dữ liệu cá nhân: từ **xác định mục đích** và **giảm thu thập** đến **minh bạch, quyền chủ thể, chia sẻ, lưu giữ, xóa và đánh giá tác động**. Trên thực tế, đó chính là cách thực hiện **Privacy by Design** trong thiết kế, phát triển, kiểm thử, triển khai và vận hành.

**Một developer làm tốt privacy không chỉ hỏi “hệ thống có chạy không?”, mà còn hỏi “hệ thống đang xử lý đúng dữ liệu, cho đúng người, đúng mục đích, trong đúng thời gian và đúng những điều đã được giải thích hay chưa?”.**
