# Closure, lambda, capture và nguy cơ giữ tham chiếu ngoài ý muốn

Trong một ứng dụng di động, callback cho nút bấm, kết quả mạng, sự kiện cảm biến, luồng dữ liệu bất đồng bộ và tác vụ nền thường được viết bằng **lambda** hoặc **closure**. Cú pháp ngắn khiến chúng dễ sử dụng, nhưng một đoạn mã nhỏ như `{ updateScreen() }` có thể âm thầm giữ cả màn hình đã đóng trong bộ nhớ.

Với Android/Kotlin và iOS/Swift, cần hiểu **closure giữ những gì**, **ai giữ closure**, **giữ đến khi nào**, và **khi nào phải hủy đăng ký hoặc tác vụ**. Điều này liên quan trực tiếp tới vòng đời ứng dụng, quyền truy cập SDK gốc, lưu trữ ngoại tuyến, công việc nền và kiểm thử rò rỉ bộ nhớ.

## 1. Kết quả học tập

Sau bài học, người học có thể:

1. Phân biệt *hàm*, *lambda*, *closure*, *callback* và *hàm nhận hàm*.
2. Dự đoán giá trị được closure đọc khi biến bên ngoài thay đổi, và hiểu khác biệt giữa giữ giá trị với giữ một object.
3. Giải thích vì sao closure Kotlin có thể giữ `Activity` trên Android dù có garbage collector, và vì sao Swift closure có thể tạo **retain cycle** với ARC.
4. Chọn cách xử lý phù hợp: thay đổi owner/scope, hủy listener, cancellation, capture yếu hoặc thiết kế lại API.
5. Kiểm thử một tình huống màn hình đóng, đổi cấu hình, chạy nền hoặc đăng xuất mà không để callback cập nhật sai giao diện.

## 2. Từ lambda đến closure

**Hàm** là đơn vị mã có thể được gọi. **Lambda** là biểu thức tạo ra một hàm ẩn danh. **Closure** là hàm cùng với **ngữ cảnh từ phạm vi bên ngoài được nó sử dụng và giữ lại**. Trong hội thoại kỹ thuật, “lambda” và “closure” thường được dùng gần nghĩa, nhưng *capture* mới là điểm quan trọng khi phân tích vòng đời.

**Callback** là vai trò của một hàm được đưa cho thành phần khác để thành phần đó gọi vào thời điểm thích hợp, ví dụ khi người dùng nhấn nút hoặc khi yêu cầu mạng hoàn tất. Một callback có thể là lambda, closure, function reference hoặc một đối tượng cung cấp phương thức.

**Hàm bậc cao** (*higher-order function*) nhận hoặc trả về một hàm:

~~~kotlin
fun runTwice(action: () -> Unit) {
    action()
    action()
}

runTwice { println("Xin chào") }
~~~

Ở đây `() -> Unit` là kiểu hàm Kotlin không nhận tham số, không trả về giá trị hữu ích. Biểu thức trong ngoặc nhọn là lambda. Nó **chưa nhất thiết giữ tham chiếu đến object nào** vì chỉ in chuỗi cố định.

Tương đương trong Swift:

~~~swift
func runTwice(_ action: () -> Void) {
    action()
    action()
}

runTwice { print("Xin chào") }
~~~

Swift dùng `() -> Void` để biểu thị hàm không tham số, không trả giá trị. Hai ví dụ cho thấy cú pháp khác nhau nhưng ý tưởng truyền hành vi như một giá trị là giống nhau.

## 3. Capture: closure nhớ gì từ bên ngoài?

### 3.1. Một closure thực sự có trạng thái

Kotlin:

~~~kotlin
fun makeCounter(): () -> Int {
    var count = 0
    return {
        count += 1
        count
    }
}

val next = makeCounter()
println(next()) // 1
println(next()) // 2
println(next()) // 3
~~~

Hàm `makeCounter()` đã trả về, nhưng lambda vẫn truy cập `count`. Vì biến cục bộ này còn được closure sử dụng nên trạng thái của nó vẫn có thể tồn tại qua các lần gọi. Hai lần gọi `makeCounter()` độc lập tạo hai bộ đếm riêng.

Swift:

~~~swift
func makeCounter() -> () -> Int {
    var count = 0
    return {
        count += 1
        return count
    }
}

let next = makeCounter()
print(next()) // 1
print(next()) // 2
print(next()) // 3
~~~

Ở cả hai ngôn ngữ, compiler/runtime có thể dùng một vùng lưu trữ phù hợp để biến cục bộ tiếp tục tồn tại sau khi hàm tạo closure kết thúc. Không nên giả định biến captured vẫn nằm nguyên trên stack của hàm đã trả về.

