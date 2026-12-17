Ứng dụng Express tách API sản phẩm dưới tiền tố `/api/products`; tổ chức route nào phù hợp nhất?
A. Gắn express.Router() dưới tiền tố '/api/products'
B. Gắn từng endpoint qua app.set('/api/products', router)
C. Gắn toàn bộ handler qua res.use('/api/products', router)
D. Gắn router bằng app.listen('/api/products', router)
Đáp án đúng: A

Trong route Express `/orders/:orderId`, server cần lấy mã đơn từ URL `/orders/42`. Nên đọc đâu?
A. Đọc req.query.orderId của request hiện tại
B. Đọc req.params.orderId của request hiện tại
C. Đọc req.body.orderId của request hiện tại
D. Đọc res.locals.orderId của response hiện tại
Đáp án đúng: B

Với URL `/items?page=2&sort=name`, Express thường lấy page và sort từ vị trí nào?
A. Đọc req.params rồi kiểm tra và ép kiểu hợp lệ
B. Đọc req.cookies rồi kiểm tra và ép kiểu hợp lệ
C. Đọc req.route rồi kiểm tra và ép kiểu hợp lệ
D. Đọc req.query rồi kiểm tra và ép kiểu hợp lệ
Đáp án đúng: D

Khai báo app.use(authMiddleware) sau một route đã trả response; vì sao route đó có thể bỏ qua xác thực?
A. Middleware luôn được chạy sau khi trả response
B. Middleware được chạy theo thứ tự đăng ký
C. Middleware chỉ được gọi trước static handler
D. Middleware luôn được ưu tiên theo tên hàm
Đáp án đúng: B

Dịch vụ có nhiều nhóm route cho users, orders và reports; cấu trúc nào giúp tách tính năng?
A. Tạo app.listen riêng cho từng route trong nhóm
B. Tạo process mới cho mỗi request được gửi vào
C. Tạo session store riêng cho mọi URL trong nhóm
D. Tạo Router riêng và mount tại các tiền tố
Đáp án đúng: D

Router con gắn dưới `/orgs/:orgId` cần đọc orgId của router cha; cấu hình nào hỗ trợ?
A. Tạo express.Router({ caseSensitive: true })
B. Tạo express.Router({ strict: true })
C. Tạo express.Router({ mergeParams: false })
D. Tạo express.Router({ mergeParams: true })
Đáp án đúng: D

Một middleware đã xử lý xong phần việc và muốn chuyển sang middleware kế tiếp; cần làm gì?
A. Gọi next() nếu chưa gửi response kết thúc
B. Gọi res.end() rồi tiếp tục gửi cùng response
C. Gọi next('route') trong mọi tình huống chung
D. Gọi app.listen() để chạy middleware kế
Đáp án đúng: A

Middleware xác thực phát hiện token không hợp lệ; hành vi nào tránh route phía sau xử lý tiếp?
A. Trả 401 và không gọi next() tiếp
B. Trả 401 rồi gọi next() để tiếp tục
C. Gọi next() và chỉ đặt req.auth=false
D. Gọi res.json() rồi gọi handler kế tiếp
Đáp án đúng: A

Trong một route có nhiều callback, `next('route')` dùng để làm gì?
A. Bỏ qua mọi middleware lỗi của toàn ứng dụng
B. Bỏ các callback còn lại của route hiện tại
C. Quay về callback đầu tiên của route hiện tại
D. Kết thúc HTTP response với status code 204
Đáp án đúng: B

Không route nào khớp URL và không có response được gửi; nên đặt bộ xử lý 404 ở đâu?
A. Trước mọi router và mọi middleware khác
B. Trong configure của server.listen callback
C. Sau các router, trước middleware xử lý lỗi
D. Bên trong hàm xử lý lỗi nhưng không nhận req
Đáp án đúng: C

