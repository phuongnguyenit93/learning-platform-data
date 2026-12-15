# Thu thập yêu cầu từ câu chuyện nghiệp vụ và tình huống sử dụng

Một trung tâm đào tạo đưa ra yêu cầu:

> “Học viên xem danh sách lớp đang mở, đăng ký lớp còn chỗ và có thể hủy đăng ký. Nhân viên cần biết lớp nào đã đủ số lượng.”

Nghe có vẻ đơn giản, nhưng nếu lập tức tạo bảng `users`, `courses` và `registrations`, rất nhiều câu hỏi chưa được giải đáp: “khóa học” khác “lớp mở” ra sao? Học viên hủy rồi đăng ký lại có phải là **một** lượt đăng ký hay **hai sự kiện**? “Còn chỗ” tính theo đăng ký đang chờ hay đã xác nhận? Một lớp có thể có nhiều giảng viên không? Nếu hai người cùng đăng ký chỗ cuối, hệ thống làm thế nào để không nhận quá số lượng?

**Thu thập yêu cầu** (*requirements elicitation*) là quá trình khám phá, diễn giải, đối chiếu và xác nhận những câu hỏi như vậy với người hiểu nghiệp vụ. Nó là đầu vào của **mô hình thực thể (entity modeling)**: xác định điều gì cần lưu, quan hệ giữa các đối tượng, quy tắc dữ liệu và cách dữ liệu thay đổi qua thời gian.

Bài học thuộc chương **Mô hình thực thể** trong **DATABASE_FUNDAMENTALS**. Những kết quả thu thập được sẽ dẫn đến bảng, khóa, ràng buộc toàn vẹn, truy vấn SQL, lựa chọn giao dịch và cách truy cập dữ liệu; vì thế yêu cầu không rõ có thể gây lỗi ngay cả khi câu SQL chạy đúng.

## 1. Mục tiêu và sản phẩm đầu ra của quá trình thu thập yêu cầu

Sau bài học, bạn có thể:

- Phân biệt **mục tiêu nghiệp vụ**, **câu chuyện người dùng (user story)**, **tình huống sử dụng (use case)**, **quy tắc nghiệp vụ** và **thiết kế bảng**.
- Khai thác yêu cầu qua phỏng vấn, quan sát quy trình, xem biểu mẫu và phân tích dữ liệu mẫu; biết hỏi lại khi thuật ngữ mơ hồ.
- Từ lời kể xác định **thực thể**, **thuộc tính**, **định danh**, **liên kết**, **bội số** và **tính bắt buộc**.
- Nhận diện **vòng đời**, **ngoại lệ**, **đồng thời**, **lịch sử**, **quyền truy cập** và **nhu cầu báo cáo** có thể làm thay đổi mô hình.
- Chuyển yêu cầu thành **giả định cần xác nhận**, **tiêu chí chấp nhận**, **sơ đồ ER**, **từ điển dữ liệu** và **danh sách quy tắc có thể kiểm thử**.

Một đầu ra hữu ích không chỉ là sơ đồ ER đẹp. Nó nên gồm một bộ thông tin có thể truy vết:

| Đầu ra | Câu hỏi được trả lời | Ví dụ |
| --- | --- | --- |
| **Mục tiêu và phạm vi** | Tính năng giúp ai, giải quyết vấn đề gì, chưa làm gì? | Cho học viên đăng ký hoặc hủy lớp mở; chưa xử lý thanh toán. |
| **Từ điển thuật ngữ** | Các bên đang hiểu “khóa học”, “lớp”, “đăng ký” thế nào? | Một khóa học có thể mở nhiều lớp vào các đợt khác nhau. |
| **User story / use case** | Ai thực hiện hành động nào, theo luồng nào? | Học viên đăng ký lớp còn chỗ. |
| **Quy tắc nghiệp vụ** | Điều gì luôn phải đúng? | Tối đa một đăng ký đang hiệu lực của mỗi học viên trong mỗi lớp. |
| **ERD khái niệm** | Có những thực thể nào, liên hệ với nhau ra sao? | Học viên — Đăng ký — Lớp mở — Khóa học. |
| **Từ điển dữ liệu** | Thuộc tính nào có ý nghĩa gì, bắt buộc không? | `enrollment.status` nhận các trạng thái đã thống nhất. |
| **Tiêu chí chấp nhận** | Làm sao biết tính năng đáp ứng yêu cầu? | Lớp đủ chỗ phải từ chối đăng ký mới. |
| **Quyết định và câu hỏi mở** | Điều gì đã được chốt, điều gì còn phải xác nhận? | Chưa quyết định cho phép danh sách chờ. |

## 2. Bắt đầu từ vấn đề nghiệp vụ, không bắt đầu từ tên bảng

Khi nghe “chúng tôi cần bảng đăng ký”, đừng xem đây là một yêu cầu mô hình dữ liệu đã hoàn chỉnh. Hãy hỏi **tại sao** cần bảng đó và ai thực sự dùng dữ liệu.

Ví dụ:

- **Mục tiêu:** giảm nhập đăng ký bằng tay và tránh nhận vượt số chỗ.
- **Người liên quan:** học viên, nhân viên đào tạo, giảng viên, bộ phận hỗ trợ và người quản lý.
- **Quy trình hiện tại:** học viên gửi biểu mẫu; nhân viên kiểm tra Excel rồi xác nhận.
- **Điểm đau:** hai nhân viên có thể đồng thời thấy cùng một chỗ trống; thống kê đăng ký bị chậm; lịch sử hủy khó truy cứu.
- **Kết quả mong đợi:** học viên biết ngay đăng ký có được chấp nhận hay không, nhân viên tra cứu đúng số người đang học.

Từ đó mới đặt câu hỏi về cách lưu trữ. **Mục tiêu nghiệp vụ** trả lời “vì sao”; **yêu cầu chức năng** trả lời “hệ thống cần làm gì”; **mô hình dữ liệu** trả lời “phải biểu diễn những sự thật nào để hỗ trợ việc đó”.

### Các bên cần trao đổi

| Nhóm | Họ có thể cung cấp điều gì? | Câu hỏi gợi mở |
| --- | --- | --- |
| **Người thực hiện trực tiếp** | Các bước thực tế, ngoại lệ, thao tác thủ công. | “Khi một lớp đã kín nhưng học viên vẫn muốn học, anh/chị xử lý thế nào?” |
| **Người ra chính sách** | Quy định về số chỗ, hủy lớp, đăng ký lại. | “Hủy đăng ký có được hoàn tác không? Có giới hạn thời hạn hủy không?” |
| **Người quản lý/báo cáo** | Chỉ số, thời điểm chốt số liệu, nhu cầu lịch sử. | “Tổng số đăng ký nghĩa là lượt đã từng đăng ký hay số đang hiệu lực?” |
| **Đội kỹ thuật/vận hành** | Tích hợp, hệ thống nguồn, độ trễ, quyền, nhập dữ liệu. | “Thông tin học viên lấy từ hệ đăng nhập hay do người dùng nhập lại?” |
| **Bộ phận hỗ trợ/kiểm toán** | Khiếu nại, thay đổi trạng thái, bằng chứng cần lưu. | “Khi có tranh chấp, phải biết ai hủy và hủy lúc nào không?” |

Không nhất thiết tổ chức buổi họp lớn cho mọi tính năng. Nhưng **chỉ hỏi một người** thường khiến mô hình bỏ qua các ngoại lệ mà người đó ít gặp.

