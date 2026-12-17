# Đánh giá nhu cầu truy cập API thiết bị và tích hợp hệ điều hành

## 1. Vì sao phải đánh giá trước khi chọn công nghệ?

Khi phát triển ứng dụng di động, một màn hình có thể được dựng bằng nhiều công nghệ, nhưng khả năng **tương tác với phần cứng, dịch vụ hệ điều hành và các trạng thái chạy của ứng dụng** lại khác nhau. Ứng dụng cần đọc vị trí trong lúc người dùng mở màn hình bản đồ có yêu cầu kỹ thuật khác hẳn ứng dụng phải theo dõi một chuyến giao hàng khi màn hình đã tắt. Tương tự, hiển thị ảnh từ thư viện khác với điều khiển máy ảnh theo thời gian thực hoặc tích hợp một thiết bị Bluetooth Low Energy (BLE) có giao thức riêng.

Trong chương **Lựa chọn công nghệ** của module *Phát triển ứng dụng di động (MOBILE_APPLICATION_DEVELOPMENT)*, việc đánh giá API thiết bị là một bước quyết định giữa **SDK gốc Android/iOS** và các hướng đa nền tảng như Flutter, React Native hoặc Kotlin Multiplatform. Quyết định này còn liên quan đến vòng đời ứng dụng, cấp quyền, lưu trữ ngoại tuyến, tác vụ nền, khả năng kiểm thử và quy trình phát hành trên kho ứng dụng.

Sau bài này, người học có thể:

- Chuyển yêu cầu sản phẩm thành danh mục khả năng thiết bị và tích hợp hệ điều hành có thể kiểm chứng.
- Xác định các ràng buộc thực tế về quyền riêng tư, trạng thái ứng dụng, thời gian chạy nền và phân phối ứng dụng.
- So sánh mức hỗ trợ của giải pháp native và đa nền tảng dựa trên bằng chứng từ SDK, thư viện và thử nghiệm.
- Lập đề xuất công nghệ kèm phương án dự phòng, rủi ro, chi phí bảo trì và tiêu chí chấp nhận.

## 2. Phân biệt những loại tích hợp

**API thiết bị** là giao diện do hệ điều hành hoặc SDK cung cấp để truy cập camera, vị trí, cảm biến, Bluetooth, NFC, sinh trắc học, tệp cục bộ và các khả năng khác. **Tích hợp hệ điều hành** là việc dùng các cơ chế mà Android/iOS quản lý, ví dụ thông báo, deep link, chia sẻ dữ liệu, widget, tiện ích mở rộng, tác vụ nền hoặc lưu khóa bí mật. **API backend** (HTTP, GraphQL, WebSocket...) là giao tiếp với máy chủ; có thể cần kết nối mạng nhưng không mặc nhiên đòi quyền dùng phần cứng.

Một chức năng thường kết hợp nhiều lớp. Ví dụ, "chụp biên bản giao hàng và gửi khi có mạng": camera để lấy ảnh, vị trí nếu người dùng đồng ý, bộ nhớ cục bộ để lưu tạm, cơ chế đồng bộ khi có mạng, dịch vụ tải tệp lên backend và giao diện thông báo tiến trình.

| Nhóm nhu cầu | Ví dụ | Câu hỏi quyết định |
| --- | --- | --- |
| Phần cứng/cảm biến | Camera, micro, GPS, BLE, NFC, gia tốc kế | Cần truy cập cơ bản hay điều khiển mức thấp, tốc độ cao, liên tục? |
| Dịch vụ hệ điều hành | Thông báo đẩy, chia sẻ, liên kết mở ứng dụng, xác thực sinh trắc học | Có cần thành phần tích hợp đặc thù của từng hệ điều hành? |
| Vòng đời và chạy nền | Đồng bộ, định vị nền, BLE nền, tải lên tệp | Điều gì phải hoạt động khi ứng dụng không hiển thị, bị tạm dừng hoặc bị hệ điều hành đóng? |
| Dữ liệu cục bộ | CSDL offline, tệp, khóa và token | Cần dữ liệu còn nguyên khi mất mạng, bảo mật ra sao, đồng bộ thế nào? |
| Hệ sinh thái bên ngoài | SDK thiết bị chuyên dụng, máy quét, dịch vụ thanh toán, phần mở rộng | Nhà cung cấp hỗ trợ Android/iOS, kiến trúc CPU và framework nào? |
| Phát hành/chính sách | Mô tả quyền, khai báo dữ liệu, entitlement, xét duyệt tính năng | Kho ứng dụng và hệ điều hành có cho phép tình huống sử dụng này không? |

