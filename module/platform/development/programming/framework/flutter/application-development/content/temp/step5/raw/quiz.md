Màn hình chỉ hiện biểu tượng từ tham số đầu vào và không giữ trạng thái riêng; loại widget nào phù hợp?
A. StatefulWidget vì mọi biểu tượng phải có State riêng.
B. InheritedWidget vì biểu tượng phải chia sẻ dữ liệu toàn cục.
C. StatelessWidget vì nội dung chỉ phụ thuộc cấu hình đầu vào.
D. StreamBuilder vì biểu tượng luôn cần sự kiện bất đồng bộ.
Đáp án đúng: C

Một bộ đếm trong màn hình cần tăng khi bấm nút; cách nào cập nhật State của StatefulWidget?
A. Gọi setState sau khi đổi giá trị trong State của widget.
B. Thay đổi trực tiếp field mà không thông báo framework.
C. Gọi hàm build từ handler để ép cập nhật toàn màn.
D. Tạo lại MaterialApp sau từng lần người dùng bấm nút.
Đáp án đúng: A

Danh sách sản phẩm có thể sắp xếp lại nhưng phải giữ trạng thái từng ô; cách đặt Key nào phù hợp?
A. Dùng ValueKey là chỉ số hiện tại trong danh sách.
B. Không dùng Key vì vị trí mới tự giữ đúng State cũ.
C. Dùng UniqueKey mới cho mọi hàng mỗi lần build lại.
D. Dùng ValueKey lấy từ ID ổn định của mỗi sản phẩm.
Đáp án đúng: D

Một trang gọi await rồi muốn hiển thị SnackBar bằng context; điều kiện nào cần kiểm tra trước khi dùng?
A. Chỉ kiểm tra Future đã trả về một giá trị khác null.
B. Kiểm tra context.mounted trước khi dùng context.
C. Kiểm tra widget có tên route giống trước khi gọi.
D. Giữ context trong biến static để luôn truy cập được.
Đáp án đúng: B

Một Widget cần dựng lại khi giá trị của Provider thay đổi; trong build nên truy cập kiểu nào?
A. Dùng context.read để tự rebuild khi dữ liệu Provider đổi.
B. Dùng context.watch để đăng ký theo dõi thay đổi dữ liệu.
C. Chỉ đọc Provider trong initState rồi giữ mãi giá trị.
D. Dùng Navigator.pop rồi push để nhận dữ liệu mới nhất.
Đáp án đúng: B

Một lớp ChangeNotifier đổi trạng thái nhưng Consumer không cập nhật; thao tác nào thường còn thiếu?
A. Gọi dispose rồi tạo lại ChangeNotifier với dữ liệu mới.
B. Tạo thêm GlobalKey cho từng thuộc tính của Model.
C. Chuyển mọi trường dữ liệu thành biến final trong lớp.
D. Gọi notifyListeners sau khi thay đổi trạng thái quan sát.
Đáp án đúng: D

Bộ lọc giỏ hàng phải dùng chung giữa hai route; cách tổ chức trạng thái nào hợp lý hơn?
A. Tạo State cục bộ cho từng màn rồi đồng bộ thủ công.
B. Đặt nguồn trạng thái ở provider chung trên cả hai route.
C. Truyền toàn bộ trạng thái bằng chuỗi trong tên route.
D. Dùng hai GlobalKey độc lập để đồng bộ dữ liệu giữa màn.
Đáp án đúng: B

Một Bloc chứa nhiều field nhưng chỉ số lượng giỏ đổi; cách nào giảm dựng lại Widget không liên quan?
A. Dùng BlocBuilder để tạo lại toàn bộ màn theo mọi state.
B. Gọi emit liên tục dù dữ liệu của Widget không thay đổi.
C. Chỉ chuyển toàn bộ Bloc thành biến global không quan sát.
D. Dùng BlocSelector để theo dõi phần state cần hiển thị.
Đáp án đúng: D

