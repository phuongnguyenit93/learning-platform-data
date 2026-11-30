# Liên kết thời hạn với mục đích

> **Chương:** Lưu trữ và thời hạn  
> **Học phần:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, minh bạch, quyền của chủ thể, Privacy by Design, quản lý chia sẻ, lưu giữ, xóa và đánh giá tác động quyền riêng tư.  
> **Đối tượng:** Product Owner, Data Owner/Steward, Privacy/Legal, Security, Backend/Data Engineer, SRE/Platform, QA, Support và Vendor Management.  
> **Đầu ra:** Một *retention schedule* có thể thực thi và kiểm chứng, liên kết **mục đích → dữ liệu → điều kiện bắt đầu/kết thúc → quyết định giữ/xóa → nơi lưu/bản sao → trách nhiệm/bằng chứng**.

> **Lưu ý:** Đây là tài liệu học kỹ thuật–quản trị, không phải tư vấn pháp lý. Các khoảng thời gian nêu trong ví dụ giả lập **không phải thời hạn bắt buộc chung**. Khi triển khai, phải kiểm tra luật hiện hành, quy định ngành, nghĩa vụ hợp đồng, quyền của chủ thể và ngoại lệ hợp lệ theo hoạt động thực tế; không áp một con số cho mọi quốc gia hoặc dataset.

## 1. Vấn đề: “giữ 5 năm” chưa trả lời vì sao giữ

Một nền tảng học trực tuyến thu thập email, tiến độ học, bài kiểm tra, ticket hỗ trợ và log đăng nhập. Khi được hỏi dữ liệu lưu bao lâu, nhóm kỹ thuật trả lời:

> “Database giữ mãi để tiện phân tích. Backup tự hết hạn sau một thời gian; log giữ ngắn hơn. Khi người học yêu cầu xóa, chúng tôi xóa tài khoản.”

Câu trả lời không thể hiện **mục đích nào cần dữ liệu gì, mốc bắt đầu tính từ khi nào, mục đích đã kết thúc chưa, nghĩa vụ giữ nào vẫn còn và bản sao downstream được xử lý ra sao**.

Trong hệ thống thực:

- Email có thể cần để đăng nhập hoặc gửi thông báo về khóa học, nhưng không tự cần cho marketing sau khi người dùng thay đổi lựa chọn.
- Tiến độ học có thể cần để tiếp tục khóa học; chi tiết event click không nhất thiết cần giữ lâu như kết quả cuối.
- Chứng từ giao dịch có thể cần giữ vì nghĩa vụ riêng ngay sau khi tài khoản đóng, nhưng không vì thế giữ cả hồ sơ sở thích.
- Log bảo mật có mục đích khác log hành vi; không nên gom cùng retention chỉ vì đều là “logs”.
- Một bản ghi ở database chính có thể đã hết hạn, trong khi data lake, search index, queue, notebook, vendor và backup vẫn giữ bản sao.

**Liên kết thời hạn với mục đích** nghĩa là mỗi quyết định lưu giữ cần gắn với một hoạt động xử lý cụ thể và được xem lại khi mục đích không còn, điều kiện xử lý thay đổi hoặc nghĩa vụ riêng phát sinh/kết thúc.

### Câu hỏi dẫn dắt

1. **Vì sao** còn giữ dữ liệu?
2. **Giữ trường/bản ghi nào** là cần cho mục đích đó?
3. **Mốc nào** bắt đầu thời gian giữ?
4. **Sự kiện hoặc thời điểm nào** cho biết không còn cần dữ liệu?
5. **Luật, hợp đồng hoặc nghĩa vụ nào** có thể yêu cầu giữ thêm một phần?
6. **Ai** được quyền xác nhận, sửa hoặc phê duyệt quy tắc?
7. **Cơ chế gì** thực hiện xóa, ẩn danh hóa phù hợp, hạn chế hoặc lưu trữ tách biệt?
8. **Bằng chứng gì** cho thấy quyết định đã được thực hiện ở tất cả nơi liên quan?

## 2. Kết quả học tập và giới hạn phạm vi

Sau bài này, bạn có thể:

- Phân biệt mục đích xử lý với mục tiêu kinh doanh chung chung và lập ma trận dữ liệu–mục đích.
- Xác định retention trigger, thời điểm hiệu lực, điều kiện kết thúc, sự kiện hủy và ngoại lệ.
- Giải thích khác nhau giữa *retention period*, *deletion deadline*, *archival*, *backup expiry* và *legal hold*.
- Thiết kế quy tắc khi một bản ghi phục vụ nhiều mục đích cùng lúc mà không giữ thừa mọi trường.
- Xem xét yêu cầu xóa/rút đồng ý/hạn chế xử lý mà không tự xóa dữ liệu vẫn phải giữ hợp lệ.
- Liên kết policy với data lineage, data inventory, consent, DSAR, vendor, queue, logs, feature store và backup.
- Xây chính sách dữ liệu có version, máy trạng thái, job thực thi, kiểm thử âm tính và bằng chứng.
- Lập runbook khi quy tắc sai, job xóa thất bại hoặc snapshot làm hồi sinh dữ liệu.

**Phạm vi trọng tâm:** Không phải chỉ tìm thời hạn lưu theo luật của từng ngành, mà là **phương pháp nối từng thời hạn với mục đích và cách thực thi được trong hệ thống**.

## 3. Nguyên tắc giới hạn lưu trữ (*storage limitation*)

Nguyên tắc cơ bản: không giữ dữ liệu cá nhân ở dạng nhận diện lâu hơn mức cần thiết cho những mục đích xử lý xác định, trừ trường hợp có cơ sở/điều kiện hợp lệ cho việc giữ tiếp theo pháp luật áp dụng. Với GDPR, nguyên tắc này thể hiện tại **Điều 5(1)(e)**; một số trường hợp giữ lâu hơn cho lưu trữ vì lợi ích công cộng, nghiên cứu hoặc thống kê có điều kiện riêng và biện pháp thích hợp, không phải ngoại lệ mặc định.

**Quan trọng:** Câu “có thể sẽ hữu ích sau này” không đủ làm mục đích lưu giữ xác định. Tương tự, việc lưu trữ có chi phí thấp, hệ thống có nhiều dung lượng hoặc dự kiến AI training trong tương lai không mặc nhiên cho phép giữ thông tin cá nhân vô thời hạn.

### Ba câu hỏi phải tách

| Câu hỏi | Ví dụ | Đánh giá |
| --- | --- | --- |
| Có được xử lý dữ liệu vì mục đích này không? | Hiển thị tiến độ học | Điều kiện xử lý, transparency và quyền theo luật |
| Mục đích này cần dữ liệu trong bao lâu? | Đến khi khóa học kết thúc cộng khoảng hỗ trợ đã được xác định | Retention trigger và kết thúc |
| Khi hết thời hạn thì làm gì? | Xóa dữ liệu nhận diện, hạn chế hoặc giữ riêng phần còn nghĩa vụ | Thực thi theo dataset, nơi lưu và ngoại lệ |

Việc xác định thời hạn không thay thế đánh giá căn cứ/điều kiện xử lý. **Một hoạt động không đủ điều kiện không trở thành hợp lệ chỉ vì chọn retention ngắn.**

### Cẩn trọng với thông tin “đã ẩn danh”

Nếu dữ liệu đã được ẩn danh thực sự theo chuẩn/rủi ro áp dụng và không còn là dữ liệu cá nhân, việc dùng sau đó cần đánh giá theo bối cảnh mới. Nhưng **hash ID, mã hóa, masking hoặc pseudonymization không tự làm dữ liệu trở thành ẩn danh**, vì còn khóa, bảng ánh xạ hoặc khả năng liên kết từ dữ liệu phụ trợ.

## 4. Mục đích không phải tên hệ thống

Những nhãn như “CRM”, “data lake”, “analytics”, “backup”, “hệ thống giáo dục”, “cải thiện trải nghiệm” hoặc “vận hành nội bộ” quá rộng để quyết định thời hạn.

### Ví dụ một ứng dụng học trực tuyến

| Mục đích cụ thể | Hoạt động | Dữ liệu có thể cần |
| --- | --- | --- |
| P-ACCOUNT | Duy trì tài khoản và xác thực | Identifier, contact đã xác minh, trạng thái tài khoản |
| P-LEARN | Hiển thị và tiếp tục tiến độ học | Course enrollment và progress state |
| P-CERTIFICATE | Cấp và tra cứu chứng chỉ | Kết quả được chứng nhận và reference cần thiết |
| P-SUPPORT | Giải quyết ticket yêu cầu hỗ trợ | Nội dung ticket tối thiểu và trạng thái case |
| P-TRANSACTION | Thực hiện/ghi nhận giao dịch | Trường giao dịch cần cho nghiệp vụ và nghĩa vụ |
| P-SECURITY | Điều tra và phòng ngừa truy cập trái phép | Security events đã được chọn lọc |
| P-RECOMMEND | Gợi ý bài học cá nhân hóa khi đủ điều kiện | Selected interests/feature cần thiết |
| P-MARKETING | Gửi ưu đãi theo điều kiện được đánh giá | Contact, preference và bằng chứng phù hợp |

Đây là **mục đích minh họa**, không phải danh sách quyền xử lý được cấp sẵn. Cùng một trường email có thể được dùng trong P-ACCOUNT và P-MARKETING nhưng **mục đích, điều kiện, thời hạn và hành động kết thúc khác nhau**.

### Không dùng “business value” thay mục đích

“Để tương lai phân tích”, “nếu cần debug” hoặc “giữ cho chắc” không mô tả thời điểm cần nữa. Nếu mục tiêu còn mơ hồ, cần làm rõ **quyết định hoặc chức năng cụ thể nào sử dụng dữ liệu**, khả năng dùng số liệu tổng hợp và thời gian tối thiểu trước khi phê duyệt retention.

## 5. Xác định đơn vị của quy tắc: không chỉ một bảng database

Một retention rule có thể áp dụng ở các cấp:

| Cấp | Ví dụ | Điểm cần nhớ |
| --- | --- | --- |
| Data category | Email, ảnh, sự kiện truy cập | Cùng loại dữ liệu có thể có nhiều purpose |
| Field/column | Email trong bảng users | Không giữ nguyên hàng chỉ vì một cột cần |
| Record | Ticket hỗ trợ số T-001 | Có thể có trạng thái đóng riêng |
| Subject | Hồ sơ một học viên | Có thể có nhiều khóa/chứng từ/quan hệ |
| Purpose-specific dataset | Marketing audience | Không giữ khi purpose không còn đủ điều kiện |
| Derived dataset | Feature, score, aggregate | Có thể còn khả năng nhận diện |
| Copy/location | Warehouse, search, cache, backup | Cần propagation và lifecycle |
| Case/transaction | Invoice, DSAR, tranh chấp | Có thể có trigger và nghĩa vụ riêng |

**Một bảng có trường cần giữ không có nghĩa tất cả các cột và toàn bộ bản sao được giữ cùng thời hạn.** Thiết kế đúng thường đòi hỏi phân tách dữ liệu theo mục đích ngay từ schema hoặc data pipeline.

## 6. Phân biệt “thời hạn”, “mốc tính” và “sự kiện kết thúc”

Một quy tắc như “giữ 24 tháng” chưa đủ để thực thi. Hai mươi bốn tháng **tính từ lúc nào**? Từ khi thu, khi hoàn thành khóa, đóng ticket, hết hợp đồng hay đóng tài khoản?

### Các thành phần

| Thành phần | Ý nghĩa | Ví dụ giả lập |
| --- | --- | --- |
| retention purpose | Vì sao giữ? | Xử lý ticket |
| trigger start | Sự kiện bắt đầu đếm | Ticket được đóng và xác nhận hoàn thành |
| duration | Khoảng giữ sau mốc | Khoảng minh họa do tổ chức xác định, không phải chuẩn pháp lý |
| event end | Sự kiện có thể kết thúc sớm hoặc yêu cầu đánh giá lại | Yêu cầu xóa/hạn chế hợp lệ, purpose kết thúc |
| mandatory hold | Nghĩa vụ giữ phần dữ liệu cụ thể | Hồ sơ cần bảo toàn cho tranh chấp hợp lệ |
| effective policy version | Quy tắc nào áp dụng | Retention policy phiên bản 3 |
| action | Cần làm khi đến hạn | Xóa, giảm nhận diện, hạn chế hoặc chuyển xử lý riêng |
| evidence | Kết quả được kiểm chứng | Job ID, dataset scope, outcome |

### Ví dụ so sánh

- **Không đầy đủ:** “Ticket giữ 12 tháng.”
- **Có khả năng vận hành hơn:** “Với ticket chỉ phục vụ giải quyết yêu cầu hỗ trợ, đếm từ lúc case được đóng; sau khoảng thời gian được Privacy/Legal và Data Owner phê duyệt, xóa nội dung nhận diện tại hệ thống hỗ trợ và downstream, trừ phần đang thuộc nghĩa vụ giữ hợp lệ; có bằng chứng xử lý.”

**Không lấy số minh họa 12 tháng làm một quy định pháp luật chung.** Từng tổ chức phải xác định thời hạn bằng căn cứ cụ thể và chịu trách nhiệm giải trình.

## 7. Những loại trigger thường gặp

| Trigger | Dùng khi nào | Rủi ro nếu chọn sai |
| --- | --- | --- |
| created_at | Dữ liệu có vòng đời từ khi tạo | Không phản ánh trường hợp purpose kết thúc muộn |
| collected_at | Lúc bắt đầu thu thập | Khác thời điểm người dùng bắt đầu dịch vụ |
| last_activity_at | Dịch vụ tính theo hoạt động gần nhất | Hoạt động tự động có thể vô tình kéo dài vô hạn |
| account_closed_at | Kết thúc nhu cầu tài khoản | Không tự xử lý nghĩa vụ giữ chứng từ riêng |
| contract_terminated_at | Quan hệ hợp đồng kết thúc | Cần xác định hợp đồng/đối tượng nào |
| course_completed_at | Hoàn thành một khóa học | Học viên có thể học nhiều khóa độc lập |
| ticket_resolved_at | Support case kết thúc | Cần định nghĩa closed/reopened |
| invoice_issued_at | Chứng từ phát sinh | Luật/ngành có thể quy định mốc khác |
| campaign_ended_at | Chiến dịch kết thúc | Không cho phép chuyển sang marketing khác tự động |
| consent_withdrawn_at | Lựa chọn liên quan kết thúc | Không tự quyết retention của nghĩa vụ khác |
| data_subject_request_verified_at | Yêu cầu được xác minh trong phạm vi | Cần phân biệt tiếp nhận với quyết định được thực hiện |
| hold_released_at | Hết căn cứ giữ tạm thời | Phải đánh giá lại các rule khác |

