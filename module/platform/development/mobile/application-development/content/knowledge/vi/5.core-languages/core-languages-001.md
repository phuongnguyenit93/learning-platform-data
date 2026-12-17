# Kotlin với null safety, data class, sealed class và extension

> **Chương:** Ngôn ngữ nền tảng  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; sử dụng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và đánh giá khi nào nên chọn giải pháp đa nền tảng.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **kiểu không nullable** và **kiểu nullable**, áp dụng safe call, Elvis, smart cast và safe cast để xử lý dữ liệu có thể vắng mặt.
2. Định nghĩa **data class**, biết cách sử dụng và giới hạn của equals, hashCode, toString, componentN và copy.
3. Mô hình hóa trạng thái hoặc kết quả nghiệp vụ bằng **sealed class/sealed interface** và xử lý đầy đủ các trường hợp bằng when.
4. Viết **extension function/property** cho kiểu có sẵn, giải thích vì sao extension được phân giải tĩnh và không phải cơ chế override.
5. Kết hợp các khả năng trên trong tình huống Android thực tế: kiểm tra phiếu, lưu cục bộ, thông báo lỗi và đồng bộ khi có mạng.
6. Nhận diện giới hạn của an toàn kiểu khi tương tác Java, Android SDK, dữ liệu mạng và vòng đời tiến trình.

## 1. Kotlin trong phát triển ứng dụng di động

Kotlin được dùng rộng rãi để phát triển ứng dụng **Android gốc** và làm việc với các thư viện Jetpack. Trong dự án có cả Android và iOS, **Kotlin Multiplatform (KMP)** có thể giúp chia sẻ một phần mô hình, logic nghiệp vụ hoặc tầng dữ liệu. Mức độ chia sẻ phụ thuộc API, thư viện và kiến trúc; giao diện và tích hợp hệ điều hành vẫn phải được thiết kế, kiểm thử phù hợp với mỗi nền tảng. iOS gốc thường sử dụng Swift/Objective-C.

Bốn công cụ ngôn ngữ có mối liên hệ trực tiếp đến ứng dụng di động:

| Khả năng | Câu hỏi kỹ thuật | Ví dụ |
|---|---|---|
| **Null safety** | Một giá trị có thể không tồn tại không? | Người dùng có nhập ghi chú hay chưa? |
| **Data class** | Những thuộc tính nào hợp thành một bản ghi? | Phiếu bảo trì với mã thiết bị, ghi chú, URI ảnh |
| **Sealed class/interface** | Tác vụ có những kết quả loại trừ nhau nào? | Lưu cục bộ thành công, dữ liệu sai, lỗi lưu trữ |
| **Extension** | Cách xử lý ngắn nào cần dùng lặp lại? | Chuẩn hóa chuỗi mã thiết bị, bỏ ghi chú trắng |

**Nguyên tắc:** các tính năng Kotlin làm trạng thái và dữ liệu rõ ràng hơn ở cấp mã nguồn. Chúng không tự bảo đảm dữ liệu được lưu xuống đĩa, quyền truy cập được cấp hoặc tác vụ nền sẽ chạy đúng giờ. Những yêu cầu đó vẫn cần API Android/iOS và thiết kế hệ thống thích hợp.

## 2. Null safety: biến kiểu dữ liệu thành một phần của hợp đồng

Trong Kotlin, dấu hỏi **?** ở cuối tên kiểu có nghĩa giá trị có thể là null.

~~~kotlin
val deviceCode: String = "EQ-01"
val optionalNote: String? = null

println(deviceCode.length) // Hợp lệ
// println(optionalNote.length) // Lỗi biên dịch: optionalNote có thể null
~~~

**String** không cho phép gán null trong hệ kiểu Kotlin thông thường; **String?** cho phép chuỗi hoặc null.

~~~kotlin
var code: String = "EQ-01"
// code = null // Không hợp lệ

var photoUri: String? = null
photoUri = "content://example/photo/1" // Hợp lệ
~~~

Dùng kiểu nullable khi **vắng mặt là trạng thái hợp lệ**. Chẳng hạn ghi chú tùy chọn có thể null; nhưng mã thiết bị bắt buộc nên được kiểm tra và dùng kiểu không nullable sau khi xác nhận.

Null safety không đồng nghĩa chuỗi hợp lệ: **String** vẫn có thể bằng chuỗi rỗng hoặc chỉ chứa khoảng trắng.

### 2.1. Kiểm tra null và smart cast

~~~kotlin
fun nameLength(name: String?): Int {
    if (name != null) {
        // Trong nhánh này Kotlin có thể xem name như String
        return name.length
    }
    return 0
}
~~~

**Smart cast** là việc trình biên dịch thu hẹp kiểu sau điều kiện kiểm tra nếu xác định giá trị ổn định. Không phải mọi thuộc tính mutable đều có thể smart cast: một thuộc tính **var** có thể thay đổi giữa hai lần truy cập.

~~~kotlin
class ScreenState {
    var title: String? = null
}

fun render(state: ScreenState) {
    val stableTitle = state.title
    if (stableTitle != null) {
        println(stableTitle.length)
    }
}
~~~

Bản sao cục bộ giúp diễn đạt chính xác giá trị đã được kiểm tra. Nó không thay thế cơ chế đồng bộ nếu đối tượng được nhiều luồng cùng truy cập.

### 2.2. Safe call: ?.

Safe call chỉ truy cập giá trị bên phải khi đối tượng bên trái không null.

~~~kotlin
val note: String? = null
val length: Int? = note?.length

println(length) // null
~~~

Có thể nối các lần truy cập:

~~~kotlin
data class Address(val city: String?)
data class Employee(val address: Address?)

fun cityOf(employee: Employee?): String? =
    employee?.address?.city
