Câu 1. Một Activity Android không còn hiển thị vì màn khác che hoàn toàn. Callback nào thích hợp để dừng công việc gắn với khả năng hiển thị?
A. onPause ngay khi Activity vừa khởi tạo xong.
B. onStop khi Activity không còn được nhìn thấy.
C. onResume ngay khi Activity chuyển sang nền.
D. onDestroy trước mọi lần Activity bị che.
Đáp án đúng: B

Câu 2. Màn Android bị tạo lại khi xoay thiết bị, làm mất trạng thái bộ lọc. Cơ chế nào giữ state qua thay đổi cấu hình?
A. Biến cục bộ trong onCreate giữ state cũ.
B. ViewModel giữ state qua lần tạo lại Activity.
C. View cũ tiếp tục tồn tại sau khi xoay máy.
D. Callback onDestroy tự khôi phục state đã mất.
Đáp án đúng: B

Câu 3. Android hủy tiến trình khi app ở nền; người dùng quay lại nháp đang nhập. Cơ chế nào giữ trạng thái UI nhỏ sau process death?
A. Chỉ đặt dữ liệu trong ViewModel ở bộ nhớ RAM.
B. Chỉ giữ bản nháp trong singleton của ứng dụng.
C. Chỉ lưu dữ liệu từ callback onDestroy của app.
D. Lưu state cần thiết bằng saved state phù hợp.
Đáp án đúng: D

Câu 4. App Android cần gửi dữ liệu khi có Wi-Fi, có thể trì hoãn và tiếp tục sau khi tiến trình dừng. Cơ chế nào phù hợp?
A. Đưa công việc bền vững vào WorkManager.
B. Dùng coroutine thuộc màn hình đang mở.
C. Dùng timer gắn với View có thể bị hủy.
D. Giữ thread hoạt động liên tục khi app nền.
Đáp án đúng: A

Câu 5. Ứng dụng Android đang dẫn đường và cần thực thi công việc lâu có thông báo rõ cho người dùng. Cơ chế nào thích hợp?
A. Dùng foreground service đúng loại công việc.
B. Dùng background service không hạn chế thời gian.
C. Dùng job định kỳ thay cho cả phiên dẫn đường.
D. Chỉ chạy worker gắn trực tiếp vào Activity.
Đáp án đúng: A

Câu 6. Ứng dụng Android cần chọn vài ảnh người dùng đồng ý gửi, không cần truy cập thư viện đầy đủ. Lựa chọn nào phù hợp?
A. Xin toàn quyền đọc tất cả ảnh có trên máy.
B. Quét thư mục ảnh qua quyền quản lý tệp chung.
C. Đọc mọi ảnh và chỉ gửi những ảnh được chọn.
D. Chọn ảnh cụ thể bằng Android Photo Picker.
Đáp án đúng: D

Câu 7. Người dùng từ chối quyền vị trí nhưng tính năng nhập địa chỉ thủ công vẫn chạy được. Trải nghiệm nào phù hợp?
A. Cho dùng phần không phụ thuộc quyền bị từ chối.
B. Khóa toàn bộ tính năng đến khi người dùng cấp.
C. Lặp hộp xin quyền mỗi lần người dùng chạm.
D. Tự bật quyền trong phần cài đặt hệ điều hành.
Đáp án đúng: A

Câu 8. Ứng dụng Android cần gửi nhắc lịch trên OS có quyền thông báo runtime. Điều nào đúng khi xây luồng xin quyền?
A. Chỉ tạo notification channel là quyền tự được cấp.
B. Chỉ khai báo permission trong manifest là đã đủ.
C. Dùng foreground service để bỏ qua quyền thông báo.
D. Xin quyền đúng ngữ cảnh và xử lý trường hợp từ chối.
Đáp án đúng: D

