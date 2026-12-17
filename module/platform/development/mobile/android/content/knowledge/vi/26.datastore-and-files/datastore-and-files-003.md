# Cập nhật tùy chọn nguyên tử và xử lý lỗi đọc

Trong ứng dụng Android, các tùy chọn như **chế độ sáng/tối**, **bật thông báo**, **cỡ chữ** và **cài đặt đồng bộ** thường cần được giữ khi người dùng đóng ứng dụng rồi mở lại. Với **Kotlin và Jetpack Compose**, chúng ta có thể cho **ViewModel** quan sát một `Flow` từ **Jetpack DataStore**, cập nhật UI qua `StateFlow` và dùng các giao dịch `edit` hoặc `updateData` để thay đổi cấu hình một cách an toàn.

Nhưng có hai vấn đề dễ bị bỏ qua: **nhiều coroutine có thể cùng sửa một tùy chọn**, và **đọc dữ liệu từ tệp có thể thất bại**. Nếu tự thực hiện “đọc → tính giá trị mới → ghi” ở hai thao tác riêng, các cập nhật có thể mất nhau. Nếu bắt mọi lỗi đọc rồi trả về dữ liệu mặc định mà không thông báo, giao diện có thể đánh lừa người dùng rằng tùy chọn đã được tải hoặc khôi phục thành công.

Bài **“Cập nhật tùy chọn nguyên tử và xử lý lỗi đọc”** thuộc chương **DataStore và tệp**, trong lộ trình **ANDROID_APPLICATION_DEVELOPMENT**. Ta xây dựng một màn **Cài đặt** cho ứng dụng ghi chú dùng **Jetpack Compose**, **ViewModel**, **Preferences DataStore**; đối chiếu với **Proto DataStore** và vai trò của **Room/WorkManager** trong kiến trúc offline-first.

> **Hai bất biến quan trọng:** (1) Một thay đổi phụ thuộc giá trị trước đó phải được tính **bên trong** `edit { }` hoặc `updateData { }`, không chụp giá trị trước ở ngoài rồi ghi lại sau. (2) Lỗi đọc phải trở thành **trạng thái có nghĩa** hoặc được xử lý theo chính sách khôi phục rõ ràng; không giả làm kết quả đọc thành công.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Chọn đúng **Preferences DataStore**, **Proto DataStore**, **Room** hoặc tệp tùy theo cấu trúc và nhu cầu dữ liệu.
2. Tạo **một DataStore instance cho một tệp** trong phạm vi sử dụng phù hợp.
3. Khai báo khóa Preferences, đọc dữ liệu bằng `data: Flow<Preferences>` và ánh xạ thành domain model.
4. Sử dụng `edit` để thay đổi **một hoặc nhiều khóa nguyên tử**, kể cả cập nhật kiểu read-modify-write.
5. Giải thích vì sao đọc giá trị bằng `first()` rồi `edit` ở thao tác riêng có nguy cơ **lost update**.
6. Phân biệt `IOException`, `CorruptionException`, lỗi lập trình và `CancellationException`.
7. Biểu diễn lỗi đọc trong `SettingsReadState`, tránh báo “đã tải” khi dữ liệu chưa đọc được.
8. Hiểu mặt lợi/hại của fallback `emptyPreferences()` và `ReplaceFileCorruptionHandler`.
9. Dùng `ViewModel + StateFlow + Compose` để hiển thị, thay đổi và retry đọc một cách có chủ đích.
10. Viết kiểm thử DataStore trên tệp riêng, test concurrent edits và fake lỗi đọc/ghi.
11. Hiểu cách dùng `Serializer` và `updateData` trong Proto DataStore.
12. Không dùng DataStore để lưu danh sách ghi chú, tệp lớn, secret hoặc hàng đợi đồng bộ cần quan hệ giao dịch.

## 2. Tình huống: hai thao tác cập nhật đến gần nhau

Giả sử app ghi chú có những tùy chọn:

| Tùy chọn | Ví dụ | Giá trị mặc định khi chưa có khóa |
| --- | --- | --- |
| `themeMode` | `SYSTEM`, `LIGHT`, `DARK` | `SYSTEM` |
| `notificationsEnabled` | `true` / `false` | `true` |
| `textScalePercent` | `80`–`160` | `100` |
| `openCount` | Số lần người dùng **chủ động mở mục** | `0` |

Với `openCount = 10`, hai hành động hoàn thành gần nhau:

- Coroutine A muốn tăng `openCount` thêm 1.
- Coroutine B cũng muốn tăng `openCount` thêm 1.

Kết quả đúng là **12**. Nhưng nếu cả A và B đều đọc giá trị 10 trước khi ghi, cả hai có thể ghi 11 và **mất một lượt**.

```mermaid
sequenceDiagram
    participant A as Coroutine A
    participant B as Coroutine B
    participant S as Tệp tùy chọn
    Note over S: openCount = 10
    A->>S: Đọc 10
    B->>S: Đọc 10
    A->>S: Ghi 11
    B->>S: Ghi 11
    Note over S: Sai: kết quả cuối 11
```

Giải pháp không phải là “thêm `delay`” hoặc “gửi thao tác chậm hơn”. Ta cần **một transaction read-modify-write** để mỗi coroutine thấy kết quả cập nhật đã được commit trước đó.

Một vấn đề thứ hai: nếu tệp DataStore không đọc được do lỗi I/O, UI phải làm gì? Hiển thị tùy chọn mặc định **kèm cảnh báo**, cho người dùng thử đọc lại, hay kích hoạt một quy trình khôi phục dữ liệu được chấp thuận? Những lựa chọn này có ý nghĩa khác nhau và cần được mã hóa rõ ràng.

## 3. Chọn DataStore, Room hay tệp

| Nhu cầu | Giải pháp phù hợp | Vì sao |
| --- | --- | --- |
| Chế độ giao diện, bật thông báo, kích cỡ chữ | **Preferences DataStore** | Tập khóa/giá trị nhỏ, không cần schema protobuf. |
| Một cấu hình được mô hình hóa chặt bằng message | **Proto DataStore** | Dữ liệu có cấu trúc và kiểu do schema quyết định. |
| Danh sách ghi chú, truy vấn theo tài khoản, quan hệ bảng | **Room** | SQL, index, foreign key, transaction nhiều hàng. |
| Outbox đồng bộ, mutation ID, revision, trạng thái pending | **Room** | Cần query/filter/order/transaction với dữ liệu nghiệp vụ. |
| Ảnh/tệp export, nội dung lớn cần streaming | **Tệp hoặc storage API phù hợp** | Không đẩy payload lớn vào Preferences. |
| Token, khóa hoặc thông tin bảo mật nhạy cảm | **Lưu trữ theo threat model/bảo mật phù hợp** | DataStore mặc định không tự mã hóa hay thay thế Android Keystore. |

**DataStore** là một cơ chế lưu trữ bất đồng bộ, có `Flow` để đọc dữ liệu và API cập nhật có tính giao dịch đối với **một đối tượng dữ liệu của store đó**. Nó không phải một cơ sở dữ liệu quan hệ thay thế Room.

### 3.1. Preferences và Proto khác nhau ra sao?

- **Preferences DataStore**: các khóa typed như `stringPreferencesKey`, `booleanPreferencesKey`, `intPreferencesKey`; mỗi lần `edit` nhận một `MutablePreferences` dùng trong transaction.
- **Proto DataStore**: lưu một message có schema; `updateData` nhận đối tượng hiện tại và trả về **đối tượng mới**.
- Cả hai đều cung cấp `Flow`, cập nhật suspend và cơ chế xử lý lỗi đọc.
- Cả hai đều cần chính sách singleton/process phù hợp và không nên dùng làm hệ thống cơ sở dữ liệu bảng.

Lựa chọn trong bài là **Preferences DataStore** vì màn Cài đặt nhỏ và có các key độc lập. Phần Proto sẽ minh họa cách chuyển mô hình khi cấu hình phức tạp hơn.

## 4. Cách DataStore thực hiện cập nhật nguyên tử

Một thao tác `edit` có dạng:

```kotlin
dataStore.edit { preferences ->
    val old = preferences[OPEN_COUNT] ?: 0
    preferences[OPEN_COUNT] = old + 1
}
```

Điểm quyết định: **đọc và sửa nằm trong cùng lambda của `edit`**. DataStore điều phối các cập nhật để việc đọc-sửa-ghi của transaction không bị các `edit` khác trên cùng store chen vào giữa theo cách gây lost update.

```mermaid
sequenceDiagram
    participant A as Coroutine A
    participant DS as DataStore
    participant B as Coroutine B
    Note over DS: openCount = 10
    A->>DS: edit { đọc 10; ghi 11 }
    DS-->>A: Commit revision mới
    B->>DS: edit { đọc 11; ghi 12 }
    DS-->>B: Commit revision mới
    Note over DS: Đúng: openCount = 12
```

**Phạm vi bảo đảm:** DataStore thực hiện transaction cho dữ liệu thuộc **một DataStore instance/store** theo các quy tắc sử dụng của thư viện. Không suy rộng thành “cập nhật Room và DataStore cùng nguyên tử”; đó là **hai hệ thống lưu trữ khác nhau**.

### 4.1. Một transaction có thể đổi nhiều khóa

Nếu người dùng chọn theme tối và cỡ chữ 120% cùng lúc:

```kotlin
dataStore.edit { preferences ->
    preferences[THEME_MODE] = "DARK"
    preferences[TEXT_SCALE_PERCENT] = 120
}
```

Hai thay đổi ở cùng một transaction, tránh trạng thái một key được commit thành công còn key còn lại bị bỏ giữa quá trình cập nhật. Tuy nhiên, nếu UI cần các thay đổi tách biệt theo mỗi sự kiện của người dùng, không cần gom chúng vào một transaction lớn tùy tiện.

