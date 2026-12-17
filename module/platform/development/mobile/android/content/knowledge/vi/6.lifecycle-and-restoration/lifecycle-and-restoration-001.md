# Theo dõi vòng đời Activity khi chuyển nền và quay lại

## 1. Vì sao phải quan sát vòng đời Activity?

Trong ứng dụng Android, người dùng có thể đang làm bài học rồi nhấn **Home**, mở ứng dụng khác, khóa màn hình, nhận cuộc gọi hoặc quay lại từ màn hình đa nhiệm (Recents). Những thao tác này thay đổi **trạng thái vòng đời của Activity**, ảnh hưởng đến lúc giao diện có thể tương tác, khi nào nên đăng ký hoặc ngừng quan sát dữ liệu, và cách giữ trạng thái khi hệ thống tạo lại màn hình.

Ví dụ: người học mở màn hình tiến độ bằng **Jetpack Compose**, chọn một bài chưa hoàn thành, chuyển sang trình duyệt để đọc tài liệu, rồi quay lại. Yêu cầu mong đợi là màn hình hiển thị đúng bài đang chọn, dữ liệu từ **ViewModel/StateFlow** vẫn được quan sát phù hợp, tiến độ đã lưu trong **Room** không biến mất; nếu cần đồng bộ khi có mạng, **WorkManager** tiếp tục chịu trách nhiệm điều phối tác vụ. Để thiết kế được hành vi đó, trước hết phải biết Android gọi **onPause**, **onStop**, **onRestart**, **onStart**, **onResume** và đôi khi **onCreate** trong hoàn cảnh nào.

Bài này thuộc chương **Vòng đời và phục hồi** của module **ANDROID_APPLICATION_DEVELOPMENT**, tập trung vào ứng dụng Kotlin/Jetpack Compose và cách kiểm thử trên thiết bị.

**Sau bài học**, bạn có thể:

1. Phân biệt các trạng thái cơ bản **Created, Started, Resumed, Paused, Stopped, Destroyed** và các callback của Activity.
2. Dùng Android Studio **Logcat** theo dõi chuyển nền → quay lại, đọc chuỗi sự kiện cùng mã nhận diện instance.
3. Phân biệt **trở lại cùng Activity**, **tạo lại Activity do thay đổi cấu hình** và **tạo lại sau khi tiến trình bị hệ thống kết thúc**.
4. Chọn nơi lưu và quan sát state hợp lý với **rememberSaveable**, **ViewModel**, **SavedStateHandle**, **Room** và **WorkManager**.
5. Kiểm tra bằng những thao tác có thể tái hiện thay vì đoán vòng đời từ việc “app vẫn hiện trên màn hình”.

## 2. Các callback chính và ý nghĩa của chúng

Một **Activity** là thành phần Android có vòng đời do hệ thống quản lý. Hệ thống gọi các phương thức callback khi Activity thay đổi trạng thái. Trong trường hợp phổ biến, bạn sẽ gặp:

| Callback | Khi nào thường gặp? | Trách nhiệm gợi ý |
| --- | --- | --- |
| `onCreate(savedInstanceState)` | Activity instance mới được tạo | Khởi tạo thành phần, thiết lập UI với `setContent`, khôi phục state thích hợp |
| `onStart()` | Activity bước vào trạng thái **Started**, giao diện trở nên hiển thị | Chuẩn bị các tác vụ gắn với việc UI được nhìn thấy |
| `onResume()` | Activity vào trạng thái **Resumed** | Tiếp tục tác vụ cần trạng thái tương tác ở foreground |
| `onPause()` | Activity rời **Resumed** | Tạm dừng thao tác cần quyền tương tác ưu tiên; thực hiện công việc thật ngắn |
| `onStop()` | Activity không còn hiển thị, chuyển sang **Stopped** | Ngừng tác vụ gắn với UI hiển thị; bảo đảm dữ liệu cần tồn tại đã được xử lý phù hợp |
| `onRestart()` | Một Activity **đã Stopped** được đưa trở lại Started | Dấu hiệu Activity instance cũ đang quay lại sau khi dừng |
| `onDestroy()` | Activity bị hủy khi kết thúc hoặc tái tạo vì một số thay đổi cấu hình | Giải phóng tài nguyên thuộc instance; **không phải tín hiệu chắc chắn** trước khi tiến trình bị kill |

**Chú ý:** `onRestart()` không phải bước xuất hiện trước lần `onStart()` đầu tiên. `onDestroy()` cũng **không được đảm bảo** sẽ gọi khi hệ thống kết thúc cả tiến trình của ứng dụng.

AndroidX Lifecycle cung cấp các trạng thái `INITIALIZED`, `CREATED`, `STARTED`, `RESUMED` và `DESTROYED` cho `LifecycleOwner`. Các callback như `onPause()`, `onStop()` biểu thị **chuyển tiếp giữa các trạng thái**, không phải trạng thái lưu trữ có tên độc lập trong enum `Lifecycle.State`.

### Chu trình điển hình

