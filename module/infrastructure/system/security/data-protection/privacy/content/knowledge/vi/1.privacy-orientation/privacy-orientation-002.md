# Bảo vệ dữ liệu cá nhân trong hệ thống phần mềm

> **Chương:** Định hướng quyền riêng tư  
> **Phạm vi:** Bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân của hệ thống phần mềm, từ xác định mục đích sử dụng đến chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện dữ liệu cá nhân trong cơ sở dữ liệu, API, nhật ký hệ thống và các dịch vụ tích hợp, kể cả dữ liệu nhận diện gián tiếp.
2. Phân tích việc thu thập và sử dụng dữ liệu theo mục đích cụ thể, sự cần thiết, căn cứ xử lý và thông báo minh bạch.
3. Thiết kế các biện pháp **Privacy by Design** và **Privacy by Default** trong tính năng, kiến trúc, vận hành và quy trình phát triển phần mềm.
4. Mô tả cách thực hiện yêu cầu của chủ thể dữ liệu, kiểm soát bên nhận dữ liệu, thiết lập thời hạn lưu giữ và xóa dữ liệu.
5. Biết khi nào cần thực hiện đánh giá tác động quyền riêng tư trước khi triển khai thay đổi có rủi ro cao.

## 1. Bảo vệ dữ liệu cá nhân nghĩa là bảo vệ điều gì?

**Dữ liệu cá nhân** là thông tin gắn với hoặc có thể dùng để xác định một cá nhân, trực tiếp hay khi kết hợp với thông tin khác. Trong hệ thống phần mềm, phạm vi này thường rộng hơn bảng `users`.

| Nhóm dữ liệu | Ví dụ | Vì sao cần quan tâm |
| --- | --- | --- |
| Nhận diện trực tiếp | Họ tên, email, số điện thoại, mã định danh cá nhân | Có thể liên hệ hoặc xác định một người cụ thể. |
| Nhận diện gián tiếp | ID tài khoản, cookie ID, địa chỉ IP, mã thiết bị, vị trí | Có thể liên kết với cá nhân qua tài khoản, thời gian hoặc tập dữ liệu khác. |
| Hoạt động và hành vi | Lịch sử đăng nhập, tiến độ học, lượt xem nội dung, lịch sử giao dịch | Có thể tiết lộ thói quen, mối quan tâm hoặc hồ sơ hành vi. |
| Dữ liệu có độ nhạy cảm cao | Dữ liệu sức khỏe, sinh trắc học, tài chính hoặc thông tin nhạy cảm theo pháp luật áp dụng | Nếu bị lộ hoặc dùng sai mục đích, hậu quả với cá nhân có thể nghiêm trọng. |
| Dữ liệu phát sinh | Bản ghi truy cập, kết quả phân tích, điểm dự đoán, hồ sơ gợi ý | Vẫn có thể là dữ liệu cá nhân dù được hệ thống suy luận hoặc tạo ra. |

Ví dụ: một dòng nhật ký `user_id=4812, course_id=7, timestamp=...` không chứa họ tên nhưng vẫn gắn với người học nếu hệ thống tra được `user_id`. Một tập dữ liệu “đã bỏ tên” cũng chưa chắc vô danh khi vẫn có thể liên kết với người dùng qua trường khác.

**An toàn thông tin** bảo vệ dữ liệu trước truy cập trái phép, thay đổi hoặc mất mát. **Quyền riêng tư** còn đặt câu hỏi về tính chính đáng của việc xử lý: có cần thu thập không, dùng để làm gì, người dùng được biết và kiểm soát đến đâu, ai được nhận và dữ liệu tồn tại bao lâu? Một cơ sở dữ liệu được mã hóa tốt vẫn có thể vi phạm nguyên tắc quyền riêng tư nếu lưu dữ liệu quá mức hoặc dùng cho mục đích chưa được xác định phù hợp.

Trong bài này, “xử lý” bao gồm thu thập, ghi nhận, lưu trữ, tra cứu, phân tích, chia sẻ, sao chép, sửa đổi, lưu giữ và xóa. Các yêu cầu pháp lý cụ thể — căn cứ xử lý hợp lệ, thời hạn đáp ứng quyền, yêu cầu thông báo, chuyển dữ liệu qua biên giới — phụ thuộc khu vực pháp lý, loại dữ liệu và vai trò của tổ chức. Nhóm sản phẩm cần xác định chúng với bộ phận pháp lý/quyền riêng tư trước khi triển khai.

## 2. Bắt đầu từ mục đích, không bắt đầu từ trường dữ liệu

Trước khi thêm một trường vào form, sự kiện phân tích hay API, hãy trả lời sáu câu hỏi:

1. **Mục đích:** Quy trình hoặc tính năng nào thực sự cần dữ liệu này?
2. **Sự cần thiết:** Có đạt mục đích với ít dữ liệu hơn, dữ liệu tổng hợp hoặc xử lý trên thiết bị không?
3. **Căn cứ xử lý:** Căn cứ nào phù hợp theo pháp luật áp dụng (chẳng hạn thực hiện hợp đồng, nghĩa vụ pháp lý, lợi ích hợp pháp khi được cho phép, hoặc sự đồng ý hợp lệ)?
4. **Minh bạch:** Người dùng được thông báo điều gì, vào lúc nào, bằng cách nào? Nếu cần sự đồng ý, lựa chọn đó có rõ ràng và có thể thay đổi không?
5. **Giới hạn:** Ai cần quyền truy cập, dữ liệu có được gửi cho bên thứ ba không, và thời điểm nào phải xóa hoặc ẩn danh?
6. **Trách nhiệm:** Ai là chủ sở hữu mục đích xử lý, người vận hành và người xử lý yêu cầu của chủ thể dữ liệu?

Ví dụ với nền tảng học trực tuyến:

| Dữ liệu dự kiến | Mục đích đã xác định | Quyết định thiết kế |
| --- | --- | --- |
| Email | Tạo tài khoản, xác thực và gửi thông báo dịch vụ | Thu thập khi đăng ký; hạn chế truy cập; không mặc nhiên thêm vào danh sách quảng cáo. |
| Tiến độ học | Hiển thị bài đã hoàn thành và tiếp tục học | Chỉ lưu theo tài khoản, phân quyền để người học thấy dữ liệu của mình. |
| Nhật ký đăng nhập | Phát hiện đăng nhập đáng ngờ, xử lý sự cố | Chỉ ghi trường phục vụ bảo mật; cấu hình thời hạn lưu riêng. |
| Sự kiện xem bài | Đánh giá mức sử dụng sản phẩm | Ưu tiên thống kê tổng hợp; nếu theo dõi ở mức cá nhân, xác định căn cứ và thông báo phù hợp. |
| Số điện thoại | Không cần cho hoạt động học cơ bản | Không yêu cầu nhập khi đăng ký; chỉ thu thập nếu xuất hiện mục đích cụ thể, cần thiết. |

Bảng này là **minh họa thiết kế**, không tự xác lập căn cứ pháp lý hoặc thời hạn bắt buộc cho mọi nền tảng. Một dữ liệu có thể phục vụ nhiều mục đích, nhưng mỗi mục đích mới cần được xem xét riêng. Không được coi việc đã thu thập hợp lệ cho mục đích A là giấy phép dùng cho mục đích B.

## 3. Nhìn toàn bộ vòng đời của dữ liệu

Đội kỹ thuật thường thấy dữ liệu trong cơ sở dữ liệu chính; đội quyền riêng tư phải nhìn thấy cả luồng di chuyển, bản sao và nơi phát sinh dữ liệu.

```mermaid
flowchart LR
    A["Xác định mục đích<br/>và thông báo"] --> B["Thu thập tối thiểu"]
    B --> C["Lưu trữ có kiểm soát"]
    C --> D["Sử dụng theo mục đích"]
    D --> E["Chia sẻ có giới hạn"]
    D --> F["Lưu giữ theo thời hạn"]
    E --> F
    F --> G["Xóa hoặc ẩn danh<br/>khi hết điều kiện giữ"]
    H["Quyền của chủ thể dữ liệu"] -. "Truy cập / sửa / phản đối / xóa" .-> C
    H -.-> D
    H -.-> G
```

Ở mỗi bước có câu hỏi kiểm soát tương ứng:

| Giai đoạn | Câu hỏi cần kiểm tra | Bằng chứng mong đợi |
| --- | --- | --- |
| Trước thu thập | Mục đích và căn cứ xử lý đã rõ chưa? Có thể giảm dữ liệu không? | Danh mục dữ liệu, đặc tả mục đích, quyết định thiết kế. |
| Thu thập | Có giải thích minh bạch, đúng ngữ cảnh, lựa chọn phù hợp? | Nội dung thông báo, giao diện cài đặt, bản ghi lựa chọn khi cần. |
| Truyền và lưu | Đường truyền, phân quyền, khóa mã hóa và sao lưu được kiểm soát? | Thiết kế luồng dữ liệu, cấu hình bảo vệ, chính sách truy cập. |
| Truy cập và sử dụng | Mỗi dịch vụ/nhân sự chỉ dùng dữ liệu cần thiết? | Vai trò, nhật ký truy cập phù hợp, kiểm tra mục đích. |
| Chia sẻ | Bên nhận là ai, nhận trường nào, dùng để làm gì? | Danh sách bên nhận, điều khoản xử lý, cấu hình truyền dữ liệu. |
| Lưu giữ | Điều kiện kết thúc mục đích và ngoại lệ giữ lại là gì? | Lịch lưu giữ theo loại dữ liệu, chủ sở hữu, tác vụ dọn dẹp. |
| Xóa/ẩn danh | Đã tính bản sao, bộ nhớ đệm, chỉ mục, kho phân tích, nhà cung cấp và bản sao lưu? | Quy trình xóa, kết quả xử lý, báo cáo ngoại lệ. |