**Quy tắc:** tên một API có trong tài liệu hoặc plugin **không đồng nghĩa** với việc chức năng hoạt động được trong điều kiện sản phẩm. Phải kiểm tra đồng thời khả năng SDK, quyền truy cập, trạng thái ứng dụng, chính sách hệ điều hành, thiết bị mục tiêu và cách xử lý lỗi.

## 3. Lập bản đồ nhu cầu từ hành trình người dùng

Bắt đầu từ **hành động người dùng và kết quả kinh doanh**, rồi mới chọn API. Với mỗi chức năng, ghi rõ:

1. **Kích hoạt:** thao tác người dùng, thông báo máy chủ, sự kiện cảm biến hay lịch chạy?
2. **Trạng thái cần hỗ trợ:** ứng dụng đang mở, bị chuyển nền, màn hình khóa, mất mạng, hoặc vừa khởi động lại thiết bị?
3. **Dữ liệu và quyền:** dữ liệu thu thập, độ chính xác, thời hạn lưu, lý do yêu cầu quyền và cách hoạt động khi người dùng từ chối?
4. **Mức quan trọng:** bắt buộc để dùng sản phẩm, hữu ích nhưng có thể thay thế, hay chỉ là tùy chọn?
5. **Phạm vi nền tảng:** Android, iOS, phiên bản hệ điều hành, loại thiết bị và phụ kiện cần hỗ trợ?
6. **Tiêu chí chấp nhận:** trạng thái thành công, sai số/độ trễ cho phép, lỗi được phép xảy ra và cách phục hồi?

Ví dụ bản đồ khả năng cho một ứng dụng nghiệp vụ giao nhận (dữ kiện minh họa, không phải yêu cầu của mọi ứng dụng):

| Chức năng | API/tích hợp có thể cần | Trạng thái cần hoạt động | Mức độ | Khi không có quyền hoặc không thể chạy |
| --- | --- | --- | --- | --- |
| Quét mã kiện hàng | Camera, thư viện nhận dạng mã | Khi người dùng mở màn quét | Bắt buộc | Cho phép nhập mã thủ công nếu phù hợp nghiệp vụ |
| Chụp ảnh bằng chứng | Camera, lưu tệp cục bộ | Khi người dùng xác nhận giao hàng | Bắt buộc | Hiển thị hướng dẫn cấp quyền hoặc chọn ảnh có sẵn nếu được chấp nhận |
| Đính kèm tọa độ | Dịch vụ vị trí | Tại thời điểm xác nhận | Có điều kiện | Ghi nhận "chưa có vị trí", không tự tạo tọa độ |
| Gửi ảnh khi có mạng | Lưu trữ offline, hàng đợi đồng bộ, kết nối mạng | Từ tiền cảnh; có thể tiếp tục ở nền nếu OS cho phép | Bắt buộc | Duy trì hàng đợi bền vững và tiếp tục khi người dùng mở lại ứng dụng |
| Báo đơn mới | Thông báo đẩy, điều hướng khi bấm thông báo | Khi OS phân phối thông báo | Bổ trợ | Đơn mới vẫn có trong hộp việc khi mở ứng dụng |

Phân loại **bắt buộc** và **bổ trợ** giúp tránh loại bỏ một công nghệ chỉ vì chức năng phụ khó triển khai. Ngược lại, nếu sản phẩm phụ thuộc vào một API chưa có hỗ trợ đáng tin cậy, vấn đề đó phải được phát hiện trước khi đầu tư nhiều vào giao diện.

## 4. Những ràng buộc Android và iOS phải xác minh

### 4.1. Khả năng API và độ sâu tích hợp

Android và iOS cung cấp API khác nhau dù cùng phục vụ một tính năng. Ví dụ điển hình:

