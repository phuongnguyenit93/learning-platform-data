# Giữ kiến trúc có thể kiểm thử và tránh phụ thuộc vòng

## 1. Vấn đề cần giải quyết

Ứng dụng di động thường bắt đầu từ vài màn hình, nhưng sau đó phải kết nối cơ sở dữ liệu, máy chủ, SDK thiết bị, hệ thống thông báo và các tác vụ chạy nền. Nếu mỗi phần được phép gọi trực tiếp mọi phần còn lại, sửa một chức năng nhỏ có thể ảnh hưởng toàn bộ ứng dụng. Các bài kiểm thử cũng trở nên chậm hoặc phụ thuộc vào thiết bị, mạng và tài khoản thật.

Trong chương **Kiến trúc ứng dụng**, bài học này tập trung vào hai mục tiêu liên quan chặt chẽ:

1. **Kiến trúc có thể kiểm thử (testable architecture):** quy tắc nghiệp vụ có thể được kiểm chứng độc lập; những thành phần cần Android/iOS, SDK, cơ sở dữ liệu hoặc mạng có thể được thay thế bằng đối tượng giả trong đúng phạm vi kiểm thử.
2. **Tránh phụ thuộc vòng (circular dependencies):** các mô-đun hoặc thành phần không tạo thành chuỗi phụ thuộc quay lại chính chúng, khiến mã khó xây dựng, khó thay thế và khó hiểu.

Ví dụ xuyên suốt là một ứng dụng **Ghi chú ngoại tuyến** cho Android và iOS. Người dùng có thể tạo ghi chú khi mất mạng, lưu trên thiết bị, sau đó đồng bộ khi mạng trở lại. Ứng dụng còn có thể xin quyền truy cập ảnh đính kèm và sắp lịch đồng bộ nền. Dù viết bằng SDK native hoặc kết hợp một giải pháp đa nền tảng, các ranh giới giữa **giao diện, nghiệp vụ và hạ tầng** cần được xác định rõ.

Sau khi học, bạn có thể vẽ sơ đồ phụ thuộc, phát hiện vòng phụ thuộc, áp dụng nguyên tắc đảo ngược phụ thuộc, tổ chức điểm khởi tạo ứng dụng và thiết kế kiểm thử theo từng tầng; đồng thời hiểu rằng tách thành nhiều mô-đun **không tự động** tạo ra một kiến trúc tốt.

## 2. Phụ thuộc là gì? Phụ thuộc vòng là gì?

Một thành phần A **phụ thuộc** vào B nếu A cần tên kiểu, hợp đồng, hàm hoặc hành vi của B để thực hiện công việc. Phụ thuộc có thể xuất hiện ở nhiều mức:

| Loại phụ thuộc | Dấu hiệu điển hình | Ví dụ mobile |
|---|---|---|
| **Phụ thuộc mã nguồn / biên dịch** | A import kiểu hoặc thư viện của B; một module build khai báo phụ thuộc module khác. | Module UI import trực tiếp lớp SQLite cụ thể. |
| **Phụ thuộc hành vi lúc chạy** | A gọi chức năng của B thông qua interface, callback hoặc dịch vụ. | ViewModel gọi use case lưu ghi chú. |
| **Phụ thuộc dữ liệu / giao thức** | Hai thành phần phải thống nhất schema, sự kiện hoặc API. | Client và server thống nhất định dạng ghi chú, phiên bản đồng bộ. |
| **Phụ thuộc vòng đời** | Thành phần giữ tham chiếu, callback hoặc công việc còn hoạt động sau khi một đối tượng giao diện kết thúc. | Một listener của SDK giữ Activity hoặc UIViewController lâu hơn cần thiết. |

**Phụ thuộc vòng ở mức mô-đun** xảy ra khi có đường đi A → B → C → A. Các build system như Gradle có thể từ chối vòng phụ thuộc giữa các module, hoặc nhóm phải gom mã vào một module lớn để tránh lỗi build; dù có biên dịch được, sự phụ thuộc hai chiều giữa các gói/lớp vẫn gây khó thay đổi.

Ví dụ sai:

~~~mermaid
flowchart LR
    F[feature-notes] -->|Gọi trực tiếp| D[data-notes]
    D -->|Gọi lại lớp màn hình| F
~~~

Tầng giao diện cần tầng dữ liệu để lưu ghi chú, nhưng tầng dữ liệu lại import và gọi lớp của màn hình để hiện thông báo “Lưu xong”. Khi thay màn hình, tầng dữ liệu cũng phải thay; việc kiểm thử database cần kéo theo UI. Nếu tách thành hai module biên dịch độc lập, hai mũi tên này còn tạo vòng phụ thuộc module.

**Chú ý:** sự kiện nghiệp vụ có thể di chuyển theo hai chiều lúc chạy, nhưng **hướng phụ thuộc mã nguồn** vẫn có thể một chiều. Ví dụ UI gọi interface Repository; repository cung cấp dòng dữ liệu mà UI đăng ký quan sát. Dữ liệu có thể đi ngược về UI mà module data không cần import kiểu của UI.

