# Kiểm tra hành vi khi vuốt ứng dụng khỏi màn hình gần đây

> **Chương:** Vòng đời và phục hồi  
> **Bối cảnh:** Ứng dụng Android dùng Kotlin và Jetpack Compose có màn hình sổ tay, ViewModel và dữ liệu cần tồn tại lâu dài. Khi người dùng vuốt thẻ ứng dụng khỏi màn hình **Gần đây (Recents/Overview)**, ứng dụng phải bảo toàn những ghi chú đã lưu và khôi phục trạng thái phù hợp khi mở lại. Bài này hướng dẫn quan sát vòng đời, thiết kế thử nghiệm có thể lặp lại và diễn giải kết quả chính xác.

## 1. Mục tiêu học tập

Sau khi hoàn thành, bạn có thể:

- Phân biệt **đưa ứng dụng xuống nền**, **loại tác vụ khỏi Recents**, **hệ thống kết thúc tiến trình** và **Force stop**.
- Theo dõi các callback **onCreate**, **onStart**, **onResume**, **onPause**, **onStop**, **onSaveInstanceState** và **onDestroy** bằng Logcat.
- Kiểm tra riêng dữ liệu đang nhập trong Compose, trạng thái của ViewModel và dữ liệu đã lưu bền vững.
- Xây dựng một phép thử thực tế: nhập ghi chú, chờ thông báo lưu thành công, vuốt khỏi Recents, mở lại và đối chiếu kết quả.
- Giải thích vì sao không thể dựa vào **onDestroy()** để lưu dữ liệu quan trọng, và khi nào nên dùng **Room**, **SavedStateHandle** hoặc **WorkManager**.

**Điều kiện hoàn thành:** bạn có bằng chứng quan sát được từ Logcat và giao diện, xác định dữ liệu nào được giữ, dữ liệu nào không được bảo đảm, và không kết luận quá mức từ một lần chạy trên một thiết bị.

## 2. Hiểu chính xác thao tác “vuốt khỏi màn hình gần đây”

Android có khái niệm **task** (*tác vụ*) gồm một ngăn xếp các Activity liên quan. Màn hình Recents chủ yếu hiển thị các task để người dùng có thể quay lại. Khi vuốt thẻ tương ứng, người dùng yêu cầu loại task đó khỏi danh sách gần đây. Đây là một **hành động với task**, không phải một giao thức cam kết rằng mọi callback vòng đời đều sẽ chạy hoặc tiến trình ứng dụng sẽ bị kết thúc theo một thứ tự cố định.

| Hành động | Điều có thể quan sát | Điều không nên suy ra |
| --- | --- | --- |
| Nhấn **Home** hoặc chuyển sang ứng dụng khác | Activity thường chuyển qua **onPause** rồi **onStop** nếu không còn hiển thị. Task vẫn có thể ở Recents. | Không có nghĩa tiến trình đã chết hoặc dữ liệu trong RAM chắc chắn còn mãi. |
| Mở Recents rồi **vuốt thẻ ứng dụng ra** | Task bị loại khỏi Recents. Activity liên quan có thể bị hủy và tiến trình có thể còn hoặc bị hệ thống kết thúc. | Không đồng nghĩa với **Force stop**; không được giả định chắc chắn có **onDestroy** hay **onSaveInstanceState**. |
| Hệ thống kết thúc tiến trình khi cần tài nguyên | Tiến trình và bộ nhớ của nó mất; lần khôi phục sau có thể tạo một tiến trình mới. | Hệ thống không bắt buộc gọi **onDestroy()** trước khi giết tiến trình. |
| Chọn **Force stop** trong phần cài đặt ứng dụng | Hệ thống đưa ứng dụng vào trạng thái bị dừng cưỡng bức, ảnh hưởng cả việc tự chạy nền cho đến khi người dùng mở lại hoặc một điều kiện được hệ thống cho phép. | Không dùng nó làm cách mô phỏng tương đương thao tác vuốt trong Recents. |
| Chọn **Clear storage/Clear data** | Dữ liệu nội bộ của ứng dụng, như Room, DataStore và file riêng, thường bị xóa. | Đây không phải một phép thử đơn thuần của lifecycle; dữ liệu đã bị xóa có chủ đích. |