| Nhu cầu | Android: hướng tích hợp phổ biến | iOS: hướng tích hợp phổ biến | Điều cần thử |
| --- | --- | --- | --- |
| Camera và xử lý ảnh | CameraX/Camera2 hoặc bộ chọn ảnh hệ thống | AVFoundation hoặc bộ chọn ảnh hệ thống | Chụp, xoay, tạm dừng, bộ nhớ, thiết bị camera khác nhau |
| Vị trí | Android location APIs, thường có Fused Location Provider khi dịch vụ hỗ trợ | Core Location | Độ chính xác, quyền, GPS yếu, thay đổi trạng thái app |
| BLE | Android Bluetooth APIs, GATT | Core Bluetooth | Quét/kết nối thực tế, ngắt kết nối, truyền dữ liệu, hành vi nền |
| Sinh trắc học | BiometricPrompt, Android Keystore | LocalAuthentication, Keychain | Hủy xác thực, thay đổi sinh trắc học, khóa máy, fallback |
| Thông báo | Notification APIs và kênh phân phối như FCM | UserNotifications và APNs | Được cấp quyền, nhấn thông báo, token đổi, mất mạng |
| Điều hướng từ liên kết | Android App Links, Intent | Universal Links, URL handling | Xác thực miền, trường hợp chưa cài app, đăng nhập rồi tiếp tục |
| Chia sẻ/tích hợp tệp | Android Sharesheet, Storage Access Framework | Share Sheet, document picker | Quyền với URI/tệp, kích thước tệp, ứng dụng đích |
| Lưu bí mật | Android Keystore với cơ chế lưu dữ liệu phù hợp | Keychain | Khóa/khôi phục, đăng xuất, xóa tài khoản, chuyển thiết bị |

Đây là các **hướng tiếp cận**, không phải danh sách API tương đương hoàn toàn. Một SDK máy quét công nghiệp có thể chỉ hỗ trợ Android; một extension iOS hoặc entitlement đặc biệt có thể không có cơ chế đối ứng trên Android. Cần đọc tài liệu chính thức theo **phiên bản hệ điều hành mục tiêu** trước khi cam kết tính năng.

### 4.2. Quyền riêng tư là một phần của kiến trúc

Cần phân biệt bốn trạng thái: **thiết bị có khả năng**, **ứng dụng khai báo đúng quyền**, **người dùng/OS cho phép** và **tính năng thực thi được trong bối cảnh hiện tại**. Thiếu một trong bốn thì kết quả có thể là lỗi hoặc dữ liệu không đầy đủ.

- Yêu cầu quyền **đúng lúc cần**, giải thích lợi ích bằng ngôn ngữ người dùng và chỉ lấy phạm vi tối thiểu. Một số thao tác dùng bộ chọn ảnh/tệp hệ thống có thể tránh việc cấp quyền rộng.
- Android và iOS có cơ chế cấp quyền khác nhau theo phiên bản: quyền vị trí chính xác/gần đúng, quyền khi dùng ứng dụng và trong nền, quyền thông báo, quyền Bluetooth... cần được kiểm tra trên phiên bản mục tiêu.
- Người dùng có thể từ chối, giới hạn hoặc thu hồi quyền sau khi đã đồng ý. Không giả định quyền đã cấp trong phiên làm việc trước vẫn còn hiệu lực.
- API trả về "không được phép", "không khả dụng", "dịch vụ đang tắt" và "chưa lấy được dữ liệu" là những trường hợp khác nhau; giao diện và nghiệp vụ cần xử lý phù hợp.
- Các quyền nhạy cảm có thể bị ràng buộc bởi chính sách xét duyệt và nghĩa vụ khai báo dữ liệu của cửa hàng ứng dụng. Chỉ xin quyền chưa đủ để được chấp nhận phát hành.

Ví dụ: ứng dụng hiển thị bản đồ với vị trí hiện tại thường chỉ cần vị trí **khi ứng dụng đang được sử dụng**. Nếu sản phẩm yêu cầu định vị khi không mở app, cần lý do nghiệp vụ rõ ràng, thiết kế đồng ý của người dùng, hướng dẫn quyền và thử nghiệm nền riêng cho từng hệ điều hành. Không nên lặng lẽ nâng yêu cầu lên quyền vị trí nền chỉ để tránh một tình huống lỗi.

### 4.3. Vòng đời và giới hạn chạy nền

Tác vụ nền là nguồn rủi ro lớn vì quyền quyết định chạy vào lúc nào thuộc về hệ điều hành, không hoàn toàn thuộc về ứng dụng.

**Trên Android:** WorkManager phù hợp với nhiều công việc có thể hoãn và cần phục hồi, nhưng không có nghĩa là chạy đúng từng giây. Foreground Service dành cho một số loại công việc đang diễn ra và có yêu cầu hiển thị/thông báo, loại dịch vụ và giới hạn tùy phiên bản Android. Các cơ chế khác như JobScheduler hoặc API liên quan chỉ phù hợp trong phạm vi nhất định.

