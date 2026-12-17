---
lessons:
  - "Tạo archive Release từ scheme và môi trường API đã kiểm tra"
  - "Kiểm tra phiên bản, ký, biểu tượng và tài nguyên trong archive"
  - "Lưu dSYM và liên kết với đúng build để đọc lỗi sau này"
  - "Xuất bản dựng từ Xcode Archive và kiểm tra chữ ký của tệp phân phối cục bộ"
  - "Kiểm tra tính hợp lệ và tải bản dựng lên App Store Connect"
  - "Phân phối qua nhóm TestFlight nội bộ hoặc bên ngoài phù hợp"
---

# Đối chiếu hai cách phân phối sổ tay từ Xcode Archive

Dùng dự án thử đã có mã định danh, cấu hình ký và quyền phân phối phù hợp. Tạo một archive Release và ghi lại bundle identifier, phiên bản, số bản dựng và nhóm phát triển. Đối chiếu cùng archive cho hai phương án.

| Phương án | Việc cần kiểm tra |
|---|---|
| Xuất tệp cục bộ | Trong Organizer, chọn hình thức phân phối phù hợp với thiết bị thử đã đăng ký. Xuất vào thư mục riêng. Đối chiếu thông tin ứng dụng, chữ ký và hồ sơ cấp phép của gói với thiết bị đích. Ghi lại kết quả cài thử nếu có thiết bị phù hợp. |
| Tải lên App Store Connect | Kiểm tra tính hợp lệ của bản dựng, nhóm phát triển, định danh và số bản dựng trước khi tải. Chỉ thực hiện trên tài khoản thử được phép. Ghi trạng thái xử lý riêng với trạng thái đã sẵn sàng cho người thử TestFlight. |

Thử một bản cấu hình có định danh khác với hồ sơ dự kiến. Phát hiện sai lệch trước khi phân phối và ghi rõ nơi kiểm tra. Không đưa khóa ký, mã truy cập hoặc nội dung hồ sơ cấp phép vào bài nộp.

Nộp bảng đối chiếu hai phương án, bằng chứng nhận diện đúng bản dựng và kết quả kiểm tra nâng cấp trên thiết bị thử. Nếu chỉ phân tích cấu hình, đánh dấu bước chưa chạy và không ghi nhận đã phân phối.