## 3. Nguồn thu thập yêu cầu và cách kiểm chứng

Không phải mọi yêu cầu đều xuất hiện trong một cuộc phỏng vấn. Nhiều quy tắc nằm trong tài liệu cũ, biểu mẫu, dữ liệu và những bước xử lý ngoài hệ thống.

### 3.1. Phỏng vấn có cấu trúc

Bắt đầu từ một tình huống cụ thể: “Hãy kể lần gần nhất một học viên đăng ký lớp sắp đầy”. Sau đó hỏi:

1. Ai yêu cầu và ai phê duyệt?
2. Trạng thái ban đầu là gì?
3. Những điều kiện nào phải đúng mới được đăng ký?
4. Thông tin được lấy từ đâu, ai nhập và ai sửa?
5. Khi quy trình thành công thì dữ liệu nào thay đổi?
6. Điều gì xảy ra nếu bước này thất bại?
7. Các trường hợp hiếm gặp nhưng quan trọng là gì?
8. Sau một tháng, ai cần đọc lại dữ liệu này?

Câu hỏi “**lần gần nhất đã xảy ra như thế nào?**” thường hữu ích hơn “hệ thống lý tưởng của anh/chị cần gì?”, vì nó giúp phát hiện hành vi thực tế thay vì chỉ nghe mô tả khái quát.

### 3.2. Quan sát quy trình và artefact hiện có

Có thể quan sát nhân viên xác nhận đăng ký, xem biểu mẫu nhận học viên, bảng Excel đang dùng, email thông báo và báo cáo định kỳ. Khi xem một cột tên “Mã lớp”, cần hỏi:

- Mã có duy nhất trong toàn trung tâm hay chỉ trong một học kỳ?
- Một lớp có thể đổi mã không?
- Khi đổi mã, các đăng ký cũ phải hiển thị mã nào?
- Dấu gạch, chữ hoa/chữ thường có ý nghĩa không?

**Dữ liệu mẫu không tự chứng minh quy tắc.** Nếu Excel hiện chưa có mã lớp trùng, điều đó không có nghĩa nghiệp vụ cấm mọi trường hợp trùng. Quy tắc cần được người có thẩm quyền xác nhận.

### 3.3. Phân tích ngoại lệ và đối chiếu nhiều nguồn

Hãy yêu cầu ít nhất một ví dụ về **trường hợp bình thường**, **trường hợp biên** và **trường hợp thất bại**. Những chỗ bất đồng giữa hai người thường là thông tin có giá trị:

> Nhân viên A: “Mỗi học viên chỉ được đăng ký một lần.”
>
> Nhân viên B: “Học viên hủy rồi đăng ký lại là chuyện thường.”

Hai phát biểu chưa chắc mâu thuẫn: câu đầu có thể nghĩa là **tối đa một đăng ký đang hiệu lực**, còn câu thứ hai nói về **lịch sử nhiều lần đăng ký**. Nếu không hỏi rõ, thiết kế khóa chính có thể trở nên quá chặt.

## 4. Câu chuyện người dùng (user story) nói lên điều gì?

User story là cách mô tả ngắn gọn nhu cầu từ góc nhìn người hưởng lợi. Một mẫu thường gặp:

> **Là** [vai trò], **tôi muốn** [khả năng] **để** [giá trị mang lại].

Ví dụ:

> Là **học viên**, tôi muốn **đăng ký lớp còn chỗ** để **được tham gia đợt học phù hợp**.

Câu này hữu ích để thảo luận **ai**, **muốn làm gì** và **vì sao**, nhưng chưa đủ để thiết kế khóa, ràng buộc hoặc giao dịch.

### 4.1. Tách user story và tiêu chí chấp nhận

Một bộ tiêu chí chấp nhận sơ bộ:

- Chỉ những **lớp đang mở đăng ký** mới nhận đăng ký.
- Học viên không có **đăng ký đang hiệu lực** cho cùng lớp mới được tạo đăng ký mới.
- Nếu lớp đã đủ số chỗ, hệ thống từ chối và hiển thị lý do.
- Khi đăng ký thành công, hệ thống lưu lớp, học viên, trạng thái và thời điểm xác nhận.
- Nếu học viên hủy, trạng thái cũ vẫn có thể được truy cứu theo chính sách lưu lịch sử.

Tuy vậy, “đủ số chỗ” và “đang hiệu lực” là hai cụm phải định nghĩa rõ hơn. Tiêu chí chấp nhận chỉ thực sự dùng để kiểm thử khi những từ mơ hồ đã được chuyển thành **điều kiện có thể xác định đúng/sai**.

### 4.2. User story không đồng nghĩa một bảng

Không tạo bảng `registrations` chỉ vì story chứa động từ “đăng ký”, cũng không tạo bảng `notifications` chỉ vì story nói “thông báo”. Story gợi ý **hành vi**; phân tích nghiệp vụ mới giúp quyết định cần lưu một bản ghi bền vững, một trạng thái, một sự kiện hay chỉ tạo kết quả tạm thời.

Ví dụ “hiển thị số chỗ còn lại” thường là **giá trị tính được** từ `capacity` và số đăng ký có hiệu lực. Có thể không cần lưu một cột `remaining_seats` riêng, trừ khi có lý do hiệu năng/đồng thời và cơ chế giữ đồng bộ rõ ràng.

## 5. Tình huống sử dụng (use case) làm rõ luồng và ngoại lệ

User story phù hợp để diễn đạt mục tiêu; **use case** mô tả chi tiết quá trình tương tác nhằm đạt mục tiêu đó.

### Use case UC-01: Học viên đăng ký một lớp đang mở

| Thành phần | Nội dung |
| --- | --- |
| **Mục tiêu** | Tạo đăng ký có hiệu lực cho học viên vào lớp còn chỗ. |
| **Tác nhân chính** | Học viên đã đăng nhập. |
| **Tác nhân phụ** | Dịch vụ xác thực hoặc dịch vụ gửi thông báo (nếu có). |
| **Tiền điều kiện** | Xác định được học viên; lớp tồn tại và trong thời gian cho phép đăng ký. |
| **Kích hoạt** | Học viên nhấn “Đăng ký” ở trang chi tiết lớp. |
| **Hậu điều kiện thành công** | Có một lượt đăng ký mới ở trạng thái hiệu lực; số chỗ được tính nhất quán. |
| **Hậu điều kiện thất bại** | Không có đăng ký có hiệu lực mới; hiển thị lý do phù hợp. |
| **Dữ liệu cần ghi** | Định danh học viên, định danh lớp, trạng thái, thời điểm đăng ký, thông tin audit cần thiết. |

**Luồng chính:**

1. Học viên chọn lớp mở và gửi yêu cầu đăng ký.
2. Hệ thống xác định học viên từ phiên đăng nhập.
3. Hệ thống kiểm tra lớp còn trong thời gian nhận đăng ký.
4. Hệ thống kiểm tra học viên chưa có đăng ký có hiệu lực trong lớp.
5. Hệ thống kiểm tra giới hạn số chỗ theo quy tắc đã thống nhất.
6. Hệ thống ghi đăng ký mới một cách an toàn trước các yêu cầu đồng thời.
7. Hệ thống trả kết quả thành công và thông tin đăng ký.

**Luồng thay thế/ngoại lệ:**

