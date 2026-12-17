# Hệ sinh thái Android, iOS và vai trò của SDK nền tảng

## Mục tiêu học tập

Sau bài này, bạn có thể:

- Phân biệt **hệ điều hành**, **SDK**, **framework/thư viện**, **công cụ phát triển** và **dịch vụ phân phối** trong hệ sinh thái ứng dụng di động.
- Mô tả những thành phần quan trọng của Android và iOS, cũng như các điểm khác nhau ảnh hưởng đến thiết kế ứng dụng.
- Giải thích vì sao ứng dụng phải sử dụng API nền tảng khi làm việc với vòng đời, quyền truy cập, dữ liệu ngoại tuyến và tác vụ nền.
- Xác định những trường hợp cần mã gốc (native) ngay cả khi dự án sử dụng Flutter, React Native hoặc Kotlin Multiplatform.

## 1. Một hệ sinh thái di động bao gồm những gì?

Một ứng dụng di động không hoạt động độc lập. Nó chạy trong hệ điều hành, chịu giới hạn về tài nguyên và quyền riêng tư, tương tác với phần cứng thông qua API, được xây dựng bằng bộ công cụ phát triển và thường được phân phối qua một kênh có quy tắc riêng.

Có thể nhìn hệ sinh thái theo các lớp:

~~~mermaid
flowchart TB
    A["Mã ứng dụng: giao diện, nghiệp vụ, dữ liệu"] --> B["API / framework tại thời điểm chạy"]
    B --> C["Hệ điều hành: vòng đời, quyền, tiến trình, lưu trữ"]
    C --> D["Phần cứng: camera, GPS, cảm biến, mạng"]
    E["IDE + SDK + công cụ build / kiểm thử"] -->|"Biên dịch và đóng gói"| F["Gói ứng dụng đã ký"]
    F -->|"Cài đặt"| A
    G["Kho ứng dụng và dịch vụ phân phối"] -->|"Phát hành / cập nhật"| F
~~~

Sơ đồ mang tính khái niệm: **SDK hỗ trợ lập trình và xây dựng ứng dụng**, còn **API/framework hiện diện trên thiết bị** mới xử lý lời gọi khi ứng dụng chạy. Một SDK có thể kèm cả thư viện, tài liệu, công cụ và thành phần mô phỏng. Không phải mọi API trong ứng dụng đều thuộc SDK của hệ điều hành: ứng dụng còn có thể dùng thư viện mã nguồn mở hoặc SDK của dịch vụ bên thứ ba.

Ví dụ, một ứng dụng đặt lịch khám cần API của hệ điều hành để hiển thị thông báo, đọc lịch (nếu người dùng cho phép) hoặc lưu dữ liệu cục bộ. Dịch vụ đặt lịch ở máy chủ và thư viện kết nối máy chủ là các thành phần riêng. Việc tích hợp một thư viện thông báo không làm mất yêu cầu cấp quyền hay hạn chế chạy nền do hệ điều hành áp đặt.

## 2. Hệ sinh thái Android

Android là nền tảng di động xây dựng trên nhân Linux, với hệ điều hành, bộ API ứng dụng, công cụ phát triển và mạng lưới thiết bị từ nhiều nhà sản xuất. Phần lõi **Android Open Source Project (AOSP)** là mã nguồn mở; thiết bị thương mại có thể bổ sung giao diện, dịch vụ và chính sách do nhà sản xuất quyết định.

Các thành phần người làm ứng dụng cần nhận diện:

| Thành phần | Vai trò trong dự án Android |
| --- | --- |
| Android OS và Android framework | Cung cấp cơ chế quản lý tiến trình, Activity, quyền, thông báo, tài nguyên, cảm biến và API hệ thống. |
| Android SDK | Cung cấp API để biên dịch cùng công cụ như build tools, platform tools và nền tảng API cho các phiên bản Android. |
| Android Studio và Gradle | IDE và hệ thống xây dựng: chỉnh sửa, phân tích, chạy, kiểm thử, cấu hình biến thể và đóng gói. |
| Kotlin hoặc Java | Ngôn ngữ phổ biến để viết ứng dụng Android; Kotlin thường là lựa chọn chính cho dự án mới. |
| Android Jetpack | Tập hợp thư viện hỗ trợ kiến trúc, vòng đời, điều hướng, lưu trữ và giao diện; ví dụ Compose, Room, WorkManager. |
| Google Play services / Firebase | Các SDK, dịch vụ tùy chọn nằm ngoài phần lõi AOSP; tính sẵn có và phụ thuộc cần được kiểm tra theo thiết bị, khu vực hoặc kênh phân phối. |
| Google Play và các kênh khác | Phân phối ứng dụng, cập nhật, thu thập thông tin phát hành; quy định của từng kênh có thể khác nhau. |

### Đặc trưng kỹ thuật đáng lưu ý

**Đa dạng thiết bị.** Ứng dụng có thể chạy trên nhiều kích thước màn hình, cấu hình phần cứng, phiên bản Android và biến thể của nhà sản xuất. Vì vậy, cần kiểm thử tính tương thích, khả năng xoay màn hình, trạng thái bộ nhớ thấp và những tính năng phần cứng có thể không tồn tại.

**Thành phần ứng dụng.** Activity thường quản lý một điểm tương tác giao diện; Service, BroadcastReceiver và ContentProvider phục vụ các mục đích khác. Hệ điều hành quản lý tiến trình và có thể kết thúc tiến trình ứng dụng để thu hồi tài nguyên. Không nên coi một Activity hay một biến trong bộ nhớ là nơi lưu trạng thái bền vững.

**Quản lý phiên bản API.** Trong một dự án Android:

- **compileSdk** quyết định tập API mà mã được biên dịch tham chiếu.
- **minSdk** chỉ ra mức API tối thiểu ứng dụng hỗ trợ.
- **targetSdk** thể hiện mức API mà ứng dụng hướng tới và có thể kích hoạt các quy tắc hành vi, bảo mật hoặc tương thích mới.

Ba giá trị này giải quyết các vấn đề khác nhau. Việc biên dịch thành công với API mới **không đảm bảo** API ấy tồn tại trên mọi thiết bị đạt minSdk; mã vẫn phải kiểm tra phiên bản hoặc sử dụng phương án tương thích. Yêu cầu phiên bản khi đưa ứng dụng lên cửa hàng có thể được cập nhật theo thời gian.

**Đóng gói và phát hành.** APK là định dạng gói có thể cài trên thiết bị Android; Android App Bundle (AAB) thường được dùng làm đầu vào phân phối qua Google Play. Khâu ký số, cấu hình bản phát hành, quyền trong manifest và chính sách kênh phân phối là một phần của công việc phát hành.

## 3. Hệ sinh thái iOS

iOS là hệ điều hành do Apple phát triển cho iPhone. Apple quản lý chặt chẽ mối quan hệ giữa phần cứng, hệ điều hành, API hệ thống, công cụ xây dựng và các điều kiện phân phối. Điều này giúp phạm vi thiết bị tương đối tập trung, nhưng ứng dụng vẫn cần xử lý sự khác biệt về kích thước màn hình, thế hệ thiết bị và phiên bản iOS.

