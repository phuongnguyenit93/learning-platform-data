# Xử lý lỗi với exception, Result và throws theo ngôn ngữ

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **lỗi dự kiến trong nghiệp vụ**, **sự cố kỹ thuật** và **thao tác bị hủy** để chọn cách biểu diễn phù hợp.
2. Hiểu cách hoạt động của **exception**, **Result** và **throws** trong Kotlin, Swift, Java, cũng như các hướng tương ứng ở Dart, JavaScript/TypeScript và C#.
3. Áp dụng **try/catch**, truyền lỗi lên tầng gọi, chuyển đổi lỗi ở ranh giới repository/use case và trình bày thông báo phù hợp trong giao diện.
4. Xử lý đúng lỗi mạng, quyền truy cập, dữ liệu ngoại tuyến, đồng bộ nền và vòng đời tác vụ trên Android/iOS, đặc biệt tránh nuốt tín hiệu hủy.
5. Thiết kế kiểu kết quả, chính sách retry, logging và kiểm thử sao cho ứng dụng không báo thành công sai hoặc mất dữ liệu.

**Bối cảnh:** Trong phát triển ứng dụng di động, cùng một thao tác “Lưu” có thể thất bại vì dữ liệu nhập sai, cơ sở dữ liệu đầy, người dùng hủy, phiên đăng nhập hết hạn hoặc mạng mất sau khi máy chủ đã xử lý. Android và iOS cung cấp SDK, vòng đời và cơ chế chạy nền khác nhau. Không có một cách xử lý lỗi nào phù hợp mọi trường hợp, dù ứng dụng dùng Kotlin/Swift native hay Flutter, React Native, Kotlin Multiplatform.

## 1. Trước khi chọn cú pháp, hãy phân loại kết quả

Xét một ứng dụng ghi chú cho phép tạo bản nháp ngoại tuyến và đồng bộ với máy chủ.

| Tình huống | Ý nghĩa | Hành vi mong đợi |
| --- | --- | --- |
| Người dùng để trống tiêu đề bắt buộc | **Không hợp lệ theo nghiệp vụ**; thường là nhánh dự kiến | Giữ nội dung, chỉ lỗi trường nhập |
| Người dùng từ chối quyền camera | **Lựa chọn/quyền không được cấp**, có thể là tình huống bình thường | Cho chọn ảnh bằng cách khác hoặc giải thích cách bật quyền |
| Người dùng bấm Hủy | **Thao tác bị hủy có chủ đích** | Dừng công việc phù hợp, không hiện “Lỗi hệ thống” |
| Thiết bị hết dung lượng khi lưu nháp | **Sự cố lưu trữ** | Không báo đã lưu; giữ bản thảo nếu có thể, hướng dẫn khắc phục |
| Mất mạng khi đồng bộ | **Sự cố tạm thời có thể thử lại** | Giữ bản ghi trong hàng đợi, hiển thị “Chờ đồng bộ” |
| API trả về không đủ quyền | **Từ chối bởi hệ thống có thẩm quyền** | Không retry mù quáng, cho hướng liên hệ/đăng nhập lại nếu phù hợp |
| Dữ liệu từ API không đúng hợp đồng | **Lỗi tích hợp hoặc dữ liệu bất thường** | Ghi nhận lỗi có kiểm soát, không im lặng chuyển thành dữ liệu hợp lệ |
| Lỗi lập trình (truy cập sai chỉ số, vi phạm bất biến) | **Lỗi phần mềm** | Để lộ trong phát triển/giám sát, không âm thầm coi là nhánh nghiệp vụ |

Không đồng nhất **“đã có exception”** với **“nên hiển thị popup lỗi”**. Exception là cơ chế ở mức ngôn ngữ/thư viện; cách phản hồi người dùng phải dựa vào **ý nghĩa của lỗi, trạng thái dữ liệu và khả năng khôi phục**.

### 1.1. Ba câu hỏi thiết kế

1. **Lỗi có phải một kết quả được dự kiến và người gọi cần xử lý như nhánh bình thường không?** Ví dụ tiêu đề rỗng, không có quyền, bản ghi xung đột.
2. **Người gọi ở tầng hiện tại có đủ thông tin để khắc phục không?** Nếu không, giữ ngữ cảnh và truyền lên ranh giới thích hợp.
3. **Nếu tác vụ thất bại giữa chừng, dữ liệu nào đã được lưu bền vững?** Cần biết có được phép báo thành công, retry, rollback hoặc yêu cầu người dùng quyết định không.

Cách chọn biểu diễn lỗi phải phục vụ ba câu hỏi này trước khi bàn đến sở thích cú pháp.

## 2. Exception, Result và throws là gì?

### 2.1. Exception: chuyển quyền xử lý ra khỏi luồng bình thường

**Exception** là giá trị/sự kiện được ném ra khỏi điểm xảy ra lỗi, làm luồng thực thi chuyển đến nơi xử lý thích hợp (nếu có). Nó hữu ích khi tầng hiện tại không thể tiếp tục hoặc thư viện đã quy định phương thức thất bại bằng exception.

Ví dụ dạng tổng quát:

~~~text
try:
    đọc cơ sở dữ liệu
    chuyển dữ liệu sang mô hình ứng dụng
catch lỗi-lưu-trữ:
    ghi nhận và hiển thị cách khắc phục
~~~

Ưu điểm:

- Không phải kiểm tra kết quả lỗi ở từng dòng trong cùng một luồng.
- Có thể giữ thông tin nguồn gốc, nguyên nhân (cause) và stack trace để chẩn đoán.
- Tương thích với nhiều API hệ thống, thư viện, I/O và hoạt động bất đồng bộ.

Nhược điểm:

- Nếu hợp đồng không rõ, người gọi khó biết phương thức có thể phát sinh những loại lỗi nào.
- **catch quá rộng** có thể che lỗi lập trình, bỏ qua thao tác hủy hoặc làm mất thông tin nguyên nhân.
- Exception đi xuyên qua nhiều tầng dễ trở thành thông báo thô không phù hợp với người dùng.

### 2.2. Result: thành công hoặc thất bại là dữ liệu có cấu trúc

**Result** là cách trả về một giá trị biểu thị **hoặc thành công, hoặc thất bại**, để người gọi chủ động phân nhánh, ánh xạ hoặc kết hợp. Tùy ngôn ngữ, Result là kiểu chuẩn, kiểu thư viện hoặc kiểu do nhóm tự thiết kế.

Một hình thức khái niệm:

~~~text
Result<Success, Failure>
    = Success(value)
    | Failure(reason)
~~~

Ưu điểm:

- Người đọc chữ ký có thể thấy tác vụ có nhánh thất bại.
- Với các kiểu lỗi được định nghĩa tường minh, compiler có thể hỗ trợ kiểm tra phân nhánh.
- Phù hợp cho **kết quả nghiệp vụ dự kiến** hoặc API muốn tránh ném lỗi ở mỗi bước.

Giới hạn:

- Nếu mọi lời gọi đều trả Result nhưng tầng nào cũng chỉ chuyển tiếp, mã có thể rườm rà.
- Result **không tự tạo tính an toàn**: một nhánh thất bại có thể vẫn bị bỏ qua, và lỗi dữ liệu vẫn có thể bị ánh xạ sai.
- Ngữ nghĩa của kiểu tên Result **khác nhau giữa ngôn ngữ và thư viện**.