### Cảnh giác với last_activity

Nếu một hệ thống tự gửi email hoặc bot truy cập định kỳ và cập nhật last_activity, dữ liệu có thể **không bao giờ hết hạn** dù chủ thể không còn dùng dịch vụ. Cần định nghĩa “hoạt động có ý nghĩa cho mục đích” và event nào **không** gia hạn retention.

### Một hồ sơ có nhiều trigger

Học viên đóng tài khoản nhưng một chứng chỉ và giao dịch vẫn có thể có mục đích/điều kiện giữ khác. Không áp một trigger account_deleted cho mọi bảng nếu điều đó làm mất thông tin phải giữ, cũng không giữ toàn bộ hồ sơ chỉ vì một chứng từ còn cần.

## 8. Thời hạn xác định bằng mốc cố định, sự kiện hay kết hợp?

### 8.1. Mốc thời gian cố định

Khi luật, hợp đồng hoặc mục đích có thời hạn tính được, dùng ngày hoặc khoảng thời gian có trigger rõ. Tính toán cần nhất quán time zone, lịch, năm nhuận và quy tắc chốt ngày.

### 8.2. Dựa trên sự kiện

“Trong thời gian tài khoản còn hoạt động và cần cho chức năng” là một loại điều kiện, nhưng phải có **cách nhận biết tài khoản đã không còn hoạt động và điều gì xảy ra khi kết thúc**. Một mô tả chỉ nói “khi không còn cần” mà không có tín hiệu kỹ thuật sẽ khó kiểm chứng.

### 8.3. Kết hợp

Ví dụ “đến khi case kết thúc, sau đó giữ trong khoảng được phê duyệt” hoặc “đến khi hợp đồng chấm dứt, rồi xử lý phần cần lưu theo nghĩa vụ riêng”. Cần quy tắc rõ cho **reopen**, **tạm ngừng**, **mục đích mới** và **đổi điều kiện xử lý**.

### 8.4. Khoảng thời gian không phải lý do duy nhất

Thời hạn nên được biện minh bởi nhu cầu xử lý và ràng buộc áp dụng. Việc một nền tảng hỗ trợ lifecycle tự xóa sau 90 ngày **không có nghĩa 90 ngày là đúng cho mọi mục đích**, và việc khó xóa sớm không làm thời gian giữ dài thêm hợp lệ.

## 9. Tại sao “một dữ liệu, một thời hạn” thường sai?

Giả sử email của học viên đang phục vụ đăng nhập, gửi chứng chỉ và nhận tin tiếp thị. Nếu consent marketing bị rút hoặc account được đóng:

| Mục đích | Trạng thái có thể xảy ra | Hướng xử lý |
| --- | --- | --- |
| Đăng nhập | Tài khoản vẫn hoạt động | Giữ contact cần thiết trong scope tài khoản |
| Tiếp thị | Không còn điều kiện cho xử lý mới | Dừng use/share cho mục đích đó, xử lý audience và bản sao liên quan |
| Chứng chỉ | Có nhu cầu/điều kiện riêng đã được đánh giá | Chỉ giữ phần cần cho việc xác minh chứng chỉ |
| Giao dịch | Có nghĩa vụ giữ chứng từ hợp lệ | Giữ bản ghi giao dịch cần thiết, giới hạn truy cập/mục đích |

**Sai lầm A:** Xóa toàn bộ email ngay khi rút đồng ý marketing, làm hỏng đăng nhập dù mục đích độc lập còn hợp lệ.

**Sai lầm B:** Vì email còn cần cho đăng nhập, giữ mọi bản sao email đã gửi sang các công cụ marketing vô thời hạn.

### Phương pháp

Mỗi **purpose–data scope** phải có trạng thái và quy tắc riêng. Một bản ghi vật lý có thể tồn tại do một mục đích khác, nhưng **không được tiếp tục dùng cho mục đích đã kết thúc**. Có thể cần tách storage hoặc ngăn truy cập/luồng dữ liệu để bảo đảm giới hạn mục đích thực chất.

## 10. Ma trận mục đích–dữ liệu–thời hạn

### Bảng minh họa không có thời hạn pháp lý cố định

| Dataset | Purpose | Trigger | Điều kiện kết thúc | Hành động |
| --- | --- | --- | --- | --- |
| account_profile | P-ACCOUNT | Tạo tài khoản | Tài khoản đóng và hoàn tất quy trình theo scope | Xóa trường chỉ cần cho account |
| progress_events_raw | P-LEARN | Mỗi event | Hết nhu cầu chi tiết cho hỗ trợ chức năng | Xóa raw hoặc thay bằng trạng thái/tổng hợp phù hợp |
| certificate_register | P-CERTIFICATE | Cấp chứng chỉ | Kết thúc mục đích/điều kiện giữ chứng chỉ | Xử lý theo rule riêng |
| support_ticket | P-SUPPORT | Ticket đóng | Kết thúc khoảng review/support được duyệt | Xóa nội dung và attachment cần thiết |
| marketing_audience | P-MARKETING | Đưa vào audience | Rút điều kiện/campaign kết thúc/rule khác | Dừng chia sẻ, xóa/hạn chế audience |
| security_event | P-SECURITY | Event phát sinh | Qua thời gian cần điều tra theo policy | Xóa/giảm nhận diện log |
| transaction_record | P-TRANSACTION | Sự kiện chứng từ thích hợp | Kết thúc nghĩa vụ giữ hợp lệ | Xóa theo workflow chứng từ |
| analytics_aggregate | P-ANALYTICS | Tạo aggregate | Đánh giá mục đích, mức nhận diện và chất lượng | Giữ/xóa theo classification thật |

**Không copy bảng này thành retention schedule production.** Các trigger, điều kiện và duration phải được chốt theo luật, mục đích, loại hệ thống và thẩm quyền. Bảng thể hiện **phương pháp thiết kế**.

### Điều kiện hoàn thành của một dòng

Một dòng “retention approved” cần ghi được: **owner, policy version, trigger, nguồn thời gian có thẩm quyền, duration/termination criteria, action, location, exceptions, deadline xử lý, tests và evidence**.

## 11. Nhiều mục đích đồng thời: không chọn số lớn nhất một cách mù quáng

Khi một bản ghi được phục vụ cho nhiều mục đích, một hướng kỹ thuật thường gặp là tính thời điểm đủ điều kiện xóa dựa trên **tất cả những căn cứ giữ đang hiệu lực**. Tuy nhiên, câu “lấy thời hạn dài nhất” chỉ đúng khi từng quyền giữ là hợp lệ và từng trường/hoạt động được giới hạn. Nó có thể gây lưu thừa nếu **giữ mọi dữ liệu của cả bản ghi vì một mục đích chỉ cần một trường**.

### 11.1. Xem từng quyền giữ riêng

| Trường | P-ACCOUNT | P-TRANSACTION | P-MARKETING | Quyết định cần đánh giá |
| --- | --- | --- | --- | --- |
| email | Có thể cần | Có thể cần một reference liên hệ khác | Có thể cần khi đủ điều kiện | Trường và bản sao nào cần cho từng purpose? |
| password_hash | Cần cho xác thực account | Không cần | Không cần | Không giữ vì nghĩa vụ chứng từ |
| payment_reference | Không cần toàn bộ | Có thể cần theo nghĩa vụ | Không cần | Phân tách khỏi hồ sơ account |
| preferences | Có thể cần cho chức năng hiện hành | Không cần | Chỉ khi đủ điều kiện | Không giữ bản marketing chỉ vì chứng từ |
| support_ticket_text | Không cần cho hầu hết đăng nhập | Tùy case, không mặc định | Không cần | Cần rule/support case riêng |

### 11.2. Phân biệt giữ vật lý và quyền sử dụng

Một giá trị email vẫn nằm trong chứng từ đang được giữ hợp lệ **không đồng nghĩa** hệ thống tiếp thị có quyền truy cập giá trị đó. Phải giới hạn theo purpose ở API, warehouse, export và vendor. Nếu cấu trúc chung khiến không thể chặn use khác, cần phân tách kiến trúc hoặc biện pháp tương đương.

### 11.3. Không tự tạo purpose để kéo dài

Một đội không được gắn nhãn “security”, “research” hoặc “future AI” sau khi retention gốc sắp hết mà không có nhu cầu, điều kiện, đánh giá và phạm vi mới. Mục đích mới có thể phải được xem là **hoạt động xử lý khác**, không phải gia hạn tự động.

### 11.4. Khi một rule hết hạn

Hệ thống nên chấm dứt quyền xử lý cho purpose đó ngay khi điều kiện kết thúc theo policy; sau đó xác định liệu những trường/bản sao nào còn cần cho purpose hợp lệ khác. Không áp “hard delete toàn row” hoặc “giữ tất cả” như hành vi không cần kiểm tra.

## 12. Mục đích đã hoàn thành và nhu cầu lưu tiếp: kiểm tra tính cần thiết

Một khóa học đã hoàn tất không có nghĩa mọi dữ liệu liên quan đều có cùng trạng thái. Có thể vẫn cần chứng chỉ hoặc giải quyết yêu cầu hỗ trợ, nhưng những event click chi tiết đã phục vụ việc hiển thị tiến độ có thể không còn cần như trước.

### Năm câu hỏi phản biện

1. Quyết định/nghiệp vụ nào còn thực sự sử dụng bản ghi này?
2. Có thể đạt mục tiêu bằng **trạng thái cuối**, **aggregate**, **reference** hoặc **mẫu giả** thay vì raw events không?
3. Những trường nào phải giữ và trường nào có thể xóa ngay?
4. Sự kiện nào chứng minh mục đích đã kết thúc? Ai có quyền xác nhận?
5. Nếu người dùng đóng tài khoản, có nhu cầu hợp lệ nào khác và cách ngăn dùng dữ liệu cho mục đích cũ?

### Quy tắc “không biết thì giữ” không phải thiết kế tốt

Nếu hệ thống không có trigger hoặc owner, cần **điều tra và khắc phục khoảng trống**. Trạng thái UNKNOWN không nên bị biến thành giữ vô thời hạn. Cũng không nên xóa mù quáng khi chưa kiểm tra nghĩa vụ hợp lệ hoặc litigation hold. Một workflow **REVIEW_REQUIRED** có người chịu trách nhiệm là cần thiết.

## 13. Rút đồng ý, phản đối và yêu cầu xóa không phải cùng một sự kiện

### 13.1. Rút đồng ý

Khi một hoạt động đang dựa trên đồng ý và người đó rút đồng ý, tổ chức cần ngừng **hoạt động xử lý tương ứng** theo điều kiện áp dụng. Quyết định lưu/xóa dữ liệu phải xét tiếp những mục đích và nghĩa vụ độc lập còn hợp lệ; không tự áp trạng thái rút marketing để xóa chứng từ bắt buộc.

### 13.2. Phản đối hoặc hạn chế xử lý

Theo chế độ pháp lý, yêu cầu phản đối/hạn chế có tiêu chí khác yêu cầu xóa. Có trường hợp phải ngừng một số hoạt động trong khi vẫn giữ dữ liệu với quyền truy cập hẹp hơn. **Có dữ liệu trong storage** không đồng nghĩa được phép tiếp tục sử dụng hoặc xuất nó.

### 13.3. Yêu cầu xóa

Một yêu cầu xóa cần:

1. Tiếp nhận và ghi nhận đúng thời điểm.
2. Xác minh chủ thể/người đại diện theo cách ít dữ liệu nhất phù hợp.
3. Phân định dataset, chủ thể và những người thứ ba liên quan.
4. Xác định nghĩa vụ giữ hoặc ngoại lệ hợp lệ theo luật áp dụng.
5. Chặn những hoạt động xử lý không còn được phép.
6. Thực hiện xóa/hạn chế/anonymization phù hợp ở từng nơi.
7. Xử lý bản sao, vendor và sự kiện chờ; đối chiếu bằng chứng.
8. Phản hồi đúng phạm vi và trạng thái thực tế.

### 13.4. Tránh hai cực đoan

| Sai lầm | Hậu quả |
| --- | --- |
| “Có yêu cầu xóa thì xóa mọi thứ ngay lập tức” | Có thể phá hủy thông tin đang phải giữ hợp lệ hoặc ảnh hưởng quyền người khác |
| “Có một chứng từ cần giữ nên không xóa gì cả” | Giữ thừa logs, marketing audience, hồ sơ không còn mục đích |

**Đúng hơn:** Tách **lý do giữ theo từng purpose–dataset–field**, đánh giá ngoại lệ thật và thực thi phần có thể xóa.

## 14. Nghĩa vụ pháp lý, tranh chấp và *legal hold*

Một số dữ liệu có thể cần giữ vì nghĩa vụ pháp luật, tranh chấp, yêu cầu của cơ quan có thẩm quyền hoặc các điều kiện khác. **Legal hold** là cơ chế bảo toàn dữ liệu trong phạm vi xác định khi có lý do hợp lệ, không phải nhãn dùng tùy tiện để giữ toàn bộ database.

### Một hold cần gì?

| Thuộc tính | Ý nghĩa |
| --- | --- |
| hold_id | Định danh có thể truy vết |
| legal_basis_or_reason | Lý do và phạm vi đã được bộ phận có thẩm quyền xác nhận |
| custodian/owner | Ai chịu trách nhiệm quyết định và review |
| scope | Dataset, subject, case, date range, data categories |
| effective_at | Thời điểm bắt đầu hiệu lực |
| release_condition | Khi nào được review để kết thúc |
| permitted_use | Ai được dùng, cho hoạt động gì trong lúc giữ |
| access_controls | Bảo vệ dữ liệu được giữ tách khỏi vận hành thông thường |
| audit | Quyết định, truy cập, review, release và xử lý sau release |

### Hold không đồng nghĩa được phép dùng tiếp

