Trong Swift, một cấu hình không cần gán lại sau khởi tạo nên khai báo theo cách nào?
A. Dùng var cho giá trị không được gán lại.
B. Dùng inout cho giá trị không được gán lại.
C. Dùng lazy cho giá trị không được gán lại.
D. Dùng let cho giá trị không được gán lại.
Đáp án đúng: D

Một struct được gán sang biến mới rồi thay đổi thuộc tính bản sao; kết quả nào đúng?
A. Hai biến giữ giá trị riêng sau phép gán.
B. Hai biến cùng trỏ tới một object tham chiếu.
C. Hai biến đồng bộ thuộc tính nhờ quan sát.
D. Hai biến chỉ tách khi dùng weak reference.
Đáp án đúng: A

Một API có thể không trả về tên ảnh; kiểu dữ liệu nào phù hợp trong Swift?
A. String? biểu diễn một giá trị có thể thiếu.
B. String tự hỗ trợ giá trị nil không cần dấu ?.
C. Never chứa giá trị chuỗi vào lúc chạy.
D. String! luôn bảo đảm dữ liệu hợp lệ.
Đáp án đúng: A

Khi dùng guard let để unwrap giá trị Optional, nhánh else cần làm gì?
A. Khởi tạo Optional khác rồi chạy tiếp.
B. Rời khỏi phạm vi đang thực thi hiện tại.
C. Đặt lại Optional ban đầu để dùng tiếp.
D. Chuyển giá trị sang @State rồi chạy tiếp.
Đáp án đúng: B

Trạng thái tải dữ liệu có idle, loading, loaded và failed với dữ liệu kèm theo; kiểu nào phù hợp?
A. Struct chứa nhiều cờ Boolean độc lập.
B. Tuple chứa tên của bốn màn hình riêng.
C. Enum với associated value theo trạng thái.
D. Typealias trỏ tới một giá trị String.
Đáp án đúng: C

Một closure được lưu và gọi sau khi hàm nhận nó đã kết thúc; thuộc tính nào cần xem xét?
A. Inout cho closure tồn tại sau lời gọi.
B. Escaping cho closure tồn tại sau lời gọi.
C. Mutating cho closure tồn tại sau lời gọi.
D. Lazy cho closure tồn tại sau lời gọi.
Đáp án đúng: B

Hàm tải dữ liệu phải chờ I/O và có thể ném lỗi; khai báo nào phản ánh cả hai?
A. Dùng async inout và gọi với guard await.
B. Dùng lazy throws và gọi với defer await.
C. Dùng async throws và gọi với try await.
D. Dùng static weak và gọi với try defer.
Đáp án đúng: C

Một hàm mở tài nguyên và phải đóng khi thoát ở cả nhánh thành công lẫn lỗi; chọn cấu trúc nào?
A. Guard thực hiện dọn dẹp sau khi rời scope.
B. Switch tự thực hiện dọn dẹp trong mọi nhánh.
C. Repeat thực hiện dọn dẹp khi có ngoại lệ.
D. Defer thực hiện dọn dẹp khi rời scope.
Đáp án đúng: D

Một View cần giữ cờ bật tắt riêng của chính nó, property wrapper nào phù hợp?
A. @State lưu giá trị do view này sở hữu.
B. @Binding lưu giá trị do view này sở hữu.
C. @Query lưu giá trị do view này sở hữu.
D. @Environment lưu giá trị do view sở hữu.
Đáp án đúng: A

View con cần thay đổi trực tiếp biến isOn được quản lý bởi view cha; dùng cơ chế nào?
A. Truyền @Binding từ trạng thái của view cha.
B. Khai báo @State riêng để tách khỏi view cha.
C. Dùng @Query để truy cập isOn từ ổ đĩa.
D. Dùng @Environment để thay trực tiếp mọi state.
Đáp án đúng: A

Các view con cần đọc cùng cấu hình được đặt từ view cha; cơ chế nào thích hợp?
A. Truy cập biến local độc lập ở từng view con.
B. Khởi tạo ModelContainer mới cho từng view con.
C. Truy cập giá trị được cung cấp qua Environment.
D. Đọc vị trí scroll hiện tại của từng view con.
Đáp án đúng: C

