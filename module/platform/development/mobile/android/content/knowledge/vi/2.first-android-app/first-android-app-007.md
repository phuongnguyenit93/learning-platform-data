# Đọc Logcat để xác định nguyên nhân ứng dụng bị đóng

> **Chương:** Dự án đầu tiên  
> **Module:** ANDROID_APPLICATION_DEVELOPMENT — phát triển ứng dụng Android bằng Kotlin và Jetpack Compose.

Khi đang thử ứng dụng Android đầu tiên, bạn chạm vào một nút và ứng dụng đột ngột biến mất khỏi màn hình. Việc chạy lại nhiều lần thường không giúp biết lỗi nằm ở đâu. **Logcat** trong Android Studio ghi lại thông điệp từ ứng dụng và hệ thống, trong đó có ngoại lệ (*exception*) và **stack trace** — chuỗi lời gọi hàm dẫn đến lỗi. Đọc đúng các thông tin này giúp bạn đi từ triệu chứng “ứng dụng bị đóng” đến một dòng mã Kotlin có thể kiểm tra và sửa.

Trong quá trình học tiếp về màn hình Jetpack Compose, ViewModel và luồng dữ liệu, Room, đồng bộ khi mất mạng và WorkManager, thao tác tìm nguyên nhân bằng Logcat vẫn là kỹ năng cốt lõi. Bài này tập trung vào lỗi khi chạy ứng dụng trên máy ảo hoặc thiết bị thật, chưa đi sâu vào hệ thống báo cáo crash khi đã phát hành trên Google Play.

## Mục tiêu học tập

Sau bài này, bạn có thể:

1. Mở Logcat, chọn đúng thiết bị và khoanh vùng nhật ký của ứng dụng.
2. Phân biệt một **crash do ngoại lệ không được xử lý** với việc rời màn hình, ứng dụng không phản hồi (ANR) hoặc tiến trình bị hệ thống kết thúc.
3. Đọc các thành phần quan trọng: thời điểm, tiến trình, `FATAL EXCEPTION`, loại ngoại lệ, `Caused by` và vị trí `TenFile.kt:soDong`.
4. Đặt giả thuyết từ stack trace, sửa nguyên nhân trong Kotlin/Compose và tái hiện tình huống để xác minh.

## 1. Logcat cho biết điều gì?

Logcat là luồng nhật ký của thiết bị Android. Mỗi bản ghi thường kèm thời gian, mã tiến trình (PID), mã luồng (TID), **tag** (nhãn nguồn phát), mức độ và thông điệp.

Ví dụ minh họa một dòng log:

```text
12-15 10:24:11.240  23456-23456  FirstApp  com.example.firstapp  D  Người dùng mở màn hình chính
```

| Thành phần | Ý nghĩa khi điều tra |
| --- | --- |
| `12-15 10:24:11.240` | Thời điểm xảy ra; đối chiếu với lúc bạn chạm nút hoặc ứng dụng biến mất. |
| `23456-23456` | PID–TID; giúp nối các dòng log cùng một tiến trình, một luồng. |
| `FirstApp` | Tag do lập trình viên chọn; log của lỗi Java/Kotlin thường có tag `AndroidRuntime`. |
| `com.example.firstapp` | Tên package của ứng dụng; dùng để lọc log từ đúng dự án. |
| `D` | Mức Debug. Các mức thường gặp gồm Verbose, Debug, Info, Warn, Error và Assert. |
| Phần thông điệp | Diễn biến, dữ liệu chẩn đoán hoặc thông tin ngoại lệ. |

Một dòng mức **Error** không nhất thiết khiến ứng dụng đóng: thư viện và hệ thống cũng có thể ghi lỗi đã được xử lý. Ngược lại, nếu chỉ nhìn các dòng Error mới nhất, bạn có thể bỏ lỡ nguyên nhân trước đó. Với một crash do ngoại lệ Java/Kotlin không được xử lý, dấu hiệu có giá trị thường là khối `FATAL EXCEPTION` của **đúng tiến trình ứng dụng**.

## 2. Mở Logcat và tái hiện lỗi có kiểm soát

