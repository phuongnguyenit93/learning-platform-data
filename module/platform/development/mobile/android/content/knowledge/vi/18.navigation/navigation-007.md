# Khôi phục ngăn xếp bằng rememberNavBackStack và kiểm tra lại quyền mở ghi chú

## Mục tiêu bài học

Trong ứng dụng **Android viết bằng Kotlin và Jetpack Compose**, người dùng có thể mở một ghi chú, chuyển ứng dụng xuống nền, xoay màn hình hoặc quay lại sau khi tiến trình bị hệ thống kết thúc. Ứng dụng cần đưa họ về đúng vị trí điều hướng. Tuy nhiên, **vị trí đã lưu không chứng minh quyền truy cập hiện tại**: trong lúc ứng dụng ở nền, người dùng có thể đăng xuất, đổi tài khoản, ghi chú bị xóa hoặc quyền chia sẻ bị thu hồi.

Bài học thuộc chương **Điều hướng** hướng dẫn phối hợp hai việc độc lập:

1. **Khôi phục ngăn xếp** bằng **rememberNavBackStack** của **Navigation 3**, với các **NavKey** nhỏ và có thể tuần tự hóa.
2. **Kiểm tra lại quyền mở ghi chú** tại màn hình đích, dựa trên phiên đăng nhập, bản ghi hiện hành và chính sách truy cập, **trước khi render nội dung riêng tư**.

Tình huống xuyên suốt là ứng dụng ghi chú offline-first sử dụng **Jetpack Compose**, **ViewModel/StateFlow**, **Room** và **WorkManager** để đồng bộ khi có mạng. Việc kiểm thử bao gồm Activity recreation, process death, thao tác Back, đổi tài khoản, thu hồi quyền và deep link. Dù luồng điều hướng vẫn phải hoạt động ổn định sau nâng cấp ứng dụng qua Google Play, không nên coi saved state là kho dữ liệu bảo mật bền vững.

Sau bài, bạn sẽ có thể:

- Mô tả vai trò **NavKey**, **NavBackStack**, **NavEntry**, **NavDisplay**, **entryProvider** và **rememberNavBackStack**.
- Thiết kế route **@Serializable** chỉ mang **noteId**, không mang toàn bộ ghi chú hay cờ **canRead**.
- Phân biệt khôi phục sau recomposition, configuration change và process death có saved state.
- Dùng một **access gate** với trạng thái Checking, Allowed, SignInRequired, DeniedOrMissing và CannotVerifyOffline.
- Tách việc cấp quyền tại **repository/backend** khỏi phần hiển thị tại Compose.
- Xử lý trạng thái cũ khi session đổi hoặc permission bị revoke, kể cả khi route vẫn còn trong stack.
- Kiểm thử cả **khôi phục navigation** lẫn **khôi phục quyền**, vì đây là hai loại hành vi khác nhau.

> **Giả định:** Bài minh họa một hệ thống ghi chú có tài khoản cá nhân và tính năng chia sẻ. Quyền mở ghi chú là **quy tắc theo user/note**, không phải Android runtime permission như camera. Các API repository, Session và AccessPolicy là mô hình học tập; khi triển khai thật phải theo contract backend và chính sách offline của sản phẩm. Không có SPECIAL_NOTE hoặc bộ dữ kiện thực hành riêng được giao.

## 1. Vấn đề: trở lại đúng route nhưng không còn quyền

Giả sử trước khi ứng dụng xuống nền, back stack có hai khóa:

~~~text
[NotesHome, NoteDetails(noteId = 42)]
                       ↑ màn hình hiện tại
~~~

Người dùng A được chia sẻ ghi chú 42. Trong thời gian app ở nền, chủ sở hữu thu hồi quyền chia sẻ. Android sau đó khôi phục trạng thái Activity. Nếu NavBackStack được restore đúng, khóa **NoteDetails(42)** xuất hiện trở lại; nhưng **A không còn quyền đọc nội dung**.

Cần trả lời hai câu hỏi khác nhau:

| Câu hỏi | Nguồn thông tin đúng | Có thể suy ra từ NavKey không? |
|---|---|---|
| Trước khi app bị gián đoạn, đang ở màn hình nào? | Saved navigation state | Có |
| Đích đang được yêu cầu mở mang ID nào? | Route **NoteDetails(42)** | Có |
| Ghi chú có còn tồn tại? | Room/backend repository | Không |
| Ai đang đăng nhập? | Session repository | Không |
| Người đó có quyền đọc ghi chú 42 hiện tại? | AccessPolicy/backend | Không |
| Khi offline có được phép xem cache không? | Chính sách offline đã xác định | Không |
| Nội dung cần hiển thị mới nhất là gì? | Dữ liệu được cho phép từ repository | Không |

**Route là yêu cầu truy cập, không phải giấy phép truy cập.** Navigation 3 chỉ nên khôi phục ID và vị trí. Màn hình đích phải ra quyết định dựa trên dữ liệu và quyền hiện hành.

~~~mermaid
flowchart TD
    RESTORE["rememberNavBackStack<br/>khôi phục NoteDetails(42)"] --> GATE["Cổng kiểm tra quyền"]
    GATE --> SESSION["Phiên tài khoản hiện tại"]
    GATE --> NOTE["Bản ghi hiện hành"]
    GATE --> PERM["Chính sách đọc hiện hành"]
    SESSION --> D{"Đủ bằng chứng để cho đọc?"}
    NOTE --> D
    PERM --> D
    D -->|Có| CONTENT["Render nội dung ghi chú"]
    D -->|Không| DENIED["Không thể mở ghi chú"]
    D -->|Chưa rõ| CHECKING["Checking / chưa thể xác minh"]
~~~

Không được hiển thị nội dung của user A trong một vài khung hình rồi mới ẩn đi sau khi API báo Denied. Với dữ liệu riêng tư, trạng thái đầu tiên của màn hình phục hồi nên là **Checking**, không phải một object Allowed được lưu từ lần trước.

## 2. Các khái niệm chính của Navigation 3

**Navigation 3** là cách tiếp cận ứng dụng trực tiếp sở hữu một danh sách khóa đại diện cho các đích. Nó khác với cách sử dụng **NavController/NavHost** thường gặp ở Navigation 2.

| Thành phần | Nhiệm vụ | Ví dụ |
|---|---|---|
| **NavKey** | Marker interface của khóa điều hướng | NotesHome; NoteDetails(42) |
| **@Serializable** | Cho phép lưu/khôi phục dữ liệu của khóa | Annotation trên từng data object/class |
| **NavBackStack** | Danh sách khóa có thể thay đổi, được Compose quan sát | Stack chứa Home và Details |
| **rememberNavBackStack** | Tạo và nhớ một back stack có thể được lưu | rememberNavBackStack(NotesHome) |
| **NavEntry** | Ghép một khóa với nội dung Composable | NoteDetails → ProtectedNoteRoute |
| **NavDisplay** | Quan sát stack và render các entry tương ứng | Nội dung tại Activity |
| **entryProvider** | Hàm hoặc DSL biến key thành NavEntry | when(key) hoặc entry<Route> |
| **onBack** | Phản hồi thao tác Back | Pop key đỉnh khi còn trang trước |
| **NavEntryDecorator** | Thêm saveable state hoặc ViewModel store cho entry | rememberSaveableStateHolderNavEntryDecorator |

**Quy ước trong bài:** Khi viết **A → B**, ở phần navigation nghĩa là A dẫn đến B khi push một key mới; không nhầm với đồ thị dependency module của Gradle.

**NavBackStack** là một danh sách key và tích hợp với snapshot state của Compose. Khi code **add** hoặc **removeLastOrNull**, NavDisplay thấy sự thay đổi để cập nhật nội dung. Lúc render, nó ánh xạ key sang một **NavEntry**, không mang cả object ViewModel/Room trong danh sách khóa.

### Khác với Navigation 2

Trong codebase sử dụng Navigation 2, bạn có thể gặp **navController.navigate(route)** và **NavHost**. Khi dùng Navigation 3, mẫu cơ bản là **backStack.add(key)** và **NavDisplay(backStack = backStack)**. Không ghép hai mẫu như thể chúng cùng quản lý một back stack mà không có thiết kế migration/interop.

Tài liệu Navigation 3 có thể thêm các API mới theo phiên bản. Trong bài dùng các API cốt lõi được Android Developers mô tả: **rememberNavBackStack**, **NavKey** và **NavDisplay**. Nên kiểm tra dependency và chữ ký API của phiên bản thực tế khi build.

