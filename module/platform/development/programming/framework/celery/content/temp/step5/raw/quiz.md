Một package Django muốn khai báo task dùng chung mà không gắn trực tiếp với một Celery app cụ thể; decorator nào phù hợp?
A. Dùng @app.task với app tạo riêng trong từng module
B. Dùng @periodic_task để tạo task chạy theo yêu cầu
C. Dùng @shared_task theo Celery app đang hoạt động
D. Dùng @staticmethod để worker tự nhận diện task
Đáp án đúng: C

Trong API Python, cần đưa tác vụ send_email vào hàng đợi thay vì thực thi ngay trên tiến trình gọi; cách nào phù hợp?
A. Gọi send_email.apply(args=(user_id,)) để chạy cục bộ
B. Gọi send_email.run(user_id) để chạy trực tiếp
C. Gọi send_email(user_id) như hàm Python thường
D. Gọi send_email.delay(user_id) để gửi vào broker
Đáp án đúng: D

Một tác vụ dọn dữ liệu chỉ cần chạy một lần sau 60 giây, không phải chạy định kỳ mỗi phút; cách gọi nào phù hợp?
A. Dùng Beat crontab mỗi phút cho mọi lần chạy
B. Dùng delay rồi sleep 60 giây trong API
C. Dùng apply để trì hoãn xử lý ở tiến trình gọi
D. Gửi task qua apply_async với countdown=60
Đáp án đúng: D

Một hệ thống dùng RabbitMQ và Redis khi gửi task Celery; vai trò broker và result backend được phân biệt thế nào?
A. Broker phát task; result backend giữ kết quả
B. Broker lưu kết quả, backend điều phối tác vụ chờ
C. Broker chỉ lưu log, backend trực tiếp chạy task
D. Broker và backend đều chỉ quản lý lịch của Beat
Đáp án đúng: A

Trong RabbitMQ, hàng đợi tác vụ phải giảm nguy cơ mất thông điệp khi broker khởi động lại; cấu hình nào cần kết hợp?
A. Queue durable nhưng message delivery transient
B. Queue không durable nhưng message persistent
C. Queue durable cùng message delivery persistent
D. Result backend durable thay cho queue persistent
Đáp án đúng: C

Với Redis làm broker, một task chưa được ACK chạy lâu hơn visibility_timeout; hiện tượng nào cần lường trước?
A. Thông điệp sẽ tự động bị xóa sau timeout
B. Task chưa ACK có thể được broker giao lại
C. Kết quả backend sẽ thay thế ACK của broker
D. Worker tự tăng visibility_timeout khi task còn chạy
Đáp án đúng: B

Một dịch vụ nhận payload từ nhiều nguồn không tin cậy và cần tránh thực thi mã do giải mã task; hướng cấu hình nào phù hợp?
A. Cho phép pickle để chứa mọi đối tượng Python
B. Bỏ kiểm tra content type vì broker đã xác thực
C. Giới hạn serializer an toàn như JSON cho task
D. Dùng result backend để bỏ qua khâu giải mã
Đáp án đúng: C

Một nhóm tác vụ xử lý video cần được chạy trên worker riêng với tác vụ gửi email; thiết kế routing nào phù hợp?
A. Dùng task_routes kết hợp worker -Q cho video
B. Chỉ đổi result_backend cho nhóm xử lý video
C. Chỉ tăng task_time_limit cho các tác vụ video
D. Chỉ tăng broker_connection_retry cho nhóm video
Đáp án đúng: A

Khi dùng RabbitMQ ưu tiên task theo số priority, cần chuẩn bị hàng đợi như thế nào để broker xét ưu tiên?
A. Chỉ gán priority trong chữ ký task lúc gửi
B. Chỉ tăng mức nice của tiến trình worker
C. Chỉ bật task_track_started ở result backend
D. Khai báo x-max-priority và gán mức priority
Đáp án đúng: D

Với Celery mặc định ACK sớm, worker nhận một task rồi hỏng sau khi ACK nhưng trước khi xử lý xong; điều gì có thể xảy ra?
A. Broker luôn giao lại task vì chưa có kết quả
B. Worker tự chạy bù task sau khi khởi động lại
C. Task có thể mất mà không được broker giao lại
D. Beat sẽ gửi lại task vì chưa có trạng thái SUCCESS
Đáp án đúng: C

