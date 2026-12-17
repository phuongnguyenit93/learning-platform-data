# Lưu tùy chọn giao diện bằng DataStore

## 1. Bài toán: người học muốn giao diện giữ nguyên sau khi mở lại ứng dụng

Bạn đang phát triển một **ứng dụng học Android** bằng **Kotlin và Jetpack Compose**. Người học vào màn **Cài đặt**, chọn **Giao diện tối**, bật tùy chọn **Ẩn bài đã hoàn thành**, rồi tăng **cỡ chữ khi đọc bài**. Sau đó, họ chuyển sang màn khác, xoay thiết bị, đưa ứng dụng xuống nền hoặc đóng hẳn ứng dụng. Lần mở sau, họ mong các lựa chọn đã lưu vẫn được áp dụng.

Nếu ứng dụng chỉ dùng biến `remember { mutableStateOf(...) }` trong một composable, tùy chọn có thể mất khi composition bị hủy. Nếu chỉ giữ trong ViewModel, giá trị không tự tồn tại qua **process death**. Nếu ghi mọi thay đổi vào Room, bạn có thể phải duy trì database entity/DAO chỉ cho ba cài đặt nhỏ, dù Room rất phù hợp cho **ghi chú, bài học, tiến độ và quan hệ dữ liệu**.

**Jetpack DataStore** giải quyết bài toán lưu trạng thái cấu hình nhỏ, không cần mô hình bảng quan hệ. Bài sẽ sử dụng **Preferences DataStore** để lưu các tùy chọn dưới dạng **cặp key–value có kiểu**, quan sát qua `Flow` và hiển thị qua **ViewModel + Jetpack Compose**.

Bài học **“Lưu tùy chọn giao diện bằng DataStore”** thuộc chương **DataStore và tệp** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Phạm vi học phần gồm xây dựng app Android bằng Kotlin/Jetpack Compose, tổ chức màn hình qua ViewModel và luồng dữ liệu, lưu dữ liệu nghiệp vụ bằng Room, đồng bộ khi mất mạng với WorkManager, kiểm thử trên thiết bị, đo hiệu năng và phát hành lên Google Play.

**Mục tiêu học tập**

Sau bài này, bạn có thể:

1. Giải thích tại sao Preferences DataStore phù hợp với **tùy chọn giao diện nhỏ** nhưng không thay Room hoặc công cụ quản lý tệp.
2. Bật dependency, tạo **một DataStore instance cho một file trong một process**, định nghĩa key rõ ràng và đọc mặc định an toàn.
3. Dùng `DataStore.data: Flow<Preferences>` chuyển thành mô hình `UiSettings` có kiểu, có validation.
4. Cập nhật từng key qua `DataStore.edit { ... }`, không ghi đè những tùy chọn khác.
5. Tổ chức **Repository → ViewModel/StateFlow → Compose**, không thực hiện I/O tùy tiện trong thân composable.
6. Xử lý lỗi đọc/ghi I/O, phân biệt loading, ready và error; không đánh đồng “giá trị mặc định” với “lỗi đọc”.
7. Lựa chọn nơi lưu hợp lý khi có Room, WorkManager, file lớn và dữ liệu nhạy cảm.
8. Migrate từ SharedPreferences, kiểm thử DataStore với coroutine test và lập kế hoạch thử nghiệm qua restart/process death.

> **Quy ước:** Ví dụ chọn ba tùy chọn: `themeMode ∈ {SYSTEM, LIGHT, DARK}`, `hideCompleted: Boolean` và `textScale: Float` trong khoảng 0,85–1,30. Các giá trị là quyết định sản phẩm minh họa, không phải giới hạn bắt buộc của Android. Với một ứng dụng thật cần dựa vào yêu cầu thiết kế, accessibility, locale và version dependency hiện hành.

## 2. Đặt đúng loại dữ liệu vào đúng nơi

Trước khi tạo repository, hãy phân loại dữ liệu theo thời gian sống, kích thước và cách truy vấn:

| Loại dữ liệu | Ví dụ | Nơi lưu thường phù hợp |
| --- | --- | --- |
| **Tùy chọn giao diện nhỏ** | Chế độ sáng/tối, ẩn mục đã hoàn thành, cỡ chữ đọc | **Preferences DataStore** |
| **Cấu hình nhỏ có schema rõ, nhiều trường phụ thuộc nhau** | Cấu trúc cài đặt có phiên bản, cần type safety ở mức schema | **Proto DataStore** nếu phù hợp |
| **Dữ liệu quan hệ, danh sách và truy vấn phức tạp** | Notes, lessons, bookmarks, progress, pending sync | **Room** |
| **Tệp lớn, binary, nội dung offline** | PDF tải xuống, ảnh gốc, gói tài liệu | **File storage** qua API Android phù hợp, lưu metadata/index ở nơi khác |
| **Trạng thái UI tạm** | Menu đang mở, vị trí scroll đang hiển thị | `remember`, `rememberSaveable` hoặc state holder theo yêu cầu |
| **State của màn cần survive configuration change** | Draft đang chỉnh, điều kiện tìm kiếm, loading | **ViewModel**; dùng saved state/persistence nếu cần sống qua process death |
| **Công việc nền cần sống ngoài màn hình** | Đồng bộ ghi chú khi có mạng | **WorkManager** cộng với dữ liệu pending bền vững |

DataStore là thành phần thuộc **data layer**. Nó không tự tạo màn hình Settings, không thay thế navigation, không tự đồng bộ sang máy chủ, và không nên dùng làm nơi lưu một danh sách hàng nghìn ghi chú cần lọc/sắp xếp/phân trang.

### Vì sao không dùng Room cho mọi tùy chọn?

Room hoàn toàn **có thể** lưu settings, đặc biệt nếu settings có quan hệ hoặc cần transaction cùng dữ liệu khác. Nhưng với ba key đơn giản, Preferences DataStore giúp giảm boilerplate của entity/DAO, cung cấp API bất đồng bộ và stream cập nhật. Chọn công cụ theo **kiểu dữ liệu và thao tác**, không theo quan điểm “một công nghệ cho toàn bộ app”.

### Preferences DataStore khác Proto DataStore thế nào?

- **Preferences DataStore:** các key được tạo bằng `booleanPreferencesKey`, `stringPreferencesKey`, `floatPreferencesKey`...; không cần tệp `.proto`. Nó có **type safety theo key khi truy cập**, nhưng không có schema tổng thể bắt buộc như protobuf.
- **Proto DataStore:** định nghĩa message trong schema Protocol Buffers, được sinh class có kiểu và quy tắc schema evolution; cập nhật bằng `updateData`. Phù hợp khi cấu trúc cài đặt lớn hoặc cần mô hình dữ liệu chặt hơn.
- **Cả hai:** thao tác đọc/ghi bất đồng bộ, dựa vào coroutine/Flow, có cơ chế ghi theo transaction; không thay thế database quan hệ.

Bài này chọn **Preferences** vì mục tiêu là *lưu tùy chọn giao diện*.

## 3. Kiến trúc một chiều: sự kiện xuống data layer, giá trị đã lưu đi lên UI

Sơ đồ luồng dữ liệu:

~~~mermaid
flowchart TD
    U["Người học chọn Giao diện tối"] --> C["Compose SettingsScreen: onClick"]
    C --> VM["SettingsViewModel.setThemeMode(DARK)"]
    VM --> R["UiSettingsRepository"]
    R --> E["DataStore.edit: chỉ key theme_mode"]
    E --> F["DataStore ghi bền vững"]
    F --> G["DataStore.data: Flow<Preferences>"]
    G --> M["Repository: map, validate -> UiSettings"]
    M --> S["ViewModel: StateFlow<SettingsUiState>"]
    S --> C
    S --> T["Theme shell: darkColorScheme()"]

    N["Người học bật Ẩn bài đã hoàn thành"] --> B["ViewModel.setHideCompleted(true)"]
    B --> R
~~~

Trong luồng trên:

- **Command path:** Compose callback → ViewModel → repository → `DataStore.edit`.
- **Observation path:** `DataStore.data` → repository map → ViewModel `StateFlow` → Compose collector.
- **Nguồn sự thật:** file DataStore giữ các cài đặt đã commit; Compose chỉ render snapshot hiện tại.
- **Không phải đường sync mạng:** thay đổi theme không cần Room hay WorkManager, trừ khi sản phẩm có yêu cầu đồng bộ preference giữa thiết bị và một hợp đồng server riêng.

### Điều gì xảy ra khi xoay hoặc mở lại ứng dụng?

~~~mermaid
sequenceDiagram
    actor U as Người học
    participant UI as Compose
    participant VM as SettingsViewModel
    participant Repo as SettingsRepository
    participant DS as Preferences DataStore

    U->>UI: Chọn DARK
    UI->>VM: setThemeMode(DARK)
    VM->>Repo: setThemeMode(DARK)
    Repo->>DS: edit { theme_mode = "DARK" }
    DS-->>Repo: Commit thành công
    DS-->>Repo: Flow emit Preferences mới
    Repo-->>VM: UiSettings(theme=DARK)
    VM-->>UI: StateFlow Ready(DARK)
    U->>UI: Xoay / đóng rồi mở lại
    UI->>VM: Collect StateFlow từ instance mới
    VM->>Repo: Quan sát settings
    Repo->>DS: data
    DS-->>UI: Giá trị persisted DARK qua Flow