~~~

Kết quả là **String?**, vì bất kỳ bước nào cũng có thể trả null.

### 2.3. Elvis operator: ?:

Elvis chọn phương án bên phải khi vế trái là null.

~~~kotlin
fun displayNote(note: String?): String =
    note?.trim()?.takeIf { it.isNotEmpty() } ?: "Không có ghi chú"
~~~

Hàm **takeIf** trả chính đối tượng khi điều kiện đúng, ngược lại trả null. Biểu thức trên xử lý cả null lẫn chuỗi toàn khoảng trắng.

Elvis cũng chấp nhận **return** hoặc **throw** ở bên phải:

~~~kotlin
fun requireCode(raw: String?): String {
    val code = raw?.trim()?.takeIf { it.isNotEmpty() }
        ?: throw IllegalArgumentException("Mã thiết bị bị thiếu")
    return code
}
~~~

Dùng exception hay kết quả lỗi cấu trúc cần theo hợp đồng API. Khi xử lý biểu mẫu do người dùng nhập, **sealed result** thường giúp hiển thị lỗi có kiểm soát hơn việc để exception đi thẳng lên UI.

### 2.4. let để làm việc với giá trị tồn tại

~~~kotlin
fun previewPhoto(uri: String?) {
    uri?.let { value ->
        println("URI ảnh: " + value)
    }
}
~~~

Trong khối **let**, **value** là chuỗi không null. Tuy nhiên, việc có chuỗi URI không chứng minh tệp tồn tại hoặc ứng dụng còn quyền đọc ảnh đó.

### 2.5. Vì sao tránh !!

**!!** yêu cầu coi giá trị như không null và có thể ném **NullPointerException** nếu giá trị thực sự là null.

~~~kotlin
val note: String? = null
// println(note!!.length) // Ném exception khi chạy
~~~

Trên di động, dữ liệu có thể vắng mặt khi màn hình được khôi phục, mạng không phản hồi, người dùng từ chối quyền hoặc API trả kết quả bất thường. Không dùng **!!** như cách nhanh để loại bỏ cảnh báo của trình biên dịch.

### 2.6. Safe cast: as?

~~~kotlin
fun textFrom(value: Any?): String? {
    return value as? String
}
~~~

**as?** trả null nếu không ép được sang kiểu mong đợi. Nó bảo vệ khỏi lỗi cast ở trường hợp này nhưng không kiểm tra nội dung chuỗi đúng định dạng hay mã thiết bị có tồn tại.

### 2.7. Nullable collection và phần tử nullable

~~~kotlin
val a: List<String>? = null
val b: List<String?> = listOf("EQ-01", null, "EQ-03")
val c: List<String?>? = null

val existing: List<String> = b.filterNotNull()
~~~

- **List<String>?**: bản thân danh sách có thể vắng mặt.
- **List<String?>**: danh sách tồn tại, mỗi phần tử có thể null.
- **List<String?>?**: cả hai trường hợp trên đều có thể.

Trong một ứng dụng có màn hình danh sách, “đang tải”, “danh sách rỗng” và “tải thất bại” thường là ba trạng thái nghiệp vụ khác nhau; không nên gộp tất cả thành **List? = null**.

## 3. Giới hạn của null safety ở ranh giới hệ thống

Kotlin phát hiện nhiều lỗi null tại thời điểm biên dịch, nhưng không thể xác thực mọi dữ liệu bên ngoài.

### 3.1. Java platform types

Khi dùng một API Java thiếu annotation nullability rõ ràng, Kotlin có thể nhìn kiểu trả về như **platform type** và cho phép các phép gán linh hoạt hơn. Giá trị thực tế từ runtime vẫn có thể null.

Một hướng xử lý là **đặt kiểu nullable rõ ràng tại tầng adapter Kotlin**, kiểm tra trước khi dùng, thêm annotation nullability ở code Java thuộc quyền kiểm soát và kiểm thử các trường hợp Java trả null. Không mặc nhiên tin giá trị không null chỉ vì IDE cho phép truy cập.

### 3.2. lateinit không làm giá trị luôn sẵn sàng

~~~kotlin
class SessionHolder {
    lateinit var sessionToken: String

    fun initialize(token: String) {
        sessionToken = token
    }

    fun readToken(): String = sessionToken
}
~~~

Nếu gọi **readToken()** trước **initialize()**, Kotlin ném **UninitializedPropertyAccessException**. **lateinit** là cam kết sẽ khởi tạo sau, không phù hợp với giá trị thật sự có thể thiếu.

Trên Android, Activity/Fragment có thể được tạo lại, tiến trình có thể bị thu hồi và tác vụ bất đồng bộ có thể kết thúc ở thời điểm khác dự kiến. Cần đặt đối tượng đúng vòng đời và dùng mô hình trạng thái phù hợp; không phụ thuộc vào một thuộc tính **lateinit** để lưu dữ liệu nghiệp vụ bền vững.

### 3.3. Null phải mang ý nghĩa cụ thể

| Tình huống | Cách mô hình hóa gợi ý | Lý do |
|---|---|---|
| Không nhập ghi chú | **String?** | Sự vắng mặt hợp lệ |
| Đã tải nhưng chưa có phiếu | **emptyList()** | Dữ liệu hợp lệ, số phần tử bằng 0 |
| Đang tải dữ liệu | **Loading** | Tác vụ chưa xong |
| Người dùng từ chối vị trí | **PermissionDenied** | Có nguyên nhân và hành động riêng |
| Lưu xuống đĩa thất bại | **StorageFailed** | Là lỗi, không phải “không có dữ liệu” |
| Lưu local nhưng chưa gửi server | **PendingSync** | Một giai đoạn nghiệp vụ cần hiển thị |

