# Phân biệt mô hình API, entity lưu trữ và mô hình giao diện

Khi xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, một ghi chú có thể xuất hiện ở nhiều nơi: máy chủ gửi JSON về, Room lưu bản ghi để đọc khi mất mạng, ViewModel xử lý trạng thái đồng bộ và Compose hiển thị một hàng trong danh sách. Dù cùng nói về “một ghi chú”, **các tầng đó không cần dùng chung một data class**.

Ví dụ API có trường `updated_at_ms` và cho phép `body` bị thiếu; Room cần khóa cục bộ ổn định và cờ chờ đồng bộ; còn UI chỉ cần tiêu đề, trích đoạn và trạng thái dễ hiểu. Ép cả ba nhu cầu vào một model thường tạo ra những phụ thuộc khó bảo trì: thay đổi JSON kéo theo thay đổi schema database, thay đổi giao diện làm ảnh hưởng API, hoặc trạng thái offline-first bị lưu sai.

Bài **“Phân biệt mô hình API, entity lưu trữ và mô hình giao diện”** thuộc chương **Kiến trúc ứng dụng** của lộ trình **Android Application Development**. Chúng ta sẽ thiết kế ranh giới rõ giữa **API DTO**, **Room Entity**, **domain model** (nếu cần) và **UI model**, ánh xạ giữa chúng rồi đặt vào luồng **Repository → ViewModel/StateFlow → Jetpack Compose**. Bài cũng liên hệ việc lưu offline và đồng bộ qua **WorkManager**, kiểm thử và phát hành ứng dụng.

> **Nguyên tắc chính:** Model của mỗi tầng phản ánh **hợp đồng và trách nhiệm của tầng đó**. Sự giống nhau về tên trường không có nghĩa các model có thể thay thế nhau. Ánh xạ tại ranh giới giúp mỗi tầng phát triển mà không kéo theo thay đổi không cần thiết ở tầng khác.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Phân biệt **API DTO**, **entity lưu trữ**, **domain model** và **UI model/UI state**.
2. Giải thích vì sao không nên truyền thẳng DTO từ Retrofit/Ktor vào Composable hay đưa Room Entity vào giao diện công khai của màn hình.
3. Xây các model Kotlin rõ nghĩa và viết hàm ánh xạ có kiểm tra dữ liệu.
4. Phân biệt **ID trên máy chủ** với **ID cục bộ** trong ứng dụng có ghi dữ liệu khi offline.
5. Thiết kế Repository sử dụng Room làm nguồn dữ liệu quan sát và đồng bộ API có kiểm soát.
6. Tạo `StateFlow` của ViewModel từ dữ liệu repository để Compose nhận UI state đơn giản.
7. Xử lý các thay đổi schema, dữ liệu không hợp lệ, xung đột đồng bộ, kiểm thử mapping và migration.

## 2. Một ghi chú, bốn cách biểu diễn

Giả sử người dùng lưu ghi chú **“Ôn Kotlin Flow”**. Có bốn góc nhìn:

| Góc nhìn | Ví dụ model | Nó cần biết gì? | Thay đổi khi nào? |
| --- | --- | --- | --- |
| **Máy chủ/API** | `NoteDto` | Tên trường JSON, trường tùy chọn, ID từ server, định dạng ngày giờ theo hợp đồng API. | API đổi version hoặc payload. |
| **Lưu trữ cục bộ** | `NoteEntity` | Khóa chính, tên cột, index, dữ liệu chờ sync, cách đọc/ghi SQLite qua Room. | Schema database hoặc chiến lược offline thay đổi. |
| **Nghiệp vụ/domain** | `Note` | Danh tính logic, dữ liệu đã chuẩn hóa, trạng thái có ý nghĩa đối với ứng dụng. | Quy tắc nghiệp vụ thay đổi. |
| **Giao diện** | `NoteListItemUi`, `NotesUiState` | Tiêu đề hiển thị, dòng trích đoạn, ID để mở chi tiết, trạng thái loading/error. | Thiết kế màn hình hoặc trải nghiệm người dùng thay đổi. |

Các dạng model liên quan với nhau, nhưng **không giống nhau**. API có thể trả về thông tin mà UI không cần; Room phải có thông tin phục vụ đồng bộ mà server không có; một màn hình danh sách không cần toàn bộ nội dung như màn hình chỉnh sửa.

```mermaid
flowchart LR
    API[Remote API / JSON] --> DTO[NoteDto]
    DTO --> MAP1[Kiểm tra / chuẩn hóa]
    MAP1 --> REPO[Repository đồng bộ]
    REPO --> DB[(Room: NoteEntity)]
    DB --> MAP2[Entity → Domain]
    MAP2 --> DOMAIN[Note]
    DOMAIN --> VM[ViewModel]
    VM --> MAP3[Domain → UI model]
    MAP3 --> UI[Compose UI / StateFlow]
    UI -- "Sự kiện" --> VM
    VM --> REPO
```

Sơ đồ minh họa cách **lấy dữ liệu từ API vào Room rồi hiển thị**. Chiều ghi dữ liệu từ UI thường đi ngược lại qua **sự kiện → ViewModel → Repository**; khi cần gửi server, Repository/Worker tạo **request DTO** riêng, không gửi UI model nguyên trạng.

## 3. Vì sao dùng một model cho mọi tầng dễ gây lỗi?

Xét một thiết kế quá đơn giản:

```kotlin
@Serializable
@Entity(tableName = "notes")
data class Note(
    @PrimaryKey val id: String,
    val title: String,
    val body: String,
    val updatedAt: String,
    val syncLabel: String
)
```

Đoạn trên là **phản ví dụ kiến trúc**: một class vừa là JSON model, vừa là Room Entity, vừa có văn bản dùng để hiển thị. Nó có thể chạy ở bản thử nghiệm nhỏ nhưng gây ràng buộc không cần thiết.

- Server đổi `updatedAt` từ chuỗi sang epoch milliseconds → bạn phải sửa cả cách lưu database.
- UI cần dịch `syncLabel` sang tiếng Việt/tiếng Anh → bạn đang lưu chuỗi giao diện trong database.
- Người dùng tạo ghi chú khi offline → server chưa cấp `id`; không có chỗ rõ ràng cho local ID.
- Server trả `body = null` ở API cũ → class yêu cầu `String` không nullable có thể deserialize lỗi.
- Giao diện chỉ cần dòng tiêu đề → vẫn có nguy cơ truyền cả nội dung dài qua các thành phần UI.
- Room schema đổi → serialization của API bị ảnh hưởng dù backend không đổi.
- Test một dòng Compose phải biết annotation Room và serialization mà nó không cần.

**Đừng hiểu thành “mọi dự án bắt buộc có bốn data class”.** Một ứng dụng rất nhỏ có thể bỏ domain layer nếu không có logic nghiệp vụ đáng kể. Nhưng nên **nhận biết rõ ranh giới** và tách model khi nhu cầu dữ liệu, vòng đời hoặc hợp đồng của các tầng khác nhau.

