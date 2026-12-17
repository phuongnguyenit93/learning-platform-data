# Phân biệt mức SDK biên dịch, phiên bản đích và phiên bản hỗ trợ tối thiểu

Khi tạo ứng dụng Android, lập trình viên thường thấy ba giá trị **compileSdk**, **targetSdk** và **minSdk** trong cấu hình Gradle. Chúng cùng dùng số API Level nên dễ bị hiểu nhầm là ba cách viết của cùng một “phiên bản Android”. Thực tế, mỗi giá trị giải quyết một câu hỏi khác nhau:

- **Ứng dụng có thể tham chiếu những API Android nào khi biên dịch?** → compileSdk.
- **Ứng dụng khai báo đã được chuẩn bị cho nhóm hành vi tương thích nào của hệ điều hành?** → targetSdk.
- **Thiết bị Android cũ nhất mà ứng dụng cho phép cài đặt là gì?** → minSdk.

Với iOS cũng phải xác định **SDK dùng để build** và **phiên bản iOS thấp nhất được hỗ trợ**, nhưng không có cặp tham số tương đương trực tiếp cả về tên lẫn chức năng với targetSdk của Android.

Bài học thuộc chương **Dự án và SDK** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, sử dụng SDK gốc, xử lý vòng đời, quyền, lưu trữ ngoại tuyến, tác vụ nền và đánh giá giải pháp đa nền tảng. Việc chọn phiên bản SDK ảnh hưởng tới khả năng dùng API, chính sách hệ điều hành, danh sách thiết bị hỗ trợ, công sức kiểm thử và điều kiện phát hành.

> **Phạm vi ví dụ:** các con số API Level và phiên bản iOS trong bài là **giả định để học**, không phải khuyến nghị phiên bản hiện hành cho Google Play/App Store. Yêu cầu cửa hàng, SDK và toolchain thay đổi theo thời gian; trước mỗi đợt phát hành cần kiểm tra chính sách mới nhất và khả năng hỗ trợ thực tế của bộ công cụ dự án.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích sự khác biệt của compileSdk, targetSdk và minSdk trên Android qua cấu hình Gradle và các tình huống chạy thực tế.
2. Hiểu vì sao **biên dịch được** một API mới không đồng nghĩa **gọi được** API đó trên mọi thiết bị.
3. Phân biệt hành vi do **phiên bản Android đang chạy** quyết định và hành vi **được kiểm soát thêm bằng targetSdk**.
4. Hiểu liên hệ giữa SDK iOS trong Xcode, **iOS Deployment Target**, điều kiện kiểm tra API tại runtime và yêu cầu của App Store.
5. Xác định ảnh hưởng của SDK tới dependency, quyền truy cập, vòng đời, tác vụ nền và hỗ trợ đa nền tảng.
6. Lập ma trận kiểm thử, kế hoạch nâng targetSdk và tiêu chí phát hành phù hợp với sản phẩm.

## 2. Ba giá trị Android trong một bảng

| Thuộc tính | Câu hỏi nó trả lời | Tác động chính | Không nên suy ra |
|---|---|---|---|
| **compileSdk** | Mã được biên dịch với tập định nghĩa API Android ở mức nào? | Các lớp, phương thức, hằng số Android framework có thể tham chiếu; kiểm tra của công cụ build | Thiết bị phải có Android ở mức đó; ứng dụng tự động nhận toàn bộ hành vi của Android đó |
| **targetSdk** | Ứng dụng khai báo nhắm tới mức hành vi tương thích nào? | Một số thay đổi hành vi của OS, quyền, bảo mật, giao diện và hạn chế nền theo điều kiện phiên bản OS/target | Chỉ chạy trên thiết bị có API Level đúng bằng hoặc lớn hơn targetSdk |
| **minSdk** | API Level Android thấp nhất sản phẩm cam kết cho phép cài và chạy là bao nhiêu? | Điều kiện tương thích cài đặt cơ bản; giới hạn API cũ cần hỗ trợ, kiểm thử và nhánh tương thích | Mọi API dùng khi compile đều tồn tại ở mức min; mọi thiết bị đạt min đều chắc chắn cài được |

Ví dụ học tập: **compileSdk = 35, targetSdk = 35, minSdk = 24**.

- Ứng dụng biên dịch dựa trên các định nghĩa API Android tới mức 35.
- Ứng dụng khai báo nhắm tới mức tương thích 35; các thay đổi hệ điều hành có điều kiện về targetSdk sẽ xét giá trị này khi chạy trên phiên bản OS có áp dụng quy tắc tương ứng.
- Thiết bị dùng Android có API Level **từ 24 trở lên** có thể đáp ứng điều kiện minSdk, nhưng còn phải đáp ứng những điều kiện khác của ứng dụng như ABI, tính năng phần cứng, hình thức phân phối và chính sách cài đặt.

**Mốc minSdk là giới hạn dưới, không phải tập thiết bị được bảo đảm chạy tốt.** Một điện thoại API 24 có thể cài nhưng thiếu camera cần thiết, bộ nhớ quá thấp hoặc không hỗ trợ thư viện native; tất cả cần được cân nhắc riêng.

### 2.1. Nhớ bằng ba phép thử

Giả sử ứng dụng có thể chạy trên máy Android API 24 và API 35:

1. Muốn **viết mã gọi một phương thức framework được bổ sung ở API 33**, cần compileSdk đủ mới để compiler biết phương thức đó.
2. Muốn **gọi phương thức ấy trên máy API 24**, phải có nhánh tương thích hoặc không thực thi lời gọi; compileSdk không thể bổ sung phương thức mới vào hệ điều hành cũ.
3. Muốn **phát hành tới người dùng máy API 24**, minSdk không được cao hơn 24 và các phụ thuộc/chức năng cần hoạt động đúng ở môi trường đó.

Nếu sau này nâng targetSdk, máy API 24 không tự nhiên bị loại chỉ vì targetSdk tăng. Tuy nhiên, một số hành vi khi ứng dụng chạy trên hệ điều hành mới có thể thay đổi và cần thử nghiệm lại.

## 3. Đọc và đặt ba giá trị trong dự án Android

Trong ứng dụng Android dùng **Gradle Kotlin DSL**, các giá trị thường nằm trong tệp build của module ứng dụng:

~~~kotlin
// Ví dụ minh họa trong build.gradle.kts của module app.
// Các phiên bản plugin, cấu hình khác và SDK đã cài cần khớp dự án thực tế.
plugins {
    id("com.android.application")
    id("org.jetbrains.kotlin.android")
}

android {
    namespace = "com.example.fieldnotes"

    compileSdk = 35

    defaultConfig {
        applicationId = "com.example.fieldnotes"
        minSdk = 24
        targetSdk = 35

        versionCode = 1
        versionName = "1.0"
    }
}
~~~

Điểm cần phân biệt:

- **compileSdk** đặt ở cấp cấu hình android của module, quyết định môi trường biên dịch Android framework.
- **minSdk** và **targetSdk** thường đặt trong defaultConfig; dự án có thể có cấu hình theo flavor/variant và cần xem giá trị cuối cùng của từng biến thể.
- **namespace** là không gian tên cho mã/tài nguyên được sinh; **applicationId** là định danh ứng dụng Android được phân phối. Chúng không phải tham số chọn phiên bản OS.
- **versionCode** và **versionName** là phiên bản của **ứng dụng**. Đừng nhầm “ứng dụng bản 1.0” với “Android API 24/35”.

