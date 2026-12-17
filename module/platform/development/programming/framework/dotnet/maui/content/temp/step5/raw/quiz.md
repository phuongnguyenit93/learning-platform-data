Nhãn tổng tiền trong XAML không đổi sau khi ViewModel cập nhật thuộc tính; cách sửa phù hợp nhất là gì?
A. Gọi lại InitializeComponent sau mỗi lần sửa giá trị.
B. Phát PropertyChanged khi thuộc tính ViewModel đổi giá.
C. Đổi tên phần tử Label để ràng buộc được cập nhật.
D. Đặt lại NavigationPage sau mỗi lần nhập số tiền.
Đáp án đúng: B

Một CollectionView không tự hiện hàng mới khi thêm phần tử vào List đang bind; nên thay cấu trúc nào?
A. Dùng ObservableCollection để báo khi thêm phần tử.
B. Giữ List và gọi GC.Collect khi thêm phần tử mới.
C. Chuyển DataTemplate thành một ContentPage độc lập.
D. Đưa danh sách vào Preferences mỗi khi có phần tử.
Đáp án đúng: A

Trong XAML .NET MAUI, thiết lập x:DataType cho một DataTemplate mang lại lợi ích chính nào?
A. Kiểm tra kiểu ràng buộc lúc biên dịch và phát hiện lỗi.
B. Tự đồng bộ DataTemplate với máy chủ khi mất kết nối.
C. Thay thế toàn bộ BindingContext của ứng dụng đang chạy.
D. Cho phép DataTemplate tự tải dữ liệu qua HTTP khi hiển thị.
Đáp án đúng: A

Một biểu mẫu cần căn ba nhãn với ba ô nhập theo hàng và cột trên máy tính bảng; nên ưu tiên layout nào?
A. VerticalStackLayout với margin đo cứng cho từng nhãn.
B. FlexLayout với chiều rộng bằng nội dung từng phần tử.
C. Grid có định nghĩa hàng và cột để căn chỉnh ổn định.
D. AbsoluteLayout với tọa độ pixel riêng cho từng trường.
Đáp án đúng: C

Một tổng số lượng được tính từ nhiều dòng hàng đã chọn; dữ liệu dẫn xuất này nên được cập nhật thế nào?
A. Lưu một tổng riêng không cập nhật khi sửa từng dòng.
B. Tính lại tổng và báo đổi khi các dòng thay đổi.
C. Chỉ tính tổng một lần trong constructor của trang.
D. Cho mỗi Label tự ghi tổng mới vào toàn bộ danh sách.
Đáp án đúng: B

Mỗi ô CollectionView cần hiển thị tên của phần tử đang lặp; BindingContext trong DataTemplate thường là gì?
A. ViewModel của trang dù có hay không có ItemsSource.
B. AppShell của ứng dụng đang điều phối các route.
C. Đối tượng phần tử đang được hiển thị từ ItemsSource.
D. Dịch vụ singleton được đăng ký tại MauiProgram.
Đáp án đúng: C

Nút Lưu cần bị vô hiệu hóa khi form chưa hợp lệ; mô hình binding nào hỗ trợ cả thao tác lẫn điều kiện chạy?
A. Gắn sự kiện Clicked và đặt IsEnabled một lần lúc tạo.
B. Bind Command kèm CanExecute từ ViewModel của form.
C. Đặt tên nút giống tên phương thức lưu trong ViewModel.
D. Bind Text của Entry vào thuộc tính của nút Lưu.
Đáp án đúng: B

Một ô nhập cần hiện viền lỗi khi validation thất bại rồi trở lại bình thường; cách tổ chức nào phù hợp?
A. Tạo lại toàn bộ Application khi validation đổi.
B. Dùng điều hướng Shell để thay trang mỗi khi nhập.
C. Lưu màu viền trong tệp dữ liệu SQLite riêng.
D. Dùng VisualStateManager để chuyển trạng thái giao diện.
Đáp án đúng: D

