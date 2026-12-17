# Generics và abstraction cho mã dùng chung có kiểm soát

## 1. Mục tiêu và bối cảnh ứng dụng di động

Một ứng dụng Android/iOS thường có nhiều thao tác tương tự: tải danh sách ghi chú, hiển thị trạng thái đang tải, lưu một thực thể vào cơ sở dữ liệu, phân trang hoặc xử lý một kết quả thành công/thất bại. Nếu sao chép nguyên một thuật toán cho mọi kiểu dữ liệu, mã dễ lệch hành vi và khó bảo trì. Tuy nhiên, nếu gom tất cả thành một lớp “đa năng” nhận mọi kiểu, ứng dụng lại có thể mất thông tin kiểu, che giấu quy tắc nghiệp vụ và làm thay đổi một tính năng kéo theo hàng loạt tính năng khác.

**Generics** cho phép viết logic sử dụng **tham số kiểu** mà vẫn để trình biên dịch kiểm tra loại dữ liệu hợp lệ. **Abstraction (trừu tượng hóa)** xác định *hợp đồng mà phần mềm cần* và giấu các chi tiết có thể thay đổi, như SQLite, HTTP, SDK camera hoặc bộ lập lịch nền. Kết hợp đúng hai cơ chế sẽ tạo ra **mã dùng chung có kiểm soát**: tái sử dụng những hành vi thật sự giống nhau, đồng thời giữ nguyên các quy tắc riêng của từng miền nghiệp vụ.

Bài thuộc chương **Ngôn ngữ nền tảng** của module phát triển ứng dụng di động, tập trung vào Kotlin cho Android và Swift cho iOS. Các nguyên tắc cũng giúp đánh giá phần mã dùng chung trong Flutter/Dart hoặc React Native/TypeScript, nhưng cần xét khả năng tương tác SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền của từng nền tảng.

Sau khi học, bạn có thể:

- Phân biệt generic type, generic function, interface/protocol và implementation.
- Giải thích lợi ích kiểm tra kiểu tĩnh, ràng buộc kiểu, phương sai và một số giới hạn runtime của generics.
- Viết một hợp đồng lưu trữ có kiểu trong Kotlin/Swift và kiểm thử use case bằng fake.
- Quyết định **khi nào nên trừu tượng hóa, khi nào nên giữ logic riêng** cho nghiệp vụ hoặc hệ điều hành.
- Tránh lớp cơ sở quá lớn, kiểu `Any`/`Any?` lan rộng, ép kiểu không an toàn và phụ thuộc ngược giữa các module.

## 2. Generics và abstraction giải quyết hai câu hỏi khác nhau

| Khái niệm | Câu hỏi chính | Ví dụ | Điều không tự giải quyết |
|---|---|---|---|
| **Generics** | “Cùng một thao tác có thể làm việc với những **kiểu** nào?” | `Page<Note>`, `Page<Product>`, `LocalStore<NoteId, Note>`. | Chưa quyết định module nào sở hữu logic hoặc nơi lưu dữ liệu. |
| **Interface / protocol** | “Thành phần cần được đảm bảo **hành vi** gì?” | Hợp đồng `NoteRepository` yêu cầu lưu và tìm ghi chú. | Chưa có implementation thật; không bảo đảm hợp đồng đã đúng nghiệp vụ. |
| **Abstraction boundary** | “Chi tiết thay đổi được giấu phía sau ranh giới nào?” | Use case lưu ghi chú biết `NoteRepository`, không biết Room/SQLite. | Không loại bỏ giới hạn quyền hoặc vòng đời Android/iOS. |
| **Implementation** | “Hợp đồng được thực hiện bằng công nghệ nào?” | Room DAO, SwiftData/Core Data, HTTP client hoặc fake trong bộ nhớ. | Không nên rò rỉ kiểu hạ tầng lên mọi màn hình. |
| **Code sharing** | “Hành vi nào thật sự giống nhau và đáng chia sẻ?” | Trạng thái tải, bộ đệm đơn giản, phân trang đồng nhất. | Không nên ép hai quy trình có quy tắc khác nhau vào một abstraction. |

Ví dụ một hàm nhận `List<Note>` chỉ áp dụng cho ghi chú; hàm nhận `List<T>` có thể xử lý nhiều loại phần tử nhưng **không mặc nhiên** có thể so sánh, lưu xuống máy chủ hay hiển thị từng `T`. Muốn thực hiện hành động đó, nó cần ràng buộc hoặc một hợp đồng bổ sung.

### 2.1. Tư duy “chia sẻ cơ chế, giữ riêng chính sách”

- **Cơ chế có thể chia sẻ:** lưu/tìm một bản ghi với một khóa đã biết; thông báo `Loading`/`Data`/`Error`; ghép một trang kết quả; đo thời gian, điều phối hủy tác vụ.
- **Chính sách nghiệp vụ nên được đặt tên riêng:** thế nào là một ghi chú hợp lệ; đồng bộ ghi chú ra sao khi có xung đột; ảnh đính kèm có cần tải lên trước khi gắn vào ghi chú không; khi nào phải yêu cầu người dùng cấp quyền.
- **Chi tiết nền tảng phải có adapter phù hợp:** quyền vị trí, camera, Bluetooth, background task, keychain/keystore và API SDK gốc. Có thể cùng một interface, nhưng implementation Android và iOS có hành vi và giới hạn thực khác nhau.

Nếu hai tính năng chỉ trông giống nhau ở tên phương thức mà có quy tắc khác nhau, việc gom chúng vào một “generic manager” có thể làm giảm độ rõ ràng của mã.

## 3. Tham số kiểu trong Kotlin

### 3.1. Generic function và generic type