Câu 9. Người dùng chỉ cấp vị trí gần đúng trên Android, nhưng tìm cửa hàng không cần độ chính xác cao. App nên xử lý thế nào?
A. Tự tìm tọa độ chính xác qua các nguồn hệ thống.
B. Chặn tìm kiếm tới khi được cấp định vị chính xác.
C. Tiếp tục tìm bằng tọa độ gần đúng đã được cấp.
D. Liên tục hiện lại yêu cầu quyền ở mỗi lần tra cứu.
Đáp án đúng: C

Câu 10. Ứng dụng Android chỉ cần lưu bản nháp nội bộ không chia sẻ. Chọn vùng dữ liệu nào phù hợp?
A. Dùng thư mục hình ảnh chung của thiết bị.
B. Dùng thư mục Downloads mặc định cho dữ liệu riêng.
C. Dùng vùng hệ thống đòi quyền truy cập rộng.
D. Dùng vùng app-specific storage của ứng dụng.
Đáp án đúng: D

Câu 11. Ứng dụng đặt hàng offline ghi tiêu đề và dòng chi tiết vào Room. Cách nào tránh dữ liệu dở dang khi lỗi?
A. Chạy riêng từng lệnh ghi không cần giao dịch.
B. Ghi các bảng liên quan trong cùng transaction.
C. Chỉ sửa UI rồi chờ ghi database lúc thoát.
D. Ghi bảng chính trước, bỏ qua lỗi bảng chi tiết.
Đáp án đúng: B

Câu 12. Người dùng tạo một tác vụ khi offline; app đóng trước khi có mạng. Thiết kế nào bảo đảm gửi lại không bị trùng?
A. Chỉ giữ công việc trong bộ nhớ Activity đang mở.
B. Lưu outbox với ID thao tác và trạng thái gửi.
C. Tạo mã thao tác mới mỗi lần gửi lại request.
D. Xóa bản offline ngay khi request bắt đầu gửi.
Đáp án đúng: B

Câu 13. Hai thiết bị chỉnh cùng ghi chú khi offline rồi đồng bộ lên server. Thông tin nào cần có để hòa giải xung đột?
A. Phiên bản bản ghi và quy tắc hòa giải rõ ràng.
B. Chỉ thời điểm người dùng mở màn hình ghi chú.
C. Chỉ tên thiết bị đã nhập văn bản trước tiên.
D. Chỉ thời lượng người dùng xem từng ghi chú.
Đáp án đúng: A

Câu 14. Lệnh thanh toán đã xử lý trên server nhưng app timeout và gửi lại. Cơ chế nào tránh tạo giao dịch hai lần?
A. Đổi mã thao tác thành giá trị mới ở lần thử lại.
B. Giữ khóa idempotency cố định cho cùng thao tác.
C. Dùng cùng số tiền và coi máy chủ tự nhận ra trùng.
D. Xóa lịch sử request trước lần gọi mạng kế tiếp.
Đáp án đúng: B

Câu 15. Màn Android mở nhiều lần khiến callback theo dõi mạng bị nhân bản. Đâu là điểm cần sửa trong vòng đời?
A. Quản lý đăng ký và hủy observer đúng lúc.
B. Tăng bộ đệm để chứa nhiều callback lặp.
C. Chỉ hủy callback khi app được gỡ cài đặt.
D. Tạo thêm callback dự phòng khi Activity mở lại.
Đáp án đúng: A

Câu 16. Hai màn Jetpack Compose cần dùng cùng bộ lọc nhưng hiển thị không nhất quán. Cách quản lý state nào phù hợp?
A. Giữ mỗi màn một state độc lập không trao đổi.
B. Tạo lại state ở mỗi lần chạy recomposition.
C. Hoist state tới chủ sở hữu chung của hai màn.
D. Đọc state từ callback vẽ của từng thành phần.
Đáp án đúng: C

Câu 17. Màn Compose giật khi tải ảnh lớn vì decode trên main thread. Cách cải thiện nào đúng?
A. Decode thêm ảnh trong mỗi lần UI được vẽ lại.
B. Bỏ mọi cache để luôn tải ảnh mới từ server.
C. Chạy xử lý ảnh trong callback chạm của người dùng.
D. Chuyển giải mã nặng ra khỏi luồng giao diện.
Đáp án đúng: D

