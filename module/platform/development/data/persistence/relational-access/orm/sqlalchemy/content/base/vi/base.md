# Thiết kế tầng dữ liệu Python với SQLAlchemy và Alembic

Một lệnh CLI và một dịch vụ web có thể dùng chung phần truy cập dữ liệu nếu mỗi thao tác nghiệp vụ có ranh giới giao dịch rõ ràng. Bạn sẽ xây tầng lưu trữ này với SQLAlchemy 2.x, từ biểu thức SQL trong Core đến ánh xạ đối tượng bằng ORM. Kiến thức đầu vào gồm Python, SQL, khóa, quan hệ và giao dịch cơ bản.

Bạn sẽ theo dõi vòng đời của Connection và Session để biết lúc nào dữ liệu được gửi đến cơ sở dữ liệu, khi nào thay đổi được xác nhận và cách xử lý khi một bước thất bại. Các bài thực hành yêu cầu so sánh Session với AsyncSession, phát hiện truy vấn N+1, đo thời gian chờ kết nối và chọn chiến lược tải quan hệ theo kết quả đo.

Với Alembic, bạn sẽ xem xét từng thay đổi do autogenerate đề xuất, hợp nhất các nhánh migration và cập nhật dữ liệu cũ theo lô. Trước khi tích hợp vào CLI hoặc dịch vụ web, bạn cần chứng minh tầng lưu trữ hoạt động đúng trên cơ sở dữ liệu thật, kể cả khi giao dịch thất bại hoặc hai phiên bản ứng dụng cùng chạy.
