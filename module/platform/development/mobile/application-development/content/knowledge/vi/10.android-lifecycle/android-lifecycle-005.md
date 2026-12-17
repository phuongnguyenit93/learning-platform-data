# Khôi phục sau process death mà không dựa vào dữ liệu chỉ có trong RAM

Một ứng dụng Android có thể đang hiển thị phiếu khảo sát, cho phép người dùng nhập ghi chú, chụp ảnh và lưu bản nháp ngoại tuyến. Khi người dùng chuyển sang ứng dụng khác, **Android có thể kết thúc tiến trình của ứng dụng để thu hồi bộ nhớ**. Sau đó, khi quay lại, hệ thống có thể tạo tiến trình và các đối tượng mới để khôi phục màn hình. Nếu dữ liệu quan trọng chỉ nằm trong một `ViewModel`, singleton, biến `companion object` hoặc callback trong RAM, nó đã biến mất.

Bài học **“Khôi phục sau process death mà không dựa vào dữ liệu chỉ có trong RAM”** thuộc chương **Vòng đời Android**. Trọng tâm là phân loại loại trạng thái cần khôi phục, xác định nơi lưu phù hợp, thiết kế luồng đọc lại dữ liệu và kiểm thử tình huống tiến trình thực sự bị kết thúc. Đây là kiến thức cốt lõi cho ứng dụng di động Android/iOS có chức năng lưu offline, quyền truy cập SDK gốc và đồng bộ bằng tác vụ nền; dù dùng Flutter, React Native hay Kotlin Multiplatform, Android vẫn có thể kết thúc tiến trình chứa phần giao diện và native bridge.

> **Thông điệp chính:** `ViewModel` giúp tồn tại qua một số lần tạo lại UI; `SavedStateHandle` và `rememberSaveable` hỗ trợ khôi phục **trạng thái UI nhỏ** trong điều kiện hệ thống bảo toàn saved state; **database, file và cơ chế lưu bền vững** mới là nền tảng để bảo vệ dữ liệu nghiệp vụ. Không có cơ chế nào trong RAM tự biến thành bảo đảm khôi phục sau mọi kiểu process death.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Phân biệt **Activity recreation**, **process death**, việc người dùng đóng màn hình, **force-stop**, crash, khởi động lại thiết bị và xóa dữ liệu.
2. Giải thích điều gì mất khi Android tạo lại tiến trình và vì sao `onDestroy()` không phải nơi lưu dữ liệu đáng tin cậy.
3. Quyết định nên dùng `remember`, `ViewModel`, `rememberSaveable`, `SavedStateHandle`, Room, DataStore hay file dựa trên loại dữ liệu và cam kết khôi phục.
4. Triển khai mẫu **source of truth là database**: lưu bản nháp trước, truyền ID khi điều hướng, dựng lại UI bằng `Flow`.
5. Kết hợp WorkManager để khôi phục đồng bộ offline và xử lý cửa sổ lỗi giữa lúc commit database với lúc enqueue job.
6. Thiết kế kịch bản kiểm thử **giết tiến trình khi app đang ở nền** mà không nhầm với việc force-stop hay test xoay màn hình.
7. Tránh rò rỉ dữ liệu khi phiên đăng nhập đổi, quyền truy cập tệp hết hạn hoặc backend nhận request nhiều lần.

## 2. Thực sự điều gì xảy ra khi process bị kết thúc?

Một ứng dụng Android thường có ít nhất một Linux process do hệ thống quản lý. Process chứa:

- Heap của Kotlin/Java và object từ native SDK.
- Các singleton, dependency graph, repository instance và cache trong RAM.
- `Activity`, `Fragment`, `ViewModel`, trạng thái Compose và các callback.
- Coroutine/Thread đang chạy trong process, socket và kết nối chưa có cơ chế khôi phục.
- Tham chiếu tới camera, vị trí, cảm biến, service kết nối trong phiên chạy hiện tại.

Khi process kết thúc, **mọi object và tác vụ chỉ tồn tại trong process đó chấm dứt**. Khi app được khởi động lại, `Application` được tạo lại, dependency graph khởi tạo mới, Activity có thể được tái tạo từ trạng thái mà Android còn quản lý. Hệ thống **không hồi sinh** các object Kotlin cũ.

Dữ liệu trong **Room/SQLite đã commit**, DataStore đã lưu, file đã ghi bền vững và một số trạng thái do hệ thống/công cụ lập lịch quản lý có thể còn. Chúng vẫn có điều kiện: uninstall, clear app data, lỗi ổ lưu trữ hoặc xóa/thu hồi quyền có thể làm dữ liệu không còn truy cập được.

### 2.1. Các tình huống không được đánh đồng

| Tình huống | Điều gì thường xảy ra? | Có thể dựa vào gì? | Không nên suy luận |
| --- | --- | --- | --- |
| **Đổi cấu hình**, ví dụ xoay màn hình | Activity có thể bị hủy và tạo lại, process thường còn | `ViewModel` gắn đúng scope có thể được giữ; saved state có thể phục hồi | “ViewModel qua được xoay màn hình nên qua được process death.” |
| **Đi Home/chuyển app** | Activity chuyển background/stopped; process có thể còn hoặc bị thu hồi sau đó | Lưu dữ liệu bền vững; saved state khi hệ thống ghi nhận đúng lifecycle | “Đang background nghĩa là process đã chết.” |
| **Hệ thống kill process đang nền** | Heap, ViewModel, singleton và coroutine bị mất; task/back stack có thể được khôi phục | Database/files đã commit; saved instance state **nếu** Android còn bản snapshot hợp lệ | “Hệ thống chắc chắn gọi `onDestroy` ngay trước khi kill.” |
| **Người dùng Back/finish màn hình** | Activity bị kết thúc theo điều hướng; saved state của màn hình có thể không được giữ | Dữ liệu đã lưu vào repository | “SavedStateHandle sẽ tái dựng một màn hình đã finish.” |
| **Vuốt bỏ task khỏi Recents** | Tác động phụ thuộc hành vi task, OS và nhà sản xuất | Dữ liệu nghiệp vụ đã lưu | “Vuốt task giống hệt system process death rồi mở lại đúng back stack.” |
| **Force-stop** qua Settings/ADB | Trạng thái stopped của package và chính sách khởi chạy khác system kill thông thường | Dữ liệu private đã commit; chỉ khởi chạy và lịch công việc khi hệ thống cho phép | “Force-stop là cách duy nhất/chuẩn để mô phỏng low-memory process death.” |
| **Crash hoặc mất nguồn đột ngột** | Có thể không có chuỗi lifecycle lưu state bình thường | Dữ liệu đã được commit và bảo vệ tính toàn vẹn | “`onSaveInstanceState` luôn chạy trước crash.” |
| **Khởi động lại thiết bị** | RAM của mọi process mất; thời điểm background jobs phụ thuộc OS | Database/file bền vững; work được phục hồi theo contract của scheduler và điều kiện OS | “Worker sẽ lập tức chạy lúc boot trong mọi trường hợp.” |
| **Clear data/uninstall** | Vùng dữ liệu private của ứng dụng bị xóa theo hành động tương ứng | Chỉ cơ chế khôi phục từ server/backup được hỗ trợ nếu có | “Room bảo đảm dữ liệu sống qua uninstall.” |

Việc hệ thống **có thể** khôi phục UI không có nghĩa một màn hình luôn được trả về đúng vị trí, nhất là khi task đã bị remove, phiên đăng nhập hết hạn hoặc người dùng mở app bằng entry point khác.

## 3. Đường thời gian từ Activity đang chạy tới process mới

Một kịch bản thực tế:

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant A as Activity / ViewModel
    participant DB as Room / tệp bền vững
    participant OS as Android
    U->>A: Nhập ghi chú phiếu F-204
    A->>DB: Lưu dữ liệu nghiệp vụ
    DB-->>A: Commit hoàn tất
    A-->>U: Hiển thị "Đã lưu ngoại tuyến"
    U->>OS: Chuyển sang app khác
    OS->>A: onStop / lưu UI state khi phù hợp
    Note over OS,A: Sau đó OS có thể thu hồi process; object RAM mất
    U->>OS: Quay lại ứng dụng
    OS->>A: Tạo process, Activity và ViewModel mới
    A->>DB: Đọc lại F-204 theo ID và session
    DB-->>A: Dữ liệu đã commit
    A-->>U: Hiển thị nội dung được khôi phục
~~~

Một chuỗi callback điển hình khi Activity rời foreground có `onPause()` và `onStop()`, nhưng không được xem mọi trường hợp kết thúc process đều có thứ tự callback đầy đủ và cho phép đợi đến callback cuối mới lưu dữ liệu. Hệ điều hành có thể hủy process mà **không gọi `onDestroy()`**. Đối với mất nguồn hoặc crash, cả việc lưu trạng thái UI cũng không được bảo đảm.

### 3.1. Ba giai đoạn cần thiết kế độc lập

1. **Ghi khi người dùng tạo ra dữ liệu có giá trị:** khi nhấn “Lưu”, khi hoàn thành một bước form, hoặc autosave có xác nhận commit phù hợp.
2. **Dựng lại sau khi Activity/process tạo mới:** nhận ID, kiểm tra tài khoản, đọc database, phát trạng thái UI và xử lý khi bản ghi không còn.
3. **Tiếp tục hoặc đối soát công việc chưa hoàn thành:** quét trạng thái pending, dùng scheduler để retry, tránh gửi trùng và không sử dụng credential thuộc phiên đăng nhập cũ.