## 3. Chuẩn bị dependency và khóa điều hướng

Dự án cần thư viện **AndroidX Navigation 3 runtime/UI** và plugin **Kotlin serialization**. Các thư viện Compose/Lifecycle được chọn tương thích với cấu hình Android của dự án.

Ví dụ dùng **version catalog** ở Gradle Kotlin DSL:

~~~kotlin
plugins {
    // Các plugin Android, Kotlin, Compose do dự án cấu hình.
    alias(libs.plugins.kotlin.serialization)
}

dependencies {
    implementation(libs.androidx.navigation3.runtime)
    implementation(libs.androidx.navigation3.ui)

    // Nếu muốn ViewModel được scope theo từng NavEntry:
    implementation(libs.androidx.lifecycle.viewmodel.navigation3)
}
~~~

Các alias **libs.\*** chỉ là **ví dụ**, không tự tồn tại nếu dự án chưa khai báo trong version catalog. Đây không phải nguyên file Gradle sẵn sàng build. Cần kiểm tra phiên bản Navigation 3, Kotlin serialization, Compose, Lifecycle và SDK đang dùng theo tài liệu tương ứng.

Tạo hai key trong module điều hướng:

~~~kotlin
import androidx.navigation3.runtime.NavKey
import kotlinx.serialization.Serializable

@Serializable
data object NotesHome : NavKey

@Serializable
data class NoteDetails(
    val noteId: Long
) : NavKey
~~~

**Vì sao chỉ có noteId?**

- ID nhỏ, tuần tự hóa dễ, ít thay đổi khi cấu trúc ghi chú thay đổi.
- Khi restore, repository có thể tải lại nội dung và quyền.
- Không tạo một snapshot tiêu đề/nội dung đã cũ trong route.
- Không đặt token truy cập hoặc dữ liệu nhạy cảm vào saved state.

Mẫu **không nên dùng**:

~~~kotlin
@Serializable
data class UnsafeNoteDetails(
    val noteId: Long,
    val title: String,
    val body: String,
    val canRead: Boolean
) : NavKey
~~~

**canRead** chỉ đúng với một thời điểm và một tài khoản. **body** có thể chứa dữ liệu riêng tư. Khôi phục object này khiến code dễ suy diễn rằng quyền và nội dung vẫn như cũ, đồng thời tạo saved state lớn không cần thiết.

### Khi key chứa kiểu phức tạp

rememberNavBackStack trên Android hỗ trợ các khóa **@Serializable NavKey** phù hợp với cơ chế serialization hiện hành. Với kiểu key đa hình mở, module dùng nhiều subtype từ thư viện khác hoặc dự án đa nền tảng, có thể cần **SavedStateConfiguration/SerializersModule** đăng ký serializer rõ ràng. Đừng mặc định mọi object Kotlin đều save/restore được.

### Route ID chưa phải authorization

Nếu deep link cung cấp ID 42 hoặc người dùng tìm thấy một ID hợp lệ, điều đó chỉ cho phép **yêu cầu kiểm tra ghi chú 42**. Không có quy tắc bảo mật nào nói “ID hợp lệ nên được xem”.

## 4. Ví dụ NavDisplay với rememberNavBackStack

Để không trộn navigation với tầng dữ liệu, thiết kế **NotesNavigation** nhận hai slot nội dung. Slot danh sách phát sự kiện mở ghi chú; slot chi tiết phải dùng màn hình có cổng kiểm tra quyền.

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.navigation3.runtime.NavEntry
import androidx.navigation3.runtime.rememberNavBackStack
import androidx.navigation3.ui.NavDisplay

@Composable
fun NotesNavigation(
    listContent: @Composable ((Long) -> Unit) -> Unit,
    detailContent: @Composable (Long, () -> Unit) -> Unit
) {
    val backStack = rememberNavBackStack(NotesHome)

    NavDisplay(
        backStack = backStack,
        onBack = {
            if (backStack.size > 1) {
                backStack.removeLastOrNull()
            }
        },
        entryProvider = { key ->
            when (key) {
                NotesHome -> NavEntry(key) {
                    listContent { id ->
                        if (id > 0L) {
                            val target = NoteDetails(id)
                            if (backStack.lastOrNull() != target) {
                                backStack.add(target)
                            }
                        }
                    }
                }

                is NoteDetails -> NavEntry(key) {
                    detailContent(key.noteId) {
                        if (backStack.size > 1) {
                            backStack.removeLastOrNull()
                        }
                    }
                }

                else -> error(
                    "Không có NavEntry cho route: " + key
                )
            }
        }
    )
}
~~~

**Những gì code bảo đảm:**

1. **NotesHome** là khóa đầu khi không có saved state hợp lệ.
2. Chọn note ID 42 thêm **NoteDetails(42)** ở đỉnh.
3. **NavDisplay** hiển thị composable mà **entryProvider** tạo cho key.
4. Back pop key đỉnh, quay về NotesHome.
5. Trong trường hợp lưu/khôi phục hợp lệ, NoteDetails(42) có thể xuất hiện trở lại.
6. Nội dung chi tiết được giao cho **detailContent**; nó **không được render trực tiếp NoteEntity chưa kiểm quyền**.

Các điều kiện như **id > 0** và tránh push hai key giống nhau ngay trên đỉnh là chính sách đơn giản của ví dụ. Nếu ứng dụng có luồng mở lặp, nhiều stack hoặc nhiều entry có cùng note ID, cần chiến lược định danh entry riêng để không gắn nhầm state.

**else → error(...)** phù hợp khi phát triển để phát hiện key chưa xử lý. Bản phát hành thực tế cần một chính sách tương thích khi nâng cấp ứng dụng làm route cũ không còn tồn tại, thay vì luôn crash với restored key không nhận dạng được.

### Chuỗi thao tác

~~~text
Bắt đầu:            [NotesHome]
Mở ghi chú 42:       [NotesHome, NoteDetails(42)]
Back:                [NotesHome]
Mở ghi chú 73:       [NotesHome, NoteDetails(73)]
~~~

Với Navigation 3, ứng dụng sở hữu back stack, nên cũng chịu trách nhiệm không pop mất root ngoài ý định và xác định khi nào có thể thêm một key mới.

## 5. Khôi phục trạng thái hoạt động trong trường hợp nào?

**rememberNavBackStack** được thiết kế để giữ stack qua configuration changes và process death **khi Android có saved state hợp lệ**. Nhưng không nên diễn giải thành “bất cứ khi nào app bị giết đều khôi phục được”.

| Tình huống | Hành vi mong đợi | Lưu ý |
|---|---|---|
| **Recomposition** | Cùng stack được dùng lại | Không tạo mutable list mới trên mỗi lần chạy Composable |
| **Xoay màn hình / configuration change** | Khôi phục key khi Activity recreate | Kiểm tra lại dữ liệu và quyền |
| **Process death do hệ thống sau khi state đã được lưu** | Route có thể được restore | Cổng kiểm tra quyền phải hoạt động từ đầu |
| **Logout / đổi tài khoản** | Không được hiển thị nội dung tài khoản cũ | Thường reset navigation và sensitive state |
| **Force-stop, clear data, task mới hoàn toàn** | Không có bảo đảm dùng lại saved stack cũ | Từ đích gốc nếu không có state |
| **Nâng cấp ứng dụng đổi key/serializer** | Có thể không đọc được dữ liệu cũ | Có migration hoặc fallback an toàn |

**Không dùng** thao tác **adb force-stop** hoặc **pm clear** để kết luận cơ chế Navigation 3 có khôi phục được process death do hệ thống hay không. Force-stop và xóa dữ liệu có ngữ nghĩa khác, thường không bảo toàn môi trường saved state như một lần process bị hệ thống giải phóng sau khi đã lưu.

### Dữ liệu nào không nên đưa vào key?

Không lưu **ViewModel**, **Context**, **CoroutineScope**, **RoomDatabase**, **HTTP client**, toàn bộ ảnh, lambda callback, privateBody hay cờ authorization. Các object này hoặc không serializable, hoặc lớn, hoặc không phù hợp dùng lại sau process death.

Khôi phục **NoteDetails(42)** nghĩa là **nhớ vị trí và định danh**. Nó không đồng nghĩa ghi chú 42 còn tồn tại, không chứng minh nội dung Room chưa bị sửa, và không có khả năng cấp quyền đọc ghi chú.