**Lưu ý thiết bị:** Cách xử lý Recents có thể khác theo phiên bản Android, trình khởi chạy (*launcher*), cấu hình thiết bị và chính sách của nhà sản xuất. Nếu ứng dụng có foreground service hoặc chức năng đặc biệt, sự tồn tại của service và tiến trình cũng không nhất thiết trùng với sự tồn tại của task giao diện.

### Task, Activity và process không phải một đối tượng

~~~text
Màn hình Gần đây (Recents)
       │ người dùng vuốt một thẻ
       ▼
Task của ứng dụng bị loại
       │
       ├── Các Activity của task không còn được dùng để quay lại
       │
       ├── Process có thể tiếp tục tồn tại hoặc bị kết thúc
       │
       └── File / Room / DataStore không tự bị xóa
                 chỉ vì thẻ Recents bị loại
~~~

Vì vậy, **“không còn thẻ trong Recents”** chỉ xác nhận điều xảy ra với task. Nó không tự chứng minh process đã bị kill, callback nào đã chạy hay một lệnh ghi dữ liệu đã hoàn tất.

## 3. Vòng đời Activity: quan sát được gì và giới hạn ở đâu?

Một luồng phổ biến khi mở Activity từ đầu là:

~~~text
onCreate → onStart → onResume
~~~

Khi đưa ứng dụng xuống nền, thường thấy:

~~~text
onPause → onStop
~~~

Khi quay lại một Activity vẫn tồn tại, có thể thấy:

~~~text
onRestart → onStart → onResume
~~~

Nếu Android tạo lại Activity, bạn có thể thấy chu kỳ tạo mới. **onDestroy** có thể xuất hiện khi Activity được hủy theo cách bình thường, nhưng **không phải callback đóng ứng dụng cuối cùng đáng tin cậy**. Các chuỗi trên chỉ là trường hợp thường gặp để đọc Logcat, không phải lời hứa rằng vuốt Recents sẽ luôn tạo đúng cùng một chuỗi.

**Đừng nhầm với `Service.onTaskRemoved()`:** đây là callback của **Service**, được hệ thống gọi trong một số điều kiện khi task thuộc ứng dụng bị loại. Nó không phải callback của Activity và không cung cấp một điểm lưu dữ liệu cuối cùng luôn đáng tin cậy. Bài thực hành này theo dõi lifecycle của Activity và xác minh dữ liệu đã ghi trước thao tác vuốt.

| Callback/cơ chế | Vai trò phù hợp | Không nên dùng để |
| --- | --- | --- |
| **onPause()** | Tạm dừng thao tác chỉ cần khi đang tương tác; quan sát chuyển trạng thái foreground. | Bắt đầu một thao tác ghi dữ liệu kéo dài với giả định còn đủ thời gian để hoàn tất. |
| **onStop()** | Dừng quan sát/cập nhật chỉ cần khi Activity hiển thị; giải phóng tài nguyên gắn với trạng thái hiển thị. | Coi như tín hiệu chắc chắn ứng dụng sắp bị loại khỏi Recents. |
| **onSaveInstanceState()** | Lưu trạng thái UI nhỏ để hỗ trợ các trường hợp hệ thống tái tạo Activity. | Lưu nội dung nghiệp vụ phải tồn tại sau khi người dùng loại task hoặc sau khi xóa dữ liệu. |
| **onDestroy()** | Dọn tài nguyên gắn với Activity khi callback thực sự được gọi. | Điểm ghi duy nhất cho ghi chú, giao dịch hoặc công việc cần đảm bảo. |
| **ViewModel** | Giữ UI state và logic qua một số lần tái tạo Activity do cấu hình. | Kho dữ liệu lâu dài sau khi task kết thúc hoặc tiến trình biến mất. |
| **Room / DataStore / file riêng** | Lưu dữ liệu lâu dài theo mục đích tương ứng. | Thay thế việc thiết kế giao diện và xử lý vòng đời. |