## 4. API DTO: mô hình của hợp đồng truyền dữ liệu

**DTO** là *Data Transfer Object*: đối tượng mang dữ liệu qua một ranh giới như HTTP/JSON. Nó phản ánh **payload của dịch vụ**, không phản ánh trực tiếp cách bạn muốn lưu hay hiển thị dữ liệu.

### 4.1. Ví dụ payload API

Giả sử API có phản hồi:

```json
{
  "id": "srv-742",
  "title": "Ôn Kotlin Flow",
  "body": "Cold Flow và StateFlow khác nhau...",
  "updated_at_ms": 1734300000000
}
```

Hợp đồng của API cho phép `body` không có trong các bản ghi cũ, nhưng bắt buộc phải có `id`, `title` và thời điểm cập nhật khi một bản ghi được chấp nhận.

Kotlin model với **kotlinx.serialization**:

```kotlin
import kotlinx.serialization.SerialName
import kotlinx.serialization.Serializable

@Serializable
data class NoteDto(
    val id: String,
    val title: String?,
    val body: String? = null,
    @SerialName("updated_at_ms")
    val updatedAtEpochMs: Long? = null
)
```

**Tại sao có nullable?**

- `title: String?` để tầng chuyển đổi **chủ động phát hiện null** thay vì giả định server luôn gửi giá trị hợp lệ.
- `body: String? = null` để dữ liệu cũ thiếu nội dung vẫn có đường xử lý rõ ràng.
- `updatedAtEpochMs: Long? = null` nhằm phân biệt giá trị hợp lệ với trường bị thiếu; mapping sẽ quyết định có chấp nhận hay không.
- `@SerialName` liên kết tên trường JSON với tên Kotlin dễ đọc hơn.

**Cẩn thận:** Trường `id` và `title` vẫn cần xuất hiện theo cấu hình serializer/hợp đồng thực tế; việc khai báo nullable **không tự bảo đảm** chấp nhận một trường bị thiếu nếu không có mặc định. Các quy tắc mặc định và kiểm tra trường thiếu thuộc thư viện serialization và cách cấu hình. Ví dụ này cố ý giữ `id` bắt buộc để thấy dữ liệu API không hợp lệ cần được xử lý.

Trong dự án dùng Retrofit với converter JSON khác, annotation có thể khác. **Chọn annotation theo công nghệ serialization**, không dựa vào mong muốn “DTO phải gắn mọi annotation”.

### 4.2. DTO không nên chứa hành vi giao diện

Tránh:

```kotlin
@Serializable
data class NoteDto(
    val id: String,
    val title: String,
    val isSynced: Boolean
) {
    fun buttonText(): String = "Đồng bộ ngay"
}
```

Tên nút, màu, icon hay quyết định điều hướng không thuộc hợp đồng server. DTO nên tập trung vào việc **đọc/ghi dữ liệu giao tiếp**.

### 4.3. Phân biệt response DTO và request DTO

Payload nhận từ server không nhất thiết giống payload gửi lên server:

```kotlin
@Serializable
data class SaveNoteRequestDto(
    val title: String,
    val body: String,
    @SerialName("client_mutation_id")
    val clientMutationId: String
)
```

Ví dụ server sinh `id` và `updated_at_ms` khi lưu, còn request chỉ gửi dữ liệu mà server cho phép chỉnh sửa. `clientMutationId` là ví dụ một định danh giúp phía server xử lý yêu cầu lặp nếu API hỗ trợ idempotency; nó **không tự tạo bảo đảm idempotent** nếu server không định nghĩa điều đó.

Không gửi nguyên `NoteEntity` hay `NoteListItemUi` lên API vì hai model đó có thể chứa các trường chỉ có ý nghĩa cục bộ.

## 5. Room Entity: mô hình lưu trữ bền vững

**Entity** trong Room ánh xạ đến một bảng SQLite. Nó cần những thông tin phục vụ quản lý dữ liệu cục bộ như primary key, index và trạng thái đồng bộ.

### 5.1. Entity có local ID và remote ID riêng

```kotlin
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey

@Entity(
    tableName = "notes",
    indices = [
        Index(value = ["remoteId"], unique = true)
    ]
)
data class NoteEntity(
    @PrimaryKey
    val localId: String,
    val remoteId: String?,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val pendingSync: Boolean
)
```

Các trường có vai trò khác nhau:

| Trường | Phạm vi | Ý nghĩa |
| --- | --- | --- |
| `localId` | Thiết bị | ID ổn định từ lúc tạo ghi chú, kể cả khi offline. |
| `remoteId` | Máy chủ | Có thể là `null` khi bản ghi mới chưa được server tạo/cấp ID. |
| `title`, `body` | Dữ liệu lưu cục bộ | Phục vụ hiển thị và chỉnh sửa khi mất mạng. |
| `updatedAtMillis` | Dữ liệu lưu | Mốc thời gian dùng bởi quy tắc đã chọn; cần phân biệt mốc server/local nếu nghiệp vụ phức tạp. |
| `pendingSync` | Trạng thái nội bộ | Cho biết có thay đổi cục bộ đang chờ đẩy lên server theo thiết kế ví dụ. |

**Vì sao không lấy server ID làm primary key duy nhất?** Khi người dùng tạo ghi chú offline, server chưa cấp ID. Nếu UI đã điều hướng theo ID cục bộ, việc thay đổi khóa chính sau khi đồng bộ có thể làm các tham chiếu và state điều hướng phức tạp. Giữ `localId` ổn định rồi cập nhật `remoteId` khi được xác nhận thường giúp bài toán dễ quản lý hơn.

Index unique trên `remoteId` nhằm tránh hai bản ghi cục bộ trỏ đến cùng một ID server. SQLite cho phép nhiều giá trị `NULL` trong unique index, phù hợp với nhiều bản nháp chưa có remote ID. Khi nhận bản ghi từ server, phải **tìm theo `remoteId` trước khi upsert** để không tạo ra bản sao.

### 5.2. Entity không phải domain hoặc UI state

Room Entity thường không nên chứa:

- `@Composable` hoặc `Color`, `Painter`, `Modifier`.
- Văn bản bản địa hóa như “Đã đồng bộ”, “Chờ đồng bộ”.
- Trạng thái dialog, snackbar, tab đang mở hay kích thước cửa sổ.
- Toàn bộ payload HTTP nếu có trường không cần giữ lâu dài.
- Logic gọi API hoặc khởi chạy WorkManager.

`pendingSync` là trạng thái cần được lưu bền vững để ứng dụng tiếp tục sau process death. Ngược lại, `isLoadingScreen` là trạng thái tạm của UI, không phải trường database.

### 5.3. Entity và migration

Mỗi thay đổi cấu trúc bảng được quản lý qua **Room schema version và migration**. Ví dụ thêm `remoteId`, tạo unique index hoặc đổi tên một cột có thể đòi hỏi migration phù hợp với dữ liệu đã cài trên máy.

