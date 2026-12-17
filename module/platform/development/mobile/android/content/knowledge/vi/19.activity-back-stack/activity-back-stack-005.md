# Giữ hành vi nhất quán khi mở sổ tay từ launcher và liên kết

Một ứng dụng Android có thể được mở theo nhiều con đường. Người dùng có thể chạm **biểu tượng ứng dụng trên launcher**, chọn một sổ tay từ danh sách, hoặc nhấn **liên kết HTTPS** trong email để mở thẳng sổ tay đó. Nếu hai đường vào được xử lý bằng những màn hình, nguồn dữ liệu hoặc quy tắc điều hướng khác nhau, người dùng dễ gặp lỗi: nội dung không giống nhau, nút Back đi sai nơi, mở trùng sổ tay, mất bản nháp hoặc truy cập được dữ liệu không thuộc quyền của mình.

Bài **“Giữ hành vi nhất quán khi mở sổ tay từ launcher và liên kết”** thuộc chương **Activity và task stack** của lộ trình **Android Application Development**. Chúng ta thiết kế một ứng dụng sổ tay bằng **Kotlin, Jetpack Compose, Navigation Compose và ViewModel**; dữ liệu lưu cục bộ bằng **Room**, còn việc đồng bộ nền do **WorkManager** đảm nhiệm. Trọng tâm là đưa các điểm vào ứng dụng về **cùng đích điều hướng**, giữ đúng nội dung theo ID và xử lý Back/Up phù hợp với ngữ cảnh thực tế.

> **Nguyên tắc chính:** **Cùng một sổ tay phải có cùng danh tính, dữ liệu và quyền truy cập** bất kể được mở từ launcher hay deep link. Tuy nhiên, **lịch sử Back không bắt buộc giống hệt nhau**, vì người dùng có thể đến từ những task khác nhau. Hãy nhất quán về kết quả và quy tắc điều hướng, không cưỡng ép mọi nguồn vào một back stack giả.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **launcher entry**, **deep link**, **Android App Link**, **Activity task back stack** và **Navigation Compose back stack**.
2. Thiết kế hai đường vào ứng dụng cùng điều hướng đến một đích `NotebookRoute(notebookId)`.
3. Khai báo `MAIN/LAUNCHER` và `VIEW/BROWSABLE/DEFAULT` trong manifest mà không tạo thêm Activity không cần thiết.
4. Dùng Navigation Compose type-safe routes và `navDeepLink` để khai báo deep link cho một sổ tay.
5. Hiểu khi nào Back trở về màn hình trong ứng dụng, khi nào Back trở về ứng dụng gọi, và vì sao Up khác Back.
6. Tránh xử lý trùng intent qua `onCreate`, `onNewIntent`, `onResume` và composition.
7. Xác thực URL, ID sổ tay và quyền xem/chỉnh sửa ở tầng dữ liệu; không coi deep link là quyền truy cập.
8. Bảo toàn dữ liệu, bản nháp và trạng thái offline qua việc đổi task hoặc process death.
9. Kiểm thử launcher, cold deep link, warm deep link, nhiều link liên tiếp, App Links verification và Back/Recents.
10. Tổ chức luồng nhận liên kết mà không khiến Room, ViewModel và WorkManager phụ thuộc nguồn mở màn hình.

## 2. Bài toán: một sổ tay, hai đường vào

Giả sử ứng dụng **Sổ tay Offline** có màn hình:

- **Thư viện sổ tay**: liệt kê tất cả sổ tay mà người dùng được phép truy cập.
- **Chi tiết sổ tay**: xem danh sách ghi chú trong sổ tay, thao tác mở/sửa ghi chú.
- **Chỉnh sửa ghi chú**: thay đổi nội dung, lưu cục bộ và chờ đồng bộ khi chưa có mạng.

Một sổ tay có ID là `nb-42`:

```text
notebookId = "nb-42"
title      = "Học Kotlin và Compose"
uri        = "https://notebooks.example.org/notebooks/nb-42"
```

Tên miền và ID trong bài là **dữ liệu minh họa**. Để App Links hoạt động thật, nhóm phát triển phải sở hữu tên miền, xuất bản tệp xác minh phù hợp và ký ứng dụng bằng certificate tương ứng.

**Đường vào A — Launcher:**

```text
Người dùng nhấn icon ứng dụng
    → Thư viện sổ tay
        → chọn "Học Kotlin và Compose"
            → Chi tiết nb-42
```

**Đường vào B — Liên kết:**

```text
Người dùng nhấn URL trong email/trình duyệt
    → Android xác định ứng dụng có thể xử lý URL
        → Chi tiết nb-42
```

**Yêu cầu nhất quán:**

| Tiêu chí | Mở qua launcher | Mở qua liên kết |
| --- | --- | --- |
| Sổ tay được mở | `nb-42` khi người dùng chọn. | `nb-42` được phân tích từ URL hợp lệ. |
| Dữ liệu hiển thị | Cùng repository/Room. | Cùng repository/Room. |
| Quyền truy cập | Kiểm tra theo người dùng hiện tại. | Cũng phải kiểm tra theo người dùng hiện tại. |
| Trạng thái offline | Dùng bản sao cục bộ nếu có. | Dùng bản sao cục bộ nếu có. |
| Màn hình chi tiết | Cùng Composable và UI state. | Cùng Composable và UI state. |
| Back | Trở về đích trước đó theo navigation stack. | Phụ thuộc cách Android mở task/deep link. |
| Up | Trở về cấp cha hợp lý như Thư viện. | Vẫn phải cho phép trở về cấp cha hợp lý. |

Cần phân biệt **nhất quán về sổ tay và hành động** với **sao chép lịch sử điều hướng**. Khi đi từ trình duyệt sang ứng dụng, Back có thể đưa người dùng về trình duyệt; điều đó không nhất thiết là lỗi.

## 3. Bốn khái niệm dễ nhầm: launcher, deep link, App Link và route

| Khái niệm | Cấp xử lý | Ý nghĩa |
| --- | --- | --- |
| **Launcher intent** | Android OS / Activity | Intent có `ACTION_MAIN` và `CATEGORY_LAUNCHER`, thường gắn với biểu tượng ứng dụng. |
| **Deep link** | Android / Navigation | Intent hoặc URI đưa người dùng đến một đích cụ thể thay vì chỉ trang bắt đầu. |
| **Android App Link** | Android OS và tên miền đã xác minh | Deep link HTTP(S) gắn với ứng dụng và domain được hệ thống xác minh theo Digital Asset Links. |
| **Route** | Navigation Compose | Địa chỉ logic của đích trong navigation graph, ví dụ `NotebookRoute("nb-42")`. |

Đường đi lý tưởng:

```mermaid
flowchart TD
    L[Launcher: MAIN + LAUNCHER] --> A[MainActivity]
    D[Liên kết: ACTION_VIEW + HTTPS] --> OS[Android link resolver]
    OS --> A
    A --> N[Navigation Compose NavHost]
    N --> LIB[LibraryRoute: danh sách sổ tay]
    N --> NOTE[NotebookRoute: notebookId]
    LIB -- chọn nb-42 --> NOTE
    NOTE --> VM[NotebookViewModel]
    VM --> REPO[Repository + Room]
    WM[WorkManager đồng bộ nền] --> REPO
```

Trong kiến trúc **single-Activity** hiện đại, cả launcher và deep link đều có thể trỏ đến **cùng `MainActivity`**, rồi Navigation Compose xử lý vị trí màn hình. Không cần viết một `DeepLinkActivity` chỉ để dựng lại một màn hình notebook riêng biệt.

### 3.1. Route không phải dữ liệu nghiệp vụ

`NotebookRoute` mang **ID** để tìm dữ liệu. Nó không nên mang cả `NotebookEntity` hoặc danh sách hàng trăm ghi chú trong extras/URI.

Nếu người dùng mở `nb-42`, ViewModel của đích đọc `notebookId = "nb-42"` và lấy dữ liệu qua repository. Khi offline, Room vẫn có thể cung cấp bản sao nếu đã lưu. Đó là cơ chế giúp hai đường mở ra cùng nội dung.

## 4. Thiết kế hành vi mong đợi trước khi viết mã

Trước khi chọn launch mode hoặc flags, hãy viết rõ bảng hành vi.

| Tình huống | Kỳ vọng |
| --- | --- |
| Mở app lần đầu từ launcher | Hiển thị Thư viện sổ tay. |
| Mở `nb-42` từ Thư viện | Hiển thị sổ tay `nb-42`. |
| Nhấn liên kết `nb-42` khi app chưa chạy | Hiển thị chính sổ tay `nb-42` nếu hợp lệ và có quyền. |
| Nhấn link khi app đang ở nền | Đưa người dùng tới đúng sổ tay mà không nhân đôi xử lý. |
| Nhấn liên kết `nb-43` sau khi đang xem `nb-42` | Đích hiển thị phải đổi sang `nb-43`, không giữ dữ liệu `nb-42` do cache sai. |
| Nhấn cùng một link nhiều lần | Tránh tạo các bản sao màn hình không cần thiết theo chính sách điều hướng. |
| Link có ID không hợp lệ | Hiển thị trạng thái link không hợp lệ; không crash. |
| Link trỏ sổ tay không thuộc quyền truy cập | Từ chối truy cập; không lộ dữ liệu. |
| Không có mạng | Hiển thị bản cached nếu có hoặc lỗi offline rõ nghĩa. |
| Nhấn Back từ đích đi qua link | Hành vi nhất quán với Android task và Navigation back stack được chọn. |
| Nhấn Up trong app bar | Đưa về Thư viện hoặc cấp cha hợp lý. |
| Quay lại sau process death | Khôi phục navigation và nạp lại dữ liệu từ ID/Room. |