### 2.3. throws: từ khóa hoặc khai báo có nghĩa tùy ngôn ngữ

Không nên dịch máy móc **throws** thành cùng một cơ chế trên mọi nền tảng.

| Ngôn ngữ | Cách phát sinh lỗi | Cách khai báo hàm có thể lỗi | Result |
| --- | --- | --- | --- |
| **Kotlin** | **throw**, **try/catch** | Không bắt buộc khai báo checked exceptions; **@Throws** dùng chủ yếu cho khả năng tương tác với Java/Objective-C/Swift trong ngữ cảnh phù hợp | **kotlin.Result<T>** chứa thành công hoặc Throwable |
| **Swift** | **throw**, **try**, **do/catch** | Hàm có thể ném lỗi thường khai báo **throws**, hàm bất đồng bộ dùng **async throws** | **Result<Success, Failure>**, với Failure tuân theo Error |
| **Java** | **throw**, **try/catch** | **throws** khai báo checked exceptions trong hợp đồng; unchecked exceptions không bắt buộc khai báo | Không có kiểu Result hai nhánh dùng chung như một tính năng ngôn ngữ truyền thống |
| **Dart** | **throw**, **try/on/catch**, **rethrow** | Không có cú pháp khai báo throws trong chữ ký hàm theo kiểu Swift/Java | Thường tạo sealed class hoặc dùng thư viện |
| **JavaScript/TypeScript** | **throw**, **try/catch**; Promise bị reject | Không có từ khóa khai báo throws trong chữ ký TS/JS | Thường dùng discriminated union hoặc thư viện |
| **C#** | **throw**, **try/catch** | Không bắt buộc khai báo checked exceptions; **Task** bất đồng bộ có thể kết thúc lỗi | Thường dùng kiểu kết quả tùy thiết kế/thư viện |

**Nhớ:** Java **throws IOException** và Swift **throws** đều xuất hiện trong chữ ký, nhưng không hoàn toàn tương đương: Java có phân loại checked/unchecked; Swift mô tả khả năng ném lỗi trong hệ thống xử lý Error và yêu cầu dùng **try** ở điểm gọi. Kotlin không có checked exceptions dù vẫn ném/catch exception.

## 3. Chọn công cụ theo ý nghĩa của lỗi

| Trường hợp | Ưu tiên ban đầu | Vì sao |
| --- | --- | --- |
| Kiểm tra dữ liệu nhập; lỗi là một nhánh UX thường gặp | **Result có loại lỗi rõ** hoặc sealed outcome | Caller có thể hiển thị đúng trường và hướng sửa |
| Không tìm thấy đối tượng, nếu đó là kết quả bình thường | **Optional/null hoặc Result tùy ý nghĩa** | “Không có dữ liệu” đôi khi không phải lỗi |
| Lưu/đọc tệp, database hoặc gọi SDK có thể ném exception | **try/catch tại ranh giới hiểu lỗi**; có thể chuyển thành Result | Giữ nguyên nhân, ánh xạ lỗi cho tầng trên |
| Tác vụ nhiều bước cần caller lựa chọn cách phục hồi | **Kiểu kết quả tường minh** | Phân biệt retry, xác thực lại, xung đột, từ chối |
| Lỗi lập trình không thể phục hồi có ý nghĩa | **Không nuốt lỗi bằng fallback thành công** | Cần lộ lỗi để sửa và theo dõi |
| Người dùng hoặc hệ điều hành hủy tác vụ | **Giữ ngữ nghĩa cancellation riêng** | Không biến tín hiệu điều khiển thành lỗi mạng ngẫu nhiên |
| Tác vụ nền có thể lặp lại | **Kết quả retry/failure rõ tại scheduler boundary** | Hệ thống lập lịch cần biết nên thử lại hay kết thúc |

Không có quy định “exception luôn dành cho lỗi nghiêm trọng” hoặc “Result luôn dành cho lỗi nhỏ”. Một lỗi nghiệp vụ có thể được thư viện biểu diễn bằng exception và được chuyển ở tầng biên; một lỗi lưu trữ nghiêm trọng có thể được trả dưới dạng Result để màn hình hỗ trợ khắc phục. Quan trọng là **hợp đồng ổn định và không mất thông tin cần thiết**.

## 4. Kotlin trên Android và Kotlin Multiplatform

### 4.1. Exception, throw và try/catch

Kotlin không bắt buộc người viết hàm khai báo checked exceptions. Một hàm có thể ném IOException, IllegalArgumentException hoặc lỗi SDK mà chữ ký không liệt kê. Khi gọi Java API từ Kotlin, quy tắc checked exceptions của Java **không** biến thành yêu cầu compiler Kotlin phải catch.

Ví dụ thuần Kotlin:

~~~kotlin
fun parsePositiveQuantity(raw: String): Int {
    val quantity = raw.toIntOrNull()
        ?: throw IllegalArgumentException("Số lượng không hợp lệ")

    require(quantity > 0) { "Số lượng phải lớn hơn 0" }
    return quantity
}

fun showResult(raw: String): String =
    try {
        "Số lượng: " + parsePositiveQuantity(raw)
    } catch (e: IllegalArgumentException) {
        "Kiểm tra lại số lượng"
    }
~~~

**require** là kiểm tra tiền điều kiện và có thể ném IllegalArgumentException; **check** dùng cho bất biến/trạng thái và có thể ném IllegalStateException. Đây là công cụ hữu ích cho hợp đồng lập trình. Với biểu mẫu người dùng thường xuyên nhập sai, trả về kiểu lỗi dữ liệu có cấu trúc giúp UI xử lý thuận tiện hơn.

### 4.2. Result<T> tiêu chuẩn của Kotlin

**kotlin.Result<T>** đại diện cho thành công **T** hoặc thất bại chứa **Throwable**. Nó **không** có tham số kiểu lỗi riêng như Result của Swift.

~~~kotlin
fun parseQuantity(raw: String): Result<Int> {
    val number = raw.toIntOrNull()
        ?: return Result.failure(
            IllegalArgumentException("Không phải số nguyên")
        )

    if (number <= 0) {
        return Result.failure(
            IllegalArgumentException("Phải lớn hơn 0")
        )
    }

    return Result.success(number)
}

fun displayQuantity(raw: String): String =
    parseQuantity(raw).fold(
        onSuccess = { count -> "Đã chọn $count sản phẩm" },
        onFailure = { error -> "Số lượng không hợp lệ" }
    )
~~~

Các thao tác thường gặp:

| Kotlin Result API | Tác dụng | Lưu ý |
| --- | --- | --- |
| **Result.success(value)** | Tạo kết quả thành công | Không đồng nghĩa dữ liệu đã đồng bộ hoặc ghi bền vững |
| **Result.failure(error)** | Tạo kết quả thất bại từ Throwable | Không phân loại lỗi kiểu tĩnh theo mọi nhánh |
| **getOrNull()** | Lấy giá trị nếu thành công | Không phân biệt thất bại với dữ liệu null ở một số thiết kế |
| **exceptionOrNull()** | Xem Throwable nếu thất bại | Phù hợp cho chẩn đoán có kiểm soát |
| **getOrElse { ... }** | Xác định fallback | Tránh fallback che dữ liệu chưa được lưu |
| **getOrThrow()** | Đọc thành công hoặc ném lại lỗi | Người gọi chuyển sang luồng exception |
| **fold(onSuccess, onFailure)** | Xử lý đủ hai nhánh | Tốt ở tầng ánh xạ thành UI state |