| Thành phần | Vai trò trong dự án iOS |
| --- | --- |
| iOS và system frameworks | Cung cấp vòng đời ứng dụng, giao diện, thông báo, lưu trữ, cảm biến, mạng và các dịch vụ hệ thống. |
| iOS SDK | Gồm những framework/API, header hoặc module, công cụ và tài nguyên cần thiết để xây dựng ứng dụng cho iOS. |
| Xcode | IDE và chuỗi công cụ để viết mã, chạy Simulator, phân tích lỗi, kiểm thử, ký và lưu trữ bản phát hành. |
| Swift hoặc Objective-C | Ngôn ngữ lập trình ứng dụng; Swift là lựa chọn phổ biến cho mã mới. |
| SwiftUI và UIKit | Hai hướng xây dựng giao diện bằng framework Apple; có thể kết hợp khi cần. |
| Keychain, Core Data, SwiftData, BackgroundTasks, UserNotifications | Ví dụ về các API/framework phục vụ lưu bí mật, dữ liệu, lịch tác vụ nền và thông báo; mức hỗ trợ tùy phiên bản iOS. |
| App Store và các hình thức phân phối được phép | Phát hành và cập nhật dựa trên cơ chế ký, provisioning, entitlement và quy định áp dụng cho phương thức phân phối. |

### Đặc trưng kỹ thuật đáng lưu ý

**Quyền và sandbox.** Mỗi ứng dụng có không gian dữ liệu và giới hạn truy cập riêng. Một số chức năng nhạy cảm đòi hỏi mô tả mục đích sử dụng trong cấu hình ứng dụng và yêu cầu cấp quyền khi chạy. Entitlement cho phép sử dụng những năng lực nhất định trong phạm vi ứng dụng được cấp, không đồng nghĩa với việc mọi quyền truy cập của người dùng đã được chấp thuận.

**Vòng đời ứng dụng và cảnh giao diện.** Trong ứng dụng hiện đại, SwiftUI có thể biểu diễn vòng đời bằng App, Scene và scenePhase. Khi ứng dụng rời màn hình, hệ điều hành có thể đưa ứng dụng vào nền, tạm dừng hoặc kết thúc tiến trình tùy tình huống. Không nên giả định tác vụ sẽ tiếp tục chạy vô thời hạn sau khi người dùng chuyển sang ứng dụng khác.

**Tương thích SDK và hệ điều hành.** Phiên bản Xcode/iOS SDK quyết định API mà dự án có thể biên dịch. **Deployment target** là phiên bản iOS tối thiểu được hỗ trợ. Các tính năng chỉ xuất hiện ở bản iOS mới cần kiểm tra khả dụng ở thời điểm chạy (ví dụ bằng kiểm tra availability) hoặc cung cấp cách xử lý khác.

**Phát hành.** Bản build iOS cần mã nhận diện ứng dụng, ký hợp lệ, cấu hình năng lực phù hợp và quy trình phát hành theo kênh được chọn. Simulator hỗ trợ phát triển nhanh nhưng không thay thế kiểm thử trên thiết bị thật, nhất là với camera, cảm biến, hiệu năng và hành vi chạy nền.

## 4. Android và iOS: giống mục tiêu, khác hợp đồng hệ thống

| Khía cạnh | Android | iOS |
| --- | --- | --- |
| Môi trường phát triển gốc | Android Studio, Android SDK, Gradle | Xcode, iOS SDK, công cụ build của Apple |
| Ngôn ngữ thường dùng | Kotlin, Java | Swift, Objective-C |
| Xây dựng UI | Jetpack Compose hoặc hệ thống View | SwiftUI hoặc UIKit |
| Vòng đời ứng dụng | Activity và tiến trình do Android quản lý; thư viện Jetpack hỗ trợ lifecycle | App/Scene và trạng thái ứng dụng do iOS quản lý |
| Quyền riêng tư | Manifest và yêu cầu quyền khi chạy đối với các nhóm quyền cần thiết; quyền truy cập dữ liệu ngày càng được giới hạn theo phạm vi | Khai báo mục đích sử dụng, gọi API xin quyền, sandbox và entitlement cho một số năng lực |
| Dữ liệu cục bộ | File theo phạm vi ứng dụng, SQLite, Room, DataStore, Keystore | File trong sandbox, SQLite, Core Data/SwiftData, Keychain |
| Công việc trì hoãn | WorkManager cho công việc có thể trì hoãn và cần độ tin cậy theo điều kiện | BackgroundTasks và các chế độ chạy nền được hệ điều hành cho phép |
| Thông báo đẩy | Thường dùng Firebase Cloud Messaging (FCM) với các phụ thuộc dịch vụ tương ứng | Apple Push Notification service (APNs) |

