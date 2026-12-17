Ứng dụng React Native cần gọi SDK quét mã chỉ có trên Android và iOS; cách tích hợp nào phù hợp?
A. Đóng gói SDK vào bundle Metro để chạy như mã JS
B. Tạo native module bọc SDK và công khai API cho JS
C. khai báo SDK trong cấu hình React Navigation
D. Tạo context React để thay phần triển khai native
Đáp án đúng: B

Một native module Kotlin đã biên dịch nhưng JavaScript không gọi được trên Android; nên kiểm tra gì trước?
A. Kiểm tra đăng ký module trong Android package
B. Kiểm tra bản đồ điều hướng có tên route phù hợp
C. Kiểm tra các style Android dùng cùng tên với iOS
D. Kiểm tra màn hình đã gắn listener của AppState
Đáp án đúng: A

Một native module Swift theo kiến trúc bridge cũ chưa hiển thị với JavaScript; bước kiểm tra nào đúng?
A. Kiểm tra khai báo Objective-C cho module Swift
B. Kiểm tra cấu hình bundle identifier của ứng dụng
C. Kiểm tra màn hình chính đã dùng NavigationStack
D. Kiểm tra việc gán màu cửa sổ trong AppDelegate
Đáp án đúng: A

Một hàm native tải ảnh bất đồng bộ và trả kết quả cho JavaScript; hợp đồng Promise nên được xử lý ra sao?
A. Resolve rồi reject để báo đủ hai trạng thái xử lý
B. Resolve sau mỗi tiến độ và reject khi kết thúc
C. Resolve khi thành công, reject khi gặp lỗi
D. Không resolve nếu thao tác hoàn thành từ background
Đáp án đúng: C

Module Android cần mở giao diện hệ thống, nhưng callback có thể chạy trên worker thread; cách tiếp cận nào đúng?
A. Giữ mọi thao tác UI trên thread gọi API ban đầu
B. Chạy mọi cập nhật giao diện qua thread của Metro
C. Chuyển toàn bộ thao tác UI sang thread I/O riêng
D. Chạy cập nhật UI qua main thread Android
Đáp án đúng: D

Module native phát trạng thái thiết bị nhiều lần tới JavaScript, còn màn hình có thể unmount; nên quản lý listener ra sao?
A. Đăng ký lại mỗi render mà giữ nguyên các listener
B. Đăng ký nhận sự kiện rồi hủy đăng ký khi không dùng
C. Dùng callback Promise như một luồng sự kiện vô hạn
D. Giữ một listener mới cho từng request đã hoàn tất
Đáp án đúng: B

SDK máy ảnh tạo ra tệp ảnh rất lớn, còn JavaScript chỉ cần vị trí lưu tệp; cách truyền dữ liệu nào hợp lý?
A. Chuyển toàn bộ byte ảnh thành JSON qua cầu nối
B. Đặt toàn bộ byte vào state của component gốc
C. Sao chép byte ảnh vào tên route trước điều hướng
D. Trả URI tệp và để lớp native xử lý dữ liệu lớn
Đáp án đúng: D

Một native module truy cập micro nhưng ứng dụng chưa có quyền từ hệ điều hành; xử lý hợp lý là gì?
A. Đổi tên module để hệ thống tự cấp quyền micro
B. Xin quyền hệ thống trước khi gọi SDK native
C. thêm trạng thái cho nút mà bỏ bước quyền OS
D. Gọi native trước vì giao diện JS đã xác thực
Đáp án đúng: B

Module Android cần dùng Activity hiện tại nhưng đang chạy khi ứng dụng chưa có màn hình; giải pháp nào an toàn?
A. Kiểm tra Activity tồn tại rồi hoãn thao tác cần UI
B. Gọi thao tác UI trực tiếp từ Application context
C. Tạo Activity mới từ constructor của native module
D. Giữ Activity tĩnh vĩnh viễn trong singleton module
Đáp án đúng: A

Một native module mới hoạt động trên máy lập trình viên nhưng không chạy trong bản đóng gói; phép kiểm tra nào có giá trị nhất?
A. Chạy Jest với mock module mà không build native
B. Kiểm tra TypeScript rồi coi native đã đăng ký
C. Thử module chỉ trong debug với Metro đang chạy
D. Thử module trong build native thật trên thiết bị đích
Đáp án đúng: D