Một ticket thuộc hold để giải quyết tranh chấp không trở thành dữ liệu được phép dùng cho quảng cáo, AI training hay phân tích sản phẩm. **Giữ để bảo toàn** và **xử lý cho mục đích thứ cấp** là hai câu hỏi riêng.

### Khi hold kết thúc

Việc release hold phải kích hoạt đánh giá lại **những rule khác còn hiệu lực**. Nếu không còn purpose/obligation hợp lệ, bản ghi phải vào luồng xóa phù hợp. Không cho hold đã đóng tiếp tục đóng vai trò như cờ “giữ mãi”.

### Cảnh giác với giữ quá rộng

Một hold nên có cơ chế review, giới hạn, quyền truy cập và tài liệu hóa. Không để nhân viên tự tạo hold để né yêu cầu xóa hoặc tránh thiết kế deletion pipeline.

## 15. Tách **retention period** khỏi **deletion execution**

Thời điểm hết hạn pháp lý/chính sách và thời điểm xóa trên hệ thống có thể khác nhau vì job xử lý, transaction, recovery và các ràng buộc. Cần mô tả rõ, không để “job chạy hàng tháng” tự trở thành lý do giữ lâu hơn.

### Ví dụ trạng thái

| Trạng thái | Ý nghĩa |
| --- | --- |
| IN_USE | Còn nhu cầu trong phạm vi purpose |
| RETENTION_WINDOW | Hoạt động chính kết thúc nhưng có thời gian/điều kiện giữ đã được duyệt |
| DUE_FOR_REVIEW | Có mâu thuẫn/điều kiện chưa xác minh; cần owner |
| DUE_FOR_DELETION | Đủ điều kiện đưa vào workflow xóa |
| DELETION_QUEUED | Đã lập tác vụ, chưa thực thi |
| DELETE_PARTIAL | Một số nơi xử lý xong, số khác lỗi |
| DELETED_VERIFIED | Đã đối chiếu theo phạm vi được giám sát |
| RESTRICTED_OR_HELD | Giữ theo điều kiện cụ thể, không dùng ngoài scope |

**Không đánh đồng** “đã vào queue xóa” với “đã xóa”. Cũng không cho phép record hết hạn tiếp tục bị xuất ra bên thứ ba trong lúc job xóa chờ xử lý.

### SLA thực thi

Tổ chức phải định nghĩa độ trễ xử lý và cơ chế bảo vệ trong thời gian chuyển trạng thái; nghĩa vụ pháp lý hoặc thời hạn xử lý quyền có thể yêu cầu khác nhau. Một SLA nội bộ không được dùng để thay thế hạn pháp luật.

## 16. Retention schedule: chính sách được chuẩn hóa thành dữ liệu

Một retention schedule tốt cho phép các hệ thống tra cứu rule và để auditor hiểu vì sao một loại dữ liệu còn tồn tại.

### Các trường đề xuất

| Trường | Mục tiêu |
| --- | --- |
| rule_id và policy_version | Tính truy vết/hiệu lực |
| purpose_id / activity_id | Liên kết hoạt động xử lý |
| dataset_ref và field_scope | Những dữ liệu thực sự chịu rule |
| subject_group | Đối tượng dữ liệu, kể cả người thứ ba |
| legal_or_business_justification | Lý do đã được review |
| trigger_type | Collected, completed, closed, terminated, event khác |
| trigger_source | Hệ thống/nguồn mốc đáng tin |
| period_or_end_condition | Thời hạn/điều kiện cụ thể được phê duyệt |
| exceptions/hold_refs | Quy tắc giữ riêng và người quyết định |
| end_action | Delete, restrict, transform/anonymize, archive |
| downstream_locations | Search, data lake, vendor, backup, logs |
| owner/approver | Trách nhiệm của quyết định |
| implementation_ref | Job/service thực thi |
| evidence_ref | Test, audit, deletion verification |
| reassessment_trigger | Schema, luật, purpose, vendor, hợp đồng đổi |

### Retention inventory khác data inventory

**Data inventory** biết dữ liệu nằm ở đâu và liên quan ai. **Retention inventory/schedule** biết vì sao được giữ, rule nào áp dụng, khi nào hết và hệ thống phải làm gì. Hai tài liệu cần liên kết theo ID, không làm hai bảng độc lập rồi mỗi bảng có owner khác và nội dung mâu thuẫn.

### Trường không rõ phải được đánh dấu

Unknown trigger, unknown subprocessor hoặc unknown obligation là vấn đề **cần khắc phục**, không thể thay bằng một thời hạn cực dài để hệ thống “an toàn khỏi xóa nhầm”.

## 17. Gắn quy tắc với data lineage và bản sao

Một trường email xuất hiện trong:

~~~mermaid
flowchart LR
    A["Account service"] --> B[("Primary DB")]
    B --> C["Event stream / queue"]
    C --> D[("Data warehouse")]
    B --> E["Search index"]
    B --> F[("Backup")]
    C --> G["Notification vendor"]
    D --> H["Analytics features"]
    B --> I["Support tool"]
~~~

### Vì sao data lineage quan trọng?

- Dữ liệu raw ở primary DB có thể hết hạn nhưng data warehouse vẫn còn full events.
- Queue/DLQ có bản tin cũ và có thể được replay sau khi người dùng đã rút lựa chọn.
- Search index hoặc cache có thể phục vụ query ngay cả khi DB chính đã xóa.
- Vendor có bản sao và subprocessor không tự biết trạng thái mới từ source.
- Feature hoặc model được tạo từ dữ liệu cá nhân có thể còn liên kết/ghi nhớ thông tin nguồn.
- Backup/restore có thể tái sinh record và policy trạng thái cũ.

### Phải có hành động cho từng nơi

Một rule không hoàn chỉnh nếu chỉ ghi “DELETE FROM users”. Cần biết **đường dữ liệu và các thành phần chịu retention**, bao gồm những nơi không do cùng một team vận hành. Mỗi nơi có thể áp dụng cách xử lý khác nhau theo mục đích, khả năng kỹ thuật và nghĩa vụ.

### Lineage có thể bất toàn

Đừng tuyên bố đã xóa mọi nơi nếu inventory chưa bao phủ notebook, screenshot, file export hoặc nhà cung cấp. Ghi **PARTIAL/UNVERIFIED**, điều tra và phân người phụ trách.

## 18. Dữ liệu dẫn xuất, tổng hợp và pseudonymization

### 18.1. Dữ liệu dẫn xuất

Từ lịch sử click của học viên, hệ thống tính “nguy cơ bỏ học” hoặc hồ sơ sở thích. Mặc dù không còn tên, score vẫn có thể gắn với user_ref hoặc tài khoản và vẫn thuộc phạm vi bảo vệ dữ liệu cá nhân.

### 18.2. Aggregate

Một bảng “80% học viên hoàn thành” có thể không liên kết người cụ thể, nhưng nhóm rất nhỏ hoặc các tổ hợp lọc có thể suy ngược cá nhân. Việc giữ lâu hơn cho thống kê chỉ nên diễn ra sau đánh giá **mức nhận diện và điều kiện xử lý**.

### 18.3. Synthetic

Fixture nhân tạo độc lập với người thật giúp giảm nhu cầu giữ production dataset trong dev/QA. Một synthetic generator đã học trên dữ liệu thật vẫn cần đánh giá khả năng ghi nhớ/tái tạo và mục đích sử dụng nguồn thật.

### 18.4. Hash hoặc token

Stable hashed ID và tokenization có thể vẫn cho phép liên kết dữ liệu theo người. Nếu còn mapping key hoặc nguồn đối chiếu, không mặc nhiên coi chúng là dữ liệu đã ẩn danh; retention theo mục đích liên quan vẫn phải được xem xét.

### 18.5. Khi chuyển từ raw sang aggregate

Quyết định có thể là: raw events chỉ giữ khi còn cần debug/logic, tạo aggregate đủ phục vụ thống kê rồi xử lý raw; nhưng **aggregation không phải cớ kéo dài giữ raw** để “nếu sau này cần tính lại”.

## 19. Bản ghi nhiều chủ thể và quan hệ dữ liệu

Một ticket hỗ trợ có thể chứa học viên, người giám hộ, giáo viên và người ngoài hệ thống. Một hóa đơn có bên mua và người nhận. Nếu “xóa theo account” chỉ xét chủ thể đăng nhập, có thể **bỏ sót bản ghi liên quan đến cá nhân khác**.

### Câu hỏi cho mọi activity

1. Những người nào xuất hiện trong record, text, attachment và metadata?
2. Chủ thể nào có quyền đối với phần dữ liệu nào?
3. Một yêu cầu xóa/hạn chế từ người A ảnh hưởng tới thông tin của B ra sao?
4. Có cần giữ một phần vì quyền hoặc nghĩa vụ đối với bên khác không?
5. Retention rule có làm lộ B khi export trả cho A không?

**Không thực hiện xóa toàn row khi có khả năng gây mất thông tin của người khác cần giữ hợp lệ**, cũng không giữ toàn bộ record chỉ vì một trường liên quan người khác. Thiết kế field/record-level scope và workflow review khi có xung đột.

## 20. Khi mục đích chuyển từ vận hành sang phân tích hoặc AI

Một dataset thu để vận hành học tập có thể được Product đề nghị dùng để phân tích, nghiên cứu hoặc training model. Đây không chỉ là câu hỏi “giữ bao lâu” mà còn là **đổi hoặc bổ sung mục đích xử lý**.

### Quy trình đúng hơn

| Bước | Câu hỏi |
| --- | --- |
| 1. Đề xuất | Insight/model nào cần đạt và vì sao dữ liệu hiện có cần? |
| 2. Minimization | Có thể dùng synthetic, aggregate, sample đã đánh giá hoặc feature tối thiểu không? |
| 3. Privacy/Legal | Hoạt động thứ cấp có điều kiện phù hợp, minh bạch và quyền ra sao? |
| 4. Data governance | Dataset/fields/purpose mới và retention mới cần không? |
| 5. Security | Ai được truy cập, environment, vendor, API egress, logs? |
| 6. Implementation | Có thể tách data store/truy cập và xóa raw đúng hạn không? |
| 7. Review | AI vendor có lưu prompt, embedding, checkpoints hoặc dùng cho training riêng không? |

### Không áp chiến thuật “đặt tên mới là có quyền giữ mới”

Đổi bảng progress_events thành research_events, hoặc copy data lake sang notebook rồi gắn “R&D”, **không tạo quyền lưu mới**. Mọi hoạt động cần đánh giá riêng về mục đích, điều kiện và thời hạn.

### Model artifact và retention

Model có thể ghi nhớ dữ liệu nguồn hoặc có output liên kết tới cá nhân, dù không lưu raw row. Cần xem training data, feature store, embedding, checkpoint, evaluation logs, serving cache và quyền/xóa trong phạm vi áp dụng; không tự suy rằng xóa source table đồng nghĩa đã xử lý toàn bộ ảnh hưởng.

## 21. Backup, snapshot và khôi phục: thời hạn thường bị hiểu sai

Backup được tạo để phục hồi tính sẵn sàng, không phải kho lưu nghiệp vụ có thể tự giữ mọi dữ liệu vô thời hạn. Đồng thời, **xóa tức thì một bản ghi khỏi mọi bản backup bất biến** có thể có giới hạn kỹ thuật và nghĩa vụ riêng; cần cách quản trị thực tế dựa trên quy định áp dụng, thay vì hứa “xóa mọi bản sao ngay” mà không thể kiểm chứng.

### 21.1. Ba loại dữ liệu phải phân biệt

| Loại | Dùng để làm gì? | Câu hỏi retention |
| --- | --- | --- |
| Active data | Phục vụ truy cập nghiệp vụ hiện tại | Purpose còn hiệu lực không? |
| Backup/snapshot | Phục hồi khi hỏng hoặc sự cố | Thời hạn backup nào được biện minh, ai có thể restore? |
| Archive hạn chế | Giữ phần dữ liệu còn nghĩa vụ trong điều kiện riêng | Ai có quyền, khi nào review/xóa? |

Không dùng backup làm kho tra cứu hồ sơ người dùng cho mục đích mới. Không coi việc không dễ xóa individual records trong backup là lý do kéo dài backup mãi mãi.

### 21.2. Restore guard

Một snapshot từ tháng trước có thể chứa bản ghi đã được xóa/hạn chế hợp lệ tuần này. Khi phục hồi, cần **đối chiếu trạng thái mới** trước khi cho dữ liệu cũ trở lại luồng xử lý:

1. Khôi phục trong môi trường và quyền phù hợp; ngăn phát email/webhook hoặc replay dữ liệu tùy tiện.
2. Kiểm tra những quyết định xóa, hạn chế, thay đổi purpose/consent/hold sau thời điểm snapshot.
3. Áp dụng lại hành động cần thiết hoặc cơ chế bảo vệ tương đương.
4. Kiểm tra dịch vụ/cache/index và queue không đưa dữ liệu đã hết hạn trở lại.
5. Chạy negative tests và xác minh trước khi mở môi trường phục vụ hoạt động thật.

### 21.3. Lưu lượng backup và thời hạn nghiệp vụ khác nhau

Một hệ thống có thể quyết định backup có thời gian tồn tại riêng vì tính sẵn sàng, nhưng **nghĩa vụ về xóa, hạn chế, truy cập, quyền, bảo vệ và phục hồi vẫn cần thiết kế**. Đừng lấy backup retention thay thế retention của dữ liệu active.

### 21.4. Metadata audit về xóa

Để chứng minh xử lý, có thể cần giữ bản ghi audit tối thiểu về **dataset, rule, thời điểm, outcome**. Audit này cũng có mục đích, retention và quyền riêng. Không giữ cả payload đã xóa trong audit dưới nhãn “bằng chứng”.

## 22. Event stream, queue, DLQ và dữ liệu tồn đọng

Một job marketing có thể được enqueue khi đủ điều kiện rồi chờ do vendor outage. Trong thời gian chờ, người dùng rút đồng ý; nếu worker phát event cũ mà không kiểm tra, hệ thống có thể xử lý trái phạm vi. Đây vừa là lỗi **purpose limitation** vừa là lỗi **retention và lifecycle**.

### Điểm kiểm soát

