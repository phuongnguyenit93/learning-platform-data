# Phân tách giao diện, logic nghiệp vụ và truy cập dữ liệu

## Mục tiêu và phạm vi

Một màn hình di động có thể khởi đầu bằng vài thao tác đơn giản: nhập nội dung, bấm Lưu và hiển thị danh sách. Khi sản phẩm phát triển, màn hình ấy phải xử lý mạng chập chờn, cơ sở dữ liệu cục bộ, đăng nhập, quyền hệ điều hành, vòng đời ứng dụng và đồng bộ nền. Nếu toàn bộ công việc nằm trong một Activity, ViewController hoặc widget giao diện, một thay đổi nhỏ ở API rất dễ làm hỏng UI và rất khó kiểm thử độc lập.

Bài học thuộc chương **Kiến trúc ứng dụng** của **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng trên Android và iOS; làm việc với SDK gốc, vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền; đồng thời cân nhắc giải pháp đa nền tảng. Trọng tâm ở đây là **xác định trách nhiệm và hướng phụ thuộc giữa ba vùng: giao diện, nghiệp vụ và dữ liệu**. Các kiến trúc MVVM, Clean Architecture hay đa nền tảng chỉ là những cách tổ chức có thể sử dụng những ranh giới đó.

Sau bài, người học có thể:

- Xác định đoạn mã nào thuộc giao diện, điều phối trạng thái, quy tắc nghiệp vụ, truy cập dữ liệu hoặc tích hợp nền tảng.
- Thiết kế luồng yêu cầu và luồng trạng thái với ranh giới phụ thuộc rõ ràng.
- Xây dựng hợp đồng repository/use case để UI không biết dữ liệu đến từ HTTP hay cơ sở dữ liệu.
- Giải thích cách kiến trúc hỗ trợ Android/iOS, dữ liệu ngoại tuyến, quyền truy cập, vòng đời và đồng bộ nền.
- Chọn kiểm thử phù hợp cho từng ranh giới; nhận ra các kiểu ghép chặt khiến ứng dụng khó bảo trì.

## 1. Vì sao phải phân tách trách nhiệm?

Xét ứng dụng **Việc Hôm Nay** trên Android và iOS. Người dùng có thể tạo, sửa, hoàn thành công việc khi ngoại tuyến; dữ liệu được đồng bộ khi có cơ hội kết nối; thông báo nhắc việc là tính năng tùy chọn. Một thao tác "Lưu việc" gồm nhiều việc rất khác nhau:

1. Giao diện đọc tiêu đề và hiển thị thông báo cho người dùng.
2. Nghiệp vụ xác định tiêu đề hợp lệ, áp dụng quy tắc tạo công việc.
3. Dữ liệu lưu bản ghi cùng thao tác chờ đồng bộ, và về sau giao tiếp máy chủ.
4. Nền tảng quyết định khi nào app được chạy nền, cách xin quyền thông báo và nơi cất bí mật xác thực.

Đặt mọi bước vào một hàm xử lý nút bấm khiến giao diện phải biết schema database, mã lỗi HTTP, chính sách đồng bộ và cách điều hành công việc nền. Mã có thể chạy ở phiên bản đầu, nhưng khó trả lời câu hỏi: khi đổi API, có cần sửa màn hình? Khi dùng iOS thay Android, nghiệp vụ có phải viết lại? Khi kiểm thử offline, có cần dựng toàn bộ ứng dụng không?

**Nguyên tắc cốt lõi:** mỗi vùng của hệ thống có một loại quyết định mà nó chịu trách nhiệm, tương tác qua hợp đồng có tên gọi và kết quả rõ ràng. Các vùng này là **ranh giới logic**, không bắt buộc phải là ba thư mục hoặc ba tiến trình.

## 2. Mô hình phân tách ba vùng

```mermaid
flowchart TB
    subgraph P["Presentation: giao diện và điều phối màn hình"]
        UI["View / Screen: hiển thị và nhận thao tác"]
        VM["ViewModel / Presenter / State holder"]
        UI <--> VM
    end
    subgraph D["Domain: logic nghiệp vụ"]
        UC["Use case: Tạo việc, Hoàn thành việc"]
        RULE["Entity và quy tắc nghiệp vụ"]
        PORT["TaskRepository: hợp đồng dữ liệu"]
        UC --> RULE
        UC --> PORT
    end
    subgraph I["Data: thực thi truy cập dữ liệu"]
        REPO["TaskRepositoryImpl"]
        LOCAL["Local data source: database"]
        REMOTE["Remote data source: HTTP API"]
        OUTBOX["Outbox: thao tác chờ"]
        REPO --> LOCAL
        REPO --> REMOTE
        REPO --> OUTBOX
    end
    VM --> UC
    REPO -. "triển khai hợp đồng" .-> PORT
```

**Sơ đồ biểu thị hai khái niệm khác nhau:** mũi tên từ ViewModel tới use case thể hiện nơi gọi hành vi; đường nét đứt biểu thị implementation thỏa hợp đồng `TaskRepository`. Ở mức phụ thuộc mã nguồn, domain biết **giao diện hợp đồng** repository nhưng không cần import HTTP client, Room, Core Data hay framework UI. Việc tạo `TaskRepositoryImpl` và cung cấp cho use case thực hiện ở nơi cấu hình phụ thuộc (*composition root*).