~~~mermaid
flowchart TD
    A["Activity instance mới"] --> B["onCreate"]
    B --> C["onStart"]
    C --> D["onResume<br/>Tương tác chính"]
    D --> E["onPause"]
    E -->|"UI không còn hiển thị"| F["onStop"]
    E -->|"Quay lại khi chưa Stopped"| D
    F -->|"Quay lại cùng instance"| G["onRestart"]
    G --> C
    F -->|"Activity kết thúc / được tái tạo"| H["onDestroy nếu có callback"]
    E -->|"Kết thúc trong quá trình chuyển"| H
    H -->|"Hệ thống tạo Activity mới"| B
~~~

Sơ đồ minh họa **các đường đi thường gặp**, không phải cam kết thứ tự đầy đủ của mọi callback trong mọi tình huống. Chẳng hạn multi-window, picture-in-picture, quyền ưu tiên hiển thị và phiên bản Android có thể làm một Activity còn hiển thị dù không ở trạng thái tương tác chính.

### Trạng thái “được nhìn thấy” khác “đang tương tác”

- **Started**: Activity có thể được nhìn thấy, nhưng chưa chắc đang ở vị trí có thể nhận tương tác chính của người dùng.
- **Resumed**: Activity đang ở trạng thái sẵn sàng tương tác theo quy tắc lifecycle hiện hành. Trong chế độ nhiều cửa sổ trên Android hiện đại, có thể có nhiều Activity cùng ở trạng thái Resumed; không nên coi đây là một “khóa độc quyền” bảo đảm ứng dụng là thứ duy nhất thấy trên màn hình.
- **Stopped**: UI của Activity không còn được hiển thị; **Activity instance có thể vẫn còn trong bộ nhớ** và có thể được quay lại sau đó.
- **Destroyed**: instance đó đã kết thúc vòng đời; nếu sau này có màn hình tương ứng, có thể đó là instance mới.

Đừng nhầm **Activity**, **tiến trình (process)** và **task/back stack**. Activity có thể bị hủy và tạo lại trong **cùng tiến trình** khi xoay màn hình; ngược lại, hệ thống có thể kết thúc **cả tiến trình** khi ứng dụng ở nền và sau đó tạo một tiến trình mới để khôi phục task.

## 3. Khi nhấn Home và quay lại, điều gì thường xảy ra?

Tình huống đơn giản nhất: một Activity đang ở foreground và là màn hình duy nhất của app.

### Lần đầu mở ứng dụng

Chuỗi callback phổ biến:

~~~text
onCreate
onStart
onResume
~~~

`onCreate` thường gọi `setContent { ... }` để Compose xây dựng nội dung. Sau đó Activity trở nên hiển thị và chuyển sang trạng thái tương tác.

### Nhấn Home để chuyển ứng dụng xuống nền

Khi nhấn **Home**, Activity thông thường mất trạng thái Resumed và không còn hiển thị, nên chuỗi hay gặp là:

~~~text
onPause
onStop
~~~

**Không có `onDestroy` chỉ vì người dùng nhấn Home** trong kịch bản thông thường. Instance và tiến trình có thể được giữ lại để quay lại nhanh.

Đây là nguyên nhân không nên “dọn sạch tất cả dữ liệu” trong `onPause` hay `onStop`: người dùng có thể quay lại ngay. Ngừng việc quan sát UI hoặc tài nguyên cần dừng là hợp lý; xóa dữ liệu học tập người dùng đang nhập là không hợp lý.

### Quay lại từ biểu tượng ứng dụng hoặc Recents

Nếu **cùng Activity instance** còn tồn tại và đã ở trạng thái Stopped, chuỗi thường là:

~~~text
onRestart
onStart
onResume
~~~

Khi Activity chỉ tạm thời rời Resumed nhưng vẫn Started, nó có thể trở về bằng `onResume` mà không qua `onRestart`.

Nếu hệ thống đã kết thúc tiến trình khi ứng dụng ở nền, hoặc Activity đã bị hủy, lần quay lại có thể tạo **instance mới** với:

~~~text
onCreate
onStart
onResume
~~~

Khi đó, `onCreate` có thể nhận Bundle trạng thái đã được hệ thống lưu, nhưng **không phải mọi lần tạo mới đều có saved state**. Khôi phục đến đâu phụ thuộc cách ứng dụng lưu state và cách task được duy trì.

### Home khác Back

| Hành động | Điều thường xảy ra với Activity gốc | Điều cần nhớ |
| --- | --- | --- |
| **Home** | UI thường `onPause → onStop`; instance có thể giữ lại | Quay lại có thể `onRestart → onStart → onResume` |
| **Back ở màn hình gốc**, khi không có handler điều hướng khác | Có thể kết thúc Activity và đi tới `onDestroy` sau các callback dừng | Không mặc định xem đây là tình huống khôi phục state giống Home |
| **Back từ màn hình con trong cùng Activity** | Có thể chỉ thay đổi điểm đến trong Navigation Compose | Activity **có thể không đổi vòng đời** |
| **Mở Activity khác toàn màn hình** | Activity trước thường `onPause → onStop` | Quay về có thể dùng instance cũ |
| **Cửa sổ/overlay che một phần** | Activity có thể chỉ `onPause`, vẫn Started/visible | Không mặc định `onStop` nếu UI vẫn được nhìn thấy |
| **Xoay thiết bị** với cấu hình mặc định | Activity cũ có thể bị hủy và Activity mới tạo | Là thay đổi cấu hình, không đồng nghĩa process death |

