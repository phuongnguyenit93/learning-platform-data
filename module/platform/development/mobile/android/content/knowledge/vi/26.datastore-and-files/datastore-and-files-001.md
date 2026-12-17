# Chọn Room, DataStore hoặc tệp theo dạng dữ liệu cần lưu

## Mục tiêu học tập

Một ứng dụng **Android được phát triển bằng Kotlin và Jetpack Compose** không chỉ lưu một loại dữ liệu. Ứng dụng ghi chú có thể cần giữ **nội dung ghi chú**, **danh sách thẻ (tag)**, **cài đặt giao diện**, **trạng thái đồng bộ**, **ảnh đính kèm**, **bản xem trước tạm** và **tệp xuất cho người dùng**. Nếu đưa mọi thứ vào một nơi, dự án dễ gặp khó khăn khi truy vấn, cập nhật, phục hồi sau lỗi, xử lý quyền truy cập và đồng bộ ngoại tuyến.

Bài học thuộc chương **DataStore và tệp** trả lời câu hỏi: **Khi nào chọn Room, DataStore (Preferences/Proto) hoặc API lưu tệp của Android?** Câu trả lời phụ thuộc vào **hình dạng dữ liệu, cách truy cập, vòng đời, dung lượng, yêu cầu chia sẻ và tính nhất quán**, chứ không phụ thuộc vào sở thích với một thư viện.

Sau bài, bạn có thể:

- Phân biệt dữ liệu **có cấu trúc, quan hệ, cần truy vấn** với **các tùy chọn nhỏ** và **nội dung tệp/nhị phân**.
- Chọn **Room** cho Entity/DAO, khóa chính, quan hệ, SQL, transaction, Flow và nội dung ghi chú ngoại tuyến.
- Chọn **Preferences DataStore** cho một số key-value nhỏ, không cần schema dữ liệu phức tạp.
- Chọn **Proto DataStore** cho một nhóm cài đặt có kiểu mạnh và schema định nghĩa rõ.
- Chọn **internal files**, **cache files**, **Storage Access Framework (SAF)**, **MediaStore** hoặc **Photo Picker** theo mục tiêu lưu/truy cập tệp.
- Hiểu rằng **DataStore không phải cơ sở dữ liệu quan hệ**, **Room không phải kho đính kèm lớn lý tưởng**, và **đường dẫn file riêng không tự biến thành URI chia sẻ công khai**.
- Thiết kế luồng **ViewModel/StateFlow → repository → Room/DataStore/files** để Compose không làm I/O chặn UI.
- Lưu metadata attachment trong Room, bytes trong file, giữ consistency khi một trong hai thao tác thất bại.
- Dùng **WorkManager** cho đồng bộ tệp và dữ liệu nền, có retry, trạng thái pending và chính sách dọn dẹp.
- Viết test cho lựa chọn kho lưu trữ, khôi phục sau restart, lỗi lưu file và ranh giới giữa các tài khoản.

> **Bối cảnh minh họa:** Ứng dụng ghi chú có thể chạy offline, sử dụng ViewModel, Room, DataStore, tệp đính kèm và WorkManager. Tên package, mã ID, dữ liệu bài tập và endpoint là giả định để học. Các đoạn mã rời cần bổ sung import, dependency, DI, resources và cấu hình Android tương ứng; không xem chúng là một dự án Gradle hoàn chỉnh. Không có SPECIAL_NOTE hoặc PRACTICE_CONTEXT riêng trong nhiệm vụ.

## 1. Câu hỏi cần đặt ra trước khi chọn nơi lưu

Một câu trả lời hữu ích không chỉ là “Room cho dữ liệu lớn, DataStore cho dữ liệu nhỏ”. Hãy bắt đầu bằng sáu câu hỏi:

1. **Dữ liệu thuộc dạng gì?** Bản ghi có nhiều trường, quan hệ một-nhiều, map key-value, một object cấu hình, chuỗi bytes, ảnh hoặc tài liệu?
2. **Đọc như thế nào?** Cần truy vấn theo điều kiện, sắp xếp, tìm kiếm, JOIN, đếm, phân trang, hay chỉ lấy nguyên một object?
3. **Ghi như thế nào?** Một lần ghi độc lập, nhiều bản ghi phải commit atomic, thay thế cả object, append stream, hay tải file từng phần?
4. **Vòng đời thế nào?** Cần tồn tại qua process death, được phép tự xóa khi thiếu dung lượng, phải xuất cho người dùng, hay chỉ giữ trong một phiên?
5. **Ai cần truy cập?** Chỉ ứng dụng, nhiều thành phần trong app, ứng dụng khác do người dùng lựa chọn, hay thư viện media hệ thống?
6. **An toàn và đồng bộ ra sao?** Dữ liệu nhạy cảm? Theo từng account? Cần backup, mã hóa, cache purge, retry và giải quyết conflict?

Sơ đồ ra quyết định:

~~~mermaid
flowchart TD
    START["Cần lưu dữ liệu gì?"] --> REL{"Nhiều bản ghi / quan hệ / truy vấn SQL?"}
    REL -->|Có| ROOM["Room: bảng, DAO, SQL, transaction"]
    REL -->|Không| SMALL{"Một nhóm tùy chọn nhỏ, không cần query?"}
    SMALL -->|Có| TYPE{"Cần schema kiểu mạnh?"}
    TYPE -->|Không| PREF["Preferences DataStore"]
    TYPE -->|Có| PROTO["Proto DataStore"]
    SMALL -->|Không| FILE{"Nội dung file / stream / media?"}
    FILE -->|Có| PUBLIC{"Ai cần mở tệp?"}
    PUBLIC -->|Chỉ app| PRIVATE["Internal files / cache"]
    PUBLIC -->|Người dùng chọn nơi| SAF["SAF / ContentResolver"]
    PUBLIC -->|Media chia sẻ| MEDIA["MediaStore / Photo Picker"]
    FILE -->|Không| REVIEW["Xem lại dữ liệu, vòng đời và API"]
~~~

**Chọn theo từng phần dữ liệu**, không nhất thiết chọn một hệ duy nhất cho cả ứng dụng. Một ghi chú có thể có title/body trong Room, ảnh JPEG ở bộ nhớ nội bộ, URI export ra Downloads qua SAF, và lựa chọn dark mode trong DataStore.

## 2. Bảng quyết định nhanh: 11 dạng dữ liệu quen thuộc

| Loại dữ liệu | Kho lưu trữ chính nên cân nhắc | Vì sao? | Điều nên tránh |
|---|---|---|---|
| Danh sách ghi chú có id, title, body, timestamp | **Room** | SQL, lọc, sắp xếp, index, DAO Flow, transaction | Mỗi ghi chú là một key DataStore |
| Quan hệ note–tag, nhóm ghi chú, trạng thái xóa | **Room** | Khóa/quan hệ và cập nhật nhiều bản ghi | Một JSON khổng lồ trong preferences |
| Con trỏ đồng bộ gắn với những thay đổi Room đã áp | **Room** | Commit **data + checkpoint** trong một transaction | Cursor ở DataStore, dữ liệu ở Room nhưng tiến độ ghi không atomic |
| Chế độ sáng/tối, kiểu sắp xếp mặc định | **Preferences DataStore** | Ít key, ghi atomic, Flow, giá trị nhỏ | Thêm một bảng SQL chỉ cho cài đặt đơn giản nếu không cần |
| Cụm cấu hình có schema, enum và giá trị mặc định rõ | **Proto DataStore** | Schema typed, serializer, updateData atomic | Đổi field không tương thích mà không xét migration |
| Ảnh/âm thanh/PDF đính kèm chỉ app quản lý | **Internal files + Room metadata** | Stream bytes, phân vùng thư mục; Room giữ quan hệ, trạng thái | Đưa mọi ảnh lớn vào BLOB của bảng notes |
| Thumbnail tái tạo được | **cacheDir** | Có thể bị hệ thống dọn, không phải dữ liệu gốc | Coi file cache là bản sao duy nhất |
| Người dùng xuất ghi chú thành PDF/JSON | **SAF CreateDocument** | Người dùng chọn vị trí, app ghi qua URI | Ghi trực tiếp vào đường dẫn Downloads tự suy đoán |
| Người dùng mở tài liệu ngoài app | **SAF OpenDocument** | Truy cập URI được user chọn, permission do hệ thống cấp | Đòi quyền toàn bộ bộ nhớ khi không cần |
| Ảnh người dùng chọn từ thư viện | **Photo Picker** rồi copy nếu cần giữ bản app | Trải nghiệm chọn media và phạm vi truy cập hẹp | Quét toàn bộ thư viện media chỉ để chọn một ảnh |
| Media ứng dụng muốn xuất vào bộ sưu tập dùng chung | **MediaStore** | API quản lý media chia sẻ theo scoped storage | Dùng đường dẫn filesystem tự do trên Android mới |

Bảng là **quy tắc thiết kế thực dụng, không phải luật tuyệt đối**. Một giá trị cấu hình có thể ở Room nếu phải cập nhật cùng transaction với dữ liệu nghiệp vụ. Một tệp văn bản nhỏ có thể để trong Room nếu cần SQL, transaction cùng record và chi phí BLOB được đo là chấp nhận được. Quyết định đúng dựa trên yêu cầu truy cập và toàn vẹn, không chỉ dung lượng.

### Phân biệt dữ liệu gốc, bản sao và metadata

- **Dữ liệu gốc (source of truth)**: nơi quyết định trạng thái chính của dữ liệu.
- **Cache**: có thể xóa rồi tạo lại; không được là bản duy nhất của dữ liệu người dùng.
- **Metadata**: mô tả tệp/đối tượng, thường gồm ID, MIME, kích thước, tên, account, trạng thái upload và khóa tham chiếu.
- **Reference**: URI/path hoặc storage key trỏ đến dữ liệu bytes; không phải toàn bộ nội dung.

Trước khi chọn nơi lưu, quyết định cái gì là **nguồn gốc**. Với ghi chú offline-first, Room thường là nguồn quan sát local; với ảnh gốc vừa được chụp và chưa upload, file trên thiết bị có thể là **bản duy nhất**, nên **không được đặt ở cacheDir** như thể có thể tải lại bất kỳ lúc nào.

## 3. Room: dữ liệu có cấu trúc, cần SQL và transaction

**Room** là thư viện bọc SQLite, cung cấp ánh xạ Entity/DAO, kiểm tra query khi compile, migration và hỗ trợ Kotlin coroutines/Flow. Chọn Room khi:

- Có nhiều ghi chú cần sắp xếp theo **updatedAt** hoặc tìm kiếm theo tag.
- Cần JOIN/relationship giữa notes, attachments, tags.
- Cần cập nhật nhiều bảng theo một nghiệp vụ all-or-nothing.
- Muốn UI quan sát một query dưới dạng **Flow**.
- Cần index, Paging 3, transaction hoặc giữ trạng thái sync theo bản ghi.
- Cần một cơ chế migration có cấu trúc khi schema thay đổi.

Một Entity:

~~~kotlin
@Entity(
    tableName = "notes",
    indices = [
        Index(value = ["updatedAt"])
    ]
)
data class NoteEntity(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,
    val updatedAt: Long,
    val dirty: Boolean = false,
    val deleted: Boolean = false
)
~~~

DAO:

~~~kotlin
@Dao
interface NoteDao {

    @Query(
        "SELECT * FROM notes WHERE deleted = 0 " +
            "ORDER BY updatedAt DESC, id DESC"
    )
    fun observeVisibleNotes(): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM notes WHERE id = :noteId LIMIT 1"
    )
    suspend fun findById(noteId: String): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)

    @Query(
        "UPDATE notes SET deleted = 1, dirty = 1 " +
            "WHERE id = :noteId"
    )
    suspend fun markDeleted(noteId: String): Int
}
~~~

RoomDatabase liên kết các Entity và DAO. Ví dụ dưới đây dành cho phần ghi chú tối thiểu; khi thêm **AttachmentEntity** ở mục 12, phải khai báo entity đó trong danh sách và nâng version/migration phù hợp.

~~~kotlin
@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
~~~

