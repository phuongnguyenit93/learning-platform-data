# Chọn minSdk, targetSdk và compileSdk theo phạm vi hỗ trợ

Khi xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, ba cấu hình `minSdk`, `targetSdk` và `compileSdk` cùng sử dụng *API level* (cấp API) nhưng trả lời ba câu hỏi khác nhau: **ứng dụng chạy được từ Android nào, cần tuân theo hành vi Android nào, và được biên dịch với bộ API nào?** Chọn sai một trong ba có thể khiến người dùng không cài được ứng dụng, ứng dụng lỗi khi chạy hoặc bản phát hành không đáp ứng yêu cầu của Google Play.

Bài học đặt trong bối cảnh một ứng dụng học tập Android dùng **Compose** để tạo giao diện, **ViewModel** quản lý trạng thái màn hình, **Room** lưu bài học và tiến độ, **WorkManager** đồng bộ khi có mạng và chạy tác vụ nền. Những thư viện này ảnh hưởng đến quyết định hỗ trợ phiên bản Android nhưng không làm ba cấu hình SDK trở thành một.

## 1. Hiểu đúng ba giá trị

| Cấu hình | Câu hỏi cần trả lời | Tác động trực tiếp | Không quyết định |
| --- | --- | --- | --- |
| `minSdk` | Phiên bản Android **thấp nhất** mà ứng dụng hỗ trợ là gì? | Thiết bị có API level thấp hơn không thể cài ứng dụng theo cơ chế thông thường; giới hạn mức API có thể gọi trực tiếp khi chạy. | Không tự bật các tính năng của Android mới. |
| `targetSdk` | Ứng dụng được thiết kế và kiểm thử với **hành vi hệ thống** đến API level nào? | Android áp dụng các thay đổi hành vi theo mức target; Google Play dùng giá trị này để xét chính sách phân phối. | Không đặt phiên bản Android thấp nhất được cài. |
| `compileSdk` | Trình biên dịch được cung cấp **bộ Android API** phiên bản nào? | Cho phép biên dịch mã tham chiếu đến các API của phiên bản đó và hỗ trợ các yêu cầu của thư viện/công cụ build. | Không khiến API mới tự xuất hiện trên thiết bị Android cũ; không trực tiếp đổi hành vi runtime. |

Ví dụ về tên phiên bản và cấp API:

| Phiên bản hệ điều hành | API level |
| --- | ---: |
| Android 8.0 (Oreo) | 26 |
| Android 13 | 33 |
| Android 15 | 35 |
| Android 16 | 36 |
| Android 17 | 37 |

**Phân biệt ba tình huống:**

- Thiết bị chạy **API 25**, ứng dụng đặt `minSdk = 26`: hệ thống từ chối cài đặt vì phiên bản Android quá thấp.
- Thiết bị chạy **API 33**, ứng dụng đặt `minSdk = 26` và `targetSdk = 36`: về nguyên tắc vẫn có thể cài và chạy nếu mã và các thư viện tương thích. `targetSdk = 36` **không** có nghĩa chỉ chạy được trên Android 16.
- Ứng dụng đặt `compileSdk = 37`, chạy trên thiết bị **API 26**: mã có thể được biên dịch với định nghĩa API 37, nhưng lời gọi API chỉ có từ Android mới vẫn phải được kiểm tra điều kiện phiên bản hoặc dùng giải pháp tương thích.

Một nguyên tắc vận hành hữu ích là **`minSdk ≤ targetSdk ≤ compileSdk`**. Đây là cách tổ chức cấu hình dễ bảo trì, **không phải quy tắc bắt buộc tuyệt đối** của mọi công cụ build: Android cho phép `compileSdk` và `targetSdk` khác nhau. Điều quan trọng là chọn từng giá trị theo mục đích và kiểm tra tương thích thực tế.

## 2. Chọn minSdk: cân bằng phạm vi thiết bị và chi phí hỗ trợ

`minSdk` là một quyết định **sản phẩm và kỹ thuật**. Giảm mức này có thể giúp ứng dụng cài được trên nhiều thiết bị hơn, nhưng đồng thời làm tăng số nhánh tương thích, số phiên bản cần kiểm thử và khả năng gặp hạn chế về hiệu năng hoặc API.

Hãy đánh giá theo thứ tự:

1. **Đối tượng sử dụng thực tế.** Xác định các thiết bị học viên, giáo viên hoặc khách hàng đang dùng, sử dụng dữ liệu phân bố phiên bản Android từ nguồn phù hợp (chẳng hạn thống kê thiết bị trong Play Console đối với ứng dụng đã phát hành). Không chọn theo cảm giác rằng “Android càng cũ càng tốt”.
2. **Yêu cầu tối thiểu của thư viện.** Kiểm tra mức `minSdk` mà các phiên bản cụ thể của Compose, Room, WorkManager và các SDK khác yêu cầu. Hướng dẫn bắt đầu với Compose nêu API 21 trở lên, nhưng **điều đó không đảm bảo mọi phiên bản của mọi thư viện trong dự án vẫn hỗ trợ API 21**.
3. **Tính năng bắt buộc.** Với API chỉ có trên Android mới, cân nhắc kiểm tra phiên bản ở runtime, dùng AndroidX hoặc cung cấp đường xử lý thay thế. Nếu tính năng cốt lõi không có phương án thay thế trên phiên bản cũ, nâng `minSdk` có thể là lựa chọn chính xác.
4. **Khả năng kiểm thử và vận hành.** Đánh giá thiết bị thử nghiệm, lỗi đặc thù OS, tài nguyên thiết bị, thời gian bảo trì và trải nghiệm offline.

Ví dụ, **`minSdk = 26`** nghĩa là hỗ trợ Android 8.0 trở lên. Đây chỉ là **lựa chọn minh họa**, không phải mức bắt buộc của ứng dụng Compose/Room/WorkManager. Nếu số liệu cho thấy nhiều học viên đang dùng API 24–25 và các phụ thuộc cho phép, có cơ sở xem xét mức thấp hơn. Nếu toàn bộ thiết bị được doanh nghiệp quản lý đều từ API 29, hỗ trợ API 26 có thể không đem lại giá trị tương xứng chi phí.

**Cảnh báo khi tích hợp thư viện:** Nếu một thư viện khai báo `minSdk` cao hơn ứng dụng, quá trình *manifest merger* thường báo lỗi. Không nên ép `tools:overrideLibrary` để bỏ qua cảnh báo nếu chưa xác nhận và kiểm thử đầy đủ khả năng chạy trên thiết bị cũ; việc ép này không tạo thêm API còn thiếu.

## 3. Chọn targetSdk: kiểm soát thay đổi hành vi và đáp ứng Google Play

`targetSdk` cho Android biết ứng dụng đã được chuẩn bị cho những quy tắc nền tảng nào. Khi nâng `targetSdk`, **mã nguồn có thể không đổi nhưng hành vi chạy trên Android tương ứng vẫn thay đổi**. Mặt khác, chỉ nâng `compileSdk` không thay thế cho việc nâng `targetSdk`.

### Các loại thay đổi cần rà soát

- **Quyền và quyền riêng tư:** Ví dụ, trên Android 13 (API 33) ứng dụng cần thông báo cho người dùng phải xử lý quyền thông báo runtime khi thuộc trường hợp áp dụng. Cần rà soát quyền theo cả phiên bản OS và mức target cụ thể.
- **Giao diện hệ thống:** Các ứng dụng target Android 15 trở lên chịu các thay đổi về hiển thị *edge-to-edge*. Khi target Android 16 (API 36) và chạy trên Android 16, tùy chọn rút khỏi cơ chế edge-to-edge trước đây không còn hiệu lực; giao diện Compose cần xử lý system bar insets phù hợp.
- **Điều hướng quay lại:** Với ứng dụng target API 36 trên Android 16 trở lên, hành vi *predictive back* thay đổi; không nên dựa vào các callback Back cũ đã bị ngừng gọi trong trường hợp này. Dùng API điều hướng được Android/Compose hỗ trợ và kiểm tra thực tế.
- **Màn hình lớn:** Với ứng dụng target API 36 chạy trên thiết bị có `smallest width ≥ 600dp`, Android 16 mặc định bỏ qua một số giới hạn hướng màn hình, tỷ lệ khung hình và khả năng thay đổi kích thước. Cần thiết kế giao diện thích ứng, giữ trạng thái ViewModel/Compose đúng khi kích thước cửa sổ thay đổi.
- **Tác vụ nền:** Kiểm tra các giới hạn nền, quyền dịch vụ nền và lịch thực thi theo từng bản Android; WorkManager giúp quản lý công việc bền vững nhưng không bảo đảm chạy ngay hoặc vượt qua giới hạn của hệ thống.