| Vùng | Chịu trách nhiệm | Không nên quyết định |
|---|---|---|
| **Giao diện (View)** | Vẽ màn hình, nhận chạm/gõ, thể hiện khả năng truy cập, gửi sự kiện, hiển thị trạng thái | Quy tắc nghiệp vụ, SQL, URL endpoint, cấu trúc response |
| **Điều phối màn hình (ViewModel/Presenter)** | Nhận ý định người dùng, gọi use case, quản lý trạng thái tải/lỗi/điều hướng, hủy công việc theo vòng đời | Định nghĩa quy tắc cốt lõi hoặc thao tác trực tiếp SQL/HTTP |
| **Nghiệp vụ (Domain)** | Entity, bất biến, quy tắc kiểm tra dữ liệu, use case, phối hợp các hợp đồng | Chi tiết UI, SDK Android/iOS, database hoặc JSON |
| **Truy cập dữ liệu (Data)** | Lưu/đọc, ánh xạ dữ liệu, cache, đồng bộ, kiểm soát giao dịch và lỗi nguồn dữ liệu | Điều khiển nút bấm, màu sắc trạng thái, điều hướng màn hình |
| **Tích hợp nền tảng** | Thực thi API cấp quyền, khóa bảo mật, lịch chạy nền, cảm biến hoặc thông báo | Áp đặt quy tắc nghiệp vụ vào Activity, ViewController hoặc plugin |

Hai vùng giao diện và domain thường được nói đến riêng, nhưng **logic điều phối màn hình** không đồng nghĩa **logic nghiệp vụ**. Ví dụ, hiển thị vòng xoay trong lúc lưu là trạng thái presentation; quy tắc "tiêu đề phải có ít nhất một ký tự không phải khoảng trắng" là nghiệp vụ và phải đúng dù dữ liệu đến từ UI, đồng bộ hay import.

## 3. Giao diện: diễn tả trạng thái và chuyển ý định

### 3.1. View nên biết ít nhất có thể

Màn hình "Tạo việc" cần nhận nội dung người dùng nhập, gửi sự kiện `SavePressed`, và hiển thị trạng thái từ ViewModel. View không nên tạo HTTP request, tự mở transaction hoặc giả định có mạng.

Một trạng thái màn hình mẫu:

```text
TaskScreenState
  tasks: danh sách TaskItemViewData
  isLoading: true | false
  isSaving: true | false
  errorMessage: nội dung phù hợp người dùng | null
  syncIndicator: upToDate | pending | attentionRequired
```

Lý tưởng, View render như một hàm của trạng thái:

```text
view = render(screenState)
user action -> viewModel.onAction(action)
viewModel -> use case -> repository -> result/state
result/state -> viewModel -> new screenState -> render
```

Màn hình có thể chứa các trạng thái đang tải, trống, đã có dữ liệu, lỗi có thể thử lại hoặc chờ đồng bộ. Không nên suy ra trạng thái "chưa đồng bộ" chỉ từ biểu tượng mạng: thiết bị có Internet nhưng máy chủ vẫn có thể từ chối hoặc xử lý thất bại.

### 3.2. ViewModel/Presenter điều phối, không ôm nghiệp vụ

Trong Android, `ViewModel` thường giữ trạng thái giao diện và gọi use case bằng coroutine; `StateFlow` hoặc cơ chế trạng thái tương đương giúp UI quan sát thay đổi. Trong iOS, một model quan sát được với SwiftUI hoặc Presenter/ViewController theo UIKit có thể làm vai trò tương tự. Framework đa nền tảng có những phương thức quản lý trạng thái riêng, nhưng trách nhiệm vẫn như vậy.

Ví dụ giả mã:

```text
onSavePressed(text):
    screenState = screenState.with(isSaving = true, errorMessage = null)
    result = createTaskUseCase(text)
    if result is Created:
        emitEvent(CloseEditor)
    else if result is InvalidTitle:
        screenState = screenState.with(errorMessage = "Nhập tên công việc")
    else:
        screenState = screenState.with(errorMessage = "Không lưu được, thử lại")
    screenState = screenState.with(isSaving = false)
```

Đây là **giả mã minh họa luồng**, chưa xử lý mọi nhánh lỗi, hủy tác vụ hoặc sự kiện điều hướng. Nó thể hiện rõ rằng ViewModel **ủy nhiệm việc tạo công việc** và **ánh xạ kết quả sang phản hồi giao diện**.

Khi dùng bất đồng bộ, cần tránh bấm Lưu nhiều lần tạo bản ghi lặp, cập nhật màn hình đã bị đóng hoặc giữ tham chiếu trực tiếp tới View sau khi vòng đời kết thúc. ViewModel nên điều khiển tác vụ theo lifecycle thích hợp; dữ liệu quan trọng phải được lưu bền vững ở tầng Data, vì ViewModel **không sống sót qua mọi lần tiến trình bị hệ điều hành kết thúc**.

### 3.3. Phân biệt screen state với sự kiện một lần

Danh sách công việc, trạng thái tải và lỗi hiện thời là **state**: UI đọc lại sau khi render hoặc tái tạo màn hình vẫn thấy nội dung hợp lý. Điều hướng "đóng màn hình soạn thảo" hoặc yêu cầu hiển thị thông báo ngắn có thể là **event/effect**, cần cơ chế tiêu thụ theo vòng đời để tránh lặp khi cấu hình thiết bị thay đổi.

Không dùng một biến `success = true` rồi mặc định cứ render lại sẽ điều hướng thêm lần nữa. Chọn mô hình xử lý sự kiện theo framework và đảm bảo kiểm thử được hành vi tiêu thụ, hủy và khôi phục.

