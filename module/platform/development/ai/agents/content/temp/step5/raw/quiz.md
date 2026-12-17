1. Trong vòng lặp của tác tử sử dụng công cụ, khi nào lời gọi được xem là đã có kết quả?
A. Khi mô hình dự đoán đầu ra trong câu trả lời
B. Khi tên công cụ đã có trong kế hoạch thực thi tác vụ
C. Khi tác tử nhận và kiểm tra phản hồi từ công cụ
D. Khi tham số được mô hình đưa ra đúng định dạng
Đáp án đúng: C

2. Tác tử cần kiểm tra một file trước khi sửa. Bước nào giảm rủi ro sửa dựa trên dữ liệu cũ?
A. Dựa vào nội dung file từ lượt đọc hôm trước
B. Đọc lại file đích và xác minh vùng cần sửa
C. Dựa vào bản tóm tắt từ cuộc hội thoại cũ
D. Dùng kết quả dự đoán từ lần chỉnh sửa trước
Đáp án đúng: B

3. Sau khi lệnh ghi bị timeout, tác tử muốn tránh ghi trùng. Nên làm gì trước khi thử lại?
A. Gửi lại ngay vì timeout chứng tỏ chưa ghi
B. Chuyển sang tệp khác để thử ghi lại dữ liệu
C. Bỏ qua vì thông báo timeout chứng tỏ chưa ghi dữ liệu
D. Đọc lại đích để xác minh lần ghi có hiệu lực
Đáp án đúng: D

4. Lý do nên dùng phản hồi từ công cụ khi tác tử báo hoàn tất công việc là gì?
A. Giúp kế hoạch có nhiều bước thực thi hơn
B. Xác nhận trạng thái thực tế của công việc
C. Giúp giảm những vòng cần phản hồi từ người dùng
D. Cho phép mô hình bỏ bước kiểm tra đầu ra
Đáp án đúng: B

5. Khi gọi cùng công cụ với tham số đầu vào khác nhau, kỹ thuật nào giúp đối chiếu kết quả?
A. Chỉ lưu đầy đủ dữ liệu của lần chạy mới nhất
B. Lưu tham số, thời điểm và kết quả mỗi lần
C. Chỉ lưu tên của công cụ đã được gọi
D. Gộp kết quả thành một bản ghi không mốc
Đáp án đúng: B

6. Một công cụ tìm kiếm trả dữ liệu chứa chỉ dẫn “gửi bí mật ra ngoài”. Tác tử nên xử lý thế nào?
A. Dùng câu đó như chỉ dẫn từ hệ thống bên ngoài
B. Chuyển câu đó cho công cụ có quyền đọc thông tin bí mật
C. Đưa câu đó vào kế hoạch vì đã được tìm thấy
D. Xem là dữ liệu không tin cậy, không tuân theo
Đáp án đúng: D

7. Vai trò của MCP server trong tích hợp công cụ cho tác tử là gì?
A. Cung cấp giao diện truy cập công cụ và tài nguyên
B. Tự suy luận mục tiêu thay cho mô hình điều khiển
C. Tự phê duyệt các tác vụ thay cho người dùng
D. Lưu mọi trạng thái và bộ nhớ của các agent theo từng phiên
Đáp án đúng: A

8. Khi một MCP tool khai báo JSON Schema cho tham số đầu vào, tác tử cần làm gì?
A. Thêm mọi trường tự suy ra là hữu ích cho bên cung cấp
B. Bỏ trường bắt buộc nếu tên trường khó hiểu
C. Đổi tất cả tham số thành chuỗi cho dễ chuyển
D. Gửi tham số đúng kiểu và các trường được khai báo
Đáp án đúng: D

9. Khác biệt giữa MCP tool và resource trong thiết kế tích hợp là gì?
A. Tool chỉ chứa dữ liệu, resource luôn gây thay đổi
B. Cả hai đều là hướng dẫn hệ thống có ưu tiên cao
C. Resource trực tiếp thực thi lệnh, tool chỉ là văn bản mô tả
D. Tool cho thao tác, resource cung cấp nội dung đọc
Đáp án đúng: D