1. Mở dự án trong **Android Studio**, kết nối điện thoại (đã bật gỡ lỗi USB) hoặc khởi động Android Emulator, rồi chạy cấu hình ứng dụng.
2. Vào **View → Tool Windows → Logcat**. Chọn đúng thiết bị và tiến trình ứng dụng ở thanh công cụ của Logcat, nếu các lựa chọn đó xuất hiện.
3. Trong ô truy vấn, nhập `package:mine` để lọc các package thuộc dự án đang mở. Nếu có nhiều ứng dụng hoặc tiến trình, dùng package thực tế, chẳng hạn `package:com.example.firstapp`.
4. Xác định thao tác gây lỗi: mở ứng dụng từ màn hình chính, bấm nút nào, nhập dữ liệu gì, đang ở màn hình nào. Ghi nhận thời gian gần đúng.
5. Thực hiện lại **đúng thao tác đó một lần**, quan sát nơi ứng dụng bị đóng và tìm nhật ký phát sinh gần thời điểm ấy.

Các truy vấn hữu ích trong Logcat của Android Studio:

| Truy vấn | Khi nào dùng |
| --- | --- |
| `package:mine` | Xem hoạt động của ứng dụng thuộc dự án hiện tại. |
| `package:mine is:crash` | Khoanh vùng những mục Logcat nhận diện là crash. |
| `package:mine is:stacktrace` | Tìm thông điệp có dạng stack trace, kể cả khi không ở mức Error. |
| `package:mine level:ERROR` | Thu hẹp vào mức Error trở lên. |
| `package:mine age:5m` | Chỉ xét log trong khoảng năm phút gần đây, theo thời gian máy chạy Android Studio. |
| `tag:AndroidRuntime` | Tập trung vào thông điệp runtime khi cần kiểm tra crash Java/Kotlin. |

Các từ khóa lọc dùng được riêng lẻ hoặc kết hợp bằng khoảng trắng. **Không giữ truy vấn quá hẹp nếu không thấy kết quả.** Chẳng hạn, `is:crash` phù hợp để phát hiện lỗi rồi có thể chuyển lại `package:mine` để đọc thông điệp dẫn tới lỗi. Khi ứng dụng đã chết, danh sách tiến trình đang chạy có thể không còn PID cũ; hãy lọc theo package hoặc xem các bản ghi đã lưu trong phiên Logcat.

> **Lưu ý:** Nếu bấm vào vùng log hoặc cuộn lên để xem lỗi cũ, Logcat có thể ngừng tự cuộn xuống cuối. Dùng nút **Scroll to the End** khi muốn quan sát bản ghi mới. Đừng vội xóa toàn bộ nhật ký trước khi chép lại stack trace quan trọng.

## 3. Đọc stack trace để đi từ triệu chứng đến dòng mã

Giả sử bạn vừa mở ứng dụng, nó lập tức đóng và Logcat hiển thị đoạn sau. Đây là **log minh họa**, nên PID, package, tên tệp và số dòng chỉ là ví dụ:

```text
12-15 10:24:11.240  23456-23456  AndroidRuntime  E  FATAL EXCEPTION: main
12-15 10:24:11.240  23456-23456  AndroidRuntime  E  Process: com.example.firstapp, PID: 23456
12-15 10:24:11.240  23456-23456  AndroidRuntime  E  java.lang.RuntimeException: Unable to start activity ComponentInfo{com.example.firstapp/com.example.firstapp.MainActivity}
12-15 10:24:11.240  23456-23456  AndroidRuntime  E      at android.app.ActivityThread.performLaunchActivity(ActivityThread.java:...)
12-15 10:24:11.240  23456-23456  AndroidRuntime  E  Caused by: java.lang.NullPointerException
12-15 10:24:11.240  23456-23456  AndroidRuntime  E      at com.example.firstapp.MainActivity.onCreate(MainActivity.kt:23)
12-15 10:24:11.240  23456-23456  AndroidRuntime  E      at android.app.Activity.performCreate(Activity.java:...)
```

Hãy đọc theo thứ tự:

1. **`FATAL EXCEPTION: main`**: một ngoại lệ không được xử lý xảy ra trên luồng giao diện chính (`main`), làm tiến trình gặp lỗi nghiêm trọng. Crash cũng có thể xảy ra ở luồng khác.
2. **`Process: ...` và `PID`**: xác nhận khối này thuộc `com.example.firstapp`, không phải lỗi của một ứng dụng khác trên thiết bị.
3. **`RuntimeException: Unable to start activity`**: mô tả triệu chứng khi hệ thống khởi chạy Activity. Đây thường là lỗi bao ngoài, **chưa đủ để kết luận nguyên nhân gốc**.
4. **`Caused by: java.lang.NullPointerException`**: chuỗi nguyên nhân cho thấy có thao tác không hợp lệ với giá trị `null`. Nếu có nhiều `Caused by` lồng nhau, tiếp tục đọc vào nguyên nhân sâu hơn và đối chiếu các frame liên quan.
5. **`MainActivity.kt:23`**: dòng thuộc mã dự án đầu tiên có liên quan trực tiếp. Có thể nhấp vào liên kết tên tệp trong Android Studio để mở đúng vị trí; sau đó xem cả các dòng xung quanh.