## 4. Data class: biểu diễn dữ liệu có cấu trúc

Một **data class** phù hợp cho đối tượng chủ yếu mô tả giá trị, chẳng hạn phiếu bảo trì, bản ghi danh sách hoặc dữ liệu trao đổi giữa các tầng.

~~~kotlin
data class MaintenanceDraft(
    val deviceCode: String,
    val note: String?,
    val photoUri: String?,
    val createdAtEpochMs: Long
)

val draft = MaintenanceDraft(
    deviceCode = "EQ-01",
    note = null,
    photoUri = null,
    createdAtEpochMs = 1700000000000L
)
~~~

**createdAtEpochMs** ở đây là số mili giây tính từ Unix epoch để minh họa cách đặt tên và lưu một giá trị thời gian; không phải mốc thời gian của nghiệp vụ được giao.

### 4.1. Những thành phần được trình biên dịch tạo

Với data class hợp lệ, trình biên dịch sinh ra:

- **equals()** và **hashCode()** dựa trên những thuộc tính ở primary constructor.
- **toString()** cung cấp biểu diễn văn bản của đối tượng.
- **component1(), component2(), ...** cho destructuring.
- **copy()** cho phép tạo đối tượng mới, giữ giá trị cũ ở những thuộc tính không thay đổi.

~~~kotlin
data class Device(val code: String, val label: String)

val a = Device("EQ-01", "Máy bơm")
val b = Device("EQ-01", "Máy bơm")
val c = a.copy(label = "Máy bơm số 1")

println(a == b)  // true: bằng nhau theo giá trị
println(a === b) // false: là hai đối tượng khác nhau
println(c.label) // Máy bơm số 1

val (code, label) = c
println(code + " / " + label)
~~~

- **==** kiểm tra tính tương đương về giá trị.
- **===** kiểm tra hai tham chiếu trỏ tới cùng một đối tượng.

### 4.2. Thuộc tính trong thân class không tham gia equals và copy

~~~kotlin
data class DeviceReading(val code: String) {
    var displayHint: String = ""
}

val one = DeviceReading("EQ-01").apply {
    displayHint = "Bản cũ"
}
val two = DeviceReading("EQ-01").apply {
    displayHint = "Bản mới"
}

println(one == two)               // true
println(one.copy().displayHint)   // "" (giá trị khởi tạo ban đầu)
~~~

Các phương thức được sinh ra không tính **displayHint**, vì thuộc tính này nằm trong thân class. Đừng đặt dữ liệu quan trọng để xác định giá trị đối tượng ở thân class rồi kỳ vọng **copy** và **equals** luôn xét đến.

### 4.3. copy là sao chép nông

~~~kotlin
data class DraftGroup(val codes: MutableList<String>)

val original = DraftGroup(mutableListOf("EQ-01"))
val duplicate = original.copy()
duplicate.codes.add("EQ-02")

println(original.codes) // [EQ-01, EQ-02]
~~~

Hai đối tượng có thể dùng **chung tham chiếu** đến một danh sách mutable. Cách an toàn hơn với ví dụ danh sách chuỗi là ưu tiên cấu trúc không biến đổi và tạo phiên bản mới:

~~~kotlin
data class SafeDraftGroup(val codes: List<String>)

val original = SafeDraftGroup(listOf("EQ-01"))
val next = original.copy(codes = original.codes + "EQ-02")

println(original.codes) // [EQ-01]
println(next.codes)     // [EQ-01, EQ-02]
~~~

**List** trong Kotlin là giao diện chỉ đọc, chưa phải bảo đảm bất biến sâu đối với mọi implementation và phần tử lồng nhau. Nếu cấu trúc chứa đối tượng mutable, cần kiểm soát chia sẻ tham chiếu ở từng tầng.

### 4.4. Cẩn thận với hashCode của đối tượng mutable

~~~kotlin
data class MutableDevice(var code: String)

val device = MutableDevice("EQ-01")
val set = hashSetOf(device)
device.code = "EQ-99"

// Không nên giả định set.contains(device) còn hoạt động như trước.
~~~

Khi thuộc tính tham gia **hashCode** thay đổi trong lúc đối tượng là phần tử của **HashSet** hoặc khóa **HashMap**, cấu trúc hash có thể không tìm thấy phần tử đúng cách. Với value model, ưu tiên **val** và tạo bản mới bằng **copy**.

### 4.5. Data class không tự biết cách lưu hay truyền dữ liệu

Khai báo data class không tự tạo bảng Room, mã JSON, Parcelable hoặc đồng bộ máy chủ. Ứng dụng cần cơ chế lưu trữ, chuyển đổi và kiểm tra dữ liệu phù hợp. Ví dụ khi JSON thiếu một trường hoặc trường có giá trị null, hành vi sẽ tùy cấu hình thư viện serialization, giá trị mặc định và hợp đồng API.

## 5. Sealed class và sealed interface: mô hình kết quả có giới hạn

Một hàm lấy vị trí có thể trả dữ liệu hoặc không trả dữ liệu. Nếu không có tọa độ vì **chưa cấp quyền**, trải nghiệm khác trường hợp **GPS đang tắt**.

~~~kotlin
sealed interface LocationResult {
    data class Available(
        val latitude: Double,
        val longitude: Double
    ) : LocationResult

    object PermissionDenied : LocationResult
    object LocationDisabled : LocationResult
    data class Failed(val reason: String) : LocationResult
}

fun locationLabel(result: LocationResult): String =
    when (result) {
        is LocationResult.Available ->
            "Đã có tọa độ: " + result.latitude + ", " + result.longitude
        LocationResult.PermissionDenied ->
            "Chưa cấp quyền vị trí"
        LocationResult.LocationDisabled ->
            "Dịch vụ vị trí chưa bật"
        is LocationResult.Failed ->
            "Không đọc được vị trí: " + result.reason
    }