Trong dự án dùng Gradle Groovy DSL, cú pháp biểu diễn khác, nhưng ý nghĩa ba thuộc tính không đổi.

### 3.1. Đừng nhầm API Level với tên hệ điều hành

Android có tên phiên bản hướng người dùng (ví dụ Android 13, Android 14, Android 15) và **API Level** cho SDK. Bảng ánh xạ là dữ liệu của nền tảng; giá trị 35 không có nghĩa “Android 35”. Trong bài, ta dùng số API Level để tránh nhầm khi viết điều kiện runtime.

Để kiểm tra API Level **thực tế của thiết bị Android** khi gỡ lỗi, có thể dùng:

~~~bash
adb shell getprop ro.build.version.sdk
~~~

Giá trị lệnh trả về là API Level của thiết bị đang kết nối; nó **không** phải compileSdk hay targetSdk của ứng dụng. Các tham số build cần xem trong cấu hình Gradle, thông tin manifest cuối cùng hoặc báo cáo công cụ xây dựng.

### 3.2. Các SDK khác không nằm trong ba số này

Một dự án di động có thể đồng thời sử dụng:

| Thành phần | Vai trò | Dễ nhầm với |
|---|---|---|
| Android **compileSdk** | Phiên bản Android framework API tại lúc biên dịch | Phiên bản Android đang chạy |
| Android **targetSdk** | Khai báo mức hành vi tương thích của ứng dụng | Phiên bản Android thấp nhất |
| Android **minSdk** | Ngưỡng hỗ trợ cài đặt Android thấp nhất | Phiên bản thư viện hoặc Kotlin |
| **Android Gradle Plugin (AGP)** | Plugin điều phối build, manifest, resource, lint, packaging | Android SDK API Level |
| **Gradle** | Hệ thống build và dependency | AGP hoặc Android runtime |
| **JDK/Java language level** | Môi trường và cú pháp Java phục vụ build | minSdk Android |
| **Kotlin compiler** | Biên dịch ngôn ngữ Kotlin; có ràng buộc phiên bản/toolchain | compileSdk Android |
| **AndroidX/library version** | Phiên bản thư viện được đóng gói hoặc liên kết | targetSdk Android |
| **Build Tools** | Các công cụ phục vụ xây dựng gói ứng dụng | SDK của thiết bị người dùng |

Có thể cần nâng AGP/JDK/Gradle để dùng compileSdk mới; các phiên bản này phải tương thích nhau. Ngược lại, nâng compileSdk đơn lẻ không tự nâng targetSdk, minSdk, Kotlin hay AGP. Một số thư viện khai báo yêu cầu compileSdk tối thiểu, làm build không hợp lệ nếu dự án đang biên dịch với API quá cũ.

## 4. compileSdk: quyền *tham chiếu* API khi biên dịch

### 4.1. compileSdk giải quyết điều gì?

Compiler phải biết kiểu dữ liệu, hằng số và chữ ký phương thức của API Android trong source code. Khi viết mã dùng một API được bổ sung ở phiên bản mới, compileSdk phải đủ mới để cung cấp định nghĩa đó.

Ví dụ, framework thêm tính năng ở API 33. Dự án compileSdk = 35 có thể tham chiếu những định nghĩa API 33. Nhưng **điều đó không đồng nghĩa phương thức mới có mặt trên Android API 24**. Khi ứng dụng chạy, hệ điều hành cung cấp implementation thực tế của chính hệ điều hành ấy.

Hình dung:

~~~text
LÚC BIÊN DỊCH                        LÚC CHẠY
-----------------------------        ---------------------------
Source code                          APK/AAB được cài trên máy
    ↓                                        ↓
compileSdk = 35                     Android API = 24 / 33 / 35
    ↓                                        ↓
Compiler biết API đến 35            OS chỉ có API thực của máy
    ↓                                        ↓
Tạo bytecode / gói ứng dụng          Code phải chọn nhánh tương thích
~~~

SDK định nghĩa API tại thời điểm build **không bị đóng gói nguyên một hệ điều hành Android mới** vào APK/AAB. Một thư viện tương thích có thể tự cung cấp chức năng thay thế trong một số trường hợp; đó là đặc tính của **thư viện**, không phải phép màu từ compileSdk.

### 4.2. Kiểm tra API tại runtime

Ví dụ ứng dụng cần tạo **notification channel** (API 26+) nhưng hỗ trợ cả API 24:

~~~kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

fun createSyncNotificationChannel(context: Context) {
    if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        val manager = context.getSystemService(
            Context.NOTIFICATION_SERVICE,
        ) as NotificationManager

        val channel = NotificationChannel(
            "sync",
            "Đồng bộ",
            NotificationManager.IMPORTANCE_LOW,
        )
        manager.createNotificationChannel(channel)
    }
}
~~~

Ở đây:

- compileSdk phải bao gồm định nghĩa NotificationChannel.
- minSdk = 24 nghĩa là trên thiết bị API 24–25, nhánh tạo channel không được thực thi.
- Android API 26 trở lên có chức năng channel; logic thông báo thực tế còn phụ thuộc quyền, chính sách hệ điều hành và cấu hình khác.
- targetSdk không khiến NotificationChannel tự xuất hiện trên API 24.

Mẫu kiểm tra phiên bản là:

~~~kotlin
if (Build.VERSION.SDK_INT >= requiredApiLevel) {
    // Chỉ dùng framework API mới trong nhánh đã được kiểm tra.
} else {
    // Giải pháp tương thích, giảm chức năng hoặc giải thích giới hạn.
}
~~~

Đoạn trên là **giả mã** (requiredApiLevel cần là một hằng số thực sự được định nghĩa). Trong mã thật, dùng Android Lint, annotation và cấu trúc điều kiện phù hợp để kiểm tra API mới; cần thử trên máy thực ở nhánh cũ và mới.

### 4.3. Tránh hai sai lầm đối nghịch

**Sai lầm 1: “Đã nâng compileSdk nên bỏ kiểm tra phiên bản.”** Điều này có thể dẫn đến lỗi runtime khi gọi API không tồn tại trên OS cũ.

**Sai lầm 2: “Mọi tính năng mới đều phải bỏ hỗ trợ thiết bị cũ.”** Có thể giữ minSdk thấp, dùng kiểm tra điều kiện phiên bản và thiết kế phương án thay thế. Ví dụ máy API 24 vẫn nhận thông báo theo cơ chế tương ứng; máy mới có notification channel. Với API không có cách thay thế phù hợp, cần nói rõ tính năng chỉ khả dụng ở một số phiên bản.

### 4.4. Nâng compileSdk không bảo đảm bản build thành công

Nâng compileSdk đôi khi làm xuất hiện cảnh báo/lỗi biên dịch do thay đổi API, khai báo resource, cấu hình plugin hoặc dependency. Cần xác minh tương thích với AGP và SDK được cài. Đây là tác động ở **thời điểm build**, khác với hành vi runtime mà targetSdk chủ yếu tác động.

## 5. targetSdk: mức hành vi tương thích của ứng dụng

### 5.1. targetSdk không phải yêu cầu cài đặt tối thiểu

Giả sử ứng dụng có:

~~~text
compileSdk = 35
targetSdk  = 35
minSdk     = 24
~~~

