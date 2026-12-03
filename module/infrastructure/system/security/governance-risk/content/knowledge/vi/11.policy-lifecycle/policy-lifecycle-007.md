# Xử lý vi phạm policy

Chính sách bảo mật đặt ra yêu cầu và giới hạn mà nhân viên, quản lý, nhà thầu và các bên liên quan phải tuân thủ. Trong vận hành, tổ chức có thể phát hiện một người dùng chia sẻ dữ liệu sai quy định, một quản trị viên bỏ qua bước phê duyệt thay đổi, một nhóm không rà soát quyền đúng hạn hoặc một nhà cung cấp truy cập hệ thống ngoài phạm vi được cho phép. Những tình huống này cần được tiếp nhận, đánh giá và xử lý nhất quán.

**Xử lý vi phạm policy** là quá trình nhận diện, ghi nhận, phân loại, ngăn chặn, điều tra, khắc phục và theo dõi hành vi hoặc tình trạng không đáp ứng yêu cầu của chính sách bảo mật. Mục tiêu là giảm rủi ro đối với tài sản và hoạt động, khôi phục trạng thái kiểm soát, xác định nguyên nhân, xử lý trách nhiệm phù hợp và ngăn tái diễn.

Trong SECURITY_GOVERNANCE_RISK, xử lý vi phạm phải kết nối với đánh giá rủi ro, trách nhiệm của chủ sở hữu, khẩu vị rủi ro, quản lý ngoại lệ và bằng chứng phục vụ quyết định, kiểm toán. Cách xử lý cần công bằng, tương xứng với mức độ ảnh hưởng và dựa trên thông tin đã xác minh.

## 1. Vi phạm policy là gì?

Vi phạm policy xảy ra khi một hành động, thiếu sót hoặc trạng thái vận hành không đáp ứng yêu cầu bắt buộc của chính sách đang có hiệu lực và áp dụng cho đối tượng đó. Vi phạm có thể là cố ý hoặc vô ý, do cá nhân, nhóm, nhà cung cấp hoặc do thiết kế quy trình và kiểm soát không phù hợp.

Ví dụ:

- Nhân viên gửi tệp chứa dữ liệu khách hàng đến địa chỉ cá nhân dù chính sách cấm chia sẻ qua kênh chưa được phê duyệt.
- Quản trị viên sử dụng tài khoản dùng chung hoặc chia sẻ mật khẩu trái với chính sách quản lý danh tính.
- Nhóm phát triển đưa thay đổi lên môi trường sản xuất khi chưa hoàn tất phê duyệt và kiểm thử bắt buộc.
- Đơn vị không thu hồi quyền truy cập sau khi nhân viên chuyển vị trí hoặc kết thúc hợp đồng.
- Nhà cung cấp truy cập dữ liệu ngoài phạm vi, thời hạn hoặc mục đích được phê duyệt.
- Chủ sở hữu kiểm soát không thực hiện rà soát định kỳ theo yêu cầu.

Không phải mọi sự cố an toàn thông tin đều là vi phạm policy. Một cuộc tấn công có thể xảy ra dù mọi người đã tuân thủ chính sách. Ngược lại, một vi phạm có thể chưa gây ra sự cố hoặc tổn thất nhưng vẫn làm tăng rủi ro và cần được xử lý.

### Phân biệt các khái niệm liên quan

| Khái niệm | Ý nghĩa | Ví dụ |
|---|---|---|
| Vi phạm policy | Không đáp ứng yêu cầu bắt buộc trong chính sách áp dụng | Chia sẻ thông tin xác thực cho người khác |
| Không phù hợp (nonconformity) | Không đáp ứng một yêu cầu đã xác định; có thể liên quan đến chính sách, tiêu chuẩn, quy trình hoặc nghĩa vụ khác | Quy trình rà soát quyền không được thực hiện theo lịch |
| Sự cố an toàn thông tin | Sự kiện hoặc chuỗi sự kiện gây ảnh hưởng hoặc đe dọa tính bảo mật, toàn vẹn hay sẵn sàng | Tài khoản bị chiếm đoạt và dữ liệu bị truy cập trái phép |
| Điểm yếu kiểm soát | Thiết kế hoặc vận hành kiểm soát không đủ để giảm rủi ro | Hệ thống cho phép tài khoản dùng chung mà không có truy vết cá nhân |
| Ngoại lệ được phê duyệt | Sai khác được cho phép có điều kiện, đúng thẩm quyền và thời hạn | Tạm thời dùng phương thức xác thực thay thế trong thời gian nâng cấp |
| Hành vi đáng ngờ | Dấu hiệu cần xác minh, chưa đủ căn cứ kết luận vi phạm | Nhật ký cho thấy đăng nhập ngoài giờ từ vị trí bất thường |

Một ngoại lệ hợp lệ không được tự động coi là vi phạm trong phạm vi và thời hạn đã được duyệt. Tuy nhiên, nếu điều kiện ngoại lệ bị vi phạm, hết hạn mà chưa gia hạn hoặc không còn phù hợp với mức rủi ro, tổ chức cần đánh giá và xử lý theo quy trình.

## 2. Nguyên tắc xử lý vi phạm

### Bảo vệ con người, tài sản và hoạt động trước

Khi có nguy cơ đang tiếp diễn, ưu tiên ngăn truy cập trái phép, hạn chế lan rộng, bảo vệ dữ liệu và duy trì dịch vụ thiết yếu. Việc điều tra và xác định trách nhiệm cần được tiến hành song song hoặc sau khi tình huống đã được kiểm soát ở mức cần thiết.

### Công bằng và dựa trên bằng chứng

Không kết luận chỉ dựa trên tin đồn, suy đoán hoặc một cảnh báo tự động. Cần xác minh yêu cầu áp dụng, hành động thực tế, bối cảnh, bằng chứng và giải trình của các bên liên quan. Người bị phản ánh cần được đối xử tôn trọng và có cơ hội cung cấp thông tin theo quy trình của tổ chức.