Nếu cần **tập lỗi nghiệp vụ đóng** như MissingTitle, QuotaExceeded, PermissionDenied, dùng **sealed class/interface** thường rõ hơn việc nhét tất cả vào Throwable rồi so sánh thông điệp.

### 4.3. Sealed outcome cho thao tác người dùng

Ví dụ một ca lưu ghi chú cục bộ; repository chỉ trả thành công khi ghi bền vững hoàn tất:

~~~kotlin
import kotlinx.coroutines.CancellationException

class LocalWriteException(
    message: String,
    cause: Throwable? = null
) : Exception(message, cause)

interface NoteRepository {
    // Implementation chịu trách nhiệm transaction local.
    suspend fun saveLocally(text: String): String
}

sealed interface SaveNoteOutcome {
    data class SavedLocally(val id: String) : SaveNoteOutcome
    data object EmptyContent : SaveNoteOutcome
    data object StorageUnavailable : SaveNoteOutcome
}

class SaveNoteUseCase(
    private val repository: NoteRepository
) {
    suspend fun execute(raw: String): SaveNoteOutcome {
        val text = raw.trim()
        if (text.isEmpty()) return SaveNoteOutcome.EmptyContent

        return try {
            val id = repository.saveLocally(text)
            SaveNoteOutcome.SavedLocally(id)
        } catch (e: CancellationException) {
            throw e // Duy trì tính hợp tác của coroutine cancellation.
        } catch (e: LocalWriteException) {
            SaveNoteOutcome.StorageUnavailable
        }
    }
}
~~~

Đây là **ví dụ kiến trúc**, cần implementation repository thực tế. Adapter lưu trữ phải chuyển các lỗi SDK thích hợp thành LocalWriteException; không nên bắt mọi Throwable rồi báo “hết bộ nhớ”. Lỗi lập trình, lỗi khác chưa được phân loại có thể tiếp tục lan truyền đến nơi xử lý phù hợp.

Điểm quan trọng:

- **EmptyContent** là nhánh hợp lệ về luồng tương tác, không cần log như crash.
- **StorageUnavailable** là kết quả thất bại có thể giải thích với người dùng; không được báo “Đã lưu”.
- **SavedLocally** chỉ xác nhận local commit, chưa xác nhận server đã đồng bộ.
- **CancellationException** phải được ném tiếp để coroutine dừng đúng; không biến thành “mạng lỗi” hoặc kết quả thành công.

### 4.4. Cẩn thận với runCatching trong coroutine

**runCatching** bắt các Throwable được ném trong khối:

~~~kotlin
val result: Result<String> = runCatching {
    repository.saveLocally("Ghi chú mới")
}
~~~

Tuy ngắn, nếu thao tác chạy trong coroutine, **CancellationException cũng có thể bị bắt và đóng gói vào Result.failure**. Nếu code sau đó coi failure là “thử lại lỗi mạng”, tác vụ đã hủy có thể bị xử lý sai.

Một phương án khi cần dùng Result:

~~~kotlin
suspend fun saveAsResult(
    repository: NoteRepository,
    text: String
): Result<String> =
    try {
        Result.success(repository.saveLocally(text))
    } catch (e: CancellationException) {
        throw e
    } catch (e: LocalWriteException) {
        Result.failure(e)
    }
~~~

Có thể dùng **runCatching** với tác vụ đồng bộ thuần túy khi đã chắc các loại exception hợp lệ; không dùng nó như cơ chế “bắt sạch mọi lỗi” cho tất cả coroutine.

### 4.5. Kotlin @Throws là gì?

Kotlin dùng **throw** để ném exception và **@Throws** để bổ sung thông tin về exception cho các mục tiêu tương tác thích hợp, nhất là Java và phần bridge sang Objective-C/Swift của Kotlin/Native:

~~~kotlin
@Throws(java.io.IOException::class)
fun readConfiguration(): String {
    throw java.io.IOException("Không đọc được cấu hình")
}
~~~

Ví dụ dùng lớp Java IOException cho mục tiêu Kotlin/JVM. Với mã **common KMP**, không nên bê nguyên API JVM vào source set chung; cách export lỗi sang Swift cần kiểm tra theo Kotlin/Native, kiểu lỗi và phiên bản công cụ cụ thể. **@Throws không làm Kotlin có checked exceptions**.

## 5. Swift trên iOS: Error, throws, try và Result

### 5.1. Swift yêu cầu thể hiện khả năng ném lỗi ở chữ ký

Trong Swift, kiểu lỗi thông thường tuân theo protocol **Error**. Một hàm dùng cơ chế lỗi khai báo **throws**; người gọi dùng **try**, hoặc **try await** nếu hàm bất đồng bộ.

~~~swift
import Foundation

enum ValidationError: Error {
    case emptyTitle
    case tooLong
}

func validateTitle(_ raw: String) throws -> String {
    let title = raw.trimmingCharacters(in: .whitespacesAndNewlines)

    guard !title.isEmpty else {
        throw ValidationError.emptyTitle
    }

    guard title.count <= 120 else {
        throw ValidationError.tooLong
    }

    return title
}

func describeInput(_ raw: String) -> String {
    do {
        let title = try validateTitle(raw)
        return "Hợp lệ: \(title)"
    } catch ValidationError.emptyTitle {
        return "Hãy nhập tiêu đề."
    } catch ValidationError.tooLong {
        return "Tiêu đề tối đa 120 ký tự."
    } catch {
        return "Không xử lý được dữ liệu."
    }
}
~~~

**throws** là một phần của hợp đồng gọi hàm, nhưng một hàm throws thông thường không bắt buộc liệt kê tất cả giá trị lỗi có thể ném trong chữ ký. Ở các phiên bản Swift hỗ trợ **typed throws**, nhóm có thể giới hạn loại Error tĩnh nếu phù hợp; phải kiểm tra khả năng tương thích với SDK/toolchain của dự án. Đừng giả định typed throws thay thế mọi nhu cầu xử lý ở API bất đồng bộ hoặc bridge.

### 5.2. try, try? và try! không giống nhau

| Cú pháp | Ý nghĩa | Dùng khi nào |
| --- | --- | --- |
| **try expression** | Cho phép lỗi tiếp tục truyền lên nếu chưa bắt | Khi hàm gọi cũng throws hoặc đang ở do/catch |
| **try? expression** | Chuyển lỗi thành nil của Optional | Khi lỗi nào cũng có thể coi là “không có giá trị” |
| **try! expression** | Giả định không phát sinh lỗi; nếu sai sẽ gây lỗi runtime | Chỉ khi bất biến thực sự được bảo đảm; rất hạn chế trong production |
| **do { try ... } catch { ... }** | Phân nhánh xử lý lỗi | Khi caller đủ thông tin xử lý hoặc ánh xạ |
| **try await** | Chờ một async throws function | Trong xử lý bất đồng bộ của Swift concurrency |

