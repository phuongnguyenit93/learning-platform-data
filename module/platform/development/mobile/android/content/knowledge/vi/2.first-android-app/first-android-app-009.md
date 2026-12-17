# Phân biệt bản dựng thất bại với lỗi xảy ra lúc chạy

## 1. Vì sao cần phân biệt hai nhóm lỗi?

Khi tạo **ứng dụng Android đầu tiên** bằng Kotlin và Jetpack Compose, bạn thường bắt đầu bằng nút **Run** trong Android Studio. Một thao tác này có thể kéo theo nhiều việc: Gradle biên dịch mã, xử lý tài nguyên, đóng gói APK, cài ứng dụng lên thiết bị, mở ứng dụng và thực thi các tương tác người dùng.

Nếu một bước gặp sự cố, người mới học thường gọi chung là “app lỗi”. Nhưng cách xử lý sẽ rất khác nhau:

- **Bản dựng thất bại (build failure):** hệ thống build chưa hoàn tất tác vụ cần thiết để tạo ra bản ứng dụng mới. Ví dụ Kotlin không biên dịch được vì sai kiểu dữ liệu.
- **Lỗi cài đặt hoặc triển khai (install/deploy failure):** APK đã được tạo nhưng không cài được lên thiết bị, hoặc công cụ không kết nối được với thiết bị.
- **Lỗi lúc chạy (runtime error):** ứng dụng đã có thể chạy, nhưng khi khởi động hoặc thực hiện một thao tác, một phần logic phát sinh lỗi. Ví dụ người dùng chạm nút tính tiến độ và chương trình chia cho 0.

Bài này thuộc chương **Dự án đầu tiên** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng Android bằng Kotlin và Jetpack Compose, tổ chức màn hình với ViewModel/luồng dữ liệu, lưu trữ Room, xử lý đồng bộ khi mất mạng bằng WorkManager, kiểm thử thiết bị, đánh giá hiệu năng và chuẩn bị phát hành Google Play. Phân biệt các giai đoạn là kỹ năng nền để khoanh vùng lỗi trong tất cả những công việc đó.

**Sau bài học**, bạn có thể xác định lỗi xuất hiện ở giai đoạn nào, mở đúng công cụ quan sát, đọc thông báo quan trọng và thực hiện quy trình tái hiện → sửa → xác minh.

## 2. Nhìn toàn bộ đường đi: build, cài đặt và chạy

~~~mermaid
flowchart TD
    A["Mã Kotlin, Compose, XML,<br/>Manifest, dependencies"] --> B["Gradle / Android Gradle Plugin"]
    B --> C{"Build thành công?"}
    C -->|Không| D["BUILD FAILURE<br/>Đọc Build Output"]
    C -->|Có| E["APK hoặc artifact build"]
    E --> F["Cài ứng dụng lên<br/>emulator / thiết bị"]
    F --> G{"Cài đặt thành công?"}
    G -->|Không| H["INSTALL/DEPLOY FAILURE<br/>Đọc Run / Device output"]
    G -->|Có| I["Mở app và thao tác"]
    I --> J{"Ứng dụng hoạt động đúng?"}
    J -->|Không| K["RUNTIME / LOGIC / ANR<br/>Đọc Logcat, debugger, profiler"]
    J -->|Có| L["Hoàn thành luồng kiểm tra"]
~~~

Một câu ghi nhớ hữu ích:

> **Build** trả lời “đã tạo được bản ứng dụng cần chạy chưa?”; **install** trả lời “đã cài được lên thiết bị chưa?”; **runtime** trả lời “ứng dụng có vận hành đúng khi thực thi không?”.

Không nên suy ra **build thành công ⇒ ứng dụng đúng hoàn toàn**. Trình biên dịch có thể xác nhận kiểu dữ liệu, cú pháp và nhiều quy tắc cấu trúc; nó không thể chứng minh mọi giá trị người dùng nhập đều hợp lệ hay mọi thao tác cơ sở dữ liệu đều thành công.

Ngược lại, **runtime có lỗi ⇒ bản dựng trước đó thất bại** cũng không đúng. Một lỗi chia cho 0 chỉ xuất hiện sau khi chương trình chạy tới câu lệnh đó.

### Cách đọc tín hiệu ban đầu