Khi bật acks_late cho task có tác dụng phụ, nhóm nên giả định khả năng nào nếu worker mất trước lúc ACK?
A. Task có thể được giao lại nên cần xử lý idempotent
B. Task chắc chắn chỉ chạy một lần trong toàn mạng
C. Task bị hủy ngay khi worker chết trước ACK
D. Task tự khôi phục trạng thái Python giữa hai lần chạy
Đáp án đúng: A

Worker prefork chết ở tiến trình con trong khi đang chạy task acks_late, nhưng Celery vẫn có thể ACK; cấu hình nào hỗ trợ yêu cầu giao lại?
A. Chỉ bật task_track_started để broker tự gửi lại
B. Dùng task_reject_on_worker_lost và chống trùng
C. Chỉ bật worker_send_task_events để giữ task
D. Chỉ bật result_expires để task xuất hiện trở lại
Đáp án đúng: B

Một task tích hợp API ngoài gặp lỗi mạng tạm thời và dùng bind=True; cách nào thể hiện retry do Celery quản lý?
A. Gọi self.delay trong task rồi trả SUCCESS ngay
B. Ghi trạng thái RETRY vào log rồi tiếp tục xử lý
C. Gọi self.retry với exc và countdown thích hợp
D. Gọi result.get để chạy lại tác vụ vừa lỗi
Đáp án đúng: C

Task gọi API thường lỗi tạm thời khi cao điểm và đội muốn thử lại với thời gian chờ tăng, có độ lệch ngẫu nhiên; nên cấu hình gì?
A. Dùng max_retries=0 và giữ nguyên task_acks_late
B. Cấu hình autoretry_for kèm backoff và jitter
C. Dùng task_rate_limit cao hơn mỗi khi gặp lỗi
D. Dùng worker_concurrency lớn để bỏ qua retry
Đáp án đúng: B

Dịch vụ ngoài trả lỗi 503 tạm thời và lỗi 400 do dữ liệu đầu vào không hợp lệ; chính sách retry nào hợp lý?
A. Retry mọi lỗi 400, dừng khi trả lỗi 503
B. Retry cả hai loại vô hạn theo cùng chu kỳ
C. Không retry cả hai loại để tránh tăng tải worker
D. Retry lỗi 503 có giới hạn, dừng khi lỗi 400
Đáp án đúng: D

Một tác vụ được broker giao lại sau khi worker mất, nhưng tác dụng tạo đơn hàng có thể đã được ghi; thiết kế nào tránh tạo đơn trùng?
A. Dùng unique key nghiệp vụ để ngăn ghi trùng
B. Tạo một UUID mới cho đơn hàng mỗi lần task chạy
C. Chỉ xem task_id mới để coi là đơn hàng mới
D. Tăng prefetch_count để tránh thực thi trùng
Đáp án đúng: A

Task gọi API thanh toán ngoài và timeout sau khi API có thể đã xử lý yêu cầu; điều gì làm việc thử lại an toàn hơn?
A. Dùng cùng idempotency key khi gọi lại API ngoài
B. Sinh idempotency key khác nhau cho mỗi retry
C. Chỉ dựa vào timeout để khẳng định API chưa xử lý
D. Gọi retry trước khi lưu mã giao dịch phía client
Đáp án đúng: A

Một task xử lý ảnh đôi khi bị treo trong worker prefork Linux; cách phân biệt giới hạn mềm và cứng nào đúng?
A. Soft limit luôn chấm dứt process, hard chỉ phát cảnh báo
B. Soft limit chỉ dùng với Beat, hard chỉ dùng cho broker
C. Cả hai limit chỉ giới hạn lúc task chờ trong queue
D. Soft cho phép xử lý lỗi, hard có thể dừng process
Đáp án đúng: D

Một worker prefork rò bộ nhớ dần theo số lượng ảnh xử lý; cấu hình nào giúp tái tạo tiến trình con sau nhiều task?
A. Dùng result_expires để thay tiến trình sau mỗi kết quả
B. Dùng task_default_queue để thay tiến trình sau mỗi task
C. Dùng broker_pool_limit để dọn bộ nhớ tiến trình con
D. Dùng worker_max_tasks_per_child để tái tạo child
Đáp án đúng: D

Worker có nhiều task chạy lâu và prefetch lớn khiến task bị giữ ở worker bận, trong khi worker khác rảnh; thay đổi nào đáng thử?
A. Tăng worker_prefetch_multiplier để giữ thêm task
B. Tăng result_expires để các worker rảnh nhận task
C. Giảm worker_prefetch_multiplier để hạn chế đặt trước
D. Giảm task_time_limit để broker phân phối theo ưu tiên
Đáp án đúng: C