Ứng dụng dùng Shell và muốn mở trang chi tiết từ mã đơn hàng trong danh sách; cách nào đúng?
A. Chỉ sửa tiêu đề AppShell và đọc lại trang hiện tại.
B. Tạo Window mới cho mỗi đơn và bỏ ngăn xếp cũ.
C. Đăng ký route và điều hướng bằng Shell.GoToAsync.
D. Gọi OnAppearing trực tiếp từ trang danh sách đơn.
Đáp án đúng: C

Khi mở chi tiết qua deep link mang ID hóa đơn, nhóm nên xử lý dữ liệu theo nguyên tắc nào?
A. Xác thực ID và quyền rồi tải hóa đơn từ nguồn tin cậy.
B. Tin dữ liệu đính kèm URL vì route thuộc chính ứng dụng.
C. Giữ toàn bộ hóa đơn trong tên route để khỏi gọi API.
D. Bỏ kiểm tra tài khoản nếu AppShell đã được khởi tạo.
Đáp án đúng: A

Sau khi đăng xuất, nút Back vẫn mở được trang đặt hàng cũ thuộc tài khoản trước; cách khắc phục nào phù hợp?
A. Ẩn thanh tiêu đề mà giữ nguyên lịch sử điều hướng.
B. Chỉ đổi tên trang đăng nhập để route cũ không khớp.
C. Lưu email mới vào Preferences mà giữ ViewModel cũ.
D. Xóa trạng thái phiên và đặt lại ngăn xếp điều hướng.
Đáp án đúng: D

Ứng dụng có nhiều tab, mỗi tab cần giữ lịch sử truy cập riêng; cách bố trí nào phù hợp nhất?
A. Giữ một biến trang hiện tại dùng chung cho mọi tab.
B. Dùng cấu trúc tab trong Shell với điều hướng phù hợp.
C. Dựng một trang mới mỗi lần chuyển tab để tránh bộ nhớ.
D. Đưa lịch sử điều hướng vào một Label ẩn trên trang.
Đáp án đúng: B

OnAppearing bị gọi nhiều lần khiến trang danh sách phát yêu cầu API chồng nhau; nên thay đổi gì?
A. Gọi lại constructor của trang trước mỗi lần tải lại.
B. Chặn tải trùng và quản lý hủy hoặc phiên yêu cầu cũ.
C. Đổi toàn bộ binding sang OneTime để giảm yêu cầu.
D. Chỉ dùng Task.Delay trước mỗi lần gọi API trong trang.
Đáp án đúng: B

Ứng dụng trở lại foreground sau một giờ; sự kiện vòng đời nào phù hợp để kiểm tra cần làm mới dữ liệu?
A. Chỉ chờ constructor của ContentPage được gọi lại.
B. Chỉ dựa vào lần thay đổi tên tab được chọn.
C. Theo dõi trạng thái Window.Resumed và dữ liệu đã cũ.
D. Xóa mọi tệp trong AppDataDirectory khi ứng dụng trở lại.
Đáp án đúng: C

Mỗi trang chỉnh sửa cần trạng thái nhập riêng, trong khi dịch vụ phiên đăng nhập phải được chia sẻ; đăng ký DI nên thế nào?
A. ViewModel transient, dịch vụ phiên dùng singleton.
B. Toàn bộ ViewModel đều là singleton bất kể trạng thái nhập.
C. Mỗi lần mở trang tạo dịch vụ phiên mới từ đầu.
D. Dùng cùng một Page singleton cho mọi biểu mẫu nhập.
Đáp án đúng: A

Người dùng rời trang trong lúc tải chi tiết, phản hồi cũ vẫn đến và ghi đè màn mới; giải pháp nào phù hợp?
A. Tắt kiểm tra lỗi HTTP để tác vụ hoàn thành nhanh.
B. Lưu mọi phản hồi vào cùng một biến toàn cục.
C. Hủy yêu cầu cũ và bỏ kết quả không còn hợp lệ.
D. Chỉ thêm một khoảng chờ trước khi điều hướng.
Đáp án đúng: C

