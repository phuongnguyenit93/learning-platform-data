# Thiết kế API client tách khỏi giao diện và logic nghiệp vụ

## 1. Vấn đề: màn hình không nên trở thành một HTTP client

Một ứng dụng di động hiển thị danh sách ghi chú. Phiên bản đầu tiên của nhóm lập trình gọi HTTP ngay trong sự kiện mở màn hình, parse JSON, lưu token, xử lý lỗi và thay đổi giao diện trong cùng một lớp `Activity` hoặc `UIViewController`. Cách làm này có vẻ nhanh ở bản thử nghiệm, nhưng khi sản phẩm cần **đăng nhập, lưu ngoại tuyến, phân trang, retry, kiểm thử và phát hành Android/iOS**, mỗi thay đổi trở nên khó kiểm soát.

Ví dụ, yêu cầu “đọc danh sách ghi chú khi không có mạng” đáng lẽ là quyết định về **nguồn dữ liệu**; nhưng nếu màn hình gọi trực tiếp `GET /notes` thì ứng dụng buộc phải viết lại nhiều UI để dùng cache. Hoặc API trả HTTP 401: ViewController phải biết cơ chế làm mới phiên đăng nhập, điều mà màn hình vốn chỉ cần biết là “phải đăng nhập lại”. Khi mạng trả kết quả chậm, callback của màn hình đã đóng có thể cập nhật nhầm view cũ.

Chủ đề này thuộc chương **API và kết nối mạng** trong module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS với SDK gốc, quản lý vòng đời, quyền, offline và tác vụ nền. Mục tiêu không phải che toàn bộ networking sau những class đặt tên đẹp; mục tiêu là thiết kế **hợp đồng phụ thuộc hợp lý** để UI không chịu trách nhiệm giao thức HTTP và logic nghiệp vụ không phụ thuộc SDK giao diện.

### Sau bài này, bạn có thể

1. Phân biệt nhiệm vụ của UI, state holder/ViewModel, use case, repository, remote data source, HTTP API client và transport.
2. Thiết kế dependency đi **từ lớp điều phối đến abstraction** thay vì để domain import Retrofit, OkHttp, `URLSession` hoặc `UIViewController`.
3. Tách **DTO**, domain model và UI model; đặt việc ánh xạ và validation ở đúng ranh giới.
4. Xây API client mẫu trên Android bằng Kotlin/Retrofit và iOS bằng Swift/URLSession.
5. Xử lý status code, lỗi mạng, timeout, cancellation, authentication, retry, pagination và dữ liệu ngoại tuyến theo chính sách rõ.
6. Thay API thật bằng fake/stub trong unit test và kiểm tra hợp đồng HTTP bằng integration test.
7. Chọn mức độ abstraction tương xứng với quy mô ứng dụng, tránh mô hình hóa quá mức.

### Ví dụ xuyên suốt

Ứng dụng **Sổ tay công việc** dùng API giả định:

~~~text
GET https://api.example.org/v1/notes?cursor=...
Authorization: Bearer <access-token>

200 OK
{
  "items": [
    {
      "id": "N-101",
      "title": "Kiểm tra thiết bị",
      "updated_at": "2026-12-15T08:30:00Z",
      "sync_status": "synced"
    }
  ],
  "next_cursor": null
}
~~~

`api.example.org` là **domain ví dụ**, không phải endpoint thực đang vận hành. Mã người dùng, tài khoản và token nếu có đều chỉ là dữ liệu minh họa. Các ví dụ code tập trung vào kiến trúc, chưa thay thế cấu hình bảo mật/phát hành đầy đủ.

## 2. Bản đồ phụ thuộc: tách *điều gì cần làm* khỏi *gọi HTTP như thế nào*

Một cách phân tách điển hình:

~~~mermaid
flowchart TB
    UI[Compose / Android Views / SwiftUI / UIKit] --> STATE[Screen state holder / ViewModel]
    STATE --> USE[Use case: GetNotes]
    USE --> PORT[NotesRepository interface]
    DATA[DefaultNotesRepository] -. implements .-> PORT
    DATA --> LOCAL[Local data source: Room / SQLite / Core Data]
    DATA --> REMOTE[RemoteNotesDataSource]
    REMOTE --> CLIENT[HTTP API client: Retrofit / URLSession]
    CLIENT --> TRANSPORT[Transport + TLS + auth header]
    TRANSPORT --> SERVER[Authenticated backend]
    LOCAL --> DATA
    REMOTE --> DATA
    DATA --> STATE
~~~

Sơ đồ thể hiện **vai trò và luồng dữ liệu**, không bắt buộc mọi lớp đều là một file/class. Đường phụ thuộc ở mã nguồn có thể khác chiều gọi runtime: domain sở hữu một `NotesRepository` interface, còn data module cung cấp implementation cho interface đó. Điều quan trọng là **domain không cần import HTTP SDK**.

| Lớp | Biết về điều gì? | Trách nhiệm chính | Không nên biết về |
|---|---|---|---|
| **UI** | Dữ liệu đã sẵn sàng để hiển thị, hành động người dùng. | Render loading/content/empty/error, phát event, accessibility. | Endpoint, HTTP code, token refresh, JSON. |
| **State holder/ViewModel** | Screen state, refresh, selection và lifecycle của UI. | Gọi use case, chuyển kết quả sang UI state, tránh kết quả lỗi thời. | Cách URLSession/OkHttp tạo socket, cấu trúc JSON thô. |
| **Use case/domain service** | Quy tắc nghiệp vụ, quyền ở mức mô hình, điều kiện thao tác. | Thực hiện hành động như `GetNotes`, `CreateNote`, kiểm tra điều kiện nghiệp vụ. | `Activity`, `UIViewController`, HTTP DTO/annotation. |
| **Repository abstraction** | Hợp đồng lấy/lưu dữ liệu dạng domain. | Che nguồn dữ liệu và biểu diễn kết quả phù hợp. | Chi tiết màn hình hoặc công cụ hiển thị. |
| **Repository implementation** | Quy tắc kết hợp local/remote, cache, đồng bộ. | Map DTO↔domain, source of truth, consistency, fallback. | Quyết định nút nào hiển thị màu gì. |
| **Remote data source/API client** | Endpoint, method, request/response, serialization. | Gửi/nhận HTTP, kiểm tra HTTP contract, map lỗi kỹ thuật. | Workflow điều hướng, hiển thị snackbar. |
| **Transport/configuration** | TLS, timeout, session, connection pooling, interceptors. | Cấu hình HTTP stack, logging an toàn, token injection. | Quy tắc “ghi chú nào được hiển thị trên tab hiện tại”. |
| **Backend** | Auth/authorization thật, dữ liệu có thẩm quyền, transaction. | Trả response theo contract và thực thi nghiệp vụ được ủy quyền. | Tin rằng client đã kiểm tra mọi trường hợp. |

**Không có quy tắc “mỗi màn hình phải có 7 lớp”.** Một ứng dụng nhỏ đọc dữ liệu công khai có thể chỉ cần UI → ViewModel → Repository → HTTP adapter. Nếu logic chưa đủ phức tạp, use case riêng có thể được thêm khi xuất hiện một hành động nghiệp vụ cần tái sử dụng. **Tách theo trách nhiệm và hướng phụ thuộc, không theo số lớp.**

### 2.1. Domain port ở bên trong, implementation ở bên ngoài

Trong kiến trúc clean/hexagonal, thường đặt một interface `NotesRepository` ở domain hoặc application layer. Domain/Use case gọi interface đó. Module data phụ thuộc vào interface để hiện thực bằng Room/Retrofit hoặc SQLite/URLSession. Cấu hình DI ở composition root nối hai bên.

~~~text
Domain:
  Note, GetNotes, NotesRepository (interface)

Data:
  NotesDto, NotesApi, RemoteNotesDataSource,
  DefaultNotesRepository, local database

Presentation:
  NotesViewModel, NotesUiState, NotesScreen

Composition root:
  xây HTTP client + database + repository + use case + ViewModel
~~~

Khi API chuyển từ REST sang GraphQL hoặc backend đổi trường JSON, chỉ những phần **adapter và mapper bị ảnh hưởng** mới cần sửa nếu domain contract không đổi. UI test vẫn dùng fake repository và không cần bắt đầu web server.

### 2.2. Những import nên tránh

| Tệp | Import “đáng ngờ” | Vì sao cần xem lại |
|---|---|---|
| `Note.kt` domain | `retrofit2.http.GET`, `android.content.Context`. | Domain model bị khóa vào transport/Android framework. |
| `GetNotesUseCase.swift` | `UIKit`, `URLSession`. | Use case không còn chạy độc lập UI/network adapter. |
| `NotesViewModel.kt` | `JSONObject`, URL string và Bearer token literal. | State holder đang parse transport và quản lý credential. |
| `NotesCell.swift` | `URLSession.shared.data(...)` trong `cellForItemAt`. | Cell reuse tạo request lặp, khó hủy và test. |
| `NotesApiClient` | `NavController`, `UINavigationController` hoặc `SnackbarHostState`. | API client đang phụ thuộc quyết định presentation. |

Không phải mọi import Android/Apple trong data module đều sai: `Room` và `URLSession` là SDK hợp lệ **ở lớp hạ tầng**. Lỗi xảy ra khi chúng tràn sang domain và khiến mọi use case hoặc UI phải biết cách dựng HTTP request.

## 3. Phân biệt API client, data source, repository và use case

Các tên này dễ bị dùng lẫn nhau. Một cách đặt ranh giới nhất quán:

**API client** là adapter của **giao thức HTTP**: request method, URL, header, body, JSON và response code. Ví dụ:

~~~text
HTTPNotesAPI.fetchNotes(cursor) -> NotesPageDTO
~~~

**Remote data source** có thể bọc API client để phục vụ một nhóm dữ liệu, xử lý network-specific policy và mapping response kỹ thuật:

~~~text
RemoteNotesDataSource.loadPage(cursor) -> RemotePageDTO
~~~

**Repository** nói bằng ngôn ngữ sản phẩm và che nguồn dữ liệu:

~~~text
NotesRepository.listNotes() -> List<Note>
NotesRepository.observeNotes() -> Flow<List<Note>>
NotesRepository.refresh() -> RefreshResult
~~~

**Use case** ghép những điều kiện nghiệp vụ:

~~~text
GetVisibleNotes(account, filter)
CreateNote(validatedDraft)
ArchiveNote(noteId)
~~~

Một project đơn giản có thể gộp remote data source và API client nếu không có thêm giá trị từ lớp trung gian. Nhưng **repository nên không trả `Response<ResponseBody>` hoặc một `URLSessionTask` cho UI**, vì như thế toàn bộ implementation của HTTP đã rò qua interface.

### 3.1. Ví dụ hai API trả cùng nội dung nhưng khác contract

Backend A:

~~~json
{"notes":[{"note_id":"N-101","subject":"Kiểm tra thiết bị"}]}
~~~

Backend B:

~~~json
{"items":[{"id":"N-101","title":"Kiểm tra thiết bị"}]}
~~~

Ứng dụng có thể dùng chung domain model:

~~~text
Note(id = "N-101", title = "Kiểm tra thiết bị")
~~~

Nếu ViewModel nhận JSON thô, toàn bộ màn hình phải cập nhật khi đổi API. Nếu data source/map adapter chuyển A hoặc B về `Note`, UI vẫn nhận cùng hợp đồng. Đây là **anti-corruption boundary**: cách gọi của backend không quyết định tên/loại đối tượng trong domain.

### 3.2. Interface trả kết quả như thế nào?

Có hai chiến lược phổ biến:

1. **Return + throw:** `suspend fun listNotes(): List<Note>` hoặc Swift `async throws -> [Note]`. Lớp trên xử lý lỗi đã được ánh xạ. Ưu điểm đơn giản, kết hợp tốt với coroutine/task cancellation.
2. **Typed result/sealed outcome:** ví dụ `Result.Success(data)`, `Result.Failure(reason)`, và các trạng thái phù hợp. Ưu điểm dễ bắt buộc xử lý các lỗi thuộc domain; phải phân biệt lỗi có thể tiếp tục công việc với **cancellation signal** của runtime.

Không biến **mọi HTTP code thành một enum UI state** trong domain. `404` khi tải một ghi chú có thể thành `NoteNotFound`; `404` của endpoint sai là lỗi integration. Tương tự, `409` khi revision xung đột có ý nghĩa khác `409` khi idempotency key đang xử lý. Mapping cần dựa vào **endpoint + response contract**, không chỉ số status.

## 4. DTO, domain model và UI model là ba hợp đồng khác nhau

Một cách làm phổ biến là dùng luôn DTO của Retrofit hoặc `Decodable` làm model cho màn hình. Điều đó giảm code ban đầu, nhưng dễ khiến UI phụ thuộc vào tên trường JSON, nullability và những thay đổi không liên quan trải nghiệm.

| Loại | Ví dụ trường | Owner | Chu kỳ thay đổi |
|---|---|---|---|
| **DTO (transport)** | `updated_at`, `sync_status`, `next_cursor`. | API contract/backend. | Khi endpoint/API version đổi. |
| **Domain model** | `updatedAt: Instant/Date`, `SyncState`. | Application/domain. | Khi khái niệm nghiệp vụ đổi. |
| **UI model** | `subtitle="15/12 · Đã đồng bộ"`, `showRetry=false`. | Presentation. | Khi bố cục, locale, màn hình hoặc accessibility đổi. |

### 4.1. Quy tắc mapping

- **DTO → domain:** parse giá trị, validate ID, biến timestamp sang kiểu thời gian có nghĩa, xử lý enum chưa biết và field nullable theo contract.
- **Domain → UI:** tạo text/locale format, hiển thị trạng thái loading/empty/error, quyết định icon và hành động từ policy được cung cấp.
- **Domain → request DTO:** dùng kiểu/field mà server cần, không đưa object UI hoặc formatting đã địa phương hóa vào JSON.

Ví dụ server gửi `"updated_at": "2026-12-15T08:30:00Z"`. DTO giữ string đúng contract, domain chuyển thành kiểu thời gian có timezone được định nghĩa rõ. **UI mới quyết định** hiển thị `"15:30"` theo múi giờ máy người dùng hoặc theo quy tắc kinh doanh; không định dạng thời gian thành chuỗi cố định ngay trong API client.

