# Dữ liệu sức khỏe và sinh trắc học

## 1. Mục tiêu học tập và bối cảnh

Sau khi học bài này, người học có thể:

- Phân biệt **dữ liệu sức khỏe**, **dữ liệu sinh trắc học**, dữ liệu nhận dạng thông thường và dữ liệu được suy luận từ hành vi hoặc cảm biến.
- Giải thích vì sao dữ liệu sức khỏe và sinh trắc học cần kiểm soát chặt về **mục đích, mức thu thập, người nhận, lưu giữ, xóa và truy cập**.
- Đánh giá việc dùng thông tin sức khỏe hoặc sinh trắc học trong sản phẩm cho **trẻ em và người dùng dễ bị tổn thương**, kể cả rủi ro giám sát, phân biệt đối xử và mất khả năng lựa chọn.
- Thiết kế luồng thu thập, xử lý, chia sẻ, kiểm toán và xóa theo nguyên tắc **Privacy by Design**, với phương án ít dữ liệu hơn khi có thể.
- Phân biệt việc **xác thực 1:1** và **nhận dạng 1:N** bằng sinh trắc học, hiểu giới hạn của mã hóa, tokenization, liveness detection và việc xóa mẫu.
- Đề xuất biện pháp bảo vệ xuyên hệ thống: mobile/web, API, microservices, nhà cung cấp, backup, analytics, AI/ML và quy trình đáp ứng quyền của chủ thể dữ liệu.

Trong module **SECURITY_DATA_PROTECTION_PRIVACY**, quyền riêng tư được xem xét trong toàn bộ vòng đời dữ liệu cá nhân: **xác định mục đích trước khi thu thập, giảm dữ liệu, thông báo minh bạch, quản lý chia sẻ, lưu giữ, xóa, quyền của chủ thể và đánh giá tác động quyền riêng tư**. Chương **Trẻ em và dữ liệu nhạy cảm** tập trung vào các tình huống mà hậu quả khi sử dụng sai dữ liệu có thể lớn và kéo dài.

Ví dụ, một ứng dụng chăm sóc sức khỏe muốn biết người dùng đã hoàn thành bài tập phục hồi chức năng hay chưa. Một lựa chọn là thu video khuôn mặt, giọng nói, nhịp tim và lịch sử bệnh; lựa chọn khác là để người dùng xác nhận hoàn thành, hoặc thu chỉ số vận động tối thiểu trên thiết bị. Thiết kế phù hợp phải bắt đầu từ **mục đích thật sự cần đạt**, độ chính xác cần thiết và các phương án ít xâm lấn.

> **Nguyên tắc:** dữ liệu có giá trị trong một bối cảnh y tế hoặc xác thực không tự động phù hợp để dùng cho quảng cáo, phân tích hành vi, chấm điểm rủi ro, huấn luyện mô hình hoặc chia sẻ cho bên khác. Mỗi mục đích cần được đánh giá độc lập theo quy định và chính sách áp dụng.

## 2. Nhận diện dữ liệu sức khỏe

**Dữ liệu sức khỏe** có thể phản ánh tình trạng thể chất, tinh thần, chẩn đoán, điều trị, khuyết tật, thuốc, xét nghiệm, hồ sơ thăm khám hoặc các chỉ số do thiết bị theo dõi tạo ra. Phạm vi pháp lý chính xác tùy khu vực, bối cảnh và quy định áp dụng; ngay cả thông tin chưa phải hồ sơ bệnh án cũng có thể bộc lộ tình trạng sức khỏe.

### 2.1. Ví dụ theo nguồn phát sinh

| Nhóm dữ liệu | Ví dụ | Rủi ro đáng chú ý |
| --- | --- | --- |
| **Hồ sơ chăm sóc** | Triệu chứng, chẩn đoán, đơn thuốc, chỉ định, kết quả xét nghiệm | Tiết lộ bệnh lý, đời sống cá nhân hoặc thông tin có thể dẫn đến kỳ thị |
| **Thiết bị đo** | Nhịp tim, huyết áp, đường huyết, nhiệt độ, dữ liệu giấc ngủ | Tiết lộ trạng thái sức khỏe hoặc lịch sinh hoạt khi theo dõi liên tục |
| **Sức khỏe tinh thần** | Tự đánh giá tâm trạng, ghi chú trị liệu, lịch sử tìm hỗ trợ | Rủi ro cao khi bị tiết lộ sai đối tượng hoặc ngoài mục đích |
| **Sức khỏe sinh sản** | Thông tin chu kỳ, lịch thăm khám, kết quả kiểm tra | Có thể tiết lộ các khía cạnh riêng tư đặc biệt |
| **Suy luận từ tương tác** | Dự đoán tình trạng sức khỏe từ tìm kiếm, thiết bị hoặc hành vi | Người dùng có thể không biết tổ chức đang suy luận thông tin sức khỏe |
| **Thông tin của người thân** | Bệnh sử gia đình, người chăm sóc, số liên hệ khẩn cấp | Có thể ảnh hưởng tới quyền riêng tư của người khác |
| **Dữ liệu về trẻ em** | Tiêm chủng, tăng trưởng, phát triển, nhu cầu hỗ trợ học tập/y tế | Có thể ảnh hưởng lâu dài tới cơ hội và khả năng tự quyết khi trưởng thành |

Không nên quyết định độ nhạy chỉ từ **tên bảng** hoặc **tên trường**. Một mã giao dịch, lịch hẹn hoặc vị trí có thể trở thành thông tin sức khỏe nếu có thể suy ra rằng một người đã điều trị tại cơ sở hoặc chuyên khoa cụ thể. Tương tự, một báo cáo tổng hợp có nhóm quá nhỏ có thể tiết lộ thông tin của cá nhân.

### 2.2. Dữ liệu sức khỏe trực tiếp và suy luận

- **Trực tiếp:** một người khai báo bệnh lý, bác sĩ nhập chẩn đoán hoặc máy đo trả kết quả.
- **Suy luận:** hệ thống suy ra nguy cơ bệnh lý từ giấc ngủ, nhịp tim, hành vi hoặc thói quen tìm kiếm.
- **Phái sinh:** điểm số nguy cơ, phân nhóm bệnh nhân, tóm tắt hồ sơ hoặc embedding được tạo từ dữ liệu gốc.

Dữ liệu suy luận và dẫn xuất có thể có rủi ro cao dù không chứa chẩn đoán nguyên văn. Cần kiểm kê cả **nguồn tạo dữ liệu**, **mô hình/phép tính**, **độ chính xác**, **hậu quả của kết luận sai** và **khả năng giải thích hoặc sửa sai**. Việc gắn nhãn “dữ liệu phân tích” không làm mất tính nhạy cảm của nội dung.

## 3. Dữ liệu sinh trắc học là gì?

**Sinh trắc học (biometrics)** sử dụng đặc trưng sinh học hoặc hành vi để xác minh, nhận dạng hoặc mô tả một cá nhân. Ví dụ gồm khuôn mặt, vân tay, mống mắt, giọng nói, hình dạng bàn tay và một số đặc điểm chuyển động.

| Khái niệm | Ví dụ | Điểm khác biệt |
| --- | --- | --- |
| **Mẫu gốc (raw sample)** | Ảnh khuôn mặt, âm thanh giọng nói, ảnh vân tay | Có thể chứa thêm nhiều thông tin ngoài mục đích xác thực |
| **Đặc trưng/mẫu biểu diễn (template)** | Vector hoặc cấu trúc đặc trưng dùng cho đối sánh | Vẫn có thể liên kết đến cá nhân; không mặc định là ẩn danh hoặc không thể suy ngược |
| **Kết quả đối sánh** | match/no-match, similarity score, confidence score | Có thể tiết lộ lịch sử xác thực, hành vi và khả năng tồn tại tài khoản |
| **Tín hiệu chống giả mạo** | Liveness/presentation attack detection result | Thường xử lý hình ảnh, cảm biến hoặc các đặc trưng bổ sung |
| **Dấu hiệu hành vi** | Nhịp gõ, dáng đi, cách sử dụng thiết bị | Có thể dùng để phân biệt hoặc theo dõi người dùng theo thời gian |

**Không phải mọi bức ảnh chứa khuôn mặt đều tự động được phân loại giống nhau trong mọi luật.** Rủi ro và phân loại pháp lý phụ thuộc vào cách xử lý, đặc trưng được trích xuất, mục đích nhận diện, khả năng liên kết và quy định áp dụng. Tuy vậy, ảnh/giọng nói vẫn có thể là dữ liệu cá nhân hoặc dữ liệu nhạy cảm trong bối cảnh cụ thể ngay cả khi chưa dùng để nhận dạng tự động.

