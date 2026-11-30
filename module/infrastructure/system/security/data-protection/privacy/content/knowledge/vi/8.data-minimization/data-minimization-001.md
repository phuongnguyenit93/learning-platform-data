# Data minimization là gì?

**Chương:** Tối thiểu hóa dữ liệu  
**Module:** SECURITY_DATA_PROTECTION_PRIVACY — bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân, từ xác định mục đích, giảm thu thập và thông báo minh bạch đến thực hiện quyền của chủ thể dữ liệu, quản lý chia sẻ, lưu giữ, xóa dữ liệu và đánh giá tác động quyền riêng tư.

Khi một nhóm sản phẩm xây tính năng “tiếp tục bài học đang dở”, họ có thể chỉ cần mã tài khoản, mã bài gần nhất và trạng thái học. Nếu biểu mẫu lại yêu cầu ngày sinh, số điện thoại, địa chỉ nhà, vị trí GPS và lịch sử duyệt web thì câu hỏi không chỉ là **“dữ liệu có được bảo vệ bằng mã hóa không?”**, mà trước hết phải là **“vì sao chúng ta cần thu những dữ liệu này?”**

**Data minimization (tối thiểu hóa dữ liệu)** là nguyên tắc thiết kế và quản trị theo đó dữ liệu cá nhân được xử lý phải **phù hợp, liên quan và giới hạn ở mức cần thiết đối với những mục đích đã được xác định**. Nguyên tắc này áp dụng cho cả dữ liệu do cá nhân tự cung cấp, dữ liệu hệ thống tự ghi nhận, dữ liệu được chia sẻ từ đối tác và dữ liệu do thuật toán suy luận.

Tối thiểu hóa không có nghĩa là thu càng ít càng tốt bằng mọi giá. Một hệ thống vẫn cần dữ liệu đủ để thực hiện chức năng, bảo đảm độ chính xác, an toàn, khả năng giải trình và nghĩa vụ hợp lệ. Vấn đề là **mỗi dữ liệu được xử lý phải có lý do cần thiết, phạm vi phù hợp và điểm kết thúc rõ ràng**.

> **Lưu ý pháp lý:** Các quy định có thể khác nhau về tiêu chí, căn cứ xử lý, nghĩa vụ lưu giữ, dữ liệu nhạy cảm và ngoại lệ. Bài học đưa ra cách thực hành mang tính nền tảng; không dùng một con số hoặc danh sách trường dữ liệu chung để tự kết luận tuân thủ pháp luật trong mọi tình huống.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích định nghĩa **data minimization** và mối quan hệ với **purpose limitation**, **Privacy by Design**, **Privacy by Default**.
2. Xác định các chiều cần tối thiểu hóa: **số trường, số bản ghi, độ chi tiết, tần suất, thời gian lưu, số người/bên nhận và dữ liệu dẫn xuất**.
3. Dùng tiêu chí “cần thiết cho mục đích cụ thể” để quyết định giữ, giảm, thay thế hoặc không thu một trường dữ liệu.
4. Đề xuất các biện pháp kỹ thuật trong biểu mẫu, API, nhật ký, hệ thống phân tích, mô hình AI và luồng chia sẻ đối tác.
5. Gắn giảm thiểu dữ liệu với minh bạch, thực hiện quyền cá nhân, lịch lưu giữ, xóa và đánh giá tác động quyền riêng tư.

## 2. Hiểu đúng ba từ khóa: phù hợp, liên quan và cần thiết

Một cách áp dụng thực tế là xem ba tiêu chí sau **cùng nhau**, thay vì chỉ hỏi dữ liệu có “hữu ích” hay không.

| Tiêu chí | Câu hỏi kiểm tra | Ví dụ trong nền tảng học |
|---|---|---|
| **Phù hợp (adequate)** | Dữ liệu có **đủ chất lượng và phạm vi** để đạt đúng mục đích không? | Để cấp chứng nhận hoàn thành, hệ thống có thể cần mã học viên, kết quả và thông tin thể hiện trên chứng nhận theo quy tắc chương trình. |
| **Liên quan (relevant)** | Trường dữ liệu có **quan hệ thực chất** với kết quả cần tạo không? | Mã bài đã học liên quan đến tiếp tục bài đang dở; vị trí GPS chính xác thường không liên quan đến mục đích này. |
| **Giới hạn ở mức cần thiết (limited to what is necessary)** | Có thể đạt mục đích với **ít dữ liệu hơn hoặc cách ít xâm phạm hơn** không? | Để đo tỷ lệ hoàn thành, có thể dùng số liệu tổng hợp phù hợp thay vì xuất email và điểm của toàn bộ học viên cho mọi người phân tích. |

**Cần thiết khác với tiện lợi.** Một nhóm phát triển có thể thấy số điện thoại “hữu ích nếu sau này muốn gửi SMS”, nhưng điều đó chưa giải thích vì sao cần số điện thoại ngay khi người học chỉ muốn tạo tài khoản bằng email. Tương tự, việc một trường dễ thu hoặc có sẵn trong database không tự chứng minh tính cần thiết.

Ngược lại, nếu mục đích là liên hệ qua SMS mà người dùng chủ động chọn, số điện thoại có thể phù hợp; nhưng vẫn cần đánh giá căn cứ xử lý, tính minh bạch, thời gian lưu và cơ chế lựa chọn theo tình huống.

### Data minimization bắt đầu từ mục đích

Trước khi hỏi “có cần trường X không?”, phải trả lời **“cần để làm gì?”**. Ví dụ:

- **Mục đích A:** khôi phục vị trí bài học gần nhất cho tài khoản đăng nhập.
- **Mục đích B:** phát hiện hành vi đăng nhập bất thường nhằm bảo vệ tài khoản.
- **Mục đích C:** gửi email giới thiệu khóa học mới.

Ba mục đích có thể cùng liên quan đến tài khoản, nhưng dữ liệu, độ chi tiết, người nhận và thời hạn lưu khác nhau. Không được gom tất cả dưới nhãn mơ hồ “vận hành và cải thiện sản phẩm” rồi lấy toàn bộ dữ liệu để sử dụng vô hạn định.

## 3. Tối thiểu hóa không chỉ là giảm số cột dữ liệu

Nhiều tổ chức chỉ kiểm tra các trường xuất hiện trên biểu mẫu. Thực tế, mức độ xâm phạm quyền riêng tư còn phụ thuộc số người được theo dõi, độ chính xác, số lần thu, thời gian giữ và phạm vi chia sẻ.

