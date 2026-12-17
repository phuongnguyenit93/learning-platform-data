Một dịch vụ Rust cần giữ nhiều kết nối HTTP đang chờ I/O mà không tạo một OS thread cho mỗi request; vai trò chính của async runtime như Tokio là gì?
A. Cho phép task nhường lúc chờ I/O và được poll lại
B. Tạo tiến trình riêng cho mỗi request để chạy mạng
C. Biến mọi hàm CPU-bound thành tác vụ chạy song song
D. Buộc mọi socket dùng một thread riêng suốt vòng đời
Đáp án đúng: A

Một handler async đang gọi thư viện nén dữ liệu đồng bộ mất vài giây, làm các request khác bị trễ; nên xử lý phần chặn thế nào?
A. Bọc lời gọi chặn bằng join! mà không đổi lịch chạy
B. Thêm await trước lời gọi đồng bộ để tự nhường CPU
C. Dùng spawn_blocking với giới hạn công việc phù hợp
D. Giữ mutex qua lời gọi để tránh chặn các request khác
Đáp án đúng: C

Một lập trình viên tạo future gửi truy vấn trong async fn nhưng không await hoặc spawn, rồi không thấy truy vấn chạy; cách giải thích nào đúng?
A. Future sẽ tự chạy tức thì khi biểu thức được tạo ra
B. Future tự mở OS thread ngay cả khi không được await
C. Tokio chỉ chạy future sau khi ứng dụng thoát main
D. Future chưa được poll nên phần việc chưa tiến hành
Đáp án đúng: D

Hai thao tác I/O được đưa vào tokio::join! bên trong một handler, nhưng nhóm cho rằng nó tạo hai OS thread; diễn giải nào đúng?
A. join! luôn chuyển hai future sang blocking thread pool
B. join! bắt buộc chạy thao tác thứ nhất xong mới tới hai
C. Các future cùng được poll trong một task hiện tại
D. Mỗi future được gắn cố định lên OS thread độc lập
Đáp án đúng: C

Một request được bọc trong tokio::time::timeout và timeout xảy ra khi backend còn đang xử lý; cần hiểu hiệu ứng nào?
A. Future bị hủy ở phía gọi, side effect ngoài cần xem xét
B. Mọi giao dịch ở hệ thống khác đều được tự động rollback
C. Timeout sẽ chờ backend xác nhận đã dừng hoàn toàn
D. Tokio luôn gửi tín hiệu HTTP hủy tới máy chủ bên ngoài
Đáp án đúng: A

Một handler tạo task bằng tokio::spawn rồi bỏ JoinHandle, nhưng developer tin task sẽ tự bị hủy; nhận định đúng là gì?
A. Bỏ handle biến task thành một future chưa được poll
B. Bỏ handle sẽ lập tức gọi abort trên task đang chạy
C. Bỏ handle không tự hủy task; cần cơ chế quản lý riêng
D. Task chỉ bắt đầu chạy sau khi handle được await
Đáp án đúng: C

Một worker dùng tokio::select! để đợi dữ liệu hoặc tín hiệu shutdown, nhưng một nhánh đang đọc stream từng phần; cần lưu ý điều gì?
A. Cả hai nhánh luôn chạy đến hết sau khi chọn được một
B. Nhánh thua sẽ tự lưu checkpoint ở mọi nguồn dữ liệu
C. select! buộc mỗi nhánh chạy trong một OS thread riêng
D. Nhánh thua bị drop nên cần xét việc hủy an toàn
Đáp án đúng: D

Một dịch vụ API phải dừng theo SIGTERM nhưng còn nhiều request đang xử lý; quy trình nào phù hợp với graceful shutdown?
A. Ngừng nhận yêu cầu mới và chờ phần đang chạy có hạn
B. Đóng toàn bộ socket ngay mà không ghi trạng thái trả về
C. Khởi động lại runtime trước khi gửi phản hồi đang chờ
D. Tạm dừng vô hạn mọi request để tránh mất dữ liệu
Đáp án đúng: A

