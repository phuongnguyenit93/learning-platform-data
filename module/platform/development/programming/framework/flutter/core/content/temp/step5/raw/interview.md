Một ứng dụng Flutter nhận JSON từ API với các trường có thể vắng mặt, nhưng model Dart lại dùng toán tử khẳng định không null ở mọi nơi và thỉnh thoảng crash; bạn xác định ranh giới kiểm tra dữ liệu và thiết kế kiểu nullable thế nào?
Khi tạo model sản phẩm bất biến trong Dart, giao diện cần cập nhật duy nhất số lượng đặt hàng nhưng nhiều nơi sửa trực tiếp thuộc tính của cùng đối tượng; bạn tổ chức tạo bản sao trạng thái và so sánh giá trị ra sao?
Một hàm Dart trả về Future lấy danh sách ảnh và đôi lúc ném lỗi kết nối, nhưng mã gọi bỏ qua await rồi hiển thị danh sách rỗng như thành công; bạn mô hình hóa trạng thái bất đồng bộ và luồng bắt lỗi như thế nào?
Ứng dụng Flutter có các tác vụ đọc tệp, giải mã JSON và cập nhật UI, nhưng mọi công việc đều chạy trên isolate chính và thao tác cuộn bị giật; bạn phân biệt công việc I/O và CPU-bound để lựa chọn cách thực thi ra sao?
Một màn hình nhận dữ liệu liên tục qua Stream, nhưng sau khi người dùng rời màn hình vẫn có log sự kiện và tác vụ nền tiếp tục chạy; bạn xác định vòng đời subscription và cơ chế ngừng lắng nghe như thế nào?
Trong Dart, một danh sách được khai báo final nhưng các phần tử vẫn bị sửa từ nhiều callback, khiến widget hiển thị trạng thái ngoài dự kiến; bạn phân biệt ràng buộc tham chiếu với tính bất biến dữ liệu ra sao?
Một service Dart sử dụng late cho trường cấu hình, nhưng lệnh đầu tiên từ giao diện có thể chạy trước khi khởi tạo hoàn tất; bạn thiết kế hợp đồng khởi tạo và trạng thái chưa sẵn sàng như thế nào?
Một ứng dụng cần sắp xếp giao dịch theo số tiền và thời điểm nhưng comparator đôi khi không bắc cầu nên kết quả thay đổi giữa các lần tải; bạn xây quy tắc so sánh ổn định và kiểm thử dữ liệu biên ra sao?
Khi dùng extension method để định dạng giá tiền trên nhiều màn hình, mỗi nơi bắt đầu áp dụng một quy tắc làm tròn khác nhau, bạn quyết định vị trí đặt logic và hợp đồng định dạng có thể kiểm thử như thế nào?
Một luồng xử lý lỗi trong Dart bắt mọi exception rồi trả null, khiến UI không thể phân biệt thiếu dữ liệu, không có mạng và lỗi parse; bạn thiết kế kiểu kết quả và cách chuyển lỗi lên giao diện ra sao?
Ứng dụng cần truyền một cấu hình từ thư viện Dart bên ngoài vào widget nhưng cấu hình thay đổi theo môi trường, bạn phân tách dependency với giá trị mặc định để tiện kiểm thử và thay thế như thế nào?
Khi một Future tải dữ liệu hoàn tất sau lúc trang đã bị đóng, callback vẫn gọi thay đổi state trên widget không còn tồn tại; bạn kiểm tra mounted và quyền sở hữu tác vụ bất đồng bộ theo vòng đời như thế nào?
Một màn hình có ba loại thẻ dùng cùng dữ liệu nhưng giao diện khác nhau, nhóm phát triển lặp lại toàn bộ cây widget trong từng nơi; bạn chọn cách trích xuất widget con để cân bằng tái sử dụng và độ rõ ràng như thế nào?
Khi một widget cha rebuild vì đồng hồ thay đổi mỗi giây, hàng trăm widget con trông như bị tạo lại dù dữ liệu của chúng không đổi; bạn phân biệt tạo widget, cập nhật element và render để đánh giá chi phí thực tế ra sao?
Trong một danh sách thay đổi thứ tự, trạng thái checkbox lưu trong StatefulWidget chuyển sang dòng khác sau khi sắp xếp; bạn xác định vai trò của Key và cách chọn định danh ổn định như thế nào?
Một danh sách có các phần tử cùng loại và một phần tử bị chèn ở đầu, bạn so sánh hành vi bảo toàn state giữa widget không có Key, ValueKey và UniqueKey trong trường hợp này ra sao?
Ứng dụng cần dùng cùng một widget vừa ở màn hình chính vừa trong hộp thoại, nhưng widget đọc dữ liệu từ context của tổ tiên không tồn tại trong hộp thoại; bạn xác định dependency theo BuildContext và cách truyền dữ liệu ra sao?
Một StatefulWidget tạo TextEditingController ngay trong build nên nội dung ô nhập bị đặt lại khi người dùng thay đổi bộ lọc, bạn tổ chức khởi tạo và dispose controller theo vòng đời nào?
Một widget đang hiển thị sản phẩm có ID A, sau đó cha truyền sang ID B nhưng initState không chạy lại và dữ liệu cũ còn trên màn hình; bạn phản ứng với cấu hình mới trong didUpdateWidget như thế nào?
Một màn hình mở route mới rồi quay về, dữ liệu từ route trước vẫn được giữ trong state cục bộ dù nguồn sản phẩm đã thay đổi; bạn xác định điểm làm mới và trách nhiệm của từng widget như thế nào?
Một widget đăng ký listener với đối tượng thay đổi bên ngoài lúc khởi tạo, nhưng khi cha cấp đối tượng mới listener cũ vẫn hoạt động; bạn quản lý đăng ký lại trong vòng đời StatefulWidget như thế nào?
Một nút xác nhận bị giữ trạng thái đang tải sau khi parent thay đổi toàn bộ loại công việc, bạn lựa chọn gắn state với định danh nghiệp vụ hay cấp lại Key để reset theo chủ đích ra sao?
Khi muốn lưu vị trí cuộn của từng tab sau khi chuyển qua lại, bạn lựa chọn cơ chế bảo toàn state của scrollable và Key mà không giữ thừa toàn bộ màn hình như thế nào?
Một widget con cần báo thao tác chọn mục về cha nhưng đang sửa trực tiếp biến nội bộ của cha qua global reference, bạn tổ chức dữ liệu đi xuống và callback đi lên thế nào?
Hai màn hình có cùng header và thanh tìm kiếm, nhưng mỗi màn yêu cầu trạng thái focus khác nhau, bạn xác định phần giao diện nên tái sử dụng và phần trạng thái cần thuộc từng màn ra sao?
Trong một trang có nhiều widget con nhận đối tượng lớn, một thay đổi rất nhỏ làm toàn bộ cây hiển thị phụ thuộc vào object mới; bạn thiết kế ranh giới widget và nguồn dữ liệu để khoanh vùng rebuild ra sao?
Một widget hiển thị lỗi tải dữ liệu bằng cách thay toàn bộ màn hình, khiến nút Thử lại và trạng thái đã nhập bị mất; bạn mô hình hóa các nhánh loading, data, empty và error trong cây widget như thế nào?
Một đội phát triển muốn tạo widget chung cho mọi trường hợp đến mức API của widget có hàng chục tham số boolean, bạn đánh giá các dấu hiệu trừu tượng hóa quá mức và cách thiết kế component có mục tiêu rõ ra sao?
Một Row chứa nhãn sản phẩm rất dài cạnh hai nút và báo lỗi tràn pixel trên điện thoại hẹp, bạn dùng quy tắc constraints cùng Expanded hoặc Flexible để xác định phần nào được co giãn như thế nào?
Một Column chứa ListView không có chiều cao xác định khiến Flutter báo lỗi viewport được cấp chiều cao vô hạn, bạn xác định ràng buộc từ widget cha và bố trí không gian cuộn ra sao?
Một Container được đặt width rất lớn trong màn hình nhỏ nhưng vẫn bị ép theo chiều ngang, bạn phân biệt kích thước mong muốn của con với BoxConstraints mà cha truyền xuống như thế nào?
Một widget sử dụng IntrinsicHeight trên danh sách nhiều trăm phần tử để căn đều chiều cao, khiến layout chậm, bạn phân tích chi phí đo kích thước nội tại và lựa chọn bố cục thay thế ra sao?
Một trang biểu mẫu cuộn được trên điện thoại nhưng nút Gửi bị bàn phím ảo che khuất, bạn tổ chức SafeArea, inset bàn phím và vùng cuộn để bảo đảm thao tác cuối cùng như thế nào?
Một thiết kế sử dụng Stack với nhiều Positioned theo tọa độ cố định, nhưng ở máy tính bảng các điểm chạm lệch khỏi hình minh họa; bạn lựa chọn bố cục theo ràng buộc và tỷ lệ để tránh phụ thuộc kích thước như thế nào?
Một màn hình hiển thị hai cột trên tablet và một cột trên điện thoại, nhưng logic hiện tại chỉ kiểm tra tên loại thiết bị, bạn dùng kích thước sẵn có trong LayoutBuilder và điểm ngắt hợp lý ra sao?
Một ứng dụng thay đổi hướng màn hình làm lưới ảnh từ ba cột sang năm cột nhưng vị trí cuộn và mục đang chọn bị mất, bạn kết hợp bố cục thích ứng với bảo toàn trạng thái như thế nào?
Một màn hình có phần tiêu đề cố định và vùng danh sách cuộn, nhưng nested scroll gây hiện tượng hai khu vực cùng nhận cuộn bất thường; bạn phân tích cấu trúc scrollable và lựa chọn Sliver phù hợp ra sao?
Một ListView.builder tải từng phần tử nhưng việc dùng shrinkWrap trong một Column rất dài làm cuộn chậm; bạn đánh giá quan hệ giữa ràng buộc kích thước và chi phí layout của danh sách lười như thế nào?
Một GridView có chiều rộng thẻ tối thiểu cần giữ được trên nhiều kích thước cửa sổ, bạn quyết định tính số cột hay chiều rộng ô theo constraints để nội dung không bị bóp méo ra sao?
Một hình ảnh banner phải phủ kín khung trong khi ảnh gốc có tỷ lệ khác, khiến khuôn mặt trong ảnh bị cắt, bạn chọn BoxFit và điểm căn chỉnh dựa trên yêu cầu nội dung như thế nào?
Một giao diện chạy trên thiết bị có tai thỏ và thanh điều hướng hệ thống làm mất một phần nội dung dưới cạnh màn hình, bạn xác định cách phối hợp MediaQuery, SafeArea và layout ra sao?
Khi người dùng tăng cỡ chữ hệ thống, các hàng nút có chiều cao cứng bị cắt nhãn và vùng chạm giảm, bạn thiết kế bố cục hỗ trợ text scaling cùng kiểm thử khả năng tiếp cận ra sao?
Một hàng thẻ thông tin cần căn đáy các nút thao tác nhưng mô tả mỗi thẻ có độ dài khác nhau, bạn lựa chọn cấu trúc layout thay vì căn chỉnh bằng khoảng trống cứng như thế nào?
Một trang có thanh ứng dụng co giãn theo cuộn và danh sách nội dung phía dưới, bạn tổ chức CustomScrollView với sliver để phối hợp hiệu ứng và vùng hiển thị như thế nào?
Một bản đồ được đặt trong trang có cuộn dọc, người dùng kéo bản đồ lại làm cả trang cuộn theo, bạn phân tích sự tranh chấp gesture và cấu trúc cuộn lồng nhau ra sao?
Một theme Flutter định nghĩa màu chính cho toàn ứng dụng nhưng một số nút sử dụng màu cố định khiến chế độ tối khó đọc, bạn tổ chức ThemeData, ColorScheme và màu theo vai trò như thế nào?
Ứng dụng cần thay đổi cỡ chữ, kiểu chữ và độ đậm đồng nhất trên nhiều màn hình, bạn thiết kế TextTheme và hệ thống style cục bộ để không phân tán giá trị trình bày ra sao?
Một thư viện widget phải lấy màu theo ngữ cảnh mà không phụ thuộc trực tiếp vào biến toàn cục, bạn xác định cách dùng Theme.of và giới hạn của BuildContext khi cập nhật theme như thế nào?
Một tính năng cần màu trạng thái thành công, cảnh báo và lỗi ngoài các màu tiêu chuẩn, bạn thiết kế nguồn token trình bày nhất quán và cách sử dụng theme extension ra sao?
Một màn hình đổi theme khi người dùng bấm nút, nhưng các widget có màu được lưu trong initState vẫn giữ màu cũ, bạn xác định dữ liệu nào phải được dẫn xuất lại khi dependency của theme đổi như thế nào?
Một ứng dụng dùng chung theme giữa Android, iOS và desktop nhưng quy ước điều hướng và lựa chọn khác nhau, bạn đánh giá đâu là phần có thể dùng theme chung và đâu cần hành vi thích ứng theo nền tảng ra sao?
Một danh sách giao dịch hiển thị văn bản đỏ cho chi âm và xanh cho chi dương, nhưng người dùng khó phân biệt hai màu, bạn bổ sung tín hiệu phi màu sắc và kiểm tra độ tương phản như thế nào?
Một màn hình có button disabled gần như không nhìn thấy trên nền tối, bạn thiết kế trạng thái disabled, pressed và focused trong hệ thống theme để vẫn nhận biết được ra sao?
Một màn hình sử dụng IconButton chỉ có biểu tượng không kèm nhãn ngữ nghĩa, khiến trình đọc màn hình không xác định mục đích thao tác, bạn thiết kế tooltip và semantics như thế nào?
Một ứng dụng có nhiều trường nhập liệu, trong đó thông báo lỗi chỉ xuất hiện bằng thay đổi màu viền, bạn kiểm tra ngữ nghĩa lỗi, thứ tự focus và hỗ trợ điều hướng bằng bàn phím ra sao?
Một danh sách thiết lập có nhiều control sát nhau với vùng chạm nhỏ, người dùng thường kích hoạt sai mục trên điện thoại, bạn đánh giá kích thước vùng chạm và cách tăng diện tích tương tác như thế nào?
Khi xây một bộ component theo Material Design, các nhóm dùng màu và spacing khác nhau dù đều lấy từ ThemeData, bạn xác định quy tắc chuẩn hóa và kiểm thử nhất quán trình bày ra sao?
Một thẻ bấm được đặt trong ListTile có nút xóa riêng, thao tác bấm nút xóa đôi khi cũng mở chi tiết thẻ, bạn phân tích vùng nhận gesture và cách tách ý định tương tác như thế nào?
Một widget vừa hỗ trợ tap để chọn vừa hỗ trợ long press để mở menu, người dùng nhấn hơi lâu làm hành vi khác dự kiến, bạn giải thích gesture recognizer và cách thiết kế phản hồi rõ ràng ra sao?
Một màn hình có GestureDetector ở cha và con cùng nhận thao tác kéo ngang, nhưng chỉ một bên được gọi callback, bạn phân tích gesture arena và quy tắc phân xử như thế nào?
Một thẻ sản phẩm cần phản hồi nhấn bằng hiệu ứng gợn và giữ semantics của thao tác nhấn, bạn cân nhắc InkWell hoặc GestureDetector theo yêu cầu phản hồi hình ảnh và khả năng tiếp cận ra sao?
Một thanh trượt tùy chỉnh nhận pointer drag nhưng khi có nhiều ngón tay, giá trị nhảy bất thường do đọc vị trí của mọi pointer, bạn thiết kế quản lý pointer và giới hạn hành vi kéo như thế nào?
Một trò chơi mini trong Flutter cần phân biệt double tap và single tap, nhưng callback single tap chạy sớm làm thao tác double tap cũng bị tính một lần; bạn lựa chọn recognizer và thời điểm xử lý sự kiện ra sao?
Một danh sách có chức năng kéo để sắp xếp và nhấn để mở chi tiết, nhưng thao tác kéo bắt đầu quá dễ, bạn thiết kế ngưỡng nhận cử chỉ và phản hồi trực quan để giảm thao tác nhầm như thế nào?
Một màn hình có PageView nằm trong trang cuộn dọc, vuốt chéo đôi khi kích hoạt trang mới thay vì cuộn nội dung, bạn đánh giá xung đột hướng gesture và phương án kiểm thử ra sao?
Một nút thanh toán được người dùng nhấn liên tục trong khi request còn chạy, gây phát nhiều callback, bạn xác định trạng thái đang xử lý và cơ chế chống gửi trùng ở cả widget lẫn nghiệp vụ như thế nào?
Một widget phủ toàn màn hình để hiển thị loading nhưng lại cho phép chạm vào các control bên dưới, bạn thiết kế phạm vi chặn pointer và khả năng tương tác có chủ đích như thế nào?
Một màn hình vẽ các vùng chọn trên ảnh có biến đổi scale và translate, chạm vào vị trí hiển thị không tương ứng với vị trí vùng trong hệ tọa độ gốc, bạn chuyển đổi tọa độ sự kiện như thế nào?
Một thao tác kéo-thả vật phẩm giữa hai vùng trên màn hình có cảm giác chậm vì mỗi lần pointer di chuyển đều chạy xử lý dữ liệu nặng, bạn tách phản hồi kéo khỏi tính toán nghiệp vụ như thế nào?
Một widget hiển thị vòng tròn tiến độ khi tải dữ liệu nhưng muốn chuyển đổi mượt giữa hai mức phần trăm, bạn phân biệt hoạt ảnh implicit với explicit và lựa chọn công cụ theo nhu cầu điều khiển ra sao?
Một AnimatedContainer đổi màu và kích thước khi trạng thái chọn thay đổi, nhưng mỗi lần chuyển tiếp lại bắt đầu từ một giá trị sai do state bị tạo mới, bạn kiểm tra Key và vòng đời widget như thế nào?
Một hiệu ứng chuyển trang cần phối hợp độ mờ, dịch chuyển và độ phóng với cùng một tiến trình, bạn thiết kế AnimationController cùng Tween và curve để đồng bộ các hiệu ứng ra sao?
Một StatefulWidget tạo AnimationController nhưng sau khi người dùng mở và đóng màn hình nhiều lần, bộ nhớ và ticker tăng liên tục, bạn quản lý TickerProvider và dispose tài nguyên theo vòng đời thế nào?
Một hoạt ảnh cần chạy lặp khi màn hình đang hiển thị nhưng phải ngừng khi tab không còn được xem để tiết kiệm pin, bạn kiểm soát TickerMode và trạng thái hoạt động như thế nào?
Một chuyển động dùng Tween với điểm đầu cuối rõ ràng nhưng người dùng muốn cảm giác đàn hồi khi chạm giới hạn, bạn phân biệt animation dựa trên thời gian và chuyển động mô phỏng vật lý ra sao?
Khi animation di chuyển nhân vật chỉ cập nhật qua setState nhưng logic giá trị bị phụ thuộc tốc độ khung hình, bạn tách thời gian mô phỏng khỏi số khung vẽ để chuyển động ổn định như thế nào?
Một widget phát animation quá nhiều đối tượng và gây jank trên máy giá rẻ, bạn xác định phần công việc đang tốn ở build, layout, paint và compositing trước khi tối ưu ra sao?
Một giao diện hero animation giữa danh sách và chi tiết bị giật vì kích thước hai widget khác nhau và ảnh chưa được tải, bạn kiểm tra định danh Hero, trạng thái ảnh và ràng buộc bố cục như thế nào?
Một animation đổi kích thước card liên tục khiến các widget xung quanh phải layout lại mỗi khung hình, bạn cân nhắc chuyển đổi chỉ ảnh hưởng paint với chuyển đổi làm thay đổi layout theo các tiêu chí nào?
Một biểu đồ dùng CustomPainter vẽ hàng nghìn điểm trong mỗi khung hình dù dữ liệu không đổi, bạn thiết kế điều kiện shouldRepaint, caching và chuyển đổi dữ liệu để giảm công việc ra sao?
Một màn hình hiệu ứng quay chạy mượt ở 60 FPS nhưng khi đổi sang thiết bị tần số quét cao, nội dung thay đổi nhanh bất thường, bạn kiểm tra cách lấy thời gian từ ticker và tích lũy chuyển động như thế nào?
Một màn hình chọn màu dùng setState trên widget gốc mỗi lần kéo slider, khiến toàn bộ trang rebuild dù chỉ preview cần đổi, bạn xác định vùng state cục bộ nhỏ nhất cần cập nhật như thế nào?
Một biểu mẫu có nhiều trường được truyền qua constructor và một trường thay đổi dẫn tới tính toán lại toàn bộ nội dung, bạn sử dụng dữ liệu dẫn xuất và cách tổ chức state để hạn chế cập nhật ngoài phạm vi ra sao?
Một StatefulWidget giữ cả dữ liệu từ API và trạng thái UI tạm thời, nhưng khi người dùng mở lại màn hình dữ liệu hiển thị cũ không phù hợp, bạn phân biệt nguồn dữ liệu và state thuộc phiên hiển thị như thế nào?
Một Checkbox trong danh sách ban đầu được khởi tạo từ cấu hình cha, sau khi cấu hình cha đổi thì checkbox vẫn giữ giá trị trước đó, bạn phân biệt controlled và uncontrolled state ở widget con như thế nào?
Một ứng dụng lưu trạng thái mở rộng của từng mục trong danh sách theo chỉ số, sau khi lọc thì mục khác bị mở nhầm, bạn thiết kế khóa trạng thái cục bộ theo định danh nghiệp vụ thế nào?
Khi cần truyền chế độ hiển thị từ màn hình cha xuống nhiều cấp widget, bạn cân nhắc truyền tham số qua constructor và cơ chế inherited dependency theo quy mô cây như thế nào?
Một màn hình cần nghe trạng thái của ValueNotifier và cập nhật một phần giao diện, nhưng listener được thêm mỗi lần build làm callback tăng dần, bạn tổ chức đăng ký lắng nghe và dọn dẹp theo vòng đời ra sao?
Một component có hai bộ đếm độc lập được dùng nhiều lần trên cùng trang, nhưng cả hai lại chia sẻ biến static và không thể hoạt động riêng, bạn xác định phạm vi sở hữu state của từng widget như thế nào?
Một màn hình nhận kết quả trả về từ trang chọn địa chỉ, nhưng khi người dùng bấm Back hệ thống không có lựa chọn mới mà UI vẫn ghi đè địa chỉ cũ bằng null, bạn mô hình hóa các kết quả điều hướng như thế nào?
Một form có trạng thái chưa lưu và người dùng điều hướng ra khỏi trang, bạn xác định trách nhiệm hiển thị cảnh báo, luồng điều hướng và cách xử lý hành vi quay lại của hệ điều hành như thế nào?
Một trang nhập dữ liệu cần giữ văn bản đã gõ khi ứng dụng bị hệ điều hành hủy tiến trình, bạn phân biệt state tạm trong State object với state có thể phục hồi bằng cơ chế restoration như thế nào?
Một widget con cần kiểm tra quyền từ parent trước khi hiển thị hành động, nhưng quá trình tạo dependency tạo vòng tham chiếu giữa các component, bạn tái thiết kế dữ liệu đầu vào và callback như thế nào?
Một màn hình có cả FutureBuilder và StreamBuilder lồng nhau, mỗi lần parent rebuild lại tạo Future mới làm request bị gửi lại, bạn xác định vị trí tạo Future và cách giữ công việc bất đồng bộ ổn định ra sao?
Một FutureBuilder hiển thị spinner dù dữ liệu đã được cache vì Future bị tạo mới mỗi khi người dùng đổi theme, bạn kiểm tra vòng đời Future và phân biệt rebuild với thực hiện tác vụ lại ra sao?
Một StreamBuilder cập nhật giá cổ phiếu hàng chục lần mỗi giây khiến các widget không liên quan cũng thay đổi, bạn tách phạm vi lắng nghe và giới hạn tần suất trình bày để giảm chi phí khung hình như thế nào?
Một widget biểu diễn trạng thái loading, error và data bằng nhiều boolean độc lập và đôi khi hiển thị đồng thời spinner với thông báo lỗi, bạn chuyển sang mô hình trạng thái nhất quán theo những quy tắc nào?
Một tiến trình tải ảnh trả kết quả sau khi người dùng chọn ảnh khác, làm preview cũ ghi đè preview mới, bạn thiết kế định danh request và chính sách chấp nhận kết quả theo thời điểm như thế nào?
Một danh sách hiển thị 20.000 phần tử có thời gian mở rất chậm, bạn dùng ListView.builder hoặc cấu trúc tương đương cùng điều kiện tạo phần tử để kiểm tra mức độ dựng lười như thế nào?
Một giao diện bị giật nhưng nhật ký chỉ ghi FPS trung bình 60, bạn phân tích phân phối frame time và thời hạn khung hình tại 60 Hz hoặc 120 Hz để nhận ra jank như thế nào?
Khi ứng dụng cuộn danh sách ảnh chậm trên thiết bị Android cấu hình thấp, bạn phân biệt thời gian thực thi trên UI thread và raster thread bằng công cụ profiling của Flutter như thế nào?
Một widget có hoạt ảnh phức tạp bị chậm khi dùng debug build nhưng mượt hơn nhiều ở profile build, bạn xác định chế độ đo và cấu hình thử nghiệm nào để tránh kết luận sai hiệu năng như thế nào?
Một danh sách cập nhật trạng thái một dòng nhưng nhiều lớp widget bên ngoài bị đánh dấu cần build lại, bạn dùng widget rebuild profiling và DevTools để xác định nguồn thay đổi nào?
Một CustomPainter vẽ lại toàn màn hình khi một biểu tượng nhỏ nhấp nháy, bạn cân nhắc RepaintBoundary và cấu trúc lớp paint để giới hạn vùng vẽ lại như thế nào?
Một màn hình có nhiều lớp bóng đổ và hiệu ứng mờ, chi phí raster tăng mạnh dù số widget ít, bạn phân tích saveLayer, overdraw và chi phí compositing thế nào?
Một ứng dụng giải mã ảnh kích thước đầy đủ cho thumbnail 48 pixel và bị vượt bộ nhớ khi cuộn nhanh, bạn lựa chọn kích thước cache/giải mã ảnh và quản lý eviction dựa trên phép đo nào?
Một màn hình sử dụng ảnh nền lớn với hiệu ứng blur động, nhưng GPU bị quá tải trên thiết bị cũ, bạn xây phương án giảm chất lượng theo năng lực thiết bị mà vẫn giữ trọng tâm giao diện ra sao?
Một màn hình xây nhiều widget bằng hàm phụ trợ trả widget và cần kiểm soát phạm vi rebuild, bạn so sánh lợi ích tách thành widget riêng với chỉ tách hàm build theo tiêu chí nào?
Một tác vụ tính toán thống kê chạy hàng trăm mili giây ở isolate chính trước khi dựng biểu đồ, khiến tương tác đứng hình, bạn lựa chọn isolate nền và chiến lược chuyển dữ liệu để kiểm tra lợi ích thực tế ra sao?
Một giao diện thay đổi kích thước cửa sổ trên desktop làm layout mất nhiều thời gian mỗi khung hình, bạn thiết kế phép đo từ constraints đến layout của các thành phần và xác định nơi sử dụng widget đo nội tại quá mức như thế nào?
Một nhóm muốn dùng const cho mọi widget với hy vọng giải quyết tất cả tình trạng jank, bạn xác định khi nào const giảm tạo object và khi nào bottleneck thật nằm ở layout, paint hoặc xử lý dữ liệu ra sao?
Một ứng dụng có nhiều route mà bộ nhớ tăng sau mỗi lần chuyển qua lại, bạn kiểm tra vòng đời controller, stream subscription và image cache để phân biệt leak với cache hợp lệ như thế nào?
Một widget test chỉ kiểm tra có Text xuất hiện nhưng không kiểm tra callback nút Lưu, bạn xây phép thử tương tác tap và xác minh trạng thái UI biến đổi theo hành vi nào?
Một widget chứa TextField có validation hiển thị sau khi mất focus, bạn tổ chức pump, nhập dữ liệu, thay focus và kiểm tra văn bản lỗi trong widget test như thế nào?
Một nút Save vô hiệu hóa khi dữ liệu không hợp lệ và chuyển sang loading khi được bấm, bạn kiểm thử các giai đoạn enabled, disabled, loading và kết quả với điều kiện khởi tạo khác nhau ra sao?
Một hoạt ảnh chưa hoàn tất khi test gọi pumpAndSettle, nhưng widget có chuyển động lặp vô hạn làm bài test bị treo, bạn lựa chọn điều khiển thời gian và số khung cụ thể như thế nào?
Một widget test phụ thuộc vào đồng hồ thực khiến kết quả hiển thị ngày khác nhau giữa máy developer và CI, bạn tách nguồn thời gian và cấu hình locale trong test ra sao?
Một màn hình danh sách thay đổi thứ tự nhưng vẫn phải giữ trạng thái checkbox của đúng phần tử, bạn viết widget test tái sắp xếp dữ liệu và kiểm tra Key như thế nào?
Một widget test dùng dữ liệu mạng thật nên thất bại ngẫu nhiên khi CI bị chậm, bạn thay thế service bằng fake và mô phỏng các trạng thái loading, success, error theo thời gian kiểm soát được ra sao?
Một trường hợp layout tràn pixel chỉ xuất hiện trên màn hình nhỏ và khi người dùng tăng cỡ chữ, bạn cấu hình kích thước bề mặt test và text scale để tái hiện lỗi như thế nào?
Một widget nhận cử chỉ kéo trong khi nút con cũng nhận tap, bạn tạo tương tác trong widget test để xác nhận gesture arena phân xử đúng và không kích hoạt lệnh ngoài ý muốn ra sao?
Một animation kết hợp opacity và position phải luôn nằm trong khoảng hợp lệ, bạn điều khiển ticker ảo trong widget test và kiểm tra trạng thái ở các mốc chuyển tiếp như thế nào?
Một widget sử dụng Semantics để mô tả nút chỉ có icon nhưng trình đọc màn hình không nhận nhãn, bạn xây bài kiểm tra cây semantics và thứ tự tương tác như thế nào?
Một màn hình nhiều tab cần giữ vị trí cuộn sau khi đổi tab và quay lại, bạn thiết kế widget test chuyển tab, cuộn và xác minh offset được khôi phục như thế nào?
Một ứng dụng có theme sáng và tối, nhưng widget test chỉ kiểm tra đúng một theme làm lỗi tương phản không được phát hiện, bạn xây ma trận kiểm thử theme và kích thước màn hình ra sao?
Một widget phụ thuộc InheritedWidget cập nhật khi giá trị tổ tiên đổi, nhưng test chỉ gán dữ liệu lúc tạo nên không phát hiện lỗi làm mới, bạn thiết kế test thay dependency trong lúc cây đang hoạt động như thế nào?
Một lỗi chỉ xuất hiện khi route bị đóng giữa lúc Future đang chờ, bạn dùng điều khiển Future và thao tác điều hướng trong widget test để kiểm tra không setState sau dispose như thế nào?
Một đội phát triển tối ưu Flutter bằng việc giảm số dòng Dart nhưng không đo ảnh hưởng lên build, layout và raster, bạn thiết kế thí nghiệm trước-sau với frame timing và hành vi widget nhất quán như thế nào?
