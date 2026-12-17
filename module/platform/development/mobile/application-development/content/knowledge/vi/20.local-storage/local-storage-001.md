# Phân biệt preference, tệp, cache, database và secure storage

## Mục tiêu và tình huống mở đầu

Ứng dụng **Kiểm Kê Nhanh** chạy trên Android và iOS cho phép nhân viên chỉnh giao diện tối, chụp ảnh kiện hàng, nhập hàng trăm phiếu kiểm kê, đọc lại các phiếu khi mất mạng và đăng nhập bằng tài khoản công ty. Khi triển khai lưu trữ, đội phát triển đặt ra năm câu hỏi:

1. Nên lưu tùy chọn **chế độ tối** ở đâu?
2. Ảnh chụp, PDF xuất báo cáo và tệp đính kèm nên nằm ở đâu?
3. Ảnh thumbnail tải lại được và kết quả tìm kiếm tạm nên được giữ bao lâu?
4. Phiếu đã bấm **Lưu**, mối quan hệ giữa phiếu và thao tác đồng bộ phải được bảo đảm thế nào?
5. **Refresh token** hoặc một khóa mã hóa có thể cất chung với lựa chọn giao diện không?

Nếu dùng một nơi lưu trữ cho tất cả, ứng dụng dễ mất dữ liệu khi hệ thống dọn cache, rò token từ plain preferences, đơ khi đọc file lớn, không tìm kiếm được theo nhiều điều kiện hoặc tạo phiếu trùng do thao tác đồng bộ không được commit cùng dữ liệu. **Lưu trữ cục bộ không phải một API duy nhất**: mỗi loại tối ưu cho kích thước, cấu trúc, tuổi thọ, mức độ bí mật và yêu cầu nhất quán khác nhau.

Bài thuộc chương **Lưu trữ cục bộ** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi module gồm thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc; xử lý vòng đời, quyền truy cập, dữ liệu offline, tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Trọng tâm bài này là **phân biệt preference, tệp, cache, database và secure storage**, biết khi nào phối hợp chúng trong cùng một ứng dụng.

Sau khi học, bạn có thể:

- Chọn nơi lưu phù hợp cho cấu hình nhỏ, file, dữ liệu tái tạo được, dữ liệu có quan hệ và credential.
- Phân biệt **persistent data**, **cache**, **backup**, **durability**, **atomic write**, **transaction**, **encryption** và **key management**.
- Dùng **Preferences DataStore** và **Room** trên Android; **UserDefaults**, **FileManager**, **NSCache/URLCache**, **SwiftData/Core Data** trên iOS theo phạm vi tương ứng.
- Giải thích vì sao **Android Keystore** quản lý khóa còn **iOS Keychain** có thể lưu credential, và vì sao storage bí mật vẫn cần threat model.
- Thiết kế việc lưu phiếu **offline-first** với transaction cho phiếu + outbox, file attachment riêng và quy tắc recover khi crash.
- Quản lý dữ liệu đúng khi xoay màn, process death, app bị xóa, backup/restore, đổi tài khoản, thiếu dung lượng hoặc hệ điều hành dọn bộ nhớ.
- Lập ma trận kiểm thử cho các loại lưu trữ và tránh những anti-pattern gây mất hoặc rò dữ liệu.

## 1. Bức tranh tổng thể: năm loại lưu trữ, năm câu hỏi khác nhau

| Loại | Câu hỏi chính | Dữ liệu phù hợp | Ví dụ Android | Ví dụ iOS |
|---|---|---|---|---|
| **Preference** | Người dùng/app đang chọn cấu hình gì? | Cặp key–value nhỏ, cấu hình | Preferences DataStore, SharedPreferences với legacy app | UserDefaults, `@AppStorage` |
| **Tệp (file)** | Cần giữ blob/tài liệu/ảnh nào? | Ảnh, PDF, JSON export, tệp đính kèm | App-specific files, MediaStore, SAF khi phù hợp | Documents, Application Support, Files/document picker |
| **Cache** | Có thể tái tạo hoặc tải lại dữ liệu này không? | Thumbnail, ảnh mạng, response tạm, preview | LruCache, cacheDir, HTTP cache | NSCache, Caches directory, URLCache |
| **Database** | Cần truy vấn, cập nhật và giữ tính nhất quán các bản ghi nào? | Phiếu, dòng hàng, quan hệ, outbox, trạng thái sync | Room/SQLite | SwiftData, Core Data, SQLite |
| **Secure storage** | Cần bảo vệ credential/khóa bí mật nào? | Refresh token, private key handle, bí mật nhỏ | Android Keystore + cơ chế lưu ciphertext phù hợp | Keychain Services |

**Điểm mấu chốt:** các loại này **không loại trừ lẫn nhau**. Một file ảnh có thể là dữ liệu bền vững trong thư mục tệp hoặc là thumbnail cache; một database có thể chứa bảng cache lẫn bảng nghiệp vụ; một secure store có thể giữ khóa dùng để mã hóa database hoặc file. Mục đích **và hợp đồng vòng đời dữ liệu** quyết định cách dùng.

### 1.1. Nhớ bằng năm ví dụ đơn giản

```text
Theme = dark
    -> Preference (cấu hình nhỏ)

photo-2084.jpg do người dùng chụp, chưa upload
    -> File bền vững + metadata trong Database

Ảnh thumbnail resize từ photo-2084.jpg
    -> Cache (có thể tạo lại)

Phiếu #2084 và các dòng hàng, trạng thái pending sync
    -> Database (cần truy vấn/transaction)

Refresh token của phiên đăng nhập
    -> Secure storage (không ghi plain preference/file)
```

### 1.2. Sơ đồ kiến trúc

```mermaid
flowchart TD
    UI["UI: Compose / SwiftUI / Views / UIKit"] --> OWNER["Screen owner / ViewModel"]
    OWNER --> SETTINGS["Settings repository"]
    OWNER --> USECASE["Inventory use cases"]
    SETTINGS --> PREF["Preference store"]
    USECASE --> REPO["Inventory repository"]
    REPO --> DB["Database: forms + outbox"]
    REPO --> FILES["Files: ảnh/tài liệu gốc"]
    REPO --> CACHE["Cache: thumbnail / HTTP"]
    USECASE --> AUTH["Session manager"]
    AUTH --> SECURE["Secure storage: credential / key"]
    AUTH --> API["HTTP API"]
    REPO --> API
```

Tầng **repository/use case** xác định người dùng đang lưu dữ liệu nghiệp vụ gì; API lưu trữ chỉ thực hiện thao tác đúng contract. Không nên để Composable/SwiftUI `body` mở database, ghi file hay gọi HTTP mỗi lần render.

## 2. Cách chọn nơi lưu: năm tiêu chí bắt buộc

Trước khi chọn một API, mô tả dữ liệu theo **năm trục**:

1. **Kích thước và cấu trúc:** một boolean, vài KB JSON, một tệp 20 MB hay hàng nghìn bản ghi có quan hệ?
2. **Mức độ bền vững:** có thể xóa và tái tạo không? Có phải giữ qua process death, restart, offline hay thay điện thoại?
3. **Bảo mật và riêng tư:** dữ liệu công khai, dữ liệu nghiệp vụ nhạy cảm hay credential có khả năng mở quyền?
4. **Kiểu truy cập:** đọc một key, đọc cả file, tìm kiếm/lọc/sắp xếp, cập nhật nhiều bản ghi cùng transaction?
5. **Vòng đời và chính sách nền tảng:** ai xóa, có backup không, có chia sẻ ra ngoài app không, có cần background access không?

### 2.1. Bảng ra quyết định nhanh

| Tình huống | Lựa chọn chính | Vì sao | Không chọn làm nguồn chân lý |
|---|---|---|---|
| Tùy chọn dark mode | Preference | Một giá trị nhỏ, không quan hệ | Room chỉ để một boolean nếu không có lý do đặc biệt |
| Ngôn ngữ giao diện đã chọn | Preference | Cấu hình nhỏ | Cache có thể bị dọn |
| Ảnh bằng chứng nhân viên vừa chụp | File bền vững + DB metadata | Blob lớn, không thể tự tái tạo | Cache directory |
| Ảnh thumbnail của ảnh gốc | Cache | Có thể resize lại | File gốc hoặc secure store |
| Danh sách phiếu được lọc theo trạng thái | Database | Truy vấn/index và quan hệ | Một JSON preference khổng lồ |
| Phiếu cùng yêu cầu đồng bộ đang chờ | Database transaction | Cần atomicity | Hai lần ghi preferences tách rời |
| Lịch sử tìm kiếm nhạy cảm có TTL | Database hoặc cache theo policy | Cần expiry và privacy | Giữ vô hạn trong preference |
| Refresh token | Secure storage | Là bearer credential cực nhạy cảm | Plain SharedPreferences/UserDefaults |
| File PDF xuất báo cáo tải lại được | File hoặc cache tùy chính sách | Cần phân biệt bản user giữ và bản tạm | Tất cả đặt trong cache vô điều kiện |
| Token access còn hiệu lực rất ngắn | Memory + secure storage nếu cần | Giảm bề mặt lưu trữ | Lưu vào log/URL |

### 2.2. Những câu hỏi trước khi code

Với từng dữ liệu, ghi rõ:

```text
Data name:
Data owner:
Is user-generated / irreplaceable?:
Sensitive?:
Structured / queryable?:
Can be recomputed / downloaded?:
Required offline?:
Required across process death?:
Backup / transfer policy?:
Deletion / retention rule?:
Consistency / transaction boundary?:
```

Ví dụ **phiếu đã commit cục bộ** có `Required offline=true`, `Can be recomputed=false`, `Queryable=true`, `Transaction required=true`: đây không phải cache, dù server có thể lưu một bản sau đồng bộ.

## 3. Những thuật ngữ dễ nhầm

| Thuật ngữ | Ý nghĩa đúng | Cảnh báo |
|---|---|---|
| **Persisted** | Dữ liệu đã được ghi vào nơi lưu bền vững theo hợp đồng | Không đồng nghĩa backup hoặc sync server |
| **Durability** | Thay đổi đã commit sống qua những lỗi/tình huống được hệ lưu trữ bảo đảm | Tùy cơ chế fsync/transaction, không suy diễn tuyệt đối |
| **Atomic write** | Thay đổi được áp toàn bộ hoặc không áp theo mức bảo đảm đã công bố | Không biến nhiều file + DB thành một transaction |
| **Transaction** | Một tập thay đổi có ranh giới commit/rollback và isolation do engine định nghĩa | Không có mặc định giữa hai storage engines |
| **Cache eviction** | Hệ thống hoặc app xóa dữ liệu cache để giải phóng tài nguyên | Cache không nên chứa bản duy nhất của dữ liệu quan trọng |
| **Backup** | Bản sao dữ liệu do chính sách hệ thống/ứng dụng tạo để khôi phục | Không tương đương realtime synchronization |
| **Sync** | Trao đổi/thống nhất trạng thái giữa thiết bị và backend | Cần xung đột, version, retry và idempotency |
| **Encryption at rest** | Mã hóa dữ liệu khi lưu | Phải bảo vệ khóa và quy định quyền truy cập trong app |
| **Secure storage** | API/cơ chế giảm rủi ro lộ secret và quản lý quyền truy cập | Không bảo đảm an toàn tuyệt đối khi app/OS bị chiếm quyền |

### 3.1. Persisted không đồng nghĩa đã đồng bộ

```mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> SavingLocally: User taps Save
    SavingLocally --> SavedLocally: Local DB transaction commits
    SavingLocally --> StorageError: Local DB commit failed
    SavedLocally --> PendingSync: Outbox operation exists
    PendingSync --> Synced: Server ACK for same operation
    PendingSync --> PendingSync: Offline / retryable error
    PendingSync --> NeedsAttention: Conflict / validation
    StorageError --> Editing: Retry / recover draft
```

**Đã lưu trên máy** là một sự thật khác **đã đồng bộ với server**. Một phiếu có thể được lưu an toàn trong database khi không có Internet; nó vẫn là `PendingSync`. Hiện `Synced` chỉ vì người dùng nhấn nút Lưu là một lỗi giao diện và nhất quán dữ liệu.

### 3.2. Backup không phải hứa hẹn khôi phục mọi thứ

Một hệ điều hành có thể sao lưu một số dữ liệu app và không sao lưu cache hoặc tệp tạm theo policy. Backup còn phụ thuộc cấu hình, quyền người dùng, thiết bị, kích thước và phương thức transfer. Không bảo đảm “cứ đặt trong Documents là chắc chắn được backup”, hay “đặt trong Keychain sẽ luôn chuyển sang thiết bị mới”. **Thiết kế recovery phải nêu rõ loại dữ liệu nào bắt buộc khôi phục**, đặc biệt với token và khóa mã hóa.