Khi xây dựng TurboModule theo New Architecture, tệp spec khai báo kiểu dùng để làm gì?
A. Thay mọi mã native bằng JavaScript khi đóng gói
B. định vị trí tự động lưu trạng thái điều hướng
C. Biên dịch bố cục JSX thành file giao diện Android
D. Khai báo hợp đồng kiểu cho Codegen native
Đáp án đúng: D

Chữ ký phương thức trong TurboModule spec đổi nhưng mã sinh tự động chưa cập nhật; bước tiếp theo phù hợp?
A. Xóa Metro cache rồi bật hot reload cho JavaScript
B. Chỉnh typed spec nhưng giữ nguyên artifact native
C. Chạy lại Codegen và biên dịch lại phần native liên quan
D. Khởi động lại Metro mà không biên dịch native
Đáp án đúng: C

Một ứng dụng muốn dùng TurboModule nhưng tác giả kỳ vọng mọi module bridge cũ tự thành TurboModule; nhận định nào chính xác?
A. Bất kỳ module cũ nào cũng tự đổi kiểu khi refresh JS
B. TurboModule chỉ hoạt động với mã Dart biên dịch sẵn
C. Đánh giá tương thích rồi chuyển module phù hợp
D. cần thêm Provider quanh NavigationContainer
Đáp án đúng: C

Vai trò nổi bật của JSI khi kết nối mã JavaScript với lớp native là gì?
A. Cho phép tương tác qua giao diện C++ của runtime JS
B. xử lý ký số bản phát hành của ứng dụng Android
C. Thay hoàn toàn công cụ quản lý giao diện của iOS
D. Buộc mọi giá trị phải chuyển thành JSON trước khi gọi
Đáp án đúng: A

Một TurboModule có phương thức đồng bộ rất tốn thời gian xử lý dữ liệu; rủi ro chính nào cần tránh?
A. Làm Hermes tự xóa tất cả biến state của màn hình
B. Khiến Gradle bỏ qua toàn bộ mô-đun Android
C. Chặn luồng gọi JS khiến tương tác ứng dụng giật
D. Khiến hệ điều hành từ chối mọi yêu cầu xin quyền
Đáp án đúng: C

Khi triển khai TurboModule Android, tệp spec JS không trùng phương thức của lớp Kotlin; điều gì cần làm?
A. Đối chiếu chữ ký Codegen với phần triển khai Android
B. Đổi chế độ chạy Metro từ online sang offline
C. thêm style cho view dùng phương thức của module
D. Đổi key của React component để cập nhật phương thức
Đáp án đúng: A

Một TurboModule iOS cần được gọi từ JavaScript theo hợp đồng typed spec; phần nào vẫn phải có?
A. Tạo typed spec rồi chỉ import vào component JS
B. Đăng ký tên module mà không viết implementation
C. Triển khai native tương ứng với phương thức đã khai báo
D. Thêm Objective-C header nhưng bỏ phương thức native
Đáp án đúng: C

Khi lớp native không trả dữ liệu hợp lệ như schema đã khai báo cho JavaScript, phương án nào đúng?
A. Đổi màu của component để tránh báo lỗi runtime
B. Chuẩn hóa payload và lỗi theo native spec
C. Ép TypeScript bỏ kiểm tra kiểu và giữ payload gốc
D. Gửi payload tùy ý vì Codegen luôn tự sửa dữ liệu
Đáp án đúng: B

Một bản OTA thay JavaScript để gọi phương thức native mới nhưng người dùng chưa cập nhật ứng dụng; rủi ro nào xuất hiện?
A. JS gọi API vắng mặt trong binary native cũ
B. OTA luôn nâng phiên bản iOS SDK mà không cần build
C. OTA tự thay quyền Android Manifest khi khởi chạy
D. Phiên bản JS tự cài thêm phương thức vào binary cũ
Đáp án đúng: A

Sau khi cập nhật spec TurboModule, build Android vẫn dùng chữ ký cũ dù TypeScript đã qua kiểm tra; bước chẩn đoán phù hợp?
A. Kiểm tra trạng thái điều hướng của React Navigation
B. Kiểm tra bộ lọc dữ liệu của danh sách FlatList
C. Kiểm tra artifact Codegen và quy trình build native
D. Kiểm tra màu nền của Activity trong tài nguyên XML
Đáp án đúng: C

