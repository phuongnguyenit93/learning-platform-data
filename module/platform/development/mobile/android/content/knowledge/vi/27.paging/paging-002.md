# Hiển thị trạng thái tải đầu, tải thêm và thử lại

Một ứng dụng sổ tay Android có thể chứa hàng chục nghìn ghi chú. Thay vì tải toàn bộ vào bộ nhớ rồi đưa cho `LazyColumn`, ứng dụng dùng **Paging 3** để lấy dữ liệu theo từng trang. Người dùng nhìn thấy trang đầu, cuộn tới cuối để tải thêm và có thể gặp lỗi do mất mạng, máy chủ gián đoạn hoặc truy vấn cơ sở dữ liệu thất bại.

Chỉ hiển thị các dòng ghi chú khi có dữ liệu là **chưa đủ**. Một màn hình phân trang tốt phải trả lời rõ ràng ba câu hỏi:

1. **Tải đầu:** Người dùng vừa mở danh sách và chưa có dữ liệu để xem — hiển thị gì?
2. **Tải thêm:** Một số ghi chú đã hiện, trang kế tiếp đang tải hoặc bị lỗi — có giữ nguyên những dòng đã tải không?
3. **Thử lại:** Khi tải thất bại, bấm **Thử lại** có tiếp tục phần vừa lỗi hay vô tình tải lại toàn bộ danh sách?

Bài thuộc chương **Phân trang dữ liệu** của lộ trình **ANDROID_APPLICATION_DEVELOPMENT**: phát triển ứng dụng Android bằng **Kotlin và Jetpack Compose**, điều phối trạng thái bằng ViewModel/Flow, lưu cục bộ bằng Room, hoạt động ngoại tuyến và đồng bộ nền với WorkManager, kiểm thử trên thiết bị trước khi phát hành Google Play. Trọng tâm là **biểu diễn `LoadState` bằng Compose**, không viết lại thuật toán Paging từ đầu.

> **Phạm vi phiên bản:** Ví dụ dùng AndroidX Paging **3.5.3** (bản ổn định được ghi trong tài liệu AndroidX vào tháng 10/2026), `androidx.paging:paging-compose`, `LazyPagingItems`, `LoadState` và `PagingConfig`. Dự án cần đồng bộ phiên bản các artifact Paging; kiểm tra minSdk và bộ Compose/Kotlin/Room của dự án trước khi sao chép. Bài dùng **Room `PagingSource`** làm đường chính; phần `RemoteMediator` giải thích sự khác biệt khi ứng dụng có cache và mạng.

## 1. Kết quả học tập

Sau bài này, bạn có thể:

1. Giải thích vì sao phân trang cần trạng thái **tải đầu**, **tải thêm**, **hết trang** và **thử lại** tách biệt.
2. Phân biệt `LoadType.REFRESH`, `LoadType.APPEND` và `LoadType.PREPEND`.
3. Đọc `LazyPagingItems.loadState.refresh` và `loadState.append` trong Compose.
4. Phân biệt `LoadState.Loading`, `LoadState.NotLoading` và `LoadState.Error`.
5. Thiết kế màn hình tải đầu khi **chưa có item**, bao gồm loading, lỗi và dữ liệu thật sự rỗng.
6. Hiển thị loading footer cuối danh sách khi đang tải trang kế tiếp.
7. Giữ các ghi chú đã tải nếu **append thất bại**, đồng thời hiển thị footer lỗi và nút thử lại.
8. Dùng `lazyPagingItems.retry()` cho request thất bại và `refresh()` cho hành động tải mới do người dùng chủ động chọn.
9. Sử dụng `endOfPaginationReached` trên trạng thái `append` để biết khi nào không còn trang tiếp theo.
10. Phân biệt **refresh đang chạy khi đã có dữ liệu** với trạng thái lần đầu chưa có gì để hiển thị.
11. Xử lý placeholder/null item, stable item key và content type trong `LazyColumn`.
12. Kết nối `Room DAO → Pager → Flow<PagingData> → ViewModel.cachedIn → collectAsLazyPagingItems`.
13. Phân biệt trạng thái `source` (Room/PagingSource) với `mediator` (network/RemoteMediator) trong ứng dụng offline-first.
14. Tránh lỗi trigger tải thêm thủ công vô hạn, retry lặp trong recomposition hoặc che toàn bộ dữ liệu khi lỗi nhỏ.
15. Tạo khả năng truy cập cho loading/error/footer với thông báo chữ và thao tác Thử lại.
16. Viết test cho quy tắc UI, callback retry và kiểm thử tình huống thất bại có kiểm soát.

## 2. Tình huống xuyên suốt: danh sách ghi chú theo thời gian

Giả sử mỗi ghi chú có:

| ID | Tiêu đề | updatedAtMillis | Mô tả |
| --- | --- | --- | --- |
| `note-08` | Kiểm thử Paging | 800 | Sửa gần nhất. |
| `note-07` | Xử lý lỗi mạng | 700 | Tài liệu thử. |
| `note-06` | Lưu bản nháp | 600 | Có dữ liệu offline. |
| `note-05` | Thiết kế Room | 500 | Ghi chú kỹ thuật. |
| `note-04` | Jetpack Compose | 400 | Màn hình ghi chú. |
| `note-03` | ViewModel và Flow | 300 | Quản lý trạng thái. |
| `note-02` | WorkManager | 200 | Đồng bộ nền. |
| `note-01` | Kế hoạch học Android | 100 | Ghi chú cũ nhất. |

Các số thời gian `100…800` là **giá trị thử nghiệm để sắp xếp**, không phải epoch milliseconds thực.

Để dễ quan sát, bài thực hành giả định mỗi trang có **3 phần tử**:

```text
Trang 1: note-08, note-07, note-06
Trang 2: note-05, note-04, note-03
Trang 3: note-02, note-01
Hết dữ liệu.
```

Với dữ liệu ví dụ này, người dùng có thể thấy những pha sau:

```text
Mở danh sách
  └─ REFRESH = Loading, chưa có item
       └─ REFRESH = NotLoading, hiện trang đầu
             └─ Cuộn gần cuối
                  └─ APPEND = Loading
                       ├─ Thành công → thêm trang 2
                       └─ Thất bại → giữ trang 1, hiện footer "Thử lại"
                                         └─ retry() → tiếp tục trang lỗi
             └─ APPEND = NotLoading(endOfPaginationReached=true)
                  └─ Không còn trang tiếp theo.
```

### 2.1. Yêu cầu trải nghiệm

- Khi danh sách chưa có phần tử và đang tải, hiển thị **chỉ báo tải đầu** cùng nhãn dễ hiểu.
- Khi tải đầu lỗi, hiển thị **một màn hình lỗi có nút Thử lại**.
- Khi tải đầu thành công với `0` ghi chú, hiển thị **trạng thái trống**; không gọi đó là lỗi mạng.
- Khi đã có phần tử và đang tải thêm, chỉ hiển thị **loading ở cuối danh sách**; không chặn người dùng xem các phần tử hiện có.
- Khi tải thêm lỗi, vẫn hiển thị phần đã tải và một footer có **Thử tải thêm**.
- Khi người dùng chủ động làm mới dữ liệu, không mặc định xóa sạch nội dung đang có để thay bằng một spinner toàn màn hình.
- Khi đã hết trang, không để loading quay vô hạn hoặc tự gửi thêm yêu cầu.
- Khi có Room cache và `RemoteMediator`, ưu tiên hiển thị dữ liệu cục bộ đang có ngay cả khi đồng bộ từ mạng thất bại.

## 3. Ba hướng tải của Paging

Paging 3 phân biệt ba `LoadType`:

| Loại | Khi nào xuất hiện? | Vị trí hiển thị phù hợp |
| --- | --- | --- |
| **REFRESH** | Tải ban đầu, thế hệ `PagingData` mới hoặc làm mới dữ liệu. | Toàn màn hình nếu chưa có item; thanh tiến trình nhỏ nếu đã có item. |
| **APPEND** | Cần thêm các item phía cuối theo thứ tự danh sách. | Footer ở cuối `LazyColumn`. |
| **PREPEND** | Cần thêm item phía đầu nếu nguồn phân trang theo cả hai hướng. | Header ở đầu `LazyColumn` khi cần. |

Bài tập trung vào danh sách ghi chú **mới sửa ở trên, cuộn xuống để tải cũ hơn**, nên APPEND là chiều tải thêm chủ đạo.

**Cảnh báo:** `REFRESH` không chỉ xảy ra đúng một lần lúc mở app. Nó còn xảy ra khi nguồn dữ liệu bị invalidated, người dùng yêu cầu refresh hoặc một thế hệ `PagingData` mới được tạo. Do đó, **“refresh = Loading” không tự động đồng nghĩa “chưa có dữ liệu”**.

### 3.1. Ba trạng thái của một load request

```kotlin
sealed class LoadState {
    class Loading : LoadState()
    class NotLoading(
        val endOfPaginationReached: Boolean
    ) : LoadState()
    class Error(
        val error: Throwable
    ) : LoadState()
}
```

Đây là **sơ đồ khái niệm**, không phải định nghĩa source code đầy đủ của thư viện.

| Trạng thái | Ý nghĩa | UI có thể làm gì? |
| --- | --- | --- |
| `LoadState.Loading` | Đang tải. | Progress indicator và mô tả. |
| `LoadState.NotLoading` | Hiện không có thao tác tải hoặc lỗi của hướng đó. | Hiển thị dữ liệu, trạng thái rỗng hoặc kết thúc. |
| `LoadState.Error` | Một yêu cầu tải ở hướng tương ứng thất bại. | Hiển thị lỗi và nút thử lại. |

`LoadState.NotLoading` **không đồng nghĩa luôn hết dữ liệu**. Với APPEND, chỉ kiểm tra `endOfPaginationReached` trên `NotLoading` để biết hướng cuối đã hoàn tất theo nguồn Paging đang dùng. Với REFRESH, cờ kết thúc này **không dùng để quyết định đã hết danh sách**.

### 3.2. `CombinedLoadStates`

Trong Compose:

```kotlin
val states = lazyPagingItems.loadState

val refreshState = states.refresh
val appendState = states.append
val prependState = states.prepend
```

`loadState` là một `CombinedLoadStates`. Nó chứa trạng thái tổng hợp và các trạng thái nguồn cụ thể:

```kotlin
val localRefresh = states.source.refresh
val remoteRefresh = states.mediator?.refresh
```

Nếu không có `RemoteMediator`, `states.mediator` là `null`. Với `RemoteMediator`, các thuộc tính `refresh`/`append` tổng hợp thường phản ánh cả nguồn mạng và Room; dùng `source` hoặc `mediator` trực tiếp khi giao diện cần phân biệt **đã hiển thị dữ liệu cục bộ** với **đang đồng bộ mạng**. Phần này được làm rõ ở mục offline-first.

## 4. Phân biệt các trạng thái màn hình trước khi viết Compose

Một lỗi UX phổ biến là chỉ dùng:

```kotlin
if (lazyPagingItems.itemCount == 0) {
    Text("Chưa có ghi chú")
}
```

Cách này có thể hiện **“Chưa có ghi chú”** ngay trong lần tải đầu, khi dữ liệu chưa về hoặc việc tải đã lỗi. Người dùng không biết app đang làm gì.

Đối với ví dụ **tắt placeholders**, dùng ma trận:

| `refresh` | `itemCount` | Trạng thái màn hình |
| --- | ---: | --- |
| `Loading` | 0 | **Đang tải đầu**: spinner toàn vùng nội dung. |
| `Error` | 0 | **Tải đầu lỗi**: lỗi và nút `retry()`. |
| `NotLoading` | 0 | **Thành công nhưng trống**: “Chưa có ghi chú”. |
| `Loading` | > 0 | **Đang làm mới**: giữ danh sách, thông báo tải nhẹ. |
| `Error` | > 0 | **Làm mới lỗi**: giữ danh sách, banner lỗi + `retry()`. |
| `NotLoading` | > 0 | **Có dữ liệu**: hiển thị `LazyColumn` và theo dõi APPEND. |

**Phạm vi ma trận:** Giả định `enablePlaceholders = false`, dùng trạng thái tổng hợp phù hợp với bộ dữ liệu hiển thị. Nếu bật placeholders, `itemCount` có thể gồm vị trí `null` chưa tải; xem `itemSnapshotList.items` và `source`/`mediator` nếu cần biết thật sự đã có item nào. Không kết luận “có dữ liệu” chỉ vì `itemCount > 0` khi placeholders bật.

### 4.1. Vì sao giữ danh sách khi làm mới lỗi?

