# Quản lý bộ nhớ trong C

Sau khi một mảng được mở rộng, những con trỏ đã trả về cho mã gọi còn dùng được không? Câu hỏi này dẫn vào cách xác định thời gian sống, giới hạn truy cập và quyền sở hữu từng vùng nhớ trong chương trình C.

Bạn sẽ xây một kho bản ghi, quy định khi nào cần sao chép dữ liệu và ai có trách nhiệm giải phóng. Để kiểm tra đường lỗi, bạn sẽ chủ động làm thất bại một lần cấp phát giữa chừng, đối chiếu dữ liệu trước và sau thao tác rồi đọc báo cáo của AddressSanitizer và Memcheck.
