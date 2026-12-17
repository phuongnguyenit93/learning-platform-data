# Mở ghi chú từ liên kết sâu và xác minh tham số nhận vào

> **Chương:** Điều hướng  
> **Phạm vi:** Ứng dụng Android dùng Kotlin, Jetpack Compose và Navigation Compose. Người dùng có thể mở ghi chú từ một đường dẫn HTTPS trong email, trình duyệt hoặc ứng dụng nhắn tin. Bài học tập trung vào cách khai báo liên kết sâu (*deep link*), nhận và kiểm tra mã ghi chú, giải quyết tình huống dữ liệu không tồn tại hoặc chưa được phép xem, đồng thời kiểm thử trên thiết bị.

## 1. Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích **deep link**, **Android App Links** và điều hướng nội bộ bằng **NavController** có điểm giống và khác nhau nào.
2. Khai báo một đường dẫn sâu HTTPS cho destination của **Navigation Compose**, kết hợp **intent-filter** trong AndroidManifest.
3. Nhận tham số **noteId** từ **NavBackStackEntry** hoặc **SavedStateHandle** mà không tin tưởng đầu vào mặc định.
4. Kiểm tra cú pháp, phạm vi giá trị, tính tồn tại và quyền truy cập ghi chú theo từng lớp.
5. Hiển thị trạng thái **liên kết không hợp lệ**, **không tìm thấy/không có quyền**, **đang tải** và **nội dung** thay vì crash hoặc mở nhầm ghi chú.
6. Tránh nhầm **xác minh sở hữu tên miền của App Links** với **xác thực người dùng và phân quyền đối tượng**.
7. Chạy thử liên kết hợp lệ, mã sai, mã tràn phạm vi, không đăng nhập, offline và khôi phục sau khi xoay màn hình.

**Tình huống xuyên suốt:** Ứng dụng sổ tay tạo liên kết dạng:

~~~text
https://notes.example.com/notes/42
~~~

Trong đó **42** là mã ghi chú. Người nhận chạm vào liên kết, hệ thống có thể mở ứng dụng, Navigation Compose đưa tới màn hình chi tiết và tầng dữ liệu kiểm tra quyền truy cập trước khi trả nội dung. **notes.example.com** và **com.example.notes** trong bài chỉ là tên minh họa; cần thay bằng tên miền thực sự bạn kiểm soát và application ID của dự án trước khi triển khai App Links.

## 2. Đường đi của một liên kết sâu

Một cú chạm vào liên kết bên ngoài thường đi qua các tầng khác nhau:

~~~text
Người dùng chạm HTTPS URL
             │
             ▼
Android giải quyết Intent ACTION_VIEW
             │
             ├── Không có app phù hợp / chưa được xác minh
             │          └── Có thể mở trình duyệt hoặc trình chọn ứng dụng
             │
             └── Chọn ứng dụng ghi chú
                         │
                         ▼
            MainActivity / Navigation host
                         │
                         ▼
             Deep-link pattern khớp URL?
                         │
                         ├── Không → không có destination tương ứng
                         │
                         └── Có → lấy noteId từ route argument
                                         │
                                         ▼
                           Kiểm tra cú pháp, giới hạn ID
                                         │
                                         ├── Sai → UI liên kết không hợp lệ
                                         │
                                         └── Đúng
                                               │
                                               ▼
                                    Xác thực người dùng
                                    + kiểm tra quyền noteId
                                               │
                                         ┌─────┴─────┐
                                         ▼           ▼
                                    Có quyền     Không có quyền
                                         │           │
                                         ▼           ▼
                                  Tải ghi chú    UI không thể mở
                                         │
                                         ▼
                                    Compose UI
~~~

Các lớp này không thể thay thế nhau:

- Android quyết định **ứng dụng nào** có thể nhận URL.
- Navigation Compose quyết định **destination nào** khớp URL và **route arguments** được trích xuất.
- ViewModel/repository quyết định **ID có đúng loại, tồn tại, thuộc phạm vi người dùng và có được mở không**.
- UI quyết định **hiển thị lỗi và đường quay về** khi không thể mở ghi chú.

Một liên kết trông giống hợp lệ **không phải bằng chứng** người gửi hoặc người nhận có quyền truy cập nội dung.

## 3. Deep link khác gì App Links và điều hướng nội bộ?

| Cơ chế | Ví dụ | Mục đích |
| --- | --- | --- |
| **Điều hướng nội bộ** | **navController.navigate("note/42")** | Chuyển màn hình trong ứng dụng đã chạy. |
| **Deep link** | **https://notes.example.com/notes/42** | Mở một destination từ một URL/Intent đến từ bên ngoài. |
| **Android App Links** | URL HTTPS nói trên + domain verification | Cho Android xác minh website và ứng dụng có quan hệ đã khai báo, từ đó hỗ trợ mở các liên kết web phù hợp trực tiếp bằng app theo chính sách hệ thống. |

**Deep link** là cơ chế định tuyến. **Android App Links** bổ sung việc xác minh quan hệ giữa một ứng dụng Android và tên miền HTTPS. Để cấu hình Android App Links, ngoài khai báo trong ứng dụng, website còn phải cung cấp Digital Asset Links ở địa chỉ được hệ thống yêu cầu.

### Điều App Links không bảo đảm

Ngay cả khi hệ thống đánh dấu domain là **verified**:

1. Không có nghĩa URL chứa **noteId = 42** là do người đáng tin gửi.
2. Không có nghĩa người đang cầm thiết bị là chủ ghi chú 42.
3. Không có nghĩa mã 42 tồn tại.
4. Không có nghĩa URL không thể bị ứng dụng khác tạo và gửi dưới dạng Intent.
5. Không có nghĩa mọi người dùng sẽ thấy ứng dụng được mở; cài đặt liên kết được hỗ trợ, phiên bản Android và lựa chọn của người dùng vẫn có thể ảnh hưởng hành vi.

**Phân quyền phải được kiểm tra ở tầng dữ liệu**, đặc biệt với ghi chú riêng tư.

