# Quản lý bộ nhớ với garbage collection và Automatic Reference Counting

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích cách **garbage collection (GC)** và **Automatic Reference Counting (ARC)** quyết định một đối tượng còn được giữ trong bộ nhớ hay có thể giải phóng.
2. Phân biệt **đối tượng không còn truy cập được**, **đối tượng vẫn bị giữ ngoài ý muốn** và **tài nguyên hệ điều hành cần đóng/hủy tường minh**.
3. Nhận diện lỗi giữ tham chiếu trong ứng dụng Android dùng Kotlin/Java và **retain cycle** trong ứng dụng iOS dùng Swift.
4. Thiết kế vòng đời cho màn hình, listener, callback, tác vụ bất đồng bộ, ảnh và dữ liệu ngoại tuyến để tránh tăng bộ nhớ kéo dài.
5. Dùng công cụ đo bộ nhớ trên thiết bị thực tế, đối chiếu bằng chứng trước khi kết luận có rò rỉ.

Trong module **MOBILE_APPLICATION_DEVELOPMENT**, ứng dụng phải duy trì trải nghiệm ổn định trên Android và iOS trong khi xử lý SDK gốc, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền. Một màn hình được đóng không có nghĩa mọi dữ liệu và đối tượng liên quan đã biến mất; tương tự, đối tượng đã được giải phóng không có nghĩa file, kết nối hay tác vụ nền đã được xử lý đúng cách. Quản lý bộ nhớ là bài toán **vòng đời và quyền sở hữu tài nguyên**, không chỉ là câu chuyện ngôn ngữ có sẵn GC hay ARC.

## 1. Nền tảng: đối tượng, tham chiếu và tài nguyên

Khi chương trình tạo một đối tượng, bộ nhớ của đối tượng đó thường chứa dữ liệu và các tham chiếu tới đối tượng khác. Một tham chiếu cho phép chương trình tìm đến đối tượng; nó không nhất thiết có nghĩa người lập trình phải tự giải phóng bộ nhớ.

Ví dụ một màn hình kiểm kê:

```text
Ứng dụng
  └── màn hình kiểm kê
        ├── view model
        │     ├── danh sách phiếu
        │     └── tác vụ đồng bộ
        └── các thành phần giao diện
```

Nếu một hệ thống lưu sự kiện dùng chung vẫn giữ callback của màn hình sau khi người dùng rời đi, đường tham chiếu có thể trở thành:

```mermaid
flowchart LR
    A["Đối tượng gốc sống lâu: bộ đăng ký sự kiện"] --> B["Callback"]
    B --> C["Màn hình cũ"]
    C --> D["View và dữ liệu trên màn hình"]
```

Màn hình có thể không còn xuất hiện, nhưng các đối tượng trong chuỗi vẫn được giữ. Bộ nhớ cấp phát **hợp lệ về mặt cơ chế quản lý** nhưng **không còn cần thiết về mặt nghiệp vụ**: đây là dạng rò rỉ do giữ tham chiếu (*logical memory leak*).

Để phân tích, cần tách ba khái niệm:

| Khái niệm | Ý nghĩa | Cách xử lý đúng |
| --- | --- | --- |
| **Bộ nhớ đối tượng được quản lý** | Đối tượng của Java/Kotlin trên JVM/ART, hoặc instance lớp Swift. | Tuân theo GC hoặc ARC; kiểm soát ai đang giữ tham chiếu và trong bao lâu. |
| **Tài nguyên ngoài bộ nhớ đối tượng** | File descriptor, socket, camera, cursor, luồng dữ liệu, đăng ký cảm biến, native buffer. | Đóng, hủy đăng ký hoặc giải phóng theo giao thức và vòng đời API; không trông chờ GC/ARC tự làm thay. |
| **Bộ nhớ đệm có chủ ý** | Ảnh đã giải mã, kết quả truy vấn, cache màn hình, đối tượng được tái sử dụng. | Đặt giới hạn, chính sách loại bỏ và kiểm thử khi thiếu bộ nhớ; tăng bộ nhớ không tự động đồng nghĩa rò rỉ. |

**Câu hỏi chẩn đoán quan trọng:** “Ai còn giữ tham chiếu hoặc quyền sở hữu đối tượng/tài nguyên này, và vì sao nó cần sống lâu đến thế?”

## 2. Garbage collection: thu gom đối tượng không còn truy cập được

### 2.1. GC hoạt động theo nguyên lý nào?

Trên Android, phần mã Java và Kotlin chạy trên Android Runtime (**ART**) sử dụng cơ chế quản lý bộ nhớ có **garbage collection**. Có nhiều thuật toán GC; trong mô hình *tracing GC*, trình thu gom xác định các đối tượng có thể đi tới từ tập **GC roots** và thu hồi các đối tượng không còn truy cập được.

GC roots thường bao gồm các tham chiếu còn sống từ ngăn xếp luồng, biến tĩnh hoặc cấu trúc do runtime giữ; chi tiết thực tế phụ thuộc runtime. Đồ thị có thể có vòng lặp:

```text
GC root ──► A ──► B
             ▲     │
             └─────┘
```

Nếu GC root vẫn dẫn tới A, cả A và B vẫn còn truy cập được. Nếu không còn đường đi từ **bất kỳ root nào** đến A hoặc B, một GC kiểu tracing có thể thu hồi **cả hai**, dù A và B tham chiếu lẫn nhau. Đây là khác biệt quan trọng với retain cycle trong ARC.