- **A1 — Lớp đã khóa đăng ký:** không ghi đăng ký, trả trạng thái “đã đóng”.
- **A2 — Lớp hết chỗ:** không ghi đăng ký, trả “hết chỗ”.
- **A3 — Đã đăng ký:** không tạo bản ghi có hiệu lực thứ hai; có thể trả về đăng ký hiện tại.
- **A4 — Hai học viên lấy chỗ cuối:** chỉ một giao dịch được chấp nhận theo cơ chế đảm bảo số chỗ; yêu cầu còn lại nhận lỗi phù hợp.
- **A5 — Lỗi DBMS hoặc kết nối:** bảo đảm kết quả ghi không ở trạng thái nửa chừng; ứng dụng không báo thành công khi chưa có xác nhận.
- **A6 — Gửi lại cùng yêu cầu:** cần quyết định quy tắc *idempotency* hoặc cách trả kết quả để không phát sinh đăng ký lặp.

Đến đây ta đã có thông tin để hỏi tiếp về **trạng thái lớp**, **lịch sử đăng ký**, **giao dịch đồng thời**, **định danh** và **xử lý retry**. Đây mới là chất liệu thực tế của mô hình thực thể.

## 6. Xác định phạm vi và giả định trước khi vẽ ERD

Để bài thực hành nhất quán, ta chọn **một phiên bản MVP minh họa** cho trung tâm đào tạo, chưa phải chân lý cho mọi nền tảng:

| Quyết định minh họa | Phạm vi áp dụng | Cần hỏi lại khi nào? |
| --- | --- | --- |
| Một trung tâm đang vận hành hệ thống. | Chưa có nhiều tổ chức/tenant. | Khi nền tảng phục vụ nhiều trung tâm, mã và FK có thể phải mang phạm vi tổ chức. |
| Một khóa học có thể được mở nhiều lần. | Tách **khóa học** và **lớp mở**. | Khi hệ thống chỉ quản lý nội dung tự học không có lớp cụ thể. |
| Một lớp mở có đúng một giảng viên phụ trách. | `class_offerings.instructor_id` bắt buộc. | Khi có đồng giảng viên hoặc thay đổi phụ trách theo buổi. |
| Một đăng ký mới được xác nhận ngay nếu còn chỗ. | Không có trạng thái chờ thanh toán hay danh sách chờ. | Khi thêm thanh toán, giữ chỗ hoặc phê duyệt thủ công. |
| Mỗi học viên có tối đa một đăng ký `active` trong một lớp tại một thời điểm. | Cho phép lưu đăng ký `cancelled` cũ và đăng ký lại bằng bản ghi mới. | Khi cần giữ lịch sử chuyển trạng thái trong cùng một bản ghi hoặc cấm đăng ký lại. |
| Số người đang học là số đăng ký `active`. | Không đếm đăng ký `cancelled`. | Khi có danh sách chờ, tạm giữ chỗ hoặc trạng thái tạm dừng. |
| Hủy đăng ký giữ lại bản ghi lịch sử. | Không xóa vật lý ngay. | Khi có chính sách xóa dữ liệu cá nhân hoặc thời hạn lưu trữ. |

**Lý do phải viết ra các giả định:** nếu bỏ qua bước này, người thiết kế có thể vô thức tự quyết rằng “một lớp có một giảng viên”, “đăng ký lại là tạo hàng mới” và “hết chỗ là đếm tất cả đăng ký”. Người dùng sau đó khó nhận ra thiết kế đã thay mặt họ đưa ra những quyết định nghiệp vụ.

## 7. Từ lời kể tới danh sách thực thể ứng viên

Một kỹ thuật khởi đầu là gạch chân **danh từ** trong câu chuyện: học viên, khóa học, lớp mở, giảng viên, đăng ký, chỗ trống, lịch học, thông báo. Đây là **gợi ý**, không phải thuật toán chuyển mọi danh từ thành bảng.

Để đánh giá một khái niệm có nên thành thực thể, hãy hỏi:

- Nó có **định danh** hoặc cách phân biệt các trường hợp riêng lẻ không?
- Nó có **thuộc tính** của riêng nó không?
- Nó tồn tại và thay đổi **độc lập** với thuộc tính của đối tượng khác đến mức nào?
- Các bên có cần **truy vấn, tham chiếu, kiểm soát lịch sử** của nó không?
- Đây là **đối tượng nghiệp vụ**, **mối liên kết có thuộc tính**, **giá trị**, **trạng thái** hay **kết quả tính toán**?

| Thuật ngữ xuất hiện | Phân loại ứng viên | Lý do / câu hỏi cần xác minh |
| --- | --- | --- |
| **Học viên** | Thực thể `Learner` | Có định danh, hồ sơ và nhiều lượt đăng ký. |
| **Khóa học** | Thực thể `Course` | Mô tả nội dung chương trình; có thể được mở thành nhiều lớp. |
| **Lớp mở** | Thực thể `ClassOffering` | Có đợt mở, thời gian, chỉ tiêu và trạng thái riêng. |
| **Giảng viên** | Thực thể `Instructor` trong MVP | Có định danh, được phân công phụ trách lớp. |
| **Lượt đăng ký** | Thực thể liên kết `Enrollment` | Nối học viên với lớp, có trạng thái, thời điểm, lịch sử. |
| **Số chỗ còn lại** | Thuộc tính **dẫn xuất** | Có thể tính từ sức chứa và số đăng ký `active`; nếu lưu bản sao phải đồng bộ. |
| **Trạng thái lớp** | Thuộc tính/miền giá trị | `open`, `closed`,... cần định nghĩa vòng đời. |
| **Thông báo thành công** | Thường là kết quả hành vi | Không nhất thiết là bảng; chỉ tạo thực thể nếu yêu cầu lưu lịch sử gửi/nhận. |
| **Lịch học theo buổi** | Có thể là thực thể `ClassSession` | Chỉ thêm khi có yêu cầu quản lý từng buổi, phòng, điểm danh, thay lịch. |
| **Báo cáo số học viên** | Truy vấn hoặc mô hình đọc | Không phải mặc định một bảng nghiệp vụ riêng. |

**Nguyên tắc:** Danh từ gợi ý thực thể; **định danh, vòng đời, quan hệ và yêu cầu lưu trữ** mới quyết định mô hình.

### Phân biệt “Course” và “ClassOffering”

Đây là điểm rất dễ nhầm:

- **Khóa học (`Course`):** chương trình “SQL cơ bản” với mã nội dung `SQL101`.
- **Lớp mở (`ClassOffering`):** lần mở `SQL101` vào tháng 3, tối đa 25 học viên, do giảng viên A phụ trách.
- **Đăng ký (`Enrollment`):** học viên B tham gia lớp mở tháng 3, không phải chỉ “có liên kết với nội dung SQL101”.

Nếu chỉ có một bảng `courses` chứa luôn `capacity` và `instructor_id`, sẽ khó biểu diễn cùng một chương trình mở nhiều đợt với giảng viên và sức chứa khác nhau.

## 8. Xác định thuộc tính, định danh và quy tắc giá trị

Sau khi có thực thể ứng viên, hỏi **mỗi thực thể cần biết gì** và **giá trị nào là sự thật nghiệp vụ**.

Ví dụ:

| Thực thể | Thuộc tính cốt lõi | Ghi chú cần hỏi |
| --- | --- | --- |
| `Learner` | `learner_id`, `display_name`, `email` | Email có bắt buộc/duy nhất không? Một người có thể đổi email không? |
| `Course` | `course_id`, `code`, `title` | `code` có duy nhất trên toàn danh mục hay chỉ trong bộ phận? |
| `Instructor` | `instructor_id`, `name` | Có dùng chung bảng tài khoản hay cần định danh giảng viên riêng? |
| `ClassOffering` | `class_id`, `course_id`, `instructor_id`, `capacity`, `registration_status`, `starts_at` | Thời gian theo vùng nào? Số chỗ có thể thay đổi không? |
| `Enrollment` | `enrollment_id`, `learner_id`, `class_id`, `status`, `registered_at`, `cancelled_at` | Hủy có lý do không? Có cho phép đăng ký lại? |

Các cột trên là **ứng viên**. Không phải mọi giá trị đều cần xuất hiện trong bản phát hành đầu. Hãy gắn mỗi thuộc tính với **một mục đích đã được xác nhận** hoặc yêu cầu truy vấn/kiểm toán cụ thể.

### Định danh kỹ thuật khác mã nghiệp vụ

`learner_id` và `class_id` là định danh kỹ thuật ổn định. `course.code` như `SQL101` là mã nghiệp vụ có thể xuất hiện trên giao diện; mã có thể thay đổi theo chính sách.

Cần phân biệt:

- **Khóa chính (`PRIMARY KEY`):** định danh bản ghi trong bảng.
- **Khóa ứng viên/`UNIQUE`:** ngăn trùng theo phạm vi nghiệp vụ, ví dụ `course.code` nếu được chốt là duy nhất.
- **Khóa ngoại (`FOREIGN KEY`):** tham chiếu thực thể liên quan, ví dụ `class_offerings.course_id`.
- **Thuộc tính bắt buộc (`NOT NULL`):** yêu cầu luôn có giá trị.
- **Miền giá trị (`CHECK` hoặc bảng tra cứu):** ví dụ `capacity > 0`, trạng thái nằm trong tập được phép.

Không tự khai báo `UNIQUE(email)` chỉ vì nhiều ứng dụng làm như vậy; hãy hỏi email có phải định danh tài khoản duy nhất không, có cho người dùng chung email không, và quy tắc chữ hoa–thường ra sao.

## 9. Nhận diện liên kết, bội số và tính bắt buộc

Động từ và cụm động từ trong câu chuyện thường gợi ra **quan hệ**: “khóa học **được mở thành** lớp”, “giảng viên **phụ trách** lớp”, “học viên **đăng ký** lớp”.

Đặt hai câu hỏi cho mỗi liên kết:

1. **Bội số (*cardinality*):** một bản ghi phía A có thể liên hệ với bao nhiêu bản ghi phía B?
2. **Tính bắt buộc (*optionality*):** có thể không có bản ghi liên quan không?

| Quan hệ | Quy tắc minh họa | Cần kiểm tra |
| --- | --- | --- |
| `Course` → `ClassOffering` | Một khóa học có **0..N** lớp mở; mỗi lớp mở thuộc **đúng 1** khóa học. | Có lớp tự do không thuộc chương trình? |
| `Instructor` → `ClassOffering` | Một giảng viên phụ trách **0..N** lớp; mỗi lớp có **đúng 1** giảng viên. | Có đồng giảng viên không? |
| `Learner` → `Enrollment` | Một học viên có **0..N** đăng ký; mỗi đăng ký thuộc **đúng 1** học viên. | Có đăng ký hộ hoặc nhóm không? |
| `ClassOffering` → `Enrollment` | Một lớp có **0..N** đăng ký; mỗi đăng ký thuộc **đúng 1** lớp. | Có giới hạn sức chứa và trạng thái không? |

Học viên–lớp về bản chất là quan hệ **nhiều–nhiều**. `Enrollment` là **thực thể liên kết** cần thiết vì ta phải lưu trạng thái và thời điểm của chính mối quan hệ đó.

### Sơ đồ ER khái niệm của MVP

```mermaid
erDiagram
    COURSE ||--o{ CLASS_OFFERING : "duoc mo thanh"
    INSTRUCTOR ||--o{ CLASS_OFFERING : "phu trach"
    LEARNER ||--o{ ENROLLMENT : "thuc hien"
    CLASS_OFFERING ||--o{ ENROLLMENT : "nhan"

    COURSE {
        bigint course_id PK
        string code UK
        string title
    }
    INSTRUCTOR {
        bigint instructor_id PK
        string name
    }
    LEARNER {
        bigint learner_id PK
        string display_name
        string email
    }
    CLASS_OFFERING {
        bigint class_id PK
        bigint course_id FK
        bigint instructor_id FK
        int capacity
        string registration_status
        datetime starts_at
    }
    ENROLLMENT {
        bigint enrollment_id PK
        bigint class_id FK
        bigint learner_id FK
        string status
        datetime registered_at
        datetime cancelled_at
    }
```

Trong sơ đồ, ký hiệu `||` biểu thị **đúng một**, còn `o{` biểu thị **không hoặc nhiều** ở phía liên kết tương ứng. Đây là bản **khái niệm/lô-gic sơ bộ**: tên kiểu `datetime` chỉ nói “cần dữ liệu thời gian”, chưa quyết định kiểu vật lý cụ thể của một DBMS. Quy tắc “tối đa một đăng ký `active` cho một cặp học viên–lớp” cũng chưa được thể hiện hết bằng các nhãn đơn cột trong sơ đồ; cần viết riêng thành bất biến.

## 10. Từ liên kết sang quy tắc nghiệp vụ có thể kiểm thử

Một **bất biến (invariant)** là điều kiện phải luôn đúng trong các trạng thái dữ liệu được hệ thống chấp nhận. Nó cần diễn đạt rõ đến mức có thể kiểm tra.

| Mã | Quy tắc nghiệp vụ đã chọn cho MVP | Có thể bảo vệ bằng gì? |
| --- | --- | --- |
| BR-01 | Mỗi lớp mở thuộc đúng một khóa học tồn tại. | `course_id NOT NULL` và `FOREIGN KEY`. |
| BR-02 | Mỗi lớp có một giảng viên phụ trách tồn tại. | `instructor_id NOT NULL` và `FOREIGN KEY`. |
| BR-03 | Số chỗ tối đa của lớp lớn hơn 0. | `CHECK (capacity > 0)`. |
| BR-04 | Một đăng ký thuộc đúng một học viên và một lớp. | Hai khóa ngoại `NOT NULL`. |
| BR-05 | Một học viên có tối đa một đăng ký `active` cho cùng lớp. | Ràng buộc duy nhất có điều kiện hoặc cơ chế tương đương theo DBMS. |
| BR-06 | Số đăng ký `active` của lớp không vượt quá `capacity`. | Giao dịch và kiểm soát đồng thời; `CHECK` trên một hàng **không đủ**. |
| BR-07 | Chỉ lớp có trạng thái `open` mới nhận đăng ký mới. | Logic nghiệp vụ trong cùng cơ chế ghi an toàn với thay đổi trạng thái. |
| BR-08 | Hủy đăng ký giữ lịch sử về người và thời điểm hủy. | Trạng thái, thời điểm, quyền cập nhật và chính sách lưu trữ. |