Trên máy Android API 24, ứng dụng vẫn có thể đáp ứng điều kiện minSdk. Số targetSdk = 35 **không** làm máy API 24 bị từ chối vì “thấp hơn target”. Đây là nhầm lẫn phổ biến nhất khi đọc cấu hình Android.

targetSdk là tín hiệu cho nền tảng rằng ứng dụng đã được kiểm tra và thích nghi với một mức hành vi tương thích nhất định. Khi Android thay đổi quy tắc về quyền, chạy nền, bảo mật hoặc giao diện, một số thay đổi được kích hoạt theo **cả phiên bản OS thực tế lẫn targetSdk**; một số thay đổi khác áp dụng cho mọi ứng dụng trên OS mới, bất kể targetSdk.

### 5.2. Hai điều kiện cần đọc cùng nhau

Không đủ để hỏi “app target 35 chưa?”. Cần hỏi thêm “app đang chạy trên Android nào?”:

| Thiết bị đang chạy | Ứng dụng khai báo targetSdk | Điều cần quan sát |
|---|---|---|
| OS cũ hơn thời điểm xuất hiện tính năng mới | Giá trị cao | API/tính năng chưa tồn tại thì không được kỳ vọng có; cần logic tương thích |
| OS mới có thay đổi **được gate bằng targetSdk** | Giá trị dưới/vượt ngưỡng liên quan | Có thể nhận hành vi tương thích cũ hoặc mới tùy điều kiện được tài liệu OS quy định |
| OS mới có thay đổi **áp dụng cho mọi app** | Bất kỳ giá trị targetSdk | Ứng dụng vẫn chịu thay đổi đó; không thể tránh bằng giữ target thấp |
| OS mới nhưng app chưa được kiểm thử với target cao | Giá trị thấp | Có nguy cơ khi tăng target sau này; không nên coi trì hoãn là giải pháp dài hạn |

Vì vậy, đừng dùng công thức “targetSdk = phiên bản Android mà ứng dụng chạy tốt nhất”. Nó là một khai báo tương thích có tác động cụ thể; chất lượng thật phải được xác minh bằng test.

### 5.3. Ví dụ quyền thông báo trên Android 13+

Android 13 (API 33) đưa quyền thông báo runtime POST_NOTIFICATIONS vào trải nghiệm người dùng. Việc ứng dụng chạy trên Android 13+ và giá trị targetSdk có thể ảnh hưởng tới thời điểm/cách hộp thoại yêu cầu quyền được điều khiển. Với ứng dụng targetSdk ở mức mới phù hợp, ứng dụng có thể chủ động chọn thời điểm yêu cầu theo API permission; với target cũ, hệ điều hành có thể kiểm soát thời điểm xuất hiện trong những điều kiện nhất định.

Điều quan trọng cần kiểm thử:

- Không giả định mọi thiết bị đều hiện hộp thoại giống nhau: Android trước API 33 có cơ chế khác.
- Trên Android 13+, xét trạng thái quyền thực tế và ngoại lệ/phạm vi mà OS cho phép.
- Nếu người dùng từ chối, ứng dụng phải có hành vi hợp lý, không lặp hộp thoại vô hạn.
- Một giá trị targetSdk mới không có nghĩa ứng dụng mặc nhiên được cấp quyền.
- Khi thay targetSdk, thiết kế lại kịch bản cấp/từ chối quyền trên thiết bị tương ứng.

Đây là **ví dụ về hành vi có điều kiện**, không phải bảng đầy đủ cho mọi quyền và mọi bản Android. Khi phát hành, kiểm tra tài liệu thay đổi hành vi chính thức cho **từng API Level** mà dự án nâng target tới.

### 5.4. Lý do cần nâng targetSdk chủ động

Có ba lý do chính:

1. **An toàn và hành vi nền tảng:** khai báo mức mới giúp ứng dụng dùng các chính sách bảo mật và tương thích mới được yêu cầu theo OS.
2. **Yêu cầu phân phối:** Google Play đặt yêu cầu target API Level cho ứng dụng mới/bản cập nhật và có chính sách riêng với ứng dụng cũ; mốc thay đổi theo thời gian.
3. **Giảm nợ tương thích:** càng trì hoãn nâng target, càng nhiều thay đổi hành vi phải thích nghi cùng lúc.

Nâng targetSdk không nhất thiết đồng nghĩa nâng minSdk. Có thể nâng target để đáp ứng thay đổi OS mới mà vẫn duy trì thiết bị Android cũ, miễn việc build, dependencies và kiểm thử thực tế cho phép.

### 5.5. Mở rộng phạm vi kiểm tra khi đổi targetSdk

Đặc biệt cần kiểm tra lại:

- **Quyền và dữ liệu cá nhân:** thông báo, vị trí, camera, ảnh, truy cập tệp, khả năng yêu cầu lại sau từ chối.
- **Tác vụ nền:** giới hạn khởi động/loại foreground service, điều kiện thực thi, hành vi lập lịch; không hứa chính xác thời điểm chạy.
- **Giao diện hệ thống:** thanh trạng thái, window insets, vùng an toàn, bàn phím, điều hướng và hiển thị tràn cạnh ở những phiên bản liên quan.
- **Bảo mật và thành phần app:** exported component, PendingIntent, Intent, truy cập tệp và những yêu cầu manifest được OS áp dụng.
- **Thông báo và xử lý deep link:** quyền, channel, cách mở màn hình từ thông báo.
- **Tương thích với SDK bên thứ ba:** thư viện quảng cáo, analytics, đăng nhập, camera, push, thanh toán; chúng có thể cần cập nhật khi target thay đổi.

**Không phải tất cả mục trên thay đổi ở mọi lần tăng targetSdk**. Cần lập danh sách thay đổi dựa vào các phiên bản vượt qua và thành phần app thực sự dùng, tránh kiểm thử dàn trải nhưng bỏ lỡ phần có rủi ro.

## 6. minSdk: mức Android thấp nhất cam kết hỗ trợ

### 6.1. minSdk và khả năng cài đặt

minSdk = 24 có nghĩa ứng dụng yêu cầu Android API Level 24 trở lên về điều kiện phiên bản. Trên máy API 23, cài đặt có thể bị từ chối vì không đạt mức tối thiểu; trên API 24, máy **vượt qua điều kiện này** nhưng chưa chắc phù hợp với tất cả điều kiện phân phối hoặc phần cứng.

Những yếu tố có thể hạn chế cài/chạy ngoài minSdk:

- Thư viện native hoặc ABI mà ứng dụng đóng gói.
- Tính năng phần cứng được khai báo là bắt buộc, như camera/cảm biến.
- Cấu hình màn hình và đặc điểm thiết bị khi liên quan đến tính tương thích.
- Dependency và plugin có mức minSdk riêng.
- Kênh phân phối, chính sách cửa hàng, khu vực và hạn chế của hệ điều hành.
- RAM, dung lượng lưu trữ, kiến trúc hoặc các điều kiện nghiệp vụ cần thiết.

Việc đặt minSdk thấp nhằm tăng số thiết bị tiềm năng **không tự bảo đảm trải nghiệm chấp nhận được** trên các máy đó.

### 6.2. Đổi minSdk có chi phí và lợi ích gì?