Một cách hình dung đơn giản:

1. Runtime xác định các gốc tham chiếu.
2. GC tìm các đối tượng còn truy cập được từ các gốc.
3. Những đối tượng không còn truy cập được trở thành ứng viên thu gom.
4. Tùy thuật toán, runtime có thể thu hồi, di chuyển/nén bộ nhớ hoặc thực hiện công việc nền để giảm phân mảnh và độ trễ.

Đây là **mô hình khái niệm**, không phải quy trình từng bước bắt buộc của mọi collector. Chiến lược GC của ART và JVM khác nhau theo phiên bản và môi trường. Người lập trình thường không điều khiển chính xác thời điểm thu gom.

### 2.2. GC giải quyết được gì và không giải quyết được gì?

GC giúp giảm nguy cơ giải phóng đối tượng quá sớm hoặc quên gọi giải phóng thủ công cho **bộ nhớ đối tượng do runtime quản lý**. Tuy nhiên:

- **Không tự hiểu vòng đời nghiệp vụ.** Nếu một singleton giữ tham chiếu đến Activity/Fragment cũ, GC xem đối tượng vẫn còn truy cập được.
- **Không bảo đảm thu gom ngay sau khi gán biến bằng null.** Có thể vẫn còn tham chiếu khác, hoặc runtime chưa cần chạy GC.
- **Không thay thế lệnh đóng tài nguyên.** Camera đang mở, file đang dùng, listener đã đăng ký hoặc tác vụ mạng phải được xử lý theo API của chúng.
- **Không xóa rủi ro thiếu bộ nhớ.** Ảnh giải mã lớn, bộ nhớ native, cache không giới hạn và tải dữ liệu quá mức vẫn có thể khiến ứng dụng bị dừng.
- **Không bảo đảm hiệu năng ổn định khi tạo quá nhiều đối tượng tạm.** Công việc cấp phát và thu gom có thể tiêu tốn CPU, tăng áp lực bộ nhớ và đôi khi ảnh hưởng đến thời gian phản hồi giao diện.

Do vậy, “có GC nên không cần quan tâm bộ nhớ” là một nhận định sai.

### 2.3. Ví dụ Android: listener giữ Fragment đã rời màn hình

Giả sử ứng dụng có một bộ phát sự kiện dùng chung. Bộ phát giữ các callback, và callback của màn hình gọi một phương thức trên chính Fragment.

```kotlin
import androidx.fragment.app.Fragment

object GlobalEvents {
    // Ví dụ đơn giản: giả định mọi thao tác đăng ký đều trên main thread.
    private val listeners = mutableSetOf<() -> Unit>()

    fun register(listener: () -> Unit) {
        listeners += listener
    }

    fun unregister(listener: () -> Unit) {
        listeners -= listener
    }

    fun notifyChanged() {
        listeners.forEach { it() }
    }
}

class ReportFragment : Fragment() {
    private val onChanged: () -> Unit = { refreshReport() }

    override fun onStart() {
        super.onStart()
        GlobalEvents.register(onChanged)
    }

    override fun onStop() {
        GlobalEvents.unregister(onChanged)
        super.onStop()
    }

    private fun refreshReport() {
        // Làm mới dữ liệu khi màn hình đang hoạt động.
    }
}
```

Nếu bỏ lời gọi `unregister`, đường giữ tham chiếu có thể là **singleton → callback → ReportFragment**. Việc Fragment rời màn hình không làm đứt đường này; GC không thể thu hồi Fragment khi callback vẫn giữ nó. Đăng ký ở `onStart()` và hủy ở `onStop()` phù hợp với ví dụ listener chỉ cần chạy khi màn hình đang hiển thị.

Mốc đăng ký/hủy thực tế cần theo **vòng đời yêu cầu**: observer gắn với *view* của Fragment có thể cần gắn vào `viewLifecycleOwner` và xóa tham chiếu đến view ở `onDestroyView()`; công việc cần sống lâu hơn màn hình thì được sở hữu bởi thành phần dài hạn thích hợp. Không có một cặp callback vòng đời đúng cho mọi loại tài nguyên.

Khi có API hỗ trợ hủy đăng ký hoặc trả về đối tượng *subscription/disposable*, hãy giữ và xử lý chính đối tượng đó. Thay mọi tham chiếu bằng `WeakReference` không phải cách sửa tổng quát: listener vẫn có thể hoạt động vô ích, chiếm tài nguyên hoặc gây lỗi vòng đời.

### 2.4. Bộ nhớ và hiệu năng của Android

Trên Android, nên hạn chế:

- Tạo hàng loạt đối tượng tạm trong vòng lặp vẽ giao diện, cuộn danh sách hoặc xử lý từng khung hình.
- Giải mã ảnh lớn hơn kích thước thực sự cần hiển thị và giữ nhiều bitmap không có giới hạn cache.
- Giữ `Activity`, `Fragment`, `View` hoặc context màn hình trong singleton, đối tượng sống lâu hay callback chưa hủy.
- Giữ kết quả truy vấn, danh sách hoặc byte array lớn sau khi người dùng không còn cần.
- Tải toàn bộ file hoặc tập dữ liệu rất lớn khi có thể đọc theo luồng, phân trang hoặc giới hạn kích thước.

