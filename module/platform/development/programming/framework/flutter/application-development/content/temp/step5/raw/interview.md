Khi xây ứng dụng Flutter quản lý đơn hàng chạy trên Android, iOS và web, anh/chị sẽ phân chia thư mục theo tính năng và trách nhiệm của các lớp giao diện, nghiệp vụ, dữ liệu như thế nào?
Một dự án Flutter có nhiều màn hình dùng chung bộ lọc và danh sách đơn, anh/chị sẽ xác định ranh giới widget, state và service để tránh phụ thuộc vòng tròn giữa các tính năng ra sao?
Khi một màn hình Flutter ngày càng có nhiều điều kiện hiển thị, anh/chị sẽ quyết định tách widget nhỏ, tạo widget dùng chung hay giữ logic tại màn hình chính theo tiêu chí nào?
Anh/chị sẽ giải thích mối quan hệ giữa Widget, Element và RenderObject khi Flutter cập nhật giao diện, và cách hiểu đó hỗ trợ chẩn đoán trạng thái bị giữ sai như thế nào?
Một danh sách đơn thay đổi thứ tự sau khi lọc khiến ô ghi chú đang nhập chuyển sang đơn khác, anh/chị sẽ phân tích vai trò của Key và định danh phần tử trong cây widget như thế nào?
Khi lựa chọn giữa StatelessWidget và StatefulWidget cho màn hình nhập liệu, anh/chị sẽ xác định loại trạng thái cần sống cùng widget và loại trạng thái cần tách ra ngoài như thế nào?
Một widget gọi API trong build và tạo nhiều yêu cầu khi cha rebuild, anh/chị sẽ xác định vị trí khởi tạo tác vụ bất đồng bộ và bằng chứng kiểm thử việc rebuild ra sao?
Một StatefulWidget sử dụng initState, didUpdateWidget và dispose để theo dõi mã sản phẩm thay đổi, anh/chị sẽ thiết kế luồng tải dữ liệu và dọn tài nguyên ở từng mốc vòng đời như thế nào?
Khi phản hồi HTTP đến sau lúc người dùng đã rời màn hình, anh/chị sẽ kiểm tra mounted, hủy tác vụ và điều kiện cập nhật state để tránh thao tác trên widget đã dispose như thế nào?
Một màn hình có nhiều AnimationController và StreamSubscription nhưng bộ nhớ tăng sau mỗi lần điều hướng, anh/chị sẽ truy vết vòng đời tài nguyên và xác minh cleanup như thế nào?
Khi layout Flutter hiển thị ổn trên điện thoại nhỏ nhưng vỡ trên cửa sổ desktop rộng, anh/chị sẽ giải thích cơ chế constraints và cách thiết kế responsive theo kích thước thực tế như thế nào?
Một Row chứa tiêu đề dài và các nút hành động bị tràn trên Android khi tăng cỡ chữ hệ thống, anh/chị sẽ cân nhắc Expanded, Flexible, Wrap và thay đổi bố cục như thế nào?
Một màn hình dùng ListView bọc trong Column nhưng không có chiều cao hữu hạn, anh/chị sẽ điều tra lỗi constraint và lựa chọn cách bố trí vùng cuộn ra sao?
Khi danh sách 20.000 sản phẩm bị giật lúc cuộn, anh/chị sẽ so sánh ListView.builder, itemExtent, lazy construction và chi phí của từng item trong chiến lược tối ưu như thế nào?
Một trang hồ sơ phải thay đổi từ điều hướng đáy trên mobile sang thanh bên trên desktop, anh/chị sẽ xác định breakpoint và giữ logic điều hướng nhất quán qua các layout như thế nào?
Khi một giao diện Flutter cần tạo trải nghiệm phù hợp cả Material trên Android và Cupertino trên iOS, anh/chị sẽ phân biệt phần giao diện nên thích nghi theo nền tảng với phần cần thống nhất thương hiệu ra sao?
Một hệ thống cần cho người dùng chuyển chế độ sáng tối và thay đổi cỡ chữ mà không khởi động lại app, anh/chị sẽ tổ chức ThemeData, tài nguyên màu và trạng thái cài đặt như thế nào?
Khi ứng dụng hỗ trợ tiếng Việt, tiếng Anh và ngôn ngữ có văn bản từ phải sang trái, anh/chị sẽ thiết kế localization, định dạng ngày số và kiểm thử bố cục theo locale như thế nào?
Một màn hình trạng thái lỗi chỉ khác nhau bằng màu sắc, anh/chị sẽ áp dụng Semantics, nhãn và thứ tự focus để người dùng screen reader thao tác được ra sao?
Khi bàn phím ảo xuất hiện che nút lưu trong form trên thiết bị nhỏ, anh/chị sẽ xác định cách cuộn, xử lý insets và điều hướng focus giữa các trường như thế nào?
Một mẫu đăng ký nhiều bước có các trường phụ thuộc nhau, anh/chị sẽ quyết định nơi giữ trạng thái biểu mẫu và cách xác thực theo từng bước trước khi gửi server ra sao?
Khi người dùng nhập giá tiền theo locale hiện tại nhưng API chờ kiểu số chuẩn, anh/chị sẽ thiết kế conversion, validation và cách hiển thị lại giá trị không gây hiểu nhầm như thế nào?
Một form chỉnh sửa hồ sơ có dữ liệu nạp từ API sau khi người dùng đã bắt đầu gõ, anh/chị sẽ ngăn dữ liệu phản hồi muộn ghi đè các thay đổi chưa lưu như thế nào?
Khi form chứa danh sách dòng hàng thêm xóa động, anh/chị sẽ quản lý TextEditingController, FocusNode và định danh dòng để không rò tài nguyên hoặc ghép nhầm nội dung ra sao?
Một tính năng cần cảnh báo khi người dùng rời màn hình với dữ liệu chưa lưu, anh/chị sẽ kiểm soát nút Back, điều hướng bằng link và trường hợp app bị kết thúc như thế nào?
Khi nhiều trang cùng truy cập giỏ hàng, anh/chị sẽ so sánh trạng thái cục bộ trong StatefulWidget với trạng thái dùng chung do một lớp quản lý theo tiêu chí nào?
Một dự án cân nhắc ChangeNotifier, ValueNotifier, Stream và cơ chế quản lý trạng thái bên ngoài, anh/chị sẽ đưa ra tiêu chí lựa chọn theo độ phức tạp, phạm vi rebuild và khả năng kiểm thử ra sao?
Khi trạng thái danh sách được dùng qua nhiều route, anh/chị sẽ phân biệt state tạm của màn hình, state trong phiên và dữ liệu cần lưu bền vững giữa các lần mở ứng dụng như thế nào?
Một tính năng gửi yêu cầu tải dữ liệu khi bộ lọc đổi liên tiếp, anh/chị sẽ bảo đảm chỉ kết quả của truy vấn còn hiệu lực được hiển thị và phản hồi cũ không ghi đè như thế nào?
Một trang cần hiển thị trạng thái loading, rỗng, thành công, lỗi và dữ liệu cũ đang làm mới, anh/chị sẽ mô hình hóa các trạng thái và chuyển tiếp để tránh UI mâu thuẫn ra sao?
Khi một repository được dùng bởi nhiều màn hình nhưng có dữ liệu cache theo từng tài khoản, anh/chị sẽ tổ chức dependency injection, phạm vi sống và vô hiệu hóa cache khi đổi người dùng như thế nào?
Một ứng dụng Flutter mở nhiều cửa sổ trên desktop và có bộ lọc riêng ở mỗi cửa sổ, anh/chị sẽ phân chia trạng thái cửa sổ và trạng thái toàn ứng dụng ra sao?
Khi người dùng nhấn thông báo để mở trực tiếp trang chi tiết đơn ở trạng thái app chưa chạy, anh/chị sẽ tổ chức route, xác thực và phục hồi đích điều hướng sau đăng nhập như thế nào?
Một ứng dụng dùng Navigator với chuỗi push và pop qua nhiều màn hình khiến Back đưa người dùng về sai nơi, anh/chị sẽ phân tích navigation stack và cấu trúc điều hướng theo tính năng ra sao?
Khi thiết kế điều hướng khai báo qua Router API hoặc một giải pháp routing phù hợp, anh/chị sẽ kiểm tra sự nhất quán giữa URL trên web, deep link và Back của hệ điều hành như thế nào?
Một đường dẫn chi tiết đơn hàng chứa mã không tồn tại hoặc tài khoản không được phép xem, anh/chị sẽ xác định hành vi định tuyến và hiển thị lỗi mà không tiết lộ dữ liệu nhạy cảm ra sao?
Khi người dùng quay lại từ trang chỉnh sửa, danh sách đã lọc phải giữ vị trí cuộn và lựa chọn trước đó, anh/chị sẽ đặt trạng thái và chiến lược khôi phục trang như thế nào?
Một trang có nhiều tab, mỗi tab có lịch sử điều hướng riêng, anh/chị sẽ tổ chức nested navigation để chuyển tab không làm mất màn hình đang mở ra sao?
Khi ứng dụng được đưa vào nền rồi tiếp tục chạy, anh/chị sẽ dùng tín hiệu vòng đời ứng dụng để quyết định dữ liệu nào cần làm mới và tác vụ nào phải tạm dừng như thế nào?
Một tiến trình Android bị hệ điều hành kết thúc khi thiếu bộ nhớ, anh/chị sẽ phân biệt trạng thái có thể phục hồi với thông tin chỉ giữ trong RAM và kiểm thử khởi động lại ra sao?
Khi app đang tải tệp mà bị đưa vào nền trên iOS, anh/chị sẽ xem xét giới hạn xử lý nền của hệ điều hành và thiết kế trải nghiệm khôi phục tiến độ như thế nào?
Một ứng dụng đồng bộ khi kết nối mạng trở lại nhưng đôi lúc đã ngừng vì app bị tạm dừng, anh/chị sẽ tách phản ứng trong foreground với công việc nền do hệ điều hành quản lý như thế nào?
Khi app nhận một thông báo đẩy trong trạng thái foreground, background và terminated, anh/chị sẽ xây ma trận điều hướng và xử lý payload để tránh mở trùng màn hình như thế nào?
Một tính năng quét mã cần quyền camera nhưng người dùng từ chối lần đầu, anh/chị sẽ xác định thời điểm yêu cầu quyền, thông báo lý do và đường quay lại từ Settings như thế nào?
Khi quyền vị trí từng được cấp nhưng bị thu hồi giữa phiên, anh/chị sẽ cập nhật trạng thái UI và xử lý các thao tác đang chờ dữ liệu vị trí như thế nào?
Một plugin dùng tốt trên Android nhưng không triển khai cho web và desktop, anh/chị sẽ xác định khả năng hỗ trợ nền tảng, fallback và ranh giới sử dụng plugin ra sao?
Khi tích hợp một plugin bên thứ ba để chụp ảnh và chọn tệp, anh/chị sẽ đánh giá chất lượng bảo trì, quyền thiết bị, lifecycle và ảnh hưởng tới bản phát hành đa nền tảng như thế nào?
Một tính năng phải gọi API phần cứng native chưa có plugin phù hợp, anh/chị sẽ phân tích khi nào nên dùng platform channel và cách định nghĩa hợp đồng giữa Dart với Android hoặc iOS như thế nào?
Khi dữ liệu từ native gửi sang Dart qua MethodChannel có thể trả lỗi hoặc null, anh/chị sẽ thiết kế kiểu dữ liệu, mã lỗi và cách kiểm thử hai phía của hợp đồng ra sao?
Một cảm biến gửi luồng sự kiện liên tục qua EventChannel, nhưng khi rời màn hình dữ liệu vẫn được phát và gây hao pin, anh/chị sẽ quản lý subscription cùng vòng đời của phía native như thế nào?
Khi plugin native trả callback trên luồng khác với luồng giao diện, anh/chị sẽ phân tích ranh giới đồng bộ, backpressure và cách bảo đảm việc cập nhật UI an toàn ra sao?
Một ứng dụng đọc ảnh dung lượng lớn trên máy cấu hình thấp rồi xử lý bằng Dart khiến giao diện đóng băng, anh/chị sẽ đánh giá isolate, chi phí chuyển dữ liệu và giới hạn bộ nhớ như thế nào?
Khi Flutter web gọi API từ origin khác và bị lỗi preflight dù Android hoạt động, anh/chị sẽ phân biệt CORS trên trình duyệt với lỗi mạng hoặc chứng chỉ trong ứng dụng native ra sao?
Một API trả danh sách sản phẩm có schema thay đổi, anh/chị sẽ tổ chức lớp DTO, parse JSON và mapping sang model của ứng dụng để phát hiện dữ liệu không hợp lệ như thế nào?
Khi payload API có trường tùy chọn, giá trị null và enum mới chưa được app biết đến, anh/chị sẽ thiết kế giải mã và fallback để không làm hỏng toàn bộ màn hình ra sao?
Một màn hình tìm kiếm gửi nhiều yêu cầu HTTP khi người dùng gõ liên tiếp, anh/chị sẽ chọn debounce, cancel và trạng thái kết quả ra sao để giảm tải mà vẫn phản hồi nhanh?
Khi endpoint trả 401 lúc token hết hạn và nhiều request đồng thời đòi refresh token, anh/chị sẽ tổ chức hàng chờ yêu cầu và xử lý lỗi phiên như thế nào để tránh refresh trùng?
Một ứng dụng cần bảo vệ dữ liệu theo từng vai trò, anh/chị sẽ phân biệt việc ẩn nút trên Flutter với kiểm tra authorization thực sự ở API như thế nào?
Khi yêu cầu tạo đơn bị timeout sau khi server có thể đã ghi thành công, anh/chị sẽ xác định cách retry an toàn và xác nhận kết quả để tránh tạo trùng như thế nào?
Một ứng dụng nhận 429 hoặc lỗi 5xx trong lúc đồng bộ, anh/chị sẽ chọn điều kiện thử lại, backoff và giới hạn số lần thử mà không khóa giao diện ra sao?
Khi backend dùng phân trang theo cursor còn UI có cuộn vô hạn, anh/chị sẽ quản lý cursor, deduplication và trạng thái tải thêm khi bộ lọc đổi như thế nào?
Một màn hình tải tài liệu lớn cần hiển thị tiến độ và cho phép hủy, anh/chị sẽ thiết kế streaming, lưu tệp và kiểm tra dữ liệu còn lại sau khi hủy như thế nào?
Khi ứng dụng nhận nội dung có thể chứa thông tin cá nhân, anh/chị sẽ xác định cách ghi log request/response để hỗ trợ chẩn đoán mà không đưa token hay dữ liệu nhạy cảm vào log ra sao?
Một ứng dụng cho nhân viên làm việc nhiều ngày không có mạng, anh/chị sẽ phân loại dữ liệu chỉ cần cache và dữ liệu bắt buộc phải lưu bền vững trước khi triển khai offline như thế nào?
Khi lựa chọn giữa key-value storage và SQLite cho ứng dụng Flutter, anh/chị sẽ cân nhắc quan hệ dữ liệu, transaction, dung lượng, tìm kiếm và yêu cầu khôi phục ra sao?
Một ứng dụng lưu token trong cùng vùng lưu với chế độ sáng tối và bộ lọc giao diện, anh/chị sẽ xác định chính sách dùng secure storage và cách xử lý khi khóa mã hóa không còn đọc được như thế nào?
Một màn hình lưu bản nháp qua SQLite nhưng app bị kết thúc giữa lúc ghi danh sách nhiều dòng, anh/chị sẽ thiết kế transaction và kiểm tra toàn vẹn dữ liệu sau khi mở lại ra sao?
Khi nâng cấp app làm thay đổi cấu trúc database cục bộ, anh/chị sẽ lập kế hoạch migration và thử nghiệm trên các bản dữ liệu của người dùng từ nhiều phiên bản cũ như thế nào?
Một hàng đợi offline chứa thao tác tạo đơn và các dòng chi tiết phụ thuộc mã đơn, anh/chị sẽ bảo đảm thứ tự đồng bộ và xử lý lỗi giữa chừng như thế nào?
Khi request đồng bộ đã được server xử lý nhưng phản hồi bị mất, anh/chị sẽ thiết kế định danh yêu cầu và trạng thái hàng đợi để tránh gửi trùng tác vụ có tác dụng phụ ra sao?
Một bản ghi được sửa offline trên điện thoại trong khi đồng nghiệp sửa trên web, anh/chị sẽ xác định phiên bản dữ liệu, quy tắc hòa giải và cách yêu cầu người dùng giải quyết xung đột như thế nào?
Khi thiết bị có giờ hệ thống không chính xác, anh/chị sẽ giải thích vì sao không nên dựa hoàn toàn vào timestamp cục bộ để chọn bản ghi thắng trong đồng bộ ra sao?
Một người dùng xóa một phiếu khi offline nhưng dữ liệu phiếu cũ lại được API tải xuống trong đợt đồng bộ, anh/chị sẽ mô hình hóa dấu xóa và thứ tự hợp nhất để tránh phục hồi ngoài ý muốn như thế nào?
Khi Connectivity báo có Wi-Fi nhưng API không truy cập được vì captive portal hoặc mạng nội bộ bị chặn, anh/chị sẽ phân biệt trạng thái kết nối với trạng thái đồng bộ thành công như thế nào?
Một thiết bị có hàng nghìn thao tác chờ gửi sau nhiều tuần offline, anh/chị sẽ chọn kích thước batch, giới hạn đồng thời và cơ chế báo tiến độ để tránh làm treo ứng dụng như thế nào?
Khi người dùng đăng xuất tài khoản A rồi đăng nhập B trên cùng điện thoại, anh/chị sẽ xử lý cache, hàng đợi chưa đồng bộ và tệp đính kèm của A để tránh lẫn dữ liệu ra sao?
Một yêu cầu offline phụ thuộc vào danh mục sản phẩm đã bị khóa trong lúc mất mạng, anh/chị sẽ kiểm tra tính hợp lệ lúc đồng bộ và phản hồi lỗi theo từng bản ghi như thế nào?
Khi ứng dụng hiển thị giá hoặc tồn kho từ cache cũ, anh/chị sẽ phân biệt chức năng được phép xử lý offline với giao dịch bắt buộc xác minh số liệu mới nhất trước khi xác nhận như thế nào?
Một phiên bản ứng dụng mới thay đổi cấu trúc bản ghi trong hàng đợi offline, anh/chị sẽ thiết kế nâng cấp và rollback để các thao tác chưa gửi không bị mất hoặc hiểu sai như thế nào?
Khi cần kiểm thử một ViewModel có repository trả Future bất đồng bộ, anh/chị sẽ mô phỏng dữ liệu thành công, lỗi, độ trễ và phản hồi đến sai thứ tự để xác minh state như thế nào?
Một widget test của form đạt trên kích thước mặc định nhưng lỗi trên màn hình nhỏ và khi tăng text scale, anh/chị sẽ xây bộ kiểm thử bố cục và accessibility như thế nào?
Khi golden test của giao diện thất bại trên các môi trường có phông chữ hoặc mật độ điểm ảnh khác nhau, anh/chị sẽ xác định nguyên nhân và quy tắc ổn định môi trường kiểm thử ra sao?
Một chức năng plugin cần camera và vị trí, anh/chị sẽ phân biệt unit test với mock, integration test trên thiết bị và thử nghiệm quyền bị thu hồi như thế nào?
Khi kiểm thử luồng đăng nhập, tạo đơn, làm việc offline và đồng bộ sau khi có mạng, anh/chị sẽ xây fixture dữ liệu và tiêu chí kiểm tra đầu cuối để phát hiện mất hoặc tạo trùng đơn như thế nào?
Một bộ integration test Flutter chạy không ổn định do phụ thuộc mạng và dữ liệu dùng chung, anh/chị sẽ thiết kế cô lập dịch vụ, kiểm soát thời gian và reset dữ liệu giữa các lượt chạy như thế nào?
Khi build profile bị giật trong lúc cuộn danh sách nhưng debug mode còn chậm hơn nhiều, anh/chị sẽ chọn chế độ đo và giải thích sự khác biệt giữa debug, profile và release như thế nào?
Một màn hình Flutter trễ khi chuyển tab dù API đã trả nhanh, anh/chị sẽ sử dụng DevTools, timeline và số liệu frame để phân biệt chi phí build, layout, paint và rasterization ra sao?
Khi chỉ một thuộc tính nhỏ đổi mà rất nhiều widget rebuild, anh/chị sẽ xác định phạm vi lắng nghe state và đo hiệu quả của việc thu hẹp vùng cập nhật như thế nào?
Một trang có nhiều ảnh lớn gây giật và tăng RAM trên thiết bị cấu hình thấp, anh/chị sẽ kiểm tra cache ảnh, kích thước decode và vòng đời ảnh như thế nào?
Một biểu đồ phức tạp vẽ liên tục trong CustomPainter làm GPU tăng tải, anh/chị sẽ phân tích vùng cần repaint, caching và giới hạn khung hình như thế nào?
Khi thao tác giải mã dữ liệu lớn hoặc nén tệp chiếm nhiều CPU, anh/chị sẽ lựa chọn isolate hay xử lý theo lô và đo tác động lên độ trễ giao diện như thế nào?
Một đội phát triển muốn giảm kích thước bản Flutter Android, anh/chị sẽ phân tích asset, font, package, ABI và cấu hình build để xác minh thay đổi không làm mất chức năng ra sao?
Khi phát hành Android app bundle và iOS archive, anh/chị sẽ kiểm tra app identifier, version/build number, signing và quyền thiết bị cho từng nền tảng như thế nào?
Một dự án dùng nhiều môi trường staging và production, anh/chị sẽ tổ chức flavors, cấu hình API và quản lý secret trong build pipeline để tránh đưa thông tin nhạy cảm vào package như thế nào?
Khi Flutter web được triển khai dưới một subpath và tải lại deep link trả 404, anh/chị sẽ phân tích base href, routing và cấu hình fallback của web server như thế nào?
Một ứng dụng Flutter web hiển thị dữ liệu cũ sau phát hành do cache bundle hoặc service worker, anh/chị sẽ thiết kế quy trình kiểm tra phiên bản và làm mới tài nguyên như thế nào?
Một bản Flutter desktop chạy được trên máy phát triển nhưng lỗi khi cài trên máy người dùng sạch, anh/chị sẽ kiểm tra thư viện native, đường dẫn tệp và cách đóng gói phụ thuộc như thế nào?
Khi plugin native có hành vi khác nhau giữa Android, iOS và Windows, anh/chị sẽ xây ma trận thiết bị, hệ điều hành và phiên bản plugin để chặn lỗi trước phát hành như thế nào?
Một lần phát hành làm tăng crash trên một phiên bản Android nhưng không tái hiện trên máy kiểm thử, anh/chị sẽ thiết kế crash reporting và cách liên kết lỗi với build, nền tảng và dữ liệu đã được ẩn thông tin nhạy cảm ra sao?
Khi chuẩn bị bàn giao một ứng dụng Flutter đa nền tảng có lưu trữ ngoại tuyến, anh/chị sẽ yêu cầu bằng chứng kiểm thử, hướng dẫn nâng cấp dữ liệu, phục hồi đồng bộ và quy trình phát hành nào để đội vận hành tiếp nhận an toàn?
