Câu 1: Trong Kotlin, toán tử `?:` chọn giá trị nào khi biểu thức trái là null?
A. Giá trị null được ép thành chuỗi rỗng
B. Giá trị được bọc lại thành Result
C. Giá trị mặc định của kiểu
D. Giá trị từ biểu thức bên phải
Đáp án đúng: D

Câu 2: Với data class Kotlin, equals() sinh tự động so sánh những gì?
A. Duy nhất vùng nhớ của từng đối tượng
B. Chỉ các thuộc tính được đánh dấu val
C. Các thuộc tính trong constructor chính
D. Mọi thuộc tính được khai báo trong class
Đáp án đúng: C

Câu 3: Trong Kotlin, từ khóa suspend đảm bảo điều gì về hàm được khai báo?
A. Hàm luôn chạy song song với hàm gọi
B. Luôn chạy trên Dispatcher.IO
C. Hàm tự tạo coroutine mới mỗi lần gọi
D. Có thể tạm dừng không chặn luồng
Đáp án đúng: D

Câu 4: Điều gì xảy ra với coroutine trong viewModelScope khi ViewModel bị xóa?
A. Các coroutine trong scope bị hủy
B. Các coroutine vẫn chạy tới khi app đóng
C. Các coroutine chuyển sang WorkManager
D. Các coroutine chuyển sang Main thread
Đáp án đúng: A

Câu 5: StateFlow cung cấp điều gì cho collector mới khi bắt đầu thu thập?
A. Chỉ giá trị xuất hiện sau khi đăng ký
B. Giá trị trạng thái hiện tại gần nhất
C. Một sự kiện chỉ dùng một lần cho UI
D. Toàn bộ lịch sử giá trị đã phát ra
Đáp án đúng: B

Câu 6: Cách thu thập StateFlow trong Compose theo lifecycle nào phù hợp?
A. Dùng callback lưu trực tiếp vào Activity
B. Dùng launch trong mọi lần recomposition
C. Dùng collectAsStateWithLifecycle trong UI
D. Dùng vòng while trong Compose
Đáp án đúng: C

Câu 7: Khi MutableState được đọc trong composable thay đổi, Compose sẽ làm gì?
A. Tạo lại toàn bộ tiến trình ứng dụng
B. Bắt Activity vẽ lại từ đầu
C. Cập nhật toàn bộ state trong ViewModel
D. Lên lịch vẽ lại vùng đọc state
Đáp án đúng: D

Câu 8: Muốn giữ ô nhập sau tái tạo Activity, cách nào hợp lý cho state UI đơn giản?
A. Dùng biến cục bộ trong thân composable
B. Dùng LaunchedEffect khởi tạo state
C. Dùng rememberSaveable cho UI state
D. Dùng remember thuần không có lưu state
Đáp án đúng: C

Câu 9: Trong Compose, state hoisting thường giúp ích điều gì?
A. Chuyển mọi state vào singleton toàn app
B. Ẩn mọi state trong từng composable con
C. Bỏ callback trong component
D. Tách state ra khỏi UI trình bày
Đáp án đúng: D

Câu 10: Vì sao LazyColumn nên có key ổn định cho item khi danh sách đổi thứ tự?
A. Bảo đảm adapter không thực hiện diff
B. Ép mọi item vẽ lại từ đầu
C. Ngăn mọi item bị xóa khỏi bộ nhớ
D. Giữ state theo danh tính item
Đáp án đúng: D

Câu 11: Khi key truyền vào LaunchedEffect thay đổi, hiệu ứng đang chạy ra sao?
A. Khởi động lại Activity ngay
B. Không có thay đổi cho tới app thoát
C. Hủy job cũ rồi khởi chạy job mới
D. Coroutine cũ tiếp tục chạy song song
Đáp án đúng: C

Câu 12: Khi đăng ký listener trong Compose, cơ chế nào phù hợp để gỡ đăng ký khi rời composition?
A. DisposableEffect với onDispose
B. SideEffect chỉ chạy khi app bị hủy
C. LaunchedEffect với delay vô hạn
D. remember với MutableState mặc định
Đáp án đúng: A

Câu 13: Để chạy coroutine khi người dùng bấm nút trong composable, lựa chọn nào phù hợp?
A. Scope tạo trong mỗi lần recomposition
B. Scope gắn trực tiếp với đối tượng Text
C. Scope toàn cục không gắn vòng đời UI
D. Scope từ rememberCoroutineScope
Đáp án đúng: D