**Chỉ đổi annotation không có nghĩa dữ liệu người dùng sẽ được chuyển an toàn.** Trước khi phát hành bản mới qua Google Play, cần thử nâng database từ version cũ sang version mới và kiểm tra bản ghi offline chưa đồng bộ vẫn còn.

## 6. Domain model: dữ liệu có ý nghĩa nghiệp vụ

Một **domain model** mô tả khái niệm của ứng dụng mà không cần biết JSON, Room hay Compose. Domain layer là tùy chọn; nó có ích khi nhiều màn hình hoặc use case chia sẻ quy tắc nghiệp vụ.

```kotlin
enum class SyncState {
    PENDING,
    SYNCED
}

data class Note(
    val localId: String,
    val remoteId: String?,
    val title: String,
    val body: String,
    val updatedAtMillis: Long,
    val syncState: SyncState
)
```

Các trường không có annotation Room hoặc serialization. `SyncState` cho code nghiệp vụ tên có ý nghĩa, thay vì buộc mọi nơi đọc một `Boolean`.

Ví dụ:

```kotlin
fun Note.canOpenOffline(): Boolean =
    localId.isNotBlank()

fun Note.needsSync(): Boolean =
    syncState == SyncState.PENDING
```

Hai hàm trên là minh họa đơn giản. Trong sản phẩm thật, việc cho phép mở bản ghi và cần đồng bộ có thể còn phụ thuộc quyền, việc xóa cục bộ, phiên bản dữ liệu, kết nối và trạng thái xung đột.

### 6.1. Khi nào có thể bỏ domain layer?

Nếu ứng dụng chỉ hiển thị danh sách đọc được từ Room, gần như không có quy tắc dùng chung, Repository có thể ánh xạ thẳng từ Entity sang model UI (qua lớp thích hợp) mà không cần một `Note` ở giữa. Nhưng khi nghiệp vụ có:

- Nhiều nguồn dữ liệu remote/local;
- Offline-first và đồng bộ hai chiều;
- Nhiều màn hình dùng cùng khái niệm ghi chú;
- Quy tắc chọn, lọc, lưu, xóa, quyền truy cập;
- Nhu cầu test logic không phụ thuộc Android framework;

thì domain model riêng thường giúp code dễ kiểm thử và không lộ chi tiết lưu trữ.

**Không lạm dụng:** Tạo bốn model trùng 100% trường chỉ để “đủ tầng” làm tăng boilerplate mà không cải thiện thiết kế. Quyết định dựa vào ranh giới có khả năng thay đổi độc lập.

## 7. UI model và UiState: dữ liệu phục vụ đúng màn hình

Màn hình danh sách chỉ cần những trường để dựng **một hàng ghi chú**; nó không cần toàn bộ nội dung hoặc metadata server.

```kotlin
enum class SyncBadgeUi {
    WAITING,
    COMPLETE
}

data class NoteListItemUi(
    val noteId: String,
    val title: String,
    val subtitle: String,
    val badge: SyncBadgeUi
)
```

Một màn hình chỉnh sửa lại có thể dùng model khác:

```kotlin
data class NoteEditorUiState(
    val noteId: String? = null,
    val title: String = "",
    val body: String = "",
    val isSaving: Boolean = false,
    val titleError: String? = null,
    val saveError: String? = null
) {
    val canSave: Boolean
        get() = title.isNotBlank() &&
            titleError == null &&
            !isSaving
}
```

**Hai model UI khác nhau cho cùng một Note** là hoàn toàn bình thường:

- Danh sách cần tiêu đề và trích đoạn ngắn.
- Form cần giá trị field, lỗi validation và trạng thái lưu.
- Màn hình chi tiết có thể cần nội dung đầy đủ và trạng thái tải riêng.

Không đưa `isSaving` hoặc `titleError` vào `NoteEntity` chỉ vì form hiển thị chúng. Đồng thời, không đưa `body` dài vào `NoteListItemUi` nếu UI chỉ hiển thị trích đoạn.

### 7.1. Tách UI model khỏi chuỗi bản địa hóa

`SyncBadgeUi.WAITING` là một **mã trình bày có ý nghĩa**, chưa phải chuỗi tiếng Việt. Ở Composable, có thể ánh xạ nó sang `stringResource(R.string.sync_waiting)` hoặc một hàm nhận tài nguyên tương ứng.

Không nên lưu `"Chờ đồng bộ"` trong Room vì giao diện tiếng Anh có thể cần `"Waiting to sync"`. Việc dùng UI model mang mã trạng thái giúp giao diện đổi ngôn ngữ/theme mà không phải sửa database.

### 7.2. UiState phải diễn đạt tình huống đang tải/lỗi

`NoteListItemUi` chỉ mô tả một hàng. Trạng thái cả màn hình cần thêm thông tin:

```kotlin
sealed interface NotesUiState {
    data object Loading : NotesUiState

    data class Content(
        val items: List<NoteListItemUi>
    ) : NotesUiState

    data class Error(
        val message: String
    ) : NotesUiState
}
```

Bộ ba `Loading`/`Content`/`Error` giúp màn hình không nhầm **danh sách rỗng khi đang tải** với **không có ghi chú**. Với ứng dụng thực, lỗi có thể dùng mã lỗi hoặc resource ID thay cho chuỗi đã định dạng để hỗ trợ localization.

## 8. Mapper: chuyển đổi tại ranh giới dữ liệu

Mỗi ranh giới nên có bước ánh xạ có chủ đích:

```mermaid
flowchart TD
    A[JSON / NoteDto] --> B[Validate + normalize]
    B --> C[IncomingNote: dữ liệu server đã kiểm tra]
    C --> D[Repository: merge theo chính sách]
    D --> E[NoteEntity / Room]
    E --> F[toDomain]
    F --> G[Note: domain]
    G --> H[toListItemUi]
    H --> I[NoteListItemUi]
    I --> J[Compose]
```

Các hàm mapper thường nên:

1. Không gọi mạng hoặc ghi database nếu chỉ có nhiệm vụ chuyển đổi.
2. Có đầu vào/đầu ra cụ thể; tránh trả `Any` hoặc các map không rõ kiểu.
3. Kiểm tra null và dữ liệu không hợp lệ **ở biên**.
4. Không tự tạo dữ liệu “đẹp” khi nguồn sai hợp đồng mà không ghi nhận lỗi.
5. Bảo toàn danh tính, đơn vị thời gian và ý nghĩa trạng thái.
6. Dễ kiểm thử bằng unit test thuần Kotlin.

### 8.1. Kiểm tra DTO trước khi đưa vào hệ thống

Định nghĩa model dữ liệu server **đã hợp lệ**:

```kotlin
data class IncomingNote(
    val remoteId: String,
    val title: String,
    val body: String,
    val updatedAtMillis: Long
)

class InvalidRemoteNote(
    reason: String
) : IllegalArgumentException(reason)

fun NoteDto.toIncomingNote(): IncomingNote {
    val safeId = id.trim()
        .takeIf { it.isNotEmpty() }
        ?: throw InvalidRemoteNote("Thiếu remote ID")

    val safeTitle = title?.trim()
        ?.takeIf { it.isNotEmpty() }
        ?: throw InvalidRemoteNote("Thiếu title")

    val safeTime = updatedAtEpochMs
        ?.takeIf { it >= 0L }
        ?: throw InvalidRemoteNote("Thiếu/không hợp lệ updated_at_ms")

    return IncomingNote(
        remoteId = safeId,
        title = safeTitle,
        body = body.orEmpty(),
        updatedAtMillis = safeTime
    )
}
```

Các quyết định cần được làm rõ theo **hợp đồng API được giao**:

- ID/tiêu đề rỗng là dữ liệu không hợp lệ, nên reject thay vì sinh ID giả.
- Nếu `body` thực sự **được API định nghĩa là tùy chọn** và khi thiếu nghĩa là rỗng, `orEmpty()` là một ánh xạ có chủ đích. Nếu null có nghĩa “không cập nhật nội dung” trong PATCH, **không** đổi null thành chuỗi rỗng.
- Thời gian phải có đơn vị đúng: `updated_at_ms` là **milliseconds**. Nếu server gửi seconds, phải đổi theo hợp đồng; không âm thầm so sánh seconds với milliseconds.
- Không tự dùng `System.currentTimeMillis()` để thay một `updatedAt` server bị thiếu, vì việc đó có thể làm lệch thứ tự và thuật toán giải quyết xung đột.

`InvalidRemoteNote` cần được xử lý ở ranh giới Repository/SyncWorker: ghi log phù hợp, phân loại lỗi dữ liệu, cập nhật trạng thái có thể khắc phục, và tránh retry vô hạn với payload luôn sai. Không cho exception chưa xử lý làm hỏng toàn bộ luồng hiển thị nếu sản phẩm cần xử lý từng bản ghi độc lập.

### 8.2. Entity sang domain

```kotlin
fun NoteEntity.toDomain(): Note =
    Note(
        localId = localId,
        remoteId = remoteId,
        title = title,
        body = body,
        updatedAtMillis = updatedAtMillis,
        syncState = if (pendingSync) {
            SyncState.PENDING
        } else {
            SyncState.SYNCED
        }
    )
```

Hàm này không gọi Android context, database hay API. Khi bảng có thêm trường `lastSyncError`, mapper có thể được cập nhật để diễn đạt trạng thái lỗi phù hợp ở domain mà không bắt màn hình phải biết cột mới tên gì.

**Lưu ý:** `pendingSync = false` chỉ nên ánh xạ thành `SYNCED` nếu chính sách lưu trữ của sản phẩm đảm bảo ý nghĩa đó. Nếu còn trạng thái chưa từng tải, conflict hoặc sync failed, cần model trạng thái phong phú hơn thay vì dùng một Boolean không đủ nghĩa.

### 8.3. Domain sang UI model

```kotlin
fun Note.toListItemUi(): NoteListItemUi =
    NoteListItemUi(
        noteId = localId,
        title = title,
        subtitle = body.lineSequence()
            .firstOrNull()
            .orEmpty(),
        badge = when (syncState) {
            SyncState.PENDING -> SyncBadgeUi.WAITING
            SyncState.SYNCED -> SyncBadgeUi.COMPLETE
        }
    )
```

Điều đáng chú ý:

- `noteId = localId` vì điều hướng nội bộ theo ID ổn định.
- `subtitle` chỉ lấy dòng đầu làm trích đoạn. Giao diện chịu trách nhiệm giới hạn dòng và overflow theo không gian thực tế, không phải database.
- `badge` là một **mã UI**, chưa phải chuỗi hiển thị.
- Mỗi màn hình có thể có mapper riêng, thay vì cố thêm mọi field UI vào `Note`.

Nếu trích đoạn phải được giới hạn về độ dài hoặc xóa định dạng Markdown/HTML, nên xây quy tắc rõ ràng và kiểm thử Unicode; đừng cắt theo byte hoặc giả định một ký tự hiển thị luôn bằng một code unit.

## 9. Room DAO, Repository và nguồn sự thật offline-first

Trong ứng dụng offline-first, một cách tổ chức phổ biến là **UI quan sát Room**, còn dữ liệu mạng cập nhật Room qua repository. Nhờ đó, màn hình hoạt động khi mất mạng và vẫn nhận dữ liệu mới khi WorkManager đồng bộ xong.

### 9.1. DAO lưu trữ

```kotlin
import androidx.room.Dao
import androidx.room.Query
import androidx.room.Upsert
import kotlinx.coroutines.flow.Flow

@Dao
interface NoteDao {
    @Query(
        "SELECT * FROM notes ORDER BY updatedAtMillis DESC"
    )
    fun observeNotes(): Flow<List<NoteEntity>>

    @Query(
        "SELECT * FROM notes WHERE remoteId = :id LIMIT 1"
    )
    suspend fun findByRemoteId(id: String): NoteEntity?

    @Upsert
    suspend fun upsert(note: NoteEntity)
}
```

Cần định nghĩa một `RoomDatabase` chứa `NoteEntity` và cung cấp DAO:

```kotlin
import androidx.room.Database
import androidx.room.RoomDatabase

@Database(
    entities = [NoteEntity::class],
    version = 1,
    exportSchema = true
)
abstract class NotesDatabase : RoomDatabase() {
    abstract fun noteDao(): NoteDao
}
```

Đây là schema minh họa **version 1**. Khi ứng dụng đã phát hành và thay schema, cần migration, không dùng `fallbackToDestructiveMigration` như phương án mặc định cho dữ liệu người dùng quan trọng.

### 9.2. Interface Repository không lộ Entity

```kotlin
import kotlinx.coroutines.flow.Flow

interface NotesRepository {
    fun observeNotes(): Flow<List<Note>>

    suspend fun createLocalNote(
        title: String,
        body: String
    ): String
}
```

Giao diện Repository nói bằng **domain model `Note`**. ViewModel không cần biết `NoteDao`, tên bảng hay `@SerialName`.

### 9.3. Repository ánh xạ Room thành Flow của domain

```kotlin
import kotlinx.coroutines.flow.map
import java.util.UUID

class RoomNotesRepository(
    private val database: NotesDatabase
) : NotesRepository {

    private val dao: NoteDao = database.noteDao()

    override fun observeNotes(): Flow<List<Note>> =
        dao.observeNotes().map { entities ->
            entities.map { entity ->
                entity.toDomain()
            }
        }

    override suspend fun createLocalNote(
        title: String,
        body: String
    ): String {
        require(title.isNotBlank()) {
            "Tiêu đề không được để trống"
        }

        val localId = UUID.randomUUID().toString()

        dao.upsert(
            NoteEntity(
                localId = localId,
                remoteId = null,
                title = title.trim(),
                body = body,
                updatedAtMillis = System.currentTimeMillis(),
                pendingSync = true
            )
        )

        return localId
    }
}
```