Khi tích hợp một trình xem bản đồ native thành component React Native theo Fabric, nên xây dựng gì?
A. Native component khai báo props và ánh xạ sang view
B. JS timer tạo ảnh chụp view mỗi khi có thay đổi
C. Một hook điều hướng dùng để thay native component
D. TurboModule chỉ trả chuỗi JSON thay cho mọi native view
Đáp án đúng: A

Một native view Fabric có thuộc tính zoomLevel điều khiển từ JavaScript; cần thiết kế gì để cập nhật ổn định?
A. Định nghĩa prop trong spec và xử lý cập nhật ở native
B. Để JavaScript tự viết trực tiếp vào field Kotlin
C. đọc prop một lần tại thời điểm cài ứng dụng
D. Thay prop thành biến toàn cục của Metro runtime
Đáp án đúng: A

Một native view cần báo sự kiện chọn điểm bản đồ về React; cơ chế phù hợp là gì?
A. Dùng Android Intent để thay mọi sự kiện component
B. trả giá trị một lần qua callback của build root
C. Khai báo event Fabric phát từ native view
D. Đọc DOM event của trình duyệt từ native module
Đáp án đúng: C

Một Fabric component cần phản ứng khi kích thước cha thay đổi; cách xử lý nào phù hợp?
A. Gọi lại Metro bundler mỗi khi native view đổi size
B. Tôn trọng cơ chế đo và layout do framework quản lý
C. Cố định mọi kích thước theo màn hình ở lần đầu
D. Bỏ constraints rồi dùng một kích thước cho mọi máy
Đáp án đúng: B

Một view phát video cần lệnh tạm dừng do JavaScript kích hoạt ngoài việc cập nhật props; hướng tích hợp nào phù hợp?
A. Tạo route mới trong React Navigation cho mỗi lần pause
B. Sửa AndroidManifest khi nhấn nút tạm dừng video
C. Khai báo command có kiểu và xử lý trong native view
D. Ghi lệnh tạm dừng vào theme của ứng dụng đang chạy
Đáp án đúng: C

Trong Fabric, Shadow Tree chủ yếu phục vụ phần nào của hệ thống?
A. Lưu refresh token của người dùng trong JS runtime
B. Biểu diễn cấu trúc, thuộc tính và layout để cập nhật UI
C. Lập lịch background task của Android WorkManager
D. Ký chứng chỉ triển khai cho các bản dựng iOS
Đáp án đúng: B

Một native view đang thay nội dung giao diện từ thread xử lý mạng và gặp lỗi liên quan UI; điều chỉnh nào hợp lý?
A. Luôn gọi thẳng UI từ thread mạng đang dùng hiện tại
B. Chuyển thao tác UI sang thread ghi file của ứng dụng
C. thêm một React.Fragment quanh view trong JS
D. Đưa cập nhật UI về đúng thread giao diện của hệ thống
Đáp án đúng: D

Một custom native view không công bố nhãn cho screen reader dù có nút bên trong; điều gì cần cải thiện?
A. Tăng vùng nhấn của nút nhưng bỏ nhãn hỗ trợ
B. Ánh xạ semantics và thuộc tính accessibility phù hợp
C. Thêm tooltip trong JS mà không map xuống native
D. Đặt view focusable nhưng thiếu nhãn semantics
Đáp án đúng: B

Một component Fabric nhận prop màu mới từ JS nhưng native view giữ giá trị cũ; điểm nào cần kiểm tra?
A. Quyền truy cập vị trí của Android trong Manifest
B. Quy trình đăng ký background fetch của AppState
C. Luồng chuyển prop từ spec đến bước cập nhật native view
D. Khả năng phát âm thanh của hệ điều hành iOS
Đáp án đúng: C

Một nhóm định dùng TurboModule để hiện một view tùy chỉnh cần layout, sự kiện chạm và accessibility; thiết kế nào phù hợp?
A. Dùng native component Fabric cho phần giao diện tùy chỉnh
B. dùng TurboModule và tự vẽ view bằng chuỗi JSON
C. Dùng một lệnh shell chạy khi người dùng chạm màn hình
D. Dùng bộ nhớ cache JS thay cho giao diện native view
Đáp án đúng: A

