Khi xây dựng ứng dụng Android bằng Kotlin, bạn lựa chọn data class, sealed interface và enum để mô hình hóa các trạng thái màn hình khác nhau như thế nào?
Bạn xử lý nullability trong Kotlin ra sao khi dữ liệu API có thể thiếu trường nhưng giao diện vẫn cần hiển thị giá trị mặc định an toàn?
Bạn phân biệt val với var và kiểu dữ liệu bất biến với cấu trúc mutable khi truyền trạng thái qua nhiều lớp ứng dụng như thế nào?
Trong luồng xử lý có nhiều kết quả thành công, lỗi mạng và lỗi xác thực, bạn dùng kiểu kết quả tường minh trong Kotlin để tránh bắt mọi exception chung ra sao?
Bạn xác định trách nhiệm của coroutine scope và quy tắc hủy tác vụ khi người dùng rời màn hình đang tải dữ liệu như thế nào?
Khi hai coroutine cùng sửa dữ liệu bộ nhớ đệm, bạn kiểm tra race condition và lựa chọn Mutex hoặc bất biến dữ liệu dựa trên tiêu chí nào?
Bạn phân biệt suspend function với Flow trong trường hợp đọc một lần và quan sát dữ liệu thay đổi liên tục từ cơ sở dữ liệu như thế nào?
Nếu hai luồng Kotlin Flow phát sự kiện nhanh hơn UI xử lý, bạn chọn buffer, conflate hoặc collectLatest theo ý nghĩa dữ liệu ra sao?
Bạn xác định khác biệt giữa StateFlow và SharedFlow khi màn hình cần giữ trạng thái hiện tại nhưng thông báo Snackbar chỉ cần phát như sự kiện như thế nào?
Trong ứng dụng dùng Dispatchers.Main, IO và Default, bạn phân chia tác vụ truy cập đĩa, xử lý CPU nặng và cập nhật giao diện để tránh ANR như thế nào?
Khi một coroutine con thất bại nhưng các tác vụ tải dữ liệu độc lập khác vẫn nên hoàn tất, bạn xem xét cấu trúc lỗi và supervisor scope như thế nào?
Bạn quyết định khi nào inject dispatcher hoặc clock để kiểm thử coroutine deterministically thay vì phụ thuộc trực tiếp thời gian thực như thế nào?
Bạn tổ chức các lớp UI, domain và data để một màn hình có thể thay đổi nguồn dữ liệu mà không gắn chặt vào chi tiết API như thế nào?
Khi danh sách sản phẩm có thể lấy từ mạng và từ Room, bạn xác định repository làm nơi thống nhất nguồn dữ liệu cho ViewModel ra sao?
Bạn phân biệt trách nhiệm của Activity, composable và ViewModel để tránh giữ dữ liệu nghiệp vụ trong thành phần có vòng đời ngắn như thế nào?
Nếu màn hình bị xoay khiến Activity tái tạo, bạn kiểm chứng trạng thái nào nên giữ trong ViewModel và trạng thái nào nên được lưu lâu bền ra sao?
Bạn xây dựng UiState đại diện cho đang tải, có dữ liệu, rỗng và lỗi như thế nào để giao diện không hiển thị dữ liệu cũ sai ngữ cảnh?
Khi người dùng tìm kiếm liên tục và mỗi từ khóa tạo một yêu cầu mạng, bạn kiểm soát debounce và hủy truy vấn cũ để tránh kết quả đến sai thứ tự như thế nào?
Bạn kết hợp StateFlow từ repository với trạng thái lọc của màn hình trong ViewModel để tạo luồng dữ liệu một chiều như thế nào?
Nếu có sự kiện điều hướng hoặc hiển thị thông báo phát từ ViewModel, bạn kiểm tra nguy cơ xử lý lại sau đổi cấu hình và chọn cách biểu diễn nào?
Khi nhiều màn hình cùng sửa hồ sơ người dùng, bạn thiết kế một nguồn dữ liệu chung và cơ chế quan sát để tránh trạng thái chênh lệch như thế nào?
Bạn sử dụng SavedStateHandle trong ViewModel để phục hồi tham số và trạng thái tối thiểu sau khi tiến trình bị hệ thống hủy như thế nào?
Bạn xác định mức độ phụ thuộc của ViewModel vào Android framework khi viết unit test và lựa chọn cách tiêm dependency ra sao?
Nếu ứng dụng phải hỗ trợ nhiều tài khoản, bạn bảo đảm luồng dữ liệu và cache của tài khoản trước không rò sang tài khoản mới như thế nào?
Bạn phân biệt state hoisting với việc tạo trạng thái cục bộ bằng remember trong Jetpack Compose qua ví dụ ô tìm kiếm và bộ lọc như thế nào?
Khi composable bị recomposition nhiều lần, bạn giải thích vì sao không nên thực hiện thao tác mạng hoặc ghi cơ sở dữ liệu trực tiếp trong phần thân hàm ra sao?
Bạn lựa chọn remember, rememberSaveable và trạng thái ViewModel theo nhu cầu tồn tại qua recomposition, xoay màn hình và khởi tạo lại tiến trình như thế nào?
Khi một danh sách Compose cập nhật từng hàng, bạn thiết kế immutable UiState và stable key để tránh mất trạng thái của phần tử như thế nào?
Bạn phân tích nguyên nhân recomposition quá nhiều khi truyền một object mutable chứa toàn bộ trạng thái ứng dụng vào nhiều composable con ra sao?
Khi quan sát StateFlow từ Compose, bạn sử dụng cơ chế thu thập theo lifecycle để tránh tiếp tục xử lý UI khi màn hình đã dừng như thế nào?
Bạn xác định lúc nào nên dùng LaunchedEffect, DisposableEffect hoặc SideEffect dựa trên vòng đời tác dụng phụ trong Compose như thế nào?
Nếu một composable mở kết nối quan sát cảm biến, bạn đảm bảo đăng ký và dọn dẹp listener khi nó rời composition ra sao?
Bạn thiết kế callback từ composable con lên ViewModel để giữ luồng dữ liệu một chiều và dễ kiểm thử như thế nào?
Khi một ô nhập liệu có điều kiện kiểm tra định dạng và lỗi từ server, bạn phân chia validation cục bộ với trạng thái lỗi nghiệp vụ ra sao?
Bạn xử lý trường hợp người dùng nhấn nút thanh toán hai lần rất nhanh để UI không tạo hai lệnh nghiệp vụ giống nhau như thế nào?
Bạn lựa chọn LazyColumn thay vì Column cuộn thường với danh sách hàng nghìn bản ghi và kiểm tra việc khôi phục vị trí cuộn ra sao?
Khi một item trong LazyColumn có trường nhập liệu, bạn xác định khóa item và nơi lưu trạng thái để không chuyển nội dung sang hàng khác sau sắp xếp như thế nào?
Bạn thiết kế điều hướng bằng Navigation Compose sao cho tham số route nhỏ gọn và dữ liệu chi tiết được lấy từ repository theo định danh như thế nào?
Nếu người dùng mở một deep link đến màn chi tiết khi chưa đăng nhập, bạn thiết kế điều hướng sau xác thực mà không tạo vòng lặp back stack ra sao?
Bạn phân biệt điều hướng lên màn trước với hành vi quay lại hệ thống khi ứng dụng có tab, màn chi tiết và deep link như thế nào?
Khi màn hình hỗ trợ điện thoại nhỏ, tablet và chế độ cửa sổ linh hoạt, bạn chọn bố cục thích ứng theo kích thước thực tế thay vì tên thiết bị như thế nào?
Bạn bảo đảm giao diện Compose hỗ trợ font scale lớn, TalkBack và thứ tự focus hợp lý khi có form nhiều trường như thế nào?
Nếu một nút chỉ có biểu tượng, bạn kiểm tra semantics và content description để người dùng công nghệ hỗ trợ hiểu đúng hành động ra sao?
Bạn thiết kế hiệu ứng loading, empty state và retry để người dùng nhận biết tình trạng dữ liệu mà không nhầm mất mạng với danh sách rỗng như thế nào?
Khi bật chế độ tối hoặc đổi ngôn ngữ, bạn kiểm tra tài nguyên, màu sắc và định dạng ngày tiền tệ trong Compose ra sao?
Bạn định nghĩa entity, primary key và chỉ mục Room cho bảng đơn hàng cần tra cứu theo tài khoản, trạng thái và ngày tạo như thế nào?
Bạn phân biệt DAO trả về Flow với suspend query khi màn hình cần tự cập nhật sau khi dữ liệu Room thay đổi như thế nào?
Khi một màn hình cần hiển thị đơn hàng và các dòng hàng kèm theo, bạn lựa chọn quan hệ dữ liệu và kiểm tra nguy cơ truy vấn lặp N+1 ra sao?
Bạn bảo đảm cập nhật tồn kho và ghi một dòng lịch sử thay đổi trong Room xảy ra nguyên tử bằng transaction như thế nào?
Nếu phiên bản mới thêm một cột bắt buộc vào bảng đã có dữ liệu, bạn thiết kế migration Room không làm mất dữ liệu người dùng ra sao?
Bạn xây dựng kiểm thử migration từ một bản cơ sở dữ liệu cũ sang schema hiện hành và kiểm tra tính toàn vẹn dữ liệu như thế nào?
Khi thay đổi tên cột hoặc chia bảng trong Room, bạn phân biệt migration có cấu trúc với destructive migration và rủi ro của mỗi cách ra sao?
Bạn phân biệt dữ liệu cấu hình nhỏ lưu trong DataStore với dữ liệu quan hệ nhiều bản ghi lưu trong Room như thế nào?
Bạn xác định chỉ mục Room cần thiết từ câu truy vấn thực tế và kiểm chứng lợi ích với chi phí ghi dữ liệu ra sao?
Nếu truy vấn tìm kiếm trong Room chạy chậm với 100.000 bản ghi, bạn dùng kế hoạch truy vấn và đo thời gian để xác định nút thắt như thế nào?
Bạn xử lý dữ liệu cũ không còn hợp lệ khi người dùng đăng xuất mà vẫn cần giữ dữ liệu ngoại tuyến của tài khoản khác theo chính sách như thế nào?
Bạn thiết kế chiến lược phân trang từ Room lên Compose khi tập dữ liệu lớn và nguồn mạng có thể cập nhật từng phần như thế nào?
Khi ứng dụng cần hoạt động không có mạng, bạn tổ chức nguồn sự thật cục bộ trong Room và cơ chế đồng bộ nền để UI vẫn hoạt động ra sao?
Bạn phân biệt hành động người dùng đã được ghi cục bộ với hành động đã được server xác nhận trong trạng thái hiển thị ngoại tuyến như thế nào?
Trong ứng dụng ghi công việc khi mất mạng, bạn thiết kế outbox chứa lệnh chờ gửi với mã định danh duy nhất và trạng thái xử lý ra sao?
Khi WorkManager gửi lại một thay đổi sau timeout nhưng server đã xử lý thành công, bạn áp dụng idempotency key để tránh tạo dữ liệu trùng như thế nào?
Bạn tổ chức phiên bản bản ghi và thời điểm sửa để phát hiện xung đột khi cùng một ghi chú được cập nhật trên hai thiết bị ngoại tuyến ra sao?
Nếu server và máy khách cùng thay đổi một trường, bạn lựa chọn chính sách xử lý xung đột theo dữ liệu nghiệp vụ thay vì luôn ghi đè bản mới nhất như thế nào?
Bạn đánh giá rủi ro đồng hồ thiết bị bị chỉnh sai khi dùng timestamp để quyết định bản ghi thắng trong quá trình đồng bộ như thế nào?
Khi xóa bản ghi ở một thiết bị offline, bạn dùng tombstone hoặc trạng thái xóa để ngăn dữ liệu cũ xuất hiện lại sau đồng bộ ra sao?
Bạn phân biệt đồng bộ tăng dần theo cursor với tải lại toàn bộ dữ liệu, và cách phát hiện cursor hết hiệu lực sau thời gian mất mạng dài như thế nào?
Bạn bảo đảm việc lấy dữ liệu trang mới và cập nhật sync cursor được commit nhất quán để không bỏ sót bản ghi sau crash ra sao?
Nếu kết nối chuyển liên tục giữa Wi-Fi và di động, bạn thiết kế retry có backoff và điều kiện mạng để hạn chế hao pin, băng thông như thế nào?
Khi người dùng nhập dữ liệu offline rồi thay đổi tài khoản trước lúc đồng bộ, bạn xác định chủ sở hữu và chính sách gửi hàng đợi tồn đọng ra sao?
Bạn kiểm tra cách UI phản ánh trạng thái đang chờ đồng bộ, xung đột và lỗi vĩnh viễn để người dùng không tưởng rằng dữ liệu đã lên server như thế nào?
Nếu backend trả lỗi 429 hoặc 503 trong khi gửi hàng đợi, bạn phân biệt retryable error với lỗi phải cần người dùng can thiệp ra sao?
Bạn thiết kế kiểm thử đồng bộ khi ứng dụng bị kill giữa lúc gửi dữ liệu, server phản hồi muộn hoặc đồng bộ hai lần song song như thế nào?
Khi thiết bị mở lại sau nhiều tuần ngoại tuyến, bạn kiểm tra thứ tự áp dụng bản cập nhật, giới hạn khối lượng tải và schema cũ như thế nào?
Bạn quyết định khi nào dùng WorkManager thay vì coroutine gắn với ViewModel để xử lý công việc phải tiếp tục sau khi màn hình biến mất như thế nào?
Bạn chọn OneTimeWorkRequest, PeriodicWorkRequest và unique work dựa trên yêu cầu đồng bộ một lần, định kỳ và chống enqueue trùng như thế nào?
Khi công việc chỉ nên chạy khi có mạng và pin không thấp, bạn cấu hình constraints của WorkManager và lý giải giới hạn cam kết thời điểm chạy ra sao?
Bạn phân biệt kết quả Success, Retry và Failure của Worker khi server trả lỗi tạm thời, lỗi dữ liệu và lỗi xác thực như thế nào?
Nếu nhiều màn hình cùng yêu cầu đồng bộ toàn bộ dữ liệu, bạn thiết kế unique work và chính sách thay thế hay giữ work đang chạy ra sao?
Bạn bảo đảm chuỗi công việc upload trước, download sau chỉ thực hiện bước tiếp theo khi các điều kiện của bước trước đạt như thế nào?
Khi công việc có thể kéo dài trong lúc ứng dụng ở nền, bạn đánh giá giới hạn chạy nền, khả năng hiển thị tiến độ và loại work phù hợp ra sao?
Bạn kiểm tra cách WorkManager xử lý process death và khởi động lại để bảo đảm công việc idempotent và không mất dấu tiến trình như thế nào?
Nếu một Worker đọc bản ghi trong Room rồi phát lệnh mạng, bạn quản lý transaction và độ dài khóa để không giữ khóa cơ sở dữ liệu khi chờ mạng ra sao?
Khi hàng đợi đồng bộ có hàng nghìn bản ghi, bạn giới hạn batch, retry và backpressure để không gây tiêu hao tài nguyên quá mức như thế nào?
Bạn phân biệt công việc cần phản hồi ngay với công việc chịu lập lịch hệ thống để không chọn WorkManager cho thao tác điều khiển thời gian thực như thế nào?
Bạn xử lý quyền truy cập camera, vị trí hoặc thông báo theo nguyên tắc chỉ xin khi cần và giải thích rõ mục đích trong giao diện như thế nào?
Nếu ứng dụng dùng ảnh do người dùng chọn, bạn đánh giá bộ chọn ảnh hệ thống so với yêu cầu quyền đọc toàn bộ thư viện về bảo mật ra sao?
Bạn phân biệt dữ liệu nhạy cảm cần mã hóa khi lưu, dữ liệu có thể ở Room và khóa bí mật không nên nhúng trong APK như thế nào?
Khi lưu token xác thực, bạn lựa chọn vùng lưu trữ và chính sách làm mới, thu hồi để giảm thiểu rủi ro nếu thiết bị bị mất như thế nào?
Bạn bảo vệ giao tiếp HTTPS và xử lý kiểm tra chứng chỉ trên Android mà không tắt xác thực TLS khi gặp máy chủ cấu hình sai như thế nào?
Nếu ứng dụng hiển thị dữ liệu cá nhân ở thông báo và màn hình đa nhiệm, bạn kiểm tra nguy cơ lộ thông tin và chính sách che nội dung ra sao?
Khi có đăng xuất hoặc thu hồi phiên từ server, bạn xử lý dữ liệu Room, hàng đợi offline và công việc WorkManager đang chạy như thế nào?
Bạn tổ chức unit test cho ViewModel bằng fake repository và coroutine test dispatcher để kiểm chứng trạng thái loading, success và error ra sao?
Bạn kiểm thử luồng StateFlow theo thứ tự phát dữ liệu khi người dùng nhập từ khóa liên tục và kết quả API đến không đúng thứ tự như thế nào?
Khi viết Compose UI test, bạn sử dụng semantics và test tag để tìm phần tử theo hành vi thay vì phụ thuộc tọa độ pixel ra sao?
Bạn thiết kế bài kiểm thử điều hướng từ danh sách sang chi tiết, quay lại và khôi phục trạng thái sau đổi cấu hình như thế nào?
Bạn kiểm chứng một migration Room giữ nguyên dữ liệu, khóa ngoại và chỉ mục bằng test trên database được tạo từ schema cũ như thế nào?
Bạn tổ chức integration test với fake API trả lỗi timeout, dữ liệu trùng và phiên làm việc hết hạn để kiểm tra cơ chế đồng bộ ra sao?
Khi kiểm thử WorkManager, bạn giả lập constraints và các lần retry để xác nhận work không chạy sai thời điểm hoặc bị nhân đôi như thế nào?
Bạn sử dụng kiểm thử trên emulator và thiết bị thật để phát hiện khác biệt về phiên bản Android, kích thước màn hình và nhà sản xuất như thế nào?
Nếu lỗi chỉ xuất hiện khi xoay màn hình trong lúc đồng bộ, bạn xây dựng kịch bản tái hiện có process recreation và luồng dữ liệu bất đồng bộ ra sao?
Bạn kiểm tra khả năng tiếp cận bằng TalkBack, cỡ chữ lớn và chế độ tương phản cao trong bộ test phát hành như thế nào?
Khi người dùng báo ứng dụng treo mà log không thể hiện lỗi rõ, bạn thu thập traces và đo ANR để xác định luồng chính đang bị chặn ra sao?
Bạn sử dụng Android Studio Profiler để phân biệt thời gian CPU, cấp phát bộ nhớ, network và database khi màn hình danh sách bị lag như thế nào?
Trong Jetpack Compose, bạn xác định nguyên nhân dropped frames từ recomposition không cần thiết, layout phức tạp hay tác vụ nặng trên main thread như thế nào?
Bạn thiết kế macrobenchmark cho thời gian khởi động và thao tác cuộn danh sách để đánh giá hiệu năng trước và sau tối ưu ra sao?
Khi ứng dụng khởi động chậm vì mở cơ sở dữ liệu, khởi tạo SDK và tải nhiều dữ liệu cùng lúc, bạn ưu tiên hoãn công việc nào để giảm thời gian tới UI hữu ích như thế nào?
Bạn phân tích nguy cơ memory leak khi ViewModel hoặc singleton giữ tham chiếu Activity, Context và listener sau khi màn hình bị hủy ra sao?
Bạn kiểm tra kích thước ảnh tải về, giải mã bitmap và cache để tránh OOM khi hiển thị danh sách ảnh dài trên điện thoại bộ nhớ thấp như thế nào?
Nếu tác vụ đồng bộ định kỳ làm hao pin, bạn đo số lần thức thiết bị, dung lượng mạng và thời gian CPU để điều chỉnh lịch WorkManager ra sao?
Bạn dùng R8, resource shrinking và Android App Bundle để giảm dung lượng phát hành mà vẫn bảo đảm tính năng cần dùng hoạt động ra sao?
Trước khi phát hành Google Play, bạn chuẩn bị application ID, version code, app signing và các biến thể build debug/release theo quy tắc nào?
Bạn xây dựng quy trình kiểm thử internal và closed testing trước khi triển khai production, và xác định tiêu chí dừng rollout như thế nào?
Nếu bản phát hành mới có tỷ lệ crash tăng nhanh trên một phiên bản Android, bạn xác định cách dùng staged rollout, theo dõi tín hiệu và hướng xử lý ra sao?
Bạn kiểm tra những yêu cầu về target SDK, quyền truy cập, biểu mẫu an toàn dữ liệu và chính sách Google Play tại thời điểm phát hành như thế nào?
Khi tải bản cập nhật cho người dùng, bạn xây dựng chiến lược migration dữ liệu và khả năng phục hồi nếu ứng dụng bị ngắt giữa quá trình nâng cấp ra sao?
Bạn phân biệt ký phát hành, bảo vệ khóa upload và theo dõi crash theo version code để hỗ trợ điều tra sự cố sau phát hành như thế nào?
Bạn thiết kế dashboard sau phát hành đo crash-free users, ANR, thời gian khởi động và tỷ lệ đồng bộ thất bại theo phiên bản như thế nào?
