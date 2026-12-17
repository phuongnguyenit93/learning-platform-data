# Thu thập bằng chứng khôi phục sổ tay trên Android và iOS theo cùng ma trận gián đoạn

Ứng dụng vẫn hiện một ghi chú sau khi xoay màn hình chưa chứng minh bản nháp sẽ còn sau khi process bị kết thúc.
Một tác vụ gửi lại thành công cũng chưa chứng minh máy chủ chỉ ghi dữ liệu một lần.
Dự án này yêu cầu cài cùng hành vi trên hai bản native, tạo gián đoạn có chủ đích và đối chiếu trạng thái giao diện, dữ liệu cục bộ, hàng chờ cùng máy chủ tại những checkpoint xác định.

Bài thuộc chương **Dự án thực hành**, mô-đun **MOBILE_APPLICATION_DEVELOPMENT**.
Người học thiết kế, kiểm thử và chuẩn bị ứng dụng Android/iOS với SDK gốc, vòng đời, lưu trữ ngoại tuyến và tác vụ nền.
Phần Kotlin Multiplatform dùng để kiểm chứng việc chia sẻ một quy tắc xử lý kết quả, trong khi lưu trữ và lập lịch vẫn thuộc từng nền tảng.
Trọng tâm là bằng chứng khôi phục của một ứng dụng, không phải dashboard phát hành hoặc bảng chọn framework.

Ngữ cảnh thực hành có mã **`khoi-phuc-so-tay`**.
Tên tài khoản, ghi chú, lệnh và dữ liệu trong bài đều là dữ liệu giả lập.
Mọi bảng “mong đợi” là oracle kiểm thử; mọi log minh họa đều là mô phỏng.
Không có build, lượt chạy Android/iOS, tác vụ nền hoặc phép đo thời gian thật được thực hiện trong bài viết này.
Code là khung tích hợp cần hoàn thiện theo toolchain đã pin; trạng thái các ca bắt đầu là **NOT_RUN**.

## 1. Đầu ra của dự án

Hai nhóm Android và iOS phải nộp cùng một bộ ca với cùng dữ liệu, cùng điểm gây gián đoạn và cùng oracle nghiệp vụ.
Cách gây gián đoạn có thể khác vì mô hình vòng đời của hai hệ điều hành khác nhau.
Báo cáo cần giải thích sự khác biệt đó thay vì gọi mọi thao tác đóng ứng dụng là “kill”.

Sản phẩm cần tạo gồm:

1. Fixture gốc và quy tắc reset từng nhánh.
2. Bảng phân loại trạng thái bền vững, trạng thái phiên và trạng thái từng màn hình.
3. Native implementation Android với Compose, ViewModel, StateFlow, Room và WorkManager.
4. Native implementation iOS với SwiftUI, SwiftData, SceneStorage và BGTaskScheduler.
5. Fake server có điều khiển thứ tự phản hồi, lost ACK và idempotency receipts.
6. Ma trận gián đoạn có actual result riêng cho từng nền tảng.
7. Common rule trong `commonMain`, kiểm thử `commonTest` và kiểm tra sau khi gọi từ Swift.
8. Hồ sơ evidence gồm OS, build, trigger, checkpoint, IDs, revisions và kết quả chạy lại.
9. Bảng thời gian sửa một quy tắc ở hai bản riêng và ở bản chia sẻ logic.

Một video màn hình là một phần bằng chứng.
Để chứng minh không ghi trùng cần thêm receipt và bộ đếm logical writes của máy chủ.
Để chứng minh draft bền cần đọc lại từ disk sau khi process cũ không còn tồn tại.
Để chứng minh scene độc lập cần phân biệt scene ID và lựa chọn riêng của từng scene.

## 2. Fixture gốc và quy tắc tìm kiếm

### 2.1. Năm khóa ban đầu

Mỗi ca độc lập bắt đầu từ đúng bảng sau, trừ khi một bước nói rõ tiếp tục bước trước.
Khóa nghiệp vụ là **`(account, id)`**, không phải `id` đơn lẻ.
`rev` là phiên bản máy chủ, không phải số lần người dùng gõ trên thiết bị.

```csv
account,id,title,archived,rev
A,N01,Kế hoạch tuần,false,3
A,N02,Họp nhóm,false,1
A,N03,Họp nhóm,false,2
A,N04,Kế hoạch cũ,true,6
B,N01,Sổ riêng,false,8
```

Có năm khóa: bốn thuộc A và một thuộc B.
A có ba ghi chú chưa lưu trữ; B có một.
A/N01 và B/N01 là hai đối tượng khác nhau dù cùng chuỗi N01.
N02 và N03 có cùng title nhưng phải cùng xuất hiện; không khử trùng lặp bằng title.

### 2.2. Hợp đồng tìm kiếm

- Bỏ khoảng trắng ở hai đầu từ khóa.
- So khớp chuỗi con không phân biệt hoa thường.
- Giữ dấu tiếng Việt; `kế` không được tự biến thành `ke`.
- Chỉ lấy ghi chú chưa lưu trữ của tài khoản hiện tại.
- Sắp kết quả theo mã ghi chú tăng dần.

| Account | Từ khóa nhập | Từ khóa sau trim | Kết quả mong đợi |
|---|---|---|---|
| A | Toàn khoảng trắng | Chuỗi rỗng | A/N01, A/N02, A/N03 |
| A | `  HỌP  ` | `HỌP` | A/N02, A/N03 |
| A | `kế` | `kế` | A/N01 |
| A | `sổ` | `sổ` | Rỗng |
| B | `sổ` | `sổ` | B/N01 |

Archived A/N04 không được xuất hiện trong kết quả `kế`.
Không thêm tùy chọn bỏ dấu chỉ vì thư viện tìm kiếm hỗ trợ.
Không dùng hành vi ASCII-only của một phép so database rồi giả nó đáp ứng case-insensitive tiếng Việt.
Trong fixture nhỏ có thể lọc theo account/archived trước, rồi áp quy tắc chuỗi đã kiểm bằng contract tests.
Khi mở rộng dữ liệu, giữ đúng contract khi thay bằng index hoặc search service.

### 2.3. Oracle pure function trên Kotlin

```kotlin
data class NoteKey(val account: String, val id: String)

data class NoteSnapshot(
    val key: NoteKey,
    val title: String,
    val archived: Boolean,
    val rev: Long
)

fun expectedSearch(
    notes: List<NoteSnapshot>,
    account: String,
    rawQuery: String
): List<NoteKey> {
    val query = rawQuery.trim()
    return notes.asSequence()
        .filter { it.key.account == account }
        .filter { !it.archived }
        .filter {
            query.isEmpty() ||
                it.title.contains(query, ignoreCase = true)
        }
        .sortedBy { it.key.id }
        .map { it.key }
        .toList()
}
```

Đây là oracle cho dữ kiện đã cho, không phải thiết kế search engine cho mọi ngôn ngữ.
Giữ fixture Unicode nhất quán giữa hai bản; nếu sản phẩm cần quy tắc normalization hoặc locale rộng hơn, phải phiên bản hóa và bổ sung ca rõ ràng.
So output bằng danh sách khóa có thứ tự, không chỉ so count.
Hai kết quả đều có count 1 vẫn có thể là A/N01 và B/N01 khác nhau.

## 3. Tách các nhánh để không làm sai trạng thái đầu

### 3.1. Danh mục nhánh

| Nhánh | Điểm bắt đầu | Có tiếp tục nhánh khác không? |
|---|---|---|
| SEARCH | Năm dòng gốc, không draft/queue | Không |
| LINK | Năm dòng gốc, chưa có phiên | Không |
| SYNC | Năm dòng gốc, đăng nhập A | Mốc 1→2→3→4 nối tiếp |
| UPGRADE | App v1, năm dòng gốc + draft/R1 của mốc 1 | Thử nâng cấp riêng |
| BATCH | Năm dòng gốc, enqueue R1 và R3 | Không dùng làm đầu cho conflict |
| RESTORE-UI | Năm dòng gốc, lựa chọn/filter đã ghi | Reset cho từng loại gián đoạn |
| KMP | Input quy tắc được chốt theo test vector | Không lấy state tình cờ từ device run |

Trong SYNC, N01 của A đi từ rev 3 tới rev 4, rồi server có rev 5 do thiết bị khác.
Trong BATCH, N01 lên 4 và N02 lên 2; không có “Bản nhóm” rev 5.
Trong LINK, bộ lọc `kế` được kiểm trên dữ liệu gốc.
Không sửa title thành “Tuần mới” rồi đòi list `kế` vẫn có N01 như ca LINK ban đầu.

### 3.2. Reset là thao tác có thể kiểm chứng

Trước mỗi nhánh độc lập:

1. Dừng các runner của lượt trước.
2. Tạo lại local fixture và fake server từ revision gốc.
3. Xác nhận năm khóa cùng title, archived và rev.
4. Xác nhận draft count = 0 và queue count = 0, trừ đầu vào UPGRADE được chỉ định.
5. Xóa receipt ledger và logical-write counters của fake server.
6. Khởi tạo session và scene state đúng đầu bài.
7. Ghi run ID mới, không ghi đè run cũ.

Reset storage là thao tác của test harness với dữ liệu giả.
Nó không phải cách khôi phục ứng dụng cho người dùng có dữ liệu offline.
Nếu một worker cũ vẫn chạy sau reset, kết quả của ca mới không hợp lệ vì hai nhánh đã bị trộn.

### 3.3. Snapshot đầu vào

```text
Fixture: khoi-phuc-so-tay / baseline-v1
Keys: A/N01, A/N02, A/N03, A/N04, B/N01
Revisions: 3, 1, 2, 6, 8
Drafts: 0
Pending commands: 0
Server receipts: 0
Logical server writes: 0
Account/session: specified by branch
Actual execution: NOT_RUN in this lesson
```

Trong bản nộp thật, thêm digest của fixture và output truy vấn kiểm tra.
Không chụp toàn bộ database chứa dữ liệu thật; dự án này chỉ dùng tài khoản giả lập.

## 4. Ba loại trạng thái và nguồn khôi phục

### 4.1. Bảng trách nhiệm

| Trạng thái | Ví dụ | Nguồn khôi phục |
|---|---|---|
| Bền vững nghiệp vụ | Draft “Tuần mới”, R1, baseRev 3 | Room/SwiftData disk store |
| Bền vững máy chủ | A/N01 rev 4, receipt A/R1 | Fake server có ledger |
| Phiên xác thực | Account hiện tại, generation của phiên | Session service và credential policy |
| UI nhỏ theo màn/scene | Selected key, query `kế`, route hint | SavedStateHandle/SceneStorage phù hợp |
| Công việc đang chạy | Search T1, observer, network attempt | Tạo lại theo lifecycle, không coi là dữ liệu bền |
| Kết quả cache | List đã render, thumbnail | Có thể tái tạo từ nguồn được phép |

Không lưu toàn bộ note, draft và queue chỉ trong ViewModel hoặc SceneStorage.
Không dùng route hint để xác nhận người dùng vẫn có quyền đọc note.
Không dùng trạng thái WorkManager “SUCCEEDED” thay cho xác nhận queue đã được reconcile đúng.

### 4.2. Chọn định nghĩa local note trong dự án

Để phân biệt rõ `rev`, bài dùng ba phần:

```text
BaseNote(account, id, title, archived, serverRev)
Draft(account, id, draftTitle, localEditVersion)
PendingCommand(account, commandId, noteId, baseRev, payload, state)
```

