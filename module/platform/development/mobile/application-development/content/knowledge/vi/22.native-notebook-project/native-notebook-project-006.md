# Kiểm thử chuyển tài khoản khi tác vụ đọc ghi chú cũ vẫn chưa hoàn tất

## 1. Bài toán: người dùng B không được nhìn thấy ghi chú của A

Ứng dụng **Sổ Tay Native** cho phép người dùng đăng nhập, tạo và đọc ghi chú trên **Android** hoặc **iOS**. Một người có thể đăng xuất khỏi tài khoản công việc **A** rồi đăng nhập tài khoản cá nhân **B** trên cùng thiết bị. Đúng lúc đó, một yêu cầu đọc ghi chú thuộc A vẫn đang chờ database, server hoặc thư viện lưu trữ trả kết quả.

Tình huống điển hình:

~~~text
T0  Tài khoản A đang hoạt động.
T1  Màn hình gửi yêu cầu đọc ghi chú A-17; kết quả chưa về.
T2  Người dùng đăng xuất A và đăng nhập B.
T3  Màn hình B bắt đầu đọc ghi chú B-05.
T4  Yêu cầu đọc A-17 trả về muộn.
T5  Nếu callback không kiểm danh tính phiên, ghi chú A-17 xuất hiện ở B.
~~~

Đây vừa là lỗi **race condition**, vừa có thể là lỗi **riêng tư**: một ghi chú dù đã được mã hóa trên thiết bị và được backend phân quyền đúng vẫn bị hiển thị sai vì ứng dụng nhận kết quả thuộc phiên cũ. Không đủ để test nút Đăng xuất hoạt động; phải kiểm **dữ liệu nào được phép trở thành trạng thái hiển thị sau chuyển tài khoản**.

Bài thuộc chương **Sổ tay trên Android và iOS** của học phần **MOBILE_APPLICATION_DEVELOPMENT**. Phạm vi học phần gồm thiết kế, kiểm thử và phát hành ứng dụng di động trên Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời xem xét giải pháp đa nền tảng. Bài này tập trung **kiểm thử chuyển tài khoản khi tác vụ đọc ghi chú của người dùng trước chưa hoàn tất**, không mở rộng thành một hệ thống xác thực đầy đủ hoặc một bài tổng quan toàn bộ lưu trữ.

### Kết quả học tập

Sau bài, người học có thể:

1. Phân tích thứ tự sự kiện **A bắt đầu đọc → chuyển B → A trả về muộn** và nhận diện nơi có thể lộ dữ liệu.
2. Phân biệt **accountID, session generation, noteID, requestID** và vai trò của mỗi loại.
3. Thiết kế quy tắc: **kết quả đọc chỉ được áp dụng nếu phiên và đối tượng vẫn thuộc owner hiện hành**.
4. Dùng **cancellation** để tiết kiệm tài nguyên nhưng vẫn đặt **identity/generation guard** tại ranh giới cập nhật.
5. Kiểm thử bất đồng bộ một cách **deterministic** bằng fake có cổng chặn và release, không dùng sleep đoán thời gian.
6. Viết test **Kotlin coroutines/StateFlow/Room/Compose** và **Swift concurrency/actor/SwiftUI** cho chuyển tài khoản.
7. Xử lý dữ liệu local, network cache, error/loading state, navigation và background worker trong cùng thay đổi phiên.
8. Chứng minh **không phát trạng thái của A sau thời điểm switch** và không làm B mất dữ liệu vì callback cũ.
9. Thiết kế ma trận kiểm thử cho process death, token cũ, account isolation, retry, multi-window và storage lỗi.

**Giả định học tập:** A, B, ghi chú A-17 và B-05 đều là dữ liệu giả. Những ID và thời điểm ở phần bài tập không phải thông tin người dùng thật. Các ví dụ code mô tả kiến trúc và kiểm thử; khi đưa vào sản phẩm cần cấu hình dependency, target SDK và xác minh API trên phiên bản tương ứng. Các ca được ghi là độc lập không được tự cộng dồn trạng thái.

## 2. Định nghĩa đúng lỗi cần kiểm thử

Không phải mọi kết quả A đến sau khi đăng xuất đều sai ở mọi lớp. Ví dụ **một job cleanup riêng của A** có thể được phép hoàn tất trong phạm vi lưu trữ của A theo chính sách. Lỗi xảy ra khi kết quả thuộc A được **phát cho UI B, ghi đè state B, lưu vào vùng dữ liệu B hoặc dùng token B để hoàn tất công việc A**.

| Nguồn dữ liệu đến muộn | Rủi ro | Quy tắc đúng |
|---|---|---|
| Callback HTTP GET note A-17 | Nội dung A hiện trong màn B | Chỉ commit/publish nếu owner + generation + note identity phù hợp. |
| Room Flow query owner A | Collector cũ tiếp tục phát sau logout | Hủy subscription cũ, reset state và kiểm owner trước UI publish. |
| SwiftData/Core Data fetch của A | Đối tượng từ context A xuất hiện ở scene B | Context/query theo owner; không chuyển object mutable qua owner không phù hợp. |
| Error từ request A | Màn B hiển thị “Đọc A thất bại” | Lọc lỗi/refresh status theo generation, không chỉ lọc content. |
| Spinner từ request A | B không thể tương tác vì cờ loading bị giữ | Loading state theo request identity hoặc session, clear khi switch. |
| Thumbnail/cache ảnh A | Ảnh A chớp lên trong hàng B | Cache key có owner; view tái tạo với key đúng. |
| Task đọc A đã bị hủy nhưng callback vẫn tới | Bị hiểu lầm cancel là đủ bảo vệ | Có **commit-time guard** độc lập với cancellation. |
| Worker sync ghi chú A | Gửi nhầm dữ liệu với token B | Outbox/credential theo account, reauth hoặc dừng theo policy. |

### 2.1. Hai loại sai lầm dễ lẫn

**Stale data** nghĩa là dữ liệu cũ hơn phiên bản hiện hành của **cùng đối tượng/phiên**. **Cross-account data** nghĩa là dữ liệu của **chủ thể khác**. Cả hai cần xử lý, nhưng lộ dữ liệu giữa A và B là ranh giới phân quyền nghiêm ngặt hơn. Không sửa lỗi cross-account chỉ bằng **so timestamp** hoặc dùng dữ liệu mới nhất của bất kỳ tài khoản nào.

### 2.2. Vấn đề tồn tại ngay cả với backend an toàn

Backend có thể trả đúng dữ liệu A vì request GET được gửi trước khi A đăng xuất. Phía client sau đó đổi sang B nhưng vẫn áp response A lên StateFlow/@State dùng chung. **Server không thể tự sửa lỗi UI phát dữ liệu sai owner** sau khi phản hồi đã tới client. Ứng dụng chịu trách nhiệm gắn danh tính phiên và không phát kết quả cũ.

## 3. Đường chạy nguy hiểm: cửa sổ race nằm ở đâu?

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant UI as UI hiện hành
    participant S as Session owner
    participant R as Note repository
    participant N as Local DB / API
    U->>UI: Mở A-17
    UI->>S: Lấy Session(A, generation 7)
    UI->>R: read(A, A-17, gen 7)
    R->>N: Bắt đầu đọc, chưa hoàn tất
    U->>S: Logout A, login B
    S-->>UI: Session(B, generation 8)
    UI->>R: read(B, B-05, gen 8)
    R->>N: Đọc B
    N-->>R: B-05
    R-->>UI: Render B-05 nếu session hợp lệ
    N-->>R: A-17 đến muộn
    R->>S: Kiểm owner/generation ở commit
    S-->>R: Reject A/gen 7
    Note over UI: B-05 vẫn hiển thị, A-17 không lọt qua
~~~

### 3.1. Thời điểm chuyển phiên có ngữ nghĩa

Để test, phải định nghĩa một **điểm tuyến tính hóa (linearization point)** của việc đổi account: ví dụ khi SessionCoordinator công nhận B là phiên hiện hành và tăng generation. Mọi cập nhật UI sau thời điểm đó phải thuộc B hoặc một trạng thái neutral như **Loading/SignedOut**. Một luồng login phức tạp có thể có bước trung gian **SwitchingAccount** để **che/hủy dữ liệu A ngay khi user bắt đầu rời A**, trước khi B xác thực thành công.

**Không được giữ màn A trên nền dưới màn Login nếu policy yêu cầu che ngay dữ liệu nhạy cảm.** Với ứng dụng dùng chung thiết bị, hãy áp chính sách clear/private snapshot khi bắt đầu logout; dù login B thất bại, không cho thấy note A sau khi A đã bị vô hiệu cục bộ.

### 3.2. Vì sao chỉ cancel task chưa đủ?

- Callback đã được xếp vào event queue trước khi cancel.
- Một SDK hoặc API wrapper không truyền cancellation xuống thao tác đọc.
- Local database query có thể đã hoàn tất và chuẩn bị dispatch kết quả.
- Một đoạn try/catch vô ý nuốt **CancellationException** rồi vẫn cập nhật UI.
- Swift Task bị cancel nhưng code không kiểm cờ cancel hoặc thư viện tiếp tục trả response.
- Nhiều tác vụ có **owner khác**; hủy A ở màn cũ không tự làm B an toàn nếu có shared mutable state.

**Cancellation là tối ưu hóa tài nguyên và một lớp giảm nguy cơ; kiểm owner/generation tại commit hoặc publish mới là lớp bảo vệ tính đúng.**

## 4. Bốn định danh phải có mặt trong thiết kế

| Định danh | Ví dụ | Ý nghĩa | Khi nào đổi? |
|---|---|---|---|
| **accountID** | account-A, account-B | Chủ sở hữu dữ liệu | Khi đổi tài khoản. |
| **sessionGeneration** | 7 → 8 | Thế hệ phiên hiện hành, chống callback phiên cũ | Khi session đổi, logout, reauth theo policy. |
| **noteID** | A-17, B-05 | Ghi chú đang mở | Khi navigation chuyển note. |
| **requestID / loadGeneration** | req-101, req-102 | Phân biệt hai lượt load cùng note và generation | Mỗi thao tác load mới. |

### 4.1. Vì sao chỉ noteID chưa đủ?

Hai account có thể có cùng noteID do server sử dụng ID cục bộ theo tenant hoặc do app tự tạo draft ID. Dù ID global unique, một request thuộc A cũng không được gắn vào session B. **Khóa identity cho read thường là (accountID, sessionGeneration, noteID, requestID)**; không nhất thiết lưu mọi trường vào DB, nhưng phải chuyển ngữ cảnh xuyên các ranh giới bất đồng bộ.

### 4.2. Vì sao generation cần hơn accountID?

Người dùng **A → B → A** rất nhanh. Một request A từ phiên cũ có **accountID đúng là A** nhưng không còn thuộc thế hệ A mới. Nếu chỉ kiểm accountID, response từ A phiên đầu có thể ghi đè note A phiên sau khi quyền/session/snapshot đã thay đổi. **Generation thay đổi mỗi khi phiên được chấp nhận hoặc vô hiệu**, kể cả khi quay lại cùng account.

### 4.3. Request ID phân biệt hai lần tải cùng ghi chú

Ngay cả khi không đổi account, user kéo refresh A-17 hai lần. Request cũ trả về sau request mới; một **requestID** hoặc **loadGeneration** giúp tránh ghi đè kết quả mới hơn hoặc loading state thuộc request khác. Đối với cập nhật DB, ngoài identity còn phải kiểm **version/revision** vì requestID không tự chứng minh dữ liệu server mới hơn.

## 5. Bất biến cần biến thành assertion

1. **Isolation UI:** sau khi chuyển sang B, mọi NoteContent đang hiển thị phải có ownerID=B.
2. **No stale publish:** bất kỳ kết quả A/gen cũ đến sau switch không được phát content, error, success toast, navigation hoặc loading state vào B.
3. **Reset at boundary:** ngay khi logout/switch bắt đầu theo policy, không còn nội dung A được hiển thị hoặc giữ dưới UI B.
4. **B remains usable:** B có thể tải và chỉnh B-05 dù A-17 vẫn bị treo.
5. **No cross-account persistence:** response A không được ghi vào bảng/namespace B; nếu local cache A được giữ, nó vẫn có owner A.
6. **No auth mix:** request A không được retry với token B; token A không được đưa tới API B.
7. **Cancellation tolerated:** test phải đúng ngay cả khi fake cố ý **không hợp tác với cancel**.
8. **No lost committed draft:** ghi chú A đã lưu offline vẫn theo retention policy, không bị xóa nhầm khi dọn phiên.
9. **No false completion:** một load A trả về muộn không được làm spinner B biến mất hoặc báo B đã tải thành công.
10. **Repeatable tests:** việc tạo race có thứ tự xác định bằng synchronization primitives, không phụ thuộc tốc độ máy.

Một bài test chỉ xác nhận **có gọi cancel()** không đủ. Phải assert **trạng thái sau khi cố ý phát callback cũ**.

## 6. Mô hình dữ liệu cho bài kiểm thử

Ứng dụng Sổ Tay Native có **Note** và **Session** tách biệt:

~~~text
SessionSnapshot:
  accountID: String
  generation: Long
  isAuthenticated: Boolean

NoteSnapshot:
  id: String
  ownerID: String
  title: String
  body: String
  localRevision: Long
  serverVersion: String?

NoteScreenState:
  ownerID: String?
  noteID: String?
  sessionGeneration: Long?
  loadRequestID: Long?
  content: NoteSnapshot?
  loading: Boolean
  errorCode: String?
~~~

**NoteScreenState không chứa access/refresh token.** Credential nằm ở Keychain trên iOS hoặc cơ chế bảo vệ bằng Android Keystore phù hợp; SessionSnapshot chỉ chứa các định danh và cờ cần thiết. Body có thể là dữ liệu riêng tư, vì vậy không dump cả object trong log hoặc telemetry production.

### 6.1. Dữ liệu giả định để dùng xuyên suốt

| Thuộc tính | A | B |
|---|---|---|
| accountID | **account-A** | **account-B** |
| sessionGeneration | **7** | **8** |
| noteID đang mở | **A-17** | **B-05** |
| title | **Lịch bảo trì A** | **Nhật ký cá nhân B** |
| body | **Nội dung riêng A** | **Nội dung riêng B** |
| Local source | Room/SwiftData/Core Data hoặc API | Room/SwiftData/Core Data hoặc API |

Thứ tự trả kết quả ở bài chính là **B trước, A sau**. Các timestamp trong phần thực hành là giả định; những ca ghi độc lập sẽ được xét riêng.

## 7. Phân lớp sở hữu: màn hình, phiên, repository và storage