- Producer chỉ ghi dữ liệu cần thiết, không serialize toàn bộ hồ sơ.
- Message mang metadata có thẩm quyền như purpose_ref, tenant_ref, policy_version và schema_version.
- Queue và DLQ có owner, access control và retention/TTL được duyệt.
- Worker recheck điều kiện tại điểm đọc/xuất/gửi khi cần; không dùng trạng thái cũ làm quyền vĩnh viễn.
- Redrive kiểm tra lại event age, version, subject status và recipient.
- Duplicate/retry không kéo dài thời hạn hoặc tạo thêm bản sao ngoài phạm vi.
- Có runbook cho backlog hết hạn, policy service outage và DLQ bị tồn quá mức.

### Bảng quyết định

| Trường hợp | Hành vi hợp lý |
| --- | --- |
| Message mới, scope và điều kiện còn hợp lệ | Tiếp tục theo contract |
| Message quá hạn theo policy | Không phát; xử lý cleanup/audit |
| Purpose đã kết thúc | Không phát dữ liệu cho purpose đó |
| Điều kiện không xác minh được | Chặn/review hoạt động có điều kiện, không fail-open |
| Event replay sau khi đã xóa/hạn chế | Không tái sinh xử lý sai |
| Message có nghĩa vụ riêng còn hợp lệ | Đánh giá theo operation tương ứng, không áp consent marketing toàn cục |

**Cảnh giác:** TTL của queue là chính sách kỹ thuật, không tự quyết thời hạn giữ PII ở vendor hoặc hệ thống nguồn; cùng một event có thể đã được sao chép sang nhiều nơi.

## 23. Log, telemetry và hồ sơ điều tra

Log thường được tạo “tự động” nhưng vẫn có thể chứa IP, user ID, URL có token, request body, device metadata, nội dung tìm kiếm hoặc error stack trace.

### 23.1. Mục đích logging phải cụ thể

| Mục đích log | Dữ liệu tối thiểu cần xem | Quyết định retention |
| --- | --- | --- |
| Debug lỗi API | Error code, trace ID, timestamp, service version | Cần chi tiết trong bao lâu để xử lý lỗi? |
| Security monitoring | Metadata truy cập/chặn/đăng nhập cần thiết | Cần bao lâu cho phát hiện/điều tra theo rủi ro? |
| Audit quyền dữ liệu | Workload, operation, policy version, outcome | Cần bằng chứng gì và đến mốc nào? |
| Product analytics | Số liệu theo event/nhóm đã đánh giá | Có thể aggregate sớm để bỏ raw? |
| DSAR case | Case state, scope, kết quả | Quy trình quyền và nghĩa vụ giữ riêng |

### 23.2. Hai loại log giống tên vẫn có rule khác

Một access log phục vụ bảo mật và một clickstream phục vụ nghiên cứu hành vi không nên được “gộp” vì cùng được gửi tới observability platform. Nếu hai loại cùng nằm trong một index, cần tách index/purpose hoặc áp dụng field/rule riêng.

### 23.3. Giảm dữ liệu từ đầu

Đừng ghi toàn bộ request body rồi trông chờ job xóa sau. Thiết kế structured logging, redaction và field allowlist theo mục đích, có kiểm tra bằng test canary giả lập. Hạn chế quyền xem và export log.

### 23.4. Bằng chứng không phải hồ sơ gốc

Để chứng minh một yêu cầu đã được xử lý, chỉ cần audit metadata thích hợp, không tự giữ bản gốc của giấy tờ hoặc ticket nhạy cảm ở log kiểm toán vô thời hạn.

## 24. SaaS, processor và dữ liệu ở bên thứ ba

Khi dữ liệu được gửi sang email provider, analytics SDK, CRM, helpdesk, AI API hoặc cloud, retention không dừng ở database nội bộ.

### Mỗi bên nhận cần kiểm tra

| Nội dung | Câu hỏi |
| --- | --- |
| Mục đích | Bên nhận dùng dữ liệu theo chỉ dẫn hay có mục đích độc lập? |
| Vai trò | Controller/processor/subprocessor hoặc vai trò theo luật phù hợp? |
| Scope | Trường/bản ghi nào đã nhận, có dữ liệu người thứ ba? |
| Retention | Kết thúc dịch vụ, log, cache, backup và dữ liệu dẫn xuất ra sao? |
| Quyền | Có API/quy trình hỗ trợ xóa, sửa, hạn chế, trích xuất không? |
| Onward transfer | Bên nào khác nhận tiếp và ở đâu? |
| Báo cáo | ACK, EXECUTED, VERIFIED có được phân biệt không? |
| Incident | Khi có sự cố, vendor hỗ trợ điều tra và khắc phục thế nào? |
| Offboarding | Sau hợp đồng, trả/xóa dữ liệu và thu hồi credential ra sao? |

**Không tự suy luận “vendor đã xóa” chỉ từ HTTP 202 hoặc một email xác nhận nhận yêu cầu.** Cần đối chiếu phạm vi thực hiện theo khả năng, hợp đồng và trách nhiệm áp dụng.

### Thời hạn của bên nhận có thể khác hệ thống nguồn

Có những record được giữ vì nghĩa vụ riêng hợp lệ của một bên. Cần phân biệt vai trò và trách nhiệm, không gửi lệnh xóa không có thẩm quyền đến một controller độc lập, cũng không bỏ qua yêu cầu phù hợp đối với processor theo chỉ dẫn.

### Khi vendor dùng dữ liệu cho mục đích mới

Nếu một SaaS thêm AI training hoặc secondary analytics, đây có thể là hoạt động xử lý riêng; retention rule của hoạt động cũ không tự cho phép giữ cho hoạt động mới. Review purpose, điều kiện, minh bạch, dữ liệu và hợp đồng trước khi mở luồng.

## 25. Giao diện người dùng và minh bạch về thời hạn

Một người dùng thường không biết retention schedule nội bộ. Tuy nhiên, quyền riêng tư đòi hỏi tổ chức **thông tin rõ về các mục đích và thời gian lưu hoặc tiêu chí xác định thời hạn** theo luật áp dụng.

### Thiết kế thông báo dễ hiểu

Thay vì:

> “Chúng tôi lưu dữ liệu trong thời hạn cần thiết theo quyết định của công ty.”

Cần cân nhắc diễn đạt cụ thể hơn, phù hợp với quy tắc đã xác minh:

> “Thông tin tiến độ được sử dụng để bạn tiếp tục khóa học. Khi mục đích này kết thúc, chúng tôi áp dụng quy tắc lưu/xóa tương ứng; một số thông tin chứng từ hoặc hồ sơ pháp lý có thể được giữ riêng trong phạm vi nghĩa vụ. Chi tiết về tiêu chí và cách yêu cầu quyền được trình bày tại thông báo.”

Đây chỉ là **hướng diễn đạt**, không phải mẫu thông báo đã được duyệt. Tổ chức phải thông tin đủ cụ thể theo quy định và đúng cách xử lý thực tế; không hứa xóa toàn bộ ngay nếu còn nghĩa vụ giữ hoặc giới hạn backup đã được xử lý bằng cơ chế phù hợp.

### Tránh “dark pattern”

Không ẩn mục đích phụ trong một câu chung chung, không cố làm khó việc rút lựa chọn để kéo dài dữ liệu, không tự chọn “giữ lâu hơn” khi người dùng không phản hồi. UX và backend phải thống nhất.

## 26. Kiến trúc tham chiếu: retention control plane

~~~mermaid
flowchart TD
    OWN["Data Owner + Privacy/Legal<br/>Purpose and policy approvals"] --> REG[("Retention rule registry<br/>Versioned")]
    INV[("Data inventory + lineage")] --> REG
    REG --> DEC["Retention decision engine<br/>purpose + scope + conditions"]
    SRC[("Primary databases")] --> DEC
    H["Authorized hold registry"] --> DEC
    Q["DSAR / choice / lifecycle events"] --> DEC
    DEC --> JOB["Scoped retention jobs"]
    JOB --> SRC
    JOB --> IDX[("Search / cache / warehouse")]
    JOB --> VEN["Vendor / subprocessor"]
    JOB --> BK["Backup / restore guard"]
    JOB --> AUD[("Minimal evidence registry")]
    AUD --> REV["Reconciliation + monitoring"]
    REV -.-> OWN
~~~

### Các nguyên tắc

1. **Một nguồn điều hành rule có version** và phân quyền chặt chẽ; không để mỗi service hardcode một duration riêng không đồng bộ.
2. **Data inventory/lineage** biết dữ liệu đi đâu, ai quản lý và biến đổi thành gì.
3. **Decision engine** không xóa dựa trên ngày đơn lẻ khi còn purpose/hold/ngoại lệ chưa được xử lý.
4. **Job thực thi có scope** theo dataset, tenant, subject, purpose; không chạy bằng tài khoản admin vô hạn.
5. **Reconciliation** phân biệt đã gửi lệnh, đã thực thi ở mỗi nơi và đã xác minh.
6. **Audit registry** giữ metadata cần giải trình chứ không giữ PII đã xóa.
7. **Sự cố và trạng thái chưa rõ** phải có owner và đường xử lý, không tự chuyển sang COMPLETED.

### Không có “một nút xóa tất cả” chung cho mọi hệ thống

Mỗi loại storage có API, tính nhất quán, khả năng ghi/xóa và nghĩa vụ khác nhau. Kiến trúc cần **hợp đồng thực thi** theo từng adapter, trường hợp trả lỗi, replay, backup và quyền kiểm tra kết quả.

## 27. Mẫu YAML retention policy gắn mục đích

Đây là **mẫu quản trị giả lập, chưa được phê duyệt pháp lý hoặc cấp quyền vận hành production**. Duration ví dụ được biểu diễn như một quyết định phải điền từ rule đã được duyệt, không tự chọn số chung.

~~~yaml
policy_id: "RET-LEARN-PROGRESS-DEMO"
policy_version: 3
service_name: "SECURITY_DATA_PROTECTION_PRIVACY"
module_area: "data-retention"
title: "Liên kết thời hạn với mục đích"
owner:
  business: "Learning Product"
  data: "Learning Data Steward"
  privacy_legal: "Privacy Office"
  engineering: "Data Platform"
activity:
  purpose_id: "P-LEARN"
  activity_id: "ACT-COURSE-PROGRESS"
  processing_conditions_ref: "PENDING_REVIEW"
data_scope:
  datasets:
    - "DS-LEARN-PROGRESS"
  subject_groups:
    - "learners"
  allowed_fields:
    - "learner_ref"
    - "course_ref"
    - "progress_state"
  excluded_for_purpose:
    - "support_free_text"
    - "payment_details"
retention:
  trigger: "course_purpose_closed"
  trigger_source: "trusted-course-service"
  duration_after_trigger: "PENDING_APPROVED_RULE"
  early_termination_review:
    - "verified_erasure_request"
    - "account_lifecycle_change"
    - "processing_condition_change"
  no_automatic_extension_from:
    - "background_sync"
    - "marketing_campaign"
  end_action: "DELETE_OR_RESTRICT_PER_SCOPE"
holds:
  require_authorized_hold_registry: true
  hold_scope_must_be_specific: true
  release_requires_re_evaluation: true
locations:
  primary_db: "PENDING_INVENTORY"
  cache_search: "PENDING_INVENTORY"
  warehouse: "PENDING_INVENTORY"
  event_queue_dlq: "PENDING_INVENTORY"
  vendors: "PENDING_INVENTORY"
  backup_restore: "PENDING_INVENTORY"
execution:
  identity: "svc-retention-demo"
  least_privilege: true
  version_check_before_effect: true
  idempotent_operations: true
  dry_run_before_high_risk_change: true
  record_per_location_results: true
  fail_safe_on_unknown_hold_or_policy: true
verification:
  positive_tests_required: true
  negative_tests_required: true
  reconciliation_required: true
  evidence_contains_no_raw_personal_data: true
approval:
  data_owner: "PENDING"
  privacy_legal: "PENDING"
  security: "PENDING"
  release_status: "NOT_APPROVED_FOR_PRODUCTION"
change_triggers:
  - "new_purpose_or_field"
  - "new_vendor_or_storage"
  - "change_in_law_or_contract"
  - "new_hold_or_exception"
  - "restore_or_incident"
~~~

### Những điều bản mẫu cố ý không tự xác định

- Không tự đặt thời hạn từ trí nhớ hoặc suy từ tên dataset.
- Không suy ra một consent chung cho mọi hoạt động.
- Không cho trạng thái PENDING biến thành ALLOW.
- Không coi “DELETE_OR_RESTRICT” là lệnh duy nhất; cần quyết định chính xác theo scope và luật.
- Không lưu tên/email hoặc raw hồ sơ vào policy inventory.

**Policy-as-code chỉ có giá trị nếu được gắn vào enforcement points thật**, có version, phê duyệt, test và kiểm soát quyền sửa. Một file YAML đẹp không ngăn được backup hoặc vendor tiếp tục giữ PII.

## 28. Giả mã TypeScript: quyết định giữ/xóa theo mục đích

Các hàm dưới đây là **giao diện trừu tượng**, không phải mã có thể chạy trực tiếp trong production. Mục tiêu là tránh quyết định chỉ bằng một trường expires_at và tránh fail-open khi thiếu căn cứ giữ.

~~~typescript
type PurposeRef = string;
type DatasetRef = string;
type SubjectRef = string;

type RetentionContext = {
  datasetRef: DatasetRef;
  recordRef: string;
  subjectRef: SubjectRef;
  tenantRef: string;
  now: Date;
};

type ActiveJustification = {
  purposeId: PurposeRef;
  fieldScope: string[];
  validUntil?: Date;
  reasonRef: string;
  policyVersion: number;
};

type Decision =
  | { kind: "KEEP_SCOPED"; reasons: ActiveJustification[] }
  | { kind: "DELETE_SCOPED"; fields: string[]; version: number }
  | { kind: "RESTRICT_AND_REVIEW"; reason: string };