Ví dụ một hàm lấy phần tử đầu tiên mà vẫn giữ được kiểu:

~~~kotlin
fun <T> firstOrNull(items: List<T>): T? = items.firstOrNull()

val firstName: String? = firstOrNull(listOf("An", "Bình"))
val firstNumber: Int? = firstOrNull(listOf(10, 20))
~~~

Ở đây `T` là **tham số kiểu**; khi gọi hàm, trình biên dịch suy ra `String` hoặc `Int`. Khác với viết một hàm trả về `Any?`, kết quả có kiểu rõ ràng nên caller không cần ép kiểu.

Một generic type:

~~~kotlin
data class Page<T>(
    val items: List<T>,
    val nextCursor: String?
)

data class Note(val id: String, val content: String)
data class Product(val sku: String, val name: String)

val notes: Page<Note> = Page(
    items = listOf(Note("n1", "Học Kotlin")),
    nextCursor = null
)

val products: Page<Product> = Page(
    items = listOf(Product("p1", "Sổ tay")),
    nextCursor = "next-page"
)
~~~

`Page<T>` chỉ chia sẻ **cấu trúc trang kết quả**. Việc lấy cursor, sắp xếp và truy cập server của từng loại dữ liệu vẫn cần hợp đồng rõ ràng. Ví dụ trên giả định cả hai nguồn đều dùng cursor kiểu chuỗi; nếu một nguồn phân trang bằng số trang hoặc khóa tổng hợp, không nên cố ép nó theo quy ước này khi không có cơ chế chuyển đổi đúng.

### 3.2. Ràng buộc kiểu (type constraints)

Không phải hành vi nào cũng tồn tại trên mọi `T`. Có thể yêu cầu kiểu triển khai một interface:

~~~kotlin
interface Identifiable<ID : Any> {
    val id: ID
}

fun <ID : Any, T : Identifiable<ID>> ids(items: List<T>): List<ID> =
    items.map { it.id }

data class LocalNote(
    override val id: String,
    val text: String
) : Identifiable<String>

val noteIds: List<String> =
    ids(listOf(LocalNote("n1", "Mua sách")))
~~~

Ràng buộc `T : Identifiable<ID>` nói rằng hàm cần **định danh** của phần tử, thay vì đoán qua reflection hoặc ép kiểu. Khi loại dữ liệu không đáp ứng hợp đồng, trình biên dịch từ chối lời gọi.

Nhiều ràng buộc có thể kết hợp bằng `where` khi thật sự cần; tuy nhiên, mỗi ràng buộc làm interface hẹp hơn và cần được biện minh bằng thao tác thực tế của hàm.

### 3.3. Nullability là một phần của thiết kế kiểu

Trong Kotlin, `T` có thể là nullable nếu không ràng buộc. `T : Any` loại các kiểu nullable khỏi tham số kiểu. Cần phân biệt:

- `T?`: giá trị **có thể không tồn tại**.
- `Result<T>` hoặc một kiểu kết quả nghiệp vụ: thao tác **đã xảy ra nhưng thành công/thất bại**.
- Danh sách rỗng: thao tác thành công nhưng **không có phần tử**, khác với lỗi mạng hoặc chưa tải.

Không nên dùng `null` đồng thời biểu diễn “chưa tải”, “không tìm thấy”, “không có mạng” và “không được cấp quyền”; người gọi sẽ không biết cần phản ứng thế nào.

## 4. Phương sai (variance): an toàn khi đọc và ghi dữ liệu

Generics còn cần quy tắc về quan hệ kiểu. Nếu `Note` là một loại `Any`, liệu `Container<Note>` có tự dùng được ở nơi yêu cầu `Container<Any>`? Câu trả lời phụ thuộc vào container **chỉ tạo ra** hay còn **nhận vào** dữ liệu.

Trong Kotlin:

~~~kotlin
interface Source<out T> {
    fun current(): T
}

interface Receiver<in T> {
    fun accept(value: T)
}

class NoteSource : Source<Note> {
    override fun current(): Note = Note("n1", "Đã lưu")
}

val sourceOfAny: Source<Any> = NoteSource()

class AnyReceiver : Receiver<Any> {
    override fun accept(value: Any) { /* ghi log minh họa */ }
}

val noteReceiver: Receiver<Note> = AnyReceiver()
~~~

- `out T`: **hiệp biến** (covariant), phù hợp khi hợp đồng chỉ xuất giá trị kiểu `T` ra ngoài; `Source<Note>` có thể được xem như `Source<Any>`.
- `in T`: **nghịch biến** (contravariant), phù hợp khi hợp đồng chỉ nhận giá trị kiểu `T`; một `Receiver<Any>` có thể xử lý `Note`.
- Khi một đối tượng vừa **nhận** vừa **trả** cùng kiểu `T`, thường không thể tùy ý đặt `out` hoặc `in` cho cả interface. Kiểu mặc định **bất biến** (invariant) giúp ngăn việc ghi sai loại phần tử.

Ví dụ `MutableList<Note>` không thể tùy tiện dùng như `MutableList<Any>`: nếu được phép, bên nhận có thể thêm một `String` vào danh sách ghi chú. Trong khi đó, `List<T>` chỉ đọc của Kotlin được khai báo hiệp biến, hỗ trợ các trường hợp dùng an toàn.

**Quy tắc thực hành:** thiết kế API chỉ đọc và API chỉ ghi riêng khi nhu cầu cho phép; đừng dùng ép kiểu không an toàn để lách lỗi variance. Khi cảm thấy cần `@UnsafeVariance` hoặc ép kiểu `as` ở nhiều nơi, hãy xem lại hướng dữ liệu và trách nhiệm của abstraction.