Câu 18. Một deep link Android mở đúng màn chi tiết nhưng Back thoát ngay thay vì về màn danh sách. Cần kiểm tra gì?
A. Độ ưu tiên của notification channel gửi liên kết.
B. Luồng điều hướng và back stack khi mở deep link.
C. Tên của Activity hiển thị trong danh sách recent.
D. Tần suất worker đồng bộ dữ liệu từ máy chủ.
Đáp án đúng: B

Câu 19. iPad mở hai cửa sổ cùng lúc; một cửa sổ ra nền trong khi cửa còn lại vẫn hoạt động. Cơ chế nào phù hợp?
A. Chỉ dùng lifecycle của tiến trình cho mọi cửa sổ.
B. Coi mọi scene đã ra nền khi một scene mất focus.
C. Chỉ dùng thời gian khởi chạy app để suy trạng thái.
D. Theo dõi lifecycle riêng của từng scene đang mở.
Đáp án đúng: D

Câu 20. iOS có thể kết thúc app đang nền mà không gọi callback kết thúc. Cách nào bảo vệ bản nháp quan trọng?
A. Chỉ ghi dữ liệu trong callback app sẽ terminate.
B. Lưu bền vững ngay khi có thay đổi cần thiết.
C. Giữ toàn bộ bản nháp trong @State của View.
D. Tin rằng tiến trình luôn còn trong RAM khi ra nền.
Đáp án đúng: B

Câu 21. App iOS cần đồng bộ công việc nền trì hoãn, không bắt buộc chạy đúng giờ. Điều nào đúng về BGTaskScheduler?
A. Hệ điều hành quyết định thời điểm tác vụ được chạy.
B. Tác vụ luôn chạy chính xác theo phút đã lên lịch.
C. Tác vụ được giữ chạy liên tục dù app rời foreground.
D. Tác vụ luôn chạy ngay khi điện thoại vừa có Wi-Fi.
Đáp án đúng: A

Câu 22. Ứng dụng iOS theo dõi chuyến đi và cần vị trí khi ở nền. Điều nào phải được xem xét trước khi triển khai?
A. Chỉ quyền when-in-use luôn đủ cho mọi tác vụ nền.
B. Chỉ cần có GPS để bỏ qua quyền truy cập vị trí.
C. Chỉ cần khởi động cập nhật vị trí một lần lúc mở app.
D. Quyền vị trí và điều kiện sử dụng nền phù hợp.
Đáp án đúng: D

Câu 23. App iOS muốn người dùng chọn hai ảnh để tải lên mà không đọc toàn bộ thư viện. Cơ chế nào thích hợp?
A. Xin đọc toàn bộ thư viện lúc mở ứng dụng.
B. Tải trước mọi album rồi lọc ảnh được chọn.
C. Đọc ảnh qua quyền camera thay cho quyền thư viện.
D. Dùng Photos Picker cho đúng ảnh đã được chọn.
Đáp án đúng: D

Câu 24. Ứng dụng iOS cần lưu token nhạy cảm qua những lần mở app. Nơi lưu nào phù hợp hơn UserDefaults?
A. Ghi token vào UserDefaults dưới tên khóa bí mật.
B. Đặt token trong tệp cache không mã hóa của app.
C. Dùng Keychain cho dữ liệu bí mật xác thực.
D. Lưu token bằng log để truy xuất lại khi cần.
Đáp án đúng: C

Câu 25. Một API HTTPS của app iOS dùng chứng chỉ không hợp lệ trong môi trường phát hành. Cách khắc phục nào phù hợp?
A. Tắt ATS cho mọi endpoint của bản production.
B. Sửa TLS để xác minh chứng chỉ hợp lệ.
C. Bỏ kiểm tra chứng chỉ trong lớp networking.
D. Chuyển toàn bộ API sang HTTP không mã hóa.
Đáp án đúng: B