Một client dùng reqwest để gọi cùng một upstream hàng nghìn lần, hiện mỗi request lại tạo Client mới; cách tối ưu nào phù hợp?
A. Chỉ dùng request đồng bộ trong từng task bất đồng bộ
B. Tái sử dụng reqwest::Client để dùng pool kết nối
C. Tắt pool kết nối để giảm chi phí bắt tay TLS xuống
D. Tạo Client mới để buộc HTTP keep-alive hoạt động tốt
Đáp án đúng: B

Một phản hồi HTTP 404 từ upstream được reqwest gửi về qua Ok(Response), trong khi code chỉ kiểm tra lỗi của send(); nên làm gì?
A. Gọi error_for_status để phân loại HTTP status lỗi
B. Bật redirect để mọi phản hồi 404 thành status 200
C. Lặp lại send vô hạn vì 404 nghĩa là lỗi kết nối
D. Gọi bytes() vì đọc body sẽ tự đổi 404 thành Err
Đáp án đúng: A

Một upstream gửi response body rất lớn, còn handler đang gọi response.text().await rồi mới xử lý; thiết kế nào hạn chế bộ nhớ?
A. Tải toàn bộ body trước rồi mới kiểm tra kích thước
B. Chuyển body sang String nhiều lần để tránh cấp phát
C. Đặt timeout cao hơn để body tự chia nhỏ trong RAM
D. Tiêu thụ body dạng stream và đặt trần dữ liệu nhận
Đáp án đúng: D

Một request được redirect từ nguồn cho phép sang địa chỉ nội bộ nhạy cảm; cách giảm nguy cơ SSRF nào phù hợp?
A. Chấp nhận mọi redirect vì server nguồn đáng tin cậy
B. Dựa vào chứng chỉ TLS để bỏ qua kiểm tra mạng nội bộ
C. Giới hạn redirect, kiểm tra host/IP trước kết nối
D. Chỉ thay User-Agent để redirect giữ nguyên quyền
Đáp án đúng: C

Một route Axum định nghĩa tham số Path<u64>, nhưng client gửi chuỗi không đổi được sang số; xử lý nào đúng?
A. Handler luôn nhận giá trị 0 và không bao giờ báo lỗi
B. Router phải tự đổi tham số sai kiểu sang HTTP redirect
C. Extractor từ chối input lỗi trước khi handler chạy
D. Path<u64> sẽ tự truy vấn database để tìm định danh
Đáp án đúng: C

Nhiều handler Axum cần dùng chung connection pool nhưng code hiện mở pool mới mỗi request; cách thiết kế state nào phù hợp?
A. Lưu pool vào static mut rồi bỏ hết cơ chế đồng bộ
B. Đưa pool vào State ứng dụng và chia sẻ handle an toàn
C. Chuyển toàn bộ pool thành chuỗi kết nối trong JSON
D. Tạo pool riêng trong extractor cho mỗi request đến
Đáp án đúng: B

Một JSON payload gửi tới API có trường thừa, nhưng Serde vẫn parse vào struct bình thường; khi cần từ chối trường lạ nên làm gì?
A. Gắn deny_unknown_fields lên kiểu dữ liệu nhận vào
B. Thêm Clone cho struct rồi thử Deserialize lần nữa
C. Đổi field Rust thành pub để Serde tự chặn trường lạ
D. Tắt strict mode trong HTTP để nhận body nguyên bản
Đáp án đúng: A

API nhận JSON dùng tên trường camelCase còn Rust struct dùng snake_case; cách cấu hình Serde nào hợp lý?
A. Dùng SQL alias AS trên body trước khi deserialize
B. Dùng Debug trait để map field theo dạng snake_case
C. Dùng serde rename hoặc rename_all để ánh xạ field
D. Dùng HTTP Content-Encoding để tự đổi tên các trường
Đáp án đúng: C