Cách này khác căn bản với việc chỉ “giữ lại mọi biến” trong một singleton hoặc ViewModel.

## 4. Phân loại trạng thái theo mức độ bền vững cần thiết

Trước khi chọn API, hãy trả lời: **“Nếu app bị kill ngay bây giờ và người dùng quay lại ngày mai, dữ liệu này có bắt buộc còn không?”**

| Trạng thái | Ví dụ | Nơi lưu thường phù hợp | Giới hạn cần nhớ |
| --- | --- | --- | --- |
| **Trạng thái UI tạm thời** | Tab đang mở, ô tìm kiếm, scroll position | `rememberSaveable`/`SavedStateHandle` nếu nhỏ, serializable và phục hồi màn hình có ý nghĩa | Chỉ được phục hồi khi Android giữ saved state tương ứng; không bảo đảm sau finish/force-stop |
| **Object UI trong phiên hiện tại** | Controller, painter cache, collection state dẫn xuất | `remember` hoặc `ViewModel` theo lifecycle | Mất sau process death |
| **Dữ liệu nghiệp vụ chưa đồng bộ** | Nội dung phiếu F-204, thời điểm chỉnh sửa, trạng thái PENDING | Room/SQLite hoặc file+metadata có quy trình commit | Phải ghi bền vững trước khi báo “đã lưu”; cần migration |
| **Thiết lập nhỏ có nghĩa dài hạn** | Theme, tùy chọn sắp xếp, cài đặt đồng bộ được phép | DataStore | Không thay database quan hệ hay queue giao dịch |
| **Tệp/ảnh đính kèm** | Ảnh khảo sát do app lưu | App-private files với metadata Room | Không trông cậy cacheDir hay quyền URI ngắn hạn |
| **Phiên xác thực** | Credential và token | Kho lưu bảo vệ thích hợp, Android Keystore kết hợp cơ chế lưu được thiết kế đúng | Có thể hết hạn/thu hồi; không đặt vào saved-state Bundle |
| **Yêu cầu công việc nền** | ID phiếu chờ upload và constraint | WorkManager request + Room outbox trạng thái nghiệp vụ | Không bảo đảm chạy đúng thời điểm, không chứa Activity/token |
| **State có thể tính lại** | Tổng số phiếu, badge pending | Tính từ database hoặc server | Không nhất thiết persist bản sao dẫn xuất trong RAM |

**Phân biệt “khôi phục” với “giữ nguyên object”:** dữ liệu được dựng lại từ nguồn bền vững thành **object mới** là khôi phục đúng; không cần và không thể giữ toàn bộ instance cũ sống qua process death.

## 5. remember, rememberSaveable, ViewModel và SavedStateHandle

Bốn cơ chế này thường bị dùng thay nhau dù có mục đích khác nhau.

### 5.1. remember

`remember` giữ giá trị qua những lần recomposition của cùng một composition khi entry tương ứng vẫn tồn tại. Nó không tự chịu trách nhiệm lưu vào storage và **không bảo đảm qua Activity recreation** nếu composition bị tạo mới.

~~~kotlin
@Composable
fun DraftFilter() {
    var filter by remember {
        mutableStateOf("all")
    }

    // Nếu màn hình/composition bị tạo mới, filter có thể về mặc định.
}
~~~

Hợp lý cho giá trị UI nhất thời không cần khôi phục, nhưng không dùng để cất bản nháp nghiệp vụ quan trọng.

### 5.2. rememberSaveable

`rememberSaveable` sử dụng cơ chế saveable state của Compose và `SavedStateRegistry` khi đủ điều kiện, cho phép phục hồi các giá trị nhỏ qua Activity recreation, và **có thể** phục hồi sau system-initiated process death khi Android vẫn giữ saved state của màn hình/task.

~~~kotlin
@Composable
fun DraftSearchBar() {
    var query by rememberSaveable { mutableStateOf("") }

    OutlinedTextField(
        value = query,
        onValueChange = { query = it },
        label = { Text("Tìm trong phiếu") }
    )
}
~~~

Đoạn trên giả định dự án có Jetpack Compose Material và các imports phù hợp. Đây là **trạng thái ô tìm kiếm**, không phải nội dung phiếu đã lưu. Các type không được hỗ trợ trực tiếp cần `Saver` thích hợp, nhưng dữ liệu vẫn đi qua giới hạn saved-state Bundle. Không lưu Bitmap, danh sách hàng nghìn bản ghi hoặc đối tượng có tham chiếu tới Context.

**Điều kiện khôi phục là quan trọng:** trạng thái saveable không bảo đảm tồn tại sau người dùng hoàn tất/loại task, force-stop hoặc một sự kiện không có saved-state snapshot hợp lệ. Nếu người dùng cần bản nháp ngày mai, hãy ghi vào Room/file thay vì chỉ `rememberSaveable`.

### 5.3. ViewModel

`ViewModel` giữ state/logic cho một owner (Activity, Fragment hoặc Navigation back stack entry) và có thể tồn tại qua những lần Activity bị tạo lại do thay đổi cấu hình. Tuy nhiên nó **không sống qua process death**. `viewModelScope` cũng bị mất và cần tạo coroutine mới nếu còn mục đích.

~~~kotlin
class DraftUiViewModel : ViewModel() {
    var unsavedNote by mutableStateOf("")
        private set

    fun edit(text: String) {
        unsavedNote = text
    }
}
~~~

Nếu `unsavedNote` chưa được ghi vào storage, một ViewModel mới không thể tự biết giá trị cuối cùng sau process death. Dùng ViewModel để điều phối lệnh lưu, quan sát repository và biểu diễn state UI, **không xem nó là database**.

### 5.4. SavedStateHandle

`SavedStateHandle` cho phép ViewModel nhận/lưu state nhỏ với cơ chế saved state do AndroidX quản lý. Nó phù hợp với ID điều hướng, bộ lọc hoặc text UI nhỏ, khi màn hình có thể được khôi phục bởi hệ thống.

~~~kotlin
class DraftViewModel(
    private val savedStateHandle: SavedStateHandle
) : ViewModel() {

    // Giả định Navigation truyền một argument tên "draftId".
    val draftId: String? = savedStateHandle["draftId"]

    val selectedTab: StateFlow<String> =
        savedStateHandle.getStateFlow("selectedTab", "details")

    fun selectTab(tab: String) {
        savedStateHandle["selectedTab"] = tab
    }
}
~~~

Dữ liệu trong `SavedStateHandle` **không trở thành bản ghi Room** và không được đảm bảo đã snapshot ngay sau mỗi lần set. Theo contract AndroidX, thay đổi khi Activity đã ở trạng thái stopped có thể không được ghi vào saved state cho tới khi owner có vòng lưu tiếp theo. Đó là lý do **không dùng SavedStateHandle để bảo vệ bản nháp hoặc giao dịch phải sống qua mọi lần gián đoạn**.

### 5.5. Bảng đối chiếu để tránh nhầm

| Cơ chế | Recomposition | Activity recreate do cấu hình | System process death với saved state hợp lệ | Sau force-stop/task bị loại bỏ | Dữ liệu nghiệp vụ bền vững |
| --- | --- | --- | --- | --- | --- |
| `remember` | Thường giữ trong composition tương ứng | Không bảo đảm | Không | Không | **Không** |
| `ViewModel` | Có, theo owner | Thường giữ instance đúng scope | Không giữ instance | Không | **Không** |
| `rememberSaveable` | Có | Có thể phục hồi | Có thể phục hồi **state nhỏ** | Không bảo đảm | **Không** |
| `SavedStateHandle` | Thuộc ViewModel, không phải UI composition | Có thể duy trì/khôi phục | Có thể phục hồi **state nhỏ** | Không bảo đảm | **Không** |
| **Room/SQLite đã commit** | Tải lại được | Tải lại được | Tải lại được | Thường còn khi app data vẫn còn | **Có** |
| **DataStore/file đã ghi bền vững** | Tải lại được | Tải lại được | Tải lại được | Thường còn khi app data vẫn còn | **Có**, theo loại dữ liệu |

“Có thể phục hồi” trong bảng là do **saved state đi theo lifecycle/task**, không phải thuộc tính tồn tại vĩnh viễn của dữ liệu. Ngay cả Room cũng không bảo vệ được dữ liệu chưa commit, file đang ghi dở hoặc dữ liệu bị xóa khi uninstall/clear data.

## 6. Kiến trúc khôi phục: database là nguồn sự thật

Cách thiết kế dễ kiểm tra:

~~~mermaid
flowchart TD
    UI["Activity / Compose"] -->|"Gửi hành động và ID"| VM["ViewModel mới hoặc hiện tại"]
    VM -->|"Lưu/nạp qua hợp đồng"| REPO["DraftRepository"]
    REPO --> ROOM["Room - phiếu, trạng thái sync, revision"]
    ROOM -->|"Flow phát dữ liệu đã commit"| REPO
    REPO -->|"UI state"| VM
    VM --> UI
    REPO --> OUTBOX["Phiếu PENDING cần đối soát"]
    OUTBOX --> WM["WorkManager: yêu cầu chứa draftId"]
    WM --> WORKER["Worker có thể tạo lại sau process death"]
    WORKER --> REPO
    WORKER --> API["Backend / auth / idempotency"]
    API --> WORKER
~~~

Năm nguyên tắc:

1. **Một nguồn sự thật:** Room lưu trạng thái phiếu nghiệp vụ; UI chỉ là phép chiếu của state đã được lưu. Cache trong ViewModel có thể tăng hiệu năng nhưng không được là bản duy nhất.
2. **Truyền ID thay object:** khi điều hướng mở phiếu, truyền `draftId` (và dùng session hiện hành để xác định quyền); không nhét toàn bộ object/ảnh vào Bundle.
3. **Phục hồi bằng truy vấn:** ViewModel mới nhận ID, subscribe `Flow` từ Room rồi render dữ liệu được đọc lại.
4. **Tách đồng bộ khỏi UI:** Worker không nhận tham chiếu Activity, View, ViewModel hoặc coroutine sống trong process cũ.
5. **Đối soát được:** bất kỳ bản ghi PENDING nào vẫn có cơ chế được phát hiện và xếp lịch lại, kể cả nếu crash xảy ra giữa hai bước.

Đây là **thiết kế theo dữ liệu bền vững**, không phải “đưa mọi thứ vào saved state”.

## 7. Mô hình dữ liệu Room cho bản nháp ngoại tuyến

Giả sử app hiện trường `FieldNotes` lưu phiếu `F-204`. Ví dụ dùng Room/Kotlin và các dependency AndroidX Room/coroutines được cấu hình trong dự án. Tên package/ứng dụng là minh họa.

### 7.1. Entity và DAO

~~~kotlin
@Entity(tableName = "drafts")
data class DraftEntity(
    @PrimaryKey val draftId: String,
    val accountId: String,
    val note: String,
    val syncState: String,
    val revision: Long,
    val updatedAtMillis: Long
)

@Dao
interface DraftDao {
    @Query(
        """
        SELECT * FROM drafts
        WHERE draftId = :draftId AND accountId = :accountId
        LIMIT 1
        """
    )
    fun observeDraft(
        draftId: String,
        accountId: String
    ): Flow<DraftEntity?>

    @Query(
        """
        SELECT * FROM drafts
        WHERE draftId = :draftId AND accountId = :accountId
        LIMIT 1
        """
    )
    suspend fun findDraft(
        draftId: String,
        accountId: String
    ): DraftEntity?

    @Upsert
    suspend fun upsert(draft: DraftEntity)

    @Query(
        """
        UPDATE drafts
        SET note = :note,
            syncState = 'PENDING',
            revision = revision + 1,
            updatedAtMillis = :updatedAtMillis
        WHERE draftId = :draftId AND accountId = :accountId
        """
    )
    suspend fun updateNote(
        draftId: String,
        accountId: String,
        note: String,
        updatedAtMillis: Long
    ): Int

    @Query(
        """
        SELECT draftId FROM drafts
        WHERE accountId = :accountId AND syncState IN ('PENDING', 'RETRY')
        """
    )
    suspend fun findPendingIds(accountId: String): List<String>
}
~~~

Imports dự kiến gồm `androidx.room.*` và `kotlinx.coroutines.flow.Flow`. Bảng này đơn giản hóa trạng thái đồng bộ bằng chuỗi; dự án thật nên dùng enum/converter hoặc ràng buộc rõ các giá trị hợp lệ, thêm index/foreign key nếu có bảng ảnh hoặc tài khoản.

**Vì sao cần `accountId`?** Sau process death, tài khoản có thể bị logout hoặc đổi. Truy vấn chỉ theo `draftId` có thể vô tình hiển thị dữ liệu của người dùng A trong session B. Lớp repository cần lấy tài khoản hiện hành từ thành phần quản lý phiên đáng tin và áp chính sách chia tách dữ liệu; backend vẫn phải tự ủy quyền.

**Vì sao cần `revision`?** Đồng bộ có thể bắt đầu với revision 3 trong khi người dùng sửa tiếp thành revision 4. Worker không được đánh dấu mọi dữ liệu là SYNCED chỉ vì server xác nhận một revision cũ. Cần so sánh revision khi xác nhận và chỉ cập nhật đúng bản đã gửi hoặc tiếp tục đồng bộ bản mới.

### 7.2. Repository: ghi và quan sát dữ liệu đã commit

~~~kotlin
class DraftRepository(
    private val dao: DraftDao,
    private val session: SessionRepository
) {
    fun observeDraftForAccount(
        draftId: String,
        accountId: String
    ): Flow<DraftEntity?> =
        dao.observeDraft(draftId, accountId)

    suspend fun saveNote(draftId: String, note: String) {
        val accountId = session.requireCurrentAccountId()

        val changed = dao.updateNote(
            draftId = draftId,
            accountId = accountId,
            note = note,
            updatedAtMillis = System.currentTimeMillis()
        )

        check(changed == 1) {
            "Draft not found for active account"
        }
    }
}
~~~

Đoạn mẫu giả định `SessionRepository.requireCurrentAccountId()` là API đã được dự án cài đặt và lỗi sẽ được UI/use case chuyển thành thông báo phù hợp, **không hiện stack trace cho người dùng**. Lệnh `UPDATE` của SQLite là một thao tác atomic ở cấp database transaction; việc `suspend` hoàn tất thành công không giống “mọi dữ liệu trên máy được bảo đảm vĩnh viễn” trong mọi điều kiện phần cứng. Tuy nhiên đây là ranh giới thực tế hợp lý để app chỉ hiển thị **“Đã lưu ngoại tuyến” sau khi database xác nhận**.

**Không làm I/O chặn main thread.** Room cung cấp phương thức `suspend` và `Flow` để làm việc phù hợp với coroutine, nhưng các bước xử lý ảnh/tệp bổ sung vẫn cần dispatcher/IO strategy và phân chia trách nhiệm đúng.

## 8. Khôi phục ViewModel mới từ draft ID và Room Flow

Trong Navigation, màn hình nhận `draftId` từ argument hoặc saved state. Nếu process bị thu hồi và hệ thống tái tạo màn hình, Navigation có thể phục hồi argument **khi back stack còn được lưu**, còn nội dung phiếu được tải từ Room.

### 8.1. Biểu diễn trạng thái đủ ba khả năng

~~~kotlin
sealed interface DraftUiState {
    data object Loading : DraftUiState
    data object LoginRequired : DraftUiState
    data object NotFound : DraftUiState
    data class Ready(val draft: DraftEntity) : DraftUiState
}
~~~

Không nên dùng một `DraftEntity?` nullable đơn độc để đồng thời biểu diễn **đang tải**, **không tìm thấy**, **không có quyền** và **lỗi truy cập**. Khi màn hình vừa được tạo lại, state tạm `null` có thể khiến UI nhấp nháy “Không tìm thấy” mặc dù truy vấn đang chạy.

### 8.2. ViewModel được tạo lại nhưng dữ liệu vẫn đúng

~~~kotlin
class DraftViewModel(
    savedStateHandle: SavedStateHandle,
    private val drafts: DraftRepository,
    private val sessions: SessionRepository
) : ViewModel() {
    private val draftId: String =
        requireNotNull(savedStateHandle["draftId"]) {
            "Missing required navigation argument: draftId"
        }

    val uiState: StateFlow<DraftUiState> =
        sessions.currentAccount
            .flatMapLatest { account ->
                if (account == null) {
                    flowOf(DraftUiState.LoginRequired)
                } else {
                    drafts.observeDraftForAccount(
                        draftId = draftId,
                        accountId = account.id
                    ).map { row ->
                        if (row == null) {
                            DraftUiState.NotFound
                        } else {
                            DraftUiState.Ready(row)
                        }
                    }
                }
            }
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = DraftUiState.Loading
            )

    fun saveNote(text: String) {
        viewModelScope.launch {
            // Ứng dụng thật chuyển lỗi I/O, quota, account thay đổi...
            // thành trạng thái UI hoặc thông báo tương ứng.
            drafts.saveNote(draftId, text)
        }
    }
}
~~~

Giả định `SessionRepository.currentAccount` là `Flow<Account?>` và các imports `kotlinx.coroutines.flow.*`, `kotlinx.coroutines.launch`, `androidx.lifecycle.*` đã có. Constructor này có các dependency của dự án, nên cần cấu hình ViewModel factory/DI (ví dụ Hilt) cung cấp đúng repository/session/SavedStateHandle. Đây là **mẫu trách nhiệm**, không phải class độc lập có thể chạy mà không có graph hoặc navigation.

Điểm đáng chú ý:

- `SavedStateHandle` chỉ lưu/nhận **draft ID nhỏ**, không giữ object Room hay file ảnh.
- `currentAccount` được đọc lại từ nguồn quản lý session. Khi user logout hoặc đổi tài khoản, `flatMapLatest` chuyển luồng đọc theo account và ngăn tiếp tục hiển thị dữ liệu từ account cũ. Với dữ liệu rất nhạy cảm, UI còn nên **xóa state hiển thị ngay tại điểm logout** và không dựa duy nhất vào thời điểm phát Flow.
- `Room Flow` phát lại dữ liệu hiện có sau khi process khởi động, không phụ thuộc instance ViewModel cũ.
- `WhileSubscribed` kiểm soát việc collect theo nhu cầu subscriber; không biến Flow thành công việc upload bền vững.
- Ứng dụng phải xử lý lỗi đọc database, migration và không có quyền ở các nhánh riêng; ví dụ tập trung vào sơ đồ khôi phục cốt lõi.

### 8.3. Compose observe theo lifecycle

~~~kotlin
@Composable
fun DraftRoute(viewModel: DraftViewModel) {
    val state by viewModel.uiState.collectAsStateWithLifecycle()

    when (val current = state) {
        DraftUiState.Loading -> CircularProgressIndicator()
        DraftUiState.LoginRequired -> Text("Cần đăng nhập lại")
        DraftUiState.NotFound -> Text("Không tìm thấy phiếu")
        is DraftUiState.Ready -> Text(current.draft.note)
    }
}
~~~

