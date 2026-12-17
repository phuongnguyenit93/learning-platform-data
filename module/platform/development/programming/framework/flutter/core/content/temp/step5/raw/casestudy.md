Màn hình hồ sơ nhận tên người dùng có thể null từ bộ dữ liệu cũ, nhưng đoạn Dart dùng toán tử khẳng định không null khiến ứng dụng lỗi khi mở hồ sơ chưa hoàn thiện; nhóm cần đánh giá hợp đồng dữ liệu đầu vào.
Nhóm khai báo biến late để giữ cấu hình bộ lọc, nhưng một nhánh điều hướng đọc giá trị trước khi khởi tạo và gây lỗi chỉ ở lần mở màn hình đầu tiên; cần rà vòng đời và điều kiện gán giá trị.
Một cấu hình giao diện được khai báo bằng const nhưng cần thay đổi theo lựa chọn của người dùng, khiến nhóm nhầm lẫn giữa hằng số lúc biên dịch và đối tượng final có giá trị xác lập khi chạy.
Component giỏ hàng nhận một danh sách sản phẩm từ widget cha rồi sắp xếp trực tiếp danh sách đó, khiến thứ tự hiển thị ở màn hình khác cũng đổi; nhóm cần phân tích quyền sở hữu dữ liệu có thể thay đổi.
Một bản sao danh sách đơn hàng vẫn dùng chung đối tượng từng đơn, nên sửa số lượng trong bản nháp cũng làm dữ liệu đã xác nhận đổi theo; nhóm cần xác định mức độ sao chép cần thiết cho trạng thái tạm.
Dữ liệu API có trường số lượng lúc là số nguyên, lúc là chuỗi, nhưng giao diện chuyển kiểu trực tiếp nên lỗi lúc mở một số bản ghi; nhóm cần thiết kế chuyển đổi kiểu và xử lý trường hợp dữ liệu xấu.
Một hàm Dart xử lý kết quả tìm kiếm trả danh sách rỗng khi gặp exception, khiến màn hình không phân biệt được không có kết quả với tải thất bại; nhóm cần xác định cách biểu diễn kết quả và lỗi.
Ứng dụng lấy nhiều tệp cấu hình bất đồng bộ nhưng chỉ chờ tác vụ đầu rồi dựng màn hình, khiến các lựa chọn còn lại xuất hiện trễ hoặc bị ghi đè; nhóm cần rà hợp đồng Future và điểm chờ đồng bộ.
Một tính toán lọc hàng chục nghìn mục được gọi trên luồng giao diện và tạo đỉnh giật khi người dùng nhập từ khóa; nhóm cần xác định chi phí xử lý Dart và ranh giới công việc không nên chặn frame.
Nhóm dùng Map làm trạng thái chọn theo id nhưng một số id được nhập dạng số và số khác dạng chuỗi, khiến các mục giống nhau bị coi là khác; cần chuẩn hóa danh tính trước khi tạo widget.
Một màn hình sắp xếp giao dịch theo ngày từ chuỗi địa phương, làm thứ tự sai khi hai thiết bị dùng ngôn ngữ khác nhau; nhóm cần kiểm tra kiểu dữ liệu thời gian và tiêu chí so sánh ổn định.
Một callback tạo trong vòng lặp danh sách dùng nhầm biến từ ngữ cảnh bên ngoài, khiến nút Xóa luôn xóa phần tử cuối; nhóm cần xác minh dữ liệu được đóng gói vào từng callback khi tạo widget.
Một danh sách bộ lọc được chuyển từ Iterable sang List nhiều lần trong cùng một frame, làm số lần duyệt dữ liệu tăng bất ngờ; nhóm cần đo chi phí biểu thức lazy và thời điểm materialize.
Một trường dữ liệu nhập có giá trị chưa được xác thực nhưng được truyền thẳng vào nhiều widget con dưới kiểu dynamic, làm lỗi runtime xuất hiện xa nguồn; nhóm cần thiết kế hợp đồng kiểu rõ ràng hơn.
Một màn hình đơn giản được xây hoàn toàn bằng StatelessWidget dù trạng thái bật tắt chỉ dùng trong màn hình đó, khiến nhóm phải đưa cờ vào biến toàn cục; cần xác định phạm vi sở hữu trạng thái.
Người dùng nhấn thích sản phẩm nhưng icon không đổi vì giá trị Boolean chỉ được cập nhật bên trong widget mà không kích hoạt quy trình dựng lại; nhóm cần phân tích cơ chế thay đổi trạng thái cục bộ.
Một StatefulWidget khởi tạo dữ liệu theo id trong initState, nhưng khi widget cha truyền id khác mà giữ nguyên vị trí, màn hình vẫn hiển thị bản cũ; nhóm cần rà didUpdateWidget và danh tính phần tử.
Một widget đăng ký listener từ ValueNotifier trong initState rồi bị gỡ khỏi cây nhưng callback vẫn chạy, khiến trạng thái của màn hình đã đóng bị cập nhật; cần xem điểm hủy listener theo vòng đời.
Một màn hình tạo TextEditingController ngay trong build, khiến vị trí con trỏ và nội dung đang nhập bị reset mỗi lần bố cục cập nhật; nhóm cần xác định nơi khởi tạo và giải phóng controller.
Một màn hình dùng FocusNode cho ô tìm kiếm nhưng khi đóng dialog, bàn phím vẫn phản hồi sai và báo tham chiếu đã hủy; nhóm cần rà quyền sở hữu FocusNode và thời điểm dispose.
Khi kéo một mục trong danh sách có thể sắp xếp, trạng thái checkbox đi theo vị trí thay vì theo sản phẩm, làm mục được chọn bị đổi sau khi reorder; nhóm cần kiểm tra Key và ánh xạ state.
Một danh sách có hai mục dùng cùng ValueKey trong một nhóm con, khiến Flutter báo khóa trùng hoặc gắn Element sai; nhóm cần đánh giá phạm vi duy nhất của định danh widget.
Widget cha dùng UniqueKey mới trong mỗi lần build cho tất cả thẻ sản phẩm, khiến animation và trạng thái hàng bị tạo lại liên tục; nhóm cần đối chiếu danh tính ổn định với nhu cầu làm mới.
Một nhóm dùng GlobalKey để truy cập State của hàng trăm ô danh sách, làm logic khó theo dõi và tăng chi phí quản lý cây; cần phân tích khi nào phải dùng GlobalKey thay vì truyền dữ liệu.
Widget con phụ thuộc vào Theme từ context nhưng nhóm đọc theme ở một context nằm trên MaterialApp, gây giá trị không đúng hoặc thiếu; nhóm cần xác định vị trí BuildContext trong cây.
Một overlay mở từ nút trong danh sách cố truy cập ancestor bằng context đã bị hủy sau khi dữ liệu refresh, gây exception; nhóm cần kiểm tra mounted và vòng đời của context được giữ lại.
Nhóm tách một widget lớn thành các widget nhỏ nhưng truyền cùng một đối tượng trạng thái qua mọi cấp, khiến sửa dữ liệu ở con làm các vùng khác khó đoán; nhóm cần phân định hợp đồng input và output.
Một widget con thực hiện truy vấn hoặc tính toán nặng ngay trong build, nên mỗi lần người dùng tương tác nhỏ đều tái thực hiện công việc; nhóm cần tách tác dụng phụ khỏi pha dựng UI.
Màn hình dùng InheritedWidget để chia sẻ lựa chọn ngôn ngữ, nhưng chỉ một số widget phụ thuộc thay đổi khi cập nhật dữ liệu; nhóm cần xác minh điều kiện thông báo và cách đọc dependency.
Một tab có State riêng nhưng khi chuyển qua lại, trạng thái cuộn và bộ lọc mất ngoài ý muốn vì nhánh cây bị thay mới; nhóm cần đánh giá chính sách duy trì state theo vòng đời tab.
Một màn hình tạo nhiều widget có cùng kiểu và nội dung tương tự, nhưng sau khi đảo danh sách thì giá trị nhập bị trao đổi giữa các ô; nhóm cần phân tích cơ chế ghép Widget với Element.
Một callback async được tạo khi dialog còn mở nhưng chạy xong sau khi dialog đóng và gọi setState trên State đã dispose; nhóm cần xem kiểm tra mounted và ranh giới công việc còn hợp lệ.
Một widget hiển thị nội dung thay đổi bằng AnimatedSwitcher nhưng hai trạng thái dùng cùng kiểu và Key, khiến Flutter không nhận ra cần chuyển cảnh; nhóm cần xác định cách nhận diện child trước và sau.
Màn hình chi tiết mở nested Navigator riêng nhưng thao tác Back lại đóng cả màn hình cha, khiến luồng điều hướng lệch; nhóm cần phân tích phạm vi Navigator và context của thao tác quay lại.
Một Row chứa tên sản phẩm dài và nút mua, nhưng trên điện thoại nhỏ xuất hiện vạch cảnh báo overflow, dù trên tablet hoạt động đúng; nhóm cần phân tích ràng buộc chiều ngang và lựa chọn co giãn.
Một Column chứa danh sách ListView không có giới hạn chiều cao, gây lỗi unbounded height khi mở trang; nhóm cần truy ngược constraints từ cha đến viewport và giải pháp bố cục.
Một ListView được đặt trong SingleChildScrollView để cuộn cả trang, khiến nội dung không ổn định hoặc lỗi constraints; nhóm cần xác định vùng cuộn chính và bố cục danh sách phù hợp.
Một Expanded được đặt dưới Padding bên ngoài Flex thay vì là con hợp lệ của Row hoặc Column, tạo lỗi ParentDataWidget; nhóm cần kiểm tra quan hệ cấu trúc giữa các widget bố cục.
Một Container có width lớn hơn màn hình nhưng vẫn hiển thị bị ép nhỏ do constraints từ cha, khiến nhóm tưởng width luôn quyết định kích thước cuối; cần phân tích quy tắc truyền constraints.
Một Stack chứa nhãn Positioned ở vị trí tuyệt đối, nhưng khi đổi tỉ lệ màn hình nhãn che nút thao tác; nhóm cần đánh giá ràng buộc vị trí tương đối và khu vực hiển thị an toàn.
Một ảnh sản phẩm từ máy ảnh có tỉ lệ dọc nhưng thẻ hiển thị ngang, nên ảnh bị méo do áp cả width và height cứng; nhóm cần chọn cách giữ tỉ lệ và xử lý vùng bị cắt.
Các thẻ trong GridView dùng số cột cố định nên trên điện thoại nhỏ chữ tràn và trên tablet lại quá thưa; nhóm cần thiết kế số cột theo chiều rộng khả dụng.
Một trang hồ sơ dùng MediaQuery kích thước toàn màn hình để quyết định chiều rộng bảng, nhưng bảng chỉ chiếm nửa màn hình khi chia cửa sổ; nhóm cần dùng constraints thực tế của cha.
Một khối giao diện dùng IntrinsicHeight cho hàng trăm ô trong danh sách dài, khiến chi phí layout tăng đáng kể; nhóm cần kiểm tra phép đo nhiều lượt và nhu cầu chiều cao nội tại.
Một Column chứa nút Gửi ở cuối trang bị che khi bàn phím ảo mở, làm người dùng không hoàn thành biểu mẫu; nhóm cần kiểm tra resize, safe area và khả năng cuộn đến vùng đang nhập.
Một màn hình dùng SafeArea cho toàn trang nhưng thanh nền hình ảnh lại không phủ phần cạnh trên như thiết kế; nhóm cần xác định widget nào cần tránh vùng hệ thống và widget nào được phép phủ.
Một cảnh báo dùng Overlay nằm sát đáy nên bị thanh điều hướng hệ thống che trên một số thiết bị, nhóm cần đo inset và vùng an toàn thay vì cố định vị trí bằng pixel.
Một Text chứa chuỗi tiếng Việt rất dài không có khoảng trắng hợp lý, gây overflow dù ô chứa đã mở rộng; nhóm cần đánh giá wrap, maxLines và cơ chế cắt nội dung khi cần.
Một bảng thông tin dùng FittedBox để ép mọi dòng chữ vừa ô, khiến nhãn trên điện thoại nhỏ quá bé để đọc; nhóm cần xác định ranh giới giữa co giãn layout và khả năng truy cập.
Một Row có Expanded và Flexible dùng không nhất quán khiến nút xác nhận chiếm gần hết chiều ngang dù nội dung ngắn, nhóm cần rà flex factor và cách phân phối không gian còn lại.
Một màn hình có nhiều nested scroll view cùng cuộn theo một hướng khiến gesture cuộn bị tranh chấp và thanh vị trí không đúng; nhóm cần xác định chủ sở hữu từng vùng cuộn.
Một CustomScrollView kết hợp header cố định và danh sách dài nhưng header bị cuộn mất dù đặc tả cần bám trên cùng; nhóm cần phân tích vai trò của sliver và cách chúng nhận viewport.
Một thẻ thông báo nằm trong Stack sử dụng Positioned.fill nên lớp nền vô tình chặn click các nút bên dưới, nhóm cần rà kích thước hit-test và thứ tự lớp vẽ.
Nhóm thiết kế popup ở góc nút nhưng cố lấy vị trí RenderBox trước khi layout hoàn tất, khiến popup xuất hiện ở tọa độ sai; nhóm cần xác định thời điểm đo bố cục hợp lệ.
Một màn hình chuyển sang hướng ngang làm hàng nút bị cắt dù thiết bị đủ chỗ, vì bố cục dựa vào kích thước tính ở lần dựng ban đầu; nhóm cần phân tích tái layout theo constraints mới.
Ứng dụng đặt màu chữ trực tiếp ở từng Text thay vì dùng Theme, nên khi bật dark mode nhiều nhãn trở nên không đọc được; nhóm cần rà cách các widget kế thừa màu và typography.
Một nút nổi trong giao diện đặt màu nền theo ColorScheme nhưng biểu tượng lại dùng mã màu cứng, làm độ tương phản thấp với theme mới; nhóm cần tổ chức màu theo vai trò giao diện.
Ứng dụng hỗ trợ đổi chủ đề sáng/tối tại runtime, nhưng một số widget giữ màu tạo từ lần khởi tạo nên không đổi sau khi theme cập nhật; nhóm cần xác định cách lấy ThemeData theo context.
Một nhóm muốn thêm kiểu màu cho cảnh báo đặc thù nhưng dùng biến toàn cục không kết nối Theme, khiến hai thương hiệu dùng chung component khó thay thế; nhóm cần xem mô hình mở rộng chủ đề.
Một màn hình sử dụng TextTheme đúng trên thiết bị nhỏ nhưng chữ vỡ khi người dùng tăng text scale lớn, nhóm cần kết hợp typography, constraints và kiểm thử accessibility.
Các biểu tượng chỉ thay đổi màu để thể hiện trạng thái thành công hay lỗi, khiến người dùng có hạn chế nhận biết màu không phân biệt được; nhóm cần bổ sung tín hiệu và kiểm tra tương phản.
Một ButtonStyle áp dụng ở cấp theme nhưng màn hình đăng nhập ghi đè toàn bộ thuộc tính tại widget, khiến kích thước chạm khác các trang; nhóm cần rà ưu tiên cấu hình cục bộ và toàn cục.
Một widget hiển thị chuỗi trạng thái theo tiếng Việt nhưng khi đổi locale chỉ tiêu đề trang thay đổi, nhóm cần xác định phạm vi dữ liệu bản địa hóa và cơ chế cập nhật widget phụ thuộc.
Một đoạn văn trong ứng dụng có liên kết chạm từng phần nhưng TextSpan không có mô tả ngữ nghĩa rõ, khiến trình đọc màn hình khó thao tác; nhóm cần kiểm tra cấu trúc semantics cho nội dung.
Một danh sách nhóm nút thao tác có hit target rất nhỏ trên máy thật dù đường viền hiển thị rõ, nhóm cần đánh giá kích thước tương tác và cách các vùng chạm được phân phối.
Một hình ảnh sản phẩm có GestureDetector xử lý tap nhưng chỉ nhận chạm đúng vùng pixel được vẽ, khiến vùng trong suốt không bấm được; nhóm cần kiểm tra behavior và hit testing.
Một thẻ dùng InkWell để tạo hiệu ứng nhấn nhưng không thấy ripple trên nền được vẽ bởi widget khác, nhóm cần xác định vị trí Material và thứ tự lớp hình ảnh.
Một thẻ danh sách có cả onTap và một nút nhỏ onTap bên trong, nhưng nhấn nút con làm hành vi mở chi tiết không như mong đợi; nhóm cần phân tích gesture arena và vùng tương tác.
Màn hình có cả thao tác vuốt ngang đổi tab và vuốt ngang trên carousel ảnh, khiến người dùng không thể điều khiển ổn định; nhóm cần xem cách các recognizer cạnh tranh trong cử chỉ.
Một card đang kéo thả bị cuộn trang ở cùng thời điểm khi drag bắt đầu gần mép, nhóm cần phân biệt mục tiêu nhận thao tác và xử lý cạnh tranh giữa kéo và cuộn.
Người dùng chạm nhanh hai lần vào nút Mua khiến hai lần gọi callback và tạo thao tác lặp, nhóm cần xác định trạng thái đang xử lý và cơ chế ngăn thao tác trùng ở widget.
Một control cần phản hồi long press nhưng trên một số thiết bị người dùng chỉ thấy thao tác tap, nhóm cần kiểm tra ngưỡng thời gian, recognizer và phương pháp thử trên thiết bị.
Một lớp tải dữ liệu toàn màn hình đặt trên nội dung nhưng vẫn để người dùng chạm các nút bên dưới, nhóm cần lựa chọn cơ chế chặn pointer theo trạng thái tải.
Một giao diện đòi nút bị vô hiệu hóa vẫn hiển thị tooltip hướng dẫn, nhưng cơ chế vô hiệu hóa cũng ngăn toàn bộ cử chỉ; nhóm cần xác định cấu trúc nhận sự kiện của phần tử bao ngoài.
Một dialog bị đóng khi người dùng kéo từ cạnh màn hình, khiến thao tác đang nhập bị mất, nhóm cần kiểm tra cử chỉ hệ thống, route và quy tắc xác nhận thoát.
Một AnimatedContainer đổi đồng thời màu và kích thước khi người dùng chọn bộ lọc, nhưng bố cục danh sách giật vì nhiều thẻ cùng tạo chuyển động; nhóm cần xác định phạm vi animation phù hợp.
Một AnimatedOpacity làm icon biến mất nhưng vùng widget vẫn nhận tap dù người dùng không nhìn thấy, nhóm cần phân biệt vẽ trong suốt với hành vi hit-test.
Một nút dùng AnimationController để quay biểu tượng tải nhưng tiếp tục dùng tài nguyên sau khi màn hình bị đóng, nhóm cần xác định vòng đời ticker và thời điểm dispose.
Một component animation có controller nhưng thiếu nguồn vsync thích hợp, gây cảnh báo hoặc dùng tài nguyên không cần thiết; nhóm cần đánh giá cách ràng buộc ticker với vòng đời State.
Một hiệu ứng mở rộng card được chạy lại khi setState ở cha dù trạng thái mở không đổi, khiến chuyển động cứ khởi động lại; nhóm cần kiểm tra vị trí tạo controller và điều kiện kích hoạt.
Một animation có nhiều bước cần chạy theo nhịp khác nhau nhưng được thiết kế bằng nhiều timer rời rạc, khiến các bước lệch trên thiết bị yếu; nhóm cần xem cách phối hợp tiến trình animation.
Một AnimatedBuilder bọc cả trang lớn nhưng chỉ có icon nhỏ đổi góc quay, khiến mọi phần không liên quan bị dựng lại mỗi frame; nhóm cần thu hẹp cây phụ thuộc animation.
Một Hero animation giữa thẻ sản phẩm và trang chi tiết có hai widget cùng tag trong một route, làm chuyển trang lỗi; nhóm cần xác định định danh Hero theo phạm vi điều hướng.
Một màn hình chuyển cảnh Hero bị méo hình vì kích thước và BoxFit của ảnh ở hai đầu khác nhau quá nhiều, nhóm cần đánh giá tính liên tục của layout khi nội dung chuyển giữa route.
Một biểu đồ dựng bằng CustomPainter tự vẽ lại ở mỗi frame dù dữ liệu không đổi, làm raster thread tải cao; nhóm cần kiểm tra tín hiệu repaint và ranh giới vùng vẽ.
Một hiệu ứng bóng mờ và clip phức tạp được áp lên hàng trăm phần tử đang cuộn, khiến GPU frame time tăng mạnh; nhóm cần xem chi phí lớp vẽ và hiệu ứng từng thẻ.
Một chuỗi animation chạy liên tục khiến pumpAndSettle không bao giờ kết thúc trong widget test, nhóm cần xác định cách điều khiển thời gian và điểm dừng animation trong kiểm thử.
Một màn hình tổng quan gọi setState ở widget gốc mỗi khi đồng hồ cập nhật, khiến cây giao diện lớn dựng lại dù chỉ một Text đổi; nhóm cần đo phạm vi rebuild và tách trạng thái.
Một danh sách dùng widget hằng khi có thể nhưng các item vẫn dựng lại thường xuyên do danh tính phần tử biến động, nhóm cần phân biệt ảnh hưởng của const, key và cấu trúc cây.
Một ô sản phẩm gọi trực tiếp phương thức lọc và sắp xếp danh sách lớn trong build, làm thời gian build tăng ở mỗi lần cuộn; nhóm cần kiểm tra số lần dựng lại và tính toán dữ liệu dẫn xuất.
Một ListView tạo tất cả 5.000 thẻ ngay khi mở màn hình thay vì dựng theo nhu cầu, gây khựng và tốn bộ nhớ; nhóm cần xem sự khác biệt giữa widget con tĩnh và builder.
Một danh sách ảnh tải ảnh độ phân giải cao cho thumbnail nhỏ, khiến ứng dụng tăng RAM và bị hệ điều hành đóng khi cuộn dài; nhóm cần cân nhắc kích thước giải mã và vòng đời cache ảnh.
Trang thông tin có nhiều ranh giới repaint không cần thiết, làm số lớp vẽ tăng nhưng FPS không cải thiện; nhóm cần dùng công cụ đo để chọn vùng RepaintBoundary có ích.
Một widget hình nền dùng hiệu ứng blur toàn màn hình trong lúc danh sách cuộn, khiến raster time tăng dù build time thấp; nhóm cần phân biệt chi phí bố cục với chi phí raster hóa.
Ứng dụng chạy 60 FPS trung bình nhưng một số khung kéo dài 80 ms khi người dùng mở hộp thoại, nhóm cần đo phân phối frame time thay vì chỉ dựa vào FPS trung bình.
Trên Flutter DevTools, thời gian UI thread tăng khi dựng lại bảng dài nhưng raster thread còn dư, nhóm cần tìm nguồn tính toán hoặc bố cục trước khi tối ưu hiệu ứng đồ họa.
Một animation trông mượt trên emulator nhưng bị giật trên điện thoại cấu hình thấp, nhóm cần chạy profile mode trên thiết bị thật và so sánh thời gian build/raster theo ngân sách khung hình.
Một ứng dụng khởi động đúng trên thiết bị thường nhưng khi bật chữ lớn và giảm chuyển động theo hỗ trợ tiếp cận, một số animation và bố cục khó sử dụng; nhóm cần kiểm thử ngữ cảnh hệ thống.
Một màn hình dùng ValueNotifier cho số lượng hàng nhưng thay đổi nội dung của object mà không thay giá trị notifier, khiến UI không được thông báo; nhóm cần phân tích cách biểu diễn thay đổi state.
Một trạng thái lỗi dùng chung một biến Boolean với trạng thái không có dữ liệu, khiến thông điệp rỗng xuất hiện khi tải thất bại; nhóm cần tổ chức các trạng thái loại trừ nhau trong widget.
Một FutureBuilder nhận Future được tạo ngay mỗi lần build của cha, khiến request chạy lặp vô ích và loading chớp liên tục; nhóm cần xác định vòng đời Future theo danh tính dữ liệu.
Một StreamBuilder tiếp tục hiển thị dữ liệu từ luồng cũ khi bộ lọc đổi sang luồng mới, khiến người dùng nhìn thấy thông tin không thuộc bộ lọc hiện tại; nhóm cần rà trạng thái chuyển luồng.
Một form thay đổi trạng thái hợp lệ theo từng TextField nhưng nút Gửi chỉ cập nhật sau khi người dùng rời trường cuối; nhóm cần xác định thời điểm thông báo và mức sở hữu state.
Một bộ lọc có nhiều checkbox trong dialog, người dùng bấm Hủy nhưng các lựa chọn ngoài màn hình chính đã thay đổi; nhóm cần tách trạng thái nháp khỏi trạng thái được xác nhận.
Một nút lưu chuyển ngay sang trạng thái thành công trước khi thao tác async kết thúc, nên khi gặp lỗi giao diện báo trái ngược dữ liệu; nhóm cần thiết kế chu trình loading/success/failure.
Hai widget con cùng nhận danh sách chọn từ widget cha nhưng mỗi con tự sửa danh sách, làm số lượng lựa chọn hiện ở thanh tiêu đề không nhất quán; nhóm cần xác định nguồn sự thật của trạng thái.
Người dùng mở hai dialog tìm kiếm gần nhau, kết quả tác vụ của dialog cũ về sau làm thay đổi state của dialog mới; nhóm cần kiểm tra danh tính yêu cầu và vòng đời các callback.
Một ứng dụng tạo animation hoặc timer mỗi lần người dùng mở tab, nhưng không ngừng tài nguyên khi chuyển đi, làm số lần callback tăng dần; nhóm cần phối hợp State và dispose.
Một widget test bấm nút tăng số nhưng vẫn đọc số cũ ngay sau tap, vì chu kỳ dựng lại chưa hoàn tất; nhóm cần phân biệt thao tác gửi sự kiện với thời điểm pump khung hình.
Bộ test chỉ tìm nút theo nội dung Text nên sau bản dịch tiếng Anh không còn tìm thấy, dù hành vi không đổi; nhóm cần tổ chức định danh hoặc Semantics ổn định cho phần tử.
Một test dùng find.byType(TextField) nhưng màn hình có ba ô nhập, khiến lệnh nhập dữ liệu tác động ô sai; nhóm cần xác định finder đủ cụ thể và hợp đồng của form.
Widget test cuộn danh sách rồi bấm item chưa được dựng trong viewport, làm finder thất bại, nhóm cần tổ chức thao tác cuộn đến vị trí và chờ kết xuất phù hợp.
Một bài test kiểm tra callback của widget con qua mock nhưng bỏ qua dữ liệu đầu vào từ cha, nên không phát hiện chọn sai id sau reorder; nhóm cần kiểm tra cả dữ liệu render và sự kiện phát ra.
Một widget nhận Theme mới trong bài test nhưng vẫn được bọc bằng MaterialApp dùng theme mặc định, làm snapshot màu không phản ánh cấu hình cần thử; nhóm cần dựng môi trường test đúng.
Golden test chạy ổn định trên máy lập trình viên nhưng lệch ảnh trên CI do font và độ phân giải mô phỏng khác, nhóm cần xác định điều kiện render thống nhất cho kiểm thử giao diện.
Một bài widget test kiểm tra overflow trên màn hình nhỏ nhưng chỉ dùng kích thước mặc định lớn của test environment, nên lỗi thực tế không bị phát hiện; nhóm cần kiểm thử constraints thay đổi.
Test animation sử dụng thời gian thực để chờ chuyển cảnh, khiến kết quả phụ thuộc tốc độ máy CI; nhóm cần điều khiển từng bước thời gian bằng công cụ kiểm thử widget.
Một widget test đóng màn hình trong lúc Future vẫn chờ, sau đó callback gây exception nhưng test chỉ kiểm tra ảnh cuối; nhóm cần xác minh dọn dẹp State và tác vụ bất đồng bộ.
Widget chứa GestureDetector trong một vùng chồng lớp, bài test tap vào tọa độ gần viền nhưng không kích hoạt callback như mong đợi; nhóm cần đo hit-testing và vị trí thực của widget.
Một nhóm chỉ test đường thành công của biểu mẫu nên không phát hiện lỗi khi trường bắt buộc rỗng, nhóm cần xây trường hợp kiểm thử validation và thông báo lỗi ở cây widget.
Bài test kiểm tra nút vô hiệu hóa chỉ theo màu xám nhưng onPressed vẫn hoạt động, khiến có thể gửi thao tác trái quy tắc; nhóm cần kiểm thử hành vi khi chạm và trạng thái callback.
Một màn hình được thiết kế cho người dùng VoiceOver hoặc TalkBack nhưng nhãn và thứ tự đọc không đúng, nhóm cần dùng kiểm tra Semantics và thử trên cấu hình trợ năng phù hợp.
Một widget dùng provider trạng thái bên ngoài chưa được tạo trong test làm build thất bại, trong khi lỗi thực chất nằm ở cấu hình harness; nhóm cần xác định phạm vi test core và phụ thuộc cần giả lập.