### Tương xứng với rủi ro và mức độ vi phạm

Mức độ xử lý phải cân nhắc tác động, phạm vi, khả năng tái diễn, tính cố ý, mức độ hợp tác, lịch sử vi phạm và nghĩa vụ liên quan. Sai sót vô ý do hướng dẫn khó hiểu có thể cần đào tạo hoặc cải tiến quy trình; hành vi cố ý lạm dụng quyền hoặc che giấu bằng chứng có thể cần chuyển cấp và xử lý nghiêm hơn.

### Bảo mật và giới hạn thông tin

Thông tin về vi phạm, người liên quan, dữ liệu khách hàng và kết quả điều tra chỉ được chia sẻ với người có nhu cầu công việc hợp lệ. Hồ sơ cần được bảo vệ theo phân loại thông tin và quy định lưu giữ của tổ chức.

### Phân định trách nhiệm và tránh xung đột lợi ích

Người tiếp nhận, người điều tra, chủ sở hữu rủi ro, người quyết định biện pháp khắc phục và người quyết định kỷ luật có thể là các vai trò khác nhau. Nếu người bị phản ánh hoặc người quản lý trực tiếp có liên quan, cần chuyển việc xử lý đến người độc lập hơn theo quy chế.

### Không trả đũa người báo cáo thiện chí

Người báo cáo dấu hiệu vi phạm một cách thiện chí cần được bảo vệ theo chính sách và quy định áp dụng. Hành vi trả đũa, đe dọa hoặc gây bất lợi cho người báo cáo phải được xem xét như một vấn đề riêng.

### Có thể truy vết và học hỏi

Mỗi bước cần có người chịu trách nhiệm, thời điểm, quyết định, căn cứ và kết quả. Mục tiêu không chỉ là đóng một vụ việc mà còn xác định nguyên nhân hệ thống và cải thiện chính sách, quy trình hoặc kiểm soát.

## 3. Nguồn phát hiện và kênh tiếp nhận

Vi phạm có thể được phát hiện qua nhiều nguồn. Tổ chức cần xác định kênh tiếp nhận rõ ràng, dễ sử dụng và có cơ chế chuyển đúng đầu mối.

| Nguồn phát hiện | Dấu hiệu hoặc thông tin có thể nhận được |
|---|---|
| Giám sát an toàn thông tin | Truy cập bất thường, truyền dữ liệu trái phép, hành vi đặc quyền đáng ngờ |
| Quản lý và chủ sở hữu quy trình | Bỏ qua bước phê duyệt, sử dụng sai quy trình hoặc thiếu bằng chứng |
| Nhân viên và nhà thầu | Báo cáo hành vi, sai sót hoặc yêu cầu không phù hợp |
| Kiểm toán nội bộ và kiểm soát tuân thủ | Phát hiện không phù hợp, kiểm soát không vận hành hoặc ngoại lệ quá hạn |
| Rà soát quyền truy cập | Quyền vượt nhu cầu, tài khoản không có chủ sở hữu hoặc chưa thu hồi |
| Quản lý nhà cung cấp | Vi phạm điều khoản bảo mật, truy cập ngoài phạm vi hoặc không báo cáo sự cố |
| Khách hàng và đối tác | Phản ánh về xử lý dữ liệu, bảo mật dịch vụ hoặc hành vi nhân viên |
| Công cụ quản lý cấu hình và lỗ hổng | Thiết lập sai baseline, phần mềm không được phép hoặc bản vá quá hạn |

Các kênh báo cáo có thể gồm hệ thống ticket, cổng báo cáo sự cố, đường dây hỗ trợ, đầu mối quản lý, bộ phận an toàn thông tin, tuân thủ hoặc kênh tố giác được tổ chức thiết lập. Cần cho phép báo cáo khẩn cấp khi rủi ro đang diễn ra.

### Thông tin tối thiểu khi tiếp nhận

Người tiếp nhận nên ghi nhận:

1. Thời điểm phát hiện và thời điểm sự việc được cho là đã xảy ra.
2. Người hoặc đơn vị báo cáo, nếu họ đồng ý cung cấp thông tin.
3. Mô tả hành động hoặc tình trạng nghi ngờ.
4. Chính sách, yêu cầu hoặc quy trình có thể bị vi phạm.
5. Tài sản, hệ thống, dữ liệu, khách hàng hoặc dịch vụ liên quan.
6. Tác động đã biết, nguy cơ đang tiếp diễn và mức độ khẩn cấp.
7. Bằng chứng ban đầu, nguồn dữ liệu và nơi lưu trữ.
8. Hành động tức thời đã thực hiện và đầu mối đã được thông báo.

Không yêu cầu người báo cáo tự điều tra hoặc thu thập dữ liệu nhạy cảm vượt quá quyền hạn. Người tiếp nhận cần bảo toàn thông tin ban đầu và chuyển cho nhóm có trách nhiệm.

## 4. Phân loại mức độ và ưu tiên xử lý

Phân loại giúp xác định tốc độ phản ứng, cấp báo cáo, mức điều tra và nguồn lực cần thiết. Tổ chức nên định nghĩa tiêu chí và thời hạn nội bộ trước khi có sự việc.

### Các yếu tố đánh giá

- **Tác động:** ảnh hưởng đến bảo mật, toàn vẹn, sẵn sàng, quyền riêng tư, tài chính, khách hàng, con người, uy tín và nghĩa vụ pháp lý.
- **Phạm vi:** số lượng tài sản, hệ thống, bản ghi, người dùng, đơn vị hoặc nhà cung cấp bị ảnh hưởng.
- **Tính tiếp diễn:** hành vi đang diễn ra, đã dừng hay có thể tái diễn ngay.
- **Khả năng khai thác:** quyền truy cập, mức phơi lộ, mức độ dễ dàng lặp lại và cơ hội lan rộng.
- **Tính cố ý:** dấu hiệu vô ý, thiếu năng lực, cẩu thả, cố ý vi phạm hoặc che giấu.
- **Mức nhạy cảm:** dữ liệu cá nhân, thông tin xác thực, bí mật kinh doanh hoặc dịch vụ trọng yếu.
- **Lịch sử:** vi phạm lặp lại, cảnh báo trước đó hoặc biện pháp khắc phục không hiệu quả.
- **Nghĩa vụ:** thời hạn thông báo, yêu cầu hợp đồng, quy định ngành và yêu cầu nội bộ.

