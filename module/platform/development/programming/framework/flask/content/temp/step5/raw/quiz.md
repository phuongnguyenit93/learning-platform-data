Vì sao cấu trúc application factory hữu ích khi một dự án Flask cần các cấu hình chạy khác nhau?
A. Có thể tự đổi cấu hình của app ở giữa mọi request đang xử lý.
B. Có thể dùng một đối tượng app toàn cục cho mọi tiến trình máy chủ.
C. Có thể bỏ bước đăng ký blueprint khi chuyển môi trường chạy.
D. Tạo nhiều app độc lập qua factory với cấu hình tương ứng.
Đáp án đúng: D

Khi test Flask cần một database riêng, cách tổ chức factory nào phù hợp nhất?
A. Đổi cấu hình production sau khi mỗi request đã được xử lý.
B. Truyền cấu hình test cho create_app lúc khởi tạo.
C. Tạo một endpoint cấu hình để test gọi trước khi chạy.
D. Cho test sửa biến toàn cục trong service sau mọi lần nhập.
Đáp án đúng: B

Một extension có thể được dùng trong nhiều instance Flask; cách khởi tạo nào hỗ trợ factory?
A. Tạo một app mới trong constructor của extension mỗi khi import.
B. Đăng ký extension bằng decorator route cho từng endpoint.
C. Tạo extension rồi gọi init_app trên mỗi app cần dùng.
D. Chỉ tạo extension sau request đầu tiên qua g trong ứng dụng.
Đáp án đúng: C

Một dự án chia route quản trị và route khách hàng thành hai phần; cấu trúc nào phù hợp?
A. Tạo hai request context cố định rồi chia route theo context.
B. Tạo hai Flask app trong một request để điều phối từng route.
C. Đăng ký hai WSGI server ngay bên trong một hàm view.
D. Tách Blueprint rồi đăng ký với app khi khởi tạo.
Đáp án đúng: D

Khi đăng ký blueprint với url_prefix='/admin', route '/users' của nó thường có URL nào?
A. Route luôn giữ /users vì url_prefix chỉ ảnh hưởng endpoint.
B. Route được gắn dưới /users/admin theo thứ tự route và prefix.
C. Route chỉ hoạt động nếu view tự ghép prefix vào tên hàm.
D. URL hiệu lực là /admin/users sau khi đăng ký blueprint.
Đáp án đúng: D

Hai blueprint cùng có view tên index; khi gọi url_for phải phân biệt chúng theo cách nào?
A. Dùng URL cố định được ghi trong template của từng blueprint.
B. Dùng endpoint đầy đủ như admin.index trong url_for.
C. Dùng tên hàm index không kèm blueprint cho mọi trường hợp.
D. Dùng tên file Python thay cho tên endpoint khi tạo liên kết.
Đáp án đúng: B

Một view đã đặt tên endpoint rõ ràng; url_for có vai trò gì trong template Flask?
A. Tạo đối tượng Response hoàn chỉnh từ một hàm view bất kỳ.
B. Tạo request context mới mỗi khi người dùng bấm liên kết.
C. Sinh đường dẫn từ endpoint và các tham số định tuyến.
D. Tạo một route POST mới từ tên endpoint trong blueprint.
Đáp án đúng: C

Khi module view import app toàn cục rồi app import ngược lại module view, giải pháp nào phù hợp?
A. Đưa mọi route vào constructor của một đối tượng request.
B. Tách factory khỏi nơi định nghĩa và đăng ký blueprint.
C. Tạo ứng dụng trong mỗi view trước khi xử lý dữ liệu.
D. Dùng g để lưu module Python và import lại lúc runtime.
Đáp án đúng: B

Cần đăng ký cùng blueprint dưới một URL prefix được cấu hình; nên quyết định prefix ở đâu?
A. Gán url_prefix trong mỗi request để đổi URL theo phiên.
B. Thay tên route decorator bằng một chuỗi biến môi trường.
C. Gán url_prefix vào đối tượng g trước khi route được gọi.
D. Truyền url_prefix vào lúc app đăng ký blueprint phù hợp.
Đáp án đúng: D