## 3. Dấu hiệu kiến trúc đang khó kiểm thử

| Triệu chứng | Nguyên nhân có thể | Hậu quả khi kiểm thử |
|---|---|---|
| Muốn kiểm tra phép tính nghiệp vụ phải chạy emulator/simulator. | Logic nghiệp vụ nằm trong Activity, ViewController, widget hoặc lớp SDK. | Test chậm, phụ thuộc vòng đời và môi trường. |
| Unit test phải có Wi-Fi, server thật hoặc database production. | Lớp nghiệp vụ khởi tạo client hạ tầng trực tiếp. | Khó tái hiện lỗi mạng và các trường hợp hiếm. |
| Test thành công riêng lẻ nhưng thất bại khi chạy cùng nhau. | Trạng thái toàn cục, singleton có thể thay đổi, thứ tự khởi tạo không rõ. | Test không ổn định, phụ thuộc thứ tự chạy. |
| Thay thư viện lưu trữ buộc sửa hàng loạt màn hình. | UI dùng trực tiếp API của thư viện cơ sở dữ liệu. | Không thể thử song song hoặc thay implementation dễ dàng. |
| Một lớp biết cả trạng thái View, mã HTTP, bảng SQL và quyền thiết bị. | Trách nhiệm chồng chéo; thiếu ranh giới. | Cần tạo nhiều mock, khó xác định điều gì bị lỗi. |
| Mỗi lần thêm tính năng lại thêm một tham chiếu ngược về module trước đó. | Các module phụ thuộc qua lại, giao diện hợp đồng đặt sai chỗ. | Khó build độc lập và khó kiểm tra ranh giới. |
| Tác vụ nền cần một Activity đang mở. | Lớp sync giữ đối tượng UI hoặc logic sync nằm trong màn hình. | Không kiểm thử được trạng thái app bị đóng/nền đúng cách. |

Không nên suy ra rằng cứ dùng dependency injection (DI) hoặc viết nhiều interface là đã kiểm thử tốt. **Khả năng kiểm thử đến từ trách nhiệm rõ ràng, phụ thuộc có thể kiểm soát và kết quả có thể quan sát**, còn DI là một công cụ hỗ trợ.

## 4. Nguyên tắc phân tách trách nhiệm và hướng phụ thuộc

Một cách tổ chức phổ biến là:

- **UI / presentation:** hiển thị màn hình, nhận thao tác, đưa ra trạng thái UI; ví dụ Android ViewModel, SwiftUI view model hoặc state holder trong Flutter/React Native.
- **Domain / business:** quy tắc nghiệp vụ và use case; nên hạn chế tối đa phụ thuộc vào UI framework, database, HTTP và API hệ điều hành.
- **Data / infrastructure:** triển khai truy cập database, HTTP, hệ thống tệp, SDK native, notification, quyền và bộ lập lịch khi thích hợp.
- **Composition root:** nơi khởi tạo và nối các implementation với interface, thường ở tầng app/entry point hoặc cấu hình dependency injection.

Ví dụ hướng phụ thuộc mã nguồn:

~~~mermaid
flowchart TD
    App[app - Composition root] --> UI[feature-notes / UI]
    App --> Data[data-notes / Implementation]
    UI --> Domain[core-domain / Contracts, use cases]
    Data --> Domain
    Data --> SDK[Database, HTTP, OS SDK]
~~~

Các mũi tên **biểu thị phụ thuộc mã nguồn**, không phải luồng dữ liệu thực thi. Khi người dùng bấm Lưu, lệnh chạy từ UI → use case → repository implementation, nhưng khi biên dịch, cả UI và implementation cùng phụ thuộc vào **hợp đồng ở domain**. Domain không import implementation.

Một quy tắc hữu ích:

> **Mô-đun có chính sách nghiệp vụ ổn định không nên cần biết tên màn hình hay công nghệ lưu trữ cụ thể.**

Không bắt buộc mọi ứng dụng phải có chính xác bốn module. Với dự án nhỏ, các tầng có thể chỉ là package trong một module. Ranh giới trách nhiệm và hướng gọi rõ ràng quan trọng hơn số lượng module.

### 4.1. Nguyên tắc đảo ngược phụ thuộc (DIP)

Nếu use case trực tiếp tạo một lớp SQLite cụ thể, thì code nghiệp vụ phụ thuộc một lựa chọn hạ tầng:

~~~kotlin
// Minh họa cách kết dính chặt, không phải mẫu cần áp dụng.
class SaveNote {
    private val storage = SqliteNoteStorage() // Hạ tầng bị tạo cứng tại đây.

    suspend fun execute(note: Note) {
        storage.insert(note)
    }
}
~~~

Khi cần thử lưu lỗi, đổi sang database khác hoặc chạy logic trên JVM mà không có Android, lớp nghiệp vụ bị vướng implementation. Cách thiết kế linh hoạt hơn là **hợp đồng do tầng cần sử dụng sở hữu**:

~~~kotlin
// core-domain: không import Android, SQLite hoặc HTTP.
data class Note(val id: String, val content: String)

interface NoteRepository {
    suspend fun saveLocally(note: Note)
    suspend fun getById(id: String): Note?
}

class SaveNote(private val notes: NoteRepository) {
    suspend operator fun invoke(note: Note) {
        require(note.content.isNotBlank()) {
            "Nội dung ghi chú không được rỗng"
        }
        notes.saveLocally(note)
    }
}
~~~

Implementation được đặt ở tầng data:

~~~kotlin
// data-notes: phụ thuộc core-domain và SDK database phù hợp.
class SqliteNoteRepository(
    private val dao: NoteDao
) : NoteRepository {
    override suspend fun saveLocally(note: Note) {
        dao.upsert(note.toEntity())
    }

    override suspend fun getById(id: String): Note? =
        dao.findById(id)?.toDomain()
}
~~~

`NoteDao`, `toEntity()` và `toDomain()` là các thành phần hạ tầng **được lược bớt trong ví dụ**; khi hiện thực, nhóm phải định nghĩa chúng theo Room/SQLite hoặc cơ chế lưu trữ đã chọn. Điểm quan trọng là `SaveNote` chỉ thấy `NoteRepository`, không cần biết SQL chạy thế nào.

### 4.2. Nơi nối các thành phần: composition root

Ở tầng khởi tạo ứng dụng, một nơi duy nhất có thể tạo implementation và truyền vào use case:

~~~kotlin
// app / composition root - mã minh họa
val repository: NoteRepository = SqliteNoteRepository(noteDao)
val saveNote = SaveNote(repository)
val editor = NoteEditorController(saveNote)
~~~

`noteDao` là đối tượng đã được khởi tạo trong hạ tầng và `NoteEditorController` đại diện cho lớp điều phối UI do ứng dụng tự định nghĩa. Có thể dùng constructor injection thủ công, Hilt/Koin trên Android, các factory trên iOS hoặc cơ chế DI của framework đa nền tảng. **Tên thư viện DI không thay đổi hướng phụ thuộc:** nơi khởi tạo được phép biết cả contract và implementation; code nghiệp vụ thì không.

Tránh tạo dependency bằng cách truy cập một service locator toàn cục từ sâu trong use case. Cách đó che giấu đầu vào thật của lớp và thường khiến kiểm thử phải cấu hình trạng thái toàn cục.

## 5. Vì sao interface giúp kiểm thử, và khi nào không nên tạo thêm?

Interface hiệu quả khi nó tạo ra **ranh giới có biến thiên hoặc tác động phụ**, chẳng hạn database, API server, bộ đếm thời gian, quyền truy cập, nguồn định vị hoặc dịch vụ gửi tệp. Khi kiểm thử, có thể thay implementation thật bằng một **fake** có hành vi kiểm soát được.

Một đối tượng **fake** có thể lưu dữ liệu trong bộ nhớ và có logic đơn giản; **mock** thường được cấu hình để trả lời và xác nhận lời gọi; **stub** cung cấp dữ liệu cố định; **spy** ghi nhận tương tác. Trong giao tiếp hàng ngày các thuật ngữ có thể bị dùng lẫn nhau, nhưng khi viết test nên nói rõ đang kiểm tra **kết quả** hay **số lần/hình thức gọi**.

Không cần tạo interface một phương thức chỉ để bọc mọi lớp thuần không có rủi ro thay thế. Ví dụ một hàm chuẩn hóa tên ghi chú không truy cập I/O có thể kiểm thử trực tiếp. Quá nhiều lớp mỏng không có nhiệm vụ thực dễ làm mã khó đọc và che giấu phụ thuộc thật.

### 5.1. Ví dụ unit test không cần thiết bị hay mạng

Sử dụng `NoteRepository` và `SaveNote` ở trên, tạo fake đơn giản:

~~~kotlin
class FakeNoteRepository : NoteRepository {
    val stored = mutableMapOf<String, Note>()

    override suspend fun saveLocally(note: Note) {
        stored[note.id] = note
    }

    override suspend fun getById(id: String): Note? = stored[id]
}
~~~

Kiểm tra nghiệp vụ với thư viện coroutine test (ví dụ `kotlinx-coroutines-test`) và framework test đã cấu hình:

~~~kotlin
@Test
fun saveNotePersistsValidContent() = runTest {
    val fake = FakeNoteRepository()
    val useCase = SaveNote(fake)

    useCase(Note(id = "n1", content = "Mua sữa"))

    assertEquals("Mua sữa", fake.getById("n1")?.content)
}

@Test
fun saveNoteRejectsBlankContent() = runTest {
    val fake = FakeNoteRepository()
    val useCase = SaveNote(fake)

    assertFailsWith<IllegalArgumentException> {
        useCase(Note(id = "n2", content = "  "))
    }
    assertNull(fake.getById("n2"))
}
~~~