| Chiều tối thiểu hóa | Cách áp dụng | Ví dụ cụ thể |
|---|---|---|
| **Loại trường (attributes)** | Bỏ những thuộc tính không phục vụ mục đích đã chốt. | Không yêu cầu ngày sinh nếu chỉ cần lưu tiến độ bài học. |
| **Số người / bản ghi (population / records)** | Chỉ xử lý nhóm cá nhân và bản ghi thuộc phạm vi nhiệm vụ. | Báo cáo cho doanh nghiệp A chỉ gồm học viên thuộc chương trình A. |
| **Độ chi tiết (granularity)** | Thu mức chi tiết thấp nhất vẫn đủ tạo kết quả. | Dùng tháng sinh thay vì ngày giờ sinh đầy đủ nếu thật sự chỉ cần phân nhóm tuổi và cách này phù hợp. |
| **Tần suất (frequency)** | Không theo dõi liên tục nếu một sự kiện định kỳ hoặc một lần đủ dùng. | Ghi trạng thái hoàn thành khi học viên nộp bài, thay vì gửi vị trí cuộn trang mỗi giây. |
| **Khoảng thời gian (time window)** | Chỉ thu và dùng dữ liệu trong giai đoạn liên quan. | Phân tích lỗi của một bản phát hành bằng khoảng thời gian phù hợp, không tự gom lịch sử mọi năm. |
| **Mức định danh (identifiability)** | Xem có thể dùng thống kê, mã giả hoặc giảm liên kết danh tính khi phù hợp. | Dashboard tổng quan hiển thị số hoàn thành theo khóa thay vì tên từng người. |
| **Người được truy cập (access)** | Giới hạn nhân sự, dịch vụ và tenant được xem hoặc sửa dữ liệu. | Nhân viên hỗ trợ chỉ xem trường cần xử lý ticket. |
| **Bên nhận (sharing)** | Chuyển cho đối tác đúng phần dữ liệu họ cần thực hiện công việc. | Dịch vụ email chỉ nhận địa chỉ gửi và thông tin thông báo cần thiết. |
| **Thời hạn lưu (retention)** | Không giữ dữ liệu nhận diện lâu hơn mức cần thiết hoặc có căn cứ hợp lệ. | Sự kiện dùng để chẩn đoán lỗi có lịch hết hạn riêng với hồ sơ chứng nhận. |
| **Bản sao và dữ liệu dẫn xuất** | Giảm xuất file, bản sao trong BI, cache và tập dữ liệu huấn luyện không cần thiết. | Không đưa ticket hỗ trợ chứa thông tin riêng tư vào tập huấn luyện mặc định. |

Một quyết định tốt có thể kết hợp nhiều chiều: thu ít trường hơn, chỉ trong một khoảng thời gian, giảm độ chính xác và chỉ cung cấp cho bộ phận phù hợp. Chỉ xóa cột tên trong một file có hàng nghìn sự kiện gắn mã thiết bị ổn định thường chưa đủ để giảm khả năng nhận diện.

## 4. Phân biệt với các nguyên tắc và kỹ thuật liên quan

| Khái niệm | Câu hỏi chính | Mối quan hệ với data minimization |
|---|---|---|
| **Purpose specification** | Tổ chức xử lý dữ liệu để đạt kết quả cụ thể nào? | Là tiền đề để biết dữ liệu nào thật sự cần. |
| **Purpose limitation** | Có đang dùng dữ liệu vượt khỏi mục đích đã xác định không? | Ngăn mở rộng sử dụng dữ liệu vì chúng đã có sẵn. |
| **Data minimization** | Có thể đạt mục đích với ít thông tin và ít khả năng nhận diện hơn không? | Giảm dữ liệu được thu, sử dụng, chia sẻ và lưu giữ. |
| **Privacy by Design** | Yêu cầu quyền riêng tư đã được đưa vào kiến trúc, thiết kế và quy trình từ đầu chưa? | Đưa quyết định tối thiểu hóa vào schema, UI, API, data contract và luồng xử lý. |
| **Privacy by Default** | Cấu hình ban đầu có giới hạn dữ liệu và quyền truy cập ở mức cần thiết không? | Không mặc định bật mọi tùy chọn theo dõi hay chia sẻ toàn bộ hồ sơ. |
| **Storage limitation** | Giữ dữ liệu đến khi nào cho mục đích và nghĩa vụ hợp lệ? | Giảm lượng dữ liệu tồn tại theo thời gian; là phần bổ trợ trực tiếp. |
| **Security / mã hóa** | Làm sao bảo vệ dữ liệu trước truy cập, sửa đổi hoặc tiết lộ trái phép? | Bảo vệ dữ liệu còn được giữ; không tự chứng minh dữ liệu đó cần phải thu. |
| **Giả danh / ẩn danh / tổng hợp** | Có thể giảm khả năng liên kết dữ liệu với cá nhân ở mức nào? | Là các kỹ thuật hỗ trợ, nhưng phải đánh giá khả năng tái nhận diện. |

Ví dụ, mã hóa toàn bộ dữ liệu vị trí GPS giúp bảo vệ tính bí mật, nhưng không giải thích được vì sao ứng dụng học trực tuyến cần vị trí chính xác để hiển thị tiến độ. Một hệ thống có thể vừa được mã hóa tốt vừa thu quá mức.

### Không đánh đồng giảm thiểu với ẩn danh

**Giả danh (pseudonymization)** thay hoặc tách dấu hiệu định danh nhưng thường vẫn cho phép liên kết lại với cá nhân qua thông tin bổ sung, nên dữ liệu vẫn thường thuộc phạm vi dữ liệu cá nhân. **Ẩn danh (anonymization)** đòi hỏi đánh giá khả năng nhận diện hợp lý trong bối cảnh; xóa tên, băm email hoặc mã hóa không tự bảo đảm kết quả ẩn danh. **Dữ liệu tổng hợp** cũng có thể làm lộ thông tin khi nhóm quá nhỏ hoặc các bộ lọc kết hợp cho phép suy ngược.

Mục tiêu tối thiểu hóa là chọn **dữ liệu và mức định danh cần thiết** cho mục đích, không phải dùng một kỹ thuật để tuyên bố mọi rủi ro đã biến mất.

## 5. Quy trình sáu bước quyết định một trường dữ liệu có cần hay không

Một quyết định tối thiểu hóa nên có thể được người khác đọc lại và kiểm tra, đặc biệt khi trường dữ liệu làm tăng khả năng nhận diện hoặc rủi ro đối với cá nhân.

### Bước 1 — Xác định một mục đích có ranh giới

Viết mục đích đủ cụ thể: ai được phục vụ, đầu ra cần có, tính năng nào thực hiện và điều kiện áp dụng. Ví dụ: **“Lưu vị trí bài học gần nhất của học viên đang tham gia khóa để họ tiếp tục học khi đăng nhập lại.”**

### Bước 2 — Liệt kê dữ liệu theo yêu cầu thực sự

Liệt kê dữ liệu cần tạo đầu ra thay vì sao chép tất cả trường trong một biểu mẫu cũ. Với tính năng tiếp tục học có thể bắt đầu bằng mã học viên, mã khóa, mã bài gần nhất và trạng thái hoàn thành.

### Bước 3 — Kiểm tra quan hệ cần thiết của từng trường