## 5. Hợp đồng generic ở ranh giới lưu trữ — Kotlin

Giả sử hai kiểu dữ liệu cần thao tác **tìm bằng khóa** và **ghi cục bộ**. Có thể thử một contract tối thiểu:

~~~kotlin
interface LocalStore<ID : Any, E : Any> {
    suspend fun findById(id: ID): E?
    suspend fun upsert(entity: E)
}

data class Note(
    val id: String,
    val content: String
)

class SaveNote(
    private val store: LocalStore<String, Note>
) {
    suspend fun execute(note: Note) {
        require(note.content.isNotBlank()) {
            "Nội dung ghi chú không được rỗng"
        }
        store.upsert(note)
    }
}
~~~

**Điều được tái sử dụng:** cách biểu diễn thao tác tìm/lưu với kiểu đầu vào rõ ràng, có thể thay `LocalStore` thật bằng fake. **Điều giữ riêng:** `SaveNote` vẫn là use case nghiệp vụ với quy tắc ghi chú hợp lệ. Không đưa kiểm tra tên, đồng bộ ảnh hoặc thao tác quyền truy cập vào `LocalStore` chỉ để các tính năng dùng chung một class.

Đây là **minh họa về một hợp đồng nhỏ**, không phải khuyến nghị mọi repository đều phải kế thừa `LocalStore`. Một repository ghi chú thực tế có thể cần `observeNotes()`, tìm kiếm toàn văn, xử lý xung đột và trạng thái đồng bộ, trong khi repository ảnh có luồng upload, dung lượng và quyền truy cập khác. Khi không có thao tác chung đủ ổn định, interface đặc thù như `NoteRepository` thường rõ hơn.

### 5.1. Đưa implementation hạ tầng về đúng tầng

~~~mermaid
flowchart TD
    App[App / Composition root] --> UI[Note UI / ViewModel]
    App --> Data[SQLite / Room implementation]
    UI --> Domain[SaveNote + LocalStore contract]
    Data --> Domain
    Data --> Storage[Android hoặc iOS storage SDK]
~~~

Sơ đồ thể hiện **phụ thuộc mã nguồn**. Use case trong domain phụ thuộc contract; implementation của hạ tầng triển khai contract; app nối chúng tại điểm khởi tạo. Mọi thao tác lưu ở runtime có thể đi đến SDK, nhưng domain không cần import lớp SQL cụ thể.

Trong ứng dụng đa nền tảng, vẫn phải xem xét tầng nào thực sự chia sẻ được: có thể chia sẻ contract và thuật toán nghiệp vụ, nhưng adapter Room/SQLite trên Android khác với adapter SwiftData/Core Data hoặc một công nghệ lưu trữ iOS phù hợp. Cơ chế khôi phục dữ liệu sau khi app bị kết thúc và yêu cầu migration phải được kiểm thử trên từng nền tảng.

### 5.2. Fake generic để unit test

~~~kotlin
class InMemoryStore<ID : Any, E : Any>(
    private val idOf: (E) -> ID
) : LocalStore<ID, E> {
    private val data = mutableMapOf<ID, E>()

    override suspend fun findById(id: ID): E? = data[id]

    override suspend fun upsert(entity: E) {
        data[idOf(entity)] = entity
    }
}

// Ví dụ dùng trong một bài unit test có thư viện coroutine test:
@Test
fun validNoteIsSaved() = runTest {
    val store = InMemoryStore<String, Note> { it.id }
    val useCase = SaveNote(store)

    useCase.execute(Note("n1", "Học generics"))

    assertEquals("Học generics", store.findById("n1")?.content)
}
~~~

Ví dụ `@Test`, `runTest` và `assertEquals` giả định dự án đã cấu hình framework unit test, `kotlinx-coroutines-test` và import tương ứng. `InMemoryStore` được thiết kế cho test đơn giản; `mutableMapOf` ở đây **không được coi là an toàn cho truy cập đồng thời**, cũng không có transaction, persistence hoặc cơ chế migration. Test domain vượt qua không chứng minh implementation SQLite đã đúng; cần integration test độc lập.

### 5.3. Dùng kiểu ID chuyên biệt khi cần tránh nhầm khóa

`LocalStore<String, Note>` vẫn chấp nhận chuỗi ID bất kỳ. Trong dự án có nhiều loại bản ghi, có thể tạo value class để tránh truyền nhầm ID người dùng sang ID ghi chú:

~~~kotlin
@JvmInline
value class NoteId(val value: String)

data class StoredNote(val id: NoteId, val text: String)

val noteStore: LocalStore<NoteId, StoredNote> = /* implementation */
~~~

Khi đó `noteStore.findById(userId)` không biên dịch nếu `userId` có kiểu `UserId` khác với `NoteId`. Cần có mapping rõ ràng khi ghi ra SQL/JSON. Value class giúp kiểm tra tĩnh ở tầng domain nhưng không thay thế việc xác thực định danh từ dữ liệu không tin cậy.

## 6. Generic và protocol trong Swift

### 6.1. Generic function, container và ràng buộc `where`

Swift cũng cho phép khai báo hàm và kiểu tổng quát:

~~~swift
func firstOrNil<Element>(_ items: [Element]) -> Element? {
    items.first
}

struct Page<Item> {
    let items: [Item]
    let nextCursor: String?
}

let names: [String] = ["An", "Bình"]
let first: String? = firstOrNil(names)
~~~

Tham số kiểu `Element` và `Item` do trình biên dịch xác định từ ngữ cảnh. Nếu một thuật toán cần so sánh hoặc dùng làm khóa dictionary, Swift yêu cầu các ràng buộc tương ứng, chẳng hạn `T: Comparable` hoặc `T: Hashable`.