**Lập bản đồ dữ liệu (data mapping)** là công việc nền tảng: thống kê dữ liệu gì đi vào hệ thống, từ đâu, qua dịch vụ nào, được lưu ở đâu, ai nhận và đi ra bằng cách nào. Nguồn cần kiểm tra có thể gồm client SDK, API gateway, message queue, data warehouse, công cụ phân tích, hỗ trợ khách hàng, hệ thống gửi email, bản sao lưu và nhật ký vận hành.

## 4. Các nguyên tắc quyết định cách xử lý

### 4.1. Giới hạn mục đích và căn cứ xử lý

Mô tả mục đích ở mức có thể kiểm chứng. “Cải thiện dịch vụ” quá rộng để giải thích vì sao phải ghi âm, theo dõi vị trí liên tục hoặc xây hồ sơ hành vi. Một mục đích cụ thể hơn là “ghi nhận tiến độ hoàn thành bài học để người học tiếp tục từ vị trí đã dừng”.

Mỗi hoạt động xử lý phải có căn cứ phù hợp. **Sự đồng ý không phải luôn là căn cứ duy nhất**, và không thể dùng một ô chọn chung để tự động hợp thức hóa mọi mục đích. Khi sự đồng ý là căn cứ cần có, trải nghiệm phải cho phép lựa chọn rõ ràng, ghi nhận phạm vi đã đồng ý và thực hiện việc rút lại theo quy định áp dụng. Khi căn cứ là nghĩa vụ pháp lý hoặc thực hiện hợp đồng, phải giải thích đúng căn cứ đó thay vì giả vờ dữ liệu là tùy chọn.

### 4.2. Tối thiểu hóa dữ liệu

Chỉ thu thập các trường cần cho mục đích đã xác định, với độ chính xác và tần suất cần thiết. Ví dụ, thống kê “bao nhiêu học viên hoàn thành bài A” có thể dùng tổng số thay cho danh sách toàn bộ ID học viên; chống gian lận đăng nhập có thể cần địa chỉ IP trong nhật ký bảo mật nhưng không có nghĩa mọi màn hình phân tích phải sao chép IP.

Tối thiểu hóa còn áp dụng cho **dữ liệu dẫn xuất**, bản xuất CSV, trường trong sự kiện telemetry, nội dung ticket hỗ trợ, môi trường thử nghiệm và dữ liệu gửi vào mô hình phân tích. Không sử dụng dữ liệu thật trong môi trường phát triển khi dữ liệu giả hoặc đã khử nhận diện phù hợp có thể đáp ứng.

### 4.3. Minh bạch và lựa chọn có ý nghĩa

Thông báo quyền riêng tư nên cho biết loại dữ liệu, mục đích, căn cứ, bên nhận hoặc nhóm bên nhận, thời hạn/tiêu chí lưu giữ, quyền có thể thực hiện và cách liên hệ. Thông báo cần dễ tìm, dễ hiểu và đúng thời điểm phát sinh xử lý; thay đổi đáng kể cần được đánh giá xem có phải thông báo lại hoặc xin lựa chọn mới hay không.

Không đánh đồng điều kiện sử dụng dịch vụ với sự đồng ý cho mọi loại theo dõi. Tránh giao diện gây hiểu nhầm như chọn sẵn nhận quảng cáo, che nút từ chối hoặc làm việc rút lại khó hơn việc đồng ý, khi áp dụng yêu cầu về sự đồng ý.

### 4.4. Chính xác, có giới hạn lưu giữ và có thể giải trình

Thiết kế đường cho người dùng sửa thông tin sai, xác định khi nào bản ghi hết giá trị và có chủ sở hữu chịu trách nhiệm. “Lưu mãi để dự phòng” không phải chính sách lưu giữ. Khi phải giữ một phần dữ liệu vì nghĩa vụ pháp lý hoặc xử lý tranh chấp, hãy tách phần bắt buộc giữ, hạn chế mục đích sử dụng và đặt điều kiện xóa phù hợp.

**Khả năng giải trình** có nghĩa nhóm có thể chỉ ra quyết định xử lý, luồng dữ liệu, quyền truy cập, kiểm tra rủi ro và kết quả thực thi; không có nghĩa thu thập thêm dữ liệu cá nhân chỉ để tạo bằng chứng.

## 5. Privacy by Design và Privacy by Default trong kiến trúc