Những quy tắc về **một hàng** thường có thể đặt bằng `NOT NULL`, `CHECK`, `UNIQUE`. Quy tắc phụ thuộc **nhiều hàng hoặc nhiều hành động đồng thời** (như giới hạn sức chứa) đòi hỏi thiết kế giao dịch phù hợp.

**Không nên nhầm:** “Kiểm tra xem còn chỗ bằng `SELECT COUNT(*)`” **không tự bảo đảm** tránh nhận quá số chỗ khi hai yêu cầu chạy đồng thời. Cần xác định cơ chế khóa/cấp chỗ, cập nhật có điều kiện hoặc mức cô lập tương ứng, và kiểm thử thực tế trên DBMS được chọn.

## 11. Vòng đời và thời gian có thể làm đổi cấu trúc thực thể

Một thực thể không chỉ là danh sách cột. Hãy khám phá **nó được tạo khi nào, đổi trạng thái ra sao và khi nào kết thúc**.

### 11.1. Vòng đời lớp mở

```mermaid
stateDiagram-v2
    [*] --> draft
    draft --> open: cong bo va mo dang ky
    open --> closed: khoa nhan dang ky
    closed --> open: mo lai neu chinh sach cho phep
    closed --> completed: ket thuc khoa hoc
    draft --> cancelled: huy lop
    open --> cancelled: huy lop
    closed --> cancelled: huy lop
    completed --> [*]
    cancelled --> [*]
```

Sơ đồ minh họa các trạng thái dự kiến của `ClassOffering`. Các chuyển trạng thái cần **người có thẩm quyền xác nhận**, ví dụ có được hủy sau khi lớp đã bắt đầu không và lớp bị hủy có hoàn trả học phí không. Không phải trạng thái nào cũng cần một cột/bảng riêng; phụ thuộc nhu cầu truy vấn và lịch sử.

### 11.2. Vòng đời đăng ký

MVP minh họa hai trạng thái: `active` và `cancelled`.

- **Tạo đăng ký:** sinh một bản ghi `Enrollment` với `status = 'active'`.
- **Hủy:** chuyển bản ghi đó sang `cancelled`, ghi `cancelled_at`; giữ lịch sử.
- **Đăng ký lại:** có thể tạo **bản ghi mới** `active`, không tái sử dụng hoặc xóa bản ghi hủy trước đó.

Với quy tắc này, `PRIMARY KEY (learner_id, class_id)` sẽ **quá chặt**, vì không cho phép hai lần đăng ký có lịch sử khác nhau. Chọn `enrollment_id` làm khóa chính và có cơ chế **chặn hai đăng ký `active` đồng thời cho cùng cặp**.

Một phương án nghiệp vụ khác có thể chỉ giữ **một hàng** cho mỗi cặp và lưu thay đổi vào bảng lịch sử sự kiện; lựa chọn nào đúng phải xuất phát từ câu hỏi “cần báo cáo **lượt đăng ký** hay chỉ **quan hệ đang hiệu lực**?”.

### 11.3. Thời điểm hay ngày giờ địa phương?

Câu chuyện “lớp bắt đầu lúc 09:00 ngày 20/03” còn thiếu **múi giờ** và quy tắc lịch. Với sự kiện diễn ra tại một nơi xác định, có thể cần:

- Ngày giờ địa phương theo địa điểm.
- Định danh múi giờ, ví dụ `Asia/Ho_Chi_Minh`.
- Thời điểm đã quy đổi để gửi nhắc và sắp xếp sự kiện, nếu bài toán yêu cầu.

Với đăng ký đã xảy ra, `registered_at` thường là **thời điểm (instant)**. Với lịch lặp hằng tuần, có thể cần cả **thứ trong tuần**, **giờ địa phương** và **vùng**. **Không dùng một kiểu timestamp cho mọi ý nghĩa thời gian** chỉ vì triển khai nhanh.

## 12. Từ mô hình khái niệm đến lược đồ SQL minh họa

Lược đồ sau là **một hiện thực tối giản trên PostgreSQL** cho các quy tắc MVP đã nêu. Nó minh họa bước chuyển từ yêu cầu sang ràng buộc, **không phải mẫu kiến trúc duy nhất**.

```sql
CREATE TABLE learners (
    learner_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    display_name VARCHAR(120) NOT NULL,
    email VARCHAR(255)
);

CREATE TABLE courses (
    course_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    code VARCHAR(40) NOT NULL UNIQUE,
    title VARCHAR(200) NOT NULL
);

CREATE TABLE instructors (
    instructor_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    name VARCHAR(120) NOT NULL
);

CREATE TABLE class_offerings (
    class_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    course_id BIGINT NOT NULL REFERENCES courses(course_id),
    instructor_id BIGINT NOT NULL
        REFERENCES instructors(instructor_id),
    capacity INTEGER NOT NULL CHECK (capacity > 0),
    registration_status VARCHAR(12) NOT NULL
        CHECK (registration_status IN
               ('draft', 'open', 'closed', 'completed', 'cancelled')),
    starts_at TIMESTAMPTZ NOT NULL
);

CREATE TABLE enrollments (
    enrollment_id BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    learner_id BIGINT NOT NULL REFERENCES learners(learner_id),
    class_id BIGINT NOT NULL REFERENCES class_offerings(class_id),
    status VARCHAR(12) NOT NULL
        CHECK (status IN ('active', 'cancelled')),
    registered_at TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    cancelled_at TIMESTAMPTZ,

    CONSTRAINT ck_enrollment_cancelled_at CHECK (
        (status = 'active' AND cancelled_at IS NULL)
        OR
        (status = 'cancelled' AND cancelled_at IS NOT NULL)
    )
);
```

Đối với BR-05, PostgreSQL hỗ trợ **partial unique index**:

```sql
CREATE UNIQUE INDEX uq_active_enrollment_per_class
ON enrollments (learner_id, class_id)
WHERE status = 'active';
```

Ràng buộc này cho phép một học viên có nhiều bản ghi `cancelled` trong cùng lớp, nhưng không cho phép hai bản ghi `active` cùng cặp. **Không phải mọi DBMS đều hỗ trợ cú pháp partial index giống PostgreSQL**; các nền tảng khác cần thiết kế tương đương.

**Giới hạn phải hiểu rõ:**

- Lược đồ **chưa tự bảo đảm BR-06** (số `active` không quá `capacity`), vì cần phối hợp nhiều hàng và các giao dịch đồng thời.
- Lược đồ cũng **chưa tự bảo đảm BR-07** (chỉ đăng ký lớp `open`); phải kiểm tra đúng thời điểm và trong luồng ghi nhất quán.
- Trạng thái `registration_status` chưa mã hóa tất cả chuyển đổi hợp lệ giữa các trạng thái. Có thể cần logic trạng thái ở ứng dụng, thủ tục DBMS hoặc cơ chế riêng.
- `email` chưa có `UNIQUE` vì chính sách danh tính chưa được chốt; thêm ràng buộc khi nghiệp vụ xác nhận phạm vi duy nhất và quy tắc so sánh.
- Lược đồ chưa bao gồm buổi học, thanh toán, chứng chỉ, điểm danh hay thông báo: chúng nằm **ngoài phạm vi MVP** đã đặt.

Đây là lý do **thu thập yêu cầu phải diễn ra trước và trong quá trình mô hình hóa**, thay vì mặc định SQL có thể suy ra chính sách nghiệp vụ.

