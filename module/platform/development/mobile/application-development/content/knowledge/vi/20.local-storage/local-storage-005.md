# Lưu cấu hình nhỏ bằng cơ chế preference phù hợp nền tảng

## 1. Preference giải quyết bài toán gì trong ứng dụng di động?

Một ứng dụng giao nhận có thể cần ghi nhớ **giao diện sáng/tối**, **thứ tự danh sách đơn**, **chỉ đồng bộ khi có Wi-Fi**, **đã xem màn hướng dẫn** và **mức độ chi tiết của thông báo**. Những giá trị này nhỏ, được đọc nhiều lần và đôi khi cần tồn tại sau khi ứng dụng đóng. Nếu dùng một bảng dữ liệu nghiệp vụ phức tạp chỉ để lưu vài Boolean/String, thiết kế sẽ nặng nề. Ngược lại, nếu đưa mọi thứ vào một kho key-value không có cấu trúc, ứng dụng sẽ khó nâng cấp, khó kiểm thử và dễ làm lộ dữ liệu nhạy cảm.

Bài **“Lưu cấu hình nhỏ bằng cơ chế preference phù hợp nền tảng”** thuộc chương **Lưu trữ cục bộ** của module **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi liên quan trực tiếp tới phát triển, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền thiết bị, lưu trữ offline và công việc nền. Các nguyên tắc phân loại cũng áp dụng cho ứng dụng đa nền tảng, nhưng phần lưu trữ thực phải tuân cơ chế của Android và iOS.

Trong bài, ứng dụng giả định **Delivery** có hai nhân viên **A** và **B** trên cùng thiết bị. App lưu **chủ đề giao diện** và **ưu tiên chỉ đồng bộ qua mạng không tính phí** ở cấp bản cài; riêng **thứ tự hiển thị danh sách đơn** có thể khác giữa các tài khoản. Đây là lựa chọn sản phẩm **giả định để luyện tập**, không phải chính sách bắt buộc cho mọi ứng dụng.

### Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt preference, database, file, secure credential storage và chính sách server.
2. Chọn **Android Jetpack DataStore Preferences/Proto** hoặc **iOS UserDefaults/@AppStorage** đúng trường hợp; hiểu giới hạn của SharedPreferences.
3. Định nghĩa key, kiểu dữ liệu, giá trị mặc định, cập nhật nguyên tử, quan sát thay đổi và xử lý lỗi.
4. Thiết kế cấu hình **cấp thiết bị/cấp tài khoản**, migration, backup/restore và tương tác với công việc nền.
5. Tránh đưa token/mật khẩu hoặc dữ liệu nghiệp vụ lớn vào preferences.
6. Viết test cho default, thay đổi, migration, corruption, account switching và vòng đời app.

## 2. Chọn đúng nơi lưu: preference không phải “cơ sở dữ liệu vạn năng”

| Loại dữ liệu | Ví dụ | Lựa chọn cần cân nhắc | Vì sao |
| --- | --- | --- | --- |
| **Cấu hình nhỏ, không bí mật** | Chủ đề sáng/tối, sắp xếp, tooltip đã xem | DataStore / UserDefaults | Key-value đơn giản, đọc/ghi theo event |
| **Cấu hình có schema rõ** | Tập lựa chọn có quan hệ, cần typed schema | Proto DataStore, model riêng | Tính kiểu, kiểm tra hợp lệ và migration |
| **Bản ghi nghiệp vụ** | Đơn hàng, biên bản, outbox offline | Room/SQLite/Core Data/SwiftData | Truy vấn, transaction, khóa và quan hệ |
| **Tệp lớn** | Ảnh, PDF, video, bản đồ | File app-private / OS file APIs | Streaming, dung lượng và lifecycle file |
| **Credential** | Refresh token, khóa bí mật | Android Keystore-backed design / Apple Keychain | Protection, access policy và vòng đời credential |
| **Quyền truy cập** | B được phép xem đơn nào | Backend authorization; cache có policy | Client không được tự cấp quyền |
| **Tùy chọn server cần đồng bộ** | Thiết lập xuyên nhiều thiết bị | Backend với cache local có version | Xử lý conflict, đăng nhập, quyền |
| **State UI nhất thời** | Dialog đang mở, con trỏ trong ô nhập | ViewModel / `@State` / state owner | Không phải mọi state đều cần persist |

**Lưu nhỏ** không đồng nghĩa **ít quan trọng**. Boolean “Cho phép đồng bộ trên mạng di động” có thể khiến app tiêu tốn dung lượng dữ liệu; enum “Chỉ tải ảnh qua Wi-Fi” có thể tác động tới pin và công việc nền. Preference cần thiết kế như **đầu vào có hợp đồng** của nghiệp vụ, không phải chuỗi key rải rác.

### 2.1. Một quy tắc lựa chọn nhanh

- Có vài cờ và lựa chọn đơn giản, tồn tại qua restart? **Preference**.
- Cần query hàng nghìn dòng, join/transaction nhiều bản ghi, audit? **Database**.
- Cần giữ raw credential? **Secure storage** được thiết kế cho secret, không phải preference thường.
- Dữ liệu lớn hoặc binary cần stream? **File**.
- Giá trị liên quan permission/entitlement? **Backend/OS** quyết định; local preference chỉ lưu lựa chọn UX và không thay quyền.
- Người dùng muốn áp dụng qua nhiều thiết bị? Cần **chiến lược đồng bộ**, không giả định UserDefaults hay DataStore tự đồng bộ qua cloud.

## 3. Mô hình yêu cầu trước khi viết một dòng set/get

Hãy lập bảng cấu hình có **phạm vi, kiểu, default, nguồn thẩm quyền, đời sống và cách migration**.

| Key logic | Kiểu | Default minh họa | Scope | Ai thay đổi? |
| --- | --- | --- | --- | --- |
| `appearance.theme` | enum: system/light/dark | system | Cấp bản cài | User |
| `network.wifiOnly` | Boolean | true | Cấp bản cài | User, theo policy |
| `orders.sort` | enum: newest/oldest | newest | **Theo account** | User của account đó |
| `onboarding.versionSeen` | Int | 0 | Cấp bản cài | App sau khi hướng dẫn đã hiển thị |
| `notifications.detailsVisible` | Boolean | false | Cấp bản cài hoặc account | User, security policy |
| `privacy.analyticsConsent` | trạng thái có version/thời điểm | Không tự coi là đồng ý | Tùy quy định/contract | User + backend/policy |

**Lưu ý về consent:** nếu quyết định pháp lý, audit hoặc rút lại sự đồng ý cần bằng chứng tin cậy, **một Boolean local không đủ**. Local preference có thể là bản sao trạng thái hiển thị; hệ thống phải thiết kế nguồn thẩm quyền, lưu bằng chứng và cách đồng bộ riêng.

### 3.1. Scope quyết định khóa và dữ liệu được phép đọc

Sự khác biệt giữa `appearance.theme` cấp bản cài và `orders.sort` theo account phải được ghi rõ. Nếu dùng cùng key `orders.sort` cho A/B, khi B login sẽ thấy thứ tự A đã chọn; đó có thể là bug UX và trong một số trường hợp làm rò thói quen sử dụng. Với cấu hình nhạy theo tenant, key phải phân biệt cả tenant/workspace.

Không dùng email, tên hiển thị, access token hoặc đường dẫn ảnh làm tên key. Dùng **opaque local account identifier** được ánh xạ từ identity/tenant đã xác minh.

## 4. Preference contract: kiểu, trạng thái vắng mặt, mặc định và schema

Preference là key-value nhưng **không phải mọi key luôn tồn tại**. Một app mới cài, sau migration lỗi hoặc restore không đủ dữ liệu có thể chưa có key. Các trường hợp cần phân biệt:

1. **Chưa từng lưu:** `null`/absent → áp dụng default đã định nghĩa.
2. **Đã lưu bằng giá trị default:** có thể giống hiển thị, nhưng khác về ý nghĩa nếu cần biết user chủ động lựa chọn.
3. **Giá trị cũ không còn hợp lệ:** ví dụ `"compact-list-v0"` bị loại bỏ → fallback/migrate rõ.
4. **Không thể đọc storage:** lỗi I/O hoặc file corruption → không tự giả định đây là “chưa từng lưu”.
5. **Bị policy server/OS ràng buộc:** lựa chọn local có thể cần bị giới hạn khi áp dụng.

### 4.1. Ưu tiên enum hoặc constrained value thay chuỗi tự do

Nếu theme chỉ có system/light/dark, đừng để UI ghi tùy ý `"DarkMode!!!"`. Một enum có map giá trị an toàn giúp tránh crash do key cũ:

~~~kotlin
enum class ThemeChoice {
    SYSTEM, LIGHT, DARK;

    companion object {
        fun fromStored(raw: String?): ThemeChoice =
            values().firstOrNull { it.name == raw } ?: SYSTEM
    }
}

enum class OrderSort {
    NEWEST, OLDEST;

    companion object {
        fun fromStored(raw: String?): OrderSort =
            values().firstOrNull { it.name == raw } ?: NEWEST
    }
}
~~~

