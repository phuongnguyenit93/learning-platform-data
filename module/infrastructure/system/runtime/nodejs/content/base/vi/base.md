# Node.js: công cụ, thư viện và dịch vụ

Node.js là môi trường thực thi JavaScript bên ngoài trình duyệt, cung cấp khả năng làm việc với tệp, mạng và tiến trình. Module này dành cho người đã có kiến thức JavaScript cơ bản và muốn xây dựng công cụ dòng lệnh, thư viện dùng lại hoặc dịch vụ HTTP. Mục tiêu là hiểu cách ứng dụng hoạt động từ lúc nạp mô đun đến khi xử lý dữ liệu và kết thúc tiến trình.

Tư duy nền tảng là phân biệt thời gian chờ thao tác vào ra với công việc tính toán tiêu tốn CPU. Vòng lặp sự kiện giúp phối hợp nhiều tác vụ vào ra, nhưng một phép tính kéo dài trên luồng chính vẫn có thể làm ứng dụng chậm phản hồi dù nằm trong hàm async. Bạn sẽ học cách quản lý lỗi bất đồng bộ, xử lý dữ liệu bằng stream với backpressure và lựa chọn tiến trình con hoặc worker thread khi cần thực thi công việc riêng.

Qua thực hành, bạn sẽ tổ chức gói bằng npm, quản lý lockfile, sử dụng ES modules và CommonJS, rồi xây dựng CLI, thư viện và máy chủ HTTP có kiểm thử. Phần vận hành tập trung vào cấu hình môi trường, thời gian chờ, dừng dịch vụ có kiểm soát và chẩn đoán hiệu năng bằng số liệu về CPU, bộ nhớ và vòng lặp sự kiện. Kết quả hướng tới là khả năng tạo ứng dụng Node.js có hành vi rõ ràng, tái hiện được lỗi và kiểm chứng được tác động của mỗi thay đổi khi triển khai.