~~~mermaid
flowchart LR
    NAV["Navigation/Account switch"] --> SESSION["SessionCoordinator: owner + generation"]
    SESSION --> SCREEN["Screen/ViewModel scoped to session"]
    SCREEN --> REPO["NotesRepository read(owner, noteID)"]
    REPO --> LOCAL[("Local DB/cache scoped by owner")]
    REPO --> REMOTE["Network client / API"]
    REPO --> SCREEN
    SCREEN --> UI["Compose / SwiftUI / Views"]
    SESSION -->|"invalidate old generation"| SCREEN
~~~

### 7.1. Owner của dữ liệu không phải owner của màn hình

Ghi chú A-17 thuộc **account A**, dù màn hình đã bị hủy hoặc account hiện là B. Đừng đổi NoteSnapshot.ownerID thành B để “phù hợp state” sau switch; nếu cần hiển thị B, phải đọc Note B từ nguồn thuộc B. Repository giữ nguyên owner trên dữ liệu, còn presentation quyết định **có quyền phát snapshot đó ở phiên hiện hành hay không**.

### 7.2. Một repository instance dùng nhiều account có được không?

Có thể, nếu mọi thao tác truy cập đều nhận/kiểm accountID và không giữ một biến mutable currentAccount toàn cục khiến request cũ vô tình đọc token mới. Một giải pháp khác là tạo **account-scoped repository** khi mỗi phiên bắt đầu, hủy/giải phóng khi phiên hết hiệu lực. Cần đảm bảo shared cache, singleton API client, saved state và worker không vượt phạm vi.

### 7.3. Local DB vẫn cần lọc owner

~~~sql
SELECT id, owner_id, title, body, local_revision
FROM notes
WHERE owner_id = :owner_id AND id = :note_id
LIMIT 1;
~~~

Đừng chỉ lọc ở UI sau khi DAO đã trả tất cả ghi chú. Với dữ liệu nhạy cảm, **query từ đầu theo owner**, giữ namespace file/thumbnail phù hợp và áp access policy. Kiểm owner ở UI là defense-in-depth, không thay permission checks của server.

## 8. Một trạng thái màn hình phải gắn với phiên đã xác minh

### 8.1. Không chỉ có Loading, Success, Error

Một state object rõ ràng có thể mô tả:

~~~text
SignedOut
SwitchingAccount
Loading(ownerID, generation, noteID, requestID)
Ready(ownerID, generation, noteID, requestID, content)
Failed(ownerID, generation, noteID, requestID, errorCode)
~~~

Khi chuyển sang B, UI phát **Loading(B)** hoặc **SwitchingAccount** trước khi kết quả B về. Lỗi và spinner của A không còn được phép quyết định UI B. Thêm một trạng thái **NoLocalNote** nếu cần phân biệt chưa có ghi chú cục bộ với lỗi tải server.

### 8.2. Một vị trí phát state, một quy tắc chặn

Trước mọi lần đổi từ Loading sang Ready/Failed, so:

~~~text
if currentSession.accountID != request.accountID: reject
if currentSession.generation != request.generation: reject
if currentNoteID != request.noteID: reject
if activeRequestID != request.requestID: reject
if response.note.ownerID != request.accountID: reject
if response.note.id != request.noteID: reject
otherwise: publish under the current session owner
~~~

**Kiểm tra phải thực hiện ngay tại thời điểm publish, trên cùng event loop/actor hoặc trong critical section phù hợp.** Một kiểm tra trước khi gọi network không đủ: trong lúc await, tài khoản đã có thể đổi.

### 8.3. Bảo vệ lỗi và finally

Giả sử A đọc ghi chú bị HTTP 404 **sau khi đã chuyển B**. Callback lỗi A không được đặt **error=404** vào màn B. Tương tự, một khối finally của A không được đặt **isLoading=false** cho một yêu cầu B đang chờ. Cần gắn cả **content, error và loading completion** với cùng request identity.

## 9. Hủy tác vụ và kiểm lại identity là hai lớp phòng vệ

| Cơ chế | Điều làm được | Điều không bảo đảm |
|---|---|---|
| **Job.cancel() / Task.cancel()** | Báo yêu cầu ngừng cho coroutine/Task và các đoạn hỗ trợ cancellation | Mọi thư viện bên dưới dừng ngay; không có callback đã queue. |
| **flatMapLatest / collectLatest** | Hủy luồng công việc cũ khi identity đầu vào đổi | Một side effect đã ghi DB hoặc callback ngoài luồng tự bị rollback. |
| **SwiftUI .task(id:)** | SwiftUI hủy task cũ và tạo task mới khi id đổi | Task phụ tự tạo, thư viện không hợp tác hoặc commit từ actor khác luôn bị chặn. |
| **Request identity guard** | Lọc kết quả cũ trước khi publish | Bảo đảm backend không xử lý mutation đã gửi; cần auth/idempotency riêng. |
| **DB transaction/owner guard** | Ngăn ghi nhầm namespace hoặc update không đúng điều kiện | Tự quyết định dữ liệu remote nào mới hơn; vẫn cần version policy. |

### 9.1. Hủy khi nào?

Khi logout bắt đầu, nên **vô hiệu phiên cũ và che nội dung A ngay theo security policy**; sau đó hủy task, collector, navigation và các thao tác phù hợp. Bấm hủy network trước rồi mới clear UI có thể để A hiện trong khoảng chờ cleanup. Tách hành động **invalidate session** khỏi hoạt động I/O không được đảm bảo kết thúc ngay.

### 9.2. Khi A → B → A

Yêu cầu đọc A ở generation 7 phải bị từ chối ngay cả khi account hiện lại là A ở generation 9. Không reuse generation sau restart một cách gây lẫn với callback đang sống trong cùng process. Có thể dùng **session epoch/UUID** sinh mới cho mỗi phiên hoặc số monotonic được quản lý có chủ ý; token refresh không nhất thiết phải tăng epoch nếu không thay identity phiên theo chính sách.

## 10. Thiết kế test có lịch điều khiển, không dựa vào sleep

Một test dạng “bắt đầu request, sleep 100 ms, login B, sleep tiếp” phụ thuộc tốc độ CPU, thread scheduler và máy CI. Nó có thể vượt qua nhiều lần rồi trượt ngẫu nhiên, hoặc tệ hơn: test **không bao giờ thật sự khiến request A đến sau B**.

Thay vào đó, dùng **controllable fake** với hàng chờ:

~~~text
1. Gọi read(A, A-17) và giữ kết quả ở cổng Gate-A.
2. Assert A đang pending, UI thuộc A.
3. Thực hiện switch sang B, assert A được invalidate/clear.
4. Gọi read(B, B-05), giữ ở Gate-B.
5. Chủ động hoàn tất Gate-B; assert Ready(B, B-05).
6. Chủ động hoàn tất Gate-A dù đã nhận cancel.
7. Assert màn vẫn Ready(B, B-05), không có A content/error.
~~~

**Quan trọng:** fake của Gate-A cố tình cho callback chạy dù cancel đã được gọi. Đây là một bài test đối kháng hữu ích để chứng minh guard thực sự tồn tại. Một fake tự động loại callback khi cancel chỉ test hủy thành công, không test xử lý sự kiện đến muộn.

### 10.1. Kiểm cả trạng thái trung gian

Ngoài kết quả cuối, kiểm ngay sau switch rằng **không còn nội dung A**. Nếu ứng dụng chỉ xóa A khi GET B hoàn thành, vẫn có một khoảng thời gian lộ dữ liệu A dưới tài khoản B.

### 10.2. Kiểm cả lỗi đến muộn

Cho Gate-A trả **failure** sau khi B đã Ready. Assert B không có error của A. Tương tự, callback A hoàn tất không được kết thúc spinner khi B còn đang tải.

## 11. Thiết kế một test-double ở ranh giới nguồn đọc

Test không cần mạng thật để dựng race. Đặt interface đọc ghi chú ở repository:

~~~text
NoteReader.read(ownerID, noteID, callback) -> CancellationHandle

FakeNoteReader:
  pending:
    account-A/A-17 -> callback A + cancelledFlag
    account-B/B-05 -> callback B + cancelledFlag
  succeed(key, note): gọi callback thủ công
  fail(key, error): gọi callback thủ công
  cancel(key): chỉ ghi nhận, KHÔNG tự hủy callback
~~~

Để tách lỗi UI khỏi lỗi DB, thực hiện tối thiểu ba lớp test:

1. **Unit test coordinator/presenter** với fake callback và state assertions.
2. **Repository integration test** với Room/SwiftData/Core Data chứa ghi chú A/B thật trong database test.
3. **UI/navigation test** với Compose/Espresso/XCUITest để kiểm dữ liệu A không còn trên cây UI sau switch.

Các lớp test kiểm những invariant khác nhau. Test UI một mình khó buộc đúng thời điểm callback; test presenter một mình chưa chứng minh query SQL có owner filter.

## 12. Kotlin: coordinator chỉ chấp nhận kết quả của phiên hiện hành

Mẫu sau không phụ thuộc Android UI cụ thể, có thể được dùng trong ViewModel và kiểm thử thuần Kotlin. **Tất cả lệnh thay đổi trạng thái coordinator phải được gọi tuần tự trên một owner dispatcher**, thường là Main. Callback từ thư viện phải được đưa về cùng dispatcher thông qua **postToOwner** trước khi kiểm identity và phát state.

~~~kotlin
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import kotlinx.coroutines.flow.asStateFlow

data class SessionSnapshot(
    val accountID: String?,
    val generation: Long
)

data class NoteSnapshot(
    val id: String,
    val ownerID: String,
    val title: String,
    val body: String
)

data class ReadKey(
    val accountID: String,
    val generation: Long,
    val noteID: String,
    val requestID: Long
)

sealed interface NoteUi {
    data object SignedOut : NoteUi
    data class Loading(val key: ReadKey) : NoteUi
    data class Ready(
        val key: ReadKey,
        val note: NoteSnapshot
    ) : NoteUi
    data class Failed(
        val key: ReadKey,
        val errorCode: String
    ) : NoteUi
}

fun interface CancelHandle {
    fun cancel()
}

interface CallbackNoteReader {
    fun read(
        ownerID: String,
        noteID: String,
        callback: (Result<NoteSnapshot>) -> Unit
    ): CancelHandle
}

class NoteReadCoordinator(
    private val reader: CallbackNoteReader,
    private val postToOwner: (() -> Unit) -> Unit
) {
    private val mutable = MutableStateFlow<NoteUi>(NoteUi.SignedOut)
    val state: StateFlow<NoteUi> = mutable.asStateFlow()

    private var latestGeneration = Long.MIN_VALUE
    private var requestSequence = 0L
    private var session = SessionSnapshot(null, Long.MIN_VALUE)
    private var active: ReadKey? = null
    private var handle: CancelHandle? = null

    // Gọi khi session owner xác nhận một generation mới.
    fun applySession(next: SessionSnapshot, noteID: String?) {
        // Session event cũ/đến lặp không được khôi phục A.
        if (next.generation <= latestGeneration) return
        latestGeneration = next.generation

        handle?.cancel()
        handle = null
        active = null
        session = next
        mutable.value = NoteUi.SignedOut // Xóa content A trước load B

        if (next.accountID != null && noteID != null) {
            openNote(noteID)
        }
    }

    fun openNote(noteID: String) {
        val accountID = session.accountID ?: return
        handle?.cancel()
        handle = null

        val key = ReadKey(
            accountID = accountID,
            generation = session.generation,
            noteID = noteID,
            requestID = ++requestSequence
        )
        active = key
        mutable.value = NoteUi.Loading(key)

        val newHandle = reader.read(accountID, noteID) { result ->
            postToOwner { accept(key, result) }
        }
        if (active == key) handle = newHandle
        else newHandle.cancel()
    }

    private fun accept(
        key: ReadKey,
        result: Result<NoteSnapshot>
    ) {
        if (active != key) return
        if (session.accountID != key.accountID) return
        if (session.generation != key.generation) return

        result.fold(
            onSuccess = { note ->
                if (note.ownerID == key.accountID &&
                    note.id == key.noteID
                ) {
                    mutable.value = NoteUi.Ready(key, note)
                } else {
                    mutable.value = NoteUi.Failed(
                        key, errorCode = "WRONG_OWNER_OR_NOTE"
                    )
                }
            },
            onFailure = {
                mutable.value = NoteUi.Failed(
                    key, errorCode = "READ_FAILED"
                )
            }
        )
    }
}
~~~

### 12.1. Tại sao cần postToOwner?

Nếu callback HTTP/SQLite được gọi từ một background thread trong lúc Main thread đang đổi session, kiểm tra bằng các biến mutable không được đồng bộ có thể bị race. **postToOwner** đưa mọi thay đổi về một event loop/dispatcher sở hữu **session, active key và state**. Trong ứng dụng Android có thể thực hiện bằng một Main dispatcher/Handler; unit test có thể dùng executor tuần tự chạy ngay. Nếu xây coordinator đa thread, dùng một **Mutex/actor-like serial owner hoặc state synchronization** đúng thay vì chỉ thêm if.

### 12.2. Vì sao đổi phiên đặt SignedOut trước khi đọc B?

Đó là **clear boundary**: không có khoảng chờ GET B mà nội dung A vẫn được xem như thuộc B. Sản phẩm có thể dùng trạng thái Switching thay vì SignedOut để UX dễ hiểu hơn; điều quan trọng là xóa/ẩn dữ liệu nhạy cảm A ngay khi session A bị vô hiệu theo policy.

### 12.3. Sai lệch owner trong response phải bị chặn

Không tin một NoteSnapshot chỉ vì callback được gọi với key đúng. Nếu repository/cache trả note có **ownerID không khớp**, phải từ chối publish và phát lỗi an toàn cho request hiện hành. Phải điều tra lỗi nguồn/authorization; không chỉ thay ownerID trong dữ liệu để khiến so sánh thành công.

### 12.4. Một noteID giống nhau ở hai tài khoản

Test thêm account-A có note ID **42** và account-B cũng có note ID **42**. Coordinator không được cho rằng cùng noteID là cùng object; key có accountID và generation. Cache và DAO cũng phải dùng khóa hợp thành hoặc scope rõ.

## 13. Kotlin: fake callback cố ý không hợp tác với cancel

Đây là thành phần kiểm thử quan trọng nhất: **CancelHandle chỉ ghi nhận yêu cầu hủy**; callback vẫn có thể được gọi sau khi đã cancel, mô phỏng race của SDK/legacy adapter.

~~~kotlin
class ManualNoteReader : CallbackNoteReader {
    data class Pending(
        val ownerID: String,
        val noteID: String,
        val callback: (Result<NoteSnapshot>) -> Unit,
        var cancelRequested: Boolean = false
    )