~~~swift
func containsID<ID: Hashable>(
    _ id: ID,
    in knownIDs: Set<ID>
) -> Bool {
    knownIDs.contains(id)
}

let exists = containsID("n1", in: Set(["n1", "n2"]))
~~~

`Hashable` là khả năng mà thuật toán thật sự cần; không cần yêu cầu `Codable` hay `Equatable` bổ sung nếu hàm không sử dụng. Ràng buộc càng cụ thể, hợp đồng càng dễ hiểu.

### 6.2. Protocol có associated type và triển khai lưu trữ

~~~swift
import Foundation

protocol KeyedEntity {
    associatedtype Key: Hashable
    var id: Key { get }
}

protocol LocalStore {
    associatedtype Entity: KeyedEntity

    func find(id: Entity.Key) async throws -> Entity?
    func upsert(_ entity: Entity) async throws
}

struct Note: KeyedEntity {
    let id: UUID
    let text: String
}

enum SaveNoteError: Error {
    case emptyText
}

struct SaveNote<Store: LocalStore> where Store.Entity == Note {
    let store: Store

    func execute(_ note: Note) async throws {
        guard !note.text.trimmingCharacters(in: .whitespacesAndNewlines).isEmpty
        else { throw SaveNoteError.emptyText }

        try await store.upsert(note)
    }
}
~~~

`associatedtype Entity` cho phép từng implementation khai báo loại thực thể mà nó xử lý. Ràng buộc `where Store.Entity == Note` đảm bảo use case `SaveNote` làm việc với một store cho ghi chú; không thể vô tình truyền store chỉ lưu ảnh.

Swift có **generic parameter** và **associated type** phục vụ hai cách diễn đạt khác nhau: generic parameter được chọn tại nơi sử dụng kiểu/hàm, còn associated type là một phần của hợp đồng protocol, được xác định bởi kiểu conform. Cần chọn cách rõ nhất cho người gọi và khả năng thay implementation.

### 6.3. Fake với actor để thử use case bất đồng bộ

~~~swift
actor InMemoryNoteStore: LocalStore {
    private var values: [UUID: Note] = [:]

    func find(id: UUID) async throws -> Note? {
        values[id]
    }

    func upsert(_ entity: Note) async throws {
        values[entity.id] = entity
    }
}

// Bên trong một XCTestCase có import XCTest:
func testValidNoteIsSaved() async throws {
    let store = InMemoryNoteStore()
    let saveNote = SaveNote(store: store)
    let note = Note(id: UUID(), text: "Học Swift")

    try await saveNote.execute(note)

    let saved = try await store.find(id: note.id)
    XCTAssertEqual(saved?.text, "Học Swift")
}
~~~

`actor` cô lập trạng thái `values` để tránh data race với truy cập qua actor. Tuy vậy, fake vẫn không mô phỏng transaction, schema hay chính sách khôi phục của cơ sở dữ liệu thật. Test này chỉ xác nhận quy tắc lưu đơn giản và cách use case làm việc qua protocol. Với code iOS cần test thêm API hệ điều hành, lỗi I/O, quyền truy cập và bản nâng cấp dữ liệu.

### 6.4. `any`, `some` và tránh giấu mất quan hệ kiểu

Trong Swift hiện đại, `any ProtocolName` biểu diễn một **existential** có thể chứa các implementation khác nhau, còn `some ProtocolName` thể hiện một kiểu cụ thể nhưng được ẩn khỏi API công khai. Với protocol có `associatedtype`, dùng existential có thể cần mở kiểu hoặc type erasure để thao tác với các phương thức liên quan kiểu đó.

Khi use case cần biết chính xác `Entity == Note`, cách dùng generic `SaveNote<Store> where Store.Entity == Note` cho phép trình biên dịch giữ mối quan hệ kiểu rõ ràng. Không nên tự động đổi mọi protocol thành `any LocalStore` nếu điều đó làm mất thông tin cần thiết hoặc buộc ép kiểu tại runtime.

**Type erasure** (bọc implementation sau một kiểu có hành vi thống nhất) hữu ích khi thật sự cần lưu nhiều implementation khác nhau vào cùng một vị trí hoặc thay đổi chúng lúc chạy. Tuy nhiên, nó làm tăng số lớp và đôi khi mất khả năng tối ưu hoặc phát hiện lỗi ở compile time; chỉ nên dùng khi có yêu cầu cụ thể.

## 7. Mối liên hệ với variance và type erasure giữa các nền tảng

| Vấn đề | Kotlin/Android | Swift/iOS | Điều cần quyết định |
|---|---|---|---|
| Generic type | `Box<T>`, `List<T>`, `Result<T>`. | `Box<T>`, `Array<T>`, `Result<Success, Failure>`. | Dữ liệu nào và thao tác nào thực sự giống nhau? |
| Ràng buộc | `T : Interface`, `where`. | `T: Protocol`, `where` với associated type. | Thuật toán cần khả năng nào, không thêm ràng buộc thừa. |
| Phương sai | `out` / `in` và use-site projection. | Quan hệ chuyển kiểu của các generic tùy loại; không có cú pháp khai báo `out`/`in` cho generic tự định nghĩa giống Kotlin. | Tránh ghi sai kiểu qua container có cả đọc và ghi. |
| Kiểu tại runtime | Generic JVM thường chịu type erasure; `inline reified` giúp một số thao tác nhận biết `T`. | Mô hình generics của Swift có runtime metadata và cơ chế thực thi riêng; không suy ra hành vi giống JVM. | Serialization, reflection và bridge cần mô tả kiểu chính xác. |
| Bất đồng bộ | `suspend`, Flow, coroutine và cơ chế hủy. | `async/await`, actor, task và quy tắc Sendable khi áp dụng. | Đừng để abstraction làm mất chính sách hủy hoặc safety theo vòng đời. |

