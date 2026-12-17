# Mở ứng dụng khác bằng intent tường minh và ngầm định

Một ứng dụng Android không phải tự triển khai mọi chức năng. Trong ứng dụng ghi chú viết bằng **Kotlin và Jetpack Compose**, người dùng có thể muốn mở một liên kết bằng trình duyệt, chia sẻ nội dung sang ứng dụng nhắn tin, gửi email, xem vị trí trên bản đồ hoặc chuyển đến một màn hình của ứng dụng đối tác. Android sử dụng **Intent** để mô tả yêu cầu đó và giúp một **Activity** phù hợp thực hiện.

Tuy cùng gọi `startActivity(...)`, việc mở một Activity **đã biết chính xác tên thành phần** và việc đề nghị hệ thống tìm **một ứng dụng có khả năng xử lý** khác nhau đáng kể về cách định tuyến, bảo mật, tính tương thích và hành vi Back stack. Nhầm lẫn hai kiểu có thể khiến ứng dụng crash khi người dùng chưa cài ứng dụng đích, mở sai handler hoặc chia sẻ dữ liệu không đúng đối tượng.

Bài **“Mở ứng dụng khác bằng intent tường minh và ngầm định”** thuộc chương **Activity và task stack** của lộ trình **Android Application Development**. Bài sử dụng Kotlin, Jetpack Compose, ViewModel/Flow, Room và bối cảnh đồng bộ WorkManager để hướng dẫn cách giao tiếp với ứng dụng khác, đồng thời giữ state của màn hình ổn định khi người dùng rời ứng dụng rồi quay về.

> **Quy tắc cốt lõi:** Dùng **explicit intent** khi bạn biết chính xác component có hợp đồng tích hợp và được phép mở; dùng **implicit intent** khi bạn chỉ biết hành động như xem URL, gửi email, chia sẻ văn bản và muốn Android chọn handler phù hợp. Bảo vệ cả hai hướng bằng kiểm tra đầu vào, xử lý lỗi và kiểm thử Back/navigation.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Giải thích `Intent`, `action`, `data URI`, `type` (MIME), `category`, `extras`, `component` và `flags`.
2. Phân biệt explicit intent, implicit intent và intent chỉ giới hạn **package**.
3. Mở Activity trong cùng ứng dụng và mở Activity công khai đã biết trong ứng dụng đối tác.
4. Dùng implicit intent để mở website, trình gọi điện, email và Android Sharesheet.
5. Xử lý khi không có ứng dụng nhận intent, có nhiều handler hoặc handler từ chối mở.
6. Dùng Activity Result API khi cần dữ liệu phản hồi, thay vì giả định `startActivity` trả kết quả.
7. Chia sẻ `content://` URI bằng quyền đọc tạm thời và không rò rỉ dữ liệu riêng tư.
8. Giải thích tác động lên Activity/task back stack, vòng đời màn hình và state Compose.
9. Hiểu vai trò của `android:exported`, intent filter và package visibility trên Android hiện đại.
10. Thiết lập các kịch bản kiểm thử thực tế cho luồng chuyển sang ứng dụng khác và quay về.

## 2. Intent là gì?

`Intent` là một đối tượng mô tả **một công việc muốn hệ thống hoặc component khác xử lý**. Với bài này, ta tập trung vào **Activity intents**. Intent không phải thông báo đảm bảo rằng công việc đã hoàn thành: nó chỉ là yêu cầu mở hoặc chuyển điều khiển cho một component.

Các thành phần phổ biến:

| Thuộc tính | Chức năng | Ví dụ |
| --- | --- | --- |
| `action` | Loại hành động muốn thực hiện | `Intent.ACTION_VIEW`, `ACTION_SEND`, `ACTION_DIAL` |
| `data` | URI của dữ liệu liên quan | `https://...`, `mailto:...`, `geo:...` |
| `type` | MIME type của dữ liệu | `text/plain`, `application/pdf` |
| `category` | Thông tin phân loại để so khớp | `CATEGORY_BROWSABLE`, `CATEGORY_DEFAULT` |
| `extras` | Giá trị bổ sung được đóng gói | `EXTRA_TEXT`, ID hoặc option được API định nghĩa |
| `component` | Component cụ thể cần mở | `ComponentName(package, ActivityClass)` |
| `flags` | Điều chỉnh hành vi mở, task và quyền URI | `FLAG_ACTIVITY_NEW_TASK`, `FLAG_GRANT_READ_URI_PERMISSION` |

Ví dụ:

```kotlin
val intent = Intent(
    Intent.ACTION_VIEW,
    Uri.parse("https://developer.android.com")
)
```

Intent này mô tả “**xem nội dung ở URL này**”, chưa chỉ rõ tên ứng dụng trình duyệt. Vì vậy đây là một **implicit intent**.

Ngược lại:

```kotlin
val intent = Intent(
    context,
    NoteDetailActivity::class.java
)
```

Intent chỉ rõ một Activity của chính ứng dụng; đây là **explicit intent**.

```mermaid
flowchart TD
    U[Người dùng nhấn nút trong Compose] --> C[Callback của màn hình]
    C --> I{Intent có component cụ thể?}
    I -- Có --> E[Explicit intent]
    I -- Không --> M[Implicit intent]
    E --> X[Android kiểm tra quyền và mở component đích]
    M --> R[Android resolve action + data + MIME + filter]
    R --> H[Handler phù hợp hoặc trình chọn ứng dụng]
    R --> F[Không có handler: cần xử lý lỗi]
```

**Phạm vi:** Activity intents dùng cho tương tác và màn hình. Đối với công việc đồng bộ bền vững khi mất mạng, ứng dụng nên dùng **WorkManager** và repository; không dùng việc khởi chạy một Activity ngoài ứng dụng để thay thế xử lý tác vụ nền.

## 3. Explicit và implicit intent khác nhau thế nào?

| Tiêu chí | Explicit intent | Implicit intent |
| --- | --- | --- |
| Xác định component | Chỉ rõ package **và class** của Activity qua `ComponentName`. | Không chỉ rõ Activity; mô tả action/data/type để Android tìm handler. |
| Điều kiện tích hợp | Phải biết component đích tồn tại và được phép mở. | Phải có ít nhất một app hỗ trợ hành động và dữ liệu. |
| Hệ thống có chọn app khác? | Không tự tìm một app khác thay thế component được chỉ định. | Có thể dùng mặc định hệ thống hoặc đưa nhiều lựa chọn. |
| Trường hợp phù hợp | Mở Activity nội bộ; tích hợp đối tác với hợp đồng component công khai. | Mở web, chia sẻ, email, bản đồ, quay số, chọn tài liệu. |
| Rủi ro điển hình | Đích chưa cài, tên class đổi, không exported hoặc cần permission. | Không có handler, handler không mong muốn, MIME/URI không khớp. |
| Quy tắc an toàn | Chỉ gọi component đã biết, kiểm tra khả năng truy cập. | Dùng action chuẩn, dữ liệu tối thiểu, để người dùng chọn khi thích hợp. |

### 3.1. Một điểm dễ nhầm: chỉ định package chưa phải explicit component

```kotlin
val intent = Intent(
    Intent.ACTION_VIEW,
    Uri.parse("https://developer.android.com")
).apply {
    setPackage("com.example.browser")
}
```

Đoạn này **giới hạn tìm handler trong package** được chỉ định nhưng **không chỉ rõ Activity class**. Nó không giống với:

```kotlin
val intent = Intent().apply {
    component = ComponentName(
        "com.example.partner",
        "com.example.partner.PublicViewerActivity"
    )
}
```

Ở ví dụ đầu, Android còn phải tìm Activity phù hợp với `ACTION_VIEW` và URI trong package. Ở ví dụ sau, component đã được chỉ rõ. Không nên ép mở một trình duyệt cụ thể nếu mục tiêu chỉ là “mở đường dẫn” và người dùng có thể dùng trình duyệt mặc định khác.

### 3.2. Không thể dùng explicit intent để vượt bảo vệ component

Biết tên class của một ứng dụng khác **không có nghĩa** bạn được mở mọi Activity của nó. Android vẫn kiểm tra các điều kiện như component đã cài, `android:exported` và các permission do ứng dụng đích yêu cầu.

Một Activity riêng tư có `android:exported="false"` thường **không thể** được ứng dụng khác mở bằng explicit intent. Việc nhập đúng `ComponentName` không làm nó trở thành công khai.

## 4. Mở Activity nội bộ bằng explicit intent

Cách dùng explicit intent phổ biến nhất là điều hướng giữa các Activity **trong chính ứng dụng**.