~~~

**when** đã bao quát mọi nhánh nên có thể dùng như biểu thức mà không cần **else**. Khi thêm loại mới vào sealed hierarchy, compiler có thể giúp phát hiện những biểu thức **when** cần bổ sung nhánh.

Một **sealed declaration** giới hạn các lớp con trực tiếp theo quy tắc của Kotlin, thường phải cùng module và package trong dự án Kotlin thông thường. Dự án Kotlin Multiplatform có thêm quy tắc liên quan tới source set. Tập kiểu con vì vậy đủ được kiểm soát để compiler hỗ trợ kiểm tra tính đầy đủ.

### 5.1. Khi nào dùng sealed class hoặc sealed interface?

| Tiêu chí | Sealed class | Sealed interface |
|---|---|---|
| Constructor và trạng thái cơ sở | Có thể có constructor, thuộc tính và hiện thực chung | Không có constructor hay trạng thái lưu trữ như một class |
| Cấu trúc kế thừa | Một class chỉ có một superclass trực tiếp | Một class có thể triển khai nhiều interface |
| Cách dùng thích hợp | Các kết quả chia sẻ một phần trạng thái/hành vi ở cơ sở | Hợp đồng mở rộng cho nhiều loại kết quả |
| Kiểm tra when | Có thể exhaustive theo sealed hierarchy | Có thể exhaustive theo sealed hierarchy |

Không có lý do chọn sealed class hoặc sealed interface chỉ vì “nhanh hơn”. Quyết định nên dựa vào quan hệ kiểu và khả năng mô hình hóa.

### 5.2. Phân biệt sealed và enum

~~~kotlin
enum class Priority {
    LOW, NORMAL, HIGH
}
~~~

**Enum** thích hợp cho tập hằng có cùng cấu trúc. **Sealed** phù hợp khi mỗi trường hợp cần mang dữ liệu khác nhau:

~~~kotlin
sealed interface SaveDraftResult {
    data class SavedLocally(val localId: String) : SaveDraftResult
    data class ValidationFailed(val message: String) : SaveDraftResult
    data class StorageFailed(val message: String) : SaveDraftResult
}
~~~

Nếu dùng một enum **SUCCESS/ERROR** cùng nhiều trường nullable, code dễ tạo tổ hợp mâu thuẫn: thành công nhưng vẫn có lỗi, hoặc thất bại nhưng không có thông điệp. Sealed cho phép mô hình hóa đúng dữ liệu theo từng trường hợp.

### 5.3. Đừng gộp lưu cục bộ và đồng bộ máy chủ

Trong ứng dụng ngoại tuyến, cần phân biệt hai quá trình:

~~~kotlin
sealed interface SyncStatus {
    object Pending : SyncStatus
    object Syncing : SyncStatus
    data class Synced(val serverId: String) : SyncStatus
    data class Failed(
        val message: String,
        val canRetry: Boolean
    ) : SyncStatus
}

fun syncLabel(status: SyncStatus): String =
    when (status) {
        SyncStatus.Pending -> "Chờ đồng bộ"
        SyncStatus.Syncing -> "Đang đồng bộ"
        is SyncStatus.Synced -> "Đã đồng bộ: " + status.serverId
        is SyncStatus.Failed ->
            if (status.canRetry) "Lỗi đồng bộ, có thể thử lại"
            else "Lỗi đồng bộ, cần xử lý"
    }
~~~

**SavedLocally** chỉ chứng minh đã lưu trên thiết bị theo hợp đồng repository. Chỉ nhánh **Synced** sau khi máy chủ xác nhận mới được hiển thị là “Đã đồng bộ”.

**Lưu ý vòng đời:** sealed state trong RAM sẽ mất nếu hệ điều hành thu hồi tiến trình. Cần ghi bền vững trạng thái quan trọng và dựng lại từ dữ liệu lưu trữ khi ứng dụng mở lại.

## 6. Extension function/property: thao tác dùng chung, lời gọi dễ đọc

**Extension function** giúp bổ sung cách gọi cho một kiểu đã có mà không sửa định nghĩa lớp.

~~~kotlin
fun String.normalizedDeviceCode(): String =
    trim().uppercase()

val code = "  eq-01  ".normalizedDeviceCode()
println(code) // EQ-01
~~~

Quy tắc đổi chữ hoa chỉ đúng nếu nghiệp vụ **không phân biệt chữ hoa/thường** trong mã thiết bị. Nếu quy tắc mã phân biệt hoa/thường thì cần giữ nguyên.

### 6.1. Extension receiver có thể nullable

~~~kotlin
fun String?.normalizedOptionalNote(): String? =
    this?.trim()?.takeIf { it.isNotEmpty() }

println("  Kiểm tra pin  ".normalizedOptionalNote()) // Kiểm tra pin
println("   ".normalizedOptionalNote())              // null

val missing: String? = null
println(missing.normalizedOptionalNote())             // null
~~~

Receiver của extension ở đây có kiểu **String?**, vì vậy extension tự xử lý trường hợp giá trị không tồn tại.

### 6.2. Extension property không có backing field

~~~kotlin
val String?.hasText: Boolean
    get() = !this.isNullOrBlank()

println("  ".hasText) // false
println("A".hasText)  // true
~~~

Extension property chỉ cung cấp phép truy cập có dạng thuộc tính; nó không thêm một vùng lưu trữ mới vào instance của **String**.

### 6.3. Extension được phân giải tĩnh, không phải override

~~~kotlin
open class Message
class ErrorMessage : Message()

