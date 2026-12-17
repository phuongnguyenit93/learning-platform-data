# Dependency injection và quản lý vòng đời đối tượng

Trong ứng dụng Android/iOS, một đối tượng có thể cần sống trong **một lần gọi hàm**, **một màn hình**, **một phiên đăng nhập** hoặc **toàn bộ thời gian tiến trình đang chạy**. Nếu không xác định ranh giới rõ ràng, ứng dụng dễ gặp lỗi rò rỉ bộ nhớ, giữ dữ liệu của tài khoản cũ, khởi tạo lặp kết nối và mất bản nháp khi hệ điều hành kết thúc tiến trình.

**Dependency injection (DI, tiêm phụ thuộc)** là cách cung cấp những đối tượng mà một thành phần cần từ bên ngoài, thay vì để nó tự tạo toàn bộ phụ thuộc. **Quản lý vòng đời đối tượng** trả lời ai sở hữu đối tượng, khi nào tạo, chia sẻ, ngừng sử dụng và giải phóng. Kết hợp hai kỹ thuật giúp mã dễ thay thế để kiểm thử, sử dụng đúng SDK gốc, xử lý quyền, lưu trữ ngoại tuyến và tác vụ nền trên Android/iOS.

Bài thuộc chương **Kiến trúc ứng dụng**, với phạm vi phát triển ứng dụng di động native và đa nền tảng. Mục tiêu là hiểu cách thiết kế dependency graph phù hợp với **vòng đời thực tế của hệ điều hành**, không chỉ cài đặt một thư viện DI.

## 1. Vấn đề: vì sao tự tạo phụ thuộc ở mọi nơi gây lỗi?

Một màn hình soạn ghi chú cần repository để lưu bản nháp và API để đồng bộ. Xét đoạn mã Kotlin **chỉ minh họa cách thiết kế khó kiểm thử**:

~~~kotlin
class EditorViewModel : ViewModel() {
    private val api = ApiClient.create()
    private val repository = DraftRepository(api)

    fun save(text: String) {
        // Yêu cầu lưu bản nháp
    }
}
~~~

ViewModel giờ tự quyết định cách tạo client, endpoint và cấu hình mạng. Test muốn kiểm tra lưu bản nháp không thể dễ dàng thay repository bằng fake. Mỗi lần tạo ViewModel có nguy cơ tạo tài nguyên đắt tiền; khi đổi tài khoản, client có thể giữ thông tin xác thực cũ. Màn hình cũng không nên tự quản lý database toàn ứng dụng.

Khi dùng **constructor injection**, phụ thuộc trở nên tường minh:

~~~kotlin
class EditorViewModel(
    private val drafts: DraftRepository
) : ViewModel() {
    fun save(id: String, text: String) {
        // Sử dụng hợp đồng DraftRepository
    }
}
~~~

Nơi khác tạo repository và truyền vào. Khi chạy thật, đó có thể là repository dùng Room/SQLite; trong unit test, đó là fake ghi dữ liệu vào bộ nhớ.

**DI không đòi hỏi framework.** Constructor injection, factory và composition root có thể đủ cho ứng dụng nhỏ. Hilt/Dagger giúp cấp phát graph lớn trên Android; trên iOS, initializer/factory và cơ chế của SwiftUI/UIKit thường đã đáp ứng nhiều nhu cầu.

## 2. Các khái niệm cốt lõi

| Thuật ngữ | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Dependency** | Thành phần A cần B để hoạt động. | EditorViewModel cần DraftRepository. |
| **Contract** | Giao diện mô tả hành vi, tách khỏi cách hiện thực. | DraftRepository.saveDraft(id, text). |
| **Injection** | Cấp một dependency đã tạo cho nơi sử dụng. | EditorViewModel(repository). |
| **Composition root** | Nơi tạo và nối các dependency. | Application/Hilt graph hoặc app/scene factory. |
| **Provider/factory** | Cấp hoặc tạo đối tượng; có thể nhận tham số lúc chạy. | factory tạo EditorViewModel từ draftId. |
| **Dependency graph** | Các mối quan hệ A cần B, B cần C. | ViewModel → use case → repository → database. |
| **Scope** | Ranh giới chia sẻ và tồn tại của instance. | Process, session, Activity, scene, ViewModel, job. |
| **Owner** | Thành phần chịu trách nhiệm vòng đời và dọn dẹp. | Screen đóng subscription; session container dọn khi logout. |

~~~mermaid
flowchart TD
    ROOT["Composition root"] --> VM["EditorViewModel"]
    VM --> USE["SaveDraftUseCase"]
    USE --> REPO["DraftRepository (contract)"]
    ROOT --> IMPL["LocalDraftRepository"]
    IMPL -.->|implements| REPO
    IMPL --> DB["Room / SwiftData / SQLite"]
    USE --> WORK["SyncScheduler (contract)"]
    ROOT --> WORK_IMPL["OS-specific Scheduler"]
    WORK_IMPL -.->|implements| WORK