## 4. Thiết kế một hợp đồng URL rõ ràng

Trong ví dụ này, ta chọn:

~~~text
https://notes.example.com/notes/{noteId}
~~~

| Thành phần | Quy tắc ví dụ | Vì sao |
| --- | --- | --- |
| **scheme** | **https** | Không đưa ghi chú riêng tư qua một đường dẫn HTTP không mã hóa. |
| **host** | **notes.example.com** | Là tên miền minh họa; khi triển khai phải do nhóm phát triển sở hữu. |
| **path** | **/notes/** | Chỉ định loại tài nguyên là ghi chú. |
| **noteId** | Số nguyên thập phân dương trong phạm vi **Long**, viết theo quy tắc chuẩn. | Xác định tài nguyên và dễ kiểm tra đầu vào. |
| **query parameters** | Không cần thiết để xác định ghi chú trong ví dụ. | Tránh đưa token hoặc dữ liệu nhạy cảm không cần thiết vào URL. |

**Quy tắc chuẩn của noteId trong bài:**

- Chỉ chấp nhận ký tự ASCII **0–9**.
- Phải có ít nhất một chữ số và chữ số đầu tiên từ **1–9**; không chấp nhận **0** hoặc số có số **0** đứng đầu.
- Không có dấu **+**, dấu **-**, khoảng trắng, dấu chấm hay chữ cái.
- Sau khi kiểm tra định dạng, phải parse thành **Long** thành công và **lớn hơn 0**.

Ví dụ:

| Giá trị nhận được | Kết quả kiểm tra cú pháp |
| --- | --- |
| **42** | Hợp lệ → ID 42. |
| **1** | Hợp lệ → ID 1. |
| **0** | Không hợp lệ. |
| **-5** | Không hợp lệ. |
| **00042** | Không hợp lệ theo quy tắc chuẩn của bài. |
| **42abc** | Không hợp lệ. |
| **9223372036854775808** | Không hợp lệ vì vượt **Long.MAX_VALUE**. |
| **(chuỗi rỗng)** | Không hợp lệ hoặc không khớp route ngay từ đầu. |

Các quy tắc này là **quyết định thiết kế của ví dụ**. Nếu sản phẩm dùng UUID hoặc slug chữ, cần định nghĩa validator đúng với kiểu ID thực; không bắt UUID đi qua hàm parse Long.

### Vì sao không dùng phép chuyển đổi có thể ném lỗi?

~~~kotlin
// Dễ crash với "abc", "0", mã quá dài nếu thiếu validation:
val id = rawId!!.toLong()
~~~

Tham số đến từ bên ngoài phải được coi là **dữ liệu chưa đáng tin**. Dùng **toLongOrNull()** và kiểm tra quy tắc trước khi gọi repository.

## 5. Viết hàm kiểm tra noteId độc lập

Một hàm validator thuần Kotlin có thể dùng cho cả route nội bộ và deep link:

~~~kotlin
private val NOTE_ID_REGEX = Regex("[1-9][0-9]{0,18}")

fun parseNoteId(raw: String?): Long? {
    if (raw == null || !NOTE_ID_REGEX.matches(raw)) {
        return null
    }

    return raw.toLongOrNull()?.takeIf { it > 0L }
}
~~~

**Giải thích:**

1. **raw == null**: route argument không được cung cấp/không trích xuất được.
2. **matches()**: toàn bộ chuỗi phải khớp định dạng, không chỉ một phần.
3. **{0,18}**: tối đa 19 chữ số; giá trị tối đa vẫn phải do **toLongOrNull()** xác nhận.
4. **toLongOrNull()**: trả null khi vượt phạm vi Long thay vì ném **NumberFormatException**.
5. **takeIf { it > 0L }**: ràng buộc nghiệp vụ cuối cùng.

**Hàm trên chỉ xác minh cú pháp và phạm vi số.** Không gọi đó là kiểm tra quyền. Một ID hợp lệ **42** vẫn có thể trỏ tới ghi chú không tồn tại hoặc thuộc tài khoản khác.

### Nguyên tắc áp dụng cho đầu vào đến từ Intent

Không lấy đường dẫn rồi dùng các thao tác như **substringAfterLast("/")** với giả định rằng mọi URL đều hợp lệ. Cần kết hợp bộ định tuyến khớp scheme/host/path và validator cho tham số. Nếu tự xử lý **Intent.data**, trước tiên phải kiểm tra đầy đủ URL bằng một cơ chế parser đáng tin cậy và quy tắc cho phép cụ thể; **không** dựa vào chuỗi chứa tên miền ở giữa URL.

Khi một URL được percent-decode trước khi đưa vào route argument, hãy xác minh **giá trị đã giải mã mà ứng dụng sử dụng**, không tin rằng chuỗi ban đầu chỉ chứa số. Ký tự phân cách hoặc phần đường dẫn bổ sung có thể khiến URL không khớp route; đây không phải tình huống cần cố lấy ID bằng cách cắt chuỗi.

## 6. Khai báo intent-filter cho đường dẫn HTTPS

Để Android có thể chuyển Intent từ liên kết web vào Activity, khai báo **ACTION_VIEW**, **DEFAULT**, **BROWSABLE**, scheme HTTPS, host và path thích hợp. Đây là phần tương ứng cần đặt **bên trong khai báo MainActivity** trong **AndroidManifest.xml**:

~~~xml
<activity
    android:name=".MainActivity"
    android:exported="true">

    <!-- Intent-filter khởi chạy thông thường của app giữ nguyên ở dự án. -->

    <intent-filter android:autoVerify="true">
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />

        <data
            android:scheme="https"
            android:host="notes.example.com"
            android:pathPrefix="/notes/" />
    </intent-filter>
</activity>
~~~

**Những điều phải chú ý:**

- **android:exported="true"** cho phép Activity nhận liên kết từ bên ngoài; đây là lý do đặc biệt phải kiểm tra dữ liệu nhận vào và quyền truy cập.
- **android:autoVerify="true"** yêu cầu hệ thống thử xác minh mối quan hệ domain–app cho App Links; bản thân thuộc tính không khiến xác minh tự thành công.
- **android:pathPrefix="/notes/"** cho phép Android định tuyến các URL nằm dưới nhánh này tới Activity, nhưng còn rộng hơn pattern **/notes/{noteId}** ở Navigation Compose. URL **/notes/42/comments** có thể tới Activity mà không khớp destination. Ứng dụng cần xử lý trường hợp không khớp một cách an toàn.
- Giữ một filter Launcher riêng do template dự án cung cấp, nếu muốn người dùng vẫn mở ứng dụng bằng icon.
- Khi app có nhiều host/route, khai báo filter và các pattern tương ứng một cách rõ ràng; tránh gom nhiều **data** tùy tiện rồi giả định chỉ những tổ hợp muốn cho phép mới được khớp.
- Tên miền **notes.example.com** là chỗ giữ chỗ phục vụ học tập. Không thể xác minh App Links thật trên tên miền này nếu bạn không kiểm soát nội dung website và chứng thư của ứng dụng.