Đây là một implementation đơn giản để minh họa trách nhiệm:

- Bản ghi được tạo offline có `localId` ổn định và `remoteId = null`.
- `pendingSync = true` được lưu trong Room, không chỉ giữ trong ViewModel.
- UI có thể mở ghi chú ngay bằng `localId`, không cần đợi server cấp ID.
- Khi Room phát bản ghi mới, `observeNotes()` gửi lại danh sách đã map sang domain.

**Với production:** nên inject `Clock` và bộ sinh ID để test có tính xác định; cần xét transaction, kiểm soát thao tác ghi lặp, giới hạn dữ liệu, bảo mật và chính sách đồng bộ. `System.currentTimeMillis()` ở ví dụ là mốc local edit, không tự thay thế server revision cho xung đột.

## 10. Ánh xạ khi nhận dữ liệu server: không ghi đè thay đổi offline

Chỉ gọi `dao.upsert(dto.toEntity())` với local ID mới là nguy hiểm: mỗi lần tải lại cùng ghi chú có thể tạo bản sao hoặc ghi đè những thay đổi người dùng vừa sửa khi offline.

### 10.1. Quy trình merge tối thiểu

Với một bản ghi server đã được kiểm tra:

1. Tìm entity cục bộ có `remoteId` tương ứng.
2. Nếu bản ghi cục bộ có thay đổi chưa đồng bộ (`pendingSync = true`), **không mặc định** ghi đè bằng snapshot server.
3. Nếu không có thay đổi cục bộ cần giữ, cập nhật các field server và bảo toàn `localId`.
4. Nếu chưa có bản ghi, sinh `localId` và chèn mới với `remoteId` từ server.
5. Thực hiện bước đọc/ghi có liên quan trong transaction để giảm rủi ro race condition.

### 10.2. Ví dụ áp dụng một bản ghi nhận được

Logic này thuộc implementation Repository hoặc một data source chuyên xử lý đồng bộ, nơi có quyền truy cập Room. Ví dụ một lớp chuyên trách áp dụng dữ liệu từ xa:

```kotlin
import androidx.room.withTransaction
import java.util.UUID

class RemoteNoteApplier(
    private val database: NotesDatabase
) {
    private val dao: NoteDao = database.noteDao()

    suspend fun apply(dto: NoteDto) {
        val incoming = dto.toIncomingNote()

        database.withTransaction {
            val existing = dao.findByRemoteId(
                incoming.remoteId
            )

            if (existing?.pendingSync == true) {
                // Không ghi đè local edits chưa gửi.
                // Một chiến lược conflict thực tế
                // phải quyết định bước xử lý tiếp.
                return@withTransaction
            }

            dao.upsert(
                NoteEntity(
                    localId = existing?.localId
                        ?: UUID.randomUUID().toString(),
                    remoteId = incoming.remoteId,
                    title = incoming.title,
                    body = incoming.body,
                    updatedAtMillis = incoming.updatedAtMillis,
                    pendingSync = false
                )
            )
        }
    }
}
```

**Điều quan trọng về ví dụ:** Đây là chính sách đơn giản **“ưu tiên giữ thay đổi cục bộ đang pending”**, không phải một thuật toán đồng bộ hai chiều hoàn chỉnh.

- Nếu cả server và client cùng thay đổi, cần quy tắc conflict: phiên bản server, revision/ETag, merge field hoặc yêu cầu người dùng giải quyết.
- Nếu thiết bị có một ghi chú offline mới `remoteId = null`, sau khi server tạo bản ghi và trả remote ID, phải cập nhật **chính entity có localId tương ứng**, không chèn một bản mới.
- Nếu có xóa (tombstone), đồng bộ phân trang, multi-user hoặc quyền truy cập, phải thiết kế thêm.
- Nếu server trả bản snapshot **cũ hơn** dữ liệu đã có, cần so version/revision; không được tự động nhận tất cả bản ghi khi `pendingSync = false`.
- Bảo đảm tính idempotent và transaction ở đúng ranh giới, tránh gửi lặp gây tạo nhiều note.

Dữ liệu server thiếu/không hợp lệ phải được phân loại trước hoặc được xử lý bằng error state phù hợp; không đổi thành entity giả bằng các giá trị mặc định tùy tiện.

### 10.3. Luồng đồng bộ một chiều và hai chiều

```mermaid
flowchart TD
    L[Người dùng sửa ghi chú khi offline] --> R[(Room: localId, pendingSync)]
    R --> O[UI đọc Flow từ Room]
    R --> W[WorkManager / SyncWorker]
    W --> API[Remote API]
    API --> ACK[Server trả ID/version/ACK]
    ACK --> M[Repository reconcile / merge]
    M --> R
```

Nhiệm vụ của Worker là gọi use case/repository và cập nhật kết quả được quản lý bởi data layer. Worker không cần dựng `NoteListItemUi`, không lưu nhãn màu hoặc Snackbar vào Room. Trong ứng dụng thật, WorkManager có thể được cấu hình theo điều kiện mạng, unique work và chính sách retry phù hợp với loại lỗi.

## 11. ViewModel ánh xạ domain thành trạng thái giao diện

ViewModel quan sát repository và cung cấp một `StateFlow` duy nhất cho màn hình danh sách. UI chỉ quan sát `NotesUiState`, không truy cập `NoteDao` hoặc Retrofit service.

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.flow.SharingStarted
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.catch
import kotlinx.coroutines.flow.map
import kotlinx.coroutines.flow.stateIn