### 4.2. Không lặng lẽ bịa dữ liệu khi response sai

Nếu backend gửi `id=null` cho ghi chú bắt buộc có ID, đừng đặt `id=""` rồi coi là record hợp lệ. Hợp đồng domain cần chỉ rõ **lỗi dữ liệu** hoặc chính sách bỏ record có telemetry theo phạm vi phù hợp. Với danh sách 500 item, có thể sản phẩm cho phép bỏ 1 record malformed và thông báo; với bảng giao dịch tài chính, bỏ record im lặng có thể nguy hiểm.

Đừng dùng `!!` trong mapper cho mọi trường bắt buộc vì một response lỗi có thể crash màn hình. Nhưng cũng đừng `try?` nuốt hết lỗi decoding rồi trả `emptyList()`: UI sẽ hiển thị **“Không có ghi chú”** trong khi API thực sự hỏng.

## 5. Một yêu cầu đi xuyên các lớp như thế nào?

### 5.1. Luồng tải danh sách

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant V as NotesScreen
    participant VM as NotesViewModel
    participant UC as GetNotes / Repository
    participant C as HTTP Notes API
    participant S as Backend
    U->>V: Mở danh sách
    V->>VM: onStart / refresh
    VM->>UC: listNotes()
    UC->>C: GET /v1/notes
    C->>S: HTTPS + auth
    S-->>C: HTTP 200 + JSON DTO
    C-->>UC: DTO đã parse
    UC-->>VM: List<Note> domain
    VM-->>V: NotesUiState.Content
    V-->>U: Hiển thị hàng / accessibility
~~~

**Vị trí mapping trong sơ đồ được đơn giản hóa**: thực tế remote client trả DTO cho repository implementation, mapper của repository chuyển thành `Note` trước khi trả cho use case/state holder. Điều quan trọng là **màn hình không tự parse JSON hoặc tự tạo auth header**.

### 5.2. Luồng lỗi

~~~mermaid
flowchart LR
    Req[Repository.loadNotes] --> Net[HTTP adapter]
    Net --> R{Kết quả}
    R -->|2xx + dữ liệu hợp lệ| D[DTO -> Domain]
    R -->|401| Auth[Auth service: refresh hoặc sign-in]
    R -->|403| NoPermission[Không có quyền]
    R -->|404| NotFound[Không tìm thấy theo endpoint]
    R -->|429/503| Retry[Chính sách Retry-After/backoff]
    R -->|Timeout / offline| Offline[Cache hoặc lỗi kết nối]
    R -->|JSON không hợp lệ| Contract[Contract/decoding error]
    D --> State[State holder]
    Auth --> State
    NoPermission --> State
    NotFound --> State
    Retry --> State
    Offline --> State
    Contract --> State
~~~

Một số lỗi có thể được phục hồi ngay trong repository/adapter (ví dụ refresh token một lần theo contract), nhưng **UI vẫn cần nhìn thấy trạng thái domain có ý nghĩa** nếu người dùng phải đăng nhập lại hoặc retry. Không trả chuỗi lỗi tùy ý do HTTP SDK tạo ra thẳng lên màn hình; chuỗi đó có thể khó hiểu, không được địa phương hóa hoặc lộ endpoint nội bộ.

## 6. Thiết kế hợp đồng repository cho ghi chú

Để dễ kiểm thử, hãy bắt đầu từ những câu hỏi ứng dụng cần, không từ endpoint có sẵn:

~~~text
Người dùng cần:
  Xem danh sách đã lưu trên thiết bị.
  Yêu cầu làm mới từ server.
  Biết dữ liệu có đang cũ và việc làm mới có lỗi không.
  Mở chi tiết theo note ID.
  Tạo/sửa một ghi chú và đồng bộ khi có mạng.

Repository cần hợp đồng:
  observeNotes(accountId): stream/list snapshot
  refreshNotes(): result of remote refresh
  findNote(id): nullable/domain outcome
  createNote(draft, operationId): domain result
~~~

Nếu sản phẩm chỉ là bản demo online, có thể dùng `suspend fun listNotes(): List<Note>` trước, rồi tiến hóa thành local-first repository. Nhưng khi đã có offline-first, nên tránh đổi UI từ `data = API response` sang `data = cache response` bằng cách cho UI tự chọn nguồn; repository nên công bố **nguồn sự thật** và trạng thái refresh.

### 6.1. Interface theo nhu cầu thay vì “GenericRepository<T>”

Một `GenericRepository<T>` với `create/read/update/delete` có vẻ tổng quát, nhưng thường thiếu các operation có ý nghĩa thực như `refreshChanges`, `observePendingSync` hoặc `archiveNote`. Hãy đặt tên method theo nghiệp vụ thật, dùng generic chỉ khi **chia sẻ abstraction có giá trị**, không tạo hierarchy lớn chỉ để tuân theo một mẫu kiến trúc.

### 6.2. API client không nên có tính năng điều hướng

Khi HTTP trả 401, client có thể yêu cầu auth service refresh token theo policy, hoặc phát lỗi `AuthenticationRequired`. Nó **không** nên trực tiếp mở `LoginActivity`/`LoginViewController`. Chỉ presentation/navigation coordinator ở owner phù hợp mới quyết định hiện login, giữ pending action và khôi phục màn hình sau đó.

### 6.3. Không biến UI state thành network state

`NotesUiState.Loading` nghĩa là màn hình chưa sẵn sàng để hiển thị danh sách theo UX hiện tại, chứ không nhất thiết một TCP request đang chạy. Trong offline-first, UI có thể hiện **danh sách local** đồng thời có **refreshInProgress=true**. Nếu dùng một biến `isLoading` cho cả hai, giao diện có thể giấu toàn bộ dữ liệu offline mỗi khi refresh nền.

## 7. Android/Kotlin: domain model và repository port

Trước khi viết Retrofit annotation, bắt đầu từ domain của ứng dụng. Ví dụ:

~~~kotlin
import java.time.Instant

enum class SyncState {
    SYNCED,
    PENDING,
    FAILED,
    UNKNOWN
}

data class Note(
    val id: String,
    val title: String,
    val updatedAt: Instant,
    val syncState: SyncState
)

interface NotesRepository {
    suspend fun listNotes(): List<Note>
}

class GetNotesUseCase(
    private val repository: NotesRepository
) {
    suspend operator fun invoke(): List<Note> {
        return repository.listNotes()
    }
}
~~~

`Note`, `NotesRepository` và `GetNotesUseCase` không phụ thuộc Android UI hay Retrofit. Vì chúng dùng `java.time.Instant`, cần cấu hình **minSdk/desugaring** nếu dự án hỗ trợ Android cũ chưa cung cấp API thời gian tương ứng. Một lựa chọn khác là định nghĩa kiểu thời gian theo thư viện/model domain đã thống nhất để dùng được trên các target cần thiết.

Trong một ứng dụng chỉ có một phương thức list đơn giản, lớp `GetNotesUseCase` có thể là wrapper mỏng. Không nhất thiết tạo lớp đó ngay; khi có validation, chính sách filter, phân quyền hoặc nhiều hành động cần orchestration, nó trở nên có giá trị hơn.

### 7.1. Use case không cần biết HTTP method

Nếu API sau này đổi từ `GET /v1/notes` sang `POST /v2/notes/search` do cần truy vấn phức tạp, `GetNotesUseCase` vẫn gọi `repository.listNotes()`. Đây là kết quả của việc **định nghĩa port theo nhu cầu sản phẩm** chứ không theo URL hiện tại.

### 7.2. Không dùng entity Room làm domain model một cách vô thức

`@Entity` là annotation persistence; `@SerializedName`/`@Json` là annotation transport. Có dự án nhỏ dùng chung một lớp để giảm chi phí, nhưng khi schema server hoặc database đổi độc lập, coupling lớn dần. Với app yêu cầu offline và migration lâu dài, tách `NoteEntity`, `NoteDto`, `Note` thường giúp kiểm soát ranh giới tốt hơn.

## 8. Android/Kotlin: Retrofit API client và DTO mapping

Các ví dụ sau sử dụng Retrofit, OkHttp, Gson converter và Kotlin coroutines. Chúng là **các đoạn nối tiếp trong một thiết kế mẫu**, không phải project đã có Gradle, imports và dependency injection đầy đủ.

### 8.1. DTO phản ánh hợp đồng JSON

~~~kotlin
import com.google.gson.annotations.SerializedName

data class NoteDto(
    @SerializedName("id")
    val id: String?,
    @SerializedName("title")
    val title: String?,
    @SerializedName("updated_at")
    val updatedAt: String?,
    @SerializedName("sync_status")
    val syncStatus: String?
)

data class NotesPageDto(
    @SerializedName("items")
    val items: List<NoteDto>?,
    @SerializedName("next_cursor")
    val nextCursor: String?
)
~~~

DTO có field nullable **để mapping tự kiểm tra dữ liệu**, không có nghĩa API cho phép mọi trường null. Nhiều thư viện JSON có thể tạo object với giá trị null hoặc bỏ qua constructor Kotlin theo cấu hình; đừng dựa vào `non-null Kotlin type` ở transport để bảo đảm JSON chắc chắn hợp lệ.

### 8.2. Retrofit interface chỉ mô tả HTTP

~~~kotlin
import retrofit2.http.GET
import retrofit2.http.Query

interface NotesApi {
    @GET("v1/notes")
    suspend fun fetchPage(
        @Query("cursor") cursor: String? = null
    ): NotesPageDto
}
~~~

`NotesApi` chỉ quan tâm endpoint, query và DTO. Nó không có `NavController`, `Context`, `SnackbarHostState` hoặc business condition “ghi chú quan trọng phải đứng trước”.

**Không xây query bằng nối chuỗi thủ công** như `"/notes?cursor=" + userText`: để Retrofit/URL builder mã hóa tham số đúng theo contract, giảm rủi ro URL malformed và tránh nhầm query injection.

### 8.3. Mapper chuyển DTO thành domain

~~~kotlin
import java.time.Instant

class ApiContractException(
    message: String,
    cause: Throwable? = null
) : Exception(message, cause)

fun NoteDto.toDomain(): Note {
    val stableId = id?.takeIf { it.isNotBlank() }
        ?: throw ApiContractException("Thiếu note ID")
    val displayTitle = title?.takeIf { it.isNotBlank() }
        ?: throw ApiContractException(
            "Thiếu tiêu đề của note $stableId"
        )
    val parsedDate = try {
        Instant.parse(
            updatedAt ?: throw ApiContractException(
                "Thiếu updated_at"
            )
        )
    } catch (e: Exception) {
        throw ApiContractException(
            "updated_at không hợp lệ", e
        )
    }
    val parsedState = when (syncStatus) {
        "synced" -> SyncState.SYNCED
        "pending" -> SyncState.PENDING
        "failed" -> SyncState.FAILED
        else -> SyncState.UNKNOWN
    }
    return Note(
        id = stableId,
        title = displayTitle,
        updatedAt = parsedDate,
        syncState = parsedState
    )
}
~~~

Trong thực tế, **tránh đưa ID và thông tin dữ liệu nhạy cảm vào log/exception message nếu telemetry thu thập các exception đó**. Ví dụ có chèn `stableId` trong một thông báo để minh họa vị trí lỗi; production cần kiểm soát redaction. Chiến lược enum chưa biết `SyncState.UNKNOWN` cũng phải được cân nhắc: nếu nghiệp vụ không cho phép trạng thái lạ, mapper có thể trả **contract error** thay vì gán UNKNOWN.

### 8.4. Data adapter hiện thực repository

~~~kotlin
class NetworkNotesRepository(
    private val api: NotesApi
) : NotesRepository {
    override suspend fun listNotes(): List<Note> {
        val page = api.fetchPage()
        val items = page.items
            ?: throw ApiContractException(
                "API không trả về danh sách items"
            )
        return items.map { it.toDomain() }
    }
}
~~~

Đây là **online-only repository**: phù hợp demo kiến trúc, chưa đọc Room, chưa load tất cả trang khi có `nextCursor`. Nếu API trả một trang đầu, `listNotes()` chỉ trả **một trang**; không nên đặt tên như thể đó là toàn bộ dữ liệu trong production nếu cần phân trang. Mục 16 sẽ mở rộng hợp đồng sang paging.

Khi cần local-first, có thể giữ interface domain và thay implementation bằng `OfflineFirstNotesRepository` dùng Room + remote API client mà không sửa Composable.

## 9. Android: cấu hình Retrofit/OkHttp ở composition root

**Composition root** là nơi tạo và nối dependencies. Nó có thể là Application/DI module của Hilt/Koin, hoặc factory thủ công ở app nhỏ. HTTP client cần được **tái sử dụng** để tận dụng connection pooling; không tạo `OkHttpClient` mới trong mỗi cell, mỗi click hoặc mỗi lần recompose.

### 9.1. Cấu hình cơ bản

~~~kotlin
import java.util.concurrent.TimeUnit
import okhttp3.OkHttpClient
import retrofit2.Retrofit
import retrofit2.converter.gson.GsonConverterFactory

fun buildNotesApi(): NotesApi {
    val client = OkHttpClient.Builder()
        .connectTimeout(10, TimeUnit.SECONDS)
        .readTimeout(20, TimeUnit.SECONDS)
        .callTimeout(30, TimeUnit.SECONDS)
        .build()

    return Retrofit.Builder()
        .baseUrl("https://api.example.org/")
        .client(client)
        .addConverterFactory(GsonConverterFactory.create())
        .build()
        .create(NotesApi::class.java)
}
~~~

Các số **10/20/30 giây chỉ là giả định demo**, không phải giá trị chuẩn cho mọi endpoint. `connectTimeout` kiểm soát kết nối, `readTimeout` kiểm soát thời gian chờ đọc và `callTimeout` giới hạn toàn bộ cuộc gọi theo API OkHttp; cần test với upload, streaming và mạng di động thực tế.