Với từng trường, trả lời: **nếu không có trường này, điều gì của mục đích sẽ không thực hiện được hoặc trở nên không phù hợp?** Nếu không giải thích được kết quả ảnh hưởng, trường đó chưa có lý do để thu. Phân biệt **bắt buộc**, **chỉ cần trong trường hợp cụ thể**, **có thể suy ra từ dữ liệu khác**, và **không cần**.

### Bước 4 — Tìm phương án ít xâm phạm hơn

Thử giảm độ chi tiết, tần suất, số bản ghi, thời gian lưu hoặc khả năng nhận diện. Có thể dùng mã nội bộ thay họ tên trong dịch vụ phân tích, gửi số liệu tổng hợp thay danh sách cá nhân, hoặc tính kết quả trên thiết bị khi phù hợp. Cần so sánh với tính chính xác, an toàn và nhu cầu hợp lệ của chức năng.

### Bước 5 — Xem cả dữ liệu phát sinh và luồng đến bên nhận

Một sự kiện nhỏ có thể được nhân bản sang log, công cụ giám sát, kho dữ liệu và nhà cung cấp. Hãy lập sơ đồ nguồn, đích, đầu ra suy luận, bản sao và người có quyền xem; tối thiểu hóa phải bao phủ **toàn bộ chuỗi xử lý**.

### Bước 6 — Ghi quyết định, thực thi và rà soát

Ghi mục đích, lý do giữ/bỏ trường, biện pháp, Owner, thời hạn lưu và điều kiện rà soát. Kiểm tra schema/API và hành vi thực tế, không chỉ tài liệu. Khi mục đích thay đổi, phải đánh giá lại thay vì coi dữ liệu cũ tự động được phép dùng cho nhiệm vụ mới.

~~~mermaid
flowchart TD
    A["Mục đích xử lý cụ thể"] --> B["Dữ liệu cần để đạt kết quả"]
    B --> C{"Từng trường có cần thiết?"}
    C -->|"Không"| D["Không thu / loại bỏ"]
    C -->|"Có điều kiện"| E["Thu đúng thời điểm hoặc tình huống"]
    C -->|"Có"| F["Xem phương án ít xâm phạm hơn"]
    E --> F
    F --> G["Giảm độ chi tiết, tần suất, định danh và người nhận"]
    G --> H["Xác định thời hạn, xóa và kiểm soát kỹ thuật"]
    H --> I["Ghi quyết định và kiểm tra thực tế"]
    I -->|"Mục đích thay đổi"| A
~~~

## 6. Phân loại trường bắt buộc, tùy chọn và không cần

Giả sử LearnHub xây tính năng **“tiếp tục bài đang học”**. Đây là một bảng đánh giá sơ bộ để đội sản phẩm và kỹ thuật thảo luận:

| Trường | Quyết định sơ bộ | Vì sao? | Phương án |
|---|---|---|---|
| **learner_id** | Cần một định danh liên kết tiến độ với đúng học viên. | Tránh hiển thị tiến độ của người khác. | Dùng định danh nội bộ với phạm vi truy cập phù hợp. |
| **course_id** | Cần. | Xác định khóa của trạng thái tiến độ. | Giữ đúng khóa đang tham gia. |
| **last_lesson_id** | Cần. | Xác định nơi tiếp tục. | Lưu ID bài, không cần toàn bộ lịch sử cuộn trang. |
| **completion_state** | Có thể cần. | Tránh gợi ý bài đã hoàn tất. | Giá trị trạng thái đơn giản thay vì log từng thao tác. |
| **phone_number** | Thông thường không cần. | Chức năng tiếp tục học không phụ thuộc số điện thoại. | Không yêu cầu số điện thoại cho mục đích này. |
| **date_of_birth** | Thông thường không cần. | Không xác định được bài gần nhất. | Bỏ trường, trừ khi mục đích khác có cơ sở độc lập. |
| **precise_location** | Không phù hợp trong tình huống giả định. | GPS không làm tăng khả năng khôi phục bài. | Không thu từ SDK vị trí. |
| **raw_clickstream** | Thường quá mức. | Một bản ghi trạng thái bài học thường đủ. | Dùng sự kiện hoàn thành hoặc trạng thái cuối thay cho mọi click. |
| **device_id** | Có thể cần cho tính năng đồng bộ theo thiết bị cụ thể, nhưng chưa mặc định cần. | Phụ thuộc thiết kế trải nghiệm nhiều thiết bị. | Xem có thể đồng bộ theo tài khoản và phiên phù hợp. |

**Lưu ý:** “cần” không phải là một nhãn pháp lý vĩnh viễn. Nếu sản phẩm thay đổi mục đích hoặc có nghĩa vụ khác (chẳng hạn yêu cầu bảo vệ tài khoản hay quy tắc phân phối nội dung phù hợp độ tuổi), phải lập đánh giá riêng với dữ liệu và biện pháp tương ứng, không âm thầm gộp vào chức năng tiếp tục học.

## 7. Tối thiểu hóa ở biểu mẫu và trải nghiệm người dùng

Biểu mẫu là nơi rõ nhất để áp dụng **thu đúng lúc, đúng nhu cầu**:

- Chỉ đánh dấu **bắt buộc** những trường cần cho chức năng hoặc nghĩa vụ hợp lệ đang thực hiện.
- **Thu theo từng bước (progressive collection)**: khi người dùng thực sự bật SMS, lúc đó mới yêu cầu số điện thoại; khi phát sinh chứng từ cần thông tin bổ sung, lúc đó mới hỏi trong phạm vi cần thiết.
- Không dùng một ô đồng ý chung để gộp đăng ký dịch vụ, tiếp thị và chia sẻ cho đối tác có mục đích khác nhau khi pháp luật yêu cầu phân tách.
- Giải thích **vì sao cần trường** tại điểm nhập, đặc biệt nếu người dùng khó thấy mối liên hệ với chức năng.
- Không giữ tự động các giá trị nhập dở, tệp tải lên hoặc dữ liệu tự điền khi chưa cần cho mục đích hợp lệ.
- Với dữ liệu liên quan trẻ em hoặc nhóm dễ bị tổn thương, cần xem rủi ro và các điều kiện bảo vệ đặc thù của bối cảnh.

### Ví dụ trước và sau

**Thiết kế ban đầu:** màn hình tạo tài khoản bắt buộc email, mật khẩu, số điện thoại, ngày sinh đầy đủ, địa chỉ, nơi làm việc, ảnh đại diện và GPS.

**Thiết kế đã được tối thiểu hóa:** để khởi tạo một tài khoản cơ bản, chỉ yêu cầu định danh đăng nhập và thông tin xác thực cần thiết theo thiết kế; khi chức năng cụ thể phát sinh nhu cầu, mới thu thêm dữ liệu phù hợp và thực hiện các nghĩa vụ xử lý liên quan. Ảnh đại diện có thể là tùy chọn; vị trí GPS không được thu nếu không có mục đích thực tế phù hợp.