    val pending = mutableListOf<Pending>()

    override fun read(
        ownerID: String,
        noteID: String,
        callback: (Result<NoteSnapshot>) -> Unit
    ): CancelHandle {
        val request = Pending(ownerID, noteID, callback)
        pending += request
        return CancelHandle {
            request.cancelRequested = true
            // Cố ý KHÔNG loại callback khỏi pending.
        }
    }

    fun succeed(note: NoteSnapshot) {
        val request = pending.single {
            it.ownerID == note.ownerID && it.noteID == note.id
        }
        request.callback(Result.success(note))
    }

    fun fail(ownerID: String, noteID: String) {
        val request = pending.single {
            it.ownerID == ownerID && it.noteID == noteID
        }
        request.callback(
            Result.failure(IllegalStateException("test-read-error"))
        )
    }
}
~~~

**Phạm vi fake:** ví dụ lưu mỗi cặp owner/noteID một request, đủ cho ca A-17 và B-05. Với test **hai lần load cùng một note**, dùng danh sách có requestID/index để giải phóng từng callback riêng; tránh dùng Pending.single khi có thể có nhiều request cùng owner/noteID. Không đưa exception test chứa nội dung ghi chú thật vào production log.

## 14. Kotlin/JUnit: kiểm thử B hoàn tất trước, A hoàn tất sau

Test chạy tuần tự, không cần sleep. Trong ví dụ, **postToOwner thực thi ngay** vì toàn bộ sự kiện được gọi trên cùng thread của unit test; code production phải đảm bảo chuyển về owner dispatcher.

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Assert.assertTrue
import org.junit.Test

class AccountSwitchReadTest {
    @Test
    fun oldAReadCannotOverwriteB() {
        val reader = ManualNoteReader()
        val subject = NoteReadCoordinator(reader) { action -> action() }

        subject.applySession(
            SessionSnapshot("account-A", 7), noteID = "A-17"
        )
        assertTrue(subject.state.value is NoteUi.Loading)

        subject.applySession(
            SessionSnapshot("account-B", 8), noteID = "B-05"
        )
        assertTrue(reader.pending[0].cancelRequested)
        val afterSwitch = subject.state.value as NoteUi.Loading
        assertEquals("account-B", afterSwitch.key.accountID)
        assertEquals("B-05", afterSwitch.key.noteID)

        reader.succeed(
            NoteSnapshot(
                id = "B-05",
                ownerID = "account-B",
                title = "Nhật ký cá nhân B",
                body = "Nội dung riêng B"
            )
        )
        val readyB = subject.state.value as NoteUi.Ready
        assertEquals("account-B", readyB.note.ownerID)
        assertEquals("Nội dung riêng B", readyB.note.body)

        // Callback A vẫn chạy dù đã nhận cancel.
        reader.succeed(
            NoteSnapshot(
                id = "A-17",
                ownerID = "account-A",
                title = "Lịch bảo trì A",
                body = "Nội dung riêng A"
            )
        )
        assertEquals(readyB, subject.state.value)
    }
}
~~~

Test này chứng minh hai tính chất: **A đã được yêu cầu hủy** và **dù A vẫn trả kết quả, màn B không bị ghi đè**. Nó không chỉ kiểm callback count. Nếu cố ý bỏ **toàn bộ guard về phiên/định danh** và phát theo quy tắc “callback đến cuối thắng”, test phải trượt khi A trả muộn. Để chứng minh **từng guard riêng lẻ** thực sự cần thiết, phải có ca chuyên biệt: A → B → A kiểm generation, hai lần đọc cùng note kiểm requestID, response sai owner kiểm note.ownerID.

### 14.1. Kiểm khi B vẫn đang Loading

Trong một test độc lập, giải phóng A trước khi B trả. Trạng thái phải tiếp tục **Loading(B)**, không chuyển sang Ready(A), Failed(A) hay SignedOut. Sau đó giải phóng B và kiểm Ready(B).

### 14.2. Kiểm lỗi của A đến sau B

Trong một test độc lập khác, hoàn tất B thành công, rồi gọi **reader.fail(account-A, A-17)**. Trạng thái phải vẫn Ready(B), không phát READ_FAILED lên màn B.

### 14.3. Kiểm A → B → A

Với generation **7 → 8 → 9**, hai phiên A đầu và cuối cùng là khác nhau. Request A/gen7 không được cập nhật màn A/gen9 dù trùng account và noteID. Fake cần phân biệt nhiều lượt đọc cùng ID bằng **requestID**, rồi thử phát callback request cũ sau khi request mới Ready.

## 15. Kotlin: kiểm soát StateFlow và lịch sự kiện trong unit test

Mẫu trên kiểm giá trị cuối của StateFlow ngay sau từng bước; như vậy đủ để chứng minh một số invariant trong reducer/coordinator đồng bộ. Nhưng với các emitter thật sự bất đồng bộ, một state **Ready(A)** có thể lóe lên trong một khoảng rất ngắn rồi bị thay bằng Ready(B) trước khi test kiểm giá trị cuối. Cần quan sát **toàn bộ chuỗi phát trạng thái** hoặc UI semantics ở một lớp test bổ sung.

### 15.1. Capture state transitions

Một fake presenter có thể nhận callback **onPublishedState**, ghi từng transition vào danh sách test. Hoặc dùng coroutine test collector với **test dispatcher** được điều khiển, đồng bộ collector trước khi phát event và kiểm từng emission. Chú ý **StateFlow có conflation**: collector chậm có thể không nhìn thấy mọi giá trị trung gian. Nếu yêu cầu audit từng event, một event recorder chuyên biệt tại commit boundary thích hợp hơn.

### 15.2. Test với runTest và StandardTestDispatcher

Khi ViewModel dùng **viewModelScope**, unit test cần một quy tắc cung cấp **Dispatchers.Main** thử nghiệm; có thể dùng **TestDispatcher** liên kết cùng TestCoroutineScheduler và các phương thức **runCurrent/advanceUntilIdle**. Tuy nhiên, một deferred chưa được resolve sẽ đứng yên mà không phải là timeout test. Không dùng **advanceUntilIdle** để ép network request mà fake cố ý giữ chưa hoàn tất tự thành công.

### 15.3. CancellationException không phải HTTP error

Trong Kotlin coroutines, không nuốt CancellationException vào nhánh hiển thị lỗi của B. Ví dụ:

~~~kotlin
import kotlinx.coroutines.CancellationException

suspend fun readWithCancellation(
    ownerID: String,
    noteID: String,
    source: suspend (String, String) -> NoteSnapshot
): Result<NoteSnapshot> {
    return try {
        Result.success(source(ownerID, noteID))
    } catch (cancel: CancellationException) {
        throw cancel // Giữ structured cancellation.
    } catch (failure: Exception) {
        Result.failure(failure)
    }
}
~~~

**Lưu ý:** hàm trên chỉ biểu diễn việc bảo toàn cancellation, chưa kiểm session generation. Caller phải kiểm owner/generation/requestID trước khi phát Result. Nếu không, tác vụ không hợp tác cancel vẫn có nguy cơ ghi kết quả muộn.

## 16. Android Room: kiểm owner ngay trong DAO, không chỉ sau khi nhận Flow

Với ghi chú ngoại tuyến, màn hình có thể quan sát **Room Flow** thay vì gọi API. Nếu account A và B dùng chung database, DAO nên lọc owner trực tiếp trong SQL:

~~~kotlin
import androidx.room.ColumnInfo
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Index
import androidx.room.PrimaryKey
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "notes",
    indices = [
        Index(value = ["owner_id", "updated_at_ms"])
    ]
)
data class NoteEntity(
    @PrimaryKey val id: String,
    @ColumnInfo(name = "owner_id") val ownerID: String,
    val title: String,
    val body: String,
    @ColumnInfo(name = "local_revision") val localRevision: Long,
    @ColumnInfo(name = "updated_at_ms") val updatedAtMs: Long
)

@Dao
interface NoteDao {
    @Query(
        """
        SELECT * FROM notes
        WHERE owner_id = :ownerID AND id = :noteID
        LIMIT 1
        """
    )
    fun observeNote(
        ownerID: String,
        noteID: String
    ): Flow<NoteEntity?>
}
~~~

### 16.1. Nếu noteID chỉ unique trong từng tài khoản

Entity trên dùng **id làm primary key toàn cục**. Nếu server cho phép account A và B cùng noteID **42**, schema này không lưu đồng thời hai hàng id=42. Một mô hình khác là **composite primary key (owner_id, id)**:

~~~kotlin
@Entity(
    tableName = "notes_scoped",
    primaryKeys = ["owner_id", "id"],
    indices = [Index(value = ["owner_id", "updated_at_ms"])]
)
data class ScopedNoteEntity(
    @ColumnInfo(name = "owner_id") val ownerID: String,
    val id: String,
    val title: String,
    val body: String,
    @ColumnInfo(name = "updated_at_ms") val updatedAtMs: Long
)
~~~

Hai mẫu Entity minh họa **hai lựa chọn schema độc lập**, không nên dùng đồng thời để quản lý cùng một tập note trong dự án thật. Khi khóa đã được thiết kế, các foreign key ảnh, tag và outbox phải phù hợp với định danh đó.

### 16.2. Test repository/DAO với DB thật

1. Insert ghi chú **(A, 42, Nội dung A)** và **(B, 42, Nội dung B)** vào database test dùng schema composite.
2. Quan sát **observeNote(A, 42)**; assert kết quả chỉ có A.
3. Chuyển session sang B, đổi subscription thành **observeNote(B, 42)**; assert kết quả chỉ có B.
4. Trong khi B đang quan sát, update row A; assert UI B không render nội dung A.
5. Kiểm constraints/migration và việc **xóa data cache A** không làm mất B nếu retention policy yêu cầu giữ B.

**Test với in-memory Room database** chứng minh query và mapping trong phạm vi đó. Nó không thay test restart/backup hoặc file encryption trên thiết bị thật. Đặt owner filter trong SQL giúp giảm rủi ro đọc dữ liệu sai từ đầu, nhưng presentation guard vẫn cần để chống collector/callback cũ.

## 17. Android Flow: đổi owner thì đổi nguồn quan sát

Trong một màn giữ cùng ViewModel nhưng accountID thay đổi, có thể dùng **flatMapLatest** trên SessionSnapshot để hủy collector cũ và quan sát query của B. Đồng thời, UI phải ẩn snapshot A ngay khi session đổi.

~~~kotlin
import kotlinx.coroutines.flow.Flow
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.flatMapLatest
import kotlinx.coroutines.flow.flowOf
import kotlinx.coroutines.flow.map

data class OpenNoteRoute(
    val accountID: String,
    val generation: Long,
    val noteID: String
)

fun observeCurrentNote(
    route: Flow<OpenNoteRoute?>,
    dao: NoteDao
): Flow<Pair<OpenNoteRoute?, NoteEntity?>> {
    return route.flatMapLatest { active ->
        if (active == null) {
            flowOf(null to null)
        } else {
            dao.observeNote(active.accountID, active.noteID)
                .map { note ->
                    active to note?.takeIf {
                        it.ownerID == active.accountID &&
                            it.id == active.noteID
                    }
                }
        }
    }
}
~~~

**Cảnh báo quan trọng:** flatMapLatest hủy luồng cũ ở mức coroutine, không là một **bức tường bảo mật atomically** nếu downstream có buffer hoặc UI vẫn giữ state A khi route đã đổi. Trạng thái phát từ observeCurrentNote có **route key** để tầng presentation/UI so với session hiện tại trước khi render. Nếu route A đến từ saved state cũ, repository không được tự coi nó là account hiện hành khi SessionCoordinator đã chuyển B.

### 17.1. Khi cùng noteID nhưng generation khác

flatMapLatest theo **OpenNoteRoute** gồm generation, nên route A/gen7 khác route A/gen9 dù trùng note ID. Điều này giúp tạo subscription mới theo phiên. Tuy nhiên, dữ liệu cache A theo policy vẫn có thể được đọc trong phiên A mới sau khi quyền được kiểm tra; generation không thay server authorization.

### 17.2. Lỗi query sau cancel

Nếu Flow gặp exception sau khi route đổi, không phát lỗi A vào B. Dùng **catch theo route** hoặc mapping state đã gắn route; khi nhận, kiểm route hiện hành. Không đặt một error global dùng chung mà bất kỳ coroutine nào cũng có thể ghi.

## 18. Android Compose: không để nội dung A lóe lên trong frame chuyển B

Ngay cả khi ViewModel sẽ reset state sau event chuyển phiên, **Compose có thể render một frame** trong lúc session B đã có nhưng StateFlow của note vẫn mang Ready(A). Để phòng vệ, UI so identity **trước khi render content**:

~~~kotlin
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun NoteDetailContent(
    session: SessionSnapshot,
    noteState: kotlinx.coroutines.flow.StateFlow<NoteUi>
) {
    val screen by noteState.collectAsStateWithLifecycle()
    val validForSession = when (val state = screen) {
        is NoteUi.Ready ->
            state.key.accountID == session.accountID &&
                state.key.generation == session.generation &&
                state.note.ownerID == session.accountID
        is NoteUi.Loading ->
            state.key.accountID == session.accountID &&
                state.key.generation == session.generation
        is NoteUi.Failed ->
            state.key.accountID == session.accountID &&
                state.key.generation == session.generation
        NoteUi.SignedOut -> session.accountID == null
    }

    if (!validForSession) {
        Text("Đang chuyển tài khoản…")
        return
    }

    when (val state = screen) {
        is NoteUi.Ready -> {
            Text(state.note.title)
            Text(state.note.body)
        }
        is NoteUi.Loading -> Text("Đang đọc ghi chú…")
        is NoteUi.Failed -> Text("Không thể đọc ghi chú")
        NoteUi.SignedOut -> Text("Chưa đăng nhập")
    }
}
~~~

**Lưu ý:** phần này giả định **session** truyền xuống là snapshot do SessionCoordinator xác nhận, không phải String owner tùy UI tự gán. Kiểm generation ở tầng render là **phòng vệ bổ sung**, không thay guard ở repository/presenter hoặc bảo vệ server. Khi logout được chấp nhận, navigation phải loại màn riêng tư khỏi back stack/snapshot theo chính sách.

### 18.1. Chọn key cho màn hình

Trên Compose, một vùng UI có thể được key theo **(accountID, sessionGeneration, noteID)** để tránh giữ **remember state** của A khi sang B; tuy nhiên các hiệu ứng mạng cần được quản lý bởi ViewModel/LaunchedEffect đúng key chứ không chạy trong body. Nếu dùng một LazyColumn nhiều note, key từng row phải ổn định theo **owner + noteID** nếu ID chỉ unique trong owner.