~~~

Với process death, ViewModel/Composition cũ không sống lại nguyên object. **Giá trị đã ghi bền vững** được DataStore đọc lại khi instance ứng dụng mới khởi tạo.

**Chú ý:** một lần chạm nút không đồng nghĩa dữ liệu đã commit. `edit` là hàm `suspend` và có thể thất bại khi ghi. Nếu UI cần thông báo “Đã lưu”, chỉ phát sau khi hàm write thành công hoặc khi `Flow` phản ánh giá trị mới theo chính sách.

## 4. Cấu hình dependency và tạo đúng một DataStore instance

Trong module Android sở hữu settings, thêm **Preferences DataStore** bằng version catalog hoặc dependency đã được dự án quản lý:

~~~kotlin
// app/build.gradle.kts (trích đoạn).
dependencies {
    implementation(
        "androidx.datastore:datastore-preferences:<datastore-version>"
    )
    implementation(
        "androidx.lifecycle:lifecycle-viewmodel-ktx:<lifecycle-version>"
    )
    implementation(
        "androidx.lifecycle:lifecycle-runtime-compose:<lifecycle-version>"
    )
}
~~~

Các chuỗi `<datastore-version>` và `<lifecycle-version>` chỉ là **placeholder** để người học chọn version tương thích với project, không phải artifact build-ready. Các dự án dùng `libs.versions.toml` thường thay bằng alias `libs.androidx.datastore.preferences` và những alias Lifecycle tương ứng.

### 4.1. Khai báo delegate một lần ở top-level

~~~kotlin
// UiSettingsDataStore.kt
import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.preferencesDataStore

val Context.uiSettingsDataStore: DataStore<Preferences> by
    preferencesDataStore(name = "ui_settings")
~~~

Với Kotlin, khai báo delegate trên **một dòng** cũng thường gặp:

~~~kotlin
val Context.uiSettingsDataStore by preferencesDataStore(
    name = "ui_settings"
)
~~~

**Hai snippet trên là hai cách viết thay thế, không được đặt cùng trong một file/project.** Khi sử dụng cần chọn **một** khai báo top-level cho file `ui_settings`. Extension delegate này tạo DataStore được dùng lại trong process theo context phù hợp; không gọi factory tạo một DataStore mới mỗi lần màn hình được recomposition.

Nếu dự án có `Application`/dependency injection container, repository nên được cung cấp ở **data layer** bằng `applicationContext.uiSettingsDataStore`. Không cho một composable trực tiếp tạo DataStore hay giữ Context Activity trong singleton.

### 4.2. Quy tắc một file — một active DataStore owner

Với **SingleProcessDataStore** được tạo theo cách thông thường, không nên tạo **nhiều DataStore instance đang hoạt động** trỏ tới **cùng một file** trong cùng process. Đó là điều kiện sử dụng quan trọng của DataStore và có thể gây lỗi khi đọc/ghi.

**Không viết:**

~~~kotlin
// CỐ TÌNH SAI: có thể tạo instance mới nhiều lần cho cùng file.
fun newSettingsStore(context: Context) =
    PreferenceDataStoreFactory.create(
        produceFile = { context.dataStoreFile("ui_settings.preferences_pb") }
    )
~~~

Nếu muốn dùng `PreferenceDataStoreFactory` cho dependency injection/test, phải bảo đảm **đúng một owner** cho file trong phạm vi được hỗ trợ; đồng thời chọn đúng variant phù hợp khi nhiều process truy cập.

**Multi-process:** Nếu một app thực sự có nhiều Android process cùng cần đọc/ghi một file, xem xét `MultiProcessDataStoreFactory` và quy tắc của phiên bản DataStore tương ứng. **Không trộn SingleProcessDataStore và MultiProcessDataStore trên cùng file** và không tự nghĩ rằng một mutex Kotlin chỉ trong một process có thể đồng bộ nhiều process.

### 4.3. Không trực tiếp chỉnh file bên dưới DataStore

Bạn không cần và không nên dùng `FileOutputStream` viết vào file nội bộ của Preferences DataStore. DataStore sở hữu định dạng, serializing và cập nhật file. Truy cập bằng **`data` và `edit`**, không đọc/ghi trực tiếp binary file hoặc xóa file trong lúc DataStore đang hoạt động.

## 5. Thiết kế key và mô hình Settings có kiểu

Trong bài, lưu ba giá trị:

| Key lưu trong Preferences | Kiểu | Default | Ý nghĩa |
| --- | --- | --- | --- |
| `theme_mode` | `String` | `SYSTEM` | Theo hệ thống, sáng hoặc tối |
| `hide_completed` | `Boolean` | `false` | Có lọc các bài đã học khỏi danh sách không |
| `reading_text_scale` | `Float` | `1.0f` | Hệ số cỡ chữ trong màn đọc bài |

### 5.1. Model cho phần còn lại của ứng dụng

~~~kotlin
enum class ThemeMode {
    SYSTEM,
    LIGHT,
    DARK
}

data class UiSettings(
    val themeMode: ThemeMode = ThemeMode.SYSTEM,
    val hideCompleted: Boolean = false,
    val textScale: Float = 1.0f
)
~~~

Một `UiSettings` là **snapshot bất biến** cho UI. UI không cần nhớ chuỗi key từ `DataStore`; repository sẽ chuyển từ `Preferences` sang model này.

### 5.2. Key chỉ nằm trong tầng dữ liệu

~~~kotlin
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.floatPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey

private object UiSettingsKeys {
    val THEME_MODE = stringPreferencesKey("theme_mode")
    val HIDE_COMPLETED = booleanPreferencesKey("hide_completed")
    val TEXT_SCALE = floatPreferencesKey("reading_text_scale")
}
~~~

Không tự tạo chuỗi `"theme_mode"` ở năm màn hình khác nhau. Một nơi sở hữu tên key giúp tránh lỗi chính tả, giảm sự phụ thuộc vào định dạng lưu trữ và hỗ trợ migration sau này.

### 5.3. Quy tắc đọc giá trị lạ

Preferences không có schema tổng thể bắt buộc. Ví dụ code phiên bản mới bỏ một enum cũ, dữ liệu import từ bản backup có một giá trị ngoài dự kiến, hoặc thiết bị được nâng cấp từ app release trước. Repository phải xác định fallback **có chủ đích**, không crash từ `enumValueOf`:

~~~kotlin
private fun parseThemeMode(raw: String?): ThemeMode =
    ThemeMode.values()
        .firstOrNull { it.name == raw }
        ?: ThemeMode.SYSTEM

private fun parseTextScale(raw: Float?): Float =
    raw
        ?.takeIf { it.isFinite() && it in 0.85f..1.30f }
        ?: 1.0f
~~~

Một giá trị `theme_mode="MAGIC"` được render bằng mode SYSTEM; `reading_text_scale=NaN` hoặc ngoài khoảng được dùng fallback 1.0. Việc **chấp nhận fallback khi giá trị không hợp lệ** khác với **nuốt mọi lỗi đọc file**. Hai tình huống phải được thiết kế riêng.

### Schema/keys cần ổn định

Nếu đã phát hành key `hide_completed` rồi đổi thành `hideCompleted` mà không migration, DataStore sẽ coi key mới **không có giá trị**, trong khi key cũ vẫn tồn tại. Màn hình có thể trở về mặc định dù người dùng chưa thay đổi tùy chọn. Thay tên/kiểu key vì thế là một dạng **thay đổi dữ liệu cần migration**, dù không có SQL database schema.

## 6. Repository: đọc Flow và viết bằng edit nguyên tử

Dùng một interface diễn đạt **ý định nghiệp vụ**:

~~~kotlin
import kotlinx.coroutines.flow.Flow

interface UiSettingsRepository {
    val settings: Flow<UiSettings>

    suspend fun setThemeMode(themeMode: ThemeMode)
    suspend fun setHideCompleted(hidden: Boolean)
    suspend fun setTextScale(scale: Float)

    suspend fun resetInterfaceOptions()
}
~~~

Giao diện trên không tiết lộ `Preferences` hay tên key ra ViewModel. Sau này nếu nhóm chuyển sang Proto DataStore, UI ít bị ảnh hưởng.

### 6.1. Cài đặt bằng Preferences DataStore

