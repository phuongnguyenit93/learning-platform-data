# Dữ liệu của trẻ em

Một ứng dụng học tập có thể cần biết lớp học, tiến độ làm bài và thông tin liên hệ của người đại diện để hỗ trợ trẻ. Nhưng nếu ứng dụng thu thập thêm vị trí chính xác, danh bạ, ảnh khuôn mặt, lịch sử duyệt web và chia sẻ hành vi học tập với nhiều công ty quảng cáo, mức độ rủi ro quyền riêng tư tăng lên đáng kể. Trẻ em thường khó nhận biết hết hậu quả lâu dài của việc chia sẻ dữ liệu, khó tự bảo vệ trước thiết kế gây áp lực và có thể phải sống với dấu vết số được tạo ra từ rất sớm.

Trong chương **Trẻ em và dữ liệu nhạy cảm** thuộc học phần **Bảo vệ dữ liệu và quyền riêng tư** (`SECURITY_DATA_PROTECTION_PRIVACY`), bài này tập trung vào cách xử lý **dữ liệu cá nhân của trẻ em trong toàn bộ vòng đời**: xác định mục đích, giảm thu thập, thông báo minh bạch phù hợp độ tuổi, bảo vệ quyền của trẻ và người đại diện, giới hạn sử dụng/chia sẻ, lưu giữ, xóa và đánh giá tác động. Tư duy cốt lõi là **Privacy by Design** và lợi ích tốt nhất của trẻ.

Sau khi học, bạn có thể:

1. Nhận diện dữ liệu của trẻ em, kể cả dữ liệu suy luận và dấu vết hành vi không có tên thật.
2. Phân tích rủi ro khác biệt giữa sản phẩm dành cho trẻ em và sản phẩm dành cho người lớn.
3. Thiết kế cách thông báo, xác định điều kiện xử lý và quản lý sự tham gia của trẻ/người đại diện theo bối cảnh.
4. Xây dựng kiểm soát kỹ thuật và vận hành để thu thập ít, chia sẻ có giới hạn, lưu giữ đúng mục đích và đáp ứng yêu cầu về quyền.
5. Vận dụng danh sách kiểm tra cho một ứng dụng giáo dục hoặc dịch vụ có người dùng là trẻ em.

## 1. Dữ liệu của trẻ em là gì?

**Dữ liệu cá nhân của trẻ em** là thông tin liên quan đến một trẻ đã được xác định danh tính hoặc có thể được nhận dạng, trực tiếp hay gián tiếp, theo định nghĩa pháp luật áp dụng. Tùy khu vực pháp lý, phạm vi tuổi được coi là “trẻ em”, các mức tuổi để áp dụng sự đồng ý và cách xác định năng lực tham gia quyết định có thể khác nhau. **Không có một ngưỡng tuổi duy nhất áp dụng cho mọi quốc gia và mọi mục đích xử lý.** Hệ thống phải dựa trên chính sách pháp lý được phê duyệt tại những thị trường mình hoạt động.

Những nhóm dữ liệu cần xem xét bao gồm:

| Nhóm dữ liệu | Ví dụ minh họa | Vì sao cần chú ý |
|---|---|---|
| **Định danh và liên hệ** | Họ tên, ngày sinh, mã học sinh, email, tài khoản, thông tin người đại diện. | Có thể liên kết trẻ với trường, gia đình và các hoạt động hằng ngày. |
| **Hình ảnh và tiếng nói** | Ảnh lớp học, video, giọng đọc, ảnh hồ sơ; mẫu sinh trắc học nếu được tạo. | Dễ lan truyền, khó thu hồi; có thể tiết lộ danh tính hoặc đặc điểm nhạy cảm. |
| **Vị trí và sinh hoạt** | GPS, địa chỉ nhà/trường, tuyến đường, thời gian có mặt. | Có thể suy ra nơi ở, lịch trình hoặc vị trí thực tế của trẻ. |
| **Học tập và đánh giá** | Bài làm, điểm số, phản hồi giáo viên, lịch sử truy cập học liệu. | Có thể ảnh hưởng đến cách trẻ bị đánh giá hoặc phân loại. |
| **Sức khỏe và nhu cầu hỗ trợ** | Dị ứng, thông tin y tế, tình trạng cần hỗ trợ học tập. | Có thể gây kỳ thị hoặc tổn hại nếu bị tiết lộ hoặc suy luận sai. |
| **Hành vi số** | Lượt nhấp, thời lượng sử dụng, lượt xem nội dung, lịch sử tìm kiếm. | Cho phép xây dựng hồ sơ sở thích, thói quen và điểm dễ bị tác động. |
| **Định danh kỹ thuật** | Cookie, mã thiết bị, IP, push token, mã phiên, dữ liệu đo lường. | Dữ liệu có thể liên kết với một trẻ ngay cả khi không lưu họ tên. |
| **Dữ liệu suy luận** | Dự đoán trình độ, khả năng tập trung, cảm xúc hoặc nguy cơ bỏ học. | Có thể thiếu chính xác, gây nhãn dán kéo dài và quyết định bất lợi. |

**Phân biệt hai khía cạnh:** dữ liệu là *của trẻ em* vì liên quan đến trẻ, còn dữ liệu *nhạy cảm* là phân loại phụ thuộc nội dung và quy định áp dụng. Một tên hiển thị không nhất thiết là dữ liệu nhạy cảm theo định nghĩa pháp luật, nhưng khi gắn với vị trí, lịch học hoặc hồ sơ sức khỏe vẫn có thể gây rủi ro cao. Dữ liệu không có tên thật cũng không mặc nhiên là dữ liệu ẩn danh: mã thiết bị hoặc chuỗi sự kiện có thể giúp nhận dạng lại.

### Dữ liệu về trẻ đôi khi do người khác tạo ra

Trẻ có thể không tự nhập dữ liệu mà dữ liệu vẫn hình thành từ:

- Người đại diện tạo tài khoản, tải ảnh, ghi địa chỉ hoặc khai báo thông tin sức khỏe.
- Nhà trường nhập danh sách lớp, kết quả học tập, chuyên cần và nhận xét.
- Ứng dụng tự thu thập telemetry, chấm điểm, suy luận sở thích hoặc khả năng.
- Bạn bè chia sẻ hình ảnh, gắn thẻ hay đăng nội dung có trẻ xuất hiện.
- Đối tác công nghệ nhận dữ liệu qua SDK, analytics, quảng cáo hoặc dịch vụ lưu trữ.

Vì vậy, đánh giá quyền riêng tư không thể chỉ xem những trường nằm trên biểu mẫu đăng ký. Phải lập bản đồ **dữ liệu đến từ đâu, ai có thể đọc, dữ liệu đi đâu và được giữ đến khi nào**.

## 2. Vì sao cần mức bảo vệ phù hợp hơn?

Trẻ em có quyền riêng tư và quyền được bảo vệ dữ liệu cá nhân; mức độ hiểu biết, khả năng tự kiểm soát và tác động đến cuộc sống của trẻ có đặc điểm riêng. Các rủi ro tiêu biểu gồm:

1. **Khó hiểu điều kiện xử lý phức tạp:** trẻ có thể nhấn “Đồng ý” để vào trò chơi mà không hiểu quảng cáo theo hành vi, chia sẻ dữ liệu hoặc hậu quả lâu dài.
2. **Khó dự đoán rủi ro tương lai:** ảnh, điểm số và nhận xét từ tuổi nhỏ có thể bị tái sử dụng nhiều năm sau khi mục đích ban đầu không còn.
3. **Chênh lệch quyền lực:** ứng dụng, nhà trường, tổ chức hoặc người lớn có thể quyết định nhiều hoạt động xử lý mà trẻ khó từ chối thực tế.
4. **Rủi ro an toàn thân thể và tinh thần:** lộ vị trí, lịch trình, hình ảnh hoặc khả năng liên lạc trực tiếp có thể làm tăng nguy cơ quấy rối, bắt nạt hoặc xâm hại.
5. **Hồ sơ hóa và quyết định thiếu công bằng:** mô hình phân tích có thể gắn nhãn năng lực, cảm xúc hoặc hành vi mà trẻ khó kiểm chứng hoặc sửa.
6. **Tích lũy dấu vết số:** dữ liệu được thu qua nhiều dịch vụ, thiết bị và nền tảng, tạo điều kiện ghép thông tin ngoài dự kiến.

Không phải mọi hành động của phụ huynh/người đại diện đều mặc nhiên phù hợp lợi ích tốt nhất của trẻ trong mọi tình huống. Thiết kế cần có cơ chế xem xét **quyền, lợi ích và mức độ trưởng thành của trẻ**, đồng thời thực hiện nghĩa vụ của người có quyền đại diện theo pháp luật áp dụng. Đặc biệt, không nên cung cấp mặc định mọi thông tin riêng tư của trẻ cho bất cứ người lớn nào chỉ vì người đó biết một mã học sinh hay giữ một thiết bị.

### Các nguyên tắc thiết kế xuyên suốt

| Nguyên tắc | Áp dụng cho dịch vụ có trẻ em |
|---|---|
| **Mục đích xác định, cụ thể** | Nêu chính xác việc thu bài, hỗ trợ học tập, liên hệ khẩn cấp...; phân biệt với marketing và phân tích mở rộng. |
| **Giảm thiểu dữ liệu** | Mỗi trường phải chứng minh tính cần thiết; không yêu cầu ảnh, vị trí chính xác hay danh bạ nếu không phục vụ chức năng thiết yếu. |
| **Mặc định riêng tư cao** | Hồ sơ riêng tư, chia sẻ hạn chế, không tự động công khai hoặc định vị trẻ cho người khác. |
| **Minh bạch dễ hiểu** | Ngôn ngữ phù hợp lứa tuổi; giải thích cho người đại diện trong kênh riêng khi cần. |
| **An toàn và bảo mật** | Phân quyền theo vai trò và đối tượng; mã hóa, kiểm soát xuất dữ liệu, giảm tiết lộ trong log và thông báo. |
| **Trao quyền và kiểm soát** | Có cách xem, sửa, phản ánh, rút lựa chọn và đề nghị xóa khi phù hợp; không đặt trở ngại bất hợp lý. |
| **Lưu giữ giới hạn** | Có ngày/kịch bản kết thúc mục đích; không giữ hồ sơ “vô thời hạn để cải thiện thuật toán”. |
| **Trách nhiệm giải trình** | Có người sở hữu, bằng chứng phê duyệt, kiểm tra nhà cung cấp, đánh giá rủi ro và giám sát. |

## 3. Biết người dùng là trẻ em mà không thu thập thừa

Một sản phẩm đôi khi cần xác định người dùng có thuộc nhóm tuổi áp dụng cơ chế bảo vệ cụ thể hay không. Nhưng chính việc **xác minh độ tuổi** có thể tạo ra thu thập dữ liệu rất nhạy cảm nếu triển khai không cân nhắc.

### Chọn giải pháp theo mức rủi ro

- **Không cần biết ngày sinh chính xác:** chỉ lưu nhóm tuổi hoặc cờ chính sách đủ để điều chỉnh giao diện và quyền, nếu cách này đáp ứng yêu cầu.
- **Có cơ chế nhận biết độ tuổi phù hợp:** thiết kế bước xác định độ tuổi theo mức đảm bảo cần thiết, khả năng người dùng cung cấp thông tin sai và mức rủi ro của dịch vụ.
- **Cần xác minh người đại diện:** dùng quy trình đủ tin cậy cho tình huống, nhưng chỉ thu và lưu bằng chứng tối thiểu; hạn chế sao chụp giấy tờ khi không thực sự cần.
- **Không thể xác minh chắc chắn:** cân nhắc cung cấp chế độ an toàn hơn, giới hạn chức năng hoặc hướng tới quy trình đánh giá phù hợp thay vì lặng lẽ thu thập nhiều dữ liệu.