Ví dụ **không nên** dùng try? để lưu dữ liệu quan trọng nếu kết quả nil làm mất nguyên nhân:

~~~swift
// Không nên: lỗi lưu bị mất thông tin.
let noteID = try? await store.saveLocal(note)

// Tốt hơn nếu UI phải phân biệt lỗi:
do {
    let noteID = try await store.saveLocal(note)
    showSavedLocally(noteID)
} catch is CancellationError {
    // Hủy theo ngữ cảnh; không tự động hiện lỗi máy chủ.
} catch {
    showSaveFailure(error)
}
~~~

Các lời gọi **store**, **showSavedLocally** và **showSaveFailure** là ký hiệu minh họa, chưa phải một chương trình Swift độc lập. Lưu ý: hủy task trong Swift là **hợp tác**; code có thể cần kiểm tra trạng thái hủy và các API có thể ném CancellationError. Không được giả định mọi lời gọi sẽ tự động dừng ngay khi hủy.

### 5.3. Result<Success, Failure> của Swift

Swift có kiểu **Result<Success, Failure>**, trong đó Failure là kiểu tuân theo Error. Ví dụ trả lỗi xác thực có thể dự đoán:

~~~swift
import Foundation

enum TitleError: Error {
    case empty
    case tooLong
}

func checkTitle(_ raw: String) -> Result<String, TitleError> {
    let title = raw.trimmingCharacters(in: .whitespacesAndNewlines)

    guard !title.isEmpty else {
        return .failure(.empty)
    }
    guard title.count <= 120 else {
        return .failure(.tooLong)
    }
    return .success(title)
}

func message(for input: String) -> String {
    switch checkTitle(input) {
    case .success(let title):
        return "Tiếp tục với \(title)"
    case .failure(.empty):
        return "Tiêu đề đang trống"
    case .failure(.tooLong):
        return "Tiêu đề quá dài"
    }
}
~~~

So với Kotlin:

- Swift có thể biểu diễn kiểu lỗi cụ thể **TitleError** trong Result.
- Kotlin Result tiêu chuẩn chỉ nhận **Throwable** cho nhánh lỗi; nếu cần kiểm tra exhaustiveness theo nhóm lỗi nghiệp vụ, dùng sealed outcome hoặc kiểu tương đương.
- Swift và Kotlin đều có thể đổi lỗi sang UI state, nhưng **không nên sao chép nguyên cấu trúc xử lý** mà bỏ qua quy ước async/cancellation của từng runtime.

### 5.4. Dùng throws hay Result trong Swift?

**Ưu tiên async throws** khi API hệ thống/thư viện đã dùng cơ chế này, caller thường muốn truyền lỗi lên và dòng thao tác tuần tự cần dễ đọc.

**Ưu tiên Result** khi thành công/thất bại cần lưu, chuyển qua callback hoặc phối hợp như **một giá trị**, hoặc khi loại lỗi cần được phơi bày rõ trong API.

**Ưu tiên enum kết quả nghiệp vụ riêng** khi có nhiều kết quả bình thường khác nhau, ví dụ SavedLocally, RequiresSignIn, ConflictNeedsReview. Không phải mọi trường hợp đều phù hợp mô hình “thành công hoặc một exception”.

## 6. Java: checked và unchecked exceptions

Java phân biệt:

- **Checked exception:** thường phải được xử lý hoặc khai báo **throws** trong chữ ký, chẳng hạn IOException.
- **Unchecked exception:** lớp con của RuntimeException và Error; không buộc khai báo/catch như checked exception.

Ví dụ:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.Path;

public class ConfigurationReader {
    public String read(Path path) throws IOException {
        return Files.readString(path);
    }

    public String readOrExplain(Path path) {
        try {
            return read(path);
        } catch (IOException ex) {
            return "Không đọc được cấu hình";
        }
    }
}
~~~

**throw** là lệnh ném **một instance exception**; **throws** trong chữ ký khai báo **kiểu lỗi** phương thức có thể ném. Đây là khác biệt cú pháp thường gặp ở người mới học.

Khi Android SDK hoặc thư viện Java được gọi từ Kotlin, Kotlin **không ép xử lý checked exception ở compile time**. Nhóm phải tự đọc hợp đồng API và viết test cho các lỗi I/O cần khắc phục.

Trong các API bất đồng bộ Java, lỗi có thể xuất hiện qua callback hoặc qua CompletionStage/CompletableFuture; cơ chế gói exception cần được xử lý ở biên thích hợp. Không xem **Optional** là kiểu Result lỗi chung vì Optional không lưu nguyên nhân thất bại.

## 7. Dart/Flutter: exception và các kiểu kết quả tự định nghĩa

Dart có **throw**, **try**, **on/catch** và **rethrow**. Hàm async trả về Future; nếu ném lỗi, Future có thể hoàn tất với lỗi. Dart không dùng từ khóa khai báo throws trong chữ ký như Swift.

~~~dart
import 'dart:async';

Future<String> loadProfile(ProfileApi api) async {
  try {
    return await api.fetchName();
  } on TimeoutException {
    throw ProfileUnavailable('Kết nối quá thời gian');
  }
}

// Các kiểu này là hợp đồng ứng dụng minh họa.
abstract interface class ProfileApi {
  Future<String> fetchName();
}

class ProfileUnavailable implements Exception {
  final String message;
  ProfileUnavailable(this.message);
}
~~~

Khi chỉ cần xử lý một vài nhánh lỗi dự kiến trong UI Flutter, có thể dùng **sealed class** (Dart 3+) thay vì biến mọi tình huống thành exception:

~~~dart
sealed class SaveOutcome {}

final class SavedLocally extends SaveOutcome {
  final String id;
  SavedLocally(this.id);
}

final class InvalidTitle extends SaveOutcome {}

final class StorageFailed extends SaveOutcome {}

Future<SaveOutcome> saveDraft(
  String title,
  DraftStore store,
) async {
  if (title.trim().isEmpty) return InvalidTitle();

  try {
    final id = await store.saveLocal(title.trim());
    return SavedLocally(id);
  } on LocalStorageException {
    return StorageFailed();
  }
}

abstract interface class DraftStore {
  Future<String> saveLocal(String title);
}

class LocalStorageException implements Exception {}
~~~

Flutter gọi thư viện lưu trữ/plugin nền tảng thường phải chuyển lỗi từ SDK sang kiểu lỗi ứng dụng tại lớp adapter. **Đừng mặc định mọi plugin ném cùng loại exception**; kiểm tra API của plugin cụ thể và cách lỗi từ native bridge được biểu diễn.

Trong Dart, **catch (error, stackTrace)** có thể giữ ngữ cảnh để chẩn đoán; **rethrow** truyền tiếp lỗi đang được bắt. Không nên bắt mọi lỗi rồi trả một đối tượng thành công rỗng.

## 8. JavaScript/TypeScript và React Native

JavaScript dùng **throw** và **try/catch**; Promise có thể bị **reject**. TypeScript có hệ thống kiểu giúp mô tả kết quả, nhưng không có cơ chế checked exceptions trong chữ ký như Java.

Ví dụ TypeScript biểu diễn các nhánh nghiệp vụ bằng discriminated union:

~~~typescript
type CreateNoteResult =
  | { ok: true; id: string; synced: false }
  | { ok: false; reason: "empty" | "storage_unavailable" };

interface LocalNoteStore {
  save(text: string): Promise<string>;
}

async function createNote(
  raw: string,
  store: LocalNoteStore
): Promise<CreateNoteResult> {
  const text = raw.trim();

  if (!text) {
    return { ok: false, reason: "empty" };
  }

  try {
    const id = await store.save(text);
    return { ok: true, id, synced: false };
  } catch {
    return { ok: false, reason: "storage_unavailable" };
  }
}
~~~

Đoạn ví dụ **chỉ hợp lý nếu LocalNoteStore.save có hợp đồng ném lỗi lưu trữ mà ứng dụng đã biết**. Trong production không nên dùng catch trống cho mọi lỗi lập trình; cần thu hẹp loại lỗi, ghi nhận ngữ cảnh được phép và truyền tiếp lỗi ngoài dự kiến.

Khi gọi **fetch** trên React Native hoặc môi trường JavaScript tương thích:

- Lỗi mạng có thể làm Promise reject.
- **HTTP 400, 401, 403, 409, 500 không tự động đồng nghĩa Promise fetch bị reject**; cần kiểm tra **response.ok/status** và ánh xạ theo hợp đồng backend.
- JSON sai định dạng có thể phát sinh lỗi trong bước parse dù HTTP thành công.
- React Native còn có lỗi native bridge, permission và vòng đời ứng dụng cần được kiểm thử trên từng hệ điều hành.

Ví dụ ranh giới HTTP:

~~~typescript
type LoadResult<T> =
  | { ok: true; data: T }
  | { ok: false; reason: "auth" | "not_found" | "server" | "network" };

async function loadTask(url: string): Promise<LoadResult<unknown>> {
  try {
    const response = await fetch(url);

    if (response.status === 401) {
      return { ok: false, reason: "auth" };
    }
    if (response.status === 404) {
      return { ok: false, reason: "not_found" };
    }
    if (!response.ok) {
      return { ok: false, reason: "server" };
    }

    return { ok: true, data: await response.json() };
  } catch {
    return { ok: false, reason: "network" };
  }
}
~~~

**Giới hạn minh họa:** Mẫu trên gộp lỗi parse JSON vào “network”, nên **chưa đủ chính xác cho production**. Phiên bản thực tế cần tách lỗi mạng và lỗi decode, xử lý tín hiệu hủy AbortError, 403/409/429 và kiểm chứng cấu trúc payload. Điều này cho thấy **catch quá rộng làm mất thông tin**, dù kiểu trả về nhìn có vẻ rõ ràng.

## 9. C# và .NET MAUI

C# dùng **throw**, **try/catch/finally**. Không có checked exceptions bắt buộc như Java. Trong async/await, một Task có thể kết thúc lỗi; người gọi xử lý khi await. **CancellationToken** cho phép yêu cầu hủy theo hợp đồng của API và **OperationCanceledException** thường mang ngữ nghĩa hủy.

Ví dụ:

~~~csharp
using System;
using System.Net.Http;
using System.Threading;
using System.Threading.Tasks;

public sealed class TaskClient
{
    private readonly HttpClient http;

    public TaskClient(HttpClient http) => this.http = http;

    public async Task<string> LoadAsync(
        string url,
        CancellationToken cancellationToken)
    {
        try
        {
            return await http.GetStringAsync(url, cancellationToken);
        }
        catch (OperationCanceledException)
            when (cancellationToken.IsCancellationRequested)
        {
            throw; // Caller đã chủ động hủy: giữ nguyên ngữ nghĩa.
        }
        catch (HttpRequestException)
        {
            throw new InvalidOperationException(
                "Không tải được dữ liệu từ máy chủ."
            );
        }
    }
}
~~~

Đoạn này chỉ minh họa phân biệt cancellation với HTTP failure. Trong ứng dụng thực tế, nếu bọc exception mới cần cân nhắc giữ **inner exception** để chẩn đoán, ví dụ constructor nhận cause; đồng thời tránh hiển thị nguyên thông tin kỹ thuật cho người dùng.

Có thể thiết kế **Result<T, E>** riêng trong C# hoặc dùng thư viện; đó là lựa chọn kiến trúc, **không phải kiểu lỗi chung bắt buộc do ngôn ngữ cung cấp**.

## 10. Nguyên tắc chung giữa các ngôn ngữ: ánh xạ lỗi tại ranh giới

Trong kiến trúc có UI, use case, repository và data source, không nên để UI phải hiểu trực tiếp mọi thông điệp từ SQLite, URLSession, OkHttp, plugin Flutter hoặc bridge React Native.

~~~mermaid
flowchart TD
    UI["UI / ViewModel<br/>thông báo và hành động khôi phục"]
    UC["Use case<br/>kết quả nghiệp vụ"]
    R["Repository<br/>hợp đồng dữ liệu và trạng thái"]
    S["Data source / SDK<br/>lỗi HTTP, DB, quyền, I/O"]
    S -->|"exception / mã lỗi / SDK result"| R
    R -->|"lỗi dữ liệu đã chuẩn hóa"| UC
    UC -->|"Success / Validation / Conflict / Retry..."| UI
    UI -->|"thao tác người dùng"| UC
    UC --> R
    R --> S
~~~

Ví dụ quy tắc ánh xạ:

| Lỗi ở tầng thấp | Ý nghĩa sau khi ánh xạ | Cách tầng trình bày sử dụng |
| --- | --- | --- |
| Không có kết nối/timeout đồng bộ | **SyncPending / RetryableNetwork** | Giữ dữ liệu local, cho thử lại khi phù hợp |
| Lỗi transaction local | **LocalSaveFailed** | Không báo đã lưu; giữ nội dung form |
| HTTP 401 hoặc trạng thái phiên không hợp lệ | **AuthenticationRequired** sau khi xử lý phiên theo policy | Chuyển người dùng sang luồng xác thực phù hợp |
| HTTP 403 | **PermissionDenied** | Giải thích quyền truy cập bị hạn chế; không thử lại vô hạn |
| HTTP 409 hoặc revision mismatch | **Conflict** | Cho xem hoặc xử lý xung đột |
| Dữ liệu nhập sai | **ValidationFailed(field, reason)** | Gắn lỗi với trường phù hợp |
| Người dùng hủy picker/dialog | **Cancelled / NoSelection** | Quay lại màn hình trước, không báo sự cố |
| Dữ liệu server không theo schema | **UnexpectedResponse / IntegrationFailure** | Trạng thái lỗi an toàn, ghi nhận để khắc phục |
| SDK không cấp quyền camera | **FeatureUnavailableUntilPermission** | Giải thích và cho giải pháp thay thế nếu có |

**Không chuyển mọi exception thành chuỗi tiếng Việt ngay trong data source.** Data source nên phát lỗi có ý nghĩa kỹ thuật; use case/repository chuẩn hóa theo ngữ cảnh, UI dùng thông điệp phù hợp ngôn ngữ và khả năng tiếp cận. Cần giữ mã lỗi/nguyên nhân cho logging an toàn.

### 10.1. Lỗi trong nhiều bước: kết quả từng phần