Yêu cầu AndroidX Lifecycle Compose cho `collectAsStateWithLifecycle` và UI toolkit tương ứng. Nếu người dùng đang sửa bản nháp, cần phân biệt **text chưa commit** trong input với **text đã lưu** từ database: có thể hiển thị chỉ báo “Đang lưu”, autosave có kiểm soát và khi process restart thì khôi phục từ revision đã commit. Không viết state UI lên database ở mọi frame/recomposition.

### 8.4. Điều hướng chưa có draftId thì sao?

Một màn hình “Tạo phiếu mới” chưa có ID bền vững cần tạo ID và bản ghi nháp **trước** khi cho nhập liệu có thể mất. Có thể:

1. Người dùng chọn “Tạo phiếu”.
2. Use case sinh ID ổn định (ví dụ UUID) và ghi bản ghi mặc định vào Room.
3. Sau khi commit thành công, điều hướng tới `draft/{draftId}`.
4. Mọi thay đổi tiếp theo ghi vào bản ghi này.
5. Khi cần dọn phiếu bỏ dở, dùng trạng thái DRAFT/CANCELLED và quy trình cleanup rõ, không xóa tùy ý dữ liệu chưa đồng bộ.

Điều này tránh “giá trị nằm trong ViewModel nhưng không có nơi để khôi phục” trước lần nhấn Lưu đầu tiên.

## 9. Mọi lần sửa không nhất thiết phải ghi ngay, nhưng phải có cam kết rõ

Autosave là một lựa chọn UX, không phải phép màu. Nếu debounce ghi sau 800 ms mà process bị kill ở 300 ms, phần text mới có thể mất. Nếu UI đã hiện “Đã lưu”, người dùng có lý do mong dữ liệu được commit.

| Chính sách | Ưu điểm | Rủi ro | Khi dùng |
| --- | --- | --- | --- |
| Chỉ lưu khi người dùng nhấn **Lưu** | Rõ ràng, ít ghi | Thay đổi chưa lưu có thể mất | Form có trạng thái “Chưa lưu”, cảnh báo khi rời màn hình |
| Autosave theo debounce | UX mượt, hạn chế số lần ghi | Có cửa sổ mất dữ liệu giữa lúc nhập và commit | Trạng thái “Đang lưu/Đã lưu” trung thực; có flush khi phù hợp nhưng không dựa vào callback cuối |
| Lưu theo sự kiện có ý nghĩa | Tách từng bước có commit rõ | Thiết kế UI phức tạp hơn | Tạo phiếu, thêm ảnh, xác nhận địa điểm |
| Lưu mọi ký tự ngay | Thu hẹp cửa sổ mất dữ liệu | Nhiều I/O, race giữa tác vụ, DB overhead | Dữ liệu rất quan trọng và giải pháp tối ưu/queue được kiểm chứng |

Nếu yêu cầu “không mất quá một ký tự nào kể cả khi máy mất điện ngay lập tức”, phải xác định **đảm bảo bền vững cụ thể** ở lớp storage, filesystem, transaction và thiết bị; không thể hứa chỉ dựa vào callback lifecycle.

### 9.1. Tránh race giữa các lần lưu

Giả sử người dùng nhập lần lượt revision 5 và 6; hai request ghi không được tuần tự hóa phù hợp có thể hoàn tất ngược thứ tự, khiến revision 5 ghi đè revision 6. Cần:

- Ghi theo một luồng/queue có thứ tự hoặc transaction/version check.
- Có revision/updatedAt và chính sách giải quyết xung đột.
- Không tự động lấy timestamp làm bằng chứng thứ tự chính xác tuyệt đối khi clock thay đổi.
- Xác minh UI chỉ báo đã lưu tương ứng revision nào.

Process death thường làm lộ lỗi này vì tiến trình mới phải đọc **giá trị thực trong database**, không còn state input trước đó để che sự sai khác.

## 10. Room, DataStore, file và URI: lưu gì ở đâu?

### 10.1. Room/SQLite cho dữ liệu nghiệp vụ có cấu trúc

Chọn Room khi dữ liệu có quan hệ/quan sát/cập nhật nhiều bản ghi: phiếu, ảnh liên kết, trạng thái đồng bộ, retry count, revision, account partition. Room hỗ trợ `Flow` để UI phản ánh data mới sau restart.

Cần có **migration strategy** khi schema đổi. Không dùng `fallbackToDestructiveMigration` một cách tùy tiện trong production chứa bản nháp chưa đồng bộ; phá dữ liệu có thể là mất nghiệp vụ không thể phục hồi.

### 10.2. DataStore cho cài đặt và dữ liệu nhỏ

DataStore phù hợp các giá trị như theme, sort order, công tắc preference được phép và một số thông tin cấu hình không có mô hình quan hệ phức tạp. Với Preferences DataStore:

~~~kotlin
val THEME_KEY = stringPreferencesKey("theme")

suspend fun saveTheme(store: DataStore<Preferences>, theme: String) {
    store.edit { prefs ->
        prefs[THEME_KEY] = theme
    }
}
~~~

Đoạn giả định đã cấu hình một instance DataStore duy nhất theo quy định thư viện và imports tương ứng. Không tạo nhiều DataStore instance cùng tác động một file không phù hợp contract. DataStore không thay thế bảng phiếu lớn với query lọc và transaction nhiều entity.

### 10.3. Tệp ảnh và bản ghi metadata

Với ảnh hiện trường, **file lớn nên nằm trong file storage**, còn Room lưu ID, đường dẫn nội bộ/URI được quản lý, checksum, trạng thái upload và quan hệ với phiếu. Cẩn trọng:

- Không coi `cacheDir` là nơi giữ ảnh không thể mất: OS có thể xóa cache.
- Khi ghi file có giá trị, dùng cơ chế ghi tạm và finalize/rename phù hợp, kiểm soát lỗi thiếu dung lượng và kiểm tra file hoàn chỉnh.
- Không có một transaction atomic tự động giữa SQLite và filesystem. Có thể xảy ra “DB ghi đã xong, file chưa hoàn tất” hoặc ngược lại; thiết kế trạng thái `PREPARING/READY` và bước đối soát orphan/partial file.
- Nếu ảnh được chọn từ provider ngoài qua `content://`, quyền đọc có thể chỉ tạm thời. Nếu cần dùng lại sau process death, **sao chép vào app-private storage** hoặc, với contract `ACTION_OPEN_DOCUMENT` phù hợp, xin persisted URI permission khi được cấp. Không giả định mọi URI từ photo picker đều hỗ trợ persisted grant như nhau.
- Đánh giá mã hóa và chính sách xóa dữ liệu theo mức độ nhạy cảm. Không ghi GPS, token hay đường dẫn chứa PII vào log debug chia sẻ công khai.

### 10.4. Credential/session không phải UI saved state

Không nhét access token/refresh token vào `SavedStateHandle`, `rememberSaveable` hoặc WorkManager `Data`. Với token cần tồn tại sau restart, sử dụng giải pháp lưu credential phù hợp (ví dụ quản lý khóa bằng Android Keystore kết hợp kho lưu được thiết kế để bảo vệ token) và tuân theo yêu cầu bảo mật ứng dụng. Phân biệt **token vẫn có trong storage** với **token còn hiệu lực**: phải kiểm tra expiry, revocation, account và quyền server khi chạy job.

## 11. WorkManager: khôi phục công việc, không khôi phục coroutine cũ

Một coroutine chạy trong `viewModelScope` hoặc `lifecycleScope` **không** tiếp tục sau process death. `WorkManager` cung cấp API cho công việc nền có thể hoãn, có điều kiện và cần tồn tại qua một số lần process restart, tùy giới hạn OS.

Một job nên mang **mô tả công việc**, không mang object đang sống:

~~~kotlin
private const val KEY_DRAFT_ID = "draftId"

fun enqueueDraftSync(context: Context, draftId: String) {
    val constraints = Constraints.Builder()
        .setRequiredNetworkType(NetworkType.CONNECTED)
        .build()

    val request = OneTimeWorkRequestBuilder<SyncDraftWorker>()
        .setInputData(workDataOf(KEY_DRAFT_ID to draftId))
        .setConstraints(constraints)
        .build()

    WorkManager.getInstance(context.applicationContext)
        .enqueueUniqueWork(
            "sync-draft-$draftId",
            ExistingWorkPolicy.KEEP,
            request
        )
}
~~~

Ví dụ dùng AndroidX WorkManager và giả định dự án có `SyncDraftWorker` là `CoroutineWorker` được tạo đúng cách bởi WorkManager/WorkerFactory. Tên request, kiểu work và chính sách `KEEP` đều cần đánh giá theo nghiệp vụ; **không phải lựa chọn vạn năng**.

**Tại sao chỉ truyền `draftId`?** Worker mới có thể đọc lại Room, tải credential hiện hành từ session service và kiểm tra trạng thái. Nếu đưa cả Activity, bitmap hoặc object repository vào input, dữ liệu không phù hợp contract serialize và không thể tạo lại sau process death.

### 11.1. Chính sách một job cho một phiếu

`ExistingWorkPolicy.KEEP` giúp tránh enqueue trùng một unique work đang tồn tại. Nhưng nếu user sửa phiếu trong khi worker đang chạy, một yêu cầu mới dùng `KEEP` có thể không được thêm; **không thể từ đó suy ra bản sửa mới chắc chắn sẽ được đồng bộ**.