Một frame thường có dạng:

```text
at ten.package.TenLop.tenHam(TenFile.kt:23)
```

Phần `at` cho biết một lời gọi trong chuỗi thực thi; **frame đầu tiên nhìn thấy không luôn là dòng phải sửa**. Với ứng dụng dùng Compose, các frame của `androidx.compose.*`, Kotlin hoặc framework Android có thể xuất hiện rất nhiều. Hãy tìm frame thuộc package của bạn, nhất là ở gần nơi ngoại lệ phát sinh và trong nhánh `Caused by`, rồi kiểm tra dữ liệu đi vào hàm đó.

Nguyên tắc là **chẩn đoán bằng cả loại ngoại lệ, thông điệp và ngữ cảnh mã nguồn**. Số dòng trong log chỉ là điểm bắt đầu; sau khi chỉnh sửa tệp, số dòng có thể thay đổi.

## 4. Ví dụ Kotlin: ứng dụng đóng ngay khi khởi chạy

Giả sử `MainActivity` hiển thị lời chào bằng Jetpack Compose. Lập trình viên tin rằng mọi `Intent` mở Activity đều có thêm trường `username`:

```kotlin
import android.os.Bundle
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        val name = intent.getStringExtra("username")!!

        setContent {
            MaterialTheme {
                Text("Xin chào, $name!")
            }
        }
    }
}
```

Khi người dùng mở ứng dụng qua biểu tượng launcher, `Intent` có thể **không chứa** khóa `username`. Hàm `getStringExtra()` trả về `null`, còn toán tử `!!` ép giá trị phải khác `null`; kết quả là ngoại lệ. Logcat lúc đó có thể báo `NullPointerException` ở `MainActivity.onCreate`, trước khi nội dung Compose kịp hiển thị.

Hãy sửa tại chỗ dữ liệu được đọc, xác định giá trị mặc định hợp lệ:

```kotlin
val name = intent.getStringExtra("username")
    ?.takeIf { it.isNotBlank() }
    ?: "bạn"

setContent {
    MaterialTheme {
        Text("Xin chào, $name!")
    }
}
```

Cách sửa này xử lý cả trường hợp thiếu `username` lẫn chuỗi rỗng hoặc toàn khoảng trắng. Trong sản phẩm thật, nếu tên người dùng là dữ liệu **bắt buộc** để tiếp tục, nên hiển thị trạng thái lỗi hoặc điều hướng tới bước nhập tên thay vì tự chọn một giá trị gây hiểu nhầm. Mục tiêu là xử lý rõ ràng trường hợp thiếu dữ liệu, không đơn thuần che ngoại lệ bằng `try/catch` bao trùm.

Để xác minh, hãy chạy lại ứng dụng từ launcher **không truyền** `username`, sau đó thử một luồng khởi chạy **có truyền** `username` nếu ứng dụng hỗ trợ. Cả hai trường hợp phải đưa ra giao diện phù hợp, và Logcat không xuất hiện crash tương ứng nữa.

## 5. Ví dụ Compose: ứng dụng đóng sau khi bấm nút

Một màn hình Compose có thể chạy bình thường lúc đầu nhưng crash khi trạng thái thay đổi. Xét ví dụ:

```kotlin
@Composable
fun TaskScreen() {
    val tasks = remember { listOf("Viết mã", "Chạy thử") }
    var index by remember { mutableIntStateOf(0) }

    Column {
        Text(tasks[index])
        Button(onClick = { index++ }) {
            Text("Tiếp")
        }
    }
}
```

Ví dụ này giả sử đã import các thành phần Compose như `remember`, `mutableIntStateOf`, `getValue`, `setValue`, `Column`, `Text` và `Button`.

Ban đầu `index = 0`, danh sách có hai phần tử với chỉ số `0` và `1`. Sau hai lần nhấn **Tiếp**, `index = 2`; khi giao diện thực hiện lại, biểu thức `tasks[index]` truy cập vị trí không tồn tại. Logcat có thể chỉ ra:

```text
FATAL EXCEPTION: main
java.lang.IndexOutOfBoundsException: Index 2 out of bounds for length 2
    at com.example.firstapp.ui.TaskScreenKt.TaskScreen(TaskScreen.kt:18)
    ...
```

Nguyên nhân không phải “Compose tự đóng ứng dụng” mà là **trạng thái chỉ số không còn hợp lệ đối với dữ liệu**. Sửa bằng cách bảo vệ cả lúc đọc lẫn lúc cập nhật:

```kotlin
@Composable
fun TaskScreen() {
    val tasks = remember { listOf("Viết mã", "Chạy thử") }
    var index by remember { mutableIntStateOf(0) }

    Column {
        Text(tasks.getOrNull(index) ?: "Đã hết công việc")
        Button(
            onClick = {
                if (index < tasks.lastIndex) index++
            },
            enabled = index < tasks.lastIndex
        ) {
            Text("Tiếp")
        }
    }
}
```

Sau khi sửa, nhấn liên tiếp tới mục cuối và quan sát trạng thái nút. Với màn hình lấy danh sách từ **ViewModel, Flow hoặc Room**, dữ liệu có thể thay đổi độ dài; cần kiểm tra cả trường hợp danh sách trống, đang tải hoặc chỉ số cũ không còn hợp lệ. Cách phòng vệ chính xác phụ thuộc vào quy tắc chọn mục của màn hình.

## 6. Các loại ngoại lệ thường gặp và hướng truy tìm

| Dấu hiệu trong Logcat | Giả thuyết cần kiểm tra | Hướng xử lý theo nguyên nhân |
| --- | --- | --- |
| `NullPointerException` | Ép `!!`, dữ liệu từ Intent/API/cơ sở dữ liệu vắng mặt, hoặc dùng đối tượng chưa khởi tạo. | Kiểm tra nguồn dữ liệu, xử lý `null` rõ ràng. |
| `IndexOutOfBoundsException` | Chỉ số danh sách sai, dữ liệu đã thay đổi sau khi chọn. | So sánh `index` với `size`, sử dụng `getOrNull` hoặc điều chỉnh trạng thái. |
| `IllegalArgumentException` | Giá trị truyền vào hàm, tham số điều hướng hoặc định dạng không hợp lệ. | Đọc thông điệp ngoại lệ và xác thực đầu vào theo hợp đồng của API. |
| `IllegalStateException` | Thao tác ở trạng thái/vòng đời không phù hợp hoặc dùng API chưa đáp ứng điều kiện. | Xem lời gọi gây lỗi và điều kiện trạng thái cần có trước khi gọi. |
| `SecurityException` | Thao tác bị từ chối do quyền truy cập hoặc ràng buộc nền tảng. | Đối chiếu quyền trong manifest, quyền lúc chạy và API đang gọi. |
| `SQLiteException` hoặc lỗi từ Room | Câu truy vấn, schema hay migration có vấn đề. | Xem `Caused by`, tên bảng/cột và phiên bản schema; kiểm tra luồng thao tác dữ liệu. |

Bảng trên giúp lập giả thuyết, **không thay thế việc đọc stack trace thật**. Một loại ngoại lệ có thể xuất phát từ nhiều nguyên nhân khác nhau. Đừng sửa hàng loạt theo tên lỗi trước khi xác định được đường đi dữ liệu và dòng mã của ứng dụng.

## 7. Khi không thấy `FATAL EXCEPTION`

Không phải mọi lần màn hình biến mất đều là crash Java/Kotlin. Hãy phân loại bằng dấu hiệu quan sát được:

| Hiện tượng | Đầu mối nên tìm | Điều cần kiểm tra |
| --- | --- | --- |
| Ứng dụng đóng đột ngột và có `FATAL EXCEPTION`. | `AndroidRuntime`, `Process`, loại ngoại lệ, `Caused by`, frame của ứng dụng. | Chẩn đoán ngoại lệ chưa xử lý. |
| Ứng dụng đơ, xuất hiện thông báo **App isn't responding**. | Thông điệp **ANR**, dấu vết luồng chính bị chặn. | Công việc dài trên main thread; luồng, tác vụ I/O hoặc khóa. ANR không nhất thiết có `FATAL EXCEPTION`. |
| Tiến trình kết thúc mà không thấy stack trace Java/Kotlin. | Thời điểm tiến trình dừng, log hệ thống có liên quan; nếu nghi lỗi native, kiểm tra thông báo crash native. | Có thể là lỗi native, hệ thống thu hồi tiến trình, người dùng buộc dừng hoặc nguyên nhân khác. Chưa đủ bằng chứng để kết luận. |
| Bấm Back thì Activity biến mất nhưng ứng dụng không báo lỗi. | Điều hướng, vòng đời Activity, back stack và thao tác người dùng. | Đây có thể là hành vi bình thường, không phải crash. |
| Không có log đúng thời điểm. | Thiết bị, thời gian, package, bộ lọc, phiên Logcat và tiến trình. | Mở rộng truy vấn, tái hiện lỗi, kiểm tra có đang xem đúng thiết bị hay không. |