Không phải lần GC nào cũng gây giật rõ rệt; đặc tính độ trễ tùy collector, thiết bị, quy mô dữ liệu và phiên bản hệ điều hành. Thay vì giả định GC là nguyên nhân, hãy đo allocation, heap và thời gian khung hình khi tái hiện lỗi.

## 3. Automatic Reference Counting: quản lý tham chiếu mạnh của Swift

### 3.1. ARC theo dõi điều gì?

Swift dùng **Automatic Reference Counting (ARC)** để quản lý vòng đời của **instance kiểu tham chiếu như class**. Về nguyên tắc, khi còn một hay nhiều tham chiếu **strong** giữ đối tượng, nó phải được duy trì; khi không còn tham chiếu strong, đối tượng có thể được giải phóng và chạy `deinit` trong tiến trình hủy đối tượng.

Điều quan trọng là **ARC không phải tracing GC**: nó không tự đi tìm và thu gom các vòng tham chiếu mạnh bị cô lập. ARC dựa vào quan hệ quyền sở hữu và việc tăng/giảm tham chiếu do trình biên dịch/runtime tổ chức.

```text
biến strong A ───► instance
biến strong B ───► instance

Xóa A: instance vẫn còn B giữ.
Xóa B: không còn chủ sở hữu strong, instance được hủy
       nếu không có strong reference khác.
```

Việc tối ưu hóa biên dịch và các API Objective-C tương tác có thể ảnh hưởng thời điểm quan sát được đối tượng kết thúc vòng đời; không nên dùng `deinit` làm bộ lập lịch chắc chắn cho công việc nghiệp vụ. ARC giúp quản lý **bộ nhớ đối tượng**, nhưng không tự bảo đảm đóng file, hủy tác vụ hoặc ngắt listener đúng thời điểm.

### 3.2. Strong, weak và unowned

| Loại tham chiếu Swift | Có giữ đối tượng sống không? | Cách dùng điển hình | Rủi ro |
| --- | --- | --- | --- |
| **strong** (mặc định) | Có. | Một màn hình sở hữu view model, một coordinator sở hữu dịch vụ. | Hai hoặc nhiều đối tượng giữ strong qua lại tạo vòng tham chiếu. |
| **weak** | Không. Tham chiếu weak đến instance lớp được đặt thành `nil` khi instance bị giải phóng. | Delegate không sở hữu đối tượng nhận sự kiện, callback có thể hoạt động khi chủ thể đã rời đi. | Đối tượng có thể đã mất trước lúc callback chạy; phải xử lý `nil`. |
| **unowned** | Không. Thường dùng khi có bảo đảm về vòng đời rằng đối tượng được tham chiếu vẫn tồn tại lúc truy cập. | Quan hệ không sở hữu với bất biến vòng đời thật sự được chứng minh. | Truy cập một tham chiếu unowned sau khi đối tượng đã giải phóng có thể gây lỗi runtime/crash. |

Với Swift, `struct` và `enum` có **ngữ nghĩa giá trị**, không có bộ đếm tham chiếu cho chính một instance theo cách class có. Tuy nhiên chúng có thể **chứa tham chiếu tới class**, dữ liệu được chia sẻ hoặc bộ nhớ do thư viện quản lý; không nên suy từ “dùng struct” thành “không còn vấn đề bộ nhớ”.

### 3.3. Retain cycle: vòng tham chiếu mạnh

Giả sử một màn hình giữ coordinator, coordinator giữ closure xử lý sự kiện, và closure lại giữ màn hình:

```mermaid
flowchart LR
    A["Màn hình / Controller"] -->|strong| B["Coordinator"]
    B -->|strong| C["Closure onResult"]
    C -->|strong| A
```

Ngay cả khi bên ngoài không còn giữ màn hình, vòng **màn hình → coordinator → closure → màn hình** vẫn còn các strong reference. Các đối tượng trong vòng có thể không chạy `deinit` và bộ nhớ tiếp tục bị giữ. Đây là *strong reference cycle*.

**Ví dụ Swift an toàn hơn nhờ weak capture:**

```swift
final class ScanCoordinator {
    var onResult: (() -> Void)?

    func publishResult() {
        onResult?()
    }
}

final class ScanScreen {
    private let coordinator = ScanCoordinator()

    func connect() {
        coordinator.onResult = { [weak self] in
            self?.showResult()
        }
    }

    private func showResult() {
        // Hiển thị kết quả quét trên màn hình còn tồn tại.
    }

    deinit {
        // Một dấu hiệu hỗ trợ kiểm tra vòng đời khi phát triển.
        print("ScanScreen released")
    }
}
```

Nếu thay `[weak self]` bằng cách dùng `self.showResult()` trực tiếp trong closure mà không có capture list phù hợp, closure có thể giữ `self` mạnh và hình thành vòng. `[weak self]` giúp callback bỏ qua cập nhật UI nếu màn hình đã được hủy.

**Không mặc định gắn `[weak self]` vào mọi closure.** Hãy xét ai sở hữu closure, closure tồn tại bao lâu và nghiệp vụ có cần giữ đối tượng cho đến khi tác vụ hoàn thành không. Với tác vụ ngắn, closure không được lưu giữ lâu và có quyền sở hữu rõ ràng, strong capture có thể phù hợp. Cần tránh dùng `unowned self` chỉ để khỏi viết xử lý optional khi không có bảo đảm vòng đời.