Câu 14: Vì sao đổi thứ tự padding và background trong Modifier có thể làm UI khác?
A. Mọi modifier đều chạy sau khi vẽ
B. Chỉ modifier cuối cùng được xử lý
C. Các modifier được sắp theo tên hàm
D. Thứ tự modifier tác động cách vẽ
Đáp án đúng: D

Câu 15: Trong điều hướng Compose, cách truyền dữ liệu nào giúp tránh phụ thuộc vào đối tượng lớn?
A. Dùng biến toàn cục chứa thông tin màn
B. Truyền ID, tải dữ liệu tại màn đích
C. Truyền toàn bộ entity qua route đã mã hóa
D. Truyền repository trong route
Đáp án đúng: B

Câu 16: ViewModel gắn với navigation destination tồn tại đến khi nào?
A. Đến khi scope của destination bị xóa
B. Đến khi composable recomposition lần đầu
C. Đến mỗi lần Activity được vẽ lại
D. Đến khi người dùng vuốt cuộn màn hình
Đáp án đúng: A

Câu 17: Trong ViewModel, SavedStateHandle phù hợp lưu loại thông tin nào?
A. Toàn bộ bản sao cơ sở dữ liệu Room
B. Các luồng mạng liên tục không ngắt
C. Mọi ảnh và video chưa được tải lên
D. State UI nhỏ phục vụ khôi phục màn
Đáp án đúng: D

Câu 18: Khi thiết kế màn danh sách offline-first, nguồn dữ liệu UI nên quan sát là gì?
A. Cache của Activity không có cập nhật
B. Dùng Flow của Room qua repository
C. Danh sách riêng của composable
D. Phản hồi mạng trực tiếp cho từng row
Đáp án đúng: B

Câu 19: Trong Room, trường @PrimaryKey dùng để làm gì trong một @Entity?
A. Chọn cột sắp xếp mặc định của DAO
B. Bật mã hóa dữ liệu cho toàn bộ bảng
C. Thay mọi khóa ngoại trong bảng
D. Khóa duy nhất cho từng hàng dữ liệu
Đáp án đúng: D

Câu 20: DAO trả `Flow<List<Item>>` khi dữ liệu Room thay đổi sẽ hoạt động thế nào?
A. Chỉ phát lại khi người dùng mở ứng dụng
B. Ghi dữ liệu mới vào bảng trước mỗi lần đọc
C. Trả kết quả một lần rồi đóng hẳn luồng
D. Phát danh sách mới khi bảng liên quan đổi
Đáp án đúng: D

Câu 21: Vì sao hai thao tác cập nhật bảng có liên quan cần gói trong transaction?
A. Tự động giải quyết xung đột với server
B. Bắt mọi câu truy vấn dùng chung thread
C. Bảo đảm cùng commit hoặc rollback
D. Ngăn mọi thao tác đọc dữ liệu cache
Đáp án đúng: C

Câu 22: Khi thay đổi schema Room mà vẫn giữ dữ liệu người dùng, cần làm gì?
A. Tăng version và bỏ mọi migration
B. Khai báo migration phù hợp lược đồ
C. Xóa database mỗi lần tăng phiên bản
D. Đổi tên tệp database rồi bỏ dữ liệu
Đáp án đúng: B

Câu 23: Để tránh truy vấn Room nặng trên main thread, cách nào phù hợp?
A. Dùng DAO suspend hoặc Flow với Room
B. Bật cho phép truy vấn trên main thread
C. Bọc truy vấn bằng rememberSaveable
D. Đặt mọi truy vấn trong hàm composable
Đáp án đúng: A

Câu 24: Khi thường xuyên lọc bảng Room theo userId, cải tiến nào nên cân nhắc?
A. Dùng một transaction cho mọi SELECT
B. Chuyển userId sang trường không lưu
C. Tạo index cho cột userId được lọc
D. Thay khóa ngoại bằng kiểu dữ liệu Text
Đáp án đúng: C