~~~

Trong ví dụ, tầng giao diện và nghiệp vụ phụ thuộc vào **contract**. Composition root quyết định cấp implementation sử dụng SDK Android/iOS.

### Ba cách cấp dependency

- **Constructor injection:** dependency bắt buộc được truyền khi khởi tạo; ưu tiên cho lớp nghiệp vụ và ViewModel vì dễ đọc, kiểm thử và bảo đảm trạng thái khởi tạo hợp lệ.
- **Method injection:** dependency hoặc tham số ngắn hạn được cấp khi gọi một thao tác, ví dụ định danh phiên yêu cầu hoặc cancellation policy.
- **Field/property injection:** framework cấp dependency cho thành phần do hệ điều hành tự tạo, ví dụ Activity/Service Android. Phải chú ý thời điểm dependency được cấp trước khi sử dụng.

**Assisted factory** hữu ích khi graph biết repository, nhưng chỉ lúc runtime mới biết draftId cần tạo ViewModel. **Service locator** (để mọi class tự gọi kho dịch vụ toàn cục) dễ làm phụ thuộc bị ẩn; nếu có container, hãy tập trung việc resolve ở composition root.

## 3. DI không tự quyết định lifetime

DI trả lời **“Ai tạo và cấp đối tượng?”**. Quản lý vòng đời trả lời **“Nó sống bao lâu, chia sẻ cho ai và ai hủy?”**.

Một database được dùng chung có thể có vòng đời theo process. Một ViewModel gắn với màn hình. Một token provider có state theo phiên đăng nhập. Một yêu cầu upload cần sống qua nhiều lần process khởi chạy, nhưng *object đang chạy upload* có thể được tạo lại khi hệ điều hành cấp thời gian chạy.

**Singleton không có nghĩa sống vĩnh viễn.** Hilt @Singleton trên Android là một instance trong SingletonComponent của app process hiện tại. Khi Android/iOS kết thúc process, đối tượng trong RAM mất; dữ liệu muốn khôi phục phải được ghi vào storage bền vững. Tương tự, ViewModel có thể sống qua một số thay đổi cấu hình trên Android nhưng không sống qua process death.

~~~text
Ứng dụng đã cài trên thiết bị
  ├─ App process P1
  │  └─ App graph: database, network client, logger
  │     └─ Login-session graph
  │        ├─ Auth state / user-specific cache
  │        └─ Activity/scene/feature
  │           └─ EditorViewModel
  ├─ Tệp/database + yêu cầu background work đã lưu
  └─ App process P2 sau khi P1 bị kết thúc
     └─ Graph mới đọc dữ liệu và job từ lưu trữ bền vững
~~~

Đây là sơ đồ **scope logic**, không mặc định mọi DI framework có sẵn scope phiên đăng nhập.

### Nguyên tắc sở hữu

Một object sống lâu **không nên giữ mạnh** object sống ngắn hơn nếu không có cơ chế giới hạn vòng đời. Ví dụ, một singleton giữ Activity hoặc UIViewController khiến màn hình bị giữ lại sau khi đóng. Process-level repository có thể giữ application context nếu thật sự cần, nhưng không nên giữ Activity context.

Owner phải dọn tài nguyên có lifecycle riêng: camera session, location listener, receiver, network subscription, WebSocket, coroutine/Swift Task, file handle và transaction. Garbage collector trên Android hoặc ARC trên iOS giải phóng bộ nhớ; chúng **không thay thế** việc unregister listener, cancel công việc và đóng tài nguyên đúng lúc.

## 4. Thiết kế scope theo chủ sở hữu

| Scope logic | Tạo khi | Hủy/đổi khi | Phù hợp | Không nên giữ |
| --- | --- | --- | --- | --- |
| **Process/application** | Root graph trong process bắt đầu | Process kết thúc | Database, network client, logger, cấu hình không theo người dùng | Activity, UIViewController, UI state |
| **Phiên đăng nhập/account** | User đăng nhập/chọn tài khoản | Logout, đổi user, thu hồi session | Token provider, user cache, account-scoped use case | Dữ liệu user khác hoặc token đã hết hạn |
| **Activity/scene** | Màn hình/cửa sổ được tạo | Activity/scene kết thúc | Coordinator, navigation state, khả năng truy cập UI | API client mới không cần thiết cho mỗi lần vào màn |
| **ViewModel/feature** | Vào một feature hoặc nav destination | ViewModel được clear/flow đóng | State chỉnh sửa, filter, subscription UI | Object ở process scope giữ ngược ViewModel |
| **Request/operation** | Có một yêu cầu cụ thể | Thành công, lỗi hoặc hủy | Transaction, upload attempt, request trace | Mutable state của request khác |
| **Persistent job** | Yêu cầu công việc được ghi vào scheduler | Hoàn tất/hủy theo OS | Job ID, ràng buộc mạng, retry policy | Instance màn hình, coroutine trong RAM |

