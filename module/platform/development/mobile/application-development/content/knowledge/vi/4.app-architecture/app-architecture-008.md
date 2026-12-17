# Quản lý lỗi và chuyển lỗi kỹ thuật thành trạng thái người dùng

## Mục tiêu và bối cảnh

Trong một ứng dụng di động, lỗi có thể đến từ rất nhiều nơi: kết nối Internet gián đoạn, API trả mã HTTP không mong muốn, phiên đăng nhập hết hạn, cơ sở dữ liệu trên thiết bị không ghi được, người dùng từ chối quyền, hay hệ điều hành dừng tác vụ nền. Nếu màn hình chỉ hiển thị nguyên văn exception hoặc luôn báo “Có lỗi xảy ra”, người dùng sẽ không biết dữ liệu đã được lưu chưa, cần làm gì tiếp hoặc có nguy cơ mất công việc hay không.

Bài học thuộc chương **Kiến trúc ứng dụng** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS; làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đồng thời đánh giá khi nào nên dùng công nghệ đa nền tảng. Trọng tâm là xây dựng đường đi từ **sự cố kỹ thuật → ý nghĩa nghiệp vụ → trạng thái và thông điệp phù hợp cho người dùng**, có thể kiểm thử và vận hành.

Sau bài học, người học có thể:

- Phân biệt lỗi xác thực, phân quyền, nghiệp vụ, mạng, lưu trữ, quyền thiết bị, xung đột dữ liệu và hủy thao tác.
- Thiết kế hợp đồng lỗi có cấu trúc giữa Data, Domain và Presentation, không rò rỉ exception của SDK ra giao diện.
- Biến lỗi thành trạng thái màn hình đúng với kết quả thực tế: chưa lưu, đã lưu cục bộ, đang chờ đồng bộ, cần đăng nhập lại hoặc có xung đột.
- Đặt chính sách thử lại, tự phục hồi, yêu cầu người dùng can thiệp và xử lý tác vụ nền một cách an toàn.
- Thiết kế thông điệp lỗi dễ hiểu, có thể truy cập, bảo vệ dữ liệu nhạy cảm và có đủ tín hiệu để chẩn đoán.
- Kiểm thử luồng lỗi trên Android/iOS ở cả mức logic, tích hợp và thiết bị thật.

## 1. Lỗi kỹ thuật và trải nghiệm người dùng là hai khái niệm khác nhau

Xét ứng dụng **Việc Hôm Nay**, cho phép tạo và hoàn thành công việc ngay cả khi không có mạng; dữ liệu được ghi vào cơ sở dữ liệu trên điện thoại rồi đồng bộ với máy chủ khi có điều kiện. Ứng dụng còn hỗ trợ nhắc việc khi người dùng cho phép thông báo.

Người dùng bấm **Lưu** khi đang ngoại tuyến. Hai cách triển khai có thể cho ra hai trải nghiệm đối lập:

- Ứng dụng lưu thành công vào thiết bị rồi gọi API thất bại. Nếu hiện “Không lưu được”, thông báo **sai thực tế**, khiến người dùng có thể tạo lại một công việc trùng.
- Ứng dụng gọi API trước, chưa ghi gì cục bộ và yêu cầu thất bại. Nếu hiện “Đã lưu”, thông báo cũng **sai thực tế**, có thể làm mất dữ liệu của người dùng.

Thông báo đúng phải căn cứ vào **điều đã thực sự xảy ra**, không chỉ vào mã lỗi cuối cùng:

| Kết quả đã xảy ra | Ý nghĩa đối với người dùng | Trạng thái hợp lý |
|---|---|---|
| Ghi dữ liệu cục bộ thất bại | Công việc chưa được lưu | Hiển thị lỗi gần thao tác Lưu, giữ nội dung nhập và cho thử lại |
| Ghi cục bộ thành công, chưa có kết nối | Công việc đã lưu trên thiết bị | Hiển thị công việc và dấu hiệu **Chờ đồng bộ**; không ép tạo lại |
| Ghi cục bộ thành công, máy chủ trả lỗi tạm thời | Công việc còn trên thiết bị, chưa xác nhận từ máy chủ | Giữ công việc, tự thử lại khi phù hợp; cho xem tình trạng đồng bộ |
| Máy chủ xác nhận thao tác | Công việc đã được đồng bộ | Cập nhật trạng thái **Đã đồng bộ** |
| Máy chủ phát hiện thay đổi xung đột | Dữ liệu cần chính sách hòa giải | Hiển thị **Cần xử lý xung đột** nếu không thể tự giải quyết an toàn |
| Phiên đăng nhập không còn hợp lệ | Dữ liệu cục bộ có thể còn, nhưng không được đồng bộ vào tài khoản | Yêu cầu xác thực lại đúng tài khoản; tránh gửi dữ liệu sang tài khoản khác |

**Bài học cốt lõi:** mã HTTP, exception SQL hoặc thông báo từ SDK chỉ mô tả *cơ chế hỏng*. Giao diện phải diễn đạt **mức ảnh hưởng đến tác vụ**, **dữ liệu đã an toàn đến đâu** và **hành động tiếp theo**.

## 2. Phân loại lỗi từ các tầng của ứng dụng

### 2.1. Phân loại theo nguồn gốc và khả năng khôi phục

| Nhóm lỗi | Ví dụ kỹ thuật | Ý nghĩa nghiệp vụ có thể có | Có nên tự thử lại? |
|---|---|---|---|
| **Kiểm tra đầu vào** | Tiêu đề chỉ có khoảng trắng, trường bắt buộc trống | Người dùng cần sửa dữ liệu | Không; đợi sửa dữ liệu |
| **Kết nối/vận chuyển** | Không kết nối được, DNS lỗi, timeout, mạng đổi giữa yêu cầu | Chưa biết yêu cầu có tới máy chủ hay không | Có điều kiện; phải xử lý gửi lặp an toàn |
| **Xác thực** | API phản hồi `401 Unauthorized` | Cần làm mới phiên hoặc đăng nhập lại | Chỉ thử cơ chế refresh có giới hạn và hợp lệ |
| **Phân quyền** | API phản hồi `403 Forbidden` | Tài khoản không có quyền thực hiện | Không tự gửi lại vô hạn |
| **Không tìm thấy** | `404 Not Found` khi truy vấn bản ghi đã xóa | Dữ liệu trên màn hình có thể đã cũ | Làm mới hoặc thông báo đối tượng không còn |
| **Xung đột** | `409 Conflict`, hoặc lỗi version tương đương | Cùng bản ghi đã thay đổi ở nơi khác | Chỉ thử lại sau khi kiểm tra chính sách xung đột |
| **Dữ liệu không hợp lệ phía server** | `400`/`422` tùy hợp đồng API | Cần sửa trường hoặc yêu cầu không còn hợp lệ | Không lặp lại nguyên yêu cầu |
| **Giới hạn tần suất** | `429 Too Many Requests` | Dịch vụ đang giới hạn nhịp gọi | Có điều kiện, tôn trọng thời gian chờ hợp lệ |
| **Sự cố máy chủ** | `500`, `502`, `503`, `504` | Dịch vụ tạm thời không đáp ứng | Có điều kiện; hạn chế số lần và tải phát sinh |
| **Lưu trữ thiết bị** | Hết dung lượng, DB hỏng, lỗi migration | Có thể không lưu hoặc không đọc được dữ liệu | Tùy nguyên nhân; không tự xóa dữ liệu người dùng |
| **Quyền hệ điều hành** | Từ chối camera, vị trí, thông báo | Tính năng cần quyền không hoạt động | Không gọi lại liên tục; cung cấp cách tiếp tục hợp lệ |
| **Tích hợp SDK/plugin** | API không hỗ trợ, plugin báo lỗi nền tảng | Tính năng không khả dụng trên môi trường đang dùng | Thường cần phương án thay thế hoặc cập nhật ứng dụng |
| **Hủy thao tác** | Coroutine/task bị hủy khi đổi màn hình | Có thể là hành vi vòng đời bình thường | Không tự coi là lỗi cần cảnh báo |
| **Không xác định** | Exception chưa có ánh xạ | Chưa đủ dữ kiện để xác định nguyên nhân | Không mặc định cho thử lại liên tục |