**Quan trọng:** hai bộ đếm trên không an toàn khi nhiều thread/task đồng thời sửa `count` mà không đồng bộ. Closure có trạng thái không tự cung cấp mutex hoặc actor.

### 3.2. Giá trị được nhìn thấy có thể thay đổi

Kotlin:

~~~kotlin
var status = "Đang soạn"
val readCurrent = { println(status) }

val snapshot = status
val readSnapshot = { println(snapshot) }

status = "Đã lưu"
readCurrent()  // Đã lưu
readSnapshot() // Đang soạn
~~~

Lambda `readCurrent` truy cập biến `status` có thể thay đổi; `readSnapshot` đọc `val` được tạo từ giá trị chuỗi tại thời điểm đó. Compiler Kotlin có thể dùng một vùng lưu trữ trung gian cho biến `var` bị captured; chi tiết triển khai không làm biến tự an toàn với đa luồng.

Swift có ngữ nghĩa tương tự với biến cục bộ captured, và có **capture list** để yêu cầu giá trị tại thời điểm tạo closure:

~~~swift
var status = "Đang soạn"

let readCurrent = { print(status) }
let readSnapshot = { [saved = status] in
    print(saved)
}

status = "Đã lưu"
readCurrent()  // Đã lưu
readSnapshot() // Đang soạn
~~~

Với `String` (value type), `saved = status` lưu giá trị tại thời điểm closure được tạo. **Capture list không phải deep copy tự động**: nếu `saved` là một instance class, giá trị được lưu vẫn là tham chiếu đến cùng object, mặc định giữ mạnh; thay đổi các thuộc tính của object vẫn có thể được quan sát.

### 3.3. Giữ một giá trị khác giữ một object

Xét một lambda ghi `orderId` là chuỗi đã chụp lại so với lambda gọi `activity.showOrder()`:

~~~kotlin
val orderIdSnapshot = orderId
val logOrder = { logger.info(orderIdSnapshot) }

val showOrder = { activity.showOrder(orderIdSnapshot) }
~~~

`logOrder` có thể chỉ giữ chuỗi và logger; `showOrder` phải giữ tham chiếu đến `activity` (nếu không dùng cách khác). Một `Activity` có thể tham chiếu tới view tree, tài nguyên và các thành phần liên quan. **Kích thước lambda nhỏ không nói lên lượng bộ nhớ có thể bị giữ gián tiếp.**

Nguy cơ tăng khi callback được lưu ở một đối tượng sống lâu hơn màn hình, ví dụ singleton, listener registry, đối tượng sống theo process hoặc một job chờ lâu.

## 4. Mô hình trí nhớ: ai giữ ai?

Giữ một closure thường tạo thêm chuỗi tham chiếu. Để đánh giá rò rỉ, hãy vẽ chiều tham chiếu:

~~~mermaid
flowchart LR
    ROOT["Đối tượng còn sống lâu"] --> CB["Callback / closure"]
    CB --> OWNER["Activity / UIViewController"]
    OWNER --> UI["View tree, ảnh, state"]
~~~

Điều kiện chính:

- **Android/Kotlin trên JVM:** bộ gom rác tìm những object **còn truy cập được từ GC roots** (ví dụ static singleton, thread, listener registry). Một vòng tham chiếu không còn gốc truy cập **có thể được GC thu gom**. Lỗi giữ bộ nhớ xảy ra khi màn hình đã hết nhiệm vụ nhưng một nguồn còn sống vẫn giữ nó.
- **iOS/Swift:** class instance thông thường được quản lý bằng **ARC (Automatic Reference Counting)**. Nếu hai object giữ mạnh lẫn nhau thành một vòng mà không cắt liên kết, số đếm tham chiếu không về 0, vì vậy chúng không được giải phóng. Swift cung cấp `weak` và `unowned` để làm yếu cạnh tham chiếu.
- **Đa nền tảng:** dù lambda chạy ở Dart, JS hay Kotlin chung, callback đi qua plugin/native bridge vẫn có thể giữ resource ở runtime hoặc OS khác. Không được giả định framework tự tháo mọi listener.

**Cùng một đoạn lambda có thể hoàn toàn an toàn khi chỉ sống trong một lời gọi**, nhưng gây vấn đề nếu được đăng ký lâu dài. Cần xét cả *capture* lẫn *lifetime của nơi nhận callback*.

## 5. Android/Kotlin: rò rỉ dù có garbage collector

### 5.1. Khi lambda vô tình giữ Activity

Ví dụ hệ thống sự kiện dùng chung được cấu hình ở phạm vi ứng dụng:

~~~kotlin
interface EventHub {
    fun addListener(listener: () -> Unit)
    fun removeListener(listener: () -> Unit)
}
~~~

Một Activity đăng ký callback để cập nhật UI:

~~~kotlin
class EditActivity : AppCompatActivity() {