async function retentionDecision(
  input: RetentionContext
): Promise<Decision> {
  const policy = await loadApprovedVersionedPolicy(input.datasetRef);
  if (!policy) {
    return { kind: "RESTRICT_AND_REVIEW", reason: "NO_POLICY" };
  }

  const triggers = await loadTrustedLifecycleEvents(
    input.tenantRef, input.subjectRef, input.recordRef
  );
  if (!triggers.complete) {
    return { kind: "RESTRICT_AND_REVIEW", reason: "UNKNOWN_TRIGGER" };
  }

  const holds = await loadVerifiedActiveHolds(input);
  if (holds.unavailable || holds.ambiguous) {
    return { kind: "RESTRICT_AND_REVIEW", reason: "HOLD_UNVERIFIED" };
  }

  const purposes = await evaluateEveryApplicablePurpose(
    input, policy, triggers, holds
  );
  if (!purposes.complete) {
    return { kind: "RESTRICT_AND_REVIEW", reason: "PURPOSE_UNVERIFIED" };
  }

  // Quyền giữ là theo trường/phạm vi, không giữ tất cả vì một purpose.
  const active = purposes.activeJustifications;
  if (active.length > 0) {
    return { kind: "KEEP_SCOPED", reasons: active };
  }

  return {
    kind: "DELETE_SCOPED",
    fields: policy.fieldsEligibleForDeletion,
    version: policy.version
  };
}

async function runScopedRetentionJob(
  input: RetentionContext
) {
  let decision: Decision;
  try {
    decision = await retentionDecision(input);
  } catch {
    decision = {
      kind: "RESTRICT_AND_REVIEW",
      reason: "POLICY_DEPENDENCY_FAILED"
    };
  }

  await auditDecisionMetadataOnly(input, decision);
  if (decision.kind === "RESTRICT_AND_REVIEW") {
    await blockUnreviewedSecondaryUse(input);
    await createReviewTask(input, decision.reason);
    return;
  }
  if (decision.kind === "KEEP_SCOPED") {
    await enforcePurposeSpecificAccess(input, decision.reasons);
    return;
  }
  // Thực tế phải chống race/TOCTOU, recheck và transaction/versions.
  await executeIdempotentDeletionByFieldAndLocation(
    input, decision.fields, decision.version
  );
  await reconcilePerLocationEvidence(input);
}
~~~

### Bốn điểm khó mà pseudocode chưa giải quyết

1. **Tính thời gian đúng:** Calendar, timezone, sự kiện mở lại hoặc mốc pháp luật riêng cần quy tắc được kiểm thử.
2. **Race condition:** Purpose/hold mới hoặc yêu cầu quyền có thể thay đổi sau check; job cần recheck/transaction/version binding.
3. **Partial deletion:** Một hệ thống hoặc vendor lỗi; trạng thái phải phản ánh PARTIAL, retry có kiểm soát.
4. **Tính thật sự vô danh:** Không được gọi một phép hash/transform đơn giản là hoàn tất xóa/ẩn danh.

### Fail-safe không phải giữ vô thời hạn

Khi nguồn hold/policy không khả dụng, tránh xóa phá hủy không thể đảo ngược **và** tránh cho phép tiếp tục sử dụng dữ liệu ngoài mục đích. Đưa vào trạng thái hạn chế/review có owner, thời hạn xử lý và cơ chế escalation. Không biến sự cố dependency thành cờ KEEP_FOREVER.

## 29. Máy trạng thái cho quyết định retention

~~~mermaid
stateDiagram-v2
    [*] --> IN_USE
    IN_USE --> RETENTION_WINDOW: Mục đích chính kết thúc
    IN_USE --> RESTRICTED: Yêu cầu quyền / chính sách thay đổi
    RETENTION_WINDOW --> DUE_FOR_DELETION: Hết điều kiện giữ
    RETENTION_WINDOW --> HELD: Hold hợp lệ theo scope
    HELD --> RETENTION_WINDOW: Hold được giải phóng và review lại
    DUE_FOR_DELETION --> DELETING: Job nhận quyền và recheck
    DUE_FOR_DELETION --> RESTRICTED: Phát hiện mâu thuẫn/điều kiện mới
    RESTRICTED --> RETENTION_WINDOW: Review cho phép giữ theo scope
    RESTRICTED --> DUE_FOR_DELETION: Review kết luận đủ điều kiện xóa
    DELETING --> PARTIAL: Lỗi một nơi
    PARTIAL --> DELETING: Retry/reconcile được phê duyệt
    DELETING --> VERIFIED: Đối chiếu kết quả đủ phạm vi
    VERIFIED --> [*]
~~~

### Diễn giải

- IN_USE phản ánh **mục đích đang hoạt động**, không chứng minh mọi purpose hoặc mọi field đều cần.
- HELD là một trạng thái giữ theo scope; không cho phép sử dụng cho mục đích khác.
- DUE_FOR_DELETION là điều kiện eligibility, không phải bằng chứng đã xóa.
- PARTIAL có owner và cách xử lý; không bị chuyển thành VERIFIED chỉ vì một service trả HTTP 200.
- VERIFIED là kết quả **trong phạm vi hệ thống được kiểm chứng**, không phải tuyên bố không còn bất kỳ bản sao chưa biết nào.

## 30. Lịch vận hành: batch, event-driven hay kết hợp?

### 30.1. Batch định kỳ

Job quét các record đến hạn theo rule. Dễ tổ chức và có thể hiệu quả trên dữ liệu lớn, nhưng cần thiết kế **độ trễ, tải, race, audit, retry** và hành vi cho dữ liệu hết mục đích trong khoảng chờ.

### 30.2. Event-driven

Khi ticket đóng hoặc người dùng rút lựa chọn, hệ thống phát event kích hoạt đánh giá retention. Phản ứng nhanh hơn nhưng có thể bị **duplicate, mất message, sai thứ tự hoặc consumer không chạy**.

### 30.3. Kết hợp

Dùng event để cập nhật trạng thái và quét định kỳ để phát hiện record quá hạn, thiếu trigger, job lỗi, bản sao tồn đọng và event bị bỏ sót.

### 30.4. Cần tính đến quy mô

Xóa hàng triệu bản ghi có thể ảnh hưởng database performance và chỉ mục. Thiết kế chunking, rate limit, lock, transaction scope, idempotency và rollback/compensation phù hợp. Nhưng **khó xóa** không phải căn cứ tự động để giữ vô hạn.

### 30.5. Không dùng last_seen làm timestamp duy nhất

Nếu background job tự cập nhật last_seen thì trigger bị gia hạn liên tục. Nên định nghĩa sự kiện nghiệp vụ có thẩm quyền, không để một task vận hành quyết định tuổi dữ liệu.

## 31. Giám sát drift, cảnh báo và bằng chứng

Chính sách retention có thể đúng tại thời điểm thiết kế rồi trở nên không chính xác sau khi hệ thống thêm một trường, vùng dữ liệu mới, vendor hoặc mục đích khác.

### 31.1. Những thay đổi cần xem lại

- Một API bắt đầu thu thêm địa chỉ, thông tin thiết bị hoặc trường nhạy cảm.
- Data lake/warehouse thêm bảng dữ liệu raw từ production.
- Vendor mới nhận bản sao hoặc subprocessor đổi nơi lưu.
- Queue tăng retry TTL, DLQ giữ lâu hơn hoặc có dữ liệu mới.
- Hệ thống thêm AI training, feature store hoặc model artifacts.
- Backup/DR được chuyển sang vùng khác, retention riêng.
- Product thay quy trình đóng khóa học, ticket hoặc tài khoản.
- Pháp luật, hợp đồng, quyền chủ thể hoặc rule ngành thay đổi.
- Data Owner nghỉ/chuyển nhóm, job xóa không còn người giám sát.

### 31.2. Các chỉ số vận hành

| Chỉ số | Ý nghĩa | Điểm cần tránh |
| --- | --- | --- |
| % datasets có rule gắn purpose | Độ bao phủ retention schedule | Một rule gán bừa vẫn có thể sai |
| Số record quá hạn chưa xử lý | Backlog deletion hoặc review | Phân biệt hold hợp lệ và lỗi |
| Age của hàng đợi deletion | Tốc độ thực thi | Không dùng KPI để xóa dữ liệu phải giữ |
| % per-location deletion verified | Hiệu quả propagation | Không coi ACK là VERIFIED |
| Số purpose không có owner | Lỗ hổng quản trị | UNKNOWN không tự = hợp lệ |
| Số hold chưa review theo điều kiện | Nguy cơ giữ thừa | Hold có thể vẫn cần nhưng phải đánh giá |
| % vendor có lifecycle evidence | Khả năng theo dõi bên nhận | Không chỉ dựa vào email chung |
| Số restore làm tái sinh dữ liệu | Chất lượng restore guard | Thiếu test không nghĩa bằng 0 |
| % thay đổi schema có retention review | Hạn chế drift | Review hình thức chưa đủ |
| Số log/queue quá hạn | Điểm sao chép thường bị bỏ quên | Không xóa mù quáng bằng chứng điều tra |

### 31.3. Audit tối thiểu

Để giải trình việc xử lý, ghi dữ liệu như **rule_id, policy_version, dataset_ref, count, operation, timestamp, result, owner, failure reason và evidence ref** trong phạm vi cần thiết. Không log raw hồ sơ vào hệ thống audit chỉ để chứng minh đã xóa.

### 31.4. Có thể kiểm tra từ ngoài hay không?

Một người độc lập phải kiểm chứng được:

1. Rule đúng version được áp dụng.
2. Eligibility được xác định từ trigger có thẩm quyền.
3. Legal hold hoặc purpose khác đã được xét.
4. Job thực thi đúng dataset, tenant, field.
5. Nơi downstream nhận và thực hiện operation.
6. Trạng thái được ghi là PASS/PARTIAL/FAIL/UNVERIFIED một cách trung thực.

## 32. Sự cố retention: xóa nhầm, không xóa và tái sinh dữ liệu

### 32.1. Ba nhóm sự cố

| Nhóm | Ví dụ | Nguy cơ |
| --- | --- | --- |
| **Over-retention** | Raw event và ticket tồn tại sau khi purpose kết thúc không có căn cứ giữ | Quyền riêng tư, bề mặt lộ dữ liệu và chi phí quản trị |
| **Under-retention/wrong deletion** | Job xóa chứng từ phải giữ hoặc record người khác | Mất bằng chứng/nghĩa vụ, ảnh hưởng quyền |
| **Resurrection/propagation failure** | Restore bản backup cũ hoặc replay DLQ tạo lại dữ liệu | Quyết định xóa/hạn chế bị vô hiệu hóa |

### 32.2. Runbook mười bước

1. **Nhận diện và phân loại:** Hệ thống, thời điểm, dataset, nhóm chủ thể, rule/version nào.
2. **Containment:** Dừng job gây nguy cơ, chặn luồng xuất/restore sai, khóa quyền theo nhu cầu.
3. **Bảo vệ bằng chứng:** Log metadata và cấu hình, tránh sao chép thêm PII.
4. **Xác định scope:** Record, tenant, fields, downstream, backup và vendor liên quan.
5. **Review nghĩa vụ:** Privacy/Legal xác minh quyền, yêu cầu pháp lý và việc cần thông báo nếu áp dụng.
6. **Khôi phục hoặc khắc phục:** Với xóa nhầm, xem phương án khôi phục hợp lệ; với giữ thừa, thực thi xử lý có kiểm soát.
7. **Kiểm tra bản sao:** Cache, search, warehouse, DLQ, support, AI, vendor và backup.
8. **Xác minh:** Đối chiếu per-location kết quả, phần lỗi và điểm chưa quan sát.
9. **Sửa nguyên nhân:** Rule, trigger, code, IAM, schema, approval và test.
10. **Đóng có trách nhiệm:** Tài liệu scope, kết quả, residual risk và owner, không tự kết luận tuyệt đối.

### 32.3. Khi xóa nhầm dữ liệu cần giữ

Không ngay lập tức khôi phục snapshot vào production và mở job bình thường: snapshot có thể chứa dữ liệu đã bị xóa hợp lệ hoặc quyền đã thay đổi. Chỉ restore theo phương án được đánh giá, có guardrail và re-apply những quyết định đã xảy ra sau snapshot.

### 32.4. Khi phát hiện retention quá dài

Đừng sửa số tháng trong policy rồi coi là xong. Phải định vị các bản sao đã phát sinh, dừng hoạt động xử lý ngoài mục đích, review điều kiện, thực thi xử lý, đánh giá sự cố/ảnh hưởng và kiểm chứng các nơi có liên quan.

## 33. Case study A — Khóa học kết thúc nhưng dữ liệu raw vẫn tăng

### Bối cảnh

Một nền tảng học cho phép học viên xem tiến độ và tải chứng chỉ. Hàng triệu click events được lưu để hiển thị “tiếp tục học” và phục vụ debug. Khi khóa hoàn thành, product chỉ cần xác nhận kết quả để hiển thị chứng chỉ, nhưng pipeline vẫn xuất mọi click sang warehouse vô thời hạn.

### 33.1. Phân biệt mục đích

| Dữ liệu | Mục đích | Cần giữ nguyên dạng không? |
| --- | --- | --- |
| Current progress state | Cho phép tiếp tục bài đang học | Cần khi khóa còn hoạt động, tùy nhu cầu |
| Final completion result | Chứng chỉ/xác minh kết quả | Có thể có purpose/retention riêng |
| Raw clickstream | Debug hành vi/tối ưu sản phẩm được đánh giá | Không tự cần giữ lâu như chứng chỉ |
| Diagnostic logs | Phát hiện lỗi/bảo mật | Trigger/retention riêng |
| Marketing audience | Chiến dịch theo điều kiện | Không giữ vì chứng chỉ còn tồn tại |

### 33.2. Cách thiết kế lại

1. Tách bảng progress state khỏi event history và certificate register.
2. Định nghĩa trigger course_completed_at cho hoạt động progress chi tiết nếu phù hợp; tránh lấy background_sync làm gia hạn.
3. Review nhu cầu debug theo cửa sổ thực tế và khả năng aggregate.
4. Cho analytics dùng aggregate hoặc synthetic khi đáp ứng mục đích.
5. Có rule riêng cho certificate/transaction nếu được đánh giá là cần giữ.
6. Xóa/hạn chế raw event tại warehouse và downstream khi đến hạn.
7. Kiểm tra dữ liệu cũ có còn trong DLQ, search, backups, notebook hoặc vendor.

### 33.3. Kiểm thử

- Khi course còn hoạt động, progress state hợp lệ vẫn hiển thị.
- Sau khi đến điều kiện kết thúc của raw events, warehouse không trả dữ liệu raw quá scope.
- Chứng chỉ vẫn hoạt động nếu có quyền giữ riêng phù hợp.
- Đóng account không tự giữ marketing audience.
- Restore backup cũ không tái tạo event đã xử lý xóa hợp lệ.