Giả sử đã tải 6 ghi chú, sau đó người dùng kéo để làm mới nhưng mất mạng. Lỗi refresh **không có nghĩa 6 ghi chú đã hiển thị bị xóa khỏi Room**.

Một trải nghiệm tốt là:

```text
┌─────────────────────────────┐
│ Không thể cập nhật. Thử lại │  ← banner nhỏ
├─────────────────────────────┤
│ note-08                     │
│ note-07                     │
│ note-06                     │
│ note-05                     │
│ note-04                     │
│ note-03                     │
└─────────────────────────────┘
```

Nếu app vẫn có dữ liệu hợp lệ để trình bày, tránh che nó bằng **màn hình lỗi toàn trang** chỉ vì một request refresh lỗi.

### 4.2. APPEND có một ma trận riêng

| `append` | Đã có item | Kỳ vọng |
| --- | --- | --- |
| `Loading` | Có | Footer “Đang tải thêm…” cuối danh sách. |
| `Error` | Có | Footer “Không tải được trang tiếp theo” + Thử lại. |
| `NotLoading(endOfPaginationReached=false)` | Có | Không cần footer; có thể tải trang sau khi gần cuối. |
| `NotLoading(endOfPaginationReached=true)` | Có | Có thể hiển thị “Đã xem hết ghi chú” hoặc im lặng theo thiết kế. |

**Không hiển thị footer tải thêm khi màn hình đang ở trạng thái loading đầu**. Phân biệt loại tải giúp người dùng hiểu những gì đã hiển thị vẫn còn tương tác được.

## 5. Dependency cần dùng

Ví dụ `build.gradle.kts` của module Android (dùng Paging 3.5.3 nhất quán):

```kotlin
dependencies {
    val pagingVersion = "3.5.3"

    implementation(
        "androidx.paging:paging-runtime:$pagingVersion"
    )
    implementation(
        "androidx.paging:paging-compose:$pagingVersion"
    )

    // Room, Lifecycle và Compose đã được cấu hình
    // trong module Android của lộ trình.
    implementation(libs.androidx.lifecycle.viewmodel.ktx)
    implementation(libs.androidx.room.runtime)
    implementation(libs.androidx.room.ktx)

    // Chỉ thêm khi viết unit test Paging:
    testImplementation(
        "androidx.paging:paging-testing:$pagingVersion"
    )
}
```

`libs...` là **tên alias minh họa**, không phải các alias mặc định có sẵn ở mọi dự án. Cần khai báo chúng trong version catalog hoặc thay bằng Maven coordinates phù hợp. Room compiler/KSP, Compose compiler và Android Gradle Plugin là phần cấu hình của module, không được thể hiện đầy đủ ở đây.

- **`paging-runtime`:** API để dùng Paging trên Android.
- **`paging-compose`:** `collectAsLazyPagingItems`, `LazyPagingItems`, `itemKey`/`itemContentType` và các tiện ích Compose.
- **`paging-testing`:** hỗ trợ kiểm thử Flow/PagingData trong test phù hợp.
- **Room:** DAO có thể trả `PagingSource` thay vì tải toàn bộ danh sách.

Tham khảo: [AndroidX Paging release notes](https://developer.android.com/jetpack/androidx/releases/paging) và [Paging Compose reference](https://developer.android.com/reference/kotlin/androidx/paging/compose/LazyPagingItems).

## 6. Nguồn dữ liệu: Room DAO trả `PagingSource`

Ta dùng Room làm nguồn dữ liệu cục bộ. Để danh sách có thứ tự xác định, dùng hai cột sắp xếp:

```sql
ORDER BY updatedAtMillis DESC, id DESC
```

`id` là tie-breaker khi hai ghi chú có cùng timestamp, giúp thứ tự ổn định và giảm hiện tượng item nhảy vị trí ngoài ý muốn.

### 6.1. Entity và DAO

```kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import androidx.room.Query
import androidx.paging.PagingSource

@Entity(
    tableName = "notes",
    indices = [
        Index(
            value = ["ownerId", "isArchived", "updatedAtMillis"],
            name = "idx_notes_listing"
        )
    ]
)
data class NoteEntity(
    @PrimaryKey val id: String,
    val ownerId: String,
    val title: String,
    val body: String,
    val isArchived: Boolean,
    val updatedAtMillis: Long
)

@Dao
interface NotesDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE ownerId = :ownerId
          AND isArchived = 0
        ORDER BY updatedAtMillis DESC, id DESC
        """
    )
    fun pagingSource(
        ownerId: String
    ): PagingSource<Int, NoteEntity>
}
```

**Lưu ý thiết kế index:** Bài tập trung vào `LoadState`. Index phía trên là ví dụ cơ bản. Với bảng lớn, cần thiết kế thứ tự cột/hướng sắp xếp dựa trên `WHERE`, `ORDER BY` và `EXPLAIN QUERY PLAN`. Room có thể tạo index tổng hợp với `Index.orders` nếu cần; không suy ra index trong ví dụ là tối ưu cho mọi dữ liệu.

### 6.2. Vì sao DAO không trả `List<NoteEntity>`?

Nếu viết:

```kotlin
@Query("SELECT * FROM notes ORDER BY updatedAtMillis DESC")
suspend fun allNotes(): List<NoteEntity>
```

repository sẽ nhận **toàn bộ các dòng**. `LazyColumn` chỉ giảm công việc **vẽ các item đang thấy**, không làm cho truy vấn `SELECT *` tự động tải theo trang. Trong khi đó, Room `PagingSource` phối hợp với Paging để tải phần dữ liệu cần thiết theo `PagingConfig` và invalidation của database.

### 6.3. Khi Room thay đổi dữ liệu

Nếu người dùng thêm, sửa hoặc xóa ghi chú đã commit vào Room:

1. Room biết bảng có thay đổi.
2. `PagingSource` liên quan có thể bị invalidated.
3. `Pager` phát thế hệ `PagingData` mới.
4. UI Compose nhận item và `loadState` mới khi chúng sẵn sàng.

Bạn **không cần tự gọi `lazyPagingItems.refresh()` sau mỗi transaction Room** chỉ để ép danh sách cập nhật. `refresh()` là tín hiệu dành cho hành động UI-driven refresh; DB invalidation nên được quản lý bởi data layer/Paging.

## 7. `Pager` và Repository: nơi tạo Flow phân trang

Model hiển thị chỉ cần các trường phục vụ danh sách:

```kotlin
data class NoteListItem(
    val id: String,
    val title: String,
    val updatedAtMillis: Long
)

fun NoteEntity.toListItem(): NoteListItem =
    NoteListItem(
        id = id,
        title = title,
        updatedAtMillis = updatedAtMillis
    )
```

Một repository mẫu:

```kotlin
import androidx.paging.Pager
import androidx.paging.PagingConfig
import androidx.paging.PagingData
import androidx.paging.map
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.map

class NotesRepository(
    private val dao: NotesDao
) {
    fun pageNotes(
        ownerId: String
    ): Flow<PagingData<NoteListItem>> {
        return Pager(
            config = PagingConfig(
                pageSize = 20,
                initialLoadSize = 40,
                prefetchDistance = 5,
                enablePlaceholders = false
            ),
            pagingSourceFactory = {
                dao.pagingSource(ownerId)
            }
        ).flow.map { pagingData ->
            pagingData.map { entity ->
                entity.toListItem()
            }
        }
    }
}
```

**Phân tích cấu hình:**

| Tham số | Giá trị minh họa | Ý nghĩa |
| --- | ---: | --- |
| `pageSize` | 20 | Kích thước trang được đề xuất cho `PagingSource`; nguồn có thể trả số lượng khác. |
| `initialLoadSize` | 40 | Kích thước đề xuất cho lần tải đầu; có thể khác `pageSize`. |
| `prefetchDistance` | 5 | Khi việc truy cập item tiến gần mép dữ liệu đã tải, Paging có thể tải thêm. |
| `enablePlaceholders` | false | Không tạo các vị trí placeholder để đại diện số item chưa tải. |

**Quan trọng:** `pageSize` **không có nghĩa mỗi request/load luôn trả đúng 20 item**. `PagingSource` có thể tải `initialLoadSize` ở lần đầu, dữ liệu còn ít hơn, hoặc áp dụng những chính sách khác. Với thử nghiệm “mỗi trang ba ghi chú” ở mục 2, ta sẽ dùng **`PagingConfig(pageSize = 3, initialLoadSize = 3)`** ở nguồn kiểm thử, không mặc định rằng cấu hình sản xuất 20/40 chỉ hiển thị ba ghi chú đầu tiên.

### 7.1. Tránh giữ Pager trong composable

Không tạo:

```kotlin
@Composable
fun BadNotesScreen(dao: NotesDao) {
    // Sai ý tưởng: tạo Pager mới trong thân composable.
    // val flow = Pager(PagingConfig(20)) {
    //     dao.pagingSource("user-a")
    // }.flow
}
```

Recomposition không phải tín hiệu yêu cầu khởi tạo data pipeline mới. Đưa `Pager` vào repository hoặc một nơi lifecycle-aware, rồi để ViewModel cung cấp một `Flow<PagingData>` ổn định.

### 7.2. Chọn dữ liệu theo người dùng hiện tại

Tham số `ownerId` nên đến từ trạng thái tài khoản/phiên hoạt động qua use case/repository. Nếu người dùng đổi tài khoản, ViewModel phải dùng đúng Flow của owner mới, tránh trình bày lại danh sách tài khoản cũ.

**Lọc theo owner trong SQL không thay thế bảo mật server**. Với dữ liệu đồng bộ, backend phải xác minh quyền đọc/ghi và không chấp nhận id bất kỳ chỉ vì client gửi đúng chuỗi.

## 8. ViewModel và `cachedIn(viewModelScope)`

ViewModel expose `Flow<PagingData<NoteListItem>>`:

```kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import androidx.paging.PagingData
import androidx.paging.cachedIn
import kotlinx.coroutines.flow.Flow

class NotesViewModel(
    repository: NotesRepository,
    ownerId: String
) : ViewModel() {
    val notes: Flow<PagingData<NoteListItem>> =
        repository.pageNotes(ownerId)
            .cachedIn(viewModelScope)
}
```

`cachedIn(viewModelScope)` chia sẻ/cached các thế hệ `PagingData` trong scope ViewModel, giúp tránh reload không cần thiết khi có collector mới như sau recreation. Nó **không thay thế Room**, không phải cơ chế lưu bền vững qua process death và không tự sửa lỗi mạng.

### 8.1. Vì sao không chuyển thẳng sang `StateFlow<List<Note>>`?

`PagingData` mang thông tin để truy xuất các trang khi cần, load state, invalidation và prefetch. Nếu ép toàn bộ thành `List` rồi gọi `stateIn` ở màn hình, bạn có thể đánh mất lợi ích paging và làm UI load hết dữ liệu không cần thiết.

Việc tách:

```text
Room PagingSource
      │
      ▼
Pager.flow: Flow<PagingData<NoteEntity>>
      │
      ▼
Repository.map: Flow<PagingData<NoteListItem>>
      │
      ▼
ViewModel.cachedIn(viewModelScope)
      │
      ▼
Compose.collectAsLazyPagingItems()
      │
      ▼
LazyColumn + LoadState
```

là luồng cơ bản của bài.

### 8.2. Khi có bộ lọc nhiều giá trị

Ví dụ sau này ViewModel có `sortMode` và `ownerId` đổi theo người dùng. Bạn có thể dùng `combine`/`flatMapLatest` ở tầng ViewModel hoặc repository để tạo Flow Paging mới cho lựa chọn đang hoạt động.

Cần đảm bảo `cachedIn` được áp dụng ở vị trí thích hợp sau các phép biến đổi tạo thế hệ mới và có test đổi filter. Không để item đã tải của bộ lọc cũ bị gán nhầm như dữ liệu đúng của bộ lọc mới.

## 9. Trong Compose, lấy `LazyPagingItems`

Route nhận ViewModel:

```kotlin
import androidx.compose.runtime.Composable
import androidx.paging.compose.collectAsLazyPagingItems

@Composable
fun NotesRoute(
    viewModel: NotesViewModel,
    onOpenNote: (String) -> Unit
) {
    val notes = viewModel.notes.collectAsLazyPagingItems()

    NotesPagingScreen(
        notes = notes,
        onOpenNote = onOpenNote
    )
}
```

`NotesPagingScreen` là composable trình bày sẽ được triển khai ở mục 13. Nó nhận `LazyPagingItems<NoteListItem>`, chứ không nhận `List<NoteListItem>`.

### 9.1. `itemCount`, `get(index)`, `peek(index)`

| API | Ý nghĩa |
| --- | --- |
| `itemCount` | Số vị trí hiện được presenter quản lý; có thể gồm placeholders khi bật. |
| `notes[index]` | Truy cập item tại vị trí và **thông báo Paging về lần truy cập**, có thể kích hoạt prefetch. |
| `notes.peek(index)` | Đọc item hiện có **không** báo lần truy cập để trigger load mới. |
| `itemSnapshotList` | Snapshot bất biến của dữ liệu đã được presenter lưu, có thể chứa placeholders. |
| `loadState` | `CombinedLoadStates` của dữ liệu đang trình bày. |
| `retry()` | Thử lại những request tải thất bại trong thế hệ hiện tại. |
| `refresh()` | Tạo yêu cầu làm mới dữ liệu; thế hệ mới và có thể gọi mediator refresh. |

Dùng `notes[index]` khi render danh sách là mẫu phổ biến để Paging biết người dùng đã cuộn gần rìa dữ liệu và cần prefetch.

**Đừng dùng `peek(index)` thay cho `get(index)` trong mọi item chỉ vì muốn tránh request.** `peek` hữu ích cho trường hợp quan sát dữ liệu đã tải mà không muốn ảnh hưởng prefetch, chẳng hạn xác định một metadata phụ. Đổi toàn bộ list sang `peek` có thể làm việc tải thêm không diễn ra theo nhu cầu hiển thị.

## 10. Tạo các UI nhỏ: trạng thái và nút Thử lại

Đầu tiên tách composable hiển thị trạng thái chung khỏi logic Paging để dễ test.

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun InitialLoadPanel(
    message: String,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        CircularProgressIndicator()
        Text(message)
    }
}