### 7.1. Lưu ý riêng về type erasure của Kotlin/JVM

Ví dụ `List<String>` và `List<Int>` không mang đầy đủ tham số kiểu cho mọi phép kiểm tra tại runtime trên JVM. Có thể dùng generic cho compile-time safety nhưng không dựa vào kiểm tra runtime như `value is List<String>`.

`inline reified` hỗ trợ lấy thông tin của kiểu được truyền vào một hàm inline:

~~~kotlin
inline fun <reified T : Any> typeName(): String? =
    T::class.simpleName

val name = typeName<Note>()
~~~

Tuy nhiên, **reified không tự giải quyết việc giải mã mọi cấu trúc generic lồng nhau**. Khi parse JSON cho `List<Note>` hoặc các kiểu lồng sâu, thư viện serialization cần thông tin kiểu/serializer đầy đủ. Không nên bỏ kiểm tra payload hoặc ép kiểu sang `T` một cách vô điều kiện chỉ vì hàm có chữ “generic”.

### 7.2. Khi chia sẻ qua Flutter, React Native hoặc ranh giới native

Generics của Kotlin/Swift không trực tiếp tạo một kiểu chung ở cầu nối Dart/TypeScript và SDK OS. Khi dữ liệu đi qua JSON, platform channel hoặc native module, cần **schema, định danh kiểu và bước kiểm tra/ánh xạ**. Trình biên dịch của một ngôn ngữ không thể xác nhận tính đúng đắn của payload do một ngôn ngữ khác tạo ra.

Đặc biệt trong TypeScript, thông tin kiểu chỉ tồn tại ở quá trình biên dịch và không tự xác thực JSON nhận từ mạng. Một phản hồi `ApiResponse<Note>` được khai báo đúng kiểu TypeScript vẫn cần kiểm tra dữ liệu runtime hoặc decoder đáng tin cậy trước khi dùng trong nghiệp vụ. Với Dart, Kotlin hay Swift cũng phải xác thực dữ liệu tại ranh giới I/O, dù mỗi ngôn ngữ có cơ chế generic runtime khác nhau.

## 8. Generic UI state: chia sẻ vừa đủ

Một màn hình Android/iOS thường có các trạng thái **đang tải, có dữ liệu, thất bại**. Có thể viết một kiểu tổng quát, giữ kiểu dữ liệu trong trạng thái thành công:

~~~kotlin
sealed interface LoadState<out T> {
    data object Loading : LoadState<Nothing>
    data class Data<out T>(val value: T) : LoadState<T>
    data class Failed(val message: String) : LoadState<Nothing>
}

val noteListState: LoadState<List<Note>> =
    LoadState.Data(listOf(Note("n1", "Đã lưu ngoại tuyến")))
~~~

`LoadState<out T>` là generic vì trạng thái thành công có thể mang `List<Note>`, `Product` hoặc cấu trúc phù hợp khác; `Loading` và `Failed` không cần biết kiểu giá trị. Đây là abstraction hữu ích khi nhiều màn hình có **cùng cách diễn đạt trạng thái**.

Nhưng cần cân nhắc:

- **Không dùng một kiểu Loading duy nhất cho mọi hành động** nếu màn hình đồng thời tải danh sách, upload tệp và đồng bộ nền. Các tiến trình có vòng đời khác nhau nên cần state riêng hoặc mô hình kết hợp.
- **Không coi `Data(emptyList())` là lỗi:** danh sách rỗng có thể là kết quả hợp lệ.
- **Không đặt đối tượng exception nội bộ tùy tiện vào UI:** thông báo cho người dùng cần được ánh xạ sang trạng thái thân thiện, không làm lộ token, URL hoặc thông tin nhạy cảm.
- **Không biến mọi event một lần thành state bền vững:** điều hướng hay thông báo cần hợp đồng rõ với vòng đời để tránh hiện lặp sau khi màn hình tạo lại.

Ở Android, state có thể được công bố qua StateFlow và quan sát theo lifecycle; ở iOS, một state holder phù hợp có thể phục vụ SwiftUI. Generic `LoadState` chỉ là kiểu biểu diễn dữ liệu; nó **không tự lưu state khi tiến trình bị kill** và không thay thế persistence cho dữ liệu nghiệp vụ.

## 9. Ranh giới giữa mã dùng chung và chính sách nghiệp vụ

### 9.1. Không biến mọi repository thành “CRUD tổng quát”

Một thiết kế có vẻ hấp dẫn nhưng dễ gây vấn đề:

~~~text
BaseRepository<T, ID>
  getAll()
  getById(id)
  insert(item)
  update(item)
  delete(id)
  sync()
  uploadAttachments()
  resolveConflicts()
  requestPermission()
~~~

Không phải thực thể nào cũng hỗ trợ đủ các hành vi này. Ghi chú có thể đồng bộ hai chiều; ảnh đính kèm cần tải tệp theo phiên; quyền truy cập phải dựa trên API hệ điều hành; sản phẩm tải từ server có thể chỉ cho đọc. Buộc mọi repository triển khai những phương thức vô nghĩa thường tạo ra ngoại lệ “not supported”, ép kiểu và phân nhánh theo loại `T`.

**Cách tốt hơn:** tách những hợp đồng nhỏ có ý nghĩa:

~~~kotlin
interface Reader<ID : Any, E : Any> {
    suspend fun findById(id: ID): E?
}

interface Writer<E : Any> {
    suspend fun upsert(entity: E)
}

interface NoteSync {
    suspend fun syncPendingNotes()
}

