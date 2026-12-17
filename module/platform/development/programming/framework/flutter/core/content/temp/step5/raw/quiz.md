Trong Dart, biến cần được gán đúng một lần nhưng giá trị chỉ biết khi chạy; khai báo nào phù hợp?
A. Dùng final để gán giá trị tính khi chạy
B. Dùng dynamic để buộc biến chỉ được gán một lần
C. Dùng late var để buộc biến bất biến sau gán
D. Dùng const để nhận một giá trị tại thời điểm chạy
Đáp án đúng: A

Trong Dart null-safe, khai báo nào thể hiện số tuổi có thể chưa được cung cấp?
A. Khai báo int? và kiểm tra null trước khi dùng
B. Khai báo late int và xem null là giá trị mặc định
C. Khai báo final int và gán null khi khởi tạo
D. Khai báo const int và gán null trong hàm build
Đáp án đúng: A

Một thuộc tính Dart được khởi tạo muộn đúng một lần rồi không được thay; lựa chọn nào phù hợp?
A. Dùng late var với giá trị được gán một lần
B. Dùng final? với giá trị sẽ được tự gán sau
C. Dùng late final và gán giá trị đúng một lần
D. Dùng const late với giá trị khởi tạo runtime
Đáp án đúng: C

Trong hàm Dart async, await một Future chưa hoàn thành có hành vi nào?
A. Tạm dừng hàm async mà không chặn event loop
B. Buộc Future hoàn thành đồng bộ trước khi đi tiếp
C. Tạo isolate mới để chạy phần còn lại của hàm
D. Chặn toàn bộ event loop tới khi Future hoàn thành
Đáp án đúng: A

Nguồn dữ liệu cảm biến gửi nhiều giá trị bất đồng bộ theo thời gian; kiểu Dart nào phù hợp?
A. ValueNotifier thay thế mọi Stream bất đồng bộ
B. Stream phát các sự kiện ở nhiều thời điểm
C. Future trả một giá trị ở nhiều thời điểm
D. Iterable tự nhận sự kiện qua network socket
Đáp án đúng: B

Một màn hình Flutter chờ Future rồi dùng BuildContext để điều hướng; cần kiểm tra gì trước khi thao tác?
A. Xác nhận context có const widget trước khi await
B. Xác nhận Navigator được tạo mới ở mỗi request
C. Xác nhận Future luôn được tính trong build
D. Xác nhận context còn mounted sau khi await
Đáp án đúng: D

Khi chuỗi nullable có thể null, toán tử nào gọi phương thức chỉ khi đối tượng tồn tại?
A. Dùng toán tử ?. trên đối tượng có thể null
B. Dùng toán tử ??= để gọi phương thức trực tiếp
C. Dùng toán tử !. trên đối tượng có thể null
D. Dùng toán tử ?? để gọi phương thức trực tiếp
Đáp án đúng: A

Danh sách widget có phần tử chỉ xuất hiện khi cờ isAdmin đúng; cách khai báo collection nào gọn phù hợp?
A. Dùng cascade operator để thêm phần tử có điều kiện
B. Dùng spread operator để kiểm tra cờ boolean
C. Dùng collection for để lọc một cờ đơn lẻ
D. Dùng collection if trong danh sách widget
Đáp án đúng: D

Khi framework cập nhật cấu hình hiển thị, đối tượng Widget đảm nhiệm vai trò nào?
A. Giữ kết nối mạng của mọi component con
B. Giữ State lâu dài thay cho mọi phần tử Element
C. Giữ bộ đệm render để vẽ các pixel trực tiếp
D. Mô tả giao diện bằng cấu hình bất biến
Đáp án đúng: D

Vì sao một StatefulWidget mới có thể dùng lại State cũ sau khi cha rebuild?
A. Widget mới tự sao dữ liệu State từ widget cũ
B. BuildContext chuyển State sang global singleton
C. Element giữ State nếu type và key phù hợp
D. RenderObject tự tạo State mới cho mỗi khung hình
Đáp án đúng: C

Một nút tăng số đếm cục bộ nhưng nhãn không đổi sau khi biến tăng; bước cập nhật đúng là gì?
A. Gọi dispose để làm mới State đang dùng
B. Gọi initState để yêu cầu Element dựng lại
C. Gọi setState để yêu cầu dựng lại State
D. Gọi reassemble để cập nhật widget khi chạy
Đáp án đúng: C

