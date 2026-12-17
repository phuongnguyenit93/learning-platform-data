# Quy ước mã, formatter và static analysis cho dự án di động

Ứng dụng di động thường chứa mã ở nhiều lớp: giao diện, quản lý trạng thái, truy cập API, lưu trữ ngoại tuyến, xử lý quyền camera/vị trí, tác vụ nền và tích hợp SDK của hệ điều hành. Một nhóm có thể lập trình cùng tính năng bằng Kotlin trên Android và Swift trên iOS, hoặc chia sẻ phần lớn mã bằng Dart (Flutter) hay TypeScript (React Native). Nếu mỗi người tự đặt quy tắc đặt tên, thụt lề, xử lý lỗi và kiến trúc, việc đọc mã, review và sửa lỗi xuyên nền tảng sẽ tốn nhiều thời gian.

Bài thuộc chương **Ngôn ngữ nền tảng** của module **MOBILE_APPLICATION_DEVELOPMENT**. Mục tiêu là thiết lập một quy ước mã có thể thực thi bằng formatter và công cụ phân tích tĩnh, hiểu giới hạn của chúng và đưa các kiểm tra vào quy trình phát triển, kiểm thử, phát hành Android/iOS. Các tên công cụ và lệnh trong bài là ví dụ; cú pháp và tác vụ cụ thể phụ thuộc phiên bản, plugin và cấu hình của từng dự án.

## 1. Mục tiêu học tập

Sau bài học, người học có thể:

1. Phân biệt **quy ước mã** (coding conventions), **formatter**, **linter**, **static analysis**, chẩn đoán của compiler và kiểm thử chạy chương trình.
2. Viết quy tắc nhất quán về đặt tên, tổ chức tệp, trạng thái, xử lý lỗi, quyền truy cập, concurrency và logging cho ứng dụng di động.
3. Chọn công cụ phù hợp với Kotlin/Android, Swift/iOS, Dart/Flutter và TypeScript/React Native; tránh cấu hình hai công cụ cùng sửa một kiểu định dạng.
4. Thiết lập bước format, lint, phân tích tĩnh và kiểm tra bản build trong local, pull request (PR) và CI.
5. Phân loại lỗi theo mức độ, xử lý false positive, baseline và ngoại lệ có lý do, không làm giấu rủi ro thật.
6. Xây dựng checklist review và thực hành trên tình huống ứng dụng Android/iOS có lưu trữ ngoại tuyến và đồng bộ nền.

## 2. Năm khái niệm thường bị đánh đồng

| Thành phần | Phạm vi chính | Ví dụ phát hiện hoặc thay đổi | Giới hạn |
|---|---|---|---|
| **Quy ước mã (style guide)** | Quy tắc nhóm thống nhất, bao gồm cả khía cạnh không tự động kiểm tra | Tên lớp, trách nhiệm module, thứ tự import, cách báo lỗi | Tài liệu thuần túy dễ bị quên nếu không có công cụ và review |
| **Formatter** | Sắp xếp hình thức mã theo quy tắc | Khoảng trắng, xuống dòng, dấu phẩy, thụt lề | Không biết người dùng có mất dữ liệu khi ứng dụng bị đóng không |
| **Linter** | Kiểm tra quy tắc kiểu viết hoặc mẫu mã đáng ngờ, có thể có autofix | Biến không dùng, hàm quá dài, tên không theo quy ước, cấu trúc dễ gây lỗi | Một số cảnh báo chỉ là heuristic, có thể false positive |
| **Static analysis** | Phân tích mã mà không chạy luồng ứng dụng bình thường; mức độ hiểu ngữ nghĩa tùy công cụ | Nullability, luồng dữ liệu, rò rỉ tài nguyên, API không phù hợp, lỗi quyền | Không chứng minh runtime, hành vi thiết bị thật hoặc tính đúng nghiệp vụ |
| **Compiler/type checker** | Kiểm tra cú pháp, kiểu, một phần an toàn ngữ nghĩa | Gán sai kiểu, gọi hàm không tồn tại, thiếu xử lý nhánh kiểu | Mã biên dịch thành công vẫn có thể sai logic hoặc không an toàn |
| **Runtime tests** | Chạy mã và xác minh hành vi đã nêu | Lưu dữ liệu, mạng lỗi, khôi phục vòng đời, UI, API | Không bao phủ mọi đường chạy và thường đắt hơn kiểm tra tĩnh |

Trong thực tế, ranh giới công cụ có thể chồng lấn: một linter có thể dùng thông tin kiểu, một analyzer có thể có quy tắc phong cách, một formatter có khả năng sửa một phần quy tắc lint. **Hãy phân vai theo trách nhiệm và tính ổn định của pipeline**, không tranh luận tên gọi của sản phẩm công cụ.

Đường kiểm soát chất lượng gợi ý:

~~~mermaid
flowchart LR
    A["Chỉnh sửa mã"] --> B["Formatter"]
    B --> C["Linter / quy ước"]
    C --> D["Compiler và static analysis"]
    D --> E["Unit / integration / UI tests"]
    E --> F["Review và CI"]
    F --> G["Phát hành có kiểm soát"]
~~~

Thứ tự này giúp người review dành thời gian cho hành vi và an toàn thay vì khoảng trắng. Tuy nhiên, formatter không thay thế test và CI không tự chứng minh ứng dụng hoạt động tốt trên mọi thiết bị Android/iOS.

### 2.1. Một ví dụ từ mã tới lỗi

Đoạn Kotlin dưới đây được viết cố ý để minh họa nhiều vấn đề:

~~~kotlin
fun save(x:String) { println("save:" + x) }
~~~

- **Formatter** có thể thêm khoảng trắng và bố trí lại dấu ngoặc theo cấu hình.
- **Quy ước đặt tên** yêu cầu đổi tên x thành tên mô tả rõ đối tượng, chẳng hạn draftId.
- **Linter** có thể cảnh báo dùng tên quá ngắn hoặc cách gọi log không phù hợp, nếu quy tắc được bật.
- **Phân tích tĩnh** có thể phát hiện một số lỗi theo luồng hoặc API, tùy công cụ và ngữ cảnh.
- **Review nghiệp vụ** phải hỏi: hàm này có thật sự lưu dữ liệu không? Chỉ in ra console hoàn toàn không thỏa yêu cầu lưu phiếu.
- **Kiểm thử** cần kiểm tra sau khi “lưu” thì khôi phục được dữ liệu trong trạng thái mạng/vòng đời phù hợp.

Việc mã đạt format và lint **không làm nó trở thành mã đúng nghiệp vụ**.

## 3. Nguyên tắc xây dựng quy ước cho nhóm di động

Một bộ quy ước có thể bắt đầu từ các nguyên tắc chung sau, sau đó cụ thể hóa cho ngôn ngữ.

### 3.1. Ưu tiên tính dễ hiểu và khả năng dự đoán