Một nguồn dữ liệu phát số liệu cảm biến nhiều lần theo thời gian; widget nào thể hiện các giá trị mới?
A. StreamBuilder cập nhật theo từng sự kiện của Stream đầu vào.
B. FutureBuilder để đọc nhiều lần cùng một Future đơn lẻ.
C. Builder để tự mở đăng ký Stream lúc mỗi lần dựng lại.
D. LayoutBuilder để chuyển số liệu khi kích cỡ thay đổi.
Đáp án đúng: A

FutureBuilder gọi API lại mỗi khi widget cha build; cách hạn chế tải trùng nào phù hợp?
A. Khởi tạo Future mới ngay trong build để tránh dùng cache cũ.
B. Đưa request vào hàm tạo Text của mỗi dòng hiển thị.
C. Thay FutureBuilder bằng LayoutBuilder giữ cùng request.
D. Giữ Future ổn định bên ngoài build theo vòng đời thích hợp.
Đáp án đúng: D

Một ListView đặt trong Column báo lỗi chiều cao không giới hạn; cách bố trí nào sửa đúng ràng buộc?
A. Bọc ListView trong UnconstrainedBox để tự lấy kích cỡ.
B. Bao ListView bằng Expanded để nhận chiều cao khả dụng.
C. Đặt ListView với mainAxisSize min giống Column hiện tại.
D. Chuyển Column sang Row mà không cấp kích thước cho ListView.
Đáp án đúng: B

Cùng một màn Flutter cần hai cột trên tablet và một cột trên điện thoại; dữ liệu nào nên dẫn dắt layout?
A. Chỉ xét tên hệ điều hành Android hay iOS rồi giả định kích cỡ.
B. Chỉ chọn layout qua phiên bản Dart đang biên dịch.
C. LayoutBuilder dùng constraints thật của vùng hiển thị.
D. Dựa vào ID thiết bị được lưu trước lần khởi chạy.
Đáp án đúng: C

Người dùng bật cỡ chữ lớn và nút bị cắt bởi thẻ có chiều cao cố định; giải pháp nào hợp lý?
A. Khóa textScaler ở cỡ mặc định dù người dùng đã tăng chữ.
B. Tăng kích thước ảnh nền mà giữ nguyên chiều cao thẻ.
C. Chuyển chữ thành ảnh PNG để giữ đúng kích cỡ.
D. Cho bố cục co giãn theo text scaling và nội dung thực.
Đáp án đúng: D

Ứng dụng dùng go_router; khi chưa đăng nhập mà mở deep link đến đơn hàng, luồng nào phù hợp?
A. Redirect sang đăng nhập rồi quay lại đích sau xác thực.
B. Tự mở đơn hàng trước và xác thực sau khi chỉnh sửa.
C. Chuyển deep link về trang mặc định rồi bỏ đích ban đầu.
D. Tạo thêm MaterialApp chỉ dùng cho đường dẫn từ email.
Đáp án đúng: A

Ba tab cần giữ riêng vị trí điều hướng sau khi đổi tab; cấu trúc nào phù hợp với go_router?
A. Dùng một Navigator chung rồi xóa lịch sử mỗi khi chuyển tab.
B. Lưu vị trí bằng TextField ẩn trên tab đang mở.
C. StatefulShellRoute có navigator tách biệt cho từng nhánh.
D. Tạo router mới mỗi lần bấm một tab điều hướng.
Đáp án đúng: C

Deep link chứa mã hóa đơn được truyền vào route; cách lấy dữ liệu chi tiết nào an toàn nhất?
A. Kiểm tra đăng nhập, quyền theo ID rồi lấy dữ liệu chi tiết.
B. Tin mọi thuộc tính trong URI vì router đã phân tích và xác thực.
C. Hiển thị dữ liệu cache của tài khoản cũ theo cùng ID.
D. Bỏ kiểm tra quyền nếu route được đăng ký sẵn trong app.
Đáp án đúng: A