### Mô hình phân loại tham khảo

| Mức | Đặc điểm điển hình | Hướng xử lý |
|---|---|---|
| Nghiêm trọng | Nguy cơ hoặc tác động lớn đến dữ liệu nhạy cảm, hệ thống trọng yếu, nhiều khách hàng; hành vi đang tiếp diễn hoặc có dấu hiệu cố ý | Kích hoạt quy trình sự cố khi phù hợp; ngăn chặn ngay; báo cáo cấp có thẩm quyền và các chức năng cần thiết |
| Cao | Vi phạm có ảnh hưởng đáng kể, quyền đặc quyền hoặc kiểm soát trọng yếu bị bỏ qua, có khả năng lan rộng | Ưu tiên điều tra, áp dụng biện pháp hạn chế và lập kế hoạch khắc phục có thời hạn ngắn |
| Trung bình | Phạm vi giới hạn, tác động kiểm soát được, chưa có dấu hiệu tổn thất lớn | Điều tra theo quy trình chuẩn, sửa sai, đánh giá nguyên nhân và theo dõi |
| Thấp | Sai sót đơn lẻ, tác động nhỏ, không có dấu hiệu dữ liệu hoặc dịch vụ bị ảnh hưởng đáng kể | Ghi nhận, hướng dẫn hoặc đào tạo, sửa quy trình và theo dõi tái diễn |

Mức trên là ví dụ. Tổ chức cần xây dựng ngưỡng, thời gian phản hồi và tuyến báo cáo phù hợp với quy mô, ngành nghề và nghĩa vụ. Một vi phạm có tác động nhỏ nhưng liên quan đến nghĩa vụ bắt buộc hoặc có dấu hiệu che giấu có thể cần chuyển cấp.

### Phân biệt phân loại vi phạm và phân loại sự cố

Nếu vi phạm đã gây ra hoặc có thể gây ra sự cố an toàn thông tin, cần đánh giá theo cả quy trình xử lý vi phạm và quy trình ứng phó sự cố. Hai quy trình có mục tiêu khác nhau nhưng phải phối hợp. Quy trình sự cố tập trung hạn chế tác động và khôi phục; quy trình vi phạm tập trung xác định yêu cầu bị vi phạm, trách nhiệm, khắc phục và cải tiến. Không được trì hoãn biện pháp ứng phó chỉ để chờ kết luận về lỗi cá nhân.

## 5. Quy trình xử lý vi phạm policy

Một quy trình hoàn chỉnh có thể triển khai qua các bước sau.

### Bước 1: Tiếp nhận và ghi nhận

Ghi nhận thông tin ban đầu vào hệ thống quản lý vụ việc, cấp mã định danh, thời điểm và người tiếp nhận. Xác nhận kênh liên lạc phù hợp với người báo cáo và thông báo rằng thông tin sẽ được xử lý theo quy trình bảo mật.

Nếu thông tin chưa đầy đủ, có thể yêu cầu bổ sung nhưng không được bỏ qua dấu hiệu nguy cơ nghiêm trọng chỉ vì thiếu một số trường. Cần ghi rõ đâu là thông tin đã xác minh và đâu là nhận định ban đầu.

### Bước 2: Sàng lọc và xác định phạm vi

Xác định chính sách hoặc yêu cầu nào có thể bị vi phạm, đối tượng và tài sản liên quan, nguy cơ đang tiếp diễn, khả năng ảnh hưởng đến dữ liệu hoặc dịch vụ và các quy trình cần kích hoạt. Kiểm tra xem có ngoại lệ được phê duyệt còn hiệu lực hay không.

Nếu có nguy cơ mất dữ liệu, truy cập trái phép hoặc gián đoạn dịch vụ, chuyển ngay đến đội ứng phó sự cố và chủ sở hữu hệ thống. Việc phân loại ban đầu có thể được cập nhật khi có thêm bằng chứng.

### Bước 3: Ngăn chặn và bảo toàn bằng chứng

Áp dụng biện pháp tương xứng để dừng hoặc hạn chế hành vi và giảm rủi ro. Ví dụ: thu hồi phiên truy cập, khóa tài khoản bị xâm phạm, tạm dừng chia sẻ dữ liệu, cô lập thiết bị hoặc chặn kết nối không được phép. Biện pháp cần được phê duyệt theo quy trình khẩn cấp khi có thể và phải ghi nhận lý do, phạm vi, thời gian.

Đồng thời bảo toàn nhật ký, email, bản ghi hệ thống, cấu hình, dữ liệu liên quan và các bằng chứng khác. Không tự ý chỉnh sửa, xóa hoặc phân tích trên bản gốc nếu có thể làm thay đổi dấu vết. Việc thu thập cần tuân thủ quyền truy cập, bảo mật, quy định lưu giữ và yêu cầu pháp lý áp dụng.

### Bước 4: Phân loại mức độ và chuyển cấp

Đánh giá mức độ theo tác động, phạm vi, tính tiếp diễn, tính cố ý, dữ liệu và nghĩa vụ. Chỉ định chủ sở hữu vụ việc, nhóm điều tra và người có quyền quyết định biện pháp. Thông báo cho các chức năng liên quan như an toàn thông tin, pháp chế, nhân sự, quyền riêng tư, tuân thủ, chủ sở hữu rủi ro và lãnh đạo theo ngưỡng đã định.

### Bước 5: Điều tra và xác minh