`baseUrl` phải có dấu `/` cuối theo yêu cầu Retrofit, và chỉ trỏ tới **server đáng tin cậy**. Không lấy base URL tùy ý từ query deep link rồi gắn Authorization header vào đó; đây là nguy cơ rò token/SSRF-like proxy behavior tùy cấu trúc app.

### 9.2. Thêm access token theo abstraction

~~~kotlin
import okhttp3.Interceptor
import okhttp3.Response

interface AccessTokenSnapshot {
    fun currentAccessToken(): String?
}

class AuthHeaderInterceptor(
    private val tokens: AccessTokenSnapshot
) : Interceptor {
    override fun intercept(chain: Interceptor.Chain): Response {
        val original = chain.request()
        val token = tokens.currentAccessToken()
        val request = original.newBuilder().apply {
            if (!token.isNullOrBlank()) {
                header("Authorization", "Bearer $token")
            }
        }.build()
        return chain.proceed(request)
    }
}
~~~

Đây là một **snapshot token provider đồng bộ và không chặn dài**. Không đọc DataStore/Keystore theo cách blocking tùy tiện trong interceptor, không mở màn hình đăng nhập trên OkHttp thread và không đưa token vào `Log.d`. Khi xây client ở composition root, dùng `addInterceptor(AuthHeaderInterceptor(tokens))` nếu request đến đúng API tin cậy.

**Cần kiểm soát redirect và host của request:** nếu client theo redirect tới host khác, phải bảo đảm Authorization header không bị chuyển tới nơi không đáng tin. OkHttp có hành vi quản lý header riêng khi redirect, nhưng chính sách an toàn nên được test bằng redirect giả và allowlist domain, đặc biệt nếu có custom interceptors/SDK.

### 9.3. Token refresh cần một coordinator

Nếu nhiều request cùng nhận 401 vì access token hết hạn, để mỗi request tự refresh sẽ tạo **refresh storm**. Một thiết kế hợp lý:

1. Auth service lưu credential an toàn và công bố token hiện hành.
2. Khi nhận 401 từ đúng API, client/`Authenticator` yêu cầu một **refresh coordinator** thử làm mới token theo contract.
3. Các request khác chờ/cùng nhận kết quả refresh thay vì gửi đồng thời nhiều refresh.
4. Nếu refresh thành công, chỉ retry request khi an toàn theo semantics: với **POST có side effect**, cần idempotency hoặc quy tắc khác từ backend.
5. Nếu refresh thất bại, phát một lỗi **AuthenticationRequired**; presentation mới quyết định điều hướng đăng nhập.

**Không viết vòng lặp 401 → refresh → retry vô hạn.** Không hardcode refresh token vào app bundle; credential cần được lưu theo cơ chế phù hợp (Android Keystore-backed storage khi cần, iOS Keychain), kết hợp chính sách logout, rotation và không gửi sang môi trường staging ngoài ý muốn.

### 9.4. Logging có kiểm soát

Trong quá trình debug, HTTP logger có thể vô tình in `Authorization`, cookie, body chứa dữ liệu riêng tư và signed URL. Nếu sử dụng `HttpLoggingInterceptor`, cấu hình mức phù hợp, redact header và tránh body logging ngoài môi trường phát triển có kiểm soát. Với mobile crash/analytics, không đưa credential hoặc toàn bộ HTTP response vào log.

Một HTTP client “test được” nhưng làm rò thông tin qua logging là một thiết kế chưa hoàn chỉnh.

## 10. Android ViewModel/Compose: hiển thị state chứ không gọi endpoint

### 10.1. State holder gọi repository qua use case

~~~kotlin
import androidx.lifecycle.ViewModel
import androidx.lifecycle.viewModelScope
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Job
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.asStateFlow
import kotlinx.coroutines.launch

data class NoteRowUi(
    val id: String,
    val title: String,
    val syncLabel: String
)

sealed interface NotesUiState {
    data object Loading : NotesUiState
    data class Content(val rows: List<NoteRowUi>) : NotesUiState
    data class Error(val message: String) : NotesUiState
}

class NotesViewModel(
    private val getNotes: GetNotesUseCase
) : ViewModel() {
    private val _state = MutableStateFlow<NotesUiState>(
        NotesUiState.Loading
    )
    val state = _state.asStateFlow()

    private var refreshJob: Job? = null

    init {
        refresh()
    }

    fun refresh() {
        refreshJob?.cancel()
        refreshJob = viewModelScope.launch {
            _state.value = NotesUiState.Loading
            try {
                val notes = getNotes()
                val rows = notes.map { note ->
                    NoteRowUi(
                        id = note.id,
                        title = note.title,
                        syncLabel = when (note.syncState) {
                            SyncState.SYNCED -> "Đã đồng bộ"
                            SyncState.PENDING -> "Chờ đồng bộ"
                            SyncState.FAILED -> "Lỗi đồng bộ"
                            SyncState.UNKNOWN -> "Chưa rõ trạng thái"
                        }
                    )
                }
                _state.value = NotesUiState.Content(rows)
            } catch (cancelled: CancellationException) {
                throw cancelled
            } catch (error: Exception) {
                _state.value = NotesUiState.Error(
                    "Không tải được ghi chú. Hãy thử lại."
                )
            }
        }
    }
}
~~~

Mẫu này dành cho **online-first đơn giản** và giả định chỉ gọi `refresh()` trên main thread. Nó đang **ẩn danh sách cũ khi refresh** và trả một lỗi chung, nên production cần áp dụng các kiểu lỗi có ý nghĩa và giữ dữ liệu cache khi refresh thất bại. Phần phân loại lỗi và offline-first ở các mục sau cho phép cải tiến mà không chuyển HTTP vào UI.

### 10.2. Compose chỉ quan sát và phát event

~~~kotlin
@Composable
fun NotesRoute(viewModel: NotesViewModel) {
    val state by viewModel.state.collectAsStateWithLifecycle()

    when (val current = state) {
        NotesUiState.Loading -> {
            CircularProgressIndicator()
        }
        is NotesUiState.Error -> {
            Column {
                Text(current.message)
                Button(onClick = viewModel::refresh) {
                    Text("Thử lại")
                }
            }
        }
        is NotesUiState.Content -> {
            LazyColumn {
                items(
                    current.rows,
                    key = { it.id }
                ) { row ->
                    Column {
                        Text(row.title)
                        Text(row.syncLabel)
                    }
                }
            }
        }
    }
}
~~~

Composable **không biết** URL, HTTP status, headers hoặc kiểu DTO. Nếu repository đổi sang cache Room, `NotesRoute` vẫn chỉ quan sát `NotesUiState`.

`collectAsStateWithLifecycle()` hỗ trợ collect theo Android Lifecycle khi có dependency phù hợp; ở Compose Multiplatform không có Android lifecycle theo cùng một cách, cần chọn API collection theo môi trường. Ví dụ chưa có xử lý empty state, accessibility đầy đủ, điều hướng item, string resources hoặc refresh hiển thị trong khi có cache.

### 10.3. Android Views cũng dùng cùng ViewModel

Nếu dùng `Fragment` và `RecyclerView`, có thể collect `state` bằng `viewLifecycleOwner.repeatOnLifecycle(STARTED)` rồi gọi `ListAdapter.submitList`. **Không đặt Retrofit call trong `onBindViewHolder`**: ViewHolder được reuse khi cuộn, làm request trùng và kết quả có thể đến cho item đã rời màn hình.

### 10.4. Đừng bắt lỗi cancellation như lỗi kết nối

`viewModelScope` bị hủy khi ViewModel clear. Khi request `suspend` hỗ trợ cancellation, adapter có thể dừng mạng tương ứng; nhưng `CancellationException` không nên bị map thành “Mạng lỗi, thử lại” và ghi đè màn hình đã rời. Luôn cho tín hiệu hủy đi qua các lớp đúng hợp đồng.

Đối với một `POST` tạo ghi chú, cancellation của UI **không có nghĩa** server chưa thực hiện. Cần idempotency key, pending operation và status reconciliation nếu nghiệp vụ yêu cầu. `GET` đọc danh sách thường có thể bỏ kết quả cũ dễ hơn vì không tạo tác động nghiệp vụ mới.

## 11. iOS/Swift: protocol và mô hình độc lập UIKit/SwiftUI

Trên iOS, cùng nguyên tắc được triển khai bằng **protocol + dependency injection**. Domain chỉ biết cách yêu cầu ghi chú; networking adapter dùng Foundation/`URLSession`. `SwiftUI View` và `UIViewController` không cần parse JSON.

### 11.1. Domain và repository contract

~~~swift
import Foundation

enum SyncState: Sendable {
    case synced, pending, failed, unknown
}

struct Note: Identifiable, Sendable {
    let id: String
    let title: String
    let updatedAt: Date
    let syncState: SyncState
}

protocol NotesRepository {
    func listNotes() async throws -> [Note]
}

struct GetNotes {
    let repository: any NotesRepository

    func execute() async throws -> [Note] {
        try await repository.listNotes()
    }
}
~~~

Ở đây `Note` không import SwiftUI/UIKit hay chứa `URLSession`. `Identifiable` chỉ giúp dùng ID ổn định khi hiển thị danh sách; nếu muốn domain không biết protocol UI/Swift standard này, cũng có thể chỉ lưu `id` và View tạo identity riêng. `Sendable` được dùng cho các value type truyền qua ranh giới concurrency, nhưng **việc gắn Sendable vào model không tự bảo đảm cả repository implementation an toàn luồng**.

### 11.2. DTO với CodingKeys

~~~swift
import Foundation

struct NoteDTO: Decodable, Sendable {
    let id: String?
    let title: String?
    let updatedAt: String?
    let syncStatus: String?

    enum CodingKeys: String, CodingKey {
        case id, title
        case updatedAt = "updated_at"
        case syncStatus = "sync_status"
    }
}

struct NotesPageDTO: Decodable, Sendable {
    let items: [NoteDTO]?
    let nextCursor: String?

    enum CodingKeys: String, CodingKey {
        case items
        case nextCursor = "next_cursor"
    }
}

enum MappingError: Error {
    case invalidNote
    case invalidDate
}

extension NoteDTO {
    func toDomain() throws -> Note {
        guard let id, !id.isEmpty,
              let title, !title.isEmpty else {
            throw MappingError.invalidNote
        }

        guard let rawTime = updatedAt,
              let date = ISO8601DateFormatter()
                  .date(from: rawTime) else {
            throw MappingError.invalidDate
        }

        let state: SyncState
        switch syncStatus {
        case "synced": state = .synced
        case "pending": state = .pending
        case "failed": state = .failed
        default: state = .unknown
        }
        return Note(
            id: id,
            title: title,
            updatedAt: date,
            syncState: state
        )
    }
}
~~~

`ISO8601DateFormatter` được dùng để minh họa parsing cho chuỗi `2026-12-15T08:30:00Z`. Nếu backend trả fractional seconds, offset hoặc định dạng khác, cần **cấu hình parser theo contract và test các trường hợp thực**; một formatter mặc định có thể không chấp nhận một số biến thể. Đừng silently convert thời gian sai thành ngày hiện tại.

## 12. iOS/Swift: URLSession adapter và repository implementation

### 12.1. HTTP API client trả DTO

~~~swift
import Foundation

enum APIError: Error {
    case invalidEndpoint
    case invalidResponse
    case unauthorized
    case forbidden
    case rateLimited
    case server(Int)
    case unexpectedStatus(Int)
}

protocol RemoteNotesServing {
    func fetchFirstPage() async throws -> NotesPageDTO
}

struct URLSessionNotesAPI: RemoteNotesServing {
    let session: URLSession
    let baseURL: URL

    func fetchFirstPage() async throws -> NotesPageDTO {
        let url = baseURL.appendingPathComponent("v1/notes")
        guard url.scheme == "https",
              url.host == "api.example.org" else {
            throw APIError.invalidEndpoint
        }

        var request = URLRequest(url: url)
        request.httpMethod = "GET"
        request.setValue(
            "application/json",
            forHTTPHeaderField: "Accept"
        )

        // Production: một auth service được inject chịu trách nhiệm
        // gắn token cho đúng host, refresh và bảo vệ credential.
        let (data, response) = try await session.data(
            for: request
        )

        guard let http = response as? HTTPURLResponse else {
            throw APIError.invalidResponse
        }
        switch http.statusCode {
        case 200:
            return try JSONDecoder().decode(
                NotesPageDTO.self,
                from: data
            )
        case 401:
            throw APIError.unauthorized
        case 403:
            throw APIError.forbidden
        case 429:
            throw APIError.rateLimited
        case 500...599:
            throw APIError.server(http.statusCode)
        default:
            throw APIError.unexpectedStatus(http.statusCode)
        }
    }
}
~~~

Mẫu này **cố ý chưa gắn Authorization header**: trong sản phẩm thực, phải truyền auth/session dependency vào HTTP adapter hoặc URLSession configuration và test cơ chế refresh token. Không dùng string token literal trong View. `baseURL` là một server cố định được app tin cậy; nếu có staging, hãy cấu hình bằng build environment an toàn và không gắn token production lên host tùy ý.

Đối với URL khác, nên xây bằng `URLComponents` và `URLQueryItem`, tránh nối query bằng string. URL encoding và relative URL resolution phải theo hợp đồng API; một path segment nhận từ người dùng không được phép tự thay đổi scheme/host.

**Không coi status 200 là đủ:** JSON vẫn có thể thiếu field hoặc sai kiểu. `JSONDecoder`/mapper phải phát lỗi contract. `data(for:)` tuân theo concurrency/cancellation ở mức client, **không cam kết server ngừng xử lý** nếu request đã đến.

### 12.2. Adapter domain không quan tâm URLSession

~~~swift
struct RemoteNotesRepository: NotesRepository {
    let remote: any RemoteNotesServing

    func listNotes() async throws -> [Note] {
        let page = try await remote.fetchFirstPage()
        guard let items = page.items else {
            throw MappingError.invalidNote
        }
        return try items.map { try $0.toDomain() }
    }
}
~~~

Nếu backend bổ sung field `"server_flags"` nhưng domain không cần, remote DTO có thể bỏ qua. Nếu backend đổi `updated_at` thành epoch milliseconds, **chỉ mapper/DTO contract đổi** khi `Note.updatedAt: Date` và UI requirement vẫn giống trước.