**Ví dụ:** trò chơi học từ vựng có thể chỉ cần áp dụng cấu hình bảo vệ trẻ dựa trên bối cảnh sản phẩm; việc yêu cầu mọi người dùng gửi ảnh giấy tờ tùy thân sẽ làm phát sinh rủi ro riêng tư mới. Ngược lại, một dịch vụ có nội dung, giao dịch hoặc tương tác với người lạ mang rủi ro cao có thể cần mức kiểm chứng mạnh hơn. Không có một cách xác minh độ tuổi phù hợp cho tất cả trường hợp.

Mọi trường dữ liệu để xác minh tuổi hoặc quan hệ đại diện cần có **mục đích, quyền truy cập, thời hạn lưu và quy trình xóa** riêng. Không tái sử dụng giấy tờ hoặc kết quả xác minh vào marketing, quảng cáo hoặc xây hồ sơ hành vi chỉ vì chúng đã có sẵn.

## 4. Xác định mục đích, điều kiện xử lý và sự tham gia của trẻ

Việc xử lý dữ liệu cá nhân của trẻ cần tuân thủ pháp luật áp dụng và chính sách tổ chức. Tùy khu vực và loại dữ liệu, yêu cầu có thể khác nhau về vai trò của **trẻ**, **cha mẹ/người giám hộ hoặc người đại diện hợp pháp**, điều kiện để xử lý, yêu cầu thông báo, xác minh sự đồng ý, ngoại lệ và quyền phản đối.

### Không nhầm những thao tác sau với nhau

- **Biết người dùng là trẻ:** giúp chọn chính sách bảo vệ; bản thân nó chưa cung cấp căn cứ cho mọi mục đích thu thập.
- **Người đại diện đồng ý hoặc cho phép một hoạt động:** chỉ có giá trị theo phạm vi, điều kiện và pháp luật áp dụng; không mở quyền vô hạn cho các xử lý khác.
- **Trẻ thể hiện sự đồng thuận hoặc mong muốn:** là yếu tố quan trọng theo độ tuổi, năng lực và quy định, nhưng không phải lúc nào cũng thay thế được vai trò người đại diện khi pháp luật yêu cầu.
- **Bật quyền ở hệ điều hành:** như vị trí, camera, micro hoặc thông báo, chỉ cho phép ứng dụng dùng tính năng ở cấp hệ điều hành; không tự chứng minh mục đích xử lý đã phù hợp.
- **Chấp nhận điều khoản dịch vụ:** không mặc nhiên cho phép tiếp thị, công khai hồ sơ hay chuyển dữ liệu cho mọi bên nhận.

### Quy trình xác định điều kiện xử lý

1. Ghi **mục đích cụ thể** cho từng luồng dữ liệu: học tập, chấm bài, bảo vệ an toàn, thông báo cho người đại diện, v.v.
2. Đánh giá **cơ sở và điều kiện xử lý** tại thị trường/đối tượng áp dụng, bao gồm sự tham gia của trẻ và người đại diện nếu được yêu cầu.
3. Chọn **phương án thu thập ít nhất** đáp ứng mục đích; rà soát liệu có thể dùng dữ liệu tổng hợp, giả danh hoặc xử lý trên thiết bị.
4. Giải thích bằng nội dung **phù hợp độ tuổi, dễ tiếp cận**, có kênh cho người đại diện tìm hiểu chi tiết.
5. Ghi nhận quyết định và phiên bản thông tin đã được cung cấp khi thật cần; giới hạn quyền xem bằng chứng.
6. Cung cấp khả năng **thay đổi lựa chọn, rút sự đồng ý nếu áp dụng và yêu cầu thực hiện quyền** mà không cố ý làm khó người dùng.
7. Khi mục đích hoặc bên nhận thay đổi, đánh giá lại điều kiện xử lý và cập nhật thông báo/kiểm soát trước khi triển khai.

**Lưu ý:** có những hoạt động bảo vệ an toàn, vận hành dịch vụ hoặc đáp ứng nghĩa vụ pháp lý được đánh giá theo điều kiện riêng. Không khái quát rằng “mọi hoạt động xử lý dữ liệu trẻ em đều chỉ được thực hiện khi có một ô đồng ý”; cũng không coi sự đồng ý là phương án hợp thức hóa mọi hoạt động có rủi ro cao.

### Không dùng thiết kế gây áp lực

Ví dụ về giao diện cần tránh là nút “Đồng ý chia sẻ vị trí với đối tác” được làm thật lớn, còn “Không chia sẻ” bị giấu sâu; hoặc buộc trẻ bật định vị chính xác mới có thể xem bài tập không liên quan vị trí. Khi cần xin lựa chọn thực chất, giao diện phải rõ ràng, dễ hiểu và không gây bất lợi không cần thiết cho lựa chọn bảo vệ riêng tư.

## 5. Thông báo minh bạch phù hợp với trẻ em

Thông báo quyền riêng tư cho người lớn dài nhiều trang có thể không phù hợp để giải thích trực tiếp cho trẻ. Nên xây dựng **nội dung theo lớp**: thông báo ngắn, dễ hiểu tại thời điểm cần; hướng dẫn chi tiết khi người dùng muốn tìm hiểu; nội dung đầy đủ cho người đại diện và bên chịu trách nhiệm.

Ví dụ nội dung đơn giản cho một tính năng học từ vựng:

> “Ứng dụng lưu những từ em đã học để lần sau em học tiếp. Bạn học khác không thấy điểm của em. Nếu em muốn xóa tiến độ, hãy mở phần Quyền riêng tư hoặc nhờ người lớn đáng tin cậy hỗ trợ.”