Một nhóm task tính toán nặng thuần CPU cần chạy song song trên máy nhiều lõi với Celery; pool nào thường phù hợp?
A. Dùng pool prefork theo số lõi CPU phù hợp
B. Dùng solo để phân chia CPU cho nhiều tiến trình
C. Dùng gevent để chạy bytecode CPU song song thật
D. Dùng eventlet để bỏ giới hạn CPU của Python
Đáp án đúng: A

Hai task tạo báo cáo và gửi thư cần chạy tuần tự, task gửi thư dùng kết quả trả về của task tạo báo cáo; Canvas nào phù hợp?
A. Dùng group để hai task chạy độc lập cùng lúc
B. Dùng chord để gửi kết quả sau một nhóm task
C. Dùng chain để kết nối hai bước phụ thuộc
D. Dùng chunks để chia danh sách đối số theo lô
Đáp án đúng: C

Một chain truyền kết quả của task trước vào task gửi thông báo, nhưng task thông báo chỉ nhận mã khách đã cố định; chữ ký nào tránh chèn thêm?
A. Dùng immutable signature qua .si cho task sau
B. Dùng signature qua .s để nhận thêm kết quả trước
C. Dùng group để thay thế mọi chữ ký task
D. Dùng map để bỏ qua mọi kết quả task trước
Đáp án đúng: A

Một đợt xử lý 200 ảnh độc lập và có đủ worker để chia tải; Canvas nào biểu diễn tập task có thể chạy đồng thời?
A. Dùng chain nối lần lượt toàn bộ ảnh cần xử lý
B. Dùng link_error để thay việc gửi từng ảnh
C. Dùng group chứa các chữ ký tác vụ xử lý ảnh
D. Dùng một chord callback mà không có header
Đáp án đúng: C

Một báo cáo cần tổng hợp sau khi mọi task tính doanh thu theo vùng hoàn tất; Canvas nào ghép nhóm xử lý và callback?
A. Dùng group nhưng chạy callback ngay khi gửi task
B. Dùng chain để chạy từng vùng theo thứ tự cố định
C. Dùng Beat để gọi callback theo chu kỳ giả định
D. Dùng chord gồm header và callback tổng hợp
Đáp án đúng: D

Một chord có header hoàn tất nhưng callback không chạy do hệ thống không lưu trạng thái kết quả; cần kiểm tra điều kiện nào?
A. Task serializer có thể chứa callback dưới dạng pickle
B. Queue nhận callback phải dùng cùng tên với Beat
C. Mọi task header đều chạy trên cùng một worker
D. Kiểm tra result backend có hỗ trợ chord
Đáp án đúng: D

Hai bản Celery Beat cùng sử dụng một lịch định kỳ và cùng phát task mỗi phút; vấn đề nào dễ xảy ra?
A. Một lượt lịch có thể phát hai task giống nhau
B. Hai Beat sẽ tự chia sẻ khóa lịch và chỉ phát một
C. Worker sẽ tự gộp hai message dựa vào tên task
D. Result backend tự xóa lịch trùng trước khi chạy
Đáp án đúng: A

Một job chạy lúc 08:00 mỗi ngày được gửi từ Beat tới nhiều vùng múi giờ khác nhau; kiểm tra nào cần có khi chuẩn hóa lịch?
A. Chỉ kiểm tra timezone của process chạy Flower
B. Kiểm tra timezone của Beat và lịch mỗi vùng
C. Chỉ kiểm tra timezone của result backend lưu task
D. Chỉ kiểm tra timezone của worker đang rảnh
Đáp án đúng: B

Trong Django, request vừa tạo đơn trong transaction rồi gửi task đọc đơn, nhưng worker đôi lúc không thấy bản ghi; cách tích hợp nào phù hợp?
A. Gửi task trước save để worker chờ đúng thời điểm
B. Dùng transaction.on_commit để gửi sau commit
C. Gửi task rồi tăng countdown cố định thay commit
D. Gửi task từ signal pre_save để chạy sớm hơn
Đáp án đúng: B

Một Django project muốn Celery tự phát hiện file tasks.py trong các installed apps; cơ chế nào đúng mục đích?
A. Dùng app.autodiscover_tasks để đăng ký các module
B. Dùng app.conf.beat_schedule để dò tasks.py tự động
C. Dùng app.control.inspect để quét source lúc build
D. Dùng app.amqp.queues để import mọi tasks.py
Đáp án đúng: A

