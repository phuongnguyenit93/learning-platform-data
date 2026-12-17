# Lập trình phản ứng trong Angular

Lập trình phản ứng giúp tổ chức mối liên hệ giữa trạng thái, sự kiện và giao diện khi dữ liệu thay đổi theo thời gian. Module này dành cho người đã có nền tảng TypeScript, component, service và dependency injection trong Angular. Bạn sẽ sử dụng Signals, RxJS và NgRx để kết hợp dữ liệu đồng bộ với thao tác bất đồng bộ, đồng thời giữ rõ trách nhiệm cập nhật trạng thái.

Tư duy nền tảng là xác định nguồn dữ liệu gốc, suy ra giá trị cần hiển thị và biểu diễn tác dụng phụ theo một luồng có thể giải thích. Signals phù hợp với việc đọc trạng thái hiện tại và theo dõi phụ thuộc; Observable hỗ trợ phối hợp chuỗi sự kiện cùng quy tắc về thời gian, lỗi và hủy đăng ký. Khi kết nối hai cơ chế, cần quan tâm giá trị ban đầu, thời điểm phát dữ liệu và vòng đời của nơi sử dụng. Với yêu cầu mạng liên tiếp, cách điều phối phải bảo đảm kết quả cũ không làm sai trạng thái mới nhất.

Qua thực hành, bạn sẽ xây dựng luồng tìm kiếm và tải dữ liệu, quản lý trạng thái tải hoặc lỗi, dọn dẹp đăng ký và lựa chọn phạm vi quản lý trạng thái phù hợp. SignalStore và NgRx Store cung cấp các cách tổ chức cập nhật khi ứng dụng cần thêm cấu trúc và khả năng truy vết. Kết quả hướng tới là mã phản ứng dễ kiểm thử, xử lý được chuỗi sự kiện bất thường và có hành vi rõ ràng khi component kết thúc hoặc yêu cầu bị thay thế.