### 18.2. Test Compose nên tìm nội dung lộ ra, không chỉ spinner

Sau chuyển B, dùng Compose UI test:

- Assert node chứa **“Nội dung riêng A”** không tồn tại/không hiển thị theo semantics phù hợp.
- Assert B-05 hiển thị đúng sau khi fake cho B trả về.
- Sau khi fake giải phóng A, assert A vẫn không xuất hiện.
- Kiểm **back navigation**, dialog, search result, preview và accessibility text không giữ nội dung A.

Nếu nội dung nhạy cảm đã từng nằm trong UI trước logout, hệ điều hành còn có thể giữ **recent-app snapshot**; kiểm chính sách che UI/snapshot theo nền tảng cho dữ liệu có yêu cầu bảo vệ đặc biệt.

## 19. iOS: @MainActor và Task với session generation guard

Trên iOS, **Swift concurrency** có Task/cancellation và **MainActor** cho presentation state. Một Task có thể suspend tại await; trong lúc đó MainActor xử lý logout/login B. Khi Task A tiếp tục, nó phải kiểm key và cancellation trước khi cập nhật @Published state.

~~~swift
import Combine
import Foundation

struct SessionIdentity: Sendable {
    let accountID: String?
    let generation: Int
}

struct ReadIdentity: Hashable, Sendable {
    let accountID: String
    let generation: Int
    let noteID: String
    let requestID: Int
}

struct NoteValue: Sendable, Equatable {
    let id: String
    let ownerID: String
    let title: String
    let body: String
}

enum NoteViewState: Equatable {
    case signedOut
    case loading(ReadIdentity)
    case ready(ReadIdentity, NoteValue)
    case failed(ReadIdentity, String)
}

protocol NoteLoading: Sendable {
    func read(
        accountID: String,
        noteID: String
    ) async throws -> NoteValue
}

@MainActor
final class NoteViewModel: ObservableObject {
    @Published private(set) var state: NoteViewState = .signedOut

    private let source: any NoteLoading
    private var session = SessionIdentity(
        accountID: nil, generation: Int.min
    )
    private var currentKey: ReadIdentity?
    private var requestSequence = 0
    private var readTask: Task<Void, Never>?

    // Chỉ dùng trong test hoặc metrics an toàn; không đưa note body vào log.
    var onTransition: ((NoteViewState) -> Void)?
    var onStaleResult: ((ReadIdentity) -> Void)?

    init(source: any NoteLoading) {
        self.source = source
    }

    func switchSession(
        _ next: SessionIdentity,
        noteID: String?
    ) {
        guard next.generation > session.generation else { return }
        readTask?.cancel()
        readTask = nil
        currentKey = nil
        session = next
        publish(.signedOut) // Không để content A dưới phiên B.

        if let accountID = next.accountID, let noteID {
            startRead(
                accountID: accountID,
                noteID: noteID,
                generation: next.generation
            )
        }
    }

    func openNote(_ noteID: String) {
        guard let accountID = session.accountID else { return }
        readTask?.cancel()
        startRead(
            accountID: accountID,
            noteID: noteID,
            generation: session.generation
        )
    }

    func activateRoute(
        session next: SessionIdentity,
        noteID: String?
    ) {
        if next.generation > session.generation {
            switchSession(next, noteID: noteID)
            return
        }
        guard next.generation == session.generation,
              next.accountID == session.accountID else {
            return
        }
        if let noteID, currentKey?.noteID != noteID {
            openNote(noteID)
        }
    }

    private func startRead(
        accountID: String,
        noteID: String,
        generation: Int
    ) {
        requestSequence += 1
        let key = ReadIdentity(
            accountID: accountID,
            generation: generation,
            noteID: noteID,
            requestID: requestSequence
        )
        currentKey = key
        publish(.loading(key))

        readTask = Task {
            do {
                let note = try await source.read(
                    accountID: accountID, noteID: noteID
                )
                guard !Task.isCancelled,
                      currentKey == key,
                      session.accountID == accountID,
                      session.generation == generation
                else {
                    onStaleResult?(key)
                    return
                }
                guard note.ownerID == accountID &&
                      note.id == noteID else {
                    publish(.failed(key, "WRONG_OWNER_OR_NOTE"))
                    return
                }
                publish(.ready(key, note))
            } catch is CancellationError {
                // Hủy là lifecycle event, không phát lỗi vào UI B.
            } catch {
                guard !Task.isCancelled,
                      currentKey == key,
                      session.accountID == accountID,
                      session.generation == generation
                else {
                    onStaleResult?(key)
                    return
                }
                publish(.failed(key, "READ_FAILED"))
            }
        }
    }

    private func publish(_ next: NoteViewState) {
        state = next
        onTransition?(next)
    }
}
~~~

### 19.1. Actor isolation không tự loại sự kiện cũ

MainActor tuần tự hóa việc cập nhật các thuộc tính của ViewModel trong ví dụ, nhưng **await cho phép actor xử lý lệnh mới trong lúc Task A chờ**. Khi A tiếp tục, nếu bỏ phần guard, dù code chạy trên MainActor nó vẫn có thể ghi đè Ready(B). **Actor isolation giải quyết data race ở bộ nhớ, không tự giải quyết logical race về phiên.**

### 19.2. Thông điệp lỗi cũng có owner

Nhánh catch khác CancellationError chỉ phát Failed nếu key còn hiện hành. Một lỗi network cũ từ A không được kích hoạt alert/toast cho B. Nếu source trả note sai owner trong phiên B, phát lỗi an toàn cho request B, không render note sai rồi “sửa owner”.

### 19.3. Task thường không sống bền qua process death

Task ở đây có lifetime của presentation owner và được hủy khi session đổi. Nó không phải hàng đợi lưu/đồng bộ bền vững. Ghi chú đã được lưu local phải do repository/database quản lý; tác vụ nền dài cần cơ chế hệ điều hành thích hợp thay vì tin vào một Task do view tạo.

## 20. iOS: fake async/await vẫn có thể trả kết quả sau cancel

Một fake dựa trên **CheckedContinuation** cho phép chủ động chặn read A/B. Cancellation của Task đang await **không tự resume continuation** nếu fake không cài cancellation handler; vì thế fake có thể chủ động trả A sau khi Task đã bị cancel. Đây là **mô phỏng có chủ đích** để thử guard.

~~~swift
import Foundation

actor GatedNoteSource: NoteLoading {
    private var pending: [
        String: CheckedContinuation<NoteValue, Error>
    ] = [:]
    private var waiters: [
        String: CheckedContinuation<Void, Never>
    ] = [:]

    private func key(_ ownerID: String, _ noteID: String) -> String {
        ownerID + "|" + noteID
    }

    func read(
        accountID: String,
        noteID: String
    ) async throws -> NoteValue {
        let requestKey = key(accountID, noteID)
        return try await withCheckedThrowingContinuation { continuation in
            pending[requestKey] = continuation
            waiters.removeValue(forKey: requestKey)?.resume()
        }
    }

    func waitUntilStarted(
        ownerID: String,
        noteID: String
    ) async {
        let requestKey = key(ownerID, noteID)
        if pending[requestKey] != nil { return }
        await withCheckedContinuation { continuation in
            waiters[requestKey] = continuation
        }
    }

    func complete(_ note: NoteValue) {
        let requestKey = key(note.ownerID, note.id)
        pending.removeValue(forKey: requestKey)?
            .resume(returning: note)
    }
}
~~~

**Điều kiện:** một request đồng thời cho mỗi cặp owner/noteID. Đối với test A → B → A, nên khóa fake bằng **requestID** để không ghi đè pending continuation của A cũ. Một **CheckedContinuation phải được resume đúng một lần**; nếu test thoát sớm mà không resume các continuation, đây là lỗi test harness. Trong sản phẩm thật, dùng withTaskCancellationHandler ở adapter thích hợp và bảo đảm callback/cancellation không resume hai lần.

### 20.1. Vì sao fake không cần delay?

Hàm **waitUntilStarted** giúp test xác nhận chính xác request đã được đăng ký vào pending trước khi switch hoặc complete. Test không cần chờ 50/100 ms và không phụ thuộc thiết bị nhanh/chậm. Khi fake complete B, ViewModel tiếp tục và phát state B; sau đó fake complete A để thử sự kiện cũ.

### 20.2. Không sử dụng continuation trong production như một queue tùy tiện

Đây là test double. Trong ứng dụng thật, URLSession có APIs async và cancellation behavior của nó; nếu bridge một callback API cũ sang Swift concurrency, phải xử lý **exactly-once resume**, race giữa callback và cancellation và cleanup tài nguyên.

## 21. XCTest: chứng minh kết quả A đã tới nhưng không được phát lên B

Mẫu async test dùng hai expectation để biết chính xác **B đã Ready** và **A đã bị loại**. Sau khi giải phóng A, không chỉ đọc state ngay lập tức; test chờ hook onStaleResult để bảo đảm Task A đã thật sự xử lý kết quả muộn.

~~~swift
import XCTest

@MainActor
final class AccountSwitchTests: XCTestCase {
    func testLateAResultDoesNotOverwriteB() async {
        let source = GatedNoteSource()
        let subject = NoteViewModel(source: source)

        let bReady = expectation(description: "B Ready")
        let aDiscarded = expectation(description: "A discarded")
        subject.onTransition = { state in
            if case let .ready(key, note) = state,
               key.accountID == "account-B",
               note.id == "B-05" {
                bReady.fulfill()
            }
        }
        subject.onStaleResult = { key in
            if key.accountID == "account-A" {
                aDiscarded.fulfill()
            }
        }

        subject.switchSession(
            SessionIdentity(accountID: "account-A", generation: 7),
            noteID: "A-17"
        )
        await source.waitUntilStarted(
            ownerID: "account-A", noteID: "A-17"
        )
        subject.switchSession(
            SessionIdentity(accountID: "account-B", generation: 8),
            noteID: "B-05"
        )
        await source.waitUntilStarted(
            ownerID: "account-B", noteID: "B-05"
        )

        await source.complete(NoteValue(
            id: "B-05",
            ownerID: "account-B",
            title: "Nhật ký cá nhân B",
            body: "Nội dung riêng B"
        ))
        await fulfillment(of: [bReady], timeout: 3)

        await source.complete(NoteValue(
            id: "A-17",
            ownerID: "account-A",
            title: "Lịch bảo trì A",
            body: "Nội dung riêng A"
        ))
        await fulfillment(of: [aDiscarded], timeout: 3)

        guard case let .ready(key, note) = subject.state else {
            XCTFail("B phải vẫn ở trạng thái Ready")
            return
        }
        XCTAssertEqual(key.accountID, "account-B")
        XCTAssertEqual(note.id, "B-05")
        XCTAssertEqual(note.body, "Nội dung riêng B")
    }
}
~~~

**Ghi chú về toolchain:** các API XCTest async/@MainActor và cách fulfillment hỗ trợ actor isolation phụ thuộc phiên bản Xcode/XCTest sử dụng. Ví dụ minh họa **kỹ thuật chặn và giải phóng sự kiện có xác nhận**; chỉnh test harness theo bộ SDK thực tế. Không dựa trên một Task.yield đơn lẻ để giả định A đã hoàn tất, vì yield không phải một barrier bảo đảm callback được xử lý.

### 21.1. Kiểm cả history của state

Trong một phiên bản test mở rộng, subject.onTransition lưu các cặp (generation, ownerID) sau thời điểm switch sang B. Assert **không có Ready/Failed của A** sau marker chuyển phiên. Callback A có thể đến rồi bị loại; test vẫn chứng minh **không có emission sai**.

### 21.2. Test callback lỗi của A

GatedNoteSource có thể thêm phương thức completeFailure(ownerID, noteID, Error) để resume continuation bằng **throwing**. Sau khi B Ready, phát lỗi A và assert không có Failed(A), alert hay snackbar B. Cần bảo đảm mỗi continuation chỉ resume một lần.

## 22. SwiftUI: .task(id:) hữu ích nhưng render guard vẫn cần

Trong SwiftUI, view có thể có tác vụ load theo identity. Khi **id của .task** đổi, SwiftUI xử lý hủy task cũ; tuy nhiên nếu ViewModel tự quản lý một Task khác hoặc một callback không tuân hủy, phải kiểm owner/generation. Một render guard còn ngăn frame giữ nội dung A trong lúc session đã đổi.

~~~swift
import SwiftUI

struct AccountNoteView: View {
    let session: SessionIdentity
    let noteID: String
    @ObservedObject var model: NoteViewModel

    private var taskIdentity: String {
        (session.accountID ?? "signed-out") +
        ":" + String(session.generation) + ":" + noteID
    }

    var body: some View {
        Group {
            switch model.state {
            case let .ready(key, note)
                where key.accountID == session.accountID &&
                      key.generation == session.generation &&
                      key.noteID == noteID &&
                      note.ownerID == session.accountID:
                VStack {
                    Text(note.title)
                    Text(note.body)
                }

            case let .loading(key)
                where key.accountID == session.accountID &&
                      key.generation == session.generation &&
                      key.noteID == noteID:
                ProgressView("Đang tải ghi chú")

            case let .failed(key, _)
                where key.accountID == session.accountID &&
                      key.generation == session.generation &&
                      key.noteID == noteID:
                Text("Không thể đọc ghi chú")

            default:
                Text("Đang chuyển tài khoản")
            }
        }
        .task(id: taskIdentity) {
            model.activateRoute(session: session, noteID: noteID)
        }
    }
}
~~~

**Giới hạn của snippet:** model được inject từ parent; phương thức **activateRoute** xử lý cả khi account generation đổi và khi chỉ đổi noteID trong cùng phiên. Khi view biến mất, phải có owner/lifecycle policy hủy read nếu không còn người quan sát; .task(id:) trong mẫu chỉ kích hoạt route, không trực tiếp await readTask con của ViewModel nên việc hủy task SwiftUI không tự thay thế cancellation do ViewModel quản lý. Với yêu cầu chống chớp dữ liệu nhạy cảm, parent phải cung cấp **session đã xác minh** và render guard là lớp cuối.

### 22.1. UIKit và Android Views cũng gặp cùng vấn đề

Trong UIViewController hoặc Fragment, callback async không được set trực tiếp **textView.text** khi controller đã tái sử dụng hoặc đổi owner. Kiểm **session generation + note identity** trước khi thao tác View; dùng lifecycle cancellation, detach observer, không giữ reference tới View đã bị giải phóng.

## 23. SwiftData và Core Data: kiểm thử nguồn đọc cục bộ theo account

