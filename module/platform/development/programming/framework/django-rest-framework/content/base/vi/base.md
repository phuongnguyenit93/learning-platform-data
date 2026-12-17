# Xây dựng API bằng Django REST Framework

Một người dùng chỉ được xem đơn hàng của mình. Quy tắc này phải đúng khi họ xem danh sách, mở một đơn theo mã hoặc gửi yêu cầu sửa dữ liệu. Bạn sẽ dùng Django REST Framework (DRF) để thiết kế và kiểm chứng cả ba luồng. Bạn cần biết Python, định tuyến Django và truy vấn ORM cơ bản.

Bạn sẽ dùng serializer để kiểm tra dữ liệu, giới hạn QuerySet theo người dùng và kiểm tra quyền trên từng đối tượng. Khi thêm chức năng tạo đơn có nhiều mặt hàng, bạn sẽ chọn giữa APIView, generic view và ViewSet, xử lý lỗi và bảo đảm các thay đổi liên quan được lưu nhất quán. Các bài tiếp theo mở rộng API với bộ lọc, phân trang, tải tệp và quản lý phiên bản.

Dự án cuối là API đơn hàng kèm tài liệu OpenAPI và bộ kiểm thử dùng APIRequestFactory, APIClient. Bạn sẽ thử các yêu cầu bị từ chối, đo số truy vấn, kiểm tra hợp đồng với ứng dụng khách và theo dõi tác động của giới hạn tần suất khi triển khai.
