# Ghi nhận bằng chứng xử lý yêu cầu

> **Chương:** Tiếp nhận và xử lý yêu cầu  
> **Module:** `SECURITY_DATA_PROTECTION_PRIVACY` — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập đến minh bạch, quyền của chủ thể dữ liệu, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động.  
> **Trọng tâm:** Cách xác lập, lưu giữ, đối soát và sử dụng **bằng chứng xử lý yêu cầu của chủ thể dữ liệu** để chứng minh những hành động thực tế đã được thực hiện. Phân biệt yêu cầu được tiếp nhận, được đánh giá, được gửi tới hệ thống đích, đã hoàn tất ở từng nơi và đã được phản hồi.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích vì sao **mã ticket hoặc trạng thái “Đã xử lý” không tự chứng minh yêu cầu quyền dữ liệu đã được thực hiện**.
2. Xác định **những loại bằng chứng cần thiết** khi tiếp nhận, xác minh tư cách, đánh giá quyền và ngoại lệ, ra quyết định, điều phối tác vụ, xác nhận kết quả và phản hồi.
3. Thiết kế các bản ghi `rights_request`, `decision_record`, `execution_task`, `evidence_manifest` và `communication_record` có khả năng liên kết nhưng không sao chép thừa dữ liệu cá nhân.
4. Phân biệt chính xác các trạng thái **đã tiếp nhận — đã gửi đi — bên nhận chấp nhận — đã xử lý tại đích — được kiểm chứng hoàn tất**, kể cả với API bất đồng bộ, queue và vendor.
5. Thiết kế bằng chứng cho những loại yêu cầu khác nhau: truy cập, sửa, xóa, rút lại đồng ý, phản đối/hạn chế xử lý và yêu cầu liên quan đến thông tin/di chuyển dữ liệu khi áp dụng.
6. Giải thích cách lưu bằng chứng với **mục đích, căn cứ, phân quyền, tính toàn vẹn và thời hạn giữ riêng**, tránh dùng nhật ký xử lý quyền như nguồn theo dõi hành vi.
7. Đối soát kết quả xuyên service, warehouse, cache, log, backup và nhà cung cấp; thiết lập giám sát, xử lý lỗi và các tình huống cần đánh giá tác động quyền riêng tư.

## 1. Tại sao phải ghi nhận bằng chứng xử lý yêu cầu?

Người học trên một nền tảng đào tạo gửi yêu cầu: “Hãy xóa các dữ liệu về hoạt động học tập của tôi trong phạm vi tôi có quyền yêu cầu”.

Nhân viên hỗ trợ mở ticket `PRIV-241` rồi bấm **Close** sau khi gửi email cho Engineering. Một ngày sau, giao diện quản lý yêu cầu hiển thị **Completed**.

Nhưng ở phía sau:

- `Account Service` đã nhận ticket nhưng chưa thực hiện tác vụ nào.
- `Learning Service` đã xóa một số sự kiện ở database chính.
- `Analytics Warehouse` vẫn chứa bảng chi tiết có `learner_id`.
- `Search Index` còn thông tin có thể truy cập bằng API.
- Vendor hỗ trợ đã trả HTTP `202 Accepted`, chưa xác nhận kết quả.
- Một snapshot backup cũ còn chứa trạng thái trước yêu cầu.
- Email gửi cho người học ghi “Toàn bộ dữ liệu đã được xóa thành công”.

**Điểm thiếu là bằng chứng.** Ticket đóng không chứng minh từng hệ thống đã xử lý; `DELETE 1 row` ở nguồn không chứng minh bản sao đã được xử lý; một HTTP response từ vendor không chứng minh đã xóa ở bên thứ ba.

> **Nguyên tắc:** Chỉ khẳng định một yêu cầu đã được thực hiện trong **phạm vi có thể chứng minh**. Tài liệu và sự kiện phải cho phép xác định *ai yêu cầu, yêu cầu gì, áp dụng điều kiện nào, ai ra quyết định, hệ thống nào đã làm gì, kết quả nào được xác minh và người dùng đã được phản hồi ra sao*.

Mục đích của bằng chứng không phải “càng nhiều log càng tốt”. Một kho chứa ảnh giấy tờ, email, lịch sử học và nội dung yêu cầu vô thời hạn có thể tạo ra rủi ro riêng tư mới ngay trong quá trình bảo vệ quyền riêng tư.

## 2. “Bằng chứng” khác gì “lịch sử trạng thái ticket”?

Có thể phân biệt bốn tầng:

| Tầng | Câu hỏi | Ví dụ | Giới hạn |
| --- | --- | --- | --- |
| **Bản ghi tiếp nhận** | Yêu cầu nào, tiếp nhận khi nào, kênh gì? | `request_id=PRIV-241`, `received_at` | Chưa chứng minh đúng người yêu cầu hoặc có quyền tương ứng. |
| **Bản ghi quyết định** | Phạm vi, căn cứ, ngoại lệ và cách giải quyết nào đã được duyệt? | `decision_id=DEC-19`, kết luận xóa một phần | Chưa chứng minh service đã thực thi quyết định. |
| **Bằng chứng thực thi** | Từng hệ thống/bên nhận đã làm gì và kết quả thế nào? | `task_id=T-03`, `APPLIED`, `evidence_ref` | Chưa mặc nhiên chứng minh tất cả hệ thống đã hoàn tất. |
| **Bằng chứng phản hồi** | Người yêu cầu đã được trả kết quả nào, qua kênh gì? | `response_id=RES-09`, `sent_at` | Gửi email thành công không chứng minh nội dung phản hồi đúng nếu thiếu đối soát. |

Một **audit trail** ghi các sự kiện và thay đổi theo thời gian; một **evidence manifest** chỉ rõ bằng chứng tương ứng với từng nhận định; một **workflow tracker** thể hiện tác vụ đang ở trạng thái nào. Ba lớp có thể triển khai chung hay tách riêng, nhưng trách nhiệm của từng lớp phải rõ.

### 2.1. Các tuyên bố cần giới hạn đúng nghĩa

- “Đã nhận yêu cầu” chỉ khi kênh tiếp nhận đã ghi nhận thành công.
- “Đã xác minh” chỉ khi bước xác minh phù hợp thực sự được hoàn tất.
- “Đã chấp thuận yêu cầu” là quyết định về quyền và phạm vi, **không phải đã thực thi**.
- “Đã chuyển yêu cầu đến bên xử lý” chỉ nói về truyền yêu cầu.
- “Bên xử lý đã nhận” khác “bên xử lý đã hoàn thành”.
- “Đã xóa dữ liệu ở database chính” không bao gồm warehouse, cache, backup và vendor nếu chưa có xác nhận riêng.
- “Đã hoàn tất” đòi hỏi các tác vụ **bắt buộc trong phạm vi được duyệt** đã có kết quả và ngoại lệ còn lại được giải thích phù hợp.

### 2.2. Chứng minh kết quả, không chỉ lưu dấu nút bấm

Nếu nhân viên nhấp `Approve` nhưng transaction không commit, evidence chỉ chứng minh thao tác nhấp nút, không chứng minh quyết định đã được lưu bền.

Nếu một consumer gửi `task.completed` nhưng không có kết quả gắn với đúng subject và phạm vi, điều phối viên vẫn cần xác minh tính đầy đủ trước khi phản hồi.

## 3. Định nghĩa phạm vi yêu cầu trước khi thu thập bằng chứng

Không có một bộ bằng chứng giống nhau cho mọi loại yêu cầu. Hãy phân loại yêu cầu và xác định quyền theo pháp luật áp dụng.

| Loại yêu cầu | Điều người dùng có thể muốn biết hoặc đạt được | Bằng chứng trọng tâm |
| --- | --- | --- |
| **Thông tin/giải thích** | Dữ liệu được dùng cho mục đích nào, bên nào nhận | Phiên bản thông báo/hồ sơ xử lý, bản giải thích đã duyệt và phản hồi. |
| **Truy cập dữ liệu** | Xem hoặc nhận dữ liệu thuộc phạm vi quyền | Phạm vi đã xác minh, tập dữ liệu được tìm, biện pháp lọc và kết quả cung cấp an toàn. |
| **Sửa dữ liệu** | Cập nhật thông tin không đúng | Nguồn dữ liệu được sửa, trường/phạm vi, kết quả commit và các nơi cần đồng bộ. |
| **Xóa dữ liệu** | Loại bỏ dữ liệu đủ điều kiện hoặc áp dụng xử lý tương đương theo luật | Quyết định/ngoại lệ, tác vụ ở từng kho/bản sao, kết quả và chính sách backup. |
| **Rút lại đồng ý** | Ngừng xử lý dựa trên consent đã rút theo mục đích | Sự kiện withdrawal, thời điểm có hiệu lực, policy check và dừng pipeline liên quan. |
| **Phản đối/hạn chế** | Ngừng hoặc hạn chế xử lý theo quyền và điều kiện áp dụng | Đánh giá căn cứ, quyết định, chặn xử lý và đồng bộ trạng thái. |
| **Nhận/chuyển dữ liệu** | Nhận dữ liệu ở hình thức phù hợp, hoặc chuyển khi quyền áp dụng | Đánh giá phạm vi, định dạng, người nhận, chuyển an toàn và xác nhận kết quả. |
| **Khiếu nại về xử lý trước đó** | Giải thích vì sao yêu cầu chưa được xử lý hoặc xử lý sai | Timeline, trách nhiệm, bằng chứng từng bước, kết quả điều tra và sửa sai. |