### Yêu cầu phân phối qua Google Play tại ngày 15/12/2026

Theo chính sách Google Play có hiệu lực từ **31/08/2026**, đối với **ứng dụng Android thông thường dành cho điện thoại/máy tính bảng**:

| Trường hợp | Yêu cầu target API |
| --- | --- |
| Gửi **ứng dụng mới** hoặc **bản cập nhật** lên Google Play | **API 36 (Android 16) trở lên**. |
| Ứng dụng **đã phát hành** muốn tiếp tục hiển thị với người dùng mới trên thiết bị Android có OS cao hơn mức target của ứng dụng | **API 35 (Android 15) trở lên** theo yêu cầu khả dụng dành cho ứng dụng hiện có. |

Chính sách có ngoại lệ và ngưỡng riêng cho Wear OS, Android Automotive OS, Android TV, Android XR và một số ứng dụng riêng tư của tổ chức. Có cơ chế gia hạn theo điều kiện do Play Console quy định; mốc gia hạn đã công bố cho chu kỳ này là **01/11/2026**. Khi lập kế hoạch phát hành trong các năm tiếp theo, **phải kiểm tra lại chính sách hiện hành** vì mức target bắt buộc thay đổi theo thời gian.

Do đó, tại thời điểm của ví dụ này, chọn `targetSdk = 36` là một mức phù hợp với ngưỡng bắt buộc cho bản phát hành ứng dụng Android điện thoại/máy tính bảng mới/cập nhật trên Google Play. Tuy nhiên, vẫn cần kiểm thử những thay đổi hành vi tương ứng; chỉnh con số trong Gradle chưa đủ để chứng minh ứng dụng tương thích.

## 4. Chọn compileSdk: biên dịch với API và thư viện phù hợp

`compileSdk` xác định bộ Android platform API dùng trong lúc biên dịch. Thông thường nên dùng **SDK ổn định mới phù hợp với Android Gradle Plugin (AGP), Android Studio và các thư viện đã chọn**. Bản `compileSdk` cao giúp trình biên dịch nhận diện API mới, nhưng **không nâng API level thực tế của thiết bị đang chạy**.

Ví dụ:

- `compileSdk = 37` cho phép mã nguồn tham chiếu các API Android 17 (API 37).
- `minSdk = 26` vẫn cho phép cài trên Android 8.0 nếu toàn bộ ứng dụng và thư viện hỗ trợ.
- Nếu gọi API chỉ được bổ sung sau API 26 mà không kiểm tra runtime hoặc dùng giải pháp tương thích, ứng dụng vẫn có nguy cơ lỗi trên OS cũ.
- Phiên bản AndroidX mới có thể yêu cầu `compileSdk` cao hơn. Chẳng hạn tài liệu Compose nêu Compose 1.12.0 yêu cầu `compileSdk 37` và AGP 9; cần đối chiếu chính xác yêu cầu phiên bản phụ thuộc trước khi nâng.

**Đừng nhầm `compileSdk` với `targetSdk`.** Một dự án có thể nâng `compileSdk` để cập nhật thư viện trước, sau đó chủ động thực hiện và kiểm thử đợt nâng `targetSdk`. Đây là phương pháp chuyển đổi hữu ích khi cần cô lập lỗi biên dịch khỏi thay đổi hành vi Android.

Khi gặp lỗi build do yêu cầu API mới, kiểm tra cùng lúc **Android SDK Platform đã cài**, **AGP**, **Android Studio**, plugin Kotlin/Compose và thư viện liên quan. Không giải quyết bằng cách tùy tiện nâng `minSdk` hoặc hạ `targetSdk`.

## 5. Quy trình chọn ba mức SDK cho một ứng dụng thật

1. **Xác định kênh phân phối**: Google Play, thiết bị quản lý nội bộ hay phân phối riêng; ghi nhận yêu cầu target API tương ứng.
2. **Tìm mức Android thấp nhất cần phục vụ**: dựa trên thiết bị người dùng và khả năng hỗ trợ; chốt `minSdk`.
3. **Rà yêu cầu của thư viện và tính năng**: xác nhận phiên bản Compose, Room, WorkManager, thư viện mạng/đăng nhập có thể chạy trên `minSdk` đó.
4. **Chọn `targetSdk` theo chính sách và kế hoạch kiểm thử**: rà các thay đổi hành vi từ mức target hiện tại đến mức mới, đặc biệt quyền, giao diện, điều hướng và nền.
5. **Chọn `compileSdk` theo API và công cụ**: ưu tiên SDK ổn định được công cụ hỗ trợ; kiểm tra những API mới cần dùng và yêu cầu phiên bản của phụ thuộc.
6. **Kiểm thử trên ma trận OS/thiết bị**, đánh giá lỗi, tỷ lệ người dùng bị loại và chi phí bảo trì trước khi phê duyệt cấu hình.

