# Thiết kế và phát hành thư viện Python

Một thư viện có thể chạy tốt trong thư mục mã nguồn nhưng thiếu tệp dữ liệu khi được cài vào dự án khác. Bạn sẽ học cách phát hiện những khác biệt đó bằng cách xây dựng, cài đặt và kiểm thử chính gói mà người dùng nhận được. Lộ trình dành cho người đã biết Python và muốn phát triển thư viện dùng chung.

Bạn sẽ phân biệt gói được import với bản phân phối, khai báo phụ thuộc trong pyproject.toml và chọn công cụ tạo wheel và sdist. Khi thiết kế API công khai, bạn sẽ cân nhắc việc đổi chữ ký hàm, kiểu dữ liệu và ngoại lệ ảnh hưởng ra sao đến người dùng. Phần mở rộng đi vào plugin, tệp stub, py.typed và cách thông báo trước khi ngừng hỗ trợ một API.

Dự án cuối là một thư viện có thông tin kiểu và tài liệu sử dụng. Bạn sẽ cài gói vào môi trường sạch, thử nâng cấp từ phiên bản trước, kiểm tra ứng dụng sử dụng thư viện trên nhiều phiên bản Python và diễn tập phát hành qua TestPyPI. Kết quả kiểm thử và nguồn gốc của bản build là căn cứ để quyết định khi nào có thể phát hành lên PyPI hoặc kho nội bộ.