Hai test minh họa ý định, không phải file độc lập có thể biên dịch nếu chưa thêm import, thư viện test và lớp trong dự án. Chúng chứng minh một thuộc tính quan trọng: **kiểm thử logic lưu hợp lệ và từ chối đầu vào không cần mở màn hình, gọi server hay chạm SQLite**.

Test trên dùng `assertFailsWith` với lambda không phải `suspend`; lời gọi `useCase` là hàm `suspend`. Trong Kotlin, hàm `assertFailsWith` nhận lambda đồng bộ được inline nên có thể gọi trong thân `runTest`; nếu dùng assertion library khác hoặc API không inline, cần đổi sang cách bắt ngoại lệ tương thích với coroutine.

### 5.2. Test double phải phản ánh ranh giới thật

Một fake trả thành công mọi trường hợp có thể che lỗi trong code điều phối. Muốn kiểm tra retry, ngoại tuyến hoặc xung đột, cần chủ động cho fake ném lỗi hoặc trả kết quả chậm. Ví dụ repository fake có thể giữ cờ `failNextSave`; test kiểm tra ViewModel chuyển từ SAVING sang ERROR khi có lỗi, và không mất văn bản người dùng đang nhập.

Không sử dụng fake của `NoteRepository` để tuyên bố tầng SQLite hoặc mã migration đã chính xác. **Unit test domain** chứng minh quy tắc nghiệp vụ; **integration test** với database thật hoặc cấu hình gần thật mới kiểm tra mapping, transaction và migration.

## 6. Các kiểu vòng phụ thuộc thường gặp và cách tháo

### 6.1. Hai feature gọi trực tiếp qua lại

Ví dụ `feature-notes` cần mở màn hình đăng nhập khi token hết hạn, còn `feature-auth` import `feature-notes` để quay lại màn hình trước đó.

~~~mermaid
flowchart LR
    N[feature-notes] --> A[feature-auth]
    A --> N
~~~

**Hướng sửa:** chuyển việc điều hướng liên feature về một **navigation coordinator** tại tầng app, hoặc định nghĩa hợp đồng điều hướng ở một module chung phù hợp. Feature phát ra **ý định** cần đăng nhập; nơi điều phối quyết định màn hình tiếp theo. Auth không cần biết class của Notes, và Notes không cần trực tiếp khởi tạo class của Auth.

Không nên giải quyết bằng cách đặt mọi feature vào một module; cách đó có thể xóa lỗi vòng ở cấp build nhưng **giữ nguyên phụ thuộc khái niệm**.

### 6.2. Data gọi ngược UI để báo kết quả

Ví dụ repository lưu ghi chú rồi trực tiếp gọi `NotesActivity.showSavedToast()`. Data phụ thuộc vào UI nên khó tái sử dụng cho tác vụ nền hoặc test.

**Hướng sửa:** repository trả kết quả hoặc công bố dòng dữ liệu theo contract; ViewModel/Presenter quan sát và quyết định hiển thị snackbar, toast hoặc trạng thái. Lúc công việc đồng bộ chạy ở nền, repository không cần UI tồn tại.

### 6.3. Domain import hạ tầng vì muốn dùng một kiểu tiện lợi

Ví dụ use case trả về trực tiếp `Retrofit.Response<NoteDto>` hoặc `RoomEntity` cho UI. Domain phụ thuộc framework HTTP hoặc schema database, còn data lại cần domain: dễ tạo mối phụ thuộc hai chiều hoặc rò rỉ chi tiết triển khai.

**Hướng sửa:** định nghĩa kiểu miền như `Note` và kết quả nghiệp vụ như `SaveResult` ở domain; tầng data thực hiện mapping từ HTTP/database sang kiểu miền. Đừng đưa mọi trạng thái HTTP vào domain nếu nghiệp vụ không cần chúng.

### 6.4. Sự kiện hoặc callback che giấu vòng phụ thuộc

Thay gọi trực tiếp bằng event bus không đương nhiên làm kiến trúc dễ kiểm thử. Nếu Module A chỉ hoạt động sau khi B gửi event bí mật, trong khi B lại đợi một event từ A, đó vẫn là **vòng phụ thuộc hành vi**. Cần ghi rõ hợp đồng sự kiện, quyền sở hữu state, thứ tự xử lý và hành vi khi event đến muộn hoặc bị lặp.

Trong hệ thống bất đồng bộ, một callback có thể tạo **chu kỳ xử lý vô hạn** nếu A cập nhật B, B phát thông báo làm A lại cập nhật B. Cần phân biệt thay đổi state thực với thông báo lặp, dùng idempotency/version và tránh phát lại khi giá trị không đổi.

### 6.5. Chu kỳ tham chiếu đối tượng khác chu kỳ module

Trên iOS dùng ARC, hai đối tượng giữ **strong reference** lẫn nhau có thể tạo retain cycle. Đây là vấn đề quản lý bộ nhớ, **khác với vòng phụ thuộc build**. Ví dụ closure được giữ bởi ViewController, lại capture mạnh chính ViewController. Khi thích hợp, dùng `[weak self]` và quản lý vòng đời subscription/task để tránh giữ UI lâu hơn cần thiết.