### Tình huống minh họa: ứng dụng học ngoại tuyến

Giả sử đội phát triển xây dựng ứng dụng học tập cho điện thoại và máy tính bảng Android với các yêu cầu:

- Học viên tải bài học; màn hình Compose quan sát dữ liệu qua `ViewModel` và `Flow`.
- `Room` lưu bài học, lịch sử làm bài và các thao tác chưa đồng bộ để vẫn sử dụng được khi mất mạng.
- `WorkManager` đẩy tiến độ lên máy chủ khi có kết nối, với cơ chế thử lại khi thất bại.
- Ứng dụng sẽ phát hành **bản cập nhật trên Google Play trong tháng 12/2026**.
- Theo **giả định sản phẩm của ví dụ**, đội đã xác minh có thể bỏ hỗ trợ thiết bị dưới Android 8.0, đồng thời bộ thư viện đã chọn tương thích với API 26.

Một bộ cấu hình **có thể cân nhắc** là:

| Thuộc tính | Giá trị minh họa | Lý do |
| --- | ---: | --- |
| `minSdk` | `26` | Hỗ trợ Android 8.0 trở lên theo phạm vi sản phẩm giả định. |
| `targetSdk` | `36` | Đáp ứng ngưỡng target API của Google Play cho bản cập nhật Android thông thường trong tháng 12/2026, với điều kiện đã xử lý thay đổi hành vi. |
| `compileSdk` | `37` | Cho phép dùng Android API 37 và các phiên bản thư viện cần compile SDK mới, với AGP/công cụ tương thích. |

Khai báo trong **`app/build.gradle.kts`** (Kotlin DSL) của module ứng dụng:

~~~kotlin
android {
    namespace = "com.example.learning"
    compileSdk = 37

    defaultConfig {
        applicationId = "com.example.learning"
        minSdk = 26
        targetSdk = 36
    }
}
~~~

Đây là **đoạn cấu hình minh họa**, giả định project đã có plugin Android/Kotlin/Compose và AGP hỗ trợ SDK 37. Khi đưa vào dự án thật, sử dụng mã `applicationId` của ứng dụng và phối hợp với file Gradle hiện có; không sao chép cấu hình vào module thư viện không liên quan.

Trong dự án dùng Gradle hiện đại, **nên khai báo các SDK ở Gradle**; không khai báo lặp `<uses-sdk>` trong `AndroidManifest.xml`. Android Gradle Plugin sẽ đưa giá trị thích hợp vào manifest đã hợp nhất. Nếu hai nơi khác nhau, thuộc tính trong Gradle có quyền ưu tiên, khiến việc khai báo lặp dễ gây hiểu nhầm.

### Gọi API mới trên thiết bị cũ

Ví dụ, ứng dụng chỉ yêu cầu quyền gửi thông báo trên các phiên bản Android có cơ chế này:

~~~kotlin
import android.Manifest
import android.os.Build
import android.content.Context
import android.content.pm.PackageManager
import androidx.core.content.ContextCompat

fun shouldRequestNotificationPermission(context: Context): Boolean {
    return Build.VERSION.SDK_INT >= Build.VERSION_CODES.TIRAMISU &&
        ContextCompat.checkSelfPermission(
            context,
            Manifest.permission.POST_NOTIFICATIONS
        ) != PackageManager.PERMISSION_GRANTED
}
~~~

Đây chỉ là bước **kiểm tra điều kiện** trước khi yêu cầu quyền; để hoạt động đầy đủ, ứng dụng còn phải khai báo quyền trong manifest, dùng API yêu cầu quyền thích hợp, giải thích theo ngữ cảnh và xử lý trường hợp người dùng từ chối. Với Android thấp hơn API 33, không yêu cầu `POST_NOTIFICATIONS` theo cơ chế runtime này. Ví dụ cho thấy mã biên dịch với SDK mới vẫn phải xét **`Build.VERSION.SDK_INT` của thiết bị** để hành xử đúng trên nhiều phiên bản.