Các hành vi của **Back** còn phụ thuộc phiên bản Android, back navigation, thiết kế task và callback được ứng dụng đăng ký. Vì vậy hãy **đọc Logcat trên cấu hình thật** thay vì học thuộc một chuỗi callback như quy luật tuyệt đối.

## 4. Tạo Activity theo dõi vòng đời bằng Kotlin và Compose

Ví dụ dưới đây có thể đặt trong **`MainActivity.kt`** của dự án đã bật Jetpack Compose và có Material 3. Hãy giữ package phù hợp với project và Activity launcher đã khai báo trong Manifest.

Mỗi callback ghi một dòng `Log.d` với **tag `ActivityTrace`**, tên callback và **mã nhận diện Activity instance**. Mã này lấy từ identity hash của đối tượng, chỉ phục vụ so sánh trong lần chạy thử; nó **không phải ID ổn định toàn hệ thống và không bảo đảm duy nhất**.

~~~kotlin
package com.example.learning

import android.os.Bundle
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

class MainActivity : ComponentActivity() {

    private val instanceId =
        Integer.toHexString(System.identityHashCode(this))

    private fun trace(callback: String) {
        Log.d(
            "ActivityTrace",
            "instance=" + instanceId +
                " callback=" + callback +
                " finishing=" + isFinishing +
                " changingConfig=" + isChangingConfigurations
        )
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        trace("onCreate savedStatePresent=" + (savedInstanceState != null))
        setContent {
            LifecycleDemoScreen()
        }
    }

    override fun onStart() {
        super.onStart()
        trace("onStart")
    }

    override fun onResume() {
        super.onResume()
        trace("onResume")
    }

    override fun onPause() {
        trace("onPause")
        super.onPause()
    }

    override fun onStop() {
        trace("onStop")
        super.onStop()
    }

    override fun onRestart() {
        super.onRestart()
        trace("onRestart")
    }

    override fun onSaveInstanceState(outState: Bundle) {
        trace("onSaveInstanceState")
        super.onSaveInstanceState(outState)
    }

    override fun onDestroy() {
        trace("onDestroy")
        super.onDestroy()
    }
}

@Composable
private fun LifecycleDemoScreen() {
    var tapCount by rememberSaveable { mutableIntStateOf(0) }

    Column(modifier = Modifier.padding(16.dp)) {
        Text(text = "Số lần nhấn: " + tapCount)

        Button(onClick = { tapCount++ }) {
            Text("Tăng bộ đếm")
        }

        Text("Nhấn Home rồi quay lại để quan sát Logcat.")
    }
}
~~~

Giải thích những chi tiết quan trọng:

- `setContent` thiết lập giao diện Compose trong `onCreate`; không gọi lại `setContent` trong mỗi `onResume` chỉ để “vẽ lại”.
- `instanceId` cho phép nhận biết các callback đang thuộc **cùng instance** hay có instance mới.
- `finishing` phản ánh Activity đang kết thúc chủ động; `changingConfig` cho biết Activity có đang bị hủy do thay đổi cấu hình hay không ở thời điểm truy vấn. Hai cờ này **không đủ để chứng minh mọi nguyên nhân process death**.
- `rememberSaveable` giữ bộ đếm qua recomposition và những lần tái tạo có state được hệ thống lưu; nó **không phải kho lưu dữ liệu bền vững**.
- `onSaveInstanceState` được ghi riêng để quan sát nhưng **không phải callback đảm bảo luôn xuất hiện trước `onStop`** trên mọi phiên bản Android. Không phụ thuộc vào thứ tự tương đối này khi viết logic.

Nếu dự án của bạn dùng theme riêng, có thể bọc `LifecycleDemoScreen()` trong theme Compose của ứng dụng. Điều đó không thay đổi ý nghĩa của vòng đời.

### Một mẫu Logcat minh họa

Khi mở ứng dụng, nhấn Home rồi quay lại, có thể thấy:

~~~text
D/ActivityTrace: instance=7a31 callback=onCreate savedStatePresent=false ...
D/ActivityTrace: instance=7a31 callback=onStart ...
D/ActivityTrace: instance=7a31 callback=onResume ...
D/ActivityTrace: instance=7a31 callback=onPause ...
D/ActivityTrace: instance=7a31 callback=onStop ...
D/ActivityTrace: instance=7a31 callback=onRestart ...
D/ActivityTrace: instance=7a31 callback=onStart ...
D/ActivityTrace: instance=7a31 callback=onResume ...
~~~

Đây là **mẫu minh họa**. Log thực tế còn có `onSaveInstanceState` trong những thời điểm Android cần lưu state; thứ tự tương đối của callback này có thể khác. Mã `instance`, thông tin cờ và đường quay lại cũng phụ thuộc thiết bị.

Điểm cần quan sát: khi trở lại **cùng instance**, chuỗi vẫn dùng mã **`7a31`**, không có một `onCreate` mới.

## 5. Thực hành trên Logcat: từng bước tái hiện

### Chuẩn bị