Giả sử `MainActivity` hiển thị danh sách ghi chú, còn `NoteDetailActivity` hiển thị chi tiết.

```kotlin
import android.content.Context
import android.content.Intent

fun openNoteDetail(
    context: Context,
    noteId: String
) {
    val intent = Intent(
        context,
        NoteDetailActivity::class.java
    ).apply {
        putExtra("note_id", noteId)
    }

    context.startActivity(intent)
}
```

Trong ví dụ này, `NoteDetailActivity` là một Activity đã định nghĩa **trong cùng module ứng dụng**, không phải tên một component bên ngoài. Khi người dùng chọn ghi chú `note-17`, caller truyền đúng ID đó.

Trong Activity đích:

```kotlin
class NoteDetailActivity : ComponentActivity() {

    override fun onCreate(
        savedInstanceState: Bundle?
    ) {
        super.onCreate(savedInstanceState)

        val noteId = intent
            ?.getStringExtra("note_id")
            ?.takeIf { it.isNotBlank() }

        if (noteId == null) {
            finish()
            return
        }

        setContent {
            NoteDetailRoute(noteId = noteId)
        }
    }
}
```

Để dùng code trên, dự án cần import `ComponentActivity`, `Bundle`, `setContent` và có `NoteDetailRoute` thực tế. **Không truyền toàn bộ Room Entity hoặc một danh sách ghi chú rất lớn qua Intent extras**; truyền ID ổn định rồi tải từ repository/Room ở đích sẽ dễ bảo trì và khôi phục hơn.

### 4.1. Khai báo Activity trong manifest

```xml
<application>
    <activity
        android:name=".NoteDetailActivity"
        android:exported="false" />
</application>
```

Đây là trích đoạn bên trong `<application>`, không phải toàn bộ `AndroidManifest.xml`. Vì Activity này chỉ phục vụ điều hướng nội bộ, không cần intent filter để app khác phát hiện, và `exported="false"` phù hợp.

**Lưu ý về Compose:** Trong ứng dụng **single-Activity** với Navigation Compose, thông thường nên chuyển màn hình nội bộ bằng NavController/route thay vì tạo thêm Activity. Explicit intent vẫn là cơ chế quan trọng khi ứng dụng thật sự có nhiều Activity hoặc cần tích hợp component ở cấp hệ điều hành.

## 5. Mở Activity của ứng dụng đối tác bằng explicit intent

Đây là tình huống **mở ứng dụng khác** bằng explicit intent đúng nghĩa: bạn biết **tên package và class** của một Activity công khai được đối tác hỗ trợ.

Giả sử ứng dụng đối tác giả định cung cấp hợp đồng:

```text
Package: com.example.partner
Activity: com.example.partner.PublicViewerActivity
Extra: note_title (String)
Yêu cầu: Activity được exported và cho phép caller mở.
```

Đây là **dữ kiện mô phỏng**, không phải tên một ứng dụng đã xác thực tồn tại trên Google Play.

Mã caller:

```kotlin
import android.content.ActivityNotFoundException
import android.content.ComponentName
import android.content.Context
import android.content.Intent

fun openPartnerViewer(
    context: Context,
    title: String,
    onUnavailable: () -> Unit
) {
    val intent = Intent().apply {
        component = ComponentName(
            "com.example.partner",
            "com.example.partner.PublicViewerActivity"
        )
        putExtra("note_title", title)
    }

    try {
        context.startActivity(intent)
    } catch (error: ActivityNotFoundException) {
        onUnavailable()
    } catch (error: SecurityException) {
        onUnavailable()
    }
}
```

Nếu app đối tác chưa cài, tên Activity đổi, bị vô hiệu hóa, không exported hoặc caller không có quyền, việc mở có thể thất bại. Khi đó hãy thông báo cho người dùng và cung cấp một đường thay thế phù hợp, thay vì crash.

### 5.1. Explicit intent liên ứng dụng chỉ nên dùng khi có hợp đồng

Không nên đoán package/class bằng cách xem một ảnh chụp code hoặc tên class trong một APK rồi coi đó là API công khai. Các Activity nội bộ của bên thứ ba có thể đổi tên giữa các phiên bản, bị bảo vệ bằng permission hoặc không phải là điểm tích hợp được hỗ trợ.

Khi mục tiêu là mở tài liệu, website hoặc chia sẻ, **implicit intent bằng action chuẩn thường bền vững hơn**. Explicit intent liên ứng dụng phù hợp khi hai bên thực sự công bố và duy trì một contract rõ ràng.

### 5.2. Mở màn hình khởi chạy của một ứng dụng đã biết

Nếu mục tiêu chỉ là đưa người dùng đến **màn hình launcher** của một app cụ thể, không nhất thiết cần biết tên class. `PackageManager.getLaunchIntentForPackage(...)` có thể trả về một Intent dùng để mở app:

```kotlin
fun openKnownAppHome(
    context: Context,
    packageName: String,
    onUnavailable: () -> Unit
) {
    val launchIntent = context.packageManager
        .getLaunchIntentForPackage(packageName)

    if (launchIntent == null) {
        onUnavailable()
        return
    }

    try {
        context.startActivity(launchIntent)
    } catch (error: ActivityNotFoundException) {
        onUnavailable()
    } catch (error: SecurityException) {
        onUnavailable()
    }
}
```

**Giới hạn:** Kết quả có thể là `null` nếu không có launchable Activity hoặc package **không hiển thị được qua package visibility**. Có app được cài nhưng không có giao diện launcher. Khi truy vấn một package biết trước, có thể cần khai báo `<queries>` trong manifest (phần 11). Đừng gọi `getLaunchIntentForPackage` rồi suy ra mọi ứng dụng đều có launcher hoặc truy vấn được.

**Không tự truyền một package name bất kỳ do dữ liệu không tin cậy đưa vào** nếu mục tiêu là tích hợp một đối tác cố định; hãy kiểm soát danh sách app đích được hỗ trợ.

## 6. Implicit intent: yêu cầu Android tìm ứng dụng phù hợp

Một implicit intent mô tả công việc mà **nhiều ứng dụng** có thể thực hiện. Android so khớp `action`, dữ liệu URI, MIME type và intent filter của các Activity có thể nhận.

```mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Ứng dụng ghi chú
    participant OS as Android
    participant H as Ứng dụng nhận
    U->>A: Nhấn Mở liên kết
    A->>OS: ACTION_VIEW + https URI
    OS->>OS: Resolve intent filters / mặc định
    alt Có handler
      OS->>H: Mở Activity được chọn
      H-->>U: Hiển thị trang web
    else Không có handler
      OS-->>A: ActivityNotFoundException
      A-->>U: Thông báo / fallback
    end
```

Nếu nhiều handler phù hợp và người dùng chưa chọn mặc định, hệ thống có thể hiển thị **trình chọn ứng dụng**. Nếu đã có mặc định hợp lệ, Android có thể mở ngay handler đó.

**Không nên coi implicit intent là lời hứa mở một ứng dụng xác định.** Ví dụ `ACTION_VIEW` với một URL có thể đưa người dùng đến trình duyệt mặc định, ứng dụng có App Link được xác minh hoặc một app được phép xử lý URI đó tùy hệ thống và cài đặt.

### 6.1. Mở website bằng ACTION_VIEW

```kotlin
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent
import android.net.Uri

fun openWebsite(
    context: Context,
    address: String,
    onUnavailable: () -> Unit
) {
    val uri = Uri.parse(address)

    // Đối với tính năng này chỉ nhận URL web.
    if (uri.scheme != "https" &&
        uri.scheme != "http"
    ) {
        onUnavailable()
        return
    }

    val intent = Intent(
        Intent.ACTION_VIEW,
        uri
    )

    try {
        context.startActivity(intent)
    } catch (error: ActivityNotFoundException) {
        onUnavailable()
    } catch (error: SecurityException) {
        onUnavailable()
    }
}
```

Gọi:

```kotlin
openWebsite(
    context = context,
    address = "https://developer.android.com",
    onUnavailable = {
        // Hiển thị thông báo phù hợp với người dùng.
    }
)
```

Đoạn kiểm tra scheme là ví dụ **allowlist sơ bộ** cho một tính năng mở web. Nếu địa chỉ lấy từ nội dung không tin cậy, cần kiểm tra thêm tính hợp lệ, giới hạn URL hoặc domain khi nghiệp vụ yêu cầu. Không dùng trực tiếp dữ liệu chưa kiểm tra để mở các scheme đặc biệt như `file:`, `content:` hoặc URI dành cho ứng dụng nội bộ.

