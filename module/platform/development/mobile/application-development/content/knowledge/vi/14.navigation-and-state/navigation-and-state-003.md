# Quản lý tham số điều hướng bằng định danh thay vì đối tượng khó khôi phục

> **Chương:** Điều hướng và trạng thái  
> **Phạm vi:** Thiết kế đường đi giữa các màn hình Android/iOS và quản lý trạng thái có thể khôi phục. Bài học sử dụng Kotlin/Jetpack Navigation, Fragment, SwiftUI và UIKit; liên hệ đến vòng đời ứng dụng, SDK gốc, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng.

Khi mở màn hình chi tiết một biên bản, cách thuận tiện nhất đôi khi là truyền thẳng **đối tượng Report** đang nằm trong bộ nhớ từ màn hình danh sách sang màn hình chi tiết. Cách làm này tưởng như tiết kiệm một lượt truy vấn, nhưng dần tạo ra câu hỏi khó: đối tượng đó còn tồn tại sau khi Android kết thúc tiến trình không? Có thể mã hóa thành URL để mở từ thông báo đẩy không? Nếu người dùng sửa biên bản ở cửa sổ khác, màn hình đang mở biết dữ liệu đã thay đổi bằng cách nào?

**Nguyên tắc cốt lõi:** tham số điều hướng nên mô tả **đích cần mở**, thường bằng một **định danh ổn định** và một số tùy chọn nhỏ, thay vì cố vận chuyển **toàn bộ object nghiệp vụ hoặc đối tượng đang sống trong RAM**. Màn hình đích dùng định danh để truy vấn **nguồn dữ liệu đáng tin** và chịu trách nhiệm cho các trạng thái đang tải, không tồn tại, không có quyền, ngoại tuyến hoặc dữ liệu đã thay đổi.

Bài học dùng ứng dụng giả định **FieldNotes**: kỹ thuật viên xem danh sách biên bản kiểm tra thiết bị, mở **R-101**, chụp ảnh, lưu ngoại tuyến rồi đồng bộ khi có kết nối. Một biên bản có thể được mở từ danh sách, deep link, notification hoặc sau khi hệ điều hành tái tạo ứng dụng. Cùng một quy tắc **định danh → repository → UI state** giúp tất cả những đường đi đó nhất quán.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích vì sao **route argument** nên nhỏ, có ngữ nghĩa, độc lập với instance object; phân biệt định danh nghiệp vụ với state của màn hình.
2. Phân biệt **configuration change, process death, deep link, khôi phục back stack** và các trường hợp saved state không được hệ điều hành bảo đảm.
3. Điều hướng bằng ID trong **Jetpack Navigation Compose** với typed route hoặc route chuỗi, và trong **Fragment Navigation** bằng arguments/Safe Args.
4. Thiết kế màn hình chi tiết dựa trên **SavedStateHandle, ViewModel, Flow và repository** mà không giữ Activity, Fragment, Bitmap hoặc object domain lớn trong route.
5. Áp dụng ý tưởng tương ứng cho **SwiftUI NavigationStack** và **UIKit**, kể cả state theo scene trên iPad.
6. Thiết kế **ID ổn định cho bản nháp offline**, phân biệt local ID/server ID, xử lý bản ghi bị xóa, cập nhật hoặc thu hồi quyền.
7. Nhận biết các rủi ro **URI encoding, kích thước Bundle/Intent, lộ dữ liệu trong URL/log và truy cập trái phép theo ID**.
8. Xây ma trận kiểm thử bảo vệ khả năng khôi phục và tránh gửi nghiệp vụ trùng khi điều hướng hoặc UI được tạo lại.

## 1. Điều hướng mang ý định, không mang cả kho dữ liệu

Mô hình nên hướng tới:

~~~mermaid
flowchart TD
    A["Danh sách / deep link / notification"] --> B["Route: reportId = R-101"]
    B --> C["Navigation back stack entry"]
    C --> D["ViewModel nhận reportId"]
    D --> E["Repository: observe/get R-101"]
    E --> F["Room / tệp / API có kiểm soát"]
    F --> G["UiState: Loading, Content, Missing, Error"]
    G --> H["Màn hình chi tiết"]
    H -->|"Save / Retry / Share"| I["Use case nhận reportId và dữ liệu nhập"]
    I --> E
~~~

Sơ đồ có **hai đường tách biệt**:

- **Điều hướng:** xác định đích đến và ngữ cảnh cần mở, ví dụ reportId = R-101.
- **Dữ liệu nghiệp vụ:** được repository nạp, kiểm tra quyền, làm mới và lưu lại; screen chỉ hiển thị phiên bản dữ liệu thực đang có.

### 1.1. So sánh hai cách truyền tham số

| Cách làm | Ví dụ | Rủi ro chính | Khi nào phù hợp? |
| --- | --- | --- | --- |
| **Truyền cả domain object** | navigate(report) với Report chứa ảnh, connection hoặc state mutable. | Khó khôi phục, dữ liệu cũ, ràng buộc serialization, payload lớn, object có tham chiếu không còn hợp lệ. | Tránh dùng làm định danh/nguồn dữ liệu chính qua boundary điều hướng. |
| **Truyền ID** | navigate(reportId = "R-101"). | Phải tải lại dữ liệu và xử lý bản ghi không còn. | Mặc định thích hợp cho entity có danh tính và repository. |
| **Truyền ID + tùy chọn nhỏ** | reportId, tab = "photos", mode = "view". | Cần kiểm tra giá trị và đồng bộ với logic truy cập. | Khi lựa chọn này thực sự là một phần của đích điều hướng. |
| **Truyền dữ liệu nhỏ mang tính tạm thời** | Tên thông báo ngắn, cờ chọn bộ lọc. | Có thể lỗi thời sau restart; không phải dữ liệu bền vững. | Chấp nhận được khi dữ liệu nhỏ, có thể mã hóa/khôi phục và không nhạy cảm. |
| **Dùng ID + repository chia sẻ** | R-101 trong Room; list và detail cùng quan sát. | Repository cần xử lý concurrency và state. | Nhiều màn hình, đa cửa sổ, offline-first, deep link. |

**Không phải Parcelable/Serializable luôn sai.** Android hỗ trợ truyền các giá trị Parcelable/Serializable nhỏ trong trường hợp phù hợp. Nhưng **khả năng tuần tự hóa một object không làm object đó trở thành nguồn dữ liệu bền vững hay luôn cập nhật**. Khi object là thực thể nghiệp vụ có vòng đời dài, ID thường là hợp đồng điều hướng tốt hơn.

### 1.2. Một đối tượng khó khôi phục là gì?

Ví dụ một lớp Report được thiết kế không phù hợp để nhét vào route:

~~~kotlin
class ReportSession(
    val reportId: String,
    val photoBitmap: Bitmap,
    val databaseHandle: SomeDatabaseHandle,
    val onChanged: () -> Unit
)
~~~

**SomeDatabaseHandle** chỉ là tên giả định. Đối tượng chứa Bitmap lớn, handle đang mở và closure; các thành phần đó **không nên được coi là tham số có thể phục hồi từ hệ điều hành**. Nếu đích cần dữ liệu này, hãy nhận reportId rồi tìm hoặc tạo các thành phần cần thiết thông qua repository, dependency injection và lifecycle của đích.

Ngay cả một Report thuần dữ liệu có thể Parcelable vẫn có thể gặp vấn đề: người dùng sửa R-101 ở màn hình khác, màn hình chi tiết chỉ giữ **bản sao cũ**. Khi quay lại từ background, bản sao đó không tự đồng bộ với database.

### 1.3. Không đồng nhất back stack với nguồn dữ liệu

**Back stack** theo dõi những destination người dùng đã đi qua và có thể lưu **arguments/state điều hướng** theo chính sách framework. Nó không nên lưu ảnh gốc, token, database transaction hoặc toàn bộ cache.

~~~text
Back stack (ý định giao diện)
  report/list
  report/detail?reportId=R-101
  report/photo?reportId=R-101&photoId=P-02

Repository (dữ liệu nghiệp vụ)
  R-101, ảnh P-02, version, trạng thái đồng bộ
  Quy tắc quyền truy cập và nhất quán dữ liệu
~~~

Back stack có thể được tái tạo trong một số tình huống, nhưng Android/iOS **không bảo đảm mọi stack và mọi giá trị RAM sẽ tồn tại sau mọi kiểu đóng ứng dụng**. Vì vậy, một route chỉ có ý nghĩa khi screen có thể **tái truy vấn và xử lý kết quả**.

## 2. Thiết kế định danh ổn định và hợp đồng route

### 2.1. Định danh tốt có những đặc tính nào?

Một ID dùng làm tham số điều hướng nên:

- **Không phụ thuộc instance object**: giá trị có thể được truyền/lưu như String, Long hoặc dạng dữ liệu nhỏ được framework hỗ trợ.
- **Ổn định theo thực thể**: reorder danh sách, filter, xoay máy hoặc tạo lại màn hình không làm ID đổi.
- **Duy nhất trong đúng phạm vi**: phân biệt biên bản trong repository hoặc tenant/phân vùng nghiệp vụ tương ứng.
- **Có thể tra cứu lại**: repository biết cách ánh xạ ID tới entity hoặc trả trạng thái không tồn tại.
- **Không mang bí mật**: ID là locator, không phải credential hay bằng chứng được quyền xem.
- **Có chiến lược khi offline**: bản nháp chưa có server ID vẫn có local ID không thay đổi sau restart.

### 2.2. ID khác vị trí trong danh sách

**Sai:** truyền index = 3 rồi chi tiết lấy list[3]. Nếu người dùng tìm kiếm, xóa hoặc sắp xếp, vị trí 3 có thể là bản ghi khác.

**Đúng:** truyền reportId = R-101, và màn hình chi tiết hỏi repository **“biên bản R-101 hiện tại là gì?”**. Trật tự hiển thị có thể thay đổi độc lập với danh tính bản ghi.

| Giá trị | Có phải định danh bền vững? | Ghi chú |
| --- | --- | --- |
| **reportId = R-101** | Có thể, nếu hợp đồng nghiệp vụ bảo đảm bất biến và duy nhất. | Cần đối chiếu hệ thống thật; trong bài là ID giả định. |
| **listIndex = 3** | Không. | Thay đổi khi sắp xếp/lọc/chèn/xóa. |
| **adapterPosition** | Không. | Chỉ là vị trí tạm tại thời điểm RecyclerView/Compose trình bày. |
| **ViewModel instance** | Không. | Bị clear theo owner và mất sau process death. |
| **Bitmap object identity** | Không. | Thuộc RAM, không tra cứu bền vững. |
| **local UUID được lưu vào DB** | Có, nếu tạo một lần cho thực thể và giữ nguyên. | Phù hợp với draft offline trước khi đồng bộ. |

### 2.3. Route contract nên nhỏ và kiểm chứng được

Ví dụ hợp đồng:

~~~text
Destination: ReportDetail
Required: reportId: String, khác rỗng, định danh biên bản hợp lệ
Optional: initialTab: "summary" | "photos" (mặc định "summary")
Responsibility: load reportId from repository; check access; render state
Do not carry: Bitmap, file contents, active database connection, auth token
~~~