## 13. Phân biệt dữ liệu được lưu, dữ liệu tính ra và kết quả truy vấn

Trong phỏng vấn, người dùng thường nói “phải có số chỗ còn lại”, “phải biết học viên đang học mấy lớp” hoặc “cần tổng số lượt đăng ký”.

Không phải mỗi cụm danh từ đều cần một cột vật lý.

Ví dụ số chỗ còn lại theo MVP:

```text
remaining_seats =
    class_offerings.capacity
    - số enrollments có status = 'active' của class_id đó
```

Một truy vấn PostgreSQL minh họa:

```sql
SELECT c.class_id,
       c.capacity,
       COUNT(e.enrollment_id) AS active_enrollments,
       c.capacity - COUNT(e.enrollment_id) AS remaining_seats
FROM class_offerings AS c
LEFT JOIN enrollments AS e
       ON e.class_id = c.class_id
      AND e.status = 'active'
GROUP BY c.class_id, c.capacity
ORDER BY c.class_id;
```

Điều kiện `e.status = 'active'` đặt trong `ON` để giữ cả lớp chưa có đăng ký `active`. `COUNT(e.enrollment_id)` cho kết quả 0 ở lớp chưa có hàng khớp vì không đếm `NULL`.

**Nhưng:** truy vấn này hữu ích để **hiển thị** số chỗ, chưa phải cơ chế đủ để **phân bổ chỗ cuối cùng an toàn**. Nếu cần đặt chỗ theo thời gian thực, lớp ứng dụng/DBMS có thể phải duy trì bộ đếm được cập nhật có điều kiện trong cùng giao dịch, hoặc khóa và kiểm tra theo một chiến lược đồng thời đã được kiểm thử.

Có thể **lưu bản sao dữ liệu tính ra** để tăng hiệu năng, nhưng khi đó phải trả lời ai cập nhật nó, xử lý retry ra sao, có thể sai khác trong bao lâu và cách đối soát với dữ liệu gốc.

## 14. Yêu cầu báo cáo cũng tác động đến mô hình thực thể

“Cho biết bao nhiêu học viên đăng ký” có thể có nhiều cách hiểu:

| Câu hỏi của quản lý | Chỉ số đúng cần xác nhận |
| --- | --- |
| “Lớp này còn mấy chỗ?” | `capacity` trừ số đăng ký `active` tại thời điểm kiểm tra. |
| “Có bao nhiêu học viên đang học?” | Có thể là số **học viên khác nhau**, không phải số lượt đăng ký. |
| “Tháng trước có bao nhiêu lượt đăng ký?” | Số sự kiện tạo đăng ký trong tháng, có thể bao gồm đăng ký bị hủy sau đó. |
| “Tỉ lệ hủy là bao nhiêu?” | Cần định nghĩa tử số, mẫu số và khoảng thời gian đo. |
| “Khóa SQL101 có bao nhiêu học viên?” | Đếm theo **lớp mở**, hoặc gộp nhiều lớp của cùng khóa; cần tránh đếm trùng học viên học nhiều đợt. |

**Grain** là mức chi tiết mỗi hàng đại diện cho điều gì: một học viên, một lớp mở, một lượt đăng ký, hay một sự kiện thay đổi trạng thái. Nếu mô hình chỉ lưu trạng thái hiện tại của đăng ký và xóa các bản ghi hủy, báo cáo “tổng số lần đăng ký trong năm” sẽ khó chính xác.

Vì vậy, trước khi quyết định có cần lưu lịch sử, hãy hỏi **người dùng sẽ đo đếm điều gì theo thời gian**. Các yêu cầu phân tích có thể làm thay đổi mô hình OLTP (cần ghi đủ sự kiện nghiệp vụ) hoặc tạo nhu cầu cho kho dữ liệu OLAP trong tương lai.

## 15. Phân biệt yêu cầu chức năng, ràng buộc dữ liệu và yêu cầu phi chức năng

**Yêu cầu chức năng** mô tả hệ thống làm gì, chẳng hạn “cho học viên hủy đăng ký”.

**Ràng buộc nghiệp vụ và dữ liệu** mô tả điều gì phải đúng, chẳng hạn “không có hai đăng ký `active` của một học viên cho cùng lớp”.

**Yêu cầu phi chức năng** mô tả chất lượng hoặc điều kiện hệ thống phải đáp ứng, ví dụ:

- **Hiệu năng:** trang danh sách lớp cần trả lời trong ngưỡng đã thỏa thuận khi có tải thực tế.
- **Đồng thời:** nhiều người cùng đăng ký chỗ cuối không làm vượt sức chứa.
- **Bảo mật:** học viên chỉ xem lịch sử đăng ký của mình; nhân viên có quyền phù hợp mới xem được lớp khác.
- **Riêng tư:** chỉ thu thập thông tin học viên cần thiết, có chính sách thời hạn lưu và quyền truy cập.
- **Khả dụng và phục hồi:** xác định cách khôi phục dữ liệu đăng ký khi lỗi dịch vụ hoặc mất kết nối.
- **Quan sát hệ thống:** cần log/audit cho những thay đổi quan trọng, không lưu thông tin bí mật không cần thiết.
- **Tích hợp:** xác định danh tính học viên đến từ hệ đăng nhập nào và cách đồng bộ thay đổi.

Các yêu cầu phi chức năng **có thể thay đổi lược đồ**. Ví dụ nếu phải lưu ai hủy đăng ký, thêm `cancelled_by` hoặc bảng audit tương ứng. Nếu tích hợp nhiều trung tâm, khóa nghiệp vụ có thể cần phạm vi `organization_id`. Nếu cần nhận đăng ký trong thời gian thực với lưu lượng cao, phải cân nhắc chỉ mục và cách tranh chấp giao dịch.

## 16. Kiểm tra mô hình với các câu hỏi phản ví dụ

Một sơ đồ ER có vẻ hợp lý cho các trường hợp thuận lợi vẫn có thể sai khi gặp ngoại lệ.

Hãy thử những câu hỏi phá vỡ giả định:

1. **Hai học viên có cùng tên** thì có được không? → Tên hiển thị không nên là khóa chính.
2. **Một học viên đổi email** thì lịch sử đăng ký có còn liên kết đúng không? → Ưu tiên ID ổn định.
3. **Cùng khóa SQL101 mở ba lớp** thì lưu được ba lần mở riêng không? → Cần phân biệt `Course` và `ClassOffering`.
4. **Giảng viên nghỉ, người khác dạy thay** thì một cột `instructor_id` còn đủ không? → Có thể cần bảng phân công hoặc lịch sử giảng viên.
5. **Học viên hủy rồi đăng ký lại** thì lưu được hai sự kiện không? → Cần khóa và mô hình vòng đời phù hợp.
6. **Lớp đủ chỗ nhưng có người vừa hủy** thì yêu cầu mới có được xét không? → Cần định nghĩa thời điểm và cơ chế đồng thời.
7. **Hai yêu cầu cùng tranh chỗ cuối** thì có vượt sức chứa không? → Phải kiểm thử giao dịch.
8. **Khóa học bị đổi tên** thì báo cáo năm trước nên hiển thị tên cũ hay mới? → Cần quyết định yêu cầu lịch sử.
9. **Một người đăng ký bằng hai tài khoản** thì hệ nhận biết cùng người không? → Chính sách danh tính ngoài việc đặt `UNIQUE(email)`.
10. **Ứng dụng phục vụ nhiều trung tâm** thì mã lớp có thể lặp giữa trung tâm không? → Phạm vi duy nhất và tenant isolation.
11. **Lịch học chuyển múi giờ** thì thời điểm đã đăng ký bị diễn giải thế nào? → Quy tắc lịch, timezone và thông báo.
12. **Xóa dữ liệu cá nhân** có được giữ lịch sử thống kê hay không? → Chính sách riêng tư và lưu trữ.