### 6.2. Mở trình quay số bằng ACTION_DIAL

```kotlin
fun openDialer(
    context: Context,
    phoneNumber: String,
    onUnavailable: () -> Unit
) {
    val uri = Uri.fromParts(
        "tel",
        phoneNumber,
        null
    )

    val intent = Intent(Intent.ACTION_DIAL, uri)

    try {
        context.startActivity(intent)
    } catch (error: ActivityNotFoundException) {
        onUnavailable()
    } catch (error: SecurityException) {
        onUnavailable()
    }
}
```

`ACTION_DIAL` mở giao diện quay số để **người dùng tự quyết định gọi**. Nó khác `ACTION_CALL`, vốn liên quan tới việc thực hiện cuộc gọi và có yêu cầu quyền/điều kiện khác. Với ứng dụng ghi chú muốn mở số điện thoại được lưu trong ghi chú, `ACTION_DIAL` thường là lựa chọn an toàn và phù hợp hơn.

Không cần xin `CALL_PHONE` chỉ để mở trình quay số qua `ACTION_DIAL`.

### 6.3. Mở ứng dụng email bằng ACTION_SENDTO

```kotlin
fun composeEmail(
    context: Context,
    recipient: String,
    onUnavailable: () -> Unit
) {
    val uri = Uri.fromParts(
        "mailto",
        recipient,
        null
    )

    val intent = Intent(
        Intent.ACTION_SENDTO,
        uri
    )

    try {
        context.startActivity(intent)
    } catch (error: ActivityNotFoundException) {
        onUnavailable()
    } catch (error: SecurityException) {
        onUnavailable()
    }
}
```

`ACTION_SENDTO` với `mailto:` giới hạn đối tượng nhận cho các app hỗ trợ gửi email, khác với `ACTION_SEND` vốn có thể dùng cho nhiều loại ứng dụng chia sẻ.

Đoạn code chỉ điền **người nhận**; không tự động gửi email. Với subject/body hoặc nhiều recipient, xem hợp đồng `Intent` của handler, dùng `Uri.Builder`/`Uri.encode` khi xây query và kiểm tra dữ liệu để tránh đưa các ký tự đặc biệt vào URI một cách sai lệch.

### 6.4. Mở bản đồ bằng geo URI

```kotlin
fun showLocation(
    context: Context,
    latitude: Double,
    longitude: Double,
    onUnavailable: () -> Unit
) {
    if (!latitude.isFinite() ||
        !longitude.isFinite() ||
        latitude !in -90.0..90.0 ||
        longitude !in -180.0..180.0
    ) {
        onUnavailable()
        return
    }

    val uri = Uri.parse(
        "geo:0,0?q=" +
            Uri.encode(
                latitude.toString() + "," +
                    longitude.toString()
            )
    )

    val intent = Intent(
        Intent.ACTION_VIEW,
        uri
    )

    try {
        context.startActivity(intent)
    } catch (error: ActivityNotFoundException) {
        onUnavailable()
    } catch (error: SecurityException) {
        onUnavailable()
    }
}
```

`geo:` là một trong những dạng URI thường được app bản đồ hỗ trợ. Tuy nhiên, thiết bị không bắt buộc có handler bản đồ. Nếu không có, UI cần xử lý `onUnavailable`. Nếu một sản phẩm cần hỗ trợ một app bản đồ cụ thể, có thể dùng contract chính thức của nhà cung cấp đó; không giả định mọi app đều hiểu mọi biến thể `geo:`.

### 6.5. Bảng lựa chọn action thường dùng

| Nhu cầu | Intent gợi ý | Ghi chú |
| --- | --- | --- |
| Mở đường dẫn web | `ACTION_VIEW` + `https:` URI | Handler do hệ thống/người dùng chọn. |
| Mở số điện thoại để người dùng gọi | `ACTION_DIAL` + `tel:` URI | Không tự thực hiện cuộc gọi. |
| Soạn email | `ACTION_SENDTO` + `mailto:` URI | Không tự gửi email. |
| Hiển thị vị trí | `ACTION_VIEW` + `geo:` URI | Không bảo đảm có app bản đồ. |
| Chia sẻ văn bản | `ACTION_SEND`, `text/plain` | Dùng Android Sharesheet. |
| Chia sẻ file | `ACTION_SEND` + `content:` URI, MIME và quyền tạm | Không chia sẻ `file://` nội bộ. |
| Người dùng chọn tài liệu | `ActivityResultContracts.OpenDocument` | Nhận URI và xử lý permission. |
| Mở màn hình đối tác đã biết | Explicit `ComponentName` | Cần component công khai theo hợp đồng. |

## 7. Chia sẻ văn bản với Android Sharesheet

Khi người dùng bấm **Chia sẻ ghi chú**, thường không nên tự đoán họ muốn gửi qua email, ứng dụng nhắn tin hay mạng xã hội. `ACTION_SEND` kết hợp `Intent.createChooser(...)` giúp mở **Android Sharesheet**.

```kotlin
import android.content.ActivityNotFoundException
import android.content.Context
import android.content.Intent

fun shareNoteText(
    context: Context,
    title: String,
    body: String,
    onUnavailable: () -> Unit
) {
    val textToShare =
        title + "\n\n" + body

    val sendIntent = Intent(
        Intent.ACTION_SEND
    ).apply {
        type = "text/plain"
        putExtra(
            Intent.EXTRA_TEXT,
            textToShare
        )
    }

    val chooser = Intent.createChooser(
        sendIntent,
        "Chia sẻ ghi chú bằng"
    )

    try {
        context.startActivity(chooser)
    } catch (error: ActivityNotFoundException) {
        onUnavailable()
    } catch (error: SecurityException) {
        onUnavailable()
    }
}
```

`Intent.createChooser(...)` yêu cầu hiển thị giao diện lựa chọn tương ứng, thay vì ép gửi tới một app cụ thể. Nhờ đó người dùng kiểm soát **đích nhận nội dung**.

### 7.1. Share không có nghĩa nội dung đã được gửi thành công

Từ góc nhìn ứng dụng ghi chú:

1. Người dùng nhấn nút chia sẻ.
2. Android mở Sharesheet hoặc báo không có app phù hợp.
3. Người dùng chọn app.
4. App đích có thể mở bản nháp, yêu cầu đăng nhập, bị hủy hoặc gửi thất bại.

Vì vậy **không được coi `startActivity(chooser)` thành công là bằng chứng người nhận đã nhận được ghi chú**. Nếu sản phẩm có yêu cầu xác nhận giao hàng, phải có giao thức/hệ thống kiểm chứng riêng, không suy ra từ việc mở Sharesheet.

### 7.2. Bảo vệ riêng tư trước khi chia sẻ

Một ghi chú có thể chứa dữ liệu nhạy cảm. Khi tạo `EXTRA_TEXT`, chỉ chia sẻ nội dung mà người dùng **đã lựa chọn hoặc đồng ý chia sẻ**, tránh tự động đính kèm token đăng nhập, log, ID database nội bộ, metadata đồng bộ hoặc các trường không cần thiết.

UI có thể cho xem trước nội dung chia sẻ, đặc biệt khi ghi chú gồm nhiều thông tin. Sau khi chuyển sang app ngoài, bạn không còn kiểm soát hoàn toàn cách app đó lưu và chuyển tiếp dữ liệu.

## 8. Chia sẻ file đúng cách: content URI và FileProvider

Khi cần chia sẻ một file ghi chú `.txt` hoặc tài liệu xuất từ Room, **không gửi đường dẫn nội bộ của ứng dụng** như:

```text
/data/user/0/com.example.notes/files/export.txt
```

Một ứng dụng khác không thể tùy ý đọc file riêng của bạn. Không nên dùng `file://` và không cấp quyền truy cập storage rộng chỉ để chia sẻ một file.

Giải pháp phổ biến là **AndroidX FileProvider**: tạo `content://` URI đại diện cho file được phép chia sẻ và cấp quyền đọc tạm thời cho app nhận.

### 8.1. Cấu hình FileProvider trong manifest

Ví dụ app có application ID là `com.example.notes`:

```xml
<application>
    <provider
        android:name="androidx.core.content.FileProvider"
        android:authorities="com.example.notes.fileprovider"
        android:exported="false"
        android:grantUriPermissions="true">

        <meta-data
            android:name="android.support.FILE_PROVIDER_PATHS"
            android:resource="@xml/file_paths" />
    </provider>
</application>
```