Một app Android cần truy cập micro thuộc nhóm quyền nhạy cảm; yêu cầu nào thường cần thiết?
A. Đăng ký quyền trong Manifest nhưng bỏ runtime
B. Xin quyền từ JS mà thiếu khai báo trong Manifest
C. Giữ quyền từ lần cài mà không kiểm tra lại
D. Khai báo quyền và xin runtime khi phiên bản OS yêu cầu
Đáp án đúng: D

Một tính năng Android đã khai báo CAMERA trong Manifest nhưng người dùng vẫn từ chối camera; xử lý nào phù hợp?
A. Kiểm tra và xử lý khi quyền bị từ chối
B. Mở camera liên tục đến khi quyền tự được cấp
C. Xóa quyền khỏi Manifest để bỏ hộp thoại xác nhận
D. Giả định quyền được cấp vì Manifest đã hợp lệ
Đáp án đúng: A

Người dùng Android chọn không hỏi lại đối với quyền vị trí; trải nghiệm nào nên cung cấp?
A. Giải thích hạn chế và hướng dẫn mở quyền trong Settings
B. Gọi trực tiếp API vị trí để bỏ qua trạng thái quyền
C. Liên tục mở cùng hộp thoại quyền qua mỗi lần render
D. Xóa cache React rồi thử lại quyền trong background
Đáp án đúng: A

Trên iOS, ứng dụng truy cập camera nhưng thiếu mô tả lý do dùng camera trong Info.plist; cần làm gì?
A. Đăng ký entitlement thay vì usage description
B. Đưa chuỗi giải thích quyền vào component React
C. Thêm quyền camera trong AndroidManifest của app
D. Bổ sung khóa mô tả quyền với nội dung rõ ràng
Đáp án đúng: D

Một tính năng iOS bị từ chối quyền microphone từ trước; ứng dụng nên xử lý lần truy cập tiếp thế nào?
A. Kiểm tra trạng thái và chỉ dẫn người dùng mở Settings
B. Lặp yêu cầu quyền cho đến khi iOS tự đổi trạng thái
C. Xóa local state React để hệ thống trả quyền mặc định
D. Gọi SDK thu âm trước rồi giả định quyền tự cấp
Đáp án đúng: A

iOS cho phép người dùng cấp quyền chỉ với một số ảnh đã chọn; ứng dụng nên giả định gì khi duyệt ảnh?
A. truy cập phạm vi ảnh mà hệ thống đã cho phép
B. kiểm tra quyền lần đầu rồi bỏ qua mọi thay đổi
C. Bắt buộc dùng quyền camera để đọc các ảnh đã chọn
D. Luôn truy cập toàn thư viện nếu đã chọn một ảnh
Đáp án đúng: A

Tính năng gửi thông báo trên Android 13 trở lên cần xem xét quyền nào ở runtime?
A. Quyền ACCESS_FINE_LOCATION cho mọi notification
B. Quyền WRITE_EXTERNAL_STORAGE cho mọi notification
C. Quyền POST_NOTIFICATIONS theo phiên bản OS
D. Quyền READ_CONTACTS cho mọi push từ máy chủ
Đáp án đúng: C

Ứng dụng theo dõi chuyến đi cần lấy vị trí khi chạy nền trên Android; kế hoạch nào phù hợp?
A. dùng quyền camera như một quyền thay thế vị trí
B. Coi quyền foreground là đủ cho mọi lần lấy nền
C. Đánh giá quyền background riêng và giới hạn theo OS
D. Dùng React state để thay mọi quyền vị trí hệ thống
Đáp án đúng: C

Người dùng quay về app sau khi đổi quyền trong Settings hệ điều hành; logic nào nên chạy?
A. thay theme để cưỡng bức hệ thống báo quyền mới
B. Bỏ qua cập nhật vì AppState không liên quan quyền
C. Giữ trạng thái quyền đã cache từ lần cài đầu
D. Đọc lại trạng thái quyền khi ứng dụng trở lại active
Đáp án đúng: D

Một màn vừa mở đã xin tất cả quyền camera, micro và vị trí dù người dùng chưa dùng tính năng; thiết kế tốt hơn là gì?
A. Xin quyền khi người dùng dùng chức năng
B. Yêu cầu quyền lặp lại theo mỗi lần UI rebuild
C. Không xin quyền và cứ gọi trực tiếp SDK native
D. Xin mọi quyền khi khởi động để tránh mỗi lần hỏi
Đáp án đúng: A

