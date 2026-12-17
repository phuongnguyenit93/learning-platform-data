# Actor, MainActor và bảo vệ trạng thái chia sẻ

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **concurrency (đồng thời)**, **parallelism (song song)**, **asynchronous work (bất đồng bộ)** và **data race**, tránh nhầm việc dùng async/await với khả năng dữ liệu tự an toàn.
- Giải thích **Swift actor isolation** bảo vệ dữ liệu mutable thuộc một actor như thế nào, ý nghĩa của việc gọi qua ranh giới actor bằng **await**, và giới hạn của bảo vệ đó.
- Sử dụng **@MainActor** để quản lý state quan sát được của giao diện SwiftUI/UIKit, không thực hiện công việc chặn luồng chính và không giả định @MainActor thay thế repository.
- Hiểu **Sendable**, value type, tác vụ có cấu trúc, cancellation và vấn đề **actor reentrancy**: state có thể thay đổi trong lúc actor method đang tạm dừng ở await.
- Thiết kế cập nhật có điều kiện bằng **revision/version**, local transaction, outbox và operation ID nhằm bảo vệ dữ liệu khi nhiều màn hình hoặc tác vụ nền cùng thao tác.
- Đối chiếu với Android/Kotlin sử dụng **coroutines, Dispatchers.Main, Mutex, StateFlow** mà không suy luận hai hệ thống actor có API giống nhau.
- Kiểm thử có chủ đích những lỗi như **lost update, stale response, double submit, cancellation sau commit**, thay đổi vòng đời và đồng bộ ngoại tuyến.

## 1. Bối cảnh: vì sao ứng dụng di động cần quản lý đồng thời?

Trong phạm vi **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng Android/iOS vừa cập nhật giao diện vừa xử lý mạng, SDK gốc, quyền truy cập, lưu trữ ngoại tuyến và công việc nền. Những việc này có thể diễn ra giao nhau:

1. Người dùng nhập ghi chú của một phiếu kiểm tra.
2. Autosave ghi bản nháp xuống database.
3. Worker nền đọc outbox để đồng bộ.
4. Một request tải dữ liệu trả về bản ghi từ máy chủ.
5. Người dùng chụp ảnh, khiến ứng dụng cập nhật metadata.
6. Ứng dụng chuyển nền rồi được mở lại, hoặc một cửa sổ thứ hai sửa cùng phiếu.

Nếu mỗi đường đi tùy ý đọc và sửa **cùng một object mutable**, có thể xảy ra mất cập nhật. Nếu state chỉ được sửa tuần tự nhưng **kết quả bất đồng bộ đến sai thứ tự**, UI vẫn có thể hiển thị trạng thái nghiệp vụ không hợp lệ.

Ví dụ:

~~~text
t0: notes = "A", revision = 3
t1: UI sửa thành "AB", revision = 4
t2: Task lưu revision 4 bắt đầu
t3: UI sửa thành "ABC", revision = 5
t4: Task lưu revision 4 thành công
t5: UI bị đánh dấu "Đã lưu" cho revision 5 (SAI)
~~~

Một hệ thống đúng cần **hai lớp bảo vệ**:

- **An toàn truy cập:** những thay đổi dữ liệu chia sẻ không bị đọc/ghi cạnh tranh ở mức bộ nhớ.
- **Tính nhất quán nghiệp vụ:** kết quả cũ không được áp cho revision mới, một thao tác được gửi lại không tạo bản ghi trùng, và dữ liệu báo “Đã lưu” thực sự đã được commit.

Actor giúp giải quyết đáng kể lớp thứ nhất **bên trong phạm vi cách ly của actor**. Lớp thứ hai vẫn cần version, transaction, idempotency và kiểm thử.

## 2. Từ khóa nền tảng: concurrency, parallelism, async và race

| Khái niệm | Ý nghĩa | Ví dụ trong ứng dụng di động |
| --- | --- | --- |
| **Concurrency** | Nhiều công việc có tiến trình chồng lấn về mặt thời gian | UI nhập liệu trong khi tải API |
| **Parallelism** | Nhiều công việc chạy đồng thời trên nhiều bộ xử lý/luồng ở thời điểm cụ thể | Giải mã ảnh độc lập trên nhiều lõi |
| **Asynchrony** | Công việc có thể tạm dừng và tiếp tục sau một kết quả, không buộc caller phải chặn để đợi | await request mạng |
| **Data race** | Những truy cập bộ nhớ cạnh tranh không được đồng bộ, có ít nhất một ghi, vi phạm quy tắc ngôn ngữ/bộ nhớ | Hai thread sửa cùng một mảng mutable không bảo vệ |
| **Race condition** | Kết quả phụ thuộc thứ tự/thời điểm sự kiện, dẫn đến sai hành vi | Response tìm kiếm cũ ghi đè mới |
| **Logical race** | Thứ tự tác vụ làm hỏng quy tắc nghiệp vụ dù không có data race | Hai giao dịch cùng qua kiểm tra tồn kho rồi cùng đặt hàng |
| **Atomicity** | Một nhóm thao tác được quan sát như một bước không bị xen ngang trong phạm vi đã định nghĩa | Cập nhật version cùng nội dung trong transaction |
| **Isolation** | Giới hạn nơi một trạng thái mutable được truy cập | State của Swift actor chỉ được thao tác qua cách ly actor |

**async/await không tự tạo thêm thread.** Nó mô tả những điểm có thể tạm dừng; việc thực thi và scheduling do runtime/executor điều phối. **Có await không đồng nghĩa an toàn khỏi race condition.**

### 2.1. Sơ đồ nguyên nhân

~~~mermaid
flowchart TD
    TASKS["UI Task + Save Task + Sync Task"] --> SHARED["Cùng truy cập trạng thái"]
    SHARED --> MEM{"Truy cập mutable có được cách ly/đồng bộ?"}
    MEM -->|Không| DR["Có nguy cơ data race"]
    MEM -->|Có| LOGIC{"Thứ tự nghiệp vụ và commit có đúng?"}
    LOGIC -->|Không| LR["Logical race / lost update / double submit"]
    LOGIC -->|Có| SAFE["State nhất quán trong hợp đồng đã định"]
    DR --> FIX1["Actor / lock / confinement / immutable message"]
    LR --> FIX2["Revision / transaction / outbox / idempotency"]
    FIX1 --> LOGIC
~~~

### 2.2. Thread safety không phải transaction safety

Một actor bảo đảm những đoạn code cô lập được thực thi qua cơ chế actor executor, nhưng **không tự biến hai lần ghi database thành một transaction**, không tự khóa backend và không tự bảo vệ shared file với process khác.

Ví dụ hai cửa sổ iPad cùng sửa phiếu:

~~~text
Scene A đọc revision 7
Scene B đọc revision 7
Scene A lưu "Ghi chú A" -> DB revision 8
Scene B lưu "Ghi chú B" -> nếu ghi đè vô điều kiện, mất A
~~~

Cả hai scene có thể cập nhật UI đúng main actor và sử dụng actor ở tầng dữ liệu nhưng vẫn **lost update** nếu repository không kiểm tra version của bản ghi.

## 3. Swift actor: quyền sở hữu dữ liệu mutable

Trong Swift concurrency, **actor** là một kiểu tham chiếu có cơ chế **isolation** cho trạng thái mutable của nó. Code bên ngoài actor không được tùy tiện sửa isolated properties như một object bình thường; việc gọi từ một actor khác hoặc nonisolated context có thể cần **await**.

Một actor lý tưởng sở hữu một tập dữ liệu cần nhất quán:

~~~swift
import Foundation

struct InspectionDraft: Sendable, Equatable {
    let id: UUID
    var notes: String
    var revision: Int
}

enum DraftStoreError: Error {
    case missingDraft
    case revisionConflict
}

actor DraftMemoryStore {
    private var drafts: [UUID: InspectionDraft]

    init(initialDrafts: [InspectionDraft]) {
        self.drafts = Dictionary(
            uniqueKeysWithValues: initialDrafts.map { ($0.id, $0) }
        )
    }

    func read(id: UUID) -> InspectionDraft? {
        drafts[id]
    }

    func replaceNotes(
        id: UUID,
        expectedRevision: Int,
        with newNotes: String
    ) throws -> InspectionDraft {
        guard var draft = drafts[id] else {
            throw DraftStoreError.missingDraft
        }
        guard draft.revision == expectedRevision else {
            throw DraftStoreError.revisionConflict
        }

        draft.notes = newNotes
        draft.revision += 1
        drafts[id] = draft
        return draft
    }
}
~~~

Trong ví dụ:

- **drafts** là trạng thái riêng của **DraftMemoryStore**.
- **read** và **replaceNotes** được thực thi trong actor isolation.
- Vì **replaceNotes** không chứa **await**, phần kiểm tra version và cập nhật dictionary là một bước liên tục trong actor này.
- **InspectionDraft** là value type có các trường Sendable, giúp gửi một snapshot qua ranh giới actor mà không trao quyền sửa chung một object mutable.
- **expectedRevision** ngăn hai cập nhật dựa trên cùng một revision đều được chấp nhận vô điều kiện.

**Giới hạn quan trọng:** đây là **kho trong bộ nhớ để học cơ chế actor**, không phải database. Khi process bị hủy, dictionary mất. Phiếu đã cam kết bền vững phải được ghi vào repository phù hợp, ví dụ SQLite/SwiftData/Core Data/tệp có giao thức lưu nhất quán.

### 3.1. Gọi actor từ ngoài phạm vi cách ly

~~~swift
func changeDraft(
    store: DraftMemoryStore,
    id: UUID
) async {
    guard let snapshot = await store.read(id: id) else {
        return
    }

    do {
        let updated = try await store.replaceNotes(
            id: id,
            expectedRevision: snapshot.revision,
            with: "Kiểm tra dây đai và ổ trục"
        )
        print("Revision mới:", updated.revision)
    } catch DraftStoreError.revisionConflict {
        print("Dữ liệu đã đổi; cần đọc lại hoặc xử lý xung đột")
    } catch {
        print("Không cập nhật được phiếu")
    }
}
~~~

Ở đây **await** được dùng vì caller có thể nằm ngoài actor. **Không phải mỗi actor method đều tự có thao tác bất đồng bộ bên trong**; một hàm đồng bộ được cách ly vẫn có thể cần await ở nơi gọi qua ranh giới cách ly.

### 3.2. Cái gì được bảo vệ?

Actor bảo vệ **isolated state của chính actor** theo quy tắc Swift concurrency. Nó không tự bảo vệ:

- Một biến global mutable nằm ngoài actor.
- Một object reference không an toàn được chia sẻ cho code legacy.
- Dữ liệu trong SQLite mà một process khác cùng ghi.
- Thao tác network đã gửi đi.
- Một resource C/Objective-C không có hợp đồng thread safety.

Muốn tận dụng actor, phải **đặt quyền sở hữu shared mutable state đúng trong actor** và tránh rò rỉ reference mutable ra khỏi isolation.

### 3.3. Actor không phải một “background thread”

Swift actor không đồng nghĩa **mỗi actor có một thread riêng**. Actor isolation được thực thi nhờ hệ thống executor/runtime; actor method có thể được chạy trên các thread phù hợp. Nếu một hàm actor thực hiện phép tính đồng bộ rất nặng, nó vẫn có thể chiếm executor và ảnh hưởng đến tác vụ khác. **Actor dành cho quyền sở hữu state và phối hợp công việc, không phải tự động tối ưu CPU.**