Ghi chú có thể được đọc từ database, không phải chỉ HTTP. **Chuyển tài khoản giữa hai lần fetch** vẫn tạo race logic, nhất là khi background context/actor thực hiện truy vấn và trả kết quả sau khi UI đã thay session.

### 23.1. SwiftData model tách owner khỏi local ID

~~~swift
import Foundation
import SwiftData

@Model
final class NotebookRecord {
    @Attribute(.unique) var storageID: String
    var ownerID: String
    var noteID: String
    var title: String
    var body: String
    var updatedAt: Date

    init(
        storageID: String,
        ownerID: String,
        noteID: String,
        title: String,
        body: String
    ) {
        self.storageID = storageID
        self.ownerID = ownerID
        self.noteID = noteID
        self.title = title
        self.body = body
        self.updatedAt = Date()
    }
}
~~~

**storageID** là primary identity cục bộ được tạo độc lập. Hai account có thể cùng noteID **42** mà vẫn có storageID khác nhau. Không giả định SwiftData tự tạo composite unique cho (ownerID, noteID) bằng hai thuộc tính chỉ vì chúng được lưu cạnh nhau; nếu business rule yêu cầu unique trong owner, repository/schema/SDK phải kiểm constraint phù hợp.

### 23.2. FetchDescriptor có owner predicate

~~~swift
import Foundation
import SwiftData

@MainActor
func loadScopedNote(
    context: ModelContext,
    ownerID: String,
    noteID: String
) throws -> NotebookRecord? {
    let scopedOwner = ownerID
    let scopedNoteID = noteID
    var request = FetchDescriptor<NotebookRecord>(
        predicate: #Predicate { record in
            record.ownerID == scopedOwner &&
            record.noteID == scopedNoteID
        }
    )
    request.fetchLimit = 1
    return try context.fetch(request).first
}
~~~

Đây là mẫu **@MainActor** với ModelContext do UI actor sở hữu; nếu query chạy trong ModelActor/background context, cần tuân thủ đúng actor ownership. Chỉ đọc được bản ghi A trong context không có nghĩa vẫn được phát nó sau session switch; ngay trước cập nhật ViewModel/UI, so **owner/generation/route** như ví dụ ở mục 19.

### 23.3. Core Data dùng context.perform và object ID

Với Core Data, test một background fetch kéo dài rồi trả sau khi B được chọn. Query phải có **ownerID predicate**; không truyền NSManagedObject từ background context sang Main UI context một cách tùy ý.

~~~swift
import CoreData
import Foundation

func fetchNoteInContext(
    context: NSManagedObjectContext,
    ownerID: String,
    noteID: String
) async throws -> NSManagedObjectID? {
    try await context.perform {
        let request = NSFetchRequest<NSManagedObject>(
            entityName: "Notebook"
        )
        request.predicate = NSPredicate(
            format: "ownerID == %@ AND noteID == %@",
            ownerID, noteID
        )
        request.fetchLimit = 1
        return try context.fetch(request).first?.objectID
    }
}
~~~

**Giả định:** model Core Data có entity **Notebook** và các field ownerID/noteID. Caller có thể nhận NSManagedObjectID rồi fetch lại trong context đích, **nhưng vẫn phải kiểm owner/generation và session policy trước khi phát nội dung**. Object ID chỉ giúp tham chiếu identity qua context, không phải quyền truy cập. Khi dùng @Query/FetchedResults để quan sát lâu dài, hủy observation cũ và đổi predicate theo owner.

### 23.4. In-memory DB test và persistent DB test

- **In-memory integration test**: nhanh, xác minh mapping/query/owner predicate cho A và B.
- **Persistent test store**: xác minh dữ liệu tồn tại sau context recreation/process restart và cleanup theo account.
- **Conflict/lifecycle test**: actor/context query A được giữ, session B được chọn, A fetch được release; không publish A.
- **Migration test**: đổi schema nhưng owner field/index/relationship vẫn đúng với dữ liệu cũ.

Đừng cho rằng vì SwiftData/Core Data xử lý object graph mà một Task cũ không thể trở lại màn hình sau await.

## 24. Kiểm thử repository: remote A không được ghi vào local namespace B

Màn hình B có thể được bảo vệ bởi render guard, nhưng nếu tầng repository vô tình **ghi dữ liệu A vào hàng B** trước khi UI query, đây là lỗi bền vững hơn. Sau đó người dùng mở lại B vẫn có thể thấy A, kể cả các callback cũ không còn.

### 24.1. Sai lầm phổ biến

~~~text
fun onRemoteNoteLoaded(dto):
    database.notes.update(
        id = currentSelectedNoteID,
        owner = currentAccountID,
        body = dto.body
    )
~~~

Giả sử request A tạo ra DTO nhưng lúc callback chạy **currentAccountID đã là B**. Code ghi body A vào B. Không dùng một biến mutable currentAccount cho một request đã bắt đầu trong phiên khác.

### 24.2. Cách giữ ngữ cảnh trong command

~~~text
RemoteReadContext:
    originOwner = A
    originGeneration = 7
    originNoteID = A-17
    requestID = req-101

Before write:
    verify response owner/ID against request origin
    verify session policy still permits committing this result
    verify target DB namespace is owner A, never owner B
    compare serverVersion/localRevision to avoid stale overwrites
    commit conditionally or discard
~~~

**Lựa chọn policy:** một hệ thống có thể cho phép response A hoàn tất và cập nhật **cache A riêng** sau khi user logout, miễn là quyền riêng tư và phiên được bảo đảm; một hệ thống nghiêm ngặt có thể discard toàn bộ kết quả A sau logout. Không có policy nào được phép **rewrite owner từ A thành B**. Với dữ liệu nhạy cảm hoặc revoke, thường nên discard remote result của phiên đã mất hiệu lực.

### 24.3. Kiểm tại ranh giới transaction

Nếu sessionGeneration được kiểm **trước** một thao tác await/file I/O dài, account có thể thay đổi trước khi DB commit. Cần kiểm **gần điểm commit nhất có thể** dưới một cơ chế đồng bộ thực sự. Không tuyên bố kiểm một biến của ViewModel trước network là atomic với transaction DB.

Một repository có thể giữ **SessionEpoch** trong session owner và cung cấp commit gate, hoặc tổ chức mọi session mutation và DB write qua một serial actor/dispatcher. Nếu nhiều process/worker ghi chung database, cần cross-process strategy hoặc ràng buộc khóa/transaction trên dữ liệu chính. **Không có một if đơn giản biến một hành động phân tán thành giao dịch nguyên tử.**

### 24.4. Stale result trong cùng tài khoản

Ngay cả A vẫn đăng nhập, hai request A-17 R1 và R2 có thể trả ngược thứ tự. **Request ID/route generation** giúp tránh stale UI, còn **serverVersion/ETag hoặc localRevision** quyết định có được thay database row hay không. Không dùng **last callback wins** để merge remote data.

## 25. Kiểm thử cache, tìm kiếm và ảnh đính kèm

Một bug lộ ghi chú không nhất thiết xảy ra ở màn chi tiết. Nhiều lớp cache có thể giữ dữ liệu A khi B đã đăng nhập:

| Thành phần | Trường hợp lỗi | Kiểm thử |
|---|---|---|
| **Memory cache theo noteID** | A và B cùng noteID 42 | Cache key phải gồm owner/tenant; B đọc đúng B. |
| **Disk cache bản nháp** | Restore editor snapshot A trong màn B | Draft store scoped theo owner, session guard. |
| **FTS/search index** | Kết quả tìm ghi chú A hiện ở B | Query/index có owner filter, cleanup đúng policy. |
| **Recent notes widget** | Widget còn title A sau logout | Invalidate/redact widget/tile/shortcut. |
| **Thumbnail cache** | Ảnh A lóe lên trong row B | Key owner+attachmentID, clear/recreate đúng scope. |
| **Navigation arguments** | Back stack chứa route A | Reset navigation stack khi logout theo policy. |
| **State restoration** | SavedState/SceneStorage giữ note A | Không khôi phục private content trái session; chỉ lưu ID theo policy. |
| **Notification deep link** | Notification A mở sau B login | Revalidate account/permission, không mở nhầm A. |
| **Clipboard/share sheet** | Nội dung A từ tác vụ trước còn chờ share | Kiểm session trước khi share, cảnh báo/clear theo khả năng OS. |

### 25.1. Test “cùng ID, khác owner” có sức phát hiện cao

Nếu ID luôn có prefix A/B trong test, một cache key sai chỉ dùng noteID có thể tình cờ không bị phát hiện. Thêm dữ liệu:

~~~text
Account A, noteID=42, body="A PRIVATE"
Account B, noteID=42, body="B PRIVATE"
~~~

Chuyển A → B khi request/cache A bị giữ. Assert B chỉ thấy B PRIVATE. Đây là test cố ý làm **collision trên ID**, hữu ích hơn nhiều so với chỉ test A-17/B-05 khác nhau.

### 25.2. Không dùng cache invalidation như lớp bảo mật duy nhất

Clear memory cache khi logout là một bước tốt, nhưng callback cũ có thể **ghi lại** cache A sau khi clear. Cần kiểm owner ở **cache lookup, cache write và UI publish**. Nếu dùng cache HTTP từ cùng endpoint nhưng khác Authorization, phải xác minh chính sách cache partition và header/Cache-Control để không trả body giữa account.

## 26. Đăng xuất, đăng nhập lại và trạng thái phiên

Một quy trình chuyển tài khoản có thể được mô hình hóa:

~~~mermaid
stateDiagram-v2
    [*] --> SignedInA
    SignedInA --> Switching: User chooses account B
    Switching --> SignedOut: Invalidate A, clear private UI
    SignedOut --> AuthenticatingB: Start login B
    AuthenticatingB --> SignedInB: B authenticated, generation advances
    AuthenticatingB --> SignedOut: B authentication fails/cancelled
    SignedInB --> Switching: Switch again
~~~

**Không nâng generation bằng logic tùy View.** SessionCoordinator phải là nơi phát trạng thái phiên được xác minh. UI chỉ phản ánh. Khi logout A và login B, ít nhất có một ranh giới clear content; nếu login B thất bại, không tự xuất lại nội dung A dưới màn đăng nhập.

### 26.1. Session generation qua restart

Sau process death, không còn Task A cũ trong RAM; tuy nhiên saved navigation/session metadata có thể được phục hồi. Generation trong cùng process phải không tái sử dụng cho Task đang sống; qua cold restart cần session identity mới hoặc một quy tắc restore đã được bảo mật. **Đừng coi savedState chứa ownerID là bằng chứng xác thực B.**

### 26.2. Token refresh và cùng tài khoản

Access token được làm mới không nhất thiết phải đổi account hoặc session generation nếu thực sự vẫn là cùng phiên logic; quyết định theo SessionCoordinator policy. Nhưng nếu reauthentication làm thay quyền, issuer, tenant hoặc phiên security, cần vô hiệu các request không còn hợp lệ. Test **A → A sau reauth** có thể phát hiện request cũ được chấp nhận sai dù accountID không đổi.

### 26.3. Ghi chú chưa đồng bộ khi A logout

Nếu A có bản nháp đã lưu offline, logout không tự chứng minh phải xóa nó; retention/encryption policy quyết định giữ hay xóa. Dù giữ, **B không được thấy hoặc đồng bộ nháp A bằng token B**. Test tách hai ý: **không lộ** và **không mất dữ liệu đã cam kết khi chính sách cho phép giữ**.

## 27. Tác vụ nền của A khi B trở thành tài khoản hiện hành

Đọc ghi chú có thể gắn với screen, nhưng tải xuống ghi chú ngoại tuyến, lập chỉ mục và đồng bộ outbox có thể kéo dài hơn màn hình. Khi account switch xảy ra, phải định nghĩa **task nào được hủy, task nào có thể hoàn tất trong namespace A, và task nào phải chờ xác thực lại**.

| Loại task | Mặc định hợp lý để xem xét | Rủi ro cần test |
|---|---|---|
| **GET note phục vụ màn A** | Cancel/invalidate ngay | Callback A cập nhật UI B. |
| **Room/SwiftData live observation A** | Dừng observer của màn A | Collector A tiếp tục phát khi B được chọn. |
| **Tải nội dung offline cho A** | Dừng hoặc chỉ ghi cache A nếu policy cho phép | Kết quả A ghi vào DB B. |
| **Upload bản nháp A** | Chờ credential đúng owner, tiếp tục hay dừng theo policy | Dùng token B để gửi bản nháp A. |
| **Index nội dung A** | Cô lập index theo owner, có thể dừng | Kết quả search của B trả dữ liệu A. |
| **Xóa/thu hồi token A** | Tiếp tục cleanup an toàn theo contract | Xóa nhầm token hoặc cache B. |
| **Thumbnail generation** | Hủy hoặc chỉ ghi cache A | Hình A được bind vào row B. |

### 27.1. Android WorkManager không phụ thuộc một ViewModel

Nếu một WorkManager Worker đang đọc note A và session đổi sang B, **worker không được đọc currentAccessToken từ một biến singleton rồi mặc định đó là token của thao tác A**. Work request có thể lưu **account identifier/operation ID không nhạy cảm**, lấy credential từ session owner/vault cho đúng account, và dừng/hoãn nếu A không còn được phép. Không đặt access/refresh token trực tiếp vào WorkManager inputData.

**Unique work** giúp tránh một số lượt enqueue trùng, nhưng không tự phân quyền account hoặc ngăn mọi duplicate nghiệp vụ. Với outbox, operationID bền vững và idempotency backend vẫn cần thiết.

### 27.2. iOS BGTaskScheduler/URLSession không thay chính sách session

Trên iOS, **Task thông thường không được bảo đảm sống qua app termination**. Với background URLSession/BGTaskScheduler, kết quả có thể trở lại khi một scene khác đang hoạt động hoặc người dùng đã đổi account. Delegate/callback vẫn phải mang **owner/operation identity** và cập nhật đúng local namespace. Khi token trong Keychain không sẵn do máy khóa, xử lý trạng thái chờ/reauth theo chính sách, không dùng token của account mới.

### 27.3. Đọc local trước khi có mạng

Đối với một note đã lưu offline, một request đọc từ DB có thể hoàn thành sau switch vì thread bị bận hoặc cần giải mã file. Việc dữ liệu không qua network **không loại bỏ logical race**. Test fake nên có cả **local-read pending** và **remote-read pending**, cùng assertion không phát A trong UI B.

## 28. Lifecycle, nhiều cửa sổ và khôi phục trạng thái

### 28.1. Android Activity/Fragment

Trong Fragment, collect Flow gắn với **viewLifecycleOwner** và repeatOnLifecycle thay vì lifecycle của Fragment nếu observer cập nhật View. Khi onDestroyView, hủy listener/collector của view cũ. Nhưng điều này không tự ngăn một callback từ repository global đi vào state sau khi account đổi: identity guard vẫn cần.