Để đầy đủ về vận hành, tài liệu cho người đại diện cần cho biết ai vận hành ứng dụng, dữ liệu nào được xử lý, mục đích, bên nhận, thời hạn, quyền, kênh liên hệ và điều kiện xử lý phù hợp. Một thông báo ngắn dễ hiểu **không thay thế** đầy đủ nghĩa vụ minh bạch nếu quy định yêu cầu các thông tin khác.

### Mẫu giải thích theo lớp

| Đối tượng / thời điểm | Thông điệp phù hợp | Cách thể hiện |
|---|---|---|
| Trẻ trước khi tạo hồ sơ | “Ứng dụng cần tên hiển thị để em nhận ra tài khoản của mình.” | Câu ngắn, ngôn ngữ tích cực, biểu tượng có ý nghĩa, không che giấu lựa chọn. |
| Trẻ trước khi bật micro | “Micro giúp em luyện đọc. Em có thể dừng ghi âm. Ứng dụng sẽ giải thích bản ghi được dùng ra sao.” | Giải thích ngay trong luồng; không bắt bật micro nếu tính năng khác không cần. |
| Người đại diện khi tạo tài khoản | Nhóm dữ liệu, mục đích, điều kiện xử lý, quyền, lưu giữ và thông tin liên hệ. | Lớp chi tiết, dễ xem lại, có phiên bản. |
| Khi bổ sung nhà cung cấp | Mục đích mới, bên nhận, thay đổi quyền và lựa chọn nếu áp dụng. | Thông báo trước khi thay đổi có hiệu lực theo yêu cầu liên quan. |
| Khi thực hiện yêu cầu dữ liệu | Phạm vi, xác minh quyền, kết quả, ngoại lệ hợp lệ và thời hạn phản hồi áp dụng. | Kênh an toàn, lời giải thích dễ hiểu cho người yêu cầu hợp lệ. |

Không nên tải sẵn ảnh hoặc nội dung nhạy cảm vào thông báo đẩy, email tiêu đề hoặc bản xem trước trên màn hình khóa. Có thể dùng lời nhắc trung tính và yêu cầu mở ứng dụng đã xác thực để xem chi tiết.

## 6. Privacy by Design: giảm dữ liệu ngay tại thiết kế

Một nguyên tắc thực hành là hỏi **“Nếu trường này không được thu thập, chức năng có còn chạy được không?”** và **“Có cách ít xâm phạm hơn không?”**.

| Nhu cầu sản phẩm | Thiết kế thu thập quá mức | Thiết kế giảm thiểu |
|---|---|---|
| Cá nhân hóa bài tập | Thu địa chỉ, ngày sinh đầy đủ, ảnh khuôn mặt và lịch sử ngoài ứng dụng. | Dùng trình độ/tùy chọn học và khoảng tuổi nếu thực sự cần. |
| Hiển thị tiến độ | Công khai bảng xếp hạng với tên thật và điểm chi tiết. | Mặc định tiến độ riêng tư; dùng bí danh và lựa chọn chia sẻ phù hợp khi cần. |
| Gửi nhắc lịch | Đẩy tên trẻ, trường, lớp, lịch sinh hoạt lên màn hình khóa. | Thông báo chung và mở chi tiết sau xác thực. |
| Liên hệ khẩn cấp | Thu toàn bộ danh bạ của thiết bị. | Chỉ hỏi thông tin người liên hệ thực sự cần, với mục đích đã giải thích. |
| Phân tích chất lượng sản phẩm | Lưu từng sự kiện có ID trẻ vô thời hạn. | Tổng hợp theo nhóm đủ lớn, giới hạn sự kiện nhận dạng và thời hạn lưu. |
| Hỗ trợ kỹ thuật | Ghi toàn bộ ảnh, chat, micro và payload vào log. | Chỉ ghi lỗi kỹ thuật cần thiết; che nội dung, truy cập bằng vai trò. |

Đối với hình ảnh, video và âm thanh của trẻ, xem xét khả năng xử lý tại thiết bị hoặc hạn chế lưu trữ nếu nghiệp vụ cho phép. Với chức năng thực sự cần lưu bản ghi, phải quy định người xem, thời hạn, khả năng tải/xuất, phân quyền chia sẻ và quy trình xóa.

### Tránh rủi ro khi dùng SDK và dịch vụ bên thứ ba

SDK phân tích, quảng cáo, đăng nhập, chat, crash report hoặc A/B testing có thể tự thu thập IP, mã thiết bị, ID quảng cáo và hành vi sử dụng. Cần kiểm tra **dữ liệu thực tế SDK gửi ra mạng**, mục đích, chính sách của nhà cung cấp và quyền cấu hình; không chỉ đọc tên tính năng.

Một SDK tiện lợi không mặc nhiên được phép dùng trong ứng dụng có trẻ. Nếu không thể xác minh dữ liệu, mục đích hoặc quyền chia sẻ thì nên thay thế, cấu hình hạn chế hoặc chưa triển khai cho nhóm người dùng liên quan.

## 7. Quyền truy cập và chia sẻ dữ liệu của trẻ

Phân quyền phải phản ánh **quan hệ thật và mục đích cần thiết**. Giáo viên có thể cần xem tiến độ học sinh thuộc lớp được giao; phụ huynh/người đại diện hợp lệ có thể có các quyền theo quy định; nhân viên hỗ trợ chỉ cần thông tin tối thiểu để giải quyết lỗi. Không nên cho mọi nhân viên, mọi phụ huynh trong lớp hoặc bên cung cấp ứng dụng xem toàn bộ dữ liệu.

### Mô hình vai trò minh họa