BaseNote giữ snapshot server gần nhất đã được xác nhận.
Draft là overlay để UI hiển thị thay đổi offline.
PendingCommand ghi ý định phải gửi với ID ổn định.
Ở mốc 1, BaseNote A/N01 vẫn có serverRev 3, UI hiển thị draft “Tuần mới”.
Không tự tăng serverRev thành 4 khi mới commit local.

### 4.3. Những gì phải nằm trong cùng ranh giới commit

Khi người dùng báo lưu offline thành công:

- Draft đã ghi bền.
- R1 đã ghi bền với account A, note N01 và baseRev 3.
- ID lệnh và nội dung retry đã ổn định.
- UI chỉ báo thành công sau commit.

Không có trạng thái hợp lệ “draft đã báo lưu nhưng lệnh chỉ nằm trong một coroutine chưa chạy”.
Cũng không có trạng thái hợp lệ “R1 tồn tại nhưng draft mà nó gửi chưa được lưu”.
App restart phải đọc lại cùng một cặp draft/command.

## 5. Thiết kế bằng chứng theo checkpoint

### 5.1. Một checkpoint ghi gì?

| Trường | Mục đích |
|---|---|
| runId/branch/step | Không ghép nhầm các ca độc lập |
| platform/build/OS/device | Biết môi trường nào đã chạy |
| processId/processGeneration | Phân biệt recreation với process mới |
| sceneId/viewGeneration | Phát hiện kết quả tới màn hình cũ |
| activeAccount/sessionGeneration | Kiểm owner của UI và request |
| selectedKey/query | Kiểm đúng note và bộ lọc |
| local base/draft/queue | Kiểm độ bền và trạng thái command |
| server rev/receipt/write count | Kiểm idempotency và conflict |
| trigger/barrier | Biết gián đoạn xảy ra trước hay sau commit |
| evidence references | Screenshot, log, assertions và snapshot tương ứng |

Không cần log token hoặc mật khẩu để chứng minh session generation.
Generation là số/ID phục vụ kiểm race, không thay được xác thực hoặc authorization.

### 5.2. Event trace tối thiểu

```text
01 FIXTURE_VERIFIED
02 LOCAL_SAVE_REQUESTED account=A key=N01 command=R1 base=3
03 LOCAL_COMMIT_SUCCEEDED draftVersion=1 pending=1
04 INTERRUPTION_TRIGGERED kind=specified-by-run
05 PROCESS_STARTED generation=new
06 SESSION_CONFIRMED account=A
07 LOCAL_REHYDRATED key=A/N01 draft=present command=R1
08 ASSERTIONS_EVALUATED result=recorded-by-runner
```

Chuỗi trên chỉ minh họa thứ tự, không phải log đã chạy.
Gắn barrier vào sự kiện 03 để test harness biết lúc nào có thể gây gián đoạn.
Không dùng sleep 1 giây rồi đoán database đã commit.
Nếu barrier chưa tới, ca phải fail hoặc blocked theo lý do, không tiếp tục và coi kết quả là kiểm durability.

### 5.3. Evidence khác kỳ vọng

Oracle là điều phải đúng; actual là điều quan sát được.
Run chưa thực hiện giữ NOT_RUN dù tác giả tin code chắc chắn đúng.
Một lần mô phỏng reducer trên JVM không chứng minh iOS scene restoration hoạt động.
Một device video không chứng minh ledger máy chủ chỉ ghi một lần nếu không có assertion phù hợp.

## 6. Tạo race tìm kiếm có thứ tự xác định

### 6.1. T1 và T2

Ở account A trên fixture gốc:

```text
T1: query = kế  → expected [A/N01]
T2: query = họp → expected [A/N02, A/N03]
Completion order deliberately injected: T2, then T1
Final UI: query họp, rows [A/N02, A/N03]
```

Fake repository phải giữ response của T1 tại barrier.
Sau khi gửi T2, hoàn tất T2 và kiểm UI trước khi thả T1.
Nếu chỉ thêm delay ngẫu nhiên vào mạng, có thể hàng chục lần test không tạo đúng race cần kiểm.
Lưu request token và thứ tự phát/hoàn tất để chứng minh ca đã thực sự chạy ngược thứ tự.

### 6.2. Token phải nhận diện cả owner và đời màn hình

```kotlin
data class SearchTicket(
    val account: String,
    val sessionGeneration: Long,
    val screenGeneration: Long,
    val sequence: Long,
    val query: String
)

class SearchGate {
    private var current: SearchTicket? = null

    fun begin(ticket: SearchTicket) {
        current = ticket
    }

    fun accepts(ticket: SearchTicket): Boolean {
        return current == ticket
    }

    fun invalidate() {
        current = null
    }
}
```

Khung này giả định các thao tác gate được tuần tự hóa trên luồng/actor quản lý UI.
Token mới được đặt ngay khi intent tìm kiếm mới được chấp nhận, không chờ network bắt đầu sau debounce.
Nếu chỉ so chuỗi query, hai lần tìm `kế` ở hai phiên khác nhau có thể bị nhầm.
Nếu chỉ so sequence, một ViewModel mới bắt đầu lại sequence từ 1 cũng có thể nhận nhầm response cũ.

### 6.3. Đường nhận kết quả

```kotlin
suspend fun loadFor(ticket: SearchTicket) {
    val rows = repository.search(
        account = ticket.account,
        query = ticket.query
    )
    withContext(uiDispatcher) {
        if (gate.accepts(ticket)) {
            uiState.value = SearchUiState.Content(
                query = ticket.query,
                rows = rows
            )
        } else {
            evidence.recordIgnored(ticket)
        }
    }
}
```

`repository`, `uiDispatcher`, `gate`, `uiState` và evidence sink là dependency của presenter trong app thật.
Repository vẫn phải query theo account, không dựa riêng vào gate phía UI.
Cancel job cũ giúp giảm việc dư; guard kết quả bảo vệ state nếu thư viện callback không hủy kịp.
Không dùng một Boolean `isLoading` làm danh tính request.

### 6.4. Đóng màn hình trước khi T1 tới

Các bước cho SEARCH-CLOSE:

1. Gửi T1 ở màn search A, giữ response.
2. Đóng route search, tăng hoặc vô hiệu screen generation.
3. Mở màn khác với state ban đầu riêng.
4. Thả T1.
5. Kiểm không thay rows, selection, error hoặc loading của màn mới.
6. Kiểm observer/job của route cũ kết thúc theo ownership đã thiết kế.

Chỉ kiểm list không đổi là chưa đủ nếu callback cũ vẫn bật một dialog lỗi trên màn mới.
Oracle áp dụng cho mọi state có thể quan sát, kể cả snackbar và navigation effect.

### 6.5. Đổi sang B trước khi T1 tới

Các bước cho SEARCH-SWITCH:

1. A gửi T1 `kế`, response bị giữ.
2. Logout A và xác nhận B.
3. Xóa state riêng của A khỏi UI ngay khi phiên A mất hiệu lực.
4. B tìm `sổ`, nhận B/N01 “Sổ riêng” rev 8.
5. Thả T1 của A.
6. B vẫn chỉ có dữ liệu B; log ghi response A bị bỏ qua theo token cũ.

Không lấy ID N01 trong T1 rồi fetch lại bằng account hiện tại B.
Việc đó biến một phản hồi của A thành thao tác đọc một đối tượng khác có cùng mã.
Mọi request và route phải mang khóa account cùng id.

## 7. Liên kết sâu qua đăng nhập: một đích, một lần điều hướng

### 7.1. Đầu vào bắt buộc

```text
/notes/N01?q=k%E1%BA%BF
```

Giải mã query đúng một lần được `kế`.
Không tự bỏ query khi chuyển qua màn đăng nhập.
Path này là đầu vào điều hướng của test harness; cấu hình App Links/Universal Links của một domain thật là việc tích hợp riêng.
Test phải đi qua cùng parser và coordinator mà app dùng cho link thực tế.

### 7.2. State machine của pending destination

```mermaid
stateDiagram-v2
  [*] --> Public
  Public --> AwaitingLogin: valid link received
  AwaitingLogin --> AwaitingLogin: duplicate of same delivery flow
  AwaitingLogin --> CheckingAccess: login A confirmed
  AwaitingLogin --> Public: login cancelled
  CheckingAccess --> Detail: permission granted and target consumed
  CheckingAccess --> Public: denied or session invalidated
  Detail --> FilteredList: back, query kế retained
  Detail --> Public: logout
```

Pending destination không đồng nghĩa đã được cấp quyền.
N01 không thể mở chỉ vì URL có vẻ hợp lệ.
Sau khi login A, kiểm quyền đọc A/N01 trước khi hiển thị private content.
Nếu login bị hủy, giữ public screen và bỏ flow chờ đó.

### 7.3. Mô hình đích chờ

```kotlin
data class PendingDestination(
    val flowId: String,
    val targetId: String,
    val listQuery: String,
    val originSessionGeneration: Long,
    val ownerScene: String,
    val phase: DestinationPhase
)

enum class DestinationPhase {
    AWAITING_LOGIN,
    CHECKING_ACCESS,
    NAVIGATION_COMMITTED
}
```

Chưa login thì target chưa có owner được xác nhận.
Coordinator gắn account A sau login hợp lệ và kiểm access.
`flowId` đại diện một luồng giao link đang xử lý; nó không phải blacklist vĩnh viễn cho N01.
Một lần người dùng chủ động mở lại link sau đó là một intent mới được xử lý bình thường.

### 7.4. Chống điều hướng hai lần

Giao link giống nhau hai lần trước khi login xong.
Coordinator hợp nhất chúng vào cùng flow đang chờ, không tạo hai màn login và hai push detail.
Khi access được duyệt, cập nhật trạng thái tiêu thụ cùng việc chuyển route trong một lượt xử lý tuần tự.
Nếu route top đã là A/N01 của cùng flow, không append thêm một bản sao.
Không dựa vào delay 300 ms để chặn double navigation.

Evidence cần có:

```text
incoming delivery count = 2
canonical pending flow count = 1
login flow count = 1
access decision for A/N01 = allowed
committed detail navigation count for flow = 1
back destination query = kế
```

Số lần access check hoặc số request có thể khác theo implementation.
Oracle cốt lõi là không mở detail hai lần và không bỏ kiểm quyền.
Không dùng số “một” của navigation để suy chỉ có một network attempt.

### 7.5. Đổi tài khoản trong lúc còn đích chờ

Nếu flow của phiên A chưa xong mà người dùng chuyển account, xóa đích chờ của phiên cũ.
Không để login B tiếp tục mở B/N01 chỉ vì pending chỉ lưu chuỗi N01.
Response access-check của A tới muộn cũng phải bị guard theo generation.
Giữ public hoặc root phù hợp với B, không phát navigation effect từ flow A.
Đây là ca riêng với ca thành công mở A/N01.

### 7.6. Back phải giữ bộ lọc

Sau khi mở A/N01 từ link, back về list của A với query `kế`.
Query là một phần route context của flow, không phải global search setting của mọi cửa sổ.
Trên fixture gốc, list đó có A/N01 và không có A/N04.
Chụp query field và danh sách khóa sau back, không chỉ chụp thanh tiêu đề “Ghi chú”.

## 8. Android: khôi phục UI nhỏ sau gián đoạn

### 8.1. Vai trò của ViewModel và SavedStateHandle