### 4.2. Không thực hiện I/O phức tạp bên trong edit

Phản ví dụ:

```kotlin
// Sai hướng: transaction phụ thuộc HTTP call.
dataStore.edit { preferences ->
    val remote = api.fetchSettings()
    preferences[THEME_MODE] = remote.theme
}
```

`edit` là một suspend API nhưng lambda là transaction cần chạy nhanh, có thể giữ các cập nhật khác phải chờ. Không gọi mạng, đợi người dùng hoặc xử lý file lớn trong block. Hãy chuẩn bị dữ liệu đầu vào **trước**, rồi chỉ đọc/sửa các khóa cần thiết bên trong transaction.

## 5. Cấu hình Preferences DataStore đúng phạm vi

### 5.1. Khai báo singleton bằng Context extension delegate

Trong ứng dụng Android, cách cấu hình phổ biến:

```kotlin
import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.preferencesDataStore

val Context.settingsDataStore: DataStore<Preferences> by
    preferencesDataStore(
        name = "user_settings"
    )
```

Đặt extension này ở **top level** của một file Kotlin trong dự án thực tế, không khai báo lại bên trong Composable hoặc tạo mỗi lần click.

**Quan trọng:** DataStore không cho phép nhiều instance *SingleProcess* cùng hoạt động cho **một tệp** trong cùng process. Một lỗi thường gặp là mỗi Repository tự gọi một factory tạo DataStore với cùng file name; nó có thể gây lỗi truy cập hoặc vi phạm nguyên tắc quản lý instance.

Nếu ứng dụng thật có nhiều Android process cùng cần truy cập một file DataStore, hãy sử dụng cơ chế **MultiProcess DataStore** tương ứng theo tài liệu, và **không kết hợp SingleProcess/MultiProcess trên cùng tệp**. Bài này giả định một process.

### 5.2. Dependency trong build

Một cấu hình version catalog mang tính minh họa:

```kotlin
dependencies {
    implementation(libs.androidx.datastore.preferences)

    implementation(libs.androidx.lifecycle.viewmodel.ktx)
    implementation(libs.androidx.lifecycle.runtime.compose)

    implementation(platform(libs.androidx.compose.bom))
    implementation(libs.androidx.compose.material3)
}
```

Các alias `libs.*` chỉ là ví dụ. Dự án cần định nghĩa phiên bản **AndroidX DataStore**, Compose BOM, Kotlin, AGP tương thích; nếu dùng Proto còn phải có protobuf code generation/plugin và serializer. Không cần thêm Room chỉ để lưu ba tùy chọn giao diện.

### 5.3. Inject DataStore vào Repository, đừng truyền Context khắp UI

```kotlin
class SettingsRepository(
    private val dataStore: DataStore<Preferences>
) {
    // Các hàm ở phần tiếp theo.
}
```

Ở composition root / dependency injection có thể cung cấp:

```kotlin
val repository = SettingsRepository(
    applicationContext.settingsDataStore
)
```

Đây là ví dụ khởi tạo ở boundary ứng dụng. Không đặt dòng này trong thân `@Composable` nếu nó khiến repository bị tạo lại không có chủ đích. Trong production, cung cấp repository qua DI/factory với lifecycle rõ ràng.

## 6. Khai báo keys và model cài đặt

### 6.1. Keys có kiểu tường minh

```kotlin
import androidx.datastore.preferences.core.booleanPreferencesKey
import androidx.datastore.preferences.core.intPreferencesKey
import androidx.datastore.preferences.core.stringPreferencesKey

internal object SettingsKeys {
    val THEME_MODE =
        stringPreferencesKey("theme_mode")

    val NOTIFICATIONS =
        booleanPreferencesKey("notifications_enabled")

    val TEXT_SCALE =
        intPreferencesKey("text_scale_percent")

    val OPEN_COUNT =
        intPreferencesKey("open_count")
}
```

Key name nên ổn định qua các bản cập nhật. Nếu đổi tên `"theme_mode"` thành `"app_theme"` mà không di chuyển dữ liệu, lần đọc mới sẽ không tìm thấy key cũ và có thể rơi về giá trị mặc định.

### 6.2. Domain model có default rõ ràng

```kotlin
enum class ThemeMode {
    SYSTEM,
    LIGHT,
    DARK
}

data class AppSettings(
    val themeMode: ThemeMode = ThemeMode.SYSTEM,
    val notificationsEnabled: Boolean = true,
    val textScalePercent: Int = 100,
    val openCount: Int = 0
)
```

Đây là **model dùng trong ứng dụng**, khác với `Preferences` của DataStore. Compose chỉ cần quan tâm `AppSettings`, không phải chuỗi key hoặc API lưu file.

### 6.3. Ánh xạ Preferences sang AppSettings

```kotlin
import androidx.datastore.preferences.core.Preferences

fun Preferences.toAppSettings(): AppSettings {
    val rawTheme =
        this[SettingsKeys.THEME_MODE]

    val parsedTheme = ThemeMode.values()
        .firstOrNull { it.name == rawTheme }
        ?: ThemeMode.SYSTEM

    return AppSettings(
        themeMode = parsedTheme,
        notificationsEnabled =
            this[SettingsKeys.NOTIFICATIONS] ?: true,
        textScalePercent = (
            this[SettingsKeys.TEXT_SCALE] ?: 100
        ).coerceIn(80, 160),
        openCount =
            (this[SettingsKeys.OPEN_COUNT] ?: 0)
                .coerceAtLeast(0)
    )
}
```

Giá trị mặc định ở đây dành cho **key chưa được ghi**, hoặc dữ liệu key có nội dung không còn phù hợp với model hiện tại. Nó **khác hoàn toàn** với trường hợp **không đọc được toàn bộ file**: lỗi đọc cần một chính sách riêng, không tự gộp vào “chưa có key”.

Nếu phát hiện giá trị sai do một phiên bản cũ hoặc data migration, có thể log/telemetry không nhạy cảm và thiết kế sửa dữ liệu theo quy trình, thay vì tự động ghi mặc định vào tệp trong quá trình mapping UI.

## 7. Phản ví dụ lost update: đọc ngoài rồi mới ghi

Đoạn sau **không** bảo vệ cập nhật cạnh tranh:

```kotlin
suspend fun incrementWrong(
    dataStore: DataStore<Preferences>
) {
    // Đọc một snapshot trước, ngoài transaction.
    val oldCount = dataStore.data.first()[
        SettingsKeys.OPEN_COUNT
    ] ?: 0

    val newCount = oldCount + 1

    // Đến đây có thể đã có coroutine khác ghi.
    dataStore.edit { preferences ->
        preferences[SettingsKeys.OPEN_COUNT] = newCount
    }
}
```

Giả sử hai coroutine cùng chạy:

| Thời điểm | A | B | Dữ liệu được lưu |
| --- | --- | --- | --- |
| 1 | Đọc 10 | | 10 |
| 2 | | Đọc 10 | 10 |
| 3 | Tính 11 | Tính 11 | 10 |
| 4 | Ghi 11 bằng `edit` | | 11 |
| 5 | | Ghi 11 bằng `edit` | **11 (sai)** |

Ở đây **cả hai lần `edit` đều là transaction**, nhưng phần tính toán dựa trên giá trị cũ xảy ra **ngoài transaction**. Nguyên tử của lệnh ghi riêng lẻ không cứu được một phép read-modify-write bị tách đôi.

### 7.1. Cách đúng: đọc và tăng bên trong edit

```kotlin
suspend fun incrementCorrect(
    dataStore: DataStore<Preferences>
) {
    dataStore.edit { preferences ->
        val current =
            preferences[SettingsKeys.OPEN_COUNT] ?: 0

        require(current < Int.MAX_VALUE) {
            "Bộ đếm đã đạt giới hạn"
        }

        preferences[SettingsKeys.OPEN_COUNT] =
            current + 1
    }
}
```

Hai lần gọi thành công nối tiếp trên cùng DataStore:

- A: `10 → 11`;
- B: `11 → 12`.

Không cần `synchronized` hoặc tạo một mutex riêng chỉ để bọc `edit` cho cùng DataStore. Nếu có logic nghiệp vụ yêu cầu thứ tự toàn cục **giữa nhiều cơ sở dữ liệu, process hoặc server**, transaction của một file DataStore chưa đủ; cần thiết kế giao dịch ở tầng tương ứng.

## 8. Repository: các phép cập nhật nguyên tử

Bổ sung vào `SettingsRepository` đã giới thiệu:

```kotlin
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.edit

class SettingsRepository(
    private val dataStore: DataStore<Preferences>
) {
    suspend fun setTheme(mode: ThemeMode) {
        dataStore.edit { preferences ->
            preferences[SettingsKeys.THEME_MODE] =
                mode.name
        }
    }

    suspend fun setNotifications(
        enabled: Boolean
    ) {
        dataStore.edit { preferences ->
            preferences[SettingsKeys.NOTIFICATIONS] =
                enabled
        }
    }

    suspend fun toggleNotifications(): Boolean {
        val updated = dataStore.edit { preferences ->
            val current =
                preferences[SettingsKeys.NOTIFICATIONS]
                    ?: true

            preferences[SettingsKeys.NOTIFICATIONS] =
                !current
        }

        return updated[SettingsKeys.NOTIFICATIONS]
            ?: true
    }

    suspend fun updateDisplaySettings(
        theme: ThemeMode,
        textScalePercent: Int
    ) {
        require(textScalePercent in 80..160)

        dataStore.edit { preferences ->
            preferences[SettingsKeys.THEME_MODE] =
                theme.name
            preferences[SettingsKeys.TEXT_SCALE] =
                textScalePercent
        }
    }

    suspend fun incrementOpenCount(): Int {
        val updated = dataStore.edit { preferences ->
            val old =
                preferences[SettingsKeys.OPEN_COUNT] ?: 0

            require(old < Int.MAX_VALUE) {
                "Bộ đếm đã đạt giới hạn"
            }

            preferences[SettingsKeys.OPEN_COUNT] =
                old + 1
        }

        return checkNotNull(
            updated[SettingsKeys.OPEN_COUNT]
        )
    }
}
```