| Thao tác | Lợi ích có thể có | Chi phí/rủi ro |
|---|---|---|
| **Giữ minSdk thấp** | Tiếp cận thêm thiết bị cũ, phục vụ người dùng chưa nâng máy | Cần nhánh tương thích API, hỗ trợ nhiều behavior, test thêm và chọn dependency phù hợp |
| **Nâng minSdk** | Có thể đơn giản hóa code, dùng API mới hơn, giảm phạm vi test | Thiết bị cũ bị loại khỏi phiên bản mới; có tác động sản phẩm và người dùng |
| **Giảm minSdk** | Mở lại khả năng cài trên OS cũ hơn | Phải chứng minh toàn bộ dependency, resource, API và quy trình test tương thích, không chỉ đổi số |

Khi nâng minSdk, cần có dữ liệu từ thiết bị người dùng (nếu được thu thập phù hợp), lợi ích kỹ thuật, yêu cầu bảo mật và chính sách hỗ trợ trước khi quyết định. Một thay đổi ở Gradle có thể biến thành quyết định sản phẩm khiến một nhóm người dùng không nhận được bản cập nhật.

### 6.3. Thư viện có thể ràng buộc minSdk

Giả sử module ứng dụng minSdk = 24 nhưng một thư viện Android khai báo yêu cầu minSdk = 26. Hệ thống build/manifest merger có thể báo xung đột và không thể bảo đảm tính tương thích.

Nhóm phải lựa chọn có căn cứ:

1. Tìm phiên bản thư viện còn hỗ trợ API 24 nếu phù hợp.
2. Thay thế tính năng bằng giải pháp khác hoặc tách nhánh tính năng theo hệ điều hành khi khả thi.
3. Quyết định nâng minSdk lên 26 sau khi đánh giá tác động người dùng và test.
4. Tránh “ép” manifest merger bỏ qua bất tương thích nếu chưa chứng minh mã không gọi API bị thiếu.

Tùy cách phân phối/phụ thuộc, một thư viện còn có thể yêu cầu **compileSdk tối thiểu** hoặc các phiên bản AGP/Kotlin cụ thể. Cần kiểm tra **từng loại ràng buộc** thay vì kết luận đơn giản “library mới yêu cầu Android mới”.

## 7. Bài toán thực tế: cùng một app trên nhiều thiết bị

Cho dự án ví dụ với cấu hình:

~~~text
compileSdk = 35
targetSdk  = 35
minSdk     = 24
~~~

Các thiết bị thử nghiệm giả định có API Level 23, 24, 29, 33 và 35.

| Thiết bị | Qua điều kiện minSdk? | Có API framework được thêm ở 33? | Có phải kiểm tra behavior theo targetSdk? |
|---|---|---|---|
| API **23** | **Không** | Không | Không thể dùng bản app này trên thiết bị dưới mức tối thiểu trong cấu hình bình thường |
| API **24** | Có | **Không** | Những behavior xuất hiện ở OS mới chưa có ở máy này; vẫn phải test đường tương thích |
| API **29** | Có | **Không** | Kiểm tra các chính sách có từ OS này và các behavior tương ứng |
| API **33** | Có | Có | Có, với các thay đổi liên quan ở Android 13 |
| API **35** | Có | Có | Có, với các thay đổi liên quan ở Android 13 và các bản tiếp theo tới mức đang thử |

Bảng chỉ nói **khả năng tồn tại API 33 theo OS** và điều kiện minSdk; không nói mọi thiết bị đều đáp ứng phần cứng, quyền hay chính sách phân phối. targetSdk không làm API 33 “xuất hiện” ở OS 24/29.

### 7.1. Nếu thay riêng compileSdk?

Giả sử từ compileSdk = 34 lên 35 nhưng giữ targetSdk = 34 và minSdk = 24:

- Có thể tham chiếu API mới hơn ở lúc build.
- Chưa tự tuyên bố ứng dụng đã nâng target lên 35.
- Danh sách thiết bị theo điều kiện minSdk vẫn từ API 24.
- Phải xem API mới có cần runtime guard không và kiểm tra thay đổi toolchain.

### 7.2. Nếu thay riêng targetSdk?

Giả sử giữ compileSdk = 35, minSdk = 24, thay targetSdk = 34 lên 35:

- Điều kiện minSdk không đổi.
- Compiler vẫn nhìn cùng một tập Android API.
- Các thay đổi OS có điều kiện target qua ngưỡng 35 có thể áp dụng trên OS hỗ trợ.
- Cần rà soát quyền, giao diện, chạy nền, SDK bên thứ ba và test trên phiên bản OS liên quan.

Các con số chỉ mô tả một lần thay đổi giả định. Với phát hành thật, giá trị target hợp lệ còn phụ thuộc yêu cầu cửa hàng và toolchain đang dùng.

### 7.3. Nếu thay riêng minSdk?

Giả sử từ minSdk = 24 lên 26:

- Máy API 24/25 không còn đáp ứng điều kiện cài phiên bản mới.
- Có thể giảm nhánh xử lý riêng cho API 24/25 nếu không còn cần.
- targetSdk và compileSdk vẫn có thể giữ nguyên.
- Phải có quyết định sản phẩm và phương án hỗ trợ cho người dùng thiết bị cũ.

## 8. iOS: SDK dùng để build và Deployment Target

iOS không sử dụng đúng bộ tên compileSdk / targetSdk / minSdk như Gradle Android. Hai khái niệm gần nhất cần hiểu là:

1. **SDK được Xcode dùng khi biên dịch/link:** định nghĩa các framework/API iOS mà phiên bản Xcode đang cung cấp. Trong Build Settings thường thấy **Base SDK**, **SDKROOT**; với iPhone, giá trị nền tảng có thể là iphoneos cho thiết bị hoặc iphonesimulator cho simulator. SDK cụ thể gắn với Xcode và SDK đã cài.
2. **iOS Deployment Target:** phiên bản iOS thấp nhất mà ứng dụng dự định hỗ trợ, trong build settings thường thể hiện bởi **IPHONEOS_DEPLOYMENT_TARGET**.

### 8.1. Bảng đối chiếu Android và iOS

| Nhu cầu | Android | iOS | Giới hạn của phép đối chiếu |
|---|---|---|---|
| Chọn tập API để biên dịch | **compileSdk** | **iOS SDK trong Xcode / Base SDK** | Cách quản lý SDK và toolchain khác nhau |
| Chọn OS thấp nhất để hỗ trợ | **minSdk** | **iOS Deployment Target** | Android dùng API Level số nguyên; iOS dùng phiên bản hệ điều hành |
| Chọn hành vi tương thích theo khai báo app | **targetSdk** | **Không có một trường iOS tương đương hoàn toàn** | iOS còn có hành vi phụ thuộc SDK liên kết, OS chạy, entitlement, privacy API và chính sách nền tảng |
| Phiên bản của app | **versionCode / versionName** | **build number / marketing version** | Không phải phiên bản SDK hay OS |
| Kiểu/phiên bản ngôn ngữ | Kotlin/Java toolchain | Swift language mode/compiler | Không phải deployment target |

Ví dụ ứng dụng iOS **build bằng một phiên bản Xcode có iOS SDK 17 trở lên**, nhưng **Deployment Target = iOS 16.0**. Mã có thể dùng API chỉ xuất hiện từ iOS 17 nếu thêm kiểm tra availability và có đường phù hợp cho iOS 16.