Danh sách SwiftUI được sắp xếp lại và mỗi hàng có state riêng; khóa id nào ổn định hơn?
A. Index thay đổi theo vị trí đang hiển thị.
B. UUID được tạo mới mỗi lần dựng body.
C. Một ID chung cho tất cả phần tử của List.
D. ID gắn lâu dài với đối tượng dữ liệu.
Đáp án đúng: D

Màn cuộn có hàng nghìn ô nhưng chỉ hiển thị vài chục ô; container nào đáng cân nhắc?
A. LazyVStack xây các ô theo nhu cầu hiển thị.
B. ZStack xây các ô theo nhu cầu hiển thị.
C. VStack luôn xây các ô theo nhu cầu hiển thị.
D. Spacer xây các ô theo nhu cầu hiển thị.
Đáp án đúng: A

Một View thực hiện request ngay trong body và bị gọi lại khi state đổi; nên đổi cách nào?
A. Gắn công việc với vòng đời của View.
B. Gắn công việc vào biểu thức tạo Text.
C. Gắn công việc vào biểu thức tính padding.
D. Gắn công việc vào setter của màu nền.
Đáp án đúng: A

Một sheet mở khi bấm nút và đóng khi state thay đổi; cách điều khiển nào thích hợp?
A. Ràng buộc hiện sheet theo kích thước chữ.
B. Ràng buộc hiện sheet theo tên ảnh nền.
C. Ràng buộc hiện sheet theo trạng thái UI.
D. Ràng buộc hiện sheet theo chiều rộng nút.
Đáp án đúng: C

Danh sách lọc hàng nghìn mục trong body mỗi lần gõ và UI bắt đầu giật; nên ưu tiên gì?
A. Tạo ModelContainer mới sau mỗi ký tự.
B. Thêm một NavigationStack vào từng hàng.
C. Tách xử lý nặng ra khỏi bước dựng body.
D. Thêm request mạng vào mỗi biểu tượng.
Đáp án đúng: C

App có các route danh sách, chi tiết và chỉnh sửa; thành phần nào hỗ trợ navigation theo giá trị?
A. TabView cùng các destination theo route.
B. NavigationStack cùng các destination theo route.
C. GeometryReader cùng các destination theo route.
D. Canvas cùng các destination theo route.
Đáp án đúng: B

Một deep link mở sản phẩm khi app đang ở tab khác; dữ liệu nào cần điều chỉnh để điều hướng đúng?
A. Opacity và cỡ chữ của hàng đang mở.
B. Số animation đang chạy trên màn.
C. Route mục tiêu và trạng thái đường dẫn.
D. Thông số render của ảnh sản phẩm.
Đáp án đúng: C

Ba tab cần giữ lịch sử điều hướng riêng khi đổi qua lại; thiết kế nào phù hợp?
A. Giữ path điều hướng riêng cho mỗi tab.
B. Xóa path chung mỗi lần đổi qua tab khác.
C. Thay mọi tab bằng một Alert đơn nhất.
D. Khởi tạo app mới mỗi khi đổi một tab.
Đáp án đúng: A

Màn đăng nhập cần hiển thị dạng modal thay vì đẩy vào stack; cơ chế nào phù hợp?
A. NavigationDestination thay mọi màn modal.
B. Sheet hay fullScreenCover có trạng thái.
C. Spacer phủ lên View đang hiển thị.
D. @Query được dùng thay cho modal state.
Đáp án đúng: B

Màn chi tiết được mở từ nhiều danh sách có thứ tự thay đổi; nên truyền dữ liệu nào?
A. Index hiện tại của hàng trong danh sách.
B. ID đối tượng ổn định để tìm ở màn đích.
C. Offset cuộn của danh sách đang mở.
D. Tên animation khi chuyển sang màn đích.
Đáp án đúng: B

onAppear của màn danh sách chạy lại khi quay về từ màn chi tiết; giả định nào không chính xác?
A. onAppear có thể chạy khi màn hiện lại.
B. onAppear liên quan tới việc View xuất hiện.
C. onAppear chỉ được chạy đúng một lần.
D. onAppear có thể được dùng để làm mới.
Đáp án đúng: C