Đoạn này là **trích đoạn mẫu**, chưa phải toàn bộ manifest. Tạo resource `res/xml/file_paths.xml` trong dự án thật:

```xml
<?xml version="1.0" encoding="utf-8"?>
<paths xmlns:android="http://schemas.android.com/apk/res/android">
    <cache-path
        name="exported_notes"
        path="exports/" />
</paths>
```

Chỉ thư mục con `cacheDir/exports/` được cho phép với cấu hình này. Không dùng root `path="."` rộng hơn nhu cầu khi chỉ cần chia sẻ một thư mục export nhỏ.

**Lưu ý:** Trong một dự án thật, authority nên dựa trên application ID hiện hành, tránh xung đột giữa debug/flavor/build variants. Mẫu cố định ở đây chỉ minh họa hợp đồng giữa manifest và code Kotlin, không có ý nói package `com.example.notes` đã tồn tại.

### 8.2. Tạo URI và share có quyền đọc tạm

Giả sử tầng dữ liệu/export đã tạo file `export.txt` bên trong thư mục đã được FileProvider cho phép:

```kotlin
import android.content.ClipData
import android.content.Context
import android.content.Intent
import androidx.core.content.FileProvider
import java.io.File

fun shareExportedTextFile(
    context: Context,
    exportedFile: File,
    onUnavailable: () -> Unit
) {
    val uri = FileProvider.getUriForFile(
        context,
        "com.example.notes.fileprovider",
        exportedFile
    )

    val sendIntent = Intent(
        Intent.ACTION_SEND
    ).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_STREAM, uri)
        clipData = ClipData.newUri(
            context.contentResolver,
            "Ghi chú xuất",
            uri
        )
        addFlags(
            Intent.FLAG_GRANT_READ_URI_PERMISSION
        )
    }

    try {
        context.startActivity(
            Intent.createChooser(
                sendIntent,
                "Chia sẻ tệp ghi chú"
            )
        )
    } catch (error: ActivityNotFoundException) {
        onUnavailable()
    } catch (error: SecurityException) {
        onUnavailable()
    }
}
```

Mã cần import `ActivityNotFoundException` và các API Android được dùng. `exportedFile` phải thực sự nằm trong đường dẫn `exports/` đã khai báo; `FileProvider.getUriForFile` có thể ném `IllegalArgumentException` nếu file không thuộc path cấu hình. Vì vậy tầng export cần kiểm tra và xử lý lỗi tạo file/URI trước khi mở Sharesheet.

**Nguyên tắc:** Chỉ cấp `FLAG_GRANT_READ_URI_PERMISSION` khi app nhận cần đọc. Không cấp quyền ghi nếu mục tiêu chỉ là xem hoặc chia sẻ. Không phát URI chứa dữ liệu nội bộ ngoài phạm vi người dùng đã chấp thuận.

### 8.3. Vì sao cần MIME type?

`type = "text/plain"` cho hệ thống và app nhận biết dữ liệu là văn bản. Với tài liệu PDF, có thể dùng `application/pdf` nếu file là PDF hợp lệ. Dùng `*/*` tùy tiện khiến app nhận khó xác định loại dữ liệu hoặc không xử lý đúng.

Nếu share nhiều file, thường dùng `ACTION_SEND_MULTIPLE` và `EXTRA_STREAM` chứa danh sách URI. Đồng thời cần quyền URI phù hợp cho từng file và kiểm tra số lượng/độ lớn của nội dung.

## 9. Nhận kết quả từ ứng dụng khác bằng Activity Result API

Không phải tương tác nào cũng chỉ cần **mở một Activity**. Có tình huống ứng dụng ghi chú muốn người dùng **chọn một file**, rồi đọc nội dung file đó về.

`startActivity(...)` không trả nội dung file được chọn. Cơ chế được khuyến nghị là **Activity Result API** với một `ActivityResultContract` phù hợp.

### 9.1. Chọn tài liệu bằng OpenDocument trong Compose

```kotlin
import android.content.Intent
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalContext

@Composable
fun ImportNoteButton(
    onDocumentSelected: (android.net.Uri) -> Unit,
    onPermissionError: () -> Unit
) {
    val context = LocalContext.current

    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) {
            // Chỉ cần nếu app muốn giữ quyền truy cập
            // lâu hơn phiên chọn tài liệu hiện tại.
            try {
                context.contentResolver
                    .takePersistableUriPermission(
                        uri,
                        Intent.FLAG_GRANT_READ_URI_PERMISSION
                    )
            } catch (error: SecurityException) {
                onPermissionError()
                return@rememberLauncherForActivityResult
            }

            onDocumentSelected(uri)
        }
    }

    TextButton(
        onClick = {
            launcher.launch(
                arrayOf("text/plain")
            )
        }
    ) {
        Text("Nhập ghi chú từ tệp")
    }
}
```

**Giải thích:**

- `OpenDocument` mở giao diện chọn tài liệu tương ứng, thay vì buộc người dùng có một app quản lý file cụ thể.
- `launcher.launch(arrayOf("text/plain"))` giới hạn MIME type theo nhu cầu.
- Người dùng hủy chọn → callback nhận `null`, ứng dụng không cần báo lỗi.
- Kết quả là một `content://` URI, không phải đường dẫn file có thể đọc trực tiếp bằng `File(uri.path)`.
- Nếu cần giữ quyền đọc qua các lần khởi động lại, có thể dùng `takePersistableUriPermission` **khi URI/grant hỗ trợ**. Phải xử lý `SecurityException` và có chính sách giải thích nếu không giữ quyền được.

Trong production, **không nên đọc một file lớn đồng bộ trên main thread** ngay trong callback. Hãy chuyển URI sang tầng xử lý phù hợp, đọc qua `ContentResolver.openInputStream(...)` trong coroutine trên dispatcher thích hợp, giới hạn kích thước và kiểm tra nội dung.

### 9.2. StartActivityForResult cho hợp đồng riêng

Nếu ứng dụng đối tác có một Activity **trả kết quả theo contract**, có thể dùng `ActivityResultContracts.StartActivityForResult()`.

```kotlin
@Composable
fun PartnerResultButton(
    onResult: (String) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.StartActivityForResult()
    ) { result ->
        if (result.resultCode == Activity.RESULT_OK) {
            val value = result.data
                ?.getStringExtra("selected_item")
            if (value != null) {
                onResult(value)
            }
        }
    }

    TextButton(
        onClick = {
            val intent = Intent().apply {
                component = ComponentName(
                    "com.example.partner",
                    "com.example.partner.PublicPickerActivity"
                )
            }
            launcher.launch(intent)
        }
    ) {
        Text("Chọn từ ứng dụng đối tác")
    }
}
```

Mẫu này cần import `Activity`, `ComponentName`, `Intent` và các thư viện Compose/Activity Result. **Đây là contract giả định**, không phải app có sẵn. Khi tích hợp thật phải kiểm tra component exported, tên extra, permission, trạng thái cancel, phiên bản API của đối tác và lỗi khi launcher không thể khởi chạy.

Không suy ra tất cả các Activity bên ngoài đều trả dữ liệu qua `RESULT_OK`: một trang web, trình quay số hoặc màn hình share thông thường có thể không cung cấp contract kết quả tương ứng.

## 10. Intent filters: ứng dụng nào có thể nhận implicit intent?

Phía ứng dụng nhận công bố các `<intent-filter>` trong `AndroidManifest.xml`. Ví dụ một ứng dụng ghi chú muốn nhận liên kết web đúng host của chính mình:

```xml
<activity
    android:name=".OpenSharedNoteActivity"
    android:exported="true">

    <intent-filter>
        <action android:name="android.intent.action.VIEW" />
        <category android:name="android.intent.category.DEFAULT" />
        <category android:name="android.intent.category.BROWSABLE" />
        <data
            android:scheme="https"
            android:host="notes.example.org" />
    </intent-filter>
</activity>
```

Đây là **ví dụ nhận deep link**, không phải cách tự động xác minh Android App Links. Để hệ thống ưu tiên liên kết web đã được xác minh, cần cấu hình phù hợp (chẳng hạn `android:autoVerify` và Digital Asset Links trên tên miền) theo hướng dẫn Android App Links.

### 10.1. Vai trò của ba phần trong filter

- `action`: một loại hành động mà Activity sẵn sàng xử lý.
- `category`: điều kiện phân loại; `DEFAULT` cần được tính đến khi Activity được tìm qua `startActivity` implicit.
- `data`: giới hạn URI scheme/host/path/MIME phù hợp với hợp đồng.