Không nên diễn giải bảng này như phép thay tên một-một. Chẳng hạn WorkManager và BGTaskScheduler có chính sách lập lịch, thời điểm thực thi và giới hạn khác nhau. Một yêu cầu nghiệp vụ chung có thể cần **hai thiết kế thực thi** khác nhau.

## 5. SDK nền tảng thực sự làm gì?

SDK (*Software Development Kit*) là bộ công cụ dành cho người phát triển phần mềm trên một nền tảng. Trong ứng dụng di động, SDK giúp chuyển yêu cầu sản phẩm thành lời gọi hệ thống, bản build có thể chạy và quy trình kiểm thử/phát hành.

### 5.1. Cung cấp hợp đồng API với hệ điều hành

Thay vì truy cập trực tiếp phần cứng, ứng dụng gọi API được hệ điều hành công bố. Ví dụ:

- Camera: Android có API camera của hệ thống và thư viện Jetpack CameraX; iOS có AVFoundation cùng những API chọn ảnh phù hợp.
- Vị trí: Android có LocationManager hoặc SDK vị trí phù hợp với thiết bị; iOS có Core Location.
- Thông báo: Android có NotificationManager và các API liên quan; iOS có UserNotifications.
- Kết nối mạng: Android có API mạng và thư viện HTTP tùy chọn; iOS có URLSession và Network framework.
- Lưu bí mật: Android Keystore bảo vệ khóa mật mã; iOS Keychain lưu thông tin bí mật trong phạm vi và chính sách truy cập của hệ thống.

API công khai không đồng nghĩa với quyền truy cập vô điều kiện. Mỗi lời gọi còn chịu ràng buộc về phiên bản hệ điều hành, trạng thái ứng dụng, quyền người dùng và khả năng phần cứng.

### 5.2. Hỗ trợ biên dịch, đóng gói và gỡ lỗi

SDK và chuỗi công cụ đi kèm thực hiện những việc như kiểm tra API, biên dịch, liên kết thư viện, tạo gói, ký ứng dụng, cài trên thiết bị hoặc máy mô phỏng và thu thập nhật ký lỗi. IDE giúp điều phối các bước ấy nhưng **IDE không phải là SDK**, cũng như SDK không phải một kho thư viện bên thứ ba.

### 5.3. Giúp phát triển đúng chuẩn và tương thích

SDK chính thức cho biết cách giao tiếp với hệ thống qua API được hỗ trợ. Với API có giới hạn phiên bản, người phát triển cần kiểm tra khả dụng, xử lý trường hợp người dùng từ chối quyền và thử nghiệm trên hệ điều hành thấp nhất dự định hỗ trợ.

Ví dụ đơn giản: tính năng chụp ảnh có thể hoạt động trong máy mô phỏng, nhưng sẽ thất bại trên thiết bị không có camera phù hợp, khi người dùng từ chối quyền, hoặc khi ứng dụng giả định đường dẫn tệp có thể được mọi ứng dụng khác truy cập. Việc chọn đúng API, quản lý kết quả và có phương án thay thế đều thuộc thiết kế ứng dụng.

## 6. Bốn chủ đề mà ứng dụng bắt buộc phải tôn trọng hệ điều hành

### 6.1. Vòng đời và trạng thái

Người dùng có thể nhận cuộc gọi, khóa màn hình, chuyển ứng dụng hoặc xoay thiết bị giữa lúc điền biểu mẫu. Android/iOS có thể tạo lại giao diện hoặc kết thúc tiến trình khi cần tài nguyên.

