Một dự án Python có hai ứng dụng cần phiên bản cùng thư viện khác nhau trên một máy; cách nào cô lập các gói cài đặt cho mỗi ứng dụng?
A. Tạo một virtual environment riêng cho mỗi ứng dụng
B. Cài tất cả gói vào site-packages hệ thống chung
C. Đổi tên thư mục source của mỗi ứng dụng
D. Chỉ đặt biến PYTHONPATH giống nhau ở cả hai
Đáp án đúng: A

Trong terminal có nhiều bản Python, lệnh pip có thể thuộc interpreter khác với lệnh python đang chạy; cách cài nào giảm nhầm môi trường?
A. Chạy pip từ bất kỳ shell nào có cùng PATH
B. Chạy python -m pip qua đúng interpreter cần dùng
C. Chạy pip install rồi sao chép thư mục site-packages
D. Chạy python -c import pip mà không cài gì
Đáp án đúng: B

Một build CI dùng requirements chỉ cố định các gói trực tiếp nên gói phụ thuộc gián tiếp thay đổi giữa hai lần cài; cần cải thiện cách khóa phiên bản ra sao?
A. Chỉ lưu phiên bản Python ở đầu tệp requirements
B. Khóa phiên bản cho cả gói trực tiếp và bắc cầu
C. Luôn bỏ mọi giới hạn phiên bản của thư viện
D. Chỉ cố định tên package theo thứ tự chữ cái
Đáp án đúng: B

Trong pyproject.toml của một dự án đóng gói, mục [build-system] chủ yếu dùng để mô tả thông tin gì?
A. Danh sách tài khoản quản trị của ứng dụng
B. Biến môi trường bắt buộc khi chạy production
C. Địa chỉ các endpoint được router hỗ trợ
D. Backend tạo gói và các phụ thuộc để build
Đáp án đúng: D

Một thư viện có phần lớn tính năng dùng chung nhưng tích hợp cơ sở dữ liệu chỉ cần khi chọn thêm; metadata chuẩn nào mô tả nhóm phụ thuộc tùy chọn?
A. Khai báo extras trong [build-system] theo mọi máy
B. Khai báo extras tại [project.optional-dependencies]
C. Đặt gói DB vào tất cả requirements bắt buộc
D. Ghi lệnh pip install trong phần mô tả dự án
Đáp án đúng: B

Muốn người dùng gọi lệnh report-tool sau khi cài wheel Python thay vì tự tìm file main.py; khai báo packaging nào hỗ trợ?
A. Ánh xạ lệnh CLI tới hàm trong [project.scripts]
B. Thêm report-tool vào danh sách [project.urls]
C. Thêm report-tool vào [project.classifiers]
D. Đổi tên thư mục gốc thành report-tool
Đáp án đúng: A

Một package Python bị kết nối DB ngay khi import module CLI, khiến test chỉ import hàm trợ giúp cũng mở kết nối; cách tổ chức entry point nào hợp lý?
A. Đặt kết nối DB ở mọi module ngay khi được import
B. Đưa tác vụ khởi động vào main và guard __main__
C. Chạy main từ __init__.py mỗi lần package được nạp
D. Đưa mọi side effect vào phần khai báo hằng số
Đáp án đúng: B

Một CLI chạy được khi đứng trong repository nhưng lỗi ModuleNotFoundError sau khi cài ở môi trường sạch; kiểm tra nào phân biệt lỗi packaging và import path?
A. Cài thử wheel trong venv mới rồi gọi entry point
B. Chạy trực tiếp file bằng đường dẫn tuyệt đối local
C. Chỉ thêm thư mục repository vào PYTHONPATH
D. Chạy CLI từ đúng thư mục chứa mã nguồn gốc
Đáp án đúng: A

Một CLI có cờ --json và --text không được chọn đồng thời nhưng hiện vẫn chấp nhận cả hai; công cụ nào của argparse hỗ trợ ràng buộc này?
A. Dùng hai parser riêng mà không kiểm xung đột
B. Dùng parse_known_args rồi bỏ mọi cờ thừa
C. Dùng action append cho mỗi cờ để tích lũy
D. Dùng nhóm mutually exclusive trong argparse
Đáp án đúng: D

Ứng dụng xử lý tệp trên Windows và Linux tự nối đường dẫn bằng ký tự / nên lỗi với vài loại đường dẫn; cách viết nào phù hợp hơn?
A. Dùng nối chuỗi thủ công bằng dấu / cố định
B. Dùng os.getcwd thay mọi tên đường dẫn file
C. Dùng pathlib.Path và toán tử / ghép path
D. Dùng URL encode trước khi đưa path cho open
Đáp án đúng: C