| Dấu hiệu | Giai đoạn nghi ngờ đầu tiên | Nơi xem bằng chứng |
| --- | --- | --- |
| Gradle báo **BUILD FAILED**; chưa tạo được bản APK mới | Build hoặc một task trong pipeline | **Build Output**, tên task thất bại |
| Báo **Unresolved reference**, **Type mismatch** | Biên dịch Kotlin | **Build Output**, đường dẫn và dòng mã |
| Báo lỗi xử lý resource/manifest | Xử lý cấu hình hoặc tài nguyên lúc build | **Build Output**, log AAPT/manifest merger |
| APK có nhưng báo **INSTALL_FAILED_...** | Cài đặt/triển khai | **Run**, **Device/Deployment output** |
| App mở lên rồi đóng ngay, xuất hiện **FATAL EXCEPTION** | Runtime crash | **Logcat**, stack trace |
| App chạy nhưng kết quả sai, không có crash | Lỗi logic lúc chạy | **Debugger**, kiểm thử, log có chủ đích |
| App bị đứng lâu, có thông báo **Application Not Responding (ANR)** | Vấn đề đáp ứng lúc chạy | **Logcat**, trace/profiler |
| Task kiểm thử của Gradle thất bại | Giai đoạn kiểm thử trong pipeline | **Test Results** và Build Output; cần đọc loại lỗi thực tế |

Lưu ý: thông báo **BUILD FAILED** có nghĩa một task Gradle thất bại. Nếu task đó là **testDebugUnitTest**, nguyên nhân có thể là **một test chạy rồi thất bại**, không nhất thiết là mã nguồn production không biên dịch được.

## 3. Bản dựng thất bại là gì?

**Build** là quá trình biến đầu vào của dự án thành artifact, thường là APK phục vụ chạy thử hoặc AAB phục vụ phân phối. Gradle cùng Android Gradle Plugin điều phối các task như:

1. Kiểm tra cấu hình dự án và giải quyết dependency.
2. Xử lý AndroidManifest và tài nguyên.
3. Biên dịch Kotlin/Java và mã được sinh ra bởi các công cụ xử lý mã.
4. Chuyển bytecode thành DEX; tùy cấu hình, tối ưu/thu gọn bằng R8.
5. Đóng gói và ký artifact theo build variant.

Không phải dự án nào cũng có cùng số lượng task hoặc đúng một thứ tự duy nhất. Điều quan trọng là **build gặp lỗi trước khi sản phẩm mong muốn được tạo thành công**.

### Ví dụ 1 — Kotlin sai kiểu dữ liệu

Xét đoạn mã trong màn hình tiến độ học tập:

~~~kotlin
val completedLessons: Int = "3"
~~~

Biến khai báo kiểu **Int**, còn **"3"** là chuỗi **String**. Kotlin không tự xem chuỗi này là số nguyên trong phép gán trên. Trình biên dịch sẽ dừng với thông báo tương tự:

~~~text
> Task :app:compileDebugKotlin FAILED
e: .../MainActivity.kt:... Type mismatch:
   inferred type is String but Int was expected

BUILD FAILED
~~~

Thông báo trên là **minh họa**, câu chữ chính xác và tên task thay đổi theo Kotlin/Gradle/AGP.

Cách sửa nếu dữ liệu là số có sẵn trong mã:

~~~kotlin
val completedLessons: Int = 3
~~~

Nếu giá trị ban đầu thực sự là chuỗi đến từ một ô nhập liệu, cần phân tích khả năng chuyển đổi thất bại:

~~~kotlin
val rawInput = "3"
val completedLessons: Int? = rawInput.toIntOrNull()
~~~

**toIntOrNull()** trả về **null** khi chuỗi không biểu diễn được một số nguyên hợp lệ. Đó là vấn đề **kiểm tra đầu vào lúc chạy**, khác với lỗi sai kiểu dữ liệu ở ví dụ đầu tiên.

### Ví dụ 2 — Truy cập tên chưa được khai báo

~~~kotlin
@Composable
fun GreetingScreen() {
    Text(text = studentName)
}
~~~

Nếu **studentName** chưa có trong phạm vi truy cập, compiler có thể báo **Unresolved reference**. Cần khai báo biến hoặc truyền tham số có kiểu rõ ràng:

~~~kotlin
@Composable
fun GreetingScreen(studentName: String) {
    Text(text = studentName)
}
~~~

Lỗi xảy ra khi **biên dịch** vì trình biên dịch chưa biết **studentName** là gì. Chưa cần mở app trên điện thoại để phát hiện.

### Các nhóm build failure khác