Mã HTTP chỉ là **tín hiệu đầu vào**, không phải thông điệp người dùng cuối cùng. Cùng `404` có thể có ý nghĩa khác nhau khi xem một công việc vừa bị xóa, khi tìm tài nguyên tùy chọn hoặc khi endpoint của ứng dụng bị cấu hình sai. Cần xét **thao tác đang thực hiện, hợp đồng API và trạng thái cục bộ**.

Lỗi kết nối cũng chưa chắc đồng nghĩa điện thoại hoàn toàn ngoại tuyến. Hệ điều hành có thể báo có mạng nhưng DNS, TLS hoặc máy chủ vẫn gặp vấn đề. Khi chưa chắc nguyên nhân, hãy dùng câu như “Chưa kết nối được với dịch vụ” thay vì khẳng định “Bạn đã tắt Wi-Fi”.

### 2.2. Phân loại theo khả năng hành động

Một cách có ích khác là phân theo *ai có thể khắc phục*:

1. **Người dùng sửa được ngay:** nhập thông tin còn thiếu, chọn lại ảnh, đăng nhập, cấp quyền nếu họ muốn.
2. **Ứng dụng có thể tự phục hồi:** thử đồng bộ lại sau lỗi mạng tạm thời, refresh phiên còn hợp lệ, khôi phục dữ liệu đã lưu.
3. **Cần con người giải quyết xung đột:** chọn phiên bản dữ liệu đúng hoặc đồng ý hợp nhất.
4. **Cần nhà phát triển/vận hành sửa:** lỗi server, hỏng migration, lỗi SDK hoặc cấu hình sai.
5. **Không phải lỗi:** người dùng hủy thao tác, điều hướng làm hủy tải dữ liệu không còn cần thiết.

Hai cách phân loại này không thay thế nhau. Một lỗi mạng là lỗi kỹ thuật từ tầng Data nhưng hành động đúng có thể là **giữ công việc ở trạng thái chờ**; một lỗi quyền camera là lỗi từ nền tảng nhưng màn hình chỉ cần mở đường nhập mã thủ công.

## 3. Luồng truyền và chuyển đổi lỗi qua kiến trúc

```mermaid
flowchart TB
    A["Android/iOS SDK, HTTP, DB, plugin"] --> B["Data source / platform adapter"]
    B --> C["Lỗi kỹ thuật có ngữ cảnh"]
    C --> D["Repository: chuyển thành lỗi ứng dụng"]
    D --> E["Use case: xác định tác động nghiệp vụ"]
    E --> F["ViewModel / state holder"]
    F --> G["UI state, thông điệp, hành động"]
    G --> H["Người dùng: biết điều đã xảy ra và cần làm gì"]
    C -. "mã sự kiện và ngữ cảnh đã khử dữ liệu nhạy cảm" .-> I["Logging / monitoring"]
```

| Ranh giới | Trách nhiệm chính | Không nên làm |
|---|---|---|
| **Data source / adapter** | Gọi HTTP, truy cập database/Keychain/Keystore, xin quyền; nắm exception hoặc mã lỗi nguyên gốc | Tạo câu thông báo tiếng Việt hoặc yêu cầu UI điều hướng |
| **Repository** | Ánh xạ lỗi nguồn dữ liệu thành kiểu ổn định; phân biệt lỗi đọc, ghi, đồng bộ; bảo toàn transaction | Đưa `SQLException`, HTTP client exception hoặc Android `Context` lên domain |
| **Domain/use case** | Kiểm tra bất biến; hiểu dữ liệu đã commit chưa, có xung đột không, cần xác thực lại không | Quyết định màu toast, nội dung chuỗi trên màn hình |
| **Presentation/ViewModel** | Chuyển kết quả nghiệp vụ thành screen state, thông điệp, nút thử lại, chuyển màn hình | Suy luận nghiệp vụ từ chuỗi exception |
| **View** | Render trạng thái, thông báo dễ hiểu và hành động có thể thực hiện | Tự đọc raw exception, tự gửi lại API hay ghi dữ liệu |
| **Monitoring** | Nhận mã lỗi ổn định, ngữ cảnh cần thiết và tín hiệu vận hành | Thu thập token, mật khẩu, nội dung cá nhân hoặc log nguyên văn tùy tiện |

**Lưu ý:** đây là sự phân chia **trách nhiệm**, không bắt buộc ứng dụng nào cũng phải có một lớp riêng cho mỗi hàng. Ứng dụng nhỏ có thể kết hợp use case và repository interface nếu vẫn giữ được hợp đồng và khả năng kiểm thử.

### 3.1. Tại sao không truyền trực tiếp exception đến UI?

Ví dụ `SQLiteFullException` (Android) và một lỗi ghi từ Core Data/SQLite (iOS) có thể cùng mang ý nghĩa “Không đủ dung lượng để lưu thay đổi”. UI không cần biết engine lưu trữ để chọn lời nhắc “Bộ nhớ thiết bị gần đầy. Giải phóng dung lượng rồi thử lại”. Tương tự, `401` từ một HTTP client cụ thể phải được chuyển thành trạng thái **SessionExpired** thay vì để ViewModel so sánh string `"401"`.

Nếu truyền exception xuyên suốt, mỗi lần thay SDK, framework hoặc database có thể làm thay đổi nhiều màn hình. Hợp đồng lỗi riêng cho ứng dụng giúp **thay cơ chế mà giữ nguyên ý nghĩa**.