**Chú ý:** Đây là cách ghép các phương thức vào **một** class `SettingsRepository`; không khai báo thêm một class trùng tên song song với class ở phần 5. Tất cả thao tác `edit` đều là `suspend`; caller nên gọi từ ViewModel/use case hoặc coroutine phù hợp.

### 8.1. set và toggle có ngữ nghĩa khác nhau

- `setNotifications(false)`: yêu cầu trạng thái cuối là **false**. Gọi hai lần vẫn muốn false.
- `toggleNotifications()`: yêu cầu **đảo trạng thái mỗi lần gọi**. Hai sự kiện toggle liên tiếp trả về giá trị ban đầu.
- `incrementOpenCount()`: mỗi sự kiện có ý nghĩa làm bộ đếm tăng đúng một lần.

Đừng dùng `toggleNotifications()` cho callback `Switch(onCheckedChange = { checked -> ... })` nếu callback đã cung cấp giá trị mong muốn `checked`. Khi đó nên gọi `setNotifications(checked)`. Hai callback lặp do một tương tác bất thường không nên tự đảo ngược trạng thái vô ý.

### 8.2. Transaction không đồng nghĩa request từ UI có thứ tự người dùng mong muốn

DataStore bảo đảm cập nhật được tuần tự hóa theo cơ chế store, nhưng nếu tạo nhiều coroutine gửi các lệnh `setTheme(LIGHT)` và `setTheme(DARK)` đồng thời, thứ tự commit phụ thuộc thứ tự thực thi mà store nhận, không phải bất kỳ “thời điểm người dùng nghĩ đến” nào.

Nếu sản phẩm cần bảo đảm **ý định cuối cùng luôn thắng** khi nhiều sự kiện xuất phát gần nhau, hãy điều phối sự kiện ở ViewModel, ví dụ serialize action hoặc mô hình hóa trạng thái mong muốn rõ ràng. **Atomic** giải quyết vấn đề ghi nửa chừng và lost update trong transaction; nó không tự giải quyết mọi race condition ở tầng sự kiện.

## 9. Đọc DataStore là Flow, không phải đọc file trực tiếp

DataStore cung cấp:

```kotlin
val settingsData: Flow<Preferences> =
    dataStore.data
```

Thay vì tự đọc byte từ file, Repository chuyển `Preferences` thành `AppSettings` rồi phát ra một trạng thái có nghĩa.

**Không dùng một biến mutable toàn cục làm bộ cache thứ hai** song song với DataStore nếu không có nhu cầu đặc biệt: UI có thể hiển thị giá trị cache khác với giá trị đã commit, nhất là sau lỗi ghi hoặc process recreation.

### 9.1. Một lần đọc thành công khác với lỗi đọc

Hai tình huống:

```text
Tình huống A:
Tệp đọc thành công, không có key theme_mode
→ Hợp lệ: dùng mặc định SYSTEM.

Tình huống B:
Đọc tệp thất bại vì IOException
→ Không biết theme_mode thực sự đang lưu gì.
→ Không nên khẳng định người dùng đã chọn SYSTEM.
```

Để tránh nhập nhằng, tạo state:

```kotlin
sealed interface SettingsReadState {
    data object Loading : SettingsReadState

    data class Ready(
        val settings: AppSettings
    ) : SettingsReadState

    data class ReadFailure(
        val message: String
    ) : SettingsReadState
}
```

`Loading` nghĩa chưa có dữ liệu đầu tiên. `Ready` nghĩa đã lấy được dữ liệu hợp lệ (gồm defaults cho key thiếu). `ReadFailure` nghĩa không thể xác nhận cấu hình đã lưu.

### 9.2. Phân biệt lỗi có thể xử lý và lỗi cần báo lại

Những lỗi cần nhận diện:

| Loại | Ví dụ | Hướng xử lý |
| --- | --- | --- |
| `IOException` thông thường | Không đọc được file do storage/I/O. | Báo lỗi đọc; cho thử lại có kiểm soát hoặc fallback tạm có nhãn. |
| `CorruptionException` | Nội dung không giải mã đúng định dạng DataStore. | Khôi phục theo chính sách có chủ đích, không tự coi là key thiếu. |
| `CancellationException` | ViewModel/collector bị hủy. | Truyền cancellation lên, không biến thành “tệp lỗi”. |
| `SecurityException` hoặc lỗi quyền/thiết lập | Ranh giới lưu trữ không hợp lệ. | Xử lý đúng nguyên nhân; không mặc nhiên reset file. |
| Lỗi lập trình trong mapper | Sai assumptions, parsing không được phòng vệ. | Sửa code hoặc xử lý domain invalid value; không gọi là lỗi I/O. |

**Lưu ý về kế thừa exception:** `CorruptionException` của DataStore có quan hệ với lỗi I/O, vì vậy nếu chính sách muốn xử lý riêng nội dung hỏng thì phải kiểm tra `CorruptionException` **trước** nhánh `IOException`.

## 10. Repository đọc an toàn: không che lỗi thành mặc định

Đây là phần đọc bổ sung vào cùng `SettingsRepository`:

```kotlin
import androidx.datastore.core.CorruptionException
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import java.io.IOException

val settingsState: Flow<SettingsReadState> =
    dataStore.data
        .map<Preferences, SettingsReadState> { prefs ->
            SettingsReadState.Ready(
                prefs.toAppSettings()
            )
        }
        .catch { error ->
            when (error) {
                is CancellationException ->
                    throw error

                is CorruptionException ->
                    emit(
                        SettingsReadState.ReadFailure(
                            "Dữ liệu tùy chọn bị hỏng"
                        )
                    )

                is IOException ->
                    emit(
                        SettingsReadState.ReadFailure(
                            "Không đọc được tùy chọn trên thiết bị"
                        )
                    )

                else ->
                    throw error
            }
        }
```

Đoạn code là **thuộc tính của class `SettingsRepository`**, không phải mã top-level tự tham chiếu `dataStore`. Khi ghép vào class, giữ lại các import liên quan và chỉ một thuộc tính `settingsState`.

### 10.1. Vì sao catch nằm sau map?

`catch` bắt exception ở **upstream** của Flow. `map` ở đây chỉ chuyển đổi `Preferences` sang model. Khi gắn `catch` sau `map`, lỗi đọc từ `dataStore.data` có thể được chuyển thành `ReadFailure`.

**Nhưng:** `catch` sau `map` cũng có thể nhìn thấy exception phát sinh từ chính mapper. Vì vậy cần phân loại chặt chẽ và **ném lại lỗi không dự kiến**, không bắt mọi `Throwable` rồi phát `Ready(AppSettings())`.

### 10.2. catch emit lỗi rồi kết thúc, không tự hồi phục vô hạn

Khi `dataStore.data` ném lỗi, nhánh `catch` phát một `ReadFailure` rồi **kết thúc lần collect đó**. Nó không tự đảm bảo vài giây sau sẽ đọc lại. Nếu UI có nút “Thử lại”, phải **tạo lại việc collect** hoặc dùng một cơ chế retry có giới hạn ở tầng Repository/ViewModel.

Ví dụ `retryWhen` có thể được dùng cho lỗi I/O tạm thời, nhưng phải tránh thử vô hạn và nên phân biệt `CorruptionException`. Với một lỗi đọc lặp đi lặp lại do file hỏng, retry liên tục có thể làm hao tài nguyên và che mất nhu cầu khôi phục có chủ đích.

### 10.3. Không tự ghi mặc định vào file sau ReadFailure

Nếu Repository không đọc được tệp nhưng app lập tức gọi:

```kotlin
// Sai hướng nếu tự làm vì vừa gặp lỗi đọc:
dataStore.edit { prefs ->
    prefs[SettingsKeys.THEME_MODE] = "SYSTEM"
}
```

thì thao tác ghi có thể cũng thất bại; nếu vượt qua một trạng thái chưa rõ bằng cơ chế reset tệp khác, người dùng có nguy cơ mất tùy chọn cũ. Chính sách hợp lý là **cho thấy lỗi, không tuyên bố đã khôi phục**, sau đó cho retry hoặc mở luồng khôi phục được sản phẩm quyết định.

## 11. Fallback emptyPreferences: khi nào được, khi nào không?

Nhiều ví dụ DataStore đơn giản dùng:

```kotlin
import androidx.datastore.preferences.core.emptyPreferences

val preferencesFlow: Flow<Preferences> =
    dataStore.data.catch { error ->
        if (error is IOException) {
            emit(emptyPreferences())
        } else {
            throw error
        }
    }
```

Cách này có lợi: UI vẫn có thể hiện các mặc định khi không đọc được tệp. Nhưng có hai nhược điểm lớn nếu triển khai không cân nhắc:

1. **Không phân biệt được “tệp thực sự trống” với “đọc lỗi”** ở tầng nhận, nếu chỉ phát `Preferences`.
2. `CorruptionException` có thể bị bắt bởi nhánh `IOException`, khiến dữ liệu hỏng bị trình bày như chưa thiết lập gì.

### 11.1. Nếu chọn fallback, hãy giữ metadata lỗi

Một thiết kế an toàn hơn có thể trả:

```kotlin
sealed interface SettingsSnapshot {
    data class Loaded(
        val value: AppSettings
    ) : SettingsSnapshot

    data class TemporaryFallback(
        val value: AppSettings,
        val reason: String
    ) : SettingsSnapshot
}
```