1. Mở Android Studio, dùng một ứng dụng Kotlin/Compose chạy được.
2. Thêm mã ở mục 4 vào màn hình/Activity launcher phù hợp, Sync Gradle và build để kiểm tra cú pháp.
3. Chạy ứng dụng trên emulator hoặc thiết bị thật.
4. Mở **View → Tool Windows → Logcat** (vị trí menu có thể khác theo phiên bản Android Studio).
5. Chọn **đúng thiết bị và tiến trình ứng dụng**; lọc theo tag `ActivityTrace`. Nếu Logcat hỗ trợ cú pháp lọc có cấu trúc, có thể thử **`tag:ActivityTrace`**.

Không cần chỉnh sửa Gradle ngoài việc dự án có các dependency Compose tương ứng. Tên package trong ví dụ là mẫu; hãy thay bằng package thực tế trước khi build.

### Thí nghiệm A — Mở ứng dụng lần đầu

Đóng app trước đó nếu cần, rồi khởi động lại Activity từ launcher. Ghi thứ tự thông thường: **onCreate → onStart → onResume**. Nhấn nút **Tăng bộ đếm** hai lần; màn hình hiện **2**.

**Cần ghi:** mã `instance`, `savedStatePresent` và số đếm hiển thị.

### Thí nghiệm B — Home → quay lại

1. Nhấn **Home** để app xuống nền.
2. Trong Logcat, quan sát **onPause** và thường là **onStop**.
3. Mở app từ **Recents** hoặc biểu tượng launcher.
4. Quan sát **onRestart → onStart → onResume** nếu Activity trước đó đã Stopped và vẫn là instance cũ.
5. Kiểm tra bộ đếm vẫn hiển thị **2**.

**Cần trả lời:** Có `onCreate` mới không? Mã instance có đổi không? Đã có `onStop` hay chỉ `onPause`? Nếu khác mẫu, hãy ghi lại bối cảnh thực tế.

### Thí nghiệm C — Che một phần hoặc chuyển focus ngắn

Mở một thành phần khác làm Activity mất tương tác nhưng có thể vẫn còn hiển thị, chẳng hạn cửa sổ nổi thích hợp hoặc môi trường multi-window. Quan sát khả năng có `onPause` mà **chưa có `onStop`**, rồi `onResume` khi quay lại.

**Không bắt buộc mọi overlay đều dẫn tới cùng callback.** Một dialog Compose xuất hiện **bên trong cùng Activity** có thể không đổi Activity lifecycle; popup/Activity từ hệ thống và hành vi multi-window lại có thể khác nhau. Mục tiêu là nhận ra **mất Resumed khác với trở thành Stopped**.

### Thí nghiệm D — Xoay màn hình

Nếu Activity không tự xử lý riêng cấu hình orientation và thiết bị cho phép xoay, thay đổi chiều màn hình thường dẫn tới **hủy Activity cũ → tạo Activity mới**. Quan sát:

- `onSaveInstanceState` có thể được gọi để lưu trạng thái UI.
- `onDestroy` của instance cũ, thường với `changingConfig=true`.
- `onCreate` của instance mới, `savedStatePresent` có thể là `true`.
- Bộ đếm dùng `rememberSaveable` thường vẫn là **2** sau khi tái tạo.

Nếu không thấy Activity tái tạo, xem có khóa xoay, cấu hình `configChanges`, hỗ trợ kích thước màn hình hoặc điều kiện thiết bị khác hay không. Đây là **kịch bản đối chiếu**, không phải nội dung trọng tâm Home → quay lại.

### Thí nghiệm E — Kiểm tra trường hợp Activity tạo mới sau khi xuống nền

Một tiến trình trong nền **có thể bị hệ thống kết thúc để thu hồi tài nguyên**. Khi người dùng quay lại task, Android có thể khởi tạo Activity mới; trong trường hợp hệ thống giữ state hợp lệ, UI có thể phục hồi từ Bundle.

Bạn có thể thử với emulator và ADB:

~~~powershell
adb shell input keyevent KEYCODE_HOME
adb shell am kill com.example.learning
~~~

Thay `com.example.learning` bằng **application ID thực sự của bản đã cài**, kể cả hậu tố `.debug` nếu có. Lệnh `am kill` yêu cầu hệ thống kết thúc các process nền của package **khi điều kiện cho phép**, nên không phải lúc nào cũng bảo đảm giết được tiến trình. Kiểm tra Logcat hoặc tiến trình trước khi kết luận đã mô phỏng thành công.

Khi mở lại ứng dụng, xem có **onCreate mới** và giá trị `savedStatePresent` hay không. `onDestroy` của instance cũ **không được bảo đảm** trong trường hợp kết thúc tiến trình.

**Không dùng `adb shell am force-stop` như phép thử tương đương process death do hệ thống**: force-stop áp dụng chính sách khác với việc Android tự thu hồi tiến trình, có thể xóa trạng thái task và ảnh hưởng tới hành vi khôi phục. Tùy chọn Developer **Don't keep activities** hữu ích để thử việc **Activity bị hủy khi rời màn hình**, nhưng cũng **không tương đương hoàn toàn** với toàn bộ tiến trình bị hệ thống kết thúc.

### Mẫu phiếu ghi kết quả

| Kịch bản | Callback quan sát | Instance cũ hay mới? | Bộ đếm còn 2? | Giải thích |
| --- | --- | --- | --- | --- |
| Lần đầu mở | ... | ... | ... | ... |
| Home | ... | ... | ... | ... |
| Quay lại từ Home | ... | ... | ... | ... |
| Mất focus ngắn | ... | ... | ... | ... |
| Xoay màn hình | ... | ... | ... | ... |
| Tiến trình nền bị kết thúc, sau đó mở lại | ... | ... | ... | ... |