Một chương trình gọi công cụ bên ngoài với tên tệp do người dùng nhập; cách dùng subprocess nào giúp tránh giải thích ký tự tên tệp thành lệnh shell?
A. Ghép tên tệp vào chuỗi lệnh chạy shell=True
B. Gọi os.system trên chuỗi chứa tên đầu vào
C. Đưa lệnh qua eval trước khi khởi chạy subprocess
D. Truyền danh sách argv vào run với shell=False
Đáp án đúng: D

Một tiện ích cần theo dõi thao tác theo module, phân mức DEBUG/ERROR và chuyển log về stderr; cơ chế chuẩn nào nên dùng?
A. Dùng print cho toàn bộ lỗi và dữ liệu stdout
B. Dùng assert với mọi tình huống vận hành
C. Dùng logging.getLogger(__name__) và handler
D. Dùng traceback.print_exc cho mọi thông báo
Đáp án đúng: C

Ứng dụng web Python có mật khẩu DB từng được commit trong config.py; phương án triển khai nào hạn chế lộ bí mật hơn?
A. Mã hóa mật khẩu bằng Base64 rồi commit cấu hình
B. Giấu mật khẩu trong tên biến Python có dấu gạch dưới
C. Đặt mật khẩu vào file tĩnh được web server phục vụ
D. Cấp secrets lúc chạy qua môi trường hoặc kho bí mật
Đáp án đúng: D

Một API viết theo giao thức WSGI cần được server tương thích gọi; ứng dụng WSGI theo đặc tả nhận các đối số chính nào?
A. Nhận scope, receive và send ở lời gọi ứng dụng
B. Nhận request và websocket từ đối tượng browser
C. Nhận environ và start_response khi được gọi
D. Nhận app và router làm hai đối số của hàm
Đáp án đúng: C

Một nhóm muốn dùng WebSocket cùng HTTP qua ứng dụng Python; chuẩn giao tiếp máy chủ ứng dụng nào hỗ trợ loại kết nối này?
A. Chọn ASGI với scope cho WebSocket và HTTP
B. Chọn WSGI thuần chỉ với start_response
C. Chọn CGI cổ điển chỉ với biến môi trường
D. Chọn importlib để chuyển WebSocket sang HTTP
Đáp án đúng: A

Một ứng dụng FastAPI có coroutine xử lý HTTP và WebSocket; máy chủ nào có thể chạy ứng dụng theo giao diện ASGI?
A. Dùng wsgiref.simple_server làm ASGI server
B. Dùng Uvicorn làm ASGI server cho ứng dụng
C. Dùng python -m http.server làm ASGI server
D. Dùng cgi.FieldStorage làm ASGI server
Đáp án đúng: B

Trong async def của một ứng dụng ASGI, đoạn mã gọi time.sleep(5) giữa request khiến nhiều kết nối chậm; cách sửa nào phù hợp với tác vụ chờ?
A. Giữ time.sleep nhưng tăng số vòng lặp Python
B. Gọi time.sleep thêm một lần trước khi trả kết quả
C. Dùng await với hàm I/O bất đồng bộ tương ứng
D. Đổi async def thành lambda nhưng vẫn time.sleep
Đáp án đúng: C

Một endpoint đọc dữ liệu bằng client đồng bộ trong event loop ASGI; nếu thư viện chưa có API async thì nên tách công việc chặn ở đâu?
A. Chuyển phần blocking sang thread pool phù hợp
B. Bọc hàm blocking bằng await mà không đổi gì
C. Chỉ tăng timeout mà không đổi cơ chế gọi
D. Chạy vòng while đợi kết quả trong coroutine
Đáp án đúng: A

Một dịch vụ web chạy nhiều worker tiến trình, module chứa biến toàn cục đếm request nhưng các tiến trình báo số khác nhau; lý do nào đúng?
A. Mọi worker cùng chia sẻ biến global tự động
B. Global mặc định được ghi chung vào cùng file
C. Mỗi worker có bộ nhớ tiến trình riêng biệt
D. ASGI đồng bộ mọi global giữa các process
Đáp án đúng: C

Một API nhận ID từ URL rồi ghép chuỗi SQL để truy vấn; kỹ thuật nào ngăn nội dung ID bị diễn dịch thành câu lệnh SQL?
A. Dùng tham số bind qua driver hoặc ORM
B. Thoát dấu nháy thủ công trên mỗi request
C. Đưa nguyên SQL vào f-string trước khi chạy
D. Chỉ kiểm tra ID không phải giá trị None
Đáp án đúng: A