App React Native cần nhận biết chuyển đổi foreground/background để tạm xử lý UI; API nào phù hợp?
A. Theo dõi trạng thái bằng useMemo mà không đăng ký gì
B. Theo dõi AppState và dọn listener đúng vòng đời
C. Theo dõi trạng thái qua tên file JS được Metro tải
D. Theo dõi trạng thái qua style của NavigationContainer
Đáp án đúng: B

Android Activity bị tạo lại khi cấu hình hệ thống thay đổi; native module cần tránh cách làm nào?
A. Xử lý trường hợp Activity tạm thời không tồn tại
B. Tách dữ liệu dài hạn khỏi Activity có vòng đời ngắn
C. Giữ Activity cũ trong static field qua mọi lần tạo lại
D. Truy vấn Activity hiện tại khi thật sự cần hiển thị
Đáp án đúng: C

Module native đăng ký broadcast receiver nhưng không hủy khi không còn dùng; rủi ro nào dễ gặp?
A. Receiver luôn buộc ứng dụng cập nhật build number
B. Receiver còn sống, giữ tham chiếu dư thừa
C. Receiver làm iOS đổi toàn bộ trạng thái permission
D. Receiver tự chuyển mã JavaScript thành mã Android
Đáp án đúng: B

Một tác vụ iOS mất nhiều phút nhưng lập trình viên cho rằng JS luôn chạy khi app background; nhận định đúng là gì?
A. Mọi Promise đang chờ đều được iOS bảo đảm hoàn thành
B. Hệ điều hành giới hạn chạy nền, cần cơ chế được hỗ trợ
C. Bật AppState listener là đủ để bỏ giới hạn background
D. JavaScript luôn tiếp tục vô hạn sau khi màn hình khóa
Đáp án đúng: B

Android cần đồng bộ dữ liệu trì hoãn, có thể chạy lại khi đáp ứng điều kiện mạng; chọn cơ chế nào?
A. Dùng một timer JS giữ vô hạn khi ứng dụng bị kill
B. Dùng animation frame để thay bộ lên lịch nền của OS
C. Dùng WorkManager với ràng buộc và retry thích hợp
D. Dùng onLayout của native view để mở phiên đồng bộ
Đáp án đúng: C

Android cần theo dõi định vị liên tục với tác vụ người dùng nhận biết và thông báo đang chạy; thành phần nào thường phù hợp?
A. Dùng WorkManager định kỳ cho phiên theo dõi liên tục
B. Giữ timer JavaScript khi Activity không foreground
C. Dùng background fetch ngắn hạn thay tác vụ liên tục
D. Foreground service đáp ứng yêu cầu của hệ điều hành
Đáp án đúng: D

Ứng dụng nhận push khi không có màn hình JS đang hoạt động; kiến trúc nào an toàn hơn?
A. Gọi setState từ JS dù tiến trình đã bị kết thúc
B. Chuyển mọi push vào một animation chạy liên tục
C. Giả định mọi màn React vẫn mounted để nhận callback
D. Xử lý theo vòng đời thông báo native và cơ chế nền
Đáp án đúng: D

Một deep link đến khi app đã mở, còn đường dẫn khác được dùng khởi động app từ trạng thái đóng; cần làm gì?
A. Xử lý initial URL mỗi lần component được mount
B. Xử lý cả initial URL và sự kiện link khi đang chạy
C. Lắng nghe sự kiện URL chỉ khi app đã mở
D. Đọc AppState nhưng không xử lý native deep link
Đáp án đúng: B

Một native module cần hiển thị trình chọn tệp nhưng Activity không còn foreground khi callback đến; phương án nào an toàn?
A. Kiểm tra vòng đời và hoãn hoặc từ chối thao tác UI
B. Gọi màn chọn tệp trực tiếp từ background thread
C. Giữ Activity trước đó rồi hiển thị bất kể lifecycle
D. Tạo thêm một cửa sổ native không phụ thuộc Activity
Đáp án đúng: A