Câu 25: Offline-first cần cơ chế nào để UI vẫn thấy dữ liệu khi không có mạng?
A. Dựa vào phản hồi Retrofit gần nhất
B. Đọc dữ liệu đã lưu cục bộ từ Room
C. Giữ mọi dữ liệu trong ViewModel duy nhất
D. Chỉ mở màn hình sau xác nhận kết nối
Đáp án đúng: B

Câu 26: Người dùng sửa ghi chú khi offline; cách lưu nào giúp đồng bộ về sau?
A. Thử gửi mạng liên tục tới khi thành công
B. Lưu thay đổi cục bộ kèm cờ chờ đồng bộ
C. Bỏ thay đổi nếu máy chuyển sang nền
D. Chỉ giữ thay đổi trong state của Compose
Đáp án đúng: B

Câu 27: Yêu cầu đồng bộ được thử lại do timeout, cách nào hạn chế tạo bản ghi trùng?
A. Dùng khóa idempotency theo thao tác
B. Thử gửi lại khi thiếu phản hồi
C. Gửi thời gian hiện tại mới cho mỗi lần thử
D. Đổi ID bản ghi mỗi khi mạng trở lại
Đáp án đúng: A

Câu 28: Hai thiết bị cùng sửa một ghi chú offline; để giải quyết xung đột cần gì?
A. Quy tắc hợp nhất theo version dữ liệu
B. Giữ bản lên server muộn nhất
C. Luôn giữ bản trong thiết bị gần nhất
D. Luôn xóa bản cục bộ khi mạng trở lại
Đáp án đúng: A

Câu 29: Thiết bị báo có mạng, ứng dụng có nên coi API chắc chắn truy cập được không?
A. Bỏ timeout vì đã có network callback
B. Không cần lưu tiến trình đồng bộ cục bộ
C. Phải xử lý lỗi gọi API thực tế
D. Dùng trạng thái mạng thay kiểm tra HTTP
Đáp án đúng: C

Câu 30: Khi tải dữ liệu theo trang, cách nào giúp tránh tải trùng hoặc bỏ sót lúc đồng bộ?
A. Lưu cursor và áp dụng cập nhật
B. Lấy trang đầu sau mỗi lần mở màn
C. Chỉ lưu số trang cuối của lần đọc UI
D. Bỏ cập nhật giữa hai lần tải
Đáp án đúng: A

Câu 31: Khi đồng bộ lỗi tạm thời, chiến lược thử lại nào giảm tải server?
A. Backoff tăng dần có giới hạn
B. Thử liên tiếp ngay khi gặp lỗi mạng
C. Gửi song song nhiều bản sao yêu cầu
D. Đợi vô hạn rồi báo hoàn tất
Đáp án đúng: A

Câu 32: Người dùng cập nhật rồi xóa cùng bản ghi offline, hàng đợi nên làm gì?
A. Gửi tất cả thao tác đồng thời không khóa
B. Giữ thứ tự các thao tác cùng bản ghi
C. Bỏ cập nhật cục bộ khi người dùng thoát
D. Gửi lệnh xóa trước cập nhật
Đáp án đúng: B

Câu 33: Tác vụ tải log cần chạy bền vững sau khi app thoát, dùng thành phần nào?
A. Coroutine trong scope của Activity
B. LaunchedEffect trong composable gốc
C. WorkManager với yêu cầu công việc
D. rememberCoroutineScope của màn hình
Đáp án đúng: C

Câu 34: Chỉ muốn upload khi thiết bị có mạng, cấu hình WorkManager nào phù hợp?
A. Đặt Constraints yêu cầu có mạng
B. Dùng delay trong composable
C. Đọc cờ mạng một lần khi bấm nút
D. Bật foreground cho mọi lần upload
Đáp án đúng: A

Câu 35: Muốn tránh tạo nhiều job đồng bộ trùng nhau, nên dùng API WorkManager nào?
A. Tạo Worker mới từ mỗi recomposition
B. Dùng nhiều queue riêng cho cùng nhiệm vụ
C. Enqueue nhiều request với ID thay đổi
D. Enqueue unique work với chính sách rõ
Đáp án đúng: D

Câu 36: Lập lịch định kỳ qua WorkManager có đảm bảo thực thi đúng từng phút không?
A. Hệ thống quyết định giờ chạy thực tế
B. Lịch chạy bên trong tiến trình app
C. Lịch chạy cố định theo từng giây đặt trước
D. Lịch chạy ngay khi composable được dựng
Đáp án đúng: A