Không nên gọi “Deployment Target” là bản sao của targetSdk Android: trên iOS, từ **target** trong tên này nói tới **OS tối thiểu**, gần với vai trò của **minSdk**.

### 8.2. Xem và cấu hình deployment target

Trong Xcode, chọn target ứng dụng và kiểm tra **Minimum Deployments / iOS Deployment Target** theo giao diện của phiên bản Xcode đang dùng. Nếu dự án dùng tệp cấu hình build (**.xcconfig**), giá trị có thể xuất hiện như sau:

~~~text
// Ví dụ cấu hình build tham khảo, không phải file hoàn chỉnh.
IPHONEOS_DEPLOYMENT_TARGET = 16.0
SDKROOT = iphoneos
~~~

SDKROOT = iphoneos chọn họ SDK dành cho thiết bị iOS theo cấu hình Xcode; **nó không tự cố định một phiên bản iOS SDK cụ thể**. Phiên bản SDK có sẵn tùy bản Xcode. Khi build cho simulator, build system dùng SDK simulator thích hợp.

Một dự án iOS còn có thể chứa Swift Package, CocoaPods hoặc framework với các ràng buộc nền tảng riêng. Chẳng hạn, Package.swift có thể khai báo nền tảng được hỗ trợ:

~~~swift
// Phần minh họa trong Package.swift
platforms: [
    .iOS(.v16)
]
~~~

Đây là khai báo hỗ trợ của **package**, không tự thay thế mọi cấu hình deployment target của ứng dụng. Nếu một package bắt buộc iOS cao hơn app, cần xử lý ràng buộc phiên bản hoặc chọn dependency khác trước khi phát hành.

### 8.3. Dùng API mới nhưng vẫn hỗ trợ iOS cũ

Ví dụ với SwiftUI: một API view chỉ có từ iOS 17, trong khi app vẫn hỗ trợ iOS 16.

~~~swift
import SwiftUI

struct EmptyInspectionView: View {
    var body: some View {
        if #available(iOS 17.0, *) {
            ContentUnavailableView(
                "Chưa có phiếu",
                systemImage: "tray"
            )
        } else {
            Text("Chưa có phiếu")
        }
    }
}
~~~

Ở đây:

- Xcode/iOS SDK dùng để build phải có định nghĩa **ContentUnavailableView**.
- Deployment Target = 16.0 cho phép ứng dụng có nhánh dùng trên iOS 16.
- Điều kiện **#available(iOS 17.0, *)** bảo đảm chỉ dùng view mới trên phiên bản iOS hỗ trợ.
- Nhánh else cung cấp giao diện thay thế cho iOS cũ.
- Cần test cả hai nhánh trên môi trường có phiên bản OS tương ứng.

Có thể dùng annotation **@available** để diễn tả khả năng có mặt của lớp/hàm, và điều kiện **#available** tại nơi cần gọi API. Điều kiện phiên bản chỉ kiểm tra sự tồn tại của API theo OS; quyền, entitlement, tính năng phần cứng và trạng thái người dùng vẫn có thể cần kiểm tra thêm.

### 8.4. Những điều iOS không ánh xạ 1:1 với targetSdk

Trên iOS, hành vi khi chạy chịu tác động của:

- Phiên bản iOS thực tế và thay đổi áp dụng cho các app trên phiên bản đó.
- SDK mà ứng dụng được biên dịch/liên kết cùng, bao gồm một số quy tắc tương thích của framework.
- Cấu hình deployment target, entitlement, capability và mô tả mục đích truy cập quyền.
- Quy định phát hành của App Store và phiên bản Xcode/iOS SDK được yêu cầu.
- Tình trạng được người dùng cấp quyền, chính sách chạy nền, quản lý bộ nhớ và tài nguyên.

Vì thế, một bảng đối chiếu dạng **Android targetSdk = iOS Deployment Target** là sai về ý nghĩa. Cần đọc tài liệu thay đổi của từng hệ điều hành và kiểm thử hành vi tương ứng.

## 9. Ranh giới của API mới: SDK, phiên bản OS và quyền

Một API mới có thể được biên dịch nhưng việc **thực sự dùng thành công** phụ thuộc nhiều điều kiện.

~~~mermaid
flowchart TD
    A["Muốn dùng một tính năng SDK mới"] --> B{"SDK build biết API?"}
    B -- "Không" --> C["Nâng SDK/toolchain tương thích hoặc chọn API khác"]
    B -- "Có" --> D{"OS chạy hỗ trợ API?"}
    D -- "Không" --> E["Dùng nhánh fallback hoặc giới hạn tính năng"]
    D -- "Có" --> F{"Quyền/capability/phần cứng đáp ứng?"}
    F -- "Không" --> G["Giải thích, xin quyền đúng lúc hoặc dùng giải pháp khác"]
    F -- "Có" --> H["Thực thi và xử lý lỗi runtime"]
    H --> I["Kiểm thử thiết bị thực tế"]
~~~

Những kiểm tra có thể cần:

1. **API availability:** Android Build.VERSION.SDK_INT; iOS #available / @available.
2. **Quyền runtime và quyền cấu hình:** camera, vị trí, thông báo, truy cập ảnh hoặc tệp; người dùng có thể từ chối hoặc thu hồi.
3. **Phần cứng và dịch vụ:** GPS, cảm biến, camera cụ thể, Bluetooth hoặc dịch vụ hệ thống không tồn tại trên mọi thiết bị.
4. **Tình trạng tài nguyên:** bộ nhớ, dung lượng, pin, mạng và giới hạn thực thi nền.
5. **Tính đúng nghiệp vụ:** thao tác lưu đã bền vững chưa, server có xác nhận chưa, retry có tạo dữ liệu trùng không.

Chỉ kiểm tra OS version chưa đủ bảo đảm hành động thành công. Ví dụ một máy hỗ trợ camera API vẫn có thể không cấp quyền camera hoặc camera đang được ứng dụng khác dùng.

## 10. SDK của ứng dụng đa nền tảng

Chọn Flutter hoặc React Native không xóa các giới hạn cấp hệ điều hành. Codebase dùng chung vẫn phải có **đích build Android** và **đích build iOS**.

| Yêu cầu | Dự án Flutter | Dự án React Native | Nguyên tắc chung |
|---|---|---|---|
| Android compile/target/min | Cấu hình Gradle Android, thường được template/plugin hỗ trợ đặt giá trị mặc định | Cấu hình Gradle Android, template và native module | Đọc cấu hình Android cuối cùng; không chỉ nhìn mã Dart/TS |
| iOS SDK/deployment target | Xcode project, cấu hình iOS và dependency plugin | Xcode project, Podfile/package và native module | Đọc deployment target, SDK/Xcode và giới hạn thư viện |
| API native mới | Plugin hoặc mã native tương ứng | Native module hoặc package phù hợp | Kiểm tra API availability và điều kiện quyền theo OS |
| Hành vi target mới | Áp dụng cho app Android build bằng Flutter | Áp dụng cho app Android build bằng React Native | Framework chia sẻ UI không loại bỏ behavior changes của Android |
| Test trên thiết bị cũ | Test nhánh Android/iOS tương ứng | Test nhánh Android/iOS tương ứng | Test riêng native integration, vòng đời, camera, quyền, chạy nền |

