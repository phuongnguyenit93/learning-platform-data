---
lessons:
  - "Khai báo cầu nối dart:js_interop để gọi chức năng chia sẻ của trình duyệt và xử lý khi không hỗ trợ"
  - "Dùng import có điều kiện để cùng giao diện chia sẻ chạy được trên web và điện thoại"
---

# Chia sẻ đường dẫn từ web và điện thoại

Tạo giao diện Dart chung nhận đường dẫn tương đối `/notes/N03` và trả về một trong bốn trạng thái thành công, đã hủy, không hỗ trợ hoặc lỗi. Ghép đường dẫn với miền thử của ứng dụng. Không đính kèm nội dung ghi chú, mã phiên hay thông tin cá nhân.

| Tình huống | Kết quả cần kiểm tra |
|---|---|
| Trình duyệt hỗ trợ chia sẻ, người dùng bấm nút và hoàn tất | Gọi API một lần với đúng đường dẫn |
| Người dùng đóng bảng chia sẻ | Trả trạng thái đã hủy, không tự chép vào clipboard |
| Trình duyệt thiếu API | Cho người dùng chọn sao chép đường dẫn |
| API từ chối vì lỗi khác | Báo lỗi có thể thử lại, phân biệt với người dùng hủy |
| Mở trên điện thoại | Dùng triển khai dành cho thiết bị. Bản dựng không cần tải mã JavaScript |

Viết lớp bọc web bằng dart:js_interop và chọn triển khai qua import có điều kiện. Thử bằng đối tượng giả trước khi chạy trên trình duyệt và thiết bị. Nộp kết quả biên dịch hai đích và một ca chứng minh việc mở liên kết vẫn yêu cầu quyền đọc N03.