Không phải mọi quyền đều áp dụng với mọi trường hợp hoặc cùng một cơ chế pháp lý. Ví dụ, khi GDPR áp dụng, các điều khoản liên quan có thể gồm Điều 12–22 tùy loại quyền; còn hệ thống triển khai ở Việt Nam phải đối chiếu quy định và ngoại lệ riêng. **Không dùng một danh sách quyền chung làm căn cứ tự động chấp thuận hoặc từ chối mọi yêu cầu.**

## 4. Vòng đời bằng chứng từ tiếp nhận tới đóng hồ sơ

Một hồ sơ xử lý yêu cầu thường trải qua những bước sau:

1. **Tiếp nhận:** xác định request ID, thời điểm server nhận, kênh và loại vấn đề.
2. **Phân loại:** xác định đây là yêu cầu thực hiện quyền, một câu hỏi thông tin hay báo sự cố an ninh.
3. **Xác minh:** khi cần, kiểm tra người gửi là chủ thể dữ liệu hoặc đại diện có thẩm quyền.
4. **Xác định phạm vi:** làm rõ loại dữ liệu, dịch vụ, thời kỳ, mục đích, bên nhận và yêu cầu cụ thể.
5. **Đánh giá:** xem căn cứ xử lý, quyền, ngoại lệ, hạn xử lý và biện pháp phù hợp.
6. **Ra quyết định:** chấp thuận toàn phần, một phần, yêu cầu thêm thông tin khi phù hợp hoặc từ chối có căn cứ.
7. **Lập kế hoạch thực thi:** tra data map để xác định hệ thống/bản sao/bên xử lý và chủ sở hữu tác vụ.
8. **Thực thi:** phát tác vụ, theo dõi kết quả và retry/ngoại lệ ở các đích.
9. **Đối soát:** so sánh phạm vi quyết định với bằng chứng hoàn tất của từng nơi.
10. **Phản hồi:** cung cấp kết quả chính xác cho đúng người qua kênh phù hợp.
11. **Lưu giữ có giới hạn:** quản lý bằng chứng phục vụ giải trình theo mục đích, thời hạn và quyền truy cập đã duyệt.
12. **Đóng hồ sơ:** chỉ đóng với trạng thái được định nghĩa rõ, không che những nghĩa vụ hoặc sự cố còn mở.

~~~mermaid
flowchart TD
    A["Người dùng gửi yêu cầu"] --> B["Tiếp nhận, request ID,<br/>server timestamp"]
    B --> C["Phân loại + xác minh<br/>khi cần"]
    C --> D["Phạm vi quyền, luật áp dụng,<br/>ngoại lệ và mục đích"]
    D --> E["Bản ghi quyết định<br/>có chủ sở hữu và phiên bản"]
    E --> F["Data map: các kho,<br/>service, bên xử lý"]
    F --> G["Tác vụ cho từng đích<br/>có task ID"]
    G --> H["Execution evidence:<br/>kết quả, lỗi, ngoại lệ"]
    H --> I{"Đủ bằng chứng<br/>theo phạm vi?"}
    I -->|"Chưa"| J["Retry / đối soát /<br/>escalation"]
    J --> H
    I -->|"Đủ"| K["Review nội dung phản hồi"]
    K --> L["Phản hồi đúng người<br/>qua kênh an toàn"]
    L --> M["Lưu hồ sơ tối thiểu<br/>và đóng có kiểm chứng"]
~~~

Mỗi bước cần có **trạng thái** và **bằng chứng phù hợp**, nhưng không cần lưu toàn bộ nội dung dữ liệu cá nhân trong audit event. Kết quả có thể là hoàn tất, hoàn tất một phần, từ chối có căn cứ hoặc còn phụ thuộc một tác vụ được quản trị — không chỉ một Boolean.

## 5. Ma trận bằng chứng theo từng giai đoạn

| Giai đoạn | Bản ghi nên có | Có thể chứng minh | Không được suy diễn |
| --- | --- | --- | --- |
| Tiếp nhận | `request_id`, `received_at`, channel, request type | Tổ chức đã nhận một yêu cầu qua kênh nào | Yêu cầu đã hợp lệ hoặc đã được giải quyết |
| Xác minh | Verification method/category, trạng thái, thời gian, người thực hiện | Đã có bước kiểm tra tư cách phù hợp | Người gửi có quyền trên mọi loại dữ liệu hoặc mọi tài khoản |
| Đánh giá | Quyền, phạm vi, luật/căn cứ, ngoại lệ, tài liệu tham chiếu | Lý do một phạm vi được duyệt/từ chối | Hệ thống đã làm theo quyết định |
| Tạo tác vụ | `task_id`, owner, target, action, deadline rule | Đã xác định công việc cần thực hiện | Công việc đã được thực hiện |
| Gửi tác vụ | Dispatch/outbox ID, timestamp, transport status | Đã gửi hoặc đã được hệ thống trung gian tiếp nhận | Đích đã áp dụng và commit |
| Xử lý đích | Target operation ID, outcome, record scope, evidence reference | Một phần hành động được thực hiện theo semantics đích | Mọi bản sao và vendor khác đã hoàn tất |
| Đối soát | Scope coverage, task outcomes, unresolved exceptions | Kết quả tổng thể tương ứng với quyết định và danh mục đích | Không còn dữ liệu bất kỳ ở nơi ngoài phạm vi kiểm tra |
| Phản hồi | `response_id`, version, recipient channel, `sent_at`, delivery status | Tổ chức đã gửi nội dung phản hồi nào | Người nhận đã đọc hoặc đã đồng ý với kết quả |
| Đóng/lưu giữ | Closure reason, retention policy, next review | Đã kết thúc workflow theo quy tắc rõ | Không có nghĩa vụ tiếp theo nếu vẫn còn phụ thuộc |

Ma trận là **mẫu quản trị**, không phải chuẩn pháp lý cố định. Chọn những bằng chứng tương xứng với loại yêu cầu, mức rủi ro và nghĩa vụ thực tế.

## 6. Nhận và xác minh yêu cầu: bằng chứng phải đủ nhưng không quá mức

Một hệ thống privacy có thể mắc hai lỗi trái ngược:

- Yêu cầu bản sao giấy tờ tùy thân của **mọi người** ngay cả khi chỉ hỏi “Thông báo quyền riêng tư nằm ở đâu?”.
- Gửi toàn bộ hồ sơ học tập cho một địa chỉ email chỉ vì người gửi biết tên tài khoản.

### 6.1. Phân loại mức xác minh theo hành động

| Yêu cầu | Nguy cơ nếu làm sai | Hướng xác minh có thể phù hợp |
| --- | --- | --- |
| Hỏi nội dung privacy notice công khai | Thấp | Không cần yêu cầu giấy tờ hoặc truy cập hồ sơ cá nhân. |
| Hỏi quy trình lưu giữ dữ liệu chung | Thấp nếu trả lời chính sách tổng quát | Trả thông tin đã công bố; không tự tạo yêu cầu xác minh. |
| Yêu cầu xuất dữ liệu tiến độ cá nhân | Cao vì có thể tiết lộ dữ liệu riêng | Xác minh tư cách theo tài khoản hoặc cơ chế phù hợp và kênh trả bảo mật. |
| Thay email đăng nhập hoặc xóa dữ liệu nhạy cảm | Cao vì có thể gây mất quyền hoặc tiết lộ | Kiểm tra mạnh hơn theo mức rủi ro, quyền đại diện và chính sách. |
| Hủy email tiếp thị | Thường không cần cùng mức xác minh như xuất hồ sơ | Áp dụng cách thực hiện quyền tương xứng và chống lạm dụng. |

### 6.2. Ghi gì khi xác minh?

Thay vì lưu ảnh giấy tờ trong mọi ticket, có thể ghi:

~~~yaml
verification:
  status: verified
  method: authenticated_portal_session
  verified_at: "2026-11-30T03:17:00Z"
  assurance_level: approved_for_access_request
  verifier_role: privacy_operations
  evidence_ref: restricted-verification-record/example-24
  raw_identity_document_stored: false
~~~

Các giá trị là minh họa; phương thức và mức bảo đảm phải do tổ chức đánh giá. Trong những trường hợp buộc phải nhận tài liệu chứng minh đại diện hoặc danh tính, cần bảo vệ, giới hạn người xem, hạn lưu và xóa bản sao sau khi không còn mục đích.

### 6.3. Tách việc “đã xác minh” khỏi “có quyền được đáp ứng toàn bộ”

Một người có thể được xác minh là chủ tài khoản, nhưng một yêu cầu có thể liên quan đến dữ liệu người khác, hồ sơ theo nghĩa vụ lưu giữ hoặc quyền có ngoại lệ. Xác minh **ai là người yêu cầu** không thay cho phân tích **quyền nào áp dụng đối với dữ liệu nào**.

## 7. Ghi nhận bản ghi quyết định và căn cứ xử lý

Bằng chứng thực thi chỉ có ý nghĩa khi biết **đã thực thi quyết định nào**.

Một `decision_record` nên trả lời:

- Yêu cầu thuộc loại quyền gì?
- Phạm vi dữ liệu và thời kỳ được xem xét là gì?
- Tổ chức/bên nhận giữ vai trò xử lý nào?
- Quy định, căn cứ và ngoại lệ nào thực sự áp dụng?
- Quyết định: chấp thuận toàn bộ, một phần, từ chối hoặc cần xác minh bổ sung?
- Ai chịu trách nhiệm phê duyệt và khi nào?
- Nếu có ngoại lệ, phần nào vẫn được giữ và **vì sao**?
- Phiên bản hồ sơ xử lý, chính sách retention hoặc quyết định pháp lý nào đã được tham chiếu?
- Quyết định có được đánh giá lại khi người dùng bổ sung thông tin không?