**Trên iOS:** BGTaskScheduler hỗ trợ yêu cầu xử lý nền theo lịch mà hệ điều hành quyết định; không bảo đảm chạy tại một thời điểm cố định. Một số chế độ nền chỉ được dùng với mục đích được hệ điều hành hỗ trợ, chẳng hạn các tình huống vị trí, âm thanh hoặc Bluetooth phù hợp. Ứng dụng không thể tùy ý tạo một tiến trình luôn chạy chỉ vì nghiệp vụ mong muốn.

Do đó, phải định nghĩa lại yêu cầu mơ hồ như "đồng bộ ngay cả khi app đóng" thành tình huống có thể kiểm tra: dữ liệu được lưu bền vững, có thể tiếp tục tải khi OS cho phép, và khi người dùng mở lại thì hàng đợi được khôi phục chính xác. Nếu nghiệp vụ đòi cập nhật thời gian thực liên tục trong mọi trạng thái, cần xác minh **tính khả thi nền tảng** và có thể phải thay đổi thiết kế sản phẩm.

Không nên coi **push notification** như một kênh đảm bảo thực thi logic nền đúng hạn. Thông báo có thể bị trì hoãn, tắt hoặc không tới; trạng thái nghiệp vụ phải được đối chiếu lại với máy chủ khi ứng dụng hoạt động.

### 4.4. Offline, bảo mật và phối hợp dữ liệu

Ứng dụng cần hoạt động khi mất mạng phải tách rõ dữ liệu cục bộ, dữ liệu máy chủ và trạng thái đồng bộ. Cần làm rõ:

- Những thao tác nào được phép offline, dữ liệu lưu ở đâu (CSDL/tệp), có cần mã hóa hay không?
- Bản ghi có **ID duy nhất**, **trạng thái gửi** và cơ chế tránh gửi trùng khi thử lại không?
- Xử lý xung đột sau đồng bộ thế nào: máy chủ quyết định, phiên bản bản ghi, hay người dùng xác nhận?
- Điều gì xảy ra khi app bị đóng, thiết bị khởi động lại, người dùng đăng xuất, dung lượng hết hoặc thiết bị thất lạc?

Secure storage như Android Keystore và iOS Keychain giúp bảo vệ khóa/secret theo khả năng nền tảng; chúng **không thay thế** thiết kế bảo vệ toàn bộ CSDL/tệp, phân quyền backend và chính sách xóa dữ liệu. Một plugin lưu trữ có API đẹp cũng phải được đánh giá về cách dùng mã hóa, vòng đời khóa và hành vi sao lưu.

## 5. So sánh hướng công nghệ theo nhu cầu API

Không có lựa chọn tối ưu cho tất cả ứng dụng. Một số đặc điểm định hướng:

| Hướng triển khai | Lợi thế khi tích hợp API thiết bị | Chi phí/giới hạn cần đánh giá | Phù hợp hơn khi... |
| --- | --- | --- | --- |
| **Native Android (Kotlin)/iOS (Swift)** | Tiếp cận SDK gốc và ví dụ chính thức trực tiếp; chủ động khi OS thay đổi | Hai bộ giao diện và phần lớn mã nền tảng cần duy trì | Có nhiều API mức thấp, extension chuyên biệt, hành vi nền phức tạp hoặc cần cập nhật OS rất sớm |
| **Flutter** | Dùng chung phần lớn giao diện và nghiệp vụ; gọi API nền tảng qua plugin/platform channel | Chất lượng plugin, mã bridge, vòng đời và cập nhật SDK quyết định độ tin cậy | Có nhiều màn hình dùng chung, API thiết bị phổ biến và phần native bổ sung trong mức nhóm chấp nhận |
| **React Native** | Chia sẻ giao diện/nghiệp vụ JavaScript/TypeScript; tích hợp SDK qua native modules | Phụ thuộc mức hỗ trợ module, tương thích kiến trúc/runtime, yêu cầu debug qua nhiều lớp | Đội ngũ có năng lực React/TypeScript, API có module đáng tin cậy hoặc có người viết native |
| **Kotlin Multiplatform (KMP)** | Chia sẻ phần logic, dữ liệu và đồng bộ; có thể giữ giao diện và tích hợp OS theo nền tảng | Cần thiết kế ranh giới code chung/native; tỷ lệ dùng chung tùy kiến trúc chọn | Logic nghiệp vụ nhiều, yêu cầu OS khác nhau, vẫn muốn tận dụng phần lõi chung |
| **Web/PWA trong trình duyệt** | Phát hành và cập nhật nội dung nhanh, nhiều mã dùng chung | API, quyền, chạy nền và tích hợp OS thay đổi theo trình duyệt/OS; có thể thiếu API chuyên dụng | Tương tác phần cứng đơn giản, hạn chế nền và mức tích hợp sâu không phải yêu cầu chính |