### 3.4. Delegate và quan hệ sở hữu

Khi một đối tượng phát sự kiện **không sở hữu** bên nhận sự kiện, delegate yếu thường là cách thể hiện đúng quyền sở hữu:

```swift
protocol BarcodeScannerDelegate: AnyObject {
    func didReadBarcode(_ value: String)
}

final class BarcodeScanner {
    weak var delegate: BarcodeScannerDelegate?

    func deliver(_ value: String) {
        delegate?.didReadBarcode(value)
    }
}
```

Ràng buộc `AnyObject` cho phép delegate là đối tượng lớp và sử dụng `weak`. Tuy nhiên, **weak delegate không tự dừng cảm biến hoặc hủy đăng ký hệ thống**. Nếu scanner đang dùng camera/Bluetooth, chủ sở hữu vẫn phải dừng phiên đọc và giải phóng tài nguyên theo API.

### 3.5. Các trường hợp dễ tạo vòng tham chiếu

- **Timer hoặc đăng ký thông báo:** đối tượng giữ timer/token; callback được hệ thống hoặc token giữ và lại capture đối tượng. Cần xác định vòng sở hữu, `invalidate`, `cancel` hoặc gỡ observer đúng cách.
- **Closure lưu trong property:** lớp giữ callback do chính lớp hoặc đối tượng con tạo; callback capture `self` mạnh.
- **Tác vụ bất đồng bộ tồn tại lâu:** một `Task` hoặc chuỗi sự kiện chạy mãi có thể giữ đối tượng liên quan, kể cả khi màn hình không còn hiển thị.
- **Quan hệ cha–con:** cha giữ con strong, con lại giữ cha strong; cần thiết kế rõ hướng sở hữu.
- **Interop với Objective-C/Core Foundation:** phải tuân thủ quy tắc sở hữu của API và bridge. ARC không biến mọi con trỏ C thành tài nguyên được quản lý tự động.

Khi dùng Swift Concurrency, một `Task` thường giữ các giá trị được capture trong thời gian thực thi; **cancellation** là một phần thiết kế vòng đời. Ngay cả khi dùng `[weak self]`, việc `guard let self` rồi giữ `self` qua một thao tác `await` dài có thể làm đối tượng tiếp tục tồn tại đến khi đoạn việc kết thúc. Hãy thiết kế điểm hủy, vòng lặp kiểm tra cancellation và chủ sở hữu tác vụ phù hợp thay vì trông chờ weak capture giải quyết mọi trường hợp.

## 4. So sánh GC và ARC theo tình huống thực tế

| Góc nhìn | GC kiểu tracing (ví dụ đối tượng JVM/ART Android) | ARC (ví dụ instance class Swift trên iOS) |
| --- | --- | --- |
| Tiêu chí đối tượng còn sống | Còn đường tham chiếu từ một GC root. | Còn ít nhất một strong reference giữ instance. |
| Thời điểm thu hồi | Do bộ thu gom quyết định; không nhất thiết ngay khi hết tham chiếu. | Thường khi strong reference cuối cùng được giải phóng, với chi tiết runtime/interop có thể ảnh hưởng thời điểm quan sát. |
| Vòng tham chiếu không còn kết nối với bên ngoài | GC tracing có thể thu gom nếu toàn bộ vòng không còn đi tới từ roots. | Vòng strong reference có thể giữ toàn bộ đối tượng; phải thay đổi quan hệ sở hữu. |
| Rò rỉ vì callback/listener dài hạn | Vẫn xảy ra nếu callback dẫn từ root đến màn hình cũ. | Vẫn xảy ra nếu callback giữ mạnh hoặc tạo vòng sở hữu. |
| Tài nguyên camera, file, socket, subscription | Vẫn cần giải phóng theo API. | Vẫn cần giải phóng theo API. |
| Chi phí cần đo | Allocation, kích thước heap, công việc GC, áp lực bộ nhớ, độ trễ. | Retain/release, retained objects, chu kỳ tham chiếu, allocation, áp lực bộ nhớ. |
| Cách chẩn đoán | Heap dump, reference path đến GC roots, allocation profiler. | Memory Graph, Instruments, quan hệ strong/weak và điểm hủy đối tượng. |

**Lưu ý:** “Android = GC, iOS = ARC” chỉ đúng khi đang nói đến **mã Java/Kotlin trên ART ở Android** và **mã Swift/Objective-C quản lý bởi ARC ở iOS**. Một ứng dụng thực tế có thể chứa nhiều runtime và thư viện native sử dụng các mô hình quản lý bộ nhớ khác nhau. Không nên áp dụng bảng so sánh này cho mọi ngôn ngữ chạy trên từng hệ điều hành.

## 5. Tài nguyên ngoài heap: phải đóng đúng vòng đời

Hai cơ chế GC và ARC quản lý tuổi thọ đối tượng, không bảo đảm tài nguyên hệ điều hành được giải phóng **ngay lúc không còn cần thiết**. Ví dụ:

| Tài nguyên | Sở hữu cần thể hiện rõ | Hành động kết thúc |
| --- | --- | --- |
| File, stream, cursor | Tác vụ đọc/ghi hoặc repository. | `close` hoặc API tương đương; xử lý kể cả khi có lỗi. |
| Camera, microphone, cảm biến, BLE | Màn hình/phiên thao tác hoặc dịch vụ có trách nhiệm. | Dừng phiên, hủy đăng ký, giải phóng handle theo SDK. |
| Socket/kết nối lâu dài | Lớp kết nối hoặc thành phần quản lý đồng bộ. | Đóng kết nối, hủy tác vụ/stream khi không còn dùng. |
| Listener/observer/subscription | Thành phần đăng ký. | Hủy đăng ký tại mốc vòng đời tương ứng. |
| Tác vụ mạng/bất đồng bộ | View model, service hoặc bộ lập lịch nền. | Hủy khi không cần, hoặc chuyển quyền sở hữu nếu nghiệp vụ phải tiếp tục. |
| Ảnh lớn, buffer native, texture GPU | Bộ giải mã, cache, engine hoặc màn hình. | Giảm kích thước, giới hạn cache, gọi API giải phóng thích hợp và xử lý áp lực bộ nhớ. |

**Kotlin:** dùng `use` để đóng đối tượng `Closeable` sau khi rời khối, kể cả khi ném ngoại lệ:

```kotlin
import java.io.File
import java.io.FileInputStream

fun readDraft(file: File): ByteArray =
    FileInputStream(file).use { input ->
        input.readBytes()
    }
```

Ví dụ phù hợp với file nhỏ; `readBytes()` đọc toàn bộ dữ liệu vào RAM. Với file lớn, nên đọc theo luồng hoặc theo phần để tránh đỉnh bộ nhớ cao. `use` chỉ đóng stream; mảng byte trả về vẫn tồn tại khi còn được tham chiếu.

**Swift/Foundation:** dùng `defer` để đóng handle trên đường thoát của hàm:

```swift
import Foundation

func readDraft(from url: URL) throws -> Data {
    let handle = try FileHandle(forReadingFrom: url)
    defer { try? handle.close() }
    return handle.readDataToEndOfFile()
}
```

Ví dụ cũng đọc cả file vào RAM. Tác vụ thực tế cần xem xét streaming, xử lý lỗi đóng file, kích thước đầu vào và quyền truy cập dữ liệu theo yêu cầu ứng dụng. Khi một API tự động quản lý resource hoặc cung cấp scope/handle khác, hãy tuân theo hợp đồng của API đó.

### 5.1. Không giao việc dọn dẹp quan trọng cho finalizer hoặc deinit

- **Java/Kotlin:** không dựa vào finalizer hoặc chờ GC để đóng file, dừng camera hay hoàn thành giao dịch. Thời điểm GC không được bảo đảm.
- **Swift:** `deinit` hữu ích cho quan sát vòng đời và việc dọn dẹp bổ trợ, nhưng nếu có retain cycle thì `deinit` có thể không chạy. Với tác vụ cần dừng **khi người dùng rời màn hình**, gọi phương thức hủy tường minh tại mốc vòng đời thích hợp.
- Với thành phần giao diện, việc giải phóng một resource có thể phải chạy đúng luồng/actor mà API yêu cầu. Không giả định callback hủy đối tượng sẽ luôn chạy trên main thread.
- Đối với dữ liệu nhạy cảm, GC/ARC **không bảo đảm xóa sạch mọi bản sao byte trong RAM ngay khi đối tượng hết sống**. Cần hạn chế thời gian giữ dữ liệu, tránh tạo bản sao không cần thiết và dùng cơ chế bảo vệ/lưu trữ bí mật của nền tảng.

## 6. Vòng đời ứng dụng, offline và tác vụ nền ảnh hưởng thế nào?

Một đối tượng có thể **cần sống lâu hơn màn hình**, chẳng hạn hàng đợi đồng bộ offline; hoặc **phải kết thúc khi màn hình không còn hoạt động**, chẳng hạn camera preview. Không nên dùng thủ thuật giải phóng mạnh tay cho mọi đối tượng.

### 6.1. Phân quyền sở hữu theo thời gian tồn tại

| Phạm vi sống | Ví dụ | Điểm kết thúc hoặc bàn giao |
| --- | --- | --- |
| Một lần gọi hàm | Dữ liệu tạm khi giải mã JSON hoặc xử lý một file. | Kết thúc thao tác, đóng tài nguyên trong scope thích hợp. |
| Một thành phần giao diện | View, adapter, callback cập nhật UI. | Hủy ở vòng đời view/màn hình; loại bỏ tham chiếu tới View. |
| Một phiên màn hình/luồng tác vụ | View model, tiến trình tải của màn hình. | Hủy khi màn hình kết thúc thật sự hoặc chuyển quyền sở hữu có chủ đích. |
| Một phiên người dùng | Token phiên, cache liên quan tài khoản. | Đăng xuất, hết phiên, đổi tài khoản; xóa dữ liệu theo chính sách. |
| Cả ứng dụng hoặc tác vụ có điều phối | Cấu hình dùng chung, hàng đợi đồng bộ, tác vụ nền đã được lập lịch. | Có giới hạn bộ nhớ và cách quản lý ngoài vòng đời UI; tránh giữ reference đến màn hình. |