Lập kế hoạch điều tra với câu hỏi, phạm vi, nguồn bằng chứng, người phụ trách và thời hạn. Xác minh sự kiện, trình tự, tài khoản, quyền hạn, chính sách có hiệu lực tại thời điểm xảy ra và bối cảnh vận hành. Phân biệt hành động cá nhân với nguyên nhân từ quy trình, công cụ, đào tạo hoặc thiết kế kiểm soát.

Người điều tra cần đánh giá bằng chứng hỗ trợ và bằng chứng phản bác, ghi lại giới hạn dữ liệu và tránh kết luận vượt quá căn cứ. Nếu vụ việc liên quan đến nhân viên, nhà thầu hoặc tranh chấp, cần phối hợp với nhân sự và pháp chế theo quy trình nội bộ.

### Bước 6: Đánh giá nguyên nhân và rủi ro

Xác định nguyên nhân trực tiếp và nguyên nhân gốc. Một vi phạm có thể xuất phát từ:

- Không biết hoặc hiểu sai yêu cầu.
- Đào tạo không phù hợp với vai trò.
- Quy trình phức tạp, mâu thuẫn hoặc khó thực hiện.
- Thiếu công cụ, nguồn lực hoặc quyền hạn.
- Kiểm soát không được thiết kế đầy đủ hoặc không hoạt động.
- Quyền truy cập quá rộng hoặc thiếu giám sát.
- Áp lực tiến độ hoặc mục tiêu khuyến khích hành vi đi vòng.
- Cố ý vi phạm, lạm dụng quyền hoặc che giấu hành động.

Đánh giá tác động thực tế và tiềm tàng, khả năng tái diễn, rủi ro còn lại và những tài sản hoặc đơn vị có thể chịu ảnh hưởng tương tự.

### Bước 7: Quyết định xử lý và khắc phục

Lựa chọn biện pháp theo mức độ, nguyên nhân, thẩm quyền và nghĩa vụ. Có thể gồm sửa sai, khôi phục dữ liệu, thu hồi quyền, thay đổi cấu hình, đào tạo, cải tiến quy trình, tăng giám sát, yêu cầu nhà cung cấp khắc phục hoặc xử lý trách nhiệm theo quy chế.

Mỗi hành động cần có chủ sở hữu, thời hạn, kết quả mong muốn, bằng chứng hoàn thành và tiêu chí xác nhận hiệu quả. Nếu cần chấp nhận rủi ro tạm thời, phải thực hiện quy trình ngoại lệ đúng thẩm quyền.

### Bước 8: Thông báo và báo cáo

Thông báo cho các bên cần biết theo nguyên tắc cần thiết. Khi có nghĩa vụ thông báo cho khách hàng, đối tác, cơ quan quản lý hoặc chủ thể dữ liệu, pháp chế và các chức năng liên quan phải xác định yêu cầu, thời hạn, nội dung và thẩm quyền. Không tự suy đoán nghĩa vụ pháp lý hoặc tự gửi thông báo bên ngoài khi chưa được giao trách nhiệm.

### Bước 9: Xác minh, đóng vụ việc và rút kinh nghiệm

Người kiểm tra hoặc chủ sở hữu kiểm soát xác nhận hành động đã hoàn tất và kiểm soát hoạt động như mong đợi. Đóng vụ việc khi có đủ bằng chứng, quyết định và chủ sở hữu cho các rủi ro còn lại. Ghi nhận bài học, cập nhật sổ rủi ro, chính sách, quy trình hoặc chương trình đào tạo khi cần.

### Luồng xử lý tổng quát

1. Phát hiện hoặc báo cáo vi phạm.
2. Tiếp nhận, ghi nhận và sàng lọc thông tin.
3. Xác định phạm vi, nguy cơ đang tiếp diễn và quy trình cần kích hoạt.
4. Ngăn chặn nguy cơ, bảo toàn bằng chứng và chuyển cấp.
5. Điều tra, xác minh sự kiện và phân tích nguyên nhân.
6. Đánh giá tác động, rủi ro còn lại và nghĩa vụ liên quan.
7. Quyết định xử lý, thực hiện khắc phục và thông báo phù hợp.
8. Xác minh hiệu quả, đóng vụ việc và cập nhật policy.

## 6. Điều tra và bảo toàn bằng chứng

Điều tra cần đủ sâu để xác định sự thật và nguyên nhân, nhưng phải giới hạn theo mục đích, thẩm quyền và quyền riêng tư. Người điều tra không nên mở rộng truy cập dữ liệu cá nhân hoặc thông tin nhạy cảm ngoài phạm vi cần thiết.

### Các câu hỏi điều tra

- Yêu cầu policy nào có hiệu lực tại thời điểm xảy ra?
- Ai hoặc hệ thống nào có liên quan và vai trò, quyền hạn của họ là gì?
- Hành động hoặc thiếu sót cụ thể nào đã xảy ra?
- Sự kiện bắt đầu và kết thúc khi nào?
- Hành động có được phê duyệt hoặc nằm trong một ngoại lệ hợp lệ không?
- Tài sản, dữ liệu, khách hàng và dịch vụ nào bị ảnh hưởng?
- Có dấu hiệu cố ý, nhầm lẫn, thiếu đào tạo, lỗi hệ thống hoặc quy trình không phù hợp không?
- Vi phạm đã xảy ra trước đây hoặc được cảnh báo chưa?
- Kiểm soát nào đáng lẽ phải ngăn chặn hoặc phát hiện nhưng đã không hoạt động?
- Có nghĩa vụ thông báo, bảo toàn hồ sơ hoặc báo cáo theo hợp đồng hay quy định không?

### Quản lý bằng chứng