**Đánh giá khả năng thực tế, không đánh giá tên framework.** Flutter/React Native có thể gọi API native, nhưng cách tích hợp đó đòi mã riêng, kiểm thử riêng và người bảo trì. KMP không mặc định có giao diện giống hệt trên hai nền tảng; tỷ lệ chia sẻ phụ thuộc lựa chọn UI và kiến trúc. PWA cũng có các API thiết bị nhất định, nhưng phạm vi thực tế cần thử trên đúng trình duyệt và hệ điều hành.

Với từng API **bắt buộc**, dùng chuỗi câu hỏi sau:

1. SDK gốc có hỗ trợ tình huống cần thiết trên Android và iOS không? Có giới hạn chính sách hoặc loại thiết bị?
2. Framework đã có plugin/module phù hợp với các phiên bản OS và kiến trúc ứng dụng mục tiêu chưa?
3. Plugin có được duy trì, có tài liệu, mã nguồn/thử nghiệm và cách xử lý lỗi rõ ràng không? Ai chịu trách nhiệm nếu ngừng duy trì?
4. Nếu thiếu, nhóm có thể viết bridge/native module và duy trì nó qua các bản nâng cấp không?
5. Có bằng chứng chạy trên **thiết bị thật** ở các trạng thái tiền cảnh, nền, bị thu hồi quyền và mất mạng chưa?
6. Khi API không khả dụng, sản phẩm có đường đi dự phòng đáp ứng nghiệp vụ không?

Nếu câu trả lời cho một điều kiện **bắt buộc, không có phương án thay thế** là "chưa thể thực hiện", hãy đánh dấu **chặn phương án**; không dùng tổng điểm đẹp để che lấp điều kiện chặn này.

## 6. Quy trình đánh giá và ra quyết định có chứng cứ

### Bước 1. Xác định mức phụ thuộc vào hệ điều hành

Chia tính năng thành ba nhóm:

- **Nhóm A — API tiêu chuẩn, chủ yếu tiền cảnh:** chụp/chọn ảnh, lấy vị trí tại thời điểm thao tác, chia sẻ văn bản, mở liên kết.
- **Nhóm B — kết hợp nhiều API, trạng thái và quyền:** BLE kết nối khi dùng ứng dụng, đồng bộ offline, xử lý tệp lớn, thay đổi quyền trong lúc chạy.
- **Nhóm C — tích hợp sâu hoặc có giới hạn đặc biệt:** thiết bị công nghiệp với SDK độc quyền, chạy nền liên tục, extension hệ điều hành, NFC đặc thù, tính năng cần entitlement hoặc xét duyệt riêng.

Đây là phân nhóm **độ khó triển khai**, không phải phân loại chính thức của Android/iOS. Nhóm B và C nên được làm thử ngay đầu dự án, nhất là với đa nền tảng.

### Bước 2. Lập ma trận truy vết từ yêu cầu sang bằng chứng

| ID | Yêu cầu có thể kiểm thử | Công nghệ/API dự kiến | Bằng chứng cần thu | Kết luận |
| --- | --- | --- | --- | --- |
| CAP-01 | Quét mã khi app mở trên điện thoại mục tiêu | Camera + nhận dạng mã | Video thử, tỉ lệ nhận mã trong điều kiện sáng/tối, thử khi từ chối quyền | Đạt / chưa đạt |
| CAP-02 | Lưu ảnh khi mất mạng, tiếp tục gửi sau khi có mạng | CSDL/hàng đợi + tệp + tác vụ đồng bộ | Bản ghi không mất, không trùng trên server, thử đóng và mở lại app | Đạt / chưa đạt |
| CAP-03 | Đọc dữ liệu cảm biến BLE của thiết bị đối tác | Native SDK hoặc plugin BLE | Thử với firmware thật, mất kết nối, Bluetooth tắt, app nền | Đạt / chưa đạt |
| CAP-04 | Mở đúng màn hình từ liên kết đã xác minh | App Links / Universal Links | Thử đã cài/chưa cài, phiên đăng nhập hết hạn, điều hướng sau đăng nhập | Đạt / chưa đạt |