Trước khi bật chức năng chụp ảnh, ứng dụng MAUI cần xử lý quyền camera như thế nào?
A. Tự giả định có quyền nếu chạy trên iOS hoặc Android.
B. Kiểm tra, xin quyền và xử lý trạng thái từ chối.
C. Chỉ khai báo permission trong ViewModel rồi dùng camera.
D. Yêu cầu quyền tệp dữ liệu thay cho quyền truy cập camera.
Đáp án đúng: B

Người dùng đã từ chối vĩnh viễn quyền vị trí trên thiết bị; ứng dụng nên phản ứng thế nào?
A. Cung cấp cách nhập thay thế và hướng dẫn mở Settings.
B. Tự bật lại quyền bằng API vị trí trong ứng dụng.
C. Liên tục bật hộp xin quyền đến khi người dùng đồng ý.
D. Xóa cache của ứng dụng để quyền được cấp trở lại.
Đáp án đúng: A

Tính năng camera chạy trên Android nhưng không xin được quyền trên iOS; nhóm cần kiểm tra nơi nào?
A. File XAML của trang và định nghĩa hàng trong Grid.
B. Quy tắc chọn font của giao diện theo Theme.
C. Danh sách route và thứ tự trang trong Shell.
D. Khai báo mục đích sử dụng camera trong Info.plist.
Đáp án đúng: D

Ứng dụng cho người dùng chọn một tệp PDF đã có trên điện thoại; API MAUI phù hợp nhất là gì?
A. FilePicker với bộ lọc kiểu tệp được chấp nhận.
B. MediaPicker để chụp ảnh bằng camera phía sau.
C. Preferences để tìm tệp theo khóa cài đặt trước.
D. Clipboard để đọc đường dẫn tệp từ vùng nhớ tạm.
Đáp án đúng: A

Một màn cần chụp ảnh tài liệu mới thay vì chọn file có sẵn; nên ưu tiên dịch vụ nào?
A. MediaPicker và xử lý quyền cùng khả năng camera.
B. SecureStorage để nhận dữ liệu ảnh từ máy ảnh.
C. Clipboard để lấy ảnh chụp tự động từ hệ điều hành.
D. FilePicker chỉ tải tệp đang lưu trong thư mục app.
Đáp án đúng: A

Thư viện mã cần đọc một khả năng gốc chỉ có ở Android; nên giữ giao diện dùng chung bằng cách nào?
A. Chèn mã Android trực tiếp vào từng trang XAML chung.
B. Thay mọi ViewModel bằng một Activity Android gốc.
C. Dùng abstraction và triển khai riêng theo nền tảng.
D. Gọi API Android trên iOS rồi bắt ngoại lệ runtime.
Đáp án đúng: C

Một layout tốt trên điện thoại nhưng chật trên tablet; kỹ thuật MAUI nào cho phép thay bố cục theo kích cỡ?
A. Khóa WidthRequest theo kích thước điện thoại thử.
B. Chỉ tăng kích thước phông chữ trên màn hình lớn.
C. Dùng kích cỡ cửa sổ và visual states thích ứng.
D. Dùng cùng tọa độ tuyệt đối cho mọi loại thiết bị.
Đáp án đúng: C

Nút xác nhận nằm quá sát phần cắt màn hình trên iPhone; cần xử lý cách đặt nội dung nào?
A. Tăng margin cố định giống nhau cho mọi thiết bị.
B. Cắt phần trên View để tránh trùng với status bar.
C. Bật chế độ ngang toàn màn hình cho mọi trang.
D. Tính vùng an toàn và inset theo thiết bị.
Đáp án đúng: D