interface PhotoUpload {
    suspend fun upload(photoId: String): UploadResult
}
~~~

`UploadResult` chỉ là kiểu kết quả nghiệp vụ cần định nghĩa riêng theo quy ước của dự án. Các interface này minh họa cách chia contract, không yêu cầu biến tất cả thành module riêng. Nếu code thực tế chỉ có một use case dùng thao tác `findById`, việc tạo một interface `NoteRepository` cụ thể có thể đơn giản hơn `Reader<ID, E>`.

### 9.2. Không ép đồng nhất các giới hạn hệ điều hành

Một abstraction như `BackgroundScheduler.schedule(task)` có thể giấu công cụ lập lịch, nhưng nếu hứa “chạy chính xác vào 02:00 dù app đã bị đình chỉ”, hợp đồng đó không phù hợp giới hạn thực tế của nhiều cấu hình Android/iOS. Thay vào đó, hãy biểu diễn **yêu cầu có điều kiện**: công việc cần mạng, sạc, thời hạn mong muốn, mức ưu tiên; trả trạng thái đăng ký và kết quả thực khi hệ điều hành cho phép.

Tương tự, abstract `PermissionGateway` có thể trả trạng thái **đã cấp, bị từ chối, cần yêu cầu**; tuy nhiên luồng cấp quyền thật phải tôn trọng UI lifecycle, manifest/entitlement và sự khác biệt giữa phiên bản OS. Không nên đưa Activity/UIViewController trực tiếp vào domain chỉ để làm mọi API có chung một interface.

### 9.3. Phân biệt “tái sử dụng kiểu” với “tái sử dụng trạng thái”

Hai màn hình cùng dùng `LoadState<T>` là tái sử dụng **kiểu biểu diễn**; không có nghĩa chúng nên cùng ghi vào một biến state toàn cục. Một màn hình ghi chú và màn hình ảnh có nguồn dữ liệu, quyền và vòng đời khác nhau. Dùng chung mutable state không được kiểm soát có thể khiến cập nhật của tính năng này ghi đè tính năng kia.

Nguồn dữ liệu có thẩm quyền cần được chọn theo phạm vi: database cho ghi chú đã lưu, store cho tác vụ đồng bộ, state holder cho văn bản đang nhập. **Generic không xác định source of truth thay kiến trúc.**

## 10. Tình huống thực hành: ghi chú có ảnh đính kèm ngoại tuyến

Một ứng dụng Android/iOS hỗ trợ:

1. Tạo và sửa ghi chú khi không có mạng.
2. Chọn ảnh đính kèm bằng cơ chế quyền phù hợp.
3. Lưu ghi chú và thông tin ảnh cục bộ.
4. Đồng bộ ghi chú lên server và upload ảnh khi có kết nối.
5. Khôi phục công việc khi app bị đóng hoặc hệ điều hành giới hạn tác vụ nền.

Nhóm phát triển phát hiện cả ghi chú và ảnh có `id`, có thể tìm theo khóa và lưu cục bộ. Họ muốn tạo một `LocalStore<ID, E>` dùng chung. Nhưng chính sách đồng bộ của hai loại dữ liệu khác nhau: ghi chú phải xử lý xung đột văn bản, còn ảnh cần quản lý trạng thái upload/đường dẫn tệp và rủi ro tệp bị xóa trong lúc chờ upload.

**Phân chia được đề xuất:**

| Thành phần | Có thể dùng generics? | Lý do |
|---|---|---|
| Kiểu `Page<T>`, `LoadState<T>`. | Có, nếu luồng dữ liệu thật sự giống nhau. | Chia sẻ cấu trúc, không ép quy tắc nghiệp vụ. |
| Lưu/tìm theo khóa trong test fake. | Có, với `LocalStore<ID, E>` khi hợp đồng giống nhau. | Test use case độc lập database thật. |
| Kiểm tra nội dung ghi chú. | Giữ ở `SaveNote` hoặc domain ghi chú. | Quy tắc riêng của một thực thể. |
| Chọn ảnh, xin quyền và xử lý đường dẫn tệp. | Có thể có contract riêng, adapter cho mỗi OS. | Quyền và URI/file URL khác nhau theo nền tảng. |
| Đồng bộ ghi chú và upload ảnh. | Giữ use case riêng; có thể dùng chung cơ chế retry có điều kiện. | Khác schema, thứ tự, xung đột và kích thước payload. |
| Lập lịch công việc nền. | Có thể chia sẻ interface ở mức yêu cầu, có adapter theo OS. | Hệ điều hành quyết định lúc chạy thực, không bảo đảm đúng thời điểm. |

### 10.1. Kiểm tra tính đúng đắn của quyết định

Với mỗi abstraction được đề xuất, trả lời năm câu hỏi:

1. Có **ít nhất hai trường hợp sử dụng thực** có cùng quy tắc hay chỉ trùng tên phương thức?
2. Hợp đồng có thể mô tả bằng kiểu rõ ràng mà **không cần `Any` hoặc ép kiểu** trong phần lớn lời gọi?
3. Khi đổi SQLite sang adapter khác, lớp nghiệp vụ có giữ nguyên không?
4. Khi thêm tính năng offline hoặc quyền truy cập mới, có phải sửa các phần không liên quan không?
5. Có thể viết unit test phần chia sẻ, integration test adapter và phép thử thiết bị thật theo trách nhiệm từng tầng không?

Nếu một abstraction đòi sửa theo mỗi biến thể nghiệp vụ hoặc có nhiều nhánh `if (type == ...)`, nên xem xét tách nó thành các contract cụ thể.

### 10.2. Cần xử lý tác vụ nền thế nào?