Mỗi hàng nên liên kết tới **mã yêu cầu, bản thử, thiết bị, phiên bản OS, phiên bản plugin/SDK và người đánh giá**. Một dòng "plugin hỗ trợ camera" không phải bằng chứng đủ mạnh nếu chưa kiểm thử luồng camera mà sản phẩm thực sự sử dụng.

### Bước 3. Thử nguyên mẫu (proof of concept) cho rủi ro cao nhất

Chỉ làm phần nhỏ nhất để chứng minh chức năng: quyền → gọi API → nhận dữ liệu → xử lý lỗi → ghi kết quả. Cần chạy trên cả Android và iOS thật theo tập thiết bị mục tiêu, vì giả lập thường không tái hiện đầy đủ BLE, camera, cảm biến, điện năng và hạn chế chạy nền.

Một bộ kiểm thử tối thiểu gồm: **cấp quyền, từ chối quyền, thu hồi quyền trong cài đặt, không có phần cứng/dịch vụ, mất mạng, chuyển nền, khóa màn hình, app được khởi chạy lại, dữ liệu đầu vào bất thường và nâng phiên bản OS**. Bổ sung phép đo có ý nghĩa với nghiệp vụ: thời gian phản hồi, lỗi kết nối, số lần thử lại, lượng pin, bộ nhớ, thời gian phục hồi. Chọn ngưỡng chấp nhận **trước khi thử** theo mục tiêu sản phẩm; đừng suy từ kết quả đẹp trên một máy.

### Bước 4. Ước lượng tổng chi phí sở hữu

Ngoài tốc độ làm giao diện, phải tính chi phí: phát triển native bridge, kiểm thử hai hệ điều hành, bảo trì plugin, xử lý quyền và chính sách, cập nhật khi OS/SDK thay đổi, phát hành, giám sát lỗi và kỹ năng đội ngũ. Một thư viện miễn phí vẫn có thể khiến chi phí dự án cao nếu khó nâng cấp hoặc phụ thuộc một người duy nhất.

### Bước 5. Chấm điểm các phương án đã vượt điều kiện chặn

Có thể sử dụng thang **1–5** (1: rất kém, 5: rất tốt), trọng số tổng **100%**. Mẫu dưới đây chỉ là ví dụ **minh họa cách tính**, không phải điểm mặc định của các framework:

| Tiêu chí | Trọng số | Native riêng | Flutter + bridge | KMP + UI native |
| --- | ---: | ---: | ---: | ---: |
| Đáp ứng API và tích hợp OS | 30% | 5 | 3 | 5 |
| Kiểm soát vòng đời/tác vụ nền | 25% | 5 | 3 | 4 |
| Bảo trì phụ thuộc và nâng OS | 20% | 5 | 3 | 4 |
| Tốc độ triển khai đội hiện có | 15% | 2 | 5 | 3 |
| Tỷ lệ mã được chia sẻ phù hợp | 10% | 1 | 5 | 4 |
| **Tổng điểm có trọng số** | **100%** | **4,15/5** | **3,50/5** | **4,15/5** |

Với mỗi phương án: `Tổng = Σ(điểm tiêu chí × trọng số) / 100`. Ví dụ Native riêng: `(5×30 + 5×25 + 5×20 + 2×15 + 1×10)/100 = 4,15`. Điểm cần được thay bằng kết quả thử và năng lực nhóm thực tế; hai phương án cùng điểm có thể khác xa nhau về rủi ro. Kết luận nên ghi rõ **điều kiện chấp nhận**, **rủi ro còn mở** và **lý do chọn**.

```mermaid
flowchart TD
    A[Hành trình người dùng và yêu cầu nghiệp vụ] --> B[Liệt kê API, quyền, trạng thái app và OS mục tiêu]
    B --> C{Có ràng buộc chặn hoặc API đặc thù?}
    C -->|Có| D[Thử native SDK và bridge trên thiết bị thật]
    C -->|Chưa rõ| E[Đánh giá module/plugin và đường dự phòng]
    D --> F{Chức năng bắt buộc khả thi?}
    E --> F
    F -->|Không| G[Điều chỉnh yêu cầu hoặc loại phương án]
    F -->|Có| H[Ước lượng bảo trì, chấm điểm và quyết định]
    G --> B
```

