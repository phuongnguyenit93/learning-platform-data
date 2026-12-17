# Xây dựng và vận hành hệ thống tác vụ nền với Celery

Một worker đã tạo chứng từ cho đơn hàng nhưng dừng trước khi xác nhận hoàn tất. Nếu hệ thống giao lại việc đó, làm sao để biết có cần tạo chứng từ lần nữa? Bạn sẽ theo dõi thông điệp từ ứng dụng gửi việc qua RabbitMQ hoặc Redis đến worker, rồi đối chiếu trạng thái tác vụ với kết quả nghiệp vụ. Kiến thức đầu vào gồm Python, HTTP và giao dịch cơ sở dữ liệu.

Bạn sẽ thiết kế tác vụ có thể thử lại mà vẫn tránh ghi trùng, chọn thời điểm đưa việc vào hàng đợi sau khi giao dịch thành công và dùng transactional outbox khi cần theo dõi cả bước gửi. Các bài thực hành dùng Canvas để phối hợp nhiều bước, Beat để lập lịch và Flower để quan sát hàng đợi. Bạn có thể bắt đầu từ dòng lệnh rồi chọn cách tích hợp với Django, Flask hoặc FastAPI.

Trong dự án xử lý đơn hàng, bạn sẽ thử ngắt kết nối broker và dừng worker ở các thời điểm khác nhau. Dựa trên nhật ký và dữ liệu đơn hàng, bạn cần phân biệt việc đã hoàn tất, việc có thể chạy lại và việc cần đối soát thủ công. Bộ kiểm thử với worker thật giúp xác nhận quy trình phục hồi trước khi triển khai.