Đặc biệt, các template/framework có thể quản lý giá trị SDK thông qua biến hoặc plugin. Việc copy một đoạn Gradle vào dự án khác không bảo đảm có hiệu lực; cần **xem giá trị thực tế cuối cùng của build**. Khi nâng Flutter/React Native hoặc dependency native, phải rà soát các giá trị đó và chính sách cửa hàng tương ứng.

Một plugin camera có thể hỗ trợ Android API 26 trở lên trong khi app muốn minSdk = 24; một SDK iOS có thể yêu cầu Deployment Target cao hơn của app. Dù mã Dart/TypeScript biên dịch, tầng native vẫn có thể bị chặn do ràng buộc phiên bản hoặc không chạy được trên thiết bị cũ.

## 11. Tác động tới vòng đời, ngoại tuyến và chạy nền

Ba giá trị SDK không phải chỉ phục vụ biên dịch. Với ứng dụng dùng ngoài hiện trường, những quyết định này ảnh hưởng trực tiếp cách thiết kế chức năng.

### 11.1. Vòng đời ứng dụng và bảo toàn dữ liệu

Giả sử người dùng tạo phiếu khi ngoại tuyến rồi điện thoại thiếu RAM và hệ điều hành kết thúc tiến trình. Ứng dụng cần:

- Ghi dữ liệu nghiệp vụ vào nơi lưu trữ bền vững **trước khi** báo “Đã lưu trên máy”.
- Khôi phục bản ghi sau khi mở lại, không dựa vào biến chỉ nằm trong RAM.
- Tách “đã lưu trên thiết bị” khỏi “máy chủ đã xác nhận đồng bộ”.
- Có cơ chế outbox và gửi lại an toàn, tránh tạo phiếu trùng.

Tăng targetSdk có thể làm lộ hành vi hạn chế nền trước đó chưa kiểm thử. Giảm minSdk có thể buộc dùng API lưu trữ/thu hồi dữ liệu tương thích hơn. Nhưng **không một giá trị SDK nào tự thực hiện việc lưu bền vững**; cần thiết kế và test đúng nghiệp vụ.

### 11.2. Quyền truy cập

Trên Android, một số quyền thay đổi cách yêu cầu khi OS/targetSdk đạt điều kiện mới. Trên iOS, quyền còn gắn với mô tả lý do trong Info.plist và cách hệ điều hành hiển thị hộp thoại.

Khi thay SDK hoặc Deployment Target, cần kiểm thử:

- Chưa cấp quyền → người dùng mở chức năng cần quyền.
- Người dùng từ chối → vẫn có đường quay lại và dữ liệu đang nhập không mất.
- Quyền đã cấp → tính năng hoạt động theo phạm vi được cấp.
- Quyền bị thu hồi qua Settings → ứng dụng khôi phục trạng thái phù hợp.
- Với quyền ảnh/vị trí có phạm vi giới hạn, ứng dụng không mặc định có quyền truy cập toàn bộ.

### 11.3. Tác vụ nền và pin

Android và iOS đều giới hạn công việc nền để bảo vệ pin/tài nguyên. Android hỗ trợ các công cụ như WorkManager cho việc có thể trì hoãn; iOS có các API theo loại công việc như BGTaskScheduler hoặc background URLSession.

Khi chọn phiên bản hỗ trợ:

- Xác nhận API lập lịch có mặt trên OS tối thiểu; nếu không, cần giải pháp tương thích.
- Kiểm tra thay đổi hành vi khi tăng targetSdk trên Android.
- Đừng hứa tác vụ nền hoàn thành đúng phút cố định nếu hệ điều hành không bảo đảm.
- Test khi pin yếu, mạng yếu, chuyển nền/foreground và tiến trình bị kết thúc.
- Đảm bảo trạng thái outbox không bị mất ngay cả khi công việc nền bị trì hoãn.

## 12. Kế hoạch nâng SDK an toàn cho một dự án đang chạy

Giả sử ứng dụng có người dùng thực và muốn nâng compileSdk cùng targetSdk, đồng thời cân nhắc giữ hay nâng minSdk.

### 12.1. Các bước đề xuất

1. **Ghi nhận cấu hình hiện tại.** Lưu giá trị compileSdk, targetSdk, minSdk, AGP/Gradle/JDK/Kotlin, dependencies, target/deployment target iOS và các variant có phát hành.
2. **Xác định yêu cầu phát hành.** Kiểm tra chính sách mới nhất của Google Play/App Store và phiên bản SDK/Xcode mà cửa hàng chấp nhận hoặc yêu cầu. Không dùng ngưỡng được viết trong một bài học cũ làm chuẩn.
3. **Lập danh sách thay đổi hành vi.** Đối chiếu tài liệu chính thức của từng Android API Level khi tăng target, và thay đổi SDK/iOS/Xcode liên quan.
4. **Rà soát dependency.** Xác định thư viện yêu cầu compileSdk, minSdk hoặc AGP mới; với iOS rà soát deployment target/package/Pods và các plugin native.
5. **Nâng và build có kiểm soát.** Nâng toolchain nếu cần; tăng compileSdk; giải quyết lỗi build, Lint và API availability; sau đó đánh giá thay đổi targetSdk.
6. **Rà soát minSdk riêng.** Giữ hoặc thay theo số liệu người dùng, khả năng test và yêu cầu nghiệp vụ; không nâng theo thói quen.
7. **Kiểm thử trên thiết bị đại diện.** Test OS tối thiểu, mức ranh giới API mới, các OS phổ biến và phiên bản mới thuộc phạm vi hỗ trợ.
8. **Xác minh phát hành.** Kiểm tra gói build cuối cùng, yêu cầu cửa hàng, ký ứng dụng, quyền, crash và các chỉ số hồi quy; mở rộng rollout nếu có quy trình.
9. **Theo dõi sau phát hành.** Xem lỗi, ANR/crash, thời gian khởi động, retry và phản hồi người dùng theo OS; có phương án khắc phục khi phát hiện regression.

Đây là trình tự khuyến nghị. Một dự án có thể nâng compileSdk, targetSdk và dependencies trong một nhánh tích hợp, nhưng khi xuất hiện lỗi cần có cách phân biệt **lỗi build** với **thay đổi behavior tại runtime**.

### 12.2. Không nâng ba giá trị cùng lúc mà không biết tác động

Nếu đồng thời tăng compileSdk, targetSdk và minSdk rồi có phản ánh “thiết bị cũ không cài được”, rất khó chỉ ra nguyên nhân nếu không lưu giá trị trước/sau. Thường có thể phân loại:

- **Lỗi code không biên dịch** sau nâng: kiểm tra compileSdk/toolchain/dependency.
- **Ứng dụng cài được nhưng hành vi quyền hoặc nền thay đổi** trên Android mới: kiểm tra thay đổi targetSdk kết hợp OS thực tế.
- **Ứng dụng không thể cài trên Android cũ**: kiểm tra minSdk, manifest cuối cùng và ràng buộc thiết bị.
- **iOS cũ không còn cài được**: kiểm tra Deployment Target, SDK/dependency và kênh phân phối.
- **Ứng dụng cài được nhưng lỗi khi gọi API mới**: kiểm tra khả năng có mặt của API và runtime guard.

### 12.3. Sơ đồ ra quyết định

