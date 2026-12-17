# Repository, use case và nguồn dữ liệu theo nhu cầu thực tế

## Mục tiêu học tập

Sau bài học, người học có thể:

1. Giải thích rõ trách nhiệm của **repository**, **use case** và **data source** trong kiến trúc ứng dụng di động.
2. Quyết định **khi nào cần** mỗi lớp, khi nào có thể giản lược, và cách tránh tạo quá nhiều lớp chỉ để chuyển tiếp một lời gọi hàm.
3. Thiết kế luồng đọc/ghi dữ liệu có xét đến mạng chập chờn, lưu trữ ngoại tuyến, vòng đời ứng dụng và đồng bộ nền trên **Android và iOS**.
4. Phân biệt **nguồn chân lý (source of truth)**, bộ nhớ đệm, dữ liệu máy chủ và dữ liệu chờ đồng bộ.
5. Xây dựng hợp đồng, xử lý lỗi và chiến lược kiểm thử có thể duy trì khi sử dụng SDK gốc hoặc giải pháp đa nền tảng.

**Bối cảnh:** Khi phát triển ứng dụng Android/iOS, giao diện không nên phải biết mọi chi tiết của HTTP, cơ sở dữ liệu, quyền truy cập và bộ lập lịch nền. Tuy nhiên, tách quá nhiều lớp cho một tính năng nhỏ cũng khiến mã khó đọc. Mục tiêu của thiết kế kiến trúc là **giữ trách nhiệm rõ ràng với số lớp đủ dùng**, dựa trên nhu cầu thật của sản phẩm.

## 1. Ba khái niệm cốt lõi

| Thành phần | Trả lời câu hỏi | Trách nhiệm điển hình | Không nên đảm nhiệm |
| --- | --- | --- | --- |
| **Data source (nguồn dữ liệu)** | Lấy/ghi dữ liệu bằng cách nào và qua công nghệ nào? | Gọi API, truy vấn SQLite/Room/Core Data/SwiftData, đọc tệp, truy cập kho khóa an toàn, đọc trạng thái hệ thống | Quyết định quy tắc nghiệp vụ ở cấp sản phẩm |
| **Repository (kho truy cập dữ liệu)** | Ứng dụng nên quan sát và thay đổi dữ liệu bằng một hợp đồng nào? | Cung cấp API dữ liệu ổn định, chọn nguồn, phối hợp cache và remote, ánh xạ dữ liệu, chính sách làm mới/đồng bộ | Hiển thị thông báo UI, điều hướng màn hình |
| **Use case (tác vụ nghiệp vụ)** | Người dùng hoặc hệ thống đang thực hiện hành vi có ý nghĩa nào? | Kiểm tra quy tắc nghiệp vụ, phối hợp một hoặc nhiều repository/dịch vụ, quy định thứ tự tác vụ, trả kết quả theo ý nghĩa nghiệp vụ | Tự vẽ màn hình hoặc gọi SDK nền tảng trực tiếp khi đã có abstraction phù hợp |

Ví dụ trong ứng dụng quản lý công việc:

- **RemoteWorkSource** biết gửi yêu cầu tạo công việc lên API và phân tích phản hồi.
- **LocalWorkSource** biết lưu và đọc công việc trên thiết bị.
- **WorkRepository** cung cấp danh sách công việc mà giao diện có thể quan sát, lưu bản nháp và phối hợp đồng bộ.
- **CreateWorkUseCase** đảm bảo tiêu đề hợp lệ, kiểm tra quy tắc tạo công việc và gọi repository.
- **WorkViewModel/Presentation Model** kết nối thao tác người dùng với use case hoặc repository, tạo trạng thái hiển thị và phản hồi lỗi.

Đây là **sự phân chia trách nhiệm**, không phải bộ tên lớp bắt buộc. Một ứng dụng đơn giản có thể chỉ cần màn hình → ViewModel → repository → API; một ứng dụng ngoại tuyến có thể cần thêm local source, remote source và bộ điều phối đồng bộ.

### 1.1. Sơ đồ điển hình

~~~mermaid
flowchart TB
    UI["Màn hình Android/iOS<br/>Compose, SwiftUI hoặc UI đa nền tảng"]
    VM["ViewModel / Presentation State<br/>Trạng thái hiển thị và sự kiện"]
    UC["Use case<br/>(chỉ khi có quy tắc/điều phối đáng tách)"]
    R["Repository<br/>Hợp đồng dữ liệu, nguồn chân lý, cache và đồng bộ"]
    L["Local data source<br/>SQLite, Room, Core Data, SwiftData, tệp"]
    S["Remote data source<br/>REST, GraphQL, WebSocket..."]
    P["Platform data source<br/>Quyền, key storage, trạng thái hệ thống"]
    SY["Bộ kích hoạt đồng bộ<br/>Foreground, WorkManager, BackgroundTasks"]

    UI --> VM
    VM --> UC
    UC --> R
    VM -. "Có thể gọi trực tiếp khi đơn giản" .-> R
    R --> L
    R --> S
    R --> P
    SY --> R
    R -. "Dữ liệu cập nhật" .-> VM
~~~

Mũi tên nét đứt từ repository đến ViewModel biểu thị **dòng thay đổi dữ liệu được phát qua cơ chế quan sát**. Nó không có nghĩa repository cần giữ tham chiếu đến ViewModel. Trong mã nguồn, phụ thuộc nên hướng từ màn hình tới hợp đồng ở lớp dữ liệu/miền; **data source không phụ thuộc vào màn hình**.

### 1.2. Tách trách nhiệm khác với tách thư mục

Có dự án tạo sẵn các thư mục *domain / data / presentation*, nhưng mọi thao tác vẫn chạy trong một ViewModel khổng lồ. Đó chưa phải kiến trúc tốt. Ngược lại, một module có vài tệp được đặt gần nhau vẫn có thể dễ bảo trì nếu hợp đồng và chiều phụ thuộc rõ ràng.

Đánh giá bằng các câu hỏi cụ thể:

- Khi đổi API backend, bao nhiêu màn hình phải sửa?
- Khi chuyển từ dữ liệu mạng sang dữ liệu offline, luật nghiệp vụ có đổi không?
- Có thể kiểm thử quy tắc nghiệp vụ mà không cần chạy giao diện và mạng không?
- Trạng thái người dùng thấy có nhất quán khi kết nối chập chờn không?
- Có hiểu chính xác lớp nào chịu trách nhiệm khi dữ liệu bị trùng, mất hoặc lỗi xác thực không?