### 7.1. Mẫu bản ghi quyết định

~~~yaml
decision_id: DEC-EXAMPLE-024
privacy_request_id: PRIV-EXAMPLE-241
right_type: erasure
evaluated_scope:
  categories:
    - optional_learning_activity
    - optional_recommendation_profile
  subject_ref: learner-example-24
decision: partially_approved
approved_actions:
  - stop_optional_recommendation_processing
  - remove_eligible_recommendation_profile
review_required_for:
  - transaction_records_with_retention_obligations
legal_review:
  jurisdiction: determine_for_actual_context
  applicable_rule_ref: approved_case_assessment_required
  exception_ref: documented_if_applicable
decision_owner: privacy_data_controller
approved_at: "2026-11-30T03:30:00Z"
policy_version: "RIGHTS-POLICY-2026-11"
evidence_ref: restricted-decisions/DEC-EXAMPLE-024
~~~

Đây là mẫu để học, **không phải phê duyệt pháp lý**. Không thể kết luận có ngoại lệ giữ hồ sơ giao dịch chỉ từ tên bảng; phải có căn cứ và điều kiện theo luật áp dụng.

### 7.2. Ghi lý do vừa đủ để giải thích

Một trường `decision=DENIED` chưa đủ nếu không biết phạm vi từ chối và lý do. Nhưng không nên ghi nguyên văn phân tích pháp lý chứa thông tin người khác vào log ứng dụng phổ thông.

Có thể giữ **bản ghi kết luận và mã lý do** trong hồ sơ vận hành, liên kết tới **tài liệu đánh giá có phân quyền** khi cần.

### 7.3. Quyền rút lại đồng ý khác yêu cầu xóa

Rút lại đồng ý có thể yêu cầu dừng xử lý theo mục đích và thời điểm có hiệu lực, còn yêu cầu xóa cần phân tích dữ liệu đã lưu, căn cứ và ngoại lệ. Một ticket có thể chứa cả hai nội dung, nhưng nên tạo **các action riêng** để có bằng chứng đúng cho từng nghĩa vụ.

## 8. Data map: bằng chứng phải bao phủ đúng nơi dữ liệu đang tồn tại

Trước khi khẳng định đã hoàn tất, cần biết nơi nào có dữ liệu liên quan. Một hệ thống học trực tuyến có thể có:

| Nơi xử lý/lưu | Dữ liệu có thể chứa | Loại tác vụ/bằng chứng |
| --- | --- | --- |
| `Account Service` | Hồ sơ, email, trạng thái tài khoản | Bằng chứng sửa/xóa/giới hạn theo quyết định |
| `Learning Service` | Tiến độ, lịch sử bài học, điểm số | Kết quả theo bản ghi/phạm vi, transaction reference |
| `Notification Service` | Địa chỉ nhận, danh sách gửi, trạng thái gửi | Bằng chứng thay lựa chọn, chặn job hoặc xóa dữ liệu đủ điều kiện |
| `Analytics Warehouse` | Sự kiện chi tiết, dữ liệu dẫn xuất, bảng tổng hợp | Kết quả về dữ liệu còn liên kết cá nhân, phạm vi giữ/xóa |
| `Search Index / Cache` | Bản sao tra cứu hoặc kết quả đã lưu | Bằng chứng invalidation/xóa đối tượng |
| `Event Broker / DLQ` | Message chứa dữ liệu hoặc khóa tham chiếu | Cơ chế ngừng xử lý, hạn lưu, xử lý message tồn |
| `Log / Trace / APM` | Metadata, ID, lỗi; đôi khi vô tình có payload | Phạm vi giữ hợp lệ, che/xóa theo chính sách và khả năng truy cập |
| `Backup / Snapshot` | Bản sao trước/sau yêu cầu | Quy tắc retention, restore và tái áp dụng trạng thái quyền |
| `Vendor / Processor` | Dữ liệu đã nhận theo hợp đồng | Task ID gửi, xác nhận tiếp nhận/áp dụng, ngoại lệ và đối soát |

**Danh sách đích là một giả thuyết kiểm tra, không phải bằng chứng đã xử lý.** Đội phải đối chiếu data map với code, schema, event consumer, dịch vụ quan sát, quyền truy cập và các nhà cung cấp thực tế.

### 8.1. Data lineage và dữ liệu dẫn xuất

Nếu bảng `learning_activity_summary` chứa `learner_ref` hoặc có thể nối lại với một tài khoản, dữ liệu dẫn xuất vẫn có thể thuộc phạm vi quản lý dữ liệu cá nhân. Cần kiểm tra nguồn, biến đổi và bên nhận.

Một bảng số liệu thống kê **thực sự không còn khả năng nhận diện hợp lý** có thể được đánh giá khác, nhưng không thể tự suy ra vô danh hóa từ việc bỏ trường email hoặc gom theo tháng.

### 8.2. Thiết kế task graph từ data map

Không nhất thiết một yêu cầu phải gửi tới mọi service. Hãy xác định đích theo **phạm vi quyết định**:

- `T-ACCOUNT` chỉ thực hiện phần hồ sơ liên quan.
- `T-LEARNING` chỉ thực hiện phần tiến độ đủ điều kiện.
- `T-ANALYTICS` đánh giá và xử lý các bản ghi còn nhận diện được.
- `T-VENDOR` phối hợp nhà xử lý nếu thuộc phạm vi và trách nhiệm.
- `T-BACKUP` xác nhận chính sách phục hồi/retention phù hợp, không tuyên bố đã xóa ngay mọi bản sao nếu chưa thực tế.

Một task không thuộc phạm vi cần được ghi `NOT_APPLICABLE` **có lý do**, thay vì bị lặng lẽ bỏ qua rồi khẳng định hoàn tất.

## 9. Từ ticket tới từng task: mô hình định danh và tương quan

Không nên dùng email hoặc số định danh cá nhân làm khóa trên mọi log. Mỗi lớp nên có ID phù hợp.

| ID | Gắn với | Ví dụ |
| --- | --- | --- |
| `privacy_request_id` | Toàn bộ yêu cầu của người dùng | `PRIV-241` |
| `decision_id` | Quyết định phạm vi và cách xử lý | `DEC-024` |
| `task_id` | Một hành động cần thực hiện ở một đích | `TASK-WH-07` |
| `operation_id` | Nghiệp vụ thực thi có thể qua nhiều API | `OP-712` |
| `event_id` | Thông điệp thay đổi trạng thái/thực thi | `EVT-991` |
| `vendor_request_id` | Yêu cầu phía nhà cung cấp | `VEND-18` |
| `evidence_id` | Một đơn vị bằng chứng riêng | `EVID-054` |
| `response_id` | Bản phản hồi đã duyệt/gửi | `RESP-017` |

`subject_ref` có thể được lưu tại kho phục vụ thực hiện quyền có giới hạn truy cập. Các hệ thống nhận task chỉ nên thấy thông tin cần thiết để thực hiện chính xác. **Không tự xuất toàn bộ tên/email/nội dung ticket vào message broker** nếu đích chỉ cần một mã chủ thể có kiểm soát.

### 9.1. Quan hệ nhân quả

~~~text
PRIV-241
  -> DEC-024  (phạm vi: xóa dữ liệu gợi ý đủ điều kiện)
      -> TASK-REC-01  (Recommendation Store)
          -> OP-712  (delete approved profile)
              -> EVID-054  (transaction committed)
      -> TASK-WH-07   (Analytics Warehouse)
          -> EVID-055  (in progress; không được coi là hoàn tất)
      -> TASK-VEND-03 (vendor)
          -> VEND-18  (accepted; chờ xác nhận áp dụng)
  -> RESP-017 (chỉ được phát hành theo kết quả được xác minh)
~~~

Mỗi mũi tên là một quan hệ phải có thể tra cứu. Chỉ cần biết các task cùng xảy ra lúc 09:00 là **chưa đủ chứng minh** chúng thuộc cùng một yêu cầu.

## 10. Trạng thái tác vụ phải có ngữ nghĩa kiểm chứng được

Nên tránh một enum `SUCCESS` duy nhất cho toàn bộ vòng đời. Thay vào đó, định nghĩa những trạng thái khác nhau:

| Trạng thái | Đã chứng minh | Chưa chứng minh |
| --- | --- | --- |
| `CREATED` | Task đã được tạo theo phạm vi quyết định | Đích đã nhận hoặc thực hiện |
| `QUEUED` | Task đã vào hàng đợi theo semantics của hệ thống | Consumer đã xử lý |
| `DISPATCHED` | Tác vụ được gửi đi | Bên nhận đã commit |
| `ACCEPTED` | Đích chấp nhận tiếp nhận | Đã hoàn tất thao tác thực tế |
| `IN_PROGRESS` | Đích đang thực hiện | Có kết quả cuối |
| `APPLIED` | Hành động ở đích đã commit theo hợp đồng tác vụ | Mọi nơi nhận khác đã hoàn tất |
| `VERIFIED` | Điều phối viên hoặc cơ chế đối soát đã xác minh kết quả với yêu cầu | Không có dữ liệu nào ở mọi nơi trên thế giới |
| `SKIPPED_NOT_APPLICABLE` | Task được loại khỏi phạm vi với lý do xác định | Không được dùng để bỏ qua thiếu sót |
| `EXCEPTION_APPROVED` | Ngoại lệ đã được duyệt với phạm vi và lý do | Toàn bộ dữ liệu liên quan có thể tiếp tục dùng cho mọi mục đích |
| `FAILED_RETRYABLE` | Tác vụ lỗi và còn phương án thử lại | Hoàn tất |
| `FAILED_PERMANENT` | Không xử lý được theo phương án hiện tại | Có thể đóng thành công nếu không có quyết định/biện pháp tiếp theo |
| `AWAITING_VENDOR_CONFIRMATION` | Đã gửi/được nhận nhưng chờ bằng chứng đích | Vendor đã áp dụng |
| `ESCALATED` | Có người/bộ phận xử lý sự cố hoặc ngoại lệ | Kết quả thực thi đã hoàn tất |