## 4. @MainActor: cách ly trạng thái UI, không khóa main thread mãi mãi

**@MainActor** là một **global actor** dùng rộng rãi để cách ly những thao tác cần thuộc main executor của ứng dụng, đặc biệt state giao diện SwiftUI/UIKit. Trên app Apple, những cập nhật UI cần được thực hiện theo các quy tắc main thread/main actor của framework.

Ví dụ:

~~~swift
import Foundation
import SwiftUI

@MainActor
final class LoadingModel: ObservableObject {
    @Published private(set) var title = "Chưa tải"
    @Published private(set) var isLoading = false

    func setLoading(_ value: Bool) {
        isLoading = value
    }

    func showTitle(_ value: String) {
        title = value
    }
}
~~~

Khi model được cách ly trên MainActor, nhiều mutation thuộc model được tuần tự hóa theo isolation, giúp tránh cập nhật @Published từ các task ở thread/actor không phù hợp.

**Không suy ra rằng mọi function được đánh dấu @MainActor phải chạy không ngừng trên cùng một thread từ đầu đến cuối**: tại await, tác vụ có thể tạm dừng; sau khi tiếp tục, code cô lập trở lại executor phù hợp. Tính chất actor isolation là điều cần dựa vào.

### 4.1. UI chỉ nên nhận state rõ ràng

Mô hình thông thường:

~~~mermaid
flowchart LR
    EVENT["Nhập liệu / bấm Lưu"] --> MAIN["@MainActor ViewModel"]
    MAIN --> UI["SwiftUI / UIKit render"]
    MAIN --> REPO["Repository actor / async service"]
    REPO --> DB["Local DB / network / file"]
    DB --> REPO
    REPO --> SNAP["Sendable result / snapshot"]
    SNAP --> MAIN
~~~

**MainActor chỉ sở hữu presentation state**, còn repository sở hữu quy tắc lưu và dữ liệu có thẩm quyền. Nếu ViewModel bị giải phóng sau khi user rời màn hình, dữ liệu đã commit không được phụ thuộc vào việc object này còn sống.

### 4.2. Đừng chặn MainActor bằng I/O hay tính toán dài

Anti-pattern:

~~~swift
@MainActor
func badImport(hugeRows: [String]) {
    // Tính toán đồng bộ nặng ở đây sẽ cản UI.
    let result = hugeRows.sorted()
    print(result.count)
}
~~~

Chạy đoạn xử lý nặng một cách đồng bộ trên main actor có thể gây lag. Giải pháp không phải **xóa @MainActor khỏi mọi nơi**; cần tách công việc CPU/I-O vào service được điều phối an toàn, trả về giá trị Sendable rồi cập nhật state UI.

Sử dụng **await** với API thực sự bất đồng bộ có thể cho phép main actor thực hiện công việc khác trong lúc chờ, nhưng **không tự giải quyết CPU-bound work viết đồng bộ trong body**.

### 4.3. MainActor.run dùng khi cần chuyển một đoạn code

Trong một async function không được cách ly trên MainActor, có thể chuyển một đoạn mutation UI vào main actor:

~~~swift
func publishMessage(
    _ value: String,
    model: LoadingModel
) async {
    await MainActor.run {
        model.showTitle(value)
    }
}
~~~

Mẫu thường tốt hơn là định nghĩa **ViewModel @MainActor** rõ ràng và gọi một method phù hợp của nó. Không dùng hàng chục lần MainActor.run rải rác nếu điều đó che giấu ownership. Với Swift strict concurrency, kiểu giá trị/closure đi qua isolation cũng phải tuân thủ quy tắc Sendable.

### 4.4. @MainActor không tự serialize backend và DB

Hai button cùng gửi yêu cầu có thể được xử lý tuần tự khi bắt đầu trên MainActor, nhưng nếu cả hai tạo async request độc lập, những request đó có thể chạy chồng lấn và trả về theo thứ tự khác:

~~~text
Click Lưu A -> Task A await repository
Click Lưu B -> Task B await repository
Task B hoàn tất trước
Task A hoàn tất sau
~~~

Ngay cả khi phần cập nhật UI sau await trở về MainActor, **kết quả A vẫn có thể ghi đè trạng thái của B** nếu model không kiểm tra request ID/revision.

## 5. Sendable và việc trao đổi dữ liệu qua ranh giới actor

**Sendable** biểu thị một kiểu giá trị phù hợp để được chuyển qua những ranh giới concurrency theo các quy tắc của Swift. Đây là yếu tố quan trọng khi bật kiểm tra concurrency nghiêm ngặt, đặc biệt với **Swift 6 language mode** và các thiết lập compiler tương ứng.

### 5.1. Value type giúp giảm chia sẻ mutable

~~~swift
struct InspectionSummary: Sendable {
    let id: UUID
    let title: String
    let revision: Int
}

func makeSummary(from draft: InspectionDraft) -> InspectionSummary {
    InspectionSummary(
        id: draft.id,
        title: draft.notes,
        revision: draft.revision
    )
}
~~~

Nếu các thành phần cũng Sendable, **struct** chứa giá trị có thể phù hợp để chuyển giữa actor/task. Điều này không có nghĩa mọi struct tự động an toàn nếu nó chứa reference mutable không Sendable.

### 5.2. Reference type chia sẻ cần quy tắc riêng

Một class giữ MutableDictionary/Array và cho nhiều task sửa trực tiếp không tự an toàn chỉ vì được truyền vào một actor method. Lựa chọn phù hợp có thể là:

- Chỉ một actor sở hữu instance đó.
- Chuyển dữ liệu sang immutable snapshot/value type.
- Áp dụng cơ chế lock/synchronization có hợp đồng thread safety.
- Dùng API nền tảng đã có isolation cụ thể.

**@unchecked Sendable** là lời khẳng định thủ công mà compiler không kiểm chứng hết. Chỉ dùng khi có cơ chế đồng bộ được thiết kế và review kỹ; không gắn annotation để che cảnh báo về shared mutable state.

### 5.3. @Sendable closure và strict concurrency

Một closure có thể chạy ở nơi khác hoặc chồng lấn với công việc khác cần tuân thủ hợp đồng **@Sendable** khi API yêu cầu. Khi compiler báo capture một non-Sendable mutable class trong closure, câu hỏi cần giải là **ai sở hữu object và làm sao tránh truy cập cạnh tranh**, không phải chỉ tắt chẩn đoán.

Các công cụ như **@preconcurrency** có vai trò phục vụ migration/interoperability ở những hoàn cảnh cụ thể; chúng không biến object có data race thành thread-safe. Khi tích hợp SDK Objective-C/C hoặc thư viện cũ, phải kiểm tra hợp đồng thread-safety của API.

### 5.4. Các điều kiện nâng cấp Swift

Mức độ cảnh báo/lỗi về actor isolation và Sendable có thể thay đổi theo **Swift language mode, strict concurrency settings, phiên bản compiler và annotation của framework**. Vì vậy:

1. Xác định Swift version/language mode của dự án.
2. Không sao chép một snippet dùng actor isolation rồi bỏ qua warning.
3. Nâng cấp code theo ownership/isolation thật, kiểm thử cả luồng UI, không chỉ cố cho build thành công.
4. Tránh đưa non-Sendable reference từ repository vào ViewModel nếu chưa có contract an toàn.

## 6. Actor reentrancy: await là ranh giới nguy hiểm

**Actor isolation không bảo đảm toàn bộ async method chạy liên tục từ đầu đến cuối.** Khi một actor-isolated function gặp **await**, nó có thể tạm dừng và những công việc khác có thể chạy trên cùng actor trước khi function ban đầu tiếp tục. Đây là **actor reentrancy**.

### 6.1. Một ví dụ tưởng an toàn nhưng sai

~~~swift
actor AvailableSlots {
    private var remaining = 1

    func claimUnsafe() async -> Bool {
        guard remaining > 0 else {
            return false
        }

        await Task.yield() // Điểm có thể nhường việc.

        remaining -= 1
        return true
    }

    func remainingCount() -> Int {
        remaining
    }
}
~~~

Hai task có thể cùng gọi **claimUnsafe**:

~~~text
Task A vào actor, thấy remaining=1
Task A tạm dừng tại await
Task B vào actor, vẫn thấy remaining=1
Task B tạm dừng tại await
Task A tiếp tục, remaining=0
Task B tiếp tục, remaining=-1
~~~

**Lịch thực thi cụ thể không được bảo đảm**; ví dụ minh họa một interleaving *có thể xảy ra*, không khẳng định hai task sẽ luôn chạy theo thứ tự này. Vì vậy, dù **không có data race trên biến remaining**, logic vẫn sai.

### 6.2. Sửa bằng cách giữ check-and-update trong một đoạn không await

~~~swift
actor AvailableSlots {
    private var remaining = 1

    func claim() -> Bool {
        guard remaining > 0 else {
            return false
        }
        remaining -= 1
        return true
    }

    func release() {
        remaining += 1
    }
}
~~~

Trong cùng actor, phép **kiểm tra và giảm remaining** không có điểm suspension nên những lời gọi khác không thể xen vào giữa hai thao tác này.

**Nhưng** nếu **claim** đại diện cho việc giữ chỗ trên backend, việc giảm biến RAM chỉ là quyết định cục bộ. Server có thể từ chối; cần transaction/reservation state, rollback hoặc reconciliation đúng hợp đồng, không tự suy ra doanh nghiệp đã thực sự giữ chỗ.

### 6.3. Không giữ giả định qua await

Ví dụ nguy hiểm:

~~~swift
actor DraftCoordinator {
    private var selectedDraftID: UUID?

    func choose(_ id: UUID) {
        selectedDraftID = id
    }

    func refresh(
        remote: any DraftRemoteFetching
    ) async throws -> InspectionDraft {
        guard let id = selectedDraftID else {
            throw DraftStoreError.missingDraft
        }

        let fetched = try await remote.fetchDraft(id: id)

        // selectedDraftID có thể đã thay đổi khi await.
        return fetched
    }
}

protocol DraftRemoteFetching: Sendable {
    func fetchDraft(id: UUID) async throws -> InspectionDraft
}
~~~

Hàm trên không trực tiếp ghi state, nhưng caller có thể gán **fetched** lên UI của phiếu mới nếu không đối chiếu ID. Sau await, hãy **kiểm tra lại state hoặc revision** trước khi áp kết quả, hoặc yêu cầu caller đối chiếu intended draft ID/generation.

### 6.4. Khi nào chọn snapshot, version hay state machine?

| Mục tiêu | Cách xử lý |
| --- | --- |
| Check-and-update rất ngắn trong một actor | Thực hiện trong method không await |
| Cần gọi network trước khi commit | Chụp snapshot + generation/version rồi đối chiếu sau await |
| Thao tác bên ngoài có thể đã commit trước timeout | Outbox + operation ID + idempotency/đối soát |
| Nhiều bước cần nguyên tử trong DB | Transaction có điều kiện theo revision |
| Giữ tài nguyên trong lúc task dài chạy | Explicit reservation/lease/state machine, xử lý timeout và cancellation |
| Nhiều actor cùng sở hữu phần dữ liệu liên quan | Thiết kế transaction/coordinator; không mặc định một thao tác qua hai actor là atomic |