fun Message.label(): String = "Thông điệp"
fun ErrorMessage.label(): String = "Thông điệp lỗi"

val item: Message = ErrorMessage()
println(item.label()) // Thông điệp
~~~

Extension được chọn theo kiểu được khai báo của **item** là **Message**. Đây không phải cơ chế dispatch động như **override** của member function. Khi member function áp dụng được có cùng tên và chữ ký, member được ưu tiên hơn extension tương ứng.

Extension cũng tuân thủ visibility thông thường và **không thể tự động đọc thuộc tính private** của lớp nhận.

### 6.4. Khi nào extension nên/không nên dùng?

Nên dùng cho những phép chuyển đổi nhỏ, tường minh, ít tác dụng phụ như:

- Làm sạch chuỗi nhập.
- Đổi một kết quả có cấu trúc thành nhãn hiển thị ở tầng UI.
- Chuẩn hóa định dạng dữ liệu giữa các lớp.
- Tính thuộc tính dẫn xuất dễ hiểu.

Tránh dùng extension để che thao tác gửi mạng, ghi cơ sở dữ liệu, xin quyền hoặc tác vụ nền dưới tên có vẻ thuần túy. Những hoạt động đó nên đặt ở service/use case/repository, có phụ thuộc rõ, xử lý lỗi và vòng đời thích hợp.

## 7. Ví dụ tích hợp: lưu phiếu bảo trì trên thiết bị

Giả sử nhân viên bảo trì nhập **mã thiết bị bắt buộc**, **ghi chú tùy chọn** và **URI ảnh tùy chọn**. Ứng dụng cần xác thực, chuẩn hóa và lưu bản nháp bằng repository bền vững.

### 7.1. Mô hình dữ liệu

~~~kotlin
data class MaintenanceDraft(
    val deviceCode: String,
    val note: String?,
    val photoUri: String?
)
~~~

**photoUri** ở đây là chuỗi đơn giản để minh họa. Trong ứng dụng Android thật, tầng tích hợp camera/chọn ảnh có thể dùng **Uri** cùng quy tắc quyền đọc, cấp quyền tồn tại bao lâu và xử lý tệp không còn truy cập được.

### 7.2. Extension chuẩn hóa

~~~kotlin
fun String.normalizedCode(): String = trim().uppercase()

fun String?.normalizedNote(): String? =
    this?.trim()?.takeIf { it.isNotEmpty() }
~~~

### 7.3. Mô hình kết quả

~~~kotlin
sealed interface SaveDraftResult {
    data class SavedLocally(val localId: String) : SaveDraftResult
    data class ValidationFailed(val message: String) : SaveDraftResult
    data class StorageFailed(val message: String) : SaveDraftResult
}
~~~

Không có nhánh “đã đồng bộ”, vì đây là use case **lưu xuống thiết bị**.

### 7.4. Repository và use case

~~~kotlin
import kotlinx.coroutines.CancellationException

interface DraftRepository {
    /** Chỉ trả localId sau khi ghi bền vững thành công. */
    suspend fun insert(draft: MaintenanceDraft): String
}

class SaveDraftUseCase(
    private val repository: DraftRepository
) {
    suspend fun execute(input: MaintenanceDraft): SaveDraftResult {
        val code = input.deviceCode.normalizedCode()

        if (code.isBlank()) {
            return SaveDraftResult.ValidationFailed(
                "Mã thiết bị không được để trống"
            )
        }

        val normalized = input.copy(
            deviceCode = code,
            note = input.note.normalizedNote()
        )

        return try {
            val id = repository.insert(normalized)
            SaveDraftResult.SavedLocally(id)
        } catch (cancelled: CancellationException) {
            throw cancelled
        } catch (error: Exception) {
            SaveDraftResult.StorageFailed(
                "Chưa thể lưu phiếu trên thiết bị"
            )
        }
    }
}
~~~

Đây là đoạn minh họa **thiết kế kiểu dữ liệu**; cần một implementation **DraftRepository** thật (ví dụ dùng Room/SQLite) và dependency coroutine phù hợp để chạy hoàn chỉnh.

Điểm quan trọng:

1. **Null safety** cho biết ghi chú và URI có thể không tồn tại.
2. **Data class** đại diện phiếu, **copy** tạo bản đã chuẩn hóa mà không sửa ngầm dữ liệu ban đầu.
3. **Extension** gom logic làm sạch chuỗi.
4. **Sealed result** nói rõ lỗi kiểm tra, lỗi lưu hay đã lưu cục bộ thành công.
5. **suspend** không tự chuyển công việc I/O sang luồng nền; repository cần dùng API/dispatcher thích hợp.
6. **CancellationException** được ném lại để coroutine hủy đúng cách; không biến thao tác hủy thành lỗi lưu thông thường.
7. **catch Exception** bao bọc lỗi lưu để tránh đẩy chi tiết hệ thống lên giao diện, nhưng hệ thống kỹ thuật vẫn cần ghi log/telemetry an toàn và phân biệt lỗi dự kiến khi phù hợp.
8. **localId** phải đại diện một bản ghi đã được lưu đúng hợp đồng; không chỉ là ID mới tạo trong RAM.

### 7.5. Ánh xạ kết quả sang thông điệp UI

~~~kotlin
fun saveMessage(result: SaveDraftResult): String =
    when (result) {
        is SaveDraftResult.SavedLocally ->
            "Đã lưu trên thiết bị: " + result.localId +
                " — chờ đồng bộ"
        is SaveDraftResult.ValidationFailed ->
            result.message
        is SaveDraftResult.StorageFailed ->
            result.message
    }
~~~