Ứng dụng trở về foreground sau nhiều giờ và cần tải lại dữ liệu; nên gắn xử lý ở đâu?
A. Lắng nghe trạng thái resumed và tránh khởi chạy tải trùng.
B. Chờ constructor của mọi StatelessWidget tự chạy khi resume.
C. Chỉ theo dõi thao tác nhấn Back trên Navigator hiện tại.
D. Xóa dữ liệu local mỗi lần Flutter dựng khung hình mới.
Đáp án đúng: A

Một Future tải thông tin có thể thành công hoặc thất bại; View nên mô hình hóa kết quả theo cách nào?
A. Chỉ dựng trang nếu request trả ngay trong cùng một frame.
B. Phân biệt loading, data và error trước khi dựng nội dung.
C. Coi mọi ngoại lệ là danh sách rỗng rồi hiển thị thành công.
D. Không lưu trạng thái tải để tránh phải dựng lại widget.
Đáp án đúng: B

Máy chủ trả HTTP 500 cùng JSON có trường message; ứng dụng nên diễn giải phản hồi như thế nào?
A. Coi thành công vì body là một đối tượng JSON hợp lệ.
B. Chỉ kiểm tra Content-Type mà bỏ qua trạng thái HTTP.
C. Lưu dữ liệu lỗi vào cache như phản hồi danh sách mới.
D. Xét status code để xử lý lỗi dù JSON phân tích được.
Đáp án đúng: D

API có trường avatarUrl đôi lúc là null; model Dart khi giải mã JSON nên định nghĩa ra sao?
A. Ép mọi giá trị null thành chuỗi ký tự 'null' rồi mở URL.
B. Cho phép kiểu nullable và xử lý giá trị không có ở View.
C. Bỏ try-catch vì jsonDecode tự cung cấp ảnh mặc định.
D. Khai báo String không nullable và giả định API không đổi.
Đáp án đúng: B

Người dùng đổi từ khóa nhanh, yêu cầu cũ trả về sau yêu cầu mới; cách nào giữ kết quả đúng?
A. Luôn lấy phản hồi đến sau cùng mà không kiểm tra nguồn.
B. Giữ cả hai phản hồi trong cùng danh sách không phân biệt.
C. Hủy yêu cầu cũ hoặc bỏ phản hồi không còn đúng từ khóa.
D. Ngăn người dùng nhập tiếp cho tới khi mọi Future xong.
Đáp án đúng: C

API phân trang trả cursor tiếp theo nhưng danh sách hiện bị lặp các sản phẩm khi cuộn nhanh; cách xử lý nào phù hợp?
A. Chặn tải cùng cursor và gộp bản ghi theo ID ổn định.
B. Chỉ tăng kích cỡ trang khi có hai lần tải đồng thời.
C. Thêm mọi kết quả vào cuối mà không quan tâm ID trùng.
D. Bỏ cursor của máy chủ để tự đoán trang từ số hàng.
Đáp án đúng: A

Ứng dụng cần lưu refresh token trên điện thoại; nơi lưu nào thích hợp hơn tùy chọn thường?
A. Ghi refresh token vào shared_preferences vì nằm trong sandbox.
B. Dùng secure storage dựa trên vùng bí mật của nền tảng.
C. Giữ token trong nhãn Text ẩn của màn đăng nhập.
D. Đưa token vào asset JSON đóng gói cùng ứng dụng.
Đáp án đúng: B

Người dùng chọn chế độ tối và muốn giữ lựa chọn sau khi mở lại; nơi lưu nào thường phù hợp?
A. Dùng flutter_secure_storage cho mọi màu của giao diện.
B. Chỉ giữ lựa chọn trong biến State của màn đang mở.
C. Dùng shared_preferences cho cài đặt nhỏ không bí mật.
D. Ghi lại tệp ảnh nền trong thư mục cache của hệ thống.
Đáp án đúng: C

