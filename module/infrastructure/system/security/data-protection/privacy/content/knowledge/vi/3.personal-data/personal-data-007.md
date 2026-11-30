# Dữ liệu do người dùng cung cấp và dữ liệu quan sát

> **Chương:** Dữ liệu cá nhân  
> **Phạm vi học tập:** SECURITY_DATA_PROTECTION_PRIVACY — phân biệt các nguồn hình thành dữ liệu cá nhân và cách quản trị chúng xuyên suốt vòng đời: xác định mục đích, giảm thu thập, thông báo minh bạch, kiểm soát chia sẻ, lưu giữ, xóa, thực hiện quyền của chủ thể dữ liệu và đánh giá tác động quyền riêng tư.

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **dữ liệu do người dùng chủ động cung cấp** với **dữ liệu được hệ thống quan sát** và **dữ liệu suy luận/tạo ra**; nhận biết các trường hợp ranh giới không rõ ràng.
2. Giải thích vì sao cả dữ liệu được nhập trực tiếp lẫn dữ liệu ghi nhận tự động đều có thể là dữ liệu cá nhân, kể cả khi không có họ tên.
3. Xác định mục đích, độ cần thiết, mức chi tiết và rủi ro quyền riêng tư đối với từng loại dữ liệu.
4. Thiết kế thông báo, lựa chọn, phân quyền, chính sách chia sẻ và lưu giữ phù hợp với nguồn dữ liệu và bối cảnh sử dụng.
5. Lập một bản kiểm kê luồng dữ liệu để áp dụng **Privacy by Design** ngay từ giai đoạn thiết kế.

## 1. Tình huống mở đầu: Người dùng không nhập thông tin, nhưng hệ thống vẫn biết thêm

Một người học đăng ký vào nền tảng đào tạo trực tuyến. Trên biểu mẫu, họ điền email, tên hiển thị và chọn ngôn ngữ tiếng Việt. Sau khi nhấn **Tạo tài khoản**, họ xem ba bài học và làm một bài kiểm tra.

Người học dễ nhận biết ba thông tin mình vừa nhập. Tuy nhiên, phía hệ thống còn có thể ghi nhận:

- Thời gian tạo tài khoản và đăng nhập.
- Địa chỉ IP xuất hiện ở kết nối mạng, loại trình duyệt hoặc hệ điều hành.
- Bài nào được mở, khi nào mở, những nút nào được nhấn, thời gian giữa hai sự kiện.
- Kết quả bài kiểm tra và thời điểm nộp.
- Mã phiên, cookie hoặc mã thiết bị gắn các tương tác với cùng một người.

Từ những bản ghi đó, hệ thống có thể **suy luận** thêm: người học có xu hướng học vào buổi tối, có thể đang gặp khó ở một chủ đề, hoặc có khả năng ngừng học.

Như vậy, có ba lớp thông tin liên quan nhưng khác nhau:

| Nhóm | Hình thành như thế nào? | Ví dụ | Câu hỏi quyền riêng tư |
| --- | --- | --- | --- |
| **Do người dùng cung cấp (provided data)** | Người dùng chủ động nhập, chọn, tải lên hoặc gửi thông tin | Email, tên hiển thị, ảnh hồ sơ, ngôn ngữ chọn, câu trả lời khảo sát | Người dùng hiểu vì sao cần từng trường, gửi cho ai và có thể sửa được không? |
| **Được quan sát (observed data)** | Hệ thống ghi nhận sự kiện, trạng thái hoặc tín hiệu trong quá trình tương tác/sử dụng | Lượt mở bài, IP kết nối, thời gian truy cập, thao tác nhấn nút, dữ liệu cảm biến | Người dùng có được thông báo về việc ghi nhận, mức độ chi tiết và thời hạn lưu không? |
| **Được suy luận hoặc tạo ra (inferred/derived data)** | Hệ thống xử lý dữ liệu gốc để hình thành đánh giá, dự đoán hoặc thuộc tính mới | Nhóm người học có thể cần hỗ trợ, dự đoán sở thích, chỉ số tương tác | Kết quả có chính xác, giải thích được, gây bất lợi hoặc dẫn đến quyết định nào không? |

**Thông điệp chính:** cá nhân không nhất thiết phải chủ động nhập một thông tin thì hệ thống mới có dữ liệu về họ. Cách thông tin được hình thành ảnh hưởng đến kỳ vọng và cách cần bảo vệ quyền riêng tư.

## 2. Dữ liệu cá nhân là gì khi nhìn theo nguồn gốc?

Về nguyên tắc, dữ liệu cá nhân là thông tin liên quan đến một cá nhân đã được nhận diện hoặc có thể nhận diện, trực tiếp hay gián tiếp. Khả năng nhận diện phụ thuộc vào bối cảnh xử lý, dữ liệu bổ sung có thể dùng để liên kết và tiêu chuẩn pháp luật áp dụng.

Hai trường hợp giúp tránh hiểu nhầm:

1. **Email do người dùng nhập** có thể xác định hoặc liên hệ đến người cụ thể. Đây là ví dụ điển hình của dữ liệu cá nhân được cung cấp chủ động.
2. **Mã phiên hoặc chuỗi sự kiện** không chứa tên thật nhưng có thể liên kết với một tài khoản hoặc thiết bị cụ thể; khi có thể nhận diện theo bối cảnh, nó cũng có thể là dữ liệu cá nhân.

Nguồn gốc **không tự quyết định** một thông tin có nhạy cảm hay không. Thông tin về tình trạng sức khỏe có thể do người dùng chủ động khai báo, được đo bằng cảm biến hoặc được mô hình suy ra. Mỗi cách hình thành đều cần đánh giá theo nội dung, khả năng liên kết, bối cảnh và quy định hiện hành.

### 2.1. Bốn chiều phân loại cần tách bạch

Khi kiểm kê dữ liệu, nên phân loại theo nhiều chiều đồng thời:

| Chiều phân loại | Các ví dụ | Tại sao phải phân biệt? |
| --- | --- | --- |
| **Nguồn hình thành** | Cung cấp, quan sát, suy luận, nhận từ đối tác | Để hiểu dữ liệu xuất hiện từ đâu và có nằm trong kỳ vọng người dùng hay không. |
| **Khả năng nhận diện** | Định danh trực tiếp, định danh gián tiếp, tổng hợp, ẩn danh thực sự | Để xác định phạm vi áp dụng biện pháp bảo vệ và rủi ro tái nhận diện. |
| **Nội dung và mức độ nhạy cảm** | Thông tin liên hệ, hành vi học, tài chính, sức khỏe, dữ liệu sinh trắc học | Để chọn biện pháp tương xứng với hậu quả có thể xảy ra. |
| **Mục đích và bối cảnh** | Xác thực, cung cấp bài học, hỗ trợ, đo hiệu quả, quảng cáo | Để kiểm soát việc sử dụng lại dữ liệu cho mục đích khác. |

**Lưu ý:** thông tin nhận từ đối tác là cách phân loại theo *nguồn tiếp nhận*. Đối với cá nhân, bản thân thông tin đó vẫn có thể vốn là dữ liệu họ cung cấp, dữ liệu được quan sát hoặc dữ liệu suy luận tại bên đối tác.

### 2.2. Cung cấp, quan sát và suy luận không phải ba kho dữ liệu tách biệt