Một payload thiếu trường ghi chú kiểu Option<String>, nhưng nhóm tưởng Serde sẽ mặc định từ chối toàn bộ request; hành vi thông thường là gì?
A. Serde sẽ tự thêm chuỗi rỗng bất kể kiểu của field
B. Trường Option bị thiếu thường nhận giá trị None
C. Option sẽ biến thành Some dù input không có thuộc tính
D. Thiếu Option luôn gây HTTP 500 trước khi vào handler
Đáp án đúng: B

API deserialize thành công một đơn hàng có số lượng âm được khai báo kiểu i32; bước nào còn cần thiết trước khi ghi dữ liệu?
A. Chỉ kiểm tra Content-Type mà bỏ qua giá trị trường
B. Chuyển dữ liệu sang JSON lần nữa để xác minh phạm vi
C. Kiểm tra điều kiện nghiệp vụ sau Deserialize
D. Tin vào i32 vì mọi số nguyên của Rust đều hợp lệ
Đáp án đúng: C

Một route GET hiển thị báo cáo nhưng đồng thời tăng số dư tài khoản khi client gọi lại; nguyên tắc HTTP nào bị vi phạm?
A. GET mặc định là lệnh thay đổi mọi resource mà nó đọc
B. GET luôn được cache nên update cũng tự có giao dịch
C. GET phải có ngữ nghĩa an toàn, không dùng để ghi nghiệp vụ
D. GET chỉ được phép trả JSON, không được trả kiểu khác
Đáp án đúng: C

Client retry POST tạo đơn hàng sau mất kết nối và phát sinh hai đơn giống nhau; giải pháp nào giúp retry an toàn?
A. Sinh ID mới cho mọi lượt retry để không bị trùng khóa
B. Đổi POST thành GET và vẫn thực hiện cùng thao tác ghi
C. Bỏ kiểm tra unique ở DB để các retry luôn thành công
D. Lưu idempotency key và kết quả xử lý theo phạm vi hợp lệ
Đáp án đúng: D

Một POST đã tạo resource mới đồng bộ, API muốn thông báo kết quả cùng vị trí resource; response nào thích hợp?
A. Trả 204 No Content và body JSON tạo xong
B. Trả 201 Created và Location trỏ tới resource mới
C. Trả 401 Unauthorized vì chưa có URL trong request
D. Trả 304 Not Modified và body chứa định danh mới
Đáp án đúng: B

Người dùng đã xác thực nhưng không có quyền xem hóa đơn của tổ chức khác; trạng thái phản hồi nào phù hợp khi API công khai việc từ chối?
A. Trả 200 OK với nội dung lỗi như một dữ liệu hợp lệ
B. Trả 404 Not Found dù chính sách buộc công khai tồn tại
C. Trả 401 Unauthorized cho mọi trường hợp thiếu quyền
D. Trả 403 Forbidden cho quyền truy cập bị từ chối
Đáp án đúng: D

Một API bật CORS cho nguồn gốc của ứng dụng web và có người cho rằng như vậy thay thế được xác thực; phản biện nào đúng?
A. CORS tự xác thực mọi request từ ứng dụng không dùng trình duyệt
B. CORS xác minh toàn vẹn nội dung JSON thay cho chữ ký
C. CORS giới hạn truy cập của browser, không thay auth của API
D. CORS buộc mọi HTTP client có token mới gửi được request
Đáp án đúng: C

Một request đi qua nhiều middleware và truy vấn DB, log từ các bước không thể ghép về cùng request; nên bổ sung gì?
A. Gắn request ID xuyên middleware, log và tracing
B. Chỉ log status cuối cùng thay vì ghi từng bước xử lý
C. Dùng cùng ID cố định cho tất cả request trong một ngày
D. Tạo ID ngẫu nhiên mới trong mỗi log để phân biệt event
Đáp án đúng: A