Khi `IOException` (không phải corruption) xảy ra, có thể phát `TemporaryFallback(AppSettings(), "Không đọc được tùy chọn")` để ứng dụng vẫn render một giao diện sử dụng được, **nhưng phải báo rằng đây chỉ là giá trị tạm**. Không cho UI hiện “Đã lưu tùy chọn” hoặc lặng lẽ ghi ngược fallback vào DataStore.

### 11.2. Fallback không phải khôi phục file

Phát `emptyPreferences()` trong Flow **không xóa hoặc sửa file trên đĩa**. Nó chỉ là một giá trị thay thế cho collector. Nếu đọc vẫn lỗi, việc retry sau đó có thể tiếp tục lỗi. Đừng gọi “đã sửa DataStore” chỉ vì UI đã hiển thị mặc định.

**Khuyến nghị của bài:** Đối với màn Cài đặt cần phản ánh sự thật về dữ liệu, dùng `SettingsReadState.ReadFailure` là minh bạch nhất. Chỉ chọn fallback tạm thời nếu sản phẩm có yêu cầu **degraded mode** và đã định nghĩa nhãn/giới hạn thao tác rõ ràng.

## 12. CorruptionException và chính sách khôi phục dữ liệu

`CorruptionException` thường xảy ra khi nội dung lưu không thể được giải mã theo định dạng/serializer của DataStore. Nó **không phải** tín hiệu rằng “người dùng chưa có tùy chọn”. Với **Proto DataStore**, serializer phải chuyển lỗi định dạng protobuf phù hợp thành `CorruptionException`; với Preferences DataStore, thư viện có cơ chế đọc/ghi định dạng riêng.

### 12.1. ReplaceFileCorruptionHandler không nên dùng tùy tiện

DataStore hỗ trợ một **corruption handler** có thể thay dữ liệu lỗi bằng giá trị mới. Với Preferences DataStore, một cấu hình minh họa:

```kotlin
import androidx.datastore.preferences.core.emptyPreferences
import androidx.datastore.core.handlers.ReplaceFileCorruptionHandler

val Context.settingsDataStore: DataStore<Preferences> by
    preferencesDataStore(
        name = "user_settings",
        corruptionHandler = ReplaceFileCorruptionHandler {
            emptyPreferences()
        }
    )
```

**Đây là chiến lược reset mất dữ liệu tùy chọn**, không phải giải pháp mặc định bắt buộc. Khi handler được sử dụng và thành công, file bị hỏng được thay bằng dữ liệu mới; các giá trị tùy chọn cũ có thể không còn. Không tự áp dụng cho dữ liệu có giá trị lớn hoặc không thể tái tạo.

Đoạn trên là **một cấu hình thay thế** cho extension delegate ở phần 5. Không khai báo đồng thời **hai** `Context.settingsDataStore` trong cùng dự án.

### 12.2. Khi nào được phép tự reset?

Cần xem xét:

- Tùy chọn có thể tái tạo an toàn từ mặc định không?
- Có giá trị nào là dữ liệu người dùng cần giữ hoặc có ý nghĩa bảo mật?
- Có backup hoặc cách phục hồi theo tài khoản không?
- Có yêu cầu audit/telemetry để phát hiện corruption?
- Người dùng cần được thông báo rằng cấu hình đã được đặt lại không?

Một app có thể reset các tùy chọn màu sắc đơn giản nhưng **không nên áp dụng cùng chính sách** cho ghi chú, bản nháp quan trọng hay token bảo mật.

### 12.3. Không dùng catch IOException để im lặng “chữa corruption”

Nếu đã chọn corruption handler, hãy xem đó là một quyết định **cấp storage**. Nếu handler không được bật hoặc thất bại, tầng quan sát phải phân biệt lỗi đọc và corruption để người dùng nhận phản hồi phù hợp. Hãy ghi nhận nguyên nhân kỹ thuật theo cách không lộ nội dung file hoặc secret vào log.

## 13. ViewModel: tải, thay đổi và thử đọc lại

Compose không nên gọi `DataStore.edit` trực tiếp từ màn hình. ViewModel có thể sở hữu các ý định của người dùng, còn Repository chịu trách nhiệm lưu và phân loại lỗi.

### 13.1. StateFlow của màn cài đặt

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.ExperimentalCoroutinesApi
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.stateIn
import kotlinx.coroutines.flow.update
import kotlinx.coroutines.launch
import java.io.IOException

@OptIn(ExperimentalCoroutinesApi::class)
class SettingsViewModel(
    private val repository: SettingsRepository
) : ViewModel() {

    private val readGeneration =
        MutableStateFlow(0)

    val settingsState: StateFlow<SettingsReadState> =
        readGeneration
            .flatMapLatest {
                repository.settingsState
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = SettingsReadState.Loading
            )

    private val _writeError =
        MutableStateFlow<String?>(null)

    val writeError: StateFlow<String?> =
        _writeError.asStateFlow()

    fun retryRead() {
        readGeneration.update { it + 1 }
    }

    fun setTheme(mode: ThemeMode) {
        performWrite {
            repository.setTheme(mode)
        }
    }

    fun setNotifications(enabled: Boolean) {
        performWrite {
            repository.setNotifications(enabled)
        }
    }

    fun updateDisplay(
        theme: ThemeMode,
        scalePercent: Int
    ) {
        performWrite {
            repository.updateDisplaySettings(
                theme,
                scalePercent
            )
        }
    }

    private fun performWrite(
        action: suspend () -> Unit
    ) {
        viewModelScope.launch {
            _writeError.value = null

            try {
                action()
                // Không tự gán settingsState = Ready(...).
                // DataStore Flow sẽ phát dữ liệu sau commit.
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: IOException) {
                _writeError.value =
                    "Không lưu được tùy chọn trên thiết bị"
            } catch (error: Exception) {
                _writeError.value =
                    "Không thể cập nhật tùy chọn"
            }
        }
    }
}
```

`readGeneration` tăng khi người dùng bấm **Thử đọc lại**. `flatMapLatest` bắt đầu một lần collect mới của `repository.settingsState`; lần đọc bị lỗi trước đó đã kết thúc. Điều này chỉ có ý nghĩa nếu DataStore và điều kiện I/O cho phép đọc lại; **không đảm bảo lỗi sẽ tự hết**.

### 13.2. Vì sao không cập nhật UI lạc quan một cách mù quáng?

Giả sử người dùng chọn theme tối:

1. Compose gửi `setTheme(DARK)`.
2. ViewModel gọi Repository.
3. DataStore `edit` thực hiện transaction.
4. Sau khi commit, `dataStore.data` phát dữ liệu mới.
5. `StateFlow` cập nhật UI với `Ready(themeMode = DARK)`.

Nếu ghi thất bại tại bước 3, **UI không nên khẳng định đã lưu DARK** chỉ vì người dùng nhấn nút. Có thể thiết kế optimistic UI khi cần, nhưng phải có rollback và trạng thái pending/error riêng.

### 13.3. Retry đọc không đồng nghĩa retry ghi

- **Retry đọc:** tạo lần collect mới sau `ReadFailure`.
- **Retry ghi:** xem nội dung người dùng muốn ghi, sự kiện có lặp không, trạng thái dữ liệu hiện tại và nguyên nhân thất bại.

Ví dụ nhấn một lần `toggleNotifications()`, write bị lỗi, rồi tự động gọi toggle lại sau một thay đổi khác có thể đảo trạng thái không mong muốn. Với thao tác đặt trạng thái, API `setNotifications(enabled)` mô tả ý định cuối rõ hơn `toggle`.

## 14. Compose UI: phản ánh đúng trạng thái và lỗi

Màn hình nhận `SettingsReadState` và callback. Khi lỗi đọc, không hiển thị Switch như đã lấy được tùy chọn thật.

### 14.1. Màn hình đầy đủ cho ba trạng thái đọc

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Switch
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun SettingsContent(
    state: SettingsReadState,
    writeError: String?,
    onRetryRead: () -> Unit,
    onThemeChange: (ThemeMode) -> Unit,
    onNotificationsChange: (Boolean) -> Unit
) {
    Column(
        modifier = Modifier.padding(16.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Text("Cài đặt ứng dụng")

        when (state) {
            SettingsReadState.Loading -> {
                CircularProgressIndicator()
                Text("Đang đọc tùy chọn")
            }

            is SettingsReadState.ReadFailure -> {
                Text(state.message)
                TextButton(onClick = onRetryRead) {
                    Text("Thử đọc lại")
                }
            }

            is SettingsReadState.Ready -> {
                Text(
                    "Chế độ hiện tại: " +
                        state.settings.themeMode.name
                )

                Button(
                    onClick = {
                        onThemeChange(ThemeMode.DARK)
                    }
                ) {
                    Text("Dùng giao diện tối")
                }

                Button(
                    onClick = {
                        onThemeChange(ThemeMode.SYSTEM)
                    }
                ) {
                    Text("Theo hệ thống")
                }

                Text("Cho phép thông báo")

                Switch(
                    checked =
                        state.settings.notificationsEnabled,
                    onCheckedChange =
                        onNotificationsChange
                )

                Text(
                    "Cỡ chữ: " +
                        state.settings.textScalePercent +
                        "%"
                )
            }
        }

        writeError?.let { message ->
            Text(message)
        }
    }
}
```

Các chuỗi hiển thị được hardcode để ví dụ dễ đọc; sản phẩm thật nên dùng string resources, hỗ trợ TalkBack, localization và chế độ font lớn.

**UI đọc lỗi:** `ReadFailure` hiển thị thông báo + nút thử lại, **không hiển thị nội dung Ready mặc định**. Nếu chọn UX degraded mode thay thế, UI phải gắn nhãn rõ “Đang dùng mặc định tạm thời” và có chính sách lưu/cảnh báo riêng.

### 14.2. Route thu thập StateFlow theo lifecycle

```kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun SettingsRoute(
    viewModel: SettingsViewModel
) {
    val state by viewModel.settingsState
        .collectAsStateWithLifecycle()

    val writeError by viewModel.writeError
        .collectAsStateWithLifecycle()

    SettingsContent(
        state = state,
        writeError = writeError,
        onRetryRead = viewModel::retryRead,
        onThemeChange = viewModel::setTheme,
        onNotificationsChange =
            viewModel::setNotifications
    )
}
```

ViewModel phải được tạo bằng factory/DI phù hợp với `ViewModelStoreOwner`, không gọi constructor tùy tiện mỗi khi recomposition. `collectAsStateWithLifecycle` giúp UI quan sát trạng thái khi lifecycle cho phép.

### 14.3. Không ghi DataStore ngay trong thân Composable

Phản ví dụ:

```kotlin
@Composable
fun BadSettingsScreen(
    repository: SettingsRepository
) {
    // Sai: không được gọi suspend edit ở đây,
    // cũng không khởi tạo coroutine mỗi recomposition
    // chỉ vì UI được vẽ lại.
    Text("Cài đặt")
}
```

Thao tác lưu chỉ nên phát sinh từ sự kiện người dùng, use case hoặc effect có điều kiện được thiết kế rõ. **Recomposition không phải một event nghiệp vụ**.

## 15. Lỗi ghi: một transaction thất bại có nghĩa gì?

`edit` và `updateData` là các suspend API có thể ném exception khi đọc hoặc ghi dữ liệu không thành công.

Khi `edit` thất bại:

- Caller **không được giả định** thay đổi đã được commit.
- Không hiển thị thông báo “Đã lưu” chỉ dựa trên việc đã gọi hàm.
- Thông báo có thể cho người dùng thử lại, nhưng phải xem tính chất của thao tác.
- Không đọc/ghi trực tiếp file của DataStore từ code khác để “sửa” khi transaction chưa hoàn tất.

DataStore thiết kế cập nhật có tính giao dịch. Nếu một transaction thất bại, không nên có trạng thái trung gian nửa key cũ, nửa key mới như hai lần ghi độc lập. Tuy vậy, việc thiết bị hỏng bộ nhớ hoặc lỗi hệ thống sâu không biến thành bảo đảm mọi dữ liệu luôn còn; cần chiến lược lưu trữ và backup phù hợp.

### 15.1. Đừng nuốt CancellationException

Một hàm sai:

```kotlin
suspend fun updateBadly(
    repository: SettingsRepository
) {
    try {
        repository.setTheme(ThemeMode.DARK)
    } catch (error: Exception) {
        // Sai: có thể nuốt CancellationException.
    }
}
```

Một hàm đúng về cancellation:

```kotlin
suspend fun updateSafely(
    repository: SettingsRepository
): Boolean {
    return try {
        repository.setTheme(ThemeMode.DARK)
        true
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (error: IOException) {
        false
    }
}
```

`false` ở đây chỉ biểu thị thao tác **không được xác nhận thành công** bởi caller, không có nghĩa nên lập tức xóa dữ liệu cũ.

### 15.2. Đừng đưa truy vấn Room vào cùng edit rồi gọi là transaction chung

Ví dụ:

```kotlin
dataStore.edit {
    // Đừng làm như transaction DataStore này
    // bao trùm cả DAO và mạng.
    // noteDao.insert(...)
    // api.upload(...)
}
```

DataStore không cung cấp một ACID transaction **xuyên cả DataStore, Room và server**. Nếu nghiệp vụ cần “ghi ghi chú và mutation đồng bộ cùng lúc”, nên dùng **Room transaction** cho các bảng liên quan và WorkManager để đưa mutation tới server, không phụ thuộc vào transaction của Preferences.

## 16. Proto DataStore: updateData nguyên tử theo message

Khi tùy chọn trở nên có cấu trúc, **Proto DataStore** giúp đưa định nghĩa kiểu dữ liệu vào một schema. Nguyên tắc transaction vẫn giống: nhận state hiện tại, tạo state mới trong `updateData`.

### 16.1. Ví dụ schema protobuf

```proto
syntax = "proto3";

option java_package = "org.example.notebooks";
option java_multiple_files = true;

message StoredSettings {
  enum Theme {
    THEME_UNSPECIFIED = 0;
    SYSTEM = 1;
    LIGHT = 2;
    DARK = 3;
  }

  Theme theme = 1;
  bool notifications_enabled = 2;
  int32 text_scale_percent = 3;
}
```

Lưu ý `proto3` có **giá trị mặc định** theo kiểu: enum chưa set thường có giá trị 0, `bool` mặc định false, `int32` mặc định 0. Nếu sản phẩm muốn `notificationsEnabled = true` hay `textScalePercent = 100` khi chưa có dữ liệu, phải quy định rõ cách phân biệt giá trị chưa được thiết lập và giá trị được người dùng đặt, ví dụ thêm enum/field presence hoặc dùng mapping/migration có ý nghĩa.

### 16.2. Serializer

Ví dụ giả định đã sinh class `StoredSettings` từ schema ở trên:

```kotlin
import androidx.datastore.core.CorruptionException
import androidx.datastore.core.Serializer
import com.google.protobuf.InvalidProtocolBufferException
import java.io.InputStream
import java.io.OutputStream
import org.example.notebooks.StoredSettings

object SettingsSerializer : Serializer<StoredSettings> {
    override val defaultValue: StoredSettings =
        StoredSettings.getDefaultInstance()

    override suspend fun readFrom(
        input: InputStream
    ): StoredSettings = try {
        StoredSettings.parseFrom(input)
    } catch (error: InvalidProtocolBufferException) {
        throw CorruptionException(
            "Không giải mã được tùy chọn Proto",
            error
        )
    }

    override suspend fun writeTo(
        t: StoredSettings,
        output: OutputStream
    ) {
        t.writeTo(output)
    }
}
```

Đây là serializer **minh họa**, cần protobuf dependency/compiler và setup DataStore phù hợp. Không coi mọi lỗi từ `InputStream` là corruption: `IOException` do lỗi tệp nên được phép lan truyền để tầng đọc nhận diện và xử lý.

### 16.3. Tạo Proto DataStore một lần

```kotlin
import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.dataStore
import org.example.notebooks.StoredSettings

val Context.protoSettingsDataStore:
    DataStore<StoredSettings> by dataStore(
        fileName = "typed_settings.pb",
        serializer = SettingsSerializer
    )
```

Đây là **một store khác** với Preferences DataStore ở phần 5. Khi triển khai thực tế, chọn một giải pháp lưu cấu hình chính hoặc viết migration rõ ràng giữa chúng. Đừng để hai store cùng tự coi mình là nguồn sự thật của một tùy chọn.

### 16.4. Thay nhiều field trong một updateData

```kotlin
suspend fun updateProtoSettings(
    store: DataStore<StoredSettings>
) {
    store.updateData { current ->
        current.toBuilder()
            .setTheme(StoredSettings.Theme.DARK)
            .setTextScalePercent(120)
            .build()
    }
}
```

`updateData` nhận giá trị **hiện tại của transaction** và trả object mới. Không thay đổi mutable message bên ngoài rồi giữ tham chiếu cho lần khác. Tương tự Preferences `edit`, callback nên chạy nhanh, không gọi HTTP hoặc blocking I/O dài.

### 16.5. Xử lý lỗi đọc Proto

Proto Store cũng phát `Flow<StoredSettings>`. Một serializer báo `CorruptionException` khi format không hợp lệ có thể được xử lý bởi corruption handler (nếu cấu hình) hoặc chuyển sang UI error. **Không tự gán `defaultValue` khi đọc lỗi** nếu sản phẩm cần biết rằng dữ liệu bị mất/không đọc được.

## 17. Migration từ SharedPreferences sang DataStore

Nhiều app Android cũ đã dùng `SharedPreferences`. Khi chuyển sang DataStore, mục tiêu là giữ tùy chọn của người dùng và tránh **hai nguồn ghi** cùng tồn tại quá lâu.

### 17.1. Vấn đề của hai nguồn dữ liệu

Nếu một màn XML cũ ghi:

```kotlin
sharedPreferences.edit()
    .putBoolean("notifications_enabled", false)
    .apply()
```

trong khi màn Compose mới chỉ đọc Preferences DataStore, hai màn có thể hiển thị giá trị khác nhau. Đừng gọi đây là lỗi Compose; nguyên nhân là hai nguồn dữ liệu riêng biệt.

### 17.2. Migration được cấu hình ở lúc tạo store

DataStore có cơ chế `SharedPreferencesMigration` để chuyển các khóa được chọn, tùy API phiên bản DataStore. Một cấu hình minh họa:

```kotlin
val Context.settingsDataStore: DataStore<Preferences> by
    preferencesDataStore(
        name = "user_settings",
        produceMigrations = { context ->
            listOf(
                SharedPreferencesMigration(
                    context = context,
                    sharedPreferencesName = "legacy_settings"
                )
            )
        }
    )
```

Mẫu cần import `SharedPreferencesMigration` tương ứng của Preferences DataStore và sử dụng API phiên bản thư viện đã chọn. **Đây là cấu hình thay thế**, không khai báo đồng thời với delegate ở phần 5 hoặc 12.

Khi migration chạy, cần kiểm thử:

- Có giá trị cũ của theme, notifications và text scale;
- Giá trị đúng được đưa vào DataStore;
- Các khóa không được migration có default có chủ đích;
- Màn hình cũ không tiếp tục ghi vào SharedPreferences sau khi migration;
- Khi migration lỗi, ứng dụng xử lý/ghi nhận tình trạng chứ không tạo cấu hình giả.

Không thực hiện migration bằng cách tự mở file DataStore rồi copy byte; hãy dùng API migration chính thức.

## 18. File storage và giới hạn trách nhiệm của DataStore

DataStore cất dữ liệu vào tệp do thư viện quản lý. Vì thế:

- Không tự tạo `FileInputStream` để đọc file Preferences DataStore.
- Không trực tiếp sửa nội dung bằng `FileOutputStream` trong khi DataStore hoạt động.
- Không dùng cùng một file cho `Preferences DataStore` và `Proto DataStore`.
- Không tạo nhiều instance độc lập cho cùng tệp trong một process.
- Không ghi một JSON lớn nhiều MB vào một `stringPreferencesKey` rồi coi DataStore là file storage tối ưu.

### 18.1. Tệp export ghi chú khác với file tùy chọn

Nếu người dùng xuất ghi chú thành `.txt` hoặc `.pdf`:

- Dữ liệu ghi chú đến từ **Room** hoặc tầng domain;
- File export được viết qua storage API phù hợp;
- Khi chia sẻ sang app khác, dùng `FileProvider`/`content://` URI và quyền tạm thời theo nhu cầu;
- Không đặt toàn bộ nội dung file export vào Preferences DataStore.

**DataStore** phù hợp với metadata/tùy chọn nhỏ như “mặc định xuất PDF” hoặc “cỡ chữ khi đọc”, không phải kho chứa file của ghi chú.

### 18.2. Bí mật và dữ liệu nhạy cảm

DataStore không tự biến dữ liệu thành “encrypted settings”. Đừng ghi trực tiếp access token, refresh token, khóa mã hóa hoặc nội dung nhạy cảm mà không có thiết kế bảo mật phù hợp. Với ứng dụng nhiều tài khoản, cân nhắc nguồn dữ liệu theo account và chính sách logout/đổi account; một tệp Preferences toàn app không tự phân vùng theo người dùng.

## 19. MultiProcess, singleton và phạm vi atomicy

Với một process, cấu hình `preferencesDataStore` top-level là lựa chọn thông thường. Nếu một sản phẩm có process riêng cho Service/Provider cùng truy cập một tệp DataStore, việc dùng nhiều SingleProcess DataStore cho cùng file **không** làm chúng tự đồng bộ transaction.

### 19.1. Quy tắc cho đa process

- Chọn đúng loại DataStore hỗ trợ **multi-process** nếu thật sự cần.
- Mọi nơi truy cập cùng tệp phải dùng cấu hình và cơ chế tương thích.
- Không dùng SingleProcessDataStore và MultiProcessDataStore cho cùng file ở các process khác nhau.
- Kiểm thử cập nhật từ hai process thực tế; test hai coroutine trong một process **không chứng minh** an toàn đa process.
- Chọn Room nếu dữ liệu có quan hệ, cần query hoặc đồng bộ phức tạp; không dùng multi-process preferences để thay cơ sở dữ liệu nghiệp vụ.

### 19.2. Vì sao không nên dùng file name để phân quyền?

Tên file như `user_settings` không tự chứa quyền. Nếu một app dùng cùng store cho account A và B, giá trị trong tệp vẫn có thể ảnh hưởng nhau. Với tùy chọn cá nhân theo account, model có thể lưu phân vùng rõ hoặc có một strategy riêng cho từng tài khoản; cần tránh tạo store động vô hạn và quản lý lifecycle, cleanup, cache và privacy theo chính sách thật.

**Đừng tự đặt tên file theo email** rồi xem đó là ranh giới bảo mật. Email có thể đổi và file không tự được bảo vệ khỏi code đang chạy với quyền ứng dụng.

## 20. Test DataStore thật với tệp test độc lập

DataStore Preferences không có API in-memory mặc định tương đương Room in-memory database. Để kiểm tra transaction thật, nên tạo **một tệp riêng cho mỗi test** và dùng `PreferenceDataStoreFactory` trong instrumentation test hoặc môi trường tương thích.

### 20.1. Thiết lập mỗi test với scope riêng

Ví dụ chạy dưới `AndroidJUnit4`:

```kotlin
import android.content.Context
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import androidx.datastore.preferences.core.PreferenceDataStoreFactory
import androidx.test.core.app.ApplicationProvider
import androidx.test.ext.junit.runners.AndroidJUnit4
import java.io.File
import java.util.UUID
import kotlinx.coroutines.CoroutineScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.SupervisorJob
import kotlinx.coroutines.cancel
import org.junit.After
import org.junit.Before
import org.junit.runner.RunWith

@RunWith(AndroidJUnit4::class)
class SettingsRepositoryInstrumentedTest {

    private lateinit var store: DataStore<Preferences>
    private lateinit var scope: CoroutineScope
    private lateinit var file: File
    private lateinit var repository: SettingsRepository

    @Before
    fun setUp() {
        val context =
            ApplicationProvider.getApplicationContext<Context>()

        val directory = File(
            context.cacheDir,
            "dataStoreTests"
        )
        check(directory.exists() || directory.mkdirs())

        file = File(
            directory,
            "settings_" + UUID.randomUUID() +
                ".preferences_pb"
        )

        scope = CoroutineScope(
            SupervisorJob() + Dispatchers.IO
        )

        store = PreferenceDataStoreFactory.create(
            scope = scope,
            produceFile = { file }
        )

        repository = SettingsRepository(store)
    }

    @After
    fun tearDown() {
        scope.cancel()
        file.delete()
    }
}
```

**Tại sao file name có UUID?** Mỗi test có một store/tệp riêng, tránh các test chạy gần nhau cùng mở một file. Factory Preferences yêu cầu đường dẫn có phần mở rộng phù hợp, ở đây là `.preferences_pb`.

Trong test thật, cần chắc chắn coroutine của test đã hoàn tất các `edit` trước khi teardown. `scope.cancel()` được dùng để dừng instance phục vụ test; dọn file thất bại cần được ghi nhận theo chính sách test suite, không lặng lẽ dùng lại file của test trước.

### 20.2. Test nhiều cập nhật đồng thời không mất lượt

Thêm trong cùng class test:

```kotlin
import kotlinx.coroutines.coroutineScope
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runTest
import kotlinx.coroutines.flow.first
import org.junit.Assert.assertEquals
import org.junit.Test

@Test
fun concurrentIncrementsAreAtomic() = runTest {
    coroutineScope {
        repeat(50) {
            launch {
                repository.incrementOpenCount()
            }
        }
    }

    val count = store.data.first()[
        SettingsKeys.OPEN_COUNT
    ]

    assertEquals(50, count)
}
```

Đây là test có tính quyết định cao: nếu implementation dùng pattern đọc `first()` ở ngoài rồi `edit` sau, nó có nguy cơ làm mất lượt khi hai coroutine interleave. Nếu muốn tăng khả năng bắt đúng race của implementation sai, có thể điều khiển đồng bộ để nhiều coroutine cùng đọc trước khi ghi (ví dụ `CompletableDeferred`/barrier cho test phản ví dụ); không dựa vào timing may rủi của máy.

### 20.3. Test cập nhật hai khóa trong cùng transaction

```kotlin
@Test
fun displaySettingsCommitTogether() = runTest {
    repository.updateDisplaySettings(
        theme = ThemeMode.DARK,
        textScalePercent = 125
    )

    val loaded = store.data.first()
        .toAppSettings()

    assertEquals(
        ThemeMode.DARK,
        loaded.themeMode
    )
    assertEquals(
        125,
        loaded.textScalePercent
    )
}
```

Test này xác nhận **trạng thái sau commit**. Để kiểm tra failure atomicity ở mức sâu hơn cần mô phỏng lỗi ghi phù hợp hoặc test cơ chế storage, không suy chỉ từ hai assertion rằng mọi dạng hỏng tệp đều được xử lý.

### 20.4. Test toggle và set có ngữ nghĩa riêng

```kotlin
@Test
fun toggleTwiceReturnsToOriginalValue() = runTest {
    val original = store.data.first()
        .toAppSettings()
        .notificationsEnabled

    val afterFirst = repository.toggleNotifications()
    val afterSecond = repository.toggleNotifications()

    assertEquals(!original, afterFirst)
    assertEquals(original, afterSecond)

    repository.setNotifications(false)
    repository.setNotifications(false)

    val finalValue = store.data.first()
        .toAppSettings()
        .notificationsEnabled

    assertEquals(false, finalValue)
}
```

Kết quả cho thấy `toggle` hai lần khác với `set(false)` hai lần. Khi viết UI `Switch`, dùng `setNotifications(checked)` để diễn đạt đúng ý định của user.

## 21. Test lỗi đọc và ghi bằng fake DataStore

Không cần cố tình phá hỏng file của người dùng để test màn lỗi. Có thể tạo một `DataStore<Preferences>` giả cố tình ném `IOException`.

### 21.1. Fake DataStore thất bại khi đọc/ghi

```kotlin
import androidx.datastore.core.DataStore
import androidx.datastore.preferences.core.Preferences
import java.io.IOException
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.flow

class FailingPreferencesStore(
    private val failure: IOException =
        IOException("Storage unavailable")
) : DataStore<Preferences> {

    override val data: Flow<Preferences> = flow {
        throw failure
    }

    override suspend fun updateData(
        transform: suspend (t: Preferences) -> Preferences
    ): Preferences {
        throw failure
    }
}
```

Đây là **test double** ở đúng interface DataStore. Nó giúp test policy của repository mà không phụ thuộc vào việc emulator có thể gây lỗi disk thật hay không.

### 21.2. Test đọc lỗi không biến thành Ready(default)

```kotlin
import kotlinx.coroutines.flow.first
import kotlinx.coroutines.test.runTest
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class SettingsReadErrorTest {

    @Test
    fun ioReadErrorIsVisibleToCaller() = runTest {
        val repository = SettingsRepository(
            FailingPreferencesStore()
        )

        val state = repository.settingsState.first()

        assertTrue(
            state is SettingsReadState.ReadFailure
        )
        assertFalse(
            state is SettingsReadState.Ready
        )
    }
}
```