Một trường có thể thay đổi vai trò khi đi qua các hệ thống:

- Người học **chọn** ngôn ngữ tiếng Việt trong hồ sơ: nguồn là **cung cấp**.
- Trình duyệt **gửi** ngôn ngữ ưu tiên trong header; hệ thống lưu lại: nguồn trong bối cảnh đó là **quan sát từ phiên truy cập**.
- Hệ thống **đoán** ngôn ngữ ưu tiên từ lịch sử đọc: đó là **suy luận**.

Đích đến có thể cùng là trường “ngôn ngữ”, nhưng cách hình thành, độ tin cậy, tính minh bạch và khả năng sửa sai không giống nhau. Vì thế, nên lưu **nguồn và mục đích** cùng thông tin cần thiết để quản trị, thay vì chỉ ghi giá trị cuối cùng.

## 3. Dữ liệu do người dùng cung cấp: chủ động nhưng vẫn cần giới hạn

**Dữ liệu do người dùng cung cấp** là thông tin cá nhân được họ chủ động gửi hoặc lựa chọn thông qua giao diện, tài liệu, cuộc trao đổi hoặc một quy trình khác. Các ví dụ phổ biến:

- Nhập tên, email, số điện thoại, địa chỉ giao hàng hoặc hồ sơ liên hệ.
- Chọn ngôn ngữ, múi giờ, mục tiêu học tập hoặc kênh nhận thông báo.
- Gửi yêu cầu hỗ trợ qua biểu mẫu, email, cuộc gọi hoặc công cụ chat.
- Tải ảnh đại diện, bài tập, hồ sơ, tài liệu chứng minh điều kiện tham gia.
- Chọn đối tượng được xem hồ sơ hoặc danh sách người nhận một nội dung.

Người dùng thường biết họ đã gửi thông tin nào, nhưng **không nhất thiết biết** thông tin ấy được dùng tiếp ra sao, được sao chép sang hệ thống nào và giữ bao lâu.

### 3.1. Chủ động cung cấp không đồng nghĩa đồng ý mọi mục đích

Việc một người nhập email để nhận xác nhận đăng ký **không tự động cho phép** dùng email để lập hồ sơ quảng cáo hoặc bán cho đối tác. Cần phân biệt:

- **Hành động gửi dữ liệu:** người dùng thực hiện thao tác nhập hoặc gửi.
- **Mục đích xử lý:** tổ chức định sử dụng dữ liệu để làm gì.
- **Cơ sở xử lý hợp lệ:** điều kiện pháp lý cho phép hoạt động xử lý trong bối cảnh cụ thể; sự đồng ý có thể là một cơ sở khi đáp ứng yêu cầu, nhưng không phải cơ sở duy nhất.
- **Lựa chọn và quyền:** cá nhân có thể có quyền được biết, truy cập, sửa, yêu cầu xóa, phản đối hoặc rút lại sự đồng ý theo điều kiện và ngoại lệ áp dụng.

Đồng ý gửi dữ liệu cho chức năng A không mặc nhiên là đồng ý chuyển sang chức năng B. Thông báo, cơ sở xử lý, tính cần thiết và quyền phải được đánh giá theo từng mục đích.

### 3.2. Một trường nhập liệu có thể chứa dữ liệu của người khác

Người dùng tải lên một bài tập gồm ảnh chụp màn hình nhóm chat, hoặc nhập “người liên hệ khẩn cấp” vào biểu mẫu. Những dữ liệu này có thể liên quan đến người **không trực tiếp sử dụng hệ thống**. Việc tải lên không có nghĩa người gửi có toàn quyền đối với thông tin của người khác.

Khi thiết kế chức năng upload hoặc trường văn bản tự do, nên xem xét:

1. Hướng dẫn rõ nội dung nào cần gửi và khuyến cáo tránh gửi dữ liệu không liên quan.
2. Chỉ định nhóm người, dịch vụ hoặc nhà cung cấp được phép xử lý nội dung.
3. Đặt giới hạn về thời gian lưu và cách xóa bản gốc, bản xem trước, chỉ mục tìm kiếm và bản sao.
4. Bảo vệ thông tin nằm trong metadata của tệp, ví dụ dữ liệu vị trí trong một số ảnh.
5. Có cơ chế xử lý khi một người bị ảnh hưởng yêu cầu điều chỉnh hoặc xóa thông tin theo quyền áp dụng.

### 3.3. Độ tin cậy của dữ liệu được khai báo

Không phải mọi trường do người dùng cung cấp đều đã được xác minh. Tên hiển thị có thể là biệt danh, mục tiêu học tập có thể thay đổi và người nhập có thể gõ nhầm email.

Thiết kế tốt thường cho phép người dùng xem và cập nhật thông tin, tách **giá trị họ khai báo** khỏi **trạng thái đã xác minh** nếu điều này thực sự cần cho mục đích, và tránh đưa thông tin tự khai vào quyết định quan trọng mà thiếu đánh giá thích hợp.

## 4. Dữ liệu quan sát: được tạo ra trong quá trình sử dụng

**Dữ liệu quan sát** là thông tin mà hệ thống ghi nhận từ những tương tác, kết nối, thiết bị, cảm biến hoặc hoạt động được thực hiện trong khi dịch vụ vận hành. Người dùng không nhất thiết điền một trường biểu mẫu để tạo ra dữ liệu này.

| Nguồn quan sát | Ví dụ | Mục đích có thể hợp lý | Rủi ro cần xem xét |
| --- | --- | --- | --- |
| **Máy chủ và mạng** | IP, thời điểm yêu cầu, trạng thái đăng nhập, mã phiên | Vận hành kết nối, phát hiện lỗi hoặc truy cập bất thường | Theo dõi dài hạn, ghép lịch sử với tài khoản hoặc tiết lộ vị trí gần đúng. |
| **Giao diện ứng dụng** | Mở bài học, nhấn nút, cuộn trang, thời lượng giữa sự kiện | Ghi nhận tiến độ hoặc đánh giá chức năng | Ghi quá chi tiết và hiểu sai hành vi thành năng lực hoặc mức tập trung. |
| **Thiết bị và trình duyệt** | Loại thiết bị, hệ điều hành, ngôn ngữ, thông số kỹ thuật | Tương thích giao diện và khắc phục sự cố | Kết hợp dấu hiệu để nhận diện hoặc theo dõi thiết bị. |
| **Cookie và bộ nhận dạng** | Session ID, cookie phân tích, mã SDK | Duy trì phiên hoặc đo tương tác được phép | Liên kết hành vi qua thời gian, dịch vụ hay thiết bị ngoài kỳ vọng. |
| **Cảm biến/vị trí** | GPS, gia tốc, camera, microphone, tín hiệu môi trường | Chức năng phụ thuộc cảm biến khi thật sự cần thiết | Phơi lộ nơi ở, hoạt động, âm thanh hoặc người xung quanh. |
| **Giao dịch và tương tác** | Thời điểm thanh toán, lần đổi gói, tiến độ xem nội dung | Cung cấp dịch vụ và xử lý yêu cầu | Lộ thói quen, khả năng tài chính hoặc sở thích. |
| **Công cụ giám sát hệ thống** | Trace, log lỗi, crash report, telemetry của SDK | Đảm bảo tính ổn định và an ninh | Vô tình sao chép đường dẫn, định danh, nội dung biểu mẫu hoặc token. |