### 3.1. Xác thực 1:1 và nhận dạng 1:N

| Đặc điểm | **Xác thực (verification) 1:1** | **Nhận dạng (identification) 1:N** |
| --- | --- | --- |
| Câu hỏi | “Người này có khớp với danh tính đã khai không?” | “Người này là ai trong tập nhiều người?” |
| Cách đối sánh | So một mẫu với template của tài khoản đã xác định | So với nhiều template trong cơ sở dữ liệu |
| Ví dụ | Xác minh lại quyền truy cập tài khoản đang đăng nhập | Tìm một khuôn mặt trong tập người đã đăng ký |
| Rủi ro nổi bật | Lộ mẫu, giả mạo, ép buộc xác thực, lỗi từ chối nhầm | Theo dõi, nhận dạng ngoài bối cảnh, liên kết dữ liệu diện rộng |
| Kiểm soát | Phạm vi từng tài khoản, xác thực bổ sung, lựa chọn thay thế | Giới hạn tập tìm kiếm, mục đích, quyền truy cập, đánh giá tác động nghiêm ngặt |

Xác thực 1:1 thường có phạm vi hẹp hơn nhận dạng 1:N, nhưng **không mặc nhiên an toàn hoặc hợp lệ**. Cần đánh giá ai có thể dùng kết quả, khả năng buộc người dùng tham gia, loại dữ liệu giữ lại và hậu quả khi hệ thống sai.

### 3.2. Vì sao sinh trắc học đặc biệt khó thay thế?

Mật khẩu có thể đổi khi lộ. Khuôn mặt hoặc vân tay của một người **không thể đổi theo cách tương tự**. Lộ template có thể gây rủi ro liên kết và lạm dụng dài hạn. Do đó phải thiết kế:

1. Phương án thay thế khi người dùng không muốn hoặc không thể dùng sinh trắc học.
2. Cơ chế hủy đăng ký, thu hồi quyền và xóa dữ liệu tại tất cả điểm lưu.
3. Tách template theo dịch vụ/mục đích, tránh một định danh sinh trắc học dùng xuyên hệ thống.
4. Hạn chế truy cập, sao chép, export, tái sử dụng và tìm kiếm.
5. Biện pháp chống giả mạo phù hợp với mối đe dọa và khả năng sử dụng, không được xem là tuyệt đối.

## 4. Phân loại và đánh giá mức nhạy cảm theo ngữ cảnh

Phân loại dữ liệu nên dựa trên **cách xử lý và hậu quả có thể xảy ra**, không chỉ nhãn kỹ thuật.

| Câu hỏi đánh giá | Ví dụ |
| --- | --- |
| Dữ liệu có tiết lộ tình trạng sức khỏe hoặc đặc điểm nhận dạng cá nhân không? | Hồ sơ bệnh án, vector khuôn mặt dùng cho nhận dạng |
| Có liên kết được dữ liệu với người cụ thể hoặc thiết bị/tài khoản không? | Mã bệnh nhân giả danh còn bảng ánh xạ |
| Có phản ánh trẻ em hoặc người có khả năng tự quyết hạn chế không? | Nhật ký phát triển sức khỏe của trẻ, xác thực sinh trắc học trong trường học |
| Hậu quả nếu bị tiết lộ, sửa hoặc suy diễn sai là gì? | Kỳ thị, từ chối quyền lợi, điều trị sai, nhận dạng nhầm |
| Có chia sẻ tới bên mới hoặc mục đích thứ cấp không? | Tái dùng video khám bệnh để huấn luyện nhận dạng |
| Dữ liệu cần lưu bao lâu và ở đâu? | Ảnh gốc chỉ cần trong phiên xác thực nhưng bị giữ vô hạn |
| Có thể đạt mục tiêu bằng phương án ít dữ liệu hơn không? | Dùng mã xác nhận hoặc xác thực trên thiết bị thay vì lưu template tập trung |

Dữ liệu sức khỏe có thể thuộc một hoặc nhiều chế độ bảo vệ chuyên ngành; định nghĩa dữ liệu sinh trắc học và tiêu chí “nhạy cảm/đặc biệt” có thể khác nhau theo pháp luật áp dụng. Hệ thống cần có **hồ sơ phân loại, phạm vi áp dụng và người chịu trách nhiệm đánh giá**, tránh áp dụng kết luận pháp lý chung cho mọi quốc gia và mọi sản phẩm.

## 5. Xác định mục đích trước khi thu thập

Mỗi trường dữ liệu cần trả lời: **ai cần dữ liệu, để làm gì, trong bao lâu, có phương án ít dữ liệu hơn không?**

### 5.1. Ví dụ ra quyết định

| Nhu cầu sản phẩm | Dữ liệu có thể cần | Dữ liệu cần loại khỏi phạm vi nếu không cần |
| --- | --- | --- |
| Nhắc lịch khám | Kênh liên hệ, thời điểm và mã lịch hẹn | Chẩn đoán chi tiết, lịch sử thuốc, toàn bộ hồ sơ |
| Hiển thị nhịp tim khi tập | Giá trị mới nhất tại thời điểm cần | Chuỗi nhịp tim liên tục nhiều năm |
| Đếm số người dùng hoàn thành bài tập | Kết quả hoàn thành tổng hợp | Camera, ghi âm, nhận dạng khuôn mặt |
| Xác thực mở ứng dụng | Kết quả xác thực qua cơ chế được hệ điều hành cung cấp nếu phù hợp | Ảnh mặt hoặc template khuôn mặt gửi về server không cần thiết |
| Theo dõi chỉ số cho bác sĩ | Chỉ số có ý nghĩa điều trị trong kỳ cần thiết | Toàn bộ tín hiệu cảm biến và vị trí 24/7 nếu không có lý do |
| Nghiên cứu cải thiện dịch vụ | Tập tối thiểu, làm giảm khả năng liên kết, kiểm soát sử dụng | Tái dùng hồ sơ định danh gốc một cách mặc định |

Ví dụ, nếu chỉ cần biết một người **đã xác thực thành công**, hãy cân nhắc gọi API xác thực cục bộ của hệ điều hành để nhận kết quả và giữ bí mật xác thực trên thiết bị. Thiết kế và mức bảo đảm phụ thuộc nền tảng; cần kiểm tra xem ứng dụng hoặc SDK của bên thứ ba có đang thu dữ liệu sinh trắc học hay không.

### 5.2. Phân biệt mục đích chính và mục đích thứ cấp

Một ứng dụng thu dữ liệu vận động để hướng dẫn tập phục hồi chức năng **không tự động** được dùng dữ liệu đó cho quảng cáo, bảo hiểm, chấm điểm nhân sự hoặc phát triển mô hình AI. Nếu muốn thay đổi mục đích:

1. Mô tả mục đích mới và giá trị cần đạt.
2. Kiểm kê dữ liệu hiện có, đối tượng bị ảnh hưởng và cách dùng lại dữ liệu lịch sử.
3. Đánh giá tính cần thiết, tương xứng, điều kiện xử lý, thông báo và quyền người dùng.
4. Xem xét bên nhận mới, thời hạn lưu mới, rủi ro suy luận và bảo vệ trẻ em nếu có.
5. Thiết kế kiểm soát bằng chính sách và mã nguồn, không chỉ cập nhật mô tả.
6. Chỉ kích hoạt xử lý khi các điều kiện phù hợp đã được đáp ứng.

**Đổi tên trường, chuyển dữ liệu sang dạng vector hoặc băm dữ liệu không làm việc đổi mục đích trở nên tự động hợp lệ.**

## 6. Trẻ em và người dùng dễ bị tổn thương

Dữ liệu sức khỏe và sinh trắc học của trẻ em cần đánh giá thận trọng vì trẻ có thể chưa hiểu đầy đủ tác động lâu dài của việc tạo hồ sơ sức khỏe hoặc định danh sinh trắc học. Tùy bối cảnh, dữ liệu có thể được người chăm sóc, nhà trường, cơ sở y tế hoặc bên cung cấp ứng dụng đưa vào hệ thống.

### 6.1. Các rủi ro riêng