### 3.2. Cấu trúc lỗi có thể kiểm thử

Một mô hình minh họa:

```text
AppFailure
  code: mã ổn định nội bộ
  kind: Validation | Authentication | Authorization | Network
        | RateLimited | Conflict | LocalStorage | Permission
        | ServiceUnavailable | Unsupported | Unknown
  retryPolicy: Never | AfterUserAction | AutomaticWithBackoff
  operation: CreateTask | SyncTasks | LoadTasks | EnableReminder
  correlationId?: mã đối chiếu đã được chuẩn hóa
```

Không nhất thiết mọi đối tượng lỗi đều phải có đủ trường. **Mã lỗi ổn định** giúp test và quan sát; UI chọn thông điệp theo **loại lỗi cùng thao tác**. Không đặt `Throwable.message` làm mã hoặc thông điệp vì nó có thể thay đổi theo thư viện, hệ điều hành và ngôn ngữ.

## 4. Thiết kế hợp đồng kết quả theo nghiệp vụ

### 4.1. Đưa thông tin quan trọng vào kiểu kết quả

Một use case `CreateTask` có thể có các kết quả:

```text
CreateTaskResult
  CreatedLocally(taskId, syncState = Pending)
  InvalidTitle
  StorageUnavailable
  AccountUnavailable
```

Như vậy màn hình có thể phân biệt **đã lưu nhưng chưa đồng bộ** với **chưa lưu**. Khi repository trả `CreatedLocally`, hậu điều kiện phải là dữ liệu đã được commit vào lưu trữ bền vững. Nếu chỉ thêm vào danh sách trong RAM mà chưa ghi xong, đó chưa phải `CreatedLocally`.

Ví dụ Kotlin **minh họa kiến trúc**, không phụ thuộc một cơ sở dữ liệu cụ thể:

```kotlin
sealed interface CreateTaskResult {
    data class SavedLocally(val id: String) : CreateTaskResult
    data object InvalidTitle : CreateTaskResult
    data object DeviceStorageFull : CreateTaskResult
    data object StorageFailed : CreateTaskResult
}

interface TaskRepository {
    // Chỉ trả về thành công sau khi Task và outbox cùng được commit.
    suspend fun saveLocally(title: String): SaveLocalResult
}

sealed interface SaveLocalResult {
    data class Saved(val id: String) : SaveLocalResult
    data object NoSpace : SaveLocalResult
    data object Failed : SaveLocalResult
}

class CreateTask(private val repository: TaskRepository) {
    suspend operator fun invoke(rawTitle: String): CreateTaskResult {
        val title = rawTitle.trim()
        if (title.isEmpty()) return CreateTaskResult.InvalidTitle

        return when (val saved = repository.saveLocally(title)) {
            is SaveLocalResult.Saved -> CreateTaskResult.SavedLocally(saved.id)
            SaveLocalResult.NoSpace -> CreateTaskResult.DeviceStorageFull
            SaveLocalResult.Failed -> CreateTaskResult.StorageFailed
        }
    }
}
```

**Hợp đồng trên cố ý không có “lỗi mạng”** vì việc tạo công việc cục bộ không phụ thuộc mạng. Lỗi mạng thuộc luồng đồng bộ riêng. Nếu thiết kế sản phẩm yêu cầu server xác nhận trước khi lưu, hợp đồng kết quả phải thay đổi theo yêu cầu đó; không cố áp mô hình offline-first lên mọi chức năng.

### 4.2. Phân biệt exception, kết quả kỳ vọng và cancellation

- **Kết quả nghiệp vụ dự kiến** như dữ liệu nhập không hợp lệ hoặc xung đột phiên bản nên được biểu diễn thành kiểu kết quả rõ ràng.
- **Lỗi hạ tầng có thể dự kiến** như hết dung lượng có thể được repository chuyển thành `LocalWriteFailure` hoặc `NoSpace`.
- **Lỗi lập trình/bất biến bị phá vỡ** cần được ghi nhận và sửa; không nên âm thầm biến thành “mất Internet”.
- **Hủy bất đồng bộ** thường là tín hiệu kiểm soát luồng khi màn hình bị hủy hoặc thao tác không còn cần. Với Kotlin coroutines, phải truyền tiếp `CancellationException`; với Swift concurrency, cần xử lý `CancellationError` theo ý nghĩa hủy.

Ví dụ nguyên tắc trong Kotlin:

```kotlin
suspend fun guardedWrite(block: suspend () -> SaveLocalResult): SaveLocalResult {
    return try {
        block()
    } catch (cancel: kotlinx.coroutines.CancellationException) {
        throw cancel // Không báo "Không lưu được" vì chỉ có tín hiệu hủy.
    } catch (error: KnownStorageException) {
        // Kiểu KnownStorageException đại diện cho lỗi đã được adapter chuẩn hóa.
        if (error.isOutOfSpace) SaveLocalResult.NoSpace
        else SaveLocalResult.Failed
    }
}
```

`KnownStorageException` là **kiểu minh họa**, ứng dụng thực phải định nghĩa hoặc thay bằng phân loại của adapter. Không bắt mọi `Exception` rồi gán thành `NoNetwork`; cần phân loại kỹ thuật đúng và vẫn bảo toàn các lỗi nghiêm trọng để chẩn đoán.

## 5. Ánh xạ lỗi thành trạng thái màn hình

### 5.1. State mô tả tình trạng hiện tại, không chỉ một câu thông báo

Một màn hình danh sách công việc có thể cần hai chiều trạng thái độc lập:

- **Tình trạng dữ liệu đang hiển thị:** `Loading`, `Empty`, `Content`, `LoadFailed`.
- **Tình trạng đồng bộ của dữ liệu đã có:** `Synced`, `Pending`, `Retrying`, `NeedsSignIn`, `Conflict`, `SyncBlocked`.

Không nên biến toàn bộ màn hình thành `Error` chỉ vì một lần đồng bộ nền thất bại trong khi dữ liệu cục bộ vẫn đọc được. Ví dụ:

```text
TaskScreenState {
  content: Content(tasks = [...]),
  saveAction: Idle,
  sync: Pending(count = 3),
  notice: "Đã lưu trên thiết bị. Sẽ đồng bộ khi có kết nối.",
}
```

Ngược lại, nếu mở màn hình nhưng **không đọc được database**, trạng thái `LoadFailed` là hợp lý, vì UI chưa có dữ liệu để hiển thị. Nếu có cache hiển thị được nhưng cập nhật từ server thất bại, UI có thể tiếp tục hiển thị dữ liệu cũ và nói rõ độ mới của dữ liệu khi điều đó quan trọng.

### 5.2. Biểu diễn luồng thao tác bằng sơ đồ trạng thái