    // Giả sử DI cung cấp trước onStart().
    lateinit var eventHub: EventHub

    private val onChange: () -> Unit = {
        renderLatest()
    }

    override fun onStart() {
        super.onStart()
        eventHub.addListener(onChange)
    }

    override fun onStop() {
        eventHub.removeListener(onChange)
        super.onStop()
    }

    private fun renderLatest() {
        // Chỉ cập nhật UI trên main thread.
    }
}
~~~

`onChange` gọi method của Activity hiện tại, nên lambda có thể giữ `this`. Nếu EventHub sống theo process và **không gọi `removeListener`**, ta có đường:

`App graph → EventHub → onChange → EditActivity → view tree`.

Sau khi người dùng rời màn hình hoặc xoay thiết bị, Activity cũ có thể tiếp tục bị giữ từ EventHub. Ví dụ trên đăng ký ở `onStart` và gỡ ở `onStop` để callback chỉ hoạt động khi màn hình ở trạng thái phù hợp. Nếu EventHub có thể phát sự kiện từ thread nền, cần chuyển cập nhật UI về main thread; DI và việc gỡ listener không tự giải quyết vấn đề thread.

**Vấn đề thường gặp:** gọi `removeListener { renderLatest() }` với một lambda mới sẽ không tương đương gỡ đúng **instance listener đã đăng ký**. Hãy giữ một tham chiếu ổn định (`onChange`) hoặc dùng registration token/API trả về hàm hủy.

### 5.2. Capture không phải lúc nào cũng nhìn thấy chữ `this`

Các cách dưới đây đều có thể giữ receiver là Activity:

~~~kotlin
val first = { updateScreen() }   // Method thuộc Activity
val second = { this.updateScreen() }
val third = this::updateScreen   // Bound method reference
~~~

Tên biến cục bộ như `activity` hay `view` cũng có thể chứa object UI:

~~~kotlin
val view = binding.root
val callback = { view.isEnabled = false }
~~~

Lambda không cần dùng từ khóa `this` mới có nguy cơ giữ UI. Nên kiểm tra compiler-generated capture bằng cách suy luận từ biểu thức được gọi, không chỉ tìm chuỗi chữ trong mã nguồn.

### 5.3. Scope của coroutine không tự làm callback sống bền

~~~kotlin
lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            render(state)
        }
    }
}
~~~

Đây là ví dụ AndroidX (giả định Activity có `LifecycleOwner`, `uiState` là Flow và imports phù hợp). `lifecycleScope` hủy coroutine khi lifecycle bị destroyed; `repeatOnLifecycle(STARTED)` bắt đầu collection khi vào STARTED và cancel collection khi dừng dưới STARTED. Callback `render(state)` gắn với Activity là hợp lý **vì coroutine được ràng buộc vào lifecycle của chính Activity**.

Đối chiếu với:

~~~kotlin
applicationScope.launch {
    repository.events.collect {
        activity.render(it)
    }
}
~~~

Nếu `applicationScope` sống theo process còn Flow không kết thúc, coroutine/closure có thể giữ Activity đã đóng. Thay vì dùng một scope quá dài, chuyển collection về lifecycle scope hoặc để shared layer phát state, còn UI tự subscribe/unsubscribe.

**Lưu ý:** `viewModelScope` thuộc ViewModel và bị cancel khi ViewModel được clear; nó không phải công việc được Android bảo đảm chạy tiếp sau process death. Nếu cần đồng bộ offline bền vững, dùng lưu trữ và WorkManager/cơ chế nền phù hợp; WorkManager cũng không được inject tham chiếu tới Activity cũ.

### 5.4. Jetpack Compose: callback, recomposition và cleanup

Trong Compose, lambda `onClick` ở một nút thường được UI sở hữu và có thể capture ViewModel hợp lý. Rủi ro tăng khi callback được đưa vào một event bus dùng chung mà không hủy khi composable biến mất.

Dùng `DisposableEffect` để đăng ký và dọn listener theo vòng đời hiệu ứng:

~~~kotlin
@Composable
fun EventObserver(
    eventHub: EventHub,
    onEvent: () -> Unit
) {
    val latestOnEvent by rememberUpdatedState(onEvent)

    DisposableEffect(eventHub) {
        val listener: () -> Unit = { latestOnEvent() }
        eventHub.addListener(listener)

        onDispose {
            eventHub.removeListener(listener)
        }
    }
}
~~~

`rememberUpdatedState` giúp listener giữ quyền gọi **callback mới nhất** khi composable recompose mà không cần đăng ký lại chỉ vì lambda thay đổi; `DisposableEffect` tháo listener khi effect rời composition hoặc key thay đổi. EventHub vẫn phải có contract luồng thực thi phù hợp nếu callback chạm UI. Không dùng `remember` chỉ để giữ mãi Activity/Context cũ hoặc bỏ qua thay đổi dependency cần thiết.