Không nên lưu mật khẩu ở dạng rõ. Việc quản lý thông tin xác thực cần biện pháp bảo mật chuyên biệt, chẳng hạn bộ xử lý mật khẩu phù hợp, nhưng **bảo mật mật khẩu** và **giảm trường hồ sơ** là hai quyết định bổ trợ nhau.

## 8. Tối thiểu hóa trong API, database và các hệ thống phụ trợ

Một UI chỉ hiển thị email và tên vẫn có thể gọi API trả về cả ngày sinh, số điện thoại, địa chỉ, điểm số và dữ liệu nội bộ. Việc không hiển thị trường trên màn hình không làm dữ liệu thôi bị xử lý.

### Ví dụ phản hồi API

**Trả về quá nhiều dữ liệu cho trang danh sách khóa học:**

~~~json
{
  "learner_id": "LRN-2401",
  "display_name": "An",
  "email": "an@example.org",
  "phone": "0900000000",
  "date_of_birth": "1995-07-16",
  "home_address": "Dia chi chi tiet",
  "course_id": "PRIV-101",
  "course_title": "Privacy Fundamentals",
  "completion_percent": 65,
  "internal_support_notes": "..."
}
~~~

**Đáp ứng trang “tiếp tục học” bằng dữ liệu đủ dùng:**

~~~json
{
  "course_id": "PRIV-101",
  "course_title": "Privacy Fundamentals",
  "completion_percent": 65,
  "last_lesson_id": "LESSON-08"
}
~~~

Những giá trị trên là **dữ liệu giả định**. Trong hệ thống thực tế, việc định danh người dùng cần được thực hiện an toàn ở tầng xác thực và truy cập; không nên dựa vào client tự gửi một mã học viên bất kỳ để đọc dữ liệu của người khác.

### Các điểm kiểm soát kỹ thuật

| Vị trí | Cách giảm dữ liệu | Kiểm tra cần làm |
|---|---|---|
| **API request** | Chỉ cho client gửi trường cần cho thao tác, kiểm soát thuộc tính có thể cập nhật. | Thử request mang trường ngoài schema, không ghi ngầm vào bản ghi. |
| **API response** | Sử dụng DTO/view theo mục đích và quyền của người gọi. | Kiểm tra trường nhạy cảm không xuất trong JSON, lỗi hoặc metadata. |
| **Database** | Phân tách dữ liệu theo mục đích, bảng và quyền truy cập khi phù hợp. | Không dùng truy vấn trả toàn bộ cột nếu chỉ cần vài trường; kiểm tra quyền ở tầng dữ liệu. |
| **Message / event** | Giới hạn payload event, không đính kèm toàn bộ hồ sơ người dùng. | Rà soát schema khi thêm thuộc tính hoặc subscriber mới. |
| **Logs / tracing** | Tránh log request body, token, email, dữ liệu nhạy cảm mặc định. | Kiểm tra cả log của reverse proxy, APM, lỗi ứng dụng và tracing. |
| **Cache / search index** | Chỉ lưu trường cần truy vấn, đặt thời hạn và hạn chế truy cập. | Bản sao có tự hết hạn, bị xóa khi có yêu cầu hợp lệ không? |
| **BI / data lake** | Cấp bộ dữ liệu phân tích đã giảm trường, phân nhóm và hạn chế định danh. | Kiểm tra joins, nhóm nhỏ, lịch refresh và quyền xuất file. |
| **Backup** | Kiểm soát phạm vi sao lưu và chu kỳ hết hạn phù hợp với nhu cầu phục hồi. | Xác định xử lý dữ liệu khi restore sau khi có lệnh xóa/hạn chế. |

**Sai lầm thường gặp:** gọi một endpoint “nhẹ” nhưng backend trả object đầy đủ rồi frontend chọn vài trường để hiển thị. Dữ liệu thừa vẫn đã được truyền tới client và có thể xuất hiện trong cache, công cụ debug hoặc log.

## 9. Logs, telemetry và công cụ phân tích hành vi

Dữ liệu kỹ thuật như IP, cookie ID, user agent, đường dẫn, dấu thời gian, session ID và chuỗi click có thể liên kết với một cá nhân. Vì vậy cần hỏi **sự kiện nào thật sự cần cho mục đích vận hành hoặc phân tích** trước khi cài SDK ghi toàn bộ hành vi.

**Ví dụ mục đích:** tìm nguyên nhân người dùng không thể hoàn tất bước nộp bài. Một thiết kế có thể thu mã lỗi, phiên bản ứng dụng, loại trình duyệt, thời điểm và mã tham chiếu tương quan trong phạm vi cần thiết. Thường không cần chụp toàn bộ màn hình có thông tin cá nhân, ghi mọi phím gõ hoặc toàn bộ nội dung bài làm.

~~~yaml
event_name: lesson_submission_failed
purpose_id: PERF-ERROR-01
allowed_fields:
  - error_code
  - application_version
  - browser_family
  - time_bucket
  - scoped_correlation_id
disallowed_by_default:
  - raw_request_body
  - password
  - access_token
  - precise_geolocation
  - full_answer_content
retention_rule: refer_to_approved_diagnostics_policy
~~~

Mẫu YAML mang tính **minh họa**; việc có một trường trong danh sách được phép không tự chứng minh căn cứ xử lý hay nghĩa vụ tương ứng. Cần xem liệu mã tương quan có thể truy về cá nhân, ai xem được ánh xạ và cần giữ bao lâu. Với sự cố phức tạp, có thể cần thu thêm dữ liệu chẩn đoán **có điều kiện và trong phạm vi kiểm soát**, thay vì mặc định ghi dữ liệu chi tiết của mọi người.

### Bật telemetry theo cấp độ nhu cầu

1. **Chỉ số tổng quan:** số lỗi, độ trễ theo phiên bản ứng dụng, tỷ lệ thành công.
2. **Sự kiện tối thiểu để chẩn đoán:** mã lỗi, luồng thao tác, mã tương quan trong khoảng thời gian giới hạn.
3. **Thu chi tiết theo trường hợp:** khi vấn đề không thể giải quyết bằng dữ liệu ít chi tiết hơn, phải có quyết định, phạm vi, kiểm soát và thời hạn riêng.

Cách tiếp cận này giảm nguy cơ log trở thành một bản sao không kiểm soát của cơ sở dữ liệu sản phẩm.

## 10. Analytics và AI: chỉ thu thứ mô hình thật sự cần

Phân tích dữ liệu và machine learning có xu hướng tạo nhu cầu “thu càng nhiều càng tốt”. Nhưng một mô hình có thêm đặc trưng chưa chắc tạo kết quả tốt hơn tương xứng với mức xâm phạm quyền riêng tư hoặc rủi ro dự đoán sai.

Đối với một bài toán cụ thể, nên:

- Xác định **đầu ra** và quyết định nào sẽ dựa trên đầu ra.
- Chọn **đặc trưng (features)** liên quan trực tiếp, kiểm tra tính cần thiết của từng nhóm trường.
- So sánh hiệu quả của phương án **ít trường, độ chi tiết thấp, khoảng thời gian ngắn** với phương án thu nhiều hơn.
- Đánh giá khả năng dùng **dữ liệu tổng hợp hoặc dữ liệu giả danh** khi mục đích và mức rủi ro cho phép.
- Không đưa thông tin riêng tư trong ticket, lời nhắn hoặc tệp đính kèm vào dữ liệu huấn luyện theo mặc định.
- Xác định đối tác mô hình có xử lý theo chỉ dẫn hay tự sử dụng dữ liệu cho mục đích riêng; xem luồng và điều kiện chia sẻ.
- Quản lý **đầu ra suy luận** như dữ liệu cá nhân khi nó gắn với người có thể nhận diện, kể cả khi đầu vào đã được rút gọn.
- Đánh giá tác động, sai lệch, hậu quả với cá nhân và nhu cầu PIA/DPIA theo tính chất xử lý, pháp luật áp dụng.

### Ví dụ: dự đoán nguy cơ bỏ học

Nhóm Data muốn dự đoán học viên nào có thể không hoàn tất khóa đang tham gia. Một yêu cầu ban đầu đề xuất nhập lịch sử học, ngày sinh, vị trí GPS, toàn bộ lịch sử duyệt web, giao dịch mua khóa và nội dung chat hỗ trợ.

Trước khi dùng mọi trường, hãy thử dữ liệu **trực tiếp phục vụ câu hỏi học tập**: thời gian từ lần học gần nhất, số bài đã hoàn tất, thời hạn khóa và tiến độ so với kế hoạch. Sau đó đánh giá liệu thêm trường nào có thực sự cần và có điều kiện xử lý phù hợp. Nếu đầu ra được gửi cho người quản lý doanh nghiệp hoặc dùng để ảnh hưởng đến học viên, phải xem tính minh bạch, quyền truy cập, tính chính xác và rủi ro phân loại bất lợi.

**Không mặc định “đã huấn luyện mô hình” là dữ liệu không còn liên quan đến cá nhân.** Dataset huấn luyện, embedding, dữ liệu suy luận, bản sao thử nghiệm và các bản xuất cho đối tác đều cần được xem xét theo mức có thể liên kết với con người.

## 11. Tối thiểu hóa khi chia sẻ với đối tác và nhiều tenant

Một đối tác xử lý thanh toán, gửi email, hỗ trợ khách hàng hoặc cung cấp hạ tầng chỉ nên nhận **dữ liệu cần cho hoạt động được xác định**, cùng các điều kiện bảo vệ và xử lý phù hợp. Việc ký hợp đồng không tự tạo quyền gửi toàn bộ tập dữ liệu cho đối tác.

| Hoạt động | Dữ liệu thường cần cân nhắc | Dữ liệu không mặc nhiên cần chia sẻ |
|---|---|---|
| **Gửi email xác nhận khóa** | Địa chỉ email đích, thông tin thông báo, mã tham chiếu cần thiết. | Ngày sinh, toàn bộ lịch sử học, điểm, nội dung ticket. |
| **Xử lý giao dịch** | Tham chiếu đơn hàng, giá trị thanh toán, dữ liệu giao dịch theo vai trò và dịch vụ. | Lịch sử click hay kết quả bài kiểm tra của học viên. |
| **Hỗ trợ lỗi tài khoản** | Mã ticket, tình trạng tài khoản, mã lỗi và dữ liệu chẩn đoán cần thiết. | Danh sách tài khoản của mọi khách hàng, toàn bộ hồ sơ nhạy cảm. |
| **Báo cáo đào tạo B2B** | Tiến độ khóa được doanh nghiệp phân công và những trường được phép cung cấp. | Khóa người học tự mua, hoạt động ngoài tenant hoặc chương trình. |
| **Phân tích tỷ lệ hoàn thành** | Số liệu nhóm đủ rộng hoặc tập dữ liệu đã giảm định danh theo nhu cầu. | Email và hồ sơ cá nhân của mọi người khi chỉ cần chỉ số tổng hợp. |

**Tách ngữ cảnh (context separation):** một học viên có thể vừa học khóa do doanh nghiệp cấp vừa mua khóa cá nhân. Nếu doanh nghiệp xem báo cáo tiến độ, phạm vi báo cáo phải được xác định theo chương trình và quyền đã được đánh giá. Việc hai hồ sơ dùng cùng email không tự động cho phép hợp nhất lịch sử học.

### Quyết định trước khi chia sẻ

Kiểm tra **ai nhận, để làm gì, cần chính xác trường nào, theo cơ chế nào, trong bao lâu và ai đáp ứng yêu cầu xóa hoặc hạn chế xử lý**. Ghi rõ vai trò các bên (bên quyết định mục đích, bên xử lý theo chỉ dẫn hay quan hệ khác) theo hoạt động thực tế. Nếu dữ liệu chuyển xuyên biên giới hoặc bên nhận sử dụng cho mục đích mới, phải đánh giá các điều kiện áp dụng riêng.

## 12. Tối thiểu hóa trong lưu giữ và xóa dữ liệu

Nguyên tắc minimization còn áp dụng **sau khi thu thập**. Dữ liệu từng cần thiết có thể không còn cần thiết khi khóa học hoàn tất, ticket đóng, quyền tiếp thị bị rút hoặc quan hệ hợp đồng kết thúc.

| Loại dữ liệu | Mục đích | Sự kiện cần xem khi rà soát lưu giữ | Lưu ý |
|---|---|---|---|
| Tiến độ học | Cho người học tiếp tục và theo dõi kết quả. | Hoàn tất khóa, ngừng tài khoản, hết hạn chương trình. | Kiểm tra nhu cầu giữ lịch sử và nghĩa vụ/chính sách áp dụng. |
| Log lỗi | Chẩn đoán và khắc phục sự cố. | Hết kỳ phân tích, lỗi đã giải quyết, kết thúc nhu cầu điều tra. | Giảm thời hạn, không sao chép sang kho dài hạn theo mặc định. |
| Ticket hỗ trợ | Giải quyết vấn đề của người yêu cầu. | Ticket đóng và hết giai đoạn hỗ trợ hợp lệ. | Xem nội dung người thứ ba, tệp đính kèm và bản sao. |
| Danh sách tiếp thị | Gửi tin theo điều kiện xử lý phù hợp. | Người dùng rút đồng ý/đổi lựa chọn hoặc mục đích kết thúc. | Ngừng xử lý mục đích này; một số dữ liệu tối thiểu có thể cần để ghi nhận lựa chọn theo căn cứ phù hợp. |
| Hồ sơ giao dịch | Xử lý đơn hàng, hoàn tiền và nghĩa vụ liên quan. | Hoàn tất giao dịch, kết thúc thời hạn nghĩa vụ áp dụng. | Không tự xóa mọi chứng từ khi tài khoản đóng nếu có yêu cầu lưu hợp lệ. |
| Dữ liệu dùng huấn luyện | Phát triển hoặc đánh giá mô hình theo mục đích đã được chốt. | Hoàn tất giai đoạn huấn luyện hoặc mục đích thay đổi. | Xem bản sao, tập dẫn xuất, đầu ra và điều kiện xóa tương ứng. |

