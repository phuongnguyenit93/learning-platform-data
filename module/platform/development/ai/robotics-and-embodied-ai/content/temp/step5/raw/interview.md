Khi thiết kế robot giao hàng tự hành trong tòa nhà, anh/chị sẽ chuyển mục tiêu giao đúng điểm đến thành yêu cầu đối với cảm biến, định vị, lập kế hoạch và cơ chế dừng an toàn như thế nào?
Vì sao một hệ robot cần phân biệt hệ tọa độ bản đồ, hệ tọa độ thân robot và hệ tọa độ của từng cảm biến khi suy ra vị trí vật cản?
Nếu camera và LiDAR được gắn ở hai vị trí khác nhau trên robot, anh/chị sẽ xác định và kiểm chứng phép biến đổi tọa độ giữa hai cảm biến ra sao?
Khi một cảm biến bị xoay lệch vài độ sau bảo trì, những dấu hiệu nào trong dữ liệu nhận thức có thể giúp phát hiện sai lệch hiệu chuẩn?
Robot kết hợp khung hình camera và dữ liệu IMU có thời điểm ghi nhận lệch nhau 80 ms; anh/chị sẽ đánh giá tác động của sai lệch thời gian khi robot đang quay như thế nào?
Để nhận biết vật cản ở gần robot, anh/chị so sánh giới hạn quan sát của camera RGB, camera độ sâu và LiDAR trong điều kiện ánh sáng và bề mặt khác nhau ra sao?
Một vật thể bị che khuất một phần rồi xuất hiện lại trong hình ảnh, hệ theo dõi đối tượng cần quản lý độ tin cậy và danh tính của vật thể như thế nào?
Khi camera quan sát hành lang thiếu sáng làm mô hình nhận diện vật thể kém ổn định, anh/chị sẽ thiết kế kiểm thử để tách lỗi cảm biến khỏi lỗi mô hình ra sao?
Robot nhìn thấy một người đang di chuyển trong hành lang; thông tin nào cần được ước lượng để phân biệt vật cản động với cấu trúc tĩnh của bản đồ?
Khi LiDAR tạo nhiều điểm nhiễu do mặt kính hoặc bề mặt phản xạ, anh/chị sẽ kiểm chứng chất lượng lọc điểm mà vẫn giữ lại vật cản thật như thế nào?
Robot dùng encoder bánh xe để ước lượng quãng đường nhưng bị trượt trên sàn ướt; anh/chị sẽ phát hiện và định lượng sai số odometry trong tình huống này ra sao?
Nếu IMU xuất hiện độ lệch bias tích lũy theo thời gian, anh/chị sẽ thiết kế phép đo và cách hiệu chuẩn nào để hạn chế trôi góc hướng?
Khi kết hợp odometry, IMU và quan sát LiDAR để ước lượng tư thế robot, anh/chị sẽ xác định mức độ tin cậy của từng nguồn dữ liệu như thế nào?
Trong hành lang thẳng có nhiều đoạn giống nhau, những yếu tố nào khiến robot khó xác định chính xác vị trí hoặc góc hướng dù cảm biến vẫn hoạt động?
Robot khởi động ở một vị trí bất kỳ trong bản đồ đã có sẵn, anh/chị sẽ xác định và cập nhật các giả thuyết vị trí ban đầu như thế nào?
Nếu thuật toán định vị trả tọa độ nhưng mức bất định tăng nhanh qua mỗi mét di chuyển, bộ lập kế hoạch nên thay đổi hành vi robot theo cách nào?
Trong bài toán SLAM, anh/chị sẽ phân biệt lỗi ước lượng quỹ đạo với lỗi cấu trúc bản đồ bằng những dữ liệu và phép đối chiếu nào?
Robot quay lại khu vực từng đi qua và phát hiện loop closure, anh/chị sẽ kiểm chứng đây là cùng địa điểm trước khi hiệu chỉnh toàn bộ quỹ đạo như thế nào?
Nếu hệ SLAM nhận nhầm hai hành lang giống nhau là một vị trí và bản đồ bị méo, anh/chị sẽ truy vết và loại bỏ ràng buộc sai trong quá trình tối ưu ra sao?
Khi xây bản đồ occupancy grid từ các tia đo khoảng cách, anh/chị sẽ phân biệt vùng có vật cản, vùng trống quan sát được và vùng chưa được quan sát như thế nào?
Robot làm việc ở nhà kho có pallet thường xuyên thay đổi vị trí, anh/chị sẽ tách lớp bản đồ cố định và vật cản tạm thời để tránh cập nhật sai bản đồ nền ra sao?
Khi chọn độ phân giải bản đồ lưới cho robot rộng 45 cm, anh/chị sẽ cân nhắc giữa khả năng đi qua lối hẹp, độ chính xác và chi phí tính toán như thế nào?
Bản đồ tòa nhà đã thay đổi sau khi xây thêm một vách ngăn, anh/chị sẽ xác định lúc nào robot cần cập nhật bản đồ hoặc định vị lại như thế nào?
Để chọn đường đi từ vị trí hiện tại đến đích, anh/chị sẽ so sánh tiêu chí chi phí, khả năng đi qua và tính đầy đủ của bộ lập kế hoạch toàn cục ra sao?
Một tuyến đường toàn cục còn hợp lệ nhưng xuất hiện xe đẩy chắn lối ở phía trước, bộ lập kế hoạch cục bộ và toàn cục cần phối hợp cập nhật thế nào?
Khi robot di chuyển gần người đi bộ có thể đổi hướng đột ngột, anh/chị sẽ đưa dự đoán chuyển động và khoảng cách an toàn vào kế hoạch thế nào?
Robot rộng 50 cm gặp cửa rộng 70 cm, anh/chị sẽ xét sai số định vị, độ rộng thân và biên an toàn để quyết định có đi qua hay không ra sao?
Với robot hai bánh dẫn động vi sai, giới hạn quay và vận tốc ảnh hưởng đến việc chuyển đường đi hình học thành quỹ đạo điều khiển như thế nào?
Khi robot mang tải nặng hơn khiến khoảng cách phanh tăng, anh/chị sẽ thay đổi ràng buộc vận tốc và gia tốc của quỹ đạo theo những thông số nào?
Robot rung lắc khi bám đường và bộ điều khiển PID liên tục vượt quá vị trí đích, anh/chị sẽ phân biệt lỗi hiệu chỉnh bộ điều khiển với trễ hoặc nhiễu cảm biến ra sao?
Khi dùng điều khiển dự đoán MPC để bám quỹ đạo, anh/chị sẽ mô hình hóa giới hạn vận tốc, góc lái và khoảng cách tới vật cản như thế nào?
Nếu động cơ đạt ngưỡng bão hòa mô-men trong lúc robot leo dốc, bộ điều khiển và bộ lập kế hoạch cần xử lý sai lệch vận tốc thực tế ra sao?
Một lệnh điều khiển được thực thi muộn 200 ms do nghẽn truyền thông, anh/chị sẽ đánh giá ảnh hưởng tới độ ổn định và điều kiện giảm tốc an toàn như thế nào?
Khi robot bất ngờ phát hiện người đứng trong vùng nguy hiểm, anh/chị sẽ phân biệt chức năng dừng khẩn cấp, dừng bảo vệ và dừng theo kế hoạch ra sao?
Nếu robot mất định vị giữa lúc đang thực hiện nhiệm vụ, những điều kiện nào cho phép dừng tại chỗ, thử định vị lại hoặc yêu cầu người vận hành can thiệp?
Khi LiDAR chính ngắt dữ liệu trong vài giây nhưng camera vẫn hoạt động, anh/chị sẽ xác định mức suy giảm chức năng và điều kiện tiếp tục di chuyển an toàn như thế nào?
Robot gắp hàng bằng tay máy và camera gắn cố định trên thân, anh/chị sẽ hiệu chuẩn quan hệ giữa camera, robot và vị trí gắp như thế nào?
Khi xác định điểm gắp cho một hộp bị che một phần, anh/chị sẽ biểu diễn sai số của tư thế vật thể và chọn hành vi xác minh trước khi gắp ra sao?
Trong thao tác đặt linh kiện vào khay, cảm biến lực phát hiện tiếp xúc sớm hơn dự kiến; anh/chị sẽ phân tích cách điều khiển lực và tiêu chí dừng để tránh làm hỏng linh kiện như thế nào?
Robot không xác định chắc vị trí vật trong kệ sâu; anh/chị sẽ lựa chọn góc quan sát bổ sung và tiêu chí quyết định đã đủ thông tin để thao tác như thế nào?
Đối với nhiệm vụ robot tìm kiện hàng, gắp và giao tới điểm đích, anh/chị sẽ xác định các trạng thái nhiệm vụ, điều kiện chuyển bước và nhánh phục hồi khi thất bại ra sao?
Khi huấn luyện tác tử robot bằng học tăng cường trong mô phỏng, anh/chị sẽ thiết kế phần thưởng để tránh hành vi đạt điểm cao nhưng gây va chạm hoặc bỏ qua mục tiêu như thế nào?
Một chính sách điều khiển học bằng bắt chước chạy tốt trên dữ liệu chuyên gia nhưng lệch quỹ đạo khi gặp trạng thái chưa thấy, anh/chị sẽ phát hiện và xử lý phân bố dữ liệu thay đổi ra sao?
Khi mô phỏng robot di chuyển trên nền gạch nhưng robot thực trượt mạnh hơn, anh/chị sẽ kiểm tra các thông số ma sát, khối lượng và động lực học nào?
Nếu chính sách học trong mô phỏng quá phụ thuộc vào một kiểu ánh sáng hoặc nhiễu cảm biến, anh/chị sẽ xây dựng thí nghiệm domain randomization để kiểm tra khả năng tổng quát hóa thế nào?
Khi so sánh hai chính sách điều hướng trong mô phỏng, anh/chị sẽ thiết kế bộ tình huống, hạt giống ngẫu nhiên và cách thống kê để tránh kết luận từ vài lượt chạy thuận lợi ra sao?
Để quyết định một hệ thống robot đã đủ điều kiện chuyển từ mô phỏng sang thiết bị thực, anh/chị sẽ đặt tiêu chí ngưỡng cho sai số định vị, va chạm, độ trễ và khả năng phục hồi như thế nào?
Trước khi thử nghiệm chính sách điều khiển mới trên robot thực, anh/chị sẽ phân tầng thử nghiệm từ không tải, tốc độ thấp đến môi trường có người và quy định điểm dừng ra sao?
Trong thử nghiệm robot thực, nhật ký cần lưu những tín hiệu cảm biến, ước lượng trạng thái, lệnh điều khiển và sự kiện an toàn nào để tái dựng một lần thất bại?
Anh/chị sẽ dùng chỉ số sai số quỹ đạo tuyệt đối và sai số chuyển động tương đối để nhận diện các kiểu lỗi định vị khác nhau như thế nào?
Bộ điều hướng có tỷ lệ đến đích cao nhưng thường đi sát vật cản và tốn nhiều thời gian, anh/chị sẽ xây dựng bộ chỉ số chất lượng nào ngoài tỷ lệ hoàn thành nhiệm vụ?
Khi một hệ robot đạt kết quả tốt trong mô phỏng nhưng giảm mạnh sau triển khai thực tế, anh/chị sẽ thiết kế phép đối chứng để tìm nguồn sai lệch từ cảm nhận, ước lượng, lập kế hoạch hoặc điều khiển ra sao?