State của một màn cần tạo AnimationController một lần trong vòng đời; nên khởi tạo ở đâu?
A. Khởi tạo trong build của State tương ứng
B. Khởi tạo trong initState của State tương ứng
C. Khởi tạo trong dispose của State tương ứng
D. Khởi tạo trong didUpdateWidget mỗi khung hình
Đáp án đúng: B

Cha cấp một object cấu hình mới cho StatefulWidget cùng type và key, State cần phản ứng với thay đổi; hook nào phù hợp?
A. Dùng initState để khởi tạo lại mỗi khi cha rebuild
B. Dùng didUpdateWidget để so sánh cấu hình cũ mới
C. Dùng deactivate để đọc dữ liệu mới từ widget cha
D. Dùng dispose để thay cấu hình trong cùng một State
Đáp án đúng: B

State cần đọc giá trị phụ thuộc từ InheritedWidget và cập nhật khi dependency đổi; hook nào thích hợp?
A. Dùng initState để theo dõi mọi thay đổi dependency
B. Dùng dispose để tạo lại đăng ký dependency mới
C. Dùng reassemble để xử lý cập nhật runtime thông thường
D. Dùng didChangeDependencies cho dependency thay đổi
Đáp án đúng: D

Màn hình bị đóng nhưng TextEditingController vẫn có listener và giữ tài nguyên; cần xử lý gì?
A. Gọi dispose controller khi State kết thúc vòng đời
B. Gọi setState controller sau khi Widget bị hủy
C. Gọi build controller để giải phóng tài nguyên
D. Gọi initState controller khi State kết thúc vòng đời
Đáp án đúng: A

Danh sách tác vụ đổi thứ tự nhưng ô checkbox vẫn cần đi cùng đúng tác vụ; nên gắn key nào?
A. Dùng UniqueKey mới cho mỗi lần danh sách build
B. Dùng GlobalKey chung cho tất cả ô checkbox
C. Dùng ValueKey theo chỉ số hiện tại của mỗi hàng
D. Dùng ValueKey dựa trên ID ổn định của tác vụ
Đáp án đúng: D

Một lập trình viên gán UniqueKey mới ở mỗi lần build cho từng hàng, làm state con liên tục reset; lý do là gì?
A. Key mới làm Element cũ không được giữ lại
B. Key thay khiến parent ngừng gửi layout constraints
C. Key thay khiến trình biên dịch bỏ mọi const widget
D. Key thay khiến Text widget luôn tắt null safety
Đáp án đúng: A

Một nhóm định đặt GlobalKey lên mọi hàng trong danh sách dài để giữ trạng thái; điều gì cần cân nhắc?
A. GlobalKey tự loại bỏ việc dựng lại mọi hàng khi cuộn
B. GlobalKey có chi phí và yêu cầu định danh duy nhất
C. GlobalKey luôn nhanh hơn ValueKey trong danh sách dài
D. GlobalKey chỉ hoạt động với StatelessWidget trong ListView
Đáp án đúng: B

Một widget con cần lấy ThemeData của vùng đang hiển thị; BuildContext nên tham chiếu vị trí nào?
A. Context mới tự tạo từ lệnh gọi constructor Widget
B. Context ở dưới Theme cần tra trong cây
C. Context lấy từ Widget gốc trước khi tạo MaterialApp
D. Context bất kỳ từ bên ngoài cây widget hiện tại
Đáp án đúng: B

Một hàm build gọi API và ghi dữ liệu mỗi lần framework yêu cầu render; lỗi thiết kế chính là gì?
A. Build tự động giữ cache response giữa mọi lần gọi
B. Build bắt buộc phải chạy trên một isolate riêng
C. Build luôn chỉ chạy đúng một lần trong vòng đời State
D. Build gây side effect lặp khi dựng lại
Đáp án đúng: D

Widget có constructor const và tham số compile-time; lợi ích thường gặp khi dựng lại cây là gì?
A. Tái sử dụng widget bất biến khi có thể
B. Tự động vô hiệu hóa State của component cha
C. Tự động chuyển toàn bộ phép vẽ sang isolate khác
D. Tự động ngăn mọi RenderObject layout lại về sau
Đáp án đúng: A