### 10.1. Tác vụ “xóa” cần nói rõ xóa cái gì

Một kết quả như `DELETE 4 rows` chỉ có ý nghĩa khi biết:

- Bảng/dataset nào được xử lý?
- Tiêu chí chọn đúng chủ thể và dữ liệu đủ điều kiện là gì?
- Có bản ghi thuộc phạm vi cần giữ theo ngoại lệ không?
- Lệnh đã **commit** hay bị rollback?
- Có trigger, index, cache hoặc downstream copy cần xử lý không?
- Kết quả `0 rows` có nghĩa “không có dữ liệu”, “đã xóa trước đó”, hay “truy vấn sai/không đủ quyền”?

Khi nhiệm vụ đã xác nhận không có dữ liệu ở đích, lưu kết quả `NO_MATCH_VERIFIED` với logic kiểm tra phù hợp, thay vì mặc định `0 rows` là thành công không điều kiện.

## 11. Kiến trúc ghi nhận và đối soát bằng chứng

Có thể xây một workflow gồm **Privacy Intake**, **Rights Coordinator**, **Task Executors**, **Evidence Store** và **Response Review**.

~~~mermaid
flowchart LR
    U["Người dùng<br/>gửi yêu cầu"] --> IN["Privacy Intake<br/>tiếp nhận / xác minh"]
    IN --> DEC["Decision & Scope Review"]
    DEC --> CO["Rights Coordinator"]
    CO --> MAP[("Data Map /<br/>Processing Registry")]
    CO --> TASK["Task Dispatch / Outbox"]
    TASK --> A["Account / Learning"]
    TASK --> W["Warehouse / Cache"]
    TASK --> V["Vendor Workflow"]
    A --> E[("Evidence Store<br/>metadata tối thiểu")]
    W --> E
    V --> E
    DEC --> E
    IN --> E
    E --> REC["Reconciliation<br/>phạm vi & kết quả"]
    CO --> REC
    REC --> R["Response Review"]
    R --> U
    R --> E
    E --> RET["Access Control +<br/>Retention Policy"]
~~~

Một tổ chức không cần tạo một microservice cho mỗi hộp. Ý tưởng là tách **dữ liệu và trách nhiệm**:

- Intake không mặc định có quyền đọc mọi bảng cá nhân.
- Decision Review không tự kết luận service đã xóa.
- Executor không tự quyết định mở rộng mục đích hoặc ngoại lệ.
- Evidence Store không trở thành kho bản sao dữ liệu người dùng.
- Response Review không tuyên bố hoàn tất khi các task bắt buộc vẫn mở.

### 11.1. Transactional outbox và nguồn bằng chứng

Khi một task chuyển trạng thái từ `CREATED` sang `QUEUED`, có thể dùng transactional outbox hoặc cơ chế tương đương để giảm nguy cơ DB đã ghi nhưng không phát tác vụ.

Tuy nhiên, outbox chỉ hỗ trợ chứng minh **đã lên lịch/phát công việc**. Để chứng minh kết quả, cần **xác nhận từ executor và các kiểm tra thực tế** theo semantics đích.

### 11.2. Không tin mọi callback một cách mù quáng

Một webhook `completed=true` từ vendor là bằng chứng vận hành cần đánh giá, không phải lý do bỏ kiểm tra hợp đồng, phạm vi, định danh tác vụ hoặc chữ ký/xác thực webhook. Đối với công việc tác động lớn, có thể cần đối soát bổ sung theo khả năng thực tế.

## 12. Mẫu bằng chứng thực thi tại một service

Một task có thể nhận đầu vào tối thiểu:

~~~json
{
  "task_id": "TASK-LEARNING-052",
  "privacy_request_id": "PRIV-241",
  "decision_id": "DEC-024",
  "target_service": "learning-service",
  "action": "ERASE_ELIGIBLE_ACTIVITY",
  "subject_ref": "learner-example-24",
  "scope_ref": "SCOPE-011",
  "idempotency_key": "PRIV-241:learning:erase:v1",
  "requested_at": "2026-11-30T03:45:00Z"
}
~~~

Executor không được tùy ý suy từ `ERASE_ELIGIBLE_ACTIVITY` rằng có thể xóa mọi dữ liệu giao dịch. `scope_ref` phải trỏ tới quyết định và danh sách dữ liệu đã được đánh giá; service còn phải kiểm tra quyền, thao tác và điều kiện xử lý.

Bản ghi kết quả có thể là:

~~~json
{
  "evidence_id": "EVID-LEARNING-004",
  "task_id": "TASK-LEARNING-052",
  "target_service": "learning-service",
  "action": "ERASE_ELIGIBLE_ACTIVITY",
  "result": "APPLIED",
  "execution_ref": "OP-712",
  "scope_ref": "SCOPE-011",
  "data_categories": [
    "eligible_learning_activity"
  ],
  "schema_version": "rights-execution.v2",
  "committed_at": "2026-11-30T03:46:02Z",
  "policy_version": "RIGHTS-POLICY-2026-11",
  "implementation_evidence_ref": "restricted-audit/OP-712",
  "processor_identity": "learning-service-rights-worker",
  "next_step": "verify_downstream_copies"
}
~~~

**Bằng chứng này chỉ nói:** service đã commit một hành động đối với phạm vi quy định. Nó **không tự chứng minh** cache, analytics và backup đã được xử lý. Trường `next_step` làm rõ cần đối soát thêm.

## 13. Bằng chứng cần nhất quán về thời gian và phiên bản

### 13.1. Những mốc thời gian phải phân biệt

| Trường | Mô tả |
| --- | --- |
| `received_at` | Lúc hệ thống tiếp nhận yêu cầu lần đầu qua kênh được quản lý |
| `classified_at` | Lúc phân loại yêu cầu và xác định quy trình |
| `verification_requested_at` | Lúc yêu cầu thông tin xác minh bổ sung khi thật sự cần |
| `verified_at` | Lúc xác minh hoàn tất |
| `decision_at` | Lúc quyết định về phạm vi và ngoại lệ được phê duyệt |
| `task_queued_at` | Lúc task được xếp hàng |
| `task_started_at` | Lúc executor bắt đầu |
| `task_committed_at` | Lúc kết quả ở đích được ghi bền |
| `vendor_acknowledged_at` | Lúc vendor xác nhận tiếp nhận/áp dụng theo loại thông điệp |
| `reconciled_at` | Lúc kết quả toàn phạm vi được đối soát |
| `responded_at` | Lúc phản hồi được gửi qua kênh phù hợp |
| `closed_at` | Lúc hồ sơ đóng theo quy trình và trạng thái đã xác định |

Nên lưu timestamp bằng UTC hoặc định dạng có timezone, ví dụ `2026-11-30T03:46:02Z`. Phân biệt **thời gian sự kiện xảy ra** với **thời gian bằng chứng được ingest** khi hệ thống phân tán có độ trễ.

### 13.2. Không tự lấy thời gian client làm bằng chứng tin cậy duy nhất

Thiết bị có thể offline hoặc đồng hồ sai. Với các mốc quan trọng, sử dụng thời gian server và cơ chế kiểm tra nguồn phù hợp. Nếu người dùng gửi yêu cầu qua email, lưu cả thời gian email nhận ở hệ thống do tổ chức kiểm soát và khi ticket được tạo để phát hiện độ trễ.

### 13.3. Không tự áp một SLA chung

Thời hạn xử lý và khả năng gia hạn phụ thuộc **loại quyền, quy định áp dụng, bối cảnh, mức độ phức tạp và điều kiện cụ thể**. Ví dụ GDPR Điều 12 có quy tắc về thời hạn phản hồi trong khuôn khổ của nó, nhưng không nên lấy một con số từ khu vực pháp lý này áp đặt cho mọi hệ thống tại Việt Nam.

Nếu quy định cho phép yêu cầu bổ sung hoặc gia hạn, hồ sơ cần ghi **quyết định hợp lệ, thông báo đã gửi và mốc hiệu lực**; không tự coi mọi lần gửi thư xác minh là được dừng đồng hồ pháp lý.

### 13.4. Phiên bản và tái lập bối cảnh

Bằng chứng nên liên kết với:

- Phiên bản privacy notice hoặc tài liệu mục đích có liên quan khi cần giải thích.
- Phiên bản quy tắc quyết định quyền/ngoại lệ.
- Phiên bản data map hoặc snapshot các đích xử lý đã biết tại thời điểm đó.
- Phiên bản schema và contract của executor.
- Phiên bản logic retention/xóa có hiệu lực.

Không sử dụng chính sách hiện tại để suy ngược rằng một quyết định nhiều tháng trước **đã dựa trên văn bản mới**.

## 14. Retry, idempotency và yêu cầu cập nhật đồng thời

Một task có thể được giao nhiều lần do timeout mạng hoặc lỗi broker. Nếu handler không idempotent, việc sửa dữ liệu có thể bị chạy lại với trạng thái lỗi, hoặc workflow lặp thông báo.

### 14.1. Giữ ngữ nghĩa “một yêu cầu nghiệp vụ”

