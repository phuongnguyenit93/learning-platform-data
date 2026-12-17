# Xây dựng ứng dụng web với Flask

Flask là framework web của Python cung cấp các thành phần để định tuyến yêu cầu HTTP, xử lý dữ liệu và tạo phản hồi. Từ nền tảng đó, bạn có thể xây dựng trang HTML bằng Jinja và bổ sung chức năng qua các extension phù hợp. Module này giúp bạn tổ chức ứng dụng từ những tuyến ban đầu thành cấu trúc có thể cấu hình, kiểm thử và triển khai qua máy chủ WSGI.

Bạn sẽ dùng application factory để tạo ứng dụng, blueprint để nhóm chức năng và template để kết xuất giao diện. Một phần trọng tâm là phân biệt ngữ cảnh ứng dụng với ngữ cảnh yêu cầu: các đối tượng như current_app, g và request gắn với phạm vi thực thi cụ thể, nên việc khởi tạo, truy cập dữ liệu và dọn dẹp tài nguyên cần đặt đúng thời điểm. Cách tổ chức này cũng giúp tích hợp extension và tạo nhiều phiên bản ứng dụng với cấu hình khác nhau cho thực hành hoặc kiểm thử.

Nội dung phù hợp với người đã biết Python, HTML và HTTP cơ bản. Sau khi học, bạn có thể xây dựng một luồng web hoàn chỉnh, dùng test client để xác minh hành vi, điều tra lỗi context và chuẩn bị cấu hình chạy qua máy chủ WSGI. Kết quả hướng đến ứng dụng có ranh giới chức năng rõ ràng, tài nguyên được quản lý theo vòng đời và hành vi được kiểm chứng từ góc nhìn yêu cầu, phản hồi thực tế.