Câu 26. Core Data được ghi từ tác vụ nền trong lúc UI đang dùng dữ liệu. Cách nào phù hợp để tránh lỗi truy cập đồng thời?
A. Chia sẻ một context giữa mọi thread không đồng bộ.
B. Dùng context đúng queue và hợp nhất thay đổi.
C. Sửa managed object trực tiếp từ bất kỳ queue nào.
D. Đọc và ghi file persistent store từ mỗi View.
Đáp án đúng: B

Câu 27. SwiftUI View sở hữu observable object cần sống qua các lần body tính lại. Mẫu nào phù hợp?
A. Khởi tạo object lại trong mỗi lần render body.
B. Chỉ giữ object trong biến cục bộ của View body.
C. Dùng StateObject tại nơi sở hữu đối tượng.
D. Khởi tạo object khi callback thoát View được gọi.
Đáp án đúng: C

Câu 28. Ứng dụng iOS nhận kết quả mạng rồi cập nhật state dùng để vẽ UI. Nguyên tắc nào phù hợp?
A. Sửa state từ mọi global background queue.
B. Chỉ sửa state trực tiếp trong URLSession callback.
C. Cập nhật trạng thái giao diện trên MainActor.
D. Đưa toàn bộ thay đổi UI vào một timer background.
Đáp án đúng: C

Câu 29. Thiết bị iOS được cấp APNs token mới sau thay đổi môi trường cài đặt. Ứng dụng nên xử lý thế nào?
A. Đồng bộ token mới với máy chủ thông báo.
B. Tiếp tục dùng token cũ tới khi người dùng gỡ app.
C. Lưu token trong RAM rồi không gửi tới server.
D. Dùng token để thay thế mật khẩu tài khoản.
Đáp án đúng: A

Câu 30. Một đường dẫn HTTPS cần mở nội dung tương ứng trong app iOS đã cài. Cơ chế nào cần cấu hình?
A. Custom URL scheme tự nhận tất cả HTTPS của miền.
B. Push notification tự mở mọi đường dẫn web bên ngoài.
C. Universal Links cùng Associated Domains hợp lệ.
D. Clipboard chuyển mọi URL sang app mà không xác minh.
Đáp án đúng: C

Câu 31. Một liên kết HTTPS trên Android mở trình duyệt dù đã có intent-filter trong app. Cấu hình nào cần kiểm tra?
A. Chỉ cấu hình notification channel trong manifest.
B. Xác minh miền bằng tệp assetlinks.json đúng app.
C. Chỉ tăng priority của Activity nhận thông báo.
D. Chỉ bật quyền background location của ứng dụng.
Đáp án đúng: B

Câu 32. Trên iOS, nội dung nút bị cắt khi người dùng bật cỡ chữ trợ năng lớn. Cách kiểm thử nào phù hợp?
A. Khóa cỡ chữ hệ thống về một giá trị nhỏ.
B. Chỉ thử bằng iPad có màn hình rộng nhất.
C. Kiểm tra Dynamic Type cùng bố cục linh hoạt.
D. Ẩn chữ và thay icon không kèm mô tả.
Đáp án đúng: C

Câu 33. Nút biểu tượng Android không có nhãn, khiến TalkBack không nói được ý nghĩa nút. Cần bổ sung gì?
A. Nhãn ngữ nghĩa và thứ tự focus phù hợp.
B. Tăng kích thước ảnh và đổi màu biểu tượng.
C. Bật rung mỗi khi nút được chạm vào màn hình.
D. Dùng ảnh bitmap thay cho vector icon trong UI.
Đáp án đúng: A

Câu 34. App mobile mở rất chậm, nhưng nhóm chỉ đo thời gian request đầu tiên. Chỉ số nào gần trải nghiệm người dùng hơn?
A. Thời gian nhận response của request đầu tiên.
B. Thời gian build và ký ứng dụng từ máy CI.
C. Thời gian đến khi màn hình có thể tương tác.
D. Thời gian chạy unit test trước khi phát hành.
Đáp án đúng: C