~~~kotlin
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class DataStoreUiSettingsRepository(
    private val dataStore: DataStore<Preferences>
) : UiSettingsRepository {

    override val settings: Flow<UiSettings> =
        dataStore.data.map { prefs ->
            UiSettings(
                themeMode = parseThemeMode(
                    prefs[UiSettingsKeys.THEME_MODE]
                ),
                hideCompleted =
                    prefs[UiSettingsKeys.HIDE_COMPLETED] ?: false,
                textScale = parseTextScale(
                    prefs[UiSettingsKeys.TEXT_SCALE]
                )
            )
        }

    override suspend fun setThemeMode(
        themeMode: ThemeMode
    ) {
        dataStore.edit { prefs ->
            prefs[UiSettingsKeys.THEME_MODE] = themeMode.name
        }
    }

    override suspend fun setHideCompleted(
        hidden: Boolean
    ) {
        dataStore.edit { prefs ->
            prefs[UiSettingsKeys.HIDE_COMPLETED] = hidden
        }
    }

    override suspend fun setTextScale(
        scale: Float
    ) {
        require(scale.isFinite()) {
            "textScale phải là số hữu hạn"
        }

        val normalized = scale.coerceIn(0.85f, 1.30f)

        dataStore.edit { prefs ->
            prefs[UiSettingsKeys.TEXT_SCALE] = normalized
        }
    }

    override suspend fun resetInterfaceOptions() {
        dataStore.edit { prefs ->
            prefs.remove(UiSettingsKeys.THEME_MODE)
            prefs.remove(UiSettingsKeys.HIDE_COMPLETED)
            prefs.remove(UiSettingsKeys.TEXT_SCALE)
        }
    }
}
~~~

Đoạn code sử dụng helper `parseThemeMode`, `parseTextScale` và `UiSettingsKeys` đã định nghĩa ở mục 5.

**Những điều cần hiểu trong code:**

1. `dataStore.data` là nguồn `Flow<Preferences>` được phát sau khi có dữ liệu và mỗi khi dữ liệu lưu thay đổi.
2. `map` biến dữ liệu lưu trữ thành `UiSettings`, giúp tầng UI không phải parse chuỗi hoặc biết key.
3. Mỗi `edit` chỉ sửa **key của sự kiện**; những preference khác không bị dựng lại từ snapshot cũ.
4. `edit` là một transaction cập nhật dữ liệu với semantics tuần tự của DataStore; khi hàm trả thành công, thay đổi đã được DataStore lưu theo hợp đồng API.
5. `resetInterfaceOptions` chỉ xóa **ba key do tính năng sở hữu**, không gọi `prefs.clear()` rồi vô tình xóa những preference khác có chung file.
6. `require(scale.isFinite())` chặn NaN/Infinity trước khi chuẩn hóa. `coerceIn` không được dùng một mình như bộ lọc dữ liệu đầu vào không hợp lệ.

**Đây không phải một ví dụ “lưu bất kỳ object Kotlin nào vào Preferences”.** Chỉ những kiểu preference được hỗ trợ có key tương ứng; dữ liệu cấu trúc phức tạp cần thiết kế format, Proto DataStore hoặc Room.

### 6.2. Vì sao sửa một key không làm mất key khác?

Giả sử settings hiện tại:

~~~text
theme_mode = "SYSTEM"
hide_completed = true
reading_text_scale = 1.0
~~~

Người học đổi theme sang DARK; đồng thời một màn khác tăng text scale. Mỗi thao tác gọi một `edit` chỉ thay đổi key của mình:

~~~text
edit A: theme_mode = "DARK"
edit B: reading_text_scale = 1.2

Kết quả hợp lệ:
theme_mode = "DARK"
hide_completed = true
reading_text_scale = 1.2
~~~

DataStore chạy các transaction update tuần tự và mỗi callback `edit` nhận trạng thái hiện hành của store. Tránh cách **đọc snapshot cũ, tạo toàn bộ map mới, rồi tự ghi thay** khi chỉ muốn thay một cài đặt: điều đó tạo rủi ro stale overwrite tương tự bài toán trong Room.

**Giới hạn:** Nếu hai thao tác **cùng sửa theme** theo hai giá trị khác nhau, kết quả cuối phụ thuộc thứ tự transaction được xử lý. `edit` không tự biết ý định người dùng nào “mới hơn” theo thời gian nhấn. Với yêu cầu tương tác nhanh/đảo nhiều lần, cân nhắc serialization sự kiện từ UI, state hiển thị thao tác đang lưu hoặc chính sách last-intent-wins rõ ràng.

### 6.3. Một edit cho nhóm tùy chọn phải đổi cùng nhau

Nếu sản phẩm có một nút **Khôi phục giao diện mặc định**, ba key cần reset trong **cùng một transaction** như `resetInterfaceOptions`. Không cần gọi `setThemeMode`, `setHideCompleted` và `setTextScale` thành ba transaction độc lập nếu mong trạng thái nhóm thay đổi đồng thời.

Tương tự, nếu một nút “Chế độ đọc tập trung” phải bật hai tùy chọn cùng lúc, có thể cập nhật **hai key trong một `edit`** để một emission phản ánh nhóm dữ liệu nhất quán.

## 7. Những cách viết làm mất tính một nguồn sự thật

### 7.1. Không đặt DataStore trong composable

~~~kotlin
@Composable
fun WrongSettingsScreen(context: Context) {
    // CỐ TÌNH SAI: cách tổ chức này khiến UI biết file storage.
    val store = PreferenceDataStoreFactory.create(
        produceFile = {
            context.dataStoreFile("ui_settings.preferences_pb")
        }
    )

    // Không nên dựng mới DataStore mỗi lần recomposition.
}
~~~

Ngay cả khi code trên có thể biên dịch với import thích hợp, nó **không phải cách dùng hợp lệ** cho một file khi có nhiều active DataStore instances. Hãy khởi tạo singleton/inject repository ở data layer và để composable chỉ nhận state/callback.

### 7.2. Không chặn main thread để lấy setting mỗi lần vẽ

~~~kotlin
@Composable
fun WrongTheme() {
    // CỐ TÌNH SAI: không blocking I/O trong thân composable.
    val theme = runBlocking {
        repository.settings.first().themeMode
    }

    // ...
}
~~~

`runBlocking` trong UI có thể làm treo main thread; ngoài ra composable có thể recomposition nhiều lần. Sử dụng **`collectAsStateWithLifecycle`** trên StateFlow từ ViewModel.

### 7.3. Không ghi lại mọi key từ snapshot cũ

~~~kotlin
// CỐ TÌNH SAI VỀ THIẾT KẾ THAO TÁC.
suspend fun wrongSetTheme(
    previous: UiSettings,
    newTheme: ThemeMode,
    dataStore: DataStore<Preferences>
) {
    dataStore.edit { prefs ->
        prefs[UiSettingsKeys.THEME_MODE] = newTheme.name
        prefs[UiSettingsKeys.HIDE_COMPLETED] =
            previous.hideCompleted
        prefs[UiSettingsKeys.TEXT_SCALE] =
            previous.textScale
    }
}
~~~

Nếu `previous.hideCompleted` đến từ emission cũ, một thao tác đổi theme có thể **khôi phục giá trị hide_completed cũ**. Mặc dù `edit` nguyên tử, **việc chọn sai các key cần ghi** vẫn có thể gây mất cập nhật. Atomic write không sửa được lỗi ý định nghiệp vụ.

**Nguyên tắc:** Cập nhật **đúng key** thuộc thay đổi người dùng. Nếu cần đổi một nhóm key, phải có lý do nghiệp vụ rõ.

## 8. ViewModel: chuyển Flow thành trạng thái màn hình

Để phân biệt **chưa tải xong**, **sẵn sàng**, **không đọc được**, không nên bắt đầu bằng model mặc định rồi giả định đó là giá trị persisted. Ta định nghĩa UI state riêng:

~~~kotlin
sealed interface SettingsUiState {
    data object Loading : SettingsUiState
    data class Ready(
        val settings: UiSettings
    ) : SettingsUiState
    data object ReadError : SettingsUiState
}
~~~

### 8.1. ViewModel có retry đọc và thông báo lỗi ghi

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import java.io.IOException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.onStart
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch

class SettingsViewModel(
    private val repository: UiSettingsRepository
) : ViewModel() {

    private val reloads = MutableStateFlow(0L)

    @OptIn(ExperimentalCoroutinesApi::class)
    val uiState: StateFlow<SettingsUiState> =
        reloads.flatMapLatest {
            repository.settings
                .map<UiSettings, SettingsUiState> {
                    SettingsUiState.Ready(it)
                }
                .onStart {
                    emit(SettingsUiState.Loading)
                }
                .catch { cause ->
                    if (cause is IOException) {
                        emit(SettingsUiState.ReadError)
                    } else {
                        throw cause
                    }
                }
        }.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000),
            initialValue = SettingsUiState.Loading
        )

    private val _writeFailed = MutableStateFlow(false)
    val writeFailed = _writeFailed.asStateFlow()

    fun retryRead() {
        reloads.update { it + 1L }
    }

    fun setThemeMode(mode: ThemeMode) {
        write { repository.setThemeMode(mode) }
    }

    fun setHideCompleted(hidden: Boolean) {
        write { repository.setHideCompleted(hidden) }
    }

    fun setTextScale(scale: Float) {
        write { repository.setTextScale(scale) }
    }

    fun restoreDefaults() {
        write { repository.resetInterfaceOptions() }
    }

    private fun write(
        operation: suspend () -> Unit
    ) {
        viewModelScope.launch {
            try {
                operation()
                _writeFailed.value = false
            } catch (cancel: CancellationException) {
                throw cancel
            } catch (io: IOException) {
                _writeFailed.value = true
            }
        }
    }
}
~~~