Một dự án cần thiết lập khóa ký cookie trên từng môi trường; dữ liệu cấu hình nên đến từ đâu?
A. Nạp khóa từ nguồn bí mật lúc khởi tạo ứng dụng.
B. Giá trị cố định được ghi cùng source code để dễ deploy.
C. Biến query string do trình duyệt truyền trong mỗi request.
D. Giá trị session của người dùng đầu tiên mở ứng dụng.
Đáp án đúng: A

Một ứng dụng Flask cần thay cấu hình test lúc tạo app; API nào phù hợp để nạp một mapping cấu hình?
A. Dùng request.args.from_mapping để ghi đè config của app.
B. Dùng app.config.from_mapping với các giá trị dành cho test.
C. Dùng g.from_mapping rồi tái sử dụng sau nhiều request.
D. Dùng Blueprint.config.from_mapping trước lúc đăng ký view.
Đáp án đúng: B

Trong một service đang chạy dưới application context, cách truy cập app hiện tại phù hợp là gì?
A. Dùng request.app để luôn lấy cấu hình dù không có request.
B. Dùng g.app làm registry tự động của mọi Flask application.
C. Dùng session.app để tìm đúng instance trong factory.
D. Dùng current_app để đọc cấu hình của ứng dụng đang hoạt động.
Đáp án đúng: D

Một hàm cần tạm giữ connection trong suốt request; nên dùng biến nào theo scope Flask?
A. Dùng biến module toàn cục dùng lại qua tất cả worker.
B. Dùng session cho đối tượng connection chưa thể serialize.
C. Dùng g cho dữ liệu gắn với application context hiện tại.
D. Dùng app.config cho connection thay đổi theo mỗi request.
Đáp án đúng: C

Trong view Flask, request là loại đối tượng gì về mặt truy cập context?
A. Local proxy tới đối tượng request của ngữ cảnh hiện tại.
B. Một request singleton được dùng chung giữa mọi luồng worker.
C. Một đối tượng tạo từ cấu hình app khi module được import.
D. Một tham số cần chuyển thủ công vào mọi hàm view Flask.
Đáp án đúng: A

Một tác vụ CLI cần truy cập current_app và extension nhưng không xử lý HTTP; phải làm gì?
A. Đẩy app.test_request_context() bắt buộc cho mọi lệnh CLI.
B. Dùng session trước rồi mới tạo app nếu thiếu request.
C. Thay current_app bằng request để đọc config khi chạy CLI.
D. Dùng app.app_context() quanh đoạn mã truy cập app.
Đáp án đúng: D

Trong unit test cần mô phỏng request cụ thể mà không gọi qua WSGI; API nào phù hợp?
A. Dùng app.test_client chỉ để tạo request proxy mà không gửi.
B. Dùng app.app_context để có query string của HTTP request.
C. Dùng app.test_request_context để tạo request giả lập.
D. Dùng url_for để tự sinh request context từ endpoint.
Đáp án đúng: C

Khi một hàm chạy ngoài request context đọc request.path, kết quả hợp lý là gì?
A. Nó trả đường dẫn route được đăng ký đầu tiên của ứng dụng.
B. Nó trả request.path gần nhất từng được một worker xử lý.
C. Lỗi vì không có request hiện hành để local proxy tham chiếu.
D. Nó tự mở test request context và tạo một đường dẫn giả.
Đáp án đúng: C

Một endpoint GET /items lọc theo query string ?page=2; nơi đọc page phù hợp là gì?
A. Dùng request.args để đọc tham số truy vấn từ URL.
B. Dùng request.form để đọc tham số truy vấn từ URL.
C. Dùng request.files để đọc tham số truy vấn từ URL.
D. Dùng request.cookies để đọc tham số truy vấn từ URL.
Đáp án đúng: A

Form HTML gửi application/x-www-form-urlencoded; nơi lấy trường email phù hợp là gì?
A. Dùng request.args để truy cập giá trị email của form.
B. Dùng request.files để truy cập giá trị email của form.
C. Dùng request.form để truy cập giá trị email của form.
D. Dùng request.headers để truy cập giá trị email của form.
Đáp án đúng: C