Khi đổi tên enum bằng refactor, dữ liệu cũ có thể thành unknown. Nếu cần tương thích dài hạn, dùng **giá trị wire/stored ổn định** (ví dụ `"system"`, `"newest"`) thay vì phụ thuộc `Enum.name`, hoặc migration có kiểm thử. Code trên minh họa fallback an toàn nhưng **chưa là một hệ thống versioning đầy đủ**.

### 4.2. Cần tránh “default bảo mật lỏng”

Một cờ mới như `allowSensitiveNotificationPreview` không nên tự mặc định true khi chưa có lựa chọn. Với cấu hình liên quan chi phí/mạng và quyền riêng tư, chọn default cẩn trọng, giải thích user và phân biệt trạng thái thiếu key với “đã đồng ý” khi pháp lý yêu cầu.

## 5. Android: SharedPreferences, Preferences DataStore hay Proto DataStore?

| Cơ chế | Dữ liệu phù hợp | Ưu điểm | Giới hạn chính |
| --- | --- | --- | --- |
| **SharedPreferences** | Legacy key-value đơn giản | API phổ biến, có trong Android framework | Đọc/ghi liên quan I/O, cập nhật/phát trạng thái có nhiều bẫy, `apply` có chi phí và không là dòng dữ liệu hiện đại |
| **Preferences DataStore** | Key-value nhỏ, không cần schema Proto | `Flow`, `suspend edit` và xử lý transaction tốt hơn | Không phải DB; không có schema compile-time cho key/value |
| **Proto DataStore** | Object cấu hình nhỏ có schema | Typed schema bằng Protocol Buffers, kiểm soát cấu trúc | Cần `.proto`, serializer và migration schema |
| **Room** | Dữ liệu quan hệ/partial updates phức tạp | Query, index, transaction giữa bản ghi | Nặng hơn nhu cầu vài preference |
| **KeyStore-backed credential solution** | Secret cần persist | Bảo vệ khóa và chính sách truy cập | Không phải kho key-value bình thường |

**Khuyến nghị thiết kế cho Android hiện đại:** cân nhắc **Jetpack DataStore** cho cấu hình nhỏ, nhất là khi cần đọc bất đồng bộ và stream state. SharedPreferences vẫn tồn tại trong app legacy và có thể migrate có kiểm soát; không coi chỉ cần đổi tên API là tự có bảo mật.

**Không dùng DataStore để lưu hàng nghìn bản ghi nghiệp vụ hay một danh sách đơn hàng lớn**: nó xử lý một file/object cấu hình và không hỗ trợ query/partial update theo hàng như Room. Cũng không đưa refresh token plaintext vào DataStore chỉ vì đường ghi chạy trên coroutine.

### 5.1. Khi nào dùng Preferences, khi nào Proto?

**Preferences DataStore** thích hợp vài key đơn giản, không yêu cầu schema cứng, muốn triển khai nhanh. **Proto DataStore** phù hợp object nhỏ nhưng cần cấu trúc rõ, giá trị enum, trường có quan hệ và hỗ trợ tiến hóa schema theo Protocol Buffers. Nếu cần query tập hợp, khóa ngoại hoặc transaction qua nhiều entity, dùng Room chứ không ép Proto thành DB.

### 5.2. Dependency và phiên bản

DataStore nằm trong thư viện `androidx.datastore`, khác với Android framework `SharedPreferences`. Trong dự án Android thực phải khóa phiên bản thư viện tương thích với Kotlin/AGP/target API và dùng đúng artifact `datastore-preferences` hoặc `datastore` cho Proto. Ví dụ Gradle chỉ minh họa nơi khai báo dependency:

~~~kotlin
dependencies {
    // Chọn phiên bản ổn định phù hợp BOM/toolchain dự án.
    implementation("androidx.datastore:datastore-preferences:<version>")
}
~~~

`<version>` là placeholder, **không dán nguyên vào build production**; kiểm tra release notes của Jetpack DataStore khi triển khai.

## 6. Android Preferences DataStore: tạo một instance cho một file

DataStore cần được truy cập bằng **instance có phạm vi application**, không tạo một DataStore mới mỗi lần render/recomposition hoặc cho nhiều instance single-process cùng ghi một file.

~~~kotlin
import android.content.Context
import androidx.datastore.preferences.preferencesDataStore

// Khai báo top-level trong file Kotlin riêng.
// Delegate này trả cùng instance theo context đúng cơ chế.
val Context.uiSettingsDataStore by preferencesDataStore(
    name = "delivery_ui_settings"
)
~~~

Dùng `applicationContext.uiSettingsDataStore` khi khởi tạo repository qua DI để tránh giữ Activity context. Không đặt delegate vào bên trong một Composable hoặc gọi `preferencesDataStore` trên mỗi lần người dùng nhấn nút.

### 6.1. Chú ý process và file

DataStore single-process mặc định không nên bị nhiều instance cùng quản lý một file. Nếu app có **nhiều process** thực sự cần đọc/ghi cùng file, Android có cơ chế DataStore **multi-process** phù hợp phiên bản thư viện; phải cấu hình qua factory/API hỗ trợ, **không trộn SingleProcessDataStore và MultiProcessDataStore trên cùng file**. Đa số app chỉ cần một repository trong process chính.

**Một process Android khác với background thread**: WorkManager thông thường có thể chạy trong cùng process, nhưng RemoteWorkManager/remote service hoặc custom process là tình huống khác cần phân tích.

## 7. Android: repository type-safe trên Preferences DataStore

Ví dụ hoàn chỉnh cho các thiết lập cấp bản cài. Để dùng trên project, cần dependency DataStore và Coroutines Flow, imports đúng như dưới; tránh đặt token vào Preferences.

~~~kotlin
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.stringPreferencesKey
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import java.io.IOException

data class UiSettings(
    val theme: ThemeChoice = ThemeChoice.SYSTEM,
    val wifiOnly: Boolean = true
)

class UiSettingsRepository(
    private val store: DataStore<Preferences>
) {
    private object Keys {
        val THEME = stringPreferencesKey("appearance.theme.v1")
        val WIFI_ONLY = booleanPreferencesKey("network.wifiOnly.v1")
    }

    val settings: Flow<UiSettings> = store.data
        .catch { error ->
            if (error is IOException) {
                emit(emptyPreferences())
            } else {
                throw error
            }
        }
        .map { prefs ->
            UiSettings(
                theme = ThemeChoice.fromStored(prefs[Keys.THEME]),
                wifiOnly = prefs[Keys.WIFI_ONLY] ?: true
            )
        }

    suspend fun setTheme(theme: ThemeChoice) {
        store.edit { prefs ->
            prefs[Keys.THEME] = theme.name
        }
    }

    suspend fun setWifiOnly(enabled: Boolean) {
        store.edit { prefs ->
            prefs[Keys.WIFI_ONLY] = enabled
        }
    }

    suspend fun resetAppearance() {
        store.edit { prefs ->
            prefs.remove(Keys.THEME)
        }
    }
}
~~~

### 7.1. Đọc, ghi và lỗi thực sự có nghĩa gì?

- `store.data` là `Flow<Preferences>`; người quan sát có thể nhận cập nhật khi data thay đổi và tự render đúng state. Không cần polling mỗi 500 ms.
- `store.edit { ... }` là **transaction cập nhật preferences** được DataStore điều phối; đọc-sửa-ghi nhiều key trong cùng block có tính nguyên tử theo hợp đồng DataStore. Mặc dù vậy, **không có transaction chung với Room, file, network hoặc server**.
- `catch(IOException) { emit(emptyPreferences()) }` cho ví dụ đơn giản hiển thị fallback khi đọc thất bại. Trong production, **đừng âm thầm coi lỗi đọc là “cấu hình chưa tồn tại”** nếu một lựa chọn có hệ quả bảo mật/chi phí. Cần error state/telemetry an toàn và chính sách fallback phù hợp.
- `catch` trên stream đọc **không xử lý lỗi của `edit`**. UI/use case gọi set cần bắt lỗi và hiển thị kết quả; không báo “Đã lưu” chỉ vì nút đã được nhấn.
- Không bắt `Throwable` rồi emit default cho mọi lỗi; cancellation và lỗi lập trình không nên bị che.
- `resetAppearance()` chỉ xóa key theme, **không gọi `clear()`** nếu những preference khác vẫn cần tồn tại.

### 7.2. Không đặt logic nghiệp vụ bên trong mỗi Composable

Composable chỉ nên gửi event đổi lựa chọn, còn repository chịu trách nhiệm lưu và state owner quản lý loading/error. Điều này giúp test việc ghi lỗi mà không phụ thuộc Android UI và ngăn nhiều thao tác write khi recomposition.

## 8. Android: quan sát cấu hình từ ViewModel đến Compose

Một state owner có thể biến Flow của repository thành UI state. Đừng giả định giá trị mặc định chưa đọc xong từ disk là lựa chọn đã được lưu.

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