## 7. Thiết kế ranh giới giữa nghiệp vụ và API hệ điều hành

Dù chọn native hay đa nền tảng, hãy đặt lớp tích hợp thiết bị sau một **giao diện (interface) mô tả nghiệp vụ**, không gọi trực tiếp plugin ở mọi màn hình. Điều này cho phép thay đổi thư viện, mô phỏng thiết bị trong kiểm thử và xử lý các trạng thái lỗi nhất quán.

Ví dụ TypeScript mang tính **minh họa kiến trúc**, không gắn với một plugin cụ thể:

```ts
type DeviceResult<T> =
  | { kind: "success"; value: T }
  | { kind: "permission_denied" }
  | { kind: "unavailable"; reason: string }
  | { kind: "temporarily_unavailable"; reason: string };

interface LocationPoint {
  latitude: number;
  longitude: number;
  accuracyMeters: number;
  capturedAt: string;
}

interface DeviceLocationGateway {
  getLocationForCheckIn(): Promise<DeviceResult<LocationPoint>>;
}

async function prepareCheckIn(location: DeviceLocationGateway) {
  const result = await location.getLocationForCheckIn();
  if (result.kind === "success") {
    return { canContinue: true, location: result.value };
  }
  // Chính sách nghiệp vụ quyết định có cho tiếp tục mà thiếu vị trí không.
  return { canContinue: false, reason: result.kind };
}
```

Phần triển khai Android/iOS hoặc plugin chịu trách nhiệm kiểm tra quyền, gọi SDK và chuyển lỗi về các kết quả trên. Nghiệp vụ giữ quyền quyết định "thiếu vị trí có được xác nhận hay không". Với dữ liệu nhạy cảm, không ghi tọa độ hoặc mã định danh thiết bị vào log tùy tiện; kiểm thử bằng dữ liệu phù hợp và ẩn thông tin cá nhân.

Khi gọi từ code đa nền tảng qua bridge, cần thống nhất **kiểu dữ liệu, đơn vị đo, múi giờ, luồng bất đồng bộ, cách hủy tác vụ, quy tắc gọi trên main thread và thông điệp lỗi**. Đây là những lỗi rất dễ bỏ sót khi API hoạt động bình thường trên một máy thử.

## 8. Tình huống áp dụng: ứng dụng giao nhận có kết nối BLE

Giả sử đội dự án xây dựng ứng dụng Android/iOS cho nhân viên giao nhận. Yêu cầu bắt buộc gồm: quét mã kiện hàng, đọc nhiệt độ từ cảm biến BLE của đối tác **khi nhân viên mở màn hình kiểm tra**, chụp ảnh, làm việc không có mạng và đồng bộ lại. Thông báo đơn mới và định vị tại thời điểm xác nhận là bổ trợ. Không có yêu cầu kết nối BLE liên tục khi ứng dụng bị đóng; nếu sau này phát sinh, phải đánh giá như yêu cầu mới.

**Các bước thực hiện:**

1. Xin nhà sản xuất cảm biến tài liệu GATT/giao thức, firmware mục tiêu, SDK được phép dùng và danh sách thiết bị tương thích. Không suy ra "có Bluetooth" là đọc được dữ liệu thiết bị.
2. Làm nguyên mẫu BLE trên Android và iOS: quét, ghép nối nếu cần, đọc dữ liệu, ngắt kết nối và kiểm tra quyền. Thử ít nhất tình huống Bluetooth tắt, thiết bị ra khỏi tầm, app chuyển nền và quyền bị thu hồi.
3. Kiểm chứng quét mã, lưu ảnh và hàng đợi offline **độc lập** với việc chọn framework. Sau đó tích hợp đủ một luồng giao nhận hoàn chỉnh để phát hiện lỗi liên tầng.
4. Với Flutter/React Native, xác minh plugin BLE đáp ứng giao thức và phiên bản OS mục tiêu; nếu không, ước lượng bridge native và người bảo trì. Với native/KMP, ước lượng công sức hai nền tảng và phần logic có thể chia sẻ.
5. Ghi kết quả theo ma trận CAP, loại những phương án không đạt điều kiện bắt buộc. So sánh chi phí phát triển và bảo trì của các phương án còn lại trước khi ra quyết định.