## 4. Preference: cấu hình nhỏ, không phải database thu nhỏ

**Preferences** thích hợp khi cần nhớ các lựa chọn nhỏ, ít thay đổi và đơn giản: dark mode, sort order, đơn vị hiển thị, một số cờ UX. Nó không tối ưu cho bản ghi có quan hệ, truy vấn phức tạp, hàng nghìn đối tượng hoặc các thao tác cần transaction chung với database.

### 4.1. Khi nào preference hợp lý?

- Giá trị **boolean**, `Int`, `String` và tập thuộc tính cấu hình nhỏ.
- Đọc theo **key**, thay vì join/filter theo nhiều điều kiện.
- Có giá trị mặc định hợp lý nếu key chưa tồn tại.
- Lỗi đọc có thể được xử lý bằng fallback an toàn theo chính sách.
- Không chứa token, mật khẩu, private key hoặc toàn bộ phiếu công việc.

Không nên lưu `lastViewedFormID` như một quyền truy cập: nó chỉ là **gợi ý điều hướng**; khi mở lại vẫn phải xác thực/phân quyền và kiểm tra bản ghi còn tồn tại.

### 4.2. Android: Preferences DataStore

Trên Android, **Jetpack DataStore** cung cấp API bất đồng bộ dựa trên Kotlin coroutines và `Flow`, thích hợp cho preferences hoặc dữ liệu cấu hình có cấu trúc qua Proto DataStore. Preferences DataStore dùng typed keys, `edit` để cập nhật và có cơ chế phối hợp ghi theo semantics của DataStore.

```kotlin
import android.content.Context
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.preferencesDataStore
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import java.io.IOException

// Khai báo một lần ở top-level trong file Kotlin.
private val Context.appSettingsDataStore by preferencesDataStore(
    name = "inventory_settings"
)

class DisplaySettingsRepository(private val context: Context) {
    private object Keys {
        val DARK_MODE = booleanPreferencesKey("dark_mode_enabled")
    }

    val darkModeEnabled: Flow<Boolean> =
        context.appSettingsDataStore.data
            .catch { error ->
                if (error is IOException) {
                    emit(emptyPreferences())
                } else {
                    throw error
                }
            }
            .map { preferences ->
                preferences[Keys.DARK_MODE] ?: false
            }

    suspend fun setDarkMode(enabled: Boolean) {
        context.appSettingsDataStore.edit { preferences ->
            preferences[Keys.DARK_MODE] = enabled
        }
    }
}
```

**Cần dependencies DataStore Preferences** phù hợp với phiên bản Jetpack/Kotlin của dự án. Nên inject application context, giữ **một DataStore instance cho cùng tệp trong một process** và xem tài liệu nếu cần multi-process access. `catch { emit(emptyPreferences()) }` ở ví dụ là chính sách hiển thị fallback nếu đọc lỗi I/O; không được dùng mẫu này cho dữ liệu nghiệp vụ không thể mất, và app nên ghi nhận sự cố theo logging privacy-safe.

`edit` thay đổi preference theo cơ chế giao dịch của DataStore, nhưng nó **không** gắn atomically với một transaction trong Room. Nếu phải lưu cả dark mode và dữ liệu nghiệp vụ không nhất quán, xem lại liệu việc này có thực sự là **một sự kiện nghiệp vụ** cần chung database hay không.

### 4.3. DataStore và SharedPreferences khác nhau

| Đặc điểm | Preferences DataStore | SharedPreferences |
|---|---|---|
| Hướng truy cập | `suspend`/Flow bất đồng bộ | API đồng bộ truyền thống, listener |
| Cập nhật | `edit` transaction theo DataStore | `edit` + `apply`/`commit` |
| Phản ứng dữ liệu | Flow stream | Listener hoặc đọc lại |
| Schema | Typed keys; Proto DataStore có schema rõ | Key/value đơn giản |
| Phù hợp | Cấu hình mới và hiện đại | Legacy/scope nhỏ có lý do cụ thể |
| Có phải secure store? | **Không** | **Không** |

`SharedPreferences.Editor.apply()` cập nhật bộ nhớ và lên lịch ghi ra disk theo cơ chế platform; `commit()` có semantics đồng bộ và trả trạng thái. Đừng đặt thao tác sync disk nặng trên main thread. Nếu migrate sang DataStore, cần **một kế hoạch migration** (đọc giá trị cũ, map keys, kiểm chứng, tránh hai nguồn ghi song song), không chỉ đổi tên API.

### 4.4. iOS: UserDefaults

Trên iOS, **UserDefaults** lưu những preference nhỏ theo key trong domain tương ứng. SwiftUI `@AppStorage` thuận tiện để bind UI vào key preference, nhưng bản thân nó **không phải secure store**.

```swift
import Foundation

struct DisplaySettings {
    private let defaults: UserDefaults
    private let darkModeKey = "inventory.darkModeEnabled"

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
    }

    var darkModeEnabled: Bool {
        defaults.bool(forKey: darkModeKey)
    }

    func setDarkMode(_ enabled: Bool) {
        defaults.set(enabled, forKey: darkModeKey)
    }
}
```

Đây là wrapper cho **một boolean nhỏ**; không nên chạy vòng I/O file, scan database hoặc encode megabyte ảnh trong `UserDefaults`. Khi một giá trị có ý nghĩa khác nhau giữa **“chưa thiết lập” và “false”**, `bool(forKey:)` không phân biệt được hai trạng thái: cần `object(forKey:)`, đăng ký defaults hoặc một mô hình có kiểu phù hợp.

### 4.5. SwiftUI: @AppStorage đúng phạm vi

```swift
import SwiftUI

struct AppearanceSettingsView: View {
    @AppStorage("inventory.darkModeEnabled")
    private var darkModeEnabled = false

    var body: some View {
        Toggle("Giao diện tối", isOn: $darkModeEnabled)
    }
}
```

`@AppStorage` giúp UI phản ánh preference, **không cung cấp transaction chung với Core Data/SwiftData**, không bảo vệ token và không thích hợp cho một danh sách phiếu. Trong ứng dụng thực, chuỗi giao diện phải được bản địa hóa qua resource phù hợp và có kiểm thử Dynamic Type/VoiceOver.

### 4.6. Preference và phiên đăng nhập

Có thể lưu cờ UX `hasSeenOnboarding` trong preference. Nhưng không dùng `isLoggedIn=true` làm **bằng chứng đăng nhập**, vì token có thể đã hết hạn/bị revoke, người dùng đổi tài khoản hoặc backup/restore không khôi phục credential. Trạng thái session phải được session manager xác minh từ secure store và nguồn thẩm quyền khi cần.

## 5. Tệp: nơi lưu nội dung có kích thước và định dạng riêng

**File storage** phù hợp với ảnh, video, PDF, bản export, file JSON theo hợp đồng cụ thể và các nội dung blob cần mở bằng ứng dụng khác hoặc streaming. Một file có **tên, URL/path, dung lượng, loại nội dung và quy tắc quyền truy cập**, khác với hàng nghìn bản ghi có quan hệ.

### 5.1. Phân nhóm file theo tính bền vững

| Nhóm | Ví dụ | Chính sách |
|---|---|---|
| Tệp người dùng tạo, không thể tải lại | Ảnh bằng chứng chưa upload | Lưu trong vùng bền vững của app, backup/sync theo policy |
| Tệp đính kèm đã đồng bộ | Ảnh có server ID và local revision | Metadata DB + file, xử lý thiếu file/retry |
| Tệp export người dùng chủ động chọn lưu | PDF được chia sẻ qua Files/Downloads | Theo thao tác document picker/SAF/MediaStore phù hợp |
| Tệp tải xuống có thể tải lại | Tài liệu public/thumbnail | Có thể là cache, nếu không cần offline bền vững |
| File tạm trong lúc xử lý | Chunk, bản nén tạm, ảnh vừa resize | Temp/cache, dọn khi xong hoặc startup |

**“Tệp nằm trong app” không tự đồng nghĩa “dữ liệu sẽ còn mãi”.** Hệ thống có thư mục cache/temp có thể xóa. Dữ liệu quan trọng cần nằm ở đúng vùng storage và có **quy tắc backup/retention**.

### 5.2. Android: app-specific files

Android cung cấp vùng **internal app-specific storage** như `context.filesDir` cho dữ liệu riêng app và `context.cacheDir` cho file tạm/có thể tái tạo. Với internal app-specific files, ứng dụng thường **không cần xin quyền truy cập storage toàn máy** để đọc/ghi file của chính mình.

```kotlin
import android.content.Context
import android.util.AtomicFile
import java.io.File
import java.io.FileOutputStream

fun writeManifestAtomically(
    context: Context,
    jsonBytes: ByteArray
) {
    require(jsonBytes.size <= 128 * 1024) {
        "Manifest is too large for this file policy"
    }

    val destination = File(context.filesDir, "inventory-manifest.json")
    val atomic = AtomicFile(destination)
    var stream: FileOutputStream? = null
    try {
        stream = atomic.startWrite()
        stream.write(jsonBytes)
        atomic.finishWrite(stream)
    } catch (error: Exception) {
        stream?.let { atomic.failWrite(it) }
        throw error
    }
}

fun readManifest(context: Context): ByteArray? {
    val destination = File(context.filesDir, "inventory-manifest.json")
    if (!destination.exists()) return null
    return AtomicFile(destination).openRead().use { it.readBytes() }
}
```

**Ví dụ chỉ dành cho một manifest nhỏ có thể được tạo lại**, không thay thế Room database cho phiếu nghiệp vụ. `android.util.AtomicFile` giúp tránh việc tệp đơn bị ghi dở theo semantics của API; nó **không** tạo transaction với một bảng Room hoặc hai file khác nhau. Nếu gặp thiếu dung lượng, permission/storage error hoặc process death, caller vẫn cần xử lý. Không dùng `readBytes()` cho file lớn; hãy đọc theo luồng.

**Đường dẫn không nên lấy trực tiếp từ input người dùng** như `File(filesDir, nameFromHTTP)` vì có thể xuất hiện path traversal hoặc ghi đè file khác. Tạo tên nội bộ từ ID tin cậy/UUID, xác minh parent directory và kiểm tra MIME/size của nội dung ngoại nhập.

### 5.3. Android: người dùng chọn hoặc chia sẻ tài liệu

Khi người dùng muốn chọn PDF từ thư viện hoặc lưu một bản export ra nơi họ quản lý, có thể dùng **Storage Access Framework (SAF)**, document picker hoặc **MediaStore** theo loại nội dung và phiên bản Android:

- **App-specific internal files:** riêng app, không cần storage permission tổng quát.
- **SAF/document picker:** user chọn `content://` URI và hệ thống cấp quyền truy cập phù hợp; không coi nó là filesystem path thông thường.
- **MediaStore:** tương tác với nội dung media chia sẻ theo scoped storage và permissions/policies hiện hành.
- **FileProvider:** khi chia sẻ file riêng của app, tạo `content://` URI và grant quyền tạm thời thay vì phát `file://` tùy tiện.

Các quyền ảnh/video/tài liệu phụ thuộc phiên bản Android và hành vi người dùng chọn tệp. **Không yêu cầu quyền đọc toàn bộ bộ nhớ chỉ để ghi một file vào `filesDir`.** Nếu app được cấp URI tạm từ document picker, phải hiểu khi nào cần `takePersistableUriPermission` và điều kiện URI có cho phép persist không; URI có thể không còn khả dụng khi nguồn bị xóa.

### 5.4. iOS: Documents, Application Support, Caches, tmp

| Địa điểm app sandbox | Dùng cho | Bảo lưu/backup |
|---|---|---|
| **Documents** | Tài liệu do người dùng tạo hoặc cần hiển thị/quản lý | Theo chính sách backup và app file sharing |
| **Library/Application Support** | Dữ liệu app cần giữ để hoạt động, thường không phải tài liệu người dùng thao tác trực tiếp | Thường được xem xét backup theo policy, trừ dữ liệu được đánh dấu loại trừ |
| **Library/Caches** | Dữ liệu có thể tải lại/tạo lại | Có thể bị hệ thống/app dọn, không dùng làm nguồn chân lý |
| **tmp** | File trung gian ngắn hạn | Có thể bị dọn; không bảo đảm tồn tại qua restart |
| **Keychain** | Credential nhỏ, bí mật | Không phải thư mục file; có security/backup semantics riêng |

Không hard-code đường dẫn tuyệt đối như `/var/mobile/Containers/...`, vì sandbox container có thể thay đổi. Lấy URL bằng **FileManager** theo loại directory và account/domain được OS quản lý.

### 5.5. Swift: ghi JSON tệp trong Application Support

