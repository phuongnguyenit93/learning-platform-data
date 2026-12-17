# Đánh giá thư viện, plugin và phụ thuộc bên thứ ba

> **Chương:** Lựa chọn công nghệ  
> **Phạm vi:** Phát triển, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK native hoặc giải pháp đa nền tảng; đặc biệt chú ý vòng đời, quyền truy cập, tác vụ nền và lưu trữ ngoại tuyến.

Một thư viện có thể giúp ứng dụng di động tích hợp camera trong vài dòng mã, lưu dữ liệu ngoại tuyến hoặc hiển thị bản đồ nhanh hơn nhiều so với tự triển khai. Nhưng thư viện đó cũng trở thành một phần của sản phẩm: nó có thể yêu cầu thêm quyền thiết bị, kéo theo hàng chục phụ thuộc, tăng dung lượng gói, chứa lỗ hổng bảo mật, không tương thích với phiên bản Android/iOS mới hoặc khiến quá trình phát hành bị chặn.

Vì vậy, câu hỏi khi chọn thư viện không chỉ là **“Nó có làm được tính năng không?”**, mà còn là **“Nhóm có thể kiểm soát rủi ro của nó trong suốt vòng đời ứng dụng không?”**. Bài học xây dựng một phương pháp đánh giá có bằng chứng, dùng được cho thư viện native, plugin Flutter/React Native/Capacitor, SDK thương mại và những gói phụ thuộc gián tiếp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt thư viện, SDK, plugin, dependency trực tiếp và dependency bắc cầu; hiểu chúng nằm ở đâu trong ứng dụng Android/iOS.
2. Xác lập các điều kiện bắt buộc trước khi chấm điểm một lựa chọn, đặc biệt về tính tương thích, quyền truy cập, bảo mật, giấy phép và dữ liệu người dùng.
3. Xây dựng ma trận so sánh có trọng số, sử dụng bằng chứng thay vì chỉ dựa vào lượt tải hoặc số sao.
4. Thiết kế bản thử nghiệm trên thiết bị thật để xác minh vòng đời, camera, lưu trữ ngoại tuyến, xử lý lỗi mạng và tác vụ nền.
5. Quản lý phiên bản, phụ thuộc bắc cầu, cập nhật, thay thế và phát hành an toàn sau khi tích hợp.

## 1. Xác định đúng thứ đang đánh giá

Các thuật ngữ dưới đây thường được dùng lẫn nhau, nhưng phạm vi tác động của chúng khác nhau.

| Khái niệm | Ý nghĩa | Ví dụ trong ứng dụng di động |
| --- | --- | --- |
| **Thư viện (library)** | Tập hợp mã cung cấp chức năng để ứng dụng gọi đến. | Thư viện HTTP, mã hóa, cơ sở dữ liệu, xử lý hình ảnh. |
| **SDK** | Bộ công cụ/API có thể gồm thư viện, tài liệu, công cụ build, cấu hình và tài nguyên đi kèm. | Android SDK, iOS SDK, SDK của nhà cung cấp thiết bị/định danh. |
| **Plugin** | Thành phần mở rộng nối framework hoặc ứng dụng với chức năng khác; đôi khi có cả mã native lẫn mã wrapper. | Plugin camera Flutter, native module React Native, Capacitor plugin truy cập cảm biến. |
| **Phụ thuộc trực tiếp** | Gói mà dự án khai báo sử dụng. | Ứng dụng khai báo một thư viện lưu trữ trong cấu hình build. |
| **Phụ thuộc bắc cầu (transitive)** | Gói được kéo vào gián tiếp qua một hoặc nhiều phụ thuộc khác. | SDK phân tích sử dụng thêm thư viện mạng và thu thập thông tin thiết bị. |
| **Dịch vụ bên thứ ba** | Hệ thống ngoài mà ứng dụng hoặc SDK tương tác qua mạng. | Dịch vụ bản đồ, gửi thông báo, phân tích sự kiện, xác thực. |

Không phải mọi package đều chạy trên thiết bị người dùng. Công cụ sinh mã, compiler plugin, linter và công cụ kiểm thử có thể chỉ chạy ở **thời điểm build**, nhưng chúng vẫn có quyền đọc mã nguồn hoặc tạo mã/hiện vật phát hành. Phải đánh giá cả phụ thuộc **build-time** và **runtime**, với mức ưu tiên tương ứng.

Một SDK đóng gói sẵn dưới dạng AAR/XCFramework có thể chứa mã biên dịch khó kiểm tra hơn một thư viện mã nguồn mở. Ngược lại, công khai mã nguồn không tự động bảo đảm an toàn; điều quan trọng là quy trình phát hành, nguồn gốc hiện vật, khả năng kiểm tra và mức độ tin cậy.

### 1.1. Cách phụ thuộc đi vào sản phẩm

~~~mermaid
flowchart TD
    A["Ứng dụng Android/iOS"] --> B["Phụ thuộc trực tiếp"]
    B --> C["Mã thư viện / SDK"]
    B --> D["Phụ thuộc bắc cầu"]
    C --> E["API hệ điều hành, quyền và dữ liệu"]
    D --> E
    A --> F["Công cụ build / plugin biên dịch"]
    F --> G["Hiện vật phát hành APK/AAB/IPA"]
    C --> G
    D --> G
~~~

**Hệ quả thực tế:** review phần mã nguồn mà nhóm gọi trực tiếp chưa đủ. Cần kiểm tra *toàn bộ cây phụ thuộc*, cấu hình cuối cùng và các thư viện thực sự được đóng gói vào ứng dụng. Một plugin camera đơn giản có thể dùng API máy ảnh, tệp tạm, xử lý ảnh và quyền riêng tư theo cách ứng dụng không nhìn thấy qua API cấp cao.

## 2. Vì sao đặc thù Android/iOS làm việc đánh giá khó hơn?

Một package có thể chạy tốt trong màn hình thử nghiệm nhưng thất bại khi ứng dụng đi vào nền, người dùng thu hồi quyền hoặc thiết bị chạy phiên bản hệ điều hành khác. Dưới đây là các loại rủi ro phải đưa vào đánh giá.

