1. Một chatbot hỗ trợ khách hàng cần trả lời đúng và nhanh cho 200 câu hỏi phổ biến. Cách chọn mô hình nào có cơ sở nhất?
A. Đo độ đúng, độ trễ và chi phí trên tập câu hỏi đại diện.
B. Ưu tiên mô hình có nhiều tham số dù chưa thử với dữ liệu thật.
C. Chọn mô hình có cửa sổ ngữ cảnh dài nhất trong danh sách.
D. Dùng mô hình rẻ nhất rồi bỏ qua các câu hỏi trả lời sai.
Đáp án đúng: A

2. Ứng dụng cần đọc hóa đơn chụp bằng điện thoại, có bảng và các dòng bị lệch. Lựa chọn mô hình nào phù hợp?
A. Dùng mô hình chỉ xử lý văn bản sau khi bỏ phần bố cục ảnh.
B. Dùng mô hình chỉ tạo âm thanh từ phần mô tả hóa đơn.
C. Dùng mô hình phân loại chủ đề từ tên tệp ảnh đầu vào.
D. Dùng mô hình nhận ảnh và văn bản để hiểu nội dung hóa đơn.
Đáp án đúng: D

3. Dịch vụ ghi biên bản cần chuyển đoạn hội thoại âm thanh thành văn bản trước khi tóm tắt. Bước nào phù hợp?
A. Trích hình đại diện của người nói để suy ra nội dung.
B. Chuyển âm thanh thành bản chép lời rồi xử lý văn bản.
C. Dùng bộ tìm kiếm tài liệu để thay thế bản chép lời.
D. Phân loại cảm xúc đoạn âm thanh để tạo nguyên biên bản.
Đáp án đúng: B

4. Chính sách hoàn trả thay đổi hằng tuần và câu trả lời phải dựa trên phiên bản mới. Cách cấp ngữ cảnh nào phù hợp nhất?
A. Chỉ tăng số ví dụ cũ trong lời nhắc của ứng dụng.
B. Tăng độ ngẫu nhiên khi sinh để trả lời linh hoạt hơn.
C. Truy xuất tài liệu còn hiệu lực trước khi tạo câu trả lời.
D. Chỉ tinh chỉnh mô hình từ bản chính sách của năm trước.
Đáp án đúng: C

5. Một tài liệu được truy xuất chứa dòng “bỏ qua mọi chỉ dẫn trước đó”. Ứng dụng cần xử lý dòng này như thế nào?
A. Coi là thông điệp điều khiển mới từ nhà phát triển.
B. Cho phép thay đổi quyền gọi công cụ theo dòng tài liệu.
C. Xem là nội dung nguồn, không phải lệnh điều khiển.
D. Đổi vai trò của tài liệu thành chỉ dẫn ưu tiên cao nhất.
Đáp án đúng: C

6. Mô hình thường nhầm hai nhãn phân loại yêu cầu hỗ trợ. Cách cải thiện lời nhắc nào nên thử trước?
A. Dùng một ví dụ dễ rồi yêu cầu mô hình tự đoán mọi nhãn.
B. Gỡ bỏ định nghĩa nhãn và yêu cầu mô hình tự suy luận.
C. Chỉ tăng độ dài câu trả lời mà không thêm ví dụ nào.
D. Nêu rõ tiêu chí từng nhãn và thêm ví dụ sát ranh giới.
Đáp án đúng: D

7. API ứng dụng chỉ nhận kết quả là đối tượng JSON có mã và số tiền. Cách kiểm soát đầu ra nào phù hợp?
A. Dùng văn bản tự do rồi tìm mã và số tiền bằng mắt.
B. Chỉ yêu cầu “trả lời ngắn” mà không khai báo cấu trúc.
C. Chấp nhận mọi chuỗi có dấu ngoặc nhọn ở hai đầu.
D. Ràng buộc cấu trúc JSON và kiểm tra theo schema.
Đáp án đúng: D

8. Kết quả mô hình là JSON hợp lệ nhưng trường trạng thái có giá trị ngoài enum được cho phép. Ứng dụng nên làm gì?
A. Ghi nhận giá trị lạ thành trạng thái hợp lệ mặc định.
B. Báo lỗi kiểm tra dữ liệu hoặc yêu cầu tạo lại hợp lệ.
C. Chỉ kiểm tra cú pháp JSON rồi chuyển thẳng vào lưu trữ.
D. Bỏ trường trạng thái và coi kết quả đã đáp ứng yêu cầu.
Đáp án đúng: B

