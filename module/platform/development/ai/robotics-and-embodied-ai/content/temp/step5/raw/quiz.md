Robot đo một điểm bằng lidar và cần đặt điểm đó lên bản đồ toàn cục. Chuỗi biến đổi nào phù hợp?
A. Ghép biến đổi lidar sang thân rồi thân sang bản đồ
B. Chỉ cộng tọa độ lidar với gốc bản đồ theo trục x
C. Chỉ dùng phép quay lidar, bỏ qua tịnh tiến của thân robot
D. Ghép biến đổi camera sang bản đồ dù điểm từ lidar
Đáp án đúng: A

Robot dùng encoder bánh xe để ước lượng vị trí và bị lệch dần khi đi trên sàn trơn. Nguyên nhân nào phù hợp?
A. Tích lũy sai số vị trí do bánh xe bị trượt
B. Độ lệch vị trí do bản đồ chứa vật cản thay đổi liên tục
C. Sai số phóng đại khi camera tự thay đổi tiêu cự khi chạy
D. Sai lệch do bộ phát lệnh bị trễ so với giờ hiển thị
Đáp án đúng: A

Robot tích phân vận tốc góc từ IMU để theo dõi hướng trong thời gian dài. Nguy cơ nào xuất hiện?
A. Độ phân giải bản đồ chiếm chỗ quá thô theo chiều ngang
B. Sai khác giữa hai phép đo khoảng cách lidar liên tiếp
C. Độ lệch giữa tâm ảnh và trục quang học của camera
D. Độ lệch bias con quay tích lũy khi tích phân góc
Đáp án đúng: D

Trong bộ lọc Kalman mở rộng, innovation của một phép đo vị trí là đại lượng nào?
A. Hiệu giữa trạng thái mới và trạng thái trước hiệu chỉnh
B. Hiệu giữa hai phép đo độc lập của cùng một cảm biến
C. Hiệu giữa lệnh điều khiển và tốc độ bánh đo từ encoder
D. Hiệu số đo thực và số đo dự đoán từ trạng thái
Đáp án đúng: D

Bộ lọc trạng thái nhận một vị trí GNSS khác xa quỹ đạo odometry. Cách kiểm tra ngoại lai nào phù hợp?
A. Giữ mọi quan sát nếu chúng có timestamp mới nhất
B. Loại quan sát có độ lệch chuẩn hóa vượt ngưỡng
C. Cộng trọng số cho quan sát có giá trị lớn nhất
D. Đặt ma trận hiệp phương sai bằng không khi sai lệch
Đáp án đúng: B

Camera và lidar cùng quan sát vật thể đang di chuyển nhưng thời điểm đo khác nhau. Cách ghép dữ liệu nào hợp lý?
A. Chỉ ghép các ảnh có độ phân giải bằng đầu ra lidar
B. Ghép theo timestamp hiệu chỉnh trong cửa sổ cho phép
C. Thay mọi thời điểm cảm biến bằng thời điểm xử lý cuối
D. Ghép ảnh và quét lidar theo thứ tự nhận được ở máy
Đáp án đúng: B

Khi hiệu chuẩn ngoại tại giữa camera và lidar, tham số cốt lõi cần tìm là gì?
A. Ước lượng phép quay và tịnh tiến giữa hai cảm biến
B. Ước lượng ngưỡng độ sáng ảnh cho từng cảnh quan sát
C. Ước lượng đường kính bánh xe từ chuỗi encoder
D. Ước lượng mức nhiễu lidar theo mật độ vật cản
Đáp án đúng: A

Nhóm đánh giá định vị robot bằng ATE trên tập đường chạy có quỹ đạo chuẩn. ATE đo điều gì?
A. Độ lệch gia tốc đo từ IMU so với lệnh cấp thực tế cho động cơ
B. Độ trễ từ khi nhìn thấy vật cản đến khi robot dừng
C. Sai số quỹ đạo ước lượng so với mốc thực sau căn chỉnh
D. Mức sai khác giữa hai bản đồ tạo từ cùng cảm biến
Đáp án đúng: C