| Loại bằng chứng | Nội dung cần xem xét |
|---|---|
| Nhật ký truy cập và hệ thống | Tài khoản, thời gian, địa chỉ nguồn, thao tác và kết quả |
| Phiếu yêu cầu và phê duyệt | Phạm vi, lý do, người phê duyệt và điều kiện |
| Email hoặc trao đổi công việc | Chỉ thu thập phần liên quan, bảo đảm thẩm quyền và quyền riêng tư |
| Cấu hình và trạng thái hệ thống | Giá trị trước/sau, thời điểm thay đổi và người thực hiện |
| Hồ sơ đào tạo | Nội dung, đối tượng, thời điểm và kết quả xác nhận |
| Hồ sơ ngoại lệ | Phạm vi, thời hạn, người phê duyệt và điều kiện |
| Phỏng vấn hoặc giải trình | Người tham gia, thời điểm, câu hỏi và nội dung ghi nhận |
| Báo cáo kiểm soát | Kết quả rà soát, kiểm thử và phát hiện trước đó |

Bằng chứng cần có nguồn gốc, thời điểm thu thập, người thu thập, quyền truy cập và lịch sử bàn giao khi cần. Với vụ việc có thể dẫn đến tranh chấp hoặc xử lý pháp lý, cần phối hợp pháp chế để xác định yêu cầu bảo toàn và chuỗi quản lý bằng chứng phù hợp.

## 7. Biện pháp xử lý và khắc phục

Biện pháp cần giải quyết cả hành vi cụ thể và nguyên nhân khiến vi phạm có thể xảy ra. Không nên chỉ xử lý cá nhân nếu nguyên nhân chính là quy trình thiếu khả thi hoặc kiểm soát không hoạt động.

### Biện pháp tức thời

- Dừng hành động hoặc luồng dữ liệu không được phép.
- Thu hồi hoặc giới hạn quyền truy cập.
- Cô lập thiết bị hoặc hệ thống khi cần để hạn chế lan rộng.
- Bảo toàn nhật ký và bằng chứng.
- Khôi phục cấu hình hoặc dữ liệu về trạng thái được phê duyệt.
- Tạm dừng truy cập nhà cung cấp hoặc tài khoản có rủi ro cao.

### Biện pháp khắc phục nguyên nhân

- Sửa hoặc bổ sung quy trình và hướng dẫn.
- Điều chỉnh quyền, cấu hình, công cụ và tự động hóa.
- Cải thiện đào tạo theo vai trò.
- Bổ sung phê duyệt, kiểm tra độc lập hoặc giám sát.
- Cập nhật tiêu chuẩn, baseline hoặc chính sách khi yêu cầu không còn phù hợp.
- Điều chỉnh hợp đồng hoặc kế hoạch quản lý nhà cung cấp.
- Bổ sung nhân lực, năng lực hoặc trách nhiệm chủ sở hữu.

### Xử lý trách nhiệm cá nhân hoặc tổ chức

Tùy kết quả xác minh và quy định áp dụng, tổ chức có thể hướng dẫn, đào tạo lại, yêu cầu cam kết khắc phục, hạn chế quyền, điều chỉnh nhiệm vụ hoặc áp dụng biện pháp kỷ luật theo quy chế nhân sự và pháp luật. Với nhà cung cấp, có thể yêu cầu kế hoạch khắc phục, kiểm tra bổ sung, giới hạn quyền, áp dụng điều khoản hợp đồng hoặc xem xét chấm dứt dịch vụ theo thẩm quyền.

Quyết định xử lý cần cân nhắc tính cố ý, mức độ hiểu biết, đào tạo đã cung cấp, tính rõ ràng của policy, áp lực vận hành, mức độ hợp tác và tiền sử vi phạm. Không được mặc định mọi vi phạm đều do lỗi cá nhân; cũng không nên bỏ qua hành vi cố ý chỉ vì đã có biện pháp kỹ thuật khắc phục.

### Phân biệt sửa lỗi và xử lý kỷ luật

Khắc phục kiểm soát nhằm giảm khả năng tái diễn. Xử lý kỷ luật nhằm giải quyết trách nhiệm theo quy định. Hai hoạt động có thể diễn ra đồng thời nhưng cần tiêu chí, thẩm quyền và hồ sơ riêng. Việc đã kỷ luật một cá nhân không chứng minh nguyên nhân hệ thống đã được xử lý.

## 8. Ngoại lệ policy và vi phạm policy

Ngoại lệ là quyết định cho phép tạm thời không đáp ứng một yêu cầu trong phạm vi xác định, có đánh giá rủi ro, người phê duyệt và thời hạn. Vi phạm là tình trạng không tuân thủ khi không có ngoại lệ hợp lệ hoặc vượt quá điều kiện đã được chấp thuận.

| Tình huống | Cách xử lý |
|---|---|
| Có ngoại lệ được duyệt, còn hiệu lực và hành động nằm trong phạm vi | Ghi nhận theo dõi ngoại lệ; đánh giá xem điều kiện có còn phù hợp |
| Có ngoại lệ nhưng hành động vượt phạm vi hoặc hết hạn | Xem xét vi phạm; ngăn chặn nếu cần và chuyển chủ sở hữu rủi ro |
| Không có ngoại lệ, yêu cầu policy rõ ràng và hành động đã xác minh | Xử lý theo quy trình vi phạm |
| Policy mơ hồ hoặc mâu thuẫn với quy trình khác | Bảo vệ tài sản trước mắt; làm rõ yêu cầu, đánh giá trách nhiệm và sửa tài liệu |
| Kiểm soát không thể thực hiện do giới hạn kỹ thuật đã biết | Đánh giá nguyên nhân, rủi ro còn lại và ngoại lệ hợp lệ; không tự động coi là miễn trách nhiệm |

Không được tạo ngoại lệ hồi tố chỉ để hợp thức hóa một hành động đã xảy ra. Nếu tổ chức cần quyết định về rủi ro sau sự việc, phải ghi rõ đây là quyết định xử lý rủi ro còn lại, không làm thay đổi sự thật lịch sử về việc policy đã bị vi phạm hay chưa.

## 9. Vai trò và trách nhiệm

Phân định trách nhiệm giúp vụ việc được xử lý khách quan và không bị bỏ sót.