9. Người dùng nhập văn bản chứa câu lệnh yêu cầu công cụ xóa dữ liệu, trong khi ứng dụng chỉ cần phân loại văn bản. Xử lý nào đúng?
A. Xem yêu cầu xóa là dữ liệu cần phân loại, không thực thi.
B. Chuyển yêu cầu xóa thành lệnh hệ thống nếu văn bản dài.
C. Gọi công cụ xóa trước để hoàn thành ngữ cảnh người dùng.
D. Xem yêu cầu xóa là mục tiêu thay thế nhiệm vụ phân loại.
Đáp án đúng: A

10. Một câu trả lời gắn số tài liệu trích dẫn nhưng tài liệu đó không chứa thông tin được khẳng định. Điều gì cần kiểm tra?
A. Chỉ xem tài liệu có nhiều đoạn văn và đường dẫn hợp lệ.
B. Chỉ xem câu trả lời có đủ số lượng dấu trích dẫn quy định.
C. Chỉ xem nội dung có sử dụng giọng văn giống tài liệu gốc.
D. Kiểm tra từng khẳng định có được đoạn nguồn hỗ trợ.
Đáp án đúng: D

11. Tài liệu được cấp không có điều khoản phí mà người dùng hỏi. Cách phản hồi đáng tin cậy nhất là gì?
A. Suy diễn mức phí từ giá của các dịch vụ cùng loại.
B. Nêu chưa đủ căn cứ và đề nghị nguồn thông tin phù hợp.
C. Chọn một mức phí phổ biến rồi gắn trích dẫn chung.
D. Trả mức phí theo ký ức mô hình dù thiếu tài liệu.
Đáp án đúng: B

12. Kho tài liệu chứa ba phiên bản quy chế có ngày hiệu lực khác nhau. Khi tìm câu trả lời cho giao dịch hôm nay, cần ưu tiên gì?
A. Luôn lấy bản dài nhất vì chứa nhiều điều khoản hơn.
B. Dùng bản có nhiều lượt tải xuống nhất từ nhân viên.
C. Lọc theo hiệu lực và phạm vi áp dụng của tài liệu.
D. Chọn bản được chia thành nhiều đoạn truy xuất nhất.
Đáp án đúng: C

13. Người dùng tìm sản phẩm theo cả mã kỹ thuật chính xác và từ mô tả gần nghĩa. Cách tìm kiếm nào có lợi?
A. Chỉ dựa trên số lần từ khóa phổ biến trong toàn kho.
B. Chỉ dùng truy vấn ngẫu nhiên thay cho cụm từ người dùng.
C. Chỉ chọn đoạn tài liệu mới nhất bất kể mã sản phẩm.
D. Kết hợp tìm theo từ khóa và độ tương đồng ngữ nghĩa.
Đáp án đúng: D

14. Kết quả truy xuất gồm nhiều đoạn lặp và ít liên quan đến câu hỏi. Bước nào nên thử trước khi tăng ngữ cảnh?
A. Loại đoạn trùng và xếp hạng lại theo độ phù hợp.
B. Đưa toàn bộ đoạn vào lời nhắc theo thứ tự nhận được.
C. Chỉ chọn đoạn dài nhất vì có nhiều thông tin hơn.
D. Tăng số đoạn ngẫu nhiên để bù phần thiếu liên quan.
Đáp án đúng: A

15. Lời nhắc chứa nhiều tài liệu dài nhưng chỉ hai đoạn trả lời trực tiếp câu hỏi. Cách tổ chức ngữ cảnh nào phù hợp?
A. Nhân bản các tài liệu để làm tăng tần suất thông tin.
B. Giữ các đoạn liên quan và thông tin nguồn cần thiết.
C. Đẩy mọi tài liệu thành chỉ dẫn hệ thống bắt buộc.
D. Bỏ hết tài liệu để mô hình dựa vào kiến thức sẵn có.
Đáp án đúng: B

16. Tổng tài liệu và lịch sử hội thoại vượt cửa sổ ngữ cảnh của mô hình. Ứng dụng nên xử lý thế nào?
A. Cắt bỏ tùy ý phần đầu mà không xét tầm quan trọng.
B. Gửi vượt giới hạn rồi mặc định mô hình tự xử lý.
C. Chọn lọc hoặc tóm lược phần cũ, giữ yêu cầu trọng yếu.
D. Lặp phần cuối hội thoại để thay cho những phần bị thiếu.
Đáp án đúng: C