```swift
import Foundation

struct PhotoManifest: Codable {
    let formID: UUID
    let photoFileName: String
    let capturedAt: Date
}

enum FileStoreError: Error {
    case appSupportUnavailable
}

struct ManifestFileStore {
    let manager = FileManager.default

    func manifestURL(for formID: UUID) throws -> URL {
        guard let appSupport = manager.urls(
            for: .applicationSupportDirectory,
            in: .userDomainMask
        ).first else {
            throw FileStoreError.appSupportUnavailable
        }
        let folder = appSupport.appendingPathComponent(
            "InventoryManifests",
            isDirectory: true
        )
        try manager.createDirectory(
            at: folder,
            withIntermediateDirectories: true
        )
        return folder.appendingPathComponent(
            formID.uuidString + ".json"
        )
    }

    func write(_ manifest: PhotoManifest) throws {
        let data = try JSONEncoder().encode(manifest)
        let destination = try manifestURL(for: manifest.formID)
        try data.write(to: destination, options: .atomic)
    }

    func read(formID: UUID) throws -> PhotoManifest {
        let url = try manifestURL(for: formID)
        let data = try Data(contentsOf: url)
        return try JSONDecoder().decode(PhotoManifest.self, from: data)
    }
}
```

`Data.write(options: .atomic)` dùng cách thay thế file theo semantics Foundation để giảm nguy cơ tệp **bị ghi dở**. Nó **không phải transaction giữa file và database**, không tự giải quyết conflict giữa nhiều writers, không bảo đảm backup hoặc sync. Với ảnh/video lớn, dùng `FileHandle`, streaming/download task và giới hạn bộ nhớ; đoạn `Data(contentsOf:)` chỉ hợp lý cho manifest nhỏ.

### 5.6. iOS: Data Protection và tệp từ document picker

Các file trong sandbox có thể áp **Data Protection** với mức truy cập tương ứng với yêu cầu app. Ví dụ, dữ liệu chỉ nên đọc khi thiết bị đã mở khóa có policy khác dữ liệu cần dùng trong tác vụ nền. Không đặt mức chặt nhất rồi mặc định background transfer có thể đọc file khi máy đang khóa.

Khi nhận tệp từ **UIDocumentPicker** hoặc provider ngoài sandbox, app có thể cần **security-scoped resource** theo API và URL được trả; phối hợp `startAccessingSecurityScopedResource()`/stop khi cần, và tạo bản sao vào app sandbox nếu nghiệp vụ đòi hỏi dữ liệu bền vững. Một bookmark hoặc URI được giữ lâu **không bảo đảm file ngoài vẫn tồn tại**.

### 5.7. File vs database: metadata và nội dung

Với ảnh kiện hàng:

```text
Database row:
    attachmentID = a-2084
    formID = f-2084
    storageFileName = sha256-or-UUID.jpg
    mimeType = image/jpeg
    byteLength = 2048129
    uploadState = pending

App-specific file:
    .../Attachments/sha256-or-UUID.jpg
```

DB giúp tìm **ảnh thuộc phiếu nào**, còn file lưu bytes lớn hiệu quả. **Không dựa duy nhất vào tên file để làm ID nghiệp vụ**, không ghi đường dẫn sandbox tuyệt đối dài hạn vào backend. File có thể di chuyển theo container; lưu tên tương đối/ID và giải quyết từ root directory tại runtime.

## 6. Cache: dữ liệu được phép tái tạo hoặc tải lại

**Cache là một chính sách lưu dữ liệu**, không phải một định dạng file hoặc một API duy nhất. Cache có thể nằm trong RAM, trên disk, trong HTTP cache hoặc thậm chí một bảng database được quản lý TTL/eviction. Yếu tố quyết định: **nếu cache biến mất, ứng dụng vẫn phải có đường phục hồi dữ liệu gốc hoặc hiển thị fallback trung thực**.

### 6.1. Chọn cache bằng câu hỏi “xóa ngay bây giờ thì sao?”

- Ảnh thumbnail có thể được resize lại từ ảnh gốc → **cache**.
- HTTP response GET công khai có thể fetch lại khi có mạng → **cache theo policy**, nhưng offline UX phải cân nhắc.
- Dữ liệu phiếu đã được commit trên máy mà server chưa biết → **không phải cache**.
- Refresh token cần để đăng nhập lại → **không phải cache**.
- File PDF chưa upload, do người dùng duy nhất tạo → **không phải cache**.
- Kết quả tổng hợp `countByStatus` có thể tính lại từ DB → có thể **cache** để tăng hiệu năng.

**Thử nghiệm thiết kế:** xóa toàn bộ memory/disk cache, khởi động lại ứng dụng. Dữ liệu nghiệp vụ đã lưu phải vẫn còn; chỉ mất hiệu năng hoặc cần tải/tính toán lại.

### 6.2. Các tầng cache

| Tầng | Khi nào dùng | Có thể mất lúc nào? | Điều cần kiểm soát |
|---|---|---|---|
| Memory cache | Bitmap/thumbnail trong phiên hiện tại | Memory pressure, process death | Giới hạn dung lượng và eviction |
| Disk cache | Ảnh mạng/tệp tạm | OS/app dọn cache, xóa dữ liệu app | TTL, quota, file validation |
| HTTP cache | Representation GET theo cache headers | Eviction, policy hoặc account switch | Cache-Control, ETag, auth privacy |
| Database cache | Bản ghi đọc lại được từ API | Theo chính sách cleanup của app | Freshness, nguồn chân lý, account isolation |
| Derived cache | Kết quả tổng hợp/render/resize | Thay đổi dữ liệu gốc | Invalidation khi nguồn thay đổi |

Không đặt “ưu tiên tốc độ” cao hơn quyền truy cập: dữ liệu cache của **tài khoản A** phải được cách ly khỏi **tài khoản B**, đặc biệt khi cùng API route có thể trả kết quả khác nhau theo danh tính.

### 6.3. Android: LruCache cho thumbnail trong RAM

```kotlin
import android.graphics.Bitmap
import android.util.LruCache

class ThumbnailMemoryCache(maxKilobytes: Int = 8 * 1024) {
    private val images = object : LruCache<String, Bitmap>(
        maxKilobytes
    ) {
        override fun sizeOf(key: String, value: Bitmap): Int {
            return (value.byteCount + 1023) / 1024
        }
    }

    fun get(imageID: String): Bitmap? = images.get(imageID)

    fun put(imageID: String, bitmap: Bitmap) {
        images.put(imageID, bitmap)
    }

    fun clear() = images.evictAll()
}
```

Một `LruCache` giới hạn memory theo phép tính `sizeOf` và có thể loại phần tử khi vượt ngân sách. Mã chỉ minh họa **trách nhiệm lưu thumbnail đã decode**, không thay image-loading pipeline có xử lý resize, cancellation, decoding, cache headers và account isolation. Với bitmap rất lớn, nên decode đúng kích thước hiển thị trước khi đưa vào cache. **Đừng giữ cùng bản bitmap trong nhiều cache vô hạn** hoặc tạo cache mới ở mỗi recomposition.

### 6.4. iOS: NSCache cho dữ liệu có thể loại bỏ

```swift
import Foundation

final class ThumbnailCache {
    private let storage = NSCache<NSString, NSData>()

    init(maxBytes: Int = 8 * 1024 * 1024) {
        storage.totalCostLimit = maxBytes
    }

    func imageBytes(for key: String) -> Data? {
        guard let bytes = storage.object(
            forKey: key as NSString
        ) else { return nil }
        return bytes as Data
    }

    func insert(_ bytes: Data, for key: String) {
        storage.setObject(
            bytes as NSData,
            forKey: key as NSString,
            cost: bytes.count
        )
    }

    func clear() {
        storage.removeAllObjects()
    }
}
```

`NSCache` có hành vi eviction riêng; `totalCostLimit` là gợi ý quản lý tài nguyên, **không phải cam kết FIFO/LRU chính xác hoặc dữ liệu được giữ tới khi app đóng**. Dùng nó cho dữ liệu có thể tạo lại. Với ảnh trong sản phẩm, cần cân nhắc **đã decode hay mới là bytes nén**, vì chi phí RAM của ảnh bitmap có thể khác xa kích thước JPEG.

### 6.5. Disk cache và HTTP cache

Android dùng `context.cacheDir` cho file cache app; iOS dùng `FileManager` với `.cachesDirectory`. `URLCache` và HTTP cache của OkHttp có thể tận dụng HTTP response caching theo policy/cấu hình:

- **Cache-Control** quyết định điều kiện lưu, dùng lại hoặc revalidate response.
- **ETag / If-None-Match** giúp nhận `304 Not Modified` và dùng representation cached hợp lệ.
- **No-store** và dữ liệu nhạy cảm cần được tôn trọng; không tự override để “có offline” mà không có chính sách quyền riêng tư.
- HTTP cache có thể không còn representation đúng khi API trả `304`; client phải có cách fetch lại **không điều kiện** nếu cần.
- `Authorization` và account scope ảnh hưởng cách cache tách dữ liệu; không cache nhầm giữa user/tenant.

Một **offline-first database** không phải HTTP cache đơn thuần. Database còn chứa dữ liệu người dùng chưa upload, edit history, outbox và trạng thái xung đột; những thứ đó không thể bị dọn theo cache quota.

### 6.6. TTL và invalidation

```text
Cache entry:
    key = accountID + resourceID + representationVersion
    payload = thumbnail hoặc response hợp lệ
    fetchedAt = thời điểm fetch
    expiresAt = thời hạn theo policy
    sourceRevision = ETag/revision nếu có
```

Với dữ liệu nghiệp vụ có quyền truy cập, một TTL dài không có nghĩa user vẫn được xem sau khi bị thu hồi quyền. Có thể cần **revalidation** và chính sách offline access rõ. Đừng dùng thời gian hệ thống trên thiết bị như bảo đảm an ninh tuyệt đối; đồng hồ có thể sai.

### 6.7. Hết mạng không tự biến cache thành nguồn chân lý

Khi offline, app có thể hiển thị **“Dữ liệu lưu lần cuối lúc …”** từ local DB/cache theo chính sách. Nhưng phải phân biệt:

- Dữ liệu do user **đã commit cục bộ** → bản ghi bền vững.
- Dữ liệu **tải từ server và có thể đã cũ** → cached snapshot với freshness/revision.
- Dữ liệu **đang chờ gửi** → outbox pending.
- Dữ liệu **không được phép xem do logout/đổi account** → không hiển thị, kể cả disk cache còn bytes.

## 7. Database: bản ghi, truy vấn, quan hệ và transaction

Khi dữ liệu có nhiều bản ghi cần tìm theo trạng thái, liên kết phiếu với dòng hàng, cập nhật một loạt thay đổi nhất quán hoặc lưu hàng đợi sync, **database** thường là nơi phù hợp. SQLite là engine nhúng phổ biến trên mobile; Room, SwiftData và Core Data cung cấp tầng mô hình/truy cập dữ liệu theo cách khác nhau.

### 7.1. Vì sao không đặt một mảng JSON vào preference?

Giả sử app có **15.000 phiếu**, mỗi phiếu chứa các dòng hàng và trạng thái sync. Nếu tất cả nằm trong một `String` preference:

- Chỉ để cập nhật một phiếu có thể phải deserialize/serialize cả mảng.
- Khó lọc `WHERE syncState = PENDING`, sắp xếp và phân trang hiệu quả.
- Khó bảo đảm hai luồng thay đổi hai bản ghi không ghi đè nhau.
- Không có foreign-key constraints hoặc index theo nhu cầu.
- Migration schema và recover dữ liệu khi ghi dở phức tạp.

Database giải quyết tốt hơn truy vấn, index, mối quan hệ và transactional updates. Với file JSON nhỏ hiếm khi thay đổi và không cần truy vấn, **file vẫn có thể là lựa chọn hợp lý**; không nhất thiết mọi dữ liệu đều phải thành bảng.

### 7.2. Mô hình dữ liệu phiếu và outbox

```text
InventoryForm:
    localID (primary key)
    itemCode
    quantity
    updatedAtMillis
    syncState = PENDING | SYNCED | CONFLICT
    serverID? (nullable)

OutboxOperation:
    operationID (primary key; ổn định qua retry)
    formLocalID (foreign key)
    operationType = CREATE | UPDATE | DELETE
    payload / payloadVersion
    attemptCount
    nextAttemptAt?
    state = PENDING | SENDING | NEEDS_ATTENTION
```

Nếu user bấm Lưu khi offline, **phiếu và outbox phải được commit cùng một database transaction**. Nếu chỉ có phiếu mà không có outbox, app có thể không bao giờ đồng bộ. Nếu chỉ có outbox mà không có phiếu, màn hình không thấy dữ liệu đã hứa là lưu.

### 7.3. Android: Room entities

