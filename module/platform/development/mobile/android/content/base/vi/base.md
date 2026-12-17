# Lập trình ứng dụng Android

Nếu đã biết lập trình cơ bản, bạn có thể bắt đầu xây dựng một ứng dụng sổ tay Android bằng Kotlin và Jetpack Compose. Người dùng có thể đọc, tạo, sửa và tìm ghi chú khi mất mạng. Khi có kết nối trở lại, ứng dụng đồng bộ các thay đổi với máy chủ.

Bạn dùng ViewModel và Flow để đưa dữ liệu từ Room lên màn hình Compose. Qua các lần xoay màn hình, đóng ứng dụng và nâng cấp phiên bản, bạn sẽ phân biệt trạng thái giao diện cần khôi phục với bản nháp cần lưu bền. Bạn cũng thiết kế hàng đợi thay đổi, dùng WorkManager để lên lịch đồng bộ và xử lý hai tình huống thường gặp khi lưu ghi chú. Máy chủ có thể đã ghi nhận thay đổi dù điện thoại chưa nhận được phản hồi, hoặc một thiết bị khác có thể vừa sửa cùng ghi chú.

Trước khi phát hành thử, bạn kiểm tra khả năng phục hồi dữ liệu trên thiết bị, thử giao diện với cỡ chữ lớn và TalkBack, rồi đo thời gian khởi động và độ mượt khi cuộn danh sách. Cuối cùng, bạn chuẩn bị Android App Bundle đã ký, đưa bản dựng lên kênh thử nghiệm và hoàn thiện hồ sơ Google Play.