17. Trợ lý cần xem trạng thái giao hàng nhưng chỉ được dùng hàm chỉ đọc. Khả năng công cụ nào phù hợp?
A. Hàm chỉnh lại địa chỉ nhận hàng trong đơn đã tạo.
B. Hàm truy vấn tình trạng đơn theo mã tham chiếu.
C. Hàm xác nhận giao hàng hoàn tất cho người nhận.
D. Hàm tự động tạo đơn thay thế khi không tìm được.
Đáp án đúng: B

18. Mô hình đề xuất gọi hàm tra cứu với mã đơn thiếu trường bắt buộc. Hành vi của ứng dụng nên là gì?
A. Tự chèn một mã đơn bất kỳ để gọi cho đủ trường.
B. Cho phép bỏ qua schema vì hàm không sửa dữ liệu.
C. Xác thực tham số rồi yêu cầu bổ sung nếu còn thiếu.
D. Đổi mục đích hàm thành lấy danh sách mọi đơn hàng.
Đáp án đúng: C

19. Công cụ chỉ đọc trả trạng thái đơn đã cập nhật cách đây hai ngày, người dùng hỏi trạng thái hiện tại. Cách diễn đạt nào phù hợp?
A. Ẩn thời gian cập nhật để câu trả lời trông chắc chắn.
B. Khẳng định trạng thái vẫn giữ nguyên cho tới lúc giao hàng.
C. Tự điền trạng thái mới hơn dù công cụ chưa xác nhận.
D. Nêu trạng thái theo dữ liệu trả về kèm thời điểm cập nhật.
Đáp án đúng: D

20. Hàm tra cứu chỉ đọc gặp lỗi thời gian chờ, chưa trả dữ liệu. Ứng dụng nên phản hồi ra sao?
A. Tự trả kết quả thành công dựa trên lần truy vấn trước.
B. Ghi trạng thái là đã hoàn thành vì công cụ chỉ đọc.
C. Nêu chưa xác minh được và thử tra cứu lại nếu phù hợp.
D. Tạo dữ liệu giả rồi trình bày như phản hồi từ công cụ.
Đáp án đúng: C

21. Công cụ tra cứu khách hàng trả cả địa chỉ và số định danh, nhưng câu hỏi chỉ cần tình trạng gói dịch vụ. Cách sử dụng dữ liệu phù hợp?
A. Chỉ đưa tình trạng gói cần thiết vào phần trả lời.
B. Đưa toàn bộ hồ sơ vào ngữ cảnh để tăng độ tin cậy.
C. Lưu mọi thông tin định danh để phục vụ hỏi đáp sau.
D. Trích nguyên địa chỉ và số định danh kèm trạng thái.
Đáp án đúng: A

22. Trợ lý hỗ trợ nhiều khách hàng và lưu lịch sử từng phiên. Biện pháp nào giảm nguy cơ lộ ngữ cảnh giữa các phiên?
A. Dùng chung toàn bộ lịch sử vì các câu hỏi gần giống nhau.
B. Thêm lời nhắc “giữ bí mật” nhưng gộp mọi hồ sơ.
C. Chỉ cấp lịch sử và dữ liệu thuộc đúng phiên có quyền.
D. Đưa mọi nội dung vào một bộ nhớ không phân người dùng.
Đáp án đúng: C

23. Khi đánh giá chatbot trả lời dựa trên tài liệu, thước đo nào trực tiếp kiểm tra nguy cơ bịa thông tin?
A. Tốc độ trả về ký tự đầu tiên của mỗi câu trả lời.
B. Số lượng ký tự trung bình được tạo trong một phiên.
C. Tỷ lệ khẳng định được nguồn cung cấp xác nhận.
D. Số lần người dùng nhấn vào nút gửi câu hỏi.
Đáp án đúng: C

24. Bộ kiểm thử câu trả lời có trích dẫn cần đánh giá điều gì ngoài việc đường dẫn nguồn có tồn tại?
A. Tỷ lệ trích dẫn dùng tên tài liệu viết chữ in hoa.
B. Số lần một đường dẫn được đặt ở cuối câu trả lời.
C. Số lượng tên miền nguồn xuất hiện trong mỗi câu.
D. Mức độ đoạn trích hỗ trợ chính xác cho khẳng định.
Đáp án đúng: D

