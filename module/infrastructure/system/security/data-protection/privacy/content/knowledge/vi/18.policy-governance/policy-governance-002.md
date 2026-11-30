# Quy tắc sử dụng dữ liệu

> **Chương:** Quản trị chính sách  
> **Phạm vi:** Xây dựng và vận hành quy tắc sử dụng dữ liệu cá nhân theo mục đích, nhóm dữ liệu, quyền truy cập, bên nhận và vòng đời. Bài học liên kết quản trị chính sách với Privacy by Design, Privacy by Default, giới hạn mục đích, tối thiểu hóa, minh bạch, đồng ý và lựa chọn, quyền của chủ thể, lưu giữ, xóa, chia sẻ và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **quy tắc sử dụng dữ liệu (data use rules)** là gì, phân biệt chính sách (policy), tiêu chuẩn (standard), thủ tục (procedure), quyết định phê duyệt và kiểm soát kỹ thuật (control).
2. Phân tích một hoạt động sử dụng dữ liệu bằng bộ câu hỏi: **ai**, **dữ liệu nào**, **mục đích gì**, **điều kiện nào**, **tại đâu**, **bao lâu**, **chia sẻ với ai** và **người có dữ liệu có quyền gì**.
3. Phân loại việc sử dụng thành **được phép trong phạm vi đã duyệt**, **chỉ được phép sau khi đáp ứng điều kiện**, **không được phép** hoặc **cần rà soát thêm**, tránh công thức đơn giản “có quyền đọc DB là được dùng”.
4. Thiết kế quy tắc cho dữ liệu thu thập trực tiếp, dữ liệu suy luận, dữ liệu tổng hợp, analytics, AI, nhà cung cấp, dữ liệu nhạy cảm, dữ liệu trẻ em và dữ liệu thu từ bên khác.
5. Kết nối quy tắc với processing register, purpose-to-field map, data catalog, sharing register, retention schedule, privacy notice và consent/preference khi áp dụng.
6. Thiết lập RACI, quy trình xem xét ngoại lệ, thay đổi mục đích, phiên bản chính sách, kiểm chứng và xử lý vi phạm.
7. Thực hành mô tả chính sách bằng YAML, SQL và các lớp Java/Spring Boot minh họa theo nguyên tắc **deny-by-default cho hoạt động chưa được phê duyệt** mà không làm tê liệt các hoạt động có căn cứ độc lập.
8. Đề xuất kiểm thử và bằng chứng cho thấy quy tắc **được thi hành trong hệ thống thật**, không chỉ được ký trên giấy.

## 1. Vì sao cần quy tắc sử dụng dữ liệu?

Một nền tảng học tập có thể thu email để gửi thông tin tài khoản, lưu tiến độ để giúp học viên tiếp tục học, tạo log để bảo vệ hệ thống, dùng analytics để đo hiệu quả nội dung và hợp tác với bên gửi thư.

Một kỹ sư có quyền truy cập database có thể dễ dàng chạy:

```sql
SELECT *
FROM learner_profile
JOIN learning_progress USING (learner_id);
```

Nhưng **khả năng thực hiện truy vấn không đồng nghĩa quyền sử dụng dữ liệu cho bất cứ mục đích nào**. Dùng dữ liệu tiến độ để hỗ trợ học viên có thể khác hoàn toàn với xuất lịch sử học tập cho doanh nghiệp quảng cáo hoặc dùng làm đầu vào huấn luyện mô hình bên ngoài.

Quy tắc sử dụng dữ liệu trả lời những vấn đề mà phân quyền kỹ thuật đơn thuần không giải quyết:

- Người có quyền truy cập **được dùng dữ liệu vì mục đích nào**?
- Một trường được thu cho giao dịch có thể tái sử dụng cho tiếp thị hay không?
- Dữ liệu định danh có cần cho thống kê khi chỉ dùng số lượng?
- Khi nào được chuyển dữ liệu sang đối tác, và đối tác được sử dụng tiếp đến đâu?
- Bản sao trong log, cache, backup, kho phân tích có cùng quy tắc hay có giới hạn riêng?
- Một yêu cầu mới chưa có quy tắc thì ai ra quyết định, ai kiểm chứng và ai có quyền dừng?
- Nếu chủ thể rút lại lựa chọn hoặc thực hiện quyền, hoạt động nào phải ngừng?

**Định nghĩa thực hành:** Quy tắc sử dụng dữ liệu là tập các điều kiện, giới hạn và trách nhiệm được tổ chức xác lập để quyết định **cách một dữ liệu được phép thu thập, truy cập, kết hợp, phân tích, chia sẻ, lưu giữ, sử dụng tiếp và xử lý cuối vòng đời** trong những hoạt động và bối cảnh cụ thể.

Quy tắc có thể đến từ luật, hợp đồng, cam kết đã công bố, quyết định nội bộ hoặc các biện pháp kiểm soát. **Chính sách nội bộ không tự tạo căn cứ pháp lý cho một hoạt động** nếu pháp luật yêu cầu điều kiện khác.

### 1.1. Ví dụ đối chiếu nhanh

| Hành động | Có thể là sử dụng hợp lệ khi… | Dấu hiệu cần chặn hoặc rà soát |
| --- | --- | --- |
| Gửi email xác nhận bài học | Email phục vụ tài khoản/dịch vụ đã được đánh giá, đúng recipient và dữ liệu cần | Kèm danh sách học viên khác hoặc dùng nội dung quảng cáo ngoài phạm vi |
| Tạo báo cáo số học viên hoàn thành bài | Báo cáo đáp ứng nhu cầu thực và chỉ dùng trường cần | Xuất cả email, địa chỉ, lịch sử cá nhân khi chỉ cần số tổng |
| Nhân viên hỗ trợ mở hồ sơ | Có ticket hợp lệ, được phân công và chỉ xem trường cần | Tò mò mở hồ sơ người nổi tiếng, người quen hoặc không có nhiệm vụ |
| Dùng lịch sử học tập huấn luyện AI | Có mục đích, căn cứ, thông báo, quyền, vendor và đánh giá rủi ro phù hợp | Tự lấy mọi dữ liệu vì có sẵn trong warehouse |
| Gửi danh sách cho đối tác | Recipient, role, contract, purpose, fields và các điều kiện đã review | Chia sẻ cho bên không có trong danh mục hoặc dùng tiếp không kiểm soát |
| Giữ log để điều tra | Trường và thời hạn phù hợp, truy cập giới hạn | Log toàn bộ request chứa giấy tờ, token và giữ mãi mãi |

## 2. Phân biệt policy, standard, procedure và control

Một quy tắc “Không được chia sẻ dữ liệu không cần thiết” là một định hướng, nhưng chưa đủ để kỹ sư biết **những trường nào** không được chia sẻ.

| Lớp quản trị | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Policy – Chính sách** | Tổ chức cam kết/nghiêm cấm điều gì? Ai chịu trách nhiệm? | Chỉ xử lý dữ liệu theo mục đích cụ thể, có cơ sở và phạm vi đã duyệt |
| **Standard – Tiêu chuẩn** | Tiêu chí bắt buộc hoặc chuẩn kiểm soát là gì? | Mỗi sharing activity cần purpose ID, recipient ID, field allowlist, retention reference |
| **Procedure – Thủ tục** | Ai làm bước gì, ở thời điểm nào? | Request thay vendor → Data Owner đánh giá → Privacy/Legal review → kiểm thử → phê duyệt |
| **Control – Kiểm soát** | Hệ thống/người dùng thực thi ra sao? | DTO, object authorization, consent gate, time-bound access, retention job |
| **Record/Evidence – Bằng chứng** | Làm sao biết quy tắc đã hoạt động? | Test HTTP, bản đánh giá, log sự kiện tối thiểu, xác nhận xóa của đối tác |

**Mục tiêu:** có đường truy vết **policy → standard → procedure → control → evidence**.

Nếu tổ chức chỉ viết chính sách mà không có control, việc tuân thủ phụ thuộc trí nhớ từng người. Nếu chỉ có code mà không có quyết định policy, kỹ sư có thể vô tình “hardcode” một giả định sai về mục đích, quyền hoặc luật.

### 2.1. Chính sách không phải privacy notice

**Privacy notice** giải thích cho chủ thể về hoạt động xử lý và quyền của họ theo yêu cầu áp dụng. **Data use policy** thường là quy tắc quản trị nội bộ về việc ai được làm gì. Hai tài liệu phải nhất quán nhưng có độc giả và chức năng khác nhau.

Ví dụ policy có thể quy định “Nhà cung cấp gửi vé chỉ được nhận email và dữ liệu vé”. Notice nói với người đăng ký rằng email được dùng để gửi vé và thông tin về bên nhận được cung cấp theo quy định. Một văn bản không thể thay cho văn bản kia nếu nghĩa vụ khác nhau.

## 3. Tám chiều của một quyết định sử dụng dữ liệu

Trước khi cho một hoạt động đọc hoặc chuyển dữ liệu, nên xác định:

| Chiều | Câu hỏi | Ví dụ metadata |
| --- | --- | --- |
| **Chủ thể xử lý** | Người, service, nhóm, vendor nào sẽ sử dụng? | `principal`, `service_id`, `recipient_id` |
| **Mục đích** | Công việc cụ thể nào được thực hiện? | `deliver_ticket`, không phải `business` chung chung |
| **Dữ liệu** | Những trường hoặc tập dữ liệu nào? | `attendee_email`, `registration_ref` |
| **Hành động** | Đọc, sửa, phân tích, export, chia sẻ, xóa? | `read`, `send`, `aggregate` |
| **Điều kiện** | Căn cứ, lựa chọn, phạm vi quyền, nghĩa vụ nào? | `lawful_basis_review_ref`, `consent_scope` khi cần |
| **Phạm vi** | Bao nhiêu người, đơn, tenant, khoảng thời gian? | Một đăng ký được phép, không phải toàn bộ khách |
| **Người nhận/địa bàn** | Dữ liệu đi đâu, có được dùng tiếp? | Provider gửi vé đã duyệt, khu vực xử lý được xem xét |
| **Vòng đời** | Dữ liệu giữ, sửa, xóa và giải quyết quyền thế nào? | `retention_policy_ref`, `rights_workflow_ref` |

Không phải mọi công việc đều cần một bảng tám cột đầy đủ trong từng HTTP request. Các quyết định có thể lưu trong **policy catalog** và được tham chiếu khi kiểm tra. Nhưng một quy tắc thiếu hoàn toàn thông tin về purpose hoặc recipient thường khó giải trình.

### 3.1. Ví dụ một chính sách sử dụng đã được mô tả rõ

> “Ticket Service được dùng email của người đã đăng ký và mã đăng ký để gửi vé qua nhà cung cấp gửi thư được phê duyệt; chỉ các bản ghi thuộc sự kiện liên quan, trong khoảng thời gian hoạt động được quy định, với retention, thông báo và quyền chủ thể theo chính sách đã xác minh. Không dùng cùng dữ liệu cho bản tin quảng cáo nếu chưa có điều kiện độc lập phù hợp.”

Câu này có giới hạn rõ hơn nhiều so với “Team Event được truy cập dữ liệu khách hàng”.

## 4. Các mức quyết định: allowed, conditional, denied, review

Một chính sách thực tế có thể phân loại yêu cầu như sau:

| Quyết định | Ý nghĩa | Hành vi hệ thống |
| --- | --- | --- |
| **ALLOWED** | Hoạt động nằm trong phạm vi đã duyệt và đáp ứng điều kiện ở thời điểm sử dụng | Có thể tiếp tục sau authz, field limit và các control tương ứng |
| **CONDITIONAL** | Cần thêm bước thực tế, ví dụ consent hợp lệ hoặc approval đặc thù | Không thực thi trước khi điều kiện được xác minh |
| **DENIED** | Hoạt động bị cấm hoặc vượt giới hạn đã được xác định | Chặn, ghi lý do phù hợp, cung cấp quy trình yêu cầu mới |
| **REVIEW_REQUIRED** | Chưa rõ luật, mục đích, dữ liệu, bên nhận hoặc điều kiện | Không tự suy được phép; chuyển owner có thẩm quyền đánh giá |

**Không đánh đồng `REVIEW_REQUIRED` với hành vi vi phạm đã xảy ra.** Nó có nghĩa chưa đủ cơ sở để mở luồng mới. Tương tự, `ALLOWED` không có nghĩa bỏ các kiểm tra quyền theo đối tượng, giới hạn số bản ghi hoặc trạng thái quyền lựa chọn tại thời điểm thực thi.

### 4.1. Deny-by-default có phạm vi

Với **mục đích tùy chọn mới chưa được duyệt**, một default an toàn là **không bật**. Nhưng không dùng cùng logic để làm tắt bất kỳ hoạt động có căn cứ và nghĩa vụ độc lập, ví dụ dịch vụ thiết yếu hoặc cơ chế an ninh bắt buộc, khi một hệ thống preference tiếp thị bị lỗi.

Thiết kế đúng là **phân tách mục đích và policy gates**:

- Gate gửi vé giao dịch theo điều kiện đã đánh giá cho giao dịch.
- Gate bản tin theo căn cứ/lựa chọn của bản tin.
- Gate analytics tùy chọn theo căn cứ và điều kiện tương ứng.
- Gate an ninh/vận hành theo chính sách riêng, vẫn phải tối thiểu hóa.

## 5. Quy tắc sử dụng bắt đầu từ mục đích, không phải từ database

Một trong những lỗi phổ biến là dữ liệu đã được thu cho một mục đích, sau đó có nhóm khác dùng vì “đã có trong kho”.

**Giới hạn mục đích** đòi hoạt động xử lý có mục đích được xác định và được đánh giá trước, đồng thời việc sử dụng tiếp phải được xem xét theo những điều kiện thực sự áp dụng.

### 5.1. Purpose-to-field mapping

| Purpose ID | Field thực sự cần | Hành động | Consumer | Điều cần xem riêng |
| --- | --- | --- | --- | --- |
| `deliver_ticket` | `email`, `ticket_ref`, `event_id` | Gửi vé | Ticket Service, email provider | Thông tin bên nhận, giao dịch, retention |
| `sms_reminder_optional` | `phone`, `event_time` | Gửi SMS | Reminder Service | Lựa chọn và phạm vi, nhà cung cấp SMS |
| `newsletter_optional` | `email`, preference state | Gửi bản tin | Marketing Sender | Cơ sở xử lý, bằng chứng và rút lại khi áp dụng |
| `event_counting` | `event_id`, `day`, số lượng | Tổng hợp | Reporting | Có cần dữ liệu định danh không? |
| `security_monitoring` | Metadata sự kiện cần thiết | Phát hiện bất thường | Security Service | Giảm PII, truy cập và hạn lưu log |
| `student_progress` | `learner_id`, `lesson_id`, tiến độ | Hiển thị tiến độ | Learning Service | Quyền học viên/giáo viên đúng phạm vi |
| `public_leaderboard` | Chỉ dữ liệu tối thiểu nếu được duyệt | Công bố | Frontend | Tác động công khai, người nhỏ tuổi, lựa chọn và rủi ro |

**Cùng một field có thể xuất hiện ở nhiều purpose**, nhưng mỗi purpose phải có điều kiện và phạm vi riêng. `email` đã được thu hợp lệ để giao vé không tự động tạo quyền sử dụng nó cho quảng cáo.

### 5.2. Mục đích quá chung chung là rủi ro chính sách

Những mục đích như “tối ưu hóa mọi hoạt động”, “phát triển kinh doanh”, “đảm bảo chất lượng” có thể quá rộng để kiểm tra sự cần thiết của từng trường.

Thay vào đó:

- “Gửi vé sau khi người dùng đăng ký.”
- “Đếm số lượt hoàn thành bài học theo tuần để điều chỉnh nội dung.”
- “Phát hiện đăng nhập bất thường từ metadata bảo mật đã được duyệt.”
- “Gửi nhắc lịch SMS sau khi người dùng bật tính năng và đáp ứng điều kiện áp dụng.”

Mục đích đủ cụ thể giúp Data Owner quyết định **có cần field không**, Privacy Owner đánh giá **quyền và tác động**, Engineering triển khai **DTO/allowlist**, và QA kiểm tra **luồng thực tế**.

## 6. Quy tắc thu thập: chỉ yêu cầu dữ liệu khi có nhu cầu

**Privacy by Default** tác động trực tiếp tới data use rules: tài khoản mới, biểu mẫu mới và lần đầu bật chức năng không nên tự thu nhiều hơn những gì cần cho mục đích hiện tại.

### 6.1. Phân loại trường ở điểm thu

| Loại field | Ví dụ | Quy tắc |
| --- | --- | --- |
| **Cần cho chức năng đã chọn** | Email gửi vé điện tử trong kịch bản cần email | Thu khi điều kiện xử lý và thông báo phù hợp |
| **Chỉ cần khi phát sinh tính năng** | Phone khi bật SMS nhắc lịch | Không bắt nhập từ đầu; chỉ yêu cầu đúng thời điểm |
| **Tùy chọn có mục đích riêng** | Bản tin sự kiện | Không tự ghi nhận sự đồng ý nếu chưa có hành động/điều kiện hợp lệ |
| **Không có nhu cầu rõ ràng** | GPS liên tục cho vé điện tử | Loại khỏi form, SDK, backend và kho lưu |
| **Theo nghĩa vụ chuyên ngành** | Trường phải thu trong thủ tục có yêu cầu pháp luật | Xác minh đúng trường, giới hạn dùng tiếp và hạn lưu |

**Không phải mọi dữ liệu đều có thể bỏ**; nhưng dữ liệu bắt buộc cho mục đích này không được dùng tự do cho mục đích khác.

### 6.2. Thu theo nhu cầu (progressive collection)

Ví dụ chỉ yêu cầu địa chỉ giao nhận khi người dùng chọn vé bản cứng. Nếu họ chọn vé điện tử, không lưu địa chỉ nhà “để sau này tiện dùng”.

Biện pháp này giảm privacy risk ngay tại nguồn, hiệu quả hơn việc lưu mọi thứ rồi xây thêm workflow xóa phức tạp.

## 7. Quy tắc sử dụng nội bộ: quyền đọc không phải quyền tái sử dụng

Một nhân viên được quyền mở ticket hỗ trợ để giải quyết yêu cầu. Quyền đó không bao gồm việc dùng số điện thoại của khách cho mục đích cá nhân, xuất danh sách cho phòng ban khác hoặc đào tạo mô hình AI bên ngoài.

Một chính sách nội bộ nên quy định:

1. Chỉ truy cập dữ liệu khi có **nhiệm vụ thực tế** và phạm vi quyền phù hợp.
2. Không tự trích xuất/export/sao chép dữ liệu sang thiết bị hoặc dịch vụ chưa được phê duyệt.
3. Chỉ dùng dữ liệu cho purpose và hoạt động đã được đánh giá; mục đích mới cần review.
4. Không đưa dữ liệu cá nhân vào prompt, notebook, công cụ phân tích hoặc hệ thống AI nếu luồng đó chưa được đánh giá.
5. Không gửi dữ liệu cho người ngoài chỉ vì họ “thuộc cùng tập đoàn” hay “là đối tác thân thiết”.
6. Không truy cập hồ sơ người quen, người nổi tiếng hay đồng nghiệp vì tò mò.
7. Dữ liệu có độ nhạy cao phải có phân quyền, giám sát và hạn chế thêm khi cần.
8. Vi phạm, gửi nhầm, dữ liệu thừa hoặc quyền quá rộng phải được báo theo kênh quy định.

### 7.1. Least privilege và purpose-aware authorization

Quy tắc có thể cần kết hợp:

- **RBAC:** vai trò người dùng/service.
- **ABAC:** điều kiện tenant, bộ phận, trạng thái đơn, phân công nhiệm vụ, loại dữ liệu.
- **Object-level authorization:** quyền với chính hồ sơ/đơn hàng.
- **Field-level control:** chỉ cho xem trường cần theo tác vụ.
- **Purpose restriction:** service/nhân viên chỉ được làm hoạt động đã xác định.
- **Time-bound access:** quyền hết hạn khi nhiệm vụ hoặc phiên kết thúc.

Một tài khoản `ROLE_SUPPORT` vẫn không nên tự xem mọi ticket. Với hồ sơ nhạy cảm, có thể cần cấp quyền theo ticket được phân công và ghi nhận mục đích truy cập.

**Điểm quan trọng:** phân quyền trả lời “ai được xem” nhưng **không chứng minh mục đích hoặc căn cứ hợp lệ**. Vì vậy policy review và kiểm tra dòng xử lý vẫn cần.

## 8. Quy tắc tái sử dụng dữ liệu và mục đích mới

Một trong những điểm quyết định quan trọng nhất là **secondary use** — dùng dữ liệu cho mục đích khác với mục đích ban đầu.

Ví dụ:

- Email đăng ký vé → quảng cáo sự kiện khác.
- Tiến độ học → dự đoán người có nguy cơ bỏ học.
- Log bảo mật → phân tích hoạt động nhân viên.
- Dữ liệu đơn hàng → đào tạo chatbot.
- Hồ sơ hỗ trợ → tạo danh sách khách hàng “có khả năng mua”.
- Vị trí dùng tìm cửa hàng → lập lịch sử hành trình.

Không có một quy tắc chung rằng “dữ liệu đã có thì được dùng” hoặc “mọi mục đích thứ cấp đều phải xin lại consent”. Phải xác định **luật áp dụng, căn cứ, khả năng tương thích khi relevant, quyền chủ thể và điều kiện xử lý**.

### 8.1. Bảng quyết định sử dụng thứ cấp

| Câu hỏi | Thông tin phải có |
| --- | --- |
| Mục đích mới cụ thể là gì? | Không chỉ “AI” hoặc “analytics” |
| Mục đích ban đầu và kỳ vọng hợp lý là gì? | Privacy notice, hành trình thu, phạm vi xử lý thực |
| Dữ liệu nào cần cho mục đích mới? | Field-level mapping và phương án giảm dữ liệu |
| Có cơ sở/điều kiện nào áp dụng? | Legal/Privacy review có tham chiếu |
| Có tương thích hoặc được phép sử dụng tiếp theo luật không? | Phân tích theo khung pháp luật và bối cảnh cụ thể |
| Có loại dữ liệu đặc biệt hoặc nhóm dễ bị tổn thương không? | Điều kiện bổ sung và rủi ro liên quan |
| Có bên nhận hoặc địa bàn mới không? | Vai trò, data contract, onward transfer |
| Người dùng cần thông tin hoặc lựa chọn mới không? | Notice/version, preference, consent khi cần |
| Data retention và rights xử lý thế nào? | Lưu riêng, xóa, hạn chế hoặc phản đối |
| Phải PIA/DPIA hoặc đánh giá bổ sung không? | Screening theo luật/rủi ro áp dụng |