Route argument có thể được tạo bởi app hoặc xuất phát từ **liên kết bên ngoài**. Vì thế phải kiểm tra format, độ dài, quyền và dữ liệu tồn tại; **không mặc định giá trị route đáng tin chỉ vì có kiểu String hoặc đã decode URL**.

### 2.4. Local ID và server ID cho ứng dụng ngoại tuyến

FieldNotes cần tạo biên bản khi không có mạng. Nếu route chỉ dựa vào server ID, một draft chưa upload sẽ không có địa chỉ ổn định. Cách thường phù hợp là có **local ID** được tạo **một lần** trước khi ghi bản nháp và tồn tại qua các lần khởi chạy:

~~~text
Local report:
  localId: "local-uuid-01"       <- khóa định danh nội bộ (không đổi)
  serverId: null                 <- chưa có khi offline
  revision: 1
  syncState: QUEUED

Sau lần đồng bộ thành công:
  localId: "local-uuid-01"       <- vẫn giữ
  serverId: "server-R-101"       <- ánh xạ do máy chủ cấp
  revision: 1
  syncState: SYNCED
~~~

Các giá trị trên là **dữ liệu minh họa**, không phải UUID thực được tạo theo chuẩn định dạng. Một hệ thống thật có thể chọn UUID, ULID, khóa Long hoặc khóa do server cấp; điều quan trọng là **chính sách bất biến, duy nhất, ánh xạ và khôi phục**.

**Không nên đổi route ID từ localId sang serverId giữa lúc người dùng đang xem chỉ vì bản ghi được đồng bộ.** Nếu navigation dùng localId và repository có ánh xạ sang serverId, màn hình tiếp tục hoạt động. Nếu app cần mở deep link từ serverId, repository có thể tra serverId và tìm local entity, hoặc tạo mapping ổn định khi lấy dữ liệu từ server.

### 2.5. Không tạo ID mới mỗi lần màn hình recompose

Ví dụ phản diện trong Compose:

~~~kotlin
@Composable
fun NewReportScreen() {
    // Không nên: tạo một ID mới ngay trong body mỗi lần chạy lại.
    val draftId = UUID.randomUUID().toString()
    Text("Draft: " + draftId)
}
~~~

UI được recomposition có thể tạo ID khác; process recreation càng không bảo đảm giữ ID. Thay vào đó, **use case/repository tạo draft record kèm ID một lần**, lưu bền vững, rồi điều hướng tới ID đã được commit. Nếu cần màn hình tạo mới trước khi có draft, trạng thái form cần có chính sách lưu/khôi phục riêng và chỉ tạo bản ghi khi người dùng thực sự bắt đầu quy trình.

## 3. Vòng đời và khôi phục: ID giải quyết được gì, chưa giải quyết được gì?

### 3.1. Phân biệt các tình huống

| Tình huống | Đối tượng có thể biến mất | ID trong route giúp gì? | Điều khác vẫn phải làm |
| --- | --- | --- | --- |
| **Recomposition Compose** | Một số phần mô tả UI có thể chạy lại. | Route giữ danh tính màn hình, tránh tạo lại entity từ index. | State hoisting, không đặt side effect trong body. |
| **Configuration change** | Activity/View có thể được hủy và tạo lại. | Destination/argument được framework hỗ trợ khôi phục, ViewModel có thể đọc lại ID. | Dùng ViewModel/SavedStateHandle, đảm bảo UI có thể render lại. |
| **Fragment view recreation** | ViewBinding và cây View cũ bị hủy. | Fragment arguments vẫn có thể cho biết bản ghi cần hiển thị. | Observer gắn với viewLifecycleOwner, null binding khi onDestroyView. |
| **Process death do OS** | Tất cả object trong tiến trình và ViewModel RAM. | ID nhỏ có thể được restored qua saved state/back stack khi được hỗ trợ. | Repository có dữ liệu bền vững và đường khôi phục; không bảo đảm mọi state được giữ. |
| **Force stop, xóa dữ liệu, gỡ app** | Có các hiệu ứng khác process death; xóa dữ liệu sẽ xóa storage ứng dụng. | Route ID không cứu được dữ liệu đã bị xóa. | Tách điều kiện thử và chính sách phục hồi từ server/backup. |
| **Deep link lạnh** | Chưa có màn hình hay ViewModel trước đó. | URL có ID đủ để xác định đích. | Khởi tạo app, xác thực, quyền, tải dữ liệu, lỗi mạng. |

**SavedStateHandle và Bundle không phải database.** Chúng hỗ trợ khôi phục những giá trị nhỏ qua cơ chế saved state trong các trường hợp Android cho phép; **không cam kết** dữ liệu luôn sống sau mọi kiểu kết thúc tiến trình hoặc thao tác người dùng. Tương tự, **ViewModel sống qua một số configuration change nhưng không sống qua process death**.

### 3.2. Vì sao không nhét ảnh vào arguments?

Android truyền nhiều tham số giữa component qua Bundle/Intent, chịu giới hạn kích thước và ràng buộc serialize. Một object có thể bị lỗi vì:

- **Bitmap/byte array lớn**, góp phần gây lỗi giao dịch Binder hoặc áp lực bộ nhớ.
- **Parcelable/Serializable phức tạp** khó tương thích khi đổi phiên bản schema hoặc class loader.
- **Tham chiếu tài nguyên runtime** không thể khôi phục đúng, ví dụ open stream, callback hoặc instance database.
- **Ảnh/ghi chú nhạy cảm** vô tình bị lộ qua URL, log, analytics hoặc crash report.

Thay vì gửi ảnh, route nên chứa **reportId/photoId** hoặc một **URI đã được cấp quyền và quản lý phù hợp** nếu API cụ thể thực sự cần URI. Chi tiết sẽ mở ảnh qua storage/repository; URI tạm từ camera hoặc document picker cần chiến lược **sao chép/giữ quyền truy cập** theo Android, không được coi là vĩnh viễn theo mặc định.

### 3.3. ID chỉ là điều kiện cần, không phải bảo đảm phục hồi

Một màn hình có route đúng **reportId** vẫn có thể thất bại khi:

1. Entity đã bị xóa trước lúc khôi phục.
2. Người dùng hết quyền truy cập hoặc phiên đăng nhập đã thay đổi.
3. Ứng dụng đang offline và chưa có bản sao trong cơ sở dữ liệu.
4. Server trả phiên bản mới; một yêu cầu cũ trả về muộn.
5. Cơ sở dữ liệu cần migration hoặc dữ liệu local bị hỏng.

Vì vậy, screen phải có **trạng thái rõ ràng** và một đường quay lại, thử lại hoặc giải thích quyền, thay vì truy cập **report!!** rồi crash khi query trả null.

## 4. Android: Navigation Compose với typed route chứa ID

Jetpack Navigation Compose có cách khai báo **destination theo kiểu** khi dùng các phiên bản hỗ trợ **type-safe navigation** (chẳng hạn dòng Navigation 2.8+ cùng Kotlin serialization/plugin tương thích). Với dự án đang dùng API cũ, có thể khai báo route chuỗi như mục 5. Không trộn mã hai thế hệ API mà không kiểm tra toolchain.

### 4.1. Định nghĩa contract có kiểu

~~~kotlin
import kotlinx.serialization.Serializable

@Serializable
data object ReportListRoute

@Serializable
data class ReportDetailRoute(
    val reportId: String
)

@Serializable
data class ReportPhotoRoute(
    val reportId: String,
    val photoId: String
)
~~~

Những route này **không chứa Report entity**, bitmap, DAO hoặc coroutine. Chúng chỉ mang dữ liệu nhỏ đủ xác định đích. Nếu dữ liệu ID cần validation, hãy kiểm tra ở nơi nhận hoặc tầng truy cập repository, kể cả khi code điều hướng trong app đã tạo object đúng kiểu.

### 4.2. Điều hướng tới detail theo ID

~~~kotlin
@Composable
fun FieldNotesNavigation() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = ReportListRoute
    ) {
        composable<ReportListRoute> {
            Column {
                Text("Danh sách biên bản")
                Button(
                    onClick = {
                        navController.navigate(
                            ReportDetailRoute(reportId = "R-101")
                        )
                    }
                ) {
                    Text("Mở R-101")
                }
            }
        }

        composable<ReportDetailRoute> { backStackEntry ->
            val args = backStackEntry.toRoute<ReportDetailRoute>()

            Column {
                Text("Đang xem biên bản: " + args.reportId)
                Button(onClick = { navController.popBackStack() }) {
                    Text("Quay lại")
                }
            }
        }
    }
}
~~~

**Đây là demo điều hướng**, chưa hiển thị dữ liệu R-101 thực. Trong sản phẩm, màn hình danh sách phát **onReportClick(report.id)** và owner điều hướng với ID tương ứng; màn hình detail nhận ID để tải state. Không hardcode R-101 ngoài bản demo.

Lợi ích của typed route: **tham số được mô hình hóa trong một kiểu Kotlin**, giảm lỗi ghép đường dẫn thủ công, thuận lợi khi code nhiều destination. Nhưng nó **không tự kiểm tra quyền**, không làm ID tự bền vững và không tự lưu biên bản.

### 4.3. ViewModel lấy đối số từ SavedStateHandle

Với Navigation Compose dùng typed route, một ViewModel được tạo trong đúng **NavBackStackEntry/ViewModelStoreOwner** có thể đọc thông tin route từ **SavedStateHandle** qua API tương ứng:

~~~kotlin
class ReportDetailViewModel(
    savedStateHandle: SavedStateHandle,
    private val repository: ReportRepository
) : ViewModel() {

    private val route: ReportDetailRoute =
        savedStateHandle.toRoute<ReportDetailRoute>()

    val reportId: String = route.reportId

    val report: StateFlow<Report?> =
        repository.observeReport(reportId)
            .stateIn(
                scope = viewModelScope,
                started = SharingStarted.WhileSubscribed(5_000),
                initialValue = null
            )
}
~~~

**Giả định cho đoạn mã:** đã có kiểu **Report**, một **ReportRepository.observeReport(id): Flow<Report?>**, import Navigation/Kotlin Coroutines/Lifecycle, và ViewModel được cung cấp qua một **factory/DI** biết cách nhận SavedStateHandle. Để **toRoute** hoạt động, dự án cần phiên bản Navigation và cấu hình serialization thích hợp. Đừng trực tiếp khởi tạo ViewModel bằng constructor rồi tự truyền một Bundle ngẫu nhiên mà bỏ qua owner/back-stack scope.

Giá trị **null** trong Flow minh họa có thể nghĩa là **chưa có local copy**, chứ chưa đủ để khẳng định server đã trả 404. Sản phẩm thật cần một **UiState phong phú** để phân biệt loading, chưa cache, bị từ chối, offline, không tồn tại sau xác minh và lỗi bất thường.

### 4.4. Phạm vi ViewModel phải theo màn hình

Sơ đồ owner:

~~~mermaid
flowchart TD
    NC["NavController"] --> E1["BackStackEntry: report/list"]
    NC --> E2["BackStackEntry: report/detail R-101"]
    NC --> E3["BackStackEntry: report/detail R-102"]
    E2 --> VM1["ViewModel và SavedStateHandle của R-101"]
    E3 --> VM2["ViewModel và SavedStateHandle của R-102"]
    VM1 --> DB["Repository dùng chung"]
    VM2 --> DB
~~~