Android dùng quy tắc so khớp intent filter để chọn handler. Nếu không có Activity nhận phù hợp, không thể chỉ sửa `action` trong app caller để buộc handler xuất hiện.

### 10.2. android:exported và bảo mật

Khi một Activity có thể được app khác mở, phải cân nhắc rõ khả năng **exported**. Đối với ứng dụng target Android 12 (API 31) trở lên, thành phần Activity, Service hoặc BroadcastReceiver có intent filter phải khai báo rõ `android:exported`; nếu thiếu có thể gây lỗi build/install.

- Activity chỉ dùng nội bộ: thường để `android:exported="false"`.
- Activity công khai tiếp nhận liên kết hoặc contract bên ngoài: cân nhắc `android:exported="true"` và **xác minh đầu vào**.
- Không công khai một Activity chỉ vì muốn mở nó bằng explicit intent **trong cùng ứng dụng**.

**Không tin dữ liệu từ Intent nhận được.** Một app ngoài có thể tự tạo explicit intent đến một Activity đã exported, kể cả khi Intent đó không khớp filter bạn dự tính. Vì thế, tại Activity nhận hãy kiểm tra action, scheme, host, path, ID, quyền người dùng và trạng thái đăng nhập trước khi thực hiện hành động nhạy cảm.

### 10.3. Ví dụ kiểm tra URL đầu vào

```kotlin
fun extractPublicNoteId(intent: Intent?): String? {
    if (intent?.action != Intent.ACTION_VIEW) {
        return null
    }

    val uri = intent.data ?: return null

    if (uri.scheme != "https" ||
        uri.host != "notes.example.org"
    ) {
        return null
    }

    val segments = uri.pathSegments

    // Chỉ nhận /notes/<id>.
    if (segments.size != 2 ||
        segments[0] != "notes"
    ) {
        return null
    }

    val noteId = segments[1]
    return noteId.takeIf {
        it.isNotBlank() && it.length <= 100
    }
}
```

Hàm trả `null` cho đầu vào không phù hợp và chỉ nhận đường dẫn đúng cấu trúc `/notes/<id>`. Đây là **kiểm tra cú pháp**, không phải kiểm tra quyền. Sau đó repository/use case vẫn phải xác minh người dùng hiện tại có quyền xem ghi chú tương ứng.

Không thực hiện ghi/xóa dữ liệu chỉ dựa vào một ID trong deep link. Một URL do app khác gửi không phải bằng chứng rằng caller được ủy quyền.

## 11. Package visibility từ Android 11: đừng nhầm tìm thấy app với mở app

Trên Android 11 (API 30) trở lên, **package visibility** giới hạn kết quả của một số API dùng để **liệt kê hoặc truy vấn** ứng dụng đã cài. Điều này ảnh hưởng `PackageManager.queryIntentActivities(...)`, `resolveActivity(...)` hoặc `getLaunchIntentForPackage(...)` trong những tình huống phù hợp.

### 11.1. Vì sao preflight bằng resolveActivity có thể sai?

Một số code viết:

```kotlin
if (intent.resolveActivity(
        context.packageManager
    ) != null
) {
    context.startActivity(intent)
}
```

Với một số cấu hình Android 11+ và manifest, truy vấn có thể bị lọc vì package visibility; do đó kết quả `null` không phải lúc nào cũng đủ để kết luận **không thể khởi chạy**.

Với nhu cầu mở một Activity theo implicit intent phổ biến, Android cho phép **thử gọi `startActivity`** rồi bắt `ActivityNotFoundException` khi không có handler. Không cần tự kê khai khả năng nhìn thấy tất cả ứng dụng chỉ để mở một trang web hoặc Sharesheet.

### 11.2. Khi thật sự phải truy vấn trước, dùng <queries> tối thiểu

Ví dụ cần tìm package đối tác đã biết hoặc khám phá handler cho một URI cụ thể, manifest có thể khai báo:

```xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android"
    package="com.example.notes">

    <queries>
        <package android:name="com.example.partner" />

        <intent>
            <action android:name="android.intent.action.VIEW" />
            <data android:scheme="https" />
        </intent>
    </queries>

    <application>
        <!-- Các component của ứng dụng -->
    </application>
</manifest>
```

Đây là ví dụ **quyền hiển thị tối thiểu** phục vụ use case đã xác định. `<queries>` không tự cấp quyền mở Activity `exported=false`, không cấp permission riêng của đối tác, và không bảo đảm app đã được cài.

Không dùng `QUERY_ALL_PACKAGES` một cách mặc định. Khả năng truy vấn toàn bộ ứng dụng là nhạy cảm và có chính sách hạn chế khi phát hành qua Google Play; hãy chỉ kê khai những package/action cần thiết cho chức năng thật sự.

### 11.3. Android không có danh sách handler cố định

Một thiết bị có thể có:

- Không có app email;
- Nhiều trình duyệt;
- Một app bản đồ xử lý `geo:`;
- Một app ghi chú khác có thể xử lý `text/plain`;
- App được cài nhưng Activity đích bị tắt hoặc không exported.

Vì thế **đừng kiểm thử chỉ trên một emulator có các app hệ thống mặc định**. Thử môi trường có/không có handler tương ứng; khi không có, người dùng phải nhận được một thông báo có ích.

## 12. Task và back stack khi mở ứng dụng khác

**Task** là một tập các Activity liên quan đến hành trình người dùng; **back stack** ghi nhận các Activity theo thứ tự để hệ thống xử lý thao tác Back. Thông thường, một Activity mới được mở sẽ xuất hiện trên cùng task hiện tại, nhưng **launch mode**, `taskAffinity`, intent flags và cách app đích xử lý có thể thay đổi hành vi đó.

### 12.1. Tình huống đơn giản

Ứng dụng ghi chú có:

```text
Task đang hoạt động:
MainActivity (danh sách)
    → NoteDetailActivity (chi tiết)
        → BrowserActivity (mở URL)
```

Nếu browser Activity được thêm vào cùng task theo hành vi thông thường, thao tác **Back** từ browser sẽ đưa người dùng trở lại chi tiết. Tuy nhiên, nhiều ứng dụng ngoài có cách tổ chức task riêng, nên không thể suy luận chắc chắn rằng mọi browser mở trong cùng back stack như trên.

```mermaid
sequenceDiagram
    participant N as Notes Activity
    participant OS as Android task manager
    participant B as Browser Activity
    N->>OS: ACTION_VIEW https URL
    OS->>B: Mở Activity đích
    Note over N: onPause và có thể onStop
    B->>OS: Back / hoàn thành
    OS->>N: Có thể quay lại Activity trước
    Note over N: onStart/onResume khi được đưa lên trước
```

### 12.2. Khi nào ứng dụng trước bị dừng?

Khi Activity khác che kín màn hình, Activity của ứng dụng ghi chú thường nhận `onPause()` và sau đó có thể `onStop()`. Nó không nhất thiết bị hủy ngay. Nhưng nếu hệ thống thiếu bộ nhớ, tiến trình có thể bị hủy trong thời gian ứng dụng ở nền.

Vì vậy:

- Nội dung đã lưu nên nằm trong Room/repository.
- Bản nháp quan trọng cần chiến lược persistence phù hợp.
- ViewModel giúp giữ state qua một số thay đổi cấu hình nhưng không bảo đảm sống qua process death.
- `SavedStateHandle`/`rememberSaveable` dành cho state nhỏ cần khôi phục theo cơ chế Android.
- Không dựa vào sự tồn tại của Activity cũ khi trở lại từ app ngoài.

### 12.3. Tránh dùng flags để “sửa” Back một cách mù quáng

Các flags như `FLAG_ACTIVITY_NEW_TASK`, `FLAG_ACTIVITY_CLEAR_TOP` và `FLAG_ACTIVITY_SINGLE_TOP` thay đổi cách Activity được tạo hoặc tìm lại. Chúng không phải những “tùy chọn nên thêm cho mọi intent”.

`FLAG_ACTIVITY_NEW_TASK` có thể cần khi bắt đầu Activity từ một `Context` không phải Activity, và nó có thể ảnh hưởng cách task được chọn. Khi code nằm trong UI Compose gắn với Activity hiện tại, thường không cần tự thêm cờ này.

Đừng dùng `CLEAR_TOP`/`NEW_TASK` chỉ để “tránh nhiều Activity” nếu chưa hiểu task đang có và contract của app đích. Kiểm tra Back, Recents, Home và việc mở ứng dụng từ launcher trên thiết bị thật.

### 12.4. Back và Up khác nhau về ý nghĩa