### 33.4. Bài học

**Một sản phẩm có nhiều loại dữ liệu và nhiều purpose ở các giai đoạn khác nhau.** Retention của chứng chỉ không tự kéo dài clickstream và logs.

## 34. Case study B — Đơn hàng đã hoàn thành và chứng từ giao dịch

### Bối cảnh

Ứng dụng thương mại lưu hồ sơ người mua, người nhận, địa chỉ giao hàng, ticket khiếu nại, lịch sử duyệt sản phẩm và thông tin hóa đơn. Người mua đóng tài khoản và yêu cầu xóa dữ liệu.

Một nhân viên trả lời “cần giữ giao dịch nên không xóa gì được”. Đây là cách nhìn quá rộng.

### 34.1. Phân rã scope

| Tập dữ liệu | Purpose gợi ý | Xử lý khi đóng tài khoản |
| --- | --- | --- |
| Credential đăng nhập | Quản lý account | Đánh giá xóa/thu hồi khi account kết thúc |
| Lịch sử xem sản phẩm | Cá nhân hóa/gợi ý | Chấm dứt theo purpose và điều kiện liên quan |
| Giao hàng đã hoàn thành | Thực hiện giao hàng/hỗ trợ | Xác định khi hết nhu cầu, dữ liệu nhiều chủ thể |
| Hóa đơn/chứng từ | Nghĩa vụ giao dịch/pháp lý | Giữ phần trường phải giữ theo luật, không tự giữ tất cả |
| Ticket tranh chấp | Hỗ trợ/tranh chấp | Trigger theo case/hold được xác minh |
| Marketing audience | Tiếp thị | Xóa/hạn chế ở nguồn và vendor theo scope |

### 34.2. Thiết kế chức năng

- Tách dữ liệu chứng từ khỏi hồ sơ marketing và dữ liệu hành vi.
- Đánh giá rõ người nhận hàng không có tài khoản có quyền liên quan.
- Mỗi record có transaction/case reference và retention trigger riêng.
- Có policy để phần cần giữ hợp lệ không bị dùng cho cá nhân hóa mới.
- Vendor giao vận và support phải có retention/rights workflow tương ứng.
- Audit phản ánh phần đã xóa, phần còn giữ có căn cứ và thời điểm review.

### 34.3. Test quan trọng

Không thể query marketing profile đã hết purpose sau khi account đóng, nhưng chứng từ hợp lệ theo phạm vi còn bảo toàn. DSAR export không tự trả dữ liệu người nhận khác ngoài quyền. Một hold đã kết thúc không được giữ ticket mãi mãi.

**Bài học:** “Một nghĩa vụ giữ tồn tại” không có nghĩa “mọi bản sao và mọi trường đều được giữ”.

## 35. Case study C — Log bảo mật và raw analytics

### Bối cảnh

Một doanh nghiệp dùng cùng observability cluster cho security logs và product clickstream. Mọi sự kiện được giữ theo cùng một cấu hình vì đội kỹ thuật muốn tiện điều tra. Log lỗi còn serialize toàn bộ HTTP body, có cả địa chỉ và số điện thoại.

### 35.1. Rủi ro

- Dữ liệu nhạy cảm xuất hiện trong log dù không cần thiết.
- Mục đích bảo mật được dùng để biện minh giữ lâu clickstream.
- Kẻ có quyền đọc dashboard nhìn thấy PII ngoài nhu cầu.
- Khi yêu cầu quyền hoặc retention hết hạn, không phân biệt event nào cần xóa.
- Backup và export dashboard tái tạo bản sao ngoài data inventory.

### 35.2. Đề xuất

1. Định nghĩa logging theo **purpose**: P-SECURITY, P-DEBUG và P-PRODUCT-ANALYTICS.
2. Redact payload tại điểm thu, dùng error code/trace ID thay raw body.
3. Tách index, quyền đọc, TTL và các loại audit cần giữ.
4. Đánh giá aggregate/sampling cho analytics; không tự giữ mọi user-level event.
5. Có test canary giả để kiểm tra log không chứa trường bị cấm.
6. Thiết kế xóa/hạn chế ở log store, query cache, export và backup theo khả năng/luật.
7. Ghi bằng chứng và nhận diện chính xác nơi không thể kiểm chứng.

### 35.3. Kết quả mong đợi

Nhóm Security vẫn có metadata cần phát hiện/điều tra theo chính sách đã duyệt; Product không tự có quyền xem log bảo mật có PII; dữ liệu raw analytics không còn bị giữ chỉ vì cùng cluster.

## 36. Case study D — Ticket hỗ trợ, AI SaaS và retention của vendor

### Bối cảnh

Đội Support dùng AI SaaS để tóm tắt ticket. Ticket có nội dung người dùng, dữ liệu người thân và file đính kèm. Case đã đóng nhưng một bản input, output, embedding và log tồn tại tại vendor. Một cập nhật cấu hình bật “model improvement”.

### 36.1. Những câu hỏi phải tách

| Mục | Câu hỏi |
| --- | --- |
| Support purpose | Ticket còn cần giữ trong bao lâu kể từ đóng case? |
| AI inference | Có cần gửi raw full ticket hay chỉ phần giảm dữ liệu? |
| Training/model improvement | Đây có phải mục đích khác, đã đánh giá điều kiện chưa? |
| Data scope | Người thứ ba/attachment nào không cần gửi? |
| Vendor retention | Input/output/log/embedding/checkpoint giữ thế nào? |
| Rights | Khi có yêu cầu xóa, vendor và subprocessor xử lý ra sao? |
| Evidence | Có phân biệt ACK, executed và verified không? |

### 36.2. Phương án

1. Dùng ticket synthetic để thử tích hợp và đo chất lượng.
2. Giảm hoặc che thông tin thừa, không gửi attachment mặc định.
3. Review từng activity inference/training; không tự chuyển purpose.
4. Có data-sharing contract và retention/rights/offboarding theo scope.
5. Dừng hoạt động hoặc đổi mô hình xử lý nếu không đáp ứng được điều kiện.
6. Theo dõi output, embeddings, logs và model artifact có khả năng liên kết cá nhân.
7. Sau khi case kết thúc, áp dụng trigger riêng tại source và trao đổi với vendor theo quan hệ pháp lý tương ứng.

### 36.3. Bài học

**Đổi tên dữ liệu thành model output hoặc embedding không tự tạo thời hạn mới.** Cần đánh giá khả năng liên kết và mục đích của dữ liệu dẫn xuất.

## 37. Phân vai RACI trong việc xác định và thực thi retention

**R = thực hiện; A = chịu trách nhiệm cuối cho một quyết định cụ thể; C = tham vấn; I = được thông tin.** Bảng gợi ý này không tự thay cơ cấu phê duyệt và trách nhiệm pháp lý của tổ chức.

| Công việc | Product/Data Owner | Privacy/Legal | Security | Engineering/Data | SRE/Platform | QA/Ops |
| --- | --- | --- | --- | --- | --- | --- |
| Xác định mục đích và dữ liệu cần giữ | A/R | C | C | C | I | I |
| Xác minh nghĩa vụ, ngoại lệ và điều kiện pháp lý | C | A/R | C | C | I | I |
| Đặt trigger và đề xuất thời hạn theo mục đích | A về nhu cầu nghiệp vụ | C về điều kiện | C | R phân tích hệ thống | C | C |
| Phê duyệt retention rule theo thẩm quyền | A về nhu cầu | A riêng cho quyết định pháp lý | C | I | I | I |
| Xây data lineage, nơi lưu và bản sao | C | C | C | A/R | R hạ tầng | I |
| Triển khai policy engine và deletion adapters | C | C | C/Reviewer | A/R | R | R kiểm thử |
| Cấu hình backup, restore và quyền | I | C | A về tiêu chuẩn bảo mật | R tích hợp | R thực thi | C |
| Quản trị legal hold | C | A/R về lý do và scope | C | R phần công cụ | C | I |
| Điều phối DSAR và ngoại lệ | C | A về phạm vi/quyền | C | R xử lý | R hệ thống | R theo dõi |
| Kiểm chứng deletion per location | C | C | C | R | R | A/R chất lượng kiểm thử |
| Triage sự cố xóa/giữ sai | I | C | A/R kỹ thuật bảo mật theo scope | R | R | R |
| Quyết định nghĩa vụ thông báo/báo cáo | C | A/R | C bằng chứng | C | C | I |
| Offboarding vendor hoặc môi trường | A nhu cầu kinh doanh | C/A nghĩa vụ riêng | C | R dữ liệu | R hạ tầng | R đối chiếu |

**Lưu ý về hai chữ A:** Với mục có nhiều loại quyết định, hãy **tách thành các bước/decision RACI riêng** trong quy trình chính thức. Product không tự quyết bỏ nghĩa vụ giữ theo luật; Privacy/Legal không thay Engineering trong việc chứng minh job thực sự chạy và đúng scope.

### Nguyên tắc bốn mắt cho hành động rủi ro cao

Tác vụ xóa hàng loạt, giải phóng hold hoặc thay rule giữ chứng từ có thể cần người đề xuất và người phê duyệt khác nhau, có preview/dry-run, giới hạn scope và kiểm tra sau thực thi. Mục tiêu là giảm xóa nhầm và giữ thừa, không tạo thủ tục hình thức khiến dữ liệu quá hạn tiếp tục tồn tại không ai xử lý.

## 38. Sai lầm thường gặp và cách sửa

| Sai lầm | Vì sao gây vấn đề | Cách khắc phục |
| --- | --- | --- |
| “Giữ mãi vì dung lượng rẻ” | Không gắn thời gian với purpose | Retention schedule theo mục đích |
| Một thời hạn cho toàn database | Data categories có trigger/nghĩa vụ khác | Rule theo dataset/field/activity |
| Chỉ viết “khi không cần nữa” | Không có trigger đo được | Định nghĩa event end, owner, operation |
| Dùng created_at cho mọi loại bản ghi | Trùng với mốc nghiệp vụ không phải lúc nào đúng | Lựa chọn trigger theo activity |
| Bot cập nhật last_activity làm gia hạn mãi | Retention bị kéo dài không có nhu cầu | Phân biệt hoạt động thực với background |
| Xóa toàn row khi rút consent marketing | Có thể mất dữ liệu cho mục đích độc lập | Tách scope purpose và field |
| Giữ mọi dữ liệu vì còn một chứng từ | Lưu thừa thông tin không liên quan | Segregation, minimization, restricted access |
| Tạo hold không có owner/hạn review | Giữ vô hạn bằng cờ kỹ thuật | Hold registry có quyết định và release |
| Privacy chưa ký duyệt thì xóa hàng loạt | Mất dữ liệu phải giữ hợp lệ | REVIEW_REQUIRED với owner và gate |
| Policy lỗi thì KEEP_FOREVER | Over-retention bị che giấu | Hạn chế use, escalate và fix dependency |
| Trigger tự tính trong từng service | Rule không đồng nhất | Registry có version, contract rõ |
| Chỉ xóa primary DB | Warehouse, cache, vendor còn dữ liệu | Data lineage, adapters, reconciliation |
| Lưu PII thô trong audit xóa | Tạo bản sao mới của dữ liệu đã hết hạn | Metadata tối thiểu, retention riêng |
| Coi pseudonymized = anonymous | Vẫn có thể liên kết cá nhân | Đánh giá linkability và mapping keys |
| Bỏ quên model checkpoint/embedding | Dữ liệu dẫn xuất vẫn có thể liên quan cá nhân | ML data map và lifecycle |
| Xóa queue nhưng để DLQ vô hạn | Event chứa PII và có thể replay | TTL, review và safe redrive |
| Restore snapshot mà không áp trạng thái mới | Tái sinh dữ liệu đã xóa/hạn chế | Restore guard, post-restore validation |
| Coi HTTP 200 là vendor đã xóa | ACK không phải verified outcome | Outcome per vendor/location |
| Dùng thời hạn ví dụ như nghĩa vụ luật | Có thể sai ngành/khu vực | Legal review với nguồn chính thức |
| Dùng AI purpose để gia hạn mặc định | Secondary use chưa được đánh giá | New purpose review và minimization |
| Không đo deletion backlog | Không phát hiện việc không xóa | KPI, alert, owner, escalation |
| Không test sai tenant | Xóa nhầm dữ liệu người khác | Scoped authorization và negative tests |
| Không có rollback/incident runbook | Khó khắc phục xóa nhầm | Dry-run, guardrails và response plan |
| Chỉ so retention với database schema | Bỏ log, file, cloud export, support | Data discovery và lineage liên tục |
| Không cập nhật notice khi policy đổi | Thông tin tới chủ thể lệch với hành vi thực | Product/Privacy review và transparency |

### Quy tắc nhớ nhanh

**Không có mục đích thì không thể biện minh thời hạn; không có trigger thì không thể vận hành thời hạn; không có data lineage thì không thể chứng minh xử lý bản sao; không có evidence thì chưa thể khẳng định hoàn tất.**

## 39. Ma trận kiểm thử retention theo mục đích

