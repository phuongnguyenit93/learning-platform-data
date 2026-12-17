# Xây dựng dịch vụ HTTP với Express

Express cung cấp lớp định tuyến và middleware để xây dựng ứng dụng HTTP trên Node.js. Một yêu cầu đi qua các bước đã đăng ký theo thứ tự, được đọc dữ liệu, kiểm tra điều kiện và chuyển đến logic xử lý trước khi nhận phản hồi. Hiểu luồng request–response này giúp bạn tổ chức dịch vụ có hành vi rõ ràng, đồng thời xác định được bước nào chịu trách nhiệm khi yêu cầu bị treo, trả sai kết quả hoặc phát sinh lỗi.

Học phần dành cho người đã biết JavaScript, Promise, async/await và HTTP cơ bản. Trong dự án đăng ký khóa học, bạn tổ chức router, middleware, phiên và quyền truy cập theo tổ chức. Hãy mô tả bộ lọc và phân trang của `GET /courses`, dữ liệu gửi tới `POST /enrollments` và lỗi theo trường trong OpenAPI. Hai giao diện Angular và Vue dùng chung hợp đồng cùng bộ dữ liệu mẫu.

Dùng SuperTest để kiểm tra các trường hợp thiếu quyền (403), xung đột phiên bản (409) và dữ liệu không hợp lệ (422). Gửi lại cùng một yêu cầu với cùng khóa chống trùng chỉ được tạo một hồ sơ. Khi kết quả xét duyệt được lưu, máy chủ phát sự kiện SSE có định danh. Bạn sẽ kiểm tra hồi quy khi nâng cấp Express 5, cấu hình reverse proxy và thử dừng container khi vẫn còn yêu cầu đang xử lý.