1. **Tên mô tả ý nghĩa nghiệp vụ:** inspectionDraft, syncStatus, saveLocally, pendingUpload thay cho x, tmp, doIt.
2. **Một cách làm mặc định cho cùng một vấn đề:** một quy tắc tổ chức import, một formatter chính cho mỗi ngôn ngữ, một mô hình báo trạng thái lỗi thống nhất.
3. **Hàm và lớp có trách nhiệm rõ:** tách thao tác mạng/lưu trữ khỏi mã render UI để dễ kiểm thử.
4. **Cấu trúc dữ liệu bất biến khi phù hợp:** mô tả một trạng thái mới bằng giá trị mới; hạn chế cập nhật đối tượng chia sẻ từ nhiều tác vụ đồng thời.
5. **Trạng thái được mô hình hóa có ý nghĩa:** pending, uploading, synced, needsAttention tốt hơn một vài cờ Boolean có thể mâu thuẫn.
6. **Lỗi được xử lý có chủ đích:** không bắt mọi lỗi rồi bỏ qua; phân biệt lỗi người dùng sửa được, lỗi tạm thời, lỗi lập trình.
7. **Cảnh báo có người sở hữu:** quy tắc quan trọng được tự động kiểm tra; ngoại lệ có giải thích và phạm vi hẹp.

Một quy tắc tốt phải trả lời được ba câu hỏi: **tại sao cần**, **cách áp dụng**, **cách kiểm tra**. Ví dụ, “không chạy I/O chặn luồng UI” vì có thể gây đứng giao diện; áp dụng API bất đồng bộ phù hợp; kiểm tra bằng static analysis nơi khả thi và đo thời gian thực trên thiết bị.

### 3.2. Đặt tên nhất quán

| Đối tượng | Kotlin/Android | Swift/iOS | Dart/Flutter | TypeScript/React Native |
|---|---|---|---|---|
| Kiểu/lớp | InspectionRepository | InspectionRepository | InspectionRepository | InspectionRepository |
| Hàm/phương thức | saveDraft | saveDraft | saveDraft | saveDraft |
| Hằng số/giá trị | maxRetryCount hoặc quy tắc constant được nhóm chọn | maxRetryCount | maxRetryCount | MAX_RETRY_COUNT hoặc maxRetryCount theo policy |
| Enum/trạng thái | SyncStatus.Pending | SyncStatus.pending | SyncStatus.pending | 'pending' |
| Tệp | Theo quy ước Kotlin/Android đã chọn | Theo kiểu/feature trong dự án Xcode | snake_case.dart | PascalCase.tsx cho component, theo policy dự án |
| Tên tài nguyên UI | snake_case cho tài nguyên Android | Tên asset theo nhóm và tính nhất quán | Theo quy tắc asset Flutter | Theo cấu trúc assets dùng chung |

Bảng là **khuyến nghị thống nhất nội bộ**, không phải quy định tuyệt đối của tất cả công cụ hoặc hệ điều hành. Với Kotlin, hằng số compile-time (const val) thường dùng UPPER_SNAKE_CASE theo quy ước chung; biến đọc được nhưng không phải hằng số có thể dùng camelCase. Với Swift, tên kiểu thường UpperCamelCase và thành viên lowerCamelCase. Nên tuân theo style guide chính thức/đang dùng của ngôn ngữ trước khi tạo quy tắc riêng.

Ví dụ Kotlin:

~~~kotlin
enum class SyncStatus {
    PENDING,
    UPLOADING,
    SYNCED,
    NEEDS_ATTENTION,
}

data class InspectionDraft(
    val id: String,
    val title: String,
    val syncStatus: SyncStatus,
)

interface InspectionRepository {
    suspend fun saveLocally(draft: InspectionDraft)
}
~~~

Ý nghĩa nghiệp vụ rõ hơn các tên State1/State2. Cách viết enum UPPER_SNAKE_CASE phù hợp quy ước Kotlin phổ biến; dự án có thể dùng sealed interface khi trạng thái cần mang dữ liệu khác nhau.

Ví dụ Swift:

~~~swift
import Foundation

enum SyncStatus {
    case pending
    case uploading
    case synced
    case needsAttention
}

struct InspectionDraft: Identifiable {
    let id: UUID
    let title: String
    let syncStatus: SyncStatus
}

protocol InspectionRepository {
    func saveLocally(_ draft: InspectionDraft) async throws
}
~~~

Hai ví dụ mô tả cùng khái niệm, nhưng không ép tên enum hoặc ký pháp khai báo giống hệt nhau giữa hai ngôn ngữ. Đội đa nền tảng cần thống nhất **ý nghĩa trạng thái và hợp đồng dữ liệu**, rồi dùng lối viết tự nhiên ở từng môi trường.

### 3.3. Tổ chức mã theo chức năng và lớp trách nhiệm

Một cấu trúc tham khảo:

~~~text
app/
  feature/
    inspection/
      ui/                # screen, state, component
      domain/            # use case, model nghiệp vụ
      data/              # repository, local store, remote API
    authentication/
      ui/
      domain/
      data/
  core/
    network/
    database/
    logging/
    design_system/
~~~

Đây là ví dụ tổ chức theo feature. Android có thể phân chia thành Gradle module, iOS có thể chia framework/Swift Package, Flutter dùng package/directory, React Native dùng module TypeScript. Số lượng module cần tương xứng quy mô và kiến trúc thực tế; chia quá nhiều lớp cho một ứng dụng nhỏ có thể tăng chi phí.

Các quy tắc liên quan:

- UI thể hiện trạng thái và phát hành ý định người dùng; không trực tiếp chứa nhiều chi tiết SQL hoặc HTTP.
- Domain chứa logic nghiệp vụ có thể kiểm thử độc lập.
- Data thực hiện lưu trữ cục bộ, truy cập mạng, mapping và đồng bộ.
- Tên DTO/API model, model database và model UI nên đủ phân biệt khi chúng có trách nhiệm khác nhau.
- Phần được sinh tự động (generated code) có thư mục riêng và quy tắc không sửa bằng tay.

Không nhất thiết áp đặt mô hình kiến trúc cụ thể chỉ vì linter có quy tắc độ dài lớp. Quyết định phân lớp cần dựa vào khả năng đọc, thay đổi và kiểm thử.

## 4. Những quy tắc đặc thù cần có trong ứng dụng di động

### 4.1. Trạng thái UI phải rõ, tránh tổ hợp cờ mâu thuẫn

Một mô hình UI dùng nhiều Boolean dễ cho phép trạng thái vô lý:

~~~kotlin
data class WeakUploadState(
    val isUploading: Boolean,
    val isSuccess: Boolean,
    val hasError: Boolean,
)
~~~

Cả ba biến đều có thể true nếu logic cập nhật sai. Một kiểu dữ liệu biểu diễn được các trạng thái hợp lệ thường dễ đọc hơn:

~~~kotlin
sealed interface UploadState {
    data object Idle : UploadState
    data object Pending : UploadState
    data object Uploading : UploadState
    data object Synced : UploadState
    data class Failed(val reason: String) : UploadState
}
~~~