**Quy tắc vàng:** mọi giá trị được đọc trước **await** có thể đã lỗi thời khi tiếp tục, trừ khi có một hợp đồng bảo đảm khác.

## 7. Revision và optimistic concurrency control

Đối với ứng dụng có nhiều nguồn cập nhật, một cách phổ biến là lưu **revision/version** cùng bản ghi. Khi cập nhật, caller phải chỉ rõ phiên bản nó đã đọc:

~~~text
read(id) -> { notes="A", revision=7 }

update(
  id,
  expectedRevision=7,
  notes="AB"
)

Nếu kho đang ở revision 7:
  commit notes="AB", revision=8
Nếu kho đã ở revision 8:
  báo conflict, không ghi đè
~~~

### 7.1. Actor giúp check-and-set trong RAM

Ví dụ **DraftMemoryStore** ở mục 3 cho thấy phép kiểm tra expectedRevision và ghi snapshot mới nằm trong một actor method không có await. Nhưng đây chỉ bảo vệ **dictionary của actor đó**.

### 7.2. Local database cần transaction thực sự

Với SQLite hoặc một data store tương đương, cập nhật có điều kiện ở mức dữ liệu bền vững có thể theo dạng:

~~~sql
UPDATE inspection_drafts
SET notes = :new_notes,
    revision = revision + 1
WHERE id = :draft_id
  AND revision = :expected_revision;
~~~

Sau lệnh, kiểm tra **số hàng cập nhật**:

- **1 hàng:** phiên bản kỳ vọng còn đúng và thao tác được áp dụng theo transaction/connection policy.
- **0 hàng:** bản ghi không tồn tại hoặc đã bị cập nhật; cần phân biệt và xử lý conflict theo nghiệp vụ.

Các placeholder và schema chỉ để minh họa; app thật cần parameterized statements, transaction, constraints và error handling. **Không dùng string interpolation để ghép trực tiếp SQL từ input người dùng.**

### 7.3. Một version không giải quyết mọi xung đột

Nếu hai người cùng sửa:

~~~text
Người A: sửa notes
Người B: thêm ảnh
~~~

Một version check có thể báo conflict dù hai thay đổi ở các field khác nhau. Có thể cân nhắc:

- Hiện bản khác biệt và cho người dùng quyết định.
- Merge theo field khi nghiệp vụ và dữ liệu cho phép.
- Dùng event log/operation-based merge trong trường hợp phức tạp.
- Khóa chỉnh sửa theo quyền và chính sách.

**Không tự merge tiền, quyền duyệt, trạng thái gửi phiếu hoặc dữ liệu pháp lý chỉ vì hai cập nhật trông không xung đột về mặt chuỗi.**

## 8. Swift: tách edit generation khỏi revision của repository

Một nguyên tắc quan trọng khi người dùng đang gõ form: **số lần sửa trong UI** và **version dữ liệu đã commit** không nhất thiết giống nhau.

Ví dụ:

~~~text
Repository có revision 7
Người dùng gõ "A" -> editGeneration 1
Người dùng gõ "AB" -> editGeneration 2
Người dùng gõ "ABC" -> editGeneration 3

Khi lưu, repository vẫn đang ở revision 7.
Request cần expectedStoreRevision = 7,
không phải giả định DB đang ở revision 2.
~~~

Để tránh nhầm lẫn, dùng hai trường:

- **editGeneration:** tăng mỗi khi buffer nhập thực sự thay đổi; giúp nhận biết kết quả save có còn ứng với form hiện tại không.
- **storeRevision:** version bản ghi bền vững đang được repository công nhận; dùng kiểm tra cập nhật có điều kiện.

### 8.1. Hợp đồng dữ liệu gửi từ ViewModel sang repository

~~~swift
import Foundation

struct DraftWrite: Sendable {
    let id: UUID
    let notes: String
    let editGeneration: Int
    let expectedStoreRevision: Int
}

struct DraftWriteReceipt: Sendable {
    let id: UUID
    let editGeneration: Int
    let newStoreRevision: Int
}

protocol DraftPersisting: Sendable {
    func persist(_ write: DraftWrite) async throws -> DraftWriteReceipt
}
~~~

**DraftWriteReceipt** giúp caller đối chiếu kết quả với yêu cầu đã gửi. Repository thật cần bảo đảm không trả “success” trước khi dữ liệu được commit theo hợp đồng lưu, và không được chấp nhận ghi đè khi **expectedStoreRevision** đã cũ.

### 8.2. Repository actor minh họa kiểm tra version

~~~swift
actor InMemoryDraftRepository: DraftPersisting {
    private var drafts: [UUID: InspectionDraft] = [:]

    func seed(_ draft: InspectionDraft) {
        drafts[draft.id] = draft
    }

    func persist(_ write: DraftWrite) async throws -> DraftWriteReceipt {
        guard var current = drafts[write.id] else {
            throw DraftStoreError.missingDraft
        }

        guard current.revision == write.expectedStoreRevision else {
            throw DraftStoreError.revisionConflict
        }

        current.notes = write.notes
        current.revision += 1
        drafts[write.id] = current

        return DraftWriteReceipt(
            id: write.id,
            editGeneration: write.editGeneration,
            newStoreRevision: current.revision
        )
    }
}
~~~

Ví dụ này tiếp tục dùng **InspectionDraft** và **DraftStoreError** đã khai báo ở mục trước. Method được khai báo **async** để khớp hợp đồng repository, nhưng **không có await bên trong phần kiểm tra và cập nhật**, nên không có điểm suspension giữa phép kiểm tra revision và ghi dictionary trong actor. Nếu bổ sung I/O bất đồng bộ, cần xem lại invariant reentrancy trước khi dùng cấu trúc tương tự.

**InMemoryDraftRepository chỉ để học**: khi process chết thì dữ liệu mất. Với SQLite, Core Data hoặc SwiftData, repository cần giao dịch có điều kiện/version phù hợp, và có thể cần cách ly context/executor đúng API của framework. Không giả định mọi Core Data context/SwiftData model đều an toàn để chuyển trực tiếp giữa actor vì có những kiểu reference và hợp đồng concurrency riêng.

## 9. SwiftUI: @MainActor ViewModel lưu snapshot mà không báo Saved sai

Trong màn hình phiếu ngoại tuyến, UI cần giữ một **ảnh chụp state** để Compose/SwiftUI render. Trên iOS, có thể cách ly state owner bằng @MainActor rồi gọi repository async.

### 9.1. Mô hình UI state

~~~swift
import SwiftUI
import Foundation

enum LocalSavePhase: Equatable {
    case clean
    case dirty
    case saving
    case saved
    case needsReconcile
    case failed(String)
}

struct DraftEditorUiState {
    var notes: String
    var editGeneration: Int
    var savedGeneration: Int
    var storeRevision: Int
    var isSaving: Bool
    var phase: LocalSavePhase

    var hasUnsavedChanges: Bool {
        editGeneration != savedGeneration
    }
}

@MainActor
final class DraftEditorModel: ObservableObject {
    @Published private(set) var state: DraftEditorUiState

    private let draftID: UUID
    private let repository: any DraftPersisting

    init(
        id: UUID,
        initialNotes: String,
        storeRevision: Int,
        repository: any DraftPersisting
    ) {
        self.draftID = id
        self.repository = repository
        self.state = DraftEditorUiState(
            notes: initialNotes,
            editGeneration: 0,
            savedGeneration: 0,
            storeRevision: storeRevision,
            isSaving: false,
            phase: .clean
        )
    }

    func editNotes(_ value: String) {
        guard state.notes != value else { return }
        var next = state
        next.notes = value
        next.editGeneration += 1
        next.phase = .dirty
        state = next
    }

    func saveClicked() {
        guard !state.isSaving, state.hasUnsavedChanges else {
            return
        }

        let write = DraftWrite(
            id: draftID,
            notes: state.notes,
            editGeneration: state.editGeneration,
            expectedStoreRevision: state.storeRevision
        )

        var next = state
        next.isSaving = true
        next.phase = .saving
        state = next

        Task { [weak self] in
            guard let self else { return }

            defer {
                var updated = self.state
                updated.isSaving = false
                self.state = updated
            }

            do {
                let receipt = try await self.repository.persist(write)

                guard receipt.id == write.id,
                      receipt.editGeneration == write.editGeneration else {
                    var updated = self.state
                    updated.phase = .needsReconcile
                    self.state = updated
                    return
                }

                var updated = self.state
                updated.storeRevision = receipt.newStoreRevision
                updated.savedGeneration = write.editGeneration
                updated.phase =
                    updated.editGeneration == write.editGeneration
                    ? .saved
                    : .dirty
                self.state = updated
            } catch DraftStoreError.revisionConflict {
                var updated = self.state
                updated.phase = .needsReconcile
                self.state = updated
            } catch is CancellationError {
                var updated = self.state
                updated.phase = .needsReconcile
                self.state = updated
            } catch {
                var updated = self.state
                updated.phase = .failed("Không lưu được bản nháp")
                self.state = updated
            }
        }
    }
}
~~~

**Đây là ví dụ kiến trúc, không phải một màn hình production hoàn chỉnh.** Nó nhấn mạnh:

1. **@MainActor** giữ những mutation UI state trong isolation của main actor.
2. Mỗi lần người dùng sửa, **editGeneration** tăng và trạng thái chuyển dirty.
3. Save chụp **snapshot nội dung, generation và storeRevision** tại lúc bấm.
4. Khi await trả về, ViewModel **không coi kết quả cũ là thành công cho bản sửa mới**.
5. Repository xác nhận **newStoreRevision** từ kho dữ liệu có thẩm quyền.
6. **Cancellation hoặc conflict** dẫn tới trạng thái cần đối soát thay vì tuyên bố chắc chắn rằng không có gì được ghi.

**Giới hạn cần hoàn thiện khi triển khai thật:** cần xử lý trường hợp ViewModel bị giải phóng trong lúc lưu, quyết định autosave sau khi người dùng sửa tiếp, validate receipt/newStoreRevision, phân biệt lỗi chắc chắn không commit với lỗi kết quả không rõ, và refresh từ repository khi có conflict. Trong ví dụ, phần mô tả “SaveFailed” không được dùng để xóa input hay tự điều hướng khỏi form.

### 9.2. Nối UI bằng state và callback

~~~swift
import SwiftUI

struct DraftEditorView: View {
    @ObservedObject var model: DraftEditorModel

    var body: some View {
        VStack(alignment: .leading) {
            TextField(
                "Ghi chú",
                text: Binding(
                    get: { model.state.notes },
                    set: { model.editNotes($0) }
                )
            )

            Button("Lưu nháp") {
                model.saveClicked()
            }
            .disabled(
                model.state.isSaving ||
                !model.state.hasUnsavedChanges
            )

            Text(statusDescription)
        }
        .padding()
    }

    private var statusDescription: String {
        switch model.state.phase {
        case .clean: return "Không có thay đổi"
        case .dirty: return "Có thay đổi chưa lưu"
        case .saving: return "Đang lưu..."
        case .saved: return "Đã lưu trên thiết bị"
        case .needsReconcile: return "Cần kiểm tra trạng thái lưu"
        case .failed(let reason): return reason
        }
    }
}
~~~