- Tạo `task_id` ổn định cho công việc đã duyệt.
- Dùng `idempotency_key` theo request + đích + action + phiên bản scope.
- Ghi outcome của mỗi lần thử với `attempt_id`, không nhân thành nhiều kết quả hoàn tất.
- Dùng revision/optimistic locking khi hai yêu cầu quyền có thể ảnh hưởng cùng dữ liệu.
- Kiểm tra tác vụ trước khi replay nếu điều kiện xử lý đã thay đổi.
- Có owner chịu trách nhiệm với `FAILED_RETRYABLE`, `FAILED_PERMANENT` và DLQ.

### 14.2. Mã giả executor

~~~text
function executeRightsTask(task):
    requireServiceAuthentication()
    requireAuthorizedTaskCaller(task)
    requireValidApprovedDecision(task.decisionId)
    requireScopeMatchesTask(task.scopeRef, task.action)

    previous = lookupIdempotentOutcome(task.idempotencyKey)
    if previous exists:
        return previous

    within_transaction:
        selected = resolveEligibleRecords(task.scopeRef)
        outcome = applyActionAccordingToApprovedPolicy(selected, task.action)
        persistOutcome(task.taskId, outcome, serverTimeUTC())
        enqueueTaskResultForCoordinator(task.taskId, outcome)

    return outcome
~~~

Đây là **mã giả**, không bảo đảm an toàn hay đúng luật tự động. Triển khai thực cần kiểm tra tính nhất quán khi tác vụ đã thực hiện nhưng kết quả chưa tới coordinator; không chạy lại một hành động phá hủy nếu không hiểu hậu quả.

### 14.3. Hai yêu cầu có thể tương tác

Ví dụ người học gửi yêu cầu sửa email và đóng tài khoản cùng lúc. Đội phải xác định trạng thái nào áp dụng trước, dữ liệu nào còn hợp lệ và phản hồi thế nào. Không để hai workflow ghi đè kết quả hoặc dùng bản đồ dữ liệu đã lỗi thời.

## 15. Bên thứ ba và nhà xử lý: xác nhận gì là đủ?

Nếu dữ liệu đã được chia sẻ cho một nhà xử lý, việc nhận yêu cầu của người dùng thường dẫn tới một **workflow phụ thuộc bên ngoài**.

### 15.1. Ví dụ luồng đồng bộ vendor

~~~mermaid
sequenceDiagram
    participant P as Privacy Coordinator
    participant O as Outbox / Task Dispatcher
    participant V as Vendor API
    participant C as Vendor Callback / Check
    participant E as Evidence Store
    P->>O: Tạo task với phạm vi và request ID
    O->>V: Gửi yêu cầu theo hợp đồng
    V-->>O: ACCEPTED + vendor_request_id
    O->>E: Lưu bằng chứng đã gửi/được nhận
    V-->>C: Hoàn tất hoặc thông báo lỗi
    C->>C: Xác thực callback, khớp task và phạm vi
    C->>E: Ghi APPLIED / EXCEPTION / FAILED
    E-->>P: Kết quả để đối soát
    P->>P: Xem còn đích và nghĩa vụ mở không
~~~

Nếu vendor chỉ hỗ trợ email thủ công hoặc dashboard riêng, bằng chứng có thể là ticket chính thức, phản hồi được xác minh và bước kiểm tra kết quả phù hợp. Không nhất thiết phải có webhook, nhưng **không được biến sự im lặng hoặc HTTP 202 thành kết quả hoàn tất**.

### 15.2. Cần ghi gì với bên nhận?

- Bên nhận và vai trò xử lý tương ứng.
- Mục đích/phạm vi dữ liệu đã chuyển trước đó.
- `vendor_request_id` hoặc tham chiếu tương đương.
- Bằng chứng đã gửi và đích đã tiếp nhận.
- Nội dung yêu cầu hành động, thời hạn và điều kiện xử lý.
- Xác nhận **đã áp dụng**, **không áp dụng** hoặc **ngoại lệ**, với phạm vi rõ.
- Lỗi, retry, escalation, phần còn chờ và người chịu trách nhiệm.
- Việc nhà thầu phụ hoặc nơi lưu khác được xử lý thế nào theo hợp đồng và luật áp dụng.

Không gắn bản sao toàn bộ hồ sơ người dùng vào mọi ticket vendor nếu chỉ cần ID đối tượng đã được quản lý và chỉ dẫn có giới hạn.

## 16. Bằng chứng khi xử lý dữ liệu trên nhiều lớp lưu trữ

Kết quả phải phản ánh bản chất kỹ thuật của từng kho.

### 16.1. Database hoạt động

Có thể kiểm tra commit, đối tượng được xử lý và chính sách giữ. Không ghi nguyên các giá trị trước/sau chứa thông tin nhạy cảm vào log công khai chỉ để chứng minh. Với yêu cầu sửa, đôi khi cần bằng chứng về thay đổi mà không lưu cả dữ liệu cũ trong mọi hệ thống.

### 16.2. Cache và search index

Có thể xóa/sửa dữ liệu ở database nhưng vẫn trả kết quả cũ từ cache hoặc index. Ghi bằng chứng invalidation/reindex tương ứng; kiểm tra khả năng truy cập thực tế sau thời điểm hiệu lực khi phù hợp.

### 16.3. Event broker, retry và dead-letter queue

Message có thể chứa dữ liệu cá nhân hoặc tham chiếu dẫn tới dữ liệu. Ghi cách dừng xử lý, TTL, giới hạn truy cập và trạng thái message đang chờ. Nếu replay event cũ, phải không làm vô hiệu hóa yêu cầu dừng xử lý còn hiệu lực.

### 16.4. Warehouse và dữ liệu dẫn xuất

Nếu dữ liệu nguồn đã xóa nhưng dataset dẫn xuất vẫn gắn với `learner_id`, cần xác định quyền và cách xử lý của bản ghi dẫn xuất. Không tự gọi một bảng là “anonymous” chỉ vì dữ liệu đã được băm hoặc tên cột không phải email.

### 16.5. Log, audit và observability

Một số bản ghi có thể cần giữ theo mục đích riêng hoặc nghĩa vụ đã đánh giá. Hãy phân biệt log chứa dữ liệu cá nhân không cần thiết với **bằng chứng xử lý quyền** được phép lưu một cách có giới hạn. Retention phải được xác định cho từng nhóm.

### 16.6. Backup và restore

Không khẳng định mọi bản sao backup đã được xóa lập tức nếu điều đó không đúng. Thay vào đó, ghi:

1. Backup nằm ở đâu và chính sách thời hạn hợp lệ.
2. Dữ liệu backup được bảo vệ và không dùng cho mục đích khác thế nào.
3. Nếu phục hồi bản cũ, hệ thống sẽ **tái áp dụng yêu cầu xóa/hạn chế/rút lại đã có hiệu lực** như thế nào.
4. Các thử nghiệm restore có xác nhận không tái mở xử lý sai phạm vi hay không.
5. Ngoại lệ và giới hạn thực tế đã được đánh giá và giải thích thế nào.

Bằng chứng `backup_policy_applied` không giống bằng chứng “mọi byte đã biến mất”.

## 17. Evidence manifest: một trang tổng hợp không che mất nguồn

Để hỗ trợ kiểm toán, đội Privacy có thể tạo **evidence manifest**: một hồ sơ tổng hợp chỉ tham chiếu đến bằng chứng chuyên biệt, không sao chép toàn bộ dữ liệu cá nhân.

~~~yaml
evidence_manifest:
  request_id: PRIV-EXAMPLE-241
  subject_ref: learner-example-24
  request_type: erasure
  received_at: "2026-11-30T03:15:00Z"

  verification:
    result: verified
    evidence_ref: RESTRICTED-VERIFY-01

  decision:
    decision_id: DEC-EXAMPLE-024
    result: partially_approved
    decision_evidence_ref: RESTRICTED-DEC-01

  execution:
    - task_id: TASK-ACCOUNT-01
      target: account_service
      action: ERASE_APPROVED_FIELDS
      status: VERIFIED
      evidence_ref: RESTRICTED-EVID-01
    - task_id: TASK-LEARNING-02
      target: learning_service
      action: ERASE_ELIGIBLE_ACTIVITY
      status: VERIFIED
      evidence_ref: RESTRICTED-EVID-02
    - task_id: TASK-ANALYTICS-03
      target: analytics_warehouse
      action: ASSESS_AND_ERASE_LINKABLE_DERIVED_DATA
      status: IN_PROGRESS
      evidence_ref: RESTRICTED-EVID-03
    - task_id: TASK-VENDOR-04
      target: external_processor
      action: REQUEST_APPLICABLE_ACTION
      status: AWAITING_VENDOR_CONFIRMATION
      evidence_ref: RESTRICTED-EVID-04

  reconciliation:
    status: INCOMPLETE
    unresolved_tasks:
      - TASK-ANALYTICS-03
      - TASK-VENDOR-04

  response:
    status: PENDING_FINAL_REVIEW
    response_ref: null

  retention:
    policy_ref: APPROVED_RIGHTS_RECORD_POLICY_REQUIRED
    owner: privacy_operations
~~~

**Kết luận từ manifest:** chưa được ghi “đã xử lý xong toàn bộ”. Các trạng thái đang chờ có thể dẫn đến yêu cầu cập nhật hoặc phản hồi theo nghĩa vụ trong thời hạn áp dụng, nhưng không thể biến chúng thành `VERIFIED` chỉ để đóng ticket.

### 17.1. Vì sao dùng tham chiếu thay vì đính kèm mọi chứng cứ?