sealed interface SettingsUiState {
    data object Loading : SettingsUiState
    data class Ready(val value: UiSettings) : SettingsUiState
}

class SettingsViewModel(
    private val repository: UiSettingsRepository
) : ViewModel() {
    val uiState = repository.settings
        .map<UiSettings, SettingsUiState> { value ->
            SettingsUiState.Ready(value)
        }
        .stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = SettingsUiState.Loading
        )

    fun chooseTheme(theme: ThemeChoice) {
        viewModelScope.launch {
            // Production: phát saving/error state và kiểm tra
            // lỗi edit; không coi click là ghi thành công.
            repository.setTheme(theme)
        }
    }
}
~~~

Ví dụ chủ yếu minh họa **Flow → ViewModel**. Nếu write ném lỗi, coroutine không nên phát error không được xử lý; bổ sung `try/catch`, UI feedback và kiểm thử dựa trên chính sách sản phẩm. Trong Compose, dùng lifecycle-aware collection (chẳng hạn `collectAsStateWithLifecycle` khi có dependency tương ứng), chỉ render màn settings Ready khi dữ liệu đã có.

**Không lưu theme vào `rememberSaveable` rồi coi đó là source of truth**: saved UI state có thể bất đồng với giá trị DataStore, nhất là khi setting được đổi bởi màn khác hoặc sau restore.

## 9. Atomic update và tránh lost update

Nếu hai tác vụ cùng đổi các key trong một cấu hình, mẫu “đọc snapshot, sửa một giá trị, ghi lại toàn bộ snapshot” ở ngoài transaction có thể làm mất cập nhật của tác vụ còn lại.

Ví dụ sử dụng **một `edit`** cho hai lựa chọn có invariant:

~~~kotlin
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.edit

private val ALLOW_CELLULAR = booleanPreferencesKey("network.cellular.v1")
private val AUTO_SYNC = booleanPreferencesKey("network.autoSync.v1")

suspend fun setSyncMode(
    store: androidx.datastore.core.DataStore<
        androidx.datastore.preferences.core.Preferences
    >,
    enableAutoSync: Boolean,
    allowCellular: Boolean
) {
    store.edit { prefs ->
        prefs[AUTO_SYNC] = enableAutoSync
        prefs[ALLOW_CELLULAR] =
            enableAutoSync && allowCellular
    }
}
~~~

Quy tắc bài tập: nếu tắt auto sync thì flag allowCellular trong storage cũng về false. Đây **chỉ là invariant giả định**, không có nghĩa mọi ứng dụng phải xóa lựa chọn mạng di động khi user tắt đồng bộ. Khi thiết kế thực tế, có thể giữ user preference riêng và tính effective policy; hãy công bố ý nghĩa từng key.

### 9.1. Không nhầm atomic với mọi hệ thống đồng bộ

`store.edit` atomic trong **cùng DataStore**, không khiến:

- WorkManager job hiện tại tự dừng nếu user đổi `wifiOnly`.
- Mạng di động tự tắt ở OS.
- Backend thay đổi quyền truy cập.
- Room transaction và preference edit được commit như một transaction chung.
- Một tiến trình khác tự đọc cùng file an toàn nếu cấu hình MultiProcess sai.

Nếu preference ảnh hưởng tới job đang chạy, worker cần đọc policy tại điểm phù hợp và có chiến lược **replan/cancel/re-enqueue** được kiểm thử.

## 10. SharedPreferences: tiếp nhận code cũ mà không bê nguyên lỗi cũ

`SharedPreferences` vẫn thường xuất hiện trong Android Views/legacy modules. API mẫu:

~~~kotlin
import android.content.Context

fun saveLegacyTheme(
    context: Context,
    theme: String
) {
    val prefs = context.getSharedPreferences(
        "legacy_ui_settings",
        Context.MODE_PRIVATE
    )
    prefs.edit()
        .putString("appearance.theme", theme)
        .apply()
}
~~~

`apply()` cập nhật trạng thái bộ nhớ và lên lịch ghi disk bất đồng bộ; `commit()` ghi đồng bộ và có Boolean kết quả nhưng có thể block caller. Không gọi `commit()` trên main thread để “đảm bảo an toàn” cho mọi click. Cơ chế đồng bộ hóa, serialization, process lifecycles và failure khác DataStore; **đừng giả định `apply` là một transaction bất đồng bộ mạnh ngang `DataStore.edit`**.

### 10.1. Migrate từ SharedPreferences sang DataStore

DataStore cung cấp migration hỗ trợ chuyển giá trị từ SharedPreferences theo cấu hình. Một minh họa:

~~~kotlin
import android.content.Context
import androidx.datastore.preferences.SharedPreferencesMigration
import androidx.datastore.preferences.preferencesDataStore

val Context.migratedUiDataStore by preferencesDataStore(
    name = "new_ui_settings",
    produceMigrations = { context ->
        listOf(
            SharedPreferencesMigration(
                context,
                "legacy_ui_settings"
            )
        )
    }
)
~~~

**Không tạo song song một DataStore khác cùng file `new_ui_settings` với delegate của mục 6**; chọn **một** cấu hình DataStore thực cho repository. Ví dụ này minh họa cách đặt migration trong lúc khởi tạo, cần map/đổi tên key nếu tên cũ và tên mới không trùng.

### 10.2. Các bước migration có trách nhiệm

1. Liệt kê key cũ, kiểu, default, key nào còn dùng và key nào đã bỏ.
2. Quyết định **migrate dữ liệu nào**, đừng chuyển credential plaintext hoặc cache lớn sang DataStore.
3. Khóa cấu hình migration chạy **trước luồng đọc dữ liệu mới** theo API; không tự gọi migration lại mỗi click.
4. Thử nâng cấp từ nhiều phiên bản app và người dùng từng đổi/từng không đổi preference.
5. Trước khi xóa legacy data, cần xác minh migration đã thành công theo cơ chế; tránh xóa nguồn trước khi commit.
6. Nếu key cũ có cùng tên nhưng kiểu khác, xử lý chuyển đổi và fallback, không ép cast gây crash.
7. Với ứng dụng có nhiều process, chọn cơ chế DataStore phù hợp trước khi migration.
8. Test rollback/downgrade nếu sản phẩm hỗ trợ; một app cũ có thể không hiểu settings mới.

## 11. Proto DataStore khi cần schema và tiến hóa kiểu

Nếu số lượng tùy chọn tăng, các trường có quan hệ và cần một model có schema compile-time, **Proto DataStore** là ứng viên. Ví dụ một file `.proto` chỉ nhằm minh họa thiết kế, **không yêu cầu tạo file này trong nhiệm vụ viết bài**:

~~~proto
syntax = "proto3";
package delivery.settings;

option java_package = "com.example.delivery.settings";
option java_multiple_files = true;

enum Theme {
  THEME_SYSTEM = 0;
  THEME_LIGHT = 1;
  THEME_DARK = 2;
}

message UiSettingsProto {
  Theme theme = 1;
  optional bool wifi_only = 2;
  uint32 last_onboarding_version = 3;
}
~~~

- Proto3 định nghĩa số field **không nên tái sử dụng** sau khi bỏ; cần `reserved` khi loại bỏ field/enum number theo nguyên tắc protobuf.
- `optional bool` giúp phân biệt “không có field” và false nếu cần; nếu không dùng presence, default bool là false và có thể khác business default true.
- Cần Serializer và DataStore factory đúng kiểu. Schema Proto không tự làm dữ liệu **bí mật hoặc được mã hóa**.
- Khi phát triển schema, dùng enum value 0 hợp lý, giữ backward compatibility và migration khi business semantics đổi.
- Nếu chỉ có vài flag, Preferences DataStore thường đủ, tránh làm tăng chi phí build codegen không cần thiết.

## 12. Android: corruption, backup/restore, multiprocess và giới hạn dữ liệu

Một file preferences có thể gặp lỗi I/O/corruption, bị ứng dụng khác của cùng UID/extension process sử dụng sai API hoặc không thể đọc sau backup/restore. Cần phân biệt:

| Vấn đề | Cách thiết kế |
| --- | --- |
| I/O error nhất thời | Báo lỗi/giá trị fallback theo mức độ rủi ro; cho phép thử lại |
| File corruption | Cân nhắc corruption handler của DataStore theo API, quyết định có reset được không |
| Backup/restore | Quyết định cờ nào được backup, kiểm tra privacy/OS restore |
| Nhiều DataStore instance cùng file | Giữ single owner; đừng tự tạo theo mỗi màn hình |
| Nhiều process dùng chung file | Dùng MultiProcessDataStoreFactory/API phù hợp, không trộn implementation |
| Key đổi tên hoặc kiểu | Migration/versioning, test nâng cấp |
| Dữ liệu quá lớn | Chuyển sang Room/file, không nhét JSON danh sách dài trong một string key |
| Secret trong preferences | Chuyển sang secure credential strategy; revoke secret đã lộ nếu cần |