### 4.1. Quan sát chủ động và quan sát tự động

Một số dữ liệu quan sát gắn với hành động chủ ý của người dùng, như nhấn **Hoàn thành bài học**. Một số phát sinh tự động, như bản ghi lỗi máy chủ. Một số đến từ SDK hoặc thư viện tích hợp mà nhóm phát triển chưa nhận ra toàn bộ trường dữ liệu được gửi đi.

**Không nên suy ra rằng** dữ liệu tự động thu thập là “không quan trọng” hoặc mặc nhiên được phép sử dụng. Phương thức thu thập chỉ mô tả dữ liệu đến từ đâu; mục đích, cơ sở xử lý, sự minh bạch và giới hạn vẫn cần được đánh giá.

### 4.2. Metadata cũng có thể là dữ liệu cá nhân

Metadata là thông tin mô tả một sự kiện hoặc tệp: thời gian, địa chỉ gửi, định dạng, kích thước, IP, tọa độ, thiết bị, mã phiên, quan hệ giữa các bản ghi. Khi kết hợp với nhau, metadata có thể bộc lộ:

- Khi nào một người thường học hoặc làm việc.
- Họ thường xuất hiện ở khu vực nào.
- Những người, nhóm hoặc chủ đề họ thường liên hệ.
- Thói quen sử dụng dịch vụ theo thời gian.

Vì vậy, không thể kết luận “chỉ lưu metadata nên không có rủi ro quyền riêng tư”. Cần đánh giá cả mức độ chi tiết, khả năng liên kết và thời gian lưu.

### 4.3. Mức độ quan sát làm thay đổi tác động

So sánh ba cách đo mức sử dụng bài học:

| Thiết kế | Thông tin hệ thống biết | Nhận xét |
| --- | --- | --- |
| **Số lượt xem tổng hợp theo ngày** | Bài học A được mở 120 lần trong một ngày | Hữu ích để đo mức quan tâm tổng thể, có thể giảm nhu cầu theo dõi từng người; nhóm nhỏ vẫn cần được đánh giá. |
| **Sự kiện hoàn thành gắn với tài khoản** | Người học X đã hoàn thành bài A | Có thể cần để ghi tiến độ và hỗ trợ người học; phải giới hạn mục đích và quyền xem. |
| **Mọi thao tác theo từng giây gắn với tài khoản** | Khi nào người học mở, cuộn, dừng, quay lại, chuyển cửa sổ | Cho phép tái dựng hành vi rất chi tiết; rủi ro quan sát và suy luận cao hơn. |

“Có thể thu thập” và “cần thu thập” là hai câu hỏi khác nhau. Độ chi tiết cao phải được giải thích bằng nhu cầu cụ thể và có biện pháp tương xứng.

## 5. Dữ liệu suy luận: sản phẩm mới từ dữ liệu đã có

Dữ liệu suy luận thường hình thành khi một hệ thống tổng hợp, phân loại hoặc dự đoán dựa trên dữ liệu được cung cấp và dữ liệu quan sát.

~~~~mermaid
flowchart LR
    A[Người dùng nhập mục tiêu học] --> C[Dữ liệu phục vụ tính năng]
    B[Hệ thống ghi tiến độ và tương tác] --> C
    C --> D[Quy tắc / mô hình phân tích]
    D --> E[Nhận định: có thể cần hỗ trợ]
    E --> F[Đề xuất / quyết định]
~~~~

Ví dụ, người học khai báo muốn hoàn thành khóa học trong một tháng; hệ thống quan sát việc học không đều và mô hình dự đoán “khả năng trễ tiến độ”. Dự đoán có thể hữu ích để **gợi ý** lịch học, nhưng cũng có thể sai vì người học đang học ngoại tuyến hoặc dùng chung thiết bị.

Cần phân biệt ba tầng:

- **Sự kiện:** hệ thống ghi nhận một lượt hoàn thành bài.
- **Kết quả tổng hợp:** hệ thống tính 4/10 bài đã hoàn thành.
- **Đánh giá:** mô hình dự đoán người học sẽ không hoàn thành khóa đúng hạn.

Kết quả tổng hợp và dự đoán có thể trở thành dữ liệu cá nhân khi gắn với người cụ thể; không nên coi chúng là “vô chủ” vì do thuật toán tạo ra. Đặc biệt, khi đánh giá ảnh hưởng đến học bổng, cơ hội hoặc cách nhân viên hỗ trợ đối xử với người học, cần kiểm soát độ chính xác, quyền truy cập, mục đích và cơ chế xem xét kết luận.

**Điểm cần nhớ:** nguồn gốc và phép biến đổi cần được ghi nhận. Nếu người học sửa dữ liệu đầu vào, hệ thống phải xem xét dữ liệu suy luận phụ thuộc vào thông tin cũ có cần cập nhật hay thu hồi không.

## 6. Dùng một tình huống để phân biệt cả ba loại dữ liệu

Nền tảng học tập có chức năng nhắc lịch và theo dõi tiến độ.

| Trường hoặc sự kiện | Loại theo nguồn hình thành | Có thể cần cho mục đích nào? | Câu hỏi thiết kế |
| --- | --- | --- | --- |
| Email do người học đăng ký | Cung cấp | Tạo tài khoản hoặc nhận thông báo phù hợp | Có phương thức khác không; ai có thể đọc? |
| Khung giờ muốn học do người học chọn | Cung cấp | Tạo lịch nhắc | Có cần hỏi địa chỉ nhà hay GPS không? |
| Lượt nhấn **Hoàn thành** | Quan sát tương tác | Ghi tiến độ | Có cần ghi từng thao tác trước đó không? |
| Thời điểm gửi và kết quả gửi thông báo | Quan sát vận hành | Vận hành và xử lý lỗi gửi | Lưu bao lâu, có cần gắn ID cá nhân dài hạn không? |
| IP trong nhật ký truy cập | Quan sát kết nối | Bảo mật và vận hành nếu cần | Hạn chế trong log nào, quyền xem và thời hạn ra sao? |
| “Người học thường học lúc 20:00” | Suy luận từ lịch sử | Gợi ý khung giờ tùy chọn | Tại sao cần suy luận nếu người học có thể tự chọn? |
| “Nguy cơ bỏ học cao” | Suy luận / phân loại | Có thể hỗ trợ cố vấn nếu thiết kế phù hợp | Nhãn có tác động bất lợi, sai lệch hay cần cơ chế phản hồi không? |

Một tính năng thường dùng nhiều nguồn cùng lúc. Vì vậy cần đánh giá **toàn bộ hành trình dữ liệu**, bao gồm trường gốc, dữ liệu phát sinh và người hoặc hệ thống nhận kết quả.

## 7. Thu thập tối thiểu theo mục đích

Nguyên tắc **Data Minimization** yêu cầu giới hạn dữ liệu được xử lý ở mức cần thiết, phù hợp và tương xứng với mục đích đã xác định. Nó áp dụng cho dữ liệu do người dùng cung cấp lẫn dữ liệu quan sát và suy luận.

### 7.1. Trước khi tạo một trường biểu mẫu

Hãy hỏi:

1. Chức năng nào cần trường này? Nếu không có trường, chức năng có thất bại không?
2. Có thể lấy **ít thông tin hơn** không? Chẳng hạn, chỉ xác nhận đủ điều kiện độ tuổi thay vì lưu ngày sinh đầy đủ, nếu thích hợp.
3. Có thể để trường ở dạng **tùy chọn** hoặc cho người dùng chọn cách cung cấp không?
4. Có cách khác giúp người dùng kiểm soát tốt hơn, ví dụ tự đặt múi giờ thay vì bật GPS?
5. Cần xác minh giá trị tới mức nào? Việc xác minh có đòi hỏi thêm dữ liệu không cần thiết không?

### 7.2. Trước khi gắn thêm một sự kiện telemetry

Hãy hỏi:

1. Chỉ số nào sẽ được tính từ sự kiện? Ai thực sự dùng kết quả để ra quyết định?
2. Có cần ID người dùng hay chỉ cần số liệu tổng hợp theo nhóm?
3. Cần timestamp chính xác đến giây, phút hay chỉ ngày?
4. Có cần lưu lịch sử sự kiện thô sau khi đã tạo báo cáo tổng hợp không?
5. Sự kiện có kèm IP, URL, search term, trường biểu mẫu, định danh SDK hoặc nội dung tự động ngoài dự kiến không?
6. Dữ liệu có thể bị dùng để theo dõi hay đánh giá cá nhân ngoài mục đích đo lường ban đầu không?

### 7.3. Trước khi tạo một thuộc tính suy luận

Hãy hỏi:

- Kết luận có đủ cơ sở và giá trị thực tế cho cá nhân không?
- Có thể cung cấp lựa chọn trực tiếp thay vì suy đoán không?
- Nếu mô hình sai, hậu quả là gì và cá nhân có cách điều chỉnh hoặc yêu cầu xem xét không?
- Kết luận có làm bộc lộ thông tin nhạy cảm hoặc gây phân biệt đối xử không?
- Có cần lưu nhãn ở cấp cá nhân, hay chỉ cần tính tức thời để phục vụ tính năng?

## 8. Ví dụ thiết kế payload: từ ghi nhận quá mức đến vừa đủ

Giả sử mục đích duy nhất của đội nội dung là biết bài học nào được hoàn thành nhiều để cải thiện tài liệu. Một bản ghi sự kiện quá chi tiết có thể như sau.

**Ví dụ chưa tối thiểu hóa:**

~~~~json
{
  "event": "lesson_completed",
  "user_email": "learner@example.test",
  "full_name": "Nguoi hoc mau",
  "device_id": "device-demo-456",
  "ip_address": "192.0.2.10",
  "precise_timestamp": "2026-11-30T08:32:18+07:00",
  "lesson_id": "personal-data-007",
  "search_query": "private-topic",
  "form_contents": "unrelated personal details"
}
~~~~

Mục đích đo số lần hoàn thành nội dung không giải thích được vì sao cần họ tên, email, địa chỉ IP, tìm kiếm hoặc nội dung biểu mẫu trong **báo cáo nội dung**.

**Ví dụ payload đã giảm dữ liệu dành cho tổng hợp nội dung:**

~~~~json
{
  "event": "lesson_completed",
  "lesson_id": "personal-data-007",
  "day": "2026-11-30",
  "count": 1
}
~~~~

Đây chỉ là minh họa ở **mức payload**, chưa bảo đảm sự kiện được ẩn danh. Một request mạng vẫn có thể mang IP, cookie hay mã phiên; cơ chế thu thập và kho nhận vẫn có thể gắn sự kiện với tài khoản. Nếu hệ thống giữ dữ liệu thô trước khi tổng hợp, giai đoạn đó vẫn cần được đánh giá.

**Phân tách nhu cầu:** để lưu tiến độ cho người học, hệ thống có thể cần một bản ghi tài khoản và bài đã hoàn thành. Để phân tích hiệu quả bài học, nhóm nội dung có thể chỉ cần số liệu tổng hợp. Hai mục đích khác nhau nên có dữ liệu, quyền truy cập và thời hạn lưu tương ứng.

### 8.1. Cấu trúc thông tin kiểm kê dữ liệu

Trước khi thêm một trường hoặc sự kiện, có thể tạo bản kiểm kê đơn giản:

| Thuộc tính cần ghi nhận | Ví dụ |
| --- | --- |
| Tên và nguồn dữ liệu | lesson_completed — quan sát từ thao tác người học |
| Chủ thể dữ liệu | Người học đã đăng nhập |
| Mục đích | Ghi tiến độ cá nhân; báo cáo tổng hợp dùng bộ dữ liệu khác |
| Khả năng nhận diện | Bản ghi tiến độ liên kết tài khoản |
| Độ cần thiết | ID tài khoản, ID bài học, trạng thái hoàn thành |
| Bên truy cập | Chính người học; dịch vụ quản lý tiến độ; nhân sự được phân quyền nếu thực sự cần |
| Cơ sở xử lý và thông báo | Được đánh giá theo quy định và hoạt động cụ thể; thể hiện đúng cách vận hành |
| Thời hạn / tiêu chí lưu | Theo nhu cầu ghi tiến độ và các nghĩa vụ áp dụng đã xác định |
| Luồng chia sẻ | Chỉ chuyển dữ liệu cần thiết cho dịch vụ hoặc bên xử lý đã được đánh giá |
| Quyền và điểm kết thúc | Cách xem/cập nhật hồ sơ tiến độ và yêu cầu xử lý dữ liệu theo quyền áp dụng |

Mỗi tập dữ liệu cần người chịu trách nhiệm xác định mục đích, quyền truy cập và thời hạn lưu. Bản kiểm kê phải phản ánh **luồng thực tế** trong ứng dụng, log, SDK và hạ tầng, không chỉ tên cột trong cơ sở dữ liệu.

## 9. Minh bạch: thông báo phù hợp với cách dữ liệu hình thành

Đối với dữ liệu do người dùng cung cấp, giải thích nên xuất hiện tại **điểm nhập liệu**: trường nào bắt buộc, vì sao cần, ai nhận và điều gì xảy ra nếu không cung cấp.

Đối với dữ liệu quan sát, thông báo nên giúp người dùng hiểu **hành vi nào được ghi nhận** và lý do: ví dụ để lưu tiến độ học tập, phát hiện sự cố đăng nhập hoặc đo hiệu quả nội dung. Thu thập tự động không có nghĩa hoạt động đó nên bị ẩn khỏi người dùng.

Đối với dữ liệu suy luận, cần xem xét cách thông báo về **việc tạo ra và sử dụng kết luận**, nhất là khi kết luận có thể ảnh hưởng đến cơ hội hoặc cách họ được đối xử.

| Loại dữ liệu | Ví dụ thông điệp dễ hiểu | Điều phải tránh |
| --- | --- | --- |
| Cung cấp | “Email dùng để tạo tài khoản và gửi thông báo cần thiết về khóa học.” | “Chúng tôi sử dụng thông tin để cải thiện mọi dịch vụ” mà không nêu mục đích cụ thể. |
| Quan sát | “Chúng tôi ghi nhận bài đã hoàn thành để lưu tiến độ và cho phép bạn tiếp tục học.” | Chỉ nói “thu thập dữ liệu sử dụng” mà không giải thích phạm vi cần thiết. |
| Suy luận | “Chúng tôi có thể đề xuất bài ôn tập dựa trên tiến độ; bạn có thể chọn nội dung khác.” | Hiển thị đánh giá dự đoán như một sự thật chắc chắn. |