| Lớp rủi ro | Câu hỏi kiểm chứng | Hậu quả nếu bỏ qua |
| --- | --- | --- |
| **Phiên bản nền tảng** | Hỗ trợ min/target Android SDK, phiên bản iOS mục tiêu, kiến trúc CPU và cấu hình build hiện dùng không? | Lỗi biên dịch, crash theo thiết bị, buộc tăng phiên bản OS tối thiểu. |
| **Quyền truy cập** | Cần camera, vị trí, micro, ảnh, Bluetooth, thông báo hoặc quyền đặc biệt nào? Hành vi khi từ chối/thu hồi quyền? | Tính năng hỏng, màn hình xin quyền bất ngờ, tăng rủi ro riêng tư. |
| **Vòng đời** | Thư viện xử lý app bị tạm dừng/khởi động lại, xoay màn hình, activity recreation, scene/lifecycle trên iOS ra sao? | Mất trạng thái, rò rỉ bộ nhớ, tài nguyên bị giữ, crash khi quay lại app. |
| **Tác vụ nền** | Plugin có dùng API được hệ điều hành cho phép không? Có cần adapter native? Giới hạn thời gian là gì? | Đồng bộ không chạy khi app bị giới hạn hoặc đóng; tiêu thụ pin. |
| **Lưu trữ ngoại tuyến** | Dữ liệu/tệp lưu ở đâu? Có bền qua khởi động lại, làm sạch cache hoặc cập nhật app? | Mất biểu mẫu/ảnh, không thể khôi phục sau lỗi mạng. |
| **Hiệu năng** | Ảnh hưởng đến thời gian khởi động, RAM, pin, UI, kích thước gói và độ mượt? | Trải nghiệm kém trên máy cấu hình thấp. |
| **Bảo mật & riêng tư** | Có SDK tự kết nối mạng, thu thập định danh, ghi log nhạy cảm hoặc thêm quyền không? | Rò rỉ dữ liệu, sai khai báo quyền riêng tư, phát hành bị từ chối. |
| **Chuỗi cung ứng** | Nguồn phát hành, dependency bắc cầu, lỗ hổng đã biết, quy trình bảo trì ra sao? | Bị ảnh hưởng bởi bản cập nhật có lỗi hoặc gói không còn an toàn. |
| **Giấy phép & thương mại** | Điều khoản phân phối, sử dụng, attribution, giá và điều kiện dịch vụ là gì? | Không thể phát hành hợp lệ hoặc chi phí tăng đột biến. |

### 2.1. Phân biệt giới hạn của hệ điều hành với lỗi thư viện

Giả sử plugin cung cấp hàm “đồng bộ nền”. Điều đó **không chứng minh** hệ điều hành sẽ chạy hàm đúng mỗi 15 phút hoặc chạy khi người dùng buộc dừng app. Trên Android, công việc nền phải tuân theo cơ chế lập lịch, pin và điều kiện hệ thống (ví dụ WorkManager cho công việc có thể hoãn). Trên iOS, các cơ chế BackgroundTasks và chế độ nền được hệ thống cấp thời gian theo chính sách; ứng dụng không kiểm soát tuyệt đối thời điểm thực thi.

Plugin có thể bọc API native, nhưng **không vượt qua giới hạn quyền và vòng đời của Android/iOS**. Khi mô tả khả năng, hãy viết thành điều kiện có thể thử nghiệm: “Đồng bộ bản ghi khi ứng dụng mở lại hoặc khi hệ điều hành cho phép chạy tác vụ”, kèm phương án thử lại, thay vì cam kết mốc giờ mà nền tảng không bảo đảm.

Tương tự, một plugin lấy ảnh có thể trả về URI tạm. URI đó không có nghĩa ứng dụng đã sở hữu tệp bền vững. Nếu cần gửi ảnh sau 48 giờ mất mạng, ứng dụng phải bảo đảm ảnh được chuyển đến vùng lưu trữ phù hợp, có tham chiếu hợp lệ và hàng đợi upload có thể phục hồi.

## 3. Thiết lập điều kiện bắt buộc trước khi chấm điểm

Chấm điểm chỉ có ích **sau khi** phương án vượt qua các “cổng” bắt buộc (hard gates). Một thư viện có tài liệu đẹp và nhiều lượt tải vẫn bị loại nếu không đáp ứng một điều kiện sống còn.

| Cổng | Điều kiện chấp nhận | Bằng chứng cần lưu |
| --- | --- | --- |
| **G1. Đúng chức năng** | Hỗ trợ yêu cầu không thể cắt bỏ, hoặc có đường tích hợp native khả thi, được kiểm chứng. | Kết quả PoC và mã thử nghiệm. |
| **G2. Tương thích đích** | Build/chạy được trên phiên bản Android/iOS và cấu hình phát hành mục tiêu. | Bản build sạch, danh sách thiết bị/OS đã thử. |
| **G3. Phù hợp bảo mật & riêng tư** | Có cách quản lý dữ liệu, quyền, thông tin nhạy cảm và rủi ro theo yêu cầu sản phẩm. | Kiểm tra manifest/entitlements, luồng dữ liệu, rà soát an ninh. |
| **G4. Điều khoản sử dụng chấp nhận được** | Giấy phép, quyền phân phối, điều kiện dịch vụ và chi phí có thể đáp ứng. | Văn bản license/terms, phê duyệt phù hợp. |
| **G5. Có thể bảo trì và khôi phục** | Nhóm có quyền sửa, thay thế, cập nhật hoặc cô lập phụ thuộc khi sự cố xảy ra. | Phương án rollback, adapter, chủ sở hữu phụ thuộc. |

Khi bằng chứng chưa có, đánh dấu **CHƯA XÁC MINH**, chưa được coi là “đạt”. Ví dụ: không tìm thấy thông tin về quyền trên iOS không đồng nghĩa với việc plugin không yêu cầu quyền. Các cổng phải phản ánh đúng dự án; một thư viện vẽ biểu tượng ít rủi ro có thể dùng quy trình nhẹ hơn SDK nhận diện người dùng thu thập thông tin nhạy cảm.

### 3.1. Làm rõ yêu cầu trước khi tìm thư viện

Viết yêu cầu theo **hành vi người dùng và điều kiện thử**, không theo tên package:

- “Người dùng có thể tạo biên bản cùng bốn ảnh khi không có mạng; đóng rồi mở ứng dụng vẫn thấy ảnh và hàng đợi”.
- “Khi từ chối quyền camera, ứng dụng thông báo rõ và cho phép nhập nội dung còn lại”.
- “Dữ liệu phải được mã hóa/lưu theo chính sách sản phẩm; token không xuất hiện trong log”.
- “Ứng dụng build bản phát hành trên Android/iOS tối thiểu theo cấu hình dự án và vượt kiểm thử thiết bị”.