## 6. iOS/Swift: strong capture và retain cycle

### 6.1. ARC và capture mặc định của class instance

Swift closure thường **giữ mạnh** các class instance mà nó capture theo mặc định. Điều này an toàn cho các closure ngắn, nhưng có thể tạo vòng tham chiếu mạnh khi một object sở hữu closure và closure lại dùng `self`.

~~~swift
final class ProfileViewController: UIViewController {
    var onRefresh: (() -> Void)?

    func configure() {
        onRefresh = {
            self.refreshTitle()
        }
    }

    private func refreshTitle() {
        title = "Đã cập nhật"
    }
}
~~~

Mối quan hệ: `ProfileViewController → onRefresh closure → ProfileViewController`. Khi không còn owner bên ngoài, vòng tham chiếu mạnh vẫn có thể khiến controller và closure không được giải phóng. Không thể dựa vào `deinit` để tự phá vòng nếu `deinit` không bao giờ chạy.

### 6.2. Capture list: weak và unowned

Sửa ví dụ:

~~~swift
final class ProfileViewController: UIViewController {
    var onRefresh: (() -> Void)?

    func configure() {
        onRefresh = { [weak self] in
            self?.refreshTitle()
        }
    }

    private func refreshTitle() {
        title = "Đã cập nhật"
    }
}
~~~

`[weak self]` khiến closure không giữ mạnh controller; `self` trở thành optional trong closure. Nếu controller đã được giải phóng, lời gọi `self?.refreshTitle()` bỏ qua an toàn.

So sánh ba cách capture:

| Swift capture | Cách giữ | Nên dùng khi | Rủi ro |
| --- | --- | --- | --- |
| Mặc định / `[self]` | **Strong** | Closure ngắn, owner không bị giữ lâu; không tạo cycle | Có thể tạo vòng giữ mạnh với closure được lưu lại. |
| `[weak self]` | **Weak**, self là optional | Callback có thể sống lâu hơn owner hoặc owner giữ callback | Phải xử lý khi self là nil; có thể bỏ qua công việc nếu owner biến mất. |
| `[unowned self]` | **Unowned**, không giữ mạnh | Chứng minh được self chắc chắn tồn tại mỗi khi closure chạy | Gọi sau khi self giải phóng có thể gây crash; không phù hợp cho callback bất định. |

**Không áp dụng `[weak self]` theo thói quen cho mọi closure.** Nếu closure đồng bộ, thực thi ngay và không bị lưu, strong capture có thể hoàn toàn phù hợp. Nếu công việc cần hoàn thành dù màn hình đóng, thay owner bằng một service hoặc operation có lifetime phù hợp, không chỉ đổi thành weak rồi chấp nhận bỏ dở nghiệp vụ.

Với class khác `self`, Swift cũng có thể dùng `[weak delegate]` nếu loại đối tượng cho phép weak reference. `weak` chỉ áp dụng cho tham chiếu class thích hợp; struct/enums là value types và không được capture weak trực tiếp.

### 6.3. Callback từ NotificationCenter và subscription

Ví dụ Swift đăng ký observer dạng block:

~~~swift
final class DraftViewController: UIViewController {
    private var observer: NSObjectProtocol?

    override func viewDidLoad() {
        super.viewDidLoad()

        observer = NotificationCenter.default.addObserver(
            forName: Notification.Name("draftDidChange"),
            object: nil,
            queue: .main
        ) { [weak self] _ in
            self?.reloadDraft()
        }
    }

    deinit {
        if let observer {
            NotificationCenter.default.removeObserver(observer)
        }
    }

    private func reloadDraft() {
        // Đọc lại dữ liệu và cập nhật giao diện.
    }
}
~~~

Hai việc có mục tiêu khác nhau:

1. `[weak self]` tránh callback giữ mạnh ViewController.
2. `removeObserver` tháo đăng ký để không giữ observer/callback vô ích và tránh gọi sau khi owner đã hết nhiệm vụ.

Một registration API có thể trả token/cancellable, cần lưu token đó và hủy lúc owner kết thúc. Với Combine, chuỗi tham chiếu `owner → AnyCancellable → sink closure → owner` là một trường hợp retain cycle điển hình nếu `sink` capture `self` mạnh. Tùy ngữ cảnh, dùng `[weak self]` và hủy subscription để quản lý lifecycle.

### 6.4. Swift Task có thể giữ self lâu hơn dự kiến

~~~swift
@MainActor
final class ProfileViewModel {
    func loadProfile() {
        Task { [weak self] in
            guard let self else { return }
            await self.fetchAndDisplayProfile()
        }
    }