## 6. Back stack, saveable UI state và ViewModel không phải một thứ

Có ba nhóm state cần phân biệt:

| State | Nguồn quản lý | Ví dụ | Có quyết định quyền không? |
|---|---|---|---|
| **Back stack** | rememberNavBackStack | NotesHome → NoteDetails(42) | Không |
| **Saveable state của entry** | rememberSaveable/SaveableStateHolder | Vị trí cuộn, tab, draft nhỏ | Không |
| **State màn hình** | ViewModel/StateFlow/repository | Checking/Allowed/Denied và nội dung | Có thể biểu diễn quyết định từ nguồn quyền, không tự cấp quyền |

Nếu muốn **ViewModel gắn với từng NavEntry**, có thể dùng decorators thuộc Navigation 3 và Lifecycle:

~~~kotlin
NavDisplay(
    backStack = backStack,
    entryDecorators = listOf(
        rememberSaveableStateHolderNavEntryDecorator(),
        rememberViewModelStoreNavEntryDecorator()
    ),
    onBack = {
        if (backStack.size > 1) backStack.removeLastOrNull()
    },
    entryProvider = entryProvider {
        // entry<NotesHome> { ... }
        // entry<NoteDetails> { route -> ... }
    }
)
~~~

Đây là **đoạn cấu hình minh họa** dùng cùng backStack ở mục 4; phải thêm import tương ứng và mapping NavEntry thật. **SaveableStateHolderNavEntryDecorator** giúp nội dung của từng entry giữ state có thể lưu; **ViewModelStoreNavEntryDecorator** cấp owner cho ViewModel của entry. Khi entry bị pop và rời lifecycle theo cơ chế thư viện, ViewModel scope có thể được giải phóng.

**Không được suy ra rằng ViewModel còn sống sau xoay màn hình thì quyết định Granted cũ vẫn còn hiệu lực.** State có thể được giữ để tạo UI mượt nhưng quyền vẫn phải được theo dõi hoặc xác minh lại theo chính sách bảo mật.

## 7. Thiết kế trạng thái access gate cho ghi chú

Đích **NoteDetails(42)** chỉ là lời yêu cầu xem ghi chú 42. Một **cổng kiểm tra truy cập (access gate)** quyết định nội dung gì được render.

~~~kotlin
data class Note(
    val id: Long,
    val title: String,
    val body: String
)

data class Session(
    val userId: String
)

sealed interface NoteGateState {
    data object Checking : NoteGateState
    data object SignInRequired : NoteGateState
    data object DeniedOrMissing : NoteGateState
    data object CannotVerifyOffline : NoteGateState

    data class Allowed(
        val note: Note,
        val authorizedUserId: String
    ) : NoteGateState
}
~~~

**Ý nghĩa:**

- **Checking:** chưa có bằng chứng quyền hiện hành; **không render note**.
- **SignInRequired:** chưa có session hợp lệ; yêu cầu đăng nhập hoặc quay lại.
- **DeniedOrMissing:** quyền bị từ chối hoặc ghi chú đã biến mất; dùng một thông báo chung nếu muốn tránh làm lộ sự tồn tại của tài nguyên.
- **CannotVerifyOffline:** nguồn quyền không thể xác minh do mạng/chính sách; **không tự biến nó thành Allowed**.
- **Allowed:** có nội dung được phép xem và **userId** đã xác minh để UI bảo đảm không dùng nhầm kết quả của tài khoản khác.

Một số ứng dụng có thể phân biệt NotFound và Forbidden trong log nội bộ, nhưng việc nói công khai “ghi chú này tồn tại song bạn không có quyền” có thể làm lộ thông tin. Quyết định phân biệt lỗi cho người dùng phải theo chính sách sản phẩm.

**Không nhầm với Android runtime permission.** Quyền **INTERNET**, camera hoặc vị trí từ hệ điều hành **không xác nhận** một tài khoản có quyền đọc ghi chú thuộc người khác.

### Vì sao Checking phải là giá trị ban đầu?

Nếu giao diện được phục hồi với state **Allowed** đã lưu từ lần trước, UI có thể để lộ một vài frame của nội dung trước khi API mới xác định quyền đã thu hồi. Bắt đầu từ **Checking** và chỉ phát **Allowed** sau revalidation giúp không mở nội dung chỉ vì saved route.

Một server cũng phải kiểm tra quyền **tại mỗi request** nhạy cảm. Access gate trên client giúp trải nghiệm và cách ly dữ liệu UI nhưng **không phải ranh giới bảo mật cuối cùng**.

## 8. Tầng dữ liệu: session, note và quyền là ba nguồn độc lập

Định nghĩa các hợp đồng trong tầng domain/data:

~~~kotlin
interface SessionRepository {
    val currentSession: Flow<Session?>
}

interface NotesRepository {
    fun observeNote(noteId: Long): Flow<Note?>
}

sealed interface PermissionStatus {
    data object Checking : PermissionStatus
    data object Granted : PermissionStatus
    data object Denied : PermissionStatus
    data object Unavailable : PermissionStatus
}

interface AccessPolicyRepository {
    fun observeReadPermission(
        noteId: Long,
        userId: String
    ): Flow<PermissionStatus>
}
~~~

**Ràng buộc của hợp đồng:**

- SessionRepository phát thay đổi khi đăng nhập, đăng xuất hoặc chuyển tài khoản.
- NotesRepository trả bản ghi trong phạm vi tài khoản tương ứng; với Room dùng chung cache, phải lọc/chặn để không lẫn dữ liệu của hai tài khoản.
- AccessPolicyRepository chỉ phát **Granted** dựa trên chính sách có thẩm quyền **đối với đúng userId và noteId**. Nếu cần backend xác minh hiện hành, cached Granted cũ trong Room không đủ.
- Nếu mất mạng mà policy không cho phép sử dụng quyền đã cache, phát **Unavailable**, không giả lập **Granted**.
- Permission source cần có cơ chế cập nhật/revalidate khi quyền được chia sẻ bị thu hồi hoặc ứng dụng quay lại foreground.

### Ghép dữ liệu bằng Flow

~~~kotlin
class ObserveNoteAccess(
    private val sessions: SessionRepository,
    private val notes: NotesRepository,
    private val permissions: AccessPolicyRepository
) {
    @OptIn(ExperimentalCoroutinesApi::class)
    operator fun invoke(noteId: Long): Flow<NoteGateState> =
        sessions.currentSession.flatMapLatest { session ->
            if (session == null) {
                flowOf(NoteGateState.SignInRequired)
            } else {
                combine(
                    notes.observeNote(noteId),
                    permissions.observeReadPermission(
                        noteId = noteId,
                        userId = session.userId
                    )
                ) { note, permission ->
                    val result: NoteGateState =
                        when (permission) {
                            PermissionStatus.Checking ->
                                NoteGateState.Checking

                            PermissionStatus.Denied ->
                                NoteGateState.DeniedOrMissing

                            PermissionStatus.Unavailable ->
                                NoteGateState.CannotVerifyOffline

                            PermissionStatus.Granted ->
                                if (note == null) {
                                    NoteGateState.DeniedOrMissing
                                } else {
                                    NoteGateState.Allowed(
                                        note = note,
                                        authorizedUserId = session.userId
                                    )
                                }
                        }
                    result
                }.onStart {
                    emit(NoteGateState.Checking)
                }
            }
        }
}
~~~

Cần import các API **Flow**, **combine**, **flatMapLatest**, **flowOf**, **onStart**, **ExperimentalCoroutinesApi** từ Kotlin Coroutines.

**Tại sao dùng flatMapLatest?** Khi user-A đăng xuất hoặc user-B đăng nhập, collection theo user-A được hủy và việc kiểm tra quyền theo B bắt đầu. Kết quả của quyền tài khoản A không được coi là quyền tài khoản B.

**Điều kiện quan trọng để ví dụ đúng:** nếu AccessPolicyRepository luôn trả một boolean cache cũ mà không biết quyền đã revoke trên server, Flow này **không thể tự chứng minh quyền mới**. Repository phải thực thi việc làm mới và chính sách thu hồi theo hệ thống thật.

### Một quyền có thể thay đổi ngay khi màn hình đang mở

Nếu ghi chú đã hiển thị và backend phát tín hiệu revoke, permission flow phải chuyển sang **Checking** hoặc **Denied**. UI phải ngừng hiển thị Allowed ngay khi biết quyền đã không còn hợp lệ. Với dữ liệu riêng tư nhạy cảm, không nên đợi tới lần khởi động tiếp theo mới phát hiện.