- **Hồ sơ kéo dài tới tuổi trưởng thành:** thông tin bệnh lý, hành vi hoặc dữ liệu sinh trắc học thời thơ ấu có thể được liên kết trong nhiều năm.
- **Quyền lực không cân xứng:** trẻ có thể không thực sự có lựa chọn khi trường học hoặc người lớn yêu cầu dùng công nghệ.
- **Tính minh bạch:** thông báo dài và thuật ngữ kỹ thuật thường khó hiểu với trẻ.
- **Giám sát và phân biệt đối xử:** theo dõi vị trí, hành vi, giọng nói hoặc cảm xúc có thể dẫn tới đánh giá thiếu công bằng.
- **Danh tính và quan hệ gia đình:** dữ liệu có thể phản ánh người thân, người chăm sóc và tình trạng gia đình.
- **Sai lệch nhận dạng:** đặc điểm sinh học thay đổi theo sự phát triển; người dùng có thể gặp lỗi xác thực hoặc bị gắn nhầm danh tính.
- **Khó thu hồi lâu dài:** xóa ở một ứng dụng không tự xóa các bản đã chia sẻ, mô hình, bản xuất hoặc sao lưu.

### 6.2. Bảo vệ trẻ em trong thiết kế

1. **Xác định tuổi và tư cách đại diện một cách phù hợp:** độ tuổi, vai trò của cha mẹ/người giám hộ, quyền của trẻ và yêu cầu đồng ý tùy pháp luật và dịch vụ. Không dùng một ngưỡng tuổi duy nhất cho mọi khu vực.
2. **Giải thích dễ hiểu:** cung cấp thông tin phù hợp với khả năng tiếp nhận của trẻ bên cạnh thông báo cho người đại diện nếu cần.
3. **Tối thiểu hóa theo mặc định:** không yêu cầu ảnh, giọng nói, vị trí hoặc hồ sơ y tế chỉ để cung cấp tính năng chung.
4. **Phương án thay thế thực sự:** ví dụ thẻ học sinh, mã truy cập hoặc sự hỗ trợ của nhân viên thay cho nhận dạng khuôn mặt khi phù hợp.
5. **Giới hạn chia sẻ:** tránh đưa hồ sơ sức khỏe/sinh trắc học của trẻ vào công cụ quảng cáo, phân tích hành vi hoặc hệ thống không cần dữ liệu.
6. **Kiểm soát xem dữ liệu:** phân biệt quyền của trẻ, cha mẹ/người giám hộ, nhà trường và nhân viên y tế; không mặc định mọi người lớn đều có quyền xem mọi thông tin.
7. **Xem xét thay đổi theo thời gian:** quyền và khả năng tự quyết có thể thay đổi khi trẻ lớn lên; cần khả năng cập nhật quan hệ đại diện và kiểm tra lại quyền.
8. **Đánh giá tác động và hậu quả sai:** xét cả an ninh dữ liệu, chất lượng mô hình, tính công bằng và tác động xã hội.

Ở sản phẩm có trẻ em, “người dùng đồng ý bằng cách dùng ứng dụng” không phải câu trả lời đầy đủ cho điều kiện xử lý. Cần đánh giá cụ thể việc tham gia tự nguyện, phương án thay thế, vai trò người đại diện và các giới hạn theo pháp luật áp dụng.

## 7. Cơ sở xử lý, thông báo minh bạch và lựa chọn

Việc xử lý dữ liệu sức khỏe/sinh trắc học có thể chịu điều kiện pháp lý nghiêm ngặt, nhưng **cơ sở xử lý và yêu cầu đồng ý không giống nhau ở mọi tình huống, quốc gia hoặc loại dữ liệu**. Hệ thống cần lưu hồ sơ rõ:

| Hạng mục | Câu hỏi thiết kế |
| --- | --- |
| Mục đích | Chăm sóc sức khỏe, xác thực, nghiên cứu, an toàn hay chức năng khác? |
| Điều kiện xử lý | Căn cứ và điều kiện bổ sung nào áp dụng cho từng mục đích? |
| Chủ thể dữ liệu | Người lớn, trẻ em, người được giám hộ hay nhóm có nhu cầu đặc biệt? |
| Minh bạch | Ai thu thập, loại dữ liệu nào, xử lý ra sao, bên nhận là ai? |
| Lựa chọn | Người dùng có thể từ chối hoặc dùng phương thức khác khi phù hợp không? |
| Quyền | Tiếp cận, chỉnh sửa, xóa, hạn chế, phản đối/rút lại đồng ý nếu áp dụng thực hiện thế nào? |
| Lưu giữ | Thời điểm dừng xử lý, lưu bản sao và nghĩa vụ lưu hồ sơ là gì? |
| Chia sẻ | Bên nhận, mục đích, hợp đồng, nơi xử lý và khả năng xóa tại đích? |
| Rủi ro | Có cần đánh giá tác động trước khi triển khai hoặc thay đổi không? |

**Thông báo hiệu quả** nên giải thích rõ việc dữ liệu nào được lưu trên thiết bị, dữ liệu nào chuyển lên server, có tạo template hay không, ảnh gốc có được giữ không, ai được xem, bao lâu và có dùng cho AI/ML hoặc nhà cung cấp khác không. Không chỉ ghi chung “chúng tôi dùng dữ liệu để cải thiện dịch vụ” nếu thực tế bao gồm các mục đích tách biệt.

Nếu dựa trên một hình thức đồng ý theo quy định áp dụng, cần xác định cách ghi nhận, thay đổi hoặc thu hồi, cùng hậu quả đối với xử lý trong tương lai và dữ liệu đã có. Không được suy luận rằng việc rút lại đồng ý luôn khiến mọi hồ sơ bắt buộc lưu theo nghĩa vụ pháp lý phải bị xóa tức thì; cần đánh giá phạm vi và điều kiện giữ lại hợp lệ.

## 8. Privacy by Design trong kiến trúc dữ liệu

### 8.1. Thiết kế từ nhu cầu đến từng thành phần

~~~mermaid
flowchart TD
    A["Nhu cầu nghiệp vụ"] --> B{"Có thật sự cần dữ liệu sức khỏe / sinh trắc?"}
    B -->|"Không"| C["Dùng dữ liệu ít nhạy cảm hơn"]
    B -->|"Có"| D["Xác định mục đích, điều kiện xử lý, nhóm người dùng"]
    D --> E{"Có thể xử lý tại thiết bị?"}
    E -->|"Có"| F["Xử lý cục bộ, hạn chế dữ liệu ra server"]
    E -->|"Không"| G["Thu dữ liệu tối thiểu + kiểm soát quyền"]
    F --> H["Giữ kết quả tối thiểu theo mục đích"]
    G --> H
    H --> I["Chính sách chia sẻ, lưu giữ, xóa và quyền"]
    I --> J["Kiểm thử, giám sát, đánh giá tác động"]
~~~

Sơ đồ là khung quyết định; việc xử lý cục bộ vẫn có thể là xử lý dữ liệu cá nhân và có rủi ro khi thiết bị bị chiếm quyền, dữ liệu được đồng bộ hoặc SDK gửi telemetry.

### 8.2. So sánh ba cách triển khai xác thực khuôn mặt

| Cách làm | Ưu điểm | Rủi ro và giới hạn |
| --- | --- | --- |
| Ứng dụng gửi ảnh mặt về server để so với template tập trung | Tập trung vận hành, có thể hỗ trợ nhiều thiết bị | Tạo kho dữ liệu nhạy cảm, rủi ro truyền và lưu mẫu, khó cô lập sự cố |
| Template nằm trên thiết bị và đối sánh cục bộ | Giảm nhu cầu truyền dữ liệu sinh trắc học lên server | Phụ thuộc độ tin cậy thiết bị, cơ chế bảo vệ và sao lưu/đồng bộ |
| Ứng dụng dùng API xác thực cục bộ của hệ điều hành | Có thể chỉ nhận kết quả xác thực và tránh thu mẫu | Không được giả định mọi API/thiết bị có mức bảo đảm giống nhau; cần kiểm tra ràng buộc khóa/phiên |

Nếu ứng dụng chỉ cần biết “người dùng đã vượt qua yêu cầu xác thực cục bộ”, giải pháp hạn chế việc ứng dụng tự thu mẫu thường phù hợp hơn xây kho ảnh và template riêng. Tuy vậy, phải đánh giá rõ phương thức chống giả mạo, thiết bị được hỗ trợ và lựa chọn không sinh trắc học.

## 9. Thiết kế luồng thu thập dữ liệu sức khỏe

Giả sử ứng dụng hỗ trợ người dùng theo dõi huyết áp:

1. **Xác định mục đích:** giúp người dùng theo dõi chỉ số và chia sẻ với người được họ cho phép.
2. **Chọn trường:** giá trị đo, thời điểm, đơn vị, nguồn đo và ghi chú nếu thực sự cần.
3. **Không thu mặc định:** vị trí liên tục, danh bạ, lịch sử duyệt web, ảnh mặt hoặc mã thiết bị bền vững nếu không liên quan.
4. **Hiển thị phạm vi:** thông báo dữ liệu được dùng cho biểu đồ cá nhân hay chia sẻ cho chuyên gia.
5. **Xác thực người nhận:** người dùng có thể chọn từng người nhận, loại dữ liệu và thời hạn chia sẻ khi phù hợp.
6. **Kiểm tra dữ liệu nhập:** kiểu, đơn vị, độ chính xác và xuất xứ; tránh đưa ghi chú thô chứa thông tin người khác vào log.
7. **Lưu an toàn:** mã hóa khi truyền và khi lưu, kiểm soát quyền theo người dùng và mục đích, quản trị khóa.
8. **Đặt thời hạn:** lưu khi có mục đích/điều kiện phù hợp, xóa hoặc thu hẹp khi không còn cần theo chính sách.
9. **Đáp ứng quyền:** người dùng có đường xem, sửa, xuất hoặc yêu cầu xóa phù hợp; thay đổi quyền chia sẻ được truyền tới hệ thống nhận.
10. **Giám sát:** audit metadata về truy cập bất thường mà không sao chép kết quả đo nhạy cảm vào log.

**Chú ý tính chính xác:** lỗi chuyển đổi mmHg, nhầm đơn vị hoặc dữ liệu đo không đủ chất lượng có thể gây hại. Quyền riêng tư và an toàn sản phẩm cần được xem xét cùng nhau; không biến ví dụ kỹ thuật thành hướng dẫn chẩn đoán hoặc điều trị.

## 10. Vòng đời xử lý mẫu sinh trắc học

Sinh trắc học thường có những giai đoạn riêng: **đăng ký mẫu (enrollment)**, **trích xuất đặc trưng**, **lưu hoặc giữ template**, **đối sánh (matching)**, **thu hồi/hủy đăng ký**.

~~~mermaid
flowchart LR
    A["Người dùng chọn phương thức"] --> B["Kiểm tra điều kiện, minh bạch, quyền"]
    B --> C["Thu mẫu trong phạm vi cần"]
    C --> D["Trích xuất template hoặc xác thực cục bộ"]
    D --> E["Bảo vệ template và quyền truy cập"]
    E --> F["Đối sánh và xử lý kết quả"]
    F --> G["Chỉ trả kết quả / quyền cần thiết"]
    F --> H["Audit metadata tối thiểu"]
    E --> I["Hủy đăng ký, lưu giữ, xóa các bản sao"]
~~~

### 10.1. Khi đăng ký mẫu

- Kiểm tra hệ thống có thể hoạt động bằng mật khẩu mạnh, mã một lần, khóa bảo mật hoặc cơ chế thiết bị có sẵn hay không.
- Giải thích rõ mục đích và cách sử dụng, trường hợp người dùng có lựa chọn.
- Xác minh danh tính/tài khoản cần gắn mẫu, phòng việc gắn nhầm mẫu vào hồ sơ khác.
- Chỉ thu lượng dữ liệu cần cho thuật toán; giới hạn thời gian giữ ảnh/âm thanh gốc.
- Cẩn trọng với dịch vụ SDK bên thứ ba vì nó có thể thu telemetry, ảnh gốc hoặc đặc trưng ngoài dự kiến.
- Đánh giá khả năng sử dụng cho người khuyết tật, trẻ em, người lớn tuổi, các điều kiện môi trường và thiết bị khác nhau.

### 10.2. Khi đối sánh và sử dụng

Kết quả match cần được dùng cho hành động có phạm vi rõ. Không tự động biến một lần đối sánh thành quyền truy cập mọi dữ liệu sức khỏe. Nên kết hợp với:

- Danh tính tài khoản đã xác thực, trạng thái phiên và chính sách truy cập.
- Giới hạn số lần thử, kiểm soát đoán mẫu và chống giả mạo phù hợp.
- Cơ chế xử lý trường hợp hệ thống từ chối nhầm.
- Audit metadata cho quyết định nhạy cảm, không ghi ảnh/giọng nói/template vào nhật ký.
- Xác thực bổ sung khi thao tác có rủi ro cao, tùy kiến trúc và mức độ bảo đảm.

### 10.3. Khi hủy đăng ký

**Disable** tính năng không đồng nghĩa **xóa** template và bản sao. Quy trình hủy đăng ký cần xác định:

1. Template đang ở thiết bị, server, SDK, cloud backup hay hệ thống nhà cung cấp?
2. Có ảnh/âm thanh gốc, đặc trưng trung gian hoặc dữ liệu huấn luyện còn lưu?
3. Các khóa, token hoặc kết quả đối sánh liên kết có cần thu hồi/giới hạn?
4. Có backup/replica chưa xóa ngay được? Lộ trình xử lý theo chính sách là gì?
5. Có bản sao xuất cho đối tác hoặc hệ thống nghiên cứu phải xử lý không?
6. Có bằng chứng hoàn tất xóa và kiểm soát truy cập còn lại không?

Một template có thể đã được chuyển thành cấu trúc chỉ phù hợp thuật toán, nhưng điều đó **không tự chứng minh** nó không thể liên kết tới cá nhân hoặc không thể bị lạm dụng.

## 11. Bảo mật kỹ thuật phù hợp với độ nhạy

### 11.1. Những lớp kiểm soát quan trọng

| Lớp | Biện pháp | Mục tiêu |
| --- | --- | --- |
| **Thiết bị/ứng dụng** | Quyền cảm biến tối thiểu, chống thu ngầm, lưu cục bộ khi phù hợp, xóa buffer tạm | Giảm phơi bày dữ liệu gốc |
| **Kênh truyền** | HTTPS/TLS, xác thực endpoint, kiểm cấu hình, tránh URL chứa dữ liệu nhạy cảm | Giảm nguy cơ nghe lén hoặc gửi nhầm |
| **Dịch vụ xử lý** | IAM, phân quyền theo đối tượng và mục đích, giới hạn export, tách môi trường | Ngăn truy cập vượt nhiệm vụ |
| **Lưu trữ** | Mã hóa, quản lý khóa, phân vùng tenant, sao lưu có kiểm soát | Giảm tác động sự cố |
| **Template sinh trắc** | Hạn chế truy cập và export, tách mục đích, bảo vệ phù hợp | Hạn chế khả năng tái sử dụng hoặc liên kết |
| **Log/giám sát** | Audit metadata tối thiểu, không log mẫu hoặc dữ liệu y tế | Tránh kho nhạy cảm thứ hai |
| **Phân tích/AI** | Dữ liệu giảm định danh, kiểm soát tập dữ liệu, mục đích, phiên bản mô hình | Ngăn sử dụng thứ cấp và rò rỉ qua đầu ra |
| **Quản trị** | Phê duyệt truy cập đặc quyền, kiểm toán, diễn tập sự cố, quy trình quyền | Tạo trách nhiệm giải trình |

**Mã hóa rất cần thiết nhưng không phải bảo đảm đủ.** Nếu ứng dụng hoặc nhân viên có quyền giải mã ngoài phạm vi cần thiết, dữ liệu vẫn bị lộ. Nếu template bị lạm dụng, chỉ xoay khóa mã hóa không giải quyết mọi rủi ro lâu dài gắn với đặc điểm sinh trắc.

### 11.2. Phân tách quyền

Một hệ thống y tế có thể có:

- **Bệnh nhân/người dùng:** xem và quản lý thông tin của chính mình theo quyền và điều kiện áp dụng.
- **Nhân viên y tế được phân công:** xem những phần hồ sơ cần cho chăm sóc.
- **Nhân viên hỗ trợ kỹ thuật:** chẩn đoán hệ thống từ mã lỗi và metadata thay vì đọc hồ sơ gốc.
- **Nhóm bảo mật:** điều tra truy cập bằng audit log và quyền cấp riêng theo vụ việc.
- **Nhóm phân tích:** xem thống kê đã giảm độ hạt, không cần toàn bộ thông tin định danh.
- **Người đại diện hợp pháp:** quyền phải được xác minh theo quan hệ, phạm vi và bối cảnh, đặc biệt với trẻ em.

**Break-glass** (truy cập khẩn cấp) nếu được áp dụng phải có điều kiện sử dụng rõ, giải thích lý do, giới hạn thời gian, audit và kiểm tra hậu kiểm. Không nên tạo một tài khoản quản trị chung có thể đọc mọi hồ sơ không cần phê duyệt.