- Giảm việc sao chép hồ sơ cá nhân vào nhiều bảng.
- Có thể đặt quyền đọc riêng cho bằng chứng xác minh danh tính, quyết định, log kỹ thuật và phản hồi.
- Hỗ trợ kiểm soát thời hạn lưu theo mục đích của từng loại dữ liệu.
- Tránh đưa tệp nhạy cảm qua webhook hoặc dashboard.
- Cho phép audit có thẩm quyền kiểm tra chi tiết mà không cấp quyền cho mọi nhân viên support.

**Tham chiếu phải hợp lệ**: một `evidence_ref` trỏ tới tệp đã bị xóa theo retention không thể được xem là bằng chứng còn có thể kiểm tra, trừ khi hồ sơ đã thiết kế cách xác nhận thích hợp từ đầu.

## 18. Tính toàn vẹn, tính xác thực và tính đầy đủ của bằng chứng

Lưu được event không đồng nghĩa event đó đáng tin. Đánh giá ít nhất các đặc tính sau:

### 18.1. Nguồn ghi đáng tin

- Bằng chứng nào được ghi bởi backend/server hoặc executor đã xác thực?
- Event có thể bị client tự khai sai hay không?
- Caller có quyền thực hiện đúng task hay không?
- Webhook vendor có được xác thực và nối đúng `vendor_request_id` không?
- Đơn vị nào có quyền sửa, xóa hoặc phê duyệt record?

### 18.2. Tính toàn vẹn và khả năng phát hiện sửa đổi

Có thể dùng quyền ghi giới hạn, tách nhiệm vụ, audit thay đổi, chữ ký số hoặc hàm băm cho tài liệu và cơ chế lưu có kiểm soát khi phù hợp.

Nhưng:

- Hash **không chứng minh nội dung ban đầu đúng sự thật**.
- Chữ ký **không chứng minh service đã hoàn tất** nếu bản ghi chỉ là `REQUEST_ACCEPTED`.
- “Append-only” không đồng nghĩa phải giữ dữ liệu cá nhân vĩnh viễn; vẫn cần retention và cơ chế hết hạn phù hợp.
- Nếu bằng chứng có thể được cập nhật do sửa lỗi, cần lưu lịch sử **ai sửa, vì sao, phiên bản nào** theo cách không che dấu vết thay đổi quan trọng.

### 18.3. Tính đầy đủ theo phạm vi

Đối soát một manifest với danh sách hệ thống đã biết là cần thiết, nhưng còn phải có cách phát hiện **hệ thống chưa được đưa vào danh sách**: consumer mới, export CSV, hệ thống thử nghiệm, vendor mới hoặc log ghi payload.

Bằng chứng đủ tốt là bằng chứng **phù hợp với phạm vi đã được kiểm tra và các kiểm soát liên quan**, không phải lời khẳng định tuyệt đối rằng không có dữ liệu ở bất kỳ nơi nào khác.

## 19. Privacy by Design cho kho bằng chứng

Hồ sơ xử lý yêu cầu bản thân nó cũng là **dữ liệu cá nhân**. Nó cho biết người dùng đã hỏi gì, rút lại lựa chọn nào, có tranh chấp hay yêu cầu liên quan tới dữ liệu nhạy cảm hay không.

### 19.1. Tách lớp thông tin

| Lớp | Dữ liệu | Quyền truy cập nên xem xét |
| --- | --- | --- |
| **Dashboard vận hành** | Request ID, loại quyền, trạng thái, owner, mốc hạn | Người điều phối được giao nhiệm vụ; không xem nội dung cá nhân nếu không cần |
| **Thông tin chủ thể** | Tham chiếu tài khoản, cách liên hệ, tư cách đại diện | Nhóm Privacy/Identity có nhiệm vụ xác minh và phản hồi |
| **Bản ghi quyết định** | Phân tích phạm vi, ngoại lệ và lý do phù hợp | Người ra quyết định và nhóm pháp lý/privacy liên quan |
| **Bằng chứng service** | Task ID, operation ID, kết quả, schema, metadata | Executor, auditor và người đối soát cần thiết |
| **Tài liệu xác minh nhạy cảm** | Tệp, giấy tờ chỉ khi thật sự cần | Kênh lưu riêng, quyền rất hẹp, hạn lưu thích hợp |
| **Nội dung phản hồi** | Kết luận đã duyệt và lịch sử gửi | Nhóm được giao xử lý và kênh phát hành đã kiểm tra |

### 19.2. Những thông tin không nên đưa vào audit log phổ thông

- Mật khẩu, token, mã OTP và secret.
- Ảnh giấy tờ định danh, dữ liệu sức khỏe hoặc nội dung yêu cầu riêng tư không cần thiết.
- Bản sao toàn bộ tiến độ học, lịch sử thanh toán hoặc email cá nhân.
- Dữ liệu của người thứ ba vô tình xuất hiện trong file export.
- URL có token truy cập tệp hoặc đường dẫn tải hồ sơ không có hạn.
- Kết quả mô hình hoặc ghi chú nhạy cảm không cần để xác minh task.

Đừng ghi đầy đủ request body vào APM chỉ vì cần debug API rights request. Nên thiết kế schema log cho phép trường phù hợp, kiểm tra dữ liệu nhạy cảm và hạn quyền truy cập.

### 19.3. Thời hạn lưu bằng chứng

Lưu bằng chứng đủ để giải trình theo nghĩa vụ và mục đích đã xác định; thời hạn có thể phụ thuộc loại yêu cầu, tranh chấp, nghĩa vụ pháp lý hoặc quy tắc khác. Không tự áp dụng một mốc cố định cho mọi khu vực hoặc **giữ mãi vì “audit không được xóa”**.

Một số tệp xác minh có thể cần được xóa sớm hơn bản ghi kết luận; bản ghi kết luận có thể giữ metadata tối thiểu mà không cần ảnh giấy tờ. Retention cần xét cả DB, object storage, support tool, log và backup.

## 20. Bằng chứng khi phản hồi người yêu cầu

Một phản hồi tốt phải **đúng phạm vi và đúng mức chắc chắn**.

### 20.1. Những thông tin cần cân nhắc

- Yêu cầu đã được tiếp nhận khi nào và theo kênh nào.
- Quyền nào đã được xem xét và phạm vi nào áp dụng.
- Kết quả đã thực hiện: truy cập, sửa, xóa, hạn chế, ngừng một mục đích hoặc cung cấp thông tin.
- Phần không thực hiện được và căn cứ/ngoại lệ giải thích ở mức phù hợp.
- Những tác vụ chưa hoàn tất, nếu cần cập nhật hoặc giải quyết theo nghĩa vụ thực tế.
- Cách liên hệ lại, yêu cầu giải thích thêm hoặc khiếu nại theo quy định áp dụng.
- Kênh truy cập kết quả an toàn, đặc biệt nếu cung cấp file dữ liệu cá nhân.

### 20.2. Ví dụ ba cách trả lời

**Chưa đủ:** “Chúng tôi đã xóa hết dữ liệu của bạn”.

Vấn đề: nếu chỉ xóa DB chính, câu này không phản ánh warehouse, vendor và ngoại lệ giữ lại.

**Đúng phạm vi hơn trong trường hợp hoàn tất một phần:**

> “Chúng tôi đã hoàn tất việc xử lý các dữ liệu thuộc phạm vi được chấp thuận trong hệ thống tài khoản và tiến độ học. Việc xác minh kết quả ở kho phân tích và nhà cung cấp liên quan đang được tiếp tục theo quy trình. Chúng tôi sẽ cung cấp thông tin về phần còn lại theo thời hạn áp dụng.”

**Khi có kết quả đã được xác minh đầy đủ trong phạm vi:**

> “Chúng tôi đã hoàn tất các tác vụ thuộc phạm vi yêu cầu được chấp thuận và đã đối soát kết quả với các hệ thống liên quan theo quy trình. Những dữ liệu còn được giữ theo căn cứ hoặc nghĩa vụ áp dụng, nếu có, được giải thích riêng trong phần kết quả.”

Những câu trên là ví dụ cách diễn đạt, không phải phản hồi pháp lý sẵn dùng. Nội dung thực tế phải dựa trên quyết định, kết quả và ngoại lệ đã xác minh.

### 20.3. Bằng chứng gửi phản hồi khác bằng chứng được đọc

`email_sent_at` chứng minh hệ thống đã cố gửi hoặc gửi thành công theo semantics dịch vụ. `provider_accepted` không tự chứng minh người nhận đã đọc. Với tài liệu cá nhân, có thể dùng cổng tải qua phiên xác thực và thời hạn link, đồng thời lưu kết quả cung cấp trong phạm vi cần thiết.

## 21. Kiểm thử quy trình ghi bằng chứng

Đừng chỉ kiểm tra “nhấn Complete → ticket chuyển màu xanh”. Cần có test cho đường đúng và đường sai.

