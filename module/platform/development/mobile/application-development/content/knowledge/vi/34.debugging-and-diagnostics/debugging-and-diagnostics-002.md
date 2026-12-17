# Sử dụng breakpoint, watch và kiểm tra trạng thái runtime

## 1. Debugger là công cụ kiểm chứng giả thuyết, không chỉ nút dừng chương trình

Ứng dụng **Sổ tay hiện trường** cho kỹ thuật viên Android và iOS có chức năng sửa bản nháp, đính ảnh và đồng bộ báo cáo. Một lỗi được báo: người dùng A vừa lưu `DRAFT-101`, chuyển sang tài khoản B, rồi đột nhiên màn hình B lại hiển thị nội dung cũ của A. Người lập trình xem code và thấy callback `onSuccess` “có vẻ đúng”, nhưng vẫn chưa biết **callback đã chạy với dữ liệu/phiên nào và ở thời điểm nào**.

Thay vì đặt breakpoint ngẫu nhiên, hãy biến giả thuyết thành câu hỏi đo được:

- Khi request bắt đầu, `ownerId` là A hay B?
- Khi request hoàn tất, `sessionGeneration` còn khớp với phiên hiện tại không?
- Ai đã ghi `UiState` của B và theo nhánh code nào?
- `DRAFT-101` đã commit vào DB chưa, hay chỉ còn trong RAM?
- Giao diện hiện đúng state nhưng render sai, hay repository đã chứa dữ liệu sai?

**Breakpoint** dừng thực thi ở một điểm xác định để kiểm tra, **watch expression** giúp quan sát một biểu thức trong ngữ cảnh dừng, còn **runtime state inspection** liên kết các quan sát: locals, objects, call stack, thread, coroutine/Task, UI state, database, file, session và trạng thái mạng. Việc quan sát phải có bằng chứng và hiểu giới hạn: **đặt breakpoint có thể thay đổi timing**, khiến race xuất hiện hoặc biến mất.

Bài thuộc chương **Gỡ lỗi và chẩn đoán** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời biết lựa chọn giải pháp đa nền tảng. Bài tập trung thực hành **Android Studio Debugger (Kotlin/Java và LLDB native)** cùng **Xcode Debugger/LLDB (Swift/Objective-C)**. `SPECIAL_NOTE` được Prime giao rỗng; các ID, mốc thời gian và số đo ví dụ trong bài là **fixtures sư phạm**, không phải nhật ký thử nghiệm đã chạy.

### 1.1. Mục tiêu sau bài

Người học có thể:

1. Tạo **line, conditional, hit-count, logpoint, method/field, exception/symbolic breakpoints** khi công cụ và ngôn ngữ hỗ trợ.
2. Giải thích khác nhau giữa **Watch expression**, **Evaluate expression**, **Inspect Variables** và **native memory watchpoint**.
3. Sử dụng **Resume, Pause, Step Over, Step Into, Step Out, Run to Cursor** đúng ngữ cảnh và đọc **call stack/thread/frame**.
4. Kiểm tra giá trị **Kotlin state, nullability, references, collection, Compose state/Flow, coroutine jobs**, đồng thời biết ảnh hưởng của compiler/JIT và suspend points.
5. Trên iOS, dùng **Xcode variable view, LLDB `frame variable`/`expression`/`po`, breakpoints và Swift concurrency Tasks/actors** để xác định owner, revision và nguồn thay đổi UI.
6. Dùng điều kiện breakpoint **không gây side effect**, tránh log secret hoặc thao tác DB từ debugger khi chỉ cần quan sát.
7. Phân biệt **đang nhìn thấy trong UI**, **state ở RAM**, **DB đã commit**, **server đã ACK**, **OS process/scene foreground/background**.
8. Chẩn đoán race với **nhiều request đến lệch thứ tự**, permissions revoked, process death, thread-affinity, cache stale và kết quả network trễ.
9. Đóng gói một **debugging evidence report** có giả thuyết, điều kiện chạy, breakpoint positions, state trước/sau, lỗi gốc, fix, và regression test.

### 1.2. Tình huống dùng xuyên suốt

| Ký hiệu | Dữ kiện đào tạo | Bất biến |
|---|---|---|
| `A`, `B` | Hai tài khoản giả; session A ở generation 7, B ở generation 8. | B không thấy dữ liệu A. |
| `DRAFT-101` | Bản nháp của A, revision v3. | Chỉ ghi vào storage scope A và giữ qua restart. |
| `REQ-401` | Request lấy draft A, bắt đầu lúc t=0ms, hoàn thành lúc t=900ms. | Không apply vào UI B sau logout. |
| `REQ-402` | Request danh sách B, bắt đầu t=100ms, hoàn thành t=300ms. | Kết quả B là state hiện hành. |
| `SYNC-301` | Một operation gửi bản nháp, có key ổn định. | Không phát POST trùng nếu ACK muộn. |
| `UI generation` | Thế hệ của màn/query, khác session generation. | Kết quả cũ không overwrite mới. |

Các con số là *timeline giả định*: tại t=300ms kết quả B xuất hiện, t=900ms callback A về trễ. **Không cộng dồn các ca thực hành** về sau; reset fixture khi bắt đầu mỗi ca.

### 1.3. Kết quả đúng của bài debug

Không đủ để nói “lỗi do mạng chậm”. Phải chỉ được **vị trí ghi sai**, **giá trị owner/generation tại điểm ghi**, **thứ tự event** và **cách verify fix**. Với ví dụ A/B: callback `REQ-401` không được làm state B đổi ở t=900ms, và cache/outbox của A vẫn thuộc scope A.

## 2. Quy trình debug có thể lặp lại

### 2.1. Từ triệu chứng tới giả thuyết

~~~mermaid
flowchart TD
  REPORT[Bug report + expected behavior] --> REPRO[Reproduce with controlled fixture]
  REPRO --> HYP[Write falsifiable hypothesis]
  HYP --> POINT[Pick lowest-noise breakpoint location]
  POINT --> OBS[Inspect locals, frames, threads, state]
  OBS --> GAP{Evidence supports hypothesis?}
  GAP -->|No| NEW[Revise hypothesis, move breakpoint]
  NEW --> POINT
  GAP -->|Yes| FIX[Fix root state transition]
  FIX --> TEST[Regression test with breakpoint disabled]
  TEST --> CONFIRM[Confirm normal timing + sanitized evidence]
~~~

### 2.2. Một bug ticket đủ thông tin

~~~text
CASE: DBG-01
App: Field Notes test build (debuggable), Android / iOS
Precondition: local fixture A/v3, network fake with controlled delay
Steps: login A -> load DRAFT-101 -> logout -> login B
Order: REQ-402 returns at 300ms; REQ-401 returns at 900ms
Expected: B sees only B data; A outbox remains scoped A
Observed: B UI shows A draft (bug to reproduce)
Hypothesis: old callback writes shared StateFlow/Observable state
Breakpoints: request start -> response mapper -> repository -> UI reducer
Evidence: owner/sessionGeneration/uiGeneration + stack + DB scope
Cleanup: clear test data, remove conditional breakpoints
~~~

`Observed` trong mẫu là **triệu chứng giả lập cần kiểm**, không là kết quả đã xảy ra trên máy thực. Một report thật cần commit hash/build variant, OS/API/device class, steps và dữ liệu đã được làm sạch.

### 2.3. Đặt breakpoint ở ranh giới state

Điểm dừng hữu ích hơn “đặt trên mọi dòng” là nơi **bất biến được kiểm hoặc có thể bị vi phạm**:

1. Trước network request: chụp account, request identity, query revision.
2. Sau response parse, trước authorization/owner guard.
3. Trước repository `save`/`emit`/DB transaction.
4. Sau persist result, trước UI reducer nhận state.
5. Trước render Compose/SwiftUI nếu source state đã đúng.

**Không** debug chỉ ở View nếu bug bắt nguồn từ repository; không debug chỉ ở API nếu lỗi là UI đang apply generation cũ.

### 2.4. Thu bằng chứng và dừng công việc khi đủ

Ghi điều **đã quan sát** (ví dụ `response.owner=A`, `session.current=B`, `UiState.set()` xảy ra trên callback A), không điền “chắc do coroutine”. Khi tìm được nguyên nhân, tắt breakpoint và chạy lại với test harness điều phối thứ tự request—**một race chỉ hết khi bỏ debugger vẫn là race chưa sửa**.

## 3. Từ vựng: breakpoint, watch, watchpoint, expression

| Công cụ | Kích hoạt lúc nào? | Mục tiêu | Giới hạn |
|---|---|---|---|
| **Line breakpoint** | Chạy tới một dòng executable có debug symbols. | Xem state trước/sau đoạn code. | Có thể không hit do optimization/branch khác. |
| **Conditional breakpoint** | Chạy qua breakpoint và điều kiện true. | Bắt iteration/account cụ thể. | Biểu thức có thể tốn CPU/side effect. |
| **Hit-count/ignore-count** | Sau một số lượt hit theo semantics IDE. | Tránh dừng quá sớm trong vòng lặp. | “Ignore N” có thể dừng ở hit N+1; cần kiểm UI. |
| **Logpoint / breakpoint action** | Khi breakpoint hit nhưng cấu hình tự tiếp tục. | Theo dõi thứ tự event ít gián đoạn hơn. | Vẫn có overhead/log privacy. |
| **Method / function breakpoint** | Khi vào/ra hàm, nếu debugger hỗ trợ. | Không biết call site gây lỗi. | Có thể rất đắt, suspend/inline/optimized ảnh hưởng. |
| **Exception breakpoint** | Khi exception/issue được ném theo filter. | Bắt lỗi gần nơi phát sinh. | Nhiều exception được bắt hợp lệ gây nhiễu. |
| **Symbolic breakpoint** | Khi gọi symbol được chọn. | Điểm framework/Objective-C/C API. | Cần tên symbol đúng và version phù hợp. |
| **Watch expression** | Được tính lại khi debugger dừng/step. | Quan sát `ownerId==currentUserId`. | Không tự dừng ngay khi biến thay đổi. |
| **Evaluate expression** | Khi người debug yêu cầu tính trong frame. | Kiểm giả thuyết tại một thời điểm. | Có thể thực thi getter/method có side effect. |
| **Native watchpoint** | CPU/LLDB phát hiện đọc/ghi vùng nhớ được theo dõi. | Bắt ai sửa biến native. | Hạn chế phần cứng, địa chỉ/lifetime/optimization. |

**Cần nhớ:** Android Studio Java/Kotlin có **field breakpoint** cho trường hỗ trợ, còn **LLDB native watchpoint** theo dõi *vùng nhớ có địa chỉ* trong C/C++ và các ngữ cảnh native tương ứng. Cả hai **không đồng nghĩa** ô “Watches” nơi chỉ ghim biểu thức để nhìn giá trị. Xcode dùng LLDB có watchpoints với giới hạn tùy kiến trúc/runtime.

### 3.1. Hai biểu thức hữu ích

~~~text
Watch A: pendingOperation.ownerId == session.accountId
Watch B: response.revision >= repository.lastConfirmedRevision
~~~

Giá trị `false` khi ở đúng frame báo chênh lệch. Tuy nhiên đây là **điểm quan sát**, không phải production fix: ứng dụng thật phải tự kiểm invariants trong code trước khi áp response. Nếu cả hai bằng true **ở một thời điểm**, chưa chứng minh các state khác đúng xuyên toàn flow.

### 3.2. So sánh snapshot và live object

Một watch `session.accountId` phản ánh **phiên hiện tại ở lúc dừng**, còn request có thể mang `ownerAtStart=A`. Để debug late result, phải quan sát **cả hai**, không chỉ xem biến global. Nếu biến là reference tới mutable object, nó có thể đã đổi sau khi tạo request; capture immutable snapshot từ đầu giúp test và trace.

## 4. Chuẩn bị debug build và tránh nhầm tiến trình

### 4.1. Những điều kiện bắt buộc

- **Android:** bản build `debuggable`, thiết bị/emulator cho phép debug, Android Studio gắn đúng process/variant, có symbols/source mapping và build khớp mã đang xem.
- **iOS:** scheme Run cấu hình **Debug executable**, signing/provisioning cho thiết bị, đúng target/process và symbols (dSYM nếu cần symbolication); Xcode có thể attach bằng Debug → Attach to Process cho ứng dụng đang chạy.
- **Cả hai:** dùng test accounts/dữ liệu giả, bật fault injection bằng test-only config, không dùng user data production.

### 4.2. Những lỗi setup thường bị hiểu là code lỗi

| Triệu chứng | Chẩn đoán setup |
|---|---|
| Breakpoint tròn rỗng/unresolved. | Binary không khớp source, debug symbols thiếu, function không compiled/inlined. |
| App chạy qua dòng nhưng breakpoint không hit. | Attach nhầm process, build khác, code path khác, conditional false. |
| Variables “optimized out”. | Compiler optimization, inlining hoặc lifetime của biến kết thúc. |
| Chỉ thấy assembly. | Không có symbols/source cho framework/native frame. |
| App đứng rất lâu khi attach. | Debugger đang suspend threads, evaluate phức tạp hoặc breakpoint quá nhiều. |
| Biến tại dòng pause có giá trị không ngờ. | Debugger dừng **trước khi dòng hiện tại thực thi**; phải step một lần để xem state sau dòng. |

### 4.3. Debug vs release

Debug build có thể chạy chậm và thay đổi timing/recomposition, compiler optimization, exception handling và scheduling. Không suy từ debug có breakpoints rằng lỗi sẽ giống trên release. Nếu lỗi chỉ xuất hiện ở release, dùng symbols phù hợp, logging/trace privacy-safe, tests và crash reports, tránh bật debuggable cho bản production chỉ để quan sát.

### 4.4. An toàn khi attach

Không attach debugger vào ứng dụng/thiết bị của người khác khi chưa có quyền; không đọc/sao chép token, Keychain/Keystore, địa chỉ, ảnh, nội dung báo cáo, danh bạ từ debugger. Các watch/console/heap dump có thể giữ dữ liệu nhạy cảm trong history hoặc file snapshot.

## 5. Điều khiển thực thi: Pause, Continue, Step Over, Into, Out

### 5.1. Bảng thao tác

| Thao tác | Làm gì? | Nên dùng khi |
|---|---|---|
| **Pause** | Dừng tiến trình/debug target tại trạng thái hiện tại. | App treo/chờ bất thường, cần xem stacks. |
| **Resume/Continue** | Cho chương trình chạy tới breakpoint/event tiếp theo. | Đã ghi nhận state, muốn xem transition sau. |
| **Step Over** | Thực thi bước tiếp theo mà không theo vào hàm gọi theo trải nghiệm source-level. | Hàm đã tin cậy, muốn xem thay đổi giá trị sau call. |
| **Step Into** | Theo vào hàm được gọi. | Nghi mapping/validation/DAO có lỗi. |
| **Step Out** | Hoàn thành frame hiện tại rồi trở lại caller khi có thể. | Đã xác nhận callee đúng, cần quay về context. |
| **Run to Cursor** | Chạy tới điểm được chọn nếu path chạm tới. | Tránh nhiều bước không liên quan. |
| **Select frame/thread** | Đổi ngữ cảnh xem locals/stack. | Cần biết ai gọi hàm và ở thread nào. |

Một `suspend fun` hay `async` có thể resume ở một thời điểm/task/thread khác sau `await`; **Step Over không đảm bảo kết quả được tiếp tục trên đúng OS thread trước đó**. Đọc task/coroutine identity, operation ID và context thay vì chỉ thread name.

### 5.2. Dừng trước hay sau lệnh gán?

~~~kotlin
val before = state.version           // 1
val updated = before + 1             // 2
state = state.copy(version = updated) // 3
render(state)                         // 4
~~~

Nếu dừng **ở dòng 3**, việc gán tại dòng 3 **chưa chắc đã thực thi**. Hãy ghi `before/updated/state.version` rồi Step Over tới dòng 4 để biết mutation đã xảy ra. Khi compiler reorder/inline hoặc expression evaluation có side effect, quan sát có thể không tương ứng một-một với source; xác nhận bằng log/test state.

### 5.3. Step Into đúng nhánh

Trên call `repository.saveDraft(draft)`, có thể có các lớp: ViewModel → UseCase → Repository → DAO → Room/SQLite. Nếu lỗi là bản nháp mất sau kill, nên vào repository/transaction; nếu lỗi là UI nhảy giữa hai dữ liệu, bắt đầu ở state reducer. Không nhất thiết Step Into sâu trong framework khi đã biết contract.