Không nên gắn một thời hạn tùy ý như “30 ngày cho mọi dữ liệu”. Phải xác định **mốc bắt đầu, thời hạn hoặc tiêu chí kết thúc, ngoại lệ được phép và biện pháp thực thi** theo từng mục đích. Cần tính đến dữ liệu ở cache, file xuất, BI, bản sao lưu và nhà cung cấp.

### Vì sao xóa trên UI chưa đủ?

Khi người dùng xóa tài khoản, giao diện có thể không còn hiển thị email; nhưng kho phân tích, công cụ hỗ trợ và bản sao lưu có thể vẫn chứa thông tin liên quan. Hệ thống cần danh mục dữ liệu, luồng xử lý và quy trình đối soát để thực thi quyết định trong đúng phạm vi. Nếu một phần dữ liệu phải giữ hợp lệ, cần giới hạn sử dụng và thời hạn rõ ràng, đồng thời phản hồi trung thực theo quyền và nghĩa vụ áp dụng.

## 13. Tối thiểu hóa và quyền của chủ thể dữ liệu

Các quyền của cá nhân có thể bao gồm được thông tin, truy cập, chỉnh sửa, xóa, hạn chế/phản đối một số hoạt động, rút đồng ý hoặc di chuyển dữ liệu theo phạm vi pháp luật. Thiết kế thu thập tối thiểu giúp giảm dữ liệu cần tìm khi xử lý yêu cầu, nhưng **không thay thế quy trình thực hiện quyền**.

**Ví dụ:** một người rút đồng ý nhận bản tin. Hệ thống phải dừng hoạt động tiếp thị tương ứng và đồng bộ lựa chọn với nhà cung cấp khi cần, nhưng không mặc nhiên phải xóa dữ liệu dùng cho tài khoản đang hoạt động trên căn cứ khác. Ngược lại, xóa tài khoản chính chưa chắc đã xử lý dữ liệu trong log, ticket, kho phân tích hoặc tại đối tác.

Để đáp ứng yêu cầu, đội vận hành cần biết **mục đích, nguồn, loại dữ liệu, nơi lưu, người nhận và thời hạn**, đồng thời có cách xác minh danh tính tương xứng, đánh giá ngoại lệ và ghi nhận kết quả phù hợp. Việc tạo thêm các bản sao dữ liệu chỉ để đáp ứng yêu cầu cũng phải được xem xét về mức cần thiết và bảo vệ.

## 14. Trách nhiệm của các đội trong một quyết định minimization

| Vai trò / nhóm | Trách nhiệm thực hành | Câu hỏi cần đặt |
|---|---|---|
| **Product Owner** | Mô tả mục đích, nhu cầu tính năng, trường thiết yếu và tiêu chí thành công. | Không có trường X, tính năng thiếu kết quả nào? |
| **Engineering / Architecture** | Chọn mô hình dữ liệu, payload, điểm thu, mức chi tiết, quyền truy cập và quy trình xóa. | API, event, cache và log có phát sinh dữ liệu thừa không? |
| **Data / Analytics / AI** | Kiểm tra nhu cầu đặc trưng, phép tổng hợp, khoảng thời gian, khả năng liên kết và đầu ra suy luận. | Có thể đạt kết quả tương đương bằng ít trường hoặc ít định danh hơn không? |
| **Security** | Xác định dữ liệu cần cho an toàn và biện pháp bảo vệ, phân quyền, nhật ký có giới hạn. | Log nào cần để điều tra, giữ đến khi nào, ai được xem? |
| **Privacy / Legal** | Đánh giá mục đích, căn cứ, minh bạch, quyền, chia sẻ, điều kiện lưu và nhu cầu PIA/DPIA. | Trường dữ liệu thêm có phù hợp với điều kiện xử lý và tác động đến cá nhân không? |
| **Vendor / Procurement** | Giới hạn dữ liệu đối tác nhận, theo dõi mục đích và điều kiện xóa/chia sẻ tiếp. | Nhà cung cấp có cần dữ liệu này để thực hiện hợp đồng không? |
| **Support / Operations** | Thực hiện đúng phạm vi truy cập, tránh đưa dữ liệu thừa vào ticket và bản xuất. | Có thể giải quyết yêu cầu mà không xem toàn bộ hồ sơ không? |

Các trách nhiệm trên là khung phối hợp nội bộ, **không quyết định vai trò pháp lý của tổ chức** là bên kiểm soát hay bên xử lý dữ liệu. Vai trò pháp lý phải xác định theo hoạt động thực tế và quy định áp dụng.

### Tiêu chí phê duyệt một trường mới

Đội triển khai nên yêu cầu đề xuất trường mới nêu được: **mục đích**, **kết quả không thể đạt nếu thiếu**, **phương án ít xâm phạm đã xem xét**, **mức nhạy cảm**, **người được truy cập**, **bên nhận**, **thời hạn lưu**, **ảnh hưởng đến thông báo/quyền**, và **Owner**. Nếu chưa có câu trả lời, đánh dấu cần đánh giá trước khi triển khai, không tự diễn giải ô trống là được phép.

## 15. Tài liệu hóa: từ data minimization đến data contract

Một mẫu metadata rõ ràng giúp người duy trì hệ thống hiểu vì sao từng trường tồn tại. Mẫu sau minh họa một **data contract** cho sự kiện hoàn thành bài học:

~~~yaml
contract_id: EVT-LESSON-COMPLETED
purpose_id: PUR-LEARNING-PROGRESS
subject_group: registered_learners
purpose: record_course_progress
owner: learning_product
fields:
  learner_id:
    required: true
    justification: associate_progress_with_correct_learner
  course_id:
    required: true
    justification: identify_course
  lesson_id:
    required: true
    justification: identify_completed_lesson
  completed_at:
    required: true
    justification: record_completion_time_when_needed
excluded_fields:
  - phone_number
  - home_address
  - precise_gps_location
  - raw_keyboard_input
allowed_consumers:
  - learning_progress_service
retention_policy_ref: APPROVED_LEARNING_RETENTION
subject_rights_workflow: PRIVACY_REQUESTS
review_triggers:
  - new_data_field
  - new_consumer
  - purpose_change
  - new_retention_rule
~~~

Đây là **ví dụ minh họa**, không phải chính sách đã được phê duyệt. Không thể suy ra trường **completed_at** luôn cần trong mọi cách triển khai; nếu chỉ cần trạng thái hoàn thành, phải cân nhắc có thực sự cần dấu thời gian chính xác hay không. Mã học viên vẫn có thể là dữ liệu cá nhân nếu có thể truy về người cụ thể.