| Vai trò | Trách nhiệm điển hình |
|---|---|
| Người phát hiện hoặc báo cáo | Cung cấp thông tin thiện chí, bảo toàn dữ liệu trong phạm vi quyền hạn và hợp tác khi được yêu cầu |
| Đầu mối tiếp nhận | Ghi nhận, sàng lọc, bảo mật thông tin và chuyển vụ việc đúng quy trình |
| An toàn thông tin/SOC | Đánh giá dấu hiệu kỹ thuật, ngăn chặn nguy cơ và phối hợp ứng phó sự cố |
| Chủ sở hữu policy | Làm rõ yêu cầu áp dụng, đánh giá tính phù hợp của policy và đề xuất cập nhật khi cần |
| Chủ sở hữu rủi ro | Đánh giá tác động, rủi ro còn lại, biện pháp xử lý và báo cáo vượt ngưỡng |
| Chủ sở hữu hệ thống/dữ liệu | Xác định phạm vi tài sản, bảo toàn vận hành và thực hiện khắc phục thuộc phạm vi |
| Nhân sự | Xử lý khía cạnh quan hệ lao động, điều tra nhân sự và biện pháp kỷ luật theo quy định |
| Pháp chế/quyền riêng tư/tuân thủ | Tư vấn nghĩa vụ, quyền, thời hạn thông báo, bảo toàn hồ sơ và ràng buộc pháp lý |
| Quản lý trực tiếp | Hỗ trợ xác minh bối cảnh công việc, bảo đảm biện pháp sửa sai và tránh xung đột lợi ích |
| Người điều tra được chỉ định | Thu thập, phân tích bằng chứng, ghi nhận phát hiện và kết luận trong phạm vi được giao |
| Người có thẩm quyền | Quyết định biện pháp xử lý, chấp nhận rủi ro còn lại hoặc chuyển cấp |
| Kiểm toán nội bộ | Đánh giá độc lập hiệu quả của cơ chế xử lý và kiểm soát; không trực tiếp sở hữu vụ việc vận hành |

Trong vụ việc nghiêm trọng hoặc có liên quan đến quản lý cấp cao, cần có cơ chế chuyển cấp độc lập theo quy chế để tránh người có lợi ích liên quan tự kiểm soát điều tra.

### Ma trận RACI minh họa

RACI gồm Responsible (thực hiện), Accountable (chịu trách nhiệm cuối cùng), Consulted (được tham vấn) và Informed (được thông báo).

| Hoạt động | Đầu mối tiếp nhận | An toàn thông tin | Chủ sở hữu rủi ro | Nhân sự/Pháp chế | Người có thẩm quyền |
|---|---|---|---|---|---|
| Ghi nhận vụ việc | R | C | I | I | I |
| Ngăn chặn nguy cơ kỹ thuật | I | R | A | C | I |
| Phân loại rủi ro | C | R | A | C | I |
| Điều tra kỹ thuật | C | R | C | C | I |
| Điều tra hành vi nhân sự | C | C | C | R/A theo quy chế | I |
| Quyết định khắc phục | I | R | A | C | I |
| Quyết định kỷ luật hoặc xử lý hợp đồng | I | C | C | R | A theo thẩm quyền |
| Xác nhận đóng vụ việc | R | C | A | C | I |

Ma trận thực tế cần được điều chỉnh theo cơ cấu tổ chức và mức độ vụ việc. Mỗi hoạt động cần có người chịu trách nhiệm cuối cùng rõ ràng; không nên dùng RACI để thay thế ma trận thẩm quyền hoặc quy trình điều tra chính thức.

## 10. Báo cáo và chuyển cấp

Vi phạm cần được báo cáo theo mức độ và tuyến quản trị. Những vấn đề vượt khẩu vị, có tác động đến dịch vụ trọng yếu, dữ liệu nhạy cảm, nhiều khách hàng hoặc nghĩa vụ bên ngoài cần được chuyển cấp kịp thời.

Thông tin báo cáo cho lãnh đạo nên bao gồm:

- Mã vụ việc, thời điểm và trạng thái.
- Chính sách hoặc yêu cầu có thể bị vi phạm.
- Tài sản, dịch vụ, dữ liệu và đối tượng bị ảnh hưởng.
- Tác động đã xác minh và tác động tiềm tàng.
- Biện pháp ngăn chặn và ứng phó đã thực hiện.
- Tình trạng điều tra, bằng chứng và điểm chưa chắc chắn.
- Nguyên nhân sơ bộ và kiểm soát không hoạt động.
- Nghĩa vụ thông báo hoặc thời hạn cần xem xét.
- Quyết định cần cấp quản lý đưa ra.
- Chủ sở hữu hành động, thời hạn và rủi ro còn lại.

### Thông báo bên ngoài

Việc thông báo cho khách hàng, đối tác, cơ quan quản lý hoặc chủ thể dữ liệu phải dựa trên nghĩa vụ áp dụng và được thực hiện bởi vai trò có thẩm quyền. Pháp chế, quyền riêng tư và bộ phận liên quan cần xác định thời hạn, nội dung, phạm vi dữ liệu và quy trình phê duyệt. Việc chưa xác định đầy đủ nguyên nhân không nhất thiết loại bỏ nghĩa vụ thông báo nếu quy định yêu cầu báo cáo trong thời hạn cụ thể; cần xin tư vấn đúng chức năng.

## 11. Hồ sơ vụ việc và bằng chứng đóng

Mỗi vụ việc cần một hồ sơ thống nhất để truy vết từ lúc phát hiện đến khi đóng. Hồ sơ có thể nằm trong hệ thống quản lý sự cố, GRC hoặc công cụ ticket, miễn là kiểm soát được quyền truy cập, lịch sử và thời hạn lưu giữ.

### Cấu trúc hồ sơ đề xuất