Robot giao hàng trong tòa nhà phải đến đích xa và né người đi lại. Cách chia nhiệm vụ lập kế hoạch nào hợp lý?
A. Lập tuyến trên bản đồ một lần, không xét người đang di chuyển
B. Dùng cảm biến gần để lập toàn bộ tuyến, giữ đường cục bộ cố định
C. Dùng bản đồ lập tuyến tổng thể, né vật cản cục bộ
D. Để bộ điều khiển vận tốc tự chọn cả đường dài lẫn né tránh
Đáp án đúng: C

Trong A*, điều kiện nào giúp heuristic không làm mất bảo đảm tìm đường tối ưu?
A. Heuristic thường lớn hơn chi phí còn lại để đi nhanh hơn
B. Heuristic không vượt chi phí tối ưu còn lại tới đích
C. Heuristic bằng chi phí đã đi qua trên đường hiện tại
D. Heuristic được thay bằng số lượng nút đã duyệt
Đáp án đúng: B

Robot ô tô dùng thuật toán mở rộng cây để tìm quỹ đạo trong bãi đỗ hẹp. Kiểm tra nào tránh đường đi bất khả thi?
A. Kiểm tra chỉ điểm cuối của mỗi cạnh trong cây tìm kiếm
B. Nối bất kỳ hai nút gần nhau mà không xét góc lái
C. Mở rộng cây theo bước đi cố định của lưới bản đồ
D. Chọn cạnh theo ràng buộc động học và góc lái
Đáp án đúng: D

Trên lối đi có người di chuyển cắt ngang, bộ lập kế hoạch cục bộ nên làm gì?
A. Giữ tuyến cũ nếu bản đồ tĩnh chưa thay đổi
B. Cập nhật tuyến chỉ khi robot đã chạm vật cản
C. Dự đoán chuyển động gần và tái đánh giá quỹ đạo
D. Bỏ vật cản đang di chuyển khỏi vùng lập kế hoạch
Đáp án đúng: C

Khi cập nhật bản đồ chiếm chỗ từ một tia lidar có điểm phản xạ, cách ghi nhận nào phù hợp?
A. Chỉ tăng độ chiếm chỗ khi tia lidar chạm vật
B. Chỉ giảm độ chiếm chỗ tại các điểm sau vật cản
C. Đặt mọi ô vừa quan sát thành xác suất tuyệt đối
D. Cập nhật vùng tia đi qua và ô tại điểm phản xạ
Đáp án đúng: D

Robot SLAM quay lại hành lang đã đi qua nhưng odometry bị trôi. Phát hiện loop closure có ích gì?
A. Khóa bản đồ sau khi robot quay đủ một vòng
B. Hủy đo odometry trong mọi lần quay về điểm cũ
C. Nhận ra nơi đã qua để hiệu chỉnh trôi quỹ đạo
D. Tăng tần số quét lidar khi robot đến vị trí cũ
Đáp án đúng: C

Robot bị đưa đến vị trí khác khi đang tắt cảm biến, rồi định vị lại bằng bản đồ. Cách nào phù hợp?
A. Chỉ tăng gain PID để robot quay tìm lại hướng
B. Giữ nhiều giả thuyết vị trí và tái cân trọng số
C. Chỉ tin số encoder từ thời điểm chuyển vị trí
D. Lấy tọa độ đích làm vị trí hiện tại để khởi tạo
Đáp án đúng: B

Hệ tọa độ map và odom trong robot di động thường phục vụ hai nhu cầu nào?
A. Map sửa trôi toàn cục, odom giữ chuyển động liên tục
B. Map luôn trùng odom, bỏ qua phép hiệu chỉnh toàn cục
C. Map chỉ cập nhật bằng encoder, odom chỉ dùng lidar
D. Map đổi theo robot, odom cố định theo tòa nhà
Đáp án đúng: A