Trên Android, các tham chiếu callback/listener hoặc coroutine chạy trong scope không phù hợp cũng có thể giữ Activity/Fragment lâu hơn dự kiến. Cần hủy đăng ký listener và gắn tác vụ vào lifecycle đúng cách. **Tách module không tự động sửa memory leak**, và dùng weak reference không thay thế thiết kế vòng đời rõ ràng.

## 7. Phát hiện vòng phụ thuộc bằng sơ đồ và công cụ

Khi nhiều module xuất hiện, hãy mô hình hóa chúng thành **đồ thị có hướng**: mỗi node là module hoặc package, mỗi cạnh A → B là “A phụ thuộc mã nguồn vào B”. Một đồ thị phụ thuộc module lành mạnh thường là **DAG** (Directed Acyclic Graph), nghĩa là không có đường đi từ một node quay lại chính nó qua các cạnh phụ thuộc.

Ví dụ cấu trúc Kotlin/Android minh họa:

~~~text
:app
  ├──> :feature:notes
  └──> :data:notes

:feature:notes ──> :core:domain
:data:notes    ──> :core:domain
~~~

Ở đây, `:app` đóng vai trò composition root; `:feature:notes` không cần import `:data:notes`, nên có thể thử UI bằng fake repository. Ví dụ cấu hình phụ thuộc Gradle Kotlin DSL:

~~~kotlin
// feature/notes/build.gradle.kts — phần dependencies minh họa
dependencies {
    implementation(project(":core:domain"))
}

// data/notes/build.gradle.kts — phần dependencies minh họa
dependencies {
    implementation(project(":core:domain"))
}

// app/build.gradle.kts — phần dependencies minh họa
dependencies {
    implementation(project(":feature:notes"))
    implementation(project(":data:notes"))
}
~~~

Các khối trên thể hiện **ba tệp Gradle khác nhau**, không đặt ba khối `dependencies` này vào một tệp duy nhất. Cấu trúc thật phải còn khai báo module, plugin và cơ chế DI phù hợp. Trên iOS, ý tưởng tương đương áp dụng cho Swift Package Manager targets, frameworks và các hợp đồng ở module trung lập. Với dự án đa nền tảng, cũng cần kiểm tra hướng phụ thuộc giữa mã chia sẻ và adapter native.

**Quy trình rà soát:**

1. Vẽ hoặc xuất đồ thị module từ cấu hình build và sơ đồ import.
2. Tìm đường A → B → A hoặc A → B → C → A; tại mỗi cạnh xác định **vì sao** phải import.
3. Quyết định thành phần nào **sở hữu hợp đồng**: thường là module nghiệp vụ hoặc module abstraction nhỏ được cả bên sử dụng và implementation biết đến.
4. Chuyển việc ghép implementation về composition root; xóa import ngược và các API xuyên tầng không cần thiết.
5. Build lại các module liên quan, kiểm tra test và bổ sung quy ước kiến trúc để ngăn cạnh sai xuất hiện trở lại.

Trong dự án lớn, có thể thêm kiểm tra dependency graph hoặc quy tắc import vào CI. Tuy nhiên **công cụ build chỉ tìm được những vòng nó có thể quan sát**; vòng hành vi qua event bus, service locator hay callback vẫn cần review thiết kế và integration test.

## 8. Tổ chức kiểm thử theo đúng ranh giới

Một kiến trúc dễ kiểm thử không có nghĩa mọi test đều phải dùng mock. Cần kết hợp nhiều cấp:

| Cấp kiểm thử | Phần cần xác nhận | Đối tượng thật / fake phù hợp | Điều cần tránh |
|---|---|---|---|
| **Unit test nghiệp vụ** | Quy tắc nhập liệu, hợp nhất ghi chú, chọn thao tác retry. | Domain thật và repository/clock fake. | Kéo Android context hoặc server vào bài test logic. |
| **Unit test state holder** | Sự kiện → loading/thành công/lỗi; xử lý response đến muộn. | ViewModel/Presenter/reducer thật; use case fake hoặc repository fake. | Chỉ assert số lần gọi hàm mà bỏ qua state đầu ra. |
| **Integration test dữ liệu** | DAO, migration, transaction, mapping, conflict resolution. | Cơ sở dữ liệu thật trong môi trường kiểm thử được cô lập, test server khi cần. | Dùng fake trong bộ test duy nhất rồi tin migration thật an toàn. |
| **Test API/contract** | Yêu cầu và phản hồi đúng schema, phiên bản client cũ còn tương thích. | Client/API adapter thực với mock server hoặc môi trường kiểm thử phù hợp. | Phụ thuộc vào API production dễ thay đổi. |
| **UI / thiết bị thực** | Navigation, cấp/từ chối quyền, cấu hình, vòng đời, camera/Bluetooth. | Emulator/simulator và thiết bị thật đại diện. | Chỉ kiểm tra logic bằng unit test rồi bỏ qua giới hạn OS. |
| **Kiểm thử tác vụ nền** | Lập lịch, retry, mất mạng, xử lý app bị dừng/khôi phục. | Cơ chế test của scheduler và phép thử có điều kiện trên OS thật. | Giả định tác vụ luôn chạy đúng giờ hoặc UI luôn đang mở. |