Thiết kế nên phân biệt:

1. **Trạng thái giao diện ngắn hạn:** vị trí cuộn, lựa chọn tab, dữ liệu đang nhập.
2. **Trạng thái nghiệp vụ cần khôi phục:** bản nháp biểu mẫu, mã công việc, bước xử lý hiện tại.
3. **Dữ liệu bền vững:** thông tin đã lưu, hàng đợi đồng bộ, tệp đính kèm.

Trạng thái quan trọng cần được lưu đúng thời điểm vào nơi bền vững. Không nên dựa vào một callback kết thúc ứng dụng để lưu toàn bộ dữ liệu: callback đó có thể không được gọi khi hệ thống chấm dứt tiến trình.

### 6.2. Quyền truy cập và riêng tư

Ứng dụng chỉ nên xin quyền tương ứng với thao tác mà người dùng hiểu rõ. Luồng xử lý an toàn là: giải thích lợi ích → kiểm tra quyền hiện có → yêu cầu qua API nền tảng nếu cần → xử lý cả trường hợp đồng ý, từ chối hoặc quyền bị thu hồi.

Ví dụ, tính năng đính kèm ảnh có thể sử dụng bộ chọn ảnh của hệ thống, tránh yêu cầu quyền truy cập toàn bộ thư viện nếu nhu cầu chỉ là chọn một vài ảnh. Với camera, vị trí hoặc micro, từng nền tảng có quy định và API xin quyền riêng. Không được coi cấu hình manifest hoặc Info.plist là bằng chứng người dùng đã cấp quyền.

### 6.3. Lưu trữ ngoại tuyến

Một ứng dụng hỗ trợ ngoại tuyến cần định nghĩa rõ dữ liệu nào được lưu trên máy, dữ liệu nào chỉ lưu trên máy chủ và cách xử lý xung đột khi kết nối trở lại.

- Dùng cơ sở dữ liệu hoặc tệp trong phạm vi ứng dụng cho bản nháp, cấu hình và dữ liệu cần truy cập khi mất mạng.
- Không lưu token hoặc khóa bí mật dạng văn bản thuần trong tệp cấu hình; dùng cơ chế bảo vệ phù hợp như Keychain hoặc giải pháp dựa trên Android Keystore.
- Ghi thay đổi vào hàng đợi có định danh riêng; khi đồng bộ, phía máy chủ nên xử lý yêu cầu lặp an toàn.
- Tính đến việc dữ liệu cục bộ có thể bị xóa khi gỡ ứng dụng, thiết bị thiếu dung lượng hoặc người dùng thay đổi trạng thái đăng nhập.

Ngoại tuyến không chỉ là lưu một bản cache: ứng dụng phải cho người dùng biết bản ghi đã lưu cục bộ, đang chờ gửi hay đã được máy chủ xác nhận.

### 6.4. Tác vụ nền

Khi màn hình ứng dụng không còn hoạt động, hệ điều hành ưu tiên pin, bộ nhớ và riêng tư. Tác vụ đồng bộ có thể phải chờ điều kiện phù hợp, bị trì hoãn hoặc bị ngắt; ứng dụng không thể tự cam kết thời điểm chính xác chỉ bằng cách đặt lịch trong mã.

- Trên Android, WorkManager phù hợp cho nhiều công việc có thể trì hoãn và cần chạy bền bỉ theo ràng buộc như có mạng. Một số công việc cần cơ chế khác tùy mục đích và quy định hiện hành.
- Trên iOS, BackgroundTasks cho phép đăng ký một số tác vụ được hệ thống lập lịch; ứng dụng phải cấu hình loại tác vụ đúng và chuẩn bị cho khả năng thời điểm chạy không xác định.
- Với cả hai, cần thiết kế thao tác có thể chạy lại, lưu tiến độ, áp dụng giới hạn thử lại và đồng bộ khi ứng dụng được mở trở lại.