Đây là XML minh họa phần Activity, **không phải một tệp manifest đầy đủ**. Dự án Android thực tế còn các thuộc tính manifest, launcher filter và cấu hình build khác của riêng nó.

## 7. Khai báo deep link trong Navigation Compose

Ví dụ ứng dụng có hai destination:

~~~text
notes                → Danh sách ghi chú
note/{noteId}        → Chi tiết ghi chú

Deep link ngoài:
https://notes.example.com/notes/{noteId}
                 │
                 ▼
             note/{noteId}
~~~

Sử dụng **navDeepLink** cho URL HTTPS và khai báo argument bằng **NavType.StringType**. Lý do chọn String thay vì Long ngay ở bước định tuyến: màn hình có thể **phân loại rõ giá trị sai** và hiển thị lỗi thân thiện, thay vì phụ thuộc hoàn toàn vào lỗi chuyển đổi kiểu của Navigation khi người bên ngoài gửi chuỗi không phải số.

### Mã Android/Kotlin hoàn chỉnh để thực hành

Tạo một dự án **Empty Activity** có Kotlin, Jetpack Compose và Material 3, thêm dependency **androidx.navigation:navigation-compose** phiên bản phù hợp với dự án. Đặt mã dưới đây vào **MainActivity.kt**; sửa **package**, **applicationId** và domain theo cấu hình thực tế. Ví dụ dùng ba ghi chú trong bộ nhớ để tập trung vào xử lý navigation. Phần lấy ghi chú qua Room và xác minh phân quyền được phân tích ở mục 9.

~~~kotlin
package com.example.notes

import android.os.Bundle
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
import androidx.compose.material3.Scaffold
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.navigation.NavHostController
import androidx.navigation.NavType
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.navArgument
import androidx.navigation.navDeepLink

private const val APP_LINK_PATTERN =
    "https://notes.example.com/notes/{noteId}"

private val NOTE_ID_REGEX = Regex("[1-9][0-9]{0,18}")

private fun parseNoteId(raw: String?): Long? {
    if (raw == null || !NOTE_ID_REGEX.matches(raw)) return null
    return raw.toLongOrNull()?.takeIf { it > 0L }
}

data class DemoNote(
    val id: Long,
    val title: String,
    val body: String
)

// Chỉ là dữ liệu thử nghiệm; chưa có cơ chế tài khoản/phân quyền.
private val demoNotes = listOf(
    DemoNote(1L, "Học Kotlin", "Ôn Kotlin Coroutines."),
    DemoNote(42L, "Học Compose", "Tìm hiểu Navigation và ViewModel."),
    DemoNote(73L, "Học Room", "Thiết kế lưu trữ offline.")
)

class MainActivity : ComponentActivity() {
    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)
        setContent {
            MaterialTheme {
                NotesApp()
            }
        }
    }
}

@Composable
private fun NotesApp() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "notes"
    ) {
        composable(route = "notes") {
            NoteListScreen(
                notes = demoNotes,
                onOpen = { id ->
                    // ID lấy từ dữ liệu nội bộ cũng được kiểm tra tại đích.
                    navController.navigate("note/" + id)
                }
            )
        }

        composable(
            route = "note/{noteId}",
            arguments = listOf(
                navArgument("noteId") {
                    type = NavType.StringType
                }
            ),
            deepLinks = listOf(
                navDeepLink {
                    uriPattern = APP_LINK_PATTERN
                }
            )
        ) { backStackEntry ->
            val rawId = backStackEntry.arguments?.getString("noteId")
            val noteId = parseNoteId(rawId)

            when {
                noteId == null -> {
                    NoticeScreen(
                        title = "Liên kết không hợp lệ",
                        description =
                            "Mã ghi chú phải là số nguyên dương hợp lệ.",
                        onBackToList = navController::returnToList
                    )
                }

                else -> {
                    val note = demoNotes.firstOrNull {
                        it.id == noteId
                    }

                    if (note == null) {
                        NoticeScreen(
                            title = "Không thể mở ghi chú",
                            description =
                                "Ghi chú không tồn tại hoặc " +
                                    "không có sẵn trong dữ liệu thử.",
                            onBackToList = navController::returnToList
                        )
                    } else {
                        NoteDetailScreen(
                            note = note,
                            onBackToList = navController::returnToList
                        )
                    }
                }
            }
        }
    }
}

private fun NavHostController.returnToList() {
    navigate("notes") {
        // Loại bỏ các màn chi tiết/lỗi trong cùng NavGraph.
        popUpTo(graph.id) {
            inclusive = false
        }
        launchSingleTop = true
    }
}

@Composable
private fun NoteListScreen(
    notes: List<DemoNote>,
    onOpen: (Long) -> Unit
) {
    Scaffold { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .verticalScroll(rememberScrollState())
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = "Danh sách ghi chú",
                style = MaterialTheme.typography.headlineSmall
            )
            notes.forEach { note ->
                Button(
                    onClick = { onOpen(note.id) },
                    modifier = Modifier.fillMaxWidth()
                ) {
                    Text("Mở: " + note.title)
                }
            }
        }
    }
}