Ví dụ, với một tác vụ nặng chạy trực tiếp trong `onClick` hoặc `onCreate`, ứng dụng có thể không phản hồi mà không sinh ra ngoại lệ. Trong các bài sau, những tác vụ dữ liệu hoặc đồng bộ nên được thiết kế phù hợp với coroutine, ViewModel và WorkManager; nhưng **Logcat là nơi bắt đầu khoanh vùng**, chưa thể tự chứng minh giải pháp kiến trúc nào là đúng.

Khi Logcat hiển thị `PROCESS ENDED` rồi `PROCESS STARTED`, đó là dấu mốc tiến trình dừng và khởi động lại, **không tự nó chứng minh nguyên nhân**. Hãy đọc log quanh thời điểm kết thúc.

## 8. Quy trình điều tra và xác minh sau khi sửa

Áp dụng cùng một vòng lặp cho lỗi trên màn hình đầu tiên và các lỗi ở những màn hình phức tạp hơn:

1. **Mô tả triệu chứng:** “Mở từ launcher thì đóng ngay” hoặc “Nhấn Tiếp hai lần thì đóng”, kèm thiết bị, phiên bản Android và dữ liệu nhập liên quan.
2. **Tái hiện có kiểm soát:** chạy bản Debug trên thiết bị/emulator, ghi thời điểm và thao tác cụ thể.
3. **Khoanh vùng nhật ký:** chọn thiết bị, lọc `package:mine`; tìm `is:crash` rồi quay lại log rộng hơn nếu cần bối cảnh.
4. **Trích bằng chứng:** ghi loại ngoại lệ, toàn bộ chuỗi `Caused by` có liên quan, frame đầu tiên thuộc mã ứng dụng và các dòng log ngay trước đó.
5. **Đọc mã tại vị trí nghi vấn:** kiểm tra giá trị `null`, chỉ số, trạng thái, quyền hoặc kết quả bất đồng bộ thực tế. Đặt một giả thuyết cụ thể có thể kiểm chứng.
6. **Sửa nguyên nhân:** bổ sung kiểm tra đầu vào, điều kiện trạng thái hoặc xử lý lỗi phù hợp; tránh chỉ bắt ngoại lệ rồi bỏ qua.
7. **Chạy lại chính kịch bản cũ:** xác nhận màn hình hoạt động, không còn crash tương ứng, sau đó thử thêm ca biên như dữ liệu rỗng, thao tác nhanh hoặc xoay màn hình nếu liên quan.

Khi cần quan sát trạng thái trung gian, có thể thêm log có mục đích:

```kotlin
import android.util.Log

fun logTaskIndex(index: Int, taskCount: Int) {
    Log.d("FirstApp", "Chỉ số được chọn: $index; số mục: $taskCount")
}
```

Ví dụ, gọi `logTaskIndex(index, tasks.size)` tại điểm cần kiểm tra trong `TaskScreen`. Nên đặt log ngay trước và sau bước nghi vấn, hoặc sử dụng breakpoint của debugger để xem giá trị biến. **Không ghi mật khẩu, token, thông tin cá nhân hoặc toàn bộ nội dung nhạy cảm vào Logcat.** Xóa bớt log chẩn đoán dư thừa khi hoàn tất.

Nếu cần thu thập log từ Terminal thay cho cửa sổ Android Studio và đã có Android SDK Platform-Tools:

```bash
adb devices
adb logcat -b crash -v threadtime -d
```