- **System Back** đưa người dùng trở lại theo lịch sử tương tác/task; Android có thể dùng cử chỉ Back.
- **App bar Up** là điều hướng trong cấu trúc phân cấp của chính ứng dụng.

Khi đang ở một app ngoài được mở qua implicit intent, ứng dụng ghi chú không điều khiển nút Up hoặc cách app ngoài xử lý Back. Không tự giả định một callback `onResume` trong ghi chú chứng minh người dùng đã hoàn tất thao tác ngoài ứng dụng.

Trên Android 12 trở lên, hành vi Back từ **root launcher Activity** có khác biệt so với các phiên bản cũ: hệ thống thường đưa task về nền thay vì finish Activity. Vì vậy, mọi kiểm thử back stack nên ghi rõ phiên bản Android và tình huống task.

## 13. Thiết kế luồng Compose → Intent → quay về app

Trong kiến trúc single-Activity và Compose, để một component dùng chung chỉ biết **ý định người dùng**, không phải package cụ thể:

```kotlin
data class NoteUi(
    val id: String,
    val title: String,
    val body: String,
    val referenceUrl: String?
)

@Composable
fun NoteExternalActions(
    note: NoteUi,
    onOpenLink: (String) -> Unit,
    onShare: (NoteUi) -> Unit
) {
    Row {
        note.referenceUrl?.let { url ->
            TextButton(
                onClick = { onOpenLink(url) }
            ) {
                Text("Mở liên kết")
            }
        }

        TextButton(
            onClick = { onShare(note) }
        ) {
            Text("Chia sẻ")
        }
    }
}
```

Đoạn này cần import `Composable`, `Row`, `Text` và `TextButton`. Component không tự gọi `startActivity`, dễ Preview/test với dữ liệu giả.

Route/boundary của Android có thể kết nối:

```kotlin
@Composable
fun NoteDetailRoute(
    note: NoteUi,
    onExternalUnavailable: () -> Unit
) {
    val context = LocalContext.current

    NoteExternalActions(
        note = note,
        onOpenLink = { url ->
            openWebsite(
                context = context,
                address = url,
                onUnavailable = onExternalUnavailable
            )
        },
        onShare = { current ->
            shareNoteText(
                context = context,
                title = current.title,
                body = current.body,
                onUnavailable = onExternalUnavailable
            )
        }
    )
}
```

`LocalContext.current` thuộc Compose UI platform. Handler của UI có thể chuyển lỗi thành Snackbar hoặc trạng thái phản hồi phù hợp. Đừng tự lưu một biến `openedExternalApp = true` trong repository chỉ vì gọi `startActivity` không ném exception; việc mở thành công chưa chứng minh người dùng đã xem hoặc chia sẻ hoàn tất.

### 13.1. ViewModel và Room giữ phần nghiệp vụ

Một kiến trúc thường thấy:

```mermaid
flowchart LR
    DB[(Room)] --> R[Repository Flow]
    R --> VM[ViewModel StateFlow]
    VM --> UI[Compose Screen]
    UI -- "Nhấn Mở / Chia sẻ" --> ROUTE[Android-aware Route]
    ROUTE --> OS[Intent / Activity Result API]
    OS --> APP[Ứng dụng ngoài]
    APP --> OS
    OS --> ROUTE
    WM[WorkManager] --> R
```

- **Room** giữ dữ liệu ghi chú, draft, trạng thái sync.
- **ViewModel** cung cấp `StateFlow` và xử lý hành động nghiệp vụ.
- **Compose** hiển thị và phát callback.
- **Route/UI boundary** chuẩn bị `Intent` hoặc `ActivityResultLauncher`.
- **WorkManager** giải quyết sync nền cần tiếp tục khi Activity không còn foreground.

Trách nhiệm tách biệt giúp test UI không cần cài một trình duyệt cụ thể, còn xử lý deep link hoặc activity result có thể được test riêng.

### 13.2. Không gọi startActivity trực tiếp trong thân composition

Sai hướng:

```kotlin
@Composable
fun BadExternalScreen(context: Context) {
    // Sai: chạy mỗi khi Composable được gọi/recompose.
    context.startActivity(
        Intent(
            Intent.ACTION_VIEW,
            Uri.parse("https://developer.android.com")
        )
    )
}
```

Compose có thể recompose nhiều lần, dẫn đến việc mở app ngoài lặp lại. Hãy gọi khi **người dùng nhấn nút** hoặc thông qua effect có key và cơ chế tiêu thụ sự kiện được thiết kế cẩn thận. Với thao tác người dùng trực tiếp, callback `onClick` là phương án đơn giản nhất.

## 14. Bảo mật khi gửi và nhận Intent

Intent vượt ranh giới ứng dụng là một **ranh giới tin cậy**. Không được mặc định bên nhận/bên gửi là một ứng dụng tử tế hoặc luôn tuân thủ hợp đồng của bạn.

### 14.1. Khi gửi Intent ra ngoài

- **Không gửi dữ liệu nhạy cảm** nếu chưa có sự đồng ý hoặc nhu cầu rõ ràng.
- Kiểm tra scheme/host trước khi mở URL đến từ người dùng hoặc remote data.
- Không đặt access token, refresh token hoặc credentials vào URI query/extras gửi cho app khác.
- Khi chia sẻ file, dùng `content://` URI và quyền đọc tạm thời đúng phạm vi.
- Không dùng explicit intent để mở Activity không công khai hoặc không có contract.
- Không tin rằng một handler được cài hôm nay vẫn còn tồn tại sau khi người dùng uninstall/update app.
- Nếu tính năng phải dùng app đối tác cụ thể, quản lý version/capability theo hợp đồng của đối tác thay vì đoán.
- Không tự khởi chạy service nền bằng implicit intent: đó không phải use case an toàn của bài học.

### 14.2. Khi nhận Intent từ ứng dụng khác

- Kiểm tra `intent.action`, `data.scheme`, `data.host`, path và MIME trước khi xử lý.
- Kiểm tra giá trị extras, giới hạn độ dài/kích thước và enum cho phép.
- Phân biệt **tính hợp lệ cú pháp** với **quyền truy cập dữ liệu**.
- Không cho một deep link chỉ định đường dẫn file nội bộ hoặc một hành động xóa mà không xác thực.
- Không coi `exported=true` là bằng chứng các caller đáng tin.
- Không chuyển tiếp nguyên một Intent không tin cậy sang component đặc quyền mà không kiểm tra.

### 14.3. Không tùy tiện sửa task flags của app ngoài

Thao tác ép tạo task mới hoặc clear task có thể làm người dùng mất ngữ cảnh và gây hành vi Back khó dự đoán. Chỉ dùng flags khi yêu cầu nghiệp vụ và hành vi hệ thống thật sự đòi hỏi; luôn kiểm thử hành vi của cả hai ứng dụng.

## 15. Xử lý lỗi và phản hồi người dùng

Những tình huống lỗi cần chuẩn bị:

| Tình huống | Biểu hiện | Cách xử lý |
| --- | --- | --- |
| Không có browser/app map/email | `ActivityNotFoundException` hoặc không có handler phù hợp | Thông báo ngắn; cung cấp fallback nếu có. |
| Explicit Activity không exported | `SecurityException` hoặc không thể mở | Dừng, không thử vượt bảo vệ; kiểm tra contract. |
| App đối tác chưa cài | Launcher intent `null` hoặc activity không tìm thấy | Thông báo và cung cấp lựa chọn khác. |
| URL không hợp lệ | URI scheme sai, host thiếu, payload xấu | Từ chối trước khi mở; không truyền nguyên dữ liệu không tin cậy. |
| File ngoài path của FileProvider | `IllegalArgumentException` khi lấy URI | Xác minh file export và cấu hình provider. |
| Người dùng hủy chọn tài liệu | Callback `uri = null` | Không thay đổi dữ liệu; có thể bỏ qua thông báo lỗi. |
| URI không có quyền đọc lâu dài | `SecurityException` khi persist/read | Hướng dẫn chọn lại hoặc xử lý quyền theo contract. |
| App ngoài không gửi result | Không có `RESULT_OK` | Không kết luận tác vụ thành công khi chỉ quay lại màn hình. |
| App ghi chú bị hủy khi ra nền | ViewModel trong RAM không còn | Khôi phục từ Room/saved state theo nhu cầu. |

Đừng dùng `catch (Exception)` rồi lặng lẽ bỏ mọi lỗi; hãy phân loại những trường hợp dự kiến, giữ log kỹ thuật có kiểm soát và phản hồi dễ hiểu cho người dùng. Nếu bắt lỗi chung ở boundary cuối cùng, vẫn cần tránh nuốt cancellation của coroutine trong luồng bất đồng bộ.