Trong mô hình layout Flutter, thứ tự trao đổi thông tin giữa cha và con như thế nào?
A. Con đưa vị trí, cha vẽ rồi mới chọn size
B. Cha đưa vị trí, con chọn constraints và font
C. Cha gửi constraints, con chọn size, cha định vị
D. Con đưa constraints, cha chọn size, con đặt vị trí
Đáp án đúng: C

Một Text rất dài nằm cạnh Icon trong Row và báo tràn chiều ngang; sửa cách bố cục nào phù hợp?
A. Bọc Text bằng UnconstrainedBox để bỏ mọi giới hạn
B. Bọc Text bằng Expanded để nhận chiều rộng hữu hạn
C. Bọc Row bằng OverflowBox để che cảnh báo tràn
D. Bọc Icon bằng Center để tự thu nhỏ Text theo chiều
Đáp án đúng: B

Một ListView dọc đặt trực tiếp trong Column bị lỗi chiều cao vô hạn; thay đổi nào phù hợp?
A. Bọc ListView bằng IntrinsicWidth để có chiều cao
B. Bọc ListView bằng Align để bỏ giới hạn chiều cao
C. Bọc ListView bằng Expanded để giới hạn chiều cao
D. Bọc ListView bằng Opacity để có chiều cao hữu hạn
Đáp án đúng: C

Một Column đặt trong SingleChildScrollView dọc và chứa Expanded gây lỗi constraint; hướng sửa nào đúng?
A. Đặt mainAxisSize max để ép chiều cao hữu hạn
B. Bọc Column bằng Center để ép chiều cao hữu hạn
C. Đổi Expanded thành Spacer để ép chiều cao hữu hạn
D. Bỏ Expanded hoặc cấp chiều cao hữu hạn
Đáp án đúng: D

Một Row có hai vùng, vùng A phải dùng hết không gian còn lại và vùng B giữ kích thước tự nhiên; cách bố trí nào phù hợp?
A. Đặt UnconstrainedBox quanh A và vùng B thường
B. Đặt Expanded quanh vùng A và giữ vùng B thường
C. Đặt Expanded quanh cả hai vùng với cùng hệ số flex
D. Đặt Positioned quanh A và vùng B trong cùng Row
Đáp án đúng: B

Màn hình cần bố trí khác nhau theo chiều rộng thực tế được cha cấp, thay vì theo màn hình toàn thiết bị; nên dùng gì?
A. Dùng Theme.of chỉ đọc dữ liệu từ MaterialApp
B. Dùng MediaQuery chỉ đọc kích thước toàn màn hình
C. Dùng LayoutBuilder đọc constraints tại vị trí đó
D. Dùng Navigator.of chỉ đọc tên route đang hoạt động
Đáp án đúng: C

Nội dung trang có thể đi vào vùng tai thỏ và thanh trạng thái trên điện thoại; widget nào xử lý phần đệm an toàn?
A. Dùng SafeArea để áp dụng phần đệm hệ thống
B. Dùng Expanded để tránh mọi phần cắt hệ thống
C. Dùng Opacity để ẩn vùng bị che bởi status bar
D. Dùng Align để tự tính độ dày status bar
Đáp án đúng: A

Một badge phải nằm ở góc trên phải của ảnh trong cùng vùng hiển thị; cấu trúc widget nào thích hợp?
A. Dùng Column với Expanded cho badge ở góc ảnh
B. Dùng Wrap với Spacer cho badge ở góc ảnh
C. Dùng Stack với Positioned cho badge ở góc ảnh
D. Dùng ListView với SliverList cho badge ở góc ảnh
Đáp án đúng: C

Trong Row, thuộc tính nào điều khiển căn con theo chiều dọc khi trục chính là ngang?
A. Dùng crossAxisAlignment để căn dọc trong Row
B. Dùng verticalDirection để ép size của từng con
C. Dùng mainAxisAlignment cho trục vuông góc Row
D. Dùng textDirection để căn con theo chiều dọc
Đáp án đúng: A

Một Column cần phân bổ khoảng cách thừa giữa ba con theo trục dọc; thuộc tính nào thường dùng?
A. Dùng crossAxisAlignment để chia chỗ theo trục chính
B. Dùng mainAxisAlignment để chia chỗ theo trục chính
C. Dùng clipBehavior để chia chỗ theo trục chính
D. Dùng textBaseline để chia chỗ theo trục chính
Đáp án đúng: B