## 4. Domain: nơi đặt các quy tắc phải luôn đúng

### 4.1. Entity, value object và bất biến

**Entity** biểu diễn một đối tượng nghiệp vụ có định danh, chẳng hạn một công việc với `id`, `title`, `completed` và `dueAt`. **Value object** biểu diễn giá trị có quy tắc, ví dụ tiêu đề công việc hợp lệ; hai khái niệm không cần phải thành hệ thống lớp phức tạp nếu nghiệp vụ nhỏ.

Các quy tắc thuộc domain có thể là:

- Không cho tạo việc có tiêu đề trống sau khi xóa khoảng trắng.
- Một công việc đã hoàn thành có thể được mở lại nếu sản phẩm cho phép.
- Chỉ chủ sở hữu mới được sửa công việc; backend vẫn phải thực thi phân quyền, không chỉ kiểm tra tại ứng dụng.
- Thời điểm nhắc việc phải có ý nghĩa, ví dụ không đặt thời điểm trong quá khứ nếu đó là quy tắc sản phẩm.

Domain có thể diễn đạt các quy tắc này bằng hàm thuần hoặc use case, không phụ thuộc Activity/SwiftUI, SQLite hay HTTP. **Domain model** không cần trùng cấu trúc database row, DTO JSON hoặc phần tử giao diện.

### 4.2. Use case thể hiện một hành động người dùng

Use case `CreateTask` nhận dữ liệu, kiểm tra quy tắc và yêu cầu repository lưu. Ví dụ Kotlin **lược giản để minh họa ranh giới**, phần phát sinh ID và transaction thuộc implementation:

```kotlin
data class Task(val id: String, val title: String, val completed: Boolean)

sealed interface CreateTaskResult {
    data class Created(val taskId: String) : CreateTaskResult
    data object InvalidTitle : CreateTaskResult
}

interface TaskRepository {
    suspend fun createLocally(title: String): String
    fun observeTasks(): kotlinx.coroutines.flow.Flow<List<Task>>
}

class CreateTask(private val repository: TaskRepository) {
    suspend operator fun invoke(rawTitle: String): CreateTaskResult {
        val title = rawTitle.trim()
        if (title.isEmpty()) return CreateTaskResult.InvalidTitle
        val id = repository.createLocally(title)
        return CreateTaskResult.Created(id)
    }
}
```

`CreateTask` không biết nút Lưu có màu gì, ứng dụng đang dùng Room hay Core Data và API server có endpoint nào. Hàm `createLocally` cần có hợp đồng rõ: **chỉ trả về thành công khi bản ghi đã được ghi bền vững**; nếu thất bại lưu trữ, repository trả lỗi có cấu trúc hoặc ném lỗi được caller xử lý theo thiết kế. Đoạn mã trên chưa bao gồm nhánh lỗi lưu trữ nhằm giữ ví dụ ngắn.

**Có cần một use case cho mọi thao tác không?** Không. Khi nghiệp vụ cực đơn giản, ViewModel có thể gọi thẳng repository theo kiến trúc đã thống nhất. Chỉ thêm use case nếu nó giúp thể hiện quy tắc, phối hợp nhiều nguồn dữ liệu hoặc tái sử dụng hành vi. Tạo nhiều lớp chuyển tiếp không có trách nhiệm mới là chi phí, không phải chất lượng tự động.

### 4.3. Hợp đồng thuộc phía bên cần dùng

Khi domain cần lưu công việc, domain định nghĩa **`TaskRepository` interface** với các hành vi nghiệp vụ (`createLocally`, `observeTasks`, `completeTask`...), còn Data cung cấp implementation. Đây là cách **đảo chiều phụ thuộc**: chi tiết database/HTTP phụ thuộc vào hợp đồng do nghiệp vụ yêu cầu, thay vì use case phụ thuộc trực tiếp thư viện dữ liệu.

Một interface tốt mô tả điều caller cần, không rò rỉ cơ chế:

| Hợp đồng nên dùng | Hợp đồng rò rỉ chi tiết |
|---|---|
| `observeTasks(): Flow<List<Task>>` | `queryRoomTasksDao(): Flow<List<TaskEntity>>` |
| `createLocally(task): TaskId` | `insertIntoSqliteTable(sql: String)` |
| `markComplete(id)` | `sendPost("/v1/tasks/complete", json)` |

Một dự án có thể có nhiều repository theo nhóm dữ liệu/ranh giới nghiệp vụ. Không cần một `Repository` chung có hàng trăm phương thức cho mọi màn hình.

## 5. Data: che giấu nguồn dữ liệu và quản lý tính nhất quán

### 5.1. Repository không chỉ là lớp gọi API

Repository cung cấp góc nhìn dữ liệu ổn định cho domain hoặc presentation. Bên trong có thể:

- Đọc/ghi database cục bộ và cung cấp luồng quan sát.
- Gọi REST/GraphQL hoặc giao thức backend đã chọn.
- Chuyển đổi giữa **DTO** từ mạng, **entity dữ liệu** trong database và **model domain**.
- Chọn chiến lược cache, nguồn dữ liệu ưu tiên và xử lý tình trạng dữ liệu cũ.
- Điều phối đồng bộ, giao dịch, mã thao tác, retry và xung đột khi phạm vi nghiệp vụ yêu cầu.

Ví dụ phân chia:

| Model | Vị trí | Mục đích |
|---|---|---|
| `TaskDto` | Remote data source | Phản ánh hợp đồng JSON/API, có thể chứa `server_version` |
| `TaskRow` | Local data source | Phản ánh bảng dữ liệu, index, cột đồng bộ |
| `Task` | Domain | Phản ánh trạng thái và quy tắc nghiệp vụ mà use case cần |
| `TaskItemViewData` | Presentation | Chuỗi hiển thị, biểu tượng, cách trình bày thời hạn |

Không phải dự án nào cũng cần cả bốn loại model. Tuy nhiên, việc để DTO JSON truyền trực tiếp tới UI rồi sử dụng như domain entity khiến mỗi lần backend đổi tên trường có thể ảnh hưởng nhiều màn hình và dễ bỏ sót kiểm tra giá trị.

### 5.2. Ví dụ luồng dữ liệu offline-first

Với ứng dụng Việc Hôm Nay, **nguồn dữ liệu mà UI quan sát** là database cục bộ. Khi lưu việc:

```mermaid
sequenceDiagram
    actor U as Người dùng
    participant V as View
    participant P as ViewModel
    participant D as CreateTask
    participant R as TaskRepositoryImpl
    participant DB as DB + Outbox
    participant S as Sync worker / API
    U->>V: Nhập tiêu đề, bấm Lưu
    V->>P: SavePressed(title)
    P->>D: invoke(title)
    D->>D: Kiểm tra quy tắc
    D->>R: createLocally(title)
    R->>DB: Giao dịch: ghi Task và outbox
    DB-->>R: Commit thành công
    R-->>D: TaskId
    D-->>P: Created(TaskId)
    DB-->>P: Luồng dữ liệu Task đã thay đổi
    P-->>V: Cập nhật danh sách / chờ đồng bộ
    Note over S,DB: Sau đó, khi mạng và điều kiện chạy cho phép
    S->>DB: Đọc thao tác đang chờ
    S->>S: Gửi tới API, nhận kết quả
    S->>DB: Xác nhận hoặc lưu lỗi/xung đột
```

**Điểm quan trọng:** UI được thông báo đã *lưu trên thiết bị* khi transaction thành công, nhưng chưa nên báo "đã đồng bộ" trước khi server xác nhận. Nếu mạng mất, bản ghi vẫn có thể hiển thị và trạng thái outbox còn chờ.

Trong implementation, transaction nên chứa **cả bản ghi Task và thao tác outbox**:

```text
transaction {
    taskId = generateStableId()
    localDb.insert(TaskRow(taskId, title, completed=false))
    localDb.insert(OutboxRow(
        operationId = generateOperationId(),
        entityId = taskId,
        kind = "CREATE_TASK",
        state = "PENDING"
    ))
}
```

Đây là giả mã không gắn với một thư viện cụ thể. Nếu app ghi Task xong rồi bị đóng trước khi ghi outbox, dữ liệu có thể tồn tại cục bộ nhưng không bao giờ được đồng bộ. Transaction bảo đảm hai thay đổi cục bộ được commit cùng nhau hoặc cùng thất bại.

Khi đồng bộ, phải xử lý tình huống server đã ghi thành công nhưng response bị mất; gửi lại **cùng `operationId`** cần được server xử lý an toàn (*idempotency*). Nếu người dùng sửa cùng một bản ghi trên hai thiết bị, dùng version hoặc chính sách phát hiện xung đột. Không thể giải quyết đúng đắn chỉ bằng việc gọi API nhiều lần.

### 5.3. Cách mô tả lỗi giữa Data và Presentation

Không đưa HTTP status code, exception SQL hoặc đối tượng SDK vào mọi màn hình. Repository chuyển lỗi kỹ thuật thành nhóm lỗi có ý nghĩa với bên gọi, ví dụ:

```text
Data-layer error                 -> Ý nghĩa cho use case/UI
DiskFull, LocalWriteFailure      -> Không lưu được trên thiết bị
Unauthorized/ExpiredSession      -> Cần đăng nhập lại
NetworkUnavailable/Timeout       -> Giữ dữ liệu chờ, thử đồng bộ sau
VersionConflict                  -> Cần giải quyết xung đột
UnexpectedServerResponse         -> Lỗi tạm thời hoặc không tương thích
```

**Không nên gom mọi lỗi thành "không có mạng".** Lỗi quyền truy cập backend, ổ đĩa đầy và xung đột dữ liệu cần các hành động khác nhau. Đồng thời, UI không nên hiển thị thẳng exception chứa URL nội bộ, token hoặc thông tin có thể nhạy cảm.

### 5.4. Quan hệ giữa cache, dữ liệu cục bộ và server

Repository cần công bố chính sách rõ:

- **Local-first:** đọc từ dữ liệu cục bộ, thay đổi được ghi cục bộ và đồng bộ sau; phù hợp trải nghiệm ngoại tuyến.
- **Network-first:** ưu tiên dữ liệu server, có thể fallback cache nếu yêu cầu sản phẩm cho phép.
- **Cache-only hoặc read-only offline:** chỉ xem dữ liệu lưu sẵn, không hỗ trợ chỉnh sửa ngoại tuyến.

Đây là các **chiến lược theo yêu cầu**, không phải cách phân loại ứng dụng cố định. Một ứng dụng có thể local-first cho công việc, network-first cho bảng giá và không cache dữ liệu nhạy cảm. Repository phải thể hiện chính sách về độ cũ (*staleness*), thời điểm cập nhật và xung đột; nếu không, UI có thể hiểu sai "đã tải" thành "đang mới nhất".