| Vai trò | Có thể cần truy cập | Cần hạn chế |
|---|---|---|
| **Trẻ** | Xem hồ sơ, tiến độ và lựa chọn phù hợp với độ tuổi. | Thay đổi thông tin pháp lý hoặc quyền nhạy cảm không đáp ứng điều kiện áp dụng. |
| **Người đại diện hợp lệ** | Hỗ trợ quản lý quyền và yêu cầu dữ liệu trong phạm vi hợp pháp. | Không tự động đọc mọi nội dung riêng tư khi không có cơ sở phù hợp. |
| **Giáo viên được phân công** | Tiến độ, bài nộp và thông tin hỗ trợ cần cho lớp phụ trách. | Truy cập học sinh ngoài lớp, xuất hàng loạt vô cớ. |
| **Quản trị viên trường** | Thông tin cần thiết cho chức năng quản trị và kiểm toán. | Xem nội dung nhạy cảm mặc định nếu nhiệm vụ không yêu cầu. |
| **Nhân viên hỗ trợ kỹ thuật** | Trạng thái tài khoản, mã lỗi và log đã giảm dữ liệu. | Xem ảnh, nội dung chat, thông tin sức khỏe hoặc hồ sơ gốc không cần thiết. |
| **Nhà cung cấp xử lý** | Chỉ dữ liệu được giao xử lý theo phạm vi hợp đồng. | Sử dụng lại dữ liệu để quảng cáo, đào tạo mô hình hoặc chia sẻ tiếp khi chưa được phép. |

Các kiểm tra cần thực hiện **trên từng đối tượng**, không chỉ theo vai trò. Ví dụ API `GET /students/{studentId}/progress` phải xác minh giáo viên có được phân công đúng lớp/học sinh đó hay không, hoặc người đại diện có quyền hợp lệ với đối tượng đó hay không. Chỉ có scope `progress.read` chưa đủ để đọc mọi học sinh.

```mermaid
flowchart TD
    A[Người gọi yêu cầu hồ sơ trẻ] --> B{Đã xác thực?}
    B -- Không --> X[Từ chối]
    B -- Có --> C{Có vai trò và quan hệ hợp lệ với trẻ?}
    C -- Không --> X
    C -- Có --> D{Mục đích và chính sách cho phép?}
    D -- Không --> X
    D -- Có --> E[Chỉ trả các trường cần thiết]
    E --> F[Ghi audit metadata có giới hạn]
```

**Chú ý:** cơ chế xác minh quan hệ người đại diện và độ tuổi cần được thiết kế cẩn thận vì thông tin gia đình có thể thay đổi hoặc có hoàn cảnh đặc biệt. Một hệ thống dùng chung tài khoản gia đình nhưng không biết ai đang đăng nhập không thể bảo đảm phân quyền đúng cho dữ liệu riêng tư của từng trẻ.

### Công khai ảnh và hoạt động

Ảnh lớp học, video sinh hoạt, bảng xếp hạng hay bài làm có tên học sinh có thể được xem là “hoạt động bình thường” nhưng vẫn là hoạt động sử dụng/chia sẻ dữ liệu cá nhân. Cần xác định rõ mục đích, đối tượng xem, khả năng tải về, điều kiện phù hợp, thời hạn hiển thị và cơ chế xử lý phản đối/yêu cầu gỡ khi áp dụng.

Hạn chế đường dẫn công khai có thể đoán được, tính năng tìm kiếm theo trẻ và việc tải hàng loạt. Khi được phép chia sẻ nội bộ, nên cấp quyền theo thành viên lớp/nhóm được xác minh, có nhật ký hoạt động và khả năng thu hồi.

## 8. Dữ liệu trẻ em trong API, mobile và hệ thống phân tán

Một thiết kế có nhiều dịch vụ thường tạo ra bản sao: ứng dụng di động, API gateway, dịch vụ hồ sơ, hệ thống học tập, analytics, queue, email, push và backup. Bảo vệ ở giao diện người dùng chưa đủ nếu backend và bên nhận vẫn giữ dữ liệu dư thừa.

```mermaid
flowchart LR
    A[Trẻ / Người đại diện] --> B[Ứng dụng học tập]
    B --> C[API có kiểm soát quyền]
    C --> D[Hồ sơ tối thiểu]
    C --> E[Tiến độ học tập]
    C --> F[Thông báo trung tính]
    E --> G[Phân tích tổng hợp]
    H[Quyền và yêu cầu dữ liệu] --> C
    H --> E
    H --> F
    D --> I[Chính sách lưu giữ / xóa]
    E --> I
    F --> I
```

### Privacy contract ví dụ cho API

Đặc tả dưới đây là **mã YAML minh họa** về ràng buộc riêng tư trong tài liệu API, không phải schema OpenAPI tiêu chuẩn tự động thực thi:

```yaml
operation: GET /v1/me/learning-progress
owner: learning-service
purpose_code: show_own_learning_progress
subject_category: child_user
subject_binding: authenticated_account
allowed_response_fields:
  - lesson_id
  - completion_state
  - progress_percentage
disallowed_response_fields:
  - legal_name
  - precise_location
  - guardian_contact
  - private_teacher_notes
authorization:
  require_authenticated_session: true
  require_object_level_access: true
default_visibility: private
audit_policy: minimal_metadata_only
retention_policy_ref: LEARNING-PROGRESS-RETENTION
```

Các giá trị như `LEARNING-PROGRESS-RETENTION` phải tham chiếu chính sách đã được duyệt. Tại thời điểm thực thi, dịch vụ vẫn cần xác minh chủ thể và quyền hiện hành; một dòng `subject_binding` trong YAML không tự tạo ra kiểm soát bảo mật.

### Ví dụ payload an toàn hơn

Khi trẻ hoàn thành bài học, màn hình nội bộ có thể hiển thị:

```json
{
  "lessonId": "lesson-12",
  "completionState": "completed",
  "progressPercentage": 100
}
```