App cần xử lý khi scene chuyển sang nền để lưu dữ liệu chưa lưu; dùng trạng thái nào?
A. navigationTitle để theo dõi trạng thái scene.
B. URLResponse để theo dõi trạng thái scene.
C. JSONDecoder để theo dõi trạng thái scene.
D. scenePhase để theo dõi trạng thái scene.
Đáp án đúng: D

Request hoàn tất và phải cập nhật dữ liệu ràng buộc giao diện; cần tuân thủ điều gì?
A. Thay đổi state giao diện trên Task.detached.
B. Thay đổi state giao diện trên MainActor.
C. Thay đổi state giao diện qua Thread.sleep.
D. Thay đổi state giao diện từ Timer bất kỳ.
Đáp án đúng: B

Tìm kiếm khởi chạy request mới nhưng kết quả cũ về muộn và ghi đè từ khóa mới; cần làm gì?
A. Tăng kích thước cache ảnh trong ứng dụng.
B. Hủy hoặc bỏ qua kết quả đã lỗi thời.
C. Giảm số tab của thanh điều hướng.
D. Thay màu spinner theo từ khóa tìm kiếm.
Đáp án đúng: B

View dùng .task để tải dữ liệu và bị đóng giữa chừng; vấn đề vòng đời nào cần xét?
A. Task luôn tiếp tục đến khi tải xong.
B. Task tự lưu kết quả vào SwiftData.
C. Task có thể bị hủy khi View biến mất.
D. Task luôn thực thi trên main thread.
Đáp án đúng: C

Một vòng lặp async chạy lâu mà vẫn tiếp tục sau khi người dùng hủy; cần kiểm tra gì?
A. Chờ Thread.sleep giữa từng lần xử lý.
B. Đổi mọi biến cục bộ thành static var.
C. Gọi MainActor liên tục ở mỗi vòng lặp.
D. Quan sát tín hiệu hủy ở các điểm phù hợp.
Đáp án đúng: D

Ba API độc lập cần tải song song trước khi mở dashboard; công cụ nào phù hợp khi biết số tác vụ?
A. Dùng await tuần tự cho các tác vụ độc lập.
B. Dùng defer để gọi các tác vụ độc lập.
C. Dùng @Binding để gọi các tác vụ độc lập.
D. Dùng async let cho các tác vụ độc lập.
Đáp án đúng: D

Danh sách URL động cần tải song song và thu kết quả các tác vụ con; công cụ nào phù hợp?
A. MainActor quản lý nhóm request chạy đồng thời.
B. UserDefaults quản lý nhóm request trong RAM.
C. TaskGroup quản lý nhóm tác vụ có số lượng động.
D. ViewBuilder quản lý nhóm tác vụ chạy nền.
Đáp án đúng: C

Một actor giữ cache được nhiều tác vụ cùng gọi; đặc điểm nào là lợi ích cốt lõi?
A. Buộc mọi request sử dụng một main thread duy nhất.
B. Tự lưu state của actor vào một store bền vững.
C. Cô lập state mutable trước truy cập đồng thời.
D. Bảo đảm request trả theo đúng thứ tự gửi.
Đáp án đúng: C

Callback cũ trả về background queue rồi cập nhật nhãn UIKit trực tiếp; vấn đề nào cần xử lý?
A. Asset hình ảnh bị mất thông tin màu.
B. NavigationStack bị xóa khi callback về.
C. SwiftData tự chèn model khi callback về.
D. Thao tác UI từ bên ngoài main thread.
Đáp án đúng: D

API trả 401 kèm JSON lỗi; tầng networking cần phân loại điều gì trước khi decode model thành công?
A. Lỗi layout dựa trên chiều dài JSON response.
B. Lỗi truy vấn dựa trên thuộc tính @Query.
C. Lỗi render dựa trên thời gian server trả.
D. Lỗi xác thực dựa trên HTTP status code.
Đáp án đúng: D