Nếu điều hướng từ R-101 sang R-102, những entry riêng có thể có ViewModel riêng tùy navigation graph và owner thực tế. **Không dùng một singleton mutable currentReport để thay thế args của mỗi back-stack entry**: callback từ request R-101 có thể ghi đè màn hình R-102. Ngược lại, repository/database thường là nguồn chung để hai màn hình đọc cùng một entity nhất quán.

Khi dùng nested navigation graphs, ViewModel có thể được scope theo **graph** thay vì từng destination một cách có chủ đích. Cần chỉ rõ **ViewModelStoreOwner** nào được dùng, vì đặt sai scope có thể khiến state của hai màn hình vô tình chia sẻ hoặc không được giải phóng khi back stack thay đổi.

### 4.5. Tương tác danh sách không nên truyền object

Một component danh sách:

~~~kotlin
@Composable
fun ReportRow(
    report: ReportRowUi,
    onOpenReport: (String) -> Unit
) {
    ListItem(
        headlineContent = { Text(report.title) },
        supportingContent = { Text(report.syncLabel) },
        modifier = Modifier.clickable {
            onOpenReport(report.id)
        }
    )
}

data class ReportRowUi(
    val id: String,
    val title: String,
    val syncLabel: String
)
~~~

Khi người dùng chọn, **onOpenReport(report.id)** đưa ID lên caller; caller quyết định có điều hướng hay không. ReportRow không cần biết NavController hay repository. Cách này giữ component tái sử dụng và test được bằng callback spy. Các yêu cầu accessibility cho clickable row cần được kiểm tra với component Material/semantics thực tế; không chỉ dựa vào việc Text nhìn thấy trên màn hình.

## 5. Android: route chuỗi, URL encoding và deep link

Nhiều ứng dụng vẫn dùng route chuỗi trong Navigation Compose. Cách này có thể hoạt động tốt khi **contract đơn giản và được encode/validate cẩn thận**.

### 5.1. Route dạng chuỗi

~~~kotlin
const val DETAIL_PATTERN = "reports/{reportId}"

NavHost(
    navController = navController,
    startDestination = "reports"
) {
    composable("reports") {
        Text("Danh sách")
    }

    composable(
        route = DETAIL_PATTERN,
        arguments = listOf(
            navArgument("reportId") { type = NavType.StringType }
        )
    ) { backStackEntry ->
        val reportId = backStackEntry.arguments
            ?.getString("reportId")
            .orEmpty()

        Text("Chi tiết ID: " + reportId)
    }
}
~~~

Đây là **đoạn code đặt trong môi trường đã có navController**, không phải file Kotlin độc lập; chưa có repository. Kiểm tra ID rỗng/không hợp lệ trước khi truy vấn và không cho màn hình crash vì missing argument.

Khi tạo route từ ID:

~~~kotlin
fun openReport(navController: NavHostController, id: String) {
    require(id.isNotBlank()) { "Thiếu ID biên bản" }

    val encodedId = Uri.encode(id)
    navController.navigate("reports/" + encodedId)
}
~~~