**Android:** `lifecycleScope` phù hợp với công việc gắn vòng đời một `LifecycleOwner`, `viewModelScope` phù hợp với công việc gắn tuổi thọ ViewModel; luồng UI thu thập trạng thái nên cân nhắc `repeatOnLifecycle` theo mức hoạt động cần thiết. Điều này không có nghĩa công việc phải sống bền qua lúc tiến trình bị hệ điều hành kết thúc. Tác vụ cần phục hồi sau khi ứng dụng bị đóng phải được thiết kế với lưu trữ bền vững và cơ chế lập lịch thích hợp, ví dụ **WorkManager** cho công việc trì hoãn đáp ứng điều kiện hệ điều hành.

**iOS:** controller/view model nên quản lý subscription, stream và `Task` của nó. Dữ liệu muốn tiếp tục sau khi màn hình biến mất nên được chuyển cho thành phần dài hạn đúng chức năng. Các API chạy nền iOS có giới hạn riêng; ARC **không duy trì** tác vụ nếu hệ điều hành đình chỉ hay chấm dứt tiến trình.

### 6.2. Ví dụ: đồng bộ phiếu kiểm kê khi mất mạng

Giả sử người dùng tạo 100 phiếu kiểm kê trong lúc offline rồi thoát màn hình:

1. **Dữ liệu phiếu** phải được lưu bền vững trong cơ sở dữ liệu cục bộ theo quy tắc nghiệp vụ; không nên chỉ nằm trong mảng của màn hình.
2. **View và callback UI** phải được hủy đăng ký khi màn hình không còn dùng; không để hàng đợi đồng bộ giữ Activity hoặc UIViewController.
3. **Bộ đồng bộ** chỉ cần giữ định danh phiếu, dữ liệu hoặc các tham chiếu đến repository/service thích hợp; không cần giữ toàn bộ đối tượng giao diện.
4. **Tác vụ nền** được lập lịch theo khả năng Android/iOS; hệ điều hành có thể trì hoãn hoặc chấm dứt tiến trình.
5. **Khi mở lại ứng dụng**, khôi phục trạng thái từ dữ liệu bền vững và gửi lại an toàn; không dựa vào một đối tượng còn sống trong RAM từ phiên trước.

Nếu cả 100 phiếu được giữ đồng thời dưới dạng ảnh độ phân giải cao trong ViewModel, bộ nhớ có thể tăng vọt dù không có memory leak theo nghĩa tham chiếu. Cách giải quyết có thể là nén/giảm kích thước ảnh, lưu file và chỉ giữ URI/định danh trong RAM, giải mã đúng kích cỡ cần hiển thị, dùng cache có giới hạn và tải theo nhu cầu.

## 7. Phân biệt rò rỉ, áp lực bộ nhớ và lỗi vòng đời

| Hiện tượng quan sát | Nguyên nhân khả dĩ | Cần xác minh |
| --- | --- | --- |
| Mỗi lần mở/đóng màn hình, số instance màn hình cũ tăng và không về mức hợp lý. | Listener, callback, task hoặc đối tượng dài hạn giữ màn hình. | Reference path đến GC root hoặc vòng strong trong memory graph; kiểm thử khi vòng đời đã kết thúc. |
| Bộ nhớ tăng nhanh khi xem danh sách ảnh nhưng giảm/ổn định sau đó. | Cache, ảnh giải mã lớn, đỉnh bộ nhớ tạm. | Dung lượng cache, kích thước ảnh và xu hướng sau nhiều chu kỳ; có thể không phải leak. |
| Giao diện giật khi cuộn dù bộ nhớ không tăng lâu dài. | Cấp phát liên tục, công việc GC, giải mã ảnh hoặc công việc UI nặng. | Allocation rate, profiler khung hình, dấu vết CPU/GC và điều kiện tái hiện. |
| Ứng dụng bị chấm dứt khi bộ nhớ thiếu. | Đỉnh sử dụng bộ nhớ cao, native allocation, cấu trúc dữ liệu lớn, leak hoặc áp lực toàn hệ thống. | Dấu vết sự kiện hệ thống, Java/native heap, thời điểm tăng tải và mẫu tái hiện. |
| Đã rời màn hình nhưng camera/vị trí vẫn hoạt động. | Session hoặc listener chưa hủy đúng vòng đời. | Quyền sở hữu tài nguyên và API dừng; giải phóng đối tượng chỉ là một phần. |
| Swift object không gọi `deinit` sau khi đóng màn hình. | Còn quyền sở hữu hợp lệ, chưa kết thúc chuyển cảnh, task giữ đối tượng, hoặc retain cycle. | Sơ đồ strong reference và vòng đời thực tế, không kết luận chỉ từ log `deinit`. |

**Memory leak** là tình trạng bộ nhớ/tài nguyên không còn cần thiết vẫn bị giữ; **memory pressure** là mức sử dụng gây khó khăn cho hệ thống. Hai hiện tượng có thể cùng xuất hiện nhưng không đồng nhất. Bộ nhớ heap không giảm ngay sau một tác vụ cũng không đủ bằng chứng leak: runtime có thể giữ vùng bộ nhớ đã cấp phát để tái sử dụng.

### 7.1. Quy trình đo trên Android