Tránh mô tả mơ hồ như “plugin camera tốt nhất” hoặc “offline mạnh”. Một tiêu chí có thể kiểm tra giúp loại bỏ tranh luận dựa trên sở thích.

## 4. Tìm nguồn và kiểm tra độ tin cậy

Khởi đầu từ tài liệu chính thức của hệ sinh thái: Android Developers, Apple Developer, Flutter, React Native, Kotlin Multiplatform, Capacitor và trang package của nhà phát hành. Sau đó đối chiếu repository, mã nguồn, issue, release notes, điều khoản cấp phép và cách package được phân phối.

### 4.1. Những tín hiệu quan trọng

| Nhóm tín hiệu | Nên xem | Không nên kết luận vội |
| --- | --- | --- |
| **Bảo trì** | Bản phát hành có ghi thay đổi, issue nghiêm trọng được xử lý, phản hồi khi OS nâng cấp, số maintainer và khả năng tiếp quản. | “Cập nhật tuần trước nên chắc chắn chất lượng.” |
| **Chất lượng kỹ thuật** | Tài liệu tích hợp, hướng dẫn lỗi, test, CI, ví dụ build release, kiến trúc và API công khai ổn định. | “Có demo chạy nên mọi trường hợp đều ổn.” |
| **Tương thích** | Ma trận framework/SDK/OS, danh sách breaking changes, hỗ trợ cấu hình build thực tế. | “README ghi hỗ trợ iOS nên mọi phiên bản iOS đều tương thích.” |
| **Cộng đồng** | Cách maintainers trả lời sự cố, chất lượng PR, mức độ phụ thuộc vào một cá nhân. | “Nhiều sao GitHub hoặc lượt tải nghĩa là an toàn.” |
| **Nguồn cung cấp** | Chủ sở hữu package, registry, chữ ký/checksum nếu có, tính khớp giữa mã nguồn và hiện vật phát hành. | “Tên gói gần giống tên nổi tiếng là chính chủ.” |
| **Chi phí & lock-in** | Điều khoản thương mại, giới hạn sử dụng, API riêng, phí theo request/MAU, khả năng xuất dữ liệu. | “Gói hiện tại miễn phí nên chi phí dài hạn bằng 0.” |

Một thư viện ổn định có thể lâu không phát hành vì không cần thay đổi. Vì vậy **tuổi của release không phải tiêu chí đơn độc**; hãy xem nó có còn phù hợp với SDK/OS mục tiêu, có xử lý lỗi bảo mật hay không và có đường nâng cấp rõ ràng không.

### 4.2. Xem đúng tầng tích hợp

**Android native:** kiểm tra cấu hình Gradle, minSdk/targetSdk, AndroidManifest sau khi merge, các quyền/thành phần được thêm, tương thích Kotlin/Java, R8/ProGuard, kiến trúc ABI nếu có thư viện native, bộ nhớ và tác vụ nền. Thử bản release có minification nếu dự án dùng.

**iOS native:** kiểm tra phiên bản iOS tối thiểu, phiên bản Xcode/Swift hỗ trợ, Swift Package Manager/CocoaPods hoặc framework nhúng, mô phỏng và thiết bị thật, kiến trúc ký, Info.plist usage descriptions, entitlements, yêu cầu khai báo quyền riêng tư và cấu hình archive/distribution. Thư viện chạy trên simulator không bảo đảm camera, Bluetooth hoặc tích hợp phần cứng sẽ hoạt động trên thiết bị thật.

**Flutter:** xem package có dùng plugin với mã Android/iOS hay chỉ là package Dart; cấu hình Gradle/Pods và phiên bản Flutter/Dart; platform channel, quyền, vòng đời activity/scene, thời điểm plugin được khởi tạo, callback khi app ở nền. Xác minh bản build cả hai OS.

**React Native:** xem tương thích phiên bản React Native và kiến trúc tích hợp mà dự án dùng; có native module hay phụ thuộc thuần JavaScript; liên quan Android/iOS build, Pods, quyền và vòng đời. Nếu dùng Expo, kiểm tra plugin có hoạt động trong **kiểu build thực tế** hay cần development build/config plugin; chạy trong một môi trường demo không chứng minh sẽ chạy trong gói phát hành.

**Kotlin Multiplatform:** xem mức chia sẻ mã thực tế, artifact cho Android/iOS, cách thư viện xuất API tới Swift và các adapter phải viết riêng. Một thư viện dùng chung mô hình dữ liệu không mặc nhiên xử lý được API camera hoặc chạy nền của cả hai hệ điều hành.

**Hybrid/Capacitor:** kiểm tra plugin có phần native và bridge WebView, phạm vi API được mở, quyền iOS/Android, nguồn gốc nội dung web, xử lý lỗi khi bridge chưa sẵn sàng và hành vi offline. Gói JavaScript hoạt động trên trình duyệt chưa chắc chạy được trong ứng dụng WebView với cùng quyền và lifecycle.

## 5. Đánh giá bảo mật, quyền riêng tư và giấy phép

### 5.1. Phạm vi dữ liệu và quyền truy cập

Với mỗi SDK/plugin, vẽ sơ đồ: **dữ liệu nào → qua thành phần nào → được lưu ở đâu → gửi tới máy chủ nào → giữ trong bao lâu**. Nếu SDK gửi dữ liệu ra bên ngoài, cần biết bên nhận, khu vực xử lý, điều khoản dịch vụ, cơ chế xóa dữ liệu và khả năng tắt thu thập.

Trước khi tích hợp, kiểm tra:

1. Plugin có thêm permission hoặc entitlement mới vào cấu hình cuối cùng không? Có yêu cầu quyền ở thời điểm hợp lý và xử lý khi người dùng từ chối không?
2. Có truy cập định danh thiết bị, danh bạ, vị trí, ảnh, microphone, clipboard hoặc thông tin người dùng mà tính năng không cần không?
3. Có tự động tải dữ liệu, ghi log nhạy cảm, đưa khóa API vào gói client hoặc truyền token sang bên thứ ba không?
4. Dữ liệu lưu cục bộ có nằm trong cache tạm không? Có dùng cơ chế bảo vệ phù hợp, chẳng hạn Keychain/Keystore khi lưu bí mật?
5. Có đáp ứng yêu cầu khai báo dữ liệu và quyền riêng tư của kênh phân phối mà ứng dụng sử dụng không?