Cú pháp data object có từ các phiên bản Kotlin tương đối mới; nếu toolchain cũ không hỗ trợ, dùng object và điều chỉnh tương ứng. Trước khi sao chép ví dụ vào dự án, xác nhận phiên bản compiler đã khóa.

Linter có thể giúp phát hiện mẫu mã phức tạp hoặc hàm quá dài, nhưng **chỉ thiết kế kiểu trạng thái và test** mới chứng minh được không chuyển sai từ Pending sang Synced khi máy chủ chưa xác nhận.

### 4.2. Không chặn luồng giao diện

Ứng dụng Android/iOS phải giữ tương tác mượt: không tải ảnh lớn, gọi mạng đồng bộ hoặc chạy truy vấn nặng trên luồng giao diện. Quy ước nên yêu cầu:

- Dùng coroutine/suspend và dispatcher phù hợp với Kotlin; không giữ luồng UI để chờ I/O.
- Dùng async/await và actor isolation phù hợp với Swift; cập nhật trạng thái UI trên ngữ cảnh MainActor khi cần.
- Dùng Future/async trong Dart, tách tính toán CPU nặng sang isolate khi có cơ sở.
- Dùng Promise và cơ chế native/asynchronous phù hợp trong React Native; tránh tính toán dài trên JavaScript thread.
- Hủy hoặc giải phóng công việc theo vòng đời và nhu cầu người dùng, tránh cập nhật màn hình đã rời đi.

Không nên đặt một quy tắc “mọi suspend function đều chạy nền”: từ khóa suspend không tự chứng minh công việc nặng đã rời main thread. Cần hiểu API được gọi và kiểm chứng hiệu năng khi cần.

### 4.3. Nullability, optional và dữ liệu biên

Kotlin và Swift hỗ trợ mô hình null/optional tường minh; Dart có null safety; TypeScript có thể bật strictNullChecks trong cấu hình strict. Quy ước nên:

- Chỉ đánh dấu nullable khi thực sự có trạng thái không tồn tại.
- Kiểm tra dữ liệu từ API, deep link, bộ nhớ cục bộ và Intent/URL trước khi đưa vào domain.
- Tránh force unwrap/nonnull assertion tùy tiện khi dữ liệu có thể thiếu.
- Không dùng giá trị giả như chuỗi rỗng hoặc số -1 để đại diện lỗi nếu có thể dùng kiểu kết quả rõ ràng.
- Với TypeScript, kiểu static không tự xác thực JSON nhận tại runtime; cần kiểm tra dữ liệu biên phù hợp.

Ví dụ Swift:

~~~swift
func displayName(for name: String?) -> String {
    guard let name, !name.isEmpty else {
        return "Không có tên"
    }
    return name
}
~~~

Ví dụ Kotlin:

~~~kotlin
fun displayName(name: String?): String {
    return name?.takeIf { it.isNotBlank() } ?: "Không có tên"
}
~~~

Hai hàm minh họa việc xử lý dữ liệu thiếu, không tự xác định quy tắc nghiệp vụ của mọi trường tên.

### 4.4. Tránh rò rỉ dữ liệu nhạy cảm qua mã và log

Quy ước code review nên cấm hardcode token và mật khẩu, tránh đưa dữ liệu cá nhân vào log, crash report hoặc ảnh chụp test, và không vô hiệu hóa TLS/certificate verification để “sửa nhanh” lỗi mạng. Các giá trị cấu hình môi trường không phải bí mật có thể được quản lý khác với secret.

Ví dụ **không nên**:

~~~kotlin
fun logLogin(token: String) {
    println("Login token: $token")
}
~~~

Đề xuất:

- Ghi mã sự kiện và kết quả không nhạy cảm, hạn chế metadata đủ dùng chẩn đoán.
- Thiết lập chính sách ẩn/loại bỏ thông tin trước khi gửi telemetry.
- Sử dụng Android Keystore hoặc iOS Keychain theo yêu cầu bảo mật để quản lý bí mật cục bộ phù hợp.
- Dùng static scan tìm dấu hiệu secret/hardcode khi có thể, nhưng không coi kết quả quét sạch là bằng chứng chắc chắn không rò rỉ.

### 4.5. Xử lý lỗi ngoại tuyến và tác vụ nền nhất quán

Nên đặt quy ước: mỗi thao tác lưu quan trọng phân biệt **đã ghi trên thiết bị**, **đang gửi**, **được server xác nhận** và **cần xử lý**. Không dùng cùng một biến isSuccess để biểu diễn hai ý nghĩa khác nhau.

Trong review cần hỏi:

- Lưu dữ liệu và outbox có nhất quán không?
- Retry có thể tạo bản ghi trùng không? Máy chủ có idempotency key hoặc cơ chế tương đương không?
- Khi hệ điều hành kết thúc tiến trình, dữ liệu đã lưu còn không?
- Công việc nền được lập lịch theo chính sách Android/iOS hay dựa vào timer trong tiến trình?
- Khi mạng lỗi, UI có thông báo đúng trạng thái và đường xử lý không?

Formatter không phát hiện những lỗi nghiệp vụ này; một số analyzer có thể chỉ ra lời gọi API nguy hiểm, còn tính đúng đắn vẫn cần test và review.

## 5. Android/Kotlin: formatter và phân tích tĩnh

### 5.1. Chọn một cơ chế format chính

Các lựa chọn phổ biến gồm:

- **Formatter của IDE**: Android Studio/IntelliJ hỗ trợ format mã Kotlin theo style đang áp dụng.
- **ktlint**: kiểm tra quy tắc phong cách Kotlin; tùy cách tích hợp có thể chạy kiểm tra và sửa tự động.
- **ktfmt**: formatter Kotlin hướng đến kết quả nhất quán, có quan điểm định dạng riêng.
- **Spotless**: cơ chế phối hợp formatter trong Gradle, có thể dùng ktlint hoặc ktfmt tùy cấu hình.

Không nên bật hai formatter có quy tắc trái nhau trên cùng tệp; trường hợp đó sẽ tạo vòng lặp thay đổi vô ích. Nhóm cần **chọn một công cụ/chuỗi định dạng có thẩm quyền** và cấu hình IDE để không tạo khác biệt khi lưu tệp.

Một phần cấu hình .editorconfig minh họa:

~~~ini
root = true

[*.{kt,kts}]
charset = utf-8
end_of_line = lf
indent_style = space
indent_size = 4
insert_final_newline = true
max_line_length = 120
~~~

File .editorconfig có thể được nhiều công cụ đọc, nhưng **không phải mọi key đều được mọi formatter/linter hiểu giống nhau**. Nếu dùng ktlint, kiểm tra hướng dẫn phiên bản để thêm lựa chọn phong cách của riêng nó; đừng giả định một setting có tác dụng ở mọi bản release.

Nếu dự án dùng plugin Gradle tương ứng, những tác vụ thường gặp gồm:

~~~bash
# Ví dụ nếu đã tích hợp plugin ktlint vào Gradle:
./gradlew ktlintCheck
./gradlew ktlintFormat

# Ví dụ nếu đã tích hợp Spotless:
./gradlew spotlessCheck
./gradlew spotlessApply
~~~

Không phải dự án Android nào cũng có những task này. Tên và phạm vi task phụ thuộc plugin đã áp dụng; chọn **một** trong những cách tích hợp phù hợp.

### 5.2. Android Lint và Detekt giải quyết loại vấn đề nào?

**Android Lint** tập trung vào các vấn đề liên quan Android: API, resource, manifest, tương thích phiên bản, hiệu năng, bảo mật và khả năng tiếp cận mà công cụ hỗ trợ phát hiện. Nó có khả năng hiểu một phần ngữ cảnh framework/resource, nên không nên thay bằng một linter Kotlin thuần.

**Detekt** phân tích mã Kotlin theo bộ quy tắc có thể cấu hình; hữu ích để chỉ ra hàm/lớp phức tạp, mã dễ gây lỗi, quy tắc đặt tên và nhiều mẫu chất lượng khác. Một số quy tắc cần thông tin kiểu và cấu hình type resolution phù hợp mới phát huy đủ khả năng.

Ví dụ khi module Android tên app và các task đã được tạo:

~~~bash
# Kiểm tra Android Lint cho biến thể debug (nếu có):
./gradlew :app:lintDebug

# Chạy Detekt nếu plugin đã tích hợp:
./gradlew detekt
~~~

Các lệnh chỉ mang tính minh họa. Phiên bản Android Gradle Plugin, module, build variant và cấu hình Detekt quyết định task chính xác. Nếu task không tồn tại, kiểm tra cấu hình dự án; không tạo lệnh “giả lập thành công”.

### 5.3. Compiler, Lint và test bổ trợ nhau

Giả sử ứng dụng ghi phiếu ngoại tuyến trong một coroutine. Compiler kiểm tra kiểu dữ liệu; Detekt có thể cảnh báo một hàm quá dài; Android Lint có thể cảnh báo cách dùng API Android thiếu an toàn; test phải kiểm tra **dữ liệu có còn sau khi tiến trình bị kết thúc**.

Ví dụ chạy unit test cho một module Android phổ biến:

~~~bash
./gradlew :app:testDebugUnitTest
~~~

Một dự án có variant hoặc module khác sẽ có task khác. Không thay test bằng lint cũng không thay lint bằng test.

### 5.4. Những quy ước Kotlin nên ghi thành văn bản

| Nhóm quy tắc | Ví dụ kỳ vọng | Cách xác minh |
|---|---|---|
| Đặt tên | Class UpperCamelCase, hàm/biến lowerCamelCase, constant theo quy ước Kotlin | ktlint/Detekt khi có rule, review |
| Null safety | Tránh !! tùy tiện với dữ liệu từ API hoặc UI | Detekt/review/unit test |
| Concurrency | Không gọi I/O chặn main thread; quản lý coroutine scope theo vòng đời | Android Lint nơi hỗ trợ, review và profiling |
| Resource | Không hardcode chuỗi giao diện thay cho resource khi cần bản địa hóa | Android Lint, test UI |
| Lifecycle | Không giữ tham chiếu Activity/Context sai vòng đời | Android Lint nơi hỗ trợ, review và leak profiling |
| Error handling | Không nuốt exception; chuyển lỗi sang trạng thái nghiệp vụ rõ | Detekt/review/test |
| Persistence | Không báo lưu trước khi ghi bền vững thành công | Test tích hợp và kiểm thử khôi phục |

## 6. iOS/Swift: thống nhất phong cách và kiểm tra mã

### 6.1. Formatter và linter cho Swift

Các tên dễ nhầm:

- **swift-format** (công cụ định dạng do hệ sinh thái Swift cung cấp) hỗ trợ định dạng/kiểm tra quy tắc phong cách theo phiên bản tương ứng.
- **SwiftFormat** là một formatter Swift của bên thứ ba, có quy tắc và cách cấu hình riêng.
- **SwiftLint** là linter phổ biến cho Swift; kiểm tra quy tắc chất lượng/phong cách và có một số khả năng sửa tự động.
- **Cảnh báo của Swift compiler/Xcode** và **Analyze** cung cấp thêm chẩn đoán ở bước xây dựng/phân tích.

Hai công cụ có tên gần giống **swift-format** và **SwiftFormat** không phải cùng một sản phẩm. Nhóm nên ghi rõ công cụ, nguồn cài đặt, phiên bản và tập quy tắc, rồi tránh chạy nhiều formatter trái cấu hình lên cùng tệp.

Nếu nhóm chọn SwiftFormat và SwiftLint, các lệnh tham khảo sau chỉ hoạt động khi đã cài công cụ:

~~~bash
# Lệnh thường gặp với SwiftFormat (bên thứ ba):
swiftformat Sources Tests

# Kiểm tra định dạng mà không sửa:
swiftformat --lint Sources Tests

# Kiểm tra theo các quy tắc SwiftLint của dự án:
swiftlint lint --strict
~~~

Tên thư mục Sources và Tests là minh họa. Với dự án Xcode có thư mục App, thay bằng đường dẫn thực; đồng thời cấu hình exclude cho thư mục generated hoặc các nguồn không thuộc quyền chỉnh sửa của nhóm.

Ví dụ .swiftlint.yml:

~~~yaml
included:
  - App
  - Tests
excluded:
  - App/Generated
line_length:
  warning: 120
  error: 160
type_body_length:
  warning: 300
  error: 450
~~~

Các con số 120/160/300/450 là **lựa chọn minh họa** cho dự án giả định, không phải ngưỡng chính thức của Apple hoặc SwiftLint. Rule và cấu trúc cấu hình có thể đổi theo phiên bản; kiểm tra lại với bản công cụ đã khóa. Không nên bật hàng loạt rule chỉ để có nhiều cảnh báo rồi bị buộc tắt tất cả.

### 6.2. Mã Swift thể hiện trạng thái và lỗi rõ ràng

~~~swift
import Combine
import Foundation

struct InspectionDraft: Identifiable {
    let id: UUID
    let title: String
}

protocol InspectionRepository {
    func saveLocally(_ draft: InspectionDraft) async throws
}

@MainActor
final class InspectionViewModel: ObservableObject {
    @Published private(set) var message = ""
    private let repository: any InspectionRepository

    init(repository: any InspectionRepository) {
        self.repository = repository
    }

    func save(_ draft: InspectionDraft) async {
        do {
            try await repository.saveLocally(draft)
            message = "Đã lưu trên thiết bị"
        } catch {
            message = "Không thể lưu trên thiết bị"
        }
    }
}
~~~