```kotlin
import androidx.room.Entity
import androidx.room.ForeignKey
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(tableName = "inventory_forms")
data class FormEntity(
    @PrimaryKey val localId: String,
    val itemCode: String,
    val quantity: Int,
    val updatedAtMillis: Long,
    val syncState: String,
    val serverId: String? = null
)

@Entity(
    tableName = "outbox_operations",
    foreignKeys = [
        ForeignKey(
            entity = FormEntity::class,
            parentColumns = ["localId"],
            childColumns = ["formLocalId"],
            onDelete = ForeignKey.RESTRICT
        )
    ],
    indices = [Index("formLocalId")]
)
data class OutboxEntity(
    @PrimaryKey val operationId: String,
    val formLocalId: String,
    val operationType: String,
    val payloadJson: String,
    val attemptCount: Int = 0,
    val state: String = "PENDING"
)
```

`FormEntity` và `OutboxEntity` minh họa **schema đủ tối thiểu**. Sản phẩm thật cần các constraints/schema versions phù hợp, account/tenant scope, dấu thời gian có nguồn tin cậy, trạng thái retry và cờ xóa mềm nếu dữ liệu đồng bộ yêu cầu. `payloadJson` được dùng để minh họa một **snapshot thao tác gửi server**, không nên chứa token hoặc data không cần thiết.

### 7.4. Android: Room DAO và atomic transaction

```kotlin
import androidx.room.Dao
import androidx.room.Database
import androidx.room.Insert
import androidx.room.OnConflictStrategy
import androidx.room.Query
import androidx.room.RoomDatabase
import androidx.room.Transaction
import kotlinx.coroutines.flow.Flow

@Dao
abstract class InventoryDao {
    @Insert(onConflict = OnConflictStrategy.ABORT)
    abstract suspend fun insertForm(record: FormEntity)

    @Insert(onConflict = OnConflictStrategy.ABORT)
    abstract suspend fun insertOutbox(record: OutboxEntity)

    @Query("SELECT * FROM inventory_forms WHERE localId = :id")
    abstract fun observeForm(id: String): Flow<FormEntity?>

    @Query(
        "SELECT * FROM outbox_operations " +
        "WHERE state = 'PENDING' " +
        "ORDER BY operationId LIMIT :limit"
    )
    abstract suspend fun pendingOperations(
        limit: Int
    ): List<OutboxEntity>

    @Transaction
    open suspend fun createOffline(
        form: FormEntity,
        operation: OutboxEntity
    ) {
        require(form.localId == operation.formLocalId)
        insertForm(form)
        insertOutbox(operation)
    }
}

@Database(
    entities = [FormEntity::class, OutboxEntity::class],
    version = 1,
    exportSchema = true
)
abstract class InventoryDatabase : RoomDatabase() {
    abstract fun inventoryDao(): InventoryDao
}
```

Trong Room, `@Transaction` tạo ranh giới giao dịch cho các thao tác DAO trong phạm vi thích hợp: nếu insert outbox thất bại, insert form trước đó phải được rollback theo semantics transaction của Room/SQLite. **Đừng gọi hai DAO từ UI rồi mặc định chúng atomic** nếu không gói trong cùng transaction. Trạng thái `SENDING`/retry cần chiến lược claim, timeout và recovery riêng để tránh một operation kẹt mãi sau process death.

**Giới hạn mẫu:** cho dễ đọc, `createOffline` mô tả **tạo phiếu mới** và `ABORT` khi trùng `localId/operationId`. Nếu user chỉnh phiếu đã tồn tại, cần **use case cập nhật** với revision và outbox tương ứng; không chuyển toàn bộ inserts sang `REPLACE` thiếu suy nghĩ vì SQLite `REPLACE` có tác động lên constraints/foreign keys. Query outbox ở ví dụ dùng `operationId` cho thứ tự ổn định; nếu cần FIFO theo thời gian tạo, thêm `createdAt` và index hợp lý.

### 7.5. Khởi tạo Room đúng scope

```kotlin
import android.content.Context
import androidx.room.Room

fun buildInventoryDatabase(context: Context): InventoryDatabase =
    Room.databaseBuilder(
        context.applicationContext,
        InventoryDatabase::class.java,
        "inventory.db"
    ).build()
```

Đặt database trong **application/data layer** và inject instance vào repository, không tạo DB mới mỗi lần màn hình recompose. Với schema version tăng, phải cung cấp **migrations đã kiểm thử**. Tránh dùng `fallbackToDestructiveMigration()` vô điều kiện trên database chứa dữ liệu người dùng hoặc outbox chưa sync: nó có thể xóa những phiếu chưa lên server.

### 7.6. Đọc bằng Flow, ghi qua repository

`Flow<FormEntity?>` từ Room cho phép UI quan sát database. Khi transaction commit, các observers được cập nhật theo cơ chế invalidation của Room. Điều đó hữu ích cho offline-first: màn hình hiển thị **nguồn dữ liệu cục bộ** ngay cả khi không có mạng, còn sync service cập nhật trạng thái sau khi server ACK.

```text
UI:
    observeForm(formID) -> StateFlow/UI state

Save:
    validate input
    repository.createOffline(...)
    DB transaction commits
    UI thấy SavedLocally/PENDING

Background sync:
    read outbox
    network request with operationID
    on ACK -> DB transaction updates form + outbox
    UI observer thấy SYNCED
```

Với thao tác ghi hoặc sync, không tạo side effect trong collector mỗi lần nhận Flow trừ khi có cơ chế deduplication rõ. Nếu UI bị tạo lại sau xoay màn, subscription mới không được tự phát lại POST tạo phiếu.

## 8. iOS: SwiftData, Core Data và SQLite

Trên iOS, các lựa chọn database phổ biến gồm **SwiftData** cho dự án dùng nền tảng hỗ trợ, **Core Data** cho phạm vi tương thích rộng hơn, hoặc trực tiếp SQLite/layer khác khi có yêu cầu chuyên biệt. Cả SwiftData/Core Data đều là **persistence framework**, không phải tên một loại file do người dùng mở trực tiếp.

### 8.1. SwiftData: mô hình dữ liệu có kiểu

SwiftData được giới thiệu với **iOS 17**; không nên gọi các API SwiftData trực tiếp trên deployment target thấp hơn mà không có chiến lược tương thích. Ví dụ:

```swift
import Foundation
import SwiftData

@Model
final class StoredForm {
    @Attribute(.unique) var localID: UUID
    var itemCode: String
    var quantity: Int
    var syncState: String

    init(
        localID: UUID,
        itemCode: String,
        quantity: Int,
        syncState: String
    ) {
        self.localID = localID
        self.itemCode = itemCode
        self.quantity = quantity
        self.syncState = syncState
    }
}

@Model
final class StoredOutbox {
    @Attribute(.unique) var operationID: UUID
    var formLocalID: UUID
    var payloadJSON: String
    var state: String

    init(
        operationID: UUID,
        formLocalID: UUID,
        payloadJSON: String,
        state: String = "PENDING"
    ) {
        self.operationID = operationID
        self.formLocalID = formLocalID
        self.payloadJSON = payloadJSON
        self.state = state
    }
}
```

Model classes là đối tượng **managed bởi ModelContext**, không nên gửi trực tiếp qua concurrency boundaries mà không xét isolation. Domain/use case có thể dùng immutable value types như `InventoryForm` để tách persistence framework khỏi UI/network.

### 8.2. SwiftData: commit cùng ModelContext

```swift
import SwiftData
import Foundation

@MainActor
func createOfflineForm(
    in context: ModelContext,
    localID: UUID,
    operationID: UUID,
    code: String,
    quantity: Int
) throws {
    guard !code.isEmpty, quantity > 0 else {
        throw InventoryValidationError.invalidInput
    }

    let form = StoredForm(
        localID: localID,
        itemCode: code,
        quantity: quantity,
        syncState: "PENDING"
    )
    let outbox = StoredOutbox(
        operationID: operationID,
        formLocalID: localID,
        payloadJSON: "{}"
    )
    context.insert(form)
    context.insert(outbox)
    do {
        try context.save()
    } catch {
        context.rollback()
        throw error
    }
}

enum InventoryValidationError: Error {
    case invalidInput
}
```

**Mục đích minh họa:** một save của **cùng ModelContext/persistent store** cho hai bản ghi gắn với nhau. `payloadJSON: "{}"` là placeholder; use case thật phải tạo payload/version chính xác trước khi commit. Đoạn code không tự kiểm tra trùng IDs, quyền account hoặc retry. Nếu cấu hình lưu trữ chứa nhiều stores hoặc app ghi thêm file bên ngoài, **không được mặc định toàn bộ thao tác đó atomic**. Khi cần transaction isolation và migration phức tạp, kiểm tra cụ thể semantics framework/store hoặc dùng API transaction thích hợp trong repository.

`ModelContext` không nên bị chia sẻ tùy tiện qua tasks/threads. Ví dụ đánh dấu `@MainActor` để tránh lỗi actor isolation trong UI đơn giản; với nghiệp vụ I/O nặng, cần repository/model actor hoặc background context theo cơ chế SwiftData và deployment target, **không chạy truy vấn nặng trên main actor**.

### 8.3. Core Data: lựa chọn cho dự án hỗ trợ iOS cũ

Với Core Data, bạn định nghĩa entities/relationships, sử dụng `NSManagedObjectContext`, `NSPersistentContainer` và các cơ chế fetch/save, migration, background work. Những điểm quan trọng:

- `NSManagedObject` thuộc **context**; không gửi object mutable qua queue/actor tùy tiện.
- Có thể truyền **`NSManagedObjectID`** hoặc immutable DTO qua boundary, rồi fetch trong context đích.
- Save/cập nhật nhiều entities cần được thiết kế trong **một transaction/đơn vị commit theo persistence stack**.
- Lỗi migrate/đầy disk không được khiến UI báo “đã lưu”.
- Persistent history hoặc merge policy có thể cần khi app nhiều contexts/extension/background worker.
- Core Data không phải bảo đảm tự động **đồng bộ server**; sync/outbox vẫn là trách nhiệm kiến trúc.

### 8.4. SQLite trực tiếp khi nào?

SQLite phù hợp khi app cần chủ động câu SQL, transaction, constraints, full-text search, truy vấn tối ưu hoặc một thư viện đa nền tảng có database layer riêng. Đổi lại, đội cần tự quản migrations, query binding, thread/connection ownership, mapping và kiểm thử chặt hơn.

```sql
BEGIN TRANSACTION;

INSERT INTO inventory_forms
    (local_id, item_code, quantity, sync_state)
VALUES
    ('form-2084', 'SP-001', 12, 'PENDING');

INSERT INTO outbox_operations
    (operation_id, form_local_id, state)
VALUES
    ('operation-2084', 'form-2084', 'PENDING');

COMMIT;
```

**SQL là ví dụ giao dịch giả định**, yêu cầu các tables/columns đã được tạo trước. Mã SQL cứng chuỗi chỉ minh họa ý nghĩa; trong app, mọi dữ liệu từ user phải đưa qua **prepared statements/parameters**, không nối câu SQL tùy ý. Nếu thao tác thứ hai lỗi, transaction phải rollback; repository phải xử lý và không báo success.

### 8.5. Database migration là một yêu cầu của phát hành

Phiên bản app mới có thể thêm `serverRevision`, `accountScope`, `retryAfter` hoặc chuyển kiểu dữ liệu. Migration phải bảo vệ:

- Phiếu đã lưu nhưng **chưa đồng bộ**.
- Operation IDs ổn định qua retry.
- Foreign keys và unique constraints.
- Các trường mới cần default/mapping hợp lệ.
- Dữ liệu legacy/phiên bản app cũ có schema khác.
- Khả năng khôi phục khi app bị kill trong lúc upgrade.

Không xóa database để “sửa lỗi migration” trên thiết bị người dùng khi nó chứa dữ liệu chưa upload. Kiểm thử nâng cấp từ **nhiều phiên bản cũ**, không chỉ cài fresh database hiện tại.

### 8.6. Không nhầm transaction với sync

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Form UI
    participant DB as Local Database
    participant BG as Background Sync
    participant API as Backend
    U->>UI: Lưu phiếu
    UI->>DB: Transaction(form + outbox)
    DB-->>UI: Commit OK
    UI-->>U: Đã lưu trên máy, chờ đồng bộ
    Note over UI,DB: UI có thể đóng, DB vẫn còn
    BG->>DB: Đọc pending operations
    BG->>API: POST + stable operation ID
    alt Server ACK
        API-->>BG: Confirm
        BG->>DB: Update SYNCED và outbox
    else Mất mạng / ACK mất
        BG->>DB: Giữ PENDING, retry theo policy
    end