| Nhóm | Ví dụ | Cách tiếp cận |
| --- | --- | --- |
| Cú pháp/kiểu Kotlin | Thiếu dấu ngoặc; đối số không đúng kiểu; gọi hàm không tồn tại | Tìm file, dòng và thông báo compiler đầu tiên có ý nghĩa |
| Tài nguyên Android | XML drawable không hợp lệ; tham chiếu resource không giải quyết được | Đọc lỗi resource processing / AAPT và kiểm tra tên, nội dung tài nguyên |
| Manifest merger | Hai phần khai báo Manifest xung đột khi merge | Đọc báo cáo manifest merger và nguồn của từng khai báo |
| Dependency/plugin | Không tải được thư viện; cấu hình Gradle/AGP/Kotlin không tương thích | Kiểm tra tọa độ dependency, repository, cấu hình và mạng |
| Mã được sinh tự động | Bộ xử lý mã Room/KSP báo schema hoặc annotation không hợp lệ | Đọc log task tương ứng, sửa input cho processor |
| R8/release | Bước minify hoặc shrink của bản release thất bại | Đọc task R8 và thông báo thiếu class/quy tắc tương ứng |
| Môi trường build | Hết dung lượng, thiếu bộ nhớ, mất kết nối mạng khi tải dependency | Kiểm tra tài nguyên máy, cache, cấu hình và mạng |

Một mã nguồn Kotlin đúng cú pháp vẫn có thể **build fail** do tài nguyên, dependency hoặc cấu hình ngoài Kotlin.

### Đọc Build Output đúng cách

Trong Android Studio, mở **Build** và xem **Build Output**. Đừng chỉ đọc dòng cuối **BUILD FAILED**; nó cho biết kết quả, thường chưa cho biết nguyên nhân.

Ví dụ:

~~~text
> Task :app:compileDebugKotlin FAILED
e: .../MainActivity.kt:18:25 Unresolved reference: studentName

FAILURE: Build failed with an exception.
...
BUILD FAILED
~~~

Từ đoạn này, ta biết:

- Task bị lỗi là **:app:compileDebugKotlin**.
- Dạng lỗi là **Unresolved reference**.
- File và dòng được nêu ra là nơi cần kiểm tra đầu tiên.
- Không có lý do để tìm **FATAL EXCEPTION** trên thiết bị trong trường hợp này: phiên bản mã mới chưa biên dịch được.

**Thứ tự chẩn đoán:** xác định task thất bại → tìm thông báo nguyên nhân đầu tiên → mở file/dòng liên quan → sửa → chạy lại chính tác vụ build. Các dòng **Caused by** trong log Gradle hoặc thông báo chi tiết của compiler có thể giúp tìm nguyên nhân gốc khi dòng tổng kết quá chung.

## 4. Lỗi cài đặt nằm giữa build và runtime

Giữa **BUILD SUCCESSFUL** và một ứng dụng thật sự đang chạy là bước **cài đặt/triển khai**.

Ví dụ:

~~~text
BUILD SUCCESSFUL
...
Installation failed with message:
INSTALL_FAILED_VERSION_DOWNGRADE
~~~

Trong tình huống này, công cụ đã tạo được bản dựng, nhưng thiết bị từ chối cài phiên bản có **versionCode** thấp hơn bản đang cài. Đây là **install failure**.

Một số tình huống khác:

- Không tìm thấy thiết bị vì emulator chưa khởi động, thiết bị không kết nối hoặc chưa cho phép USB debugging.
- **INSTALL_FAILED_UPDATE_INCOMPATIBLE** vì APK định cập nhật ứng dụng có chữ ký không tương thích với bản đã cài.
- Thiết bị không đáp ứng yêu cầu phiên bản Android tối thiểu (**minSdk**) của ứng dụng.
- Không đủ dung lượng, APK bị lỗi hoặc chính sách thiết bị ngăn cài đặt.

Cách xử lý phụ thuộc thông báo cụ thể. Ví dụ, với lỗi chữ ký không tương thích của bản thử nghiệm, có thể cần dùng đúng khóa ký hoặc **gỡ phiên bản thử nghiệm cũ nếu chấp nhận mất dữ liệu ứng dụng**. Không gỡ ứng dụng tùy tiện khi dữ liệu còn cần giữ.

Như vậy, **Run thất bại** chưa đủ để nói đó là **build failure**; phải xem lỗi nằm trước hay sau việc tạo APK.

## 5. Runtime error là gì?

**Runtime error** xuất hiện khi ứng dụng đang thực thi: lúc khởi động, khi người dùng tương tác, khi nhận dữ liệu từ mạng, đọc cơ sở dữ liệu hoặc khi một tác vụ nền được hệ thống kích hoạt.

Các kiểu lỗi lúc chạy thường gặp:

- **Crash do exception không được xử lý:** chương trình thoát khỏi tiến trình hoặc thành phần đang thực thi; Logcat thường có stack trace.
- **Lỗi logic:** chương trình vẫn chạy nhưng ra kết quả sai, như hiển thị 75% thay vì 60%.
- **Lỗi trạng thái/điều kiện:** dữ liệu rỗng, quyền truy cập bị từ chối, kết nối mất giữa chừng hoặc truy cập đối tượng ở trạng thái không hợp lệ.
- **ANR:** ứng dụng không đáp ứng kịp vì luồng quan trọng bị chặn quá lâu; không nhất thiết có một exception kiểu crash.
- **Lỗi công việc nền:** Worker có thể trả về **Result.failure()** hoặc **Result.retry()** theo logic ứng dụng; kết quả thất bại này không đồng nghĩa cả ứng dụng đã crash.

**Một exception được bắt và xử lý hợp lệ có thể không làm app crash.** Mặt khác, một lỗi logic hoàn toàn có thể xảy ra mà không hề ném exception.

### Ví dụ 3 — Build thành công nhưng crash khi nhấn nút

Đây là một ví dụ Compose tối giản. Giả sử hàm **ProgressScreen()** được gọi từ **setContent** của Activity, và các import Compose thông dụng đã có trong dự án.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.setValue

fun calculatePercent(completed: Int, total: Int): Int {
    return completed * 100 / total
}

@Composable
fun ProgressScreen() {
    var percent by remember { mutableIntStateOf(0) }

    Column {
        Text(text = "Tiến độ: $percent%")
        Button(onClick = {
            percent = calculatePercent(completed = 3, total = 0)
        }) {
            Text("Tính tiến độ")
        }
    }
}
~~~

Đoạn mã trên **hợp lệ về cú pháp và kiểu dữ liệu**. Dự án có thể build và app có thể mở bình thường. Tuy nhiên:

1. Màn hình lần đầu hiển thị **Tiến độ: 0%**.
2. Người dùng nhấn **Tính tiến độ**.
3. Hàm **calculatePercent(3, 0)** thực hiện phép chia số nguyên cho 0.
4. Runtime ném **ArithmeticException**; vì exception không được xử lý, ứng dụng bị crash.

Một log rút gọn có thể có dạng:

~~~text
FATAL EXCEPTION: main
Process: com.example.firstapp
java.lang.ArithmeticException: divide by zero
    at com.example.firstapp.ProgressKt.calculatePercent(Progress.kt:...)
    at com.example.firstapp.ProgressKt... (Progress.kt:...)
    ...
~~~

Đây là **log minh họa**: tên package, tên file, thứ tự frame và số dòng tùy dự án/compiler. Khi xem log thật, tìm exception và frame mã của ứng dụng để xác định nơi phát sinh.

### Sửa theo quy tắc nghiệp vụ

Giả sử quy tắc là: nếu **total <= 0** thì trả về 0%; nếu số bài đã hoàn thành âm hoặc vượt tổng thì chặn về khoảng hợp lệ. Một cách viết an toàn hơn:

~~~kotlin
fun calculatePercent(completed: Int, total: Int): Int {
    if (total <= 0) return 0

    val boundedCompleted = completed.coerceIn(0, total)
    return ((boundedCompleted.toLong() * 100) / total).toInt()
}
~~~

Lợi ích:

- Không chia cho 0.
- Tỷ lệ nằm trong khoảng 0–100 nếu **total > 0**.
- Chuyển sang **Long** trước khi nhân để tránh tràn số kiểu **Int** ở phép nhân trung gian.

Kiểm tra nhanh:

| completed | total | Kết quả | Giải thích |
| ---: | ---: | ---: | --- |
| 3 | 5 | 60 | Trường hợp thông thường |
| 3 | 0 | 0 | Tổng không hợp lệ, theo quy tắc giả định |
| 7 | 5 | 100 | Chặn số đã hoàn thành bằng tổng |
| -2 | 5 | 0 | Chặn số hoàn thành âm |
| 1 | 3 | 33 | Phép chia số nguyên lấy phần nguyên |

**Quy tắc trả về 0% khi total <= 0 là lựa chọn của ví dụ, không phải quy tắc bắt buộc cho mọi ứng dụng.** Nếu dữ liệu không hợp lệ cần được hiển thị thành lỗi, ứng dụng có thể dùng kiểu kết quả hoặc trạng thái lỗi để phản hồi rõ ràng.

## 6. Đọc runtime error bằng Logcat và debugger

Khi build và cài đặt đã thành công nhưng app crash hoặc hành vi bất thường, hãy xem **Logcat** của tiến trình ứng dụng trên đúng thiết bị.

### Cách tiếp cận trong Android Studio