## 9. ViewModel khởi đầu Checking và cho phép kiểm lại

Một ViewModel chuyên cho **NoteDetails(noteId)** có thể quan sát use case và chủ động revalidate khi quay lại foreground:

~~~kotlin
class NoteGateViewModel(
    private val noteId: Long,
    private val observeAccess: ObserveNoteAccess
) : ViewModel() {

    private val _state =
        MutableStateFlow<NoteGateState>(NoteGateState.Checking)
    val state: StateFlow<NoteGateState> = _state.asStateFlow()

    private var observationJob: Job? = null

    init {
        revalidateAccess()
    }

    fun revalidateAccess() {
        observationJob?.cancel()
        _state.value = NoteGateState.Checking

        observationJob = viewModelScope.launch {
            observeAccess(noteId).collect { result ->
                _state.value = result
            }
        }
    }

    fun invalidateAccess() {
        observationJob?.cancel()
        observationJob = null
        _state.value = NoteGateState.Checking
    }
}
~~~

Cần import AndroidX ViewModel/ViewModelScope, Kotlin **Job**, **launch**, **MutableStateFlow**, **StateFlow**, **asStateFlow** và **collect**. ViewModel được cấp bằng DI hoặc ViewModelProvider phù hợp; ví dụ bỏ qua factory để tập trung vào việc kiểm quyền.

- **_state** được khởi tạo **Checking**, không dùng Allowed đã serialize.
- **revalidateAccess()** đổi UI sang Checking **ngay khi được gọi**, hủy job theo dõi trước và tạo collection mới.
- **invalidateAccess()** che nội dung ngay khi entry rời trạng thái tương tác; nếu ViewModel được giữ qua xoay màn hình, state Allowed cũ không được mang nguyên sang lần hiển thị tiếp theo.
- **viewModelScope** tự kết thúc với ViewModel, tránh mở coroutine ngoài vòng đời.
- ViewModel phải được gắn với **đúng noteId của entry**, không dùng một singleton ViewModel cho toàn bộ các note.
- Khi resume, việc revalidate nên dùng đúng lifecycle của NavEntry, không dựa vào Activity nếu Activity có nhiều entry đang chồng nhau.

Ví dụ kết nối lifecycle:

~~~kotlin
@Composable
fun NoteGateLifecycle(viewModel: NoteGateViewModel) {
    LifecycleEventEffect(Lifecycle.Event.ON_PAUSE) {
        viewModel.invalidateAccess()
    }

    LifecycleEventEffect(Lifecycle.Event.ON_RESUME) {
        viewModel.revalidateAccess()
    }
}
~~~

**LifecycleEventEffect** thuộc AndroidX Lifecycle Compose. **ON_PAUSE** đặt state trở lại Checking và hủy việc quan sát cũ trước khi entry bị che hoặc Activity tái tạo; **ON_RESUME** yêu cầu xác minh mới. Điều này quan trọng vì một ViewModel **có thể được giữ lại qua configuration change** và nếu chỉ revalidate ở ON_RESUME, Allowed cũ có thể còn được render trong khoảng chuyển tiếp trước khi callback chạy. Trong lần đầu ViewModel tạo, **init** và sự kiện ON_RESUME có thể gây kiểm hai lần. Ứng dụng có thể tối ưu request thừa nhưng **không được giữ quyền stale chỉ để tránh request**.

**Giới hạn cần nói rõ:** cơ chế lifecycle mẫu làm giảm nguy cơ hiển thị lại dữ liệu cũ, nhưng một yêu cầu bảo mật nghiêm ngặt vẫn cần policy che nội dung **ngay khi logout/revoke**, bảo vệ state của account đang hoạt động và không để một nguồn session cập nhật chậm giữ Allowed trên UI. Ngoài ra, ảnh chụp gần đây và dữ liệu local là các bề mặt bảo vệ riêng.

**Cảnh báo về state cũ của tài khoản:** Trong khi event logout được xử lý, có thể có độ trễ giữa SessionRepository và StateFlow ở ViewModel. Phần UI cần đối chiếu ID tài khoản hiện hành trực tiếp hoặc che nội dung ngay từ entry point của logout để không hiển thị Allowed của user-A khi user-B đã được chọn.

## 10. Composable chỉ hiển thị dữ liệu khi đủ điều kiện

Đây là **composable stateless**, không tự gọi Room hoặc API. Nó nhận **ID đang được yêu cầu mở**, **user ID hiện tại** và **gate state**.

~~~kotlin
@Composable
fun ProtectedNoteContent(
    requestedNoteId: Long,
    activeUserId: String?,
    state: NoteGateState,
    onBack: () -> Unit
) {
    when (state) {
        NoteGateState.Checking -> {
            Column {
                CircularProgressIndicator()
                Text("Đang kiểm tra quyền mở ghi chú")
            }
        }

        NoteGateState.SignInRequired -> {
            Column {
                Text("Hãy đăng nhập để xem ghi chú")
                Button(onClick = onBack) {
                    Text("Quay lại")
                }
            }
        }

        NoteGateState.DeniedOrMissing -> {
            Column {
                Text("Không thể mở ghi chú này")
                Button(onClick = onBack) {
                    Text("Về danh sách")
                }
            }
        }

        NoteGateState.CannotVerifyOffline -> {
            Column {
                Text("Chưa xác minh được quyền truy cập")
                Text("Kiểm tra kết nối rồi thử lại")
                Button(onClick = onBack) {
                    Text("Về danh sách")
                }
            }
        }

        is NoteGateState.Allowed -> {
            if (
                state.note.id == requestedNoteId &&
                state.authorizedUserId == activeUserId
            ) {
                Column {
                    Text(state.note.title)
                    Text(state.note.body)
                }
            } else {
                CircularProgressIndicator()
            }
        }
    }
}
~~~

**activeUserId** phải đến từ session đang hoạt động, không phải NavKey hoặc giá trị saved. Đối chiếu **state.note.id** với requestedNoteId giúp ngăn render dữ liệu cũ khi ViewModel bị dùng nhầm scope.

Route kết nối ViewModel với Compose:

~~~kotlin
@Composable
fun ProtectedNoteRoute(
    noteId: Long,
    activeUserId: String?,
    viewModel: NoteGateViewModel,
    onBack: () -> Unit
) {
    NoteGateLifecycle(viewModel)

    val gate by viewModel.state.collectAsStateWithLifecycle()

    ProtectedNoteContent(
        requestedNoteId = noteId,
        activeUserId = activeUserId,
        state = gate,
        onBack = onBack
    )
}
~~~

Khi dùng trong **detailContent** ở NotesNavigation, module **:app** tạo/cấp **NoteGateViewModel** đúng theo noteId và NavEntry qua DI, rồi truyền **activeUserId** từ luồng phiên hiện hành. Không đặt đối tượng ViewModel trong route serializable.

Trong code UI ví dụ, chuỗi đang viết trực tiếp để tập trung vào kiểm tra quyền; ứng dụng hỗ trợ đa ngôn ngữ nên chuyển sang **strings.xml** và dùng **stringResource()**.

### Vì sao kiểm tra cả accountId ở UI?

Nếu trạng thái **Allowed(note42, user-A)** còn trong ViewModel và account chuyển thành B trước khi Flow phát state mới, UI không được dùng state của A. Kiểm tra **authorizedUserId == activeUserId** là lớp phòng vệ. Nguồn session phải phát thay đổi ngay khi logout, và tầng lưu trữ/backend vẫn chịu trách nhiệm cách ly dữ liệu thực.

**Đối chiếu này không thay server-side authorization.** Client có thể bị sửa hoặc bị bỏ qua, nên backend phải kiểm tra quyền theo từng request nhạy cảm.

## 11. Khôi phục đúng route nhưng quyền đã bị thu hồi

Trước khi ứng dụng bị hệ thống giải phóng:

~~~text
Back stack: [NotesHome, NoteDetails(42)]
Session: user-A
Permission(42, user-A): Granted
Note: "Kế hoạch nội bộ"
~~~

Trong lúc ứng dụng ở nền, quyền chia sẻ của A bị thu hồi. Khi app quay lại:

~~~text
1. Android cung cấp saved state hợp lệ.
2. rememberNavBackStack khôi phục NoteDetails(42).
3. ProtectedNoteRoute khởi tạo với trạng thái Checking.
4. ViewModel/repository truy vấn phiên, bản ghi và quyền hiện tại.
5. Permission(42, user-A) = Denied.
6. UI hiển thị "Không thể mở ghi chú này".
~~~