## 6. Tích hợp hệ điều hành mà không làm nhiễm domain

Android và iOS khác nhau ở API vòng đời, quyền truy cập, thông báo, khóa bảo mật và lịch chạy nền. Kiến trúc ba vùng giúp giữ **quy tắc nghiệp vụ dùng chung** và đưa tương tác hệ điều hành vào adapter hoặc service cụ thể.

| Nhu cầu | Hợp đồng/ranh giới | Android | iOS |
|---|---|---|---|
| Hiển thị danh sách và nhập liệu | UI + state holder | Compose/View với ViewModel | SwiftUI/UIKit với state holder thích hợp |
| Dữ liệu cục bộ | `LocalTaskStore` trong Data | Room/SQLite hoặc công cụ tương đương | SwiftData/Core Data/SQLite hoặc công cụ tương đương |
| Bí mật xác thực | `SecureTokenStore` | Android Keystore và API lưu trữ an toàn tương ứng | Keychain |
| Quyền thông báo | `NotificationPermissionGateway` | Luồng quyền tương ứng phiên bản Android | Cơ chế yêu cầu cấp phép thông báo iOS |
| Lên lịch công việc nền | `SyncScheduler` | WorkManager và cơ chế hợp lệ khác theo loại tác vụ | BGTaskScheduler và cơ chế nền được cho phép |
| Giao tiếp backend | `RemoteTaskSource` | HTTP client phù hợp Android | URLSession/HTTP client phù hợp iOS |

Tên interface chỉ là gợi ý. Không cần bọc mọi API hệ điều hành vào một lớp trừu tượng nếu nó chỉ được dùng ở một nơi đơn giản; tuy nhiên, **những API làm thay đổi quy tắc, cần thay thế trong kiểm thử hoặc cần implementation khác trên Android/iOS** thường hưởng lợi từ ranh giới rõ.

### 6.1. Quyền truy cập

Một ví dụ với tính năng nhắc việc:

1. UI giải thích và hỏi người dùng có muốn bật nhắc việc.
2. Presentation yêu cầu `NotificationPermissionGateway.request()` hoặc API nền tảng thông qua adapter phù hợp.
3. Gateway trả trạng thái được cấp, từ chối hoặc không khả dụng.
4. Use case `EnableReminder` áp dụng quy tắc sản phẩm dựa trên trạng thái và cấu hình người dùng.
5. Data lưu lựa chọn, adapter lập lịch thông báo nếu thực sự có quyền và phương thức hỗ trợ.

**Không đặt lệnh xin quyền bên trong domain entity** vì entity không có ngữ cảnh màn hình và không biết quy trình cấp phép từng OS. Không tự động xin mọi quyền khi khởi động ứng dụng. Nếu người dùng từ chối thông báo, chức năng quản lý công việc vẫn hoạt động; UI thông báo rõ giới hạn chức năng nhắc việc.

### 6.2. Vòng đời và công việc nền

Nhóm có thể dùng một `SyncUseCase` cho logic "lấy outbox → gửi → xác nhận/xung đột", nhưng **tác nhân kích hoạt** khác nhau: người dùng mở app, ứng dụng nhận kết nối trở lại, hoặc công việc nền được OS cho chạy. Android có thể dùng WorkManager cho công việc bền vững có ràng buộc; iOS có các cơ chế nền phù hợp với loại nhiệm vụ và điều kiện do hệ thống quyết định.

Đừng để `ViewModel` chịu trách nhiệm duy nhất cho đồng bộ quan trọng: một màn hình có thể bị hủy bất cứ lúc nào. Phần dữ liệu cần đồng bộ phải được ghi bền vững, logic đồng bộ có thể chạy lại và hoạt động độc lập với View. Đồng thời, **không được hứa lịch chạy nền chính xác trên mọi thiết bị** vì hệ điều hành có quyền trì hoãn, giới hạn hoặc chặn công việc theo trạng thái ứng dụng và hành vi người dùng.

### 6.3. Tính bất đồng bộ và an toàn luồng

- Các công việc đọc/ghi đĩa, network hoặc xử lý ảnh nặng không được khóa luồng giao diện.
- State UI phải cập nhật theo cơ chế an toàn của framework tương ứng; không gọi thay đổi UI từ luồng nền tùy ý.
- Sự kiện bị lặp, timeout và hủy tác vụ cần có ngữ nghĩa rõ ràng. Hủy một coroutine hiển thị màn hình **không đồng nghĩa** hủy giao dịch dữ liệu đã commit.
- Khi người dùng rời màn hình, những yêu cầu chỉ phục vụ hiển thị có thể được hủy; thao tác ghi bền vững và sync cần có chính sách khôi phục riêng.
- Không giữ Activity/UIViewController/View trong singleton repository hoặc background worker vì dễ rò rỉ bộ nhớ và sai vòng đời.

## 7. Tổ chức mã nguồn và chiều phụ thuộc

### 7.1. Ví dụ cấu trúc module

Với ứng dụng cỡ vừa, có thể nhóm theo **tính năng** rồi theo **trách nhiệm**:

```text
app/
  bootstrap/                 # cấu hình dependency injection, navigation
features/
  tasks/
    presentation/
      TaskScreen
      TaskViewModel
      TaskScreenState
    domain/
      Task
      CreateTask
      CompleteTask
      TaskRepository           # interface
    data/
      TaskRepositoryImpl
      TaskLocalDataSource
      TaskRemoteDataSource
      TaskDto
      TaskRow
  reminders/
    presentation/
    domain/
    data/
platform/
  notifications/
  secure-storage/
  background-sync/
```

Cây thư mục là **ví dụ logic**, không bắt buộc tạo nhiều build module ngay. Dự án nhỏ có thể dùng vài package tương ứng; dự án lớn có thể tách module biên dịch khi lợi ích về phụ thuộc, tốc độ build hoặc đội nhóm rõ ràng.

**Quy tắc phụ thuộc đề xuất:** `presentation → domain`, `data → domain` (để implement hợp đồng), còn `app/bootstrap` cấu hình cả hai. Nếu presentation cần repository trực tiếp trong một trường hợp đơn giản, vẫn giữ interface phù hợp và không import data source cụ thể.

### 7.2. Điểm lắp ráp dependency injection

Một vị trí khởi tạo có thể nối:

```text
local = SQLiteTaskStore(...)
remote = HttpTaskSource(...)
repository = TaskRepositoryImpl(local, remote, ...)
createTask = CreateTask(repository)
viewModel = TaskViewModel(createTask, ObserveTasks(repository))
```

Các phụ thuộc được truyền bằng constructor hoặc qua container DI phù hợp. **Mục tiêu của DI** không phải sử dụng thư viện lớn; mục tiêu là thay `HttpTaskSource` bằng fake trong kiểm thử, thay cơ sở dữ liệu và cấu hình triển khai mà không sửa domain. Tránh cơ chế gọi global singleton từ mọi lớp vì nó che phụ thuộc và khiến kiểm thử khó cô lập.

### 7.3. Phân tách theo tính năng và chia sẻ mã

Tách `tasks`, `reminders`, `account` theo ngữ cảnh nghiệp vụ thường dễ theo dõi hơn một thư mục chung có hàng trăm màn hình và repository. Chỉ trích xuất thư viện `common` khi có phần thật sự tái sử dụng, ổn định và có chủ sở hữu rõ. Việc gom tất cả model vào `utils` khiến ranh giới nhanh chóng mất ý nghĩa.

Khi nhiều feature cần dữ liệu tài khoản, có thể định nghĩa interface `CurrentAccount` hoặc service domain thích hợp. Domain không nên phụ thuộc vòng tròn vào feature khác; nếu phát sinh chu kỳ, xem xét rút hợp đồng chung hoặc đổi trách nhiệm.

## 8. Native và đa nền tảng: cùng một nguyên tắc kiến trúc

Phân tách trách nhiệm **không phụ thuộc ngôn ngữ lập trình**. Khác biệt nằm ở phạm vi có thể dùng lại và vị trí các adapter:

| Hướng triển khai | Presentation | Domain/Data | Tích hợp hệ điều hành |
|---|---|---|---|
| Android gốc | Compose/View + ViewModel | Kotlin domain, repository và nguồn dữ liệu Android | Android SDK, WorkManager, Keystore, permission |
| iOS gốc | SwiftUI/UIKit + state holder | Swift domain, repository và nguồn dữ liệu iOS | iOS SDK, Keychain, background APIs, permission |
| Flutter | Widget + giải pháp state phù hợp | Dart use case, repository, local/remote data source | Plugin/platform channel hoặc mã Android/iOS khi cần |
| React Native | UI React + state/effect phù hợp | JavaScript/TypeScript domain và data adapter | Native module và các API hệ điều hành |
| Kotlin Multiplatform | Có thể dùng UI riêng hoặc chia sẻ theo cấu hình dự án | Có thể chia sẻ domain/data và định nghĩa kỳ vọng API | Actual implementation/native adapter trên Android/iOS |

Ví dụ, nếu tính năng cốt lõi cần BLE hoặc quét mã chuyên sâu, một framework đa nền tảng vẫn có thể hợp lý **nếu** adapter/plugin hỗ trợ thiết bị, OS mục tiêu, permission và lifecycle đủ tốt. Ngược lại, nếu plugin không duy trì hoặc thiếu API bắt buộc, nhóm cần tự viết phần native hoặc đổi phương án. Đó là quyết định kiểm chứng bằng PoC, không suy ra chỉ từ nhãn "native" hay "đa nền tảng".

Ngay cả khi chia sẻ 90% logic, cần kiểm thử riêng Android và iOS vì hệ điều hành quyết định quyền, lưu trữ, lập lịch và cách khôi phục ứng dụng.

## 9. Kiểm thử theo ranh giới kiến trúc

Một lợi ích thực tế của phân tách là **kiểm thử từng trách nhiệm với mức phụ thuộc cần thiết**, sau đó xác nhận các vùng ghép lại đúng.

| Phạm vi | Phép thử | Cần thật hay giả? | Lỗi được phát hiện |
|---|---|---|---|
| Domain | `CreateTask` từ chối tiêu đề trống; hoàn thành công việc tuân quy tắc | Fake `TaskRepository` | Sai bất biến, sai nhánh nghiệp vụ |
| Presentation | Bấm Lưu gọi use case đúng; UI hiển thị saving/error/pending | Fake use case, test state holder | Sai trạng thái, bấm lặp, điều hướng lặp |
| Data | Lưu Task và outbox cùng transaction; ánh xạ DTO/Row đúng | Database thử, HTTP fake có trạng thái | Mất dữ liệu, sai mapping, gửi lặp |
| Ranh giới API | Phía client/server xử lý phiên bản, lỗi và idempotency | Test server/stub hợp đồng | Schema không tương thích, duplicate |
| Tích hợp hệ thống | App chuyển nền, bị thu hồi tiến trình; từ chối quyền | Android/iOS thật hoặc môi trường tương ứng | Sai lifecycle, permission, scheduler |
| End-to-end | Tạo offline → khởi động lại → có mạng → đồng bộ → thấy ở máy khác | App và backend thử tích hợp | Lỗi giao tiếp giữa các vùng |