## 2. Chọn mức kiến trúc theo nhu cầu

Không cần đặt use case trước mọi lời gọi repository. Thử phân loại tính năng:

| Nhu cầu sản phẩm | Cấu trúc phù hợp để bắt đầu | Khi nào nâng cấp |
| --- | --- | --- |
| Hiển thị một trang thông tin tĩnh | UI hoặc ViewModel nhỏ đọc dữ liệu đã có | Khi cần cache, tìm kiếm, đồng bộ hoặc nhiều màn hình cùng dùng |
| Đọc danh sách chỉ từ API, có tải lại | UI → ViewModel → Repository → Remote source | Khi cần lưu cục bộ hoặc kết hợp nhiều nguồn |
| Danh sách có cache offline | UI → ViewModel → Repository → Local + Remote source | Khi cần hàng đợi ghi, giải quyết xung đột, đồng bộ nền |
| Tạo đơn có xác thực nghiệp vụ và cập nhật nhiều nguồn | UI → ViewModel → Use case → Repository(ies) | Khi có nhiều quy tắc, kiểm tra phân quyền và trạng thái phức tạp |
| Quét mã QR rồi tra cứu dữ liệu | UI → điều phối ngữ cảnh → camera/platform adapter → repository | Khi có quy tắc cấp quyền hoặc phối hợp nhiều tác vụ, đưa quy tắc vào use case |
| Đọc tùy chọn hiển thị đơn giản | UI state → Settings repository/data store | Khi tuỳ chọn ảnh hưởng nhiều nghiệp vụ hoặc cần lưu an toàn |

**Quy tắc thực dụng:** Tạo một use case khi nó đặt tên cho **hành động nghiệp vụ**, chứa **quy tắc đáng kiểm thử**, phối hợp **nhiều nguồn dữ liệu**, hoặc được dùng lại trong nhiều luồng. Nếu một lớp chỉ nhận hai tham số rồi gọi đúng một phương thức tương ứng của repository mà không thêm ý nghĩa nào, có thể chưa cần lớp đó.

**Repository** thường đáng có khi muốn che giấu vị trí và cách lấy dữ liệu, hoặc cần tái sử dụng một hợp đồng giữa nhiều màn hình. Với một thao tác rất nhỏ, dùng một service có hợp đồng rõ cũng có thể hợp lý. Tránh tạo cặp repository + interface + implementation + mapper + use case mặc định cho từng trường dữ liệu.

### 2.1. Trường hợp không cần use case

Ví dụ một màn hình đọc danh sách loại công việc từ API; giao diện chỉ hiển thị và cho tải lại:

~~~kotlin
// Kotlin: ví dụ hợp đồng dữ liệu dùng trong Android hoặc KMP.
interface WorkTypeRepository {
    suspend fun listWorkTypes(): List<WorkType>
}

class WorkTypeViewModel(
    private val repository: WorkTypeRepository
) {
    suspend fun load(): List<WorkType> =
        repository.listWorkTypes()
}
~~~

Đoạn mã chỉ mô tả đường đi dữ liệu, **không phải ViewModel Android hoàn chỉnh**: ứng dụng thật cần quản lý trạng thái loading/error và gắn coroutine vào vòng đời màn hình. Nếu tạo thêm lớp *GetWorkTypesUseCase* chỉ để gọi một dòng tương tự, lợi ích có thể rất thấp. Khi quy tắc lọc theo vai trò người dùng, hợp nhất nguồn hoặc phân trang xuất hiện, tách use case có thể trở nên hợp lý.

### 2.2. Trường hợp use case tạo ra giá trị

Một thao tác **“Lập đơn bảo trì”** có thể cần:

1. Kiểm tra người dùng thuộc nhóm được phép tạo đơn.
2. Xác thực thông tin đầu vào theo quy tắc nghiệp vụ.
3. Tạo bản ghi bền vững trên máy khi offline.
4. Thêm yêu cầu đồng bộ vào hàng đợi theo cùng giao dịch.
5. Trả kết quả có ý nghĩa: đã lưu trên máy, đang chờ đồng bộ, hoặc không thể lưu.

Đây là hành vi nghiệp vụ có đủ logic để đặt trong **CreateMaintenanceOrderUseCase**. Use case điều phối hành vi, còn repository quyết định cách ghi bền vững bằng công nghệ dữ liệu cụ thể.

## 3. Phân biệt nguồn dữ liệu và nguồn chân lý

Một ứng dụng di động có thể có nhiều nguồn:

| Nguồn | Ví dụ | Điểm mạnh | Giới hạn |
| --- | --- | --- | --- |
| **Remote** | API backend, dịch vụ đám mây | Dữ liệu chung cho nhiều thiết bị, kiểm soát nghiệp vụ tập trung | Có độ trễ, có thể mất kết nối hoặc từ chối yêu cầu |
| **Local persistent** | SQLite, Room, Core Data, SwiftData | Dữ liệu tồn tại qua lần đóng/mở ứng dụng, có thể đọc offline | Cần chính sách dung lượng, di trú schema, đồng bộ |
| **In-memory** | Cache trong tiến trình, trạng thái màn hình | Nhanh, thích hợp dữ liệu tạm | Bị mất khi tiến trình kết thúc; không thay thế lưu bền vững |
| **Thiết bị/hệ thống** | Quyền camera, kết nối, vị trí, key storage | Cung cấp dữ liệu/trạng thái thực của OS | Quyền và khả năng khác nhau theo OS, dữ liệu có thể thay đổi bất ngờ |
| **Tệp/media** | Ảnh, tài liệu người dùng chọn | Thích hợp lưu đối tượng lớn | Quyền URI, vòng đời tệp, đồng bộ và bảo mật cần xử lý riêng |

**Nguồn chân lý (source of truth)** là nguồn có thẩm quyền cho *một loại dữ liệu và phạm vi quyết định cụ thể*, chứ không nhất thiết chỉ có một nguồn cho toàn ứng dụng.

Ví dụ với ứng dụng cần làm việc offline:

- Với **danh sách hiển thị trên thiết bị**, cơ sở dữ liệu local có thể là nguồn chân lý mà UI quan sát. Remote cập nhật vào local; UI không ghép hai danh sách tùy tiện.
- Với **quyền truy cập tài khoản hoặc trạng thái đơn hàng toàn hệ thống**, backend thường là nguồn có thẩm quyền cuối cùng.
- Với **trạng thái quyền camera**, hệ điều hành là nguồn chính xác; một cờ boolean lưu từ hôm qua không còn đáng tin.
- Với **trạng thái form chưa gửi**, ViewModel/UI state có thể là nguồn tạm thời; nếu muốn phục hồi sau khi ứng dụng bị dừng, cần lưu dữ liệu thích hợp ở local.

Vì vậy, câu “luôn dùng database local làm single source of truth” cần có **ngữ cảnh**. Đó là chiến lược hợp lý cho nhiều luồng đọc offline-first, nhưng không thay thế xác thực quyền hoặc tính đúng đắn của giao dịch trên máy chủ.

### 3.1. Chiến lược đọc dữ liệu

**Online-only:** Màn hình gọi repository, repository lấy dữ liệu từ remote; khi mất mạng có trạng thái lỗi/tải lại. Phù hợp khi dữ liệu bắt buộc phải mới nhất và không thể sử dụng offline.

**Network-first với cache:** Thử remote; khi thất bại, trả cache có nhãn thời điểm cập nhật. Cần tránh hiển thị cache cũ như dữ liệu hiện tại nếu gây rủi ro.

**Offline-first với local là nguồn cho UI:** UI quan sát cơ sở dữ liệu local; repository chủ động làm mới từ remote rồi ghi local. Phù hợp danh sách, ghi chú, công việc có thể đọc/soạn offline. Cần quản lý xung đột và tình trạng đồng bộ nếu có thao tác ghi.

**Cache trong bộ nhớ:** Hữu ích để tránh gọi trùng trong một phiên hoặc tối ưu thao tác UI; không đủ để bảo đảm offline hoặc phục hồi sau khi ứng dụng bị hệ điều hành kết thúc.

Chọn chiến lược theo **mức cần nhất quán**, khả năng làm việc offline, độ nhạy dữ liệu và hành vi người dùng. Ví dụ, một số màn hình báo số dư/giao dịch phải hỏi backend để quyết định hành động cuối cùng dù vẫn có bản sao hiển thị tạm.

## 4. Hợp đồng repository bảo vệ phần còn lại của ứng dụng

Một hợp đồng tốt diễn đạt bằng **khái niệm nghiệp vụ**, thay vì tên API hay tên bảng lưu trữ.

Ví dụ cho ứng dụng nhân viên hiện trường ghi chú trong phiếu công việc:

~~~kotlin
import kotlinx.coroutines.flow.Flow

enum class SyncState {
    PENDING, SYNCED, CONFLICT, FAILED
}

data class WorkNote(
    val id: String,
    val orderId: String,
    val text: String,
    val syncState: SyncState
)

interface WorkNoteRepository {
    // Phát ra danh sách mới khi dữ liệu lưu trữ thay đổi.
    fun observeByOrder(orderId: String): Flow<List<WorkNote>>

    // Chỉ trả về sau khi bản ghi local và tác vụ chờ đồng bộ
    // đã được ghi bền vững; chưa có nghĩa server đã nhận.
    suspend fun createPending(
        orderId: String,
        text: String
    ): String

    // Chỉ chạy theo chính sách đồng bộ đã quy định.
    suspend fun synchronizePending(): SyncSummary
}

data class SyncSummary(
    val succeeded: Int,
    val retryableFailures: Int,
    val permanentFailures: Int
)
~~~

Trong hợp đồng này:

- **observeByOrder** không yêu cầu UI biết dữ liệu đến từ SQLite hay HTTP.
- **createPending** phân biệt rõ “đã lưu trên máy” với “đã đồng bộ với backend”.
- **synchronizePending** là lệnh chạy theo thời điểm thích hợp, không có lời hứa rằng OS sẽ cho phép chạy nền đúng giờ.

Hợp đồng là ví dụ thiết kế, **chưa phải mã biên dịch độc lập** nếu thiếu thư viện Kotlin coroutines và các implementation phù hợp.

### 4.1. Một use case nhỏ có quy tắc cụ thể

~~~kotlin
sealed interface AddNoteResult {
    data class SavedLocally(val noteId: String) : AddNoteResult
    data object MissingOrder : AddNoteResult
    data object MissingContent : AddNoteResult
    data object TooLong : AddNoteResult
}

class AddWorkNoteUseCase(
    private val notes: WorkNoteRepository
) {
    suspend operator fun invoke(
        orderId: String,
        rawText: String
    ): AddNoteResult {
        if (orderId.isBlank()) return AddNoteResult.MissingOrder

        val text = rawText.trim()
        if (text.isEmpty()) return AddNoteResult.MissingContent
        if (text.length > 1_000) return AddNoteResult.TooLong

        val noteId = notes.createPending(orderId, text)
        return AddNoteResult.SavedLocally(noteId)
    }
}
~~~

**Phân định rõ:**

- Use case thực hiện quy tắc nhập liệu chung cho Android và iOS.
- Repository chịu trách nhiệm ghi bản ghi thật vào kho dữ liệu và lưu yêu cầu chờ gửi.
- UI chuyển kết quả thành lời nhắc phù hợp ngôn ngữ: “Đã lưu trên thiết bị. Sẽ đồng bộ khi có kết nối”.
- Nếu kho lưu trữ bị đầy hoặc giao dịch bị lỗi, **createPending phải thất bại và báo lỗi**; không được trả SavedLocally nếu chưa ghi thành công. Sản phẩm thực tế cần bổ sung loại lỗi lưu trữ, ghi log an toàn và cách thử lại.

**Lưu ý về độ dài:** Quy tắc 1.000 ký tự trong ví dụ là giả định sản phẩm để minh họa. Phép đo độ dài bằng thuộc tính chuỗi Kotlin cũng cần được cân nhắc nếu nghiệp vụ quy định theo ký tự nhìn thấy (grapheme cluster), vì Unicode có thể gồm nhiều code point trong một ký tự hiển thị.

### 4.2. Mapper dùng khi dữ liệu bên ngoài khác mô hình nghiệp vụ