**Uri.encode** quan trọng nếu ID có ký tự đặc biệt có ý nghĩa trong URI. Không nối trực tiếp dữ liệu từ bên ngoài vào route rồi để dấu **/**, **?**, **#** hoặc dấu cách phá cấu trúc. Với API Navigation cụ thể, thư viện xử lý việc giải mã tham số URI theo hợp đồng; tránh tự **double-decode** dữ liệu khi không cần.

**Ưu tiên typed routes khi dự án hỗ trợ** để giảm việc ghép chuỗi thủ công. Tuy nhiên, type-safe navigation vẫn cần xác thực dữ liệu khi đi vào repository.

### 5.2. Deep link chỉ cần ID để mở màn hình

Ví dụ một URL được thiết kế cho FieldNotes:

~~~text
https://fieldnotes.example/reports/R-101
~~~

Tên miền **fieldnotes.example** là miền minh họa, không phải trang dịch vụ thật. Với một app hỗ trợ Android App Links, cần khai báo intent filter và **xác minh quyền sở hữu domain** theo tài liệu Android; một deep link không tự trở thành Android App Link đã được xác thực.

Mô hình xử lý:

~~~mermaid
flowchart TD
    URL["URL có reportId"] --> PARSE["Parse + validate format"]
    PARSE --> AUTH["Kiểm tra phiên đăng nhập và quyền"]
    AUTH --> NAV["Điều hướng tới ReportDetail(reportId)"]
    NAV --> REPO["Repository đọc local/server"]
    REPO --> OUT{"Kết quả"}
    OUT -->|Có quyền / có dữ liệu| UI["Hiển thị chi tiết"]
    OUT -->|Chưa đăng nhập| LOGIN["Đăng nhập rồi tiếp tục intent hợp lệ"]
    OUT -->|Không có quyền| DENIED["Hiện thông báo phù hợp"]
    OUT -->|Offline không cache| OFFLINE["Không có bản sao offline / thử lại"]
    OUT -->|Đã xóa| MISSING["Không tìm thấy"]
~~~

URL chỉ mang locator **R-101**; nó không phải bằng chứng người nhấn link được xem nội dung. Server và tầng dữ liệu phải **kiểm tra quyền cho mỗi lần truy vấn**. Nếu người dùng chưa đăng nhập, ứng dụng có thể lưu **navigation intent không nhạy cảm** ở nơi phù hợp rồi tiếp tục sau xác thực; cần kiểm tra intent còn hợp lệ trước khi thực hiện.

### 5.3. Deep link, notification và chia sẻ cùng một contract

| Nguồn mở chi tiết | Dữ liệu nhận | Điều phối phù hợp |
| --- | --- | --- |
| Bấm hàng trong danh sách | report.id từ repository. | Chuyển thành ReportDetailRoute. |
| Deep link từ bên ngoài | Chuỗi reportId từ URL. | Parse/validate, xác thực rồi điều hướng. |
| Push notification có hành động mở biên bản | ID/metadata tối thiểu. | Tiếp nhận theo callback hệ thống, kiểm tra trạng thái app, router hợp lệ. |
| Widget hoặc shortcut | ID được truyền qua cơ chế nền tảng. | Khởi tạo route rồi tải lại dữ liệu; không phụ thuộc object của process trước. |
| Khôi phục back stack | Args/saved state do framework giữ khi có thể. | Tạo lại ViewModel, đọc ID và load repository. |

Tất cả đi tới cùng một nơi: **ReportDetail theo ID**. Không nên viết năm màn hình chi tiết khác nhau hoặc năm cơ chế tùy tiện giữ object.

### 5.4. Back stack và chống tạo đích lặp

Nếu người dùng bấm một hàng hai lần nhanh, có thể có **hai lệnh navigate**. Có thể kết hợp state UI và các tùy chọn Navigation phù hợp như **launchSingleTop** khi logic của đích cho phép:

~~~kotlin
navController.navigate(ReportDetailRoute(reportId = id)) {
    launchSingleTop = true
}
~~~

**launchSingleTop** giúp tránh một số trường hợp tạo thêm bản sao ở **đỉnh stack** của destination tương ứng; không phải cơ chế ngăn mọi route trùng ID ở mọi vị trí stack, và không thay thế chống gửi nghiệp vụ trùng trong repository. Hãy đặt quy tắc UX rõ: bấm lại R-101 khi đang ở R-101 nên giữ screen hay tạo context điều hướng mới? Không dùng launchSingleTop như một “khóa giao dịch” toàn ứng dụng.

## 6. Android Fragment: arguments và Safe Args

Trong ứng dụng XML/Views có **Navigation Component + Fragment**, có thể khai báo một argument nhỏ trong navigation graph. Nếu project sử dụng **Safe Args plugin**, công cụ sinh kiểu argument và action để tránh một số lỗi key/type thủ công.

### 6.1. Định nghĩa argument trong navigation graph

Đoạn minh họa bên trong tệp navigation XML:

~~~xml
<fragment
    android:id="@+id/reportDetailFragment"
    android:name="com.example.fieldnotes.ReportDetailFragment"
    android:label="Chi tiết biên bản">
    <argument
        android:name="reportId"
        app:argType="string" />
</fragment>
~~~

Đoạn này **không phải navigation XML hoàn chỉnh**; cần root nav graph có namespace Android/app và các destination/action khác. Package/class chỉ minh họa.

### 6.2. Chuyển ID bằng Safe Args

Giả sử graph khai báo action từ ReportListFragment tới ReportDetailFragment:

~~~kotlin
val action =
    ReportListFragmentDirections.actionReportListFragmentToReportDetailFragment(
        reportId = report.id
    )

findNavController().navigate(action)
~~~

Trong ReportDetailFragment:

~~~kotlin
private val args: ReportDetailFragmentArgs by navArgs()

override fun onViewCreated(
    view: View,
    savedInstanceState: Bundle?
) {
    super.onViewCreated(view, savedInstanceState)
    val reportId = args.reportId
    // Truy vấn repository / dùng ViewModel theo owner phù hợp.
}
~~~

**ReportListFragmentDirections**, **ReportDetailFragmentArgs** và tên action được sinh theo graph thực tế và **chỉ tồn tại khi Safe Args đã được cấu hình/build đúng**. Không dùng tên từ ví dụ nếu graph của dự án khác. Mục đích là truyền **String ID**, không truyền entity Parcelable chứa ảnh và state.

### 6.3. Nếu không sử dụng Safe Args

Có thể truyền Bundle nhỏ theo API Fragment Navigation:

~~~kotlin
val arguments = bundleOf("reportId" to report.id)
findNavController().navigate(
    R.id.reportDetailFragment,
    arguments
)
~~~

Và lấy ID đã được kiểm chứng:

~~~kotlin
val reportId = requireArguments().getString("reportId")
if (reportId.isNullOrBlank()) {
    // Hiển thị lỗi điều hướng / quay lại theo UX của ứng dụng.
    return
}
~~~

Đoạn mã **độc lập minh họa**, có thể cần action/destination phù hợp với current NavController; không nên gọi navigate tới một destination không thể truy cập trong graph. Nếu Fragment dùng ViewModel đọc SavedStateHandle, các argument ban đầu được truyền qua cách tạo owner thích hợp; **không tạo một singleton Report hiện hành rồi dựa vào nó để phục hồi**.

### 6.4. Tránh giữ binding và ViewModel sai phạm vi

View Binding của Fragment chỉ hợp lệ trong **view lifecycle**; nếu màn hình detail quan sát Flow, dùng **viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED)** để cập nhật View hiện tại và null binding trong **onDestroyView**.

~~~kotlin
viewLifecycleOwner.lifecycleScope.launch {
    viewLifecycleOwner.repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.uiState.collect { state ->
            renderReportState(state)
        }
    }
}
~~~

**renderReportState** chỉ nên vẽ nội dung/empty/error; không tự tạo tác vụ upload khi nhận trạng thái **QUEUED**. Khi Fragment trở lại foreground, StateFlow có thể phát lại state hiện tại, nên “render một lần nữa” không được biến thành “gửi cùng biên bản lần nữa”.

## 7. Repository và trạng thái tải dữ liệu theo định danh

**ID-based navigation chỉ thật sự có ích khi màn hình đích biết tra dữ liệu theo ID một cách có kiểm soát.** Không cần bắt mọi màn hình phải tải API lại từ đầu; với một ứng dụng offline-first, repository có thể trả về **bản ghi đã lưu trong Room ngay lập tức**, đồng thời đồng bộ hoặc làm mới khi điều kiện phù hợp.

### 7.1. Ví dụ entity có local ID ổn định

Trong Room, có thể thiết kế một bảng giản lược:

~~~kotlin
@Entity(tableName = "reports")
data class ReportEntity(
    @PrimaryKey val localId: String,
    val serverId: String?,
    val title: String,
    val note: String,
    val revision: Long,
    val syncState: String
)

@Dao
interface ReportDao {
    @Query("SELECT * FROM reports WHERE localId = :id LIMIT 1")
    fun observeByLocalId(id: String): Flow<ReportEntity?>

    @Insert(onConflict = OnConflictStrategy.ABORT)
    suspend fun insert(report: ReportEntity)
}
~~~

Đây là **sơ đồ Room tối thiểu**: cần dependency/import AndroidX Room, Kotlin Coroutines, cấu hình database và migration phù hợp. Cột **syncState** trong sản phẩm thật nên có kiểu/trạng thái được kiểm soát, không nhận chuỗi bất kỳ; ảnh nên được lưu bằng tệp/URI và metadata riêng, không nhét Bitmap vào một route.

Một cách tạo local ID khi **tạo thực thể lần đầu**:

~~~kotlin
suspend fun createDraft(dao: ReportDao): String {
    val localId = UUID.randomUUID().toString()

    dao.insert(
        ReportEntity(
            localId = localId,
            serverId = null,
            title = "Biên bản mới",
            note = "",
            revision = 1,
            syncState = "DRAFT"
        )
    )

    // Điều hướng chỉ sau khi insert thành công.
    return localId
}
~~~

**UUID này được tạo đúng một lần cho draft rồi ghi vào database.** Nếu insert thất bại, phương thức throw và caller không được điều hướng tới ID chưa tồn tại rồi thông báo đã lưu thành công. Việc chọn UUID cho localId chỉ là **một lựa chọn thiết kế**, cần tuân theo chuẩn ID, phân vùng dữ liệu và chính sách collision của sản phẩm.

### 7.2. Repository là nơi ánh xạ local ID và server ID

~~~mermaid
flowchart TD
    UI["Detail route: localId = L-01"] --> REPO["Repository"]
    REPO --> ROOM["Room: localId L-01"]
    ROOM --> DATA["Report + status QUEUED"]
    REPO --> SYNC["Worker: requestId ổn định"]
    SYNC --> API["Server: reportId S-25"]
    API --> ROOM
    ROOM --> FLOW["Flow snapshot mới"]
    FLOW --> UI
~~~

Trong ví dụ, **L-01** và **S-25** chỉ là nhãn minh họa. Khi server cấp ID mới, repository lưu mối liên kết **localId → serverId**, trong khi route hiện tại vẫn có thể dùng localId. Nếu deep link dùng serverId, repository cần khả năng **resolve serverId sang entity hiện có** hoặc tải từ server và lưu bản sao local với một ID ổn định.

**Không tạo hai bản ghi local cho cùng server entity chỉ vì một lần mở từ local route và một lần mở từ deep link.** Repository nên xác định quy tắc upsert/uniqueness và reconciliation. Nếu dữ liệu bị nhập từ nhiều thiết bị, cần nhận diện xung đột phiên bản, không chỉ so tên hiển thị.

### 7.3. Một state máy đọc được tốt hơn một Boolean loading

Trong màn hình chi tiết, một giá trị nullable thường chưa đủ để phân biệt tất cả tình huống:

~~~kotlin
sealed interface ReportDetailUiState {
    data object Loading : ReportDetailUiState

    data class Content(
        val reportId: String,
        val title: String,
        val note: String,
        val syncLabel: String
    ) : ReportDetailUiState

    data object NotCached : ReportDetailUiState
    data object NotFound : ReportDetailUiState
    data object AccessDenied : ReportDetailUiState
    data class Failed(val message: String) : ReportDetailUiState
}
~~~

**NotCached khác NotFound.** Khi ứng dụng offline và không có bản sao cục bộ, chưa thể kết luận biên bản không tồn tại trên máy chủ. Chỉ nên hiển thị **NotFound** khi nguồn dữ liệu có thẩm quyền trả lời điều đó, hoặc policy sản phẩm xác định không tìm thấy trong phạm vi dữ liệu đã biết. **AccessDenied** có thể bắt nguồn từ phiên đăng nhập hết hạn hoặc server từ chối, cần thiết kế an toàn và thân thiện.

### 7.4. Màn hình render từng trạng thái

~~~kotlin
@Composable
fun ReportDetailContent(
    state: ReportDetailUiState,
    onRetry: () -> Unit,
    onBack: () -> Unit
) {
    when (state) {
        ReportDetailUiState.Loading -> {
            CircularProgressIndicator()
        }
        is ReportDetailUiState.Content -> {
            Column {
                Text(state.title)
                Text(state.note)
                Text(state.syncLabel)
            }
        }
        ReportDetailUiState.NotCached -> {
            Column {
                Text("Chưa có bản sao ngoại tuyến")
                Button(onClick = onRetry) { Text("Thử tải lại") }
            }
        }
        ReportDetailUiState.NotFound -> {
            Column {
                Text("Biên bản không còn tồn tại")
                Button(onClick = onBack) { Text("Về danh sách") }
            }
        }
        ReportDetailUiState.AccessDenied -> {
            Text("Bạn không có quyền xem biên bản này")
        }
        is ReportDetailUiState.Failed -> {
            Column {
                Text(state.message)
                Button(onClick = onRetry) { Text("Thử lại") }
            }
        }
    }
}
~~~

Đây là ví dụ Compose về **render state**, chưa kết nối mạng. Khi dùng thật, nên quản lý nội dung lỗi qua string resources/localization, semantics, responsive layout và không hiển thị raw exception hoặc thông tin nhạy cảm cho người dùng.

### 7.5. Đổi ID khi đang tải: tránh kết quả cũ ghi lên màn hình mới

Nếu người dùng từ R-101 chuyển nhanh sang R-102, yêu cầu đọc R-101 có thể hoàn tất sau và ghi nhầm UI. Màn hình cần ràng buộc kết quả theo ID hiện tại hoặc dùng operator hủy/đổi luồng:

~~~kotlin
val reportFlow: Flow<Report?> =
    selectedReportIdFlow
        .filter { it.isNotBlank() }
        .distinctUntilChanged()
        .flatMapLatest { id ->
            repository.observeReport(id)
        }
~~~

Ví dụ giả định **selectedReportIdFlow** và **repository.observeReport** có kiểu phù hợp. **flatMapLatest** hủy việc collect nguồn trước khi ID đổi, giúp giảm nguy cơ state cũ về sau; tuy nhiên việc hủy collect **không nhất thiết rollback một network request đã gửi hoặc transaction đã commit**. Với thao tác chỉnh sửa/gửi, cần thêm **version/requestId và kiểm tra khi commit**.

### 7.6. Dữ liệu đang xem có thể bị xóa giữa phiên

Một màn hình đang hiển thị R-101 không được giả định R-101 sẽ tồn tại mãi. Trong app có nhiều cửa sổ hoặc thiết bị:

1. Scene/window A đang mở R-101.
2. Người dùng xóa R-101 trong Scene/window B hoặc máy chủ thu hồi quyền.
3. Repository phát snapshot **không còn entity/không còn quyền**.
4. Màn hình A chuyển sang **NotFound/AccessDenied**, giữ được hành động quay lại.

Không giữ snapshot cũ và cho phép tiếp tục upload ảnh vào biên bản đã bị xóa chỉ vì ID vẫn còn trong back stack.

## 8. State điều hướng, state màn hình và state nghiệp vụ

Một trong những lỗi thiết kế lớn nhất là gom ba loại trạng thái sau vào một object “currentScreenData”:

| Phạm vi | Ví dụ | Nơi đặt phù hợp |
| --- | --- | --- |
| **Navigation state** | Destination detail với reportId, tab đang chọn nếu là phần của route. | NavController/back stack, SwiftUI NavigationStack/path hoặc coordinator. |
| **Screen state** | Đang hiển thị hộp thoại, nội dung ô tìm, bộ lọc, draft text tạm. | rememberSaveable/SavedStateHandle, ViewModel hoặc state theo scene, tùy yêu cầu. |
| **Business state** | Nội dung biên bản, ảnh đã lưu, version, hàng đợi upload. | Repository/Room/tệp, server và cơ chế đồng bộ. |

### 8.1. ID của route không nên chứa toàn bộ editor draft

Một route có thể chứa **localId** của draft đã có trong database. Những giá trị như ký tự người dùng vừa gõ hoặc scroll position thường **không phải identity**. Chúng có thể nằm trong UI state và được lưu theo chính sách:

- **Chưa bắt đầu lưu:** rememberSaveable hoặc SavedStateHandle cho text nhỏ, nếu sản phẩm chấp nhận hạn chế saved state.
- **Đã hứa lưu bền vững/autosave:** repository lưu draft và snapshot có thể đọc lại sau process restart.
- **Ảnh/đính kèm:** tệp/URI được quản lý phù hợp, không phải argument Bundle.

### 8.2. Cần khôi phục route và nội dung, nhưng không phải cùng cách

~~~text
Trước khi app vào nền:
  Back stack: ReportDetail(reportId="L-01")
  UI state: selectedTab="photos"
  Repository: L-01 có hai ảnh đã commit, trạng thái QUEUED

Khi hệ thống tái tạo trong trường hợp hỗ trợ saved state:
  1. Navigation tạo lại ReportDetail(reportId="L-01")
  2. Screen khôi phục hoặc chọn mặc định selectedTab
  3. ViewModel đọc L-01 từ arguments/SavedStateHandle
  4. Repository đọc hai ảnh và trạng thái QUEUED từ storage
  5. UI render trạng thái hiện tại
~~~

Nếu saved state không có (ví dụ app khởi chạy mới), ứng dụng cần một **entry point mặc định hợp lý** hoặc dùng deep link/intent được cung cấp. Việc route chỉ mang ID giúp khả năng khởi tạo lại tốt hơn, nhưng không biến một đường khôi phục không được OS hỗ trợ thành bảo đảm tuyệt đối.

### 8.3. Navigation state không phải hàng đợi nghiệp vụ

Không dùng back stack để ghi “các biên bản cần gửi”. Khi người dùng pop màn hình hoặc Clear Task, queue sẽ biến mất theo UI. **WorkManager**/repository nên lưu công việc cần retry; UI có thể đóng mà việc đồng bộ vẫn có thể được lên lịch khi hệ điều hành cho phép.

Một luồng đúng:

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as ReportDetail
    participant REPO as Repository/Room
    participant WM as WorkManager
    participant API as Server
    U->>UI: Nhấn Lưu R-101
    UI->>REPO: save(localId, nội dung, ảnh)
    REPO->>REPO: Commit bản ghi + ý định gửi
    REPO-->>UI: Saved locally
    UI-->>U: Đã lưu trên thiết bị
    REPO->>WM: schedule theo chính sách
    WM->>REPO: Đọc queued work
    WM->>API: Gửi requestId/version ổn định
    alt Được xác nhận
        API-->>WM: Confirmed
        WM->>REPO: Update SYNCED
    else Chưa hoàn tất
        WM->>REPO: Giữ QUEUED / retry
    end
    REPO-->>UI: Snapshot state nếu màn hình còn mở