Trên Android, việc đổi cấu hình có thể tái tạo Activity/Fragment, trong khi ViewModel còn tồn tại. Test **rotate screen ngay sau switch** và **process death** để kiểm state được dựng lại từ session đã xác thực + local DB, không từ một Bundle cũ chứa nội dung A.

### 28.2. iOS SwiftUI và nhiều scene

SwiftUI có thể tạo lại View, thay đổi identity, hoặc chạy .task nhiều lần theo vòng đời. Các scene/window có thể cùng tồn tại. Nếu sản phẩm chỉ cho phép **một account hiện hành cho toàn ứng dụng**, khi đổi B thì mọi scene hiển thị A phải được khóa/ẩn. Nếu sản phẩm hỗ trợ **mỗi scene một account riêng**, session owner phải được scope theo scene, không dùng biến global gây lẫn dữ liệu.

### 28.3. Deep link và notification

Một thông báo cũ mở note A-17 sau khi B đăng nhập không có nghĩa ứng dụng được tự lấy ghi chú A. Luồng deep link phải **xác minh account, session generation, note ownership và quyền server** rồi điều hướng hoặc yêu cầu switch/reauth. Test click notification A sau login B không hiện nội dung A dưới B.

### 28.4. Snapshot ứng dụng và màn recent apps

Xóa Text khỏi ViewModel chưa chắc đã thay ảnh snapshot từng được OS tạo trước logout. Với ghi chú nhạy cảm, đánh giá **privacy overlay**, chính sách capture và cách OS lưu app switcher snapshot theo nền tảng. Không tự khẳng định một API chặn screenshot sẽ bảo vệ mọi nơi hoặc mọi phiên bản OS.

## 29. Hợp đồng xác thực, quyền và token khi switching

**Read A trước logout** có thể đã được backend chấp thuận. Vấn đề không phải bắt backend phủ nhận lịch sử request đó, mà là **client không được dùng kết quả đó trong bối cảnh B**. Đồng thời:

1. Access token A chỉ được gắn với request đã được tạo cho A; không dùng token B để retry request A sau 401.
2. Refresh token A không nằm trong UI state, log hoặc read cache.
3. Session B được xác minh đầy đủ trước khi phát dữ liệu riêng tư B; ownerID từ deep link không phải chứng cứ đăng nhập.
4. Backend kiểm authorization cho **mỗi request**, không dựa vào owner filter ở client.
5. Khi logout offline, app có thể vô hiệu local session A ngay nhưng **không được tự tuyên bố backend revocation đã thành công**.
6. Nếu server vừa thu hồi quyền A, local cache A phải được xử lý theo chính sách access/retention; app không cho B dùng quyền cache A.

### 29.1. Reauthentication cùng account

Sau logout A rồi login lại A, **session generation phải mới**. Kết quả đọc A-17 từ phiên A cũ không được tự chấp nhận vì chuỗi accountID vẫn trùng. Điều này đặc biệt quan trọng khi user đổi tổ chức, role hoặc server issuer, nhưng ID người dùng không thay đổi.

### 29.2. Không ghi token hoặc body vào telemetry

Race test dễ cần log thứ tự sự kiện. Chỉ log dữ liệu **định danh giả hoặc đã giảm nhạy cảm**:

~~~text
seq=101 event=read-start ownerHash=A request=17 generation=7
seq=102 event=session-invalidated generation=7
seq=103 event=session-activated ownerHash=B generation=8
seq=104 event=read-complete request=18 generation=8 accepted=true
seq=105 event=read-complete request=17 generation=7 accepted=false
~~~

**Không log body, token, tiêu đề riêng tư, email thật**. Trong hệ thống thật, ngay cả account hash/operationID có thể là dữ liệu có thể liên hệ người dùng, phải áp telemetry retention và access control phù hợp. Test nên dùng token/ID giả có khả năng kiểm được mà không chứa secret.

## 30. Thiết kế bộ test theo tầng và nguồn đọc

Không phải mọi ca đều cần E2E test. Một bộ test có cấu trúc giúp tìm lỗi nhanh:

| Tầng | Điều được chứng minh | Không thể kết luận từ tầng này |
|---|---|---|
| **Pure coordinator/JUnit** | Guard theo account/gen/note/request; lỗi muộn bị lọc | SQL owner predicate đúng trên thiết bị. |
| **Coroutine/async test** | Cancellation, Task reentrancy và lịch điều phối | App recent snapshot, OS storage policy. |
| **Repository integration** | Remote response được merge/khước từ đúng namespace | UI đã che A ngay tại thời điểm switch. |
| **Room integration** | DAO/Flow trả đúng owner và không phát row khác | SwiftData/Core Data có cùng semantics. |
| **SwiftData/Core Data XCTest** | FetchPredicate/context owner, lifecycle các query | Backend thực đã revoke token. |
| **Compose UI/Espresso** | Semantics/cây View không hiển thị A trong B | Background worker không sync A bằng B. |
| **XCUITest** | Điều hướng/scene/UI không lộ A | Một network callback đã bị cancel ở backend. |
| **Backend contract test** | GET/401, audience, tenant, token scope | UI client không có stale callback bug. |
| **Device test** | Process death, app switcher, lock, offline/online | Mọi tổ hợp scheduling của người dùng thực. |

### 30.1. Bố trí đầu vào tách biệt

Tạo dataset gồm hai user A/B, ít nhất một **noteID bị trùng 42**, một ghi chú chỉ A có, một ghi chú chỉ B có, dữ liệu text dễ xác nhận nhưng không nhạy cảm. Đặt barrier cho từng read và điều khiển **B trước A**, **A trước B**, **A lỗi sau B**; không cộng dồn kết quả của những test độc lập nếu fixture không được reset.

### 30.2. Negative control: cố ý tắt guard để test trượt

Trong môi trường test riêng, tạm xóa kiểm generation tại accept hoặc dùng một presenter giả **last-callback-wins**. Test phải thất bại khi A được phát muộn. Nếu test vẫn xanh, assertion chưa bao phủ lỗi cần bắt, thường do fake đã tự bỏ callback A ngay khi cancel.

### 30.3. CI lặp test là bổ sung, không thay deterministic schedule

Chạy test nhiều lần trên CI giúp bắt dữ liệu race còn sót, nhưng không nên là phương án chính để tạo thứ tự sự kiện. Dùng barriers, fake clock, mock server response latch và test dispatcher, rồi bổ sung stress/device tests để phát hiện những đường đời thực chưa mô hình hóa.

## 31. Ma trận kiểm thử 52 tình huống có điều kiện chấp nhận rõ

Mỗi case dưới đây cần một **fixture độc lập** hoặc reset về trạng thái ban đầu khi cần. Nhãn **UI B** bao gồm nội dung, thông báo lỗi, loading indicator, navigation và accessibility tree; không chỉ là nhãn Text được nhìn thấy trên màn.

| Mã | Kích thích hoặc trình tự | Kết quả cần kiểm |
|---|---|---|
| **X01 — A pending** | Đăng nhập A, mở A-17, giữ callback | UI Loading(A); request gắn gen7. |
| **X02 — Clear on switch** | Chuyển B trong khi A chờ | Nội dung/route nhạy cảm A bị ẩn ngay theo policy. |
| **X03 — B trước A** | Sau switch, B thành công rồi A thành công | Ready(B) giữ nguyên; không Ready(A). |
| **X04 — A trước B** | Switch B, A thành công khi B còn chờ | Vẫn Loading(B), sau đó Ready(B). |
| **X05 — A error muộn** | Ready(B), A trả exception | Không Failed(A)/toast lỗi A trên màn B. |
| **X06 — A cancel ignored** | Fake cố ý gọi callback sau cancel | Guard loại A; test vẫn pass. |
| **X07 — Cancel được gọi** | Switch B ngay khi A đang chờ | CancelHandle/Task của A được yêu cầu hủy. |
| **X08 — No B cancellation** | A callback muộn khi B Loading | Cờ loading/handle B không bị hủy nhầm. |
| **X09 — Same noteID** | A/B đều có ID 42 | B thấy body B, không body A. |
| **X10 — A-B-A** | Gen7 A, gen8 B, gen9 A | A/gen7 không ghi đè A/gen9. |
| **X11 — Same account reauth** | A reauth với thế hệ mới | Kết quả phiên cũ bị vô hiệu. |
| **X12 — Same note double load** | L1 và L2 của B-05 trả ngược | Request ID cũ không ghi đè L2. |
| **X13 — Wrong owner DTO** | Read B trả Note(owner A) | Không publish; báo lỗi an toàn. |
| **X14 — Wrong note DTO** | Read B-05 trả B-06 | Không publish sai route. |
| **X15 — Stale session event** | Sau gen8, event gen7 đến | Session B không bị quay lại A. |
| **X16 — Duplicate session event** | Event gen8 lặp | Không tạo vô hạn request mới/khôi phục A. |
| **X17 — Logout then login fails** | A logout, xác thực B thất bại | Không hiện lại note A sau khi A đã invalidated. |
| **X18 — UI flash** | Account prop=B, state còn Ready(A) một frame | Render guard không hiển thị body A. |
| **X19 — Navigation back** | A → B rồi nhấn Back | Không quay về màn chi tiết riêng tư A trái policy. |
| **X20 — Search index** | B tìm từ chỉ có trong note A | Không trả result A. |
| **X21 — Memory cache collision** | Cache key từng chỉ dùng noteID 42 | Test bắt sai; key theo account hoặc scope đúng. |
| **X22 — Image cache collision** | Cùng attachment ID giữa A và B | Không hiển thị thumbnail A ở B. |
| **X23 — DB owner filter** | Room query B khi A/B có ghi chú | Kết quả chỉ thuộc B. |
| **X24 — SwiftData predicate** | FetchDescriptor B trong store có A | Không fetch/publish A vào màn B. |
| **X25 — Core Data context** | Fetch A nền rồi đổi session | Context queue đúng và A không xuất hiện trên UI B. |
| **X26 — Repository write fence** | HTTP A trả sau khi B đã active | Không upsert payload A vào row/namespace B. |
| **X27 — Late DB observer** | Flow A phát sau switch B | Không emit Ready(A) cho màn B. |
| **X28 — B can operate** | A chưa kết thúc nhiều giây | B vẫn mở/đọc/sửa B-05 bình thường. |
| **X29 — Spinner owner** | A finally chạy khi B đang loading | Loading(B) không bị clear sai. |
| **X30 — Error owner** | A phát HTTP 403 sau B login | B không nhận snackbar/alert lỗi A. |
| **X31 — Token owner** | Worker/HTTP retry A sau B login | Không dùng access token B cho lệnh A. |
| **X32 — Local draft A** | A có ghi chú offline đã commit, logout | B không thấy; giữ/xóa A theo retention policy. |
| **X33 — Outbox A** | Sync A chưa hoàn tất khi B login | Không gửi operation A với credential B. |
| **X34 — Wrong cached session** | SavedState còn account A, auth B active | Không xem A là authenticated từ savedState. |
| **X35 — Deep link A** | B active, mở link note A | Bị chặn/yêu cầu xác thực đúng account. |
| **X36 — Notification A** | B active, tap thông báo ghi chú A | Không render A trực tiếp dưới session B. |
| **X37 — Process death** | App kill sau B active rồi restart | Không phục hồi ViewModel snapshot riêng tư A. |
| **X38 — Rotate Android** | Xoay màn ngay sau switch | Không flash A trong Compose/Fragment. |
| **X39 — iOS scene change** | Scene A background, B foreground | Theo session policy, A không lộ trong scene B. |
| **X40 — Multiwindow** | Hai cửa sổ cùng nghe session | Account scope per-app/per-scene được thực thi. |
| **X41 — Cancel during DB read** | Local read A đang chờ I/O | A result bị lọc sau chuyển B. |
| **X42 — Cancel during HTTP read** | GET A gần nhận response khi logout | A response không publish/cache sai. |
| **X43 — Network reconnect** | A đọc offline lỗi, B login, mạng trở lại | Retry A không cập nhật màn B. |
| **X44 — Storage error A** | Read A gặp lỗi key/file sau switch | UI B không nhận lỗi A. |
| **X45 — Stale server version** | B có version mới, response cũ đến | Không overwrite phiên bản B mới hơn. |
| **X46 — Same owner two requests** | B refresh L1/L2 trả ngược | Request ID và version chống stale B. |
| **X47 — Accessibility** | Chuyển account với TalkBack/VoiceOver | Nội dung A không còn trong semantics/announcement của B. |
| **X48 — Recent snapshot** | A logout rồi app vào background | Snapshot được che theo privacy policy, không lộ A cho B. |
| **X49 — Test no sleep** | Fake Gate-A/Gate-B | Kịch bản lặp lại không cần delay thời gian đoán. |
| **X50 — Mutation negative control** | Bỏ mọi identity guard trong nhánh test | Bộ test bắt được lỗi A ghi đè B. |
| **X51 — Duplicate callback** | Fake gọi callback A hoặc B hai lần | Không tái mở A; xử lý repeat theo request policy. |
| **X52 — Production telemetry** | Ghi chuỗi sự kiện switching | Không chứa body ghi chú, token hoặc định danh nhạy cảm thô. |

### 31.1. Ca nào là bắt buộc?

Đối với mục tiêu **chuyển tài khoản khi read cũ chưa xong**, tối thiểu phải có **X02–X06, X09–X10, X13, X18, X23 hoặc X24, X26–X30**. Các ca khác mở rộng kiểm nghiệm để bảo đảm lỗi không tái xuất ở cache, navigation, background và lifecycle. Một test chỉ đạt X07 (cancel được gọi) **không đủ để hoàn thành bài**.

### 31.2. Tạo dữ liệu không nhạy cảm

Chỉ dùng body **A PRIVATE TEST** và **B PRIVATE TEST** hoặc các chuỗi giả tương tự, không dùng ghi chú người dùng thật. Có thể in mã request/generation trong test output, nhưng không ghi access token, refresh token, email thật hay nội dung ghi chú sản xuất vào log.

### 31.3. Phân loại thất bại