1. Tạo kịch bản lặp có thể tái hiện: mở danh sách, mở chi tiết, chụp ảnh mẫu, quay về; lặp một số lần đủ quan sát xu hướng.
2. Dùng **Android Studio Memory Profiler** để theo dõi lượng cấp phát, vùng Java/Kotlin và các bộ nhớ liên quan; khi cần có thể dùng heap dump để xem instance còn sống và đường tham chiếu.
3. Với lỗi Activity/Fragment cũ bị giữ, có thể dùng **LeakCanary** trong môi trường phát triển để hỗ trợ phát hiện đối tượng dự kiến đã được giải phóng và chuỗi tham chiếu giữ chúng.
4. Đối chiếu với mã đăng ký listener, vòng đời coroutine, cache bitmap và tài nguyên native. GC có thể được kích hoạt trong phép đo chẩn đoán nhưng **không dùng gọi GC thủ công như giải pháp sản xuất**.
5. Thực hiện lại sau khi sửa trên cùng thiết bị và kịch bản; đánh giá cả retained object count, hoạt động chức năng và độ trễ giao diện.

### 7.2. Quy trình đo trên iOS

1. Trong Xcode, dùng **Debug Memory Graph** để xem những object còn sống và mối liên hệ mạnh/yếu giữa chúng.
2. Dùng **Instruments – Allocations** để quan sát allocation, đối tượng còn được giữ và xu hướng tăng theo kịch bản.
3. Dùng **Instruments – Leaks** như một nguồn bằng chứng hỗ trợ; không nên suy rằng công cụ không phát hiện gì nghĩa là mọi retain cycle đã được loại trừ.
4. Đối chiếu closure capture list, delegate, observer, timer, các `Task` đang hoạt động và tài nguyên framework/native.
5. Kiểm thử lại sau khi hủy đăng ký hoặc thay đổi quyền sở hữu, đặc biệt trong kịch bản rời màn hình giữa lúc tác vụ bất đồng bộ đang chạy.

### 7.3. Lập biên bản đo có thể kiểm chứng

Ví dụ một kịch bản **minh họa**, không phải chuẩn số lượng instance cố định:

| Bước | Dữ liệu cần ghi |
| --- | --- |
| Chuẩn bị | Thiết bị, OS, phiên bản app, tài khoản thử, dữ liệu, thiết lập cache và mạng. |
| Tái hiện | Mở và đóng màn hình kiểm kê 30 lần, đợi chuyển cảnh và các thao tác dự kiến hoàn tất. |
| Quan sát | Số màn hình cũ còn sống, đường tham chiếu đến chúng, lượng bộ nhớ managed/native, số subscription còn hoạt động. |
| Phân tích | Đối tượng còn sống do điều hướng/back stack hợp lệ, cache có chủ đích hay callback ngoài ý muốn? |
| Khắc phục | Hủy listener/token, sửa capture hoặc quyền sở hữu, giới hạn cache, hủy tác vụ khi đúng vòng đời. |
| Đo lại | Cùng kịch bản, so sánh số object bị giữ và chức năng; ghi lại mọi thay đổi môi trường. |

Không yêu cầu mọi đối tượng biến mất ngay lập tức: trên Android, có thể cần chờ GC và các tham chiếu hợp lệ kết thúc; trên iOS, autorelease pool hoặc tương tác Objective-C cũng có thể ảnh hưởng thời điểm quan sát. Điều cần chứng minh là **không còn chuỗi giữ tham chiếu ngoài ý muốn** và bộ nhớ/tài nguyên ổn định theo nhu cầu sản phẩm.

## 8. Nếu ứng dụng dùng giải pháp đa nền tảng thì sao?

Các hệ thống đa nền tảng có thể sử dụng **nhiều bộ quản lý bộ nhớ trong cùng một ứng dụng**:

| Công nghệ / lớp thực thi | Điểm cần hiểu về quản lý bộ nhớ |
| --- | --- |
| **Android Kotlin/Java** | Đối tượng managed trên ART dùng GC; đối tượng native/JNI và tài nguyên OS vẫn có vòng đời riêng. |
| **iOS Swift/Objective-C với ARC** | Class instance theo ARC; phải quản lý strong/weak, vòng tham chiếu và tài nguyên Core Foundation/native. |
| **Flutter/Dart** | Đối tượng Dart được quản lý bằng GC của Dart VM/runtime; engine, ảnh/texture và plugin native có thể sử dụng tài nguyên ngoài Dart heap. |
| **React Native** | Đối tượng JavaScript chịu GC của JavaScript engine; mô-đun và view native sử dụng cơ chế quản lý của Android/iOS tương ứng. |
| **Kotlin Multiplatform** | Kotlin/JVM trên Android theo GC của runtime JVM/ART; Kotlin/Native trên iOS cũng có **GC riêng**, không đồng nghĩa mọi đối tượng Kotlin/Native đều được ARC quản lý. Đối tượng Swift/Objective-C tương tác qua interop vẫn tuân theo quy tắc ARC của phía Swift/Objective-C. |

Ví dụ React Native có thể hiển thị một màn hình native iOS: một object JavaScript giữ callback, callback gắn với native module và module giữ tài nguyên của iOS. Nếu màn hình không hủy subscription, một phía có thể tiếp tục giữ đối tượng phía còn lại hoặc tài nguyên native dù giao diện đã đóng. Vì vậy khi phân tích leak, phải xem **cả hai phía của bridge/interop**, không chỉ heap JavaScript hoặc chỉ Swift.