## 12. Sinh trắc học: sai số, công bằng và khả năng sử dụng

Một hệ thống đối sánh không có độ chính xác tuyệt đối. Các khái niệm thường gặp:

| Thuật ngữ | Ý nghĩa | Hậu quả cần xét |
| --- | --- | --- |
| **False Match / False Accept** | Hai mẫu khác người vẫn được hệ thống coi là khớp | Truy cập trái phép hoặc gắn nhầm hồ sơ |
| **False Non-Match / False Reject** | Mẫu đúng người nhưng hệ thống từ chối | Người dùng hợp lệ bị khóa hoặc không nhận được dịch vụ |
| **False Positive Identification** | Hệ thống nhận dạng nhầm một người trong tập tìm kiếm | Có thể dẫn đến quyết định sai với người khác |
| **Presentation attack** | Dùng ảnh, video, mẫu giả hoặc kỹ thuật khác để đánh lừa cảm biến | Vượt kiểm soát nhận dạng |
| **Liveness/PAD** | Kiểm tra dấu hiệu mẫu được trình bày bởi người thật hoặc chống dạng giả mạo cụ thể | Hữu ích nhưng không loại bỏ mọi cách tấn công |

Ngưỡng đối sánh ảnh hưởng đến sự cân bằng giữa từ chối nhầm và cho phép nhầm. Cần kiểm thử trong bối cảnh vận hành thực tế, xem xét người dùng và thiết bị đa dạng, điều kiện ánh sáng, tiếng ồn, độ tuổi, thay đổi cơ thể và khả năng tiếp cận.

**Không dùng một điểm similarity hoặc liveness làm bằng chứng duy nhất** cho mọi quyết định có hậu quả nghiêm trọng. Khi kết quả có thể ảnh hưởng đến chăm sóc sức khỏe hoặc quyền lợi của một người, cần quy trình xác minh lại, giải thích và hỗ trợ con người phù hợp.

## 13. Tối thiểu hóa dữ liệu trong API và microservices

### 13.1. Tránh response đầy đủ vì “tiện dùng”

Ví dụ một dịch vụ hiển thị **lịch hẹn khám** không nhất thiết được nhận trường chẩn đoán, đơn thuốc, ảnh mặt hoặc lịch sử điều trị.

~~~json
{
  "appointment_ref": "appt_84a",
  "start_time": "2026-12-05T09:00:00+07:00",
  "status": "confirmed",
  "display_label": "Lịch hẹn đã đặt"
}
~~~

Đây là một phản hồi mẫu **được giảm dữ liệu** cho màn hình xác nhận. Mã tham chiếu vẫn có thể liên kết với một người; mã này cần được phân quyền và không nên đưa vào đường dẫn công khai hoặc analytics bên thứ ba khi không cần.

### 13.2. Phân loại trường và projection

| Service | Mục đích | Dữ liệu được phép xem xét |
| --- | --- | --- |
| Appointment service | Quản lý lịch hẹn | Thời gian, trạng thái, mã tham chiếu và thông tin tối thiểu để điều phối |
| Clinical service | Chăm sóc chuyên môn | Hồ sơ y tế cần thiết theo vai trò, nhiệm vụ và quy định |
| Notification service | Gửi nhắc lịch | Kênh nhận, nội dung đã giảm chi tiết, mốc thời gian |
| Analytics service | Đo lượng lịch hẹn | Thống kê tổng hợp, loại dịch vụ đã phân nhóm khi thích hợp |
| Identity service | Xác thực tài khoản | Danh tính, quyền truy cập, kết quả xác thực; không cần hồ sơ điều trị |
| Support service | Hỗ trợ sử dụng ứng dụng | Trạng thái yêu cầu, mã lỗi, metadata tối thiểu |

Không xem “cùng mạng nội bộ” hoặc “cùng tenant” là lý do cho phép mọi service đọc mọi trường. Gateway có thể xác thực, nhưng **service sở hữu dữ liệu** phải kiểm tra quyền theo người dùng, tài nguyên, mục đích và điều kiện áp dụng.

### 13.3. Dữ liệu trong event bus và queue

Một event như appointment_created chỉ nên mang thông tin **đủ cho subscriber được phép**. Không gửi toàn bộ bệnh án chỉ vì producer có sẵn record. Kiểm tra cả event log, DLQ, retry, replay và backup vì dữ liệu ở đây có thể tồn tại lâu hơn tác vụ ban đầu.

Khi người dùng có yêu cầu xóa hoặc thay đổi quyền hợp lệ, cần xem dữ liệu pending trong hàng đợi có thể bị replay và tạo lại bản sao đã xóa không. Thiết kế cơ chế xử lý phù hợp mục đích, retention và điều kiện xử lý.

## 14. Ghi nhật ký và giám sát truy cập dữ liệu nhạy cảm

Đối với dữ liệu sức khỏe và sinh trắc học, audit log cần trả lời **ai đã truy cập loại dữ liệu nào, cho mục đích gì, bằng quyền gì, khi nào, kết quả ra sao**. Nhưng chính log cũng có thể trở thành kho dữ liệu nhạy cảm.

Ví dụ bản ghi tối thiểu:

~~~json
{
  "event_type": "sensitive_data.access",
  "event_id": "evt_a73",
  "time_utc": "2026-11-30T03:40:00Z",
  "principal_ref": "staff_pseudo_52",
  "subject_ref": "patient_token_19",
  "tenant_ref": "clinic_08",
  "data_category": "health_measurement",
  "action": "read",
  "purpose_code": "CARE_DELIVERY",
  "policy_version": 3,
  "decision": "ALLOW",
  "outcome": "COMPLETED",
  "case_ref": "case_72b"
}
~~~

**Không ghi** giá trị xét nghiệm, chẩn đoán, giọng nói, ảnh mặt, template, mật khẩu, token, toàn bộ request body hoặc nội dung hội thoại vào audit log mặc định.

Những tín hiệu nên theo dõi:

- Tài khoản xem quá nhiều hồ sơ không thuộc ca phụ trách.
- Export hàng loạt hoặc truy cập dữ liệu của trẻ em ngoài quy trình.
- Dịch vụ không được phép gọi API trả dữ liệu sức khỏe.
- Lần đối sánh sinh trắc thất bại liên tục, thao tác nâng quyền bất thường.
- Thay đổi chính sách chia sẻ, mục đích, retention hoặc cấu hình SDK.
- Truy cập dữ liệu qua công cụ quản trị, backup hoặc endpoint nội bộ không ghi log.
- Luồng sự kiện sang hệ thống analytics hoặc bên thứ ba xuất hiện trường nhạy cảm ngoài danh mục.

Chỉ số cảnh báo nên dùng mã tham chiếu, loại sự kiện và số lượng; dữ liệu chi tiết phục vụ điều tra phải có truy cập hạn chế. **Không có log không đồng nghĩa không có truy cập** nếu chưa xác nhận tất cả đường đi đều được ghi nhận.

## 15. Chia sẻ dữ liệu với bên thứ ba

Các bên có thể gồm cơ sở y tế, phòng xét nghiệm, hệ thống bảo hiểm, nhà cung cấp cloud, SDK thiết bị, công cụ video/AI và nền tảng phân tích. Không thể coi mọi bên nhận là tương đương.

### 15.1. Bảng kiểm trước khi chia sẻ

| Câu hỏi | Nội dung cần xác minh |
| --- | --- |
| **Mục đích** | Bên nhận cần dữ liệu để cung cấp dịch vụ gì, có dùng tiếp cho mục đích khác không? |
| **Danh mục** | Cần raw mẫu, template, kết quả match hay chỉ một cờ xác thực? |
| **Người nhận** | Tổ chức, nhóm người, subprocessor và quyền kỹ thuật cụ thể? |
| **Điều kiện xử lý** | Thỏa thuận, thông báo, quyền người dùng, điều kiện pháp lý và các yêu cầu bổ sung? |
| **Vị trí xử lý** | Dữ liệu có được chuyển sang khu vực pháp lý hoặc hệ thống khác không? |
| **Bảo mật** | Mã hóa, danh tính dịch vụ, phân quyền, quản lý khóa, audit và ứng phó sự cố? |
| **Lưu giữ/xóa** | Thời hạn, bản sao, quyền thu hồi, quy trình trả/xóa dữ liệu khi kết thúc? |
| **Trẻ em** | Quyền đại diện, điều kiện tham gia, hạn chế theo dõi/phân tích và quyền của trẻ được thực thi ra sao? |
| **AI/ML** | Có đào tạo mô hình, tinh chỉnh, đánh giá, lưu embedding hoặc dùng dữ liệu cho sản phẩm khác không? |