Câu 37: Trong CoroutineWorker, khi công việc bị dừng, xử lý đúng nhất là gì?
A. Bắt lỗi hủy rồi lặp mãi tới khi xong
B. Tôn trọng hủy coroutine và dọn dẹp
C. Đánh dấu thành công trước khi dọn dẹp
D. Mở Activity để hoàn tất tác vụ nền
Đáp án đúng: B

Câu 38: Khi tác vụ nền trả Result.retry(), WorkManager sẽ xử lý ra sao?
A. Bỏ qua constraints cho lần chạy kế tiếp
B. Chỉ thử lại khi người dùng mở màn hình
C. Lên lịch thử lại theo backoff đã đặt
D. Đánh dấu vĩnh viễn là đã thành công
Đáp án đúng: C

Câu 39: UI cần thu thập Flow theo vòng đời, lợi ích chính là gì?
A. Dừng thu thập khi UI không phù hợp
B. Bỏ cập nhật lúc Activity mở
C. Giữ luồng luôn chạy cả khi UI bị hủy
D. Cài lại repository mỗi lần màn hình vẽ
Đáp án đúng: A

Câu 40: Tham số chủ đề màu và thiết lập đơn giản nên lưu bằng cách nào?
A. Room với bảng con cho từng lựa chọn
B. Biến tĩnh trong Application hiện tại
C. DataStore cho cấu hình dạng key-value
D. SavedStateHandle cho mọi lần khởi động
Đáp án đúng: C

Câu 41: Chọn một ảnh do người dùng chỉ định, giải pháp nào giảm nhu cầu xin quyền thư viện?
A. Dùng dịch vụ nền quét toàn bộ bộ nhớ
B. Dùng file path cố định trong thư mục chung
C. Dùng quyền đọc mọi tệp media trong máy
D. Dùng Android Photo Picker của hệ thống
Đáp án đúng: D

Câu 42: Trên Android 13+, khi gửi thông báo không thuộc diện miễn trừ, app cần xem xét gì?
A. Xin quyền POST_NOTIFICATIONS nếu cần
B. Chỉ cần cấp quyền WRITE_EXTERNAL_STORAGE
C. Yêu cầu quyền ACCESS_FINE_LOCATION trước
D. Chỉ cần quyền từ AndroidManifest
Đáp án đúng: A

Câu 43: Muốn bảo vệ khóa mã hóa trên thiết bị Android, nên sử dụng thành phần nào?
A. SharedPreferences dạng văn bản thuần
B. SavedStateHandle để giữ mọi khóa
C. Android Keystore để quản lý khóa
D. Khóa hardcode trong BuildConfig
Đáp án đúng: C

Câu 44: Khi ứng dụng cần quyền nhạy cảm, nên xin quyền vào thời điểm nào?
A. Mỗi lần composable được vẽ lại
B. Xin quyền khi dùng tính năng đó
C. Xin sau khi tác vụ thất bại
D. Ngay khi app khởi động dù chưa dùng
Đáp án đúng: B

Câu 45: Để xác minh nút trong Compose có thể được bấm, kiểm thử nên dùng gì?
A. Gọi hàm Composable như hàm Kotlin thường
B. Dùng semantics node với lệnh click
C. So màu pixel của nút trong ảnh tĩnh
D. Đọc trực tiếp trường private của View
Đáp án đúng: B

Câu 46: Khi unit test ViewModel, cách cô lập phụ thuộc mạng và Room nào phù hợp?
A. Gọi API production trên mỗi lần chạy test
B. Chạy unit test bằng tài khoản thật
C. Bỏ mọi assertion về trạng thái ViewModel
D. Tiêm fake repository với dữ liệu mẫu
Đáp án đúng: D

Câu 47: Kiểm thử cần hệ điều hành Android thật để dùng API thiết bị, nên chạy ở đâu?
A. Chỉ trong Android Studio Preview
B. Trong bản build Kotlin multiplatform
C. Chỉ trên JVM host không có Android
D. Trên thiết bị hoặc emulator Android
Đáp án đúng: D

Câu 48: Muốn kiểm thử logic của một Worker, cách nào giúp tránh dựa vào lịch chạy thật?
A. Đổi ngày hệ điều hành để kích lịch
B. Dùng tiện ích kiểm thử WorkManager
C. Chờ job định kỳ đến giờ trên máy thật
D. Gọi trực tiếp Worker trong Composable
Đáp án đúng: B