Phương án thiết kế:

1. Mỗi bản ghi có `revision` và `syncState`.
2. Worker đọc revision mới nhất, tải revision đó, nhận phản hồi từ server.
3. Chỉ đánh dấu revision đã xác nhận thành công. Nếu revision trong DB tăng trong lúc gửi, để lại PENDING/RETRY cho vòng tiếp theo.
4. Có quy trình **reconciliation** quét các phiếu chưa đồng bộ và enqueue lại khi job kết thúc, khi app bắt đầu hoặc theo các trigger được hệ thống hỗ trợ.
5. Server xử lý request bằng **idempotency key** hoặc cơ chế đảm bảo không tạo duplicate theo contract.

Không mặc định dùng `REPLACE` cho mọi lần sửa vì hủy worker đang chạy có thể làm gián đoạn request sau khi server đã nhận dữ liệu. Phân biệt **hủy ở phía client** với **server chưa xử lý**.

### 11.2. Worker cần tái tạo dependency

Một Worker được tạo sau process restart **không thể dùng instance repository cũ**. Có thể lấy dependency từ graph ứng dụng được tạo lại thông qua WorkerFactory/DI tích hợp WorkManager. Tránh lưu global Activity context hay tham chiếu ViewModel vào singleton để Worker gọi.

Sườn xử lý nghiệp vụ:

~~~text
SyncDraftWorker.doWork()
  → đọc draftId từ inputData
  → lấy repository và session service của process mới
  → truy vấn Room theo draftId + account đang được phép
  → nếu đã SYNCED: return success
  → nếu thiếu quyền/token: đánh dấu WAITING_FOR_AUTH và có
      chính sách chờ người dùng đăng nhập; không retry vô hạn
  → nếu mất mạng/tạm lỗi: retry theo backoff phù hợp
  → gửi dữ liệu với idempotency key của operation/revision
  → nếu server xác nhận: cập nhật revision đã đồng bộ
  → nếu DB có revision mới: để PENDING và đối soát tiếp
~~~

Nhánh thiếu đăng nhập **không nên tự trả success rồi đánh mất cơ hội upload mãi mãi**. Dù worker kết thúc, bản ghi nghiệp vụ vẫn ở trạng thái được quét lại khi account hợp lệ, nếu policy cho phép.

### 11.3. Những bảo đảm WorkManager không cung cấp

- Không hứa chạy ngay khi người dùng bật mạng. OS có thể trì hoãn do pin, quota, trạng thái nền, constraints hoặc lịch thực thi.
- Không tự giữ Activity/Task/JS runtime đã chết.
- Không bảo đảm “exactly once” ở backend. Network có thể đứt sau khi server xử lý nhưng trước khi client nhận phản hồi; idempotency phía server là thiết yếu.
- Không xử lý thay logic tài khoản và quyền truy cập.
- Không tự động transaction hóa dữ liệu ở Room với lịch WorkManager enqueue.

Điểm cuối cùng đặc biệt quan trọng đối với process death xảy ra **giữa lúc lưu và xếp lịch**.

## 12. Cửa sổ lỗi giữa database commit và enqueue WorkManager

Xét hai thao tác:

~~~text
A: Room lưu F-204 với syncState=PENDING
B: WorkManager enqueue job sync F-204
~~~

**A và B không tự động là một transaction atomic xuyên hai database/hệ thống.**

Nếu app chết sau A nhưng trước B, **bản nháp đã lưu vẫn còn** nhưng không có work request nào được enqueue. Đây là rủi ro phổ biến nếu chỉ gọi WorkManager ngay sau nút Lưu rồi coi workflow đã bền vững.

Một mô hình phù hợp là **transactional outbox ở phạm vi nghiệp vụ**:

~~~mermaid
flowchart TD
    WRITE["Lưu phiếu + trạng thái PENDING trong một Room transaction"] --> COMMIT["Commit thành công"]
    COMMIT --> TRY["Thử enqueue WorkManager"]
    TRY --> RUN["Worker lấy trạng thái từ DB"]
    COMMIT --> KILL["Có thể bị kill trước khi enqueue"]
    KILL --> RESTART["Process/app được tạo lại"]
    RESTART --> SCAN["Reconcile: tìm phiếu PENDING/RETRY"]
    SCAN --> TRY
    RUN --> CHECK["Gửi revision + idempotency key"]
    CHECK --> UPDATE["Xác nhận và cập nhật trạng thái DB"]
~~~

Tư tưởng cốt lõi: **dữ liệu và ý định cần đồng bộ được ghi bền vững cùng nhau**, còn việc enqueue là một cơ chế *đánh thức* quá trình xử lý. Nếu mất cơ hội enqueue một lần, trạng thái PENDING vẫn giúp phát hiện lại.

### 12.1. Ví dụ transaction và reconciliation

Nếu dùng một bảng `drafts` và chuyển `syncState='PENDING'` ngay trong update note atomic, ý định cần đồng bộ đã gắn với bản ghi. Với nhiều bảng, dùng `RoomDatabase.withTransaction` để cập nhật chúng cùng nhau.

~~~kotlin
suspend fun persistDraftAndQueue(
    draftId: String,
    note: String
) {
    // Repository.saveNote thực hiện UPDATE atomic và đặt PENDING.
    repository.saveNote(draftId, note)

    // Đây là một bước riêng; process có thể chết giữa hai lệnh.
    enqueueDraftSync(appContext, draftId)
}

suspend fun reconcilePendingForCurrentAccount() {
    val accountId = session.requireCurrentAccountId()
    val ids = dao.findPendingIds(accountId)

    ids.forEach { id ->
        enqueueDraftSync(appContext, id)
    }
}
~~~

`repository`, `appContext`, `session` và `dao` là dependency được DI cung cấp trong một use case/service; đoạn này minh họa thứ tự, không phải code độc lập không cần class wrapper. **Không chạy thao tác quét/enqueue nặng trên main thread**; đặt vào coroutine dispatcher phù hợp.

Reconciliation nên chạy ở những thời điểm có ý nghĩa: sau startup khi app có session hợp lệ, sau logout/login nếu cần, sau đồng bộ hoàn tất, hoặc cơ chế periodic work phù hợp. **Không đợi duy nhất một callback lúc app bị hủy**, vì callback đó có thể không được gọi.

### 12.2. Cập nhật kết quả tránh ghi đè chỉnh sửa mới

Giả sử worker gửi revision 7, server trả thành công, nhưng trong lúc chờ người dùng đã sửa thành revision 8. Lệnh cập nhật:

~~~sql
UPDATE drafts
SET syncState = 'SYNCED'
WHERE draftId = :draftId
  AND accountId = :accountId
  AND revision = :sentRevision;
~~~

Chỉ đánh dấu SYNCED khi bản ghi hiện tại vẫn đúng revision đã gửi. Nếu cập nhật 0 dòng vì revision đã tăng, bản ghi vẫn pending cho lần đồng bộ tiếp theo. Tùy kiến trúc, cần thêm server revision/ETag và xử lý conflict khi có nhiều thiết bị cùng sửa.

Không dùng timestamp của máy khách làm cơ chế giải quyết tất cả xung đột: đồng hồ không đồng bộ và thứ tự request bất định có thể dẫn tới mất cập nhật.

## 13. Vòng đời tài khoản và quyền: khôi phục sai có thể lộ dữ liệu

Process death không chỉ làm mất object; nó còn buộc ứng dụng **xác định lại** danh tính người dùng và phạm vi dữ liệu khi tiến trình mới được tạo. Hai lỗi nghiêm trọng:

1. Màn hình khôi phục `draftId=F-204` rồi tải nội dung mà không lọc theo **account hiện hành**.
2. Worker được enqueue dưới tài khoản A, nhưng sau khi user chuyển sang B lại dùng token B để upload dữ liệu A.

Cần chính sách rõ:

| Tình huống | Hành vi được khuyến nghị |
| --- | --- |
| App khởi động, chưa có session hợp lệ | Hiển thị yêu cầu đăng nhập, không render dữ liệu account cũ khi chưa được phép |
| Session A còn hợp lệ | Query Room theo account/tenant đúng; backend vẫn authorize |
| Token hết hạn | Thực hiện auth refresh theo contract được phép; nếu không được, chuyển trạng thái WAITING_FOR_AUTH |
| Logout A | Clear UI state, hủy/khóa jobs A theo policy, xóa/revoke credential, thực thi chính sách giữ hoặc xóa bản nháp A |
| Login B | Không được tự ghép pending draft của A vào queue B |
| Account A đã bị thu hồi quyền trên server | Không dùng dữ liệu cache để bypass authorization; xử lý trạng thái bị từ chối |
| URI ảnh do app ngoài cung cấp hết quyền | Chuyển sang trạng thái cần chọn lại file hoặc dùng bản copy app-private đã lưu an toàn |

**Room không thay thế cơ chế bảo mật**: database local có thể cần mã hóa hoặc chính sách xóa/khóa phù hợp mức nhạy cảm; account partition chỉ giảm rủi ro truy vấn nhầm trong ứng dụng, không tự bảo vệ trước thiết bị bị xâm phạm hoặc backend lỗi ủy quyền.

### 13.1. State restoration không được tự động thực hiện lệnh nhạy cảm