    private func fetchAndDisplayProfile() async {
        // Thực hiện công việc bất đồng bộ rồi cập nhật UI state.
    }
}
~~~

Sau `guard let self`, biến `self` là tham chiếu mạnh **ít nhất trong phạm vi thực thi tiếp theo của closure**, kể cả khi đang `await`. Với công việc hữu hạn, điều này có thể chấp nhận. Nhưng với vòng lặp quan sát sự kiện không kết thúc, màn hình có thể bị giữ lâu hơn mong muốn.

Không được hiểu `[weak self]` là bảo đảm object **không bao giờ** được giữ. Thiết kế tốt còn cần:

- Owner lưu handle `Task` và cancel khi kết thúc flow.
- Vòng lặp bất đồng bộ kiểm tra cancellation và dừng đúng.
- Nếu cần tiếp tục công việc sau khi UI đóng, chuyển nó sang owner dài hơn và lưu trạng thái nghiệp vụ.
- Với concurrency nghiêm ngặt, dùng isolation như `@MainActor` cho UI, actor hoặc cách đồng bộ tương ứng cho state mutable. `@Sendable` kiểm tra yêu cầu an toàn concurrent capture trong các API liên quan; nó **không** tự giải quyết retain cycle hay vòng đời tác vụ.

Ví dụ này minh họa đặc điểm capture. `fetchAndDisplayProfile()` là hàm giả định thuộc đối tượng đang thao tác; thời điểm hủy thực tế phải thiết kế theo API bất đồng bộ của ứng dụng.

## 7. Điểm giống và khác giữa Kotlin và Swift

| Tình huống | Kotlin trên Android | Swift trên iOS | Bài học |
| --- | --- | --- | --- |
| Lambda dùng biến cục bộ | Có thể capture biến và giữ trạng thái sau khi hàm ngoài trả về | Closure có thể capture và giữ trạng thái | Dự đoán giá trị và lifetime từ capture. |
| Capture class instance | Tham chiếu tới object bị giữ khi closure còn reachable | Mặc định strong reference với class instance | Kiểm tra owner của closure. |
| Cycle giữa object và closure | GC có thể thu gom nếu cả cycle không còn reachable từ GC root | ARC thường không tự phá strong reference cycle | iOS cần đặc biệt chú ý `weak`/`unowned`; Android chú ý đường reachability dài hạn. |
| Callback không được unregister | App singleton/event bus có thể giữ Activity cũ | Observer/subscription có thể giữ callback hoặc object | Hủy đăng ký theo lifecycle ở cả hai nền tảng. |
| Công việc gắn UI | `lifecycleScope`, `repeatOnLifecycle`, `viewModelScope` theo owner tương ứng | SwiftUI `.task`, Task handle, cancellation theo owner | Bất đồng bộ không tự bảo đảm cleanup. |
| Persistent background work | WorkManager/cơ chế OS phù hợp | BGTaskScheduler/background URLSession tùy công việc | Scheduler và lưu trữ bền vững khác với closure trong RAM. |
| Thread safety | Mutable var captured cần synchronization khi chia sẻ đa luồng | Captured mutable state cần actor/isolation/synchronization | Capture không phải khóa đồng bộ. |
| Gắn vòng đời với UI framework | Activity/Fragment/Compose | UIViewController/SwiftUI/scene | Không giữ UI owner trong singleton nghiệp vụ. |

Một lưu ý ngôn ngữ: **Swift closure là reference type**, kể cả khi closure thao tác với giá trị là struct; điều này không có nghĩa mọi struct được captured đều thành class reference. Kotlin function object cũng có identity/runtime representation nhưng giá trị được captured phụ thuộc vào biểu thức và cách compiler tổ chức. Đừng suy lifetime chỉ từ kiểu dữ liệu “trông có vẻ nhẹ”.

## 8. Ví dụ nghiệp vụ: chụp ảnh khảo sát và đồng bộ ngoại tuyến

Giả sử nhân viên đi hiện trường dùng ứng dụng Android/iOS để chụp ảnh cho phiếu khảo sát `F-204`, lưu ảnh ngoại tuyến rồi đồng bộ khi có mạng.

**Thiết kế có vấn đề:**

1. Màn hình đăng ký callback của một camera manager global, closure trực tiếp capture Activity/ViewController.
2. Khi nhấn “Lưu”, callback khởi chạy upload và giữ cả ViewModel cùng controller.
3. Người dùng rời màn hình, callback không được tháo; mạng chập chờn khiến upload treo lâu.
4. Hệ điều hành có thể kết thúc process, làm mất dữ liệu chỉ nằm trong RAM; khi đăng nhập lại một account khác, callback cũ có thể dùng sai thông tin xác thực nếu runtime còn giữ được object.

**Thiết kế có ranh giới rõ:**