**@ObservedObject** ở đây là observer của model được tạo/sở hữu ở tầng phù hợp. Nếu View thực sự sở hữu model ObservableObject theo lifecycle identity, có thể chọn **@StateObject**. Các cơ chế Observation mới như **@Observable** có cách sử dụng khác; hãy chọn theo deployment target và ownership, không ghép nhãn cho có.

Khi **model.state** được xuất bản dưới dạng snapshot, UI vẽ từ dữ liệu của model, không tự sửa trực tiếp repository trong SwiftUI body.

### 9.3. Vì sao không tự dismiss sau khi gọi saveClicked?

Ví dụ không an toàn:

~~~text
Button("Lưu và thoát"):
    model.saveClicked()
    dismiss()  // Sai nếu chưa biết commit thành công.
~~~

Nếu repository báo thiếu dung lượng hoặc Task bị hủy, người dùng đã mất màn hình dù dữ liệu có thể chưa được ghi. Với **SaveAndLeave**, state machine phải giữ **pending navigation destination**, đợi kết quả lưu đúng generation và chỉ điều hướng sau khi có xác nhận hợp lệ. Nếu người dùng đã sửa tiếp trong lúc Saving, phải bảo vệ bản sửa mới.

## 10. Structured concurrency và lifetime của tác vụ

**Structured concurrency** khuyến khích ràng buộc lifetime của child tasks với phạm vi async mà chúng được tạo. Khi dùng **async let** hoặc **withTaskGroup**, code có quan hệ cha-con và có thể quản lý việc đợi kết quả/cancellation rõ hơn so với tạo nhiều tác vụ không theo dõi.

### 10.1. async let cho những tác vụ độc lập

~~~swift
struct InspectionMetadata: Sendable {
    let deviceName: String
    let tags: [String]
}

protocol DeviceAPI: Sendable {
    func loadName() async throws -> String
    func loadTags() async throws -> [String]
}

func fetchMetadata(api: any DeviceAPI) async throws
    -> InspectionMetadata {

    async let name = api.loadName()
    async let tags = api.loadTags()

    let (deviceName, deviceTags) = try await (name, tags)
    return InspectionMetadata(
        deviceName: deviceName,
        tags: deviceTags
    )
}
~~~

Hai kết quả có thể được lấy đồng thời. Đây là ví dụ **thích hợp khi hai yêu cầu độc lập**. Nếu request B cần ID từ request A, không nên cố chạy song song để rồi dựa vào dữ liệu chưa có.

### 10.2. Task {} khác Task.detached {}

Với Swift:

- **Task { ... }** tạo unstructured task, có thể thừa hưởng actor context và những thuộc tính task context liên quan từ nơi tạo, tùy quy tắc của API/ngôn ngữ. Nó **không tự là child task có cấu trúc** được parent chờ kết thúc.
- **Task.detached { ... }** tạo task tách khỏi một số ngữ cảnh thừa hưởng, bao gồm actor isolation và task-local context; không nên dùng như lối tắt “chạy tất cả ngoài main actor”.
- **async let/task group** tạo cấu trúc cha-con rõ ràng hơn cho công việc trong một scope async.

Khi chuyển mutable state qua detached task, có thể gặp cảnh báo Sendable hoặc data race. **Đừng chọn detached chỉ để tránh một compiler warning**.

### 10.3. Cancellation không phải rollback

Cancellation trong Swift concurrency mang tính **hợp tác**. Task và API cần kiểm tra/đáp ứng tín hiệu cancellation phù hợp; có thể sử dụng **Task.checkCancellation()** tại điểm thích hợp.

~~~swift
func processRows(
    _ rows: [String]
) async throws -> Int {
    var processed = 0
    for row in rows {
        try Task.checkCancellation()
        if !row.isEmpty {
            processed += 1
        }
        await Task.yield()
    }
    return processed
}
~~~

Ví dụ minh họa việc kiểm tra cancellation; nó chưa xử lý I/O hay đảm bảo công việc CPU dài luôn hiệu quả. Trong một tác vụ ghi database/server, cancellation **không tự hoàn tác phần đã commit**. Sau khi nhận cancellation hoặc timeout, ứng dụng có thể cần kiểm tra lại tình trạng bản ghi.

### 10.4. Lifetime ứng dụng khác lifetime màn hình

| Loại việc | Chủ sở hữu có thể phù hợp | Vì sao |
| --- | --- | --- |
| Gợi ý tìm kiếm khi đang gõ | Screen model/Task ngắn | Query mới có thể làm request cũ không còn cần |
| Load chi tiết để vẽ View | Screen model/repository | Có thể cache, hủy khi thay ID |
| Lưu bản nháp quan trọng | Repository/coordinator với hợp đồng commit | Không để View biến mất làm dữ liệu đã được hứa lưu mất |
| Đồng bộ outbox | Service/worker/background task được OS hỗ trợ | Có thể cần tiếp tục sau khi đóng UI |
| Chụp/ghi ảnh | Adapter camera/file và coordinator | Cần cleanup/trạng thái tệp |
| Gửi phiếu chính thức | Domain use case + outbox/idempotency | Request có thể đã được server commit |

**Không gửi một Task từ View rồi giả định nó sẽ chạy đến cuối nếu app chuyển nền hoặc bị hệ điều hành kết thúc.** Actor cũng không cứu được một in-memory Task khi process chết.

## 11. MainActor, UI reentrancy và kết quả cũ

MainActor bảo vệ việc cập nhật state trên executor phù hợp, nhưng một async function @MainActor có thể tạm dừng:

~~~swift
@MainActor
final class SearchModel: ObservableObject {
    @Published private(set) var query = ""
    @Published private(set) var results: [String] = []

    private var generation = 0
    private let search: @Sendable (String) async throws -> [String]

    init(
        search: @escaping @Sendable (String) async throws -> [String]
    ) {
        self.search = search
    }

    func updateQuery(_ value: String) {
        query = value
        generation += 1
        let requestGeneration = generation

        Task {
            do {
                let found = try await search(value)
                try Task.checkCancellation()

                guard requestGeneration == generation else {
                    return
                }
                results = found
            } catch {
                // Không hiển thị lỗi của request đã cũ.
            }
        }
    }
}
~~~

Nếu người dùng gõ **AB → ABC**, response **AB** có thể về sau nhưng không được ghi đè kết quả ABC. Biến **generation** là cơ chế bảo vệ **logical race**; @MainActor bảo vệ mutation UI state, không tự biết request nào còn đúng ý định.

**Chỉ so sánh nội dung query là chưa đủ trong mọi trường hợp**, vì người dùng có thể gõ **AB → ABC → AB**: hai request AB ở các thời điểm khác nhau. Generation phân biệt được chúng.

### 11.1. Khi cần hủy request thật

Có thể giữ **Task handle** và gọi **cancel()** khi query đổi. Cần vẫn có generation check vì:

- API có thể không ngừng ngay.
- Một response/callback có thể đến sau cancellation.
- Cancellation ở client không làm backend quên một request đã xử lý.

Với search/read-only request, bỏ kết quả cũ thường là mục tiêu. Với submit/payment/upload, phải có thêm **idempotency và quy tắc commit**.

### 11.2. Cập nhật UI từ callback legacy

Một SDK Objective-C/C callback có thể gọi trên thread hoặc queue tùy hợp đồng của SDK. Nếu cần chuyển sự kiện vào model @MainActor, phải chuyển bằng API phù hợp và bảo đảm dữ liệu được gửi qua ranh giới là an toàn.

**Không dùng DispatchQueue.main.async tùy tiện để né mọi chẩn đoán actor isolation**. Với Swift concurrency, cần hiểu ranh giới Sendable, lifetime callback và trạng thái SDK có an toàn để truy cập hay không.

## 12. Actor và tài nguyên bên ngoài: database, file, network

### 12.1. Một actor có thể điều phối nhưng không biến I/O thành atomic

Giả sử cần ghi:

1. Nội dung phiếu trong database.
2. Ảnh vào thư mục app.
3. Outbox cần gửi.

Ngay cả nếu toàn bộ code được gọi trong **một actor**, process có thể chết sau bước 1 nhưng trước bước 2. Actor không tạo giao dịch nguyên tử giữa **database và hệ thống tệp**.

~~~mermaid
flowchart TD
    SAVE["Save draft + attachment"] --> TMP["Ghi tệp ảnh vào vùng tạm"]
    TMP --> VERIFY{"Tệp đã ghi hợp lệ?"}
    VERIFY -->|Không| FAIL["Giữ trạng thái lỗi, cleanup khi an toàn"]
    VERIFY -->|Có| FILE["Đưa ảnh vào vùng lưu có kiểm soát"]
    FILE --> TX["DB transaction: draft + metadata + outbox"]
    TX --> COMMIT{"Commit thành công?"}
    COMMIT -->|Có| OK["LocalSaved + PendingSync"]
    COMMIT -->|Không| REPAIR["Rollback DB, cleanup/đối soát file"]
    OK --> WORK["Worker đọc outbox bền vững"]
~~~

Sơ đồ là **chiến lược ví dụ**; thứ tự ghi file/DB và cơ chế cleanup tùy khả năng atomic rename, filesystem, schema và yêu cầu sản phẩm. Cần thiết kế rõ **điểm commit nghiệp vụ** và quy trình sửa trạng thái dang dở khi app mở lại.

### 12.2. Repository phải tuân thủ confinement của framework

Các framework lưu trữ như Core Data và SwiftData có cơ chế context/executor và đối tượng model có điều kiện an toàn riêng. Không tự đưa **NSManagedObject** hay một managed object mutable sang actor khác chỉ vì đã đánh dấu wrapper Sendable.

Hướng tiếp cận:

- Giữ đối tượng managed/database context trong phạm vi executor mà API yêu cầu.
- Chuyển **ID và immutable snapshot** giữa layer khi phù hợp.
- Ghi có version/transaction và trả receipt.
- Xử lý schema migration, lỗi thiếu dung lượng, permission và file coordination.

### 12.3. Backend không nằm trong actor của client

Actor trong iPhone không thể khóa Android device, một worker trên server hay một máy khác. Đồng thời toàn hệ thống phải dựa vào:

- **Server-side transaction/concurrency control**.
- Version/ETag/If-Match hoặc hợp đồng tương đương, nếu API hỗ trợ.
- **Idempotency key/operation ID** cho thao tác có thể retry.
- Hợp đồng đọc/đối soát khi không rõ response.

Không lấy việc “đã serialize trong actor local” làm bằng chứng rằng server chỉ tạo một phiếu.

## 13. Kotlin/Android: cùng vấn đề, cơ chế khác

Android thường dùng **Kotlin coroutines**, **Dispatchers.Main**, **Dispatchers.IO**, **StateFlow**, **Mutex** và những API lifecycle phù hợp. Các công cụ này có thể đạt mục tiêu bảo vệ state, nhưng **không phải bản dịch một-một của Swift actor/MainActor**.

### 13.1. Dispatcher quyết định nơi thực thi, không tự là khóa dữ liệu

Trong ViewModel:

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.launch
import kotlinx.coroutines.withContext