@Composable
private fun NoteDetailScreen(
    note: DemoNote,
    onBackToList: () -> Unit
) {
    Scaffold { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = note.title,
                style = MaterialTheme.typography.headlineSmall
            )
            Text("Mã ghi chú: " + note.id)
            Text(note.body)
            Button(onClick = onBackToList) {
                Text("Về danh sách")
            }
        }
    }
}

@Composable
private fun NoticeScreen(
    title: String,
    description: String,
    onBackToList: () -> Unit
) {
    Scaffold { padding ->
        Column(
            modifier = Modifier
                .fillMaxSize()
                .padding(padding)
                .padding(16.dp),
            verticalArrangement = Arrangement.spacedBy(12.dp)
        ) {
            Text(
                text = title,
                style = MaterialTheme.typography.headlineSmall
            )
            Text(description)
            Button(onClick = onBackToList) {
                Text("Về danh sách ghi chú")
            }
        }
    }
}
~~~

### 7.1. Vì sao phải kiểm tra ngay trong destination?

Trong block **composable("note/{noteId}")**, route argument đã được Navigation cung cấp nhưng **chưa có nghĩa dữ liệu đúng định dạng nghiệp vụ**. Mã sử dụng:

~~~kotlin
val rawId = backStackEntry.arguments?.getString("noteId")
val noteId = parseNoteId(rawId)
~~~

Nếu **rawId** là **abc**, **-1** hoặc một số vượt phạm vi Long, **noteId** là null. UI hiện **Liên kết không hợp lệ** thay vì ném lỗi khi ép kiểu. Nếu ID hợp lệ nhưng không có trong dữ liệu thử, UI hiện **Không thể mở ghi chú**.

Màn hình chi tiết chỉ nhận **DemoNote** đã được tìm thấy, không nhận trực tiếp chuỗi URL để hiển thị như dữ liệu tin cậy.

### 7.2. Không lấy toàn bộ object từ liên kết ngoài

Một URL nên mang **định danh tối thiểu cần thiết**, không mang cả nội dung ghi chú hay thông tin chủ sở hữu được coi là đáng tin:

~~~text
Nên:       /notes/42
Không nên: /notes/42?owner=admin&isPublic=true&text=...
~~~

Ngay cả khi có **owner=admin** hoặc **isPublic=true** trong query, những giá trị do bên ngoài cung cấp **không cấp quyền truy cập**. Quyền phải được quyết định từ thông tin xác thực và dữ liệu tại nguồn tin cậy.

### 7.3. Ví dụ đang mô phỏng, không có đăng nhập thật

Dữ liệu **demoNotes** được khai báo trực tiếp trong ứng dụng; nó không thể chứng minh khả năng bảo vệ ghi chú riêng tư. Khi triển khai thực tế, chuyển khâu tìm ghi chú sang repository có xác thực và phân quyền như mục tiếp theo. **Không** dùng danh sách mẫu để kết luận bảo mật đã hoàn tất.

## 8. Android App Links: xác minh tên miền

Để Android xác minh rằng ứng dụng là bên được phép mở liên kết HTTPS của website, website phải phục vụ **Digital Asset Links** tại:

~~~text
https://notes.example.com/.well-known/assetlinks.json
~~~

Tệp JSON đại diện sẽ có cấu trúc như sau:

~~~json
[
  {
    "relation": [
      "delegate_permission/common.handle_all_urls"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "com.example.notes",
      "sha256_cert_fingerprints": [
        "REPLACE_WITH_REAL_SIGNING_CERT_SHA256_FINGERPRINT"
      ]
    }
  }
]
~~~

**Đây là mẫu cấu trúc, không phải tệp có thể đem triển khai nguyên xi**. Phải thay:

- **notes.example.com** bằng host HTTPS mà nhóm phát triển quản lý.
- **com.example.notes** bằng application ID đúng của bản ứng dụng cần xác minh.
- Giá trị trong **sha256_cert_fingerprints** bằng SHA-256 fingerprint thật của chứng thư ký ứng dụng. Bản debug và bản phát hành có thể dùng chứng thư khác nhau.

Nếu xuất bản qua **Google Play**, cần tính đến **chứng thư App Signing** mà người dùng thực sự nhận được, không tự động giả định fingerprint của upload key là fingerprint của ứng dụng sau phân phối.

Website phải phục vụ tệp đúng vị trí theo HTTPS và cấu hình liên kết phải phù hợp với manifest. Tùy nền tảng/phiên bản Android, quy trình xác minh và cài đặt **Open supported links** có thể ảnh hưởng hành vi. Hãy kiểm tra trạng thái domain verification trên thiết bị thật hoặc emulator có phiên bản Android tương ứng.

**Phân biệt dứt khoát:** một App Link được xác minh cho biết hệ thống đã liên kết **website với app**, **không** cho biết người đang mở URL được quyền đọc ghi chú 42.

## 9. Xác minh đầu vào ở ba lớp: cú pháp, tồn tại và quyền truy cập

Kiểm tra thành công **parseNoteId("42")** mới chỉ là bước đầu. Với ứng dụng ghi chú có tài khoản, cần phân biệt:

| Lớp kiểm tra | Câu hỏi | Nơi thực hiện |
| --- | --- | --- |
| **Cú pháp và phạm vi** | Chuỗi có đúng dạng ID và biểu diễn được bằng Long dương không? | Destination/ViewModel, trước khi truy vấn. |
| **Tính tồn tại** | ID có trỏ tới bản ghi hiện có không? | Repository/Room hoặc API. |
| **Xác thực** | Có phiên người dùng hợp lệ chưa? | Thành phần đăng nhập/quản lý phiên và backend. |
| **Phân quyền** | Người dùng này có được đọc ghi chú đó không? | Nguồn dữ liệu tin cậy; server bắt buộc kiểm tra với dữ liệu từ xa. |
| **Trạng thái nội dung** | Ghi chú đã xóa, đã khóa hoặc chỉ tồn tại trong cache offline? | Repository và quy tắc nghiệp vụ. |