Với Flutter hoặc Kotlin Multiplatform, kết luận tương tự: “framework tự quản lý bộ nhớ” không có nghĩa plugin camera, luồng BLE, ảnh native hoặc kết nối nền không cần dọn dẹp. Cần đọc hợp đồng API của từng thư viện và thử nghiệm trên thiết bị Android/iOS thật.

## 9. Bài tập thực hành

### Tình huống

Một nhóm xây dựng ứng dụng kiểm kê trên Android bằng Kotlin và iOS bằng Swift. Người dùng mở màn hình quét mã, chụp ảnh sản phẩm, tạo phiếu offline và rời màn hình. Sau khoảng 30 lần mở/đóng:

- Trên Android, profiler cho thấy nhiều instance của màn hình quét cũ vẫn còn; lớp đăng ký sự kiện toàn ứng dụng có danh sách callback tăng dần.
- Trên iOS, `deinit` của đối tượng điều phối màn hình không được gọi; coordinator giữ closure `onScan` và controller giữ coordinator.
- Ảnh sản phẩm có độ phân giải lớn được đưa vào mảng để xem lại; có thời điểm bộ nhớ tăng mạnh dù không mở thêm màn hình.
- Hàng đợi phiếu offline cần đồng bộ sau này, kể cả khi màn hình đã bị đóng.

### Yêu cầu

1. Vẽ đồ thị tham chiếu có thể gây giữ màn hình trên Android và giải thích vì sao GC chưa thu hồi.
2. Vẽ vòng strong reference có thể có trên iOS; cho biết dùng `weak`, thay đổi chủ sở hữu hoặc hủy callback ở đâu.
3. Chỉ ra nguyên nhân gây **rò rỉ** và nguyên nhân gây **đỉnh bộ nhớ cao** trong tình huống; không đánh đồng hai loại.
4. Đề xuất cách tổ chức dữ liệu offline và tác vụ đồng bộ để không giữ đối tượng UI, đồng thời chịu được việc tiến trình bị hệ điều hành kết thúc.
5. Viết kế hoạch đo lại trên Android và iOS với ít nhất năm thông tin phải ghi vào biên bản.

### Gợi ý tự đối chiếu

- **Android:** callback của màn hình có thể dẫn từ bộ đăng ký toàn ứng dụng đến màn hình đã đóng. Cần hủy đăng ký ở mốc vòng đời tương ứng; GC không giải quyết khi đường từ root vẫn còn.
- **iOS:** controller/coordinator/closure có thể tạo vòng strong; sử dụng capture list phù hợp hoặc thay đổi cơ chế lưu callback. Không chọn `unowned` nếu controller có thể bị hủy trước khi callback chạy.
- **Ảnh:** giảm kích thước giải mã, giới hạn cache, lưu file/URI thay vì giữ toàn bộ bitmap trong RAM và dùng tải theo nhu cầu.
- **Offline:** lưu phiếu vào bộ nhớ bền vững, để bộ đồng bộ giữ dữ liệu/ID và phụ thuộc dịch vụ; không giữ Activity/UIViewController. Thiết kế gửi lại và phục hồi trạng thái theo giới hạn của Android/iOS.
- **Đo:** kiểm tra chuỗi tham chiếu trước và sau sửa, profiler allocation, đối tượng cũ còn sống, native memory và trạng thái tài nguyên; ghi rõ thiết bị, OS, kịch bản, bản ứng dụng và dữ liệu.

## 10. Checklist khi triển khai ứng dụng di động

- [ ] Đã xác định đối tượng nào sở hữu thành phần UI, listener, callback, task, cache và dữ liệu dài hạn.
- [ ] Đã phân biệt GC thu gom đối tượng không truy cập được với ARC đếm tham chiếu strong.
- [ ] Đã kiểm tra đường từ GC roots đến màn hình Android đã đóng và các vòng strong reference trên Swift.
- [ ] Listener, observer, timer, camera, file và subscription được hủy/đóng theo hợp đồng API.
- [ ] Coroutine/Task có chủ sở hữu rõ và được hủy hoặc chuyển quyền sở hữu khi đúng vòng đời.
- [ ] Hàng đợi offline sử dụng dữ liệu lưu bền vững, không dựa vào UI sống trong RAM để phục hồi.
- [ ] Ảnh, buffer và cache được giới hạn theo nhu cầu thiết bị, không giữ các đối tượng lớn vô thời hạn.
- [ ] Đã thử mở/đóng màn hình nhiều lần, mất mạng, chuyển nền, thay đổi quyền và tình huống thiếu bộ nhớ.
- [ ] Đã dùng công cụ đo phù hợp trên cả Android và iOS, ghi điều kiện thử và nguyên nhân giữ tham chiếu.
- [ ] Nếu dùng framework đa nền tảng, đã xem xét cả bộ nhớ runtime dùng chung lẫn tài nguyên native và bridge.

**Ghi nhớ:** GC và ARC đều giảm công sức quản lý **bộ nhớ đối tượng**, nhưng cả hai không hiểu đối tượng còn **có ích cho người dùng** hay không. Ứng dụng di động ổn định cần quan hệ sở hữu rõ ràng, dọn dẹp tài nguyên theo vòng đời và bằng chứng từ việc đo trên thiết bị thật.