Một repository offline-first sẽ thêm local store và logic đồng bộ; `RemoteNotesRepository` minh họa online-only để nhìn rõ ranh giới trước khi mở rộng.

### 12.3. Tách cơ chế truyền dữ liệu khỏi điều kiện sử dụng

`URLSessionNotesAPI` không quyết định ghi chú nào “quan trọng”, có được xóa hay không hoặc liệu có nên chuyển màn hình sau 401. Nó chỉ đáp ứng **HTTP contract** hoặc trả lỗi được nhận diện. `GetNotes`/repository quyết định kết hợp dữ liệu, còn state holder chuyển kết quả sang trải nghiệm phù hợp.

## 13. SwiftUI/UIKit: state holder chỉ hiển thị kết quả

### 13.1. SwiftUI với `@MainActor` ObservableObject

~~~swift
import SwiftUI
import Combine

@MainActor
final class NotesScreenModel: ObservableObject {
    enum Phase {
        case loading
        case content([Note])
        case failed(String)
    }

    @Published private(set) var phase: Phase = .loading
    private let getNotes: GetNotes
    private var refreshTask: Task<Void, Never>?

    init(getNotes: GetNotes) {
        self.getNotes = getNotes
    }

    func refresh() {
        refreshTask?.cancel()
        refreshTask = Task {
            phase = .loading
            do {
                let notes = try await getNotes.execute()
                try Task.checkCancellation()
                phase = .content(notes)
            } catch is CancellationError {
                // Không hiện lỗi mạng khi màn hình thay request.
            } catch {
                if !Task.isCancelled {
                    phase = .failed(
                        "Không tải được ghi chú. Hãy thử lại."
                    )
                }
            }
        }
    }

    func cancelRefresh() {
        refreshTask?.cancel()
    }
}

struct NotesListView: View {
    @ObservedObject var model: NotesScreenModel

    var body: some View {
        Group {
            switch model.phase {
            case .loading:
                ProgressView("Đang tải ghi chú")
            case .failed(let message):
                VStack {
                    Text(message)
                    Button("Thử lại") { model.refresh() }
                }
            case .content(let notes):
                List(notes) { note in
                    VStack(alignment: .leading) {
                        Text(note.title)
                        Text(note.id).font(.caption)
                    }
                }
            }
        }
    }
}
~~~

`NotesListView` nhận state holder được tạo ở parent/composition root. Nếu View **tự sở hữu** model, cân nhắc `@StateObject` hoặc Observation theo deployment target. **Không gọi network request trong `body`**, vì SwiftUI có thể đánh giá body nhiều lần. Khi nào gọi `model.refresh()` (vào màn hình, từ user pull-to-refresh hay khi cache hết hạn) là **quyết định lifecycle rõ ràng**; UI code không được gắn một `POST` tạo dữ liệu vào `onAppear` chỉ vì “màn hình vừa mở”.

Ví dụ **online-only** này thay content bằng spinner khi refresh; trong app offline-first, có thể giữ dữ liệu local và biểu diễn `isRefreshing`/`refreshError` riêng. Với dữ liệu nhạy cảm, đừng hiện note ID thật như `Text(note.id)` nếu không cần; ở đây dùng ID để thấy model được chuyển đến view.

### 13.2. UIKit cũng không gọi URLSession trong cell

`UIViewController` có thể sở hữu `NotesScreenModel` (hoặc presenter/coordinator tương ứng), quan sát thay đổi và áp snapshot cho `UITableViewDiffableDataSource`/`UICollectionViewDiffableDataSource`. Cell chỉ nhận row model/ID, không tự tải `GET /notes` khi scroll.

Đối với ảnh thumbnail từng ghi chú, một image loader/data source có cache và cancellation riêng có thể được inject vào cell configuration. Kết quả ảnh cần đối chiếu **item ID hiện tại** trước khi cập nhật view vì cell được reuse. **Đó là một adapter của dữ liệu ảnh**, không phải lý do để đưa token refresh, JSON parser và backend policy vào cell.

### 13.3. Swift actor isolation và response lỗi thời

`@MainActor` giúp serialize việc gán state UI, nhưng không tự đảm bảo **response nào mới nhất**. Ví dụ user tìm kiếm “An”, sau đó “Anh”, request “An” về muộn. Nếu cả hai request cùng được cho chạy và mỗi kết quả đều gán vào `phase`, UI có thể bị ghi đè.

State holder cần một **query generation/request ID** hoặc cancellation + kiểm tra identity:

~~~swift
@MainActor
final class SearchCoordinator {
    private var generation = 0

    func beginQuery() -> Int {
        generation += 1
        return generation
    }

    func isCurrent(_ id: Int) -> Bool {
        id == generation
    }
}
~~~

`isCurrent` được gọi trên main actor để quyết định một kết quả có còn thuộc query hiện hành không. Với side effect tạo dữ liệu, không đơn giản bỏ kết quả “cũ” trong repository; phải lưu trạng thái nghiệp vụ đúng operation ID ngay cả khi UI không còn theo dõi.

## 14. Khi nào nên định nghĩa lớp transport chung?

Nhiều dự án muốn tạo một wrapper:

~~~text
HttpClient.send<T>(method, path, body, headers) -> T
~~~

Wrapper có thể có ích nếu cần tập trung **TLS, session, retry, logging/redaction, error decoding** và hỗ trợ nhiều endpoint/transport. Nhưng generic quá mức có thể biến mọi API thành những string path không có type safety, hoặc khiến domain xử lý `HTTPMethod.POST` và `URLRequest`.

| Lựa chọn | Phù hợp khi | Cần tránh |
|---|---|---|
| **Retrofit interface riêng từng API** | Android REST endpoint rõ, DTO type-safe. | Annotate DTO/domain lẫn nhau, dùng Retrofit trực tiếp trong Composable. |
| **OkHttp trực tiếp** | Giao thức tùy chỉnh/streaming, cần kiểm soát request sâu. | Tự viết lặp JSON/error handling ở từng màn hình. |
| **URLSession + typed API adapter** | iOS native, Foundation và Swift concurrency. | Copy/paste URLSession call trong từng UIViewController. |
| **Một HTTP abstraction chung** | Nhiều dịch vụ/endpoint có chính sách transport thống nhất. | Để mọi use case tự viết URL/path/string JSON. |
| **SDK backend cụ thể** | Vendor đã cung cấp client với auth/typed APIs ổn định. | Rò object của SDK vào toàn bộ domain và UI; khó thay vendor. |
| **KMP/shared data layer** | Android+iOS thật sự cần chia sẻ logic network/domain. | Chia sẻ vì hình thức khi khác biệt nền tảng và build overhead lớn. |

**Quy tắc chọn abstraction:** bắt đầu bằng interface/domain contract, xem cái gì thật sự cần thay thế/test, rồi tạo adapter nhỏ ở ranh giới đó. Một generic `ApiManagerSingleton` biết mọi API, UI và permission thường là dấu hiệu trách nhiệm bị gom quá lớn.

## 15. Phân loại lỗi: đừng chuyển mọi vấn đề thành “Không có Internet”

Một kết quả từ `URLSession` hoặc Retrofit có ít nhất ba lớp lỗi:

1. **Transport:** mất mạng, DNS fail, TLS fail, timeout, connection reset, user chủ động hủy.
2. **Protocol/API:** HTTP 401/403/404/409/422/429/500, body lỗi có schema, header `Retry-After`, response decoding fail.
3. **Domain:** ghi chú bị xóa, không đủ quyền xem workspace, revision conflict, quota vượt hạn, dữ liệu không hợp lệ.

Đây không phải ba danh sách độc lập tuyệt đối. Cùng một status có thể được ánh xạ thành **domain error khác nhau theo endpoint**. Ví dụ `409` khi cập nhật `If-Match` có thể là conflict revision; `409` ở endpoint POST idempotent có thể là request đang xử lý; `409` do nghiệp vụ không cho chuyển trạng thái lại là lỗi khác.

### 15.1. Bảng lỗi và hướng xử lý

| Kết quả tầng hạ tầng | Ý nghĩa có thể | Đưa lên repository/domain | UI nên làm gì? |
|---|---|---|---|
| Không có kết nối/DNS fail. | Không đến được server. | `ConnectivityUnavailable`. | Hiện cache nếu có, hỗ trợ thử lại. |
| Timeout khi GET. | Chưa nhận đủ dữ liệu đúng hạn. | `TemporaryFailure`. | Retry có kiểm soát, giữ data cũ. |
| Timeout khi POST tạo bản ghi. | **Không rõ server đã commit chưa.** | `UnknownSubmissionOutcome`. | Giữ operation ID, tra cứu/retry cùng key. |
| TLS/certificate không tin cậy. | Nguy cơ cấu hình hoặc kết nối. | `SecureConnectionFailure`. | Thông báo lỗi, **không bypass TLS verification**. |
| 401 Unauthorized. | Token hết hạn/không hợp lệ hoặc cần xác thực. | `AuthenticationRequired` sau policy refresh. | Chuyển flow đăng nhập theo owner đúng. |
| 403 Forbidden. | Không đủ quyền, hoặc chính sách deny. | `PermissionDenied`. | Thông báo an toàn, không mở dữ liệu cache sai account. |
| 404 khi GET theo ID. | Tài nguyên có thể không tồn tại. | `NoteNotFound` nếu endpoint contract như vậy. | Màn hình “không tìm thấy”. |
| 404 của endpoint cố định. | Có thể client/backend sai API version. | `IntegrationFailure`. | Báo lỗi phù hợp; không coi là danh sách rỗng. |
| 409 khi revision conflict. | Server không chấp nhận cập nhật cũ. | `RevisionConflict`. | Cho xem phiên bản mới/giải quyết xung đột. |
| 422 validation body. | Payload không hợp lệ theo contract. | `ValidationFailure(fields)`. | Hiển thị lỗi cạnh trường, không retry mù. |
| 429 Too Many Requests. | Bị giới hạn tốc độ. | `RateLimited(retryAfter)`. | Chờ/backoff, không spam. |
| 500/502/503. | Lỗi server/gateway. | `TemporaryServerFailure` hoặc `UnknownOutcome` với write. | Thông báo phù hợp và không nhân đôi ghi dữ liệu. |
| JSON thiếu field bắt buộc. | Server/client contract không khớp. | `ContractViolation`. | Trạng thái lỗi, telemetry đã được redaction. |
| Cancellation của task. | Không còn cần response client. | **Giữ cancellation semantics**. | Không hiển thị toast “mạng lỗi” vì chuyển màn hình. |

**Không thể ánh xạ đúng chỉ từ một số status trong mọi trường hợp.** Dùng endpoint contract, response error body và ngữ nghĩa operation (đọc hay ghi). **Không tự trả `emptyList()` khi gặp exception**: app sẽ báo “Chưa có ghi chú” trong khi backend đang lỗi.

### 15.2. Error type ở biên domain

Ví dụ pseudocode có chủ đích:

~~~text
NotesError =
  AuthenticationRequired
  AccessDenied
  NoteNotFound(id)
  RateLimited(retryAfter)
  TemporarilyUnavailable
  InvalidRemoteData
  RevisionConflict(serverRevision)
  UnknownSubmissionOutcome(operationId)
~~~

UI có thể map `NotesError.AccessDenied` sang chuỗi địa phương hóa **“Bạn không có quyền xem ghi chú này”**, chứ không hiển thị raw exception `retrofit2.HttpException: HTTP 403`. Nhưng thông điệp domain cần giữ đủ dữ liệu kỹ thuật **không nhạy cảm** cho logging/debugging ở tầng thích hợp.

### 15.3. Problem Details và contract lỗi

Backend có thể dùng định dạng **Problem Details for HTTP APIs** (RFC 9457) để trả mã lỗi máy đọc được và thông tin chi tiết có kiểm soát. Ví dụ:

~~~json
{
  "type": "https://api.example.org/problems/note-revision-conflict",
  "title": "Revision conflict",
  "status": 409,
  "detail": "The note was modified after your last read."
}
~~~

Đây chỉ là một contract **minh họa**, không có nghĩa mọi API dùng Problem Details. Client nên dựa vào **error type/code ổn định** thay vì so khớp bản tiếng Anh của `detail`; chuỗi chi tiết từ server **không tự động an toàn để hiện thẳng lên UI** nếu có PII/HTML hoặc nội dung do người dùng nhập.

## 16. Retry, cancellation, timeout và phản hồi đến sai thứ tự

### 16.1. Không retry giống nhau cho GET và POST

GET truy vấn ghi chú thông thường có thể retry khi lỗi mạng ngắn hạn. POST tạo ghi chú, chuyển tiền hoặc đặt hàng có **side effect**, nên chỉ retry tự động khi có contract idempotency an toàn, hoặc có một cách xác minh kết quả.

| Loại operation | Retry gợi ý | Điều kiện quan trọng |
|---|---|---|
| GET dữ liệu tĩnh. | Có backoff nếu transient. | Cân nhắc cache/ETag và giới hạn. |
| GET tìm kiếm theo query. | Có thể hủy query cũ và gửi query mới. | Không cho response cũ ghi đè query mới. |
| POST tạo note. | Retry cùng operation key + payload nếu server hỗ trợ. | Hết TTL phải reconcile; không tạo UUID mới mù quáng. |
| PUT cập nhật tài nguyên. | Phải xét precondition/If-Match và nghiệp vụ. | PUT idempotent theo HTTP semantics nhưng vẫn cần conflict control. |
| PATCH sửa một phần. | Cần đọc API contract và side effect. | PATCH không idempotent mặc định. |
| Upload file. | Chunk/resume hoặc retry theo protocol. | Không gửi lại phần đã nhận sai cách; kiểm tra server session. |

### 16.2. Timeout không có một giá trị đúng cho mọi endpoint

`connect timeout`, `read timeout` và `overall call timeout` là những loại ngân sách khác nhau. Một lần lấy danh sách JSON nhỏ có thể cần timeout ngắn; upload video hoặc stream có thể dùng policy khác và API riêng. Cần tính đến:

- Mạng chập chờn và latency cao trên thiết bị di động.
- Retry/backoff làm tăng **tổng thời gian**; không chỉ một lần call.
- Người dùng chuyển nền hoặc đóng màn hình.
- Data roaming/battery saver và quy định OS.
- Công việc cần **tồn tại qua process death** phải do repository/outbox/background scheduling chịu trách nhiệm, không buộc một coroutine UI chạy vô hạn.

### 16.3. Hủy request phải tôn trọng lifecycle

Một request GET không còn liên quan khi người dùng chuyển màn hình có thể được hủy để tiết kiệm tài nguyên. Kotlin `Job.cancel()` và Swift `Task.cancel()` gửi tín hiệu hủy theo cơ chế hợp tác; adapter `suspend`/`URLSession` có thể ngừng chờ. **Điều đó không phải một bằng chứng về rollback server** cho thao tác ghi.

Các nguyên tắc:

1. **Truyền cancellation đi qua data layer**, không bắt `CancellationException` rồi trả một lỗi domain “mạng không sẵn sàng”.
2. Không cập nhật UI sau khi owner mất hoặc request ID đã lỗi thời.
3. Tác vụ ghi bền vững không nên chỉ sống trong `LaunchedEffect`/`onAppear`.
4. Khi cancel POST, giữ operation ID nếu có khả năng server đã commit, và có đường reconciliation.
5. Không gọi `NonCancellable` quanh toàn bộ network call hoặc tự tạo detached Task thiếu owner rõ.

### 16.4. Hai request tìm kiếm trả về đảo thứ tự

~~~mermaid
sequenceDiagram
    participant U as Người dùng
    participant VM as SearchStateHolder
    participant API as API client
    U->>VM: query="an" -> generation 1
    VM->>API: GET q=an
    U->>VM: query="anh" -> generation 2
    VM->>API: GET q=anh
    API-->>VM: response "anh" (gen 2)
    VM-->>U: Render kết quả "anh"
    API-->>VM: response "an" (gen 1)
    VM->>VM: Bỏ kết quả không còn thuộc generation hiện hành
~~~

Một `MutableStateFlow` hoặc `@Published` không tự giải quyết race. State holder cần cancellation và/hoặc **generation token**. Với logic dùng Flow, `flatMapLatest`/`mapLatest` có thể hủy stream cũ theo semantics, nhưng transport adapter vẫn phải phản ứng cancel; nếu response vẫn về, kiểm tra generation là lớp bảo vệ bổ sung.

### 16.5. Backoff, jitter và Retry-After

Khi nhiều client gặp lỗi 503 cùng lúc, retry ngay lập tức có thể làm server tiếp tục quá tải. Một chiến lược có thể dùng exponential backoff với jitter và giới hạn tổng ngân sách. Nếu server trả `Retry-After` theo contract, tôn trọng khoảng chờ khi phù hợp.

**Đừng retry vô hạn khi gặp 401/403/422** hoặc lỗi parse JSON. Chỉ retry những tình huống được phân loại là transient; các thao tác ghi cần bảo đảm cùng operation ID. Một nút `Thử lại` cũng phải đi qua cùng policy, không tạo đường network tách rời với retry tự động.

## 17. Phân trang: hợp đồng cursor và tính nhất quán

Ví dụ API trả `next_cursor`. Đó là **dữ liệu giao thức**, không phải thứ mà View tự ghép vào URL:

~~~text
GET /v1/notes?cursor=<opaque-cursor-from-server>
200 { items: [...], next_cursor: "opaque-next" }
~~~

Backend có thể dùng keyset/cursor paging, offset paging hoặc continuation token. Hãy coi cursor là **opaque token**: client giữ đúng giá trị server cung cấp, không tự giả định nó là số trang hoặc ID cuối trong tập.

### 17.1. Hợp đồng phân trang ở repository

~~~kotlin
data class Page<T>(
    val items: List<T>,
    val nextCursor: String?
)

interface PagedNotesRepository {
    suspend fun loadPage(cursor: String?): Page<Note>
}
~~~

Đây là một **hợp đồng lựa chọn** cho trường hợp paging, không nhất thiết thay thế `NotesRepository` của màn hình nhỏ. Dữ liệu có thể cần thêm `hasMore`, revision hoặc generation theo API contract.

### 17.2. Khi filter/sort thay đổi

Một cursor được sinh cho `filter=active` và `sort=updated_desc` có thể **không dùng được** cho `filter=archived` hoặc một query khác. State holder cần kết hợp:

~~~text
queryIdentity = (search, filter, sort, account)
generation = số phiên truy vấn
nextCursor = token thuộc generation
isLoadingNext = cờ/owner theo query
itemsByID = tập dữ liệu đã merge theo ID
~~~

Khi query đổi, reset cursor/đích dữ liệu, hủy/bỏ kết quả của generation cũ. Tránh hai trigger “gần cuối danh sách” cùng request một cursor và append trùng item. **Không dùng vị trí RecyclerView/UITableView làm identity**; ID phải ổn định theo dữ liệu.

### 17.3. Android Paging và iOS

Trên Android, **Paging 3** có thể hỗ trợ `PagingSource`, `RemoteMediator` và phối hợp Room/network nếu đủ nhu cầu. Nhưng một ứng dụng có 20 ghi chú không cần cài Paging chỉ vì “đó là cách chuyên nghiệp”.

Trên iOS, có thể dùng repository paging tự quản lý cursor hoặc data framework phù hợp. `UICollectionViewDiffableDataSource` xử lý **cập nhật cell và item identity**, **không tự tải trang từ API**. Lớp networking/repository vẫn quản lý cursor, deduplication và query generation.

### 17.4. Prefetch không được đồng nghĩa với spam API

Khi list prefetch gần cuối, UI báo ý định “cần thêm nội dung”. State holder/repository quyết định có yêu cầu trang tiếp hay không dựa vào `nextCursor`, `isLoadingNext`, cache và network budget. Khi app chuyển nền, user thay filter hoặc kết quả trả muộn, không append vào danh sách thuộc query khác.

## 18. Offline-first: repository là nơi quyết định nguồn sự thật

Một ứng dụng di động có thể mất mạng giữa lúc làm việc. Nếu UI biết trực tiếp Retrofit/URLSession, nó thường phải tự quản lý cache cho từng màn hình. Một repository đúng trách nhiệm giúp UI nhận cùng hợp đồng dữ liệu dù nội dung đến từ database hoặc server.

### 18.1. Lược đồ local-first

~~~mermaid
flowchart LR
    UI[UI: observe state] --> VM[ViewModel / state holder]
    VM --> REPO[NotesRepository]
    REPO --> DB[Room / SQLite / Core Data]
    REPO --> REMOTE[RemoteNotesDataSource]
    REMOTE --> API[HTTP client]
    API --> S[Server]
    S --> API
    API --> REMOTE
    REMOTE -->|Map + transaction| DB
    DB -->|Flow/observation| REPO
    REPO -->|Domain state| VM
~~~

Trong mô hình này, **database local là nguồn dữ liệu hiển thị được quan sát** (local source of truth) theo chính sách offline-first; API refresh cập nhật database bằng transaction. UI không nhận hai event độc lập rồi tự append nội dung HTTP vào danh sách Room. Nếu dữ liệu server chưa phản ánh pending edit của local, repository phải có **conflict/reconciliation policy**, không đơn giản overwrite local mới bằng response cũ.

### 18.2. Trạng thái đọc dữ liệu và làm mới nên tách

| Dữ liệu hiện có | Trạng thái refresh | UI phù hợp |
|---|---|---|
| Không có cache. | Đang tải lần đầu. | Loading/placeholder. |
| Không có cache. | Mất mạng. | Empty *chưa tải được*, có nút thử lại — không nói “không có ghi chú”. |
| Có cache. | Đang refresh. | Hiện danh sách cũ, chỉ báo đang cập nhật. |
| Có cache. | Refresh thất bại. | Giữ dữ liệu cũ, gắn nhãn chưa làm mới/offline. |
| Có cache. | Server xác nhận đồng bộ. | Áp transaction/revision, phát dữ liệu mới. |
| Có pending local edits. | Response server chứa phiên bản cũ. | Merge theo revision/conflict policy, không ghi đè thiếu kiểm soát. |

### 18.3. Đọc local và đồng bộ là hai lifetime khác nhau

Đóng màn hình không nên làm mất ghi chú đã lưu local. `viewModelScope` hoặc Swift `Task` gắn màn hình phù hợp với request **đang phục vụ UI**; nếu một đồng bộ đã được commit vào outbox, nó cần storage bền vững và scheduler OS phù hợp (ví dụ **WorkManager** trên Android, **BackgroundTasks/URLSession** cho loại công việc thích hợp trên iOS).

**Không hứa scheduler chạy đúng giờ**: OS điều phối theo pin, mạng và trạng thái app. Một attempt cần giữ `operationId`, frozen payload và trạng thái retry trong database; worker chỉ là cơ chế thực thi, không phải nguồn sự thật duy nhất.

### 18.4. API client không nên lưu session state của màn hình

`HTTPNotesAPI` có thể là một đối tượng dùng chung theo môi trường server/account session, nhưng không nên giữ `selectedNoteId`, `scrollPosition`, chuỗi TextField hoặc `isSnackbarOpen`. Những thuộc tính đó thuộc state holder/UI owner. Nếu dùng một singleton HTTP client cho nhiều tài khoản, **auth layer phải xác định đúng credential tại thời điểm request**, không vô tình tái sử dụng token U1 sau khi đăng nhập U2.

### 18.5. Đồng bộ ghi dữ liệu cần ràng buộc riêng

Với `POST /v1/notes`, việc lưu local có thể tạo `localId`, sau đó remote trả `serverId`. Repository phải:

1. Lưu local note và outbox item trong transaction.
2. Sinh operation ID ổn định cho mỗi **ý định tạo**.
3. Retry cùng key/payload khi network timeout trong phạm vi API contract.
4. Sau server ACK, map `localId ↔ serverId` để UI **không hiển thị hai ghi chú**.
5. Giữ revision/ETag và conflict policy nếu dữ liệu bị sửa ở nhiều thiết bị.
6. Phân biệt **đã lưu trên thiết bị** và **đã đồng bộ với máy chủ**.

Đó là chính sách repository/data layer, **không thuộc API client thuần**. API client chỉ biết gửi request được cấu hình; nó không thể tự quyết định cách merge bản ghi ngoại tuyến vào danh sách người dùng.

## 19. Bảo mật: kết nối an toàn và phân quyền ở đúng ranh giới

Tách API client khỏi giao diện không chỉ giúp kiểm thử. Nó còn giúp tập trung những điểm bảo mật bắt buộc và tránh vô tình sao chép credential vào nhiều màn hình.

### 19.1. HTTPS và trust policy

- Dùng **HTTPS/TLS** cho API, không tùy tiện tắt certificate validation để “sửa lỗi mạng” trên thiết bị thật.
- Trên Android, kiểm tra **Network Security Configuration** nếu cần cấu hình trust anchors, debug certificates hoặc cleartext policy. Một exception dành cho debug **không được rò sang release**.
- Trên iOS, **App Transport Security (ATS)** có thể giới hạn các kết nối không đáp ứng chính sách. Không thêm ngoại lệ rộng trong Info.plist chỉ để một API HTTP tự dựng hoạt động.
- Khi kết nối có proxy, Wi-Fi captive portal hoặc certificate khác dự kiến, không bỏ qua cảnh báo TLS rồi gửi Authorization header.
- Certificate/public-key pinning có thể được cân nhắc theo threat model, nhưng cần quy trình **rotation, backup pin và incident recovery**; pinning sai có thể làm toàn bộ app không kết nối được sau thay chứng thư.

### 19.2. Auth và authorization có trách nhiệm khác nhau

`Authorization: Bearer ...` chứng minh một **phiên truy cập** theo server contract, không bảo đảm người dùng có quyền xem mọi ghi chú. Backend phải xác minh authorization theo note/workspace/tenant. Client không được lấy query `userId=U-17` trong URL để tự quyết định quyền.

Một tài khoản có thể bị thu hồi quyền trong khi cache local vẫn có dữ liệu. Repository phải có chính sách partition và dữ liệu offline theo session; sau logout/đổi tài khoản, không hiển thị ghi chú của người dùng cũ cho tài khoản mới.

### 19.3. Lưu credential đúng loại

| Dữ liệu | Nơi phù hợp hơn | Không nên đặt ở |
|---|---|---|
| Access token ngắn hạn. | Auth service; bộ nhớ theo session và bảo vệ storage khi cần. | Source code, resource string, URL query, crash log. |
| Refresh token. | Lưu trữ credential bảo mật phù hợp nền tảng, ví dụ Keychain ở iOS. | `SharedPreferences` plaintext hoặc UserDefaults không có threat model. |
| API base URL/public config. | Build/environment config có kiểm soát. | Đừng nhầm public config với secret; không dựa vào ẩn URL để bảo vệ API. |
| Client operation ID. | Repository/outbox theo account và TTL phù hợp. | Access token hoặc dữ liệu riêng tư được nhúng trong ID. |
| Local note data. | Database/file theo data protection và permission model. | Biến toàn cục chia sẻ giữa tài khoản mà không phân vùng. |

Android Keystore chủ yếu quản lý **khóa mật mã**, không phải một bảng lưu tùy ý mọi token trực tiếp. Cần một thiết kế lưu trữ phù hợp với API/phiên bản Android. Trên iOS, Keychain có cơ chế bảo vệ credential, còn Core Data/SQLite có trách nhiệm lưu dữ liệu ứng dụng; không đồng nhất chúng.

### 19.4. Các nguồn đầu vào URL không tin cậy

Nếu app nhận deep link, QR code hoặc remote config và chuyển chuỗi đó thành API base URL, bạn có thể vô tình gửi token production đến host do người khác chỉ định. Client nên dùng **allowlist host, scheme HTTPS, endpoint/route rõ ràng** và không chấp nhận user input làm authority của request có auth.

Với upload/download, kiểm tra kích thước file, MIME/content type thực, response body budget và nơi lưu; đừng dùng tên file/path từ server để ghi vào vị trí tùy ý trên thiết bị. URLSession/OkHttp chỉ hỗ trợ I/O, **không tự kiểm tra quyền truy cập file hoặc tính hợp lệ domain data**.