Robot tay máy di chuyển đầu công tác qua nhiều điểm liên tiếp. Cách nào giảm giật khi thực thi quỹ đạo?
A. Giảm số điểm quỹ đạo dù tốc độ đổi đột ngột
B. Giữ vận tốc cực đại trên mọi đoạn kể cả góc cua
C. Chỉ lọc tọa độ đích, bỏ qua profile vận tốc
D. Ràng buộc gia tốc và độ giật khi nội suy quỹ đạo
Đáp án đúng: D

Robot có thân rộng 60 cm di chuyển trong hành lang có vật cản. Bản đồ cần xử lý hình dạng robot ra sao?
A. Nới vùng cấm theo kích thước robot và biên an toàn
B. Tính tránh va chạm chỉ với tâm hình học của robot
C. Giữ bản đồ vật cản như cũ cho mọi loại robot
D. Giảm kích thước robot trong bản đồ để tăng thông hành
Đáp án đúng: A

Bộ điều khiển PID điều khiển bánh xe bị giới hạn lực kéo. Anti-windup xử lý vấn đề nào?
A. Hạn chế tích lũy tích phân khi cơ cấu bị bão hòa
B. Tăng liên tục thành phần I khi vận tốc chưa đạt
C. Loại tín hiệu P khi động cơ vừa đến giới hạn
D. Giảm chu kỳ lấy mẫu mà giữ nguyên tích phân
Đáp án đúng: A

Robot dùng Model Predictive Control để điều khiển chuyển động gần chướng ngại. Đặc trưng nào phù hợp?
A. Tối ưu lệnh chỉ theo sai số vị trí tức thời
B. Tối ưu chuỗi điều khiển có ràng buộc trạng thái
C. Chọn lệnh theo quỹ đạo đã ghi từ lần chạy trước
D. Chỉ điều chỉnh gain PID sau mỗi chu kỳ tính toán
Đáp án đúng: B

Khi robot có mô hình động lực học đủ tin cậy, điều khiển feedforward hỗ trợ phản hồi thế nào?
A. Phản ứng sau khi sai số điều khiển vượt ngưỡng
B. Tích lũy sai số để tự tăng lực khi robot chạy
C. Bù lệnh theo mô hình chuyển động trước khi có sai số
D. Thay lệnh điều khiển bằng phép đo vị trí hiện tại
Đáp án đúng: C

Robot phản hồi chậm vì tín hiệu cảm biến và lệnh truyền qua mạng có độ trễ. Phương án nào phù hợp?
A. Tính đến độ trễ đo và lệnh khi dự đoán trạng thái
B. Dùng trạng thái đo cũ như thể được đo ở hiện tại
C. Tăng gain liên tục để che độ trễ truyền thông
D. Giảm tần suất cập nhật điều khiển dù chưa kiểm chứng
Đáp án đúng: A

Robot kết hợp nhận dạng đối tượng từ camera với bản đồ chiếm chỗ lidar. Biểu diễn nào phù hợp?
A. Lưu nhãn ngữ nghĩa làm tọa độ robot trong bản đồ
B. Dùng bản đồ chiếm chỗ để đặt nhãn vật thể trực tiếp
C. Xem nhãn camera như thay thế mọi khoảng cách đo
D. Kết hợp nhãn đối tượng với vùng chiếm chỗ hình học
Đáp án đúng: D

Bài toán inverse kinematics của tay máy sáu khớp có mục tiêu chính nào?
A. Ước lượng nhiễu khớp từ ảnh camera của bàn tay
B. Tính tư thế đầu công tác từ góc khớp đã biết
C. Tìm góc khớp thỏa tư thế đầu công tác mong muốn
D. Dự báo lệnh bơm hút từ áp lực tiếp xúc cảm biến
Đáp án đúng: C

