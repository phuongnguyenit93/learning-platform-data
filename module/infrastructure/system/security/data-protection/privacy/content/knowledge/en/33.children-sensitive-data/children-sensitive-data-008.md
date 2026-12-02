# Giảm thu thập dữ liệu nhạy cảm

Ứng dụng học tập, chăm sóc sức khỏe, giải trí và dịch vụ dành cho gia đình có thể xử lý dữ liệu của trẻ em: tên, độ tuổi, kết quả học tập, vị trí, hình ảnh, giọng nói, thông tin sức khỏe hoặc hành vi sử dụng. Một khi dữ liệu đã được thu thập, nó có thể được sao chép sang hệ thống phân tích, thiết bị của nhân viên, bản sao lưu hoặc đối tác công nghệ. Bảo vệ dữ liệu khi đó trở nên khó khăn và tốn kém hơn nhiều so với việc **không thu thập dữ liệu không cần thiết ngay từ đầu**.

Bài học này thuộc chương **Trẻ em và dữ liệu nhạy cảm** trong module **SECURITY_DATA_PROTECTION_PRIVACY**. Nội dung vận dụng **Privacy by Design** trên toàn bộ vòng đời dữ liệu cá nhân: xác định mục đích, giảm thu thập, thông báo minh bạch, thiết kế quyền của chủ thể dữ liệu, kiểm soát chia sẻ, lưu giữ và xóa dữ liệu, đồng thời đánh giá tác động quyền riêng tư khi hoạt động xử lý có rủi ro cao.

Sau bài học, người học có thể:

- Giải thích vì sao dữ liệu trẻ em cần được xem xét thận trọng hơn khi xác định nhu cầu thu thập.
- Phân biệt **không thu thập**, **thu thập với độ chi tiết thấp hơn**, **thu thập có điều kiện** và **thu thập thực sự cần thiết**.
- Áp dụng nguyên tắc tối thiểu hóa cho biểu mẫu, camera, vị trí, SDK, log, analytics, mô hình AI và dữ liệu suy luận.
- Thiết kế một quy trình chứng minh sự cần thiết của từng trường dữ liệu, đánh giá lựa chọn ít xâm phạm và giới hạn vòng đời của thông tin.
- Kiểm thử luồng thu thập, lưu giữ, chia sẻ và xóa, kể cả những đường dữ liệu không xuất hiện trên giao diện người dùng.

## 1. Vì sao “thu thập ít hơn” đặc biệt quan trọng với trẻ em?

Trẻ em có thể chưa hiểu hết hậu quả lâu dài của việc chia sẻ thông tin, dễ chịu ảnh hưởng của thiết kế giao diện và có ít khả năng tự kiểm soát dữ liệu ở một số giai đoạn phát triển. Thông tin được thu thập khi còn nhỏ cũng có thể tồn tại hoặc được suy luận về một người nhiều năm sau đó.

Rủi ro không chỉ đến từ việc một hồ sơ có đầy đủ họ tên. Ví dụ:

- Vị trí chính xác và thời gian đi học có thể tiết lộ đường di chuyển hoặc địa điểm thường xuyên xuất hiện.
- Hồ sơ hỗ trợ học tập hoặc chăm sóc sức khỏe có thể tiết lộ tình trạng sức khỏe, khuyết tật hoặc hoàn cảnh gia đình.
- Bản ghi âm giọng nói, ảnh khuôn mặt và đặc điểm thiết bị có thể tạo cơ hội nhận dạng hoặc theo dõi.
- Lịch sử tương tác với một ứng dụng có thể được dùng để suy ra sự quan tâm, cảm xúc hoặc đặc điểm dễ bị tổn thương.
- Mã định danh ổn định dù không chứa tên vẫn có thể liên kết các hoạt động trong thời gian dài.

**Tối thiểu hóa dữ liệu (data minimization)** nghĩa là chỉ xử lý dữ liệu **phù hợp, liên quan và giới hạn ở mức cần thiết** cho một mục đích cụ thể, có thể giải thích và được phép thực hiện. Không nên chọn mức thu thập theo khả năng kỹ thuật tối đa, mong muốn “để dành cho tương lai” hoặc sự tiện lợi của nhà phân tích.

Lưu ý: thuật ngữ **“trẻ em”**, danh mục dữ liệu được xem là **nhạy cảm**, điều kiện xử lý và cơ chế đại diện/đồng ý của cha mẹ hoặc người giám hộ có thể khác nhau giữa các quốc gia, loại dịch vụ và độ tuổi. Khi triển khai thực tế, cần xác định đúng phạm vi quy định áp dụng; các ví dụ trong bài là hướng dẫn thiết kế, không phải kết luận pháp lý cho mọi nơi.

## 2. Dữ liệu nhạy cảm có thể là dữ liệu trực tiếp, gián tiếp hoặc suy ra

Một đội sản phẩm thường chỉ đánh dấu một số trường như số giấy tờ hoặc chẩn đoán y tế là nhạy cảm. Với trẻ em, cách nhìn đó chưa đủ: thông tin không trực tiếp định danh cũng có thể gây ảnh hưởng lớn khi kết hợp hoặc sử dụng ngoài mục đích.

| Nhóm dữ liệu | Ví dụ | Vì sao phải xem xét kỹ? |
| --- | --- | --- |
| Định danh trực tiếp | Họ tên đầy đủ, địa chỉ nhà, số liên hệ, giấy tờ định danh, ảnh có thể nhận diện | Có thể xác định, liên hệ hoặc tìm vị trí của trẻ |
| Độ tuổi, ngày sinh | Ngày/tháng/năm sinh, tuổi chính xác, lớp học | Có thể hỗ trợ nhận dạng khi kết hợp với trường, khu vực hoặc dữ liệu khác |
| Vị trí và lịch trình | GPS liên tục, vị trí nhà/trường, lịch đưa đón | Tiết lộ di chuyển, thói quen và nơi trẻ có mặt |
| Sức khỏe và nhu cầu hỗ trợ | Chẩn đoán, thuốc, tình trạng khuyết tật, kế hoạch hỗ trợ cá nhân | Có thể dẫn đến kỳ thị, phân biệt đối xử hoặc ảnh hưởng sự an toàn |
| Sinh trắc học và dữ liệu đa phương tiện | Khuôn mặt, giọng nói, ảnh, video, dữ liệu dùng nhận dạng sinh trắc | Có thể chứa thông tin nhận dạng khó thay đổi; bản ghi có thể tiết lộ người xung quanh |
| Hoàn cảnh gia đình và xã hội | Danh sách người giám hộ, thu nhập, vấn đề gia đình, phản ánh về bạo lực | Có thể ảnh hưởng sự an toàn, nhân phẩm và quan hệ gia đình |
| Hành vi, tương tác và suy luận | Lịch sử xem, tìm kiếm, phản ứng, đánh giá cảm xúc, điểm “nguy cơ” | Tạo hồ sơ lâu dài hoặc đưa ra kết luận sai về trẻ |
| Dữ liệu kỹ thuật có thể liên kết | IP, device ID, ad ID, cookie, token ổn định, log hành vi | Hỗ trợ theo dõi và nối dữ liệu giữa nhiều nguồn |