```mermaid
stateDiagram-v2
    [*] --> Editing
    Editing --> SavingLocal: Người dùng bấm Lưu
    SavingLocal --> InvalidInput: Sai quy tắc
    InvalidInput --> Editing: Sửa dữ liệu
    SavingLocal --> SaveFailed: Commit cục bộ thất bại
    SaveFailed --> Editing: Sửa / Thử lại
    SavingLocal --> PendingSync: Commit cục bộ thành công
    PendingSync --> Syncing: Có điều kiện đồng bộ
    Syncing --> Synced: Máy chủ xác nhận
    Syncing --> PendingSync: Lỗi tạm thời
    Syncing --> NeedsSignIn: Phiên không hợp lệ
    Syncing --> Conflict: Dữ liệu xung đột
    NeedsSignIn --> PendingSync: Xác thực lại tài khoản phù hợp
    Conflict --> PendingSync: Giải quyết và tạo thao tác mới hợp lệ
    Synced --> [*]
```

Trong sơ đồ, việc “bấm Lưu” không đồng nghĩa đã đồng bộ. Lưu cục bộ thành công là mốc bảo vệ dữ liệu; đồng bộ thành công là mốc xác nhận dữ liệu ở server. Nếu quá trình đồng bộ bị hệ điều hành hoãn, trạng thái `PendingSync` vẫn có thể tồn tại lâu mà **không được coi là mất dữ liệu**.

### 5.3. Trạng thái lâu dài và sự kiện một lần

**State** phù hợp cho thông tin cần tồn tại khi vẽ lại hoặc xoay màn hình: danh sách, cảnh báo chưa đồng bộ, trường nhập không hợp lệ, xung đột cần giải quyết. **Effect/event** phù hợp cho thao tác một lần như điều hướng sau lưu hoặc hiển thị snackbar xác nhận, nếu framework cung cấp cơ chế tiêu thụ đáng tin cậy.

Nếu ViewModel giữ `showToast = true` mãi trong state, thay đổi cấu hình có thể khiến toast lặp lại. Nếu chỉ dùng toast để báo “Chưa lưu được”, người dùng có thể bỏ lỡ lỗi. Lỗi ảnh hưởng dữ liệu nên được thể hiện trong trạng thái có thể xem lại.

### 5.4. Chọn hành động tương ứng với loại lỗi

| Trường hợp | Thông điệp dễ hiểu | Hành động giao diện |
|---|---|---|
| Tiêu đề rỗng | “Nhập tên công việc.” | Tập trung vào trường, giữ nội dung đang có |
| Hết dung lượng, chưa lưu | “Không thể lưu vì bộ nhớ thiết bị không đủ. Giải phóng dung lượng rồi thử lại.” | **Thử lưu lại** sau khi người dùng xử lý |
| Đã lưu cục bộ, chưa có mạng | “Đã lưu trên thiết bị. Công việc sẽ đồng bộ khi có kết nối.” | Xem công việc; hiển thị trạng thái **Chờ đồng bộ** |
| API tạm thời không phản hồi | “Chưa đồng bộ được. Công việc vẫn an toàn trên thiết bị.” | Tự thử lại khi hợp lệ; nút **Thử đồng bộ** nếu có ích |
| Phiên hết hạn | “Bạn cần đăng nhập lại để tiếp tục đồng bộ.” | **Đăng nhập lại**; giữ thao tác chờ đúng tài khoản |
| Không có quyền chỉnh sửa | “Tài khoản này không có quyền chỉnh sửa công việc.” | Quay lại hoặc liên hệ người quản lý nếu phù hợp |
| Dữ liệu xung đột | “Công việc đã được cập nhật trên thiết bị khác.” | **Xem khác biệt** / chọn cách giải quyết |
| Quyền thông báo bị từ chối | “Chưa bật được nhắc việc vì ứng dụng chưa có quyền thông báo.” | Tiếp tục dùng việc thường; tùy tình huống mở hướng dẫn cài đặt |
| Không đọc được danh sách | “Chưa tải được danh sách công việc.” | **Thử lại**; nếu có dữ liệu cũ đáng tin, hiển thị rõ trạng thái |
| Người dùng hủy thao tác | Không nhất thiết hiện lỗi | Trở về màn hình phù hợp; bảo toàn dữ liệu đã commit |

Các câu trên là **mẫu nội dung UX**, cần kiểm tra lại theo khả năng thật của sản phẩm. Không nói “sẽ tự động đồng bộ ngay sau khi có mạng” nếu hệ điều hành có thể trì hoãn tác vụ nền; nên dùng “sẽ thử đồng bộ khi có kết nối và ứng dụng được phép chạy”.

## 6. Thông điệp lỗi tốt: đúng, rõ, có thể hành động

Một thông điệp tốt trả lời ba câu hỏi theo mức độ phù hợp:

1. **Điều gì không hoàn thành?** “Chưa lưu được công việc”.
2. **Dữ liệu đang ở tình trạng nào?** “Nội dung bạn nhập vẫn ở đây” hoặc “Công việc đã lưu trên thiết bị”.
3. **Người dùng nên làm gì?** “Thử lại”, “Đăng nhập”, “Giải phóng dung lượng”, “Xem xung đột”.

Không nhất thiết hiển thị nguyên nhân quá chi tiết nếu không thể xác định chắc. Cần tránh câu “Không có Internet” cho mọi lỗi HTTP và tránh “Hệ thống bận” khi chính yêu cầu bị từ chối vì không có quyền.

### 6.1. Vị trí hiển thị thông điệp

| Hình thức | Khi phù hợp | Khi không nên dùng |
|---|---|---|
| **Lỗi tại trường nhập** | Nội dung sai định dạng, thiếu dữ liệu | Lỗi backend toàn hệ thống |
| **Banner trong màn hình** | Mạng gián đoạn, đang chờ đồng bộ, dữ liệu cũ | Lỗi rất nhỏ không ảnh hưởng tác vụ |
| **Trạng thái trống/lỗi toàn màn hình** | Không có dữ liệu để hiển thị và không tải được | Dữ liệu cục bộ vẫn đầy đủ, chỉ đồng bộ thất bại |
| **Snackbar/toast** | Xác nhận ngắn, lỗi có tác động nhỏ và không cần lưu lại | Mất dữ liệu, xung đột hoặc hành động quan trọng |
| **Dialog** | Quyết định cần người dùng xác nhận như giải quyết xung đột hoặc xóa thay đổi | Mỗi lỗi mạng tạm thời |
| **Trung tâm trạng thái đồng bộ** | Có nhiều thay đổi pending hoặc cần phân loại sự cố | Chỉ một màn hình rất nhỏ, không có dữ liệu chờ |

