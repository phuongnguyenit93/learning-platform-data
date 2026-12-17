---
lessons:
  - "Đánh giá .NET MAUI qua một màn hình dùng XAML, liên kết dữ liệu và tính năng cần mã riêng từng nền tảng"
---

# Đánh giá một màn hình .NET MAUI

Dựng bằng XAML một danh sách có ba ghi chú N01 “Kế hoạch tuần”, N02 và N03 cùng tên “Họp nhóm”. Dùng liên kết dữ liệu cho ô tìm kiếm, danh sách và lệnh mở ghi chú. Thêm một thao tác chia sẻ qua dịch vụ của thiết bị.

- Nhập “họp” phải còn hai hàng. Chọn N03 rồi xoay thiết bị, kiểm tra mã được chọn.
- Hủy bảng chia sẻ phải giữ nguyên lựa chọn và từ khóa. Khi thiết bị không hỗ trợ, hiển thị lựa chọn thay thế.
- Chạy cùng thao tác trên Android và iOS. Đánh dấu phần XAML, mô hình trạng thái, lớp giao tiếp thiết bị và đoạn phải viết riêng nếu có.

Nộp bảng thời gian triển khai, lỗi gặp ở từng nền tảng và thay đổi cần làm để thêm một hành động mới. Nêu điều kiện chọn MAUI dựa trên kết quả của màn hình này và chỉ ra phần chưa đủ dữ liệu để kết luận.