Một request tạo đơn hàng cần ghi đơn và trừ tồn kho; nếu bước thứ hai lỗi thì đơn mới không được để lại; cơ chế DB nào phù hợp?
A. Commit đơn hàng trước rồi mặc kệ bước trừ kho
B. Dùng một transaction rồi rollback nếu có lỗi
C. Ghi hai bước bằng hai kết nối không giao dịch
D. Chỉ chạy SELECT xác nhận sau mỗi lần INSERT
Đáp án đúng: B

Một service tạo session DB cho từng request, nhưng khi xử lý ngoại lệ thì kết nối không được trả về pool; cách quản lý tài nguyên nào phù hợp?
A. Đóng session bằng finally hoặc context manager
B. Chỉ đóng session sau khi request trả status 200
C. Đợi garbage collector thu hồi ở lần chạy sau
D. Đưa cùng một session dùng chung mọi request
Đáp án đúng: A

Ứng dụng dùng ORM và tải 100 đơn hàng, sau đó mỗi đơn lại truy vấn danh sách mặt hàng riêng; kỹ thuật nào xử lý mẫu N+1 query?
A. Tăng số dòng log SQL cho từng thuộc tính
B. Đặt sleep giữa các lần truy vấn trong vòng lặp
C. Dùng eager loading hoặc batch query liên quan
D. Tạo thêm một session mới cho mỗi order
Đáp án đúng: C

Bản triển khai mới cần đổi cột trong database nhưng ứng dụng cũ vẫn phục vụ traffic vài phút; cách triển khai schema nào giảm rủi ro?
A. Đổi tên cột trực tiếp rồi bỏ qua bản ứng dụng cũ
B. Xóa mọi bảng và tạo lại khi deploy mỗi lần
C. Chỉ sửa model Python mà không chạy migration
D. Dùng migration tương thích qua nhiều bước
Đáp án đúng: D

Ứng dụng có pool kết nối DB và được khởi chạy bằng nhiều worker process; tổ chức pool nào tránh chia sẻ socket không an toàn sau fork?
A. Dùng một connection global tạo trước mọi fork
B. Sao chép nguyên TCP socket cho mọi worker
C. Khởi tạo hoặc làm mới pool trong từng worker
D. Bỏ pool và mở kết nối chung qua biến lớp
Đáp án đúng: C

Một endpoint lấy đối tượng ORM User chứa trường password_hash rồi trả __dict__ trực tiếp ra JSON; lớp bảo vệ nào nên thêm?
A. Trả toàn bộ cột rồi mã hóa tên khóa JSON
B. Dùng response schema giới hạn trường được xuất
C. Xóa trường bí mật trong log, không sửa response
D. Chỉ dùng HTTPS để cho phép trả mọi trường
Đáp án đúng: B

Một API tạo tài nguyên thành công qua POST và cung cấp URL tài nguyên vừa tạo; phản hồi HTTP nào phản ánh đúng việc tạo?
A. Trả 204 No Content kèm body toàn bộ dữ liệu
B. Trả 304 Not Modified cho mọi POST mới
C. Trả 503 Service Unavailable kèm ID mới
D. Trả 201 Created kèm Location thích hợp
Đáp án đúng: D

Một ứng dụng kiểm tra token để xác thực nhưng vẫn cho mọi tài khoản sửa đơn hàng của nhau nếu biết ID; cơ chế nào còn thiếu?
A. Chỉ kiểm tra chữ ký token là đủ mọi quyền
B. Kiểm tra quyền truy cập tài nguyên ở server
C. Ẩn nút sửa khỏi UI với tài khoản không sở hữu
D. Thêm thông báo xác nhận ở trình duyệt trước PUT
Đáp án đúng: B

Một endpoint nhận JSON và truyền nguyên các trường vào logic nghiệp vụ; cần thực hiện bước nào tại ranh giới nhận request?
A. Validate JSON theo schema và quy tắc nghiệp vụ
B. Tin rằng JSON hợp lệ luôn đúng quy tắc nghiệp vụ
C. Chỉ dùng json.loads rồi ghi thẳng xuống database
D. Chỉ lọc các trường rỗng và giữ mọi khóa còn lại
Đáp án đúng: A

Một API tạo thanh toán gọi task nền nhưng task có thể chạy lại sau timeout; cách nào giảm rủi ro ghi giao dịch trùng?
A. Tăng retry vô hạn vì lỗi thường là tạm thời
B. Đặt sleep cố định để tránh các lần gọi sát nhau
C. Chỉ ghi kết quả sau khi client đóng kết nối
D. Dùng idempotency key và ràng buộc dữ liệu
Đáp án đúng: D