Remote trả về dạng DTO:

~~~json
{
  "note_id": "n-101",
  "work_order_id": "w-8",
  "body": "Đã kiểm tra thiết bị",
  "server_revision": 12
}
~~~

Local có thể lưu thêm các cột như **sync_state**, **client_request_id**, **updated_at**. UI chỉ cần mô hình **WorkNote** và nhãn hiển thị. Nơi chuyển đổi từ DTO/entity sang domain model nên đặt gần lớp dữ liệu, đảm bảo:

1. Quy tắc ánh xạ được kiểm thử và thống nhất.
2. Backend đổi tên trường không buộc toàn bộ ViewModel sửa.
3. Thông tin kỹ thuật như token, trạng thái HTTP hoặc đường dẫn tệp tạm không lọt vào model UI nếu không cần.
4. Không tạo mapping phức tạp khi DTO và model thực sự đơn giản, không có ranh giới thay đổi rõ.

## 5. Ví dụ thiết kế xuyên suốt: ghi chú công việc ngoại tuyến

**Tình huống:** Nhân viên bảo trì dùng điện thoại Android/iOS để ghi chú vào phiếu công việc ở khu vực có mạng không ổn định. Ghi chú phải xuất hiện ngay sau khi bấm Lưu, không mất khi rời ứng dụng, và được đồng bộ lên máy chủ sau đó. Một nhân viên khác có thể chỉnh sửa cùng phiếu trên thiết bị khác.

### 5.1. Vì sao cần local source, remote source và repository?

- **Local source:** lưu ghi chú, trạng thái đồng bộ và yêu cầu đang chờ gửi. Dùng giao dịch để đảm bảo không xảy ra tình huống đã lưu ghi chú nhưng quên lưu yêu cầu đồng bộ.
- **Remote source:** gửi tạo/cập nhật ghi chú tới backend, phân tích thành công/lỗi, tải thay đổi từ thiết bị khác.
- **Repository:** tạo bản ghi PENDING, phát dữ liệu cho UI, điều phối việc gửi và ghi phản hồi từ máy chủ vào local.
- **Use case:** xác thực quy tắc ghi chú, kiểm tra thao tác trong phạm vi quyền đã biết và trả về kết quả nghiệp vụ.
- **Bộ lập lịch:** đề xuất lúc nào gọi đồng bộ, nhưng không phải lớp quyết định ghi chú được lưu hay chưa.

Sự phân chia giúp người dùng **nhìn thấy ghi chú ngay khi local transaction hoàn tất**, không phải chờ máy chủ phản hồi. UI hiển thị trạng thái đồng bộ thật và cho phép xử lý khi có lỗi.

### 5.2. Luồng ghi và đồng bộ

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Màn hình/ViewModel
    participant UC as AddWorkNoteUseCase
    participant R as WorkNoteRepository
    participant DB as Local DB + Outbox
    participant API as Backend

    U->>UI: Bấm Lưu ghi chú
    UI->>UC: addNote(orderId, text)
    UC->>UC: Kiểm tra quy tắc
    UC->>R: createPending(...)
    R->>DB: Transaction: ghi Note + Outbox
    DB-->>R: Commit thành công
    R-->>UC: noteId
    UC-->>UI: SavedLocally(noteId)
    DB-->>UI: Flow phát bản ghi PENDING
    UI-->>U: Đã lưu trên máy; chờ đồng bộ
    Note over R,API: Khi có điều kiện mạng, phiên và lịch OS cho phép
    R->>DB: Đọc Outbox chưa hoàn thành
    R->>API: Gửi request_id ổn định
    API-->>R: Xác nhận + revision máy chủ
    R->>DB: Transaction: lưu ack + đánh dấu SYNCED
    DB-->>UI: Flow phát trạng thái mới
    UI-->>U: Đã đồng bộ
~~~

**Điểm quyết định:** “Đã lưu” được xác nhận tại **commit local**, còn “Đã đồng bộ” được xác nhận khi hệ thống đã xử lý phản hồi có thẩm quyền từ máy chủ và cập nhật trạng thái. Hai mốc có thể cách nhau nhiều phút hoặc không đạt được trong một phiên.

### 5.3. Hàng đợi ghi (outbox) và tính nguyên tử

Cấu trúc bảng minh họa:

| Bảng | Trường quan trọng | Ý nghĩa |
| --- | --- | --- |
| **work_notes** | id, work_order_id, text, local_revision, server_revision, sync_state | Dữ liệu ghi chú để UI đọc từ local |
| **outbox** | request_id, note_id, operation, payload_version, attempts, created_at, next_retry_at | Lệnh ghi cần chuyển lên backend |
| **sync_metadata** | entity_type, last_sync_token, last_success_at | Mốc đồng bộ để lấy thay đổi từ server khi API hỗ trợ |

Ví dụ thao tác ghi ở cấp thuật toán:

~~~text
BEGIN TRANSACTION
  clientNoteId = tạo UUID ổn định
  requestId = tạo UUID ổn định

  INSERT work_notes(
    id = clientNoteId,
    order_id = ...,
    text = ...,
    sync_state = "PENDING"
  )

  INSERT outbox(
    request_id = requestId,
    note_id = clientNoteId,
    operation = "CREATE_NOTE",
    attempts = 0
  )
COMMIT

=> Chỉ trả thành công khi COMMIT thành công.
~~~

Đây là **giả mã thiết kế**, không phải câu lệnh SQL chạy trực tiếp. Việc tạo ID và các thao tác thật phải chạy theo cơ chế transaction của công nghệ đã chọn.

**Vì sao cùng một transaction?** Nếu tiến trình bị hệ điều hành kết thúc đúng sau khi lưu note nhưng trước khi ghi outbox, ghi chú sẽ tồn tại mà không có việc cần gửi. Một giao dịch local gộp hai thao tác giúp loại bỏ cửa sổ lỗi này.

### 5.4. Retry không được tạo dữ liệu trùng

Mất mạng có thể xảy ra **sau khi máy chủ đã xử lý yêu cầu nhưng trước khi điện thoại nhận phản hồi**. Nếu gửi lại một yêu cầu tạo dữ liệu mới với ID mới, máy chủ có thể tạo ghi chú trùng.

Cần phối hợp hai phía:

1. Client tạo **request_id ổn định** cho một ý định ghi cụ thể và lưu cùng outbox.
2. Khi retry cùng ý định, client gửi lại **cùng request_id**.
3. Backend hỗ trợ **idempotency/deduplication** theo phạm vi phù hợp, trả về kết quả của yêu cầu đã xử lý.
4. Client chỉ xóa/đánh dấu outbox đã hoàn tất khi có chứng cứ phản hồi đủ tin cậy.

**Client ID riêng lẻ không đảm bảo idempotency** nếu backend không kiểm tra và ràng buộc tương ứng. Trong môi trường thực, cần xác định rõ phạm vi key (chẳng hạn người dùng/tổ chức + operation + request_id), thời gian lưu key, tương tác với mã lỗi và tính nguyên tử phía backend.

### 5.5. Chính sách xử lý lỗi theo nguyên nhân

| Tình huống | Repository/đồng bộ nên làm gì | UX nên hiển thị gì |
| --- | --- | --- |
| Không có kết nối | Giữ outbox, thử lại khi có điều kiện | “Đã lưu trên máy — chờ đồng bộ” |
| Timeout/5xx/transient | Retry có backoff và giới hạn, không đổi request_id | “Đang chờ đồng bộ”; cho thử lại nếu phù hợp |
| Phiên hết hạn/401 | Tạm dừng hoặc làm mới phiên theo cơ chế bảo mật; tránh lặp vô hạn | Đề nghị đăng nhập lại mà không làm mất bản ghi |
| Không đủ quyền/403 | Ngừng retry mù quáng, đưa bản ghi vào trạng thái cần xử lý | Thông báo không có quyền gửi; cho lưu/xuất nháp nếu phù hợp |
| Dữ liệu không hợp lệ/4xx nghiệp vụ | Cập nhật trạng thái lỗi có thể sửa; cần lý do để người dùng chỉnh | Giải thích trường cần sửa thay vì spinner vô hạn |
| Xung đột phiên bản/409 | Áp dụng chính sách hợp nhất hoặc yêu cầu giải quyết | Hiển thị thay đổi khác biệt, không âm thầm ghi đè |
| Ứng dụng bị dừng giữa lúc gửi | Giữ thông tin outbox bền vững; chạy lại khi có cơ hội | Khi mở lại, hiển thị trạng thái đúng và tiếp tục |
| Hết dung lượng lưu trữ | Không báo lưu thành công; giữ nội dung trong UI nếu còn có thể | Cảnh báo chưa lưu và hướng xử lý |

Các mã HTTP ở bảng là **ví dụ thông dụng**, không thay thế hợp đồng lỗi thực tế của API.

### 5.6. Xung đột: “bản mới nhất thắng” không phải lúc nào cũng đúng

Khi hai thiết bị chỉnh cùng một ghi chú:

- **Last write wins:** dễ triển khai nhưng có thể mất chỉnh sửa; timestamp thiết bị có thể lệch.
- **So sánh revision/ETag:** server từ chối cập nhật dựa trên phiên bản cũ; client cần tải bản mới và cho người dùng quyết định hoặc hợp nhất.
- **Trộn dữ liệu theo trường:** phù hợp khi hai người sửa các trường độc lập với quy tắc nghiệp vụ rõ ràng.
- **Cấu trúc hỗ trợ cộng tác chuyên sâu (ví dụ CRDT):** có thể cần khi người dùng cùng sửa nội dung thời gian thực; đi kèm độ phức tạp và chi phí đặc biệt.

Đối với ghi chú bảo trì có giá trị bằng chứng, cần ưu tiên **không làm mất dữ liệu**, lưu lịch sử thay đổi và xác định ai có quyền giải quyết xung đột. Không chọn chiến lược chỉ vì “dễ code”.

## 6. Luồng quan sát một chiều và trạng thái giao diện

Một luồng trình bày dễ kiểm soát:

~~~text
Người dùng thao tác
    ↓
UI gửi event (Save, Refresh, Retry)
    ↓
ViewModel gọi use case hoặc repository
    ↓
Repository ghi dữ liệu / cập nhật nguồn local
    ↓
Local phát dữ liệu mới
    ↓
ViewModel tạo UI state
    ↓
UI vẽ lại theo state
~~~

**UI state** thường chứa:

- Dữ liệu danh sách đang hiển thị.
- Trạng thái tải ban đầu và tải lại.
- Thông báo lỗi có khả năng phục hồi.
- Trạng thái **PENDING/SYNCED/CONFLICT** của bản ghi.
- Trạng thái tương tác tạm thời như nội dung đang gõ, hộp thoại mở/đóng.

Không nên để **ba nguồn cùng tự ý cập nhật một danh sách UI**: kết quả HTTP trực tiếp, cache ViewModel và cơ sở dữ liệu local. Với chiến lược offline-first, một đường hợp lý là **mọi cập nhật bền vững đều vào local**, sau đó UI quan sát local. Với sản phẩm online-only, repository có thể phát trạng thái từ remote mà không cần local DB.

### 6.1. Loading và trạng thái dữ liệu là hai chuyện khác nhau

Ví dụ, một màn hình có 10 công việc trong cache và đang refresh:

- **Đúng:** tiếp tục hiển thị 10 công việc, cho thấy hoạt động làm mới đang diễn ra.
- **Có thể gây ma sát:** xóa danh sách, chỉ còn spinner mỗi lần pull-to-refresh.

Tuy nhiên, với dữ liệu nhạy cảm hoặc không còn được phép truy cập, không được tiếp tục hiển thị cache chỉ để giảm ma sát. Cache cần chính sách **hết hạn, xác thực quyền truy cập và xóa khi đổi tài khoản**.

### 6.2. Vòng đời và subscription

Trên Android, UI thường thu thập luồng dữ liệu theo vòng đời (ví dụ cơ chế lifecycle-aware với Flow/StateFlow). Trên iOS, UI có thể quan sát state bằng Combine, async sequence hoặc cơ chế quan sát của SwiftUI. Framework đa nền tảng có cách riêng để quản lý subscription.

**Nguyên tắc chung:** Đừng tự giữ kết nối quan sát hoặc tác vụ vô hạn trong một màn hình đã bị hủy; đừng mặc định màn hình sẽ tồn tại đến khi request hoàn thành. Những tác vụ buộc phải tồn tại lâu hơn màn hình nên được quản lý ở phạm vi phù hợp và có cơ chế phục hồi.