Đối với con của Flex, Flexible với fit loose khác Expanded ở điểm nào?
A. Con Flexible không bao giờ nhận bất kỳ constraints
B. Con Flexible luôn chiếm đúng phần không gian cấp
C. Con Flexible có thể nhỏ hơn phần không gian được cấp
D. Con Flexible bắt buộc vẽ ngoài vùng của Flex cha
Đáp án đúng: C

Danh sách tin có hàng nghìn bản ghi và chỉ hiển thị một phần nhỏ; widget nào phù hợp để tạo item theo nhu cầu?
A. Dùng Wrap(children:) để tự cuộn các item chưa tạo
B. Dùng ListView(children:) tạo hết item ngay từ đầu
C. Dùng ListView.builder để tạo item theo vùng nhìn thấy
D. Dùng Column(children:) giữ hết item trong bộ nhớ
Đáp án đúng: C

ListView trong vùng cuộn khác được bật shrinkWrap và tăng chi phí layout; giải pháp nào nên cân nhắc?
A. Bọc ListView bằng RepaintBoundary để bỏ layout
B. Thiết kế lại vùng cuộn để tránh đo toàn bộ nội dung
C. Bật shrinkWrap cho mọi danh sách để cache ổn định
D. Bật primary cho cả hai ScrollView để giảm tính toán
Đáp án đúng: B

Lưới sản phẩm có nhiều trang dữ liệu, cần dựng item khi cuộn thay vì tạo trước tất cả; phương án nào phù hợp?
A. Dùng GridView.count với toàn bộ item tạo trước
B. Dùng Wrap chứa toàn bộ item từ đầu phiên chơi
C. Dùng Table với mọi row tạo trước trong build
D. Dùng GridView.builder và delegate bố trí ô phù hợp
Đáp án đúng: D

Thẻ sản phẩm phải giữ tỷ lệ rộng/cao mục tiêu nhưng cha vẫn có giới hạn rõ ràng; widget nào hỗ trợ?
A. Dùng AspectRatio để chọn kích thước theo tỷ lệ
B. Dùng Transform.scale để sửa constraints của cha
C. Dùng Offstage để áp dụng tỷ lệ khung hình
D. Dùng Opacity để áp dụng tỷ lệ khung hình
Đáp án đúng: A

Một ảnh banner cần co để vừa một khung có kích thước cố định mà không đổi constraints bên ngoài; có thể dùng gì?
A. Dùng Align để thay đổi bộ pixel gốc của ảnh
B. Dùng Hero để thay đổi kích thước nguồn của ảnh
C. Dùng Expanded bên trong ảnh để chọn BoxFit
D. Dùng FittedBox với BoxFit theo cách hiển thị
Đáp án đúng: D

Một Row lồng nhiều IntrinsicWidth và IntrinsicHeight dẫn đến layout tốn CPU; hướng điều chỉnh nào phù hợp?
A. Bọc mọi widget bằng Hero để tránh phép đo nội tại
B. Dùng constraints rõ ràng thay đo kích thước nội tại
C. Bọc mọi widget bằng Opacity để tránh đo nội tại
D. Dùng thêm nhiều IntrinsicHeight để hạn chế layout
Đáp án đúng: B

Khi bàn phím ảo xuất hiện, biểu mẫu dưới cùng bị che và báo overflow; xử lý nào thường phù hợp?
A. Tắt MediaQuery để giữ chiều cao màn hình cố định
B. Cho nội dung cuộn và xử lý inset bàn phím hợp lý
C. Chuyển mọi TextField sang widget Offstage tạm thời
D. Bọc toàn form bằng Stack mà bỏ cơ chế cuộn
Đáp án đúng: B

Một danh sách cuộn giữ ScrollController sau khi màn bị hủy, gây callback lỗi; cần làm gì với controller do State sở hữu?
A. Dispose controller trong dispose của State sở hữu nó
B. Dispose controller trong build mỗi khi item thay đổi
C. Dispose controller sau mỗi lần người dùng cuộn
D. Dispose controller trước khi gắn vào ScrollView
Đáp án đúng: A

Một yêu cầu mạng hoàn tất sau khi người dùng rời màn, setState ném lỗi; điều kiện nào cần kiểm tra?
A. Kiểm tra hasClients của Navigator trước setState
B. Kiểm tra mounted trước khi setState sau thao tác async
C. Kiểm tra debugMode trước khi gọi setState
D. Kiểm tra hashCode của Widget trước setState
Đáp án đúng: B