### 9.1. Đừng coi ID tuần tự là bí mật

Giả sử hai người dùng có ghi chú **42** và **43**. Nếu hệ thống cho bất kỳ người đăng nhập nào đọc **/notes/43** chỉ vì biết ID, người dùng có thể thử tăng/giảm ID để xem dữ liệu của người khác. Đây là lỗi **kiểm soát truy cập theo đối tượng**.

**Giải pháp:** Backend phải đối chiếu đối tượng với danh tính và quyền của người đang yêu cầu. ID ngẫu nhiên/UUID làm khó đoán hơn nhưng **không thay thế kiểm tra quyền**.

### 9.2. Không làm rò rỉ sự tồn tại của ghi chú

Với ghi chú riêng tư, màn hình công khai có thể hiển thị chung một thông báo:

> Không thể mở ghi chú. Liên kết có thể không còn hiệu lực hoặc tài khoản hiện tại không có quyền truy cập.

Không nhất thiết phải tiết lộ cụ thể “ID này tồn tại nhưng thuộc người khác”. Ở tầng ứng dụng, cần phân biệt nội bộ để xử lý phù hợp nhưng phải cân nhắc thông tin trả ra cho người dùng không có quyền.

### 9.3. Nếu chưa đăng nhập

Không nên bỏ qua màn hình đăng nhập chỉ vì một deep link yêu cầu mở trực tiếp ghi chú.

~~~text
Nhận /notes/42
       │
       ▼
parseNoteId() → 42
       │
       ▼
Chưa có phiên đăng nhập?
       │
       ├── Có phiên → tải ghi chú với quyền hiện tại
       │
       └── Chưa → điều hướng đăng nhập
                       │
                       ▼
                 Đăng nhập thành công
                       │
                       ▼
                 Tiếp tục yêu cầu xem noteId=42
                       │
                       ▼
                  Kiểm tra quyền
                       │
                       ▼
                 Mở hoặc thông báo lỗi
~~~

Có thể giữ **đích cần mở sau đăng nhập** dưới dạng một **ID đã được kiểm tra cú pháp** trong SavedStateHandle hoặc thành phần điều phối phiên. Sau đăng nhập, vẫn phải kiểm tra **quyền theo tài khoản mới**. Đừng coi “đã đăng nhập” là đủ để mở mọi ghi chú.

### 9.4. Màn hình chỉ nên nhận ID; ViewModel truy vấn dữ liệu

Trong ứng dụng có Room/Flow, ViewModel có thể nhận argument từ **SavedStateHandle** được gắn với destination, kiểm tra ID và truy vấn qua repository:

~~~kotlin
sealed interface NoteDetailUiState {
    data object Loading : NoteDetailUiState
    data object InvalidLink : NoteDetailUiState
    data object Unavailable : NoteDetailUiState
    data class Content(val note: NoteEntity) : NoteDetailUiState
}

// Phác thảo hợp đồng: phải kiểm tra quyền của user hiện tại.
interface NoteRepository {
    fun observeAccessibleNote(id: Long): Flow<NoteEntity?>
}

class NoteDetailViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: NoteRepository
) : ViewModel() {
    private val noteId = parseNoteId(
        savedStateHandle.get<String>("noteId")
    )

    val uiState: StateFlow<NoteDetailUiState> =
        if (noteId == null) {
            MutableStateFlow(NoteDetailUiState.InvalidLink)
        } else {
            repository.observeAccessibleNote(noteId)
                .map<NoteEntity?, NoteDetailUiState> { note ->
                    if (note == null) {
                        NoteDetailUiState.Unavailable
                    } else {
                        NoteDetailUiState.Content(note)
                    }
                }
                .stateIn(
                    scope = viewModelScope,
                    started = SharingStarted.WhileSubscribed(5_000L),
                    initialValue = NoteDetailUiState.Loading
                )
        }
}
~~~

Đây là **đoạn kiến trúc minh họa**, không phải một file độc lập có thể chạy ngay: cần các import **SavedStateHandle**, ViewModel, Flow/map/stateIn, **NoteEntity**, dependency injection và triển khai repository. Ví dụ dùng **data object** theo cú pháp Kotlin hiện đại; nếu dự án ở phiên bản Kotlin không hỗ trợ, có thể dùng **object**.

Với API thật, **observeAccessibleNote** cần phân biệt tình trạng **loading, offline, lỗi máy chủ** và **không có quyền** theo hợp đồng dịch vụ; một Flow chỉ trả **null** không đủ để làm rõ mọi trường hợp. Đồng thời, Room cache cần gắn với tài khoản đúng, không vô tình lộ ghi chú được lưu của tài khoản trước trên cùng thiết bị.

## 10. Lưu trữ và đồng bộ offline không thay đổi quy tắc phân quyền

Ứng dụng của bài học có thể lưu ghi chú bằng **Room**, dùng **Flow** phát dữ liệu tới ViewModel và **WorkManager** đồng bộ khi có mạng.

~~~text
Deep link /notes/42
        │
        ▼
Validation ID
        │
        ▼
ViewModel kiểm tra phiên & phân quyền
        │
        ▼
Repository theo tài khoản hiện tại
        │
        ├── Room cache được phép xem ──► Flow ──► Compose
        │
        └── API xác thực / đồng bộ
                  │
                  ▼
             Room cập nhật
                  │
                  ▼
               Flow mới
~~~

**Lưu ý thiết kế:**

- Nếu đã có bản cache **được phép xem** và ứng dụng ở chế độ offline, bạn có thể hiển thị bản lưu với thông báo **“Đang xem dữ liệu trên thiết bị”**. Quy tắc này phải phù hợp yêu cầu bảo mật và chính sách đăng xuất.
- Nếu chưa có dữ liệu, không nên báo “Không tồn tại” ngay lập tức khi mạng đang lỗi; hãy tách **chưa tải được** khỏi **đã xác định không tồn tại**.
- Nếu mở từ link của tài khoản A trong khi thiết bị đang đăng nhập B, không được lấy một bản ghi từ cache của A để hiển thị cho B. Cần phân tách cache/phiên theo chủ thể.
- Một WorkManager Worker có thể đồng bộ bản ghi khi mạng trở lại, nhưng **Worker không cấp quyền mở ghi chú** và không nên điều hướng UI trực tiếp.
- Khi nội dung bị xóa hoặc thu hồi quyền trên server, repository cần chính sách cập nhật/xóa cache phù hợp; lưu offline không có nghĩa quyền truy cập tồn tại vĩnh viễn.