```

Android **WorkManager** và iOS **BGTaskScheduler**/background transfer APIs có thể tham gia vào sync khi hệ điều hành cho phép, nhưng **không bảo đảm chạy ngay tại một thời điểm tuyệt đối**. Cơ chế phục hồi nằm ở database + outbox và idempotency phía backend, không ở việc UI giữ một coroutine/Task còn sống.

## 9. Secure storage: bảo vệ secret, không quản lý toàn bộ dữ liệu nghiệp vụ

**Secure storage** là cơ chế lưu/điều khiển quyền truy cập bí mật, thường tận dụng phần cứng hoặc dịch vụ bảo mật của hệ điều hành. Nó giải quyết vấn đề **credential và key management**, không thay các khả năng truy vấn/transaction của database hoặc lưu blob lớn của file system.

### 9.1. Dữ liệu nào thuộc nhóm bí mật?

| Dữ liệu | Mức độ nhạy cảm | Lựa chọn | Ghi chú |
|---|---|---|---|
| Refresh token của OAuth/OIDC | Rất cao | Secure store phù hợp | Có thể gia hạn phiên; scope theo account/issuer |
| Private key dùng ký request | Rất cao | Keystore/Keychain key APIs, hạn chế xuất key | Không tự copy raw key vào preference |
| Access token có hạn ngắn | Cao | Chỉ trong memory nếu phù hợp; secure store khi cần | Không log hoặc gắn vào URL |
| Mật khẩu người dùng | Rất cao | Tránh tự lưu; dùng luồng auth chuẩn | Không giữ plaintext trong database |
| Khóa mã hóa dữ liệu app | Rất cao | Hệ key management của OS | Phải có kế hoạch backup/restore |
| Biến `isLoggedIn=true` | Chỉ là gợi ý UI | Không đủ làm bằng chứng auth | Không dùng thay token validation |
| Phiếu có dữ liệu khách hàng | Nhạy cảm, nhiều bản ghi | Database/file với chính sách encryption/access | Không nên nhét 10.000 phiếu vào secure store |

**Secure store không làm dữ liệu tự trở thành hợp lệ.** Nếu credential đã bị revoke ở backend, giữ token trong Keychain không có nghĩa user vẫn được phép gọi API. Tương tự, một secret được mã hóa tốt không giải quyết chuyện callback cũ ghi token tài khoản A vào phiên B.

### 9.2. iOS: Keychain Services

**Keychain** có thể lưu secrets nhỏ dưới dạng generic password hoặc quản lý các key/certificate identities phù hợp. Các thuộc tính như `kSecAttrAccessible`, `kSecAttrAccessGroup`, user-presence/biometric policy và `ThisDeviceOnly` quyết định **ai có thể đọc và khi nào**, chứ không chỉ là một tên file.

```swift
import Foundation
import Security

enum SecretStoreError: Error {
    case osStatus(OSStatus)
    case invalidData
}

struct RefreshTokenKeychain {
    let service: String

    func save(token: String, accountID: String) throws {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: accountID
        ]
        let data = Data(token.utf8)

        // Cập nhật bản ghi hiện có trước, tránh xóa credential cũ.
        let updates: [String: Any] = [
            kSecValueData as String: data
        ]
        let status = SecItemUpdate(
            query as CFDictionary,
            updates as CFDictionary
        )
        if status == errSecSuccess { return }
        guard status == errSecItemNotFound else {
            throw SecretStoreError.osStatus(status)
        }

        var insertion = query
        insertion[kSecValueData as String] = data
        insertion[kSecAttrAccessible as String] =
            kSecAttrAccessibleWhenUnlockedThisDeviceOnly
        let inserted = SecItemAdd(insertion as CFDictionary, nil)
        guard inserted == errSecSuccess else {
            throw SecretStoreError.osStatus(inserted)
        }
    }

    func load(accountID: String) throws -> String? {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: accountID,
            kSecReturnData as String: true,
            kSecMatchLimit as String: kSecMatchLimitOne
        ]
        var result: CFTypeRef?
        let status = SecItemCopyMatching(
            query as CFDictionary,
            &result
        )
        if status == errSecItemNotFound { return nil }
        guard status == errSecSuccess else {
            throw SecretStoreError.osStatus(status)
        }
        guard let data = result as? Data,
              let token = String(data: data, encoding: .utf8) else {
            throw SecretStoreError.invalidData
        }
        return token
    }

    func remove(accountID: String) throws {
        let query: [String: Any] = [
            kSecClass as String: kSecClassGenericPassword,
            kSecAttrService as String: service,
            kSecAttrAccount as String: accountID
        ]
        let result = SecItemDelete(query as CFDictionary)
        guard result == errSecSuccess ||
              result == errSecItemNotFound else {
            throw SecretStoreError.osStatus(result)
        }
    }
}
```

**Giới hạn ví dụ:** wrapper minh họa truy cập một credential, chưa phải một session manager hoàn chỉnh. Nếu đồng thời nhiều writers gọi `save` ở lúc item chưa tồn tại, `SecItemAdd` có thể trả `errSecDuplicateItem`; cần xử lý retry-update an toàn. Nó cũng chưa giải quyết atomicity của **access token + refresh token + generation** và rotation khi nhiều request cùng refresh. Một implementation production nên lưu record có version/chủ sở hữu rõ và đồng bộ logic refresh ở **một session owner**.

`kSecAttrAccessibleWhenUnlockedThisDeviceOnly` nghĩa **chỉ đọc khi thiết bị ở trạng thái cho phép và item không di chuyển qua thiết bị khác bằng backup migration** theo semantics thuộc tính; có thể không phù hợp nếu sync nền cần token trong khi máy đang khóa. Không hạ bảo vệ cho mọi credential chỉ để cho một workflow hoạt động; phải có **threat model và background-access policy**.

### 9.3. Android: Keystore lưu key, ciphertext lưu nơi khác

Android **Keystore** hỗ trợ sinh/quản lý cryptographic keys trong provider của hệ điều hành; tùy thiết bị và thuật toán, một số key có thể được bảo vệ bằng phần cứng. Keystore **không phải kho SQL** và không phải API để trực tiếp lưu hàng nghìn dòng dữ liệu người dùng.

Một cách làm là tạo AES key **không export**, dùng để mã hóa một secret nhỏ bằng AES-GCM rồi lưu **IV + ciphertext + version** trong app-private storage. Việc quản lý key và mã hóa bytes phải theo chuẩn, không tự chế thuật toán.

```kotlin
import android.security.keystore.KeyGenParameterSpec
import android.security.keystore.KeyProperties
import java.security.KeyStore
import javax.crypto.KeyGenerator
import javax.crypto.SecretKey
import javax.crypto.Cipher
import javax.crypto.spec.GCMParameterSpec

private const val KEY_ALIAS = "inventory_credential_key_v1"

fun getOrCreateCredentialKey(): SecretKey {
    val keyStore = KeyStore.getInstance("AndroidKeyStore").apply {
        load(null)
    }
    val existing = keyStore.getKey(KEY_ALIAS, null)
    if (existing is SecretKey) return existing

    val generator = KeyGenerator.getInstance(
        KeyProperties.KEY_ALGORITHM_AES,
        "AndroidKeyStore"
    )
    val spec = KeyGenParameterSpec.Builder(
        KEY_ALIAS,
        KeyProperties.PURPOSE_ENCRYPT or
            KeyProperties.PURPOSE_DECRYPT
    )
        .setKeySize(256)
        .setBlockModes(KeyProperties.BLOCK_MODE_GCM)
        .setEncryptionPaddings(
            KeyProperties.ENCRYPTION_PADDING_NONE
        )
        .build()
    generator.init(spec)
    return generator.generateKey()
}

data class EncryptedSecret(
    val iv: ByteArray,
    val ciphertext: ByteArray
)

fun encryptSecret(
    key: SecretKey,
    plaintext: ByteArray
): EncryptedSecret {
    val cipher = Cipher.getInstance("AES/GCM/NoPadding")
    cipher.init(Cipher.ENCRYPT_MODE, key)
    return EncryptedSecret(
        iv = cipher.iv,
        ciphertext = cipher.doFinal(plaintext)
    )
}

fun decryptSecret(
    key: SecretKey,
    encrypted: EncryptedSecret
): ByteArray {
    val cipher = Cipher.getInstance("AES/GCM/NoPadding")
    cipher.init(
        Cipher.DECRYPT_MODE,
        key,
        GCMParameterSpec(128, encrypted.iv)
    )
    return cipher.doFinal(encrypted.ciphertext)
}
```

**Đây là primitive mã hóa, không phải secure store production hoàn chỉnh.** `EncryptedSecret` phải được serialize/lưu an toàn bằng format có version, account scope, độ dài/IV validation và cách cập nhật atomically; code **không** xử lý backup, key rotation, concurrent writers, user authentication required, lỗi key permanently invalidated hoặc state sau reset thiết bị. Với AES-GCM, **không bao giờ tái dùng cùng IV/nonce với cùng key** và không bỏ qua lỗi xác thực của `doFinal`. Nếu lưu ciphertext kèm IV trong một file, cần xử lý write/restore an toàn như một record.

**Đặc biệt về backup:** ciphertext có thể được app backup/restore nhưng key Keystore trên thiết bị cũ **không đi theo backup**. Khi khôi phục lên thiết bị mới, ciphertext có thể không giải mã được; phải thiết kế recovery (đăng nhập lại, cấp key mới, khôi phục từ server theo policy, loại trừ ciphertext khỏi backup nếu phù hợp). Không coi lỗi giải mã này là dữ liệu rỗng rồi xóa toàn bộ database người dùng.

### 9.4. Phân biệt mã hóa file/database và secure storage

Một file hoặc database có thể được **mã hóa at rest**, nhưng nó vẫn có chức năng khác secure store:

```text
Secure store:
    Keychain item / Keystore-protected encryption key

Encrypted database:
    Hàng nghìn Form rows, indexes, queries
    Encryption key đến từ key management policy

Encrypted file:
    Image/document content, version + metadata
    Key derivation/rotation/access policy theo tài liệu sản phẩm
```

Một data-encryption key có thể được **bọc bởi một key được bảo vệ trong Keystore/Keychain**. Cần định nghĩa account scope, rotation, backup/restore, cách mất key ảnh hưởng dữ liệu và quyền đọc trong background. **Mã hóa file không tự bảo vệ dữ liệu khi app đã giải mã và hiển thị trên một thiết bị bị xâm phạm**; an toàn tổng thể còn phụ thuộc đăng nhập, phân quyền, session và OS.

### 9.5. Những nơi tuyệt đối không cất secret tùy tiện

- Query parameters trong URL, vì có thể đi vào log/history/analytics.
- Clipboard không cần thiết hoặc debug screenshot.
- Plain `UserDefaults`, `SharedPreferences`, `DataStore` không có mã hóa phù hợp.
- `savedInstanceState`/saved UI state hoặc navigation arguments.
- File JSON tạm trong cache hoặc bundle ứng dụng.
- Logcat, `print()`, crash telemetry, remote analytics.
- Tên file, tên bảng, `accessibilityLabel` hoặc thông báo hệ thống.

**Cũng không hard-code API secret cố định vào binary mobile** và hy vọng obfuscation bảo vệ lâu dài. Nếu backend đòi một client secret thực sự bí mật, cân nhắc chuyển phần confidential-client responsibility về một server được kiểm soát.

## 10. Đặt dữ liệu đúng chỗ theo vòng đời

### 10.1. Vòng đời ứng dụng và vòng đời dữ liệu khác nhau

| Sự kiện | Preference | File bền vững | Cache | Database | Secure storage |
|---|---|---|---|---|---|
| Recomposition SwiftUI/Compose | Thường còn | Còn | Memory cache tùy owner | Còn | Còn |
| Xoay Android/tạo lại Activity | Còn | Còn | Memory cache có thể mất nếu owner đổi | Còn | Còn |
| Process death / app restart | Thường còn | Thường còn | Memory mất, disk cache có thể còn | Còn nếu đã commit | Theo OS/policy |
| Hệ thống thiếu dung lượng | Thường không chủ động dọn như cache | Cần xử lý disk full | Có thể bị dọn | Có thể ghi lỗi vì disk full | Có thể lỗi truy cập/ghi |
| Người dùng xóa dữ liệu ứng dụng | Bị xóa theo app data policy | Bị xóa theo app data policy | Bị xóa | Bị xóa | Tùy API/OS/account/backup semantics |
| Gỡ cài đặt app | Không giả định còn | Thường mất trong app sandbox | Mất | Thường mất | **Phụ thuộc nền tảng**, không dựa vào tự động xóa toàn bộ |
| Backup/restore | Theo cấu hình và loại dữ liệu | Theo directory/policy | Thường không đưa cache | Theo backup policy | Có semantics/khả năng migrate riêng |

Các ô là **mô hình định hướng**, không phải cam kết tuyệt đối trên mọi phiên bản OS, thư viện và thiết bị. Đặc biệt, dữ liệu trong **Keychain** có thể có hành vi qua uninstall/reinstall khác với database/app sandbox; không dùng “cài lại app” làm cơ chế bảo đảm logout. App cần thực hiện xóa credential explicit và cơ chế revalidation thích hợp khi khởi chạy.

### 10.2. Không dựa vào callback cuối đời để lưu dữ liệu quan trọng

Android `onDestroy()`, iOS `onDisappear` hoặc `deinit` không được bảo đảm luôn chạy trước mọi loại process termination. Một bản nháp dài chỉ lưu trong RAM rồi chờ `onDestroy` mới ghi database có thể bị mất.

Nếu nháp **phải được giữ**, thiết kế autosave theo sự kiện có kiểm soát:

```text
User edits field:
    ViewModel cập nhật draft in-memory
    debounce hợp lý nếu cần
    repository persist draft snapshot
    UI hiển thị DraftSavedLocally khi commit