Ví dụ thể hiện trách nhiệm và từ khóa concurrency; bản production phải chuyển lỗi thành thông báo có ích, giữ trạng thái chờ đồng bộ riêng, và tính đến cách cập nhật state/lifetime của đối tượng. MainActor bảo vệ ngữ cảnh truy cập trạng thái UI, nhưng **không được diễn giải là mọi việc lưu trữ tự động được thực thi trên luồng nền**; cách triển khai repository và isolation mới quyết định việc I/O có gây nghẽn hay không.

Quy ước Swift nên bao gồm:

- Tránh force unwrap khi dữ liệu có thể thiếu; dùng guard let hoặc phương án xử lý optional.
- Dùng async/await, MainActor và cơ chế hủy tác vụ phù hợp; không giữ công việc hoặc subscription sau vòng đời cần thiết.
- Tách trách nhiệm view, view model/observable state và repository theo kiến trúc dự án.
- Tránh hiển thị thông báo “Đã lưu” khi chỉ mới bắt đầu lưu.
- Không ghi token, dữ liệu cá nhân hoặc ảnh nhạy cảm vào log.
- Xử lý quyền và lỗi Keychain, camera, network/storage đúng bối cảnh nền tảng.

### 6.3. Phân tích và build trong Xcode

Xcode cung cấp cảnh báo compiler và khả năng phân tích (Analyze) theo cấu hình dự án. Một lệnh mẫu cho dự án có scheme hợp lệ:

~~~bash
# Thay tên workspace/scheme bằng cấu hình thực tế:
xcodebuild analyze -workspace MobileApp.xcworkspace \
  -scheme MobileApp \
  -destination 'generic/platform=iOS Simulator'
~~~

Đây là ví dụ minh họa; không phải mọi dự án dùng workspace hoặc cùng destination. Với CI, dùng máy macOS có Xcode/SDK tương thích, ghi rõ phiên bản Xcode và target iOS. Những chẩn đoán phụ thuộc Swift compiler và cấu hình Build Settings; lint của SwiftLint không thay cho kiểm tra build.

## 7. Dự án đa nền tảng: Dart/Flutter và TypeScript/React Native

### 7.1. Flutter/Dart

Dart có formatter và analyzer được cung cấp cùng SDK; dự án Flutter thường sử dụng bộ lint khuyến nghị và file analysis_options.yaml.

Ví dụ:

~~~bash
# Áp dụng định dạng Dart theo SDK:
dart format .

# CI kiểm tra format nhưng không thay đổi tệp:
dart format --output=none --set-exit-if-changed .

# Với dự án Flutter:
flutter analyze

# Với dự án Dart không phụ thuộc Flutter:
dart analyze .
~~~

Nếu muốn dùng cấu hình lint phù hợp ứng dụng Flutter, một file analysis_options.yaml minh họa:

~~~yaml
include: package:flutter_lints/flutter.yaml

analyzer:
  errors:
    invalid_assignment: error

linter:
  rules:
    avoid_print: true
~~~

Cần khai báo dependency flutter_lints theo phiên bản tương thích trong dự án. Analyzer có thể báo error/warning/info; lựa chọn cách CI xử lý mỗi mức phải được thống nhất. Các lint thuộc flutter_lints có thể thay đổi theo phiên bản, vì vậy nên khóa phiên bản và đánh giá thay đổi quy tắc khi nâng cấp.

Ví dụ Dart:

~~~dart
enum SyncStatus { pending, uploading, synced, needsAttention }

class InspectionDraft {
  const InspectionDraft({
    required this.id,
    required this.title,
    this.status = SyncStatus.pending,
  });

  final String id;
  final String title;
  final SyncStatus status;
}
~~~

Các quy ước nên nhấn mạnh kiểu dữ liệu rõ, null safety, tách widget khỏi I/O, xử lý trạng thái bất đồng bộ và tránh gọi network trong build() theo kiểu gây lặp ngoài ý muốn.

### 7.2. React Native/TypeScript

TypeScript dùng type checker; ESLint kiểm tra quy tắc có thể tùy biến; Prettier định dạng. Chúng bổ trợ nhau nhưng không thay thế nhau.

Ví dụ các lệnh thường dùng sau khi dự án đã cài và cấu hình công cụ:

~~~bash
# Kiểm tra style, không sửa mã:
npx prettier --check .

# Đưa mã về format đã thống nhất khi làm việc local:
npx prettier --write .

# Phân tích lint:
npx eslint .

# Type-check theo tsconfig của dự án:
npx tsc --noEmit
~~~

Trường hợp dự án dùng Yarn/pnpm hoặc lệnh npm scripts, nên chạy qua script đã được nhóm xác nhận để có môi trường/phiên bản thống nhất. Không nên sửa file tự động sinh ra hoặc file build output bằng Prettier tràn lan; cần có ignore phù hợp.

Một cấu hình .prettierrc.json minh họa:

~~~json
{
  "singleQuote": true,
  "semi": true,
  "trailingComma": "all",
  "printWidth": 100
}
~~~

Các giá trị là quy ước ví dụ, không ảnh hưởng đến runtime. ESLint cần cấu hình tương thích phiên bản ESLint, TypeScript và plugin React/React Hooks/React Native đã dùng; giữa các đời ESLint có khác biệt đáng kể về cơ chế cấu hình, nên không sao chép mù quáng cấu hình cũ.

Ví dụ trạng thái TypeScript:

~~~typescript
type SyncStatus = 'pending' | 'uploading' | 'synced' | 'needsAttention';

interface InspectionDraft {
  readonly id: string;
  readonly title: string;
  readonly status: SyncStatus;
}

function isSynced(draft: InspectionDraft): boolean {
  return draft.status === 'synced';
}
~~~

Sử dụng readonly hạn chế vô tình gán lại ở thời điểm type-check; nó **không tự làm dữ liệu bất biến sâu tại runtime**. Mã JSON từ server vẫn cần kiểm tra dữ liệu thực trước khi tin rằng nó đúng interface.

### 7.3. Chia sẻ code không làm mất khác biệt nền tảng

Với Flutter/React Native, một formatter và phần lớn lint áp dụng cho mã dùng chung. Tuy nhiên:

- Cấu hình Android Manifest/Gradle/Kotlin vẫn cần kiểm tra theo quy tắc Android.
- Mã Swift/Objective-C, entitlement, quyền iOS và build settings vẫn cần kiểm tra theo quy tắc iOS.
- Plugin native cần được đánh giá, pin phiên bản và thử trên thiết bị thật.
- Quyền truy cập, chạy nền, vòng đời, bộ nhớ và thực thi UI không đồng nhất giữa hai OS.

Một codebase chung không đủ để kết luận các yêu cầu phát hành Android/iOS đã được thỏa.

## 8. Thiết kế “một nguồn chân lý” cho định dạng

Khi nhiều người chỉnh cùng một repository, quy tắc cần cho kết quả tái lập được.

### 8.1. Nhóm cần thống nhất những gì?