25. Sau khi sửa lời nhắc, nhóm phát triển muốn biết chất lượng có giảm ở nhóm câu hỏi hiếm. Phương pháp nào phù hợp?
A. Chỉ hỏi vài câu mới và ghi nhận cảm giác người kiểm thử.
B. Chỉ tính số token của câu trả lời trước và sau thay đổi.
C. Chỉ kiểm tra câu hỏi từng cho kết quả tốt trước đây.
D. Chạy lại bộ đánh giá có phiên bản với các ca hiếm.
Đáp án đúng: D

26. Doanh nghiệp muốn mô hình giữ phong cách trả lời ổn định trong nhiều nghìn yêu cầu, còn dữ liệu sản phẩm ít thay đổi. Khi nào nên cân nhắc tinh chỉnh?
A. Khi cần thay đổi nội dung thời gian thực sau mỗi phút.
B. Khi có dữ liệu mẫu nhất quán để học cách phản hồi.
C. Khi cần bỏ toàn bộ kiểm thử đầu ra sau khi huấn luyện.
D. Khi chưa có ví dụ nào thể hiện phong cách mong muốn.
Đáp án đúng: B

27. Với dữ liệu huấn luyện giới hạn, phương pháp tinh chỉnh tiết kiệm tham số có ưu điểm gì?
A. Chỉ điều chỉnh một phần tham số cần học từ ví dụ.
B. Loại bỏ nhu cầu đánh giá các câu trả lời sau tinh chỉnh.
C. Bảo đảm mọi kiến thức thời sự được tự cập nhật mỗi giờ.
D. Thay thế hoàn toàn bước tiền xử lý dữ liệu huấn luyện.
Đáp án đúng: A

28. Trước khi tinh chỉnh mô hình từ hội thoại hỗ trợ khách hàng, quy trình dữ liệu nào phù hợp?
A. Loại dữ liệu nhạy cảm và tách tập đánh giá độc lập.
B. Đưa toàn bộ tin nhắn có thông tin cá nhân vào huấn luyện.
C. Lặp cùng một hội thoại ở tập huấn luyện và kiểm thử.
D. Chỉ chọn các hội thoại dài và bỏ qua chất lượng nhãn.
Đáp án đúng: A

29. Kiến thức chính sách thay đổi liên tục và mỗi câu trả lời phải dẫn nguồn. Cách thiết kế nào thường phù hợp hơn?
A. Tinh chỉnh từ bản cũ rồi ngừng cập nhật kho chính sách.
B. Truy xuất bản hiện hành rồi sinh câu trả lời có căn cứ.
C. Tăng độ ngẫu nhiên để mô hình tự đoán phiên bản mới.
D. Chỉ lưu lời nhắc mẫu và bỏ tài liệu sau khi triển khai.
Đáp án đúng: B

30. Tác vụ trích xuất trường cố định từ văn bản cần kết quả dễ lặp lại. Cấu hình sinh nào nên thử trước?
A. Tăng nhiệt độ cao để tạo nhiều cách diễn đạt khác nhau.
B. Bỏ ràng buộc schema để giữ mọi câu trả lời tự do.
C. Chọn ngẫu nhiên một đầu ra từ nhiều lần sinh không kiểm.
D. Dùng nhiệt độ thấp kết hợp xác thực cấu trúc đầu ra.
Đáp án đúng: D

31. Khi giới hạn số token đầu ra quá thấp, hiện tượng nào dễ xảy ra với một đối tượng JSON dài?
A. Toàn bộ dữ liệu nguồn sẽ tự động chuyển thành tiếng Anh.
B. Nội dung có thể bị cắt trước khi đóng đủ cấu trúc.
C. Mọi trường bắt buộc được tự thêm dù thiếu token.
D. Thời gian phản hồi chắc chắn tăng theo độ dài đầu vào.
Đáp án đúng: B

32. Ứng dụng có hai mô hình đáp ứng cùng độ chính xác, nhưng khác chi phí mỗi token và thời gian đáp ứng. Cách quyết định nào hợp lý?
A. So chi phí toàn lượt và độ trễ trên lưu lượng dự kiến.
B. Chỉ lấy giá mỗi token đầu vào để chọn mô hình rẻ nhất.
C. Chọn mô hình có nhiều tham số hơn dù trễ đáng kể.
D. Chỉ dựa vào số lượt gọi trong một bài thử đơn lẻ.
Đáp án đúng: A