User taps final Save:
    validate draft
    transaction final form + outbox
    chỉ sau commit hiển thị SavedLocally
```

Không cần ghi database **mỗi phím gõ** nếu chi phí cao và không có yêu cầu; nhưng cũng không được bảo đảm an toàn chỉ bằng một biến `remember`/`@State` RAM. Chọn autosave interval/triggers theo UX, độ dài form và yêu cầu recover.

### 10.3. Multiwindow và nhiều tài khoản

Với Android multiwindow hoặc nhiều iPad scenes, cùng một phiếu có thể được mở ở hai cửa sổ:

- UI focus và scroll là state **riêng theo scene/window**.
- Database lưu trạng thái đã commit, có query/observation nhất quán.
- Khi hai editors cùng sửa, cần version/optimistic concurrency, conflict UX hoặc edit lock, không mặc định “last writer wins”.
- Các secure credentials và cached data thuộc **đúng account/tenant**.
- Nếu account B active, operation outbox thuộc A không được gửi bằng token B.

Không tạo một global `currentFormDraft` mutable duy nhất rồi dùng cho mọi cửa sổ: một scene có thể ghi đè nháp đang nhập ở scene khác. Phân biệt **record ID**, **editor session ID**, **account ID** và **network operation ID**.

## 11. Phối hợp file và database khi không có transaction chung

Giả sử user lưu phiếu kèm ảnh mới chụp. Ảnh là bytes lớn lưu trong app-specific file, còn bản ghi phiếu và metadata nằm trong Room/SwiftData. **Một transaction database không tự rollback file đã ghi**, còn atomic file write không tự rollback DB transaction.

### 11.1. Hai kiểu lỗi không được bỏ qua

```text
Thứ tự A: ghi file -> ghi DB
    file thành công
    DB thất bại
    => file mồ côi (orphan)

Thứ tự B: ghi DB -> ghi file
    DB thành công
    file thất bại
    => DB trỏ tới file không tồn tại
```

Không thể “giải quyết” hai tình huống này chỉ bằng một `try/catch` nếu app có thể bị kill giữa các bước. Cần workflow có trạng thái trung gian, thao tác idempotent và **reconciliation** khi khởi động hoặc worker chạy.

### 11.2. Chiến lược staging và finalize có thể phục hồi

```mermaid
flowchart TD
    START["Người dùng chọn ảnh + bấm Lưu"] --> STAGE["Ghi file vào staging bằng tên nội bộ"]
    STAGE --> CHECK{"File hợp lệ / write OK?"}
    CHECK -->|"Không"| FAIL["Không commit phiếu; báo lỗi và giữ draft"]
    CHECK -->|"Có"| TX["DB transaction: form + attachment manifest + outbox"]
    TX --> TXOK{"DB commit OK?"}
    TXOK -->|"Không"| CLEAN["Cleanup staged file nếu còn; retry/reconcile"]
    TXOK -->|"Có"| FINAL["Finalize file location / mark READY idempotently"]
    FINAL --> READY{"Finalization OK?"}
    READY -->|"Có"| SAVED["SavedLocally"]
    READY -->|"Không"| RECOVER["Persist PENDING_FINALIZE, recover khi mở lại"]
```

**Đây là một chiến lược minh họa**, không phải ACID transaction xuyên DB + file. Phần staging phải có tên ổn định/ID, đủ thông tin để **retry không nhân đôi attachment**, và cleanup chỉ xóa file không còn được record nào tham chiếu. Có thể đơn giản hơn: lưu file cuối trước, rồi commit DB và có **orphan file collector**; hoặc dùng blob storage ngay trong DB khi kích thước phù hợp. Chọn phương án dựa trên dung lượng, tính toàn vẹn và khả năng recover.

### 11.3. Metadata trạng thái attachment

```text
Attachment:
    attachmentID
    formLocalID
    relativeFileName
    contentHash
    expectedByteLength
    state = STAGING | READY | MISSING | UPLOAD_PENDING
    source = CAMERA | IMPORT

Recovery:
    read attachment rows and staged files
    verify file existence, size/hash if policy requires
    retry finalize idempotently
    mark missing / prompt user when original cannot be recovered
    cleanup unreferenced staging files after safe grace period
```

Hash giúp phát hiện một số trường hợp file bị hỏng/khác bytes; **hash không tự cung cấp authenticity** nếu attacker có thể sửa cả dữ liệu và hash. Nếu cần xác thực nguồn, phải có chữ ký/MAC hoặc giao thức tin cậy phù hợp.

### 11.4. Khi nào lưu blob ngay trong database?

Với file rất nhỏ, số lượng ít, việc lưu bytes trong database có thể đơn giản hóa atomicity. Với ảnh/video lớn, blob trong DB có thể làm database phình to, tăng write amplification và chi phí backup/migration; cần benchmark và policy cụ thể. **Không có ngưỡng MB cố định luôn đúng cho mọi ứng dụng**: đánh giá size, access patterns, query performance, backup và tooling của engine.

## 12. Backup, restore và xóa dữ liệu đúng cách

### 12.1. Ba mục tiêu dễ xung đột

1. **Khôi phục:** người dùng chuyển máy vẫn có phiếu và tệp quan trọng.
2. **Riêng tư:** dữ liệu doanh nghiệp/credential không được đi vào backup trái chính sách.
3. **Tương thích khóa:** restore database đã mã hóa mà thiếu key sẽ khiến dữ liệu không thể đọc.

Nhóm phải định nghĩa cái nào được backup, cái nào nên tải lại từ server, cái nào phải yêu cầu người dùng đăng nhập lại và cái nào không được chuyển giữa thiết bị.

### 12.2. Android Auto Backup và data extraction policy

Android có những cơ chế backup/restore dữ liệu ứng dụng tùy phiên bản, target SDK, cấu hình `dataExtractionRules`/backup rules và lựa chọn của người dùng. Không mặc định mọi `filesDir` hay database được backup; phải xác minh cấu hình và chính sách phát hành thực.

Đặc biệt:

- Kiểm tra có cần **loại trừ token/ciphertext chỉ dùng được với Keystore key cục bộ** khỏi backup không.
- Đừng backup cache, file temp hoặc response có thể tải lại khi không cần.
- Bảo vệ dữ liệu doanh nghiệp theo retention/privacy policy.
- Thử restore sang **thiết bị mới** có key khác: code cần phân biệt `KeyUnavailable` với `NoData`.
- Kiểm thử outbox: nếu thiết bị cũ và mới cùng tồn tại, hai bản outbox có thể phát lại operation. Backend phải idempotent và có policy conflict.

### 12.3. iOS backup và loại trừ file tái tạo được

Trong app sandbox, lựa chọn directory và **backup-exclusion resource value** ảnh hưởng liệu file có nên được đưa vào backup hay không. Với dữ liệu có thể tải lại, dùng `Caches` hoặc đánh dấu excluded theo policy; với file user-generated chưa sync, không tự loại khỏi backup mà chưa cân nhắc rủi ro mất dữ liệu.

Keychain items có accessibility/synchronization/migration semantics riêng; `ThisDeviceOnly` không đi theo một số cơ chế transfer, phù hợp để giảm rủi ro nhưng đòi hỏi re-auth/recovery. Không giả định restore database và Keychain đồng thời hoàn hảo, đặc biệt khi người dùng đổi thiết bị.

### 12.4. Logout, đổi tài khoản và xóa app

```text
Logout A:
    -> revoke/clear credential của A theo policy
    -> ẩn protected UI và vô hiệu callback cũ
    -> tách/khóa cache và DB dữ liệu A
    -> quyết định giữ/xóa outbox A đang pending
    -> KHÔNG gửi outbox A bằng token B

Switch to B:
    -> session namespace B
    -> DB/cache/file access theo accountScope B
    -> backend authorization vẫn bắt buộc