**Privacy by Design** yêu cầu xem xét quyền riêng tư ngay trong đặc tả, thiết kế, code, thử nghiệm, triển khai và vận hành. **Privacy by Default** nghĩa là với cấu hình mặc định, tính năng chỉ xử lý những dữ liệu thực sự cần; tùy chọn chia sẻ hoặc theo dõi bổ sung không tự động bật nếu chưa đáp ứng điều kiện áp dụng.

Ví dụ một ứng dụng học trực tuyến có tính năng gợi ý bài học:

```mermaid
flowchart TD
    U["Người học"] --> UI["Giao diện<br/>thông báo và tùy chọn"]
    UI --> API["API kiểm tra<br/>mục đích và quyền"]
    API --> DB[("Dữ liệu học tập<br/>theo tài khoản")]
    API --> AGG["Thống kê tổng hợp<br/>với dữ liệu tối thiểu"]
    DB --> RET["Chính sách lưu giữ<br/>và xóa dữ liệu"]
    AGG --> RET
    API --> PROC["Dịch vụ xử lý thuê ngoài<br/>nếu đã đánh giá"]
    PROC --> RET
    REQ["Yêu cầu của người học"] --> WF["Xác minh và xử lý<br/>quyền dữ liệu"]
    WF --> DB
    WF --> PROC
    WF --> RET
```

Sơ đồ buộc người thiết kế nhìn thấy **mỗi bản sao dữ liệu**, không chỉ API ban đầu. Nếu tính năng không cần dịch vụ bên ngoài, nên bỏ nhánh đó. Nếu dùng dịch vụ ngoài, phải chỉ rõ trường được gửi, mục đích, cách kiểm soát bên nhận và đường thực hiện yêu cầu xóa.

Các điểm kiểm soát cần đưa vào quy trình phát triển:

- **Yêu cầu sản phẩm:** mô tả mục đích xử lý, loại người dùng, trường dữ liệu, quyền và hành vi mặc định trong acceptance criteria.
- **Thiết kế:** vẽ data flow, xác định biên tin cậy, nơi lưu trữ, bản sao và bên xử lý; xem xét phương án giảm dữ liệu.
- **API và backend:** kiểm tra quyền ở phía máy chủ; giới hạn trường trả về; không trả nguyên object người dùng nếu màn hình chỉ cần tên hiển thị.
- **Client và SDK:** kiểm tra quyền truy cập thiết bị, cookie/SDK theo dõi, thời điểm khởi tạo và lựa chọn của người dùng.
- **Dữ liệu và vận hành:** thiết lập TTL/retention job, quản trị sao lưu, kiểm tra truy cập, xóa bộ nhớ đệm và chỉ mục khi cần.
- **Review và release:** coi thay đổi mục đích, tập dữ liệu, nhà cung cấp hoặc phạm vi truy cập là dấu hiệu phải đánh giá lại quyền riêng tư.

## 6. Các biện pháp kỹ thuật thường gặp

| Lớp | Biện pháp | Lỗi thiết kế cần tránh |
| --- | --- | --- |
| API | Xác thực, phân quyền ở từng thao tác và từng tài nguyên; giới hạn trường trả về | Người dùng thay ID trên URL là xem được hồ sơ người khác (IDOR). |
| Cơ sở dữ liệu | Quyền tối thiểu theo tài khoản dịch vụ, mã hóa phù hợp, tách dữ liệu nhạy cảm khi cần | Một tài khoản phân tích có quyền đọc mọi bảng dữ liệu cá nhân. |
| Nhật ký và giám sát | Ghi sự kiện cần thiết cho vận hành; che token, mật khẩu, dữ liệu nhạy cảm; giới hạn truy cập và hạn lưu | Ghi toàn bộ request body chứa email, số giấy tờ hoặc mã xác thực. |
| Tìm kiếm, cache và dữ liệu phân tích | Xác định bản sao dữ liệu cá nhân, giới hạn truy cập, đồng bộ yêu cầu sửa/xóa | Xóa ở database chính nhưng bản ghi vẫn tìm được trong search index. |
| Môi trường phát triển/kiểm thử | Dữ liệu tổng hợp hoặc dữ liệu giả; kiểm soát bản dump nếu bắt buộc dùng dữ liệu thực | Sao chép cơ sở dữ liệu production sang máy cá nhân không kiểm soát. |
| Tích hợp đối tác | Giới hạn payload, mục đích, quyền, thời hạn, quản lý khóa và hợp đồng xử lý | Gửi danh sách đầy đủ người dùng cho nhà cung cấp chỉ cần một số trường. |
| Xuất và tải dữ liệu | Kiểm tra quyền, xác minh người yêu cầu, giới hạn vòng đời URL tải | Một liên kết tải dữ liệu cá nhân hoạt động vô thời hạn. |

**Mã hóa, băm, giả danh hóa và ẩn danh hóa không đồng nghĩa với nhau:**