| Câu hỏi | Quyết định gợi ý |
|---|---|
| Formatter nào quyết định khoảng trắng và xuống dòng? | Chọn một cho từng ngôn ngữ; IDE dùng cùng kiểu |
| Giới hạn dòng, dấu phẩy, thứ tự import có tự sửa không? | Giao cho formatter nếu hỗ trợ, tránh để linter khác sửa trái chiều |
| File nào không được format? | Generated code, vendor, build output, migration đặc biệt theo policy |
| CI có được sửa code không? | CI chỉ **kiểm tra**; developer chạy lệnh apply tại local |
| Quy tắc nào gây fail build? | Các quy tắc quan trọng, lỗi type/build, cảnh báo bảo mật đã xác minh |
| Việc đổi phiên bản formatter được thực hiện thế nào? | PR riêng, thay đổi cấu hình có chủ đích, review phạm vi diff |
| Có tự format khi lưu không? | Có thể bật sau khi IDE và CI dùng cùng quy tắc |
| Dòng kết thúc tệp và mã hóa? | UTF-8, line ending thống nhất bằng EditorConfig/Git policy |

Một repository đa nền tảng có thể chứa đồng thời .editorconfig, cấu hình Detekt, SwiftLint, analysis_options.yaml, Prettier và ESLint; từng tệp phục vụ một phần code. Không buộc một tool phải phân tích mọi ngôn ngữ.

### 8.2. Tránh xung đột formatter

Tình huống thường gặp: Android Studio format Kotlin theo kiểu A, Spotless dùng ktfmt theo kiểu B. Developer lưu tệp, CI format check báo sai; sửa rồi IDE lại đổi trở về A. Cách xử lý:

1. Chỉ định formatter chính cho Kotlin trong tài liệu nhóm.
2. Đồng bộ cấu hình IDE khi có khả năng hoặc tắt thao tác format gây khác biệt.
3. Tạo lệnh kiểm tra chỉ đọc ở local/CI.
4. Thử trên một file điển hình, bảo đảm chạy formatter hai lần cho kết quả không đổi.
5. Khóa phiên bản tool theo cơ chế build/dependency của dự án.

Tính ổn định này gọi là **idempotence của định dạng**: cùng đầu vào đã format, chạy lại không tạo diff. Ngoài ra cần kiểm tra toàn bộ toolchain không “đánh nhau” khi chạy lần lượt.

### 8.3. Generated code và tệp bên thứ ba

File sinh ra từ schema/API, database, protobuf, annotation processor hoặc plugin thường cần quy định riêng:

- Không chỉnh tay những file sẽ được sinh lại.
- Nếu formatter không làm hỏng output, có thể format theo cơ chế sinh mã thống nhất; nếu không, exclude rõ ràng.
- Code vendored/third-party không thuộc quyền kiểm soát của nhóm nên tránh áp quy tắc nội bộ gây diff lớn.
- Cấu hình ignore phải được review: exclude quá rộng có thể khiến mã nguồn chính bị bỏ qua.

## 9. Biến quy ước thành pipeline local và CI

### 9.1. Chu trình phản hồi nhiều tầng

~~~mermaid
flowchart TD
    A["Developer viết code"] --> B["IDE gợi ý lỗi và autoformat"]
    B --> C["Chạy format check / lint ở local"]
    C --> D["Type-check, build, unit tests"]
    D --> E["Mở pull request"]
    E --> F["CI chạy lại checks nhất quán"]
    F --> G{"Đạt chính sách chất lượng?"}
    G -- "Không" --> H["Sửa mã hoặc bổ sung ngoại lệ được review"]
    H --> C
    G -- "Có" --> I["Review hành vi, bảo mật và trải nghiệm"]
~~~

Mục tiêu là đưa phản hồi nhanh đến developer trước, rồi thực hiện kiểm tra độc lập trên CI để tránh bỏ sót. Một số công cụ có thể chạy song song trên CI; sơ đồ thể hiện quan hệ logic, không bắt buộc lịch thực thi tuần tự hoàn toàn.

### 9.2. Các giai đoạn hợp lý

| Giai đoạn | Phải kiểm tra | Đặc điểm |
|---|---|---|
| Khi lưu trong IDE | Format và cảnh báo tức thì | Nhanh, hỗ trợ sửa sớm; không thay chính sách CI |
| Trước commit/PR | Format check, lint, type-check cơ bản | Phản hồi nhanh và phù hợp tập tệp thay đổi |
| Trong CI | Cùng công cụ/phiên bản, build, phân tích tĩnh, unit tests | Kết quả chuẩn của nhóm, có log và trạng thái |
| Trước phát hành | Test tích hợp/UI, kiểm tra quyền, mạng, thiết bị và hiệu năng | Kiểm tra hành vi không thể suy ra từ mã tĩnh |
| Sau phát hành | Crash/ANR, hiệu năng, phản hồi và sự cố thực | Cung cấp dữ liệu để điều chỉnh quy tắc và test |

Ví dụ các lệnh CI **mang tính sơ đồ**, chỉ chọn phần đã tích hợp vào dự án:

~~~bash
# Android/Kotlin (nếu Gradle đã có task tương ứng):
./gradlew spotlessCheck
./gradlew detekt
./gradlew :app:lintDebug
./gradlew :app:testDebugUnitTest

# iOS/Swift (trên runner macOS, công cụ đã cài):
swiftformat --lint App Tests
swiftlint lint --strict

# Flutter/Dart:
dart format --output=none --set-exit-if-changed .
flutter analyze
flutter test

# React Native/TypeScript:
npx prettier --check .
npx eslint .
npx tsc --noEmit
~~~

Các lệnh thể hiện **những lựa chọn có thể sử dụng**, không phải khuyến nghị chạy cả bốn stack trong một repository. Với iOS, còn cần build/test bằng cấu hình xcodebuild hoặc giải pháp CI tương ứng. Nên đóng gói lệnh vào script trong dự án để local và CI dùng cùng cách gọi.

### 9.3. CI nên kiểm tra, không âm thầm viết lại mã

Một rủi ro khi CI chạy formatter ở chế độ sửa là pipeline có thể “thành công” trên mã đã bị thay đổi nhưng PR không chứa phần diff đó. Vì vậy:

- Lệnh local: **apply/fix/format** để lập trình viên chủ động cập nhật mã.
- Lệnh CI: **check/lint** báo lỗi nếu mã chưa đúng định dạng.
- Nếu cần bot tạo commit format, phải có quy trình riêng và người review nhìn được diff.

Cũng không nên cho CI bỏ qua exit code lỗi bằng cách thêm bước luôn trả thành công; khi đó chỉ số xanh không còn ý nghĩa.

### 9.4. Khóa phiên bản để kiểm tra tái lập được

Cùng một tệp có thể tạo cảnh báo khác nhau khi nâng phiên bản compiler, formatter, linter hoặc plugin. Nhóm nên ghi rõ:

- Kotlin compiler, Android Gradle Plugin, Gradle wrapper và phiên bản lint/Detekt/formatter.
- Xcode/Swift toolchain và phiên bản SwiftLint/SwiftFormat hoặc swift-format.
- Flutter/Dart SDK và version của flutter_lints.
- Node/package manager, TypeScript, ESLint, Prettier và lockfile.