~~~

Back stack có thể pop bất kỳ lúc nào **mà không được làm mất dữ liệu đã commit**. **WorkManager không hứa chạy đúng thời điểm**; request có thể retry và server cần xử lý idempotency. ID của route giúp tìm đúng biên bản; **requestId** dành cho danh tính một thao tác gửi, hai loại ID này phục vụ **hai mục đích khác nhau**.

### 8.4. Tránh điều hướng do render state lặp

Sai lầm dễ gặp:

~~~kotlin
viewModel.uiState.collect { state ->
    if (state.savedSuccessfully) {
        navController.navigate("reports")
    }
}
~~~

StateFlow có thể phát state hiện tại khi observer bắt đầu lại. Sau configuration change hoặc quay lại foreground, đoạn này có thể điều hướng lần nữa, tạo nhiều entry hoặc phá luồng người dùng.

Thay vì dùng một boolean state như **lệnh điều hướng vô hạn lần**, hãy:

- Gắn điều hướng vào **kết quả của thao tác cụ thể** và màn hình đang sở hữu thao tác, với cơ chế event có chính sách tiêu thụ rõ.
- Hoặc định nghĩa **điều hướng suy ra từ state ứng dụng** (ví dụ xác thực) trong một coordinator có logic idempotent, điều khiển stack có chủ đích.
- Không nhầm **hiển thị “Đã lưu trên thiết bị”** (state) với **“đóng editor đúng một lần”** (navigation command).

**SharedFlow/Channel** hoặc event wrapper có tradeoff về replay/buffer và observer tạm vắng. Không có giải pháp one-shot duy nhất cho mọi đường đời; nếu hành động quan trọng, lưu nghiệp vụ bền vững và tách route khỏi queue.

## 9. iOS: ý tưởng tương đương trong SwiftUI và UIKit

Các tên API không giống Android, nhưng nguyên tắc nền tảng giống nhau: **điều hướng xác định đích qua ID**, màn hình chi tiết **đọc dữ liệu qua một nguồn riêng**, còn dữ liệu quan trọng **không sống độc quyền trong một UIViewController hay SwiftUI View**.

### 9.1. SwiftUI NavigationStack với route giá trị nhỏ

~~~swift
import SwiftUI

struct ReportRoute: Hashable, Codable {
    let id: String
}

struct ReportSummary: Identifiable {
    let id: String
    let title: String
}

struct ReportListView: View {
    @State private var path: [ReportRoute] = []

    let reports: [ReportSummary]

    var body: some View {
        NavigationStack(path: $path) {
            List(reports) { report in
                Button(report.title) {
                    path.append(ReportRoute(id: report.id))
                }
            }
            .navigationTitle("Biên bản")
            .navigationDestination(for: ReportRoute.self) { route in
                ReportDetailView(reportID: route.id)
            }
        }
    }
}

struct ReportDetailView: View {
    let reportID: String

    var body: some View {
        Text("Đang mở biên bản " + reportID)
    }
}
~~~

Ví dụ trên dùng **SwiftUI NavigationStack**. **ReportRoute** chỉ chứa ID; màn hình detail giả hiện ID, chưa có repository. Trong ứng dụng thật, ReportDetailView/StateModel có thể nhận một **repository được tiêm**, truy vấn dữ liệu theo reportID, rồi hiển thị loading/content/denied/missing.

SwiftUI View là cấu trúc khai báo; **đừng dùng identity của một View struct** làm ID biên bản. Một Value **ReportRoute: Hashable/Codable** là dữ liệu định tuyến nhỏ, thích hợp hơn đưa một đối tượng ảnh hoặc database connection vào NavigationPath.

### 9.2. Khôi phục đường đi trong SwiftUI không tự động cho mọi object

Một số ứng dụng muốn phục hồi đường điều hướng theo **scene**. Khi cần, phải thiết kế **mã hóa/giải mã path hoặc trạng thái chọn** bằng những giá trị có thể lưu, với giới hạn và lifecycle phù hợp.

Ví dụ đơn giản một ID thuộc scene:

~~~swift
struct ReportSceneStateView: View {
    @SceneStorage("selectedReportID")
    private var selectedReportID = ""

    var body: some View {
        VStack {
            Text(
                selectedReportID.isEmpty
                    ? "Chưa chọn biên bản"
                    : "Đã chọn " + selectedReportID
            )

            Button("Chọn R-101") {
                selectedReportID = "R-101"
            }
        }
    }
}
~~~

**@SceneStorage** có thể phù hợp cho trạng thái giao diện nhỏ thuộc một scene, như ID hiện được chọn. **Nó không tự khôi phục toàn bộ NavigationStack ở ví dụ trước**, không nên giữ ảnh lớn hoặc token, và **không thay thế persistence nghiệp vụ**. Nếu cần phục hồi full navigation path, có thể dùng các API mã hóa đường đi của SwiftUI (với các phần tử đủ điều kiện) và thiết lập quy trình khôi phục phù hợp; phải đối chiếu phiên bản iOS và kiểm tra giá trị route còn hợp lệ.

Trên iPad có nhiều cửa sổ, mỗi scene có thể có **ID đang chọn riêng** dù các scene cùng đọc một repository/database. Không đặt một singleton mutable **selectedReportID** toàn ứng dụng nếu mục tiêu là điều hướng độc lập giữa hai cửa sổ.

### 9.3. UIKit: init với ID, không truyền một phiên object sống

~~~swift
import UIKit

protocol ReportReading {
    func loadReport(id: String) async throws -> ReportData?
}

struct ReportData {
    let id: String
    let title: String
}

final class ReportDetailViewController: UIViewController {
    private let reportID: String
    private let repository: any ReportReading

    init(reportID: String, repository: any ReportReading) {
        self.reportID = reportID
        self.repository = repository
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) {
        fatalError("Dùng designated initializer với reportID")
    }

    override func viewDidLoad() {
        super.viewDidLoad()
        title = "Biên bản"
        view.backgroundColor = .systemBackground

        // Ở app thật: gọi một state model/use case riêng để tải dữ liệu
        // và cập nhật view trên MainActor sau khi nhận kết quả.
    }
}
~~~

Đây là **khung UIKit minh họa dependency injection**, không phải màn hình đầy đủ. **ReportReading** không phải framework Apple có sẵn. Đích nhận đúng **reportID** và service để tải; khi root/window/scene được tạo lại, điều hướng có thể được dựng lại bằng ID lưu đúng phạm vi. Một controller đang bị hủy không nên được service async giữ chỉ để báo UI.

Nếu dùng **Storyboard/segue** hay **Coordinator**, việc truyền ID xảy ra tại điểm chuẩn bị destination hoặc khi tạo controller theo framework đã chọn. Không truyền **UIViewController, UIImage, URLSessionTask hoặc callback** như dữ liệu định tuyến cần được mã hóa để khôi phục.

### 9.4. UIKit scene restoration và deep link

Trong UIKit, **UIWindowScene/UISceneSession** quản lý các phiên giao diện. Một scene mới có thể được kết nối từ một yêu cầu mở nội dung; việc nhận **user activity/URL** phụ thuộc callback hệ thống, ví dụ các callback của scene khi scene đã tồn tại hoặc được kết nối.

Luồng đúng:

~~~text
Universal Link / User Activity
      |
      v
Ứng dụng/scene nhận yêu cầu
      |
      v
Parse reportID, xác minh login và quyền
      |
      v
Scene coordinator chọn cửa sổ/stack thích hợp
      |
      v
ReportDetailViewController(reportID: ...)
      |
      v
Repository truy vấn dữ liệu
~~~

**Không chọn “UIWindow đầu tiên” trong toàn app** khi có nhiều scene iPad. Một yêu cầu điều hướng phải được định tuyến tới scene thích hợp; nếu chưa có ngữ cảnh UI sẵn sàng, giữ một **navigation intent nhỏ và an toàn** rồi tiếp tục theo vòng đời hệ thống.

### 9.5. So sánh Android và iOS về ID navigation

| Bài toán | Android | iOS |
| --- | --- | --- |
| Route nhỏ | Navigation Compose typed route/route chuỗi, Fragment arguments/Safe Args. | SwiftUI route value/NavigationStack, UIKit coordinator + ID. |
| Trạng thái navigation cần khôi phục | NavController/back stack, SavedStateHandle trong điều kiện hỗ trợ. | NavigationStack/path, scene-specific restoration theo API iOS. |
| UI state của screen | ViewModel, rememberSaveable, SavedStateHandle. | SwiftUI state/SceneStorage/state model hoặc UIKit controller state. |
| Nguồn dữ liệu bền vững | Room/SQLite, tệp, repository + server. | SwiftData/Core Data/SQLite/tệp, repository + server. |
| Nhiều cửa sổ | Nhiều task/window trong điều kiện nền tảng hỗ trợ. | Nhiều scene/window trên các môi trường hỗ trợ. |
| Deep link | Intent, App Links, Navigation deep links. | Universal Links, URL/user activity và routing theo scene. |

**Khái niệm chung:** route chứa ID, screen nạp dữ liệu, state thuộc đúng phạm vi, lưu bền vững ở tầng riêng. **Chi tiết triển khai khác nhau:** Activity/Fragment/NavController không tương đương một-một với SwiftUI Scene hoặc UIWindowScene; cần tuân thủ lifecycle của từng hệ điều hành.

## 10. Bảo mật định danh và tham số từ bên ngoài

**Một ID không phải quyền truy cập.** Việc đoán được hoặc biết một reportId không nên cho phép đọc, sửa, tải ảnh hoặc xóa biên bản nếu người dùng chưa được phép. Đây là nơi các lỗi **Broken Object Level Authorization (BOLA)/IDOR** có thể xuất hiện nếu server chỉ kiểm tra ID có tồn tại.

### 10.1. Ba tầng kiểm tra cần phối hợp

~~~mermaid
flowchart TD
    EXT["Deep link / notification / untrusted input"] --> F["Kiểm tra cấu trúc ID và giới hạn kích thước"]
    F --> AUTH["Phiên đăng nhập, tenant và role"]
    AUTH --> API["Server: xác thực quyền với chính entity ID"]
    API --> OUT{"Kết quả"}
    OUT -->|Có quyền| REPO["Repository trả dữ liệu hợp lệ"]
    OUT -->|Không có quyền| DENIED["AccessDenied / màn hình an toàn"]
    OUT -->|Không tồn tại| MISS["NotFound / xử lý phù hợp"]
~~~

Các kiểm tra:

1. **Format và độ dài**: route có đủ tham số, ID không rỗng, tránh chuỗi dài bất thường. Nếu dùng UUID, có thể kiểm tra cú pháp UUID; nếu dùng ID chữ/số, áp dụng contract cụ thể.
2. **Session và tenant**: request phải gắn với người dùng/không gian nghiệp vụ đang đăng nhập; chuyển tenant không được dùng cache của tenant trước mà không kiểm soát.
3. **Object-level authorization tại server**: kiểm tra quyền **trên chính biên bản R-101**, không chỉ kiểm tra người dùng đã đăng nhập.