Một ứng dụng phải lưu token đăng nhập và lựa chọn giao diện sáng tối; nên phân biệt nơi lưu nào?
A. Chỉ giữ cả hai trong Text của Label màn đăng nhập.
B. Preferences cho token, SecureStorage cho chế độ giao diện.
C. CacheDirectory cho token, bộ nhớ tạm cho tùy chọn.
D. Token ở SecureStorage; tùy chọn ở Preferences.
Đáp án đúng: D

Ứng dụng kiểm kê phải lưu hàng nghìn bản ghi offline và truy vấn theo mã hàng; lựa chọn lưu trữ nào phù hợp?
A. Preferences với một khóa cho toàn bộ dữ liệu đã nhập.
B. Tệp văn bản trong cache và lọc bằng vòng lặp UI.
C. SQLite cục bộ với bảng, chỉ mục và truy vấn phù hợp.
D. SecureStorage ghi từng bản ghi như một bí mật riêng.
Đáp án đúng: C

Các biên bản cần lưu bền vững giữa lần chạy ứng dụng; nên dùng thư mục MAUI nào?
A. CacheDirectory vì mọi tệp cache được giữ vĩnh viễn.
B. AppDataDirectory cho tệp thuộc dữ liệu ứng dụng.
C. Ghi vào thư mục cài đặt chỉ đọc của application.
D. Lưu trong vùng bộ nhớ của ViewModel đang mở.
Đáp án đúng: B

Nhân viên tạo đơn khi mất mạng nhưng đóng ứng dụng trước khi đồng bộ; thiết kế nào tránh mất thao tác?
A. Chỉ giữ đơn trong ObservableCollection của trang.
B. Thử gửi API một lần và bỏ đơn nếu request thất bại.
C. Lưu trạng thái đã đồng bộ khi người dùng bấm Lưu.
D. Ghi đơn và hàng đợi đồng bộ bền vững ngay khi lưu.
Đáp án đúng: D

Connectivity báo có Internet nhưng API nội bộ không truy cập được; ứng dụng nên quyết định trạng thái theo cách nào?
A. Coi NetworkAccess.Internet là chứng nhận API sẵn sàng.
B. Chỉ thử gọi API lúc thiết bị không có mạng di động.
C. Bỏ bắt ngoại lệ HTTP vì thiết bị đã có kết nối.
D. Xem Connectivity là tín hiệu và xử lý lỗi request thực tế.
Đáp án đúng: D

Sau khi có lại mạng, hàng chục yêu cầu đồng bộ đều thất bại tạm thời; chiến lược thử lại nào hợp lý?
A. Lặp yêu cầu liên tục không giới hạn cho đến thành công.
B. Thử lại theo backoff có giới hạn và độ lệch ngẫu nhiên.
C. Đánh dấu mọi lỗi kết nối thành lỗi dữ liệu vĩnh viễn.
D. Chỉ thử lại trong thao tác xây dựng giao diện đầu tiên.
Đáp án đúng: B

Một đơn ngoại tuyến đã được server tạo nhưng client timeout và gửi lại; điều gì giúp hạn chế tạo đơn trùng?
A. Dùng khóa idempotency để server nhận ra cùng thao tác.
B. Ghi ID đơn vào bộ nhớ trang rồi xóa khi chuyển tab.
C. Chỉ so thời điểm nhấn nút ở điện thoại để từ chối.
D. Đổi URL endpoint cho mỗi lần thử lại sau timeout.
Đáp án đúng: A

Hai thiết bị sửa cùng phiếu kiểm kê ngoại tuyến rồi đồng bộ; server cần căn cứ gì để phát hiện xung đột?
A. Số lần mở màn hình của từng người dùng trong phiên.
B. Số bản ghi hiện đang xuất hiện trên CollectionView.
C. Độ dài tên thiết bị theo cài đặt hệ điều hành.
D. Phiên bản bản ghi và chính sách giải quyết xung đột.
Đáp án đúng: D