~~~mermaid
flowchart TD
    UI["Màn hình chụp ảnh"] -->|"Gắn listener theo owner"| CAMERA["Camera SDK / permission API"]
    UI -->|"Lưu F-204"| USE["SaveDraftUseCase"]
    USE --> DB["Database / tệp bền vững"]
    USE --> QUEUE["Đặt job chứa ID F-204"]
    UI -->|"Đóng"| CLEAN["Gỡ listener, cancel việc UI"]
    QUEUE --> SCHED["OS background scheduler"]
    SCHED --> WORKER["Worker/handler được tạo lại"]
    WORKER -->|"Đọc ID"| DB
    WORKER -->|"Retry + idempotency"| API["Backend API"]
~~~

Cần đảm bảo:

- Camera callback chỉ hoạt động khi owner UI phù hợp; từ chối hoặc thu hồi quyền phải được xử lý.
- Dữ liệu ảnh và phiếu được ghi bền vững trước khi hiển thị “đã lưu”.
- Job mang `draftId = F-204` và điều kiện thực thi; không mang closure tham chiếu màn hình.
- Worker/handler tái tạo repository/API client từ graph hiện hành; xác thực quyền tài khoản tại lúc gửi.
- Nếu server đã nhận yêu cầu nhưng client chưa nhận phản hồi, cơ chế retry phải chống tạo hai phiếu trùng bằng idempotency key.
- Trên iOS, công việc nền và hành vi force-quit phụ thuộc chính sách hệ thống; không hứa thời điểm thực thi chính xác. Trên Android, WorkManager cũng chịu ràng buộc scheduler, pin và mạng.

DI hỗ trợ thay camera repository, mock API và tạo lại worker; lifecycle-aware callback bảo đảm tài nguyên UI được giải phóng; persistent storage xử lý tính bền vững của nghiệp vụ.

## 9. Nhận biết và đo lỗi giữ tham chiếu

Chỉ nhìn code có thể dự đoán nghi vấn; để kết luận cần quan sát hành vi trên thiết bị và các chuỗi tham chiếu thực tế.

### 9.1. Android

Dùng **Android Studio Memory Profiler** để xem heap và đường tham chiếu, hoặc công cụ phát hiện giữ Activity/Fragment như **LeakCanary** nếu dự án chọn dùng. Kịch bản:

1. Mở màn hình đăng ký callback.
2. Rời màn hình hoặc xoay thiết bị nhiều lần để tạo Activity mới.
3. Kiểm tra Activity cũ có còn bị giữ sau thời gian hợp lý không.
4. Xem đường giữ đến GC root: singleton event bus, coroutine scope, listener registry, pending runnable?
5. Tháo listener/cancel task; chạy lại kịch bản và so sánh.

Việc gọi GC thủ công hoặc không thấy `finalize` không phải bằng chứng chắc chắn. GC không hứa thu gom ngay, và bộ nhớ cache có thể còn vì lý do hợp lệ. Đọc **retaining path** và xác định liệu owner lẽ ra đã hết vòng đời mới là trọng tâm.

### 9.2. iOS

Dùng **Xcode Memory Graph Debugger** để tìm vòng strong reference, kết hợp **Instruments (Leaks, Allocations)** để xem bộ nhớ tăng sau nhiều lần mở/đóng màn hình. Có thể đặt log `deinit` khi phát triển:

~~~swift
deinit {
    print("DraftViewController released")
}
~~~

Nếu `deinit` chưa chạy, cần kiểm tra object có thực sự được dự kiến giải phóng hay vẫn có owner hợp lệ. Khi tìm retain cycle, theo chuỗi **controller → property/token/task → closure → controller**; thử thay strong capture bằng weak, nhưng cũng phải loại bỏ subscription khi không cần nữa.

### 9.3. Kiểm thử cả logic nghiệp vụ

Các unit test của callback có thể xác minh “đăng ký một lần, tháo một lần” bằng fake EventHub:

~~~kotlin
class FakeEventHub : EventHub {
    private val listeners = mutableSetOf<() -> Unit>()

    override fun addListener(listener: () -> Unit) {
        listeners.add(listener)
    }

    override fun removeListener(listener: () -> Unit) {
        listeners.remove(listener)
    }

    fun size(): Int = listeners.size
    fun emit() = listeners.toList().forEach { it() }
}
~~~

Giả sử một owner đăng ký ở `onStart` và gỡ ở `onStop`, test cần chứng minh số listener từ 0 → 1 → 0; phát sự kiện sau stop không gọi UI. Đây là **fake logic**, không mô phỏng đầy đủ Android lifecycle; test lifecycle/thiết bị vẫn cần để phát hiện Activity bị giữ và vấn đề thread.

## 10. Các lỗi thiết kế thường gặp