Trong khi đó, thông báo đẩy gửi đến thiết bị có thể chỉ cần “Bạn có cập nhật mới trong ứng dụng”, vì màn hình khóa có thể bị người khác nhìn thấy. Tránh gắn tên thật, điểm số, nhận xét cá nhân hoặc tình trạng sức khỏe vào tiêu đề/body mặc định. Mã tham chiếu trong push không thay thế kiểm tra quyền khi mở ứng dụng.

## 9. Quyền của trẻ và người đại diện trong vòng đời dữ liệu

Hệ thống phải có quy trình để người có quyền hợp lệ yêu cầu các thao tác theo pháp luật áp dụng, chẳng hạn biết dữ liệu đang được xử lý, yêu cầu truy cập, sửa thông tin sai, rút sự đồng ý khi áp dụng, phản đối/hạn chế xử lý trong phạm vi quyền và yêu cầu xóa khi đủ điều kiện.

### Tiếp nhận và xác minh yêu cầu

1. **Tiếp nhận dễ tiếp cận:** cung cấp kênh trong ứng dụng và liên hệ hỗ trợ cho trẻ/người đại diện; dùng lời giải thích phù hợp độ tuổi.
2. **Xác minh người yêu cầu:** xác định họ có quyền yêu cầu với dữ liệu liên quan, nhưng không đòi hỏi giấy tờ hoặc dữ liệu phụ không cần thiết.
3. **Xác định phạm vi:** loại thông tin, hệ thống nhận dữ liệu, mục đích, thời điểm và các quan hệ chia sẻ.
4. **Đánh giá quyền và ngoại lệ:** áp dụng quy định hiện hành về xóa, lưu giữ bắt buộc, bảo vệ an toàn hoặc lợi ích và quyền của các chủ thể khác.
5. **Thực hiện nhất quán:** cập nhật cơ sở dữ liệu gốc, chỉ mục, cache, bản sao được quản lý và thông báo cho các bên nhận cần thiết theo quy định/thoả thuận.
6. **Phản hồi có bằng chứng:** giải thích nội dung đã xử lý, những giới hạn hợp lệ và kênh phản ánh khi cần.

Việc xác minh sai có thể gây ra **lộ dữ liệu cho người không có quyền**. Ví dụ một người tự xưng là phụ huynh không nên đọc được hồ sơ của trẻ chỉ bằng tên, lớp và ngày sinh vốn có thể biết từ mạng xã hội.

### Chuyển giai đoạn phát triển và thay đổi người đại diện

Dữ liệu được thu khi người dùng còn nhỏ không nên mặc nhiên tiếp tục phục vụ mọi mục đích sau khi họ trưởng thành. Cần có chính sách quản lý việc thay đổi nhóm tuổi, khả năng tự quản lý tài khoản, quyền xem của người đại diện và dữ liệu/điều kiện xử lý theo từng giai đoạn. Những quyền đã cấp trong quá khứ phải được đánh giá lại khi tư cách pháp lý hoặc quan hệ đại diện thay đổi.

Ví dụ, khi người dùng đạt ngưỡng tuổi được pháp luật áp dụng công nhận cho một số quyết định, hệ thống có thể cần cập nhật quyền hoặc lấy lại lựa chọn phù hợp cho mục đích tùy chọn. **Không tự suy luận mốc tuổi hoặc cơ chế chuyển quyền** từ một quy tắc kỹ thuật chung; cần kiểm tra chính sách pháp lý theo từng thị trường.

## 10. Lưu giữ, xóa và ngăn sử dụng lại ngoài mục đích

Không có một thời hạn lưu giữ duy nhất cho mọi dữ liệu trẻ em. Hồ sơ đăng ký, bài học, log bảo mật, bản ghi hỗ trợ, ảnh tải lên, dữ liệu định tuyến thông báo và bằng chứng quyền có thể có mục đích cũng như yêu cầu lưu giữ khác nhau.

| Kho dữ liệu | Câu hỏi cần giải quyết |
|---|---|
| **Hồ sơ học sinh** | Trường nào phải duy trì để cung cấp dịch vụ? Điều gì xảy ra khi tài khoản đóng hoặc chuyển trường? |
| **Bài làm và điểm số** | Có nghĩa vụ lưu giữ theo chính sách giáo dục không? Ai còn quyền truy cập sau khi kết thúc khóa? |
| **Ảnh, video, ghi âm** | Có thực sự cần lưu bản gốc? Khi hoạt động kết thúc, bản sao và quyền xem được xử lý ra sao? |
| **Analytics và dữ liệu suy luận** | Khi mục đích phân tích hoàn tất, có thể xóa/ẩn danh một cách thực chất không? |
| **Queue, cache, log, backup** | Dữ liệu có nằm ở nơi thứ cấp không? Cơ chế hết hạn, xóa và khôi phục có làm xuất hiện lại bản ghi đã xử lý? |
| **Dịch vụ bên thứ ba** | Thỏa thuận buộc bên nhận thực thi việc xóa/chỉnh sửa và cung cấp bằng chứng ra sao? |

**Giả danh không phải xóa; ẩn tên không chắc là ẩn danh.** Nếu một bản ghi vẫn có thể liên kết trở lại với trẻ bằng khóa, ID khác hoặc dữ liệu phụ, nó vẫn phải được đánh giá và bảo vệ tương ứng. Để ẩn danh hóa thực chất, cần xem xét khả năng tái nhận dạng theo ngữ cảnh và công nghệ hiện có.

Khi xóa theo yêu cầu hợp lệ, cần ngăn **bản sao khôi phục từ backup** tiếp tục bị sử dụng trái với quyết định xử lý; có thể áp dụng biện pháp kỹ thuật và quy trình phục hồi phù hợp với yêu cầu lưu giữ, khả năng hệ thống và quy định áp dụng. Đừng hứa “xóa ngay trên mọi hệ thống” nếu chưa xác minh thời gian xử lý thực tế.