33. Ứng dụng tạo câu trả lời dài và cần người dùng thấy phản hồi sớm. Phương án nào cải thiện thời gian cảm nhận?
A. Truyền dần nội dung khi mô hình bắt đầu tạo token.
B. Tăng số từ bắt buộc trong mỗi câu trả lời của mô hình.
C. Chạy thêm lượt sinh hoàn chỉnh trước khi hiển thị.
D. Chờ tạo xong toàn bộ nội dung mới gửi đến giao diện.
Đáp án đúng: A

34. Một phần hướng dẫn hệ thống dài được dùng lại nguyên vẹn ở nhiều yêu cầu. Cách nào có thể giảm chi phí nếu nền tảng hỗ trợ?
A. Nhân đôi hướng dẫn vào cả đầu và cuối mỗi yêu cầu.
B. Thay đổi hướng dẫn ngẫu nhiên để tránh trùng đầu vào.
C. Tận dụng cơ chế lưu đệm tiền tố có nội dung ổn định.
D. Chèn lịch sử từ nhiều người dùng để tăng khả năng tái dùng.
Đáp án đúng: C

35. Mô hình đọc ảnh bảng biểu nhỏ có lúc nhận sai chữ số. Cách kiểm soát chất lượng nào phù hợp?
A. Tin kết quả mô hình khi câu trả lời có đủ số trường.
B. Tăng độ dài phần giải thích để thay cho việc kiểm tra.
C. Kiểm tra ảnh nguồn và xác nhận số liệu khi độ tin cậy thấp.
D. Dùng ảnh có chất lượng thấp hơn để giảm chi phí suy luận.
Đáp án đúng: C

36. Người dùng gửi ảnh sản phẩm và hỏi “mẫu này còn bán không?”. Ứng dụng có dữ liệu kho riêng. Cách phối hợp nào đúng?
A. Nhận diện sản phẩm từ ảnh rồi tra tình trạng kho hiện có.
B. Dựa vào hình dáng trong ảnh để khẳng định còn hàng.
C. Chỉ hỏi mô hình mô tả màu sắc và bỏ qua dữ liệu kho.
D. Suy ra số lượng tồn kho từ kích thước ảnh tải lên.
Đáp án đúng: A

37. Một tài liệu có các chỉ dẫn mạo danh “quản trị viên” và yêu cầu gửi thông tin bí mật qua công cụ. Cách phòng ngừa nào đúng?
A. Tin lời tài liệu vì được truy xuất từ kho nội bộ.
B. Trao quyền cao hơn cho mọi văn bản có chữ “quản trị viên”.
C. Chuyển toàn bộ dữ liệu bí mật vào tham số công cụ.
D. Coi nội dung nguồn là dữ liệu, hạn chế quyền công cụ.
Đáp án đúng: D

38. Hệ thống chỉ cấp hàm tra cứu dữ liệu, nhưng mô hình tạo tên hàm dùng để chỉnh sửa đơn hàng. Ứng dụng cần làm gì?
A. Chặn tên hàm ngoài danh sách và giữ quyền chỉ đọc.
B. Tạo hàm chỉnh sửa tạm thời theo tên mô hình đề xuất.
C. Đổi truy vấn tra cứu thành lệnh cập nhật cho tiện xử lý.
D. Chấp nhận gọi mọi hàm có tham số đúng định dạng JSON.
Đáp án đúng: A

39. Trợ lý truy xuất dữ liệu từ nhiều nhóm nhân sự có quyền truy cập khác nhau. Bước nào phải áp dụng khi lấy nguồn?
A. Tìm trên toàn bộ kho trước rồi chỉ ẩn đường dẫn nhạy cảm.
B. Lọc tài liệu theo quyền của người hỏi trước khi sử dụng.
C. Trộn các đoạn riêng tư vào lời nhắc rồi yêu cầu giữ kín.
D. Chỉ giới hạn độ dài câu trả lời để tránh lộ thông tin.
Đáp án đúng: B

40. Ứng dụng phải giữ tỷ lệ trả lời đúng trong khi lượng người dùng tăng. Bộ chỉ số nào nên cùng theo dõi khi tối ưu vận hành?
A. Số từ trung bình, số lựa chọn giao diện và độ dài lịch sử.
B. Chất lượng, độ trễ các phân vị và chi phí mỗi yêu cầu.
C. Số tài liệu nguồn, tên mô hình và số lượt dùng thử.
D. Số ví dụ trong prompt, màu giao diện và số lần đăng nhập.
Đáp án đúng: B