## 11. Kiểm thử deep link bằng adb

Các lệnh bên dưới dùng **adb** trong Android SDK với một thiết bị/emulator đã được kết nối. Thay package và host của ví dụ nếu dự án dùng tên khác.

### 11.1. Gửi Intent đến đúng package

~~~bash
adb shell am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d "https://notes.example.com/notes/42" -p com.example.notes
~~~

Với dữ liệu demo, ID **42** sẽ mở ghi chú **Học Compose** khi Intent được nhận và deep-link pattern khớp. Thao tác này kiểm tra định tuyến tới package/destination, **không chứng minh domain đã verified** vì lệnh đã chỉ định package đích.

Thử lần lượt các URL:

~~~bash
adb shell am start -W -a android.intent.action.VIEW -d "https://notes.example.com/notes/1" -p com.example.notes
adb shell am start -W -a android.intent.action.VIEW -d "https://notes.example.com/notes/0" -p com.example.notes
adb shell am start -W -a android.intent.action.VIEW -d "https://notes.example.com/notes/-5" -p com.example.notes
adb shell am start -W -a android.intent.action.VIEW -d "https://notes.example.com/notes/abc" -p com.example.notes
adb shell am start -W -a android.intent.action.VIEW -d "https://notes.example.com/notes/9223372036854775808" -p com.example.notes
adb shell am start -W -a android.intent.action.VIEW -d "https://notes.example.com/notes/999" -p com.example.notes
~~~

**Kỳ vọng:** Các ID không đúng cú pháp nhận UI **Liên kết không hợp lệ** nếu URL khớp route; **999** qua cú pháp nhưng không có dữ liệu demo, nên nhận UI **Không thể mở ghi chú**. Nếu URL không khớp pattern, kết quả có thể là không tìm thấy destination hoặc Intent không được điều hướng như mong đợi; không được giả định mọi URL dưới pathPrefix đều chuyển thành màn hình lỗi của note destination.

### 11.2. Thử nhận liên kết như người dùng thực tế

Không truyền **-p**:

~~~bash
adb shell am start -W -a android.intent.action.VIEW -d "https://notes.example.com/notes/42"
~~~

Trong cấu hình ví dụ, tên miền chưa có Digital Asset Links do bạn kiểm soát nên thiết bị có thể mở trình duyệt hoặc trình chọn ứng dụng thay vì ứng dụng mẫu. Để kiểm tra App Links thật, triển khai tệp **assetlinks.json** cho host thật, cài đúng bản ứng dụng đã ký rồi kiểm tra domain verification và mục **Open supported links** trên thiết bị.

Trên những phiên bản Android có lệnh phù hợp, có thể tham khảo:

~~~bash
adb shell pm get-app-links com.example.notes
~~~

Kết quả lệnh, trạng thái xác minh và khả năng mở mặc định phụ thuộc phiên bản Android, chứng thư, cấu hình tên miền và cài đặt thiết bị. Đừng lấy một lệnh mở thành công với **-p** làm bằng chứng App Links production đã hoàn tất.

### 11.3. Thử URI không khớp

~~~bash
adb shell am start -W -a android.intent.action.VIEW -d "http://notes.example.com/notes/42" -p com.example.notes
adb shell am start -W -a android.intent.action.VIEW -d "https://evil.example.com/notes/42" -p com.example.notes
adb shell am start -W -a android.intent.action.VIEW -d "https://notes.example.com/notes/42/extra" -p com.example.notes
adb shell am start -W -a android.intent.action.VIEW -d "https://notes.example.com/notes/" -p com.example.notes
~~~

Với manifest và NavGraph trong bài, **http**, host khác hoặc URL thiếu/hơn thành phần bắt buộc không được xem là liên kết hợp lệ để tự động mở một ghi chú. Một số URI có thể bị filter chặn trước khi đến app; một số có thể đến Activity do **pathPrefix** nhưng không khớp deep-link pattern của Navigation. Ứng dụng nên không crash và không cố lấy số bằng cách đoán từ URL sai.

**Lưu ý:** Lệnh adb có thể báo lỗi nếu không có Activity thích hợp. Đó là kết quả kiểm thử định tuyến, không nhất thiết là lỗi code xử lý tham số. Kiểm tra Logcat và trạng thái app nếu cần, nhưng tránh ghi token hay nội dung ghi chú thật ra log.

## 12. Ma trận kiểm thử chức năng và bảo mật

| Tình huống | Đầu vào | Kết quả cần xác minh |
| --- | --- | --- |
| Mở nội bộ | Nhấn nút ghi chú **42** trong danh sách. | Mở cùng màn hình chi tiết, không bỏ qua validator. |
| Deep link hợp lệ | **/notes/42** | Destination nhận ID 42, dữ liệu được kiểm tra và hiển thị. |
| ID bằng 0 | **/notes/0** | Hiển thị lỗi liên kết; không truy vấn ID 0. |
| ID âm | **/notes/-5** | Hiển thị lỗi liên kết; không crash. |
| Ký tự lạ | **/notes/abc** | Hiển thị lỗi liên kết; không dùng **toLong()** ép kiểu. |
| Số quá lớn | **/notes/9223372036854775808** | Bị từ chối; không gây NumberFormatException. |
| ID hợp lệ nhưng thiếu dữ liệu | **/notes/999** | Thông báo không thể mở; không giả định lỗi cú pháp. |
| Không có đoạn ID | **/notes/** | Không khớp route; app không cố mở ghi chú mặc định. |
| Sai scheme/host | **http** hoặc domain khác | Không được chấp nhận như deep link HTTPS đã khai báo. |
| Path thừa | **/notes/42/extra** | Không mở nhầm ghi chú 42 bằng cách cắt path tùy tiện. |
| Không đăng nhập | Link đến ghi chú riêng tư | Chuyển tới đăng nhập hoặc phản hồi theo chính sách; không lộ nội dung. |
| Không có quyền | ID tồn tại nhưng thuộc tài khoản khác | Backend từ chối; UI không tiết lộ dữ liệu riêng tư. |
| Xoay màn hình | Mở ghi chú rồi xoay | Destination/ID phù hợp được khôi phục; không gọi điều hướng mới chỉ vì recomposition. |
| Mạng gián đoạn | ID hợp lệ nhưng API không phản hồi | Giữ trạng thái loading/offline/error; không coi mất mạng là ID sai. |
| Cập nhật dữ liệu nền | WorkManager đồng bộ ghi chú | Flow làm UI cập nhật khi dữ liệu thay đổi; không tự mở thêm route. |