~~~mermaid
flowchart TD
    A["Cần dùng API hoặc SDK mới"] --> B{"Compiler/SDK hiện tại biết API?"}
    B -- "Không" --> C["Nâng compileSdk hoặc Xcode SDK + toolchain"]
    B -- "Có" --> D["Đánh giá runtime availability"]
    C --> D
    D --> E{"Chạy được trên mức OS thấp nhất?"}
    E -- "Có hoặc có fallback" --> F["Giữ minSdk / Deployment Target nếu đáp ứng test"]
    E -- "Không" --> G["Cân nhắc thay tính năng hoặc nâng OS tối thiểu có cơ sở"]
    F --> H["Rà soát targetSdk và behavior changes"]
    G --> H
    H --> I["Kiểm thử và xác nhận điều kiện phát hành"]
~~~

## 13. Ma trận kiểm thử theo phiên bản

Với Android, chỉ thử trên một emulator dùng phiên bản OS mới không đủ. Một ma trận theo rủi ro có thể gồm:

| Nhóm môi trường | Mục tiêu | Ca cần chạy |
|---|---|---|
| **Android dưới minSdk** | Xác nhận giới hạn hỗ trợ được diễn đạt chính xác | Kiểm tra cài đặt bị từ chối theo điều kiện phiên bản, thông tin hỗ trợ |
| **Android đúng minSdk** | Xác minh nhánh tương thích thấp nhất | Khởi động, đăng nhập, lưu cục bộ, quyền, ảnh, đồng bộ, khôi phục |
| **Android ngay dưới/sát mốc API mới** | Xác minh guard/fallback | Tính năng mới không gọi API không tồn tại, UI giải thích giới hạn |
| **Android ở mốc API mới** | Xác minh tính năng vừa bổ sung và quyền | Hoạt động API mới, được phép/bị từ chối, trạng thái lỗi |
| **Android mới đang hỗ trợ** | Xác minh behavior theo targetSdk và OS | Foreground/background, quyền, system UI, notification, deep link |
| **Bản build với targetSdk thay đổi** | Xác nhận tác động của đợt nâng | So sánh kịch bản trọng yếu trước/sau trên cùng OS khi khả thi |

Với iOS, chọn môi trường **đúng Deployment Target thấp nhất mà toolchain/thiết bị kiểm thử hỗ trợ**, môi trường ở ranh giới API mới và các phiên bản iOS đang được sản phẩm cam kết hỗ trợ. Test nhánh **#available** trên cả OS có và không có API đó.

Các kịch bản nghiệp vụ cần lặp lại trên Android và iOS:

1. Lưu dữ liệu khi offline rồi khởi động lại app.
2. Nhận cuộc gọi/chuyển app trong lúc nhập biểu mẫu; kiểm tra khôi phục.
3. Xin quyền, từ chối quyền, thu hồi quyền và thử lại.
4. Máy chủ đã nhận dữ liệu nhưng phản hồi bị mất; kiểm tra gửi lại không tạo phiếu trùng.
5. Đính kèm ảnh lớn trên thiết bị RAM thấp; kiểm tra không treo hoặc mất dữ liệu.
6. Công việc nền bị trì hoãn do pin/mạng; kiểm tra trạng thái và cơ chế tiếp tục.
7. Màn hình nhỏ, bàn phím, cỡ chữ lớn, safe area và truy cập trợ năng.

**Đừng coi một simulator là bằng chứng đại diện mọi thiết bị thật.** Đặc biệt với camera, cảm biến, quyền, pin, mạng và hiệu năng cần xác minh trên một số thiết bị thực phù hợp người dùng.

### 13.1. Dùng điều kiện chạy xác định, không dựa vào cảm giác

Một test case nên ghi:

~~~text
ID           : SDK-ANDROID-01
Build        : Bản thử với compileSdk 35 / targetSdk 35 / minSdk 24
Thiết bị     : Android API 24, thiết bị hoặc emulator được ghi nhận
Tiền điều kiện: App cài mới, không có Internet
Hành động    : Tạo phiếu hợp lệ, nhấn Lưu, kết thúc tiến trình rồi mở lại
Kỳ vọng      : Phiếu còn, trạng thái "Chờ đồng bộ", không báo đã gửi
Bằng chứng   : Kết quả UI, dữ liệu cục bộ và thông tin phiên bản thiết bị
~~~

Đây là **mẫu ca kiểm thử**, không phải báo cáo một lượt chạy thực tế. Khi thực hiện cần ghi kết quả, thời điểm, bản build và điều kiện môi trường; không dùng dữ liệu nhạy cảm thật trong log/bằng chứng nếu không cần.

## 14. Các lỗi hiểu nhầm thường gặp

**“compileSdk cao hơn thì app không chạy trên máy cũ.”** Sai. Điều kiện hỗ trợ thấp nhất chủ yếu do minSdk và các ràng buộc phụ thuộc/thiết bị. API mới vẫn cần guard khi chạy trên OS cũ.

**“targetSdk bằng 35 nghĩa là chỉ cài trên Android API 35+.”** Sai. targetSdk không phải ngưỡng cài đặt tối thiểu.

**“minSdk bằng 24 nghĩa là mọi API gọi đều có từ 24.”** Sai. Mã có thể dùng API mới hơn nếu được kiểm tra availability và có đường xử lý ở OS cũ.

**“Nâng compileSdk tự động đưa app vào chính sách target mới.”** Không tự động. Các giá trị cấu hình là độc lập về chức năng, dù công cụ và thư viện có ràng buộc tương thích.

**“Giữ targetSdk thấp sẽ tránh mọi thay đổi hành vi OS.”** Sai. Một số thay đổi áp dụng cho mọi ứng dụng, và cửa hàng có yêu cầu target API theo từng thời kỳ.

**“minSdk thấp là bằng chứng app hỗ trợ tốt thiết bị cũ.”** Sai. Đây là điều kiện cấu hình; phải có test chức năng và hiệu năng thực tế.

**“iOS Deployment Target chính là Android targetSdk.”** Sai. Deployment Target là mức iOS thấp nhất; Android targetSdk khai báo nhóm hành vi tương thích.

**“Flutter/React Native không cần quan tâm SDK gốc.”** Sai. Cấu hình Gradle, Xcode và ràng buộc plugin/native vẫn quyết định khả năng build, cài, quyền và hành vi trên từng nền tảng.

**“Build thành công nghĩa là có thể phát hành.”** Chưa đủ. Còn điều kiện Google Play/App Store, privacy, chữ ký, target/deployment, thư viện, runtime test và hiệu năng.

## 15. Bài tập thực hành

### 15.1. Tình huống A — Android API mới trên thiết bị cũ

Nhóm phát triển ứng dụng ghi chép hiện trường với:

~~~text
compileSdk = 35
targetSdk  = 35
minSdk     = 24
~~~

Ứng dụng cần một tính năng framework chỉ có từ **API 33**. Người dùng hiện có thiết bị API 24, 29, 33 và 35.

**Yêu cầu:**

1. Trên những thiết bị nào có thể cân nhắc gọi trực tiếp API mới? Cần kiểm tra điều kiện gì ngoài version?
2. Khi chạy trên API 24 và 29, có nên nâng minSdk ngay hay có thể thiết kế đường fallback?
3. Nếu thay targetSdk từ 34 lên 35 và giữ hai giá trị còn lại, nhóm cần kiểm tra lại những loại hành vi nào?
4. Nếu thay minSdk từ 24 lên 29, nhóm người dùng nào bị ảnh hưởng?
5. Phân biệt một lỗi compiler không tìm thấy API với lỗi crash khi chạy trên OS cũ.