Câu 35. Màn danh sách khựng khi cuộn vì decode ảnh trên UI thread. Ưu tiên tối ưu nào phù hợp?
A. Loại thao tác decode nặng khỏi main thread.
B. Tăng số ảnh được giải mã trong một frame.
C. Tắt cache để các ảnh luôn được tải lại.
D. Thêm animation phức tạp khi mỗi item xuất hiện.
Đáp án đúng: A

Câu 36. Thumbnail hiển thị nhỏ nhưng ảnh gốc có hàng triệu pixel gây hết RAM trên máy cũ. Cách xử lý nào hợp lý?
A. Giữ nguyên bitmap gốc cho mọi thumbnail.
B. Sao chép bitmap đầy đủ trước mỗi lần vẽ.
C. Tăng số ảnh decode song song khi vào màn.
D. Decode theo kích thước đích và quản lý cache.
Đáp án đúng: D

Câu 37. App kiểm tra dữ liệu trên server mỗi hai giây dù không cần phản hồi tức thời. Cách nào giúp tiết kiệm pin?
A. Giữ polling bằng một foreground service liên tục.
B. Tăng độ ưu tiên CPU cho mọi request định kỳ.
C. Giảm polling, cân nhắc push hoặc lịch nền.
D. Bật wake lock để app thức trong toàn bộ phiên.
Đáp án đúng: C

Câu 38. Ứng dụng chứa API secret dài hạn dưới dạng chuỗi trong binary phát hành. Rủi ro nào cần nhận diện?
A. Khóa bí mật có thể bị trích xuất từ ứng dụng.
B. Khóa tự mã hóa an toàn sau khi build release.
C. Khóa chỉ đọc được khi server cho phép mở.
D. Khóa sẽ bị xóa khi người dùng cài từ cửa hàng.
Đáp án đúng: A

Câu 39. App cần xác thực và đăng xuất trên Android lẫn iOS. Quản lý token nào phù hợp?
A. Đặt token trong query string của mọi request.
B. Lưu token an toàn và xử lý thu hồi khi cần.
C. Ghi token vào crash log để tiện khôi phục.
D. Dùng một token không hết hạn cho mọi thiết bị.
Đáp án đúng: B

Câu 40. Crash report vô tình chứa email và nội dung nháp của khách hàng. Cách xử lý nào phù hợp?
A. Chỉ đổi tên file log trước khi tải lên server.
B. Tăng số trường cá nhân để dễ tái hiện sự cố.
C. Cho toàn bộ nhân viên truy cập raw crash log.
D. Ẩn dữ liệu cá nhân trước khi gửi crash log.
Đáp án đúng: D

Câu 41. Khóa ký Android release được lưu trong repo có nhiều người truy cập. Biện pháp nào phù hợp?
A. Chuyển sang ký bản production bằng debug key.
B. Giữ khóa trong repo nhưng đổi tên tệp lại.
C. Đưa signing key vào kho bí mật có kiểm soát.
D. Tắt bước ký APK để tránh làm lộ khóa.
Đáp án đúng: C

Câu 42. Nhóm iOS cần phát hành bản beta cho người thử ngoài công ty trước khi lên App Store. Cách phân phối nào phù hợp?
A. Gửi IPA chưa ký để cài trên mọi thiết bị iOS.
B. Chỉ chia sẻ source code qua kho git của dự án.
C. Dùng kênh beta Android để thử bản iOS.
D. Dùng TestFlight cho bản build có ký hợp lệ.
Đáp án đúng: D

Câu 43. SDK tích hợp vào app thu thập thêm ID thiết bị nhưng khai báo riêng tư chưa phản ánh. Nhóm cần làm gì?
A. Đối chiếu hành vi SDK với khai báo dữ liệu.
B. Chỉ loại tên SDK khỏi màn hình giới thiệu.
C. Giữ khai báo cũ vì SDK thuộc bên thứ ba.
D. Chỉ cập nhật icon trong bản gửi lên cửa hàng.
Đáp án đúng: A