Middleware xử lý lỗi tập trung của Express nhận chữ ký tham số nào?
A. Hàm (err, req, res, next) có bốn tham số
B. Hàm (req, res, next) có ba tham số
C. Hàm (req, err, res) có ba tham số
D. Hàm (res, req) có hai tham số
Đáp án đúng: A

Trong Express 5, handler async ném lỗi hoặc trả Promise bị reject; Express xử lý điều đó ra sao?
A. Bỏ qua rejection nếu không có lời gọi next()
B. Tự gửi response 200 với message lỗi mặc định
C. Tự khởi chạy lại handler với request đã nhận
D. Tự chuyển rejection sang luồng xử lý lỗi
Đáp án đúng: D

Middleware xử lý lỗi phát hiện res.headersSent đã là true; hành động nào phù hợp?
A. Gửi thêm response JSON với status code mới
B. Chuyển lỗi qua next(err) để xử lý tiếp
C. Ghi đè status code và toàn bộ header đã gửi
D. Gọi res.send() thêm lần nữa với stack trace
Đáp án đúng: B

Một endpoint đã gọi res.json(data), nhưng callback sau đó tiếp tục res.send(). Rủi ro chính là gì?
A. Server tự ghép hai body thành một JSON hợp lệ
B. Express tự tạo response mới cho cùng request
C. Gửi response lần hai sau khi headers đã gửi
D. Router sẽ tự bỏ qua lần gửi đầu tiên
Đáp án đúng: C

API nhận payload JSON từ client; middleware nào cần đặt trước route đọc req.body?
A. Sử dụng express.json() trước nhóm route API
B. Sử dụng express.static() trước nhóm route API
C. Sử dụng express.Router() mà không cần parser
D. Sử dụng express.urlencoded() chỉ cho tệp JSON
Đáp án đúng: A

Biểu mẫu HTML POST dạng application/x-www-form-urlencoded; middleware nào giải mã dữ liệu này?
A. Dùng express.raw() để tự chuyển sang object
B. Dùng express.text() để luôn nhận object form
C. Dùng express.urlencoded() với cấu hình phù hợp
D. Dùng express.static() để tự parse form data
Đáp án đúng: C

Server nhận JSON dung lượng rất lớn gây tốn RAM; biện pháp nào giới hạn dữ liệu đầu vào?
A. Tăng mọi timeout để chứa toàn bộ body gửi tới
B. Dùng res.json() để giảm kích thước body vào
C. Đặt limit cho express.json() và trả lỗi phù hợp
D. Chuyển mọi lỗi quá dung lượng thành status 200
Đáp án đúng: C

Trường `price` trong req.body do client gửi có thể là chuỗi hoặc số âm; nên xác thực thế nào?
A. Tin kiểu dữ liệu đã đúng vì JSON được parse
B. Kiểm tra schema và quy tắc trước xử lý nghiệp vụ
C. Chỉ đổi giá trị ở response sau khi đã lưu DB
D. Chỉ dựa vào validation HTML ở trình duyệt
Đáp án đúng: B

Token hợp lệ nhưng người dùng không được sửa tài nguyên của người khác; cần kiểm tra bổ sung gì?
A. Chỉ xác thực chữ ký token rồi chấp nhận sửa
B. Chỉ ẩn nút Edit ở client của người dùng
C. Kiểm tra quyền trên tài nguyên ở server trước sửa
D. Chỉ dựa vào tên route chứa chuỗi private
Đáp án đúng: C

Sau middleware xác thực, controller cần dùng userId đã được xác minh; cách truyền nào phù hợp?
A. Đọc userId do client tự đặt trong req.body
B. Đọc userId từ query bất kể token hiện tại
C. Đọc userId từ cookie không xác thực chữ ký
D. Gắn thông tin principal tin cậy lên req
Đáp án đúng: D