Các scope dài hơn không đồng nghĩa “tốt hơn”. Shared instance có mutable state phải an toàn khi truy cập đồng thời và không được trộn account/feature.

### Quan hệ lifetime cần kiểm tra

| Quan hệ | Đánh giá | Giải thích |
| --- | --- | --- |
| ViewModel → process-scoped repository | Hợp lý | Dependency sống đủ lâu để ViewModel dùng. |
| Process singleton → Activity/UIViewController | Nguy hiểm | Giữ UI đã bị hủy, rò rỉ và cập nhật sai màn hình. |
| Login session → user cache | Hợp lý nếu dọn khi logout | Cache phải gắn account và hết hạn cùng session. |
| Worker nền → Activity instance | Sai | Lúc chạy job không chắc có Activity. |
| Background job → ID bản nháp trong DB | Phù hợp | ID có thể được lưu và đọc lại trong process khác. |
| App singleton → token cố định của user hiện tại | Nguy hiểm | Có thể dùng nhầm token sau đổi tài khoản. |

## 5. Android: Hilt, ViewModel và vòng đời đối tượng

Android tạo Activity, Fragment và Service theo cơ chế hệ điều hành. Hilt liên kết DI graph với các component này. Dự án đơn giản cũng có thể dùng AppContainer tự viết và ViewModel factory.

### 5.1. Các component và scope Hilt thông dụng

| Hilt component | Scope | Vòng đời |
| --- | --- | --- |
| **SingletonComponent** | @Singleton | Gắn với application/process graph; không tồn tại qua process death. |
| **ActivityRetainedComponent** | @ActivityRetainedScoped | Giữ qua thay đổi cấu hình Activity, dừng khi Activity thực sự kết thúc. |
| **ViewModelComponent** | @ViewModelScoped | Theo một ViewModel/owner được framework quản lý. |
| **ActivityComponent** | @ActivityScoped | Theo một instance Activity; tạo lại khi Activity được tái tạo. |
| **FragmentComponent** | @FragmentScoped | Theo một instance Fragment. |
| **ServiceComponent** | @ServiceScoped | Theo một instance Service; không mặc nhiên là persistent work. |

**Activity scope không đồng nhất với Activity-retained scope.** Xoay màn hình có thể tạo Activity mới mà ViewModel vẫn được giữ; còn process death xóa toàn bộ instance trong RAM. Với Jetpack Compose và Navigation, owner có thể là một NavBackStackEntry, nên hai entry khác nhau có thể có hai ViewModel cùng class.

### 5.2. Ví dụ Hilt: inject repository vào ViewModel

Ví dụ giả sử dự án đã cấu hình Hilt, Room, coroutine; có DraftDao, DraftEntity, provider cho RoomDatabase và imports tương ứng. Các phần đó được lược bớt để tập trung vào dependency graph.

~~~kotlin
interface DraftRepository {
    suspend fun saveDraft(id: String, text: String)
}

@Singleton
class RoomDraftRepository @Inject constructor(
    private val dao: DraftDao
) : DraftRepository {
    override suspend fun saveDraft(id: String, text: String) {
        dao.upsert(DraftEntity(id = id, text = text))
    }
}

@Module
@InstallIn(SingletonComponent::class)
abstract class RepositoryModule {
    @Binds
    abstract fun bindDraftRepository(
        impl: RoomDraftRepository
    ): DraftRepository
}

@HiltViewModel
class EditorViewModel @Inject constructor(
    private val drafts: DraftRepository,
    private val state: SavedStateHandle
) : ViewModel() {

    private val draftId: String =
        checkNotNull(state["draftId"])

    fun save(text: String) {
        viewModelScope.launch {
            drafts.saveDraft(draftId, text)
        }
    }
}
~~~

Ứng dụng cần đánh dấu Application bằng **@HiltAndroidApp**, entry point như Activity bằng **@AndroidEntryPoint**, và sử dụng integration Hilt/AndroidX để cấp ViewModel đúng **ViewModelStoreOwner**. Tham số draftId phải được cung cấp đúng vào SavedStateHandle, ví dụ từ navigation arguments.

**Kết quả:** ViewModel nhận interface; Hilt cung cấp RoomDraftRepository theo binding; repository dùng DAO được inject riêng. ViewModel không giữ Context/Activity và không tự tạo database. @Singleton ở repository có nghĩa chia sẻ trong process, không làm dữ liệu RAM tự lưu bền vững.

