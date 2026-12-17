# Khai phá quy trình từ nhật ký sự kiện

Một hóa đơn có thể liên kết với nhiều đơn hàng. Nếu mỗi liên kết được đếm như một lần duyệt mới, nhật ký phân tích sẽ xuất hiện những vòng lặp chưa từng xảy ra. Vì vậy, lựa chọn đối tượng theo dõi quyết định cách đọc đường đi thực tế của hồ sơ.

Bạn sẽ xây nhật ký bảo toàn định danh sự kiện, khám phá các biến thể và so sánh luồng thực tế với quy trình chuẩn. Sau khi loại sai lệch do cách ghép dữ liệu, bạn sẽ đo thời gian chờ và kiểm tra kết quả cải tiến trên các nhóm hồ sơ tương đương.