- **Mã hóa (encryption):** có thể khôi phục dữ liệu bằng khóa; dữ liệu vẫn là dữ liệu cá nhân nếu liên hệ được với người dùng.
- **Băm (hashing):** là phép biến đổi một chiều về mặt thiết kế, nhưng các giá trị dễ đoán như email có thể bị dò hoặc ghép nối; không tự biến dữ liệu thành vô danh.
- **Giả danh hóa (pseudonymization):** thay định danh bằng mã và bảo vệ bảng ánh xạ riêng; nếu vẫn có cách liên kết trở lại cá nhân, dữ liệu vẫn thuộc phạm vi bảo vệ.
- **Ẩn danh hóa (anonymization):** xử lý để không còn xác định cá nhân bằng các phương tiện có thể được sử dụng một cách hợp lý; cần đánh giá nguy cơ tái nhận diện và không đơn giản là xóa cột tên.

Ví dụ mô tả danh mục dữ liệu cho một trường giúp nhóm phát triển duy trì quyết định thiết kế:

```yaml
data_element: learning_progress
subject: learner
purpose: resume_course_and_show_completion
collection: generated_by_learning_activity
storage: learning_service
access: [learner_self, authorized_learning_service]
sharing: none_by_default
retention_trigger: account_closed_or_purpose_ended
retention_exceptions: check_applicable_legal_obligations
deletion_targets: [primary_db, cache, search_index, analytics_copies]
owner: learning_product_team
```

Đây là **mẫu tài liệu kỹ thuật minh họa**, không phải cấu hình sẵn chạy hay chính sách pháp lý. Trường `retention_trigger` cần gắn với quy tắc thời hạn rõ ràng đã được phê duyệt; trường `deletion_targets` phải được bổ sung theo data map thực tế.

## 7. Chia sẻ dữ liệu và nhà cung cấp bên ngoài

Chia sẻ dữ liệu bao gồm gọi API đối tác, SDK phân tích, công cụ chăm sóc khách hàng, dịch vụ gửi email, kho dữ liệu tập trung và truy cập nội bộ giữa các bộ phận. “Cùng công ty” không mặc nhiên đồng nghĩa với “cùng mục đích”.

Trước khi chia sẻ cần xác minh:

1. Bên nhận là ai, vai trò xử lý của họ là gì và họ được phép làm gì với dữ liệu?
2. Từng trường dữ liệu gửi đi có cần thiết cho mục đích đã thông báo không?
3. Căn cứ xử lý, thông báo và lựa chọn của người dùng có bao phủ việc chia sẻ không?
4. Có thỏa thuận xử lý, kiểm soát nhà thầu phụ, vị trí xử lý/chuyển dữ liệu và biện pháp bảo vệ phù hợp không?
5. Khi người dùng yêu cầu sửa/xóa hoặc khi hợp đồng kết thúc, dữ liệu ở bên nhận được xử lý thế nào?
6. Có cơ chế giám sát, thu hồi quyền và ứng phó sự cố với bên nhận không?

Ví dụ: nhà cung cấp email gửi thông báo “khóa học của bạn sắp bắt đầu” thường chỉ cần địa chỉ email, mẫu thông báo và thông tin liên quan đến thông báo. Truyền toàn bộ lịch sử học, IP hoặc hồ sơ hành vi cho nhà cung cấp này tạo thêm rủi ro không cần thiết.

Việc chuyển dữ liệu giữa quốc gia/khu vực có thể phát sinh nghĩa vụ riêng; cần xác định luồng và nhận tư vấn pháp lý phù hợp trước khi bật dịch vụ.

## 8. Lưu giữ và xóa dữ liệu: thiết kế từ đầu

Đừng chờ khi có yêu cầu xóa tài khoản mới tìm những nơi đã sao chép dữ liệu. Mỗi nhóm dữ liệu cần có **quy tắc lưu giữ** với chủ sở hữu, thời điểm bắt đầu tính, sự kiện kết thúc, ngoại lệ hợp lệ và hành động cuối cùng (xóa, ẩn danh hoặc lưu tiếp có giới hạn).

Ví dụ minh họa chính sách cho hệ thống học tập:

| Loại dữ liệu | Điều kiện xem xét kết thúc lưu giữ | Hành động kỳ vọng |
| --- | --- | --- |
| Thông tin tài khoản | Tài khoản được đóng và hết mọi nghĩa vụ lưu giữ áp dụng | Xóa/khử định danh bản ghi không còn căn cứ giữ. |
| Tiến độ bài học | Người học yêu cầu xóa hợp lệ hoặc mục đích học tập kết thúc | Xóa khỏi hệ thống phục vụ, kho phân tích và bản sao liên quan theo quy trình. |
| Log bảo mật | Hết thời hạn theo chính sách bảo mật được phê duyệt | Tự động dọn, hạn chế truy cập trong suốt thời gian giữ. |
| Bằng chứng giao dịch/thuế (nếu có) | Hết nghĩa vụ pháp lý phải giữ | Giữ phần bắt buộc, khóa sử dụng cho mục đích khác, xóa khi hết căn cứ. |
| Bản sao lưu | Hết chu kỳ sao lưu đã thiết lập | Hết hạn và hủy an toàn; nếu khôi phục phải tái áp dụng các lệnh xóa liên quan. |