Khi màn hình được tạo lại, việc dựng state UI không nên tự động lặp một lần **thanh toán, xóa, gửi biểu mẫu hay upload** chỉ vì lifecycle `onCreate` chạy lần nữa. Thao tác tạo side effect phải có **operation ID**, idempotency và trạng thái nghiệp vụ đã lưu. UI chỉ hiển thị trạng thái hiện tại và cho phép hành động phù hợp.

## 14. Tái tạo quyền Camera/Location/Storage sau process death

Ứng dụng dùng SDK gốc có thể giữ một `Camera` instance, location listener, Bluetooth callback hay `ContentResolver` connection trong RAM. Sau process death, không thể tiếp tục từ object đó.

### 14.1. Camera và vị trí

Khi process mới chạy:

- Đọc lại trạng thái quyền từ OS qua API phù hợp, **không dùng boolean cache** từ ViewModel cũ.
- Kiểm tra thiết bị/phần cứng và điều kiện foreground/background permission.
- Khởi tạo lại session/listener khi lifecycle owner đã sẵn sàng.
- Không tự bật camera/lấy vị trí trong background chỉ vì UI state cũ nói “đang chụp”.
- Nếu thao tác chưa hoàn thành, hiển thị trạng thái có thể tiếp tục hoặc yêu cầu người dùng thực hiện lại.

Ví dụ Activity Result callback chọn ảnh có thể được hệ thống kết nối lại nếu tuân thủ contract đăng ký và state restoration, nhưng **nội dung ảnh được chọn và việc lưu bền vững** vẫn là trách nhiệm của ứng dụng.

### 14.2. URI từ Storage Access Framework/Photo Picker

Một `Uri` trong saved state là **địa chỉ**, không tự bảo đảm quyền đọc file vẫn còn. Với dữ liệu dùng cho bản nháp dài hạn:

1. Kiểm tra loại picker và contract quyền URI.
2. Nếu được phép nhận persisted URI permission theo `ACTION_OPEN_DOCUMENT`, lưu quyền đúng cách.
3. Hoặc sao chép tệp đã chọn vào app-private storage và lưu metadata/checksum vào Room.
4. Sau restart, mở lại tệp, xác nhận tồn tại/đọc được; nếu không thì hiển thị lỗi có thể phục hồi.
5. Không lưu stream đang mở, file descriptor hoặc `Bitmap` lớn trong `SavedStateHandle`.

### 14.3. Dữ liệu offline và giới hạn bộ nhớ

Nếu ảnh ở cache hoặc repository giữ một `Bitmap` được decode mà chưa ghi file, process death làm mất phần dữ liệu chưa lưu. Khi UI báo “Đã thêm ảnh”, cần xác định rõ đó là **preview tạm thời** hay **tệp đã được lưu trong vùng bền vững**. Khi thiếu dung lượng/không thể commit file, phải báo lỗi thay vì chỉ giả định thành công vì preview đang hiển thị.

## 15. Khi nào dùng onSaveInstanceState và khi nào không?

`onSaveInstanceState(Bundle)` được thiết kế để lưu **trạng thái UI tạm thời** giúp hệ thống phục hồi Activity khi điều kiện lifecycle phù hợp.

~~~kotlin
class DraftActivity : AppCompatActivity() {
    companion object {
        private const val KEY_TAB = "selected_tab"
    }

    private var selectedTab: String = "details"

    override fun onCreate(savedInstanceState: Bundle?) {
        super.onCreate(savedInstanceState)

        selectedTab = savedInstanceState
            ?.getString(KEY_TAB)
            ?: "details"

        // draftId lấy từ Navigation/Intent; nội dung phiếu lấy từ Room.
    }

    override fun onSaveInstanceState(outState: Bundle) {
        outState.putString(KEY_TAB, selectedTab)
        super.onSaveInstanceState(outState)
    }
}
~~~

Mã chỉ minh họa việc lưu một **chuỗi nhỏ**; nếu UI dùng Compose và `rememberSaveable`, không nhất thiết phải tự viết callback này cho giá trị tương ứng.

Giới hạn:

- Callback không phải nơi phù hợp để commit ảnh, toàn bộ dữ liệu form hoặc giao dịch nghiệp vụ.
- Bundle đi qua cơ chế Android với giới hạn kích thước, cùng resource cho nhiều trạng thái; payload lớn có thể gây `TransactionTooLargeException`.
- Hệ thống có thể không lưu trạng thái khi Activity bị finish/đóng một cách có chủ đích; cũng không hứa gọi callback trước mọi kiểu crash/kill.
- Dữ liệu cập nhật khi Activity đã stopped có thể không có snapshot mới trước lúc process kết thúc.
- Đặt `onDestroy()` làm nơi “lưu cuối” là sai vì callback này có thể không chạy khi process bị giết.

**Dùng saved state cho “người dùng đang ở tab nào”, và dùng Room/file cho “phiếu khảo sát đã lưu có nội dung gì”.**

## 16. Phân biệt khôi phục UI với khôi phục luồng công việc

Một bug report thường viết “app mất state sau khi Android kill”. Cần hỏi “state nào?” trước khi sửa.

| Dấu hiệu | Tầng cần kiểm tra trước | Ví dụ |
| --- | --- | --- |
| Nội dung phiếu đã nhấn Lưu biến mất | Room transaction, file persistence, migration, account partition | DB chưa commit hoặc query sai account |
| Tab/mục chọn về mặc định | `rememberSaveable`/`SavedStateHandle`, navigation saved state | UI state không được lưu hoặc task không còn |
| UI hiện “Đang tải” mãi dù DB có dữ liệu | Flow subscription/exception handling, lifecycle collection | ViewModel mới không subscribe repository |
| Spinner tiếp tục từ trạng thái “Đang đồng bộ” sai | WorkManager state khác business sync state | `WorkInfo.SUCCEEDED` nhưng DB còn PENDING hoặc ngược lại |
| Ảnh preview biến mất | File chưa được copy khỏi cache/URI grant hết hiệu lực | Preview bitmap ở RAM chưa được persist |
| Đồng bộ bị lặp và tạo nhiều bản ghi server | Thiếu idempotency/server conflict policy | Request cũ thành công nhưng client không nhận response |
| Logout rồi mở lại thấy dữ liệu account trước | UI/saved state cache và repository không giới hạn account | ID được khôi phục nhưng chưa kiểm tra session |
| Chỉ lỗi khi OS kill, không lỗi khi rotate | Phụ thuộc singleton/ViewModel instance | Dữ liệu chưa được lưu bền vững |
| Force-stop rồi job không chạy như mong đợi | Semantics force-stop/OS scheduler | Test không đại diện system-initiated kill |
| Hệ thống mở app từ notification vào màn hình khác | Navigation/deep link/Intent contract | Không thể giả định back stack trước luôn tồn tại |

Một app khôi phục tốt không cần mô phỏng chính xác từng frame của phiên trước. Nó cần **khôi phục ý nghĩa nghiệp vụ**, ví dụ “phiếu F-204 còn nội dung đã lưu, quyền đúng và đồng bộ không trùng”, dù UI chọn lại một tab mặc định.

## 17. Thực hành kiểm thử system process death bằng ADB

Kiểm thử phải cố gắng tạo **process mới sau khi app đã background**, chứ không chỉ xoay màn hình hoặc gọi `ActivityScenario.recreate()`.

> Các lệnh dưới đây dành cho **thiết bị/emulator thử nghiệm** đã bật USB debugging. Thay application ID bằng package thực tế. Không chạy hành động phá dữ liệu trên thiết bị người dùng thật.

### 17.1. Kịch bản cơ bản

1. Cài bản debug trên emulator/thiết bị thử; mở ứng dụng.
2. Tạo phiếu thử `F-204`, nhập ghi chú và nhấn **Lưu**. Xác nhận UI chỉ báo database đã commit.
3. Ghi nhận `draftId`, timestamp và **PID process** của ứng dụng.
4. Chuyển app sang nền bằng Home, không nhấn Back/Finish vào màn hình.
5. Sử dụng `adb shell am kill <package>` để yêu cầu hệ thống giết **các process nền** của package thử; lệnh có thể không giết một process còn được coi là foreground.
6. Xác minh PID cũ không còn, sau đó quay lại ứng dụng qua Recents hoặc launcher tùy tình huống đang test.
7. Kiểm tra PID mới, điều hướng và dữ liệu Room được đọc lại, trạng thái session, ảnh và job đồng bộ.
8. Lặp lại với mạng offline, permission bị thu hồi và user đổi tài khoản.

Các lệnh minh họa (chọn đúng thiết bị khi có nhiều thiết bị kết nối):

~~~bash
adb devices -l
adb shell pidof -s com.example.fieldnotes
adb shell input keyevent KEYCODE_HOME
adb shell am kill com.example.fieldnotes
adb shell pidof -s com.example.fieldnotes
~~~

Nếu `pidof` vẫn trả PID, app có thể chưa đủ background hoặc được khởi chạy lại vì lý do khác; **không kết luận đã test process death thành công**. Trong trường hợp cần, dùng công cụ mô phỏng kết thúc process mà Android Studio cung cấp cho lifecycle testing phù hợp phiên bản, hoặc phương pháp điều khiển process có kiểm soát trên thiết bị thử. Quan trọng là **xác nhận process thực sự được tạo mới và saved task còn phù hợp kịch bản**.

### 17.2. Vì sao không thay bằng force-stop?

~~~bash
adb shell am force-stop com.example.fieldnotes
~~~

Lệnh trên hữu ích cho một **bài test khác**, nhưng force-stop đưa package vào trạng thái stopped và ảnh hưởng tới khởi chạy/background scheduling. Nó **không tương đương** với hệ thống thu hồi một process đang nền rồi khôi phục Activity/back stack khi người dùng quay lại.

