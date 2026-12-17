Một ứng dụng đặt lịch dùng SwiftUI để nhập thông tin khách hàng, nhưng khi người dùng chuyển sang xác nhận rồi quay lại, các trường đã nhập bị xóa do trạng thái được khởi tạo lại.
Danh sách đơn hàng có bộ lọc và ô tìm kiếm; mỗi lần dữ liệu từ API được làm mới, giao diện tự đặt lại bộ lọc của người dùng và hiển thị kết quả không còn khớp.
Hai màn hình SwiftUI cùng hiển thị số sản phẩm trong giỏ, nhưng một màn giữ bản sao trạng thái riêng nên số lượng chỉ cập nhật khi người dùng đóng rồi mở lại.
Một View chỉnh sửa tên hồ sơ nhận dữ liệu từ View cha, nhưng những thay đổi gõ vào ô không xuất hiện trong phần xem trước vì dữ liệu con không đồng bộ với nguồn chính.
Một màn chi tiết tạo đối tượng quan sát mới bên trong quá trình dựng lại View; khi thay đổi chế độ giao diện, đối tượng bị tạo lại và yêu cầu tải dữ liệu được gửi nhiều lần.
Ứng dụng theo dõi nhiệm vụ có một mô hình dữ liệu dùng chung giữa các tab, nhưng mỗi tab lại sở hữu một thể hiện khác nhau nên thay đổi trạng thái không đồng bộ.
Một danh sách dùng ForEach với chỉ số mảng làm định danh hàng; sau khi xóa một phần tử ở giữa, trạng thái đang chỉnh sửa chuyển nhầm sang hàng kế tiếp.
Danh sách hàng nghìn sản phẩm được lọc trực tiếp trong body của View SwiftUI; mỗi ký tự nhập vào ô tìm kiếm đều gây tính toán lại và làm thao tác cuộn bị giật.
Một màn có các cờ loading, empty, error và loaded độc lập; khi API trả lỗi, giao diện vẫn hiển thị nội dung cũ bên dưới thông báo thất bại.
Ứng dụng hiển thị nút xác nhận bên dưới biểu mẫu nhưng trên iPhone màn nhỏ, bàn phím che nút và người dùng không có cách cuộn đến phần điều khiển.
Một danh sách dùng NavigationStack để mở chi tiết sản phẩm; sau khi đổi tài khoản, đường dẫn điều hướng cũ vẫn đưa người dùng vào chi tiết thuộc tài khoản trước.
Đường dẫn sâu từ email mở màn giao dịch khi ứng dụng đang tắt; quá trình xác thực chưa xong nhưng bộ định tuyến cố dựng trang chi tiết và làm màn hình trống.
Ứng dụng có ba tab và mỗi tab chứa nhiều màn; khi đổi tab rồi quay lại, lịch sử điều hướng bị mất vì cả ba tab dùng chung một đường dẫn.
Tại màn sửa địa chỉ, người dùng bấm Back trước khi lưu; ứng dụng vẫn đưa dữ liệu chưa xác nhận vào hồ sơ vì trạng thái chỉnh sửa và dữ liệu gốc dùng chung.
Một sheet chỉnh thông tin được mở từ hai lối điều hướng; sau khi lưu và đóng sheet, chỉ một màn hình phía sau làm mới dữ liệu nên các tổng hợp bị lệch.
Khi đăng nhập thành công, ứng dụng đẩy màn chính vào NavigationStack thay vì hoàn tất luồng xác thực; nút Back vẫn đưa người dùng về màn đăng nhập cũ.
Người dùng bật Dynamic Type cỡ chữ lớn trên iOS; thanh công cụ có chữ bị cắt và nút xác nhận biến mất vì bố cục chỉ được thử ở cỡ mặc định.
Danh sách tác vụ dùng ba nút hình biểu tượng không có nhãn truy cập; VoiceOver đọc cùng một tên cho thao tác sửa, xóa và xem chi tiết.
Giao diện thanh toán chỉ dùng màu đỏ và xanh để phân biệt thất bại và thành công, khiến người dùng trong chế độ tăng tương phản không xác định được trạng thái.
Ứng dụng đặt lịch dùng định dạng ngày và tiền tệ cố định; khi thay locale của điện thoại, thông tin trên hóa đơn và lịch vẫn theo quy tắc vùng cũ.
Ứng dụng SwiftUI cần dùng bộ chọn ảnh UIKit cũ; khi người dùng hủy trong UIViewControllerRepresentable, trạng thái trình bày phía SwiftUI không cập nhật nên trang không đóng.
Một màn SwiftUI nhúng bản đồ UIKit; khi kéo bản đồ rồi chọn địa điểm từ danh sách, delegate và View liên tục ghi đè vị trí camera theo hai nguồn trạng thái.
Một bộ nhập văn bản UIKit gửi thay đổi liên tục khi SwiftUI cũng cập nhật giá trị; hai phía phản hồi lặp làm vị trí con trỏ nhảy và ký tự vừa nhập bị mất.
Nhóm chuyển dần ứng dụng UIKit sang SwiftUI nhưng màn đặt trong UIHostingController không nhận đúng trạng thái môi trường và không trả được hành động đóng về bộ điều hướng cũ.
Một thành phần UIKit thay kích thước nội dung sau khi ảnh tải xong, song vùng chứa SwiftUI không tính lại bố cục và khiến nội dung chồng lên thanh công cụ.
Ứng dụng dùng ScenePhase để làm mới dữ liệu khi trở về foreground; mỗi lần xuất hiện lại gửi yêu cầu mạng mới dù yêu cầu cũ chưa kết thúc.
Một yêu cầu tải danh sách chạy bằng .task; người dùng rời trang trước khi phản hồi đến nhưng tác vụ vẫn cố thay đổi trạng thái được gắn với trang đã đóng.
Người dùng nhập từ khóa nhanh, ba yêu cầu tìm kiếm trả kết quả đảo thứ tự và phản hồi cho từ khóa cũ ghi đè dữ liệu tìm kiếm mới nhất.
Một màn hình tạo Task.detached để gọi API rồi gán trực tiếp dữ liệu dùng bởi giao diện; khi bật kiểm tra concurrency xuất hiện cảnh báo cách ly actor.
Ba tác vụ đồng thời tải ảnh, hồ sơ và ưu đãi; một tác vụ thất bại khiến trạng thái chờ của cả màn không kết thúc do ứng dụng chưa xử lý lỗi từng phần.
Người dùng nhấn nút xác nhận giao dịch hai lần sát nhau khi mạng chậm; ứng dụng tạo hai tác vụ bất đồng bộ dẫn đến hai yêu cầu ghi dữ liệu trùng.
Ứng dụng thư viện đang tải tệp thì người dùng đăng xuất; tệp hoàn thành sau đó bị lưu vào thư mục dữ liệu dùng chung và xuất hiện với tài khoản mới.
Một trang theo dõi vị trí dùng AsyncSequence; khi chuyển tab, vòng tiêu thụ sự kiện không dừng và ứng dụng tiếp tục hao pin dù không còn màn theo dõi.
Một actor quản lý cache tạm nhả quyền thực thi khi chờ phản hồi API; phản hồi cũ về sau đã ghi đè dữ liệu mới hơn được cập nhật ở giữa.
Nút tải lại và cơ chế tự cập nhật khi vào foreground được kích hoạt cùng lúc; hai luồng ghi trạng thái vào danh sách khiến số lượng hiển thị chập chờn.
Một bộ đếm thời gian chạy bằng số lần tick của Timer; khi người dùng khóa máy nửa giờ rồi mở lại, bộ đếm chỉ tăng vài giây do ứng dụng đã bị tạm dừng.
Một lớp bao quanh URLSession bắt mọi lỗi và thử lại tự động; tác vụ bị hủy khi rời màn nhưng cũng bị coi là lỗi mạng và tiếp tục tạo yêu cầu mới.
Ứng dụng cần hiển thị thông báo gửi hồ sơ thành công sau khi chuyển tab; hiện tại callback chỉ thuộc View tạm thời nên kết quả bị mất khi View biến mất.
Màn hình SwiftUI lập thêm một Timer mỗi lần mở mà không hủy timer cũ; sau vài lần điều hướng, CPU và số lần cập nhật dữ liệu tăng bất thường.
Một danh sách ảnh tạo tác vụ tải hình cho cả những hàng đã cuộn khỏi màn hình; trên iPhone bộ nhớ thấp, số yêu cầu đồng thời vượt mức hợp lý.
Ứng dụng bán vé dùng URLSession nhưng coi mọi HTTP response có JSON là thành công; máy chủ trả mã lỗi nghiệp vụ và giao diện vẫn thông báo đã mua vé.
Mô hình Decodable khai báo một trường hồ sơ là bắt buộc; máy chủ bắt đầu trả null cho trường này khiến cả phản hồi hợp lệ bị từ chối.
Một phiên bản API thay tên thuộc tính JSON trong khi người dùng vẫn chạy nhiều bản ứng dụng iOS khác nhau; bản cũ không hiển thị được dữ liệu tài khoản.
Một API phân trang theo cursor bị gọi lại với cùng cursor khi người dùng cuộn nhanh, khiến các bản ghi trùng nhau được chèn vào danh sách và vị trí cuộn bị nhảy.
Máy chủ trả HTTP 429 kèm thời điểm nên thử lại, nhưng màn hình retry lập tức gửi hàng chục yêu cầu mới khiến tình trạng bị giới hạn kéo dài.
Ứng dụng tài chính tải báo cáo lớn và giữ toàn bộ vào Data trước khi ghi file; trên điện thoại có RAM hạn chế, tiến trình bị hệ điều hành đóng giữa lần tải.
Một tệp đang được tải qua mạng di động thì kết nối ngắt; ứng dụng không lưu trạng thái tải, không phân biệt phần đã có và việc bắt đầu lại từ đầu.
Một ứng dụng ghi âm tải tệp lớn lên máy chủ; khi chuyển sang nền, việc gửi bị gián đoạn vì nhóm chưa xem xét khả năng dùng tác vụ truyền nền phù hợp.
Ứng dụng đọc tin tức mất mạng trong tàu điện; màn danh sách chỉ hiển thị màu trắng dù các bài đã tải hợp lệ trước đó vẫn nằm trong cache cục bộ.
API hỗ trợ ETag và phản hồi không thay đổi, nhưng ứng dụng luôn tải lại toàn bộ nội dung khiến mỗi lần mở trang mất thêm thời gian và lưu lượng.
Nhiều yêu cầu cùng nhận phản hồi token hết hạn; mỗi yêu cầu tự làm mới token riêng, gây ghi đè thông tin phiên và đăng xuất không mong muốn.
Ứng dụng lưu access token vào UserDefaults cho tiện khởi động, trong khi nhóm đang rà soát việc lưu bí mật và vòng đời của dữ liệu Keychain.
Sau khi đăng xuất, phản hồi API của tài khoản cũ đến muộn và được ghi vào cache; tài khoản mới đăng nhập có thể xem thông tin còn sót trong dữ liệu trên máy.
Một số ảnh chỉ tải được ở máy kiểm thử do endpoint HTTP chưa bảo mật; bản phân phối iOS chặn kết nối vì cấu hình truyền tải không phù hợp.
Chức năng xác thực OTP có đồng hồ đếm ngược trên điện thoại; khi người dùng chỉnh sai giờ thiết bị, giao diện cho phép gửi lại trước khi máy chủ chấp nhận.
API trả lỗi kết nối, hết hạn xác thực và lỗi nghiệp vụ, nhưng màn hình đều hiện một thông báo thử lại khiến người dùng không biết khi nào cần đăng nhập lại.
Người dùng gửi yêu cầu tạo hóa đơn hai lần trong lúc mạng trễ; máy chủ thiếu cơ chế nhận diện yêu cầu trùng và sinh hai hóa đơn từ một thao tác.
Danh sách ảnh sản phẩm gọi URLSession lại cho cùng một URL mỗi lần cuộn vì cache chỉ sống trong một hàng SwiftUI được tạo và hủy liên tục.
Một bản build phát hành kết nối nhầm endpoint staging do tên môi trường và đường dẫn máy chủ được cấu hình cố định trong mã thay vì cấu hình theo bản build.
Nhóm cần ghi log để điều tra lỗi mạng nhưng log hiện chứa token, địa chỉ người dùng và phản hồi riêng tư chưa được lọc trước khi thu thập.
Ứng dụng ghi chú dùng SwiftData để lưu nội dung offline nhưng gọi save quá thường xuyên trong lúc gõ, khiến bàn phím bị khựng trên các thiết bị cũ.
Một thuộc tính Model trong SwiftData được đổi tên ở bản cập nhật; kho dữ liệu trên máy đã cài bản cũ không mở được do thiếu kế hoạch chuyển schema.
Ứng dụng quản lý công việc thêm quan hệ dự án và nhiệm vụ; khi xóa dự án, các nhiệm vụ liên quan bị mất hoặc thành bản ghi mồ côi do quy tắc xóa không rõ.
Màn danh sách và màn chi tiết cùng hiển thị một bản ghi SwiftData, nhưng sau khi sửa ở màn chi tiết thì danh sách giữ giá trị cũ cho đến lúc khởi động lại.
Một View SwiftUI dùng @Query lọc nhiệm vụ theo trạng thái; người dùng đổi bộ lọc nhưng dữ liệu vẫn dùng điều kiện truy vấn trước đó trong một số phiên.
Kho SwiftData có hàng chục nghìn giao dịch, nhưng màn lịch sử lấy tất cả bản ghi rồi lọc trên bộ nhớ khiến thời gian mở màn tăng theo số năm sử dụng.
Một quy trình nhập dữ liệu từ API xuống SwiftData bị ngắt mạng giữa chừng; lần đồng bộ lại chèn cùng bản ghi nhiều lần vì thiếu khóa định danh nghiệp vụ ổn định.
Người dùng sửa một ghi chú ngoại tuyến trên hai thiết bị; sau khi cả hai đồng bộ, phiên bản máy chủ ghi đè mất thay đổi địa phương mà không có dấu hiệu xung đột.
Một tác vụ đồng bộ ngoài luồng giao diện sửa ModelContext được tạo ở ngữ cảnh khác, khiến kiểm tra concurrency báo lỗi và dữ liệu @Query cập nhật thất thường.
Ứng dụng lưu ảnh chụp gốc dung lượng cao trực tiếp trong các bản ghi SwiftData; sau một năm, kích thước kho và thời gian mở ứng dụng tăng mạnh.
Người dùng xóa một thư mục ghi chú nhưng tệp đính kèm ở thư mục lưu cục bộ không được dọn, khiến bộ nhớ máy không được giải phóng dù danh sách đã trống.
Sau khi xóa tài khoản, một phần dữ liệu SwiftData cục bộ vẫn còn và xuất hiện khi người dùng mới tạo hồ sơ trên cùng điện thoại.
Một bản ghi tạo ngoại tuyến dùng ID tạm; khi đồng bộ nhận ID chính thức từ máy chủ, một số quan hệ SwiftData vẫn trỏ tới ID cũ và bị đứt liên kết.
Một ứng dụng có dữ liệu nhiều năm phải chuyển sang schema SwiftData mới; phép migration trên máy cũ kéo dài trong khi màn khởi động không có chỉ báo tiến trình.
Ứng dụng tìm kiếm trong SwiftData khi đang offline, nhưng giao diện không nêu rõ rằng kết quả chỉ bao gồm bản ghi đã được đồng bộ trước đó.
Hai màn sửa các trường khác nhau của cùng một bản ghi; thao tác lưu sau cùng ghi đè cả những trường không được người dùng chỉnh ở màn đó.
Bảng phân tích chi tiêu tính lại tổng tất cả giao dịch SwiftData sau mỗi lần sửa một dòng; thời gian chuyển tab tăng đáng kể khi lượng dữ liệu lớn.
Một ảnh chụp tài liệu tạo từ thành phần UIKit được lưu tạm trước khi gắn vào SwiftData; khi người dùng hủy form, ảnh tạm vẫn tồn tại trên đĩa.
Một bộ quét mã viết bằng UIKit trả callback hai lần sau khi nhận mã hợp lệ, khiến màn SwiftUI tạo hai giao dịch và hệ thống không phân biệt hai sự kiện.
Một UIViewController được trình bày từ SwiftUI có thể đóng bằng thao tác vuốt; sau khi đóng bằng cách này, trạng thái trình bày trong SwiftUI vẫn bật.
Bộ điều khiển UIKit giữ màu nền được thiết lập lúc khởi tạo; người dùng đổi chế độ sáng tối nhưng chỉ phần SwiftUI đổi màu, tạo màn hình không đồng nhất.
Một biểu mẫu SwiftUI chứa UITextField của UIKit; sau khi thay thứ tự các ô nhập, first responder vẫn gắn với ô cũ và bàn phím không xuất hiện ở trường đang chọn.
Ứng dụng có navigation bar do UIKit quản lý nhưng phần nội dung dùng NavigationStack của SwiftUI; chuyển màn nhiều lần tạo hai nút Back khác nhau.
Tính năng quét tài liệu hoạt động trên Simulator nhưng khi chạy trên iPhone thật thì quyền camera bị từ chối và giao diện không có cách giải thích hay chọn ảnh thay thế.
Đội viết unit test bằng XCTest cho ViewModel tải dữ liệu nhưng dùng API thật; kết quả kiểm thử phụ thuộc mạng và dữ liệu staging nên thất bại không ổn định.
Một kiểm thử tác vụ bất đồng bộ dùng thời gian sleep cố định để chờ API giả lập; test lúc đạt lúc thất bại dù yêu cầu chức năng không thay đổi.
Một ViewModel cần hủy yêu cầu mạng khi đóng màn; bộ test chỉ kiểm tra kết quả thành công mà không kiểm tra callback muộn sau khi điều hướng.
Ứng dụng định dạng tiền và ngày theo locale, nhưng XCTest so kết quả với chuỗi văn bản cố định nên thất bại trên máy CI có vùng ngôn ngữ khác.
Một tính năng thay đổi schema SwiftData được phát hành nhưng test chỉ chạy với kho dữ liệu trống; lỗi nâng cấp từ dữ liệu của phiên bản trước không bị phát hiện.
UI test cho quy trình mua hàng chạm nút theo tọa độ cố định, khiến các lần chạy ở cỡ chữ Dynamic Type hoặc màn hình khác thất bại dù chức năng đúng.
Bộ kiểm thử UI cho xác thực OTP phụ thuộc mã từ dịch vụ bên ngoài, khiến CI không thể tự chạy toàn bộ luồng đăng nhập mà không can thiệp thủ công.
Một lỗi chỉ xuất hiện khi bấm nút Mua hai lần trong mạng chậm; bộ test hiện chưa có tình huống đồng thời hoặc xác minh tính duy nhất của yêu cầu ghi.
Ứng dụng mở lại từ background đôi lúc hiện trang trống; bộ kiểm thử chỉ bao gồm khởi động mới và chưa kiểm tra thay đổi ScenePhase cùng dữ liệu chưa lưu.
Một danh sách dài bị giật khi cuộn trên thiết bị thật, nhưng nhóm mới đo thời gian biên dịch trên Simulator thay vì dùng Instruments tìm hàm gây tốn CPU.
Mức sử dụng bộ nhớ tăng sau mỗi lần mở và đóng trang xem ảnh; nhóm dùng Allocations và Leaks trong Instruments để điều tra khả năng đối tượng còn bị giữ.
Một Task giữ tham chiếu đến ViewModel sau khi rời trang; khi chạy Instruments, các đối tượng của màn cũ vẫn tồn tại và mức sử dụng RAM tăng theo lần điều hướng.
Một truy vấn SwiftData tốn thời gian chạy trên main thread; khi người dùng cuộn cùng lúc lọc dữ liệu, hoạt ảnh đứng hình dù kết nối mạng hoàn toàn bình thường.
Sau khi thêm Timer và polling liên tục, điện thoại mất pin nhanh khi chỉ đọc tin; đội chưa so sánh năng lượng trước sau bằng Instruments trên thiết bị thật.
Ứng dụng tải hàng trăm ảnh gốc dung lượng cao để hiển thị thumbnail nhỏ; đỉnh bộ nhớ tăng đột biến và đôi khi ứng dụng bị iOS dừng.
Trên máy cấu hình thấp, khởi động lâu vì app đồng thời đọc kho SwiftData, dựng cây View lớn và tải API trước khi màn đầu tiên xuất hiện.
Một thay đổi giúp FPS cuộn danh sách cao hơn nhưng thời gian phản hồi thao tác chọn hàng tăng; nhóm chưa có bộ chỉ tiêu hiệu năng nhất quán trước và sau tối ưu.
Bản phát hành bị crash nhưng đội không có thông tin symbol tương ứng với Archive nên không xác định được vị trí lỗi từ báo cáo trên thiết bị.
Ứng dụng chạy trên máy thử nghiệm của nhóm nhưng Archive không tải được lên TestFlight; dự án có nhiều target và cấu hình Signing cùng Capability không thống nhất.
Người thử nghiệm nội bộ nhận bản TestFlight mới có migration SwiftData nhưng không biết bản cũ nào cần được nâng cấp để kiểm tra dữ liệu thực.
Một build TestFlight hoạt động tốt trên iPhone nhưng màn nhập liệu bị cắt trên iPad, trong khi khai báo thiết bị hỗ trợ bao gồm cả hai dạng.
Push notification hoạt động trong môi trường phát triển nhưng bản cài qua TestFlight không nhận; đội chưa đối chiếu cấu hình quyền thông báo và môi trường phân phối.
Trước khi gửi App Store, ứng dụng xin quyền camera ngay lúc mở mà không có ngữ cảnh và phần mô tả mục đích truy cập trong trải nghiệm người dùng chưa rõ.
Ứng dụng tích hợp SDK phân tích sử dụng và thu thập dữ liệu liên hệ nhưng khai báo privacy về quyền riêng tư cho bản phân phối chưa phản ánh dữ liệu SDK thực sự xử lý.
Bản phát hành thêm tính năng mua gói dịch vụ nhưng ảnh chụp màn hình và mô tả trên App Store vẫn thuộc bản cũ, không khớp hành vi hiện tại.
Một bản sửa lỗi khẩn được tải lên hệ thống phân phối nhưng số build và version không nhất quán giữa Archive, TestFlight và bản dự kiến phát hành.
Quy trình phát hành chỉ kiểm tra tài khoản có dữ liệu lâu năm; người cài lần đầu không hoàn tất onboarding do trạng thái ban đầu bị giả định luôn tồn tại.
Sau khi người dùng yêu cầu xóa tài khoản, dữ liệu cá nhân trong SwiftData và cache vẫn còn trên máy vì nhóm chưa xác định rõ phạm vi dọn dữ liệu.
Một bản iOS mới đổi nơi lưu mã xác thực và cấu trúc SwiftData đồng thời; đội chưa kiểm thử nâng cấp trực tiếp từ nhiều phiên bản đã phát hành trước đó.
Báo cáo crash trong giai đoạn TestFlight tăng ở một phiên bản iOS nhất định, nhưng nhóm chưa đối chiếu model thiết bị, build, bước khởi động và thay đổi API.
Khi phát hành theo giai đoạn, nhóm chỉ nhìn số lượt tải mà chưa theo dõi tỷ lệ crash, lỗi kết nối và khả năng nâng cấp kho dữ liệu trên các build mới.
Đội chuẩn bị đưa ứng dụng lên App Store Review với luồng đăng nhập bắt buộc, nhưng chưa mô tả cách tiếp cận những chức năng cần kiểm tra trong môi trường đánh giá.