### 9.1. Unit test domain không cần khởi động UI

Ví dụ Kotlin rút gọn:

```kotlin
class FakeTaskRepository : TaskRepository {
    var storedTitle: String? = null

    override suspend fun createLocally(title: String): String {
        storedTitle = title
        return "local-1"
    }

    override fun observeTasks() =
        kotlinx.coroutines.flow.flowOf(emptyList<Task>())
}

// Giả mã trong hàm test:
val fake = FakeTaskRepository()
val useCase = CreateTask(fake)

check(useCase("   ") == CreateTaskResult.InvalidTitle)
check(fake.storedTitle == null)
check(useCase("  Họp nhóm  ") == CreateTaskResult.Created("local-1"))
check(fake.storedTitle == "Họp nhóm")
```

Ví dụ dùng `check` để biểu thị assertion, không thay thế thiết lập kiểm thử bất đồng bộ trong dự án thật. Hành vi kiểm tra tiêu đề được thử mà **không cần Android emulator, iOS simulator hoặc HTTP server**.

### 9.2. Integration test phải kiểm tra hợp đồng thật

Fake repository cho phép test domain rất nhanh, nhưng **không chứng minh giao dịch database là nguyên tử**. Cần có test tích hợp cho `TaskRepositoryImpl` dùng database thử:

1. Ghi Task và outbox thành công, đối chiếu tồn tại đồng thời.
2. Cố ý gây lỗi trong transaction, kiểm tra không có dữ liệu nửa chừng.
3. Khởi tạo lại database từ file đã ghi, xác nhận Task và outbox còn.
4. Gửi thao tác, giả lập server đã ghi nhưng mất ACK; gửi lại cùng ID và xác nhận không tạo trùng.
5. Nâng cấp schema dữ liệu từ một bản cũ nếu sản phẩm đã phát hành.

Test Android/iOS ở mức hệ thống phải xác minh rằng các adapter quyền, token store và scheduler hoạt động trên nền tảng tương ứng. Không suy từ unit test của logic sync rằng OS chắc chắn khởi chạy task sau một khoảng thời gian cụ thể.

### 9.3. Dấu hiệu cho thấy các tầng đang bị ghép chặt

- Để test rule `title.trim().isNotEmpty()` phải mở màn hình hoặc chạy server.
- ViewModel import trực tiếp `SQLiteDatabase`, DAO, `URLSession` hay HTTP route.
- Domain nhận `Activity`, `Context`, `UIViewController` hoặc widget để xử lý nghiệp vụ.
- Thay API JSON khiến hàng loạt màn hình phải sửa.
- Chuyển database buộc sửa use case dù không đổi hành vi nghiệp vụ.
- Background worker phải tạo một ViewModel/màn hình để gọi logic đồng bộ.
- Repository chứa chuỗi hiển thị, điều hướng hoặc thông báo toast.

Nếu gặp các dấu hiệu này, xác định **quy tắc đang ở sai nơi** và di chuyển nó qua hợp đồng nhỏ, có test hồi quy. Không nên tái cấu trúc toàn bộ ứng dụng chỉ vì tên mô hình kiến trúc trông chưa giống ví dụ trên Internet.

## 10. Các quyết định thiết kế quan trọng

### 10.1. Mọi màn hình có cần use case riêng không?

Không nhất thiết. Kiến trúc nên phản ánh độ phức tạp nghiệp vụ. Với màn hình chỉ đọc danh sách đơn giản, state holder có thể gọi repository quan sát qua một interface. Với "Tạo công việc", "Đồng bộ", "Thanh toán" hoặc "Chuyển trạng thái có kiểm tra quyền", use case độc lập giúp tránh lặp quy tắc và dễ kiểm thử.

**Tiêu chí thực dụng:** nếu xóa use case mà không mất bất kỳ quy tắc hay điểm tái sử dụng nào, cân nhắc bỏ lớp trung gian. Nếu domain logic xuất hiện lặp ở ViewModel, worker và API callback, cần đưa về một nơi có hợp đồng rõ.

### 10.2. Ai là nguồn chân lý của trạng thái?

Ứng dụng có dữ liệu ngoại tuyến thường chọn database cục bộ làm **nguồn sự thật cho dữ liệu đang hiển thị**. Backend có thể là nguồn quyền quyết định cuối cùng với dữ liệu đã đồng bộ; cả hai vai trò không mâu thuẫn nếu có version và chính sách hòa giải.

Đừng duy trì nhiều danh sách mutable tách rời trong ViewModel, singleton cache và DAO mà không có quan hệ đồng bộ. UI quan sát một luồng trạng thái xuất phát từ repository giúp hạn chế trường hợp hai màn hình hiển thị dữ liệu khác nhau.

### 10.3. Giao dịch và tính nhất quán nằm ở đâu?