Với manual DI, root có thể tạo database/client một lần rồi cung cấp repository và factory:

~~~kotlin
class AppContainer(
    private val db: AppDatabase
) {
    val drafts: DraftRepository by lazy {
        RoomDraftRepository(db.draftDao())
    }

    fun createEditor(handle: SavedStateHandle): EditorViewModel {
        return EditorViewModel(drafts, handle)
    }
}
~~~

Đây là **ví dụ composition root**. ViewModel thực tế vẫn cần AndroidX ViewModelProvider.Factory/integration tương ứng, không được tự gọi constructor mỗi lần UI Compose recomposition.

### 5.3. Context, quyền và camera

- **Application context** có thể cấp cho singleton khi API thật sự cần; không inject Activity vào đối tượng tồn tại lâu hơn Activity.
- Luồng xin camera/location permission thuộc tầng UI/feature có lifecycle owner thích hợp. Repository có thể gọi API yêu cầu quyền đã được kiểm tra, nhưng không nên giữ permission launcher hoặc Activity.
- Khi quay lại app, quyền có thể đã đổi trong Settings; phải kiểm tra quyền hiện hành, không cache một boolean trong singleton vô thời hạn.
- Camera session, location listener và callback phải dừng/unregister theo lifecycle owner, kể cả khi dependency được inject qua Hilt.

## 6. iOS: initializer injection, SwiftUI và scene

iOS không bắt buộc dùng một DI container lớn. **Initializer injection + factory** tại App/Scene root thường đủ để tạo graph dễ hiểu. SwiftUI cung cấp StateObject, ObservedObject và Environment; UIKit có thể dùng coordinator/factory.

### 6.1. Swift: inject protocol và phân tách actor

Ví dụ lưu ghi chú vào bộ nhớ để minh họa DI và concurrency. **MemoryDraftStore mất dữ liệu khi process chết**; ứng dụng có offline data cần một repository bền vững bằng SwiftData/Core Data/SQLite/file.

~~~swift
import SwiftUI

struct Draft: Sendable {
    let id: UUID
    let text: String
}

protocol DraftStore: Sendable {
    func save(_ draft: Draft) async throws
}

actor MemoryDraftStore: DraftStore {
    private var saved: [UUID: Draft] = [:]

    func save(_ draft: Draft) async throws {
        saved[draft.id] = draft
    }
}

@MainActor
final class EditorViewModel: ObservableObject {
    @Published var text = ""
    @Published private(set) var errorText: String?

    private let id = UUID()
    private let store: any DraftStore

    init(store: any DraftStore) {
        self.store = store
    }

    func save() async {
        do {
            try await store.save(Draft(id: id, text: text))
            errorText = nil
        } catch {
            errorText = error.localizedDescription
        }
    }
}
~~~

ViewModel nhận protocol; unit test có thể thay store bằng fake. **@MainActor** giữ các cập nhật state giao diện ở main actor. **actor MemoryDraftStore** tuần tự hóa truy cập state chung. Nếu thay store bằng database thật, vẫn phải tuân theo quy tắc concurrency của framework lưu trữ.

### 6.2. Tạo ViewModel đúng owner trong SwiftUI

~~~swift
struct AppGraph {
    let drafts: any DraftStore = MemoryDraftStore()
}

struct EditorRoot: View {
    @StateObject private var viewModel: EditorViewModel

    init(store: any DraftStore) {
        _viewModel = StateObject(
            wrappedValue: EditorViewModel(store: store)
        )
    }

    var body: some View {
        EditorScreen(viewModel: viewModel)
    }
}

struct EditorScreen: View {
    @ObservedObject var viewModel: EditorViewModel

    var body: some View {
        VStack {
            TextField("Bản nháp", text: $viewModel.text)
            Button("Lưu") {
                Task { await viewModel.save() }
            }
        }
    }
}

@main
struct ExampleApp: App {
    private let graph = AppGraph()

    var body: some Scene {
        WindowGroup {
            EditorRoot(store: graph.drafts)
        }
    }
}
~~~

Ở ví dụ này, **AppGraph** tạo store dùng chung theo app instance, **EditorRoot** sở hữu ViewModel theo identity của root view, còn **EditorScreen** chỉ quan sát qua **@ObservedObject**. Một ứng dụng có nhiều scene có thể chia sẻ store an toàn concurrency nhưng cần giữ state chỉnh sửa riêng cho từng scene. Không dùng một EditorViewModel toàn app nếu hai cửa sổ phải sửa hai bản nháp độc lập.

Các dự án dùng hệ **Observation (@Observable, iOS 17+)** có cách khai báo state khác ObservableObject/StateObject; nguyên tắc **một owner rõ ràng** vẫn không đổi. **@Environment/@EnvironmentObject** phù hợp để cấp giá trị dùng chung trong cây view, nhưng phải bảo đảm root cấp đúng object và test có thể thay thế.