### 19.5. Bảo vệ dữ liệu trong log và analytics

Những thứ cần tránh ghi trực tiếp:

~~~text
Authorization: Bearer <token>
Cookie: session=...
POST body chứa mật khẩu, token, nội dung ghi chú riêng tư
URL chứa email, mã mời, access code
JSON response chứa thông tin khách hàng
~~~

Thay vào đó có thể ghi **request type, status class, elapsed time, retry count, correlation ID được phép** và aggregate metrics. Dữ liệu telemetry phải có retention/permission rõ. Một số header như request correlation ID có thể giúp điều tra nhưng không nên dùng nó để vượt auth hoặc trả dữ liệu của tài khoản khác.

## 20. Hiệu năng, tài nguyên và khả năng quan sát

### 20.1. Một HTTP client dùng chung không có nghĩa một request chạy mãi

Connection pooling của OkHttp và `URLSession` giúp tái sử dụng kết nối; không nên tạo client/session mới cho từng row. Nhưng **lifetime của từng request** vẫn phải có owner và cancellation. Một API client có thể dùng chung trong scope ứng dụng trong khi request GET danh sách bị hủy khi query thay đổi.

### 20.2. Kích thước response và parse JSON

Nếu backend gửi 100.000 item cho một màn hình chỉ hiển thị 20 hàng, mobile vẫn tốn pin, RAM, CPU và thời gian decode. Cần phối hợp:

1. **Phân trang ở backend** theo cursor/limit hợp lý.
2. Chỉ trả những field cần thiết theo endpoint contract.
3. Giới hạn kích thước body và độ sâu dữ liệu theo threat model.
4. Thực hiện decode/transform nặng không chặn frame rendering.
5. Tải ảnh thumbnail có kích thước phù hợp, không download ảnh full-resolution cho cell 80 dp/pt.
6. Cache có quota và invalidation, không giữ response vô hạn.

Trên Android, Retrofit/OkHttp thường chạy networking ngoài main thread với coroutine adapter, nhưng những phép biến đổi lớn có thể cần dispatcher thích hợp; trên iOS, `URLSession.data(for:)` không block main actor như một synchronous socket call, nhưng mapping quá nặng trên main actor có thể vẫn làm UI giật.

### 20.3. Cache HTTP và cache nghiệp vụ khác nhau

| Kiểu cache | Ai điều khiển? | Dùng cho |
|---|---|---|
| **HTTP cache** | Cache headers (`Cache-Control`, `ETag`, `Last-Modified`) và transport/client policy. | Tái sử dụng HTTP representation theo điều kiện server. |
| **Local database** | Repository và data sync policy. | Offline read, pending edits, truy vấn domain, nhiều màn hình quan sát. |
| **Image cache** | Image loader + disk/memory quota. | Thumbnail/cell, request deduplication. |
| **In-memory screen state** | State holder. | Giữ những gì UI đang hiển thị và input tạm. |

HTTP cache không đồng nghĩa offline-first: một response từ cache có thể quá cũ để ghi dữ liệu, bị phân vùng sai account hoặc không có khả năng merge pending edits. Ngược lại, repository local-first có thể **sử dụng** HTTP cache nhưng vẫn cần schema/transaction để bảo vệ dữ liệu.

### 20.4. ETag/If-None-Match và conflict

Khi server hỗ trợ `ETag`, client có thể gửi `If-None-Match` để hỏi representation đã đổi chưa. Trả `304 Not Modified` cho phép tái sử dụng bản cache phù hợp. Khi update tài nguyên, `If-Match` có thể dùng để ngăn ghi đè revision không còn hiện hành theo contract.

**Không dùng ETag như phép chứng minh người dùng có quyền**. Server vẫn phải auth/authorize request; mỗi tài khoản có thể thấy representation khác nhau. Phải tôn trọng `Vary`/cache partition và policy của API.

### 20.5. Các chỉ số nên quan sát

| Chỉ số | Câu hỏi trả lời | Không suy luận quá mức |
|---|---|---|
| Request latency p50/p95. | Bao lâu một API trả kết quả ở thiết bị thật? | Không thể dùng thời gian trung bình thay p95 ở mạng yếu. |
| HTTP status classes. | Bao nhiêu 2xx/4xx/5xx theo endpoint/version? | 4xx không phải lúc nào lỗi app; đôi khi validation/permission đúng. |
| Retry và cancellation rate. | Có retry storm hoặc request không còn cần thiết? | Cancel nhiều có thể bình thường trong search-as-you-type. |
| Cache hit/miss và data staleness. | Người dùng có xem offline? Dữ liệu quá cũ? | Hit cao không chứng minh dữ liệu đúng revision. |
| Decode/mapper failures. | API contract có thay đổi hoặc trả malformed payload? | Không nên log raw body chứa dữ liệu nhạy cảm. |
| Time to usable content. | Bao lâu màn hình có nội dung dùng được? | Không bằng toàn bộ HTTP latency nếu cache hiển thị trước. |
| Outbox pending count/age. | Có dữ liệu chờ đồng bộ quá lâu? | Pending không luôn là lỗi: thiết bị có thể cố ý offline. |

Gắn mỗi chỉ số với **endpoint, build version, kết nối, OS và environment** trong phạm vi privacy được phép. Có thể dùng correlation ID từ server để ghép log phía backend, nhưng **không để log trở thành kho token/PII**.

### 20.6. Bảo vệ trải nghiệm người dùng

Khi refresh danh sách thất bại, giữ các ghi chú đã cache và hiển thị nhãn **“Chưa làm mới được”** cùng nút Thử lại thường hữu ích hơn xóa cả màn hình. Nếu operation tạo ghi chú bị timeout, UI cần trạng thái **không xác định** thay vì khẳng định “lưu thất bại”.

Giao diện loading/error cần accessible labels, vùng chạm đủ lớn và không chỉ dựa vào màu. API client không trực tiếp hiện toast, nhưng chất lượng error contract của nó quyết định UI có thể truyền đạt kết quả chính xác hay không.

## 21. Kiểm thử theo hợp đồng: giả lập data source thay vì gọi mạng thật

### 21.1. Hình tháp kiểm thử theo ranh giới

| Phạm vi | Dependency dùng trong test | Xác minh |
|---|---|---|
| **Domain/use case unit test** | Fake `NotesRepository`. | Validation, sort, policy, kết quả domain. |
| **ViewModel/state holder unit test** | Fake use case/repository; coroutine test scheduler hoặc Swift test async. | Loading/content/error, cancellation, stale result, không gọi API từ render. |
| **DTO mapper unit test** | JSON mẫu theo contract hoặc DTO được dựng trực tiếp. | Required fields, timestamp, unknown enum, null, dữ liệu lỗi. |
| **HTTP client integration test** | Mock HTTP server hoặc `URLProtocol` stub. | Path/query/header/JSON/status/error mapping/timeout. |
| **Repository integration test** | Test DB + fake HTTP/real local transaction. | Cache, merge, offline, revision, migration, outbox. |
| **UI/instrumented test** | Fake state holder hoặc test service kiểm soát. | Accessibility, retry action, back stack, loading/empty/offline. |
| **End-to-end/staging** | Backend xác thực môi trường kiểm thử. | API version, TLS, auth/session, release signing và vận hành thực. |

Một test UI click nút “Thử lại” không chứng minh server dedupe đúng. Ngược lại, một test DTO mapping thành công không chứng minh screen reader đọc được error state. **Mỗi tầng test một hợp đồng cụ thể.**

### 21.2. Android: fake repository cho ViewModel

~~~kotlin
class FakeNotesRepository(
    var result: List<Note> = emptyList(),
    var failure: Exception? = null
) : NotesRepository {
    var calls = 0

    override suspend fun listNotes(): List<Note> {
        calls += 1
        failure?.let { throw it }
        return result
    }
}
~~~

Ví dụ kiểm tra ViewModel không cần tạo Retrofit:

~~~kotlin
@OptIn(ExperimentalCoroutinesApi::class)
@Test
fun viewModelShowsContentFromRepository() = runTest {
    Dispatchers.setMain(
        StandardTestDispatcher(testScheduler)
    )
    try {
        val fake = FakeNotesRepository(
            result = listOf(
                Note(
                    id = "N-101",
                    title = "Kiểm tra thiết bị",
                    updatedAt = Instant.parse(
                        "2026-12-15T08:30:00Z"
                    ),
                    syncState = SyncState.SYNCED
                )
            )
        )
        val model = NotesViewModel(GetNotesUseCase(fake))
        advanceUntilIdle()

        assertEquals(1, fake.calls)
        val state = model.state.value as NotesUiState.Content
        assertEquals("N-101", state.rows.first().id)
        assertEquals("Đã đồng bộ", state.rows.first().syncLabel)
    } finally {
        Dispatchers.resetMain()
    }
}
~~~

Mẫu dùng `kotlinx-coroutines-test` và JUnit/test assertions, cần import và dependency tương ứng. Trong suite production nên dùng một **MainDispatcherRule** thống nhất, dọn ViewModel/job nếu test tạo lifecycle dài, và chạy các test riêng cho lỗi/cancel. **Không cần một endpoint đang chạy** để kiểm tra ViewModel ánh xạ domain sang state.

### 21.3. Android: MockWebServer xác minh HTTP contract

Ví dụ định hướng dùng `MockWebServer`:

~~~kotlin
val server = MockWebServer()
server.enqueue(
    MockResponse()
        .setResponseCode(200)
        .setBody(
            """{"items":[{"id":"N-101",
             "title":"Kiểm tra thiết bị",
             "updated_at":"2026-12-15T08:30:00Z",
             "sync_status":"synced"}],
             "next_cursor":null}"""
        )
)
server.start()

try {
    val retrofit = Retrofit.Builder()
        .baseUrl(server.url("/"))
        .addConverterFactory(GsonConverterFactory.create())
        .build()
    val api = retrofit.create(NotesApi::class.java)

    val page = api.fetchPage(cursor = "abc")
    check(page.items?.size == 1)

    val recorded = server.takeRequest()
    check(recorded.method == "GET")
    check(recorded.path == "/v1/notes?cursor=abc")
} finally {
    server.shutdown()
}
~~~

Đây là **đoạn test body**, cần đặt trong test runner/coroutine thích hợp và có import/dependency MockWebServer; không phải script Kotlin độc lập. Với tests có auth, kiểm tra request header đúng **nhưng không in token vào log**. Test thêm 401, 403, 429, 500, body malformed, response chậm, timeout và redirect sang host lạ.

### 21.4. Swift: fake repository và URLProtocol

Một fake repository theo `NotesRepository`:

~~~swift
struct FakeNotesRepository: NotesRepository {
    let notes: [Note]

    func listNotes() async throws -> [Note] {
        notes
    }
}

func testGetNotes() async throws {
    let expected = Note(
        id: "N-101",
        title: "Kiểm tra thiết bị",
        updatedAt: Date(timeIntervalSince1970: 0),
        syncState: .synced
    )
    let useCase = GetNotes(
        repository: FakeNotesRepository(notes: [expected])
    )
    let result = try await useCase.execute()
    assert(result.count == 1 && result[0].id == "N-101")
}
~~~

Trong XCTest/Swift Testing thực tế, dùng assertion và test declaration theo framework, quản lý actor isolation/concurrency cho fixtures. Khi cần kiểm tra `URLSessionNotesAPI`, cấu hình một `URLSessionConfiguration.ephemeral` có `protocolClasses` chứa custom `URLProtocol` stub; stub trả `HTTPURLResponse` cùng body JSON để xác minh path/header, status mapping và decoding. Trong Swift 6 strict concurrency, trạng thái handler của stub dùng chung phải được **đồng bộ hóa** hoặc thiết kế không mutable static data race.

**Đừng kiểm thử HTTP adapter bằng cách phát request tới production rồi hy vọng trả kết quả giống nhau.** Test đó tốn mạng, phụ thuộc session, có thể làm thay đổi dữ liệu thật và không chủ động tạo các lỗi hiếm.

### 21.5. Test khi mạng đến muộn và khi UI bị hủy

Một bộ test đáng tin cần tạo các trình tự:

~~~text
Query A bắt đầu → Query B bắt đầu → B thành công → A thành công muộn
Kỳ vọng: UI vẫn là kết quả B.

GET đang chờ → người dùng rời màn hình → callback đến muộn
Kỳ vọng: không cập nhật view đã mất; không báo lỗi cancellation.

Local cache có N-101 → refresh 503
Kỳ vọng: N-101 vẫn hiển thị, kèm trạng thái chưa làm mới.

GET trả HTTP 200 + JSON thiếu id
Kỳ vọng: mapper báo contract error, UI không hiển thị "danh sách rỗng".

U1 đang xem danh sách → logout → U2 đăng nhập → response U1 về
Kỳ vọng: không hiển thị dữ liệu U1 dưới session U2.

POST tạo ghi chú → server commit → response timeout → retry cùng key
Kỳ vọng: không tạo bản ghi thứ hai trong backend contract.
~~~

Những tình huống này cần fake/stub có thể điều khiển **thứ tự phản hồi**, không dùng `sleep(1000)` trong test và hy vọng scheduler chạy đúng thứ tự.

## 22. Bài thực hành: chuyển màn hình ghi chú sang API client độc lập

### 22.1. Tình huống ban đầu

Một nhóm đang chuẩn bị phát hành ứng dụng Android và iOS có tính năng **Xem danh sách ghi chú**. Trước đây danh sách luôn tải online; nay sản phẩm yêu cầu hiển thị ghi chú đã cache khi mất mạng và cho phép refresh thủ công.

Mã Android hiện tại được rút gọn:

~~~kotlin
@Composable
fun ProblemNotesScreen() {
    var text by remember { mutableStateOf("Đang tải") }

    LaunchedEffect(Unit) {
        val api = Retrofit.Builder()
            .baseUrl("https://api.example.org/")
            .addConverterFactory(GsonConverterFactory.create())
            .build()
            .create(NotesApi::class.java)

        try {
            val page = api.fetchPage()
            text = page.items?.joinToString { it.title.orEmpty() }
                ?: "Không có ghi chú"
        } catch (e: Exception) {
            text = "Không có ghi chú"
        }
    }
    Text(text)
}
~~~