Đối với dữ liệu ngoại tuyến, **đường nâng cấp từ phiên bản đã phát hành** quan trọng không kém cài đặt mới. Test migration nên bắt đầu từ schema và dữ liệu đại diện của phiên bản cũ rồi kiểm tra tính toàn vẹn sau cập nhật. Thử ngắt mạng, tái kết nối, thao tác lặp và trường hợp client cũ nói chuyện với server mới.

### 8.1. Kiểm tra race condition trong state holder

Giả sử người dùng tìm kiếm hai lần: request A gửi trước request B, nhưng B trả kết quả trước. Nếu ViewModel luôn gán kết quả mới nhận vào UI, kết quả A đến muộn có thể ghi đè B. Một thiết kế dễ kiểm thử sẽ quy định chỉ chấp nhận response của request còn hiệu lực (ví dụ có `requestId` hoặc phiên bản truy vấn), và unit test cố ý đảo thứ tự callback.

Tương tự, khi đồng bộ, **đã lưu cục bộ** và **đã đồng bộ máy chủ** là hai trạng thái khác nhau. Việc kiểm thử có thể xác nhận màn hình không hiển thị “Đã đồng bộ” khi repository chỉ mới ghi SQLite.

### 8.2. Không biến unit test thành test chi tiết implementation

Kiểm thử nên phản ánh hợp đồng: “ghi chú hợp lệ được lưu”, “dữ liệu không mất khi offline”, “lỗi được thông báo”, “không đồng bộ hai lần vô ích”. Tránh kiểm tra cứng thứ tự từng hàm nội bộ nếu thứ tự đó không phải yêu cầu. Nếu refactor hợp lệ làm thay đổi chi tiết nhưng không đổi hành vi, test tốt vẫn nên giữ giá trị.

## 9. Vai trò của Android, iOS và giải pháp đa nền tảng

### 9.1. Android native

Với Android, có thể phân chia `:app`, `:feature:*`, `:core:domain`, `:data:*`; ViewModel nhận use case qua constructor; Room, Retrofit và WorkManager được đóng gói ở lớp hạ tầng phù hợp. Dùng lifecycle-aware collection để không giữ UI quá hạn. **WorkManager không nên giữ Activity hoặc ViewModel**; worker giải quyết công việc qua repository/use case được cấp phụ thuộc phù hợp.

### 9.2. iOS native

Với SwiftUI/UIKit, giao diện và state holder có thể phụ thuộc vào protocol nghiệp vụ; adapter mạng/lưu trữ triển khai protocol ở lớp hạ tầng, được nối tại app/composition root. Dùng task cancellation, vòng đời Scene và quy tắc bộ nhớ ARC để kiểm soát callback. Protocol đặt ở module cần sử dụng giúp giảm import ngược từ domain sang framework UI.

### 9.3. Giải pháp đa nền tảng

Với Flutter/React Native hoặc hệ chia sẻ logic phù hợp, có thể đặt hợp đồng use case/repository ở phần chung và giữ **adapter theo hệ điều hành** để xử lý API quyền, camera, Bluetooth, push notification và tác vụ nền. Điểm cần kiểm soát là code dùng chung không bị gắn cứng vào một plugin hay một API OS theo cách buộc tất cả feature phải kéo theo dependency không cần thiết.

Không phải mọi loại mã đều nên chia sẻ. Một tính năng bắt buộc dùng SDK gốc có thể được triển khai bằng module native riêng; chỉ giao diện contract và mô hình dữ liệu cần thống nhất. **Chọn framework không thay thế việc thiết kế ranh giới phụ thuộc và kiểm thử trên hai OS.**

## 10. Tình huống thực tế: ứng dụng ghi chú bị vòng phụ thuộc

Giả sử đội phát triển có ba module: `notes-ui`, `sync-data` và `auth-ui`. Lúc đầu:

- `notes-ui` gọi trực tiếp lớp `SyncManager` của `sync-data` để gửi ghi chú.
- `sync-data` import `NotesScreen` để yêu cầu hiển thị tiến trình đồng bộ và import `LoginScreen` để mở đăng nhập khi token hết hạn.
- `auth-ui` import `notes-ui` để điều hướng về màn hình ghi chú sau đăng nhập.

Những phụ thuộc này làm mỗi thay đổi giao diện kéo theo data và khó chạy unit test độc lập. Có thể thiết kế lại:

1. **Domain sở hữu hợp đồng:** `NoteRepository`, `SyncNotes`, `AuthSession` hoặc giao diện truy cập thông tin xác thực cần thiết cho use case; các hợp đồng không import lớp màn hình.
2. **Data triển khai hợp đồng:** lưu cục bộ, đồng bộ, retry và xử lý HTTP; data trả lỗi nghiệp vụ như `AuthenticationRequired`, không điều hướng trực tiếp.
3. **UI quản lý hiển thị:** màn hình quan sát trạng thái lưu/đồng bộ, gửi event người dùng, không trực tiếp gọi lớp SQL.
4. **App điều phối liên feature:** khi nhận yêu cầu đăng nhập, navigation coordinator hiển thị luồng auth; khi đăng nhập thành công, điều hướng dựa trên trạng thái hoặc đích đã ghi nhận.
5. **Background worker độc lập UI:** nhận phụ thuộc dữ liệu qua contract; tiếp tục xử lý những công việc được OS cho phép ngay cả khi màn hình đã đóng.

Sơ đồ sau thể hiện hướng phụ thuộc mã nguồn đã sửa:

~~~mermaid
flowchart TB
    App[app / navigator / DI] --> Notes[notes-ui]
    App --> Auth[auth-ui]
    App --> Sync[sync-data]
    Notes --> Domain[core-domain contracts]
    Auth --> Domain
    Sync --> Domain
    App --> Worker[background adapter]
    Worker --> Domain
~~~

Lưu ý: worker thực tế có thể cần phụ thuộc vào phần triển khai data hoặc được composition root cung cấp repository bằng cơ chế DI. Sơ đồ ưu tiên làm rõ **hướng phụ thuộc của mã nghiệp vụ**; cần đối chiếu chính xác bằng đồ thị module/build khi triển khai.

### 10.1. Các phép kiểm thử sau khi tách

| Tình huống | Kiểm tra cần chạy | Điều được xác nhận |
|---|---|---|
| Người dùng lưu ghi chú khi không có mạng. | Unit test use case với fake; integration test database. | Dữ liệu được lưu cục bộ, trạng thái chưa đồng bộ rõ ràng. |
| Token hết hạn trong lần đồng bộ. | Test `SyncNotes` trả trạng thái/lỗi yêu cầu xác thực; test coordinator điều hướng. | Data không gọi trực tiếp màn hình đăng nhập. |
| Người dùng rời màn hình khi sync đang chạy. | Test vòng đời UI và test work scheduler. | Tác vụ không giữ màn hình, UI không nhận callback sau khi hủy sai cách. |
| Android/iOS cập nhật ứng dụng lên schema mới. | Test migration trên dữ liệu từ phiên bản cũ. | Không mất ghi chú hoặc hàng đợi đang chờ. |
| API server trả phản hồi chậm, lỗi lặp. | Integration test retry/idempotency với server giả lập. | Không nhân đôi bản ghi và lỗi có thể phục hồi. |

Nếu tất cả kiểm thử này đạt, nhóm có bằng chứng tốt hơn rằng ranh giới đã hoạt động. Tuy nhiên, **không thể kết luận mọi thiết bị sẽ chạy giống nhau** chỉ từ unit test; quyền, tác vụ nền và hành vi hệ điều hành vẫn phải được thử trên Android/iOS mục tiêu.

## 11. Sai lầm hay gặp

| Sai lầm | Vì sao gây vấn đề | Cách xử lý |
|---|---|---|
| Tạo interface cho mọi class theo phong trào. | Phình số lượng file, khó lần theo luồng dữ liệu mà không tăng khả năng thay thế. | Ưu tiên abstraction ở ranh giới bất ổn hoặc tác động phụ. |
| Đặt interface repository trong module data rồi để domain import data. | Đảo ngược hướng phụ thuộc; use case không còn độc lập. | Đặt contract ở domain/module trung lập thích hợp, implementation ở data. |
| Cho data import class Activity/ViewController để báo lỗi. | Tạo phụ thuộc ngược và giữ UI quá vòng đời. | Trả kết quả hoặc state; UI quyết định thông báo. |
| Dùng event bus để xóa import nhưng không mô tả hợp đồng. | Vòng phụ thuộc hành vi bị giấu và thứ tự event không kiểm soát. | Rõ ràng hóa contract, nguồn state và idempotency. |
| Chỉ có unit test với mock, không test integration. | SQL mapping, schema migration và SDK thật có thể lỗi dù mock luôn đúng. | Thêm test tích hợp cho hạ tầng quan trọng. |
| Dùng service locator toàn cục trong use case. | Ẩn dependency, test bị ảnh hưởng bởi trạng thái dùng chung. | Constructor injection và composition root rõ ràng. |
| Đưa logic đồng bộ nền vào ViewModel. | Công việc có thể ngừng khi màn hình hết vòng đời. | Chuyển yêu cầu bền vững qua repository/scheduler phù hợp. |
| Chia quá nhiều module chỉ vì muốn DAG hoàn hảo. | Build, CI và điều hướng mã phức tạp hơn nhu cầu sản phẩm. | Chọn ranh giới có trách nhiệm rõ và lợi ích thực tế. |

## 12. Checklist tự rà soát kiến trúc