### 6.3. UIKit và nhiều cửa sổ

Nếu dùng UIKit, AppDelegate/SceneDelegate hoặc scene coordinator có thể tạo repository/service ở app graph và tạo ViewModel/controller ở scene hoặc màn hình. **UISceneSession không đồng nghĩa với phiên đăng nhập.** Hai scene có thể cùng đăng nhập một account hoặc sử dụng hai luồng UI khác nhau; logout phải được xử lý nhất quán theo yêu cầu sản phẩm.

Không giữ UIViewController trong process singleton, không giữ một navigation coordinator cho mọi scene khi mục tiêu là điều hướng độc lập.

## 7. Task bất đồng bộ không tự thành persistent work

Một coroutine hay Swift Task nằm trong process chỉ tồn tại theo quy tắc runtime và owner. Khi UI đóng, task có thể cần hủy; khi OS kết thúc process, object/coroutine trong RAM biến mất.

| Công việc | Owner | Điều cần hiểu |
| --- | --- | --- |
| Tìm kiếm theo ô nhập | Screen/ViewModel | Hủy request cũ, chấp nhận tính lại. |
| Quan sát dữ liệu để hiển thị | Screen/ViewModel | Hủy subscription khi owner kết thúc. |
| Ghi bản nháp quan trọng | Repository + durable storage | Phải lưu/commit thành công trước khi báo đã lưu. |
| Đồng bộ khi có mạng | Scheduler bền vững + worker/handler | Job descriptor có thể được lưu; executor có thể tạo lại trong process khác. |
| Background upload trên iOS | Background URLSession khi phù hợp | Tuân theo điều phối và quy định OS, đặc biệt khác biệt force-quit. |

### Android: viewModelScope và WorkManager

**viewModelScope** dành cho công việc gắn với ViewModel; bị cancel khi ViewModel clear, không được bảo đảm khôi phục sau process death. **WorkManager** phù hợp công việc có thể hoãn và retry, lưu yêu cầu công việc và tích hợp scheduling của hệ thống. Worker được tái tạo theo lần thực thi nên dependency phải lấy được từ app graph; không inject Activity hay ViewModel của màn hình đã đóng.

Hilt hỗ trợ Worker thông qua cơ chế tích hợp tương ứng, bao gồm @HiltWorker và assisted injection; không được giả định Worker có thể lấy mọi Activity-scoped binding. Đặt trong job **ID bản nháp, ràng buộc mạng và policy retry**, không đặt reference của UI.

### iOS: Task và BackgroundTasks

Một **Task** chạy sau khi người dùng bấm nút không tự trở thành công việc sống qua OS kill. SwiftUI **.task(id:)** được gắn với view lifecycle/identity, và có thể bị cancel theo owner. Với công việc nền, đánh giá **BGTaskScheduler** hoặc **background URLSession** tùy yêu cầu; hệ điều hành quyết định cơ hội chạy, không bảo đảm lịch chính xác. DI giúp handler nhận dependency được tạo lại đúng process, nhưng không thay thế scheduler.

### Ví dụ nghiệp vụ bền vững

Phiếu khảo sát **F-204** được nhập khi offline:

1. UI gửi lệnh lưu phiếu **F-204** vào database cục bộ và xác nhận khi ghi xong.
2. Use case lưu trạng thái **PENDING** và xếp lịch job đồng bộ mang ID **F-204**.
3. Người dùng đóng app; hệ điều hành có thể kết thúc process.
4. Khi job được chạy, worker/handler tạo dependency từ graph hiện hành, đọc **F-204** từ storage, kiểm tra xác thực/quyền và thử gửi.
5. Khi thành công, repository cập nhật trạng thái. Gửi lại phải dùng **idempotency key** hoặc cơ chế phía máy chủ để tránh tạo bản ghi trùng.

**Job descriptor và object đang thực thi job có lifetime khác nhau.** Đây là điểm quan trọng nhất khi kết hợp DI với tác vụ nền.

## 8. Phiên đăng nhập và an toàn dữ liệu

Process-scoped singleton chứa biến **currentUserToken** rất dễ gây dùng nhầm token sau logout hoặc chuyển account. Thiết kế nên tách **app graph** với **login-session graph**:

~~~mermaid
flowchart TD
    APP["App graph"] --> AUTH["Auth coordinator"]
    AUTH --> LOGIN_A["Session A"]
    LOGIN_A --> CACHE_A["User A cache/token provider"]
    AUTH --> LOGOUT["Logout: cancel/invalidate/clear"]
    LOGOUT --> LOGIN_B["Session B"]
    LOGIN_B --> CACHE_B["User B cache/token provider"]