```

**Không xóa dữ liệu pending quan trọng một cách im lặng** khi user logout; có thể cần hỏi, hoãn logout, lưu riêng dữ liệu đã mã hóa, xuất bản nháp hoặc thực hiện chính sách data retention được tổ chức phê duyệt. Ngược lại, không giữ plaintext dữ liệu nhạy cảm của A ở UI sau logout chỉ vì “chưa sync xong”.

### 12.5. Quyền riêng tư và xóa dữ liệu

Khi người dùng yêu cầu xóa dữ liệu, phải phân biệt:

- Bản ghi database chính.
- Bản sao trong file và attachment metadata.
- Cache thumbnail/HTTP.
- Outbox hoặc pending operations có thể **tái tạo bản ghi đã xóa** nếu không được xử lý đúng.
- Backups còn nằm ngoài thiết bị, có retention policy riêng.
- Dữ liệu trên server nếu sản phẩm có đồng bộ và yêu cầu xóa phía server.

Một thao tác `DELETE FROM forms` riêng lẻ **không chứng minh đã xóa toàn bộ dữ liệu cá nhân ở mọi nơi**. Thiết kế cleanup theo data inventory và chính sách sản phẩm/pháp lý phù hợp.

## 13. Hiệu năng, giới hạn tài nguyên và lỗi cần dự phòng

### 13.1. Đừng thực hiện I/O nặng trên main thread

Giao diện cần phản hồi thao tác trong khi app đang đọc database, decode ảnh hoặc ghi file. Một câu lệnh SQL phức tạp, parse file 30 MB hay mã hóa khối dữ liệu lớn chạy đồng bộ trên main thread có thể gây giật, ANR hoặc treo giao diện.

- **Android:** dùng `suspend`, Room, DataStore và dispatcher/ownership phù hợp; không gọi `allowMainThreadQueries()` để né thiết kế.
- **iOS:** dùng concurrency/bối cảnh persistence phù hợp (`ModelActor`, background context hoặc queue theo framework); không làm `Data(contentsOf:)` cho file lớn trong SwiftUI `body`.
- Tránh tạo database, JSON decoder hoặc image cache từ đầu ở **mỗi lần recompose/render**.
- Giới hạn phân trang, kích thước ảnh decode, queue pending và số tác vụ I/O chạy cùng lúc.

**`async` không tự bảo đảm không tắc main thread** nếu bên trong vẫn có CPU-heavy work không có suspension point. Đánh giá bằng profiling/Instruments/Android Studio Profiler và đo thực tế trên thiết bị mục tiêu.

### 13.2. Lỗi disk full không phải “mạng lỗi”

Những lỗi phổ biến:

| Sự cố | Biểu hiện | Xử lý đúng |
|---|---|---|
| Disk full | `write`/DB transaction thất bại | Báo chưa lưu, giữ draft nếu có, hướng dẫn giải phóng dung lượng |
| File bị xóa ngoài dự kiến | DB còn metadata nhưng file mất | Mark missing, recover/tải lại nếu có nguồn |
| Cache eviction | Thumbnail biến mất sau memory pressure | Rebuild/tải lại; không báo mất phiếu |
| Database corruption | Mở/query database lỗi | Recovery/backup policy; không xóa dữ liệu user vô điều kiện |
| Keychain bị khóa | Không đọc token khi thiết bị đang khóa | Chờ trạng thái OS cho phép, không coi token không tồn tại |
| Keystore key invalid/missing | Không decrypt ciphertext cũ | Re-auth/recovery; không biến thành empty database |
| Migration lỗi | App không mở được DB schema mới | Bản migrate đã test, fallback theo policy không phá dữ liệu |
| Backup restore thiếu attachment | DB reference không còn bytes | Attachment reconciliation và thông báo phù hợp |
| Outbox pending lâu | Chưa đồng bộ dù form vẫn có | Hiển thị PendingSync và retry theo điều kiện |
| Hai scene cập nhật cùng record | Lost update | Revision/version conflict, không last-write-wins mù quáng |

Không dùng một `catch { return [] }` hoặc `try?` rộng để biến mọi storage error thành **“chưa có dữ liệu”**. Nếu storage bị hỏng và UI hiển thị danh sách rỗng, người dùng có thể vô tình tạo dữ liệu mới, tưởng bản cũ đã biến mất.

### 13.3. Quota và dọn cache

Ứng dụng nên có **ngân sách cache có thể kiểm tra**:

```text
Memory thumbnails: giới hạn theo thiết bị / app budget
Disk thumbnails: TTL + total size + LRU hoặc cache policy
Temporary export: xóa khi chia sẻ/xử lý xong
HTTP cache: tôn trọng headers và auth scope
Database: không xóa rows pending chỉ để đạt cache quota
Attachment gốc: không xóa nếu chưa có bản có thể khôi phục
```

Các giá trị giới hạn phải được đo bằng telemetry không chứa dữ liệu nhạy cảm và profiling, không hard-code một số MB tưởng đúng cho mọi iPhone/Android. Nếu app thiếu dung lượng, **dọn cache trước**, không xóa dữ liệu đã commit.

### 13.4. Schema và file format cần version

| Dữ liệu | Version cần quản lý | Chiến lược |
|---|---|---|
| Preferences keys | Đổi tên/kiểu key | Migration và default rõ |
| JSON/file manifest | Field version | Decode phiên bản cũ, chuyển có kiểm soát |
| Room/SQLite | Database schema version | Migration SQL/Room với fixture cũ |
| SwiftData/Core Data | Model schema version | Framework migration plan/transform |
| Encrypted secret | Cipher/format/key version | Re-encrypt/rotate với hậu điều kiện |
| Outbox payload | API operation payload version | Worker cũ/mới xử lý đúng dạng |

Nếu backend API chuyển `quantity` từ số nguyên sang decimal, chỉ thay field UI chưa đủ: phải xét **migrations, domain validation, local database và payload outbox** của thao tác chưa gửi.

## 14. Các anti-pattern thường gặp

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Cất toàn bộ phiếu trong một JSON preference | Khó truy vấn, migration khó, ghi đè lớn | Room/SwiftData/Core Data |
| Dùng `SharedPreferences`/`UserDefaults` cho refresh token | Credential lộ ở storage không chuyên bảo vệ secret | Keychain/Keystore-backed secure storage |
| Lưu ảnh do user chụp vào cacheDir | Hệ thống dọn cache có thể mất bản duy nhất | App-specific persistent file + metadata DB |
| Đưa ảnh 20 MB vào preference hoặc saved state | Memory/I/O lớn, lifecycle không ổn | File + stream, metadata DB |
| Dùng file làm index của hàng nghìn phiếu | Filter/transaction khó | Database với index |
| Mọi thứ trong database đều là bí mật | Không mặc định dữ liệu được mã hóa theo policy | Encryption/key management và quyền app |
| Nghĩ Keychain là chỗ lưu hàng triệu bản ghi | Không có query/index nghiệp vụ như DB | Secure store chỉ cho credential/keys nhỏ |
| Coi `NSCache` là persistent cache | Data mất bất ngờ khi memory pressure | Tái tạo khi cache miss |
| Ghi metadata DB rồi assume file chắc có | Broken references sau crash | Staging, atomic write, reconciliation |
| Ghi file xong nhưng không dọn khi DB rollback | File mồ côi, đầy storage | Cleanup/recovery job có điều kiện |
| Ghi form và outbox bằng hai commit độc lập | Mất operation hoặc dữ liệu nửa chừng | Một database transaction |
| Sinh operation ID mới mỗi lần retry | Backend có thể tạo phiếu trùng | Stable operation ID + server idempotency |
| Hiện “Đã đồng bộ” sau commit local | Đánh lừa người dùng khi offline | SavedLocally/PendingSync/Synced riêng |
| Xóa DB khi migration lỗi | Mất phiếu chưa upload | Migrations/test từ phiên bản cũ |
| Backup ciphertext mà không backup key | Restore không decrypt được | Backup exclusion hoặc recovery rõ |
| Đọc Keychain khi device locked rồi coi là logout | Lỗi phiên giả | Xử lý accessibility/locked state riêng |
| Log file path và raw token | Có thể lộ dữ liệu/cấu trúc bí mật | Redacted diagnostics |
| Dùng `isLoggedIn=true` từ UserDefaults làm quyền truy cập | Hiển thị dữ liệu cũ cho sai tài khoản | Session validation và auth gate |
| Cache dữ liệu của account A để B đọc lại | Data isolation failure | Namespace account/tenant, cleanup |
| Mọi request đều đọc HTTP khi mở form | Không hoạt động offline, hao pin | Local-first repository, refresh có policy |
| Dùng `Task.detached` thay scheduler bền vững | Mất sync sau process death | Durable outbox + OS background APIs |
| Coi file URL từ picker là path lâu dài | Mất quyền/không còn file | Security-scoped access/SAF URI hoặc copy |
| Xóa mọi dữ liệu pending khi logout | Mất công việc người dùng | Chính sách UX và account-scoped retention |
| Lưu dữ liệu trong Compose `remember` như DB | Mất sau process death | Saved UI state nhỏ + repository |

## 15. Ma trận kiểm thử cho năm loại lưu trữ

Mục tiêu không chỉ là “ghi được một giá trị”, mà còn là **không mất dữ liệu quan trọng**, không rò credential, không gộp cache miss thành mất phiếu và không báo success khi transaction thất bại.

### 15.1. Các ca kiểm thử bắt buộc

| Mã | Tình huống | Kết quả mong đợi |
|---|---|---|
| STORE-01 | Android DataStore: bật dark mode, mở lại app | Lựa chọn còn đúng |
| STORE-02 | DataStore key chưa từng tồn tại | Default được áp dụng, không crash |
| STORE-03 | DataStore gặp IOException khi đọc | Fallback theo policy + diagnostic, không xóa DB |
| STORE-04 | Nhiều cập nhật preference liên tiếp | Kết quả đúng semantics DataStore, không lost update |
| STORE-05 | Migrate SharedPreferences → DataStore | Giữ giá trị, không hai nguồn ghi song song |
| STORE-06 | iOS UserDefaults: set/get boolean | Đọc lại đúng key |
| STORE-07 | Preference `false` vs missing key | Phân biệt khi nghiệp vụ cần |
| STORE-08 | App xoay màn với setting đổi | Không tự reset preference |
| STORE-09 | Android AtomicFile ghi manifest thành công | Đọc đúng bytes |
| STORE-10 | Lỗi ghi giữa chừng vào file | Không coi bản dở là commit thành công |
| STORE-11 | Android nhận SAF `content://` URI | Đọc theo quyền OS, không coi là `File(path)` |
| STORE-12 | iOS document picker/provider ngoài app | Kiểm tra security-scoped access hoặc copy phù hợp |
| STORE-13 | Ảnh chụp chưa upload | Được lưu ở persistent file, không phải cache |
| STORE-14 | File name có `../` từ nguồn ngoài | Không path traversal / ghi đè file app |
| STORE-15 | Xóa toàn bộ memory thumbnail cache | Phiếu/ảnh gốc vẫn tồn tại |
| STORE-16 | Hệ thống dọn disk cache | Tải lại/rebuild thumbnail được |
| STORE-17 | HTTP trả `304`, cache hit | Dùng representation còn hợp lệ |
| STORE-18 | HTTP trả `304`, cache miss | Recover theo policy, không trả danh sách rỗng |
| STORE-19 | Account A logout, B login | Không dùng cache protected của A cho B |
| STORE-20 | Room transaction form + outbox thành công | Cả hai rows tồn tại |
| STORE-21 | Insert outbox vi phạm constraint | Insert form được rollback |
| STORE-22 | Room Flow quan sát form sau commit | UI nhận bản ghi mới |
| STORE-23 | Phiếu `PENDING` khi không mạng | Vẫn đọc được từ local DB |
| STORE-24 | ACK server bị mất | Outbox retry cùng operationID |
| STORE-25 | Room migration từ version cũ | Giữ forms + outbox, constraints hợp lệ |
| STORE-26 | iOS SwiftData save hai records | Bảo đảm cùng persistence store và xử lý rollback |
| STORE-27 | iOS Core Data nhiều contexts | Không sửa NSManagedObject sai queue |
| STORE-28 | Disk full trước commit | UI báo chưa lưu, giữ input |
| STORE-29 | App kill ngay sau DB commit | Phiếu còn sau khởi động lại |
| STORE-30 | App kill giữa file và DB | Recovery xử lý orphan/missing file |
| STORE-31 | Keychain có token, device đang khóa | Nhận diện access error theo policy, không coi logout |
| STORE-32 | Keychain update token cũ → mới | Không delete-then-add gây mất item |
| STORE-33 | Keychain logout account A | Xóa đúng item, không xóa token B |
| STORE-34 | Android Keystore AES-GCM encrypt/decrypt | Bytes khớp với key/IV hợp lệ |
| STORE-35 | AES-GCM ciphertext bị sửa | Xác thực thất bại; không trả plaintext sai |
| STORE-36 | Restore ciphertext lên thiết bị thiếu key | Recovery an toàn, không crash/xóa DB tùy tiện |
| STORE-37 | Android/iOS backup thiếu attachment | Phát hiện file missing và hướng dẫn khôi phục |
| STORE-38 | iPad/Android hai cửa sổ cùng chỉnh phiếu | Phát hiện conflict/version, không mất update |
| STORE-39 | Account A có outbox, chuyển sang B | Worker không gửi A bằng token B |
| STORE-40 | Dọn cache khi storage thiếu dung lượng | Không xóa bản duy nhất của phiếu/ảnh |
| STORE-41 | Force-quit khi sync đang chờ | Local DB/outbox vẫn còn |
| STORE-42 | Xóa một phiếu và attachment | Không còn orphaned file/cache theo policy |
| STORE-43 | Người dùng tăng font, app reflow/resize | Không kích hoạt save/sync trùng vì render |
| STORE-44 | Không có bản ghi so với lỗi đọc DB | UI phân biệt Empty và StorageError |
| STORE-45 | App cài mới, chưa có session | Secure store/default states hợp lý, không lấy `isLoggedIn` làm auth |
| STORE-46 | Restore từ backup có outbox cũ | Backend idempotent, không tạo phiếu trùng |

### 15.2. Unit test cho chính sách chọn storage

Một nhóm có thể định nghĩa classifier để thể hiện **ý định**, nhưng code này chỉ là ví dụ giúp test quyết định, không tự biến file thành mã hóa hoặc thay quyền nghiệp vụ.

```kotlin
enum class StorageKind {
    PREFERENCE, FILE, CACHE, DATABASE, SECURE
}

enum class LocalDataType {
    DARK_MODE,
    ORIGINAL_PHOTO,
    THUMBNAIL,
    INVENTORY_FORM,
    REFRESH_TOKEN
}

fun chooseStorage(type: LocalDataType): StorageKind = when (type) {
    LocalDataType.DARK_MODE -> StorageKind.PREFERENCE
    LocalDataType.ORIGINAL_PHOTO -> StorageKind.FILE
    LocalDataType.THUMBNAIL -> StorageKind.CACHE
    LocalDataType.INVENTORY_FORM -> StorageKind.DATABASE
    LocalDataType.REFRESH_TOKEN -> StorageKind.SECURE
}
```

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class StoragePolicyTests {
    @Test
    fun importantDataIsNotPlacedInCache() {
        assertEquals(
            StorageKind.FILE,
            chooseStorage(LocalDataType.ORIGINAL_PHOTO)
        )
        assertEquals(
            StorageKind.DATABASE,
            chooseStorage(LocalDataType.INVENTORY_FORM)
        )
    }

    @Test
    fun credentialUsesSecureStorage() {
        assertEquals(
            StorageKind.SECURE,
            chooseStorage(LocalDataType.REFRESH_TOKEN)
        )
    }
}
```

Các test là **mức chính sách**, không chứng minh một triển khai Keychain/Room thực sự an toàn. Cần thêm integration/device tests để kiểm tra OS, filesystem và transaction behavior.

### 15.3. Integration test: Room transaction rollback

Trình tự kiểm thử với **in-memory Room database trong Android test** hoặc database tạm:

```text
Arrange:
    form A, operation X -> insert và commit thành công

Act:
    form B, operation X (trùng primary key outbox)
    gọi createOffline(B, X)

Assert:
    operation insert B thất bại do duplicate operationID
    transaction bị rollback
    form B KHÔNG xuất hiện trong inventory_forms
    form A và operation X vẫn tồn tại
```

Không test rollback bằng cách tắt mạng: network không có liên quan trực tiếp đến atomic transaction local. Dùng Room test migrations và file-backed SQLite để kiểm tra durability thật, vì in-memory database **không tồn tại qua process death**.

### 15.4. Test cache miss khác StorageError

Với thumbnail cache:

```text
Cache hit:
    trả thumbnail

Cache miss:
    tìm source file / tải lại nếu có quyền + mạng
    -> decode/resize
    -> cache lại

Source file missing:
    nếu là ảnh có thể tải lại -> fetch theo contract
    nếu là ảnh chưa upload do user chụp -> báo dữ liệu thiếu, recovery

Database read throws:
    StorageError
    KHÔNG chuyển thành empty list hoặc "cache miss"