Một lỗi SQL nội bộ được gửi nguyên văn cho client khiến lộ tên bảng, trong khi API cần báo lỗi ổn định; cách xử lý nào đúng?
A. Luôn đổi mọi lỗi thành 200 với body có trường success
B. Ánh xạ lỗi nội bộ sang status và thông báo API an toàn
C. Bỏ log lỗi backend để giảm khả năng rò rỉ qua network
D. Trả toàn bộ SQL error text để client tự phân tích lỗi
Đáp án đúng: B

API muốn thêm trường bắt buộc vào request JSON cũ, nhưng client đã phát hành chưa gửi trường đó; bước nào hạn chế breaking change?
A. Đổi tên field mới để tự làm nó không còn bắt buộc
B. Bắt mọi client cũ nâng ngay khi server deploy thay đổi
C. Chỉ đổi tài liệu OpenAPI rồi giữ behavior tùy ý
D. Giữ input tương thích hoặc version API có lộ trình
Đáp án đúng: D

Một API phân trang bằng OFFSET thường xuất hiện bản ghi trùng khi dữ liệu mới được chèn giữa hai lần gọi; chiến lược nào ổn định hơn?
A. Bỏ ORDER BY để tránh dữ liệu mới làm lệch thứ tự
B. Tăng OFFSET gấp đôi để bỏ các bản ghi mới chèn vào
C. Tạo cursor từ thời gian máy client mà không ràng buộc
D. Dùng cursor với khóa sắp xếp ổn định qua các trang
Đáp án đúng: D

Một endpoint nhận body nhiều gigabyte rồi mới deserialize khiến memory tăng mạnh; nên đặt giới hạn nào trước khi parse?
A. Chỉ đặt SQL LIMIT cho số dòng trả trong response
B. Giới hạn body trước deserialize và dùng streaming
C. Tăng connection pool để mọi payload có thêm bộ nhớ
D. Chỉ tăng timeout của serializer để giảm lượng byte
Đáp án đúng: B

Client gửi Content-Type không được endpoint hỗ trợ, dù JSON body có hình thức gần đúng; mã HTTP nào biểu thị trường hợp này?
A. 422 Unprocessable Content cho mọi kiểu media chưa hỗ trợ
B. 406 Not Acceptable cho mọi lỗi cú pháp JSON nhận vào
C. 415 Unsupported Media Type cho định dạng yêu cầu
D. 304 Not Modified cho response chưa bị thay đổi
Đáp án đúng: C

Một API chạy nhiều replica cần hạn chế request theo tài khoản, nhưng counter trong process làm mỗi replica cho phép vượt ngưỡng; nên làm gì?
A. Dựa vào số request trong log cuối ngày để chặn trực tiếp
B. Chia sẻ trạng thái rate limit giữa các replica
C. Tăng limiter riêng từng replica rồi cộng sau khi xử lý
D. Chỉ bật keep-alive để các replica cùng tính chung quota
Đáp án đúng: B

Một truy vấn SQLx đang nối chuỗi email do người dùng nhập vào SQL, làm tăng nguy cơ injection; thay đổi nào phù hợp?
A. Escape dữ liệu theo HTML trước khi nối vào câu lệnh
B. Thay mọi dấu nháy bằng dấu cách trong chuỗi nhập
C. Mã hóa URL của email rồi ghép nó vào SQL nguyên văn
D. Dùng tham số bind thay vì ghép trực tiếp vào SQL
Đáp án đúng: D

Một đội dùng macro sqlx::query! để bắt lỗi truy vấn lúc build nhưng CI không có cấu hình schema; cần chuẩn bị gì?
A. Gắn #[derive(Clone)] lên model để macro tự suy ra DB
B. Đổi query! thành macro logging để tránh phụ thuộc DB
C. Tắt mọi kiểm tra kiểu của compiler khi build code Rust
D. Cấp metadata schema cho kiểm tra macro lúc compile
Đáp án đúng: D