**Kết luận có điều kiện:** nếu plugin BLE hoạt động ổn định trên cả hai OS, đội có kinh nghiệm framework đa nền tảng và chi phí bảo trì bridge thấp, hướng dùng chung giao diện có thể phù hợp. Nếu thiết bị chỉ có SDK gốc, có hành vi iOS/Android khác nhau đáng kể hoặc thường xuyên cập nhật firmware, native hay kiến trúc chia sẻ logic với tích hợp native rõ ràng có thể giảm rủi ro. Không thể chọn chắc chắn chỉ từ tên tính năng "Bluetooth".

## 9. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách phòng tránh |
| --- | --- | --- |
| Chọn framework chỉ vì "một codebase" | Thiếu API bắt buộc, phải làm nhiều bridge không dự trù | Thử chức năng rủi ro nhất trước, tính cả mã native phải bảo trì |
| Coi quyền đã được cấp là quyền vĩnh viễn | Crash, lỗi luồng, vi phạm kỳ vọng riêng tư | Kiểm tra quyền tại lúc sử dụng và xử lý từ chối/thu hồi |
| Cho rằng mọi tác vụ nền chạy đúng lịch | Mất dữ liệu hoặc không đáp ứng nghiệp vụ | Thiết kế hàng đợi bền vững, đồng bộ có thể tiếp tục, đo trên thiết bị thật |
| Chỉ thử trên giả lập và một phiên bản OS | Bỏ sót vấn đề BLE, cảm biến, pin, hành vi quyền | Lập ma trận thiết bị, OS và trạng thái ứng dụng |
| Xem push là nguồn sự thật duy nhất | Mất thông báo đồng nghĩa mất nghiệp vụ | Dữ liệu máy chủ là nguồn đối chiếu khi app hoạt động |
| Không kiểm tra plugin và SDK bên thứ ba | Nâng OS bị lỗi, không có người sửa hoặc không được phân phối | Kiểm tra mức bảo trì, tương thích, giấy phép và chủ sở hữu kỹ thuật |
| Chỉ đánh giá API mà bỏ qua quy trình phát hành | Tính năng có thể chạy khi thử nhưng bị hạn chế khi phát hành | Kiểm tra yêu cầu mô tả quyền, chính sách dữ liệu, entitlement và review sớm |

## 10. Bản bàn giao đánh giá trước khi chốt công nghệ

Một đề xuất chọn công nghệ đủ rõ nên có các phần sau:

- **Phạm vi:** người dùng, thiết bị, Android/iOS và phiên bản mục tiêu; chức năng bắt buộc/bổ trợ.
- **Ma trận API:** từng nhu cầu, quyền, trạng thái vòng đời, thư viện/SDK, phương án dự phòng và bằng chứng thử.
- **Ràng buộc phát hành:** quyền nhạy cảm, chính sách dữ liệu, extension/entitlement, phụ thuộc thiết bị và SDK đối tác.
- **Bằng chứng nguyên mẫu:** máy và OS đã kiểm tra, trường hợp lỗi, kết quả đo, giới hạn chưa kiểm chứng.
- **Quyết định:** các phương án vượt điều kiện chặn, tiêu chí có trọng số, chi phí bảo trì, người chịu trách nhiệm và rủi ro còn lại.

Để tự kiểm tra mức hiểu bài, thử trả lời ba câu hỏi: (1) Vì sao một plugin "có hỗ trợ định vị" vẫn chưa đủ để cam kết theo dõi vị trí ở nền? (2) Trong ứng dụng giao nhận, điều gì cần làm trước khi chọn Flutter/React Native cho cảm biến BLE của đối tác? (3) Khi iOS không cho chạy đồng bộ đúng thời điểm mong muốn, kiến trúc offline nên bảo vệ dữ liệu và trải nghiệm người dùng như thế nào?

**Gợi ý tự đối chiếu:** (1) còn phải xét quyền, trạng thái app, giới hạn nền, chính sách và thử trên thiết bị; (2) đọc tài liệu giao thức/SDK rồi làm nguyên mẫu BLE trên cả hai OS, xác minh plugin hoặc bridge và chi phí bảo trì; (3) lưu cục bộ bền vững, đánh dấu trạng thái đồng bộ, hỗ trợ thử lại an toàn và tiếp tục khi app có điều kiện hoạt động, đồng thời phản ánh trạng thái gửi cho người dùng.