Nếu yêu cầu sản phẩm là “gửi ảnh ngay khi kỹ thuật viên bấm hoàn tất”, hãy ưu tiên thực hiện khi ứng dụng còn hoạt động và có mạng. Cơ chế chạy nền giúp hoàn tất hoặc thử lại về sau, không bảo đảm truyền ngay trong mọi trạng thái thiết bị.

## 7. Ví dụ xuyên suốt: ứng dụng kiểm tra thiết bị tại hiện trường

Giả sử nhóm xây dựng ứng dụng cho nhân viên kỹ thuật, cần **chụp ảnh tình trạng thiết bị, ghi nhận kết quả kiểm tra khi mất mạng và đồng bộ về máy chủ**. Nhìn theo SDK sẽ giúp chuyển yêu cầu thành các quyết định cụ thể:

| Nhu cầu nghiệp vụ | Quyết định thiết kế | Điểm phụ thuộc nền tảng |
| --- | --- | --- |
| Chụp ảnh hư hỏng | Mở giao diện camera/chọn ảnh, kiểm tra kết quả, lưu tệp đúng phạm vi truy cập | Camera API, bộ chọn ảnh, quyền và URI/URL tệp |
| Điền biểu mẫu khi mất mạng | Lưu bản nháp vào cơ sở dữ liệu cục bộ ngay sau thay đổi quan trọng | Room/SQLite hoặc Core Data/SwiftData/SQLite |
| Thoát ứng dụng rồi mở lại | Khôi phục bản nháp theo mã phiếu kiểm tra | Vòng đời và lưu trữ bền vững |
| Tự đồng bộ khi có kết nối | Ghi hàng đợi, thử lại có giới hạn, giữ mã yêu cầu duy nhất | WorkManager hoặc API BackgroundTasks tùy thiết bị |
| Bảo vệ dữ liệu đăng nhập | Dùng cơ chế bảo vệ bí mật; xóa phiên khi đăng xuất | Android Keystore và cơ chế bảo mật liên quan, hoặc iOS Keychain |
| Báo kết quả cho người dùng | Hiển thị trạng thái “Chưa đồng bộ”, “Đang gửi”, “Đã đồng bộ”, “Cần xử lý” | UI và thông báo qua API phù hợp |

Một luồng xử lý có thể được mô tả như sau:

~~~mermaid
flowchart TD
    A["Nhân viên tạo phiếu kiểm tra"] --> B["Lưu bản nháp + ảnh vào bộ nhớ ứng dụng"]
    B --> C["Đưa yêu cầu vào hàng đợi đồng bộ"]
    C --> D{"Có kết nối và điều kiện cho phép?"}
    D -->|Chưa| E["Giữ trạng thái chờ; thử lại sau"]
    E --> D
    D -->|Có| F["Gửi yêu cầu có mã định danh"]
    F --> G{"Máy chủ xác nhận?"}
    G -->|Có| H["Đánh dấu đã đồng bộ"]
    G -->|Chưa| I["Lưu lỗi và lên lịch thử lại phù hợp"]
    I --> D
~~~

Những điều cần thống nhất với đội máy chủ: ảnh và dữ liệu biểu mẫu có được gửi trong một giao dịch hay nhiều bước; máy chủ xử lý thế nào khi nhận cùng một yêu cầu hai lần; cách xác định bản ghi mới nhất; khi nào cảnh báo xung đột để người dùng quyết định. Các câu trả lời này ảnh hưởng đến thiết kế ứng dụng không kém lựa chọn framework UI.

**Thử tình huống:** Nhân viên nhập biểu mẫu, tắt mạng, chụp hai ảnh, chuyển sang ứng dụng khác và quay lại sau khi bật mạng. Kết quả mong đợi là bản nháp và ảnh vẫn còn, mỗi phiếu có trạng thái đồng bộ quan sát được và máy chủ không tạo hai phiếu trùng nhau khi ứng dụng gửi lại.