Test này bảo vệ điều quan trọng: **file đọc lỗi không bị biến thành một kết quả thành công với AppSettings mặc định**.

### 21.3. Test lỗi ghi không được coi là thành công

```kotlin
import org.junit.Assert.fail

@Test
fun ioWriteErrorPropagatesFromRepository() = runTest {
    val repository = SettingsRepository(
        FailingPreferencesStore()
    )

    try {
        repository.setTheme(ThemeMode.DARK)
        fail("Phải báo lỗi ghi")
    } catch (expected: IOException) {
        // PASS: caller quyết định hiển thị lỗi.
    }
}
```

Đoạn trên minh họa phương thức test; có thể đặt trong `SettingsReadErrorTest`, thêm các imports tương ứng. Repository **không tự nuốt exception** rồi trả thành công; ViewModel có thể nhận `IOException` và cập nhật `writeError`.

### 21.4. Test corruption phải có policy rõ ràng

Nếu sản phẩm **không** cấu hình corruption handler, có thể dùng fake phát `CorruptionException` để xác nhận `SettingsReadState.ReadFailure("Dữ liệu tùy chọn bị hỏng")`.

Nếu **có** `ReplaceFileCorruptionHandler`, test phải xác nhận dữ liệu sau khi reset và thông báo/telemetry thích hợp. Không thể chỉ dùng fake ném exception rồi coi đó là test đủ cho hành vi sửa file của handler: muốn kiểm tra corruption handler thật, cần một tệp thử nghiệm hỏng hoặc serializer test phù hợp trên **test store riêng**.

## 22. Ma trận kiểm thử lỗi và cập nhật nguyên tử

| Mã | Kịch bản | Kỳ vọng |
| --- | --- | --- |
| AT01 | Hai coroutine tăng count từ 10 | Kết quả cuối 12, không mất lượt. |
| AT02 | 50 coroutine tăng count từ 0 | Kết quả cuối 50 nếu mọi thao tác thành công. |
| AT03 | `edit` đổi theme và scale cùng lúc | Cả hai phản ánh dữ liệu sau commit. |
| AT04 | `setNotifications(false)` hai lần | Kết quả vẫn false. |
| AT05 | `toggleNotifications()` hai lần | Trở về trạng thái ban đầu. |
| AT06 | Key chưa được lưu | Dùng default có chủ đích, `Ready` hợp lệ. |
| RD01 | DataStore đọc thành công tệp có key | `Ready` chứa đúng giá trị. |
| RD02 | `IOException` khi đọc | `ReadFailure` hoặc fallback **có nhãn**; không coi là Ready thật. |
| RD03 | `CorruptionException` | Theo corruption policy; không che bằng `emptyPreferences()` im lặng. |
| RD04 | Người dùng bấm Thử đọc lại | Lần collect mới được tạo; nếu tệp đọc được thì trở lại `Ready`. |
| RD05 | Lỗi lập trình trong mapper | Không bị nuốt thành default trông như thành công. |
| WR01 | `IOException` khi ghi | Caller nhận lỗi; UI không báo “đã lưu”. |
| WR02 | Coroutine bị hủy | `CancellationException` được truyền lên. |
| UI01 | Đang tải | Hiện Loading, không hiển thị tùy chọn giả. |
| UI02 | Đọc lỗi | Hiện thông báo và nút Thử đọc lại. |
| UI03 | Toggle Switch | Callback gọi `setNotifications(checked)`. |
| PR01 | Hai DataStore instance cùng tệp | Thiết kế bị loại; chỉ một instance/file/process. |
| PR02 | Đa process | Dùng API multi-process phù hợp, test thật qua hai process. |
| MG01 | Migration SharedPreferences | Giá trị cũ giữ đúng, không có hai nguồn ghi tiếp tục. |
| OFF01 | Room/WorkManager đang đồng bộ ghi chú | Preferences không bị dùng thay Room outbox. |
| SEC01 | Đổi tài khoản | Không rò tùy chọn có phạm vi riêng sang account khác. |

**Lưu ý:** Test nhiều coroutine trong một process xác minh concurrency của instance test; không đủ để kết luận storage bền vững khi ổ đĩa hỏng, hoặc an toàn multi-process trên thiết bị khác.

## 23. Bài thực hành: tùy chọn nguyên tử và lỗi đọc

### 23.1. Dữ kiện ban đầu

Ứng dụng **Notes Offline** có Preferences DataStore với state đã đọc thành công:

```text
themeMode            = SYSTEM
notificationsEnabled = true
textScalePercent     = 100
openCount            = 10
```

Giả định:

- Dữ liệu lưu trong **một DataStore instance đúng cấu hình** và một process.
- Những thao tác ở **nhóm A** chạy tuần tự hoặc đồng thời theo dữ kiện và **đều commit thành công**, trừ khi nêu rõ lỗi.
- **Nhóm B** và **nhóm C** là những tình huống **độc lập** xuất phát từ dữ kiện ban đầu, không cộng dồn với nhóm A.
- `incrementOpenCount()` dùng read-modify-write **bên trong edit**.
- `setNotifications(value)` và `toggleNotifications()` có ngữ nghĩa như phần 8.

**Nhóm A — thao tác cập nhật thành công:**

1. Hai coroutine A1 và A2 cùng gọi `incrementOpenCount()` từ giá trị ban đầu 10.
2. Sau khi cả hai hoàn tất, gọi `updateDisplaySettings(DARK, 125)`.
3. Gọi `setNotifications(false)` hai lần.
4. Đọc lại toàn bộ tùy chọn từ DataStore.

**Nhóm B — lỗi đọc:**

Một instance test khác có cùng kiểu model nhưng `dataStore.data` ném `IOException("Storage unavailable")` khi collect. Repository dùng `SettingsReadState` của phần 10, **không dùng corruption handler**.

**Nhóm C — lỗi ghi:**

Một instance test độc lập cho phép đọc state ban đầu nhưng khi `updateData`/`edit` được gọi thì ném `IOException`. Người dùng nhấn `setTheme(DARK)`. UI dùng model “chỉ hiện trạng thái đã commit từ Flow” và có `writeError`.

### 23.2. Nhiệm vụ

1. Sau bước A1/A2, `openCount` là bao nhiêu? Vì sao không phải 11?
2. Sau toàn bộ nhóm A, `themeMode`, `textScalePercent`, `notificationsEnabled` và `openCount` là gì?
3. Nếu `incrementOpenCount` đọc `data.first()` rồi tính và ghi ở `edit` riêng, điều kiện interleaving nào làm kết quả còn 11?
4. Viết một `edit` thay `themeMode` và `textScalePercent` trong cùng transaction.
5. Tại sao `setNotifications(false)` hai lần khác với `toggleNotifications()` hai lần?
6. Nhóm B phải phát `SettingsReadState` nào? Có được báo `Ready(AppSettings())` như dữ liệu đã đọc thành công không?
7. Nhóm C có được hiển thị “Đã lưu giao diện DARK” ngay khi vừa nhấn nút không?
8. Nếu chọn fallback bằng `emptyPreferences()`, cần gắn thêm thông tin gì để người dùng không bị hiểu nhầm?
9. Nếu tệp bị hỏng và có `ReplaceFileCorruptionHandler { emptyPreferences() }`, điều gì có thể xảy ra với tùy chọn cũ?
10. Tại sao `CorruptionException` phải được kiểm tra trước `IOException` nếu cần chính sách khác nhau?
11. Thiết kế một test `runTest` với 50 coroutine tăng bộ đếm và một fake test đọc lỗi.
12. Nếu ứng dụng đã có SharedPreferences, cần làm gì để tránh XML screen và Compose screen đọc hai nguồn khác nhau?
13. Khi người dùng đổi tài khoản, làm thế nào ngăn tùy chọn riêng của A xuất hiện trong account B?
14. Tại sao không đặt outbox mutation và danh sách ghi chú vào Preferences DataStore chỉ để dùng chung một kiểu lưu trữ?

### 23.3. Tự đối chiếu

<details>
<summary>Đáp án tham khảo và giải thích</summary>

**1.** `openCount = 12`. Mỗi `edit` đọc giá trị mới nhất trong transaction: một lần tăng 10 → 11, lần kia tăng 11 → 12. Kết quả không phụ thuộc coroutine nào hoàn tất trước miễn cả hai commit thành công.

**2.** Nhóm A kết thúc:

| Trường | Giá trị |
| --- | --- |
| themeMode | DARK |
| textScalePercent | 125 |
| notificationsEnabled | false |
| openCount | 12 |

**3.** Cả hai coroutine cùng đọc snapshot 10 **trước khi** bất kỳ coroutine nào ghi. Mỗi coroutine tính 11 ở ngoài transaction rồi ghi 11 trong `edit` riêng, khiến lượt thứ hai bị mất.

**4.** Ví dụ:

```kotlin
dataStore.edit { prefs ->
    prefs[SettingsKeys.THEME_MODE] =
        ThemeMode.DARK.name
    prefs[SettingsKeys.TEXT_SCALE] = 125
}
```

**5.** Hai lần `setNotifications(false)` luôn hướng tới false; hai lần toggle đảo trạng thái hai lượt nên quay về giá trị ban đầu.

**6.** Nhóm B phải báo `ReadFailure("Không đọc được tùy chọn trên thiết bị")` theo policy của bài. Không phát `Ready` giả như đã đọc được file. Nếu sản phẩm dùng degraded mode, phải đánh dấu đó là fallback.

**7.** Không. Nhóm C ghi thất bại; ViewModel báo lỗi ghi và giữ UI theo state xác nhận từ DataStore. Không khẳng định DARK đã được commit.

**8.** Fallback nên có cờ/trạng thái như `TemporaryFallback` và lý do “Không đọc được dữ liệu”; không tự hiển thị “Đã tải xong” hoặc ghi lại giá trị mặc định.