| Tình huống | Kiểm tra cần có |
| --- | --- |
| Người dùng gửi yêu cầu nhưng ticket system lỗi | Không báo đã nhận khi chưa có bản ghi; có phương án khôi phục và phát hiện thất lạc. |
| Yêu cầu công khai không cần xác minh | Không bắt nộp ảnh giấy tờ không cần thiết. |
| Yêu cầu export dữ liệu cá nhân | Có xác minh tư cách, lọc đúng người và giao kết quả qua kênh phù hợp. |
| Quyết định xóa một phần | Có phạm vi, ngoại lệ, lý do và chủ sở hữu; task không xóa vượt phạm vi. |
| Executor trả `ACCEPTED` | Coordinator không tự đổi thành `VERIFIED`. |
| Event gửi trùng do retry | Cùng task xử lý idempotent, không tạo kết quả giả hoặc sai thứ tự. |
| Consumer nhận task nhưng không commit | Không báo hoàn tất; có retry/escalation và bằng chứng lỗi. |
| Warehouse chậm hơn Account DB | Manifest và phản hồi thể hiện trạng thái khác nhau của từng đích. |
| Vendor trả HTTP 202 rồi không gửi callback | Tác vụ còn chờ, có đối soát và owner theo dõi. |
| Search index còn dữ liệu sau khi DB xóa | Phát hiện chênh lệch và thực hiện tác vụ bổ sung. |
| Backup cũ được restore | Không tái sử dụng dữ liệu đã xóa/hạn chế trái với trạng thái còn hiệu lực. |
| Yêu cầu withdrawal | Bằng chứng ngừng xử lý theo mục đích, không tự nhận đã xóa mọi bản ghi. |
| Người dùng có hai yêu cầu đồng thời | Không ghi đè phạm vi và kết quả; có quan hệ và thứ tự phù hợp. |
| Export chứa dữ liệu của người khác | Kiểm tra lọc và quyền, không gửi; ghi sự cố theo quy trình. |
| Audit bị truy cập sai quyền | Chặn, ghi sự kiện an ninh phù hợp và đánh giá dữ liệu bị lộ. |
| Evidence quá hạn retention | Xóa/hạn chế theo chính sách, không biến hồ sơ thành kho vô hạn. |

### 21.1. Kiểm tra tính nhất quán giữa bằng chứng và trạng thái

Có thể đặt bất biến:

~~~text
if request.status == COMPLETED:
    assert all mandatory tasks are VERIFIED or have approved exceptions
    assert reconciliation.status == PASSED
    assert final response content matches verified outcomes

if task.status == VERIFIED:
    assert evidence_ref exists
    assert evidence refers to same task, action, scope and target
    assert verification method/result is recorded

if vendor.status == ACCEPTED:
    assert vendor is not silently treated as APPLIED

if request.status == CLOSED_WITH_OPEN_DEPENDENCY:
    assert owner, next_action and notification obligation are recorded
~~~

Các điều kiện là mã giả quản trị; cần định nghĩa các trạng thái theo workflow thật. Không nên dùng `CLOSED_WITH_OPEN_DEPENDENCY` để né thời hạn hoặc quyền của cá nhân; nếu còn nghĩa vụ phải xử lý, vẫn cần theo dõi và hành động phù hợp.

## 22. Chỉ số đánh giá hệ thống bằng chứng

Những chỉ số hữu ích gồm:

| Chỉ số | Mục tiêu | Cảnh báo |
| --- | --- | --- |
| Tỷ lệ yêu cầu có `received_at` và `request_id` đáng tin | Tránh mất yêu cầu đầu vào | Không chỉ đếm ticket tạo từ UI. |
| Tỷ lệ quyết định có phạm vi, căn cứ và owner | Tránh quyết định khó giải trình | Không tự kết luận hợp pháp nếu chỉ có trường dữ liệu. |
| Tỷ lệ task có bằng chứng kết quả đúng semantics | Tránh `DONE` giả | Kiểm tra ref tới nguồn thực và đúng task. |
| Số task `AWAITING_VENDOR_CONFIRMATION` | Kiểm soát phụ thuộc ngoài | Không gộp với task đã hoàn tất. |
| Số yêu cầu vượt hạn xử lý áp dụng | Phát hiện nghĩa vụ bị chậm | Hạn tùy quyền và luật; không đặt một ngưỡng chung. |
| Số yêu cầu đóng khi còn task bắt buộc mở | Phát hiện lỗi đối soát | Phân tích nguyên nhân và sửa workflow. |
| Tỷ lệ restore test giữ đúng trạng thái quyền | Không làm sống lại xử lý trái phạm vi | Cần thực hành trên dữ liệu kiểm thử phù hợp. |
| Số bằng chứng/tệp nhạy cảm quá thời hạn giữ | Kiểm soát bề mặt rủi ro | Không giữ vô hạn vì lý do “audit”. |
| Số lần phản hồi phải đính chính | Đánh giá chất lượng thông tin với người dùng | Không dùng để phạt người báo cáo lỗi trung thực. |

Dashboard giám sát nên tổng hợp theo trạng thái, loại quyền, service và thời hạn, hạn chế hiển thị tên/email hoặc nội dung yêu cầu của từng người cho nhóm không có nhiệm vụ.

## 23. Khi nào cần PIA/DPIA cho hệ thống bằng chứng?

Việc thu thập thêm metadata, ảnh giấy tờ, bản export, số định danh hoặc ghi nhiều bản sao để “chứng minh” có thể làm tăng rủi ro với cá nhân. Nên xem xét đánh giá tác động khi:

- Triển khai hệ thống ticket/privacy evidence tập trung chứa dữ liệu nhạy cảm của nhiều dịch vụ.
- Kết hợp danh tính, lịch sử truy cập, thiết bị và quyền dữ liệu để theo dõi hành vi.
- Dùng AI để phân loại yêu cầu, tóm tắt hồ sơ hoặc hỗ trợ ra quyết định mà có dữ liệu nhạy cảm.
- Gửi tài liệu xác minh, hồ sơ người dùng hoặc chứng cứ sang vendor hay vùng xử lý mới.
- Áp dụng kho log bất biến không có chính sách kết thúc lưu giữ phù hợp.
- Sử dụng dữ liệu hồ sơ quyền để đánh giá người dùng/nhân viên cho mục đích khác.
- Thiết kế xử lý yêu cầu của trẻ em hoặc nhóm người cần bảo vệ đặc biệt.
- Tạo hệ thống truy cập rộng cho toàn tổ chức vào lịch sử tranh chấp và khiếu nại cá nhân.

### Bảng rủi ro minh họa

| Nguy cơ | Hệ quả | Biện pháp cần cân nhắc |
| --- | --- | --- |
| Lưu ảnh giấy tờ trong mọi ticket | Tăng khả năng lộ dữ liệu nhạy cảm, tạo rào cản thực hiện quyền | Xác minh theo rủi ro, lưu kết quả thay vì bản sao khi phù hợp. |
| Ticket `DONE` khi vendor chỉ trả `ACCEPTED` | Phản hồi sai, tiếp tục xử lý chưa được kiểm soát | Trạng thái rõ semantics, chờ xác nhận thực thi. |
| Một hệ thống lưu mọi request body | Kho hồ sơ nhạy cảm, nhiều người có thể truy cập | Metadata tối thiểu, kho riêng, phân quyền và retention. |
| Bản ghi quyết định không có version | Khó chứng minh đã áp dụng quy tắc nào tại thời điểm xử lý | Gắn policy, scope và timestamp có nguồn tin cậy. |
| Xóa DB chính nhưng không xử lý index | Dữ liệu vẫn có thể tìm thấy | Data map, task theo đích, kiểm thử kết quả. |
| Phục hồi backup làm sống lại dữ liệu | Yêu cầu xóa/hạn chế bị đảo ngược | Replay/đối soát quyền sau restore, kiểm thử. |
| Vendor không xác thực callback | Kẻ giả có thể đánh dấu task hoàn tất | Xác thực nguồn, khớp ID, bảo vệ toàn vẹn. |

**PIA/DPIA** giúp đánh giá tính cần thiết, tương xứng và tác động; việc có bắt buộc hay không tùy luật áp dụng và hoạt động cụ thể. Hồ sơ bằng chứng **không thay thế** việc tổ chức xác định đúng quyền, căn cứ và nghĩa vụ pháp lý.

## 24. Tình huống xuyên suốt: yêu cầu sửa và xóa dữ liệu học tập

**Bối cảnh giả định:** nền tảng `LearningHub` có Account Service, Learning Service, Recommendation Service, Analytics Warehouse, Notification Service, nhà cung cấp email và backup. Người học N gửi hai yêu cầu cùng một tuần:

- **REQ-1:** sửa một kết quả hoàn thành khóa học bị ghi sai.
- **REQ-2:** xóa hồ sơ gợi ý cá nhân hóa và dừng dùng tiến độ cho mục đích đó, trong phạm vi quyền áp dụng.

### 24.1. Thiết kế có vấn đề

- Support ghi “Đã nhận và xử lý” ngay khi tạo ticket.
- Kỹ sư sửa trường `completed=true` ở Learning DB, nhưng cache chứng chỉ chưa được invalidated.
- Recommendation Service đã ngừng nhận event mới nhưng vẫn sử dụng profile cũ trong cache.
- Analytics Warehouse có dữ liệu dẫn xuất còn gắn N, chưa rõ thuộc phạm vi yêu cầu nào.
- Vendor email chỉ nhận yêu cầu dừng thông báo, không có xác nhận đã áp dụng.
- Không có tài liệu nào nối REQ-1, REQ-2 tới các commit, thay đổi quyền và phản hồi.

### 24.2. Phương án có bằng chứng

**Bước 1 — Tách hai quyết định:** tạo `decision_id` riêng cho sửa kết quả và cho dừng/xử lý hồ sơ gợi ý. Cần phân loại đúng quyền/căn cứ cho REQ-2: dừng xử lý theo consent, yêu cầu xóa hoặc quyền khác có thể cùng liên quan nhưng không tự đồng nhất.

**Bước 2 — Xác minh và phạm vi:** chỉ dùng tham chiếu tài khoản đã xác minh. Đối chiếu nguồn tiến độ, schema dẫn xuất và chính sách lưu giữ. Không đưa điểm số và email vào mọi event audit.

**Bước 3 — Task cho REQ-1:** Learning Service sửa dữ liệu trong phạm vi được duyệt và trả `COMMITTED`; cấp thêm task invalidation cache hoặc tái tạo chứng chỉ cần đồng bộ.