**Không dùng cơ chế tự động reset corruption cho mọi file**. Với theme, fallback “system” có thể chấp nhận được; với một thiết lập ảnh hưởng phí mạng hoặc privacy, reset sang default phải cẩn trọng và có thông tin rõ. Với consent/authorization, local không phải thẩm quyền duy nhất.

### 12.1. App backup không phải đồng bộ preference xuyên thiết bị

Android Auto Backup có thể bao gồm/exclude dữ liệu tùy cấu hình và phiên bản. Một preference được restore có thể không còn phù hợp OS/thiết bị mới, tài khoản mới hoặc chính sách công ty. Cần test first install, update, clear data, reinstall, restore và logout; **không suy ra quá trình restore luôn xảy ra**. Không đưa token vào backup chỉ vì preference file có thể được sao lưu.

## 13. iOS: UserDefaults dành cho cấu hình nhỏ, không phải mật khẩu

Trên iOS, **UserDefaults** cung cấp giao diện key-value cho preferences. Các kiểu thông dụng gồm `Bool`, `Int`, `Double`, `String`, `Data`, `Date`, `Array` và `Dictionary` với phần tử thuộc những kiểu property-list được hỗ trợ. Một model object tùy ý **không tự serialize** thành dạng lưu hợp lệ.

UserDefaults phù hợp khi cần ghi nhớ theme, cờ hướng dẫn đã xem hoặc lựa chọn sắp xếp. **Không dùng UserDefaults để lưu raw password, access/refresh token hoặc khóa bí mật**: UserDefaults không cung cấp chính sách truy cập tương đương Keychain và có thể tham gia backup theo cấu hình.

### 13.1. Định nghĩa key tập trung

~~~swift
import Foundation

enum SettingsKeys {
    static let theme = "appearance.theme.v1"
    static let wifiOnly = "network.wifiOnly.v1"
    static let onboardingVersion = "onboarding.versionSeen.v1"
}

enum ThemeChoice: String, CaseIterable {
    case system
    case light
    case dark
}

struct UiSettings {
    let theme: ThemeChoice
    let wifiOnly: Bool
    let onboardingVersion: Int
}

func readUiSettings(
    from defaults: UserDefaults = .standard
) -> UiSettings {
    let storedTheme = defaults.string(forKey: SettingsKeys.theme)
    let theme = storedTheme.flatMap(ThemeChoice.init(rawValue:))
        ?? .system

    // bool(forKey:) trả false cả khi chưa có key.
    let wifiOnly = defaults.object(
        forKey: SettingsKeys.wifiOnly
    ) as? Bool ?? true

    let version = defaults.object(
        forKey: SettingsKeys.onboardingVersion
    ) as? Int ?? 0

    return UiSettings(
        theme: theme,
        wifiOnly: wifiOnly,
        onboardingVersion: version
    )
}

func saveWifiPreference(
    _ enabled: Bool,
    to defaults: UserDefaults = .standard
) {
    defaults.set(enabled, forKey: SettingsKeys.wifiOnly)
}
~~~

### 13.2. “Key không tồn tại” khác giá trị false/0

`bool(forKey:)` trả false nếu key không tồn tại; `integer(forKey:)` trả 0 nếu key không tồn tại. Nếu default nghiệp vụ là **Wi-Fi only = true**, chỉ dùng `bool(forKey:)` sẽ đổi ngầm default sang false. Cách trên dùng `object(forKey:) as? Bool ?? true` để phân biệt.

- Khi value trong storage sai kiểu hoặc unknown enum, fallback an toàn và có thể migrate; đừng ép cast gây crash.
- `UserDefaults.standard.set(value, forKey:)` cập nhật thiết lập, hệ thống xử lý persistence; **không nên dùng `synchronize()` thường xuyên** để ép ghi mỗi khi người dùng gạt một công tắc.
- Giao diện UserDefaults không cung cấp **transaction nhiều key mạnh như DataStore.edit**. Nếu hai key phải đổi đồng thời theo invariant quan trọng, cân nhắc gom thành model có version và cơ chế ghi thích hợp hoặc thiết kế lưu trữ khác.
- Một `set` thành công ở API không đồng nghĩa mọi process/thiết bị đã đồng bộ tức thời. Cần kiểm thử vòng đời và khả năng nhận cập nhật.

## 14. SwiftUI: @AppStorage tiện lợi cho preference độc lập

SwiftUI có property wrapper **`@AppStorage`** để bind giá trị UI với UserDefaults. Ví dụ cho thiết lập **cấp bản cài**, không phải theo tài khoản:

~~~swift
import SwiftUI

struct SettingsView: View {
    @AppStorage("appearance.theme.v1")
    private var theme = "system"

    @AppStorage("network.wifiOnly.v1")
    private var wifiOnly = true

    var body: some View {
        Form {
            Picker("Giao diện", selection: $theme) {
                Text("Theo hệ thống").tag("system")
                Text("Sáng").tag("light")
                Text("Tối").tag("dark")
            }

            Toggle(
                "Chỉ đồng bộ qua mạng không tính phí",
                isOn: $wifiOnly
            )

            Text("Thiết lập được lưu trên thiết bị.")
                .font(.footnote)
        }
    }
}
~~~

- `@AppStorage` phù hợp với **giá trị nhỏ, độc lập**; khi thay đổi, SwiftUI có thể render lại theo giá trị cập nhật.
- Mã minh họa giữ theme dưới dạng String, nên khi sản xuất phải chuẩn hóa unknown value, mapping enum và thiết lập theme thực của app bằng `preferredColorScheme`/policy tương ứng.
- Nếu preference có invariant giữa nhiều key, cần validation, lỗi lưu hoặc transaction với DB/file, **không đặt toàn bộ logic vào setter của View**.
- **Đừng dùng một key cố định `orders.sort` qua mọi tài khoản** nếu setting được scope per-account. `@AppStorage` đơn giản không tự thêm account context; nên bind state từ repository theo account.
- Có thể chỉ định store khác bằng `@AppStorage(..., store: someUserDefaults)` trên những phiên bản hỗ trợ, nhưng **chỉ chọn đúng store chưa giải quyết việc phân biệt account bên trong store**.

### 14.1. Tránh trạng thái chồng chéo với @State

Nếu View giữ một `@State private var wifiOnly = false` rồi onAppear copy từ UserDefaults một lần, sau đó setting đổi ở màn khác, state này dễ lệch. Với trường độc lập, `@AppStorage` phù hợp; với use case có quyền, bất đồng bộ và account switching, dùng **observable model + repository**. Đừng kết hợp hai nguồn sự thật mà không định nghĩa chiều đồng bộ.

## 15. UIKit/SwiftUI: Settings model trung tâm và MainActor

Trên iOS, UI có thể đọc từ `UserDefaults`, nhưng app với nhiều màn hình nên có một lớp settings chuyên trách. Mục tiêu: **quản lý kiểu, giá trị mặc định và event thay đổi một chỗ**, không rải key string trong mọi ViewController.

~~~swift
import Foundation
import Combine

@MainActor
final class SettingsModel: ObservableObject {
    @Published private(set) var wifiOnly: Bool

    private let defaults: UserDefaults

    init(defaults: UserDefaults = .standard) {
        self.defaults = defaults
        self.wifiOnly = defaults.object(
            forKey: SettingsKeys.wifiOnly
        ) as? Bool ?? true
    }

    func setWifiOnly(_ value: Bool) {
        defaults.set(
            value,
            forKey: SettingsKeys.wifiOnly
        )
        wifiOnly = value
    }

    func reloadFromStorage() {
        wifiOnly = defaults.object(
            forKey: SettingsKeys.wifiOnly
        ) as? Bool ?? true
    }
}
~~~

**Giới hạn của ví dụ:** `SettingsModel` tự đồng bộ khi thao tác qua chính nó. Nếu extension/process hoặc app Settings ngoài ứng dụng cập nhật UserDefaults, phải xác định **khi nào cần reload** (ví dụ scene active trở lại, observe thay đổi theo API phù hợp). `@MainActor` bảo vệ việc cập nhật UI state trên actor chính, nhưng **không tự biến UserDefaults thành một giao thức transaction cross-process**.

Trường hợp setting có tác động lên background queue, repository cần cung cấp snapshot/policy mà worker có thể đọc theo ngữ cảnh job; không lấy `@Published` từ view model đã bị deallocate khi app vào nền.

## 16. iOS Settings.bundle và giá trị mặc định

iOS có thể hiển thị một số tùy chọn trong **Settings app** thông qua Settings bundle của ứng dụng. Thiết lập này vẫn cần logic đọc/áp dụng ở app. Một lỗi thường gặp là dựa vào giá trị default được khai báo trong Settings bundle rồi nghĩ UserDefaults đã persist nó ngay sau cài đặt.

Nếu app cần default ổn định trước khi user từng mở Settings app, có thể đăng ký **registration defaults**:

~~~swift
import Foundation

func registerDefaultSettings() {
    UserDefaults.standard.register(defaults: [
        SettingsKeys.theme: ThemeChoice.system.rawValue,
        SettingsKeys.wifiOnly: true,
        SettingsKeys.onboardingVersion: 0
    ])
}
~~~