### Kiểm tra khi thay đổi schema hoặc tích hợp

Một quy trình review có thể yêu cầu:

1. Trường mới được gắn với purpose ID và lý do cần thiết.
2. Không tự thêm trường từ object đầy đủ vào event hoặc API bằng cách serialize toàn bộ.
3. Người nhận dữ liệu và quyền truy cập được xác định theo mục đích.
4. Hệ thống logging và tracing không ghi lại trường đã loại khỏi payload nghiệp vụ.
5. Chính sách lưu, các bản sao, luồng xóa và yêu cầu chủ thể dữ liệu được cập nhật.
6. Thay đổi có tác động đáng kể được đưa vào quy trình đánh giá rủi ro và PIA/DPIA khi cần.

## 16. Tình huống thực hành: cá nhân hóa gợi ý học tập

**Bối cảnh:** LearnHub muốn hiển thị ba khóa học phù hợp cho mỗi học viên trong ứng dụng. Nhóm phát triển đề xuất thu email, ngày sinh, vị trí GPS, lịch sử duyệt web ngoài ứng dụng, toàn bộ tin nhắn hỗ trợ, danh sách khóa đã hoàn thành, mức độ tương tác từng bài và thông tin nơi làm việc.

### Bước 1 — Xác định mục đích

Mô tả ban đầu “cá nhân hóa” chưa đủ rõ. Một mục đích có thể đi đánh giá là:

> Sử dụng những khóa đã hoàn thành và các chủ đề học viên quan tâm trong ứng dụng để xếp hạng một danh sách ngắn các khóa tiếp theo phù hợp, hiển thị cho chính học viên khi họ xem trang khám phá khóa học.

Mục đích này có phạm vi, đầu ra và nhóm người nhận rõ hơn. Vẫn cần xác định căn cứ xử lý, thông báo, lựa chọn và các điều kiện liên quan trước khi triển khai.

### Bước 2 — Đánh giá từng dữ liệu đề xuất

| Dữ liệu | Đánh giá ban đầu | Cách xử lý đề xuất |
|---|---|---|
| Mã học viên | Có thể cần để gắn danh sách đề xuất cho đúng tài khoản. | Giới hạn trong dịch vụ gợi ý, phân quyền theo ngữ cảnh. |
| Khóa và chủ đề đã hoàn thành | Liên quan trực tiếp đến năng lực và sở thích thể hiện trong ứng dụng. | Chỉ dùng trường cần thiết; kiểm tra tính phù hợp và thời hạn lưu. |
| Danh mục yêu thích do người học tự chọn | Có thể phù hợp với trải nghiệm gợi ý. | Thu nếu tính năng cho phép và có thông báo/điều kiện phù hợp. |
| Điểm số chi tiết | Chưa chứng minh được cần thiết chỉ để gợi ý khóa. | Thử nghiệm phương án không dùng điểm hoặc dùng mức tổng hợp nếu phù hợp. |
| Email | Có thể cần cho tài khoản, nhưng chưa chắc cần đưa vào thuật toán xếp hạng. | Tránh truyền email tới mô hình nếu không cần. |
| Ngày sinh | Không mặc định cần. | Loại khỏi bộ đặc trưng trừ khi có mục đích khác cụ thể và điều kiện phù hợp. |
| GPS chính xác | Không liên quan rõ ràng đến gợi ý dựa trên khóa đã học. | Không thu cho mục đích này. |
| Lịch sử duyệt web ngoài ứng dụng | Rủi ro theo dõi ngoài kỳ vọng và chưa cần. | Không nhập theo mặc định; đánh giá riêng nếu có đề xuất khác. |
| Nội dung ticket hỗ trợ | Có thể chứa thông tin riêng tư và của người thứ ba. | Không đưa vào tập huấn luyện/gợi ý mặc định. |
| Nơi làm việc | Không tự cần cho gợi ý trong ứng dụng. | Tách khỏi hồ sơ cá nhân; không dùng cho đề xuất trừ khi có mục đích và điều kiện riêng. |

### Bước 3 — Giảm cả đầu ra và đối tượng nhận

Hệ thống gợi ý chỉ cần trả về danh sách mã khóa cùng lý do hiển thị phù hợp, không phải trả toàn bộ hồ sơ học viên, nhật ký các hành vi và các đặc trưng đầu vào cho client. Nếu doanh nghiệp mua khóa muốn nhận báo cáo, đó là một luồng xử lý **khác**; không tự động chia sẻ hồ sơ đề xuất cá nhân cho quản trị viên doanh nghiệp.

~~~mermaid
flowchart LR
    A["Mục đích: gợi ý khóa tiếp theo"] --> B["Chọn dữ liệu liên quan và cần thiết"]
    B --> C["Mã học viên + chủ đề/khóa đã hoàn thành"]
    C --> D["Dịch vụ gợi ý được phân quyền"]
    D --> E["Ứng dụng: mã khóa đề xuất"]
    B --> F["Loại GPS, ticket, duyệt web ngoài ứng dụng khi không cần"]
    D --> G["Kiểm soát truy cập, lưu giữ, quyền và đánh giá rủi ro"]
~~~

### Bước 4 — Đo chất lượng mà không mặc định mở rộng dữ liệu

Nhóm Data có thể so sánh độ phù hợp của gợi ý bằng các chỉ số tổng hợp được thiết kế phù hợp, như tỷ lệ học viên chọn một khóa gợi ý. Nếu muốn dùng các trường mới, phải chỉ ra lợi ích thực tế và xem liệu chúng có cần thiết, tương xứng với rủi ro và phù hợp điều kiện xử lý hay không. **Một cải thiện nhỏ về chỉ số mô hình không tự chứng minh được phép thu dữ liệu riêng tư ở quy mô lớn.**

### Bước 5 — Thiết kế thời hạn, chia sẻ và khả năng xóa

Xác định dữ liệu nào lưu trong dịch vụ gợi ý, tập huấn luyện nào được tạo, nhà cung cấp AI có nhận dữ liệu không, ai có quyền truy cập, thời hạn lưu và cách xử lý khi học viên yêu cầu quyền hoặc khi mục đích kết thúc. Việc chỉ xóa hồ sơ ở ứng dụng chính có thể chưa xử lý các bản sao trong phân tích hoặc đối tác.

## 17. Những hiểu lầm thường gặp

