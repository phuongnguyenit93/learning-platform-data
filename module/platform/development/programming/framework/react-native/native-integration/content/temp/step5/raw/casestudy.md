Ứng dụng React Native quản lý kho dùng thư viện quét mã vạch chỉ hỗ trợ bridge cũ, trong khi đội đang bật New Architecture trên Android và iOS; bạn lập kế hoạch đánh giá tương thích, thay thế hoặc viết adapter native mà không gián đoạn tính năng như thế nào?
Một màn hình thanh toán cần gọi SDK máy POS có thư viện native cho cả Kotlin và Swift nhưng chưa có wrapper React Native; bạn phân ranh giới logic JavaScript, hợp đồng module và cách xử lý lỗi nền tảng ra sao?
Ứng dụng camera cần truyền luồng khung hình tần suất cao để phát hiện mã QR và đang bị nghẽn khi chuyển dữ liệu về JavaScript; bạn xác định phần xử lý nên giữ ở native và cách đo hiệu quả thay đổi như thế nào?
Một công ty có hai ứng dụng React Native cùng dùng SDK Bluetooth tự phát triển; bạn thiết kế package native dùng chung, quản lý phiên bản API và cơ chế tích hợp theo từng app ra sao?
Đội sản phẩm cần thêm tính năng quét tài liệu chỉ có trên thiết bị mới; bạn định nghĩa API JavaScript có khả năng phát hiện hỗ trợ và fallback trên thiết bị cũ như thế nào?
Nhóm đang tách một native module lớn phụ trách vị trí, camera và cảm biến thành nhiều module; bạn chọn ranh giới trách nhiệm và thiết kế giao diện dữ liệu để hạn chế phụ thuộc vòng ra sao?
Một ứng dụng hỗn hợp dùng React Native cho một phần màn hình và màn hình native cũ cho phần còn lại; bạn tổ chức điều hướng, chia sẻ phiên đăng nhập và khôi phục trạng thái khi chuyển qua lại như thế nào?
Đội gặp lỗi native khi người dùng nâng ứng dụng nhưng gói JavaScript cập nhật qua kênh riêng vẫn gọi API chưa có trong binary; bạn thiết kế kiểm tra khả năng và quy tắc tương thích giữa mã JS và phần native như thế nào?
Một API native trả cấu trúc dữ liệu có timestamp, số nguyên lớn và trường tùy chọn; bạn thiết kế kiểu dữ liệu vượt ranh giới JS–native mà không mất độ chính xác hoặc gây khác biệt Android/iOS ra sao?
Ứng dụng cần SDK bản đồ có component giao diện native và phương thức điều khiển camera; bạn phân biệt phần nào nên là native view và phần nào nên là module nghiệp vụ không có giao diện như thế nào?
Một thư viện React Native được nhiều nhóm sử dụng đang phụ thuộc nội bộ vào một phiên bản SDK native cụ thể; bạn xác định các điểm khóa phiên bản và cách công bố ma trận tương thích ra sao?
Nhóm mobile muốn chuyển toàn bộ xử lý mã hóa từ JavaScript sang C++ thông qua JSI; bạn đánh giá lợi ích, chi phí quản lý vòng đời đối tượng và rủi ro lỗi bộ nhớ như thế nào?
Ứng dụng có màn hình danh sách cùng chức năng trên Android và iOS nhưng hệ thống native hỗ trợ khác nhau; bạn lựa chọn API chung và những capability cần khai báo riêng theo nền tảng ra sao?
Trước khi chọn thư viện native bên thứ ba cho tính năng ghi âm, bạn lập bộ tiêu chí đánh giá hỗ trợ New Architecture, bảo trì, quyền riêng tư, binary size và khả năng kiểm thử như thế nào?
Nhóm viết TurboModule lấy trạng thái pin, nhưng lời gọi từ JavaScript đôi lúc trả về dạng dữ liệu khác với đặc tả; bạn tổ chức spec, Codegen và kiểm thử kiểu dữ liệu hai nền tảng như thế nào?
Một TurboModule cần xử lý thao tác nén ảnh trong nhiều giây mà UI vẫn đáp ứng; bạn quyết định giữa xử lý đồng bộ và bất đồng bộ, giới hạn tài nguyên và thông báo hoàn tất ra sao?
Ứng dụng đang chuyển từ NativeModules cũ sang TurboModules và các màn hình có thể còn dùng wrapper JavaScript trước đó; bạn thiết kế lớp tương thích và kế hoạch loại bỏ API cũ như thế nào?
Codegen thành công trên Android nhưng build iOS thất bại sau khi thêm một kiểu trả về lồng nhau trong spec; bạn khoanh vùng sự khác biệt giữa schema, mã tạo ra và triển khai native như thế nào?
Một thư viện đang khai báo kiểu dữ liệu JavaScript phức tạp mà Codegen không hỗ trợ trực tiếp; bạn tái thiết kế hợp đồng module sao cho có kiểu rõ ràng và giữ ý nghĩa nghiệp vụ như thế nào?
Phương thức native kiểm tra quyền camera trả trạng thái trên Android khác iOS; bạn chuẩn hóa enum hoặc trạng thái public của TurboModule và thể hiện giới hạn nền tảng ra sao?
JS gọi phương thức TurboModule trong lúc component vừa unmount và màn hình khác đã mở; bạn tổ chức cơ chế hủy, giữ kết quả và tránh cập nhật state không còn hợp lệ như thế nào?
Một TurboModule cần tạo và hủy kết nối TCP nhiều lần theo phiên người dùng; bạn xác định ai sở hữu tài nguyên native và lúc nào phải giải phóng khi Catalyst instance thay đổi ra sao?
Trong phát triển, TurboModule hoạt động trên máy Android nhưng bản Release bị lỗi tìm module; bạn điều tra registration, Codegen artifacts, build variants và tối ưu build ra sao?
Nhóm cập nhật spec TurboModule nhưng chỉ rebuild JavaScript và thấy native vẫn trả giao diện cũ; bạn thiết kế quy trình sinh mã, clean build và xác minh artifact theo từng nền tảng như thế nào?
Ứng dụng cần truyền dữ liệu cảm biến liên tục từ native sang JavaScript; bạn thiết kế phát sự kiện có giới hạn tốc độ, chiến lược bỏ mẫu và cơ chế dừng đăng ký như thế nào?
Một TurboModule phát sự kiện trạng thái mạng cho nhiều screen và số listener tăng sau mỗi lần chuyển màn; bạn phát hiện leak và chuẩn hóa việc subscribe/unsubscribe như thế nào?
Một SDK native có callback chỉ được gọi trên main thread nhưng handler JS có thể ra lệnh thực thi công việc nặng; bạn kiểm soát chuyển luồng, trả kết quả và tránh block UI như thế nào?
Module native cần trả lỗi do thiết bị không hỗ trợ NFC, lỗi thiếu quyền và lỗi phần cứng; bạn thiết kế mã lỗi ổn định để JavaScript phân biệt hành động khắc phục như thế nào?
Một phương thức JSI xử lý buffer kích thước lớn cho ảnh được gọi liên tục và sau vài phút ứng dụng crash khó tái hiện; bạn xây quy trình truy dấu ownership, lifetime và phân tích crash native như thế nào?
Package native do nhóm bảo trì phải hỗ trợ ứng dụng còn dùng kiến trúc cũ trong giai đoạn chuyển đổi; bạn thiết kế kiểm thử tích hợp theo hai chế độ và định nghĩa thời điểm bỏ hỗ trợ như thế nào?
Đội đang viết Fabric native component hiển thị biểu đồ từ SDK Android và iOS; bạn xác định props, events và ranh giới cập nhật giao diện để React quản lý state đúng cách như thế nào?
Một Fabric component nhận props màu và kích thước từ JavaScript nhưng chỉ cập nhật trên Android; bạn truy vết Codegen props, triển khai view và lifecycle cập nhật native hai nền tảng ra sao?
Thư viện native map có hành động zoom và di chuyển camera không thuần là trạng thái props; bạn phân biệt thiết kế imperative commands và declarative props trong Fabric như thế nào?
Một Fabric view phát sự kiện chạm lên JavaScript nhưng người dùng bấm nhanh khiến sự kiện bị lặp hoặc đảo thứ tự; bạn đo luồng sự kiện và thiết kế hợp đồng giao tiếp ra sao?
Màn hình có hàng trăm Fabric views nhỏ dẫn đến chậm khi cuộn danh sách; bạn đo chi phí tạo, cập nhật và hủy native views rồi tối ưu cấu trúc UI như thế nào?
Một Fabric component dùng lớp native view chỉ tồn tại trên Android còn iOS cần fallback thuần React; bạn tổ chức lựa chọn nền tảng và công bố các hạn chế render như thế nào?
Đội chuyển native component từ UIManager cũ sang Fabric và mất khả năng cập nhật một thuộc tính sau lần render đầu; bạn xác định khác biệt giữa cơ chế cập nhật props và việc ghi đè view trực tiếp như thế nào?
Component camera native được React mount và unmount liên tục khi chuyển tab, làm camera bị khóa bởi instance cũ; bạn quản lý lifecycle của native view và tài nguyên camera ra sao?
Một Fabric view nhúng TextInput đặc thù không trả vị trí con trỏ chính xác sau thao tác gõ tiếng Việt; bạn điều tra sự đồng bộ sự kiện và state giữa native control với React như thế nào?
Ứng dụng dùng Fabric component làm vùng kéo thả và phát event cho mỗi pixel di chuyển; bạn quyết định phần xử lý gesture nào chạy native, phần nào cập nhật state JS để không gây giật như thế nào?
Một SDK giao diện yêu cầu thao tác chỉ trên main thread trong khi Fabric có thể chuẩn bị thay đổi từ một đường thực thi khác; bạn thiết kế cập nhật UI thread an toàn ra sao?
Fabric view hoạt động tốt khi đang mở nhưng crash khi ứng dụng quay về từ background; bạn phân tích việc tái tạo surface, mounting và tài nguyên native được giữ sai vòng đời như thế nào?
Một component native có thuộc tính callback không còn hợp lệ sau khi đổi route; bạn bảo đảm event từ view cũ không cập nhật màn hình mới trong ứng dụng như thế nào?
Đội muốn thay native video view bằng Fabric component nhưng vẫn cần phụ đề, accessibility và chế độ toàn màn hình; bạn chọn hợp đồng props/events và tiêu chí kiểm thử hai nền tảng ra sao?
Ứng dụng ghi biên bản hiện trường cần chụp ảnh nhưng nhiều người từ chối quyền camera lần đầu; bạn thiết kế xin quyền đúng ngữ cảnh và nhánh trải nghiệm thay thế trên Android/iOS như thế nào?
Ứng dụng định vị cửa hàng cần vị trí gần đúng nhưng SDK đang đòi vị trí chính xác; bạn đánh giá quyền tối thiểu, lời giải thích mục đích và cách hạ cấp tính năng ra sao?
Nhóm gặp tình huống quyền vị trí bị thu hồi khi ứng dụng đang ở nền, nhưng native module vẫn gửi tọa độ cũ; bạn tổ chức tái kiểm tra quyền và ngừng cập nhật như thế nào?
Trên thiết bị Android, một số quyền Bluetooth thay đổi theo phiên bản hệ điều hành; bạn xây capability matrix và nhánh cấp quyền tránh yêu cầu dư thừa như thế nào?
Ứng dụng hỗ trợ chọn ảnh từ thư viện trên cả hai nền tảng nhưng người dùng chỉ cấp truy cập ảnh giới hạn; bạn thiết kế API lựa chọn tệp và xử lý trường hợp quyền thay đổi như thế nào?
Một tính năng ghi âm cần microphone nhưng permission sheet xuất hiện ngay lúc mở ứng dụng và tỷ lệ từ chối cao; bạn thay đổi thời điểm yêu cầu quyền và đo tác động như thế nào?
Ứng dụng gửi thông báo quan trọng từ máy chủ nhưng người dùng có thể tắt quyền notification; bạn thiết kế trạng thái đăng ký, hành vi fallback và đồng bộ token push như thế nào?
Một SDK vị trí bên thứ ba âm thầm bật theo dõi nền sau khi đăng nhập, trong khi sản phẩm chỉ cần vị trí lúc mở bản đồ; bạn kiểm toán quyền, chính sách lifecycle và lưu dữ liệu ra sao?
Ứng dụng quét NFC trên điện thoại không có phần cứng tương ứng; bạn thiết kế nhận diện hỗ trợ, lỗi rõ ràng và luồng công việc thay thế như thế nào?
Một user thay đổi quyền camera trong Settings khi ứng dụng đang background; bạn thiết kế refresh trạng thái permission lúc foreground và tránh màn hình cũ hiển thị sai như thế nào?
Ứng dụng cần ghi âm và lưu tệp vào thư mục chia sẻ trên nhiều phiên bản Android/iOS; bạn đánh giá sandbox, cơ chế chọn tệp và quyền tối thiểu thay vì truy cập rộng như thế nào?
Nhóm muốn chỉ ẩn nút chức năng khi không có quyền nhưng native module vẫn cho gọi API; bạn thiết kế enforcement ở module native và kiểm thử đường gọi trực tiếp từ JavaScript ra sao?
Màn hình bản đồ đăng ký native location listener khi mount nhưng tiếp tục nhận sự kiện sau khi người dùng rời màn hình; bạn xác định vòng đời subscription và tiêu chí dừng theo foreground/background như thế nào?
Ứng dụng mua hàng bị hệ điều hành hủy tiến trình lúc đang thanh toán và sau khi mở lại hiển thị trạng thái chưa hoàn tất; bạn thiết kế khôi phục state từ máy chủ và tránh gửi lệnh thanh toán trùng ra sao?
AppState của React Native báo ứng dụng về foreground nhưng SDK native vẫn đang tạm dừng; bạn tổ chức đồng bộ trạng thái giữa JavaScript và vòng đời Android Activity/iOS scene như thế nào?
Ứng dụng Android bị thay đổi cấu hình trong khi một native module đang giữ tham chiếu Activity cũ; bạn thiết kế sử dụng context và cập nhật lifecycle để tránh memory leak ra sao?
Một tác vụ tải xuống lớn phải tiếp tục khi người dùng chuyển ứng dụng trên Android nhưng giới hạn chạy nền thay đổi theo hệ điều hành; bạn chọn cơ chế lập lịch và cách báo tiến độ thích hợp như thế nào?
Ứng dụng iOS muốn đồng bộ dữ liệu đúng mỗi 10 phút khi đã đóng app, nhưng hệ thống không bảo đảm lịch chạy nền cố định; bạn điều chỉnh thiết kế đồng bộ và kỳ vọng sản phẩm ra sao?
Ứng dụng ghi lại lộ trình đang dùng foreground service Android nhưng notification giải thích hoạt động chưa rõ; bạn thiết kế policy khởi chạy, thông báo và tiêu chí dừng theo ý định người dùng như thế nào?
Một upload bắt đầu trước khi người dùng khóa màn hình iPhone và có thể bị hệ thống tạm dừng; bạn lựa chọn cơ chế truyền tải nền được hỗ trợ và thiết kế resume ra sao?
Một thiết bị Android vào chế độ tiết kiệm pin khiến job đồng bộ bị trì hoãn nhiều giờ; bạn phân biệt lỗi scheduler với giới hạn hệ thống và điều chỉnh thông điệp trạng thái tới người dùng như thế nào?
Người dùng đăng xuất khi native background task vẫn đang đồng bộ dữ liệu tài khoản cũ; bạn bảo đảm việc hủy, phân vùng dữ liệu và không gửi nhầm bản ghi sang tài khoản mới ra sao?
Ứng dụng nhận push khi đang foreground, background và bị kết thúc; bạn thiết kế xử lý deep link sao cho không tạo màn hình trùng hoặc mở nội dung người dùng không có quyền như thế nào?
Một native event đến sau khi React context đã bị destroy trong quá trình reload phát triển hoặc khởi tạo lại; bạn ngăn callback truy cập bridge/runtime không hợp lệ như thế nào?
Ứng dụng có nhiều cửa sổ trên iPad, mỗi cửa sổ mở tài liệu khác nhau nhưng native module dùng một biến currentDocument toàn cục; bạn tái thiết kế ownership và đồng bộ giao diện ra sao?
Màn hình native camera hoạt động bình thường khi app mở nhưng sau cuộc gọi đến camera không được giải phóng; bạn xác định thứ tự pause/resume, quyền và tài nguyên hệ thống cần xử lý như thế nào?
Ứng dụng React Native kéo danh sách 2.000 ảnh bị rơi khung hình trên Android giá rẻ; bạn xác định bottleneck ở JS thread, UI thread, giải mã ảnh hay native view bằng phép đo nào?
Một TurboModule xử lý dữ liệu lớn làm thời gian phản hồi của nút tăng mạnh dù thuật toán chạy ở native; bạn kiểm tra công việc đang chạy trên thread nào và tối ưu ranh giới gọi module như thế nào?
Ứng dụng mở trang đầu chậm hơn rõ rệt ở bản Release dù bản Debug có dữ liệu giả; bạn đo cold start, tải module JavaScript, khởi tạo native SDK và thời điểm render nội dung như thế nào?
Một native camera view khiến bộ nhớ tăng sau mỗi lần đổi tab, sau 50 lần app bị hệ điều hành kill; bạn thiết kế thí nghiệm đo retained objects và xác minh việc giải phóng tài nguyên như thế nào?
JS liên tục gửi 60 cập nhật props mỗi giây cho Fabric chart nhưng biểu đồ giật trên iPhone cũ; bạn cân nhắc gộp cập nhật, dữ liệu bất biến và công việc xử lý trên native như thế nào?
Một native module trả ảnh dạng chuỗi Base64 kích thước lớn, gây RAM tăng và thời gian serialize cao; bạn thiết kế cơ chế truyền dữ liệu hiệu quả hơn và đo lợi ích ra sao?
Ứng dụng đọc sensor 100 lần mỗi giây dù giao diện chỉ vẽ 10 lần mỗi giây; bạn thiết kế sampling, batching và backpressure giữa native event stream với UI như thế nào?
Người dùng báo điện thoại nóng khi ứng dụng theo dõi vị trí suốt ca làm việc; bạn đánh giá chu kỳ GPS, tần suất sự kiện và chế độ tiết kiệm pin mà vẫn đạt độ chính xác ra sao?
Ứng dụng Android gặp ANR sau khi JavaScript gọi module native xử lý database; bạn truy dấu blocking trên main thread, I/O đồng bộ và lựa chọn API async như thế nào?
Crash chỉ xảy ra trên bản arm64 Release, stack trace có mã native không có symbol; bạn chuẩn bị symbol files và quy trình phân tích crash theo build như thế nào?
Một màn hình gesture dùng cả handler JavaScript và native view để kéo thả, khiến sự kiện bị trễ; bạn đo latency input-to-frame và phân ranh giới xử lý gesture ra sao?
Ứng dụng hiển thị quá nhiều log sự kiện native trong bản production dẫn đến chậm và lộ dữ liệu; bạn thiết kế mức log, sampling và loại bỏ trường nhạy cảm như thế nào?
Chạy thử benchmark TurboModule trên simulator cho kết quả tốt nhưng máy Android thật chậm; bạn xác định ma trận thiết bị, thermal throttling và cách đo release build như thế nào?
Đội tối ưu bằng cách chuyển mọi phép tính sang C++ nhưng thời gian tạo/copy dữ liệu tại ranh giới vẫn lớn; bạn dùng profiling để chứng minh hoặc bác bỏ lợi ích của lựa chọn đó như thế nào?
Ứng dụng Android tích hợp native SDK mới nhưng Gradle báo xung đột phiên bản dependency giữa module chính và wrapper; bạn xác định dependency graph và chọn quy tắc giải quyết ra sao?
Build React Native Android chạy ở Debug nhưng crash ở Release do lớp native bị tối ưu hóa; bạn khoanh vùng R8/ProGuard, keep rules và kiểm thử sau sửa như thế nào?
Một TurboModule Android chạy trên máy phát triển nhưng fail ở CI Linux do thiếu NDK hoặc cấu hình toolchain không đồng nhất; bạn khóa phiên bản công cụ và kiểm chứng build tái lập ra sao?
Đội thêm native library chứa mã C++ mà bản build chỉ đóng gói cho arm64, nhưng ứng dụng còn hỗ trợ emulator x86_64; bạn thiết kế ABI strategy và cách xử lý thiết bị không hỗ trợ như thế nào?
App cần camera và Bluetooth, nhưng AndroidManifest từ hai thư viện cùng khai báo quyền chồng lấn; bạn kiểm tra merged manifest và loại bỏ quyền không cần thiết như thế nào?
Một native module phụ thuộc Activity để mở màn cấp quyền nhưng lời gọi phát sinh lúc app đang background và current Activity không có; bạn định nghĩa hành vi chờ hoặc lỗi an toàn ra sao?
Một thư viện native yêu cầu minSdk cao hơn mức ứng dụng đang cam kết; bạn đánh giá số thiết bị bị ảnh hưởng và chiến lược fallback hoặc thay thư viện như thế nào?
Đội tạo nhiều product flavors với endpoint khác nhau nhưng bản staging vô tình gọi môi trường production qua native config; bạn tổ chức biến cấu hình và test binary cuối trước phát hành ra sao?
Một foreground service Android hoạt động trên bản hệ điều hành cũ nhưng bị từ chối trên bản mới do chính sách loại tác vụ; bạn kiểm tra khai báo và thiết kế hành vi hợp lệ như thế nào?
Ứng dụng Android bị lỗi install vì native module kéo theo thư viện có tên package hoặc provider authority trùng; bạn xác định manifest merge và quy tắc namespace để khắc phục như thế nào?
Trong quá trình nâng React Native, bản Android lỗi ở bước CMake khi build phần New Architecture; bạn phân tách lỗi thư viện C++ bên thứ ba, generated code và cấu hình project ra sao?
App Android cần phát hành qua Play nhưng native SDK thêm khả năng truy cập dữ liệu vị trí nền; bạn tổ chức rà soát quyền, mô tả thu thập dữ liệu và thử nghiệm tính năng trước khi nộp như thế nào?
Ứng dụng iOS cần gọi SDK native viết bằng Swift nhưng package React Native hiện chỉ expose API qua Objective-C; bạn tổ chức adapter và bảo đảm tương thích với TurboModule Codegen như thế nào?
Đội cập nhật dependency CocoaPods và build iOS gặp lỗi symbol trùng ở hai SDK có native code; bạn điều tra linkage, version và cấu hình Pods như thế nào?
Một SDK native iOS yêu cầu capability Background Modes nhưng nhóm chỉ bật ở Debug scheme; bạn xác định thay đổi entitlements và kiểm thử archive Release ra sao?
Build iOS thành công trên máy cá nhân nhưng archive từ CI không có signing profile đúng; bạn thiết kế quản lý certificate, provisioning và quyền truy cập khóa ký như thế nào?
Một native view iOS cần truy cập camera nhưng thiếu mô tả quyền trong Info.plist; bạn lập checklist metadata quyền và kiểm tra luồng từ chối khi phát hành như thế nào?
Ứng dụng chạy trên iPhone bình thường nhưng native module crash trên iPad với nhiều scene; bạn phân biệt ứng dụng lifecycle và scene lifecycle trong quản lý cửa sổ như thế nào?
Thư viện React Native có framework iOS chỉ hỗ trợ thiết bị thật, làm build simulator thất bại; bạn kiểm tra slice kiến trúc và chiến lược phân phối XCFramework như thế nào?
Một bản iOS qua TestFlight không gửi push notification dù Debug chạy ổn; bạn kiểm tra entitlement, APNs environment và token đăng ký theo build ra sao?
Ứng dụng mở native photo picker nhưng sau khi quay về JS chưa nhận kết quả nếu người dùng hủy thao tác; bạn thiết kế callback kết thúc và cleanup cho cả thành công lẫn hủy như thế nào?
Đội muốn bật Native AOT hoặc đổi runtime cho một package React Native iOS để tăng tốc khởi động; bạn đánh giá tính phù hợp với kiến trúc React Native hiện hữu và ràng buộc iOS như thế nào?
Một SDK iOS dùng tài nguyên trên main thread và callback từ background queue; bạn định nghĩa thread confinement trong wrapper native để tránh race condition như thế nào?
Ứng dụng iOS phải phát hành App Store với SDK thu thập dữ liệu nhạy cảm; bạn kiểm tra privacy manifest, phần mô tả quyền và các dependency trước khi nộp như thế nào?
Một TurboModule trả vị trí GPS nhưng đội unit test chỉ mock JavaScript và không phát hiện lỗi native Android; bạn thiết kế phân tầng unit, integration và device test để bao phủ ranh giới như thế nào?
Fabric view hoạt động khi mở từ React navigation nhưng lỗi khi khởi tạo độc lập; bạn xây test harness cho native component và xác định fixture cần thiết ra sao?
Ứng dụng xin quyền camera rồi mở preview, nhưng test tự động luôn chạy trên emulator đã cấp quyền; bạn bổ sung ma trận denied, limited, revoked và permission changes như thế nào?
Một SDK native chạy ổn trên simulator nhưng lỗi Bluetooth trên máy thật; bạn phân chia trách nhiệm kiểm thử simulator, physical device và thiết bị ngoại vi giả ra sao?
Đội muốn kiểm thử luồng push dẫn tới một màn native khi app đang ở nền; bạn thiết kế các kịch bản foreground, background, cold start và nhiều thông báo liên tiếp như thế nào?
Một native module dùng event stream và các test sau cùng bắt đầu nhận callback trùng; bạn thiết kế teardown giữa test và phát hiện listener không được gỡ như thế nào?
Ứng dụng bị hủy tiến trình trong lúc tải ảnh rồi mở lại; bạn xác định dữ liệu cần lưu, kết quả upload và cơ chế khôi phục để kiểm thử end-to-end như thế nào?
Nhóm cập nhật React Native và thấy thư viện native chỉ lỗi trên iOS Release; bạn xây compatibility matrix theo kiến trúc, mode, OS và version binary như thế nào?
Đội muốn kiểm thử performance trước và sau khi chuyển sang Fabric; bạn chọn bộ thao tác người dùng, FPS, CPU, RAM và thiết bị đại diện như thế nào?
Ứng dụng có native C++ parser, fuzz test thấy input bất thường làm crash process; bạn tổ chức giới hạn input, báo lỗi an toàn và regression test trước khi đưa vào app ra sao?
Đội thay native module từ bridge sang TurboModule và các test snapshot JS đều đạt, nhưng giá trị trả về sai trên máy Android; bạn thiết kế contract test cho kiểu và nullability hai phía như thế nào?
Một bài test UI phụ thuộc vị trí thật bị flaky giữa các địa điểm; bạn thiết kế fake location provider hoặc test seam ở native layer để tái hiện ổn định như thế nào?
Đội phát hành bản React Native có TurboModule mới nhưng bundle JS từ kênh cập nhật nhanh tới cả binary cũ; bạn thiết kế version gating để tránh gọi hàm chưa tồn tại như thế nào?
Một bản cập nhật ứng dụng có native SDK thanh toán mới không thể sửa chỉ bằng cập nhật JavaScript; bạn lập kế hoạch hotfix và thông báo nâng phiên bản binary cho người dùng ra sao?
Nhóm chuẩn bị phát hành iOS và Android nhưng thông số cấu hình backend khác nhau giữa app bundle và native module; bạn xây bước kiểm tra artifact và smoke test môi trường như thế nào?
Ứng dụng có Fabric view mới chỉ kiểm thử trên một vài thiết bị; bạn chọn staged rollout, cảnh báo crash và ngưỡng rollback theo kết quả vận hành ra sao?
Một bản Android Release crash ngay khi mở trên thiết bị 32-bit do native library thiếu ABI; bạn chuẩn bị quy trình xác minh artifact và đóng phạm vi thiết bị được hỗ trợ như thế nào?
Phát hành iOS gặp từ chối vì ứng dụng khai báo quyền truy cập micro nhưng không giải thích đủ mục đích; bạn phối hợp đội sản phẩm và native để điều chỉnh luồng, metadata và bản thử nghiệm ra sao?
Một native module chứa logging debug làm lộ access token trong báo cáo crash; bạn thiết kế redaction, kiểm tra binary Release và quy trình xử lý dữ liệu đã thu thập như thế nào?
Đội dự kiến chuyển toàn ứng dụng sang New Architecture trong một kỳ phát hành lớn; bạn thiết kế kế hoạch bật theo giai đoạn, kiểm tra từng package và phương án khôi phục thế nào?
Người dùng nâng cấp ứng dụng có dữ liệu ngoại tuyến và một native SDK lưu schema riêng; bạn tổ chức migration, khả năng chạy lại và kiểm tra toàn vẹn khi nâng phiên bản như thế nào?
Ứng dụng dùng thư viện camera bên thứ ba không còn được duy trì nhưng là phụ thuộc của một màn quan trọng; bạn đánh giá rủi ro bảo mật, tương thích hệ điều hành và kế hoạch thay thế ra sao?
Sau khi đổi kiến trúc native, tỷ lệ crash tăng trên một nhóm máy Android nhưng tổng tỷ lệ toàn bộ app vẫn thấp; bạn phân tích số liệu theo ABI, OS, model và build variant như thế nào?
Nhóm cần bàn giao build pipeline cho đội khác và thường gặp lỗi thiết lập thủ công trên máy phát hành; bạn chuẩn hóa JDK, Gradle, Xcode, Pods, signing và hướng dẫn tái lập như thế nào?
Ứng dụng đi qua reverse proxy API nhưng một phiên bản native SDK tiếp tục gọi endpoint cũ ở production; bạn xác định nguồn cấu hình SDK và thiết kế chuyển đổi endpoint an toàn ra sao?
Một chiến dịch phát hành theo khu vực cần bật tính năng native trên thiết bị có khả năng hỗ trợ; bạn thiết kế feature flag kết hợp kiểm tra binary capability và chính sách thu hồi như thế nào?
React Native app gọi native SDK để lấy credential lưu trong Android Keystore hoặc iOS Keychain; bạn thiết kế ranh giới trả dữ liệu cho JS sao cho hạn chế rò rỉ bí mật như thế nào?
Một SDK bên thứ ba yêu cầu gửi định danh thiết bị vào analytics mà sản phẩm chưa có thông báo xin đồng ý; bạn đánh giá dữ liệu thu thập và cơ chế bật tắt qua native integration như thế nào?
Native module nhận đường dẫn file do JS truyền và đọc nội dung bất kỳ; bạn xác định ranh giới sandbox, kiểm tra path và lỗi truy cập trái phép ra sao?
Một deeplink chứa token đăng nhập được chuyển thẳng vào module native, sau đó xuất hiện trong log Android; bạn thiết kế xác minh input và loại bỏ thông tin nhạy cảm khỏi log như thế nào?
Ứng dụng có tính năng chia sẻ file sang app khác qua native intent hoặc share sheet; bạn xác định scope URI, quyền tạm thời và thời điểm thu hồi quyền ra sao?
Một native module nhận chuỗi JSON lớn từ JavaScript và parse bằng thư viện C++; bạn kiểm tra giới hạn kích thước, dữ liệu không hợp lệ và nguy cơ crash theo cách nào?
Ứng dụng theo dõi hành trình lưu tọa độ ở cả JS state và native cache; khi user đăng xuất, bạn thiết kế xóa dữ liệu theo tài khoản và hạn chế retention trên thiết bị như thế nào?
Đội muốn mở mọi certificate validation để debug lỗi kết nối của SDK native ở staging; bạn thiết kế cách chẩn đoán TLS mà không đưa cơ chế bỏ xác minh vào bản Release như thế nào?