| Trường | Nội dung |
|---|---|
| Mã vụ việc | Định danh duy nhất |
| Ngày phát hiện và ngày xảy ra | Phân biệt thời điểm biết và thời điểm sự kiện |
| Nguồn phát hiện | Hệ thống giám sát, nhân viên, kiểm toán hoặc bên ngoài |
| Policy liên quan | Tên, phiên bản, điều khoản và ngày hiệu lực |
| Mô tả hành vi/tình trạng | Sự kiện, phạm vi, người hoặc hệ thống liên quan |
| Phân loại | Mức độ, tác động và lý do |
| Bằng chứng | Nguồn, người thu thập, thời điểm và vị trí lưu |
| Kết quả điều tra | Sự kiện đã xác minh, giả định và giới hạn |
| Nguyên nhân | Nguyên nhân trực tiếp và nguyên nhân gốc |
| Quyết định | Biện pháp xử lý, người phê duyệt và căn cứ |
| Hành động khắc phục | Chủ sở hữu, thời hạn, trạng thái và tiêu chí hoàn thành |
| Rủi ro còn lại | Đánh giá sau xử lý, người chịu trách nhiệm và ngoại lệ nếu có |
| Thông báo | Bên được thông báo, thời điểm và căn cứ |
| Đóng vụ việc | Người xác nhận, ngày đóng và bài học |

### Điều kiện đóng vụ việc

Trước khi đóng, cần xác nhận:

1. Nguy cơ đang tiếp diễn đã được kiểm soát hoặc có kế hoạch quản lý được phê duyệt.
2. Phạm vi và tác động đã được đánh giá ở mức phù hợp.
3. Bằng chứng và kết quả điều tra đã được lưu.
4. Quyết định xử lý được thực hiện bởi đúng thẩm quyền.
5. Hành động khắc phục đã hoàn thành hoặc được chuyển thành kế hoạch theo dõi có chủ sở hữu và thời hạn.
6. Rủi ro còn lại đã được đánh giá và xử lý theo khẩu vị, giới hạn và quy trình chấp nhận rủi ro.
7. Nghĩa vụ thông báo và yêu cầu lưu giữ đã được xem xét.
8. Bài học và thay đổi cần thiết đã được chuyển đến chủ sở hữu policy hoặc kiểm soát.

Đóng vụ việc không đồng nghĩa mọi rủi ro đã biến mất. Nếu còn hành động dài hạn, hồ sơ cần liên kết đến kế hoạch khắc phục và sổ rủi ro tương ứng.

## 12. Theo dõi hiệu quả và cải tiến

Chỉ số giúp tổ chức đánh giá khả năng phát hiện, xử lý và ngăn tái diễn. Cần kết hợp số lượng, thời gian, mức độ và chất lượng xử lý.

| Chỉ số | Ý nghĩa |
|---|---|
| Số vi phạm theo loại policy và mức độ | Nhận diện lĩnh vực có vấn đề hoặc xu hướng tăng |
| Thời gian từ phát hiện đến tiếp nhận | Đánh giá khả năng ghi nhận và phản hồi ban đầu |
| Thời gian ngăn chặn nguy cơ | Đo tốc độ giảm rủi ro đang tiếp diễn |
| Thời gian điều tra và đóng vụ việc | Theo dõi hiệu quả xử lý và các điểm nghẽn |
| Tỷ lệ vụ việc tái diễn | Đánh giá hiệu quả khắc phục nguyên nhân |
| Tỷ lệ hành động quá hạn | Nhận diện rủi ro tồn đọng và trách nhiệm chưa hoàn thành |
| Tỷ lệ vụ việc có bằng chứng đầy đủ | Đo khả năng truy vết và kiểm toán |
| Số ngoại lệ quá hạn liên quan | Nhận diện vi phạm phát sinh từ quản lý ngoại lệ yếu |
| Tỷ lệ kiểm soát được xác minh sau khắc phục | Đánh giá việc sửa chữa có tạo ra hiệu quả thực tế |
| Số phát hiện liên quan đến chính sách mơ hồ hoặc không khả thi | Đo chất lượng thiết kế và duy trì policy |

Không nên đặt mục tiêu giảm số vụ việc bằng cách hạn chế báo cáo hoặc hạ mức phân loại. Số vụ việc tăng có thể phản ánh khả năng phát hiện và văn hóa báo cáo tốt hơn. Cần phân tích theo mức độ, nguyên nhân, phạm vi và tỷ lệ tái diễn.

### Vòng lặp cải tiến policy

Kết quả xử lý vi phạm có thể cho thấy:

- Policy chưa rõ hoặc không phù hợp với thực tế vận hành.
- Một yêu cầu thiếu chủ sở hữu hoặc không có cách kiểm tra.
- Quy trình ngoại lệ quá chậm khiến người dùng đi vòng.
- Công cụ không hỗ trợ thực hiện yêu cầu.
- Đào tạo không đến đúng nhóm hoặc không phản ánh nhiệm vụ.
- Kiểm soát được thiết kế nhưng không được giám sát.

Chủ sở hữu policy cần đánh giá liệu phải sửa nội dung, tiêu chuẩn, quy trình, hướng dẫn hay chương trình đào tạo. Thay đổi trọng yếu phải được rà soát, phê duyệt, công bố và truyền thông theo vòng đời chính sách. Nếu phát hiện một kiểm soát yếu trên nhiều hệ thống, cần mở rộng đánh giá thay vì chỉ sửa tại nơi phát hiện.

## 13. Ví dụ thực tế: nhân viên chia sẻ dữ liệu khách hàng qua kênh cá nhân

Một nhân viên hỗ trợ khách hàng gửi bảng dữ liệu có thông tin nhận diện khách hàng đến hộp thư cá nhân để tiếp tục xử lý ngoài giờ. Hệ thống giám sát phát hiện dữ liệu được tải lên một dịch vụ lưu trữ chưa được tổ chức phê duyệt. Nhân viên cho biết họ muốn hoàn thành công việc nhanh và không nhận ra tệp có dữ liệu nhạy cảm.

### Tiếp nhận và ngăn chặn

Đầu mối an toàn thông tin ghi nhận vụ việc, xác định dữ liệu, tài khoản và dịch vụ liên quan. Nhóm kỹ thuật chặn phiên chia sẻ nếu còn hoạt động, thu hồi liên kết công khai khi có thể, bảo toàn nhật ký và xác định liệu tệp đã được tải xuống hay chia sẻ tiếp.