JSON API dùng created_at còn Codable model dùng createdAt; cấu hình nào có thể giải mã đúng?
A. NavigationStack với destination phù hợp.
B. ModelContext với quan hệ model phù hợp.
C. Key decoding strategy của JSONDecoder.
D. @State với dữ liệu binding phù hợp.
Đáp án đúng: C

Người dùng đóng màn khi download chưa xong và không còn cần dữ liệu; nên xử lý request thế nào?
A. Tạo một request mới giống request cũ.
B. Tăng timeout để tải xong mọi request.
C. Giữ download rồi tự động mở lại màn.
D. Hủy tác vụ request không còn sử dụng.
Đáp án đúng: D

API phân trang theo cursor và có bản ghi thay đổi giữa các lần tải; client cần theo dõi gì?
A. Cursor tiếp theo và ID bản ghi đã nhận.
B. Index của ô đang hiển thị và offset cuộn.
C. Số lần cập nhật body của SwiftUI View.
D. Chiều rộng của màn và số hàng đang thấy.
Đáp án đúng: A

Một app cần lưu token truy cập qua lần khởi động mới; vị trí nào phù hợp hơn UserDefaults?
A. Keychain lưu thông tin xác thực nhạy cảm.
B. Assets Catalog lưu thông tin xác thực.
C. LocalizedString lưu thông tin xác thực.
D. Preview Content lưu thông tin xác thực.
Đáp án đúng: A

App gửi lại lệnh tạo đơn sau khi mất kết nối và muốn tránh tạo hai đơn; điều kiện nào cần bảo đảm?
A. Tăng số lần retry cho cùng một lệnh gửi.
B. Hỗ trợ idempotency cho cùng lệnh tạo đơn.
C. Bỏ qua mọi status code sau khi gửi lại.
D. Xóa image cache trước khi thực hiện retry.
Đáp án đúng: B

Màn offline hiện dữ liệu cache cũ khi mất mạng, nhưng cần thông báo độ mới sau khi kết nối lại; lưu gì?
A. Tên màu theme và kích cỡ của font.
B. Giá trị NavigationPath và hiệu ứng chuyển.
C. Thời điểm làm mới và trạng thái cache.
D. Số frame đã render trong màn danh sách.
Đáp án đúng: C

Một kiểu TaskItem cần trở thành model được quản lý bằng SwiftData; dùng gì?
A. Macro @Binding đánh dấu kiểu dữ liệu persistence.
B. Macro @State đánh dấu kiểu dữ liệu persistence.
C. Macro @Query đánh dấu kiểu dữ liệu persistence.
D. Macro @Model đánh dấu kiểu dữ liệu persistence.
Đáp án đúng: D

App SwiftUI muốn thiết lập vùng lưu cho các model ở cấp ứng dụng; thành phần nào phù hợp?
A. NavigationStack chứa cấu hình lưu các model.
B. GeometryReader chứa cấu hình lưu các model.
C. URLSession chứa cấu hình lưu các model.
D. ModelContainer chứa cấu hình lưu các model.
Đáp án đúng: D

Khi người dùng nhấn Add tạo một model mới, thành phần nào chịu trách nhiệm insert?
A. ModelContext quản lý việc chèn object.
B. NavigationPath quản lý việc chèn object.
C. EnvironmentValues quản lý việc chèn object.
D. JSONDecoder quản lý việc chèn object.
Đáp án đúng: A

Người dùng xóa ghi chú nhưng sau khi khởi động lại nó vẫn có trong store; cần xem luồng nào?
A. Thao tác delete và lưu thay đổi context.
B. Cấu hình font và cỡ hàng của danh sách.
C. Số animation của quá trình xóa ghi chú.
D. Số lần mở màn trước lúc xóa dữ liệu.
Đáp án đúng: A

Model Project chứa nhiều Task; khi xóa Project nhóm cần xác định quy tắc nào?
A. Chiều cao row và vị trí nút xóa của List.
B. Số lần request API khi mở màn Project.
C. Màu trạng thái của Task khi đã hoàn tất.
D. Quan hệ giữa model và hành vi xóa liên quan.
Đáp án đúng: D