1. **“Thu càng ít càng tốt, kể cả không đủ để phục vụ mục đích.”** Không chính xác: dữ liệu cần phù hợp và đủ cho mục đích, rồi giới hạn ở mức cần thiết.
2. **“Đã có sự đồng ý thì thu mọi trường đều được.”** Không chính xác: phải xem phạm vi mục đích, sự cần thiết, điều kiện của sự đồng ý và nghĩa vụ tương ứng.
3. **“Có mã hóa là đủ.”** Mã hóa bảo vệ dữ liệu được giữ; không trả lời vì sao dữ liệu phải được thu.
4. **“Không có tên là không có dữ liệu cá nhân.”** Mã tài khoản, IP, cookie và chuỗi sự kiện có thể nhận diện gián tiếp người dùng.
5. **“Giảm số cột là hoàn tất minimization.”** Cần xem số bản ghi, thời gian, độ hạt, bản sao, người nhận và dữ liệu dẫn xuất.
6. **“Dữ liệu đã công khai thì không cần minimization.”** Thông tin công khai vẫn có thể là dữ liệu cá nhân và chịu giới hạn xử lý.
7. **“Mọi log kỹ thuật đều bắt buộc phải giữ vô thời hạn.”** Phải xác định mục đích an toàn/vận hành và thời hạn phù hợp; bảo vệ log như dữ liệu có thể liên quan đến cá nhân.
8. **“Đã lưu rồi thì dùng tiếp cho AI không tạo vấn đề.”** Mục đích mới cần được đánh giá riêng, kể cả khi dữ liệu không thu thêm.
9. **“Báo cáo tổng hợp luôn đã ẩn danh.”** Nhóm quá nhỏ hoặc các bộ lọc giao nhau có thể cho phép suy ra kết quả của một người.
10. **“Chỉ cần xóa tài khoản là mọi bản sao biến mất.”** Còn phải xét BI, cache, bản xuất, backup, nhà cung cấp và nghĩa vụ lưu giữ hợp lệ.
11. **“Tối thiểu hóa chỉ là việc của Privacy.”** Product, Engineering, Data, Security, Support và đối tác đều tạo hoặc kiểm soát dữ liệu trong hệ thống.
12. **“Một trường dữ liệu đã từng cần thì sẽ luôn cần.”** Nhu cầu phải được xem lại khi mục đích, tính năng, thời hạn hoặc điều kiện xử lý thay đổi.

## 18. Bài tập nhanh có lời giải

**Câu 1.** Một trang học chỉ hiển thị tên khóa và tiến độ, nhưng API trả toàn bộ hồ sơ người học gồm số điện thoại, ngày sinh, địa chỉ, kết quả thi và ghi chú hỗ trợ. Hệ thống đã tối thiểu hóa chưa?

**Gợi ý trả lời:** Chưa. API vẫn truyền dữ liệu thừa đến client dù UI không hiển thị. Nên thiết kế DTO/endpoint trả đúng trường cần cho màn hình và kiểm soát truy cập ở backend.

**Câu 2.** Đội phân tích cần biết có bao nhiêu người hoàn tất khóa trong tháng. Họ có nhất thiết cần email của từng học viên không?

**Gợi ý trả lời:** Thường không. Có thể tính kết quả tổng hợp từ dữ liệu trong môi trường được kiểm soát và chỉ công bố thống kê phù hợp. Cần xem nhóm nhỏ và khả năng suy ngược danh tính.

**Câu 3.** Bộ phận chống gian lận muốn lưu log đăng nhập. Có phải yêu cầu tối thiểu hóa buộc xóa mọi log ngay sau đăng nhập?

**Gợi ý trả lời:** Không. Nếu log thực sự cần cho an toàn và có điều kiện xử lý phù hợp, có thể lưu trường và thời hạn cần thiết. Phải định nghĩa mục đích, loại log, truy cập, mốc xóa và ngoại lệ, tránh thu/giữ quá mức.

**Câu 4.** Người dùng rút đồng ý nhận email tiếp thị. Có nên tự xóa ngay dữ liệu giao dịch thanh toán của họ?

**Gợi ý trả lời:** Không thể kết luận như vậy. Cần dừng hoạt động tiếp thị thuộc phạm vi rút đồng ý và xem riêng căn cứ, nghĩa vụ lưu và quyền đối với dữ liệu giao dịch.

**Câu 5.** Nhóm AI nói thêm dữ liệu GPS sẽ tăng độ chính xác của đề xuất khóa học 0,2%. Điều đó đã đủ để chấp thuận thu GPS chưa?

**Gợi ý trả lời:** Chưa. Phải xem mức tăng có thực sự cần cho mục đích, có phương án ít xâm phạm hơn, tác động đến cá nhân, căn cứ xử lý, minh bạch, lựa chọn, thời hạn và rủi ro. Một chỉ số hiệu năng không tự quyết định tính phù hợp.

## 19. Checklist triển khai data minimization

Trước khi triển khai biểu mẫu, sự kiện theo dõi, pipeline phân tích, tích hợp đối tác hoặc tính năng AI, hãy rà soát:

- [ ] **Mục đích** đã cụ thể, được ghi nhận và có người chịu trách nhiệm?
- [ ] Mỗi trường dữ liệu có **lý do cần thiết** gắn với kết quả của mục đích?
- [ ] Đã xét phương án **không thu, thu theo thời điểm, giảm độ chi tiết hoặc dùng dữ liệu tổng hợp/giả danh** khi phù hợp?
- [ ] Số bản ghi, phạm vi chủ thể, **tần suất**, khoảng thời gian và mức định danh đã được giới hạn?
- [ ] Biểu mẫu có phân biệt rõ **trường bắt buộc, tùy chọn và chỉ thu khi cần**?
- [ ] API, log, event, cache, BI và hệ thống AI có tránh sao chép trường dư thừa?
- [ ] Bên nhận, đối tác và quản trị viên chỉ có quyền xem **đúng trường, đúng mục đích và đúng ngữ cảnh/tenant**?
- [ ] Đã xác định căn cứ xử lý, thông báo minh bạch và quyền/lựa chọn của chủ thể theo quy định áp dụng?
- [ ] Có quy tắc **thời hạn lưu, xóa, bản sao và ngoại lệ hợp lệ** cho từng loại dữ liệu?
- [ ] Hồ sơ mục đích, data inventory, lineage và data contract có được cập nhật khi thêm trường, mục đích hoặc bên nhận?
- [ ] Với dữ liệu nhạy cảm, theo dõi quy mô lớn, suy luận về người hoặc chia sẻ rộng, đã xem nhu cầu **PIA/DPIA** và biện pháp giảm thiểu rủi ro?
- [ ] Đã kiểm tra **hành vi thực tế** bằng response API, payload event, log và quyền truy cập, thay vì chỉ dựa vào tài liệu thiết kế?

**Ghi nhớ:** Data minimization là đưa ra được câu trả lời rõ ràng cho câu hỏi **“chúng ta thực sự cần xử lý bao nhiêu dữ liệu cá nhân để đạt mục đích đã xác định?”**. Câu trả lời cần bao phủ dữ liệu nào, của ai, chi tiết đến đâu, thu khi nào, dùng và chia sẻ cho ai, giữ trong bao lâu. Áp dụng nguyên tắc từ lúc thiết kế giúp giảm rủi ro, đơn giản hóa quản trị và hỗ trợ thực hiện quyền của cá nhân trong toàn bộ vòng đời dữ liệu.