Trên Android, kiểm tra **merged manifest** vì quyền có thể đến từ thư viện khác. Trên iOS, xem các chuỗi giải thích quyền, entitlements và hồ sơ quyền riêng tư mà SDK có thể yêu cầu. Mẫu khai báo của Google Play và Apple thay đổi theo chính sách hiện hành, vì vậy cần đối chiếu tài liệu chính thức tại thời điểm phát hành.

### 5.2. Rủi ro chuỗi cung ứng phần mềm

Một lần khai báo phụ thuộc có thể tạo đồ thị gồm nhiều gói, và trong đó có các thành phần thay đổi theo phiên bản. Quy trình tối thiểu:

- Xác định package và publisher **đúng nguồn**, tránh package giả mạo hoặc tên gần giống.
- Liệt kê **dependency trực tiếp và bắc cầu** ở cấu hình build đang dùng, gồm cả công cụ build có quyền truy cập mã nguồn.
- Theo dõi advisory/vulnerability theo **phiên bản và cách dùng thực tế**; mức nghiêm trọng của CVE là tín hiệu để điều tra, không phải phép đo duy nhất.
- Dùng phiên bản xác định, lockfile hoặc cơ chế locking/verification được hệ sinh thái hỗ trợ để có thể tái lập bản build.
- Đánh giá bản cập nhật trước khi merge: thay đổi API, quyền, SDK, nhị phân native, hành vi mạng và tính tương thích.
- Khi cần, tạo **Software Bill of Materials (SBOM)** theo định dạng phổ biến như SPDX hoặc CycloneDX để ghi nhận thành phần trong bản phát hành.

Đừng khẳng định “không thấy CVE nên package an toàn”: lỗ hổng có thể chưa được phát hiện, bị khai báo ở một tên gói khác hoặc xuất hiện trong mã bị đóng gói mà công cụ quét không phân tích được. Lỗ hổng được báo cáo cũng cần đối chiếu khả năng khai thác trong app cụ thể, sau đó chọn vá, cập nhật, cô lập hoặc thay thế.

### 5.3. Giấy phép không chỉ là dòng ghi MIT/Apache/GPL

Với thư viện mã nguồn mở, cần kiểm tra **license của gói, của các thành phần bắc cầu và tài nguyên đi kèm**, nghĩa vụ giữ thông báo bản quyền, attribution, cấp phép lại hoặc phân phối mã nguồn trong trường hợp áp dụng. Giấy phép copyleft có thể đặt ra nghĩa vụ khác nhau tùy cách kết hợp và phân phối; nếu không chắc, cần người phụ trách pháp lý rà soát.

Với SDK thương mại, xem điều khoản thu thập dữ liệu, giới hạn sử dụng, định giá khi tăng quy mô, quyền phân phối trên Android/iOS, điều kiện ngừng dịch vụ và quyền xuất/di chuyển dữ liệu. Một SDK giá rẻ có thể tạo chi phí lớn nếu bị khóa vào API độc quyền hoặc phải đổi toàn bộ luồng người dùng khi nhà cung cấp thay đổi chính sách.

## 6. Chấm điểm có trọng số và ghi nhận bằng chứng

Một ma trận chấm điểm giúp lựa chọn minh bạch, nhưng không thay thế kiểm chứng kỹ thuật. Trước hết loại phương án không đạt cổng bắt buộc; sau đó chấm các ứng viên còn lại theo cùng tiêu chí và bằng chứng.

### 6.1. Xây thang điểm

Đề xuất thang điểm **1–5**: 1 = kém/khó đáp ứng, 2 = có rủi ro đáng kể, 3 = đáp ứng cơ bản, 4 = tốt với rủi ro kiểm soát được, 5 = rất tốt và có bằng chứng mạnh. Điểm càng cao càng tốt. Nhóm phải thống nhất mô tả cụ thể cho mỗi tiêu chí trước khi chấm.

Ví dụ giả định đánh giá hai plugin chụp ảnh **A** và **B** cho một ứng dụng kiểm tra thiết bị. Cả hai đã vượt qua các điều kiện bắt buộc; dữ liệu bên dưới **chỉ là ví dụ hướng dẫn tính toán**, không phải nhận xét về package có thật.

| Tiêu chí | Trọng số | Plugin A (1–5) | Plugin B (1–5) |
| --- | ---: | ---: | ---: |
| Tương thích Android/iOS và cấu hình build | 25% | 5 | 4 |
| Đáp ứng tính năng, quyền và lifecycle | 20% | 4 | 5 |
| Bảo mật và kiểm soát dữ liệu | 20% | 4 | 5 |
| Khả năng bảo trì, nâng cấp, hỗ trợ | 15% | 3 | 4 |
| Giấy phép và rủi ro phụ thuộc | 10% | 5 | 4 |
| Kiểm thử, tài liệu và khả năng thay thế | 10% | 4 | 3 |
| **Tổng** | **100%** | **84/100** | **86/100** |

Tính điểm trên thang 100:

~~~text
Điểm tổng = SUM(trọng số % × điểm tiêu chí / 5)

Plugin A = (25×5 + 20×4 + 20×4 + 15×3 + 10×5 + 10×4) / 5 = 84
Plugin B = (25×4 + 20×5 + 20×5 + 15×4 + 10×4 + 10×3) / 5 = 86
~~~

Chênh lệch **2 điểm** không đủ để khẳng định B thắng trong mọi bối cảnh. Nếu B khó tích hợp với phiên bản iOS đang dùng hoặc thiếu cách thay thế khi lỗi, nhóm phải xem xét rủi ro đó. Chấm điểm chỉ phản ánh **giả định về nhu cầu hiện tại**; trọng số có thể thay đổi khi sản phẩm chuyển từ biểu mẫu đơn giản sang quay video liên tục.

### 6.2. Ghi bằng chứng đi kèm thay vì chỉ lưu số

Một phiếu đánh giá tối thiểu nên có:

| Trường | Nội dung cần ghi |
| --- | --- |
| Package và phiên bản | Tên chính xác, nguồn phát hành, phiên bản được thử và ngày đánh giá. |
| Mục đích | Tính năng yêu cầu và lựa chọn thay thế: SDK native, thư viện khác, tự viết. |
| Phạm vi hỗ trợ | Android/iOS mục tiêu, framework, toolchain, kiến trúc thiết bị đã kiểm chứng. |
| Hard gates | PASS/FAIL/CHƯA XÁC MINH kèm đường dẫn tài liệu hoặc kết quả PoC. |
| Điểm đánh giá | Trọng số, điểm và lý do gắn với bằng chứng. |
| Tác động | Quyền, dữ liệu, phụ thuộc bắc cầu, dung lượng gói, hiệu năng, chi phí và license. |
| Quyết định | Chọn/tạm hoãn/loại; điều kiện đi kèm, người chịu trách nhiệm, ngày rà soát lại. |

Một nhóm có thể lưu phiếu dưới dạng ADR (Architecture Decision Record) trong dự án. Điều quan trọng là người đến sau hiểu **vì sao chọn**, **đã kiểm tra điều gì**, và **điều kiện nào sẽ khiến nhóm đổi quyết định**.

## 7. Thử nghiệm tích hợp trên thiết bị thật

Đọc tài liệu là bước sàng lọc; **bản thử nghiệm tích hợp (Proof of Concept – PoC)** mới kiểm tra được các giả định rủi ro cao. Ví dụ, ứng dụng dành cho kỹ thuật viên hiện trường cần chụp ảnh, tạo biên bản khi ngoại tuyến và đồng bộ khi kết nối trở lại.

### 7.1. Chuẩn bị PoC đủ nhỏ nhưng đại diện

Giả định của ví dụ: người dùng lập một biên bản có **4 ảnh**, mỗi ảnh xấp xỉ **2 MB**, lưu ngoại tuyến, đóng/mở app và gửi lên khi mạng trở lại. Các con số chỉ dành cho bài tập minh họa, không phải cam kết sản phẩm. PoC nên tích hợp thành một luồng:

~~~mermaid
flowchart LR
    A["Mở form biên bản"] --> B["Xin quyền/chọn ảnh"]
    B --> C["Chép ảnh vào vùng lưu bền vững"]
    C --> D["Lưu biên bản vào cơ sở dữ liệu"]
    D --> E["Ghi hàng đợi upload"]
    E --> F{"Có mạng và được phép chạy?"}
    F -->|Chưa| G["Giữ trạng thái chờ"]
    G --> F
    F -->|Có| H["Gửi lên API, có khóa chống trùng"]
    H --> I{"Máy chủ xác nhận?"}
    I -->|Thành công| J["Đánh dấu đã đồng bộ"]
    I -->|Lỗi| K["Ghi lỗi, thử lại có kiểm soát"]
    K --> E
~~~

Kiểm tra ba điều kiện cơ bản: **không mất dữ liệu**, **không tạo bản ghi trùng khi gửi lại**, **người dùng nhìn thấy trạng thái thực**. Plugin camera chỉ giải quyết một phần nhỏ của luồng này; khả năng lưu ảnh và đồng bộ phải được đánh giá bằng kiến trúc ứng dụng hoàn chỉnh.

### 7.2. Ma trận kiểm thử

| Thử nghiệm | Cách thực hiện | Điều kiện đạt |
| --- | --- | --- |
| **Build phát hành** | Build sạch Android và iOS với cấu hình minification/signing/kiến trúc phù hợp. | Không lỗi tích hợp; ứng dụng chạy trên các thiết bị mục tiêu. |
| **Quyền bị từ chối/thu hồi** | Từ chối camera/vị trí, cấp lại, thu hồi trong Settings. | Không crash; thông báo rõ; luồng nghiệp vụ có đường xử lý phù hợp. |
| **Ngoại tuyến thật** | Bật chế độ máy bay, lưu biên bản và ảnh; đóng/mở app. | Biên bản, ảnh và trạng thái chờ vẫn truy cập được. |
| **Kết nối chập chờn** | Ngắt mạng giữa upload, mở lại nhiều lần, thử lại. | Không tạo bản ghi trùng; tiến độ/phần lỗi được ghi lại. |
| **Vòng đời** | Chuyển app sang nền, xoay màn hình, hệ thống thu hồi tài nguyên, khởi động lại. | Không mất trạng thái, không giữ tài nguyên khi không cần, tiếp tục được khi hợp lệ. |
| **Giới hạn tác vụ nền** | Kiểm tra điều kiện pin, chính sách OS, kết nối mạng và khi app bị kết thúc. | Hành vi khớp yêu cầu đã công bố; không hứa thời điểm chạy ngoài khả năng OS. |
| **Hiệu năng** | Lặp thao tác chụp ảnh/đọc dữ liệu trên thiết bị cấu hình thấp. | Không đóng băng UI; RAM, pin, thời gian thao tác và kích thước gói trong ngưỡng dự án. |
| **Nâng cấp** | Nâng version plugin hoặc framework trên nhánh thử; build, migration dữ liệu và chạy lại luồng chính. | Không mất dữ liệu; thay đổi và công sức nâng cấp được ghi nhận. |

**Thiết bị thử:** tối thiểu nên có thiết bị Android và iPhone thật theo mức OS thấp nhất ứng dụng hỗ trợ và một phiên bản mới hơn (tùy khả năng), với cấu hình có thể tái hiện lỗi. Simulator/emulator hữu ích nhưng không thay thế được kiểm chứng camera, hiệu năng, pin và vòng đời trong điều kiện thực.

Đừng chọn một plugin chỉ vì chạy được “happy path”. Bản thử nghiệm hữu ích nhất thường là khi **người dùng từ chối quyền, mất mạng, ứng dụng bị hệ thống dừng hoặc bản nâng cấp thay đổi cách plugin khởi tạo**.

### 7.3. Tách các hứa hẹn nền tảng khỏi tính năng sản phẩm

Để đánh giá một thư viện xử lý nền, hãy ghi rõ hai cột:

| Cam kết ở mức sản phẩm | Phụ thuộc thực tế vào nền tảng |
| --- | --- |
| Người dùng có thể lưu biên bản khi offline. | Tầng dữ liệu cục bộ phải lưu bền vững trước khi xác nhận hoàn tất. |
| Bản ghi được gửi khi kết nối lại. | App thử gửi khi hoạt động; tác vụ nền chỉ chạy khi OS cho phép, có retry. |
| Không mất dữ liệu khi tắt/mở app. | Ảnh và DB không nằm độc quyền trong cache tạm; có cơ chế phục hồi trạng thái. |
| Trạng thái đồng bộ đáng tin cậy. | Máy chủ trả kết quả xác nhận; ứng dụng ghi nhận trạng thái và khóa chống gửi trùng. |

