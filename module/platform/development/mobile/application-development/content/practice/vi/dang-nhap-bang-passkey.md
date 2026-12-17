---
lessons:
  - "So sánh cách tạo và sử dụng passkey với Credential Manager trên Android và AuthenticationServices trên iOS"
  - "Kiểm thử đăng nhập khi người dùng hủy chọn passkey, đổi thiết bị hoặc chuyển sang phương thức dự phòng"
---

# Theo dõi một lượt đăng nhập bằng passkey

Dùng tài khoản thử A và hai thiết bị thử. Chuẩn bị máy chủ thử có thể phát yêu cầu mới, xác minh phản hồi và đánh dấu yêu cầu đã dùng. Lập hai cột cho Credential Manager và AuthenticationServices.

| Ca | Cần quan sát |
|---|---|
| Tạo passkey và đăng nhập thành công | Phiên A chỉ được mở sau khi máy chủ xác minh thành công |
| Hủy trong hộp thoại chọn tài khoản | Không có phiên mới. Người dùng có thể chủ động thử lại |
| Đổi thiết bị | Ghi rõ thiết bị thứ hai có truy cập được passkey hay không. Thử cả trường hợp cần phương thức dự phòng |
| Thay phương thức đăng nhập giữa chừng | Đóng luồng cũ. Phản hồi về trễ không được thay phiên đã chọn |
| Gửi lại phản hồi đã được xử lý trong bộ thử | Không mở thêm phiên |

Nộp sơ đồ tương tác và bảng trạng thái theo từng ca. Chỉ ghi mã ca, loại kết quả và thời gian. Không lưu dữ liệu xác thực vào nhật ký.