class NotesViewModel(
    repository: NotesRepository
) : ViewModel() {

    val uiState: StateFlow<NotesUiState> =
        repository.observeNotes()
            .map<List<Note>, NotesUiState> { notes ->
                NotesUiState.Content(
                    items = notes.map { it.toListItemUi() }
                )
            }
            .catch { error ->
                emit(
                    NotesUiState.Error(
                        error.message ?: "Không đọc được ghi chú"
                    )
                )
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = NotesUiState.Loading
            )
}
```

Các điểm kiến trúc:

- `repository.observeNotes()` là `Flow<List<Note>>`; dữ liệu lưu bởi Room có thể cập nhật liên tục.
- Mapper `Note.toListItemUi()` giúp màn hình chỉ nhận những field cần hiển thị.
- `catch` chuyển lỗi upstream thành state; dự án thật cần mã lỗi, retry và localized messages có chủ đích.
- `stateIn` tạo `StateFlow` nóng phục vụ UI, có initial state `Loading`.
- `SharingStarted.WhileSubscribed(5_000)` dừng thu thập upstream sau một khoảng khi không còn subscriber; khi quay lại, upstream có thể được thu thập lại.

Nếu ViewModel dùng Room Entity trực tiếp, mọi thay đổi tên cột hoặc kiểu lưu đều có thể kéo theo thay đổi màn hình. Tách model khiến test UI có thể dùng `NoteListItemUi` giả mà không mở Room.

## 12. Compose dùng UI model, không dùng DTO hoặc Entity

Màn hình có thể hiển thị ba trạng thái chính:

```kotlin
@Composable
fun NotesScreen(
    viewModel: NotesViewModel,
    onOpenNote: (String) -> Unit
) {
    val state by viewModel.uiState
        .collectAsStateWithLifecycle()

    when (val current = state) {
        NotesUiState.Loading ->
            CircularProgressIndicator()

        is NotesUiState.Error ->
            Text(current.message)

        is NotesUiState.Content ->
            LazyColumn {
                items(
                    items = current.items,
                    key = { it.noteId }
                ) { item ->
                    NoteListRow(
                        item = item,
                        onClick = {
                            onOpenNote(item.noteId)
                        }
                    )
                }
            }
    }
}
```

Ví dụ dùng `collectAsStateWithLifecycle` (Lifecycle Compose), `LazyColumn`, `items`, Material 3 và các import tương ứng. `onOpenNote` được route/navigation layer cung cấp; ViewModel hoặc row không nên tự giữ `NavController`.

Một row hiển thị tiêu đề và trạng thái:

```kotlin
@Composable
fun NoteListRow(
    item: NoteListItemUi,
    onClick: () -> Unit
) {
    val statusLabel = when (item.badge) {
        SyncBadgeUi.WAITING ->
            stringResource(R.string.sync_waiting)

        SyncBadgeUi.COMPLETE ->
            stringResource(R.string.sync_complete)
    }

    ListItem(
        headlineContent = {
            Text(item.title)
        },
        supportingContent = {
            Column {
                if (item.subtitle.isNotBlank()) {
                    Text(
                        text = item.subtitle,
                        maxLines = 2,
                        overflow = TextOverflow.Ellipsis
                    )
                }
                Text(statusLabel)
            }
        },
        modifier = Modifier.clickable(onClick = onClick)
    )
}
```

Ví dụ có các chuỗi:

```xml
<resources>
    <string name="sync_waiting">Chờ đồng bộ</string>
    <string name="sync_complete">Đã đồng bộ</string>
</resources>
```

Mã minh họa cần import `stringResource`, `TextOverflow`, `ListItem`, `Column`, `clickable` và `R` của ứng dụng. Trong thực tế, có thể thêm icon với `contentDescription = null` nếu nhãn chữ đã nói đủ. Hình dạng, màu và accessibility đều thuộc tầng Compose, không thuộc DTO/Entity.

**Kết quả:** cùng `Note` có thể hiển thị ở danh sách, màn hình chi tiết hoặc thông báo đồng bộ với những UI model khác nhau, mà không sửa Room schema.

## 13. Thay đổi một tầng: những gì *không nên* thay đổi theo?

### 13.1. API đổi tên trường JSON

Server chuyển `updated_at_ms` thành `modified_at_ms` ở phiên bản API mới.

Nếu tách DTO, bạn có thể sửa annotation/mapper trong data remote layer. Room vẫn có `updatedAtMillis`, domain vẫn hiểu thời điểm cập nhật, UI vẫn hiển thị như cũ.

Nếu dùng chung model, thay đổi một key của JSON có thể tác động đến nhiều code không liên quan.

### 13.2. Room thêm cột cho đồng bộ

Bạn thêm `lastSyncErrorCode` hoặc `serverVersion` để phục vụ conflict resolution.

Cần cập nhật Entity, Room migration, repository/domain mapper và logic đồng bộ **nếu có liên quan**. Một row UI chỉ dùng tiêu đề và trạng thái có thể không đổi.

### 13.3. UI đổi cách hiển thị trạng thái

Nhà thiết kế muốn thay badge text bằng icon + text; hoặc tablet cần hai cột danh sách/chi tiết.

Chủ yếu sửa UI model/Compose, không đổi API contract hay schema Room. Trạng thái `PENDING` và `SYNCED` vẫn do domain/repository định nghĩa.

### 13.4. Công việc nền đổi từ đồng bộ thủ công sang WorkManager

Repository/use case thực hiện đồng bộ được thay bằng scheduler và Worker. Room vẫn là nguồn dữ liệu cho ViewModel. Nếu Composable chỉ nhận UI state/callback, màn hình không bị phụ thuộc vào cách công việc chạy.

### 13.5. Dữ liệu cũ không hợp lệ

API thiếu `title`, còn Room có dữ liệu đã lưu từ các version cũ. Lúc này cần xử lý lỗi theo biên cụ thể:

- DTO không hợp lệ → reject/quarantine và báo lỗi ingest.
- Room schema không tương thích → migration hoặc chính sách phục hồi có kiểm soát.
- Domain invariant sai → test và sửa quy tắc mapping/validation.
- UI thiếu field tùy chọn → hiển thị fallback có chủ đích, không âm thầm tạo dữ liệu nghiệp vụ giả.

## 14. Các kiểu lỗi khi “rò rỉ model” qua ranh giới

| Mùi code | Hậu quả | Hướng xử lý |
| --- | --- | --- |
| Composable nhận `NoteDto` | UI phụ thuộc tên trường/nullable của API. | DTO → domain → UI model. |
| ViewModel nhận `NoteEntity` | Logic màn hình phụ thuộc Room schema/annotation. | Repository trả domain hoặc model đã chuẩn hóa. |
| Room Entity có `Color`, `@Composable`, `Context` | Tầng dữ liệu phụ thuộc Android UI. | Đưa kiểu hiển thị/chuỗi vào UI layer. |
| API request dùng `NoteListItemUi` | Gửi nhãn hiển thị và thiếu field server cần. | Tạo request DTO theo hợp đồng API. |
| Dùng `!!` trong mọi mapper | Dữ liệu lỗi từ server khiến app crash. | Validate ở biên, xử lý lỗi thành kết quả rõ ràng. |
| Dùng `orEmpty()` cho mọi trường nullable | Có thể làm mất phân biệt “thiếu” và “rỗng”. | Chỉ fallback theo hợp đồng, nếu không thì reject hoặc giữ trạng thái chưa biết. |
| Dùng server ID làm PK khi hỗ trợ offline create | Bản ghi chưa có ID, khó giữ identity khi đồng bộ. | Dùng local ID bền vững, ánh xạ remote ID. |
| Đặt `syncLabel = "Đã đồng bộ"` trong database | Không bản địa hóa được, có thể sai nghĩa. | Lưu trạng thái nghiệp vụ, format bằng tài nguyên UI. |
| Remote snapshot luôn ghi đè Room | Mất local edits chưa sync. | Merge theo pending/revision/conflict policy. |
| Mỗi lần pull đều sinh local ID mới | Tạo bản ghi trùng lặp. | Tra remote ID và bảo toàn local ID. |
| Dùng `System.currentTimeMillis()` thay mọi timestamp server thiếu | Sai thứ tự/xung đột đồng bộ. | Phân biệt thời gian local/server, xác minh payload. |
| Map toàn bộ entity với 40 field vào một row | UI nhận dữ liệu thừa; khó bảo trì. | Tạo model UI vừa đủ hoặc truy vấn phù hợp. |
| Mapper gọi network hoặc cập nhật DB ngầm | Unit test khó, side effect khó truy nguyên. | Mapper thuần; Repository/use case thực hiện I/O. |

## 15. Kiểm thử từng tầng độc lập

Tách model mang lại lợi ích lớn trong kiểm thử: lỗi chuyển đổi, schema, đồng bộ và giao diện không cần được kiểm tra bằng cùng một bài test.

### 15.1. Unit test: DTO hợp lệ

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class NoteMapperTest {
    @Test
    fun dtoMapsToValidatedIncomingNote() {
        val dto = NoteDto(
            id = "srv-742",
            title = " Ôn Kotlin Flow ",
            body = null,
            updatedAtEpochMs = 1734300000000L
        )

        val incoming = dto.toIncomingNote()

        assertEquals("srv-742", incoming.remoteId)
        assertEquals("Ôn Kotlin Flow", incoming.title)
        assertEquals("", incoming.body)
        assertEquals(
            1734300000000L,
            incoming.updatedAtMillis
        )
    }
}
```