### 15.2. Tình huống B — Dự án iOS

Một ứng dụng iOS build bằng Xcode có SDK **hỗ trợ API iOS 17**, trong khi **Deployment Target = iOS 16.0**. Nhóm muốn dùng ContentUnavailableView nhưng vẫn hỗ trợ iOS 16.

**Yêu cầu:**

1. Viết một điều kiện Swift để chỉ dùng ContentUnavailableView trên iOS hỗ trợ.
2. Thiết kế UI thay thế cho iOS 16.
3. Giải thích vì sao tăng iOS SDK khi build không tự biến Deployment Target thành iOS 17.
4. Nếu một package bắt buộc iOS 17+, nhóm có những lựa chọn nào để giữ hay thay đổi mức OS tối thiểu?
5. Nêu hai môi trường iOS tối thiểu cần kiểm thử nhánh mới/cũ.

### 15.3. Gợi ý tự đối chiếu

**Tình huống A:**

- Có thể gọi API 33 trong nhánh cho máy API 33 và 35, sau khi đáp ứng yêu cầu permission/capability/phần cứng và xử lý lỗi. Máy 24/29 không có API đó.
- Có thể giữ minSdk 24 nếu fallback đáp ứng nghiệp vụ; việc nâng minSdk là quyết định sản phẩm, không bắt buộc chỉ vì muốn thêm tính năng API 33.
- Đổi targetSdk cần rà soát behavior changes liên quan ở OS hỗ trợ, nhất là quyền, nền, giao diện hệ thống và SDK bên thứ ba; compiler nhìn API vẫn không đổi.
- Nâng minSdk từ 24 lên 29 sẽ loại các thiết bị API 24–28 khỏi phạm vi tương thích phiên bản mới; các điều kiện khác vẫn cần xét.
- Compiler không nhận ra kiểu/phương thức liên quan compile SDK/toolchain; crash ở OS cũ có thể do mã gọi API không tồn tại hoặc điều kiện runtime thiếu.

**Tình huống B:** có thể dùng:

~~~swift
if #available(iOS 17.0, *) {
    ContentUnavailableView("Chưa có dữ liệu", systemImage: "tray")
} else {
    Text("Chưa có dữ liệu")
}
~~~

Cần đặt trong ngữ cảnh SwiftUI hợp lệ, có import SwiftUI và phù hợp kiến trúc View. Deployment Target = 16.0 vẫn cho phép cài trên iOS 16 về điều kiện phiên bản nếu toàn bộ dependency và cấu hình đáp ứng; nhánh dùng API 17 chỉ thực thi ở OS có API. Nếu package yêu cầu OS mới hơn, có thể chọn phiên bản khác, thay package, viết giải pháp tương thích, hoặc nâng deployment target sau khi đánh giá tác động. Cần thử ít nhất iOS 16 và iOS 17 hoặc mới hơn có API đó trên simulator/thiết bị phù hợp.

### 15.4. Bài tập dự án nhỏ

Hãy lập một bảng quyết định SDK cho ứng dụng kiểm kê cần chạy Android/iOS và cho phép lưu offline. Bảng cần có:

- Phiên bản OS thấp nhất mà sản phẩm cam kết hỗ trợ trên từng nền tảng và lý do.
- Giá trị build SDK và target tương ứng, kèm chính sách cửa hàng cần xác minh trước phát hành.
- Ít nhất ba API/tính năng cần guard hoặc kiểm tra quyền/phần cứng.
- Hai dependency cần xác nhận ràng buộc phiên bản và phương án nếu chúng yêu cầu OS cao hơn.
- Ma trận thiết bị theo mức OS tối thiểu, ranh giới API mới và bản OS mới.
- Kịch bản mất mạng, quyền bị từ chối, tiến trình bị kết thúc và tác vụ nền bị hoãn.
- Tiêu chí chấp nhận: không mất phiếu đã lưu và không báo đã đồng bộ khi server chưa xác nhận.

Mục tiêu bài tập là chứng minh nhóm hiểu **ý nghĩa** của từng con số, chứ không chỉ điền cấu hình cho build chạy.

## 16. Checklist khi cấu hình và phát hành

### 16.1. Android

- [ ] Đã xác định compileSdk, targetSdk, minSdk cuối cùng ở đúng module/variant.
- [ ] Phiên bản AGP, Gradle, JDK, Kotlin và Android SDK được cài tương thích.
- [ ] Không nhầm targetSdk với điều kiện OS tối thiểu.
- [ ] Các API mới hơn minSdk đều được bảo vệ bằng availability check hoặc cơ chế tương thích thích hợp.
- [ ] Dependency có minCompileSdk/minSdk và ràng buộc build phù hợp.
- [ ] Đã rà soát behavior changes khi nâng targetSdk theo từng OS liên quan.
- [ ] Đã test quyền, nền, camera, lưu trữ, notification, system UI và deep link khi có tác động.
- [ ] Đã kiểm tra yêu cầu target API hiện hành của kênh phân phối trước phát hành.
- [ ] Đã thử trên thiết bị ở minSdk, ranh giới API mới và nhóm OS mới.

### 16.2. iOS

- [ ] Đã xác nhận phiên bản Xcode/iOS SDK dùng build và iOS Deployment Target của app.
- [ ] Không nhầm Deployment Target với Android targetSdk.
- [ ] API mới có #available hoặc chiến lược tương thích nếu hỗ trợ iOS cũ.
- [ ] Swift Package, CocoaPods, framework và plugin native phù hợp với mức iOS tối thiểu.
- [ ] Đã kiểm tra Info.plist, entitlement, quyền và background modes liên quan.
- [ ] Đã thử nhánh API mới/cũ trên OS tương ứng và kiểm thử thiết bị thật cho tính năng đặc thù.
- [ ] Đã đối chiếu yêu cầu Xcode/SDK/App Store hiện hành trước phát hành.

### 16.3. Mọi nền tảng

- [ ] Số liệu người dùng và yêu cầu nghiệp vụ hỗ trợ quyết định mức OS tối thiểu.
- [ ] Sửa phiên bản SDK không làm mất dữ liệu đã được xác nhận lưu cục bộ.
- [ ] Có kiểm thử hồi quy offline, retry, quyền bị từ chối, vòng đời và tác vụ nền.
- [ ] Các giới hạn của framework đa nền tảng và plugin native đã được kiểm tra riêng trên Android/iOS.
- [ ] Kết quả test ghi rõ build, OS thực tế, môi trường, kỳ vọng và quan sát.

**Ghi nhớ:** **compileSdk** trả lời “biên dịch với API nào?”, **targetSdk** trả lời “khai báo mức hành vi tương thích Android nào?”, và **minSdk** trả lời “hỗ trợ Android thấp nhất nào?”. Trên iOS, **SDK trong Xcode** quyết định API có thể biên dịch/liên kết, còn **Deployment Target** quyết định mức iOS tối thiểu. Chọn đúng các giá trị là bước đầu; chỉ kiểm thử runtime, khả năng tương thích dependency và chính sách phát hành mới xác nhận ứng dụng thực sự hoạt động đúng trên những thiết bị đã cam kết hỗ trợ.