### Phân loại và điều tra

Nhóm điều tra kiểm tra phiên bản policy có hiệu lực, nội dung đào tạo, quyền truy cập, dữ liệu trong tệp và nhật ký tải lên. Pháp chế và quyền riêng tư đánh giá nghĩa vụ thông báo theo phạm vi và quy định áp dụng. Nhân viên được yêu cầu giải trình trong quy trình phù hợp; kết luận dựa trên bằng chứng, không chỉ dựa trên ý định được nêu.

### Phân tích nguyên nhân

Điều tra cho thấy hành vi chia sẻ không đáp ứng policy, nhưng quy trình hỗ trợ ngoài giờ chưa có kênh truy cập từ xa thuận tiện; hướng dẫn phân loại dữ liệu khó áp dụng với bảng trích xuất; hệ thống chưa cảnh báo trước khi tải lên dịch vụ cá nhân.

### Khắc phục và xử lý

Tổ chức xác minh việc thu hồi bản sao, giới hạn quyền tải dữ liệu, cung cấp kênh truy cập từ xa được phê duyệt, bổ sung cảnh báo ngăn tải lên dịch vụ không được phép và đào tạo lại nhóm hỗ trợ. Biện pháp đối với nhân viên được xem xét theo mức độ, tính cố ý, đào tạo đã nhận, hậu quả và quy định nhân sự. Chủ sở hữu rủi ro theo dõi nguy cơ còn lại cho đến khi kiểm soát mới được kiểm thử.

### Bằng chứng và bài học

Hồ sơ lưu policy áp dụng, nhật ký, phạm vi dữ liệu, kết quả điều tra, quyết định, hành động khắc phục và xác nhận hiệu quả. Bài học được dùng để cập nhật hướng dẫn xử lý dữ liệu và thiết kế kênh làm việc từ xa. Ví dụ cho thấy xử lý vi phạm cần vừa xác định trách nhiệm vừa giải quyết điều kiện hệ thống góp phần tạo ra hành vi.

## 14. Sai lầm thường gặp

- **Kết luận quá sớm:** xem cảnh báo hoặc phản ánh ban đầu là bằng chứng kết luận.
- **Chỉ xử lý người vi phạm:** bỏ qua nguyên nhân từ policy, quy trình, công cụ, đào tạo hoặc kiểm soát.
- **Chờ điều tra xong mới ngăn chặn:** để nguy cơ tiếp tục gây ảnh hưởng.
- **Không bảo toàn bằng chứng:** làm mất nhật ký hoặc thay đổi dữ liệu cần cho xác minh.
- **Nhầm ngoại lệ với vi phạm:** không kiểm tra phạm vi, thời hạn và điều kiện của ngoại lệ.
- **Tạo ngoại lệ hồi tố:** hợp thức hóa hành động đã xảy ra và làm sai lệch hồ sơ.
- **Xử lý không tương xứng:** áp dụng cùng một biện pháp cho sai sót vô ý và hành vi cố ý nghiêm trọng.
- **Bỏ qua quyền riêng tư và công bằng:** thu thập hoặc chia sẻ thông tin quá phạm vi cần thiết.
- **Không phân định vai trò:** người có lợi ích liên quan tự điều tra hoặc tự quyết định kết quả.
- **Không chuyển cấp đúng lúc:** bỏ lỡ nghĩa vụ báo cáo hoặc quyết định vượt thẩm quyền.
- **Đóng vụ việc khi mới sửa triệu chứng:** chưa kiểm tra nguyên nhân gốc và hiệu quả kiểm soát.
- **Dùng số vụ việc làm chỉ số thành tích đơn lẻ:** khuyến khích che giấu hoặc không báo cáo.

## 15. Danh sách kiểm tra cho người quản lý vụ việc

Trước khi đóng vụ việc, người phụ trách có thể xác nhận:

- Vụ việc có mã định danh, thời điểm và nguồn phát hiện.
- Policy và phiên bản áp dụng đã được xác định.
- Tài sản, dữ liệu, dịch vụ và phạm vi ảnh hưởng đã được làm rõ.
- Nguy cơ tiếp diễn đã được ngăn chặn hoặc có kế hoạch kiểm soát.
- Bằng chứng được bảo toàn và có thể truy vết.
- Phân loại mức độ và quyết định chuyển cấp có căn cứ.
- Điều tra xem xét cả yếu tố hỗ trợ và phản bác kết luận.
- Nguyên nhân trực tiếp và nguyên nhân gốc đã được phân tích.
- Các biện pháp xử lý và khắc phục có chủ sở hữu, thời hạn và tiêu chí.
- Nghĩa vụ thông báo và quyền của các bên liên quan đã được xem xét.
- Rủi ro còn lại và ngoại lệ được quản lý đúng thẩm quyền.
- Hiệu quả khắc phục được xác minh và bài học được chuyển đến chủ sở hữu policy.

## 16. Kết luận

Xử lý vi phạm policy là một phần thiết yếu của vòng đời chính sách bảo mật. Quy trình hiệu quả cần tiếp nhận thông tin kịp thời, phân loại theo rủi ro, ngăn chặn nguy cơ, bảo toàn bằng chứng, điều tra công bằng, xác định nguyên nhân và thực hiện biện pháp khắc phục có thể kiểm chứng.

Tổ chức cần phân định rõ vai trò, áp dụng xử lý tương xứng, quản lý ngoại lệ đúng thẩm quyền và theo dõi rủi ro còn lại. Kết quả của mỗi vụ việc phải quay trở lại vòng đời policy thông qua việc cải thiện yêu cầu, quy trình, công cụ, đào tạo và kiểm soát. Nhờ đó, tổ chức vừa giải quyết được sự việc cụ thể vừa nâng cao khả năng phòng ngừa, giám sát và giải trình trong dài hạn.