**Không có bước “render ghi chú trước rồi kiểm tra quyền sau”.** Route ID có thể giữ nguyên trên stack để người dùng có nút quay lại. Nếu sản phẩm muốn tự trở về danh sách, đó là **quyết định điều hướng** được thực thi sau khi có kết quả xác minh, không phải hành vi bắt buộc của Navigation 3.

### Kịch bản tài khoản B

~~~text
Saved stack: [NotesHome, NoteDetails(42)]
Account hiện hành: user-B
user-B không được chia sẻ note 42
→ DeniedOrMissing, không dùng Allowed của user-A.
~~~

Chỉ thay session mà không xóa state ghi chú cũ có thể làm lộ nội dung tạm thời. Vì vậy:

- Khi logout, UI che dữ liệu nhạy cảm **ngay**.
- Dừng các collection/request gắn với tài khoản A.
- Xóa hoặc phân vùng dữ liệu hiển thị/cache theo tài khoản.
- Nếu vẫn giữ route NoteDetails(42), nó được coi là yêu cầu mới của B và phải xác minh như từ đầu.
- Có thể reset stack về màn hình đăng nhập/danh sách an toàn theo chính sách của sản phẩm.

### Kịch bản không có mạng

~~~text
Saved stack: [NotesHome, NoteDetails(42)]
Session: user-A
Room còn bản ghi cũ và cache quyền từng là Granted.
Chính sách yêu cầu xác minh quyền hiện hành từ server.
Không có kết nối để xác minh.
→ CannotVerifyOffline, không hiển thị nội dung.
~~~

Nếu app offline-first cho phép đọc một số ghi chú khi không có mạng, phải định nghĩa chính sách **rõ ràng**: note nào được phép đọc offline, quyền có thời hạn hay không, logout có vô hiệu hóa không, dữ liệu có được mã hóa và phân vùng theo tài khoản không. **Không tự suy ra rằng cached Granted luôn còn hiệu lực.**

## 12. Quyền bị đổi khi người dùng vẫn đang đọc ghi chú

Kiểm tra lúc mở màn hình **chỉ là thời điểm đầu tiên**. Quyền có thể thay đổi trong khi màn hình đang hiển thị:

~~~mermaid
flowchart TD
    ALLOWED["Allowed: đang hiển thị note 42"] --> CHANGE["Thay đổi quyền / Session"]
    CHANGE --> CHECK["Checking hoặc Denied"]
    CHECK --> HIDE["Ngừng render nội dung"]
    HIDE --> NEW{"Xác minh lại"}
    NEW -->|Granted| ALLOWED
    NEW -->|Denied| BLOCK["Thông báo không thể mở"]
    NEW -->|Không rõ| OFFLINE["Không thể xác minh"]
~~~

Để phản hồi kịp thời:

- Nguồn quyền có thể phát thay đổi khi backend gửi sự kiện, khi WorkManager đồng bộ ACL hoặc khi repository chủ động revalidate.
- Mỗi lần app trở lại **ON_RESUME**, UI có thể yêu cầu kiểm lại nếu nguồn quyền không đảm bảo realtime.
- Khi policy chuyển từ Granted sang trạng thái không tin cậy, UI **không tiếp tục dùng note đã mở trước đó như thể còn quyền**.
- Với hành động sửa ghi chú, backend phải kiểm tra cả **quyền ghi** tại thời điểm áp dụng thay đổi; quyền đọc không ngầm bao gồm quyền ghi.

Một repository sử dụng Flow không tự đảm bảo chính sách quyền đúng. Phải xác định rõ **nguồn dữ liệu đáng tin**, tần suất làm mới, timeout và hành vi khi offline. Nếu implementation luôn phát một quyền cache cũ, giao diện đúng cú pháp Flow vẫn có thể sai về bảo mật.

### Không lưu kết luận authorization bằng rememberSaveable

Mẫu cần tránh:

~~~kotlin
// Không nên: được phép hôm qua không đồng nghĩa hôm nay được phép.
var canRead by rememberSaveable {
    mutableStateOf(true)
}

if (canRead) {
    NoteDetailContent(cachedNote)
}
~~~

**rememberSaveable** phù hợp với tab, vị trí cuộn hoặc một số trạng thái giao diện nhỏ; nó không là hệ thống quản lý quyền truy cập. **canRead=true** đã restore không đủ để hiển thị nội dung. Tương tự, **SavedStateHandle** có thể lưu noteId hoặc đầu vào nhỏ, nhưng không nên lưu quyền đã được kiểm tra một lần làm bằng chứng vĩnh viễn.

## 13. Nút Back, route lỗi và xử lý chuyển hướng

Navigation 3 cho ứng dụng quyền sửa back stack, nên ứng dụng cũng phải tự thiết kế thao tác Back:

- Đỉnh là **NoteDetails(42)** → pop về **NotesHome**.
- Chỉ còn **NotesHome** → không pop thành danh sách rỗng nếu ý định là kết thúc Activity hoặc quay về task trước.
- Màn hình đang **DeniedOrMissing** → cho người dùng nút quay lại; có thể giữ route để thông báo rõ ràng.
- Logout → có thể reset stack, chuyển sang màn hình đăng nhập, hoặc giữ yêu cầu ID nhưng bắt buộc kiểm quyền sau login.
- Một phiên bản ứng dụng mới bỏ route cũ → có fallback phù hợp thay vì luôn crash.

Helper minh họa:

~~~kotlin
fun popIfPossible(backStack: MutableList<NavKey>) {
    if (backStack.size > 1) {
        backStack.removeLastOrNull()
    }
}
~~~

**NavBackStack** triển khai API danh sách phù hợp và tích hợp state Compose; helper này chỉ minh họa guard tránh pop root.

### Đừng pop từ thân Composable

Mẫu không nên viết:

~~~kotlin
@Composable
fun DangerousAutoClose(
    denied: Boolean,
    backStack: MutableList<NavKey>
) {
    if (denied) {
        backStack.removeLastOrNull()
    }
}
~~~

Thân Composable có thể được gọi lại khi recomposition. Nếu muốn tự rời route sau Denied, nên làm trong một **LaunchedEffect** có key trạng thái, với guard để không pop lặp, hoặc xử lý sự kiện điều hướng từ tầng route. Với dữ liệu nhạy cảm, **màn hình thông báo và nút Back rõ ràng** thường dễ hiểu và dễ kiểm thử hơn.

### Định danh entry và key trùng

Nếu người dùng liên tục mở cùng note ID, cùng một khóa **NoteDetails(42)** có thể được thêm nhiều lần nếu không có guard. Tùy cơ chế NavEntry/decorators, việc lặp cùng key có thể khiến state entry khó quản lý. Nên xác định chính sách:

- Chỉ cho một instance của cùng note ở đỉnh.
- Hoặc tạo định danh phiên entry riêng trong key nếu thực sự cần nhiều instance.
- Không gắn bản nháp ở item list bằng key không ổn định rồi mong nó luôn đi theo đúng note khi danh sách đổi.

Chính sách key phải ổn định qua restore và không làm lộ dữ liệu riêng tư trong saved state.

## 14. Deep link và notification phải đi qua cùng access gate

Một ứng dụng có thể mở ghi chú từ:

- Danh sách ghi chú bên trong app.
- Deep link gửi từ ứng dụng khác.
- Notification của một tác vụ đồng bộ.
- Saved back stack sau khi Activity được tạo lại.
- Một ô tìm kiếm hoặc danh sách gần đây.

**Tất cả phải đi qua cùng chính sách quyền.** Không được bỏ qua kiểm tra chỉ vì đích đến từ một nơi có vẻ đáng tin.

Ví dụ một URI giả định:

~~~text
https://notes.example.test/note/42
~~~

Quy trình xử lý:

1. Parse URI và validate thành phần ID: có đúng định dạng, nằm trong giới hạn loại dữ liệu và thỏa quy tắc ID của app không?
2. Tạo **NoteDetails(42)** hoặc yêu cầu mở note tương ứng bằng Navigation 3.
3. **ProtectedNoteRoute** chạy như khi người dùng chọn note trong danh sách.
4. Repository/backend xác minh session và permission.
5. Chỉ hiển thị note khi được phép.

Nếu ID bất hợp lệ, dùng route lỗi an toàn hoặc thông báo; **không** truy vấn vô hạn và không crash từ dữ liệu đầu vào không tin cậy.