Ưu tiên **negative tests** để chứng minh hệ thống **không giữ hoặc dùng dữ liệu ngoài scope**, đồng thời **không xóa dữ liệu còn nghĩa vụ hợp lệ**.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| RET-01 | Bản ghi còn purpose hợp lệ | Không xóa phần dữ liệu còn cần theo scope |
| RET-02 | Purpose kết thúc, không còn nghĩa vụ/hold | Chuyển đúng phần dữ liệu tới deletion workflow |
| RET-03 | Một bản ghi có purpose A và B | A kết thúc không tự giữ quyền use A vì B còn hiệu lực |
| RET-04 | Field chỉ phục vụ A đã hết hạn | Field được xử lý dù hàng còn field cho B |
| RET-05 | Không tìm thấy retention rule | Không tự xóa hủy hoại, tạo REVIEW_REQUIRED và chặn use ngoài scope |
| RET-06 | Trigger source thiếu hoặc không đáng tin | Không tự suy thời điểm; có task xử lý |
| RET-07 | Background job cập nhật last_seen | Không gia hạn retention nếu event không được cho phép |
| RET-08 | Ticket đóng rồi mở lại | Reopen xử lý đúng rule/phiên bản, không tự reset mọi trường |
| RET-09 | Course hoàn thành nhưng còn chứng chỉ độc lập | Raw progress xử lý theo rule; chứng chỉ theo rule riêng |
| RET-10 | Consent marketing rút, account còn hoạt động | Dừng purpose marketing, không phá đăng nhập hợp lệ |
| RET-11 | Yêu cầu xóa chưa xác minh danh tính | Không xóa dữ liệu người khác, vẫn tiếp nhận/theo dõi request |
| RET-12 | Yêu cầu xóa hợp lệ một phần | Xóa phần đủ điều kiện và giới hạn phần cần giữ |
| RET-13 | Legal hold hợp lệ có scope hẹp | Chỉ giữ đúng dataset/fields/case được duyệt |
| RET-14 | Legal hold bị giải phóng | Rule khác được đánh giá lại; không KEEP_FOREVER |
| RET-15 | Legal hold service timeout | Không xóa hủy hoại hoặc dùng dữ liệu tùy tiện, escalate |
| RET-16 | Policy version đổi lúc job đang chạy | Recheck/version binding ngăn thao tác theo rule cũ |
| RET-17 | Tenant A và B có cùng record_id | Không xóa/giữ nhầm tenant khác |
| RET-18 | Deletion worker có READ/DELETE vượt scope | IAM/operation constraints chặn |
| RET-19 | Xóa primary DB thành công, index lỗi | Trạng thái PARTIAL, retry có owner |
| RET-20 | Job retry cùng deletion operation | Idempotent, không gây side effect thứ cấp |
| RET-21 | Queue chứa event marketing cũ sau withdrawal | Không phát/replay trái điều kiện |
| RET-22 | DLQ tồn quá thời hạn được duyệt | Cảnh báo/cleanup có bằng chứng |
| RET-23 | Vendor API trả 202 cho xóa | Không gắn VERIFIED chỉ vì ACK |
| RET-24 | Vendor chỉ xử lý data chính, backup chưa được đánh giá | Case theo dõi trạng thái và ngoại lệ rõ |
| RET-25 | Backup cũ được restore | Không tái sinh dữ liệu đã xóa/hạn chế hợp lệ |
| RET-26 | Một file export trên laptop có dữ liệu quá hạn | Inventory/remediation bao phủ file |
| RET-27 | Log lỗi in email và raw request | Redaction/test phát hiện |
| RET-28 | Raw analytics hết purpose nhưng aggregate còn phù hợp | Không giữ raw chỉ vì aggregate cần |
| RET-29 | Dataset pseudonymized còn mapping key | Không coi là anonymous |
| RET-30 | Synthetic generator có rủi ro nhớ nguồn thật | Đánh giá model/dataset trước kết luận |
| RET-31 | Free-text có dữ liệu người thứ ba | Không dùng rule account owner để xóa/giữ tùy ý |
| RET-32 | Quy định ngành bắt buộc giữ bản ghi cụ thể | Chỉ phần có nghĩa vụ được bảo toàn, access hạn chế |
| RET-33 | Rule không có owner | Phát hiện và gắn review task |
| RET-34 | New field được thêm vào API/database | Không tự cho retention vô hạn, trigger reassessment |
| RET-35 | Vendor/subprocessor mới nhận dữ liệu | Data map và retention workflow cập nhật |
| RET-36 | AI vendor bật training từ input | Không dùng retention cũ để tự hợp thức hóa mục đích mới |
| RET-37 | Batch deletion chạy một ngày muộn | Giám sát SLA, chặn use không hợp lệ trong thời gian chờ |
| RET-38 | Time zone hoặc ngày nhuận làm sai expiry | Test mốc lịch và nguồn thời gian |
| RET-39 | Kỳ review của hold đến hạn nhưng không ai phê duyệt | Alert/escalation, không tự kéo dài âm thầm |
| RET-40 | Dữ liệu nhạy cảm lẫn trong screenshot/attachment | Có phương án xử lý theo classification/lineage |
| RET-41 | Audit bằng chứng giữ nguyên hồ sơ đã xóa | Test phát hiện PII thừa trong audit |
| RET-42 | Deletion job báo thành công một phần ở vendor | Không tự đóng case, reconciliation tiếp |
| RET-43 | Snapshot khôi phục IAM grant cũ | Không mở lại quyền/processing trái chính sách hiện hành |
| RET-44 | Một đối tượng có nhiều khóa học với trigger khác | Retention theo course/record hợp lệ, không xóa cả account |
| RET-45 | Chính sách chuyển từ “giữ lâu” sang “giữ ngắn” | Migration/backfill cho dữ liệu cũ có review và evidence |
| RET-46 | Chính sách chuyển từ “giữ ngắn” sang “giữ lâu” | Không tự hồi sinh hoặc giữ thêm trái điều kiện |
| RET-47 | Dữ liệu đã hết purpose nhưng cần phục vụ điều tra đang diễn ra | Hold/ngoại lệ có scope, quyền, review |
| RET-48 | Xóa theo subject_ref do client tự nhập | Trusted actor–subject/tenant binding chặn sai người |

### Phải kiểm tra điểm thực thi

Một unit test của hàm computeExpiry không chứng minh hệ thống đã xóa tại data store, vendor và backup/restore. Kết hợp **unit, integration, data-plane evidence, negative tests và reconciliation**; ghi rõ phạm vi không thể kiểm chứng.

### Dữ liệu dùng để test

Tạo synthetic subjects, tenant, case, transaction và lịch sử event giả. Không cố xóa hoặc kéo dài hồ sơ thật chỉ để “thử điều kiện”. Với test restore, dùng bản ghi/cơ sở thử và kịch bản kiểm soát để tránh ảnh hưởng production.

## 40. Runbook triển khai và migration retention policy

### Giai đoạn A — Kiểm kê và phân loại

Từ data inventory, lập nhóm chủ thể, dataset, bảng, field, raw/derived, mục đích và owner. Tìm nơi thiếu retention hoặc có rule mâu thuẫn. Không chỉ nhìn table schema; rà soát SaaS, API, file export, log, queue, backup và model registry.

### Giai đoạn B — Xác định rule và điều kiện

Business Owner nêu mục đích và nhu cầu; Privacy/Legal đánh giá điều kiện/nghĩa vụ; Data/Engineering đề xuất trigger có thể phát hiện, nguồn thời gian, xử lý khi thiếu dữ liệu; Security review quyền và rủi ro.

### Giai đoạn C — Thiết kế cơ chế thực thi

Chọn policy registry versioned, service identity giới hạn, adapter per storage, idempotency, concurrency, partial failure, audit tối thiểu, restore guard và vendor reconciliation.

### Giai đoạn D — Kiểm thử bằng dữ liệu giả

Chạy các case purpose chồng lấn, hold, withdrawal, account close, wrong tenant, lost events, DLQ replay, vendor ACK và backup restore. Kiểm chứng trước khi chạy trên dữ liệu thật.

### Giai đoạn E — Dry-run trên scope thực được duyệt

Nếu tổ chức cho phép, chạy bước **chỉ thống kê/preview metadata** về số lượng/scope record đến hạn, rủi ro xóa nhầm, dữ liệu có hold/unknown. Không xuất raw PII vào báo cáo. Người có thẩm quyền review trước khi bật destructive job rủi ro cao.

### Giai đoạn F — Rollout và backfill

Phân nhóm tenant/dataset, theo dõi job outcome, giảm tải và có phương án xử lý khi lỗi. Với dữ liệu cũ không có trigger, **không giả định created_at là trigger thay thế**; điều tra và xử lý theo quyết định được duyệt.

### Giai đoạn G — Đối chiếu và vận hành

Đo backlog, data-plane results, vendor status, hold review, log/backup lifecycle và drift. Thực hiện review định kỳ hoặc theo trigger sự kiện, không để policy cũ trôi theo cấu trúc dữ liệu mới.

### Khi policy phải thay đổi

Một thời hạn mới có thể ảnh hưởng dữ liệu đang tồn tại và quyền của chủ thể. Cần ghi **effective_from, phạm vi áp dụng record cũ/mới, nguyên nhân, approval, cách chuyển đổi và test**, không sửa một hằng số trong code rồi coi mọi dữ liệu đã tự được quản lý đúng.

## 41. Bài tập thực hành có hướng dẫn

### Bài tập A — Thiết kế retention cho dữ liệu học tập

Hệ thống có account, progress_events, course_completion, certificate, support_ticket và analytics_events. Product nói muốn giữ mọi thứ “để cá nhân hóa tốt hơn”.

**Yêu cầu:**

1. Viết ít nhất bốn purpose cụ thể; phân biệt dữ liệu raw, state cuối và dữ liệu hỗ trợ.
2. Lập ma trận dataset–purpose–field–trigger–end condition.
3. Chỉ ra những trường có thể giảm/xóa mà không làm hỏng chứng chỉ.
4. Đề xuất cách xử lý khi người dùng đóng tài khoản nhưng còn nghĩa vụ chứng từ khác.
5. Viết năm test phân biệt dữ liệu còn cần và dữ liệu hết hạn.

**Gợi ý:** Không dùng “còn chứng chỉ” để biện minh giữ mọi click event. Chọn trigger gắn với khóa/hoạt động thật, không dùng background sync gia hạn.

### Bài tập B — Ticket hỗ trợ có hold

Một ticket chứa dữ liệu khách hàng và người thân. Ticket đã đóng, sau đó phát sinh tranh chấp cần giữ một số thông tin liên quan. Một nhân viên đánh dấu legal_hold=true cho **toàn bộ database support**.

**Yêu cầu:**

1. Phân biệt quy tắc P-SUPPORT và nghĩa vụ giữ phục vụ tranh chấp.
2. Xác định scope hold: case, field, subject, time range, owner và release trigger.
3. Thiết kế hạn chế truy cập khi đang hold.
4. Mô tả cách xử lý khi hold kết thúc và rule bình thường đã quá hạn.
5. Viết test chống giữ cả database vô thời hạn.

**Gợi ý:** Hold là một quyết định có thẩm quyền theo phạm vi, không phải cờ dễ bật để tránh xóa.

### Bài tập C — Rút đồng ý tiếp thị nhưng account vẫn hoạt động

Người học rút đồng ý cho hoạt động marketing. Cùng một email được dùng cho đăng nhập và đã gửi sang email marketing SaaS. Account vẫn hoạt động và có một đơn hàng hợp lệ.

**Yêu cầu:**

1. Xác định các purpose độc lập liên quan email và đơn hàng.
2. Nêu hoạt động nào phải dừng/xử lý theo withdrawal.
3. Phân biệt dữ liệu account với audience tại vendor.
4. Xây luồng xử lý queue cũ và dữ liệu đã gửi bên nhận.
5. Đề xuất audit, trạng thái EXECUTED/PARTIAL/VERIFIED và trả lời minh bạch.

**Gợi ý:** Không xóa mật khẩu hoặc phá đăng nhập hợp lệ chỉ vì marketing dừng; cũng không để một bản sao marketing tồn tại chỉ vì account còn.

### Bài tập D — Retention log bảo mật và clickstream

Log đăng nhập và clickstream cùng lưu trong một index, cùng quyền xem và không có TTL. Một số log còn chứa token và raw request body.

**Yêu cầu:**

1. Nêu khác biệt purpose P-SECURITY và P-ANALYTICS.
2. Đề xuất loại trường tối thiểu cho mỗi purpose, field to redact.
3. Thiết kế index/lifecycle/role riêng hoặc giải pháp tương đương.
4. Chọn trigger/kết thúc phù hợp để Privacy/Legal review.
5. Test rằng record analytics quá hạn không còn truy vấn được, nhưng log bảo mật hợp lệ vẫn được bảo vệ.

**Gợi ý:** Xóa PII thừa khi thu nhận thường hiệu quả hơn cố tìm/xóa mọi bản sao sau đó.

### Bài tập E — Job xóa bị lỗi một phần

Retention engine đánh dấu một người dùng đủ điều kiện xóa. Primary database đã xóa nhưng search index và CRM vendor lỗi. Dashboard hiển thị “Completed”.

**Yêu cầu:**

1. Thiết kế trạng thái per-location và cách tổng hợp PARTIAL.
2. Viết retry idempotent và giới hạn phạm vi.
3. Xác định evidence cần từ vendor, cache, queue, log.
4. Nêu cách ngăn truy vấn/processing trong lúc chờ xóa.
5. Đề xuất khi nào có thể ghi VERIFIED và ai phê duyệt xử lý điểm còn mở.

**Gợi ý:** Một kết quả 200 tại nguồn không phải xóa toàn chuỗi dữ liệu.

### Bài tập F — Restore backup tái tạo người dùng đã xóa

Backup được tạo trước khi một số DSAR xóa hợp lệ được thực hiện. Sau sự cố hạ tầng, SRE restore dữ liệu; worker replay event cũ khiến hệ thống email gửi lại thông báo.

**Yêu cầu:**

1. Thiết kế restore guard và cách đối chiếu deletion/choice state mới.
2. Nêu biện pháp cô lập egress và job khi phục hồi.
3. Kiểm tra token, role, queue, search index và vendor.
4. Viết ít nhất năm negative tests chống data resurrection.
5. Phân định trách nhiệm SRE, Security, Data, Privacy/Legal.

**Gợi ý:** Không chỉ kiểm thử database checksum; kiểm tra trạng thái quyền và việc không tái kích hoạt luồng đã chấm dứt.

### Bài tập G — Thêm AI purpose sau khi dữ liệu đã sắp hết hạn

Đội Data muốn dùng lịch sử ticket để training mô hình. Dữ liệu sắp đến hạn xóa theo mục đích hỗ trợ và được đề nghị “chuyển sang nghiên cứu trước khi xóa”.

**Yêu cầu:**

1. Xác định mục đích mới, dữ liệu thật sự cần và điều kiện xử lý phải review.
2. Đề xuất thử mô hình với synthetic/aggregate thay vì raw ticket.
3. Phân tích rủi ro liên kết từ embedding/model checkpoint.
4. Thiết kế retention riêng cho input, output và model artifact nếu được chấp thuận.
5. Ghi quyết định BLOCK/REVIEW nếu mục đích mới chưa đủ điều kiện.

**Gợi ý:** Copy trước ngày xóa không mặc nhiên hợp thức hóa sử dụng thứ cấp và không tự kéo dài retention.

### Bài tập H — Đồng bộ nhiều thời hạn với một trường email