Trong Jetpack Compose, **remember** giữ state khi composable còn ở trong composition thích hợp; **rememberSaveable** còn có thể dùng cơ chế saved instance state cho một số giá trị nhỏ. Cả hai **không phải nguồn dữ liệu bền vững** sau thao tác loại task. Sau khi mở ứng dụng lại từ launcher, hãy coi đó là một phiên giao diện mới và tải lại dữ liệu từ nguồn lưu lâu dài.

## 4. Chuẩn bị phép thử có bằng chứng

Bạn cần Android Studio, một máy ảo Android Emulator hoặc thiết bị Android đã bật khả năng debug, và một dự án **Empty Activity** cấu hình Kotlin + Jetpack Compose. Ví dụ dùng Material 3 và Kotlin Coroutines có sẵn trong nhiều mẫu Compose; nếu mẫu dự án khác biệt, kiểm tra phụ thuộc Compose/Coroutines của module ứng dụng.

Đặt tên package minh họa **com.example.lifecycleprobe**. Nếu dự án của bạn dùng tên khác, thay dòng **package** trong mã bằng package tương ứng. Không cần xin quyền lưu trữ ngoài vì ví dụ chỉ ghi vào **filesDir** của chính ứng dụng.

Ta sẽ theo dõi hai loại dữ liệu:

1. **Nháp chưa lưu:** đặt trong **rememberSaveable**, có thể phục hồi khi xoay màn hình nhưng không được bảo đảm sau khi loại task.
2. **Ghi chú đã lưu:** ghi vào một file trong **filesDir** trước khi vuốt. Khi mở lại, màn hình đọc file đó và hiển thị nội dung.

Ngoài ra, Logcat ghi nhận PID và callback lifecycle. Việc PID có thay đổi hay không sẽ giúp bạn xác định **trong lần thử này** process có đổi hay không, nhưng không quy định kết quả trên thiết bị khác.

## 5. Viết ứng dụng Compose để kiểm tra

Trong tệp **MainActivity.kt**, dùng ví dụ hoàn chỉnh sau. Bạn có thể đổi **package** theo cấu hình dự án. Phần lưu file chỉ phục vụ minh họa thao tác đơn giản, không thay thế Room trong ứng dụng sổ tay có nhiều ghi chú.

~~~kotlin
package com.example.lifecycleprobe

import android.content.Context
import android.os.Bundle
import android.os.Process
import android.util.Log
import androidx.activity.ComponentActivity
import androidx.activity.compose.setContent
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.rememberScrollState
import androidx.compose.foundation.verticalScroll
import androidx.compose.material3.Button
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberCoroutineScope
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext
import java.io.File

private const val LOG_TAG = "TaskRemovalProbe"

class MainActivity : ComponentActivity() {
    private fun trace(event: String) {
        Log.d(
            LOG_TAG,
            "$event | pid=${Process.myPid()} | isFinishing=$isFinishing"
        )
    }

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        trace("onCreate(savedState=${savedInstanceState != null})")
        setContent {
            MaterialTheme {
                ProbeScreen()
            }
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

    override fun onSaveInstanceState(outState: Bundle) {
        trace("onSaveInstanceState")
        super.onSaveInstanceState(outState)
    }

    override fun onDestroy() {
        trace("onDestroy")
        super.onDestroy()
    }
}

private class LocalNoteStore(context: Context) {
    private val appContext = context.applicationContext
    private val file: File
        get() = File(appContext.filesDir, "saved-note.txt")

    suspend fun read(): String? = withContext(Dispatchers.IO) {
        if (file.exists()) file.readText(Charsets.UTF_8) else null
    }