Trường hợp một vendor nói “chúng tôi mã hóa dữ liệu”, vẫn phải hỏi họ **có quyền giải mã, truy cập hoặc tái sử dụng dữ liệu không**, việc dùng subprocessor ra sao và dữ liệu có được xóa khi hết hợp đồng không.

### 15.2. Nghiên cứu và mục đích thứ cấp

Nghiên cứu có thể mang lại giá trị xã hội, nhưng cần đánh giá riêng phương án dữ liệu tối thiểu, tính hợp lệ của mục đích, rủi ro tái nhận dạng, quyền người tham gia, sự cần thiết của dữ liệu trẻ em và điều kiện tiếp cận. “Dùng cho nghiên cứu” không tự cho phép chia sẻ mọi bệnh án hoặc video nhận dạng thô.

## 16. AI/ML sử dụng dữ liệu sức khỏe và sinh trắc học

AI có thể dùng hình ảnh y tế, đặc trưng khuôn mặt/giọng nói hoặc lịch sử sức khỏe để hỗ trợ tác vụ. Rủi ro bao gồm:

1. **Dữ liệu huấn luyện không có nguồn gốc/điều kiện xử lý rõ ràng.**
2. **Thay đổi mục đích:** dữ liệu thu để chăm sóc/xác thực bị dùng để phát triển mô hình khác.
3. **Tái nhận dạng:** embedding hoặc tập dẫn xuất cho phép liên kết đến người cụ thể.
4. **Rò rỉ qua đầu ra:** mô hình ghi nhớ và trả lại thông tin hiếm hoặc chi tiết nhạy cảm.
5. **Sai lệch và thiên lệch:** hiệu suất khác nhau giữa nhóm người dùng hoặc độ tuổi.
6. **Khó thực thi quyền xóa:** dữ liệu có thể tồn tại trong tập train, bản sao, cache, checkpoint hoặc ảnh hưởng tới mô hình.
7. **Thiếu khả năng giải thích:** suy luận có thể ảnh hưởng quyết định sức khỏe hoặc nhận dạng mà không có đánh giá/giám sát phù hợp.

Nếu dự kiến dùng dữ liệu cho mô hình, cần kiểm kê rõ **data lineage**, mục đích huấn luyện, quyền truy cập, phiên bản tập dữ liệu, mô hình, tiêu chí đánh giá, phương thức giảm dữ liệu, giữ/xóa và cách xử lý yêu cầu quyền riêng tư. Việc xóa bản ghi trong kho dữ liệu **không chứng minh** rằng ảnh hưởng của nó đã được loại khỏi mô hình; cần đánh giá khả năng khắc phục phù hợp với kiến trúc và nghĩa vụ áp dụng.

### 16.1. Tránh suy luận ngoài mục đích

Một hệ thống có video để hướng dẫn vật lý trị liệu không mặc định nên dùng video để suy luận cảm xúc, danh tính hay các đặc điểm sức khỏe khác. Cần đánh giá riêng **tính cần thiết, chất lượng phép suy luận, nguy cơ sai và quyền quyết định của người dùng**.

Đặc biệt với trẻ em, việc gắn nhãn cảm xúc, năng lực hoặc nguy cơ sức khỏe từ hình ảnh/giọng nói có thể dẫn tới hậu quả lâu dài nếu kết quả không chính xác hoặc được dùng sai bối cảnh.

## 17. Lưu giữ và thực thi quyền của chủ thể dữ liệu

### 17.1. Phân biệt dữ liệu gốc, dữ liệu trung gian và dẫn xuất

Hồ sơ xử lý cần nhận diện:

| Loại dữ liệu | Ví dụ | Cần kiểm soát |
| --- | --- | --- |
| **Raw data** | File ảnh mặt, ghi âm, chỉ số sinh học | Giới hạn lưu giữ, không để trong debug/telemetry |
| **Processed data** | Template, đặc trưng, báo cáo xét nghiệm đã xử lý | Mục đích, quyền, khả năng liên kết và xóa |
| **Inference/derived** | Điểm nguy cơ, nhóm dự đoán, embedding | Độ chính xác, nguồn gốc, mục đích sử dụng |
| **Metadata** | Thời điểm, người truy cập, ID tài nguyên | Có thể là dữ liệu cá nhân và tiết lộ bối cảnh |
| **Copy/backup** | Replica, cache, queue, exported file | Đồng bộ retention và xử lý yêu cầu hợp lệ |
| **Audit evidence** | Mã yêu cầu, trạng thái xử lý, ai thực hiện | Chỉ giữ bằng chứng cần thiết, không sao chép hồ sơ gốc |

### 17.2. Các yêu cầu thường gặp

- **Truy cập:** xác minh danh tính và cung cấp thông tin/dữ liệu trong phạm vi quyền; tránh để người yêu cầu xem được hồ sơ người khác.
- **Chỉnh sửa:** có cơ chế sửa dữ liệu khai báo sai, bổ sung thông tin hoặc xử lý khi có bất đồng chuyên môn theo chính sách; lưu lịch sử phù hợp khi cần.
- **Xóa hoặc hạn chế xử lý:** xác định dữ liệu cần xử lý, hệ thống nguồn/đích, nghĩa vụ giữ hồ sơ và tình trạng xử lý ở đối tác.
- **Rút đồng ý/phản đối khi áp dụng:** cập nhật quyền xử lý trong tương lai, xem xét dữ liệu đã thu trước và hệ quả hợp lệ.
- **Thay đổi quyền đại diện:** xác minh phạm vi xem và quản lý dữ liệu trẻ em khi quan hệ hoặc tư cách pháp lý thay đổi.

**Không có một mốc lưu giữ chung cho mọi loại dữ liệu sức khỏe hoặc sinh trắc học.** Thời hạn phụ thuộc mục đích, nghĩa vụ chuyên ngành, hợp đồng, nhu cầu an toàn, quyền chủ thể và quy định áp dụng. Một sản phẩm không nên lấy lịch retention dành cho hồ sơ y tế áp đặt lên ảnh sinh trắc phục vụ đăng nhập nếu ảnh đó không cần giữ.

### 17.3. Xóa bằng mật mã không luôn xóa hoàn toàn

**Cryptographic erasure** có thể hữu ích nếu từng phạm vi dữ liệu được mã hóa bằng khóa thích hợp và thực sự loại bỏ được khả năng giải mã sau hủy khóa. Tuy nhiên, nó không giải quyết plaintext đã xuất, cache, bản sao nhà cung cấp hoặc mô hình đã dùng dữ liệu. Nếu dùng chung khóa cho nhiều người, hủy khóa có thể gây mất dữ liệu ngoài phạm vi yêu cầu.

Cần lập kế hoạch xóa từ **thiết kế kiến trúc**, không chờ đến khi nhận yêu cầu mới phát hiện không biết mẫu nằm ở đâu.

## 18. Ví dụ thiết kế: xác thực vào cổng hồ sơ sức khỏe cho trẻ em

### 18.1. Đề xuất ban đầu

Một ứng dụng quản lý lịch tiêm và kết quả thăm khám cho trẻ muốn triển khai **quét khuôn mặt trên điện thoại** để người chăm sóc mở hồ sơ nhanh. Nhà cung cấp đề xuất lưu ảnh mặt trên server và dùng mẫu đó để nhận dạng giữa các dịch vụ.

Vấn đề cần giải quyết thực chất là **xác thực người truy cập tài khoản** và **xác minh họ có quyền xem hồ sơ cụ thể**, không phải nhất thiết tạo cơ sở dữ liệu nhận dạng khuôn mặt của trẻ.

### 18.2. Đánh giá theo Privacy by Design