Client gửi JSON hợp lệ với kiểu nội dung phù hợp; cách đọc payload trong view là gì?
A. Dùng request.get_json() để phân tích body JSON đã gửi.
B. Dùng request.form để phân tích body JSON đã gửi.
C. Dùng request.args để phân tích body JSON đã gửi.
D. Dùng request.cookies để phân tích body JSON đã gửi.
Đáp án đúng: A

Một API nhận multipart/form-data gồm ảnh và chú thích; dùng thuộc tính nào để đọc tệp tải lên?
A. Dùng request.args để lấy đối tượng tệp được gửi lên.
B. Dùng request.files để lấy đối tượng tệp được gửi lên.
C. Dùng request.cookies để lấy đối tượng tệp được gửi lên.
D. Dùng request.endpoint để lấy đối tượng tệp được gửi lên.
Đáp án đúng: B

Route khai báo '/products/<int:item_id>'; khi client gọi '/products/abc', điều gì thường xảy ra?
A. Không khớp converter int nên thường trả HTTP 404.
B. Flask truyền chuỗi abc cho item_id rồi view tự chuyển đổi.
C. Flask chuyển abc thành số 0 rồi tiếp tục chạy hàm view.
D. Flask tự coi abc là tên endpoint trong blueprint hiện tại.
Đáp án đúng: A

Một route chỉ khai báo methods=['POST']; client gọi GET vào đúng URL sẽ thường nhận gì?
A. Phản hồi 405 vì HTTP method không được endpoint cho phép.
B. Phản hồi 404 vì URL POST không tồn tại với mọi phương thức.
C. Phản hồi 200 vì Flask tự thêm GET cho mọi route POST.
D. Phản hồi 401 vì method GET không có cấu hình xác thực.
Đáp án đúng: A

Một route cần nhận phần đường dẫn chứa dấu gạch chéo, ví dụ docs/a/b; converter nào phù hợp?
A. Dùng <int:subpath> để nhận phần đường dẫn có dấu slash.
B. Dùng <float:subpath> để nhận phần đường dẫn có dấu slash.
C. Dùng <path:subpath> để nhận phần đường dẫn có dấu slash.
D. Dùng <uuid:subpath> để nhận phần đường dẫn có dấu slash.
Đáp án đúng: C

Một endpoint xử lý cập nhật bằng POST, muốn tránh mở lại trang POST khi reload; lựa chọn nào phù hợp?
A. Trả trực tiếp HTML từ POST rồi lưu nó vào app.config.
B. Redirect từ POST sang GET theo mẫu Post/Redirect/Get.
C. Chuyển POST thành GET sau khi đọc request.files từ body.
D. Đẩy một app context mới để browser tự đổi URL và method.
Đáp án đúng: B

Một template cần liên kết tuyệt đối gồm scheme và host; tham số url_for nào hỗ trợ?
A. Dùng _scheme=False khi tạo URL với url_for trong context.
B. Dùng _method=True khi tạo URL với url_for trong context.
C. Dùng _anchor=False khi tạo URL với url_for trong context.
D. Dùng _external=True khi tạo URL với url_for trong context.
Đáp án đúng: D

Một view gọi abort(404) khi không tìm được tài nguyên; việc này tạo ra điều gì?
A. Phát sinh HTTPException để Flask xử lý như lỗi HTTP 404.
B. Chấm dứt toàn bộ tiến trình WSGI khi gặp dữ liệu không có.
C. Chuyển request sang một phương thức GET khác đã đăng ký.
D. Trả đối tượng None để Flask tự chuyển thành phản hồi 204.
Đáp án đúng: A

Muốn thống nhất trang lỗi 404, bạn nên dùng khả năng nào của Flask?
A. Đăng ký after_request để đổi mọi phản hồi thành 404.
B. Đăng ký error handler cho 404 và trả đúng status code.
C. Đăng ký template filter tên 404 ở mọi route hiện có.
D. Đăng ký context processor để bắt exception từ view.
Đáp án đúng: B

Một view trả về ('created', 201); Flask thường diễn giải giá trị này thế nào?
A. Body là tuple được chuyển nguyên văn thành một JSON array.
B. Mã trạng thái luôn là 200 vì giá trị body là chuỗi.
C. Flask coi 201 là tên endpoint và gọi một view mới.
D. Body là 'created' và mã trạng thái HTTP là 201.
Đáp án đúng: D