**Khả năng truy cập:** thông báo cần đọc được bằng trình đọc màn hình, có thứ tự focus hợp lý và không chỉ dựa vào biểu tượng/màu sắc. Trên Android, có thể dùng cơ chế thông báo nội dung và semantic phù hợp với Compose/View; trên iOS, sử dụng semantics/accessibility phù hợp SwiftUI/UIKit. Không tự động chuyển focus liên tục theo mỗi lần retry vì làm gián đoạn người dùng.

**Bản địa hóa:** chuỗi UI thuộc presentation/resource localization; không nối raw exception vào chuỗi tiếng Việt. Kiểm tra độ dài bản dịch, ngày giờ, số lượng, nút thử lại và biểu đạt dễ hiểu với người không có nền tảng kỹ thuật.

## 7. Chính sách retry, đồng bộ và idempotency

### 7.1. Retry chỉ có ích với lỗi phù hợp

Một số lỗi có thể tự phục hồi, như timeout hoặc dịch vụ tạm gián đoạn. Nhiều lỗi khác không thể sửa bằng cách gửi lại y hệt: `403` phân quyền, `422` dữ liệu sai, không đủ dung lượng hoặc xung đột phiên bản cần quyết định mới.

Phân loại:

| Nhóm | Chính sách | Lý do |
|---|---|---|
| Lỗi mạng tạm thời, `503` | Retry có giới hạn, độ trễ tăng dần và có thể thêm jitter | Tránh dồn tải khi dịch vụ phục hồi |
| `429` | Tôn trọng chỉ dẫn `Retry-After` hợp lệ và giới hạn tốc độ | Tránh tiếp tục bị chặn |
| `401` | Làm mới phiên nếu hợp lệ, tối đa theo chính sách; nếu thất bại yêu cầu đăng nhập | Không lặp vô hạn hoặc âm thầm dùng sai tài khoản |
| `403`, kiểm tra đầu vào lỗi | Không tự retry | Cần thay quyền hoặc dữ liệu |
| `409`/conflict | Dừng retry mù; lấy trạng thái mới và áp dụng quy tắc hợp nhất/giải quyết | Tránh ghi đè dữ liệu người khác |
| Hết dung lượng, database lỗi | Không retry dồn dập; yêu cầu xử lý nguyên nhân | Có thể làm ứng dụng chậm hoặc hỏng thêm |
| Hủy do vòng đời | Không bật toast lỗi; xem tác vụ có cần giữ ở outbox hay không | Hủy là một phần kiểm soát luồng |

Ví dụ cơ chế exponential backoff:

```text
delay = min(baseDelay * 2^attempt, maxDelay)
delay = delay + randomJitter
if retryAfterIsValid: respectServerDelay()
if attemptExceedsLimit: keepPendingAndSurfaceAppropriateState()
```

Đây là **giả mã chính sách**, không phải đoạn mã có thể chép chạy ngay. Cần giới hạn tổng số lần, thời gian và tải; không gửi tiếp khi cần xác thực lại. Nếu công việc được lên lịch bởi hệ điều hành, ưu tiên các cơ chế retry tích hợp phù hợp và tránh tự tạo vòng lặp liên tục trong nền.

### 7.2. Vì sao gửi lại có thể tạo dữ liệu trùng?

Thứ tự có thể xảy ra:

```mermaid
sequenceDiagram
    participant C as Ứng dụng
    participant S as Máy chủ
    C->>S: CREATE_TASK(operationId=op-42)
    S->>S: Lưu thành công
    S--xC: Phản hồi bị mất do mạng
    Note over C: Client chưa thấy xác nhận
    C->>S: Gửi lại CREATE_TASK(op-42)
    S->>S: Nhận biết op-42 đã xử lý
    S-->>C: Trả trạng thái/kết quả đã xác nhận
```

Nếu client tạo **một ID thao tác mới** khi gửi lại, server có thể tạo hai công việc. Vì vậy:

- Repository ghi **Task và thao tác outbox trong cùng một giao dịch cục bộ**.
- Mỗi thao tác có `operationId` ổn định qua các lần retry.
- Backend cần thực thi tính **idempotent** theo tài khoản và mã thao tác, có quy tắc lưu kết quả, thời hạn và xử lý cùng mã với payload khác.
- Client chỉ xóa/đánh dấu outbox đã hoàn tất khi có bằng chứng đủ mạnh rằng server đã chấp nhận thao tác.

Không thể giải quyết duplicate chỉ bằng nút “chống bấm hai lần” ở UI; mạng và chạy nền vẫn có thể gửi lại ngay cả khi người dùng bấm đúng một lần.

### 7.3. Xử lý xung đột dữ liệu

Khi hai thiết bị cùng sửa một công việc, backend có thể từ chối bản cập nhật dựa trên `version` hoặc điều kiện tương đương. Repository ánh xạ phản hồi thành `Conflict` có dữ liệu cần thiết để so sánh, domain áp dụng chính sách nghiệp vụ, presentation hiển thị lựa chọn khi cần.

Không mặc định mọi xung đột đều “lấy bản mới nhất theo thời gian máy”. Đồng hồ thiết bị có thể lệch và cách ghi đè này có thể làm mất dữ liệu. Với công việc thông thường, một số trường có thể hợp nhất được; với dữ liệu quan trọng, có thể phải cho người dùng so sánh và quyết định.

## 8. Quyền truy cập, vòng đời và tác vụ nền trên Android/iOS

### 8.1. Từ chối quyền không phải lúc nào cũng là lỗi toàn ứng dụng

Khi người dùng muốn bật nhắc việc, hệ điều hành có thể không cấp quyền thông báo. Luồng hợp lý:

1. Người dùng chọn bật nhắc việc; UI giải thích mục đích.
2. Adapter nền tảng yêu cầu quyền vào thời điểm phù hợp.
3. Adapter trả trạng thái như `Granted`, `Denied`, `Restricted` hoặc `Unavailable` theo ngữ nghĩa nền tảng.
4. Use case quyết định có thể bật tính năng hay cần giữ trạng thái tắt.
5. UI giải thích giới hạn nhắc việc và cho phép tiếp tục quản lý công việc.

Android có sự khác biệt giữa các phiên bản về quyền và hành vi thông báo; iOS có quy trình ủy quyền thông báo riêng. Tương tự, quyền camera, ảnh hoặc vị trí có thể bị từ chối hay thu hồi sau khi cấp. **Kiểm tra lại trạng thái quyền khi thực hiện thao tác**, không coi giá trị từng lưu trong cài đặt ứng dụng là quyền chắc chắn còn hiệu lực.

Nếu user không cấp quyền camera cho tính năng quét mã nhưng sản phẩm có phương án nhập mã thủ công, UI nên hiển thị phương án đó. Chỉ khi tính năng không thể hoạt động nếu thiếu quyền mới cần trạng thái chặn.