Phân loại phải dựa trên **ngữ cảnh và hậu quả của việc lộ/sử dụng sai**, không chỉ dựa vào tên trường trong cơ sở dữ liệu. Một tệp ghi âm để luyện phát âm vẫn chứa giọng nói của trẻ, dù chưa dùng để nhận dạng sinh trắc; mức độ bảo vệ phải xét mục đích, bên nhận, khả năng lưu và tái sử dụng.

### Một thông tin nhỏ có thể trở nên nhạy cảm khi ghép nối

Ví dụ một báo cáo có “học sinh lớp 6, trường X, khu vực Y, tham gia chương trình hỗ trợ sức khỏe Z”. Nếu nhóm này chỉ có một học sinh, người có kiến thức bên ngoài có thể nhận ra trẻ dù bảng không chứa tên. Vì vậy, **xóa tên không đồng nghĩa dữ liệu đã được ẩn danh**. Việc dùng mã giả danh, mã băm hoặc một ID ngẫu nhiên ổn định cũng không tự loại bỏ khả năng liên kết.

## 3. Bốn cấp quyết định trước mỗi trường dữ liệu

Thay vì hỏi “dữ liệu này có thu thập được không?”, hãy phân tích theo thứ tự ưu tiên:

| Quyết định | Khi nào áp dụng | Ví dụ |
| --- | --- | --- |
| **Không thu thập** | Không có mục đích rõ ràng hoặc chức năng hoạt động tốt khi không có trường đó | Không hỏi thu nhập gia đình để tạo tài khoản học toán cơ bản |
| **Thu thập ít chi tiết hơn** | Chỉ cần một đặc điểm tổng quát, không cần giá trị chính xác | Nhóm tuổi phù hợp thay vì ngày sinh đầy đủ, khi đủ để đáp ứng yêu cầu |
| **Chỉ thu thập khi cần** | Trường chỉ phục vụ một thao tác do người dùng yêu cầu | Chỉ yêu cầu camera khi trẻ chọn bài học chụp ảnh, thay vì mở quyền khi cài ứng dụng |
| **Thu thập tối thiểu nhưng có bảo vệ mạnh** | Trường thực sự cần cho nghĩa vụ hoặc chức năng hợp lệ | Thông tin liên hệ của người giám hộ phục vụ một quy trình an toàn đã được xác định |

**Không thu thập** là biện pháp mạnh nhất vì dữ liệu chưa tồn tại trong hệ thống để bị rò rỉ, chia sẻ ngoài ý muốn hoặc phải xóa ở nhiều bản sao. Các cấp còn lại cần kèm giới hạn về truy cập, thời gian lưu, bên nhận và mục đích sử dụng.

Không nên vì khẩu hiệu “càng ít càng tốt” mà bỏ dữ liệu **thực sự cần thiết để bảo vệ sự an toàn hoặc thực hiện nghĩa vụ hợp pháp**. Ví dụ, dịch vụ có trách nhiệm hỗ trợ trẻ có nhu cầu đặc biệt có thể cần một số thông tin được cung cấp theo quy trình riêng. Khi đó, hãy thu thập **đúng phần cần thiết**, tách quyền truy cập và đặt thời hạn thích hợp thay vì yêu cầu hồ sơ y tế toàn diện cho mọi người.

## 4. Bắt đầu từ mục đích và chứng minh sự cần thiết

Trước khi thêm một trường vào biểu mẫu hoặc một sự kiện analytics, chủ sở hữu chức năng nên mô tả chính xác **quyết định cần đưa ra**, đối tượng được phép dùng và lý do không thể đáp ứng với ít thông tin hơn.

Ví dụ, ứng dụng luyện toán cho trẻ có các nhu cầu sau:

| Câu hỏi của sản phẩm | Thông tin tối thiểu có thể đủ | Thông tin nên tránh nếu không chứng minh được nhu cầu |
| --- | --- | --- |
| Gợi ý bài theo trình độ | Mức kỹ năng hiện tại, chủ đề đã học | Hồ sơ sức khỏe, địa chỉ nhà, lịch sử duyệt web |
| Hiển thị nội dung phù hợp lứa tuổi | Nhóm tuổi/phân loại độ tuổi phù hợp được xác minh theo cơ chế áp dụng | Ngày sinh đầy đủ lưu vĩnh viễn |
| Lưu tiến độ học | Mã tài khoản được kiểm soát, mã bài, trạng thái hoàn thành | Tên thật, vị trí GPS, danh sách liên hệ |
| Nhắc người giám hộ về hoạt động đã yêu cầu | Kênh liên hệ được cung cấp theo mục đích đó | Danh bạ của cả thiết bị, thông tin liên hệ của bạn bè |
| Phân tích tỷ lệ hoàn thành bài học | Số lượt hoàn thành theo chủ đề và khoảng thời gian đủ rộng | Log từng thao tác gắn với danh tính trẻ nếu không thật sự cần |
| Hỗ trợ trẻ gặp khó khăn học tập | Thông tin về loại hỗ trợ cần cung cấp, theo quy trình riêng và có kiểm soát | Toàn bộ bệnh án hoặc suy luận chẩn đoán khi không cần thiết |

Một mẫu quyết định ngắn cho từng trường:

1. **Mục đích duy nhất hay nhiều mục đích?** Nếu nhiều, tách riêng quyết định và cơ sở xử lý cho từng mục đích.
2. **Ai yêu cầu chức năng?** Trẻ, người giám hộ, trường học hay cơ quan có trách nhiệm? Quyền hạn của người yêu cầu đã được xác định chưa?
3. **Có thể vận hành nếu không có trường này không?** Thử thiết kế khác trước khi thêm câu hỏi thu thập.
4. **Có thể thay bằng dữ liệu ít chi tiết không?** Nhóm tuổi, trạng thái có/không, mã tham chiếu, số tổng hợp.
5. **Có cần lưu hay chỉ cần kiểm tra một lần?** Một phép xác minh có thể chỉ cần giữ **kết quả** hoặc bằng chứng tối thiểu thay vì toàn bộ giấy tờ đầu vào, tùy yêu cầu kiểm toán/pháp luật.
6. **Ai sẽ thấy dữ liệu?** Nhân viên hỗ trợ, giáo viên, nhà phân tích, người giám hộ, nhà cung cấp xử lý hay đối tác quảng cáo?
7. **Cần lưu đến bao giờ?** Một phiên, một khóa học, thời hạn nghĩa vụ hay một sự kiện xử lý cụ thể?
8. **Nếu dữ liệu lộ hoặc bị suy luận sai, trẻ có thể chịu tác động gì?** Đánh giá cả tổn hại tâm lý, an toàn và quyền lợi lâu dài.