`register(defaults:)` cung cấp fallback trong **registration domain**, **không giống ghi vĩnh viễn** bằng `set`. Người dùng chưa từng chỉnh setting có thể không có key trong persistent domain. Đây là hành vi hợp lệ: logic phải phân biệt “không có lựa chọn riêng” và “user đã chọn” nếu nghiệp vụ cần.

### 16.1. Khi app có cả Settings app và UI settings riêng

- Xác định nơi nào là nguồn thay đổi và khi nào cập nhật state UI.
- App có thể đọc lại UserDefaults khi scene chuyển active; không giả định SwiftUI View luôn được tạo mới.
- Nếu user chỉnh một key ở Settings app trong lúc app đang suspended, màn trở lại phải phản ánh giá trị mới.
- Không để tùy chọn bảo mật quan trọng chỉ được enforce trên UI; worker và backend phải kiểm tra policy/authorization của chính chúng.

## 17. iOS App Groups và suiteName: chia sẻ store đúng phạm vi

Một widget hoặc app extension có thể cần đọc một vài preference của ứng dụng chính, ví dụ theme hoặc cờ chỉ hiển thị nội dung chung. iOS cung cấp **App Groups** khi app và extension có entitlement phù hợp:

~~~swift
import Foundation

func sharedPreferences() -> UserDefaults? {
    UserDefaults(
        suiteName: "group.com.example.delivery.shared"
    )
}

func saveSharedTheme(_ theme: String) {
    guard let store = sharedPreferences() else {
        // Production: báo lỗi/cơ chế fallback rõ ràng.
        return
    }
    store.set(theme, forKey: SettingsKeys.theme)
}
~~~

**Chỉ dùng `suiteName` khi đã có App Group trong signing/entitlements**. Đoạn ví dụ không tự tạo group. Nếu không thể mở suite, không âm thầm ghi vào `standard` rồi cho rằng extension sẽ nhận dữ liệu.

### 17.1. Shared UserDefaults không tự tạo partition bảo mật

App Group là **ranh giới giữa các app/extension được cấp quyền**, không phải ranh giới giữa user A/B. Nếu widget đang hiện trên màn hình khóa, không nên chia sẻ tên đơn/ảnh/credential của A chỉ vì extension có thể đọc App Group. Tạo tập key allowlist, dữ liệu nhạy chỉ đọc sau policy và hạn chế lưu vào shared store.

**Cross-process visibility không nên được coi là transaction tức thì** cho nhiều key hoặc một hàng đợi công việc. Nếu cần phối hợp chính xác app/extension, phải chọn cơ chế chia sẻ/persistence/locking phù hợp và kiểm thử đồng thời trên thiết bị.

## 18. Đồng bộ preference giữa nhiều thiết bị: không tự động có sẵn

Cả `DataStore` và `UserDefaults.standard` mặc định là **lưu trữ cục bộ**, không phải dịch vụ đồng bộ thiết lập giữa Android và iOS. Nếu user đổi theme trên Android, iPhone không tự nhận thay đổi đó chỉ vì hai app đặt cùng key `appearance.theme`.

### 18.1. iCloud key-value storage là một cơ chế khác

Apple có `NSUbiquitousKeyValueStore` cho một số giá trị nhỏ đồng bộ qua iCloud theo entitlement và điều kiện hỗ trợ. Nó **khác UserDefaults**, có quota, giới hạn, có thể trễ và xảy ra conflict; không phải cơ chế dùng để truyền secret hoặc dữ liệu nghiệp vụ lớn. Nếu dùng, phải có chính sách hợp nhất khi hai thiết bị thay đổi cùng key.

Đối với **cross-platform Android+iOS**, một backend settings API với version/revision/ETag và auth theo user/tenant thường dễ kiểm soát hơn việc kỳ vọng hai SDK local tự đồng bộ.

### 18.2. Ưu tiên user intent và giải quyết xung đột

Ví dụ A bật `wifiOnly=true` trên thiết bị công việc do phí dữ liệu, nhưng trên máy khác user chọn false. Nếu sản phẩm quyết định wifiOnly **device-local**, hai thiết bị được giữ khác nhau. Nếu quyết định là user-cloud setting, cần quy tắc:

- Version/revision từ server, cập nhật có điều kiện.
- Last-write-wins chỉ khi chấp nhận mất lựa chọn cũ và timestamp đủ tin cậy; không tùy tiện dựa vào đồng hồ của client.
- Cho phép merge per-key, và không đè preference do policy OS/organization áp đặt.
- Offline edits được queue riêng có giới hạn, không dùng preference file như outbox tổng quát.
- Khi logout/đổi account, dừng sync cài đặt user A dưới credential B.

**Phân loại scope từ đầu** giúp tránh đồng bộ nhầm một cờ thuộc thiết bị như tiết kiệm dữ liệu di động thành yêu cầu bắt buộc trên mọi máy của user.

## 19. Tách preference cấp bản cài và cấp tài khoản

Ứng dụng Delivery có:

- `appearance.theme`: cấp bản cài, **System** mặc định.
- `network.wifiOnly`: cấp bản cài, **true** mặc định trong bối cảnh bài tập.
- `orders.sort`: **theo account**. A chọn **oldest** để rà đơn tồn lâu; B chọn **newest** để xem đơn mới.
- `onboarding.versionSeen`: cấp bản cài.
- Token/permission/outbox: **không được lưu như cùng một nhóm preference**.

### 19.1. Hai hướng tổ chức hợp lệ

| Hướng | Android | iOS | Ưu/nhược |
| --- | --- | --- | --- |
| Một store chung, key có account namespace | `orders.sort.<opaqueKey>` trong DataStore | `orders.sort.<opaqueKey>` ở UserDefaults | Đơn giản; phải quản lý cleanup/migration và không dùng raw email/token |
| Store riêng per-account | DataStore file riêng nếu quản lý instance/file/lifecycle đúng | UserDefaults suite riêng hoặc lớp store logic được thiết kế | Giảm va chạm, nhưng tăng phức tạp khởi tạo, cleanup và backup |

Với ít key theo account, một store chung có namespace rõ có thể đủ. **Đừng tạo DataStore mới trong mỗi composable** để làm per-account; nếu dùng file riêng phải có owner/caching và cơ chế đóng/release tương thích. Với iOS, `UserDefaults(suiteName:)` không tự định nghĩa “suite per account” và không thay Keychain hoặc quyền truy cập: phải quản lý đúng tên suite, quyền và cleanup.

### 19.2. Kotlin: khóa sort theo opaque account ID

~~~kotlin
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import androidx.datastore.preferences.core.stringPreferencesKey
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class AccountSortPreferences(
    private val store: DataStore<Preferences>
) {
    private fun key(accountKey: String) =
        stringPreferencesKey("orders.sort.v1.$accountKey")

    fun observeSort(accountKey: String): Flow<OrderSort> =
        store.data.map { prefs ->
            OrderSort.fromStored(prefs[key(accountKey)])
        }

    suspend fun saveSort(
        accountKey: String,
        value: OrderSort
    ) {
        store.edit { prefs ->
            prefs[key(accountKey)] = value.name
        }
    }

    suspend fun removeAccountSort(accountKey: String) {
        store.edit { prefs ->
            prefs.remove(key(accountKey))
        }
    }
}
~~~

**Quan trọng:** `accountKey` phải là opaque ID nội bộ đã xác minh và được kiểm soát format/độ dài; không chấp nhận arbitrary string từ deep link làm key. Code chỉ minh họa phân vùng key; use case gọi nó phải lấy account từ session coordinator tin cậy, kiểm tra tenant và **switch Flow khi active account đổi**. Nó không tự mã hóa preference; server vẫn phải authorize khi lấy đơn.

### 19.3. Swift: function key theo account

~~~swift
import Foundation

enum AccountPreferenceKeys {
    static func sort(for opaqueKey: String) -> String {
        "orders.sort.v1." + opaqueKey
    }
}

func saveOrderSort(
    _ value: String,
    for accountKey: String,
    defaults: UserDefaults = .standard
) {
    defaults.set(
        value,
        forKey: AccountPreferenceKeys.sort(
            for: accountKey
        )
    )
}
~~~

**Không dùng `@AppStorage("orders.sort")` cố định** cho mọi account nếu lựa chọn được phân vùng per-account. Khi B login, view model phải tải B-scoped preference mới và reset màn hình A trước khi render. Khi A → B → A nhanh, callback settings cũ cũng cần account/epoch guard nếu đọc qua pipeline bất đồng bộ.

### 19.4. Tenant và môi trường

Nếu một identity có nhiều tenant, `accountKey` cần phân biệt tenant (hoặc preference key chứa tenant opaque được kiểm soát). Staging/prod cũng không dùng chung key/session namespace nếu tách entitlement và dữ liệu. **Cấu hình riêng account không phải cơ chế cấp quyền**: user A có thể tự đổi key qua code/debug, nên backend phải kiểm tra quyền thật.

## 20. Preference ảnh hưởng đồng bộ nền: áp dụng đúng thời điểm