### 8.2. Chuyển nền, hủy màn hình và tiến trình bị kết thúc

Trên Android, Activity/Fragment/Compose có vòng đời riêng; iOS dùng scene và trạng thái ứng dụng tương ứng. Một màn hình biến mất có thể hủy coroutine/task liên quan đến UI, nhưng điều đó không chứng minh dữ liệu đã commit trước đó bị mất.

Các tình huống cần phân biệt:

| Sự kiện | Có nên thông báo lỗi? | Hành vi dữ liệu đúng |
|---|---|---|
| Người dùng rời màn hình khi danh sách đang tải | Thường không | Hủy yêu cầu chỉ phục vụ màn hình nếu phù hợp |
| Người dùng bấm Lưu, transaction đã commit, sau đó chuyển nền | Không báo “chưa lưu” | Giữ bản ghi và outbox bền vững |
| Tiến trình bị hệ điều hành thu hồi | Không có UI để hiện lỗi ngay | Khôi phục từ database ở lần khởi động tiếp theo |
| Tác vụ nền hết thời gian chạy | Thường không bật dialog khi app mở lại | Lưu trạng thái pending; thử lại theo chính sách |
| Người dùng chủ động đăng xuất | Tùy yêu cầu sản phẩm | Không để thao tác tài khoản cũ gửi sang tài khoản mới |
| Người dùng chủ động hủy nhập liệu trước khi commit | Không coi là sự cố | Bỏ thao tác nếu chưa lưu; không phá dữ liệu đã tồn tại |

Một thiết kế tốt lưu **nguồn dữ liệu quan trọng** ở tầng Data, còn ViewModel giữ trạng thái màn hình có thể dựng lại. Không nên dựa vào biến trong RAM hoặc callback của một View để bảo đảm hoàn tất công việc cần tồn tại khi app bị kết thúc.

### 8.3. Xử lý lỗi tác vụ nền

Android thường dùng **WorkManager** cho các tác vụ bền vững có điều kiện; iOS sử dụng **BGTaskScheduler** hoặc những cơ chế nền được hệ thống cho phép cho loại công việc phù hợp. Cả hai đều chịu hạn chế về điều kiện chạy, pin và trạng thái ứng dụng; không được hứa chính xác “sẽ thử lại trong 30 giây” trên mọi máy.

Với một `SyncWorker` hoặc thành phần tương đương:

- Lấy thao tác chưa xác nhận từ lưu trữ bền vững.
- Phân biệt lỗi tạm thời để yêu cầu thử lại và lỗi cần người dùng can thiệp.
- Không vô hạn đánh thức ứng dụng khi mất mạng hoặc bị từ chối quyền.
- Ghi nguyên nhân ở mức mã lỗi có cấu trúc; khi app mở lại, UI đọc trạng thái từ repository.
- Kiểm tra ràng buộc tài khoản, phiên, điều kiện mạng và tính an toàn gửi lại.
- Không phụ thuộc vào Activity, ViewController hoặc một màn hình còn tồn tại.

Nếu tác vụ chưa chạy được, trạng thái **Pending** có thể là kết quả bình thường của lịch hệ điều hành; chỉ hiển thị lỗi yêu cầu can thiệp khi thực sự có điều kiện cần xử lý như hết phiên, thiếu dung lượng hoặc xung đột.

## 9. Cách triển khai trên SDK gốc và framework đa nền tảng

Các nguyên tắc phân loại lỗi và ánh xạ trạng thái áp dụng cho cả native và cross-platform. Khác biệt chính là **loại lỗi kỹ thuật của adapter** và **cách nhận biết vòng đời/permission**.

| Tầng trách nhiệm | Android gốc | iOS gốc | Giải pháp đa nền tảng |
|---|---|---|---|
| Lỗi mạng/API | HTTP client và ngoại lệ tương ứng, ví dụ Retrofit/OkHttp nếu sử dụng | URLSession và lỗi `URLError`/HTTP response | HTTP client/framework; plugin hoặc native bridge nếu cần |
| Lưu trữ cục bộ | Room/SQLite hoặc adapter khác | SwiftData/Core Data/SQLite hoặc adapter khác | Local DB của framework/plugin, vẫn phải test mỗi OS |
| Hủy và lifecycle | Coroutine cancellation, lifecycle state | Swift task cancellation, scene lifecycle | Cơ chế async và lifecycle của framework kết hợp OS |
| Quyền | Android permission API và version OS | iOS authorization API của từng tính năng | Plugin quyền; cần xem hành vi native phía dưới |
| Đồng bộ nền | WorkManager hoặc cơ chế nền hợp lệ | BGTaskScheduler hoặc cơ chế hợp lệ khác | Plugin/native adapter, phụ thuộc hạn chế từng OS |
| UI state | ViewModel/StateFlow, Compose/View | SwiftUI state/Observable, UIKit state holder | State management phù hợp framework |

**Không chia sẻ nguyên văn exception của plugin** làm giao diện nghiệp vụ: plugin có thể đổi loại lỗi khi nâng phiên bản. Với app đa nền tảng, tạo lớp adapter chuyển lỗi từng OS thành lỗi chung, đồng thời giữ mã nền tảng đã được chuẩn hóa trong chẩn đoán nếu cần.

Trước khi chọn một plugin, thử cả Android và iOS với các trường hợp cấp/từ chối quyền, mất mạng, chuyển nền và build release. Một demo chạy trong foreground trên emulator chưa đủ để xác nhận hành vi nền hoặc permission thực.

## 10. Quan sát lỗi trong vận hành mà vẫn giữ quyền riêng tư

### 10.1. Thông tin kỹ thuật nên ghi nhận

Khi người dùng thấy “Chưa đồng bộ được”, nhóm phát triển cần xác định *đang lỗi ở đâu* mà không phải xem dữ liệu cá nhân của họ. Một sự kiện chuẩn hóa có thể chứa:

```json
{
  "event": "task_sync_failed",
  "failureCode": "REMOTE_TEMPORARILY_UNAVAILABLE",
  "operation": "sync_task",
  "appVersion": "example-version",
  "platform": "android",
  "retryable": true,
  "correlationId": "example-correlation-id",
  "pendingCount": 3
}
```

Đây là **mẫu dữ liệu**, không phải bản ghi từ một ứng dụng thật. Có thể bổ sung phiên bản OS, loại mạng ở mức cần thiết, thời điểm, build ID, độ trễ và tình trạng foreground/background khi hợp lý.

**Không ghi** access/refresh token, mật khẩu, nội dung ghi chú cá nhân, tọa độ cụ thể hoặc payload API chứa dữ liệu riêng tư. ID dùng để đối chiếu nên được thiết kế không tiết lộ dữ liệu cá nhân và có chính sách thời hạn lưu, quyền truy cập và đồng ý thu thập theo yêu cầu sản phẩm.