## 8. SDK nền tảng trong dự án đa nền tảng

Giải pháp đa nền tảng giúp dùng chung một phần mã nguồn, nhưng phần lớn tính năng liên quan đến thiết bị vẫn kết thúc tại API Android hoặc iOS.

| Hướng tiếp cận | Mã có thể chia sẻ | Khi nào phải quan tâm SDK gốc? |
| --- | --- | --- |
| Android/iOS native | Chủ yếu là ý tưởng kiến trúc và hợp đồng API của máy chủ; mã giao diện và tích hợp được viết riêng | Trực tiếp trong từng màn hình, quyền, vòng đời, thiết bị và phát hành |
| Flutter | Nhiều mã giao diện, trạng thái và nghiệp vụ bằng Dart | Khi plugin thiếu tính năng, API mới chưa được hỗ trợ hoặc cần xử lý riêng Android/iOS |
| React Native | Nhiều logic và giao diện khai báo bằng JavaScript/TypeScript | Khi tích hợp native module, thư viện thiết bị, quyền hay xử lý nền |
| Kotlin Multiplatform | Thường dùng chung mô hình dữ liệu và logic nghiệp vụ; giao diện có thể dùng chung hoặc viết riêng tùy kiến trúc | Khi truy cập API đặc thù nền tảng hoặc phát triển UI/tích hợp gốc |

Lựa chọn phụ thuộc vào ưu tiên dự án:

- **Ưu tiên native** khi phụ thuộc sâu vào API thiết bị mới, yêu cầu tích hợp đặc thù, cần tối ưu hành vi hoặc trải nghiệm riêng của từng nền tảng.
- **Cân nhắc Flutter/React Native** khi hai ứng dụng có luồng giao diện tương tự, cần chia sẻ nhiều mã UI và hệ sinh thái plugin đã đáp ứng các chức năng thiết yếu.
- **Cân nhắc Kotlin Multiplatform** khi muốn chia sẻ nghiệp vụ và dữ liệu nhưng duy trì quyền chọn giao diện/tích hợp phù hợp mỗi nền tảng.

Trước khi quyết định, hãy thử một **mẫu chạy thật** gồm tính năng khó nhất của sản phẩm: xin quyền, gọi camera, lưu ngoại tuyến, đồng bộ chạy nền, kiểm thử trên Android/iOS và tạo bản build phát hành. Tổng chi phí bảo trì các cầu nối API gốc quan trọng hơn tỷ lệ mã dùng chung trên giấy.

## 9. Quy trình phát triển gắn với SDK

Một quy trình ứng dụng di động thường đi qua các bước:

1. **Xác định phiên bản đích và khả năng thiết bị:** lựa chọn minSdk/deployment target, kiểm tra tính năng và điều kiện hỗ trợ.
2. **Thiết kế giao diện và kiến trúc dữ liệu:** tách giao diện, trạng thái, nghiệp vụ và lớp giao tiếp nền tảng để dễ kiểm thử.
3. **Tích hợp API hệ thống:** quyền, camera, thông báo, lưu trữ, nền, mạng; luôn có nhánh xử lý lỗi hoặc từ chối quyền.
4. **Kiểm thử theo trạng thái thực:** mạng chập chờn, gián đoạn ứng dụng, cạn dung lượng, thay đổi quyền, nâng cấp phiên bản hệ điều hành, thiết bị cấu hình thấp.
5. **Đóng gói và ký bản phát hành:** kiểm tra cấu hình build, định danh ứng dụng, quyền, bảo mật, metadata và các điều kiện của kênh phân phối.
6. **Quan sát sau phát hành:** theo dõi lỗi/crash, hành vi hiệu năng, phản hồi người dùng, cập nhật SDK và thay đổi chính sách nền tảng.