Ghi thông tin thiết bị, phiên bản Android, build variant và thao tác chính xác. Không xóa log trước khi đã ghi đủ bằng chứng.

## 6. Vì sao dữ liệu có thể còn hoặc mất sau khi quay lại?

Một người học thường hỏi: “Tôi vừa nhấn Home và quay lại, dữ liệu vẫn còn; vậy app đã lưu dữ liệu đúng chưa?”. Câu trả lời là **chưa đủ bằng chứng**.

Khi Activity bị Stopped, tiến trình có thể vẫn nằm trong bộ nhớ, cùng `remember`, `ViewModel` và những đối tượng đang sống. Khi app trở lại **cùng Activity instance**, giao diện có thể còn nguyên dù chưa lưu dữ liệu bền vững. Nếu hệ thống kill process hoặc app bị kết thúc, những đối tượng bộ nhớ đó không còn.

Phân biệt các lớp state:

| Cơ chế | Sau recomposition | Sau Home rồi quay lại cùng Activity | Sau đổi cấu hình | Sau process death do hệ thống |
| --- | --- | --- | --- | --- |
| `remember` | Giữ khi còn cùng vị trí trong composition | Thường giữ nếu composition vẫn tồn tại | Thường mất khi Activity/composition tạo lại | Mất |
| `rememberSaveable` | Giữ | Thường giữ | Có thể phục hồi nếu giá trị saveable và có saved state | Có thể phục hồi nếu hệ thống lưu và cung cấp saved state |
| `ViewModel` | Giữ qua vòng đời UI thích hợp | Thường giữ | Giữ qua thay đổi cấu hình theo cơ chế ViewModel | Tạo ViewModel mới; state chỉ trong bộ nhớ bị mất |
| `SavedStateHandle` | Không phụ thuộc recomposition | Thường giữ | Có thể phục hồi giá trị được lưu | Có thể phục hồi với saved state hợp lệ |
| Room / DataStore | Giữ bền vững khi ghi thành công | Giữ | Giữ | Giữ, trừ các tình huống như xóa dữ liệu hoặc uninstall |
| WorkManager | Không phải nơi giữ UI state | Tiếp tục quản lý công việc đã được enqueue phù hợp | Không phụ thuộc Activity instance | Công việc bền vững được hệ thống điều phối lại theo chính sách và ràng buộc |

Các ô **có thể phục hồi** có điều kiện: không áp dụng cho việc người dùng chủ động xóa dữ liệu, uninstall, force-stop với hành vi task khác, hay một trạng thái chưa từng được ghi thành công. Saved state phù hợp với **dữ liệu UI nhỏ, có thể tuần tự hóa và không nhạy cảm**; nó không thay thế cơ sở dữ liệu.

### `remember` so với `rememberSaveable`

~~~kotlin
@Composable
fun CounterExample() {
    var temporary by remember { mutableIntStateOf(0) }
    var restorable by rememberSaveable { mutableIntStateOf(0) }

    Column {
        Text("Temporary = " + temporary)
        Text("Restorable = " + restorable)
        Button(onClick = {
            temporary += 1
            restorable += 1
        }) {
            Text("Tăng")
        }
    }
}
~~~

Với xoay màn hình theo cơ chế tái tạo Activity mặc định, `temporary` có thể quay về 0, trong khi `restorable` thường được phục hồi từ trạng thái đã lưu. **Nhấn Home rồi quay lại cùng Activity không tạo ra phép thử đủ mạnh** để chứng minh `rememberSaveable` hoạt động, vì `remember` cũng có thể vẫn còn.

### Saved state không phải dữ liệu nghiệp vụ bền vững

`onSaveInstanceState(outState)` lưu một số state UI để hệ thống khôi phục khi Activity cần tạo lại. Android/Compose tự quản lý một phần state nếu dùng các cơ chế phù hợp; bạn có thể thêm dữ liệu nhỏ khi cần. Không nên nhồi ảnh, danh sách dữ liệu lớn hoặc thông tin nhạy cảm vào Bundle. Với tiến độ học đã ghi vào Room, **Room** mới là nguồn dữ liệu bền vững.

Đặc biệt, `onSaveInstanceState` **không được bảo đảm gọi khi người dùng chủ động kết thúc Activity**, như thao tác Back được xử lý theo hướng finish, và không phải điểm hẹn duy nhất cho việc ghi dữ liệu quan trọng.

## 7. ViewModel và Flow nên phản ứng với lifecycle như thế nào?

Khi Activity hoặc màn hình Compose nhận trạng thái từ `StateFlow`, mục tiêu là UI chỉ **thu thập dữ liệu khi vòng đời phù hợp**, tránh lãng phí tài nguyên và thao tác UI khi không cần thiết.

Ví dụ ViewModel lưu một số nguyên trong bộ nhớ:

~~~kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.update

class ProgressViewModel : ViewModel() {
    private val _completed = MutableStateFlow(0)
    val completed = _completed.asStateFlow()

    fun completeOne() {
        _completed.update { it + 1 }
    }
}
~~~