@Composable
fun RetryPanel(
    message: String,
    buttonText: String,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    Column(
        modifier = modifier.padding(24.dp),
        verticalArrangement = Arrangement.spacedBy(12.dp),
        horizontalAlignment = Alignment.CenterHorizontally
    ) {
        Text(
            text = message,
            color = MaterialTheme.colorScheme.error
        )
        Button(onClick = onRetry) {
            Text(buttonText)
        }
    }
}
```

Điểm thiết kế:

- Mỗi trạng thái có **mô tả bằng chữ**, không chỉ icon/spinner.
- Nút thử lại có nhãn và callback rõ ràng.
- Composable này **không** gọi Retrofit hay Room; nó chỉ phát sự kiện.
- Không hiển thị `Throwable.message` nguyên văn; thông điệp server có thể là chuỗi kỹ thuật hoặc chứa dữ liệu nhạy cảm.
- Hình thức có thể được thay bằng các component từ design system của app, nhưng logic vẫn giữ.

### 10.1. Mô tả lỗi an toàn cho UI

Trong app có Retrofit, một mapper lỗi UI có thể diễn giải lỗi mà không làm lộ endpoint/token:

```kotlin
import java.io.IOException
import retrofit2.HttpException

fun messageForLoadFailure(error: Throwable): String =
    when (error) {
        is IOException ->
            "Không thể kết nối. Kiểm tra mạng rồi thử lại."

        is HttpException -> when (error.code()) {
            401 -> "Phiên đăng nhập đã hết hiệu lực."
            403 -> "Bạn không có quyền xem dữ liệu này."
            429 -> "Yêu cầu quá nhiều. Hãy thử lại sau."
            else -> "Máy chủ chưa thể xử lý yêu cầu."
        }

        else -> "Có lỗi khi tải dữ liệu. Hãy thử lại."
    }
```

Đây là mẫu dành cho bài học. Với app đa ngôn ngữ, hãy ánh xạ lỗi thành **error code/resource** rồi dùng `stringResource` trong Compose. Một số lỗi database/cancel có kiểu ngoại lệ khác; cancellation phải được lan truyền đúng từ `PagingSource`/repository, không chuyển thành `LoadResult.Error` một cách mù quáng.

## 11. Footer tải thêm: không che phần dữ liệu đã có

Tách footer để có thể test độc lập:

```kotlin
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.material3.Button
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.paging.LoadState

@Composable
fun AppendLoadFooter(
    state: LoadState,
    onRetry: () -> Unit,
    modifier: Modifier = Modifier
) {
    when (state) {
        is LoadState.Loading -> {
            Row(
                modifier = modifier
                    .fillMaxWidth()
                    .padding(16.dp),
                horizontalArrangement = Arrangement.Center,
                verticalAlignment = Alignment.CenterVertically
            ) {
                CircularProgressIndicator()
                Text(
                    text = "Đang tải thêm...",
                    modifier = Modifier.padding(start = 12.dp)
                )
            }
        }

        is LoadState.Error -> {
            RetryPanel(
                message = "Không tải được trang tiếp theo.",
                buttonText = "Thử tải thêm",
                onRetry = onRetry,
                modifier = modifier.fillMaxWidth()
            )
        }

        is LoadState.NotLoading -> {
            if (state.endOfPaginationReached) {
                Text(
                    text = "Đã xem hết ghi chú.",
                    modifier = modifier
                        .fillMaxWidth()
                        .padding(16.dp)
                )
            }
        }
    }
}
```

**Đặt composable này trong `item { ... }` ở cuối `LazyColumn`**, không phủ lên toàn màn hình:

```kotlin
LazyColumn {
    items(count = notes.itemCount) { index ->
        val note = notes[index]
        if (note != null) {
            Text(note.title)
        }
    }

    item(key = "paging-append-footer") {
        AppendLoadFooter(
            state = notes.loadState.append,
            onRetry = notes::retry
        )
    }
}
```

Đây là ví dụ tối thiểu để nhìn vị trí footer. Mục 13 bổ sung trạng thái tải đầu, refresh, empty, stable key và việc **chỉ hiển thị footer khi có dữ liệu**.

### 11.1. Vì sao `onRetry = notes::retry`?

Khi APPEND lỗi, `retry()` yêu cầu Paging thử lại **các lần load đang lỗi trong cùng thế hệ**. Nó không cần tạo lại `PagingSource` hay xóa những ghi chú đã tải.

Không viết:

```kotlin
// Không phù hợp cho nút thử tải thêm trong bài:
onRetry = { notes.refresh() }
```

`refresh()` làm mới cả danh sách/thế hệ Paging, không phải cùng thao tác với thử lại một trang lỗi. Có những sản phẩm muốn nút “Làm mới tất cả” sau khi lỗi, nhưng phải gọi đúng tên hành động và hiểu tác động của nó.

### 11.2. Hết dữ liệu không phải lỗi

Khi `LoadState.NotLoading(endOfPaginationReached=true)` ở hướng APPEND, việc không có trang tiếp theo **là kết quả bình thường**. Không hiển thị “Thử lại” và không phát một request mới chỉ vì người dùng cuộn tới cuối.

Nếu footer “Đã xem hết ghi chú” chiếm nhiều màn hình trên app có ít dữ liệu, sản phẩm có thể chọn **không hiển thị thông điệp kết thúc**. Việc đó là quyết định UX, không phải thay đổi logic Paging.

## 12. Loading đầu và empty state: hai tình huống khác nhau

`LoadState.refresh` là nơi đầu tiên cần quan sát:

```kotlin
val state = notes.loadState.refresh

when (state) {
    is LoadState.Loading -> {
        // Nếu chưa có item: spinner cho lần tải đầu.
        // Nếu đã có item: giữ danh sách, hiển thị tiến trình nhẹ.
    }

    is LoadState.Error -> {
        // Nếu chưa có item: màn hình lỗi.
        // Nếu đã có item: giữ danh sách + banner lỗi.
    }

    is LoadState.NotLoading -> {
        // Nếu chưa có item và đã tải xong: empty state.
        // Nếu có item: danh sách bình thường.
    }
}
```

### 12.1. Không nhầm “đang tải” với “không có dữ liệu”

Một lần mở màn hình với mạng chậm có thể mất một khoảng để lấy trang đầu. Nếu hiện ngay chữ “Chưa có ghi chú”, người dùng có thể nghĩ dữ liệu đã bị mất. Hãy hiển thị:

> “Đang tải ghi chú…”

và một progress indicator. **Không cần đếm phần trăm** khi Paging không có dữ liệu cho biết tổng byte hoặc tiến độ chính xác.

### 12.2. Không nhầm “lỗi tải đầu” với “danh sách trống”

Nếu lần đầu gọi remote thất bại và không có cache, hãy hiển thị:

> “Chưa thể tải ghi chú. Kiểm tra kết nối và thử lại.”

cùng nút **Thử lại**. Không hiển thị một danh sách trống như thể server xác nhận người dùng có `0` ghi chú.

### 12.3. Điều kiện empty khi không bật placeholders

```kotlin
val isEmpty =
    notes.loadState.refresh is LoadState.NotLoading &&
        notes.loadState.source.refresh is LoadState.NotLoading &&
        notes.itemCount == 0
```

Trong ví dụ không có placeholder, điều này là cơ sở để kết luận **dữ liệu trình bày hiện trống sau khi quá trình refresh đã ổn định**. Với `RemoteMediator`, cần xem thêm lỗi/trạng thái remote và cached rows; có trường hợp Room trống nhưng mạng đang đồng bộ. Không bật màn hình empty cuối cùng quá sớm khi remote còn Loading.

### 12.4. Có dữ liệu cũ trong lúc refresh

Nếu itemCount > 0, việc refresh đang tải không nên che nội dung bằng một spinner toàn màn hình. Hãy dùng chỉ báo nhỏ, có thể ở đầu danh sách, và giữ thao tác xem ghi chú.

**Lưu ý kỹ thuật:** một thế hệ `PagingData` mới có thể thay đổi snapshot đã trình bày. UI không tự bảo đảm giữ mọi item cũ khi nguồn dữ liệu đã invalidated; lựa chọn “giữ danh sách” ở đây nghĩa là **không cố ý che những item còn hiện có bằng UI lỗi/loading toàn trang**.

## 13. Mẫu Compose đầy đủ: ba trạng thái và Thử lại

Đoạn sau là điểm ghép các thành phần. Giả định `NoteListItem` và `NotesViewModel` đã được khai báo ở mục 7–8, `PagingConfig.enablePlaceholders=false`, và các hàm UI hỗ trợ ở mục 10–11 đã tồn tại.

```kotlin
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.fillMaxSize
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.lazy.LazyColumn
import androidx.compose.material3.Button
import androidx.compose.material3.LinearProgressIndicator
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp
import androidx.paging.LoadState
import androidx.paging.compose.LazyPagingItems
import androidx.paging.compose.itemContentType
import androidx.paging.compose.itemKey

@Composable
fun NotesPagingScreen(
    notes: LazyPagingItems<NoteListItem>,
    onOpenNote: (String) -> Unit,
    modifier: Modifier = Modifier
) {
    val states = notes.loadState
    val refresh = states.refresh
    val append = states.append
    val count = notes.itemCount

    val firstLoading =
        count == 0 && refresh is LoadState.Loading
    val firstError =
        count == 0 && refresh is LoadState.Error

    val isEmpty =
        count == 0 &&
            refresh is LoadState.NotLoading &&
            states.source.refresh is LoadState.NotLoading

    when {
        firstLoading -> {
            InitialLoadPanel(
                message = "Đang tải ghi chú...",
                modifier = modifier.fillMaxSize()
            )
        }

        firstError -> {
            RetryPanel(
                message = "Chưa thể tải danh sách ghi chú.",
                buttonText = "Thử lại",
                onRetry = notes::retry,
                modifier = modifier.fillMaxSize()
            )
        }

        isEmpty -> {
            Column(
                modifier = modifier
                    .fillMaxSize()
                    .padding(24.dp),
                verticalArrangement = Arrangement.spacedBy(12.dp)
            ) {
                Text(
                    text = "Chưa có ghi chú.",
                    style = MaterialTheme.typography.titleMedium
                )
                Text(
                    "Tạo ghi chú mới hoặc làm mới danh sách."
                )
                Button(onClick = notes::refresh) {
                    Text("Làm mới")
                }
            }
        }

        else -> {
            Column(modifier = modifier.fillMaxSize()) {

                // Refresh khi vẫn đang có dữ liệu:
                // tiếp tục cho người dùng xem danh sách.
                if (count > 0 &&
                    refresh is LoadState.Loading
                ) {
                    LinearProgressIndicator(
                        modifier = Modifier.fillMaxWidth()
                    )
                    Text(
                        "Đang cập nhật danh sách...",
                        modifier = Modifier.padding(8.dp)
                    )
                }

                if (count > 0 &&
                    refresh is LoadState.Error
                ) {
                    RetryPanel(
                        message =
                            "Chưa thể cập nhật. Dữ liệu đã tải vẫn có thể xem.",
                        buttonText = "Thử lại",
                        onRetry = notes::retry,
                        modifier = Modifier.fillMaxWidth()
                    )
                }

                LazyColumn(
                    modifier = Modifier.weight(1f)
                ) {
                    items(
                        count = count,
                        key = notes.itemKey { it.id },
                        contentType = notes.itemContentType {
                            "note"
                        }
                    ) { index ->
                        val note = notes[index]

                        if (note == null) {
                            Text(
                                text = "Đang chuẩn bị ghi chú...",
                                modifier = Modifier.padding(16.dp)
                            )
                        } else {
                            NoteListRow(
                                note = note,
                                onOpen = {
                                    onOpenNote(note.id)
                                }
                            )
                        }
                    }

                    if (count > 0 &&
                        (append is LoadState.Loading ||
                         append is LoadState.Error ||
                         append is LoadState.NotLoading &&
                             append.endOfPaginationReached)
                    ) {
                        item(key = "paging-append-footer") {
                            AppendLoadFooter(
                                state = append,
                                onRetry = notes::retry
                            )
                        }
                    }
                }
            }
        }
    }
}