Một API cần trả cấu trúc dict dưới dạng JSON; cách làm trực tiếp trong Flask là gì?
A. Trả render_template(data) với response có kiểu JSON.
B. Trả jsonify(data) với response có kiểu nội dung JSON.
C. Trả redirect(data) với response có kiểu nội dung JSON.
D. Trả abort(data) với response có kiểu nội dung JSON.
Đáp án đúng: B

Một view cần chỉnh header Cache-Control sau khi tạo nội dung; công cụ nào phù hợp?
A. Dùng request.headers để ghi header cho response hiện tại.
B. Dùng current_app.config để ghi header vào mọi response.
C. Dùng url_for để ghi Cache-Control lúc tạo đường dẫn.
D. Dùng make_response rồi gán header trên đối tượng Response.
Đáp án đúng: D

Một endpoint stream dữ liệu qua generator và vẫn cần đọc request khi iterate; cần lưu ý gì?
A. Dùng teardown_request để tạo lại request sau khi generator chạy.
B. Dùng request.form làm bộ đệm của dữ liệu trả về từng phần.
C. Dùng stream_with_context khi generator còn đọc request.
D. Dùng session để giữ con trỏ generator qua các HTTP request.
Đáp án đúng: C

Một hàm before_request trả hẳn một Response khi người dùng bị chặn; điều gì xảy ra?
A. Flask chạy view trước rồi ghi đè response theo thứ tự.
B. Flask chỉ bỏ qua after_request nhưng vẫn chạy view.
C. Flask bỏ qua view của endpoint và dùng response được trả.
D. Flask biến Response trả về thành config mới của app.
Đáp án đúng: C

Một after_request handler cần thêm header vào phản hồi; hợp đồng quan trọng nào?
A. Nhận request rồi trả request để Flask chạy endpoint mới.
B. Nhận blueprint rồi trả blueprint để app cập nhật URL.
C. Nhận g rồi trả g để request context được kéo dài.
D. Nhận response rồi trả về response để pipeline tiếp tục.
Đáp án đúng: D

Một request dùng connection giữ trong g; thời điểm cleanup nào phù hợp?
A. Đăng ký context_processor để đóng connection trước khi render.
B. Đăng ký route decorator để đóng connection lúc import module.
C. Đăng ký teardown_appcontext để đóng connection khi context hết.
D. Đăng ký template_filter để đóng connection khi gọi url_for.
Đáp án đúng: C

Một view phát sinh lỗi không được xử lý; error handler chung không nên làm gì?
A. Không ghi log có trace ID khi có một exception không dự kiến.
B. Không che lỗi lập trình bằng cách coi mọi exception là lỗi 400.
C. Không trả status 500 trong trường hợp lỗi máy chủ phát sinh.
D. Không phân biệt lỗi người dùng với lỗi triển khai hệ thống.
Đáp án đúng: B

Một Jinja template hiển thị tên người dùng chứa ký tự HTML; điều gì bảo vệ ngữ cảnh HTML thông thường?
A. Session signing tự động escape mọi nội dung hiển thị lên HTML.
B. URL routing tự động chuyển mọi dữ liệu người dùng thành text.
C. Autoescape nội dung biến khi render template HTML.
D. Blueprint registration tự escape mọi chuỗi truyền vào template.
Đáp án đúng: C

Một template sử dụng biến từ người dùng và gắn bộ lọc |safe; rủi ro chính là gì?
A. Nội dung có thể bỏ qua escaping và tạo lỗ hổng XSS.
B. Nội dung bị vô hiệu hóa cache và gây thêm nhiều truy vấn.
C. Nội dung tự động bị mã hóa thành cookie ở response.
D. Nội dung có thể làm thay đổi tên endpoint đang đăng ký.
Đáp án đúng: A

Template base định nghĩa block content; template con muốn dùng bố cục chung phải làm gì?
A. Khai báo include để thay mọi block của template gốc ngay lập tức.
B. Dùng extends và override block từ template gốc.
C. Khai báo url_for để tự ghép các block của hai template.
D. Khai báo g để chia sẻ các block mà không cần template gốc.
Đáp án đúng: B