1. Chạy app trên emulator hoặc điện thoại đã kết nối.
2. Mở **View → Tool Windows → Logcat** hoặc công cụ Logcat trong giao diện IDE hiện tại.
3. Chọn đúng thiết bị và tiến trình/package. Bộ lọc có thể hỗ trợ cú pháp như **package:mine**; khả năng và cách hiển thị phụ thuộc phiên bản Android Studio.
4. Thực hiện lại đúng thao tác gây lỗi.
5. Tìm bản ghi **FATAL EXCEPTION**, tên exception, dòng **Caused by** nếu có, và frame gần nhất thuộc package dự án.
6. Đặt breakpoint tại đoạn mã nghi ngờ, chạy Debug và kiểm tra dữ liệu tại thời điểm lỗi.

Một stack trace cho biết **chuỗi lời gọi dẫn đến exception**, thường có tên lớp, phương thức và vị trí file/dòng. Phần đầu log có thể rất dài vì chứa mã framework; hãy tìm frame của **package ứng dụng** và xem nó tương ứng thao tác nào.

### “Caused by” và lỗi lồng nhau

Ví dụ khái niệm:

~~~text
java.lang.RuntimeException: Unable to start activity ...
Caused by: java.lang.IllegalStateException: Missing required state
    at com.example.firstapp.MainViewModel.load(MainViewModel.kt:...)
~~~

Ở đây, dòng ngoài nói Activity không khởi động được, nhưng **IllegalStateException** trong **MainViewModel.load** có thể là nguyên nhân trực tiếp cần kiểm tra. Không dừng lại ở dòng tổng kết đầu tiên.

Cũng cần phân biệt:

- **Log warning/error** không mặc nhiên có nghĩa ứng dụng crash.
- **Debugger** giúp kiểm tra giá trị biến và điều kiện rẽ nhánh; không thay thế kiểm thử đầy đủ.
- **Không có FATAL EXCEPTION** không có nghĩa mọi thứ đúng: một màn hình không cập nhật hoặc kết quả sai vẫn là runtime/logic issue.
- Với **ANR**, cần xem trace và các tác vụ chặn luồng, không tìm riêng exception chia cho 0 hay null.

Khi ghi log để chẩn đoán, tránh in mật khẩu, token, thông tin cá nhân hoặc toàn bộ dữ liệu học tập của người dùng.

## 7. Quy trình chẩn đoán từ thông báo đầu tiên

Khi nhấn **Run** mà thấy lỗi, dùng quy trình sau:

~~~mermaid
flowchart TD
    A["Nhấn Run hoặc thực hiện thao tác"] --> B{"Task build<br/>có thất bại?"}
    B -->|Có| C["Build Output<br/>Đọc task và lỗi gốc"]
    C --> D["Sửa source/resource/config<br/>rồi build lại"]
    B -->|Không| E{"Ứng dụng cài được?"}
    E -->|Không| F["Run / Deployment output<br/>Đọc mã lỗi cài đặt"]
    E -->|Có| G{"App crash, treo hoặc<br/>chạy sai khi thao tác?"}
    G -->|Crash| H["Logcat, stack trace,<br/>breakpoint"]
    G -->|Treo / ANR| I["Main thread, trace,<br/>Profiler"]
    G -->|Chạy sai| J["Kiểm tra dữ liệu, trạng thái,<br/>điều kiện và test"]
    G -->|Không| K["Chạy các ca kiểm tra tiếp theo"]
~~~

Các bước nên thực hiện có bằng chứng:

1. **Ghi thao tác kích hoạt:** nhấn **Run** hay nhấn một nút trong ứng dụng? Màn hình đã mở chưa?
2. **Xác định giai đoạn:** lỗi nằm trong Build Output, Deployment Output hay Logcat?
3. **Lấy thông báo cụ thể:** task đầu tiên thất bại, mã **INSTALL_FAILED_...**, tên exception hoặc sự sai lệch kết quả.
4. **Thu hẹp phạm vi:** tạo ca tái hiện nhỏ với đúng input, thiết bị, build variant và trạng thái ứng dụng.
5. **Sửa nguyên nhân:** sửa kiểu dữ liệu, dependency, điều kiện đầu vào, trạng thái, quyền hoặc tác vụ đang chặn.
6. **Xác minh lại:** build lại, cài lại nếu cần, chạy đúng ca gây lỗi; thêm test để tránh tái phát.

Tránh thay nhiều yếu tố cùng lúc, vì khó biết sửa đổi nào đã giải quyết vấn đề.

### Phân biệt một số trường hợp dễ nhầm

**Trường hợp A: Trên máy vẫn có APK hoặc điện thoại vẫn còn app, nhưng build vừa thất bại.** Có thể bạn đang nhìn **artifact hoặc bản cài từ lần build trước**. Không lấy việc mở được bản cũ để kết luận mã vừa sửa đã build thành công. Kiểm tra đúng build variant, thời điểm tạo artifact và kết quả task hiện tại.