**Thiết kế dựa trên mục tiêu người dùng trước, sau đó mới chọn `launchMode`/intent flags.** Sử dụng `singleTask` hay `CLEAR_TOP` để “chữa trùng màn hình” mà không hiểu back stack có thể tạo hành vi khó đoán.

## 5. Manifest: một Activity nhận cả launcher và App Link

Giả sử package/application ID của sản phẩm minh họa là `org.example.notebooks` và entry Activity là `.MainActivity`.

```xml
<application
    android:label="@string/app_name">

    <activity
        android:name=".MainActivity"
        android:exported="true">

        <!-- Người dùng mở ứng dụng qua icon trên launcher. -->
        <intent-filter>
            <action android:name="android.intent.action.MAIN" />
            <category android:name="android.intent.category.LAUNCHER" />
        </intent-filter>

        <!-- Người dùng mở URL HTTPS của sổ tay. -->
        <intent-filter android:autoVerify="true">
            <action android:name="android.intent.action.VIEW" />
            <category android:name="android.intent.category.DEFAULT" />
            <category android:name="android.intent.category.BROWSABLE" />
            <data
                android:scheme="https"
                android:host="notebooks.example.org"
                android:pathPrefix="/notebooks/" />
        </intent-filter>
    </activity>

</application>
```

Đây là **trích đoạn phần `<application>`** trong `AndroidManifest.xml`. Khi triển khai thật, manifest cần các thuộc tính phù hợp với ứng dụng, Gradle namespace/application ID và mọi component cần thiết khác.

### 5.1. Vì sao hai intent-filter riêng?

- `MAIN/LAUNCHER` công bố điểm vào launcher.
- `VIEW` + `DEFAULT` + `BROWSABLE` + `https`/host công bố khả năng mở liên kết.
- `android:exported="true"` cho phép launcher và ứng dụng khác gửi Intent đến Activity theo điều kiện của Android.
- `android:autoVerify="true"` yêu cầu Android thử **xác minh quyền sở hữu domain**, nhưng bản thân flag không bảo đảm xác minh thành công.

Nếu ứng dụng target Android 12 (API 31) trở lên, component có intent filter cần khai báo `android:exported` tường minh. Không đặt `exported="true"` cho tất cả Activity một cách mặc định; chỉ công khai điểm vào thật sự cần.

### 5.2. Tại sao dùng HTTPS thay vì custom scheme?

Custom scheme như `my-notes://...` có thể hoạt động trong một số tình huống, nhưng nhiều app có thể đăng ký cùng scheme; không có cơ chế xác minh quyền sở hữu domain giống Android App Links. Nếu có tên miền thuộc quyền kiểm soát, HTTPS App Link được xác minh thường là lựa chọn tốt hơn cho liên kết người dùng mở từ web, email hoặc tin nhắn.

Dù dùng HTTPS, app vẫn phải **kiểm tra ID và quyền**. Xác minh domain chỉ hỗ trợ định tuyến liên kết, không xác nhận người nhấn link có quyền truy cập sổ tay đó.

### 5.3. Đừng để manifest nhận nhiều URL hơn app thực sự xử lý

`android:pathPrefix="/notebooks/"` giới hạn theo tiền tố nhưng có thể khớp cả đường dẫn sâu như `/notebooks/nb-42/extra`. Do đó, việc khai báo filter không thay thế bước validation chính xác ở đích. Trong tầng nhận, chỉ chấp nhận cấu trúc URI đã định nghĩa, ví dụ đúng hai segment `notebooks` và `nb-42`.

## 6. Android App Links: xác minh domain để liên kết tới đúng app

Để hệ thống xác minh `notebooks.example.org`, máy chủ phải công khai tệp:

```text
https://notebooks.example.org/.well-known/assetlinks.json
```

Ví dụ **cấu trúc**:

```json
[
  {
    "relation": [
      "delegate_permission/common.handle_all_urls"
    ],
    "target": {
      "namespace": "android_app",
      "package_name": "org.example.notebooks",
      "sha256_cert_fingerprints": [
        "SHA256_FINGERPRINT_OF_REAL_SIGNING_CERTIFICATE"
      ]
    }
  }
]
```

**Không đưa chuỗi placeholder này vào production**. Giá trị fingerprint phải là SHA-256 fingerprint của **chứng chỉ ký ứng dụng thực tế** (có thể khác giữa bản debug, release và Play App Signing). Nội dung, máy chủ HTTPS và khả năng truy cập tệp phải đúng yêu cầu xác minh của Android.

Một ứng dụng chưa xác minh thành công có thể không được mở mặc định từ link web; trên Android 12 trở lên, những link web không được chấp thuận thường được đưa tới trình duyệt theo chính sách hệ thống. Hành vi cuối cùng còn phụ thuộc cài đặt người dùng, domain association và phiên bản Android.

### 6.1. Kiểm thử App Link có hai mức khác nhau

- **Test route trong app:** xác nhận `https://notebooks.example.org/notebooks/nb-42` được Navigation phân tích ra `NotebookRoute("nb-42")`.
- **Test OS association:** xác nhận **Android thực sự chọn ứng dụng của bạn** khi người dùng nhấn link từ nơi khác, không phải nhờ lệnh test ép package.

Hai kết quả đó không đồng nghĩa nhau. Một lệnh `adb am start ... -p org.example.notebooks` có thể kiểm thử handler của app, nhưng không chứng minh domain đã verified đối với người dùng.

### 6.2. Một vài tình huống App Links cần thử

- Link trên một thiết bị mới cài ứng dụng.
- Link sau khi cập nhật release signing certificate hoặc cấu hình Play App Signing.
- Domain verification thất bại, người dùng phải mở bằng browser.
- Người dùng tắt quyền **Open supported links** cho ứng dụng.
- Có cả bản debug và release cùng đăng ký host.
- Cài đặt lại app hoặc đổi trạng thái default handler.

Không sử dụng `QUERY_ALL_PACKAGES` hay quét các app đã cài chỉ để nhận App Links. Khả năng xử lý `ACTION_VIEW` được biểu diễn bằng manifest/filter và domain association, không phải bằng việc dò danh sách ứng dụng khác.

## 7. Navigation Compose: cùng một đích cho hai điểm vào

Chúng ta dùng **type-safe navigation routes** (Navigation Compose phiên bản hỗ trợ typed routes, kết hợp `kotlinx.serialization`). Điều này giúp route mang `notebookId` có kiểu rõ ràng.

### 7.1. Khai báo hai route

```kotlin
import kotlinx.serialization.Serializable

@Serializable
data object LibraryRoute

@Serializable
data class NotebookRoute(
    val notebookId: String
)
```

`LibraryRoute` đại diện màn hình Thư viện. `NotebookRoute("nb-42")` đại diện sổ tay theo ID.

**Lợi ích:** Cả click từ danh sách và deep link đều đi đến `NotebookRoute`; phần đọc dữ liệu bên trong chỉ biết ID và không cần biết người dùng đến từ đâu.

### 7.2. Đăng ký deep link trong navigation graph

```kotlin
import androidx.compose.runtime.Composable
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController
import androidx.navigation.NavHostController
import androidx.navigation.navDeepLink
import androidx.navigation.toRoute

private const val NOTEBOOKS_BASE_URL =
    "https://notebooks.example.org/notebooks"

@Composable
fun NotebookAppNavHost(
    navController: NavHostController = rememberNavController()
) {
    NavHost(
        navController = navController,
        startDestination = LibraryRoute
    ) {
        composable<LibraryRoute> {
            LibraryScreen(
                onOpenNotebook = { notebookId ->
                    navController.navigate(
                        NotebookRoute(notebookId)
                    ) {
                        launchSingleTop = true
                    }
                }
            )
        }

        composable<NotebookRoute>(
            deepLinks = listOf(
                navDeepLink<NotebookRoute>(
                    basePath = NOTEBOOKS_BASE_URL
                )
            )
        ) { entry ->
            val route = entry.toRoute<NotebookRoute>()

            NotebookScreen(
                notebookId = route.notebookId,
                onUp = {
                    val foundLibrary =
                        navController.popBackStack<LibraryRoute>(
                            inclusive = false
                        )

                    if (!foundLibrary) {
                        navController.navigate(LibraryRoute) {
                            launchSingleTop = true
                        }
                    }
                }
            )
        }
    }
}
```

**Trong ví dụ này**, `LibraryScreen` và `NotebookScreen` là các Composable màn hình được định nghĩa ở phần tiếp theo; imports của chúng phụ thuộc package dự án. `navDeepLink<NotebookRoute>(basePath = ...)` thuộc API typed navigation của phiên bản thư viện hỗ trợ typed routes. Theo hợp đồng này, Navigation kết hợp base path với route argument để nhận URL chứa `notebookId`. Khi chọn phiên bản AndroidX, cần dùng artifact `navigation-compose` phù hợp và thiết lập Kotlin serialization plugin.