## 16. Kiểm thử luồng liên ứng dụng trên emulator và thiết bị

### 16.1. Các kịch bản tối thiểu

| Ca kiểm thử | Điều kiện | Kỳ vọng |
| --- | --- | --- |
| A | Mở `https://developer.android.com` | Browser hoặc handler phù hợp mở; không crash. |
| B | Thiết bị có nhiều handler cho cùng action | Người dùng được dùng/default handler hoặc trình chọn phù hợp. |
| C | Không có app hỗ trợ `geo:` | Ứng dụng xử lý không có handler. |
| D | Chia sẻ ghi chú văn bản | Sharesheet xuất hiện, `EXTRA_TEXT` đúng nội dung đã chọn. |
| E | Đóng Sharesheet mà không chia sẻ | Không đánh dấu “đã gửi thành công”. |
| F | Mở explicit Activity đối tác hợp lệ | Đúng component được mở theo contract. |
| G | Package đối tác không tồn tại | Có thông báo fallback, không crash. |
| H | Đích không exported hoặc yêu cầu permission | Lỗi được xử lý, không cố vượt bảo vệ. |
| I | Chia sẻ `content://` file | App nhận đọc được file trong thời gian quyền còn hiệu lực. |
| J | Chọn tài liệu rồi hủy | Callback `null`, không cập nhật ghi chú. |
| K | Mở app ngoài rồi dùng Back | Quay lại hành trình hợp lý; không mất bản nháp. |
| L | Chuyển Home/Recents khi app ngoài đang mở | Task và state được xử lý đúng khi quay lại. |
| M | Activity bị tái tạo hoặc process death | Tải lại state/draft từ nguồn lưu bền vững khi cần. |
| N | Android 11+ với package visibility hạn chế | Không loại bỏ handler chỉ vì preflight query bị lọc. |
| O | Font lớn / TalkBack | Nút có nhãn hành động rõ, vùng bấm tiếp cận được. |

### 16.2. Unit test dữ liệu Intent

Các hàm tạo Intent có thể được tách để test action, data và MIME mà không cần khởi chạy app ngoài:

```kotlin
fun buildWebIntent(uri: Uri): Intent =
    Intent(Intent.ACTION_VIEW, uri)

fun buildTextShareIntent(text: String): Intent =
    Intent(Intent.ACTION_SEND).apply {
        type = "text/plain"
        putExtra(Intent.EXTRA_TEXT, text)
    }
```

Trong môi trường test Android thích hợp, kiểm tra:

```kotlin
val intent = buildWebIntent(
    Uri.parse("https://developer.android.com")
)

check(intent.action == Intent.ACTION_VIEW)
check(intent.data?.scheme == "https")
check(intent.component == null)

val share = buildTextShareIntent("Ghi chú A")
check(share.action == Intent.ACTION_SEND)
check(share.type == "text/plain")
check(
    share.getStringExtra(Intent.EXTRA_TEXT) ==
        "Ghi chú A"
)
```

Đây là ví dụ **kiểm tra contract Intent**; để biến thành test hoàn chỉnh cần class test và môi trường JUnit/Robolectric hoặc instrumented test tương ứng. Nó **không chứng minh** Activity của một app bên ngoài đã thật sự mở, nên vẫn cần kiểm thử tích hợp trên thiết bị.

### 16.3. Compose UI test kiểm tra callback

Một component thuần như `NoteExternalActions` có thể kiểm tra mà không cần browser thật:

```kotlin
@Test
fun openLinkButtonInvokesCallback() {
    var requestedUrl: String? = null

    composeRule.setContent {
        NoteExternalActions(
            note = NoteUi(
                id = "note-5",
                title = "Tài liệu",
                body = "Nội dung",
                referenceUrl =
                    "https://developer.android.com"
            ),
            onOpenLink = { requestedUrl = it },
            onShare = {}
        )
    }

    composeRule
        .onNodeWithText("Mở liên kết")
        .performClick()

    assertEquals(
        "https://developer.android.com",
        requestedUrl
    )
}
```

Ví dụ giả định test class có `composeRule = createComposeRule()`, các import `@Test`, `onNodeWithText`, `performClick`, `assertEquals` và thư viện Compose UI test. Khi đã xác nhận callback, hãy test riêng hàm tạo Intent và thực hiện manual/instrumentation test cho OS handler.

### 16.4. Kiểm tra Back stack một cách có chủ đích

Lặp lại một kịch bản theo thứ tự:

1. Mở ghi chú có bản nháp chưa lưu.
2. Nhấn “Mở liên kết”.
3. Trong browser, bấm Back.
4. Xác nhận ghi chú và nội dung đang nhập vẫn đúng.
5. Làm lại nhưng dùng Home/Recents thay vì Back.
6. Thử xoay màn hình và chuyển ứng dụng vào nền trước khi quay lại.
7. Kiểm tra trên các phiên bản Android phù hợp với min/target SDK của dự án.

Không suy `onResume` đồng nghĩa thao tác ở ngoài đã thành công; Back chỉ nói người dùng quay lại hành trình nào đó.

## 17. Bài thực hành: thiết kế ba cách mở app ngoài

### 17.1. Dữ kiện

Ứng dụng ghi chú **Notes Offline** dùng Kotlin, Compose, Room, WorkManager có một ghi chú:

```text
noteId       = "note-42"
title        = "Tìm hiểu Android Intent"
body         = "Đọc tài liệu, chia sẻ và thử mở ứng dụng đối tác."
referenceUrl = "https://developer.android.com"
syncStatus   = LOCAL_PENDING
```

Người dùng thấy ba nút:

1. **Mở tài liệu**: mở `referenceUrl` bằng một app có thể xử lý web link.
2. **Chia sẻ ghi chú**: chia sẻ đúng `title + body` do người dùng yêu cầu.
3. **Mở ứng dụng đối tác**: gọi Activity công khai theo hợp đồng mô phỏng:

```text
Package = com.example.partner
Activity = com.example.partner.PublicViewerActivity
Extra "note_title" = String
```

**Giả định:** Không biết thiết bị có browser hay app đối tác hay không; app có thể đang offline; người dùng có thể quay lại ghi chú hoặc đóng Sharesheet mà không gửi. Trạng thái `LOCAL_PENDING` cho biết bản ghi đang chờ đồng bộ **trong Room**, không phải kết quả của hành động chia sẻ.

### 17.2. Yêu cầu

1. Phân loại ba nút theo explicit hoặc implicit intent; giải thích.
2. Với nút Mở tài liệu, nêu `action` và URI cần dùng, cách xử lý không có handler.
3. Với nút Chia sẻ ghi chú, nêu `action`, MIME type, extras và cách mở Android Sharesheet.
4. Với nút đối tác, nêu `ComponentName` và điều kiện ở app đích để explicit intent được phép mở.
5. Tại sao `setPackage("com.example.partner")` trên `ACTION_VIEW` không giống việc chỉ rõ `PublicViewerActivity`?
6. Nếu người dùng đóng Sharesheet ngay, có được ghi `syncStatus = SYNCED` hoặc báo “Đã chia sẻ thành công” không?
7. Khi quay từ app ngoài, bản nháp chưa lưu nên được bảo vệ bằng cơ chế nào?
8. Nếu app cần chia sẻ file `export.txt`, tại sao không gửi `file://`? Cần provider, URI và quyền nào?
9. Nếu app muốn nhận liên kết `https://notes.example.org/notes/note-42`, Activity nhận cần khai báo và xác thực những gì?
10. Đề xuất ít nhất năm ca kiểm thử gồm không có handler, nhiều handler, Back, không exported và chia sẻ file.

### 17.3. Tự đối chiếu

<details>
<summary>Xem hướng giải và đáp án</summary>

**1–2. Mở tài liệu:** Implicit `Intent(ACTION_VIEW, Uri.parse("https://developer.android.com"))`. Không ghi tên browser; hệ thống chọn handler. Dùng `try/catch ActivityNotFoundException` và phản hồi nếu không mở được.

**3. Chia sẻ:** Implicit `ACTION_SEND`, `type = "text/plain"`, `EXTRA_TEXT` là văn bản được phép chia sẻ. Gọi `Intent.createChooser(...)` để người dùng chọn đích bằng Android Sharesheet. Không tuyên bố đã gửi chỉ vì chooser mở được.