Một Flask app dùng extension gắn với application context, task Celery chạy ngoài request và không truy cập được current_app; giải pháp nào phù hợp?
A. Dùng request_context trực tiếp từ web request cũ
B. Lấy current_app bằng biến toàn cục từ request đầu
C. Chạy task bên trong Flask app.app_context()
D. Chỉ thay broker_url để tạo Flask context tự động
Đáp án đúng: C

Một endpoint FastAPI cần khởi chạy job mất 20 phút trên worker riêng và trả HTTP sớm; thiết kế nào phù hợp hơn BackgroundTasks cục bộ?
A. Dùng FastAPI BackgroundTasks trên tiến trình web hiện tại
B. Gửi Celery task và trả task ID cho client tra cứu
C. Chạy hàm xử lý trực tiếp trong endpoint async
D. Dùng startup event để giữ mọi job trong RAM
Đáp án đúng: B

Client đã nhận task ID và đã bật task_track_started, cần biết PENDING, STARTED hay SUCCESS; nên tra cứu bằng cơ chế nào?
A. Dùng broker queue depth để tra trạng thái từng task
B. Tra AsyncResult qua backend lưu trạng thái
C. Dùng Beat schedule để tra trạng thái từng task
D. Dùng Flower screenshot để trả trạng thái chính thức
Đáp án đúng: B

Các unit test đặt task_always_eager=True đều xanh, nhưng production đôi lúc mất kết nối broker; giới hạn kiểm thử nào cần nhận ra?
A. Eager test không kiểm tra trao đổi broker/worker
B. Eager test tự mô phỏng mọi lỗi giao nhận broker
C. Eager test luôn áp dụng ACK và prefetch như thật
D. Eager test luôn kiểm tra retry khi process bị kill
Đáp án đúng: A

Một bản phát hành thay đổi cấu hình ACK và retry; nhóm muốn kiểm chứng khả năng giao lại sau khi worker chết; dạng test nào phù hợp?
A. Chỉ gọi task.run trong unit test không cần broker
B. Kiểm thử với broker và worker thật khi worker lỗi
C. Chỉ bật task_always_eager rồi assert giá trị trả về
D. Chỉ mock hàm delay và kiểm tra task ID trả về
Đáp án đúng: B

Đội vận hành muốn xem worker đang online, task active, task failed và độ dài xử lý theo thời gian; Flower phù hợp với vai trò nào?
A. Kho dữ liệu kiểm toán bất biến thay cho mọi task log
B. Result backend đảm bảo exactly-once cho mọi worker
C. Dùng Flower quan sát task, thêm log và metrics
D. Broker tự động lập lịch và sửa retry khi Flower chạy
Đáp án đúng: C

Hệ thống có task bắt đầu chậm do queue dài nhưng thời gian xử lý sau khi bắt đầu vẫn ổn; cần đo cặp chỉ số nào?
A. Thời gian chạy và kích thước result backend gộp lại
B. Thời gian chờ queue và thời gian chạy tách biệt
C. Thời gian Beat khởi động và thời gian worker idle
D. Thời gian API render trang và thời gian tải CSS
Đáp án đúng: B

Một admin gửi lệnh revoke cho task đang chạy trên worker nhưng không dùng terminate; điều gì cần lưu ý?
A. Revoke luôn kill ngay process đang xử lý task đó
B. Revoke hoàn tác mọi side effect đã ghi vào database
C. Revoke bảo đảm task không thể xuất hiện lại qua retry
D. Revoke ngăn task chờ, không tự kill task chạy
Đáp án đúng: D

Ứng dụng đã commit DB rồi broker sập đúng lúc publish task; giải pháp nào bền hơn chỉ gọi delay sau commit?
A. Dùng transaction.on_commit nhưng bỏ xử lý lỗi publish
B. Dùng transactional outbox để phát task sau sự cố
C. Dùng countdown dài để tránh mọi lần broker bị sập
D. Dùng task_always_eager trên web app để thay broker
Đáp án đúng: B

Một đợt rolling deploy đổi tên task và cấu trúc đối số trong lúc broker còn chứa job phiên bản cũ; biện pháp nào phù hợp?
A. Đổi mọi task name ngay và bỏ qua message còn trong queue
B. Tăng concurrency mới để tự dịch payload cũ không tương thích
C. Xóa result backend để thay đổi API task không ảnh hưởng
D. Giữ tương thích task API, drain worker cũ an toàn
Đáp án đúng: D