    suspend fun write(text: String) = withContext(Dispatchers.IO) {
        file.writeText(text, Charsets.UTF_8)
    }
}

@Composable
private fun ProbeScreen() {
    val context = LocalContext.current.applicationContext
    val store = remember(context) { LocalNoteStore(context) }
    val scope = rememberCoroutineScope()

    var draft by rememberSaveable { mutableStateOf("") }
    var savedNote by remember { mutableStateOf<String?>(null) }
    var status by remember { mutableStateOf("Đang đọc dữ liệu...") }
    var saving by remember { mutableStateOf(false) }

    LaunchedEffect(store) {
        try {
            savedNote = store.read()
            status = "Đã đọc file lưu trữ"
        } catch (error: Exception) {
            status = "Không đọc được file: ${error.message}"
        }
    }

    Scaffold { innerPadding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(innerPadding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                "Kiểm tra vuốt khỏi Recents",
                style = MaterialTheme.typography.headlineSmall
            )

            Text("Nháp: chỉ là UI state của màn hình")
            OutlinedTextField(
                value = draft,
                onValueChange = { draft = it },
                label = { Text("Nhập nội dung ghi chú") },
                minLines = 2,
                modifier = Modifier.fillMaxWidth()
            )

            Button(
                enabled = draft.isNotBlank() && !saving,
                onClick = {
                    val textToSave = draft
                    saving = true
                    status = "Đang ghi file..."

                    scope.launch {
                        try {
                            store.write(textToSave)
                            savedNote = textToSave
                            status = "Đã lưu xuống file"
                        } catch (error: Exception) {
                            status = "Không lưu được: ${error.message}"
                        } finally {
                            saving = false
                        }
                    }
                }
            ) {
                Text(if (saving) "Đang lưu..." else "Lưu ghi chú")
            }

            Text("Nội dung đọc từ file:")
            Text(savedNote ?: "(chưa có ghi chú đã lưu)")
            Text("Trạng thái: $status")
        }
    }
}
~~~

### Phân tích ví dụ

**MainActivity** ghi từng callback vào Logcat với tag **TaskRemovalProbe**. Dòng **pid** cho biết ID tiến trình ở thời điểm log; **isFinishing** cho biết Activity có đang trong quá trình kết thúc theo cờ của hệ thống hay không. Giá trị này cũng **không** phải bằng chứng đầy đủ về nguyên nhân tiến trình kết thúc.

**LocalNoteStore** đọc và ghi một file trong **filesDir**. Cả hai thao tác thực hiện với **Dispatchers.IO** để tránh ghi file trên Main thread. **LaunchedEffect(store)** đọc dữ liệu khi màn hình được tạo. Khi người dùng nhấn nút, coroutine ghi nội dung và chỉ cập nhật dòng **Đã lưu xuống file** sau khi lời gọi **write** trả về.

**rememberSaveable** dùng cho bản nháp trong ô nhập. Nếu xoay màn hình, hệ thống thường có thể khôi phục giá trị này qua saved instance state. Khi loại task khỏi Recents rồi mở lại từ biểu tượng launcher, không có cam kết khôi phục bản nháp chưa lưu; ứng dụng phải dựa vào **LocalNoteStore** để lấy lại dữ liệu đã lưu.

> **Lưu ý về giới hạn mã mẫu:** **File.writeText** là ví dụ I/O đơn giản, không đảm bảo cập nhật nguyên tử nếu tiến trình bị ngắt đúng lúc đang ghi. Hãy chờ thông báo **“Đã lưu xuống file”** trước khi vuốt. Với dữ liệu ghi chú thật, hãy cân nhắc Room và giao dịch, hoặc cơ chế ghi file an toàn thích hợp. Không chuyển việc ghi quan trọng vào **onDestroy()**.

## 6. Thực hiện phép thử vuốt khỏi Recents

### Bước 1 — Chạy ứng dụng và mở Logcat

1. Chọn một Android Emulator hoặc thiết bị thật trong Android Studio, rồi **Run app**.
2. Mở **Logcat** và lọc theo tag **TaskRemovalProbe** hoặc tìm chính xác chuỗi đó.
3. Ghi nhận các dòng **onCreate**, **onStart**, **onResume** và **pid**. Nếu mở từ đầu, chuỗi thường tương ứng với hoạt động vừa được tạo.

Nếu muốn dùng công cụ dòng lệnh với thiết bị đã được kết nối ADB, bạn có thể dùng:

~~~shell
adb logcat -s TaskRemovalProbe:D '*:S'
~~~

Lệnh trên lọc log theo tag của bài thực hành. Với PowerShell trên Windows, dấu nháy giúp giữ nguyên mẫu lọc. Bạn cũng có thể kiểm tra PID tại thời điểm quan sát:

~~~shell
adb shell pidof com.example.lifecycleprobe
~~~