Ứng dụng kiểm kê di động cần lưu hàng nghìn phiếu ngoại tuyến và tìm theo mã; thiết kế nào hợp lý?
A. Dùng SQLite với bảng và chỉ mục cho truy vấn cục bộ.
B. Dùng shared_preferences lưu toàn bộ phiếu vào một khóa.
C. Lưu phiếu trong một String của Widget đang hiển thị.
D. Đặt dữ liệu trong cache HTTP và tìm theo URL request.
Đáp án đúng: A

Nhân viên tạo đơn offline rồi đóng ứng dụng; cơ chế nào giữ thao tác để gửi khi có mạng?
A. Chỉ giữ đơn trong List của StatefulWidget đang mở.
B. Gọi API một lần rồi bỏ dữ liệu khi request timeout.
C. Giả định nền tảng luôn giữ Future chạy sau khi thoát.
D. Lưu đơn và hàng đợi đồng bộ bền vững trước khi đóng.
Đáp án đúng: D

connectivity_plus báo có mạng nhưng API vẫn lỗi; cách dùng kết quả kết nối nào chính xác?
A. Xem kết quả có Wi-Fi là bảo đảm server đang hoạt động.
B. Chỉ bắt HTTP exception nếu thiết bị báo không có mạng.
C. Coi kết nối là tín hiệu, vẫn xử lý lỗi khi gọi API.
D. Bỏ kiểm tra mã lỗi khi hệ điều hành báo có Internet.
Đáp án đúng: C

Sau khi kết nối lại, nhiều yêu cầu đồng bộ gặp HTTP 503; chính sách retry nào nên áp dụng?
A. Thử lại hữu hạn theo backoff và jitter, xét loại lỗi.
B. Gửi lặp ngay không giới hạn để vượt thời điểm quá tải.
C. Đánh dấu mọi phản hồi 503 là dữ liệu đã đồng bộ xong.
D. Thử lại chỉ khi người dùng cài đặt lại toàn bộ ứng dụng.
Đáp án đúng: A

Một đơn đã tạo thành công trên server nhưng app timeout rồi gửi lại; nên dùng cơ chế nào để tránh trùng?
A. Dùng timestamp mới ở mỗi lần thử để tạo request mới.
B. Chỉ so nội dung TextField với bản nhập trước để chống trùng.
C. Đổi đường dẫn endpoint ở mỗi lần thử lại từ app.
D. Dùng khóa idempotency ổn định cho cùng một thao tác.
Đáp án đúng: D

Hai máy cùng sửa phiếu khi offline và đồng bộ sau đó; cách phát hiện xung đột nào phù hợp?
A. Ưu tiên bản ghi của thiết bị có tên ngắn hơn máy kia.
B. Gộp mọi trường theo thứ tự trang đang hiển thị.
C. Luôn nhận dữ liệu có giờ thiết bị mới hơn khi hai máy cùng sửa.
D. Gửi phiên bản bản ghi và áp chính sách giải quyết xung đột.
Đáp án đúng: D

Một phiếu đã xóa khi offline nhưng hiện lại sau khi tải dữ liệu mới; cần lưu thay đổi nào?
A. Xóa toàn bộ cache sau mỗi lần chuyển sang màn khác.
B. Chỉ ẩn hàng trên UI và không gửi trạng thái xóa.
C. Lưu tombstone và đồng bộ thao tác xóa lên máy chủ.
D. Đổi ID phiếu rồi giữ bản gốc trên máy chủ.
Đáp án đúng: C

Ứng dụng chụp ảnh chạy được trên Android nhưng bị từ chối quyền ở iOS; nên kiểm tra điều gì?
A. Cấu hình quyền và chuỗi mục đích trong Info.plist.
B. Chỉ cấp thêm quyền đọc shared_preferences cho camera.
C. Chỉ thay đổi tên route trên Navigator trước lúc mở camera.
D. Tắt xử lý lifecycle của Widget trước khi chọn ảnh.
Đáp án đúng: A