Ứng dụng gọi API cross-origin; nhận định nào đúng về CORS và quyền truy cập?
A. CORS luôn chặn mọi HTTP client ngoài browser
B. CORS giới hạn trình duyệt, không thay thế auth
C. CORS tự xác thực token của mọi request vào
D. CORS thay thế kiểm tra quyền ở từng endpoint
Đáp án đúng: B

Dịch vụ dùng cookie phiên cho thao tác đổi mật khẩu; biện pháp nào giúp chống CSRF?
A. Chỉ bật HttpOnly rồi bỏ qua CSRF token
B. Chỉ bật CORS wildcard cho mọi domain
C. Kiểm tra CSRF token gắn với phiên hiện tại
D. Chỉ thêm request ID vào header phản hồi
Đáp án đúng: C

Cookie được ký bởi middleware cookie-parser mang lại bảo đảm chính nào?
A. Giúp phát hiện cookie bị sửa, không mã hóa nội dung
B. Mã hóa nội dung cookie để không ai đọc được
C. Tự lưu phiên trong cơ sở dữ liệu tập trung
D. Tự giới hạn số lần người dùng đăng nhập
Đáp án đúng: A

Với express-session, dữ liệu phiên phía server thường được liên kết với browser qua gì?
A. Cookie chứa toàn bộ database của các phiên đang chạy
B. Header ETag chứa toàn bộ thông tin tài khoản
C. Query string chứa access token cho mọi endpoint
D. Cookie chứa session ID tham chiếu dữ liệu ở store
Đáp án đúng: D

Cookie phiên dùng trên HTTPS nên có thuộc tính nào để tránh trình duyệt gửi qua HTTP thường?
A. Đặt Max-Age bằng không ở mọi request
B. Đặt Secure cho cookie phiên sản xuất
C. Đặt SameSite=None mà bỏ Secure
D. Đặt Path='/' và tắt HttpOnly
Đáp án đúng: B

Khi người dùng đăng nhập thành công, thao tác nào giảm nguy cơ session fixation?
A. Giữ nguyên ID phiên trước đăng nhập mãi mãi
B. Đưa session ID vào URL để dễ theo dõi
C. Đặt mọi tài khoản dùng chung ID phiên
D. Tạo session ID mới khi xác thực thành công
Đáp án đúng: D

Triển khai nhiều replica Express dùng express-session; chọn store nào cho môi trường production?
A. Dùng MemoryStore mặc định riêng ở mỗi replica
B. Dùng biến global lưu phiên trong mỗi process
C. Dùng session store dùng chung, bền vững
D. Dùng browser localStorage làm server store
Đáp án đúng: C

Express chạy sau reverse proxy; khi nào nên đặt `trust proxy` theo số hop hoặc địa chỉ tin cậy?
A. Khi muốn chấp nhận mọi X-Forwarded-For bất kể nguồn
B. Khi muốn bỏ kiểm tra địa chỉ IP của mọi request
C. Khi đã xác định chính xác proxy đáng tin phía trước
D. Khi muốn thay thế middleware xác thực ở router
Đáp án đúng: C

Nếu thiết lập `trust proxy=true` quá rộng khi backend truy cập trực tiếp được, rủi ro nào tăng?
A. Express tự bỏ qua tất cả middleware xác thực
B. Mọi request sẽ được chuyển thành HTTPS thật
C. Session store tự xóa dữ liệu sau mỗi request
D. Client có thể giả mạo giá trị forwarding header
Đáp án đúng: D

Backend cần nhận biết request gốc qua HTTPS khi TLS kết thúc ở proxy; cần cấu hình tin cậy nào?
A. Tin mọi header từ client mà không cần proxy
B. Tin HTTP body thay vì thông tin từ proxy
C. Tin proxy đúng phạm vi để suy ra req.secure
D. Tin session ID để xác định giao thức mạng
Đáp án đúng: C

