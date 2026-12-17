Một ứng dụng React Native cần đọc dữ liệu từ cảm biến chỉ có API Android và iOS; bạn sẽ quyết định ranh giới giữa JavaScript, dịch vụ native và thành phần giao diện như thế nào?
Khi thư viện React Native bên thứ ba không hỗ trợ một nền tảng mục tiêu, bạn sẽ đánh giá nên viết adapter, bổ sung native module hay thay thư viện bằng cách nào?
Một chức năng native được gọi từ ba màn hình và phải dùng chung tài nguyên hệ điều hành; bạn sẽ quản lý instance, vòng đời và giao diện truy cập từ JavaScript ra sao?
Bạn sẽ phân biệt trách nhiệm của JavaScript runtime, UI thread và các luồng công việc native khi chẩn đoán hiện tượng màn hình giật trong React Native như thế nào?
Khi một tác vụ native phải trả danh sách hàng chục nghìn điểm GPS, bạn sẽ thiết kế hợp đồng dữ liệu và tần suất truyền qua ranh giới JavaScript/native ra sao?
Một nhóm cần duy trì cùng API JavaScript cho module camera trên Android và iOS dù hai nền tảng có khả năng khác nhau; bạn sẽ biểu diễn khả năng không được hỗ trợ như thế nào?
Khi API native có thể yêu cầu người dùng xác nhận hoặc hủy thao tác, bạn sẽ thiết kế kết quả thành công, thất bại và bị hủy để giao diện xử lý nhất quán ra sao?
Một tích hợp native mới có thể làm ứng dụng crash ở thiết bị cũ; bạn sẽ xác định phiên bản hệ điều hành, năng lực thiết bị và cơ chế fallback ngay từ khi thiết kế như thế nào?
Bạn sẽ tổ chức thư mục, mã nguồn và dependency để một native module dùng lại được giữa nhiều dự án React Native mà không phụ thuộc trực tiếp vào từng màn hình như thế nào?
Một module đọc máy quét mã có dữ liệu nhạy cảm; bạn sẽ tách kiểm tra quyền và dữ liệu trả về giữa lớp native, lớp JavaScript và dịch vụ máy chủ ra sao?
Bạn sẽ so sánh kiến trúc NativeModules cũ qua bridge với TurboModules trong New Architecture dựa trên mô hình khai báo interface và khả năng tương thích như thế nào?
Khi chuyển một module cũ dùng callback sang API trả Promise, bạn sẽ xác định cách chuyển đổi mã lỗi, sự kiện hủy và thao tác đồng thời ra sao?
Một native module làm tăng thời gian mở màn đầu; bạn sẽ kiểm tra thời điểm tải thư viện, phụ thuộc khởi động và khả năng khởi tạo lười ra sao?
Một hàm từ JavaScript nhận số tiền lớn và chuyển sang kiểu số nguyên native; bạn sẽ kiểm tra giới hạn kiểu dữ liệu và nguy cơ mất độ chính xác như thế nào?
Một module cần nhận thời gian và múi giờ qua interface TypeScript; bạn sẽ thiết kế cấu trúc payload để hai phía Swift và Kotlin hiểu nhất quán như thế nào?
Khi một module trả dữ liệu có cấu trúc lồng nhiều lớp, bạn sẽ đánh giá chi phí sao chép và chuyển đổi dữ liệu thay vì gửi từng bản ghi nhỏ lẻ ra sao?
Bạn sẽ mô tả vai trò của Codegen trong việc sinh lớp hoặc interface native từ đặc tả JavaScript/TypeScript của TurboModule và cách kiểm tra sự khớp kiểu ra sao?
Khi đổi tên phương thức trong đặc tả Codegen khiến Android lỗi biên dịch nhưng iOS vẫn dùng mã sinh cũ, bạn sẽ đối chiếu đầu vào và quy trình build ra sao?
Khi định nghĩa đặc tả TurboModule cho các kiểu dữ liệu tùy chọn, bạn sẽ kiểm tra null, thiếu trường và giá trị mặc định ở cả TypeScript lẫn phía native ra sao?
Một module native cần phát trạng thái kết nối thiết bị cho nhiều màn; bạn sẽ thiết kế event emitter và xử lý vòng đời listener để không phát lặp ra sao?
Khi listener JavaScript bị gỡ nhưng bộ thu sự kiện native vẫn chạy, bạn sẽ quản lý startObserving, stopObserving hoặc cơ chế đăng ký tương ứng của phiên bản đang dùng như thế nào?
Một tác vụ native phát hàng nghìn sự kiện tiến độ mỗi giây và giao diện bị chậm; bạn sẽ giảm tần suất hoặc gộp sự kiện trước khi đẩy sang JavaScript ra sao?
Bạn sẽ phân biệt phương thức gọi một lần có kết quả với luồng sự kiện dài hạn khi thiết kế API TurboModule cho thao tác quét Bluetooth như thế nào?
Một module có hai lời gọi đồng thời để kết nối cùng thiết bị, nhưng kết quả trả về không phân biệt được request; bạn sẽ tổ chức ID tác vụ và trạng thái bên native ra sao?
Khi module ném exception ở Kotlin hoặc Swift, bạn sẽ chuyển lỗi về JavaScript với mã có thể xử lý mà không để thông tin nội bộ không cần thiết lọt ra ra sao?
Một API native phải giữ đối tượng kết nối sau khi component React unmount; bạn sẽ phân biệt vòng đời của màn hình, module và tài nguyên vật lý như thế nào?
Bạn sẽ xác định trường hợp cần dùng JSI để truy cập tài nguyên native với độ trễ thấp thay vì chỉ chuyển tất cả qua một API Promise ra sao?
Khi một đối tượng C++ được chia sẻ qua JSI, bạn sẽ kiểm tra ownership, luồng truy cập và dọn bộ nhớ giữa runtime JavaScript và đối tượng native như thế nào?
Một phép xử lý ảnh nặng chạy trong native module nhưng vẫn làm ứng dụng lag; bạn sẽ điều tra liệu công việc đang chặn UI thread hay một luồng cần phản hồi nhanh như thế nào?
Khi ứng dụng nâng phiên bản React Native, một native dependency chỉ chạy trên kiến trúc cũ; bạn sẽ lập kế hoạch tương thích, thay thế hoặc nâng cấp từng bước như thế nào?
Bạn sẽ so sánh native UI component với native module chỉ cung cấp dữ liệu trong trường hợp tích hợp trình xem bản đồ hoặc trình quét tài liệu như thế nào?
Một component bản đồ native cần nhận tọa độ, mức zoom và callback chọn địa điểm từ React; bạn sẽ thiết kế props, events và trạng thái hai chiều ra sao?
Bạn sẽ giải thích vai trò của Fabric và Codegen trong việc triển khai native component với giao diện props và sự kiện được khai báo rõ ràng như thế nào?
Một native component Fabric hiển thị đúng khi tạo mới nhưng không cập nhật khi prop thay đổi; bạn sẽ kiểm tra đường cập nhật props và state native theo bước nào?
Khi React render lại liên tục khiến view native bị khởi tạo nhiều lần, bạn sẽ xác định lỗi do identity của component hay do mã manager native như thế nào?
Một thành phần native dùng đơn vị pixel Android nhưng layout React Native dùng đơn vị độc lập mật độ; bạn sẽ xử lý chuyển đổi kích cỡ và làm tròn như thế nào?
Bạn sẽ kiểm tra cách tính vùng safe area và inset khi một native view nằm sát thanh trạng thái hoặc thanh điều hướng trên iOS và Android ra sao?
Một video player native phải phát âm thanh khi đổi route nhưng dừng khi ứng dụng đi vào nền; bạn sẽ tổ chức trạng thái player giữa component, view native và lifecycle như thế nào?
Khi native view gửi nhiều sự kiện cuộn và chạm đồng thời, bạn sẽ xử lý thứ tự sự kiện và tránh làm nghẽn luồng JavaScript bằng cách nào?
Một component Fabric sử dụng callback thao tác từ JavaScript rồi cần trả lỗi native; bạn sẽ phân biệt event của view và phương thức của module khi thiết kế API như thế nào?
Bạn sẽ đo ảnh hưởng của việc nhúng một native view phức tạp đến chi phí layout, số lần commit và khả năng cuộn của danh sách dài như thế nào?
Một đội muốn đóng gói component native và các file tài nguyên đi kèm thành thư viện, bạn sẽ bố trí assets Android/iOS và cấu hình build để người dùng thư viện tích hợp được ra sao?
Khi một component bên iOS sử dụng UIView còn bên Android sử dụng View, bạn sẽ thiết kế giao diện props chung mà vẫn cho phép khác biệt hành vi hệ điều hành như thế nào?
Một tương tác gesture cạnh tranh giữa ScrollView của React Native và native view bên trong; bạn sẽ chẩn đoán ưu tiên nhận gesture cùng trạng thái responder ra sao?
Một giao diện thiết bị cần cập nhật 60 lần mỗi giây, bạn sẽ xác định phần tính toán hoặc animation nào cần giữ phía native/UI để giảm round-trip qua JavaScript như thế nào?
Bạn sẽ phân biệt custom native UI với một View React Native thuần theo độ khó bảo trì, quyền truy cập API thiết bị và nhu cầu hiệu năng như thế nào?
Một ứng dụng Android cần dùng SDK máy quét cung cấp qua thư viện AAR; bạn sẽ tích hợp Gradle dependency và kiểm tra xung đột phiên bản bằng cách nào?
Một native module Kotlin cần tham chiếu Activity hiện tại để mở một màn hệ thống, nhưng Activity có thể tạm thời không tồn tại; bạn sẽ xử lý trạng thái này ra sao?
Khi người dùng xoay màn hình Android trong lúc một Activity đang nhận kết quả từ API hệ thống, bạn sẽ duy trì hoặc khôi phục thao tác đang diễn ra như thế nào?
Một module phải đăng ký BroadcastReceiver Android rồi gỡ khi không dùng; bạn sẽ xác định vòng đời đăng ký theo phiên bản Android và trạng thái module ra sao?
Một tích hợp dùng API Android mới nhưng mức minSdk của ứng dụng thấp hơn; bạn sẽ kiểm tra hỗ trợ phiên bản và đưa ra phương án thay thế ra sao?
Một module Swift mở trình chọn tài liệu của iOS nhưng người dùng hủy bằng thao tác hệ thống; bạn sẽ trả trạng thái hủy về JavaScript mà không xem đó là lỗi không mong muốn như thế nào?
Khi một thư viện iOS cần CocoaPods hoặc Swift Package Manager, bạn sẽ kiểm tra khả năng đóng gói và xung đột dependency trong dự án React Native ra sao?
Một tính năng iOS yêu cầu entitlements hoặc capability đặc biệt, bạn sẽ đảm bảo cấu hình Xcode khớp với App ID, provisioning profile và bản archive như thế nào?
Bạn sẽ quản lý callback và delegate của thư viện native để kết quả được gửi đúng cho lời gọi JavaScript hiện hành mà không giữ tham chiếu sau khi tác vụ kết thúc ra sao?
Một SDK native chỉ được phép dùng trên main thread, còn code React Native gọi từ luồng khác; bạn sẽ tổ chức chuyển luồng và ràng buộc thứ tự thao tác như thế nào?
Một module dùng singleton bên native và giữ dữ liệu tài khoản cũ sau khi đăng xuất; bạn sẽ xóa trạng thái và các listener đang hoạt động như thế nào?
Khi một thư viện native dựa vào API không có trên giả lập, bạn sẽ thiết kế kiểm thử trên thiết bị thật và mô phỏng phản hồi để vẫn kiểm thử logic phía JavaScript ra sao?
Một module cần trả ảnh chụp từ iOS/Android nhưng ảnh dung lượng lớn; bạn sẽ quyết định giữa trả URI tệp, stream hoặc mảng byte qua ranh giới native ra sao?
Một module iOS gửi sự kiện khi ứng dụng chưa dựng xong JavaScript runtime; bạn sẽ xác định cách lưu chờ hoặc phục hồi sự kiện quan trọng như thế nào?
Một thư viện Android có yêu cầu xóa tài nguyên khi React Native host bị dừng; bạn sẽ kiểm tra callback lifecycle và xử lý khi tiến trình bị hệ điều hành hủy ra sao?
Khi package autolinking nhận diện module trên iOS nhưng không thấy trên Android, bạn sẽ điều tra cấu trúc package, thiết lập build và file đăng ký theo phiên bản ra sao?
Một dự án kết hợp Expo Modules với thư viện native tự viết; bạn sẽ đánh giá giới hạn của Expo Go và lựa chọn development build hoặc prebuild như thế nào?
Bạn sẽ tổ chức file .ios.ts và .android.ts hoặc cơ chế phân tách nền tảng tương đương để giữ API JavaScript nhất quán mà không đưa mã native sai nền tảng vào bundle ra sao?
Một ứng dụng muốn biết trạng thái Bluetooth và camera nhưng người dùng có thể thu hồi quyền khi app chạy nền; bạn sẽ cập nhật lại khả năng truy cập khi resume ra sao?
Khi tính năng camera cần quyền hệ điều hành, bạn sẽ phân biệt khai báo permission trong AndroidManifest.xml với yêu cầu quyền lúc chạy và cách xử lý kết quả như thế nào?
Một tính năng truy cập camera bị từ chối trên iOS dù code JavaScript không đổi; bạn sẽ kiểm tra purpose string trong Info.plist cùng hành vi cấp quyền như thế nào?
Người dùng từ chối vĩnh viễn quyền vị trí trên Android; bạn sẽ thiết kế phương án thay thế và hướng dẫn mở Settings mà không lặp hộp xin quyền ra sao?
Một ứng dụng cần vị trí khi sử dụng và vị trí trong nền; bạn sẽ phân biệt mức quyền được cấp và các giới hạn hệ điều hành theo phiên bản thiết bị ra sao?
Một module quét BLE yêu cầu bật Bluetooth nhưng trên một số thiết bị kết quả quyền khác nhau; bạn sẽ kiểm tra ma trận quyền và khả năng phần cứng theo phiên bản Android như thế nào?
Khi nhận kết quả quyền bị hạn chế hoặc người dùng chỉ chọn một số ảnh, bạn sẽ thiết kế giao diện để tính năng hoạt động với phạm vi truy cập thực tế ra sao?
Một màn hình muốn mở tệp từ thư viện ảnh nhưng không cần quyền đọc toàn bộ thư viện; bạn sẽ cân nhắc dùng bộ chọn hệ thống và giới hạn truy cập như thế nào?
Một ứng dụng gửi thông báo push nhưng người dùng đã tắt notification; bạn sẽ phân biệt quyền thông báo, trạng thái token và tình trạng nhận được thông báo ra sao?
Khi người dùng đổi cài đặt quyền trong hệ thống và quay lại ứng dụng, bạn sẽ cập nhật trạng thái UI để không dùng kết quả kiểm tra quyền đã quá cũ như thế nào?
Bạn sẽ tổ chức một abstraction kiểm tra quyền để UI hiểu kết quả granted, denied và blocked mà không giả định Android và iOS trả cùng một enum ra sao?
Một tính năng quét tài liệu cần camera và lưu tệp; bạn sẽ kiểm tra chỉ những quyền thật sự cần thiết và quản lý dữ liệu nhạy cảm sau khi hoàn tất như thế nào?
Khi ứng dụng đề nghị quyền microphone trước khi người dùng bắt đầu ghi âm, bạn sẽ thiết kế ngữ cảnh giải thích để người dùng hiểu lý do yêu cầu như thế nào?
Một lỗi chỉ xảy ra khi người dùng cấp quyền một lần rồi thu hồi quyền trong Settings; bạn sẽ viết chuỗi kiểm thử chuyển trạng thái quyền trên thiết bị ra sao?
Khi Android đưa ứng dụng vào nền trong lúc yêu cầu permission đang mở, bạn sẽ xử lý kết quả muộn và trạng thái Activity được tạo lại như thế nào?
Bạn sẽ phân biệt AppState của React Native với vòng đời Activity Android và UIApplication iOS khi cần tạm dừng tài nguyên theo trạng thái ứng dụng như thế nào?
Một kết nối WebSocket đang hoạt động khi người dùng khóa màn hình; bạn sẽ thiết kế khôi phục và cơ chế đồng bộ trạng thái sau khi ứng dụng trở lại foreground ra sao?
Khi app nhận deep link lúc chưa đăng nhập, bạn sẽ phối hợp thông tin điều hướng, thời điểm sẵn sàng của JavaScript và kiểm tra quyền trên máy chủ như thế nào?
Một ứng dụng nhận push notification khi đang mở, chạy nền và bị tắt; bạn sẽ xây dựng ma trận xử lý và kiểm thử đường điều hướng cho từng trạng thái ra sao?
Một yêu cầu tải dữ liệu được gửi trước khi app vào background và callback về sau khi màn đã đóng; bạn sẽ quản lý hủy hoặc bỏ qua kết quả cũ như thế nào?
Bạn sẽ phân biệt thao tác có thể tiếp tục trong thời gian ngắn khi chuyển nền với công việc cần lịch chạy được hệ điều hành cho phép theo chính sách nền tảng ra sao?
Một tính năng đồng bộ nhiều bản ghi chỉ được khởi động khi có mạng và pin phù hợp; bạn sẽ xác định điều kiện và cơ chế lên lịch công việc theo từng nền tảng như thế nào?
Khi dùng WorkManager cho đồng bộ Android, bạn sẽ lựa chọn ràng buộc kết nối, chính sách retry và khóa trùng công việc để không gửi đồng thời hai lần ra sao?
Một tác vụ WorkManager vẫn phải thực hiện khi React Native JS runtime không hoạt động; bạn sẽ quyết định phần logic nào bắt buộc triển khai native thay vì phụ thuộc View ra sao?
Một ứng dụng Android sử dụng Headless JS để xử lý sự kiện trong nền; bạn sẽ giới hạn thời gian xử lý, khởi tạo dependency và xử lý hoàn tất công việc ra sao?
Một tính năng tải tệp lớn trên iOS bị gián đoạn khi ứng dụng chuyển nền; bạn sẽ xem xét cơ chế truyền nền của hệ điều hành thay vì cố giữ Promise JavaScript ra sao?
Khi dùng BGTaskScheduler trên iOS, bạn sẽ giải thích vì sao thời điểm chạy không được bảo đảm tuyệt đối và thiết kế dữ liệu bền vững để công việc có thể tiếp tục ra sao?
Một ứng dụng muốn định vị liên tục trong nền để theo dõi hành trình; bạn sẽ đánh giá quyền, mức tiêu thụ pin, chính sách nền tảng và cách dừng theo lựa chọn người dùng ra sao?
Khi hệ điều hành hủy tiến trình giữa lúc đang ghi một phần hàng đợi đồng bộ, bạn sẽ tổ chức transaction và ghi dấu trạng thái để khôi phục an toàn như thế nào?
Một tác vụ nền báo đã gửi thành công nhưng server trả phản hồi không tới thiết bị; bạn sẽ dùng ID idempotency hoặc trạng thái kiểm tra lại để tránh xử lý trùng ra sao?
Khi có mạng trở lại, nhiều công việc nền được kích hoạt cùng lúc; bạn sẽ tổ chức giới hạn đồng thời và chính sách backoff để không gây quá tải như thế nào?
Một công việc nền cần đọc dữ liệu đăng nhập nhưng token đã hết hạn; bạn sẽ quản lý làm mới token, yêu cầu đăng nhập lại và bảo vệ dữ liệu local như thế nào?
Một ứng dụng có nhiều tài khoản dùng chung thiết bị; bạn sẽ ngăn tác vụ nền của tài khoản trước ghi dữ liệu vào kho của tài khoản mới sau khi đổi phiên ra sao?
Khi push đánh thức ứng dụng để cập nhật dữ liệu, bạn sẽ tách sự kiện thông báo khỏi sự thật trên server và tránh tin trực tiếp payload làm trạng thái cuối như thế nào?
Một màn theo dõi cảm biến tiếp tục nhận sự kiện sau khi rời route; bạn sẽ kiểm tra đăng ký JS, native listener và vòng đời tài nguyên hệ điều hành như thế nào?
Bạn sẽ đo độ trễ từ sự kiện thiết bị đến cập nhật UI để phân biệt tắc ở nguồn native, ranh giới truyền dữ liệu hoặc xử lý JavaScript như thế nào?
Khi một native module phát sự kiện mỗi vài mili giây làm giật cuộn, bạn sẽ thiết kế sampling hoặc batching để giảm tải mà vẫn bảo toàn các sự kiện quan trọng ra sao?
Một animation bị giật dù API phản hồi nhanh; bạn sẽ dùng chỉ số và công cụ nào để phân biệt frame drop ở JavaScript thread với UI thread?
Khi bật Hermes trên một cấu hình build, bạn sẽ kiểm tra khả năng tương thích của thư viện native và cách phân tích trace hoặc lỗi JavaScript tương ứng ra sao?
Một thiết bị Android xuất hiện ANR khi mở camera, bạn sẽ điều tra thao tác chặn main thread, thời điểm mở Activity và log của hệ điều hành theo trình tự nào?
Một bản iOS bị treo trong khi chuyển giữa camera và màn danh sách; bạn sẽ dùng Xcode Instruments để kiểm tra main thread và chi phí phân bổ bộ nhớ ra sao?
Một ứng dụng tăng RAM sau mỗi lần mở màn quét mã; bạn sẽ phân tích retain cycle Swift, tham chiếu Kotlin và listener JavaScript để xác định nguồn rò bộ nhớ như thế nào?
Một native component render ảnh kích thước gốc vào danh sách dài; bạn sẽ theo dõi memory footprint và chính sách giải mã ảnh theo kích thước hiển thị như thế nào?
Khi so sánh hiệu năng hai phiên bản React Native, bạn sẽ đo trên thiết bị thật ở cấu hình release hoặc profile phù hợp, với cùng dữ liệu và quy trình thử ra sao?
Một ứng dụng dùng nhiều animation JavaScript trong màn có lượng sự kiện native cao; bạn sẽ cân nhắc chuyển tương tác phù hợp sang cơ chế UI-side như thế nào?
Một bộ SDK native tạo quá nhiều callback nhưng lỗi chỉ xuất hiện sau 20 phút sử dụng; bạn sẽ xây dựng kịch bản stress test và thu thập chỉ số bộ nhớ, CPU ra sao?
Bạn sẽ dùng Android Studio Profiler hoặc Perfetto để phân biệt tiêu thụ CPU, hoạt động luồng và sự kiện kết xuất khi React Native bị tụt FPS như thế nào?
Khi Instruments cho thấy đối tượng Swift không được giải phóng sau logout, bạn sẽ lần theo delegate, closure và service singleton để tìm vòng giữ tham chiếu ra sao?
Một tính năng GPS làm pin giảm nhanh cả khi không dùng màn bản đồ; bạn sẽ truy tìm subscription, cập nhật vị trí và chính sách dừng cảm biến như thế nào?
Khi native crash mà JavaScript không bắt được exception, bạn sẽ phân biệt crash report gốc với lỗi JS và thu thập symbol đúng bản build bằng cách nào?
Một bản release iOS chỉ hiện crash log có địa chỉ bộ nhớ, bạn sẽ kiểm tra dSYM và UUID của archive để symbolicate lỗi đúng phiên bản như thế nào?
Một bản Android release bị crash do lớp dùng qua reflection bị loại bỏ trong minification, bạn sẽ kiểm tra R8/ProGuard và quy tắc giữ lớp của thư viện ra sao?
Một native module chỉ lỗi trên thiết bị chạy kiến trúc CPU cụ thể; bạn sẽ kiểm tra ABI, thư viện nhị phân đi kèm và cấu hình đóng gói Android như thế nào?
Một bản build Android tải được thư viện native nhưng bị UnsatisfiedLinkError lúc chạy; bạn sẽ điều tra tên thư viện, ABI và cách đóng gói .so theo trình tự nào?
Khi iOS build thất bại sau khi nâng phiên bản một SDK native, bạn sẽ kiểm tra cấu hình deployment target, CocoaPods và Xcode toolchain ra sao?
Một dự án có nhiều product flavors Android và build configurations iOS; bạn sẽ tổ chức endpoint, bundle identifier và tên ứng dụng mà không lộ bí mật trong client như thế nào?
Khi hai bản staging và production cùng cài trên một thiết bị, bạn sẽ cấu hình applicationId hoặc bundle identifier riêng và tài nguyên push phù hợp ra sao?
Khi thêm quyền camera vào AndroidManifest.xml mà APK release vẫn thiếu quyền, bạn sẽ kiểm tra manifest merge, product flavor và artifact cuối cùng như thế nào?
Một ứng dụng iOS có push notification trên debug nhưng không nhận trong TestFlight; bạn sẽ đối chiếu APNs environment, entitlements và provisioning profile ra sao?
Khi tích hợp Firebase Cloud Messaging với APNs, bạn sẽ kiểm tra đường đăng ký token, cấu hình từng nền tảng và vòng đời token thay đổi như thế nào?
Một module native phải nhận cấu hình khi khởi động nhưng file secrets bị đưa vào bundle; bạn sẽ tách thông tin công khai ở client với bí mật chỉ lưu phía server ra sao?
Khi Android Gradle build chậm sau khi thêm nhiều module native, bạn sẽ đo thời gian từng task, dependency và cấu hình cache trước khi thay đổi toolchain ra sao?
Một dự án React Native có một thư viện native yêu cầu phiên bản SDK Android khác; bạn sẽ lập ma trận tương thích và điều chỉnh dependency mà không phá các plugin còn lại ra sao?
Một phiên bản iOS có lỗi chỉ xuất hiện trong archive release vì cấu hình compiler khác debug, bạn sẽ tái hiện bằng bản phát hành thử và thu thập log ra sao?
Khi chuyển một thư viện sang New Architecture, bạn sẽ lập kế hoạch dual support cho ứng dụng dùng phiên bản React Native khác nhau và kiểm tra đường fallback như thế nào?
Một package TurboModule chạy trên Android nhưng không liên kết được trên iOS; bạn sẽ kiểm tra khai báo Codegen, podspec, autolinking và quá trình build thế nào?
Một native component Fabric được đóng gói làm thư viện nhưng mất sự kiện trên bản release; bạn sẽ kiểm tra đặc tả event, generated artifacts và registration tương ứng ra sao?
Khi một SDK native có giấy phép và điều khoản phân phối riêng, bạn sẽ kiểm tra nghĩa vụ đóng gói và khai báo ứng dụng trên từng store trước khi phát hành ra sao?
Một build Android đã ký được cho thiết bị thử nhưng bị từ chối upload lên Play Console; bạn sẽ phân biệt key ký, applicationId, versionCode và yêu cầu gói phát hành ra sao?
Một bản Android App Bundle hoạt động trên máy thử nhưng crash ở nhóm thiết bị tải split khác; bạn sẽ kiểm thử bản phân phối từ store và ma trận ABI như thế nào?
Một ứng dụng iOS có archive hợp lệ nhưng không xuất bản qua TestFlight được; bạn sẽ kiểm tra signing, bundle ID, phiên bản build và cấu hình capability theo bước nào?
Khi cập nhật một bản React Native có thay đổi mã native, bạn sẽ đánh giá giới hạn của cập nhật OTA so với yêu cầu phát hành binary mới lên store như thế nào?
Một bản OTA chứa mã JavaScript gọi phương thức TurboModule chưa có trong ứng dụng cài đặt cũ; bạn sẽ dùng ràng buộc runtime version và kiểm tra tương thích thế nào?
Một đợt phát hành mới đổi schema dữ liệu lưu cục bộ và API native cùng lúc; bạn sẽ thiết kế migration và kiểm thử nâng cấp từ nhiều phiên bản đã phát hành ra sao?
Khi đẩy bản thử nghiệm nội bộ lên cả iOS và Android, bạn sẽ thu thập crash, log và phản hồi có gắn mã build để so sánh hai nền tảng như thế nào?
Một chức năng chỉ có trên iOS được bật qua feature flag ở Android do cấu hình sai; bạn sẽ kiểm soát kiểm tra khả năng thiết bị và cờ tính năng ở nhiều lớp ra sao?
Một nhóm kiểm thử phần xử lý JavaScript của module bằng mock nhưng bỏ qua native behavior; bạn sẽ xác định các kiểm thử integration và device test cần bổ sung như thế nào?
Bạn sẽ viết hợp đồng kiểm thử cho TurboModule để phát hiện sai tên phương thức, khác kiểu tham số và hành vi Promise giữa Swift với Kotlin như thế nào?
Một native component có props hoạt động đúng trong unit test nhưng không cập nhật trên thiết bị; bạn sẽ xây dựng test theo sự kiện và thay đổi prop với Fabric như thế nào?
Khi kiểm thử quyền camera, bạn sẽ tạo kịch bản quyền chưa hỏi, đã cấp, bị từ chối và bị thay đổi trong Settings trên thiết bị thật như thế nào?
Một tác vụ nền chạy đúng khi app mở nhưng không chạy sau khi hệ điều hành dừng tiến trình; bạn sẽ thiết kế thử nghiệm phù hợp chính sách Android/iOS thay vì giả định runtime luôn tồn tại ra sao?
Một tính năng GPS dùng dữ liệu thực trong bài kiểm thử và làm kết quả khác nhau theo địa điểm; bạn sẽ phân tách dữ liệu giả lập với phần thử nghiệm thiết bị thật như thế nào?
Một bản release phát sinh lỗi chỉ ở máy cấu hình thấp; bạn sẽ thiết lập bộ kiểm thử startup, memory pressure, chuyển nền và phục hồi với log có thể đối chiếu ra sao?
Bạn sẽ lập CI cho React Native để kiểm tra TypeScript, unit test, Android build, iOS build, dependency native và thông tin ký phát hành mà không đưa secrets vào log như thế nào?
Khi một bản mới tăng crash rate sau triển khai theo giai đoạn, bạn sẽ xác định tiêu chí tạm dừng rollout, rollback tính năng và xử lý các thay đổi native không thể OTA như thế nào?
Một ứng dụng lưu log native chứa access token và tọa độ chính xác của người dùng; bạn sẽ thiết kế lọc dữ liệu nhạy cảm, mức log và chính sách thu thập khi điều tra lỗi ra sao?
Trước khi phát hành tính năng đọc dữ liệu sức khỏe hoặc cảm biến, bạn sẽ kiểm tra các quyền tối thiểu, giải thích mục đích và khả năng thu hồi dữ liệu người dùng như thế nào?
Khi có thông báo từ store về yêu cầu quyền hoặc SDK mới, bạn sẽ xác định tác động lên manifest, Info.plist, bản build và bộ kiểm thử trước khi triển khai tiếp như thế nào?