Với giao diện SwiftUI, nhóm cũng có một `View` tương tự tự tạo `URLSession.shared`, gọi endpoint trong `onAppear`, parse JSON ngay trong view rồi hiển thị `"No notes"` khi bắt exception.

**Chẩn đoán sơ bộ:**

- HTTP client được tạo trong UI; transport config và auth không được chia sẻ.
- JSON DTO được biến thẳng thành string hiển thị, không có domain model.
- Không có phân biệt **danh sách trống** với **network/contract failure**.
- Một request bị hủy có thể bị bắt như lỗi và hiển thị sai trạng thái.
- Không có cơ chế lưu local hoặc nguồn dữ liệu thống nhất.
- Việc thay endpoint hoặc thử nghiệm offline đòi sửa Composable/View.

**Không nên chỉ sửa bằng cách chuyển đoạn Retrofit sang một hàm toàn cục** rồi tiếp tục trả JSON raw cho UI; cần ranh giới trách nhiệm có thể kiểm thử.

### 22.2. Hợp đồng dữ liệu bài tập

Backend sử dụng `GET /v1/notes` trả:

~~~json
{
  "items": [
    {
      "id": "N-101",
      "title": "Kiểm tra thiết bị",
      "updated_at": "2026-12-15T08:30:00Z",
      "sync_status": "synced"
    },
    {
      "id": "N-202",
      "title": "Kiểm tra kết nối",
      "updated_at": "2026-12-15T08:45:00Z",
      "sync_status": "pending"
    }
  ],
  "next_cursor": "page-2"
}
~~~

Mọi ID, endpoint và ngày giờ là **dữ liệu đào tạo**. Giả định múi giờ trong JSON là UTC; ứng dụng sẽ hiển thị giờ địa phương theo cấu hình/locale của người dùng, không parse chuỗi thành thời điểm local tùy tiện.

Ở lần lấy trang tiếp theo, giả định:

~~~json
{
  "items": [
    {
      "id": "N-303",
      "title": "Ghi chú ngoại tuyến",
      "updated_at": "2026-12-15T09:00:00Z",
      "sync_status": "failed"
    }
  ],
  "next_cursor": null
}
~~~

Giả định cache trên thiết bị hiện đang có **N-101** và **N-202** thuộc cùng tài khoản, với nhãn “chưa làm mới từ server”. Khi mất mạng, repository phải trả các dữ liệu này để UI tiếp tục dùng được; không gọi network rồi xóa cache vì refresh thất bại.

### 22.3. Những yêu cầu cần thiết kế

1. Vẽ dependency graph từ **UI → state holder → use case/repository port → concrete repository → local/remote data sources → HTTP client**. Đặt rõ lớp nào có thể import Retrofit/URLSession.
2. Định nghĩa `Note` domain không chứa JSON annotation, view binding hoặc `URLSessionTask`.
3. Định nghĩa `NoteDTO`/`NotesPageDTO`, mapper thời gian/trạng thái và cách ứng xử nếu `id=null`.
4. Viết repository interface cung cấp dữ liệu ghi chú cho UI. Nếu chọn local-first, xác định **observe local** và **refresh remote** là hai hành động khác nhau.
5. Trên Android, tạo `NotesApi` bằng Retrofit trong composition root và fake repository để test ViewModel.
6. Trên iOS, tạo `RemoteNotesServing` bằng URLSession và fake `NotesRepository` để test state holder.
7. Thiết kế UI state cho **Loading, Content, Empty, Refreshing, RefreshError, Offline** mà không nhầm lỗi network thành dữ liệu rỗng.
8. Khi nhận `next_cursor="page-2"`, thiết kế cách nạp trang kế tiếp và merge theo ID; không cho hai sự kiện cuộn đồng thời tải cùng cursor vô hạn.
9. Thử query tìm kiếm liên tiếp “ki” và “kiem”; phản hồi của truy vấn cũ đến muộn không được ghi đè UI mới.
10. Thiết kế auth service để refresh token khi 401 và bảo vệ logout/đổi tài khoản; View không tự tạo Bearer header.
11. Lập test khi JSON sai, TLS lỗi, 403, 429, 500, timeout, mất mạng và user rời màn hình.
12. Giải thích quy tắc khác nhau giữa cancel **GET** đọc danh sách và cancel **POST** tạo ghi chú; xác định khi nào cần idempotency key.

### 22.4. Đầu ra mong muốn

Một phương án thiết kế:

~~~text
presentation/
  NotesListScreen (Compose / SwiftUI / Views / UIKit)
  NotesViewModel / NotesScreenModel
  NotesUiState

domain/
  Note
  NotesRepository (port)
  GetNotes / RefreshNotes

data/
  DefaultNotesRepository
  LocalNotesDataSource / NoteEntity
  RemoteNotesDataSource
  NoteDTO + NoteMapper

network/
  NotesApi (Retrofit / URLSession)
  AuthSession
  TransportConfiguration

app/
  CompositionRoot / DI modules
~~~

Đây là **sơ đồ trách nhiệm**, không bắt buộc tên thư mục hoặc ngôn ngữ class giống nhau trên Android/iOS. Với dự án nhỏ có thể gộp `data/network` mà vẫn giữ interface cho domain và không để UI gọi URL trực tiếp.

### 22.5. Bảng tự đối chiếu kết quả

| Tình huống | Kết quả đúng | Nếu thiết kế sai thường thấy |
|---|---|---|
| API 200 trả 2 ghi chú. | UI hiển thị N-101 và N-202, trạng thái/domain được map đúng. | UI nối chuỗi JSON tùy ý, mất identity/không cập nhật cell đúng. |
| API 200 trả `items=[]`. | Empty state thật nếu là dữ liệu có thẩm quyền và không có cache/pending khác. | Không phân biệt empty với lỗi. |
| API 200 nhưng thiếu `id`. | Mapper báo contract error/loại theo policy rõ; telemetry an toàn. | Crash `!!` hoặc gán ID rỗng và mất stable identity. |
| GET timeout, có cache N-101/N-202. | Vẫn hiển thị cache, thông báo refresh chưa thành công. | Xóa list rồi hiện “Không có ghi chú”. |
| Nhận `next_cursor="page-2"`. | Load trang tiếp bằng cursor, merge N-303 theo ID và query generation. | UI tự tăng page số và append trùng. |
| Search query mới về trước query cũ. | Giữ kết quả query mới. | Callback cũ ghi đè danh sách. |
| HTTP 401. | Auth coordinator xử lý refresh/sign-in theo policy. | Composable tự gọi login, nhiều request refresh trùng. |
| HTTP 403. | Trạng thái không có quyền; không lộ cache của account khác. | Retry liên tục hoặc hiển thị dữ liệu U1 khi U2 đang đăng nhập. |
| JSON date không parse. | Contract/mapping error có thể test, không bịa ngày hiện tại. | Màn hình hiện timestamp sai. |
| UI bị hủy khi GET đang chạy. | Hủy/bỏ result theo owner, không cập nhật view cũ. | Callback gây crash/leak. |
| POST tạo ghi chú timeout sau commit. | Tra cứu/retry cùng operation ID theo backend contract. | Dùng request mới/key mới tạo duplicate. |

### 22.6. Tiêu chí nghiệm thu

- UI không chứa URL, HTTP annotation, JSON parsing hoặc auth header logic.
- Domain không phụ thuộc Retrofit, OkHttp, URLSession, UIKit hay Compose.
- Có DTO mapping, phân biệt data lỗi với danh sách rỗng và có unit tests.
- Một fake repository có thể điều khiển danh sách/error để test UI mà không cần mạng.
- HTTP adapter có integration test kiểm tra method/path/query/header/status.
- Local-first repository giữ dữ liệu cache khi refresh lỗi, phân vùng đúng tài khoản.
- Pagination và search không append trùng hoặc nhận response lỗi thời.
- Code minh họa không hứa cancel một POST đồng nghĩa server rollback.

### 22.7. Một hướng giải tham khảo

Trên Android, `NotesViewModel` phụ thuộc `GetNotesUseCase`, use case phụ thuộc `NotesRepository`. `DefaultNotesRepository` đọc Room `Flow` làm nguồn hiển thị và dùng `RemoteNotesDataSource` để gọi Retrofit, map DTO thành domain/entity và cập nhật Room trong transaction. Composable collect `NotesUiState`, chỉ gửi callback refresh.

Trên iOS, `NotesScreenModel` phụ thuộc `NotesRepository` protocol. Repository kết hợp local persistence và `URLSessionNotesAPI` trong data layer; SwiftUI/UIKit chỉ render state, không biết JSON. **Cả hai** đều dùng stable ID để merge dữ liệu, kiểm tra account/tenant, nhận lỗi domain có ý nghĩa và dùng test double của repository/HTTP layer.

## 23. Sai lầm thường gặp và cách khắc phục

| Sai lầm | Triệu chứng | Cách chỉnh |
|---|---|---|
| Đặt Retrofit/URLSession call trực tiếp trong UI. | Khó test offline, request lặp khi màn hình dựng lại. | Chuyển vào adapter/repository và inject qua state holder. |
| Mỗi màn hình tự tạo HTTP client riêng. | Lặp timeout/auth/log config, kém pooling. | Cấu hình transport dùng chung ở composition root. |
| Cho domain import DTO/annotation của HTTP SDK. | Đổi JSON làm use case và UI phải sửa. | Mapper ở data boundary, domain type độc lập. |
| Trả `Response<Body>`/`URLResponse` từ repository cho View. | UI phải hiểu HTTP code/header. | Trả domain data/typed error; UI chỉ biểu diễn. |
| Bắt mọi exception rồi trả `emptyList()`. | API lỗi bị báo thành “không có dữ liệu”. | Phân loại lỗi, giữ cache/hiển thị retry. |
| Bắt mọi exception rồi báo “mất Internet”. | 403/422/JSON sai/TLS fail bị hiểu nhầm. | Map theo transport + endpoint contract. |
| Nuốt coroutine/Task cancellation. | Callback lạ hoặc lỗi hiển thị khi rời màn hình. | Giữ cancellation semantics và owner đúng. |
| Gửi POST lại bằng key mới sau timeout. | Tạo bản ghi trùng nếu server đã commit. | Retry cùng operation ID/payload và server idempotency. |
| Đưa token vào query/log hoặc source code. | Rò credential và session. | Auth service/storages bảo mật, header injection có host policy, redaction. |
| Dùng một singleton chứa selected row, URL và token. | Rò state giữa màn hình hoặc tài khoản. | Phân chia scope: UI, repository, session, transport. |
| Tạo DTO bằng non-null nhưng bỏ qua null khi decode. | Crash hoặc record sai khi JSON thiếu field. | Validation mapper rõ, test malformed response. |
| Dùng model database làm response DTO và UI model. | API change/migration làm mọi layer đổi. | Tách model khi có lý do thực; mapper có test. |
| Nối URL query string bằng thủ công. | Encoding sai, query injection, sai cursor. | URLComponents/Retrofit `@Query`/typed URL builders. |
| Retry 429/503 ngay không backoff. | Quá tải backend và pin/mạng. | Retry budget, jitter, Retry-After theo contract. |
| Chỉ đo request count, không đo time-to-content. | Tưởng API nhanh nhưng UI vẫn chậm. | Đo parse, cache, frame và usable content. |
| Luôn reload toàn màn hình khi một item đổi. | Scroll nhảy, hiệu năng kém. | Domain item ID, diff/partial UI update. |
| Để image cell gọi network trực tiếp. | Cell reuse nhận nhầm ảnh hoặc gửi request trùng. | Image loader có cache/cancel/identity. |
| Dùng cache HTTP thay database cho mọi offline edit. | Không có outbox, merge hoặc conflict policy. | Repository + local persistence + sync strategy. |
| Đưa mọi business policy vào generic interceptor. | Khó debug, request bất ngờ thay đổi ngữ nghĩa. | Interceptor lo transport; use case/repository lo domain. |
| Chỉ test online trên một máy dev. | Bỏ lỗi timeout, TLS, session rotation, process death. | Unit/integration/device matrix theo ranh giới. |
| Tạo interface cho mọi class bất kể nhu cầu. | Nhiều lớp forwarding không tạo giá trị. | Abstraction chỉ ở dependency/test/variation seam có ích. |
| Gọi mọi lỗi là “Không có ghi chú”. | Người dùng không thể biết cần retry/đăng nhập. | Trạng thái domain/UI rõ: Empty ≠ Error ≠ Offline. |

## 24. Checklist triển khai trước khi phát hành

### A. Ranh giới phụ thuộc

- [ ] Mỗi màn hình chỉ nhận **UI state và callbacks**, không khởi tạo HTTP client/JSON parser.
- [ ] State holder/ViewModel chỉ gọi use case/repository abstraction, không giữ URL/credential thô.
- [ ] Domain model và use case không import HTTP SDK hoặc framework UI.
- [ ] Repository implementation nhận data sources qua DI/factory và trả domain data/typed errors.
- [ ] DTO và entity local không được dùng làm UI state một cách vô thức; mapper có quy tắc rõ.
- [ ] Composition root là nơi chọn production/staging/test dependencies, không dùng singleton khó thay thế.
- [ ] Không tạo abstraction generic quá mức: mỗi lớp mới có nhiệm vụ được giải thích và test.

### B. Hợp đồng API và dữ liệu

- [ ] Endpoint, method, path/query encoding, request/response schema và error schema được tài liệu hóa.
- [ ] Các field bắt buộc, nullability, ngày giờ, enum chưa biết và ID không hợp lệ có validation rõ.
- [ ] API version thay đổi không khiến UI phải đọc lại JSON thô hoặc thay endpoint trong màn hình.
- [ ] Có mapping phân biệt **empty** với **network/contract/permission error**.
- [ ] Phân trang có cursor/offset đúng contract, không append trùng hoặc dùng page token sai query.
- [ ] Dữ liệu cache và remote merge theo stable ID, account, revision/ETag và policy được công bố.
- [ ] POST có side effect có idempotency/reconciliation khi sản phẩm cho retry an toàn.

### C. Android

