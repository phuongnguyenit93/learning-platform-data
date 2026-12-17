# Di chuyển thiết lập cũ sang DataStore có thể kiểm tra

> **Học phần:** DataStore và tệp  
> **Bối cảnh:** `ANDROID_APPLICATION_DEVELOPMENT` — phát triển Android bằng Kotlin và Jetpack Compose, tổ chức UI qua ViewModel/Flow, lưu dữ liệu nghiệp vụ với Room, đồng bộ ngoại tuyến bằng WorkManager, kiểm thử trên thiết bị và phát hành Google Play. Bài này tập trung vào **migrating các thiết lập ứng dụng đang nằm trong SharedPreferences sang DataStore** và thiết kế để việc chuyển đổi có thể được kiểm tra, chạy lại an toàn và triển khai dần.

## 1. Bài toán thực tế: nâng cấp ứng dụng mà không làm mất thiết lập

Một phiên bản cũ của ứng dụng ghi chú đã lưu tùy chọn của người dùng bằng `SharedPreferences`:

- `dark_mode`: Boolean, `true` là giao diện tối, `false` là giao diện sáng.
- `notifications_enabled`: Boolean, người dùng cho phép ứng dụng gửi thông báo theo lựa chọn trong ứng dụng.
- `font_scale_percent`: Int, cỡ chữ theo phần trăm, ví dụ 120.
- Cả ba nằm trong file preferences tên `legacy_settings`.

Phiên bản mới chuyển sang **Preferences DataStore** với file tên `app_settings`. Đồng thời, sản phẩm muốn thay `dark_mode` bằng `theme_mode` kiểu String có ba giá trị `system`, `light`, `dark`. Các khóa thông báo và cỡ chữ giữ nguyên tên và kiểu.

Mục tiêu sau cập nhật:

1. Người đã chọn giao diện tối vẫn có **theme = dark**, không bị trả về mặc định.
2. Nếu người chưa từng lưu `dark_mode`, màn mới dùng mặc định **system**, không hiểu nhầm là light.
3. `notifications_enabled = false` phải được giữ đúng; không được biến thành true chỉ vì dùng toán tử Elvis sai.
4. Khi migration bị gián đoạn hoặc cần chạy lại, dữ liệu **không bị ghi đè hoặc nhân đôi tác dụng phụ**.
5. Test có thể chuẩn bị SharedPreferences cũ, tạo DataStore mới với một file thử riêng, đọc kết quả và so sánh từng khóa.
6. Sau khi chuyển đổi, màn Compose chỉ đọc/ghi qua repository DataStore, không tiếp tục duy trì **hai nguồn sự thật**.

Bài học dùng **một bộ dữ kiện minh họa**, không mô tả một project hay dữ liệu cá nhân thực sự đã tồn tại.

## 2. Phân biệt SharedPreferences, Preferences DataStore, Proto DataStore và Room

| Công cụ | Dữ liệu phù hợp | Đặc điểm cần nhớ |
|---|---|---|
| `SharedPreferences` | Thiết lập đơn giản của ứng dụng Android cũ. | API cũ, thường đọc kiểu đồng bộ, `apply/commit` để ghi. |
| **Preferences DataStore** | Thiết lập key-value như theme, thông báo, cỡ chữ. | API coroutine/Flow, cập nhật bằng transaction qua `edit`. |
| **Proto DataStore** | Cấu hình có schema kiểu mạnh và cấu trúc rõ ràng. | Cần serializer/schema protobuf và migration theo kiểu dữ liệu tương ứng. |
| **Room** | Ghi chú, danh sách, bản nháp, quan hệ dữ liệu, truy vấn. | SQLite, DAO, transaction và Flow. |
| **Tệp ứng dụng/SAF** | Export/import, ảnh đính kèm, tài liệu lớn. | Quản lý stream, URI và quyền truy cập tệp, không thay bằng một Preference String. |

**Không chuyển nội dung ghi chú hàng nghìn dòng sang Preferences DataStore** chỉ vì dự án đang nâng cấp hệ thống lưu trữ. Room vẫn phù hợp cho entity, tìm kiếm, phân trang và đồng bộ offline. DataStore xử lý **cấu hình nhỏ**, còn WorkManager tiếp tục xử lý đồng bộ đã lên lịch theo yêu cầu sản phẩm.

### Khi nào dùng Preferences DataStore?

Ở ví dụ này, ba trường `theme_mode`, `notifications_enabled` và `font_scale_percent` là những thiết lập key-value. Preferences DataStore đủ đơn giản và có hỗ trợ `SharedPreferencesMigration` cho chuyển đổi từ dữ liệu cũ.

Nếu cần một schema dữ liệu lồng nhau phức tạp, enum được định nghĩa bằng protobuf hoặc yêu cầu kiểu chặt chẽ giữa nhiều phiên bản ứng dụng, có thể cân nhắc Proto DataStore. **Không tự gọi một Preferences DataStore là Proto DataStore**; cách định nghĩa serializer và migration khác nhau.

## 3. Hợp đồng migration phải được viết trước khi code

Ta định nghĩa mapping rõ:

| Khóa cũ trong `legacy_settings` | Kiểu cũ | Khóa mới trong `app_settings` | Kiểu mới | Quy tắc |
|---|---|---|---|---|
| `dark_mode` | Boolean | `theme_mode` | String | Có `true` → `dark`; có `false` → `light`; **không có** → `system`. |
| `notifications_enabled` | Boolean | `notifications_enabled` | Boolean | Giữ nguyên, kể cả giá trị `false`. |
| `font_scale_percent` | Int | `font_scale_percent` | Int | Giữ nguyên giá trị hợp lệ; giá trị ngoài dải được xử lý theo policy hiển thị/sửa dữ liệu. |

Giả định chính sách giá trị mới:

- Theme: `system`, `light`, `dark`; giá trị lạ → hiển thị `system` và ghi nhận vấn đề nếu cần.
- Thông báo: mặc định `true` **khi không tồn tại khóa**; đây là mặc định của ví dụ, phải phù hợp sản phẩm và quyền thông báo thực tế của Android.
- Cỡ chữ: mặc định 100%, phạm vi giao diện `80..200`. Nếu file cũ chứa `300`, cần một chính sách clamp hoặc xử lý dữ liệu bất thường có kiểm thử.
- Quyền gửi thông báo ở mức hệ điều hành **khác** tùy chọn trong ứng dụng. `notifications_enabled=true` trong DataStore không tự cấp quyền runtime `POST_NOTIFICATIONS`.

**Bất biến migration:** đích mới đã có giá trị hợp lệ thì **không ghi đè** giá trị đó bằng bản cũ đến sau. Điều này quan trọng khi người dùng đã thay đổi theme qua DataStore nhưng một luồng code lỗi vẫn còn ghi SharedPreferences.

## 4. Luồng khởi động sau nâng cấp

Mô hình mục tiêu:

```mermaid
flowchart TD
    A["Ứng dụng phiên bản mới khởi động"] --> B["Tạo/lấy singleton DataStore"]
    B --> C["Lần truy cập data / edit đầu tiên"]
    C --> D["Danh sách DataMigration chạy trước dữ liệu được phát"]
    D --> E["SharedPreferencesMigration: copy khóa được chọn"]
    E --> F["LegacyThemeKeyMigration: dark_mode → theme_mode"]
    F --> G["DataStore commit dữ liệu đã migrate"]
    G --> H["SettingsRepository: Flow<AppSettings>"]
    H --> I["SettingsViewModel: StateFlow"]
    I --> J["Compose: render theme/notification/font"]
    K["Người dùng đổi thiết lập"] --> L["Repository.edit()"]
    L --> G
```

Migration được gắn **ngay lúc tạo DataStore**, không phải tự gọi `migrateSettings()` tùy ý trong Activity rồi hy vọng nó chạy trước khi UI đọc. DataStore áp dụng danh sách migration **trước khi cung cấp dữ liệu** cho các truy cập tương ứng. Cách này giúp tránh một màn hình thấy mặc định rồi màn hình khác thấy dữ liệu cũ chỉ vì trình tự Activity.

**Lưu ý:** migration có thể được thử lại nếu lần trước thất bại trước khi hoàn tất. Vì vậy mã custom phải **idempotent**: chạy một hay nhiều lần cùng dữ liệu không tạo side effect mới hoặc thay đổi kết quả ngoài ý định.

## 5. Các dependency và cấu trúc mã minh họa

Ứng dụng cần các dependency tương thích với phiên bản project:

```kotlin
// build.gradle.kts của app — minh họa cấu trúc, không pin phiên bản.
dependencies {
    implementation("androidx.datastore:datastore-preferences:<version>")
    implementation("androidx.lifecycle:lifecycle-runtime-compose:<version>")
    implementation("androidx.lifecycle:lifecycle-viewmodel-ktx:<version>")

    // Chọn framework test đúng môi trường Android/instrumentation.
    androidTestImplementation("androidx.test:core:<version>")
    androidTestImplementation("androidx.test.ext:junit:<version>")
}
```

Các chuỗi `<version>` chỉ là placeholder phải thay bằng phiên bản do project quản lý (version catalog/BOM khi thích hợp), **không phải tệp Gradle chạy được nguyên văn**. Bài không sửa cấu hình build hoặc giả định một version cụ thể đã cài.

Giả sử mã được chia về mặt khái niệm:

```text
data/settings/
  SettingsKeys.kt
  SettingsMigrations.kt
  SettingsRepository.kt
ui/settings/
  SettingsViewModel.kt
  SettingsScreen.kt
androidTest/
  SettingsMigrationTest.kt
```

Đây là sơ đồ gợi ý kiến trúc, **không phải yêu cầu tạo thêm file trong nhiệm vụ viết Markdown**. Quan trọng nhất là repository được inject `DataStore<Preferences>` để production và test có thể thay cách tạo instance mà không đổi logic UI.

## 6. Định nghĩa keys và mô hình domain

Nên tập trung việc khai báo key ở một chỗ, tránh gõ chuỗi tên khóa nhiều nơi.

```kotlin
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey

object SettingsKeys {
    const val LEGACY_FILE = "legacy_settings"

    // Chỉ dùng trong migration, không cho UI mới ghi.
    val OLD_DARK_MODE = booleanPreferencesKey("dark_mode")

    val THEME_MODE = stringPreferencesKey("theme_mode")
    val NOTIFICATIONS = booleanPreferencesKey("notifications_enabled")
    val FONT_SCALE_PERCENT = intPreferencesKey("font_scale_percent")
}

enum class ThemeMode(val storedValue: String) {
    SYSTEM("system"),
    LIGHT("light"),
    DARK("dark");

    companion object {
        fun fromStorage(raw: String?): ThemeMode =
            entries.firstOrNull { it.storedValue == raw } ?: SYSTEM
    }
}

data class AppSettings(
    val themeMode: ThemeMode = ThemeMode.SYSTEM,
    val notificationsEnabled: Boolean = true,
    val fontScalePercent: Int = 100
)
```

Chỉ dùng `null` để biểu thị **khóa không tồn tại** khi đọc Preferences; Boolean `false` là dữ liệu hợp lệ. Không viết kiểu `value ?: true` vào một biểu thức đã biến false thành null trước đó.

Với enum, lưu String rõ nghĩa giúp tiện nâng cấp, nhưng cần quy tắc cho giá trị không nhận diện được. Một repository production có thể lưu thêm cảnh báo chẩn đoán không chứa dữ liệu riêng, thay vì âm thầm sửa dữ liệu trước khi biết lỗi từ đâu.

## 7. Migration chuẩn cho khóa giữ nguyên tên và kiểu

`SharedPreferencesMigration` là công cụ AndroidX dành cho việc chuyển từ SharedPreferences sang DataStore. Với **Preferences DataStore**, các kiểu cơ bản tương thích gồm Boolean, Float, Int, Long, String và Set<String>.

Ví dụ:

```kotlin
import android.content.Context
import androidx.datastore.preferences.SharedPreferencesMigration

fun legacyKeyMigration(context: Context) =
    SharedPreferencesMigration(
        context = context,
        sharedPreferencesName = SettingsKeys.LEGACY_FILE,
        keysToMigrate = setOf(
            "dark_mode",
            "notifications_enabled",
            "font_scale_percent"
        )
    )
```

**Điểm cần hiểu:**

1. `context` được dùng để truy cập SharedPreferences tên `legacy_settings` — **không phải** tên DataStore.
2. `keysToMigrate` giới hạn khóa được chuyển, tránh đưa mọi thông tin cũ không còn cần thiết sang file mới.
3. Các khóa có **cùng tên, cùng kiểu** sẽ được sao chép tự động. Boolean `notifications_enabled=false` vẫn là false.
4. Nếu khóa đã tồn tại ở DataStore, migration tiêu chuẩn **không ghi đè** khóa đó bằng giá trị từ SharedPreferences.
5. `dark_mode` lúc này mới được chép tạm sang DataStore **dưới tên cũ**; cần bước thứ hai để chuyển nó thành `theme_mode`.
6. Sau một migration thành công, SharedPreferencesMigration có thể dọn khóa đã chuyển ở nguồn; nếu nguồn rỗng, nó có thể thử xóa file SharedPreferences. Không phụ thuộc vào file cũ vẫn còn sau khi hoàn tất.

**Không tiếp tục đọc SharedPreferences ở repository mới** sau khi đã cài DataStore. Đọc song song hai nơi là nguồn gây lệch dữ liệu trong giai đoạn chuyển đổi.

## 8. Chuyển dark_mode Boolean thành theme_mode String

Bước tự động theo key chưa đủ cho một thay đổi **tên và ngữ nghĩa**. Ta thêm một `DataMigration<Preferences>` chạy **sau** `SharedPreferencesMigration`.

