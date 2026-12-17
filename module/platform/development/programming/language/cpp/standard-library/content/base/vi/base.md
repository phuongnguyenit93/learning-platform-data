# Thư viện chuẩn C++ (C++ Standard Library)

Thư viện chuẩn C++ cung cấp nền tảng cấu trúc dữ liệu, thuật toán và tiện ích hệ thống đã được chuẩn hóa để xây dựng phần mềm hiệu năng cao và di động giữa các trình biên dịch. Trọng tâm tư duy của thư viện là tách biệt dữ liệu (container) khỏi logic xử lý (thuật toán) thông qua lớp trừu tượng bộ lặp (iterator) và mở rộng thành mô hình kết hợp khai báo với `std::ranges`.

Phạm vi module bao gồm cách lựa chọn và kết hợp container tuần tự, container liên kết và bảng băm; phân tích chi phí thao tác theo bố cục bộ nhớ cùng các quy tắc làm mất hiệu lực bộ lặp; sử dụng thuật toán chuẩn và pipeline `std::views` để thay thế vòng lặp thủ công dễ lỗi. Bên cạnh phần lõi STL, module còn trang bị kỹ năng xử lý chuỗi an toàn với `std::string` và `std::string_view`, đo lường thời gian chuẩn xác qua `std::chrono`, cũng như thao tác tệp và luồng vào ra qua `std::filesystem` và `<iostream>`.

Module phù hợp với lập trình viên đã nắm cú pháp C++ cơ bản (hàm, lớp, template, tham chiếu và quản lý vòng đời đối tượng) muốn viết mã C++ hiện đại, rõ nghĩa và an toàn bộ nhớ. Sau khi hoàn thành, người học có thể chọn đúng cấu trúc dữ liệu cho từng bài toán hiệu năng, phối hợp thuật toán và ranges mạch lạc, tránh các lỗi treo con trỏ hay vô hiệu hóa iterator, và xử lý tự tin các tác vụ chuỗi, thời gian, tệp và I/O trong dự án thực tế.