### 5.4. Cẩn thận Freeze

Debugger có thể dừng **cả process hoặc selected threads** theo chế độ cụ thể. Khi thread A giữ mutex và debugger dừng A trong lúc thread khác chờ lock, ứng dụng có thể trông như deadlock **do debugger tạo ra**. Với UI main thread bị pause, timeout/radio/OS scheduling vẫn có thể tiếp tục ngoài process, khiến timeline sai lệch. Phải chạy regression không có breakpoints để xác nhận.

## 6. Android Studio: tạo, bật/tắt và quản lý breakpoint

### 6.1. Line breakpoint

Trong editor Kotlin/Java, mở file mã đang chạy và nhấn vào **gutter** cạnh một dòng executable. Chạy **Debug**/Attach Debugger tới đúng app process; khi chương trình chạy tới dòng đó, Debug window mở **Frames/Variables/Threads** (nhãn có thể thay đổi theo phiên bản Studio). Nếu breakpoint unresolved, kiểm variant, process, debug symbols và path; **không** sửa business logic trước khi xác nhận đã attach đúng.

### 6.2. Breakpoints window

Android Studio có màn quản lý **View Breakpoints**, bật/tắt từng breakpoint, đặt điều kiện, hit count, log message và hành động suspend/không suspend theo loại. Nếu code chạy trong hot loop/Compose recomposition, **tắt những breakpoint không dùng** để giảm overhead; một condition đánh giá trên mọi hit có thể làm app chậm hàng nghìn lần.

### 6.3. Line breakpoint và method breakpoint

~~~kotlin
class DraftRepository {
    suspend fun saveDraft(draft: Draft): SaveResult {
        check(draft.ownerId.isNotBlank())
        // Break here: validate owner before database transaction.
        return commit(draft)
    }
}
~~~

Muốn biết `ownerId` bị sai **trước khi lưu**, đặt line breakpoint ở `check` và watch `draft.ownerId`. Muốn biết **ai gọi `saveDraft`**, method breakpoint hoặc stack tại line breakpoint đều có ích; line breakpoint thường ít overhead hơn. Method breakpoint có thể trigger entry/exit, nhưng suspend functions có code state-machine được sinh ra và call site trong bytecode khác source.

### 6.4. Field breakpoint trong Java/Kotlin

Android Studio hỗ trợ **field breakpoints** khi trường được đọc/ghi theo debugger/VM hỗ trợ. Nó khác **Watches** (chỉ quan sát giá trị tại các lần dừng) và khác **native watchpoint** (theo địa chỉ bộ nhớ C/C++). Một Kotlin `val` hoặc property có custom getter có thể biên dịch thành getter hoặc bị tối ưu, nên **đừng giả field breakpoint luôn theo được mọi “Kotlin property change”**. Khi nghi bug trong `StateFlow.value`, dễ kiểm hơn ở điểm `emit/update` cụ thể.

### 6.5. Exception breakpoint

Khi app crash bằng `IllegalStateException`, exception breakpoint có thể dừng **gần chỗ throw**, thay vì chỉ xem stack đã bị wrapper/handler biến đổi. Tránh chọn “mọi exception” trong ứng dụng dùng nhiều exceptions làm control flow: debugger có thể dừng ở lỗi được bắt hợp lệ và tạo nhiễu.

### 6.6. Điều kiện và logpoint

Với danh sách 10.000 items, lỗi chỉ xảy ra ở `draft.id=="DRAFT-101"`. Conditional breakpoint trên đoạn code xử lý từng item giảm số lần dừng:

~~~text
Condition (conceptual):
  draft.id == "DRAFT-101" && draft.ownerId != currentAccountId

Logpoint (redacted):
  event=draft_owner_mismatch
  ownerKind=test_account_A
  requestGeneration=7
~~~

Tên biến/điều kiện thực phải đúng scope và cú pháp debugger/JVM. **Không** gọi repository/network hoặc sinh mutation trong condition. Logpoint auto-continue ít phá timing hơn suspend breakpoint, nhưng vẫn có cost và có thể khiến race biến dạng.

## 7. Android Studio: Variables, Evaluate Expression và Watches

### 7.1. Chọn frame đúng

Khi breakpoint dừng, Android Studio hiển thị **call stack** và **Variables** của frame đang chọn. Một biến `draft` có thể hiện ở frame `Repository.saveDraft` nhưng không hiện ở `Activity.onCreate`. Nếu không thấy biến cần tìm, kiểm frame/thread trước khi kết luận nó null.

### 7.2. Ba cách xem

| Cách | Ý nghĩa | Chú ý |
|---|---|---|
| Variables pane | Locals, parameters, object fields khi paused. | Giá trị có thể là proxy/lazy/debug rendering. |
| Evaluate Expression | Tính biểu thức trong frame hiện tại **một lần**. | Có thể gọi getter/method; không mặc định pure. |
| Add to Watches | Ghim biểu thức, tính lại khi debugger dừng/step. | **Không tự động dừng lúc giá trị thay đổi**. |

### 7.3. Ví dụ watches an toàn

~~~kotlin
data class RuntimeSnapshot(
    val requestOwner: String,
    val sessionOwner: String,
    val requestGeneration: Long,
    val sessionGeneration: Long,
    val draftVersion: Int,
    val persistedVersion: Int
)
~~~

Giả sử snapshot đã được tính sẵn (pure fields), watches có thể quan sát:

~~~text
snapshot.requestOwner == snapshot.sessionOwner
snapshot.requestGeneration == snapshot.sessionGeneration
snapshot.draftVersion >= snapshot.persistedVersion
~~~

Một watch có value `false` chỉ ở frame đang paused; hãy lưu thêm **khi nào** state sai và stack ai làm. Nếu dùng `snapshot.toString()` custom có thể gọi lazy getters/đọc DB; đừng coi `toString()` luôn an toàn/không có side effect.

### 7.4. Watch có thể tạo lỗi?

**Có.** Evaluate Expression thường có thể chạy code của ứng dụng, ví dụ:

~~~kotlin
// Không nên dùng làm watch chỉ để quan sát:
repository.deleteDraft("DRAFT-101")
userSession.refreshCredentials()
mutableCounter.incrementAndGet()
drafts.removeAt(0)
~~~

Chúng có thể **thay đổi runtime/DB/network** trong quá trình gỡ lỗi. Với production-like fixtures, không evaluate mutating methods, không gọi getters có I/O nếu chưa rõ contract. Nên dùng immutable locals, precomputed snapshot hoặc debug-only sanitized state.

### 7.5. Collections và lazy flows

Xem một `List<Draft>` lớn có thể tốn thời gian; một `Sequence`/Flow chưa collect **không** hiển thị “toàn bộ giá trị sẽ phát”. `StateFlow.value` là snapshot tại thời điểm paused, không phải lịch sử emissions; cần trace `event source, owner, generation, timestamp` để truy nguyên state transitions. **Đừng gọi `collect`/`first` từ expression evaluator** để “xem Flow” nếu nó có thể suspend/chặn.

### 7.6. Đồng nhất state

Nếu một code path có `StateFlow<UiState>`, hãy xem:

~~~text
uiState.value.accountId
uiState.value.pendingRequestId
uiState.value.lastConfirmedRevision
repository.activeAccountId
sessionSnapshot.generation
~~~

Đừng watch cả auth token/refresh token để chụp evidence; chỉ so `tokenVersion`/`sessionGeneration` dạng opaque. Nếu DB còn v3 mà UI hiện v4, cần phân biệt optimistic local edit với server-confirmed value; không tự kết luận cache hỏng.

## 8. Android: xem call stack, threads và nơi coroutine resume

### 8.1. Call stack trả lời “đi tới đây bằng cách nào?”

Trong Debug window, chọn **Thread** và **Frame** tương ứng. Với một line breakpoint ở `applyResponse`, stack có thể gồm caller `onSuccess`, coroutine dispatcher, repository mapper và framework internals. Đừng chỉ đọc frame đang được chọn; frame gọi phía dưới giúp tìm **entry point và request owner**.

### 8.2. Stack thật có thể bị chia vì coroutine

~~~kotlin
suspend fun loadDraft(id: String) {
    val startedOwner = session.currentAccountId()
    val response = api.loadDraft(id)       // suspension point
    val currentOwner = session.currentAccountId()
    applyDraft(response)                   // bug if no guard
}
~~~

Trước và sau `api.loadDraft`, coroutine có thể resume trên thread khác. `Thread.currentThread().name` **không** đại diện cho logical operation identity. Cần theo dõi `coroutine Job` khi debugger hỗ trợ và giữ `startedOwner`/`sessionGeneration` bất biến. Một debugger có thể hiển thị async/suspend stack được tái dựng tùy tool/version; không mặc định mọi frame đều có thể inspect local.

### 8.3. Tại sao dừng tất cả threads làm biến mất race?

Một race xảy ra khi B login trong lúc request A chờ. Nếu debugger dừng cả process ngay trước `logout`, network response phía bên ngoài có thể được xử lý theo lịch khác; callback A có thể được queue nhưng chưa chạy. Khi Step Over từng dòng, bug không tái hiện. Hướng tiếp theo là **non-suspending event tracing** với operation IDs và test fake transport cho phép thả responses theo thứ tự, không cố dừng ngẫu nhiên.

### 8.4. Thread-affinity của UI

Compose state và Android Views có yêu cầu truy cập theo main/UI thread/lifecycle cụ thể. Nếu thấy update UI từ worker background, xác minh dispatcher/thread ở điểm biến đổi state và context của observer. `@MainThread` annotation hoặc log thread name là tín hiệu, chưa tự chứng minh code được dispatch an toàn nếu có callback đến muộn sau View bị destroy.

### 8.5. Tác dụng của breakpoints trong khóa

~~~kotlin
mutex.withLock {
    // Long pause here may make other coroutines appear "hung".
    updateState()
}
~~~

Đặt breakpoint bên trong critical section có thể khiến các callers khác chờ lock lâu; **không gọi đó là deadlock production** trước khi chạy không-debug hoặc có trace chứng minh có chu trình chờ thực. Ngược lại, stepping có thể vô tình làm hết data race bằng cách serializing execution.

## 9. Conditional breakpoint: bắt một lỗi hiếm thay vì dừng mọi lần

### 9.1. Điều kiện nên dựa trên dữ liệu nào?

Một condition tốt thường có:

~~~text
operation.id == "SYNC-301" && ownerAtStart != activeSession.ownerId
~~~

Hoặc:

~~~text
incomingRevision < lastConfirmedRevision
~~~

Kiểm **biểu thức pure trên locals**. Nếu condition gọi hàm suspend, network hoặc getter có side effect, nó có thể deadlock/trả lỗi đánh giá. Nếu tên property bị Kotlin compiler đổi, chọn local snapshot đơn giản trong debug build.

### 9.2. Breakpoint condition có thể đánh giá sai

Debugger có thể chạy expression evaluator trong ngữ cảnh frame khác, compiler optimized hoặc object proxy hết lifetime. Nếu condition không hit, đừng vội kết luận bug không xảy ra. Thử line breakpoint không điều kiện ở điểm ít traffic, xem locals rồi mới thêm điều kiện.

### 9.3. Hit-count cần hiểu “ignore”

Một breakpoint đặt `Ignore 5 hits` sẽ không dừng ở 5 lần đầu và thường dừng ở lần **thứ 6**. Một giao diện có lựa chọn `break after 5` có thể có semantics khác. Test bằng counter đã biết trước khi áp vào code phức tạp; không dùng hit count đo **số yêu cầu nghiệp vụ** khi Compose recomposition có thể chạy nhiều lần vì UI redraw.

### 9.4. Tránh log PII trong điều kiện

Chỉ ghi trace `requestId` giả, `accountScope=A/B test`, `generation`, `revision`, `stateTransition`. Không log tên/địa chỉ người dùng, GPS, full report payload, signed tokens hoặc cookie. Nếu cần correlation thực, dùng opaque ID có ACL/retention, không dùng PII làm khóa tìm lỗi.

### 9.5. Điều kiện thay đổi timing

Một conditional breakpoint được đánh giá hàng nghìn lần vẫn có overhead ngay cả khi không bao giờ dừng. Nếu lỗi dựa vào 5ms race, một điều kiện phức tạp khiến race biến mất; sử dụng trace nhẹ, test scheduler/barriers hoặc server-side audit thay cho debugger trong vòng lặp nóng.

## 10. Logpoint và breakpoint actions: quan sát trình tự mà không dừng

### 10.1. Khi nào hữu ích?

Lỗi chỉ xuất hiện khi vừa đổi mạng và đổi account. Dừng thread làm bug mất. **Logpoint** với auto-continue ghi event nhỏ:

~~~text
event=request_begin owner=A gen=7 id=REQ-401
event=session_switch owner=B gen=8
event=request_result owner=A gen=7 id=REQ-401
event=discard_stale owner=B gen=8 id=REQ-401
~~~

Đây là **trace kỳ vọng sau khi fix**, không phải kết quả đã chạy. Một logpoint chỉ nên dùng dữ liệu giả/được làm sạch và event names; không in raw token hay response body.

### 10.2. Logpoint vẫn có ảnh hưởng

Logpoint không suspend mặc định nhưng vẫn phải evaluate condition và viết log; logging disk/network nhiều có thể làm đổi timing. Với race siêu ngắn, ưu tiên **structured in-memory ring buffer** trong test-only build, hoặc test harness có virtual scheduler, sau đó xác nhận không có debugger.

### 10.3. Cấu trúc event thay vì log tự do

| Trường | Ví dụ | Vì sao? |
|---|---|---|
| `event` | `response_received` | Biết điểm transition. |
| `operation` | `REQ-401` | Gộp các event cùng request. |
| `ownerScope` | `A` (fixture) | Phát hiện cross-account. |
| `sessionGen` | `7` | Phân biệt phiên. |
| `uiGen` | `11` | Phân biệt truy vấn màn hình. |
| `revision` | `v3` | Ngăn stale overwrite. |
| `elapsedMs` | `900` | Sắp thứ tự theo monotonic test clock. |

Không nhất thiết logging vào production với tất cả trường; phải đánh giá data minimization, sampling, nơi lưu, retention và quyền truy cập. Monotonic elapsed time giúp so thứ tự **trong một process/boot**, không dùng để so trực tiếp giữa hai máy.

### 10.4. Bắt exception bằng breakpoint thay vì thêm try/catch sai

Khi thấy `IllegalStateException`, dùng exception breakpoint để xác định stack gần throw; **không** thêm `catch(Exception) { }` chỉ để app không crash. Nuốt lỗi có thể chuyển crash thành corrupted state khó phát hiện hơn.

## 11. Phân biệt Watches và native Watchpoints

### 11.1. Android Studio JVM

JVM **field breakpoint** có thể dừng khi đọc/ghi một Java field được debugger hỗ trợ; với Kotlin property, có thể là backing field hoặc getter/setter/tối ưu khác. Nếu muốn biết ai thay `MutableStateFlow.value`, đặt breakpoint ở từng điểm phát state hoặc wrap update trong reducer có trace, không trông chờ native memory watchpoint theo Kotlin property.

### 11.2. LLDB C/C++ watchpoint

Trong native C++/NDK code:

~~~cpp
int retry_counter = 0;

void mark_attempt() {
    ++retry_counter;  // suspect unexpected write
}
~~~

LLDB có thể dùng:

~~~text
(lldb) watchpoint set variable retry_counter
(lldb) watchpoint list
(lldb) thread backtrace
~~~

Watchpoint theo **địa chỉ memory**; nếu biến local hết lifetime sau khi return, watchpoint có thể không còn theo đúng logical variable hoặc theo vùng nhớ được tái sử dụng. Hardware data breakpoints bị giới hạn số lượng và yêu cầu alignment/architecture; không dùng để debug mọi state Kotlin/Swift mà không hiểu layout.

### 11.3. Watchpoint vì đọc hay ghi?

Một watchpoint có thể hỗ trợ mode **read**, **write** hoặc **read/write** tùy debugger/hardware. Mục tiêu bắt **ai ghi sai** nên ưu tiên write watchpoint; read watchpoint trên hot variable tạo rất nhiều pauses. Nếu native variable được compiler giữ trong register/tối ưu mất memory address, đặt watchpoint có thể không hoạt động như kỳ vọng.

### 11.4. Giới hạn phần cứng Android