**Trường hợp B: Gradle báo thất bại khi chạy test.** Ví dụ **testDebugUnitTest** fail vì một assertion không đúng. Pipeline Gradle đã thất bại ở **bước kiểm thử**, trong khi bản thân ứng dụng có thể vẫn biên dịch được. Hãy đọc **test report** để phân biệt assertion failure, exception lúc chạy test và compile failure.

**Trường hợp C: Chỉ bản release gặp lỗi.** Bản release có thể bật R8, dùng cấu hình ký khác, endpoint khác hoặc rules khác. Cần so sánh bản debug/release, log và mapping (nếu có) trước khi kết luận nguyên nhân.

**Trường hợp D: Build và chạy được nhưng thao tác nền không thành công.** Một Worker có thể kết thúc với **Result.retry()** do mạng chưa sẵn sàng hoặc **Result.failure()** vì điều kiện nghiệp vụ. Đây có thể là trạng thái công việc được xử lý đúng thiết kế; cần đọc kết quả và log công việc, không tự gắn nhãn crash.

## 8. Áp dụng vào kiến trúc Android thực tế

Sau dự án đầu tiên, ứng dụng thường có nhiều lớp và nhiều nguồn dữ liệu hơn. Vẫn giữ cùng nguyên tắc: **xác định giai đoạn trước khi tìm cách sửa**.

| Thành phần | Ví dụ lỗi khi build | Ví dụ lỗi khi chạy |
| --- | --- | --- |
| **Jetpack Compose** | Gọi composable sai chữ ký; thiếu import hoặc dependency cần thiết | State/logic cập nhật sai, màn hình không thay đổi như mong đợi, exception trong callback |
| **ViewModel / StateFlow** | Sai kiểu của giá trị flow; lời gọi API không tồn tại | UI hiển thị state cũ, xử lý lỗi từ repository không đầy đủ, exception trong coroutine |
| **Room** | Room compiler/KSP báo entity, DAO, query hoặc annotation không hợp lệ | Mở DB thất bại vì thiếu migration, thao tác DB lỗi, truy vấn mất nhiều thời gian |
| **WorkManager** | Sai kiểu Worker hoặc không giải quyết được class/dependency | Worker retry/failure, ràng buộc network chưa thỏa, lỗi trong logic đồng bộ |
| **Quyền và tài nguyên** | Manifest XML không hợp lệ, tài nguyên không biên dịch | **SecurityException** khi thiếu quyền hợp lệ, tài nguyên/đầu vào không thỏa điều kiện |
| **Phát hành Google Play** | Task tạo AAB/ký artifact không thành công | Crash/ANR chỉ phát sinh ở một nhóm thiết bị hoặc bản release |

Một ví dụ liên hoàn:

1. Người học nhấn **Hoàn thành** trên màn hình Compose.
2. ViewModel cập nhật **StateFlow** để UI phản ánh trạng thái.
3. Repository ghi tiến độ vào **Room**.
4. **WorkManager** lên lịch đồng bộ khi thiết bị có mạng.

Nếu Kotlin báo **Unresolved reference** trong ViewModel trước khi cài, đó là **build failure**. Nếu ứng dụng chạy tới lúc mở Room và ném **IllegalStateException** do thiếu migration, đó là **runtime failure**. Nếu WorkManager chờ mạng, đó có thể chỉ là **ràng buộc công việc chưa thỏa**, hoàn toàn không phải lỗi. Nếu màn hình hiển thị tiến độ sai dù mọi bước vẫn chạy, cần điều tra **lỗi logic hoặc quản lý state**.

Khi hiệu năng kém, Android Studio Profiler và trace giúp xác định thao tác nào tốn thời gian, chẳng hạn I/O trên main thread hoặc xử lý dữ liệu không đúng vị trí. **Build thành công không nói gì chắc chắn về độ mượt và hiệu năng trên thiết bị thật.**

## 9. Thực hành có hướng dẫn: tái hiện hai loại lỗi

Mục tiêu: tự tạo ra **một lỗi build** và **một lỗi runtime** trong dự án Android Kotlin/Compose, rồi so sánh dấu hiệu.

### Chuẩn bị

Tạo hoặc mở dự án Android đầu tiên có Kotlin, Jetpack Compose, một emulator hoặc thiết bị đã kết nối. Đảm bảo dự án đang build thành công trước khi thực hành.

Thực hiện **hai vòng riêng biệt**: hoàn tất và sửa lỗi vòng thứ nhất trước khi tạo lỗi của vòng thứ hai. Nếu để lỗi Kotlin chưa sửa, bạn sẽ không thể cài bản mới để thử runtime.

