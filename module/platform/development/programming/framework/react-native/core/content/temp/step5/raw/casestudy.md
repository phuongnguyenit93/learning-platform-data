Một nhóm thử thư viện camera mới trong Expo Go nhưng ứng dụng báo không tìm thấy native module, trong khi phần JavaScript biên dịch bình thường và bản development build của nhóm khác chạy được.
Dự án Expo thêm quyền truy cập ảnh và thay đổi plugin trong cấu hình, nhưng ứng dụng đã cài trên điện thoại vẫn sử dụng quyền cũ dù Metro bundler được tải lại nhiều lần.
Nhóm tạo hai bản Android cho staging và production bằng EAS Build, nhưng cả hai bản đều gọi API production vì giá trị môi trường được đọc ở thời điểm khác với nhóm dự kiến.
Một tính năng dùng native dependency mới hoạt động trên máy phát triển sau khi cài package, nhưng binary iOS cũ từ TestFlight vẫn báo thiếu module khi nhận cập nhật JavaScript.
Sau khi đổi tên file ảnh trong thư mục assets, Metro vẫn báo không tìm thấy asset ở một số máy; nhóm phát hiện đường dẫn import và cache bundler không giống nhau.
Ứng dụng React Native chạy đúng trên máy Mac nhưng bản Android không tải được ảnh từ tên tệp có chữ hoa chữ thường khác nhau, khiến một phần danh sách sản phẩm chỉ hiện placeholder.
Màn splash được giữ trong lúc tải dữ liệu đăng nhập, nhưng khi mở ứng dụng offline nó ở lại vô thời hạn vì luồng khởi tạo không bao giờ chuyển sang trạng thái kết thúc.
Một trang dùng phông chữ tải bất đồng bộ từ Expo Font, nhưng lúc mở ứng dụng Text đổi chiều cao hai lần và các nút bên dưới nhảy vị trí trước khi người dùng có thể chạm.
Nhóm bật Fast Refresh khi chỉnh logic màn hình nhập liệu, nhưng giá trị form cũ vẫn được giữ khiến lỗi trạng thái chỉ biến mất sau khi đóng hẳn ứng dụng.
Ứng dụng được mở từ deep link trên thiết bị thật, nhưng cấu hình scheme dùng trong Expo development không khớp bản build phát hành nên hệ điều hành mở trình duyệt thay vì ứng dụng.
Một View có flexDirection dạng row và hai Text dài; chữ ở phần tên sản phẩm tràn sang khu vực giá trên màn Android nhỏ dù cùng layout hiển thị đúng ở máy tính bảng.
Màn hình có header cố định và danh sách dài nằm trong View dùng flex, nhưng trên một dòng điện thoại phần cuối danh sách bị che dưới thanh thao tác vì các phần tử con không được phân bố chiều cao đúng.
Một thẻ sản phẩm đặt width theo tỷ lệ phần trăm bên trong ScrollView ngang, nhưng chiều rộng không ổn định khi xoay màn hình và các thẻ bị chồng lên nhau.
Form đăng nhập dùng KeyboardAvoidingView để tránh bàn phím, nhưng khi bàn phím mở trên Android nút đăng nhập vẫn bị che trong khi bản iOS dịch toàn bộ nội dung lên quá cao.
Nút đóng modal được đặt sát mép trên màn hình và nằm dưới vùng tai thỏ iPhone, trong khi cùng giao diện trên thiết bị Android không có phần khuyết vẫn sử dụng được.
Một trang dùng StatusBar với màu chữ sáng cố định, nhưng khi hệ điều hành chuyển dark mode thanh trạng thái bị mất tương phản với màu nền của màn đang hiển thị.
TextInput nhiều dòng cho phần ghi chú hiển thị chữ ở giữa ô trên Android nhưng ở phía trên trên iOS, khiến cùng một form có chiều cao và điểm đặt con trỏ khác nhau.
Người dùng tăng cỡ chữ hệ thống lên mức trợ năng khiến mô tả sản phẩm chiếm ba dòng, nhưng các nút có chiều cao cố định bị cắt nhãn và phần giá tràn khỏi thẻ.
Danh sách banner tải ảnh từ API có kích thước gốc khác nhau, nhưng component Image đặt cả width và height cố định nên ảnh sản phẩm bị méo khi chạy trên thiết bị dọc.
Một màn danh sách dài chứa nhiều ảnh từ mạng, nhưng cuộn nhanh trên điện thoại giá rẻ làm ảnh xuất hiện muộn và một số ô giữ hình cũ trong lúc dữ liệu item đã được tái sử dụng.
Một thẻ sản phẩm có Pressable bọc toàn bộ và nút yêu thích cũng là Pressable bên trong, khiến một lần chạm vào trái tim vừa đổi yêu thích vừa điều hướng sang chi tiết.
Nút xóa bản nháp được vẽ rất nhỏ cạnh ô tìm kiếm, làm người dùng khó chạm chính xác trên thiết bị màn hình lớn dù biểu tượng hiển thị rõ và không bị che.
Một biểu tượng kính lúp được dùng thay nút có nhãn văn bản, nhưng trình đọc màn hình chỉ thông báo phần tử không có tên nên người dùng không biết đây là thao tác tìm kiếm.
Trong modal xác nhận thanh toán, VoiceOver đọc phần tử phía sau modal trước các nút xác nhận và hủy, khiến người dùng điều hướng bàn phím trợ năng ra khỏi ngữ cảnh hiện tại.
Một màn dùng ScrollView bao ngoài FlatList để cùng cuộn phần bộ lọc và kết quả, làm cảnh báo nested virtualized list xuất hiện và hiệu năng giảm rõ khi dữ liệu lên hàng nghìn dòng.
FlatList dùng chỉ số mảng làm key cho các đơn hàng; sau khi lọc và sắp xếp, ô trạng thái chọn gắn nhầm vào đơn khác vì các phần tử bị tái sử dụng không đúng danh tính.
Một FlatList hiển thị dòng ngắn và dòng nhiều đoạn văn nhưng nhóm cấu hình getItemLayout theo chiều cao cố định, khiến scrollToIndex nhảy sai vị trí với các đơn hàng có ghi chú dài.
Trang sản phẩm dùng FlatList với số cột thay đổi khi xoay màn hình, nhưng các item vẫn giữ chiều rộng theo số cột trước và xuất hiện khoảng trống hoặc phần tử tràn khỏi mép.
Một nhóm thử tối ưu FlatList bằng windowSize rất nhỏ, nhưng khi người dùng cuộn nhanh trên Android các ô kết quả có khoảng trống trắng trong lúc dữ liệu chưa render kịp.
Ứng dụng dùng cùng một màu chữ xám cho nhãn phụ trong theme sáng và tối, khiến các đoạn thông tin quan trọng gần như không đọc được khi người dùng bật chế độ nền tối.
Ứng dụng dùng Expo Router với nhóm route cho đăng nhập và nhóm tab sau xác thực; khi người dùng mở lại app từ link sâu, trang cần đăng nhập chớp hiện trước khi trạng thái phiên được phục hồi.
Một màn chi tiết đơn hàng nhận tham số id từ route, nhưng sau khi chọn đơn thứ hai bằng điều hướng trong cùng stack, nội dung vẫn là đơn đầu do dữ liệu chỉ được nạp một lần khi mount.
Nhóm đặt dữ liệu toàn bộ object khách hàng vào route params để mở màn chi tiết, nhưng khi người dùng khởi động lại từ URL được chia sẻ màn mới không thể khôi phục object đó.
Hai navigator lồng nhau cùng khai báo tên màn hình Detail, khiến lời gọi navigate mở sai màn hoặc không tìm thấy route khi người dùng đi từ tab sản phẩm sang tab đơn hàng.
Người dùng mở modal chỉnh sửa địa chỉ rồi bấm Back trên Android; modal đóng nhưng form chưa lưu bị mất mà không có cảnh báo như khi bấm nút Hủy trên giao diện.
Màn xác nhận thanh toán được mở bằng push nhiều lần sau các lượt chạm liên tiếp, làm navigation stack chứa ba bản sao và người dùng phải bấm Back nhiều lần mới trở lại giỏ hàng.
Ứng dụng hoàn tất đăng nhập và thay tab chính nhưng vẫn giữ màn đăng nhập trong history, khiến người dùng bấm Back và nhìn thấy form đăng nhập có dữ liệu cũ.
Một khách hàng đăng xuất khi đang ở màn chi tiết tài khoản, nhưng state điều hướng cũ vẫn còn nên nút Back có thể trở lại giao diện chỉ dành cho người đã xác thực.
Người dùng chạm vào thông báo đẩy về đơn hàng khi app chưa khởi tạo xong; màn chi tiết được mở trước khi token đăng nhập và store được nạp nên hiện lỗi quyền truy cập.
Cùng một deep link sản phẩm hoạt động khi app đang mở nhưng khi khởi động lạnh chỉ vào trang chủ, do logic đọc URL ban đầu và listener URL lúc runtime được xử lý khác nhau.
Một tab danh sách sản phẩm được giữ mounted sau khi người dùng chuyển sang tab giỏ hàng, nhưng polling dữ liệu vẫn chạy và tiếp tục cập nhật bộ lọc của tab không còn hiển thị.
Màn danh sách cần tải lại khi người dùng quay lại từ màn sửa sản phẩm, nhưng effect chỉ chạy một lần lúc mount nên hiển thị thông tin cũ dù sửa đã thành công.
Trang tài liệu có nested stack trong một tab; nút Back phần cứng Android thoát ứng dụng thay vì trở về trang tài liệu trước vì state của navigator và handler BackHandler không nhất quán.
Một màn nhập biểu mẫu bị đẩy vào nền của stack khi mở chi tiết phụ, nhưng subscription bàn phím và event kích thước màn hình tiếp tục gắn nhiều lần mỗi lần màn lấy focus.
Ứng dụng hỗ trợ chuyển từ tab Trang chủ sang tab Tìm kiếm với query có sẵn, nhưng các route params được giữ lại khiến lần vào Tìm kiếm sau hiển thị từ khóa của lượt điều hướng trước.
Thanh tiêu đề lấy tên sản phẩm từ state được tải sau khi điều hướng, nhưng nút Back và tiêu đề cập nhật vào những thời điểm khác nhau gây nhấp nháy khi mạng chậm.
Một màn hình điều hướng sau khi hoàn tất upload ảnh từ promise, nhưng người dùng đã hủy upload và rời màn nên callback muộn mở bất ngờ một trang thành công trên màn khác.
Hai callback xác thực và thông báo đẩy cùng thay navigation state khi app resume, gây ra tình trạng trang chi tiết mở rồi lập tức bị chuyển về trang chủ dù phiên hợp lệ.
Màn sản phẩm dùng thanh tab trong stack và ghi nhớ vị trí cuộn FlatList, nhưng khi đổi bộ lọc rồi Back vị trí cũ trỏ vào item không còn tồn tại và giao diện trắng.
Một trang thanh toán nhận callback xác nhận từ trình duyệt ngoài, nhưng ứng dụng trở về từ link với cùng callback nhiều lần và lặp thao tác hoàn tất giao dịch.
Trên iOS, người dùng vuốt từ mép trái để quay lại khỏi form sửa dữ liệu, nhưng logic kiểm tra thay đổi chưa lưu chỉ gắn vào nút Back tùy biến nên không có cảnh báo.
Một điều hướng từ banner khuyến mại tới trang chi tiết phụ thuộc campaignId, nhưng link cũ từ email dẫn tới màn hình mới không còn route tương ứng và ứng dụng chỉ hiện trang trắng.
Ứng dụng thay theme sau khi chuyển route nhưng header của navigator vẫn giữ màu cũ, trong khi nội dung page đổi theme tức thì nên người dùng thấy thanh tiêu đề khó đọc.
Một màn hình nhập mã OTP hiển thị keyboard tự động khi focus, nhưng khi điều hướng trở lại từ trang trợ giúp keyboard che nút xác nhận do trạng thái focus và tránh bàn phím không được khôi phục.
Một tab chứa bản đồ với state người dùng lựa chọn pin; khi tab bị unmount theo tối ưu hiệu năng, quay lại bản đồ tất cả các lựa chọn biến mất mà không có yêu cầu reset.
Route chi tiết dùng màn loading khi đang lấy dữ liệu, nhưng network error làm navigation retry liên tục và đẩy thêm một route mới mỗi lần người dùng chọn Thử lại.
Một tính năng mở link chia sẻ có ký tự Unicode và dấu cách trong tham số tìm kiếm; dữ liệu nhận ở màn đích bị cắt hoặc giải mã hai lần khiến tên sản phẩm sai.
Ứng dụng có màn đăng nhập sinh trắc học và fallback mật khẩu; khi người dùng hủy xác thực sinh trắc rồi chuyển route, callback lỗi muộn lại bật modal trên màn chính.
Màn sản phẩm được mở từ cả tìm kiếm và lịch sử mua hàng; nút trở về luôn ép chuyển đến trang tìm kiếm nên người mở từ lịch sử không thể quay lại ngữ cảnh ban đầu.
Một thay đổi cấu trúc route của bản phát hành mới khiến URL liên kết trong email cũ không còn hoạt động, nhưng app không có luồng tương thích để đưa người dùng tới tài nguyên tương đương.
Một bộ đếm số lượng trong giỏ hàng được tăng hai lần rất nhanh từ cùng callback, nhưng màn hình chỉ tăng một vì hai lần setState cùng đọc giá trị count cũ trong closure.
Màn danh sách gọi API trong useEffect và đưa chính danh sách kết quả vào mảng dependency, khiến mỗi lần gán dữ liệu mới lại tạo request tiếp theo và vòng tải không dừng.
Hai tab cùng cần số lượng sản phẩm yêu thích nhưng mỗi tab tạo state cục bộ riêng, nên chạm nút yêu thích ở tab tìm kiếm không cập nhật bộ đếm của tab cá nhân.
Ứng dụng đặt một object cấu hình lớn vào Context và thay trường nhỏ khi bật thông báo, nhưng hầu hết component đọc context đều render lại dù không dùng trường đó.
Một Provider quản lý thông tin phiên được đặt bên trong từng màn của navigator, khiến chuyển màn làm state người dùng khởi tạo lại và giỏ hàng đang thao tác bị rỗng.
Reducer giỏ hàng sửa trực tiếp phần tử trong state rồi trả về cùng object, khiến một số selector và component không nhận biết thay đổi dù số lượng trong bộ nhớ đã khác.
Danh sách đơn hàng có bộ lọc trạng thái được tính từ state, nhưng màn hình lưu riêng cả dữ liệu gốc và danh sách đã lọc nên sau khi cập nhật đơn một trong hai mảng bị cũ.
Tổng tiền hiển thị được lưu như state độc lập ngoài mảng mặt hàng, làm thay đổi mã giảm giá cập nhật danh sách nhưng không cập nhật tổng ở thanh thanh toán.
Một nút đánh dấu yêu thích cập nhật lạc quan trên client rồi request thất bại, nhưng logic hoàn tác trả về snapshot cũ khiến cả thay đổi thành công của mặt hàng khác bị mất.
Ứng dụng lưu bản nháp biểu mẫu vào AsyncStorage ở mỗi lần người dùng gõ, nhưng nhiều thao tác ghi bất đồng bộ hoàn tất ngược thứ tự và khôi phục nội dung cũ sau khi mở lại.
TextInput địa chỉ nhận value từ state nhưng một callback format tự động cắt khoảng trắng sau mọi ký tự, khiến con trỏ nhảy về cuối và người dùng không sửa được giữa chuỗi.
Biểu mẫu tên tiếng Việt được chuẩn hóa ngay trên mỗi onChangeText, nhưng trong lúc gõ qua bộ nhập liệu tổ hợp dấu một số ký tự bị xóa hoặc đổi vị trí ngoài ý muốn.
Ô nhập số lượng mở bàn phím numeric trên iOS và Android, nhưng người dùng vẫn dán được dấu trừ và dấu thập phân vào trường chỉ cho phép số nguyên dương.
Form đặt hàng có checkbox đồng ý điều khoản; người dùng bỏ chọn sau khi đã điền thông tin nhưng nút Xác nhận vẫn enabled vì trạng thái hợp lệ không phụ thuộc vào checkbox mới nhất.
Trường tên đăng nhập kiểm tra trùng với server sau thời gian chờ; phản hồi của tên cũ đến muộn khiến trường tên mới bị đánh dấu là không hợp lệ dù server đã xác nhận tên mới.
Form cập nhật hồ sơ được khởi tạo với chuỗi rỗng rồi thay toàn bộ state từ API; khi dữ liệu về, các trường người dùng đã sửa trong thời gian chờ bị ghi đè mà không có cảnh báo.
Màn chỉnh sửa đơn hàng nhận giá trị mặc định từ route params, nhưng không làm mới state form khi chuyển sang đơn khác nên nội dung đơn đầu vẫn còn trong các TextInput.
Một form có nút Lưu trong thanh dưới; khi người dùng focus TextInput cuối cùng và bàn phím mở, nút Lưu bị che nên phải đóng bàn phím mới thực hiện được thao tác.
Biểu mẫu dài dùng ScrollView và tự cuộn đến trường đầu tiên bị lỗi, nhưng một trường nằm trong phần UI conditionally hidden khiến scrollTo không xác định đúng vị trí cần focus.
Nút Gửi yêu cầu tạo đơn có spinner nhưng không khóa thao tác trong thời gian chờ, nên các lần chạm rất nhanh sinh nhiều POST và server tạo nhiều đơn có cùng nội dung.
Màn tìm kiếm sản phẩm gọi fetch khi keyword đổi; response từ từ khóa đầu tới sau response cuối cùng và ghi đè danh sách dù ô tìm kiếm đang hiện một từ khóa khác.
Danh sách tin tức tải trang tiếp theo khi FlatList gần cuối; onEndReached phát nhiều lần trong lúc request đang chạy nên cùng cursor được gửi hai lần và bài viết bị lặp.
Một API dùng cursor phân trang nhưng backend xóa một phần tử giữa hai request, khiến logic nối danh sách không kiểm tra ID và kết quả hiển thị cùng bài viết ở hai trang.
Người dùng kéo để refresh trong lúc màn vẫn đang load more, khiến response phân trang cũ được append sau khi danh sách mới đã thay thế và thứ tự bài viết trở nên lộn xộn.
Ứng dụng offline cho phép thêm ghi chú và báo đã lưu, nhưng dữ liệu chỉ nằm trong state của component; khi hệ điều hành kết thúc tiến trình mọi ghi chú chưa đồng bộ đều biến mất.
Màn gửi ảnh chụp chứng từ hiển thị tiến độ upload, nhưng sau khi mất mạng progress dừng ở 90% và nút hủy không dọn được trạng thái hoặc file đang chờ gửi lại.
Một request tải thông tin tài khoản còn pending khi người dùng logout; callback hoàn tất vẫn cập nhật cache và hiển thị tên tài khoản cũ trên trang đăng nhập.
API trả số tiền dưới dạng chuỗi để tránh mất độ chính xác, nhưng code client tự chuyển thành Number rồi lưu trong state khiến các giá trị lớn bị làm tròn khi hiển thị đơn hàng.
Màn sản phẩm có ba trạng thái đang tải, không có kết quả và lỗi mạng nhưng chỉ dùng một giá trị null, khiến người dùng không phân biệt được cần thử lại hay thay bộ lọc.
Ứng dụng nhận lỗi trong một callback bất đồng bộ sau khi màn đã bị unmount, nhưng thông báo lỗi không gắn với request và xuất hiện trên màn khác khiến người dùng hiểu nhầm thao tác hiện tại thất bại.
Danh sách chat cho phép vuốt ngang từng dòng để lộ nút Xóa, nhưng khi người dùng cuộn dọc hơi lệch hướng mỗi dòng cũng mở thao tác vuốt và danh sách không cuộn mượt.
Một thẻ sản phẩm dùng PanResponder để kéo trên màn hình, nhưng sau khi bật bộ lọc giá tọa độ giới hạn vẫn là giá trị cũ do callback gesture giữ state ban đầu.
Màn ảnh dùng cử chỉ pinch để zoom trong khi cha là ScrollView, khiến hai recognizer cạnh tranh và ảnh bất ngờ trượt khi người dùng dùng hai ngón tay.
Một Swipeable row được tái sử dụng trong FlatList với key là vị trí, làm hàng mới hiển thị trạng thái mở nút Xóa của hàng vừa bị loại khỏi danh sách.
Nút ghi âm hỗ trợ nhấn giữ để bắt đầu và nhả để kết thúc, nhưng một lần chạm ngắn cũng làm bật trạng thái ghi âm vì xử lý onPress và long press không phân biệt được.
Người dùng double tap ảnh để thích, nhưng thao tác chạm thứ nhất cũng mở trang chi tiết qua handler của Pressable bọc ngoài trước khi gesture double tap được nhận diện.
Một bottom sheet có thể kéo xuống để đóng, nhưng trên iPhone phần tay cầm nằm quá gần chỉ báo Home nên cử chỉ hệ điều hành chiếm quyền và sheet không đóng.
Ảnh sản phẩm có pinch zoom quanh vị trí hai ngón tay, nhưng khi zoom hình luôn phóng từ góc trên trái khiến vùng người dùng muốn xem bị trôi khỏi màn.
Carousel ảnh hỗ trợ vuốt ngang ở trang có ScrollView dọc, nhưng khi xoay thiết bị các ngưỡng xác định hướng kéo không thay đổi nên hai loại cuộn chuyển đổi sai.
Một menu dạng drawer mở bằng vuốt từ mép trái và màn detail cũng cho vuốt quay lại, khiến cùng cử chỉ đưa người dùng về màn trước hoặc mở menu tùy tốc độ ngón tay.
Form dài cho phép kéo xuống để tắt bàn phím, nhưng gesture trên ScrollView đang chặn nhấn vào nút chọn ngày trong lúc bàn phím vẫn mở.
Một hiệu ứng đổi màu nền được viết bằng Animated API với native driver cho thuộc tính không được hỗ trợ, làm animation báo cảnh báo và không diễn ra giống bản chạy JS driver.
Giá trị Animated.Value được tạo mới mỗi lần component render do thay đổi số lượt thích, khiến hiệu ứng phóng to biểu tượng bị giật về mức đầu ở giữa chuyển động.
Màn xác nhận hoàn tất bắt đầu một animation lặp vô hạn, nhưng sau khi người dùng rời màn timer và callback vẫn tiếp tục hoạt động gây tiêu hao CPU nền.
Một worklet Reanimated đọc trực tiếp object cấu hình mới từ callback JS, nhưng khi người dùng đổi kích thước màn hiệu ứng vẫn sử dụng kích thước cũ ở phía UI thread.
Thanh tiến độ dùng shared value để animate đến phần trăm upload, nhưng khi yêu cầu cũ bị hủy và upload mới bắt đầu phần hiển thị tiếp tục tăng từ giá trị cũ.
Danh sách được thêm và xóa item kèm layout animation, nhưng mỗi item dùng key thay đổi theo thời gian nên toàn bộ danh sách nháy hoặc chạy lại hiệu ứng vào màn.
Ứng dụng có hiệu ứng chuyển trang kéo dài và người dùng bật Reduce Motion của hệ điều hành, nhưng màn hình vẫn chạy đầy đủ chuyển động làm họ khó chịu và khó theo dõi.
Một animation dựa trên setState ở mỗi frame của đồng hồ đếm ngược làm rất nhiều component render lại, khiến thao tác vuốt danh sách bị khựng trên điện thoại tầm thấp.
Một animation trượt tab dùng onLayout đo chiều rộng ban đầu, nhưng khi người dùng xoay màn hoặc đổi cỡ chữ, vạch chỉ tab vẫn dịch theo kích thước cũ.
Biểu tượng trạng thái đang đồng bộ quay liên tục khi app chuyển sang nền, nhưng lúc resume tốc độ quay tăng bất thường vì một vòng animation mới đã được tạo mà vòng cũ chưa dừng.
Nhóm cài react-native-gesture-handler nhưng một màn modal lồng trong navigation không nhận gesture trên Android, trong khi Pressable bình thường vẫn nhận chạm.
Một overlay mờ được đặt lên nội dung khi mở menu, nhưng sau khi menu đóng overlay trong suốt vẫn nhận touch và chặn tất cả nút bên dưới.
FlatList cuộn với vận tốc cao trong lúc người dùng chạm vào item mới, khiến cú chạm được hiểu nhầm là kết thúc cử chỉ cuộn và điều hướng sang một sản phẩm không định mở.
Hai nút nhỏ nằm sát nhau ở thanh hành động dùng hitSlop quá lớn nên vùng nhận chạm chồng nhau; một thao tác gần ranh giới cho kết quả khác trên Android và iOS.
Toast xác nhận lưu được animate trượt từ đáy màn, nhưng khi bàn phím hiện toast đè lên nút gửi và việc ẩn bàn phím làm vị trí toast nhảy bất ngờ.
Một màn biểu đồ chuyển động mượt khi dữ liệu nhỏ nhưng khựng rõ khi phản hồi API chứa hàng chục nghìn điểm vì việc parse JSON trên JS thread chiếm thời gian dài.
Một animation mờ dần và scale trên thẻ sản phẩm diễn ra cùng lúc với việc tính layout phức tạp, khiến FPS giảm mạnh ở thiết bị Android có CPU yếu khi danh sách nhiều item.
Người dùng kéo thanh âm lượng bằng gesture, nhưng các thay đổi nhanh đều được đưa vào state toàn app khiến màn Player render lại và làm nút điều khiển trượt không theo kịp ngón tay.
Một video trong carousel cho phép chạm để tạm dừng và vuốt để chuyển video, nhưng sự kiện tap đôi khi được phát khi người dùng bắt đầu swipe nên video dừng ngay trước khi chuyển item.
Bộ test React Native Testing Library cho nút Thêm giỏ hàng chỉ kiểm tra sự kiện onPress được gọi, nhưng không xác minh bộ đếm và danh sách đã đổi nên lỗi cập nhật state vẫn lọt qua.
Một test màn tìm kiếm chỉ mock phản hồi HTTP thành công tức thì, khiến lỗi response cũ tới sau response mới không được phát hiện dù người dùng thực tế nhập nhiều từ khóa nhanh.
Test kiểm tra thông báo lỗi ngay sau khi fireEvent.press trên nút Gửi nhưng chưa chờ cập nhật state và promise bất đồng bộ, nên kết quả lúc đạt lúc thất bại trên CI.
Một form dùng timer debounce để validate đầu vào; bộ kiểm thử Jest chạy fake timers nhưng không đẩy thời gian ảo đúng nhịp nên không quan sát được thông báo lỗi dự kiến.
Nhóm sử dụng snapshot test cho toàn bộ cây giao diện, nhưng mỗi lần thay theme hoặc thứ tự style đều tạo chênh lệch lớn trong snapshot mà không phản ánh lỗi tương tác của người dùng.
Một nút chỉ hiện biểu tượng và được test bằng testID, nên tất cả test đều đạt dù người dùng VoiceOver trên iPhone không nhận được tên chức năng khi đọc màn.
Ứng dụng có cử chỉ vuốt để xóa dòng trong FlatList, nhưng test chỉ gọi onPress của nút Xóa trực tiếp nên không kiểm tra được xung đột gesture với thao tác cuộn trên máy thật.
Bộ E2E chỉ chạy trên Android giả lập dùng bàn phím phần mềm mặc định, nhưng trên thiết bị Android thực nút Gửi bị che khi người dùng bật bàn phím có thanh gợi ý cao hơn.
Form OTP hoạt động trong simulator iOS nhưng trên iPhone thật việc chuyển focus giữa các ô khi dán toàn bộ mã xảy ra khác, làm người dùng phải nhập lại từng chữ số.
Một màn được kiểm thử ở độ phân giải chuẩn nhưng khi chạy trên máy tính bảng chế độ split-screen, panel bên phải tràn khỏi khung vì layout vẫn dùng Dimensions lấy từ lúc khởi tạo.
Ứng dụng chạy đúng khi có mạng ổn định, nhưng khi QA bật chế độ máy bay trong lúc lấy dữ liệu danh sách thì spinner đứng mãi mà không hiện lỗi hoặc cho phép thử lại.
Nhóm kiểm thử quyền truy cập ảnh trên Expo Go và cho rằng bản phát hành cũng sẽ hoạt động, nhưng binary release có manifest quyền khác nên hệ điều hành từ chối truy cập.
Một người dùng cấp quyền camera rồi thu hồi trong Settings khi app ở nền; khi quay lại màn quét camera vẫn báo đã sẵn sàng và chỉ văng khi thao tác chụp được thực hiện.
Component đăng ký AppState listener mỗi lần màn giám sát được mở, nhưng test chỉ mở một lần nên không phát hiện nhiều callback trùng sau hàng chục lượt vào ra màn.
Ứng dụng đang gửi biểu mẫu thì người dùng chuyển app sang nền; khi quay lại progress vẫn ở trạng thái đang gửi dù hệ điều hành đã chấm dứt tác vụ mạng trong thời gian chờ.
Một bản build Android nhận thông báo và mở route mới khi app đang đóng, nhưng lần khởi động lạnh chưa khôi phục state đăng nhập khiến màn chi tiết thoáng hiện dữ liệu sai.
Android có nút Back vật lý trong khi iOS dùng cử chỉ vuốt quay lại, nhưng bộ E2E chỉ thao tác nút Back tùy biến nên bỏ qua một đường rời biểu mẫu chưa lưu.
Ở một phiên bản Android hỗ trợ predictive back, màn hình sử dụng handler BackHandler cũ làm animation hệ thống và navigation stack hiển thị không đồng bộ khi quay lại từ chi tiết.
Một màn TextInput trên iOS tự mở bàn phím khi modal xuất hiện, nhưng khi modal được đóng nhanh bàn phím vẫn nằm trên màn và che khu vực thao tác của trang phía sau.
Test giao diện chạy ở một locale tiếng Anh nhưng sản phẩm triển khai nhiều ngôn ngữ; với chuỗi tiếng Đức và tiếng Việt dài hơn, nhãn nút bị cắt mà testID vẫn tìm thấy phần tử.
Một bài kiểm thử tăng cỡ chữ hệ thống không được đưa vào pipeline, khiến một màn xác nhận có hai nút nằm cùng hàng bị chồng lên nhau trên thiết bị dùng kích thước chữ trợ năng.
Nhóm tích hợp một package native chưa tương thích hoàn toàn với phiên bản React Native mới; bản Debug chạy được nhưng bản Release bật tối ưu hóa bị lỗi khi khởi tạo module.
Ứng dụng sử dụng tính năng JavaScript chỉ được hỗ trợ trong cấu hình engine mới, khiến bản Android cũ với engine không tương thích gặp lỗi runtime ở màn thanh toán.
Một màn cuộn có nhiều hình ảnh độ phân giải cao giữ cả buffer gốc và ảnh đã giải mã trong RAM, làm ứng dụng bị hệ điều hành tắt trên điện thoại Android ít bộ nhớ.
Một animation chuyển tab bị giật trên thiết bị thực dù simulator mượt, và profile cho thấy JS thread bận xử lý lọc danh sách mỗi khi người dùng chạm vào tab khác.
FlatList kết xuất hàng trăm phần tử có shadow và gradient nặng; các lần cuộn nhanh trên Android làm frame time tăng dù số request mạng đã được giảm về không.
Một người dùng di chuyển giữa hai tab có video và bản đồ hàng chục lần, sau đó RAM tăng đều và app bị hủy, nhưng kiểm thử chưa quan sát cleanup subscription và component giữ tham chiếu.
Nhóm triển khai cập nhật JavaScript qua Expo Updates nhưng gói mới sử dụng API native của một package chỉ có trong binary mới, khiến các máy chưa cập nhật qua cửa hàng bị lỗi màn chính.
Một bản build iOS được ký đúng nhưng thiết lập capability cho deep link chỉ tồn tại ở cấu hình phát triển, nên link sản phẩm không mở app trên bản phân phối cho người dùng.
Ứng dụng ghi log lỗi khi gửi form và vô tình kèm toàn bộ object người dùng cùng token vào hệ thống crash reporting, khiến nhóm bảo mật phát hiện dữ liệu nhạy cảm xuất hiện trong báo cáo.