@Composable
private fun NoteListRow(
    note: NoteListItem,
    onOpen: () -> Unit
) {
    Button(
        onClick = onOpen,
        modifier = Modifier
            .fillMaxWidth()
            .padding(horizontal = 12.dp, vertical = 4.dp)
    ) {
        Text(text = note.title)
    }
}
```

### 13.1. Giải thích điều kiện quan trọng

**`firstLoading`** chỉ true khi **không có item** và REFRESH đang Loading.

**`firstError`** chỉ true khi chưa có item và REFRESH Error; nếu đã có dữ liệu, nhánh `else` giữ danh sách kèm thông báo lỗi.

**`isEmpty`** đợi REFRESH tổng hợp và nguồn `source.refresh` đã `NotLoading`. Không kết luận empty trong lúc tải đầu.

**`AppendLoadFooter`** chỉ xuất hiện khi `count > 0` và có tín hiệu hữu ích: đang tải thêm, lỗi hoặc đã hết trang. Nó không thay thế item trong danh sách.

**`notes[index]`** được gọi trong từng item để Paging nhận biết vị trí người dùng đang truy cập và kích hoạt prefetch theo cấu hình.

**`itemKey { it.id }`** sử dụng id ổn định, giúp Compose theo dõi item khi cập nhật/sắp xếp. `itemContentType { "note" }` giúp danh sách biết các item ghi chú có kiểu nội dung giống nhau.

### 13.2. Đây là mẫu nền, không phải mọi policy sản phẩm

Những phần cần hoàn thiện trong ứng dụng thật:

- Tất cả chuỗi đưa vào `stringResource` để hỗ trợ dịch.
- Dùng design system (M3 `ListItem`/Card, trạng thái loading/error có semantics) thay Button cho từng dòng.
- Trường hợp placeholder khi `enablePlaceholders = true` nên có skeleton tương ứng.
- Nếu `RemoteMediator` đang đồng bộ và Room trống, xác minh thời điểm quyết định empty/error bằng `states.source` và `states.mediator`.
- Đặt thông báo lỗi phù hợp với HTTP 401/403, offline, rate limit hoặc lỗi database, không in stack trace.
- Thực hiện kiểm thử giao diện cho loading/error/append theo những nguồn test có trạng thái kiểm soát.
- Có chính sách xử lý **nhiều lỗi đồng thời** như REFRESH Error và APPEND Error trên các nguồn khác nhau; không hiển thị hai nút retry cạnh tranh thiếu rõ ràng.

### 13.3. Một lưu ý về `Modifier.weight`

Trong đoạn `LazyColumn(modifier = Modifier.weight(1f))`, `weight` là member extension thuộc `ColumnScope`. Nó khả dụng vì `LazyColumn` nằm trực tiếp bên trong block `Column { ... }`, **không cần** và **không nên** thêm import `androidx.compose.foundation.layout.weight` (có thể trỏ nhầm tới thành phần nội bộ). Không gọi `Modifier.weight` trong một hàm nằm ngoài Row/Column scope phù hợp.

## 14. `retry()` khác `refresh()` như thế nào?

Đây là điểm cốt lõi khi xây nút **Thử lại**.

| API | Ý nghĩa | Dùng cho |
| --- | --- | --- |
| `lazyPagingItems.retry()` | Thử lại các load thất bại trong thế hệ Paging hiện tại, **không làm invalidation PagingSource chỉ vì retry**. | Nút thử lại sau REFRESH/APPEND lỗi. |
| `lazyPagingItems.refresh()` | Yêu cầu một thế hệ dữ liệu mới; có thể gọi `RemoteMediator.load(REFRESH)`. | Người dùng chọn Làm mới, kéo để refresh, chính sách cập nhật thủ công. |
| `PagingSource.invalidate()` | Thông báo nguồn dữ liệu đã thay đổi cần thế hệ mới. | Thường do Room/data layer, không do composable tự gọi mỗi frame. |
| Tạo mới `Pager` trong composable | Thay toàn bộ data pipeline. | **Không** phải cơ chế retry đúng. |

### 14.1. Retry tải đầu

```text
Mở màn hình
  → REFRESH Loading, 0 item
  → REFRESH Error, 0 item
  → Nút "Thử lại"
  → lazyPagingItems.retry()
  → REFRESH Loading
  → REFRESH NotLoading, có trang đầu
```

### 14.2. Retry tải thêm

```text
Trang 1 đã hiện 3 ghi chú
  → APPEND Loading
  → APPEND Error
  → Footer "Không tải được trang tiếp theo"
  → Nút "Thử tải thêm"
  → lazyPagingItems.retry()
  → APPEND Loading
  → APPEND NotLoading, thêm trang 2
```

**Không xóa trang 1 khi APPEND thất bại**. Việc giữ các item hiện có là lợi ích lớn của việc gắn lỗi theo từng load type.

### 14.3. Refresh chủ động

Người dùng bấm nút “Làm mới” trên danh sách:

```kotlin
Button(
    onClick = notes::refresh
) {
    Text("Làm mới danh sách")
}
```

Với `RemoteMediator`, việc này có thể yêu cầu kiểm tra server và cập nhật Room. Trạng thái refresh có thể Loading ngay cả khi các note đang hiển thị vẫn là từ local cache. Đó là lý do thiết kế nên dùng progress nhỏ và tránh màn hình trắng không cần thiết.

### 14.4. Không tự retry từ thân composable

Sai:

```kotlin
@Composable
fun BadRetry(notes: LazyPagingItems<NoteListItem>) {
    if (notes.loadState.append is LoadState.Error) {
        notes.retry() // Sai: side effect trong render.
    }
}
```

Khi loadState đổi/recompose, đoạn này có thể tiếp tục retry vô hạn, làm tăng traffic và bỏ qua quyết định người dùng.

**Đúng:** chỉ gọi `retry()` từ callback người dùng, hoặc từ một cơ chế retry giới hạn/backoff được thiết kế ở data layer, không phải trong thân render.

### 14.5. Retry không tự giải quyết lỗi quyền truy cập

Nếu nguồn trả HTTP 401/403 do đăng nhập hết hạn hoặc không có quyền, bấm retry nhiều lần thường vẫn thất bại. Ứng dụng cần phân loại lỗi:

- Mất mạng tạm thời → Thử lại có ích.
- 429/rate limit → tuân thủ `Retry-After`/backoff.
- 401 → có thể cần đăng nhập lại hoặc refresh token hợp lệ.
- 403 → cần thông báo quyền, không lặp request mãi.
- JSON/data malformed → cần sửa contract/client; retry chưa chắc hiệu quả.

**Nút Thử lại là một hành động phù hợp khi lỗi có thể phục hồi**, không phải lời hứa rằng lần bấm sau chắc chắn thành công.


## 15. Kết thúc phân trang: khi nào không còn trang tiếp theo?

Với danh sách ghi chú mới sửa trước, phía APPEND có thể dừng khi:

```kotlin
val append = notes.loadState.append

val noMoreItems = append is LoadState.NotLoading &&
    append.endOfPaginationReached
```

**Quan trọng:**

- `endOfPaginationReached` chỉ có ý nghĩa **trên `LoadState.NotLoading`**.
- Với `REFRESH`, cờ này không phải phép thử “đã xem hết danh sách”.
- Khi `APPEND = NotLoading(endOfPaginationReached=false)`, không có tải đang chạy, nhưng vẫn có khả năng tải thêm nếu người dùng cuộn đủ gần cuối.
- Khi `APPEND = Error`, đó **không phải đã hết trang**. Phải giữ hành động `retry()`.

### 15.1. Dòng thời gian trên dữ liệu 8 ghi chú

Giả định mỗi trang test tải đúng 3 item, chưa bật placeholder:

| Thời điểm | Item đã tải | `APPEND` | Footer |
| --- | ---: | --- | --- |
| Trang 1 sẵn sàng | 3 | `NotLoading(false)` | Không cần hiển thị. |
| Đang lấy trang 2 | 3 | `Loading` | “Đang tải thêm…” |
| Trang 2 gặp lỗi | 3 | `Error` | “Không tải được trang tiếp theo” + Thử lại. |
| Thử lại thành công | 6 | `NotLoading(false)` | Ẩn footer lỗi. |
| Đang lấy trang 3 | 6 | `Loading` | “Đang tải thêm…” |
| Trang 3 thành công | 8 | `NotLoading(true)` | Có thể ghi “Đã xem hết ghi chú”. |

**Giới hạn ví dụ:** Paging có `prefetchDistance`, kích thước tải đầu và cơ chế drop/page khác nhau. Ngoài test có cấu hình và nguồn kiểm soát, bạn không nên khẳng định cứ cuộn tới item thứ ba thì luôn có đúng một request trang 2.

### 15.2. Tại sao không kiểm tra `itemCount < pageSize`?

Cách suy luận sai:

```kotlin
val isEnd = notes.itemCount < 20
```

Lần đầu dữ liệu chỉ có 5 item không nhất thiết luôn chứng minh đã hết trang; có thể server giới hạn ít hơn, một trang được lọc khác hoặc bộ dữ liệu còn đang tải. PagingSource/RemoteMediator mới là nơi trả khóa trang tiếp và thông báo `endOfPaginationReached` phù hợp.

Đừng tự tính trạng thái kết thúc dựa trên số item đã hiển thị, trừ khi bạn đang tự triển khai thuật toán phân trang có contract riêng. Với Paging 3, hãy dùng tín hiệu `LoadState`.

### 15.3. Không cần làm nút “Tải thêm” mặc định

Trong mô hình `LazyPagingItems`, việc truy cập item gần cuối qua `notes[index]` và `prefetchDistance` thường đủ để Paging tự tải thêm. Bạn không phải gắn:

```kotlin
// Anti-pattern: gọi append/retry mỗi khi footer recompose.
LaunchedEffect(notes.itemCount) {
    while (true) {
        // Không viết vòng lặp vô hạn gọi tải trang.
    }
}
```

Một sản phẩm có UX “Bấm để tải thêm” có thể thiết kế cơ chế riêng và dùng API Paging hỗ trợ phiên bản đang dùng. Nhưng trong bài này, footer dùng để **báo Loading/Error/End**, không phải tự thay đổi nguồn tải.

## 16. Placeholder, vị trí null và key của item

Paging 3 có tùy chọn:

```kotlin
PagingConfig(
    pageSize = 20,
    enablePlaceholders = true
)
```

Khi placeholders bật và nguồn biết được số phần tử chưa tải, presenter có thể có các **vị trí trống** để giữ kích thước cuộn, trong khi dữ liệu thật chỉ có ở những vị trí đã tải.

### 16.1. `itemCount` có thể lớn hơn số item thật

Ví dụ giả định:

```text
itemCount = 100
loaded non-null items = 20
placeholders = 80 vị trí
```

Do đó:

```kotlin
if (notes.itemCount > 0) {
    // Không đủ để kết luận đã có 1 Note thật.
}
```

Để biết snapshot hiện có bao nhiêu phần tử không null:

```kotlin
val actualLoadedItems =
    notes.itemSnapshotList.items.size