Một vùng HTML lặp lại ở nhiều template nhưng không cần layout kế thừa; tính năng Jinja nào phù hợp?
A. Dùng include để chèn một template con có thể dùng lại.
B. Dùng extends để chạy một view khác ngay trong template.
C. Dùng abort để chọn template con theo tên file được nhập.
D. Dùng redirect để dựng nội dung template không qua HTTP.
Đáp án đúng: A

Một template phải liên kết đến file CSS trong static folder; cách tạo URL nào vững khi có prefix?
A. Dùng url_for('css/site.css') để Flask tự tạo static endpoint.
B. Dùng request.static_url('css/site.css') để định tuyến file.
C. Dùng url_for('static', filename='css/site.css') trong template.
D. Dùng current_app.static_url_for('css/site.css') trong template.
Đáp án đúng: C

Một ứng dụng render_template_string từ chuỗi template do người lạ gửi; nguy cơ nào đặc biệt?
A. Có nguy cơ SSTI khi chuỗi do client gửi được biên dịch như Jinja.
B. Có thể làm browser mất cookie HttpOnly dù chuỗi không hiển thị.
C. Có thể khiến Flask tự đăng ký blueprint mới theo nội dung chuỗi.
D. Có thể khiến Werkzeug bỏ qua toàn bộ URL converter đã cấu hình.
Đáp án đúng: A

Một hàm render_template cần đưa title và user vào view; nên thực hiện thế nào?
A. Truyền title và user dưới dạng biến ngữ cảnh của template.
B. Ghi title và user vào current_app.config cho từng lần render.
C. Đăng ký route mới có tên title và user trước khi render.
D. Ghi title và user thành global Jinja biến đổi qua request.
Đáp án đúng: A

Mặc định Flask lưu session phía client theo cơ chế nào?
A. Cookie được mã hóa bí mật để trình duyệt không thể đọc nội dung.
B. Cookie được ký để phát hiện sửa đổi, không tự mã hóa nội dung.
C. Dữ liệu session được lưu trong RAM chung của mọi worker WSGI.
D. Dữ liệu session được lưu trong database mà không cần extension.
Đáp án đúng: B

Một ứng dụng đặt SECRET_KEY yếu và cố định trong source; hậu quả đáng lo nhất là gì?
A. Kẻ biết khóa có thể đọc trực tiếp mọi password đã băm trong DB.
B. Kẻ biết khóa có thể bắt Flask tự bật debug ở production.
C. Kẻ biết khóa có thể đổi một URL prefix của blueprint.
D. Kẻ biết khóa có thể làm giả giá trị session cookie được ký.
Đáp án đúng: D

Một view gọi flash('Đã lưu') rồi redirect; template đích lấy thông báo bằng gì?
A. Dùng request.args.get('flash') để đọc nội dung được flash.
B. Dùng current_app.config['flash'] để đọc thông báo vừa đặt.
C. Dùng g.flash để giữ thông báo qua các request khác nhau.
D. Dùng get_flashed_messages để đọc thông báo của request tiếp.
Đáp án đúng: D

Một ứng dụng lưu is_admin=True trong session cookie được ký; điều gì vẫn phải kiểm tra ở server?
A. Tin cậy trường is_admin mà không xét việc tài khoản đã bị khóa.
B. Bỏ qua kiểm tra quyền vì trình duyệt đã gửi cookie được ký.
C. Kiểm tra phân quyền hiện tại bằng dữ liệu tin cậy phía server.
D. Dùng biến g toàn cục thay cho dữ liệu phân quyền ở backend.
Đáp án đúng: C

Muốn giảm khả năng JavaScript đọc session cookie trong trình duyệt, nên cấu hình thuộc tính nào?
A. Đặt SESSION_COOKIE_SECURE để JavaScript không đọc cookie.
B. Đặt SESSION_COOKIE_HTTPONLY phù hợp cho cookie phiên.
C. Đặt SESSION_COOKIE_SAMESITE để mã hóa dữ liệu cookie.
D. Đặt SESSION_REFRESH_EACH_REQUEST để cookie không thể đọc.
Đáp án đúng: B