**Nếu chưa có kết luận**, để hoạt động ở trạng thái `REVIEW_REQUIRED`, không tự suy mục đích mới đã được bao phủ bởi chính sách cũ.

### 8.2. Thông tin đã được công khai không đương nhiên dùng được cho mọi việc

Dữ liệu có trên mạng xã hội, website hoặc hồ sơ công khai vẫn có thể là **dữ liệu cá nhân**. Việc thu hàng loạt, ghép danh tính, profiling và chia sẻ tiếp có thể tạo rủi ro đáng kể.

Không xem “đã public” hoặc “đã ẩn tên bằng UUID” là cơ sở miễn đánh giá mục đích, điều kiện, khả năng tái nhận diện và quyền theo pháp luật áp dụng.

## 9. Quy tắc với dữ liệu suy luận, điểm số và AI

Dữ liệu cá nhân không chỉ là thông tin người dùng trực tiếp nhập. Một mô hình có thể tạo:

- Điểm khả năng rời bỏ dịch vụ.
- Nhóm quan tâm đến sức khỏe hoặc tài chính.
- Dự đoán kết quả học tập.
- Phân khúc sở thích.
- Chỉ số nghi vấn gian lận.
- Embedding hoặc vector có khả năng liên kết với người cụ thể.

**Dữ liệu được suy ra hoặc biến đổi vẫn có thể là dữ liệu cá nhân.** Cần đánh giá khả năng nhận diện và liên kết theo bối cảnh, không chỉ xem có email hay số điện thoại trong schema.

### 9.1. Quy tắc riêng cho training/inference

| Hoạt động | Câu hỏi quản trị | Biện pháp thường cần xem |
| --- | --- | --- |
| Huấn luyện mô hình nội bộ | Dữ liệu có được dùng cho mục đích này không? | Purpose review, tối thiểu hóa, provenance, retention và quyền |
| Gửi prompt tới AI bên ngoài | Prompt có chứa PII, có quyền dùng tiếp/đào tạo không? | Vendor review, redaction, giới hạn lưu, vùng xử lý |
| Tạo hồ sơ suy luận | Suy luận có thể tác động mạnh đến cá nhân không? | Minh bạch, chất lượng, sai lệch, đường sửa/xem xét |
| Tự động ra quyết định | Quyết định có ảnh hưởng đáng kể và thuộc điều kiện pháp lý nào? | Human oversight khi cần, review luật, PIA/DPIA |
| Chia sẻ embedding | Có thể liên kết hoặc khôi phục thông tin không? | Đánh giá rủi ro tái nhận diện và truy cập |
| Dùng dữ liệu sản xuất để test mô hình | Có thể thay bằng tổng hợp/giả lập không? | Không tự xuất production data sang sandbox |

**Không hứa “đã ẩn danh” chỉ vì đã xóa cột tên**. ID bền vững, dấu thời gian, chuỗi tương tác hoặc vector vẫn có thể liên kết tới người thật.

### 9.2. Mẫu chính sách AI nội bộ

> “Không nhập dữ liệu cá nhân từ môi trường sản xuất vào công cụ mô hình/AI, kho notebook hoặc nhà cung cấp mới nếu chưa có processing activity được phê duyệt, data minimization và đánh giá vai trò, lưu giữ, bên nhận, bảo mật, minh bạch, quyền và rủi ro. Ưu tiên dữ liệu giả lập hoặc tổng hợp khi đủ cho mục đích.”

Câu mẫu là **định hướng nội bộ**; các nghĩa vụ pháp luật và ngoại lệ chuyên ngành phải được xác minh riêng. Nó cũng không cấm mọi hoạt động AI: mục tiêu là **quyết định có cơ sở và kiểm soát được**.

## 10. Quy tắc chia sẻ với bên nhận và nhà cung cấp

“Chia sẻ” có thể là gửi file, gọi API, cấp tài khoản truy cập, tải SDK, đồng bộ dữ liệu hoặc cho bên khác đọc từ xa. Tất cả đều cần đánh giá bản chất luồng xử lý.

### 10.1. Điều kiện tối thiểu cần xem

1. **Recipient thực tế** và vai trò pháp lý phù hợp theo hoạt động xử lý.
2. **Mục đích và căn cứ** cho hoạt động chia sẻ theo luật áp dụng.
3. **Field allowlist** và số bản ghi/đối tượng được phép truyền.
4. **Thời điểm/trigger** để chia sẻ, tránh đồng bộ dữ liệu không cần.
5. **Phạm vi sử dụng tiếp** và nhà thầu phụ (onward transfer).
6. **Địa bàn lưu/truy cập**, điều kiện chuyển dữ liệu khi áp dụng.
7. **Retention, deletion/return**, xử lý quyền và sự cố.
8. **Notice và lựa chọn** khi có nghĩa vụ hoặc điều kiện.
9. **Quyền kỹ thuật, bảo mật và audit** đủ để kiểm chứng.
10. **Owner, review date** và cơ chế đình chỉ khi điều kiện thay đổi.

Không suy vai trò pháp lý chỉ từ nhãn “vendor” hoặc “partner”. Bên xử lý theo chỉ dẫn, bên quyết định mục đích độc lập hay nhiều bên phối hợp ra quyết định có nghĩa vụ khác nhau theo luật áp dụng.

### 10.2. Phân biệt thông báo chia sẻ với quyền chia sẻ

Đã ghi trong privacy notice “có thể chia sẻ với bên thứ ba” không có nghĩa được gửi toàn bộ dữ liệu cho mọi bên. **Thông báo tạo sự minh bạch**, còn hoạt động chia sẻ phải có mục đích, căn cứ, giới hạn và điều kiện riêng.

Nếu thêm đối tác quảng cáo vào hệ thống chỉ bằng một dòng `recipient=all_partners`, đó không phải cơ chế governance.

### 10.3. Chia sẻ qua SDK có thể diễn ra trước API backend

SDK trong trình duyệt/mobile đôi khi gửi `device_id`, URL, email băm hoặc hành vi tới nhà cung cấp ngay khi trang tải. Vì vậy cần kiểm thử **network thật**, không chỉ tìm trong controller backend.

Nếu hoạt động cần sự đồng ý hoặc điều kiện lựa chọn tương ứng, việc truyền phải được chặn trước khi có trạng thái hợp lệ. Popup sau khi SDK đã gửi không sửa được thao tác cũ.

## 11. Quy tắc truy cập đặc biệt: break-glass và emergency use

Có những tình huống cần truy cập khẩn cấp để bảo vệ an toàn hoặc khôi phục dịch vụ. Nhưng không nên có một tài khoản “emergency” tồn tại mãi, không giám sát và xem mọi dữ liệu.

Một quy trình **break-glass** có thể gồm:

- Định nghĩa trường hợp được kích hoạt và căn cứ/điều kiện theo hệ thống và pháp luật.
- Người có quyền kích hoạt, phạm vi dữ liệu và thời gian ngắn nhất cần thiết.
- Xác thực mạnh, lý do và mã sự cố.
- Giám sát, cảnh báo và audit tối thiểu nhưng đủ giải trình.
- Tự động hết hạn hoặc thu hồi quyền.
- Rà soát độc lập sau sự kiện, xử lý truy cập sai.
- Phương án giữ hoạt động thiết yếu khi quyền thông thường chưa đủ.

**Break-glass là ngoại lệ vận hành được quản trị, không phải ngoại lệ pháp lý tổng quát** để bỏ qua giới hạn mục đích hay quyền chủ thể.

## 12. Quy tắc lưu giữ, archive, backup và xóa

Quy tắc sử dụng phải bao gồm **bao giờ dừng sử dụng**. Nếu chỉ quản lý “ai được đọc” mà không giới hạn tuổi dữ liệu, rủi ro tích lũy qua các bản sao.

| Vị trí | Quy tắc cần xác định | Ví dụ control |
| --- | --- | --- |
| Database nghiệp vụ | Mục đích nào còn cần bản ghi? Hạn hoặc tiêu chí nào? | Retention job, partition/disposition |
| Log/tracing/APM | Trường cần thiết, quyền xem, hạn lưu? | Masking, structured logs, retention TTL |
| Cache và search | Khi sửa/xóa thì bản sao cập nhật ra sao? | Cache invalidation, index update |
| Queue/retry/DLQ | Payload chứa PII được giữ lại bao lâu? | TTL, giảm payload, purge và dedupe |
| Warehouse/analytics | Dữ liệu có định danh, liên kết hoặc suy luận không? | Projection, aggregation, hạn truy cập |
| Archive | Điều kiện lưu giữ riêng hoặc legal hold? | Scope hẹp, rà soát, access restriction |
| Backup | Vòng đời và phục hồi ảnh hưởng quyền thế nào? | Backup expiry, replay deletion after restore |
| Vendor/subprocessor | Họ được giữ khi nào, xóa hoặc trả lại thế nào? | Hợp đồng, xác nhận và kiểm tra |
| Thiết bị/exports | Có bản sao ngoài hệ thống được quản trị không? | DLP, hạn tải, truy xuất/tự hủy khi phù hợp |

### 12.1. Không tự bịa thời hạn

Không có một con số “30 ngày cho mọi log” hoặc “5 năm cho mọi giao dịch” đúng trong mọi bối cảnh. Data Owner và Records/Legal cần xác định **mục đích, nghĩa vụ và thời hạn/tiêu chí**; Engineering mới triển khai chính xác.

### 12.2. Legal hold không phải giữ vô thời hạn

Nếu có nghĩa vụ bảo toàn chứng cứ hợp lệ, cần khoanh vùng dữ liệu/hồ sơ, xác định người có thẩm quyền và mốc rà soát. Hold của một chứng từ không tự cho phép giữ toàn bộ dữ liệu quảng cáo của cùng chủ thể.

### 12.3. Restore không được hồi sinh xử lý đã bị dừng

Khi phục hồi backup cũ, trạng thái xóa, hạn chế hoặc rút đồng ý có thể bị quay về quá khứ. Cần thiết kế **replay hoặc reconciliation** các quyết định đã có trước khi mở luồng tương ứng trở lại.

**Không nên báo “đã xóa hoàn toàn” chỉ sau khi xóa DB chính** nếu các hệ thống/đối tác còn phần nghĩa vụ chưa xử lý.

## 13. Quy tắc sử dụng gắn với quyền của chủ thể dữ liệu

Data use policy phải phản ánh cách chủ thể thực hiện quyền theo luật áp dụng, không chỉ các quyền của nhân viên dùng dữ liệu.