**when** không có **else** giúp điểm hiển thị này phải được cập nhật khi thêm loại kết quả mới. Ở ứng dụng thật, UI state có thể giữ thêm icon, hành động thử lại và mô tả trợ năng; không dùng màu đơn độc để truyền trạng thái.

### 7.6. Vì sao repository cần giao dịch?

Nếu lưu phiếu và tạo hàng đợi đồng bộ là **hai ghi chép bắt buộc phải cùng thành công**, cần một giao dịch hoặc chiến lược đảm bảo tính nhất quán. Nếu chỉ lưu phiếu nhưng chưa ghi được hàng đợi, không nên trả trạng thái khiến người dùng tưởng phiếu chắc chắn sẽ tự đồng bộ. **Data class** và **sealed** làm hợp đồng rõ, nhưng tính nhất quán đến từ triển khai lưu trữ.

## 8. Phân biệt trạng thái toàn màn hình và trạng thái tác vụ

Một mô hình màn hình có thể bắt đầu bằng:

~~~kotlin
sealed interface DraftScreenState {
    object Loading : DraftScreenState
    data class Ready(val draft: MaintenanceDraft) : DraftScreenState
    data class Error(val message: String) : DraftScreenState
}
~~~

Nhưng nếu nhân viên đang sửa phiếu mà **đồng bộ** thất bại, chuyển toàn màn hình sang **Error** có thể làm mất khả năng tiếp tục nhập. Một cách thiết kế là tách các trục độc lập:

~~~kotlin
data class DraftUiState(
    val draft: MaintenanceDraft,
    val isSaving: Boolean,
    val validationMessage: String?,
    val syncStatus: SyncStatus
)
~~~

Ở đây, **SyncStatus** là sealed interface ở phần trước. Mô hình này cho phép một phiếu vẫn tồn tại trên màn hình khi đồng bộ đang chờ hoặc thất bại. Tuy nhiên, tránh dùng quá nhiều Boolean có thể dẫn đến tổ hợp mâu thuẫn, chẳng hạn **isSaving = true** đồng thời một kết quả cuối cùng cho cùng tác vụ.

| Câu hỏi | Gợi ý mô hình |
|---|---|
| Giá trị có thể vắng mặt hợp lệ? | **T?** |
| Nhiều trường hợp thành một bản ghi? | **data class** |
| Kết quả loại trừ nhau? | **sealed class/interface** |
| Nhiều trạng thái độc lập cùng tồn tại? | **data class** có các state con |
| Hàm tiện ích ngắn trên kiểu có sẵn? | **extension** |

**Lưu ý:** state trong ViewModel hay RAM không tự tồn tại qua lần tiến trình bị hệ điều hành kết thúc. Khi phiếu cần sống lâu, hãy lưu dữ liệu bền vững và tạo lại UI state khi khởi động.

## 9. Quyền truy cập Android và kiểu kết quả

Camera, vị trí, tệp và thông báo chịu sự quản lý của SDK và chính sách hệ điều hành. Một mô hình miền đơn giản:

~~~kotlin
sealed interface CameraAccess {
    object Granted : CameraAccess
    object Denied : CameraAccess
    object Unavailable : CameraAccess
}
~~~

Cách phân loại chính xác cần dựa vào API của Android và ngữ cảnh ứng dụng. Không tự suy rằng sau một lần bị từ chối quyền thì hệ điều hành sẽ không bao giờ hỏi lại, hoặc luôn phân biệt được từ chối vĩnh viễn bằng một cờ duy nhất.

**Null URI không tự nói lý do**: có thể người dùng không chụp, đã hủy chọn ảnh, thiếu quyền hoặc tệp đã không còn. Khi những kết quả có hành vi khác nhau, dùng sealed result.

Ngoài ra, **URI khác null không bảo đảm vẫn có quyền đọc**. Sau khi tiến trình bị thu hồi hoặc thiết bị khởi động lại, cần kiểm tra lại quyền và cơ chế lưu quyền truy cập thích hợp cho loại URI/API mà ứng dụng dùng.

## 10. Tác vụ nền và dữ liệu ngoại tuyến

Ví dụ một hàng đợi đồng bộ:

~~~kotlin
data class PendingOperation(
    val operationId: String,
    val localDraftId: String,
    val attemptCount: Int
)
~~~

Mô hình này chỉ là dữ liệu. Một hệ thống thực tế cần:

- Ghi phiếu và hàng đợi xuống cơ chế lưu bền vững.
- Gắn mã thao tác duy nhất để server tránh tạo bản ghi trùng khi gửi lại.
- Phân biệt lỗi tạm thời có thể retry với lỗi nghiệp vụ cần người dùng xử lý.
- Dùng cơ chế tác vụ nền Android như **WorkManager** khi phù hợp, tuân thủ giới hạn pin, mạng và thời điểm chạy.
- Khôi phục hàng đợi khi tiến trình mở lại; không giả định sealed state trong RAM là nguồn dữ liệu duy nhất.
- Kiểm tra xung đột nếu hai thiết bị sửa cùng một bản ghi.

Với iOS hoặc Kotlin Multiplatform, mã nghiệp vụ có thể chia sẻ ở mức nhất định, nhưng cơ chế nền và quyền trên iOS phải tuân thủ SDK/quy tắc riêng. Không xem sealed class hay coroutine là bảo đảm tác vụ nền chạy đúng một thời điểm.

## 11. Hướng dẫn thiết kế API Kotlin dễ bảo trì

### 11.1. Tránh nullable quá rộng

Nếu hàm có thể gặp “chưa cấp quyền”, “dịch vụ tắt” và “đọc dữ liệu thất bại”, trả **Location?** sẽ đánh mất thông tin. Hãy dùng kiểu kết quả rõ nghĩa và chuyển từng trường hợp thành thông điệp/thao tác riêng.