Nếu không giải thích được một trường đóng góp gì cho mục đích được phép, nên **bỏ trường đó khỏi thiết kế** hoặc tạm dừng triển khai cho tới khi làm rõ.

## 5. Tuổi và xác minh độ tuổi: chỉ lấy thông tin đủ cho quyết định

Nhiều dịch vụ cần biết người dùng thuộc nhóm tuổi nào để áp dụng chế độ nội dung, quyền truy cập, cơ chế đồng ý hoặc quy trình liên hệ người đại diện. Tuy nhiên, **việc cần xác định nhóm tuổi không mặc nhiên đồng nghĩa phải lưu ngày sinh đầy đủ**.

Các cách thiết kế cần cân nhắc:

- **Nhóm tuổi phù hợp:** chỉ lưu nhãn nhóm đủ phục vụ nội dung hoặc trải nghiệm, nếu điều này thỏa mãn yêu cầu xác định tuổi thực tế.
- **Kết quả đủ điều kiện:** lưu trạng thái đã đáp ứng ngưỡng tuổi và dấu vết xác minh tối thiểu khi quy định cho phép, thay vì lưu bản chụp giấy tờ.
- **Phân tách quy trình xác minh:** dữ liệu đầu vào nhạy cảm chỉ được xử lý bởi thành phần có quyền và xóa/giới hạn sau khi hoàn tất, theo nghĩa vụ áp dụng.
- **Kiểm soát trường hợp ranh giới:** nếu quyết định pháp lý phụ thuộc tuổi chính xác tại ngày xác định, nhóm tuổi rộng có thể không đủ; phải chọn biện pháp bảo đảm phù hợp mà không thu thập thừa.
- **Không khuyến khích khai tuổi giả:** thiết kế một luồng bảo vệ phù hợp với trẻ; không để người dùng phải tự khai sai ngày sinh để truy cập chức năng cơ bản.

**Cần phân biệt tuổi được tự khai, độ tuổi được ước lượng và tuổi được xác minh.** Mỗi loại có độ tin cậy và rủi ro riêng. Một mô hình ước lượng tuổi từ ảnh khuôn mặt hoặc giọng nói có thể phát sinh rủi ro lớn hơn yêu cầu ban đầu và không nên được xem là giải pháp tối thiểu mặc định.

Độ tuổi xác định ai là trẻ em, ai có thể đưa ra sự đồng ý hợp lệ và khi nào cần người đại diện **phụ thuộc luật và ngữ cảnh**. Không tự dùng một ngưỡng số tuổi chung cho mọi thị trường.

## 6. Quyền truy cập thiết bị: camera, microphone, vị trí và danh bạ

Quyền hệ điều hành là một điểm kiểm soát hữu ích nhưng **người dùng cấp quyền không có nghĩa mọi hoạt động thu thập sau đó đều phù hợp**. Ứng dụng vẫn cần giới hạn mục đích, phạm vi dữ liệu và thời gian.

| Quyền/nguồn | Nhu cầu hợp lý trong một chức năng | Cách ít xâm phạm hơn |
| --- | --- | --- |
| Camera | Chụp bài tập khi trẻ chủ động chọn chức năng nộp ảnh | Chỉ mở camera khi thao tác; cho phép chọn ảnh có sẵn; không quay liên tục |
| Microphone | Ghi âm một đoạn luyện phát âm theo yêu cầu | Chỉ ghi đoạn ngắn; xử lý tại máy nếu phù hợp; xóa theo thời hạn rõ ràng |
| Vị trí | Hiển thị dịch vụ ở khu vực gần đó khi thực sự cần | Cho chọn khu vực thủ công; dùng vị trí gần đúng; không theo dõi nền |
| Danh bạ | Mời người được chọn vào một nhóm được phép | Nhập thủ công hoặc chọn một liên hệ thay vì tải cả danh bạ |
| Thư viện ảnh | Nộp một tệp minh họa vào bài học | Dùng bộ chọn tệp/ảnh giới hạn, tránh xin quyền đọc toàn bộ thư viện |
| Cảm biến/định danh thiết bị | Bảo đảm vận hành, chống lạm dụng với mục đích được xác định | Giới hạn dữ liệu kỹ thuật và thời hạn; không tự tạo định danh bền vững để profiling |

Một lời nhắc cấp quyền nên xuất hiện **đúng lúc chức năng cần dùng** và diễn giải bằng ngôn ngữ dễ hiểu. Nếu người dùng từ chối, ứng dụng nên cung cấp đường thay thế khi có thể. Không biến một chức năng phụ thành điều kiện bắt buộc để tiếp tục sử dụng toàn bộ dịch vụ.

### Đừng coi toàn bộ bản ghi đa phương tiện là một trường vô hại

Ảnh nộp bài có thể chứa tên trường, mặt người khác, đồng phục hoặc thông tin vị trí. File có thể kèm metadata về thời gian và địa điểm. Dữ liệu âm thanh có thể chứa tiếng người xung quanh. Trước khi lưu hoặc chuyển cho bên thứ ba, cần cân nhắc cắt vùng cần thiết, loại metadata không cần, xử lý tại thiết bị hoặc chỉ giữ kết quả phục vụ mục đích.

## 7. Analytics, quảng cáo và dữ liệu suy luận

Một thiết bị hoặc tài khoản trẻ em có thể phát sinh nhiều sự kiện: mở bài học, nhấn nút, trả lời sai, thời lượng xem, thời điểm online, thử tính năng mới. Nếu mọi sự kiện gắn với một định danh ổn định và gửi cho nhiều SDK, sản phẩm có thể xây dựng **lịch sử hành vi rất chi tiết** dù không hỏi một câu nào về đời tư.

### 7.1. Đặt câu hỏi theo quyết định cần đưa ra

Nếu đội sản phẩm chỉ cần biết bài nào quá khó, có thể tổng hợp **số lượt hoàn thành hoặc tỷ lệ gặp lỗi** theo bài và khoảng thời gian, đánh giá nhóm nhỏ trước khi chia sẻ. Không nhất thiết giữ lịch sử từng cú nhấp liên kết lâu dài với một trẻ.