Chính sách nâng cấp: nâng công cụ qua PR có mục đích, xem changelog, chạy kiểm tra trên mã mẫu và đánh giá cảnh báo mới. Không hạ mức bảo vệ chỉ để lấy build xanh nếu chưa hiểu tác động.

## 10. Đặt mức cảnh báo và quản lý nợ kỹ thuật

### 10.1. Phân biệt mức độ

| Loại phát hiện | Ví dụ | Cách xử lý đề xuất |
|---|---|---|
| **Lỗi chặn build** | Sai kiểu, build không được, cấu hình sai, nguy cơ nghiêm trọng đã xác minh | Chặn merge cho đến khi sửa hoặc có phương án được phê duyệt |
| **Quy tắc bắt buộc của nhóm** | Sai formatter, sử dụng API bị cấm theo policy | Fail CI theo phạm vi đã thống nhất |
| **Cảnh báo cần xem xét** | Hàm dài, lớp phức tạp, khả năng thiếu xử lý lỗi | Review, tạo việc sửa hoặc nâng cấp thành rule bắt buộc khi hợp lý |
| **Thông tin/gợi ý** | Rút gọn biểu thức, đổi cách trình bày | Sửa khi có giá trị, tránh cản trở công việc không cần thiết |
| **False positive** | Công cụ hiểu sai code sinh ra hoặc nhánh được bảo vệ | Ghi lý do và suppress thật hẹp, kèm điều kiện xem lại |

Không phải công cụ nào cũng dùng các tên severity giống nhau. CI cần ánh xạ mức cảnh báo sang quy tắc pass/fail rõ ràng.

### 10.2. Baseline cho dự án đã có nhiều cảnh báo

Khi đưa static analysis vào repository cũ, có thể xuất hiện hàng nghìn vấn đề. Cách triển khai thực tế:

1. Chạy công cụ và ghi nhận số cảnh báo hiện tại theo nhóm quy tắc.
2. Xác định vấn đề quan trọng cần sửa ngay (bảo mật, crash, mất dữ liệu).
3. Với cảnh báo cũ chưa xử lý kịp, tạo **baseline** nếu công cụ hỗ trợ, có người sở hữu và kế hoạch giảm dần.
4. Áp chính sách “mã mới không làm tăng lỗi” trong phạm vi đáng tin cậy; ưu tiên chặn lỗi mới quan trọng.
5. Dọn dần baseline theo từng feature hoặc đợt bảo trì.
6. Từ chối việc thêm baseline/suppression hàng loạt chỉ để làm PR xanh.

Baseline là cách quản lý nợ, không phải tuyên bố mã hiện tại không có lỗi. Khi tool thay phiên bản hoặc rule thay đổi, phải xem lại baseline để tránh che vấn đề mới.

### 10.3. Suppress có trách nhiệm

Chỉ chấp nhận ngoại lệ khi:

- Rule không áp dụng đúng bối cảnh hoặc false positive đã được xem xét.
- Có giải thích ngắn, mã issue khi cần và phạm vi nhỏ nhất có thể.
- Không làm tắt kiểm tra cho toàn repository vì một tệp riêng.
- Có thời điểm hoặc tác nhân kích hoạt việc đánh giá lại khi thay đổi mã/toolchain.

Mẫu chú thích minh họa:

~~~text
Rule bị suppress: <tên rule của công cụ>
Phạm vi: hàm/đoạn mã cụ thể
Lý do: false positive đã đối chiếu với test hoặc đặc thù API
Tham chiếu: issue hoặc tài liệu quyết định
Xem lại: khi nâng compiler/linter hoặc sửa luồng liên quan
~~~

Tên directive thực tế của Kotlin/Swift/Dart/TypeScript khác nhau; phải sử dụng đúng cú pháp công cụ và ghi lý do tại vị trí có thể tìm lại.

## 11. Review mã: những câu hỏi không formatter nào thay được

Reviewer nên dành thời gian cho hành vi và kiến trúc:

### 11.1. Logic nghiệp vụ và khả năng phục hồi

- Người dùng bấm Lưu rồi mất mạng: dữ liệu nào đã được xác nhận và đang lưu ở đâu?
- Khi API bị timeout, ứng dụng có gửi lại và tạo bản ghi trùng không?
- Nếu máy chủ trả xung đột, có ghi đè bản sửa cục bộ âm thầm không?
- Khi ứng dụng bị kết thúc, nội dung đã xác nhận còn nguyên không?
- Một lỗi lưu trữ có bị catch rồi bỏ qua khiến UI báo thành công giả không?

### 11.2. Quyền và bảo mật

- Quyền camera, ảnh hoặc vị trí được xin đúng lúc với giải thích phù hợp chưa?
- Quyền bị từ chối có khiến luồng bị kẹt hoặc làm mất biểu mẫu không?
- Token/dữ liệu nhạy cảm có bị log, đưa vào exception message hay crash report không?
- Dữ liệu ngoại tuyến được lưu ở nơi phù hợp và xử lý đúng khi đăng xuất chưa?

### 11.3. Concurrency, tài nguyên và vòng đời

- I/O, ảnh lớn hoặc tính toán nặng có gây nghẽn UI thread không?
- Coroutine/Task/subscription được hủy hoặc giải phóng đúng vòng đời chưa?
- Có polling nền không cần thiết làm hao pin không?
- Các ảnh trong danh sách có được resize/cache có giới hạn không?
- Lập lịch chạy nền có dựa trên API hệ điều hành và có xử lý trường hợp bị trì hoãn không?

### 11.4. Chất lượng thay đổi

- Tên kiểu/hàm giúp người mới hiểu ý định mà không phải mở nhiều tệp không?
- Có test cho đường lỗi chính, ranh giới dữ liệu và trạng thái chưa?
- Rule mới có gây cảnh báo nhiễu hoặc xung đột formatter khác không?
- Diff có thay đổi unrelated do autoformat diện rộng không?
- Có cập nhật tài liệu hoặc tiêu chí kiểm thử khi thay đổi hành vi người dùng không?

## 12. Thực hành: chuẩn hóa một ứng dụng kiểm kê Android/iOS

**Bối cảnh giả định:** nhóm có ứng dụng cho nhân viên kiểm kê, dùng Kotlin/Android và Swift/iOS. Ứng dụng tạo phiếu, lưu cục bộ, đính kèm ảnh và đồng bộ khi có mạng. Nhóm có ba vấn đề: mỗi thành viên format một kiểu, nhiều đoạn xử lý lỗi không nhất quán và CI chưa kiểm tra mã tĩnh. Chủ sản phẩm yêu cầu nâng chất lượng nhưng vẫn phải bảo toàn dữ liệu khi mất mạng.

### 12.1. Đề bài