class ExampleViewModel(
    private val repository: DraftRepository
) : ViewModel() {

    fun refresh() {
        viewModelScope.launch {
            val snapshot = repository.loadSnapshot()
            renderFrom(snapshot)
        }
    }

    private fun renderFrom(snapshot: DraftSnapshot) {
        // Cập nhật StateFlow/UI state theo hợp đồng của ViewModel.
    }
}

interface DraftRepository {
    suspend fun loadSnapshot(): DraftSnapshot
}
~~~

Đây là khung minh họa, cần định nghĩa DraftSnapshot và repository thật. **viewModelScope** mặc định thường chạy với dispatcher chính trên Android; các suspension function được thiết kế đúng không nhất thiết chặn main thread. Nếu repository làm blocking I/O, cần sử dụng dispatcher hoặc API bất đồng bộ phù hợp **trong repository**.

**withContext(Dispatchers.IO)** cho công việc blocking I/O là một công cụ điều phối, nhưng **không tự bảo vệ shared MutableList hoặc đảm bảo transaction**. Cũng không nên bọc mọi suspend API có sẵn bằng IO một cách máy móc nếu thư viện đã quản lý thread đúng.

### 13.2. Mutex bảo vệ một đoạn critical section

~~~kotlin
import kotlinx.coroutines.sync.Mutex
import kotlinx.coroutines.sync.withLock

class InventoryCounter(initial: Int) {
    private val mutex = Mutex()
    private var remaining = initial

    suspend fun claim(): Boolean =
        mutex.withLock {
            if (remaining <= 0) {
                false
            } else {
                remaining -= 1
                true
            }
        }

    suspend fun count(): Int =
        mutex.withLock { remaining }
}
~~~

**Mutex** giúp tuần tự hóa những đường truy cập **cùng dùng mutex đó**. Nó không bảo vệ một code path khác bỏ qua khóa, database process khác hoặc backend.

Không giữ mutex trong lúc gọi network lâu nếu có thể thiết kế **reservation/version** ngắn hơn; khóa kéo dài khiến UI/tác vụ khác chờ và có nguy cơ deadlock khi code phụ thuộc ngược vào resource đang khóa.

### 13.3. StateFlow và atomic update

~~~kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.update

data class CounterUiState(
    val completed: Int = 0,
    val error: String? = null
)

private val uiState = MutableStateFlow(CounterUiState())

fun incrementCompleted() {
    uiState.update { current ->
        current.copy(completed = current.completed + 1)
    }
}
~~~

**MutableStateFlow.update** hỗ trợ cập nhật giá trị theo cơ chế atomic ở phạm vi state flow, nhưng hàm cập nhật có thể được **đánh giá lại** khi có cạnh tranh; vì vậy lambda nên **không có side effect** như gửi network, ghi DB hay tăng một biến ngoài.

**Đừng mutate MutableList trong state rồi gán lại cùng reference** và kỳ vọng observer luôn nhận thay đổi. StateFlow có cơ chế conflation dựa trên equality. Hãy dùng immutable snapshot hoặc collection có hợp đồng quan sát rõ.

### 13.4. Dispatchers.Main tương ứng ý tưởng gì với @MainActor?

| Mục đích | Swift/iOS | Kotlin/Android |
| --- | --- | --- |
| Cô lập mutation presentation state | **@MainActor** | Confinement theo main dispatcher/viewModelScope và kiến trúc StateFlow |
| Cô lập state mutable ngoài UI | **actor** | Mutex, single-owner coroutine, channel/state machine và cách khác |
| Trả state tới UI | ObservableObject/Observation | StateFlow/Compose state |
| I/O không chặn UI | async service/repository với executor phù hợp | suspend APIs, Dispatchers.IO khi cần |
| Ngăn kết quả cũ ghi đè mới | Generation/revision check | Generation/revision check |
| Bảo vệ DB nhiều actor/process | DB transaction/version | DB transaction/version |

**@MainActor là cơ chế isolation của ngôn ngữ Swift**, trong khi **Dispatchers.Main** là dispatcher của Kotlin coroutines. Không coi việc “cùng chạy main” là đảm bảo tương đương về hệ thống type checking hay Sendable.

### 13.5. Structured concurrency và vòng đời Android

**viewModelScope** và lifecycle-aware collection giúp quản lý nhiều tác vụ gắn với màn hình. Nhưng:

- ViewModel bị clear thì tác vụ trong viewModelScope thường bị cancel.
- Process death không cho coroutine cơ hội chạy đến cuối.
- Công việc cần bảo đảm thử lại nên được đưa vào **repository/outbox + WorkManager** theo chính sách.
- Không coi WorkManager enqueue là xác nhận đã đồng bộ.

## 14. Nhiều actor, nhiều cửa sổ và nhiều process

**Một actor có thể nhất quán ở phạm vi riêng, nhưng nhiều actor cùng tương tác không tạo transaction chung.**

Ví dụ:

~~~text
Actor A: quản lý nội dung phiếu
Actor B: quản lý danh sách ảnh
Actor C: quản lý outbox
~~~

Nếu nghiệp vụ yêu cầu **“nội dung phiếu và metadata ảnh phải cùng tồn tại trước khi outbox gửi”**, cần một **transaction coordinator hoặc repository bền vững** đặt invariant đó ở ranh giới commit. Không chỉ gọi lần lượt:

~~~text
await actorA.saveDraft()
await actorB.addImage()
await actorC.enqueueUpload()
~~~

và coi ba bước như một transaction nguyên tử; app có thể dừng hoặc một bước có thể thất bại giữa chừng.

### 14.1. Nhiều scene trên iPad

Hai cửa sổ có thể hiển thị:

~~~text
Scene 1: mở phiếu EQ-204, buffer đang Dirty
Scene 2: mở phiếu EQ-204, thêm một ảnh
~~~

State **chọn phiếu, focus và raw editing text** có thể thuộc từng scene. Dữ liệu đã lưu dùng chung repository; nếu cả hai scene sửa cùng bản ghi, cần version check hoặc merge policy.

**Đặt selectedDraftId vào một global actor singleton không tự là đúng thiết kế**, vì nó có thể khiến hai cửa sổ buộc chọn cùng một phiếu dù người dùng muốn khác nhau.

### 14.2. Extension và process khác

Share Extension hoặc background process có thể truy cập dữ liệu dùng chung qua App Groups/cơ chế được nền tảng hỗ trợ. Một **actor trong process ứng dụng chính** không bảo vệ code ở **process extension**. Cần:

- Shared storage đúng entitlement/capability và sandbox.
- Transaction/file coordination phù hợp khi có truy cập song song.
- ID và version của dữ liệu dùng chung.
- Quy trình reload/refetch khi dữ liệu từ extension xuất hiện.

### 14.3. Android process và worker

Tương tự, một Mutex trong process Android không đồng bộ process khác hoặc server. Room/SQLite transaction, cơ chế file phù hợp và giao thức API có version mới bảo vệ dữ liệu ở phạm vi rộng hơn.

**Không dùng global singleton trong RAM làm nguồn sự thật duy nhất của outbox** nếu yêu cầu cần sống qua process death.

## 15. Tình huống xuyên suốt: lưu phiếu ngoại tuyến và đồng bộ nền

Giả sử kỹ thuật viên dùng ứng dụng Field Inspection. Một phiếu có:

- **draftId**: định danh bền vững của bản nháp.
- **editing buffer**: ghi chú và ảnh người dùng chưa commit.
- **editGeneration**: thứ tự các thay đổi trong một phiên nhập.
- **storeRevision**: version của bản ghi được local repository xác nhận.
- **pending operation ID**: định danh ổn định của một yêu cầu gửi nằm trong outbox.
- **serverAckRevision**: version dữ liệu mà backend đã xác nhận nhận hoặc chấp nhận theo hợp đồng.

Một kiểu trạng thái minh họa:

~~~swift
struct InspectionSyncSnapshot: Sendable {
    let draftID: UUID
    let localRevision: Int
    let pendingOperationID: UUID?
    let serverAckRevision: Int?

    var isSynced: Bool {
        serverAckRevision == localRevision &&
        pendingOperationID == nil
    }
}
~~~

**Đây là công thức minh họa có điều kiện**, không phải invariant chung cho mọi backend. Nếu một phiếu có nhiều yêu cầu đồng bộ cùng lúc, có outbox cho ảnh riêng hoặc server dùng version khác local revision, cần một trạng thái chi tiết hơn và định nghĩa cách ánh xạ version. Hãy xác định **Synced** theo chính sách xác nhận của hệ thống thật, không chỉ vì hai integer trùng nhau.

### 15.1. Luồng người dùng nhập trong khi autosave đang chạy

~~~mermaid
sequenceDiagram
    actor U as Kỹ thuật viên
    participant V as @MainActor Editor Model
    participant R as Repository actor
    participant DB as Database
    participant W as Background Worker
    participant S as Backend
    U->>V: Nhập ghi chú A (gen 1)
    V-->>U: Dirty
    U->>V: Bấm Lưu nháp
    V->>R: persist(gen=1, expectedStoreRevision=7)
    R->>DB: Conditional update revision 7
    U->>V: Nhập tiếp AB (gen 2)
    V-->>U: Vẫn Dirty
    DB-->>R: Commit revision 8
    R-->>V: Receipt(gen=1, newStoreRevision=8)
    V-->>U: Không đánh dấu gen 2 là Saved
    U->>V: Bấm Lưu nháp lần nữa
    V->>R: persist(gen=2, expectedStoreRevision=8)
    R->>DB: Conditional update revision 8
    DB-->>R: Commit revision 9
    R-->>V: Receipt(gen=2, newStoreRevision=9)
    V-->>U: LocalSaved
    U->>V: Hoàn tất phiếu
    V->>R: Commit outbox operationID, revision 9
    R->>DB: Transaction ghi yêu cầu
    DB-->>R: PendingSync
    R->>W: Yêu cầu scheduler thử gửi khi phù hợp
    Note over V,W: App có thể vào nền hoặc bị hệ điều hành kết thúc
    W->>DB: Đọc yêu cầu còn chờ
    W->>S: Gửi operationID ổn định + dữ liệu revision 9
    alt Server chấp nhận
        S-->>W: Ack hợp lệ
        W->>DB: Commit trạng thái Synced
    else Timeout hoặc phản hồi mất
        S-->>W: Không chắc kết quả
        W->>DB: Giữ pending để retry/đối soát
    end
~~~

### 15.2. Những invariant bắt buộc

| Invariant | Ý nghĩa |
| --- | --- |
| **Không ghi đè bản mới bằng save cũ** | Receipt có editGeneration cũ không thể chứng minh buffer mới đã lưu |
| **LocalSaved sau commit** | ViewModel chỉ hiển thị đã lưu khi repository trả bằng chứng hợp lệ |
| **PendingSync là dữ liệu bền vững** | Đóng editor không làm mất ý định gửi |
| **Synced sau xác nhận backend** | Scheduler enqueue, có Wi-Fi hoặc Task chạy xong không đủ |
| **Operation ID ổn định qua retry** | Backend có thể chống gửi trùng khi response bị mất |
| **Conflict được biểu diễn rõ** | Version cũ không tự overwite bản được người khác cập nhật |
| **UI state không sở hữu nguồn sự thật lâu dài** | Process death phải có đường đọc lại DB/outbox |

### 15.3. Actor bảo vệ những vùng nào?

**@MainActor** có thể bảo vệ:

- TextField editing buffer.
- Trạng thái Saving/Dirty/Saved/Failed hiển thị.
- ID phiếu đang được ViewModel phụ trách.
- Các request generation để bỏ response cũ.

**Repository actor hoặc các service tương ứng** có thể bảo vệ:

- Dữ liệu cache mutable trong process.
- Điều phối request cho một draft.
- Giao tiếp với database, nhận và xử lý kết quả transaction.
- Phối hợp outbox và scheduler.

**Database/backend** phải bảo vệ:

- Tính nguyên tử và version của bản ghi bền vững.
- Quy tắc chấp nhận nghiệp vụ, quyền và xung đột từ nhiều thiết bị.
- Tính idempotent của thao tác có thể retry.

Không có actor nào trong ứng dụng đơn lẻ có thể thay toàn bộ các tầng này.

## 16. Đồng bộ sau khi người dùng đóng màn hình

### 16.1. Actor sống trong process, không tồn tại vĩnh viễn

Một actor là object trong process. Khi hệ điều hành kết thúc process, cả actor, queue trong RAM và những Task chỉ tồn tại trong bộ nhớ đều biến mất.

Vì vậy:

1. Lưu bản nháp và outbox trong kho **bền vững** trước khi công bố trạng thái phù hợp.
2. Yêu cầu scheduler của Android/iOS chạy lại theo điều kiện mà nền tảng hỗ trợ.
3. Khi app/worker được chạy lại, đọc outbox còn chờ từ database.
4. Gửi với operation ID ổn định; xử lý xác nhận, lỗi, auth và retry có backoff.
5. Cho người dùng xem trạng thái mới nhất từ repository, không từ một actor trong process cũ.

**@MainActor không phải một cơ chế background scheduling.** Tương tự, Kotlin Mutex không phải WorkManager.

### 16.2. Android và iOS có chính sách nền khác nhau

| Yêu cầu | Android | iOS |
| --- | --- | --- |
| Công việc trì hoãn cần thử lại | **WorkManager** khi phù hợp | **BackgroundTasks** khi phù hợp |
| Upload/download do OS hỗ trợ khi app không foreground | Cơ chế phù hợp như WorkManager/transfer API/foreground service theo điều kiện | **Background URLSession** khi phù hợp |
| Việc rất ngắn gắn với màn hình | lifecycle-aware coroutine/Task | Task/SwiftUI .task theo lifecycle |
| Lưu bản nháp | Repository + local DB/file | Repository + local DB/file |
| Trạng thái đồng bộ | Outbox, operation ID, version | Outbox, operation ID, version |

**Không hứa scheduler sẽ chạy ngay sau khi enqueue**. Tùy tình trạng pin, mạng, chính sách hệ thống, quyền và phiên bản OS, công việc có thể bị trì hoãn hoặc giới hạn.

### 16.3. Back/dismiss khác cancellation nghiệp vụ

Người dùng bấm Back khi đang có công việc:

- Nếu đang tải một ảnh preview có thể thay thế, việc hủy tác vụ ngắn có thể hợp lý.
- Nếu người dùng vừa nhấn **Lưu nháp**, chưa có receipt, UI không được tự hiển thị “Đã lưu” hoặc “Chắc chắn đã hủy” chỉ vì Task bị cancel.
- Nếu dữ liệu đã vào outbox, rời màn hình không nên xóa outbox.
- Nếu server có thể đã nhận phiếu nhưng phản hồi mất, một lệnh cancel không tự rollback server.

Thiết kế đúng là **mô tả rõ hợp đồng Cancel**: dừng chờ UI, hủy request có thể hủy, rollback local chưa commit, hay hủy một nghiệp vụ đã tạo theo API riêng. Mỗi hành vi có hậu quả khác.

### 16.4. Khi nào nên coi kết quả là chưa rõ?

Không phải mọi lỗi đều có nghĩa “chắc chắn không lưu”:

| Kết quả | Có thể kết luận | Không được kết luận |
| --- | --- | --- |
| Validation cục bộ thất bại trước khi gọi repository | Chưa gửi bản ghi vào bước lưu | Không phải đã commit |
| DB transaction báo rollback rõ | Bước transaction ấy không commit theo contract | Không nhất thiết ảnh/tệp tạm đã cleanup |
| Timeout HTTP | Client không nhận response trong thời gian cho phép | Server chắc chắn chưa commit |
| Task cancel khi I/O đang chạy | Task được yêu cầu hủy | I/O hoặc backend chắc chắn đã rollback |
| Server trả ack hợp lệ theo operation ID | Server đã chấp nhận theo hợp đồng | Mọi bản sửa sau ack đều đã gửi |

Một trạng thái như **NeedsReconcile/UnknownOutcome** thường chính xác hơn là phát “SaveFailed” chung cho mọi timeout khi có khả năng đã commit.

## 17. Permission, SDK callback và state từ hệ thống

Một ứng dụng di động còn chia sẻ state giữa UI và các callback SDK như camera, ảnh, vị trí hoặc thông báo.

### 17.1. Permission là trạng thái hiện tại, không phải cờ vĩnh viễn

Người dùng có thể từ chối hoặc thu hồi quyền trong Settings. Khi app quay lại:

1. Đọc trạng thái authorization thật từ API nền tảng phù hợp.
2. Chuyển kết quả qua ranh giới concurrency an toàn tới state owner.
3. Cập nhật UI theo trạng thái mới.
4. Không dùng Boolean đã được lưu từ phiên trước như bằng chứng còn quyền.

**Actor không cấp quyền thay hệ điều hành.** Nó chỉ giúp tổ chức truy cập state của ứng dụng.

### 17.2. Callback có thể về sau khi màn hình đã đổi

Giả sử:

~~~text
Màn hình chọn ảnh cho phiếu A
  -> yêu cầu picker/camera
Người dùng chuyển sang phiếu B
  -> callback ảnh của phiếu A mới đến
~~~

Nếu ViewModel chỉ có biến **currentDraftID** và đính kèm ảnh vào phiếu đang chọn tại thời điểm callback, ảnh của A có thể bị gán nhầm cho B.

Hướng bảo vệ:

- Gắn callback với **request ID và draft ID ban đầu**.
- Ở điểm nhận kết quả, đối chiếu identity và quyền hiện hành.
- Nếu tác vụ đã hết hiệu lực cho UI, không áp kết quả vào form mới.
- Nếu tệp ảnh đã được tạo, quyết định cleanup hoặc lưu vào draft A theo hợp đồng.
- Không coi việc rời màn hình là bằng chứng một side effect đã hoàn tác.

### 17.3. Biên giới Actor và API không Sendable

Một SDK cũ có thể trả object mutable không được khai báo Sendable. Không chuyển thẳng object ấy vào actor khác rồi ghi **@unchecked Sendable** để im cảnh báo. Thay vào đó, khi API cho phép, **trích xuất immutable value** như ID, URL được kiểm tra, dữ liệu ảnh đã mã hóa hoặc metadata primitive tại ranh giới thích hợp.

Mọi URL file/đường dẫn nhận từ picker phải tuân thủ lifetime và quyền truy cập do API cung cấp; actor isolation không cấp phép truy cập file bên ngoài sandbox.

## 18. Kiểm thử concurrency có thể tái hiện, không dựa vào may rủi

Lỗi đồng thời thường khó tái hiện vì phụ thuộc scheduling. Một bài kiểm thử tốt không trông chờ “chạy 10.000 lần rồi hy vọng lỗi xuất hiện”; nên **điều khiển thứ tự tác vụ** bằng fake repository hoặc điểm đồng bộ có kiểm soát.

### 18.1. Test actor reentrancy

Với ví dụ **AvailableSlots.claimUnsafe**:

~~~text
Cho remaining = 1
Giữ hai yêu cầu tại một điểm suspension được test điều khiển
Cho cả hai tiếp tục
Xác minh: không bao giờ được chấp nhận hai claim
~~~

**Task.yield không bảo đảm interleaving theo đúng thứ tự mong muốn**, nên test production nên sử dụng barrier/continuation/test double để tạo tình huống chắc chắn, không dựa vào sleep hoặc hi vọng scheduler xen ngang.

### 18.2. CheckedContinuation là công cụ mạnh nhưng phải dùng đúng

Trong Swift, **withCheckedContinuation/withCheckedThrowingContinuation** có thể giúp bọc callback và giữ một request ở trạng thái chờ trong fake, nhưng continuation phải được **resume chính xác một lần**. Resume hai lần hoặc không resume có thể gây lỗi nghiêm trọng hoặc treo test.

Một fake async repository cho test cần:

- Gắn mỗi request với một ID.
- Cho phép test hoàn tất request A hoặc B theo thứ tự chủ động.
- Đảm bảo continuation được resolve hoặc hủy/cleanup khi test kết thúc.
- Không lưu continuation trong shared mutable collection không có isolation.

### 18.3. Test request cũ đến sau request mới

~~~text
Given:
    UI query = ""

When:
    Search("AB") tạo request A, giữ A
    Search("ABC") tạo request B, giữ B
    B trả kết quả rowsABC
    A trả kết quả rowsAB sau

Expect:
    UI query vẫn "ABC"
    UI rows = rowsABC
    không hiển thị lỗi/kết quả của A
~~~

Biến thể bắt buộc: **A trả lỗi sau khi B thành công**, để chứng minh error state cũng không bị stale callback ghi đè.

### 18.4. Test save cũ hoàn tất sau khi người dùng sửa tiếp

~~~text
Given:
    storeRevision = 7
    editGeneration = 1
    notes = "A"

When:
    SaveClicked gửi request gen 1, store revision 7
    EditNotes("AB") -> gen 2
    Repository trả SavedReceipt(gen 1, newStoreRevision 8)

Expect:
    state.storeRevision = 8
    state.savedGeneration = 1
    state.editGeneration = 2
    state.hasUnsavedChanges = true
    UI không báo "Đã lưu" cho "AB"
~~~

Sau đó một request mới gửi gen 2 với **expectedStoreRevision=8** có thể được chấp nhận nếu không có ghi cạnh tranh khác.

### 18.5. Test hai scene cùng ghi bản ghi

~~~text
Repository ban đầu: revision 7
Scene A đọc 7, sửa notes="A"
Scene B đọc 7, sửa notes="B"

A persist(expectedRevision=7) -> commit revision 8
B persist(expectedRevision=7) -> conflict

Expect:
    B không âm thầm ghi đè A
    B hiển thị conflict/merge theo chính sách
~~~

Test cần chạy ở tầng repository/database, không chỉ unit test ViewModel. Nếu bản ghi có quyền/ownership riêng, thử cả trường hợp quyền sửa bị thay đổi trước khi commit.

### 18.6. Test cancellation sau commit và timeout

Một fake backend có thể:

1. Nhận request **operation ID = X**.
2. Commit phiếu theo X.
3. Giữ lại response để client timeout.
4. Nhận retry với **cùng X**.
5. Trả lại kết quả của thao tác đã nhận, không tạo bản ghi thứ hai.

**Kết quả PASS là không tạo trùng**, trạng thái outbox chỉ chuyển Synced sau khi client nhận xác nhận hợp lệ hoặc đối soát theo protocol. Không coi hủy request ở client là bằng chứng đã xóa dữ liệu server.

## 19. Ma trận kiểm thử Android/iOS