Use case đồng bộ có thể sử dụng contract `NoteRepository` và `PhotoUpload`, còn một worker/scheduler nền nhận trách nhiệm đánh thức công việc khi điều kiện cho phép. Worker không nên giữ tham chiếu màn hình hoặc ViewModel; kết quả được ghi vào nguồn dữ liệu bền vững, sau đó màn hình quan sát lại khi đang hoạt động.

Ở Android, giải pháp có thể tích hợp WorkManager và API quyền tương ứng; ở iOS, sử dụng cơ chế background task được hỗ trợ. **Cùng một generic command không tạo ra cùng lịch thực thi ở hai OS**. Test phải mô phỏng mất mạng, app bị tắt, request trùng và phiên bản schema đã lưu.

## 11. Kiểm thử và quy trình cải tiến abstraction

| Cấp kiểm thử | Mục tiêu | Ví dụ |
|---|---|---|
| **Kiểm tra kiểu khi biên dịch** | Bắt sai loại entity, ID hoặc trường hợp ràng buộc không đủ. | `LocalStore<NoteId, Note>` không nhận `Photo`; không ép kiểu an toàn giả. |
| **Unit test generic algorithm** | Logic chung đúng với các loại đầu vào đại diện. | `Page<T>` hoặc hàm ghép trang không làm mất thứ tự, trùng phần tử theo hợp đồng. |
| **Unit test use case** | Quy tắc nghiệp vụ đúng với fake. | Nội dung ghi chú trắng bị từ chối; ghi chú hợp lệ được lưu. |
| **Integration test adapter** | SQL/HTTP/serialization thực đáp ứng contract. | Migration bản cũ, mapping JSON, lỗi I/O, transaction. |
| **UI và thiết bị thực** | Xác nhận lifecycle, quyền và bridge SDK. | Android/iOS từ chối quyền ảnh, đi nền, quay lại, nâng phiên bản ứng dụng. |
| **Test đồng bộ bền vững** | Retry, idempotency, xung đột, crash recovery. | Mất mạng giữa upload, mở app trở lại, không nhân đôi bản ghi. |

**Quy trình thay đổi có kiểm soát:**

1. Viết hai implementation cụ thể rõ hành vi trước, hoặc mô tả chính xác cả hai trường hợp đã có.
2. Đánh dấu phần **cơ chế lặp lại** và phần **quy tắc khác nhau**.
3. Đề xuất interface/generic nhỏ nhất có thể diễn đạt cơ chế chung.
4. Thử thay implementation bằng fake; đảm bảo domain không import SDK hay công nghệ lưu trữ.
5. Thử trường hợp lỗi và biên: null, danh sách rỗng, timeout, quyền từ chối, dữ liệu cũ, callback đến sai thứ tự.
6. So sánh mức dễ đọc, độ rõ kiểu, số chỗ ép kiểu, số nhánh ngoại lệ và chi phí bảo trì trước/sau.
7. Giữ abstraction nếu nó làm code rõ hơn và không ép các tính năng nhận hành vi không phù hợp; nếu không, trở lại contract cụ thể.

Không cần đợi có hàng chục lớp trùng lặp mới được tái sử dụng, nhưng cũng không nên xây một hệ thống generic dựa hoàn toàn trên những yêu cầu chưa tồn tại. Một quy tắc thực tế là tạo trừu tượng khi có **ít nhất hai nhu cầu được xác nhận hoặc một ranh giới thay thế rõ ràng** như database, API, clock hay SDK OS.

## 12. Các lỗi phổ biến

| Sai lầm | Hậu quả | Điều chỉnh |
|---|---|---|
| Lạm dụng `Any`, ép kiểu `as` hoặc reflection cho mọi dữ liệu. | Lỗi chuyển từ compile time sang runtime; khó tìm nguồn sai. | Generic có ràng buộc và kiểu miền cụ thể tại ranh giới. |
| Tạo `BaseRepository<T>` với rất nhiều phương thức cho mọi entity. | Phương thức vô nghĩa, nhánh “không hỗ trợ”, khó mở rộng. | Interface nhỏ theo khả năng; nghiệp vụ đặc thù vẫn có tên riêng. |
| Dùng chung DTO HTTP/Room entity xuyên UI và domain. | Thay API/schema kéo theo màn hình và use case. | Mapping DTO/Entity ↔ domain model ở adapter. |
| Giữ mutable generic store toàn cục cho nhiều màn hình. | Race condition, cập nhật nhầm state, test ảnh hưởng nhau. | Source of truth theo phạm vi, đồng bộ có kiểm soát. |
| Coi generic type là xác thực dữ liệu mạng. | Dữ liệu JSON lỗi vẫn đi vào app. | Decoder/validator runtime cho payload không tin cậy. |
| Che mọi quyền và tác vụ nền dưới API hứa hẹn như nhau trên Android/iOS. | Không đáp ứng chính sách OS, lỗi khi app bị đình chỉ. | Contract diễn đạt giới hạn thực; adapter theo nền tảng. |
| Dùng fake rồi bỏ qua test database và bridge. | Test domain xanh nhưng migration, quyền hoặc SDK thật lỗi. | Kết hợp unit, integration và kiểm thử thiết bị. |
| Trừu tượng hóa trước khi hiểu khác biệt nghiệp vụ. | Thêm nhiều cờ và generic type parameter khó hiểu. | Bắt đầu từ use case thật, trích cơ chế ổn định. |

## 13. Checklist thiết kế mã dùng chung