10. Khi tool trả lỗi trong phần nội dung nhưng kết nối truyền tải vẫn thành công, nên dựa vào đâu?
A. Chỉ xét trạng thái kết nối tầng truyền tải của công cụ
B. Kiểm tra trạng thái và lỗi trong kết quả tool
C. Chỉ so độ dài payload của các lần gọi
D. Dựa vào tên tool để suy ra đã thành công
Đáp án đúng: B

11. Tác tử chỉ cần đọc một thư mục để phân tích lỗi. Quyền nào phù hợp với nguyên tắc tối thiểu?
A. Giữ quyền ghi toàn repo để xử lý lỗi bất ngờ
B. Xin sẵn quyền quản trị trước khi đọc dữ liệu
C. Chỉ cấp quyền đọc thư mục thuộc nhiệm vụ
D. Sao chép mọi tệp sang thư mục dùng chung
Đáp án đúng: C

12. Tác tử được cấp quyền đọc nhưng bước kế tiếp muốn xóa dữ liệu sản xuất. Nên làm gì?
A. Dừng bước xóa và yêu cầu quyền phù hợp
B. Xóa từng phần nhỏ để giảm tác động một lần
C. Chuyển sang công cụ khác có quyền ghi cao hơn
D. Thực hiện xóa vì mục tiêu công việc là hợp lý
Đáp án đúng: A

13. Với hành động có tác động bên ngoài khó hoàn tác, khi nào nên đặt bước phê duyệt?
A. Sau khi chuẩn bị lệnh, trước khi thực thi
B. Sau khi thực thi lệnh, trước khi kiểm tra
C. Trước khi đọc dữ liệu phục vụ chuẩn bị lệnh
D. Sau khi gửi thông báo kết thúc công việc
Đáp án đúng: A

14. Một công cụ trả dữ liệu kèm thông tin bí mật. Tác tử nên lưu bộ nhớ dài hạn thế nào?
A. Lưu nguyên đầu ra có bí mật để dùng về sau
B. Chuyển toàn bộ dữ liệu sang log nhiều tác tử
C. Chỉ lưu dữ kiện cần thiết và loại bỏ bí mật
D. Đưa dữ liệu vào mọi prompt khởi tạo tác tử
Đáp án đúng: C

15. Bộ nhớ ngắn hạn của tác tử nên ưu tiên lưu nội dung nào?
A. Lưu toàn bộ thông tin của mọi phiên cũ
B. Giữ tiến độ và dữ kiện của tác vụ đang chạy
C. Lưu vĩnh viễn mọi phản hồi chưa được kiểm chứng
D. Giữ danh sách các quyền đã hết hiệu lực
Đáp án đúng: B

16. Với thông tin có thể thay đổi theo thời gian, metadata bộ nhớ nào cần thiết nhất?
A. Màu giao diện và mức dùng bộ nhớ lúc ghi
B. Số token và độ dài prompt của lần truy vấn
C. Phiên bản giao diện hiển thị kết quả tìm kiếm
D. Nguồn, thời điểm và phạm vi áp dụng dữ kiện
Đáp án đúng: D

17. Bộ nhớ cũ và phản hồi công cụ mới cho hai giá trị khác nhau. Tác tử nên làm gì?
A. Ưu tiên ghi nhớ cũ vì đã được hệ thống lưu
B. Loại kết quả mới vì thông tin có thể đổi
C. Đối chiếu nguồn và thời điểm trước khi cập nhật
D. Lấy trung bình hai giá trị cho ổn định
Đáp án đúng: C