Client-side check giúp trải nghiệm và giảm thao tác vô ích nhưng **không thay thế kiểm tra ở server**. Dữ liệu local nhạy cảm cũng cần chính sách mã hóa/lưu/xóa/đăng xuất phù hợp; người dùng đổi tài khoản không nên thấy cache từ tài khoản trước.

### 10.2. URL và log có thể làm lộ dữ liệu

Không nên đặt **access token, password, địa chỉ chi tiết, nội dung biên bản hoặc ảnh nhạy cảm** trong đường dẫn hoặc query của deep link. URL có thể xuất hiện trong lịch sử, screenshot, analytics, log, hệ thống chia sẻ hoặc callback khác.

Tốt hơn:

~~~text
https://fieldnotes.example/reports/R-101
~~~

Không nên:

~~~text
https://fieldnotes.example/reports?token=SECRET&note=private-data
~~~

Các chuỗi trên chỉ minh họa nguy cơ; không phải token thật. **ID cũng có thể nhạy cảm trong một số mô hình dữ liệu**, đặc biệt nếu có thể suy ra tổ chức/khách hàng hoặc đánh số thứ tự có ý nghĩa; cần đánh giá chính sách phân tích và logging.

### 10.3. Không cho thao tác ghi chỉ vì route có action=delete

Một deep link kiểu “mở biên bản và xóa ngay” không an toàn nếu app thực hiện xóa chỉ vì có parameter **action=delete**. Các tác vụ có hậu quả cần xác thực, kiểm tra quyền và xác nhận phù hợp với UX/chính sách. Route nên **đưa người dùng vào ngữ cảnh**, còn thao tác ghi cần được thực hiện qua use case rõ ràng, không vì việc mở màn hình hoặc recomposition.

### 10.4. Xử lý ID không hợp lệ thân thiện nhưng kín đáo

Với dữ liệu nhạy cảm, trả lời **NotFound** và **AccessDenied** cho người dùng có thể được thiết kế theo chính sách bảo mật để tránh tiết lộ sự tồn tại của một thực thể. Bên trong hệ thống, vẫn cần mã lỗi đủ rõ để debug và giám sát. Không hiển thị raw SQL exception, endpoint nội bộ hoặc nội dung server response chứa chi tiết riêng tư.

### 10.5. Deep link đến bản ghi chưa được cache

Khi thiết bị offline, một link tới ID hợp lệ nhưng chưa được tải trước không thể tự tạo nội dung. UI nên hiển thị **“Chưa có bản sao ngoại tuyến”** với nút thử lại/kết nối mạng, khác với **“Biên bản đã bị xóa”**. Không cho phép chỉnh sửa một object giả rồi báo đã lưu nếu repository không có hợp đồng tạo bản nháp mới có ID tách biệt.

## 11. Ứng dụng đa nền tảng: bridge nên truyền ID, không truyền instance native

Flutter, React Native, Kotlin Multiplatform và các giải pháp hybrid vẫn phải tuân thủ Android/iOS khi mở deep link, xin quyền, lưu tệp, khởi động lại và chạy background work.

| Công nghệ | Điều hướng ở tầng UI | Hợp đồng với native/data layer nên có |
| --- | --- | --- |
| **Flutter** | Navigator/go_router hoặc cơ chế route khác theo project. | Truyền reportId dạng String/primitive qua platform channel; phần native trả dữ liệu hoặc kết quả theo hợp đồng, không giữ instance Activity dưới dạng route object. |
| **React Native** | Navigation library/route params của ứng dụng. | Params ưu tiên ID và giá trị serializable nhỏ; native module giải quyết nguồn dữ liệu và quyền khi cần. |
| **Kotlin Multiplatform** | Navigation có thể nằm riêng ở SwiftUI/Compose hoặc chia sẻ tùy kiến trúc. | Shared repository dùng local/server IDs ổn định; host UI quản lý back stack/scene theo nền tảng. |
| **Hybrid/WebView** | URL, routing JavaScript và native shell. | URL/bridge chỉ mang locator và intent được validate; tránh đưa token/ảnh vào query string hay dựa vào web runtime đang sống. |

Khi một native event tới **trước khi Dart/JavaScript bridge sẵn sàng**, không nên tin rằng sự kiện sẽ tự được phát lại. Nếu event đại diện cho dữ liệu quan trọng như “R-101 đã đồng bộ”, hãy **ghi trạng thái trong repository** và để màn hình đọc lại khi được tạo. Route ID là hợp đồng nhỏ phù hợp qua biên giới ngôn ngữ và process hơn một object có lifetime riêng ở từng runtime.

Không kết luận framework nào “tự động phục hồi tốt hơn” chỉ vì có serialization route. Cần kiểm tra **lifecycle, nền tảng, dữ liệu bền vững, back stack và cách xử lý deep link** trong cấu hình dự án thật.

## 12. Chẩn đoán lỗi điều hướng và dữ liệu sau khôi phục

Khi nhận báo cáo “mở một biên bản nhưng ra biên bản khác”, “app khởi động lại thì màn hình trắng”, hoặc “bấm thông báo không tới đúng chỗ”, đừng vội thêm state toàn cục. Trước hết hãy kiểm tra **chuỗi giá trị ID đi qua từng tầng**.

### 12.1. Quy trình điều tra theo ranh giới

~~~mermaid
flowchart TD
    START["Lỗi màn hình chi tiết"] --> ARG{"Route nhận đúng ID?"}
    ARG -->|Không| NAV["Kiểm tra nguồn ID, encode/decode, args, back stack"]
    ARG -->|Có| OWNER{"VM đúng owner và ID?"}
    OWNER -->|Không| VM["Kiểm tra SavedStateHandle, scope, graph"]
    OWNER -->|Có| REPO{"Repository có dữ liệu?"}
    REPO -->|Không| DB["Kiểm tra local/server mapping, quyền, offline"]
    REPO -->|Có| STATE{"UI state đúng?"}
    STATE -->|Không| FLOW["Kiểm tra Flow, race, version, lifecycle"]
    STATE -->|Có| VIEW["Kiểm tra render, navigation, accessibility"]
    NAV --> CHECK["Kiểm thử hồi quy"]
    VM --> CHECK
    DB --> CHECK
    FLOW --> CHECK
    VIEW --> CHECK
~~~

Với mỗi bước, ghi rõ **kỳ vọng và thực tế**. Một event có ID đúng tại màn hình danh sách không có nghĩa argument đã được encode và giải mã đúng ở destination. Một ViewModel có ID đúng cũng không chứng minh repository đang truy vấn đúng database/tenant.

### 12.2. Những lỗi đặc trưng của object navigation

| Triệu chứng | Khả năng cần điều tra | Bước xác minh |
| --- | --- | --- |
| App crash khi mở chi tiết có ảnh lớn. | Payload Bundle/Intent quá lớn, Parcelable/Serializable không phù hợp. | Đọc exception stack, kích thước dữ liệu truyền, thay ảnh bằng ID. |
| Mở lại app sau process death, detail không có Report. | Đối tượng chỉ nằm trong singleton/RAM, route không có ID. | Tạo tình huống tiến trình bị thu hồi; xác minh args và repository còn dữ liệu. |
| Thẻ R-101 mở ra R-102 sau reorder. | Dùng vị trí/index thay vì ID ổn định. | Log ID tại click, tại route, tại repository. |
| Detail hiện thông tin cũ sau khi biên bản được sửa. | Truyền snapshot object, không quan sát nguồn dữ liệu. | So bản ghi repository với state đang render. |
| Một deep link lỗi với ID có dấu gạch chéo. | Nối route thô, thiếu URI encoding hoặc pattern mơ hồ. | Test ID chứa ký tự đặc biệt và round-trip encode/decode. |
| Bấm thông báo khi app đã chạy lại tạo hai detail. | Router xử lý cùng intent nhiều lần, hoặc thiếu chính sách stack. | Log intent ID, navigation event ID, destination hiện tại. |
| Xoay máy làm detail tải hai request. | ViewModel tạo sai owner, API gọi trong Composable body/onStart hoặc effect chạy lại. | Log ViewModel instance, requestID và điểm gọi fetch. |
| Detail hiển thị “Không tồn tại” khi offline. | Trộn **không cache local** với **404 server**. | Kiểm tra network và nguồn dữ liệu khẳng định NotFound. |
| Biên bản vừa được server cấp ID bỗng biến mất. | UI đổi từ localId sang serverId nhưng repository chưa ánh xạ. | Xem key local, mapping remote và route trước/sau sync. |
| Người dùng A thấy biên bản của người dùng B. | Lookup theo ID mà không kiểm tra tenant/authorization/cache isolation. | Kiểm thử account switch, server object-level permissions. |

### 12.3. Ghi log đủ để truy ngược, không lộ dữ liệu

Ví dụ log giả định:

~~~text
10:15:00.101 source=list-click route=ReportDetail localId=local-R101
10:15:00.110 destination=detail args.localId=local-R101
10:15:00.114 viewModelOwner=entry-42 localId=local-R101
10:15:00.123 repository lookup localId=local-R101 result=CACHED
10:15:00.125 uiState=CONTENT revision=2 syncState=QUEUED
~~~

Nếu dòng **destination args.localId** khác dòng click, hướng điều tra là route/encoding. Nếu hai dòng đầu đúng nhưng repository trả sai tenant, hướng điều tra là data layer/quyền. Nếu repository đúng nhưng UI hiện bản cũ, kiểm tra observation, screen state hoặc response cũ ghi đè.

**Đừng log token, ảnh, ghi chú riêng tư, tọa độ hoặc deep link đầy đủ có thông tin nhạy cảm.** Khi cần tương quan, có thể dùng mã request/event không nhạy cảm, ID thử nghiệm hoặc giá trị được ẩn theo chính sách.

### 12.4. Tái tạo sự cố process death đúng cách

**Activity recreation không phải process death.** Thử xoay máy hoặc gọi ActivityScenario.recreate() giúp kiểm tra một phần saved state và ViewModel scope, nhưng không chứng minh đường khởi tạo từ tiến trình mới.

Một quy trình thử Android:

1. Ghi một bản ghi test vào repository và xác nhận commit.
2. Điều hướng tới **ReportDetail(localId)**; ghi localId, ViewModel owner và PID.
3. Đưa ứng dụng về nền; trong môi trường phát triển, dùng phương pháp tạo tình huống hệ thống kết thúc tiến trình khi có thể (chẳng hạn lệnh **am kill** với app đủ điều kiện), xác minh PID đã thay đổi.
4. Khởi động lại theo đường kiểm thử (launcher/Recents/deep link), quan sát route/args nào thực sự được khôi phục.
5. Nếu được khôi phục tới detail, xác minh màn hình **tải lại theo ID** và hiển thị bản ghi đã commit, không cần singleton cũ.
6. Nếu back stack không được khôi phục trong điều kiện cụ thể, xác minh app vẫn mở một entry point hợp lệ và không mất dữ liệu bền vững.

**Không dùng force stop như từ đồng nghĩa của OS process death**: trạng thái bị force stop có các quy tắc riêng về việc khởi chạy/scheduling. Cũng không dùng “Don't keep activities” như bằng chứng mọi dữ liệu RAM của tiến trình đã mất.

### 12.5. iOS: trạng thái scene không đồng nghĩa object còn tồn tại