Các thông điệp trên **chỉ là ví dụ**. Thông báo chính thức phải mô tả đúng dữ liệu, mục đích, cơ sở xử lý, bên nhận, thời hạn, quyền và các thông tin khác mà quy định áp dụng yêu cầu; phải phản ánh cả SDK và dịch vụ bên thứ ba.

### 9.1. Sự đồng ý và quyền lựa chọn cần được đặt đúng chỗ

Một hoạt động xử lý phải có cơ sở hợp lệ phù hợp với pháp luật áp dụng. Sự đồng ý có thể cần trong một số trường hợp, nhưng **không phải mọi việc ghi log hoặc lưu tiến độ đều tự động có cùng cơ sở xử lý**. Khi sử dụng sự đồng ý, thiết kế lựa chọn và khả năng rút lại phải đáp ứng điều kiện liên quan. Không được coi thao tác nhập dữ liệu, việc tiếp tục sử dụng ứng dụng hoặc một checkbox chung là sự cho phép không giới hạn cho mọi mục đích.

Điều khiển quyền riêng tư nên gắn với **mục đích thực tế**, có tên gọi dễ hiểu và tạo kết quả nhất quán ở các hệ thống liên quan. Không nên hứa tắt theo dõi nếu SDK vẫn âm thầm gửi cùng dữ liệu đến bên thứ ba.

## 10. Bảo vệ dữ liệu trong toàn bộ vòng đời

Nguồn dữ liệu khác nhau, nhưng cách quản trị phải theo toàn bộ hành trình từ thiết kế đến kết thúc xử lý.

~~~~mermaid
flowchart TD
    P[Xác định mục đích và dữ liệu cần thiết] --> C[Thu thập hoặc quan sát]
    C --> S[Lưu trữ và sử dụng theo mục đích]
    S --> A[Phân tích hoặc suy luận nếu cần]
    S --> H[Chia sẻ có kiểm soát nếu cần]
    A --> R[Lưu giữ, rà soát và thực hiện quyền]
    H --> R
    S --> R
    R --> D[Xóa / ẩn danh phù hợp / kết thúc xử lý]
~~~~

### 10.1. Thu thập và lưu trữ

- Phân biệt dữ liệu người học gửi trực tiếp với dữ liệu ứng dụng tự động ghi nhận.
- Đặt tên sự kiện và trường phản ánh mục đích; tránh chứa dữ liệu nhạy cảm trong URL, tên sự kiện hay thuộc tính tùy ý.
- Dùng mã hóa, kiểm soát truy cập, quản lý bí mật, kiểm tra nhật ký và biện pháp an toàn tương xứng.
- Tách quyền của nhóm vận hành, nhóm sản phẩm, nhóm phân tích và đối tác theo nhiệm vụ thực tế.
- Không mặc định sao chép dữ liệu cá nhân thật sang môi trường phát triển hoặc thử nghiệm.

### 10.2. Sử dụng và chia sẻ

- Kiểm tra liệu dữ liệu có được sử dụng đúng mục đích đã xác định và có cơ sở xử lý phù hợp không.
- Khi kết nối SDK, công cụ phân tích, dịch vụ email hoặc bên xử lý khác, kiểm tra cả dữ liệu tự động chuyển đi.
- Giới hạn dữ liệu được chia sẻ, thời hạn, quyền sử dụng tiếp, nhà thầu phụ và trách nhiệm xử lý yêu cầu/sự cố.
- Với báo cáo dùng nội bộ, cân nhắc tổng hợp, giảm độ phân giải hoặc loại bỏ định danh khi không cần truy cập cấp cá nhân.
- Trước khi ghép dữ liệu từ nhiều nguồn, đánh giá lại khả năng nhận diện và các kết luận mới có thể được tạo ra.

### 10.3. Lưu giữ, xóa và dữ liệu phát sinh

Dữ liệu cung cấp và dữ liệu quan sát có thể xuất hiện ở:

- Cơ sở dữ liệu hồ sơ và tiến độ.
- Event stream, data warehouse và hệ thống phân tích.
- Log ứng dụng, công cụ giám sát lỗi, trace.
- Cache, search index, snapshot và bản sao lưu.
- Báo cáo đã xuất, email hỗ trợ hoặc dữ liệu lưu tại bên thứ ba.
- Kết quả suy luận, mô hình, điểm số và lịch sử quyết định.

Cần xác định **thời hạn hoặc tiêu chí lưu** theo từng mục đích; khi kết thúc xử lý, thiết kế quy trình xóa, giới hạn, ẩn danh phù hợp hoặc giữ lại theo nghĩa vụ có căn cứ. Việc xóa bản ghi gốc không tự động xóa mọi bản sao và kết quả suy luận liên quan.

Không nên tuyên bố mọi bản sao đều xóa ngay tức khắc nếu hệ thống không thực hiện được. Thay vào đó cần cơ chế kỹ thuật có kiểm chứng, quản trị ngoại lệ lưu giữ, giới hạn truy cập và giải thích rõ trong phạm vi nghĩa vụ áp dụng.

## 11. Quyền của chủ thể dữ liệu và sự khác biệt theo nguồn

Chủ thể dữ liệu là người mà thông tin liên quan đến. Quyền được biết, truy cập, sửa đổi, xóa, rút lại sự đồng ý, phản đối hoặc các quyền khác có phạm vi, điều kiện và ngoại lệ phụ thuộc quy định pháp luật áp dụng.

Nguồn hình thành ảnh hưởng đến **cách triển khai** việc thực hiện quyền:

| Trường hợp | Vấn đề vận hành | Cách tiếp cận |
| --- | --- | --- |
| Người dùng muốn sửa email do họ nhập | Có thể cập nhật trực tiếp trong hồ sơ, nhưng phải kiểm tra tính toàn vẹn tài khoản | Giao diện chỉnh sửa kèm xác minh phù hợp; đồng bộ thay đổi tới hệ thống liên quan. |
| Người dùng hỏi hệ thống ghi nhận lịch sử học nào | Sự kiện phân tán ở kho tiến độ, log và hệ thống phân tích | Xác định phạm vi yêu cầu theo quy định và dữ liệu có thể liên kết; không coi dữ liệu quan sát là ngoài phạm vi chỉ vì người dùng không nhập. |
| Người dùng phản đối nhãn “thiếu tập trung” | Nhãn có thể được suy luận từ tín hiệu thiếu chính xác | Có kênh xem xét nguồn dữ liệu, sửa sai và đánh giá lại việc tiếp tục dùng nhãn theo quyền áp dụng. |
| Người dùng yêu cầu xóa tài khoản | Dữ liệu tồn tại ở bản chính, bản sao, nhà cung cấp, kết quả suy luận | Đánh giá căn cứ và ngoại lệ, áp dụng quy trình xử lý có phạm vi và chứng cứ rõ ràng. |
| Người dùng rút lại sự đồng ý cho một mục đích tùy chọn | SDK hoặc pipeline có thể tiếp tục thu thập sau thay đổi cài đặt | Đồng bộ lựa chọn đến các điểm thu thập và bên nhận liên quan; kiểm tra hiệu lực thực tế. |