- [ ] Có sơ đồ phụ thuộc mã nguồn giữa các module hoặc package; không tồn tại A → B → A.
- [ ] Tầng nghiệp vụ không import View, Activity, ViewController, SQL/HTTP client cụ thể hoặc đối tượng SDK nếu không có lý do thiết kế rõ ràng.
- [ ] Interface được đặt ở module sở hữu hợp đồng, implementation có thể thay bằng fake khi unit test.
- [ ] Composition root chịu trách nhiệm tạo/nối implementation; use case không phụ thuộc service locator toàn cục.
- [ ] UI hiển thị state và kết quả nghiệp vụ, không tự thực hiện công việc nền bền vững.
- [ ] Trạng thái offline, lưu cục bộ, chờ đồng bộ, đã đồng bộ và lỗi được phân biệt.
- [ ] Có test đơn vị cho nghiệp vụ và state holder, cùng test tích hợp cho database, API và migration.
- [ ] Phép thử quyền, vòng đời và tác vụ nền có kịch bản trên Android/iOS và thiết bị phù hợp.
- [ ] Callback, listener, coroutine/task được hủy hoặc giới hạn vòng đời đúng cách; không giữ UI ngoài ý muốn.
- [ ] Có quy tắc review/CI ngăn thêm dependency ngược và có tài liệu giải thích các ranh giới quan trọng.

## 13. Câu hỏi vận dụng

**Câu 1.** Module `feature-profile` import `data-user` để gọi SQL, còn `data-user` lại import `feature-profile` để gọi phương thức `showError`. Hãy chỉ ra vòng phụ thuộc và đề xuất cách sửa mà không cần gộp hai module.

**Câu 2.** Use case `UploadPhoto` dùng trực tiếp Android `Activity` để xin quyền ảnh. Muốn unit test trên JVM, nhóm nên thay đổi những trách nhiệm nào?

**Câu 3.** Ứng dụng có test `SaveNote` với fake repository và mọi test đều xanh. Vì sao vẫn phải test migration từ schema SQLite phiên bản trước?

**Câu 4.** Một worker đồng bộ giữ tham chiếu tới ViewModel để cập nhật màn hình. Chuyện gì có thể xảy ra khi người dùng đóng app? Nên tổ chức lại luồng kết quả như thế nào?

**Câu 5.** Nhóm thêm một event bus để không import trực tiếp giữa `auth` và `notes`. Khi token hết hạn, auth gửi event và notes gửi event yêu cầu auth lặp đi lặp lại. Việc loại bỏ import trực tiếp đã giải quyết phụ thuộc vòng chưa? Cần bổ sung quy tắc gì?

### Gợi ý tự đối chiếu

1. `feature-profile → data-user → feature-profile`. Đưa contract truy cập dữ liệu vào domain, data triển khai, màn hình quan sát kết quả; data không gọi View.
2. Phân tách điều phối xin quyền theo API UI/lifecycle và use case nghiệp vụ tải ảnh. Đưa trạng thái hoặc kết quả quyền qua abstraction thích hợp, test use case bằng fake, test xin quyền trên Android.
3. Fake không chạy SQL/DAO thật, không kiểm tra transaction, mapping hay chuyển đổi dữ liệu đã lưu; cần integration test với dữ liệu/schema cũ.
4. Worker có thể giữ UI quá hạn hoặc cập nhật đối tượng đã bị hủy. Worker ghi trạng thái vào nguồn dữ liệu bền vững; màn hình quan sát nguồn đó khi còn hoạt động.
5. Chưa. Vòng hành vi vẫn tồn tại dù vòng import biến mất. Cần hợp đồng event rõ, xác định bên điều phối, trạng thái xác thực có thẩm quyền, idempotency và điều kiện dừng.

## 14. Tài liệu tham khảo

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Dependency injection](https://developer.android.com/training/dependency-injection)
- [Android Developers — Test your app](https://developer.android.com/studio/test)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Apple Developer — SwiftUI](https://developer.apple.com/documentation/swiftui)
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest)
- [Swift — The Swift Programming Language](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/)

Khi hiện thực trên dự án thật, hãy đối chiếu tài liệu SDK, API và công cụ kiểm thử với phiên bản Android/iOS đang hỗ trợ. Các công cụ và chính sách hệ điều hành có thể thay đổi, nhưng nguyên tắc **hướng phụ thuộc rõ ràng, trách nhiệm tách bạch và kiểm thử theo hợp đồng** vẫn là cơ sở để đánh giá thiết kế.

**Kết luận:** kiến trúc dễ kiểm thử thường có nghiệp vụ độc lập hạ tầng, các thành phần nhận phụ thuộc qua hợp đồng rõ ràng và một nơi chịu trách nhiệm nối chúng. Tránh phụ thuộc vòng bằng cách kiểm tra cả đồ thị import/module lẫn vòng hành vi, đồng thời kiểm thử đúng ranh giới với fake, integration test và phép thử trên thiết bị. Mục tiêu cuối cùng là ứng dụng Android/iOS có thể thay đổi, kiểm chứng và phát hành an toàn khi yêu cầu phát triển.