Nếu nghiệp vụ thực sự yêu cầu thu thập vị trí liên tục ở nền hoặc xử lý đúng thời điểm đã định, hãy coi đó là **ràng buộc kiến trúc cần PoC riêng**. Việc plugin khai báo hỗ trợ background không đủ để vượt qua điều kiện bắt buộc.

## 8. Thiết kế để có thể thay thế thư viện

Một lựa chọn tốt còn phải có khả năng **gỡ bỏ hoặc thay thế** nếu thư viện đổi giấy phép, không tương thích OS hoặc xuất hiện vấn đề bảo mật. Hạn chế để API cụ thể của plugin lan khắp tầng nghiệp vụ.

~~~mermaid
flowchart TD
    A["Màn hình tạo biên bản"] --> B["Use case / nghiệp vụ"]
    B --> C["Cổng CameraPort"]
    B --> D["Cổng LocalStore"]
    B --> E["Cổng SyncScheduler"]
    C --> F["Adapter plugin camera / API native"]
    D --> G["Adapter SQLite/Room/Core Data/khác"]
    E --> H["Adapter WorkManager/BackgroundTasks/khác"]
~~~

Ví dụ bằng Kotlin mang tính minh họa: tầng nghiệp vụ chỉ phụ thuộc **hợp đồng (interface)**, còn mã plugin nằm ở adapter:

~~~kotlin
sealed interface CaptureOutcome {
    data class Success(val permanentLocalPath: String) : CaptureOutcome
    data object PermissionDenied : CaptureOutcome
    data class Failure(val reason: String) : CaptureOutcome
}

interface CameraPort {
    suspend fun takeAndPersistPhoto(): CaptureOutcome
}

class AddInspectionPhoto(private val camera: CameraPort) {
    suspend fun execute(): CaptureOutcome {
        return camera.takeAndPersistPhoto()
    }
}
~~~

Ở ví dụ này, **hợp đồng** yêu cầu trả đường dẫn đến tệp cục bộ đã được lưu bền vững, thay vì trả một URI tạm rồi để từng màn hình xử lý theo cách khác nhau. Adapter có trách nhiệm xin quyền theo luồng UI thích hợp, sử dụng plugin hoặc API native, sao chép tệp an toàn và xử lý lỗi. Mã trên **không** tự xin quyền, lưu ảnh, mã hóa hay lập lịch nền; đó là các phần phải triển khai và kiểm thử ở adapter. Trong Flutter, React Native, Swift hoặc TypeScript, nguyên tắc tách interface với thư viện cụ thể vẫn tương tự.

Khi thiết kế ranh giới phụ thuộc, nên:

- Chỉ đưa vào tầng nghiệp vụ **kiểu dữ liệu của ứng dụng**, hạn chế truyền thẳng đối tượng/exception đặc thù package.
- Chuẩn hóa trạng thái thành công, từ chối quyền, hủy thao tác và lỗi; có thông điệp phù hợp cho UI.
- Giới hạn quyền truy cập network/thiết bị và cấu hình SDK ở một chỗ có chủ sở hữu rõ ràng.
- Viết test cho quy tắc nghiệp vụ bằng fake adapter; kiểm thử thiết bị thật cho plugin và đường đi native.
- Ghi kế hoạch thay thế: phần nào cần đổi, dữ liệu có cần migration, có thể rollback về phiên bản nào.

Không phải thư viện nào cũng cần một tầng abstraction phức tạp. Với thư viện thuần tính toán nhỏ, ít rủi ro, việc bọc nhiều lớp có thể không đáng giá. Ưu tiên cô lập những phụ thuộc **khó thay thế, chứa dữ liệu nhạy cảm, chạy nền hoặc bám sâu vào SDK nền tảng**.

## 9. Quản trị phụ thuộc sau khi đã lựa chọn

Quyết định chọn package chỉ là điểm khởi đầu. Khi ứng dụng đi vào sản xuất, nhóm cần biết **phiên bản nào đang nằm trong bản phát hành nào**, cách kiểm tra bản cập nhật và ai chịu trách nhiệm khi có sự cố.

### 9.1. Khóa phiên bản và tái lập bản build

Mỗi hệ sinh thái có cơ chế riêng:

| Công cụ/hệ sinh thái | Điểm cần quản lý |
| --- | --- |
| **Android/Gradle** | Khai báo phiên bản rõ ràng qua dependency/version catalog, xem cây dependency và sử dụng dependency locking/verification khi phù hợp. |
| **iOS/Swift Package Manager** | Theo dõi package và bản được resolve, lưu trạng thái resolve phù hợp với ứng dụng và build pipeline. |
| **CocoaPods** | Theo dõi Podfile và Podfile.lock nếu dự án dùng Pods; kiểm tra thay đổi Pod khi nâng cấp plugin native. |
| **Flutter/Dart** | Khai báo constraints trong pubspec.yaml và quản lý pubspec.lock cho ứng dụng; xem các package bắc cầu. |
| **React Native/Node** | Khai báo dependencies trong package.json và quản lý lockfile tương ứng với npm/Yarn/pnpm; theo dõi thêm Gradle/Pods ở phần native. |
| **Capacitor/hybrid** | Quản lý lockfile JavaScript đồng thời kiểm soát phiên bản plugin, Android/iOS project và native dependencies. |

Nguyên tắc: tránh để CI tự chọn một tập phiên bản mới mà nhóm chưa thử ngay trước ngày phát hành. Bản phát hành phải có khả năng truy vết tới commit, lockfile, toolchain, package thực tế và cấu hình build. Từng hệ sinh thái có quy tắc lockfile khác nhau giữa **ứng dụng** và **thư viện phát hành cho người khác**; áp dụng đúng vai trò của dự án.

### 9.2. Quy trình nâng cấp có kiểm soát