Khi thiết kế sản phẩm, cần xác định người chịu trách nhiệm tiếp nhận và thực hiện yêu cầu, cách xác minh người yêu cầu tương xứng, nơi dữ liệu đang tồn tại và đường chuyển yêu cầu đến nhà cung cấp khi cần.

## 12. Privacy by Design: thiết kế cùng lúc cả dữ liệu cung cấp và quan sát

**Privacy by Design** không chỉ là tạo một trang chính sách. Nó là cách đưa quyền riêng tư vào yêu cầu chức năng, thiết kế trải nghiệm, API, mô hình dữ liệu, tích hợp, vận hành và kết thúc xử lý.

| Câu hỏi thiết kế | Dữ liệu được cung cấp | Dữ liệu được quan sát |
| --- | --- | --- |
| **Có cần không?** | Có phải hỏi số điện thoại khi email đã đủ cho mục đích? | Có cần thu từng thao tác hay chỉ trạng thái hoàn thành? |
| **Chi tiết đến đâu?** | Cần ngày sinh đầy đủ hay chỉ xác nhận đủ điều kiện? | Cần GPS hay chỉ khu vực, timestamp chính xác hay theo ngày? |
| **Mặc định là gì?** | Trường tùy chọn có được phân biệt rõ? | Sự kiện tùy chọn có được kích hoạt trong điều kiện phù hợp? |
| **Giải thích thế nào?** | Người dùng biết lý do nhập và cách sửa? | Người dùng biết hành vi nào được ghi nhận và mục đích? |
| **Ai có thể xem?** | Nhân viên hỗ trợ cần xem trường nào? | Nhóm phân tích cần dữ liệu ở cấp cá nhân hay tổng hợp? |
| **Kết thúc thế nào?** | Dữ liệu hồ sơ có thời hạn và quy trình xóa? | Sự kiện, log, mã định danh và dữ liệu phát sinh có vòng đời tương ứng? |

### 12.1. Kiểm tra từng điểm nhập và điểm quan sát

Trong code review hoặc thiết kế API, có thể dùng quy trình sau:

1. **Liệt kê** mọi trường biểu mẫu, file upload, header, cookie, SDK, sự kiện và log.
2. **Gắn mục đích** rõ ràng cho mỗi nhóm dữ liệu; đánh dấu những trường chưa có lý do cần thiết.
3. **Đánh giá nhận diện** và khả năng liên kết giữa hệ thống.
4. **Thiết kế giảm dữ liệu** tại nguồn, trong luồng truyền và ở kho báo cáo.
5. **Kiểm tra quyền truy cập** và việc dữ liệu chuyển tới bên thứ ba.
6. **Đặt thời hạn lưu** và quy trình kết thúc xử lý cho cả dữ liệu gốc lẫn dữ liệu phát sinh.
7. **Xác minh thông báo, lựa chọn và quyền** hoạt động đúng trong triển khai thật.

### 12.2. Kiểm tra tính đầy đủ của sơ đồ luồng dữ liệu

Một bản kiểm kê chỉ liệt kê các trường database rất dễ bỏ sót:

- Log HTTP hoặc reverse proxy tự lưu IP và URL.
- SDK analytics tự gắn mã thiết bị và dữ liệu trình duyệt.
- Crash report lưu trạng thái màn hình hoặc nội dung lỗi từ người dùng.
- Hàng đợi và cache giữ lại dữ liệu đã xóa khỏi database chính.
- Dashboard dùng bộ dữ liệu tổng hợp nhưng cung cấp chức năng lọc khiến một người bị nhận diện.
- Sự kiện đầu vào được dùng để đào tạo mô hình hoặc suy luận thêm thuộc tính khác.

Muốn thiết kế đáng tin cậy, cần đối chiếu **tài liệu và thực tế chạy hệ thống**: request network, schema sự kiện, quyền truy cập, dữ liệu xuất và đường xóa.

## 13. Đánh giá tác động quyền riêng tư khi các nguồn dữ liệu được kết hợp

Một nguồn dữ liệu riêng có thể có mức rủi ro vừa phải; kết hợp nguồn lại có thể làm tăng khả năng nhận diện và suy luận đáng kể.

Giả sử nền tảng học muốn kết hợp:

- Khung giờ học do người dùng tự chọn (**cung cấp**).
- Lịch truy cập, thời lượng mở bài và IP (**quan sát**).
- Điểm dự đoán mức độ tập trung (**suy luận**).

Nếu chỉ dùng để gợi ý lịch học ngay trên thiết bị người dùng, tác động có thể khác đáng kể so với đưa điểm “tập trung” vào đánh giá học bổng hoặc báo cáo nhà tuyển dụng.

Một **Privacy Impact Assessment (PIA)** hoặc **Data Protection Impact Assessment (DPIA)** khi phù hợp nên kiểm tra:

| Thành phần | Câu hỏi |
| --- | --- |
| Mục đích | Tính năng phục vụ cá nhân hay được dùng để đánh giá họ? |
| Dữ liệu và nguồn | Những dữ liệu nào được cung cấp, quan sát, suy luận hoặc nhận từ đối tác? |
| Người bị ảnh hưởng | Người học trực tiếp, người trong dữ liệu upload, người dùng thiết bị chung? |
| Quy mô và mức độ nhạy cảm | Bao nhiêu người, lưu chi tiết bao lâu, có thể tạo ra thuộc tính nhạy cảm không? |
| Rủi ro | Theo dõi ngoài kỳ vọng, suy luận sai, bộc lộ thông tin, kỳ thị hoặc mất cơ hội? |
| Khả năng và mức tác động | Lỗi có dễ xảy ra không; hậu quả có thể nghiêm trọng hay khó khắc phục không? |
| Biện pháp giảm thiểu | Thu ít hơn, giảm độ chi tiết, phân quyền, giới hạn mục đích, kiểm thử sai lệch, cho phép xem xét? |
| Rủi ro còn lại | Sau biện pháp, điều gì vẫn có thể gây hại và ai chấp nhận/giám sát? |
| Rà soát lại | Có thay đổi mục đích, mô hình, đối tác, nhóm người dùng hay không? |

Tên gọi, tiêu chí bắt buộc, thủ tục và hồ sơ đánh giá phụ thuộc quy định cụ thể. Ngay cả khi chưa có nghĩa vụ bắt buộc cho một chức năng, tư duy đánh giá tác động vẫn giúp nhóm tránh quyết định chỉ dựa trên tiện ích kỹ thuật.

## 14. Case study: thiết kế một nền tảng học tập có trách nhiệm

### 14.1. Yêu cầu sản phẩm

Đội sản phẩm muốn:

- Người học tạo hồ sơ và lưu tiến độ.
- Hệ thống gửi nhắc học vào thời điểm phù hợp.
- Nhóm nội dung đo tỷ lệ hoàn thành để cải thiện bài giảng.
- Cố vấn có thể liên hệ hỗ trợ người học đang gặp khó khăn.

Đề xuất đầu tiên là thu họ tên, ngày sinh, địa chỉ nhà, số điện thoại, GPS, mọi thao tác chuột và bàn phím; giữ dữ liệu vô thời hạn. Nhóm phân tích muốn gửi toàn bộ bản ghi cho một nhà cung cấp SDK và tạo nhãn “khả năng bỏ học” để cố vấn xem.

### 14.2. Phân rã nhu cầu theo loại dữ liệu