### Thực hiện theo một quy trình lặp lại

1. Cài ứng dụng demo với đúng application ID.
2. Kiểm thử **điều hướng nội bộ** trước để xác nhận NavGraph và màn hình chi tiết hoạt động.
3. Gửi Intent hợp lệ bằng **-p**, kiểm tra route argument thực sự nhận được.
4. Gửi lần lượt các giá trị không hợp lệ và ghi lại lỗi UI, không dựa vào ảnh màn hình đơn lẻ.
5. Dùng một ID đúng định dạng nhưng không tồn tại để xác minh phân biệt **validation** với **lookup**.
6. Trong bản có tài khoản, kiểm thử **có quyền / không có quyền / chưa đăng nhập** bằng các tài khoản thử riêng.
7. Xoay màn hình, nhấn Back, khởi động lạnh và mở lại từ link khi ứng dụng đã đang chạy.
8. Sau cùng, kiểm tra **verified App Links** qua host thật với Digital Asset Links và đúng chứng thư.

## 13. Những lỗi thường gặp

### Lỗi A — Coi argument là Long hợp lệ ngay khi nhận

~~~kotlin
val noteId = backStackEntry.arguments!!
    .getString("noteId")!!
    .toLong()
~~~

Nếu argument thiếu, chứa chữ hoặc vượt phạm vi, mã có thể crash. **Khắc phục:** dùng validator trả null, hiển thị trạng thái lỗi phù hợp.

### Lỗi B — Tự cắt URL bằng chuỗi

~~~kotlin
val noteId = intent.data.toString().substringAfterLast("/")
~~~

Mã này không xác minh scheme/host/path, có thể lấy nhầm đoạn cuối hoặc chấp nhận URI lạ. **Khắc phục:** dùng intent-filter, NavGraph deep link pattern và kiểm tra chính giá trị argument.

### Lỗi C — Chỉ kiểm tra ID dương rồi bỏ qua quyền

Nếu server trả dữ liệu mọi ID bất kể chủ sở hữu, ứng dụng không an toàn. **Khắc phục:** xác thực phiên và thực thi phân quyền tại nguồn dữ liệu tin cậy, không chỉ trong Compose.

### Lỗi D — Dùng query parameter làm cờ cấp quyền

~~~text
https://notes.example.com/notes/42?canRead=true
~~~

Đây là dữ liệu do người gửi URL có thể tự chỉnh. **Khắc phục:** mọi quyền được quyết định qua backend/quy tắc chia sẻ thật. Một token chia sẻ nếu có phải được thiết kế và xác thực như một cơ chế bảo mật riêng, không phải Boolean trên URL.

### Lỗi E — Thấy autoVerify là nghĩ App Links đã hoàn tất

Manifest không thể tự tạo **assetlinks.json** hoặc chứng minh ứng dụng sở hữu domain. **Khắc phục:** cấu hình Digital Asset Links trên website thực, kiểm tra trạng thái xác minh và chứng thư bản phát hành.

### Lỗi F — Chuyển tất cả lỗi thành “Không tìm thấy”

Không phân biệt **ID sai**, **đang offline**, **hết phiên đăng nhập**, **không có quyền** và **bản ghi đã bị xóa** khiến người dùng không biết hành động tiếp theo. **Khắc phục:** phân loại lỗi nội bộ, phản hồi UI vừa đủ thông tin mà không làm lộ sự tồn tại của ghi chú riêng tư.

### Lỗi G — Điều hướng lại trong mỗi lần recomposition

~~~kotlin
@Composable
fun IncorrectRoute(navController: NavHostController, noteId: Long) {
    navController.navigate("note/" + noteId)
}
~~~

Thân composable có thể thực thi nhiều lần, dẫn tới nhiều phần tử back stack. **Khắc phục:** điều hướng trong callback sự kiện hoặc effect có điều kiện/key và cơ chế tiêu thụ rõ, không gọi **navigate()** vô điều kiện khi Compose dựng UI.

### Lỗi H — Giữ link riêng tư trong log hoặc phân tích hành vi

URL có thể xuất hiện trong lịch sử trình duyệt, dịch vụ chia sẻ, log hệ thống hoặc analytics. **Khắc phục:** không đưa token nhạy cảm vào query/path nếu không có thiết kế bảo mật phù hợp; khi ghi log chẩn đoán, hạn chế ID và dữ liệu người dùng theo chính sách riêng tư.

## 14. Bài tập thực hành

### Bài 1 — Đánh giá tham số

Với **parseNoteId** ở mục 5, hãy xác định giá trị trả về của các đầu vào độc lập:

~~~text
"1"
"42"
"0"
"0042"
"-1"
"5.5"
"9223372036854775807"
"9223372036854775808"
null
~~~

Giải thích vì sao kiểm tra regex không thay thế bước **toLongOrNull()**.

### Bài 2 — Phân biệt lỗi định tuyến và lỗi nội dung

Người dùng mở ba URL:

1. **https://notes.example.com/notes/abc**
2. **https://notes.example.com/notes/999**
3. **https://notes.example.com/notes/**