- [ ] Retrofit interface mô tả transport; OkHttp cấu hình timeout/interceptor ở composition root.
- [ ] HTTP client được tái sử dụng, không tạo mỗi click/Composable/ViewHolder.
- [ ] Coroutine cancellation được truyền đúng; `CancellationException` không trở thành lỗi mạng giả.
- [ ] ViewModel dùng `viewModelScope` theo owner; UI collect `StateFlow` theo lifecycle.
- [ ] Room/WorkManager chỉ được dùng khi persistence/background policy phù hợp, không chạy như một lời hứa chính xác thời gian.
- [ ] Có test fake repository, mapper, MockWebServer và thiết bị thật ở các state khó.
- [ ] Dependency versions được kiểm tra tương thích với minSdk, Kotlin compiler, AGP và SDK được dùng.

### D. iOS/iPadOS

- [ ] URLSession adapter được inject, không gọi từ `body`/`cellForRowAt`.
- [ ] Swift protocol dùng domain return type, DTO decoding và mapper nằm ngoài SwiftUI/UIKit.
- [ ] `@MainActor`/actor isolation của state holder và repository được xác định rõ.
- [ ] URLSession cancellation không bị hiểu sai là server rollback.
- [ ] Các cửa sổ/scene không dùng chung selection hoặc raw view state ngoài ý muốn.
- [ ] ATS/TLS và Keychain/data protection theo threat model; token không hardcode trong app.
- [ ] Có test fake repository, URLProtocol stub, XCUITest và thử network offline/cellular.
- [ ] API availability/concurrency warnings được kiểm tra ở Xcode/Swift target thực.

### E. Bảo mật, vận hành và trải nghiệm

- [ ] Authorization header chỉ đi đến host được tin cậy; redirect behavior và logging đã được kiểm tra.
- [ ] Không bỏ qua TLS certificate validation trong bản phát hành.
- [ ] Auth refresh được serialize/coordinated, có giới hạn retry và đường sign-in rõ.
- [ ] Cache/outbox/data nhạy cảm được partition đúng account và xử lý khi logout.
- [ ] Có timeout/retry/backoff budget, phân biệt GET với write operation.
- [ ] Có số liệu latency, cache staleness, decoding errors, cancellation và outbox age không lộ PII.
- [ ] UI hiển thị thông điệp dễ hiểu, hỗ trợ TalkBack/VoiceOver, retry có vùng chạm thích hợp.
- [ ] Đã test 401/403/429/5xx, JSON malformed, timeout, response đến muộn, process recreation và app mất mạng.
- [ ] Phần tử ghi chú offline vẫn dùng được theo chính sách, không biến “mạng lỗi” thành “danh sách trống”.

## 25. Câu hỏi tự kiểm tra

**Câu 1.** Một Composable gọi Retrofit trực tiếp trong `LaunchedEffect(Unit)` rồi parse JSON và hiện danh sách. Lỗi kiến trúc chính là gì? Việc đưa call vào `LaunchedEffect` có làm nhiệm vụ HTTP tự động thuộc đúng lớp không?

**Câu 2.** Phân biệt `NotesApi`, `RemoteNotesDataSource`, `NotesRepository` và `GetNotesUseCase` theo loại dữ liệu và trách nhiệm. Khi nào có thể gộp hai lớp mà vẫn giữ phân tách tốt?

**Câu 3.** Vì sao không nên trả `retrofit2.Response<NotesPageDto>` từ một repository interface domain cho ViewModel?

**Câu 4.** API cũ trả `"subject"`, API mới trả `"title"`. Nếu cả hai cùng đại diện tiêu đề ghi chú, những phần nào nên thay đổi, và phần nào ideally giữ nguyên?

**Câu 5.** Một response 200 có `"items": null` và một response 200 có `"items": []`. UI có nên hiển thị “Chưa có ghi chú” giống nhau không?

**Câu 6.** Khi `updated_at` không parse được, vì sao việc gán `Date()`/`Instant.now()` có thể nguy hiểm?

**Câu 7.** Một HTTP call trả `401` trong lúc năm request cùng hoạt động. Vì sao không cho từng ViewModel tự refresh token? Lớp nào nên điều phối?

**Câu 8.** Tại sao phải phân biệt timeout khi GET với timeout khi POST tạo ghi chú?

**Câu 9.** Khi user thay search từ A sang B, response B đến trước A. Cơ chế nào ngăn dữ liệu A ghi đè B mà không bắt UI tự hiểu HTTP?

**Câu 10.** Người dùng đóng Fragment trong lúc GET đang chạy. `CancellationException` nên được xử lý ra sao và vì sao không hiện snackbar “Mạng lỗi”?

**Câu 11.** Một HTTP cache trả danh sách cũ nhưng app có một ghi chú mới đang chờ sync trong Room. Vì sao chỉ dùng HTTP cache làm nguồn sự thật có thể làm mất nội dung trên UI?

**Câu 12.** Một iPad có hai cửa sổ mở danh sách ghi chú, một cửa sổ đang ở tài khoản U1, cửa sổ kia chuyển sang U2 trong luồng sản phẩm hỗ trợ. Những scope nào cần tách và API client cần làm gì?

**Câu 13.** Cursor `"page-2"` dành cho bộ lọc `active` có dùng được khi người dùng chuyển sang `archived` không? Cần lưu metadata gì theo query?

**Câu 14.** Một DTO có trường `status` chưa biết. Khi nào nên map sang `UNKNOWN` và khi nào nên phát lỗi contract?

**Câu 15.** Unit test ViewModel bằng fake repository có đủ chứng minh URL, header Authorization và JSON decoder đã đúng không? Nên thêm loại test nào?

**Câu 16.** Tại sao không nên tắt TLS verification để “chữa lỗi trên Wi-Fi của khách hàng”? Có thể điều tra gì thay thế?

**Câu 17.** Một đội tạo `GenericAPIManager` nhận `url, method, payload, navigator, snackbar` và được mọi màn hình gọi. Những dấu hiệu trách nhiệm bị trộn lẫn là gì?

**Câu 18.** Sau khi chuyển từ online-only sang offline-first, tại sao giữ nguyên `NotesRepository` abstraction giúp giảm thay đổi ở UI? Cần thay hợp đồng khi nào?

**Câu 19.** HTTP `202 Accepted` cho request tạo ghi chú có thể dẫn đến UI state nào? Vì sao không nhất thiết là “Đã tạo”?

**Câu 20.** Một app dùng URLSession/OkHttp chung và có thể cancel GET tốt. Liệu đây đã đủ để bảo đảm upload dài vẫn hoàn tất sau process death chưa?

### Đáp án gợi ý

1. UI đang sở hữu transport và mapping; `LaunchedEffect` chỉ là API quản lý side effect theo composition, không phải data-layer boundary. Đưa request vào repository/API client, để ViewModel điều phối.
2. API client mô tả HTTP/DTO; remote source có thể bọc kỹ thuật lấy dữ liệu; repository trả domain data/có thể kết hợp local; use case ghép luật nghiệp vụ. Có thể gộp source và API adapter nếu đơn giản, không rò SDK vào domain/UI.
3. Vì ViewModel phải hiểu `Response`, HTTP status và DTO; abstraction không che transport, khó fake và thay backend. Repository nên trả domain/typed error.
4. DTO/mapper/adapter đổi. Domain `Note.title` và UI model có thể giữ nguyên nếu nghĩa không đổi.
5. Không. Theo contract `null` có thể là response malformed, `[]` là danh sách thực sự rỗng; không được nuốt lỗi thành Empty.
6. Nó làm xuất hiện timestamp giả, sai thứ tự ghi chú và có thể ảnh hưởng conflict/sync decision. Phải báo lỗi hoặc dùng fallback có chính sách được chứng minh.
7. Nhiều refresh song song dễ gây race/refresh storm; auth service/coordinator serialize, adapter retry có giới hạn, presentation quyết định mở login.
8. GET thường không ghi dữ liệu và có thể thử lại theo policy. POST có thể đã commit mà response mất, cần cùng operation ID/idempotency và reconciliation.
9. Hủy request cũ và/hoặc gắn request generation/query ID trong state holder; repository phát dữ liệu theo đúng query, không trộn state.
10. Propagate cancellation, bỏ kết quả không còn thuộc owner; đây không phải lỗi mạng cần người dùng khắc phục.
11. HTTP cache là representation từ server trong một thời điểm, không chứa pending local edits và quy tắc merge. Repository/DB local giữ source of truth cho màn hình offline.
12. Phân biệt per-window UI state, session/account owner và data partition; API client/auth injection không đưa token U1 sang request U2. Backend xác minh quyền.
13. Không tự giả định. Cursor thuộc query identity; reset khi đổi filter/sort/account và bỏ response đến muộn của generation cũ.
14. `UNKNOWN` hợp lý nếu UI có fallback an toàn, state mới không ảnh hưởng quyền/nghiệp vụ quan trọng; nếu value phải được hiểu chính xác, báo contract error.
15. Không. Fake chỉ kiểm tra presentation/use case. Thêm integration test HTTP bằng MockWebServer hoặc URLProtocol stub; kiểm tra auth/TLS trong môi trường phù hợp.
16. Làm mất xác thực máy chủ và có thể lộ credential. Kiểm tra certificate chain, hostname, thời gian thiết bị, proxy/captive portal, ATS/Network Security Config.
17. Nó biết transport, navigation và UI feedback cùng lúc; trách nhiệm không tách, khó test/scale và sửa policy. Chuyển UI behavior ra state holder/coordinator.
18. UI vẫn nhận domain state; thay implementation bằng local + remote. Khi cần stream/cache freshness, có thể mở rộng interface thành observe/refresh thay vì cho UI đọc Room/HTTP.
19. Có thể là `Accepted/Processing` chờ backend commit; phải tra cứu operation/resource status theo contract, không tự suy ra đã tạo.
20. Không. Request gắn UI/task có thể bị OS đình chỉ/kill; upload/đồng bộ bền vững cần persistence và background API phù hợp với OS, không hứa chạy đúng thời điểm.

## 26. Tài liệu tham khảo và kết luận

### Android, Kotlin và networking

- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture)
- [Android Developers — Data layer](https://developer.android.com/topic/architecture/data-layer)
- [Android Developers — Domain layer](https://developer.android.com/topic/architecture/domain-layer)
- [Android Developers — UI layer](https://developer.android.com/topic/architecture/ui-layer)
- [Android Developers — ViewModel](https://developer.android.com/topic/libraries/architecture/viewmodel)
- [Android Developers — Lifecycle-aware coroutines](https://developer.android.com/topic/libraries/architecture/coroutines)
- [Android Developers — Offline-first data layer](https://developer.android.com/topic/architecture/data-layer/offline-first)
- [Android Developers — Room](https://developer.android.com/training/data-storage/room)
- [Android Developers — Paging 3](https://developer.android.com/topic/libraries/architecture/paging/v3-overview)
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager)
- [Android Developers — Network security configuration](https://developer.android.com/privacy-and-security/security-config)
- [Kotlin — Cancellation and timeouts](https://kotlinlang.org/docs/cancellation-and-timeouts.html)
- [Square — Retrofit](https://square.github.io/retrofit/)
- [Square — OkHttp](https://square.github.io/okhttp/)

### iOS và Swift

- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession)
- [Apple Developer — Loading data from a URL](https://developer.apple.com/documentation/foundation/url_loading_system)
- [Apple Developer — URLComponents](https://developer.apple.com/documentation/foundation/urlcomponents)
- [Apple Developer — Swift concurrency](https://developer.apple.com/documentation/swift/concurrency)
- [Apple Developer — Task](https://developer.apple.com/documentation/swift/task)
- [Apple Developer — SwiftUI State and data flow](https://developer.apple.com/documentation/swiftui/state-and-data-flow)
- [Apple Developer — App Transport Security](https://developer.apple.com/documentation/bundleresources/information-property-list/nsapptransportsecurity)
- [Apple Developer — BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks)
- [Apple Developer — URLSessionTask.cancel()](https://developer.apple.com/documentation/foundation/urlsessiontask/cancel%28%29)
- [Apple Developer — Keychain Services](https://developer.apple.com/documentation/security/keychain_services)

### HTTP và API contracts

- [IETF RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110)
- [IETF RFC 9111 — HTTP Caching](https://www.rfc-editor.org/rfc/rfc9111)
- [IETF RFC 9457 — Problem Details for HTTP APIs](https://www.rfc-editor.org/rfc/rfc9457)
- [IETF — Idempotency-Key Header Field (draft; check current status)](https://datatracker.ietf.org/doc/draft-ietf-httpapi-idempotency-key-header/)

### Lưu ý triển khai

Các class, package và URL `api.example.org` trong bài là **mẫu học tập**. Kotlin/Swift snippets có thể lược bỏ import, Gradle/SPM dependency, composition root thật, persistence migration, authentication, error localization, test runner và cấu hình SDK; không nên sao chép nguyên thành một ứng dụng production mà không kiểm thử. API Retrofit, OkHttp, Swift concurrency, URLSession và hệ điều hành có thể thay đổi theo phiên bản, nên đối chiếu tài liệu của công cụ/deployment target đang sử dụng. Bài này chỉ hoàn thành nội dung kiến thức STEP 4, không thay thế Content QA STEP 6 hoặc security audit.

**Kết luận:** một **API client tốt không phải lớp có nhiều phương thức gọi HTTP nhất**, mà là một adapter có ranh giới rõ. **Giao diện** chỉ render state và phát hành động; **state holder/use case** điều phối trải nghiệm và nghiệp vụ; **repository** che nguồn local/remote, giữ dữ liệu nhất quán và định nghĩa hợp đồng domain; **API client/transport** xử lý URL, headers, serialization, HTTP status, TLS và cancellation theo protocol. Khi DTO được ánh xạ có kiểm soát, dependency được inject đúng chiều, lỗi được phân loại và các lớp có fake/stub tests, đội Android/iOS có thể thay backend, bổ sung cache ngoại tuyến, retry và background sync mà không biến mỗi màn hình thành một HTTP client riêng. Đó là nền tảng để ứng dụng di động dễ kiểm thử, bảo mật và bảo trì khi sản phẩm phát triển.