| Quyết định | Thiết kế đề xuất |
| --- | --- |
| Ai được xác thực? | Người chăm sóc hoặc người dùng có quyền; không yêu cầu trẻ cung cấp mẫu mặt chỉ để mở hồ sơ |
| Cách xác thực | Ưu tiên xác thực tài khoản/khoá bảo mật hoặc cơ chế sinh trắc tại thiết bị của hệ điều hành nếu phù hợp |
| Kiểm tra quyền | Server xác minh quan hệ đại diện và quyền xem từng hồ sơ; việc mở khóa điện thoại không đồng nghĩa được xem mọi trẻ |
| Dữ liệu đưa lên server | Kết quả xác thực phù hợp và phiên đã bảo vệ; không cần ảnh mặt/template riêng nếu mục tiêu được đáp ứng |
| Ghi log | Chỉ mã tham chiếu actor, action, hồ sơ, quyết định cho phép/từ chối, thời điểm |
| Trẻ em | Giao diện và thông báo dễ hiểu; xem xét quyền của trẻ, người đại diện và thay đổi theo thời gian |
| Chia sẻ | Không gửi dữ liệu sinh trắc hoặc hồ sơ sức khỏe cho analytics/quảng cáo nếu không có mục đích và điều kiện phù hợp |
| Phương án khác | Mật khẩu/khóa bảo mật, PIN hoặc hỗ trợ phục hồi tài khoản theo mức rủi ro |
| Vòng đời | Hủy phiên/quyền đăng nhập, cập nhật quan hệ đại diện, xử lý yêu cầu xóa và lưu giữ hồ sơ theo quy định |

Thiết kế này giảm việc thu mẫu sinh trắc tập trung nhưng vẫn phải thử khả năng chống chiếm tài khoản, xác thực trên thiết bị, kiểm tra truy cập chéo hồ sơ và quyền đại diện. Nếu thiết bị chia sẻ cho nhiều người, một lần xác thực thiết bị có thể không đủ chứng minh người đang dùng là người đại diện được quyền xem.

### 18.3. Lưu đồ kiểm tra quyền

~~~mermaid
flowchart TD
    A["Người chăm sóc yêu cầu xem hồ sơ trẻ"] --> B["Xác thực tài khoản, phiên và thiết bị"]
    B --> C{"Danh tính đã được xác thực hợp lệ?"}
    C -->|"Không"| D["Từ chối, hướng dẫn phương án thay thế"]
    C -->|"Có"| E["Kiểm tra quan hệ đại diện và quyền trên hồ sơ"]
    E --> F{"Có quyền xem dữ liệu được yêu cầu?"}
    F -->|"Không"| G["Từ chối + audit metadata"]
    F -->|"Có"| H["Trả đúng các trường cần thiết"]
    H --> I["Audit metadata tối thiểu"]
~~~

### 18.4. Kiểm thử điển hình

1. Người chăm sóc A có quyền xem hồ sơ trẻ X nhưng không được xem trẻ Y.
2. Người chăm sóc bị thu hồi quyền đại diện thì không còn truy cập qua session/cache cũ.
3. Thiết bị không hỗ trợ sinh trắc vẫn có đường đăng nhập hợp lệ theo chính sách.
4. SDK và request thực tế không gửi ảnh mặt hoặc template tới server.
5. Log, analytics và lỗi API không chứa dữ liệu bệnh án hay kết quả nhận dạng.
6. Export dữ liệu và chia sẻ cho nhân viên y tế yêu cầu quyền, mục đích và audit riêng.
7. Xóa hoặc hạn chế xử lý hợp lệ được truyền tới bản sao, trong khi hồ sơ phải giữ theo nghĩa vụ áp dụng được quản lý rõ.

## 19. Ví dụ thứ hai: nghiên cứu chỉ số đeo tay tại trường học

Một trường học muốn dùng thiết bị đeo tay thu nhịp tim và chất lượng giấc ngủ của học sinh để tìm hiểu mức độ căng thẳng học tập. Không nên bắt đầu bằng lựa chọn SDK, mà cần trả lời:

- Câu hỏi nghiên cứu cụ thể là gì và việc đo thông tin sức khỏe cá nhân có thật sự cần thiết?
- Có thể dùng khảo sát ít nhạy cảm, thống kê tổng hợp hoặc chương trình tự nguyện thay thế không?
- Ai có quyền quyết định tham gia, từ chối, rời nghiên cứu theo độ tuổi và quy định áp dụng?
- Có nguy cơ giáo viên, bạn học hoặc người khác suy ra tình trạng sức khỏe của từng trẻ không?
- Thiết bị có truyền vị trí, định danh bền vững, dữ liệu thô hoặc tín hiệu ngoài mục đích không?
- Ai nhận dữ liệu, trong bao lâu, có dùng dữ liệu cho đánh giá học tập hoặc tiếp thị không?
- Kết luận nghiên cứu có nguy cơ sai hoặc gây kỳ thị không; biện pháp giảm thiểu là gì?

**Phương án giảm dữ liệu:** nếu mục tiêu chỉ là quan sát xu hướng ở cấp nhóm, có thể dùng số đo được tổng hợp theo khoảng thời gian, loại bỏ danh tính khi không cần, áp dụng giới hạn nhóm nhỏ và kiểm soát truy cập. Nhưng dữ liệu “tổng hợp” từ một lớp chỉ có vài học sinh vẫn có thể dẫn tới suy luận danh tính. Cần kiểm tra khả năng tái nhận dạng trong bối cảnh thực tế.

## 20. Rủi ro và lỗi thường gặp

| Sai lầm | Vì sao có hại | Cách khắc phục |
| --- | --- | --- |
| Thu toàn bộ cảm biến rồi mới xác định mục đích | Tạo nhiều dữ liệu sức khỏe không cần thiết và khó kiểm soát | Xác định mục đích, chọn trường và độ hạt trước |
| Coi template hoặc embedding là ẩn danh tuyệt đối | Có thể bị liên kết hoặc tái nhận dạng | Phân loại lại theo khả năng liên kết, tách quyền và hạn chế sử dụng |
| Dùng khuôn mặt trẻ để thay thao tác đăng nhập đơn giản | Tạo rủi ro sinh trắc học không tương xứng | Ưu tiên xác thực ít dữ liệu và có phương án thay thế |
| Trộn dữ liệu chăm sóc với quảng cáo/analytics | Mở rộng mục đích và chia sẻ ngoài mong đợi | Tách kho/mục đích, purpose gate, kiểm tra bên nhận |
| Ghi raw request hoặc chẩn đoán vào log | Log trở thành kho dữ liệu nhạy cảm thứ hai | Schema audit tối thiểu, chặn payload và secret |
| Chỉ dựa vào mã hóa | Ứng dụng có quyền vẫn có thể giải mã quá rộng | RBAC/ABAC, kiểm tra resource, tenant và mục đích |
| Lưu ảnh mặt vĩnh viễn dù chỉ cần đối sánh | Tăng nguy cơ lộ và tái sử dụng mẫu | Đánh giá xử lý tại thiết bị, xóa raw sample sớm khi phù hợp |
| Cho người đại diện quyền vĩnh viễn | Quyền truy cập có thể thay đổi theo quan hệ và độ tuổi | Quản lý tư cách đại diện và rà soát định kỳ |
| Cho rằng liveness chắc chắn chặn mọi giả mạo | Mối đe dọa và chất lượng kiểm tra thay đổi | Kiểm thử theo kịch bản, có lớp kiểm soát và phương án phục hồi |
| Dùng mô hình AI cho mục đích mới không đánh giá | Rủi ro suy luận, thiên lệch, huấn luyện ngoài phạm vi | Đánh giá tác động, nguồn dữ liệu, quyền và mục đích cụ thể |
| Chỉ xóa bản ghi ở database chính | Có thể còn template, cache, backup, export, model | Lập data lineage và thực thi xóa xuyên hệ thống |
| Từ chối dịch vụ khi người dùng không dùng sinh trắc | Ảnh hưởng khả năng tiếp cận, quyền lựa chọn | Cung cấp phương án thay thế tương xứng khi phù hợp |
| Giả định một độ tuổi đồng ý áp dụng toàn cầu | Có thể sai nghĩa vụ theo quốc gia và dịch vụ | Xác định tiêu chí tuổi/đại diện theo luật và bối cảnh cụ thể |

## 21. Đánh giá tác động quyền riêng tư trước triển khai

Dữ liệu sức khỏe, sinh trắc và dữ liệu trẻ em thường làm tăng mức độ cần xem xét rủi ro. Việc **có bắt buộc thực hiện đánh giá tác động quyền riêng tư (DPIA/PIA) theo hình thức nào** phụ thuộc quy định áp dụng và đặc điểm xử lý. Kể cả khi không có nghĩa vụ hình thức cụ thể, đánh giá nội bộ vẫn hữu ích.

Hồ sơ đánh giá có thể gồm:

1. **Hoạt động và mục đích:** nhu cầu, người dùng, trường dữ liệu, mô hình xử lý.
2. **Nhóm đối tượng:** người lớn, trẻ em, người có nhu cầu đặc biệt, người đại diện.
3. **Luồng dữ liệu:** nguồn, SDK, thiết bị, API, database, microservices, backup, log, bên nhận.
4. **Sự cần thiết và tương xứng:** vì sao dữ liệu nhạy cảm cần thiết và lựa chọn ít dữ liệu hơn có khả thi không.
5. **Điều kiện xử lý và minh bạch:** thông báo, quyền, lựa chọn, sự tham gia của người đại diện khi cần.
6. **Khả năng thiệt hại:** rò rỉ, theo dõi, sử dụng sai mục đích, nhận dạng nhầm, thiên lệch, thiếu khả năng truy cập dịch vụ.
7. **Biện pháp giảm thiểu:** minimization, phân quyền, xử lý cục bộ, retention, xóa, giải trình, kiểm thử và giám sát.
8. **Rủi ro còn lại:** mức độ chấp nhận, người quyết định, biện pháp bổ sung và kế hoạch xem xét lại.
9. **Thay đổi đáng kể:** cập nhật khi thêm nhà cung cấp, mục đích mới, dữ liệu mới, mô hình AI hoặc nhận dạng 1:N.

Đánh giá không chỉ liệt kê rằng “dữ liệu đã mã hóa”; cần mô tả **ai có thể truy cập, mức độ chính xác, dữ liệu có thể suy ra gì và hậu quả cho chủ thể dữ liệu**.

## 22. Danh sách kiểm tra triển khai

- [ ] Mỗi nhóm dữ liệu sức khỏe/sinh trắc đã có mục đích và chủ sở hữu rõ ràng.
- [ ] Đã đánh giá lựa chọn ít xâm lấn hơn và chỉ thu trường, độ chính xác, thời lượng cần thiết.
- [ ] Đã xác định dữ liệu gốc, template, dữ liệu suy luận, log và các bản sao có thể liên kết đến cá nhân.
- [ ] Có hồ sơ điều kiện xử lý, thông báo minh bạch, quyền và lựa chọn theo quy định áp dụng.
- [ ] Trẻ em/người đại diện được xác minh quyền và có thông báo phù hợp; không cố định giả định một ngưỡng tuổi chung.
- [ ] Sinh trắc học được kiểm tra mục đích xác thực/nhận dạng, phạm vi lưu trữ và phương án thay thế.
- [ ] Hệ thống có kiểm soát quyền theo actor, hành động, hồ sơ, tenant, mục đích và trạng thái điều kiện xử lý.
- [ ] SDK, API, event, queue, backup, analytics, AI và bên thứ ba không nhận dữ liệu ngoài nhu cầu.
- [ ] Có mã hóa khi truyền/lưu, quản trị khóa, phân tách quyền, kiểm soát export và thử khôi phục.
- [ ] Audit log chỉ chứa metadata cần thiết; không ghi bệnh án, ảnh mặt, template hoặc bí mật.
- [ ] Có quy trình lưu giữ và xử lý xóa/hủy đăng ký ở mọi nơi dữ liệu tồn tại, cùng ngoại lệ hợp lệ.
- [ ] Quyền xem, sửa, xóa, hạn chế hoặc thay đổi lựa chọn có đường xử lý thực tế.
- [ ] Kiểm thử lỗi sinh trắc, giả mạo, từ chối nhầm, truy cập chéo tài khoản/tenant và accessibility.
- [ ] Có quy trình ứng phó lộ dữ liệu, bên nhận, bản sao, rủi ro và nghĩa vụ thông báo theo quy định áp dụng.
- [ ] Đã đánh giá tác động quyền riêng tư với thay đổi có rủi ro hoặc khi quy định yêu cầu.

## 23. Câu hỏi tự kiểm tra và bài tập

**Câu hỏi 1.** Một ứng dụng hiển thị nhịp tim hàng ngày muốn lưu vị trí GPS từng phút để “có thể phân tích sau”. Điều gì cần chứng minh trước khi cho phép thu thập dữ liệu này?

*Gợi ý:* mục đích cụ thể, mức độ cần thiết, phương án ít dữ liệu hơn, thời hạn, người nhận và khả năng suy luận lịch sinh hoạt.

**Câu hỏi 2.** Nếu nhà cung cấp chuyển ảnh mặt thành template rồi xóa ảnh gốc, có thể coi template chắc chắn là dữ liệu ẩn danh không?

*Gợi ý:* mục đích nhận dạng, khả năng đối sánh, liên kết, nguồn gốc dữ liệu và nguy cơ lộ lâu dài.

**Câu hỏi 3.** Một hệ thống trường học yêu cầu mọi trẻ xác thực khuôn mặt để nhận tài liệu học tập, không có phương án khác. Rủi ro quyền riêng tư và khả năng tiếp cận là gì?

*Gợi ý:* tính cần thiết, quyền đại diện, lựa chọn, sai lệch, kỳ thị, thời hạn, khả năng dùng tài liệu khi hệ thống lỗi.

**Câu hỏi 4.** Tại sao thu hồi quyền của một người chăm sóc ở giao diện chưa đủ ngăn họ xem hồ sơ trẻ?

*Gợi ý:* session, API, cache, phân quyền theo hồ sơ, quyền được đồng bộ sang hệ thống khác.

**Câu hỏi 5.** Khi xóa raw dữ liệu sức khỏe trong database, điều gì vẫn có thể còn trong model AI, backup, event bus hoặc analytics?

*Gợi ý:* dữ liệu dẫn xuất, dữ liệu huấn luyện, bản sao, khả năng tái nhận dạng, lịch lưu giữ và nghĩa vụ xử lý.

### Bài tập ứng dụng: thiết kế ứng dụng chăm sóc sức khỏe có xác thực sinh trắc

Một ứng dụng gia đình cho phép người chăm sóc xem lịch tiêm, đơn thuốc, lịch hẹn của trẻ; đề xuất lưu ảnh khuôn mặt của cả người chăm sóc lẫn trẻ để đăng nhập nhanh, gửi sự kiện khám bệnh tới công cụ analytics và lưu toàn bộ lịch sử vô thời hạn.

Hãy:

1. Liệt kê nhóm dữ liệu trực tiếp, suy luận, sinh trắc, dữ liệu trẻ em và metadata phát sinh.
2. Viết mục đích cho từng nhóm; loại trường không cần và giải thích phương án ít dữ liệu hơn.
3. Thiết kế kiến trúc xác thực ưu tiên dữ liệu cục bộ, phân quyền người đại diện và phương án thay thế.
4. Xác định ai được xem lịch hẹn, đơn thuốc, chỉ số và audit metadata; kiểm tra truy cập chéo hồ sơ.
5. Vẽ data flow giữa mobile app, API, identity, clinical service, analytics, backup và đối tác.
6. Đề xuất event analytics chỉ có chỉ số tối thiểu và cơ chế chặn truyền dữ liệu sức khỏe ngoài mục đích.
7. Mô tả retention và xử lý hủy đăng ký sinh trắc, yêu cầu xóa hợp lệ, thay đổi quyền đại diện và các bản sao.
8. Xây ít nhất sáu kiểm thử thực tế gồm quyền theo hồ sơ, lỗi sinh trắc, thiết bị không hỗ trợ, SDK gửi dữ liệu, export và xóa xuyên hệ thống.
9. Xác định khi nào cần đánh giá tác động quyền riêng tư và người chịu trách nhiệm phê duyệt.

**Tiêu chí hoàn thành:** giải pháp trả lời được vì sao dữ liệu nhạy cảm cần thiết, giảm được dữ liệu thu và chia sẻ, tôn trọng đặc điểm của trẻ em, phân quyền đúng và có bằng chứng kỹ thuật cho lưu giữ/xóa.

## 24. Kết luận

Dữ liệu sức khỏe và sinh trắc học có thể phục vụ chăm sóc, xác thực và nhiều chức năng hữu ích, nhưng cũng có thể làm lộ tình trạng cá nhân, tạo danh tính theo dõi lâu dài hoặc dẫn đến quyết định sai. Với trẻ em, tác động đó có thể tiếp tục trong nhiều năm.

Thiết kế đáp ứng **Privacy by Design** bắt đầu từ mục đích và sự cần thiết, ưu tiên phương án ít dữ liệu, giới hạn xử lý ở đúng nơi, phân quyền theo bối cảnh, bảo vệ vòng đời dữ liệu và chủ động chuẩn bị cho thay đổi quyền, thu hồi, xóa và sự cố. Mục tiêu không chỉ là bảo vệ một database, mà là bảo vệ **con người gắn với dữ liệu** trong mọi hoạt động xử lý.