Các phiên bản Navigation 3 có API deep-link riêng; cách tạo request/matcher thay đổi theo phiên bản. Bài này tập trung vào **bất biến về quyền**: **deep link không bypass access gate**, bất kể app dùng API matcher của thư viện hay parse intent ở tầng Activity.

### Vì sao ID khó đoán không thay authorization?

Một UUID hoặc ID dài làm việc đoán ID khó hơn, nhưng một URL hoặc log vẫn có thể làm lộ ID. Backend phải kiểm tra **đúng tài khoản có quyền với đúng note ID** ở mỗi request. Không xem biết ID là bằng chứng đã được chia sẻ.

### Tránh xuất nội dung vào notification trước kiểm quyền

Nếu Worker tạo notification chứa tiêu đề hoặc body ghi chú riêng tư, đó là một bề mặt dữ liệu ngoài màn hình NavDisplay. Không thể dựa vào access gate của Compose để bảo vệ nội dung đã được gửi vào notification. Cần có chính sách riêng cho privacy, trạng thái khóa màn hình và nội dung thông báo.

## 15. Room, offline-first và WorkManager có vai trò gì?

Ứng dụng ghi chú ngoại tuyến thường có:

- **Room**: nguồn dữ liệu bền vững, phát **Flow** khi ghi chú thay đổi.
- **Repository**: ánh xạ entity, lọc dữ liệu theo tài khoản, áp dụng quyền truy cập.
- **ViewModel**: thu thập state của màn hình và điều phối yêu cầu tải/ghi.
- **WorkManager**: đồng bộ theo điều kiện mạng, xử lý retry và tác vụ nền có thể chạy sau khi UI biến mất.
- **Navigation 3**: chọn màn hình dựa trên các khóa trong back stack.

~~~mermaid
flowchart TD
    NAV["NavBackStack<br/>NoteDetails(42)"] --> ROUTE["ProtectedNoteRoute"]
    SESS["SessionRepository"] --> GATE["ObserveNoteAccess"]
    DB["Room NotesRepository"] --> GATE
    AUTH["AccessPolicyRepository / backend"] --> GATE
    GATE --> VM["NoteGateViewModel"]
    VM --> ROUTE
    WORK["WorkManager đồng bộ dữ liệu/quyền"] --> DB
    WORK --> AUTH
    ROUTE --> RENDER["Chỉ Allowed mới render"]
~~~

**Room có bản ghi không đồng nghĩa có quyền đọc**. Cần tránh query theo noteId đơn thuần trên database dùng chung nhiều account nếu điều đó có thể trả ghi chú của account cũ. Nên phân vùng hoặc lọc dữ liệu và state theo session có thẩm quyền.

**WorkManager đã chạy thành công** cũng không đồng nghĩa quyền hiện tại vẫn được cấp. Worker có thể đã đồng bộ hôm qua; hôm nay ACL có thể thay đổi. Nếu policy yêu cầu xác minh online, UI vẫn phải kiểm tra vào lúc mở hoặc resume.

### Quyền đọc và quyền ghi là hai quy tắc khác nhau

Ví dụ một ghi chú được chia sẻ ở chế độ chỉ đọc. Người dùng có thể mở note 42 nhưng **không được sửa**. Nếu offline, họ có thể tạo bản nháp local nhưng việc gửi thay đổi khi có mạng phải tuân theo quy tắc backend.

~~~mermaid
flowchart TD
    EDIT["Người dùng chỉnh sửa"] --> PENDING["Ghi bản nháp/pending theo policy"]
    PENDING --> SYNC["WorkManager gửi thay đổi"]
    SYNC --> AUTHZ{"Server kiểm quyền ghi"}
    AUTHZ -->|Được phép| DONE["Đánh dấu synced"]
    AUTHZ -->|Bị thu hồi| CONFLICT["Giữ lỗi/xung đột, không báo đã đồng bộ"]
    AUTHZ -->|Mạng lỗi| RETRY["Retry theo policy, giữ dữ liệu pending"]
~~~

Việc **được xem nội dung** không tự cấp quyền **lưu thay đổi**. Backend không được tin một boolean **canEdit** đã được restore từ ViewModel hoặc saved state.

### Phân biệt dữ liệu UI và dữ liệu nhạy cảm ở nền

Việc UI không render note khi Denied chỉ bảo vệ bề mặt hiển thị của màn hình đó. Với dữ liệu riêng tư, cần chính sách về **mã hóa khi phù hợp, cache, phân vùng account, logout cleanup, backup, log và nội dung trong recent-apps snapshot**. Không tuyên bố rằng chỉ dùng Navigation 3 hay access gate là đã hoàn thành toàn bộ bảo mật dữ liệu.

## 16. Unit test: thu hồi quyền làm trạng thái không còn Allowed

Tầng kiểm quyền có thể unit test bằng fake, không cần khởi tạo Android UI.

### Fake ba nguồn dữ liệu

~~~kotlin
class FakeSessions : SessionRepository {
    val mutableSession =
        MutableStateFlow<Session?>(Session("user-A"))

    override val currentSession: Flow<Session?> =
        mutableSession
}

class FakeNotes : NotesRepository {
    val mutableNote = MutableStateFlow<Note?>(
        Note(
            id = 42L,
            title = "Kế hoạch nội bộ",
            body = "Nội dung riêng"
        )
    )

    override fun observeNote(noteId: Long): Flow<Note?> =
        mutableNote
}

class FakePermissions : AccessPolicyRepository {
    val mutablePermission =
        MutableStateFlow<PermissionStatus>(
            PermissionStatus.Granted
        )

    override fun observeReadPermission(
        noteId: Long,
        userId: String
    ): Flow<PermissionStatus> = mutablePermission
}
~~~

Các fake là **mô hình một note/permission** phục vụ bài test. Nếu app có nhiều user/notes, fake nên key theo cặp **(userId, noteId)** để phát hiện lỗi cách ly tài khoản, không dùng một Flow quyền chung cho mọi user trong test tổng hợp.

### Test chuyển Granted → Denied

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
class ObserveNoteAccessTest {

    @Test
    fun revokedPermissionStopsAllowingRead() = runTest {
        val sessions = FakeSessions()
        val notes = FakeNotes()
        val permissions = FakePermissions()

        val useCase = ObserveNoteAccess(
            sessions = sessions,
            notes = notes,
            permissions = permissions
        )
        val states = mutableListOf<NoteGateState>()

        val job = backgroundScope.launch(
            UnconfinedTestDispatcher(testScheduler)
        ) {
            useCase(42L).collect { states += it }
        }

        assertTrue(states.last() is NoteGateState.Allowed)

        permissions.mutablePermission.value =
            PermissionStatus.Denied

        runCurrent()

        assertEquals(
            NoteGateState.DeniedOrMissing,
            states.last()
        )
        job.cancel()
    }
}
~~~

Thêm import **kotlinx.coroutines.test.runTest**, **UnconfinedTestDispatcher**, **runCurrent**, **backgroundScope**, **launch**, **MutableStateFlow**, **Flow**, **@Test**, **assertTrue**, **assertEquals**. **Không chạy Gradle/test trong phạm vi soạn bài này**; ví dụ cần dependency và test runner của dự án.

**Test trên chỉ xác minh logic access**, không xác minh saved stack của Android. Hai nhóm test phải bổ sung lẫn nhau.

### Những unit test nên thêm

- Session chuyển từ **user-A** sang **user-B**: không giữ Allowed của A.
- Session chuyển **null**: nhận SignInRequired.
- Ghi chú bị xóa: nhận DeniedOrMissing.
- Permission chuyển **Unavailable**: không phát Allowed trong chính sách yêu cầu xác minh online.
- Permission flow ban đầu Checking rồi mới Granted: không phát note trước Granted.
- Permission của noteId 43 không làm noteId 42 tự được cấp quyền.
- Lỗi mạng được phân loại tách với lỗi bị từ chối, tránh đánh đồng sự cố tạm thời với revoke vĩnh viễn.

## 17. Compose UI test: nội dung bí mật biến mất sau revoke

Một component tốt là component có thể truyền state và callback từ bên ngoài. **ProtectedNoteContent** đã stateless nên test không cần Room.

~~~kotlin
class ProtectedNoteContentTest {

    @get:Rule
    val composeRule = createComposeRule()

