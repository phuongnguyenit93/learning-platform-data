# Phát triển ứng dụng Angular theo tính năng

Ứng dụng Angular trong học phần này cho phép học viên tìm khóa học, điền hồ sơ qua nhiều bước và theo dõi kết quả xét duyệt. Bạn cần biết HTML, CSS, TypeScript và Angular cơ bản. Mỗi tính năng có component, service và trạng thái riêng để dễ kiểm thử và thay đổi.

Bạn dùng Router để lưu bộ lọc và số trang trên URL, Signals để theo dõi kết quả và HttpClient để gọi API Express theo hợp đồng OpenAPI. Khi học riêng phần giao diện, bạn có thể mô phỏng phản hồi theo cùng hợp đồng. Angular Material và CDK hỗ trợ nhập liệu bằng bàn phím, quản lý focus và hiển thị thông báo theo ngôn ngữ của người dùng. Máy chủ kiểm tra lại dữ liệu và quyền trước khi lưu.

Trước khi triển khai, hãy kiểm tra bốn tình huống. Mở lại URL phải khôi phục đúng bộ lọc. Phản hồi đến muộn không được thay thế kết quả mới. Khi mất mạng giữa lúc nhập, bạn có thể tiếp tục từ bản nháp sau khi tải lại trang. Nếu nhận hai lần cùng một sự kiện xét duyệt qua SSE, số hồ sơ chờ duyệt chỉ thay đổi một lần. Bạn sẽ tự động hóa những kiểm tra này trong CI và theo dõi lỗi sau phát hành.