Một worker nền đã tải lên tệp nhưng app bị kill trước lúc lưu trạng thái thành công; cần bảo vệ điều gì khi chạy lại?
A. Giữ một biến JS toàn cục bất biến qua mọi lần kill
B. Xóa dữ liệu đã tải khi app bị kill để làm lại toàn bộ
C. Tạo một định danh mới mỗi khi ứng dụng khởi động
D. Dùng định danh tác vụ để tránh tải lại gây ghi trùng
Đáp án đúng: D

Khi thao tác chạm React Native chậm nhưng đồ họa vẫn cuộn mượt, nguồn nghẽn nào nên đo đầu tiên?
A. Kiểm tra kích thước icon của ứng dụng khi build
B. Kiểm tra JS thread và thời gian xử lý callback
C. Kiểm tra trạng thái Android Manifest trong repo
D. Kiểm tra file chứng chỉ ký ứng dụng trên thiết bị
Đáp án đúng: B

Cuộn native giật khung hình dù logic JavaScript nhàn rỗi; nơi nào cần được đo kỹ?
A. Tốc độ gõ chữ của trình soạn thảo TypeScript
B. UI thread cùng layout và render native
C. Tệp cấu hình màu của Metro trong thư mục dự án
D. Số lượng route được khai báo trong navigation
Đáp án đúng: B

Một bản build dev chậm khi mở màn nhưng release lại nhanh hơn nhiều; cách đo đúng cho sản phẩm là gì?
A. Đo debug trên device rồi dùng làm số liệu release
B. Chạy simulator profile rồi suy ra cho mọi thiết bị
C. Profile với build gần release trên thiết bị
D. Đo thời gian hot reload thay cho startup time
Đáp án đúng: C

Ứng dụng dùng Hermes cần phân tích hàm JavaScript gây CPU spike; nên ưu tiên công cụ nào?
A. Dùng Android Manifest merger để đo CPU JavaScript
B. Dùng iOS provisioning profile để xem lời gọi hàm
C. Dùng profiler tương thích Hermes để xem thời gian JS
D. Dùng Android signing report để tìm hàm JS nặng
Đáp án đúng: C

Module native phát hàng trăm sự kiện cảm biến mỗi giây và gây nghẽn JS; cải tiến nào phù hợp?
A. Đưa mỗi event vào một màn hình navigation mới
B. Gom hoặc giảm tần suất sự kiện gửi sang JS
C. Phát thêm event trùng để JS xử lý theo nhiều batch
D. Tạo thêm hook đăng ký listener ở mỗi lần render
Đáp án đúng: B

Ứng dụng bị tăng RAM sau mỗi lần mở camera, module giữ Activity trong singleton; nguyên nhân nào đáng ngờ?
A. Cấu hình Metro bundler luôn giữ phiên native cũ
B. Tham chiếu Activity sống lâu gây rò rỉ vòng đời
C. Promise JavaScript luôn tự giữ tất cả Activity cũ
D. Style của React component tự nhân bản ảnh camera
Đáp án đúng: B

Một animation phải chạy mượt ngay cả khi JS thread đôi lúc bận; giải pháp nào đáng cân nhắc?
A. Gọi setState toàn màn để tăng số khung hình vẽ
B. Dùng setInterval JS và tăng số lần gọi mỗi giây
C. Tắt mọi cơ chế lập lịch render của native view
D. Chạy animation phía UI/native khi hỗ trợ
Đáp án đúng: D

Một phương thức JSI đồng bộ gọi tác vụ I/O chậm và làm giao diện phản hồi kém; thay đổi nào hợp lý?
A. Buộc I/O chạy đồng bộ trong callback chạm màn hình
B. Chuyển công việc chậm thành lời gọi bất đồng bộ
C. Chuyển lời gọi thành getState trong JSX render
D. Tăng số lần gọi phương thức mỗi lần người dùng chạm
Đáp án đúng: B

Màn hình danh sách ảnh tạo thumbnail từ ảnh gốc độ phân giải rất lớn và bị OOM; nên tối ưu gì?
A. Giới hạn số hàng nhưng vẫn decode ảnh gốc
B. Đổi FlatList thành ScrollView mà giữ kích thước ảnh
C. Tăng cache để giữ tất cả ảnh đã decode
D. Giảm kích thước decode và quản lý cache ảnh native
Đáp án đúng: D