Một ứng dụng dùng HTML form thay đổi dữ liệu; Flask nguyên bản có tự bảo vệ CSRF cho mọi POST không?
A. Có, việc đăng ký route POST tự tạo và kiểm tra token CSRF.
B. Có, cookie được ký giúp tự động chặn mọi POST từ site lạ.
C. Không, cần triển khai kiểm soát CSRF hoặc dùng extension hỗ trợ.
D. Có, Jinja autoescape tự xác nhận nguồn phát của request.
Đáp án đúng: C

Một endpoint cho tải tệp lên và dùng tên file client đặt để tạo đường dẫn; bước cần thực hiện là gì?
A. Ghép nguyên tên file do client gửi vào đường dẫn upload.
B. Chỉ đổi tên biến request.files rồi lưu file vào static.
C. Chỉ kiểm tra đuôi tên file để coi file luôn an toàn.
D. Chuẩn hóa tên và kiểm tra đích lưu, kiểu file cùng giới hạn.
Đáp án đúng: D

Một endpoint nhận file lớn hơn giới hạn MAX_CONTENT_LENGTH; phản hồi mục tiêu là gì?
A. Chuyển payload sang GET để bỏ qua giới hạn body.
B. Từ chối payload quá lớn bằng HTTP 413 theo cấu hình.
C. Tự cắt file tại 1 MB rồi trả HTTP 201 như bình thường.
D. Bỏ giới hạn ngay trong request context đang xử lý.
Đáp án đúng: B

Một endpoint nhận JSON nhưng thiếu trường nghiệp vụ bắt buộc; ứng dụng nên tổ chức kiểm tra ở đâu?
A. Chỉ dựa vào việc request.get_json() parse được cú pháp.
B. Validation tường minh trước khi gọi logic ghi dữ liệu chính.
C. Chỉ dựa vào route converter của URL để kiểm tra body.
D. Chỉ dựa vào session cookie để xác nhận các trường JSON.
Đáp án đúng: B

Dùng app.test_client() trong unit test Flask nhằm làm gì?
A. Chạy một HTTP server thật ở port ngẫu nhiên để test.
B. Tạo một worker production riêng cho từng test Python.
C. Tạo request context duy nhất dùng mãi qua các bài test.
D. Gửi yêu cầu thử qua WSGI app mà không mở server thật.
Đáp án đúng: D

Một bài test POST JSON qua Flask test client thường truyền payload thế nào?
A. Dùng client.post(..., args=payload) cho yêu cầu test.
B. Dùng client.post(..., json=payload) cho yêu cầu test.
C. Dùng client.post(..., files=payload) cho yêu cầu test.
D. Dùng client.post(..., session=payload) cho yêu cầu test.
Đáp án đúng: B

Một bài test cần xác minh redirect từ /login tới /profile sau khi xác thực; tùy chọn nào hỗ trợ?
A. Dùng follow_redirects=True để test client theo các bước redirect.
B. Dùng allow_redirects=False để tự động theo mọi phản hồi redirect.
C. Dùng redirect_context=True để tạo URL đích trong test client.
D. Dùng request_redirect=True để Flask thay location của response.
Đáp án đúng: A

Một test cần đặt trạng thái session trước khi gửi request qua client; cơ chế nào phù hợp?
A. Dùng app.session_transaction() để sửa mọi session của ứng dụng.
B. Dùng request.session_transaction() ở ngoài ngữ cảnh HTTP.
C. Dùng g.session_transaction() để lưu session qua test client.
D. Dùng client.session_transaction() để đặt session test.
Đáp án đúng: D

Vì sao bài test nên tạo ứng dụng bằng factory với TESTING=True và database riêng?
A. Có thể đảm bảo mọi request được chạy trên máy chủ production.
B. Có thể cô lập cấu hình và tài nguyên giữa những bài kiểm thử.
C. Có thể loại bỏ hoàn toàn nhu cầu mock dependency trong test.
D. Có thể tự động bỏ qua mọi exception phát sinh trong test.
Đáp án đúng: B

