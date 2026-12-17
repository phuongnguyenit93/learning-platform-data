# Lập trình đồng thời trong Go

Module này dành cho người đã nắm hàm, kiểu dữ liệu, interface và xử lý lỗi trong Go, muốn xây dựng chương trình thực hiện nhiều công việc cùng lúc. Bạn sẽ học goroutine, channel, select, đồng bộ bộ nhớ và context, rồi kết hợp chúng thành nhóm tác vụ, pipeline và worker pool có giới hạn tải. Mục tiêu là thiết kế luồng công việc có thể giải thích được cách phối hợp, cách truyền lỗi và cách kết thúc.

Tư duy cốt lõi là xác định quyền sở hữu dữ liệu cùng vòng đời của từng goroutine. Với trạng thái chia sẻ, cần chỉ ra cơ chế đồng bộ bảo đảm việc đọc quan sát được kết quả ghi theo [mô hình bộ nhớ Go](https://go.dev/ref/mem). Với channel, cần làm rõ bên gửi, bên nhận và bên có trách nhiệm đóng. Với công việc có giới hạn tài nguyên, cần quyết định số tác vụ hoạt động, lượng việc được xếp hàng và hành vi khi quá tải.

Việc dừng tác vụ cần được thiết kế ngay từ đầu. Context truyền tín hiệu hủy theo cơ chế hợp tác. Gọi cancel không chờ công việc kết thúc, như [tài liệu context](https://pkg.go.dev/context) nêu rõ. Vì vậy, mỗi tác vụ cần quan sát tín hiệu phù hợp, thu hồi tài nguyên và có cơ chế để bên quản lý chờ hoàn tất. Kết thúc module, bạn có thể chọn cách đồng bộ phù hợp, xây dựng xử lý đồng thời có giới hạn, tổ chức dừng có kiểm soát và kiểm thử các đường thành công, lỗi, hủy hoặc quá tải.