`adb devices` giúp kiểm tra thiết bị; lệnh thứ hai in nội dung buffer `crash` theo định dạng gồm thời gian, PID/TID rồi kết thúc. Đọc đúng package/PID vì buffer có thể chứa crash của ứng dụng khác. Muốn xem thông điệp dẫn tới crash trong lúc tái hiện, chạy `adb logcat -v threadtime` (không có `-d`) và dừng bằng **Ctrl+C** sau khi thu thập đủ. Cửa sổ Logcat của Android Studio thường tiện hơn cho người mới nhờ liên kết trực tiếp đến mã nguồn.

## 9. Thực hành: xác định nguyên nhân từ Logcat

**Tình huống:** Một ứng dụng Compose hiển thị các công việc. Người học báo rằng sau khi bấm **Tiếp** hai lần, màn hình đóng. Danh sách hiện có hai phần tử. Trên thiết bị thử nghiệm, Logcat ghi:

```text
12-15 14:08:02.111  28731-28731  AndroidRuntime  E  FATAL EXCEPTION: main
12-15 14:08:02.111  28731-28731  AndroidRuntime  E  Process: com.example.firstapp, PID: 28731
12-15 14:08:02.111  28731-28731  AndroidRuntime  E  java.lang.IndexOutOfBoundsException: Index 2 out of bounds for length 2
12-15 14:08:02.111  28731-28731  AndroidRuntime  E      at com.example.firstapp.ui.TaskScreenKt.TaskScreen(TaskScreen.kt:41)
12-15 14:08:02.111  28731-28731  AndroidRuntime  E      at androidx.compose.runtime.ComposerImpl...
```

Trong `TaskScreen.kt`, dòng 41 đang đọc `tasks[selectedIndex]`. Nút Tiếp gọi `selectedIndex++`. Hãy tự trả lời trước khi xem gợi ý:

1. Bằng chứng nào cho thấy đây là crash của ứng dụng đang học, trên luồng nào?
2. Ngoại lệ chính xác là gì? Chỉ số và độ dài danh sách tại thời điểm lỗi là bao nhiêu?
3. Tệp và dòng nào cần mở đầu tiên? Vì sao không nên kết luận Compose là nguyên nhân chỉ từ frame cuối?
4. Đề xuất sửa mã để ngăn truy cập sai chỉ số và mô tả ít nhất ba thao tác xác minh.

### Tự đối chiếu sau khi làm

1. `FATAL EXCEPTION: main` chứng tỏ ngoại lệ chưa xử lý trên luồng chính; `Process: com.example.firstapp, PID: 28731` xác nhận đúng tiến trình.
2. `IndexOutOfBoundsException`: ứng dụng truy cập `index = 2` trong danh sách có `length = 2`, chỉ có chỉ số `0` và `1`.
3. Mở `TaskScreen.kt:41` vì đó là frame thuộc package của ứng dụng, kiểm tra dữ liệu `tasks` và trạng thái `selectedIndex`. Các frame `androidx.compose.runtime.*` mô tả quá trình framework gọi lại composable.
4. Có thể đổi cách đọc thành `tasks.getOrNull(selectedIndex)` với trạng thái rỗng phù hợp, đồng thời chặn tăng chỉ số khi `selectedIndex >= tasks.lastIndex`; kiểm tra (a) mở màn hình lần đầu, (b) nhấn đến phần tử cuối và nhấn tiếp, (c) danh sách rỗng hoặc thay đổi số phần tử nếu dữ liệu đến từ nguồn động.

## Ghi nhớ

Khi ứng dụng Android đột ngột đóng, hãy dùng chuỗi **tái hiện thao tác → lọc đúng ứng dụng → tìm `FATAL EXCEPTION` → đọc `Caused by` → mở frame thuộc mã Kotlin → sửa và chạy lại đúng kịch bản**. Không phải mọi dòng Error đều là nguyên nhân crash và không phải mọi lần ứng dụng biến mất đều tạo ra `FATAL EXCEPTION`. Một kết luận đáng tin cần khớp giữa log, thời điểm xảy ra, mã nguồn và kết quả kiểm tra sau khi sửa.

### Tài liệu tham khảo chính thức

- [Android Developers — View logs with Logcat](https://developer.android.com/studio/debug/logcat): mở cửa sổ Logcat, đọc log, bộ lọc và truy vấn như `is:crash`.
- [Android Developers — Analyze a stack trace](https://developer.android.com/studio/debug/stacktraces): ý nghĩa chuỗi lời gọi và liên kết tệp/dòng trong Android Studio.
- [Android Developers — Logcat command-line tool](https://developer.android.com/tools/logcat): buffer `crash`, cách dùng `adb logcat` và định dạng `threadtime`.