| Mẫu mã | Nguy cơ | Cách sửa |
| --- | --- | --- |
| Singleton giữ lambda gọi method Activity | Activity cũ được giữ ngoài vòng đời | Đăng ký theo lifecycle, remove đúng instance; truyền dữ liệu thay vì object UI. |
| Swift object giữ closure property, closure capture `self` mạnh | ARC retain cycle | `[weak self]` nếu callback có thể sống lâu; hoặc thiết kế ownership để cắt cạnh. |
| `[unowned self]` trong callback mạng không biết lúc trả về | Crash khi self đã giải phóng | Dùng weak hoặc service có owner dài hơn; kiểm tra lifetime. |
| Swift `[weak self]` rồi `guard let self` trước vòng lặp `for await` không kết thúc | Self bị giữ mạnh trong toàn bộ vòng lặp | Cancel task; nếu cần, chỉ giữ self ngắn tại thời điểm xử lý từng sự kiện. |
| Hàm callback đăng ký bằng lambda A, hủy bằng lambda B mới tạo | Không hủy listener thật | Lưu cùng callback instance hoặc registration token. |
| Dùng process scope cho Flow/Task cập nhật UI | Màn hình đóng nhưng tác vụ vẫn gọi nó | Scope theo LifecycleOwner/scene hoặc tách UI observer. |
| Compose `remember` callback nhưng không cập nhật dependency khi recompose | Lambda stale hoặc state không mong muốn | Chọn key đúng, `rememberUpdatedState` khi cần giá trị mới nhất trong effect dài hạn. |
| Capture `var` rồi sửa từ nhiều thread/task | Race condition | Actor, mutex, dispatcher/serial executor; không chia sẻ mutable state tùy tiện. |
| Dùng weak capture để “bảo đảm” upload vẫn hoàn tất | Công việc có thể bị bỏ khi màn hình bị giải phóng | Tách upload khỏi UI, lưu job và dùng scheduler nền. |
| Không gỡ permission/sensor/location listener | Callback sau khi UI hết nhiệm vụ; hao pin và giữ resource | Dừng SDK/observer theo owner và xử lý thu hồi quyền. |
| Callback toàn cục mang token của tài khoản cũ | Rò dữ liệu hoặc yêu cầu sai account | Session-scoped state, kiểm tra credential hiện hành khi chạy. |
| Nghĩ closure không giữ object vì không viết `this`/`self` | Method reference/binding vẫn có thể giữ receiver | Vẽ đồ thị owner và kiểm tra biến captured thực tế. |

## 11. Checklist review code

Khi gặp một callback hoặc lambda, hỏi theo thứ tự:

1. **Ai tạo closure?** Tại màn hình, ViewModel, repository hay worker?
2. **Nó capture gì?** Chỉ ID/giá trị bất biến hay Activity, ViewController, view binding, Context, token, mutable state?
3. **Ai giữ closure và bao lâu?** Call stack ngắn, queue, event bus, retained property, process singleton, Task/coroutine?
4. **Vòng đời nào kết thúc trước?** Màn hình, scene, phiên đăng nhập hay process?
5. **Cơ chế dọn là gì?** Remove listener, cancel subscription/Task, dispose effect, đóng socket/camera?
6. **Có callback bị gọi sau khi UI đóng không?** Cần kiểm tra state và luồng chạy.
7. **Nếu process chết thì sao?** Dữ liệu nghiệp vụ và job phải sống trong storage/scheduler, không trông cậy closure RAM.
8. **Nếu mạng chậm hoặc user đổi tài khoản thì sao?** Avoid stale token/callback và yêu cầu lặp.
9. **Nếu callback chạy đồng thời thì sao?** Captured mutable state có được bảo vệ bằng actor/mutex/dispatcher không?
10. **Có bằng chứng kiểm thử?** Heap path, Xcode memory graph, fake listener count, test offline/background.

Không phải mọi capture đều xấu. **Capture một giá trị đơn giản trong callback có thời gian sống rõ ràng là bình thường.** Cần xử lý đúng khi ownership kéo dài hơn dự kiến hoặc khi reference chain giữ một UI owner đã kết thúc.

## 12. Bài tập thực hành

### Bài A — Dự đoán giá trị

Cho Kotlin:

~~~kotlin
var value = "A"
val current = { value }
val frozen = value
val snapshot = { frozen }
value = "B"
println(current())
println(snapshot())
~~~

Hãy dự đoán hai dòng kết quả và giải thích biến nào được closure đọc tại thời điểm gọi.

Cho Swift:

~~~swift
var number = 10
let current = { number }
let frozen = { [saved = number] in saved }
number = 20
print(current())
print(frozen())
~~~

Phân biệt closure đọc biến mutable với capture list lưu giá trị lúc tạo.