Với SwiftUI/UIKit, kiểm tra **scene nào nhận URL/user activity**, ID được đưa vào stack nào và repository đọc dữ liệu ở đâu. Trên iPad nhiều cửa sổ, một scene có thể mở R-101 trong khi scene khác mở R-102; trạng thái được chọn phải **riêng từng scene**, còn dữ liệu chung có thể được cập nhật qua cùng storage/repository.

Khi hệ thống ngắt scene hoặc kết thúc app, không giả định instance UIViewController/SwiftUI View cũ vẫn tồn tại. Một state khôi phục nhỏ như **selectedReportID** có thể đủ để tái tạo đúng ngữ cảnh, nhưng việc thực sự hiển thị phụ thuộc cả **quyền, cache và dữ liệu nguồn**.

## 13. Kiểm thử hợp đồng ID và khôi phục

Một thiết kế “truyền ID” chỉ đạt mục đích khi được thử trên **nhiều nguồn điều hướng** và **nhiều tình huống dữ liệu**. Một unit test xem route class có thể được khởi tạo không là chưa đủ.

### 13.1. Các lớp kiểm thử

| Lớp | Những điều có thể xác minh | Không tự chứng minh |
| --- | --- | --- |
| **Unit test route validation/codec** | ID format, encode/decode, optional tab, xử lý null/rỗng, mapping route. | Back stack thật hoặc dữ liệu server. |
| **ViewModel test với fake repository** | Đọc ID đúng từ saved args; trạng thái loading/content/not cached/denied/error. | API deep link của Android/iOS đã được hệ điều hành mở đúng. |
| **Navigation integration/UI test** | Bấm row đúng ID, stack, pop, singleTop theo chính sách, khôi phục màn hình. | Dữ liệu ngoài đời bền vững qua mọi kiểu kill. |
| **Room/data test** | Local ID bất biến, mapping server ID, transaction, observe entity, account isolation. | Người dùng thật có thể mở URL của domain nếu App Links chưa được cấu hình. |
| **Device/backend test** | Deep link lạnh, permission, offline, process recreation, retry/idempotency. | Mọi thiết bị hoặc mọi tình huống hệ điều hành nếu chỉ thử một cấu hình. |

### 13.2. Unit test validation cho ID

Giả sử sản phẩm quy định **localId** có dạng UUID chuẩn, có thể tách kiểm tra cú pháp khỏi Navigation:

~~~kotlin
fun parseLocalId(raw: String): UUID? {
    return try {
        UUID.fromString(raw)
    } catch (_: IllegalArgumentException) {
        null
    }
}
~~~

Kiểm thử:

~~~kotlin
class LocalIdTest {
    @Test
    fun validUuidCanBeParsed() {
        val id = "123e4567-e89b-12d3-a456-426614174000"
        assertNotNull(parseLocalId(id))
    }

    @Test
    fun malformedIdIsRejected() {
        assertNull(parseLocalId("../../private"))
    }
}
~~~

**Điều kiện:** dự án có JUnit, java.util.UUID và các import tương ứng. Đây là **quy tắc minh họa**, không áp dụng trực tiếp cho các ID nghiệp vụ R-101 hoặc local-R101 đang được dùng làm nhãn ở ví dụ khác. **Đừng tự chọn regex UUID nếu hợp đồng thực của hệ thống sử dụng kiểu ID khác**. Unit test cú pháp cũng không thay thế object-level authorization.

### 13.3. Test ViewModel không lệ thuộc object của màn hình trước

Một test nên:

1. Tạo SavedStateHandle/arguments chứa ID hợp lệ cho detail.
2. Cung cấp fake repository ghi nhận ID được truy vấn.
3. Tạo ViewModel detail như một instance mới, không truyền Report object hay tham chiếu Activity.
4. Phát dữ liệu R-101 từ fake repository, xác minh UI state là Content R-101.
5. Giả lập dữ liệu biến mất, quyền bị từ chối, hoặc không có cache khi offline; xác minh state tương ứng.
6. Kiểm tra khi ID đổi hoặc back stack tạo entry khác, kết quả R-101 không ghi đè màn hình R-102.

Test có thể dùng coroutine test dispatcher và StateFlow phù hợp, tránh sleep chờ kết quả. Với typed route và SavedStateHandle.toRoute, cần dùng cách tạo saved state tương thích Navigation/serialization của dự án; không tự giả rằng một Map String tùy tiện luôn mô phỏng chính xác cơ chế toRoute.

### 13.4. Ma trận kiểm thử Android/iOS

| Mã | Tình huống | Thao tác chính | Kết quả kỳ vọng |
| --- | --- | --- | --- |
| **N01** | Mở từ danh sách. | Bấm row R-101. | Destination nhận R-101, repository tải đúng bản ghi. |
| **N02** | Danh sách đổi thứ tự. | Lọc/sắp xếp/chèn row rồi bấm R-101. | Mở R-101, không dùng vị trí cũ. |
| **N03** | Navigation có ID chứa ký tự đặc biệt. | Dùng ID test theo hợp đồng có dấu cách, / hoặc ?. | Encode/decode đúng một lần; không làm sai cấu trúc route. |
| **N04** | Thiếu ID hoặc ID không hợp lệ. | Mở intent/route lỗi. | UI từ chối có kiểm soát, không crash hoặc truy vấn tùy tiện. |
| **N05** | Configuration change. | Xoay máy khi detail mở. | Khôi phục ID và hiển thị dữ liệu; không cần singleton object cũ. |
| **N06** | Fragment view bị tạo lại. | Đi khỏi/đến Fragment hoặc recreate view. | Binding đúng lifecycle, collector không gửi tác vụ trùng. |
| **N07** | OS process recreation. | App vào nền, tạo điều kiện PID thay đổi, khởi động lại. | Dữ liệu đã commit vẫn đọc được; route được khôi phục nếu cơ chế hỗ trợ. |
| **N08** | Deep link khi app chưa chạy. | Mở link tới R-101. | Đăng nhập/kiểm quyền nếu cần rồi mở đúng dữ liệu. |
| **N09** | Deep link khi app đang có stack. | Mở R-102 từ link. | Back stack theo UX, không mở hai detail ngoài dự kiến. |
| **N10** | Offline không có cache. | Mở ID hợp lệ nhưng chưa đồng bộ về máy. | Hiện NotCached/Retry; không kết luận 404 thiếu bằng chứng. |
| **N11** | Entity bị xóa/không còn quyền. | Xóa hoặc thu hồi truy cập từ nguồn dữ liệu. | UI phản ánh NotFound/AccessDenied và không giữ content cũ không hợp lệ. |
| **N12** | Draft offline được sync. | Mở localId, sau đó server cấp serverId. | Route vẫn mở entity đó; mapping không tạo bản ghi trùng. |
| **N13** | Response đến muộn. | Mở R-101 rồi chuyển R-102, cho response cũ về. | Không hiển thị R-101 trên màn hình R-102. |
| **N14** | Upload retry. | Server xử lý nhưng response timeout. | RequestId ổn định, server không tạo biên bản trùng. |
| **N15** | Đổi tài khoản/tenant. | Đăng xuất A, đăng nhập B, mở ID của A. | Không xem được cache/dữ liệu của A nếu không có quyền. |
| **N16** | iPad nhiều scene. | A mở R-101, B mở R-102. | Điều hướng từng scene riêng; repository chung nhất quán. |
| **N17** | Flutter/RN bridge chưa sẵn sàng. | Đến link/event khi runtime UI mới khởi động. | ID/intent được xử lý đúng vòng đời, dữ liệu quan trọng đọc lại từ repository. |

**N07 không thể tuyên bố PASS chỉ vì gọi ActivityScenario.recreate().** N14 cần xác minh phía server hoặc mock server có idempotency; nhìn thấy trạng thái “Đã đồng bộ” do UI giả lập là chưa đủ.

### 13.5. Mẫu báo cáo lỗi có thể tái hiện

~~~text
Mã: NAV-017
Môi trường: Android/iOS + phiên bản OS, build, thiết bị
Nguồn điều hướng: list / link / notification / restoration
ID đầu vào: ID test không nhạy cảm
ID sau parse: ...
Destination và back stack: ...
Repository result: Cached / NotCached / NotFound / Denied / Error
Điều kiện mạng: online/offline, response nếu có
Trạng thái thực: ...
Trạng thái kỳ vọng: ...
Bằng chứng: log đã ẩn nhạy cảm, UI test, DB snapshot phù hợp
~~~

Một báo cáo rõ ID ở **đầu vào → route → ViewModel → repository** thường giúp tìm nguyên nhân nhanh hơn nhiều so với mô tả “mở sai màn hình”, nhất là khi deep link, process recreation và nhiều cửa sổ cùng tồn tại.

## 14. Bài thực hành: mở và khôi phục biên bản ngoại tuyến

**Tình huống giả định:** Nhóm phát triển ứng dụng FieldNotes cho Android và iOS. Một kỹ thuật viên tạo biên bản kiểm tra van có **mã hiển thị R-101** khi thiết bị đang offline. Repository tạo bản nháp với **localId = local-R101**, không có serverId, **revision = 1**, trạng thái **QUEUED** và một ảnh có **photoId = P-01** đã được sao chép vào vùng lưu trữ bền vững của ứng dụng. Khi mạng trở lại và server xác nhận, server gán **serverId = srv-501**. Các chuỗi này là **mã giả định trong bài tập**, không phải định dạng ID bắt buộc của Android/iOS.

Người dùng có thể mở biên bản từ màn hình danh sách, từ một liên kết có serverId sau khi đồng bộ, hoặc từ notification. Khi Activity được tái tạo, app cần hiển thị lại dữ liệu đã commit. Một request đồng bộ revision 1 có thể hoàn tất sau khi kỹ thuật viên đã tạo revision 2; trạng thái đồng bộ không được đánh dấu sai.

### 14.1. Nhiệm vụ A — Thiết kế hợp đồng điều hướng

Định nghĩa các đích và argument:

| Đích | Argument tối thiểu | Không được dùng làm argument |
| --- | --- | --- |
| **ReportList** | Bộ lọc nhỏ nếu nó thực sự thuộc route; có thể không cần argument. | Toàn bộ List<Report> và ảnh của mọi hàng. |
| **ReportDetail** | localId hoặc locator được định nghĩa rõ (serverId nếu từ link cần resolve). | ReportEntity, repository instance, bitmap, token. |
| **PhotoDetail** | reportId + photoId; repository đọc URI/tệp. | Dữ liệu bytes của ảnh hoặc open stream. |
| **ReportEditor** | ID draft đã lưu, hoặc mode tạo mới có quy trình tạo ID một lần. | Đối tượng EditText/UIView đang sống, hàm callback serialize vào back stack. |

Giải thích vì sao **mã hiển thị R-101**, **localId local-R101** và **serverId srv-501** không được tùy tiện thay cho nhau. Chỉ rõ nơi thực hiện mapping ID và chính sách khi chỉ có serverId từ deep link nhưng đang offline.

### 14.2. Nhiệm vụ B — Viết navigation Android

**Hướng 1: Navigation Compose với typed route**. Viết:

1. **ReportListRoute**, **ReportDetailRoute(localId)** và **ReportPhotoRoute(localId, photoId)**.
2. Một composable list chỉ phát **onOpenReport(localId)**, caller gọi navController.navigate.
3. Detail ViewModel đọc argument từ **SavedStateHandle**, truy vấn repository và tạo **Loading/Content/NotCached/NotFound/AccessDenied**.
4. Khi người dùng xoay màn hình, xác minh route vẫn chứa localId đúng trong trường hợp được Android hỗ trợ khôi phục.