```

Với Swift `NSCache`, thử `removeAllObjects()` sau khi đã có bản ghi dữ liệu và xác nhận UI vẫn dựng lại được. Với Android, kiểm tra memory pressure/process recreation trên thiết bị; **không dùng test in-memory cache để chứng minh backup/durability**.

### 15.5. Test security và backup/restore

Kiểm thử tối thiểu:

1. Token không xuất hiện trong plain preferences, log, screenshot/debug dumps hoặc request URL.
2. Keychain item có accessibility class phù hợp khi khóa/mở thiết bị.
3. Android AES-GCM không thể decrypt nếu IV/ciphertext bị sửa; xử lý lỗi bảo mật riêng.
4. Restore ciphertext vào thiết bị khác thiếu key: có đường re-auth/recovery.
5. Account switch/logout không dùng credential hay data cache của account cũ.
6. Bản Release không có debug export, hard-coded encryption key hoặc plaintext fallback.

Không sử dụng token thật, file người dùng thật hoặc secret doanh nghiệp trong test fixtures; dùng tài khoản/credential giả và test environment được phép.

## 16. Bài thực hành: thiết kế lưu trữ cho ứng dụng Kiểm Kê Nhanh

### 16.1. Đề bài và dữ kiện

Nhóm phát triển có một ứng dụng trên Android và iOS với yêu cầu:

- Người dùng chọn **chế độ tối**, đơn vị đo và cách sắp xếp phiếu.
- Nhân viên chụp tối đa **3 ảnh** cho một phiếu; mỗi ảnh gốc có kích thước **2–6 MB** và có thể chưa upload.
- Ảnh thumbnail khoảng **50–150 KB** có thể tái tạo từ ảnh gốc.
- Mỗi thiết bị có khoảng **15.000 phiếu**, có thể tìm theo mã hàng, trạng thái sync và ngày cập nhật.
- Người dùng nhập dữ liệu khi **không có mạng**; bấm Lưu phải giữ phiếu trên máy.
- Mỗi lệnh tạo/cập nhật cần **operation ID ổn định** và outbox để đồng bộ sau.
- App dùng OAuth/OIDC, có **refresh token** được IdP cấp theo policy.
- Thiết bị có thể hết dung lượng, bị process death khi lưu, đổi kích thước cửa sổ hoặc được restore từ backup lên thiết bị mới.
- Người dùng có thể chuyển giữa tài khoản **A** và **B**; tuyệt đối không gửi phiếu pending của A bằng token B.
- PDF báo cáo có thể được tạo lại từ database nếu dữ liệu đủ, hoặc được user chọn **Xuất tài liệu** để giữ lâu dài trong Files/Downloads.

**Không giả định** server luôn online hoặc ảnh gốc có thể tải lại trước khi upload. Backend có cơ chế idempotency theo operation ID và phân quyền theo account, nhưng vẫn có thể mất ACK sau khi commit.

### 16.2. Yêu cầu người học thực hiện

1. Lập **data inventory** cho dark mode, đơn vị đo, sort order, phiếu, ảnh gốc, thumbnail, PDF tạm, PDF do user xuất, access/refresh token và outbox.
2. Với mỗi mục, chọn **preference/file/cache/database/secure storage**, giải thích vì sao. Nếu cần hai loại cùng lúc, phân biệt nội dung và metadata.
3. Chỉ ra vùng lưu tương ứng: Android DataStore/`filesDir`/`cacheDir`/Room/Keystore; iOS UserDefaults/Application Support/Documents/Caches/SwiftData hoặc Core Data/Keychain.
4. Mô tả transaction **form + outbox** và xác định lúc nào UI được báo `SavedLocally`.
5. Với ảnh gốc, thiết kế **staging–finalization–recovery**, chống file mồ côi và DB reference không có file.
6. Trình bày cách clear cache mà **không** xóa ảnh gốc hay phiếu chưa sync.
7. Viết policy backup/restore: dữ liệu nào nên backup, dữ liệu nào nên tải lại và khi thiếu encryption key phải làm gì.
8. Tách account A/B trong token, database rows, files, cache và outbox.
9. Thiết kế migration từ schema v1 không có `serverRevision` sang v2 có revision, không xóa phiếu `PENDING`.
10. Nêu cách làm việc khi app xoay, iPad split-screen, Android multiwindow, process death, thiếu dung lượng và background sync bị hệ thống trì hoãn.
11. Đề xuất **ba unit tests**, **ba integration tests** và **sáu UI/device tests**. Trong đó bắt buộc có cache eviction, local DB rollback, lỗi disk full, Keychain/Keystore access, account switch và ACK bị mất.

### 16.3. Gợi ý tự đối chiếu

| Dữ liệu | Lựa chọn chính | Vì sao |
|---|---|---|
| Dark mode, đơn vị đo, sort order | Preference | Cấu hình nhỏ theo key |
| Phiếu và dòng hàng | Database | 15.000 bản ghi, query/index/quan hệ |
| Outbox + operation ID | Database, **cùng transaction** với phiếu | Retry bền vững và nhất quán |
| Ảnh gốc 2–6 MB chưa upload | Persistent file + metadata DB | Không thể dọn như cache; blob lớn |
| Ảnh thumbnail 50–150 KB | Cache | Có thể resize lại |
| PDF vừa tạo để xem thử | Cache/temp nếu tái tạo được | Cho phép dọn |
| PDF user chủ động xuất ra Files/Downloads | User-selected document/file | Thuộc vòng đời do user quyết định |
| Refresh token | Secure storage | Credential nhạy cảm |
| Access token hạn ngắn | Memory và/hoặc secure store theo policy | Không để plain settings |
| HTTP response GET tạm | HTTP cache/database snapshot có TTL khi phù hợp | Tải/revalidate, quyền account |

**Kết quả kiến trúc gợi ý:**

```text
UI + ScreenModel:
    user input, loading/error state, focus/scroll ngắn hạn

SettingsRepository:
    DataStore / UserDefaults

InventoryRepository:
    Room / SwiftData / Core Data
    InventoryForm, OutboxOperation, Attachment metadata
    one local DB transaction for form + outbox

AttachmentStore:
    filesDir / Application Support for originals
    staging / finalize / reconcile

ThumbnailCache:
    LruCache / NSCache
    cacheDir / Caches directory

SessionManager:
    Keychain / Keystore-backed secure storage
    account generation, refresh rotation

SyncCoordinator:
    read pending operations from DB
    use matching account credential
    retry stable operation ID when OS permits
    mark Synced only after server ACK
```

**Lỗi điển hình cần bắt:** báo `Synced` ngay khi local DB commit; để ảnh gốc trong cache; lưu token ở plain UserDefaults; dùng hai commits cho form/outbox; xóa database khi migration lỗi; tự gửi outbox A dưới credential B; backup ciphertext không có kế hoạch key restore; đọc file lớn trên main thread.

**Kiểm thử gợi ý:** unit test storage classifier/validation, integration test rollback khi outbox trùng ID, test crash giữa file và DB, thiết bị thật với process death/disk full, cache eviction, Keychain khi máy khóa, Android Keystore restore và account switch. Nếu backend ACK bị mất, xác nhận **chỉ một phiếu logic trên server** vì operation ID vẫn giữ nguyên.

## 17. So sánh nhanh khi kết hợp Android và iOS

| Mục đích | Android SDK/phương án phổ biến | iOS SDK/phương án phổ biến | Nguyên lý chung |
|---|---|---|---|
| Cấu hình nhỏ | Preferences DataStore | UserDefaults/`@AppStorage` | Không chứa secret |
| Cấu hình có schema | Proto DataStore | UserDefaults cho đơn giản, mô hình cấu hình riêng khi cần | Có version/migration |
| File private app | `filesDir` | Application Support/Documents | Không phải cache nếu irreplaceable |
| Document do user chọn | SAF/MediaStore/FileProvider tùy thao tác | UIDocumentPicker/Files | Quyền do OS/user quản lý |
| File tạm | `cacheDir` | Caches/tmp | Evictable |
| Cache RAM | `LruCache` hoặc image loader | `NSCache` hoặc image loader | Có thể miss bất kỳ lúc nào |
| HTTP cache | OkHttp cache nếu cấu hình | `URLCache` | Tôn trọng HTTP/permissions |
| Structured local records | Room/SQLite | SwiftData/Core Data/SQLite | Queries, indices, transactions |
| Secrets | Android Keystore + ciphertext storage | Keychain Services | Key access và threat model |
| Background sync | WorkManager theo policy | BGTaskScheduler/background transfer | Durable outbox, không hứa chạy tức thì |
| State UI ngắn hạn | ViewModel/rememberSaveable theo scope | `@State`/view model/scene state | Không là nguồn chân lý của DB |

### 17.1. Đa nền tảng không có nghĩa một API lưu mọi thứ

Nếu dùng Flutter, React Native hoặc shared Kotlin logic:

- Shared layer có thể định nghĩa **interfaces** `SettingsStore`, `FileStore`, `InventoryRepository`, `CredentialStore`.
- Implementation Android/iOS vẫn cần tuân thủ **sandbox, storage permissions, Keychain/Keystore, backup và background execution** của từng OS.
- Không giả định plugin “secure storage” có cùng mức bảo vệ, accessibility và backup semantics trên mọi phiên bản.
- Đồng bộ offline/idempotency, source of truth và account scope là **quy tắc nghiệp vụ có thể chia sẻ**, còn việc truy cập storage theo OS cần adapter.

```text
Shared use case:
    SaveInventory(draft) -> SavedLocally(formID)

Platform ports:
    InventoryRepository
    AttachmentStore
    SettingsStore
    CredentialStore

Platform implementations:
    Android: Room/DataStore/files/Keystore
    iOS: SwiftData or Core Data/UserDefaults/files/Keychain
```

Mục tiêu không phải ép mọi thiết bị dùng cùng file format, mà là bảo đảm **hợp đồng hành vi nhất quán**: lưu đúng, recover được, bảo vệ được secret và không gây trùng dữ liệu khi sync.

## 18. Checklist trước khi phát hành và kết luận

Kiểm tra lần cuối:

1. **Data inventory đầy đủ:** đã phân loại preference, file, cache, database và secret cho mọi dữ liệu quan trọng?
2. **Nguồn chân lý rõ:** biết bản nào là dữ liệu user đã commit, bản nào chỉ được tải/tạo lại?
3. **Không giấu secret trong preference:** token/key đi qua secure store và session manager đúng scope?
4. **Blob ở đúng nơi:** ảnh/PDF quan trọng được lưu persistent, không phải cache; metadata có ID tương ứng?
5. **Cache được phép mất:** xóa cache không xóa phiếu hoặc ảnh gốc chưa upload?
6. **Database transaction đúng:** form + outbox commit atomic; lỗi chỉ báo `NotSaved`?
7. **Cross-store recovery:** file và DB có staging/reconciliation nếu một bên ghi lỗi hoặc app crash?
8. **ID ổn định:** form local ID và operation ID không thay khi retry?
9. **Offline-first thật:** form vẫn xem được khi không mạng, pending operations sống qua process death?
10. **Sync status trung thực:** `SavedLocally`, `PendingSync`, `Synced` và `Conflict` không bị gộp?
11. **Tách account/tenant:** A không xem hoặc gửi dữ liệu bằng phiên B?
12. **Vòng đời an toàn:** xoay, split-screen, background, force-quit không tự tạo lại tác vụ ghi trùng?
13. **Backup/restore có chủ đích:** nhất là ciphertext/Keystore key và Keychain accessibility?
14. **Migration đã test:** dữ liệu từ schema cũ và outbox pending không bị xóa?
15. **I/O không làm đơ UI:** file lớn streaming, queries async, cache bounded và đo hiệu năng?
16. **Disk full/corruption rõ:** không gộp lỗi đọc hoặc ghi thành `Empty`?
17. **Chính sách xóa đầy đủ:** dữ liệu DB, files, caches, secure items, outbox và server/backups theo phạm vi?
18. **Đã kiểm thử trên thiết bị:** Android/iOS, bàn phím khi nhập form, process death, account switch, cache eviction, device restore và mất mạng?

**Điểm cần nhớ:** **Preference** dành cho lựa chọn nhỏ; **file** giữ nội dung như ảnh hoặc tài liệu; **cache** chỉ nên chứa dữ liệu có thể loại bỏ và tái tạo; **database** lưu bản ghi có quan hệ, truy vấn và transaction; **secure storage** bảo vệ token/khóa theo chính sách bảo mật của hệ điều hành. Trong ứng dụng di động thực, những cơ chế này phối hợp qua repository và vòng đời dữ liệu: bản nháp, phiếu và outbox phải bền vững, cache có thể bị dọn, token cần đúng account và một lần bấm Lưu chỉ được báo thành công sau khi dữ liệu đã thực sự commit.