**Ý nghĩa:**

- `uiState` kết hợp việc **đọc settings** với ba trạng thái rõ ràng; `stateIn` cung cấp StateFlow cho Compose.
- `WhileSubscribed(5_000)` là chính sách chia sẻ theo subscriber, không phải hạn định thời gian bắt buộc cho mọi app.
- Nếu `dataStore.data` ném **IOException**, UI nhận `ReadError` thay vì thầm giả vờ mọi tùy chọn đều đang mặc định.
- `reloads.flatMapLatest` tạo lại subscription khi người dùng chọn **Thử lại**; lưu ý cơ chế retry không tự sửa file hỏng hoặc lỗi permission.
- `CancellationException` từ một thao tác bị hủy được truyền tiếp; không biến cancellation thành “lỗi lưu”.
- Mỗi phương thức set chỉ gọi repository, **không cất DataStore trong ViewModel**.
- `_writeFailed` là ví dụ cờ lỗi ghi tối giản. Với sản phẩm thật có nhiều thao tác đồng thời, nên biểu diễn trạng thái ghi theo lệnh hoặc dùng một hàng đợi/serialization có chủ đích để thông báo lỗi chính xác.

**Không bắt `Exception` rồi trả về default như thể đã lưu thành công.** Lỗi có thể do I/O, tham số không hợp lệ hoặc bug lập trình; cần phân loại rõ.

### 8.2. Vì sao retry đọc cần được thiết kế?

`Flow.catch` có thể phát một trạng thái lỗi rồi kết thúc **collection đó**. Nếu chỉ dùng:

~~~kotlin
repository.settings
    .catch { emit(UiSettings()) }
~~~

UI có thể nhận giá trị default, nhưng luồng sau lỗi đã kết thúc và không tự tiếp tục lắng nghe các thay đổi. Người dùng cũng có thể tưởng lựa chọn cũ đã bị reset. Nếu cần retry, đặt trigger **bên ngoài từng subscription** như code ở trên hoặc sử dụng chiến lược retry có giới hạn phù hợp.

**Phân biệt default bình thường với lỗi đọc:**

- **Key chưa từng tồn tại:** default SYSTEM/false/1.0 là hợp lệ.
- **Raw enum không được hỗ trợ:** fallback có kiểm soát, có thể ghi log không nhạy cảm để migration về sau.
- **I/O fail:** UI nên có thông báo và hành động thử lại, không âm thầm coi như file trống.
- **Corruption hoặc lỗi schema nghiêm trọng:** cần chính sách sản phẩm rõ ràng, không tự động xóa preference của người dùng mà chưa đánh giá.

## 9. Compose: hiển thị UI và phát sự kiện thay đổi

Compose không cần biết tên key DataStore. Nó chỉ render `SettingsUiState` từ ViewModel.

### 9.1. Màn Settings hoàn chỉnh ở mức UI

~~~kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.compose.ui.unit.sp
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun SettingsScreen(
    viewModel: SettingsViewModel
) {
    val uiState by viewModel.uiState.collectAsStateWithLifecycle()
    val writeFailed by viewModel.writeFailed.collectAsStateWithLifecycle()

    when (val state = uiState) {
        SettingsUiState.Loading -> {
            CircularProgressIndicator()
        }

        SettingsUiState.ReadError -> {
            Column(modifier = Modifier.padding(16.dp)) {
                Text("Không đọc được tùy chọn giao diện.")
                Button(onClick = viewModel::retryRead) {
                    Text("Thử lại")
                }
            }
        }

        is SettingsUiState.Ready -> {
            val settings = state.settings

            Column(
                modifier = Modifier.padding(16.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text("Giao diện")

                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Button(
                        onClick = {
                            viewModel.setThemeMode(ThemeMode.SYSTEM)
                        }
                    ) {
                        Text("Theo máy")
                    }

                    Button(
                        onClick = {
                            viewModel.setThemeMode(ThemeMode.LIGHT)
                        }
                    ) {
                        Text("Sáng")
                    }

                    Button(
                        onClick = {
                            viewModel.setThemeMode(ThemeMode.DARK)
                        }
                    ) {
                        Text("Tối")
                    }
                }

                Text("Đang chọn: " + settings.themeMode.name)

                Row(
                    horizontalArrangement = Arrangement.spacedBy(12.dp)
                ) {
                    Text("Ẩn bài đã hoàn thành")
                    Switch(
                        checked = settings.hideCompleted,
                        onCheckedChange = viewModel::setHideCompleted
                    )
                }

                Text("Cỡ chữ khi đọc")

                Row(
                    horizontalArrangement = Arrangement.spacedBy(8.dp)
                ) {
                    Button(onClick = { viewModel.setTextScale(0.90f) }) {
                        Text("Nhỏ")
                    }

                    Button(onClick = { viewModel.setTextScale(1.00f) }) {
                        Text("Chuẩn")
                    }

                    Button(onClick = { viewModel.setTextScale(1.20f) }) {
                        Text("Lớn")
                    }
                }

                Text(
                    text = "Ví dụ xem trước nội dung bài học",
                    fontSize = (16f * settings.textScale).sp
                )

                Button(onClick = viewModel::restoreDefaults) {
                    Text("Khôi phục mặc định")
                }

                if (writeFailed) {
                    Text("Chưa lưu được thay đổi. Hãy thử lại.")
                }
            }
        }
    }
}
~~~

**Mẫu UI này nhằm chỉ rõ đường dữ liệu**, chưa phải thiết kế sản phẩm đã hoàn thiện. Khi triển khai, nên dùng `stringResource` thay cho chuỗi hard-code, dùng radio/segmented control thể hiện lựa chọn theme đang active, semantics và labels để TalkBack đọc đúng, hỗ trợ font scale hệ thống và bố cục nhỏ/lớn.

### Vì sao dùng nút chọn cỡ chữ thay vì ghi mỗi khung hình Slider?

Nếu bạn viết:

~~~kotlin
Slider(
    value = settings.textScale,
    onValueChange = { value ->
        viewModel.setTextScale(value)
    }
)
~~~

mỗi lần ngón tay di chuyển có thể tạo một `edit` xuống disk; UI nhận emission có độ trễ, dẫn đến jitter hoặc nhiều writes không cần thiết. Mẫu ở trên dùng các mức chọn rời rạc để dễ học.

Nếu sản phẩm cần `Slider`, giữ một **draft value trong Compose** khi người dùng kéo, rồi gọi repository ở `onValueChangeFinished` hoặc thông qua một cơ chế debounce/chặn tần suất viết có chủ đích. Tránh dùng `rememberSaveable` làm nguồn sự thật cuối cùng thay cho DataStore.

### Không gọi setter trong thân Composable

~~~kotlin
@Composable
fun WrongScreen(viewModel: SettingsViewModel) {
    // SAI: recomposition có thể gọi setter lặp.
    viewModel.setThemeMode(ThemeMode.DARK)
}
~~~

Việc cập nhật là **sự kiện** từ `onClick`/`onCheckedChange`, không phải hành động side effect vô điều kiện khi Compose vẽ UI.

## 10. Áp dụng theme ở cấp ứng dụng, không chỉ trong SettingsScreen

Cài đặt DARK sẽ vô nghĩa nếu chỉ màn Settings đổi màu. Trong app Compose, theme nên được áp dụng gần **root của cây UI**:

~~~kotlin
import androidx.compose.foundation.isSystemInDarkTheme
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.darkColorScheme
import androidx.compose.material3.lightColorScheme
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun LearningThemeShell(
    viewModel: SettingsViewModel,
    content: @Composable () -> Unit
) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    val mode = (state as? SettingsUiState.Ready)
        ?.settings
        ?.themeMode
        ?: ThemeMode.SYSTEM

    val dark = when (mode) {
        ThemeMode.SYSTEM -> isSystemInDarkTheme()
        ThemeMode.LIGHT -> false
        ThemeMode.DARK -> true
    }

    MaterialTheme(
        colorScheme = if (dark) {
            darkColorScheme()
        } else {
            lightColorScheme()
        }
    ) {
        content()
    }
}
~~~

**Cách đọc:** DataStore phát theme → repository `UiSettings` → ViewModel StateFlow → `LearningThemeShell` recomposition → các màn trong `content` nhận color scheme mới.

### Tránh “flash” giao diện không mong đợi lúc startup

Code trên dùng SYSTEM trong lúc `Loading` hoặc `ReadError`. Nếu user đã chọn DARK nhưng hệ thống đang LIGHT, giao diện có thể thoáng hiện LIGHT trước khi DataStore phát DARK. Đây là **startup theme flash**, không phải bằng chứng DataStore lưu sai.

Các cách xử lý có thể cân nhắc:

- Hiển thị splash/loading phù hợp cho tới khi state Ready trước khi render nội dung chính.
- Dùng window/splash theme ban đầu gần với hệ thống và chuyển có chủ đích khi settings đã tải.
- Thiết kế skeleton/transition không gây khó chịu; đo startup trên thiết bị thực.
- Không gọi `runBlocking` trên main thread để “chặn đến khi đọc xong”.

Nếu màn ứng dụng phải render ngay kể cả lỗi đọc, dùng fallback hệ thống **có nhãn lỗi rõ** trong màn Settings, thay vì im lặng tuyên bố đã đọc thành công.

## 11. Quan sát hideCompleted ở danh sách bài học

Tùy chọn `hideCompleted` có tác dụng trên nhiều màn. Không nên chỉ đọc một lần bằng `first()` rồi giữ Boolean cũ trong singleton nếu bạn muốn danh sách cập nhật ngay khi người dùng thay đổi.

Giả sử Room repository có `Flow<List<Lesson>>`:

~~~kotlin
data class Lesson(
    val id: Long,
    val title: String,
    val completed: Boolean
)

interface LessonRepository {
    fun observeLessons(): Flow<List<Lesson>>
}
~~~

Bạn có thể kết hợp Flow từ Room và DataStore ở một nơi thuộc data/UI state layer:

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.combine

fun observeVisibleLessons(
    lessons: Flow<List<Lesson>>,
    settings: Flow<UiSettings>
): Flow<List<Lesson>> =
    combine(lessons, settings) { rows, preferences ->
        if (preferences.hideCompleted) {
            rows.filterNot { it.completed }
        } else {
            rows
        }
    }
~~~

Kết quả:

~~~text
Room Flow: [Bài 1 đã học, Bài 2 chưa học, Bài 3 đã học]
DataStore.hideCompleted = false -> UI thấy 3 bài
DataStore.hideCompleted = true  -> UI thấy 1 bài (Bài 2)
DataStore.hideCompleted = false -> UI thấy lại 3 bài
~~~

**Đây là thao tác lọc khi hiển thị, không xóa dữ liệu Room.** Bài đã hoàn thành vẫn tồn tại trong database; setting chỉ quyết định **cách xem**. Nếu có rất nhiều bài, cần cân nhắc lọc ở truy vấn Room/định dạng stream phù hợp để tránh giữ danh sách quá lớn trong memory. Và khi DataStore đọc lỗi, phải quyết định rõ có thể dùng fallback hay UI phải báo lỗi.

### Không để DataStore trở thành nguồn sự thật của lesson completion

`hideCompleted` là sở thích giao diện, còn `Lesson.completed` là dữ liệu tiến độ nghiệp vụ. Đừng lưu trạng thái hoàn thành của từng bài thành hàng trăm preference keys chỉ vì đã có DataStore. Với danh sách tiến độ cần truy vấn/sync, **Room** thường là lựa chọn thích hợp.

## 12. Ghi và đọc lỗi: không xóa settings chỉ để tránh IOException

Lưu vào file có thể gặp lỗi I/O. DataStore dùng coroutine/Flow, nhưng **asynchronous không có nghĩa không có lỗi**.

### 12.1. Phân loại rõ

| Tình huống | Hành vi nên có |
| --- | --- |
| Tệp chưa có, key chưa được thiết lập | Dùng default hợp lệ, không báo lỗi |
| Key theme có chuỗi không hỗ trợ | Fallback theo policy, cân nhắc migration/log không nhạy cảm |
| `dataStore.data` ném `IOException` | Hiển thị ReadError/retry, không giả mạo đã tải được |
| `dataStore.edit` ném `IOException` | Thông báo chưa lưu; giữ lựa chọn đang hiển thị theo policy |
| `IllegalArgumentException` vì scale không hữu hạn | Sửa input/call site, không biến thành lỗi disk |
| `CancellationException` vì màn bị hủy | Truyền hủy, không hiển thị lỗi ghi |
| Dữ liệu corrupted | Áp dụng corruption policy có chủ đích, cân nhắc khôi phục thay vì reset mù |
| Dung lượng lưu trữ đầy/quyền truy cập lỗi | Cảnh báo người dùng phù hợp, bảo toàn dữ liệu có thể giữ |

### 12.2. Bắt IOException đúng tầng

ViewModel ở mục 8 dùng:

~~~kotlin
.catch { cause ->
    if (cause is IOException) {
        emit(SettingsUiState.ReadError)
    } else {
        throw cause
    }
}
~~~

Đây là lỗi **đọc** được biến thành UI state; còn lỗi **ghi** được xử lý quanh lời gọi suspend `repository.set...()`.

Không nhất thiết bắt mọi lỗi trong repository, vì tầng UI có thể cần phân biệt lỗi ở vị trí phù hợp. Với dự án có nhiều màn dùng chung settings, có thể định nghĩa một `Result` hoặc sealed error type từ data layer để tránh lặp logic xử lý.

### 12.3. Tại sao không cứ emit(emptyPreferences()) khi lỗi?

Một ví dụ phổ biến trong tài liệu DataStore cho việc xử lý IOException là emit `emptyPreferences()` trong `catch`. Điều đó có thể phù hợp nếu sản phẩm **cố ý chấp nhận fallback tạm**. Nhưng trong màn Settings cần phân biệt dữ liệu đã lưu và lỗi đọc, cách làm này có thể che mất thất bại và khiến UI **hiển thị default như giá trị đã lưu thật**.

Nếu chọn fallback, ghi rõ đó là **fallback trong trạng thái lỗi**, không được diễn giải là settings cũ đã được reset. Collection sau `catch` có thể kết thúc, do đó thiết kế retry riêng nếu cần.

### 12.4. Corruption handler không phải nút reset miễn phí

DataStore có API `ReplaceFileCorruptionHandler` cho trường hợp dữ liệu bị corruption và có thể tạo giá trị thay thế. Nhưng việc **tự động thay bằng default** có thể xóa các lựa chọn đã tồn tại. Chỉ cấu hình khi bạn chấp nhận chính sách đó, có kế hoạch xử lý/telemetry và hiểu loại dữ liệu có thể mất.

Không dùng `prefs.clear()` sau mọi lỗi đọc; không xóa file DataStore trực tiếp khi instance đang hoạt động. Nếu cần “khôi phục mặc định”, nên có **hành động người dùng rõ ràng** như `resetInterfaceOptions()`.

## 13. Chuyển từ SharedPreferences mà không làm mất lựa chọn cũ

Nhiều app Android cũ lưu theme bằng `SharedPreferences`:

~~~kotlin
val legacy = context.getSharedPreferences(
    "legacy_ui_settings",
    Context.MODE_PRIVATE
)
val oldHidden = legacy.getBoolean("hide_completed", false)
~~~

Khi chuyển sang DataStore, nếu chỉ thay API mà không migrate, người dùng có thể thấy theme/cài đặt trở về default ở phiên bản cập nhật đầu tiên.

### 13.1. Dùng SharedPreferencesMigration

Có thể định nghĩa migration **khi tạo DataStore**:

~~~kotlin
import android.content.Context
import androidx.datastore.preferences.SharedPreferencesMigration
import androidx.datastore.preferences.preferencesDataStore