Một hàm mở SQLx transaction, thực hiện ghi dữ liệu rồi trả lỗi trước commit; hành vi kỳ vọng là gì?
A. Giao dịch chưa commit bị rollback khi transaction bị drop
B. Transaction tự retry các thao tác ghi đã thực hiện
C. Transaction được giữ mở vĩnh viễn đến khi server tắt
D. Mọi câu INSERT sẽ được commit ngay khi execute trả Ok
Đáp án đúng: A

Một đơn hàng cần ghi header và nhiều detail, nhưng ghi detail thứ ba thất bại sau khi header được lưu; chiến lược nào giữ nguyên tử tính?
A. Commit header ngay và rollback từng detail riêng lẻ
B. Thử lại detail vô hạn mà không xét thay đổi đã ghi
C. Đưa các bước ghi liên quan vào một transaction chung
D. Ghi header trước ngoài transaction để giảm khóa DB
Đáp án đúng: C

Hai request đồng thời cùng đọc số tồn kho 1 rồi đều giảm tồn kho, làm tạo hai đơn hợp lệ giả; cách kiểm soát nào chắc chắn hơn?
A. Thêm sleep giữa đọc và ghi để tránh đụng cùng lúc
B. UPDATE tồn kho có điều kiện và xét số dòng ảnh hưởng
C. SELECT số tồn kho ngoài transaction rồi UPDATE riêng
D. Tăng số worker Tokio để hai thao tác chạy nhanh hơn
Đáp án đúng: B

Hai request retry cùng tạo bản ghi theo external_id giống nhau, nhưng ứng dụng chỉ kiểm tra trước bằng SELECT; bảo vệ nào hiệu quả nhất?
A. Đặt UNIQUE constraint ở DB rồi xử lý lỗi xung đột
B. Kiểm tra trùng ở cache của mỗi replica rồi mới ghi
C. Tạo khóa số ngẫu nhiên mới cho mỗi lần ghi bản trùng
D. Chỉ dùng mutex cục bộ trong một process của server
Đáp án đúng: A

Một bảng order_item tham chiếu order, nhưng ứng dụng xóa order rồi để lại item mồ côi; cơ chế nào ngăn dữ liệu sai tốt nhất?
A. Tắt kiểm tra ràng buộc DB để thao tác xóa luôn nhanh
B. Dùng foreign key trong DB với chính sách delete rõ
C. Dựa vào dữ liệu đang cache để coi quan hệ vẫn hợp lệ
D. Chỉ ẩn item ở phía giao diện khi order bị xóa
Đáp án đúng: B

Một handler lấy connection từ pool SQLx rồi giữ nó trong khi await HTTP upstream nhiều giây; rủi ro chính là gì?
A. HTTP client sẽ tự giải phóng connection đang giữ trong DB
B. Pool cạn connection vì chúng bị giữ qua thao tác I/O
C. Tokio biến mỗi connection thành một database khác nhau
D. SQLx tự tạo vô hạn connection nên không còn rủi ro
Đáp án đúng: B

Một ứng dụng có nhiều replica nhưng tổng số connection SQLx của các replica vượt giới hạn PostgreSQL; cần cấu hình thế nào?
A. Tắt connection pooling để mọi query dùng kết nối mới
B. Đặt pool cực lớn vì PostgreSQL tự bỏ qua kết nối thừa
C. Đặt max_connections bằng số request/ngày để dư công suất
D. Tính max pool của từng replica theo ngân sách kết nối DB
Đáp án đúng: D

Dịch vụ phải bỏ một cột DB cũ khi hai phiên bản ứng dụng cùng chạy trong lúc rolling deploy; cách di trú nào ít rủi ro?
A. Xóa cột cũ trước khi triển khai code đọc cột thay thế
B. Chỉ sửa migration đầu tiên đã phát hành từ lâu
C. Triển khai expand-contract theo nhiều giai đoạn tương thích
D. Đổi tên cột trực tiếp và giả định cả hai version đều hiểu
Đáp án đúng: C