1. **Phát hiện:** công cụ theo dõi dependency/advisory hoặc người chịu trách nhiệm phát hiện phiên bản mới, lỗ hổng hay thông báo sắp ngừng hỗ trợ.
2. **Đánh giá tác động:** xem release notes, breaking changes, quyền, SDK tối thiểu, dependency bắc cầu, giấy phép và đường migration.
3. **Tạo nhánh cập nhật:** chỉ thay đổi gói dự định và phần bắt buộc đi kèm; ghi lại version trước/sau.
4. **Kiểm thử:** build release, chạy kiểm thử tự động hữu ích và kịch bản thiết bị thật cho những tính năng mà plugin chạm tới.
5. **Phát hành:** đưa qua kênh thử nghiệm, theo dõi crash, lỗi nghiệp vụ, hiệu năng và sự cố quyền; mở rộng rollout khi đủ bằng chứng.
6. **Khôi phục:** nếu có lỗi, dừng rollout và quay về **bản ứng dụng/phụ thuộc đã kiểm chứng** hoặc phát hành bản sửa; lưu ý không phải mọi cửa hàng hay migration dữ liệu đều hỗ trợ quay về ngay phiên bản cũ.

Đặc biệt thận trọng với cập nhật thay đổi **schema dữ liệu ngoại tuyến**. Nếu bản mới nâng cấu trúc cơ sở dữ liệu rồi người dùng cài bản cũ, rollback có thể không mở được dữ liệu. Trước khi phát hành cần kiểm tra migration, backup theo chính sách sản phẩm và phương án khôi phục phù hợp.

### 9.3. Khi nào phải đánh giá lại?

- SDK Android/iOS hoặc phiên bản framework tăng khiến plugin lỗi build, thiếu API mới hoặc không xử lý đúng vòng đời.
- Phát hiện lỗ hổng có thể tác động trực tiếp đến ứng dụng, thay đổi quyền truy cập hoặc hành vi thu thập dữ liệu.
- Package chuyển chủ sở hữu, đổi giấy phép, ngừng bảo trì hoặc nhà cung cấp tuyên bố dừng dịch vụ.
- Dữ liệu hoặc tác vụ mở rộng vượt giới hạn hiệu năng, dung lượng, chi phí hay hỗ trợ thiết bị ban đầu.
- Ứng dụng chuẩn bị chuyển từ tính năng chạy khi app mở sang yêu cầu **vị trí/tác vụ nền** với điều kiện chặt hơn.

Không nhất thiết thay ngay mọi thư viện ít cập nhật; phải dựa trên tác động và bằng chứng. Ngược lại, không nên trì hoãn rủi ro nghiêm trọng chỉ vì việc thay thế tốn công.

## 10. Tình huống đầy đủ: chọn thành phần cho ứng dụng kiểm tra thiết bị

Một đội phát triển ứng dụng trên Android và iOS cần: đăng nhập, ghi biên bản tại công trường, chụp ảnh, truy xuất dữ liệu đã tải về khi mất mạng, đồng bộ lại khi kết nối phục hồi. Nhóm đang cân nhắc native hoặc một framework đa nền tảng. Đây là **tình huống minh họa**, không gắn với một nhà cung cấp cụ thể.

### 10.1. Phân rã quyết định

| Thành phần cần chọn | Lựa chọn có thể so sánh | Thử nghiệm/ràng buộc quan trọng |
| --- | --- | --- |
| **Chụp/chọn ảnh** | API camera native; plugin camera tương ứng framework. | Xin/từ chối quyền, trả ảnh thật, kích thước file, ảnh tạm và ảnh lưu bền vững, vòng đời. |
| **Lưu biên bản** | Room/SQLite Android, Core Data/SwiftData hoặc giải pháp phù hợp iOS; thư viện DB chia sẻ nếu dùng đa nền tảng. | Giao dịch, migration, khóa/phiên, tính bền vững sau đóng/mở, khôi phục dữ liệu. |
| **Hàng đợi và upload** | Mã nghiệp vụ với thư viện HTTP; adapter lập lịch phù hợp OS. | Idempotency, mạng yếu, retry/backoff, chính sách pin, trạng thái quan sát được. |
| **Vị trí khi cần** | API native hoặc plugin/location adapter. | Chỉ xin quyền theo nhu cầu, độ chính xác và tính khả dụng khi không có mạng. |
| **Đăng nhập và bí mật** | SDK xác thực phù hợp; cơ chế lưu token an toàn của nền tảng qua thư viện được kiểm chứng. | Chống lộ token, refresh/session expiry, sign-out, tác động của khóa thiết bị/backup. |
| **Theo dõi lỗi** | Crash reporting/telemetry SDK hoặc phương án tự vận hành. | Dữ liệu gửi ra ngoài, thông tin nhận dạng, lọc log, chi phí và khai báo riêng tư. |

### 10.2. Quyết định giả định và điều kiện áp dụng

Nếu các luồng Android/iOS gần như giống nhau và nhóm có kỹ năng phù hợp, một framework đa nền tảng có thể dùng chung UI và logic nghiệp vụ, với **adapter native** cho những plugin nhạy cảm. Nếu sản phẩm đòi hỏi camera chuyên biệt, kết nối phần cứng sâu và các cơ chế nền khác nhau nhiều giữa hai hệ điều hành, native hoặc giải pháp chia sẻ chủ yếu tầng nghiệp vụ có thể phù hợp hơn.

Để quyết định giữa hai hướng, nhóm phải thực hiện **cùng một bộ PoC** và đo các chỉ số có ý nghĩa với sản phẩm: tỷ lệ lưu thành công biên bản khi offline, tỷ lệ ảnh giữ được sau khởi động lại, số yêu cầu bị lặp sau reconnect, thời gian hoàn tất đồng bộ và lượng công sức sửa lỗi riêng Android/iOS. Không dùng “ít dòng mã” làm thước đo duy nhất.

Nếu plugin camera đạt tính năng nhưng liên tục lỗi khi iOS nâng SDK, lựa chọn hợp lý có thể là **giữ framework đa nền tảng cho phần còn lại và viết adapter camera native**. Nếu chính plugin đó là nền tảng của rất nhiều màn hình, chi phí thay thế cao hơn; quyết định cần được ghi cùng rủi ro và kế hoạch chuyển đổi.

## 11. Các sai lầm thường gặp