**Bước 4 — Task cho REQ-2:** cập nhật lựa chọn/giới hạn mục đích có hiệu lực, chặn xử lý mới ở Recommendation Service, xử lý profile còn liên kết với N, xem Analytics và vendor nếu thuộc phạm vi.

**Bước 5 — Đối soát:** không coi việc “có task” là “đã hoàn tất”. Với vendor, ghi `ACCEPTED` khác `APPLIED`; với backup, ghi chính sách restore và giới hạn sử dụng thay vì tuyên bố xóa ngay mọi bản sao.

**Bước 6 — Phản hồi:** người học nhận giải thích về kết quả sửa, dữ liệu đã xóa/hạn chế, phần còn phải xác minh và những ngoại lệ giữ lại có căn cứ phù hợp.

### 24.3. Bảng điều phối giả định

| Task | Yêu cầu | Đích | Kết quả tại thời điểm kiểm tra |
| --- | --- | --- | --- |
| `T1` | REQ-1 | Learning DB | `VERIFIED` — đã sửa nguồn |
| `T2` | REQ-1 | Certificate Cache | `IN_PROGRESS` — chưa thể nói mọi nơi đã hiển thị đúng |
| `T3` | REQ-2 | Preference Service | `VERIFIED` — đã ghi trạng thái dừng theo mục đích |
| `T4` | REQ-2 | Recommendation Store | `VERIFIED` — dữ liệu đủ điều kiện đã được xử lý |
| `T5` | REQ-2 | Analytics Warehouse | `REVIEW_REQUIRED` — cần xác định dữ liệu dẫn xuất thuộc phạm vi |
| `T6` | REQ-2 | Email Vendor | `AWAITING_VENDOR_CONFIRMATION` |
| `T7` | REQ-2 | Backup | `CONTROLLED_BY_APPROVED_POLICY` — có điều kiện restore cần được kiểm tra |

Từ bảng trên:

- REQ-1 **chưa thể** được mô tả là mọi giao diện đã cập nhật chính xác nếu `T2` còn mở.
- REQ-2 đã có một số kết quả, nhưng `T5/T6` chưa đủ chứng cứ để khẳng định mọi tác vụ trong phạm vi đã hoàn tất.
- Một phản hồi có thể trình bày chính xác kết quả đã đạt, việc còn chờ và kế hoạch xử lý theo nghĩa vụ và thời hạn; không bịa kết quả để làm đẹp dashboard.

### 24.4. Câu hỏi tự luyện

1. Tại sao `T1=VERIFIED` không chứng minh `T2` cũng đã hoàn tất?
2. Khi nào `HTTP 202 Accepted` của vendor đủ cho kết luận và khi nào không đủ?
3. Những trường nào nên có trong bằng chứng xóa/sửa ở một service?
4. Vì sao không nên gửi toàn bộ ticket kèm giấy tờ tới mọi executor?
5. Với một kết quả dẫn xuất trong warehouse, cần kiểm tra gì về khả năng liên kết lại N?
6. Khi người dùng rút lại consent, làm sao phân biệt dừng xử lý mới với xóa dữ liệu cũ?
7. Nếu restore backup cũ sau khi xóa, cần bằng chứng nào để bảo đảm không làm mất hiệu lực yêu cầu?
8. Thế nào là một phản hồi trung thực khi còn task chưa được xác minh?
9. Nếu một luật áp dụng đặt thời hạn cho loại quyền này, hồ sơ cần theo dõi những mốc nào?
10. Khi nào việc tạo thêm bằng chứng có thể gây ra rủi ro privacy lớn hơn giá trị chứng minh?

### Gợi ý trả lời

- Mỗi task có **đích, hành động, kết quả và nguồn chứng cứ** riêng.
- Một phản hồi từ vendor phải được đọc theo **ngữ nghĩa hợp đồng/API**; “đã nhận” chưa có nghĩa “đã xử lý”.
- Bằng chứng cần phạm vi, kết quả commit, ID tác vụ, timestamp, policy và evidence reference, không cần nguyên mọi giá trị cá nhân.
- Dữ liệu dẫn xuất có thể vẫn là dữ liệu cá nhân nếu liên kết được với N.
- Withdrawal và erasure là các luồng nghĩa vụ có liên quan nhưng không đồng nhất.
- Restore cần đối soát yêu cầu quyền có hiệu lực sau mốc snapshot.
- Phản hồi cần nói **đã làm gì và chưa biết gì**, không che giấu phần chưa hoàn tất.

## 25. Checklist triển khai ghi nhận bằng chứng xử lý yêu cầu

### Tiếp nhận và đánh giá

- [ ] Có kênh chính thức để người dùng gửi yêu cầu quyền dữ liệu.
- [ ] Mỗi yêu cầu có ID, thời gian tiếp nhận đáng tin, kênh và loại yêu cầu.
- [ ] Xác minh tư cách theo mức rủi ro, không thu thập giấy tờ quá mức.
- [ ] Có bản ghi phạm vi, căn cứ, ngoại lệ, người chịu trách nhiệm và quyết định.
- [ ] Các thời hạn/điều kiện phản hồi được xác định theo quyền và luật áp dụng.

### Thực thi và đối soát

- [ ] Có data map bao gồm service, dữ liệu dẫn xuất, cache, log, backup và nhà xử lý.
- [ ] Mỗi đích cần xử lý có `task_id`, action, owner, scope và trạng thái rõ nghĩa.
- [ ] Phân biệt `QUEUED`, `ACCEPTED`, `APPLIED`, `VERIFIED` và các trạng thái lỗi.
- [ ] Không đóng thành công khi task bắt buộc còn chờ mà không có quyết định/biện pháp hợp lệ.
- [ ] Có cơ chế idempotency, retry, chống trùng và xử lý thứ tự tác vụ.
- [ ] Bằng chứng của vendor khớp đúng yêu cầu và thể hiện mức hoàn tất thực tế.
- [ ] Backup/restore có quy tắc không làm sống lại xử lý hoặc dữ liệu đã được xử lý theo quyền có hiệu lực.

### Bằng chứng và bảo vệ dữ liệu

- [ ] Bản ghi bằng chứng chứa metadata tối thiểu, tránh lưu payload cá nhân khi không cần.
- [ ] Có `evidence_ref` trỏ tới nguồn được bảo vệ và có thể kiểm chứng.
- [ ] Quyền truy cập được tách theo intake, quyết định, executor, audit và phản hồi.
- [ ] Có kiểm soát tính toàn vẹn, quyền sửa và lịch sử thay đổi khi cần.
- [ ] Có retention và xóa/ẩn danh phù hợp cho ticket, tài liệu xác minh, log, audit và bản sao.
- [ ] Không dùng dữ liệu yêu cầu quyền cho tiếp thị hoặc phân tích mục đích mới khi chưa có điều kiện phù hợp.

### Phản hồi và cải tiến

- [ ] Nội dung phản hồi phản ánh chính xác phạm vi đã xác minh, phần còn mở và ngoại lệ áp dụng.
- [ ] Kênh gửi kết quả đảm bảo đúng người nhận và không lộ dữ liệu người khác.
- [ ] Các đích chưa xác nhận có owner, kế hoạch theo dõi và escalation.
- [ ] Có test tình huống thất bại, retry, vendor, cache và restore.
- [ ] Theo dõi tỷ lệ đóng sai, bằng chứng thiếu, task chậm và hồ sơ quá hạn giữ.
- [ ] Đã đánh giá PIA/DPIA khi mô hình bằng chứng tạo rủi ro cao hoặc thuộc trường hợp bắt buộc theo luật áp dụng.

## Tài liệu tham khảo định hướng

- **GDPR — Regulation (EU) 2016/679:** [Văn bản chính thức](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/), đặc biệt các điều về minh bạch, quyền của chủ thể dữ liệu, trách nhiệm và chứng minh tuân thủ khi áp dụng.
- **European Data Protection Board (EDPB):** [Hướng dẫn về quyền truy cập theo GDPR](https://www.edpb.europa.eu/our-work-tools/our-documents/guidelines/guidelines-012022-data-subject-rights-right-access_en) để tham khảo cách hiểu và đáp ứng một loại yêu cầu cụ thể trong phạm vi GDPR.
- **Việt Nam:** Luật Bảo vệ dữ liệu cá nhân số **91/2025/QH15**, cùng quy định chi tiết và pháp luật liên quan có hiệu lực tại thời điểm xử lý. Cần đối chiếu điều kiện thực hiện từng quyền, nghĩa vụ và ngoại lệ theo phạm vi áp dụng thực tế.

Các nguồn chỉ mang tính định hướng học tập. Không có một **thời hạn phản hồi, cấu trúc evidence hoặc cơ chế xóa backup** cố định áp dụng chung cho mọi quyền, mọi dịch vụ và mọi khu vực pháp lý.

## Ghi nhớ

**Ghi nhận bằng chứng xử lý yêu cầu là xây dựng chuỗi giải trình có thể kiểm chứng từ lúc nhận yêu cầu đến kết quả thực tế.** Cần nối **yêu cầu → xác minh → phạm vi/quyết định → tác vụ từng đích → kết quả/ngoại lệ → đối soát → phản hồi**, với ID và thời điểm đáng tin. Phải phân biệt rõ **đã tiếp nhận, đã gửi, bên nhận đã chấp nhận, đã commit và đã xác minh**; không biến trạng thái ticket thành bằng chứng thay cho hoạt động thực thi. Privacy by Design đòi bằng chứng **vừa đủ, được phân quyền, có tính toàn vẹn, giới hạn thời hạn và không bị tái sử dụng ngoài mục đích**, để tổ chức vừa thực hiện đúng quyền của cá nhân vừa có thể giải thích trung thực những gì đã làm.