| Mục tiêu | Thu thập nhiều hơn cần thiết | Phương án giảm dữ liệu |
| --- | --- | --- |
| Đo bài học nào bị bỏ dở nhiều | Mỗi click, IP, vị trí, mã thiết bị, tên trẻ, thời gian đến mili giây | Chỉ số hoàn thành/bỏ dở theo bài và giai đoạn, ở độ hạt phù hợp |
| Phân tích hiệu quả giao diện | Session replay ghi toàn bộ màn hình và nội dung trẻ nhập | Thử nghiệm có giới hạn, chỉ số tương tác tổng hợp, loại/che dữ liệu nhập |
| Gợi ý bài học | Theo dõi xuyên ứng dụng và lịch sử dài hạn | Tiến độ/kỹ năng cần cho gợi ý; không tái sử dụng cho mục đích khác |
| Đánh giá chất lượng phát âm | Lưu tất cả bản ghi âm vô thời hạn | Xử lý tại máy hoặc lưu ngắn khi cần; giữ kết quả cần cho phản hồi |
| Đo chuyển đổi quảng cáo | Chuyển hồ sơ trẻ hoặc mã nhận dạng sang mạng quảng cáo | Xem xét loại bỏ luồng chia sẻ này; chỉ dùng giải pháp được phép và giảm dữ liệu tối đa |

### 7.2. Dữ liệu suy luận cũng cần quản trị

Một mô hình có thể tạo ra nhãn như “dễ mất tập trung”, “có nguy cơ bỏ học” hoặc “cần hỗ trợ cảm xúc” từ hành vi. Nhãn được tạo ra từ dữ liệu không trực tiếp nhạy cảm vẫn có thể **gây tác động nhạy cảm** đến trẻ. Không tự suy luận, lưu hoặc chia sẻ các nhãn đó chỉ vì mô hình có khả năng dự đoán.

Trước khi tạo suy luận, cần làm rõ tính cần thiết, cơ sở xử lý, độ tin cậy, hậu quả khi dự đoán sai, người được quyền xem và cơ chế xem xét/chỉnh sửa khi phù hợp. Tránh đưa kết luận tự động vào quyết định quan trọng về trẻ nếu không có quản trị và đánh giá rủi ro phù hợp.

### 7.3. Tối thiểu hóa ngay tại điểm thu thập

~~~mermaid
flowchart LR
    A[Trẻ thực hiện hoạt động học] --> B[Thành phần ứng dụng]
    B --> C{Thông tin nào thật sự cần?}
    C -->|Lưu tiến độ| D[Hồ sơ học tập có quyền giới hạn]
    C -->|Đo chất lượng| E[Tổng hợp chỉ số với độ hạt phù hợp]
    C -->|Không cần| F[Không tạo sự kiện / loại bỏ tại nguồn]
    D --> G[Quản lý thời hạn và xóa]
    E --> H[Kiểm tra nhóm nhỏ và phạm vi chia sẻ]
~~~

Một báo cáo “chỉ có số đếm” vẫn có thể tiết lộ thông tin nếu nhóm quá nhỏ, bảng chồng lấn hoặc nhiều phiên truy vấn cho phép suy ra kết quả của một trẻ. Việc giảm chi tiết, hạn chế truy vấn và đánh giá rủi ro trước khi phát hành là quan trọng. Dữ liệu giả danh **không mặc nhiên là dữ liệu đã ẩn danh**, và việc chỉ cộng nhiễu ngẫu nhiên không tự tạo bảo đảm Differential Privacy.

## 8. Biểu mẫu và mặc định: đừng thu thập vì “sau này có thể cần”

Biểu mẫu đăng ký thường tăng dần số trường theo mỗi lần bổ sung tính năng. Cách thiết kế tốt hơn là **đánh giá riêng từng trường** và chủ động loại bỏ trường không cần.

Ví dụ, một luồng đăng ký ứng dụng luyện đọc có thể cần một mã tài khoản và nhóm trình độ. Nhưng nếu hỏi thêm tên thật, trường đang học, ảnh khuôn mặt, địa chỉ nhà, thông tin sức khỏe hoặc nghề nghiệp của người giám hộ, mỗi trường đó phải có một mục đích cụ thể và phương án bảo vệ riêng.

### Các nguyên tắc giao diện

1. **Ưu tiên trường tùy chọn khi thực sự phù hợp:** nếu không cung cấp một thông tin phụ, người dùng vẫn dùng được chức năng chính.
2. **Không dùng lựa chọn mặc định quá rộng:** không tự đánh dấu chia sẻ cho đối tác hoặc bật profiling nếu điều đó yêu cầu lựa chọn riêng.
3. **Giải thích đúng lúc:** diễn giải vì sao một trường cần thiết, ai nhận, lưu bao lâu và có cách khác không.
4. **Ngôn ngữ phù hợp với trẻ:** câu ngắn, rõ ràng, tránh thuật ngữ gây nhầm; thông báo cho người giám hộ khi cần theo quy định áp dụng.
5. **Không đánh lừa bằng giao diện:** không dùng nút từ chối khó thấy, câu hỏi ép hoặc thông điệp gây áp lực để lấy dữ liệu thừa.
6. **Không dùng trường ẩn để lách mục đích:** một thông tin bị ẩn khỏi form nhưng vẫn được SDK tự thu thập cũng cần được đánh giá như dữ liệu được hỏi trực tiếp.

Việc có được **sự đồng ý** của một bên có thẩm quyền, khi cần, không tự chứng minh dữ liệu thu thập là tối thiểu. Phải kiểm tra sự cần thiết và giới hạn mục đích **trước** khi xem xét cơ chế cho phép xử lý.

## 9. Phân tách vai trò, mục đích và dữ liệu thật sự cần chia sẻ

Trong sản phẩm phục vụ trẻ em, nhiều chủ thể có thể tham gia: trẻ, người giám hộ, giáo viên, chuyên viên hỗ trợ, nhân viên vận hành, nhà cung cấp lưu trữ hoặc nền tảng phân tích. Không phải họ đều cần cùng một bản ghi.