| Nhu cầu | Dữ liệu cung cấp có thể cần | Dữ liệu quan sát có thể cần | Dữ liệu suy luận cần thẩm định |
| --- | --- | --- | --- |
| Đăng ký | Email hoặc phương thức tài khoản phù hợp; tên hiển thị nếu cần | Thời điểm đăng nhập và thông tin bảo mật cần thiết | Phân loại đăng nhập bất thường nếu phục vụ an ninh phù hợp |
| Ghi tiến độ | Không nhất thiết thêm trường hồ sơ | Trạng thái bài đã hoàn thành gắn với tài khoản | Không bắt buộc |
| Nhắc học | Giờ học và kênh liên hệ do người học lựa chọn | Trạng thái gửi thông báo để xử lý lỗi, nếu cần | Có thể gợi ý giờ phù hợp, nhưng nên ưu tiên lựa chọn trực tiếp khi đủ |
| Phân tích nội dung | Không cần họ tên/số liên hệ trong báo cáo | Số lượt xem, hoàn thành đã tổng hợp thích hợp | Không cần điểm số cá nhân chỉ để đo chất lượng bài |
| Hỗ trợ học viên | Lựa chọn nhận hỗ trợ và kênh liên hệ phù hợp | Tín hiệu tiến độ ở mức cần thiết cho hỗ trợ | Nhãn có thể cần xem xét độ chính xác, tính minh bạch và nguy cơ sử dụng sai |

**Nhận định:** địa chỉ nhà, GPS chính xác, nhật ký mọi phím bấm hoặc lịch sử vô thời hạn chưa được giải thích bằng các nhu cầu trên. Nên xem xét loại bỏ trước khi xây dựng hệ thống.

### 14.3. Đề xuất thiết kế

1. **Hồ sơ:** yêu cầu ít trường nhất đủ để vận hành; ghi rõ mục đích của trường tùy chọn và cho phép sửa thông tin theo quy trình phù hợp.
2. **Tiến độ:** chỉ ghi sự kiện hoặc trạng thái đủ cho người học tiếp tục học; phân quyền giữa người học, cố vấn và nhóm vận hành.
3. **Nhắc học:** để người học chọn khung giờ; không mặc nhiên dùng vị trí chính xác hay phân tích hành vi chi tiết.
4. **Báo cáo nội dung:** tạo báo cáo tổng hợp có đánh giá rủi ro nhận diện lại đối với nhóm rất nhỏ; không cấp email hay danh tính cho nhóm phân tích nếu không cần.
5. **Hỗ trợ:** sử dụng tín hiệu có ý nghĩa, kiểm thử sai lệch, hạn chế đối tượng xem và có kênh phản hồi cho người học; không coi điểm suy luận là sự thật hoặc dùng làm quyết định bất lợi tự động thiếu kiểm soát.
6. **Đối tác:** xác nhận SDK thực tế thu gì, gửi cho ai, có dùng lại không, lưu bao lâu, quyền và nghĩa vụ hợp đồng thế nào.
7. **Vòng đời:** xác định thời hạn từng nhóm dữ liệu; triển khai cập nhật/xóa có tính đến event store, cache, log, backup và nhà cung cấp.

### 14.4. Kiểm tra trước khi phát hành

- Dùng trình giám sát request để đối chiếu trường dữ liệu gửi đi với bảng kiểm kê.
- Tạo tài khoản thử, cung cấp ít thông tin nhất và xác nhận vẫn hoàn thành các chức năng thiết yếu.
- Bật/tắt lựa chọn tùy chọn và quan sát xem SDK thực tế có thay đổi theo thiết lập không.
- Kiểm tra quyền truy cập API: nhóm nội dung có thể chỉ xem báo cáo cần thiết, cố vấn chỉ thấy dữ liệu thuộc phạm vi hỗ trợ.
- Thử chỉnh sửa dữ liệu người dùng cung cấp; kiểm tra kết quả ở các hệ thống phụ thuộc.
- Thử quy trình kết thúc xử lý với dữ liệu cung cấp, dữ liệu quan sát và suy luận; ghi nhận giới hạn kỹ thuật, ngoại lệ có căn cứ.

### 14.5. Rà soát sau khi phát hành

Nếu nhóm sản phẩm muốn thêm quảng cáo cá nhân hóa, mở rộng dữ liệu cho nhà cung cấp, lưu lịch học lâu hơn hoặc sử dụng điểm “nguy cơ bỏ học” để đánh giá học viên, đó là **thay đổi mục đích/phạm vi xử lý** cần được xem xét lại. Việc một trường dữ liệu đã tồn tại không tự động hợp thức hóa việc sử dụng mới.

## 15. Những hiểu lầm thường gặp

**“Dữ liệu quan sát không phải dữ liệu cá nhân vì người dùng không điền vào.”**  
Khả năng nhận diện phụ thuộc mối liên hệ đến cá nhân, không phụ thuộc thông tin do ai nhập. Session ID hoặc lịch sử truy cập có thể nhận diện gián tiếp.

**“Người dùng đã gửi dữ liệu thì tổ chức có thể sử dụng tùy ý.”**  
Cần mục đích xác định, cơ sở xử lý phù hợp, giới hạn và nghĩa vụ tương ứng. Hành động nhập một trường không trao quyền sử dụng không giới hạn.

**“Ghi nhận tự động thì người dùng không cần biết.”**  
Thu thập tự động vẫn cần đánh giá tính minh bạch và các nghĩa vụ tương ứng theo bối cảnh áp dụng.

**“Không có tên và email thì dữ liệu hoàn toàn ẩn danh.”**  
IP, mã thiết bị, cookie, lịch sử và các tổ hợp dữ liệu có thể làm tái nhận diện. Giả danh không tự đồng nghĩa ẩn danh.

**“Dữ liệu quan sát luôn chính xác hơn dữ liệu người dùng cung cấp.”**  
Sự kiện có thể thiếu hoặc sai do mất mạng, dùng chung thiết bị, chặn tracking, lỗi SDK hoặc người học làm việc ngoại tuyến. Suy luận từ sự kiện cũng có thể sai.

**“Tổng hợp dữ liệu lúc tạo dashboard là đủ.”**  
Kho sự kiện thô, SDK, log và các bản xuất có thể vẫn chứa thông tin cấp cá nhân. Cần xem cả trước và sau bước tổng hợp.

**“Chỉ cần xóa hồ sơ là xóa mọi dữ liệu về người dùng.”**  
Sự kiện, mô hình, báo cáo xuất, bản sao lưu và dữ liệu tại đối tác có thể tồn tại. Cần xem toàn bộ luồng dữ liệu và ngoại lệ lưu giữ có căn cứ.

## 16. Bài tập thực hành

Một ứng dụng học ngoại ngữ thu thập:

1. Tên hiển thị và ngôn ngữ mục tiêu do người học nhập.
2. Âm thanh người học tải lên để luyện phát âm.
3. Thời điểm nhấn **Bắt đầu**, **Dừng**, các lần mở lại bài và IP kết nối.
4. Mã thiết bị do SDK tạo để liên kết các phiên.
5. Điểm “mức tự tin khi nói” do mô hình dự đoán từ âm thanh và số lần luyện tập.
6. Số phút học trung bình mỗi ngày tính từ các sự kiện.
7. Bảng xếp hạng “cải thiện phát âm” hiển thị công khai cho lớp.

**Câu hỏi:**

