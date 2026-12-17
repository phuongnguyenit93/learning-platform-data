Một ứng dụng Flutter quản lý đơn hàng có các màn hình đăng nhập, danh sách, chi tiết và chỉnh sửa; khi người dùng đăng xuất từ màn hình chi tiết, nhóm cần xác định ranh giới navigation và trạng thái dùng chung nào để không thể quay lại dữ liệu cũ?
Một nhóm phát triển tổ chức toàn bộ widget, service gọi API và logic lưu trữ trong một file main.dart, khiến mỗi thay đổi gây xung đột; nhóm cần chia cấu trúc dự án theo tính năng và trách nhiệm như thế nào?
Một ứng dụng di động và web dùng chung logic đặt lịch, nhưng giao diện web cần thanh điều hướng bên còn mobile dùng thanh dưới; nhóm cần tách layout thích ứng khỏi quy tắc nghiệp vụ ra sao?
Một sản phẩm có ba môi trường dev, staging và production, nhưng ứng dụng cài từ staging đôi lúc gọi API production; nhóm cần thiết kế cấu hình build và cơ chế nhận diện môi trường thế nào?
Một ứng dụng Flutter cần hỗ trợ thiết bị Android cũ và trình duyệt hiện đại, trong khi một package chỉ chạy trên nền tảng mới; nhóm cần xác định giới hạn phiên bản và fallback theo môi trường ra sao?
Một dự án có nhiều package nội bộ cùng khai báo phiên bản Flutter/Dart khác nhau, khiến pub get chọn dependency khó dự đoán; nhóm cần quản lý phiên bản SDK và package constraints thế nào?
Một ứng dụng gồm thư viện tính giá dùng chung và app Flutter, nhưng mọi package lại import trực tiếp widget của app; nhóm cần điều chỉnh chiều phụ thuộc để cho phép test và tái sử dụng ra sao?
Một nhóm muốn chuyển từ Navigator thủ công sang router khai báo, nhưng dự án có hàng trăm route và deep link đã phát hành; nhóm cần lập kế hoạch migration giữ tương thích URL như thế nào?
Một ứng dụng mở splash, gọi API kiểm tra phiên rồi hiển thị trang chủ, nhưng trên mạng chậm splash tồn tại vô thời hạn; nhóm cần mô hình hóa trạng thái khởi động và các đường thất bại ra sao?
Một tính năng bắt đầu dùng webview nhưng sau này phải có bản tương ứng trên desktop; nhóm cần thiết kế lớp abstraction và danh sách capability để tránh khóa logic vào plugin một nền tảng như thế nào?
Một form lưu dữ liệu nháp qua nhiều màn hình nhưng chỉ cần tồn tại trong quy trình tạo hồ sơ, không tồn tại toàn ứng dụng; nhóm cần chọn scope state và cơ chế giải phóng như thế nào?
Một nhóm dùng khóa global để truy cập Navigator từ mọi service, khiến test khó thay thế và hành vi chuyển trang phụ thuộc ngầm; nhóm cần tổ chức yêu cầu điều hướng qua boundary ra sao?
Một ứng dụng có màn hình dashboard chứa năm feature độc lập nhưng cùng đọc thông tin phiên đăng nhập, nhóm cần phân định dữ liệu phiên, dữ liệu feature và cache dùng chung như thế nào?
Một trang sản phẩm cần tối ưu cho tablet và desktop bằng bố cục hai cột, nhưng hành vi chọn sản phẩm phải giống điện thoại; nhóm cần xây logic điều hướng và widget thích ứng thế nào?
Một ứng dụng hỗ trợ đổi theme và locale trong lúc chạy, nhưng nhiều widget chỉ đọc cấu hình ở initState và không cập nhật; nhóm cần xác định nguồn trạng thái và cơ chế rebuild như thế nào?
Một tính năng cần hiển thị nội dung khác theo gói người dùng, nhưng quyền được đọc từ nhiều màn hình và bị cache khác nhau; nhóm cần quản trị feature flags và dữ liệu quyền thế nào để tránh lệch?
Một ứng dụng cần thu thập crash và log nhưng phải tránh ghi thông tin khách hàng, nhóm cần xác định ranh giới logging, telemetry và xử lý dữ liệu cá nhân như thế nào?
Một bản Flutter web được phục vụ dưới đường dẫn con thay vì root, khiến asset và route không tải được; nhóm cần kiểm tra base path, cấu hình hosting và router theo môi trường ra sao?
Một ứng dụng có một số tính năng dùng isolate xử lý dữ liệu và tính năng khác gọi native plugin, nhóm cần phân định công việc được chạy trong isolate và công việc phụ thuộc main isolate ra sao?
Một nhóm chỉ kiểm thử trên emulator Android và bất ngờ gặp lỗi bàn phím vật lý trên desktop; nhóm cần xây ma trận nền tảng và các chế độ tương tác từ đầu dự án như thế nào?
Một người dùng mở đường dẫn trực tiếp đến màn chi tiết đơn hàng khi chưa đăng nhập; nhóm cần thiết kế redirect lưu đích ban đầu và kiểm tra quyền sau đăng nhập như thế nào?
Một ứng dụng Flutter web dùng đường dẫn URL có query filter, nhưng khi người dùng bấm Back bộ lọc không quay về trạng thái trước; nhóm cần đồng bộ router state và filter state ra sao?
Một ứng dụng có tab Trang chủ, Đơn hàng và Hồ sơ; mỗi tab cần giữ vị trí cuộn khi chuyển tab nhưng xóa khi đăng xuất, nhóm cần tổ chức cây navigation và vòng đời tab như thế nào?
Một trang thanh toán có bước xác nhận và một dialog lỗi, nhưng thao tác Back trên Android bỏ qua dialog rồi quay về giỏ hàng không an toàn; nhóm cần định nghĩa ưu tiên pop và chặn quay lại ra sao?
Một thông báo đẩy chứa mã đơn hàng dẫn vào màn chi tiết, nhưng người dùng đang xem một tài khoản khác; nhóm cần xác thực tài khoản và trạng thái đích trước khi điều hướng như thế nào?
Một router hỗ trợ deep link dạng mã khuyến mãi nhưng app mới cài phải qua onboarding trước, nhóm cần lưu và tiêu thụ ý định điều hướng ban đầu ra sao?
Một màn hình chi tiết có các route con như bình luận và chỉnh sửa, nhưng refresh trình duyệt tại route con tạo lỗi khởi tạo; nhóm cần cấu hình định tuyến trực tiếp và trạng thái tải dữ liệu theo URL như thế nào?
Một ứng dụng dùng Navigator stack thủ công trên mobile, nhưng trên web địa chỉ URL không thay đổi khi điều hướng; nhóm cần chọn mô hình route phục vụ lịch sử trình duyệt thế nào?
Một người dùng bấm liên tục nút mở chi tiết khiến nhiều route giống nhau xuất hiện trong stack; nhóm cần xác định cơ chế chống thao tác lặp và quản lý danh tính route ra sao?
Một ứng dụng cho phép mở hai tài liệu khác nhau trên desktop, nhưng dùng một instance state global khiến nội dung tài liệu này ghi đè tài liệu kia; nhóm cần thiết kế scope theo cửa sổ hoặc route như thế nào?
Một ứng dụng dùng nested Navigator cho từng tab, nhưng khi mở trang đăng nhập nó chỉ phủ một tab thay vì toàn màn hình; nhóm cần xác định navigator gốc và navigator nhánh ra sao?
Một luồng thanh toán mở ứng dụng ngân hàng rồi nhận callback bằng deep link, nhưng callback có thể đến hai lần; nhóm cần thiết kế xác minh trạng thái và điều hướng idempotent thế nào?
Một route chi tiết chấp nhận ID trong URL nhưng màn hình tin rằng ID có sẵn trong state của danh sách; khi người dùng chia sẻ link app crash, nhóm cần tách dữ liệu định danh route khỏi cache như thế nào?
Một màn hình lọc dữ liệu có tham số tìm kiếm dài, khiến router tự encode URL khác nhau giữa web và mobile; nhóm cần kiểm tra serialization, decoding và tương thích deep link ra sao?
Một tính năng mở một modal route chứa form, nhưng đóng modal từ thao tác hệ điều hành không gọi callback của nút Hủy; nhóm cần bảo đảm xử lý cleanup theo mọi đường thoát thế nào?
Một ứng dụng có chính sách chặn truy cập route dựa trên quyền, nhưng quyền được tải bất đồng bộ sau router redirect đầu tiên; nhóm cần tránh vòng chuyển hướng và nhấp nháy màn hình ra sao?
Một cấu hình chuyển tiếp từ /orders/old-id sang URL mới đã công bố, nhưng khách hàng giữ bookmark cũ; nhóm cần quản lý route alias và điều kiện ngừng hỗ trợ ra sao?
Một sản phẩm cho phép người dùng đổi ngôn ngữ khi đang mở deep link, nhưng đường dẫn có tiền tố locale; nhóm cần thay route mà vẫn giữ ID đối tượng và trạng thái hợp lệ như thế nào?
Một người dùng mở file qua hệ điều hành trên desktop và ứng dụng cần mở màn import, nhưng app hiện chỉ định tuyến từ nút nội bộ; nhóm cần tích hợp external navigation intent và trạng thái khởi động ra sao?
Một ứng dụng chuyển trang sau khi API trả kết quả, nhưng người dùng đã rời màn hình trong lúc chờ; nhóm cần xác nhận widget hoặc route còn hợp lệ trước khi thay stack như thế nào?
Một màn hình Flutter có nhiều StatefulWidget tự quản lý bản sao giỏ hàng, khiến tổng tiền trên các tab khác nhau; nhóm cần xác định một nguồn sự thật và cách phát tán thay đổi ra sao?
Một nhóm dùng ChangeNotifier cho trạng thái dùng chung và gọi notifyListeners mỗi khi gõ một ký tự, khiến cả trang dashboard rebuild; nhóm cần tách phạm vi lắng nghe và đo rebuild như thế nào?
Một ứng dụng sử dụng Riverpod hoặc Bloc cho dữ liệu sản phẩm nhưng một widget còn giữ bản sao trong setState; nhóm cần phân định state cục bộ và state chia sẻ để tránh dữ liệu cũ như thế nào?
Một màn hình tìm kiếm gửi request mới sau từng lần nhập nhưng kết quả request cũ đến sau và ghi đè kết quả mới; nhóm cần quản lý thứ tự, hủy request và phiên bản truy vấn ra sao?
Một danh sách đơn hàng có chế độ loading, empty, error và data nhưng UI dùng một cờ isLoading cùng danh sách rỗng; nhóm cần mô hình hóa các trạng thái có thể phân biệt như thế nào?
Một provider trạng thái giữ dữ liệu khách hàng từ phiên trước sau khi chuyển tài khoản, khiến tài khoản mới nhìn thấy tên cũ trong vài giây; nhóm cần đặt ranh giới cache và quy trình reset ra sao?
Một đối tượng model có list mutable dùng chung giữa các widget, khiến đổi một item không kích hoạt render; nhóm cần đặt quy tắc cập nhật bất biến và phép kiểm state như thế nào?
Một form cấu hình cần cho người dùng bấm Hủy để bỏ thay đổi nháp, nhưng hiện chỉnh trực tiếp global state; nhóm cần tách draft state và committed state thế nào?
Một ứng dụng có màn offline chỉnh sửa đơn hàng và màn online cập nhật cùng đơn, khiến khi đồng bộ giá trị giao diện dao động; nhóm cần xác định cách hòa giải state optimistic và server-confirmed ra sao?
Một màn dashboard nhận luồng sự kiện WebSocket liên tục, khiến biểu đồ render 60 lần mỗi giây dù dữ liệu cần hiển thị mỗi giây; nhóm cần áp dụng buffering và throttling cập nhật UI như thế nào?
Một widget đăng ký StreamSubscription trong initState nhưng không hủy khi dispose, khiến màn cũ vẫn xử lý dữ liệu và memory tăng; nhóm cần thiết kế cleanup và test vòng đời ra sao?
Một màn hình sử dụng FutureBuilder với future được tạo lại trong build, khiến mỗi lần parent rebuild đều gọi API mới; nhóm cần xác định ownership của Future và chiến lược cache như thế nào?
Một danh sách dùng key theo index rồi chèn item vào đầu, khiến trạng thái checkbox chuyển sang hàng khác; nhóm cần chọn khóa ổn định và kiểm tra sự tái sử dụng Element như thế nào?
Một controller TextEditingController được tạo trong build của widget, làm con trỏ nhập liệu bị đặt lại sau mỗi cập nhật; nhóm cần quản lý vòng đời controller theo State ra sao?
Một state manager giữ toàn bộ danh sách 100.000 mặt hàng trong RAM, trong khi chỉ 20 item được hiển thị; nhóm cần quyết định phạm vi cache, phân trang và mô hình hóa dữ liệu ra sao?
Một người dùng bấm lưu hai lần liên tiếp, tạo hai mutation khác nhau trên cùng hồ sơ; nhóm cần xác định trạng thái đang gửi, khóa thao tác và idempotency của API ra sao?
Một tính năng có state riêng cho hai cửa sổ desktop nhưng một provider được khởi tạo tại root toàn ứng dụng, khiến lựa chọn của cửa sổ này làm đổi cửa sổ kia; nhóm cần đặt scope state như thế nào?
Một màn hình đọc trạng thái quyền vị trí từ plugin và quyền này thay đổi khi ứng dụng ở nền; nhóm cần cập nhật state theo app lifecycle và sự kiện nền tảng ra sao?
Một nhóm lưu token đăng nhập cùng state hiển thị của toàn app, khiến mọi widget rebuild khi token refresh; nhóm cần tách dependency và giới hạn phạm vi thông báo như thế nào?
Một màn chi tiết dùng Hero animation trong khi cả hai route truy cập cùng state model, nhưng dữ liệu đổi giữa animation khiến ảnh nhảy; nhóm cần kiểm soát dữ liệu trình bày trong giai đoạn chuyển route ra sao?
Một ứng dụng dùng state restoration cho form dài, nhưng sau khi hệ điều hành hủy tiến trình thì chỉ vài field được khôi phục; nhóm cần phân biệt restoration state và dữ liệu bền vững như thế nào?
Một chức năng tải file tạo progress event từng kilobyte, khiến các widget khác bị rebuild hàng nghìn lần; nhóm cần thiết kế state progression và tần suất thông báo phù hợp ra sao?
Một hệ thống cho phép undo thao tác xóa item, nhưng sau khi API đã xóa trên server thì nút Undo vẫn khôi phục giao diện cục bộ; nhóm cần xác định ranh giới undo và kết quả nghiệp vụ như thế nào?
Một widget vẽ bản đồ cần nhận vị trí mới từ state manager nhưng tránh redraw cả màn hình; nhóm cần xác định cách chọn dữ liệu và cô lập vùng cập nhật như thế nào?
Một ứng dụng có nhiều nguồn dữ liệu cập nhật đồng thời từ API và local database, nhóm cần xác định nguồn sự thật cuối cùng và chu kỳ phản ánh lên UI thế nào?
Một ứng dụng gọi REST API với JWT và tự retry khi nhận 401, nhưng nhiều request cùng lúc kích hoạt nhiều lần refresh token; nhóm cần thiết kế cơ chế đồng bộ refresh như thế nào?
Một app gửi POST tạo giao dịch, server đã ghi thành công nhưng response bị mất do mạng yếu; client retry dẫn tới bản ghi trùng, nhóm cần thiết kế idempotency end-to-end thế nào?
Một ứng dụng sử dụng Dio hoặc client HTTP tương đương, nhưng interceptor thêm header Authorization cho cả endpoint public và analytics bên thứ ba; nhóm cần xác định ranh giới client và bảo vệ credential ra sao?
Một API trả timestamp theo UTC nhưng ứng dụng Flutter hiển thị theo local timezone mà không lưu offset rõ ràng, khiến lịch nhắc lệch khi đi du lịch; nhóm cần thiết kế chuyển đổi thời gian như thế nào?
Một ứng dụng tải trang danh sách nhưng server trả dữ liệu mới trong khi người dùng cuộn, khiến item bị lặp giữa hai trang; nhóm cần lựa chọn cursor, ID ổn định và xử lý cập nhật như thế nào?
Một app dùng mã lỗi HTTP 200 cho cả thành công và lỗi nghiệp vụ, nhưng UI hiển thị toast thành công khi body có error; nhóm cần thiết kế typed API result và phân loại failure ra sao?
Một client mạng có timeout cố định 5 giây khiến upload qua mạng di động thường lỗi dù vẫn đang truyền dữ liệu; nhóm cần phân biệt connection, read, write timeout và tiến độ tải lên như thế nào?
Một ứng dụng cần tải ảnh đại diện qua CDN nhưng lưu URL hết hạn trong cache, khiến ảnh hiển thị trắng sau nhiều ngày; nhóm cần xác định cache key, TTL và refresh URL như thế nào?
Một app nhận JSON chứa enum mới mà bản client cũ chưa biết, khiến deserialize thất bại toàn bộ danh sách; nhóm cần xác định giá trị fallback và hợp đồng tương thích như thế nào?
Một API đổi tên field trong bản mới, nhưng màn Flutter cũ vẫn dùng code generation từ schema trước; nhóm cần xây kiểm thử contract và quy trình cập nhật model như thế nào?
Một danh sách từ server có thể chứa null trong field mà UI đang giả định luôn có giá trị, làm app crash trên một số tài khoản; nhóm cần xác định bước validation và dữ liệu biên như thế nào?
Một ứng dụng cần chụp ảnh rồi upload kèm form, nhưng người dùng rời màn hình khi upload chưa hoàn tất; nhóm cần xác định vòng đời upload và khả năng tiếp tục nền như thế nào?
Một app mở nhiều stream SSE/WebSocket nhưng mỗi lần chuyển tab lại tạo kết nối mới, gây tăng pin và request; nhóm cần quản lý kết nối chia sẻ và hủy subscriber ra sao?
Một hệ thống chat nhận message từ socket và đồng thời tải history từ API, khiến cùng tin nhắn xuất hiện hai lần; nhóm cần thiết kế định danh và cơ chế hợp nhất dữ liệu như thế nào?
Một app có mạng chập chờn và màn danh sách liên tục đổi giữa error và loading, tạo trải nghiệm nhấp nháy; nhóm cần giữ stale data và thể hiện trạng thái refresh như thế nào?
Một ứng dụng gọi API yêu cầu certificate pinning, nhưng chứng chỉ của server được xoay định kỳ làm bản app cũ mất kết nối; nhóm cần đánh giá mô hình tin cậy và vận hành xoay khóa ra sao?
Một app gửi log lỗi mạng lên telemetry nhưng vô tình ghi access token từ request headers; nhóm cần thiết kế redaction và giới hạn dữ liệu ghi nhận như thế nào?
Một ứng dụng tải nhiều ảnh đầy đủ độ phân giải cho danh sách sản phẩm, khiến tốn băng thông và memory; nhóm cần thiết kế thumbnail, cache và giải mã phù hợp kích thước hiển thị thế nào?
Một ứng dụng phải chạy với proxy doanh nghiệp và chứng chỉ do hệ thống quản lý, trong khi code tự bỏ kiểm tra TLS để thử nghiệm; nhóm cần xác định cách hỗ trợ môi trường mà không giảm bảo mật như thế nào?
Một API trả response theo trang nhưng client tải mọi trang khi mở màn, làm cạn pin trên mạng chậm; nhóm cần xác định chiến lược tải theo nhu cầu và giới hạn đồng thời ra sao?
Một ứng dụng nhận sự kiện WebSocket không theo thứ tự sau khi kết nối lại, khiến trạng thái đơn hàng lùi về cũ; nhóm cần quản lý version sự kiện và cách đồng bộ snapshot như thế nào?
Một app lưu token vào SharedPreferences và khách hàng yêu cầu bảo vệ phiên đăng nhập trên thiết bị bị mất, nhóm cần phân biệt preferences với secure storage theo nền tảng như thế nào?
Một sản phẩm hỗ trợ đăng nhập bằng trình duyệt ngoài rồi quay lại bằng app link, nhưng một số người dùng đóng trình duyệt giữa chừng; nhóm cần thiết kế xử lý callback và trạng thái phiên như thế nào?
Một app cho phép đổi máy chủ API tại runtime để hỗ trợ môi trường riêng của doanh nghiệp, nhưng dữ liệu cache không được tách theo server; nhóm cần quản lý namespace dữ liệu và đăng xuất thế nào?
Một ứng dụng ngoại tuyến lưu danh sách nhiệm vụ ở SQLite và cho phép chỉnh sửa, nhưng khi mở mạng lại dữ liệu server ghi đè bản địa phương; nhóm cần thiết kế sync state và chính sách giải quyết xung đột như thế nào?
Một app dùng SharedPreferences để lưu hàng nghìn đơn hàng, khiến tìm kiếm và cập nhật chậm; nhóm cần xác định thời điểm chuyển sang cơ sở dữ liệu cục bộ có index ra sao?
Một người dùng tạo ba bản ghi khi offline, sau đó đóng app giữa lúc đồng bộ bản thứ hai; nhóm cần bảo toàn hàng đợi thao tác và tiến độ xác nhận sau khởi động lại như thế nào?
Một ứng dụng có cùng bản ghi được sửa trên hai điện thoại offline, khi cả hai online thì trường ghi chú xung đột; nhóm cần xác định chiến lược merge, ưu tiên và cách hỏi người dùng như thế nào?
Một công cụ kiểm kê offline lưu các lệnh cộng số lượng, nhưng server nhận lại lệnh hai lần sau timeout; nhóm cần đảm bảo idempotency và phân biệt phép cập nhật cộng dồn với đặt giá trị ra sao?
Một app đồng bộ dùng trường updatedAt theo đồng hồ thiết bị, nhưng điện thoại bị đặt sai ngày khiến bản cũ thắng bản mới; nhóm cần xác định source of truth cho version và thời gian như thế nào?
Một ứng dụng cache chi tiết đơn hàng có chứa thông tin cá nhân, sau khi người dùng đăng xuất người khác vẫn mở màn offline đọc được; nhóm cần thiết kế phân vùng cache theo tài khoản và xóa an toàn như thế nào?
Một app hỗ trợ offline-first nhưng không phân biệt dữ liệu vừa lưu vào local với dữ liệu đã xác nhận từ server, khiến người dùng tưởng giao dịch đã hoàn tất; nhóm cần thiết kế nhãn trạng thái đồng bộ ra sao?
Một cơ sở bán hàng dùng queue đồng bộ FIFO, nhưng một ảnh lớn tải lên thất bại liên tục chặn các thay đổi nhỏ phía sau; nhóm cần thiết kế ưu tiên, retry và tránh head-of-line blocking như thế nào?
Một app cho phép xóa bản ghi khi offline nhưng server vẫn gửi lại bản ghi cũ ở lần sync tiếp theo; nhóm cần thiết kế tombstone hoặc cơ chế phiên bản cho thao tác xóa như thế nào?
Một ứng dụng sử dụng transaction ở local database để cập nhật cache và queue thao tác, nhưng chỉ ghi được một trong hai bảng khi thiết bị hết pin; nhóm cần xác định ranh giới atomicity như thế nào?
Một người dùng xóa và cài lại app giữa lúc có nhiều thay đổi chưa đồng bộ, khiến dữ liệu mất; nhóm cần định nghĩa giới hạn bảo đảm dữ liệu offline và cách cảnh báo rõ ràng như thế nào?
Một hệ thống sync theo thời gian chỉnh sửa nhưng API phân trang dữ liệu thay đổi liên tục, khiến vài bản ghi bị bỏ qua; nhóm cần xác định watermark và cơ chế incremental sync như thế nào?
Một ứng dụng ghi dữ liệu vào local DB ngay sau scan QR, nhưng camera callback có thể phát lại cùng mã khiến đếm tồn kho đôi; nhóm cần xác định khóa sự kiện và logic chống ghi trùng như thế nào?
Một app hỗ trợ tải vùng bản đồ dùng offline, nhưng dữ liệu vùng quá lớn và thiết bị chỉ còn 500 MB trống; nhóm cần đặt quota, eviction và kiểm tra dung lượng trước khi tải như thế nào?
Một ứng dụng dùng nền tảng web với IndexedDB và mobile với SQLite, nhưng kết quả tìm kiếm và sắp xếp không đồng nhất; nhóm cần thiết kế hợp đồng repository và test tính tương đương như thế nào?
Một ứng dụng cache dữ liệu trong bộ nhớ và local database, sau khi sync xong màn hình vẫn hiển thị bản cũ vì không có invalidation; nhóm cần xác định luồng thay đổi và nguồn quan sát nhất quán như thế nào?
Một app gửi thao tác offline trong thứ tự A, B, C nhưng server xác nhận C trước B do xử lý song song, khiến trạng thái cuối sai; nhóm cần xác định phạm vi thứ tự bắt buộc theo đối tượng ra sao?
Một hệ thống phân quyền cho phép người dùng xem dữ liệu dự án khi online, nhưng sau khi quyền bị thu hồi dữ liệu vẫn trong offline cache; nhóm cần xác định hiệu lực quyền và giới hạn truy cập khi không có mạng như thế nào?
Một bản migration schema local database thêm trường bắt buộc nhưng thiết bị đang có dữ liệu offline chưa đồng bộ; nhóm cần thiết kế migration không mất queue và kiểm tra nâng cấp nhiều phiên bản như thế nào?
Một ứng dụng cần mã hóa local database chứa dữ liệu nhạy cảm, nhưng khóa được giữ trong file cùng thư mục; nhóm cần đánh giá nơi giữ khóa và khả năng khôi phục khi đổi thiết bị như thế nào?
Một người dùng chỉ mở app vài phút mỗi tuần, làm queue offline tích tụ nhiều ngày và token đăng nhập hết hạn; nhóm cần thiết kế thứ tự refresh phiên, xác minh quyền và đồng bộ như thế nào?
Một app chạy nền để sync định kỳ, nhưng iOS và Android giới hạn thời gian xử lý nền theo cách khác nhau; nhóm cần xác định kỳ vọng khả thi và fallback khi app được mở lại như thế nào?
Một ứng dụng hiển thị lịch sử sự kiện offline nhưng server có thể sửa hoặc gộp các sự kiện cùng nguồn; nhóm cần xác định immutable event ID và cách biểu diễn bản ghi đã hiệu chỉnh như thế nào?
Một nhóm thử sync trên Wi-Fi ổn định và cho rằng hoạt động tốt, nhưng người dùng ngoài thực địa thường mất mạng giữa hai batch; nhóm cần xây test network fault và recovery như thế nào?
Một app ghi nhật ký khách hàng offline nhưng có nhiều field chỉ server được phép cập nhật; nhóm cần thiết kế phép merge theo từng trường và quy tắc chống ghi đè ra sao?
Một ứng dụng Flutter dùng camera plugin để scan mã QR trên Android và iOS, nhưng web không hỗ trợ đầy đủ các chức năng điều khiển đèn; nhóm cần định nghĩa capability và fallback cho từng nền tảng như thế nào?
Một app yêu cầu vị trí GPS chỉ khi người dùng mở màn bản đồ, nhưng permission dialog xuất hiện ngay lúc startup; nhóm cần thay đổi thời điểm xin quyền và xử lý từ chối như thế nào?
Một ứng dụng lưu file được ở Android nhưng trên iOS đường dẫn thư mục tài liệu khác và quyền truy cập hạn chế hơn; nhóm cần thiết kế abstraction filesystem và test dữ liệu ra sao?
Một plugin chọn ảnh trả file tạm có thể bị hệ điều hành xóa, nhưng app lưu đường dẫn đó lâu dài trong database; nhóm cần thiết kế quy trình sao chép, quyền sở hữu và cleanup như thế nào?
Một ứng dụng dùng platform channel gọi native SDK thanh toán, nhưng callback native có thể đến sau khi route thanh toán đã bị đóng; nhóm cần kiểm soát vòng đời và xác nhận giao dịch như thế nào?
Một plugin Kotlin gửi sự kiện pin qua EventChannel, nhưng sau hot restart có hai listener cùng tồn tại ở native side; nhóm cần thiết kế đăng ký và giải phóng stream như thế nào?
Một MethodChannel trả về dữ liệu Map không đúng kiểu Dart mong đợi trên một phiên bản Android, khiến app crash khi ép kiểu; nhóm cần xác định hợp đồng serialization và validation ra sao?
Một app Flutter chạy trên nhiều isolate, nhưng xử lý nền cố gọi platform channel trong isolate chưa được thiết lập phù hợp; nhóm cần đánh giá giới hạn isolate và cơ chế chuyển kết quả về UI như thế nào?
Một plugin camera hoạt động trên thiết bị thật nhưng emulator không có camera, làm integration test thất bại; nhóm cần phân biệt mock plugin và test thiết bị vật lý như thế nào?
Một ứng dụng dùng Bluetooth để đọc thiết bị y tế đã cấp phép, nhưng hệ điều hành đổi nhóm quyền truy cập từ phiên bản mới; nhóm cần thiết kế kiểm thử permission theo API level như thế nào?
Một app gọi native code qua FFI để xử lý hình ảnh nhưng binary chỉ được build cho ARM64, khiến thiết bị x86 hoặc desktop không tải được; nhóm cần kiểm tra ABI và artifact theo kiến trúc như thế nào?
Một plugin native giữ reference tới Activity Android cũ sau khi xoay màn hình, khiến callback gửi vào đối tượng đã mất; nhóm cần phân biệt lifecycle Activity và Flutter engine như thế nào?
Một ứng dụng ghi âm bằng plugin nhưng khi có cuộc gọi đến, audio session bị ngắt và ghi âm không tự phục hồi; nhóm cần xác định quy tắc pause/resume theo hệ điều hành ra sao?
Một app dùng biometric authentication và muốn dùng chung cho web, desktop, mobile, nhưng khả năng hỗ trợ khác nhau; nhóm cần thiết kế API capability và cách thông báo thiếu hỗ trợ như thế nào?
Một người dùng đã cấp quyền vị trí rồi thu hồi trong phần cài đặt khi app đang ở nền, nhưng màn Flutter vẫn hiển thị được cấp; nhóm cần đồng bộ quyền tại thời điểm resume như thế nào?
Một plugin đẩy event liên tục khi cảm biến gia tốc thay đổi, khiến bộ nhớ tăng do stream listener không được hủy; nhóm cần kiểm tra vòng đời đăng ký trong cả Dart và native như thế nào?
Một ứng dụng nhận file từ chức năng Share của hệ điều hành nhưng chỉ xử lý được khi app đã mở, không xử lý cold start; nhóm cần phân biệt initial intent và subsequent intent như thế nào?
Một app Flutter desktop cần mở nhiều cửa sổ nhưng plugin cũ giả định chỉ có một engine, khiến thông điệp đến sai cửa sổ; nhóm cần đánh giá phạm vi messenger và plugin instance ra sao?
Một thiết bị Android không có dịch vụ Google nhưng app dựa vào một plugin thông báo cần hạ tầng đó, nhóm cần kiểm tra dependency môi trường và phương án thay thế như thế nào?
Một sản phẩm muốn dùng một API Dart để chia sẻ vị trí nhưng trên web browser yêu cầu secure context và quyền tương tác; nhóm cần làm rõ điều kiện môi trường và fallback thế nào?
Một plugin nhận callback native ở luồng không phải UI, rồi gọi API Flutter cần main thread, khiến crash ngẫu nhiên; nhóm cần xây quy tắc chuyển luồng và test thread affinity ra sao?
Một app hiển thị nút quét NFC trên mọi thiết bị dù nhiều máy không có phần cứng; nhóm cần xác định cách phát hiện khả năng và UX khi không hỗ trợ ra sao?
Một plugin native tự giữ dữ liệu nhạy cảm trong log debug ở production, trong khi lớp Dart đã redaction; nhóm cần thiết kế kiểm tra toàn bộ biên Dart-native và cấu hình build ra sao?
Một thư viện platform interface bị thay đổi method signature nhưng plugin Android chưa nâng theo, khiến ứng dụng lỗi chỉ trên Android; nhóm cần tổ chức phiên bản federated plugin và ma trận tương thích như thế nào?
Một app dùng notification plugin để điều hướng vào màn đơn hàng, nhưng sự kiện click notification xảy ra trước khi router và auth state khởi tạo; nhóm cần điều phối startup và pending intent ra sao?
Một ứng dụng cần xác nhận thao tác với thiết bị BLE khi kết nối yếu, nhưng plugin chỉ báo đã gửi lệnh xuống hệ điều hành; nhóm cần phân biệt xác nhận transport và xác nhận thiết bị thực thi như thế nào?
Một plugin gọi vào native service vẫn chạy sau khi Flutter widget dispose, khiến event cố sửa state không còn tồn tại; nhóm cần xác định quyền sở hữu subscription và đường shutdown như thế nào?
Một nhóm cập nhật plugin để hỗ trợ Android mới nhưng làm iOS build fail vì Pod dependency không tương thích; nhóm cần xác minh toolchain và dependency theo từng nền tảng như thế nào?
Một app sử dụng camera và microphone cùng lúc nhưng trên một số điện thoại hệ điều hành thu hồi resource khi app vào nền; nhóm cần xác định cách lưu state và phục hồi khi quay lại như thế nào?
Một UI Flutter hiển thị danh sách 20.000 dòng bằng Column và SingleChildScrollView khiến mở màn hình rất chậm; nhóm cần xác định cách lazy build và đo số widget thực tế như thế nào?
Một màn hình dùng ListView.builder nhưng mỗi item có phép tính format đắt đỏ trong build, khiến giật khi cuộn; nhóm cần di chuyển tính toán và đo thời gian frame như thế nào?
Một trang dashboard có nhiều widget cùng nghe global state và rebuild dù chỉ một chỉ số thay đổi; nhóm cần dùng công cụ quan sát rebuild và tách vùng phụ thuộc như thế nào?
Một animation dựa trên setState toàn màn hình ở tần suất cao làm UI thread quá tải, nhóm cần xác định giới hạn repaint và cách cô lập vùng animation ra sao?
Một ứng dụng tải hình 4K để hiển thị thumbnail 100 pixel, làm raster memory tăng trên điện thoại RAM thấp; nhóm cần xác định kích cỡ giải mã và cache ảnh như thế nào?
Một bản Flutter mobile đạt 60 FPS trên máy phát triển nhưng chỉ 25 FPS trên thiết bị giá rẻ, nhóm cần phân tích thời gian UI thread và raster thread ở profile mode như thế nào?
Một màn hình có hiệu ứng blur nhiều lớp gây GPU time tăng, trong khi code Dart ít thay đổi; nhóm cần xác định repaint, saveLayer và chi phí rasterization ra sao?
Một app có jank đúng khi chuyển giữa hai route, nhưng trace cho thấy decode ảnh và tải font cùng thời điểm; nhóm cần thiết kế phép đo và chiến lược chuẩn bị asset như thế nào?
Một ứng dụng gọi JSON decode với payload lớn trên main isolate khiến thao tác chạm bị trễ; nhóm cần đánh giá xử lý nền, copy dữ liệu và chi phí truyền giữa isolates ra sao?
Một dòng state được emit nhiều lần trong một frame, khiến biểu đồ vẽ lại liên tiếp và tiêu thụ pin; nhóm cần chọn batch/sampling và phép đo tác động như thế nào?
Một ứng dụng có số lượng AnimationController tăng sau mỗi lần mở và đóng màn hình, khiến memory leak; nhóm cần kiểm tra dispose và vòng đời TickerProvider như thế nào?
Một trang nhiều ảnh tăng memory dần qua các lần điều hướng dù widget đã dispose, nhóm cần dùng DevTools Memory để phân biệt image cache và leak tham chiếu như thế nào?
Một ứng dụng sử dụng shader phức tạp và gặp khựng hình lần đầu khi hiệu ứng xuất hiện trên một nhóm thiết bị, nhóm cần xây phép đo compile/rasterization và phương án giảm spike ra sao?
Một bố cục dùng IntrinsicHeight lồng sâu trong list dài khiến layout pass đắt đỏ, nhóm cần phân tích constraints và thay đổi widget tree như thế nào?
Một ứng dụng có khung hình ổn định lúc đầu nhưng giật sau 30 phút sử dụng, nhóm cần tổ chức soak test để phân biệt nhiệt độ, GC và cache tăng trưởng như thế nào?
Một màn hình bản đồ chứa hàng nghìn marker và rebuild toàn bộ sau mỗi tọa độ mới, nhóm cần xác định chiến lược cập nhật marker theo vùng và đo CPU/GPU ra sao?
Một ứng dụng cần giữ 120 Hz trên thiết bị cao cấp nhưng animation đang tính theo số frame thay vì thời gian, khiến chuyển động nhanh hơn; nhóm cần định nghĩa phép kiểm theo tốc độ refresh như thế nào?
Một màn desktop resize cửa sổ liên tục và widget thực hiện query database trong mỗi lần layout, khiến UI chậm; nhóm cần tách lifecycle layout và tải dữ liệu như thế nào?
Một ứng dụng Flutter web có thời gian first load lâu do tải nhiều asset không cần cho route đầu, nhóm cần phân tích bundle/asset waterfall và chiến lược tải theo nhu cầu như thế nào?
Một app chạy nhanh trong debug nhưng bản release web chậm ở trình duyệt cũ, nhóm cần chọn chế độ profiling và phép đo đúng trên môi trường người dùng như thế nào?
Một nhóm muốn giảm kích cỡ APK bằng tree shaking và phân tách ABI, nhưng việc thay đổi có thể bỏ asset cần nạp động; nhóm cần kiểm chứng artifact theo thiết bị như thế nào?
Một ứng dụng tốn nhiều pin khi màn hình tắt vì stream vị trí vẫn phát, nhóm cần xác định chính sách theo app lifecycle và tiêu chí đo năng lượng như thế nào?
Một bản Flutter chạy trên Windows và macOS có font render khác mobile làm text tràn khung, nhóm cần xác định bộ test layout đa DPI và font fallback ra sao?
Một đội tối ưu nhiều widget nhỏ nhưng bottleneck thực nằm ở plugin native xử lý ảnh, nhóm cần đo luồng Dart-native và phân chia trách nhiệm profile như thế nào?
Một ứng dụng có biểu đồ CustomPainter vẽ toàn bộ dữ liệu mỗi frame dù giá trị chưa đổi, nhóm cần xác định shouldRepaint và cache phép tính đường vẽ như thế nào?
Một form đăng ký có nhiều async validator dùng chung service, widget test pass nhưng ngoài thực tế lỗi khi mất mạng; nhóm cần tách unit, widget và integration test cho các trạng thái nào?
Một màn Flutter có validation đúng nhưng nút Lưu bị che bởi bàn phím trên điện thoại màn nhỏ; nhóm cần thiết kế widget test ở nhiều kích thước và kiểm tra keyboard insets ra sao?
Một widget test đang kiểm tra text bằng cách tìm chuỗi chung, nhưng nhiều widget khác cũng chứa chuỗi đó; nhóm cần xác định finder và key ổn định để test không báo sai như thế nào?
Một tính năng thanh toán dùng plugin native không hoạt động trong môi trường unit test Dart, nhóm cần tạo platform interface fake và integration test trên thiết bị thật ra sao?
Một nhóm dùng mock HTTP cho mọi test nhưng quên kiểm tra JSON thực tế của API, khiến release thất bại khi field mới xuất hiện; nhóm cần bổ sung contract test ra sao?
Một ứng dụng có navigation guard sau đăng nhập, nhưng test chỉ thử người dùng đã đăng nhập và không thử deep link chưa có session; nhóm cần tổ chức ma trận luồng điều hướng như thế nào?
Một app phát triển offline-first nhưng các bài test luôn có mạng, khiến lỗi queue khi mất mạng không được phát hiện; nhóm cần tạo kịch bản ngắt mạng, retry và khôi phục ra sao?
Một thao tác xóa bản ghi offline cần kiểm thử khi app bị kill giữa lúc ghi local và sync; nhóm cần phân chia unit test kho dữ liệu và integration test khởi động lại như thế nào?
Một nhóm widget test dùng pumpAndSettle trong màn có animation lặp vô hạn, khiến test timeout; nhóm cần kiểm soát scheduler và xác định điều kiện ổn định hợp lý như thế nào?
Một app có nhiều isolate xử lý import dữ liệu nhưng test giả lập toàn bộ trên main isolate, khiến lỗi race chỉ xuất hiện trong release; nhóm cần xây phép thử concurrency thực tế như thế nào?
Một ứng dụng có login qua trình duyệt ngoài nhưng integration test chỉ đăng nhập bằng cách gắn token giả, nhóm cần thiết kế phép kiểm callback deep link và vòng đời app ra sao?
Một màn có trạng thái empty, error, loading, stale cache và synchronized, nhưng snapshot test chỉ có dữ liệu bình thường; nhóm cần xây bộ fixture bao phủ trạng thái như thế nào?
Một nhóm nâng package quản lý state và thấy thay đổi thứ tự sự kiện trong stream, nhưng unit test chỉ xác nhận kết quả cuối; nhóm cần kiểm thử trình tự state và tác dụng phụ ra sao?
Một ứng dụng hỗ trợ tiếng Việt, Nhật và Ả Rập, nhưng test không kiểm tra tràn text, glyph và layout RTL; nhóm cần tổ chức kiểm thử localization trên nhiều nền tảng như thế nào?
Một Flutter desktop app cần thao tác bằng bàn phím và screen reader nhưng các test chỉ mô phỏng chạm; nhóm cần thêm kiểm thử focus, semantics và accessibility như thế nào?
Một màn bản đồ cần test việc đổi permission từ allow sang deny khi app vào nền, nhưng widget test luôn giữ quyền cố định; nhóm cần xây giả lập vòng đời và kiểm tra tích hợp native như thế nào?
Một ứng dụng có screenshot golden tests thành công trên macOS nhưng thất bại trên Linux vì font khác, nhóm cần kiểm soát môi trường render và độ sai khác chấp nhận như thế nào?
Một bản Flutter Web dùng service worker để cache asset nhưng sau deploy người dùng vẫn thấy phiên bản cũ, nhóm cần tạo test nâng cấp cache và ứng dụng cũ ra sao?
Một ứng dụng Android hoạt động trong debug nhưng release minify làm plugin reflection không tìm thấy class; nhóm cần thiết kế kiểm thử release build và quy tắc shrinker ra sao?
Một app iOS được build đúng nhưng push notification không đến trên TestFlight do quyền hoặc provisioning khác debug; nhóm cần xây checklist signing, entitlements và test phát hành như thế nào?
Một nhóm đặt versionName và build number thủ công trên Android/iOS, khiến hai bản phát hành trùng số và bị store từ chối; nhóm cần thiết kế phiên bản và pipeline tự động ra sao?
Một ứng dụng Flutter dùng chung codebase nhưng desktop cần quyền đọc file người dùng còn mobile dùng sandbox, nhóm cần lập ma trận quyền filesystem theo nền tảng như thế nào?
Một sản phẩm có tính năng nền chỉ hoạt động trên Android nhưng màn cài đặt hiển thị tương tự trên iOS, nhóm cần mô tả giới hạn nền tảng và điều chỉnh kỳ vọng người dùng ra sao?
Một Flutter web app định dùng package dart:io trong code chia sẻ, khiến biên dịch web lỗi dù nhánh đó ít khi chạy; nhóm cần thiết kế conditional import và phân tách dependency như thế nào?
Một ứng dụng cần hỗ trợ mở nhiều cửa sổ desktop và một phiên web browser có nhiều tab, nhưng cache sử dụng một file local không có cơ chế đồng bộ; nhóm cần đánh giá phạm vi đồng bộ và xung đột như thế nào?
Một ứng dụng web sử dụng history URL nhưng hosting chỉ phục vụ index.html ở root, khiến refresh deep link trả 404; nhóm cần định nghĩa cấu hình server fallback và thử nghiệm triển khai ra sao?
Một dự án Android có nhiều flavor cho khách hàng khác nhau, nhưng applicationId và icon được cấu hình lẫn nhau, khiến bản staging cài đè production; nhóm cần tổ chức flavor và nhận diện bản build như thế nào?
Một ứng dụng iOS có hai bundle identifier dùng chung signing profile, khiến chỉ một bản có thể cài trên thiết bị kiểm thử; nhóm cần phân định bundle ID, provisioning và environment ra sao?
Một bản cập nhật Android cần giữ dữ liệu SQLite từ phiên bản cũ, nhưng quá trình cài nâng cấp làm migration lỗi một phần; nhóm cần xây test upgrade thay vì chỉ test fresh install như thế nào?
Một công ty đưa bản Flutter lên app store nhưng chưa kiểm tra quy tắc thu thập dữ liệu của SDK analytics tích hợp, nhóm cần xác định khai báo quyền riêng tư và bằng chứng cấu hình như thế nào?
Một ứng dụng Flutter desktop được phát hành dạng file zip chứa executable nhưng thiếu dynamic library cần thiết trên máy khách; nhóm cần kiểm tra artifact sạch theo OS và kiến trúc ra sao?
Một ứng dụng macOS cần truy cập thư mục do người dùng chọn nhưng bị sandbox từ chối sau khi ký phát hành; nhóm cần thiết kế entitlement và phép thử bản ký thật như thế nào?
Một bản phát hành Windows chạy được từ máy phát triển nhưng không chạy trên máy khách vì thiếu Visual C++ runtime, nhóm cần kiểm tra yêu cầu phân phối và máy thử sạch như thế nào?
Một ứng dụng Linux desktop phân phối AppImage hoặc gói hệ thống nhưng khác biệt thư viện đồ họa khiến một số máy không mở được; nhóm cần xác định compatibility matrix và cách thu log startup ra sao?
Một app Flutter web dùng OAuth redirect URI theo domain production nhưng preview deployments có domain tạm, gây lỗi đăng nhập; nhóm cần xác định quản lý URI và cấu hình auth theo môi trường như thế nào?
Một bản phát hành chứa API endpoint staging trong file cấu hình được bundle vào app công khai, nhóm cần thiết kế quy trình kiểm soát secrets và xác minh build artifact như thế nào?
Một ứng dụng cần update nội dung từ server mà không phát hành app mới, nhưng cấu trúc JSON mới yêu cầu code chưa có trên client cũ; nhóm cần xác định hợp đồng tương thích và kế hoạch rollout ra sao?
Một Flutter app Android được phát hành tới 1% người dùng và crash rate tăng ở API level cũ, nhóm cần phân đoạn telemetry, đặt ngưỡng dừng và điều tra khác biệt nền tảng như thế nào?
Một ứng dụng mobile dùng remote config để bật plugin mới nhưng plugin chỉ có trong bản app phát hành mới, khiến client cũ bị lỗi; nhóm cần tổ chức capability flag và điều kiện kích hoạt ra sao?
Một nhóm build Android APK để thử, nhưng bản phát hành dùng AAB và cách phân phối native libraries khác, nhóm cần kiểm tra artifact thực tế sau khi store xử lý như thế nào?
Một release iOS đã đẩy TestFlight nhưng binary dùng khóa API production và analytics thử nghiệm cùng lúc, nhóm cần xác định quy trình kiểm chứng cấu hình trước khi gửi duyệt ra sao?
Một ứng dụng desktop cần cài đặt tự động nhưng installer hiện xóa local database khi uninstall hoặc upgrade, nhóm cần phân biệt dữ liệu người dùng với binary và chính sách dọn dẹp như thế nào?
Một Flutter web app được deploy qua CDN nhưng HTML mới trỏ tới asset hash chưa được upload hết, khiến tải trang bị lỗi ngẫu nhiên; nhóm cần xác định thứ tự phát hành atomic và cache invalidation ra sao?
Một ứng dụng được build trên hai máy CI khác nhau cho cùng commit nhưng file artifact khác nhau do Flutter SDK và plugin versions không khóa; nhóm cần lập yêu cầu tái lập build và manifest như thế nào?
Một bản phát hành chỉ kiểm thử trên điện thoại cao cấp nhưng khách dùng tablet màn lớn và desktop DPI cao, nhóm cần định nghĩa bộ thiết bị nghiệm thu và các luồng quan trọng ra sao?
Một nhóm chuyển đổi plugin camera sang thư viện mới trước release, nhưng API permission và định dạng file thay đổi giữa Android và iOS; nhóm cần thiết kế migration và regression suite như thế nào?
Một ứng dụng có feature offline đồng bộ dữ liệu sau khi khởi động, nhưng bản release mới đổi schema API và không xử lý queue từ phiên cũ; nhóm cần xây quy trình nâng cấp và rollback an toàn như thế nào?
Một tổ chức phải hỗ trợ đồng thời mobile, web và desktop trong một dự án Flutter, nhưng mỗi nhóm đóng gói và test theo quy ước khác nhau; nhóm cần thiết lập release matrix, trách nhiệm kiểm chứng và hồ sơ bàn giao như thế nào?
Một hệ thống Flutter đã triển khai rộng nhưng các báo cáo lỗi thiếu build number, thiết bị, hệ điều hành và trạng thái kết nối; nhóm cần thiết kế dữ liệu chẩn đoán có bảo vệ riêng tư để tái hiện vấn đề như thế nào?
Một ứng dụng có yêu cầu dữ liệu không được thất lạc khi offline nhưng nền tảng web có thể dọn storage theo chính sách trình duyệt, nhóm cần xác định giới hạn cam kết và hướng dẫn người dùng như thế nào?
Một nhóm dự kiến nâng Flutter SDK cùng lúc với đổi API backend và plugin thanh toán, khiến lỗi khó quy nguyên nhân; nhóm cần lên kế hoạch tách thay đổi, canary và rollback theo từng nền tảng như thế nào?
Một dự án có màn danh sách offline-first đạt tiêu chí chức năng nhưng gặp jank và leak trên thiết bị thấp cấp sau 45 phút sử dụng, nhóm cần đặt cổng phát hành kết hợp functional, performance và soak tests như thế nào?
Một ứng dụng Flutter vừa chuẩn bị bàn giao cho đội vận hành mới, nhưng tài liệu chỉ có mã nguồn mà thiếu environment, router map, offline schema, plugin permissions, signing và quy trình phát hành; nhóm cần xác định gói bàn giao có thể tái tạo như thế nào?