| Quyền hoặc yêu cầu | Điều policy phải hỗ trợ |
| --- | --- |
| Truy cập/thông tin | Biết dữ liệu ở hệ thống và bên nhận nào, cung cấp đúng người và bảo vệ dữ liệu của người khác |
| Sửa/đính chính | Có owner dữ liệu, nguồn, khả năng cập nhật bản sao và hạn chế dùng thông tin sai |
| Xóa | Mục đích, retention, ngoại lệ cụ thể, nhà cung cấp, queue, archive và backup |
| Hạn chế xử lý | Có khả năng dừng hoạt động thuộc phạm vi hạn chế, không chỉ gắn cờ trong UI |
| Phản đối | Xác định hoạt động và căn cứ nào chịu quyền phản đối theo luật |
| Rút đồng ý | Ngừng sử dụng tương lai trong phạm vi dựa vào sự đồng ý đã rút |
| Di chuyển dữ liệu | Export đúng phạm vi quyền và điều kiện, không dump toàn bộ nội bộ |
| Quyết định tự động | Cơ chế minh bạch, giải thích hoặc xem xét theo điều kiện áp dụng |

**Đừng mã hóa nghĩa vụ bằng một biến `allowAllRights=true` hoặc `denyAllRights=true`.** Mỗi quyền có điều kiện, giới hạn và ngoại lệ khác nhau theo luật, mục đích và loại dữ liệu.

### 13.1. Khi một mục đích bị dừng

Nếu người dùng rút consent bản tin, các tác vụ liên quan phải kiểm tra trạng thái hiện hành; không tiếp tục gửi vì queue đã chuẩn bị trước. Nhưng xử lý gửi vé hoặc lưu chứng từ có thể có điều kiện độc lập đã được đánh giá: **không tự tắt chúng chỉ vì bản tin bị rút**.

Quy tắc theo mục đích giúp hệ thống không xử lý quá mức và không ngừng sai những hoạt động bắt buộc.

## 14. Một chính sách dữ liệu cần những điều khoản gì?

Một **Data Use Policy** nội bộ tốt có thể được cấu trúc thành:

| Phần | Nội dung thiết yếu |
| --- | --- |
| Mục đích văn bản | Lý do ban hành, mục tiêu quản trị và người chịu trách nhiệm |
| Phạm vi | Hệ thống, nhân viên, nhà thầu, tổ chức con, loại dữ liệu và hoạt động áp dụng |
| Thuật ngữ | Dữ liệu cá nhân, hoạt động xử lý, data owner, privacy owner, purpose, recipient, exception |
| Nguyên tắc | Mục đích cụ thể, cần thiết, giới hạn, minh bạch, security, retention, quyền |
| Sử dụng cho phép | Phạm vi use case đã duyệt và điều kiện tương ứng |
| Sử dụng có điều kiện | Sharing, analytics, dữ liệu nhạy cảm, AI, truy cập khẩn cấp, mục đích mới |
| Sử dụng bị cấm | Truy cập vì tò mò, bán dữ liệu trái phạm vi, xuất PII không duyệt, bypass quyền |
| Cấp quyền và chia sẻ | Owner, approval, IAM, dữ liệu cho vendor và onward transfer |
| Bảo quản và xóa | Retention, legal hold, archive, vendor, backup/restore |
| Minh bạch và quyền | Notice, lựa chọn khi áp dụng, DSAR, xử lý yêu cầu và khiếu nại |
| Kiểm soát và đo lường | Technical gates, logging tối thiểu, evidence, tests |
| Ngoại lệ và escalation | Ai được đề xuất, thẩm quyền duyệt, thời hạn, điều kiện và review |
| Vi phạm và khắc phục | Kênh báo cáo, điều tra, tạm dừng, phối hợp ứng phó |
| Vòng đời chính sách | Version, effective date, owner, lịch review, thông báo sửa đổi |

**Không nên sao chép nguyên bảng này vào hợp đồng hoặc privacy notice**. Văn bản thực tế phải phù hợp tổ chức, luật áp dụng, ngành, quy mô và quy trình kỹ thuật.

### 14.1. Phân biệt ba loại quy tắc

**Bắt buộc:** “Chỉ cung cấp dữ liệu người dùng qua API sau khi xác thực, kiểm tra quyền theo tài nguyên và bảo đảm field đúng phạm vi.”

**Cấm:** “Không tải dữ liệu cá nhân sản xuất lên tài khoản công cụ AI hoặc kho dùng chung chưa được phê duyệt.”

**Có điều kiện:** “Có thể dùng dữ liệu chi tiết cho một phân tích mới khi mục đích, căn cứ, nhu cầu, retention, notice, quyền và rủi ro được xem xét theo quy trình.”

Các quy tắc phải có từ ngữ đủ chính xác để **kiểm thử**. “Luôn dùng dữ liệu có trách nhiệm” nghe tích cực nhưng khó phát hiện vi phạm nếu đứng một mình.

## 15. Mẫu chính sách sử dụng dữ liệu rút gọn

> **Mẫu giảng dạy – không phải chính sách pháp lý đã được phê duyệt.**
>
> **Phạm vi:** Áp dụng với nhân viên, dịch vụ và bên được ủy quyền xử lý dữ liệu thuộc hệ thống được tổ chức quản trị.
>
> **Quy tắc 1 – Mục đích:** Chỉ sử dụng dữ liệu cho những hoạt động và mục đích được xác định, có điều kiện xử lý và thẩm quyền phù hợp.
>
> **Quy tắc 2 – Tối thiểu hóa:** Chỉ thu, truy vấn, hiển thị, xuất và truyền những trường, bản ghi, mức chi tiết thực sự cần.
>
> **Quy tắc 3 – Truy cập:** Quyền theo công việc, tài nguyên và thời gian; không truy cập vì tò mò hoặc dùng cho lợi ích cá nhân.
>
> **Quy tắc 4 – Sử dụng thứ cấp:** Không tự tái sử dụng dữ liệu sang mục đích độc lập khi chưa đánh giá điều kiện, minh bạch, quyền và tác động.
>
> **Quy tắc 5 – Bên nhận:** Không chia sẻ sang đối tác/SDK/AI mới nếu chưa có owner, data contract, đánh giá và kiểm soát tương ứng.
>
> **Quy tắc 6 – Mục đích có lựa chọn:** Với hoạt động cần đồng ý hoặc lựa chọn theo luật, không xử lý khi trạng thái chưa đáp ứng điều kiện; thực thi rút lại trong phạm vi áp dụng.
>
> **Quy tắc 7 – Lưu và xóa:** Mỗi tập dữ liệu có retention/disposition phù hợp; ngoại lệ giữ phải được chứng minh, giới hạn và rà soát.
>
> **Quy tắc 8 – Quyền:** Các yêu cầu của chủ thể được xử lý đúng kênh, phạm vi và thời hạn theo luật; tránh từ chối toàn bộ khi chỉ một phần có ngoại lệ.
>
> **Quy tắc 9 – Bằng chứng:** Các control quan trọng phải có owner, kiểm thử và lịch rà soát.
>
> **Quy tắc 10 – Báo cáo:** Truy cập sai, chia sẻ ngoài phạm vi, sự cố và quy tắc thiếu rõ ràng phải được báo theo quy trình, không tự che giấu hoặc cấp quyền mở rộng.

Trong triển khai thật, từng quy tắc cần được liên kết tới **standard, thủ tục, tham chiếu luật/chính sách và chủ sở hữu**, đồng thời có cơ chế xử lý vi phạm công bằng, chính xác.

## 16. Architecture: quy tắc phải đi từ registry tới runtime

```mermaid
flowchart TD
    BIZ[Business / Data Owner đề xuất mục đích] --> REVIEW[Privacy & Legal đánh giá điều kiện]
    REVIEW --> REGISTER[Processing & Purpose Register]
    REGISTER --> POLICY[Policy Catalog: field, actor, recipient, retention]
    POLICY --> PDP[Policy Decision Point]
    APP[Frontend / API / Worker] --> PEP[Policy Enforcement Point]
    PEP --> PDP
    PDP -->|Permit + constraints| MIN[DTO/Projection/Field Allowlist]
    PDP -->|Deny/Review| BLOCK[Chặn hoặc chuyển quy trình duyệt]
    MIN --> DATA[(Data Store)]
    MIN --> VENDOR[Approved Recipient]
    PEP --> AUDIT[Minimal Decision Audit]
    DATA --> RET[Retention / Rights Workflow]
    REVIEW --> NOTICE[Privacy Notice / Choice Registry]
    NOTICE -.-> PDP
    AUDIT --> QA[Risk Review / QA / Evidence]
```

**Policy Decision Point (PDP)** là nơi đánh giá rule cho một yêu cầu; **Policy Enforcement Point (PEP)** là nơi chặn/thực hiện quyết định. Một API có thể dùng service riêng, middleware hoặc logic trong service; không bắt buộc dựng hệ thống lớn. Quan trọng là **không đặt toàn bộ kiểm soát ở frontend**, nơi client có thể tự thay request.

### 16.1. Bốn giới hạn của policy engine

1. Policy engine không tự biết một mục đích **hợp pháp** nếu không có quyết định và dữ liệu đầu vào đúng.
2. `ALLOW` không chứng minh người gọi có quyền truy cập **một hồ sơ cụ thể** nếu chưa kiểm tra object-level authorization.
3. Không nên giữ cache chính sách quá lâu cho hoạt động nhạy cảm, đặc biệt khi có rút consent hoặc hủy quyền.
4. Một exception trong code không thể tự sửa hậu quả nếu dữ liệu đã được gửi tới bên khác trước khi kiểm tra rule.

## 17. Metadata: biểu diễn chính sách dưới dạng YAML

Ví dụ dưới đây là **policy record minh họa chưa được phê duyệt**, để học cách tách mục đích và kiểm soát. Tên trường không phải chuẩn của một framework cụ thể.

```yaml
policy_id: data-use-event-ticket-v1
processing_activity_id: deliver_event_ticket
purpose_id: deliver_registered_ticket
status: DRAFT
accountable_processing_owner: event-product-owner
data_owner: event-registration-owner
privacy_owner: privacy-program-owner
technical_custodian: event-platform
data_subject_groups:
  - event_attendees
data_categories:
  - attendee_email
  - registration_reference
  - event_reference
permitted_operations:
  - read_for_ticket_delivery
  - send_ticket_email
permitted_actors:
  - ticket-service
permitted_recipients:
  - reviewed-ticket-email-provider
lawful_basis_review_ref: PENDING_LEGAL_CONFIRMATION
notice_ref: PENDING_PUBLISHED_NOTICE
consent_rule: evaluated-per-purpose
field_allowlist:
  - attendee_email
  - registration_reference
  - event_reference
record_scope: only_registered_event_and_authorized_subject
sharing_contract_ref: PENDING_VENDOR_REVIEW
retention_policy_ref: PENDING_RETENTION_APPROVAL
rights_workflow_ref: event-attendee-rights
risk_screening_ref: PENDING_SCREENING
effective_at: null
review_on:
  - purpose_changed
  - new_field
  - new_recipient
  - retention_changed
  - law_changed
```

**Ý nghĩa của `DRAFT`:** policy chưa được dùng để mở một hoạt động mới. Các `PENDING` chỉ ra bước cần hoàn tất, không được coi là kết quả. Trong production, phải kiểm soát người sửa/phê duyệt, phiên bản, mốc hiệu lực và nguồn tin cậy.

### 17.1. Quy tắc theo mục đích không nên trộn với một cờ chung

Một bản ghi `data_use_allowed=true` không chỉ ra **được làm gì**. Dữ liệu dùng giao vé có thể được phép trong `deliver_ticket` nhưng không được phép dùng để tạo quảng cáo khi thiếu các điều kiện tương ứng.