### Bài B — Sửa Android listener

Một `Activity` đăng ký lambda gọi `render()` với event bus singleton trong `onCreate`, nhưng không gỡ trong `onDestroy`. Sau ba lần xoay màn hình, event bus còn giữ những gì? Viết lại bằng callback instance cố định, đăng ký ở `onStart` và tháo ở `onStop`. Nêu điều kiện thread cần kiểm tra.

### Bài C — Sửa Swift retain cycle

~~~swift
final class DetailController: UIViewController {
    var onClose: (() -> Void)?

    func setup() {
        onClose = {
            self.dismiss(animated: true)
        }
    }
}
~~~

Vẽ đường giữ mạnh; sửa capture list và nêu trường hợp dùng `unowned` có thể nguy hiểm.

### Bài D — Chọn owner cho upload

Ứng dụng khảo sát có một phiếu `F-204` đã ghi offline. UI đang mở muốn hiển thị tiến độ đồng bộ, nhưng job phải retry khi có mạng ngay cả khi UI đóng. Những gì nên được capture trong callback UI? Cái gì thuộc worker? Job descriptor cần mang dữ liệu nào để có thể tái tạo?

### Bài E — Phân tích bất đồng bộ

Swift có `Task { [weak self] in guard let self else { return }; for await event in stream { await self.handle(event) } }` và stream có thể không bao giờ kết thúc. Vì sao `weak self` chưa đủ? Đề xuất cách quản lý Task theo owner và chính sách cancellation.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Kotlin in `B` rồi `A`; Swift in `20` rồi `10`. Callback hiện hành đọc biến mutable; biến/snapshot được lưu sớm giữ giá trị ban đầu. Với object class, lưu reference không đồng nghĩa deep copy.
- **B:** Event bus có thể giữ ba Activity cũ nếu các listener vẫn reachable từ singleton. Giữ một biến callback và truyền chính instance đó cho add/remove; cập nhật UI trên main thread.
- **C:** `DetailController → onClose → DetailController` là strong cycle. Sửa `onClose = { [weak self] in self?.dismiss(animated: true) }`. `unowned` có thể crash khi callback chạy sau khi controller bị giải phóng.
- **D:** UI observer chỉ theo vòng đời màn hình; worker nhận ID `F-204`, đọc lại database và xác thực hiện hành, có retry và idempotency. Không capture Activity/ViewController trong job.
- **E:** `guard let self` giữ tham chiếu mạnh qua vòng lặp dài, dù capture ban đầu weak. Owner phải cancel Task khi flow kết thúc; xử lý cancellation trong vòng lặp; nếu cần, chỉ resolve weak self trong từng sự kiện hoặc chuyển công việc sang service owner dài hơn.

</details>

## 13. Tổng kết

- **Lambda** là biểu thức hàm; **closure** là hàm có thể giữ ngữ cảnh bên ngoài; **capture** quyết định trạng thái và object nào còn được tham chiếu.
- Trên **Kotlin/Android**, GC có thể thu gom cycle không còn reachable; rò rỉ thường xuất hiện khi singleton, scope hoặc listener sống lâu giữ Activity/Fragment đã đóng.
- Trên **Swift/iOS**, ARC không tự phá strong reference cycle; `[weak self]` rất hữu ích khi callback có thể sống lâu hơn owner, còn `[unowned self]` chỉ an toàn khi chắc chắn lifetime.
- **Gỡ đăng ký và cancel đúng owner** quan trọng không kém chọn strong/weak capture.
- **Coroutine/Swift Task** không thay thế cơ chế lưu và lập lịch công việc bền vững trên Android/iOS.
- **Capture mutable state không đồng nghĩa an toàn đồng thời**; cần công cụ concurrency phù hợp.
- Khi thiết kế SDK native, background work hay plugin đa nền tảng, hãy kiểm tra đồng thời **đồ thị tham chiếu, vòng đời UI, session và process**.

## Tài liệu tham khảo

- Kotlin — [Higher-order functions and lambdas](https://kotlinlang.org/docs/lambdas.html).
- Swift — [Closures](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/closures/).
- Swift — [Automatic Reference Counting](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/automaticreferencecounting/).
- Swift — [Concurrency](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/concurrency/).
- Android Developers — [Use Kotlin coroutines with lifecycle-aware components](https://developer.android.com/topic/libraries/architecture/coroutines).
- Android Developers — [Side-effects in Compose](https://developer.android.com/develop/ui/compose/side-effects).
- Android Developers — [Processes and app lifecycle](https://developer.android.com/guide/components/activities/process-lifecycle).
- Apple Developer — [Task](https://developer.apple.com/documentation/swift/task).
- Apple Developer — [Background Tasks](https://developer.apple.com/documentation/backgroundtasks).