Rate limit áp dụng cho API chạy nhiều replica; nên quản lý bộ đếm thế nào để tránh giới hạn lệch?
A. Dùng Map trong RAM riêng cho từng replica
B. Dùng biến đếm static ở mỗi worker process
C. Dùng cookie không ký làm toàn bộ nguồn xác thực
D. Dùng kho đếm chung và khóa nhận dạng phù hợp
Đáp án đúng: D

Nhiều middleware cần ghi cùng requestId vào log; cách nào giảm nhầm log giữa request đồng thời?
A. Sinh requestId rồi truyền qua context từng request
B. Dùng một biến global requestId chung cho mọi lời gọi
C. Đổi requestId theo mỗi log mà không liên kết request
D. Chỉ lưu requestId vào response body nếu gặp lỗi
Đáp án đúng: A

Muốn bổ sung các HTTP security headers thông dụng trong Express, giải pháp nào phù hợp?
A. Dùng express-session thay cho mọi header bảo mật
B. Dùng Helmet với cấu hình header thích hợp
C. Dùng express.static để tự sinh mọi header
D. Dùng res.locals để xác thực toàn bộ headers
Đáp án đúng: B

Payload hợp lệ về JSON nhưng thiếu trường bắt buộc; API nên phản hồi lỗi input theo hướng nào?
A. Trả lỗi 500 như sự cố nội bộ của máy chủ
B. Trả lỗi 4xx cùng thông tin trường không hợp lệ
C. Trả 200 và lặng lẽ bỏ qua trường bị thiếu
D. Trả 301 và chuyển người dùng sang trang chủ
Đáp án đúng: B

Lỗi không mong muốn từ truy vấn DB xảy ra khi xử lý API; cách trả phản hồi production nào an toàn?
A. Ghi lỗi chi tiết vào log, trả 500 không lộ stack
B. Trả stack trace đầy đủ cho mọi client bên ngoài
C. Trả 200 vì lỗi thuộc phần xử lý nội bộ
D. Trả 404 và bỏ hết dấu vết lỗi ở hệ thống
Đáp án đúng: A

Kiểm thử GET `/products` với Express mà không mở cổng mạng thật; công cụ nào thường phù hợp?
A. Dùng express.static để tạo request giả lập
B. Dùng Supertest gửi request tới đối tượng app
C. Dùng express.Router để kiểm tra HTTP status
D. Dùng res.sendFile để chạy toàn bộ API test
Đáp án đúng: B

Endpoint POST yêu cầu xác thực và JSON hợp lệ; bộ test nào có giá trị kiểm chứng tốt?
A. Chỉ thử request hợp lệ với access token đủ quyền
B. Chỉ thử response status 200 cho mọi request
C. Thử cả request hợp lệ, 401 và lỗi validation
D. Chỉ snapshot mã HTML của trang lỗi hệ thống
Đáp án đúng: C

Khi triển khai Express từ máy dev sang production, bí mật và cấu hình môi trường nên quản lý thế nào?
A. Đọc env và quản lý secret bên ngoài mã nguồn
B. Commit token và mật khẩu vào repository của app
C. Hard-code mọi URL server ngay trong controller
D. Lấy config từ header do client tự gửi tới
Đáp án đúng: A

Nhận SIGTERM khi worker còn xử lý request; quy trình dừng dịch vụ nào phù hợp?
A. Gọi process.exit ngay khi nhận tín hiệu SIGTERM
B. Tiếp tục nhận request mới cho đến khi hết tải
C. Xóa toàn bộ queue rồi đánh dấu mọi việc thành công
D. Ngừng nhận kết nối mới, chờ việc còn lại có hạn
Đáp án đúng: D

Khi nâng cấp phiên bản major của Express, bước nào giảm rủi ro thay đổi route và lỗi ngầm?
A. Đọc migration guide, chạy regression test API
B. Chỉ tăng version package rồi bỏ qua mọi route test
C. Chỉ thay đổi tên app.listen thành server.start
D. Chỉ kiểm tra giao diện mà không gọi API thực
Đáp án đúng: A