**9.** Corruption handler có thể **thay thế nội dung lỗi bằng mặc định**, làm mất các tùy chọn cũ. Chỉ sử dụng nếu đó là chính sách khôi phục sản phẩm đã chấp nhận.

**10.** `CorruptionException` có thể thuộc nhánh `IOException`. Nếu bắt IOException trước, corruption bị xử lý như lỗi I/O chung, che mất sự khác biệt.

**11.** Dùng `PreferenceDataStoreFactory` tạo file test độc lập, `coroutineScope { repeat(50) { launch { incrementOpenCount() } } }`, sau đó đọc count phải bằng 50. Dùng `FailingPreferencesStore` trả lỗi đọc và assert `ReadFailure`, không phải `Ready`.

**12.** Dùng `SharedPreferencesMigration` theo cơ chế DataStore, kiểm tra giá trị được chuyển đúng, rồi ngừng ghi từ nguồn SharedPreferences cũ. Không để hai nguồn ghi song song.

**13.** Định nghĩa rõ tùy chọn là **cấp thiết bị** hay **theo tài khoản**. Với tùy chọn riêng tài khoản, dùng phân vùng dữ liệu/account identity tin cậy và xóa/ẩn state cũ khi đổi session; không coi một file toàn app là ranh giới quyền.

**14.** Room phù hợp dữ liệu quan hệ, query/filter/transaction nhiều bảng và outbox. DataStore phù hợp tùy chọn nhỏ; transaction của nó không đồng bộ nguyên tử với Room hoặc server.

</details>

## 24. Sai lầm thường gặp và cách sửa

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Đọc `data.first()` rồi tính và ghi trong `edit` riêng | Lost update khi hai coroutine interleave. | Đọc/tính/ghi trong **cùng edit**. |
| Cho rằng mọi `edit` tự sửa toàn bộ race condition | Logic ở ngoài transaction vẫn có thể dùng state cũ. | Xác định phạm vi atomicity và intent ordering. |
| Tạo DataStore mới trong mỗi Composable | Nhiều instance cùng file, lifecycle sai. | Dùng top-level delegate/DI singleton. |
| Dùng nhiều SingleProcess stores trên cùng file | Vi phạm quy tắc DataStore, có thể lỗi runtime. | Một instance/file/process, multi-process khi cần. |
| Gọi HTTP trong `edit`/`updateData` | Transaction kéo dài và làm chậm writer khác. | Chuẩn bị dữ liệu trước; transaction chỉ đổi state. |
| Bắt tất cả exception rồi phát `Ready(default)` | Che lỗi đọc và báo dữ liệu giả. | Phân loại và phát `ReadFailure` hoặc fallback có nhãn. |
| Bắt `IOException` trước `CorruptionException` | Không phân biệt dữ liệu hỏng. | Xử lý corruption trước nếu chính sách khác nhau. |
| Dùng `emptyPreferences()` rồi coi đã sửa file | UI có thể hiểu nhầm, file vẫn lỗi. | Phân biệt fallback emission và file recovery. |
| Bật `ReplaceFileCorruptionHandler` không đánh giá | Có thể xóa tùy chọn người dùng. | Chỉ reset theo chính sách khôi phục có chủ đích. |
| Ghi default ngay khi không đọc được file | Nguy cơ che mất hoặc thay đổi dữ liệu chưa rõ. | Báo lỗi, retry/khôi phục đúng cơ chế. |
| Nuốt `CancellationException` | Coroutine tiếp tục sau khi scope bị hủy. | Ném lại cancellation. |
| Cập nhật Compose state như đã lưu trước khi edit thành công | UI hiển thị sai sau lỗi ghi. | Dựa trên DataStore Flow đã commit. |
| Dùng `toggle` trong callback Switch có `checked` | Sự kiện lặp có thể đảo ngoài ý muốn. | Dùng `setNotifications(checked)`. |
| Bấm Thử lại nhưng không resubscribe Flow | UI đứng mãi ở ReadFailure. | Retry có chủ đích qua new collection. |
| Ghi trực tiếp tệp do DataStore quản lý | Xung đột, hỏng dữ liệu, mất transaction. | Chỉ dùng API DataStore. |
| Dùng DataStore cho ghi chú nhiều hàng và outbox | Thiếu query, quan hệ/transaction Room. | Dùng Room cho nghiệp vụ và sync outbox. |
| Coi DataStore mặc định đã mã hóa | Nguy cơ lưu secret không an toàn. | Thiết kế theo threat model và storage bảo mật phù hợp. |
| Hai nguồn SharedPreferences/DataStore cùng ghi | XML và Compose thấy state không thống nhất. | Migration một lần và chỉ giữ một source of truth. |
| Test chỉ dùng fake khi mục tiêu là atomic file updates | Không xác minh DataStore scheduler/serializer thật. | File-based PreferenceDataStoreFactory test. |
| Test file dùng chung nhiều lần | Test can thiệp nhau, lỗi không ổn định. | File test unique, scope riêng, cleanup. |

## 25. Checklist trước khi phát hành

- [ ] Đã quyết định rõ dùng Preferences hay Proto DataStore cho cấu hình.
- [ ] Dữ liệu quan hệ/ghi chú/outbox vẫn nằm ở Room, file lớn không nằm trong Preferences.
- [ ] DataStore instance được quản lý đúng phạm vi, không tạo lại trong Compose.
- [ ] Một file không bị truy cập bởi nhiều SingleProcess instances.
- [ ] Nếu đa process, đã dùng đúng MultiProcess API và test trên process thực.
- [ ] Tất cả read-modify-write nằm **bên trong** `edit` hoặc `updateData`.
- [ ] Các thay đổi nhiều khóa cần tính nhất quán được gom vào một transaction.
- [ ] Không gọi HTTP hoặc xử lý tệp lớn trong transaction block.
- [ ] Model domain có default rõ và kiểm tra giá trị không hợp lệ.
- [ ] Không nhầm key thiếu với không đọc được cả file.
- [ ] `IOException` đọc được phản ánh bằng lỗi hoặc fallback có nhãn.
- [ ] `CorruptionException` được xử lý riêng nếu cần policy khác.
- [ ] Nếu có corruption handler, đã đánh giá khả năng mất dữ liệu và UX thông báo.
- [ ] Cancellation được truyền lên; không catch rồi nuốt.
- [ ] ViewModel chỉ xác nhận lưu khi DataStore hoàn tất và Flow phát trạng thái phù hợp.
- [ ] Có đường thử đọc lại tạo collection mới khi lỗi.
- [ ] Switch dùng set theo giá trị checked, không toggle mù.
- [ ] Không ghi trực tiếp tệp DataStore qua FileInputStream/FileOutputStream riêng.
- [ ] Không lưu access token/secret vào DataStore mặc định nếu chưa có bảo vệ tương ứng.
- [ ] Migration SharedPreferences đã được test và loại nguồn ghi cũ.
- [ ] Test concurrent increments trên store thật với file test riêng.
- [ ] Test cập nhật theme + scale, toggle/set, lỗi đọc và lỗi ghi.
- [ ] Test coroutine cancellation và các trường hợp khôi phục tệp.
- [ ] Compose có trạng thái Loading, Ready, ReadFailure và lỗi ghi rõ ràng.
- [ ] Khi đổi account, tùy chọn account-scoped không bị lộ qua cache state trước đó.
- [ ] UI đã kiểm tra TalkBack, theme sáng/tối, font lớn và offline behavior.
- [ ] Đã kiểm tra release build và hành vi lưu/khôi phục trên thiết bị Android được hỗ trợ.

## 26. Tài liệu tham khảo chính thức

- [Android Developers — Jetpack DataStore](https://developer.android.com/topic/libraries/architecture/datastore): Preferences/Proto DataStore, update và error handling.
- [Android Developers — Work with Preferences DataStore](https://developer.android.com/codelabs/android-preferences-datastore): key-value settings, `edit`, Flow và migration.
- [Android Developers — DataStore API](https://developer.android.com/reference/kotlin/androidx/datastore/core/DataStore): `data` và `updateData`.
- [Android Developers — Preferences DataStore API](https://developer.android.com/reference/kotlin/androidx/datastore/preferences/core/package-summary): keys, `Preferences`, `edit`, `emptyPreferences`.
- [Android Developers — CorruptionException](https://developer.android.com/reference/kotlin/androidx/datastore/core/CorruptionException): lỗi giải mã nội dung.
- [Android Developers — ReplaceFileCorruptionHandler](https://developer.android.com/reference/kotlin/androidx/datastore/core/handlers/ReplaceFileCorruptionHandler): policy thay thế dữ liệu bị hỏng.
- [Android Developers — Preferences DataStore factory](https://developer.android.com/reference/kotlin/androidx/datastore/preferences/core/PreferenceDataStoreFactory): cấu hình file test.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): UI/data, Repository và ViewModel.
- [Android Developers — State in Compose](https://developer.android.com/develop/ui/compose/state): state-driven rendering và collection.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): dữ liệu quan hệ và transaction.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): công việc nền và đồng bộ.
- [Kotlin Coroutines — Flow exceptions](https://kotlinlang.org/docs/flow.html#flow-exceptions): `catch`, lỗi upstream và cancellation.

**Ghi nhớ:** **Nguyên tử** nghĩa là đọc và sửa cùng nằm trong một `edit { }` hoặc `updateData { }`, không phải hai thao tác rời nhau có thể dùng snapshot cũ. **Xử lý lỗi đọc** nghĩa là phân biệt key chưa có với tệp không đọc được, không che `IOException` hoặc `CorruptionException` bằng một UI mặc định báo thành công. Với Compose, hãy để ViewModel quan sát `Flow` và hiển thị đúng trạng thái; dùng Room cho ghi chú và WorkManager cho đồng bộ, còn DataStore chỉ sở hữu những tùy chọn nhỏ thuộc phạm vi của nó.