Một bản ghi đã bị xóa khi offline nhưng xuất hiện lại sau khi tải danh sách server; cơ chế đồng bộ nào cần xem xét?
A. Lưu dấu xóa và truyền thay đổi đó qua đồng bộ.
B. Chỉ xóa hàng khỏi CollectionView ở thời điểm thao tác.
C. Xóa mọi bảng SQLite sau mỗi lần kết nối mạng mới.
D. Đưa bản ghi vào Preferences nhưng giữ trên server.
Đáp án đúng: A

Ứng dụng nhận thời điểm giao dịch từ nhiều múi giờ và dùng để sắp xếp offline; cách biểu diễn nào đúng?
A. Lưu chuỗi giờ địa phương không kèm múi giờ nguồn.
B. Lấy giờ trên điện thoại và bỏ thời điểm từ máy chủ.
C. Lưu thời điểm chuẩn rồi đổi múi giờ khi hiển thị.
D. Chỉ lưu tên vùng địa lý để tính lại thời gian sau.
Đáp án đúng: C

Một tài khoản đăng xuất rồi tài khoản khác đăng nhập cùng máy; cache đơn hàng cần xử lý thế nào?
A. Giữ mọi cache và ẩn menu của tài khoản cũ.
B. Phân vùng theo tài khoản và dọn dữ liệu nhạy cảm.
C. Chỉ đổi tên thư mục cache mà giữ dữ liệu chung.
D. Đồng bộ đơn hàng mới chung với bản ghi đã có.
Đáp án đúng: B

Một danh sách có đơn chưa gửi, đã gửi và bị từ chối; cách nào giúp người dùng hiểu tiến trình offline?
A. Chỉ hiển thị cùng một biểu tượng bất kể trạng thái.
B. Xóa đơn khỏi danh sách ngay khi bắt đầu gửi mạng.
C. Chuyển mọi đơn sang thành công khi Internet trở lại.
D. Hiển thị trạng thái đồng bộ và cách thử lại theo đơn.
Đáp án đúng: D

Muốn kiểm thử chế độ offline mà không phụ thuộc mạng thật, nên tổ chức mã kết nối dữ liệu ra sao?
A. Truy cập trực tiếp URL trong từng event handler của Page.
B. Chỉ kiểm thử với server production bằng dữ liệu thật.
C. Dùng dịch vụ qua DI và giả lập mạng cùng phản hồi.
D. Dùng một API tĩnh không thể thay thế trong kiểm thử.
Đáp án đúng: C

Khi điện thoại trở về foreground, app cần khôi phục đồng bộ còn dở; nên đặt logic kích hoạt ở đâu?
A. Theo dõi sự kiện khôi phục và chặn chạy trùng.
B. Trong constructor của Label để tự tải lúc render.
C. Trong event nhấn phím Back của Shell hiện tại.
D. Trong bộ chuyển đổi giá trị XAML cho Binding.
Đáp án đúng: A

CollectionView có nhiều ảnh và hàng nghìn kết quả nhưng cuộn giật; cách tối ưu nào phù hợp?
A. Thay CollectionView bằng StackLayout chứa mọi hàng.
B. Giảm virtualization bằng cách đặt trong ScrollView.
C. Tải toàn bộ ảnh gốc rồi giữ tham chiếu ở mỗi ô.
D. Tải tăng dần và giảm chi phí template cùng ảnh nhỏ.
Đáp án đúng: D

Một tính năng truy cập vị trí dùng được trên Android nhưng lỗi khi phát hành iOS; phương pháp kiểm thử nào phù hợp?
A. Chỉ dùng Android Emulator vì XAML đã được chia sẻ.
B. Kiểm tra từng nền tảng với quyền và vòng đời thực tế.
C. Chỉ kiểm tra logic C# của ViewModel mà bỏ thiết bị.
D. Chạy lại test desktop để suy ra quyền trên điện thoại.
Đáp án đúng: B