Hai widget anh em cần cùng hiển thị bộ lọc đang chọn; nên đặt nguồn trạng thái ở đâu?
A. Mỗi con giữ bản sao state và đồng bộ bằng timer
B. Đưa state lên cha gần nhất rồi truyền xuống các con
C. Giữ state trong mỗi RenderObject của từng widget
D. Đưa state vào hàm build của từng widget anh em
Đáp án đúng: B

Màn nhập số lượng chỉ cần một giá trị đổi và một số widget lắng nghe; công cụ nhẹ nào phù hợp?
A. Dùng Navigator để phát số lượng tới mọi widget con
B. Dùng MediaQuery để ghi số lượng của biểu mẫu
C. Dùng GlobalKey để gửi sự kiện số lượng giữa widget
D. Dùng ValueNotifier và ValueListenableBuilder cho giá trị
Đáp án đúng: D

Một màn cần chia sẻ cấu hình lọc tới nhiều widget con ở các cấp khác nhau; cơ chế cây nào phù hợp?
A. Dùng Hero để chia sẻ trạng thái trên các widget con
B. Dùng UniqueKey để phát dữ liệu theo chiều từ dưới lên
C. Dùng InheritedWidget và thông báo khi dependency đổi
D. Dùng SizedBox để phân phối cấu hình cho mọi cấp
Đáp án đúng: C

Một State sửa trực tiếp phần tử của List đã lưu nhưng UI không dựng lại; hành động nào phù hợp?
A. Cập nhật state có thông báo dựng lại và quản lý dữ liệu
B. Chỉ đổi BuildContext thành biến global singleton
C. Chỉ bọc List bằng const để phát thay đổi tự động
D. Chỉ đổi key của MaterialApp để phát mọi thay đổi
Đáp án đúng: A

Một TextField trong State dùng controller tạo tại build, khiến con trỏ nhập nhảy khi cha rebuild; cách sửa nào phù hợp?
A. Tạo controller mới khi mọi lần TextField đổi focus
B. Giữ controller trong biến local của hàm build
C. Giữ controller ổn định theo vòng đời State và dispose
D. Tạo controller mới ngay sau mỗi sự kiện nhập
Đáp án đúng: C

State khởi tạo bộ lọc từ widget.initialFilter và cha thay initialFilter khi vẫn giữ key; cần xử lý ở đâu?
A. Chỉ đổi initState thành async để theo dõi mọi prop
B. Chỉ cập nhật state trong dispose khi widget kết thúc
C. Chỉ đặt lại state trong initState ở mỗi lần cha build
D. Cập nhật state phù hợp trong didUpdateWidget khi prop đổi
Đáp án đúng: D

Hai phần tử cùng loại trong danh sách đổi vị trí làm trạng thái nhập liệu gắn nhầm hàng; biện pháp nào đúng?
A. Gắn key theo ID dữ liệu ổn định cho từng phần tử
B. Gắn key theo chỉ số hiện tại cho từng phần tử
C. Xóa mọi key để Flutter tự dùng dữ liệu hàng
D. Gắn cùng một GlobalKey cho cả hai phần tử
Đáp án đúng: A

Một màn muốn áp dụng bảng màu thống nhất cho Button, AppBar và Surface; nên cấu hình từ đâu?
A. Đặt MediaQuery và Size trong MaterialApp theme
B. Đặt ScrollController và Axis trong MaterialApp theme
C. Đặt ThemeData và ColorScheme trong MaterialApp theme
D. Đặt Navigator và Route trong MaterialApp theme
Đáp án đúng: C

Một dialog cần lấy màu chủ đề được override riêng trong nhánh widget của dialog; cách đọc đúng là gì?
A. Đọc Theme.of bằng context ở trên MaterialApp gốc
B. Đọc Theme.of bằng context của widget không liên quan
C. Đọc Theme.of bằng context dưới Theme override tương ứng
D. Đọc Theme.of bằng context từ State không còn mounted
Đáp án đúng: C

Ứng dụng có light theme và dark theme, cần chuyển theo cài đặt hệ thống khi chưa có lựa chọn riêng; cấu hình nào phù hợp?
A. Đặt themeMode theo route hiện tại của Navigator
B. Đặt themeMode luôn là dark và cung cấp một theme
C. Đặt themeMode luôn là light và cung cấp hai theme
D. Đặt themeMode theo system và cung cấp hai theme
Đáp án đúng: D