### Vòng 1 — Cố ý làm build thất bại

Thêm một dòng vào mã Kotlin của dự án:

~~~kotlin
val totalLessons: Int = "5"
~~~

1. Chạy **Build → Make Project** hoặc task **:app:assembleDebug**.
2. Ghi lại task thất bại, lỗi kiểu dữ liệu, file và dòng.
3. Mở **Build Output** và xác định nguyên nhân; không cần tìm runtime stack trace.
4. Sửa thành **val totalLessons: Int = 5**.
5. Build lại, xác nhận **BUILD SUCCESSFUL** ở tác vụ đang thực hiện.

**Điểm học được:** lỗi kiểu dữ liệu được chặn ngay ở compiler; ứng dụng mới chưa thể được chạy với đoạn mã sai đó.

### Vòng 2 — Cố ý tạo lỗi lúc chạy

Dùng **ProgressScreen()** và **calculatePercent()** trong mục 5, hoặc đưa hàm tính toán tương đương vào màn hình Compose của dự án.

1. Đảm bảo source **không còn lỗi biên dịch**.
2. Build và chạy ứng dụng.
3. Quan sát màn hình xuất hiện bình thường trước khi nhấn nút.
4. Nhấn **Tính tiến độ** để thực hiện phép chia cho 0.
5. Mở Logcat, lọc theo tiến trình của ứng dụng và ghi lại **ArithmeticException** cùng frame trong mã dự án.
6. Sửa hàm theo quy tắc chặn dữ liệu của mục 5.
7. Chạy lại cùng thao tác; xác nhận app không crash và kết quả là **0%**.

**Điểm học được:** mã hợp lệ ở thời điểm biên dịch vẫn có thể thất bại khi nhận dữ liệu hoặc thao tác cụ thể.

### Mẫu phiếu quan sát

| Nội dung cần ghi | Vòng 1: build | Vòng 2: runtime |
| --- | --- | --- |
| Thao tác kích hoạt | Build project | Nhấn nút trên màn hình |
| App mới đã mở chưa? | Chưa (vì build fail) | Có, trước lúc crash |
| Công cụ quan sát | Build Output | Logcat |
| Thông báo chính | Type mismatch | ArithmeticException |
| Vị trí sửa | Phép gán sai kiểu | Phép chia, điều kiện đầu vào |
| Xác minh | Build lại thành công | Chạy lại đúng input không crash |

Từ hai vòng này, bạn có thể lập checklist chẩn đoán cá nhân cho mọi lỗi tiếp theo.

## 10. Ngăn lỗi tái phát bằng kiểm thử

Thay vì chỉ sửa để không thấy lỗi nữa, hãy biến dữ liệu gây lỗi thành một bài kiểm thử.

Ví dụ với hàm **calculatePercent()** đã sửa:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class ProgressCalculatorTest {
    @Test
    fun zeroTotalReturnsZero() {
        assertEquals(0, calculatePercent(3, 0))
    }

    @Test
    fun validTotalReturnsSixty() {
        assertEquals(60, calculatePercent(3, 5))
    }

    @Test
    fun completedIsBoundedToTotal() {
        assertEquals(100, calculatePercent(7, 5))
    }
}
~~~

Các test này phù hợp với **local unit test** khi hàm tính toán thuần Kotlin và các phụ thuộc JUnit cần thiết đã được cấu hình. Chúng giúp kiểm tra logic không phụ thuộc UI hoặc thiết bị.

Đối với Compose và hành vi Android, cần bổ sung **instrumented/UI tests** khi muốn xác nhận giao diện, tương tác hoặc thành phần phụ thuộc framework. Với Room, có thể kiểm thử migration và truy vấn bằng dữ liệu mô phỏng/thiết bị phù hợp. Với WorkManager, kiểm tra ràng buộc, cơ chế retry và những trường hợp offline/online theo thiết kế.

**Kết quả test thất bại là tín hiệu cần phân tích**, không mặc nhiên có nghĩa ứng dụng không thể build hoặc không thể chạy. Test có thể fail vì assertion, môi trường, race condition hay exception trong luồng kiểm thử.

### Trước khi báo lỗi đã được sửa

- Xác minh **đúng commit, đúng build variant và đúng artifact** đang kiểm tra.
- Tái hiện lại **chính input và thao tác trước đây gây lỗi**.
- Kiểm tra cả trường hợp bình thường và biên, như tổng bằng 0 hoặc dữ liệu rỗng.
- Đánh giá trên thiết bị/emulator phù hợp; nếu lỗi chỉ có ở bản release thì phải xác minh bản release.
- Nếu lỗi liên quan hiệu năng hoặc tác vụ nền, quan sát trace/trạng thái công việc, không chỉ kiểm tra app “chưa crash”.