    @Test
    fun revokedAccessHidesPrivateBody() {
        lateinit var publish: (NoteGateState) -> Unit

        composeRule.setContent {
            var gate by remember {
                mutableStateOf<NoteGateState>(
                    NoteGateState.Checking
                )
            }
            publish = { gate = it }

            ProtectedNoteContent(
                requestedNoteId = 42L,
                activeUserId = "user-A",
                state = gate,
                onBack = {}
            )
        }

        composeRule.runOnIdle {
            publish(
                NoteGateState.Allowed(
                    note = Note(
                        42L,
                        "Kế hoạch nội bộ",
                        "Nội dung rất riêng tư"
                    ),
                    authorizedUserId = "user-A"
                )
            )
        }

        composeRule.onNodeWithText("Nội dung rất riêng tư")
            .assertExists()

        composeRule.runOnIdle {
            publish(NoteGateState.DeniedOrMissing)
        }

        composeRule.onNodeWithText("Nội dung rất riêng tư")
            .assertDoesNotExist()
    }
}
~~~

Thêm import **createComposeRule**, **onNodeWithText**, **assertExists**, **assertDoesNotExist**, **remember**, **mutableStateOf**, **getValue/setValue**, JUnit **@get:Rule/@Test** tương ứng. Test này xác minh tree semantics của Compose sau thay đổi state, **không chứng minh nội dung không còn trong log, bộ nhớ process hoặc ảnh chụp của hệ điều hành**.

### Test khi tài khoản không khớp

Một ca khác truyền:

~~~kotlin
val state = NoteGateState.Allowed(
    note = Note(
        id = 42L,
        title = "Nội bộ",
        body = "Dữ liệu thuộc A"
    ),
    authorizedUserId = "user-A"
)

val activeUserId = "user-B"
~~~

Sau đó render **ProtectedNoteContent(42L, activeUserId, state, onBack = {})** và khẳng định không tìm thấy **“Dữ liệu thuộc A”**. Đây là **fixture** cho một test riêng, không phải một phương thức JUnit độc lập.

## 18. Kiểm thử khôi phục navigation trên Android

Không nên dùng unit test của permission để kết luận rememberNavBackStack đã restore thành công. Cần kiểm thử điều hướng trên Emulator/thiết bị hoặc một harness Android thích hợp.

### Kịch bản R01: Activity được tạo lại

1. Mở ứng dụng, đăng nhập user-A và chọn note 42.
2. Xác nhận đang ở **NoteDetails(42)**.
3. Xoay màn hình hoặc dùng một phép thử **ActivityScenario.recreate()**.
4. Kiểm tra route được khôi phục khi saved state hợp lệ.
5. Xác minh màn hình vẫn áp dụng policy; không lấy **canRead=true** từ saved state làm kết quả cuối.

**ActivityScenario.recreate()** mô phỏng **Activity recreation**, **không phải process death thực**.

### Kịch bản R02: hệ thống kết thúc tiến trình nền

1. Mở note 42, đưa app xuống nền theo đường đi cho phép Android lưu state.
2. Để hệ thống hoặc công cụ kiểm thử phù hợp kết thúc tiến trình sau khi state đã được lưu.
3. Quay về task có thể restore và kiểm tra rằng **NoteDetails(42)** được khôi phục khi Android còn saved state.
4. Đã giả lập revoke quyền trong lúc app ở nền; nội dung note cũ **không được hiện trước kết quả kiểm tra**.

**Không dùng force-stop hoặc pm clear** làm phép thử tương đương process death do hệ thống sau khi đã lưu state. Hai thao tác này có thể không bảo toàn saved state.

### Kịch bản R03: logout khi note vẫn mở

1. Đang xem note 42 với tài khoản A.
2. Logout và xác nhận UI che nội dung A ngay.
3. Đăng nhập B không có quyền đối với note 42.
4. Nếu route còn trong stack, chỉ được hiện trạng thái từ chối hoặc cần đăng nhập, **không dùng state Allowed của A**.

### Kịch bản R04: note bị xóa

1. Mở NoteDetails(42).
2. Xóa note từ nguồn được phép trong môi trường test.
3. Restore hoặc revalidate.
4. UI hiển thị trạng thái không thể mở với nút Back, không crash hoặc hiển thị note stale.

### Kịch bản R05: deep link không có quyền

1. Mở link thử tới note 42 từ ngoài ứng dụng.
2. Parse/validate ID và đi vào NoteDetails(42).
3. Đảm bảo cùng access gate được dùng như mở từ danh sách.
4. Không render nội dung khi backend từ chối; Back có đường đi an toàn.

### Ma trận kiểm thử

| Mã | Điều kiện riêng | Kết quả mong đợi |
|---|---|---|
| T01 | Start với NotesHome | Hiển thị danh sách theo session |
| T02 | Push NoteDetails(42), A có quyền | Checking → Allowed |
| T03 | Xoay màn hình ở NoteDetails(42) | Route được khôi phục, quyền được theo dõi/kiểm lại |
| T04 | Restore note 42 sau revoke | Checking → DeniedOrMissing, không lộ body |
| T05 | Restore note 42 khi session null | SignInRequired |
| T06 | Đổi từ A sang B không có quyền | Không dùng nội dung của A |
| T07 | Note bị xóa | DeniedOrMissing và có thể quay lại |
| T08 | Offline nhưng quyền cần xác minh online | CannotVerifyOffline |
| T09 | Deep link ID hợp lệ nhưng không có quyền | Không bypass access gate |
| T10 | Back từ NoteDetails(42) | Pop về NotesHome |
| T11 | Back khi đã ở root | Không pop stack thành rỗng ngoài ý định |
| T12 | WorkManager đồng bộ quyền mới | UI phản ánh trạng thái nguồn quyền, không tin cờ cache cũ |
| T13 | Restored key không còn được app hỗ trợ sau cập nhật | Fallback/migration an toàn |
| T14 | User nhanh tay mở note trùng hai lần | Không tạo entry trùng sai chính sách |

**Mỗi hàng là một ca độc lập**, phải thiết lập session/permission/route ban đầu rõ ràng. Không cộng dồn các tình huống khác nhau thành một chuỗi thử duy nhất.

## 19. Những lỗi triển khai thường gặp

| Lỗi | Hệ quả | Cách sửa |
|---|---|---|
| Dùng **remember** cho stack nhưng kỳ vọng process-death restoration | Stack có thể mất khi Activity/process tạo lại | Dùng **rememberNavBackStack** và key serializable |
| Key không implement **NavKey** hoặc thiếu **@Serializable** | Không đáp ứng hợp đồng lưu/khôi phục | Định nghĩa route đúng |
| Đưa body/canRead vào route | State stale, nguy cơ lộ dữ liệu | Chỉ đưa noteId, kiểm tra lại |
| Restore xong render note từ cache ngay | Có thể hiện nội dung sau khi quyền bị revoke | Khởi đầu Checking và chỉ Allowed mới render |
| Session A đổi B nhưng ViewModel còn Allowed của A | Lộ dữ liệu giữa tài khoản | Invalidate ngay, đối chiếu authorizedUserId |
| Dùng quyền INTERNET làm quyền đọc note | Không phân biệt chủ thể và tài nguyên | Kiểm tra account/note policy |
| Room chứa note là coi như được phép xem | Dữ liệu cache có thể thuộc account cũ | Phân vùng cache và enforce access |
| Permission flow chỉ là cache bất biến | Revoke trên server không đến UI | Revalidate theo policy, có nguồn đáng tin |
| Mạng mất mà tự cho xem theo cached Granted | Có thể vượt chính sách offline | CannotVerifyOffline hoặc policy offline rõ |
| Deep link bỏ qua màn hình gate | Route ngoài tạo lỗ hổng | Dùng cùng ProtectedNoteRoute |
| Pop ngay trong thân Composable | Recomposition có thể pop lặp | Callback hoặc side effect có guard |
| Lưu ViewModel trong NavKey | Không phù hợp serialization/lifecycle | Scope VM theo entry, route chỉ mang ID |
| Worker sync thành công bị hiểu là quyền đọc hiện hành | Sync status không thay authorization | Phân biệt ACL, sync và session |
| Dùng force-stop để xác minh process death | Sai ngữ nghĩa saved state | Dùng tình huống hệ thống kill sau lưu |
| Chỉ test khôi phục key, không test revoke | Điều hướng đúng nhưng vẫn lộ note | Unit test quyền + UI + instrumentation |
| Chỉ dựa vào access gate ở client | Backend có thể bị truy cập trực tiếp | Server phải enforce quyền từng request |

