Khi thiết kế mô hình dữ liệu của màn hình danh sách sản phẩm trong Swift, bạn sẽ chọn struct hay class dựa trên ngữ nghĩa giá trị, chia sẻ trạng thái và cách cập nhật giao diện như thế nào?
Một phản hồi API có nhiều trường có thể vắng mặt hoặc bằng null, bạn sẽ dùng Optional và giải mã Codable ra sao để không che giấu lỗi dữ liệu bắt buộc?
Nếu màn hình có các trạng thái đang tải, đã có dữ liệu, không có dữ liệu và gặp lỗi, bạn sẽ mô hình hóa trạng thái bằng enum thế nào để tránh các cờ Boolean mâu thuẫn?
Một lớp dịch vụ mạng đang được gọi trực tiếp từ nhiều view khiến unit test phụ thuộc vào máy chủ thật; bạn sẽ dùng protocol và tiêm phụ thuộc ra sao để dễ kiểm thử?
Một view model giữ callback từ dịch vụ thông báo và callback lại giữ chính view model đó, khiến bộ nhớ không được giải phóng; bạn sẽ nhận diện và xử lý vòng tham chiếu mạnh như thế nào?
Khi hai màn hình cùng cần dùng dữ liệu hồ sơ người dùng nhưng có quyền chỉnh sửa khác nhau, bạn sẽ thiết kế ranh giới sở hữu và truyền trạng thái để tránh ghi đè bất ngờ như thế nào?
Mô hình lưu ngày giao dịch dưới dạng chuỗi ISO nhưng hiển thị sai ngày quanh nửa đêm khi đổi múi giờ, bạn sẽ tách thời điểm tuyệt đối và biểu diễn ngày theo địa phương ra sao?
Một hàm xử lý thanh toán trả lỗi nghiệp vụ, lỗi mạng hoặc lỗi giải mã nhưng UI chỉ hiện thông báo chung, bạn sẽ thiết kế kiểu lỗi và chính sách trình bày cho người dùng thế nào?
Khi một component SwiftUI có nhiều điều kiện hiển thị đan xen trong body, bạn sẽ tách các view con và trách nhiệm dữ liệu ra sao để dễ bảo trì và kiểm tra hành vi?
Một màn hình SwiftUI được tính lại body thường xuyên và vô tình khởi tạo lại đối tượng tải dữ liệu, bạn sẽ phân tích vòng đời trạng thái và chọn vị trí tạo đối tượng thế nào?
Hai hàng trong List dùng chỉ số mảng làm định danh, sau khi chèn phần tử mới thì nội dung và trạng thái ô bị gán nhầm, bạn sẽ thiết kế định danh ổn định và kiểm tra diffing ra sao?
Một biểu mẫu có trường nhập do view cha quản lý nhưng view con cần sửa và phản hồi ngay, bạn sẽ phân biệt vai trò của @State và @Binding trong luồng dữ liệu như thế nào?
Một dịch vụ phiên đăng nhập cần được nhiều màn hình quan sát đồng thời, bạn sẽ chọn cách cung cấp dữ liệu quan sát được và giới hạn phạm vi sở hữu nó trong cây SwiftUI ra sao?
Một màn hình thay đổi dữ liệu trong đối tượng tham chiếu nhưng SwiftUI không cập nhật như mong đợi, bạn sẽ xác định nguyên nhân từ cơ chế quan sát và cách công bố thay đổi thế nào?
Một view đọc quá nhiều trạng thái dùng chung nên bị cập nhật lại khi các giá trị không liên quan thay đổi, bạn sẽ đo và giảm phạm vi phụ thuộc dữ liệu ra sao?
Trạng thái tạm của bộ lọc bị mất sau mỗi lần chuyển tab, trong khi bộ lọc cần được giữ cho phiên thao tác hiện tại, bạn sẽ xác định chủ sở hữu trạng thái ở cấp nào?
Khi dùng NavigationStack để mở chi tiết rồi quay về danh sách, bạn sẽ biểu diễn đường dẫn điều hướng thế nào để hỗ trợ cả thao tác người dùng và điều hướng do sự kiện bên ngoài?
Một liên kết sâu mở trang chi tiết đơn hàng khi ứng dụng chưa đăng nhập, bạn sẽ phối hợp xác thực, khôi phục đường dẫn và tải dữ liệu đích như thế nào?
Ứng dụng có hai luồng điều hướng con cùng muốn trình bày sheet và fullScreenCover, bạn sẽ tổ chức trạng thái hiển thị để tránh mở chồng hoặc đóng nhầm như thế nào?
Khi người dùng chạm nút Quay lại trong lúc màn hình đang lưu biểu mẫu, bạn sẽ quản lý thay đổi chưa lưu, trạng thái chờ và điều hướng để tránh mất dữ liệu thế nào?
Ứng dụng cần hiển thị bản đồ UIKit trong một màn hình SwiftUI, bạn sẽ tổ chức UIViewRepresentable, coordinator và đồng bộ sự kiện hai chiều ra sao?
Một màn hình UIKit cũ cần được đặt trong luồng NavigationStack mới, bạn sẽ cân nhắc UIHostingController, quản lý vòng đời và chuyển dữ liệu qua ranh giới framework thế nào?
Một biểu mẫu dài hiển thị tốt trên iPhone nhỏ nhưng bàn phím che nút xác nhận, bạn sẽ xử lý safe area, cuộn và quản lý focus mà không tạo bố cục cố định ra sao?
Cùng một màn hình SwiftUI cần hoạt động trên iPhone và iPad với chiều rộng thay đổi, bạn sẽ thiết kế bố cục thích nghi và kiểm tra hành vi chia màn hình như thế nào?
Khi người dùng tăng Dynamic Type đến mức rất lớn, nhãn và nút trong giao diện bị cắt, bạn sẽ kiểm tra và điều chỉnh bố cục để giữ khả năng thao tác thế nào?
Một biểu tượng chỉ dùng hình ảnh khiến VoiceOver không thể diễn giải thao tác, bạn sẽ cung cấp nhãn, nhóm phần tử và thứ tự truy cập phù hợp như thế nào?
Ứng dụng hỗ trợ tiếng Việt và tiếng Anh nhưng một số chuỗi dài làm hỏng bố cục, bạn sẽ tổ chức bản địa hóa và kiểm thử giao diện ở các ngôn ngữ khác nhau ra sao?
Giao diện dùng màu để thể hiện trạng thái giao dịch nhưng khó đọc trong Dark Mode và chế độ tương phản cao, bạn sẽ thiết kế tài nguyên màu và tín hiệu bổ sung thế nào?
Sau khi ứng dụng chuyển vào nền, dữ liệu giá hiển thị trên màn hình có thể lỗi thời khi người dùng quay lại, bạn sẽ dùng scenePhase và chính sách làm mới trạng thái ra sao?
Một tác vụ tải dữ liệu vẫn chạy sau khi view đã biến mất khỏi màn hình, bạn sẽ quản lý vòng đời Task và việc hủy phù hợp với SwiftUI như thế nào?
Ứng dụng cho phép mở nhiều cửa sổ trên iPad, nhưng cả hai cửa sổ cùng ghi đè trạng thái điều hướng toàn cục, bạn sẽ phân tách trạng thái theo scene và dữ liệu dùng chung ra sao?
Một thông báo đẩy mở một đơn hàng đã bị xóa khi ứng dụng đang ở nền, bạn sẽ kiểm tra quyền điều hướng và xử lý đích không còn tồn tại thế nào?
Khi hệ điều hành kết thúc ứng dụng và người dùng mở lại, bạn sẽ xác định phần trạng thái nào cần khôi phục và phần nào cần tải lại từ nguồn đáng tin cậy ra sao?
Một màn hình danh sách gọi API trong onAppear và tải lặp nhiều lần khi người dùng quay về, bạn sẽ kiểm tra nguyên nhân và tổ chức tác vụ theo danh tính dữ liệu như thế nào?
Người dùng nhập từ khóa tìm kiếm rất nhanh làm nhiều yêu cầu mạng trả về sai thứ tự, bạn sẽ kết hợp debounce, hủy Task và bảo vệ kết quả mới nhất thế nào?
Một tác vụ async xử lý dữ liệu xong rồi cập nhật trạng thái giao diện từ ngữ cảnh không phù hợp, bạn sẽ dùng MainActor và xác định ranh giới thực thi thế nào?
Hai tác vụ đồng thời cập nhật cùng bộ nhớ đệm, đôi khi làm mất dữ liệu mới nhất, bạn sẽ xem xét actor hoặc một cơ chế cô lập trạng thái như thế nào?
Màn hình tổng hợp cần tải đồng thời ba nguồn độc lập nhưng chỉ hiển thị khi đủ dữ liệu, bạn sẽ chọn cấu trúc tác vụ và xử lý lỗi từng nhánh như thế nào?
Người dùng rời màn hình trước khi một tác vụ dài hoàn tất, nhưng tác vụ lại ghi dữ liệu của phiên trước vào màn hình mới, bạn sẽ thiết kế kiểm tra tính hợp lệ và hủy thế nào?
Một thao tác xử lý ảnh nặng đang chạy trên MainActor làm giao diện đứng, bạn sẽ xác định phần tính toán cần đưa ra khỏi luồng UI và cách chuyển kết quả về an toàn thế nào?
Một async sequence liên tục phát cập nhật từ mạng trong khi view chỉ cần quan sát lúc hiển thị, bạn sẽ quản lý điểm bắt đầu, điểm dừng và áp lực cập nhật như thế nào?
URLSession trả về dữ liệu JSON cùng mã HTTP 500, nhưng ứng dụng vẫn cố giải mã như phản hồi thành công, bạn sẽ thiết kế kiểm tra trạng thái, lỗi và thông báo phục hồi ra sao?
Một API trả thành công HTTP 200 nhưng cấu trúc trường dữ liệu thay đổi khiến Codable thất bại, bạn sẽ ghi nhận lỗi giải mã và đánh giá tương thích phiên bản thế nào?
Ứng dụng tải danh sách phân trang bằng cursor nhưng sau khi refresh xuất hiện bản ghi lặp hoặc mất mục, bạn sẽ kết hợp danh tính ổn định, thứ tự và trạng thái trang ra sao?
Mạng di động chập chờn khiến yêu cầu tạo giao dịch được gửi lại sau timeout, bạn sẽ kiểm soát nguy cơ tạo bản ghi trùng bằng idempotency và quy tắc retry như thế nào?
Khi nhận lỗi 429 hoặc máy chủ tạm quá tải, bạn sẽ thiết kế chính sách thử lại có backoff và giới hạn phù hợp để tránh làm tình trạng quá tải nặng thêm ra sao?
Ứng dụng nhận lỗi 401 đồng thời từ nhiều yêu cầu, khiến nhiều tác vụ cùng làm mới access token, bạn sẽ đồng bộ việc refresh và xử lý yêu cầu chờ như thế nào?
Một màn hình đã tải dữ liệu nhưng mất mạng khi mở lại, bạn sẽ quyết định khi nào dùng cache, hiển thị độ mới và cho phép làm mới thủ công như thế nào?
Người dùng đóng màn hình đang tải tệp lớn, bạn sẽ xử lý việc hủy tải và dọn trạng thái tạm mà không để lại tệp hỏng hoặc bộ nhớ rò rỉ ra sao?
Ứng dụng phải tải tệp lớn và tiếp tục tác vụ khi chuyển xuống nền, bạn sẽ lựa chọn cơ chế URLSession phù hợp và quản lý tiến độ sau khi ứng dụng được mở lại thế nào?
Một API thỉnh thoảng trả kết quả rất chậm nhưng vẫn thành công, bạn sẽ xác định timeout theo loại thao tác và phân biệt hủy do người dùng với lỗi kết nối thế nào?
Khi gửi ảnh lên máy chủ, bạn sẽ quản lý kích thước dữ liệu, tiến độ upload và khả năng thử lại mà không khóa giao diện hay giữ toàn bộ ảnh trong bộ nhớ như thế nào?
Một ứng dụng lưu access token trong UserDefaults và bị cảnh báo kiểm tra bảo mật, bạn sẽ phân biệt dữ liệu cấu hình thông thường với bí mật nên lưu qua Keychain ra sao?
Ứng dụng gửi dữ liệu người dùng tới API trên mạng công cộng, bạn sẽ đánh giá HTTPS, cấu hình bảo vệ kết nối và cách tránh ghi thông tin nhạy cảm vào log thế nào?
Thiết bị báo mất kết nối trong lúc đặt hàng nhưng yêu cầu có thể đã tới máy chủ, bạn sẽ thiết kế bước kiểm tra trạng thái phía máy chủ trước khi người dùng gửi lại như thế nào?
Một ứng dụng ghi nhật ký yêu cầu và phản hồi để gỡ lỗi sản xuất, bạn sẽ lựa chọn trường cần lưu, mã tương quan và cách che dữ liệu cá nhân ra sao?
Khi xây mô hình SwiftData cho ghi chú có nhiều thẻ và nhiều tệp đính kèm, bạn sẽ thiết kế danh tính, thuộc tính và quan hệ để hỗ trợ các truy vấn màn hình như thế nào?
Một màn hình sửa ghi chú bằng SwiftData nhưng dữ liệu chỉ được cập nhật sau khi rời màn hình, bạn sẽ kiểm tra ModelContext, quan sát thay đổi và thời điểm lưu ra sao?
Người dùng tạo ghi chú khi offline rồi đồng bộ sau, nhưng server đã có bản ghi cùng định danh, bạn sẽ xác định quy tắc đồng bộ và xử lý trùng lặp như thế nào?
Một thay đổi phiên bản ứng dụng làm mô hình SwiftData thêm trường bắt buộc, còn người dùng có hàng nghìn bản ghi cũ, bạn sẽ thiết kế và kiểm thử di chuyển schema ra sao?
Ứng dụng xóa một thư mục có nhiều ghi chú liên kết, nhưng yêu cầu nghiệp vụ phải giữ một số dữ liệu, bạn sẽ phân tích quan hệ và chính sách xóa trước khi thay đổi mô hình SwiftData thế nào?
Một truy vấn SwiftData tải toàn bộ hàng chục nghìn bản ghi rồi mới lọc trong view, khiến mở màn hình chậm, bạn sẽ chuyển điều kiện lọc và sắp xếp vào lớp truy vấn ra sao?
Hai thao tác bất đồng bộ cùng sửa một đối tượng SwiftData dẫn tới xung đột hoặc sai trạng thái, bạn sẽ quản lý ngữ cảnh mô hình và ranh giới đồng thời thế nào?
Ứng dụng lưu nháp thay đổi vào SwiftData, nhưng người dùng bấm Hủy và nháp đã ghi vào dữ liệu chính, bạn sẽ thiết kế luồng chỉnh sửa, xác nhận và rollback thế nào?
Khi dữ liệu SwiftData được dùng để hiển thị ngay sau một tác vụ API, bạn sẽ phối hợp ghi dữ liệu, cập nhật quan sát và tránh hiển thị hai phiên bản mâu thuẫn ra sao?
Một đồng bộ định kỳ tải bản ghi từ máy chủ rồi ghi đè mọi thay đổi cục bộ chưa gửi, bạn sẽ thiết kế đánh dấu thay đổi và chính sách giải quyết xung đột theo bản ghi như thế nào?
Nếu ứng dụng có dữ liệu quan trọng nhưng dung lượng thiết bị gần đầy làm thao tác lưu thất bại, bạn sẽ xử lý lỗi lưu và truyền đạt trạng thái chưa được ghi bền vững cho người dùng ra sao?
Một service Swift trả về kết quả phụ thuộc thời gian hiện tại và mạng, bạn sẽ tách đồng hồ và nguồn dữ liệu thành phụ thuộc thay thế được để viết unit test xác định thế nào?
Khi viết test cho view model sử dụng async/await, bạn sẽ chờ trạng thái kết thúc theo tín hiệu có kiểm soát thay vì dùng khoảng ngủ cố định như thế nào?
Một bài UI test XCUITest có lúc thất bại vì thao tác nhanh hơn lúc màn hình tải xong, bạn sẽ xác định điều kiện chờ ổn định và tránh phụ thuộc thời gian máy chạy ra sao?
Ứng dụng cần kiểm thử điều hướng từ màn hình đăng nhập đến chi tiết tài khoản, bạn sẽ tạo dữ liệu thử và cách định danh phần tử truy cập để UI test ít phụ thuộc bố cục thế nào?
Khi lỗi chỉ xuất hiện trên thiết bị thật chứ không xuất hiện trên Simulator, bạn sẽ xây ma trận thiết bị, phiên bản iOS và điều kiện mạng để thu thập dấu vết tái hiện ra sao?
Một bản cập nhật làm nhiều test cũ thất bại vì yêu cầu đã thay đổi, bạn sẽ phân biệt kiểm thử lỗi sản phẩm với kiểm thử có kỳ vọng lỗi thời và giữ truy vết yêu cầu thế nào?
Một thao tác cuộn danh sách dài gây giật dù dữ liệu đã lưu cục bộ, bạn sẽ dùng Instruments để phân biệt nghẽn CPU, bố cục UI và tải ảnh trong khung hình ra sao?
Khi Instruments Time Profiler ghi nhận thời gian cao trong một hàm tạo formatter lặp lại, bạn sẽ kiểm chứng nguyên nhân và đánh giá hiệu quả tối ưu trước–sau như thế nào?
Một màn hình SwiftUI bị hủy nhưng đối tượng view model và ảnh vẫn còn trong bộ nhớ, bạn sẽ dùng Allocations và Leaks để khoanh vùng tham chiếu giữ sống chúng ra sao?
Ứng dụng giải mã ảnh lớn để hiển thị thumbnail và bị kết thúc vì áp lực bộ nhớ khi cuộn nhanh, bạn sẽ đo bộ nhớ và cân nhắc giảm kích thước ảnh trước khi giải mã thế nào?
Khi ứng dụng khởi động chậm trên iPhone đời cũ, bạn sẽ phân rã thời gian tải tiến trình, khởi tạo phụ thuộc và hiển thị khung đầu để chọn phần cần cải thiện ra sao?
Một tác vụ đồng bộ chạy liên tục khi ứng dụng đang ở nền khiến tiêu thụ pin tăng, bạn sẽ dùng Energy Log và dữ liệu thời gian hoạt động để xác định cơ chế cần điều chỉnh như thế nào?
Ứng dụng thấy FPS ổn định nhưng phản hồi chạm chậm khi thao tác tìm kiếm, bạn sẽ phân biệt độ trễ tương tác, công việc trên main thread và chi phí mạng như thế nào?
Sau khi tối ưu một màn hình, mức dùng CPU giảm nhưng bộ nhớ tăng và số lần tải lại ảnh nhiều hơn, bạn sẽ xây phép đo tổng thể để tránh chỉ tối ưu một chỉ số như thế nào?
Một bản build kiểm thử hoạt động với tài khoản nhà phát triển nhưng không cài được cho người thử TestFlight, bạn sẽ rà cấu hình ký mã, bundle identifier và quyền phân phối như thế nào?
Đội phát triển gửi nhiều build lên TestFlight nhưng người thử liên tục báo lỗi trên phiên bản khác nhau, bạn sẽ quản lý số build, nhóm thử nghiệm và thông tin phản hồi để truy vết thế nào?
Một tính năng dùng API mới của iOS gây crash trên hệ điều hành cũ vẫn được ứng dụng hỗ trợ, bạn sẽ kiểm tra tính khả dụng của API và chiến lược hỗ trợ phiên bản tối thiểu ra sao?
Trước khi gửi bản phát hành lên App Store, bạn sẽ xây checklist xác minh quyền truy cập dữ liệu, mô tả quyền riêng tư, ảnh chụp cửa hàng và các luồng chức năng trọng yếu như thế nào?
Ứng dụng có luồng mua hàng hoàn tất trong sandbox nhưng thất bại với cấu hình phân phối thực tế, bạn sẽ thiết kế kiểm thử theo môi trường và cách thu hồi bằng chứng trước phát hành ra sao?
Một bản ứng dụng đã phát hành bị tăng tỷ lệ crash ở thiết bị iOS cũ, bạn sẽ kết hợp crash report, phiên bản build và phân khúc thiết bị để quyết định tạm dừng triển khai như thế nào?
Sau khi phát hành, người dùng báo mất dữ liệu do di chuyển SwiftData ở bản mới dù bộ kiểm thử cài sạch vẫn đạt, bạn sẽ thay đổi chiến lược kiểm thử nâng cấp từ phiên bản cũ ra sao?
Nhóm muốn tăng tốc ra mắt nhưng không có khả năng rút lại ngay một tính năng trên thiết bị đã cài, bạn sẽ cân nhắc feature flag, khả năng tương thích API và kế hoạch xử lý sự cố sau phát hành thế nào?