Một nhóm đặt màu trực tiếp vào từng nút khiến dark mode có độ tương phản kém; hướng sửa nào phù hợp?
A. Dùng Opacity bằng không để bỏ trạng thái sai màu
B. Dùng semantic colors từ ColorScheme theo theme đang dùng
C. Dùng cùng một mã màu cứng cho cả theme sáng và tối
D. Dùng kích thước chữ lớn hơn để thay màu nút
Đáp án đúng: B

Người dùng tăng cỡ chữ hệ thống nhưng nhãn nút bị cắt vì khung cao cố định; cần kiểm tra gì?
A. Tắt MediaQuery để khóa mọi font ở kích thước cũ
B. Tôn trọng text scaling và điều chỉnh layout linh hoạt
C. Chỉ tăng icon mà giữ khung nhãn ở chiều cao cũ
D. Đổi toàn bộ Text thành FittedBox có kích thước cứng
Đáp án đúng: B

Một IconButton chỉ hiển thị biểu tượng khó hiểu với screen reader; cải tiến nào quan trọng?
A. Cung cấp tooltip hoặc semantics label mô tả hành động
B. Chỉ bọc IconButton bằng Opacity để tăng khả năng đọc
C. Chỉ đổi BoxFit của Icon để tăng khả năng đọc
D. Chỉ bọc IconButton trong Center để tăng khả năng đọc
Đáp án đúng: A

Một ô thao tác phải có hiệu ứng gợn mực Material khi chạm; widget nào phù hợp?
A. Dùng InkWell bên dưới Material ancestor phù hợp
B. Dùng Listener để tự sinh hiệu ứng ripple mặc định
C. Dùng AbsorbPointer để tự sinh hiệu ứng ripple
D. Dùng GestureDetector để tự sinh hiệu ứng ripple
Đáp án đúng: A

Một màn cần bắt sự kiện tap nhưng không cần hiệu ứng Material; widget nào phù hợp nhất?
A. Dùng SliverList để nhận callback tap trực tiếp
B. Dùng InkWell bắt buộc có Material ancestor
C. Dùng GestureDetector với callback onTap tương ứng
D. Dùng RepaintBoundary để nhận callback tap
Đáp án đúng: C

Một widget vừa nhận kéo ngang vừa nằm trong ScrollView kéo dọc; cơ chế nào quyết định recognizer thắng?
A. Element tree luôn cho parent nhận toàn bộ gesture
B. Focus tree luôn bỏ qua sự kiện pointer khi cuộn
C. Gesture arena phân giải các recognizer cạnh tranh
D. Render tree luôn cho con nhận toàn bộ gesture
Đáp án đúng: C

Một vùng trống của GestureDetector phải bắt được tap trong toàn bộ hộp của nó; thuộc tính nào phù hợp?
A. Đặt behavior thành BoxFit.cover cho toàn vùng chạm
B. Đặt behavior thành Clip.antiAliasWithSaveLayer
C. Đặt behavior thành HitTestBehavior.deferToChild
D. Đặt behavior thành HitTestBehavior.opaque
Đáp án đúng: D

Một popup cần ngăn người dùng chạm các control bên dưới, nhưng vẫn giữ bố cục; có thể dùng widget nào?
A. Dùng RepaintBoundary để chặn tất cả pointer
B. Dùng IgnorePointer để tự bắt mọi pointer vào vùng
C. Dùng AbsorbPointer quanh vùng con cần chặn pointer
D. Dùng AnimatedBuilder để chặn tất cả pointer
Đáp án đúng: C

Một màn cần theo dõi PointerDown và PointerMove thô trước khi diễn giải thành cử chỉ; widget nào phù hợp?
A. Dùng Listener để nhận sự kiện pointer cấp thấp
B. Dùng Hero để nhận sự kiện pointer khi kéo
C. Dùng InkWell để nhận toàn bộ PointerMove thô
D. Dùng GestureDetector chỉ để nhận sự kiện pointer thô
Đáp án đúng: A