| Sai lầm | Hệ quả | Cách tránh |
| --- | --- | --- |
| Chọn package dựa vào lượt tải/số sao. | Không phát hiện thiếu tính năng hay bảo trì yếu trên OS mục tiêu. | Dùng yêu cầu, hard gates, bằng chứng và PoC. |
| Chỉ đọc README hoặc chạy trên emulator. | Bỏ sót lỗi camera, quyền, ký phát hành, pin và background. | Build release và kiểm tra thiết bị thật. |
| Chỉ kiểm tra phụ thuộc trực tiếp. | Bỏ sót package bắc cầu, quyền hoặc rủi ro chuỗi cung ứng. | Xem cây dependency và hiện vật thực tế. |
| Không kiểm tra privacy/license. | SDK thu thập dữ liệu ngoài dự kiến, khó phát hành hoặc vi phạm điều khoản. | Vẽ luồng dữ liệu, xem license/terms, kiểm tra khai báo nền tảng. |
| Cho plugin trả URI tạm rồi coi như lưu xong. | Mất ảnh khi cache bị dọn, ứng dụng bị đóng hoặc thiết bị khởi động lại. | Sao chép vào nơi lưu phù hợp trước khi xác nhận thành công. |
| Tin tuyệt đối vào tác vụ nền của plugin. | Đồng bộ trễ hoặc không chạy ở trạng thái bị giới hạn. | Dùng API nền tảng phù hợp, xây retry và công bố đúng điều kiện. |
| Cập nhật tự do trong ngày phát hành. | Build khó tái lập, phát sinh breaking changes không được kiểm chứng. | Lock version, đọc release notes và kiểm thử nâng cấp. |
| Để SDK rải khắp codebase. | Khó thay thế khi nhà cung cấp ngừng hỗ trợ. | Cô lập phụ thuộc rủi ro cao qua adapter rõ ràng. |

## 12. Bài tập vận dụng

Một sản phẩm quản lý bảo trì thiết bị đang xây trên Android và iOS. Người dùng tạo biên bản gồm tối đa **5 ảnh**, lưu khi không có mạng và gửi lại khi kết nối phục hồi. Nhóm muốn đánh giá **hai plugin camera** và **một thư viện lưu dữ liệu cục bộ**. Công ty chưa yêu cầu đồng bộ đúng giờ khi người dùng đã tắt ứng dụng.

**Yêu cầu thực hiện:**

1. Viết **6 tiêu chí** có thể đo/kiểm chứng để chọn plugin camera. Chỉ ra tối thiểu **3 hard gates**, bao gồm một điều kiện về quyền/truy cập dữ liệu.
2. Tạo bảng chấm điểm có trọng số tổng 100%, thang điểm 1–5. Nêu rõ vì sao chỉ so sánh điểm sau khi các hard gates đều đạt.
3. Thiết kế **5 kịch bản PoC** trên cả Android và iOS, trong đó có ít nhất một kịch bản từ chối quyền, một kịch bản mất mạng và một kịch bản đóng/mở ứng dụng.
4. Xác định cách tách plugin khỏi nghiệp vụ và nơi ứng dụng phải lưu ảnh, biên bản, trạng thái đồng bộ để có thể khôi phục sau khi khởi động lại.
5. Viết đoạn quyết định kiến trúc ngắn: phương án được chọn, bằng chứng, điều kiện cần kiểm tra lại khi Android/iOS nâng phiên bản, người chịu trách nhiệm và phương án thay thế.

**Gợi ý tự đối chiếu:** Câu trả lời đạt yêu cầu không khẳng định một plugin “hỗ trợ offline” chỉ vì nó trả về ảnh. Ứng dụng phải lưu dữ liệu và ảnh bền vững, có hàng đợi retry cùng cơ chế chống gửi trùng, xử lý được quyền bị từ chối và kiểm tra chính xác hành vi trên thiết bị mục tiêu. Các đánh giá thiếu bằng chứng phải ghi **CHƯA XÁC MINH** thay vì tự cho điểm cao.

## 13. Checklist trước khi tích hợp và tài liệu tham khảo

Trước khi đưa thư viện/plugin vào ứng dụng, nhóm nên kiểm tra lần cuối:

- [ ] Mục đích sử dụng và tiêu chí chấp nhận đã được viết thành yêu cầu kiểm thử.
- [ ] Đúng package/publisher/version; đã nhận diện phụ thuộc bắc cầu và license.
- [ ] Các hard gates về Android/iOS, quyền riêng tư, bảo mật, phân phối và bảo trì đều đạt hoặc có quyết định xử lý rõ ràng.
- [ ] Đã kiểm tra quyền, luồng dữ liệu, manifest/entitlements và các yêu cầu khai báo khi phát hành.
- [ ] PoC chạy trên thiết bị thật với quyền bị từ chối, mất mạng, vòng đời, cấu hình release và nâng cấp phù hợp.
- [ ] Có phương án cô lập, thay thế, theo dõi phiên bản và rollback/migration.
- [ ] Có người sở hữu quyết định, lưu bằng chứng và thời điểm xem xét lại.

Các tài liệu chính thức để tra cứu khi cần kiểm tra chi tiết phiên bản và công cụ:

- [Android Developers – Dependencies](https://developer.android.com/build/dependencies) và [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) – quản lý phụ thuộc, cấu hình Android và công việc nền.
- [Apple Developer Documentation](https://developer.apple.com/documentation/) và [Swift Package Manager](https://www.swift.org/package-manager/) – SDK iOS, quyền, phân phối và package.
- [Flutter – Packages and plugins](https://docs.flutter.dev/packages-and-plugins/using-packages), [React Native](https://reactnative.dev/docs/getting-started), [Kotlin Multiplatform](https://kotlinlang.org/docs/multiplatform.html) và [Capacitor](https://capacitorjs.com/docs) – tích hợp thư viện và mã nền tảng.
- [OWASP Mobile Application Security](https://mas.owasp.org/) – yêu cầu, hướng dẫn đánh giá bảo mật ứng dụng di động.
- [OpenSSF Scorecard](https://securityscorecards.dev/), [SPDX](https://spdx.dev/) và [CycloneDX](https://cyclonedx.org/) – tín hiệu về chuỗi cung ứng và định dạng danh mục thành phần phần mềm.

Nguyên tắc xuyên suốt là **đánh giá toàn bộ chi phí và khả năng kiểm soát**, từ build đến phát hành và bảo trì. Một thư viện tốt cho sản phẩm là thư viện đáp ứng yêu cầu đã được kiểm chứng, có rủi ro hiểu rõ và vẫn có đường sửa chữa hoặc thay thế khi Android, iOS hay nhu cầu người dùng thay đổi.