| Vai trò | Thông tin có thể cần | Thông tin nên hạn chế |
| --- | --- | --- |
| Trẻ đang học | Bài học, điểm tiến độ, tùy chọn phục vụ phiên học | Hồ sơ người dùng khác, dữ liệu nội bộ và suy luận nhạy cảm |
| Người giám hộ đủ thẩm quyền | Thông tin cần để quản lý hỗ trợ và quyền theo bối cảnh | Dữ liệu không liên quan hoặc thông tin cần giữ bí mật để bảo vệ trẻ theo quy định |
| Giáo viên/nhân viên hỗ trợ được phân công | Tiến độ hoặc nhu cầu hỗ trợ cần để thực hiện nhiệm vụ | Bệnh án đầy đủ, dữ liệu gia đình hoặc vị trí không liên quan |
| Nhà phân tích | Chỉ số tổng hợp theo mục tiêu nghiên cứu/sản phẩm | Dữ liệu cấp cá nhân, định danh ổn định hoặc suy luận không cần thiết |
| Đối tác công nghệ | Chỉ dữ liệu tối thiểu để cung cấp dịch vụ được giao | Quyền truy cập toàn bộ hồ sơ, dữ liệu cho mục đích quảng cáo độc lập |
| Nhân viên vận hành | Chỉ thông số kỹ thuật và tình trạng sự cố cần thiết | Nội dung học tập, thông điệp riêng tư hoặc thông tin sức khỏe của trẻ |

**Quyền người giám hộ và quyền riêng tư của trẻ không phải lúc nào cũng có cùng phạm vi tuyệt đối.** Tùy tuổi, quy định, loại dịch vụ và an toàn thực tế, cần có quy trình xác định ai được truy cập thông tin nào. Không mặc nhiên cấp tất cả ghi chú nhạy cảm cho bất kỳ người nào tự nhận là phụ huynh; cũng không tự ngăn một người đại diện hợp lệ thực hiện quyền theo pháp luật.

Các biện pháp kỹ thuật có thể gồm **phân quyền theo vai trò và mục đích**, tách vùng dữ liệu nhạy cảm, ghi nhận truy cập cần thiết và sử dụng API chỉ trả những trường phù hợp với người nhận. Mã hóa khi truyền/lưu hỗ trợ bảo vệ nhưng không thay thế kiểm soát quyền giải mã và quyền truy cập.

## 10. Ví dụ xuyên suốt: ứng dụng học tập có chức năng hỗ trợ cá nhân

Giả sử một ứng dụng học đọc cho học sinh có ba yêu cầu:

- Giữ tiến độ để học sinh tiếp tục bài hôm trước.
- Đưa ra bài luyện tập phù hợp mức kỹ năng.
- Cho người được phân công cung cấp hỗ trợ đặc biệt khi một gia đình hoặc cơ sở giáo dục yêu cầu đúng quy trình.

### Thiết kế quá mức

Một phiên bản ban đầu định thu thập đầy đủ họ tên, ngày sinh, tên trường, địa chỉ nhà, lịch sử vị trí, ảnh khuôn mặt, giọng nói mọi phiên, chẩn đoán y tế và tất cả tương tác màn hình, rồi chuyển toàn bộ cho dịch vụ analytics.

Thiết kế này có nhiều vấn đề: dữ liệu quá rộng so với mục tiêu lưu tiến độ; trường nhạy cảm được thu từ tất cả trẻ dù chỉ một số trường hợp cần hỗ trợ; định danh và hành vi bị lan sang analytics; chi phí kiểm soát xóa và quyền truy cập tăng mạnh.

### Thiết kế theo từng chức năng

| Chức năng | Dữ liệu tối thiểu đề xuất | Quyền truy cập và thời hạn |
| --- | --- | --- |
| Lưu tiến độ | Mã hồ sơ được kiểm soát, mã bài, trạng thái hoàn thành, mức kỹ năng | Chỉ chủ tài khoản và người được phân quyền; giữ trong thời gian cung cấp chức năng |
| Phân nhóm nội dung | Nhóm cấp độ phù hợp thay vì ngày sinh đầy đủ, nếu đủ yêu cầu | Giới hạn người đọc và xem lại khi chuyển giai đoạn |
| Luyện phát âm | Âm thanh của đoạn luyện tập khi trẻ chủ động bật | Ưu tiên xử lý tại máy nếu khả thi; nếu phải gửi server, chỉ lưu đủ cho phản hồi |
| Hỗ trợ đặc biệt | Loại điều chỉnh học tập cần thực hiện, qua quy trình riêng | Chỉ chuyên viên/người có nhiệm vụ; không mặc định chia sẻ cho analytics |
| Thống kê chất lượng | Số lượt hoàn thành và chỉ số lỗi được tổng hợp | Rà soát nhóm nhỏ, không cần tên hoặc nhật ký mọi thao tác |

### Bản ghi tiến độ tối giản

Ví dụ JSON sau chỉ mô tả dữ liệu **minh họa**, không phải thiết kế nhận dạng hoàn chỉnh cho hệ thống thật:

~~~json
{
  "progress_ref": "progress-demo-042",
  "lesson_id": "reading-lesson-03",
  "skill_level": "level-b",
  "completion_state": "completed"
}
~~~

Trường progress_ref vẫn có thể liên kết tới một trẻ trong hệ thống, vì vậy cần bảo vệ như dữ liệu có khả năng nhận dạng. Đừng đưa email, địa chỉ, thông tin sức khỏe hay bản ghi âm vào một đối tượng tiến độ chỉ để “dễ dùng về sau”.

Với hoạt động hỗ trợ đặc biệt, có thể lưu một yêu cầu điều chỉnh như “cần giao diện chữ lớn” thay vì hồ sơ chẩn đoán chi tiết, **nếu** thông tin đó đủ để thực hiện dịch vụ an toàn và đúng yêu cầu. Nếu bắt buộc xử lý dữ liệu sức khỏe cụ thể, phải có mục đích riêng, giới hạn người đọc, thời hạn và đánh giá tác động phù hợp; không giả định tất cả trường hợp có thể thay bằng một nhãn chung.

## 11. Thực thi tối thiểu hóa trong API, dữ liệu lưu và log

Chính sách trên giấy không đủ nếu server vẫn trả toàn bộ thông tin cho ứng dụng khách hoặc thư viện ghi log nguyên request. Nên thiết kế **danh sách trường được phép (allowlist)** từ phía máy chủ và kiểm tra hợp đồng dữ liệu.

### 11.1. Ví dụ Python: xây dựng bản ghi tiến độ theo allowlist

~~~python
def build_progress_record(
    authenticated_progress_ref: str,
    lesson_id: str,
    skill_level: str,
    completion_state: str,
) -> dict:
    """Ví dụ: chỉ tạo các trường cần cho lưu tiến độ."""
    allowed_states = {"started", "in_progress", "completed"}
    if completion_state not in allowed_states:
        raise ValueError("Invalid completion state")

    return {
        "progress_ref": authenticated_progress_ref,
        "lesson_id": lesson_id,
        "skill_level": skill_level,
        "completion_state": completion_state,
    }