Với đồng bộ ngoại tuyến, thay vì tự chạy mạng mỗi lần ứng dụng trở lại foreground, có thể đặt ràng buộc kết nối trên WorkManager:

~~~kotlin
val constraints = Constraints.Builder()
    .setRequiredNetworkType(NetworkType.CONNECTED)
    .build()

val request = OneTimeWorkRequestBuilder<SyncProgressWorker>()
    .setConstraints(constraints)
    .build()

WorkManager.getInstance(context).enqueueUniqueWork(
    "sync-progress",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

Giả sử `SyncProgressWorker` đã được triển khai và các import/phụ thuộc WorkManager đã được khai báo. Khi mất mạng, bài học và tiến độ vẫn được lưu bằng Room; công việc đồng bộ được WorkManager hoãn cho tới khi đáp ứng điều kiện. **WorkManager không tự giải quyết xung đột dữ liệu**: thiết kế Repository phải định nghĩa idempotency, trạng thái đồng bộ và cách hòa giải thay đổi giữa thiết bị và máy chủ. `minSdk` cần xét khả năng hỗ trợ của phiên bản WorkManager đã chọn, còn `targetSdk` cần xét các chính sách chạy nền của Android.

## 6. Kiểm thử đúng phạm vi đã chọn

Với bộ ví dụ `26 / 36 / 37`, không thể chỉ chạy trên máy ảo Android mới nhất rồi kết luận tương thích:

| Thiết bị hoặc máy ảo | Mục tiêu kiểm thử |
| --- | --- |
| **API 25** (ngay dưới min) | Xác nhận ứng dụng không được cài theo cơ chế thông thường; đây là kết quả dự kiến. |
| **API 26** (đúng min) | Cài và mở ứng dụng; hiển thị Compose, điều hướng, đọc/ghi Room, xử lý tác vụ nền và kết nối yếu. |
| **API 33** | Kiểm tra quyền thông báo (nếu có), quyền truy cập dữ liệu phù hợp, bảo toàn tiến độ khi offline và đồng bộ trở lại. |
| **API 35** | Kiểm tra hiển thị edge-to-edge, system insets, bàn phím, back navigation và quản lý trạng thái màn hình. |
| **API 36** (đúng target) | Kiểm tra thay đổi hành vi Android 16, predictive back, giao diện màn hình lớn, chuyển hướng và đổi kích thước cửa sổ. |
| **API 37** (đúng compile trong ví dụ) | Kiểm tra tính tương thích khi chạy trên OS mới hơn target; thử hành vi màn hình lớn và thay đổi vòng đời. |

Đặc biệt nên kiểm thử trên **điện thoại lẫn máy tính bảng**, ở cả chế độ dọc/ngang và khi đổi kích thước cửa sổ; tắt/bật mạng trước, trong và sau khi đồng bộ; đưa ứng dụng xuống nền, đóng tiến trình rồi khởi động lại. Kiểm tra rằng **Room vẫn là nguồn dữ liệu cục bộ tin cậy**, `ViewModel`/Compose không mất hoặc nhân đôi trạng thái hiển thị và tác vụ WorkManager không đẩy trùng tiến độ lên máy chủ.

Ở mức tự động hóa, có thể kết hợp kiểm thử giao diện Compose, kiểm thử Room và logic Repository cùng kiểm thử tích hợp WorkManager. Nhưng các thay đổi hành vi theo OS và những tình huống quyền hoặc tác vụ nền vẫn cần được xác minh trên thiết bị/máy ảo thuộc **các API level quan trọng**.

## 7. Những ngộ nhận phổ biến

| Nhận định sai | Cách hiểu đúng |
| --- | --- |
| “Đặt cả ba bằng API mới nhất là tốt nhất.” | `minSdk` cần dựa trên người dùng và chi phí hỗ trợ; `targetSdk` theo hành vi và chính sách; `compileSdk` theo API/công cụ. |
| “`targetSdk = 36` khiến ứng dụng không chạy trên Android 13.” | Khả năng cài trên Android 13 phụ thuộc `minSdk` và tương thích thực tế, không phải riêng target. |
| “`compileSdk = 37` là đã có API 37 trên mọi thiết bị.” | API của hệ điều hành phụ thuộc OS thật; cần kiểm tra runtime hoặc giải pháp tương thích. |
| “Nâng `compileSdk` đồng nghĩa đã chuyển sang hành vi Android mới.” | `targetSdk` mới là tín hiệu quan trọng cho nhiều thay đổi hành vi khi chạy. |
| “Đặt `minSdk` thấp sẽ luôn mở rộng người dùng mà không có chi phí.” | Hỗ trợ OS cũ đòi hỏi kiểm thử, nhánh xử lý và tương thích thư viện; đôi khi không khả thi. |
| “Build thành công nghĩa là đạt điều kiện Google Play.” | Google Play có chính sách target API và yêu cầu phát hành riêng; cần kiểm tra Play Console và kiểm thử hành vi. |
| “WorkManager đảm bảo chạy đồng bộ ngay khi vừa có mạng.” | WorkManager lên lịch công việc theo ràng buộc và điều kiện hệ thống; có thể trì hoãn, thử lại hoặc bị gián đoạn. |

## 8. Bài tự luyện và gợi ý đối chiếu

**Đề bài.** Một nhóm làm ứng dụng ôn thi với Compose, Room và WorkManager. Nhóm cần hỗ trợ các thiết bị **từ API 24**, muốn gửi **bản cập nhật lên Google Play trong tháng 12/2026**, và một thư viện UI mà nhóm đã chọn yêu cầu **`compileSdk ≥ 37`**. Giả sử tất cả phụ thuộc đều hỗ trợ `minSdk = 24` và công cụ build tương thích. Hãy đề xuất ba giá trị, nêu hai kiểm thử bắt buộc và giải thích việc biên dịch với API 37 có cho phép gọi trực tiếp mọi API 37 trên Android 7.0 hay không.

**Gợi ý đối chiếu** (chỉ đọc sau khi tự giải):

- Có thể chọn **`minSdk = 24`**, **`targetSdk = 36`**, **`compileSdk = 37`** theo các giả định đã cho.
- Kiểm thử cài đặt và các luồng học/offline trên **API 24**; kiểm thử hành vi và chính sách quyền trên **API 36**, bổ sung các mức trung gian có thay đổi quan trọng.
- **Không**: API 37 chỉ có trên phiên bản Android cung cấp nó. Những lời gọi API mới cần nhánh kiểm tra phiên bản hoặc đường thay thế thích hợp trên API 24.
- Nếu sau này phát hiện một phiên bản thư viện yêu cầu `minSdk = 26`, giả định ban đầu không còn đúng; cần đổi phiên bản thư viện, tìm phương án khác hoặc xem lại phạm vi hỗ trợ trước khi chốt.

## 9. Tài liệu chính thức để tra cứu khi thay đổi cấu hình

Các yêu cầu về thư viện và Google Play có thể đổi theo thời gian. Ưu tiên kiểm tra trực tiếp những nguồn sau tại thời điểm nâng cấp/phát hành:

1. [Configure your build — Android SDK settings](https://developer.android.com/build): định nghĩa `minSdk`, `targetSdk`, `compileSdk` và ví dụ Gradle.
2. [`<uses-sdk>` và mức API](https://developer.android.com/guide/topics/manifest/uses-sdk-element): cơ chế cài đặt, runtime và tương thích.
3. [Quản lý manifest](https://developer.android.com/build/manage-manifests): quy tắc ưu tiên Gradle và hợp nhất manifest.
4. [Chính sách target API của Google Play](https://support.google.com/googleplay/android-developer/answer/11926878?hl=vi): hạn chót, đối tượng áp dụng và ngoại lệ.
5. [Các thay đổi hành vi khi target Android 16](https://developer.android.com/about/versions/16/behavior-changes-16): edge-to-edge, predictive back, màn hình lớn.
6. [Tương thích Android Gradle Plugin với API level](https://developer.android.com/build/releases/about-agp): yêu cầu công cụ cho `compileSdk` mới.
7. [Thiết lập Jetpack Compose](https://developer.android.com/develop/ui/compose/setup) và [Compose Compiler/compileSdk](https://developer.android.com/develop/ui/compose/setup-compose-dependencies-and-compiler): yêu cầu khởi tạo và phụ thuộc.
8. [Kiến trúc offline-first](https://developer.android.com/topic/architecture/data-layer/offline-first): Room, nguồn dữ liệu cục bộ và đồng bộ bằng WorkManager.

**Điểm cần ghi nhớ:** chọn `minSdk` theo **thiết bị phải phục vụ**, `targetSdk` theo **hành vi Android đã kiểm thử và quy định phân phối**, `compileSdk` theo **bộ API cùng chuỗi công cụ biên dịch**. Mỗi lần đổi một giá trị cần có lý do và kiểm thử tương ứng.