```

`itemSnapshotList.items` là các item thực đã được trình bày trong snapshot, không bao gồm vị trí placeholder null. Nhưng khi cần xử lý loading UI đặc biệt, vẫn phải xét `LoadState` và chính sách `RemoteMediator`.

### 16.2. Render một placeholder an toàn

Trong `LazyColumn`:

```kotlin
items(
    count = notes.itemCount,
    key = notes.itemKey { it.id },
    contentType = notes.itemContentType { "note" }
) { index ->
    val note = notes[index]

    if (note == null) {
        Text(
            text = "Đang chuẩn bị ghi chú...",
            modifier = Modifier.padding(16.dp)
        )
    } else {
        NoteListRow(
            note = note,
            onOpen = { onOpenNote(note.id) }
        )
    }
}
```

Trong đoạn này, `notes` là `LazyPagingItems<NoteListItem>` và `NoteListRow` đã có ở mục 13. `itemKey` của Paging có thể tạo khóa placeholder phù hợp cho vị trí chưa có item; với item đã tải, ID cần **duy nhất và ổn định**.

**Không gọi `note!!.title`** chỉ vì `itemCount > 0`. Khi placeholders bật, phần tử tại vị trí đó có thể null một cách hợp lệ.

### 16.3. Khi nào nên tắt placeholders?

Đối với app ghi chú cơ bản, `enablePlaceholders=false` thường giúp logic loading/empty dễ hiểu hơn, nhất là khi tổng số ghi chú chưa biết hoặc backend không có totalCount phù hợp. Nhưng với danh sách lớn, jumping/placeholder UX có thể hữu ích.

Quyết định theo dữ liệu và trải nghiệm, không bật/tắt chỉ để né một lỗi null. Khi đổi cấu hình placeholders, **kiểm thử lại màn hình tải đầu, trạng thái trống và item keys**.

## 17. RemoteMediator và offline-first: khi có hai nguồn trạng thái

Trong ứng dụng chỉ đọc Room, `PagingSource` là nguồn trang; `loadState.source` gần như đủ để hiểu UI.

Nhưng nếu app đồng bộ ghi chú bằng **Retrofit + Room**, có thể dùng `RemoteMediator`:

```mermaid
flowchart TD
    UI["Compose LazyPagingItems"] --> P["Pager"]
    P --> PS["Room PagingSource"]
    PS --> DB[("Room: notes")]
    P --> RM["RemoteMediator"]
    RM --> API["Retrofit / OkHttp"]
    API --> RM
    RM -->|"DB transaction + remote keys"| DB
    DB -->|"invalidation"| PS
    UI --> S["CombinedLoadStates"]
    S --> L["source: Room loading"]
    S --> M["mediator: network loading"]
```

**Room là nguồn sự thật cục bộ**: dữ liệu hiển thị đến từ PagingSource của Room; RemoteMediator tải thêm từ server rồi ghi/merge vào Room, không trực tiếp “đưa response JSON vào LazyColumn” như một danh sách thứ hai.

### 17.1. Cấu trúc Pager dùng RemoteMediator

```kotlin
val pager = Pager(
    config = PagingConfig(
        pageSize = 20,
        enablePlaceholders = false
    ),
    remoteMediator = notesRemoteMediator,
    pagingSourceFactory = {
        notesDao.pagingSource(ownerId)
    }
)

val pagedNotes = pager.flow
```

`notesRemoteMediator` là **đối tượng RemoteMediator do ứng dụng triển khai**, có trách nhiệm load key từ remote, xử lý lỗi và ghi Room. Đoạn này chỉ minh họa vị trí kết nối, **không phải implementation đầy đủ của RemoteMediator/RemoteKeys**.

### 17.2. Vì sao có `source` và `mediator`?

`CombinedLoadStates` có:

```kotlin
val combined = notes.loadState

val sourceRefresh = combined.source.refresh
val sourceAppend = combined.source.append

val mediatorRefresh = combined.mediator?.refresh
val mediatorAppend = combined.mediator?.append
```

Nếu có `RemoteMediator`:

- `source.refresh` cho biết trạng thái đọc dữ liệu đang trình bày từ Room.
- `mediator.refresh` cho biết trạng thái remote refresh đang tải/không tải/lỗi.
- `combined.refresh` là trạng thái tiện lợi tổng hợp; nó thường ưu tiên trạng thái mediator khi tồn tại, đồng thời có quy tắc chờ các nguồn theo tiến trình tải.

**Không suy ra “không có dữ liệu local” chỉ vì `combined.refresh is Loading`.** Có thể Room đã có 50 ghi chú nhưng mạng đang lấy bản cập nhật.

### 17.3. Ví dụ hiển thị cache khi mạng lỗi

Giả sử Room đã có 30 ghi chú từ hôm qua. Thiết bị vừa vào máy bay; `RemoteMediator.load(REFRESH)` trả lỗi kết nối.

```text
Room source:    NotLoading, 30 item có sẵn
Mediator:       Error(IOException)
Combined:       Có thể biểu diễn Error cho refresh
UI mong muốn:   Vẫn xem 30 item + banner "Không thể đồng bộ"
Hành động:      Thử lại khi có mạng
```

Đoạn code xem riêng trạng thái:

```kotlin
val states = notes.loadState

val hasLocalContent =
    notes.itemSnapshotList.items.isNotEmpty()

val localReady =
    states.source.refresh is LoadState.NotLoading

val syncing =
    states.mediator?.refresh is LoadState.Loading

val remoteError =
    states.mediator?.refresh as? LoadState.Error

if (localReady && hasLocalContent) {
    // Giữ dữ liệu local trong LazyColumn.
    // Nếu syncing: hiển thị tiến trình nhỏ.
    // Nếu remoteError != null: thông báo lỗi không chặn.
}
```

**Lưu ý:** Đây là phần logic để đọc trong một composable có `LazyPagingItems`, không thay thế `NotesPagingScreen` ở mục 13. Để có UX offline-first chính xác hơn, điều chỉnh chính sách ở màn hình dựa trên `source` và `mediator` cụ thể thay vì chỉ `combined.refresh`.

### 17.4. Khi local trống nhưng network vẫn đang tải

```text
Room:        0 note
Mediator:    Loading
UI:          “Đang tải ghi chú...”
```

Nếu vội thấy `Room source.refresh = NotLoading` và 0 rows rồi hiển thị “Chưa có ghi chú”, người dùng có thể nhìn thấy **empty state sai** trước khi mạng hoàn thành.

Hãy quyết định empty sau khi **những nguồn cần thiết đã ổn định**. Với mạng lỗi và không có cache, hiển thị lỗi có hành động retry; không biến thất bại thành danh sách không có ghi chú.

### 17.5. Khi local đã có dữ liệu và mediator đang tải thêm

`mediator.append` có thể là `Loading` trong khi các item hiện có vẫn đọc từ Room. Dùng footer Loading, không xóa kết quả local. Khi RemoteMediator ghi transaction vào Room, PagingSource được invalidated và cập nhật trang được trình bày.

Việc `combined.append` kết hợp trạng thái hai phía có những quy tắc chờ để đảm bảo tải remote có thể được phản ánh vào UI trước khi báo xong. Nếu cần quan sát riêng một vấn đề, dùng `source.append` và `mediator.append`, tránh suy diễn từ một boolean tổng hợp.

### 17.6. Một lỗi nguy hiểm: xóa Room mỗi lần refresh

Một mẫu thiếu chính sách:

```kotlin
// KHÔNG áp dụng máy móc trong app offline-first:
database.withTransaction {
    dao.deleteAllNotes()
    dao.insertAll(remotePage)
}
```

Nếu bảng chứa bản nháp chưa đồng bộ, thao tác này có thể xóa dữ liệu cục bộ khi lấy trang đầu. `RemoteMediator` cần có chính sách thay thế/merge, remote keys, phân vùng tài khoản và bảo vệ pendingSync.

**Paging không tự thực hiện giải quyết xung đột đồng bộ.** WorkManager cũng không làm điều đó chỉ vì request được lên lịch bền vững.

## 18. Lỗi tải đầu, lỗi tải thêm và lỗi đồng bộ: thông điệp phải khác

Một bảng UX đề xuất:

| Lỗi | Dữ liệu vẫn hiển thị? | Thông điệp mẫu | Nút |
| --- | --- | --- | --- |
| REFRESH Error, chưa có item | Không. | “Chưa thể tải ghi chú.” | **Thử lại**. |
| REFRESH Error, đã có item | Có. | “Không thể cập nhật. Dữ liệu đang có vẫn xem được.” | **Thử lại**. |
| APPEND Error, đã có item | Có. | “Không tải được trang tiếp theo.” | **Thử tải thêm**. |
| RemoteMediator Error, Room có cache | Có. | “Đang ngoại tuyến. Hiển thị ghi chú đã lưu.” | **Thử đồng bộ lại** theo policy. |
| HTTP 401 | Dữ liệu cục bộ có thể còn, tùy bảo mật. | “Bạn cần đăng nhập để tải ghi chú.” | **Đăng nhập**. |
| Không có ghi chú sau load thành công | Không. | “Chưa có ghi chú.” | **Tạo ghi chú** hoặc **Làm mới**. |

### 18.1. Không hiển thị nguyên exception cho người dùng

`LoadState.Error.error` là `Throwable`. Nó có thể chứa:

- URL/endpoint nội bộ.
- Chi tiết SQLite/schema hoặc stack trace.
- Lỗi parse JSON với tên field kỹ thuật.
- Nội dung server không được kiểm soát.

UI nên dùng thông báo an toàn và bản địa hóa. Logger/debug tooling xử lý riêng với hạn chế dữ liệu nhạy cảm.

### 18.2. Lỗi tải thêm không phải tín hiệu xoá danh sách

Một hành vi gây khó chịu:

```text
Đã tải 60 ghi chú
     → Cuộn xuống cuối
     → APPEND lỗi
     → UI thay toàn bộ danh sách bằng "Lỗi!"
```

Người dùng đang đọc ghi chú có thể mất ngữ cảnh cuộn. Dùng footer Error để giữ nguyên item đã tải và cho thử lại tại chỗ.

### 18.3. Khi có nhiều lỗi cùng lúc

Nếu cả `source.append` và `mediator.refresh` có lỗi do những request khác nhau, không tự động tạo nhiều banner chồng lên nhau. Đặt mức ưu tiên rõ:

1. Nếu **không có nội dung**, lỗi ngăn không cho xem dữ liệu là ưu tiên.
2. Nếu **đã có nội dung**, ưu tiên giữ dữ liệu, hiển thị lỗi đồng bộ trong banner, lỗi tải thêm ở footer nếu có.
3. Nếu lỗi 401/403 cần thao tác khác retry, chuyển sang hành động phù hợp.
4. Nếu cả hai lỗi có cùng nguyên nhân, tránh nhân đôi thông điệp và nút không rõ ý nghĩa.

**Một nút `retry()` có thể thử lại nhiều load thất bại trong cùng thế hệ**, nên đừng khẳng định nó chỉ gửi lại duy nhất HTTP request trang 2.

## 19. Truy cập và trải nghiệm người dùng

### 19.1. Loading phải có nhãn

`CircularProgressIndicator` có semantics của progress, nhưng khi trải nghiệm phụ thuộc trạng thái tải cần **mô tả rõ bằng chữ**:

- “Đang tải ghi chú…”
- “Đang tải thêm…”
- “Đang cập nhật danh sách…”

Không sử dụng spinner không nhãn cho mọi tình huống nếu người dùng công nghệ hỗ trợ không biết đang tải gì.

### 19.2. Thông báo trạng thái thay đổi

Khi nội dung đổi từ Loading sang Error, có thể dùng live region cho thông báo quan trọng:

```kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics

@Composable
fun NetworkStatusAnnouncement(
    message: String
) {
    Text(
        text = message,
        modifier = Modifier.semantics {
            liveRegion = LiveRegionMode.Polite
        }
    )
}
```

Không liên tục cập nhật câu “Đang tải…” mỗi frame hoặc mỗi lần progress thay đổi; điều đó có thể tạo quá nhiều thông báo TalkBack.

### 19.3. Nút retry phải dễ sử dụng

- Có nhãn phân biệt **Thử lại** và **Thử tải thêm** theo vị trí.
- Touch target đủ lớn, dễ nhận bằng TalkBack/Switch Access.
- Có thể dùng bàn phím ngoài và điều hướng focus tới nút.
- Không chỉ đổi viền sang đỏ mà thiếu thông báo bằng chữ.
- Khi request đang Loading, tránh nhiều nút retry không cần thiết.

### 19.4. Giữ vị trí cuộn

Nếu append lỗi, danh sách đã tải vẫn còn; nút retry nằm ở footer để người dùng xử lý đúng vị trí. Đặt UI lỗi trong một composable **ngoài danh sách** có thể đẩy toàn bộ bố cục và khiến người dùng phải cuộn lại.

Sử dụng stable item key như `id`. Nhưng đừng giả định stable keys tự động bảo đảm vị trí hoàn toàn bất biến khi bản ghi bị thêm/xóa hoặc thứ tự cập nhật: cần kiểm thử chính sách refresh và thay đổi danh sách trên thiết bị.

### 19.5. Loading quá ngắn và hiện tượng nhấp nháy

Dữ liệu Room có thể được trả rất nhanh. Nếu spinner xuất hiện rồi biến mất chỉ trong một khoảnh khắc, UI có thể nhấp nháy gây khó chịu. Cân nhắc chiến lược loading presentation/thời gian ngưỡng hợp lý theo design system, nhưng:

- Không trì hoãn dữ liệu thật chỉ để spinner “đẹp”.
- Không giả lập tiến độ hoặc thời gian chờ cố định như tính năng chính.
- Không che kết quả đã sẵn có vì một hiệu ứng chuyển cảnh.

## 20. Kiểm thử quy tắc trạng thái bằng Kotlin thuần

Tách quyết định trạng thái UI khỏi Compose để kiểm thử dễ hơn.

### 20.1. Quy tắc cho màn hình không dùng placeholders

```kotlin
import androidx.paging.LoadState

enum class NotesSurface {
    INITIAL_LOADING,
    INITIAL_ERROR,
    EMPTY,
    CONTENT
}

fun chooseNotesSurface(
    refresh: LoadState,
    displayedCount: Int
): NotesSurface {
    require(displayedCount >= 0)

    if (displayedCount > 0) {
        return NotesSurface.CONTENT
    }

    return when (refresh) {
        is LoadState.Loading ->
            NotesSurface.INITIAL_LOADING

        is LoadState.Error ->
            NotesSurface.INITIAL_ERROR

        is LoadState.NotLoading ->
            NotesSurface.EMPTY
    }
}
```

**Giới hạn có chủ đích:** Hàm này chỉ nhận **một `LoadState` và số item**. Nó phù hợp với ví dụ PagingSource đơn giản `enablePlaceholders=false`; không đủ để quyết định empty trong một pipeline có `RemoteMediator` và nhiều nguồn trạng thái. Trong code sản phẩm, kiểm tra thêm `source`/`mediator` như mục 17.

### 20.2. Unit tests

```kotlin
import androidx.paging.LoadState
import java.io.IOException
import org.junit.Assert.assertEquals
import org.junit.Test

class NotesSurfaceTest {

    @Test
    fun showsInitialLoadingWhenNoItems() {
        assertEquals(
            NotesSurface.INITIAL_LOADING,
            chooseNotesSurface(
                LoadState.Loading,
                displayedCount = 0
            )
        )
    }

    @Test
    fun showsInitialErrorWhenNoItems() {
        assertEquals(
            NotesSurface.INITIAL_ERROR,
            chooseNotesSurface(
                LoadState.Error(IOException("offline")),
                displayedCount = 0
            )
        )
    }

    @Test
    fun showsEmptyOnlyAfterNotLoading() {
        assertEquals(
            NotesSurface.EMPTY,
            chooseNotesSurface(
                LoadState.NotLoading(
                    endOfPaginationReached = false
                ),
                displayedCount = 0
            )
        )
    }

    @Test
    fun keepsContentDuringRefreshError() {
        assertEquals(
            NotesSurface.CONTENT,
            chooseNotesSurface(
                LoadState.Error(IOException("offline")),
                displayedCount = 3
            )
        )
    }
}
```

Các test này chứng minh **quy tắc lựa chọn UI**, không chứng minh Room/Paging đã thực sự phát các state đúng. Cần test nguồn dữ liệu và UI riêng.

### 20.3. Test tránh lỗi cờ end-of-pagination

```kotlin
fun hasFinishedAppending(
    append: LoadState
): Boolean {
    return append is LoadState.NotLoading &&
        append.endOfPaginationReached
}
```

Bài test nên xác nhận:

| Append State | `hasFinishedAppending` |
| --- | --- |
| `Loading` | false |
| `Error(IOException)` | false |
| `NotLoading(false)` | false |
| `NotLoading(true)` | true |

**Không dùng `refresh.endOfPaginationReached`** để trả lời câu hỏi “còn trang nào chưa tải không?”.

## 21. Compose UI test cho footer lỗi và callback retry

Footer là một composable thuần nhận `LoadState` và callback, nên có thể test mà không cần dựng cả network stack.

```kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import androidx.paging.LoadState
import java.io.IOException
import org.junit.Assert.assertEquals
import org.junit.Rule
import org.junit.Test

class AppendLoadFooterTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun appendErrorShowsRetryAndCallsCallback() {
        var retryCount = 0

        rule.setContent {
            MaterialTheme {
                AppendLoadFooter(
                    state = LoadState.Error(
                        IOException("simulated append error")
                    ),
                    onRetry = { retryCount++ }
                )
            }
        }

        rule.onNodeWithText(
            "Không tải được trang tiếp theo."
        ).assertExists()

        rule.onNodeWithText("Thử tải thêm")
            .assertExists()
            .performClick()

        rule.runOnIdle {
            assertEquals(1, retryCount)
        }
    }
}
```

Test này chứng minh UI hiển thị lỗi APPEND và **gọi callback đúng một lần khi người dùng bấm**. Nó **chưa chứng minh** callback được nối tới `LazyPagingItems.retry()` hoặc request tải trang kế tiếp thật sự chạy. Hai việc ấy thuộc integration test.

### 21.1. Thử trạng thái loading footer

Có thể dùng:

```kotlin
rule.setContent {
    AppendLoadFooter(
        state = LoadState.Loading,
        onRetry = {}
    )
}

rule.onNodeWithText("Đang tải thêm...")
    .assertExists()
```

Đoạn này là một **ca test riêng** (hoặc cần setContent lại theo quy tắc test), không chạy tiếp tùy tiện trong cùng thân test đã có composition đang hoạt động nếu test framework/ngữ cảnh không hỗ trợ.

### 21.2. Thử trạng thái kết thúc

```kotlin
rule.setContent {
    AppendLoadFooter(
        state = LoadState.NotLoading(
            endOfPaginationReached = true
        ),
        onRetry = {}
    )
}

rule.onNodeWithText("Đã xem hết ghi chú.")
    .assertExists()
```

Khi `endOfPaginationReached=false`, footer không hiển thị lời kết thúc. Không phải mọi màn hình cần test “kết thúc” như một nhãn bắt buộc; nếu thiết kế UX ẩn footer khi hết trang, test nên kiểm tra không còn spinner/error/retry.

## 22. Fake PagingSource: tạo lỗi theo trang để test tích hợp

Để quan sát load state thực từ Paging, tạo một `PagingSource` giả có dữ liệu ba trang và cờ gây lỗi đúng một lần.

### 22.1. Dữ liệu và lớp fake

```kotlin
import androidx.paging.PagingSource
import androidx.paging.PagingState
import java.io.IOException
import java.util.concurrent.atomic.AtomicBoolean

class ScriptedNotesPagingSource(
    private val failFirstRefresh: AtomicBoolean,
    private val failFirstAppend: AtomicBoolean
) : PagingSource<Int, NoteListItem>() {

    private val allNotes = (8 downTo 1).map { number ->
        NoteListItem(
            id = "note-" + number.toString().padStart(2, '0'),
            title = "Ghi chú " + number,
            updatedAtMillis = number.toLong() * 100L
        )
    }

    override fun getRefreshKey(
        state: PagingState<Int, NoteListItem>
    ): Int? {
        // Ví dụ chỉ dùng trong test: refresh về trang đầu.
        // Nguồn thật cần refreshKey bám vị trí anchor phù hợp.
        return null
    }

    override suspend fun load(
        params: LoadParams<Int>
    ): LoadResult<Int, NoteListItem> {
        val page = params.key ?: 0

        if (page == 0 &&
            failFirstRefresh.compareAndSet(true, false)
        ) {
            return LoadResult.Error(
                IOException("Giả lập lỗi tải đầu")
            )
        }

        if (page == 1 &&
            failFirstAppend.compareAndSet(true, false)
        ) {
            return LoadResult.Error(
                IOException("Giả lập lỗi tải thêm")
            )
        }

        val pageSize = 3
        val start = page * pageSize

        if (start >= allNotes.size) {
            return LoadResult.Page(
                data = emptyList(),
                prevKey = if (page == 0) null else page - 1,
                nextKey = null
            )
        }

        val end = minOf(
            start + pageSize,
            allNotes.size
        )

        return LoadResult.Page(
            data = allNotes.subList(start, end),
            prevKey = if (page == 0) null else page - 1,
            nextKey =
                if (end == allNotes.size) null
                else page + 1
        )
    }
}
```

**Chú ý:** Lớp fake sử dụng `AtomicBoolean` dùng chung giữa các instance PagingSource để lỗi chỉ xảy ra một lần theo kịch bản. Đây là cơ chế **test**, không phải chính sách retry hoặc kiến trúc database thật.

### 22.2. Tạo Pager từ fake

```kotlin
import androidx.paging.Pager
import androidx.paging.PagingConfig
import java.util.concurrent.atomic.AtomicBoolean

val failRefresh = AtomicBoolean(true)
val failAppend = AtomicBoolean(true)

val pager = Pager(
    config = PagingConfig(
        pageSize = 3,
        initialLoadSize = 3,
        prefetchDistance = 1,
        enablePlaceholders = false
    ),
    pagingSourceFactory = {
        ScriptedNotesPagingSource(
            failFirstRefresh = failRefresh,
            failFirstAppend = failAppend
        )
    }
)