Một schema tốt cần nêu purpose, operations, actor, recipient, fields, scope và những gate có điều kiện khác.

## 18. PostgreSQL: schema quản trị policy và hoạt động

Ví dụ schema dành cho registry, không phải bản xây dựng đầy đủ của hệ thống phân quyền hay lưu trữ mọi chứng cứ pháp lý.

```sql
CREATE TABLE processing_activity (
    processing_activity_id TEXT PRIMARY KEY,
    purpose_id TEXT NOT NULL,
    business_owner TEXT NOT NULL,
    data_owner TEXT NOT NULL,
    privacy_owner TEXT NOT NULL,
    approval_state TEXT NOT NULL CHECK (
        approval_state IN ('DRAFT', 'UNDER_REVIEW',
                           'APPROVED', 'SUSPENDED', 'RETIRED')
    ),
    lawful_basis_review_ref TEXT,
    notice_ref TEXT,
    retention_policy_ref TEXT,
    approved_at TIMESTAMPTZ
);

CREATE TABLE data_use_rule (
    rule_id UUID PRIMARY KEY,
    processing_activity_id TEXT NOT NULL
        REFERENCES processing_activity(processing_activity_id),
    actor_id TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    recipient_id TEXT,
    data_field TEXT NOT NULL,
    rule_state TEXT NOT NULL CHECK (
        rule_state IN ('PERMIT', 'DENY', 'REVIEW_REQUIRED')
    ),
    version_number INTEGER NOT NULL,
    effective_from TIMESTAMPTZ,
    effective_until TIMESTAMPTZ
);

CREATE TABLE data_use_decision_event (
    event_id UUID PRIMARY KEY,
    processing_activity_id TEXT NOT NULL,
    actor_reference TEXT NOT NULL,
    operation_name TEXT NOT NULL,
    rule_version INTEGER,
    outcome TEXT NOT NULL,
    recorded_at TIMESTAMPTZ NOT NULL
);
```

Cần bổ sung tùy thực tế: index/unique constraint, ràng buộc version, tenant, quyền sửa và duyệt, lịch sử thay đổi, dữ liệu recipient/field theo cấu trúc, retention của audit, kiểm tra hiệu lực và bảo vệ các giá trị tham chiếu. **Audit metadata vẫn có thể là dữ liệu cá nhân** nếu có thể liên kết với người, nên không giữ vô hạn.

### 18.1. Truy vấn tìm hoạt động được đánh dấu phê duyệt nhưng thiếu hồ sơ

```sql
SELECT processing_activity_id, purpose_id,
       business_owner, data_owner, privacy_owner
FROM processing_activity
WHERE approval_state = 'APPROVED'
  AND (
      lawful_basis_review_ref IS NULL
      OR notice_ref IS NULL
      OR retention_policy_ref IS NULL
      OR approved_at IS NULL
  );
```

Truy vấn là **kiểm tra metadata**, không tự kết luận hoạt động vi phạm pháp luật. Một số hoạt động có nghĩa vụ thông tin khác nhau; registry thực tế cần hỗ trợ lựa chọn **không áp dụng có giải trình**, thay vì bắt mọi trường hợp có một loại notice y hệt.

### 18.2. Truy vấn tìm rule đã hết hiệu lực nhưng còn được xem là đang hoạt động

```sql
SELECT rule_id, processing_activity_id,
       actor_id, operation_name, effective_until
FROM data_use_rule
WHERE rule_state = 'PERMIT'
  AND effective_until IS NOT NULL
  AND effective_until <= CURRENT_TIMESTAMP;
```

Khi policy hết hạn, hệ thống cần **không sử dụng rule cũ để mở hành động mới**. Thời gian đã ghi ở registry không có hiệu lực nếu runtime không thực sự kiểm tra.

## 19. Java/Spring Boot: policy decision là bước chặn có ngữ cảnh

Ví dụ dưới đây sử dụng Java 17 và Spring Boot để mô tả **lát cắt kiến trúc**, không phải ứng dụng production biên dịch độc lập. Những repository/adapter phải được hệ thống thật định nghĩa.

### 19.1. Quyết định và request

```java
import java.util.Set;

public enum DataUseDecision {
    PERMIT, DENY, REVIEW_REQUIRED
}

public record DataUseRequest(
    String processingActivityId,
    String actorId,
    String operation,
    String recipientId,
    String resourceReference,
    Set<String> requestedFields
) {}

public record DataUseResult(
    DataUseDecision decision,
    Set<String> permittedFields,
    String policyVersion,
    String reasonCode
) {}
```

**Tránh đưa toàn bộ hồ sơ cá nhân vào decision request**. Thông thường chỉ cần metadata, danh tính đã xác thực, resource reference và field yêu cầu; chính reference cũng có thể là dữ liệu cá nhân, cần bảo vệ.

### 19.2. Policy Service chỉ permit khi hoạt động còn được duyệt

```java
import java.util.Set;
import org.springframework.stereotype.Service;

@Service
public class DataUsePolicyService {
    private final ApprovedPolicyRepository policies;
    private final AuthorizedResourceChecker resources;

    public DataUsePolicyService(
            ApprovedPolicyRepository policies,
            AuthorizedResourceChecker resources) {
        this.policies = policies;
        this.resources = resources;
    }

    public DataUseResult evaluate(DataUseRequest request) {
        var policy = policies.findCurrentlyApproved(
                request.processingActivityId())
            .orElse(null);

        if (policy == null) {
            return new DataUseResult(
                DataUseDecision.REVIEW_REQUIRED,
                Set.of(), "none", "NO_APPROVED_POLICY");
        }

        if (!policy.actorAllowed(request.actorId())
                || !policy.operationAllowed(request.operation())
                || !policy.recipientAllowed(request.recipientId())) {
            return new DataUseResult(
                DataUseDecision.DENY,
                Set.of(), policy.version(), "ACTOR_OPERATION_OR_RECIPIENT");
        }

        if (!resources.isAuthorized(
                request.actorId(), request.resourceReference(),
                request.operation())) {
            return new DataUseResult(
                DataUseDecision.DENY,
                Set.of(), policy.version(), "RESOURCE_NOT_AUTHORIZED");
        }

        if (!policy.allowedFields().containsAll(
                request.requestedFields())) {
            return new DataUseResult(
                DataUseDecision.DENY,
                Set.of(), policy.version(), "FIELD_OUT_OF_SCOPE");
        }

        return new DataUseResult(
            DataUseDecision.PERMIT,
            request.requestedFields(),
            policy.version(), "APPROVED_SCOPE");
    }
}
```

`ApprovedPolicyRepository`, `AuthorizedResourceChecker` và đối tượng `policy` là giao diện/kiểu **giả định**. Trong production, cần bổ sung:

- `actorId` lấy từ danh tính service hoặc session đáng tin cậy, không tin do client gửi.
- Phê duyệt policy theo purpose, căn cứ, role, loại dữ liệu, phiên bản và hiệu lực.
- Kiểm tra tenant, object, ownership, trạng thái tài nguyên, tần suất, số hàng, phạm vi thời gian.
- Kiểm tra **consent/preference hiệu lực tại thời điểm xử lý** nếu hoạt động phụ thuộc điều kiện đó.
- Giới hạn trường tại query/DTO/serializer, không chỉ kết luận `PERMIT` rồi trả entity đầy đủ.
- Tránh cache hoặc retry dùng một quyết định cũ khi quyền đã bị thu hồi.
- Xử lý `REVIEW_REQUIRED` như **không permit**, cho phép quy trình review nhưng không tự chạy.
- Không coi service đánh giá chính sách là nguồn quyết định luật: Legal/Privacy phải cung cấp đánh giá phù hợp.

### 19.3. Enforcement ngay ở endpoint

```java
import java.util.Set;
import java.util.UUID;
import org.springframework.web.bind.annotation.*;

@RestController
@RequestMapping("/api/me/registrations")
public class RegistrationController {
    private final RegistrationService service;
    private final DataUsePolicyService policyService;

    public RegistrationController(
            RegistrationService service,
            DataUsePolicyService policyService) {
        this.service = service;
        this.policyService = policyService;
    }

    @GetMapping("/{registrationId}/summary")
    public RegistrationSummaryResponse summary(
            @PathVariable UUID registrationId,
            @CurrentActor AuthenticatedActor actor) {
        var decision = policyService.evaluate(new DataUseRequest(
            "read_own_registration",
            actor.serviceOrUserId(),
            "READ",
            null,
            registrationId.toString(),
            Set.of("registrationId", "eventTitle", "status")
        ));

        if (decision.decision() != DataUseDecision.PERMIT) {
            throw new DataUseForbiddenException();
        }
        return service.readAuthorizedSummary(actor, registrationId);
    }
}
```

Các annotation/kiểu `@CurrentActor`, `AuthenticatedActor`, `DataUseForbiddenException`, `RegistrationService`, `RegistrationSummaryResponse` là ví dụ **thành phần ứng dụng tự định nghĩa**.

**Điểm quan trọng:** service thực tế vẫn phải lọc bản ghi theo người dùng/tenant và dùng DTO chỉ chứa trường đã duyệt. Không trả hồ sơ của người khác chỉ vì policy cho phép loại thao tác `READ` nói chung.

## 20. Consent và preference không phải “một cờ boolean dùng mọi nơi”

Có những hoạt động dựa trên sự đồng ý và những hoạt động có căn cứ độc lập theo luật áp dụng. Quy tắc sử dụng phải phân biệt chúng.

Ví dụ:

- `deliver_ticket`: hoạt động giao vé theo mục đích và căn cứ đã đánh giá.
- `newsletter_optional`: hoạt động bản tin với điều kiện lựa chọn/căn cứ riêng.
- `security_detection`: hoạt động bảo vệ hệ thống trong phạm vi riêng.
- `share_public_profile`: công khai thông tin chỉ khi điều kiện cụ thể đáp ứng.

### 20.1. Trạng thái mặc định phù hợp

Nếu hoạt động thực sự cần consent, `NOT_ASKED`, `PENDING`, `DENIED`, `WITHDRAWN` hoặc `INVALID` không phải `GRANTED`.

**Lỗi nghiêm trọng:**

```java
// Sai cho mục đích cần consent: không có record lại coi là true.
boolean allowed = consentRecord == null || consentRecord.isGranted();
```

**Tư duy phù hợp hơn:**

```java
// Chỉ là lát cắt. Phải kiểm tra scope/version/evidence
// và các điều kiện bổ sung theo luật, không chỉ boolean.
boolean allowed = consentRecord != null
        && consentRecord.isCurrentlyValidFor(purposeId, subjectId);
```

Không dùng ví dụ này để buộc mọi hoạt động xử lý phải có consent; hoạt động có cơ sở riêng phải có policy gate riêng. Việc ghi nhận người dùng xem privacy notice không tự chứng minh họ đã đồng ý.

### 20.2. Sau khi rút lại

Worker gửi quảng cáo phải kiểm tra trạng thái đủ mới trước khi gửi. Việc người dùng đã rút trên web nhưng provider email vẫn có danh sách cũ là khoảng trống thực thi, không chỉ lỗi giao diện.

Quy tắc nên xác định **thời điểm ngừng, các hệ thống phải đồng bộ, bên nhận liên quan và bằng chứng kiểm chứng**, theo quyền và điều kiện áp dụng.

## 21. Đưa data use rules vào CI/CD và data contracts