**4. Đối tác:** Explicit `ComponentName("com.example.partner", "com.example.partner.PublicViewerActivity")`, `putExtra("note_title", title)`. Activity phải tồn tại, exported và cho phép caller theo contract/permission của đối tác. Đây là **đối tác giả định** của bài tập.

**5. Package không phải component:** `setPackage` giới hạn phạm vi resolve implicit intent; chưa chỉ rõ class. Explicit intent chỉ định trực tiếp component đầy đủ.

**6. Không.** Chia sẻ UI và đồng bộ WorkManager là hai nghiệp vụ khác nhau. `LOCAL_PENDING` chỉ thay khi repository có tín hiệu đồng bộ phù hợp; việc đóng Sharesheet không phải xác nhận chia sẻ.

**7.** Giữ state màn hình qua ViewModel và saved state nhỏ khi phù hợp, lưu bản nháp quan trọng trong Room để phục hồi sau process death. Không coi Activity cũ chắc chắn vẫn tồn tại khi quay lại.

**8.** Dùng `FileProvider` cung cấp `content://` URI, `ACTION_SEND` và `FLAG_GRANT_READ_URI_PERMISSION`. File phải nằm trong đường dẫn được provider cho phép; không lộ đường dẫn internal hoặc cấp quyền ghi rộng.

**9.** Nhận bằng `ACTION_VIEW` với filter HTTPS/host, `CATEGORY_DEFAULT` và `BROWSABLE`, khai báo `android:exported` có chủ đích. Kiểm tra scheme, host, path, note ID và quyền người dùng. Muốn được xác minh như App Links cần cấu hình xác minh domain riêng.

**10.** Test mở URL khi có/không có browser; nhiều handler; app đối tác chưa cài; component không exported; chia sẻ văn bản rồi hủy; file URI có quyền đọc; Back và Recents khi form có bản nháp; trường hợp Activity bị hủy và cần khôi phục state.

</details>

## 18. Những sai lầm thường gặp

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng explicit intent với class đoán từ app thứ ba | Crash hoặc không mở được sau update. | Chỉ dùng khi có contract công khai; nếu không, ưu tiên action chuẩn. |
| Cho rằng `setPackage` là explicit component | Nhầm cách Android resolve handler. | Phân biệt package restriction với `ComponentName`. |
| Mở URL bằng tên browser cố định | Người dùng không có browser đó hoặc muốn dùng mặc định khác. | Dùng `ACTION_VIEW` với URL web hợp lệ. |
| Không bắt `ActivityNotFoundException` | Ứng dụng crash trên thiết bị thiếu handler. | Xử lý lỗi và fallback. |
| Dùng `resolveActivity` như phép kiểm duy nhất | Package visibility có thể lọc kết quả. | Thử `startActivity` khi use case cho phép, bắt lỗi. |
| Không đặt MIME khi share | Handler khó biết loại nội dung. | `type = "text/plain"` hoặc MIME đúng dữ liệu. |
| Chia sẻ trực tiếp đường dẫn file nội bộ | App nhận không đọc được hoặc lộ path. | `FileProvider`, `content://` và quyền URI tạm. |
| Dùng `ACTION_CALL` chỉ để mở trình quay số | Tăng yêu cầu quyền và rủi ro ngoài mục đích. | Dùng `ACTION_DIAL`. |
| Kết luận share thành công sau `startActivity` | Hiển thị trạng thái sai. | Phân biệt mở UI ngoài với xác nhận hoàn tất nghiệp vụ. |
| Gọi `startActivity` trong body Composable | Recomposition có thể mở lặp. | Dùng callback `onClick` hoặc effect đúng lifecycle. |
| Gọi implicit intent đến Service | Rủi ro bảo mật hoặc lỗi API. | Dùng component/service explicit cho case phù hợp, WorkManager cho sync. |
| Cho Activity nhận ngoài với `exported=true` nhưng không validate | Mở bề mặt tấn công từ app khác. | Kiểm tra action/URI/permission/quyền dữ liệu. |
| Truyền cả database entity hoặc object lớn trong extras | Dễ vượt giới hạn IPC, rò rỉ cấu trúc dữ liệu. | Truyền ID/URI nhỏ, tải lại từ repository. |
| Thêm `NEW_TASK`/`CLEAR_TOP` không có lý do | Back stack và Recents khó đoán. | Dùng mặc định trước và test điều hướng. |
| Tin rằng mọi app ngoài trả result | Xử lý sai khi người dùng quay lại. | Dùng Activity Result contract khi thật sự có. |
| Chỉ thử trên một emulator có đủ app | Không phát hiện thiếu handler. | Test cả môi trường không có app phù hợp. |

## 19. Checklist trước khi hoàn thiện tính năng

- [ ] Mục tiêu là mở **component cụ thể** hay chỉ yêu cầu một **hành động**?
- [ ] Explicit external Activity có hợp đồng công khai và permission phù hợp?
- [ ] Không nhầm `setPackage` với full `ComponentName`.
- [ ] Implicit intent có `action`, URI và MIME đúng loại dữ liệu.
- [ ] Có xử lý khi không có handler hoặc Activity đích không được phép mở.
- [ ] Không hardcode app ngoài khi không có yêu cầu nghiệp vụ.
- [ ] Chia sẻ văn bản qua Sharesheet khi cần người dùng chọn đích.
- [ ] Không coi `startActivity` là xác nhận kết quả xử lý ngoài ứng dụng.
- [ ] Nếu cần result, đã dùng Activity Result API/contract phù hợp.
- [ ] Chia sẻ file bằng `content://` URI và quyền tối thiểu.
- [ ] Input Intent nhận từ app khác được kiểm tra và phân quyền.
- [ ] Manifest khai báo `android:exported` rõ ràng ở các component cần thiết.
- [ ] `<queries>` được khai báo theo nhu cầu truy vấn, không yêu cầu quyền hiển thị rộng vô cớ.
- [ ] Không mở app ngoài trực tiếp từ thân composition.
- [ ] Back, Home, Recents, đa cửa sổ và việc quay lại màn hình đã được thử.
- [ ] Draft quan trọng không chỉ tồn tại trong RAM khi chuyển sang app khác.
- [ ] Room/WorkManager giữ trách nhiệm dữ liệu và đồng bộ, không phụ thuộc Sharesheet.
- [ ] UI kiểm tra TalkBack, font lớn và thông báo lỗi dễ hiểu.
- [ ] Có test intent contract, callback UI và thử tích hợp trên thiết bị.
- [ ] Sau khi thay target SDK hoặc cập nhật AndroidX, đã kiểm tra lại behavior trên Android hiện hành.

## 20. Tài liệu tham khảo chính thức

- [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters): explicit/implicit intent, component, filter và exported.
- [Android Developers — Common intents](https://developer.android.com/guide/components/intents-common): action chuẩn cho web, email, phone, map và ứng dụng khác.
- [Android Developers — Tasks and the back stack](https://developer.android.com/guide/components/activities/tasks-and-back-stack): task, Activity stack, Back và launch flags.
- [Android Developers — Package visibility use cases](https://developer.android.com/training/package-visibility/use-cases): giới hạn truy vấn package và cách xử lý theo nhu cầu.
- [Android Developers — Declaring package visibility needs](https://developer.android.com/training/package-visibility/declaring): `<queries>` trong manifest.
- [Android Developers — Send data to other apps with Compose](https://developer.android.com/develop/ui/compose/sharing/send): Android Sharesheet và `ACTION_SEND`.
- [Android Developers — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider): content URI và cấp quyền file tạm.
- [Android Developers — Get a result from an activity](https://developer.android.com/training/basics/intents/result): Activity Result API và contract.
- [Android Developers — Deep links / Android App Links](https://developer.android.com/training/app-links): URI từ app ngoài và verified links.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): lưu state khi Activity bị tạo lại hoặc tiến trình bị hủy.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): đồng bộ và tác vụ nền cần tiếp tục.

**Ghi nhớ:** **Explicit intent** nhắm tới một Activity đã biết tên và có quyền mở; **implicit intent** mô tả việc cần làm để Android tìm handler phù hợp. Khi mở ứng dụng khác, hãy xem xét ba điều cùng lúc: **người dùng có lựa chọn và hiểu hành động**, **dữ liệu/permission được chia sẻ an toàn**, và **Activity/task state có thể được khôi phục khi quay lại**. Trong ứng dụng Android sử dụng Compose, ViewModel, Room và WorkManager, Intent là ranh giới tương tác với ứng dụng khác, còn dữ liệu nghiệp vụ và đồng bộ vẫn thuộc tầng ứng dụng của bạn.