**Đừng coi PID trống sau khi vuốt là lỗi:** điều đó có thể cho thấy tiến trình không còn tồn tại ở thời điểm kiểm tra. Nếu PID vẫn còn, nghĩa là tiến trình vẫn đang chạy ở thời điểm đó; cả hai đều có thể xảy ra tùy thiết bị.

### Bước 2 — Tạo dữ liệu để so sánh

1. Nhập **“Ghi chú đã lưu A”** rồi nhấn **Lưu ghi chú**.
2. **Đợi giao diện hiển thị “Đã lưu xuống file”** và xác nhận phần **Nội dung đọc từ file** có chuỗi **Ghi chú đã lưu A**.
3. Xóa nội dung ô nhập và gõ **“Bản nháp B chưa lưu”**. **Không** nhấn Lưu lần nữa.
4. Ghi nhận trạng thái: nội dung đang nhập khác với nội dung được hiển thị là đã lưu.

Việc tạo hai giá trị khác nhau là quan trọng. Nếu ô nhập và file đều cùng một chuỗi, bạn khó biết được lần mở lại đã khôi phục UI state cũ hay đọc dữ liệu từ nơi lưu bền vững.

### Bước 3 — Vuốt ứng dụng khỏi Recents

1. Sử dụng điều hướng của thiết bị để mở màn hình **Gần đây/Recents**. Với điều hướng cử chỉ, thao tác thường là vuốt từ cạnh dưới lên và giữ; với điều hướng ba nút, dùng nút Overview.
2. Tìm thẻ **Kiểm tra vuốt khỏi Recents** và vuốt thẻ ra khỏi danh sách theo thao tác của thiết bị.
3. Quan sát Logcat: ghi lại callback cuối cùng thực sự xuất hiện và PID nếu còn.
4. Tìm lại ứng dụng trong màn hình launcher và mở bằng biểu tượng ứng dụng.
5. Quan sát Logcat mới, giá trị **Nội dung đọc từ file**, nội dung ô nhập và thông báo trạng thái.

**Kết quả mong đợi:** sau khi ứng dụng mở lại và đọc file thành công, phần **Nội dung đọc từ file** phải hiển thị **“Ghi chú đã lưu A”**. **Không yêu cầu** ô nháp “Bản nháp B chưa lưu” được giữ sau khi đã loại task. Callback và việc process còn sống hay không là **dữ kiện cần quan sát**, không phải đáp án định sẵn giống nhau trên mọi máy.

### Bước 4 — So sánh với đưa ứng dụng xuống nền và xoay màn hình

Thực hiện thêm hai thí nghiệm độc lập với dữ liệu đang nhập:

- **Thí nghiệm Home:** nhập một bản nháp mới, nhấn Home, chuyển lại ứng dụng qua Recents mà không vuốt loại task. Nếu Activity/process vẫn tồn tại, nội dung nháp thường còn. Nếu hệ thống phải tái tạo Activity, kết quả còn phụ thuộc saved instance state.
- **Thí nghiệm xoay màn hình:** nhập một chuỗi nháp khác, xoay thiết bị. Với cấu hình Activity tái tạo bình thường và giá trị có thể lưu được, **rememberSaveable** thường khôi phục chuỗi; log có thể cho thấy Activity cũ bị hủy và Activity mới được tạo.

Không dùng kết quả của **Home** hoặc **xoay màn hình** để suy ra rằng **vuốt khỏi Recents** cũng sẽ khôi phục bản nháp theo cùng cơ chế.

## 7. Ghi lại kết quả đúng cách

Bạn có thể dùng bảng này cho ít nhất hai thiết bị hoặc hai phiên bản Android, nếu có điều kiện:

| Kịch bản | Dữ liệu đã lưu bằng file | Bản nháp chưa lưu | Callback / PID cần ghi nhận |
| --- | --- | --- | --- |
| Mở ứng dụng lần đầu | Chưa có hoặc dữ liệu cũ nếu đã chạy thử. | Khởi tạo theo state màn hình. | Ghi **onCreate**, **onStart**, **onResume**, PID. |
| Nhấn Home rồi quay lại | Vẫn phải đọc được file đã ghi thành công. | Thường còn nếu composition/Activity còn tồn tại. | Ghi các callback thực tế; không tự điền trước. |
| Xoay màn hình | File không bị thay đổi vì xoay màn hình. | **rememberSaveable** thường được khôi phục. | So sánh **onCreate(savedState=...)** và PID. |
| Vuốt task khỏi Recents, mở lại từ launcher | **Phải còn** file đã lưu thành công và chưa bị xóa. | **Không được đảm bảo**. | Callback kết thúc có thể thiếu; so PID trước/sau. |
| Force stop trong Settings, rồi tự mở lại | File riêng vẫn tồn tại nếu chưa xóa dữ liệu. | Không được dựa vào việc khôi phục nháp. | Là kịch bản **khác** với vuốt task. |
| Clear storage, mở lại | Thường mất file riêng của ứng dụng. | Khởi tạo lại. | Không dùng để kiểm tra độ bền của dữ liệu đã lưu. |

**Cách viết kết luận tốt:** “Trên Emulator Android [phiên bản], sau khi vuốt, Logcat hiển thị ...; PID trước là ... và sau là ...; file đã lưu vẫn còn; nháp không được khôi phục.”  
**Cách viết kết luận cần tránh:** “Vuốt Recents luôn gọi onDestroy và luôn kill app” hoặc “Vuốt Recents giống Force stop”.

## 8. Phục hồi dữ liệu trong kiến trúc Android thực tế

Trong ứng dụng sổ tay dùng **ViewModel**, **Flow** và **Room**, dữ liệu đã lưu nên được lấy lại từ repository thay vì kỳ vọng ViewModel sống qua thao tác vuốt. Một luồng dữ liệu thường được tổ chức như sau:

~~~text
Người dùng nhập ghi chú và nhấn Lưu
                │
                ▼
Composable phát sự kiện onSave
                │
                ▼
ViewModel xử lý, gọi repository
                │
                ▼
Room insert/update (hoàn tất giao dịch)
                │
                ▼
Room lưu dữ liệu trên thiết bị
                │
                ▼
Room Flow phát danh sách mới
                │
                ▼
ViewModel chuyển thành UI state
                │
                ▼
Compose hiển thị ghi chú đã lưu

Sau khi task bị loại và người dùng mở lại:
Activity + ViewModel mới → repository → Room Flow → giao diện
~~~

Ví dụ mô hình API ở tầng dữ liệu:

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Insert
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notes")
data class NoteEntity(
    @PrimaryKey(autoGenerate = true) val id: Long = 0,
    val content: String
)

@Dao
interface NoteDao {
    @Query("SELECT * FROM notes ORDER BY id DESC")
    fun observeNotes(): Flow<List<NoteEntity>>

    @Insert
    suspend fun insert(note: NoteEntity)
}
~~~

Đây là phần minh họa kiến trúc, không phải chương trình thay thế toàn bộ mã ở mục 5. Khi tích hợp vào dự án Room, bạn vẫn cần cấu hình dependencies, **RoomDatabase**, repository, ViewModel và trạng thái tải/lỗi theo thiết kế ứng dụng. **Flow** cho phép thu thập danh sách ghi chú sau mỗi lần tạo màn hình, kể cả khi ViewModel cũ đã không còn.

### State nào đặt ở đâu?

| Loại trạng thái | Gợi ý quản lý | Mức bảo đảm |
| --- | --- | --- |
| Trạng thái mở rộng menu, tab đang chọn | **remember** hoặc state trong ViewModel | Chủ yếu trong phiên giao diện. |
| Chuỗi nháp nhỏ cần phục hồi khi cấu hình thay đổi | **rememberSaveable** hoặc **SavedStateHandle** | Phục hồi theo cơ chế saved instance state phù hợp; không thay lưu trữ bền vững. |
| Ghi chú đã được người dùng xác nhận lưu | **Room** hoặc lưu trữ bền vững thích hợp | Đọc lại được sau khi mở mới task, nếu giao dịch ghi hoàn tất và dữ liệu chưa bị xóa. |
| Tùy chọn ứng dụng | **DataStore** | Lưu bền vững các giá trị cấu hình nhỏ. |
| Nội dung tải xuống có thể tạo lại | Cache kèm chiến lược tái tải | Không cam kết tồn tại lâu dài. |
| Công việc đồng bộ cần thực hiện ngay cả khi không còn màn hình | **WorkManager** với điều kiện phù hợp | Lập lịch công việc bền vững theo chính sách hệ thống; thời điểm chạy có thể bị hoãn. |