### 10.2. Theo dõi tín hiệu, không chỉ số lượng toast

Những chỉ số vận hành hữu ích:

- Tỷ lệ **lưu cục bộ thành công/thất bại**, phân theo phiên bản và thiết bị.
- Số thao tác outbox đang chờ, tuổi của thao tác cũ nhất và tỷ lệ đồng bộ thành công.
- Phân bố lỗi theo mã ổn định, phiên bản ứng dụng, OS và loại thao tác.
- Tỷ lệ phải đăng nhập lại do hết phiên; tỷ lệ xung đột không giải quyết được.
- Crash/ANR, thời gian tải màn hình và phản hồi trong điều kiện mạng kém.

Mức độ ưu tiên khác nhau: nhiều lỗi đồng bộ tạm thời có thể chấp nhận trong điều kiện ngoại tuyến, trong khi một số ít lỗi **mất dữ liệu cục bộ sau khi báo “đã lưu”** là tín hiệu nghiêm trọng. Cần định nghĩa cảnh báo dựa trên tác động, không chỉ đếm exception.

### 10.3. Phân biệt thông điệp hỗ trợ người dùng và mã chẩn đoán

Ví dụ UI có thể nói “Không thể tải dữ liệu. Thử lại sau.” kèm một mã hỗ trợ ngắn như `E-SYNC-03` nếu người dùng cần liên hệ hỗ trợ. Mã này nên trỏ đến danh mục lỗi nội bộ có kiểm soát; **không** bao gồm SQL, URL nội bộ, token hoặc stack trace. Người dùng không cần đọc thuật ngữ “NullPointerException” để được hướng dẫn xử lý.

## 11. Chiến lược kiểm thử hệ thống quản lý lỗi

### 11.1. Kiểm thử ánh xạ theo từng lớp

| Cấp kiểm thử | Đầu vào giả lập hoặc thực | Điều cần xác minh |
|---|---|---|
| **Unit – error mapper** | Timeout, HTTP `401`, `403`, `409`, `429`, `503`, lỗi DB | Phân loại đúng, không lộ exception vào UI |
| **Unit – domain** | Tiêu đề rỗng, repository trả `NoSpace`, `Saved` | Kết quả nghiệp vụ đúng, không báo lưu thành công khi chưa commit |
| **Unit – presentation** | Use case trả `SavedLocally`, `InvalidTitle`, `StorageFailed` | State và hành động phù hợp; không phát thông báo lặp |
| **Integration – database** | Gây lỗi trong giao dịch ghi Task + outbox | Không xuất hiện bản ghi nửa chừng; dữ liệu còn sau mở lại |
| **Integration – API** | Máy chủ ghi rồi mất ACK; version conflict; refresh session thất bại | Không duplicate; lỗi và trạng thái chờ được xử lý chính xác |
| **UI/accessibility** | Banner lỗi, field invalid, nút retry | Thông điệp rõ, đọc được bằng screen reader, có thể thao tác |
| **Device/system** | Tắt mạng, thu hồi quyền, chuyển nền, hệ thống dừng tiến trình | Trạng thái đúng trên Android/iOS và thiết bị mục tiêu |
| **End-to-end** | Tạo offline → đóng/mở → có mạng → sync | Không mất bản ghi, không nhân bản và trạng thái cuối được cập nhật |

### 11.2. Ma trận tình huống có giá trị cao

| Mã | Tình huống | Kết quả kỳ vọng |
|---|---|---|
| E-01 | Nhập tiêu đề toàn khoảng trắng | Không gọi repository; lỗi tại trường nhập; giữ focus phù hợp |
| E-02 | Database báo hết dung lượng trước commit | Không báo đã lưu; nội dung nhập còn; gợi ý giải phóng dung lượng |
| E-03 | Tạo việc khi chế độ máy bay bật | Commit cục bộ thành công; UI hiển thị **Đã lưu trên thiết bị / Chờ đồng bộ** |
| E-04 | Server nhận CREATE nhưng ACK bị mất | Client retry cùng ID; server vẫn chỉ có một bản ghi |
| E-05 | Token không thể refresh | Thao tác chờ còn đúng tài khoản; UI yêu cầu đăng nhập lại, không gửi sang tài khoản khác |
| E-06 | Server trả conflict do hai thiết bị cùng sửa | Không ghi đè mù; UI hoặc domain áp dụng chính sách xung đột đã xác định |
| E-07 | Người dùng thu hồi quyền thông báo trong Settings | Nhắc việc không kích hoạt; quản lý công việc vẫn dùng được |
| E-08 | Xoay màn hình/kết thúc tiến trình sau commit cục bộ | Dữ liệu còn; UI dựng lại từ database, không tạo thao tác lặp |
| E-09 | Tác vụ đồng bộ bị hoãn trong nền | Outbox vẫn pending; không báo mất dữ liệu hoặc khẳng định đã sync |
| E-10 | Hủy request tải danh sách vì rời màn hình | Không báo lỗi gây phiền; tài nguyên được hủy hoặc giải phóng |
| E-11 | API trả `429` với chỉ dẫn chờ hợp lệ | Không retry dồn dập; lưu chính sách chờ tương ứng |
| E-12 | Lỗi không xác định kèm thông tin nhạy cảm trong exception | UI hiển thị câu an toàn; log không ghi payload/token |

Không cần chạy đủ mọi tổ hợp trên mọi máy cho mỗi commit. Nên duy trì unit/integration test trong CI và chọn ma trận thiết bị thật cho các tình huống bị ảnh hưởng bởi OS. Kiểm thử sau phát hành vẫn cần dựa trên log/telemetry đã được bảo vệ và phản hồi người dùng.

### 11.3. Tự kiểm tra tính nhất quán của trạng thái

Một số bất biến cần được kiểm thử:

```text
UI báo "Đã lưu trên thiết bị"
    => tồn tại bản ghi đã commit cục bộ

UI báo "Đã đồng bộ"
    => có bằng chứng xác nhận thao tác từ phía server

UI báo "Chờ đồng bộ"
    => dữ liệu cục bộ vẫn tồn tại và còn thao tác pending

Retry thao tác gửi
    => sử dụng lại operationId hoặc cơ chế idempotency tương đương

Đăng xuất / đổi tài khoản
    => không tự gửi outbox của tài khoản A bằng phiên của tài khoản B
```

Các bất biến quan trọng hơn việc ảnh chụp UI đúng ở một lần chạy thuận lợi, vì chúng bảo vệ lời hứa mà sản phẩm đưa ra với người dùng.

## 12. Bài tập tình huống: sửa hệ thống xử lý lỗi của ứng dụng kiểm kê

### Đề bài