Một thẻ cần đổi màu và bo góc mượt khi selected thay đổi, không cần điều khiển tiến độ thủ công; nên dùng gì?
A. Dùng SizedBox thường và đổi màu trong build
B. Dùng Container thường và gọi setState mỗi frame
C. Dùng RepaintBoundary thường để nội suy thuộc tính
D. Dùng AnimatedContainer với duration cho thuộc tính
Đáp án đúng: D

Hoạt ảnh phải chạy tiến lùi theo gesture kéo với tiến độ điều khiển được; công cụ nào phù hợp?
A. Dùng AnimatedOpacity chỉ nhận giá trị opacity cuối
B. Dùng Hero chỉ để chuyển giữa hai route khác nhau
C. Dùng AnimatedSwitcher chỉ để thay widget con cuối
D. Dùng AnimationController để điều khiển giá trị thời gian
Đáp án đúng: D

Một AnimationController cần đồng bộ tick với khả năng hiển thị của cây widget; cần cấp gì cho vsync?
A. Dùng TickerProvider từ State có mixin phù hợp
B. Dùng ScrollController từ State có mixin phù hợp
C. Dùng FocusNode bất kỳ của ứng dụng hiện tại
D. Dùng BuildContext bất kỳ của ứng dụng hiện tại
Đáp án đúng: A

Một màn đóng trong khi animation vẫn đang tick gây cảnh báo tài nguyên; bước đúng là gì?
A. Giữ controller trong biến static sau khi đóng màn
B. Gọi forward lại controller khi State bị dispose
C. Gọi repeat lên controller trước khi đổi route
D. Dispose AnimationController khi State bị dispose
Đáp án đúng: D

Một animation cần tăng độ mờ từ 0 đến 1 với nhịp ease-in-out; thành phần nào phù hợp?
A. Kết hợp GlobalKey với InheritedWidget để đổi nhịp
B. Kết hợp MediaQuery với ColorScheme để đổi nhịp
C. Kết hợp Tween với CurvedAnimation để đổi nhịp
D. Kết hợp LayoutBuilder với Navigator để đổi nhịp
Đáp án đúng: C

AnimatedSwitcher nhận hai Text cùng kiểu nhưng muốn chạy hiệu ứng thay thế theo giá trị; cần lưu ý gì?
A. Dùng key phân biệt con cũ và mới khi nội dung đổi
B. Dùng const Text để tự khởi chạy mọi transition
C. Dùng cùng key để buộc Text được xem là con mới
D. Dùng RepaintBoundary để tự khởi chạy transition
Đáp án đúng: A

Một hình sản phẩm bay mượt từ danh sách sang trang chi tiết khi điều hướng; cơ chế nào hỗ trợ?
A. Dùng Expanded để dịch chuyển widget qua hai route
B. Dùng Hero với tag tương ứng ở hai route
C. Dùng AnimatedContainer với context chung hai route
D. Dùng ValueNotifier để tạo chuyển động giữa route
Đáp án đúng: B

Một AnimatedBuilder dựng lại cây con rất lớn mỗi tick dù chỉ cần đổi transform; tối ưu nào phù hợp?
A. Tạo lại toàn bộ cây con trong builder ở mọi tick
B. Tạo GlobalKey mới cho phần con ở mọi tick
C. Đặt thêm một setState toàn màn ở mọi tick
D. Truyền phần con tĩnh qua tham số child của builder
Đáp án đúng: D

Ứng dụng chạy 60 FPS khi debug trên desktop nhưng cần đo frame time trên thiết bị thật; chế độ nào phù hợp?
A. Chạy hot reload liên tục để đo tốc độ phát hành
B. Chạy profile mode trên thiết bị đích rồi đo khung hình
C. Chạy flutter test thay toàn bộ kết quả GPU trên máy
D. Chạy debug mode trên máy mạnh để thay dữ liệu thật
Đáp án đúng: B

Một màn nhiều widget con tĩnh được dựng lại nhưng thao tác vẽ mới là nút thắt; kỹ thuật nào cô lập repaint có chọn lọc?
A. Dùng MediaQuery để xóa mọi thao tác vẽ cũ
B. Dùng GlobalKey mới mỗi frame để xóa repaint
C. Dùng ValueKey cho tất cả widget để xóa repaint
D. Dùng RepaintBoundary khi có ranh giới repaint phù hợp
Đáp án đúng: D