## 7. Đồng bộ nền là bài toán hệ điều hành

Repository có thể cung cấp hàm **synchronizePending()**, nhưng lớp nào quyết định *khi nào* chạy phải tôn trọng từng OS:

| Đặc điểm | Android | iOS |
| --- | --- | --- |
| Khởi động khi mở ứng dụng | Có thể chủ động làm mới khi phiên và mạng cho phép | Tương tự, với vòng đời của scene/app |
| Công việc bền vững, có điều kiện | WorkManager thường phù hợp cho tác vụ có thể trì hoãn và cần thử lại | BackgroundTasks/BGTaskScheduler hỗ trợ các trường hợp thích hợp; hệ thống quyết định thời điểm |
| Tác vụ gửi dữ liệu ngắn khi app đang hoạt động | Coroutine/công việc gắn đúng scope | Swift concurrency/Task gắn đúng vòng đời |
| Chạy nền khi người dùng rời app | Có giới hạn do pin, chính sách nền, loại tác vụ và phiên bản OS | Có giới hạn chặt; một số chuyển dữ liệu nền phù hợp API chuyên dụng |
| Đảm bảo chạy đúng mỗi vài phút | Không thể cam kết cho công việc nền thông thường | Không thể cam kết cho công việc nền thông thường |

**Không đặt lời hứa “cứ đúng 5 phút sẽ đồng bộ” trong hợp đồng repository.** Hãy thiết kế yêu cầu theo ngôn ngữ phù hợp thực tế: dữ liệu lưu local an toàn, gửi khi người dùng mở ứng dụng hoặc OS cấp cơ hội, retry có giới hạn, trạng thái hiển thị rõ, và có cách chủ động thử lại khi cần.

Một thiết kế tốt thường tách:

- **Sync coordinator:** quyết định tác vụ nào đang chờ, thứ tự, hạn chế đồng thời, retry và lỗi.
- **Repository:** cung cấp hợp đồng cập nhật/quan sát dữ liệu và đảm bảo tính nhất quán.
- **Scheduler adapter:** đăng ký công việc bằng API Android/iOS, không mang quy tắc nghiệp vụ.
- **Authentication/session service:** cấp thông tin truy cập hợp lệ; khi không hợp lệ, ngừng hoặc chuyển trạng thái thích hợp.

Nếu ứng dụng chỉ làm mới khi mở màn hình và không có thao tác ghi offline, nhiều lớp trong số này có thể **không cần thiết**.

## 8. Tích hợp quyền, dữ liệu nhạy cảm và thiết bị

Không nên coi mọi API nền tảng như một “data source” thông thường rồi lưu kết quả vô thời hạn:

- **Quyền camera/vị trí/thông báo** có thể bị thay đổi trong cài đặt OS. Kiểm tra quyền vào thời điểm gọi chức năng; trạng thái cache chỉ để hỗ trợ hiển thị, không thay thẩm quyền của OS.
- **Token, khóa bí mật và dữ liệu nhạy cảm** cần cơ chế lưu trữ được bảo vệ phù hợp (Android Keystore/hệ thống lưu khóa an toàn, iOS Keychain), chính sách thu hồi phiên và phân quyền máy chủ. Repository có thể phụ thuộc vào **SecureSessionStore** nhưng không nên làm lộ token ra UI.
- **Camera/ảnh** thường trả URI, URL hoặc tệp có vòng đời và quyền riêng. Nếu muốn gửi sau, bảo đảm ứng dụng có quyền truy cập thích hợp hoặc chuyển tài liệu vào vùng lưu có quản lý.
- **Vị trí và cảm biến** thường là nguồn sự kiện biến động, không phải “bảng dữ liệu luôn chính xác”. Cần yêu cầu quyền ở thời điểm phù hợp và xử lý khả năng không được cấp.

Ví dụ ranh giới:

~~~text
Use case: Tạo biên bản kèm ảnh
    → PhotoPickerPort: Người dùng chọn ảnh qua API OS
    → AttachmentRepository: Sao chép và lưu tệp trong vùng quản lý
    → ReportRepository: Ghi biên bản và liên kết attachment
    → UploadCoordinator: Xếp lịch gửi và trạng thái upload
~~~

Luồng này mô tả trách nhiệm, **không bắt buộc** mọi ứng dụng phải có bốn interface riêng. Nếu sản phẩm chỉ chọn một ảnh rồi tải lên khi đang mở màn hình, số lớp triển khai có thể ít hơn.

## 9. Repository trên Android, iOS và dự án đa nền tảng

### 9.1. Android native

Một cách phổ biến là ViewModel quản lý state; repository phối hợp local/remote; database dùng Room/SQLite; bất đồng bộ bằng coroutine và Flow; WorkManager được dùng khi tác vụ nền phù hợp loại công việc.

**Điểm cần kiểm thử:** tái tạo Activity/Compose screen, tiến trình bị hủy, quyền bị thu hồi, chuyển tài khoản, thay đổi cấu trúc database, và hành vi dưới chế độ tiết kiệm pin.

### 9.2. iOS native

SwiftUI/ViewModel hoặc lớp state tương đương tương tác với repository/service; lưu dữ liệu có thể dùng SwiftData, Core Data, SQLite hoặc cách khác; bất đồng bộ bằng async/await, AsyncSequence hoặc công cụ phù hợp; nền dùng API hệ thống tùy tác vụ.

**Điểm cần kiểm thử:** app/scene vào nền, ứng dụng bị hệ thống kết thúc, trạng thái lưu khi quay lại, truy cập Keychain, Universal Links nếu có đăng nhập, và hành vi khi scheduler không chạy đúng lúc mong muốn.

### 9.3. Kotlin Multiplatform (KMP)

Có thể chia sẻ **domain model, use case, interface repository** và cả một phần implementation nếu thư viện dữ liệu có hỗ trợ nền tảng; để riêng adapter database, bảo mật hoặc scheduler khi cần. Mã KMP không tự động khiến background task hoạt động như nhau trên Android và iOS.

Một lựa chọn thực dụng là **UI native riêng, use case/repository chung** nếu nhóm ưu tiên trải nghiệm đặc thù hai OS. Nếu dùng Compose Multiplatform, có thể chia sẻ UI thêm theo nhu cầu.