Trong Compose, nếu dự án có các dependency AndroidX Lifecycle Compose và ViewModel Compose phù hợp:

~~~kotlin
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle
import androidx.lifecycle.viewmodel.compose.viewModel

@Composable
fun ProgressScreen(vm: ProgressViewModel = viewModel()) {
    val completed by vm.completed.collectAsStateWithLifecycle()

    Text("Đã hoàn thành: " + completed)
    Button(onClick = vm::completeOne) {
        Text("Hoàn thành một bài")
    }
}
~~~

`collectAsStateWithLifecycle()` mặc định thu thập khi lifecycle đạt ít nhất trạng thái **STARTED** (với cách gọi thường dùng), tạm ngừng thu thập khi dưới ngưỡng và tiếp tục khi thích hợp. Vì vậy, khi Activity ở **Stopped**, UI không cần tiếp tục thu thập mọi giá trị Flow; khi quay lại Started, giá trị mới nhất của `StateFlow` có thể được hiển thị.

Lưu ý: `collectAsStateWithLifecycle` **không tự hủy việc sản xuất dữ liệu ở mọi tầng**. Tác vụ trong repository, Room hoặc WorkManager có vòng đời và cơ chế điều phối riêng.

### Thu thập Flow từ Activity/Fragment

Với View-based UI hoặc khi viết collector ở phạm vi `LifecycleOwner`, có thể dùng:

~~~kotlin
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.completed.collect { value ->
            // Chỉ cập nhật UI khi lifecycle ít nhất STARTED.
        }
    }
}
~~~

Đoạn trên là **phần minh họa** cần được đặt vào Activity/Fragment có `lifecycleScope`, `viewModel` cùng các import Lifecycle, coroutine phù hợp. `repeatOnLifecycle` chạy lại block khi vòng đời đạt ngưỡng, và hủy block thu thập khi xuống dưới ngưỡng. Điều này hợp lý cho các luồng dữ liệu liên quan trực tiếp tới UI.

**Không nên** tạo collector mới ở mọi lần `onResume` mà không quản lý và hủy subscription. Cách đó dễ gây trùng collector hoặc công việc nền lặp lại sau mỗi lần Home → quay lại.

### ViewModel không phải bộ nhớ bất tử

Một `ViewModel` thường được giữ lại khi Activity tái tạo do thay đổi cấu hình, nhưng **không sống sót qua process death**. Nếu state quan trọng gồm `lessonId` đang mở hoặc bộ lọc đang chọn, có thể dùng `SavedStateHandle` cho giá trị nhỏ cần khôi phục; dữ liệu tiến độ hoàn thành thật sự cần đọc lại từ Room/repository.

## 8. Compose có vòng đời riêng: không đồng nhất với Activity

Trong một Activity có thể có nhiều `@Composable` xuất hiện và biến mất trong khi bản thân Activity **vẫn Resumed**. Khi điều hướng trong Compose Navigation, một composable có thể rời composition mà `MainActivity.onPause()` **không được gọi**.

Cần phân biệt:

1. **Activity lifecycle**: hệ thống kiểm soát vòng đời của Activity; xem bằng `onStart/onResume/onStop`.
2. **Lifecycle của Navigation entry**: từng điểm đến điều hướng có thể có `LifecycleOwner` và `ViewModelStoreOwner` riêng.
3. **Compose composition**: một composable có thể được thêm/xóa khỏi cây UI; hiệu ứng Compose cần được dọn theo composition.
4. **Coroutine/Flow collection**: nên điều phối theo lifecycle của owner thích hợp.

Ví dụ một effect gắn với composition:

~~~kotlin
@Composable
fun ObservationScreen() {
    androidx.compose.runtime.DisposableEffect(Unit) {
        android.util.Log.d("ComposeTrace", "Vào composition")

        onDispose {
            android.util.Log.d("ComposeTrace", "Rời composition")
        }
    }

    Text("Quan sát Compose")
}
~~~

`DisposableEffect` chạy và dọn theo **composition/key**, **không tương đương `Activity.onPause()` và `onResume()`**. Nhấn Home thường không làm composable biến mất ngay khỏi composition, nên bạn không thể dựa vào `onDispose` để biết ứng dụng vừa xuống nền.

Nếu cần quan sát LifecycleOwner trong Compose, dùng **`LocalLifecycleOwner`**, `LifecycleEventObserver` hoặc API `LifecycleStartEffect`/`LifecycleResumeEffect` phù hợp phiên bản AndroidX Lifecycle được dự án sử dụng. Khi đăng ký observer thủ công, hãy hủy đăng ký đúng lúc để tránh giữ tham chiếu tới UI đã không còn.

## 9. Trường hợp thực tế: Room, đồng bộ offline và WorkManager

Xét luồng sử dụng ứng dụng học Android:

~~~mermaid
flowchart LR
    A["Người học chọn<br/>Hoàn thành"] --> B["ViewModel cập nhật<br/>trạng thái UI"]
    B --> C["Repository ghi<br/>Room"]
    C --> D["WorkManager đặt<br/>yêu cầu đồng bộ"]
    D --> E["Đợi ràng buộc<br/>có mạng"]
    E --> F["Worker gửi dữ liệu<br/>và xử lý kết quả"]
    C --> G["Room Flow phát dữ liệu<br/>cho UI khi STARTED"]