Một unit test cần tạo dữ liệu mẫu mà không thay đổi store thật; cấu hình nào phù hợp?
A. ModelContainer production dành cho mọi test.
B. UserDefaults đóng vai trò schema SwiftData.
C. NavigationStack đóng vai trò store tạm.
D. ModelContainer in-memory dành riêng cho test.
Đáp án đúng: D

Hai tác vụ đồng thời cùng sửa dữ liệu qua ModelContext khác nhau; điều gì cần xem xét?
A. Thứ tự hiển thị font trong SwiftUI List.
B. Quy tắc cô lập và sở hữu ModelContext.
C. Số lần chọn tab trong ứng dụng.
D. Thứ tự tải asset của URLSession.
Đáp án đúng: B

Một SwiftUI app cần hiển thị UIView từ thư viện cũ; giao thức nào phù hợp?
A. UIViewControllerRepresentable bọc đối tượng UIView.
B. ObservableObject bọc đối tượng UIView.
C. ViewModifier bọc đối tượng UIView.
D. UIViewRepresentable bọc đối tượng UIView.
Đáp án đúng: D

App UIKit muốn nhúng một màn mới viết bằng SwiftUI; đối tượng nào phù hợp?
A. UIHostingController chứa SwiftUI View.
B. UINavigationController chứa SwiftUI View.
C. ModelContainer chứa SwiftUI View.
D. URLSessionTask chứa SwiftUI View.
Đáp án đúng: A

Một UIKit controller muốn tạo cấu hình UI một lần sau khi view tải; callback nào phù hợp?
A. viewWillAppear sau khi view đã được tải.
B. viewDidLoad sau khi view đã được tải.
C. viewDidDisappear sau khi view đã được tải.
D. deinit sau khi view đã được tải.
Đáp án đúng: B

Controller cần làm mới thông tin ngay trước mỗi lần sắp xuất hiện; callback nào phù hợp?
A. viewWillAppear khi view chuẩn bị xuất hiện.
B. viewDidLoad khi view chuẩn bị xuất hiện.
C. viewDidDisappear khi view chuẩn bị xuất hiện.
D. loadView khi view chuẩn bị xuất hiện.
Đáp án đúng: A

UIViewRepresentable nhận dữ liệu SwiftUI mới nhưng UIView chưa đổi; phương thức nào nên kiểm tra?
A. makeUIView để đồng bộ trạng thái mới.
B. updateUIView để đồng bộ trạng thái mới.
C. viewDidLoad để đồng bộ trạng thái mới.
D. deinit để đồng bộ trạng thái mới.
Đáp án đúng: B

Một UIView dùng delegate báo thao tác và SwiftUI cần nhận binding; cầu nối nào phù hợp?
A. URLSession chuyển delegate event sang binding.
B. Coordinator chuyển delegate event sang binding.
C. JSONDecoder chuyển delegate event sang binding.
D. NavigationPath chuyển delegate event sang binding.
Đáp án đúng: B

ViewModel có API phụ thuộc vào máy chủ thật nên unit test chập chờn; thiết kế nào phù hợp?
A. Dùng API production ở mọi phép thử tự động.
B. Dùng timeout dài để chờ request thất bại.
C. Tiêm client giả qua hợp đồng mạng có thể thay.
D. Gọi URLSession.shared trực tiếp ở mọi test.
Đáp án đúng: C

Một test chỉ kiểm tra Codable decode JSON hợp lệ và thiếu thuộc tính; dạng kiểm thử nào phù hợp?
A. UI test với thao tác cuộn danh sách rất dài.
B. Unit test với tập JSON mẫu có kiểm soát.
C. Energy test trên thiết bị pin gần hết.
D. TestFlight beta trên các khu vực khác nhau.
Đáp án đúng: B

Màn danh sách chậm, nhóm cần xác định hàm chiếm nhiều CPU; công cụ Instruments nào phù hợp?
A. Leaks lấy mẫu thời gian thực thi CPU.
B. Time Profiler lấy mẫu thời gian thực thi CPU.
C. Allocations lấy mẫu thời gian thực thi CPU.
D. Network lấy mẫu thời gian thực thi CPU.
Đáp án đúng: B