Một bài test dùng test_request_context thay vì test_client; điểm khác biệt quan trọng là gì?
A. Nó tạo context mô phỏng nhưng không tự chạy pipeline WSGI đầy đủ.
B. Nó tự gửi request đến một cổng HTTP và trả response như browser.
C. Nó đăng ký một route test mới và gọi đúng view trong blueprint.
D. Nó khởi động một worker WSGI riêng rồi truy cập bằng socket.
Đáp án đúng: A

Một bài test route phụ thuộc dịch vụ gửi email thật; cách kiểm thử quyết định của route đáng tin cậy hơn?
A. Thay dịch vụ email bằng fake để kiểm chứng lời gọi và response.
B. Gửi email thật cho mọi test rồi chờ xác nhận từ bên nhận.
C. Ghi địa chỉ thật vào session để tránh tạo dữ liệu giả.
D. Bỏ qua mọi nhánh lỗi email và chỉ kiểm tra đường thành công.
Đáp án đúng: A

Một app Flask chạy tốt với development server; có nên dùng server này làm production không?
A. Có, chỉ cần bật debug=True để có thêm log xử lý lỗi.
B. Không, cần một WSGI server phù hợp và cấu hình triển khai.
C. Có, Werkzeug tự tạo nhiều worker chịu tải trong mọi môi trường.
D. Không, vì Flask chỉ hỗ trợ chạy trong IDE chứ không có WSGI.
Đáp án đúng: B

Khi deploy Flask bằng một WSGI server, server thường nhận đối tượng gì làm entrypoint?
A. Một đối tượng test client được tạo sẵn từ mọi blueprint.
B. Một template Jinja được render trước khi worker chạy.
C. Ứng dụng Flask tương thích giao diện WSGI callable.
D. Một đối tượng request được lưu vĩnh viễn trong g.
Đáp án đúng: C

Ứng dụng dùng biến toàn cục đếm request rồi chạy nhiều WSGI worker; vấn đề nào có thể xảy ra?
A. Mỗi process có bản sao trạng thái, số đếm không đồng nhất.
B. Mọi worker chia sẻ cùng biến Python nhờ WSGI tự đồng bộ.
C. Flask tự lưu biến global thành session cookie của từng client.
D. Blueprint tự khóa biến global giữa nhiều tiến trình máy chủ.
Đáp án đúng: A

Flask chạy sau reverse proxy và cần suy ra HTTPS client gốc từ forwarded headers; cần lưu ý gì?
A. Tin mọi X-Forwarded-* từ client không qua xác thực.
B. Bỏ mọi forwarded header vì Flask luôn biết kết nối ngoài.
C. Chỉ tin proxy đã xác định và cấu hình ProxyFix đúng phạm vi.
D. Đặt SECRET_KEY vào header để chuyển scheme của request.
Đáp án đúng: C

Một tác vụ xuất báo cáo kéo dài vài phút được kích hoạt bởi HTTP request; thiết kế vận hành phù hợp là gì?
A. Giữ request thread vô hạn để xử lý mà không cần timeout.
B. Lưu Python thread vào g để tiếp tục giữa nhiều HTTP request.
C. Dùng template context để giữ tác vụ chạy sau khi response trả.
D. Đưa công việc dài sang worker và trả trạng thái theo dõi.
Đáp án đúng: D

Một extension cần dọn session database sau mỗi request; cách tổ chức nào phù hợp?
A. Đăng ký teardown callback và đóng tài nguyên đúng context.
B. Giữ connection dùng chung ở biến global giữa mọi worker.
C. Đặt kết nối vào cookie session để mở lại phía client.
D. Đăng ký một route DELETE tự gọi sau mỗi yêu cầu GET.
Đáp án đúng: A

Trong endpoint trả JSON, việc gửi exception traceback nguyên vẹn cho client production có rủi ro gì?
A. Có thể làm lộ thông tin nội bộ; nên dùng lỗi chuẩn và log riêng.
B. Giúp client biết chính xác cách sửa nên không có rủi ro bảo mật.
C. Flask mặc định mã hóa traceback nên không client nào đọc được.
D. Traceback tự động được bỏ khỏi response nếu có blueprint.
Đáp án đúng: A