val pagingFlow = pager.flow
```

Trong một test tích hợp UI, cung cấp `pagingFlow` cho composable gọi `collectAsLazyPagingItems()`, rồi:

1. Xác nhận lần tải đầu phát lỗi mô phỏng.
2. Bấm `Thử lại` để tải 3 ghi chú đầu.
3. Cuộn đến cuối để kích hoạt prefetch/APPEND.
4. Kiểm tra footer APPEND Error theo cờ giả lập.
5. Bấm `Thử tải thêm`; xác nhận danh sách vẫn có trang 1.
6. Khi tải thành công, danh sách có thêm ghi chú.
7. Tiếp tục cuộn để lấy trang 3 (hai item) và đạt end-of-pagination.

### 22.3. Vì sao không assert cứng “cuộn tới item 2 mới append”?

Paging có thể prefetch dựa trên viewport, `prefetchDistance`, `initialLoadSize` và layout đang hiển thị. Nếu màn hình rộng/cao, nhiều item có thể đã nằm trong phạm vi trình bày ngay sau refresh.

Test nên xác nhận **trạng thái và dữ liệu cuối**, sử dụng công cụ điều khiển tải/đợi UI idle hợp lý thay vì phụ thuộc một mốc scroll quá chính xác có thể thay đổi theo thiết bị.

### 22.4. Đừng dùng `PagingData.from` để giả lập mọi lỗi mạng

`PagingData.from(listOf(...))` tiện để test render danh sách đã có, nhưng nó không tự sinh các lần APPEND network thất bại. Nếu muốn thử `LoadState.Error` trong một pipeline thực, cần fake PagingSource/RemoteMediator hoặc dùng cách xây PagingData với load states được hỗ trợ đúng phiên bản.

**Test tĩnh UI** và **test luồng tải thực** là hai tầng khác nhau. Không tuyên bố đã test retry network chỉ vì một Button có thể click.

## 23. Kiểm thử cùng Room và RemoteMediator

### 23.1. Room-only

Test những tình huống:

- Room có 0 dòng: REFRESH kết thúc với danh sách rỗng hợp lệ.
- Room có 2 dòng và config test phù hợp: hiển thị 2 item, APPEND có thể kết thúc.
- Room có 8 dòng: cuộn để tăng số item hiện có.
- Insert thêm note: Room PagingSource invalidation và danh sách mới xuất hiện.
- Xóa note: không crash do key/index cũ.
- Hai note có cùng timestamp: `ORDER BY updatedAtMillis DESC, id DESC` giữ thứ tự ổn định.
- Đổi ownerId/filter: dữ liệu cũ không bị trình bày thành của tài khoản mới.

### 23.2. RemoteMediator + Room

Test riêng:

| Tình huống | Room | Remote | UI đúng |
| --- | --- | --- | --- |
| Bắt đầu trống, remote loading | 0 | Loading | Tải đầu. |
| Bắt đầu trống, remote fail | 0 | Error | Lỗi tải đầu + retry. |
| Cache có 20 note, remote loading | 20 | Loading | Vẫn xem cache + trạng thái cập nhật. |
| Cache có 20 note, remote fail | 20 | Error | Vẫn xem cache + banner không thể đồng bộ. |
| Cache có 20 note, remote append loading | 20 | Loading | Footer tải thêm. |
| Cache có 20 note, remote append fail | 20 | Error | Footer lỗi + thử tải thêm, không mất cache. |
| Remote hết trang | Có thể >0 | End | Không tiếp tục append vô hạn. |
| Room có pending draft | >0 | Refresh thành công | Không ghi đè sửa đổi chưa đồng bộ thiếu chính sách. |

Khi test `RemoteMediator`, fake API nên phát các HTTP response và page keys có kiểm soát. Dùng transaction Room và fake remote keys để xác minh dữ liệu không nhân đôi khi retry.

### 23.3. WorkManager không thay thế retry của LazyPagingItems

`lazyPagingItems.retry()` phục hồi **yêu cầu tải dữ liệu của Paging hiện tại**. WorkManager phù hợp với tác vụ nền bền vững như đẩy ghi chú pending lên server khi có mạng. Hai cơ chế có scope khác nhau:

- Người dùng bấm Thử tải thêm → Paging retry trong màn hình.
- Công việc đồng bộ pending notes → WorkManager theo constraints/backoff.

Không enqueue một worker mới mỗi khi `loadState.append` là Error, đặc biệt không làm vậy vô điều kiện trong composable.

## 24. Hiệu năng, trạng thái loading và năng lượng

Paging giúp tránh tải mọi item cùng lúc, nhưng việc hiển thị trạng thái sai có thể vẫn làm ứng dụng chậm hoặc tốn pin.

### 24.1. Những lỗi làm tăng tải không cần thiết

- Tạo `Pager` mới mỗi lần recomposition.
- Tự gọi `refresh()` trong `LaunchedEffect` phụ thuộc vào `itemCount`, tạo vòng invalidation.
- Tự retry Error ngay khi xuất hiện trong UI, bỏ qua backoff.
- Đặt `prefetchDistance` quá lớn mà chưa đo, làm tải nhiều hơn cần.
- Tạo một request API mỗi lần người dùng cuộn vài pixel.
- Dùng `itemSnapshotList.items.forEach` rồi map toàn bộ danh sách lớn trong mỗi recomposition.
- Không có stable key, làm UI khó giữ identity khi dữ liệu đổi thứ tự.
- Đổi số timestamp của note trong Room liên tục khi worker retry, khiến list invalidated nhiều lần.

### 24.2. Dữ liệu cần đo trước phát hành

| Chỉ số | Vì sao cần |
| --- | --- |
| Thời gian tới item đầu | Trải nghiệm mở màn hình. |
| Tỷ lệ refresh thất bại | Độ ổn định của nguồn. |
| Tỷ lệ append thất bại | Trải nghiệm cuộn sâu. |
| Số retry chủ động | Có thể cho thấy lỗi mạng/UX. |
| Số request HTTP/Room per session | Phát hiện request thừa. |
| Frame time khi đang append | Footer và item mới có gây giật không? |
| ItemCount/snapshot size | Phát hiện giữ quá nhiều dữ liệu. |
| Kích thước cache và thời gian invalidation | Xem offline-first hoạt động ra sao. |

Không log body ghi chú hoặc bearer token để đo hiệu năng. Ưu tiên telemetry ở mức endpoint template/loại lỗi/thời gian, có chính sách bảo mật dữ liệu phù hợp.

### 24.3. Không bịa thời gian tải hoặc phần trăm

`LoadState.Loading` cho biết request đang diễn ra, không nói “đã tải 73%” nếu không có nguồn tiến độ tương ứng. Dùng **indeterminate progress indicator** là phù hợp cho thao tác Paging thông thường.

## 25. Lỗi phổ biến và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Mở màn hình thấy “Chưa có ghi chú” thoáng qua. | Chỉ kiểm tra `itemCount == 0`, bỏ REFRESH Loading. | Kết hợp `LoadState.refresh` trước khi hiện empty. |
| Tải đầu lỗi nhưng UI hiển thị danh sách trống. | Coi mọi `itemCount = 0` như empty. | Phân nhánh Error và NotLoading riêng. |
| Append lỗi làm mất cả danh sách. | Dùng một boolean isError chung cho mọi load. | Lỗi APPEND ở footer, không thay toàn bộ màn hình. |
| Sau khi bấm thử tải thêm, list quay về đầu. | Dùng `refresh()` thay `retry()` không có chủ đích. | Dùng `retry()` cho load lỗi cùng thế hệ. |
| Spinner cuối quay mãi. | Không xét NotLoading/end, nguồn trả nextKey sai hoặc load bị kẹt. | Kiểm tra `endOfPaginationReached`, PagingSource/RemoteKeys. |
| Tự động gửi request vô hạn. | Gọi `retry/refresh` từ thân composable/recomposition. | Chỉ gọi trong event hoặc retry policy data layer. |
| Có 10 item nhưng UI vẫn hiện loading toàn màn hình. | REFRESH Loading không kiểm tra có item đang hiện. | Giữ list, hiển thị progress nhỏ. |
| Room có cache nhưng remote fail → màn hình trắng. | Coi mediator Error là không có dữ liệu. | Đọc `source`/`mediator` riêng và giữ cache. |
| Room trống, mediator đang tải → hiện empty quá sớm. | Chỉ nhìn Room source NotLoading, bỏ remote state. | Chờ source/remote ổn định theo policy. |
| Lỗi remote làm lộ URL/token trên UI. | Hiển thị `Throwable.message` trực tiếp. | Ánh xạ sang message an toàn, bản địa hóa. |
| Cuộn xuống không tải thêm. | Dùng `peek` thay `notes[index]` hoặc load key/nextKey sai. | Dùng access API đúng, kiểm tra PagingSource. |
| Có `null` item gây crash. | Bật placeholders nhưng dùng `notes[index]!!`. | Render placeholder/skeleton hoặc tắt placeholders có chủ đích. |
| UI đảo vị trí item bất thường. | Thiếu stable key hoặc SQL không có tie-breaker. | `itemKey { it.id }` và ORDER BY ổn định. |
| Mỗi lần xoay màn hình tải lại từ đầu. | Không `cachedIn(viewModelScope)` hoặc tạo Pager ở UI. | Cache Paging flow ở ViewModel phù hợp. |
| Retry 401 liên tục nhưng không thành công. | Vấn đề login bị xử lý như lỗi mạng tạm. | Phân loại lỗi, đưa người dùng tới đăng nhập. |
| Không thấy “Đã xem hết” dù server hết dữ liệu. | nextKey/remote keys sai hoặc chưa có end state. | Kiểm tra mediator/PagingSource hợp đồng trả trang. |
| Footer kết thúc hiện dù danh sách rỗng. | Không xét count > 0 khi render footer. | Empty state thuộc vùng nội dung chính, không phải footer. |
| Thông báo loading được TalkBack đọc liên tục. | Live region cập nhật quá thường xuyên. | Chỉ thông báo khi trạng thái thực thay đổi. |
| Unit test footer PASS nhưng paging vẫn lỗi. | Test chỉ giả lập callback, không chạy PagingSource. | Thêm fake PagingSource và integration tests. |
| APPEND bị kích hoạt sớm hơn test kỳ vọng. | Prefetch/viewport/initialLoadSize. | Test state/result, không cố định mốc scroll giả. |
| Khi refresh từ server, dữ liệu offline biến mất. | RemoteMediator xóa/ghi đè Room không có merge policy. | Bảo vệ pending edits, thiết kế transaction/conflict. |
| WorkManager chạy nhiều lần vì append Error. | Lẫn UI retry với sync background. | Tách hai cơ chế và giới hạn lịch công việc. |

### 25.1. Trình tự gỡ lỗi có ích

1. `viewModel.notes` có thực sự là `Flow<PagingData<NoteListItem>>` không?
2. `Pager` được tạo ở repository/scope ổn định hay trong composable?
3. `collectAsLazyPagingItems()` đang thu thập đúng Flow không?
4. `loadState.refresh` đang Loading, Error hay NotLoading?
5. `itemCount` có chứa placeholder không?
6. Nếu refresh là Error, có dữ liệu cũ trong snapshot không?
7. `loadState.append` đang gì? `endOfPaginationReached` trên NotLoading có true không?
8. UI có hiển thị footer cho APPEND mà không che list không?
9. Nút Thử lại gọi `retry()` hay `refresh()`?
10. PagingSource có trả `nextKey` đúng và không lặp trang không?
11. Nếu có RemoteMediator, source và mediator đang ở state nào?
12. Có dữ liệu Room cache nhưng UI giấu đi không?
13. User/account/filter có làm tạo Pager mới không?
14. Có request/refresh vô hạn do side effect ở thân composable không?
15. Có log/telemetry đủ để phân biệt HTTP, network, SQLite và data mapping mà không lộ dữ liệu riêng tư không?

## 26. Bài thực hành: ba pha tải và thử lại cho danh sách ghi chú

**Bối cảnh:** Ứng dụng sổ tay Android dùng Jetpack Compose, ViewModel và Paging 3. Màn hình hiển thị ghi chú theo `updatedAtMillis DESC, id DESC`. Người dùng cần nhận biết tải ban đầu, tải thêm, lỗi và hành động thử lại. Trong phần nâng cao, Room là cache và `RemoteMediator` lấy dữ liệu từ server.

### 26.1. Dữ liệu cố định của bài thực hành

Sử dụng **tám ghi chú độc lập**:

| ID | Tiêu đề | Thời gian giả định |
| --- | --- | ---: |
| note-08 | Kiểm thử Paging | 800 |
| note-07 | Xử lý lỗi mạng | 700 |
| note-06 | Lưu bản nháp | 600 |
| note-05 | Thiết kế Room | 500 |
| note-04 | Jetpack Compose | 400 |
| note-03 | ViewModel và Flow | 300 |
| note-02 | WorkManager | 200 |
| note-01 | Kế hoạch học Android | 100 |

Cấu hình **test**: `pageSize = 3`, `initialLoadSize = 3`, `prefetchDistance = 1`, `enablePlaceholders = false`. Nguồn giả lập trả lần lượt 3, 3, 2 item theo thứ tự bảng. Đây là kích thước của **mô hình test được kiểm soát**, không phải cam kết request production luôn có đúng số item này.

### 26.2. Nhiệm vụ triển khai

1. Khai báo `NoteListItem` có id và title.
2. Tạo `PagingSource` giả, có khả năng trả lỗi cho REFRESH hoặc APPEND đúng một lần.
3. Dùng `Pager` và `PagingConfig` của bài.
4. Cho ViewModel cung cấp `Flow<PagingData<NoteListItem>>` và `cachedIn(viewModelScope)`.
5. Trong Compose, dùng `collectAsLazyPagingItems()`.
6. Đọc `notes.loadState.refresh`, `append`, `itemCount`.
7. Hiển thị spinner toàn vùng nội dung khi tải đầu và chưa có item.
8. Hiển thị panel lỗi tải đầu có nút `retry()`.
9. Sau tải đầu thành công, dùng `LazyColumn` để hiện 3 ghi chú đầu.
10. Khi APPEND Loading, thêm footer tiến trình.
11. Khi APPEND Error, giữ danh sách đã tải, thêm footer lỗi + `retry()`.
12. Sau retry thành công, kiểm tra đã có thêm các item của trang 2.
13. Khi tải hết trang 3, dừng footer loading và có thể hiện thông điệp kết thúc.
14. Viết ca trả trang rỗng thành công để kiểm tra empty state.
15. Thêm nút “Làm mới” riêng gọi `refresh()`.
16. Kiểm tra refresh lỗi khi vẫn có cache không che toàn bộ danh sách.
17. Thử với bàn phím, TalkBack và màn hình hẹp.
18. Nếu mở rộng RemoteMediator, so sánh trạng thái local/remote và bảo vệ dữ liệu Room đang pending sync.

### 26.3. Kịch bản kiểm thử độc lập

| Mã | Điều kiện đầu | Diễn biến | Kết quả mong đợi |
| --- | --- | --- | --- |
| **P01** | Chưa tải, không có item. | REFRESH Loading. | “Đang tải ghi chú…” và progress. |
| **P02** | Chưa tải, không có item. | REFRESH Error. | Lỗi toàn vùng + Thử lại. |
| **P03** | REFRESH lỗi đúng một lần. | Bấm Thử lại. | Retry; có trang đầu khi nguồn thành công. |
| **P04** | Tải thành công, nguồn trả 0 item. | REFRESH NotLoading. | Empty “Chưa có ghi chú”. |
| **P05** | Đã có trang 1. | APPEND Loading. | Ba note cũ còn nguyên, loading footer. |
| **P06** | Đã có trang 1. | APPEND Error. | Ba note còn, footer lỗi + Thử tải thêm. |
| **P07** | Sau P06, nguồn phục hồi. | Bấm Thử tải thêm. | Retry thành công, các note trang 2 xuất hiện. |
| **P08** | Đã có trang 1 + 2. | Tải trang 3. | Có đủ 8 note, APPEND end = true. |
| **P09** | Đã có note được trình bày. | REFRESH Loading. | Giữ note và progress nhỏ khi snapshot còn dữ liệu. |
| **P10** | Đã có note được trình bày. | REFRESH Error. | Giữ note và banner lỗi. |
| **P11** | Có Room cache. | RemoteMediator refresh Error. | Hiện cache + thông báo offline. |
| **P12** | Room trống. | RemoteMediator refresh Loading. | Không kết luận empty sớm. |
| **P13** | Đổi tài khoản hoặc bộ lọc. | Flow Paging mới. | Không hiển thị ghi chú cũ như dữ liệu của filter mới. |
| **P14** | Placeholders bật. | Có vị trí null. | Không crash, render placeholder. |
| **P15** | Thiết bị có TalkBack. | Kích hoạt nút retry footer. | Đọc nhãn đúng, thao tác được. |
| **P16** | Nhiều lần recomposition. | REFRESH/APPEND Error. | Không tự gửi retry vô hạn. |

**Không cộng dồn mọi ca** nếu đề không nói rõ một chuỗi; P03 theo P02, P07 theo P06 và P08 sau các trang thành công là các chuỗi được chỉ định. Mỗi ca lỗi độc lập cần reset cờ giả lập để không phụ thuộc thứ tự test.

### 26.4. Bảng ghi nhận thực tế

| Mục | Mong đợi | Quan sát | PASS/FAIL |
| --- | --- | --- | --- |
| Tải đầu có nhãn | Loading chưa có item. | [Điền] | [Điền] |
| Lỗi tải đầu | Error + retry toàn vùng. | [Điền] | [Điền] |
| Empty đúng | Chỉ khi load đã xong, không có dữ liệu. | [Điền] | [Điền] |
| Footer APPEND loading | Giữ các item đã tải. | [Điền] | [Điền] |
| Footer APPEND error | Có thể thử lại. | [Điền] | [Điền] |
| `retry()` | Không tự reset cả Pager chỉ để thử lại. | [Điền] | [Điền] |
| `refresh()` | Làm mới chủ động, trạng thái phù hợp. | [Điền] | [Điền] |
| Hết trang | Không loading vô hạn. | [Điền] | [Điền] |
| Stable keys | Ghi chú được định danh theo id. | [Điền] | [Điền] |
| Room cache | Vẫn xem khi remote lỗi. | [Điền] | [Điền] |
| Accessibility | Tên nút/trạng thái dễ hiểu. | [Điền] | [Điền] |
| Thử lỗi nhiều lần | Không tự retry do recomposition. | [Điền] | [Điền] |

### 26.5. Tiêu chí hoàn thành

- Có **ba trạng thái tải đầu**: đang tải, lỗi, trống thành công.
- Có **footer tải thêm**: loading, error + retry, end.
- **Không mất item đã tải** khi APPEND lỗi chỉ vì UI thay toàn bộ màn hình.
- Nút **Thử lại** dùng `retry()`; nút **Làm mới** dùng `refresh()` theo chính sách rõ.
- UI không tự gọi network trong thân composable.
- `cachedIn(viewModelScope)` và `collectAsLazyPagingItems()` được đặt đúng boundary.
- Có xử lý `null` khi placeholders có thể xuất hiện.
- Item dùng key ổn định.
- Có unit test cho trạng thái, UI test cho footer và test nguồn tải lỗi có kiểm soát.
- Có phân biệt Room source/RemoteMediator khi app offline-first.
- Không báo “Đã đồng bộ” chỉ vì tải ghi chú local thành công.

## 27. Câu hỏi tự kiểm tra

1. Vì sao `LazyColumn` không tự biến một `List` 50.000 item thành truy vấn database phân trang?
2. Ba loại `LoadType` chính là gì?
3. `LoadState.Loading` khác `NotLoading` ở đâu?
4. Khi `itemCount = 0`, có đủ căn cứ nói “Chưa có ghi chú” chưa?
5. REFRESH Error với 0 item nên hiển thị như thế nào?
6. REFRESH Loading với 30 item đang hiển thị nên hiển thị như thế nào?
7. APPEND Error có nên xóa danh sách cũ không?
8. `retry()` và `refresh()` khác nhau ở điểm cốt lõi nào?
9. `endOfPaginationReached` nên được kiểm tra trên loại load nào để biết đã hết trang cuối?
10. `LoadState.NotLoading(endOfPaginationReached=false)` có nghĩa hết trang chưa?
11. Vì sao không gọi `notes.retry()` ngay trong thân composable khi thấy Error?
12. Khi bật placeholders, `itemCount` có chắc bằng số Note đã tải thật không?
13. `notes[index]` và `notes.peek(index)` khác nhau như thế nào?
14. Vì sao dùng `itemKey { it.id }` có ích?
15. `cachedIn(viewModelScope)` có thay thế Room hoặc lưu bền vững qua process death không?
16. Room `PagingSource` bị invalidated sau một transaction thì có cần UI tự refresh vô điều kiện không?
17. Với RemoteMediator, `loadState.source.refresh` và `loadState.mediator?.refresh` biểu diễn điều gì?
18. Nếu remote refresh lỗi nhưng Room còn 20 ghi chú, nên hiển thị gì?
19. Nếu Room trống, mediator đang tải, có nên báo empty ngay không?
20. Nút Thử lại sau 401 có luôn giải quyết được vấn đề không?
21. Vì sao không hiển thị `Throwable.message` nguyên văn cho người dùng?
22. `PagingData.from` test danh sách có đủ chứng minh APPEND retry hoạt động không?
23. Vì sao một test quá phụ thuộc vào cuộn tới index cụ thể có thể chập chờn?
24. Tại sao không tự enqueue WorkManager trong composable khi APPEND Error?
25. Vì sao cần kiểm tra loading/footer bằng TalkBack và bàn phím?
26. Thế nào là “kết thúc danh sách” và thế nào là “lỗi tải thêm”?
27. Vì sao `initialLoadSize` khác `pageSize` có thể làm dữ liệu ban đầu nhiều hơn mong đợi?
28. Khi mất mạng, dữ liệu đã lưu trong Room có chắc bị mất không?
29. Vì sao query Room cần `ORDER BY updatedAtMillis DESC, id DESC`?
30. Test thuần `chooseNotesSurface` có đủ bảo đảm toàn bộ luồng Paging đã đúng không?

### 27.1. Gợi ý tự đối chiếu

1. LazyColumn chỉ lazy render; cần Room PagingSource/Pager để lazy load dữ liệu từ DB.
2. REFRESH, APPEND, PREPEND.
3. Loading đang có yêu cầu; NotLoading không có yêu cầu lỗi/đang tải ở hướng đó.
4. Chưa; còn phải xét REFRESH Loading/Error/NotLoading và placeholder/mediator.
5. Panel lỗi toàn vùng + nút retry.
6. Giữ item, có progress nhỏ.
7. Không; lỗi append chỉ ảnh hưởng trang kế tiếp.
8. Retry thử lại load lỗi trong generation hiện tại; refresh yêu cầu generation dữ liệu mới.
9. APPEND (hoặc PREPEND nếu phân trang phía đầu), trên NotLoading.
10. Chưa; vẫn có thể còn trang.
11. Recomposition có thể gây retry vô hạn/traffic thừa.
12. Không; itemCount có thể bao gồm placeholder null.
13. Get thông báo Paging để prefetch; peek đọc mà không tạo tín hiệu load mới.
14. Giúp giữ item identity khi dữ liệu cập nhật/sắp xếp.
15. Không; đó là cache theo scope ViewModel, không phải database.
16. Không; Room/Paging quản lý invalidation.
17. Source là trạng thái tải dữ liệu đang trình bày từ Room; mediator là trạng thái tải network.
18. Giữ cache, thông báo ngoại tuyến và retry phù hợp.
19. Không; cần chờ các nguồn liên quan ổn định.
20. Không; có thể cần đăng nhập.
21. Có thể lộ chi tiết kỹ thuật/dữ liệu riêng tư, không bản địa hóa.
22. Không; cần fake PagingSource/RemoteMediator hoặc state injection thích hợp.
23. Prefetch, viewport và kích thước trang ảnh hưởng thời điểm APPEND.
24. WorkManager là đồng bộ nền bền vững; không phải retry UI Paging.
25. Để trạng thái, nút và focus dễ tiếp cận với các phương thức nhập khác nhau.
26. End là `NotLoading(true)`; lỗi là `LoadState.Error` và có thể retry.
27. Lần REFRESH được đề xuất tải nhiều hơn một trang thông thường.
28. Không; lỗi remote không tự xóa dữ liệu Room.
29. Thứ tự ổn định và tie-breaker cho ghi chú có timestamp trùng.
30. Không; cần test load state và data source thực tế.

## 28. Ghi nhớ

- **Đừng chỉ kiểm tra `itemCount`.** Kết hợp `LoadState.refresh` để phân biệt **loading đầu**, **lỗi đầu** và **dữ liệu thật sự rỗng**.
- **APPEND có trạng thái riêng.** Tải thêm dùng footer; append lỗi giữ danh sách đã tải và cung cấp nút Thử tải thêm.
- **`retry()` dành cho request lỗi; `refresh()` dành cho làm mới dữ liệu chủ động.** Hai hành động không thay thế tùy tiện cho nhau.
- **`endOfPaginationReached` của APPEND** cho biết đã tới cuối nguồn dữ liệu theo hướng đó; không nhầm với Error.
- **`Pager → Flow<PagingData> → ViewModel.cachedIn → collectAsLazyPagingItems → LazyColumn`** là đường cơ bản của Paging Compose.
- **`notes[index]`** thông báo Paging về lần truy cập để prefetch; `peek` không làm việc đó.
- **Placeholder có thể là null.** `itemCount` có thể gồm các vị trí chưa tải khi bật placeholders.
- **Room là nguồn dữ liệu cục bộ**; khi có `RemoteMediator`, xem riêng trạng thái `source`/`mediator` để giữ cache khi network lỗi.
- **Không retry/refresh tự động trong thân composable** hoặc tạo Pager mỗi lần recomposition.
- **Đảm bảo accessibility:** nhãn rõ, progress không gây spam, nút retry có thể sử dụng với TalkBack/bàn phím.
- **Kiểm thử cả UI và Paging pipeline:** test callback tĩnh không thay thế fake PagingSource/RemoteMediator.
- **Trạng thái hiển thị không thay thế trạng thái đồng bộ.** Room/WorkManager/server cần chính sách riêng để xác nhận đã đồng bộ.

### Tài liệu tham khảo chính thức

- [Android Developers — Paging overview](https://developer.android.com/topic/libraries/architecture/paging/v3-overview).
- [Android Developers — Paging load states (Compose)](https://developer.android.com/topic/libraries/architecture/paging/load-state).
- [Android Developers — LazyPagingItems API](https://developer.android.com/reference/kotlin/androidx/paging/compose/LazyPagingItems).
- [Android Developers — CombinedLoadStates API](https://developer.android.com/reference/kotlin/androidx/paging/CombinedLoadStates).
- [Android Developers — LoadState API](https://developer.android.com/reference/kotlin/androidx/paging/LoadState).
- [Android Developers — Paging release notes](https://developer.android.com/jetpack/androidx/releases/paging).
- [Android Developers — Paging with network and database](https://developer.android.com/topic/libraries/architecture/paging/v3-network-db).
- [Android Developers — RemoteMediator API](https://developer.android.com/reference/kotlin/androidx/paging/RemoteMediator).
- [Android Developers — Room database](https://developer.android.com/training/data-storage/room).
- [Android Developers — Test paging components](https://developer.android.com/topic/libraries/architecture/paging/test-paging).
- [Android Developers — Data layer, offline-first](https://developer.android.com/topic/architecture/data-layer/offline-first).
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager).