~~~

Khi logout hoặc đổi tài khoản, cần xóa/invalidate state nhạy cảm, hủy hoặc cập nhật job gắn tài khoản cũ và thông báo các scene đang dùng session đó. Nếu container DI không có session scope, xây child container/factory riêng và **dispose theo logout**.

Lưu credential trong cơ chế bảo vệ phù hợp: Android Keystore kết hợp giải pháp lưu bí mật theo threat model; iOS Keychain. Không đưa token vào log, saved UI state hoặc payload job không được bảo vệ. Repository dùng chung nên nhận token provider kiểm tra account và trạng thái hiện hành khi tạo request, tránh giữ token cũ cố định trong constructor.

Quyền camera/vị trí là trạng thái do OS quản lý, có thể thay đổi; inject permission checker/capability có kiểm tra thực tế thay vì coi quyền được cấp một lần là vĩnh viễn.

## 9. Khôi phục state sau thay đổi cấu hình và process death

| State | Ví dụ | Cách xử lý |
| --- | --- | --- |
| **UI state ngắn hạn** | Tab, filter, vị trí cuộn | Android SavedStateHandle/rememberSaveable cho dữ liệu nhỏ; iOS @SceneStorage hoặc state restoration phù hợp. |
| **State nghiệp vụ** | Bản nháp, phiếu ngoại tuyến, hàng đợi gửi | Ghi vào Room/SQLite/file, SwiftData/Core Data/SQLite hoặc server; có chiến lược khôi phục. |
| **State bảo mật** | Credential, token | Credential store bảo vệ và kiểm tra hiệu lực tại server. |
| **State job** | ID công việc, trạng thái retry | Lưu job descriptor trong scheduler bền vững cùng trạng thái nghiệp vụ cần thiết. |
| **Cache tái tạo được** | Thumbnail, dữ liệu tạm | Có thể giữ RAM, chấp nhận tính/tải lại. |

Android ViewModel không phải database: nó có thể giữ state qua một số configuration change nhưng mất khi process chết. SwiftUI @StateObject cũng không bảo đảm object sống qua process death. Khi mở lại, composition root phải tạo graph mới và repository nạp trạng thái từ storage.

**Mẫu khôi phục:** lưu ID bản nháp nhỏ trong navigation/saved state; ghi nội dung vào database; ViewModel mới nhận ID rồi repository tải bản nháp; công việc nền dùng ID để truy xuất dữ liệu thay vì giữ reference đến ViewModel.

## 10. DI trong Flutter, React Native và Kotlin Multiplatform

DI là nguyên tắc thiết kế, không bị giới hạn ở SDK gốc.

| Giải pháp | Phần chia sẻ được | Điều cần lưu ý |
| --- | --- | --- |
| **Native riêng Android/iOS** | Contract/API giữa các nhóm nếu thống nhất | Mỗi OS có graph và owner riêng, cần kiểm thử cả hai. |
| **Flutter** | Dart UI/logic và service abstractions | Widget/route dispose khác process lifecycle; plugin/handler native có thể cần graph riêng. |
| **React Native** | Logic TypeScript/JavaScript và context/providers | Runtime JS, navigation owner và native process không đồng nhất; tránh giữ global mutable auth state. |
| **Kotlin Multiplatform** | Domain/use case/repository interfaces, tùy kiến trúc | Platform root cấp Android/iOS implementation; không đưa Context/UIViewController vào common domain. |

~~~text
common/domain:
    SyncDraftUseCase(DraftRepository, NetworkStateReader, SyncScheduler)

android:
    RoomDraftRepository + AndroidNetworkReader + WorkManagerScheduler
    → Android composition root

ios:
    PersistentDraftRepository + IOSNetworkReader + IOSBackgroundScheduler
    → iOS composition root
~~~

Interface common nên mô tả kết quả, lỗi, điều kiện retry/cancellation. Tránh giả định scheduler hoặc permission behavior giống nhau trên Android và iOS. Không có “singleton đa nền tảng” nào mặc nhiên tồn tại qua mọi process death.

## 11. Kiểm thử DI và vòng đời

Có thể unit test use case hoàn toàn không cần UI framework khi dependency là contract:

~~~kotlin
class FakeDraftRepository : DraftRepository {
    val saved = mutableListOf<Pair<String, String>>()

    override suspend fun saveDraft(id: String, text: String) {
        saved += id to text
    }
}

class SaveDraftUseCase(
    private val repository: DraftRepository
) {
    suspend operator fun invoke(id: String, text: String) {
        require(id.isNotBlank())
        repository.saveDraft(id, text)
    }
}