## 11. Câu hỏi tự kiểm tra

### Đề bài

Xét các tình huống độc lập sau. Với mỗi tình huống, xác định **build / install / runtime / test pipeline** là nhóm cần kiểm tra trước, chỉ ra nơi xem bằng chứng và nêu hướng xử lý.

1. Kotlin báo **Unresolved reference: courseTitle** khi nhấn Build.
2. Android Studio báo **BUILD SUCCESSFUL**, sau đó **INSTALL_FAILED_UPDATE_INCOMPATIBLE**.
3. Ứng dụng mở bình thường; khi nhấn **Lưu tiến độ**, xuất hiện **FATAL EXCEPTION** có **IllegalStateException** từ mã Room.
4. Ứng dụng không crash nhưng hiện **100%** khi người học mới làm xong **3/5** bài.
5. Task **:app:testDebugUnitTest** thất bại vì **expected: 60 but was: 50**.
6. WorkManager đang đợi ràng buộc có mạng trước khi chạy tác vụ đồng bộ; ứng dụng vẫn hoạt động bình thường.

Sau đó trả lời thêm: tại sao việc nhấn **Run** và thấy thông báo lỗi **không đủ** để kết luận đó là lỗi biên dịch?

### Tự đối chiếu

1. **Build failure:** mở Build Output, xem tên biến, phạm vi khai báo và file/dòng do Kotlin compiler báo.
2. **Install/deploy failure:** APK đã tạo nhưng không cài được do chữ ký bản cập nhật không tương thích; kiểm tra cách ký, package và tình trạng bản cài trên thiết bị, cân nhắc dữ liệu trước khi gỡ.
3. **Runtime failure:** kiểm tra Logcat, exception và stack trace, đối chiếu cấu hình Room, migration hoặc thao tác DB thực tế.
4. **Runtime logic bug:** dùng debugger/test xác nhận dữ liệu **3/5** phải là **60%**, tìm phép tính hoặc state bị sai; không nhất thiết có exception.
5. **Test pipeline failure:** một assertion sai khiến task test thất bại. Đọc test report và logic tính toán; không vội quy cho compiler.
6. **Không nhất thiết là lỗi:** nếu WorkManager được cấu hình chỉ chạy khi có mạng, việc đợi ràng buộc là hành vi mong đợi.

**Run** bao gồm nhiều giai đoạn nối tiếp nhau: build, cài đặt, khởi chạy và thực thi app. Chỉ thông báo cụ thể từ **Build Output**, **Run/Deployment** hoặc **Logcat** mới giúp xác định chính xác bước gặp sự cố.

## 12. Tổng kết và tài liệu chính thức

Trong dự án Android đầu tiên, kỹ năng quan trọng là **định vị sự cố bằng bằng chứng trước khi chỉnh mã**.

- **Build failure:** tập trung vào Gradle task, Kotlin compiler, dependency, resource, manifest hoặc công cụ tạo artifact.
- **Install failure:** tập trung vào thiết bị, bản APK, chữ ký, phiên bản và khả năng triển khai.
- **Runtime failure:** tập trung vào input, trạng thái, callback, exception, stack trace, thread và hành vi thiết bị.
- **Test failure:** tập trung vào kết quả test, assertion, lỗi trong lúc chạy test và môi trường kiểm thử.

Một dự án có thể **build thành công nhưng chạy sai**; cũng có thể **build fail chỉ vì một task test** dù mã production biên dịch được. Dấu hiệu đầu tiên cần kiểm tra là **lỗi xuất hiện ở bước nào**, sau đó mới chọn cách sửa.

Tài liệu đọc thêm:

- [Android Developers — Build your app](https://developer.android.com/build): cơ chế và cấu hình build ứng dụng Android.
- [Android Developers — Build your app from the command line](https://developer.android.com/studio/build/building-cmdline): dùng Gradle và các task build từ terminal.
- [Android Developers — Run apps on a hardware device](https://developer.android.com/studio/run/device): kết nối và chạy ứng dụng trên thiết bị.
- [Android Developers — View logs with Logcat](https://developer.android.com/studio/debug/logcat): đọc log và stack trace của ứng dụng.
- [Android Developers — Debug your app](https://developer.android.com/studio/debug): sử dụng debugger để kiểm tra mã đang thực thi.
- [Android Developers — Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions): tình huống migration gây lỗi khi làm việc với Room.
- [Android Developers — Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/define-work): cấu hình ràng buộc và yêu cầu chạy tác vụ WorkManager.
