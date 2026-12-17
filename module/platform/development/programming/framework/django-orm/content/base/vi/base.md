# Django ORM và migration

Hai khách cùng đặt món hàng cuối cùng trong kho. Để biết hệ thống có bán vượt tồn kho hay không, bạn cần hiểu câu SQL mà Django thực thi và thời điểm mỗi giao dịch có thể quan sát thay đổi của giao dịch kia. Các bài học giả định bạn đã biết Python, SQL cơ bản và cách tạo một ứng dụng Django. Các ví dụ ORM dùng tài liệu Django 5.2 làm mốc. Nếu tích hợp thêm Django Tasks từ module Django, hãy dùng Django 6.0 trở lên và chạy lại bộ kiểm thử trên phiên bản đã chọn.

Bạn sẽ đi từ model, quan hệ và QuerySet đến biểu thức, truy vấn con, hàm cửa sổ và cập nhật theo lô. Với từng cách truy vấn, bạn sẽ đọc SQL, đo số lượt truy cập cơ sở dữ liệu và dùng EXPLAIN để kiểm tra lựa chọn chỉ mục. Phần giao dịch giúp bạn kết hợp ràng buộc, khóa hàng và thao tác sau commit khi nhiều yêu cầu cùng cập nhật dữ liệu.

Dự án kho đơn hàng yêu cầu kiểm thử luồng giữ hàng khi có tranh chấp. Bạn sẽ chọn giữa TestCase và TransactionTestCase, phát hiện truy vấn N+1 và kiểm tra thay đổi lược đồ trên dữ liệu cũ. Cuối cùng, bạn sẽ chia một migration lớn thành các bước có thể triển khai, kiểm chứng và phục hồi.