| Dấu hiệu | Nguyên nhân gợi ý | Nơi cần kiểm |
|---|---|---|
| Ready(A) sau switch B | Thiếu generation/owner guard | Presenter/ViewModel accept callback. |
| UI B sạch nhưng DB B có body A | Sai namespace khi remote commit | Repository/DAO transaction. |
| B thấy ảnh A nhưng text B | Cache image key thiếu owner | Image loader/thumbnail store. |
| Spinner B biến mất khi A callback | finally/error state không có request identity | ViewModel loading owner. |
| Test thỉnh thoảng trượt | Dùng sleep/race scheduling không kiểm soát | Fake barriers/TestDispatcher. |
| B có note A cùng ID=42 | Cache/DB key chỉ dùng noteID | Storage schema, cache key. |
| A → B → A bị overwrite | Chỉ so accountID, không so generation | SessionCoordinator/read key. |
| Lỗi logout làm mất draft A | Cleanup không theo retention/owner | Draft repository/data policy. |

## 32. Kịch bản Gherkin để nghiệm thu

~~~gherkin
Feature: Chặn kết quả đọc ghi chú thuộc phiên trước khi chuyển tài khoản

  Scenario: Kết quả B đến trước, A đến sau
    Given tài khoản A có session generation 7
    And request đọc A-17 đang được giữ chưa hoàn tất
    When người dùng đăng xuất A và đăng nhập B generation 8
    And request đọc B-05 hoàn tất thành công
    Then màn hình hiển thị ghi chú B-05 của B
    When callback đọc A-17 được phát muộn dù đã cancel
    Then nội dung A-17 không được hiển thị trong phiên B
    And màn hình vẫn hiển thị ghi chú B-05

  Scenario: Kết quả A đến trong lúc B còn tải
    Given A-17 đang chờ đọc và người dùng đã chuyển sang B
    And yêu cầu B-05 vẫn đang Pending
    When callback đọc A-17 hoàn tất
    Then màn hình vẫn ở trạng thái Loading của B
    And không xuất hiện nội dung ghi chú của A
    When request B-05 hoàn tất
    Then màn hình hiển thị B-05

  Scenario: Lỗi của A không trở thành lỗi của B
    Given A-17 đang chờ khi người dùng chuyển sang B
    And B-05 đã được hiển thị
    When callback A-17 trả lỗi đọc
    Then màn hình B không hiển thị lỗi dành cho A
    And nội dung B-05 vẫn được giữ

  Scenario: Cancellation không hợp tác vẫn không gây lộ dữ liệu
    Given fake reader đã nhận yêu cầu đọc A-17
    When ứng dụng chuyển sang B
    Then ứng dụng yêu cầu cancel tác vụ A
    When fake cố ý phát callback A sau khi cancel
    Then coordinator từ chối kết quả A theo session identity
    And không cập nhật state hoặc view của B bằng dữ liệu A

  Scenario: Hai tài khoản dùng cùng noteID
    Given A có noteID 42 với body "A PRIVATE TEST"
    And B có noteID 42 với body "B PRIVATE TEST"
    When người dùng chuyển từ A sang B và mở note 42
    Then query và cache được scope theo tài khoản B
    And màn B chỉ hiển thị "B PRIVATE TEST"

  Scenario: Quay lại cùng account nhưng session mới
    Given A generation 7 có request đọc ghi chú 42 chưa hoàn tất
    When người dùng chuyển sang B generation 8
    And đăng nhập lại A generation 9
    And request A generation 9 hoàn tất
    Then màn hình A hiển thị kết quả generation 9
    When callback A generation 7 được phát muộn
    Then màn hình không chấp nhận kết quả của generation 7

  Scenario: Hai request cùng ghi chú trả ngược thứ tự
    Given B generation 8 mở note B-05
    And request R1 được phát trước request R2
    When request R2 hoàn tất
    And request R1 hoàn tất sau đó
    Then nội dung đã chấp nhận từ R2 không bị R1 ghi đè
    And error/loading state cũng theo request hiện hành

  Scenario: Response gắn sai chủ sở hữu
    Given B đang chờ đọc ghi chú B-05
    When repository trả dữ liệu có ownerID A
    Then dữ liệu không được công bố dưới màn B
    And yêu cầu hiện hành chuyển sang lỗi an toàn hoặc recovery state

  Scenario: Room Flow thuộc A phát muộn
    Given Room đang quan sát ghi chú của A
    And người dùng đã đăng nhập B
    When collector A phát kết quả sau switch
    Then UI B không chấp nhận phát dữ liệu A
    And nguồn quan sát mới đọc theo owner B

  Scenario: SwiftData read thuộc A phát muộn
    Given một thao tác đọc A đang chờ trong context iOS
    And phiên B đã thay thế A
    When thao tác đọc A hoàn tất
    Then ViewModel kiểm generation và owner trước khi publish
    And SwiftUI chỉ được render note thuộc B

  Scenario: Remote result A không được ghi vào database B
    Given GET note A-17 được gửi trước logout
    When B đăng nhập và repository nhận phản hồi A muộn
    Then không có upsert payload A vào row có ownerID B
    And nếu lưu cache A theo policy thì vẫn trong namespace A

  Scenario: Điều hướng quay lại sau logout
    Given A đang xem một ghi chú riêng tư
    When người dùng logout A và login B
    And nhấn Back hoặc mở recent route
    Then ghi chú A không xuất hiện dưới session B
    And route cần xác thực được kiểm tra lại

  Scenario: Tác vụ nền A không dùng credential B
    Given A có outbox chứa một bản nháp chưa sync
    When người dùng đăng nhập B trên cùng máy
    And worker của A được scheduler kích hoạt
    Then worker không gửi payload A bằng token B
    And công việc A được xử lý theo retention và reauth policy

  Scenario: Process death không phục hồi nội dung A trái phiên
    Given A từng mở note A-17 và đã chuyển thành công sang B
    When hệ điều hành kết thúc tiến trình
    And ứng dụng được mở lại với session B đã xác minh
    Then UI đọc và hiển thị dữ liệu của B
    And saved UI state của A không được xem là quyền đăng nhập

  Scenario: Chuyển phiên ngay khi request đã queue callback
    Given callback A đã được xếp vào hàng chờ owner dispatcher
    When session coordinator công nhận B generation mới trước callback
    And callback A được thực thi
    Then callback A kiểm generation tại thời điểm publish
    And không xuất hiện Ready của A trong trạng thái B
~~~

### 32.1. Cần quan sát điều gì ngoài màn hình?

Trong test integration, sau Gherkin scenario phải kiểm thêm **database rows của A/B, các operation đã enqueue, số read request, trạng thái cancel và event transition** khi có liên quan. Một màn hình B trông đúng nhưng repository đã ghi body A vào DB B vẫn là thất bại.

### 32.2. Gherkin không tự điều khiển scheduling

Một step **When callback A được phát muộn** phải được thực thi bằng fake gate/test server có quyền release A đúng thời điểm; không dùng Time.sleep để hy vọng điều đó xảy ra. Nếu kịch bản cần “B đã Ready trước”, step implementation phải await một signal cụ thể của presenter/UI.

## 33. Bài thực hành: test chuyển tài khoản trên Sổ Tay Native

### 33.1. Bối cảnh và bộ dữ liệu dùng chung

Ứng dụng đang được phát triển bằng Kotlin/Android và Swift/iOS. Người dùng có thể đọc ghi chú offline trong database hoặc đọc từ API khi cần làm mới. UI chỉ được hiển thị ghi chú đã được xác minh thuộc tài khoản hiện hành. Backend có cơ chế authorization theo account, nhưng callback cũ vẫn có thể đến client sau logout.

Các dữ liệu dưới đây đều **giả định để học tập**:

| Trường | Tài khoản A | Tài khoản B |
|---|---|---|
| accountID | account-A | account-B |
| Note riêng | A-17 | B-05 |
| Title | Lịch bảo trì A | Nhật ký cá nhân B |
| Body | A PRIVATE TEST | B PRIVATE TEST |
| Note ID có thể trùng | 42 | 42 |
| Body của note 42 | A ONLY 42 | B ONLY 42 |
| Session generation ban đầu | 7 | 8 sau chuyển từ A |

**Quy ước:** mỗi request có requestID riêng, người dùng chỉ được thấy dữ liệu trong session hiện hành. Một session generation mới được chấp nhận tại điểm tuyến tính hóa của SessionCoordinator. **Các ca P1–P8 là độc lập** trừ khi một ca ghi rõ tiếp tục; không mang nội dung đã cập nhật ở ca trước sang ca sau.

### 33.2. Ca P1 — B hoàn tất trước, A hoàn tất sau

Tại **09:12:00 UTC ngày 10/03/2027**, A đang đăng nhập với generation **7**. Các sự kiện được test điều khiển:

| Mốc | Thời điểm UTC | Sự kiện |
|---|---|---|
| **T0** | 09:12:00.000 | A đang là session hiện hành. |
| **T1** | 09:12:00.200 | Bắt đầu **req-101** đọc A-17, giữ ở Gate-A. |
| **T2** | 09:12:01.000 | Session B generation **8** được chấp nhận; A bị vô hiệu. |
| **T3** | 09:12:01.050 | Bắt đầu **req-102** đọc B-05, giữ ở Gate-B. |
| **T4** | 09:12:01.200 | Test giải phóng Gate-B thành công. |
| **T5** | 09:12:02.300 | Test giải phóng Gate-A thành công dù đã cancel. |

Nhiệm vụ:

1. Điền trạng thái UI ở T1, T2, T3, T4, T5.
2. Xác định request nào được **accept** và request nào **discard**.
3. Nêu hai assertion tối thiểu ngay sau T2 và sau T5.
4. Gắn owner/generation/noteID/requestID vào từng yêu cầu.
5. Viết fake có thể xác nhận **A callback vẫn chạy sau cancel**.

### 33.3. Ca P2 — A trả lỗi khi B chưa hoàn tất

Bắt đầu từ A generation 7 và B generation 8 như P1, nhưng **A trả lỗi ở T4**, trong khi Gate-B vẫn pending. Sau đó B-05 mới thành công.

Nhiệm vụ:

1. Chỉ ra vì sao **READ_FAILED của A** không được hiển thị trong B.
2. Quy định trạng thái loading khi A báo lỗi.
3. Thiết kế một assertion cho error state và một assertion cho loading owner.
4. Kiểm kết quả sau khi B-05 hoàn tất.

### 33.4. Ca P3 — Đổi A → B → A, noteID trùng 42

Đây là **ca độc lập với P1–P2**, có dữ liệu như sau:

| Thao tác | Account | Generation | noteID | requestID |
|---|---|---|---|---|
| Đọc đầu tiên | A | 7 | 42 | 201 |
| Chuyển sang B | B | 8 | 42 | 202 |
| Quay lại A | A | 9 | 42 | 203 |

Cho request 203 thành công với **A ONLY 42**, rồi mới giải phóng response request 201 của A generation 7. Request 202 có thể vẫn pending hoặc bị cancel.

Nhiệm vụ:

1. Có thể chỉ kiểm **accountID** để chặn request 201 không?
2. Cần so những trường nào để accept request 203?
3. Khi response request 201 trả về, UI có được thay nội dung A/gen9 bằng A/gen7 không?
4. Nếu request 202 trả sau cùng, điều gì xảy ra?
5. Thiết kế cache key tránh nhầm A/42 với B/42.

### 33.5. Ca P4 — B đang Loading, callback A tác động sai spinner

Giữ B-05 chưa hoàn tất. Sau khi A đọc xong, một đoạn finally cũ cố đặt **isLoading=false** trên một biến global.

Nhiệm vụ:

1. Mô tả bug nếu B vẫn đang tải nhưng spinner biến mất.
2. Đề xuất cách gắn trạng thái loading với **requestID**.
3. Kiểm B vẫn có thể hoàn tất về Ready.
4. Giải thích vì sao chỉ lọc nội dung A là chưa đủ.

### 33.6. Ca P5 — Local database có noteID trùng

DB test có các hàng:

| ownerID | noteID | body |
|---|---|---|
| account-A | 42 | A ONLY 42 |
| account-B | 42 | B ONLY 42 |
| account-A | A-17 | A PRIVATE TEST |
| account-B | B-05 | B PRIVATE TEST |

Nhiệm vụ:

1. Chọn composite key hoặc local storageID để lưu cả hai note 42.
2. Viết query đọc đúng **(ownerID, noteID)**.
3. Quan sát Room Flow hoặc SwiftData/Core Data fetch của A bị giữ, đổi sang B rồi release A.
4. Kiểm UI B không nhận A, DB B không bị ghi nội dung A.
5. Kiểm tìm kiếm/thumbnail cache chỉ chứa dữ liệu B dưới session B.

### 33.7. Ca P6 — Repository trả sai owner

B đang mở **B-05**. Vì một lỗi mapping/cache, repository trả NoteSnapshot có **id=B-05** nhưng **ownerID=account-A**.

Nhiệm vụ:

1. Vì sao kiểm noteID một mình không phát hiện được lỗi?
2. Presentation phải làm gì với response?
3. Lỗi nên xuất hiện như text của note hay như **READ_FAILED/WRONG_OWNER_OR_NOTE**?
4. Thiết kế integration test cho repository owner filter.

### 33.8. Ca P7 — Process death sau khi B đã đăng nhập

Sau khi chuyển sang B thành công, OS kết thúc tiến trình. Saved navigation state cũ còn **A-17**; local DB có dữ liệu A/B, một bản nháp A chưa đồng bộ và token B được bảo vệ theo policy.

Nhiệm vụ:

1. Khi restart, lấy session hiện hành từ đâu?
2. Có được tự phục hồi route A-17 dưới B chỉ vì saved state chứa nó?
3. Bản nháp A đã cam kết cần được xử lý thế nào nếu retention policy giữ offline drafts?
4. Cần kiểm những gì trong UI, search, image cache và outbox B?
5. Giải thích vì sao process death test khác với chỉ gọi ViewModel.clear.

### 33.9. Ca P8 — Chuyển tài khoản khi background sync A chưa xong

Một worker đã đọc outbox operation **op-A-edit-7** của A. Người dùng đăng nhập B trong lúc worker đang kiểm mạng. Worker sau đó cần access token để gửi.

Nhiệm vụ:

1. Nếu worker lấy biến global currentAccessToken đang thuộc B rồi gửi payload A, điều gì sai?
2. Worker nên lấy những định danh nào từ outbox?
3. Khi credential A đã hết hiệu lực, chọn trạng thái chờ/reauth theo chính sách.
4. Làm sao kiểm không có POST chứa payload A với Authorization của B?
5. Bài này khác với việc **đọc UI A đến muộn** ở ranh giới nào?

### 33.10. Đáp án tự đối chiếu theo từng ca