Phân biệt:

- **`adb shell am kill ...`:** yêu cầu kill background process theo chính sách Activity Manager; xác minh bằng PID.
- **`adb shell am force-stop ...`:** kiểm thử hành vi sau force-stop, không dùng làm bằng chứng duy nhất cho system-initiated process death.
- **Developer options → Don't keep activities:** hữu ích để kiểm tra Activity recreation khi rời màn hình, nhưng **không chứng minh toàn process bị kill**.
- **`ActivityScenario.recreate()`:** kiểm tra việc tạo lại Activity, không thay test mất singleton/coroutine/process.
- **Crash chủ động hoặc `kill -9`:** kiểm tra abrupt death; khác lifecycle/saved-state snapshot bình thường và có thể không phục hồi navigation state như system kill.

### 17.3. Thu thập log đúng trọng tâm

Trong bản debug, có thể log những sự kiện không nhạy cảm:

~~~text
process_started pid=3812
draft_persisted draft=F-204 revision=8
app_backgrounded
process_started pid=4921
draft_loaded draft=F-204 revision=8
pending_sync_found count=1
sync_work_enqueued draft=F-204
~~~

Đây là **log minh họa**, không phải log thực từ một thiết bị cụ thể. Với app chứa PII, mã phiếu có thể cần thay bằng trace ID ngẫu nhiên/ẩn danh. Không log token, ảnh, vị trí chính xác hoặc toàn bộ nội dung ghi chú.

Cần chứng minh:

- PID thay đổi giữa hai lần chạy.
- Dữ liệu được tải **từ Room/files**, không phải log “singleton vẫn còn”.
- Hệ thống vẫn xử lý lỗi session/file/permission.
- UI hiển thị trạng thái save/sync thực tế.
- Không tạo duplicate trên backend khi retry.

## 18. Kiểm thử tự động và ma trận rủi ro

### 18.1. Unit test và integration test

Một số contract có thể kiểm tra tự động mà **không cần thật sự kill process**:

| Contract | Test phù hợp | Kết quả cần chứng minh |
| --- | --- | --- |
| `DraftDao.updateNote` | Room test với database thử, có transaction | Revision tăng và trạng thái PENDING được commit |
| `DraftRepository.observeDraftForAccount` | Unit/integration test | Không trả dữ liệu tài khoản khác |
| Session thay đổi | ViewModel/Flow test | UI không tiếp tục hiển thị dữ liệu account cũ |
| Reconciliation | Fake WorkManager adapter và DAO test | Pending ID được xếp lịch lại khi job ban đầu không được tạo |
| Retry/idempotency | Fake backend + use case test | Không tạo duplicate dù phản hồi mạng bị mất |
| File attachment recovery | Instrumented test trên app-private storage | File đã finalize còn đọc được sau khởi tạo repository mới |
| UI saved state | Activity/Compose state restoration test | Tab/filter nhỏ có thể phục hồi khi saved state hợp lệ |
| Migration Room | Migration test trên schema/fixtures cũ | Dữ liệu phiếu vẫn còn sau nâng phiên bản app |

**Chú ý:** test sử dụng Room **in-memory database** không chứng minh persistence qua process death vì database này cũng nằm trong RAM. Phải dùng database file thực hoặc fixture trên storage phù hợp khi kiểm tra khôi phục.

### 18.2. Ma trận thủ công tối thiểu

| Trường hợp | Điều kiện bắt đầu | Kỳ vọng khi mở lại |
| --- | --- | --- |
| Rotate | Phiếu F-204 đã lưu; UI đang ở tab ảnh | ViewModel/state UI hoạt động theo contract; Room không mất |
| Background → system process kill | Phiếu đã lưu, còn task | Process/PID mới; nội dung phiếu được load lại từ Room |
| Kill trước autosave commit | Người dùng vừa gõ nhưng chưa xác nhận lưu | Chỉ phần đã commit được bảo đảm; UI không nói sai “đã lưu” |
| Kill sau DB commit nhưng trước enqueue | Bản ghi PENDING đã tồn tại | Reconciliation tìm lại và xếp lịch đồng bộ |
| Kill khi Worker gửi request | Backend có thể đã nhận dữ liệu | Retry an toàn nhờ idempotency key/revision |
| Logout A → login B | Trên máy còn bản nháp A | Không hiển thị/gửi nhầm dữ liệu A |
| URI ảnh mất quyền | Attachment chỉ là external URI | UI báo cần cấp quyền/chọn lại hoặc dùng copy app-private |
| Low disk/storage error | Ghi phiếu/ảnh gặp lỗi | Không báo “Đã lưu” nếu commit thất bại |
| App upgrade | DB schema cũ có bản nháp | Migration không làm mất dữ liệu |
| Force-stop | Người dùng chủ động force-stop | Kiểm tra điều kiện khởi chạy lại và scheduler riêng, không gộp với system kill |
| Reboot | Có phiếu PENDING | Dữ liệu local còn; công việc được đối soát theo policy sau khi app/OS cho phép |
| Clear data/uninstall | App data bị xóa | App xử lý như cài mới hoặc khôi phục từ backend/backup nếu có |

### 18.3. Tiêu chí đạt cho tính năng lưu offline

Một feature có thể coi là đạt mức khôi phục tối thiểu khi:

1. App chỉ hiển thị **“Đã lưu ngoại tuyến”** sau khi ghi dữ liệu nghiệp vụ quan trọng thành công.
2. Sau khi xác nhận process được tạo mới, bản nháp đã commit vẫn xuất hiện với nội dung và account đúng.
3. Khi không có saved UI snapshot, app vẫn **tải lại dữ liệu nghiệp vụ từ repository** và cho người dùng tiếp tục.
4. Ảnh đính kèm được quản lý trong file storage hoặc URI grant có contract rõ; không phụ thuộc preview RAM.
5. Phiếu PENDING được đối soát ngay cả khi enqueue job trước đó chưa xảy ra.
6. Retry mạng không tạo bản ghi server trùng và không đánh dấu revision mới là đã đồng bộ trước khi server xác nhận.
7. Không lộ dữ liệu qua logout/account switch, log hoặc thao tác với permission cũ.
8. Có test migration và build Release trên thiết bị đại diện ngoài test debug.

## 19. Lỗi thiết kế thường gặp và cách sửa

| Mẫu sai | Vì sao lỗi sau process death | Cách sửa |
| --- | --- | --- |
| Singleton `object DraftCache` giữ toàn bộ phiếu | Process mới tạo cache rỗng | Room là source of truth; cache chỉ tối ưu |
| Chỉ lưu form trong `ViewModel` | ViewModel instance không sống qua process death | Commit draft đúng thời điểm; ViewModel đọc lại DB |
| Dùng `rememberSaveable` chứa toàn bộ phiếu/bitmap | Saved-state Bundle có giới hạn, không bền vững | Chỉ lưu ID/tab/filter nhỏ; dữ liệu chính vào Room/file |
| Cập nhật text rồi đợi `onDestroy` để save | `onDestroy` có thể không chạy | Lưu ở thao tác nghiệp vụ/autosave có xác nhận |
| Lưu qua `onSaveInstanceState` rồi hiện “đã lưu” | Saved snapshot không được bảo đảm cho mọi loại death | Persist trong database trước khi xác nhận |
| Enqueue WorkManager nhưng chưa commit bản nháp | Worker được tạo lại không tìm thấy dữ liệu | Commit bản ghi PENDING rồi enqueue, thêm đối soát |
| Commit xong là tin chắc Worker đã enqueue | Crash có thể xảy ra giữa commit và enqueue | Transactional outbox theo trạng thái nghiệp vụ |
| Worker giữ Activity/ViewModel qua singleton | RAM/process mới không giữ object cũ, dễ rò rỉ | Dependency graph mới + draft ID + repository |
| Dùng `KEEP` rồi nghĩ mọi chỉnh sửa mới đều được gửi | Có thể bỏ sót revision mới khi worker đang chạy | So revision và reconcile pending |
| Worker cứ retry mãi khi user logout | Credential/permission không còn | WAITING_FOR_AUTH, chính sách hủy/khôi phục rõ |
| Lưu đường dẫn ảnh cache và coi vĩnh viễn | OS có thể dọn cache | Copy app-private files và metadata |
| Lưu mỗi URI nhưng không quản lý quyền | URI grant có thể hết hạn | Persist permission khi contract cho phép hoặc copy file |
| ViewModel khôi phục ID rồi tải không lọc account | Dễ hiển thị dữ liệu user cũ | Query phân vùng tài khoản + server auth |
| Kiểm thử bằng force-stop rồi kết luận system kill không restore | Hai tình huống có semantics khác nhau | Background `am kill`/PID và test force-stop riêng |
| Unit test Room in-memory để chứng minh persistence | In-memory DB mất theo process | Instrumented test với file database |
| Xem `WorkInfo.SUCCEEDED` là đủ chứng minh server đã đồng bộ | Worker có thể return success sai, DB/server khác state | Kiểm tra business state và response/revision |

## 20. Bài tập thực hành

### Bài A — Phân loại state

Ứng dụng có các dữ liệu: (1) tab đang mở, (2) ghi chú phiếu chưa nhấn Lưu, (3) ghi chú đã Lưu, (4) ảnh khảo sát chưa được copy từ picker, (5) ảnh đã lưu app-private, (6) token xác thực, (7) ID phiếu cần đồng bộ. Hãy đề xuất cơ chế lưu phù hợp cho từng mục và giải thích loại nào cần đảm bảo qua process death.