Một thao tác “Lưu và đồng bộ” có **hai mốc độc lập**:

1. **Commit local thành công:** dữ liệu đã lưu bền vững trên thiết bị.
2. **Server xác nhận:** dữ liệu đã được backend xử lý và client đối chiếu kết quả.

Không gộp hai mốc thành một boolean thành công:

~~~text
Sai:
save() -> true
UI: "Đã đồng bộ"   // dù thực tế chỉ mới lưu local.

Tốt hơn:
LocalSaveResult:
  - SavedLocally(noteId)
  - InvalidInput(reason)
  - StorageFailed

SyncState:
  - PENDING
  - SYNCING
  - SYNCED
  - CONFLICT
  - FAILED_REQUIRES_ACTION
~~~

Nếu mạng lỗi sau local commit, **không ném lỗi lên UI theo cách khiến người dùng tưởng lần lưu cục bộ thất bại**. Repository cần trả kết quả cụ thể, đồng thời lưu công việc chờ đồng bộ.

## 11. Xử lý lỗi trong vòng đời Android/iOS và tác vụ nền

### 11.1. Android: coroutine cancellation và lifecycle

Khi màn hình bị hủy, coroutine thuộc phạm vi vòng đời tương ứng có thể bị hủy. **CancellationException** không phải một lỗi mạng cần retry. Một catch tất cả Exception rồi cập nhật UI state sau khi màn hình đã biến mất có thể gây hành vi sai.

Cách triển khai nên:

- Dùng scope phù hợp cho tác vụ gắn với UI, hủy hoặc ngừng quan sát theo vòng đời.
- Tác vụ phải tồn tại sau khi rời màn hình cần phạm vi quản lý riêng, dữ liệu bền vững và khả năng phục hồi.
- **Ném lại CancellationException** trong catch phục vụ retry hoặc ánh xạ lỗi.
- Không dùng **GlobalScope** để né vòng đời như cách sửa lỗi.
- Không khẳng định **WorkManager** là bộ hẹn giờ chính xác; quyết định success/retry/failure dựa vào loại lỗi và điều kiện chạy.

**Lưu ý tên Result:** **androidx.work.ListenableWorker.Result** hoặc **ListenableWorker.Result** dùng để trả kết quả công việc nền (success, retry, failure) **khác hẳn kotlin.Result<T>** dùng để lưu giá trị thành công/thất bại. Đừng nhầm hai kiểu chỉ vì trùng tên.

### 11.2. iOS: Task cancellation và vòng đời app/scene

Trong Swift concurrency, việc hủy Task thường là **tín hiệu hợp tác**. Caller có thể gọi Task.cancel(); đoạn công việc cần kiểm tra cancellation hoặc dùng API có nhận biết hủy. Một số API ném **CancellationError** khi gặp hủy, nhưng không nên giả định mọi async function sẽ tự ném.

Khi thiết kế **async throws**:

- Phân biệt hủy do người dùng đóng màn hình với lỗi server thực sự.
- Giữ bản nháp bền vững nếu tính năng yêu cầu dữ liệu tồn tại qua đóng/mở ứng dụng.
- Không xem **BackgroundTasks** như cam kết chạy đúng chu kỳ; hệ điều hành quyết định thời điểm và điều kiện.
- Sử dụng Keychain cho thông tin nhạy cảm theo chính sách phù hợp; không đưa token hoặc dữ liệu riêng tư vào thông báo lỗi.

### 11.3. Cross-platform không xóa được lỗi đặc thù hệ điều hành

Flutter/React Native/KMP/.NET MAUI có thể chuẩn hóa kiểu lỗi dùng chung nhưng **nguồn lỗi** vẫn đến từ hệ điều hành:

- Hủy thao tác camera hoặc người dùng thu hồi quyền.
- Quyền truy cập URI/file ảnh không còn hợp lệ.
- Dữ liệu cache không phù hợp khi người dùng đổi tài khoản.
- Scheduler không được chạy vì pin, điều kiện hệ thống hoặc giới hạn nền.
- Tiến trình bị hệ điều hành kết thúc khi thao tác bất đồng bộ chưa hoàn tất.

Vì vậy, hợp đồng chung nên có các trạng thái ý nghĩa nghiệp vụ và **adapter riêng cho phần platform-specific**, với bộ kiểm thử tương đương trên Android và iOS.

## 12. Retry, fallback, logging và bảo mật

### 12.1. Retry phải dựa trên nguyên nhân và tính an toàn khi gửi lại

| Nhóm lỗi | Có thể retry? | Điều kiện quan trọng |
| --- | --- | --- |
| Mất mạng tạm thời/timeout | Thường có | Giới hạn lần thử, backoff, kiểm tra tính trùng lặp |
| Server 5xx tạm thời | Có thể | Theo hợp đồng API, tránh dồn tải, quan sát thời gian |
| HTTP 429 | Theo chính sách server | Tôn trọng hướng dẫn giới hạn tốc độ như Retry-After nếu có |
| Sai dữ liệu 400/validation | Không tự retry cùng dữ liệu | Người dùng hoặc ứng dụng cần sửa đầu vào |
| Không đủ quyền 403 | Không tự retry mù | Cần thay đổi quyền hoặc xử lý theo luồng chính thức |
| Hết phiên 401 | Có thể thực hiện refresh/re-auth theo policy | Tránh vòng lặp refresh vô hạn và nhầm phiên người dùng |
| Conflict 409 | Cần đối chiếu dữ liệu | Không tự ghi đè nếu chưa có quy tắc hòa giải |
| Storage full/transaction failed | Không retry nền liên tục | Cần giải phóng dung lượng hoặc giải quyết nguyên nhân |
| Cancellation | Không xem như lỗi retry | Để luồng hủy dừng công việc phù hợp |

**Điểm khó của thao tác ghi:** Nếu gửi yêu cầu tạo bản ghi mà client mất phản hồi, backend **có thể đã ghi thành công**. Retry với một ID mới có thể tạo dữ liệu trùng. Cần **idempotency key ổn định** và backend hỗ trợ deduplication phù hợp, hoặc một cơ chế tương đương được thiết kế rõ.

### 12.2. Fallback phải trung thực

Ví dụ, khi không gọi được API tỷ giá, không nên tự động dùng giá trị cũ mà không hiển thị thời điểm cập nhật nếu ứng dụng dùng nó cho quyết định nhạy cảm. Với danh sách công việc, cache có thể hữu ích khi offline nếu trạng thái **“Dữ liệu cập nhật lần cuối...”** và quyền truy cập đã được xử lý đúng.

**Fallback không có nghĩa là biến mọi thất bại thành thành công.** Một giá trị mặc định có thể phù hợp cho tùy chọn giao diện; không phù hợp cho lệnh chuyển tiền hoặc lưu dữ liệu quan trọng.

### 12.3. Logging/telemetry không làm rò dữ liệu

Nên ghi **loại lỗi**, **mã hoạt động**, **mốc thời gian**, **nền tảng**, **phiên bản ứng dụng**, **mã correlation/request đã được thiết kế cho quan sát** và thông tin cần thiết để tái hiện lỗi. Tránh ghi:

- Mật khẩu, OTP, access token, refresh token.
- Nội dung ghi chú của người dùng hoặc tệp riêng tư.
- Email/số điện thoại không cần thiết cho chẩn đoán.
- Nguyên dữ liệu HTTP response chứa thông tin nhạy cảm.

Nếu SDK cung cấp stack trace hoặc thông điệp kỹ thuật, hãy **lọc và phân loại** trước khi đưa vào analytics; không dùng nguyên message exception làm nội dung hiển thị người dùng.

### 12.4. Lỗi có thể khôi phục cần nút hành động rõ ràng

| Tình huống | Thông báo phù hợp | Hành động |
| --- | --- | --- |
| Ghi chú chưa lưu vì hết dung lượng | “Chưa lưu được trên thiết bị. Hãy giải phóng dung lượng rồi thử lại.” | Thử lưu lại |
| Ghi chú đã lưu local nhưng mạng lỗi | “Đã lưu trên thiết bị. Sẽ đồng bộ khi có kết nối.” | Xem trạng thái, thử đồng bộ khi phù hợp |
| Phiên hết hạn khi đồng bộ | “Cần đăng nhập lại để tiếp tục đồng bộ.” | Đăng nhập lại |
| Không có quyền camera | “Chưa thể dùng camera. Bạn có thể chọn ảnh có sẵn.” | Chọn ảnh hoặc mở cài đặt khi phù hợp |
| Xung đột chỉnh sửa | “Bản ghi đã được thay đổi trên thiết bị khác.” | Xem hai phiên bản / xử lý xung đột |

Hãy cung cấp thông báo cho công nghệ trợ năng trên Android/iOS, tránh chỉ dùng màu đỏ hoặc toast biến mất quá nhanh.

## 13. Kiểm thử lỗi bằng tình huống, không chỉ kiểm tra catch

| Ranh giới | Tình huống kiểm thử | Kết quả phải thấy |
| --- | --- | --- |
| Validator/use case | Tiêu đề rỗng, số lượng âm | Trả lỗi nghiệp vụ đúng loại; không gọi repository |
| Repository local | Transaction không thể commit | Không trả SavedLocally; dữ liệu không bị ghi nửa vời |
| API client | Timeout khi gửi ghi chú | Giữ outbox; không tạo yêu cầu mới với key khác |
| Backend integration | Server đã xử lý nhưng response bị mất | Retry cùng request_id không tạo bản ghi trùng |
| Auth/session | 401, 403, chuyển tài khoản | Xử lý phiên/quyền, không lộ cache hoặc token của tài khoản khác |
| Data decoding | JSON sai schema | Không coi là danh sách rỗng hoặc thành công im lặng |
| Coroutine/Task | Người dùng hủy tác vụ | Ngừng phù hợp, không xuất lỗi hệ thống hoặc retry |
| UI | Người dùng sửa lỗi validation | Thông báo ở đúng trường; nội dung đã nhập vẫn còn |
| Offline | Lưu local rồi đóng/mở app | Mở lại thấy bản ghi; nhãn PENDING chính xác |
| Android background | OS trì hoãn WorkManager | Dữ liệu chờ vẫn nguyên; lần chạy sau xử lý được |
| iOS background | App không được cấp thời gian chạy nền | Không làm mất dữ liệu, không hứa đã đồng bộ |
| Cross-platform plugin | Từ chối/rút quyền camera | Nhánh lỗi đúng, có phương án thay thế |
| Observability | Phát sinh lỗi xác thực và lưu trữ | Log hữu ích nhưng không chứa token hay dữ liệu riêng |

### 13.1. Ví dụ kiểm thử Kotlin

Với repository giả trả lỗi lưu trữ:

~~~kotlin
class FailingNoteRepository : NoteRepository {
    override suspend fun saveLocally(text: String): String {
        throw LocalWriteException("Disk write failed")
    }
}

suspend fun exampleCheck() {
    val useCase = SaveNoteUseCase(FailingNoteRepository())
    val outcome = useCase.execute("Ghi chú quan trọng")

    check(outcome == SaveNoteOutcome.StorageUnavailable)
}
~~~

Đây là kiểm tra logic cốt lõi; dự án thực tế có thể dùng JUnit, kotlinx.coroutines-test và test transaction với cơ sở dữ liệu phù hợp. Test này **không chứng minh** rằng local database thật commit nguyên tử: cần kiểm thử tích hợp riêng.

### 13.2. Kiểm thử lỗi hủy khác lỗi lưu trữ

Tạo coroutine bị hủy trong lúc repository lưu và xác nhận use case **ném tiếp CancellationException**, không trả StorageUnavailable. Với Swift, kiểm tra nhánh Task bị hủy và UI không báo lỗi kết nối không liên quan. Đối với tác vụ nền, đánh giá trạng thái retry/failure dựa trên chính sách OS và tính bền vững của hàng đợi.

## 14. Các sai lầm thường gặp

**1. Bắt mọi exception rồi trả null hoặc chuỗi rỗng.** Caller không phân biệt dữ liệu thật không có với lỗi mạng hoặc decode. Giữ nhánh kết quả có nghĩa.

**2. Dùng exception cho từng lỗi nhập liệu thường gặp nhưng không có hợp đồng xử lý.** UI khó ánh xạ lỗi và dễ phụ thuộc vào nội dung message. Dùng kiểu lỗi dữ liệu có cấu trúc khi hợp lý.

**3. Dùng Result tiêu chuẩn của Kotlin như Result hai tham số kiểu Swift.** Kotlin Result<T> chứa Throwable; muốn nhánh lỗi tĩnh nên tự định nghĩa sealed outcome.

**4. Dùng runCatching quanh toàn bộ coroutine và nuốt CancellationException.** Có thể làm tác vụ tiếp tục hoặc retry khi đã bị hủy. Bảo toàn ngữ nghĩa cancellation.

**5. Dùng try? trong Swift cho thao tác ghi cần giải thích lỗi.** try? chuyển lỗi thành nil nên có thể làm mất nguyên nhân; dùng do/catch hoặc Result khi cần phân nhánh.

**6. Hiểu lầm Java throws và Kotlin @Throws.** Java checked exceptions có quy tắc compile-time; Kotlin không có checked exceptions và @Throws chủ yếu phục vụ interop.

**7. Coi HTTP 500 là lỗi mạng khiến fetch luôn reject.** Fetch thường trả Response cho trạng thái HTTP; phải kiểm tra status và lỗi decode riêng.

**8. Báo “Đã lưu và đồng bộ” sau khi chỉ commit local.** Dùng trạng thái lưu cục bộ và đồng bộ riêng để tránh thông tin sai.

**9. Retry mọi lỗi vô hạn.** 403/validation không tự được sửa bằng thử lại; timeout khi ghi cần cơ chế tránh trùng.

**10. Hiển thị nguyên thông báo exception từ SDK.** Có thể khó hiểu hoặc lộ thông tin kỹ thuật; ánh xạ sang thông điệp theo ngữ cảnh, vẫn ghi log an toàn.

**11. Chỉ kiểm thử Android vì dùng chung Kotlin/Dart/TypeScript.** iOS có lifecycle, permissions và lịch nền riêng; ngược lại cũng vậy.