val Context.uiSettingsDataStore by preferencesDataStore(
    name = "ui_settings",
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

**Đây là khai báo delegate thay thế cho mục 4**, không được để **hai khai báo `Context.uiSettingsDataStore`** cùng có hiệu lực. Bản mới thêm `produceMigrations` ngay tại nơi duy nhất tạo DataStore.

Trong trường hợp key legacy có **cùng tên và kiểu tương thích**, migration có thể chuyển sang Preferences DataStore. Ví dụ `hide_completed` kiểu Boolean ở cả hai phía.

### 13.2. Nếu key hoặc kiểu cũ khác thì sao?

Giả sử bản cũ lưu `dark_mode: Boolean`, nhưng bản mới yêu cầu `theme_mode: String` với ba giá trị `SYSTEM`, `LIGHT`, `DARK`. Việc migration dữ liệu cùng tên không thể tự suy ra rằng `true` tương ứng DARK và `false` tương ứng LIGHT hay SYSTEM. Bạn phải có **quy tắc chuyển đổi** riêng, ví dụ:

~~~text
legacy.dark_mode = true  -> new.theme_mode = "DARK"
legacy.dark_mode = false -> new.theme_mode = "SYSTEM"
legacy key missing       -> default "SYSTEM"
~~~

Đây là chính sách sản phẩm minh họa; nếu bản cũ hiểu `false` là LIGHT, phép map phải phản ánh hợp đồng cũ. Có thể dùng migration tùy biến theo `DataMigration<Preferences>` hoặc một bước chuyển có transaction và idempotency được thiết kế rõ. **Không chỉ đổi tên key rồi hy vọng dữ liệu cũ tự được dịch.**

### 13.3. Cần thử trên bản nâng cấp thật

Một ma trận migration tối thiểu:

| Bản cũ | Dữ liệu SharedPreferences | Sau nâng cấp DataStore |
| --- | --- | --- |
| Người học đã chọn ẩn bài hoàn thành | `hide_completed=true` | Vẫn true |
| Người học chưa chọn tùy chọn nào | Không có key | Đúng default |
| Theme legacy lưu Boolean | `dark_mode=true` | Được map theo policy DARK nếu có migration riêng |
| Dữ liệu cũ có giá trị không hợp lệ | Sai kiểu/không hỗ trợ | Không crash, xử lý migration/fallback có chủ đích |
| Người học nâng cấp nhiều lần | Migration đã thực hiện trước đó | Không lặp tạo trạng thái sai |

Sau migration, đừng để code mới tiếp tục **ghi song song** vào SharedPreferences cũ và DataStore. Hai nguồn sự thật có thể lệch nhau, người dùng đổi theme rồi lần mở sau thấy giá trị cũ.

## 14. Tệp, backup và bảo vệ dữ liệu

DataStore lưu vào tệp riêng tư của ứng dụng thông qua API của nó. Nhưng điều đó không đồng nghĩa tất cả dữ liệu được mã hóa hoặc không bao giờ được sao lưu.

### 14.1. DataStore không phải kho secret mặc định

- Preferences DataStore **không tự động mã hóa các giá trị** như password/access token.
- Tránh lưu password, refresh credential hoặc private key chỉ bằng `stringPreferencesKey`.
- Nếu cần lưu thông tin nhạy cảm, thiết kế theo yêu cầu bảo mật, dùng **Android Keystore** và cơ chế mã hóa/lưu trữ được đánh giá phù hợp.
- Đừng đưa secret vào `SavedStateHandle`, `WorkManager.Data` hoặc debug log để “tiện” cho DataStore.

**Theme mode và cỡ chữ không cần cùng chính sách bảo mật như access token.** Chỉ lưu những cài đặt không nhạy cảm trong ví dụ này.

### 14.2. Backup/restore có thể ảnh hưởng hành vi

Tùy phiên bản Android, backup rules và cấu hình ứng dụng, file dữ liệu riêng của app có thể được sao lưu/khôi phục. Với theme, khôi phục lựa chọn cũ có thể là mong muốn; với data nhạy cảm hoặc cài đặt ràng buộc một thiết bị, phải xem xét quy tắc backup riêng.

Khi nâng cấp app, việc thay đổi key/kiểu dữ liệu hoặc khôi phục file cũ phải được test. Không tự xóa preference chỉ vì giá trị được đọc từ một bản sao lưu có version cũ.

### 14.3. Khi nào dùng file thay vì DataStore?

Một tệp ghi chú đính kèm có dung lượng hàng chục MB hoặc một PDF không nên nhét vào Preferences DataStore dưới dạng chuỗi Base64. Hãy dùng lưu trữ tệp thích hợp (app-specific files hoặc Storage Access Framework tùy nhu cầu) và lưu metadata ở Room khi cần tìm kiếm/quan hệ.

**Quy tắc kích thước:** DataStore dành cho **dữ liệu nhỏ và đơn giản**, không có API truy vấn theo hàng/cột kiểu SQLite. Nó cũng không phải trình quản lý download, không tự dọn dẹp file đính kèm và không giải quyết concurrency đối với một thư mục file ngoài.

### 14.4. Lựa chọn ngôn ngữ và quyền riêng tư

Nếu app có tùy chọn **ngôn ngữ trong ứng dụng**, Android 13+ và AppCompat hỗ trợ cơ chế **per-app language preferences**. Không tự tạo một key DataStore thứ hai như nguồn sự thật cạnh tranh với cơ chế locale đang dùng, trừ khi có kế hoạch đồng bộ trạng thái rõ ràng. Bài này chủ động giới hạn theme, ẩn bài và cỡ chữ.

## 15. Tùy chọn tác động WorkManager: đọc ở thời điểm sử dụng

Mặc dù theme và cỡ chữ không cần công việc nền, một tùy chọn như **“Chỉ đồng bộ khi mạng không tính phí”** có thể ảnh hưởng cách ứng dụng lên lịch WorkManager.

Giả sử bạn bổ sung một key Boolean `unmetered_sync_only` vào UiSettings. Quy trình có thể là:

~~~text
SettingsScreen bật "chỉ mạng không tính phí"
    -> DataStore.edit (unmetered_sync_only = true)
    -> Scheduler đọc cấu hình mới
    -> Tạo WorkRequest với NetworkType.UNMETERED
    -> WorkManager chạy theo ràng buộc
~~~

**`NetworkType.UNMETERED` không có nghĩa tuyệt đối “chỉ Wi-Fi”**: mạng không đo dung lượng có thể là loại kết nối khác theo phân loại của hệ thống.

Cần chú ý:

- Thay đổi preference sau khi một WorkRequest đã enqueue **không tự động** biến constraints của request cũ thành constraints mới. Scheduler phải có policy cập nhật/cancel/re-enqueue hoặc một logic thích hợp.
- Worker không nên giữ `Context` hoặc Compose state của SettingsScreen.
- Nếu một worker cần đọc một setting tại lúc thực sự chạy, nó có thể dùng `repository.settings.first()` **trong coroutine worker**, không phải `runBlocking` trên main thread.
- Dữ liệu pending sync của ghi chú vẫn thuộc Room/outbox; DataStore chỉ giữ **chính sách người dùng**, không giữ queue nghiệp vụ.
- Khi offline, thay đổi theme/ẩn bài vẫn có thể được lưu cục bộ, không cần server.

Đây là ví dụ cho cách DataStore **phối hợp với WorkManager** chứ không thay thế công việc nền.

## 16. Kiểm thử DataStore: khẳng định mỗi key không ghi đè key khác

### 16.1. Vì sao cần test repository thực?

Nhiều bug xảy ra không phải ở file I/O mà ở cách programmer viết lại quá nhiều key từ một snapshot cũ. Một unit test repository với Preferences DataStore thực có thể chứng minh:

- Khi chưa lưu gì, default đúng.
- Đổi theme chỉ sửa `theme_mode`.
- Đổi `hide_completed` không làm mất theme.
- Giới hạn cỡ chữ được chuẩn hóa.
- Reset chỉ xóa các key của tính năng và phục hồi default.
- Dữ liệu được đọc qua Flow, không cần gọi `refresh()` thủ công.

### 16.2. Dùng Preferences DataStore test với file tạm

Ví dụ JUnit4 và `kotlinx-coroutines-test`. Mỗi test nên dùng **một file tạm riêng** và chỉ một active instance cho file đó:

~~~kotlin
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import java.io.File
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertEquals
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Rule
import org.junit.Test
import org.junit.rules.TemporaryFolder

class UiSettingsRepositoryTest {

    @get:Rule
    val folder = TemporaryFolder()

    @Test
    fun changingThemeDoesNotResetOtherPreferences() = runTest {
        val dataStore = PreferenceDataStoreFactory.create(
            scope = backgroundScope,
            produceFile = {
                File(folder.root, "test_ui_settings.preferences_pb")
            }
        )

        val repo = DataStoreUiSettingsRepository(dataStore)

        val initial = repo.settings.first()
        assertEquals(ThemeMode.SYSTEM, initial.themeMode)
        assertFalse(initial.hideCompleted)
        assertEquals(1.0f, initial.textScale)

        repo.setHideCompleted(true)
        repo.setTextScale(1.20f)
        repo.setThemeMode(ThemeMode.DARK)

        val after = repo.settings.first()

        assertEquals(ThemeMode.DARK, after.themeMode)
        assertTrue(after.hideCompleted)
        assertEquals(1.20f, after.textScale)
    }

    @Test
    fun resetRestoresDefaultsWithoutRewritingWholeStore() = runTest {
        val dataStore = PreferenceDataStoreFactory.create(
            scope = backgroundScope,
            produceFile = {
                File(folder.root, "reset_ui_settings.preferences_pb")
            }
        )

        val repo = DataStoreUiSettingsRepository(dataStore)

        repo.setThemeMode(ThemeMode.LIGHT)
        repo.setHideCompleted(true)
        repo.setTextScale(1.30f)

        repo.resetInterfaceOptions()

        val settings = repo.settings.first()
        assertEquals(ThemeMode.SYSTEM, settings.themeMode)
        assertFalse(settings.hideCompleted)
        assertEquals(1.0f, settings.textScale)
    }
}
~~~

**Lưu ý về ví dụ test:** `PreferenceDataStoreFactory.create` dùng `scope = backgroundScope` của `runTest` để DataStore không giữ coroutine sống vô hạn sau khi test kết thúc. Tệp đặt hậu tố `.preferences_pb` theo yêu cầu của factory. Không tạo hai DataStore cùng lúc trên cùng một đường tệp để kiểm tra persistence; nếu muốn thử mở lại, cần kết thúc/đóng scope của instance trước, rồi tạo một instance mới trong phạm vi test tách biệt.

Các test này chỉ xác minh repo read/write cơ bản. Muốn kiểm tra migration thật và lỗi I/O, cần thêm test infrastructure riêng, không lấy một test passed làm bằng chứng toàn bộ trạng thái ứng dụng đã an toàn.

### 16.3. Kiểm thử DataStore emission và cập nhật độc lập

Một test về concurrency không nên “hy vọng” dựa trên `Thread.sleep(100)`. Với coroutine test, tạo hai coroutine update **hai key khác nhau**, chờ hoàn tất, rồi assert cả hai giá trị vẫn còn:

~~~kotlin
// Trích đoạn đặt bên trong runTest đã có repo và store riêng.
val firstWrite = launch {
    repo.setThemeMode(ThemeMode.DARK)
}

val secondWrite = launch {
    repo.setHideCompleted(true)
}

firstWrite.join()
secondWrite.join()

val settings = repo.settings.first()
assertEquals(ThemeMode.DARK, settings.themeMode)
assertTrue(settings.hideCompleted)
~~~

Chú ý: đoạn này chỉ chứng minh **hai key độc lập** cùng còn sau hai transaction. Nó **không chứng minh thứ tự thắng** khi hai coroutine cùng sửa một key.

### 16.4. Ma trận lỗi và lifecycle

| Ca | Thiết lập | Hành động | Kỳ vọng |
| --- | --- | --- | --- |
| **T1** | Cài app mới, chưa có DataStore file | Mở Settings | Hiển thị default hợp lệ |
| **T2** | Theme SYSTEM | Chọn DARK | Flow phát Ready(DARK), các key khác giữ nguyên |
| **T3** | hideCompleted false | Bật true | Danh sách bài học lọc ngay, không xóa Room |
| **T4** | textScale = 1.0 | Chọn 1.2 | Preview cập nhật, restart vẫn 1.2 |
| **T5** | Đã chọn DARK | Xoay thiết bị | Không reset về SYSTEM |
| **T6** | Đã ghi DARK bền vững | Kết thúc tiến trình, mở lại | DataStore đọc lại DARK |
| **T7** | DataStore đọc gặp IOException | Mở Settings | UI ReadError/retry, không giả giá trị default đã được load |
| **T8** | DataStore ghi gặp IOException | Chọn theme | UI báo chưa lưu, không khẳng định commit |
| **T9** | Raw themeMode lạ | Đọc settings | Fallback SYSTEM có chủ đích, không crash |
| **T10** | Người học nhấn reset | Reset options | Chỉ key của giao diện được reset |
| **T11** | Legacy SharedPreferences có dữ liệu | Nâng cấp app | Values được migrate đúng key/kiểu hoặc custom mapping |
| **T12** | Nhiều thao tác khác key | Edit theme và hideCompleted | Hai thay đổi cùng tồn tại |
| **T13** | Đổi textScale trong lúc UI recomposition | Quan sát writes | Không xảy ra một edit trên mỗi recomposition |
| **T14** | Chuyển account hoặc restore backup | Mở Settings | Settings/account policy nhất quán; không lộ secret |
| **T15** | Setting ảnh hưởng Worker constraints | Thay setting sau enqueue | Scheduler cập nhật theo policy, không tự giả định work cũ đổi |

### 16.5. UI test nên tập trung vào điều gì?

Với **Compose UI Test**, có thể dùng một fake `UiSettingsRepository` cho phép phát `Flow<UiSettings>` bằng `MutableStateFlow` và ghi nhận setter được gọi. Kiểm tra:

- Nhấn **Tối** → `setThemeMode(DARK)` được gọi một lần theo event.
- Bật **Ẩn bài đã hoàn thành** → `setHideCompleted(true)`, không gọi setter theme.
- Từ `Loading`, UI không vẽ sai giá trị persisted.
- Từ `ReadError`, nút **Thử lại** gửi event.
- Khi `UiSettings` mới phát ra, preview scale/theme đổi theo mà không khởi tạo lại DataStore.
- Với font scale hệ thống lớn, TalkBack và width nhỏ, controls vẫn có semantics và không cắt nội dung.

Với test tổng hợp, dùng repository thật và DataStore test file riêng để chứng minh dữ liệu qua lifecycle; fake repository chỉ chứng minh UI gọi đúng intent, không chứng minh ghi disk.

## 17. Chẩn đoán lỗi khi settings “không nhớ” hoặc “không cập nhật”

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Quay lại app, theme trở về SYSTEM | Chỉ dùng `remember`/ViewModel mà không ghi DataStore | Kiểm tra repository setter, `edit` và readback |
| Thay setting trong một màn, màn khác không cập nhật | Màn khác dùng snapshot `first()` giữ mãi | Quan sát cùng repository Flow/StateFlow |
| Crash do nhiều DataStore cùng file | Tạo factory trong từng Activity/composable | Dùng một top-level delegate hoặc singleton owner |
| Không tìm được extension `preferencesDataStore` | Thiếu dependency/import hoặc version không tương thích | Kiểm tra Gradle và import đúng |
| Dùng `DataStore<Preferences>` nhưng `updateData` khó thao tác | Nhầm API Preferences và Proto | Dùng `edit` cho Preferences; `updateData` cho Proto hoặc phù hợp |
| Ghi “cỡ chữ” bị NaN/Infinity | Không kiểm tra input | `require(isFinite())` trước `coerceIn` |
| Setter bị gọi hàng chục lần khi kéo slider | Ghi trong `onValueChange` mỗi frame | Giữ draft, commit khi finished/debounce |
| Giá trị mới bị reset khi đổi theme | Setter theme ghi lại các key khác từ snapshot cũ | Mỗi edit chỉ sửa key liên quan |
| Khi lỗi I/O, UI trở về default mà không báo lỗi | Dùng `emptyPreferences()` để che lỗi | Tách ReadError và fallback |
| Legacy settings mất sau nâng cấp | Không có migration hoặc key đổi tên/kiểu | Thêm SharedPreferencesMigration/custom transform |
| Apply theme bị flash lúc startup | Dùng SYSTEM trước khi DataStore phát DARK | Có loading/splash/transition policy |
| Ẩn bài xong mất tiến độ học | Vô tình xóa rows Room thay vì chỉ lọc UI | `hideCompleted` chỉ là option hiển thị |
| Tùy chọn Worker thay đổi nhưng work cũ không đổi | Đã enqueue WorkRequest trước khi đổi setting | Scheduler phải quản lý request cũ theo policy |
| “DataStore bảo mật nên lưu token ở đây” | Hiểu sai phạm vi bảo mật | Không lưu secrets thô; thiết kế secure store riêng |
| Chỉ test một đường happy path | Chưa kiểm tra restart/migration/I/O | Thêm test matrix T1–T15 |

**Quy trình kiểm tra hữu ích:**

1. Xác nhận key trong repository đúng kiểu, tên và default.
2. Kiểm tra setter được gọi từ **event** một lần, không gọi trong thân composable.
3. Theo dõi `edit` có trả về thành công hay ném exception.
4. Đọc state từ `DataStore.data` và xem màn có collect đúng lifecycle không.
5. Bảo đảm chỉ có **một active DataStore** cho cùng file.
6. Nếu lỗi chỉ khi nâng cấp, rà migration/backup/key rename.
7. Nếu lỗi sau process death, phân biệt giá trị **đã commit** với draft tạm.
8. Đo startup để tránh blocking I/O hoặc theme flash không mong đợi.
9. Không mở/sửa binary DataStore file trực tiếp để “điều tra nhanh” trên dữ liệu người dùng.

## 18. Bài thực hành: lưu ba tùy chọn và chứng minh không ghi đè nhau

### Đề bài

Hãy xây dựng một màn **Cài đặt giao diện** cho app sổ tay học tập. Ba key thuộc Preferences DataStore:

~~~text
theme_mode:
    String, một trong SYSTEM / LIGHT / DARK
    default = SYSTEM

hide_completed:
    Boolean
    default = false

reading_text_scale:
    Float, [0.85, 1.30]
    default = 1.00
~~~

Dữ kiện tình huống **liên tục trong cùng một ca**:

1. Tại T0, DataStore chưa có key nào.
2. Người học bật `hide_completed=true`.
3. Sau đó chọn `theme_mode="DARK"`.
4. Tiếp tục chọn cỡ chữ `reading_text_scale=1.20f`.
5. Người học chuyển sang màn danh sách bài học, nơi Room trả ba bài: `(1, đã học)`, `(2, chưa học)`, `(3, đã học)`.
6. Ứng dụng được xoay và người học đóng rồi mở lại sau khi ba `edit` đã hoàn tất.
7. Người học chọn **Khôi phục mặc định**.
8. Sau reset, một tính năng khác vẫn có một key cùng DataStore file tên `tips_dismissed=true`, không thuộc ba key của giao diện.

**Yêu cầu:**

1. Viết ba preference keys và model `UiSettings` có default.
2. Vẽ command path từ nút DARK đến `DataStore.edit` và observation path tới Compose.
3. Tại T4, ba giá trị đọc ra phải là gì?
4. Với `hide_completed=true`, màn danh sách phải hiển thị ID bài nào? Có được xóa bài 1 và bài 3 khỏi Room không?
5. Viết `setThemeMode(DARK)` sao cho nó **không ghi lại** giá trị `hide_completed` hoặc `textScale` từ snapshot cũ.
6. Nếu một màn khác cùng đổi textScale sau khi theme đã đổi, kết quả cuối có thể giữ cả hai giá trị không? Vì sao?
7. Sau rotate/restart khi các `edit` đã commit, điều gì còn? Phân biệt với chỉ dùng `remember`.
8. Nút Reset có được gọi `prefs.clear()` không nếu file còn chứa `tips_dismissed`? Vì sao?
9. Nếu `dataStore.data` gặp IOException, UI nên hiển thị gì? Có nên lặng lẽ báo các tùy chọn đang là default không?
10. Đề xuất **bốn kiểm thử**: khác key, restart, lỗi đọc và migration từ SharedPreferences.
11. Giải thích vì sao không đưa danh sách bài học Room vào DataStore chỉ vì màn Settings dùng DataStore.
12. Nếu có toggle chỉ đồng bộ khi mạng không tính phí, điều gì cần làm với WorkRequest đã enqueue?

**Đầu ra mong đợi:** code repository cho ba setter, sơ đồ dữ liệu, bảng giá trị theo thời điểm, thiết kế Compose state và ma trận test nhỏ. Hãy tự giải trước khi xem đáp án.

### Tự đối chiếu

**1. Key và model:** dùng `stringPreferencesKey("theme_mode")`, `booleanPreferencesKey("hide_completed")` và `floatPreferencesKey("reading_text_scale")`, ánh xạ sang `UiSettings` như mục 5.

**2. Luồng:**

~~~mermaid
flowchart LR
    A["Click DARK"] --> B["SettingsViewModel"]
    B --> C["UiSettingsRepository.setThemeMode(DARK)"]
    C --> D["DataStore.edit theme_mode"]
    D --> E["DataStore.data Flow"]
    E --> F["Repository map UiSettings"]
    F --> G["ViewModel StateFlow"]
    G --> H["Compose Theme DARK"]
~~~

**3. Giá trị sau T4:**

| Thời điểm | Theme | Hide completed | Text scale |
| --- | --- | --- | --- |
| T0: key chưa có | SYSTEM | false | 1.00 |
| T1: bật hide | SYSTEM | true | 1.00 |
| T2: chọn DARK | DARK | true | 1.00 |
| T3/T4: chọn 1.20 | DARK | true | 1.20 |
| T6: restart sau commit | DARK | true | 1.20 |
| T7: reset | SYSTEM | false | 1.00 |

**4. Danh sách:** chỉ bài **ID=2** được hiển thị khi `hideCompleted=true`. Bài 1 và 3 vẫn còn trong Room với trạng thái đã học; đây chỉ là bộ lọc UI.

**5. Setter:**

~~~kotlin
override suspend fun setThemeMode(themeMode: ThemeMode) {
    dataStore.edit { prefs ->
        prefs[UiSettingsKeys.THEME_MODE] = themeMode.name
    }
}
~~~

Không ghi thêm `HIDE_COMPLETED` hoặc `TEXT_SCALE` từ model cũ.

**6. Khác key:** Có. DataStore xử lý các `edit` thành transaction theo thứ tự và mỗi callback nhận state hiện hành; nếu mọi thao tác chỉ thay key thuộc ý định thì các preference khác được bảo toàn.

**7. Lifecycle:** `remember` của Composition cũ không bảo đảm bền vững, còn các giá trị đã commit trong Preferences DataStore được đọc lại sau restart/process recreation bình thường.

**8. Reset:** Không nên `prefs.clear()` trong trường hợp này, vì sẽ xóa luôn `tips_dismissed`. Chỉ `remove` ba key giao diện. Giả định `tips_dismissed` có cùng owner của file là một tình huống cố ý trong bài, để kiểm tra ranh giới trách nhiệm.

**9. I/O lỗi:** hiển thị `ReadError`/nút **Thử lại**; không giả vờ đọc thành công default. Nếu fallback được chọn, phải hiển thị/chú thích đó là fallback trong trạng thái lỗi.

**10. Test:** update theme giữ hide/scale; restart đọc lại persisted values; fake read IOException dẫn tới ReadError và retry; migrate legacy key đúng type mà không reset. Có thể thêm test invalid theme, float NaN, concurrency, backup/restore và reset không xóa `tips_dismissed`.

**11. Phân loại dữ liệu:** Room quản lý nhiều bài học, trạng thái hoàn thành, truy vấn/sắp xếp và đồng bộ; DataStore chỉ lưu preference nhỏ **cách UI hiển thị**.

**12. Worker constraints:** DataStore chỉ lưu preference; scheduler cần cân nhắc thay thế/cancel/re-enqueue request đã tạo nếu policy yêu cầu. `NetworkType.UNMETERED` không đồng nghĩa duy nhất Wi-Fi.

## 19. Tổng kết và nguồn tham khảo

**Sơ đồ ghi nhớ:**

~~~text
Một file Preferences DataStore
    |
    +-- theme_mode: String
    +-- hide_completed: Boolean
    '-- reading_text_scale: Float
              |
              v
    DataStore.data: Flow<Preferences>
              |
              v
    UiSettingsRepository -> UiSettings
              |
              v
    SettingsViewModel: StateFlow<SettingsUiState>
              |
              v
    Compose: collectAsStateWithLifecycle()
              |
              +-- Theme root
              +-- Filter danh sách bài học (Room)
              '-- Cỡ chữ xem trước

Người học đổi một tùy chọn:
    callback -> ViewModel -> Repository
    -> DataStore.edit { CHỈ KEY LIÊN QUAN }
    -> Flow phát snapshot mới -> Compose cập nhật
~~~

**Những nguyên tắc quan trọng:**

1. **DataStore phù hợp settings nhỏ**, Room phù hợp dữ liệu có bảng/quan hệ/truy vấn, file storage phù hợp nội dung lớn.
2. **Một active instance cho một file trong một process** theo cách dùng SingleProcessDataStore; nếu nhiều process thì cần chiến lược multiprocess chính thức.
3. **Read bằng Flow, write bằng `edit`**; không dùng I/O chặn main thread hoặc tạo store trong composable.
4. **Ghi đúng key của sự kiện** để không làm mất các preference khác; reset cũng chỉ xóa những key thuộc trách nhiệm.
5. **Phân biệt default, dữ liệu lạ và lỗi đọc/ghi**; có loading/error/retry thay vì che lỗi.
6. **UI state không phải persistence**: ViewModel/remember giúp biểu diễn trạng thái hiện tại, DataStore giữ giá trị đã commit qua vòng đời.
7. **Migration và backup cần được thử** nếu người dùng đã có cài đặt ở phiên bản trước.
8. **DataStore không mã hóa bí mật mặc định**, không dùng làm nơi lưu token/passphrase thô.
9. **Lọc UI không được xóa dữ liệu Room**; Workers đọc policy khi cần nhưng không bị một tùy chọn tự động chỉnh lại request cũ.

**Tài liệu đọc thêm (nguồn chính thức):**

1. [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore) — lựa chọn Preferences/Proto, đọc/ghi và nguyên tắc instance.
2. [Android Developers — Preferences DataStore guide](https://developer.android.com/codelabs/android-preferences-datastore) — thiết lập, key và migration từ SharedPreferences.
3. [AndroidX DataStore API — preferencesDataStore](https://developer.android.com/reference/kotlin/androidx/datastore/preferences/package-summary) — Kotlin property delegate và migration.
4. [AndroidX DataStore — Preferences](https://developer.android.com/reference/kotlin/androidx/datastore/preferences/core/Preferences) — kiểu keys và data structure.
5. [AndroidX DataStore — DataStore API](https://developer.android.com/reference/kotlin/androidx/datastore/core/DataStore) — `data`, `updateData` và transaction contract.
6. [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer) — UI state, ViewModel và UDF.
7. [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state) — state hoisting và recomposition.
8. [Android Developers — Collect Flow with lifecycle](https://developer.android.com/topic/libraries/architecture/coroutines) — lifecycle-aware collection.
9. [Android Developers — Room](https://developer.android.com/training/data-storage/room) — khi nào dùng database quan hệ.
10. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent) — công việc nền và network constraints.
11. [Android Developers — Secure data storage](https://developer.android.com/privacy-and-security/security-best-practices) — bảo vệ dữ liệu và secret.
12. [Android Developers — Save UI state](https://developer.android.com/topic/libraries/architecture/saving-states) — phân biệt UI state và persistence.

*Ghi chú tích hợp:* Các code snippet là những phần của một ví dụ học tập Kotlin/Compose, không phải dự án Android hoàn chỉnh có thể build ngay. Khi ghép vào dự án thực, cần version dependency tương thích, ViewModel factory/dependency injection, string resources, accessibility, coroutine error policy, migration và thiết lập test. Bài chỉ thực hiện bước tạo tài liệu Markdown theo đề bài; **Content QA chuyên môn là bước riêng của quy trình**, chưa chạy ở đây.