## 11. Phân tích, AI và hồ sơ hóa trẻ em

Ứng dụng có thể muốn dự đoán “khả năng tiếp thu”, “nguy cơ sa sút” hoặc “mức tập trung” để đề xuất học liệu. Những dự đoán này dễ bị hiểu như đánh giá khách quan về trẻ dù có thể sai do dữ liệu thiếu, bối cảnh chưa phù hợp hoặc thành kiến trong mô hình.

Trước khi triển khai xử lý phân tích/AI liên quan đến trẻ, cần làm rõ:

- **Mục đích:** mô hình giải quyết vấn đề có lợi cho trẻ nào, hay chủ yếu tối ưu sự chú ý, quảng cáo và tăng thời lượng sử dụng?
- **Dữ liệu và suy luận:** trường nào được dùng để huấn luyện, phân tích và chấm điểm; có dữ liệu đặc biệt nhạy cảm hoặc đặc điểm có thể suy luận không?
- **Độ tin cậy và thiên lệch:** kết quả có khác biệt bất lợi theo nhóm, điều kiện tiếp cận hoặc hoàn cảnh của trẻ không?
- **Mức độ tác động:** mô hình chỉ gợi ý bài học hay có thể làm trẻ bị loại khỏi cơ hội, bị gắn nhãn hoặc bị giám sát quá mức?
- **Quyền kiểm soát:** ai được xem/sửa kết quả; có giám sát của người phù hợp, kênh phản hồi và cơ chế xử lý kết luận sai?
- **Bên xử lý và tái sử dụng:** dữ liệu có được đưa vào nền tảng mô hình bên ngoài hoặc dùng để huấn luyện cho mục đích khác không?
- **Lưu giữ:** dữ liệu huấn luyện, embedding, log prompt, output và bản sao có vòng đời xử lý tương ứng hay không?

Với hệ thống có ảnh hưởng đáng kể đến trẻ, có thể cần đánh giá tác động chuyên sâu, thử nghiệm về công bằng và cơ chế đánh giá của con người theo quy định và bối cảnh. Không đưa bài viết riêng tư, thông tin sức khỏe hoặc hội thoại của trẻ vào công cụ AI bên thứ ba chỉ vì thao tác tải lên thuận tiện.

## 12. Đánh giá tác động quyền riêng tư theo kịch bản

Một đánh giá tác động quyền riêng tư (PIA/DPIA theo khuôn khổ áp dụng) nên thực hiện sớm, đặc biệt với dữ liệu trẻ em, vị trí, hình ảnh, sức khỏe, theo dõi hành vi trên diện rộng, chia sẻ nhiều bên hoặc ra quyết định có ảnh hưởng đáng kể.

### Quy trình phân tích

```mermaid
flowchart TD
    A[Xác định dịch vụ và trẻ bị ảnh hưởng] --> B[Lập bản đồ dữ liệu và mục đích]
    B --> C[Đánh giá tính cần thiết, tương xứng]
    C --> D[Phân tích rủi ro đối với trẻ và người liên quan]
    D --> E[Chọn biện pháp bảo vệ và phương án giảm dữ liệu]
    E --> F[Đánh giá rủi ro còn lại và phê duyệt]
    F --> G[Thử nghiệm, giám sát, cập nhật khi có thay đổi]
```

Một bảng phân tích ngắn giúp nhóm thiết kế chuyển nhận định thành hành động:

| Rủi ro | Tác động có thể xảy ra | Biện pháp giảm thiểu | Bằng chứng cần có |
|---|---|---|---|
| Bảng xếp hạng công khai tên thật | Xấu hổ, bắt nạt, suy luận kết quả học tập. | Mặc định ẩn; cân nhắc thay bằng tiến độ cá nhân hoặc bí danh khi hợp lệ. | Kiểm thử quyền xem và giao diện mặc định. |
| Truy cập chéo lớp/nhóm | Người không có trách nhiệm xem bài làm và thông tin hỗ trợ. | Kiểm tra quan hệ giáo viên–học sinh trên từng yêu cầu, giới hạn xuất dữ liệu. | Kiểm thử BOLA/IDOR, audit quyền truy cập. |
| SDK phân tích thu quá mức | Theo dõi trẻ trên nhiều ứng dụng hoặc chia sẻ ngoài mục đích. | Thay SDK/giảm cấu hình, giới hạn ID và dữ liệu gửi, hợp đồng với bên xử lý. | Danh mục SDK, kiểm tra lưu lượng, phê duyệt. |
| Ảnh hoặc video tồn tại sau khi ngừng dịch vụ | Rò rỉ hoặc dùng lại trong bối cảnh ngoài dự kiến. | Chính sách lưu giữ, phân quyền tải, xóa trên bản sao và bên nhận. | Nhật ký xóa, kết quả kiểm tra nơi lưu. |
| Mô hình AI gắn nhãn sai | Tác động không công bằng đến lựa chọn học tập hoặc cách đối xử. | Giảm dữ liệu, kiểm tra sai lệch, đánh giá con người, phản hồi và sửa kết quả. | Báo cáo thử nghiệm, quy trình rà soát. |

**Rủi ro còn lại phải được nhìn nhận thật.** Không thể kết luận “an toàn” chỉ vì có mã hóa. Mã hóa không sửa được việc thu dữ liệu không cần, chia sẻ quá rộng hay kết quả phân tích gây tổn hại.

## 13. Tình huống thực hành: nền tảng bài tập cho học sinh

**Bối cảnh:** một trường muốn dùng ứng dụng cho trẻ xem bài tập, nộp bài, nhận nhận xét và theo dõi tiến độ. Nhóm sản phẩm đề xuất thu ngày sinh, địa chỉ nhà, ảnh cá nhân, vị trí thời gian thực, điểm số, danh bạ; đồng thời bật bảng xếp hạng công khai và quảng cáo cá nhân hóa để “tạo động lực học tập”.