Cờ `wifiOnly` chỉ là **ý định của user/app**, không tự thay đổi Wi-Fi của thiết bị hoặc quyền được chạy background. Android WorkManager, Android UIDT và iOS background URLSession/BGTaskScheduler có constraints, quota và lifecycle riêng.

### 20.1. Ba thời điểm phải phân biệt

1. **Khi enqueue:** đọc preference để chọn constraint/config cho work mới.
2. **Khi worker bắt đầu:** có thể kiểm tra lại policy hiện tại theo scope; không tin dữ liệu captured từ nhiều ngày trước.
3. **Khi user đổi preference giữa chừng:** quyết định giữ job hiện tại, cancel/replan hoặc áp dụng lần kế tiếp. Đừng tự tuyên bố một toggle có thể dừng ngay request đã gửi lên server.

Ví dụ trong Delivery, B chuyển `wifiOnly=false` lúc worker của A đang pending. Vì đây là **cấu hình cấp bản cài**, constraint cho các lần enqueue mới có thể thay đổi. Nhưng job `op-73` **vẫn thuộc account A**; nó không được dùng token B hoặc lộ file A, và policy inactive-account phải được kiểm tra riêng.

### 20.2. Android WorkManager

Nếu policy chỉ cho network không tính phí, WorkManager có `NetworkType.UNMETERED` để khai báo constraint. Đây là **điều kiện lịch chạy theo quan sát OS**, không cam kết luôn là Wi-Fi và không tự thay đổi cấu hình work đã enqueue khi DataStore đổi. Có thể cần cancel/re-enqueue **unique work** và reconcile request đang xử lý. Một số transfer dài do user khởi xướng có thể phù hợp UIDT trên API hỗ trợ; tránh dùng một cờ preference để vượt hạn chế OS.

### 20.3. iOS background transfer

iOS `URLSessionConfiguration` có các thuộc tính liên quan quyền dùng cellular/expensive/constrained network theo API và phiên bản OS. Thiết kế adapter lập cấu hình đúng lúc tạo task/session và xác minh tác động của thay đổi lúc đang chạy. **Đừng giả định thay đổi UserDefaults làm thay đổi tự động mọi URLSessionTask đã tạo**. Tác vụ nền phải tự xác định đúng account và credential, không lấy lựa chọn active UI làm chứng minh được phép gửi dữ liệu.

## 21. Dữ liệu nào tuyệt đối không nên cho vào preferences thường?

| Dữ liệu | Vì sao không phù hợp | Cách khác |
| --- | --- | --- |
| Mật khẩu/OTP | Secret xác thực, rủi ro log/backup | Chỉ xử lý tạm, manager/credential provider |
| Access/refresh token | Bearer credential có thể lộ | Keychain / thiết kế Keystore-backed có policy |
| Khóa mã hóa gốc | Không được lưu cạnh dữ liệu cần bảo vệ | KeyStore/Keychain/Secure Enclave theo thiết kế |
| Danh sách đơn hàng | Cần query, đồng bộ, transaction | Room/SQLite/Core Data |
| Biên bản/ảnh/video | Kích thước lớn, cần stream và quyền | File app-private, database manifest |
| Outbox retry/operation status | Cần atomicity/idempotency/crash recovery | Transactional database/worker design |
| Chính sách server cấp quyền | Client có thể sửa | Backend authorization |
| Dữ liệu nhạy cảm nhiều người dùng | Dễ rò qua backup/key chung | Store bảo vệ theo account/retention |
| Nhật ký hành vi dài | Volume, privacy và retention | Telemetry allowlist/DB chuyên dụng |

**Cơ chế preference không đồng nghĩa encryption.** Android app sandbox hoặc iOS sandbox giảm khả năng app khác đọc trực tiếp, nhưng bản sao debug, thiết bị bị chiếm quyền, backup, SDK logging và lỗi app vẫn là rủi ro. Những cờ như analytics consent không phải giấy phép để thu thập dữ liệu trước khi consent hợp lệ; phải áp dụng chính sách pháp lý/server thực tế.

### 21.1. Backup, privacy và test fixture

Không tạo khóa kiểu `lastEnteredPassword` hoặc `authToken` “tạm trong SharedPreferences” vì nó có thể tồn tại qua restart và được backup. Nếu app cần “Remember me”, dùng phiên đăng nhập được thiết kế cho mục đích đó, giới hạn expiry/revocation và secure storage, không đưa credential vào UserDefaults/Preferences.

Không log toàn bộ bản đồ DataStore/`UserDefaults.dictionaryRepresentation()` trong debug/crash report: key có thể chứa account identifiers và giá trị có thể tiết lộ hành vi user. Dùng allowlist và ẩn PII trong telemetry. Test nên dùng tài khoản và dữ liệu giả.

## 22. Migration, schema/versioning và lỗi khôi phục

Một app có thể đổi từ `allowCellular=true` sang `wifiOnly=false`, hoặc đổi enum từ `"dark_mode"` sang `"dark"`. Nếu làm sai, người đã chọn tắt mạng di động có thể vô tình bật đồng bộ sau update.

### 22.1. Bảng chuyển đổi minh họa

| Phiên bản cũ | Phiên bản mới | Quy tắc chuyển |
| --- | --- | --- |
| `theme_mode="automatic"` | `appearance.theme.v1="system"` | Map có kiểm soát |
| `theme_mode="night"` | `appearance.theme.v1="dark"` | Map có kiểm soát |
| `allow_cellular=true` | `network.wifiOnly.v1=false` | **Đảo logic** có chủ đích |
| `allow_cellular=false` | `network.wifiOnly.v1=true` | **Đảo logic** có chủ đích |
| Chưa có `allow_cellular` | Chưa có `wifiOnly` | Áp dụng default mới, không coi user đã chọn |
| `orders.sort` không có owner | `orders.sort.v1.<accountKey>` | Chỉ chuyển khi xác định được owner; nếu không, fallback |

Nếu migration từ SharedPreferences sang DataStore, có thể dùng `SharedPreferencesMigration`; khi key đổi tên hoặc đảo Boolean phải có migration transform phù hợp phiên bản API. Trên iOS, viết migration idempotent đọc key cũ, kiểm tra presence/kiểu, ghi key mới **theo thứ tự an toàn** và không xóa old data trước khi bảo đảm kết quả. Test đường nâng cấp từ từng phiên bản mà app đã phát hành.

### 22.2. Tại sao “ghi key mới rồi xóa key cũ” không luôn đủ?

- App bị kill giữa hai bước, cả hai key tồn tại → reader phải biết **key nào có ưu tiên**.
- Một extension/process cũ vẫn ghi key cũ → conflict nếu không có policy.
- Rollback/downgrade app cũ không hiểu giá trị enum mới.
- Default thay đổi có thể làm user mất lựa chọn cũ.
- Tài khoản A/B có key cũ chung không thể gán đúng owner.

Chọn **schema version/marker và migration idempotent**, đặt thứ tự rõ: đọc/validate, ghi đích, xác nhận, đánh dấu migration, cleanup khi an toàn. Đối với invariant nhiều key/transaction phức tạp, chuyển sang storage có transaction thay vì giả định UserDefaults nhiều `set` là một commit atomic chung.

### 22.3. Corruption và recovery

Phân biệt file không tồn tại (first launch) với lỗi đọc/file corrupted. Với **theme**, fallback system rồi cảnh báo/ghi telemetry an toàn có thể chấp nhận được. Với **wifiOnly** trong ứng dụng có ràng buộc chi phí, fallback bảo thủ (ví dụ không tự dùng cellular) hợp lý hơn. Với **consent hoặc security state**, không tự áp dụng “Allow” khi storage không đọc được. Recovery logic phải được test, không chỉ unit test key-value thông thường.

## 23. Kiểm thử Android DataStore với một store cô lập

DataStore có thể được test với **`PreferenceDataStoreFactory`** và file trong thư mục test. Mỗi test phải có file/instance/scope riêng hoặc cơ chế shutdown phù hợp; nếu hai active DataStore single-process cùng dùng một file có thể sinh lỗi không phản ánh code production.

~~~kotlin
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.flow.first
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder
import java.io.File

@OptIn(ExperimentalCoroutinesApi::class)
class UiSettingsRepositoryTest {
    @get:Rule val temp = TemporaryFolder()

    @Test
    fun updatesOnePreferenceWithoutChangingOthers() = runTest {
        val store = PreferenceDataStoreFactory.create(
            scope = backgroundScope,
            produceFile = {
                File(temp.root, "settings.preferences_pb")
            }
        )
        val repo = UiSettingsRepository(store)

        assertEquals(
            true,
            repo.settings.first().wifiOnly
        )
        assertEquals(
            ThemeChoice.SYSTEM,
            repo.settings.first().theme
        )

        repo.setWifiOnly(false)

        val value = repo.settings.first()
        assertEquals(false, value.wifiOnly)
        assertEquals(ThemeChoice.SYSTEM, value.theme)
    }
}
~~~