ViewModel hỗ trợ giữ state qua configuration change.
SavedStateHandle dùng cho phần state nhỏ cần khôi phục trong trường hợp hệ thống tái tạo phù hợp; nó không thay local persistence.
Saved state gắn với task stack và không phải cam kết phục hồi sau mọi kiểu force-stop hoặc người dùng bỏ task. [Android — Saved State module for ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate).

Trong dự án này chỉ lưu hint như account, note ID, query và route version.
Sau khi session được xác nhận mới tra lại dữ liệu bằng khóa đầy đủ.
Không serialize toàn bộ BaseNote, Draft hoặc token vào SavedStateHandle.

### 8.2. Khung state nhỏ

```kotlin
class NotesViewModel(
    private val saved: SavedStateHandle,
    private val sessions: SessionRepository,
    private val notes: NotesRepository
) : ViewModel() {
    val query = saved.getStateFlow("notes.query", "")

    fun setQuery(value: String) {
        saved["notes.query"] = value
    }

    fun rememberSelection(key: NoteKey) {
        saved["notes.accountHint"] = key.account
        saved["notes.selectedId"] = key.id
        saved["notes.routeVersion"] = 1
    }

    fun clearPrivateHint() {
        saved.remove<String>("notes.accountHint")
        saved.remove<String>("notes.selectedId")
    }
}
```