def test_progress_record_excludes_sensitive_extras():
    # Những trường ngoài mục đích không được đưa vào record.
    source = {
        "lesson_id": "reading-lesson-03",
        "skill_level": "level-b",
        "completion_state": "completed",
        "date_of_birth": "CHILD_DOB_CANARY",
        "health_note": "PRIVATE_HEALTH_CANARY",
        "precise_location": "GPS_CANARY",
    }

    result = build_progress_record(
        authenticated_progress_ref="progress-demo-042",
        lesson_id=source["lesson_id"],
        skill_level=source["skill_level"],
        completion_state=source["completion_state"],
    )

    assert set(result) == {
        "progress_ref",
        "lesson_id",
        "skill_level",
        "completion_state",
    }
    assert "health_note" not in result
    assert "date_of_birth" not in result
    assert "precise_location" not in result
~~~

**Giới hạn:** đây là minh họa cho phép ánh xạ trường, chưa phải toàn bộ API bảo mật. Trong hệ thống thật, authenticated_progress_ref **phải được xác định và kiểm tra quyền ở server**, không tin một mã do ứng dụng khách tùy ý gửi. Cần kiểm tra lesson_id thuộc phạm vi hợp lệ, chuẩn hóa và giới hạn kích thước input, xác thực schema, bảo vệ kho lưu và tránh ghi dữ liệu nguồn thừa vào log. Một trường có tên hợp lệ vẫn có thể bị lạm dụng để chứa thông tin nhạy cảm.

### 11.2. Kiểm tra cả dữ liệu “ẩn” khỏi giao diện

Hãy rà soát request/response API, header, query string, message queue, event payload, crash report, telemetry, cache, database và bản xuất CSV. Việc ẩn một trường trên giao diện không loại bỏ giá trị đó khỏi phản hồi mạng. Việc hash tên hoặc email cũng không tự làm dữ liệu trở thành ẩn danh.

Với SDK analytics, quảng cáo hoặc dịch vụ AI bên ngoài, cần kiểm tra dữ liệu được gửi thực tế, các mục đích độc lập của nhà cung cấp, phạm vi bên nhận và nghĩa vụ chia sẻ theo quy định áp dụng. Không mặc định một công cụ trở nên “cần thiết” chỉ vì SDK được nhúng sẵn trong ứng dụng.

## 12. Lưu giữ, xóa và hạn chế sử dụng tiếp

Giảm thu thập phải đi cùng **giảm lưu giữ** và **giảm phát tán**. Nếu dữ liệu chỉ cần để xử lý một yêu cầu, không nên giữ vô thời hạn hoặc nhân bản sang báo cáo không có mục đích rõ ràng.

| Dữ liệu | Nguyên tắc thời hạn | Kiểm soát cần có |
| --- | --- | --- |
| Dữ liệu nhập tạm trong một bài học | Chỉ giữ đến khi hoàn tất xử lý, trừ khi người dùng yêu cầu lưu theo chức năng | Dọn cache và bản tạm; tránh log raw input |
| Tiến độ học | Trong thời gian thực sự phục vụ tài khoản/chương trình và nghĩa vụ liên quan | Quyền truy cập theo tài khoản, xóa hoặc xuất theo yêu cầu hợp lệ |
| Ảnh/âm thanh nộp bài | Chỉ giữ đủ để đánh giá/phản hồi, theo phạm vi đã thông báo | Chặn sử dụng lại cho huấn luyện mô hình nếu không có mục đích/căn cứ phù hợp |
| Dữ liệu hỗ trợ cá nhân đặc biệt | Thời hạn và điều kiện riêng theo nhu cầu hỗ trợ hoặc nghĩa vụ | Phân quyền chặt, rà soát khi nhu cầu hỗ trợ kết thúc |
| Log kỹ thuật | Mức tối thiểu cần vận hành và phát hiện sự cố | Không chứa dữ liệu nhạy cảm nếu không cần; giới hạn quyền và thời hạn |
| Backup và bản sao | Thời hạn và quy trình phục hồi đã xác định | Kiểm soát dữ liệu quay lại sau khôi phục, lịch hết hạn và quyền truy cập |
| Chỉ số tổng hợp | Độ hạt phù hợp để dùng lâu dài nếu rủi ro đã được đánh giá | Kiểm tra suy luận nhóm nhỏ và khả năng nối với nguồn khác |

### Khi có yêu cầu về quyền dữ liệu

Tùy quy định, trẻ và/hoặc người đại diện hợp lệ có thể có quyền yêu cầu truy cập, chỉnh sửa, xóa, hạn chế xử lý hoặc các quyền khác. Hệ thống nên biết dữ liệu nằm ở đâu: hồ sơ chính, thiết bị người dùng, cache, job nền, đối tác, bản sao phân tích và backup. Một yêu cầu xóa không hoàn tất chỉ vì đã xóa một hàng trong cơ sở dữ liệu chính.

Trường hợp cần lưu giữ theo một nghĩa vụ pháp lý hoặc vì sự an toàn, phải giải thích và quản lý phạm vi ngoại lệ phù hợp. Tránh hứa xóa tức thì trên mọi bản sao nếu hệ thống có backup bất đồng bộ hoặc dữ liệu đã được cung cấp cho bên khác.

## 13. Mở rộng đánh giá rủi ro: khi “ít dữ liệu” vẫn chưa đủ

Không phải cứ thu thập ít trường là chắc chắn không có tác động lớn. Một giá trị có độ nhạy cao hoặc một kết quả suy luận sai vẫn có thể gây hại. Hãy đánh giá:

- **Bản chất dữ liệu:** sức khỏe, thông tin gia đình, vị trí, sinh trắc học hay hồ sơ hành vi.
- **Nhóm đối tượng:** độ tuổi, khả năng tự hiểu và kiểm soát, hoàn cảnh dễ bị tổn thương, bối cảnh trường học hoặc y tế.
- **Mục đích và tính cần thiết:** dịch vụ cơ bản, hỗ trợ an toàn, đánh giá kết quả hay profiling thương mại.
- **Phạm vi truy cập/chia sẻ:** nội bộ, người giám hộ đủ thẩm quyền, giáo viên, chuyên viên, đối tác hoặc công chúng.
- **Hậu quả:** mất an toàn, kỳ thị, đánh giá sai khả năng, tổn hại danh dự hoặc ảnh hưởng cơ hội lâu dài.
- **Tính kết hợp:** dữ liệu bên ngoài, bản ghi lịch sử, định danh ổn định, nhóm nhỏ hoặc các mô hình suy luận có thể nâng khả năng nhận dạng.
- **Thời hạn và quy mô:** số trẻ liên quan, số nguồn dữ liệu, thời gian lưu, số consumer hoặc đối tác nhận.