Một quy trình xóa có thể thực hiện không đồng bộ vì dữ liệu nằm ở nhiều hệ thống:

```text
Nhận yêu cầu xóa
  → Xác minh đúng người và phạm vi yêu cầu
  → Kiểm tra ngoại lệ lưu giữ hợp lệ cho từng loại dữ liệu
  → Khóa/chấm dứt xử lý không còn được phép
  → Xóa hoặc khử định danh trong hệ thống chính
  → Gửi tác vụ đến cache, search, analytics và bên xử lý liên quan
  → Theo dõi trạng thái từng tác vụ, thử lại tác vụ lỗi
  → Ghi bằng chứng tối thiểu và thông báo kết quả/các ngoại lệ
```

**Những điểm dễ bỏ sót:**

- **Xóa mềm (soft delete)** chỉ đổi cờ trạng thái và thường chưa phải xóa thực sự. Nếu được sử dụng, phải có quy tắc xóa vật lý hoặc ẩn danh tiếp theo.
- **Kho phân tích và bản xuất** thường tồn tại ngoài database giao dịch; cần đưa vào danh mục và kế hoạch xóa.
- **Nhật ký** không nên chứa dữ liệu dư thừa từ đầu; việc tẩy dữ liệu trong log bất biến có thể phức tạp và cần thiết kế lưu giữ phù hợp.
- **Bản sao lưu** có thể không hỗ trợ xóa chọn lọc tức thời. Cần có thời hạn hết hạn xác định, hạn chế phục hồi không cần thiết và cơ chế áp lại yêu cầu xóa sau khi khôi phục; không hứa rằng mọi bản sao đã biến mất ngay nếu chưa chứng minh được.
- **Nghĩa vụ pháp lý** có thể yêu cầu giữ một số thông tin; điều đó không cho phép giữ hoặc dùng toàn bộ dữ liệu cho mục đích khác.

## 9. Quyền của chủ thể dữ liệu cần một luồng xử lý thực tế

Tùy khu vực pháp lý, loại dữ liệu và căn cứ xử lý, cá nhân có thể có quyền được thông tin, truy cập, sửa, xóa, hạn chế/phản đối xử lý, rút lại sự đồng ý, nhận hoặc chuyển dữ liệu và các quyền khác. Nhóm kỹ thuật phải phối hợp xác định **quyền nào áp dụng**; không nên hứa mọi yêu cầu đều được chấp nhận vô điều kiện.

Một quy trình tốt gồm:

1. **Tiếp nhận:** cung cấp kênh dễ tìm trong sản phẩm hoặc qua bộ phận hỗ trợ.
2. **Xác minh danh tính:** dùng mức xác minh phù hợp với rủi ro; tránh đòi thêm giấy tờ không cần thiết.
3. **Phân loại:** xác định loại quyền, phạm vi tài khoản/dữ liệu, mục đích và căn cứ áp dụng.
4. **Tìm dữ liệu:** tra danh mục hệ thống, xác định dịch vụ và bên xử lý liên quan.
5. **Thực hiện hoặc giải thích ngoại lệ:** xuất, sửa, hạn chế, ngừng xử lý hay xóa theo kết quả đánh giá.
6. **Phản hồi và lưu bằng chứng tối thiểu:** nêu kết quả, phần chưa thể xử lý và lý do phù hợp; tuân thủ thời hạn theo luật và quy trình áp dụng.

Ví dụ, API `GET /me/export` phải trả dữ liệu của người yêu cầu sau khi xác thực, thay vì nhận tùy ý `user_id` từ client rồi xuất dữ liệu đó. Quyền xóa cần quy trình công việc có khả năng theo dõi trạng thái; một thông báo “xóa thành công” sau khi chỉ xóa ở một bảng là không chính xác.

Khi người dùng rút lại sự đồng ý nhận thông tin tiếp thị, hệ thống cần cập nhật lựa chọn, dừng luồng tiếp thị tương ứng và đồng bộ trạng thái tới các nhà cung cấp liên quan; không tự suy ra yêu cầu đó phải xóa mọi thông tin tài khoản phục vụ khóa học.

## 10. Đánh giá tác động quyền riêng tư trước thay đổi có rủi ro

