Bạn sẽ thiết kế bố cục XAML bằng Grid và các kích thước hàng cột như thế nào để màn hình đơn hàng hiển thị phù hợp trên cả điện thoại nhỏ và máy tính bảng?
Khi giao diện thay đổi từ dọc sang ngang làm nút xác nhận che mất nội dung, bạn sẽ phân tích cơ chế layout và điều chỉnh các vùng hiển thị ra sao?
Bạn sẽ xử lý vùng an toàn và thanh hệ thống khác nhau giữa iOS và Android như thế nào để các thao tác quan trọng không nằm dưới phần khuyết màn hình?
Trong dự án có nhiều màn cùng dùng màu sắc và khoảng cách, bạn sẽ tổ chức ResourceDictionary và style ra sao để thay đổi giao diện không phải sửa từng trang?
Bạn sẽ phân biệt các trường hợp nên dùng StaticResource và DynamicResource khi ứng dụng cho phép đổi chủ đề sáng tối trong lúc đang chạy như thế nào?
Khi người dùng thay đổi kích thước phông chữ trong cài đặt hệ điều hành khiến nhãn và nút bị cắt, bạn sẽ kiểm tra và thiết kế khả năng co giãn giao diện ra sao?
Bạn sẽ tổ chức bản dịch giao diện, định dạng ngày số và thông báo lỗi như thế nào để cùng ứng dụng phục vụ nhiều ngôn ngữ và khu vực?
Trong một trang đăng ký có nhiều trạng thái đang tải, lỗi và thành công, bạn sẽ lựa chọn VisualStateManager, binding và các thành phần hiển thị như thế nào?
Một CollectionView hiển thị hàng nghìn sản phẩm và cuộn bị giật, bạn sẽ xác định nguyên nhân ở DataTemplate, kích thước item và tải dữ liệu ra sao?
Khi đặt CollectionView bên trong ScrollView dẫn tới chiều cao và cuộn hoạt động bất thường, bạn sẽ phân tích quá trình đo bố cục để tìm nguồn gốc như thế nào?
Bạn sẽ thiết kế DataTemplate cho các dòng đơn hàng có thể tái sử dụng mà vẫn hiển thị đúng trạng thái chọn, hình ảnh và giá khi cuộn nhanh như thế nào?
ViewModel tải dữ liệu bất đồng bộ nên một số thuộc tính chưa có giá trị ở lần render đầu; bạn sẽ thiết kế binding và trạng thái placeholder ra sao để không phát sinh lỗi?
Khi giá trị trong ViewModel đã đổi nhưng Label không cập nhật, bạn sẽ lần theo BindingContext, tên property và cơ chế thông báo thay đổi như thế nào?
Bạn sẽ giải thích vai trò của INotifyPropertyChanged và cách tổ chức các thuộc tính ViewModel để tránh thông báo sai hoặc quá nhiều như thế nào?
Trong danh sách giỏ hàng, sửa thuộc tính số lượng của một phần tử nhưng giao diện không đổi; bạn sẽ kiểm tra sự khác biệt giữa thông báo thay đổi collection và phần tử ra sao?
Khi một trang thay thế toàn bộ ObservableCollection sau lần đồng bộ mới, bạn sẽ bảo đảm CollectionView theo dõi đúng nguồn dữ liệu hiện hành như thế nào?
BindingContext của một control con bị thiết lập riêng và không còn nhận thuộc tính từ ViewModel trang, bạn sẽ phân tích ngữ cảnh binding qua cây giao diện ra sao?
Bạn sẽ thiết kế binding hai chiều cho Entry nhập số lượng như thế nào để phản hồi chỉnh sửa hợp lệ mà không tạo vòng cập nhật giữa giao diện và ViewModel?
Một form cần chuyển đổi giá trị tiền tệ từ số nguyên sang chuỗi hiển thị, bạn sẽ cân nhắc converter, định dạng binding và văn hóa người dùng như thế nào?
Trong dự án bật compiled bindings với x:DataType, bạn sẽ phát hiện và xử lý việc DataTemplate sử dụng kiểu ViewModel khác với trang chứa nó ra sao?
Một nút gọi lệnh tải dữ liệu có thể được nhấn nhiều lần trước khi yêu cầu đầu tiên hoàn tất, bạn sẽ thiết kế Command và trạng thái thực thi để tránh thao tác chồng lấn ra sao?
Bạn sẽ quản lý CanExecute của các lệnh lưu biểu mẫu như thế nào khi tính hợp lệ của nhiều trường thay đổi trong lúc người dùng nhập?
Khi page nhiều lần xuất hiện rồi biến mất làm event handler được đăng ký trùng, bạn sẽ tổ chức vòng đời đăng ký và hủy callback như thế nào?
Ứng dụng dùng dependency injection để cấp ViewModel và service, bạn sẽ phân biệt lifetime phù hợp cho trang tạm thời, trạng thái phiên và dịch vụ dùng chung ra sao?
Khi ViewModel phụ thuộc service truy cập thiết bị, bạn sẽ tách phần gọi API nền tảng khỏi logic trình bày như thế nào để có thể kiểm thử độc lập?
Luồng nhận kết quả từ tác vụ nền thay đổi ObservableCollection khiến ứng dụng báo lỗi truy cập UI thread, bạn sẽ quản lý việc chuyển về luồng giao diện như thế nào?
Bạn sẽ xử lý thao tác tìm kiếm mà người dùng nhập rất nhanh để tránh làm đầy hàng đợi yêu cầu và không hiển thị kết quả của từ khóa đã cũ ra sao?
Một màn hình thanh toán cần thể hiện đang tải, lỗi có thể thử lại và hoàn thành, bạn sẽ thiết kế state của ViewModel như thế nào để không xuất hiện trạng thái mâu thuẫn?
Bạn sẽ tổ chức các route trong Shell như thế nào để người dùng đi từ danh sách đơn hàng sang chi tiết rồi quay lại đúng vị trí cuộn trước đó?
Khi trang chi tiết nhận mã đơn từ query parameter, bạn sẽ kiểm tra và chuyển đổi tham số ra sao để không tải nhầm bản ghi hoặc lỗi khi liên kết thiếu dữ liệu?
Bạn sẽ phân biệt điều hướng tuyệt đối và điều hướng tương đối trong Shell như thế nào khi cần chuyển từ luồng đăng nhập sang khu vực chính của ứng dụng?
Một tab chứa bộ lọc riêng nhưng bị khởi tạo lại khi người dùng chuyển tab, bạn sẽ xác định state nào cần giữ trong ViewModel và state nào nên tải lại như thế nào?
Khi màn chỉnh sửa có thay đổi chưa lưu và người dùng bấm Back, bạn sẽ thiết kế luồng xác nhận rời màn cho cả nút hệ thống và thao tác điều hướng như thế nào?
Một modal nhập địa chỉ được mở từ trang đặt hàng, bạn sẽ quản lý kết quả trả về và vòng đời của trang nền ra sao để không mất thông tin đã nhập?
Nếu hai callback bất đồng bộ cùng gọi điều hướng đến hai trang khác nhau, bạn sẽ phân tích rủi ro với navigation stack và kiểm soát thứ tự như thế nào?
Ứng dụng nhận deep link mở chi tiết sản phẩm khi người dùng chưa đăng nhập; bạn sẽ phối hợp xác thực, điều hướng và khôi phục đích ban đầu ra sao?
Một đường dẫn liên kết cũ vẫn được gửi trong email nhưng route của ứng dụng đã thay đổi, bạn sẽ thiết kế xử lý tương thích và thông báo lỗi như thế nào?
Khi người dùng mở cùng một chi tiết từ nhiều nơi, bạn sẽ truyền dữ liệu tối thiểu giữa các trang hay dùng service trạng thái chung dựa trên những tiêu chí nào?
Bạn sẽ tránh lưu các object lớn hoặc dữ liệu nhạy cảm trực tiếp trong tham số điều hướng Shell như thế nào khi màn chi tiết cần nhiều trường?
Một trang được mở nhiều lần qua Shell và mỗi lần OnAppearing đều gọi tải dữ liệu, bạn sẽ phân biệt khởi tạo lần đầu với làm mới có chủ đích ra sao?
Khi OnDisappearing được gọi vì mở một popup tạm thời, bạn sẽ phân tích tác động của việc hủy tác vụ tải dữ liệu đang chạy như thế nào?
Người dùng ấn nút Home khi đang điền form rồi quay lại ứng dụng, bạn sẽ xác định những thành phần trạng thái nào cần giữ và làm mới ra sao?
Hệ điều hành chấm dứt tiến trình trong lúc ứng dụng chạy nền, bạn sẽ tổ chức khôi phục navigation state và bản nháp chưa gửi khi người dùng mở lại như thế nào?
Bạn sẽ phân biệt callback vòng đời của Application, Window và Page trong .NET MAUI như thế nào khi cần ghi nhận việc ứng dụng ngừng hiển thị?
Khi mở hai cửa sổ trên thiết bị hỗ trợ đa cửa sổ, bạn sẽ ngăn hai màn chỉnh sửa dùng chung state ghi đè nội dung của nhau như thế nào?
Một thông báo đẩy mở trang chi tiết đơn hàng sau khi ứng dụng khởi động nguội, bạn sẽ điều phối khởi tạo Shell và dữ liệu phiên trước khi điều hướng như thế nào?
Ứng dụng cần phản hồi nút Back vật lý trên Android khác với nút điều hướng trong Shell, bạn sẽ kiểm tra và đồng nhất quy tắc rời màn ra sao?
Bạn sẽ kiểm thử luồng vuốt quay lại trên iOS với một biểu mẫu chưa lưu như thế nào để không phụ thuộc duy nhất vào event nút Back trong trang?
Phiên đăng nhập hết hạn khi người dùng đang ở sâu trong navigation stack; bạn sẽ đưa họ về màn xác thực và ngăn trở lại trang bảo vệ ra sao?
Nếu màn hình xoay trong lúc danh sách ảnh đang tải, bạn sẽ giữ trạng thái yêu cầu và tái tạo layout như thế nào để tránh tải lặp hoặc mất vị trí?
Một yêu cầu HTTP hoàn tất sau khi người dùng rời trang, bạn sẽ thiết kế cancellation và kiểm tra trang còn quan tâm đến kết quả trước khi cập nhật giao diện ra sao?
Bạn sẽ xử lý thay đổi chế độ sáng tối khi ứng dụng đang chạy nền rồi trở lại tiền cảnh như thế nào để tài nguyên và các màn đang mở nhất quán?
Khi nhiều trang cùng đăng ký sự kiện ConnectivityChanged và chỉ một trang hiện, bạn sẽ xác định phạm vi subscriber và dọn đăng ký lúc rời trang ra sao?
Một màn hình đăng nhập phát sinh lỗi xác thực đúng lúc ứng dụng vào nền, bạn sẽ quyết định thời điểm hiển thị thông báo và phục hồi khả năng tương tác như thế nào?
Bạn sẽ kiểm soát việc mở nhiều lần cùng một popup do người dùng chạm liên tiếp vào thông báo trong giai đoạn ứng dụng resume ra sao?
Khi hệ điều hành thu hồi tài nguyên vì áp lực bộ nhớ trên điện thoại, bạn sẽ lựa chọn dữ liệu nào được giữ trong bộ nhớ và dữ liệu nào phải khôi phục từ lưu trữ như thế nào?
Ứng dụng cần quét hóa đơn bằng camera trên Android và iOS, bạn sẽ xác định các khai báo quyền và bước xin quyền tại runtime trên từng nền tảng như thế nào?
Một người dùng từ chối quyền camera ở lần đầu và sau đó muốn thử lại, bạn sẽ thiết kế trạng thái màn hình và đường dẫn cài đặt thay vì xin quyền liên tục ra sao?
Khi hệ điều hành báo quyền vị trí đã bị từ chối vĩnh viễn, bạn sẽ cung cấp lựa chọn thay thế và hướng dẫn người dùng mà không chặn toàn bộ ứng dụng như thế nào?
Bạn sẽ phân biệt quyền vị trí khi dùng ứng dụng với quyền vị trí trong nền và đánh giá mức quyền tối thiểu cần thiết cho tính năng giao hàng ra sao?
Ứng dụng hiển thị vị trí cửa hàng gần nhất nhưng GPS trả kết quả có độ chính xác thấp, bạn sẽ biểu diễn độ tin cậy và quyết định khi nào cần lấy lại vị trí như thế nào?
Khi lấy vị trí liên tục khiến pin tụt nhanh, bạn sẽ lựa chọn tần suất, độ chính xác và thời điểm dừng giám sát phù hợp với hành vi người dùng ra sao?
Một tác vụ lấy ảnh bằng MediaPicker bị người dùng hủy giữa chừng, bạn sẽ xử lý kết quả không có ảnh và trạng thái biểu mẫu như thế nào?
Khi chọn tệp từ trình quản lý tài liệu Android, bạn sẽ xử lý quyền truy cập luồng dữ liệu và tránh giả định đường dẫn tuyệt đối của tệp như thế nào?
Bạn sẽ thiết kế quy trình nhập ảnh lớn từ điện thoại để kiểm tra kích thước, nén và lưu mà không giữ nhiều bản sao bitmap trong bộ nhớ ra sao?
Ứng dụng cần đọc mã vạch từ camera nhưng cùng lúc phải hiển thị giao diện XAML, bạn sẽ tách logic đọc khung hình khỏi UI thread và quản lý vòng đời camera như thế nào?
Một màn quét dùng camera vẫn giữ thiết bị bận sau khi chuyển tab, bạn sẽ rà soát việc khởi tạo, tạm dừng và giải phóng tài nguyên camera ra sao?
Bạn sẽ phân biệt chức năng có sẵn trên tất cả thiết bị với chức năng chỉ tồn tại trên một số dòng máy trước khi mở tính năng phần cứng như thế nào?
Trên giả lập Android, thao tác định vị thành công nhưng thiết bị thật không trả về vị trí, bạn sẽ xây dựng quy trình kiểm tra quyền, cấu hình hệ thống và điều kiện môi trường ra sao?
Một thay đổi phiên bản Android làm đường dẫn truy cập ảnh cũ không còn hoạt động, bạn sẽ nghiên cứu mô hình quyền tệp và thích nghi ứng dụng như thế nào?
Ứng dụng cần mở trang cài đặt Wi-Fi hoặc cấu hình quyền trên thiết bị, bạn sẽ phân biệt API dùng chung với nhánh triển khai đặc thù nền tảng ra sao?
Khi yêu cầu quyền thông báo từ hệ điều hành, bạn sẽ xác định thời điểm xin quyền và cách giải thích lợi ích để không làm gián đoạn lần mở ứng dụng đầu tiên như thế nào?
Một người dùng tắt thông báo trong cài đặt hệ thống sau khi đã cấp quyền, bạn sẽ xác minh trạng thái và xử lý việc không nhận được nhắc việc như thế nào?
Ứng dụng hiển thị các sự kiện từ cảm biến gia tốc, bạn sẽ xử lý khác biệt tần suất phát, hướng thiết bị và lúc dừng lắng nghe dữ liệu như thế nào?
Khi một điện thoại không có cảm biến con quay hồi chuyển nhưng bản thiết kế dựa vào nó, bạn sẽ đề xuất trải nghiệm thay thế và cách phát hiện hỗ trợ phần cứng ra sao?
Ứng dụng theo dõi trạng thái pin và kết nối khi đang mở màn giám sát, bạn sẽ giới hạn đăng ký event để tránh giữ tài nguyên sau khi rời màn như thế nào?
Bạn sẽ xây dựng abstraction cho API phần cứng có nhánh Android và iOS như thế nào để ViewModel không phải chứa điều kiện nền tảng ở nhiều nơi?
Khi cần thay đổi hành vi native control chỉ trên iOS mà giữ XAML dùng chung, bạn sẽ cân nhắc handler customization và ranh giới trách nhiệm như thế nào?
Một nút điều khiển tạo hiệu ứng rung trên điện thoại nhưng không có tác dụng trên máy tính để bàn, bạn sẽ xử lý khác biệt khả năng thiết bị và phản hồi giao diện ra sao?
Bạn sẽ kiểm tra chuỗi cấu hình quyền trong Android manifest và iOS Info.plist để tránh tình trạng ứng dụng bị chặn hoặc bị từ chối khi phát hành như thế nào?
Một tính năng gửi dữ liệu vị trí nhạy cảm tới server, bạn sẽ xác định cách xin đồng ý, phạm vi sử dụng và thời gian lưu dữ liệu phù hợp như thế nào?
Ứng dụng cần gọi trình duyệt hoặc ứng dụng bản đồ từ một liên kết ngoài, bạn sẽ kiểm tra liên kết đầu vào và xử lý trường hợp không có ứng dụng phù hợp ra sao?
Khi thiết bị chuyển chế độ tiết kiệm pin làm cảm biến hoặc vị trí cập nhật chậm, bạn sẽ phân biệt hạn chế hệ điều hành với lỗi trong luồng ViewModel như thế nào?
Bạn sẽ tổ chức kiểm thử quyền truy cập phần cứng khi chạy trên emulator, simulator và máy thật để không lầm tưởng API thành công trên mô phỏng là đủ như thế nào?
Ứng dụng cần lưu chủ đề giao diện, token đăng nhập và hàng nghìn đơn hàng offline; bạn sẽ phân chia dữ liệu giữa Preferences, SecureStorage và cơ sở dữ liệu cục bộ theo tiêu chí nào?
Khi phiên đăng nhập được lưu trong Preferences dưới dạng chuỗi dễ đọc, bạn sẽ đánh giá rủi ro và tổ chức lưu trữ bí mật phù hợp hơn như thế nào?
Một lần đọc SecureStorage thất bại sau khi người dùng khôi phục bản sao lưu sang thiết bị mới, bạn sẽ phân biệt dữ liệu không còn truy cập được với lỗi tạm thời và phục hồi ra sao?
Khi người dùng đăng xuất nhưng bảng dữ liệu offline vẫn chứa đơn hàng của tài khoản trước, bạn sẽ thiết kế phạm vi lưu trữ và chính sách xóa hoặc giữ dữ liệu như thế nào?
Bạn sẽ tổ chức model, repository và service truy cập SQLite trong ứng dụng MAUI như thế nào để ViewModel không phụ thuộc vào câu lệnh lưu trữ?
Một phiên bản ứng dụng thêm trường bắt buộc vào bảng SQLite đã có dữ liệu, bạn sẽ thiết kế nâng cấp schema và điền dữ liệu cũ thế nào để không mất bản nháp?
Nếu ứng dụng bị tắt giữa chừng khi đang nâng cấp cơ sở dữ liệu cục bộ, bạn sẽ kiểm tra tính nhất quán và xây dựng khả năng tiếp tục hoặc phục hồi như thế nào?
Hai thao tác lưu offline chạy gần như đồng thời và cùng chỉnh một đơn hàng, bạn sẽ tổ chức transaction và kiểm soát cập nhật để tránh mất dữ liệu ra sao?
Một danh sách chứa hàng chục nghìn bản ghi offline khiến việc tải tất cả vào ObservableCollection quá chậm, bạn sẽ thiết kế truy vấn phân trang và bộ nhớ đệm ra sao?
Khi tạo tệp báo cáo lớn trong ứng dụng, bạn sẽ chọn thư mục lưu và quy tắc đặt tên như thế nào để phù hợp với sandbox trên Android, iOS và Windows?
Bạn sẽ phân biệt dữ liệu lưu bền vững với dữ liệu cache có thể bị hệ điều hành dọn trong MAUI như thế nào khi xây dựng tính năng làm việc không mạng?
Một ứng dụng lưu ảnh đính kèm vào cache rồi tham chiếu từ bản nháp offline, nhưng ảnh biến mất sau khi hệ thống thu hồi dung lượng; bạn sẽ thiết kế vòng đời tệp ra sao?
Form khai báo hiện trường cần lưu bản nháp khi người dùng rời ứng dụng đột ngột, bạn sẽ xác định thời điểm ghi đĩa và cách tránh ghi quá thường xuyên như thế nào?
Một thao tác tạo đơn được người dùng thực hiện khi offline, bạn sẽ lưu những thông tin nào vào hàng đợi để có thể gửi lại đúng ý định khi mạng trở lại?
Ứng dụng lưu đơn hàng vào SQLite và thêm tác vụ đồng bộ vào hàng đợi cục bộ qua hai bước tách rời, bạn sẽ phòng tình huống crash xảy ra giữa hai bước này như thế nào?
Một người dùng chỉnh sửa cùng bản nháp nhiều lần khi offline, bạn sẽ xác định liệu nên giữ từng thay đổi hay chỉ trạng thái cuối cùng trước khi đồng bộ như thế nào?
Khi đồng bộ một ảnh dung lượng lớn bị ngắt ở giữa vì ứng dụng vào nền, bạn sẽ thiết kế trạng thái tiến độ và khả năng tiếp tục tải lên như thế nào?
Bạn sẽ quyết định tác vụ đồng bộ nào cần chạy khi ứng dụng đang ở tiền cảnh và tác vụ nào có thể phụ thuộc vào cơ chế background của từng hệ điều hành như thế nào?
Ứng dụng báo thiết bị đã kết nối Wi-Fi nhưng API vẫn không truy cập được, bạn sẽ phân biệt trạng thái mạng cục bộ với khả năng tới server và phản hồi UI ra sao?
Khi người dùng kết nối vào Wi-Fi có trang đăng nhập captive portal, bạn sẽ xử lý các lần đồng bộ thất bại như thế nào dù Connectivity báo đang kết nối?
Một hàng đợi offline có nhiều ảnh lớn và yêu cầu JSON nhỏ, bạn sẽ tổ chức giới hạn đồng thời, ưu tiên và sử dụng mạng di động sao cho không làm nghẽn ứng dụng như thế nào?
Yêu cầu tạo đơn đã được server xử lý nhưng phản hồi bị mất; khi mạng trở lại, bạn sẽ thiết kế khóa idempotency và xác định kết quả cũ ra sao để tránh tạo trùng?
Bạn sẽ phân biệt lỗi mạng thoáng qua với lỗi dữ liệu bị server từ chối vĩnh viễn như thế nào để quyết định retry hay yêu cầu người dùng sửa nội dung?
Khi cơ chế retry dùng khoảng chờ tăng dần, bạn sẽ thiết kế giới hạn số lần thử và cách phân tán thời điểm gửi để tránh nhiều thiết bị đồng loạt tấn công server như thế nào?
Nếu đồng hồ của thiết bị bị chỉnh lệch nhiều giờ, bạn sẽ xử lý timestamp và thứ tự các bản ghi offline như thế nào để không dùng giờ máy làm nguồn sự thật duy nhất?
Một sản phẩm mới được tạo offline dùng khóa tạm, nhưng sau khi server cấp khóa chính thức các đơn hàng liên quan vẫn tham chiếu khóa cũ; bạn sẽ xử lý ánh xạ khóa như thế nào?
Khi người dùng chuyển giữa hai tài khoản trên cùng thiết bị trong lúc có tác vụ đồng bộ chưa gửi, bạn sẽ cô lập hàng đợi và quyền truy cập dữ liệu theo tài khoản ra sao?
Thiết bị gần hết dung lượng lưu trữ làm các thao tác ghi bản nháp thất bại, bạn sẽ thiết kế thông báo, giới hạn cache và bảo vệ dữ liệu quan trọng như thế nào?
Hai thiết bị cùng chỉnh số điện thoại của một khách hàng khi không có mạng, bạn sẽ phát hiện xung đột và cho người dùng quyết định dữ liệu cuối cùng như thế nào?
Bạn sẽ sử dụng revision hoặc ETag từ server trong quy trình đồng bộ ra sao để từ chối cập nhật dựa trên dữ liệu đã lỗi thời mà vẫn bảo toàn chỉnh sửa offline?
Một bản ghi bị xóa trên thiết bị A nhưng thiết bị B còn lưu bản sao và chuẩn bị đồng bộ; bạn sẽ biểu diễn thao tác xóa như thế nào để tránh hồi sinh dữ liệu?
Khi mức giá sản phẩm trên server thay đổi trong lúc thiết bị offline tạo đơn, bạn sẽ phân biệt thông tin đã chốt với dữ liệu cần kiểm tra lại trước khi gửi như thế nào?
Lô đồng bộ gồm mười thay đổi nhưng server chấp nhận bảy thay đổi và từ chối ba thay đổi, bạn sẽ cập nhật trạng thái từng tác vụ và thông báo cho người dùng ra sao?
Hai lần kết nối trở lại làm cùng một hàng đợi phát lại các thao tác đã gửi thành công, bạn sẽ đánh giá tác động và thiết kế cơ chế xác nhận để tránh xử lý trùng như thế nào?
Một bản ghi lịch hẹn được tạo ở múi giờ khác rồi đồng bộ về thiết bị, bạn sẽ thiết kế lưu thời điểm và múi giờ để hiển thị nhất quán khi người dùng du lịch ra sao?
Thông báo đẩy báo có đơn hàng mới nhưng bộ nhớ đệm offline vẫn là danh sách cũ, bạn sẽ phối hợp thông báo, dữ liệu local và truy vấn server để tránh hiển thị số đếm sai như thế nào?
Token truy cập hết hạn khi hàng đợi offline bắt đầu gửi trở lại, bạn sẽ tổ chức làm mới phiên, tạm dừng tác vụ và bảo vệ dữ liệu chưa gửi ra sao?
Người dùng chủ động đăng xuất khi còn nhiều tác vụ chưa đồng bộ, bạn sẽ thiết kế lựa chọn lưu nháp, hủy gửi hoặc nhắc xác nhận như thế nào để không làm thất lạc dữ liệu?
Đường truyền chuyển từ Wi-Fi sang mạng di động giữa lúc upload ảnh, bạn sẽ xác định khả năng tiếp tục, hủy hoặc gửi lại mà không tạo file trùng trên server như thế nào?
Ứng dụng vừa resume sau nhiều giờ, server có dữ liệu mới trong khi local có sửa đổi đang chờ; bạn sẽ xác định thứ tự lấy dữ liệu và phát thay đổi để tránh ghi đè như thế nào?
Bạn sẽ thiết kế chỉ báo tiến độ đồng bộ ở mức tổng thể và mức từng bản ghi ra sao để người dùng biết dữ liệu nào đã lên server và dữ liệu nào còn nằm trên máy?
Khi cần áp dụng quy tắc server thắng, client thắng hoặc hòa trộn theo trường, bạn sẽ giải thích tiêu chí lựa chọn dựa trên loại dữ liệu và mức rủi ro nghiệp vụ như thế nào?
Một xung đột đồng bộ không thể giải quyết tự động do hai người cùng sửa nội dung hợp đồng, bạn sẽ lưu bằng chứng và trình bày màn hình giải quyết xung đột ra sao?
Bạn sẽ xây dựng kịch bản kiểm thử offline bằng chế độ máy bay, mất mạng chập chờn và server trả lỗi để xác minh hàng đợi không mất hoặc nhân đôi thao tác như thế nào?
Một bài kiểm thử mở rồi đóng cùng trang hàng trăm lần làm số callback ConnectivityChanged tăng dần, bạn sẽ xác định rò rỉ subscription và cách đo bộ nhớ như thế nào?
Bạn sẽ kiểm thử ViewModel chứa các lệnh tải dữ liệu và gọi thiết bị bằng các service giả lập như thế nào mà không cần khởi chạy camera hoặc GPS thật?
Khi màn đăng ký phải dễ sử dụng bằng trình đọc màn hình, bạn sẽ kiểm tra semantic properties, thứ tự focus và nhãn điều khiển trên Android và iOS ra sao?
Một trang MAUI có nhiều ảnh lớn tải từ mạng và bị hệ điều hành đóng do vượt bộ nhớ, bạn sẽ xác định nơi giữ bitmap và thiết kế cache ảnh ra sao?
Thời gian mở ứng dụng tăng mạnh sau khi thêm nhiều dịch vụ khởi tạo ở DI container, bạn sẽ đo startup time và xác định phần nào cần khởi tạo trễ như thế nào?
Bản Release bật trimming và mã dùng reflection để ánh xạ dữ liệu bị mất thành phần cần thiết, bạn sẽ kiểm tra khác biệt với Debug và cấu hình bảo toàn metadata ra sao?
Một màn chạy đúng trong Debug nhưng lỗi binding và định dạng tài nguyên chỉ xuất hiện ở Release, bạn sẽ xây dựng quy trình kiểm chứng bản build thật trên từng nền tảng ra sao?
Bạn sẽ quản lý endpoint môi trường phát triển, thử nghiệm và production như thế nào để bản phát hành không vô tình kết nối tới hệ thống nội bộ?
Khi đóng gói ứng dụng để phân phối trên Android và iOS, bạn sẽ quản lý chứng chỉ ký, provisioning và thông tin phiên bản theo từng nền tảng ra sao?
Trước khi gửi ứng dụng lên cửa hàng, bạn sẽ đối chiếu quyền camera, vị trí, nội dung giải thích quyền và chính sách riêng tư với các tính năng thực có như thế nào?
Ứng dụng gặp crash khi đang đồng bộ dữ liệu khách hàng, bạn sẽ thu thập log và thông tin chẩn đoán như thế nào mà không đưa token hay dữ liệu cá nhân vào báo cáo?
Bạn sẽ định nghĩa các chỉ số theo dõi tỷ lệ đồng bộ thành công, số bản ghi chờ, lỗi theo nền tảng và thời gian xử lý như thế nào để phát hiện lỗi sau phát hành?
