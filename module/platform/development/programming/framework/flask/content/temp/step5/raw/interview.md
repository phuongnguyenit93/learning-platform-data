Bạn sẽ tổ chức application factory trong Flask như thế nào để cùng một codebase tạo được ứng dụng cho môi trường phát triển, kiểm thử và production mà không chia sẻ trạng thái cấu hình ngoài ý muốn?
Khi một extension Flask cần được dùng trong nhiều ứng dụng tạo bởi cùng factory, bạn sẽ thiết kế bước khởi tạo extension ra sao để không gắn cứng vào một app tại thời điểm import?
Một dự án có nhiều blueprint và service import lẫn nhau gây circular import, bạn sẽ xác định chu trình phụ thuộc và thay đổi vị trí khai báo hoặc đăng ký thành phần như thế nào?
Bạn sẽ tách trách nhiệm giữa module tạo app, blueprint định tuyến, service xử lý nghiệp vụ và lớp truy cập dữ liệu theo những tiêu chí nào để dễ kiểm thử từng phần?
Khi đăng ký cùng một blueprint cho hai vùng URL có tiền tố khác nhau, bạn sẽ xem xét tên endpoint, trạng thái blueprint và khả năng tái sử dụng logic như thế nào?
Ứng dụng có blueprint quản trị và blueprint khách hàng cùng định nghĩa đường dẫn chi tiết sản phẩm, bạn sẽ dùng URL prefix và tên endpoint để tránh nhầm route ra sao?
Khi một blueprint được đăng ký muộn sau khi app bắt đầu xử lý yêu cầu và Flask báo lỗi thiết lập, bạn sẽ điều chỉnh trình tự khởi tạo ứng dụng như thế nào?
Một trang trong blueprint cần gọi url_for đến route nằm trong blueprint khác, bạn sẽ giải thích cách giải quyết tên endpoint có namespace và cách tránh hard-code URL ra sao?
Bạn sẽ tổ chức cấu hình riêng của một blueprint như thế nào để nó có thể được tái sử dụng mà không lén thay đổi cấu hình toàn cục của ứng dụng?
Khi blueprint chứa cả template và static asset có tên trùng với blueprint khác, bạn sẽ nghiên cứu thứ tự phân giải tài nguyên và xây dựng cấu trúc đặt tên ra sao?
Ứng dụng có một module tùy chọn không được cài trong tất cả bản triển khai, bạn sẽ thiết kế factory để đăng ký blueprint và dependency có điều kiện như thế nào?
Một endpoint trong blueprint trả về lỗi chỉ khi chạy qua factory nhưng hoạt động khi chạy script trực tiếp, bạn sẽ kiểm tra import path và trạng thái khởi tạo khác nhau ra sao?
Bạn sẽ lựa chọn khi nào tách một nhóm route thành blueprint mới thay vì tiếp tục đặt trong app chính dựa trên khả năng sở hữu và thay đổi tính năng như thế nào?
Khi tích hợp một extension xác thực có yêu cầu init_app và nhiều cấu hình, bạn sẽ xác định thứ tự cấu hình, khởi tạo extension và đăng ký route như thế nào?
Dự án cần chạy hai instance Flask trong cùng một tiến trình test với database và secret khác nhau, bạn sẽ ngăn rò cấu hình hoặc tài nguyên dùng chung giữa hai app như thế nào?
Bạn sẽ thiết kế giao diện create_app nhận tham số cấu hình phục vụ test như thế nào để test không phải sửa biến môi trường toàn cục rồi dựa vào thứ tự chạy?
Khi cấu hình được nạp từ file, biến môi trường và giá trị mặc định, bạn sẽ xác định thứ tự ưu tiên và kiểm tra trường bắt buộc để tránh nhầm môi trường production như thế nào?
Ứng dụng cần kết nối nhiều dịch vụ ngoài có URL và khóa riêng, bạn sẽ tổ chức cấu hình bí mật và cách truyền vào service ra sao để không lưu credential trong repository?
Một factory gắn nhiều callback xử lý mỗi lần được gọi làm một event được ghi log hai lần khi chạy test, bạn sẽ phân biệt callback theo app với đối tượng dùng chung giữa các lần tạo ra sao?
Bạn sẽ tổ chức lệnh Flask CLI cho tác vụ kiểm tra cấu hình hoặc chuẩn bị dữ liệu như thế nào để lệnh có app context đúng và không chạy ngoài ý muốn khi import module?
Khi chuyển ứng dụng từ một file lớn sang package với factory, bạn sẽ giữ tương thích các điểm gọi WSGI, import extension và route hiện tại theo trình tự nào?
Một blueprint được sử dụng bởi nhóm độc lập và cần tự khai báo error handler cho route của mình, bạn sẽ phân biệt phạm vi handler của blueprint với handler toàn app như thế nào?
Bạn sẽ tổ chức kiểm thử mức đơn vị cho một blueprint chỉ xử lý đầu vào như thế nào để không phải dựng toàn bộ hệ thống database và dịch vụ mạng thật?
Khi ứng dụng có tính năng trả phí và tính năng dùng miễn phí, bạn sẽ tổ chức điều kiện bật tính năng qua cấu hình trong factory và hạn chế logic rải rác trên route như thế nào?
Nếu factory cấu hình logging và metrics khi app được tạo nhiều lần bởi test runner, bạn sẽ ngăn tạo trùng handler hoặc gửi dữ liệu đo lường sang production ra sao?
Một ứng dụng Flask được triển khai dưới tiền tố URL của reverse proxy thay vì root domain, bạn sẽ đánh giá ảnh hưởng tới route, url_for và static asset như thế nào?
Bạn sẽ đặt nguyên tắc sở hữu kết nối database, cache và HTTP client trong cấu trúc factory ra sao để các dependency được tạo và dọn đúng vòng đời ứng dụng?
Khi một dự án Flask phát triển thêm hàng chục blueprint, bạn sẽ thiết kế cấu trúc package, quy tắc đăng ký và kiểm tra xung đột endpoint để việc mở rộng không làm hỏng route cũ như thế nào?
Khi hai URL chỉ khác dấu gạch chéo cuối đường dẫn và Flask phản hồi chuyển hướng ở một trường hợp, bạn sẽ phân tích quy tắc route và trải nghiệm client như thế nào?
Một endpoint chấp nhận GET để hiển thị form và POST để lưu dữ liệu, bạn sẽ tổ chức kiểm tra phương thức và phân tách xử lý đầu vào ra sao để dễ kiểm thử?
Bạn sẽ chọn route converter cho số nguyên, chuỗi hoặc đường dẫn chứa dấu gạch chéo theo những nguyên tắc nào khi nhận tham số từ URL?
Khi client gửi mã định danh không hợp lệ hoặc tài nguyên không tồn tại, bạn sẽ phân biệt lỗi định dạng tham số, lỗi 404 và lỗi hệ thống ở route Flask như thế nào?
Một trang chi tiết được tạo URL bằng chuỗi nối thủ công và hỏng khi ứng dụng chạy dưới prefix khác, bạn sẽ chuyển sang url_for và xử lý tham số route ra sao?
Bạn sẽ kiểm soát trường hợp hai hàm view đăng ký trùng endpoint và chỉ bộc lộ khi một blueprint được import lại trong test như thế nào?
Khi form HTML gửi trường dữ liệu lặp nhiều lần cùng tên, bạn sẽ lấy giá trị đơn hoặc toàn bộ danh sách từ request như thế nào để không bỏ sót dữ liệu?
Một API nhận JSON nhưng client gửi Content-Type khác hoặc body bị lỗi cú pháp, bạn sẽ thiết kế phản hồi và kiểm tra định dạng trước khi đọc nội dung ra sao?
Bạn sẽ phân biệt dữ liệu từ request.args, request.form và request.get_json trong các tình huống tìm kiếm, submit form và gọi API như thế nào?
Khi endpoint nhận file upload và metadata trong multipart form, bạn sẽ kiểm tra kích thước, phần mở rộng, loại nội dung và nơi lưu để giảm rủi ro như thế nào?
Một form đăng ảnh cho phép người dùng gửi tên file chứa ký tự đường dẫn, bạn sẽ xử lý tên tệp đầu vào trước khi ghép với thư mục lưu trữ ra sao?
Bạn sẽ đặt giới hạn kích thước request body ở lớp Flask và reverse proxy như thế nào để tránh tải quá lớn nhưng vẫn trả thông báo lỗi dễ hiểu?
Một API phải trả dữ liệu với status code 201 và header Location, bạn sẽ xây dựng response Flask như thế nào để client biết tài nguyên mới được tạo?
Khi cùng một handler có thể trả về HTML hoặc JSON tùy yêu cầu, bạn sẽ thiết kế cách chọn representation và header phản hồi như thế nào để không mơ hồ?
Một endpoint xuất CSV lớn từ nhiều bản ghi và việc gom tất cả dữ liệu vào RAM gây quá tải, bạn sẽ thiết kế cơ chế streaming response và giữ context phù hợp ra sao?
Bạn sẽ thiết lập header Cache-Control và ETag cho tài nguyên ít thay đổi như thế nào để giảm tải mà không phục vụ nhầm dữ liệu riêng tư?
Khi trang đăng nhập chuyển hướng sau POST và người dùng bấm refresh tạo lệnh gửi lại form, bạn sẽ áp dụng quy trình điều hướng sau lưu dữ liệu như thế nào?
Một before_request callback kiểm tra quyền truy cập và có thể trả response sớm, bạn sẽ giải thích tác động của nó lên view, after_request và luồng xử lý lỗi như thế nào?
Bạn sẽ tổ chức error handler cho 400, 404, 500 như thế nào để API trả JSON nhất quán còn trình duyệt nhận trang lỗi HTML dễ đọc?
Trong template Jinja có biến do người dùng nhập, bạn sẽ giải thích cơ chế autoescape và đánh giá rủi ro khi ứng dụng đánh dấu chuỗi đó là safe như thế nào?
Một danh sách bình luận cho phép nội dung có ký tự HTML nhưng không cho thực thi script, bạn sẽ phân biệt escape để hiển thị văn bản với làm sạch HTML có chủ đích ra sao?
Bạn sẽ tổ chức template inheritance bằng base layout và block như thế nào để các trang chi tiết dùng chung navigation nhưng vẫn tùy biến phần nội dung?
Khi một khối Jinja dùng lại ở nhiều trang với tham số hiển thị khác nhau, bạn sẽ cân nhắc macro và include dựa trên độ phức tạp và khả năng bảo trì như thế nào?
Một template cần tạo liên kết tới endpoint thuộc blueprint với route parameter, bạn sẽ dùng url_for và kiểm tra thay đổi tên endpoint tác động tới giao diện ra sao?
Bạn sẽ thiết kế context processor cung cấp biến hiển thị dùng chung như tên ứng dụng như thế nào mà không thực hiện truy vấn tốn kém ở mọi lần render?
Một vòng lặp Jinja truy cập quan hệ ORM trên từng hàng và trang danh sách chậm khi dữ liệu lớn, bạn sẽ xác định truy vấn phát sinh từ template và tối ưu ở lớp dữ liệu ra sao?
Khi lỗi xảy ra trong quá trình render template, bạn sẽ thu thập thông tin để phân biệt thiếu biến, lỗi filter và lỗi nghiệp vụ mà không lộ bí mật ra client như thế nào?
Bạn sẽ thiết kế giao diện form với phản hồi validation trên server và giữ dữ liệu người dùng đã nhập ra sao để việc sửa lỗi không bắt họ nhập lại tất cả trường?
Khi một hàm helper truy cập current_app.config ngoài request và báo thiếu application context, bạn sẽ truy vết nơi gọi và cung cấp context đúng phạm vi như thế nào?
Bạn sẽ giải thích sự khác biệt giữa application context và request context của Flask khi một tác vụ nền cần cấu hình app nhưng không có HTTP request như thế nào?
Một lệnh CLI tạo báo cáo cần kết nối từ extension gắn với app, bạn sẽ lựa chọn cách tạo application context để code tái sử dụng chạy an toàn ra sao?
Khi một service giữ tham chiếu tới request để dùng trong luồng chạy nền sau khi response đã gửi, bạn sẽ xác định vấn đề vòng đời và truyền dữ liệu cần thiết như thế nào?
Bạn sẽ sử dụng g để lưu tài nguyên theo request ra sao và vì sao không nên coi g là kho lưu trạng thái phiên tồn tại qua nhiều yêu cầu?
Một kết nối database được mở ở đầu request nhưng không đóng khi view ném exception, bạn sẽ thiết kế teardown callback để giải phóng tài nguyên theo tình huống này ra sao?
Khi test gọi thẳng một hàm phụ thuộc request.args mà chưa tạo request context, bạn sẽ tổ chức fixture hoặc thay đổi ranh giới dependency để test đúng như thế nào?
Một callback teardown nhận thông tin exception khác kỳ vọng khi lỗi đã được error handler xử lý, bạn sẽ kiểm tra luồng exception và vị trí log phù hợp ra sao?
Ứng dụng đặt trạng thái người dùng hiện tại trong biến module toàn cục rồi chạy nhiều worker, bạn sẽ phân tích rủi ro rò dữ liệu giữa yêu cầu và lựa chọn lưu trạng thái đúng như thế nào?
Bạn sẽ phân biệt dữ liệu session Flask mặc định trong cookie với dữ liệu bảo mật cần giữ trên server theo những tiêu chí nào về khả năng đọc, sửa và thu hồi?
Một nhóm cho rằng cookie session mặc định của Flask được mã hóa nên có thể lưu mật khẩu trong đó, bạn sẽ đánh giá giả định này và thiết kế lại dữ liệu phiên như thế nào?
Nếu SECRET_KEY bị lộ hoặc phải xoay khóa khi hệ thống đang phục vụ người dùng, bạn sẽ lên kế hoạch ảnh hưởng đến session và các dữ liệu ký số ra sao?
Bạn sẽ thiết lập các thuộc tính Secure, HttpOnly và SameSite cho cookie phiên như thế nào dựa trên HTTPS, cách đăng nhập và yêu cầu nhúng từ website khác?
Khi người dùng bị mất trạng thái phiên chỉ trên một số trình duyệt sau khi chuyển domain, bạn sẽ kiểm tra cookie domain, path, SameSite và cấu hình proxy ra sao?
Một ứng dụng dùng flash message sau khi redirect, nhưng thông báo biến mất hoặc được hiển thị lặp khi nhiều tab cùng chạy, bạn sẽ phân tích vòng đời dữ liệu flash ra sao?
Bạn sẽ thiết kế bảo vệ CSRF cho biểu mẫu thay đổi dữ liệu có xác thực bằng cookie như thế nào, đặc biệt khi cùng hệ thống còn có API cho ứng dụng di động?
Một endpoint đăng nhập nhận tham số next từ URL rồi redirect tùy ý sau xác thực, bạn sẽ xác thực đích chuyển hướng để tránh open redirect như thế nào?
Khi lưu mật khẩu người dùng, bạn sẽ tổ chức hàm băm có salt, kiểm tra mật khẩu và nâng cấp tham số băm mà không lưu hoặc ghi log mật khẩu thô ra sao?
Bạn sẽ đặt kiểm tra authorization ở đâu để một người dùng chỉ xem được đơn hàng của mình ngay cả khi họ sửa id trong URL của route?
Một blueprint quản trị yêu cầu đăng nhập nhưng một route mới bị quên decorator, bạn sẽ thiết kế kiểm tra quyền và test bao phủ các endpoint như thế nào?
Một API Flask phục vụ frontend khác origin và bị chặn bởi trình duyệt, bạn sẽ phân tích preflight CORS, origin được phép và header credential ra sao?
Nếu API phản hồi Access-Control-Allow-Origin quá rộng và cho gửi cookie, bạn sẽ kiểm tra hệ quả bảo mật và thiết lập chính sách CORS theo từng môi trường như thế nào?
Một trang đăng nhập bị gửi hàng nghìn request thử mật khẩu mỗi phút, bạn sẽ phối hợp giới hạn tốc độ theo IP và tài khoản với logging và phản hồi cho người dùng ra sao?
Khi ứng dụng nằm sau reverse proxy HTTPS nhưng Flask dựng liên kết http, bạn sẽ kiểm tra header proxy được tin cậy và quy tắc lấy scheme, host như thế nào?
Một endpoint tìm kiếm truyền chuỗi người dùng vào câu SQL tự ghép, bạn sẽ đánh giá nguy cơ SQL injection và giới hạn trách nhiệm giữa route và tầng dữ liệu như thế nào?
Một response chứa dữ liệu cá nhân được cache bởi browser hoặc proxy sau logout, bạn sẽ xác định header cache và phạm vi cache phù hợp để giảm nguy cơ lộ dữ liệu ra sao?
Ứng dụng gửi link đặt lại mật khẩu qua email, bạn sẽ thiết kế token giới hạn thời gian, kiểm tra một lần và xử lý khi người dùng yêu cầu nhiều link liên tiếp như thế nào?
Một dịch vụ xử lý webhook nhận payload và chữ ký từ hệ thống thanh toán, bạn sẽ xác minh chữ ký trên nội dung gốc, thời điểm và tính lặp lại trước khi cập nhật dữ liệu như thế nào?
Bạn sẽ tích hợp SQLAlchemy với Flask application factory như thế nào để mỗi môi trường có kết nối riêng và model không phụ thuộc vào một app toàn cục?
Một view truy vấn database rồi giữ object ORM sau khi request kết thúc và gặp lỗi khi truy cập quan hệ lười, bạn sẽ phân tích session lifetime và chiến lược tải dữ liệu ra sao?
Khi ứng dụng Flask chạy nhiều request đồng thời, bạn sẽ tổ chức database session và transaction scope như thế nào để tránh dùng chung trạng thái ghi giữa các yêu cầu?
Một route chuyển tiền cập nhật hai bản ghi và có thể phát sinh lỗi giữa hai câu lệnh, bạn sẽ thiết kế transaction và xử lý rollback để dữ liệu không bị lệch như thế nào?
Ứng dụng có N+1 query khi render trang danh sách gồm tên khách hàng và sản phẩm, bạn sẽ dùng công cụ đo SQL và lựa chọn cách tải quan hệ ra sao?
Khi thêm trường bắt buộc vào bảng lớn mà ứng dụng đang phục vụ request, bạn sẽ xây dựng migration dữ liệu và rollout schema tương thích theo các bước nào?
Một migration database triển khai thất bại sau khi một phần máy chủ đã chạy code mới, bạn sẽ đánh giá khả năng phục hồi và duy trì tương thích trong giai đoạn chuyển đổi ra sao?
Bạn sẽ tách chức năng migration schema khỏi lúc khởi tạo WSGI worker như thế nào để không có nhiều worker cùng thực thi thay đổi database?
Khi dùng Flask-Login trong nhiều blueprint, bạn sẽ xác định user loader, phạm vi đăng nhập và xử lý unauthorized phù hợp cho HTML và API ra sao?
Một endpoint dùng extension cache nhưng kết quả lại chứa tên khách hàng của user trước, bạn sẽ phân tích cache key, scope cá nhân và cơ chế vô hiệu hóa cache như thế nào?
Bạn sẽ tổ chức caching cho một kết quả truy vấn có phân trang và bộ lọc như thế nào để key phản ánh đầy đủ tham số mà không lưu nhầm dữ liệu nhạy cảm?
Một tác vụ gửi email chậm làm route trả response sau nhiều giây, bạn sẽ lựa chọn cơ chế đưa tác vụ ra worker nền và xử lý thất bại của job như thế nào?
Khi một extension cần kết nối Redis nhưng Redis tạm mất lúc khởi tạo ứng dụng, bạn sẽ thiết kế timeout, kiểm tra sẵn sàng và phương án suy giảm chức năng ra sao?
Bạn sẽ xây dựng fixture tạo Flask app ở chế độ TESTING cùng database tạm như thế nào để các test không tác động vào dữ liệu của môi trường thật?
Trong test client, bạn sẽ mô phỏng một POST có JSON body và kiểm tra status, header, response schema như thế nào để phát hiện lỗi hợp đồng API?
Một route thực hiện redirect sau khi submit form; bạn sẽ kiểm thử chuỗi phản hồi và hành vi follow_redirects ra sao để không bỏ qua status trung gian?
Bạn sẽ dùng test client và session_transaction để mô phỏng trạng thái đăng nhập trong test như thế nào mà không phụ thuộc vào quy trình đăng nhập giao diện thật?
Khi một test gửi cookie hợp lệ nhưng route không nhận được session, bạn sẽ kiểm tra SECRET_KEY, domain cookie và cách quản lý session của client như thế nào?
Một route phụ thuộc external HTTP API và test chậm hoặc chập chờn khi mạng không ổn định, bạn sẽ thiết kế mock ở tầng service để kiểm tra từng nhánh ra sao?
Bạn sẽ kiểm thử ứng dụng factory với các cấu hình khác nhau theo tham số test như thế nào để bảo đảm blueprint và extension được đăng ký đúng cho từng biến thể?
Khi một endpoint xử lý form upload file, bạn sẽ viết test client gửi multipart và kiểm tra tên tệp nguy hiểm, vượt giới hạn kích thước, nội dung không hợp lệ ra sao?
Một ứng dụng dùng CSRF token cho form nhưng test client luôn nhận 400 khi POST, bạn sẽ quyết định cách tạo token hợp lệ trong test thay vì tắt hẳn cơ chế bảo vệ ra sao?
Bạn sẽ thiết kế test cho before_request callback kiểm tra quyền như thế nào để bao phủ cả yêu cầu hợp lệ, bị từ chối và redirect chưa xác thực?
Một lỗi 500 chỉ xuất hiện khi test chạy cùng cả suite mà không xuất hiện khi chạy riêng lẻ, bạn sẽ tìm dấu hiệu tài nguyên, context hoặc trạng thái toàn cục bị rò giữa test ra sao?
Bạn sẽ kiểm thử error handler trả HTML hay JSON theo loại request như thế nào mà vẫn xác minh thông tin nội bộ không bị rò vào body phản hồi?
Một endpoint gửi email qua callback sau khi transaction commit, bạn sẽ kiểm thử điều kiện không gửi khi rollback và chỉ gửi một lần khi commit thành công ra sao?
Khi response có thời gian tăng đột biến dưới tải, bạn sẽ thiết kế phép đo tách thời gian view, truy vấn SQL, template render và dịch vụ bên ngoài như thế nào?
Một tính năng yêu cầu đảm bảo không ghi trùng khi client gửi lại POST sau timeout, bạn sẽ xây dựng test đồng thời và xác minh tính idempotent ở tầng dữ liệu ra sao?
Bạn sẽ giải thích vì sao Flask development server không phải lựa chọn để phục vụ traffic production và xác định vai trò của WSGI server trong hệ thống như thế nào?
Khi triển khai một ứng dụng dùng application factory với Gunicorn hoặc máy chủ WSGI tương đương, bạn sẽ cấu hình điểm khởi tạo app để worker nạp đúng instance như thế nào?
Một ứng dụng hoạt động khi chạy một worker nhưng mất dữ liệu giỏ hàng khi tăng số worker, bạn sẽ phân tích trạng thái lưu trong bộ nhớ tiến trình và thay đổi kiến trúc ra sao?
Bạn sẽ chọn số WSGI worker, thread và timeout dựa trên loại tải CPU, thao tác chờ I/O và giới hạn RAM của dịch vụ như thế nào?
Một endpoint tạo báo cáo mất vài phút và thường vượt timeout của WSGI worker, bạn sẽ thiết kế API khởi tạo job nền, theo dõi tiến độ và lấy kết quả ra sao?
Khi một view Flask dùng async def để gọi nhiều API, bạn sẽ đánh giá giới hạn của môi trường WSGI và cách xử lý công việc bất đồng bộ kéo dài như thế nào?
Một tính năng cần giữ kết nối WebSocket hai chiều liên tục, bạn sẽ đánh giá sự phù hợp của Flask WSGI và các lựa chọn giao thức hoặc dịch vụ bổ sung như thế nào?
Khi reverse proxy xử lý HTTPS nhưng ứng dụng Flask tự dựng liên kết tuyệt đối sai scheme hoặc host, bạn sẽ xác định header proxy đáng tin cậy và cấu hình như thế nào?
Một bản triển khai dùng nhiều proxy nối tiếp nhau, bạn sẽ xác định số hop được tin cậy khi xử lý địa chỉ IP client để không chấp nhận header giả mạo như thế nào?
Ứng dụng phục vụ tệp CSS và JavaScript qua Python khiến response động chậm khi lưu lượng tăng, bạn sẽ phân chia việc phục vụ static asset giữa WSGI, web server và CDN ra sao?
Khi người dùng nhận trang HTML mới nhưng tệp JavaScript cũ vẫn nằm trong cache sau deploy, bạn sẽ thiết kế tên file versioned và header cache như thế nào?
Một route streaming response giữ kết nối dài khiến toàn bộ worker bận ở tải cao, bạn sẽ đánh giá mô hình concurrency, backpressure và phương án kiến trúc như thế nào?
Hai bản phát hành chạy song song khi rolling deployment nhưng dùng cấu trúc session khác nhau, bạn sẽ kiểm tra tương thích dữ liệu phiên và trải nghiệm đăng nhập như thế nào?
Bạn sẽ thiết kế endpoint liveness và readiness như thế nào để không đánh dấu pod sẵn sàng khi database chưa truy cập được nhưng cũng tránh restart vô hạn vì lỗi dịch vụ phụ?
Một ứng dụng có nhiều instance và dùng rate limit chỉ lưu trong RAM từng instance, bạn sẽ đánh giá khả năng vượt giới hạn và chọn nơi lưu bộ đếm như thế nào?
Khi máy chủ WSGI được yêu cầu dừng trong lúc xử lý request, bạn sẽ tổ chức graceful shutdown, giới hạn thời gian hoàn tất và dọn kết nối database ra sao?
Một service Flask sử dụng logging dạng text nhưng không thể ghép sự kiện qua reverse proxy, route và worker nền, bạn sẽ xây dựng correlation ID và log có cấu trúc như thế nào?
Khi xử lý exception trên production, bạn sẽ ghi đủ stack trace để điều tra mà không đưa token, cookie hoặc thông tin khách hàng vào log và hệ thống theo dõi lỗi ra sao?
Bạn sẽ xác định các chỉ số request rate, tỷ lệ lỗi, phân vị latency và mức bão hòa worker như thế nào để cảnh báo sớm khi chất lượng phục vụ giảm?
Dashboard vận hành báo HTTP 502 từ reverse proxy nhưng Flask không có log request tương ứng, bạn sẽ lần theo đường đi mạng, worker health và timeout để xác định nguyên nhân ra sao?
Khi phần lớn request chậm sau một lần deploy dù số lượng kết nối không đổi, bạn sẽ phối hợp profiling code, SQL plan và đo thời gian gọi dịch vụ ngoài như thế nào?
Một tiến trình Flask có bộ nhớ tăng đều qua nhiều giờ, bạn sẽ phân biệt cache hữu hạn, tài nguyên chưa giải phóng và tham chiếu giữ ngoài request context như thế nào?
Trong lần triển khai xanh–lục, code mới cần cột database vừa thêm trong khi code cũ còn chạy, bạn sẽ tổ chức kiểm tra tương thích và thứ tự rollout để có thể rollback ra sao?
Khi thay SECRET_KEY trên một số instance trước instance còn lại, bạn sẽ dự đoán tác động tới cookie session giữa các request và xây dựng kế hoạch xoay khóa như thế nào?
Một hệ thống Flask cần phục vụ nhiều tenant dùng chung database, bạn sẽ bảo đảm mỗi truy vấn tuân thủ tenant hiện tại mà không tin vào tenant id do client tùy ý gửi như thế nào?
Bạn sẽ thiết kế kịch bản load test với các luồng đọc, ghi và upload tương ứng traffic thực tế như thế nào để không đưa ra kết luận sai từ chỉ một endpoint đơn giản?
Khi endpoint sức khỏe trả 200 nhưng người dùng không thể đăng nhập do Redis hoặc hệ xác thực lỗi, bạn sẽ phân biệt kiểm tra sống, sẵn sàng và giám sát chức năng tổng hợp như thế nào?
Một đợt phát hành có lỗi nghiêm trọng trên production nhưng database đã được migration, bạn sẽ lập quy trình dừng rollout, giảm tác động, phục hồi tương thích và xác minh dịch vụ trở lại ra sao?