Tay kẹp vật có cảm biến xúc giác báo bắt đầu trượt trong lúc nâng. Cách điều khiển nào phù hợp?
A. Tăng lực kẹp cố định mà không xét vật liệu bề mặt
B. Giảm lực kẹp mỗi khi cảm biến báo có tiếp xúc
C. Dùng tín hiệu trượt để chỉnh lực kẹp trong giới hạn
D. Chỉ dựa vào vị trí ngón tay để suy ra lực ma sát
Đáp án đúng: C

Robot SLAM làm việc giữa nhiều người đi lại. Khi dựng bản đồ tĩnh cần xử lý điểm từ vật thể động thế nào?
A. Coi mọi điểm lidar chuyển động là mốc cố định
B. Đưa người qua lại vào bản đồ tĩnh để ghép quét
C. Loại toàn bộ khung quét có vật thể di chuyển
D. Tách điểm động trước khi cập nhật mốc bản đồ tĩnh
Đáp án đúng: D

Chính sách điều khiển robot học theo thao tác người hướng dẫn nhưng dễ lệch khỏi quỹ đạo khi tự chạy. Cách cải thiện nào hợp lý?
A. Chỉ huấn luyện lâu hơn trên đúng lộ trình có sẵn
B. Thêm dữ liệu từ trạng thái lệch khỏi quỹ đạo mẫu
C. Giảm nhiễu cảm biến khi quay lại bộ dữ liệu cũ
D. Chỉ tăng số epoch mà không thay đổi tập trạng thái
Đáp án đúng: B

Robot học tăng cường nhận reward cao bằng cách xoay vòng tại chỗ nhưng không giao hàng. Bước đánh giá nào cần thiết?
A. Chọn chính sách có tổng reward cao nhất ngay
B. Kiểm tra hành vi thực tế và điều kiện nhiệm vụ
C. Chỉ tăng hệ số thưởng để gia tăng độ tin cậy
D. Chỉ đánh giá reward bằng môi trường huấn luyện
Đáp án đúng: B

Khi huấn luyện chính sách trong mô phỏng để chuyển sang robot thật, domain randomization nên thay đổi gì?
A. Cố định hoàn toàn ma sát và khối lượng như một mẫu
B. Chỉ thay màu nền để tăng số lượng ảnh mô phỏng
C. Biến thiên ma sát, cảm biến và động lực trong mô phỏng
D. Giữ một cấu hình duy nhất rồi tăng số tập chạy
Đáp án đúng: C

Chính sách học gặp tín hiệu cảm biến ngoài điều kiện đã kiểm thử khi chạy thực. Hành vi nào phù hợp?
A. Chuyển sang chế độ an toàn khi điều kiện không tin cậy
B. Giữ lệnh cuối vì chính sách đã học trên mô phỏng đủ lâu
C. Tăng tốc để thoát khỏi vùng có cảm biến nhiễu
D. Bỏ qua cảnh báo nếu xác suất action vẫn cao
Đáp án đúng: A

Trước khi cho robot thật chạy chính sách học từ mô phỏng trong hành lang, thử nghiệm nào cần ưu tiên?
A. Cho chạy tối đa tốc độ để thu đủ dữ liệu sớm
B. Thử có giám sát, giới hạn tốc độ và dừng khẩn
C. Bỏ giới hạn lực nếu mô phỏng không có va chạm
D. Chuyển toàn bộ điều khiển sang chính sách học ngay
Đáp án đúng: B

Khi so sánh một chính sách mô phỏng với bản chạy robot thật, bộ chỉ số nào phản ánh chất lượng chuyển giao?
A. So sánh reward trung bình của các lần chạy mô phỏng ngẫu nhiên
B. Chỉ đo tốc độ tối đa trên đường thử không vật cản
C. Chỉ so kết quả sau huấn luyện ở đúng một random seed
D. Đo tỷ lệ hoàn thành, sai số và vi phạm an toàn trên robot
Đáp án đúng: D
