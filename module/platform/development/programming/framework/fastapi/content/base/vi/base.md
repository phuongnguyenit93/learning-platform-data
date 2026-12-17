# Xây dựng và triển khai API với FastAPI

FastAPI là framework Python dùng khai báo kiểu để mô tả API, phối hợp với Pydantic để kiểm tra và biểu diễn dữ liệu, đồng thời tạo đặc tả OpenAPI cùng tài liệu tương tác. Module này dành cho người đã nắm Python, HTTP và kiến thức bất đồng bộ cơ bản, muốn xây dựng API có hợp đồng rõ ràng. Bạn sẽ học cách tổ chức endpoint theo tính năng, tách đầu vào với phản hồi và kết nối các thành phần bằng dependency injection.

Thiết kế API cần xét cả vòng đời của dữ liệu lẫn tài nguyên phục vụ request. Kết nối, client dịch vụ ngoài hoặc tài nguyên dùng chung phải được khởi tạo, cung cấp và giải phóng đúng phạm vi. Việc lựa chọn hàm đồng bộ hay bất đồng bộ phụ thuộc vào thư viện được gọi và tính chất công việc; mã I/O chặn, công việc nặng CPU, giới hạn đồng thời và thời gian chờ cần được xử lý có chủ đích. Các quy tắc này đi cùng cách phản hồi lỗi, xác thực và kiểm tra quyền truy cập.

Sau khi học, bạn có thể xây dựng API với mô hình Pydantic, tài liệu OpenAPI và bộ kiểm thử bao phủ dữ liệu hợp lệ, lỗi, quyền truy cập và vòng đời tài nguyên. Bạn cũng có thể chạy ứng dụng qua máy chủ ASGI như Uvicorn, cấu hình môi trường triển khai và đánh giá số worker theo tải cùng bộ nhớ. Mục tiêu là có một API dễ tích hợp, kiểm tra được hành vi và theo dõi được khi vận hành thực tế.