1. Chọn **một formatter chính cho Kotlin** và **một formatter chính cho Swift**; giải thích cách tránh xung đột với IDE.
2. Viết năm quy tắc đặt tên/cấu trúc mã chung, sau đó nêu ba quy tắc riêng cho Android và ba quy tắc riêng cho iOS.
3. Chỉ ra vì sao hàm trong ví dụ sau không đủ để đáp ứng yêu cầu nghiệp vụ:

~~~kotlin
fun saveDraft(draft: InspectionDraft) {
    try {
        api.send(draft)
        println("Saved")
    } catch (e: Exception) {
        println("Saved")
    }
}
~~~

4. Thiết kế một pipeline có bước format check, lint, compiler/static analysis và test phù hợp; ghi rõ công cụ nào kiểm tra được điều gì.
5. Lập ma trận kiểm thử tối thiểu cho các tình huống: mất mạng khi lưu; server đã xử lý nhưng phản hồi bị mất; thiếu quyền camera; tiến trình app bị kết thúc; ảnh lớn gây áp lực RAM.
6. Lập kế hoạch áp dụng công cụ vào codebase cũ có nhiều cảnh báo mà không xóa bỏ hàng loạt cảnh báo.

### 12.2. Gợi ý tự đối chiếu

**Vấn đề của hàm saveDraft:**

- Chỉ gửi qua API, không bảo đảm ghi bền vững vào thiết bị; offline sẽ không lưu được phiếu.
- Cả hai nhánh đều in “Saved” khiến log và người dùng dễ bị hiểu sai.
- Catch Exception rộng, không phân biệt timeout với dữ liệu bị từ chối hoặc lỗi lập trình.
- Không có outbox/idempotency, không đảm bảo thử lại an toàn nếu phản hồi bị mất.
- Đoạn code chưa mô tả kết quả trả về cho UI và không có tiêu chí kiểm chứng dữ liệu sau khởi động lại.

Một hướng thiết kế khác là repository có phương thức ghi cục bộ và outbox nhất quán, trả về kết quả có ngữ nghĩa rõ; bộ đồng bộ xử lý gửi, retry và trạng thái được server xác nhận. Khi đó formatter sửa cách trình bày, linter cảnh báo mẫu mã rủi ro, còn kiểm thử tích hợp phải chứng minh dữ liệu an toàn và không gửi trùng.

Ví dụ một hợp đồng Kotlin đơn giản:

~~~kotlin
sealed interface LocalSaveResult {
    data object SavedLocally : LocalSaveResult
    data class Failed(val reason: String) : LocalSaveResult
}

interface InspectionRepository {
    suspend fun saveDraftLocally(
        draft: InspectionDraft,
    ): LocalSaveResult
}
~~~

Hợp đồng này chỉ là **một phần của thiết kế**; việc triển khai phải lưu dữ liệu bền vững, xử lý lỗi và outbox phù hợp. Tránh suy ra “đã đồng bộ” từ SavedLocally.

**Ma trận kiểm chứng tham khảo:**

| Kịch bản | Kiểm tra tĩnh hỗ trợ | Bằng chứng runtime vẫn cần |
|---|---|---|
| Mất mạng khi lưu | Kiểm tra lỗi kiểu/cấu trúc và quy tắc xử lý exception | Phiếu tồn tại cục bộ, UI ghi đúng trạng thái |
| Mất phản hồi sau khi server xử lý | Review hợp đồng idempotency và retry | API/integration test không tạo phiếu trùng |
| Từ chối quyền camera | Android Lint/Swift review về sử dụng API quyền | Thử trên Android/iOS thật, giữ biểu mẫu và đường quay lại |
| Hệ điều hành kết thúc tiến trình | Review lifetime/task management | Khởi động lại vẫn đọc được dữ liệu đã lưu |
| Danh sách ảnh lớn | Cảnh báo hiệu năng theo API khi có rule phù hợp | Đo RAM, khung hình, thời gian cuộn trên máy mục tiêu |

**Kế hoạch chuẩn hóa hợp lý:** khóa phiên bản công cụ → format mẫu một phạm vi nhỏ → bật kiểm tra trong CI → xử lý lỗi nghiêm trọng trước → tạo baseline có giải thích cho nợ cũ → kiểm soát mã mới → giảm baseline dần. Bản PR chỉ đổi format nên tách khỏi PR sửa logic nếu có thể để reviewer dễ nhận ra thay đổi hành vi.

## 13. Checklist đưa vào dự án

### 13.1. Chính sách mã

- [ ] Có style guide ngắn, mô tả tên, tệp, cấu trúc, lỗi, concurrency, logging và resource.
- [ ] Một formatter chính được chỉ định cho từng ngôn ngữ và không xung đột với IDE.
- [ ] Các lựa chọn phiên bản/định dạng được lưu bằng cấu hình có kiểm soát phiên bản.
- [ ] Mã sinh ra, vendor và build output có chính sách rõ.
- [ ] Quy ước riêng cho Android và iOS được ghi ngoài quy ước chung về nghiệp vụ.
- [ ] Việc cập nhật trạng thái, quyền truy cập và dữ liệu ngoại tuyến có nguyên tắc rõ.

### 13.2. Kiểm tra tự động

- [ ] Developer biết lệnh **sửa format** và lệnh **kiểm tra format** khác nhau.
- [ ] Local và CI dùng cùng phiên bản công cụ hoặc cơ chế cố định tương đương.
- [ ] Có lint/static analysis phù hợp ngôn ngữ, compiler và SDK Android/iOS.
- [ ] CI không âm thầm sửa code để rồi báo thành công trên tệp khác với PR.
- [ ] Cảnh báo chặn build, cảnh báo tham khảo, baseline và suppress có chính sách rõ.
- [ ] Build và unit/integration tests vẫn chạy; static analysis không bị xem là thay thế test.

### 13.3. Đánh giá trên thiết bị

- [ ] Đã thử mất mạng, retry, phục hồi sau kết thúc tiến trình và quyền bị từ chối.
- [ ] Có kiểm tra hiệu năng/memory với ảnh và dữ liệu đại diện cho thiết bị mục tiêu.
- [ ] Có kiểm tra luồng Android và iOS riêng khi hệ điều hành có hành vi khác.
- [ ] Các phát hiện quan trọng từ review/test được chuyển thành rule hoặc bài kiểm tra tự động nếu khả thi.
- [ ] Nội dung cảnh báo, logging và bằng chứng test không làm lộ dữ liệu nhạy cảm.

**Thông điệp chính:** quy ước mã làm rõ cách nhóm viết và đọc chương trình; formatter biến quy tắc trình bày thành thao tác lặp lại được; linter và static analysis phát hiện sớm một phần vấn đề; compiler và test kiểm chứng thêm khả năng xây dựng và hành vi. Với ứng dụng di động, chất lượng thật chỉ được xác nhận khi các lớp này phối hợp với review và kiểm thử trên Android/iOS trong điều kiện màn hình, kết nối, pin, tài nguyên và vòng đời thực tế.