Các câu hỏi phản ví dụ giúp phát hiện mối quan hệ 1–1 bị giả định nhầm thành 1–N, khóa tự nhiên không ổn định, hoặc ràng buộc không còn phù hợp khi quy trình phát triển.

## 17. Từ tiêu chí chấp nhận đến kịch bản kiểm thử

Một yêu cầu đáng tin cậy nên có **cách kiểm thử có thể lặp lại**. Định dạng *Given–When–Then* hữu ích để mô tả điều kiện, hành động và kết quả.

### Kịch bản S1: đăng ký thành công

```gherkin
Given học viên A đã đăng nhập và chưa có đăng ký active tại lớp L
And lớp L ở trạng thái open, capacity = 2
And hiện có đúng 1 đăng ký active trong lớp L
When học viên A đăng ký lớp L
Then hệ thống tạo một Enrollment mới ở trạng thái active
And bản ghi liên kết đúng học viên A với lớp L
And số đăng ký active của lớp L trở thành 2
```

### Kịch bản S2: không tạo trùng đăng ký đang hiệu lực

```gherkin
Given học viên A đã có một Enrollment active tại lớp L
When học viên A yêu cầu đăng ký lớp L lần nữa
Then hệ thống không tạo Enrollment active thứ hai cho cùng cặp
And trả kết quả phù hợp với chính sách xử lý yêu cầu lặp
```

### Kịch bản S3: chỗ cuối cùng khi có đồng thời

```gherkin
Given lớp L đang open, capacity = 1
And lớp L chưa có đăng ký active
When học viên A và B gửi yêu cầu đăng ký đồng thời
Then cuối cùng chỉ có tối đa 1 đăng ký active mới được chấp nhận
And không có thời điểm trạng thái đã xác nhận vượt capacity
```

### Kịch bản S4: hủy rồi đăng ký lại

```gherkin
Given học viên A có một Enrollment active ở lớp L
When học viên A hủy đăng ký
Then Enrollment cũ chuyển sang cancelled và có cancelled_at

When học viên A đăng ký lại lớp L khi còn chỗ và đang open
Then tạo một Enrollment active mới
And Enrollment đã cancelled vẫn được giữ cho mục đích lịch sử
```

Những kịch bản này buộc mô hình phải trả lời **liên kết nào tồn tại**, **trạng thái nào được phép**, **khi nào tạo thêm hàng** và **cách ngăn xung đột**. Chúng cũng tạo đầu vào cho kiểm thử nghiệp vụ, tích hợp và giao dịch đồng thời.

## 18. Ma trận truy vết: từ lời kể tới thiết kế

Để tránh vẽ ERD theo cảm tính, tạo ma trận nối yêu cầu với thành phần dữ liệu và kiểm thử.

| Yêu cầu | Thực thể/thuộc tính liên quan | Quy tắc / thực thi dự kiến | Kiểm thử |
| --- | --- | --- | --- |
| US-01: học viên đăng ký lớp | `Learner`, `ClassOffering`, `Enrollment` | FK hợp lệ, lớp open, còn sức chứa. | S1, S3 |
| US-02: không đăng ký trùng | `Enrollment(learner_id, class_id, status)` | Tối đa một `active` cho một cặp. | S2 |
| US-03: cho phép hủy | `Enrollment.status`, `cancelled_at` | Chuyển trạng thái và giữ lịch sử. | S4 |
| US-04: nhân viên xem lớp còn chỗ | `ClassOffering.capacity`, số `Enrollment active` | Tính theo quy tắc đã thống nhất; không đếm đăng ký bị hủy. | Kiểm thử lớp 0, 1 và nhiều đăng ký |
| US-05: mở nhiều lớp cho một khóa | `Course`, `ClassOffering.course_id` | Quan hệ 1–N. | Hai lớp cùng course_id |
| US-06: phân giảng viên | `Instructor`, `ClassOffering.instructor_id` | MVP: mỗi lớp có một giảng viên. | FK không tồn tại và thay đổi phân công |

Ma trận không nhất thiết phải dài hoặc dùng một công cụ đặc biệt. Giá trị của nó là **khi nghiệp vụ thay đổi, ta biết phải xem lại bảng nào, quy tắc nào và test nào**.

## 19. Nhật ký quyết định và câu hỏi còn mở

Đừng để giả định nằm rải rác trong tin nhắn hoặc chỉ tồn tại trong đầu người thiết kế. Một bảng quyết định ngắn giúp cả nhóm phân biệt **đã xác nhận**, **đang giả định** và **chưa giải quyết**.

| ID | Vấn đề | Quyết định/tình trạng minh họa | Người cần xác nhận |
| --- | --- | --- | --- |
| D-01 | Khóa học khác lớp mở? | Đã chọn tách `Course` và `ClassOffering` cho MVP. | Người quản lý đào tạo |
| D-02 | Hủy rồi đăng ký lại? | Giữ lượt cũ và tạo lượt mới khi đủ điều kiện. | Bộ phận vận hành |
| D-03 | Đếm số chỗ? | Đếm các đăng ký `active`. | Quản lý chính sách lớp |
| D-04 | Một lớp có nhiều giảng viên? | Tạm giả định một người phụ trách; **chưa xác nhận khả năng đồng giảng**. | Điều phối giảng viên |
| D-05 | Email có duy nhất? | **Chưa xác nhận**, không áp đặt `UNIQUE`. | Bộ phận tài khoản |
| D-06 | Có danh sách chờ khi hết chỗ? | Ngoài phạm vi MVP; cần quyết định trước giai đoạn tiếp theo. | Quản lý sản phẩm |
| D-07 | Có thanh toán trước khi nhận đăng ký? | Ngoài phạm vi MVP; nếu bổ sung, phải thiết kế riêng trạng thái thanh toán/giữ chỗ. | Tài chính, sản phẩm |
| D-08 | Có nhiều trung tâm/tenant? | MVP giả định một trung tâm. | Kiến trúc sư/đơn vị vận hành |

**Đây là nhật ký ví dụ của bài học**, không phải một bộ quyết định đã được trung tâm thực tế phê duyệt.

Khi có hai người đưa ra quy tắc trái nhau, không nên âm thầm chọn câu trả lời thuận tiện cho SQL. Ghi rõ khác biệt, yêu cầu người có thẩm quyền quyết định và cập nhật lại **story, use case, ERD, DDL và test** cùng lúc.

## 20. Quy trình thực hành cho một yêu cầu mới

Có thể áp dụng quy trình mười bước sau để bắt đầu mô hình thực thể từ một tính năng chưa rõ:

1. **Xác định mục tiêu:** tính năng giải quyết vấn đề nào, phục vụ ai, đo thành công ra sao?
2. **Xác định phạm vi:** điều gì được làm trong phiên bản này, điều gì không?
3. **Lập danh sách các bên liên quan:** ai thực hiện, ai ra chính sách, ai dùng báo cáo, ai vận hành?
4. **Thu thập ví dụ cụ thể:** quy trình thành công, thất bại, trường hợp biên và dữ liệu mẫu.
5. **Viết user story/use case:** nêu mục tiêu, tiền điều kiện, luồng chính, ngoại lệ và hậu điều kiện.
6. **Làm rõ thuật ngữ:** lập từ điển khái niệm, tránh dùng một từ cho hai đối tượng khác nhau.
7. **Liệt kê thực thể/thuộc tính/quan hệ:** xét định danh, vòng đời, bội số và tính bắt buộc.
8. **Viết bất biến và quyết định lưu lịch sử:** xác định phạm vi duy nhất, FK, trạng thái và yêu cầu đồng thời.
9. **Phác ERD, mô hình dữ liệu và kịch bản kiểm thử:** đối chiếu các kết quả với người hiểu nghiệp vụ.
10. **Duy trì ma trận truy vết và nhật ký quyết định:** cập nhật khi có phản hồi, không để thiết kế đi trước xác nhận.

### Bảng kiểm trước khi chốt mô hình

- [ ] Mỗi thực thể có **ý nghĩa riêng** và cách định danh rõ ràng.
- [ ] Các thuật ngữ dễ nhầm đã được định nghĩa (ví dụ “khóa học” và “lớp mở”).
- [ ] Mọi liên kết có **bội số** và **tính bắt buộc** được xác nhận.
- [ ] Quy tắc **duy nhất** có phạm vi rõ ràng: toàn hệ thống, trong tổ chức hay trong từng quan hệ.
- [ ] Thuộc tính **bắt buộc**, **được phép thiếu** và **tính ra được** đã được phân loại.
- [ ] Các trường hợp **hủy, đăng ký lại, thay đổi dữ liệu, xóa mềm** được thảo luận.
- [ ] Các quy tắc **nhiều hàng hoặc truy cập đồng thời** được ghi thành yêu cầu riêng.
- [ ] Nhu cầu **lịch sử, thời gian, báo cáo và quyền truy cập** đã được xem xét.
- [ ] Có ít nhất một **tình huống sai/biên** cho mỗi quy tắc quan trọng.
- [ ] Các quyết định chưa được xác nhận được đánh dấu là **giả định hoặc câu hỏi mở**.

## 21. Bài tập ứng dụng

### Bài 1 — Danh từ nào nên thành thực thể?

Một thư viện nói: “Độc giả mượn sách, có ngày hẹn trả và có thể gia hạn.” Hãy nêu các thực thể ứng viên.

**Gợi ý:** `Reader`, `BookCopy` (cuốn bản thể cụ thể, nếu mỗi bản sao được mượn riêng), `Loan` với ngày mượn, ngày hẹn trả và trạng thái. “Ngày hẹn trả” là **thuộc tính của lượt mượn**, không mặc định là thực thể. Cần hỏi thư viện quản lý “đầu sách” và “bản sao sách” riêng thế nào.

### Bài 2 — Làm rõ quy tắc chưa đủ thông tin

Yêu cầu: “Mỗi học viên chỉ được đăng ký một lần.” Hãy viết ba câu hỏi cần hỏi lại.

**Gợi ý:** “Một lần cho **mỗi lớp** hay **mỗi khóa học**?”; “Hủy rồi có được đăng ký lại không?”; “Cần lưu lịch sử các lần đăng ký không?”. Câu trả lời quyết định dùng khóa ghép hay ID sự kiện và ràng buộc duy nhất có điều kiện.

### Bài 3 — Mô hình hóa lớp mở

Một chương trình `DB101` được mở vào tháng 3 và tháng 6 với hai giảng viên khác nhau. Tại sao một bảng `courses` với `capacity` và `instructor_id` duy nhất có thể không đủ?

**Gợi ý:** Sức chứa và người phụ trách thuộc **từng lần mở lớp**, không nhất thiết thuộc nội dung khóa học. Cần phân biệt `Course` và `ClassOffering` qua liên kết 1–N.

### Bài 4 — Tìm tiêu chí chấp nhận bị thiếu

Story: “Là học viên, tôi muốn đăng ký lớp còn chỗ.” Hãy bổ sung một tiêu chí về trạng thái và một tiêu chí về đồng thời.

**Gợi ý:** Chỉ lớp ở trạng thái `open` mới nhận đăng ký; hai yêu cầu tranh chỗ cuối không được làm số đăng ký có hiệu lực vượt quá `capacity`.

### Bài 5 — Chọn ràng buộc nào?

Lược đồ có `enrollments(enrollment_id, learner_id, class_id, status)`. Hệ cần giữ nhiều bản ghi `cancelled` nhưng chỉ cho một bản ghi `active` của mỗi cặp học viên–lớp. Có nên đặt `UNIQUE(learner_id, class_id)` không?

**Gợi ý:** Không, vì ràng buộc đó chặn cả lịch sử đăng ký lại. Cần chính sách duy nhất **có điều kiện theo trạng thái** hoặc mô hình lưu lịch sử khác, tùy DBMS.

### Bài 6 — Hỏi đúng để phục vụ báo cáo

Quản lý nói: “Tôi cần số học viên từng học khóa SQL101 trong năm.” Hãy hỏi thêm trước khi viết `COUNT(*)`.

**Gợi ý:** Có gộp nhiều lớp mở không? Một người học hai lần có tính hai không? Tính học viên đã hủy, đã hoàn thành hay tất cả lượt đăng ký? Dùng năm của ngày đăng ký hay năm diễn ra lớp? Tất cả ảnh hưởng tới grain và điều kiện tính.

### Bài 7 — Xác định yêu cầu phi chức năng

Hệ thống đăng ký hoạt động bình thường khi thử một người, nhưng nhận quá chỗ trong lúc 100 người đăng ký đồng thời. Đây chỉ là lỗi giao diện?

**Gợi ý:** Không. Đây là vấn đề **toàn vẹn nghiệp vụ dưới truy cập đồng thời**. Phải bổ sung tiêu chí chấp nhận và thiết kế giao dịch/cơ chế cấp chỗ an toàn, rồi kiểm thử với yêu cầu đồng thời.

### Bài 8 — Truy vết từ thay đổi nghiệp vụ

Trung tâm quyết định cho phép một lớp có **nhiều giảng viên**, mỗi người phụ trách những buổi khác nhau. Những thành phần nào cần xem lại?

**Gợi ý:** Quy tắc bội số, mô hình `Instructor`–`ClassOffering`, khả năng có bảng `TeachingAssignment` hoặc `ClassSession`, các cột/FK, use case phân công giảng viên và kiểm thử. Không chỉ sửa một cột trong ERD.

---

**Ghi nhớ:** Mô hình thực thể tốt bắt đầu bằng **câu hỏi đúng về nghiệp vụ**, không bắt đầu bằng `CREATE TABLE`. User story giúp hiểu **mục tiêu**, use case làm rõ **luồng và ngoại lệ**, quy tắc nghiệp vụ xác định **bất biến**, còn ERD cùng từ điển dữ liệu diễn đạt **những sự thật phải lưu và cách chúng liên hệ**. Những giả định chưa được xác nhận phải được ghi rõ; các yêu cầu liên quan lịch sử, truy cập đồng thời, bảo mật và báo cáo cần được xem xét trước khi khóa thiết kế lược đồ.