1. Phân loại bảy mục trên theo dữ liệu cung cấp, quan sát, suy luận hoặc dữ liệu tổng hợp/được dẫn xuất. Có mục nào nằm ở nhiều nhóm khi xét ngữ cảnh không?
2. Xác định thông tin nào có thể là dữ liệu cá nhân và vì sao thiếu họ tên không làm mất khả năng nhận diện.
3. Nêu ba rủi ro quyền riêng tư liên quan đến âm thanh, mã thiết bị và bảng xếp hạng.
4. Nếu mục đích duy nhất là để người học theo dõi tiến bộ của **chính mình**, đề xuất biện pháp giảm dữ liệu và giới hạn người xem.
5. Trình bày các bước kiểm tra quyền, chia sẻ, thời hạn lưu và xóa khi người học yêu cầu kết thúc tài khoản.

<details>
<summary>Gợi ý trả lời</summary>

- (1), (2) là dữ liệu **cung cấp**; (3), (4) là dữ liệu **quan sát/định danh được tạo trong vận hành**; (5) là **suy luận**; (6) là **dẫn xuất/tổng hợp từ quan sát**, có thể vẫn là dữ liệu cá nhân nếu gắn với tài khoản; (7) là **dữ liệu đã xử lý và công bố** dựa trên kết quả, không nên coi việc hiển thị là một nguồn gốc độc lập. Một âm thanh được chủ động tải lên vẫn có thể bị hệ thống tự động phân tích để sinh thêm thông tin mới.
- Âm thanh có thể nhận diện qua giọng nói hoặc chứa nội dung, người khác, thông tin nhạy cảm; cách phân loại và nghĩa vụ pháp lý cụ thể cần đánh giá theo bối cảnh và mục đích. Mã thiết bị liên kết các phiên. Bảng xếp hạng có thể lộ tiến độ, gây áp lực hoặc tạo đánh giá sai lệch.
- Khi mục đích chỉ là tự theo dõi, nên cân nhắc giữ lịch luyện tập ở phạm vi tài khoản, giảm thời gian lưu âm thanh gốc nếu không cần; hạn chế SDK, dùng phép tổng hợp thích hợp và mặc định không công khai xếp hạng cá nhân.
- Kiểm tra lưu trữ âm thanh, metadata, điểm dự đoán, event store, cache, backup, hệ thống phân tích, công cụ bên ngoài và các báo cáo xuất; áp dụng quy trình quyền theo điều kiện, giới hạn và ngoại lệ pháp luật áp dụng.

</details>

## 17. Checklist sử dụng trong thiết kế và review

Trước khi hoàn thiện một tính năng có dữ liệu cá nhân:

- [ ] Đã phân loại dữ liệu **cung cấp, quan sát, suy luận và nhận từ bên thứ ba**.
- [ ] Đã xem xét dữ liệu cá nhân **định danh trực tiếp và gián tiếp**, kể cả metadata, cookie và mã thiết bị.
- [ ] Mỗi trường/sự kiện có **mục đích cụ thể** và được giảm đến mức thực sự cần.
- [ ] Có **cơ sở xử lý phù hợp** và thông báo phản ánh đúng hoạt động thực tế.
- [ ] Giao diện giải thích rõ các trường người dùng nhập và những hành vi hệ thống quan sát khi cần.
- [ ] Quyền và lựa chọn của người dùng có **cơ chế thực thi thực tế**, không chỉ có trên chính sách.
- [ ] Dữ liệu suy luận có đánh giá chất lượng, nguy cơ sai lệch và hậu quả đối với cá nhân.
- [ ] Có sơ đồ luồng dữ liệu giữa ứng dụng, API, log, SDK, hệ thống phân tích và bên thứ ba.
- [ ] Có kiểm soát **quyền truy cập, chia sẻ và sử dụng tiếp** theo mục đích.
- [ ] Đã xác định **thời hạn/tiêu chí lưu giữ** và cách kết thúc xử lý cho cả dữ liệu gốc, bản sao và dữ liệu phát sinh.
- [ ] Rủi ro quyền riêng tư đã được đánh giá tương xứng, đặc biệt khi kết hợp dữ liệu, suy luận hoặc xử lý thông tin nhạy cảm.
- [ ] Đã kiểm thử bằng **dữ liệu và luồng chạy thật** trước khi phát hành; có chủ sở hữu để rà soát thay đổi.

## 18. Tóm lược và thuật ngữ

| Thuật ngữ | Ý nghĩa cần nhớ |
| --- | --- |
| **Provided data** | Dữ liệu do một cá nhân chủ động cung cấp, nhập, chọn hoặc tải lên. |
| **Observed data** | Dữ liệu được ghi nhận từ hành vi, tương tác, thiết bị, cảm biến hoặc quá trình vận hành. |
| **Inferred/derived data** | Thông tin mới được tổng hợp, tính toán hoặc suy luận từ các nguồn khác. |
| **Personal data** | Thông tin liên quan đến cá nhân đã được nhận diện hoặc có thể nhận diện, trực tiếp/gián tiếp. |
| **Metadata** | Thông tin mô tả sự kiện/tệp/kết nối, có thể trở thành dữ liệu cá nhân trong bối cảnh cụ thể. |
| **Data minimization** | Chỉ xử lý dữ liệu cần thiết, phù hợp và tương xứng với mục đích đã xác định. |
| **Purpose limitation** | Giới hạn hoạt động xử lý theo mục đích được xác định và được phép. |
| **Privacy by Design / Default** | Tích hợp quyền riêng tư vào thiết kế từ đầu và cài đặt mặc định ở phạm vi cần thiết/phù hợp. |
| **PIA / DPIA** | Cách đánh giá tác động, rủi ro và biện pháp bảo vệ quyền riêng tư/bảo vệ dữ liệu. |

Khi một hệ thống “biết” điều gì về người dùng, hãy truy ngược: **người đó đã chủ động cho biết, hệ thống đã quan sát, hay hệ thống đã suy ra?** Sau đó kiểm tra dữ liệu có cần thiết, được giải thích đủ rõ, được sử dụng đúng mục đích, chia sẻ trong phạm vi phù hợp và được xử lý kết thúc đúng thời điểm hay không. Đó là nền tảng để bảo vệ quyền riêng tư trong toàn bộ vòng đời dữ liệu cá nhân.

### Tài liệu tham khảo định hướng

- [NIST Privacy Framework](https://www.nist.gov/privacy-framework) — phương pháp quản trị rủi ro quyền riêng tư trong các hoạt động và hệ thống.
- [OECD Privacy Guidelines](https://www.oecd.org/en/topics/sub-issues/privacy-and-data-protection.html) — các nguyên tắc bảo vệ quyền riêng tư và luồng dữ liệu cá nhân.
- [GDPR — Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj) — một ví dụ về khung pháp lý bảo vệ dữ liệu cá nhân; chỉ áp dụng trong phạm vi và điều kiện liên quan.

> **Lưu ý áp dụng:** các ví dụ trong bài nhằm giải thích khái niệm và lựa chọn thiết kế, không mặc nhiên xác định cơ sở pháp lý của một hoạt động thực tế. Khi triển khai, cần kiểm tra luật, hợp đồng, chính sách và nghĩa vụ cụ thể áp dụng cho đối tượng dữ liệu, hoạt động xử lý, địa điểm và thời điểm liên quan.