Thời gian khởi động app chỉ đo lúc reload JavaScript trong dev menu; phép đo nào sát thực tế hơn?
A. Đo cold start trên thiết bị với build release
B. Đo thời gian chạy unit test thay cho cold start
C. Đo một lần hot reload trên simulator không giới hạn
D. Đo thời gian build Metro thay cho thời gian mở app
Đáp án đúng: A

Trong React Native, Metro và Gradle đảm nhiệm các phần công việc khác nhau thế nào?
A. Metro tạo JS bundle, Gradle xây dựng phần Android
B. Metro chạy CocoaPods, Gradle chỉ đổi JS source map
C. Metro ký AAB, Gradle tạo JS bundle cho cả hai OS
D. Metro quản lý provisioning, Gradle dựng app iOS
Đáp án đúng: A

Thư viện native được thêm vào dự án nhưng không autolink trên Android; bước kiểm tra nào đúng?
A. Xóa Metro cache và thử hot reload JavaScript
B. Chạy pod install thay cho cấu hình Gradle Android
C. Đổi package name nhưng không sửa metadata module
D. Xem metadata autolinking và cấu hình Gradle của module
Đáp án đúng: D

Dự án iOS đã thêm dependency native qua CocoaPods nhưng CI vẫn build phiên bản khác; nên kiểm tra gì?
A. Kiểm tra Podfile.lock và cách cài Pods
B. Chạy pod update mỗi build thay vì giữ lockfile
C. Đổi scheme Xcode mà bỏ qua phiên bản CocoaPods
D. Dọn DerivedData rồi tái sử dụng Pods đã cài
Đáp án đúng: A

Sau khi cập nhật TurboModule spec, iOS build báo thiếu phương thức sinh tự động; cần kiểm tra gì?
A. Reset Metro cache mà không chạy lại Codegen
B. Cập nhật typed spec nhưng không rebuild Pods
C. Quy trình Codegen, Pods và compile native được chạy lại
D. Tăng phiên bản JS bundle để dùng artifact cũ
Đáp án đúng: C

Một sản phẩm có bản Android cho staging và production với API endpoint và application ID khác; cách tổ chức nào hợp lý?
A. Dùng cùng application ID rồi đổi API lúc chạy
B. Đổi build type nhưng dùng chung định danh bản app
C. Thay file JS trước build mà không dùng flavors
D. Dùng product flavors cho từng môi trường
Đáp án đúng: D

Trước khi tải Android App Bundle lên cửa hàng, cần bảo vệ thành phần nào cho quy trình ký phát hành?
A. Quản lý danh sách navigation route bằng tệp màu
B. Quản lý nội dung local state trong Metro dev server
C. Quản lý dữ liệu mock Jest trong màn hình đăng nhập
D. Quản lý keystore và khóa ký qua cơ chế bảo mật
Đáp án đúng: D

Ứng dụng iOS compile thành công nhưng không được cài lên thiết bị phân phối thử nghiệm; cần kiểm tra gì?
A. Metro cache và giá trị useMemo của màn chủ
B. Kiểm tra certificate và provisioning profile
C. Android product flavor và quyền Android runtime
D. Tệp layout XML của Android Activity và view
Đáp án đúng: B

Một lỗi chỉ xuất hiện trên Android release sau minify, class native bị loại; nơi nào cần chẩn đoán?
A. Kiểm tra R8 rules và mapping file release
B. Cấu hình test ID của component trên màn chủ
C. Lịch sử navigation của phiên đăng nhập hiện tại
D. Thiết lập JSX formatting trong trình soạn thảo
Đáp án đúng: A

API key được đặt trong JavaScript bundle vì developer nghĩ release build che được dữ liệu; đánh giá nào đúng?
A. Release build chặn hoàn toàn việc trích xuất mã JS
B. Hermes tự chuyển API key thành token không đọc được
C. JS bundle tự mã hóa mọi secret bằng khóa riêng server
D. Dữ liệu đóng trong app client không nên xem là bí mật
Đáp án đúng: D

Một OTA update thay đổi JavaScript nhưng cần thêm SDK native mới; phương án phát hành nào phù hợp?
A. Thay JS bundle và giả định SDK native đã có
B. Cài lại Pods trên máy CI rồi phát hành bằng OTA
C. Phát hành binary native mới rồi cập nhật JS
D. Tăng phiên bản package mà bỏ build native mới
Đáp án đúng: C