Một webhook cần gửi email xác nhận sau khi đơn hàng đã commit; tác vụ phải sống qua việc web worker restart; kiến trúc nào phù hợp?
A. Dùng luồng daemon trong request rồi bỏ qua restart
B. Gọi BackgroundTasks trong process và coi là bền vững
C. Chỉ ghi thông báo cần gửi vào biến global
D. Đưa công việc vào hàng đợi bền vững với worker
Đáp án đúng: D

Một tác vụ nền gửi yêu cầu ra API bị lỗi tạm thời do 429; cách retry nào nên áp dụng mà không tạo bão request?
A. Retry tức thì liên tục cho tới khi API trả 200
B. Backoff có jitter và giới hạn số lần thử lại
C. Tắt logging để retry nhanh hơn ở worker
D. Tăng số request chạy song song mỗi lần retry
Đáp án đúng: B

Một ứng dụng cần trả tệp xuất báo cáo hàng GB mà không lưu toàn bộ nội dung vào RAM; thiết kế response nào phù hợp?
A. Stream dữ liệu bằng generator hoặc iterator
B. Gọi read toàn bộ tệp rồi trả một chuỗi lớn
C. Serialize toàn bộ thành list trước khi gửi
D. Đọc và nhân đôi buffer cho mỗi người dùng
Đáp án đúng: A

Bộ test pytest phải khởi tạo đối tượng client và dọn dẹp nó sau từng test; khả năng nào giúp tái sử dụng phần setup/teardown?
A. Dùng biến global và đợi pytest tự xóa sạch
B. Đặt toàn bộ setup vào mỗi assert riêng biệt
C. Dùng fixture với yield để quản lý vòng đời
D. Dùng marker skip thay cho teardown resource
Đáp án đúng: C

Một test API ghi dữ liệu thật vào database chung với môi trường dev và để lại bản ghi sau test; cách cô lập nào phù hợp?
A. Giữ một DB chung rồi chỉ xóa bản ghi sau một tuần
B. Chỉ mock HTTP mà không kiểm tra lớp truy cập DB
C. Dùng DB test riêng và rollback sau mỗi test
D. Đổi tên bản ghi bằng tiền tố test trong DB thật
Đáp án đúng: C

Một unit test gọi dịch vụ bên ngoài và phụ thuộc thời gian hệ thống, nên thỉnh thoảng lỗi vào ban đêm hoặc khi mất mạng; cách sửa nào tăng tính ổn định?
A. Tiêm clock giả và mock client kết nối bên ngoài
B. Thêm sleep ngẫu nhiên để chờ mạng ổn định
C. Chỉ chạy test trên máy tác giả vào ban ngày
D. Tăng số lần assert mà không cô lập phụ thuộc
Đáp án đúng: A

Một nhóm đã build wheel thành công nhưng bản cài từ wheel thiếu tệp template cần khi chạy; khâu packaging nào phải kiểm tra?
A. Chỉ thêm template vào .gitignore để tránh trùng
B. Chỉ chạy unit tests trên source tree tại local
C. Đổi đuôi wheel thành zip rồi tải lên lại
D. Khai báo package data và thử cài artifact sạch
Đáp án đúng: D

Một công cụ Python có bản phát hành wheel và sdist; để biết người dùng cài từ hai định dạng đều hoạt động, phép kiểm tra nào phù hợp?
A. Chỉ import module từ repository hiện tại là đủ
B. Cài smoke test cả wheel lẫn sdist ở venv sạch
C. Chỉ so sánh tên tệp wheel với tệp sdist
D. Chỉ chạy trình kiểm tra cú pháp trên pyproject
Đáp án đúng: B

Một dịch vụ ASGI cần dừng để deploy mà không làm mất request đang xử lý và đóng connection DB đúng lúc; hành vi nào nên có?
A. Dùng kill cứng ngay khi nhận SIGTERM mọi lần
B. Xóa biến global trước khi server dừng nhận request
C. Dùng graceful shutdown và cleanup trong lifespan
D. Bỏ tín hiệu shutdown và chỉ dựa vào timeout proxy
Đáp án đúng: C

Pipeline triển khai cần tránh tình trạng code chạy trên CI khác với gói được cài vào production; quy trình nào giữ artifact nhất quán?
A. Build lại từ nhánh chính sau mỗi lần deploy
B. Chỉ cài package từ source trên server production
C. Chạy ứng dụng từ thư mục repo của nhân viên
D. Build một artifact rồi deploy đúng bản đã kiểm
Đáp án đúng: D