### Một anti-pattern nguy hiểm

~~~kotlin
// Không nên: route có noteId, cache có note nên cho mở.
if (backStack.lastOrNull() is NoteDetails) {
    val note = localCache.lastOpenedNote
    Text(note.body)
}
~~~

Logic này không đối chiếu noteId cụ thể, tài khoản hiện hành, quyền hiện tại và nguồn dữ liệu; hơn nữa cache có thể là ghi chú của một session trước đó. Nếu không đủ dữ liệu, hãy cho **Checking** hoặc trạng thái từ chối phù hợp.

## 20. Bài thực hành: khôi phục ghi chú 42 sau khi quyền bị thu hồi

### Đề bài và dữ liệu

Ứng dụng có **NotesHome** và **NoteDetails(noteId)** trong Navigation 3. Room lưu ghi chú cục bộ; ViewModel sở hữu NoteGateState và WorkManager phục vụ đồng bộ. Tài khoản **user-A** ban đầu có quyền đọc note 42.

~~~text
Back stack ban đầu: [NotesHome, NoteDetails(42)]
Session: user-A
Note 42: title="Kế hoạch nội bộ", body="Nội dung riêng"
Permission(42, user-A): Granted
~~~

Sau khi ứng dụng xuống nền, chủ sở hữu **thu hồi quyền đọc** của user-A đối với note 42.

**Yêu cầu:**

1. Khai báo hai key **@Serializable NavKey** và tạo NavDisplay dùng rememberNavBackStack.
2. Chứng minh restored **NoteDetails(42)** chỉ là route, không phải quyền đọc.
3. Xây dựng access gate ban đầu **Checking**, không hiển thị body trước revalidation.
4. Repository lấy **session, note và permission** hiện hành để quyết định.
5. Khi permission chuyển Denied, chuyển sang **DeniedOrMissing** và giữ nút Back.
6. Nếu user-A logout rồi user-B login không có quyền, UI không được dùng state Allowed của A.
7. Nếu mất mạng và chính sách yêu cầu kiểm online, hiển thị **CannotVerifyOffline**.
8. Viết unit test revoke và UI test body biến mất.
9. Mô tả cách thử xoay màn hình khác với process death do hệ thống.
10. Giải thích vì sao Worker đang đồng bộ không được coi là bằng chứng được cấp quyền.

### Tự đối chiếu kết quả

| Bước | Back stack | Quyền hiện hành | Giao diện |
|---|---|---|---|
| Đã xem trước khi xuống nền | [NotesHome, NoteDetails(42)] | Granted | Hiển thị note |
| Bắt đầu phục hồi | [NotesHome, NoteDetails(42)] | Chưa được xác minh | Checking, không render body |
| Backend xác nhận quyền bị thu hồi | [NotesHome, NoteDetails(42)] | Denied | DeniedOrMissing |
| Người dùng bấm Về danh sách | [NotesHome] | Không cần quyền note 42 | Danh sách an toàn theo session |

**Các ca khác là độc lập:** nếu note bị xóa, thường xử lý DeniedOrMissing; nếu session null, SignInRequired; nếu offline chưa xác minh, CannotVerifyOffline. Không cộng dồn chúng vào cùng một phép thử bắt buộc.

### Câu hỏi tự đánh giá

1. Vì sao key **@Serializable** không đủ chứng minh được quyền xem ghi chú?
2. Nếu chuyển từ user-A sang user-B, hai tầng nào phải bảo vệ nội dung?
3. Vì sao không nên lưu privateBody và canRead vào NoteDetails?
4. Tình huống offline nào được xem cache và khi nào phải từ chối?
5. Nếu muốn tự đóng note sau khi bị revoke, vì sao không gọi pop trong thân Composable?
6. Unit test revoke và ActivityScenario.recreate có cùng mục tiêu không?
7. Vì sao server vẫn phải kiểm quyền khi API được gọi?
8. WorkManager đã chạy thành công có làm quyền đọc vô thời hạn không?

**Gợi ý trả lời:** route chỉ biết ID/vị trí; UI phải che ngay và backend/repository phải enforce quyền; privateBody/canRead dễ stale và nhạy cảm; offline tùy chính sách có thẩm quyền; pop là side effect phải có guard; unit test xác minh logic quyền, ActivityScenario xác minh Activity recreation; backend là ranh giới quyền; sync success không phải authorization.

## 21. Checklist nghiệm thu

- [ ] Dùng **rememberNavBackStack** với các key **@Serializable NavKey**.
- [ ] NavKey chi tiết chỉ giữ **noteId** hoặc đầu vào nhỏ, không có body/token/canRead đã lưu.
- [ ] **NavDisplay** có entryProvider và hành vi Back không pop root ngoài ý định.
- [ ] Phân biệt saved back stack, entry saveable state và ViewModel/Room data.
- [ ] Khi dùng ViewModel theo NavEntry, cấu hình decorators và DI tương ứng.
- [ ] Sau restore, UI bắt đầu **Checking**, không render note trước khi có quyền.
- [ ] Quyền đọc xác minh với **session hiện tại + noteId + policy hiện tại**.
- [ ] Nguồn quyền có cơ chế revalidate khi RESUME và phản ánh quyền bị thu hồi.
- [ ] Chuyển tài khoản/logout không giữ nội dung nhạy cảm của account cũ trên UI.
- [ ] Không dùng dữ liệu Room còn tồn tại làm bằng chứng cấp quyền.
- [ ] Có chính sách riêng cho offline, không tự coi cache Granted là quyền mãi mãi.
- [ ] Deep link, notification và restore dùng cùng cổng kiểm tra.
- [ ] Backend enforce quyền theo từng request và bảo vệ dữ liệu lưu trữ.
- [ ] Note bị xóa/không được phép có thông báo và lối quay lại an toàn.
- [ ] Không điều hướng bằng side effect trong thân Composable.
- [ ] Unit test cho revoke/session change, UI test nội dung bị gỡ và test Android restoration.
- [ ] ActivityScenario.recreate không bị nhầm với process death do hệ thống.
- [ ] WorkManager sync và quyền đọc/ghi được quản lý như những trách nhiệm riêng.
- [ ] Đã kiểm tra ứng dụng trên Emulator/thiết bị sau thay đổi cấu hình, logout và nâng cấp.

## 22. Tổng kết

**rememberNavBackStack** của **Navigation 3** giúp Android khôi phục **ý định điều hướng** bằng các khóa **NavKey có @Serializable**. Nó có thể đưa người dùng trở lại **NotesHome → NoteDetails(42)** sau xoay màn hình hoặc process death có saved state hợp lệ. Nhưng **khôi phục route không có nghĩa khôi phục quyền mở ghi chú**.

Trong ứng dụng Kotlin và Jetpack Compose có **ViewModel, Room, Flow và WorkManager**, chuỗi xử lý đúng là:

**Restored NoteDetails(noteId) → Checking → kiểm tra current session, current note và current permission → chỉ Allowed mới render dữ liệu**.

Khi logout, đổi tài khoản, ghi chú bị xóa, quyền bị thu hồi hoặc không thể xác minh do mạng, UI phải che nội dung và phản hồi theo chính sách. Navigation giữ khóa, ViewModel giữ trạng thái màn hình, repository/backend quyết định quyền, Room lưu dữ liệu và WorkManager đồng bộ. Tách các trách nhiệm ấy giúp ứng dụng vừa **quay lại đúng màn hình**, vừa **không tự mở lại thông tin mà tài khoản hiện tại không còn được xem**.

### Tài liệu tham khảo

- [Android Developers — Navigation 3: Basics](https://developer.android.com/guide/navigation/navigation-3/basics)
- [Android Developers — Save and manage navigation state](https://developer.android.com/guide/navigation/navigation-3/save-state)
- [Android Developers — Basic Saveable Recipe](https://developer.android.com/guide/navigation/navigation-3/recipes/basicsaveable)
- [Android Developers — Basic DSL Recipe](https://developer.android.com/guide/navigation/navigation-3/recipes/basicdsl)
- [Android Developers — NavEntry decorators](https://developer.android.com/guide/navigation/navigation-3/naventrydecorators)
- [Android Developers — Navigation 3 deep links](https://developer.android.com/guide/navigation/navigation-3/deep-links)
- [Android Developers — rememberNavBackStack API](https://developer.android.com/reference/kotlin/androidx/navigation3/runtime/rememberNavBackStack.composable)
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing)