Tạo **RoomDatabase** bằng **Room.databaseBuilder(applicationContext, NotesDatabase::class.java, "notes.db")** trong composition root/DI, dùng instance có vòng đời phù hợp; không khởi tạo database mới trong mỗi lần Compose recomposition.

**Điểm quan trọng:**

- **Flow<List<NoteEntity>>** phù hợp cho màn hình danh sách cập nhật khi DB thay đổi.
- **suspend findById/upsert** phù hợp cho thao tác một lần từ ViewModel/repository.
- **ORDER BY** gồm một khóa phụ ổn định (**id**) khi timestamp trùng.
- **dirty/deleted** là state đồng bộ minh họa; ứng dụng thật có thể cần **serverRevision**, tombstone và conflict record.
- **Room xử lý query suspend bằng cơ chế thực thi của mình**; không dùng **runBlocking** trong Composable để gọi DAO.

### Một query không nên được thay bằng DataStore

Yêu cầu: “Cho 20 ghi chú gần đây, không bị xóa, có tag Kotlin, sắp xếp ngày sửa và hỗ trợ phân trang.” Room xử lý bằng SQL/quan hệ/index. **Preferences DataStore không có query engine hay JOIN** để làm việc này; cách lưu từng ghi chú bằng key rồi lọc tất cả sẽ khiến thao tác đọc/ghi khó kiểm soát.

### Khi Room không phải kho phù hợp

Đối với ảnh JPEG 8 MB hoặc một file video 200 MB, Room **có thể** lưu bytes theo SQLite BLOB trong một số ứng dụng, nhưng đó thường không phải cách đơn giản và hiệu quả cho đính kèm: file dễ stream, chia nhỏ, chia sẻ và tải/upload theo chunk. Một thiết kế phổ biến là **bytes trong tệp** và **metadata trong Room**, với quy trình consistency riêng.

### Room transaction có một phạm vi rõ

Room **@Transaction** và **withTransaction** đảm bảo các thao tác Room trong transaction theo SQLite semantics, **không tự bảo đảm** việc ghi tệp hoặc cập nhật DataStore bên ngoài cùng atomic. Khi một nghiệp vụ thay đổi cả Room và tệp, cần thiết kế recovery thay vì nghĩ “đặt hai hàm trong cùng ViewModel là atomic”.

## 4. Preferences DataStore: cài đặt key-value nhỏ

**Preferences DataStore** thường thích hợp cho:

- Chọn giao diện **System / Light / Dark**.
- Thứ tự mặc định của danh sách ghi chú.
- Một cờ “đã xem hướng dẫn” không cần gắn với bản ghi SQL.
- Một số lựa chọn người dùng hoặc cấu hình có vòng đời dài.

Preferences DataStore là một phần của **Jetpack DataStore**. Nó lưu dữ liệu cài đặt bằng API bất đồng bộ và cung cấp **Flow**. So với SharedPreferences truyền thống, nó có **transactional edits** và tránh giao diện truy cập blocking kiểu đọc ghi đồng bộ từ UI.

### 4.1. Khởi tạo một DataStore instance duy nhất cho một file

Ví dụ khai báo ở **top-level Kotlin** trong một file nguồn:

~~~kotlin
private val Context.settingsDataStore:
    DataStore<Preferences> by preferencesDataStore(
        name = "user_settings"
    )
~~~

**Không khai báo delegate trong Composable** để mỗi lần render có nguy cơ tạo owner khác. Với một file DataStore cụ thể, cần giữ **một active instance trên mỗi process** theo API được chọn; nếu app đa process phải dùng cơ chế DataStore hỗ trợ multi-process tương ứng, không tự mở hai instance SingleProcessDataStore trên cùng một file.

### 4.2. Định nghĩa key có kiểu

~~~kotlin
object SettingsKeys {
    val DARK_THEME = booleanPreferencesKey("dark_theme")
    val SORT_ORDER = stringPreferencesKey("sort_order")
    val ONBOARDING_DONE =
        booleanPreferencesKey("onboarding_done")
}
~~~

**Lưu ý:** String key là định danh persistence; khi đổi tên key, cần chính sách migration nếu không muốn giá trị cũ bị mất. Các key có thể đặt trong một object chung nhưng không nên gắn dữ liệu ghi chú cá nhân vào settings toàn ứng dụng.

### 4.3. Repository đọc và ghi theo Flow

~~~kotlin
data class AppSettings(
    val darkTheme: Boolean = false,
    val sortOrder: String = "UPDATED_DESC",
    val onboardingDone: Boolean = false
)

class PreferencesSettingsRepository(
    private val context: Context
) {
    val settings: Flow<AppSettings> =
        context.settingsDataStore.data
            .catch { error ->
                if (error is IOException) {
                    emit(emptyPreferences())
                } else {
                    throw error
                }
            }
            .map { prefs ->
                AppSettings(
                    darkTheme =
                        prefs[SettingsKeys.DARK_THEME] ?: false,
                    sortOrder =
                        prefs[SettingsKeys.SORT_ORDER]
                            ?: "UPDATED_DESC",
                    onboardingDone =
                        prefs[SettingsKeys.ONBOARDING_DONE]
                            ?: false
                )
            }

    suspend fun setDarkTheme(enabled: Boolean) {
        context.settingsDataStore.edit { prefs ->
            prefs[SettingsKeys.DARK_THEME] = enabled
        }
    }

    suspend fun markOnboardingDone() {
        context.settingsDataStore.edit { prefs ->
            prefs[SettingsKeys.ONBOARDING_DONE] = true
        }
    }
}
~~~

Cần import **androidx.datastore.preferences.core** (booleanPreferencesKey, stringPreferencesKey, edit, emptyPreferences, Preferences), **androidx.datastore.preferences.preferencesDataStore**, **androidx.datastore.core.DataStore**, **kotlinx.coroutines.flow.Flow/map/catch**, **java.io.IOException** và **Context**. Repository nên được cấp **applicationContext** qua DI.

**Vì sao có catch IOException?** DataStore đọc tệp có thể gặp lỗi I/O. Ví dụ fallback sang mặc định giúp UI tiếp tục chạy cho những cài đặt không quan trọng. **Không nuốt mọi exception** hoặc che một lỗi corruption dưới một giá trị mặc định trong tình huống dữ liệu phải được giữ. Cần định nghĩa hành vi phục hồi dựa trên mức độ quan trọng của dữ liệu.

### 4.4. Ghi bằng edit thay vì tự đọc-sửa-ghi ngoài transaction

~~~kotlin
suspend fun toggleOnboardingFlag(
    context: Context
) {
    context.settingsDataStore.edit { prefs ->
        val current =
            prefs[SettingsKeys.ONBOARDING_DONE] ?: false
        prefs[SettingsKeys.ONBOARDING_DONE] = !current
    }
}
~~~

**edit** thực hiện phép biến đổi có tính transactional theo DataStore. Hai coroutine cùng muốn thay đổi key không được triển khai bằng cách tự **first()**, tính giá trị rồi ghi từ ngoài transaction, vì rất dễ tạo lost update.

Không dùng Preferences DataStore như một event bus high-frequency, ghi theo mỗi frame animation hoặc mọi ký tự nhập chưa debounce. DataStore lưu và phát **state**, không phải kho logging vô hạn.

## 5. Proto DataStore: dữ liệu cài đặt có schema kiểu mạnh

Khi cài đặt không còn là vài key rời rạc mà là **một nhóm có cấu trúc**, Proto DataStore có lợi:

- Các trường có kiểu rõ.
- Schema Protocol Buffers với số trường ổn định.
- Các trường enum và message lồng nhau.
- Có thể thay đổi schema theo quy tắc tương thích.
- DataStore quản lý **updateData** bất đồng bộ và serializes những lần cập nhật.

Ví dụ tệp schema **app_settings.proto** (chỉ là nội dung minh họa của bài, không tạo tệp mới trong dự án):

~~~proto
syntax = "proto3";

option java_package = "com.example.notes.data";
option java_multiple_files = true;

message UserSettings {
  enum Theme {
    THEME_UNSPECIFIED = 0;
    SYSTEM = 1;
    LIGHT = 2;
    DARK = 3;
  }

  Theme theme = 1;
  bool onboarding_done = 2;
  int32 list_page_size = 3;
}
~~~

**Quy tắc schema quan trọng:** Proto3 có default riêng như 0/false/enum đầu tiên; không luôn giống mặc định UX bạn muốn. Cần xử lý **THEME_UNSPECIFIED** thành theme SYSTEM theo quyết định ứng dụng. Không đổi số field đã phát hành để tái sử dụng cho ý nghĩa khác. Khi bỏ field, cân nhắc reserve số field/name theo hướng dẫn protobuf.

### Serializer cho Proto DataStore

Giả sử build đã cấu hình plugin protobuf và lớp **UserSettings** được generate từ schema:

~~~kotlin
object UserSettingsSerializer : Serializer<UserSettings> {

    override val defaultValue: UserSettings =
        UserSettings.getDefaultInstance()

    override suspend fun readFrom(
        input: InputStream
    ): UserSettings =
        try {
            UserSettings.parseFrom(input)
        } catch (error: InvalidProtocolBufferException) {
            throw CorruptionException(
                "Không đọc được UserSettings",
                error
            )
        }

    override suspend fun writeTo(
        value: UserSettings,
        output: OutputStream
    ) {
        value.writeTo(output)
    }
}
~~~

Import **androidx.datastore.core.Serializer**, **androidx.datastore.core.CorruptionException**, **com.google.protobuf.InvalidProtocolBufferException**, **InputStream/OutputStream** và kiểu UserSettings do protobuf plugin generate. **Serializer** thực thi trong DataStore; không giữ state mutable trong serializer và không thực hiện request HTTP tại đây.

### Tạo Proto DataStore và cập nhật cài đặt

~~~kotlin
private val Context.protoSettings:
    DataStore<UserSettings> by dataStore(
        fileName = "typed_user_settings.pb",
        serializer = UserSettingsSerializer
    )
~~~

**dataStore** thuộc package **androidx.datastore.dataStore**, khác helper **preferencesDataStore**. Chọn **một mô hình sở hữu file**. Không mở cả Preferences DataStore lẫn Proto DataStore trên **cùng một file** và không tạo nhiều active instance chồng nhau.

~~~kotlin
class ProtoSettingsRepository(
    private val context: Context
) {
    val settings: Flow<UserSettings> =
        context.protoSettings.data

    suspend fun setDarkTheme() {
        context.protoSettings.updateData { current ->
            current.toBuilder()
                .setTheme(UserSettings.Theme.DARK)
                .build()
        }
    }
}
~~~

**updateData** nhận giá trị cũ và trả về **giá trị mới**; đây là API biến đổi an toàn theo giao dịch của DataStore. Nếu muốn dùng model domain thay vì truyền protobuf message vào ViewModel, repository nên **map UserSettings thành AppSettings** rồi để UI không phụ thuộc lớp generate.

### Preferences hay Proto DataStore?

| Tiêu chí | Preferences DataStore | Proto DataStore |
|---|---|---|
| Schema compile-time | Không có một schema protobuf chung | Có |
| Key/value | Keys của Preferences, lookup có default | Typed message/field |
| Tùy chọn nhỏ, ít liên quan | Gọn, ít setup | Có thể hơi nhiều setup |
| Cấu hình nhóm nhiều trường/enum | Cần tự quy ước kiểu và default | Schema rõ, generate type |
| Thay đổi cấu trúc | Quản lý đổi key/kiểu thủ công | Theo quy tắc protobuf compatibility |
| Cơ chế đọc/ghi | data Flow, edit | data Flow, updateData |
| Là database SQL | **Không** | **Không** |

**Proto DataStore không phải “Room phiên bản nhỏ”.** Mỗi lần updateData là thay đổi một message logical; không có SQL query theo từng record, JOIN hay index. Không dùng Proto DataStore như bảng chứa hàng chục nghìn ghi chú chỉ vì message có field repeated.

## 6. Cần nhớ: DataStore không thay thế Room

Một sai lầm phổ biến là đưa tất cả dữ liệu vào **một JSON string trong Preferences DataStore**:

~~~kotlin
// Không nên cho danh sách ghi chú thay đổi thường xuyên.
val ALL_NOTES_JSON =
    stringPreferencesKey("all_notes_json")
~~~

Tại sao dễ gặp vấn đề:

- Muốn tìm ghi chú có title chứa Kotlin phải đọc toàn bộ JSON rồi parse/lọc.
- Một lần sửa nhỏ có thể phải serialize lại toàn bộ list.
- Không có SQL index, FK, JOIN hay paging tự nhiên.
- Logic hợp nhất khi hai thiết bị sửa cùng một ghi chú khó làm sạch.
- Giá trị lớn làm tăng thời gian lưu và memory usage; DataStore được thiết kế phù hợp nhất cho state nhỏ, không phải kho object dataset lớn.
- Nếu vừa lưu chỉnh sửa note vừa ghi checkpoint đồng bộ ở Room, hai store không có transaction phân tán mặc định.

**Một quy tắc hữu ích:** Nếu bạn bắt đầu viết **findNoteById()** bằng cách load toàn bộ DataStore, duyệt list và serialize lại cả object mỗi lần chỉnh, hãy xem xét chuyển sang Room.

### Khi DataStore có thể lưu một định danh?

**lastOpenedNoteId** là một key nhỏ, có thể lưu trong DataStore nếu chỉ phục vụ gợi ý UI. Nhưng:

- ID đã lưu không chứng minh ghi chú còn tồn tại hoặc tài khoản hiện tại có quyền.
- Nếu cần thay đổi **lastOpenedNoteId** atomic với một transaction Room khác, tách DataStore sẽ làm nảy sinh consistency problem; có thể lưu metadata trong Room hoặc dùng quy tắc recovery.
- Không dùng DataStore để giữ access token nhạy cảm nếu chưa có thiết kế lưu bí mật riêng.

## 7. Bộ nhớ tệp nội bộ: dữ liệu bytes ứng dụng sở hữu

**Tệp nội bộ (internal storage)** phù hợp với bytes không cần truy vấn SQL theo từng field:

- Ảnh đính kèm ghi chú được ứng dụng quản lý.
- Một tệp văn bản lớn đã nhập.
- Audio ghi âm của người dùng.
- Dữ liệu export tạm thời trước khi gửi vào URI do user chọn.
- Tệp hỗ trợ xử lý mà ứng dụng cần truy cập bằng stream.

Các API thường dùng:

| Nơi lưu | Đặc tính | Nên dùng cho |
|---|---|---|
| **context.filesDir** | Dữ liệu riêng của app, tồn tại qua process restart và thông thường cho tới khi app bị gỡ/xóa dữ liệu | Attachment gốc đang được app quản lý |
| **context.cacheDir** | Dữ liệu tạm riêng của app, hệ thống có thể dọn khi thiếu dung lượng | Thumbnail/preview có thể tái tạo |
| **context.noBackupFilesDir** | Vùng app-private không tham gia cơ chế Auto Backup thông thường | Một số dữ liệu tái tạo được hoặc không muốn đưa vào backup theo policy |
| **getExternalFilesDir(...)** | Vùng app-specific trên bộ nhớ external; khả năng sẵn có tùy thiết bị | Tệp app-specific lớn khi cần, không đồng nhất với thư mục public |
| **SAF URI** | Tệp/tài liệu user chọn do content provider quản lý | Import/export, tài liệu dùng ngoài app |
| **MediaStore URI** | Media trong bộ sưu tập dùng chung | Ảnh/audio/video có ý nghĩa chia sẻ |

**Internal files là app-private theo sandbox Android**, nhưng không thể mặc định nói rằng dữ liệu hoàn toàn không bao giờ bị backup, không thể đọc trên thiết bị đã bị root hoặc tự được mã hóa end-to-end. Dữ liệu nhạy cảm cần thêm threat model và chính sách backup/mã hóa.

### Ghi file bằng stream trên IO dispatcher

~~~kotlin
class PrivateAttachmentStore(
    private val context: Context
) {
    private val root: File
        get() = File(context.filesDir, "attachments")
            .apply { mkdirs() }

    suspend fun save(
        storageId: String,
        source: InputStream
    ): File = withContext(Dispatchers.IO) {
        require(
            storageId.matches(
                Regex("[a-zA-Z0-9_-]{1,80}")
            )
        ) {
            "storageId không hợp lệ"
        }

        val destination = File(root, storageId)
        val temporary = File(root, "$storageId.tmp")

        try {
            temporary.outputStream().use { output ->
                // Caller sở hữu source; chỉ đóng source khi
                // contract của repository quy định rõ.
                source.copyTo(output)
                output.flush()
            }

            if (!temporary.renameTo(destination)) {
                throw IOException("Không hoàn tất ghi tệp")
            }

            destination
        } catch (error: Exception) {
            temporary.delete()
            throw error
        }
    }
}
~~~

**Đây là ví dụ nhập môn về staged write, chưa phải cam kết atomic file replacement trên mọi file system.** Các điều kiện quan trọng:

- **Không dùng tên file tùy ý lấy từ API/người dùng** làm path trực tiếp. Ví dụ whitelist chỉ cho ID ngắn có ký tự an toàn, tránh path traversal kiểu **../**.
- **source.copyTo** là blocking I/O, vì vậy nằm trong **Dispatchers.IO**, không ở callback Compose Main.
- **renameTo** có thể thất bại tùy file system, trạng thái destination/thiết bị và platform; không được coi nó là giao thức ghi đè atomic bền vững tự động. Với yêu cầu chống corruption sau crash nghiêm ngặt, dùng cơ chế **AtomicFile** thích hợp hoặc chiến lược versioned file + metadata commit/recovery.
- Trường hợp hai coroutine cùng ghi **cùng storageId** có thể đạp lên một file .tmp. Production cần khóa theo ID, tên tạm duy nhất hoặc versioned immutable IDs.
- Đoạn ví dụ **không tự đóng source**. Chủ sở hữu **InputStream** chịu trách nhiệm đóng nó; nếu repository muốn sở hữu luồng, bọc cả source trong **use** và ghi rõ contract.
- Không dùng **readBytes()** cho media rất lớn khi có thể stream để tránh giữ cả file trong RAM.
- Cần quyết định có yêu cầu **fsync/sync** ở mức dữ liệu bền vững không; chỉ flush một stream không chứng minh toàn bộ bytes đã được flush tới persistent storage nếu mất điện đột ngột.

### Vì sao dùng storageId thay vì originalFileName?

Một filename như **"ghi-chu-cua-toi.jpg"** có thể có dấu cách, ký tự đặc biệt hoặc trùng với file khác. Khi lưu nội bộ, tốt hơn là sinh **UUID hoặc ID bất biến** làm tên file, còn tên gốc (đã sanitize) lưu ở metadata của Room.

~~~text
storageId = "a3b24fa1_42e4_9d30"
displayName = "anh-hop-nhom.jpg"
mimeType = "image/jpeg"
roomAttachmentId = "att-42"
~~~

Như vậy **displayName** dùng cho UI/export, **storageId** dùng cho việc quản lý tệp local, và không có dữ liệu path tùy ý chảy trực tiếp vào đường dẫn trên đĩa.

## 8. Cache không phải dữ liệu người dùng cần giữ

Một file thumbnail 80 KB có thể được tạo từ ảnh gốc. Nếu mất thumbnail, ứng dụng chỉ cần tạo lại. Đó là dữ liệu phù hợp với **cacheDir**.

Một ảnh chụp mới trong lúc offline, chưa upload và chưa có bản nào khác, **không phải cache**. Nếu lưu nó trong cacheDir, Android có thể dọn dữ liệu khi thiếu dung lượng và người dùng mất ảnh.

| Dữ liệu | Có thể mất an toàn không? | Nơi gợi ý |
|---|---|---|
| Thumbnail sinh từ attachment gốc còn tồn tại | Có thể tạo lại | cacheDir |
| File HTTP download có thể tải lại và checksum được | Có thể tải lại | Cache hoặc vùng download staging theo policy |
| Ghi âm mới chưa đồng bộ | **Không** | filesDir hoặc vùng app-specific có chính sách bền vững |
| Ghi chú text người dùng vừa tạo | **Không** | Room |
| Preview PDF được dựng lại từ note | Có thể dựng lại | cacheDir |
| PDF người dùng đã xuất và muốn giữ bên ngoài app | Theo user chọn | SAF URI/document provider |
| Con trỏ đồng bộ của Room transaction | **Không nên làm mất tùy tiện** | Room cùng dữ liệu liên quan |

**Không tự xóa những file đang upload hoặc chưa được đồng bộ chỉ vì app nhận sự kiện low storage.** Dọn cache được phép phải dựa trên phân loại dữ liệu có thể tái tạo. Khi hết dung lượng, cần báo lỗi lưu rõ ràng, giữ metadata hợp lệ và cho phép retry.

### Dữ liệu app-specific trên external storage

**External** trong Android không luôn có nghĩa “thẻ SD tháo rời”; nó là hệ vùng lưu trữ được hệ thống định nghĩa, có thể nằm trên bộ nhớ trong. **getExternalFilesDir(...)** là vùng app-specific, khác với tệp public trong Downloads/Pictures. Nó có thể không khả dụng hoặc bị tháo ở một số cấu hình, và dữ liệu thường bị xóa khi gỡ app. Nếu yêu cầu luôn truy cập được, cân nhắc **filesDir** và xác minh khả dụng của volume trước khi ghi.

## 9. Xuất tệp để người dùng giữ: Storage Access Framework

Giả sử người dùng nhấn **Xuất ghi chú thành JSON**. Yêu cầu khác với lưu nội bộ:

- Người dùng muốn chọn tên và vị trí.
- Tệp cần tồn tại độc lập với dữ liệu riêng của ứng dụng.
- Một document provider có thể là bộ nhớ cục bộ hoặc dịch vụ đám mây.
- App phải làm việc qua **content:// URI**, không tự đoán filesystem path.

Dùng **Storage Access Framework (SAF)**, ví dụ **ActivityResultContracts.CreateDocument**.

~~~kotlin
@Composable
fun ExportNotesButton(
    onExportUriChosen: (Uri) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        contract = ActivityResultContracts
            .CreateDocument("application/json")
    ) { uri: Uri? ->
        uri?.let(onExportUriChosen)
    }

    Button(
        onClick = {
            launcher.launch("notes-export.json")
        }
    ) {
        Text("Xuất ghi chú")
    }
}
~~~

**Cần import:** Compose **rememberLauncherForActivityResult**, **Button/Text**, AndroidX ActivityResultContracts và **android.net.Uri**. Khi callback nhận null, người dùng có thể đã hủy picker; **không coi đó là lỗi ghi file hoặc tự tạo một file ở nơi khác**.

### Viết vào URI được chọn

Một repository có thể nhận ContentResolver qua application context:

~~~kotlin
class NotesExportRepository(
    private val context: Context
) {
    suspend fun exportJson(
        destination: Uri,
        json: String
    ) = withContext(Dispatchers.IO) {
        val stream = context.contentResolver
            .openOutputStream(destination, "wt")
            ?: throw IOException("Không mở được tệp xuất")

        stream.use { output ->
            output.writer(Charsets.UTF_8).use { writer ->
                writer.write(json)
            }
        }
    }
}
~~~

**Giới hạn của ví dụ:** Chuỗi JSON đã được tạo sẵn; với export rất lớn, hãy tạo JSON bằng streaming writer/đọc dữ liệu Room theo trang, tránh xây toàn bộ text trong RAM. Mã này minh họa việc viết qua URI do user cấp, không thực hiện atomic commit xuyên qua mọi document provider. Một số provider có thể không hỗ trợ mọi mode; ứng dụng cần bắt lỗi, thử lại hoặc thông báo kết quả phù hợp.

**Không tự biến Uri thành File path** bằng cách lấy **uri.path** rồi gọi File(uri.path). URI của SAF là định danh của **content provider**, không phải đường dẫn file mà app mặc nhiên có quyền mở. Luôn dùng **ContentResolver.openInputStream/openOutputStream** hoặc API document provider phù hợp.

### Quyền truy cập có kéo dài mãi không?

Không nên giả định một URI vừa chọn được dùng mãi mãi trong mọi tình huống. Với **OpenDocument**, nếu cần truy cập lâu dài và provider hỗ trợ, có thể dùng **takePersistableUriPermission** với grant flags phù hợp. Với **CreateDocument**, cách xử lý grant và khả năng lưu permission cần theo contract/Intent thực tế; không tự gọi persistable grant thiếu quyền được cấp. Nếu app chỉ xuất ngay, hãy dùng URI ngay trong luồng trả về, không lưu nó như một path vô hạn.

**Đặc biệt với thông tin riêng tư:** Người dùng chọn nơi xuất có thể là dịch vụ đám mây đồng bộ hoặc thư mục chia sẻ. Không nên mặc định xuất toàn bộ nội dung ghi chú bí mật nếu UI chưa thông báo rõ phạm vi dữ liệu.

## 10. Chia sẻ tệp nội bộ khác xuất tệp

Một use case khác là **Chia sẻ PDF ghi chú qua ứng dụng nhắn tin**. File gốc nằm trong **filesDir** của ứng dụng; một ứng dụng khác không thể dùng trực tiếp đường dẫn private.

**Không gửi file:// URI** và không tự bật quyền truy cập thư mục nội bộ. Android thường yêu cầu content URI có cấp quyền tạm, qua **FileProvider** hoặc API chia sẻ thích hợp.

Luồng:

~~~text
File private trong filesDir
        ↓
FileProvider tạo content:// URI được kiểm soát
        ↓
ACTION_SEND với EXTRA_STREAM
        ↓
FLAG_GRANT_READ_URI_PERMISSION
        ↓
Ứng dụng nhận đọc nội dung được chia sẻ
~~~

Khái niệm chính:

- Khai báo **FileProvider** và XML paths giới hạn đúng thư mục được phép chia sẻ.
- Dùng **FileProvider.getUriForFile(...)** với authority được cấu hình.
- Gửi **Intent.ACTION_SEND**, MIME phù hợp và **Intent.EXTRA_STREAM**.
- Cấp quyền đọc tạm bằng **FLAG_GRANT_READ_URI_PERMISSION**; cân nhắc **ClipData** để grant URI nhất quán cho các trường hợp phức tạp.
- Không lộ toàn bộ folder attachments chỉ để chia sẻ một file.
- Không tự động gửi các bản nháp chưa được người dùng chọn.

**FileProvider chỉ là cầu chia sẻ URI**, không phải một kho lưu trữ mới và không làm dữ liệu private được mã hóa. Nếu mục tiêu là “xuất để user lưu lại lâu dài”, dùng SAF/CreateDocument thường trực tiếp hơn một share intent tạm thời.

## 11. MediaStore, Photo Picker và khác biệt với SAF

**Không phải tệp nào cũng nên đặt trong filesDir**. Android có những API khác nhau theo ý định sử dụng:

- **Photo Picker**: người dùng **chọn** ảnh/video đã có để ứng dụng đọc qua URI được cấp.
- **MediaStore**: ứng dụng **tạo, truy vấn và quản lý** media trong thư viện chia sẻ theo quy tắc scoped storage.
- **Storage Access Framework**: người dùng chọn **document bất kỳ** hoặc nơi tạo một document.
- **Internal files**: nội dung ứng dụng tự quản lý, không cần hiển thị trong thư viện ảnh chung.

### Chọn ảnh đính kèm bằng Photo Picker

~~~kotlin
@Composable
fun ChooseNoteImage(
    onImageChosen: (Uri) -> Unit
) {
    val picker = rememberLauncherForActivityResult(
        contract = ActivityResultContracts.PickVisualMedia()
    ) { uri: Uri? ->
        uri?.let(onImageChosen)
    }

    Button(
        onClick = {
            picker.launch(
                PickVisualMediaRequest(
                    ActivityResultContracts.PickVisualMedia
                        .ImageOnly
                )
            )
        }
    ) {
        Text("Chọn ảnh đính kèm")
    }
}
~~~

Khi người dùng chọn ảnh, app nhận **content URI**. Nếu hình ảnh đó cần trở thành một **đính kèm bền vững chỉ ứng dụng quản lý**, nên **đọc qua ContentResolver và copy bytes vào filesDir** theo chính sách của repository, sau đó ghi metadata vào Room. Không lưu một URI được cấp tạm rồi giả định sau khi reboot/revoke vẫn đọc được.

**Không cần quyền đọc toàn bộ thư viện ảnh** chỉ để người dùng chọn một ảnh bằng Photo Picker. Những phiên bản Android/cấu hình fallback có quy tắc khác nhau về picker, URI grant và thời hạn truy cập; kiểm tra hợp đồng Activity Result của thư viện đang dùng.

### Xuất ảnh vào thư viện chung bằng MediaStore

Khi app tạo một ảnh PNG mới và người dùng muốn ảnh xuất hiện trong khu vực Pictures, có thể dùng **MediaStore**. Ví dụ định hướng cho Android 10+:

~~~kotlin
suspend fun savePngToSharedPictures(
    context: Context,
    source: InputStream,
    displayName: String
): Uri = withContext(Dispatchers.IO) {
    val resolver = context.contentResolver

    val values = ContentValues().apply {
        put(
            MediaStore.Images.Media.DISPLAY_NAME,
            displayName
        )
        put(
            MediaStore.Images.Media.MIME_TYPE,
            "image/png"
        )
        put(
            MediaStore.Images.Media.RELATIVE_PATH,
            "Pictures/NotesApp"
        )
        put(
            MediaStore.Images.Media.IS_PENDING,
            1
        )
    }

    val uri = resolver.insert(
        MediaStore.Images.Media.EXTERNAL_CONTENT_URI,
        values
    ) ?: throw IOException("Không tạo được media item")

    try {
        val output = resolver.openOutputStream(uri)
            ?: throw IOException("Không mở được media")

        output.use { destination ->
            source.copyTo(destination)
        }

        values.clear()
        values.put(
            MediaStore.Images.Media.IS_PENDING,
            0
        )
        resolver.update(uri, values, null, null)
        uri
    } catch (error: Exception) {
        resolver.delete(uri, null, null)
        throw error
    }
}
~~~

**Giới hạn:** đoạn này dành cho **Android API 29+** vì dùng **IS_PENDING** và **RELATIVE_PATH**. Cần branch hoặc chiến lược khác nếu ứng dụng hỗ trợ phiên bản cũ, cùng import **ContentValues, MediaStore, Uri, InputStream, IOException**. Nguồn InputStream do caller sở hữu; kết thúc thao tác caller cần đóng nguồn. Bản sản phẩm cần kiểm tra MIME/file content, tránh tên file nguy hiểm và xử lý các trường hợp provider từ chối update/delete.

**IS_PENDING** giúp chưa công bố media đang ghi dở; nó không thay thế error handling. Nếu cập nhật pending thành 0 không thành công, không nên báo người dùng đã hoàn tất. Với quyền sở hữu media trên các phiên bản Android khác nhau, đọc/sửa những media **không do ứng dụng tạo** có yêu cầu permission hoặc yêu cầu sự đồng ý riêng.

### Phạm vi chọn API

| Việc người dùng yêu cầu | API nên xem xét |
|---|---|
| “Chọn một ảnh sẵn có để gắn vào ghi chú” | Photo Picker |
| “Chọn một tệp PDF từ điện thoại hoặc cloud” | SAF OpenDocument |
| “Xuất bản ghi chú thành JSON và chọn nơi lưu” | SAF CreateDocument |
| “Lưu ảnh vừa dựng vào album Pictures chung” | MediaStore |
| “Giữ ảnh private để hiển thị trong ghi chú” | Internal files + Room metadata |
| “Chia sẻ tệp private qua ứng dụng khác trong một lần” | FileProvider/Share Intent |

**Đừng tự biến đường dẫn /sdcard/Downloads/... thành giao diện truy cập công khai cho mọi Android mới**. Android dùng scoped storage, content provider và permission grant để kiểm soát truy cập.

## 12. Mô hình dữ liệu hỗn hợp: metadata trong Room, bytes ở file

Tình huống thực tế: một ghi chú có **3 ảnh JPEG và 1 bản ghi âm**, mỗi file có thể từ vài trăm KB đến hàng chục MB. Room cần biết ghi chú nào có tệp gì và sync tới đâu; UI không cần truy vấn bytes để hiển thị danh sách.

Đề xuất một bảng metadata:

~~~kotlin
@Entity(
    tableName = "attachments",
    foreignKeys = [
        ForeignKey(
            entity = NoteEntity::class,
            parentColumns = ["id"],
            childColumns = ["noteId"],
            onDelete = ForeignKey.CASCADE
        )
    ],
    indices = [
        Index(value = ["noteId"])
    ]
)
data class AttachmentEntity(
    @PrimaryKey val id: String,
    val noteId: String,
    val storageId: String,
    val displayName: String,
    val mimeType: String,
    val byteCount: Long,
    val checksumSha256: String?,
    val uploadState: String
)
~~~

**Cần chú ý:** NoteEntity ở mục 3 dùng **id: String** và phải khai báo cả NoteEntity/AttachmentEntity trong RoomDatabase. Chỉ nên dùng **uploadState: String** minh họa; sản phẩm có thể dùng enum với TypeConverter và các giá trị rõ ràng như LOCAL_ONLY, PENDING, UPLOADING, SYNCED, FAILED. Nếu app dùng chung database nhiều account, cần thêm scope key và query/foreign key phù hợp; không trộn metadata giữa tài khoản.

DAO:

~~~kotlin
@Dao
interface AttachmentDao {

    @Query(
        "SELECT * FROM attachments " +
            "WHERE noteId = :noteId ORDER BY id"
    )
    fun observeForNote(
        noteId: String
    ): Flow<List<AttachmentEntity>>

    @Upsert
    suspend fun upsert(attachment: AttachmentEntity)

    @Query(
        "DELETE FROM attachments WHERE id = :id"
    )
    suspend fun delete(id: String): Int
}
~~~

**Không cần cột bytes trong AttachmentEntity**. **storageId** ánh xạ đến file private đã được quản lý; repository chịu trách nhiệm xác minh ID, đọc stream và xử lý missing file. **displayName** dùng cho UI, không dùng trực tiếp làm đường dẫn.

### Một màn hình sẽ truy cập dữ liệu như thế nào?

~~~mermaid
flowchart TD
    UI["Compose NoteDetail"] --> VM["NoteDetailViewModel"]
    VM --> REPO["NoteRepository"]
    REPO --> DB["Room: Note + Attachment metadata"]
    REPO --> FILE["PrivateAttachmentStore: bytes"]
    DB --> FLOW["StateFlow UI"]
    FLOW --> UI
    FILE --> PREVIEW["Giải mã ảnh / phát audio theo lifecycle"]
    PREVIEW --> UI
    REPO --> WORK["WorkManager: upload pending"]
~~~

- **Room** trả title/body và metadata attachments.
- **PrivateAttachmentStore** mở InputStream khi người dùng muốn xem hoặc gửi file.
- **Thumbnail** có thể được tạo rồi cache để tránh decode ảnh gốc khổng lồ trong UI.
- **WorkManager** upload file khi có mạng, ghi trạng thái vào Room để UI cập nhật.
- **ViewModel** không giữ InputStream mở lâu qua configuration change; repository/loader quản lý vòng đời stream theo yêu cầu.

**Nếu file thiếu nhưng Room còn metadata**, UI cần biểu diễn trạng thái Missing/DownloadNeeded/Retry chứ không crash. Đây là lỗi consistency có thể khắc phục, không phải tình huống bất khả thi.

## 13. Room và hệ thống tệp không có một transaction chung

Đây là tình huống cần phân tích kỹ khi kết hợp **Room + files**.

Giả sử người dùng chụp ảnh và gắn vào ghi chú. Hai thao tác cần thành công:

1. **Ghi bytes vào file**.
2. **Ghi metadata attachment vào Room**.

Một transaction Room **không tự rollback thao tác ghi filesystem**:

~~~text
A. Ghi file thành công.
B. Tiến hành INSERT attachment trong Room.
C. Room insert thất bại.
D. File đã có nhưng không có row trỏ đến = orphan file.
~~~

Chiều ngược lại cũng có vấn đề:

~~~text
A. INSERT metadata vào Room.
B. Chưa ghi xong file bytes.
C. Process bị hệ thống kết thúc.
D. Room có row nhưng file thiếu hoặc bị ghi dở.
~~~

### Quy trình staged file + metadata commit

Một thiết kế có thể khôi phục:

1. Tạo **attachmentId/storageId** mới không trùng và xác minh noteId/session.
2. Copy bytes vào một **tệp staging**, tính checksum/byteCount nếu cần.
3. Đóng/flush tệp; theo mức bảo đảm yêu cầu, sử dụng chiến lược atomic write/versioned files phù hợp.
4. Đưa file thành bản hoàn chỉnh trong vùng private (không overwrite file cũ đang được tham chiếu).
5. **Chỉ sau đó**, dùng Room transaction ghi metadata của file hoàn chỉnh và trạng thái upload PENDING.
6. Nếu transaction thất bại, cố gắng xóa file mới; nếu crash trước cleanup, để một **orphan file** được dọn sau bằng job reconciliation.
7. Khi app khởi động hoặc Worker bảo trì chạy, so sánh file store với metadata và xử lý orphan/missing theo chính sách.

~~~mermaid
flowchart TD
    PICK["Người dùng chọn tệp"] --> COPY["Copy vào file staging"]
    COPY --> VERIFY{"Bytes/checksum hợp lệ?"}
    VERIFY -->|Không| ERR["Xóa staging, thông báo lỗi"]
    VERIFY -->|Có| FINAL["Finalize file có ID bất biến"]
    FINAL --> TX["Room transaction: ghi metadata"]
    TX --> OK{"Commit?"}
    OK -->|Có| READY["Attachment READY / PENDING_UPLOAD"]
    OK -->|Không| CLEAN["Cleanup file or reconcile sau crash"]
    READY --> WM["WorkManager upload"]
~~~

**Vì sao dùng storageId mới bất biến?** Nếu sửa ảnh, tốt hơn là ghi file phiên bản mới, cập nhật metadata trỏ sang file mới, rồi xóa phiên bản cũ **sau khi** Room commit. Overwrite cùng file khi Room còn trỏ tới nó có thể khiến người dùng đọc được một bản ghi nửa chừng hoặc không khớp checksum.

### Phân biệt consistency và atomicity

- **Room atomicity**: SQLite transaction của metadata hoàn thành hoặc rollback.
- **Atomic file write/replacement**: cần giải pháp filesystem phù hợp, không tự đạt được chỉ vì dùng tệp .tmp.
- **Cross-store consistency**: cuối cùng Room row và bytes phải tương ứng, đạt được bằng staging/commit/cleanup và recovery.
- **Remote sync correctness**: server xác nhận file đã được nhận, bản local dirty được xử lý theo trạng thái; không được tự coi upload hoàn tất sau một lần gọi HTTP.

Nếu nghiệp vụ yêu cầu mức độ bảo toàn dữ liệu cao, cần thiết kế rõ hơn về **fsync, content checksum, transaction log/outbox và chính sách xử lý disk full**; không tuyên bố một dòng renameTo bảo đảm chống mất điện ở mọi thiết bị.

### Xóa attachment cũng có thứ tự

Không xóa file trước nếu Room vẫn có row được UI đọc. Một hướng:

1. Đánh dấu metadata **DELETING** hoặc tombstone trong Room.
2. UI không còn hiển thị attachment đó.
3. Xóa file vật lý khi không còn reader/worker cần sử dụng.
4. Xóa/hoàn tất metadata sau khi file cleanup xong.
5. Nếu crash, job bảo trì tiếp tục xử lý trạng thái DELETING.

**ForeignKey.CASCADE** tự xóa **row Room** khi xóa note, nhưng không xóa file bytes bên ngoài SQLite. Nếu phụ thuộc cascade, cần một cơ chế phát hiện file orphan hoặc lưu hàng đợi dọn file trước khi mất danh sách ID. Đừng cho rằng “Room cascade” tương đương “xóa hết ảnh trên đĩa”.

## 14. Không chặn giao diện: DAO suspend, DataStore Flow, file IO

Trong cùng một màn hình Compose, ba loại storage có đặc tính thực thi khác nhau:

| Kho | Đọc thường gặp | Ghi thường gặp | Giao tiếp với UI |
|---|---|---|---|
| **Room** | DAO Flow hoặc suspend query | suspend DAO, withTransaction | StateFlow/ViewModel |
| **Preferences DataStore** | data: Flow<Preferences> | edit { ... } | StateFlow/ViewModel |
| **Proto DataStore** | data: Flow<UserSettings> | updateData { ... } | StateFlow/ViewModel |
| **Internal file** | InputStream, đọc theo chunk, decode media | OutputStream, staged/atomic write | suspend repository + state, Dispatchers.IO |
| **SAF/MediaStore** | ContentResolver.openInputStream | ContentResolver.openOutputStream | Activity Result + repository trên IO |

**Room/DataStore đã cung cấp API bất đồng bộ**. Bạn thường không cần bọc mọi câu gọi DAO suspend/edit DataStore trong **withContext(Dispatchers.IO)** chỉ để tránh Main: các thư viện quản lý I/O phù hợp. Ngược lại, **FileInputStream, FileOutputStream, ContentResolver.openInputStream/openOutputStream và source.copyTo** là các API I/O chặn thread, nên repository cần dùng dispatcher I/O hoặc API bất đồng bộ tương ứng.

**Một suspend function không tự trở thành nonblocking** nếu bạn gọi blocking I/O trực tiếp trước khi suspend. Ví dụ:

~~~kotlin
suspend fun unsafeCopy(
    input: InputStream,
    output: OutputStream
) {
    input.copyTo(output) // Chặn thread đang chạy hàm.
}
~~~

Phiên bản main-safe:

~~~kotlin
suspend fun copyAttachmentSafely(
    input: InputStream,
    output: OutputStream
) = withContext(Dispatchers.IO) {
    input.copyTo(output)
}
~~~

**Cần quản lý ownership của stream** để đóng input/output đúng lúc. Ví dụ copyAttachmentSafely không tự đóng, vì hợp đồng chỉ nhận stream do caller sở hữu. Trong code thực tế, caller có thể bọc **use** quanh các luồng tương ứng.

### CPU nặng không được mặc định là I/O

Giải mã ảnh cực lớn, nén nhiều file, xây JSON khổng lồ hoặc tính checksum trên nhiều GB có thể vừa có I/O vừa có CPU. Cần đo và tách phần công việc phù hợp; **Dispatchers.Default** có thể dành cho bước CPU nặng, **Dispatchers.IO** cho blocking stream. Không tạo một coroutine mới trên Main cho từng chunk rồi thực hiện compression đồng bộ ngay trong callback UI.

### WorkManager không thay tất cả các thao tác lưu ngắn

Nếu người dùng đổi theme, hãy dùng DataStore **edit** và cập nhật UI. Không cần enqueue WorkManager cho một Boolean. Nếu người dùng bấm Lưu ghi chú ngắn, dùng Room DAO suspend trực tiếp qua ViewModel/repository để phản hồi local. **WorkManager dành cho công việc cần bền vững và ràng buộc nền**, ví dụ upload attachment hoặc đồng bộ batch khi có mạng.

## 15. Ghép các nguồn state trong ViewModel, không làm storage ở Composable

Một màn hình Settings cần giá trị theme/sort order từ DataStore; danh sách ghi chú cần dữ liệu từ Room; attachment cần metadata/thumbnail theo từng ghi chú.

**Không gọi trực tiếp DataStore.edit hoặc DAO.upsert trong thân Composable**. Composable có thể được chạy lại khi recomposition.

ViewModel quản lý cài đặt:

~~~kotlin
class SettingsViewModel(
    private val repository: PreferencesSettingsRepository
) : ViewModel() {

    val uiState: StateFlow<AppSettings> =
        repository.settings.stateIn(
            scope = viewModelScope,
            started = SharingStarted.WhileSubscribed(5_000L),
            initialValue = AppSettings()
        )

    fun onDarkThemeSelected(enabled: Boolean) {
        viewModelScope.launch {
            try {
                repository.setDarkTheme(enabled)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: IOException) {
                // Ứng dụng thật phát error state/snackbar.
                // Không thông báo đã lưu nếu edit lỗi.
            }
        }
    }
}
~~~

UI Compose:

~~~kotlin
@Composable
fun SettingsRoute(
    viewModel: SettingsViewModel
) {
    val settings by viewModel.uiState
        .collectAsStateWithLifecycle()

    Row {
        Text("Giao diện tối")
        Switch(
            checked = settings.darkTheme,
            onCheckedChange =
                viewModel::onDarkThemeSelected
        )
    }
}
~~~

**Đây là ví dụ đơn giản cho theme Boolean.** Trong app thực tế, nếu có ba chế độ System/Light/Dark, không nên mô hình chỉ bằng một Boolean vì không thể biểu diễn System; dùng enum/string đã validate hoặc Proto enum. Chuỗi UI cần chuyển sang **stringResource** để hỗ trợ localization.

### Cập nhật state hai chiều phải rõ

~~~text
Người dùng đổi theme trong Compose
             ↓
SettingsViewModel.onDarkThemeSelected
             ↓
PreferencesSettingsRepository.setDarkTheme
             ↓
DataStore.edit commit
             ↓
DataStore.data Flow phát giá trị mới
             ↓
ViewModel.uiState
             ↓
Compose vẽ theme mới
~~~

Nếu write thất bại, đừng coi việc Switch đã nhận onCheckedChange là dữ liệu đã được lưu. Ví dụ ở trên giữ **single source of truth** từ DataStore; UI chỉ phản ánh state mà repository phát. UX có thể thêm trạng thái **Saving/Error** và feedback phù hợp.

### Màn hình ghi chú tích hợp nhiều kho

- **Room Flow** cung cấp notes/attachments metadata.
- **DataStore Flow** cung cấp sort order/theme hiện hành.
- ViewModel có thể **combine** hai Flow ở tầng phù hợp để tạo danh sách hiển thị.
- Nếu sort order ảnh hưởng câu SQL/Paging, tốt hơn là đổi query bằng **flatMapLatest** hoặc tham số repository thay vì tải cả bảng về rồi sort nặng trong Composable.
- Image loader đọc file private và cache thumbnail; UI không giữ InputStream trong state.

**Không lưu toàn bộ note/attachment bytes trong SavedStateHandle hoặc rememberSaveable**. Chỉ lưu input nhỏ như noteId, tab hoặc lựa chọn UI có thể khôi phục; dữ liệu chính lấy lại từ kho có vòng đời phù hợp.

## 16. Migration: SharedPreferences, schema Proto và Room

Dự án cũ có thể đã dùng **SharedPreferences** cho theme và sort order; ứng dụng nâng cấp muốn chuyển sang DataStore. Migration cần đảm bảo:

1. Đọc giá trị cũ từ đúng file SharedPreferences.
2. Ánh xạ các key cũ thành schema mới.
3. Không đọc và ghi đồng thời cùng một loại setting từ cả hai nguồn trong thời gian dài.
4. Có logic khi source chưa tồn tại, key thiếu hoặc giá trị không hợp lệ.
5. Test trường hợp app được nâng cấp từ phiên bản cũ có dữ liệu thật.
6. Không xóa dữ liệu cũ trước khi kiểm chứng migration thành công.

**Preferences DataStore** có cơ chế **SharedPreferencesMigration** được cấu hình trong quá trình tạo DataStore. Ví dụ khái niệm:

~~~kotlin
val Context.migratedSettings:
    DataStore<Preferences> by preferencesDataStore(
        name = "migrated_user_settings",
        produceMigrations = { context ->
            listOf(
                SharedPreferencesMigration(
                    context,
                    "old_settings"
                )
            )
        }
    )
~~~

Cần import **SharedPreferencesMigration** và API preferencesDataStore của phiên bản được dùng. Đây là **một file DataStore khác để minh họa migration**, không phải yêu cầu tạo thêm DataStore cùng mục đích trong ứng dụng. Nếu sản phẩm đang dùng **settingsDataStore** ở mục 4, nên cấu hình migration trên **chính owner thống nhất của file đó** thay vì duy trì hai nguồn cài đặt song song.

**Lưu ý:** Tên/kiểu key không tương thích có thể cần một migration tùy biến thay vì sao chép tự động. Không assume mọi kiểu SharedPreferences đều map thẳng vào mọi kiểu Proto.

### Proto schema migration

Proto fields có **field number**, không phải chỉ tên. Đổi tên field nhưng giữ number và wire type tương thích có thể là một kiểu thay đổi khác hẳn tái sử dụng number cho trường không liên quan. Cần tuân thủ quy tắc forward/backward compatibility của Protocol Buffers.

- Không tái sử dụng số field đã loại bỏ.
- Với enum, giữ giá trị số cũ và xác định cách xử lý unknown/unspecified values.
- Khi thay đổi ngữ nghĩa, có thể cần field mới + migration/application mapping.
- Test đọc dữ liệu do các phiên bản cũ đã ghi.
- Xử lý dữ liệu corruption bằng chính sách rõ thay vì xóa silently.

### Room migration

Room có schema và migration độc lập. Nếu thêm cột metadata hoặc đổi quan hệ giữa note và attachment, cần migration tương ứng và kiểm thử. **Không dùng destructive migration như lựa chọn mặc định cho dữ liệu ghi chú offline** vì những nội dung chưa upload có thể mất.

### Migration giữa ba kho khó hơn một migration trong một kho

Di chuyển một JSON chứa toàn bộ notes từ DataStore sang Room thường gồm:

1. Đọc source cũ.
2. Parse/validate.
3. Ghi vào Room theo transaction hoặc staging.
4. Ghi dấu mốc migration đã hoàn tất và có cách retry idempotent.
5. Chỉ sau đó cleanup source cũ.

Vì **DataStore và Room không có transaction chung**, phải thiết kế idempotency/restart recovery: sau crash khi Room đã ghi xong nhưng marker chưa cập nhật, lần sau migration chạy lại không được nhân đôi notes. Gắn stable IDs và upsert đúng thường giúp xử lý replay, nhưng cần test.

## 17. Đa tài khoản: kho local phải được cô lập theo scope

Một thiết bị có thể có tài khoản A và B. Nếu lưu tất cả dữ liệu trong một bảng notes với id trùng giữa hai account, hoặc dùng một **lastOpenedNoteId** toàn app rồi tự mở khi login B, có thể xảy ra lẫn dữ liệu.

| Loại dữ liệu | Chiến lược cô lập nên xét |
|---|---|
| Room notes và attachments | Database riêng theo account hoặc composite key/scope filter kiểm soát nghiêm |
| DataStore cài đặt toàn app | Có thể dùng một store chung cho theme toàn app |
| DataStore cài đặt theo account | Key theo account hoặc store được tạo/quản lý theo scope với lifecycle rõ |
| Tệp đính kèm private | Root namespace theo account và storageId không trùng; không expose path tự do |
| Cache thumbnail | Key gồm account/attachment version; xóa đúng scope khi logout |
| WorkManager sync work | Unique work và request gắn đúng account; vô hiệu work cũ nếu cần |
| Export SAF | Chỉ xuất dữ liệu account được phép khi người dùng xác nhận |

**Một file DataStore có thể chứa key riêng theo account**, nhưng đó không tự động tương đương bảo vệ quyền. Nếu dữ liệu nhạy cảm cần kiểm soát, thiết kế authentication/session, cách ly cache, luồng logout và backend authorization phải thống nhất.

### Khi logout

Tùy chính sách sản phẩm:

- Ngừng hiển thị nội dung note của account A **ngay**.
- Cancel/stop request và Worker gắn account A nếu không còn được phép chạy.
- Dừng collector UI và không tiếp tục bind metadata/tệp của account A ở màn hình B.
- Xóa những tệp/cache bí mật phải xóa theo quy định.
- Không xóa bản nháp local chưa upload nếu sản phẩm cần bảo toàn mà chưa có phương án export/recovery được người dùng đồng ý; đây là quyết định bảo mật và trải nghiệm cần mô tả rõ.
- Xóa/đổi key theo account phù hợp, không dùng một ID cũ như bằng chứng có quyền đọc.
- Backend vẫn phải kiểm quyền theo mỗi request; biết đường dẫn, storageId hoặc cursor không có nghĩa được truy cập tài nguyên.

## 18. Bảo mật: private storage khác mã hóa dữ liệu

Một nhầm lẫn nguy hiểm là: “DataStore nằm trong sandbox nên an toàn cho mọi bí mật.” Cần phân biệt:

1. **App sandbox**: giới hạn các ứng dụng bình thường khác truy cập file private.
2. **Encryption at rest**: dữ liệu trên đĩa được mã hóa với khóa được bảo vệ phù hợp.
3. **Backup policy**: dữ liệu có được sao lưu/khôi phục sang thiết bị mới hay không.
4. **Access control**: tài khoản hiện tại có được phép đọc ghi chú/attachment đó không.
5. **Transport security**: dữ liệu gửi qua network được xác thực/bảo vệ thế nào.
6. **Device compromise**: root, malware có đặc quyền, thiết bị bị mở khóa hoặc debug không được kiểm soát.

**Room, Preferences DataStore, Proto DataStore và filesDir không tự cung cấp giải pháp mã hóa riêng phù hợp cho mọi dữ liệu bí mật chỉ nhờ chọn thư viện.** Nếu cần lưu refresh token, private key hoặc nội dung nhạy cảm, hãy sử dụng cơ chế quản lý thông tin xác thực và khóa được khuyến nghị cho threat model cụ thể (ví dụ thiết kế dựa trên **Android Keystore**), không ghi plaintext vào một key DataStore tùy tiện.

### Không dùng DataStore như kho password tự chế

~~~kotlin
// Không nên với bí mật nhạy cảm nếu thiếu thiết kế bảo vệ:
val PASSWORD =
    stringPreferencesKey("user_password")
~~~

Một cờ như **dark_theme=true** và một secret dùng để đăng nhập có **mức rủi ro khác nhau**. Không vì cùng dạng String mà chọn cùng kho lưu trữ một cách máy móc.

### Backup và dữ liệu nội bộ

Hệ thống backup Android có thể sao lưu nhiều loại dữ liệu app-private theo chính sách manifest, backup rules, phiên bản Android và cấu hình thiết bị. **Không nên tuyên bố filesDir hoặc DataStore “chắc chắn không được sao lưu”**. Nếu dữ liệu không được phép backup, phải cấu hình đúng **data extraction/backup rules** và kiểm tra behavior trên các phiên bản hỗ trợ.

**noBackupFilesDir** là một công cụ cho dữ liệu mà bạn không muốn thuộc cơ chế Auto Backup thông thường, nhưng không thay thế bảo vệ khóa và policy truy cập. Với dữ liệu phải đồng bộ đa thiết bị, ngược lại cần xác định rõ source of truth server và bản nào thuộc phạm vi backup.

### MIME type và file không tin cậy

Khi import file qua SAF/Photo Picker:

- URI, displayName, MIME type và extension là thông tin tham khảo, không đủ chứng minh nội dung an toàn.
- Kiểm tra kích thước/giới hạn stream trước và trong lúc copy.
- Với parser ảnh/PDF/JSON, xử lý lỗi nội dung hỏng, file quá lớn hoặc định dạng lạ.
- Không dùng tên tệp gốc làm path trực tiếp; tránh directory traversal.
- Không lưu raw content URI hoặc đường dẫn private nhạy cảm vào log không cần thiết.
- Không mở URI từ deep link mà không validate quyền truy cập và scheme/provider theo nhu cầu.

**An toàn là thuộc tính của toàn bộ đường dữ liệu**, không phải chỉ của lựa chọn Room hay DataStore.

## 19. Đồng bộ ngoại tuyến với WorkManager: file và metadata có hai tiến độ

Khi người dùng tạo note có ảnh lúc không có mạng:

~~~text
1. Room ghi note = dirty.
2. File ảnh được lưu private, metadata = PENDING_UPLOAD.
3. Compose quan sát Room và hiển thị note/thumbnail local.
4. WorkManager chờ điều kiện mạng phù hợp.
5. Worker upload metadata/note và bytes theo contract.
6. Backend xác nhận từng đối tượng; Room cập nhật trạng thái tương ứng.
7. UI phân biệt "Đã lưu trên thiết bị" và "Đã đồng bộ".
~~~

**Không đánh dấu file SYNCED chỉ vì request HTTP đã được bắt đầu**. Cần kết quả được server xác nhận theo API, có thể gồm checksum, version hoặc ID server.

Ví dụ Worker minh họa:

~~~kotlin
class UploadAttachmentsWorker(
    appContext: Context,
    workerParams: WorkerParameters,
    private val repository: AttachmentSyncRepository
) : CoroutineWorker(appContext, workerParams) {

    override suspend fun doWork(): Result = try {
        repository.uploadPending()
        Result.success()
    } catch (cancelled: CancellationException) {
        throw cancelled
    } catch (network: IOException) {
        Result.retry()
    } catch (unexpected: Exception) {
        Result.failure()
    }
}
~~~

**Worker có tham số constructor tùy biến cần WorkerFactory/Hilt assisted injection**; WorkManager không tự truyền AttachmentSyncRepository nếu chưa cấu hình. **AttachmentSyncRepository** là API giả định, không thuộc SDK.

### Enqueue khi có mạng

~~~kotlin
val request =
    OneTimeWorkRequestBuilder<UploadAttachmentsWorker>()
        .setConstraints(
            Constraints.Builder()
                .setRequiredNetworkType(
                    NetworkType.CONNECTED
                )
                .build()
        )
        .build()

workManager.enqueueUniqueWork(
    "attachments-upload",
    ExistingWorkPolicy.KEEP,
    request
)
~~~

Đây là ví dụ **một account/scope**. Production cần định danh work theo scope, xử lý logout, retry/backoff và tiếp tục upload nếu work cũ với KEEP đang chạy khi xuất hiện tệp pending mới.

### Upload attachment không được thiếu bản gốc

Nếu file gốc nằm trong cacheDir và bị Android dọn trước khi Worker đọc, upload không thể phục hồi khi chưa có bản server. Hãy giữ **file bền vững trong app-private** đến khi backend xác nhận; chỉ sau đó mới áp chính sách dọn dẹp.

### Atomic giữa Room và server không có sẵn

Room transaction và HTTP upload không nằm trong cùng database transaction. Thiết kế **outbox/idempotency key** cho upload; Worker có thể bị hủy sau khi server nhận file nhưng trước khi client cập nhật Room. Trong lần retry, API cần cho phép nhận lại operation một cách an toàn hoặc client phải kiểm tra trạng thái server trước khi tạo bản trùng.

**Cursor download** xác nhận thay đổi server đã áp vào Room là bài toán khác **pending upload** của file. Hai tiến độ cần lưu riêng, không dùng một Boolean “sync xong” cho toàn bộ mọi đối tượng.

## 20. Kiểm thử lựa chọn storage và tính đúng đắn khi lỗi xảy ra

Chọn đúng kho lưu trữ không chỉ là tạo được một màn hình demo. Cần test **dữ liệu sống qua vòng đời như thế nào**, có bị mất khi một bước thất bại không, và ranh giới truy cập có đúng hay không.

### 20.1. Tầng kiểm thử

| Thành phần | Loại test phù hợp | Điều cần xác minh |
|---|---|---|
| **Room DAO/transaction** | Instrumented/in-memory Room test | Query/relations/transaction, local dirty, metadata và Flow |
| **Preferences DataStore** | Coroutine/temporary file test | Default, edit atomic, Flow emission, read error |
| **Proto DataStore** | Serializer + temporary file test | parse/write, typed fields, corrupt data, schema compatibility |
| **Internal file store** | File I/O test trên app-private test directory | Save/read, file không hợp lệ, thiếu dung lượng, cleanup |
| **Photo Picker/SAF** | Instrumentation/fake provider và thử thủ công | URI grant, hủy chọn, error streams, user chọn nơi |
| **MediaStore** | Android instrumentation/API-version test | Pending/commit, MIME, cleanup, URI và policy |
| **Room + file consistency** | Integration/fault-injection test | File orphan, metadata thiếu, crash/reconcile |
| **ViewModel/Compose** | Unit/Compose UI test với fake repository | Loading/Ready/Error, không I/O trong UI |
| **WorkManager** | Worker test với fake sync repository | Retry, thiếu file, offline, cancel, không báo synced giả |
| **Bảo mật/scope** | Integration/account switching test | Không lẫn dữ liệu giữa user và không expose file private |

### 20.2. Ma trận 24 ca độc lập

| Mã | Dữ liệu/sự kiện độc lập | Kỳ vọng |
|---|---|---|
| T01 | Thay đổi theme trong Settings | Preferences DataStore lưu và Flow phát giá trị mới |
| T02 | Tạo mới instance màn hình sau xoay | Theme được đọc lại từ cùng store, không reset ngoài ý muốn |
| T03 | Ghi hai key Preferences liên quan trong cùng edit | Hai key commit cùng một lần edit |
| T04 | Cài đặt có enum Proto mới | UI map đúng kiểu, default phù hợp |
| T05 | Proto file không parse được | Áp chính sách corruption, không im lặng báo giá trị cũ là đúng |
| T06 | Hai coroutine cùng updateData | Không lost update do tự đọc-sửa-ghi bên ngoài |
| T07 | Danh sách 20.000 ghi chú có nhiều tag | Room query/Paging, không deserialize một JSON DataStore khổng lồ |
| T08 | Đổi note title và checkpoint trong cùng nghiệp vụ DB | Room transaction hoặc recovery protocol; không mặc định DataStore atomic với Room |
| T09 | Người dùng thêm ảnh 5 MB | Bytes được stream vào filesDir, metadata trong Room |
| T10 | Copy ảnh thất bại giữa chừng | Không tạo metadata READY trỏ tới file hỏng |
| T11 | File đã ghi xong, Room INSERT lỗi | Có thể cleanup file hoặc reconcile orphan |
| T12 | Room có metadata nhưng file bị mất | UI hiển thị Missing/Retry, không crash |
| T13 | Xóa note có attachment FK CASCADE | File bytes được cleanup bằng cơ chế riêng |
| T14 | Thumbnail trong cacheDir bị hệ thống dọn | UI có thể tạo lại thumbnail từ file gốc |
| T15 | Ảnh gốc chưa upload | Không được lưu như cache có thể bị dọn |
| T16 | SAF CreateDocument trả null | Người dùng hủy, không tạo file thay thế trái ý |
| T17 | SAF output stream không mở được | Báo lỗi export, không khẳng định đã tạo tài liệu |
| T18 | Photo Picker trả URI của ảnh | Đọc qua ContentResolver, copy khi cần giữ bền vững |
| T19 | MediaStore ghi lỗi trước khi clear IS_PENDING | Cleanup item pending, không báo hoàn tất |
| T20 | Hai tài khoản có attachment ID giống nhau | Storage namespace và Room scope ngăn lẫn file |
| T21 | User logout khi WorkManager upload đang chạy | Work bị vô hiệu/kiểm tra lại scope theo chính sách |
| T22 | Work upload server thành công, app chết trước cập nhật Room | Retry idempotent, không tạo nhiều file server |
| T23 | Restore từ backup sang thiết bị khác | Khóa, dữ liệu và file được xử lý theo policy backup |
| T24 | Người dùng chia sẻ file private | Dùng content URI + temporary permission, không lộ path private |

**Mỗi ca được thiết lập độc lập**. Ví dụ T10 bắt đầu bằng một file mới đang copy, T11 bắt đầu bằng file hoàn chỉnh rồi lỗi Room, T12 là metadata còn nhưng file đã mất. Không lấy kết quả của ca trước làm giả định ngầm cho ca sau.

### 20.3. Một unit test của phép chọn storage

Thay vì chỉ ghi nhớ tên thư viện, có thể biểu diễn **điều kiện lựa chọn** bằng một mô hình học tập:

~~~kotlin
enum class StorageChoice {
    ROOM,
    PREFERENCES_DATASTORE,
    PROTO_DATASTORE,
    PRIVATE_FILES
}

data class DataNeeds(
    val requiresSqlQueries: Boolean = false,
    val isSmallConfiguration: Boolean = false,
    val requiresTypedSchema: Boolean = false,
    val isBinaryStream: Boolean = false
)

fun chooseStorage(needs: DataNeeds): StorageChoice =
    when {
        needs.requiresSqlQueries ->
            StorageChoice.ROOM

        needs.isBinaryStream ->
            StorageChoice.PRIVATE_FILES

        needs.isSmallConfiguration &&
            needs.requiresTypedSchema ->
            StorageChoice.PROTO_DATASTORE

        needs.isSmallConfiguration ->
            StorageChoice.PREFERENCES_DATASTORE

        else -> error("Cần làm rõ hình dạng dữ liệu")
    }
~~~

Test bằng JUnit:

~~~kotlin
class StorageDecisionTest {

    @Test
    fun structuredNotesUseRoom() {
        val needs = DataNeeds(
            requiresSqlQueries = true
        )
        assertEquals(
            StorageChoice.ROOM,
            chooseStorage(needs)
        )
    }

    @Test
    fun typedSettingsUseProtoDataStore() {
        val needs = DataNeeds(
            isSmallConfiguration = true,
            requiresTypedSchema = true
        )
        assertEquals(
            StorageChoice.PROTO_DATASTORE,
            chooseStorage(needs)
        )
    }

    @Test
    fun attachmentsUseFiles() {
        val needs = DataNeeds(
            isBinaryStream = true
        )
        assertEquals(
            StorageChoice.PRIVATE_FILES,
            chooseStorage(needs)
        )
    }
}
~~~

**Giới hạn của mô hình:** Đây là bài tập **phân loại ban đầu**, không phải engine kiến trúc production. Nó không xét vòng đời cache, quyền chia sẻ, API level, cross-store atomicity hay media provider; khi requirements phức tạp, phải bổ sung điều kiện hoặc quyết định kết hợp nhiều kho. Một file JSON nhỏ có thể phù hợp với internal file, còn một dữ liệu cấu hình typed nhưng phải transaction với note vẫn có thể hợp lý hơn ở Room.

### 20.4. Test DataStore thật phải dùng một file riêng

Khi test Preferences/Proto DataStore bằng **DataStoreFactory** hoặc helper testing phù hợp:

- Dùng một **temporary file riêng** cho mỗi test và không mở nhiều instance đồng thời trên cùng file.
- Tạo scope/test dispatcher theo contract của DataStore đang dùng.
- Hủy scope, đóng tài nguyên và dọn file sau test.
- Test cả **đọc lần đầu → ghi → đọc lại** và **hai cập nhật gần nhau**.
- Với Proto, test serializer qua round-trip và dữ liệu hỏng theo chính sách đã chọn.
- Không dùng test fake chỉ phát một Flow rồi kết luận đã kiểm chứng file persistence.

### 20.5. Test sự cố I/O thật

Một fake AttachmentStore có thể ném IOException để test UI error, nhưng cần thêm integration test cho **quyền/URI, stream bị đóng, disk full, file thiếu và crash trước/sau metadata commit**. Không nên cố gây đầy bộ nhớ thật trên thiết bị dùng hàng ngày; dùng fault injection có kiểm soát hoặc test filesystem riêng trong môi trường kiểm thử.

## 21. Bài thực hành: thiết kế lưu trữ cho ứng dụng ghi chú offline-first

### Đề bài

Bạn xây dựng ứng dụng ghi chú bằng **Kotlin/Jetpack Compose**, **ViewModel/StateFlow**, **Room** và **WorkManager**. Một người dùng có thể đăng nhập, sửa ghi chú không cần mạng, chèn ảnh và xuất tệp.

Các dữ kiện độc lập:

- Tài khoản A có **8.000 ghi chú**, mỗi note có id, title, body, updatedAt, dirty, deleted.
- Mỗi note có thể có **0–10 tags**, cần tìm kiếm/sắp xếp/paging theo ngày sửa.
- Người dùng có **theme** mặc định, chế độ sắp xếp và cờ đã xem hướng dẫn.
- Sau này cài đặt có thể thêm **Theme enum gồm System/Light/Dark** và nhóm thiết lập có kiểu rõ.
- Một note có thể có **5 ảnh JPEG**, tổng khoảng **15 MB**; một số ảnh chưa upload.
- Người dùng có thể yêu cầu **xuất toàn bộ ghi chú** thành JSON vào vị trí do họ chọn.
- Ứng dụng có thumbnail tái tạo được từ ảnh gốc.
- Nếu mất mạng, người dùng vẫn phải đọc và sửa ghi chú; thay đổi sẽ đồng bộ sau.
- Với mỗi ảnh, phải biết **file có tồn tại không, thuộc note nào và đã upload chưa**.
- Thiết bị có thể chuyển từ tài khoản A sang B.

**Yêu cầu:** Chọn kho cho từng loại dữ liệu, xây sơ đồ trách nhiệm, nêu trình tự lưu và phục hồi khi lỗi. Không có yêu cầu triển khai một dự án Android đầy đủ ở đây.

### Phần A — Phân loại dữ liệu

Điền lựa chọn dựa trên nhu cầu:

| Hạng mục | Chọn một hoặc phối hợp kho nào? | Lý do cần giải thích |
|---|---|---|
| 8.000 note có truy vấn/Paging và state dirty | ? | Truy vấn và transaction |
| Note–tag | ? | Quan hệ và tìm theo tag |
| Theme/sort order/onboarding nhỏ | ? | KV nhỏ |
| Cấu hình nâng cấp thành Theme enum typed | ? | Schema |
| JPEG bản gốc chưa upload | ? | Bytes lớn, cần bền vững |
| Metadata của JPEG | ? | Tham chiếu note/upload state |
| Thumbnail tạo lại được | ? | Có thể mất |
| Tệp JSON user chọn lưu bên ngoài | ? | URI/permission |
| Ảnh chọn từ thư viện ảnh | ? | API chọn ảnh |
| Sync cursor cùng dữ liệu Room đã áp | ? | Atomic checkpoint |

### Phần B — Xử lý một đính kèm

Người dùng chèn ảnh vào note-42 khi offline.

1. Sinh ID riêng cho attachment và storageId, không dùng trực tiếp displayName làm path.
2. Dùng URI được Photo Picker cấp để mở InputStream, copy vào vùng app-private bền vững.
3. Nếu copy lỗi hoặc thiếu dung lượng, cần làm gì với file staging và UI state?
4. Khi file đã hoàn chỉnh, ghi metadata vào Room.
5. Nếu Room insert lỗi, làm sao xử lý file orphan? Nếu app crash trước cleanup, ai dọn?
6. Khi có mạng, WorkManager upload file và nhận xác nhận server.
7. Nếu server nhận xong nhưng Worker bị kill trước khi Room cập nhật SYNCED, lần sau phải xử lý thế nào?
8. Nếu note bị xóa qua Room FK cascade, file vật lý có tự biến mất không?

### Phần C — Xuất ghi chú

Người dùng bấm **Xuất JSON**:

1. Nên dùng SAF CreateDocument hay ghi trực tiếp vào filesDir?
2. URI trả về bởi launcher có dùng như File path không?
3. Nếu người dùng hủy picker, app phải phản hồi thế nào?
4. Nếu tệp quá lớn, vì sao nên stream dữ liệu thay vì tạo một JSON String khổng lồ?
5. Nếu export chứa nội dung riêng tư, UX cần thông báo gì trước khi ghi?

### Phần D — Khôi phục và đăng xuất

1. Sau Activity recreation, theme lấy lại từ đâu?
2. Ghi chú note-42 lấy lại từ đâu?
3. Ảnh gốc và thumbnail có mức độ bền vững giống nhau không?
4. Khi đổi account A → B, điều gì ngăn Room query hoặc file path của A xuất hiện ở màn hình B?
5. Tại sao không chuyển toàn bộ ghi chú sang Preferences DataStore để bớt viết DAO?

### Tự đối chiếu đáp án gợi ý

| Hạng mục | Lựa chọn hợp lý |
|---|---|
| Note và note–tag | **Room**, DAO/quan hệ, index/Paging |
| Theme/sort/onboarding đơn giản | **Preferences DataStore** |
| Cấu hình typed enum có schema rõ | **Proto DataStore** nếu lợi ích typed schema xứng setup |
| Ảnh gốc chưa upload | **Internal files**, không phải cache |
| Attachment metadata/upload state | **Room** |
| Thumbnail tái tạo được | **cacheDir** |
| Export do user chọn nơi | **SAF CreateDocument + ContentResolver** |
| Import ảnh từ thư viện | **Photo Picker**, copy vào private storage nếu cần bền vững |
| Download cursor gắn atomic với Room | **Room trong transaction áp delta** |

**Trình tự đúng cho file:** sao chép/stage → xác minh/finalize → Room metadata commit → enqueue upload. Khi lỗi, cleanup/reconciliation; không tự nghĩ Room transaction có khả năng rollback tệp. **Trình tự đúng cho export:** user chọn URI → streaming write qua ContentResolver → xử lý lỗi/thông báo kết quả.

### Câu hỏi tự đánh giá

1. Vì sao DataStore không phù hợp để lưu và lọc 8.000 notes theo tag?
2. Khi nào dùng Preferences DataStore, khi nào Proto DataStore?
3. Nếu cần thay đổi sync cursor cùng một transaction với bản ghi Room, nên lưu cursor ở đâu?
4. Vì sao không lưu JPEG chưa upload trong cacheDir?
5. Nếu Room metadata insert thất bại sau khi tệp đã hoàn chỉnh, lỗi consistency nào xuất hiện?
6. Vì sao ContentResolver URI từ SAF không nên được chuyển thành File(uri.path)?
7. Photo Picker khác MediaStore ở mục đích nào?
8. Nếu người dùng muốn ứng dụng khác mở tệp private, cần FileProvider hay URI grant gì?
9. DataStore có tự mã hóa access token không?
10. Nếu ViewModel lưu file bằng FileOutputStream ngay trên Main, suspend function có tự giải quyết việc block không?
11. Nếu Room xóa metadata theo cascade, file trên filesystem có tự bị xóa không?
12. WorkManager đã hoàn tất một lần upload có nghĩa mọi future attachment đã được upload chưa?

**Gợi ý:** Room có SQL/relations; DataStore dành cho cài đặt nhỏ; checkpoint Room phải atomic; cache có thể bị dọn; orphan file cần cleanup; URI là định danh provider; Photo Picker chọn, MediaStore xuất/quản lý media; FileProvider share tạm; DataStore không phải kho secret tự mã hóa; blocking I/O cần dispatcher thích hợp; SQLite cascade không xóa bytes; Worker cần trigger mới cho nội dung mới.

## 22. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Lưu cả danh sách notes dưới một JSON key DataStore | Không có SQL query/Paging, mỗi lần sửa ghi lại toàn bộ | Room cho bản ghi |
| Lưu dark theme ở một bảng SQL phức tạp dù chỉ một key đơn | Thêm schema/DAO không cần thiết | Preferences DataStore nếu không có nhu cầu atomic cùng Room |
| Đặt cả album ảnh dưới dạng BLOB trong một Entity nhỏ | Database lớn, khó stream/share, query tốn dữ liệu | File bytes + Room metadata khi phù hợp |
| Lưu ảnh gốc duy nhất trong cacheDir | Hệ thống có thể dọn, mất dữ liệu user | filesDir/app-specific bền vững theo policy |
| Dùng displayName làm path mà không validate | Traversal, collision, ký tự lạ | ID bất biến và whitelist/sanitize |
| Coi renameTo chắc chắn atomic/durable | Mất file hoặc file nửa vời khi lỗi | AtomicFile/versioned file, cleanup/recovery |
| Chỉ có Room transaction khi ghi file | Room rollback không xóa tệp | Staging/reconcile cross-store |
| Cascade delete metadata và nghĩ bytes cũng biến mất | File orphan tăng dung lượng | Cleanup job/tombstone |
| Có metadata nhưng đọc file thiếu mà crash | Lỗi UX và mất liên kết | Missing/Retry, reconciliation |
| Gọi FileInputStream.copyTo trong Composable Main | UI giật/ANR | Repository với IO dispatcher |
| Tạo nhiều active DataStore instance cho một file | Xung đột hoặc lỗi cấu hình | Singleton owner theo process; multi-process API khi cần |
| Dùng DataStore như event log/high-frequency | Ghi lại state lớn thường xuyên | Room/queue/file theo dữ liệu |
| Dùng Proto mà đổi lại số field tùy tiện | Schema compatibility sai | Version/migration/reserved field |
| Tin DataStore/private files tự mã hóa secret | Lộ thông tin theo threat model | Key/security design phù hợp |
| Đổi account mà không đổi scope file/DB | Dữ liệu của A có thể hiển thị cho B | Account partition + logout invalidation |
| Tự lấy URI.path từ SAF làm file path | Không mở được document hoặc sai quyền | ContentResolver |
| Dùng đường dẫn Downloads tự suy đoán | Scoped storage/permission sai | SAF/MediaStore theo mục đích |
| Dùng FileProvider để lưu dữ liệu bền vững | Share URI không phải kho mới | filesDir cho private, SAF export cho public |
| Chỉ lưu URI Photo Picker rồi tin luôn đọc mãi | Grant có thể hết, media thay đổi | Copy nếu cần bản durable |
| Ghi trong MediaStore mà bỏ qua IS_PENDING/error | Media hỏng hiển thị hoặc item rác | Pending/finalize/cleanup |
| Đánh dấu SYNCED sau khi enqueue WorkManager | Chưa có xác nhận server | Pending cho đến khi backend ack |
| Nhiều Worker upload cùng file không có idempotency | Trùng bản server | Outbox/idempotency/version |
| Dùng destructive migration cho DB chứa local dirty | Mất dữ liệu offline | Migration/test và backup/recovery |
| Chỉ test khi mạng tốt, database rỗng | Không thấy I/O/error/cross-account | Test matrix và fault injection |

## 23. Checklist nghiệm thu

- [ ] Đã phân loại dữ liệu theo **hình dạng, truy vấn, vòng đời, dung lượng, chia sẻ và độ nhạy cảm**.
- [ ] Các note/tag/metadata quan hệ được lưu ở Room khi cần SQL, index/transaction.
- [ ] Không lưu dataset lớn thường xuyên sửa dưới một key Preferences/Proto DataStore.
- [ ] Preferences DataStore chỉ lưu state nhỏ, có default và edit transactional.
- [ ] Proto DataStore có schema hợp lý và quy tắc tương thích khi đổi field.
- [ ] Với một DataStore file, đã thiết kế owner/instance và scope process đúng.
- [ ] Sync cursor cần atomic với dữ liệu Room đã áp được lưu trong Room transaction.
- [ ] Tệp gốc chưa upload được lưu ở nơi bền vững phù hợp, không ở cacheDir.
- [ ] Thumbnail/preview có thể tái tạo được quản lý như cache.
- [ ] Tên file private dùng storageId an toàn, không dùng raw filename/user path.
- [ ] Room attachment metadata có noteId, fileId, MIME, trạng thái upload và scope cần thiết.
- [ ] Có chiến lược staged write, recovery orphan/missing, cleanup sau xóa.
- [ ] Không giữ Room transaction mở trong khi copy stream hoặc gọi HTTP.
- [ ] Export tài liệu qua SAF ContentResolver; xử lý cancel/error rõ.
- [ ] Photo Picker chọn media, MediaStore dùng cho media chia sẻ đúng mục đích.
- [ ] Chia sẻ file private dùng FileProvider và quyền URI tạm.
- [ ] Không thao tác file blocking trên main thread; DAO/DataStore dùng API bất đồng bộ.
- [ ] Compose không đọc ghi storage trực tiếp trong thân Composable.
- [ ] ViewModel/StateFlow phát trạng thái thật, không báo lưu thành công quá sớm.
- [ ] WorkManager có network constraints, retry/idempotency và xác nhận server trước SYNCED.
- [ ] Account A/B có isolation cho Room, DataStore account-specific, file namespace và Worker.
- [ ] Dữ liệu nhạy cảm có threat model/mã hóa/backup policy phù hợp; không xem sandbox là tất cả.
- [ ] Có test cho Room, DataStore, file I/O, SAF URI, media, logout, crash và đồng bộ.
- [ ] Đã thử ít nhất một quy trình offline → online, xóa attachment và export trên thiết bị.

## 24. Tổng kết

**Room, DataStore và tệp không phải ba phương án thay thế ngang nhau.** Mỗi công cụ giải quyết một hình dạng dữ liệu khác nhau:

- **Room**: nhiều bản ghi có cấu trúc, quan hệ, truy vấn SQL, transaction, phân trang và Flow; đặc biệt hữu ích cho ghi chú, tags, metadata tệp và checkpoint cần atomic với dữ liệu.
- **Preferences DataStore**: vài thiết lập key-value nhỏ, có Flow và update transactional.
- **Proto DataStore**: nhóm thiết lập có typed schema, serializer và quy tắc compatibility.
- **Internal files/cache**: bytes/stream, trong đó bản gốc cần giữ khác thumbnail tái tạo được.
- **SAF, Photo Picker, MediaStore, FileProvider**: những API **truy cập/chọn/xuất/chia sẻ** tệp theo vai trò của hệ thống Android, không phải một database thay thế.

Trong ứng dụng ghi chú Kotlin và Jetpack Compose, một thiết kế hợp lý là **notes + attachment metadata ở Room; theme/sort ở DataStore; attachment bytes ở filesDir; thumbnails ở cacheDir; export bằng SAF; đồng bộ bằng WorkManager**. ViewModel/StateFlow kết nối các nguồn đó với UI mà không chặn main thread.

Quan trọng hơn sự tiện lợi của từng API là **tính đúng đắn qua ranh giới**: Room không rollback file; cache không giữ chắc dữ liệu gốc; một URI không tự là file path; DataStore không tự mã hóa bí mật; WorkManager enqueue không phải server ack. Chọn đúng kho lưu trữ và thiết kế **staging, transaction, recovery, isolation và kiểm thử** là nền tảng để dữ liệu Android vừa dùng được khi offline, vừa an toàn khi ứng dụng bị dừng hoặc chuyển tài khoản.

### Tài liệu tham khảo chính thức

- [Android Developers — Save data in a local database using Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — Room data access objects](https://developer.android.com/training/data-storage/room/accessing-data)
- [Android Developers — DataStore](https://developer.android.com/topic/libraries/architecture/datastore)
- [Android Developers — DataStore codelab](https://developer.android.com/codelabs/android-preferences-datastore)
- [Android Developers — Store app-specific files](https://developer.android.com/training/data-storage/app-specific)
- [Android Developers — Access documents and other files from shared storage (SAF)](https://developer.android.com/training/data-storage/shared/documents-files)
- [Android Developers — Access media files from shared storage](https://developer.android.com/training/data-storage/shared/media)
- [Android Developers — Photo Picker](https://developer.android.com/training/data-storage/shared/photo-picker)
- [Android Developers — FileProvider](https://developer.android.com/reference/androidx/core/content/FileProvider)
- [Android Developers — Share files](https://developer.android.com/training/secure-file-sharing)
- [Android Developers — Android Keystore system](https://developer.android.com/privacy-and-security/keystore)
- [Android Developers — Back up user data](https://developer.android.com/identity/data/backup)
- [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — App architecture](https://developer.android.com/topic/architecture)
- [Protocol Buffers — Language guide proto3](https://protobuf.dev/programming-guides/proto3/)