Email nằm trong bảng account, chứng từ, notification queue và marketing audience. P-MARKETING kết thúc, P-ACCOUNT còn hoạt động, P-TRANSACTION có nghĩa vụ giữ phần chứng từ được xác minh.

**Yêu cầu:**

1. Vẽ data lineage và liệt kê những nơi email tồn tại.
2. Phân định quyền sử dụng email theo từng purpose.
3. Đề xuất tách dữ liệu hoặc policy access để không dùng email chứng từ cho marketing.
4. Thiết kế xử lý queue và vendor marketing sau khi purpose kết thúc.
5. Chỉ ra các rule/fields cần Legal và Data Owner phê duyệt.

**Gợi ý:** Một trường vật lý có nhiều lý do giữ không có nghĩa tất cả bản sao của nó được giữ hoặc dùng giống nhau.

### Thang tự đánh giá

Chấm từng tiêu chí **0 = chưa có; 1 = nêu được ý nhưng thiếu phạm vi; 2 = có rule, owner và bằng chứng kiểm chứng**.

| Tiêu chí | Đạt mức 2 khi |
| --- | --- |
| Purpose–dataset mapping | Nêu rõ dữ liệu/field cần cho từng mục đích |
| Trigger và end condition | Có nguồn event và quy tắc thời gian/ngoại lệ |
| Nhiều purpose/hold | Không xóa nhầm hoặc giữ thừa toàn bộ bản ghi |
| Data lineage | Biết các bản sao ở log, queue, backup, vendor, dẫn xuất |
| Enforcement | Có IAM, jobs, version, idempotency, reconciliation |
| Rights và governance | DSAR, transparency, incident, owner/evidence |

Mục tiêu tự học gợi ý **10/12 điểm**, có ít nhất hai negative tests tại data-plane, không phải chứng nhận tuân thủ pháp lý.

## 42. Checklist duyệt một retention rule trước khi phát hành

### Mục đích và tính cần thiết

- [ ] Purpose được định nghĩa đủ cụ thể, không chỉ tên ứng dụng hoặc lý do “sẽ hữu ích”.
- [ ] Dataset, field, nhóm chủ thể và nguồn được định danh trong data inventory.
- [ ] Đã cân nhắc ít dữ liệu hơn, aggregate hoặc synthetic thay cho raw.
- [ ] Không có hoạt động mới ngoài purpose cũ được tự cho phép.
- [ ] Điều kiện xử lý và nghĩa vụ/ngoại lệ pháp lý được thẩm định theo trường hợp.

### Mốc và thời hạn

- [ ] Trigger bắt đầu và nguồn thời gian có thẩm quyền được xác định.
- [ ] Duration hoặc điều kiện kết thúc có lý do và phê duyệt.
- [ ] Đã xét account close, ticket close/reopen, contract end, course completion.
- [ ] Background event không tự kéo dài thời hạn ngoài ý định.
- [ ] Có test time zone, lịch, race và sự kiện muộn/duplicate.
- [ ] Có hành vi khi trigger/policy/hold thiếu hoặc mâu thuẫn.
- [ ] Retention policy có version, effective date và phạm vi record cũ/mới.

### Nhiều mục đích và legal hold

- [ ] Mỗi purpose–data scope có quyền giữ và quyền sử dụng riêng.
- [ ] Một field cần giữ không làm toàn bộ hồ sơ được giữ và sử dụng không giới hạn.
- [ ] Withdrawal/DSAR được đánh giá đúng phạm vi, không dùng một cờ xóa toàn cục.
- [ ] Legal hold có lý do, scope, owner, review/release và access limitation.
- [ ] Release hold làm đánh giá lại các rule khác.
- [ ] Phần dữ liệu được giữ theo nghĩa vụ không bị dùng cho secondary purpose không được duyệt.

### Hệ thống và bản sao

- [ ] Primary DB, search/cache, warehouse, logs, queue/DLQ đã nằm trong lineage.
- [ ] Vendor/subprocessor có retention, rights và offboarding workflow.
- [ ] Backup/DR có lifecycle và restore guard.
- [ ] Notebook, export, screenshot, model artifacts và dữ liệu dẫn xuất được đánh giá.
- [ ] Deletion worker có quyền nhỏ nhất theo tenant/subject/dataset.
- [ ] Job có idempotency, concurrency/version binding và partial-failure handling.
- [ ] Không giữ raw personal data trong audit chỉ để chứng minh đã xóa.

### Kiểm thử, giám sát và trách nhiệm

- [ ] Có test giữ đúng phần vẫn còn purpose và xóa phần đã hết.
- [ ] Có negative tests wrong tenant, hold, stale policy, restore, vendor ACK.
- [ ] Có bằng chứng thực thi tại data store/downstream, không chỉ pass unit tests.
- [ ] Đã định nghĩa kết quả PENDING/PARTIAL/VERIFIED.
- [ ] Có alert backlog và owner xử lý record quá hạn.
- [ ] Có runbook khi xóa nhầm, giữ quá lâu hoặc dữ liệu tái sinh.
- [ ] Thông báo minh bạch và thực tế xử lý được đối chiếu.
- [ ] Đã đặt trigger review khi đổi luật, mục đích, vendor hoặc schema.

### Câu hỏi nghiệm thu

Một người không tham gia triển khai phải lần theo được:

**Purpose → Data/field/subject → Legal/business justification → Start trigger → Duration/end condition → Other active purposes/holds → End action → All locations → Execution result → Evidence/owner**.

Nếu không biết **vì sao** còn giữ, **mốc nào** tính thời hạn hoặc **bản sao nào** chưa xử lý, trạng thái phù hợp là REVIEW_REQUIRED/UNVERIFIED có owner. Không gắn PASS vì bảng chỉ có một trường expires_at.

## 43. Câu hỏi tự kiểm tra cuối bài

1. Vì sao thời hạn lưu phải được liên kết với một mục đích cụ thể?
2. Tại sao “giữ khi còn cần” không đủ nếu không có trigger/operation?
3. Retention period, deletion deadline và backup expiry khác nhau thế nào?
4. Một bảng database có luôn một purpose và một retention rule không?
5. Điều gì khác giữa raw clickstream và final course completion result?
6. Vì sao một chứng từ phải giữ có thể không biện minh giữ preferences hoặc logs?
7. Có những trigger nào ngoài created_at?
8. Background sync gia hạn last_activity có thể gây hậu quả gì?
9. Một record phục vụ hai mục đích, khi một mục đích kết thúc nên làm gì?
10. Vì sao “lấy thời hạn dài nhất” có thể giữ thừa trường và bản sao?
11. Rút đồng ý marketing có tự yêu cầu xóa dữ liệu đăng nhập không?
12. DSAR xóa cần kiểm tra những điều kiện hoặc ngoại lệ gì?
13. Legal hold khác cờ giữ dữ liệu vô thời hạn ở đâu?
14. Sau khi release hold, hệ thống cần quyết định gì?
15. Một job được enqueue để xóa có chứng minh đã xóa không?
16. Vì sao cần phân biệt DELETED, PARTIAL và VERIFIED?
17. Data lineage giúp tìm những bản sao nào?
18. Một ID đã hash có phải dữ liệu ẩn danh tuyệt đối không?
19. Model checkpoint hoặc embedding có thể giữ dữ liệu cá nhân theo cách nào?
20. Bằng chứng xóa nên gồm gì và cần tránh lưu gì?
21. Vì sao cần retention riêng cho security logs và product analytics?
22. Queue/DLQ có thể đưa dữ liệu hết hạn quay lại hoạt động thế nào?
23. Khi vendor trả HTTP 202 cho lệnh xóa, được kết luận gì?
24. Backup cũ có thể làm dữ liệu đã xóa hợp lệ tái sinh ra sao?
25. Policy registry có version giúp phòng loại sai sót nào?
26. Job retention nên có quyền đọc/xóa ở cấp nào?
27. Khi policy service hoặc hold registry bị lỗi, điều gì phải xảy ra?
28. Vì sao fail-safe không đồng nghĩa KEEP_FOREVER?
29. Thêm trường mới hoặc AI purpose cần review retention như thế nào?
30. Khi đổi từ thời hạn dài sang ngắn, dữ liệu cũ cần được xử lý ra sao?
31. Một ticket có dữ liệu của nhiều người làm DSAR và xóa khó thế nào?
32. Những test nào chứng minh không xóa nhầm tenant hoặc chứng từ có nghĩa vụ giữ?
33. Product, Data Owner, Privacy/Legal, Engineering và SRE chịu trách nhiệm gì?
34. Tại sao việc có thêm storage capacity không làm retention dài hơn trở nên phù hợp?
35. Khi nào nên dùng aggregate hoặc synthetic để giảm nhu cầu giữ dữ liệu thật?

**Hướng dẫn trả lời:** Một retention rule phải có purpose, dữ liệu cần, trigger, điều kiện kết thúc, ngoại lệ hợp lệ, hành động, owner và bằng chứng. Nhiều purpose có thể giữ một phần dữ liệu theo scope nhưng không cho phép sử dụng cho mọi mục đích. Consent/DSAR/hold là những sự kiện cần đánh giá đúng phạm vi. Quy tắc cần đi từ source tới warehouse, log, queue, vendor và backup; kết quả phải được đối chiếu, không chỉ ACK. Mọi dữ liệu chưa xác minh cần owner và xử lý thay vì trở thành KEEP_FOREVER.

## 44. Tài liệu tham khảo và nguyên tắc áp dụng

### Khung pháp lý

1. **EU GDPR, Regulation (EU) 2016/679:** Điều 5(1)(e) về giới hạn lưu trữ; Điều 5(1)(b), (c) về mục đích và tối thiểu hóa; Điều 13–14 về thông tin cho chủ thể; Điều 17 về quyền xóa và các điều kiện/ngoại lệ; Điều 25 về bảo vệ theo thiết kế/mặc định; Điều 28 và 32 khi liên quan bên xử lý/bảo mật. [EUR-Lex — GDPR](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng/).
2. **Việt Nam — Luật Bảo vệ dữ liệu cá nhân số 91/2025/QH15** và các quy định hướng dẫn hiện hành: tham khảo nguyên tắc, quyền, trách nhiệm và điều kiện xử lý tương ứng theo từng hoạt động; không sao chép một duration của GDPR sang nghĩa vụ pháp lý Việt Nam. [Công báo Chính phủ](https://congbao.chinhphu.vn/), [Cổng văn bản Chính phủ](https://vanban.chinhphu.vn/).
3. **Quy định chuyên ngành và hợp đồng áp dụng:** Thuế, kế toán, tài chính, y tế, lao động, giáo dục hoặc yêu cầu khác có thể đặt nghĩa vụ riêng cho từng loại hồ sơ. Chỉ xác định thời hạn dựa trên **nguồn có hiệu lực và scope thực tế** sau khi được người có thẩm quyền xác minh.

### Khuôn khổ và thực hành kỹ thuật

4. **NIST Privacy Framework:** Hướng tiếp cận quản lý rủi ro quyền riêng tư trong toàn bộ vòng đời thu, sử dụng, lưu, chia sẻ, xử lý và xóa. [NIST Privacy Framework](https://www.nist.gov/privacy-framework).
5. **NIST SP 800-53 Rev. 5:** Tham khảo các nhóm kiểm soát quản lý dữ liệu, phân quyền, kiểm toán, duy trì hệ thống và xử lý thông tin theo scope. [NIST SP 800-53](https://csrc.nist.gov/pubs/sp/800/53/r5/upd1/final).
6. **OWASP Cheat Sheet Series:** Hướng dẫn liên quan logging, data protection, access control, API security và secrets management để bảo vệ retention jobs, audit và các bản sao. [OWASP Cheat Sheets](https://cheatsheetseries.owasp.org/).
7. **ISO/IEC 27701 và các tiêu chuẩn/quy định tổ chức đang áp dụng:** Hữu ích cho quản trị quyền riêng tư và trách nhiệm, nhưng cần đối chiếu phiên bản, phạm vi chứng nhận và các quy định pháp luật tương ứng; không tự coi tiêu chuẩn là miễn nghĩa vụ.

**Cách đọc:** Văn bản luật quyết định các nghĩa vụ/ngoại lệ cụ thể; Product và Data Owner chứng minh nhu cầu, Security/Engineering thiết kế biện pháp; Privacy/Legal kiểm tra điều kiện và người có thẩm quyền phê duyệt scope. Không dùng ví dụ thời gian hoặc policy giả lập trong bài làm kết luận pháp lý.

## 45. Tổng kết: giữ dữ liệu có mục đích và biết khi nào kết thúc

**Lưu dữ liệu có trách nhiệm không phải là lưu càng lâu càng tốt hay xóa mọi thứ càng sớm càng tốt.** Mục tiêu là **giữ đúng phần thông tin, cho đúng mục đích, trong đúng khoảng thời gian hoặc điều kiện đã được biện minh; hạn chế sử dụng ngoài scope và có khả năng xóa/đối chiếu khi mục đích kết thúc**.

Một quy tắc có thể kiểm chứng luôn nối được:

**Mục đích → Dataset và field tối thiểu → Trigger → Thời hạn/điều kiện kết thúc → Purpose khác/hold hợp lệ → Quyết định xử lý → Dữ liệu tại các bản sao → Thực thi và xác minh → Audit và review**.

Trong dự án tiếp theo, hãy chọn một bảng dữ liệu cá nhân đang tồn tại, **nêu ba mục đích có thể dùng một số trường của bảng**, xây retention schedule theo từng mục đích, xác định trigger cho ít nhất hai loại record, thiết kế một hold có scope hẹp, vẽ đủ ba bản sao downstream và viết **năm negative tests** để chứng minh không giữ thừa hay xóa nhầm. Sau đó mô phỏng một trường hợp **rút đồng ý, một case xóa có ngoại lệ và một lần restore snapshot cũ**, ghi kết quả per-location cùng những điểm chưa thể xác minh.

Khi tổ chức có thể giải thích cho mỗi bản ghi **“vì sao còn giữ, giữ đến khi nào, ai đã quyết định, dữ liệu ở đâu và điều gì xảy ra khi hết mục đích?”**, nguyên tắc *Privacy by Design* đã trở thành **khả năng quản lý thời hạn lưu trữ theo mục đích có thể thực thi và giải trình**.