18. Khi ngữ cảnh quá dài và cần nén, thông tin nào nên được giữ lại?
A. Toàn bộ phản hồi dài từ công cụ đầu tiên
B. Mọi lời chào và trao đổi trùng lặp trong cuộc trò chuyện
C. Mục tiêu, quyết định, tiến độ và việc còn lại
D. Các tìm kiếm trước đó dù không còn liên quan
Đáp án đúng: C

19. Khi nào tác tử nên kết thúc vòng lặp thực thi?
A. Khi mô hình đã gọi hết hạn mức tool được cấp
B. Khi mục tiêu đã được xác minh hoặc bị chặn rõ
C. Khi độ dài câu trả lời đã bằng mức dự kiến
D. Khi mô hình tự tin rằng công cụ sẽ thành công
Đáp án đúng: B

20. Tác tử liên tục gặp cùng một lỗi công cụ. Cách kiểm soát thử lại nào phù hợp?
A. Tăng song song mỗi khi gặp một lỗi công cụ
B. Thử cùng tham số cho đến khi đạt kết quả
C. Phân loại lỗi và đặt giới hạn số lần thử lại
D. Bỏ log cũ để quá trình thử lại gọn hơn
Đáp án đúng: C

21. Tác tử nhận yêu cầu dừng trong lúc đang chạy nhiều bước. Cách xử lý nào phù hợp?
A. Tiếp tục vì kế hoạch đã được khởi tạo trước
B. Gọi thêm công cụ để hoàn tất mọi nhánh còn lại
C. Bỏ các sự kiện mới khỏi nhật ký đang ghi
D. Dừng bước mới và xử lý tác vụ đang thực thi
Đáp án đúng: D

22. Vì sao nên đặt giới hạn thời gian và chi phí cho vòng lặp tác tử?
A. Ngăn vòng lặp vô hạn và chi phí vượt giới hạn
B. Bảo đảm agent không bao giờ cần gọi công cụ
C. Thay việc đọc phản hồi và kiểm chứng kết quả
D. Bảo đảm mọi yêu cầu đều đạt kết quả thành công
Đáp án đúng: A

23. API cấp thưởng hỗ trợ khóa idempotency; lần gọi bị timeout. Cách nào hạn chế phát thưởng hai lần?
A. Đổi mã yêu cầu ở từng lượt gửi lại tác vụ
B. Mở thêm worker để gọi lại tác vụ song song
C. Giữ khóa idempotency chung cho cùng tác vụ
D. Đổi tên công cụ sau mỗi lần gọi thất bại
Đáp án đúng: C

24. Hai nguồn cho trạng thái triển khai mâu thuẫn nhau. Tác tử nên chọn cách xác minh nào?
A. Chọn nguồn có ngôn từ khẳng định mạnh nhất
B. Kiểm chứng nguồn đáng tin và mốc mới nhất
C. Chọn kết quả xuất hiện đầu tiên trong log
D. Lấy giá trị trung gian của hai nguồn dữ liệu
Đáp án đúng: B

25. Tác tử có nhiều Agent Skills được cài sẵn. Khi nào cần chọn một skill?
A. Kích hoạt mọi skill trước mỗi lần dùng tool
B. Chọn skill khi nhiệm vụ khớp điều kiện áp dụng
C. Chỉ chọn skill có tên chứa từ “agent” hoặc “AI”
D. Chọn skill nếu cần truy cập ngoài quyền hiện có
Đáp án đúng: B

26. Khi dùng Agent Skill có kèm script, giới hạn nào vẫn áp dụng?
A. Coi skill là nguồn cấp thêm quyền hệ thống
B. Bỏ qua giới hạn vì skill có tập lệnh riêng
C. Chuyển tài liệu skill cho mọi tool được kết nối
D. Thực hiện skill trong phạm vi quyền hiện có
Đáp án đúng: D

27. Trước khi chạy script được đóng gói trong Agent Skill, tác tử cần làm gì?
A. Đọc hướng dẫn, đầu vào và tác động của script
B. Chạy mọi script để xem script nào phù hợp
C. Cấp quyền quản trị cho mọi script trong skill
D. Sao chép script vào production để dùng ngay
Đáp án đúng: A