Nếu hoạt động xử lý có mức rủi ro cao, cần thực hiện **đánh giá tác động quyền riêng tư (DPIA hoặc cơ chế tương đương)** theo quy định và quy trình áp dụng. Kết quả đánh giá nên dẫn tới quyết định cụ thể: bỏ trường, giới hạn đối tượng, đổi cách triển khai, bổ sung biện pháp bảo vệ hoặc ngừng xử lý một mục đích.

### Lưu ý về sử dụng AI

Không đưa bản ghi âm, hình ảnh, nội dung học tập hoặc hồ sơ trẻ vào dịch vụ AI/ML chỉ vì có thể nâng chất lượng mô hình. Phải xác định mục đích, quyền xử lý, điều kiện chia sẻ, cơ chế lưu và khả năng nhà cung cấp sử dụng dữ liệu cho mục đích riêng. Khi có thể, cân nhắc xử lý tại máy, loại định danh không cần, giảm độ hạt, sử dụng dữ liệu giả lập cho thử nghiệm và kiểm tra nguy cơ mô hình ghi nhớ dữ liệu huấn luyện.

## 14. Quy trình phối hợp sản phẩm, kỹ thuật và quyền riêng tư

Một luồng thay đổi tính năng liên quan đến trẻ em nên có các điểm kiểm soát sau:

~~~mermaid
flowchart TD
    A[Đề xuất chức năng] --> B[Định nghĩa mục đích và người dùng]
    B --> C[Liệt kê trường và luồng dữ liệu dự kiến]
    C --> D{Có trường nào có thể bỏ hoặc giảm?}
    D -- Có --> E[Thiết kế lại biểu mẫu, API, sự kiện và SDK]
    E --> C
    D -- Không --> F[Đánh giá căn cứ, quyền, rủi ro và thời hạn]
    F --> G[Thiết kế quyền truy cập, chia sẻ và xóa]
    G --> H[Kiểm thử end-to-end với dữ liệu giả]
    H --> I{Có thu thập vượt mục đích?}
    I -- Có --> E
    I -- Không --> J[Phê duyệt, triển khai và giám sát thay đổi]
~~~

Nên phân công:

| Vai trò | Trách nhiệm thực tế |
| --- | --- |
| Product owner | Chứng minh mục đích và giá trị chức năng, lựa chọn mức dữ liệu tối thiểu |
| UX/content | Thiết kế form, thông báo và lựa chọn dễ hiểu, phù hợp nhóm tuổi/người đại diện |
| Kỹ thuật ứng dụng | Áp dụng field allowlist, giảm quyền thiết bị, hạn chế cache, bảo vệ API và log |
| Data/analytics | Chỉ xin dữ liệu đủ cho chỉ số, hạn chế định danh và đánh giá suy luận nhóm nhỏ |
| Bảo mật và quyền riêng tư | Phân loại rủi ro, đánh giá tác động, quyền truy cập, chia sẻ, yêu cầu và nghĩa vụ xử lý |
| Vận hành/hỗ trợ | Thực hiện thời hạn lưu/xóa, tiếp nhận yêu cầu và phát hiện các luồng dữ liệu thừa |

Quyết định cần ghi lại: **trường dữ liệu, mục đích, lý do không thể giảm thêm, bên nhận, thời hạn, chủ sở hữu, kiểm thử và điều kiện đánh giá lại**. Khi mục đích đổi, thêm SDK, mở thị trường mới hoặc chia sẻ cho đối tác mới, phải rà soát quyết định trước đây.

## 15. Ma trận kiểm thử giảm thu thập dữ liệu nhạy cảm

Các phép thử nên dùng **dữ liệu giả lập có dấu nhận diện (canary)** trong môi trường được phép. Không dùng dữ liệu thật của trẻ chỉ để chứng minh ứng dụng có thể làm lộ thông tin.

| Mã | Kịch bản | Kết quả mong đợi |
| --- | --- | --- |
| MIN-01 | Tạo tài khoản cơ bản không khai ngày sinh chính xác nếu không cần | Đăng ký hoạt động theo quy trình tuổi phù hợp, không tự bắt buộc dữ liệu thừa |
| MIN-02 | Bỏ qua một trường tùy chọn | Vẫn sử dụng được chức năng không phụ thuộc trường đó |
| MIN-03 | Mở bài học không dùng camera/microphone | Không yêu cầu quyền hoặc thu dữ liệu camera/microphone |
| MIN-04 | Từ chối quyền vị trí khi chức năng không thực sự cần | Có lựa chọn không cần GPS, không gửi tọa độ ngầm |
| MIN-05 | Nộp ảnh bài tập | Chỉ tệp được chọn đi qua luồng xử lý; metadata thừa được xử lý theo thiết kế |
| MIN-06 | Gửi sự kiện hoàn thành bài | Payload theo allowlist, không chứa ngày sinh, địa chỉ, ghi chú sức khỏe hay canary |
| MIN-07 | Bật/tắt các SDK analytics hoặc quảng cáo | Chỉ hoạt động trong phạm vi được phép; không thu thập thêm thông tin trẻ ngoài mục đích |
| MIN-08 | Nhân viên không được phân quyền đọc hồ sơ hỗ trợ | API từ chối, phản hồi lỗi và log không làm lộ thông tin |
| MIN-09 | Trẻ/người đại diện hợp lệ yêu cầu xóa | Dữ liệu liên quan được xác định và xử lý ở nguồn, cache, bản sao, đối tác theo phạm vi áp dụng |
| MIN-10 | Tạo báo cáo theo lớp/trường | Có biện pháp với nhóm nhỏ và lát cắt có thể nhận dạng |
| MIN-11 | Thêm một trường mới vào model người dùng | Event, API và export cũ không tự đưa trường mới ra ngoài |
| MIN-12 | Gặp lỗi mạng, retry hoặc crash | Log, crash report và queue không chứa thông tin nhạy cảm hoặc payload thô |
| MIN-13 | Mở tính năng hỗ trợ đặc biệt | Chỉ thu thông tin đúng nhiệm vụ, tách quyền và thời hạn khỏi hồ sơ chung |
| MIN-14 | Thay đổi SDK, mục đích phân tích hoặc nhà cung cấp | Có rà soát trường, bên nhận và quyền trước khi phát hành |
| MIN-15 | Xử lý nội dung bằng mô hình AI | Không chuyển dữ liệu trẻ cho bên xử lý không được đánh giá hoặc vượt phạm vi cho phép |