Đây là mảnh state adapter, chưa có toàn bộ luồng session, restore hay search.
Trong production, SavedStateHandle phải được tạo qua factory/integration gắn với owner thật.
Tự tạo `SavedStateHandle()` trong test đơn vị không chứng minh hệ thống đã lưu và phục hồi state của Activity. [Android — SavedStateHandle API](https://developer.android.com/reference/androidx/lifecycle/SavedStateHandle).

### 8.3. Thứ tự restore an toàn

```text
Read route hint
  → establish current session
    → compare hint owner with confirmed account
      → authorize/read current NoteKey
        → render current base + current draft
```

Nếu hint A/N01 nhưng phiên hiện tại là B, loại hint riêng của A.
Không giữ nguyên selectedId rồi ghép nó với B.
Nếu note bị archived hoặc mất quyền, xử lý state hợp lệ thay vì render object cũ từ saved UI state.
Phiên giao diện khôi phục được không làm snapshot nghiệp vụ trong bộ nhớ trở thành nguồn đúng nhất.

### 8.4. Lifecycle collection

Compose có thể thu StateFlow bằng `collectAsStateWithLifecycle` theo integration đang pin.
Với consumer kiểu Activity/Fragment, repeatOnLifecycle tạo collection theo trạng thái owner; đăng ký từ điểm khởi tạo phù hợp để tránh nhiều vòng collection trùng. [Android — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow), [Android — repeatOnLifecycle](https://developer.android.com/reference/androidx/lifecycle/RepeatOnLifecycleKt).

Counter evidence cần phân biệt:

- `subscriptions_started`: tổng số lượt từng được tạo.
- `subscriptions_active`: số đang hoạt động tại checkpoint.
- `subscriptions_completed`: số đã kết thúc.

Sau ba lần ra nền rồi trở lại, started có thể là 4 theo policy hợp lệ.
Điều phải tránh là active tăng thành 4 cho cùng một consumer UI.
Không đặt oracle “started luôn bằng 1” nếu thiết kế chủ ý restart collection.

## 9. iOS: state theo scene và tác vụ theo view

### 9.1. SceneStorage giữ hint theo scene

SceneStorage dành cho state nhỏ do hệ thống quản lý và phân biệt theo scene.
Không có cam kết mỗi thay đổi được ghi ngay xuống storage; model nghiệp vụ cần persistence riêng. [Apple — SceneStorage](https://developer.apple.com/documentation/swiftui/scenestorage).

```swift
struct NotesScene: View {
    @SceneStorage("notes.route.v1")
    private var routeHint: String = ""

    @SceneStorage("notes.query.v1")
    private var query: String = ""

    var body: some View {
        NotesRoot(
            routeHint: routeHint,
            query: $query
        )
    }
}
```

`routeHint` là encoding nhỏ có version, account hint và selected ID; không chứa note body hoặc credential.
Decoder phải xử lý dữ liệu không hiểu được bằng fallback an toàn.
Dữ liệu scene không thay thế việc xác minh account và tra lại SwiftData sau khi mở.
State riêng của một scene không được đưa vào singleton selection dùng chung cho mọi cửa sổ.

### 9.2. Hai scene độc lập

Tạo scene S1 ở A/N02 với query `họp`, S2 ở A/N01 với query `kế`.
Background/restore từng scene rồi kiểm:

| Scene | Selected key | Query | Rows khi về list |
|---|---|---|---|
| S1 | A/N02 | họp | A/N02, A/N03 |
| S2 | A/N01 | kế | A/N01 |

Cả hai có thể cùng đọc một persistent store.
Điều độc lập là route, selection và filter; cập nhật dữ liệu nghiệp vụ có thể được quan sát ở cả hai theo contract.
Nếu môi trường test không hỗ trợ multiwindow, ghi BLOCKED cho ca scene tương ứng, không suy từ một cửa sổ.

### 9.3. Task identity và guard kết quả

```swift
struct SearchRequestKey: Equatable {
    let account: String
    let sessionGeneration: Int64
    let screenGeneration: Int64
    let sequence: Int64
    let query: String
}

struct SearchPane: View {
    let requestKey: SearchRequestKey
    let model: SearchPresenter

    var body: some View {
        SearchRows(model: model)
            .task(id: requestKey) {
                await model.load(requestKey)
            }
    }
}
```

Presenter cần isolation phù hợp, kiểm cancellation và đối chiếu request key trước khi đổi state.
SwiftUI có cơ chế hủy/khởi động lại task khi identity hoặc id thay đổi; cancellation vẫn cần được phối hợp với API đang gọi. [Apple — View task with id](https://developer.apple.com/documentation/swiftui/view/task%28id%3Aname%3Apriority%3Afile%3Aline%3A_%3A%29).

Không bắt CancellationError rồi biến nó thành dialog lỗi mạng trên màn mới.
Không để callback từ API cũ vượt guard chỉ vì view model vẫn còn sống.
Dùng cùng T2→T1 barrier của Android để kiểm kết quả, không chỉ kiểm Task handle đã nhận cancel.

### 9.4. UI restoration và app relaunch là hai ca

Khi OS phục hồi một scene, kiểm path/query hint và re-fetch sau session confirmation.
Khi người dùng đóng app rồi mở ở list, yêu cầu chính là draft và queue vẫn tồn tại trong SwiftData.
Không bắt buộc SceneStorage phục hồi mọi scene đã bị người dùng hủy.
Phân biệt hai oracle giúp tránh viết một test bất khả thi hoặc bỏ sót durability vì chỉ thấy route cũ.

## 10. Lưu draft và command bền vững trước khi đóng app

### 10.1. Ranh giới lưu local

Hành vi mốc 1 của SYNC là:

```text
Account: A
Key: A/N01
Confirmed base: title Kế hoạch tuần, serverRev 3
Draft: Tuần mới
Command: R1, baseRev 3, payload title Tuần mới
Network: offline
Expected after relaunch: same draft + exactly one pending R1
```

Tạo command ID một lần khi chấp nhận ý định chỉnh sửa.
Đóng/mở app, retry hoặc khởi tạo lại worker không tạo command ID mới.
Không dùng timestamp của mỗi request làm ID của ý định nghiệp vụ.
R1 gắn với account A bất kể account nào đăng nhập sau đó.

### 10.2. Room adapter

Khung dưới mô tả một transaction của adapter, không phải toàn bộ database implementation:

```kotlin
suspend fun saveOfflineEdit(
    key: NoteKey,
    title: String,
    commandId: String
) {
    database.withTransaction {
        val base = baseDao.requireByKey(key.account, key.id)
        val editVersion = draftDao.nextEditVersion(key)
        draftDao.upsert(
            DraftRecord(key, title, editVersion)
        )
        commandDao.insertIfSameIdentityOrFail(
            PendingCommandRecord(
                owner = key.account,
                commandId = commandId,
                noteId = key.id,
                baseRev = base.serverRev,
                title = title,
                coveredDraftVersion = editVersion,
                state = "PENDING"
            )
        )
    }
}
```

Các DAO/helper là hợp đồng do dự án triển khai và kiểm bằng disk-backed tests.
Nếu cùng ID đã tồn tại với nội dung khác, không silently overwrite command cũ.
UI nhận success sau khi transaction hoàn tất; nếu lỗi, không phát thông báo đã lưu.
Dùng phiên bản Room đã pin và API transaction tương ứng của phiên bản đó.

Room hỗ trợ truy vấn một lần bất đồng bộ và query quan sát bằng Flow; chọn loại phù hợp với hành vi cần kiểm. [Android — Write asynchronous DAO queries](https://developer.android.com/training/data-storage/room/async-queries).
Một Flow emit bản nháp mới không thay thế assertion đọc lại disk store sau process mới.

### 10.3. SwiftData adapter

Ở iOS, giữ base, draft và pending command trong cùng persistent container được thiết kế cho transaction nghiệp vụ.
Dùng context có isolation phù hợp; không truyền model object tùy tiện giữa actor.
Trước khi báo lưu, ghi các thay đổi cần thiết và gọi save/transaction theo adapter đã kiểm.

```swift
func persistOfflineEdit(_ edit: OfflineEdit) throws {
    let context = makeIsolatedWriteContext()
    do {
        let base = try findBase(edit.key, in: context)
        let draft = makeDraft(edit, base: base)
        let command = makePendingCommand(
            edit,
            baseRevision: base.serverRevision,
            coveredDraftVersion: draft.localEditVersion
        )
        context.insert(draft)
        context.insert(command)
        try context.save()
    } catch {
        context.rollback()
        throw error
    }
}
```

Đây là khung cho một context ghi chuyên biệt, chưa có lookup/upsert/unique policy đầy đủ.
Việc dùng context riêng tránh vô tình đưa thay đổi UI chưa liên quan vào cùng lần save.
ModelContext theo dõi thay đổi trong bộ nhớ và ghi bền qua save; không dùng autosave như một barrier thời gian xác định của ca durability. [Apple — ModelContext](https://developer.apple.com/documentation/swiftdata/modelcontext), [Apple — autosaveEnabled](https://developer.apple.com/documentation/swiftdata/modelcontext/autosaveenabled).

Nếu save thất bại, draft và command phải trở về trạng thái được adapter định nghĩa, không để UI báo thành công nửa chừng.
Kiểm atomicity bằng fault injection và mở lại store mới, không chỉ quan sát object đang còn trong context cũ.

### 10.4. Bằng chứng cho mốc 1

Thu checkpoint ngay sau LOCAL_COMMIT_SUCCEEDED rồi đóng ứng dụng theo trigger đã đăng ký.
Khởi động lại khi vẫn offline, xác nhận A rồi mở list hoặc detail.
Cả hai điểm vào đều phải đọc được draft; không phụ thuộc việc detail cũ có được restore không.

| Lớp | Trước đóng | Sau mở lại offline |
|---|---|---|
| Base A/N01 | rev 3 | rev 3 |
| Draft A/N01 | “Tuần mới”, version local đã ghi | Cùng nội dung/version |
| Queue A | Đúng R1, base 3, state PENDING | Đúng một R1 như cũ |
| Server A/N01 | rev 3 | rev 3 |
| UI A/N01 | “Tuần mới”, pending/offline rõ | “Tuần mới”, pending/offline rõ |
| B/N01 | “Sổ riêng”, rev 8 | Giữ nguyên |

Nếu relaunch tạo R1 mới với ID khác, count bằng 1 chưa đủ: so ID và payload đã freeze.
Nếu draft còn nhưng queue mất, ca fail dù screenshot cho thấy title đúng.
Nếu queue còn nhưng draft chỉ xuất hiện khi vào detail cũ, kiểm route-independent rehydration.

## 11. Fake server: ghi một lần, trả lại cùng kết quả

### 11.1. Command envelope

```json
{
  "account": "A",
  "commandId": "R1",
  "noteId": "N01",
  "baseRev": 3,
  "title": "Tuần mới"
}
```

Credential của request phải xác nhận quyền thao tác account A.
Trường account trong JSON không tự tạo authorization.
Fingerprint nội dung command gồm owner, noteId, baseRev và dữ liệu chỉnh sửa theo serialization xác định.
Không đưa attempt timestamp hoặc retry count vào phần nội dung dùng để kiểm cùng ý định.

### 11.2. Receipt ledger

```text
Receipt key: (account, commandId)
Receipt fields:
  canonical command fingerprint
  result kind
  resulting revision, if applied
  server snapshot needed by the contract
  logical write identity
```

Một receipt A/R1 không được trả cho B/R1.
Một command ID có thể trùng chuỗi ở account khác nhưng vẫn là khóa ledger khác.
Không dùng noteId làm khóa idempotency: N01 có thể có nhiều chỉnh sửa hợp lệ theo thời gian.

### 11.3. Thứ tự xử lý bắt buộc

```text
authenticate and authorize request owner
begin atomic command-processing transaction
  find receipt by (account, commandId)
  if receipt exists:
    if canonical command differs:
      reject KEY_REUSED_WITH_DIFFERENT_CONTENT
    otherwise:
      return recorded result, without applying again
  load current note by (account, noteId)
  if current revision differs from baseRev:
    return/record conflict according to fake-server contract
  otherwise:
    update title and increment revision once
    record command result in receipt ledger
commit transaction
send response, unless lost-ACK fault is armed
```

Điểm quan trọng là tra receipt đã ghi **trước khi** so baseRev cho một lần retry.
Authorization vẫn đi trước việc tiết lộ receipt.
Update note và ghi receipt phải atomic; nếu hai request cùng R1 tới đồng thời, unique key/serialization phải ngăn hai lần apply.
Một kiểm tra “chưa thấy R1” ngoài transaction rồi ghi sau không đủ chống race.

### 11.4. Vì sao check revision trước receipt sẽ sai

R1 lần đầu dựa trên rev 3 và được áp thành rev 4.
ACK mất nên client vẫn giữ R1 với baseRev 3.
Nếu retry so 3 với current 4 trước, server sẽ báo conflict giả cho một command đã thành công.
Receipt cho phép nhận ra chính kết quả cũ và trả rev 4 mà không ghi lần hai.
Không sửa baseRev trong R1 thành 4 để lách vấn đề; làm vậy đã thay nội dung command.

### 11.5. Cố ý dùng lại ID sai nội dung

Tạo một negative test riêng:

```text
First accepted command: A/R1, N01, base 3, title Tuần mới
Second attempt:        A/R1, N01, base 3, title Nội dung khác
Expected:
  key reuse rejected
  A/N01 remains Tuần mới at rev 4
  logical write count for A/R1 remains 1
```

“Nội dung khác” là dữ liệu bổ sung chỉ của negative test này.
Không đưa nó vào chuỗi SYNC bắt buộc.
Nếu app muốn một chỉnh sửa mới, nó phải tạo ý định mới với command ID mới và base revision đúng.

## 12. Mốc 2: mất ACK, restart và gửi lại chính R1

### 12.1. Đặt fault đúng chỗ

Barrier lost ACK nằm sau server commit note + receipt, trước khi client nhận kết quả.
Nếu tắt mạng trước server commit, đó là lỗi gửi chưa thành công, không phải lost ACK của mốc 2.
Fake server phải ghi rõ `APPLIED_BUT_RESPONSE_DROPPED` cùng A/R1.

```text
Client local state before first send:
  Base A/N01 rev 3
  Draft Tuần mới
  R1 PENDING, baseRev 3
Server after first apply:
  A/N01 Tuần mới, rev 4
  Receipt A/R1 -> accepted rev 4
  Logical writes for A/R1 = 1
Client before restart:
  No acknowledgement recorded
  R1 still pending or awaiting retry
```

Restart client rồi đọc R1 từ disk.
So fingerprint/fields của retry với lần gửi đầu; chúng phải giống nhau theo command contract.
Một attempt mới có request ID mới là bình thường, nhưng command ID vẫn là R1.

### 12.2. Kết quả mong đợi sau retry

| Đại lượng | Sau gửi đầu mất ACK | Sau gửi lại và nhận ACK |
|---|---|---|
| Attempts cho A/R1 | 1 | 2 trong ca được điều khiển này |
| Logical writes A/R1 | 1 | 1 |
| Server A/N01 rev | 4 | 4 |
| Client confirmed rev | 3 | 4 |
| Queue chứa R1 | Có | Không |
| Draft được R1 bao phủ | Có | Đã reconcile theo policy |

Số request có thể cao hơn nếu harness tạo retry ngoài kế hoạch; khi đó ghi lại thay vì che đi.
Oracle “một lần ghi” vẫn dựa vào logical write count, không dựa vào số HTTP requests.
Không tăng server lên rev 5 ở mốc 2.
Rev 5 chỉ xuất hiện ở mốc 3 do thiết bị khác.

### 12.3. Reconcile ACK trong local transaction

Khi nhận ACK hợp lệ:

1. Xác minh account, commandId và nội dung đang được xác nhận.
2. Cập nhật base snapshot phù hợp mà không hạ một server revision mới hơn đã biết.
3. Xóa/đánh hoàn tất đúng R1 khỏi queue theo policy lưu lịch sử.
4. Chỉ bỏ draft version được R1 bao phủ nếu chưa có edit mới hơn.
5. Commit cùng nhau, rồi cập nhật UI.

Trong fixture tuần tự bắt buộc, chưa có edit mới giữa R1 và ACK nên UI trở về base “Tuần mới” rev 4.
Ở app thật, ACK cũ không được xóa một draft mới mà người dùng vừa viết trong lúc chờ.
Bổ sung ca đó thành test riêng nếu implementation hỗ trợ chỉnh sửa liên tiếp.

### 12.4. Gây gián đoạn quanh ACK local

Hai fault point bổ sung giúp tìm khoảng hở:

- Server đã trả ACK nhưng client chưa bắt đầu transaction reconcile.
- Client đang reconcile nhưng chưa commit.

Sau restart, local state phải là trạng thái trước commit hoặc sau commit hợp lệ.
Nếu R1 còn, gửi lại vẫn an toàn nhờ receipt.
Nếu R1 đã được bỏ, base/draft phải đã được reconcile tương ứng.
Không chấp nhận trạng thái queue rỗng nhưng client vẫn chỉ có base rev 3 và mất draft.

## 13. Mốc 3: xung đột không được biến thành ghi đè tự động

### 13.1. Dữ kiện nối tiếp mốc 2

A/N01 hiện được xác nhận ở rev 4 với title “Tuần mới”.
A sửa offline thành **“Bản nháp A”**, tạo R2 dựa trên rev 4.
Thiết bị khác đã lưu **“Bản nhóm”** ở server rev 5.
R2 không được tự đổi baseRev thành 5 khi retry.

```text
Local:
  base rev 4, title Tuần mới
  draft Bản nháp A
  R2 baseRev 4, owner A
Server:
  title Bản nhóm, rev 5
Expected:
  conflict detected
  draft and server version both preserved
  no server revision 6 yet
```

Không dùng last-write-wins chỉ dựa vào đồng hồ thiết bị để làm test “xong”.
Đề bài yêu cầu giữ hai phiên bản cho người dùng lựa chọn.

### 13.2. State conflict có đủ thông tin

```kotlin
data class ConflictSnapshot(
    val key: NoteKey,
    val commandId: String,
    val attemptedBaseRev: Long,
    val localDraftTitle: String,
    val remoteTitle: String,
    val remoteRev: Long
)
```

State này gắn A/N01 và R2, không chỉ một chuỗi thông báo chung.
Queue giữ R2 ở trạng thái không tự retry áp dụng như command mới, ví dụ CONFLICT.
UI có thể cho xem hai bản và chọn sau; việc chọn tạo command tiếp theo cần policy rõ.
Trước lựa chọn đó, server vẫn rev 5, không có một lần ghi rev 6.

### 13.3. Bằng chứng phải giữ cả hai phía

Screenshot conflict cho thấy “Bản nháp A” và “Bản nhóm”.
Local snapshot cho thấy draft còn nguyên và R2 có base 4.
Server snapshot cho thấy title “Bản nhóm”, rev 5.
Logical write counter cho R2 bằng 0 vì R2 chưa được áp thành chỉnh sửa.
Một conflict receipt, nếu fake server lưu kết quả conflict, không phải một logical note write.

### 13.4. Giải quyết sau này không thuộc bước tự động

Nếu người dùng chọn gửi lại một nội dung trên base mới, cần ý định mới với ID mới và baseRev được xác nhận tại lúc giải quyết.
Không tái sử dụng R2 với payload khác.
Nếu server lại thay đổi trước khi command mới tới, có thể phát sinh conflict mới.
Dự án chỉ yêu cầu chứng minh trước lựa chọn chưa có rev 6 và hai bản vẫn giải quyết được.

## 14. Mốc 4: B không nhận phản hồi trễ của A

### 14.1. Gây gián đoạn trước khi R2 hoàn tất ở client

Giữ response của R2, chuyển sang B rồi mới thả response A.
R2 đã được lưu dưới owner A trước khi chuyển phiên.
Ngay khi A mất hiệu lực, ngừng consumer/UI riêng của A và xóa private state khỏi màn B.
Không chuyển ownership của R2 sang B để tiện tiếp tục queue.

### 14.2. Policy được chọn cho bài

Đường UI chỉ nhận envelope khớp active account và session generation.
Response của A sau khi B đã xác nhận bị bỏ qua đối với UI hiện tại.
R2 vẫn được giữ trong storage của A; khi A đăng nhập lại, adapter đọc queue và reconcile bằng quyền A.
Nếu response conflict cũ đã bị bỏ hoàn toàn, gửi lại cùng R2 bằng phiên A có thể nhận lại conflict theo fake-server contract.

Một implementation khác có thể ghi kết quả vào storage A bằng một owner-scoped background adapter đã xác minh.
Khi đó phải có evidence riêng cho authorization, transaction scope và việc không cập nhật UI B.
Không dùng đường cập nhật UI chung để ngầm ghi vào “account hiện tại”.

### 14.3. Oracle tại B và khi trở lại A

| Checkpoint | Kỳ vọng |
|---|---|
| B vừa xác nhận | Chỉ B/N01 “Sổ riêng”, rev 8 |
| Response A/R2 đến | UI B, query và selection không đổi bởi A |
| Queue trong phiên B | Không gửi R2 bằng credential B |
| Storage A | Draft “Bản nháp A” và R2 vẫn thuộc A |
| Đăng nhập lại A | Rehydrate/reconcile được conflict với server rev 5 |
| Trước lựa chọn của A | Không có server rev 6 |

Evidence cần cả request authorization owner và command owner ở dạng nhãn giả lập.
Không ghi raw credential vào log.
Nếu chỉ hủy request mà không guard response, ca phải thả callback sau cancel để kiểm đường nhận kết quả thật.

## 15. Ma trận gián đoạn: cùng oracle, trigger đúng nền tảng

### 15.1. Không gọi mọi trigger là process death

| Loại gián đoạn | Điều thường thay đổi | Điều chưa được chứng minh |
|---|---|---|
| Đổi bố cục/configuration | UI owner hoặc layout có thể tái tạo | Disk durability qua process mới |
| Chuyển nền rồi trở lại | Lifecycle, collection và thời điểm cập nhật | OS đã kết thúc process |
| System restoration | UI hint được phục hồi trong điều kiện hỗ trợ | Mọi task bị người dùng bỏ đều được restore |
| Người dùng đóng rồi mở app | Process/scene có thể được tạo mới | Cùng semantics với system restoration |
| Worker bị dừng | Execution attempt kết thúc | Command đã thất bại ở server |
| ACK bị mất | Client chưa biết kết quả | Server chưa áp command |

Ghi PID/process generation trước và sau để biết process thật có thay đổi không.
Một option developer làm recreate Activity không tự thay thế ca process death.
Trên iOS, kết thúc app từ debugger cũng không chứng minh chính OS đã tạo một sự kiện memory-pressure termination.
Nhãn trigger phải nói đúng cách test đã thực hiện.

### 15.2. Matrix bắt buộc

| Tình huống | Android implementation/evidence | iOS implementation/evidence | Oracle chung |
|---|---|---|---|
| Đổi bố cục | Compose/ViewModel/StateFlow, lifecycle log | SwiftUI, view/task identity log | Đúng khóa, không tích lũy subscription |
| Nền→foreground | Collection theo owner, count active | Task theo view/scene, cancellation/guard | State hiện tại đúng, không callback cũ |
| Phục hồi UI do hệ thống | SavedStateHandle hint | SceneStorage hint riêng scene | Xác nhận phiên rồi tra lại dữ liệu |
| Hai cửa sổ/scene | Scope từng owner được hỗ trợ | Hai scene ID, hai path/query riêng | Không lấy nhầm lựa chọn |
| Đóng app rồi mở list | Room đọc draft và queue từ disk | SwiftData đọc draft và queue từ disk | Draft/R1 còn nguyên |
| Tác vụ nền bị hoãn | WorkManager state và queue snapshot | BGTaskScheduler request và queue snapshot | Chưa chạy không bị coi đã ACK |
| Tác vụ đang chạy bị dừng | Cooperative stop, checkpoint | Expiration/cancel, checkpoint | Chạy lại command chưa xác nhận an toàn |

Không bắt lifecycle callback Android và iOS xuất hiện cùng tên hoặc cùng số lần.
So kết quả nghiệp vụ tại checkpoint đã định và giải thích chuỗi callback thật của mỗi nền tảng.
Nếu trigger chỉ được mô phỏng trong test unit, không ghi cột device là PASS.

### 15.3. Ghi phiên bản môi trường

```text
Platform:
Device model / emulator or simulator:
OS version and build:
App version/build and source revision:
Storage schema version:
AndroidX/Room/WorkManager or Xcode/Swift/SwiftData versions:
Interruption method:
Debugger attached: yes/no
Process identity before/after:
Scene/window identities:
Fixture revision:
Fake-server fault script revision:
```

Không ghi “Android mới nhất” hoặc “iOS mới nhất” trong evidence cần chạy lại.
OS và library semantics có thể thay đổi; pin phiên bản rồi ghi đúng phiên bản đã dùng.
Emulator/simulator có giá trị cho tái lập logic, nhưng cần cột riêng cho thiết bị thật và các giới hạn của nó.

### 15.4. Quy trình cho một ô matrix

1. Reset đúng nhánh, xác nhận snapshot đầu.
2. Arm fault/barrier cần thiết.
3. Chạy tới checkpoint và kiểm precondition.
4. Tạo gián đoạn bằng đúng method đã ghi.
5. Thu lifecycle/process evidence.
6. Cho cơ hội chạy lại theo test plan.
7. Đọc UI, disk, queue và server tại checkpoint cuối.
8. So oracle và ghi actual riêng cho Android/iOS.
9. Giữ lịch sử FAIL nếu chạy lại sau fix bằng run ID mới.

Một ô matrix không đạt precondition là INVALID hoặc BLOCKED theo lý do.
Không coi “không thấy lỗi” là PASS nếu T1 thực tế đã hoàn tất trước lúc đổi tài khoản.

## 16. Nâng cấp riêng từ app v1 lên app v2

### 16.1. Đầu vào bắt buộc của UPGRADE

Tại app v1, lưu năm dòng gốc cùng draft “Tuần mới” và R1 ở mốc 1.
Mạng vẫn offline; server chưa áp R1.
App v2 chỉ bổ sung `last_synced_at` có thể để trống vào model note theo bài tập.
Không thêm các schema version khác hoặc thay policy ownership trong ca này.

```text
Before upgrade:
  Base keys = 5
  Drafts = 1, owner A, note N01, title Tuần mới
  Pending = 1, command A/R1, baseRev 3
  Server A/N01 rev = 3
After upgrade, before network:
  Same 5 keys
  Same draft
  Same R1 identity and payload
  last_synced_at = null for all old rows
```

Không backfill thời điểm nâng cấp vào `last_synced_at`.
Một dòng đã tồn tại local không có nghĩa nó vừa được đồng bộ.
Không dùng default thời gian hiện tại chỉ để tránh null trong UI.

### 16.2. Android migration tối thiểu

SQL minh họa cho bảng `notes` của adapter:

```sql
ALTER TABLE notes
ADD COLUMN last_synced_at INTEGER;
```

Column nullable và không có default timestamp cho rows cũ.
Room entity/schema export và migration implementation phải khớp phiên bản thư viện đang dùng.
Kiểm từ database v1 trên disk; tạo trực tiếp schema v2 không phải upgrade test. [Android — Migrate your Room database](https://developer.android.com/training/data-storage/room/migrating-db-versions).

Evidence gồm source fixture v1, schema trước/sau, năm khóa, draft, queue và null values.
Không dùng destructive fallback để xóa store rồi seed lại năm dòng; cách đó che việc làm mất draft/R1.
Không thay đổi R1 dựa trên schema version mới vì nội dung nghiệp vụ của command vẫn như cũ.

### 16.3. iOS migration và preservation

Giữ model v1 và model v2 trong kế hoạch versioning của SwiftData phù hợp deployment target.
Thêm property optional tương ứng, cấu hình migration plan và mở store cũ bằng container mới.
Khả năng migration cần được chứng minh với store fixture thật, không suy từ việc app v2 build được. [Apple — SchemaMigrationPlan](https://developer.apple.com/documentation/swiftdata/schemamigrationplan).

Kiểm local model sau upgrade trước khi bật mạng.
Nếu UI chỉ hiển thị năm notes nhưng draft entity hoặc queue entity bị mất, ca fail.
Không để autosave hoặc seed bootstrap của bản v2 tạo lại một R1 mới, làm count có vẻ đúng nhưng identity đã đổi.

### 16.4. Sau nâng cấp: làm lại mốc 2

Bật mạng, áp R1, bỏ ACK, restart rồi gửi lại chính R1.
Server lên rev 4 đúng một lần; nhận ACK thì client bỏ R1 khỏi queue theo transaction reconcile.
Việc cập nhật `last_synced_at` sau xác nhận có thể theo clock policy của adapter; không dùng nó làm điều kiện idempotency.
Oracle cốt lõi là trước sync các dòng cũ đều null và upgrade không phá lost-ACK recovery.
Không suy chỉ column mới đúng là toàn bộ offline workflow đúng.

## 17. Nền bị hoãn hoặc dừng: queue mới là nguồn công việc

### 17.1. Tách scheduled work và pending command

Work request là cơ hội thực thi do hệ thống quản lý.
Pending command là ý định nghiệp vụ đã lưu.
Một work request bị dừng hoặc hết thời gian không được làm command biến mất.
Một command đã ACK cũng không cần gửi lại chỉ vì scheduler tạo attempt mới.

```text
Durable pending queue
      ↓ eligible owner and conditions
Platform scheduler grants execution
      ↓
Read current queue, send stable commands
      ↓
Reconcile confirmed outcomes in local transaction
      ↓
Keep unresolved commands for a later opportunity
```

Không coi queue trong RAM của worker là nguồn duy nhất.
Sau process mới, worker đọc lại local store và xác minh owner trước từng đợt gửi.

### 17.2. Android WorkManager

WorkManager hỗ trợ unique work và dừng công việc theo cancellation/constraints; worker cần hợp tác dừng và giải phóng tài nguyên. [Android — Managing work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work).
Unique work giúp quản lý lịch, không thay ledger idempotency ở server.
Một worker success chỉ có nghĩa attempt hoàn tất theo implementation, không tự chứng minh mọi command đã ACK.

Khi account A không còn quyền gửi:

- Không lấy credential B để gửi command A.
- Giữ command A trong owner scope của nó.
- Hủy/dừng attempt A theo policy phiên.
- Khi A được xác nhận lại, tạo cơ hội xử lý và đọc queue hiện tại.

Ghi scheduler state, attempt ID và queue count tại checkpoint.
Đừng chỉ nhìn một dòng log “worker completed”.

### 17.3. iOS BGTaskScheduler

Đăng ký và lập lịch loại task phù hợp, với handler kết thúc và expiration/cancellation đúng SDK đang pin.
`earliestBeginDate` của request trì hoãn không hứa hệ thống sẽ bắt đầu đúng ngày giờ đó. [Apple — BGTaskRequest earliestBeginDate](https://developer.apple.com/documentation/backgroundtasks/bgtaskrequest/earliestbegindate).
Do đó không đặt oracle “OS bắt buộc đánh thức app trong 60 giây”.

Có thể dùng cơ chế hỗ trợ phát triển để kích hoạt/giới hạn task khi kiểm handler trên thiết bị.
Ghi rõ đây là simulated launch/expiration; nó không chứng minh lịch scheduler ngoài thực tế.
Các cơ chế riêng cho phát triển không được mang vào app phân phối. [Apple — Starting and Terminating Tasks During Development](https://developer.apple.com/documentation/backgroundtasks/starting-and-terminating-tasks-during-development).

### 17.4. Cách đánh giá khi task chưa được chạy

Nếu scheduler chưa cấp cơ hội, ghi DEFERRED/NOT_EXECUTED với queue vẫn còn.
Không coi command pending là fail dữ liệu chỉ vì thời gian chờ vượt dự đoán của tester.
Đồng thời không ghi PASS cho khả năng resume nếu chưa tạo cơ hội chạy lại.
Tách hai nhận định: “queue sống qua defer” và “handler resume xử lý đúng”.

## 18. Dừng giữa hai lệnh độc lập R1 và R3

### 18.1. Đầu vào BATCH

Reset về năm dòng gốc, không dùng conflict branch.
Enqueue:

```text
A/R1: N01, baseRev 3, title Tuần mới
A/R3: N02, baseRev 1, title Họp chiều
```

Hai lệnh sửa hai note độc lập.
Dừng tác vụ sau khi server áp R1 nhưng client chưa ghi xác nhận.
R3 chưa được áp ở checkpoint dừng theo fault script của ca này.

### 18.2. Checkpoint giữa chừng

| Thành phần | Trạng thái mong đợi |
|---|---|
| Server A/N01 | “Tuần mới”, rev 4 |
| Server A/N02 | “Họp nhóm”, rev 1 |
| Receipt A/R1 | Accepted rev 4 |
| Logical writes A/R1 | 1 |
| Logical writes A/R3 | 0 |
| Client queue | R1 chưa ACK local và R3 còn chưa xử lý |
| Drafts | Đủ dữ liệu để khôi phục hai ý định |

Nếu R3 đã chạy song song trước barrier, implementation phải dùng fault plan khác để tạo đúng precondition hoặc ghi ca hiện tại INVALID.
Không đổi lời mô tả sau khi thấy trace không khớp.

### 18.3. Khi có cơ hội chạy lại

Worker đọc queue từ disk.
R1 được gửi lại cùng nội dung, nhận receipt rev 4, không apply lần hai.
R3 được gửi bằng owner A trên base 1 và được áp thành rev 2.
Sau khi mọi ACK đã reconcile, queue của ca BATCH rỗng.

```text
Final server:
  A/N01 = Tuần mới, rev 4
  A/N02 = Họp chiều, rev 2
  A/N03 = Họp nhóm, rev 2
  A/N04 = Kế hoạch cũ, archived true, rev 6
  B/N01 = Sổ riêng, rev 8
Logical writes:
  A/R1 = 1
  A/R3 = 1
```

A/N03 rev 2 ban đầu không có nghĩa R3 đã sửa N03.
So khóa và title cùng revision để tránh nhầm hai ghi chú “Họp nhóm”.
Không cộng hai writes của R1/R3 thành hai lần ghi cho R1.
Không lấy state cuối BATCH làm base cho SYNC mốc 3.

## 19. Chia sẻ quy tắc xử lý kết quả bằng Kotlin Multiplatform

### 19.1. Boundary của commonMain

Đưa quyết định xử lý kết quả vào hàm thuần.
Hàm nhận command, trạng thái đã biết và reply đã decode; trả về quyết định cho adapter.
Không gọi Room, SwiftData, WorkManager hoặc BGTaskScheduler từ quy tắc này.
Không tự mở network hoặc quyết định phiên nào đang đăng nhập.

```text
Android network/storage adapter ─┐
                                ├─ commonMain rule → Decision
Swift network/storage adapter ──┘

Decision → native transaction adapter → durable state
Decision → active-session guard → native UI state
```

Shared rule giảm khả năng hai bản hiểu khác nhau cùng một reply.
Nó không tự làm transaction native atomic và không bảo đảm mapping từ Swift đúng.
Vì vậy cần commonTest, native adapter tests và kiểm cùng vector sau interop.

### 19.2. Model tối thiểu của quy tắc

```kotlin
enum class CommandState {
    PENDING,
    ACKNOWLEDGED,
    CONFLICT
}

enum class ReplyKind {
    ACCEPTED,
    ALREADY_ACCEPTED,
    OFFLINE,
    VERSION_CONFLICT
}

enum class DecisionKind {
    ACKNOWLEDGE,
    NO_CHANGE,
    KEEP_PENDING,
    HOLD_CONFLICT,
    PROTOCOL_ERROR
}

data class SyncCommand(
    val account: String,
    val commandId: String,
    val noteId: String,
    val baseRev: Long,
    val draftTitle: String,
    val state: CommandState
)

data class RemoteNote(
    val account: String,
    val noteId: String,
    val title: String,
    val rev: Long
)

data class SyncReply(
    val account: String,
    val commandId: String,
    val noteId: String,
    val kind: ReplyKind,
    val remote: RemoteNote?
)

data class SyncDecision(
    val kind: DecisionKind,
    val remote: RemoteNote? = null
)
```

Reply OFFLINE không có remote snapshot.
Reply accepted/conflict cần snapshot đủ để kiểm owner, khóa và revision.
PROTOCOL_ERROR giữ command chưa xác nhận; adapter ghi lỗi bounded và không crash UI chỉ vì một reply không hợp lệ.
State UI của B vẫn cần guard riêng vì một reply A có thể hợp lệ về domain nhưng không thuộc màn hiện tại.

### 19.3. Hàm xử lý trong commonMain

```kotlin
fun decideSyncResult(
    command: SyncCommand,
    reply: SyncReply
): SyncDecision {
    val sameIdentity =
        reply.account == command.account &&
        reply.commandId == command.commandId &&
        reply.noteId == command.noteId
    if (!sameIdentity) {
        return SyncDecision(DecisionKind.PROTOCOL_ERROR)
    }
    if (command.state == CommandState.ACKNOWLEDGED) {
        return SyncDecision(DecisionKind.NO_CHANGE)
    }
    if (command.state == CommandState.CONFLICT) {
        return SyncDecision(DecisionKind.NO_CHANGE)
    }
    if (reply.kind == ReplyKind.OFFLINE) {
        return SyncDecision(DecisionKind.KEEP_PENDING)
    }
    val remote = reply.remote
        ?: return SyncDecision(DecisionKind.PROTOCOL_ERROR)
    if (remote.account != command.account ||
        remote.noteId != command.noteId ||
        remote.rev <= command.baseRev
    ) {
        return SyncDecision(DecisionKind.PROTOCOL_ERROR)
    }
    return when (reply.kind) {
        ReplyKind.ACCEPTED,
        ReplyKind.ALREADY_ACCEPTED -> {
            SyncDecision(DecisionKind.ACKNOWLEDGE, remote)
        }
        ReplyKind.VERSION_CONFLICT -> {
            SyncDecision(DecisionKind.HOLD_CONFLICT, remote)
        }
        ReplyKind.OFFLINE -> {
            SyncDecision(DecisionKind.KEEP_PENDING)
        }
    }
}
```

Đây là quy tắc cho protocol tổng hợp của bài, nơi accepted/conflict snapshot phải có revision lớn hơn base đã thử.
Server vẫn chịu trách nhiệm kiểm fingerprint khi dùng lại command ID.
Decision ACKNOWLEDGE không có nghĩa ghi đè mọi base snapshot đang có bằng reply cũ; adapter phải giữ revision mới hơn nếu đã biết và chỉ reconcile draft được command bao phủ.
Decision HOLD_CONFLICT giữ draft và remote, không tự tạo command rev 6.

### 19.4. Bảng effect mà native adapter phải thực hiện

| Decision | Local effect | UI effect trong phiên phù hợp |
|---|---|---|
| ACKNOWLEDGE | Transaction reconcile đúng command/draft | Hiện base đã xác nhận, bỏ pending tương ứng |
| NO_CHANGE | Không apply ACK lại | Không phát success/navigation lặp |
| KEEP_PENDING | Giữ command, lập lịch theo policy | Pending/offline rõ |
| HOLD_CONFLICT | Giữ draft, lưu remote conflict, ngừng autosend command đó | Cho xem hai bản |
| PROTOCOL_ERROR | Không bỏ command, giữ evidence lỗi | Báo lỗi an toàn theo sản phẩm, không lộ owner khác |

Common rule không xóa queue trực tiếp.
Một adapter chỉ log Decision mà không commit durable state vẫn chưa hoàn thành yêu cầu khôi phục.
Giữ cùng bảng effect cho hai nền tảng để review native implementation.

## 20. commonTest và kiểm tra sau khi chuyển sang Swift

### 20.1. Các vector bắt buộc

| Vector | Input chính | Decision mong đợi |
|---|---|---|
| K1 — Lệnh mới hợp lệ | R1 PENDING, accepted A/N01 rev 4 | ACKNOWLEDGE, snapshot rev 4 |
| K2 — Đã xác nhận | R1 ACKNOWLEDGED, receipt rev 4 tới lại | NO_CHANGE |
| K3 — Mất mạng | R1 PENDING, OFFLINE | KEEP_PENDING, không remote |
| K4 — Xung đột | R2 base 4, remote “Bản nhóm” rev 5 | HOLD_CONFLICT, giữ draft |
| K5 — Retry chưa ACK local | R1 PENDING, ALREADY_ACCEPTED rev 4 | ACKNOWLEDGE |
| K6 — Sai owner | Command A/R1, reply B/R1 | PROTOCOL_ERROR |
| K7 — Reply accepted không tăng rev | R1 base 3, remote rev 3 | PROTOCOL_ERROR |

K2 và K5 khác nhau ở trạng thái local.
Một command đã ACK thì không cần lặp effect.
Một command còn PENDING vì mất ACK phải được reconcile khi nhận receipt đã áp trước đó.
Nếu map cả ALREADY_ACCEPTED thành NO_CHANGE, R1 có thể kẹt trong queue mãi.

### 20.2. commonTest minh họa

```kotlin
import kotlin.test.Test
import kotlin.test.assertEquals
import kotlin.test.assertNull

class SyncRuleTest {
    private fun r1(state: CommandState = CommandState.PENDING) =
        SyncCommand("A", "R1", "N01", 3, "Tuần mới", state)

    private fun accepted(kind: ReplyKind = ReplyKind.ACCEPTED) =
        SyncReply(
            "A", "R1", "N01", kind,
            RemoteNote("A", "N01", "Tuần mới", 4)
        )

    @Test
    fun newCommandAcknowledges() {
        val result = decideSyncResult(r1(), accepted())
        assertEquals(DecisionKind.ACKNOWLEDGE, result.kind)
        assertEquals(4L, result.remote?.rev)
    }

    @Test
    fun acknowledgedCommandHasNoRepeatedEffect() {
        val result = decideSyncResult(
            r1(CommandState.ACKNOWLEDGED),
            accepted(ReplyKind.ALREADY_ACCEPTED)
        )
        assertEquals(DecisionKind.NO_CHANGE, result.kind)
        assertNull(result.remote)
    }

    @Test
    fun offlineKeepsPending() {
        val reply = SyncReply(
            "A", "R1", "N01", ReplyKind.OFFLINE, null
        )
        val result = decideSyncResult(r1(), reply)
        assertEquals(DecisionKind.KEEP_PENDING, result.kind)
        assertNull(result.remote)
    }

    @Test
    fun conflictPreservesRemoteAndLeavesInputDraft() {
        val command = SyncCommand(
            "A", "R2", "N01", 4,
            "Bản nháp A", CommandState.PENDING
        )
        val reply = SyncReply(
            "A", "R2", "N01", ReplyKind.VERSION_CONFLICT,
            RemoteNote("A", "N01", "Bản nhóm", 5)
        )
        val result = decideSyncResult(command, reply)
        assertEquals(DecisionKind.HOLD_CONFLICT, result.kind)
        assertEquals("Bản nháp A", command.draftTitle)
        assertEquals("Bản nhóm", result.remote?.title)
        assertEquals(5L, result.remote?.rev)
    }

    @Test
    fun recordedServerReceiptStillAcknowledgesPendingCommand() {
        val result = decideSyncResult(
            r1(), accepted(ReplyKind.ALREADY_ACCEPTED)
        )
        assertEquals(DecisionKind.ACKNOWLEDGE, result.kind)
    }
}
```

Bổ sung K6/K7 cùng identity assertions trong project thực tế.
Các tests này kiểm quy tắc thuần, không kiểm disk persistence hoặc background scheduler.
Kotlin Multiplatform hỗ trợ common tests với `kotlin.test`, đồng thời vẫn cần platform-specific tests cho adapter. [Kotlin — Test your multiplatform app](https://kotlinlang.org/docs/multiplatform/multiplatform-run-tests.html).
Chạy cùng test source trên các target đã chốt và lưu target/result riêng, không chỉ ghi “commonTest xanh”.

### 20.3. Interop cần kiểm những gì?

Export shared module thành framework theo toolchain đã pin và import từ Swift.
Chọn một đường interop cụ thể cho dự án rồi xem generated API, không đoán tên constructor hoặc enum ở Swift.
Kotlin/Native có đường interop qua Objective-C với các quy tắc ánh xạ riêng. [Kotlin — Interoperability with Swift/Objective-C](https://kotlinlang.org/docs/native-objc-interop.html).

Boundary cần kiểm:

- `Long` revision không bị đổi thành kiểu hoặc giá trị sai.
- Nullable remote được giữ đúng, OFFLINE không tạo snapshot rỗng giả.
- Enum accepted/already accepted/conflict không bị gộp.
- Account, noteId và commandId không bị bỏ trong mapper.
- Chuỗi tiếng Việt “Bản nháp A”, “Bản nhóm” đi qua nguyên nghĩa.
- Adapter Swift gọi shared rule thật, không chạy một bản Swift viết lại quy tắc.

### 20.4. XCTest gọi qua bridge

Khung kiểm tra sau giả định bridge đã map Swift fixture sang API generated của shared framework:

```swift
func testSharedRuleVectorsFromSwift() throws {
    let cases: [(String, String, Int64?)] = [
        ("K1", "ACKNOWLEDGE", 4),
        ("K2", "NO_CHANGE", nil),
        ("K3", "KEEP_PENDING", nil),
        ("K4", "HOLD_CONFLICT", 5),
        ("K5", "ACKNOWLEDGE", 4),
        ("K6", "PROTOCOL_ERROR", nil),
        ("K7", "PROTOCOL_ERROR", nil)
    ]
    for (vectorId, kind, revision) in cases {
        let actual = try sharedRuleTestBridge.evaluate(vectorId)
        XCTAssertEqual(actual.kindName, kind, vectorId)
        XCTAssertEqual(actual.remoteRevision, revision, vectorId)
    }
}
```

`sharedRuleTestBridge` là facade **chỉ dành cho test**, dùng vector K1–K7 để tạo input rồi gọi `decideSyncResult` trong framework thật.
Facade không trả expected theo vector ID và không chứa bản sao của rule.
Bổ sung assertions title/owner/key, nhất là K4/K6; bảng ngắn trên chỉ trình bày cấu trúc vòng test.
Kết quả XCTest đi qua bridge là evidence khác với Kotlin/Native commonTest đã chạy trực tiếp.
Cả hai đều chưa được thực thi trong tài liệu này.

## 21. Tên nền tảng bằng expect/actual và interface injection

### 21.1. Biến thể expect/actual

```kotlin
// commonMain, package notebook.platform
expect fun platformName(): String

// androidMain, same package
actual fun platformName(): String = "Android"

// iosMain, same package
actual fun platformName(): String = "iOS"
```

Ba phần trên nằm ở source set tương ứng, không đặt chung một file compile.
Tên package và signature phải khớp theo cơ chế expect/actual. [Kotlin — Expected and actual declarations](https://kotlinlang.org/docs/multiplatform/multiplatform-expect-actual.html).
Tên nền tảng dùng cho nhãn evidence, không để thay đổi oracle của R1/R2.
Không cho iOS bỏ conflict check chỉ vì `platformName()` trả iOS.

### 21.2. Biến thể interface truyền vào

```kotlin
interface PlatformLabel {
    fun name(): String
}

class EvidenceLabeler(private val platform: PlatformLabel) {
    fun label(runId: String): String {
        return "${platform.name()}:$runId"
    }
}

class FakePlatformLabel : PlatformLabel {
    override fun name(): String = "TestTarget"
}
```

Native adapter cung cấp implementation Android/iOS khi tạo dependency graph.
commonTest có thể inject FakePlatformLabel mà không cần platform API.
Hai biến thể đều đáp ứng đề bài; so cách kiểm thử, wiring và khả năng thay dependency trong tình huống cụ thể.
Không dùng thí nghiệm lấy tên nền tảng làm bằng chứng toàn bộ persistence đã được chia sẻ.

### 21.3. Bảng kiểm wiring

| Cách | Android actual/provider | iOS actual/provider | common test |
|---|---|---|---|
| expect/actual function | Nhãn Android | Nhãn iOS | Kiểm source target và integration |
| Interface injection | Android provider truyền vào | Swift/native provider truyền vào | Inject fake, kiểm output xác định |

Nếu quên inject provider iOS, test integration phải phát hiện.
Nếu actual ở sai package, đó là lỗi wiring/build cần xử lý, không đổi expected thành một chuỗi tùy ý để cho qua.
Giữ metadata platform trong evidence nhưng không log thông tin thiết bị nhạy cảm ngoài mục đích test.

## 22. So sánh thời gian sửa một quy tắc

### 22.1. Chốt cùng một thay đổi

Dùng task **CHANGE-01**: khi reply accepted/already accepted có revision không lớn hơn baseRev của command, giữ command chưa xác nhận và báo lỗi protocol thay vì bỏ queue.
Bản đầu của cả hai phương án chưa có guard này; bản cuối phải đạt K7 cùng các vector đã có.
Không so một bên chỉ sửa hàm thuần với bên kia vừa viết UI conflict, migration và background worker.
Quy tắc trong mục 19 đã trình bày trạng thái sau thay đổi; khi thực hành cần branch đầu vào được chốt để đo.

Phương án NATIVE-SEPARATE sửa rule Kotlin và rule Swift riêng.
Phương án KMP-SHARED sửa common rule rồi xác minh mapping/bridge trên hai nền tảng.
Cả hai giữ cùng native storage và scheduler adapters để không làm thay scope.
Nếu trước đó chưa có shared framework, chi phí thiết lập đầu tiên phải ghi riêng; không coi nó bằng không.

### 22.2. Bảng timesheet của người học

| Hạng mục | Hai bản riêng | Bản dùng common rule |
|---|---|---|
| Đọc yêu cầu và chốt oracle | Ghi active minutes | Ghi active minutes |
| Sửa Kotlin/common code | Ghi active minutes | Ghi active minutes |
| Sửa rule Swift riêng | Ghi active minutes | Không có bản rule riêng; ghi N/A có lý do |
| Wiring/bridge mapping | Ghi phần thực sự thay đổi | Ghi phần thực sự thay đổi |
| Review và sửa lại | Ghi active minutes | Ghi active minutes |
| Chạy/xác minh vector trên Android | Ghi active và elapsed riêng | Ghi active và elapsed riêng |
| Chạy/xác minh qua Swift | Ghi active và elapsed riêng | Ghi active và elapsed riêng |
| Tổng effort của task | Tách setup một lần | Tách setup một lần |

Bắt đầu khi yêu cầu và baseline đã sẵn sàng; kết thúc khi evidence của các vector liên quan được xác minh.
Ghi cả thời gian chờ build và thời gian người thực hiện làm việc, không gọi chúng là cùng một đại lượng.
Nếu hai người làm song song, tổng effort khác elapsed time; báo đúng đơn vị.
Giữ lỗi mapping hoặc lần test fail trong log thay vì chỉ đếm lượt sửa cuối.

### 22.3. Diễn giải đúng phạm vi

```text
Effort delta = effort_separate - effort_shared
Relative reduction = delta / effort_separate × 100%
```

Một task nhanh hơn không chứng minh toàn bộ ứng dụng KMP rẻ hơn theo cùng tỷ lệ.
Kinh nghiệm Swift/Kotlin, thứ tự làm bài và kiến thức vừa học có thể làm lệch kết quả.
Có thể đảo thứ tự giữa hai nhóm hoặc dùng hai thay đổi tương đương đã chốt trước, rồi ghi limitation.
Không lấy số dòng code dùng chung thay cho timesheet hoặc bỏ thời gian sửa bridge khỏi phương án shared.
Trong tài liệu này chưa có actual timesheet nên kết quả là **NOT_MEASURED**, không điền một con số giả vào cột thực tế.

## 23. Ma trận nghiệm thu khôi phục

Các mã REC-01…REC-24 là thiết kế ca, chưa được chạy.
Mỗi dòng có actual Android và actual iOS riêng; cột oracle chung không ép trigger hệ điều hành giống nhau.
Chọn device/OS lane cụ thể cho mỗi lượt, rồi nhân matrix khi mở rộng hỗ trợ.
Không gọi 24 designs là 24 device runs đã PASS.

| Mã | Trigger hoặc dữ kiện | Oracle cần chứng minh |
|---|---|---|
| REC-01 | A tìm toàn khoảng trắng | Đúng A/N01, A/N02, A/N03 theo thứ tự; không archived |
| REC-02 | A tìm `  HỌP  ` | Đúng A/N02 và A/N03; không dedup theo title |
| REC-03 | A tìm `kế` | Chỉ A/N01; A/N04 bị loại vì archived |
| REC-04 | A tìm `sổ` | Rỗng, không lộ B/N01 |
| REC-05 | B tìm `sổ` | Chỉ B/N01 “Sổ riêng” rev 8 |
| REC-06 | Hoàn tất T2 trước T1 | UI cuối là query họp với N02/N03 của A |
| REC-07 | Đóng màn trước response T1 | Không thay state, dialog hoặc navigation của màn mới |
| REC-08 | A→B trước response T1 | B chỉ nhận dữ liệu B, response A bị guard |
| REC-09 | Link hai lần trước login A | Một flow pending và đúng một detail navigation sau access check |
| REC-10 | Hủy login của link | Giữ public screen, không mở private note |
| REC-11 | Chuyển account khi đích còn chờ | Đích phiên cũ bị xóa, không ghép N01 với owner mới |
| REC-12 | Back từ detail do link mở | List A giữ query kế và đúng kết quả fixture gốc |
| REC-13 | Đổi bố cục khi đang xem note | Đúng khóa note, không tích lũy consumer active |
| REC-14 | Nền→foreground nhiều lần | State hiện tại đúng, active subscriptions theo policy |
| REC-15 | System UI restoration | Hint nhỏ được xử lý sau session confirmation và re-fetch |
| REC-16 | Hai cửa sổ/scene | S1 N02/họp và S2 N01/kế không lấy nhầm lựa chọn |
| REC-17 | Mốc 1, đóng app rồi mở list offline | Draft Tuần mới và đúng R1/base3 còn bền |
| REC-18 | Mốc 2, apply R1 rồi mất ACK/restart/retry | Server rev 4, một logical write, ACK local bỏ đúng R1 |
| REC-19 | Dùng A/R1 với nội dung khác | Từ chối key reuse, dữ liệu và write count không đổi |
| REC-20 | R2 base4 gặp server Bản nhóm rev5 | Giữ draft và remote, không có rev6 trước lựa chọn |
| REC-21 | B active khi response A/R2 tới | B/N01 rev8 đúng; R2 của A không gửi bằng phiên B |
| REC-22 | App v1→v2 thêm nullable last_synced_at | Năm khóa, một draft, một R1, cột cũ null; lost ACK vẫn đúng |
| REC-23 | Background defer/stop rồi được chạy lại | Queue chưa ACK còn; resume xử lý an toàn theo owner |
| REC-24 | BATCH dừng sau server apply R1 | Cuối N01 rev4, N02 rev2; R1/R3 mỗi lệnh một write |

### 23.1. Kết quả không chỉ có PASS/FAIL

Dùng NOT_RUN khi chưa thực thi, BLOCKED khi thiếu điều kiện, INVALID khi precondition hoặc instrumentation sai.
Dùng PASS/FAIL cho lượt chạy hợp lệ theo oracle đã chốt.
Có thể ghi “mô phỏng logic PASS, device NOT_RUN” ở hai trường riêng thay vì một chữ PASS chung.
Khi scheduler chưa cấp cơ hội, ghi sự kiện DEFERRED và để phần resume chưa thực thi; đừng đổi nó thành failure của server.

Nếu chọn một lane Android và một lane iOS cho 24 ca, có 48 ô nghiệm thu dự kiến.
Đó không phải 48 lượt đã chạy và cũng không phải tổng cuối nếu mỗi ca có nhiều trigger/device.
Báo coverage theo số ô planned applicable của matrix đã khóa, đồng thời giữ critical FAIL/BLOCKED riêng.
Một tỷ lệ pass cao không bù việc A/N01 xuất hiện trong B hoặc draft đã báo lưu bị mất.

### 23.2. Mẫu record cho một ca

```text
Case: REC-18
Branch: SYNC, step 2
Run ID / platform / OS / device / app build:
Trigger: after server commit of A/R1, before client ACK receipt
Local before: base3, draft Tuần mới, pending A/R1
Server checkpoint: N01 rev4, receipt A/R1, write count1
Restart method and process evidence:
Retry command identity/content comparison:
Actual local after:
Actual server after:
UI observed:
Oracle assertions:
Result: NOT_RUN until executed
Evidence: trace, snapshot, screenshot, assertion report
Limitations and next action:
```

Record Android và iOS có thể dùng cùng case ID nhưng phải có run ID khác.
Không gắn screenshot của iOS vào record Android chỉ vì nội dung giống nhau.
Artifact cần đủ thời điểm và checkpoint để reviewer xác định nó nằm trước hay sau gián đoạn.

## 24. Tám bài tập trước khi đọc tự đối chiếu

### Bài A — ID đơn lẻ gây sai owner

Một route chỉ lưu `selectedId=N01`. Sau restore, A đã logout và B login. Developer ghép selectedId với account hiện tại rồi mở “Sổ riêng”. Hãy chỉ ra phần state còn thiếu, thứ tự restore đúng và oracle nào phát hiện việc kế thừa lựa chọn của A sang B.

### Bài B — Count đúng nhưng search sai

A tìm `kế`, app trả một row A/N04 rev 6. Tester chỉ assert count bằng 1 nên báo PASS. Viết expected list đầy đủ và nêu ba điều kiện cần kiểm ngoài count. Với `  HỌP  `, giải thích vì sao hai row cùng title vẫn phải tồn tại.

### Bài C — Cancel chưa đủ

T1 của A tìm `kế`, T2 tìm `họp`. T2 hoàn tất trước và UI đúng, nhưng callback T1 vẫn chạy sau khi job bị cancel. Thiết kế request identity và assertion cuối để chứng minh response cũ không thay UI. Lặp lời giải cho trường hợp B đã login.

### Bài D — Lost ACK thành conflict giả

Server đã áp R1 từ rev 3 lên 4. Khi retry, server kiểm base 3 khác current 4 rồi trả conflict trước khi tra receipt. Hãy sửa thứ tự xử lý, cho biết R1 retry có được đổi baseRev hoặc commandId không và xác định revision/write count cuối đúng.

### Bài E — Queue rỗng nhưng mất khả năng khôi phục

Client xóa R1 khỏi queue ngay khi nhận response, sau đó process dừng trước lúc cập nhật base rev 4. Draft cũng đã bị xóa ở bước riêng. Sau mở lại, base chỉ còn rev 3 và không có pending command. Nêu ranh giới transaction cần sửa và các fault point phải kiểm lại.

### Bài F — Nâng cấp điền sai thời điểm

App v2 thêm `last_synced_at` và backfill thời gian upgrade cho cả năm dòng. Năm khóa, draft và R1 vẫn còn, nhưng R1 chưa từng được server áp. Hãy đánh giá ca UPGRADE và xác định trạng thái cột trước khi bật mạng. Nêu các bằng chứng còn cần sau khi sửa column behavior.

### Bài G — Dừng giữa R1 và R3

BATCH đã ghi R1 ở server nhưng chưa ACK local; R3 chưa được gửi. Sau resume, log có ba attempts: R1 lần đầu, R1 retry, R3. Có phải ba note writes không? Ghi title/revision cuối của A/N01, A/N02, A/N03 và bộ đếm logical writes đúng.

### Bài H — Quy tắc dùng chung và thời gian sửa

K5 là R1 còn PENDING nhưng server trả ALREADY_ACCEPTED rev 4. Một bridge Swift map nó thành NO_CHANGE. Hãy chỉ ra hậu quả với queue và test cần phát hiện. Trong một timesheet **minh họa độc lập**, hai bản riêng tốn 75 phút effort, bản shared tốn 64 phút cho cùng CHANGE-01; tính chênh lệch và giới hạn kết luận.

## 25. Tự đối chiếu

### Đáp án A

Route hint phải có owner cùng ID và scope scene/route, đồng thời vẫn chỉ là gợi ý. Sau xác nhận B, hint A/N01 bị loại; không tái tạo lựa chọn A thành B/N01. Đọc dữ liệu B theo intent riêng của B. REC-11, REC-15 và REC-21 kiểm các thời điểm khác nhau của cùng invariant owner; không chỉ kiểm title nhìn có hợp lệ.

### Đáp án B

Expected của A/`kế` là danh sách đúng một khóa A/N01, title “Kế hoạch tuần”, rev 3 trên fixture gốc. Cần kiểm account, archived=false, danh tính/thứ tự và semantics giữ dấu. A/N04 archived=true nên không hợp lệ dù count bằng 1. Với HỌP, N02 và N03 là hai khóa độc lập; title không phải unique identity.

### Đáp án C

Token gồm account, session generation, screen generation, sequence và query được chấp nhận. Chỉ apply nếu token còn là current token trên đường cập nhật UI được tuần tự hóa. Cuối ca T2→T1 vẫn là A/N02, A/N03 với query họp; sau account switch chỉ state B được nhận. Log phải chứng minh T1 thực sự được thả sau T2 hoặc sau B, không chỉ chứng minh đã gọi cancel.

### Đáp án D

Sau authorization, trong ranh giới xử lý atomic, tra receipt A/R1 và kiểm cùng nội dung trước khi so base cho command chưa từng xử lý. Retry giữ R1 và payload/base 3 như cũ, nhận kết quả rev 4 đã ghi. Server vẫn rev 4 và logical write count A/R1 bằng 1. Đổi command ID có thể tạo ý định mới; đổi baseRev dưới R1 vi phạm cùng nội dung.

### Đáp án E

ACK reconcile phải cập nhật base phù hợp, xử lý đúng draft được command bao phủ và bỏ R1 trong cùng transaction local. Sau crash chỉ được thấy trạng thái trước hoặc sau commit hợp lệ. Kiểm trước reconcile, giữa transaction và sau commit trước UI update; nếu queue còn thì retry an toàn qua receipt. Không dùng việc response đã tới RAM làm mốc dữ liệu bền.

### Đáp án F

Ca fail oracle nullable vì các dòng cũ phải chưa có thời điểm sync: `last_synced_at=null` trước khi bật mạng. Thời điểm upgrade không chứng minh sync. Sau sửa vẫn phải kiểm năm khóa đầy đủ, draft “Tuần mới”, đúng R1 với base 3 và payload không đổi, rồi thực hiện lost ACK/restart/retry để xác nhận server chỉ lên 4 một lần và client reconcile đúng.

### Đáp án G

Ba attempts không đồng nghĩa ba logical writes. Cuối BATCH: A/N01 “Tuần mới” rev 4, A/N02 “Họp chiều” rev 2, A/N03 “Họp nhóm” rev 2 như ban đầu. A/R1 có một write, A/R3 có một write; receipt giúp lần R1 retry chỉ trả lại kết quả. Không chuyển state này sang conflict branch có “Bản nhóm” rev 5.

### Đáp án H

K5 phải ACKNOWLEDGE để reconcile R1 còn pending; NO_CHANGE có thể giữ R1 trong queue vô hạn dù server đã áp. Kiểm vector K5 qua shared framework và adapter Swift, rồi kiểm disk queue sau transaction. Timesheet minh họa giảm 11 phút, tương đương 11/75 × 100 ≈ 14,67% effort cho đúng task đó. Không suy KMP giảm 14,67% tổng chi phí ứng dụng; các số này không phải phép đo thật của bài.

## 26. Bàn giao bằng chứng có thể chạy lại

Bàn giao theo chuỗi **fixture → trigger → checkpoint → actual → oracle → kết quả chạy lại**.
Reviewer phải mở được một run, xác định account/key/revision/command trước và sau gián đoạn, rồi chạy cùng fault script trên nền tảng còn lại.
Nếu chỉ có ảnh cuối mà thiếu vị trí fault, không thể biết durability hay idempotency đã được thử đúng.

| Mốc | Sản phẩm nộp | Điều kiện hoàn tất |
|---|---|---|
| M0 | Fixture/branch map và state ownership | Không trộn SEARCH/LINK/SYNC/UPGRADE/BATCH |
| M1 | Native core và deterministic fake server | Barrier, lost ACK, receipt và logical write counters dùng được |
| M2 | Android/iOS interruption runs | Exact OS/trigger/checkpoints cùng oracle, actual riêng |
| M3 | Upgrade và background resume | Draft/queue bền, null đúng, không đòi OS đánh thức đúng hạn |
| M4 | Common rule và interop checks | K1–K7 có target/bridge results, adapters vẫn được kiểm |
| M5 | Report và timesheet | Phân biệt simulated/device, effort/elapsed và unknowns |

Rubric gợi ý: hợp đồng và fixture 15%, durability/idempotency/conflict 30%, lifecycle/session/scene 25%, shared-rule interoperability 15%, evidence/tái lập 10%, phép so thời gian đúng phạm vi 5%.
Điểm số không bù lỗi mất draft đã báo lưu, ghi trùng logical command hoặc dữ liệu A xuất hiện trong phiên B.
Một ô BLOCKED về phục hồi hệ thống cần được gỡ bằng môi trường và trigger phù hợp; unit test không tự thay được evidence đó.

Nếu phát hiện FAIL, giữ run gốc, xác định checkpoint đầu tiên sai rồi sửa phạm vi liên quan.
Run sau fix có ID mới và dẫn tới cùng fixture/oracle để thấy thay đổi thực sự.
Không sửa expected rev 4 thành 5 để hợp thức hóa lần apply R1 trùng.
Không bỏ N03 khỏi expected vì title của nó giống N02.
Không ghi PASS cho background resume khi scheduler mới chỉ nhận request.

Tài liệu chính thức được đối chiếu ngày **15/12/2026**; khi thực hành cần pin toolchain và ghi môi trường thực tế.
Các đoạn code, vector, ma trận REC-01…REC-24 và log trong bài chưa được build hay thực thi tại đây.
Bằng chứng mô phỏng giúp kiểm quy tắc, còn lời khẳng định trên thiết bị phải có run tương ứng.
Kết quả đáng tin cậy là hai bản Android/iOS giữ cùng dữ liệu và quyền sở hữu qua đúng gián đoạn đã mô tả, với mọi khoảng trống được ghi rõ để người khác kiểm lại.