**Bước 1 – Phân tách mục đích:** để xem bài và nộp bài, dịch vụ có thể cần một định danh học sinh nội bộ, thông tin lớp học, bài nộp và quyền của giáo viên liên quan. Vị trí liên tục, danh bạ và quảng cáo cá nhân hóa không đương nhiên cần thiết.

**Bước 2 – Giảm dữ liệu và mặc định:** dùng mã học sinh nội bộ và tên hiển thị phù hợp; kết quả học tập riêng tư; bảng xếp hạng công khai không bật mặc định. Thông báo đẩy chỉ mang lời nhắc chung.

**Bước 3 – Vai trò và quan hệ:** trẻ xem dữ liệu của mình; giáo viên được phân công xem dữ liệu phục vụ công việc; người đại diện hợp lệ thực hiện quyền theo phạm vi được xác định. Mỗi API kiểm tra đối tượng và quan hệ, không chỉ kiểm tra vai trò.

**Bước 4 – Điều kiện xử lý và minh bạch:** phân biệt dữ liệu cần để cung cấp chức năng với lựa chọn bổ sung; đánh giá yêu cầu tham gia của trẻ và người đại diện theo quy định; giải thích bằng ngôn ngữ dễ hiểu và cung cấp chi tiết cho người có trách nhiệm.

**Bước 5 – Lưu giữ và đối tác:** quy định vòng đời hồ sơ, bài nộp, log, ảnh và bản sao; rà soát SDK phân tích, nhà cung cấp đám mây và dịch vụ gửi thông báo; loại bỏ luồng thu thập không cần.

**Bước 6 – Xác minh trước phát hành:** chạy kiểm thử truy cập chéo học sinh, đăng xuất/đổi tài khoản, dữ liệu trên màn hình khóa, log bị lộ payload, luồng yêu cầu xem/sửa/xóa và kiểm tra mặc định quyền riêng tư.

Một phương án phù hợp hơn là **học tập được cá nhân hóa bằng dữ liệu thật sự cần**, có quyền truy cập và vòng đời rõ ràng, thay vì biến mọi tương tác học tập thành dữ liệu theo dõi liên tục.

## 14. Checklist triển khai và tự kiểm tra

- [ ] Đã xác định sản phẩm hoặc tính năng có trẻ em là chủ thể dữ liệu, kể cả khi tài khoản do người lớn tạo.
- [ ] Có danh mục dữ liệu nguồn, dữ liệu suy luận, SDK, bản sao và bên nhận; dữ liệu có thể liên kết gián tiếp đã được xem xét.
- [ ] Mỗi nhóm dữ liệu có mục đích, điều kiện xử lý, chủ sở hữu và lý do cần thiết.
- [ ] Đã xác định yêu cầu pháp lý theo thị trường, độ tuổi, vai trò trẻ/người đại diện; có cơ chế xem xét những trường hợp đặc biệt.
- [ ] Giao diện minh bạch, dễ hiểu theo độ tuổi; không dùng thiết kế gây áp lực để ép chia sẻ.
- [ ] Cài đặt mặc định bảo vệ riêng tư; không tự động công khai hồ sơ, vị trí, ảnh hoặc kết quả.
- [ ] API kiểm tra vai trò **và** quan hệ với từng đối tượng; có kiểm soát xuất dữ liệu và quản trị bên xử lý.
- [ ] Không đưa thông tin nhạy cảm của trẻ vào thông báo đẩy, URL, log, analytics hoặc môi trường kiểm thử khi không cần thiết.
- [ ] Có cơ chế xác minh và xử lý yêu cầu từ người có quyền hợp lệ, gồm xem, sửa, rút lựa chọn, xóa theo điều kiện áp dụng.
- [ ] Mọi bản sao ở cache, queue, backup, thiết bị và nhà cung cấp đều có chính sách lưu giữ, xóa hoặc kiểm soát tương đương.
- [ ] Đã xem xét rủi ro AI, hồ sơ hóa, quảng cáo theo hành vi và dữ liệu suy luận trước khi triển khai.
- [ ] Có đánh giá tác động, thử nghiệm trường hợp sai quyền, nhật ký xử lý và kế hoạch rà soát khi tính năng thay đổi.

### Câu hỏi ôn tập

1. Vì sao mã thiết bị và lịch sử nhấp có thể là dữ liệu cá nhân của trẻ dù không có tên thật?
2. Việc cha mẹ/người đại diện tạo tài khoản cho trẻ có tự động cho phép ứng dụng dùng dữ liệu đó cho quảng cáo không?
3. Khi thiết kế ứng dụng học tập, dữ liệu nào có thể cần để trả bài và dữ liệu nào phải được hỏi lại về tính cần thiết?
4. Phân quyền cho giáo viên cần kiểm tra những quan hệ nào ngoài vai trò “giáo viên”?
5. Nếu xóa dữ liệu ở cơ sở dữ liệu chính nhưng còn ở SDK, cache, queue và backup thì rủi ro nào vẫn tồn tại?
6. Tại sao nhãn “AI dự đoán năng lực” cần được xem là một hoạt động xử lý dữ liệu có rủi ro riêng?

Dữ liệu cá nhân của trẻ em cần được bảo vệ bằng những quyết định cụ thể ngay từ thiết kế: **chỉ thu thập để phục vụ mục đích rõ ràng, giảm dữ liệu và chia sẻ, cung cấp kiểm soát phù hợp với trẻ/người đại diện, bảo vệ quyền truy cập, quản lý lưu giữ và xóa**, đồng thời kiểm tra tác động thực tế trong suốt vòng đời sản phẩm. Bảo vệ tốt không chỉ giảm nguy cơ rò rỉ hiện tại mà còn hạn chế việc dấu vết số từ thời thơ ấu gây bất lợi lâu dài cho trẻ.