### 11.2. Đặt việc kiểm tra ở đúng tầng

- **UI:** phản hồi nhanh cho người dùng khi bỏ trống trường bắt buộc.
- **Domain/use case:** bảo vệ quy tắc nghiệp vụ bất kể màn hình gọi đến.
- **Repository/server:** xác thực dữ liệu, phân quyền và đảm bảo toàn vẹn lưu trữ.

Kiểu **String** không nullable vẫn có thể chứa mã rỗng hoặc sai định dạng, nên các tầng không thể bỏ qua validation.

### 11.3. Ưu tiên bất biến có chủ đích

**val** và **copy** giúp biểu diễn sự thay đổi bằng một giá trị mới. Điều này thường hữu ích cho UI state, nhưng cần nhớ **copy nông** và **val** không bảo đảm đối tượng lồng nhau bất biến. Khi dùng nhiều luồng hoặc coroutine, cần thiết kế quyền sở hữu dữ liệu và đồng bộ phù hợp.

### 11.4. Không lộ thông tin nhạy cảm qua toString/log

**toString** được sinh ra của data class có thể chứa toàn bộ giá trị thuộc tính ở primary constructor. Tránh ghi đối tượng chứa token, mật khẩu, vị trí riêng tư hoặc dữ liệu nhạy cảm vào log một cách vô thức. Nếu cần log, chỉ ghi các trường được phép và giảm mức chi tiết.

## 12. Những lỗi thường gặp

| Lỗi | Hậu quả | Cách xử lý |
|---|---|---|
| Dùng **!!** với dữ liệu mạng, permission hoặc giá trị khôi phục | Crash khi null | Kiểm tra/null-safe hoặc sealed result |
| Dùng **String** và tưởng chuỗi luôn hợp lệ | Dữ liệu rỗng/sai định dạng vẫn lọt | Validation nghiệp vụ |
| Trả null cho mọi lỗi | Không phân biệt cách khôi phục | Sealed result với payload phù hợp |
| Tin Java platform type là không null | NPE tại runtime | Adapter nullable, annotation, test |
| Dùng **lateinit** cho dữ liệu có thể vắng mặt | Lỗi chưa khởi tạo | Nullable/lazy/state đúng ngữ cảnh |
| Nghĩ **copy** tự sao chép sâu | State thay đổi qua tham chiếu chung | Dữ liệu bất biến/copy từng tầng |
| Đặt dữ liệu giá trị ở thân data class | equals/copy bỏ qua thuộc tính đó | Chuyển vào primary constructor |
| Thay đổi var dùng cho hashCode trong HashSet | Không tìm được phần tử | Value model bất biến |
| Dùng enum và hàng loạt trường nullable để mô tả kết quả | Có tổ hợp trạng thái vô nghĩa | Sealed class/interface |
| Thêm **else** cho mọi when trên sealed | Bỏ lỡ cảnh báo thiếu nhánh mới | Liệt kê đầy đủ trường hợp |
| Nghĩ extension là override | Gọi extension theo kiểu khai báo | Member override nếu cần đa hình |
| Giấu thao tác mạng/ghi đĩa sau extension | Khó hiểu side effect | Service/use case/repository |
| Báo “Đã đồng bộ” sau khi lưu local | Hiển thị sai trạng thái | Chờ xác nhận server |
| Chỉ giữ trạng thái trong RAM | Mất khi process bị thu hồi | Lưu bền vững và khôi phục |
| Nuốt **CancellationException** | Coroutine không hủy đúng | Ném lại cancellation |

## 13. Kiểm thử tính năng ngôn ngữ

Ví dụ dưới đây dùng **check** của thư viện chuẩn Kotlin để minh họa kiểm thử hàm thuần túy; trong dự án thực tế có thể tổ chức unit test với framework phù hợp.

### 13.1. Kiểm tra extension và copy

~~~kotlin
data class Form(val code: String, val note: String?)

fun String?.cleanNote(): String? =
    this?.trim()?.takeIf { it.isNotEmpty() }

fun main() {
    val missing: String? = null
    check(missing.cleanNote() == null)
    check("   ".cleanNote() == null)
    check("  Ghi chú  ".cleanNote() == "Ghi chú")

    val original = Form("EQ-01", null)
    val changed = original.copy(note = "Đã kiểm tra")

    check(original.note == null)
    check(changed.note == "Đã kiểm tra")
    check(original != changed)
}
~~~

Đoạn trên kiểm tra phép làm sạch, sao chép và so sánh theo giá trị. Nó **chưa** kiểm tra Room, hệ điều hành hoặc đồng bộ.

### 13.2. Kiểm tra khi thêm nhánh sealed

~~~kotlin
sealed interface ParseCodeResult {
    data class Valid(val code: String) : ParseCodeResult
    object Empty : ParseCodeResult
}

fun parseCode(raw: String?): ParseCodeResult {
    val code = raw?.trim()?.takeIf { it.isNotEmpty() }
    return if (code == null) {
        ParseCodeResult.Empty
    } else {
        ParseCodeResult.Valid(code)
    }
}

fun main() {
    check(parseCode(null) == ParseCodeResult.Empty)
    check(parseCode(" ") == ParseCodeResult.Empty)
    check(parseCode(" EQ-01 ") == ParseCodeResult.Valid("EQ-01"))

    val text = when (val result = parseCode(" EQ-02 ")) {
        ParseCodeResult.Empty -> "Thiếu mã"
        is ParseCodeResult.Valid -> result.code
    }

    check(text == "EQ-02")
}
~~~

**Lưu ý:** hai ví dụ là **hai chương trình độc lập**, mỗi ví dụ có một **main**. Nếu chép cả hai vào cùng tệp/package, chỉ giữ một main hoặc đổi cách tổ chức test.

