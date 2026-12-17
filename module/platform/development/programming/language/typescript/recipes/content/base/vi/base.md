# Mẫu TypeScript cho ứng dụng thực tế

Khi viết hàm cập nhật hồ sơ, làm sao để trường `email` chỉ nhận chuỗi còn `notifications` chỉ nhận giá trị đúng hoặc sai? Nếu tên trường và giá trị được khai báo độc lập, một số tổ hợp sai vẫn có thể lọt qua. TypeScript Recipes tập hợp các mẫu mã giữ được quan hệ đó khi dữ liệu đi qua hàm tiện ích, biểu mẫu, API và bộ quản lý trạng thái.

Mỗi mẫu bắt đầu bằng một bài toán, kèm mã có thể chạy, kiểu kết quả mong đợi và một trường hợp trình biên dịch cần từ chối. Bạn cũng kiểm tra giá trị thực tế, nhất là khi dữ liệu đến từ JSON, tệp hoặc dịch vụ bên ngoài. Đây là nơi một khai báo kiểu đơn thuần chưa thể bảo đảm dữ liệu hợp lệ.

Bạn có thể chọn từng mẫu theo công việc đang làm, thay mô hình dữ liệu bằng kiểu của dự án và chạy lại các ca thử trước khi dùng chung.