```kotlin
import androidx.datastore.core.DataMigration
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.toMutablePreferences

class LegacyThemeKeyMigration : DataMigration<Preferences> {

    override suspend fun shouldMigrate(
        currentData: Preferences
    ): Boolean =
        currentData[SettingsKeys.OLD_DARK_MODE] != null

    override suspend fun migrate(
        currentData: Preferences
    ): Preferences {
        val oldDarkMode =
            currentData[SettingsKeys.OLD_DARK_MODE]
                ?: return currentData

        val updated = currentData.toMutablePreferences()

        // Giá trị mới đã có thì phải giữ nguyên.
        if (updated[SettingsKeys.THEME_MODE] == null) {
            updated[SettingsKeys.THEME_MODE] =
                if (oldDarkMode) "dark" else "light"
        }

        // Không để key cũ xuất hiện trong dữ liệu cuối.
        updated.remove(SettingsKeys.OLD_DARK_MODE)
        return updated
    }

    override suspend fun cleanUp() {
        // Không có side effect riêng để dọn.
    }
}
```

### Vì sao kiểm tra old key bằng != null?

Trường hợp `oldDarkMode = false` là **có khóa** và cần chuyển thành `light`. Câu lệnh như:

```kotlin
// Sai: không migrate khi giá trị hợp lệ là false.
if (currentData[SettingsKeys.OLD_DARK_MODE] == true) {
    // ...
}
```

sẽ bỏ qua người từng chọn chế độ sáng. `null` mới là dấu hiệu **không có khóa**.

### Vì sao kiểm tra theme_mode đã tồn tại?

Giả sử DataStore đã có `theme_mode="system"` do app mới ghi trước một lần migration chạy lại. Chuyển `dark_mode=true` thành `dark` mà không kiểm tra sẽ phá lựa chọn mới. Vì vậy mã chỉ đặt `theme_mode` nếu nó vắng mặt.

`shouldMigrate` chỉ hỏi liệu old key còn tồn tại hay không, kể cả khi theme mới đã có, để `migrate` vẫn có thể **xóa khóa cũ** mà không sửa giá trị mới.

**Tính idempotent:** sau lần chuyển thành công, `OLD_DARK_MODE` bị xóa; lần sau `shouldMigrate` trả false. Nếu migration được chạy lại trước khi lưu trọn vẹn, việc chuyển cùng dữ liệu vẫn không gây tăng counter, gửi log ngoài hay cập nhật mạng.

## 9. Tạo DataStore một lần cho ứng dụng và gắn migrations đúng thứ tự

Dùng property delegate `preferencesDataStore` ở mức top-level và khai báo migration trong `produceMigrations`.

```kotlin
import android.content.Context
import androidx.datastore.core.DataMigration
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.SharedPreferencesMigration
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.preferencesDataStore

fun createSettingsMigrations(
    context: Context,
    legacyName: String = SettingsKeys.LEGACY_FILE
): List<DataMigration<Preferences>> = listOf(
    SharedPreferencesMigration(
        context = context,
        sharedPreferencesName = legacyName,
        keysToMigrate = setOf(
            "dark_mode",
            "notifications_enabled",
            "font_scale_percent"
        )
    ),
    LegacyThemeKeyMigration()
)

val Context.settingsDataStore: DataStore<Preferences>
    by preferencesDataStore(
        name = "app_settings",
        produceMigrations = { appContext ->
            createSettingsMigrations(appContext)
        }
    )
```

Trong project, các lớp/khóa/extension được tổ chức vào file và package phù hợp, không copy lặp cùng một khai báo.

**Thứ tự migration không được đảo:**

- Nếu chạy `LegacyThemeKeyMigration` **trước**, nó không thấy `dark_mode` trong DataStore còn trống.
- `SharedPreferencesMigration` sau đó mới chép `dark_mode` vào, khiến dữ liệu cuối không có `theme_mode` như mong muốn.
- Đúng: **copy từ SharedPreferences → chuẩn hóa/đổi key trong Preferences → DataStore lưu bản cuối**.

### Quy tắc singleton và đường dẫn file

Không tạo hai `DataStore` hoạt động đồng thời trên **cùng file**. Điều này có thể gây lỗi nhất quán và vi phạm hợp đồng của thư viện. Production nên dùng một instance được quản lý qua delegate/DI singleton theo scope application.

Mẫu `preferencesDataStore(name="app_settings")` quản lý đường dẫn dữ liệu chuẩn của delegate. **Đừng** vừa dùng delegate này, vừa gọi `PreferenceDataStoreFactory.create` trỏ vào đúng file `app_settings.preferences_pb` trong cùng tiến trình. Factory được dùng trong **test với file khác**.

Nếu ứng dụng thực sự có nhiều process truy cập cùng một file, phải chọn giải pháp multi-process DataStore được hỗ trợ theo nhu cầu, không giả định instance single-process có thể dùng xuyên process một cách an toàn.

## 10. Viết repository để ViewModel và test không phụ thuộc SharedPreferences

Tầng dữ liệu mới chỉ nhận `DataStore<Preferences>`, không giữ `SharedPreferences`.

```kotlin
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class SettingsRepository(
    private val dataStore: DataStore<Preferences>
) {
    val settings: Flow<AppSettings> =
        dataStore.data.map { preferences ->
            AppSettings(
                themeMode = ThemeMode.fromStorage(
                    preferences[SettingsKeys.THEME_MODE]
                ),
                notificationsEnabled =
                    preferences[SettingsKeys.NOTIFICATIONS] ?: true,
                fontScalePercent =
                    (preferences[SettingsKeys.FONT_SCALE_PERCENT] ?: 100)
                        .coerceIn(80, 200)
            )
        }

    suspend fun setThemeMode(mode: ThemeMode) {
        dataStore.edit { preferences ->
            preferences[SettingsKeys.THEME_MODE] = mode.storedValue
        }
    }

    suspend fun setNotificationsEnabled(enabled: Boolean) {
        dataStore.edit { preferences ->
            preferences[SettingsKeys.NOTIFICATIONS] = enabled
        }
    }

    suspend fun setFontScalePercent(percent: Int) {
        require(percent in 80..200)
        dataStore.edit { preferences ->
            preferences[SettingsKeys.FONT_SCALE_PERCENT] = percent
        }
    }
}
```

Điểm chính:

- `dataStore.data` phát Preferences dưới dạng Flow; repository **map sang domain model** để UI không biết tên khóa.
- `edit` là suspend API: cập nhật được thực hiện qua cơ chế giao dịch của DataStore; không gọi `SharedPreferences.Editor.apply()` nữa.
- `false` được giữ vì toán tử `?: true` chỉ áp dụng khi **thiếu khóa**, không áp dụng cho false.
- `coerceIn(80, 200)` chỉ giới hạn **giá trị được trình bày**; nó không âm thầm rewrite giá trị trong DataStore. Nếu muốn sửa dữ liệu persisted một lần, thiết kế migration/validation riêng.
- Khi nhiều thao tác cần cập nhật cùng lúc một cách nguyên tử, có thể đặt nhiều lệnh gán **trong cùng một `edit { ... }`**.

Không đặt công việc mạng, transaction Room dài hoặc logic UI trong `edit`. DataStore dành cho cấu hình nhỏ; repository có trách nhiệm ánh xạ/kiểm tra giá trị.

## 11. Từ repository lên ViewModel và Compose

ViewModel chuyển Flow cấu hình thành state dễ render:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.combine
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.launch

data class SettingsUiState(
    val settings: AppSettings = AppSettings(),
    val errorMessage: String? = null
)