**Không chờ đến onStop/onDestroy mới bắt đầu lưu ghi chú quan trọng.** Hãy ghi khi người dùng thực hiện hành động lưu, hoặc tự động lưu có chiến lược rõ ràng và đảm bảo hoàn tất. Cập nhật giao diện thành **Đã lưu** chỉ sau khi thao tác lưu cần thiết đã thành công.

## 9. Vuốt Recents có làm mất công việc WorkManager không?

**Không có quy tắc chung “vuốt thẻ là hủy mọi WorkManager”.** WorkManager lưu thông tin công việc để hệ thống có thể thực thi theo ràng buộc và chính sách nền; việc task giao diện bị loại thường không đồng nghĩa với hủy công việc đã lên lịch. Tuy nhiên, khi nào công việc được thực thi còn phụ thuộc trạng thái hệ thống, phiên bản Android, ràng buộc mạng/pin, giới hạn nền và cách thiết bị quản lý ứng dụng.

Để kiểm thử, phân biệt rõ ba câu hỏi:

1. Công việc đã được **enqueue** thành công trước khi vuốt chưa?
2. Khi task bị loại, trạng thái **WorkInfo** của công việc có thay đổi không?
3. Sau khi thỏa điều kiện, công việc có chạy và báo **SUCCEEDED/FAILED/RETRY** theo thiết kế không?

Đối với đồng bộ ghi chú, một WorkRequest có thể được lên lịch khi dữ liệu cục bộ thay đổi, sử dụng điều kiện mạng phù hợp. Sau khi vuốt, kiểm tra lại trạng thái công việc khi có thể; không dùng một callback Activity để suy luận Worker chắc chắn đã chạy.

**Force stop là phép thử riêng.** Hệ thống có thể ngăn công việc nền khi ứng dụng ở trạng thái force-stopped; WorkManager có cơ chế xử lý/lên lịch lại công việc đủ điều kiện khi ứng dụng được chạy trở lại, nhưng không nên hứa công việc sẽ chạy ngay khi ứng dụng đang bị force-stop.

## 10. Những lỗi thiết kế thường bộc lộ khi vuốt ứng dụng

### Lỗi A — Chỉ giữ ghi chú trong ViewModel

~~~kotlin
// Chỉ minh họa tình huống chưa lưu:
class NotesViewModel : ViewModel() {
    var notes = mutableStateListOf<String>()
        private set
}
~~~

**Hệ quả:** ViewModel có thể giữ danh sách qua tái tạo Activity do cấu hình trong phạm vi phù hợp, nhưng khi task kết thúc thì danh sách này không phải nguồn dữ liệu bền vững. **Khắc phục:** lưu bản ghi vào Room, sau đó để ViewModel đọc lại bằng Flow.

### Lỗi B — Lưu dữ liệu trong onDestroy()

~~~kotlin
override fun onDestroy() {
    // Không đặt thao tác lưu duy nhất của ghi chú ở đây.
    super.onDestroy()
}
~~~

**Hệ quả:** nếu tiến trình bị kết thúc đột ngột, callback có thể không chạy. Nếu chỉ bắt đầu tác vụ bất đồng bộ tại đây, cũng không có bảo đảm tác vụ hoàn tất. **Khắc phục:** hoàn tất lưu ở thời điểm người dùng xác nhận hoặc trong một cơ chế lưu tự động có kiểm soát.

### Lỗi C — Chỉ kiểm thử bằng “Force stop”

Force stop thay đổi trạng thái ứng dụng theo cách khác với vuốt một task. Kết quả kiểm thử không trả lời trực tiếp câu hỏi người dùng muốn biết về Recents. **Khắc phục:** thực hiện đúng thao tác vuốt trên thiết bị, sau đó kiểm tra thêm Force stop như một kịch bản riêng.

### Lỗi D — Khẳng định có process death chỉ vì UI biến mất