**Phạm vi test:** kiểm tra default, cập nhật một key và giữ key khác. Nó **không** xác minh restore sau kill/restart, backup, multi-process hoặc lỗi I/O. Để kiểm tra persistence qua recreation, phải đóng scope/instance cũ rồi mở store mới an toàn trên file đó; đừng tạo hai DataStore cùng file cùng lúc. Với test nâng cao, chạy duplicate writes, migration, corruption handler và retry khi storage lỗi theo phiên bản thư viện.

### 23.1. Các phép thử cần bổ sung

- App mới: không có key → theme system, wifiOnly true.
- User đổi theme và wifiOnly trong khoảng ngắn → cả hai có giá trị cuối đúng.
- `store.edit` ném lỗi → UI không báo lưu thành công giả.
- `IOException` khi đọc → error/fallback theo policy; cancellation không bị nuốt.
- Legacy migration: theme `"night"` → `dark`, đảo `allow_cellular` đúng.
- Unknown enum string → fallback hoặc migration, không crash.
- Đổi account A/B/A → `orders.sort` đúng từng account, không có stale Flow.
- DataStore truy cập từ process khác → test factory multi-process và không trộn kiểu.
- Backup/restore với setting cũ và token không còn → không hồi sinh session bằng preferences.
- WorkManager đã enqueue rồi user đổi wifiOnly → hành vi replan/cancel được chứng minh riêng.

## 24. Kiểm thử iOS UserDefaults với test suite cô lập

Thay vì ghi `UserDefaults.standard` trong XCTest rồi để test làm bẩn preference của môi trường, tạo **suite riêng ngẫu nhiên** và xóa persistent domain sau test.

~~~swift
import Foundation
import XCTest

final class UiSettingsTests: XCTestCase {
    func testDefaultAndWrite() throws {
        let suite = "test.delivery.settings." + UUID().uuidString
        let defaults = try XCTUnwrap(
            UserDefaults(suiteName: suite)
        )
        defer {
            defaults.removePersistentDomain(
                forName: suite
            )
        }

        let initial = readUiSettings(from: defaults)
        XCTAssertEqual(initial.theme, .system)
        XCTAssertEqual(initial.wifiOnly, true)

        saveWifiPreference(false, to: defaults)

        let updated = readUiSettings(from: defaults)
        XCTAssertEqual(updated.wifiOnly, false)
        XCTAssertEqual(updated.theme, .system)
    }
}
~~~

Test này xác nhận logic đọc/ghi/default trên UserDefaults suite cô lập. Nó **chưa chứng minh** App Group entitlement, Settings.bundle, iCloud sync hoặc widget thấy thay đổi ngay. Những mục đó cần integration/UI/device test và cấu hình signing đúng.

### 24.1. UI và lifecycle trên iOS

- SwiftUI `@AppStorage` Toggle/Picker cập nhật màn hiện tại và mở lại.
- Thay setting ở Settings app rồi quay lại app, kiểm tra reload khi scene active.
- `SettingsModel` chạy trên MainActor, không cập nhật UIKit ngoài main actor.
- App Group shared preferences có thể được đọc bởi extension có entitlement, không chia sẻ secret.
- A/B có giá trị sort riêng trong cùng UserDefaults suite; unknown key không làm app crash.
- App bị OS kết thúc, cài lại/restore, user đổi iCloud account: các trường hợp khác nhau, không suy ra tất cả từ `View.onAppear`.

## 25. Ma trận 30 ca kiểm thử cấu hình nhỏ

Các ca là **độc lập**, trừ khi chỉ rõ chuỗi thao tác. Ghi OS/API, storage implementation, account/tenant, fixture, bản build và kết quả thực tế.

| ID | Điều kiện / thao tác | Kết quả cần chứng minh |
| --- | --- | --- |
| PF-01 | Cài mới không có preference | Theme system, wifiOnly true theo default bài tập |
| PF-02 | Android ghi theme DARK qua DataStore | Flow phát DARK; đóng/mở màn vẫn đúng |
| PF-03 | Android ghi hai key trong một `edit` | Invariant đúng, không mất một key |
| PF-04 | Android `runBlocking` đọc DataStore trên main | Phát hiện anti-pattern, thay Flow/async |
| PF-05 | DataStore chưa emit value đầu | UI Loading, không giả “đã lưu” |
| PF-06 | DataStore `edit` gặp IOException | Báo lỗi, không false success |
| PF-07 | DataStore file corrupted | Recovery/fallback theo policy, không auto Allow |
| PF-08 | Có hai instance single-process cùng một file | Test tránh cấu hình sai, một owner |
| PF-09 | Multiple processes dùng shared prefs file | Dùng multiprocess DataStore phù hợp và kiểm thử |
| PF-10 | SharedPreferences legacy theme `night` | Migration sang DARK đúng |
| PF-11 | Legacy `allow_cellular=false` | Giá trị `wifiOnly=true` sau migration |
| PF-12 | Unknown enum theme trong storage | Không crash, fallback system/migrate |
| PF-13 | User xóa theme key | Default system, giữ wifiOnly |
| PF-14 | Android backup restore data trên máy khác | Policy và dữ liệu hợp lệ, token không xuất hiện |
| PF-15 | iOS `bool(forKey:)` với key thiếu | Không hiểu sai false thành user chọn false |
| PF-16 | SwiftUI Toggle `@AppStorage` | Giá trị cập nhật và UI phản ánh đúng |
| PF-17 | SwiftUI Picker lưu chuỗi không hợp lệ | Fallback/validation, không crash |
| PF-18 | Settings.bundle chưa từng được mở | Runtime default vẫn đúng |
| PF-19 | iOS Settings app đổi setting khi app nền | Reload khi active và phản ánh giá trị mới |
| PF-20 | XCTest UserDefaults suite riêng | Không làm bẩn standard defaults |
| PF-21 | App Group extension có entitlement | Chỉ đọc key allowlist, đúng suite |
| PF-22 | App Group suite không cấu hình | Báo lỗi/fallback, không tự coi shared |
| PF-23 | iCloud key-value sync bị trễ/conflict | Không coi eventual state là transaction |
| PF-24 | A sort OLDEST, B sort NEWEST | Đổi account không hiển thị nhầm sort |
| PF-25 | A → B → A nhanh, Flow A cũ emit | Account/epoch guard bỏ kết quả stale |
| PF-26 | B logout, A còn phiên | Cleanup preference B đúng scope, không xóa A |
| PF-27 | Worker đã enqueue rồi user đổi wifiOnly | Hành vi replan/áp dụng lần sau theo policy |
| PF-28 | App offline, không có token hợp lệ | Preference không biến thành quyền truy cập API |
| PF-29 | Screen reader + font lớn + Reduced Motion | Label, state và lỗi đọc được, không phụ thuộc animation |
| PF-30 | Thử ghi password/refresh token vào preference | Security review/test ngăn secret trong store/log/backup |

**Bằng chứng cần thu thập:** key/default/migration version, data snapshot đã loại secret, UI state, thời điểm emit, lỗi ghi/đọc, account scope, worker constraint, App Group entitlement và kết quả sau restart. Không đưa credential thật vào artifact QA.

## 26. Bài thực hành: cấu hình cục bộ của Delivery

### 26.1. Dữ kiện giả định

Ứng dụng Delivery chạy Android (Kotlin/Jetpack Compose, WorkManager) và iOS (SwiftUI, URLSession background). Trên **một thiết bị**, có hai account **A** và **B**:

- `appearance.theme` là **cấp bản cài**, default `system`.
- `network.wifiOnly` là **cấp bản cài**, default **true**; đây là lựa chọn UX của bài tập, không phải quyết định OS/network permission.
- `orders.sort` là **theo account**, default `newest`; sau khi chọn, A dùng `oldest`, B giữ `newest`.
- `onboarding.versionSeen` là **cấp bản cài**, default **0**.
- A có một biên bản offline `proof-73`, operation ID `op-73`, đang chờ đồng bộ. Đây là **dữ liệu nghiệp vụ trong DB/file**, tuyệt đối không đặt trong preference key.
- **Chính sách đồng bộ của bài tập:** nếu user đổi `wifiOnly` khi work đang chờ, ứng dụng lên lịch lại work chưa chạy theo constraint mới; work đã truyền dữ liệu có chính sách riêng để cancel/reconcile. Việc chọn active B **không đổi owner op-73**, và không dùng token B cho A.
- Các bài thử migration, backup và logout là **tình huống độc lập**; không tự cộng thêm dữ liệu từ ca này sang ca khác.

### 26.2. Yêu cầu người học