@Test
fun saveDraftUsesRepository() = runTest {
    val fake = FakeDraftRepository()
    SaveDraftUseCase(fake)("F-204", "Bản nháp")
    assertEquals(listOf("F-204" to "Bản nháp"), fake.saved)
}
~~~

Ví dụ giả định test project có kotlinx-coroutines-test và thư viện assertion/test thích hợp. Đây là test có ý nghĩa vì kiểm tra input thực sự được truyền tới repository mà không khởi tạo DB/SDK. Nếu test ViewModel dùng **viewModelScope**, cần thiết lập Main test dispatcher và chạy scheduler trước khi assert.

### Ma trận kiểm thử vòng đời

| Tình huống | Kết quả mong đợi | Lỗi điển hình |
| --- | --- | --- |
| Xoay màn hình Android | ViewModel giữ đúng theo owner; Activity scoped object tạo lại hợp lý | Nhầm ActivityScoped với ActivityRetainedScoped. |
| Process death rồi mở lại | Graph mới, bản nháp nạp từ đĩa | Chỉ giữ dữ liệu ở singleton/ViewModel RAM. |
| Android Back đóng feature | ViewModel/subscription UI được hủy | Listener giữ Activity trong singleton. |
| iOS mở hai scene | UI state độc lập, store shared concurrency-safe | Một ViewModel chỉnh sửa toàn app cho cả hai scene. |
| Logout A rồi login B | Không còn token/cache/job trái phép của A | Process singleton giữ thông tin user A. |
| Mất mạng rồi kết nối lại | Worker đọc ID, retry và không gửi trùng | Job giữ Activity hoặc không idempotent. |
| Thu hồi permission | Kiểm tra lại quyền bằng OS API | Cache boolean được cấp quyền vĩnh viễn. |

Các tình huống WorkManager/BackgroundTasks và quyền truy cập cần kiểm tra trên thiết bị/OS thực. **Force-stop/force-quit không tương đương process bị OS thu hồi**; phải ghi cách tái hiện khi báo lỗi.

## 12. Anti-pattern và giải pháp

| Dấu hiệu | Nguyên nhân có thể | Cách sửa |
| --- | --- | --- |
| Mỗi lần mở màn hình tạo một database/client | UI tự tạo dependency | Chia sẻ tài nguyên process-scoped qua composition root. |
| Activity cũ không được giải phóng | Singleton giữ Activity hoặc listener | Bỏ tham chiếu, unsubscribe/cancel theo owner. |
| Logout vẫn thấy cache người cũ | Auth state giữ trong process singleton | Tạo/đóng account-session scope riêng. |
| Bản nháp biến mất sau process death | Tin ViewModel/singleton là storage | Lưu bền vững và đọc lại từ repository. |
| Worker nền lỗi vì không có UI | Worker inject ViewModel/Activity | Chỉ inject app-appropriate dependency và job ID. |
| Test phải chạy full app cho logic đơn giản | Domain tự tạo concrete implementation/service locator | Constructor injection và fake contract. |
| Cùng repository shared gây race | Mutable state không an toàn concurrent | Actor, mutex, transaction hoặc serialized execution phù hợp. |
| Dependency graph A → B → A | Ranh giới trách nhiệm không rõ | Tách contract nhỏ và orchestration khỏi infrastructure. |
| Khởi động chậm do tạo mọi object cùng lúc | Root graph eager tạo tài nguyên đắt | Lazy initialization có kiểm soát, đo thực tế. |

**Làm tất cả thành singleton không giải quyết vòng đời.** Cách này có thể che lỗi ownership và khiến trạng thái từ phiên cũ được tái sử dụng sai.

## 13. Quy trình thiết kế từ yêu cầu nghiệp vụ

1. Vẽ đường đi của dữ liệu: UI → use case → repository → database/network/SDK/scheduler.
2. Định nghĩa contract và lỗi có thể xảy ra, bao gồm offline, permission denied, logout và cancellation.
3. Ghi owner cho mỗi dependency: process, account session, scene/Activity, ViewModel hoặc job.
4. Chọn composition root và factory; chỉ resolve dependency ở ranh giới lắp ráp.
5. Quy định ai đóng tài nguyên và sự kiện hủy cụ thể.
6. Tách state trong RAM khỏi dữ liệu phải sống qua process death.
7. Thêm fake để kiểm thử use case và integration test cho DB, SDK, scheduler.
8. Quan sát leak, tạo/hủy instance và hành vi khi OS thu hồi process, nhưng không log PII hay credential.

Bảng kiểm thiết kế có thể dùng trong review:

| Dependency | Ai cấp? | Owner | Dọn khi nào? | Có sống qua process death? |
| --- | --- | --- | --- | --- |
| Database | App root graph | Process | Theo lifecycle của graph/database | **Object không; dữ liệu đã commit có** |
| EditorViewModel | AndroidX/SwiftUI owner | Màn hình/scene | ViewModel clear/root kết thúc | Không |
| Auth state | Auth coordinator | Session tài khoản | Logout, đổi tài khoản | Tùy chính sách khôi phục credential |
| CameraController | Feature factory | Quy trình camera | Ngừng chụp/đóng màn hình | Không |
| Sync job descriptor | Scheduler được OS hỗ trợ | Công việc bền vững | Hoàn tất/hủy | Có thể, theo chính sách scheduler |
| Upload executor | Worker/handler factory | Một lần chạy job | Kết thúc/cancel/timeout | Không |

## 14. Bài tập thực hành

**Bài A – Chọn scope.** Ứng dụng giao hàng quét mã QR, lưu đơn ngoại tuyến và đồng bộ khi có mạng. Hãy chọn scope/owner cho HTTP client, database, camera controller, OrderViewModel, token provider và job upload **O-501**. Dữ liệu nào cần tồn tại sau process death?

**Bài B – Phát hiện memory leak.** Một singleton Android giữ **currentActivity** và danh sách listener; Activity mới đăng ký callback đóng trên biến **this**, nhưng không unregister trong onDestroy. Sau khi xoay màn hình nhiều lần, điều gì có thể xảy ra và sửa bằng DI/owner nào?

**Bài C – Phiên và nhiều scene.** Trên iPad hai cửa sổ và Android đa cửa sổ, singleton repository có biến **activeAccountId**. Cửa sổ A sử dụng user A, cửa sổ B đổi sang user B. Phân tích rủi ro và thiết kế account-scoped hoặc request-scoped dependency.

**Bài D – Unit test.** Viết fake DraftRepository báo lỗi khi lưu; test SaveDraftUseCase xử lý lỗi theo yêu cầu. Giải thích test này khác integration test với Room/SwiftData ở điểm nào.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** HTTP client/database thường process-scoped nếu thread-safe; camera theo flow/màn hình; ViewModel theo UI owner; token provider theo session; job chỉ mang ID **O-501** và dữ liệu lưu bền vững. Mọi object RAM có thể tạo lại sau process death.
- **B:** Singleton giữ tham chiếu đến Activity cũ, ngăn giải phóng view tree và có thể gọi callback sai màn hình. Đưa listener vào owner theo Activity, unregister đúng lúc; tránh singleton giữ Activity; dùng application context khi phù hợp.
- **C:** Một biến account toàn process có thể bị cửa sổ B ghi đè khiến A đọc/ghi theo B. Dùng container/cache riêng theo account hoặc truyền account ID bất biến theo request; kiểm tra xác thực tại API và dọn state khi logout.
- **D:** Inject fake gây lỗi mà không cần OS; kiểm tra logic trả lỗi/trạng thái domain. Integration test vẫn cần DB thật, threading, migration và điều kiện nền/permission trên thiết bị.

</details>

## 15. Tóm tắt kiến thức

- **DI cấp dependency; scope/owner quyết định khi nào dependency tồn tại và bị giải phóng.**
- **Composition root + constructor injection** giúp graph tường minh, dễ thay thế và kiểm thử.
- **Android Hilt scopes**, AndroidX ViewModel owners, **SwiftUI StateObject/scene** không có vòng đời giống nhau; phải thiết kế theo đặc điểm từng nền tảng.
- **Singleton, ViewModel, coroutine và Swift Task đều là đối tượng trong runtime**; chúng không tự sống qua process death.
- **Đừng để singleton giữ UI và dữ liệu nhạy cảm của một phiên cũ.** Tách session scope, làm sạch khi logout.
- **Persistent work cần scheduler và lưu trữ bền vững**, với job ID, retry/idempotency và dependency có thể tạo lại.
- Thiết kế đúng phải vượt qua thử nghiệm đóng màn hình, process death, mất mạng, nhiều scene, đổi người dùng và thay đổi quyền.

## Tài liệu tham khảo chính thức

- Android Developers — [Dependency injection in Android](https://developer.android.com/training/dependency-injection).
- Android Developers — [Manual dependency injection](https://developer.android.com/training/dependency-injection/manual).
- Android Developers — [Hilt on Android](https://developer.android.com/training/dependency-injection/hilt-android).
- Android Developers — [ViewModel overview](https://developer.android.com/topic/libraries/architecture/viewmodel).
- Android Developers — [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
- Android Developers — [Persistent background work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Apple Developer — [StateObject](https://developer.apple.com/documentation/swiftui/stateobject).
- Apple Developer — [ObservedObject](https://developer.apple.com/documentation/swiftui/observedobject).
- Apple Developer — [Observation](https://developer.apple.com/documentation/observation).
- Apple Developer — [Background Tasks](https://developer.apple.com/documentation/backgroundtasks).
