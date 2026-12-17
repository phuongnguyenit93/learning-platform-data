---
lessons:
  - "Đo số lần sao chép bộ đệm ảnh khi gọi thư viện C++ qua JNI và qua lớp bọc Swift"
  - "Đối chiếu mã bản dựng với ký hiệu gỡ lỗi khi đọc báo cáo lỗi native từ Android NDK và iOS"
---

# Truy vết bộ đệm ảnh qua hai lớp bọc native

Dùng ảnh RGBA 256 × 256, không có byte đệm cuối hàng. Mỗi điểm ảnh mang bốn giá trị 10, 20, 30, 255. Thư viện C++ đổi chỗ kênh đỏ và xanh dương. Đối chiếu kết quả khi gọi qua JNI và qua lớp bọc cho Swift.

1. Xác nhận đầu vào có 262.144 byte. Sau khi đổi, điểm đầu và cuối đều là 30, 20, 10, 255. Gọi lần thứ hai trên kết quả phải khôi phục toàn bộ ảnh ban đầu.
2. Vẽ đường đi của dữ liệu từ giao diện đến thư viện và trở lại. Đo số lần cấp phát, số byte sao chép và tổng thời gian trên cùng số lượt. Ghi riêng trường hợp công cụ không quan sát được một lần sao chép.
3. Dùng một báo cáo lỗi mẫu của bản thử và hai bộ ký hiệu từ hai bản dựng. Khớp mã bản dựng hoặc UUID trước khi giải mã. Ghi rõ thư viện, hàm và dòng mã nếu có đủ thông tin.

Nộp kết quả kiểm tra từng byte, bảng đo và bản giải thích cách chọn ký hiệu gỡ lỗi. Không kết luận số lần sao chép chỉ từ thời gian chạy.