### 9.4. Flutter, React Native, .NET MAUI

Có thể chia sẻ phần lớn hợp đồng repository và các quy tắc nghiệp vụ bằng Dart, TypeScript hoặc C#. Local/remote implementation thường cũng chia sẻ được nhiều mã, nhưng phần truy cập key storage, quyền, tệp, background scheduler hoặc thông báo vẫn phụ thuộc thư viện và lớp tích hợp nền tảng.

**Tiêu chí chọn không phải số interface có thể dùng chung**, mà là:

1. Tính đúng đắn của dữ liệu khi mất mạng, đổi thiết bị và thay đổi phiên.
2. Khả năng bảo trì adapter Android/iOS và xử lý lỗi từ SDK.
3. Chất lượng trải nghiệm và hiệu năng trên thiết bị thật.
4. Năng lực đội ngũ và chi phí kiểm thử/phát hành.

## 10. Kiểm thử từng ranh giới với chi phí hợp lý

| Lớp cần kiểm chứng | Loại kiểm thử | Ví dụ |
| --- | --- | --- |
| Use case | Unit test với repository giả | Ghi chú rỗng bị từ chối; ghi chú hợp lệ gọi createPending đúng một lần |
| Repository và local data source | Integration test với DB thật trong môi trường phù hợp | Ghi note + outbox cùng commit; lỗi giữa chừng không tạo trạng thái nửa vời |
| Remote source và backend contract | Contract/integration test | Mapping JSON, mã lỗi, idempotency, revision và phân trang |
| Sync coordinator | Test trạng thái và retry có kiểm soát | Timeout sau khi server đã ghi rồi retry không tạo dữ liệu trùng |
| ViewModel/UI | UI/state test | Lưu local thành công hiển thị “Chờ đồng bộ”, không hiển thị “Đã đồng bộ” |
| Thiết bị Android/iOS | Kiểm thử thực tế | Đổi app, thoát, mất mạng, rút quyền, đổi tài khoản và khởi động lại |

### 10.1. Bốn ca kiểm thử không thể bỏ qua với offline-first

**Ca A — Ghi offline có tính nguyên tử**

- **Given:** điện thoại không có mạng, local DB hoạt động.
- **When:** người dùng lưu ghi chú hợp lệ.
- **Then:** dữ liệu local và outbox được ghi cùng transaction; app hiển thị PENDING; đóng/mở lại vẫn thấy ghi chú.

**Ca B — Không báo thành công khi chưa lưu**

- **Given:** kho dữ liệu không thể commit (ví dụ giả lập hết dung lượng).
- **When:** người dùng bấm Lưu.
- **Then:** use case/repository trả lỗi thích hợp; UI không hiển thị “Đã lưu”; dữ liệu nhập đang soạn còn nếu có thể phục hồi.

**Ca C — Retry không tạo dữ liệu trùng**

- **Given:** server đã xử lý yêu cầu nhưng phản hồi bị mất.
- **When:** cùng outbox được gửi lại với cùng request_id.
- **Then:** backend không tạo thêm bản ghi; client cuối cùng nhận/đối chiếu cùng kết quả, cập nhật local chính xác.

**Ca D — Đổi tài khoản không lộ dữ liệu**

- **Given:** người dùng A đã có cache cục bộ.
- **When:** đăng xuất A và đăng nhập B.
- **Then:** chính sách tách dữ liệu được thực thi; B không thấy dữ liệu riêng của A; token và tác vụ đồng bộ của A không được dùng cho B.

Những ca này kiểm tra **hành vi quan trọng**, không chỉ xác nhận có một class mang tên Repository.

### 10.2. Đánh giá khả năng quan sát và sửa lỗi

Ghi log sự kiện **có cấu trúc nhưng tránh dữ liệu nhạy cảm**: loại thao tác, trạng thái đồng bộ, số lần retry, loại lỗi, thời gian xử lý, phiên bản schema/API. Không đưa token, mật khẩu, nội dung ghi chú cá nhân hoặc thông tin định danh không cần thiết vào log.

Có thể quan sát: tỷ lệ bản ghi chờ đồng bộ lâu hơn ngưỡng sản phẩm đặt ra, số outbox thất bại lâu dài, tỷ lệ lỗi 401/409, thời gian từ lưu local đến xác nhận server, lỗi di trú dữ liệu và số lần crash liên quan thao tác lưu.

## 11. Các sai lầm kiến trúc thường gặp

**1. Đặt truy vấn SQL và gọi API trực tiếp trong màn hình.** Khó tái sử dụng, khó kiểm thử, logic bị trùng ở Android/iOS. Chuyển truy cập dữ liệu qua hợp đồng riêng khi có giá trị bảo trì.

**2. Tạo use case một dòng cho mọi getter/setter.** Tăng số tệp nhưng không tạo ranh giới nghiệp vụ. Bắt đầu tối giản, tách lớp khi có quy tắc hoặc phối hợp đáng đặt tên.

**3. Repository chỉ là tên khác của HTTP client.** Nếu mọi màn hình đều hiểu trạng thái HTTP, cache và đường dẫn, repository chưa che giấu được thay đổi. Hãy thiết kế hợp đồng hướng đến miền nghiệp vụ.

**4. Dùng dữ liệu từ UI cache và database như hai nguồn chân lý.** Gây hiển thị trạng thái cũ, đè thay đổi, khó hiểu khi refresh. Xác định đường cập nhật chính và phạm vi nguồn chân lý.

**5. Ghi note trước, ghi outbox ở lần gọi khác.** Rủi ro mất yêu cầu đồng bộ nếu ứng dụng bị kết thúc ở giữa. Dùng transaction khi hai thao tác phải thành công hoặc thất bại cùng nhau.

**6. Retry vô hạn mọi lỗi.** Lỗi quyền hoặc dữ liệu sai thường không tự hết khi thử lại. Phân loại lỗi và cho hướng khắc phục.

**7. Đồng bộ xong nhưng chưa có idempotency.** Mạng bị đứt sau khi server xử lý có thể khiến tạo dữ liệu trùng. Cần hợp đồng client–server cho việc thử lại.

**8. Nghĩ rằng dùng Flutter/React Native/KMP thì không cần xét giới hạn OS.** Quyền truy cập, vòng đời và lịch nền vẫn do Android/iOS kiểm soát.