**12. Xem cancellation là lỗi sản phẩm.** Người dùng tự đóng màn hình hoặc hủy picker là hành vi bình thường, không nên tính vào thống kê crash/failed request như lỗi ngoài ý muốn.

## 15. Bài tập tự thực hành

### 15.1. Tình huống

Một đội đang xây ứng dụng báo cáo hiện trường cho Android và iOS. Người dùng tạo biên bản có ghi chú và ảnh, có thể lưu khi không có mạng, rồi gửi lên máy chủ khi mạng trở lại.

Các yêu cầu:

- Không được báo **“Đã lưu”** khi transaction local thất bại.
- Sau khi lưu local thành công, người dùng vẫn đọc được bản ghi dù app bị hệ điều hành kết thúc.
- Khi server trả 401 phải xử lý theo trạng thái phiên; khi 403 thì không retry vô hạn.
- Nếu server đã ghi nhưng phản hồi timeout, thử lại không được tạo biên bản trùng.
- Người dùng hủy thao tác chọn ảnh phải có thể quay lại form mà không thấy thông báo lỗi hệ thống.
- Khi đổi tài khoản, bản ghi của người dùng trước không được lộ cho người dùng mới.

### 15.2. Câu hỏi

1. Phân loại mỗi tình huống vào **validation, recoverable technical error, authorization, cancellation, conflict/partial success** hoặc nhóm phù hợp. Giải thích vì sao.
2. Thiết kế **kiểu kết quả của use case SaveReport** với nhánh thành công local và ít nhất ba nhánh thất bại có ý nghĩa. Có thể dùng sealed interface Kotlin hoặc enum Result Swift.
3. Viết giả mã luồng local transaction + outbox và mô tả điều kiện được phép đổi trạng thái từ PENDING sang SYNCED.
4. Với Kotlin coroutine, cần xử lý CancellationException ra sao? Với Swift async throws, điều gì cần chú ý khi Task bị hủy?
5. Lập bảng ánh xạ 401, 403, timeout, lỗi local DB, invalid input và hủy picker sang cách hiển thị/khôi phục.
6. Chỉ rõ ít nhất năm ca kiểm thử cần chạy trên **cả Android và iOS**.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Phân loại:** invalid input là nhánh nghiệp vụ; local DB failure là lỗi lưu trữ; 401 là cần xử lý phiên; 403 là hạn chế phân quyền; timeout là lỗi tạm thời nhưng có thể là **kết quả không chắc chắn** nếu server đã xử lý; hủy picker là nhánh bình thường; đổi tài khoản thuộc ranh giới bảo mật dữ liệu.

**Kiểu kết quả gợi ý:**

~~~text
SaveReportOutcome
  - SavedLocally(reportId)
  - InvalidInput(field, reason)
  - StorageUnavailable
  - PermissionRequired(feature)
  - AuthRequired
~~~

Không cần nhét trạng thái **SYNCED** vào SavedLocally; đồng bộ có state riêng.

**Luồng ghi:** trong cùng transaction, lưu bản ghi với PENDING và lệnh outbox có request_id ổn định. Commit thành công mới trả SavedLocally. Background/foreground worker gửi cùng request_id; server hỗ trợ idempotency. Client chỉ đánh dấu SYNCED sau khi nhận kết quả xác nhận có thẩm quyền, xử lý xung đột và cập nhật local theo đúng hợp đồng.

**Kotlin:** catch CancellationException rồi throw tiếp khi phân loại lỗi; tránh runCatching nuốt tín hiệu hủy. **Swift:** Task cancellation là hợp tác; dùng API/cách kiểm tra hủy phù hợp, không tự động xem hủy như timeout.

**UX:** 401 dẫn tới refresh/reauth phù hợp nhưng không xóa bản nháp; 403 nêu thiếu quyền; timeout giữ trạng thái chờ; lỗi DB báo chưa lưu; validation chỉ lỗi tại trường; hủy picker quay lại form; đổi tài khoản cô lập dữ liệu.

**Kiểm thử:** lỗi commit; offline + restart; timeout sau khi server đã ghi; 401/403; cancellation; từ chối permission; chuyển tài khoản; WorkManager/BackgroundTasks bị trì hoãn; dữ liệu trên hai thiết bị xung đột.

</details>

## 16. Checklist ra quyết định trong dự án

- [ ] Xác định lỗi **dự kiến**, lỗi **kỹ thuật**, **cancellation** và lỗi **lập trình** trước khi chọn kiểu trả về.
- [ ] Chữ ký API thể hiện kết quả đủ rõ cho người gọi: exception, Result hoặc kiểu nghiệp vụ riêng.
- [ ] Kotlin Result<T>, Swift Result<Success, Failure> và Java throws được hiểu đúng khác biệt.
- [ ] Coroutine/Task cancellation không bị biến thành lỗi mạng hoặc retry.
- [ ] Bắt lỗi đủ hẹp, giữ nguyên nhân phù hợp và không nuốt bất biến lập trình.
- [ ] Data source/SDK error được ánh xạ ở ranh giới kiến trúc, UI không phụ thuộc message kỹ thuật.
- [ ] Validation hiển thị đúng trường, giữ dữ liệu người dùng đã nhập.
- [ ] “Đã lưu local” và “đã đồng bộ” là hai mốc độc lập.
- [ ] Retry có backoff, phân loại lỗi và idempotency khi ghi có thể bị gửi lại.
- [ ] 401/403, permission denial và chuyển tài khoản được xử lý như ranh giới bảo mật.
- [ ] Log/analytics hữu ích nhưng không lộ token, dữ liệu người dùng hoặc bí mật.
- [ ] Có test cho lỗi DB, timeout, parsing, cancellation, offline, background và SDK **trên Android/iOS**.

## Tài liệu tham khảo chính thức

1. [Kotlin — Exceptions](https://kotlinlang.org/docs/exceptions.html).
2. [Kotlin Standard Library — Result](https://kotlinlang.org/api/core/kotlin-stdlib/kotlin/-result/).
3. [Kotlin Coroutines — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html).
4. [Swift — Error Handling](https://docs.swift.org/swift-book/documentation/the-swift-programming-language/errorhandling/).
5. [Apple Developer — Result](https://developer.apple.com/documentation/swift/result).
6. [Oracle Java — Specifying the Exceptions Thrown by a Method](https://docs.oracle.com/javase/tutorial/essential/exceptions/declaring.html).
7. [Dart — Error handling](https://dart.dev/language/error-handling).
8. [MDN — try...catch](https://developer.mozilla.org/en-US/docs/Web/JavaScript/Reference/Statements/try...catch).
9. [TypeScript — Narrowing](https://www.typescriptlang.org/docs/handbook/2/narrowing.html).
10. [Microsoft Learn — Exceptions and exception handling (C#)](https://learn.microsoft.com/en-us/dotnet/csharp/fundamentals/exceptions/).
11. [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first).
12. [Android Developers — Background tasks and WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started).
13. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).

**Ghi nhớ:** Lựa chọn giữa **exception**, **Result** và **throws** là lựa chọn về **hợp đồng xử lý lỗi và khả năng phục hồi**. Hãy truyền đủ thông tin để caller đưa ra quyết định đúng, bảo toàn cancellation và xác nhận trạng thái dữ liệu thực trước khi thông báo thành công cho người dùng.
