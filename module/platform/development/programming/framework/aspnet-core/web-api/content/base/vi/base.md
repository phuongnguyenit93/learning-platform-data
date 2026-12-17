# Web API với ASP.NET Core

Khi một yêu cầu tạo đơn hàng thiếu trường bắt buộc, ứng dụng gọi API cần nhận được lỗi có cấu trúc nhất quán. Bạn sẽ thiết kế hợp đồng HTTP rồi triển khai cùng chức năng bằng Minimal APIs và controller để so sánh cách nhận tham số, kiểm tra dữ liệu và trả lỗi.

Bộ kiểm thử đối chiếu phản hồi thật với tài liệu OpenAPI và chạy lại các yêu cầu của ứng dụng khách cũ. Dự án cuối mở rộng sang thông báo trạng thái bằng SignalR và truy vấn nội bộ bằng gRPC, với các tình huống mất kết nối hoặc hết thời hạn.