Một ứng dụng **Kiểm Kê Nhanh** trên Android và iOS cho phép quét mã hàng bằng camera, nhập thủ công khi không cấp quyền camera và ghi 200 phiếu kiểm kê ngoại tuyến. Khi có mạng, ứng dụng đồng bộ với API. Hiện tại, màn hình xử lý mọi exception như sau:

```text
try {
    api.upload(currentForm)
    localDb.save(currentForm)
    showToast("Đã lưu thành công")
} catch (error) {
    showToast(error.message)
    retryUploadImmediately()
}
```

Tình huống bổ sung:

- Server có thể đã nhận và lưu phiếu nhưng phản hồi bị mất.
- Thiết bị đôi khi hết dung lượng; người dùng đang nhập phiếu dài.
- Người dùng có thể từ chối quyền camera rồi nhập mã thủ công.
- Sau khi chuyển sang nền, hệ điều hành có thể trì hoãn tác vụ đồng bộ.
- Một số bản ghi có thể bị sửa cùng lúc ở hai thiết bị.

Hãy thiết kế lại cách xử lý lỗi:

1. Chỉ ra **ít nhất sáu** lỗi logic/UX/kiến trúc trong đoạn mã.
2. Định nghĩa tối thiểu các kết quả **SavedLocally**, **LocalSaveFailed**, **PendingSync**, **NeedsSignIn**, **Conflict** và điều kiện xuất hiện của chúng.
3. Lập bảng ánh xạ **ít nhất năm loại lỗi kỹ thuật** sang hành động nghiệp vụ và câu thông báo có thể hành động.
4. Mô tả cách lưu phiếu và outbox bảo đảm không mất dữ liệu và không nhân bản khi retry.
5. Đề xuất **hai unit test**, **hai integration test** và **hai kiểm thử Android/iOS trên thiết bị**.
6. Xác định thông tin nào nên ghi log và thông tin nào không nên ghi vì quyền riêng tư.

### Gợi ý tự đối chiếu

**Các vấn đề nổi bật trong mã ban đầu:**

- Gọi API trước khi lưu cục bộ nên không thể bảo đảm làm việc khi mất mạng.
- Nếu upload thành công rồi ghi local thất bại, UI không biết server đã có dữ liệu; dữ liệu hai nơi có thể lệch.
- Nếu server ghi thành công nhưng ACK mất, retry mù có thể tạo bản ghi trùng.
- `error.message` có thể chứa thông tin kỹ thuật hoặc dữ liệu nhạy cảm.
- Retry ngay với mọi lỗi có thể gây vòng lặp, tăng tải hoặc tiếp tục gửi yêu cầu không có quyền.
- Thiếu kết quả domain phân biệt lỗi validation, lưu cục bộ, auth, conflict và đồng bộ.
- Không có cơ chế xử lý quyền camera và nhập mã thủ công.
- Không có trạng thái lưu/đồng bộ bền vững sau khi app bị kết thúc.
- Không có cơ chế chống bấm lặp, hủy task hay khôi phục khi thay đổi vòng đời.

**Hướng thiết kế:**

```text
View -> SavePressed
ViewModel -> SaveInventoryForm(form)
Use case -> Validate(form)
Repository -> transaction { save form; enqueue outbox(operationId) }
    -> SavedLocally / LocalSaveFailed
UI -> "Đã lưu trên thiết bị" / "Chưa lưu được"

Khi có điều kiện chạy:
SyncWorker -> đọc outbox -> gửi cùng operationId
    -> Acknowledged -> Synced
    -> Timeout/503 -> PendingSync, retry có kiểm soát
    -> 401 hết phiên -> NeedsSignIn
    -> 409 -> Conflict
```

**Kiểm thử:** unit test mapper từ `409` sang `Conflict`, unit test `SaveInventoryForm` từ chối phiếu không hợp lệ; integration test giao dịch atomic và mất ACK nhưng không duplicate; kiểm thử máy thật Android/iOS với chế độ máy bay, đóng/mở ứng dụng và từ chối quyền camera.

## 13. Những sai lầm thường gặp và nguyên tắc kết thúc

| Sai lầm | Hệ quả | Cách tránh |
|---|---|---|
| `catch Exception` rồi hiện `error.message` | Rò thông tin kỹ thuật, UX khó hiểu và không nhất quán | Chuẩn hóa lỗi, ánh xạ theo nghiệp vụ và thao tác |
| Mọi lỗi đều hiện dialog | Người dùng bị ngắt mạch làm việc liên tục | Chọn mức hiển thị theo tác động: field, banner, screen, dialog |
| Tự retry cả `403`, `409`, validation | Tăng tải, sai dữ liệu hoặc ghi đè | Tách lỗi khôi phục được với lỗi cần hành động |
| “Đã lưu” khi chỉ cập nhật RAM | Mất dữ liệu khi app bị hệ điều hành kết thúc | Chỉ xác nhận sau commit bền vững |
| “Chưa lưu” khi chỉ đồng bộ thất bại | Người dùng tạo trùng, mất tin tưởng | Tách local save status và sync status |
| Đồng bộ lặp bằng operation ID mới | Server có thể tạo bản ghi trùng | Outbox bền vững và idempotency phía server |
| Xem thiếu quyền là lỗi toàn ứng dụng | Tính năng không liên quan cũng bị chặn | Áp dụng nguyên tắc quyền tối thiểu và fallback |
| Hứa retry nền đúng thời điểm | Hành vi sai khi OS hạn chế chạy | Thiết kế lịch chạy phù hợp và khôi phục khi app mở |
| Log cả request/response chứa dữ liệu người dùng | Nguy cơ lộ bí mật và vi phạm quyền riêng tư | Thu thập mã lỗi/metadata cần thiết, khử thông tin nhạy cảm |
| Chỉ test đường đi thành công | Lỗi gây mất dữ liệu xuất hiện ở production | Tiêm lỗi mạng, lưu trữ, quyền, phiên và vòng đời |

Khi thiết kế một thao tác di động, hãy bắt đầu bằng **lời hứa với người dùng**: dữ liệu đã lưu tới đâu, việc gì còn chờ, điều gì họ có thể làm và khi nào cần can thiệp. Sau đó xác định lỗi nào từ HTTP, SDK hoặc database có thể ảnh hưởng lời hứa ấy. Data chuyển đổi lỗi kỹ thuật; Domain xác định kết quả nghiệp vụ; Presentation diễn đạt nó bằng trạng thái và hành động rõ ràng; bộ kiểm thử bảo vệ các ranh giới.

Một hệ thống quản lý lỗi tốt không đòi hỏi màn hình không bao giờ báo thất bại. Nó giúp người dùng **hiểu đúng điều đã xảy ra, giữ được công việc và tiếp tục một cách an toàn**, đồng thời cho nhóm phát triển đủ bằng chứng để sửa những sai hỏng thật sự.