1. Lập bảng cấu hình gồm key, type, default, scope, owner, retention và nguồn sự thật.
2. Giải thích tại sao `proof-73`, raw password, refresh token và danh sách đơn hàng không thuộc DataStore/UserDefaults.
3. Cài `UiSettingsRepository` Android bằng Preferences DataStore, `ThemeChoice` và cờ wifiOnly, `Flow` cùng `suspend edit`.
4. Cài repository sort theo account với opaque accountKey; không để B đọc preference A.
5. Với legacy app có `allow_cellular`, viết kế hoạch migrate để `wifiOnly = !allow_cellular` khi key cũ tồn tại; bảo đảm default khi key thiếu.
6. Trên SwiftUI, dùng `@AppStorage` cho theme và wifiOnly cấp bản cài; cài `SettingsModel` hoặc repository cho sort theo account.
7. Với iOS Settings.bundle, đăng ký defaults và thử tình huống user chưa mở Settings app.
8. Giải thích vì sao App Group UserDefaults chỉ cần nếu widget/extension được entitlement, và vì sao vẫn cần account-scoped data.
9. Cho user A đặt sort oldest, B chọn newest, switch A → B → A; viết test không có state stale.
10. Khi wifiOnly đổi từ true sang false, thiết kế hành vi WorkManager và URLSession task đã enqueue, phân biệt ý định user và scheduler OS.
11. Viết test Android cho unknown enum, lỗi ghi, reset theme giữ wifiOnly, migration và corruption; viết XCTest dùng isolated suite.
12. Chọn **ít nhất 15 ca PF-01…PF-30**, chia Unit, storage integration, UI/lifecycle, device/background/security; ghi expected output và bằng chứng.

### 26.3. Hướng tự đối chiếu

| Chủ đề | Kết quả đạt |
| --- | --- |
| Android local settings | DataStore Flow/transaction, không đọc blocking trên UI thread |
| iOS local settings | UserDefaults/@AppStorage, default phân biệt missing key |
| Theme | Default system, cấp bản cài, có fallback enum |
| Network | Default wifiOnly true; worker/scheduler dùng policy đã kiểm tra |
| Sort A/B | A oldest, B newest, giữ đúng sau switch/restart |
| Legacy migration | `allow_cellular=false` → `wifiOnly=true`; key thiếu → default |
| Security | Password/token/key không được lưu trong preference thường |
| Offline | Outbox `op-73` ở DB/file theo A, không là một preference key |
| Background | Không mặc định toggle dừng ngay HTTP request đang chạy |
| iOS App Group | Chỉ khi có entitlement; shared store không thay partition A/B |
| Backup | Restore đúng policy, không tự coi preference là phiên hợp lệ |
| Testing | Default, write/read, errors, migration, switching, device và privacy |

**Tiêu chí đạt:** người học giải thích được vì sao mỗi key được đặt đúng storage/scope, update cấu hình không làm mất lựa chọn khác, account B không thấy preference A, công việc nền vẫn có owner và secret không rơi vào kho key-value thường.

## 27. Lỗi thường gặp, checklist và tài liệu tham khảo

### 27.1. Những lỗi phổ biến

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Lưu mọi dữ liệu trong preference | Không query/transaction, file lớn, rò secret | Chọn Room/file/Keychain theo loại |
| `bool(forKey:)` với default true | Key thiếu bị hiểu thành false | `object(forKey:)` hoặc register defaults |
| Ghi `@State` rồi quên persist | Mất cấu hình sau restart | Source of truth rõ ràng |
| Dùng `rememberSaveable` thay DataStore | Chỉ là UI restoration, không là settings store | Repository Flow/DataStore |
| Tạo DataStore mới mỗi màn | Lỗi nhiều instance cùng file | Singleton/inject application scope |
| `runBlocking` DataStore trên main thread | Jank/ANR | suspend/Flow và UI loading |
| Bắt mọi Throwable rồi emit default | Che cancellation/lỗi lập trình | Phân biệt IOException/corruption |
| Gọi `clear()` để reset theme | Xóa nhầm wifiOnly/onboarding | Remove đúng key |
| Dùng `SharedPreferences.commit()` trên main | Block UI | DataStore hoặc async theo policy |
| Cho token vào UserDefaults/DataStore | Secret không được bảo vệ đúng | Keychain/Keystore-backed design |
| Dùng cùng `orders.sort` cho A và B | Lẫn lựa chọn và state | Namespace per account/tenant |
| User switch nhưng Flow cũ vẫn emit | UI B thấy value A | Account + epoch/request guards |
| Ghi nhiều UserDefaults key như transaction | Có trạng thái trung gian/race | Model/transaction store phù hợp |
| Coi App Groups là account sandbox | Widget có thể thấy dữ liệu sai account | Share allowlist + owner check |
| Nghĩ UserDefaults sync Android↔iOS | Mất/khác lựa chọn | Backend sync nếu sản phẩm cần |
| Toggle wifiOnly tự đổi WorkManager task cũ | Constraint thực tế không thay | Replan/worker policy test |
| Migration đổi nghĩa Boolean sai | Bật data di động trái ý user | Mapping, presence và version test |
| Restore preferences = session hợp lệ | Dữ liệu/credential hết hạn | Reauth và authorization |

### 27.2. Checklist nghiệm thu trước phát hành

- [ ] Có bảng mô tả từng key, type, default, scope, retention và owner.
- [ ] Không lưu password/token/OTP, outbox, ảnh/video hoặc bản ghi DB trong preferences thường.
- [ ] Android DataStore được khởi tạo một lần per file/process đúng factory; không block UI bằng `runBlocking`.
- [ ] DataStore Flow và edit có xử lý lỗi, cancellation và Loading/Ready/Failed theo policy.
- [ ] Các lựa chọn có quan hệ được update atomic trong DataStore hoặc storage phù hợp.
- [ ] SharedPreferences cũ có migration kiểm tra missing key/đảo Boolean/unknown enum.
- [ ] Proto schema nếu sử dụng có reserved fields, enum default, compatibility và serializer.
- [ ] iOS UserDefaults phân biệt missing key với false/0, không lạm dụng `synchronize()`.
- [ ] `@AppStorage` dùng cho key độc lập; settings phức tạp có repository và validation.
- [ ] App Group suite có entitlement và chỉ chia sẻ những key thật cần; không có secret.
- [ ] Cấu hình cấp account/tenant không lẫn với cấu hình cấp bản cài, không dùng email/token làm key.
- [ ] WorkManager/iOS background task có chính sách khi preference thay đổi, không vượt OS quota/constraints.
- [ ] Backup/restore, corruption, logout và migration được test trên đúng OS mục tiêu.
- [ ] Accessibility labels, error state và Reduced Motion vẫn có nghĩa không cần animation.
- [ ] Có test unit, storage integration, UI, device và security cho những key quan trọng.
- [ ] Telemetry/log không dump toàn bộ preference store chứa thông tin nhận diện user.

### 27.3. Tài liệu tham khảo nền tảng

- Android — [DataStore overview](https://developer.android.com/topic/libraries/architecture/datastore): so sánh Preferences/Proto DataStore với SharedPreferences và Room, quy tắc đọc/ghi.
- Android — [DataStore implementation](https://developer.android.com/topic/libraries/architecture/datastore#preferences-datastore): `preferencesDataStore`, `DataStore.edit`, `Flow` và migration.
- Android — [DataStore migrations](https://developer.android.com/topic/libraries/architecture/datastore#migrate-from-sharedpreferences): `SharedPreferencesMigration` theo phiên bản thư viện.
- Android — [SharedPreferences reference](https://developer.android.com/reference/android/content/SharedPreferences): `apply`, `commit` và giới hạn legacy.
- Android — [WorkManager constraints](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/define-work#work-constraints): network constraint và lịch công việc theo hệ điều hành.
- Apple — [UserDefaults](https://developer.apple.com/documentation/foundation/userdefaults): API key-value, registration defaults và cấu hình suite.
- Apple — [AppStorage](https://developer.apple.com/documentation/swiftui/appstorage): tích hợp UserDefaults với SwiftUI.
- Apple — [Implementing an iOS Settings Bundle](https://developer.apple.com/library/archive/documentation/Cocoa/Conceptual/UserDefaults/Preferences/Preferences.html): Settings.bundle và default values.
- Apple — [App Groups](https://developer.apple.com/documentation/xcode/configuring-app-groups): entitlement/chia sẻ storage giữa app và extensions.
- Apple — [NSUbiquitousKeyValueStore](https://developer.apple.com/documentation/foundation/nsubiquitouskeyvaluestore): iCloud key-value sync, khác `UserDefaults.standard`.
- Apple — [Keychain Services](https://developer.apple.com/documentation/security/keychain-services): nơi lưu credential cần bảo vệ, không phải UserDefaults.

**Kết luận:** preference là công cụ tốt cho **những cấu hình nhỏ, có kiểu, scope và default rõ ràng**. Trên Android, DataStore giúp đọc bất đồng bộ và cập nhật transactional cho nhóm key-value; trên iOS, UserDefaults và @AppStorage đơn giản hóa trải nghiệm cài đặt. Tuy vậy, **không cơ chế nào tự cấp quyền user, mã hóa secret, tách hai account hoặc đồng bộ giữa Android/iOS**. Khi dự án xác định đúng nơi lưu, quản lý migration/backup/lifecycle và test trường hợp biên, những công tắc tưởng nhỏ như dark mode hay Wi-Fi-only sẽ vận hành đúng và không ảnh hưởng sai tới dữ liệu offline hay phiên đăng nhập.