Các quy tắc theo purpose và field có thể được đưa vào kiểm thử để phát hiện thay đổi vô ý.

### 21.1. DTO allowlist

```java
import java.util.UUID;

public record TicketDeliveryPayload(
    UUID registrationReference,
    String attendeeEmail,
    String eventTitle
) {}
```

DTO minh họa tránh tự động gửi `phone`, `dateOfBirth`, `internalNotes` hoặc `riskScore` có thể xuất hiện trên entity nội bộ. Cần thêm **authorization theo đối tượng** và mapping từ nguồn được phép.

### 21.2. JUnit test schema payload

```java
import static org.junit.jupiter.api.Assertions.assertEquals;
import com.fasterxml.jackson.databind.ObjectMapper;
import java.util.HashSet;
import java.util.Set;
import java.util.UUID;
import org.junit.jupiter.api.Test;

class TicketDeliveryPayloadTest {
    @Test
    void exportsOnlyApprovedFields() throws Exception {
        var payload = new TicketDeliveryPayload(
            UUID.fromString("11111111-1111-4111-8111-111111111111"),
            "example@example.test",
            "Workshop A"
        );

        var mapper = new ObjectMapper();
        var root = mapper.readTree(
            mapper.writeValueAsString(payload));
        Set<String> fields = new HashSet<>();
        root.fieldNames().forEachRemaining(fields::add);

        assertEquals(
            Set.of("registrationReference", "attendeeEmail", "eventTitle"),
            fields);
    }
}
```

Test chứng minh **cấu trúc ba trường**, không chứng minh ba trường đó được luật cho phép, cần thiết hay người gọi có quyền. Phải kết hợp với policy review, integration test và request từ người không có quyền.

### 21.3. Test policy decision

```java
// Pseudocode kiểm thử: repository và resource checker giả lập.
@Test
void unknownPurposeMustNotBePermitted() {
    DataUseResult result = service.evaluate(new DataUseRequest(
        "new_unapproved_advertising",
        "analytics-worker",
        "EXPORT",
        "new-ad-provider",
        "dataset-ref",
        Set.of("email", "deviceId")
    ));

    assertNotEquals(DataUseDecision.PERMIT, result.decision());
}
```

Đây là **mẫu test minh họa**; muốn chạy thực tế cần khởi tạo `service` với mock/fake repository và resource checker. Khi viết production test, còn cần kiểm tra rule hết hạn, thay vendor, thiếu condition, consent bị rút, multi-tenant, bulk export, SDK và replay.

### 21.4. Test quan sát mạng và log

Một kịch bản E2E nên kiểm tra:

1. Mở app chưa có lựa chọn cho mục đích tùy chọn.
2. Chặn/quan sát SDK và outbound request.
3. Bật lựa chọn hợp lệ, xem chỉ dữ liệu và recipient được phép mới xuất hiện.
4. Rút lựa chọn, thử job đã xếp hàng.
5. Thay một field/entity và kiểm tra payload không tự mở rộng.
6. Thử truy cập chéo tài khoản hoặc tenant.
7. Kiểm tra log, APM, DLQ và cache không nhân bản payload ngoài phạm vi.
8. Kiểm tra xử lý xóa và hành vi sau backup restore.

**Không dùng dữ liệu cá nhân thật không cần thiết để test**; nên dùng dữ liệu giả lập và hệ thống vendor mock.

## 22. Quản lý ngoại lệ: cần nhưng không thể tùy tiện

Quy tắc sử dụng dữ liệu có thể cần ngoại lệ vận hành hoặc quyết định theo hoàn cảnh; ví dụ cần mở quyền tạm thời để điều tra sự cố hoặc bổ sung dữ liệu cho một mục đích được phép.

Nhưng **ngoại lệ chính sách nội bộ không phải ngoại lệ pháp lý**. Tổ chức không thể phê duyệt bằng email để bỏ qua căn cứ xử lý hoặc quyền chủ thể khi luật bắt buộc.

### 22.1. Quy trình exception review

```mermaid
flowchart TD
    REQ[Yêu cầu ngoại lệ hoặc sử dụng mới] --> SCOPE[Xác định actor, field, purpose, scope và thời hạn]
    SCOPE --> DO[Data Owner xác nhận nhu cầu, phương án ít dữ liệu]
    DO --> PRIV[Privacy/Legal đánh giá điều kiện, quyền, rủi ro]
    PRIV --> CAN{Có thể đáp ứng luật và giảm rủi ro?}
    CAN -->|Không| DENY[Từ chối hoặc thiết kế lại]
    CAN -->|Có điều kiện| CTRL[Chốt giới hạn, control, owner và evidence]
    CTRL --> APPROVE[Cấp được ủy quyền ra quyết định]
    APPROVE --> TTL[Thi hành trong scope, có thời hạn và audit]
    TTL --> REVIEW[Rà soát, thu hồi, cập nhật policy khi cần]
```

### 22.2. Trường phải có trong exception record

| Trường | Vì sao cần? |
| --- | --- |
| Requester/processing owner | Ai đề xuất và chịu trách nhiệm nghiệp vụ |
| Mục đích mới hoặc đặc thù | Không chỉ “urgent” |
| Loại dữ liệu và người bị ảnh hưởng | Xác định phạm vi tác động |
| Rule nào cần ngoại lệ | Tránh yêu cầu mơ hồ |
| Căn cứ và điều kiện được xác minh | Không dùng văn bản nội bộ thay luật |
| Phương án giảm dữ liệu đã thử | Chứng minh tính cần |
| Risk/PIA/DPIA review | Đánh giá hậu quả cho cá nhân |
| Decision authority | Người có thẩm quyền, tránh tự ký |
| Start/end và revocation | Không tạo ngoại lệ vô thời hạn |
| Evidence và review trigger | Kiểm tra hiệu lực thực tế |
| Response/notice khi cần | Người có dữ liệu được giải thích theo nghĩa vụ |

### 22.3. Không cho exception phá hỏng default

Một trường hợp export khẩn cấp **không nên biến thành tài khoản vĩnh viễn có quyền xuất mọi dữ liệu**. Cấp quyền theo thời gian, đối tượng và phạm vi; tự thu hồi; kiểm tra sau sự kiện.

Không dùng `policy_override=true` chung cho mọi service. Cấu hình như vậy thường phá mất mục đích của governance.

## 23. Ownership, RACI và quyền ra quyết định

| Công việc | Processing/Product Owner | Data Owner | Privacy Owner | Engineering/Custodian | Security | Legal/DPO theo vai trò |
| --- | --- | --- | --- | --- | --- | --- |
| Đề xuất mục đích mới | **A/R** nghiệp vụ | C | C | C | C | C |
| Chốt trường dữ liệu cần | C | **A** | C | **R** mapping | C | C |
| Kiểm tra điều kiện privacy, notice, rights | C | C | **A/R** quy trình | R evidence | C | C chuyên môn |
| Rà soát căn cứ pháp lý | A quyết định kinh doanh theo phân quyền | C | R điều phối | I | C | C theo chức năng và thẩm quyền |
| Thiết kế policy registry/DTO/authz | C | C | C | **A/R** | C | I |
| Vendor/share review | **A** nghiệp vụ | R dữ liệu | R privacy | R triển khai | C | C |
| Retention/disposition | C | **A** nhu cầu dữ liệu | C quyền/privacy | **R** job | C | C nghĩa vụ |
| DSAR xử lý bản ghi | I | **A** miền dữ liệu | R điều phối | **R** | C | C ngoại lệ |
| Incident response | I | R xác định dữ liệu | C tác động privacy | R khắc phục | **A/R** technical response | C |
| Exception phức tạp | A theo phân quyền phê duyệt | R nhu cầu | R/C kiểm soát | R thi hành | C | C kết luận luật |

RACI là **mẫu học tập**, cần điều chỉnh. **A** là trách nhiệm nội bộ trong phạm vi công việc, không đồng nghĩa người này tự là controller theo luật. DPO có thể có yêu cầu độc lập và tránh xung đột lợi ích; không tự giao DPO quyền quyết định mục đích/phương tiện rồi yêu cầu họ giám sát chính quyết định đó nếu trái vai trò luật áp dụng.

### 23.1. Ai được quyết định khi bất đồng?

Ví dụ Product muốn giữ dữ liệu định danh lâu để tăng khả năng phân tích, còn Data Owner và Privacy Owner đề xuất dùng số liệu tổng hợp.

Một quy trình có trách nhiệm:

1. Viết mục đích và lợi ích đã kiểm chứng.
2. Nêu dữ liệu tối thiểu và phương án thay thế.
3. Legal/Privacy kiểm tra điều kiện xử lý và quyền.
4. Security/Engineering đánh giá kiểm soát.
5. Ghi rủi ro đối với cá nhân và biện pháp.
6. Escalate đúng cấp có thẩm quyền nếu còn lựa chọn trong phạm vi pháp luật.
7. Không phát hành trước khi điều kiện bắt buộc được đáp ứng.
8. Ghi quyết định có hiệu lực, điều kiện và trigger review.

**Chấp nhận rủi ro còn lại không phải quyền miễn tuân thủ pháp luật.**

## 24. Khi nào phải cập nhật quy tắc và thông báo?

Các trigger phổ biến:

- Thêm mục đích, trường, nhóm dữ liệu suy luận.
- Đổi cách thu từ giao diện sang SDK tự động.
- Thay Data Owner, Privacy Owner hoặc processing owner.
- Đổi người nhận, subprocessor, địa bàn xử lý.
- Mở quyền search/export, chuyển trạng thái từ private sang public.
- Tăng retention hoặc thay chính sách backup.
- Đưa dữ liệu sang AI hoặc mô hình chấm điểm.
- Có sự cố, phát hiện sai mục đích, DSAR lỗi, kiểm thử không đạt.
- Thay đổi điều kiện pháp luật, hợp đồng hoặc nghĩa vụ được xác minh.
- Di chuyển hệ thống, ngừng sản phẩm, chuyển giao hợp đồng.

Một thay đổi code nhỏ có thể có tác động privacy lớn; ví dụ thêm một field vào DTO vendor hoặc một SDK trên trang đăng ký. Vì vậy policy review nên được gắn với **change management/PR/release gate**, không chỉ lịch kiểm toán năm.

### 24.1. Versioning và effective date

Quy tắc nên có:

- `policy_id`, `version`, trạng thái `DRAFT/APPROVED/RETIRED`.
- Người soạn, reviewer, người có thẩm quyền phê duyệt.
- Thời điểm hiệu lực và phạm vi áp dụng.
- Tham chiếu mục đích, dữ liệu, role, recipient.
- Bản nội dung được lưu để giải thích quyết định cũ.
- Trigger rà soát và ngày hết hiệu lực nếu có.
- Kế hoạch migration/config để hệ thống dùng **đúng phiên bản**.

Không xóa lịch sử policy để “dọn gọn” khi còn cần giải thích vì sao một hoạt động đã diễn ra; nhưng chính lịch sử này cũng phải có quyền truy cập và hạn lưu phù hợp.

## 25. Quy tắc xử lý vi phạm và sự cố khác với quy tắc sử dụng bình thường

Một nhân viên gửi nhầm file chứa dữ liệu khách, một SDK gửi dữ liệu ngoài phạm vi hoặc một đối tác dùng dữ liệu ngoài hợp đồng có thể là **vi phạm policy**, **sự cố bảo mật**, **sự cố dữ liệu cá nhân** hoặc nhiều nhóm cùng lúc.