- [ ] Generic được dùng vì thuật toán/cấu trúc thật sự độc lập loại dữ liệu, không chỉ vì muốn có ít file.
- [ ] Tên type parameter, constraint và kiểu trả về giúp caller hiểu chính xác đầu vào/đầu ra.
- [ ] Không có ép kiểu không an toàn hoặc kiểu `Any` lan rộng để che sai lệch hợp đồng.
- [ ] API chỉ đọc/chỉ ghi có variance phù hợp; không bỏ qua an toàn kiểu của mutable collection.
- [ ] Domain tách khỏi SDK gốc, SQL, HTTP và đối tượng UI; adapter ở ranh giới phù hợp.
- [ ] Source of truth của dữ liệu ngoại tuyến và UI state đã được xác định.
- [ ] Hợp đồng không hứa hành vi trái giới hạn tác vụ nền/vòng đời/quyền Android/iOS.
- [ ] Mã chia sẻ không làm mất quy tắc nghiệp vụ riêng của ghi chú, ảnh hoặc phiên đồng bộ.
- [ ] Có fake cho unit test, integration test cho database/serialization và phép thử thiết bị khi cần.
- [ ] Chi phí trừu tượng hóa được đánh giá bằng khả năng đọc, thay đổi và kiểm thử mã thực tế.

## 14. Câu hỏi tự kiểm tra

**Câu 1.** Khác biệt cốt lõi giữa `fun <T> firstOrNull(items: List<T>): T?` và một hàm nhận/trả `Any?` là gì? Khi nào cần type constraint?

**Câu 2.** Vì sao `MutableList<Note>` không thể mặc nhiên dùng như `MutableList<Any>` trong Kotlin? `out` và `in` giúp mô tả hai hướng sử dụng dữ liệu thế nào?

**Câu 3.** Nhóm định nghĩa `BaseRepository<T>` có cả `syncPending()` và `requestCameraPermission()`. Sản phẩm có ghi chú, ảnh và thông tin cấu hình chỉ đọc. Bạn sẽ điều chỉnh abstraction ra sao?

**Câu 4.** Unit test `SaveNote` với fake thành công, nhưng người dùng bị mất ghi chú sau khi nâng cấp ứng dụng. Loại kiểm thử nào còn thiếu? Vì sao generics không ngăn lỗi này?

**Câu 5.** Trên iOS, một protocol lưu trữ có `associatedtype Entity`. Use case chỉ chấp nhận store có `Entity == Note`. Vì sao thiết kế generic với ràng buộc `where` có lợi hơn việc dùng một giá trị `Any` và ép kiểu?

**Câu 6.** Một API TypeScript khai báo `Promise<ApiResponse<Note>>`. Có thể xem nội dung JSON nhận từ server chắc chắn là `Note` hợp lệ không? Cần làm gì ở ranh giới I/O?

### Gợi ý tự đối chiếu

1. Generic giữ quan hệ kiểu giữa đầu vào và đầu ra để trình biên dịch kiểm tra; `Any?` làm mất thông tin cụ thể. Constraint cần thiết khi thuật toán đòi hành vi như `Comparable`, `Hashable` hoặc một interface nghiệp vụ.
2. Nếu cho phép xem danh sách ghi chú có thể ghi như danh sách mọi giá trị, caller có thể thêm một `String` và phá an toàn kiểu. `out` mô tả nguồn phát giá trị; `in` mô tả nơi nhận giá trị.
3. Giữ contract lưu/tìm nhỏ khi thật sự chung; đặt đồng bộ vào use case ghi chú, upload vào tính năng ảnh, quyền camera ở adapter/luồng UI tương ứng. Cấu hình chỉ đọc không phải triển khai các phương thức ghi.
4. Cần integration test migration/schema với dữ liệu thật mô phỏng từ phiên bản cũ và phép thử nâng cấp ứng dụng. Generic chỉ kiểm tra quan hệ kiểu, không đảm bảo transaction hoặc chuyển đổi dữ liệu đúng.
5. Trình biên dịch giữ được quan hệ cụ thể giữa store và entity; trường hợp truyền store sai loại bị từ chối sớm, hạn chế runtime cast.
6. Không. Kiểu TypeScript không tự xác minh payload tại runtime. Cần decoder/validator kiểm tra cấu trúc, giá trị, trường bắt buộc và ánh xạ sang domain model.

## 15. Tài liệu tham khảo

- [Kotlin — Generics: in, out, where](https://kotlinlang.org/docs/generics.html)
- [Kotlin — Inline functions và reified type parameters](https://kotlinlang.org/docs/inline-functions.html)
- [Kotlin — Coroutines và suspend functions](https://kotlinlang.org/docs/coroutines-basics.html)
- [Swift — Generics](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/generics/)
- [Swift — Protocols](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/protocols/)
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Apple Developer — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency)
- [TypeScript Handbook — Generics](https://www.typescriptlang.org/docs/handbook/2/generics.html)

Ví dụ Kotlin, Swift và framework trong bài thể hiện nguyên tắc ngôn ngữ và kiến trúc; khi áp dụng, cần kiểm tra phiên bản compiler/SDK, thư viện kiểm thử và chính sách hệ điều hành tương ứng. Đoạn code được tách để dễ giải thích, chưa bao gồm toàn bộ import, cấu hình build, mapping và cơ chế bảo mật của một ứng dụng production.

**Kết luận:** generics giúp mã dùng chung giữ thông tin kiểu; abstraction giúp các tầng phụ thuộc vào hợp đồng ổn định thay vì chi tiết SDK hoặc thư viện. Thiết kế tốt chỉ chia sẻ những gì thật sự giống nhau, giữ quy tắc nghiệp vụ riêng, diễn đạt rõ giới hạn Android/iOS và kiểm chứng bằng unit test lẫn integration test. Khi trừu tượng hóa làm hệ thống khó đọc hoặc phải ép kiểu liên tục, đó là dấu hiệu cần thu hẹp ranh giới dùng chung.