Test chứng minh mapping không phụ thuộc Room hoặc Compose; quyết định trim/fallback được kiểm tra cụ thể.

### 15.2. Unit test: reject dữ liệu sai hợp đồng

```kotlin
import org.junit.Assert.assertThrows

@Test
fun dtoWithoutTitleIsRejected() {
    val dto = NoteDto(
        id = "srv-742",
        title = null,
        body = "Nội dung",
        updatedAtEpochMs = 1734300000000L
    )

    assertThrows(InvalidRemoteNote::class.java) {
        dto.toIncomingNote()
    }
}
```

`assertThrows` yêu cầu JUnit version hỗ trợ API này (hoặc dùng `assertFailsWith` của Kotlin test tùy cấu hình). Một bản ghi lỗi không được âm thầm đưa vào UI như thể hợp lệ.

### 15.3. Unit test: Entity sang domain và UI

```kotlin
@Test
fun localPendingEntityMapsToWaitingUiBadge() {
    val entity = NoteEntity(
        localId = "local-5",
        remoteId = null,
        title = "Bản nháp",
        body = "Sẽ gửi khi có mạng",
        updatedAtMillis = 1000L,
        pendingSync = true
    )

    val ui = entity.toDomain().toListItemUi()

    assertEquals("local-5", ui.noteId)
    assertEquals("Bản nháp", ui.title)
    assertEquals(SyncBadgeUi.WAITING, ui.badge)
}
```

Test này dùng cùng imports trong class `NoteMapperTest`. Nó kiểm tra **ý nghĩa trạng thái** nhưng không kiểm thử màu/icon/chuỗi bản địa hóa, vì các chi tiết đó thuộc Compose.

### 15.4. Repository/Room integration test

Dùng Room in-memory database trong instrumented test hoặc môi trường test phù hợp, rồi kiểm tra:

- Tạo bản ghi offline → `remoteId = null`, `pendingSync = true`.
- `observeNotes()` phát ghi chú mới.
- Nhận bản ghi server có `remoteId` đã tồn tại → giữ đúng `localId`, không tạo bản sao.
- Nhận remote snapshot khi local đang pending → không ghi đè local edit theo chính sách của ví dụ.
- Ghi nhiều mục trong transaction → không có trạng thái trung gian bất nhất ngoài mong đợi.
- Migration version cũ → mới giữ được dữ liệu và index cần thiết.

Với WorkManager, dùng công cụ test của WorkManager để kiểm tra constraints, retry, mapping lỗi và việc xác nhận remote ID khi server trả thành công. **Không coi một bài unit test mapper là bằng chứng rằng đồng bộ hai chiều đã hoàn chỉnh.**

### 15.5. ViewModel và Compose test

- Cấp Fake Repository phát `Flow<List<Note>>`, xác nhận ViewModel chuyển sang `NotesUiState.Content`.
- Khi repository phát danh sách mới, kiểm tra UI state cập nhật.
- Compose UI test nhận model giả `NoteListItemUi` và xác minh tiêu đề, nhãn đồng bộ, callback mở đúng local ID.
- Nếu Room đang trống, phân biệt trạng thái loading và content rỗng.
- Test accessibility nhãn sync trong cả light/dark theme; đừng để nhãn phụ thuộc màu.

## 16. Bài thực hành: ba bản ghi, hai ID và một thay đổi offline

### 16.1. Dữ kiện

Ứng dụng ghi chú có các model đúng như bài:

- API `NoteDto(id, title, body, updatedAtEpochMs)`.
- Room `NoteEntity(localId, remoteId, title, body, updatedAtMillis, pendingSync)`.
- Domain `Note` có `SyncState.PENDING` và `SYNCED`.
- UI `NoteListItemUi(noteId, title, subtitle, badge)`.

Ban đầu Room có:

| localId | remoteId | title | body | pendingSync |
| --- | --- | --- | --- | --- |
| `local-10` | `srv-10` | “Kotlin cơ bản” | “Bản trên thiết bị” | `false` |
| `local-11` | `srv-11` | “Compose UI” | “Đã sửa khi offline” | `true` |
| `local-12` | `null` | “Ghi chú mới” | “Chưa có ID server” | `true` |

Sau đó máy chủ trả hai DTO:

```json
[
  {
    "id": "srv-10",
    "title": "Kotlin căn bản",
    "body": "Nội dung từ server",
    "updated_at_ms": 1734300000000
  },
  {
    "id": "srv-11",
    "title": "Compose UI",
    "body": "Snapshot cũ từ server",
    "updated_at_ms": 1734300001000
  }
]
```

**Giả định của bài tập:** Repository dùng đúng chính sách `RemoteNoteApplier` ở phần 10: nếu entity có `pendingSync = true`, giữ local edit; nếu không pending, nhận snapshot server; không xóa bản ghi cục bộ vắng mặt trong response; dữ liệu timestamp hợp lệ. Bài này không đặt thêm quy tắc xử lý xung đột hai chiều.

### 16.2. Nhiệm vụ

1. DTO nào nên được map thành `IncomingNote` trước khi ghi Room? Có được dùng `NoteDto` trực tiếp trong Compose không?
2. Sau khi áp dụng hai DTO, `local-10` còn giữ local ID nào? Tiêu đề và nội dung sẽ là gì?
3. `local-11` có bị thay bằng “Snapshot cũ từ server” không? Vì sao?
4. `local-12` có biến mất vì nó không nằm trong response không?
5. Cả ba bản ghi sẽ có `SyncBadgeUi` gì?
6. Khi user nhấn mở “Ghi chú mới”, UI nên điều hướng theo `local-12` hay một `remoteId` chưa có?
7. Khi WorkManager gửi `local-12` và server trả `id = "srv-12"`, cần cập nhật phần nào mà không làm đổi ID điều hướng?
8. API bắt đầu gửi `"body": null`. Theo hợp đồng đã giả định, mapping xử lý thế nào? Nếu null mang nghĩa “không cập nhật field” trong PATCH thì sao?
9. Nêu các unit/integration test cần viết để bảo vệ những quy tắc này.
10. Chỉ ra một lý do UI model không nên chứa `@Entity` hay `@Serializable`.