Nhóm định sửa nội dung một migration đã chạy trên production để đưa thêm câu SQL, khiến checksum thay đổi; cách quản lý nào đúng?
A. Tạo migration mới có version để giữ lịch sử đã áp dụng
B. Chạy toàn bộ migration từ đầu trên production mỗi sáng
C. Sửa migration cũ rồi xóa dấu vết version trên database
D. Xóa thư mục migration sau khi production đã nâng xong
Đáp án đúng: A

Một API đọc danh sách 100 đơn hàng rồi thực hiện thêm một SQL query cho mỗi đơn để lấy chi tiết, làm latency tăng mạnh; nên xử lý thế nào?
A. Đổi từng SELECT thành INSERT trước khi đọc chi tiết
B. Giảm N+1 bằng truy vấn theo lô hoặc JOIN phù hợp
C. Tăng số tokio task cho đủ một task trên một chi tiết
D. Bọc tất cả SQL query trong transaction để giảm số query
Đáp án đúng: B

Một hệ thống lưu thời điểm sự kiện từ nhiều múi giờ, sau đó so sánh thứ tự giữa các nguồn và thấy lệch; cách lưu trữ nào phù hợp?
A. Chuẩn hóa instant theo UTC và giữ ngữ cảnh hiển thị
B. Chỉ lưu tên múi giờ rồi tính instant theo lúc đọc
C. Dùng timezone của máy build cho toàn bộ timestamp
D. Lưu các chuỗi giờ địa phương mà không có offset
Đáp án đúng: A

Một handler nhận DTO JSON hợp lệ theo Serde rồi ghi DB, nhưng giá trị ngày kết thúc sớm hơn ngày bắt đầu; nên đặt kiểm tra ở đâu?
A. Kiểm tra bất biến nghiệp vụ trước khi commit dữ liệu
B. Chỉ đổi serializer khi gặp lỗi giữa hai thời điểm
C. Chờ database báo lỗi cú pháp SQL rồi mới sửa dữ liệu
D. Chỉ dựa vào Deserialize vì nó đã so sánh mọi ngày
Đáp án đúng: A

Integration tests Rust đang dùng chung database giữa các job chạy song song, khiến dữ liệu fixture xung đột; cách thiết kế nào phù hợp?
A. Dùng chung production DB rồi xóa bảng sau mỗi test
B. Tăng pool size để loại bỏ mọi xung đột fixture
C. Chỉ đổi thứ tự các test mà không cách ly dữ liệu
D. Tách DB/schema test và dọn dữ liệu fixture mỗi ca
Đáp án đúng: D

Một nhóm chỉ test hàm xử lý đơn hàng, không kiểm HTTP status, headers và JSON thực trả từ router; nên bổ sung kiểm thử gì?
A. Bỏ qua HTTP layer vì compiler đã xác nhận mọi route đúng
B. Gọi dịch vụ production để đọc dữ liệu thay mọi test route
C. Chỉ unit test các struct rồi suy ra toàn bộ status và header
D. Gửi request qua router test với state kiểm soát và assert response
Đáp án đúng: D

Một service có lỗi 5xx tăng nhưng chỉ log văn bản không có request ID, làm khó xác định luồng lỗi; loại telemetry nào hữu ích nhất?
A. Structured tracing và metrics lỗi, độ trễ theo endpoint
B. Chỉ ghi số lần service khởi động ở mỗi lần deploy
C. Tắt log lỗi để ưu tiên tốc độ xử lý của worker
D. Chỉ đếm byte của binary Rust đã build trong CI
Đáp án đúng: A

Một hệ thống dùng Kubernetes cho API Rust, readiness vẫn báo thành công khi database bắt buộc không truy cập được; nên chỉnh readiness thế nào?
A. Đồng nhất readiness với liveness và buộc luôn trả OK
B. Phản ánh khả năng phục vụ và phụ thuộc thiết yếu của app
C. Luôn trả ready nếu tiến trình Tokio vẫn chưa kết thúc
D. Dùng số lần panic trong bản build để định nghĩa ready
Đáp án đúng: B