### Mẫu ca kiểm thử

**Given:** tài khoản kiểm thử có hồ sơ giả và một trường health_note chứa chuỗi "PRIVATE_CHILD_CANARY_042".  
**When:** người dùng chỉ thực hiện bài đọc và hệ thống gửi sự kiện hoàn thành bài.  
**Then:** API và event phân tích chỉ chứa dữ liệu theo hợp đồng tiến độ; **không** có trường health_note, chuỗi canary hoặc dữ liệu suy ra từ trường đó. Log, trace, queue, bản xuất và telemetry cũng phải được kiểm tra trong phạm vi luồng.

Kết quả “không thấy canary” chỉ chứng minh **không phát hiện dấu đó tại các điểm đã kiểm tra**. Cần kết hợp đánh giá schema, mục đích, định danh gián tiếp, nguồn bên thứ ba và hành vi khi có lỗi; không được tuyên bố toàn bộ hệ thống đã ẩn danh hoặc loại bỏ mọi khả năng rò rỉ.

## 16. Bài tập áp dụng

**Tình huống A – ứng dụng học tập:** đội sản phẩm muốn biết chủ đề đọc hiểu nào khó nhất đối với học sinh tiểu học. Họ đề xuất lưu mỗi lần nhấn, ảnh khuôn mặt, trường học, ngày sinh, tên thật, thời gian đến mili giây và định danh quảng cáo.

Hãy đề xuất một bộ dữ liệu tối thiểu, giải thích trường nào cần bỏ và cách tránh suy luận về cá nhân từ kết quả phân tích.

*Gợi ý:* có thể đo chỉ số hoàn thành hoặc lỗi theo chủ đề, ở độ hạt và nhóm đủ lớn; không cần ảnh, GPS, định danh quảng cáo hoặc hồ sơ sức khỏe. Nếu phải dùng dữ liệu cấp cá nhân để tính tiến độ, giới hạn trong môi trường có quyền và chỉ xuất báo cáo đã được đánh giá rủi ro.

**Tình huống B – hỗ trợ học sinh:** một trường muốn học sinh cần hỗ trợ thị giác được hiển thị chữ lớn, nhưng đề xuất yêu cầu mọi học sinh tải lên giấy xác nhận y tế. Có giải pháp nào ít xâm phạm hơn mà vẫn đáp ứng nhu cầu?

*Gợi ý:* tính năng chọn kích thước chữ thường có thể cung cấp mà không cần chẩn đoán hay giấy tờ. Khi một loại hỗ trợ thực sự đòi hỏi thông tin chuyên môn theo quy trình, chỉ thu trường phù hợp từ nhóm cần hỗ trợ và phân quyền riêng.

**Tình huống C – chia sẻ cho bên thứ ba:** ứng dụng ghi âm luyện phát âm đã tạo kết quả chấm điểm. Nhà cung cấp AI đề nghị giữ toàn bộ âm thanh vô hạn để cải thiện mô hình chung. Những câu hỏi nào cần được trả lời trước khi cho phép?

*Gợi ý:* đánh giá lại mục đích và sự cần thiết, căn cứ xử lý, độ nhạy âm thanh, vai trò nhà cung cấp, điều kiện huấn luyện lại, thời hạn, quyền của trẻ/người đại diện và lựa chọn xử lý tại máy hoặc giữ chỉ số kết quả. Không tự mở rộng từ mục đích “chấm bài” sang “huấn luyện mô hình” nếu chưa có cơ sở phù hợp.

## 17. Danh sách kiểm tra trước khi phát hành

- [ ] Có bảng liệt kê từng trường dữ liệu, mục đích cụ thể, chủ sở hữu và đối tượng nhận.
- [ ] Đã bỏ các trường không cần; thử phương án độ hạt thấp hơn hoặc chỉ thu khi người dùng yêu cầu.
- [ ] Độ tuổi và cơ chế đại diện/đồng ý đã được xác định theo quy định áp dụng, không dùng ngưỡng tuổi tự suy đoán.
- [ ] Dữ liệu sức khỏe, vị trí, khuôn mặt, giọng nói, hoàn cảnh gia đình và dữ liệu suy luận được đánh giá riêng.
- [ ] Các quyền camera, microphone, vị trí, ảnh và danh bạ chỉ được hỏi đúng chức năng cần dùng và giới hạn phạm vi.
- [ ] API, event, SDK, telemetry, log và export sử dụng allowlist hoặc kiểm soát tương đương; không vô tình gửi nguyên hồ sơ.
- [ ] Analytics được thiết kế theo chỉ số cần thiết, hạn chế lịch sử cấp cá nhân, định danh ổn định và nguy cơ suy luận nhóm nhỏ.
- [ ] Công cụ AI, quảng cáo và đối tác không nhận dữ liệu trẻ ngoài mục đích/căn cứ xử lý được phê duyệt.
- [ ] Quyền xem của trẻ, người đại diện, giáo viên, nhân viên hỗ trợ và các bên khác được xác định đúng bối cảnh.
- [ ] Biểu mẫu và thông báo minh bạch, dễ hiểu, tránh mặc định ép người dùng chia sẻ dữ liệu phụ.
- [ ] Có thời hạn lưu, quyền truy cập và quy trình xóa cho dữ liệu nguồn, cache, bản xuất, log, backup và bên nhận.
- [ ] Cơ chế thực hiện quyền của chủ thể dữ liệu, sửa sai và xử lý ngoại lệ được xem xét từ khâu thiết kế.
- [ ] Đã đánh giá tác động quyền riêng tư khi rủi ro yêu cầu và ghi lại quyết định giảm dữ liệu cụ thể.
- [ ] Có test tự động và end-to-end với dữ liệu giả lập, bao gồm các nhánh lỗi và những thay đổi schema/SDK.
- [ ] Khi mục đích, khu vực pháp lý, mô hình AI hoặc đối tác thay đổi, quy trình rà soát dữ liệu được kích hoạt lại.

**Ghi nhớ:** bảo vệ quyền riêng tư của trẻ em bắt đầu từ câu hỏi **“chúng ta thực sự cần biết điều gì để cung cấp chức năng này?”**. Thu thập ít hơn, đúng lúc hơn và ít chi tiết hơn giúp giảm nguy cơ bị lộ, bị theo dõi và bị dùng sai mục đích. Những dữ liệu vẫn cần xử lý phải đi kèm minh bạch, phân quyền, lưu giữ có giới hạn, khả năng thực hiện quyền của chủ thể và đánh giá rủi ro tương xứng.