**Hướng 2: Navigation Fragment + Safe Args**. Định nghĩa argument string localId trong navigation graph, tạo action tương ứng, lấy args ở detail Fragment và quan sát ViewModel qua **viewLifecycleOwner**.

Chọn một hướng để triển khai đầy đủ; có thể phác thảo hướng còn lại để đối chiếu. Không cần vừa dùng Compose vừa dùng Fragment chỉ để đáp ứng bài tập.

### 14.3. Nhiệm vụ C — Phục hồi và nguồn dữ liệu

Với dữ liệu giả định, làm rõ ba mốc:

~~~text
T0: offline
  localId=local-R101
  serverId=null
  revision=1
  syncState=QUEUED

T1: server xác nhận revision 1
  localId=local-R101
  serverId=srv-501
  revision=1
  syncState=SYNCED

T2: người dùng sửa nội dung và lưu revision 2
  localId=local-R101
  serverId=srv-501
  revision=2
  syncState=QUEUED
~~~

Hãy trả lời:

1. Route detail đang mở cần đổi từ **local-R101** sang **srv-501** tại T1 không? Vì sao?
2. Một response xác nhận **revision 1** đến muộn ở T2 có được đánh dấu **revision 2 = SYNCED** không? Cần lưu thêm version/requestId nào?
3. Nếu local database không có bản ghi **srv-501** khi thiết bị đang offline, UI nên nói **NotFound** hay **NotCached**? Nêu điều kiện để kết luận.
4. Nếu kỹ thuật viên quay lại app sau khi Android đã kết thúc tiến trình, cần lấy ID từ đâu và dữ liệu ảnh P-01 từ đâu?

### 14.4. Nhiệm vụ D — Deep link và kiểm tra quyền

Thiết kế một đường mở từ URL minh họa:

~~~text
https://fieldnotes.example/reports/srv-501
~~~

Vẽ luồng **URL → parse serverId → xác thực phiên/người dùng/tenant → resolve localId hoặc tải dữ liệu → điều hướng → render**. Trả lời hai tình huống:

- Server trả **403** vì người dùng không được phép xem biên bản.
- Server chưa thể truy cập do offline, local database cũng không có bản sao.

Không giải quyết bằng cách đặt access token trong query parameter. Nêu nơi server phải kiểm tra object-level authorization và cách UI phản hồi an toàn.

### 14.5. Nhiệm vụ E — SwiftUI hoặc UIKit trên iOS

Nếu nhóm cũng phát triển bản iOS:

- Với **SwiftUI**, định nghĩa một route **Hashable/Codable** chỉ chứa ID, dùng NavigationStack để mở ReportDetailView. Mô tả state theo scene và nơi phục hồi ID nhỏ.
- Với **UIKit**, tạo ReportDetailViewController nhận reportID và repository qua initializer/coordinator; xác định cách tiếp nhận Universal Link và đưa ID tới đúng scene.
- Giải thích vì sao **UIImage, UIViewController và network task** không nên là dữ liệu khôi phục của back stack.

Không cần triển khai cả hai hướng. Nêu rõ những điểm do iOS lifecycle quyết định khác với Android.

### 14.6. Nhiệm vụ F — Kiểm thử bắt buộc

Lập tối thiểu **8 ca kiểm thử** từ N01–N17 ở mục 13, trong đó bắt buộc có:

1. Mở R-101 từ danh sách sau khi reorder.
2. ID rỗng/không hợp lệ hoặc URL cần encode.
3. Configuration change và việc detail tải lại theo ID.
4. Process recreation với bản ghi đã commit.
5. Deep link khi app khởi động lạnh.
6. Offline không có cache và quyền truy cập bị từ chối.
7. Đồng bộ đổi từ localId sang serverId mà route còn hợp lệ.
8. Response revision 1 đến muộn khi revision 2 đang pending.

Mỗi ca phải ghi **điều kiện đầu vào, thao tác, kết quả kỳ vọng, bằng chứng và trạng thái PASS/FAIL/NOT RUN**. Không tuyên bố đã kiểm chứng trên thiết bị thật hoặc backend thật nếu chỉ có unit test/fake repository.

### 14.7. Gợi ý tự đối chiếu

- **Đúng:** route mang localId hoặc serverId có contract rõ; repository ánh xạ serverId và giữ localId ổn định, không định tuyến theo index.
- **Đúng:** ViewModel đọc ID từ argument hợp lệ, quan sát dữ liệu và hiển thị Loading/Content/NotCached/Denied/Missing thay vì crash.
- **Đúng:** biên bản, ảnh P-01, requestId và sync state nằm trong storage; UI/back stack có thể bị hủy mà dữ liệu đã lưu vẫn còn.
- **Đúng:** phản hồi của revision 1 không được ghi đè revision 2; worker/server có idempotency.
- **Đúng:** deep link là locator; server kiểm tra quyền trên biên bản, UI không công khai dữ liệu khi chưa xác thực.
- **Sai:** navigation truyền ReportEntity lớn, Bitmap hoặc ViewModel instance; singleton currentReport được xem là state bền vững.
- **Sai:** nhận một state “Saved” rồi tự điều hướng mỗi lần Flow collector khởi động; không phân biệt status hiển thị và navigation command.
- **Thiếu bằng chứng:** chỉ nhìn UI hiển thị R-101 sau khi xoay rồi kết luận đã hỗ trợ process death; phải kiểm tra đường đi thật và dữ liệu đã commit.

## 15. Checklist áp dụng cho một luồng điều hướng thực tế

- [ ] Mỗi destination có hợp đồng **required/optional arguments** rõ, nhỏ và có thể kiểm chứng.
- [ ] Chỉ truyền **ID/locator** và các tùy chọn nhỏ; không truyền Bitmap, connection, token hoặc object nghiệp vụ lớn.
- [ ] ID không phải index, adapterPosition, object identity hoặc ID được tạo lại khi recompose.
- [ ] Màn hình detail truy vấn repository bằng ID, không phụ thuộc object còn sống ở màn hình nguồn.
- [ ] Dữ liệu business có **single source of truth** và có thể được nạp lại sau tạo tiến trình mới.
- [ ] State điều hướng, state màn hình và dữ liệu nghiệp vụ được quản lý ở **ba phạm vi đúng**.
- [ ] ViewModel/Fragment/SwiftUI screen sở hữu state theo đúng back-stack entry, navigation graph hoặc scene.
- [ ] Đã xử lý **Loading, NotCached, NotFound, AccessDenied và Error** theo nguồn dữ liệu có thẩm quyền.
- [ ] Có chính sách **local ID ↔ server ID** cho bản nháp offline và đồng bộ.
- [ ] Thông tin version/requestId tránh việc response cũ ghi đè bản mới hoặc retry tạo bản ghi trùng.
- [ ] Deep link và notification dùng cùng route contract, được parse/encode/validate đúng.
- [ ] URL không mang token, ảnh, ghi chú hoặc thông tin nhạy cảm không cần thiết.
- [ ] Client và server kiểm tra **authorization theo entity ID**, kể cả khi ID đoán được.
- [ ] Màn hình không crash khi object bị xóa, người dùng đổi tài khoản hoặc offline không có cache.
- [ ] UI render state lặp không tự kích hoạt lệnh điều hướng/upload trùng.
- [ ] Công việc nền không phụ thuộc back stack; queue/ý định nghiệp vụ được lưu bền vững.
- [ ] Đã thử **reorder list, xoay máy, deep link lạnh, process recreation, offline và quyền bị từ chối**.
- [ ] Với iOS multi-scene hoặc Android multi-window, điều hướng riêng mỗi ngữ cảnh được giữ độc lập.
- [ ] Log/analytics không phát tán dữ liệu route nhạy cảm; có correlation ID tối thiểu để debug.
- [ ] Test được đánh dấu theo kết quả thực; không đánh đồng emulator/mock với thiết bị thật/backend thật.

## 16. Tài liệu tham khảo

Khi thực hiện trên dự án thật, đối chiếu API với **phiên bản AndroidX Navigation, Kotlin serialization, Android Gradle Plugin, SwiftUI, UIKit và OS tối thiểu**:

- [Android Developers – Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation) — NavHost, NavController và điều hướng theo cấu trúc Compose.
- [Android Developers – Type safety in Navigation](https://developer.android.com/guide/navigation/design/type-safety) — typed destination/route và serialization theo phiên bản Navigation phù hợp.
- [Android Developers – Pass data between destinations](https://developer.android.com/guide/navigation/use-graph/pass-data) — arguments nhỏ, lấy dữ liệu từ nguồn sự thật.
- [Android Developers – Navigation back stack](https://developer.android.com/guide/navigation/backstack) — hoạt động stack và quy tắc điều hướng.
- [Android Developers – SavedStateHandle](https://developer.android.com/topic/libraries/architecture/viewmodel/viewmodel-savedstate) và [Saving UI state](https://developer.android.com/topic/libraries/architecture/saving-states) — khôi phục giá trị nhỏ và giới hạn vòng đời.
- [Android Developers – Fragments](https://developer.android.com/guide/fragments) và [Fragment lifecycle](https://developer.android.com/guide/fragments/lifecycle) — lifecycle và viewLifecycleOwner.
- [Android Developers – Deep links](https://developer.android.com/training/app-links/deep-linking) và [Verify Android App Links](https://developer.android.com/training/app-links/verify-android-applinks) — xử lý URL/intent và xác minh liên kết.
- [Android Developers – Room](https://developer.android.com/training/data-storage/room) và [WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager) — dữ liệu offline và công việc có thể hoãn.
- [Apple Developer – NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack), [NavigationPath](https://developer.apple.com/documentation/swiftui/navigationpath) và [SceneStorage](https://developer.apple.com/documentation/swiftui/scenestorage) — đường điều hướng, trạng thái và khôi phục trong SwiftUI.
- [Apple Developer – UIViewController](https://developer.apple.com/documentation/uikit/uiviewcontroller) và [UIWindowScene](https://developer.apple.com/documentation/uikit/uiwindowscene) — quản lý màn hình/scene trong UIKit.
- [Apple Developer – Universal Links](https://developer.apple.com/ios/universal-links/) — mở nội dung ứng dụng qua liên kết HTTPS đã cấu hình.
- [OWASP API Security – Broken Object Level Authorization](https://owasp.org/API-Security/editions/2023/en/0xa1-broken-object-level-authorization/) — vì sao biết một object ID không đồng nghĩa có quyền truy cập object đó.

**Kết luận:** Route argument nên mang **danh tính của đích** chứ không gánh toàn bộ đối tượng cần hiển thị. Khi chuyển từ ReportList sang ReportDetail bằng **reportId/localId**, ứng dụng có thể tải lại dữ liệu từ repository, xử lý đúng vòng đời và khôi phục được nhiều tình huống mà không cần singleton giữ Report trong RAM. Điều đó vẫn phải đi cùng **local storage bền vững, ánh xạ ID, kiểm tra quyền, xử lý offline và test vòng đời**. Đây là nền tảng chung để xây navigation đáng tin trên Android, iOS và cả những ứng dụng chia sẻ giao diện đa nền tảng.