Ứng dụng cần một chức năng native chưa có plugin phù hợp; cách kết nối mã Flutter với API hệ điều hành nào đúng?
A. Truyền lệnh Java qua TextField rồi để Flutter tự chạy.
B. Dùng EventChannel để gọi đồng bộ phương thức native có tham số.
C. Dùng MethodChannel và triển khai trình xử lý phía native.
D. Đặt mã Swift trực tiếp trong file Dart dùng chung tất cả.
Đáp án đúng: C

Ứng dụng Flutter hỗ trợ web và di động, nhưng import dart:io làm bản web lỗi build; xử lý nào phù hợp?
A. Bọc lệnh gọi File bằng try-catch nhưng giữ import dart:io ở web.
B. Tách mã nền tảng bằng conditional imports hoặc abstraction.
C. Chỉ ẩn nút sử dụng File khi trình duyệt mở trang.
D. Thay tên file Dart của màn hình ở từng lần chạy web.
Đáp án đúng: B

Widget đăng ký lắng nghe Stream dài hạn rồi bị hủy nhưng callback còn cập nhật State; cần làm gì?
A. Chuyển StreamSubscription thành static để tồn tại mãi.
B. Chỉ đặt setState trong try-catch sau khi Widget đóng.
C. Hủy StreamSubscription trong dispose của State sở hữu.
D. Dùng một Future.delayed sau mỗi lần nhận sự kiện mới.
Đáp án đúng: C

Màn hình giật khi xử lý dữ liệu JSON rất lớn trên UI isolate của ứng dụng di động; hướng tối ưu nào phù hợp?
A. Gọi setState theo từng bản ghi trong vòng phân tích JSON.
B. Chuyển công việc CPU nặng sang isolate để tránh chặn UI.
C. Chạy parser ngay trong build để giảm số lần chuyển ngữ cảnh.
D. Chỉ thêm Future.delayed ở đầu parser vẫn chạy trên UI.
Đáp án đúng: B

Danh sách ảnh rất dài ngốn nhiều bộ nhớ vì tạo tất cả hàng cùng lúc; cách tổ chức nào hiệu quả hơn?
A. Dùng Column và dựng toàn bộ hàng ngay trong build đầu.
B. Dùng ListView.builder và ảnh kích thước phù hợp để tải lười.
C. Bọc ListView trong SingleChildScrollView để tạo hết ô.
D. Tải mọi ảnh gốc trước khi hiển thị bất kỳ hàng nào.
Đáp án đúng: B

Bản debug chạy ổn nhưng app giật trên máy thật; phương pháp đo nào phù hợp để tìm frame chậm?
A. Chỉ nhìn thời gian biên dịch trong IDE trên máy phát triển.
B. Chỉ đếm số file Dart thay đổi trong từng lần cập nhật.
C. Bật thêm debug print mỗi frame rồi kết luận từ log.
D. Dùng Flutter DevTools ở profile mode để phân tích frame.
Đáp án đúng: D

Một màn có nút Lưu và thông báo thành công; kiểu kiểm thử Flutter nào phù hợp để kiểm tra thao tác UI độc lập?
A. Chỉ dùng unit test một hàm tính toán không có Widget.
B. Chỉ chạy integration test với API production đang hoạt động.
C. Dùng widget test với WidgetTester để tap và assert.
D. Chỉ so ảnh chụp màn bằng mắt trên máy phát triển.
Đáp án đúng: C

Ứng dụng sắp phát hành trên Android, iOS, web và desktop; bước nào cần chuẩn bị riêng theo mục tiêu?
A. Kiểm tra build, ký phát hành và thử nghiệm từng nền tảng.
B. Chỉ tạo một APK rồi đổi phần đuôi file cho hệ khác.
C. Chỉ chạy hot reload trên Android Emulator một lần.
D. Bỏ kiểm tra plugin vì mã Dart/Widget dùng chung mọi bản build.
Đáp án đúng: A