Máy mô phỏng giúp thử chức năng thường xuyên, nhưng các ca liên quan tới phần cứng thật, quyền hệ thống, độ ổn định mạng, tiêu thụ pin và tác vụ nền phải được kiểm tra trên thiết bị thật. Việc kiểm thử nên bao gồm cả phiên bản hệ điều hành cũ nhất mà dự án cam kết hỗ trợ.

## 10. Những nhầm lẫn thường gặp

**“Có SDK là có quyền dùng mọi chức năng.”** Sai. SDK cung cấp giao diện lập trình; hệ điều hành mới là nơi đánh giá quyền, tính khả dụng và trạng thái thực thi.

**“Ứng dụng đang chạy nền thì bộ đếm giờ vẫn chạy đúng lịch.”** Không thể giả định. Cả Android và iOS đều có thể trì hoãn, tạm dừng hoặc kết thúc tác vụ tùy chính sách năng lượng và loại công việc.

**“Tăng compileSdk hoặc nâng Xcode sẽ làm API mới hoạt động trên hệ điều hành cũ.”** Sai. Khả năng tương thích khi chạy phải được kiểm tra riêng, thông qua điều kiện phiên bản và phương án thay thế.

**“Dùng Flutter hay React Native là không cần biết Android/iOS SDK.”** Sai. Quyền, thông báo, camera, trạng thái nền, đóng gói và ký vẫn gắn với hệ điều hành.

**“Đã lưu vào cache thì ứng dụng hỗ trợ ngoại tuyến.”** Chưa đủ. Cần khả năng sửa dữ liệu, khôi phục, quản lý hàng đợi, giải quyết xung đột và hiển thị kết quả đồng bộ một cách rõ ràng.

## 11. Tự kiểm tra kiến thức

**Câu 1.** Vì sao một tính năng được biên dịch thành công bằng Android SDK mới vẫn có thể không chạy trên điện thoại Android cũ?

**Câu 2.** Khi người dùng từ chối quyền truy cập camera, ứng dụng nên làm gì? Việc thêm khai báo quyền vào cấu hình ứng dụng có giải quyết được không?

**Câu 3.** Một ứng dụng ghi biên bản ngoại tuyến cần những thành phần nào ngoài cơ sở dữ liệu cục bộ để đồng bộ an toàn?

**Câu 4.** Vì sao nhóm dùng một framework đa nền tảng vẫn cần thử nghiệm tác vụ nền riêng cho Android và iOS?

<details>
<summary>Gợi ý tự đối chiếu</summary>

1. SDK dùng để biên dịch có thể chứa API mà phiên bản hệ điều hành trên thiết bị không cung cấp. Cần kiểm tra khả dụng và xử lý tương thích.
2. Cần phản hồi rõ ràng, cho phép thử lại hoặc cung cấp phương án khác tùy nghiệp vụ; khai báo quyền không thay thế sự đồng ý của người dùng.
3. Cần trạng thái bản ghi, hàng đợi, cơ chế thử lại, định danh yêu cầu chống tạo trùng, xử lý xung đột và phản hồi kết quả cho người dùng.
4. Hai hệ điều hành có cơ chế lập lịch, giới hạn thời gian và điều kiện thực thi khác nhau; framework chung không thể bảo đảm hành vi nền đồng nhất.

</details>

## Kết luận

Android và iOS cùng cung cấp nền tảng để xây dựng ứng dụng di động, nhưng khác nhau ở công cụ, vòng đời, chính sách quyền, cách chạy nền và quy trình phát hành. **SDK là cầu nối chính thức giữa mã ứng dụng và các khả năng của nền tảng**, đồng thời hỗ trợ xây dựng, thử nghiệm và đóng gói. Hiểu các hợp đồng này từ đầu giúp ứng dụng ổn định khi bị gián đoạn, an toàn khi xử lý dữ liệu và dễ chọn giữa phát triển native với giải pháp đa nền tảng.