**9. Dùng một repository khổng lồ cho mọi nghiệp vụ.** Khó hiểu phạm vi, tăng phụ thuộc và rủi ro khi thay đổi. Chia theo **nhóm dữ liệu và khả năng nghiệp vụ có liên hệ**, không chia tùy tiện theo số lượng màn hình.

**10. Không đo kích thước cache, tính mới và quyền truy cập.** Cache có thể gây rủi ro lưu dữ liệu cũ, thiếu dung lượng hoặc lộ thông tin khi đổi tài khoản. Thiết kế cả chính sách xóa/hết hạn.

## 12. Bài tập tự thực hành

**Đề bài:** Một đội phát triển ứng dụng giao việc cho Android và iOS, có các chức năng sau:

- Xem danh sách công việc của nhóm; cần mở được danh sách đã tải trong lúc mất mạng.
- Tạo ghi chú công việc khi offline; nếu lưu thành công phải thấy ghi chú ngay.
- Khi có kết nối, gửi ghi chú lên server; trường hợp gửi lại không được tạo ghi chú trùng.
- Người dùng có thể đăng nhập tài khoản khác trên cùng thiết bị.
- Quản lý muốn ứng dụng “tự đồng bộ đúng mỗi 5 phút” kể cả khi app không mở.

Nhóm định thiết kế một **TaskRepository** duy nhất làm cả HTTP, SQLite, camera, thông báo, đăng nhập, đồng bộ nền và sinh thông báo UI.

### Câu hỏi

1. Vẽ sơ đồ luồng UI → lớp nghiệp vụ → repository → nguồn dữ liệu phù hợp với yêu cầu trên.
2. Những chức năng nào cần use case? Những chức năng nào có thể gọi repository trực tiếp?
3. Chọn nguồn chân lý cho **danh sách hiển thị**, **quyền truy cập tài khoản**, **trạng thái quyền hệ điều hành**; giải thích vì sao không nhất thiết là một nguồn.
4. Mô tả transaction local cần có khi tạo ghi chú và cơ chế tránh tạo trùng khi retry.
5. Điều chỉnh yêu cầu đồng bộ “đúng mỗi 5 phút” thành tiêu chí nghiệm thu thực tế.
6. Đề xuất ít nhất năm ca kiểm thử có ý nghĩa cho Android và iOS.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Ranh giới đề xuất:** UI/ViewModel gọi **CreateNoteUseCase** khi ghi note; use case kiểm tra quy tắc rồi gọi **NoteRepository**. Repository dùng **LocalNoteSource** và **RemoteNoteSource**, đồng thời phối hợp outbox. Một **SyncCoordinator** và adapter lịch nền theo OS kích hoạt đồng bộ. Đăng nhập là trách nhiệm của auth/session service riêng; UI nhận trạng thái hiển thị từ ViewModel.

**Không cần mọi thứ thành use case:** đọc danh sách đã lưu có thể chỉ là ViewModel → TaskRepository.observeTasks(). Khi tác vụ tạo ghi chú cần kiểm tra hợp lệ, lưu bền vững và quản lý yêu cầu đồng bộ, CreateNoteUseCase giúp tập trung quy tắc nghiệp vụ.

**Nguồn chân lý:** danh sách offline-first lấy local DB để UI quan sát; quyền truy cập do backend xác nhận; quyền camera/thông báo do OS quyết định. Cache không ghi đè thẩm quyền các nguồn này.

**Transaction:** insert note PENDING và insert outbox cùng một giao dịch; chỉ báo “Đã lưu” sau commit. Mỗi outbox có request_id ổn định; backend phải hỗ trợ idempotency/deduplication theo scope phù hợp; client không tự đổi request_id khi thử lại cùng ý định.

**Đồng bộ nền:** nêu “gửi khi đang dùng app, khi có mạng hoặc khi OS cho phép; có retry và trạng thái chờ; không mất dữ liệu”. Không cam kết chính xác từng 5 phút cho công việc nền thông thường trên cả hai OS.

**Kiểm thử:** offline + restart; lỗi commit không báo thành công; timeout sau khi server xử lý rồi retry không trùng; chuyển tài khoản không lộ cache; 401/403 không retry vô hạn; 409 không ghi đè âm thầm; OS trì hoãn đồng bộ nhưng người dùng vẫn xem được ghi chú local.

</details>

## 13. Checklist thiết kế repository/use case/data source

- [ ] Biết rõ tính năng nào **cần** tách use case và lý do cụ thể.
- [ ] Repository mô tả dữ liệu bằng ngôn ngữ nghiệp vụ, che giấu công nghệ lưu trữ.
- [ ] Từng loại dữ liệu có nguồn chân lý và chính sách làm mới/ghi rõ ràng.
- [ ] UI không tự phối hợp HTTP, local DB và cache như ba bản dữ liệu ngang quyền.
- [ ] Nếu ghi offline, transaction đảm bảo bản ghi local và outbox nhất quán.
- [ ] Phân biệt lưu thành công trên thiết bị với server đã đồng bộ.
- [ ] Retry có backoff, phân loại lỗi và idempotency phía client–backend.
- [ ] Có chiến lược xung đột và phân biệt dữ liệu giữa các tài khoản.
- [ ] Tác vụ nền dùng cơ chế phù hợp với Android/iOS, không hứa thời điểm OS không bảo đảm.
- [ ] Token, quyền và dữ liệu nhạy cảm được xử lý qua cơ chế bảo vệ phù hợp.
- [ ] Kiểm thử rule nghiệp vụ, database transaction, hợp đồng API và các tình huống thiết bị thực.
- [ ] Không thêm lớp, interface hoặc mapper nếu không tạo giá trị cho khả năng thay đổi/kiểm thử.

## Tài liệu tham khảo chính thức

1. [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture).
2. [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer).
3. [Android Developers — Domain layer](https://developer.android.com/topic/architecture/domain-layer).
4. [Android Developers — Build an offline-first app](https://developer.android.com/topic/architecture/data-layer/offline-first).
5. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent/getting-started).
6. [Kotlin — Kotlin Multiplatform overview](https://kotlinlang.org/docs/multiplatform/kmp-overview.html).
7. [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata).
8. [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).
9. [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services).
