# Kiểm thử phần mềm với Python

Một ca kiểm thử chạy riêng thì đạt nhưng lại thất bại khi cả bộ kiểm thử chạy cùng nhau. Để tìm nguyên nhân, bạn sẽ theo dõi cách mỗi ca tạo, sử dụng và dọn dẹp dữ liệu. Lộ trình bắt đầu từ các hàm và lớp Python, sau đó mở rộng sang ứng dụng dòng lệnh, cơ sở dữ liệu, dịch vụ và trình duyệt.

Bạn sẽ viết kiểm thử với pytest và unittest, tổ chức fixture, tham số hóa các trường hợp biên và dùng Hypothesis để tìm ví dụ nhỏ nhất làm lộ lỗi. Khi kiểm thử tích hợp, bạn sẽ chọn giữa mô phỏng dịch vụ và chạy phụ thuộc thật bằng Testcontainers, kiểm soát vòng đời tác vụ bất đồng bộ và cô lập phiên trình duyệt với Playwright hoặc Selenium.

Dự án cuối kết hợp các ca kiểm thử vào quy trình CI. Bạn sẽ thử đổi thứ tự và chạy song song, điều tra những lần thất bại khó tái hiện, đọc báo cáo độ bao phủ và kiểm tra xem các hành vi quan trọng đã có phép xác nhận phù hợp hay chưa. Nhật ký và ảnh chụp phải đủ để tái hiện lỗi sau khi đã loại thông tin nhạy cảm.