Các bước cần tách:

1. **Ngăn/giới hạn tiếp tục:** tắt luồng, thu hồi quyền hoặc chặn endpoint theo quy trình.
2. **Bảo toàn bằng chứng cần thiết:** không log thêm dữ liệu nhạy cảm tràn lan.
3. **Xác định thực tế:** field, thời điểm, bên nhận, số chủ thể, mục đích và nơi lưu.
4. **Đánh giá hậu quả cho cá nhân:** quyền, rủi ro, khả năng liên kết, nhóm dễ bị tổn thương.
5. **Xác định nghĩa vụ:** báo cáo/thông báo sự cố theo luật và bối cảnh áp dụng.
6. **Khắc phục và kiểm tra:** xóa bản sao ngoài phạm vi, sửa quyền, điều chỉnh cấu hình, test.
7. **Theo dõi hệ quả:** quyền chủ thể, hỗ trợ và các hành động tiếp theo khi cần.
8. **Cập nhật policy/control:** ngăn tái diễn chứ không chỉ đào tạo lại người dùng.

**Thông báo chia sẻ thường lệ không thay thế thông báo vi phạm dữ liệu** khi luật áp dụng đòi hỏi quy trình riêng. Tương tự, việc đã ký một policy không tự chứng minh không có sự cố.

## 26. Ví dụ tổng hợp: dùng tiến độ học tập cho phân tích và marketing

**Bối cảnh giả định:** nền tảng học tập đang giữ `learner_id`, `lesson_id`, `progress`, `email` và `session_events`. Dịch vụ chính cần lưu tiến độ để học viên học tiếp. Một nhóm mới muốn dự đoán nguy cơ bỏ học và gửi email tiếp thị tự động.

### 26.1. Phân rã thành hoạt động riêng

| Activity | Mục đích | Dữ liệu có thể cần | Decision ban đầu |
| --- | --- | --- | --- |
| `show_my_progress` | Hiển thị tiến độ của chính học viên | ID người học, bài học, trạng thái | Trong phạm vi dịch vụ đã đánh giá, kiểm tra authz |
| `course_completion_report` | Đếm số hoàn thành theo khóa | Course, ngày, tổng hợp | Cân nhắc aggregation, không tự xuất email |
| `dropout_risk_prediction` | Dự đoán khả năng bỏ học | Tập đặc trưng cần xác minh | `REVIEW_REQUIRED` cho purpose và rủi ro mới |
| `marketing_email_trigger` | Tiếp thị khóa học theo dữ liệu dự đoán | Email + điều kiện lựa chọn/căn cứ | `REVIEW_REQUIRED`, không tự dùng data giao dịch |
| `share_learning_profile` | Chia sẻ hồ sơ với đối tác | Chưa chứng minh nhu cầu | `DENY` hoặc `REVIEW_REQUIRED` tùy policy và đề xuất |

**Không gộp tất cả dưới `learning_analytics`**. Mục đích tổng hợp để cải thiện nội dung không tự đồng nghĩa chấm điểm từng người rồi gửi quảng cáo.

### 26.2. Data flow

```mermaid
flowchart TD
    LEARNER[Học viên] --> UI[Learning Web/App]
    UI --> API[Learning API + PEP]
    API --> DB[(Progress DB)]
    API --> LOG[(Log + Trace tối thiểu)]
    DB --> REPORT[Aggregated Reporting]
    DB --> MODEL{New Prediction Purpose?}
    MODEL -->|Chưa review| BLOCK[Block: REVIEW_REQUIRED]
    MODEL -->|Đủ điều kiện| PRED[Approved Model Pipeline]
    PRED --> MSG{Marketing Purpose Gate}
    MSG -->|Chưa đủ điều kiện| STOP[Không gửi]
    MSG -->|Đủ điều kiện| EMAIL[Approved Email Sender]
    DB --> RET[Retention / Rights Workflow]
    CATALOG[Purpose + Policy + Sharing Register] -.-> API
    CATALOG -.-> MODEL
    CATALOG -.-> MSG
    PRIVACY[Privacy/Legal + Data Owner Review] -.-> CATALOG
```

### 26.3. Rủi ro cần xem

- **Purpose creep:** dữ liệu chỉ dùng học tập chuyển sang tiếp thị mà người học không kỳ vọng.
- **Profiling:** suy luận điểm nguy cơ có thể sai hoặc gây tác động đến cơ hội học tập.
- **Re-identification:** dữ liệu tổng hợp theo lớp rất nhỏ có thể suy ra học viên.
- **Vendor drift:** mô hình hoặc email provider dùng thông tin cho mục đích riêng.
- **Inaccurate data:** học viên bị phân loại sai vì log lỗi.
- **Rights gap:** người dùng không sửa hoặc phản đối/rút lựa chọn trong phạm vi áp dụng.
- **Retention gap:** bản dự đoán lưu lâu hơn dữ liệu nguồn mà không có quyết định riêng.

Từ đó mới quyết định có cần PIA/DPIA, notice hoặc lựa chọn mới theo luật áp dụng, thay đổi kỹ thuật và phương án giảm dữ liệu.

## 27. Đo lường hiệu quả quy tắc sử dụng dữ liệu

Đừng chỉ đếm số người đã ký xác nhận đã đọc policy. Cần xem hoạt động thực tế:

| Chỉ số | Câu hỏi | Giới hạn |
| --- | --- | --- |
| Tỷ lệ processing activity có owner/purpose | Có ai chịu trách nhiệm giải thích dữ liệu không? | Có tên không chứng minh purpose hợp lệ |
| Tỷ lệ field được map với purpose | Field nào chưa có lý do sử dụng? | Mapping phải đối chiếu code và data |
| Số policy ngoại lệ còn mở/quá hạn | Có luồng tạm thời trở thành vĩnh viễn không? | Cần xem rủi ro, không chỉ số lượng |
| Số outbound recipients khớp sharing register | Dữ liệu có đi đến nơi đã review không? | SDK/subprocessor có thể bị bỏ sót |
| Số field dư bị phát hiện qua contract test | DTO/projection có hiệu quả không? | Test không bao phủ mọi luồng |
| Tỷ lệ rights request xử lý đầy đủ | Có thể truy vết và thực hiện quyền không? | Queue ACK không phải hoàn thành |
| Số log chứa PII vượt policy | Có hệ thống sao chép dữ liệu không? | Cần kiểm tra bằng dữ liệu giả lập có kiểm soát |
| Tỷ lệ retention jobs hoàn tất và được kiểm tra | Dữ liệu có ngừng lưu đúng hạn? | Job báo success chưa chứng minh mọi bản sao |
| Số trường hợp `REVIEW_REQUIRED` chưa xử lý | Governance có nghẽn hoặc bị bypass? | Không tự xếp thành vi phạm |
| Tỷ lệ policy version khớp runtime | Config có thực sự dùng phiên bản duyệt? | Policy ID khớp chưa chứng minh mọi condition đúng |

Một chỉ số đẹp nhưng hệ thống **đang gửi dữ liệu cho SDK ngoài sổ** là cảnh báo chất lượng governance, không phải thành công.

## 28. Privacy by Design và PIA/DPIA cho quy tắc sử dụng

Quy tắc sử dụng dữ liệu nên xuất hiện ngay trong **thiết kế sản phẩm**, không chỉ lúc kiểm toán.

Trong PIA/DPIA hoặc đánh giá tác động tương ứng khi điều kiện luật/rủi ro yêu cầu, nhóm có thể hỏi:

1. Những mục đích nào tồn tại? Có gộp hai mục đích độc lập thành một nhãn không?
2. Mỗi trường dữ liệu có thật sự cần? Có thể thay bằng dữ liệu ít chi tiết hoặc tổng hợp?
3. Khi người dùng chưa cấu hình gì, SDK, API, chia sẻ và công khai đang làm gì?
4. Có bên nhận/địa bàn/nhà thầu phụ mới hoặc dùng tiếp không?
5. Những dữ liệu suy luận, profiling hoặc quyết định tự động có tác động gì?
6. Nhóm người dễ bị tổn thương, trẻ em hoặc dữ liệu đặc biệt có bị ảnh hưởng?
7. Tính minh bạch và lựa chọn có phản ánh **luồng thực tế** không?
8. Quyền truy cập, sửa, xóa, hạn chế, phản đối hoặc rút lựa chọn được thực hiện thế nào?
9. Retention, backup, archive và vendor sẽ xử lý khi mục đích kết thúc ra sao?
10. Kiểm soát nào đã có **bằng chứng**, kiểm soát nào mới dự kiến?
11. Rủi ro còn lại đối với cá nhân và phương án ít xâm lấn hơn là gì?
12. Có điều kiện pháp luật đặc thù buộc review hoặc phê duyệt trước khi xử lý không?

**PIA/DPIA không phải biểu mẫu tạo quyền xử lý.** Nếu một hoạt động không có căn cứ hoặc điều kiện bắt buộc, không thể “chấp nhận rủi ro” để tiếp tục. Một bảng điểm rủi ro nội bộ cũng không tự quyết định ngưỡng DPIA theo pháp luật.

## 29. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| “Ai có quyền DB thì dùng dữ liệu được” | Vượt mục đích và nhiệm vụ | Policy theo purpose + actor + scope + field |
| “Tất cả thuộc mục đích cải thiện dịch vụ” | Không kiểm tra được sự cần thiết | Tách purpose cụ thể và lập field mapping |
| Chỉ viết policy PDF | Không có bảo vệ khi code hoặc SDK thay đổi | Standard, workflow, runtime control và test |
| Dùng policy nội bộ làm căn cứ luật | Nhầm vai trò văn bản | Legal/Privacy review điều kiện thực tế |
| Privacy notice cho phép mọi chia sẻ | Minh bạch bị dùng như giấy phép | Xem mục đích/căn cứ/recipient riêng |
| Consent chung cho toàn hệ thống | Dùng chéo mục đích, không kiểm soát rút lại | Consent theo purpose/scope và căn cứ riêng |
| Dùng entity JPA làm payload vendor | Field mới tự lộ khi model thay đổi | DTO/allowlist và exact-field test |
| Dùng dữ liệu production trong AI cá nhân | Tạo recipient/mục đích mới không được review | Dữ liệu giả lập, review vendor/AI |
| Gọi UUID hoặc email băm là vô danh | Nguy cơ liên kết và tái nhận diện | Đánh giá thực tế và minimization |
| Thu mọi trường vì biết đâu cần | Tăng rủi ro mà không có mục đích | Progressive collection, bỏ field |
| Log request body để debug mặc định | Tạo bản sao PII ở APM/log | Metadata tối thiểu, masking và TTL |
| “Vendor đã ký NDA nên được nhận mọi thứ” | Bỏ vai trò, mục đích và field limit | Data contract + review + authz |
| Không biết SDK đang gửi đi đâu | Chia sẻ ngoài sổ, notice sai | Network inspection, recipient inventory |
| Mặc định giữ dữ liệu vô thời hạn | Retention không có kết thúc | Schedule theo mục đích và nghĩa vụ |
| Ngoại lệ break-glass không hết hạn | Lối tắt thành quyền rộng vĩnh viễn | TTL, approval, audit, revocation |
| Đổi purpose nhưng giữ policy cũ | Runtime cho phép ngoài phạm vi hiện tại | Versioning, change trigger, review |
| Đánh dấu `APPROVED` bằng request client | Bỏ qua workflow và thẩm quyền | Registry tin cậy, phân quyền approval |
| `REVIEW_REQUIRED` bị coi như `ALLOW` | Chạy hoạt động chưa có căn cứ | Fail closed cho luồng chưa duyệt |
| Chỉ test UI toggle | Backend/queue/vendor vẫn xử lý | E2E/network/send-time tests |
| DSAR hoàn tất sau khi chỉ tạo job | Bên nhận/backup còn dữ liệu | Theo dõi và xác minh từng hệ thống |
| Chấp nhận rủi ro để bỏ qua luật | Nghĩa vụ không được đáp ứng | Dừng/thiết kế lại/đánh giá luật |