**Đánh giá tác động quyền riêng tư** (Privacy Impact Assessment — PIA; trong nhiều bối cảnh gọi là Data Protection Impact Assessment — DPIA) là cách có cấu trúc để nhận diện tác động lên cá nhân, xem xét tính cần thiết/tương xứng và thiết kế biện pháp giảm rủi ro trước khi xử lý. Các trường hợp pháp luật bắt buộc DPIA có tiêu chí riêng; ngoài các trường hợp bắt buộc, tổ chức vẫn có thể dùng cách đánh giá này như một biện pháp quản trị.

Cần cân nhắc đánh giá sớm khi hệ thống bắt đầu xử lý dữ liệu nhạy cảm, theo dõi hành vi chi tiết, xây hồ sơ/đưa ra quyết định ảnh hưởng đáng kể, kết hợp nhiều nguồn dữ liệu, mở rộng quy mô lớn, dùng nhà cung cấp mới hoặc chuyển dữ liệu sang nơi xử lý khác.

Một quy trình ngắn gọn:

1. **Mô tả:** mục đích, loại cá nhân và dữ liệu, nguồn, luồng, bên nhận, thời gian lưu.
2. **Kiểm tra cần thiết và tương xứng:** có cách ít xâm phạm hơn không? Căn cứ xử lý và thông báo đã phù hợp chưa?
3. **Nhận diện tác hại:** tiết lộ thông tin, tái nhận diện, theo dõi quá mức, suy luận sai, phân biệt đối xử hoặc mất kiểm soát.
4. **Đánh giá rủi ro:** xem xét khả năng xảy ra và mức độ ảnh hưởng đối với cá nhân, không chỉ thiệt hại đối với doanh nghiệp.
5. **Giảm thiểu:** giảm trường dữ liệu, tổng hợp hoặc giả danh hóa, hạn quyền, rút ngắn thời gian giữ, cho lựa chọn, kiểm thử và giám sát.
6. **Ra quyết định và theo dõi:** ghi rủi ro còn lại, người phê duyệt, điều kiện triển khai và thời điểm đánh giá lại; chuyển đến chuyên trách khi rủi ro còn cao.

**Tình huống:** nhóm sản phẩm muốn gửi điểm “nguy cơ bỏ học” của từng học viên cho cố vấn. Dữ liệu đầu vào gồm thời gian truy cập, bài đã xem và lịch sử hoàn thành.

| Rủi ro | Tác động có thể xảy ra | Cách giảm thiểu |
| --- | --- | --- |
| Hồ sơ hành vi bị dùng ngoài mục đích hỗ trợ học tập | Người học bị đánh giá hoặc theo dõi ngoài mong đợi | Xác định mục đích hẹp; giới hạn người xem, thông báo và căn cứ phù hợp. |
| Điểm dự đoán sai | Học viên bị gắn nhãn không công bằng | Kiểm tra chất lượng mô hình; cho phép người có trách nhiệm xem xét và sửa sai; tránh quyết định bất lợi tự động khi chưa được đánh giá. |
| Chia sẻ toàn bộ log thô | Lộ lịch học, hoạt động và thông tin không cần thiết | Chỉ chuyển tín hiệu tối thiểu; ưu tiên tổng hợp hoặc giải thích phù hợp. |
| Giữ hồ sơ dự đoán vô thời hạn | Tăng nguy cơ lộ và đánh giá sai về sau | Đặt thời hạn cụ thể; kiểm tra nhu cầu lưu lại và quy trình xóa. |

Không nên xem “đã có mô hình hoạt động” là bằng chứng đã đạt yêu cầu về quyền riêng tư. Kết quả PIA có thể dẫn đến thay đổi thiết kế, thu hẹp phạm vi hoặc chưa triển khai tính năng.

## 11. Trách nhiệm vận hành và ứng phó sự cố

Bảo vệ dữ liệu cá nhân là trách nhiệm liên chức năng:

- **Product/Business** xác định mục đích, lợi ích người dùng và phạm vi tính năng.
- **Engineering/Architecture** áp dụng giới hạn dữ liệu, phân quyền, quy trình xóa và kiểm soát luồng dữ liệu.
- **Security/Operations** bảo vệ hệ thống, giám sát truy cập và hỗ trợ xử lý sự cố.
- **Legal/Privacy/Compliance** xác định yêu cầu pháp lý áp dụng, đánh giá rủi ro, thông báo và quy trình thực hiện quyền.
- **Support** tiếp nhận đúng yêu cầu, xác minh hợp lý và chuyển đến luồng xử lý có kiểm soát.

Khi nghi ngờ lộ hoặc sử dụng sai dữ liệu, cần cô lập nguyên nhân, bảo toàn bằng chứng cần thiết, đánh giá loại dữ liệu/người bị ảnh hưởng, phối hợp đội có trách nhiệm và thực hiện nghĩa vụ thông báo nếu áp dụng. Không tự suy đoán rằng sự cố đã được xử lý xong chỉ vì lỗ hổng kỹ thuật được vá: còn phải xem xét dữ liệu bị truy cập, bị sao chép hoặc được gửi đến đâu.