Điều cần kiểm tra:

1. Cả người dùng nhấn hàng trong Thư viện lẫn mở HTTPS link đều tới **cùng định nghĩa `composable<NotebookRoute>`**.
2. `onOpenNotebook` chỉ truyền ID; không tự thêm `Intent` thứ hai.
3. `launchSingleTop = true` giúp tránh thêm một bản sao của cùng đích ở **đỉnh navigation stack** khi thao tác lặp phù hợp; nó **không thay thế** chính sách quản lý mọi bản sao trong task.
4. `onUp` được thiết kế để đưa người dùng về Thư viện. Nếu Thư viện có trong navigation stack, dùng `popBackStack`; nếu không, chuyển tới Thư viện.
5. Back hệ thống không bị ép gọi `onUp`; hai hành vi có thể khác nhau theo lịch sử điều hướng.

### 7.3. Composable minh họa để nhìn thấy hai đích

```kotlin
@Composable
fun LibraryScreen(
    onOpenNotebook: (String) -> Unit
) {
    Column {
        Text("Thư viện sổ tay")
        TextButton(
            onClick = {
                onOpenNotebook("nb-42")
            }
        ) {
            Text("Mở: Học Kotlin và Compose")
        }
    }
}

@Composable
fun NotebookScreen(
    notebookId: String,
    onUp: () -> Unit
) {
    Column {
        TextButton(onClick = onUp) {
            Text("Về Thư viện")
        }

        Text("Sổ tay: " + notebookId)
    }
}
```

Cần import `Column`, `Text`, `TextButton` và `Composable` từ Compose. Đây là màn hình **minh họa luồng điều hướng**, chưa phải nơi hiển thị dữ liệu nhạy cảm thật. Ở ứng dụng thực tế, thay phần `Text("Sổ tay: ...")` bằng route/screen nhận state từ ViewModel và repository sau khi xác thực ID/quyền truy cập.

**Không dùng `notebookId` trực tiếp như quyền truy cập.** ID từ URL chỉ cho biết bản ghi được yêu cầu, còn việc người dùng có được đọc bản ghi hay không do tầng nghiệp vụ quyết định.

## 8. Xác thực link và ID trước khi truy vấn dữ liệu

Không phải mọi URL khớp manifest đều hợp lệ cho ứng dụng. Ví dụ:

```text
https://notebooks.example.org/notebooks/nb-42       (dự kiến hợp lệ)
https://notebooks.example.org/notebooks/             (thiếu ID)
https://notebooks.example.org/notebooks/nb-42/other  (dư segment)
https://evil.example.org/notebooks/nb-42             (khác host)
https://notebooks.example.org/notebooks/%2Fprivate   (ID có ký tự slash đã encode)
```

Một helper xử lý URI ở ranh giới Android có thể kiểm tra chặt hơn manifest:

```kotlin
import android.net.Uri

private val notebookIdPattern =
    Regex("^[A-Za-z0-9_-]{1,64}$")

fun parseNotebookLink(uri: Uri?): String? {
    if (uri == null) return null

    if (uri.scheme != "https" ||
        uri.host != "notebooks.example.org"
    ) {
        return null
    }

    // Chỉ chấp nhận /notebooks/<id>.
    val segments = uri.pathSegments
    if (segments.size != 2 ||
        segments[0] != "notebooks"
    ) {
        return null
    }

    val notebookId = segments[1]

    return notebookId.takeIf {
        notebookIdPattern.matches(it)
    }
}
```

Hàm này chỉ kiểm tra **hình dạng URL** theo quy ước ID của ứng dụng. Nó không đảm bảo sổ tay tồn tại hoặc người dùng có quyền xem. Các kiểm tra đó cần nằm trong repository/use case và (nếu có) phía server.

### 8.1. Hai cách phân tích route, tránh xử lý hai lần

Với Navigation Compose, chúng ta **đã khai báo deep link** trong graph. Navigation có thể phân tích route argument và mở đích tương ứng.

Helper `parseNotebookLink` hữu ích cho:

- Unit test contract URL;
- Trường hợp Activity có xử lý preflight bảo mật hoặc fallback riêng;
- Hoặc một điểm vào không sử dụng Navigation để phân tích deep link.

**Không vừa để Navigation tự handle deep link, vừa đọc `intent.data` rồi gọi `navigate(NotebookRoute(...))` lần nữa cho cùng sự kiện.** Đó là nguyên nhân phổ biến làm stack xuất hiện hai màn hình notebook giống nhau. Chọn **một chủ sở hữu điều hướng** và bảo đảm kiểm tra dữ liệu ở nơi phù hợp.

### 8.2. Không ghi ID raw vào câu SQL

Room nên dùng tham số truy vấn và ID đã được kiểm tra, không nối chuỗi SQL từ URL:

```kotlin
@Query(
    "SELECT * FROM notebooks " +
    "WHERE id = :notebookId LIMIT 1"
)
fun observeNotebook(
    notebookId: String
): Flow<NotebookEntity?>
```

Các tham số `:notebookId` trong Room được bind an toàn. Dù vậy, kiểm tra quyền vẫn cần thiết: một truy vấn an toàn không đồng nghĩa người dùng được phép đọc bản ghi.

## 9. Dùng Room làm nguồn dữ liệu chung cho hai đường mở

Cùng một `notebookId` phải đọc cùng nguồn dữ liệu, không phân biệt launcher hay link.

### 9.1. Room Entity và DAO

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(tableName = "notebooks")
data class NotebookEntity(
    @PrimaryKey val id: String,
    val title: String,
    val description: String,
    val updatedAtMillis: Long
)

@Dao
interface NotebookDao {
    @Query(
        "SELECT * FROM notebooks " +
        "WHERE id = :notebookId LIMIT 1"
    )
    fun observeById(
        notebookId: String
    ): Flow<NotebookEntity?>
}
```

Đây là cấu trúc mẫu, chưa bao gồm database class, migrations và hệ thống quyền đầy đủ. Một ứng dụng nhiều tài khoản cần đảm bảo Room chỉ cung cấp dữ liệu phù hợp với **tài khoản đang đăng nhập**; có thể dùng khóa theo account/tenant và xử lý xóa cache khi đăng xuất theo chính sách bảo mật.

### 9.2. Repository phân biệt cached, thiếu và không có quyền

```kotlin
data class Notebook(
    val id: String,
    val title: String,
    val description: String
)

interface NotebookRepository {
    fun observeAuthorizedNotebook(
        notebookId: String
    ): Flow<NotebookAccessResult>
}

sealed interface NotebookAccessResult {
    data object AccessDenied : NotebookAccessResult
    data object NoCachedCopy : NotebookAccessResult
    data class Visible(
        val notebook: Notebook
    ) : NotebookAccessResult
}
```

`observeAuthorizedNotebook` là hợp đồng **minh họa có cổng kiểm tra quyền**, trả ra `Visible` chỉ khi người dùng hiện tại được phép xem dữ liệu. Implementation cần kết hợp phiên đăng nhập, dữ liệu Room được phân vùng theo tài khoản, quyền do server cấp và chính sách offline. `NoCachedCopy` nghĩa là chưa có bản cục bộ được phép hiển thị, **khác** với `AccessDenied`.

**Không chỉ kiểm tra quyền trong Composable rồi coi dữ liệu đã an toàn.** Tầng repository/server phải bảo vệ dữ liệu trước khi phát `Visible`, đặc biệt khi user đổi tài khoản hoặc deep link trỏ tới sổ tay riêng tư. Nếu trạng thái quyền chưa thể xác minh vì offline, repository có thể bổ sung kết quả `AuthorizationUnknown` và UI tương ứng theo chính sách sản phẩm.

### 9.3. Cùng model UI cho cùng sổ tay

```kotlin
sealed interface NotebookUiState {
    data object Loading : NotebookUiState
    data object InvalidLink : NotebookUiState
    data object NoCachedCopy : NotebookUiState
    data object AccessDenied : NotebookUiState

    data class Content(
        val title: String,
        val description: String
    ) : NotebookUiState

    data class Error(
        val message: String
    ) : NotebookUiState
}
```

Các trạng thái có nghĩa khác nhau:

| State | Diễn giải |
| --- | --- |
| `Loading` | Đang chuẩn bị nguồn dữ liệu/kiểm tra quyền. |
| `InvalidLink` | ID hoặc link không đúng cấu trúc. |
| `NoCachedCopy` | Chưa có bản sao Room trên thiết bị; không đủ bằng chứng kết luận notebook không tồn tại trên server. |
| `AccessDenied` | Người dùng không được phép xem theo kết quả kiểm tra quyền có hiệu lực. |
| `Content` | Có dữ liệu được phép hiển thị. |
| `Error` | Có lỗi ngoài dự kiến hoặc lỗi tải cần được giải thích. |

Nếu ứng dụng kết nối mạng, repository có thể tạo yêu cầu refresh để lấy dữ liệu chưa cached. Khi offline, cần diễn đạt rõ “Chưa có dữ liệu sổ tay trên thiết bị” thay vì hiển thị một trang trắng hoặc thông báo sai “Sổ tay đã bị xóa”.

## 10. ViewModel gắn với destination, không gắn với đường vào

Khi Navigation đi tới `NotebookRoute`, ViewModel có thể lấy `notebookId` từ `SavedStateHandle` của destination và quan sát Room. Nguồn route từ launcher hay link **không xuất hiện trong xử lý dữ liệu**.

### 10.1. Lấy typed argument và xây UiState

```kotlin
import androidx.lifecycle.SavedStateHandle
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.navigation.toRoute
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

class NotebookViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: NotebookRepository
) : ViewModel() {

    private val notebookId: String =
        savedStateHandle
            .toRoute<NotebookRoute>()
            .notebookId

    private val source: Flow<NotebookUiState> =
        if (!notebookIdPattern.matches(notebookId)) {
            flowOf(NotebookUiState.InvalidLink)
        } else {
            repository.observeAuthorizedNotebook(notebookId)
                .map<NotebookAccessResult, NotebookUiState> { access ->
                    when (access) {
                        NotebookAccessResult.AccessDenied ->
                            NotebookUiState.AccessDenied

                        NotebookAccessResult.NoCachedCopy ->
                            NotebookUiState.NoCachedCopy

                        is NotebookAccessResult.Visible ->
                            NotebookUiState.Content(
                                title = access.notebook.title,
                                description = access.notebook.description
                            )
                    }
                }
        }

    val uiState: StateFlow<NotebookUiState> =
        source
            .catch { error ->
                emit(
                    NotebookUiState.Error(
                        error.message ?: "Không tải được sổ tay"
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotebookUiState.Loading
            )
}
```

Đây là **mẫu minh họa về ID và state**; phần kiểm tra quyền được thể hiện qua hợp đồng repository trả `NotebookAccessResult`. Khi xây ứng dụng thật, implementation cần **xác thực quyền trước khi phát dữ liệu nhạy cảm ra UI** và thu hồi dữ liệu đã phát nếu phiên đăng nhập/quyền thay đổi. Có thể dùng use case cấp quyền trả kết quả sealed và quan sát Room theo principal đang đăng nhập.

Ví dụ import `SavedStateHandle.toRoute` có thể khác theo version cụ thể của AndroidX Navigation; đoạn code ở đây sử dụng kiểu API typed routes được Navigation hỗ trợ. Tạo ViewModel bằng factory hoặc dependency injection để `SavedStateHandle` được gắn với đúng `NavBackStackEntry`.

### 10.2. Chỉ có một route state cho một sổ tay cụ thể

Nếu người dùng mở `nb-42` rồi link `nb-43`, ViewModel phải dùng **đúng ID của entry mới**. Không giữ một `selectedNotebookId` mutable toàn cục rồi áp lại `Flow` cũ sau khi route đã đổi.

Với ViewModel destination-scoped, mỗi back stack entry có argument riêng. Nếu dùng chung ViewModel cho cả navigation graph, cần chuyển ID bằng một `Flow` và dùng cơ chế chuyển nguồn thích hợp như `flatMapLatest`, đồng thời bảo vệ kết quả bất đồng bộ cũ không ghi đè state của ID mới.

### 10.3. Kết nối route với Compose UI

```kotlin
@Composable
fun NotebookDetailContent(
    state: NotebookUiState,
    onUp: () -> Unit
) {
    Column {
        TextButton(onClick = onUp) {
            Text("Về Thư viện")
        }

        when (state) {
            NotebookUiState.Loading ->
                CircularProgressIndicator()

            NotebookUiState.InvalidLink ->
                Text("Liên kết sổ tay không hợp lệ")

            NotebookUiState.NoCachedCopy ->
                Text("Chưa có dữ liệu sổ tay trên thiết bị")

            NotebookUiState.AccessDenied ->
                Text("Bạn không có quyền xem sổ tay này")

            is NotebookUiState.Error ->
                Text(state.message)

            is NotebookUiState.Content -> {
                Text(
                    text = state.title,
                    style = MaterialTheme.typography.titleLarge
                )
                Text(state.description)
            }
        }
    }
}
```

`NotebookDetailContent` dùng UI state thuần, không quan tâm launcher/link. Khi kết nối thật, một `NotebookDestination` lấy ViewModel theo scope của entry, gọi `collectAsStateWithLifecycle()` và chuyển state xuống component này. Cấu trúc đó cũng giúp Preview/test mà không cần khởi động Android deep link thật.

## 11. Back, Up và hai loại back stack

Đây là phần dễ gây nhầm lẫn nhất của bài.

Android có **task back stack** gồm Activity, còn Navigation Compose quản lý **navigation back stack** gồm các đích trong graph. Trong một app single-Activity, nhiều lần chuyển màn hình xảy ra **bên trong cùng Activity**, không tương ứng với việc tạo Activity mới.

### 11.1. Trường hợp mở từ launcher rồi chọn sổ tay

Một hành trình đơn giản:

```text
Android task:
[MainActivity]

Navigation back stack:
[LibraryRoute] → [NotebookRoute(nb-42)]
```

Tại màn hình chi tiết, Back có thể pop `NotebookRoute` để trở về `LibraryRoute`. Up cũng thường về Thư viện vì đó là cấp cha.

### 11.2. Trường hợp mở link từ một app khác

Một link có thể được kích hoạt từ email, trình duyệt hoặc một app bên ngoài. **Hành vi back stack phụ thuộc Intent flags và cách Android đưa Activity vào task**.

Theo mô hình Navigation thông thường:

- Khi implicit deep link được mở với `FLAG_ACTIVITY_NEW_TASK`, Navigation có cơ chế tạo back stack phù hợp với các start destination trong graph; Back có thể đưa người dùng đi lên bên trong ứng dụng.
- Khi không có `NEW_TASK`, deep-link Activity có thể nằm trong task của ứng dụng đã gọi. Back từ đích có thể trở về **ứng dụng trước đó**, còn Up đưa tới cấp cha trong app.
- Nếu app đã có task tồn tại, việc mở lại có thể tương tác với task đó theo launch mode/flags; không được suy ra một chuỗi Activity cố định cho mọi thiết bị.

```mermaid
flowchart LR
    A[Người dùng vào từ launcher] --> B[Library]
    B --> C[Notebook nb-42]
    C -- Back --> B
    X[Người dùng vào từ trình duyệt] --> Y[Notebook nb-42]
    Y -- Back theo task thực tế --> X
    Y -- Up theo phân cấp --> B
```

Sơ đồ là minh họa hai kiểu kỳ vọng, **không phải cam kết Android luôn tạo đúng hai stack đó**. Điều cần bảo vệ là người dùng không bị kẹt, không mất nội dung, không bị tạo các bản sao vô nghĩa.

### 11.3. Up không đơn giản là gọi Back

**Back** thường quay lại lịch sử thực tế. **Up** thể hiện mối quan hệ phân cấp trong ứng dụng, như **Chi tiết sổ tay → Thư viện**.

Với một link mở đích khi Thư viện chưa nằm trong navigation stack, gọi `navController.popBackStack()` duy nhất có thể thoát ứng dụng thay vì mở Thư viện. Một handler Up có chủ đích cần tìm hoặc điều hướng tới đích cha:

```kotlin
fun navigateUpToLibrary(
    navController: NavHostController
) {
    val found = navController.popBackStack<LibraryRoute>(
        inclusive = false
    )

    if (!found) {
        navController.navigate(LibraryRoute) {
            launchSingleTop = true
        }
    }
}
```

Hàm này cần import `NavHostController` và API typed `popBackStack` tương ứng với phiên bản Navigation. Đây là chính sách “Up tới Thư viện” của sản phẩm; các ứng dụng có navigation graph lồng nhau hoặc nhiều tab có thể cần chính sách khác, chẳng hạn giữ đúng back stack của tab hiện tại.

**Không chặn system Back và luôn gọi Up.** Làm vậy có thể phá kỳ vọng người dùng vừa nhấn link trong trình duyệt sẽ quay lại trình duyệt bằng Back.

### 11.4. Android 12+ và root launcher Activity

Trên Android 12 (API 31) trở lên, thao tác Back tại **root launcher Activity** thường đưa task về nền thay vì trực tiếp finish Activity như một số hành vi trước đây. Vì vậy đừng đặt logic “mỗi lần Back ở root thì xóa toàn bộ state” dựa trên giả định cũ.

Khi kiểm thử, ghi rõ Android version, nguồn mở (launcher hay link), state của task và kết quả Back/Up. Không đánh đồng việc quay về launcher với việc Activity chắc chắn đã bị hủy.

## 12. Tránh mở lặp: cold start, warm start và onNewIntent

Cùng một URI có thể đến trong những tình huống khác nhau:

| Tình huống | Có thể xảy ra | Điểm chú ý |
| --- | --- | --- |
| **Cold start** | App chưa có Activity chạy, OS tạo Activity bằng Intent link. | Điều hướng deep link đúng một lần khi graph sẵn sàng. |
| **Warm start** | App còn process/task, OS đưa Activity hoặc task lên trước. | Có thể tạo instance mới hoặc gửi `onNewIntent` tùy launch mode/flags. |
| **Hot start** | App đang mở, người dùng kích hoạt một link mới. | Không giữ dữ liệu ID cũ hoặc thêm destination trùng một cách vô ý. |
| **Hai link liên tiếp** | Mở `nb-42` rồi `nb-43`. | Đảm bảo mỗi event có ID riêng và kết quả trả về không bị trộn. |

### 12.1. Giữ launchMode chuẩn khi dùng Navigation

Android Navigation khuyến nghị dùng launch mode mặc định **`standard`** nếu không có lý do đặc biệt. Với cấu hình thông thường, Navigation có cơ chế xử lý deep link từ Intent lúc Activity được tạo.

Đừng thêm `singleTask` hoặc `singleTop` chỉ vì muốn “có một màn hình duy nhất”; chúng có thể thay đổi task và cách Intent được giao. Nếu business requirement thực sự cần tái sử dụng Activity, phải xử lý `onNewIntent` và bảo đảm chỉ một nơi điều hướng.

### 12.2. Khi dùng singleTop, xử lý onNewIntent có chủ đích

Ví dụ **chỉ áp dụng khi dự án đã chủ động chọn launch mode tái sử dụng Activity**:

```kotlin
class MainActivity : ComponentActivity() {
    private var activeNavController: NavHostController? = null

    override fun onCreate(
        savedInstanceState: Bundle?
    ) {
        super.onCreate(savedInstanceState)

        setContent {
            val controller = rememberNavController()

            SideEffect {
                activeNavController = controller
            }

            NotebookAppNavHost(
                navController = controller
            )
        }
    }

    override fun onNewIntent(intent: Intent) {
        super.onNewIntent(intent)
        setIntent(intent)

        // Chỉ gọi một lần cho Intent mới.
        activeNavController?.handleDeepLink(intent)
    }

    override fun onDestroy() {
        activeNavController = null
        super.onDestroy()
    }
}
```

Đoạn này mô tả **ý tưởng chuyển Intent vào Navigation**. `NotebookAppNavHost(navController)` là Composable dựng graph đã định nghĩa ở phần 7 và dùng controller được truyền vào; không tạo controller thứ hai trong graph. Cần các import `ComponentActivity`, `Bundle`, `Intent`, `setContent`, `SideEffect`, `NavHostController`, `rememberNavController` và `handleDeepLink` theo phiên bản AndroidX tương ứng.

**Cẩn thận các tình huống thực tế:**

- Nếu Intent mới đến trước khi controller được tạo, cần hàng đợi/pending intent hoặc cơ chế chuyển giao an toàn.
- Không gọi `handleDeepLink` **cả** ở `onNewIntent` **và** một `LaunchedEffect(intent.data)` cho cùng sự kiện.
- Không gọi lại `handleDeepLink(activity.intent)` từ `onResume` vô điều kiện; mỗi lần quay về app có thể mở thêm một notebook.
- `setIntent(intent)` cập nhật Intent của Activity khi cần đọc về sau, nhưng **không tự làm Navigation điều hướng**.
- Nếu không có lý do đặc biệt, tránh độ phức tạp này bằng `standard` và để Navigation handle deep link mặc định.

### 12.3. Đừng giải quyết mọi trùng lặp bằng global flag

Một cờ như `hasOpenedDeepLink = true` trong singleton có thể vô tình chặn link `nb-43` sau link `nb-42`, hoặc giữ trạng thái cũ sau process death. Nếu hệ thống thật sự cần chống xử lý lặp, dùng nhận diện sự kiện theo **Intent/request identity** với vòng đời rõ, và đặt trong đúng tầng sở hữu; không dùng một Boolean toàn cục.

Với thao tác người dùng trong app, `launchSingleTop` có thể tránh stack trùng ở đỉnh. Với deep link từ ngoài app, xử lý theo hợp đồng Navigation/task và kiểm thử thực tế.

## 13. Đăng nhập, phân quyền và link riêng tư

Một liên kết có thể được mở khi:

- Người dùng đã đăng nhập đúng tài khoản.
- Người dùng chưa đăng nhập.
- Người dùng đã đổi sang một tài khoản không sở hữu sổ tay.
- Máy offline và quyền đã cached hoặc chưa xác minh được.
- Sổ tay đã bị xóa, bị thu hồi chia sẻ hoặc chuyển chủ sở hữu.

**ID hợp lệ không đồng nghĩa được phép đọc.** Không bao giờ bỏ qua authorization vì link được Android xác minh.

### 13.1. Luồng điều hướng khi chưa đăng nhập

```mermaid
flowchart TD
    A[Nhận link /notebooks/nb-42] --> B{ID hợp lệ?}
    B -- Không --> I[Thông báo link không hợp lệ]
    B -- Có --> C{Đã xác thực?}
    C -- Không --> L[Đăng nhập]
    L --> D[Giữ đích yêu cầu nb-42]
    C -- Có --> E[Kiểm tra quyền truy cập]
    D --> E
    E -- Được phép --> F[NotebookRoute nb-42]
    E -- Bị từ chối --> G[Thông báo không có quyền]
    E -- Chưa xác định do offline --> H[Trạng thái offline / thử lại]
```

Một cách tổ chức:

1. Phân tích ID từ URI, giới hạn độ dài/ký tự.
2. Nếu chưa đăng nhập, lưu **đích mong muốn** (chỉ ID/route nhỏ) ở nơi phù hợp với auth flow.
3. Sau khi đăng nhập thành công, kiểm tra quyền theo **tài khoản mới**.
4. Chỉ điều hướng/hiển thị nội dung khi có quyết định phù hợp.
5. Khi đăng xuất hoặc đổi tài khoản, làm sạch dữ liệu đang giữ từ tài khoản trước theo chính sách sản phẩm.

`SavedStateHandle` có thể giữ `pendingNotebookId` hoặc route nhỏ qua recreation, nhưng không dùng saved state như kho lưu nội dung riêng tư dài hoặc token nhạy cảm.

### 13.2. Đừng phân quyền bằng việc kiểm tra mỗi title

Một app offline-first có thể lưu bản copy cũ của sổ tay được chia sẻ. Sau khi quyền truy cập bị thu hồi trên server, cache có thể chưa kịp cập nhật. Nếu sản phẩm bảo mật dữ liệu nhạy cảm, chính sách offline phải quy định khi nào được hiển thị bản cached, khi nào cần xác minh lại và cách xóa dữ liệu sau thu hồi quyền.

Không thể bảo đảm quyền thời gian thực khi thiết bị đang offline mà không có thiết kế riêng. Hãy thể hiện đúng giới hạn thay vì giả định “có bản ghi trong Room” tức là luôn được phép xem.

### 13.3. Mã lỗi phải giúp người dùng hiểu vấn đề

Không nên gom mọi tình huống thành “Không tìm thấy”:

| Tình huống | Thông điệp ví dụ |
| --- | --- |
| Sai dạng URL/ID | “Liên kết sổ tay không hợp lệ.” |
| Chưa đăng nhập | “Đăng nhập để mở sổ tay này.” |
| Không có quyền | “Bạn không có quyền truy cập sổ tay.” |
| Offline, chưa có bản cached | “Không có bản sao trên thiết bị. Hãy thử lại khi có mạng.” |
| Sổ tay thật sự đã bị xóa | “Sổ tay này không còn tồn tại.” |
| Lỗi tạm thời | “Không tải được sổ tay. Thử lại.” |

Việc phân biệt này phải dựa trên dữ liệu và kết quả từ tầng nghiệp vụ; UI không nên tự suy đoán sổ tay đã bị xóa chỉ vì `Room` chưa trả bản ghi.

## 14. Room, WorkManager và trạng thái khi chuyển task

Nếu người dùng đang chỉnh sửa một ghi chú trong sổ tay rồi nhấn link khác, hoặc chuyển ra trình duyệt, các dữ liệu quan trọng không nên chỉ sống trong bộ nhớ của Composable.

### 14.1. Tách ba loại state

| Loại state | Ví dụ | Nơi phù hợp |
| --- | --- | --- |
| **Navigation identity** | `notebookId = "nb-42"` | Route/`SavedStateHandle`. |
| **UI state tạm thời** | Tab đang chọn, đoạn danh sách đang cuộn | `rememberSaveable`/ViewModel tùy phạm vi. |
| **Dữ liệu bền vững** | Tên sổ tay, ghi chú, bản nháp quan trọng, sync pending | Room/repository và lưu trữ bảo mật phù hợp. |

ViewModel thường sống qua configuration change trong cùng scope, nhưng không sống qua system-initiated process death. Khi Activity mới được tạo từ deep link, ViewModel mới phải dùng ID để nạp state từ repository; đừng trông chờ ViewModel cũ.

### 14.2. Khi có bản nháp chưa lưu

Người dùng có thể:

1. Mở notebook từ launcher.
2. Vào trang chỉnh sửa và gõ thay đổi.
3. Nhấn một link trong trình duyệt dẫn đến notebook khác.
4. Quay lại app hoặc chuyển task.

Nếu form có dirty draft, cần chính sách rõ:

- Tự lưu draft vào Room theo revision;
- Hoặc yêu cầu người dùng xác nhận trước khi bỏ chỉnh sửa;
- Hoặc giữ bản nháp có thể khôi phục theo luồng phù hợp.

Không để xử lý deep link mới gán lại state form cũ bằng dữ liệu từ Room khi người dùng vẫn có thay đổi chưa lưu. Bài toán này độc lập với việc link được mở từ nguồn nào.

### 14.3. WorkManager không được enqueue do mỗi lần render màn hình

Nếu khi mở notebook cần đồng bộ, không đặt:

```kotlin
@Composable
fun BadNotebookScreen(
    syncNow: () -> Unit
) {
    // Sai: composition có thể chạy lại.
    syncNow()
    Text("Đang tải sổ tay")
}
```

Thay vào đó, ViewModel/use case có thể quyết định khi nào cần refresh, còn scheduler của WorkManager dùng chính sách phù hợp (ví dụ **unique work** theo sổ tay/tài khoản nếu đáp ứng yêu cầu). Room vẫn là nguồn dữ liệu cục bộ quan sát được; WorkManager cập nhật Room khi công việc hoàn thành.

Khi link `nb-42` được kích hoạt hai lần, không được tự tạo hai công việc đồng bộ tốn tài nguyên chỉ vì UI dựng lại.

### 14.4. Đúng sổ tay, đúng trạng thái đồng bộ

Một link mở `nb-42` khi chưa có mạng có thể hiển thị:

```text
Học Kotlin và Compose
Đã lưu trên thiết bị — đang chờ đồng bộ
```

Thông báo này không đồng nghĩa server đã nhận tất cả thay đổi. Khi WorkManager cập nhật trạng thái qua repository/Room, ViewModel phát UI state mới; nguồn mở từ launcher hay liên kết đều thấy trạng thái đúng sau khi dữ liệu thay đổi.

## 15. Không dùng Intent flags tùy tiện để sửa điều hướng

Các cờ và launch mode ảnh hưởng Activity/task, không chỉ Navigation Compose.

| Cấu hình | Tác động thường gặp | Rủi ro nếu dùng vô cớ |
| --- | --- | --- |
| `launchMode="standard"` | Tạo Activity instance mới theo điều kiện thông thường. | Có thể có nhiều instance nếu caller/flags tạo ra tình huống đó. |
| `singleTop` / `FLAG_ACTIVITY_SINGLE_TOP` | Dùng lại Activity khi đã ở đỉnh task phù hợp, nhận `onNewIntent`. | Deep link không tự xử lý nếu thiếu forwarding. |
| `FLAG_ACTIVITY_NEW_TASK` | Tác động task chứa Activity mới, có thể đưa task đã có lên trước. | Back/Recents khác với kịch bản bắt đầu trong cùng task. |
| `FLAG_ACTIVITY_CLEAR_TOP` | Xử lý Activity đã có trong stack, loại các Activity phía trên theo quy tắc Android. | Có thể hủy trạng thái/Activity người dùng đang dùng. |
| `singleTask` | Tổ chức hoặc tái sử dụng task theo launch mode. | Hành vi có thể bất ngờ, đặc biệt với link từ bên ngoài. |

Không có “bộ flags đúng cho mọi app”. Hãy bắt đầu từ **behavior mặc định**, sau đó bổ sung flags khi có yêu cầu cụ thể và test cả:

- Launcher khi app chưa chạy.
- Launcher khi app đã có task ở nền.
- Link từ trình duyệt khi app chưa chạy.
- Link từ trình duyệt khi app đã chạy.
- Home, Recents, system Back và app bar Up.
- Nhiều phiên bản Android.

Nếu cố dùng `CLEAR_TASK` hoặc `NEW_TASK` để mọi link luôn mở “trang đầu”, bạn có thể khiến người dùng mất hành trình đang làm và trái mục tiêu mở đúng notebook.

## 16. Đừng nhầm cùng giao diện với cùng lịch sử Back

Yêu cầu “giữ hành vi nhất quán” thường bị diễn giải quá mức thành:

> “Dù mở từ launcher hay từ link, nhấn Back phải luôn trở về Thư viện.”

Đó **không phải quy tắc phổ quát**. Khi người dùng đang đọc email và nhấn link notebook, Back có thể hợp lý hơn nếu đưa họ về email. Trong khi đó, Up từ tiêu đề notebook có thể đưa tới Thư viện theo phân cấp.

Hãy định nghĩa hai câu hỏi riêng:

1. **Nội dung và thao tác có giống nhau không?** Có: cùng `NotebookRoute`, cùng ViewModel/repository và quy tắc authorization.
2. **Back phải đi đâu?** Trả lời theo task thực tế và điều hướng do hệ thống/Navigation quản lý, không dựa vào mong muốn “mọi đường đều trở về Thư viện”.

Một test thất bại nếu sổ tay `nb-42` hiển thị dữ liệu khác hoặc bị từ chối quyền khác nhau vì nguồn mở. Một test **không nên** thất bại chỉ vì Back từ deep link quay về browser theo hành vi task phù hợp.

### 16.1. Trạng thái “mở từ link” có nên nằm trong UI state?

Chỉ khi sản phẩm có hành vi nghiệp vụ **thật sự khác nhau**. Ví dụ, nếu từ link mời cộng tác phải hiển thị một flow xác nhận lời mời, có thể cần tham số hoặc trạng thái riêng.

Không lưu `openedFromLauncher` hoặc `openedFromDeepLink` chỉ để quyết định màu, dữ liệu hoặc quyền của cùng một notebook. Nguồn mở không phải đặc tính của bản ghi sổ tay.

## 17. Kiểm thử bằng ADB: launcher, deep link và App Links

Các ví dụ dưới dùng:

```text
Application ID: org.example.notebooks
Activity:       org.example.notebooks.MainActivity
URL:            https://notebooks.example.org/notebooks/nb-42
```

Chúng là **giá trị minh họa**, phải thay bằng package, Activity và domain thực sự khi thử. Bạn cần cài app trên emulator/thiết bị và có `adb` hoạt động.

### 17.1. Khởi động qua launcher intent

```bash
adb shell am start -W \
  -a android.intent.action.MAIN \
  -c android.intent.category.LAUNCHER \
  -n org.example.notebooks/.MainActivity
```

Ở Windows PowerShell hoặc `cmd`, chạy trên **một dòng** thay vì dùng dấu `\` kiểu shell Unix:

```text
adb shell am start -W -a android.intent.action.MAIN -c android.intent.category.LAUNCHER -n org.example.notebooks/.MainActivity
```

Kỳ vọng khi chưa có task: app hiển thị Thư viện sổ tay. Nếu app đã có task ở nền, việc nhấn icon launcher thực tế có thể đưa task lên ở màn hình đang mở; **không ép launcher luôn reset về Thư viện** nếu không có chủ đích thiết kế rõ.

### 17.2. Khởi động bằng deep link, giới hạn package để thử handler

```text
adb shell am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d "https://notebooks.example.org/notebooks/nb-42" -p org.example.notebooks
```

Lệnh này kiểm tra app có xử lý một `ACTION_VIEW` cho URL tương ứng hay không. Do dùng `-p` để giới hạn package, nó **không chứng minh App Links verification** sẽ tự định tuyến từ browser thực tế.

### 17.3. Thử link bằng resolver tự nhiên của Android

```text
adb shell am start -W -a android.intent.action.VIEW -c android.intent.category.BROWSABLE -d "https://notebooks.example.org/notebooks/nb-42"
```

Không chỉ định `-p`. Android sẽ chọn handler dựa trên trạng thái link verification và cài đặt người dùng. Với domain minh họa chưa được sở hữu/xác minh, link có thể mở browser hoặc không được chọn vào app. Đây là hành vi cần mong đợi ở môi trường thử chưa cấu hình App Links thật.

### 17.4. Kiểm tra trạng thái xác minh domain

```text
adb shell pm get-app-links org.example.notebooks
```

Trạng thái cụ thể và cú pháp công cụ có thể khác theo Android version. Có thể dùng công cụ quản lý domain verification và Android Settings để kiểm tra quyền **Open supported links**. Khi kiểm thử tự động, lưu lại OS version và trạng thái domain association để không kết luận nhầm lỗi Navigation khi vấn đề nằm ở domain verification.

### 17.5. Kiểm tra cold start và warm start

Với cold start, có thể force-stop app **trong môi trường test**, sau đó mở link:

```text
adb shell am force-stop org.example.notebooks
adb shell am start -W -a android.intent.action.VIEW -d "https://notebooks.example.org/notebooks/nb-42" -p org.example.notebooks
```

Trong production, không yêu cầu người dùng chạy `force-stop`; đây chỉ là công cụ kiểm thử. Khi warm start, để app ở nền, mở link từ browser rồi xác nhận ID và UI state đúng.

**Không lấy thành công của một lệnh ADB làm bằng chứng mọi đường vào hoạt động**: lệnh có `-p`, intent flags hoặc context task khác với thao tác thật từ launcher/browser.

## 18. Ma trận kiểm thử hành vi nhất quán

Một bộ kiểm thử có thể lặp lại:

| Mã ca | Đường vào / điều kiện | Kỳ vọng |
| --- | --- | --- |
| L1 | Mở launcher sau cài đặt mới | Thư viện hiển thị, không có notebook giả. |
| L2 | Mở `nb-42` từ Thư viện | Cùng Notebook screen, ID và dữ liệu đúng. |
| D1 | Deep link `nb-42` khi app chưa chạy | Mở đúng ID hoặc phản hồi có lý do nếu chưa có quyền/cache. |
| D2 | Deep link `nb-42` khi app đang ở nền | Không xử lý trùng hoặc crash. |
| D3 | Đang xem `nb-42`, nhận link `nb-43` | Đích chuyển sang `nb-43`; không hiển thị dữ liệu `nb-42`. |
| D4 | Hai lần mở cùng `nb-42` | Không tạo hàng loạt destination/work không cần thiết. |
| D5 | Link ID rỗng, sai ký tự hoặc path thừa | Không crash, từ chối với thông điệp phù hợp. |
| A1 | App Link đã verified | Nhấn URL có thể chuyển vào app theo chính sách Android/cài đặt người dùng. |
| A2 | Domain chưa verified hoặc link association bị tắt | Browser/fallback hoạt động; không suy lỗi Room. |
| S1 | Link sổ tay riêng tư khi chưa đăng nhập | Đăng nhập rồi xác minh quyền trước khi hiển thị. |
| S2 | Link tới sổ tay người dùng không có quyền | Không rò rỉ tên/nội dung, hiển thị phản hồi phù hợp. |
| O1 | Mở sổ tay đã cached khi offline | Hiển thị bản cục bộ và trạng thái sync chính xác. |
| O2 | Mở sổ tay chưa cached khi offline | Không khẳng định sai là sổ tay không tồn tại. |
| B1 | Back sau điều hướng từ Thư viện | Quay về Thư viện trong navigation stack. |
| B2 | Back sau khi nhấn link trong browser | Tuân theo task/back stack thực tế đã quan sát. |
| B3 | Up từ notebook mở bằng link | Tới cấp cha Thư viện theo chính sách sản phẩm. |
| R1 | App vào nền, Activity bị tái tạo | Load lại từ route ID/Room, không mất data đã lưu. |
| R2 | Hai tài khoản đổi phiên đăng nhập | Không hiển thị cache riêng tư của account trước. |
| P1 | Mở notebook nhiều lần | Không enqueue WorkManager trùng vô cớ. |

Để nghiệm thu, ghi lại **bối cảnh khởi động**, Android version, Intent flags, link verification state, app state (cold/warm) và kết quả thực tế. Chỉ ghi “Back đúng/sai” mà không ghi nguồn mở sẽ khó tái hiện lỗi.

## 19. Kiểm thử route và URI tách khỏi Android task

Không phải mọi kịch bản phải chạy UI test đầy đủ. Tách kiểm tra dữ liệu đầu vào và behavior:

### 19.1. Unit test bộ phân tích URL

```kotlin
import android.net.Uri
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Test

class NotebookLinkParserTest {

    @Test
    fun validNotebookLinkReturnsId() {
        val uri = Uri.parse(
            "https://notebooks.example.org/notebooks/nb-42"
        )

        assertEquals(
            "nb-42",
            parseNotebookLink(uri)
        )
    }

    @Test
    fun wrongHostIsRejected() {
        val uri = Uri.parse(
            "https://other.example.org/notebooks/nb-42"
        )

        assertNull(parseNotebookLink(uri))
    }

    @Test
    fun extraPathSegmentIsRejected() {
        val uri = Uri.parse(
            "https://notebooks.example.org/notebooks/" +
                "nb-42/extra"
        )

        assertNull(parseNotebookLink(uri))
    }

    @Test
    fun encodedSlashInIdIsRejected() {
        val uri = Uri.parse(
            "https://notebooks.example.org/notebooks/%2Fsecret"
        )

        assertNull(parseNotebookLink(uri))
    }
}
```

Vì dùng Android `Uri`, các test này cần môi trường Android instrumentation hoặc Robolectric phù hợp; không mặc định chạy thành công trên JVM test thuần mà chưa có Android API implementation.

### 19.2. Test ViewModel với Fake Repository

Tạo repository giả có hai sổ tay:

```text
nb-42 → "Học Kotlin và Compose"
nb-43 → "Room và WorkManager"
```

Sau đó kiểm tra:

- Khi `notebookId = nb-42`, ViewModel chỉ phát dữ liệu `nb-42`.
- Khi route mới trỏ `nb-43`, UI destination tương ứng đọc `nb-43`.
- ID sai định dạng → `InvalidLink` mà không gọi repository.
- Chưa cached → `NoCachedCopy`, không tự đưa thành lỗi quyền.
- Không có quyền → hiển thị `AccessDenied` khi đã tích hợp nguồn authorization.
- Khi Room phát dữ liệu mới, Compose cập nhật mà không cần biết nguồn mở.

### 19.3. Navigation UI test

Dùng test host/`TestNavHostController` hoặc navigation testing APIs phù hợp với phiên bản AndroidX để xác minh:

1. Nhấn nút ở `LibraryScreen` đi đến `NotebookRoute("nb-42")`.
2. Deep link tương ứng cũng đi đến **cùng đích**.
3. Nhấn Up đến cấp cha.
4. Nhấn Back đi theo back stack của test graph.
5. Nhấn link khác không để state của ID cũ xuất hiện ở ID mới.

**Giới hạn:** Navigation unit/UI test không mô phỏng toàn bộ hành vi task của OS. Back qua browser, launcher, app link verification và multi-task phải được thử thêm trên thiết bị.

### 19.4. Thử trên thiết bị vật lý

Đặc biệt cần kiểm tra:

- Launcher khi app có task trong Recents.
- Link mở từ email, browser và ứng dụng nhắn tin.
- Back bằng cử chỉ ở các Android version phù hợp.
- Màn hình nhỏ/landscape và font lớn khi toolbar có nút Up.
- Mạng yếu, offline và tài khoản đổi phiên.
- Trường hợp mở link ngay sau khi update app hoặc đổi cấu hình domain.

## 20. Bài thực hành: launcher và link cùng mở một sổ tay

### 20.1. Dữ kiện

Ứng dụng **Sổ tay Offline** có hai bản ghi trong Room:

| notebookId | title | cached | user có quyền |
| --- | --- | --- | --- |
| `nb-42` | “Học Kotlin và Compose” | Có | Có |
| `nb-43` | “Room và WorkManager” | Có | Có |

Ứng dụng có:

```text
Package:        org.example.notebooks
Launcher:       MainActivity
Start route:    LibraryRoute
Deep link:      https://notebooks.example.org/notebooks/{notebookId}
API/Room:       cùng NotebookRepository
Sync:           WorkManager, không phụ thuộc nguồn mở
```

Người dùng thực hiện:

1. Nhấn icon ứng dụng, vào Thư viện.
2. Mở `nb-42`, bấm Back trở về Thư viện.
3. Trong browser, nhấn link `https://notebooks.example.org/notebooks/nb-42`.
4. Trong app, bấm nút **Up**.
5. Quay lại browser, nhấn link `https://notebooks.example.org/notebooks/nb-43`.
6. Mất mạng, nhấn lại link `nb-43` và kiểm tra bản cached.
7. Đổi sang tài khoản không có quyền xem `nb-42` rồi nhấn link cũ.

**Giả định:** Các link trong bài đã được app nhận/route xử lý khi test; bài không giả định domain ví dụ đã được Android verified thật. Không được mặc định mọi lần Back quay về Thư viện, vì còn tùy task/Intent flags.

### 20.2. Nhiệm vụ

1. Vẽ luồng từ launcher đến `NotebookRoute("nb-42")` và từ URL đến cùng route.
2. Viết hai `intent-filter` cơ bản trong manifest cho launcher và HTTPS link.
3. Khai báo `LibraryRoute`, `NotebookRoute(notebookId)` và deep link cho route thứ hai.
4. Giải thích vì sao `NotebookViewModel` chỉ cần ID và repository, không cần tham số `openedFromLink`.
5. Phân biệt Back và Up ở bước 3–4.
6. Nêu biện pháp tránh gọi `navigate(...)` hai lần cho cùng Intent.
7. Khi mất mạng ở bước 6, UI nên hiển thị điều gì? Có được báo “sổ tay không tồn tại” nếu Room chưa cached không?
8. Ở bước 7, có được hiển thị bản cached của tài khoản trước vì URL có đúng ID không?
9. Nếu cấu hình `singleTop` khiến Activity nhận `onNewIntent`, cần làm gì để Navigation xử lý link mới?
10. Đề xuất ít nhất sáu ca kiểm thử, gồm cold/warm start, links liên tiếp, Back/Up, domain verification và quyền riêng tư.
11. Nêu tại sao thao tác mở link không được tạo lặp WorkManager request trong mỗi lần recomposition.
12. Giải thích vì sao một lần ADB `am start ... -p package` chưa đủ chứng minh App Links thực sự verified.

### 20.3. Tự đối chiếu

<details>
<summary>Đáp án tham khảo và lý do</summary>

**1.** Cả hai đường dẫn kết thúc ở `NotebookRoute("nb-42")`, rồi destination ViewModel lấy ID để đọc repository/Room. Launcher thường đi qua Thư viện; deep link có thể đi thẳng đến chi tiết.

**2.** Cần `ACTION_MAIN`/`CATEGORY_LAUNCHER` và `ACTION_VIEW`/`DEFAULT`/`BROWSABLE` cho HTTPS host/path đã đăng ký, `android:exported="true"` ở Activity nhận. Muốn verified App Links cần cấu hình domain và Digital Asset Links thật.

**3.** Dùng type-safe routes và `navDeepLink<NotebookRoute>(basePath = ...)` trong một navigation graph. Không tạo hai màn hình chi tiết khác nhau cho hai điểm vào.

**4.** Nguồn mở không quyết định dữ liệu; `notebookId` cùng quyền người dùng và repository mới quyết định nội dung. Tham số nguồn mở chỉ thêm nếu có quy tắc nghiệp vụ thực sự cần.

**5.** Back đi theo lịch sử navigation/task thực tế, có thể về browser khi link mở từ browser; Up đi tới cấp cha Thư viện. Không ép hai nút có cùng hành vi trong mọi bối cảnh.

**6.** Chỉ dùng một nơi xử lý intent: Navigation deep link mặc định hoặc forwarding có kiểm soát trong `onNewIntent`. Không vừa auto handle vừa `LaunchedEffect` điều hướng lại cùng link.

**7.** Nếu có cached `nb-43` và người dùng còn quyền theo chính sách offline, hiển thị bản cục bộ. Nếu chưa cached, báo chưa có dữ liệu offline hoặc yêu cầu thử lại khi có mạng; không tự suy sổ tay bị xóa.

**8.** Không. Link không cấp quyền. Cần kiểm tra session/authorization của tài khoản hiện tại; xử lý cache tách theo tài khoản và xóa/ẩn khi đổi tài khoản.

**9.** Khi Activity được dùng lại, chuyển Intent mới cho `NavController.handleDeepLink(intent)` ở đúng thời điểm controller sẵn sàng; tránh gọi lặp và xử lý lifecycle. Nếu không cần đặc biệt, dùng `standard` đơn giản hơn.

**10.** Cold launcher, warm launcher, cold deep link, warm deep link, link nb-42 rồi nb-43, Back và Up, domain verified/unverified, link sai ID, offline cached/uncached, đổi account, process death.

**11.** Recomposition có thể chạy lại nhiều lần; việc enqueue trong body Composable tạo công việc trùng. Scheduler/repository quyết định đồng bộ có idempotency/unique work phù hợp.

**12.** `-p` ép bộ resolver tìm handler trong package được chỉ định, nên không chứng minh Android sẽ tự chọn app từ link ngoài. Cần kiểm tra domain association và nhấn link không ép package.

</details>

## 21. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Giải pháp |
| --- | --- | --- |
| Tạo Activity riêng cho mỗi nguồn mở nhưng hai màn hình có logic khác | Nội dung/trạng thái không đồng nhất. | Dùng chung destination và repository. |
| Launcher lúc nào cũng gọi navigate về Thư viện trong `onResume` | Mất vị trí đang làm việc khi quay lại app. | Tôn trọng task/back stack hiện có. |
| Deep link tự parse URI rồi navigate dù Navigation đã tự xử lý | Hai destination giống nhau trong stack. | Chỉ một nơi sở hữu event điều hướng. |
| Coi Back và Up giống nhau | Từ browser không quay lại được browser hoặc không vào được cấp cha. | Back theo lịch sử, Up theo phân cấp. |
| Dùng `singleTask`/`CLEAR_TOP` để xóa stack không có lý do | Mất state, hành vi Recents khó đoán. | Ưu tiên mặc định, kiểm thử khi cần thay đổi. |
| Quên `onNewIntent` với Activity được tái sử dụng | Link mới không mở đúng notebook. | Forward tới Navigation theo chính sách được kiểm soát. |
| Dùng cờ global `handledLink` không gắn event | Chặn link tiếp theo hoặc giữ state lỗi. | Gắn dedup với intent/request identity và vòng đời. |
| Chỉ lọc URI trong manifest | Đường dẫn lạ vẫn có thể tới exported Activity. | Validate ID, action/host/path và authorization. |
| Nhầm link verified với quyền truy cập dữ liệu | Lộ notebook riêng tư. | Xác thực quyền trong repository/server. |
| Coi không có bản sao Room là notebook không tồn tại | Thông báo sai khi offline hoặc chưa cache. | State `NoCachedCopy` riêng. |
| Ghi dữ liệu theo title thay vì ID | Mở sai sổ tay trùng tên. | Route theo ID ổn định. |
| Dùng UI state giữ toàn bộ dữ liệu nhạy cảm xuyên account | Có nguy cơ hiển thị cache tài khoản cũ. | Quản lý cache/session và quyền theo principal. |
| Enqueue sync mỗi lần Composable hiển thị | WorkManager tạo công việc dư thừa. | Trigger ở use case, dùng chính sách unique work phù hợp. |
| Chỉ thử link bằng ADB `-p package` | Không phát hiện lỗi xác minh App Links. | Test resolver tự nhiên và domain association. |
| Chỉ test cold start | Warm link, task và onNewIntent còn lỗi. | Test ma trận cold/warm/hot, Back/Up/Recents. |
| Bỏ qua process death | Không khôi phục sổ tay/bản nháp. | Lưu ID và dữ liệu theo scope phù hợp, khôi phục từ Room. |

## 22. Checklist trước khi phát hành

- [ ] Launcher và link dùng chung entry Activity/navigation graph khi hợp lý.
- [ ] Có một đích `NotebookRoute` duy nhất cho một notebook ID.
- [ ] Route chỉ mang ID/tham số nhỏ, không đẩy cả entity qua Intent.
- [ ] Manifest có `MAIN/LAUNCHER` và `VIEW/DEFAULT/BROWSABLE` đúng host/path.
- [ ] `android:exported` được khai báo tường minh và có chủ đích.
- [ ] Domain, `assetlinks.json` và signing certificate đã được cấu hình/xác minh thật.
- [ ] ID của link được validate, không chấp nhận path lạ hoặc ký tự không hợp lệ.
- [ ] Repository kiểm tra quyền theo tài khoản hiện tại, không dựa vào việc link đúng.
- [ ] Có state cho chưa đăng nhập, không có quyền, chưa cached, lỗi và loading.
- [ ] Launcher không tự reset màn hình mỗi lần Activity `onResume`.
- [ ] Deep link không bị xử lý lặp trong composition và lifecycle.
- [ ] Nếu dùng `singleTop`, đã xử lý `onNewIntent` đúng và có test cho intent mới.
- [ ] Back hoạt động đúng theo task thực tế; Up đưa tới cấp cha hợp lý.
- [ ] Không dùng flags task phá vỡ hành trình người dùng khi không cần.
- [ ] Room là nguồn dữ liệu cục bộ nhất quán cho cả hai đường mở.
- [ ] WorkManager không nhận việc trùng chỉ do mở cùng link nhiều lần.
- [ ] State màn hình và bản nháp quan trọng được giữ hoặc khôi phục sau recreation.
- [ ] Không rò dữ liệu giữa tài khoản khi link trỏ ID cũ.
- [ ] Test cold/warm start, launcher, deep link, domain verified/unverified.
- [ ] Test link nb-42 rồi nb-43, Back/Up, Home/Recents và process death.
- [ ] Test offline cached/uncached và trạng thái đồng bộ thực tế.
- [ ] UI có nhãn rõ cho Up, lỗi link, đăng nhập và các thao tác; kiểm tra TalkBack/font lớn.
- [ ] Khi phát hành qua Google Play, kiểm tra App Links với chứng chỉ ký phát hành và phiên bản Android được hỗ trợ.

## 23. Tài liệu tham khảo chính thức

- [Android Developers — Tasks and the back stack](https://developer.android.com/guide/components/activities/tasks-and-back-stack): task, Activity stack, launcher, Back và launch modes.
- [Android Developers — Create a deep link for a destination](https://developer.android.com/guide/navigation/design/deep-link): deep links, navigation graph, Back/Up và `handleDeepLink`.
- [Android Developers — Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation): typed routes và định nghĩa destination.
- [Android Developers — Verify Android App Links](https://developer.android.com/training/app-links/verify-applinks): domain verification và Digital Asset Links.
- [Android Developers — Add Android App Links](https://developer.android.com/training/app-links): thiết lập và kiểm tra HTTPS App Links.
- [Android Developers — Intents and intent filters](https://developer.android.com/guide/components/intents-filters): `MAIN`, `VIEW`, `BROWSABLE` và exported components.
- [Android Developers — Manage navigation back stack](https://developer.android.com/guide/navigation/backstack): pop, save và restore state trong Navigation.
- [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): state khi configuration change và process death.
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer): ViewModel, UI state và unidirectional data flow.
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first): Room/repository và nguồn dữ liệu cục bộ.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền bền vững, tránh enqueue trùng theo chính sách.

**Ghi nhớ:** Mục tiêu của việc mở sổ tay từ **launcher** và **liên kết** là giữ cùng **notebook ID, màn hình nội dung, nguồn dữ liệu, trạng thái offline và quyền truy cập**. Đừng giả định mọi điểm vào phải tạo cùng một back stack: **Back** phản ánh lịch sử task, còn **Up** phản ánh phân cấp trong ứng dụng. Với Navigation Compose, hãy dùng chung route và ViewModel/repository, xử lý deep link đúng một lần, xác thực URL và quyền truy cập, rồi kiểm thử cả cold/warm start lẫn App Links thật trên thiết bị.