Bộ nhớ tăng dần sau nhiều lần đóng màn hình và không hồi phục; cách kiểm tra nào phù hợp?
A. Dùng Network và FPS để kiểm tra đối tượng.
B. Dùng Time Profiler và GPU để kiểm tra đối tượng.
C. Dùng Allocations và Leaks để kiểm tra đối tượng.
D. Dùng TestFlight và screenshot kiểm tra đối tượng.
Đáp án đúng: C

App hao pin vì gọi định vị và đồng bộ nền quá nhiều; công cụ nào phù hợp?
A. Time Profiler chỉ đánh giá kích thước layout.
B. Accessibility Inspector chỉ đo thời gian mạng.
C. Energy Log để đánh giá hoạt động dùng năng lượng.
D. View Hierarchy chỉ đo dòng điện của pin.
Đáp án đúng: C

Camera chạy ổn trong simulator nhưng lỗi quyền truy cập ở thiết bị thật; cần bổ sung bài thử nào?
A. Chạy trên thiết bị thật với quyền camera.
B. Chạy simulator nhưng không đổi cấu hình.
C. Kiểm tra snapshot UI không cần camera.
D. Đổi bộ icon trong Assets Catalog.
Đáp án đúng: A

Bản release mở chậm trên máy iPhone đời cũ nhưng nhanh ở máy dev; cách đo nào phù hợp?
A. Đo launch time trên thiết bị đích với build release.
B. Đo launch trong Preview trên máy phát triển.
C. Đo FPS sau khi mở tất cả tab ở simulator.
D. Đo số dòng Swift trong target được build.
Đáp án đúng: A

Bản iOS báo lỗi cài vì định danh và chữ ký không khớp; cần kiểm tra những gì?
A. Navigation title và lựa chọn theme.
B. Bundle identifier và cấu hình code signing.
C. JSONDecoder và HTTP request timeout.
D. ModelContext và kết quả fetch dữ liệu.
Đáp án đúng: B

Một bản archive chưa thể phân phối cho tester theo cách đã chọn; thành phần nào liên quan signing?
A. URLSession, Codable và bộ nhớ đệm HTTP.
B. NavigationStack, TabView và chiều rộng layout.
C. Certificate, entitlement và provisioning profile.
D. Time Profiler, Leaks và CPU counters.
Đáp án đúng: C

Build đã có trên App Store Connect nhưng nhóm tester chưa nhìn thấy trên TestFlight; cần kiểm tra gì?
A. Trạng thái View và màu tint của menu.
B. Trạng thái simulator và chiều rộng màn.
C. Trạng thái model và số lượng bản ghi.
D. Trạng thái build và nhóm được quyền thử.
Đáp án đúng: D

Một crash từ TestFlight không hiển thị tên hàm rõ ràng sau khi phân tích; cần giữ artifact nào?
A. Tệp Preview của màn vừa xảy ra crash.
B. Tệp localization của ngôn ngữ đang chọn.
C. Tệp App Icon phù hợp kích thước thiết bị.
D. Tệp dSYM đúng với build đã được phát hành.
Đáp án đúng: D

Có nhiều build beta của cùng phiên bản 2.0; thông tin nào phân biệt các bản này?
A. Build number của từng build cùng version.
B. Bundle identifier của từng build cùng version.
C. App display name của từng build cùng version.
D. Apple Team ID của từng build cùng version.
Đáp án đúng: A

App có login nhưng người kiểm duyệt chưa có cách truy cập để thử; nhóm cần chuẩn bị gì?
A. Tệp Preview chỉ có layout của màn đăng nhập.
B. Tài khoản hoặc hướng dẫn truy cập dành cho review.
C. Tệp nguồn Swift chứa mật khẩu của người dùng thật.
D. Bộ dữ liệu mock chỉ dùng trong máy phát triển.
Đáp án đúng: B

App cần truy cập camera nhưng thiếu mô tả mục đích sử dụng; cấu hình nào cần rà soát?
A. Usage description của quyền camera trong app.
B. NavigationPath của màn hiển thị camera.
C. Time Profiler của thao tác lấy ảnh.
D. Codable của model lưu metadata ảnh.
Đáp án đúng: A