| Mã | Tình huống | Kỳ vọng |
| --- | --- | --- |
| CON-01 | Hai task claim một slot | Chỉ một claim thành công với code đúng |
| CON-02 | Actor method await giữa check và update | Test phát hiện logical race của mã cố tình sai |
| CON-03 | replaceNotes với expectedRevision cũ | Conflict, không ghi đè |
| CON-04 | Gửi immutable snapshot qua actor | Không rò shared mutable reference |
| CON-05 | Strict concurrency compiler check | Không dùng @unchecked Sendable để che race chưa xử lý |
| CON-06 | @MainActor model nhận kết quả background | UI state được cập nhật theo isolation phù hợp |
| CON-07 | Xử lý CPU nặng trên MainActor | Đo jank, không để blocking work trong critical UI path |
| CON-08 | Search A trả sau B | Kết quả B vẫn hiện |
| CON-09 | Lỗi Search A trả sau B | Không hiện lỗi giả cho query B |
| CON-10 | Edit gen 2 khi đang save gen 1 | Gen 2 vẫn Dirty sau receipt gen 1 |
| CON-11 | Hai SaveClicked liên tục | Không phát tác vụ ghi trùng trái hợp đồng |
| CON-12 | Hai scene cùng persist version cũ | Một request conflict hoặc được merge có kiểm soát |
| CON-13 | DB local thiếu dung lượng | Không báo Saved khi commit không thành công |
| CON-14 | Ảnh ghi tệp thành công nhưng DB lỗi | Có cleanup/reconciliation, không tham chiếu ảnh hỏng |
| CON-15 | DB thành công nhưng process chết trước enqueue | Outbox bền vững còn việc cần gửi |
| CON-16 | Backend commit rồi mất response | Retry cùng operation ID, không tạo trùng |
| CON-17 | Worker chạy lại khi app không foreground | Đọc dữ liệu bền vững, không phụ thuộc ViewModel cũ |
| CON-18 | User bấm Back khi đang Saving | Không tuyên bố cancellation là rollback |
| CON-19 | App bị kill rồi mở lại | Đọc bản nháp đã commit, không suy ra từ RAM |
| CON-20 | Camera callback cho draft A sau khi chọn B | Không đính kèm ảnh A vào draft B |
| CON-21 | Permission bị thu hồi | State phản ánh authorization mới, không crash |
| CON-22 | Task group một child fail | Quy tắc xử lý kết quả/hủy/scope rõ, không bỏ sót lỗi |
| CON-23 | Cancel tác vụ đọc | Không áp kết quả cũ sau khi user đổi ý |
| CON-24 | Thay đổi locale khi Saving | Không tăng revision hay tạo save mới vì chuỗi hiển thị đổi |
| CON-25 | KMP/Android/iOS cùng giao thức backend | Cùng operation/version semantics, adapter nền tảng được test |
| CON-26 | Thực hiện I/O trong actor | Không chặn UI và có giới hạn concurrency/resource phù hợp |
| CON-27 | Event nhiều lần từ SDK legacy | Không làm tăng counter/outbox sai hoặc callback sau dispose |
| CON-28 | Outbox có nhiều phiếu | Không ghép xác nhận của phiếu A sang B |

### 19.1. Công cụ chẩn đoán

**Swift/iOS**:

- Bật mức kiểm tra **strict concurrency** phù hợp với ngôn ngữ/compiler của dự án.
- Dùng **Thread Sanitizer** ở những cấu hình/toolchain hỗ trợ để phát hiện một số data race khi test.
- Dùng **Xcode Instruments, Time Profiler, Hangs** để xác định tác vụ làm chậm UI.
- Ghi log cấu trúc có request ID, draft ID giả hoặc đã băm phù hợp chính sách, edit generation và store revision.

**Android/Kotlin**:

- Dùng coroutine test utilities/virtual scheduler và fake repository để điều khiển thứ tự.
- Dùng Android Studio profiler/trace khi nghi có tác vụ blocking trên main.
- Kiểm tra đúng lifecycle và StateFlow collection; đừng chỉ căn cứ số lần recomposition.
- Xác thực tình huống process restart và WorkManager trên thiết bị theo phiên bản hỗ trợ.

**Lưu ý:** Thread Sanitizer và compiler checking hữu ích nhưng **không bảo đảm phát hiện mọi logical race**. Một actor có thể hoàn toàn không có data race nhưng vẫn mắc lỗi reentrancy hoặc commit sai version. Cần test nghiệp vụ riêng.

### 19.2. Không làm rò dữ liệu trong telemetry

Khi điều tra concurrency, không log raw:

- Ghi chú hiện trường chứa thông tin khách hàng.
- Token truy cập, Keychain secret.
- Số điện thoại, địa chỉ hoặc ảnh.
- Toàn bộ payload API.

Có thể log **mã test**, **request ID**, **revision**, **event type**, **elapsed duration** và trạng thái kết quả. Nếu ID nghiệp vụ là dữ liệu nhạy cảm, dùng correlation ID được sinh riêng và chính sách retention thích hợp.

## 20. Những sai lầm thường gặp

**“Có async/await là không còn race condition.”** Sai. Async mô tả điểm suspension; state vẫn có thể bị cạnh tranh hoặc kết quả đến sai thứ tự.

**“Actor method luôn chạy nguyên vẹn đến cuối, không ai xen vào.”** Sai nếu có await; actor reentrancy cho phép công việc khác chạy trong lúc method tạm dừng.

**“Actor chính là một thread riêng.”** Sai. Actor isolation dựa trên executor/runtime, không hứa một thread riêng cho mỗi actor.

**“@MainActor cho phép mọi code CPU nặng chạy an toàn cho UX.”** Sai. Synchronous work nặng vẫn có thể block UI.

**“@MainActor model thì repository chắc chắn đúng.”** Sai. Version, DB transaction, backend vẫn cần hợp đồng riêng.

**“Mọi closure đều có thể capture object mutable và thêm @Sendable sau.”** Sai. Cần bảo vệ ownership và kiểm tra Sendable của capture.

**“@unchecked Sendable sửa được data race.”** Sai. Nó chỉ đưa ra một cam kết mà developer phải tự bảo đảm.

**“Task.detached luôn là cách chạy nền tốt nhất.”** Sai. Nó thay đổi context thừa hưởng và dễ gây lỗi isolation/lifetime.

**“Task tạo trong SwiftUI View luôn chạy đến hết khi app bị kill.”** Sai. Process death hủy mọi state/task trong RAM.

**“Cancellation đồng nghĩa rollback database/server.”** Sai. Tác động đã commit có thể vẫn còn.

**“Đồng bộ trong một actor đủ để bảo vệ nhiều process.”** Sai. Actor chỉ tồn tại trong process của nó.

**“Đọc version 7, await network rồi ghi version 8 là an toàn.”** Không đủ. State có thể đổi trong await; cần validate lại.

**“editGeneration bằng storeRevision.”** Không phải luôn vậy. Người dùng có thể nhập nhiều ký tự trước một lần commit.

**“StateFlow.update có thể gọi API trong lambda.”** Không nên. Lambda có thể được thực thi lại khi có cạnh tranh, gây side effect lặp.

**“Dispatchers.IO là mutex.”** Sai. Dispatcher điều phối nơi chạy, không bảo vệ biến chung.

**“Actor bảo đảm ba thao tác DB/file/outbox nguyên tử.”** Sai. Phải có transaction/coordinator và chiến lược khôi phục.

**“WorkManager/BackgroundTasks enqueue nghĩa là backend đã nhận.”** Sai. Scheduler không phải server ack.

**“Số lần UI recomposition nhiều chứng minh lỗi concurrency.”** Không chính xác. Cần trace nguồn state và side effect.

**“Thread Sanitizer không báo lỗi tức là không có race condition.”** Sai. Nó không chứng minh toàn bộ business logic đúng.

**“Một request server timeout nghĩa là chắc chắn chưa tạo phiếu.”** Sai. Cần operation ID và đối soát khi kết quả không rõ.

## 21. Quy trình áp dụng actor và bảo vệ state trong dự án

1. **Liệt kê shared mutable state**: screen state, cache, image metadata, outbox và phiên bản bản ghi.
2. **Chỉ định owner** cho từng loại dữ liệu: @MainActor UI model, repository actor/context, DB transaction, backend.
3. **Tách dữ liệu có thể chuyển giữa owner** thành immutable/Sendable snapshot khi phù hợp.
4. **Vẽ đường đi của event và async result**: người dùng, SDK callback, network, worker, process restart.
5. **Xác định invariant**: Saved sau commit, Synced sau ack, không ghi đè version, không callback ảnh sai draft.
6. **Đánh dấu await points** trong actor method, kiểm tra giả định nào có thể lỗi thời sau khi tiếp tục.
7. **Định nghĩa optimistic concurrency** ở tầng repository: expected revision, transaction và conflict strategy.
8. **Xác định lifetime công việc**: screen-bound, app-wide hay durable background work.
9. **Đưa thao tác cần retry vào outbox** với ID ổn định, không phụ thuộc vào actor RAM.
10. **Kiểm thử đảo thứ tự kết quả** bằng fake/barrier; test cancellation và timeout sau commit.
11. **Bật compiler/runtime diagnostics** phù hợp, không dùng annotation để che lỗi.
12. **Kiểm tra trên Android và iOS riêng**, nhất là lifecycle, permission, background và SDK bridge.

### Checklist trước khi merge

- [ ] Mọi shared mutable state có một owner và cơ chế truy cập rõ.
- [ ] @MainActor bao phủ mutation presentation state cần isolation.
- [ ] Không làm blocking network/file/CPU nặng trên UI actor/main thread.
- [ ] Kiểu chuyển qua actor boundary được kiểm tra Sendable/ownership.
- [ ] Không dùng @unchecked Sendable chỉ để im compiler.
- [ ] Không dựa vào state đọc trước await mà không xác minh lại khi cần.
- [ ] Check-and-set nằm trong một đoạn atomic/transaction thích hợp.
- [ ] editGeneration không bị nhầm với repository/server version.
- [ ] Result của request cũ không đánh dấu bản sửa mới là Saved/Synced.
- [ ] Local commit và remote ack có trạng thái và bằng chứng riêng.
- [ ] Cancellation/timeout không bị hiểu thành rollback chắc chắn.
- [ ] Worker/outbox không phụ thuộc lifetime ViewModel hoặc actor trong RAM.
- [ ] Nhiều cửa sổ/process/device có version/conflict handling.
- [ ] Camera/permission callback được gắn đúng request/draft ID.
- [ ] Có test reentrancy, race, conflict, process restart và idempotency.

## 22. Bài tập thực hành

### Bài tập 1 — Phân loại lỗi đồng thời

Một ứng dụng có ba hiện tượng:

1. Hai thread cùng thay đổi một mảng mutable mà không có đồng bộ.
2. Hai actor method cùng kiểm tra một quota trước await và đều quyết định đặt chỗ.
3. UI nhận kết quả tìm kiếm “AB” sau khi đã hiển thị kết quả “ABC”.

Hãy phân loại **data race** hay **logical race** của từng tình huống; giải thích vì sao **chỉ thêm await** không giải quyết tự động.

### Bài tập 2 — Sửa actor reentrancy

Cho code:

~~~swift
actor VoucherStore {
    private var available = 1

    func redeem() async -> Bool {
        guard available > 0 else { return false }
        await Task.yield()
        available -= 1
        return true
    }
}
~~~

Hãy:

1. Vẽ interleaving làm **available = -1** khi hai task cùng gọi.
2. Viết lại hàm để check-and-decrement là một bước không có await.
3. Nêu vì sao nếu việc redeem cần xác nhận **server**, local actor vẫn chưa đủ để đảm bảo chỉ có một voucher được cấp trên toàn hệ thống.

### Bài tập 3 — MainActor và chi phí UI

Một ViewModel SwiftUI đánh dấu **@MainActor** rồi trong phương thức gọi sự kiện nút Lưu lại xử lý đồng bộ danh sách **100.000 ảnh**, nén hàng loạt và ghi tệp trên main actor.

Hãy xác định:

- Phần nào nên ở MainActor?
- Phần nào nên chuyển sang service/worker bất đồng bộ?
- Vì sao bỏ toàn bộ @MainActor khỏi ViewModel không phải giải pháp đúng?
- Có thể dùng công cụ nào để xác minh độ trễ trên iOS?

### Bài tập 4 — Phân biệt edit generation và store revision

Đầu vào:

~~~text
storeRevision = 12
editGeneration = 4
savedGeneration = 3
notes = "Cần thay vòng bi"
~~~

Người dùng nhấn Lưu, tạo request cho **gen 4** với **expectedStoreRevision=12**. Trước khi receipt trở lại, họ gõ tiếp thành **gen 5**. Repository trả thành công và **newStoreRevision=13** cho gen 4.

Hãy xác định trạng thái đúng của:

- storeRevision;
- savedGeneration;
- editGeneration;
- hasUnsavedChanges;
- nội dung UI có được hiện **“Đã lưu”** cho gen 5 hay không.

### Bài tập 5 — Hai scene và conflict

Trên iPad, Scene A và Scene B cùng mở phiếu EQ-204 tại **storeRevision=7**.

~~~text
Scene A: thêm ghi chú, persist(expectedRevision=7)
Scene B: sửa ảnh, persist(expectedRevision=7)
~~~

Giả sử A commit trước, DB lên revision 8. Hãy nêu:

1. Repository phải trả gì cho B?
2. Vì sao việc cả hai ViewModel đều dùng @MainActor vẫn chưa giải quyết lost update?
3. Khi nào có thể merge, khi nào cần người dùng xử lý conflict?

### Bài tập 6 — Sendable và SDK legacy

Một callback của thư viện camera cũ trả về một object mutable chứa metadata ảnh và URL tạm. Lập trình viên gắn **@unchecked Sendable** lên class rồi chuyển qua nhiều Task và actor.

Hãy mô tả nguy cơ và một thiết kế thay thế gồm:

- Owner của object SDK.
- Snapshot immutable hoặc ID mà actor khác có thể nhận.
- Lifetime/quyền truy cập của tệp ảnh.
- Chiến lược cleanup nếu callback đến sau khi người dùng rời editor.

### Bài tập 7 — Task, Task.detached và structured concurrency

Một lập trình viên dùng **Task.detached** cho mọi công việc để “tránh main thread”. Hãy chỉ ra các giả định sai:

- Task.detached có thừa hưởng MainActor không?
- Nó có tự trở thành child task của scope đang gọi không?
- Dữ liệu mutable capture có cần xem xét Sendable không?
- Việc tạo task detached có tự bảo đảm công việc vẫn tồn tại khi app bị kill không?

Đề xuất trường hợp nào dùng async let/task group hoặc một repository actor thay thế.

### Bài tập 8 — Kotlin StateFlow và side effect trong update

Cho:

~~~kotlin
state.update { current ->
    api.submitDraft(current.draftId) // Side effect sai chỗ
    current.copy(status = "Sending")
}
~~~

Hãy giải thích tại sao lời gọi API trong lambda **update** có thể nguy hiểm khi nhiều coroutine cùng cập nhật state. Thiết kế lại luồng **SubmitClicked → use case → outbox → UI state**.

### Bài tập 9 — Hủy sau khi server commit

Backend nhận **operation ID X** để tạo phiếu và đã commit, nhưng response bị mất. Người dùng bấm Back, client cancel coroutine rồi mở lại app.

Hãy xác định:

- Client có thể biết chắc server chưa ghi không?
- Outbox cần giữ những trường nào?
- Retry dùng cùng X hay tạo Y?
- Trạng thái nào được hiển thị trước khi đối soát?
- Khi nào mới được hiển thị Synced?

### Bài tập 10 — Transaction giữa tệp ảnh và database

Ứng dụng chụp hai ảnh, ghi metadata vào DB, rồi process bị kết thúc trước khi tệp ảnh thứ hai ghi xong. Khi mở lại, UI đọc được DB nhưng hiển thị ảnh hỏng.

Hãy mô tả cơ chế:

1. Ghi tạm và kiểm tra tệp.
2. Điểm commit nghiệp vụ.
3. Đối soát metadata với tệp.
4. Cleanup tệp mồ côi.
5. Bảo đảm không báo LocalSaved khi cam kết chưa được đáp ứng.

Giải thích vì sao actor đơn lẻ không thể làm cả DB và filesystem thành một transaction atomic.

### Bài tập 11 — Callback camera đến muộn

Người dùng mở camera để chụp ảnh cho **draft A**, sau đó chuyển sang **draft B**. Callback của camera trả về ảnh của A khi B đang hiển thị.

Hãy đề xuất cấu trúc request chứa ID và luồng xử lý kết quả an toàn. Actor/MainActor giúp ở bước nào và **không** giúp ở bước nào?

### Bài tập 12 — Thiết kế bộ test

Đề xuất ít nhất tám test cho một editor hỗ trợ Android/iOS, có:

- Nhiều request tìm kiếm.
- Save bất đồng bộ.
- Hai màn hình/scene cùng sửa bản nháp.
- Outbox và background sync.
- Camera permission và callback.
- Process restart.

Phân loại **unit/reducer test**, **repository/database integration test**, **UI test** và **thiết bị thật**. Nêu điều kiện PASS quan sát được, không chỉ viết “không crash”.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** (1) Có nguy cơ **data race** thực sự trên bộ nhớ; (2) **logical race** vì hai method actor có thể xen vào tại await dù trạng thái actor không bị data race; (3) **logical race** do response không theo thứ tự ý định. await không tự bảo đảm version, thứ tự hoặc tính nguyên tử.

**Bài 2:** Check quota và giảm quota trong cùng actor method không có await giữa hai bước. Nếu server thực hiện redeem, cần server-side transaction/idempotency hoặc reservation token; actor local chỉ bảo vệ biến trong process.

**Bài 3:** UI state và thông báo tiến trình thuộc @MainActor; nén ảnh/I-O cần service điều phối phù hợp và dữ liệu chuyển qua ranh giới an toàn. Không xóa MainActor khỏi ViewModel vì nó cần cập nhật SwiftUI đúng isolation. Dùng Instruments/Time Profiler/Hangs và kiểm thử tương tác.

**Bài 4:** storeRevision chuyển **12 → 13**, savedGeneration thành **4**, editGeneration vẫn **5**, hasUnsavedChanges **true**. UI không được báo “Đã lưu” cho bản gen 5; cần thêm save hợp lệ với expectedStoreRevision=13 khi người dùng/sản phẩm yêu cầu.

**Bài 5:** B nhận conflict vì expectedRevision 7 không còn khớp DB 8. MainActor của hai scene không thay thế DB transaction/version. Nếu hai field độc lập và có business merge policy rõ thì cân nhắc merge, nhưng không tự ghi đè/merge trường nhạy cảm hoặc dữ liệu cần xác nhận nghiệp vụ.

**Bài 6:** @unchecked Sendable không tạo synchronization. Giữ object SDK trong owner/executor phù hợp, trích xuất immutable snapshot có ID và metadata an toàn, quản lý quyền/lifetime tệp theo API, dùng request/draft ID để loại bỏ callback cũ và cleanup khi phù hợp.

**Bài 7:** Detached task không thừa hưởng actor isolation theo cách Task thường có thể thừa hưởng; không tự trở thành structured child task và không tồn tại sau process death. Capture cần tuân thủ Sendable. Dùng async let/task group cho các yêu cầu độc lập trong scope, actor/repository cho state có owner rõ.

**Bài 8:** Lambda **StateFlow.update** có thể chạy lại khi có contention, khiến API bị gọi nhiều lần ngoài ý định. Event handler/use case ghi outbox một lần theo hợp đồng, state update lambda chỉ cập nhật snapshot thuần; worker/backend xử lý retry và idempotency.

**Bài 9:** Client không thể chắc server chưa commit khi response bị mất. Giữ operation ID X, draft ID, nội dung/revision và trạng thái Pending hoặc NeedsReconcile trong kho bền vững. Retry/đối soát theo **cùng X**; chỉ Synced khi backend xác nhận đúng thao tác và phiên bản.

**Bài 10:** Ghi tệp vào vùng tạm, validate và chuyển vào vùng lưu theo chiến lược; commit metadata/phiếu/outbox trong transaction; sau crash đối soát tệp thiếu hoặc mồ côi. Actor không biến hai hệ thống lưu trữ độc lập thành transaction chung.

**Bài 11:** Request có **requestID, draftID, thời điểm/phiên context**; callback phải đối chiếu ID trước khi áp state. MainActor bảo vệ UI state, actor/repository có thể điều phối ghi tệp; cả hai không tự biết ảnh thuộc phiếu A hay B nếu không giữ identity và hợp đồng.

**Bài 12:** Unit test stale search A/B, save gen cũ, reducer invariant; integration test expectedRevision conflict và transaction/outbox; UI test Saving/Failed/permission denied; device test camera, background scheduling và process restart. PASS khi không mất dữ liệu đã commit, không duplicate operation, không áp callback sai draft và chỉ hiển thị Saved/Synced sau xác nhận thích hợp.

</details>

## Tổng kết

**Actor và MainActor giải quyết bài toán quyền sở hữu và truy cập trạng thái, không thay thế toàn bộ cơ chế nhất quán nghiệp vụ.** Trong Swift, **actor isolation** bảo vệ state mutable của một actor, **@MainActor** giúp quản lý presentation state, còn **Sendable** làm rõ việc chuyển dữ liệu qua ranh giới concurrency. Tuy nhiên, một actor method có **await** vẫn có thể bị task khác xen vào trước khi tiếp tục; vì vậy, mọi giả định đã đọc trước await cần được kiểm tra lại hoặc được bảo đảm bằng một hợp đồng rõ. Với ứng dụng Android/iOS, **revision/version, database transaction, cancellation policy, outbox và idempotency** bảo vệ các mốc dữ liệu mà một actor trong RAM không thể tự bảo vệ, đặc biệt khi có nhiều cửa sổ, process death và backend. So sánh với Kotlin coroutines, Mutex, StateFlow giúp thấy cùng một nguyên tắc: **cách ly đúng phạm vi, chỉ báo thành công sau khi có bằng chứng commit/ack và kiểm thử thứ tự bất đồng bộ có chủ đích**. Khi các lớp này phối hợp, giao diện có thể phản hồi mượt mà mà không đánh đổi độ tin cậy của bản nháp, ảnh và tác vụ nền.