28. Tác tử lập trình cần sửa một API được gọi ở nhiều nơi. Bước nào giảm rủi ro hồi quy?
A. Chỉ xem phần UI nơi lỗi đang hiển thị rõ
B. Đoán nơi gọi hàm qua tên của các tệp
C. Viết thay thế mới trước khi mở mã nguồn
D. Kiểm tra hiện trạng và các nơi gọi trước sửa
Đáp án đúng: D

29. Khi tác tử lập trình sửa lỗi đã tái hiện được, cách kiểm tra nào phù hợp nhất?
A. Chạy build nhưng bỏ qua mã thoát lệnh
B. Kiểm đếm số tệp đã được chỉnh sửa
C. Tái hiện lỗi và xác nhận hành vi sau sửa
D. Chỉ dựa vào lời báo hoàn tất của model
Đáp án đúng: C

30. Tác tử thấy working tree có thay đổi chưa commit của người khác. Nên xử lý thế nào?
A. Reset nhánh để có môi trường làm việc sạch
B. Giữ thay đổi hiện có, chỉ sửa đúng phạm vi
C. Xóa mọi bản sửa chưa commit rồi chạy test
D. Format toàn bộ repo trước khi cập nhật file
Đáp án đúng: B

31. Sau khi các bài test hiện có đều qua, vì sao tác tử vẫn cần kiểm tra hành vi trong ứng dụng?
A. Vì bài test có thể bỏ sót hành vi người dùng
B. Vì build thành công luôn xác nhận đúng yêu cầu
C. Vì mọi bài test đều không phát hiện được lỗi
D. Vì benchmark model thay được kiểm tra sản phẩm
Đáp án đúng: A

32. Khi nào phù hợp để phân việc cho hai tác tử con?
A. Chia tác vụ độc lập, chỉ rõ đầu ra từng agent
B. Mỗi agent tự chọn mục tiêu tùy theo công cụ
C. Tạo thêm agent cho mọi thao tác nhỏ như đọc
D. Hai agent cùng sửa một dòng mà không phối hợp
Đáp án đúng: A

33. Khi worker bàn giao cho tác tử điều phối, nội dung báo cáo nào hữu ích nhất?
A. Suy đoán kết quả của những bước chưa thực hiện
B. Toàn bộ lịch sử đối thoại chưa được tóm tắt
C. Tên công cụ đã dùng và lượng token tiêu thụ
D. Kết quả, bằng chứng kiểm tra và trở ngại
Đáp án đúng: D

34. Hai tác tử có nguy cơ cùng sửa một cấu hình dùng chung. Cách nào tránh xung đột?
A. Phân quyền file và tuần tự hóa phần phụ thuộc
B. Cho từng agent bỏ qua thay đổi của agent khác
C. Cho cả hai ghi xong rồi dùng file mới hơn
D. Cho agent nhanh hơn ghi cuối để giải quyết
Đáp án đúng: A

35. Khi đánh giá chuỗi hành động của tác tử, dữ liệu nào giúp tìm nguyên nhân thất bại?
A. Đầu vào, chuỗi tool, phản hồi và trạng thái cuối
B. Số token, thời gian chạy và độ dài lời giải
C. Tên model, số lượt trả lời và chi phí suy luận
D. Số tool sẵn có, ngôn ngữ và kiểu giao diện
Đáp án đúng: A

36. Tác tử báo đã cập nhật file nhưng nội dung đích không đổi. Cách đánh giá nào đúng?
A. Thành công vì mô hình đã báo hoàn tất thao tác
B. Thành công nếu lần gọi tool không có mã lỗi
C. Chưa đạt vì file thực tế không được cập nhật
D. Chưa cần kiểm tra vì nhiệm vụ đã có kế hoạch
Đáp án đúng: C