Câu 44. Nhóm muốn kiểm thử logic đồng bộ offline độc lập UI và thiết bị. Loại kiểm thử nào phù hợp?
A. Unit test với input được kiểm soát rõ.
B. Chỉ dùng kiểm thử thủ công trên máy thật.
C. Chỉ chạy screenshot test của từng màn.
D. Chỉ dùng kiểm thử tải trên API production.
Đáp án đúng: A

Câu 45. Ứng dụng Android mất dữ liệu form khi Activity bị hủy và tạo lại. Kịch bản QA nào cần bổ sung?
A. Chỉ kiểm tra khi người dùng mở app lần đầu.
B. Chỉ thử app không xoay và không xuống nền.
C. Chỉ kiểm tra trang đăng nhập sau khi logout.
D. Tạo lại Activity giữa lúc người dùng nhập.
Đáp án đúng: D

Câu 46. Client offline gửi lại thao tác đặt hàng do mạng mất trước khi nhận phản hồi. Kịch bản tích hợp nào quan trọng?
A. Chỉ kiểm tra request khi kết nối ổn định.
B. Chỉ thử tình huống chưa gửi request lần đầu.
C. Kiểm tra retry cùng ID không tạo bản ghi trùng.
D. Kiểm tra số lần làm mới animation nút gửi.
Đáp án đúng: C

Câu 47. Bản phát hành mới tăng crash trên một nhóm thiết bị. Chiến lược triển khai nào giúp giảm tác động?
A. Phát ngay tới mọi người để thu nhiều phản hồi.
B. Tắt báo crash vì tăng tải xử lý máy chủ.
C. Rollout theo giai đoạn và giám sát lỗi.
D. Chỉ theo dõi số lượt tải ứng dụng ở store.
Đáp án đúng: C

Câu 48. Stack trace Android bị làm rối tên hàm, còn iOS thiếu biểu tượng hàm. Artifact nào phải lưu theo từng build?
A. Chỉ icon và ảnh chụp màn hình ở bản release.
B. Mapping R8 của Android và dSYM của iOS.
C. Chỉ danh sách các màn được người dùng mở.
D. Chỉ cấu hình giao diện dùng trong beta test.
Đáp án đúng: B

Câu 49. Ứng dụng cần BLE tùy biến và camera real-time trên Android lẫn iOS. Vì sao nên thử nghiệm tích hợp native trước khi chọn framework đa nền tảng?
A. Để đo API thiết bị, độ trễ và vòng đời từng OS.
B. Để bảo đảm mọi plugin đều có cùng hiệu năng.
C. Để bỏ qua việc kiểm thử trên phần cứng thật.
D. Để tránh mọi khác biệt giao diện của hai OS.
Đáp án đúng: A

Câu 50. Nhóm muốn dùng Kotlin Multiplatform nhưng giữ SwiftUI trên iOS và Compose trên Android. Kiến trúc nào phù hợp?
A. Chia sẻ toàn bộ UI bằng layout XML của Android.
B. Chia sẻ domain logic, giữ UI và adapter riêng.
C. Chỉ chia sẻ tên model, tách mọi logic nghiệp vụ.
D. Chỉ dùng chung lớp SDK phần cứng giữa hai OS.
Đáp án đúng: B

Câu 51. App dùng UI đa nền tảng nhưng notification hoạt động khác nhau trên iOS và Android khi chạy nền. Kế hoạch kiểm thử nào phù hợp?
A. Chỉ chạy UI test chung trên một máy Android.
B. Chỉ xác minh giao diện vì native bridge không đổi.
C. Kiểm thử quyền, lifecycle và nền trên từng OS.
D. Chỉ thử thông báo khi cả hai app đang foreground.
Đáp án đúng: C

Câu 52. Ứng dụng đa nền tảng phải dùng NFC theo Android và API thiết bị riêng trên iOS. Ranh giới triển khai nào hợp lý?
A. Dùng một permission manifest cho cả hai OS.
B. Giả định API native có cùng chữ ký hàm trên hai OS.
C. Bỏ lớp native và xử lý mọi phần cứng trong UI.
D. Đặt platform adapter gọi đúng SDK của mỗi OS.
Đáp án đúng: D