class SettingsViewModel(
    private val repository: SettingsRepository
) : ViewModel() {
    private val error = MutableStateFlow<String?>(null)

    val uiState: StateFlow<SettingsUiState> =
        combine(repository.settings, error) { settings, message ->
            SettingsUiState(settings, message)
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = SettingsUiState()
        )

    fun onThemeSelected(theme: ThemeMode) {
        viewModelScope.launch {
            try {
                error.value = null
                repository.setThemeMode(theme)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (failure: Exception) {
                error.value = "Không lưu được giao diện"
            }
        }
    }

    fun onNotificationsChanged(enabled: Boolean) {
        viewModelScope.launch {
            try {
                error.value = null
                repository.setNotificationsEnabled(enabled)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (failure: Exception) {
                error.value = "Không lưu được tùy chọn thông báo"
            }
        }
    }
}
```

Và giao diện Compose tối giản:

```kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.FilterChip
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun SettingsRoute(viewModel: SettingsViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    Column(modifier = Modifier.padding(16.dp)) {
        Text("Giao diện")

        ThemeMode.entries.forEach { mode ->
            FilterChip(
                selected = state.settings.themeMode == mode,
                onClick = { viewModel.onThemeSelected(mode) },
                label = { Text(mode.storedValue) }
            )
        }

        Text("Cho phép thông báo trong ứng dụng")
        Switch(
            checked = state.settings.notificationsEnabled,
            onCheckedChange = viewModel::onNotificationsChanged
        )

        state.errorMessage?.let { Text(it) }
    }
}
```

Ví dụ UI cố ý ngắn, chưa mô tả cả màn hình font size hoặc xử lý permission thông báo hệ thống. Trong sản phẩm thật nên bổ sung nhãn dễ hiểu thay vì show enum tiếng Anh, đảm bảo accessibility và xử lý trạng thái **chưa có dữ liệu đầu tiên**.

**Tình huống quan trọng khi khởi động:** `stateIn` có `initialValue = SettingsUiState()`, nên UI có thể thấy mặc định trong một khoảng rất ngắn trước khi migration và `dataStore.data` phát dữ liệu. Nếu theme flash là vấn đề, mô hình hóa `Loading/Ready/Error` hoặc giữ splash/loading cho đến lần phát hợp lệ, **không kết luận** migration đã thất bại vì UI ban đầu nhìn thấy mặc định.

## 12. Không được tiếp tục dual-write giữa SharedPreferences và DataStore

Một anti-pattern sau nâng cấp:

```kotlin
// Không khuyến khích: hai nguồn dữ liệu có thể lệch.
legacyPrefs.edit().putBoolean("dark_mode", true).apply()
settingsRepository.setThemeMode(ThemeMode.LIGHT)
```

Khi luồng cũ ghi giá trị tối còn luồng mới ghi sáng, ứng dụng có thể đọc không nhất quán. Tệ hơn, nếu migration bị thử lại với điều kiện sai, giá trị cũ có thể ghi đè ý định mới.

**Chiến lược chuyển đổi an toàn:**

1. Xác định toàn bộ nơi ứng dụng **đọc/ghi** các khóa cũ.
2. Đưa UI và nghiệp vụ sang một `SettingsRepository` mới.
3. Đăng ký migration tại **singleton DataStore**.
4. Bảo đảm mọi tính năng phiên bản mới ghi **chỉ vào DataStore**.
5. Sau kiểm thử, loại bỏ writer cũ; không xóa SharedPreferences bằng tay trước khi migration thành công.
6. Với cơ chế rollback/downgrade, xác định rõ một APK cũ có thể không đọc lại thiết lập đã migrate; không tự giả định chạy ngược được.

**Đặc biệt:** `SharedPreferencesMigration` mặc định có thể dọn khóa nguồn sau khi chuyển thành công. Vì vậy chiến lược “giữ hai nơi đồng bộ vô thời hạn” không chỉ dư thừa mà còn xung đột với cơ chế migration.

## 13. Idempotency, lỗi giữa chừng và giới hạn của cơ chế migration

DataStore có thể chạy một hoặc nhiều migration trước khi cho truy cập dữ liệu. Mã migration nên luôn thỏa:

- **Không làm việc ngoài phạm vi biến đổi dữ liệu**: không gửi HTTP, không phát thông báo, không tăng counter analytics, không tạo WorkRequest.
- **Chạy lại không phá dữ liệu**: nếu khóa mới đã có, không ghi đè; nếu khóa cũ vắng mặt, giữ nguyên.
- **Không có phụ thuộc ngầm vào UI**: việc migration chạy trước/đúng lúc Activity hiện không phải điểm gọi do màn hình sở hữu.
- **Không đọc dữ liệu từ file ngẫu nhiên tại mỗi lần chạy** nếu dữ liệu đó có thể đổi và khiến kết quả không xác định.
- **Để thư viện quản lý cleanup** đối với SharedPreferencesMigration; cleanup tùy chỉnh phải an toàn nếu gọi lại.

```mermaid
flowchart TD
    A["DataStore bắt đầu initialization"] --> B["SharedPreferencesMigration"]
    B --> C["LegacyThemeKeyMigration"]
    C --> D{"Chuyển đổi và lưu thành công?"}
    D -->|Có| E["Dữ liệu mới sẵn sàng"]
    E --> F["Cleanup nguồn theo cơ chế migration"]
    D -->|Không| G["Đọc/ghi báo lỗi, chưa công bố dữ liệu migrate như thành công"]
    G --> H["Lần thử sau có thể chạy migration lại"]
```

**Không nói quá về nguyên tử:** DataStore quản lý lưu dữ liệu mới theo cơ chế của nó và migration được áp dụng trước truy cập, nhưng hệ thống không biến mọi thao tác tại SharedPreferences, file ngoài, Room và DataStore thành **một transaction phân tán**. Không xây rollback logic bằng cách xóa file cũ ngay đầu migration.

### Nếu có IOException hoặc lỗi chuyển đổi?

Một số ví dụ DataStore bắt `IOException` rồi phát `emptyPreferences()` để UI tiếp tục hoạt động. Với màn cài đặt, điều này **có thể che việc migration/read chưa thành công** và làm người dùng nghĩ thiết lập đã reset. Hãy định nghĩa rõ khi nào fallback tạm thời phù hợp, khi nào phải hiển thị Error/retry và ghi nhận lỗi không chứa dữ liệu nhạy cảm.

**Đừng bắt mọi `Exception` rồi biến thành default** — lỗi schema/logic hoặc cancellation phải được nhận diện đúng. `CancellationException` không phải lỗi lưu thiết lập.

## 14. Đổi tên file không phải đổi tên key

Trong ví dụ có hai loại tên:

```text
SharedPreferences cũ:
  file name = legacy_settings
  dark_mode:Boolean
  notifications_enabled:Boolean
  font_scale_percent:Int

Preferences DataStore mới:
  name = app_settings
  theme_mode:String
  notifications_enabled:Boolean
  font_scale_percent:Int
```

`legacy_settings` là **tên tệp SharedPreferences** trong API `getSharedPreferences`. `app_settings` là **tên DataStore**, dùng cho file DataStore do delegate quản lý. `dark_mode`/`theme_mode` là **tên khóa trong nội dung**.

Nếu gọi `SharedPreferencesMigration(context, "app_settings")` theo tên đích thay vì tên nguồn, migration có thể nhìn vào một SharedPreferences không có khóa cần chuyển, dẫn tới thiếu dữ liệu. Khi có ứng dụng lâu năm, phải xác minh nguồn cũ là file do `getSharedPreferences("...")`, `PreferenceManager.getDefaultSharedPreferences` hay một cơ chế khác: chúng **không nhất thiết cùng tên**.

Không đổi tên tệp SharedPreferences cũ trên đĩa bằng file API để “giả lập migration”. DataStore có định dạng lưu trữ khác; cần dùng migration thích hợp.

## 15. Các trường hợp dữ liệu cũ khó: thiếu key, sai type, dữ liệu ngoài dải

Bảng kiểm thử đầu vào:

| Dữ liệu cũ | Kết quả mong đợi |
|---|---|
| `dark_mode=true` | `theme_mode="dark"`. |
| `dark_mode=false` | `theme_mode="light"`, không phải system. |
| Thiếu `dark_mode` | Không tạo theme mới, repository hiển thị `system`. |
| `notifications_enabled=false` | Giữ false. |
| Thiếu `notifications_enabled` | Repository dùng default true của sản phẩm. |
| `font_scale_percent=130` | Giữ số 130. |
| `font_scale_percent=300` | Bản demo hiển thị 200 sau clamp; giá trị lưu gốc có thể vẫn là 300 nếu không có migration sửa. |
| DataStore đã có `theme_mode="system"`, nguồn cũ `dark_mode=true` | Giữ `system`; xóa old key sau bước chuyển. |
| Source chỉ có các khóa khác | Không chuyển các khóa không nằm trong `keysToMigrate`. |
| Migration bị lỗi giữa chừng | Truy cập báo lỗi phù hợp; không khẳng định dữ liệu đã chuyển thành công. |

### Sai kiểu không nên được che bằng ép kiểu

Nếu phiên bản cũ từng lưu `font_scale_percent` bằng String `"130"` nhưng phiên bản mới đọc nó như Int, migration tiêu chuẩn sao chép **kiểu cũ**, không tự giải thích ý nghĩa. Khi dùng `intPreferencesKey("font_scale_percent")`, một giá trị gốc sai kiểu có thể gây lỗi đọc hoặc phá hợp đồng.

Có hai lựa chọn rõ ràng:

1. Chuẩn hóa dữ liệu **trong migration chuyên biệt** (đọc chuỗi, parse có kiểm soát, ghi sang key mới kiểu Int, xử lý chuỗi sai).
2. Đặt **key mới có tên khác** như `font_scale_percent_v2` và chuyển sang kiểu mới, tránh cùng tên với hai kiểu.

Không đoán rằng `SharedPreferencesMigration` sẽ tự chuyển mọi String hợp lệ thành Int. Đặc biệt, đừng dùng `toInt()` không kiểm tra lỗi cho dữ liệu cũ không đáng tin.

## 16. Vì sao nên tách quá trình tạo DataStore khỏi repository?

Repository chỉ cần interface `DataStore<Preferences>`:

```kotlin
class SettingsRepository(
    private val dataStore: DataStore<Preferences>
) {
    // map dataStore.data -> Flow<AppSettings>
    // các setter gọi dataStore.edit { ... }
}
```

Nhờ vậy, test có thể dựng DataStore với:

- Một **file dữ liệu riêng** cho mỗi test.
- Một `CoroutineScope` được quản lý bởi test.
- Một danh sách migration có tên SharedPreferences nguồn riêng.
- Dữ liệu legacy được seed trước khi DataStore được đọc lần đầu.

Production dùng delegate `Context.settingsDataStore`, còn instrumentation test dùng `PreferenceDataStoreFactory.create` trỏ vào file test, **không chạm file cấu hình thật của người dùng**.

Không tạo factory mỗi lần bấm nút hay mỗi lần composable recompose. Đó là lỗi vòng đời và có thể sinh nhiều DataStore cùng đọc một file.

## 17. Kiểm thử migration thật trên thiết bị bằng DataStore file riêng

Ví dụ instrumentation test với AndroidX Test + JUnit. Test dùng **một SharedPreferences tên ngẫu nhiên** và **một file Preferences DataStore riêng**, tránh va chạm với các test khác.

```kotlin
import android.content.Context
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.runBlocking
import kotlinx.coroutines.withTimeout
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertTrue
import org.junit.Test
import org.junit.runner.RunWith
import java.io.File
import java.util.UUID

@RunWith(AndroidJUnit4::class)
class SettingsMigrationTest {

    @Test
    fun migratesLegacyPreferencesAndRenamesTheme() = runBlocking {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val legacyName = "old_test_" + UUID.randomUUID()
        val legacy = context.getSharedPreferences(
            legacyName, Context.MODE_PRIVATE
        )

        // Ghi dữ liệu cũ thực sự trước khi tạo/đọc DataStore.
        assertTrue(
            legacy.edit()
                .putBoolean("dark_mode", true)
                .putBoolean("notifications_enabled", false)
                .putInt("font_scale_percent", 130)
                .commit()
        )

        val testFile = File(
            context.cacheDir,
            "settings_test_" + UUID.randomUUID() +
                ".preferences_pb"
        )
        val scope = CoroutineScope(
            SupervisorJob() + Dispatchers.IO
        )

        val store = PreferenceDataStoreFactory.create(
            migrations = createSettingsMigrations(
                context, legacyName
            ),
            scope = scope,
            produceFile = { testFile }
        )

        try {
            // Lần collect đầu tiên kích hoạt initialization/migration.
            val preferences = withTimeout(5_000) {
                store.data.first()
            }

            assertEquals(
                "dark",
                preferences[SettingsKeys.THEME_MODE]
            )
            assertEquals(
                false,
                preferences[SettingsKeys.NOTIFICATIONS]
            )
            assertEquals(
                130,
                preferences[SettingsKeys.FONT_SCALE_PERCENT]
            )
            assertNull(
                preferences[SettingsKeys.OLD_DARK_MODE]
            )
        } finally {
            scope.cancel()
        }
    }
}
```

### Điều test này chứng minh

- Nguồn thật sự có keys legacy trước lần đọc DataStore.
- `SharedPreferencesMigration` chép các key cùng tên/kiểu.
- `LegacyThemeKeyMigration` biến Boolean thành String và loại key cũ.
- DataStore phát kết quả đúng sau migration.
- `false`, `130` không bị biến thành giá trị default.
- File test mang phần mở rộng `.preferences_pb`, đúng yêu cầu của `PreferenceDataStoreFactory`.

### Điều test này chưa chứng minh

- Không kiểm tra đồng thời nhiều process trên một DataStore.
- Không kiểm tra mọi ca crash đúng lúc filesystem ghi dữ liệu.
- Không chứng minh màn Compose đã dùng đúng repository.
- Không chứng minh việc xóa SharedPreferences cũ luôn diễn ra cùng thời điểm cụ thể; muốn kiểm tra cleanup phải tuân theo semantics của migration và chuẩn bị dữ liệu test phù hợp.
- Không kiểm tra rollback APK cũ.
- Không xác nhận hiệu năng trên thiết bị cấu hình thấp.

**Lưu ý scope:** test dùng `Dispatchers.IO` và `runBlocking` để đợi lần đọc; cleanup gọi `scope.cancel()`. Nếu tạo instance thứ hai trỏ **cùng file**, phải bảo đảm instance cũ không còn hoạt động. Tốt hơn, mỗi test dùng file khác nhau thay vì tái sử dụng một file đang được DataStore khác giữ.

## 18. Kiểm thử logic rename theo hàm migration thuần

Ngoài test tích hợp, có thể kiểm thử riêng logic đổi khóa bằng `emptyPreferences().toMutablePreferences()`, không cần Android Context hoặc database.

```kotlin
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.preferences.core.toMutablePreferences
import kotlinx.coroutines.runBlocking
import org.junit.Assert.assertEquals
import org.junit.Assert.assertNull
import org.junit.Assert.assertFalse
import org.junit.Test

class LegacyThemeKeyMigrationUnitTest {

    private val migration = LegacyThemeKeyMigration()

    @Test
    fun explicitFalseBecomesLight() = runBlocking {
        val original = emptyPreferences()
            .toMutablePreferences()
            .apply {
                this[SettingsKeys.OLD_DARK_MODE] = false
            }

        assertEquals(true, migration.shouldMigrate(original))

        val migrated = migration.migrate(original)
        assertEquals(
            "light",
            migrated[SettingsKeys.THEME_MODE]
        )
        assertNull(migrated[SettingsKeys.OLD_DARK_MODE])
    }

    @Test
    fun existingDestinationValueWins() = runBlocking {
        val original = emptyPreferences()
            .toMutablePreferences()
            .apply {
                this[SettingsKeys.OLD_DARK_MODE] = true
                this[SettingsKeys.THEME_MODE] = "system"
            }

        val migrated = migration.migrate(original)

        assertEquals(
            "system",
            migrated[SettingsKeys.THEME_MODE]
        )
        assertNull(migrated[SettingsKeys.OLD_DARK_MODE])
        assertFalse(migration.shouldMigrate(migrated))
    }
}
```

Các assertion trả lời hai yêu cầu khó nhất: **false là dữ liệu có thật** và **giá trị mới không bị ghi đè bởi old key**.

Thêm test **không có dark_mode**:

```kotlin
@Test
fun absentLegacyKeyDoesNotCreateTheme() = runBlocking {
    val empty = emptyPreferences()
    assertFalse(migration.shouldMigrate(empty))

    val result = migration.migrate(empty)
    assertNull(result[SettingsKeys.THEME_MODE])
    assertEquals(ThemeMode.SYSTEM,
        ThemeMode.fromStorage(result[SettingsKeys.THEME_MODE]))
}
```

Đoạn test thứ ba minh họa cách thêm vào cùng class có trường `migration`, không phải test file độc lập đã có đủ imports; muốn compile cần ghép với class và imports của test trước.

## 19. Test matrix cho dữ liệu cũ, migration chạy lại và nâng cấp thật

| Ca | Setup | Kỳ vọng |
|---|---|---|
| Boolean true | Source có `dark_mode=true`. | Theme mới là dark. |
| Boolean false | Source có `dark_mode=false`. | Theme mới là light. |
| Thiếu dark mode | Source không có khóa. | Repository default system. |
| Notifications false | Source false. | DataStore vẫn false. |
| Font 130 | Source Int=130. | DataStore Int=130. |
| Font 300 | Source Int=300. | UI clamp 200 theo policy, không crash. |
| Destination theme đã có | Target có theme=system, source dark=true. | Giá trị system được giữ. |
| Re-run custom migration | Old key đã bị xóa. | Không thay đổi dữ liệu. |
| Các khóa ngoài phạm vi | Legacy có `recent_note_id`, nhưng không nằm trong `keysToMigrate`. | Không xuất hiện trong DataStore. |
| Thêm writer mới | User đổi theme sau migration. | Repository `edit` cập nhật và Flow phát giá trị mới. |
| Migration lỗi | Mô phỏng lỗi đọc/migrate. | App phân biệt Error với default; không báo đã migrate thành công. |
| Reopen sau process death | Dùng DataStore mới đúng chính sách owner/file, không có instance xung đột. | Đọc được thiết lập đã lưu, không dựa vào ViewModel cũ. |
| Upgrade trên dữ liệu người dùng | Chạy instrumentation/end-to-end với app cũ → mới trong môi trường thử nghiệm. | Không reset theme, không mất thông báo/cỡ chữ. |

**Test double-run cần nghĩ đúng:** DataStore không cung cấp một nút “migrate lại” cho cùng file ở mọi tình huống, vì sau thành công nguồn có thể đã bị dọn. Test logic pure là cách kiểm tra tính idempotent của transformer. Test tích hợp cần tệp riêng, kiểm soát trạng thái và không tạo hai instance cùng lúc.

## 20. Một migration nhiều giai đoạn và khả năng rollback

Ứng dụng đã phát hành cho nhiều người dùng không nên chuyển toàn bộ preference bằng một thay đổi khó kiểm soát.

Gợi ý rollout:

1. **Trước khi viết:** lập inventory tên file SharedPreferences, tên key, kiểu và nơi đọc/ghi trong code.
2. **Định nghĩa contract mới:** keys DataStore, default, mapping và các giá trị sai kiểu cần sửa.
3. **Thêm test migration:** true/false, thiếu key, preexisting target, lỗi, lặp lại.
4. **Bật production DataStore singleton và migration:** các màn mới chỉ dùng repository mới.
5. **Chuyển writer cuối cùng khỏi SharedPreferences:** không giữ logic cũ trong background service/notification receiver.
6. **Theo dõi lỗi phiên bản nâng cấp:** tỷ lệ lỗi migration, vấn đề theme mặc định, lỗi parse; không log giá trị nhạy cảm.
7. **Loại bỏ code phụ thuộc SharedPreferences cũ khi ổn định**, bảo đảm các phiên bản được hỗ trợ có đường nâng cấp phù hợp.

**Downgrade không được bảo đảm:** khi app mới đã chuyển và cleanup dữ liệu nguồn, cài lại một phiên bản cũ đọc `SharedPreferences` có thể thấy default. Đây là vấn đề tương thích sản phẩm, không phải bug của `DataStore`. Nếu tổ chức yêu cầu rollback APK thực sự, phải thiết kế chính sách riêng với giới hạn bảo mật, thay vì mặc định “migrate ngược được”.

## 21. Lưu URI tệp và các thiết lập đường dẫn: DataStore không thay quyền truy cập

Chương mang tên *DataStore và tệp* vì app có thể lưu lựa chọn về export/import, ví dụ “thư mục xuất bản sao lưu gần nhất”.

Nếu người dùng chọn thư mục qua Storage Access Framework:

- `Uri` có thể được biểu diễn thành String để ghi trong DataStore như **một thiết lập đường dẫn logic**.
- **Lưu chuỗi URI không tự cấp quyền đọc/ghi**. Với intent/flags phù hợp, cần gọi `takePersistableUriPermission` khi provider cho phép persist grant và kiểm tra lại quyền sau khi restore.
- Quyền có thể bị thu hồi hoặc tài liệu có thể bị di chuyển/xóa; luôn xử lý `SecurityException` hoặc trường hợp URI không còn truy cập được.
- Đọc/ghi nội dung tệp bằng `ContentResolver.openInputStream/openOutputStream`; không tự xem URI `content://...` như một `File` path.
- Với file đính kèm lớn, tránh đưa bytes vào một preferences key. Dùng file/Room metadata phù hợp.

Ví dụ lưu chuỗi URI vào DataStore:

```kotlin
import androidx.datastore.preferences.core.stringPreferencesKey

val EXPORT_TREE_URI =
    stringPreferencesKey("export_tree_uri")

suspend fun setExportTreeUri(
    dataStore: DataStore<Preferences>,
    uri: Uri
) {
    dataStore.edit { preferences ->
        preferences[EXPORT_TREE_URI] = uri.toString()
    }
}
```

Cần import `android.net.Uri` và `androidx.datastore.preferences.core.edit` tương ứng. Đoạn code chỉ lưu **chuỗi URI**, không minh họa xin/persist quyền vì phần đó phụ thuộc kết quả SAF Intent và yêu cầu cụ thể của màn hình.

**Không migrate một đường dẫn file cũ bằng cách chỉ đổi chuỗi** nếu trên Android mới đường dẫn đó không còn truy cập được do scoped storage hoặc provider khác. Cần chiến lược user chọn lại vị trí nếu cần.

## 22. Hiệu năng, vòng đời và nguyên tắc tránh lỗi

Khi chuyển từ SharedPreferences sang DataStore, ta không chỉ đổi API mà còn đổi cách tư duy về I/O:

- `dataStore.data` là Flow; ViewModel hoặc repository có thể biến thành `StateFlow` để Compose dùng.
- `edit` là suspend, không gọi trong body composable; dùng event → ViewModel → repository.
- Không đọc `dataStore.data.first()` bằng `runBlocking` trên main thread để quyết định theme, vì có thể chặn giao diện (đặc biệt khi migration đang chạy).
- Không tạo một DataStore mới mỗi lần người dùng mở màn cài đặt.
- Không ghi Preference mỗi lần Compose recomposition; chỉ ghi khi người dùng thực sự đổi giá trị.
- Tách thiết lập nhỏ khỏi nội dung ghi chú Room; một file DataStore không thay thế database.
- Nếu dữ liệu cần bảo vệ đặc biệt (token, khóa mã hóa, thông tin nhạy cảm), **không mặc định Preferences DataStore là kho lưu trữ mã hóa**. Cần giải pháp bảo mật chuyên biệt và chính sách key management phù hợp.
- Không xóa file SharedPreferences thủ công trước khi migration báo thành công.
- Nếu app đa tiến trình, cần cấu hình datastore phù hợp chứ không tự chia sẻ một single-process instance trên nhiều process.

### Quan sát chất lượng sau phát hành

Có thể đo (không ghi dữ liệu người dùng):

| Tín hiệu | Mục đích |
|---|---|
| Số lỗi migration theo phiên bản APK và loại lỗi. | Phát hiện data cũ bất thường hoặc cấu hình sai. |
| Thời gian truy cập settings đầu tiên. | Nhận biết chậm khi khởi động do init/migrate. |
| Tỷ lệ fallback/default bất thường sau nâng cấp. | Phát hiện missing source file hoặc sai key. |
| Số lỗi edit/read sau migration. | Theo dõi độ bền và I/O. |
| Số nguồn vẫn ghi vào SharedPreferences cũ. | Đảm bảo đã bỏ dual-write. |

Log nên chứa **tên nhóm lỗi hoặc loại key** thay vì giá trị cài đặt nhạy cảm, token hay URI tệp cụ thể.

## 23. Các lỗi phổ biến và cách sửa

| Dấu hiệu | Nguyên nhân | Cách sửa |
|---|---|---|
| Nâng cấp xong theme reset | Migration trỏ nhầm **tên file** nguồn. | Xác minh `SharedPreferences` name cũ, không dùng tên DataStore làm source. |
| Người chọn Light bị reset về System | Bỏ qua Boolean false khi kiểm tra `== true`. | Dùng `!= null` để phân biệt vắng key với false. |
| Thông báo tự bật lại | Đánh giá false như không có giá trị. | Chỉ dùng default khi key null; test explicit false. |
| App crash vì kiểu Int/String khác nhau | Khóa cũ đã từng lưu một kiểu khác. | Migration đổi key/parse tường minh; không ép kiểu mù. |
| Cài đặt nhấp nháy khi mở app | UI hiển thị `stateIn(initialValue)` trước khi Flow có dữ liệu. | State Loading/Ready cho cấu hình cần ổn định trước render. |
| Thay đổi mới bị dữ liệu cũ ghi đè | Dual-write hoặc custom migration không giữ destination. | Một repository DataStore và điều kiện “new wins”. |
| Test đụng dữ liệu thật | Test dùng production DataStore singleton cùng file. | Factory với file và legacy name riêng cho mỗi test. |
| IllegalStateException về nhiều DataStore | Có hơn một instance hoạt động trên một file. | Application singleton, scope/DI rõ; test file unique. |
| Test treo khi đọc `first()` | Coroutine scope/test dispatcher không được điều phối, hoặc migration lỗi. | Scope rõ, timeout và kiểm tra exception; tránh runBlocking Main trong app. |
| Lưu URI rồi không mở được file | Chỉ lưu String, không persist SAF permission. | Quản lý quyền, kiểm tra URI và xử lý thu hồi. |
| Chậm khởi động khi đọc theme | Blocking read DataStore/migration trên main. | Flow, giao diện Loading và tránh blocking. |
| Note mất sau khi đổi preferences | Dùng DataStore như database chứa note. | Room tiếp tục là nguồn lưu bản ghi. |
| Worker sync đọc sai setting | Worker/service còn dùng SharedPreferences cũ. | Chuyển mọi reader/writer sang SettingsRepository. |
| Downgrade app thấy default | Migration cleanup nguồn, app cũ không đọc DataStore. | Có chiến lược rollback/downgrade được thiết kế, không giả định tự động. |

## 24. Bài tập thực hành

### Bài 1 — Lập bảng mapping

SharedPreferences cũ có `dark_mode=true`, `notifications_enabled=false`, `font_scale_percent=125`. Hãy nêu cả ba giá trị trong DataStore mới sau migration và giải thích tại sao không được bỏ qua `false`.

### Bài 2 — Phân biệt file name và key name

Một lập trình viên dùng `SharedPreferencesMigration(context, "app_settings")` trong khi app cũ đã ghi file `legacy_settings`. Hãy chỉ ra lỗi và sửa constructor migration cho đúng.

### Bài 3 — Thiết kế trường hợp không có khóa

Người dùng chưa từng đổi theme ở app cũ; file không có `dark_mode`. Theme mới nên là gì theo contract của bài? Vì sao không thể dùng `getBoolean("dark_mode", false)` mà không kiểm tra sự tồn tại để phân biệt “người chọn light” với “chưa từng chọn”?

### Bài 4 — Bảo vệ lựa chọn mới

DataStore đã có `theme_mode="system"`; SharedPreferences còn `dark_mode=true`. Mã custom migration nên giữ giá trị nào? Vì sao cần xóa key cũ sau khi xử lý?

### Bài 5 — Thiết kế test migration độc lập

Hãy mô tả trình tự test: tạo SharedPreferences giả lập tên duy nhất, seed dữ liệu, tạo `PreferenceDataStoreFactory` với file `.preferences_pb` riêng, đọc `data.first()`, assert kết quả và đóng scope. Nếu test kế tiếp dùng cùng file khi instance cũ còn sống thì rủi ro gì?

### Bài 6 — Phân biệt lỗi đọc và giá trị mặc định

DataStore read bị `IOException` trong lúc khởi tạo. Nếu repository luôn phát `emptyPreferences()`, người dùng sẽ nhìn thấy gì? Khi nào fallback đó có thể chấp nhận, và khi nào nên hiển thị Loading/Error thay vì khẳng định migration thành công?

### Bài 7 — Migration sai kiểu

Một APK cũ ghi `font_scale_percent="125"` dưới dạng String, APK mới dùng `intPreferencesKey("font_scale_percent")`. Hãy đề xuất đổi sang khóa mới `font_scale_percent_v2`, parse an toàn và test dữ liệu `"abc"`.

### Bài 8 — Settings khác nội dung ghi chú

Chọn nơi lưu thích hợp cho: theme, tỷ lệ chữ, ghi chú có nội dung dài, trạng thái đồng bộ pending, URI thư mục xuất tài liệu và file PDF được xuất. Nêu quyền SAF cần bổ sung nếu lưu URI.

### Gợi ý tự đối chiếu

**Bài 1.** `theme_mode="dark"`, `notifications_enabled=false`, `font_scale_percent=125`. False là giá trị hợp lệ có mặt trong SharedPreferences, không phải thiếu khóa.

**Bài 2.** Tên `app_settings` là tên DataStore đích, không phải SharedPreferences nguồn. Migration cần `SharedPreferencesMigration(context, "legacy_settings", ...)`.

**Bài 3.** Dùng `system` khi không có khóa. `getBoolean(..., false)` trả cùng false cho hai trường hợp “không có key” và “người đã chọn false”; cần kiểm tra contains hoặc để `SharedPreferencesMigration` giữ semantics presence, rồi kiểm tra old key `!= null`.

**Bài 4.** Giữ `"system"` vì đó là lựa chọn đã có ở DataStore. Xóa `dark_mode` để không còn dư key legacy và tránh xử lý lại không cần thiết.

**Bài 5.** Mỗi test có legacy name/file mới. Tạo file trước hay sau không quan trọng bằng việc **seed nguồn trước lần data access**, migration gắn khi tạo DataStore, và không có hai instance cùng file tại một thời điểm.

**Bài 6.** Phát emptyPreferences sẽ khiến UI thấy defaults (system/true/100) dù dữ liệu thật chưa đọc được. Nếu sản phẩm cho phép hiển thị default tạm thời phải đánh dấu rõ trạng thái; nếu settings quan trọng, phát Error/retry và theo dõi sự cố thay vì hiển thị như đã migrate.

**Bài 7.** Đọc nguồn String an toàn, `toIntOrNull()` rồi kiểm tra phạm vi; ghi sang key v2 Int. Với `"abc"` chọn policy default/cảnh báo mà không crash. Phải xử lý legacy type trong bước chuyển, không tự tin rằng đọc `intPreferencesKey` trên key kiểu String sẽ thành công.

**Bài 8.** Theme/tỷ lệ chữ/URI chọn gần đây: Preferences DataStore; note/pending sync: Room; PDF: file/SAF. Lưu URI String không cấp quyền, cần persist URI permission khi được SAF cho phép và xử lý khi quyền/tài liệu biến mất.

## 25. Checklist triển khai và kiểm thử

- [ ] Đã kiểm tra chính xác **file SharedPreferences cũ** và từng key/type trước migration.
- [ ] Có bảng mapping và default cho dữ liệu thiếu key, false, sai kiểu, ngoài phạm vi.
- [ ] Chọn Preferences DataStore cho settings nhỏ, giữ Room cho ghi chú và WorkManager cho đồng bộ nền.
- [ ] Production chỉ tạo một DataStore hoạt động cho một file.
- [ ] `SharedPreferencesMigration` được gắn qua `produceMigrations`, không tự gọi tùy ý từ Activity.
- [ ] Custom migration chạy **sau** migration copy key nếu cần đổi tên/kiểu.
- [ ] Biến đổi có tính idempotent và không làm side effect mạng/analytics/WorkManager.
- [ ] Old key bị loại trong DataStore mới; giá trị đã có ở đích không bị ghi đè.
- [ ] UI/worker/service dùng **một SettingsRepository**; không giữ dual-write.
- [ ] Repository đọc bằng Flow và ghi bằng `edit`, không chạy I/O blocking trên main.
- [ ] UI phân biệt giá trị initial/default với trạng thái đã đọc/migrate khi cần.
- [ ] Có test integration với file `.preferences_pb` riêng và SharedPreferences test name riêng.
- [ ] Có test explicit false, missing key, pre-existing target và migration chạy lại.
- [ ] Có test dữ liệu sai kiểu và policy cho giá trị ngoài dải.
- [ ] Test đóng scope/không có hai instance trỏ cùng file.
- [ ] Đã thử nâng cấp từ bản cũ trên emulator/thiết bị, kể cả force-stop/process death.
- [ ] Có chính sách rollback, theo dõi migration failures và hạn chế log dữ liệu cá nhân.
- [ ] Nếu lưu URI tệp, có xử lý quyền SAF và tình huống URI không còn truy cập được.

## 26. Tổng kết

**Di chuyển thiết lập cũ sang DataStore không chỉ là đổi `getBoolean` thành `dataStore.data`.** Một migration an toàn phải biết **tên file nguồn, tên và kiểu khóa cũ, ngữ nghĩa giá trị mặc định, quy tắc đổi key, dữ liệu đích đã tồn tại và khả năng chạy lại**. `SharedPreferencesMigration` xử lý chuyển khóa cơ bản; `DataMigration<Preferences>` giúp biến đổi cấu trúc/ý nghĩa có kiểm soát; repository biến Preferences thành mô hình ứng dụng và là nguồn đọc/ghi duy nhất cho UI mới.

Thiết kế có thể kiểm tra nghĩa là **mỗi test tự tạo nguồn legacy, file DataStore riêng và kiểm tra kết quả cùng những ca biên**, chứ không phụ thuộc file cài đặt của máy đang chạy. Với ứng dụng Kotlin và Jetpack Compose, việc tách DataStore khỏi ViewModel, Room, WorkManager và cơ chế tệp/SAF giúp nâng cấp an toàn, khôi phục cấu hình qua các lần mở app và bảo đảm lựa chọn người dùng không bị vô tình reset khi phát hành phiên bản mới.

### Tài liệu chính thức để đối chiếu API

- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore)
- [AndroidX — SharedPreferencesMigration](https://developer.android.com/reference/kotlin/androidx/datastore/preferences/package-summary)
- [AndroidX — PreferenceDataStoreFactory](https://developer.android.com/reference/kotlin/androidx/datastore/preferences/core/PreferenceDataStoreFactory)