Một Activity có thể không còn trong task nhưng process vẫn chạy, hoặc process có thể bị kết thúc mà không chạy callback cuối cùng. **Khắc phục:** ghi PID, theo dõi Logcat và chỉ kết luận cho lần thử đã quan sát.

### Lỗi E — Hiển thị “Đã lưu” trước khi hoàn tất ghi

Nếu người dùng vuốt ngay sau khi nhấn nút và thao tác ghi chưa hoàn tất, dữ liệu có thể chưa được ghi đúng. **Khắc phục:** chờ kết quả thao tác lưu, xử lý lỗi, làm rõ trạng thái đang lưu và đã lưu. Với Room, thực hiện giao dịch phù hợp trước khi xác nhận thành công cho người dùng.

## 11. Bài tập thực hành

### Bài 1 — Quan sát callback

Chạy mã mẫu trên thiết bị của bạn và ghi lại những gì Logcat thực sự in khi:

1. Mở ứng dụng từ launcher.
2. Nhấn Home rồi quay lại.
3. Vuốt ứng dụng khỏi Recents rồi mở lại.

**Yêu cầu:** ghi PID trước/sau, các callback đã xuất hiện và các callback không xuất hiện. Giải thích vì sao không thể lấy việc thiếu một dòng **onDestroy** làm bằng chứng ứng dụng chưa từng bị kết thúc.

### Bài 2 — Tìm nguyên nhân mất ghi chú

Giả sử màn hình đang hiển thị một ghi chú người dùng đã nhập nhưng chưa nhấn nút Lưu. Người dùng vuốt khỏi Recents, rồi mở lại và thấy ô nhập trống. Đây có phải lỗi của Room không? Hãy chỉ ra điều kiện để dữ liệu thật sự đi vào Room, và quy trình kiểm thử cần thay đổi thế nào.

### Bài 3 — Thiết kế kế hoạch kiểm thử

Một ứng dụng sổ tay có Room và WorkManager đồng bộ khi mạng trở lại. Hãy viết một kịch bản gồm: lưu ghi chú khi ngoại tuyến, xác nhận giao dịch cục bộ, vuốt task, mở lại, kết nối mạng, kiểm tra trạng thái đồng bộ và xử lý xung đột. Nêu ít nhất ba bằng chứng cần lưu lại.

### Gợi ý tự đối chiếu

- **Bài 1:** có thể thấy callback khác nhau giữa thiết bị hoặc lần chạy; PID chỉ phản ánh process tại thời điểm quan sát. **onDestroy** không được bảo đảm khi process chết.
- **Bài 2:** nội dung chưa nhấn Lưu chỉ là UI state trong mã mẫu; Room chưa nhận một giao dịch ghi nào nên không thể “làm mất” dữ liệu chưa được gửi đến nó. Cần phân biệt nháp với ghi chú đã lưu và chờ xác nhận trước khi vuốt.
- **Bài 3:** sau khi lưu offline, bản ghi cục bộ phải còn khi mở lại. Công việc đồng bộ cần được enqueue và kiểm tra qua trạng thái công việc hoặc log nghiệp vụ. Khi có mạng, backend và dữ liệu cục bộ phải được đối soát theo chính sách xung đột đã thiết kế; không dựa vào việc task còn trong Recents.

## 12. Ghi nhớ

Vuốt ứng dụng khỏi Recents là một thao tác trên **task**. Từ đó không thể suy ra chắc chắn process bị giết, mọi callback được gọi, hay bản nháp UI sẽ được phục hồi. Tính đúng đắn của ứng dụng đến từ việc **ghi dữ liệu quan trọng vào nguồn bền vững đúng thời điểm** và **đọc lại nguồn đó khi mở phiên giao diện mới**.

Trong dự án Android bằng Kotlin và Jetpack Compose, hãy để ViewModel quản lý trạng thái và sự kiện màn hình, Room và Flow cung cấp dữ liệu ghi chú bền vững, WorkManager xử lý công việc nền phù hợp; sau đó kiểm thử trực tiếp trên thiết bị bằng Logcat, kịch bản có đầu vào kiểm soát và bằng chứng quan sát được. Cách này giúp bạn đánh giá hành vi phục hồi một cách thực chất trước khi đo hiệu năng và phát hành ứng dụng qua Google Play.