Một component gọi native module được mock trong Jest và test qua, nhưng trên máy Android hàm không tồn tại; kiểm thử nào còn thiếu?
A. Thêm test TypeScript với mock module giống cũ
B. Thêm snapshot React nhưng không cài app Android
C. Chạy Jest trên CI với cùng mock của native module
D. Chạy integration test với binary native
Đáp án đúng: D

Một tính năng dùng NFC hoạt động trên máy thật nhưng bài thử simulator cho kết quả không đầy đủ; nên thiết kế ma trận gì?
A. Kiểm thử simulator với bộ giả lập NFC cố định
B. Dùng mock API JavaScript làm bằng chứng NFC thật
C. Thử trên thiết bị có NFC và phiên bản OS
D. Kiểm tra emulator mở màn NFC mà bỏ phần cứng
Đáp án đúng: C

Ứng dụng vừa truy cập camera, vị trí và ảnh, QA chỉ thử trạng thái đã cấp quyền; cần bổ sung gì?
A. Thử quyền đã cấp sau khi khởi động lại app
B. Thử quyền chưa hỏi, từ chối và thu hồi
C. Thử prompt đầu tiên mà bỏ nhánh từ chối
D. Thử quyền camera nhưng bỏ vị trí và ảnh
Đáp án đúng: B

Một native module chạy tốt sau hot reload nhưng crash khi app khởi động lạnh; ca test nào cần có?
A. Kiểm thử đổi theme mà không khởi động lại app
B. Kiểm thử chuyển route trong bộ nhớ của JS
C. Kiểm thử đổi style trong lúc màn đang mounted
D. Kiểm thử cold start và thời điểm đăng ký module native
Đáp án đúng: D

App iOS crash trong bản phát hành nhưng crash log chứa địa chỉ máy khó đọc; cần giữ artifact nào?
A. Tệp Metro cache của bản debug dùng khi lập trình
B. Tệp snapshot Jest của trang khởi động lúc testing
C. Tệp mapping R8 của bản Android khác cùng phiên bản
D. Tệp dSYM phù hợp đúng build để symbolicate crash
Đáp án đúng: D

Một bản Android release crash với tên lớp bị obfuscate, cần phục hồi stack trace; artifact nào hữu ích?
A. Tệp provisioning profile của bản phát hành iOS
B. Tệp mapping R8 đúng bản build phát hành
C. Tệp JSX snapshot từ kiểm thử component React
D. Tệp Podfile.lock từ máy thiết kế của nhóm iOS
Đáp án đúng: B

Một ứng dụng bị cửa hàng hỏi về thu thập dữ liệu định vị và quyền ảnh; nhóm phát triển cần chuẩn bị gì?
A. Kiểm tra tên quyền trong Manifest thay cho công bố
B. Mô tả giao diện mà bỏ danh mục dữ liệu thu thập
C. Khai báo mục đích sử dụng quyền và dữ liệu
D. Viết Info.plist nhưng không công bố dữ liệu xử lý
Đáp án đúng: C

Một bản phát hành native mới có crash rate tăng ở một số máy Android, chưa ảnh hưởng mọi người; chiến lược nào phù hợp?
A. Đẩy toàn bộ bản cập nhật rồi đo crash tổng
B. Tắt crash reporting ở máy lỗi rồi tiếp tục rollout
C. Triển khai theo đợt và theo dõi crash theo phiên bản
D. Phân phối theo vùng mà bỏ qua chỉ số crash
Đáp án đúng: C

Bản JavaScript mới cần phương thức TurboModule v2, nhưng vẫn có thiết bị dùng binary v1; cần làm gì?
A. Gọi phương thức v2 ngay dù không tồn tại ở binary v1
B. Kiểm tra khả năng sẵn có và quản lý tương thích phiên bản
C. Giả định Codegen có thể cài bổ sung API trong binary cũ
D. kiểm tra React version trong màn đăng nhập người dùng
Đáp án đúng: B

Trước khi đưa bản React Native tích hợp native lên production, kịch bản smoke test nào bao phủ rủi ro chính?
A. Thử cold start, quyền, chuyển nền và luồng native quan trọng
B. Chạy Jest cho hook native mà không cài bản native
C. Kiểm thử UI trong debug nhưng bỏ cold start
D. Thử quyền đã cấp nhưng bỏ nhánh quyền bị từ chối
Đáp án đúng: A