Các chỉ số vận hành có thể theo dõi gồm số luồng dữ liệu đã lập bản đồ, tỷ lệ kho lưu có chủ sở hữu và hạn giữ, thời gian xử lý yêu cầu dữ liệu, tác vụ xóa lỗi chưa khắc phục, số tích hợp được đánh giá và rủi ro PIA chưa đóng. Chỉ số cần tổng hợp phù hợp để bản thân hệ thống giám sát không trở thành nguồn thu thập quá mức.

## 12. Tình huống xuyên suốt: bổ sung tính năng “Gợi ý khóa học”

Giả sử nền tảng muốn giới thiệu khóa học theo tiến độ người dùng.

**Phương án ban đầu:** SDK thu mọi lần xem trang, toàn bộ địa chỉ IP, thiết bị và lịch sử tìm kiếm; dữ liệu gửi sang đối tác phân tích; giữ vô thời hạn để “có thể dùng sau”; không có thiết lập quyền riêng tư hoặc cách thực hiện yêu cầu xóa.

**Thiết kế sau khi áp dụng nguyên tắc quyền riêng tư:**

1. **Mục đích rõ:** gợi ý khóa học liên quan dựa trên khóa đã học và sở thích do người dùng chủ động chọn.
2. **Thu thập ít hơn:** thử gợi ý từ danh mục đã đăng ký và tiến độ học; chỉ bổ sung tín hiệu cần thiết sau khi chứng minh được lợi ích, căn cứ và mức độ phù hợp.
3. **Mặc định phù hợp:** không bật các hoạt động theo dõi không cần cho dịch vụ cơ bản khi chưa đáp ứng điều kiện xử lý; cho người dùng biết và điều chỉnh lựa chọn.
4. **Ít chia sẻ:** ưu tiên xử lý trong hệ thống; nếu dùng đối tác, chỉ gửi trường tối thiểu, xác định trách nhiệm và điều kiện xóa.
5. **Giới hạn lưu giữ:** đặt quy tắc giữ riêng cho tín hiệu gợi ý; xóa hoặc tổng hợp khi hết giá trị sử dụng, có tính đến nghĩa vụ còn áp dụng.
6. **Thực hiện quyền:** cung cấp cách truy cập, sửa thông tin sở thích, ngừng dùng dữ liệu cho mục đích gợi ý khi phù hợp và xử lý yêu cầu xóa.
7. **Đánh giá trước triển khai:** cập nhật data map, kiểm tra rủi ro lập hồ sơ hành vi và thực hiện PIA/DPIA nếu cần.

Điểm cốt lõi: nhóm không thể dùng câu “đã bảo mật database” để trả lời câu hỏi “có nên thu thập và phân tích dữ liệu này hay không?”. Hai quyết định phải được xem xét cùng nhau.

## 13. Danh sách kiểm tra khi thiết kế hoặc review tính năng

Dùng các câu hỏi sau tại các mốc review yêu cầu, thiết kế và phát hành:

- [ ] Mỗi loại dữ liệu có mục đích cụ thể, căn cứ xử lý được xác định và chủ sở hữu chịu trách nhiệm?
- [ ] Đã cân nhắc cách thực hiện với ít dữ liệu, ít chi tiết hoặc ít thời gian giữ hơn?
- [ ] Thông báo quyền riêng tư và lựa chọn của người dùng phản ánh đúng luồng xử lý?
- [ ] Các quyền mặc định, truy cập nội bộ và quyền API đã theo nguyên tắc tối thiểu cần thiết?
- [ ] Đã lập bản đồ dữ liệu ở API, log, cache, analytics, backup và bên xử lý ngoài?
- [ ] Có quy tắc lưu giữ, tác vụ xóa và phương án xử lý bản sao hoặc ngoại lệ hợp lệ?
- [ ] Có đường tiếp nhận, xác minh và thực hiện các quyền dữ liệu áp dụng?
- [ ] Đã đánh giá tác động/rủi ro khi thay đổi loại dữ liệu, cách theo dõi, đối tác hoặc quy mô?
- [ ] Có người chịu trách nhiệm, bằng chứng kiểm tra và phương án phản ứng khi sự cố xảy ra?

## Ghi nhớ

Bảo vệ dữ liệu cá nhân là một **chuỗi quyết định có thể kiểm chứng** trong suốt vòng đời dữ liệu: biết vì sao cần dữ liệu, lấy vừa đủ, xử lý và chia sẻ đúng phạm vi, bảo vệ an toàn, tôn trọng quyền của cá nhân, và chấm dứt lưu giữ khi không còn căn cứ. Privacy by Design giúp đưa những quyết định đó vào kiến trúc và quy trình phát triển ngay từ đầu, thay vì chỉ bổ sung một trang chính sách sau khi hệ thống đã thu thập mọi thứ.