### Bài B — Dự đoán hành vi

Một Activity sử dụng ViewModel với `var draftText = "..."` và `rememberSaveable { mutableStateOf("details") }` cho tab. Chưa có Room. Sau khi chuyển app sang nền, Android kết thúc process và khôi phục task với saved state hợp lệ. Những phần nào **có thể** được khôi phục? Phần nào **chắc chắn không nên coi là đã lưu bền vững**?

### Bài C — Thiết kế quy trình lưu phiếu

Hãy mô tả các bước từ lúc người dùng bấm “Lưu” tới lúc UI hiển thị “Đã lưu ngoại tuyến”, sau đó app bị kill và mở lại. Nêu cách xử lý trường hợp Room ghi lỗi thiếu dung lượng và trường hợp người dùng logout trước khi quay lại.

### Bài D — Cửa sổ commit/enqueue

Nhóm gọi `dao.upsert(draft)` rồi `WorkManager.enqueue(request)`. Process bị kill đúng giữa hai bước, khiến không có request trong WorkManager. Hãy sửa thiết kế để lúc app mở lại không bỏ sót phiếu PENDING. Có cần tạo job mới ở `onDestroy` không?

### Bài E — Đồng bộ revision

Worker đọc revision 4 và gửi tới server; người dùng kịp sửa phiếu thành revision 5; server xác nhận revision 4. Nếu worker chỉ `UPDATE drafts SET syncState='SYNCED' WHERE draftId=:id`, sẽ xảy ra rủi ro gì? Đề xuất điều kiện cập nhật an toàn.

### Bài F — Quyền truy cập ảnh

Phiếu có URI ảnh từ một ứng dụng quản lý tệp bên ngoài. Sau process death, URI vẫn được khôi phục qua SavedStateHandle nhưng mở stream bị `SecurityException`. Vì sao URI còn không đồng nghĩa quyền còn? Đề xuất hai phương án lưu ảnh để dùng dài hạn.

### Bài G — Kịch bản ADB

Hãy viết quy trình xác minh Android system process death bằng thao tác đưa app xuống nền, `adb shell am kill`, kiểm tra PID và mở lại. Giải thích vì sao `ActivityScenario.recreate()`, “Don't keep activities” và `am force-stop` không phải các bài test tương đương.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** (1) `SavedStateHandle`/`rememberSaveable`; (2) nếu chưa cam kết lưu thì phải có cảnh báo/chiến lược autosave, nếu phải giữ thì đưa vào Room; (3) Room; (4) copy vào file bền vững hoặc quản lý URI grant hợp lệ; (5) file+metadata Room; (6) kho credential được bảo vệ; (7) ID và trạng thái PENDING trong Room, WorkManager chỉ nhận mô tả công việc.
- **B:** Tab `rememberSaveable` có thể được phục hồi nhờ saved state hợp lệ. ViewModel cũ và text chỉ ở RAM không sống qua process death. Nếu text không được lưu bền vững, app không nên hứa “đã lưu”; khôi phục UI snapshot không thay Room.
- **C:** Ghi transaction, xác nhận thành công rồi mới báo “đã lưu”, điều hướng theo ID; khi tạo process mới đọc DB/session. Nếu storage lỗi, hiển thị “Lưu thất bại”, cho phép retry; khi logout phải áp policy bảo vệ/xóa/khóa data theo account.
- **D:** Trạng thái PENDING là nguồn sự thật trong DB; reconciliation quét và enqueue lại khi startup/login/trigger phù hợp. `onDestroy` không bảo đảm được gọi và không giải quyết race.
- **E:** Revision 5 có thể bị đánh dấu SYNCED dù server mới biết revision 4. Dùng `WHERE draftId=:id AND accountId=:accountId AND revision=:sentRevision`, giữ PENDING khi revision thay đổi và gửi tiếp bản mới.
- **F:** URI và quyền truy cập có vòng đời/contract khác nhau. Có thể sao chép file vào app-private storage, hoặc dùng SAF `ACTION_OPEN_DOCUMENT` và persisted permission nếu provider/contract cho phép.
- **G:** Dùng Home, yêu cầu kill background, xác nhận PID thay đổi, mở lại task và kiểm tra dữ liệu bền vững; rotate/recreate chỉ thử Activity, còn force-stop có trạng thái package/scheduler khác system-initiated process death.

</details>

## 21. Checklist review trước phát hành

**Dữ liệu và vòng đời**

- [ ] Tất cả thông tin người dùng đã được thông báo là “đã lưu” đều có nơi lưu bền vững.
- [ ] `ViewModel`/singleton/Compose `remember` không phải bản duy nhất của phiếu hoặc ảnh quan trọng.
- [ ] `SavedStateHandle`/`rememberSaveable` chỉ giữ state nhỏ và không được xem như storage dài hạn.
- [ ] Màn hình có thể khởi tạo từ ID rồi tải Room/file dù process mới và singleton rỗng.
- [ ] Có trạng thái Loading/NotFound/LoginRequired/Error khác biệt, không để UI trắng khi DB chưa sẵn sàng.
- [ ] Không dựa vào `onDestroy`/`onStop` làm thời điểm duy nhất để commit nghiệp vụ.

**Lưu trữ và quyền**

- [ ] Room có migration, transaction và xử lý lỗi I/O/thiếu dung lượng.
- [ ] File ảnh được finalize an toàn; URI ngoài có persisted grant đúng contract hoặc bản sao app-private.
- [ ] Dữ liệu nhạy cảm và credential được bảo vệ; account switch/logout không rò dữ liệu.
- [ ] API camera/vị trí và permission được kiểm tra lại khi cần, không dùng object SDK từ process cũ.

**Công việc nền và mạng**

- [ ] WorkManager input chỉ chứa ID/primitive nhỏ, không chứa token hoặc Activity.
- [ ] Dữ liệu PENDING tồn tại bền vững và có reconciliation nếu chết giữa commit/enqueue.
- [ ] Worker tái tạo dependency, kiểm tra session hiện hành và phân biệt retryable/permanent/auth errors.
- [ ] Có idempotency key và kiểm tra revision để không tạo trùng/ghi đè kết quả mới.
- [ ] Không hứa chạy ngay khi mạng có lại; trạng thái job và trạng thái nghiệp vụ được phân biệt.

**Kiểm thử**

- [ ] Đã xác minh process/PID thực sự đổi sau background kill và dữ liệu vẫn được tải lại.
- [ ] Có test riêng cho rotate, Back/finish, task removal, force-stop, reboot và clear data khi liên quan.
- [ ] Test offline → online, logout/login, permission revoke, storage failure và database migration.
- [ ] Test file-backed database, không chỉ in-memory DAO.
- [ ] Bản Release trên thiết bị thật có hành vi khôi phục đúng, crash log được thu thập an toàn.

## 22. Tổng kết

- **Process death xóa sạch trạng thái trong RAM**, gồm ViewModel, singleton, coroutine và object SDK. Android có thể khôi phục task/UI trong một số điều kiện, nhưng không hồi sinh các instance cũ.
- **`rememberSaveable` và `SavedStateHandle` dành cho state UI nhỏ**, phụ thuộc việc hệ thống giữ saved state của màn hình. Không dùng chúng thay Room/file cho bản nháp đã cam kết lưu.
- **Room là nguồn sự thật** cho dữ liệu nghiệp vụ có cấu trúc; file storage bảo vệ ảnh/tài liệu, DataStore phù hợp cài đặt nhỏ và kho credential phù hợp dành cho thông tin xác thực.
- **Khôi phục bằng ID và đọc lại repository**, không cố giữ toàn bộ object qua process death. Luồng dữ liệu từ Room giúp ViewModel và UI mới phản ánh trạng thái đã commit.
- **WorkManager giúp tiếp tục công việc có thể hoãn**, nhưng job phải chỉ mang mô tả nhỏ và vẫn cần outbox/reconciliation, idempotency và kiểm tra tài khoản.
- **Kiểm thử đúng loại kết thúc** là điều bắt buộc: system process kill khi background khác force-stop, đổi cấu hình và xóa dữ liệu.

Một ứng dụng Android được thiết kế đúng vòng đời không hứa giữ lại mọi thứ trong bộ nhớ. Nó **biết dữ liệu nào đáng giữ, xác nhận khi dữ liệu đã lưu thật, và có thể dựng lại trải nghiệm an toàn từ nguồn bền vững sau khi Android tạo tiến trình hoàn toàn mới**.

## Tài liệu tham khảo chính thức

- Android Developers — [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
- Android Developers — [ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel).
- Android Developers — [SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate).
- Android Developers — [Save UI state in Compose](https://developer.android.com/develop/ui/compose/state-saving).
- Android Developers — [Activity lifecycle](https://developer.android.com/guide/components/activities/activity-lifecycle).
- Android Developers — [Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle).
- Android Developers — [Room persistence library](https://developer.android.com/training/data-storage/room).
- Android Developers — [DataStore](https://developer.android.com/topic/libraries/architecture/datastore).
- Android Developers — [App-specific storage](https://developer.android.com/training/data-storage/app-specific).
- Android Developers — [Storage Access Framework](https://developer.android.com/guide/topics/providers/document-provider).
- Android Developers — [WorkManager persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Android Developers — [WorkManager unique work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
- Android Developers — [Android Keystore system](https://developer.android.com/privacy-and-security/keystore).
- Android Developers — [Test your app's activities](https://developer.android.com/guide/components/activities/testing).