Domain quyết định **cần bảo đảm nghiệp vụ** nào: ví dụ "tạo việc phải dẫn đến một thao tác chờ đồng bộ". Data quyết định **thực hiện bảo đảm đó bằng kỹ thuật nào**: transaction database, outbox, mã thao tác hoặc version server. Repository phải nêu rõ hậu điều kiện: sau khi `createLocally` thành công, có một Task và một thao tác chờ tương ứng.

Không đặt transaction SQLite trong UI chỉ vì thao tác bắt đầu từ nút Lưu. Nếu nhiều bước liên quan đến các nguồn dữ liệu không hỗ trợ transaction phân tán, cần xác định trạng thái trung gian, cơ chế bù trừ/khôi phục và idempotency; không nên giả vờ rằng mọi thao tác đều nguyên tử xuyên qua mạng.

### 10.4. Quyết định bảo mật nằm ở tầng nào?

Quy tắc "người dùng chỉ được sửa công việc thuộc tài khoản mình" là nghiệp vụ; **máy chủ phải xác thực và kiểm tra phân quyền**. Ứng dụng có thể kiểm tra để hỗ trợ UX nhưng không thể thay kiểm soát ở server. Token được lưu qua adapter bảo mật của nền tảng; data source sử dụng token khi cần, không để UI giữ token trong state có thể bị ghi log.

## 11. Bài thực hành: thiết kế lại màn hình "Tạo việc"

### Đề bài

Một ứng dụng có mã giả như sau:

```text
onSaveButtonClick():
    if titleInput.text.trim() == "": showToast("Thiếu tên"); return
    response = http.post("/tasks", {"title": titleInput.text})
    sqlite.insert(response.body)
    if response.status == 200:
        navigateToList()
    else:
        showToast(response.rawError)
```

Ứng dụng phải chạy trên Android và iOS; người dùng cần **tạo việc khi ngoại tuyến**, xem lại sau khi mở ứng dụng và đồng bộ khi có mạng. Hãy:

1. Chỉ ra **ít nhất năm vấn đề kiến trúc hoặc tính đúng đắn** của đoạn mã.
2. Phân bổ lại trách nhiệm vào View, ViewModel, use case, repository và adapter nền tảng.
3. Định nghĩa interface repository tối thiểu và hai kết quả có ý nghĩa cho UI.
4. Vẽ luồng tạo việc ngoại tuyến và luồng đồng bộ sau đó.
5. Đề xuất tối thiểu **một unit test domain**, **một integration test dữ liệu** và **một thử nghiệm lifecycle trên thiết bị**.

### Gợi ý tự đối chiếu

**Những vấn đề có thể phát hiện:**

- UI gọi HTTP và SQL trực tiếp, phụ thuộc cấu trúc API và database.
- Muốn tạo việc phải có mạng; không có chính sách ghi cục bộ và outbox.
- `response.body` có thể không hợp lệ nhưng vẫn được ghi trước khi xét thành công.
- Kiểm tra `status == 200` quá cứng, không bao quát các response thành công hợp lệ khác theo hợp đồng API.
- Bỏ qua timeout, gửi lặp, lỗi lưu local, xung đột và lỗi phân quyền.
- Không có trạng thái loading, chống bấm lặp hoặc hủy theo vòng đời.
- `rawError` có thể chứa chi tiết nội bộ; không nên hiển thị trực tiếp.
- Tiêu đề chưa chuẩn hóa nhất quán giữa UI và backend; quy tắc chỉ nằm ở màn hình.

**Phân tách đề xuất:**

```text
View
  on SavePressed(title) -> ViewModel
ViewModel
  show saving -> CreateTask(title) -> map result to screen state
CreateTask (Domain)
  validate + normalize -> TaskRepository.createLocally(title)
TaskRepositoryImpl (Data)
  transaction { save Task; enqueue outbox }
  notify observable task list
SyncWorker / SyncUseCase
  later read outbox -> send to server -> acknowledge / retry / resolve conflict
```

**Kiểm thử tối thiểu:** domain từ chối tiêu đề toàn khoảng trắng; database transaction giữ cả Task và outbox qua khởi động lại; trên Android và iOS thực tế, tạo việc khi bật chế độ máy bay, đóng/mở app rồi bật mạng và xác nhận không mất hoặc nhân bản bản ghi.

## 12. Kết luận thực hành

Khi kiến trúc có ranh giới tốt, **giao diện** chỉ cần biết người dùng muốn gì và phải hiển thị trạng thái nào; **domain** bảo đảm hành vi nghiệp vụ; **data** chịu trách nhiệm lấy, lưu và đồng bộ dữ liệu; **adapter nền tảng** triển khai những khả năng đặc thù Android/iOS. Luồng này giúp thử nghiệp vụ mà không cần khởi động UI, thay cơ sở dữ liệu mà ít ảnh hưởng màn hình và xử lý ngoại tuyến hoặc tác vụ nền mà không buộc một View phải tồn tại.

Trước khi đặt một dòng mã mới, hãy kiểm tra: **nó đang quyết định cách hiển thị, quy tắc nghiệp vụ, cách lưu/đọc dữ liệu hay cách nói chuyện với hệ điều hành?** Câu trả lời cho biết lớp chịu trách nhiệm và hợp đồng cần có. Một ứng dụng nhỏ có thể tổ chức rất gọn; ứng dụng lớn có thể tách nhiều module. Sự rõ ràng của trách nhiệm và phụ thuộc mới là thứ quyết định kiến trúc có giữ được chất lượng khi sản phẩm thay đổi hay không.