Giả sử ID 999 không có trong repository. Hãy mô tả tình huống nào đi tới destination **note/{noteId}** rồi bị validator từ chối, tình huống nào đi tới destination nhưng không tìm thấy ghi chú, và tình huống nào không khớp route yêu cầu ID.

### Bài 3 — Bảo vệ ghi chú riêng tư

Người A sở hữu ghi chú 42, người B đang đăng nhập trên thiết bị. Người B nhận được link **/notes/42**. Hãy vẽ các bước từ kiểm tra ID tới truy vấn API và UI. Giải thích tại sao **App Links verified** không có nghĩa B được phép xem nội dung.

### Bài 4 — Mở sau khi đăng nhập

Người dùng chưa đăng nhập mở **/notes/73**. Ứng dụng chuyển tới màn hình đăng nhập. Hãy thiết kế cách lưu **noteId đã được xác minh cú pháp** để tiếp tục sau khi đăng nhập, đồng thời bảo đảm kiểm tra quyền lần nữa. Cho biết điều gì xảy ra nếu tài khoản vừa đăng nhập không có quyền.

### Bài 5 — Kiểm thử Android App Links

Với tên miền thực và application ID của dự án, hãy lập danh sách kiểm tra cho manifest, **assetlinks.json**, SHA-256 fingerprint bản ký, trạng thái xác minh trên thiết bị và hai chế độ gửi Intent (có/không có **-p**). Nêu lý do một lần chạy adb thành công với **-p** không chứng minh App Links đã được xác minh.

### Bài 6 — Offline-first

Người dùng mở link ghi chú 42 khi không có mạng. Trên thiết bị có bản Room cache thuộc tài khoản hiện tại; bản ghi ở server có thể đã bị cập nhật hoặc thu hồi quyền. Hãy đề xuất trạng thái UI, chính sách truy cập cache và cách WorkManager đồng bộ sau khi mạng trở lại. Phân biệt **không tải được** với **không tồn tại**.

### Gợi ý tự đối chiếu

| Bài 1: Input | Kết quả |
| --- | --- |
| **"1"** | **1L** |
| **"42"** | **42L** |
| **"0"**, **"0042"**, **"-1"**, **"5.5"**, **null** | **null** |
| **"9223372036854775807"** | **Long.MAX_VALUE** |
| **"9223372036854775808"** | **null**, vì vượt giới hạn Long |

- **Bài 2:** **abc** có thể khớp path pattern, nhưng validator từ chối; **999** có cú pháp hợp lệ nhưng lookup không tìm thấy; URL kết thúc tại **/notes/** không cung cấp segment bắt buộc nên không khớp route **note/{noteId}**.
- **Bài 3:** ID 42 hợp lệ không phải quyền. Backend phải đối chiếu B với quyền của ghi chú; không cho B đọc dữ liệu của A. Có thể hiển thị thông báo chung **Không thể mở ghi chú** để tránh lộ thông tin.
- **Bài 4:** giữ đích chờ an toàn, không giữ một URL bất kỳ chưa xác minh để tự điều hướng lại; sau đăng nhập phải kiểm tra quyền theo tài khoản mới.
- **Bài 5:** kiểm tra đúng domain, HTTPS, intent-filter, tệp Digital Asset Links, package, fingerprint và trạng thái hệ thống. **-p** chỉ định đích ứng dụng nên bỏ qua phần quan trọng của thử nghiệm mở URL như người dùng.
- **Bài 6:** nếu chính sách bảo mật cho phép, hiển thị cache với nhãn **Dữ liệu đã lưu trên thiết bị**; kiểm tra quyền khi có thể và cập nhật qua repository/Room. Không tự kết luận ghi chú đã xóa chỉ vì kết nối hiện tại lỗi.

## 15. Checklist trước khi phát hành

Trước khi phát hành ứng dụng lên Google Play, kiểm tra:

- [ ] Domain HTTPS là domain do nhóm phát triển kiểm soát; không để tên miền ví dụ trong manifest.
- [ ] Intent-filter chỉ nhận các scheme/host/path thật sự cần thiết.
- [ ] Navigation Compose có route pattern và **navDeepLink** tương ứng.
- [ ] Tham số từ deep link được kiểm tra cú pháp, giới hạn kiểu và xử lý null.
- [ ] Không mở nội dung khi repository chưa xác nhận quyền truy cập phù hợp.
- [ ] Có UI an toàn cho liên kết sai, bản ghi không có sẵn, chưa đăng nhập, lỗi mạng và offline.
- [ ] App Links được kiểm tra với chứng thư đúng của bản phân phối qua Google Play.
- [ ] Xoay màn hình, thao tác Back và mở link khi ứng dụng đang chạy không tạo điều hướng lặp ngoài ý muốn.
- [ ] Dữ liệu qua Room/Flow và WorkManager không làm lộ cache từ tài khoản khác.
- [ ] Không ghi URL chứa dữ liệu riêng tư hoặc token vào log/analytics tùy tiện.

## 16. Ghi nhớ

**Mở được một deep link không có nghĩa tham số hợp lệ; tham số hợp lệ không có nghĩa dữ liệu tồn tại; dữ liệu tồn tại không có nghĩa người dùng được phép xem.** Tách ba lớp kiểm tra này là nguyên tắc quan trọng nhất của bài.

Trong Android dùng Kotlin và Jetpack Compose, hãy kết hợp **intent-filter**, **Navigation Compose**, hàm kiểm tra tham số và **ViewModel/repository** để đưa người dùng từ URL đến nội dung đúng mà không làm ứng dụng crash. **Android App Links** giúp xác minh quan hệ tên miền–ứng dụng, nhưng xác thực và phân quyền vẫn là trách nhiệm của hệ thống dữ liệu. Với ứng dụng ghi chú có Room, Flow và WorkManager, hãy kiểm thử cả khi mất mạng, khi dữ liệu không có trong cache và khi quyền truy cập thay đổi. Đó là nền tảng cho điều hướng tin cậy, kiểm thử trên thiết bị và phát hành an toàn qua Google Play.