Android Studio công bố giới hạn số lượng watchpoints theo architecture/thiết bị; tài liệu lưu ý một số mục tiêu x86/x86_64 hỗ trợ tối đa bốn hardware watchpoints và ARM có yêu cầu alignment. **Không khẳng định mọi Android ARM hỗ trợ cùng số watchpoints**. Trước khi demo thực tế, đọc tài liệu debugger/LLDB và xác nhận target ABI/IDE.

### 11.5. Bảng phân biệt cần thuộc

| Câu hỏi | Watches expression | Field breakpoint | Native watchpoint |
|---|---|---|---|
| Có tự dừng khi giá trị đổi? | **Không**. | Có khi access field phù hợp. | Có khi CPU truy cập vùng memory được watch. |
| Dùng chính cho? | Kotlin/Java/Swift biểu thức trong frame. | Java/JVM field. | Native C/C++ memory / LLDB target. |
| Có phụ thuộc frame/lifetime? | Có. | Có thể phụ thuộc mapping field. | Rất rõ: address & memory lifetime. |
| Có side effect? | Biểu thức được evaluate có thể có. | Suspend ảnh hưởng timing. | Suspend và hardware overhead. |

## 12. Xcode: breakpoints ở Swift, Objective-C và framework symbols

### 12.1. Bắt đầu từ đúng target và scheme

Trong Xcode, mở scheme/target của ứng dụng thử, bật **Debug executable** ở Run action nếu chạy debug theo scheme. Chọn simulator hoặc thiết bị được phép, Run/Debug app; nếu cần gỡ lỗi tiến trình đã mở, dùng **Debug → Attach to Process** và xác nhận **đúng PID/bundle/scene/process**. Xcode thay đổi giao diện theo phiên bản, nhưng Breakpoint Navigator, debug bar, variable view và console là các thành phần cơ bản.

### 12.2. Line breakpoint

Click gutter cạnh dòng Swift/Objective-C executable. Khi hit, Xcode hiển thị source, call stack, variable viewer và console. Breakpoint có thể bị disable hoặc unresolved khi symbols không khớp; kiểm target build và debug symbols (DWARF/dSYM) trước khi nghi logic.

~~~swift
struct DraftEnvelope {
    let id: String
    let owner: String
    let revision: Int
}

func canApply(
    _ incoming: DraftEnvelope,
    currentOwner: String,
    lastRevision: Int
) -> Bool {
    // Breakpoint here: inspect all three pure inputs.
    incoming.owner == currentOwner &&
    incoming.revision >= lastRevision
}
~~~

**Kỹ thuật:** nếu breakpoint dừng tại dòng `return`/biểu thức cuối, hãy inspect arguments rồi Step Over hoặc đặt thêm breakpoint sau caller sử dụng kết quả. Đừng dùng `po deleteAllDrafts()` để “thử” một function vì biểu thức trong debugger có thể chạy code thật.

### 12.3. Conditional breakpoint

Ví dụ lỗi chỉ ở tài khoản A:

~~~text
Condition example (context-dependent):
  incoming.owner == "A" && currentOwner == "B"
~~~

Xcode cho sửa breakpoint để thêm condition trên variables **có trong scope**. Khi condition liên tục bị đánh giá, latency có thể tăng; vì vậy chỉ dùng condition pure, không nên gọi Swift async method, I/O hoặc property getter phức tạp.

### 12.4. Ignore count và breakpoint actions

Xcode có thể cấu hình bỏ qua một số hits, thêm **Log Message**, **Debugger Command**, âm thanh, script action và **Automatically continue after evaluating actions**. Tính năng này hữu ích để ghi dấu khi `applyDraft` được gọi mà không dừng UI, nhưng action thực thi lệnh debugger vẫn có thể tốn thời gian/thay đổi state.

### 12.5. Symbolic breakpoint

Một số lỗi nằm trong framework và không có line source của app. Xcode hỗ trợ **symbolic breakpoint** khi gọi một symbol nhất định. Ví dụ Apple hướng dẫn breakpoint ở `UIViewAlertForUnsatisfiableConstraints` để chẩn đoán Auto Layout. Đừng sao chép tên symbol đó cho SwiftUI view mọi trường hợp; tùy framework/version, issue breakpoint hoặc view debugger phù hợp hơn.

### 12.6. Exception/runtime issue breakpoints

Xcode hỗ trợ exception, Swift error và runtime issue breakpoints (tùy lựa chọn/phiên bản), kết hợp sanitizers cho vấn đề thread/memory. Một exception breakpoint có thể dừng trước khi ứng dụng xử lý recoverable error; cần xem **error class, catch path, và có thực sự dẫn đến app crash không**. Không kết luận mọi exception được throw là bug.

## 13. Xcode: Variable View và lệnh LLDB cần dùng

### 13.1. Variable Viewer

Sau khi Xcode dừng ở breakpoint, chọn thread và stack frame trong Debug Navigator. Variable Viewer hiển thị parameters/locals và object members; Xcode cũng hỗ trợ hover/Quick Look một số kiểu dữ liệu. Giá trị có thể hiển thị theo summary của debugger, không phải toàn bộ object graph. Chọn frame khác thì locals thay đổi.

### 13.2. Những lệnh LLDB cơ bản

~~~text
(lldb) thread list
(lldb) thread backtrace
(lldb) thread backtrace all
(lldb) frame variable
(lldb) frame variable incoming
(lldb) expression -- incoming.revision
(lldb) expression -O -- incoming
(lldb) breakpoint list
(lldb) breakpoint set --name someFunction
(lldb) process continue
~~~

**Giải thích:** `thread list` xem threads, `thread backtrace` in stack của thread hiện hành, `thread backtrace all` in tất cả threads, `frame variable` đọc locals/arguments của frame đã chọn, `expression` evaluate code và `expression -O` in object theo kiểu human-readable (alias phổ biến `po`). `breakpoint set --name` phụ thuộc symbol name có thể resolve. Lệnh chạy trong LLDB session khi app được attach, không phải dán trực tiếp vào terminal shell.

### 13.3. `frame variable`, `p` và `po` khác nhau

| Cách | Tác dụng chính | Cần lưu ý |
|---|---|---|
| `frame variable foo` / `v foo` | Đọc locals/arguments, thường tránh gọi code tùy ý. | Vẫn có debug summaries, symbols/lifetime giới hạn. |
| `expression -- foo + 1` / `p foo + 1` | Biên dịch và evaluate biểu thức. | Có thể chạy code, side effects, chậm. |
| `expression -O -- foo` / `po foo` | In object description. | Có thể gọi description/getters, không mặc định pure. |
| `thread backtrace` / `bt` | Stack của thread hiện tại. | Logical async stack có thể không trùng toàn bộ thread stack. |

Apple lưu ý việc dùng `po` có thể tốn thời gian do LLDB biên dịch/evaluate code; khi cần giảm tác động timing, ưu tiên `v`/`frame variable` cho những giá trị đọc được. **Không** in chuỗi chứa bearer token, Keychain data, GPS hoặc nội dung ảnh/báo cáo thật.

### 13.4. Frame không có biểu thức?

Nếu LLDB báo `variable not in scope`/`optimized out`, xác nhận đã chọn đúng **frame**, dùng Debug configuration có symbols, kiểm lifetime/local capture. Trong Swift tối ưu hóa, debugger có thể không tái dựng được biến tạm. Đừng sửa business code chỉ để debugger tìm biến nếu có thể dùng immutable debug snapshot/log sanitized.

### 13.5. Lệnh LLDB xem stacks khi ứng dụng bị treo

~~~text
(lldb) thread list
(lldb) thread backtrace all
(lldb) thread select 1
(lldb) frame select 0
(lldb) frame variable
~~~

Nếu main thread đang chờ synchronous mutex/semaphore, xem thread nào giữ lock và có cycle không. Nhưng thread #1 không được giả **luôn** là main trên mọi debugger context; đọc queue/name và stack. Nếu debugger vừa dừng thread giữ lock, có thể là **pause-induced** chứ không phải deadlock thực.

## 14. Xcode: LLDB breakpoint commands và watchpoints

### 14.1. Tạo breakpoint bằng LLDB

~~~text
(lldb) breakpoint set --name canApply
(lldb) breakpoint list
(lldb) breakpoint disable 1
(lldb) breakpoint enable 1
~~~

Tên symbol trong Swift thường được **mangle** và overload/generics có thể khiến `--name` không resolve như mong muốn. Dùng Breakpoint Navigator theo source line, module-qualified symbol hoặc debugger assistance theo version. Trong SwiftUI `body` được tính nhiều lần, breakpoint ở `body` có thể hit cực thường xuyên; điều đó **không tự chứng minh UI bug**.

### 14.2. Watchpoint trong LLDB

Với biến native có địa chỉ và lifetime ổn định:

~~~text
(lldb) watchpoint set variable retry_counter
(lldb) watchpoint list
(lldb) watchpoint delete 1
~~~

Hoặc khi biết địa chỉ native phù hợp, `watchpoint set expression -- pointer_expression`; **không** đoán địa chỉ hoặc dùng trên object Swift có thể được tối ưu/copy-on-write di chuyển mà chưa hiểu memory semantics. Watchpoint phụ thuộc phần cứng/memory lifetime, thường giới hạn số lượng.

### 14.3. Cẩn thận khi “ghi” qua debugger

LLDB có lệnh đọc/ghi memory và evaluate assignment, nhưng trong bài này chỉ dùng **đọc** để chẩn đoán. Sửa `draft.owner="B"` ngay trong debugger có thể làm UI “hết lỗi” giả mà backend vẫn rò quyền; không coi một lần state mutation trong console là fix.

### 14.4. Breakpoint actions auto-continue

~~~text
Action (conceptual):
  Log Message: event=applyDraft requestGeneration=7
  Automatically continue after evaluating actions = enabled
~~~

Cách này giảm số lần pause, song mỗi hit vẫn tốn evaluation/logging. Một logpoint trên hot animation loop có thể làm mất frame rate; test lại không debugger.

## 15. SwiftUI và Observation: “state đúng mà UI sai” cần tìm nguồn dữ liệu

### 15.1. Ba tầng trạng thái

Trong ứng dụng SwiftUI, phân biệt:

- **@State/State macro/property wrapper**: state gắn vòng đời view/scene, phù hợp UI transient; không là DB bền.
- **Observable model** (ví dụ `@Observable`/legacy `ObservableObject`): state chia sẻ giữa views theo cơ chế observation; phải đúng ownership/scope.
- **Repository/DB/network**: nơi chứa domain data, revision, auth and local source of truth.

Tùy phiên bản Xcode/SwiftUI, tài liệu Apple mới có **`State()` macro** ở Xcode 27+ và property wrapper `@State` ở Xcode 26 trở về trước. Khi biên dịch demo phải theo **deployment/toolchain thực tế**, không giả mọi ví dụ `@State` và `State()` là cú pháp hoán đổi được trong cùng target.

### 15.2. Một model có guard

~~~swift
import Foundation
import Observation

@MainActor
@Observable
final class DraftScreenModel {
    private(set) var visibleTitle: String = ""
    private(set) var activeOwner: String = ""
    private(set) var activeGeneration: UInt64 = 0

    func startSession(owner: String, generation: UInt64) {
        activeOwner = owner
        activeGeneration = generation
        visibleTitle = ""
    }

    func apply(
        title: String,
        ownerAtStart: String,
        generationAtStart: UInt64
    ) {
        guard activeOwner == ownerAtStart,
              activeGeneration == generationAtStart else {
            return
        }
        visibleTitle = title
    }
}
~~~