Trong build có vòng lặp xử lý ảnh đồng bộ tốn CPU, người dùng thấy giật khung hình; hướng sửa nào phù hợp?
A. Tăng số widget trong build để phân chia CPU tự động
B. Đưa việc tính nặng ra isolate hoặc luồng xử lý phù hợp
C. Dùng const trên Text để việc tính nặng chuyển sang GPU
D. Gọi setState liên tục để việc tính nặng kết thúc nhanh
Đáp án đúng: B

Đo frame time cho thấy raster thread vượt ngân sách còn UI thread ổn định; bước chẩn đoán nào phù hợp?
A. Kiểm tra chi phí paint, hiệu ứng và layer phía GPU
B. Chỉ kiểm tra số callback của setState trên UI thread
C. Chỉ kiểm tra số khối lệnh Dart trong initState
D. Chỉ kiểm tra dữ liệu validation trong TextField
Đáp án đúng: A

Danh sách ảnh tải ảnh gốc 4000 px để hiển thị thumbnail 100 px, gây tốn bộ nhớ; xử lý nào phù hợp?
A. Bọc mọi thumbnail bằng GlobalKey để giảm kích thước
B. Yêu cầu decode gần kích thước hiển thị khi có thể
C. Tăng cache toàn ảnh gốc cho mọi thumbnail cùng lúc
D. Đổi thành IntrinsicHeight để giảm kích thước decode
Đáp án đúng: B

Trong widget test, cách nào dựng cây widget cần kiểm tra lên môi trường giả lập?
A. Gọi tester.tap trước khi tạo cây widget kiểm tra
B. Gọi tester.ensureVisible mà không dựng cây widget
C. Gọi tester.pumpAndSettle mà không dựng cây widget
D. Gọi tester.pumpWidget với widget cần kiểm tra
Đáp án đúng: D

Sau tester.tap vào nút, một callback gọi setState nhưng expect đọc giao diện cũ; bước gì cần làm?
A. Gọi tester.pump để xử lý frame mới sau thao tác
B. Gọi tester.binding.reassemble để bỏ render frame
C. Gọi tester.resetState để tạo lại toàn bộ test
D. Gọi tester.runAsync cho mọi lần đọc Text đơn giản
Đáp án đúng: A

Một widget có animation lặp vô hạn, widget test gọi pumpAndSettle mãi rồi timeout; nguyên nhân nào đúng?
A. Không có WidgetTester nào hỗ trợ animation trong test
B. Không có TextFinder nào hoạt động trong WidgetTest
C. Không có thời điểm hết frame đã lập lịch để settle
D. Không có bất kỳ widget nào dùng được khi timer chạy
Đáp án đúng: C

Một trang có ba nút cùng nhãn Lưu, test cần bấm đúng nút của biểu mẫu thứ hai; cách tìm nào bền hơn?
A. Tìm text Lưu đầu tiên rồi giả định luôn đúng nút
B. Gắn key ổn định cho nút cần chọn và tìm theo key
C. Tìm theo index hiện tại của mọi node trong cây
D. Tìm nút ở tọa độ cố định của một màn hình duy nhất
Đáp án đúng: B

Nhóm dùng golden test ảnh widget và ảnh khác nhau giữa máy local và CI dù layout giống; cần kiểm soát gì?
A. Chỉ thay key của widget mà giữ mọi môi trường khác
B. Chỉ bật debugPrint để ảnh so sánh không còn lệch
C. Chỉ thêm một Future.delay trước khi chạy golden test
D. Kiểm soát font, môi trường render và kích thước test
Đáp án đúng: D

Widget cần hiển thị trạng thái loading rồi loaded sau Future, bài test nào phù hợp?
A. Gọi runApp thật trên thiết bị ở mỗi lần unit test
B. Gọi Future thật qua Internet và dựa vào thời gian tải
C. Điều khiển Future giả và pump từng bước để kiểm tra UI
D. Chỉ gọi constructor widget để kiểm tra mọi trạng thái
Đáp án đúng: C

Một nút chỉ có icon nhưng test cần xác nhận người dùng screen reader hiểu hành động; nên kiểm tra gì?
A. Kiểm tra mã màu của Icon thay cho nhãn semantics
B. Kiểm tra kích thước file ảnh biểu tượng hiển thị
C. Kiểm tra semantics label và hành động tương ứng
D. Kiểm tra tên biến của callback trong mã nguồn
Đáp án đúng: C