### 16.3. Gợi ý tự đối chiếu

<details>
<summary>Xem đáp án và giải thích</summary>

**1.** Cả hai `NoteDto` được kiểm tra và chuyển thành `IncomingNote`. Không đưa DTO trực tiếp vào Compose; UI nhận model đã được ViewModel chuẩn hóa.

**2.** `local-10` có `pendingSync = false` nên được cập nhật từ server, **vẫn giữ `localId = "local-10"`**, `remoteId = "srv-10"`, tiêu đề “Kotlin căn bản”, nội dung “Nội dung từ server”.

**3.** `local-11` đang `pendingSync = true`, nên theo chính sách ví dụ, repository **không ghi đè** bằng snapshot server; nội dung “Đã sửa khi offline” được giữ. Một ứng dụng thật còn cần giải quyết conflict dựa trên revision/version.

**4.** `local-12` không bị xóa vì response chỉ là hai bản ghi cập nhật; đề bài không định nghĩa đây là snapshot toàn bộ server, không có yêu cầu xóa những mục không xuất hiện.

**5.** `local-10` ánh xạ `SyncBadgeUi.COMPLETE`; `local-11` và `local-12` ánh xạ `SyncBadgeUi.WAITING`.

**6.** Điều hướng theo `localId = "local-12"` để hoạt động offline và giữ ổn định.

**7.** Cập nhật `remoteId = "srv-12"` trên entity có `localId = "local-12"`, thay trạng thái pending theo ACK hợp lệ; không tạo entity cục bộ mới với localId khác. Phải bảo đảm thao tác và xác nhận phía server tuân theo chính sách sync.

**8.** Với response contract đã nêu, `body.orEmpty()` cho kết quả chuỗi rỗng. Với PATCH nơi null nghĩa “giữ nguyên”, phải dùng loại request/mapping riêng, **không** đổi null thành rỗng.

**9.** Test validate DTO, merge theo remoteId, bảo toàn localId, giữ pending edits, không xóa local-only, nhận ACK, migration và quan sát Flow. Test UI bằng model giả để kiểm tra nhãn/điều hướng.

**10.** UI model mô tả nhu cầu hiển thị, không phải cấu trúc JSON/SQLite. Đưa annotation đó vào UI khiến thay đổi contract dữ liệu có thể gây sửa code giao diện không liên quan.

</details>

## 17. Checklist thiết kế mô hình khi phát triển tính năng mới

- [ ] Đã xác định rõ **hợp đồng API** và các trường có thể null/thiếu.
- [ ] Có response DTO và request DTO riêng khi hai payload khác nhau.
- [ ] Không dùng annotation JSON làm chuẩn cho schema Room.
- [ ] Room Entity mô tả dữ liệu cần lưu bền vững và trạng thái offline.
- [ ] Nếu hỗ trợ offline-create, có chiến lược **local ID** và **remote ID** rõ ràng.
- [ ] Mapping API kiểm tra thiếu trường, định dạng và **đơn vị thời gian**.
- [ ] Không dùng giá trị mặc định che khuất lỗi hợp đồng.
- [ ] Domain model có tên/trạng thái mang nghĩa nghiệp vụ; không chứa kiểu UI.
- [ ] UI model chỉ chứa thông tin màn hình cần và không ôm toàn bộ object khi không cần.
- [ ] Chuỗi giao diện được bản địa hóa ở tầng phù hợp, không lưu trong database.
- [ ] Repository là nơi điều phối remote/local, giao diện không truy cập DAO hoặc API trực tiếp.
- [ ] Room hoặc nguồn dữ liệu đã chọn là source of truth nhất quán cho UI offline-first.
- [ ] Thay đổi local đang pending không bị remote snapshot ghi đè vô điều kiện.
- [ ] Có quy tắc conflict và ACK rõ ràng khi dữ liệu được đồng bộ hai chiều.
- [ ] WorkManager xử lý tác vụ nền; StateFlow/ViewModel cung cấp trạng thái hiển thị.
- [ ] Thay đổi schema có migration/test từ version cũ.
- [ ] Mapper thuần có unit test cho dữ liệu hợp lệ và sai hợp đồng.
- [ ] Repository/Room có integration test, Compose có UI test riêng.
- [ ] Các thay đổi API/UI/DB không tạo phụ thuộc vòng không cần thiết giữa các tầng.

## 18. Tài liệu tham khảo chính thức

- [Guide to app architecture — Android Developers](https://developer.android.com/topic/architecture): các tầng UI/data và cách tổ chức nguồn dữ liệu.
- [Data layer — Android Developers](https://developer.android.com/topic/architecture/data-layer): Repository, nguồn dữ liệu, single source of truth.
- [Domain layer — Android Developers](https://developer.android.com/topic/architecture/domain-layer): use case, domain layer tùy chọn.
- [UI layer — Android Developers](https://developer.android.com/topic/architecture/ui-layer): UI state, ViewModel và luồng dữ liệu.
- [Offline-first data layer — Android Developers](https://developer.android.com/topic/architecture/data-layer/offline-first): thiết kế local source of truth và đồng bộ.
- [Persist data with Room — Android Developers](https://developer.android.com/training/data-storage/room): Entity, DAO, SQLite và cơ chế lưu trữ.
- [Room migrations — Android Developers](https://developer.android.com/training/data-storage/room/migrating-db-versions): cập nhật schema khi người dùng nâng phiên bản ứng dụng.
- [State and Jetpack Compose — Android Developers](https://developer.android.com/develop/ui/compose/state): trạng thái giao diện và state hoisting.
- [WorkManager — Android Developers](https://developer.android.com/topic/libraries/architecture/workmanager): điều phối tác vụ nền theo điều kiện.
- [kotlinx.serialization — Kotlin](https://kotlinlang.org/docs/serialization.html): DTO và JSON mapping.

**Ghi nhớ:** **DTO trả lời “máy chủ gửi/nhận gì?”**, **Room Entity trả lời “thiết bị phải lưu gì?”**, **domain model trả lời “dữ liệu có ý nghĩa nghiệp vụ nào?”**, còn **UI model trả lời “màn hình cần hiển thị và tương tác với gì?”**. Dùng mapper ở ranh giới, Repository để điều phối và Room làm nguồn dữ liệu cục bộ cho ứng dụng offline-first. Khi cấu trúc được tách đúng trách nhiệm, bạn có thể thay API, schema, layout Compose hoặc cơ chế đồng bộ WorkManager với ít phụ thuộc chéo hơn và dễ kiểm thử hơn.