Đặt breakpoint trước `guard`, watch ``ownerAtStart==activeOwner`/`generationAtStart==activeGeneration`; dừng trước dòng `visibleTitle = title` khi condition true để biết vì sao title được cập nhật. Code dùng `Observation` nên cần compiler/SDK hỗ trợ; đây là **domain/UI skeleton**, chưa có persistence/session provider/network.

### 15.3. SwiftUI view là value, không phải object dài hạn

Một SwiftUI `View` là value mô tả UI; `body` có thể được đánh giá lại. Đừng theo dõi địa chỉ memory của một `struct View` và suy đó là “một màn hình duy nhất suốt đời”. Nên inspect **model identity, state owner, dependency/binding và task id**. Nếu `@State` reset khi view identity thay đổi, debugger cần xem navigation key/conditional branch, không chỉ giá trị trong `body`.

### 15.4. Xcode View Hierarchy Debugger

Nếu UI **state đúng** nhưng label/constraint/position sai, dùng **Debug View Hierarchy** để xem cây view, frames, stacks, overlays và inspector. Đây là công cụ khác variable watch: nó kiểm layout/render hierarchy tại một thời điểm. Với SwiftUI, framework có thể tạo nhiều view internals; tập trung vào visible output và data binding.

### 15.5. Binding và derived state

Nếu màn A cập nhật model nhưng màn B không thay đổi, kiểm xem B có nhận **cùng Observable instance** hay một copy, có đọc property được observation theo dõi hay không và lifecycle có recreate model mới không. Không mặc định “không re-render” nghĩa model chưa cập nhật; có thể là binding sai hoặc view đã bị thay.

## 16. Swift Concurrency: Actor, async Task và lỗi khi dừng ở await

### 16.1. Actor isolation không xóa race nghiệp vụ

Một `actor` bảo vệ mutable state khỏi truy cập đồng thời không có isolation, nhưng khi method `await` network, actor **có thể reenter** và chạy operation khác. Debugger dừng tại một line trước `await` không chứng minh state vẫn như thế sau resume.

~~~swift
actor SessionVault {
    private var owner: String = "A"
    private var generation: Int = 7

    func switchToB() {
        owner = "B"
        generation = 8
    }

    func matches(
        capturedOwner: String,
        capturedGeneration: Int
    ) -> Bool {
        capturedOwner == owner &&
        capturedGeneration == generation
    }
}
~~~

Trong flow đầy đủ, chụp `owner/gen` trước network, recheck sau `await`. Nếu state actor đã đổi trong khi Task chờ, tiếp tục dùng old captured state là lỗi—even nếu Swift không có data race ở cấp memory.

### 16.2. Không suy Actor = OS thread

`@MainActor` liên hệ công việc với main actor, còn một actor tùy biến không gắn cố định với thread duy nhất; task có thể resume trên threads khác. Để debug actor, quan sát **actor state và logical operation ID**, không đánh dấu bug chỉ vì Thread ID thay đổi.

### 16.3. Debug async stack

Xcode/LLDB có hỗ trợ hiển thị async call stacks tùy phiên bản và compiler symbols; với code `async/await`/Task, một phần stack vật lý có thể chỉ là Swift concurrency executor. Kết hợp debugger frame với app-level `operationId`, session generation và traces đã làm sạch. Khi `frame variable` không có local kỳ vọng sau suspension, kiểm actor/Task capture và source mapping.

### 16.4. Cancellation không hoàn tác remote side effect

`Task.cancel()` là cooperative; app có thể đã gửi POST và server commit trước khi user hủy. Đừng chỉnh `operation.state="NotSent"` chỉ vì debugger thấy Task canceled. Cần backend idempotency/reconciliation. Debugger có thể làm timeout đến trong lúc pause—test tự động với fake clock là oracle tốt hơn.

### 16.5. Một breakpoint đặt ở đâu để biết race?

~~~text
1. Before creating Task: owner=A gen=7 request=REQ-401
2. Just before await api.load(...): snapshot captured
3. After await returns: activeOwner=B gen=8
4. Before state.apply(...): guard should reject
5. After guard: visibleTitle should remain B data
~~~

Nếu Step Over từ trước `await` đến sau `await` mà debugger tự suspend quá lâu, sequence có thể không giống production. Dùng barrier-based test để chứng minh thứ tự event độc lập debugger.

## 17. Runtime state không đồng nghĩa một biến nằm trong debugger

### 17.1. Bốn tầng sự thật

| Tầng | Câu hỏi | Công cụ quan sát |
|---|---|---|
| **UI state** | Giao diện đang dựa trên `visibleDraftId` nào? | Watch/StateFlow/Observation, UI hierarchy. |
| **In-memory domain** | Pending operation owner/revision/state nào? | Variables, call stack, debugger, event trace. |
| **Durable local** | Room/Core Data/SQLite/file đã commit gì? | Test-only DB inspector, read-only query, repository dump sanitized. |
| **Backend/OS** | Server đã ghi record chưa? App đang foreground/paused/background? | Sandbox API audit, system logs/OS lifecycle, process state. |

Một log “Saved” có thể chỉ có nghĩa **ViewModel.value đã đổi**, không phải transaction DB/fsync/server ACK đã hoàn tất. Một breakpoint ở `saveDraft` trước lời gọi DAO không chứng minh DB đã commit. Tương tự, server ACK 200 nhưng UI vẫn stale là lỗi mapping/lifecycle chứ không phải storage.

### 17.2. Snapshot trước/sau

~~~text
Before:
  session = B / generation 8
  ui.dataOwner = B
  repo.currentDraftRevision = v4
  localDB.lastCommittedRevision = v4

After old REQ-401 result:
  expected ui.dataOwner = B (unchanged)
  expected localDB.lastCommittedRevision = v4
  expected staleResultDisposition = discarded
~~~

Các giá trị là **expected fixture**, không tự khai báo “observed” nếu debugger chưa thực sự đọc. Để kết luận fix, cần test không có debugger và quan sát state thực sau các events.

### 17.3. Call stack không cho lịch sử state

Stack chỉ cho thấy “đang ở đâu và ai gọi” tại điểm dừng, không tự cho biết value đã bị ghi 20ms trước bởi task khác. **Watches** cũng không lưu lịch sử. Cần structured trace/snapshot revisions hoặc instrumentation ở điểm mutation để truy **nguồn phát state**.

### 17.4. Biến global/Singleton dễ che ownership bug

Nếu một shared repository giữ `lastLoadedDraft` cho mọi account mà không key theo owner, UI B có thể nhận cached A sau login. Đặt breakpoint ở cache read/write, watch `cacheKey/account/owner`; fix bằng account-scoped storage và invalidation, không phải `delay(500ms)` chờ response B.

### 17.5. Kiểm “stale” có nhiều loại

- **Stale network response**: request cũ về sau request mới.
- **Stale DB cache**: local revision thấp hơn server.
- **Stale UI state**: model đổi nhưng view không reflect vì lifecycle/binding.
- **Stale auth/session**: request thuộc generation cũ.
- **Stale background work**: job còn trong queue của account/logout cũ.

Mỗi loại cần đặt breakpoint ở điểm **guard riêng**, không dùng một Boolean `isStale` mơ hồ.

## 18. Android Jetpack Compose, Flow và recomposition: đặt breakpoint đúng nơi

### 18.1. Recomposition không phải lỗi tự thân

Một Composable có thể được gọi lại do state đọc trong composition thay đổi. Breakpoint trong `@Composable fun DraftScreen(...)` có thể hit nhiều lần **dù user chỉ bấm một nút**. Đếm số lần hit `body` không trực tiếp đo số thao tác lưu report, càng không chứng minh có duplicate network mutation.

### 18.2. Một ví dụ UI

~~~kotlin
data class DraftUiState(
    val accountId: String,
    val generation: Long,
    val draftId: String?,
    val title: String,
    val isSyncing: Boolean
)

class DraftViewModel(
    private val repository: DraftRepository
) : androidx.lifecycle.ViewModel() {
    private val _uiState = kotlinx.coroutines.flow.MutableStateFlow(
        DraftUiState("", 0L, null, "", false)
    )
    val uiState: kotlinx.coroutines.flow.StateFlow<DraftUiState> =
        _uiState

    fun showDraft(next: DraftUiState) {
        _uiState.value = next
    }
}
~~~

**Chú ý:** skeleton này **cố ý chưa có session guard** trong `showDraft`; nếu callback A gọi sau login B, nó có thể overwrite B. Hãy đặt breakpoint ngay trước `_uiState.value = next`, xem `next.accountId/generation` và `_uiState.value.accountId/generation`, rồi sửa bằng reducer/guard theo owner. Không viết actual fix bằng cách đặt delay trong View.

### 18.3. StateFlow và collector

`StateFlow` giữ **giá trị hiện tại**, không phải nhật ký mọi giá trị từng đi qua; update nhanh có thể conflated đối với collector. Nếu khi debug “không thấy một state trung gian”, chưa chắc `emit` không xảy ra. Để điều tra:

1. Break tại state producer/reducer để biết **lúc set**.
2. Kiểm `StateFlow.value` ngay sau update (nếu paused).
3. Kiểm lifecycle của collector ở screen.
4. Kiểm UI có biến state thành biểu diễn khác hay giữ stale remembered value.
5. Dùng trace event sequence/test Turbine hoặc recorder khi cần lịch sử emissions.

### 18.4. `remember` và `rememberSaveable`

Một `remember` value gắn composition lifetime, không giống `SavedStateHandle` hoặc Room; `rememberSaveable` cứu một số state qua recreation theo cơ chế saved state nhưng không thay durable store cho payload chưa sync. Khi giao diện khôi phục sai sau rotation, đặt breakpoint ở **model creation và saved-state restore**, không chỉ trong composable render.

### 18.5. Android Studio Compose debugger

Android Studio hỗ trợ hiển thị thông tin parameters/state của Composable khi debugger dừng trong hàm; một số tooling giúp phân tích lý do recomposition tùy version. Dùng công cụ để xác định **tham số nào thay đổi**, sau đó kiểm producers/owners. Không dùng “number of recompositions” làm oracle duy nhất cho bug network/data.

### 18.6. Thứ tự kiểm khi màn sai

~~~text
Repository state correct?
  No  -> inspect network mapper, DB, owner/version logic.
  Yes -> ViewModel StateFlow correct?
            No  -> inspect reducer, job/lifecycle, stale callback.
            Yes -> Composable sees latest state?
                      No  -> collector lifecycle / scope / remembered state.
                      Yes -> layout/render transformation problem.
~~~

## 19. Android lifecycle, permissions và tiến trình: debug đúng loại restart

### 19.1. Activity recreation khác process death

Rotation/config change có thể recreate Activity, nhưng **process/coroutines/singletons có thể còn**. OS process death làm mất heap và tasks trong RAM. Nếu debug một lỗi “nháp mất sau khi app bị kill”, đặt breakpoint ở `Activity.onCreate`, ViewModel init, repository hydrate và DB read; dùng test device/emulator để tạo đúng loại termination.

### 19.2. Saved state và durable state

~~~text
onCreate(savedInstanceState != null)
  -> restore small UI navigation/form-state
  -> repository reads DRAFT-101 from Room
  -> outbox reads pending SYNC-301
  -> UI derives state for current authenticated account
~~~

Nếu một `SavedStateHandle` có draft text nhưng Room trống, **user data chưa được persist bền**; debugger ở saved-state restore không chứng minh offline storage hoạt động. Ngược lại Room có draft nhưng UI không hiện có thể là lỗi session/collector.

### 19.3. Permissions có thể thay khi app không chạy

Android one-time permission có thể bị thu hồi và **hệ thống có thể kết thúc process**, không nhất thiết callback tại điểm permission check xảy ra. Test/debug:

1. Ghi `permissionState` và `requestId` trước khi mở camera.
2. User thay đổi quyền trong Settings hoặc OS revoke.
3. App restart/reenter.
4. Đặt breakpoint tại **recheck permission** trước khi sử dụng tài nguyên.
5. Xác minh draft/owner không mất và không khởi động camera khi denied.

Không gọi mọi process death là do permission; kiểm OS settings và app lifecycle log để phân biệt.

### 19.4. WorkManager

Một WorkManager job có thể chạy ở process/lifecycle khác thời điểm user bấm Sync. Breakpoint trong Worker cho biết job chạy lúc nào **trong phiên debug**, nhưng không bảo đảm OS chạy đúng thời gian đó ngoài thực tế. Quan sát **WorkInfo state, constraints, operation ID, attempt count, outbox row**, không dựa thread name hoặc spinner.

### 19.5. App force-stop và debug attachment

`adb shell am force-stop` khác low-memory process kill: force-stop ảnh hưởng việc job được phép chạy lại. Dùng nó để kiểm một nhánh riêng, **không** suy “WorkManager luôn khởi động tự động sau LMK” từ kết quả force-stop. Khi app process đổi PID, Android Studio có thể không còn attached đúng process mới; kiểm lại attachment.

## 20. Lưu trữ: kiểm DB, file và transaction thay vì tin toast “Đã lưu”

### 20.1. Điểm debug cho một nháp ngoại tuyến

~~~mermaid
sequenceDiagram
  participant UI as DraftScreen
  participant VM as ViewModel
  participant REPO as Repository
  participant DB as Room/CoreData/SQLite
  participant OUT as Outbox
  UI->>VM: User taps Save DRAFT-101
  VM->>REPO: Save domain draft
  REPO->>DB: Begin transaction / write draft
  REPO->>OUT: Insert SYNC-301 in same DB scope
  DB-->>REPO: Commit success/failure
  REPO-->>VM: Persisted result
  VM-->>UI: LocalSaved only after commit
~~~

Nếu toast “Đã lưu” xuất hiện trước DB commit, đó là bug UI correctness. Đặt breakpoint ở **sau transaction commit** và **trước phát UiState.LocalSaved**, dùng read-only DB check để xác nhận row/version. Không nhầm `flush()` trong một file với DB transaction commit hoặc server ACK.

### 20.2. Room và DAO

~~~kotlin
data class DraftRow(
    val id: String,
    val ownerId: String,
    val localRevision: Long,
    val title: String
)

suspend fun validateBeforeSave(
    row: DraftRow,
    currentAccount: String
) {
    check(row.ownerId == currentAccount) {
        "Owner mismatch"
    }
    check(row.localRevision >= 0L)
}
~~~

Đặt condition breakpoint chỉ khi `row.id == "DRAFT-101"`. Khi bước vào DAO, **suspend function** có thể resume ở thread khác; kết quả transaction phải được quan sát sau khi hàm trả hoặc qua DB inspector. Mã không bao gồm Room annotations/transaction thực: chỉ minh họa bất biến trước commit.

### 20.3. SQLite/Core Data file != memory object

Một in-memory object bị sửa trước khi `save()/commit` chưa chắc được ghi bền. Với iOS Core Data/SwiftData context, quan sát object change tracking và transaction save/error; với Android Room, quan sát DB row sau transaction. Kiểm migration/version, WAL hoặc pending operation khi có dữ liệu test phù hợp. **Không sửa trực tiếp SQLite file** của app khi debugger đang chạy để “khắc phục”; có thể phá transaction invariants.

### 20.4. File và attachment

Ảnh `PHOTO-201` có thể đã được ghi staging file nhưng DB row chưa tồn tại, hoặc DB đã tham chiếu đường dẫn file chưa durable. Nếu user thấy ảnh sau restart không load, xem:

- Path/file scope đúng owner A không?
- Tệp có tồn tại, size/checksum fixture đúng không?
- DB đã commit reference/checksum chưa?
- Có cleanup job xoá nhầm tệp chưa sync không?
- URI permission/file protection còn hiệu lực không?

Một watch `file.exists()` có thể gọi I/O và thay timing; tốt hơn chụp read-only snapshot tại adapter/tracing test.

### 20.5. Tránh việc inspect làm sửa state

Các debugger expression như `db.clearAllTables()`, `context.reset()`, `repository.retryAll()` có side effects; không dùng chúng chỉ để xem state. Với test fixture, có thể tạo endpoint/debug screen read-only liệt kê **id, owner scope, revision, sync status** đã redacted, dễ tái hiện hơn lệnh console tùy tiện.

## 21. Network, authentication và stale response: một ca cần nhiều điểm dừng

### 21.1. Bắt đầu ở request metadata, không bắt ở full token

~~~text
start:
  request=REQ-401
  owner=A
  sessionGeneration=7
  operationType=GET_DRAFT
  entityVersionRequested=v3

complete:
  responseOwner=A
  responseRevision=v3
  currentOwner=B
  currentSessionGeneration=8
  decision=DISCARD_STALE
~~~

Không in `Authorization: Bearer ...` hoặc refresh token ra LLDB/Logcat. Khi xem auth failures, debug **tokenVersion, auth outcome 401/403, session generation, refresh count**, không lấy token value làm evidence.

### 21.2. 401/403 không cùng nhánh

Một 401 có thể dẫn tới **single-flight refresh**, 403 là authorization denied theo server contract. Breakpoints có ích:

1. Khi response adapter map status → `AuthExpired/Forbidden`.
2. Trước AuthCoordinator kiểm **failed token version vs current token version**.
3. Trước bắt đầu refresh cho cùng session generation.
4. Sau refresh thành công, **trước secure-store commit** (kiểm logout/relogin race).
5. Trước retry request cần auth, không đổi owner/idempotency key.

Một HTTP 200 không đủ chứng minh result có quyền apply vào UI B: vẫn cần owner/generation guard.

### 21.3. Lost ACK khi gửi mutation

Với `SYNC-301`, backend có thể commit rồi response mất. Khi debugger dừng trước retry, xem:

~~~text
pendingOperation.id = SYNC-301
pendingOperation.owner = A
pendingOperation.idempotencyKey = stable
pendingOperation.state = UnknownOutcome
backendOperationLookup = Pending / Committed / Unknown
~~~

**Timeout client ≠ server rollback**. Không tạo new idempotency key ở retry. Backend integration test query server count để chứng minh exactly-one intended effect; debugger client một mình không chứng minh server đã commit.

### 21.4. Timeout khi debugger đang pause

Client có timeout 3s, debugger pause 20s; từ góc nhìn wall clock/socket/server, deadline có thể trôi qua. Nếu thấy timeout sau Continue, không tự kết luận network production có latency 20s. Ghi **debuggerPausedDuration** trong test notes và xác nhận trong normal run/fake clock.

### 21.5. Callback response cũ và UI mới

Đặt breakpoint ở reducer:

~~~kotlin
fun mayApply(
    responseOwner: String,
    responseGeneration: Long,
    activeOwner: String,
    activeGeneration: Long
): Boolean =
    responseOwner == activeOwner &&
    responseGeneration == activeGeneration
~~~

Code pure giúp **kiểm hypothesis**. Nếu breakpoint thấy `responseOwner=A`/`activeOwner=B`, test mong `false`. Fix ở kiến trúc state flow/ownership, không “tự làm mới UI sau 500ms”.

## 22. Runtime diagnostics bổ trợ: Logcat, os_log, View Hierarchy, profiler

### 22.1. Khi nào breakpoint là công cụ sai?

| Triệu chứng | Ưu tiên | Tại sao không chỉ breakpoint? |
|---|---|---|
| Race biến mất khi pause. | Structured tracing/fake scheduler. | Pause đổi timing. |
| ANR/hang/long frame. | Perfetto/Android Vitals/Instruments/Time Profiler. | Breakpoint khiến mọi frame chậm. |
| Memory leak/OOM. | Heap/memory profiler, Android Memory Profiler, Xcode Memory Graph/Instruments. | Một object snapshot không cho lifetime graph. |
| Auto Layout/SwiftUI frame sai. | Xcode View Hierarchy/preview, Android Layout Inspector. | Variables chưa chỉ ra rendered frame. |
| Network 503/timeout. | Sandbox request tracing/HTTP client diagnostics. | Debugger client không có server outcome. |
| Crash trên release. | Symbolicated crash/ANR reports, test variant. | Không có debuggable process để attach. |
| Background task chạy trễ. | OS scheduler logs/work status + DB/outbox. | Pause app thay OS scheduling. |

### 22.2. Logcat và `os_log`

Android Logcat/Log.d và Apple Unified Logging (Logger/`os_log`) hữu ích cho trình tự sự kiện. Tuy nhiên logging có chi phí, dữ liệu ở console/bug report có thể lưu lâu; production nên dùng **privacy levels/redaction**, không in PII, access tokens, full request body hoặc tọa độ. Không biến debug-only verbose logs thành release logs vô điều kiện.

### 22.3. Profiler không phải “watch lớn”

Memory profiler/heap graph đo allocation/lifetime, không chỉ giá trị hiện tại; CPU profiler xem time/call stacks theo sample. Một breakpoint đo “function chạy 30ms” thường sai vì đã dừng đồng hồ/timing, nên dùng profiler/benchmark với điều kiện thống nhất.

### 22.4. Layout Inspector trên Android

Với Compose/Views, Android Studio Layout Inspector giúp nhìn hierarchy, view properties và một số thông tin recomposition tùy version. Nếu `UiState.title="B"` nhưng text hiển thị A, kiểm binding/remembered state và hierarchy. Nếu `UiState.title="A"` từ repository, layout inspector không giải quyết gốc dữ liệu.

### 22.5. View hierarchy trên Apple

Xcode Debug View Hierarchy giúp xem layout khi UI bị che/chồng, constraints và view frames. Nó không tự xác nhận auth/data ownership; dùng cùng watch model và request generation. Một UI có frame đúng nhưng chứa dữ liệu tài khoản khác là lỗi bảo mật/reducer, không phải Auto Layout.

### 22.6. Diagnostics không thay test

Một bug được sửa khi có **regression test** fail trên code cũ và pass trên code mới, tái hiện được trong điều kiện không có debugger. Logs và breakpoint là công cụ tìm nguyên nhân; **không là bằng chứng duy nhất** cho tính đúng đắn lâu dài.

## 23. Ca điều tra mẫu: callback của A ghi đè màn B sau khi đổi tài khoản

### 23.1. Mã có chủ đích tạo bug

~~~kotlin
data class DraftPayload(
    val ownerId: String,
    val draftId: String,
    val revision: Long,
    val title: String
)

class UnsafeDraftPresenter(
    private val api: DraftApi
) {
    var state = DraftPayload("", "", 0L, "")
        private set

    suspend fun load(id: String) {
        val response = api.fetch(id)
        state = response    // BUG: no owner/session check.
    }
}

interface DraftApi {
    suspend fun fetch(id: String): DraftPayload
}
~~~

**Bug** không nằm ở HTTP status: response A có thể hợp lệ khi được tạo, nhưng không còn hợp lệ để áp vào màn B sau logout. Vì mẫu chỉ là Kotlin class, không có coroutine scope/UI subscription; cần đưa nó vào ViewModel test để chứng minh actual UI effect. Cùng nguyên tắc áp dụng cho SwiftUI state-holder.

### 23.2. Đặt bốn breakpoint

| Điểm | Khi nào dừng | Xem state |
|---|---|---|
| BP1: trước `api.fetch` | A bắt đầu request. | request ID, `ownerAtStart=A`, `sessionGen=7`. |
| BP2: login B | B trở thành active. | `activeOwner=B`, `sessionGen=8`. |
| BP3: sau `api.fetch` | Response A đã về. | `response.ownerId=A`, `activeOwner=B`. |
| BP4: trước `state=response` | Sắp áp response. | Guard, call stack và target state. |

Nếu BP3/BP4 xảy ra **sau** BP2 theo fixture, root cause là **không có owner/generation guard** trước commit UI state, không phải lỗi JSON mapper. Bằng chứng còn phải xác nhận state B thật sự bị thay sau BP4, và backend ACL đã phân biệt A/B.

### 23.3. Sửa bằng immutable request context

~~~kotlin
data class SessionSnapshot(
    val accountId: String,
    val generation: Long
)

data class DraftUiSnapshot(
    val accountId: String,
    val generation: Long,
    val payload: DraftPayload?
)

class GuardedDraftPresenter(
    private val api: DraftApi,
    private val currentSession: () -> SessionSnapshot
) {
    var state = DraftUiSnapshot("", 0L, null)
        private set

    suspend fun load(id: String) {
        val started = currentSession()
        val response = api.fetch(id)
        val now = currentSession()
        if (now != started || response.ownerId != started.accountId) {
            return // Response no longer applies to current UI.
        }
        state = DraftUiSnapshot(now.accountId, now.generation, response)
    }
}
~~~

Đây là **giải pháp domain minh họa**; production cần bảo vệ backend ACL, xử lý cancellation và failures (không nuốt `CancellationException`), thêm UI request generation khi nhiều queries cùng session, giữ DB/cache account scoped. Nếu `api.fetch` là mutation, vẫn cần reconcile server side effect dù bỏ UI response cũ.

### 23.4. Regression test với controlled responses

~~~kotlin
// Pseudocode: a fake DraftApi holds requests until released.
// 1. Start REQ-401 as A; suspend fake fetch.
// 2. Switch session to B/gen8.
// 3. Update UI B with REQ-402 result.
// 4. Release A's response after B's result.
// 5. Assert presenter still shows B, never A data.
// 6. Assert A response classified as discarded.
~~~

Mẫu đề xuất **giữ test deterministic** bằng barrier/deferred completion, không sleep 900ms thật. Nếu test fail trên code cũ và pass trên guard mới **mà không có debugger**, mới xem fix được kiểm chứng.

### 23.5. Ca tương tự trên iOS

~~~swift
struct RequestIdentity: Equatable {
    let account: String
    let sessionGeneration: UInt64
    let queryGeneration: UInt64
}

func mayApply(
    started: RequestIdentity,
    current: RequestIdentity
) -> Bool { started == current }
~~~

Đặt breakpoint ở `mayApply`/SwiftUI model `apply`, watch `started/current`. Xcode LLDB `frame variable started current` có thể đọc dữ liệu khi đang ở đúng frame. Khi fake Task trả result A sau login B, `mayApply` phải false; `task.cancel()` không thay thế identity guard.

### 23.6. Biên bản chẩn đoán

~~~text
Hypothesis: REQ-401 (owner A / session 7) overwrites B state.
Repro condition: B response t300ms; A response t900ms.
BP1 expected: REQ-401 captured owner=A, gen=7.
BP2 expected: active owner=B, gen=8.
BP3 expected: response owner=A, active owner=B.
BP4 expected: unsafe presenter writes without guard.
Root cause (to confirm): Missing request/session owner validation.
Fix: Reject stale UI result before state mutation.
Regression: Controlled-order test passes without debugger.
~~~

Đây là **mẫu cách điền**, không phải log đã thu từ điện thoại thật. Với tài khoản thật, các ID cần pseudonymize, không đính kèm token/ảnh/nguyên response body vào bug ticket.

## 24. Ma trận 40 ca: chọn breakpoint, watch và oracle theo triệu chứng

Các ca `T01–T40` là **kế hoạch kiểm thử/điều tra**, không phải kết quả thiết bị. Mỗi ca có một trigger và oracle riêng; chạy unit/controlled fake trước rồi xác minh adapter/OS thật khi phù hợp.

### 24.1. T01–T10: breakpoint/stepping

| Ca | Điều kiện | Breakpoint/watch gợi ý | Oracle |
|---|---|---|---|
| **T01** | Hàm không hit breakpoint dự kiến. | Check target/build/PID/symbols. | Điểm dừng đúng source line. |
| **T02** | Lỗi xảy ra ở iteration 1000. | Conditional BP với `item.id`. | Chỉ dừng item cần. |
| **T03** | Dòng `state=updated` chưa đổi state. | Stop before line, Step Over, watch version. | State đổi **sau** assignment. |
| **T04** | Không biết ai gọi `saveDraft`. | Method/line BP và call stack. | Xác định caller chain. |
| **T05** | App throw `IllegalStateException`. | Exception BP scoped. | Stack gần throw, phân biệt caught. |
| **T06** | Loop 6 lần, ignore 5 hits. | Hit-count setup, simple loop. | Dừng ở hit #6 theo semantics công cụ. |
| **T07** | Condition chỉ có ở owner A. | BP pure condition `owner=="A"`. | Không hit B; không mutate state. |
| **T08** | Race biến mất khi suspend. | Auto-continue logpoint. | Có thứ tự event và không pause. |
| **T09** | Variables pane trống. | Chọn đúng thread/frame. | Local vars hiện tại frame. |
| **T10** | `Evaluate Expression` có side effect. | Pure watch/read-only snapshot. | Không sửa DB/runtime khi chỉ xem. |

### 24.2. T11–T20: Watches và UI state

| Ca | Điều kiện | Breakpoint/watch gợi ý | Oracle |
|---|---|---|---|
| **T11** | Owner A/request cũ khi B login. | Watch `startedOwner/currentOwner`. | Không apply A result vào B. |
| **T12** | UI version v3 sau DB v4. | Watch `ui.version`, DB read-only. | Xác định stale layer. |
| **T13** | StateFlow phát nhiều lần nhanh. | BP producer, trace emissions. | Không suy thiếu emission từ collector. |
| **T14** | Composable `body` hit 30 lần. | Inspect state dependencies. | Không coi 30 recompositions là 30 uploads. |
| **T15** | SwiftUI state reset khi route đổi. | BP view/scene/model creation. | Xác định identity/lifecycle đúng. |
| **T16** | Observable model đổi nhưng UI không. | Check binding/instance identity. | UI đọc đúng model/property. |
| **T17** | iOS frames chồng dù state đúng. | Xcode View Hierarchy. | Layout issue, không phải network. |
| **T18** | Android Layout Inspector text cũ. | Watch repository/VM + hierarchy. | Tách data source và render. |
| **T19** | StateFlow mới, UI cũ. | Check collector lifecycle/remember. | UI cập nhật khi active collection. |
| **T20** | Một watch gọi getter có I/O. | Replace pure snapshot. | Debugger không tạo request mới. |

### 24.3. T21–T30: concurrency, lifecycle và storage

| Ca | Điều kiện | Breakpoint/watch gợi ý | Oracle |
|---|---|---|---|
| **T21** | Coroutine resume ở thread khác. | Watch Job/op ID và stack. | Không nhầm thread ID với owner. |
| **T22** | Pause ở mutex tạo “deadlock”. | Non-debug trace + lock state. | Phân biệt debugger-induced wait. |
| **T23** | Actor reenters khi `await` refresh. | BP before/after await, generation. | Không ghi token phiên cũ. |
| **T24** | Rotation tạo Activity mới. | BP onCreate/VM init/restore. | UI restored, process có thể còn. |
| **T25** | OS process kill khi draft đang sửa. | BP cold start/DB read. | Draft đã commit còn sau restart. |
| **T26** | Camera one-time permission revoked. | BP recheck permission. | Không dùng camera khi denied, draft còn. |
| **T27** | Room transaction fail. | BP after commit/repository outcome. | UI không báo Saved trước commit. |
| **T28** | File staging có nhưng DB chưa attach. | Inspect file/row/checksum read-only. | Không Attached nếu chưa valid. |
| **T29** | Worker retry sau background. | WorkInfo/outbox/attempt diagnostics. | Không gửi trùng operation. |
| **T30** | Local cache A được đọc ở B. | BP cache key/owner guard. | Cache partition theo account. |

### 24.4. T31–T40: network, tools và release

| Ca | Điều kiện | Breakpoint/watch gợi ý | Oracle |
|---|---|---|---|
| **T31** | Q-old về sau Q-new. | BP reducer, request generation. | Q-new result giữ nguyên. |
| **T32** | HTTP 401 gọi refresh hai lần. | BP AuthCoordinator, count refresh. | Single-flight cùng generation. |
| **T33** | A logout/B login lúc refresh A chưa xong. | BP secure-store commit. | A token không lưu vào B. |
| **T34** | POST server commit nhưng client timeout. | BP outbox + server audit. | Same key, server count 1. |
| **T35** | 403 được xem là retryable. | BP HTTP status mapper. | Không spam retry, không vượt ACL. |
| **T36** | Xcode `po` chậm làm đổi timing. | Compare `frame variable`/`po` và no-debug. | Race vẫn repro không debugger. |
| **T37** | Native C++ counter ghi sai. | LLDB write watchpoint nếu khả dụng. | Stack tại nơi ghi. |
| **T38** | Crash chỉ có trên release. | dSYM/mapping + crash report. | Symbolication đúng build. |
| **T39** | Đo latency khi giữ breakpoint. | Profiler/benchmark không debugger. | Không dùng pause time làm metric. |
| **T40** | Logpoint in bearer token. | Audit log/watch config. | Không có secret trong artifact. |

### 24.5. Cách dùng ma trận

Mỗi ca cần **precondition, thao tác reproduce, breakpoint location, watch expression/stack, expected state, observed state, fix, regression**. Nếu điều kiện debugger không được kích hoạt, hoặc không có server evidence cho T34, ghi **INCONCLUSIVE**, không gán PASS. Lệnh LLDB/menu tùy version/symbols, phải đối chiếu công cụ thực.

### 24.6. Tránh debugger bias

Không chạy cả 40 full E2E tests với suspend breakpoints mỗi commit. Dùng unit/reducer tests cho owner/version, contract/DB tests cho commit, debugger manual session để tìm root cause, device smoke để xác nhận toolchain, và release-like benchmark/log/crash validation **không giữ breakpoints**.

## 25. Bài thực hành: 18 kịch bản quan sát trạng thái runtime

### 25.1. Fixture chung

Làm trên code mẫu/thiết bị thử được phép, với account **A/gen7**, **B/gen8**, `DRAFT-101` bản A/v3, `REQ-401` của A bắt đầu t=0ms và trả t=900ms, `REQ-402` của B bắt đầu t=100ms và trả t=300ms. `activeOwner` được đọc lúc callback chạy; `ownerAtStart` chụp lúc request bắt đầu. `SYNC-301` là mutation có idempotency key bền và sandbox backend có endpoint truy vấn kết quả. Mọi mốc ms là **virtual time** khi chỉ định; chưa đo thiết bị thật.

**18 ca C1–C18 độc lập**; mỗi ca reset session/DB/network fixtures. Không lấy kết quả đã debug của ca trước thành expected result ca sau. Mục tiêu là nêu **vị trí breakpoint, watch tối thiểu, stack/frame cần chọn, giá trị dự kiến và cách verify không debugger**.

### 25.2. Đề bài C1–C18

| Ca | Triệu chứng/fixture | Câu hỏi |
|---|---|---|
| **C1** | Android BP ở dòng `state=updated`; state vẫn v3 trước step. | Đây chắc là bug chưa? Quan sát gì sau Step Over? |
| **C2** | Loop 8 lần, BP Ignore **3** hits. | Dừng đầu tiên lần thứ mấy? |
| **C3** | Kotlin `saveDraft` được gọi nhưng không biết ai gọi. | Loại BP và stack nào? |
| **C4** | `draft.id=="DRAFT-101"` là item lỗi trong 10.000 items. | Conditional BP an toàn? |
| **C5** | Watch `repository.deleteDraft("DRAFT-101")` để “xem state”. | Vấn đề gì, thay bằng gì? |
| **C6** | Compose body hit 25 lần nhưng network count=1. | Có kết luận app gửi 25 lần không? |
| **C7** | Kotlin coroutine trước/sau `await` chạy trên hai OS threads. | Chắc chắn data race? Nên watch gì? |
| **C8** | B response t300ms, A response t900ms. | Watch nào chứng minh cần discard A? |
| **C9** | A logout/B login khi refresh A pending, rồi chuẩn bị ghi token. | Đặt BP ở đâu? Guard trường nào? |
| **C10** | UI báo “Đã lưu” nhưng Room transaction error. | Điểm gốc ở đâu? |
| **C11** | Rotation recreate Activity, DB vẫn có draft. | Nhìn onCreate đủ chứng minh process death? |
| **C12** | Camera one-time permission revoked khiến process bị kill. | Restart đặt BP ở đâu để không dùng quyền cũ? |
| **C13** | LLDB muốn đọc local `incoming.revision`, không chạy method. | Lệnh nào và tránh lệnh nào? |
| **C14** | Swift actor chờ `await refresh`, user đổi session. | Vì sao actor vẫn có thể lỗi? |
| **C15** | SwiftUI model đúng nhưng label bị view khác che. | Công cụ ngoài watch? |
| **C16** | C++ `retry_counter` tăng bất thường. | Watchpoint khác Watches thế nào? |
| **C17** | POST `SYNC-301` timeout, có thể server đã commit. | Làm sao xác định đúng outcome? |
| **C18** | Race biến mất khi suspend BP nhưng còn trên release-like run. | Đã fix chưa, làm gì tiếp? |

### 25.3. Bài nộp

1. Lập bảng C1–C18: **hypothesis, breakpoint type/location, watch, expected value, frame/stack, side-effect risks, regression**.
2. Vẽ hai sơ đồ **A request → B login → A response late** và **local save → DB transaction → UI Saved**.
3. Nêu ít nhất **ba nơi breakpoint làm sai timing** (mutex, network timeout, UI hot loop) và cách chuyển sang logpoint/test harness.
4. Với C8/C9, ghi đủ **ownerAtStart, currentOwner, sessionGeneration**; C17 ghi **outbox status, server commit evidence, stable key**.
5. Dùng LLDB `frame variable`/`thread backtrace` trong lời giải iOS, Android Studio Watches trong lời giải Android.
6. Đề xuất tối thiểu **sáu regression tests** chạy không debugger (A/B isolation, same-account relogin, late result, DB rollback, permission restore, idempotency).

### 25.4. Điều kiện đạt

Bài làm đạt khi chọn breakpoint **đúng nơi xảy ra mutation/guard**, hiểu frame/thread của biến, không dùng expression có side effect, phân biệt RAM/DB/server và xác nhận fix bằng test không debugger. Chỉ nói “đặt breakpoint trên mọi dòng” chưa đủ.

## 26. Đáp án thực hành C1–C18

### 26.1. Bảng lời giải

| Ca | Breakpoint / Watch | Kết luận / Cách kiểm |
|---|---|---|
| **C1** | BP trước `state=updated`; watch `state.version`. | **Chưa chắc bug**: tại BP assignment chưa chạy. Step Over rồi xem v4; nếu vẫn v3 mới xét nhánh/copy/reference khác. |
| **C2** | Ignore **3** hits trên loop được xác định. | **Dừng đầu tiên ở hit #4**, nếu IDE dùng semantics “ignore first N”; phải đọc option cụ thể. |
| **C3** | Line BP tại entry `saveDraft` + call stack; method BP nếu cần. | Chọn frame caller, xem request/caller, không đoán từ UI. |
| **C4** | Condition `draft.id == "DRAFT-101"`. | Dừng item cần, không dùng I/O/mutation trong condition. |
| **C5** | Không dùng deleting watch. Watch `draft.id`, `repository.currentDraftRevision`/snapshot pure. | Evaluate có thể **xóa bản nháp thật**, nên phải tránh side effect. |
| **C6** | BP tại `repository.enqueueUpload`, không đếm Compose body. | Network count=1, **không** kết luận 25 requests chỉ từ 25 recompositions. |
| **C7** | Watch coroutine/operation ID, owner/generation và stack. | Đổi thread sau suspension **không tự chứng minh data race**. |
| **C8** | BP trước reducer; watch `response.owner=A`, `activeOwner=B`, gen7/gen8. | Discard A response ở t900, giữ B state từ t300. |
| **C9** | BP trước secure-store commit/refresh result; watch `refreshOwner=A` và `activeOwner=B`, gen7/gen8. | Không lưu A token vào phiên B. |
| **C10** | BP sau repository transaction outcome, trước UI `Saved`. | Nếu DB fail phải giữ DraftPending/Error, không báo persisted. |
| **C11** | BP Activity recreate và process/DB init; theo dõi process identity. | Rotation **không** chứng minh low-memory process death. |
| **C12** | BP khi cold-start ở permission recheck, trước mở camera. | OS permission revoked → không dùng camera, draft từ DB còn. |
| **C13** | `(lldb) frame variable incoming` hoặc `frame variable incoming.revision`. | Đọc locals trước; tránh `po someMutatingMethod()`/`expression` có side effect. |
| **C14** | BP trước/sau await, watch actor owner/generation. | Actor có thể **reenter** khi await; refresh cũ không được commit vào gen mới. |
| **C15** | Xcode Debug View Hierarchy + variable view. | Nếu model đúng mà label bị che → layout/view issue, không phải state API. |
| **C16** | LLDB native **write watchpoint** trên biến có địa chỉ hợp lệ, xem thread backtrace. | Watches chỉ xem khi paused; watchpoint dừng khi memory bị ghi (tùy hardware). |
| **C17** | BP outbox UnknownOutcome, query server status/audit. | Giữ `SYNC-301` stable key, không tạo báo cáo trùng; client timeout chưa xác nhận commit. |
| **C18** | Thay suspending BP bằng logpoint/tracing hoặc deterministic barrier test. | **Chưa fix** vì bug còn trên no-debug run. |

### 26.2. C1: sự khác nhau trước/sau dòng gán

~~~kotlin
val updated = state.copy(version = 4)
state = updated // breakpoint here
showVersion(state.version)
~~~

Khi debugger dừng **ở** `state = updated`, watch `state.version=3` có thể hoàn toàn đúng. Sau Step Over, nếu assignment đã thực thi và reference/state context không bị tối ưu/đổi, `state.version` mong đợi là **4**. Nếu UI vẫn v3, debug **listener/collector/render** tiếp, không sửa gán khi chưa có evidence.

### 26.3. C2/C4: tránh nhiễu bằng condition và hit count

~~~text
For a known loop:
  initial hits = 0
  ignore first 3 hits
  hit #1, #2, #3: continue
  hit #4: first stop

For DRAFT-101:
  condition: draft.id == "DRAFT-101"
  observed local fields only
  no function with side effect in condition
~~~

Nếu Studio/Xcode hiển thị điều kiện “Break when hit count equals N” thay vì “Ignore N”, semantics thay đổi. Hãy kiểm bằng loop nhỏ trước khi gỡ lỗi thật.

### 26.4. C6/C7: Compose render và coroutine thread không là logical operation count

Một Composable chạy lại 25 lần có thể chỉ render thay đổi state, không gửi 25 HTTP calls. `networkUploadCount=1` chỉ chứng minh một request trong fixture đo được; vẫn nên kiểm repository/outbox/server count nếu cần exactly-once. Tương tự, coroutine resume trên Thread 1 rồi Thread 6 là bình thường; bug chỉ có khi **shared mutable state bị truy cập/ghi trái isolation hoặc thứ tự nghiệp vụ**, không phải do Thread ID khác.

### 26.5. C8/C9: chặn callback/tokens cũ

~~~text
C8:
  REQ-401 ownerAtStart=A, startedSessionGen=7
  now activeOwner=B, activeSessionGen=8
  shouldApplyUi=false
  expected UI owner=B after t900ms

C9:
  refresh owner=A, generation=7
  tokenStore active owner=B, generation=8
  shouldPersistRefresh=false
  expected token version for B unchanged
~~~

C8 là **UI stale response**, C9 là **auth credential race**; chỉ dùng một global `isLoading` không giải quyết được. Trên Swift, actor serialization không loại reentry sau await, nên vẫn cần compare captured vs current session.

### 26.6. C10: lệnh SAVE thành công ở tầng nào?

~~~mermaid
flowchart TD
    TAP[Tap Save] --> VM[ViewModel sets Saving]
    VM --> REPO[Repository calls DB transaction]
    REPO --> RESULT{DB committed?}
    RESULT -->|Yes| SUCCESS[UiState LocalSaved]
    RESULT -->|No| ERROR[UiState SaveFailed; retain unsynced text]
~~~

Breakpoint ở `UiState.LocalSaved` để xem **chứng cứ transaction commit**, không chỉ `Repository.save` được gọi. Trong một test, ép DB transaction lỗi, assert UI không hiện Saved và draft đã commit trước đó vẫn còn.

### 26.7. C11/C12: lifecycle và quyền

Rotation thường recreate Activity/scene state nhưng process có thể chưa chết; nếu mục tiêu là process death, test cần xác minh **heap/viewmodel đã mất** và app khởi tạo lại từ durable DB. Android one-time permission khi bị thu hồi có thể dẫn đến process termination; **không dựa vào permission callback luôn tới**. Cold-start phải recheck `checkSelfPermission`/authorization tương ứng trước khi dùng camera.

### 26.8. C13/C16: đúng lệnh LLDB

~~~text
(lldb) thread backtrace
(lldb) frame variable incoming
(lldb) frame variable incoming.revision
(lldb) watchpoint set variable retry_counter
(lldb) watchpoint list
~~~

Chỉ dùng lệnh watchpoint khi `retry_counter` có memory location và hardware hỗ trợ. Trong một hàm Swift mà biến `incoming` bị tối ưu, LLDB có thể không in được tất cả fields—chọn Debug symbols/đúng frame. `frame variable` thường phù hợp đọc locals hơn việc gọi `po repository.doSomething()`, vì `po` có thể evaluate code.

### 26.9. C15: đúng state nhưng sai layout

Nếu LLDB/Observation model đã có `visibleTitle="B"`, nhưng label hiển thị A do view cũ chồng lên view mới, View Hierarchy có thể chỉ ra overlay/view identity. Test thêm navigation/scene lifecycle và UI snapshot, không tự tạo API retry vì layout.

### 26.10. C17: UnknownOutcome

~~~text
Client request SYNC-301 -> timeout.
What debugger knows:
  transport attempt did not receive ACK.
What debugger does NOT know:
  server commit happened or not.

Correct next step:
  query operation status on sandbox server
  or retry with SAME idempotency key under contract
  assert at most 1 server record
~~~

Đừng đánh dấu mutation “ConfirmedFailure” rồi phát key mới; cũng đừng đánh dấu “Synced” khi chưa có xác nhận. Khi response A đến muộn sau B login, vẫn cần reconcile effect A **trong scope A** mà không đưa kết quả vào B.

### 26.11. C18: thử lại không debugger

Một suspend breakpoint có thể kéo dài mọi network deadline, giữ mutex trong 10 giây hoặc serializes race. Do đó:

1. Viết test fake transport thả results đảo thứ tự, không sleep.
2. Chạy regression với debugger tắt.
3. Nếu bug còn, thu structured logpoint/ring buffer và crash/time trace đã làm sạch.
4. So sánh state trước/sau guard và sửa logic, không chỉ thay đổi tốc độ.

**Kết luận lời giải:** debugger giúp tìm **ai** ghi state **khi nào**; regression test mới chứng minh ứng dụng **không còn vi phạm bất biến** khi debugger không can thiệp.

## 27. Test harness kiểm tra giả thuyết mà không phụ thuộc breakpoint

### 27.1. Vì sao phải có một phép thử không debugger?

Breakpoints có thể pause threads, thay đổi timeout và serializes callbacks; nếu fix chỉ được kiểm bằng Step Over, dữ liệu có thể vẫn sai trên release. Hãy dùng **controlled transport**, **virtual clock**, **DB fixture**, **owner-scoped session** để tái lập thứ tự rồi assert state. Debugger dùng để tìm điểm sai; test harness dùng để bảo vệ fix lâu dài.

### 27.2. Kotlin fake service cho late responses

~~~kotlin
import kotlinx.coroutines.CompletableDeferred

data class ReceivedDraft(
    val owner: String,
    val title: String
)

class ControlledDraftService {
    private val waiting =
        mutableMapOf<String, CompletableDeferred<ReceivedDraft>>()

    suspend fun fetch(requestId: String): ReceivedDraft =
        waiting.getOrPut(requestId) {
            CompletableDeferred()
        }.await()

    fun release(requestId: String, draft: ReceivedDraft) {
        val deferred = waiting[requestId]
            ?: error("Request was not started")
        check(deferred.complete(draft))
    }
}
~~~

Fixture này chỉ mô phỏng **in-process** completion, không có HTTP/DB thật. Nó cố ý **không tự cancel old request** để chứng minh owner/generation guard vẫn phải hoạt động khi callback về trễ.

### 27.3. Kotlin state-holder có guard

~~~kotlin
class DraftScreenMachine {
    var account = "A"
        private set
    var sessionGeneration = 7L
        private set
    var visibleTitle = ""
        private set

    fun loginB() {
        account = "B"
        sessionGeneration = 8L
        visibleTitle = ""
    }

    suspend fun load(
        service: ControlledDraftService,
        requestId: String
    ) {
        val capturedOwner = account
        val capturedGeneration = sessionGeneration
        val result = service.fetch(requestId)
        if (account == capturedOwner &&
            sessionGeneration == capturedGeneration &&
            result.owner == capturedOwner) {
            visibleTitle = result.title
        }
    }
}
~~~

**Giới hạn:** code chỉ đơn giản hóa một UI stream, chưa có query generation, cancellation, dispatcher isolation, concurrent DB mutation hoặc backend ACL. Test này không chứng minh server đã ủy quyền đúng; chỉ chứng minh **state-holder không áp response A sang B**.

### 27.4. Kotlin coroutine test (virtual scheduling)

~~~kotlin
import kotlinx.coroutines.launch
import kotlinx.coroutines.test.runCurrent
import kotlinx.coroutines.test.runTest
import kotlin.test.Test
import kotlin.test.assertEquals

class LateDraftResponseTest {
    @Test
    fun oldAccountResultMustNotOverwriteNewSession() = runTest {
        val api = ControlledDraftService()
        val machine = DraftScreenMachine()

        val requestA = backgroundScope.launch {
            machine.load(api, "REQ-401")
        }
        runCurrent() // fake request A now suspended

        machine.loginB()
        val requestB = backgroundScope.launch {
            machine.load(api, "REQ-402")
        }
        runCurrent() // fake request B now suspended

        api.release("REQ-402", ReceivedDraft("B", "B's note"))
        runCurrent()
        assertEquals("B's note", machine.visibleTitle)

        api.release("REQ-401", ReceivedDraft("A", "A's draft"))
        runCurrent()
        assertEquals("B's note", machine.visibleTitle)

        requestA.cancel()
        requestB.cancel()
    }
}
~~~

Mẫu dùng `runTest`/`backgroundScope`/`runCurrent` của `kotlinx.coroutines.test` và có thể cần chỉnh theo version cụ thể. **Giả định dispatcher test đơn luồng** cho phép state-holder minh họa; production ViewModel nên dùng main-thread/serialized state updates và synchronized session snapshot để tránh data races thật. Nếu test lỗi ngay ở assertion A, debug guard, không sửa test bằng `Thread.sleep`.

### 27.5. Swift guard test không cần mạng

~~~swift
import XCTest

struct UIRequestIdentity: Equatable {
    let owner: String
    let sessionGeneration: UInt64
    let queryGeneration: UInt64
}

func isCurrent(
    request: UIRequestIdentity,
    active: UIRequestIdentity
) -> Bool { request == active }

final class RequestGuardTests: XCTestCase {
    func testLateAccountAResultRejected() {
        let started = UIRequestIdentity(
            owner: "A", sessionGeneration: 7, queryGeneration: 1
        )
        let active = UIRequestIdentity(
            owner: "B", sessionGeneration: 8, queryGeneration: 2
        )
        XCTAssertFalse(isCurrent(request: started, active: active))
    }

    func testSameAccountReloginHasNewGeneration() {
        let old = UIRequestIdentity(
            owner: "A", sessionGeneration: 7, queryGeneration: 1
        )
        let newLogin = UIRequestIdentity(
            owner: "A", sessionGeneration: 9, queryGeneration: 1
        )
        XCTAssertFalse(isCurrent(request: old, active: newLogin))
    }
}
~~~

Hai tests chứng minh pure comparison, không chứng minh Xcode thật có LLDB breakpoints hay SwiftUI binder đã dùng guard. Cần integration test state-holder với fake Task completions được điều khiển trước/sau logout.

### 27.6. Điều khiển Swift Task bằng barrier thay vì sleep

~~~text
Fake transport:
  fetch(REQ-401) suspends on controlled continuation A
  fetch(REQ-402) suspends on controlled continuation B

Test:
  start REQ-401 as A/gen7
  switch to B/gen8; start REQ-402
  resume B with valid B payload -> UI B
  resume A with valid A payload -> UI remains B
~~~

Nếu dùng `withCheckedContinuation`/`withCheckedThrowingContinuation`, continuation phải được resume **đúng một lần**; nên có logic cleanup khi test bị cancel, không gây leak/hang. Đây là **kịch bản**, chưa chứa implementation Swift fake vì test harness cần actor/thread isolation và cancellation policy cụ thể.

### 27.7. Không chỉ test late GET

Sau khi test UI guard, thêm:

- **POST `SYNC-301` server commit rồi ACK mất:** query server count = 1 và retry dùng cùng key.
- **DB commit error:** UI không hiện `Saved` và bản nháp cũ còn nguyên.
- **401 refresh A rồi logout:** old token không được lưu vào B.
- **Swift actor reentry:** old async completion không ghi vào session generation mới.
- **Process death:** draft từ durable DB, không chỉ RAM.
- **Permission revoked:** kiểm OS authorization mới trước camera.

### 27.8. Một anti-test ví dụ

~~~kotlin
// Sai lầm: test sau không kiểm implementation!
repeat(3) { fakeApi.send("REQ-401") }
check(fakeApi.callCount == 3)
~~~

Đoạn này **chỉ chứng minh test code đã gọi ba lần**; nó không kiểm retry policy. Test đúng phải gọi **RetryCoordinator thật** với fake transport/clock, rồi assert số attempts/next eligible time và không có attempt thứ tư sau khi virtual time tăng.

## 28. Viết chẩn đoán như một báo cáo kỹ thuật có thể tái lập

### 28.1. Debugging evidence template

~~~text
Case ID:
Build / branch / commit / build variant:
OS / SDK / device / process:
Feature / account scope / fixture:
Expected behavior:
Observed symptom (sanitized):
Deterministic reproduction steps:
Hypothesis:
Breakpoint location + type:
Watch / frame / stack needed:
Observed values before/after:
Other evidence (DB/server/runtime):
Root cause (code path/state transition):
Patch summary:
Regression test ID and no-debug result:
Remaining uncertainty / cleanup:
~~~

Một issue chỉ ghi “Debug thấy sai rồi sửa” không đủ cho người review. Một issue có full bearer token, địa chỉ user hoặc raw screenshot production có thể gây vi phạm riêng tư. Tối thiểu hóa field, không đính kèm secret trong bug tracker.

### 28.2. Timeline có đơn vị

~~~text
t=000ms  REQ-401 start, owner=A, sessionGen=7
t=100ms  B logs in, sessionGen=8
t=300ms  REQ-402 for B returns, UI=B
t=900ms  REQ-401 for A returns, guard rejects
~~~

Thời gian trên là **virtual fixture**, không phải thực nghiệm. Khi debug thật, có thể ghi `elapsedMs` theo monotonic clock cho một thiết bị và correlation ID cho distributed traces; đừng so hai thiết bị bằng monotonic timestamp riêng như cùng một đồng hồ.

### 28.3. Điều gì tạo thành “root cause”?

- **Triệu chứng:** UI B thấy draft A.
- **Điều kiện kích hoạt:** response A về sau B login.
- **Nguyên nhân gốc:** state reducer không kiểm captured owner/session generation.
- **Fix:** immutable request identity + guard trước UI commit, storage account scope.
- **Verification:** test response order A/B fail trước fix, pass sau fix không debugger, backend ACL vẫn đúng.

Chỉ nói “API chậm” là điều kiện gây lỗi, **không phải nguyên nhân gốc**. Nếu thêm `delay` khiến màn B hết sai, fix chỉ che race.

### 28.4. Mẫu phân tích timeout do debugger

~~~text
Observed under debugger:
  client timeout configured = 5s
  breakpoint suspension = 12s
  timeout after Continue

Conclusion:
  No evidence network latency exceeded 5s without debugger.
Next:
  repeat no-debug with controlled network and independent timer.
~~~

Nếu timeout còn khi không debugger, dùng network trace/server audit để phân biệt DNS, TLS, 401, server processing và response loss.

### 28.5. Chỉ số chất lượng báo cáo

| Tiêu chí | Dấu hiệu tốt |
|---|---|
| Reproducible | Đúng fixture/build/OS và steps. |
| Falsifiable | Có expected value tại breakpoint. |
| Causal | Chỉ được nơi mutation sai, không chỉ thấy state sai cuối cùng. |
| Safe | Không lộ token/PII, không mutate production state. |
| Independent verification | Regression pass không debugger. |
| Scoped | Một bug một root cause/nhóm liên quan rõ. |

### 28.6. Debugger snapshot không thay audit trail

Khi dữ liệu chuyển từ client tới server, một breakpoint client không chứng minh server commit. Khi record bị xóa bởi background process/remote job, một watch object không chứng minh ai đã xóa. Cần backend audit/logs/test fixtures với trace ID nhưng có retention/privacy safeguards.

## 29. Anti-pattern: debugging sai làm vấn đề khó tái hiện hơn

| Sai lầm | Hậu quả | Cách làm đúng |
|---|---|---|
| Đặt breakpoint ngẫu nhiên trên mọi dòng. | Mất thời gian và làm đổi timing. | Đặt ở ranh giới state theo giả thuyết. |
| Thấy breakpoint không hit nên kết luận code không chạy. | Attach sai process/optimized symbols. | Kiểm build, PID, variant, condition và path. |
| Debug source khác binary đang chạy. | Variables/line mapping sai. | Rebuild đúng target, xác minh symbols. |
| Dừng trước dòng gán mà coi giá trị cũ là lỗi. | Chẩn đoán sai state. | Step Over và đọc state **sau** mutation. |
| Đọc locals của frame không liên quan. | Kết luận “null/không có biến”. | Chọn đúng thread/frame. |
| Chỉ đọc frame hiện tại, không xem caller. | Bỏ sót nguồn callback. | Inspect call stack và operation ID. |
| Coi stack thread là toàn bộ async history. | Không thấy coroutine/Task context. | Snapshot request identity + async trace. |
| Xem khác thread sau `await` là race. | Báo lỗi giả. | Kiểm shared mutable state/ownership. |
| Debugger pause giữa critical section rồi báo deadlock. | Có thể tạo ra wait do pause. | Reproduce không debugger và inspect locks. |
| Dùng Step Over để chứng minh deadline mạng. | Pause làm timeout trôi. | Fake clock/transport instrumentation. |
| Dùng `Evaluate Expression` để gọi save/delete. | Thay đổi DB và che root cause. | Read-only locals/immutable snapshot. |
| Watch gọi `toString()` có side effect. | Getter/lazy load kích hoạt I/O. | Watch pure field hoặc debug snapshot. |
| Ghim secret token trong Watches. | Console/debug history rò credential. | Token version/generation opaque. |
| Để logpoint in raw HTTP body hoặc GPS. | Lộ dữ liệu trong bug tracker/logs. | Structured sanitized events. |
| Coi Watches tự dừng khi một field thay đổi. | Không tìm thấy nơi ghi. | Field breakpoint hoặc trace setter/mutation. |
| Coi native watchpoint như Watch expression. | Kỳ vọng sai về trigger. | Hiểu memory address/access vs evaluate. |
| Đặt native watchpoint trên local đã hết lifetime. | Theo nhầm memory reuse. | Reassign theo scope hoặc trace writer. |
| Giả mọi CPU có bốn watchpoints. | Tool không hỗ trợ target ABI. | Đối chiếu architecture/hardware constraints. |
| Method breakpoint trên hot Composable. | UI chậm bất thường. | Line/condition/logpoint ở reducer. |
| Đếm recompositions làm số network calls. | False duplicate alarm. | Đếm repository/outbox/server mutation. |
| Xem `StateFlow.value` và nghĩ đã có lịch sử emissions. | Bỏ sót transition. | Trace producer và events với IDs. |
| Coi mọi object trong SwiftUI `View` là sống lâu. | Debug nhầm view identity. | Theo dõi model/Observation state scope. |
| Coi actor không thể reenter sau await. | Token cũ ghi vào session mới. | Guard generation sau await. |
| Coi `@MainActor` đồng nghĩa mọi async code ở một thread cố định. | Phán đoán race sai. | Actor isolation và task identity. |
| Coi `Task.cancel()` xóa server POST. | Báo trạng thái gửi sai. | Reconcile server side effect. |
| Thấy “Saved” trên UI nên kết luận DB commit. | Mất dữ liệu sau crash. | Observe transaction result và DB readback. |
| Biết file tồn tại nên kết luận đã attach DB. | Orphan staging. | Verify file+DB reference/checksum. |
| Thấy DB row mà không kiểm owner. | Cross-account leak. | Account-scoped query/ACL. |
| Coi rotation là OS process death. | Không test mất heap. | Test process restart riêng, verify PID/DB. |
| Dùng `force-stop` làm bằng chứng LMK. | Sai WorkManager scheduling. | Phân biệt termination causes. |
| Dùng cached permission flag vĩnh viễn. | Dùng camera sau revoke. | Recheck OS permission ở điểm sử dụng. |
| Chỉ debug HTTP client timeout. | Không biết server đã commit. | Query sandbox server/operation ledger. |
| Timeout rồi tạo idempotency key mới. | Duplicate report. | Persist key qua retries/restarts. |
| Biết request A trả 200 rồi áp vào UI B. | Lộ dữ liệu. | Compare owner/session/UI generation. |
| Kết quả Q-old về muộn mà dùng receive timestamp. | Kết quả mới bị ghi đè. | Latest request identity wins. |
| Response v3 đè DB v4. | Lost update. | Revision/ETag guard, conflict resolution. |
| Lỗi chỉ trên release, bật debuggable cho production. | Mở bề mặt tấn công. | dSYM/mapping, crash reports, controlled test. |
| Dùng profiler khi có breakpoint và coi latency là thật. | Performance số đo giả. | Benchmark không pause, môi trường tương đương. |
| Force debugger reload view để “sửa” UI. | Che sai binding/lifecycle. | Truy state producer → consumer. |
| Dùng exception breakpoint “mọi exception” trên app nhiều recoverable errors. | Nhiễu/dừng vô ích. | Narrow exception class/context. |
| Ghi nguyên dump heap vào ticket. | Lộ PII/keys. | Synthetic fixtures, ACL/retention/redaction. |
| Tưởng bug hết vì đang Step Over. | Race bị serial hóa. | Regression test không debugger. |
| Chỉ lưu screenshot, không lưu steps/build. | Không tái hiện được. | Repro data và state snapshots sanitized. |
| Báo PASS khi debugger chưa hit breakpoint. | Không có evidence. | INCONCLUSIVE, kiểm setup rồi thử lại. |
| Bản mẫu code có comment “BUG” bị copy vào production. | Reintroduce lỗi. | Tách code minh họa có chủ đích và fix. |
| Xóa breakpoints là đồng nghĩa fix. | Bug vẫn tồn tại. | Commit code fix + test bảo vệ bất biến. |

## 30. Checklist thực hành trước khi kết luận “đã debug xong”

### 30.1. Chuẩn bị

- [ ] Có bug report tái hiện được với expected/observed tách biệt.
- [ ] Debug build/variant/scheme đúng, symbols/source mapping khớp.
- [ ] Debugger đã attach đúng process/app/target device.
- [ ] Dữ liệu dùng để debug là synthetic/test account, không chứa PII/secret.
- [ ] Có giả thuyết cụ thể về state transition sai và giá trị kỳ vọng.
- [ ] Biết điểm cần dừng **trước hay sau commit**.
- [ ] Có test/lab riêng nếu phải tạo permission revoke/process death/network loss.

### 30.2. Breakpoint

- [ ] Dùng line breakpoint cho flow cụ thể, method breakpoint khi cần entry/exit.
- [ ] Conditional breakpoint chỉ đọc pure locals.
- [ ] Hit-count option được hiểu đúng (`ignore N` vs `break at N`).
- [ ] Exception breakpoint scoped, không dừng quá nhiều recoverable exceptions.
- [ ] Xcode symbolic breakpoint đặt symbol hợp lệ, không đoán tên.
- [ ] Logpoint auto-continue không in dữ liệu nhạy cảm.
- [ ] Breakpoints ở hot loops/recomposition được tắt khi đo performance.
- [ ] Không dùng debugger expression để mutation DB/network.
- [ ] Biết breakpoint pause có thể đổi timing của race/timeout.

### 30.3. Watches và call stacks

- [ ] Đã chọn đúng thread/frame cho locals.
- [ ] Watch expressions pure, ngắn, không gọi I/O/suspend methods.
- [ ] Watch ownerAtStart/currentOwner/session generation/request generation.
- [ ] Watch entity revision so với lastConfirmedRevision khi có stale issue.
- [ ] Đã đọc caller frames, không chỉ code đang dừng.
- [ ] Phân biệt Watches với Java field breakpoint và native LLDB watchpoint.
- [ ] Không dùng memory watchpoint sau khi biến native hết lifetime.
- [ ] Không lưu token/Keychain/Keystore secrets trong debug history.

### 30.4. Android

- [ ] Đã kiểm Kotlin/Java debug setup và debugger session tab đúng.
- [ ] Compose recomposition không bị nhầm network operations.
- [ ] StateFlow producer/consumer/collector lifecycle được phân biệt.
- [ ] Coroutine suspend/resume có owner/Job/generation, không suy từ thread ID.
- [ ] Activity recreate khác process death; cả hai được test khi liên quan.
- [ ] Camera permission recheck sau revoke/lifecycle phù hợp.
- [ ] Room/outbox transaction state được đọc sau commit.
- [ ] WorkManager state/constraints được kiểm bằng durable evidence.
- [ ] Native watchpoints chỉ dùng khi target ABI/hardware hỗ trợ.
- [ ] Logcat redacted, không để debug logs nhạy cảm ở release.

### 30.5. iOS

- [ ] Xcode scheme Debug executable/Attach to Process đúng.
- [ ] Variable Viewer, LLDB `frame variable`/`bt`/`thread list` dùng đúng frame.
- [ ] `po`/`expression` không gọi mutating methods.
- [ ] Swift concurrency actor reentry trước/sau `await` đã được xét.
- [ ] `@MainActor`/Task identity thay cho giả định fixed thread ID.
- [ ] SwiftUI/Observation state scope và view lifecycle được kiểm.
- [ ] Xcode Debug View Hierarchy dùng khi state đúng nhưng layout sai.
- [ ] Data Protection/limited permissions/background lifecycle được kiểm khi liên quan.
- [ ] dSYM/stack symbolication khớp khi phân tích release crash.
- [ ] Không dùng debugger để sửa trực tiếp Keychain/Core Data production.

### 30.6. Data/network/security

- [ ] UI Saved chỉ xuất hiện sau local DB commit đã xác nhận.
- [ ] UI Synced chỉ xuất hiện sau ACK/verified server record.
- [ ] Auth 401/403 được map đúng; refresh không ghi vào session khác.
- [ ] Late result A không cập nhật UI/cache của B.
- [ ] Stale response v3 không đè last confirmed v4.
- [ ] POST timeout với unknown server commit được reconciled bằng same key.
- [ ] Persistent outbox/DB được readback sau restart, không chỉ RAM.
- [ ] Backend auth/ACL không phụ thuộc client state guard.
- [ ] Log/trace/screenshots có data minimization, retention/ACL phù hợp.

### 30.7. Hoàn tất và giao lại

- [ ] Ghi root cause bằng **code path + violated invariant**, không chỉ “network chậm”.
- [ ] Fix đã được review, không để lại debug code/bypass.
- [ ] Có regression test fail trước/pass sau fix.
- [ ] Regression đã chạy **không debugger**, không đo performance trong khi pause.
- [ ] Crash/analytics/test fixture artifacts được dọn/sanitize.
- [ ] Các breakpoints/watchpoints tạm đã gỡ hoặc disable.
- [ ] Những giả định chưa kiểm được ghi **INCONCLUSIVE**, không nói PASS.

## 31. Câu hỏi tự kiểm tra và đáp án

### 31.1. Câu hỏi

**Câu 1.** Một debugger giúp kiểm chứng giả thuyết như thế nào? Vì sao đặt breakpoint ngẫu nhiên không đủ?

**Câu 2.** Line breakpoint khác method/exception/symbolic breakpoint ở điểm nào?

**Câu 3.** Một breakpoint dừng ở dòng `state=updated`, watch vẫn thấy state cũ. Đó có chắc chắn là bug không?

**Câu 4.** `Step Over`, `Step Into`, `Step Out` và `Continue` khác nhau thế nào?

**Câu 5.** Vì sao chọn đúng stack frame trước khi xem locals là cần thiết?

**Câu 6.** Ignore 4 hits trên một breakpoint thường dừng đầu tiên ở hit nào? Khi nào cần kiểm semantics của IDE?

**Câu 7.** Dùng conditional breakpoint trong vòng lặp 10.000 items như thế nào để giảm nhiễu?

**Câu 8.** Logpoint auto-continue có hoàn toàn không ảnh hưởng timing không?

**Câu 9.** Khác biệt giữa Android Studio Watches và native LLDB watchpoint?

**Câu 10.** Android field breakpoint có chắc dùng cho mọi Kotlin property/`StateFlow.value` không?

**Câu 11.** Vì sao biểu thức `repository.deleteAll()` không nên nằm trong Watches?

**Câu 12.** Watch `StateFlow.value` có cho thấy lịch sử tất cả emissions không?

**Câu 13.** 25 lần Compose recomposition có chứng minh 25 lần gửi network không?

**Câu 14.** Một Kotlin coroutine resume ở thread khác sau `suspend` có chứng minh data race không?

**Câu 15.** Debugger dừng bên trong mutex có thể tạo false deadlock thế nào?

**Câu 16.** Khi Android Activity được recreate do rotation, app process có nhất thiết chết không?

**Câu 17.** Vì sao Android one-time camera permission cần recheck sau restart?

**Câu 18.** Xcode `frame variable` khác `expression/po` về side effects thế nào?

**Câu 19.** Nêu các LLDB commands xem current thread, backtrace và locals của frame.

**Câu 20.** Symbolic breakpoint trong Xcode hữu ích khi nào? Cho một ví dụ.

**Câu 21.** Swift actor có thể reenter khi `await` không? Việc này liên quan refresh token race thế nào?

**Câu 22.** `@MainActor` có đồng nghĩa một Task luôn nằm trên một OS thread từ đầu tới cuối không?

**Câu 23.** Khác biệt giữa `@State`/SwiftUI view state và dữ liệu lưu bền?

**Câu 24.** Khi model SwiftUI đúng mà layout sai, nên dùng công cụ nào?

**Câu 25.** Một UI toast `Saved` có đủ chứng minh Room/Core Data/SQLite transaction đã commit không?

**Câu 26.** Khi server trả HTTP 200 cho request A sau khi B login, cần kiểm những gì trước apply?

**Câu 27.** Client timeout khi POST có đủ bằng chứng server chưa commit không? Cần gì bổ sung?

**Câu 28.** Vì sao một lỗi chỉ biến mất khi debugger tạm dừng không được coi là fixed?

**Câu 29.** Làm sao nhận biết exception breakpoint đang tạo nhiễu từ những lỗi được bắt hợp lệ?

**Câu 30.** Nêu sáu mục cần có trong báo cáo chẩn đoán và năm dạng thông tin không nên đưa vào watch/log/ticket.

### 31.2. Đáp án và giải thích

1. Đặt giả thuyết kiểm chứng được (`ownerAtStart != currentOwner`), chọn breakpoint ở điểm chuyển state, quan sát locals/stack và so với expected. Dừng mọi dòng không tạo được chứng cứ nguyên nhân.
2. Line dừng tại dòng source; method vào/ra hàm; exception gần throw theo filter; symbolic dừng khi thực thi symbol có tên tương ứng, hữu ích cho framework code.
3. **Không chắc**: debugger thường dừng trước khi dòng hiện tại thực thi. Step Over rồi kiểm state sau assignment trong cùng frame/instance.
4. Step Over thực thi bước tiếp theo mà không vào callee ở source level; Into theo vào callee; Out trở lại caller sau frame; Continue chạy tới breakpoint/event tiếp theo.
5. Mỗi frame có scope locals/parameters khác, nhìn nhầm frame có thể báo biến không tồn tại hoặc có state khác. Stack caller giúp xác định đường đi tới mutation.
6. Nếu option thật là “Ignore first 4 hits”, dừng đầu tiên ở **hit #5**. Nếu IDE dùng “Break at hit count N”, cần đọc chính xác option hoặc thử loop nhỏ.
7. Đặt pure condition `draft.id=="DRAFT-101"` hoặc `index==targetIndex`, không gọi DB/network/getter có side effects; vẫn chú ý overhead khi evaluate mọi iteration.
8. Không. Log message/condition/debugger command đều có CPU/I/O overhead và có thể làm thay đổi race; dùng tracing nhẹ/test scheduler khi timing nhạy cảm.
9. Watches tính biểu thức khi debugger pause/step, không dừng khi value đổi. Native watchpoint theo address/access memory, có thể dừng khi đọc/ghi tùy support/hardware.
10. Không. Kotlin property có getter, inline/optimized code, backing field khác nhau. Với `StateFlow.value`, thường dễ debug hơn ở producer/reducer/emit.
11. Vì Evaluate Expression có thể thực thi method thật, xóa DB và che bug; chỉ dùng pure value snapshot.
12. Không. StateFlow giữ latest value; collector có conflation. Muốn history phải trace emissions có operation ID hoặc test collector phù hợp.
13. Không. Recomposition là render/state read, không phải mutation count. Kiểm repository/outbox và server request count.
14. Không. Coroutine có thể đổi thread khi resume mà vẫn đúng concurrency discipline. Kiểm shared mutable state/actor/dispatcher context và request owner.
15. Thread/coroutine đang giữ lock bị pause, các callers khác chờ; quan sát “hung” có thể do debugger, không phải production deadlock. Chạy test không debugger và kiểm wait graph.
16. Không. Activity recreation có thể xảy ra khi process vẫn sống; process death test cần mất heap và cold-start từ durable store.
17. One-time permission có thể bị revoke và OS có thể kết thúc process; cached permission flag không còn đáng tin. Recheck OS status trước camera và restore draft từ DB.
18. `frame variable` chủ yếu đọc locals và arguments, ít có khả năng thực thi code tùy ý; `expression/po` có thể compile/evaluate code/getter/description và thay state/timing.
19. Ví dụ `thread list`, `thread backtrace`/`thread backtrace all`, `frame variable`/`frame variable incoming`; chọn đúng thread/frame trước.
20. Khi cần dừng tại symbol ngoài source app; ví dụ `UIViewAlertForUnsatisfiableConstraints` khi chẩn đoán Auto Layout trên iOS với symbol tồn tại.
21. Có. Một actor method tạm dừng ở await cho phép method khác chạy; refresh A cũ có thể trả sau B login. Cần compare owner/session generation sau await trước persist.
22. Không suy một logical async Task là một OS thread cố định. `@MainActor` biểu diễn actor isolation, nhưng các await/child operations có scheduling riêng; debug logical operation identity.
23. `@State` là UI transient state theo view identity/lifecycle; bản nháp quan trọng cần được persist trong DB/file đúng policy. View recreation và storage durability khác nhau.
24. Xcode **Debug View Hierarchy** cùng variable/model inspection, thay vì tự retry API hoặc gán lại state trong debugger.
25. Không. Toast có thể do ViewModel phát trước khi DB commit. Cần kiểm transaction outcome và readback row/version sau commit.
26. So captured owner/session generation, UI request identity và record revision với current owner/generation/revision; backend auth/ACL vẫn phải enforce. 200 không là giấy phép apply A vào B.
27. Không. Server có thể commit rồi ACK mất. Dùng server operation ledger/status hoặc retry cùng idempotency key theo contract; kiểm server record count.
28. Pause thay đổi execution timing, locks, timeout; race có thể chỉ tạm bị che. Viết regression test với controlled events và chạy không debugger.
29. Breakpoint dừng nhiều nơi catch/recover hợp lệ, nhưng không dẫn tới symptom. Giới hạn exception class/condition, xem handler path và test observable behavior.
30. Ví dụ cần: build/OS/device, repro steps, hypothesis, breakpoint/stack/watch values, expected vs observed, DB/server evidence, fix, regression result. Không log access/refresh tokens, cookies, full report/ảnh, GPS/địa chỉ, Keychain/Keystore secrets, raw production heap dump.

## 32. Tài liệu chính thức và giới hạn áp dụng

### 32.1. Android Studio Debugger

- [Android Developers — Debug your app](https://developer.android.com/studio/debug): breakpoint types (line, method, field, exception), debug window, Variables, Evaluate Expression, Watches, native LLDB watchpoint, system log.
- [Android Developers — Use breakpoints to debug](https://developer.android.com/studio/debug#breakPoints): tạo/quản lý breakpoint, condition, Java/Kotlin/JVM/native debugging; đối chiếu phiên bản Android Studio đang dùng.
- [Android Developers — Write and view logs with Logcat](https://developer.android.com/studio/debug/logcat): filtered logs, process/tags, diagnostic events và tránh secrets.
- [Android Developers — Inspect your app's layout](https://developer.android.com/studio/debug/layout-inspector): Android Views/Compose hierarchy và cập nhật layout/recomposition theo version.
- [Android Developers — Android Studio Memory Profiler](https://developer.android.com/studio/profile/memory-profiler): allocation/leaks/heap trong vấn đề RAM.
- [Android Developers — Trace your app](https://developer.android.com/studio/profile/record-traces): performance tracing khi breakpoint làm đổi timing.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): repository, UI state, domain separation cho code dễ debug/test.
- [Android Developers — Handle configuration changes](https://developer.android.com/guide/topics/resources/runtime-changes): Activity recreation và UI saved state.
- [Android Developers — Process lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle): importance/process kill và giới hạn callbacks.
- [Android Developers — Runtime permissions](https://developer.android.com/training/permissions/requesting): permission changes/revocations, one-time access.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): background work state/constraints/retry behavior.
- [Android Developers — Testing Kotlin/coroutines](https://developer.android.com/kotlin/coroutines/test): sử dụng coroutine test dispatchers và virtual time trong kiểm chứng race.

### 32.2. Xcode và LLDB

- [Apple Developer — Diagnosing and resolving bugs in your running app](https://developer.apple.com/documentation/xcode/diagnosing-and-resolving-bugs-in-your-running-app): attach process, breakpoints, inspect state, step/hypothesis workflow.
- [Apple Developer — Setting breakpoints to pause your running app](https://developer.apple.com/documentation/xcode/setting-breakpoints-to-pause-your-running-app): line, conditional, symbolic/runtime issue breakpoints, breakpoint actions/auto-continue.
- [Apple Developer — Stepping through code and inspecting variables](https://developer.apple.com/documentation/xcode/stepping-through-code-and-inspecting-variables-to-isolate-bugs): step/continue, variables, selected thread/frame, call stacks.
- [Apple Developer — Diagnosing issues in the appearance of a running app](https://developer.apple.com/documentation/xcode/diagnosing-issues-in-the-appearance-of-a-running-app/): Debug View Hierarchy, frame/constraint inspection.
- [Apple Developer — Debugging](https://developer.apple.com/documentation/xcode/debugging): nguồn tài liệu tổng hợp debugging, symbols, crash reports và tools.
- [LLDB Project — Tutorial](https://lldb.llvm.org/use/tutorial.html): `thread list`, `thread backtrace`, `frame variable`, stepping, process control.
- [LLDB Project — GDB to LLDB command map](https://lldb.llvm.org/use/map.html): syntax `breakpoint`, `watchpoint`, `frame variable` và `expression`.
- [Apple Developer — About LLDB and Debugging](https://developer.apple.com/library/archive/documentation/General/Conceptual/lldb-guide/): nền tảng LLDB (tài liệu legacy để hiểu nguyên lý; ưu tiên Xcode docs mới).
- [Apple Developer — Building your app to include debugging information](https://developer.apple.com/documentation/xcode/building-your-app-to-include-debugging-information): debug symbols cho crash/symbolication.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): memory, CPU, hangs và performance profiling.
- [Apple Developer — XCTest](https://developer.apple.com/documentation/xctest): unit/UI tests và kiểm regression.

### 32.3. SwiftUI, Swift concurrency và bảo mật

- [Apple Developer — Managing user interface state](https://developer.apple.com/documentation/swiftui/managing-user-interface-state/): UI state ownership, binding, life cycle và single source of truth.
- [Apple Developer — SwiftUI State](https://developer.apple.com/documentation/swiftui/state): property wrapper/macro tùy toolchain, không là persistent database.
- [Apple Developer — SwiftUI State() macro](https://developer.apple.com/documentation/swiftui/state%28%29): xem các phiên bản Xcode hỗ trợ macro state mới.
- [Apple Developer — Swift Concurrency](https://developer.apple.com/documentation/swift/concurrency): Tasks, actors, isolation/cancellation.
- [Swift.org — The Swift Programming Language: Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/): actor reentrancy, async/await và concurrency.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): secure storage, data minimization, authentication và network security.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): thực hành kiểm thử bảo mật mobile; tránh leaks qua debugging artifacts.

### 32.4. Giới hạn cần hiểu trước khi áp dụng

1. **STEP 4 chỉ soạn bài kiến thức**; không biên dịch/attach debugger/test trên thiết bị thật, không chạy XCTest/JUnit/Kotlin coroutines tests, không qua vòng Content QA chuyên môn STEP 6.
2. Các ID `A/B`, `DRAFT-101`, `REQ-401`, `REQ-402`, `SYNC-301`, `sessionGen7/8`, timestamps 0/100/300/900ms, counts và labels chỉ là **fixtures đào tạo**.
3. Xcode/Android Studio có thể đổi UI labels, shortcut, debugger options theo phiên bản; phải đối chiếu tài liệu sản phẩm đã cài. Một symbolic/function breakpoint có thể không resolve do optimization, compiler mangling hoặc thiếu symbols.
4. Android `Field breakpoint` cho JVM/Java/Kotlin property khi mapping hợp lệ **không** phải hardware watchpoint của LLDB; Android Studio Watches **không** dừng khi giá trị đổi. Watchpoints native phụ thuộc memory lifetime/ABI/hardware giới hạn.
5. LLDB `po`/`expression` có thể đánh giá code và làm side effect, thậm chí tạo deadlock khi gọi getter đang chờ thread bị debugger pause. Đọc immutable locals bằng `frame variable`/variable viewer khi đủ.
6. Kotlin suspend functions, Flow, Compose state, Swift actors và SwiftUI Observation có async/lifecycle behavior: **thread stack vật lý không luôn là logical operation history**. Dùng operation/session generation và traces để nối.
7. Pausing debugger thay đổi timeout, concurrency và UI frame rate; mọi race/performance fix phải được thử lại **không debugger** với deterministic test harness hoặc đo thiết bị phù hợp.
8. Các code snippets dùng để học/đặt breakpoint, **không là production architecture hoàn chỉnh**: chưa có backend auth/ACL, coroutine scopes, full exception handling, persistence migrations, secure-store token rotation hoặc lock-free race safety. Những đoạn `Unsafe...` được ghi rõ có bug để học.
9. Debugger và logs có thể xem dữ liệu nhạy cảm; chỉ dùng test fixtures, không bật debuggable trong release vì mục đích quan sát, tránh in secret/PII, quản lý ACL/retention của traces/heap dumps/crash artifacts.
10. “Bài debug thành công” chỉ khi đã xác định **root cause**, sửa code và có regression test bảo vệ bất biến. Một screenshot hoặc watch value tại một frame không thay cho server/database/runtime evidence.

## 33. Tổng kết: dùng breakpoint để tìm nguyên nhân, dùng test để xác nhận bản sửa

### 33.1. Sáu ý chính

1. **Dừng có mục đích:** chọn điểm trước/sau state transition, không đặt breakpoint vô tội vạ.
2. **Watch là quan sát, không là watchpoint:** Watches đánh giá giá trị khi paused; field/native watchpoints có trigger riêng và giới hạn.
3. **Frame và thời điểm quan trọng:** trước assignment ≠ sau assignment, thread hiện tại ≠ toàn bộ async history.
4. **Tách bốn tầng state:** UI, in-memory domain, durable local và backend/OS; không suy một tầng tự xác nhận ba tầng kia.
5. **Bảo mật và timing:** debugger có thể gây side effects/race timing, logpoints/heap dump có thể lộ secret, async callbacks cần owner/generation guard.
6. **Fix phải có regression:** kết luận bằng test chạy không debugger, xác minh state/data/authorization đúng và không lặp bug.

### 33.2. Quy trình ngắn áp dụng cho mọi bug

~~~mermaid
flowchart TD
    ISSUE[Reproducible symptom and expected state] --> HYP[Hypothesis: specific violated invariant]
    HYP --> BP[Set line/conditional/exception/symbolic breakpoint]
    BP --> FRAME[Select thread/frame, inspect pure Watches]
    FRAME --> STATE[Compare UI, runtime, DB and server evidence]
    STATE --> FIND{Root cause supported?}
    FIND -->|No| TRACE[Use logpoint, tracing, controlled test events]
    TRACE --> HYP
    FIND -->|Yes| PATCH[Fix state transition and owner/revision guard]
    PATCH --> RETEST[Run regression without debugger]
    RETEST --> VERIFY[Check no duplicates/leaks and sanitized evidence]
~~~

### 33.3. Một thói quen trước khi đặt breakpoint tiếp theo

Tự hỏi:

> “Tôi kỳ vọng giá trị nào ở **frame và thời điểm này**? Nếu nó khác, điều đó chứng minh gì? Nếu giống, bước quan sát nào tiếp theo có thể bác bỏ giả thuyết? Tôi có thể xác nhận kết quả **không có debugger** bằng test/DB/server evidence không?”

Đặt những câu hỏi này giúp tránh đọc quá nhiều data mà không tìm được nguyên nhân.

**Kết luận:** trong phát triển Android và iOS, biết click breakpoint mới là bước đầu. Để gỡ lỗi có hệ thống, người phát triển phải biết **đặt đúng loại breakpoint, đọc Watches/Variables trong đúng stack frame, theo dõi owner/session generation và revision, nhận diện điểm commit thật, phân biệt UI state với DB/server state, đồng thời hiểu debugger có thể làm thay đổi timing của coroutine hoặc Swift Task**. Android Studio và Xcode/LLDB cung cấp công cụ khác nhau nhưng có chung mục tiêu: kiểm chứng giả thuyết bằng trạng thái runtime. Khi kết hợp quan sát có kiểm soát với regression test không debugger, đội ngũ có thể tìm và sửa lỗi khó mà **không che race bằng pause, không đưa dữ liệu nhạy cảm vào logs và không để một phản hồi cũ ghi đè trạng thái mới**.