~~~

Khi người dùng nhấn Home sau thao tác “Hoàn thành”:

- **UI** có thể ngừng thu thập Flow khi Activity xuống dưới STARTED và tiếp tục khi quay lại.
- **ViewModel** có thể vẫn sống trong tiến trình, nhưng không nên là nguồn duy nhất lưu tiến độ đã hoàn thành.
- **Room** chứa dữ liệu đã ghi thành công, nên sau Activity recreation hoặc process death ứng dụng có thể đọc lại.
- **WorkManager** phù hợp với công việc đồng bộ **bền vững và có thể trì hoãn**, ví dụ chờ kết nối mạng rồi gửi dữ liệu. Nó không bảo đảm chạy ngay lập tức hoặc đúng phút nhất định.
- Nếu yêu cầu đồng bộ có thể được enqueue nhiều lần, cần xem xét **unique work**, tính **idempotent** khi gửi dữ liệu, retry và xử lý xung đột phía server.

Không coi `onStop()` là “điểm duy nhất để bắt đầu đồng bộ”. Nếu người học hoàn thành bài, nghiệp vụ có thể ghi và enqueue công việc ngay tại thời điểm đó; hệ thống nền sẽ thực thi khi điều kiện phù hợp. Với công việc không cần bền vững và chỉ phục vụ UI, cancellation theo lifecycle lại có thể đúng hơn.

### Tại sao không chạy việc nặng trong `onPause()`?

`onPause()` cần hoàn thành nhanh để hệ thống chuyển đổi giao diện mượt. Nếu bạn thực hiện truy vấn Room đồng bộ rất lâu, tải mạng hoặc tính toán nặng trên main thread trong callback này, ứng dụng có thể giật hoặc gây **ANR**. Dùng coroutine, repository, WorkManager và cơ chế hủy đúng vòng đời cho công việc thích hợp.

**Cần phân biệt:** `lifecycleScope` của Activity không tự hủy toàn bộ coroutine lúc `onStop`; phạm vi đó thường bị hủy khi lifecycle **DESTROYED**. Nếu một công việc chỉ nên hoạt động khi UI **STARTED**, hãy dùng cơ chế `repeatOnLifecycle` thay vì tin rằng mọi coroutine đã dừng lúc Home.

## 10. Những sai lầm thường gặp

| Nhận định sai | Giải thích đúng |
| --- | --- |
| “Nhấn Home luôn gọi `onDestroy()`.” | Thông thường chỉ qua `onPause` và `onStop`; instance có thể còn để quay lại. |
| “Quay lại luôn bắt đầu bằng `onCreate()`.” | Nếu instance còn tồn tại sau `onStop`, đường phổ biến là `onRestart → onStart → onResume`. |
| “Nếu có `onPause` thì giao diện đã hoàn toàn biến mất.” | Activity có thể chỉ tạm mất trạng thái Resumed nhưng vẫn Started/visible. |
| “`onDestroy()` sẽ luôn chạy trước khi tiến trình bị hệ thống kill.” | Không được bảo đảm; không dựa vào callback này để lưu dữ liệu sống còn. |
| “Xoay màn hình giống hệt process death.” | Xoay có thể tái tạo Activity trong **cùng process**; ViewModel thường sống qua đổi cấu hình, nhưng không sống qua process death. |
| “`remember` giữ dữ liệu sau mọi lần Activity tạo lại.” | `remember` giữ state trong composition hiện tại, thường mất khi composition mới được dựng lại. |
| “`rememberSaveable` thay cho Room.” | Saved state dành cho dữ liệu UI nhỏ; dữ liệu nghiệp vụ bền vững cần persistence phù hợp. |
| “Nếu dữ liệu vẫn còn sau Home, chắc chắn đã lưu vào đĩa.” | Dữ liệu có thể chỉ còn trong bộ nhớ của Activity/ViewModel. |
| “Mỗi lần `onResume` nên tạo một Flow collector mới.” | Dễ trùng collector; nên thu thập có quản lý theo lifecycle. |
| “`onDispose` trong Compose nghĩa là Activity vừa `onStop`.” | Composition và Activity lifecycle là hai khái niệm khác nhau. |
| “Không có Internet thì WorkManager phải chạy ngay khi app foreground.” | Worker chạy theo ràng buộc và chính sách scheduler; có thể được trì hoãn. |
| “Force-stop là cách mô phỏng chuẩn mọi kiểu process death.” | Force-stop có hành vi task và lưu trạng thái khác với hệ thống tự kill process nền. |

## 11. Bài tập tự kiểm tra

### Đề bài

Bạn xây dựng màn hình **Chi tiết bài học** có bộ đếm số lần người học nhấn “Đã hiểu” và một nút lưu tiến độ. Màn hình dùng Jetpack Compose và một ViewModel; dữ liệu tiến độ cuối cùng được lưu trong Room.

Hãy phân tích **từng tình huống độc lập**:

1. Ứng dụng mở lần đầu. Ba callback Activity nào thường xuất hiện theo thứ tự?
2. Người dùng nhấn Home, sau đó trở lại ngay khi instance cũ vẫn còn. Những callback nào thường xuất hiện lúc ra nền và quay lại?
3. Một cửa sổ khác che một phần Activity nhưng Activity vẫn nhìn thấy được. `onPause()` có bắt buộc kéo theo `onStop()` không?
4. Người dùng xoay màn hình và Android tạo lại Activity. `remember`, `rememberSaveable`, ViewModel có cùng hành vi không?
5. Hệ thống kết thúc tiến trình khi app ở nền; người dùng mở lại task. Có thể dựa vào `onDestroy()` của instance trước để gửi tiến độ lên server không?
6. Người học đã lưu tiến độ vào Room. Sau process death, nguồn dữ liệu chính để phục hồi tiến độ đã lưu là gì?
7. Một `StateFlow` cấp dữ liệu UI cần tránh thu thập khi Activity ở Stopped. Nên dùng API nào trong Compose?
8. Một yêu cầu đồng bộ cần chạy khi có mạng kể cả người dùng rời app. Nên gắn hoàn toàn vào `onResume()` hay dùng cơ chế khác?
9. Ở màn hình gốc, người dùng nhấn Back và Activity thực sự kết thúc. Có được coi `onSaveInstanceState()` là nơi bảo đảm lưu dữ liệu nghiệp vụ trước lúc kết thúc không?

**Thực hành ngắn:** chạy mã `MainActivity` ở mục 4, ghi lại một chuỗi Logcat cho Home → quay lại và một chuỗi cho xoay màn hình. Với mỗi chuỗi, chú thích rõ callback, instance ID, giá trị bộ đếm và Android version.

### Tự đối chiếu

1. Thông thường **`onCreate → onStart → onResume`**.
2. Ra nền thường **`onPause → onStop`**; quay lại cùng Activity đã Stopped thường **`onRestart → onStart → onResume`**.
3. **Không.** Activity có thể chỉ rời Resumed mà còn hiển thị ở Started; phụ thuộc tình huống.
4. **Không.** `remember` thường mất khi composition mới được tạo; `rememberSaveable` có thể phục hồi state hợp lệ; ViewModel thường được giữ qua thay đổi cấu hình.
5. **Không.** `onDestroy` không được bảo đảm khi tiến trình bị hệ thống kill; cần lưu nghiệp vụ và giao công việc đồng bộ qua cơ chế phù hợp từ trước.
6. **Room/repository** là nguồn dữ liệu bền vững nếu quá trình ghi đã thành công.
7. **`collectAsStateWithLifecycle()`** phù hợp với Compose và `StateFlow`, hoặc `repeatOnLifecycle(STARTED)` ở lớp LifecycleOwner khi cần thu thập trực tiếp.
8. Dùng **WorkManager** với ràng buộc mạng và chính sách retry/unique work nếu là công việc nền bền vững, có thể trì hoãn.
9. **Không.** `onSaveInstanceState` không được đảm bảo trên đường finish; hãy lưu tiến độ vào persistence khi nghiệp vụ thay đổi, không đợi tới lúc rời màn hình.

## 12. Tóm tắt và tài liệu tham khảo

Sơ đồ nhớ nhanh cho một Activity được giữ nguyên khi người dùng nhấn Home rồi quay lại:

~~~text
Mở lần đầu:    onCreate → onStart → onResume
Nhấn Home:     onPause → onStop          (thường gặp)
Quay lại:      onRestart → onStart → onResume
~~~

Nếu thấy **`onCreate` mới**, hãy kiểm tra Activity có bị tái tạo do cấu hình, điều hướng, kết thúc hay process death. Nếu không thấy `onDestroy`, **không thể suy ra** tiến trình chưa bao giờ bị hệ thống kết thúc. Theo dõi log cùng ID instance, sự kiện và thao tác để hiểu nguyên nhân.

Khi triển khai kiến trúc ứng dụng học tập:

- Dùng **Lifecycle-aware collection** để UI nhận Flow ở thời điểm phù hợp.
- Dùng **rememberSaveable/SavedStateHandle** cho state UI nhỏ cần phục hồi.
- Dùng **Room** làm nguồn lưu tiến độ bền vững và **WorkManager** cho đồng bộ nền có thể trì hoãn.
- Kiểm thử trên thiết bị với cả chuyển nền/quay lại, xoay màn hình và tình huống hệ thống khôi phục tiến trình.

Nguồn Android Developers chính thức:

1. [The activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle) — callback, thay đổi trạng thái và bảo toàn tài nguyên.
2. [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states) — ViewModel, saved state và dữ liệu lưu bền vững.
3. [State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — `remember` và `rememberSaveable`.
4. [Lifecycle-aware state collection with Compose](https://developer.android.com/develop/ui/compose/state#other-supported-types-of-state) — thu thập Flow/LiveData theo lifecycle.
5. [Lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/lifecycle) — `LifecycleOwner`, `repeatOnLifecycle` và quản lý observer.
6. [Guide to app architecture](https://developer.android.com/topic/architecture) — ranh giới giữa UI, ViewModel, repository và data layer.
7. [WorkManager: Define work requests](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/define-work) — tạo công việc nền có ràng buộc.

*Lưu ý:* log callback thực tế có thể khác theo phiên bản Android, cấu hình multi-window, loại điều hướng, nhà sản xuất và trạng thái task. Luôn dùng kết quả trên môi trường kiểm thử làm bằng chứng cho tình huống cụ thể.