Khi thêm một trường hợp mới vào **ParseCodeResult**, các biểu thức **when** yêu cầu bao phủ đủ trường hợp sẽ giúp phát hiện những điểm cần cập nhật.

## 14. Bài tập vận dụng: quản lý phiếu kiểm kê

**Tình huống:** Nhân viên kho dùng ứng dụng Android để ghi phiếu kiểm kê ngay cả khi mất mạng. Mỗi phiếu có **mã vị trí** bắt buộc, **số lượng** nguyên không âm, **ghi chú** tùy chọn và **danh sách mã sản phẩm** có thể rỗng. Phiếu được lưu lên máy rồi mới đồng bộ về máy chủ.

Yêu cầu:

1. Tạo **InventoryDraft** bằng data class với kiểu phù hợp cho bốn trường.
2. Viết extension **String?.cleanOptionalText()**, trả null với chuỗi null/toàn khoảng trắng, trả chuỗi đã trim với đầu vào còn lại.
3. Tạo sealed interface **CreateDraftResult** gồm **SavedLocally(localId)**, **InvalidInput(message)** và **StorageFailure(message)**.
4. Viết hàm validation kiểm tra mã vị trí không được rỗng và số lượng không âm. Có thể trả một sealed result dành riêng cho validation hoặc danh sách lỗi rõ ràng.
5. Viết biểu thức **when** bao phủ cả ba nhánh kết quả. Vì sao nhánh lưu thành công không được hiển thị “Đã đồng bộ”?
6. Giải thích hậu quả khi **copy()** một data class chứa **MutableList<String>**, sau đó sửa danh sách trong bản copy. Đề xuất cách biểu diễn an toàn hơn.
7. Đề xuất ít nhất ba kiểm thử ngoài unit test: một cho vòng đời ứng dụng, một cho lưu ngoại tuyến và một cho thử lại đồng bộ.

### Gợi ý tự đối chiếu

<details>
<summary>Chỉ mở khi đã tự làm</summary>

Một mô hình tham khảo:

~~~kotlin
data class InventoryDraft(
    val locationCode: String,
    val quantity: Int,
    val note: String?,
    val productCodes: List<String>
)

fun String?.cleanOptionalText(): String? =
    this?.trim()?.takeIf { it.isNotEmpty() }

sealed interface CreateDraftResult {
    data class SavedLocally(val localId: String) : CreateDraftResult
    data class InvalidInput(val message: String) : CreateDraftResult
    data class StorageFailure(val message: String) : CreateDraftResult
}

fun resultMessage(result: CreateDraftResult): String =
    when (result) {
        is CreateDraftResult.SavedLocally ->
            "Đã lưu trên thiết bị: " + result.localId + " — chờ đồng bộ"
        is CreateDraftResult.InvalidInput ->
            result.message
        is CreateDraftResult.StorageFailure ->
            result.message
    }
~~~

**Kiểm tra:** **locationCode.trim().isNotEmpty()** và **quantity >= 0**. Nếu thêm quy tắc mã sản phẩm hoặc số lượng tối đa, hãy kiểm tra ở tầng nghiệp vụ.

**Copy:** đừng chia sẻ **MutableList** giữa hai phiên bản. Với ví dụ chuỗi đơn giản, dùng **old.copy(productCodes = old.productCodes + "P-02")** để tạo danh sách mới. Nếu phần tử của danh sách là object mutable, cần kiểm soát cả phần tử bên trong.

**Kiểm thử:** kết thúc tiến trình khi đang nhập rồi mở lại; không đủ dung lượng đĩa khi lưu; mất mạng giữa lúc gửi và retry không tạo hai phiếu trên server. Khi chưa có xác nhận từ server, nhãn đúng là **chờ đồng bộ**.

</details>

## 15. Bảng tóm tắt nhanh

| Kỹ thuật | Tình huống dùng | Giới hạn cần nhớ |
|---|---|---|
| **T** | Giá trị không được null theo hợp đồng | Không tự bảo đảm giá trị hợp lệ |
| **T?** | Giá trị có thể vắng mặt hợp lệ | Không dùng null để thay mọi trạng thái lỗi |
| **?. / ?:** | Truy cập an toàn và dự phòng | Cần kiểm tra nghiệp vụ riêng |
| **!!** | Ép giá trị không null | Có thể ném exception |
| **data class** | Bản ghi/value model | **copy nông**; equals dựa trên primary constructor |
| **sealed class/interface** | Kết quả/trạng thái có giới hạn | Dùng when bao phủ trường hợp |
| **enum class** | Tập hằng cùng cấu trúc | Ít phù hợp khi các nhánh có payload khác nhau |
| **extension function** | Thao tác tiện ích cho kiểu có sẵn | Phân giải tĩnh, không override |
| **extension property** | Thuộc tính được tính toán | Không có backing field riêng trên receiver |
| **suspend fun** | API hỗ trợ coroutine | Không tự bảo đảm chạy I/O ngoài main thread |
| **repository** | Truy cập dữ liệu bền vững | Phải có implementation lưu và xử lý lỗi thật |

**Ghi nhớ:** **null safety** xác định sự vắng mặt của một giá trị; **data class** diễn đạt nội dung bản ghi; **sealed** xác định các trường hợp kết quả; **extension** giúp dùng lại phép biến đổi dễ đọc. Khi kết hợp đúng, các luồng Android trở nên rõ ràng và dễ kiểm thử hơn. Tuy nhiên, bảo đảm ở cấp kiểu Kotlin chỉ là nền tảng: ứng dụng vẫn phải quản lý quyền, lưu dữ liệu bền vững, khôi phục vòng đời và xác nhận đồng bộ ở cấp hệ thống.