Câu 49: Màn hình bị ANR khi xử lý JSON lớn, nguyên nhân nào cần kiểm tra?
A. Các coroutine đang chạy trên IO
B. Tác vụ nặng chặn main thread
C. Room được đẩy qua thread khác
D. UI chỉ đang đọc StateFlow
Đáp án đúng: B

Câu 50: Ứng dụng cuộn danh sách Compose bị giật, bước đo nào phù hợp?
A. Đếm số lần mở lại màn hình thủ công
B. Chỉ đếm số lần recomposition
C. Dùng profiler để đo thời gian frame
D. Chỉ kiểm tra số dòng Kotlin của màn
Đáp án đúng: C

Câu 51: Baseline Profile trong Android chủ yếu giúp cải thiện điều gì?
A. Giảm số lần đồng bộ qua WorkManager
B. Bảo đảm đồng bộ Room luôn thành công
C. Tối ưu thời gian chạy đường mã quan trọng
D. Thay thế kiểm thử khởi động ứng dụng
Đáp án đúng: C

Câu 52: Để đo thời gian khởi động thực tế giữa các build, phương án nào thích hợp?
A. Dùng Preview của Compose trong IDE
B. Dùng Macrobenchmark trên thiết bị
C. Dùng unit test gọi lại hàm main()
D. Dùng log thời gian thủ công trong onCreate
Đáp án đúng: B

Câu 53: ViewModel giữ tham chiếu Activity làm app rò rỉ bộ nhớ, cách xử lý nào đúng?
A. Giữ Activity trong biến static mới
B. Tạo thêm ViewModel cho mỗi recomposition
C. Loại tham chiếu Activity khỏi ViewModel
D. Tăng heap size khi biên dịch release
Đáp án đúng: C

Câu 54: Với phát hành lên Google Play, định dạng gói phân phối nên chọn là gì?
A. Android App Bundle dạng .aab
B. Tệp APK ký cho từng cấu hình máy
C. Tệp APK phổ dụng cho mọi thiết bị
D. Tệp APK debug chưa được ký
Đáp án đúng: A

Câu 55: Trước phát hành rộng trên Google Play, kênh nào phù hợp cho nhóm QA giới hạn?
A. Production track cho mọi người dùng
B. Phân phối APK debug bằng email
C. Track Internal testing trên Google Play
D. Đăng bản app lên open testing công khai
Đáp án đúng: C

Câu 56: Staged rollout trên Google Play cho phép đội sản phẩm kiểm soát điều gì?
A. Số bản build lưu trong Play Console
B. Tỷ lệ người dùng nhận bản mới
C. Tỷ lệ người bật cập nhật tự động
D. Số lượt tải trước ngày phát hành
Đáp án đúng: B

Câu 57: Trong Play App Signing, vai trò của upload key chủ yếu là gì?
A. Cho phép người dùng bỏ qua cập nhật
B. Mã hóa Room trên từng máy
C. Ký mọi yêu cầu HTTP gửi tới server
D. Xác thực upload từ nhà phát triển
Đáp án đúng: D

Câu 58: Khi cập nhật app lên Play, yêu cầu nào áp dụng cho versionCode?
A. Phải trùng với tên hiển thị versionName
B. Tăng versionCode sau bản phát hành
C. Phải bằng số API level của máy đích
D. Phải là ngày tạo commit gần nhất
Đáp án đúng: B

Câu 59: Khi bản rollout mới có tỷ lệ crash tăng, thông tin nào hữu ích để khoanh vùng?
A. Bản app, loại máy và phiên bản OS
B. Chỉ số lượt cài đặt theo ngày
C. Chỉ dữ liệu tương tác màn hình
D. Chỉ tỷ lệ giữ chân người dùng
Đáp án đúng: A

Câu 60: Sau khi phát hiện lỗi nghiêm trọng trong staged rollout, đội nên ưu tiên hành động nào?
A. Tạm dừng rollout để xem tác động
B. Giữ rollout và đợi thêm báo cáo
C. Tăng tỷ lệ rollout để đủ mẫu kiểm tra
D. Đẩy ngay bản vá chưa qua kiểm thử
Đáp án đúng: A