| Ca | Kết quả bắt buộc |
|---|---|
| **P1** | T1 Loading(A,7,101); T2 clear A và chuyển phiên B; T3 Loading(B,8,102); T4 Ready(B-05); T5 **không đổi** Ready(B-05). Req-102 accept, req-101 discard. |
| **P2** | Lỗi A không được xuất hiện ở B; trước khi B hoàn tất vẫn Loading(B), sau đó Ready(B). |
| **P3** | Chỉ accountID là **không đủ** vì cùng A nhưng gen7 ≠ gen9; req-203 có thể accept, req-201/202 discard sau khi gen9 active. Cache key phải phân biệt owner + noteID. |
| **P4** | finally của req-A không được clear loading thuộc req-B. Guard requestID/key cho cả content, error và spinner. |
| **P5** | Query B/42 trả **B ONLY 42**; A/42 trả **A ONLY 42**. Không ghi A vào row B và không reuse thumbnail/search A. |
| **P6** | Response có id đúng nhưng owner sai vẫn **bị từ chối**; báo lỗi an toàn của request B, không render body A. |
| **P7** | Session phải được dựng/xác minh từ session owner/vault theo policy; route A trong saved state không cấp quyền. B không thấy A; draft A giữ/xóa theo retention, không sync với token B. |
| **P8** | Worker phải gắn operation với account A và chỉ sử dụng credential A hợp lệ; nếu không có thì defer/NeedsAuth. Không gửi dữ liệu A bằng token B. |

**Kiểm tra con số P1:** từ T2 09:12:01.000 đến T5 09:12:02.300 là **1,3 giây**; đây là một response muộn so với switch. Thời lượng không quyết định tính an toàn; chỉ cần T5 xảy ra **sau khi B đã là phiên hiện hành** thì req-101 phải bị từ chối.

### 33.11. Sản phẩm học viên cần nộp

1. Sơ đồ sequence cho A pending, B active và A callback đến muộn.
2. Định nghĩa SessionSnapshot, ReadKey, NoteUi với identity rõ.
3. Kotlin fake callback + JUnit test cho P1/P2/P3.
4. Room DAO/query test đúng owner, có collision noteID=42.
5. Swift Task/MainActor guard và XCTest gate để test P1/P2.
6. SwiftData/Core Data query theo owner và render guard SwiftUI/Compose.
7. Test-case list ít nhất 12 mã trong X01–X52, bắt buộc có X02, X03, X05, X06, X09, X10, X26.
8. Báo cáo gồm **event timeline, kết quả database, UI state, cancellation flag** và một đánh giá rủi ro còn lại.

### 33.12. Rubric tự đánh giá

| Tiêu chí | Dấu hiệu đạt |
|---|---|
| **Race được điều khiển** | Fake có Gate-A/Gate-B, không sleep đoán thời gian. |
| **Hủy và chặn độc lập** | Cancel được gọi; A vẫn có thể callback nhưng bị guard chặn. |
| **Identity đúng** | Account, generation, noteID, requestID đều có chỗ sử dụng hợp lý. |
| **Trạng thái UI** | Clear A ngay khi session invalidated, B loading/error/content riêng. |
| **DB/cache** | Owner filter tại nguồn; không có cross-account write hoặc collision. |
| **Android** | StateFlow/Flow/Room/Compose có lifecycle và route handling phù hợp. |
| **iOS** | Actor/MainActor/Task/SwiftData/Core Data có owner và context phù hợp. |
| **Đường đời thực** | Có test navigation, process death, outbox/background và privacy. |

## 34. Những sai lầm phổ biến và cách sửa

| Sai lầm | Hậu quả | Hướng sửa |
|---|---|---|
| Chỉ test cancel được gọi | Không chứng minh callback muộn được chặn | Test fake vẫn deliver sau cancel, assert B không đổi. |
| Dùng Thread.sleep để tạo race | Test flaky hoặc không tạo đúng thứ tự | Gate/continuation/TestDispatcher và signal. |
| Assert chỉ kết quả cuối sau nhiều callback | Có thể bỏ lỡ flash A tạm thời | Kiểm boundary state, event history và UI semantics. |
| Đổi currentAccount nhưng không clear content | A hiện dưới tiêu đề B trong lúc loading | Invalidate + clear/ẩn private state ngay. |
| Chỉ kiểm accountID, không kiểm generation | A → B → A nhận request A cũ | Session epoch mới cho mỗi phiên bảo mật. |
| Chỉ kiểm noteID | Trùng note ID hoặc route reuse gây lộ | So owner + generation + noteID. |
| Không có requestID cho hai read cùng note | Response cũ ghi đè response mới | Load token/request generation riêng. |
| Check identity trước await, không check sau | Session có thể đổi trong lúc chờ | Kiểm ở publish/commit boundary. |
| Không serial hóa session update với callback | Data race dù có if guard | MainActor/Main dispatcher/lock/actor owner phù hợp. |
| Cache chỉ có key noteID | A/B cùng ID bị trộn | Cache namespace theo account/tenant. |
| SQL lấy note theo id rồi filter sau | Đã đọc sai owner vào RAM/UI pipeline | WHERE owner_id + id từ DAO/fetch source. |
| Remote callback ghi bằng currentAccount | Response A được ghi thành row B | Giữ request origin và kiểm target namespace. |
| Dùng last-callback-wins | Kết quả ngược thứ tự gây stale | Identity và version/merge policy. |
| Hủy coroutine nhưng nuốt CancellationException | Nhiệm vụ cũ vẫn phát lỗi/Ready | Rethrow cancel và guard trước publish. |
| Swift Task cancel rồi giả định URLSession đã rollback | Có thể vẫn có callback hoặc server đã xử lý | Task.isCancelled + identity guard; mutation reconciliation. |
| Cho rằng MainActor tự ngăn stale response | Actor reentrant qua await | Guard generation/request khi Task trở lại. |
| Dùng .task(id:) nhưng tạo Task con vô chủ | SwiftUI cancel không chạm Task con | ViewModel owner quản lý cancellation rõ. |
| Room flatMapLatest coi như quyền truy cập | Side effect/queued event vẫn có thể đến | Owner guard tại state và DB write. |
| Lỗi A cập nhật global error B | B thấy snackbar không liên quan | Error state keyed theo ReadKey. |
| Finally A đặt isLoading=false của B | Spinner B biến mất sớm | Loading keyed theo active request. |
| Dùng saved navigation owner như authenticated session | Restore A trong khi B active | Session owner/vault xác minh account. |
| Không xóa back stack A khi logout | Nút Back mở ghi chú A | Điều hướng reset theo policy. |
| Quên image/search/widget caches | UI B vẫn lộ một phần dữ liệu A | Cache key, invalidation và test mọi bề mặt. |
| Đổi session ở một View nhưng không báo scene khác | iPad multiwindow giữ A | Định nghĩa session per-app hoặc per-scene rõ. |
| Dùng token B để retry request A | Sai account và quyền | Operation owner và credential owner phải trùng. |
| Xóa toàn bộ bản nháp khi logout bất kể policy | Mất dữ liệu A đã cam kết offline | Retention/reauth/encryption policy rõ. |
| Unit test chỉ dùng ID A-17/B-05 khác nhau | Không bắt lỗi cache chỉ key theo noteID | Có ca A/42 và B/42. |
| Fake tự bỏ callback khi cancel | Guard bị thiếu vẫn không lộ trong test | Fake cố ý không hợp tác với cancel. |
| Fake continuation không được resume khi test kết thúc | Test treo hoặc leak task | Có cleanup, resume đúng một lần. |
| Test chỉ quan sát UI, bỏ qua DB write | B có thể chứa body A bền vững | Kiểm storage row/owner sau stale callback. |
| Log body ghi chú để theo dõi race | Rò dữ liệu riêng tư | Log requestID/generation với dữ liệu test an toàn. |
| Chỉ kiểm online, không kiểm local DB pending | Race offline/Flow không phát hiện | Kịch bản local read pending và process death. |

## 35. Checklist trước khi phát hành chức năng chuyển tài khoản

### 35.1. Session và identity

- SessionCoordinator là nguồn phát account/generation đã xác minh.
- Logout vô hiệu A ngay, che private content trước khi chờ cleanup network.
- Login B tạo generation mới; A → B → A không tái sử dụng identity của A cũ.
- Đọc note có request key gồm owner/generation/noteID/requestID hoặc tương đương đủ mạnh.
- Lỗi, spinner, navigation effect và content đều được kiểm cùng request key.
- Callback/task được serialize trên actor/dispatcher thích hợp; không có data race giữa session switch và publish.
- Có lớp chặn kết quả cũ **độc lập** với việc hủy task.

### 35.2. Repository, storage và backend

- Room/SwiftData/Core Data query lọc theo owner tại nguồn.
- Remote response không được ghi nhầm owner B khi xuất phát từ A.
- Có version policy để chặn response cũ trong cùng note/account.
- Cache key bao gồm owner khi noteID/attachmentID có thể trùng.
- Token không nằm trong UI state; refresh/reauth xử lý đúng owner.
- Outbox/background worker không gửi A bằng token B.
- Local draft/ảnh/search index và backup theo retention/security policy.
- Server vẫn kiểm authorization, không tin owner filter ở client thay cho permission.

### 35.3. Android/iOS lifecycle

- Android UI collect Flow theo view lifecycle, không giữ View cũ sau onDestroyView.
- Compose không trigger read trong body; route và key có owner/generation.
- SwiftUI Task/view identity rõ; ViewModel Task được hủy và guard tại commit.
- SwiftData/Core Data context/actor/queue ownership đúng.
- Back stack, deep link, notification và recent-app snapshot không lộ nội dung A dưới B.
- Process death và restore không lấy saved state thay thông tin đăng nhập.
- Nếu hỗ trợ multiwindow, quy tắc account per-window/per-app được xác định và kiểm thử.

### 35.4. Kiểm thử và chẩn đoán

- Có controlled Gate-A/Gate-B, không dựa vào delay tùy tiện.
- Đã test B trước A, A trước B, A lỗi muộn, cancel ignored.
- Đã test A → B → A, cùng noteID, hai request cùng note, response sai owner.
- Đã test UI intermediate state và lịch phát state, không chỉ kết quả cuối.
- Có repository/DB query integration tests bên cạnh presenter tests.
- Đã kiểm lỗi token/caches/thumbnail/search/worker/nav.
- Test output và telemetry không chứa ghi chú thật hoặc token.
- Kịch bản manual trên thiết bị yếu/network chập chờn đã được chạy theo kế hoạch QA.

## 36. Tài liệu và API chính thức để tiếp tục tìm hiểu

### 36.1. Android, Kotlin và Room

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): data layer, repository và state owner.
- [Android Developers — State production](https://developer.android.com/topic/architecture/ui-layer/state-production): quản lý UI state và business logic.
- [Android Developers — Kotlin coroutines](https://developer.android.com/kotlin/coroutines): structured concurrency, cancellation, scopes.
- [Android Developers — StateFlow and SharedFlow](https://developer.android.com/kotlin/flow/stateflow-and-sharedflow): state observation.
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines): repeatOnLifecycle và viewModelScope.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): Entity, DAO và database.
- [Android Developers — Access data using Room DAOs](https://developer.android.com/training/data-storage/room/accessing-data): bind query, Flow, suspend DAO.
- [Android Developers — Compose testing](https://developer.android.com/develop/ui/compose/testing): UI semantics và assertions.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tác vụ nền có ràng buộc OS.
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html): hủy coroutine và cancellation cooperation.
- [Kotlin — Testing coroutines](https://kotlinlang.org/api/kotlinx.coroutines/kotlinx-coroutines-test/): runTest/TestDispatcher/TestCoroutineScheduler.

### 36.2. iOS, Swift concurrency và kiểm thử

- [Apple — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency): Task, async/await, actors, cancellation.
- [Apple — MainActor](https://developer.apple.com/documentation/swift/mainactor): cô lập presentation state trên Main.
- [Apple — SwiftUI task modifier](https://developer.apple.com/documentation/swiftui/view/task(id:priority:_:)): task lifecycle theo identity của View.
- [Apple — XCTest](https://developer.apple.com/documentation/xctest): expectation, async tests và assertion.
- [Apple — SwiftData](https://developer.apple.com/documentation/swiftdata): @Model, ModelContext và quan sát local.
- [Apple — FetchDescriptor](https://developer.apple.com/documentation/swiftdata/fetchdescriptor): predicate/fetch theo scope.
- [Apple — Core Data](https://developer.apple.com/documentation/coredata): managed object context và persistence.
- [Apple — NSManagedObjectContext](https://developer.apple.com/documentation/coredata/nsmanagedobjectcontext): context ownership và perform.
- [Apple — URLSession](https://developer.apple.com/documentation/foundation/urlsession): networking và cancellation behavior.
- [Apple — Background Tasks](https://developer.apple.com/documentation/backgroundtasks): tác vụ nền và giới hạn hệ điều hành.

### 36.3. Bảo mật ứng dụng

- [OWASP Mobile Application Security](https://mas.owasp.org/): access control, local storage, authentication, privacy và testing.
- [RFC 8252 — OAuth 2.0 for Native Apps](https://www.rfc-editor.org/rfc/rfc8252): luồng xác thực cho ứng dụng native.
- [RFC 9700 — OAuth 2.0 Security Best Current Practice](https://www.rfc-editor.org/rfc/rfc9700): khuyến nghị bảo mật token và phiên.

**Lưu ý phiên bản:** API và hành vi của Kotlin coroutines test, Lifecycle, Room, Compose, SwiftUI, SwiftData, Core Data và XCTest có thể thay đổi theo SDK/toolchain. Trước khi dùng ví dụ, kiểm tra **minSdk, iOS deployment target, phiên bản compiler, owner dispatcher/actor và hợp đồng backend**. Đây là bài học thiết kế và kiểm thử; mã minh họa chưa được build/chạy tự động trong bước viết nội dung.

## 37. Kết luận

**Kiểm thử chuyển tài khoản khi tác vụ đọc ghi chú cũ chưa hoàn tất là kiểm thử ranh giới danh tính và thứ tự sự kiện, không chỉ kiểm thử nút Đăng xuất.** Một test đúng chủ động giữ read của A, công nhận phiên B, cho B trả kết quả, rồi cố ý phát callback A muộn ngay cả khi đã cancel. Ứng dụng phải chặn A dựa trên **accountID, session generation, noteID, requestID** tại ranh giới publish/commit; đồng thời không để lỗi, spinner, cache, navigation hay worker của A ảnh hưởng phiên B. Android có thể dùng Room/Flow/Compose với coroutine cancellation và guard trên owner dispatcher; iOS dùng Swift concurrency/MainActor/SwiftData/Core Data với actor isolation, Task cancellation và identity guard. Khi những invariant này được xác minh bằng fake có cổng chặn, repository integration test, UI test và các tình huống process death/cùng noteID/multiwindow, Sổ Tay Native mới có thể chuyển tài khoản nhanh mà không làm lộ nội dung ghi chú của người dùng trước.