## 30. Bài tập vận dụng

### Bài tập 1 — Email vé và bản tin

**Bối cảnh:** Ứng dụng thu email để gửi vé điện tử. Marketing muốn tự động gửi bản tin và nói “email đã có nên không phải thu mới”.

**Yêu cầu:** Viết hai purpose IDs, xác định trường cần, điều kiện cần rà soát và hành vi đúng của sender khi người dùng không chọn hoặc rút đồng ý nếu hoạt động dựa vào consent.

**Gợi ý:** Không gộp email giao dịch với email tiếp thị; kiểm tra trạng thái tại thời điểm gửi và cách ngăn message trong queue.

### Bài tập 2 — Nhân viên hỗ trợ tự tra cứu hồ sơ

**Bối cảnh:** Nhân viên có `ROLE_SUPPORT` xem được mọi tài khoản và tải danh sách bằng endpoint `/api/customers/export`, kể cả khi không được giao ticket.

**Yêu cầu:** Viết rule theo actor, purpose, resource, field, số bản ghi và thời hạn. Nêu ba integration tests.

**Gợi ý:** Kiểm tra phân công ticket, tenant, quyền theo đối tượng, loại trường và hạn xuất; đừng chỉ ẩn nút Export.

### Bài tập 3 — SDK analytics bên ngoài

**Bối cảnh:** Một SDK mới gửi `deviceId`, URL, email băm và sự kiện sử dụng khi splash screen tải, trước khi có thông báo/lựa chọn phù hợp.

**Yêu cầu:** Phân loại `ALLOW/CONDITIONAL/DENY/REVIEW_REQUIRED`; thiết kế luồng review và kiểm thử mạng.

**Gợi ý:** Kiểm kê payload/recipient, xác định căn cứ/điều kiện, rủi ro liên kết và phương án tổng hợp; chặn truyền trước khi đáp ứng.

### Bài tập 4 — Dữ liệu học tập dùng huấn luyện AI

**Bối cảnh:** Nhóm AI muốn xuất toàn bộ tiến độ, điểm và email học viên cho mô hình bên ngoài, dù nhiệm vụ ban đầu chỉ là hiển thị tiến độ.

**Yêu cầu:** Lập decision matrix theo purpose, trường, actor, bên nhận, quyền, retention và PIA/DPIA screening. Đề xuất ít nhất hai phương án ít dữ liệu.

**Gợi ý:** Tránh dùng nguyên hồ sơ; cân nhắc aggregate, dữ liệu giả lập hoặc tính toán tại nguồn; xem trẻ em/dữ liệu nhạy cảm và vai trò vendor.

### Bài tập 5 — Ngoại lệ khẩn cấp bị lạm dụng

**Bối cảnh:** Một nhân viên được cấp quyền đọc hồ sơ nhạy cảm để điều tra sự cố hai giờ. Sáu tháng sau, quyền vẫn hoạt động và được dùng cho tìm kiếm cá nhân.

**Yêu cầu:** Thiết kế quy tắc break-glass, TTL, evidence và xử lý vi phạm.

**Gợi ý:** Phạm vi, thẩm quyền, lý do, tự thu hồi, giám sát, review độc lập và incident flow phù hợp.

### Bài tập 6 — Thời hạn lưu không rõ

**Bối cảnh:** Hồ sơ nháp, dữ liệu giao dịch, analytics và log đều được giữ vô hạn vì chưa có bộ phận nào xác nhận retention.

**Yêu cầu:** Lập bảng trách nhiệm Data Owner/Privacy/Records/Engineering, phân biệt dữ liệu có nghĩa vụ lưu, đề xuất cơ chế disposal và restore.

**Gợi ý:** Không tự bịa số ngày; xác minh nghĩa vụ, giảm dữ liệu, hạn lưu theo purpose và kiểm thử sau restore.

### Bài tập 7 — Chia sẻ cho đối tác mới

**Bối cảnh:** Đối tác vận chuyển muốn thêm email, ngày sinh và toàn bộ lịch sử đặt hàng để “cải thiện trải nghiệm”, trong khi chỉ cần địa chỉ và kênh liên hệ cho đơn được giao.

**Yêu cầu:** Viết data contract, field allowlist, object authorization và các bước review notice/căn cứ/địa bàn.

**Gợi ý:** Đối tác không có quyền lấy tất cả chỉ vì hợp đồng hiện hữu; tách mục đích mới.

### Bài tập 8 — Lỗi policy cache

**Bối cảnh:** User rút đồng ý bản tin nhưng worker đọc policy/consent cache của 15 phút trước và tiếp tục gửi email.

**Yêu cầu:** Viết thiết kế xử lý sự kiện rút, kiểm tra tại send-time, idempotency, đối soát vendor và trạng thái phản hồi.

**Gợi ý:** Phân biệt approved purpose policy và preference cá nhân; không dùng một cache permit cũ như bằng chứng còn hiệu lực.

### Bài tập 9 — Sửa mục đích nhưng thiếu owner

**Bối cảnh:** Product thêm tính năng phân tích vị trí, Data Owner cũ đã nghỉ, policy register vẫn hiện `APPROVED` nhưng không có review cho dữ liệu GPS.

**Yêu cầu:** Đề xuất governance review, cập nhật owner, mục đích và trigger khi thay đổi schema/SDK; chỉ rõ hoạt động nào phải tạm dừng.

**Gợi ý:** Không tự coi approval cũ áp dụng cho mọi field. Cần người nhận trách nhiệm, Legal/Privacy khi phù hợp và kiểm thử trước release.

## 31. Checklist trước khi phê duyệt hoạt động sử dụng dữ liệu

- [ ] Có **processing activity và purpose cụ thể** được chủ sở hữu nghiệp vụ xác nhận.
- [ ] Luật và điều kiện xử lý đã được xem xét theo quốc gia, thời điểm, vai trò, ngành và loại dữ liệu áp dụng.
- [ ] Có Data Owner, Processing Owner, Privacy Owner/đầu mối review và Technical Custodian.
- [ ] Mỗi field có mục đích và nhu cầu cụ thể; đã xem phương án giảm thu, độ chính xác, tần suất.
- [ ] Phân biệt dữ liệu thu trực tiếp, nhận từ bên thứ ba, suy luận và dữ liệu có khả năng liên kết.
- [ ] Actor, operation, resource/tenant và scope của hoạt động được xác định.
- [ ] Nội bộ chỉ truy cập dữ liệu theo nhiệm vụ; quyền theo đối tượng và trường được test.
- [ ] Không mở mục đích mới chỉ vì dữ liệu đã nằm trong database.
- [ ] Hoạt động analytics/AI, training, profiling hoặc quyết định tự động có review phù hợp.
- [ ] Dữ liệu đặc biệt và nhóm dễ bị tổn thương được đánh giá điều kiện/rủi ro riêng khi cần.
- [ ] Recipient, subprocessor, vị trí xử lý và onward transfer được kiểm kê và kiểm soát.
- [ ] Data contract có field allowlist, purpose, authz, scope, retention và dùng tiếp.
- [ ] Privacy notice và thông báo theo ngữ cảnh phản ánh **luồng xử lý thực tế** theo nghĩa vụ áp dụng.
- [ ] Consent/preference (khi cần) có phạm vi, bằng chứng, khả năng rút và gate thực thi.
- [ ] Policy registry có version, effective date, approval và review trigger.
- [ ] Runtime PEP không coi `REVIEW_REQUIRED` hoặc thiếu policy là `PERMIT`.
- [ ] Backend không trả entity nội bộ; DTO/projection chỉ có field đã được đánh giá.
- [ ] Log, trace, queue, cache, warehouse, archive, backup và export đã được xem như nơi chứa dữ liệu.
- [ ] Retention có thời hạn/tiêu chí, owner, workflow xóa và ngoại lệ cụ thể.
- [ ] Legal hold/exception có phạm vi, thẩm quyền, thời hạn và ngày review.
- [ ] Quyền truy cập, sửa, xóa, rút lựa chọn và xử lý yêu cầu tại bên nhận có quy trình.
- [ ] Privacy risk screening hoặc PIA/DPIA được thực hiện khi luật/rủi ro yêu cầu.
- [ ] Có test API, IAM, network/SDK, consent, sharing, retention và restore.
- [ ] Audit metadata đủ giải trình nhưng không sao chép dữ liệu cá nhân thừa.
- [ ] Có incident/violation workflow để chặn, đánh giá và khắc phục khi quy tắc bị vượt.
- [ ] Release gate xác minh **điều kiện thật**, không chỉ có dấu `APPROVED` trong file.
- [ ] Có người chịu trách nhiệm rà soát khi mục đích, dữ liệu, vendor, luật hoặc công nghệ thay đổi.

## 32. Tổng kết

1. **Quy tắc sử dụng dữ liệu là cầu nối giữa mục đích nghiệp vụ, quyền của cá nhân, điều kiện pháp lý và hành vi kỹ thuật.** Có dữ liệu hoặc có quyền DB không tạo quyền sử dụng cho mọi mục đích.
2. **Một quy tắc rõ phải có ngữ cảnh:** actor, purpose, field, operation, resource, recipient, điều kiện, thời gian và vòng đời.
3. **Policy phải có control.** Standard, procedure, registry, DTO, authz, purpose gate, consent checks và retention jobs biến lời hứa thành hành động có thể kiểm thử.
4. **Sử dụng thứ cấp không được tự động hợp lệ.** Analytics, quảng cáo và AI cần đánh giá mục đích/căn cứ, tính cần, minh bạch, quyền và bên nhận.
5. **Quy tắc theo mục đích tránh hai thái cực:** xử lý quá mức khi thiếu điều kiện và ngừng sai các hoạt động có nghĩa vụ/căn cứ độc lập.
6. **Không thể viết một policy rồi quên:** thay trường, SDK, vendor, retention, chủ thể, công nghệ hoặc luật đều có thể làm quy tắc lỗi thời.
7. **Quản trị tốt có thể giải trình:** ai quyết định, ai thực thi, ai kiểm tra, dữ liệu thực sự đã đi đâu và người có dữ liệu thực hiện quyền như thế nào.

> **Câu hỏi design review cuối bài:** “Đối với *trường dữ liệu này*, ai được dùng, cho *mục đích cụ thể nào*, dựa trên điều kiện và quyết định gì, có thể gửi sang đâu, được giữ bao lâu, người có dữ liệu thực hiện quyền bằng cách nào — và **bằng chứng kỹ thuật nào** cho thấy hệ thống thực sự tuân thủ những giới hạn đó?”
