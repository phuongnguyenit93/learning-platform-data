# Tránh điều hướng trùng khi event được nhận nhiều lần

Người dùng nhấn **Xem phiếu** một lần nhưng ứng dụng mở hai màn hình chi tiết giống nhau. Nhấn Back thì vẫn còn một màn hình chi tiết thứ hai. Hoặc sau khi xoay điện thoại, ứng dụng lại mở màn hình đăng nhập; khi quay về từ nền, cùng một thông báo đẩy đưa người dùng tới trang chi tiết nhiều lần. Những tình huống này thường bắt nguồn từ **một ý định điều hướng đã bị xử lý nhiều lần**.

Trong ứng dụng di động, cùng một ý định có thể đến qua nhiều đường: nhấn nút liên tiếp, hai collector cùng nhận event, Flow có replay, Activity/Fragment được tạo lại, callback đăng nhập hoàn thành được gọi lại, notification/deep link được đưa qua nhiều entry point, hoặc thao tác bất đồng bộ trả kết quả muộn. Nếu mỗi lần nhận đều gọi **navigate/push/append route** mà không có quy tắc, ngăn xếp điều hướng bị nhân bản, state không nhất quán và đôi khi một thao tác nghiệp vụ cũng bị chạy nhiều lần.

Bài thuộc chương **Điều hướng và trạng thái** của module **MOBILE_APPLICATION_DEVELOPMENT**, gắn với thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền, lưu trữ ngoại tuyến và tác vụ nền, cũng như đánh giá giải pháp đa nền tảng. Trọng tâm là **ngăn điều hướng trùng khi một event được nhận nhiều lần** trên Android Jetpack Navigation/Compose và iOS SwiftUI/UIKit, đồng thời phân biệt sự đúng đắn của UI với tính idempotent của nghiệp vụ.

> **Phạm vi kỹ thuật:** các ví dụ sử dụng những API phổ biến của AndroidX Lifecycle/Navigation, Jetpack Compose, SwiftUI và UIKit; cấu hình dependencies và deployment target tùy dự án. Mã minh họa cơ chế chống trùng, không thay thế router đầy đủ. Không được coi SharedFlow, Channel, NavigationStack, launchSingleTop hay debounce là lời hứa “exactly once” cho mọi loại sự kiện.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Nhận diện các nguyên nhân khiến cùng một ý định điều hướng được xử lý lặp.
2. Phân biệt **state**, **event**, **navigation effect**, **route** và **business command**.
3. Định nghĩa **route identity**, **event ID**, **operation ID**, thời điểm được phép chuyển màn hình và ngữ nghĩa Back.
4. Chọn chiến lược phù hợp: chặn nhấn lặp, guard trạng thái, idempotent navigation, single-top, acknowledgement hoặc deduplication.
5. Thiết kế collector Android bằng StateFlow/SharedFlow và lifecycle-aware collection mà không giả định event luôn chỉ đến một lần.
6. Dùng **NavController** và **Navigation Compose** với chính sách back stack rõ ràng.
7. Thiết kế SwiftUI **NavigationStack/path** và UIKit **UINavigationController** với bộ điều phối có quyền quyết định chuyển trang.
8. Xử lý push notification, deep link, kết quả đăng nhập, khôi phục phiên, nhiều cửa sổ và callback bất đồng bộ an toàn.
9. Kiểm thử duplicate deliveries, double taps, process recreation, navigation race và trường hợp người dùng cố ý mở cùng route lần nữa.

## 2. Định nghĩa lỗi điều hướng trùng

**Điều hướng trùng ngoài ý muốn** xảy ra khi nhiều lần xử lý của **một ý định logic** làm UI xuất hiện nhiều entry không cần thiết, thực hiện một chuyển trạng thái lặp hoặc gây sai ngữ nghĩa Back.

~~~text
Mong đợi:
  Danh sách -> Chi tiết phiếu A -> Back -> Danh sách

Lỗi:
  Danh sách -> Chi tiết A -> Chi tiết A -> Back -> Chi tiết A
~~~

Không phải mọi route giống nhau trong back stack đều là lỗi. Người dùng có thể chủ động mở A, sang B rồi từ B mở một phần liên quan quay lại A. Trong một số ứng dụng, nhiều entry cùng ID nhưng khác ngữ cảnh là hợp lệ. Vì vậy, **chống trùng phải dựa trên chính sách sản phẩm và identity của ý định**, không phải xóa mọi destination có tên giống nhau.

### 2.1. Ba lớp cần kiểm tra riêng

| Lớp | Ví dụ | Lỗi khi lặp | Hướng xử lý |
|---|---|---|---|
| **Nguồn tương tác** | Hai lần tap Save & Open | Có hai yêu cầu mở | Chặn khi đang xử lý hoặc phân biệt intent hợp lệ |
| **Điều hướng/UI** | Hai lời gọi navigate hoặc path.append | Hai entry trong back stack | Điều hướng idempotent, single-top, kiểm route hiện tại |
| **Nghiệp vụ** | Hai lệnh tạo phiếu vì callback chạy hai lần | Hai phiếu hoặc giao dịch | Idempotency key/transaction ở repository/server |

Một hệ thống có thể **không mở trùng màn hình** nhưng vẫn **tạo hai phiếu trên server**, hoặc ngược lại. Do đó, chỉ nhìn Back stack để đánh giá thành công là chưa đủ.

### 2.2. Mô hình ý định, hiệu ứng và kết quả

~~~mermaid
flowchart LR
    A["Nguồn event: Tap / Push / Deep link"] --> B["Chuẩn hóa thành NavigationIntent"]
    B --> C{"Router kiểm tra hợp lệ và chính sách"}
    C -- "Trùng hoặc không hợp lệ" --> D["Bỏ qua hoặc phản hồi"]
    C -- "Được phép" --> E["Thực hiện chuyển route"]
    E --> F["Back stack hoặc path mới"]
    F --> G["Ack và cập nhật state"]
    C --> H["Kiểm tra đăng nhập, quyền, dữ liệu"]
    H --> C
~~~

Sơ đồ nêu ý tưởng, không bắt buộc mọi ứng dụng xây class Router. Nhưng phải có **một nơi quyết định rõ** liệu intent cần chuyển route, thay vì để nhiều callback tự gọi navigate không phối hợp.

## 3. Những nguyên nhân phổ biến của duplicate navigation

### 3.1. Double tap hoặc thao tác lặp

Một nút vẫn nhận tap khi lần điều hướng đầu chưa đổi màn hình; hai callback cùng gọi navigate. Nút có animation chậm, thao tác kiểm tra đăng nhập bất đồng bộ, hoặc hai vùng chạm đè nhau làm lỗi dễ xảy ra.

~~~text
T0: nút Xem phiếu A đang enabled
T1: tap #1 -> gửi Open(A)
T2: tap #2 -> gửi Open(A) khi UI chưa đổi
T3: callback #1 -> navigate(A)
T4: callback #2 -> navigate(A)
~~~

**Debounce** có thể giảm tần suất, nhưng chỉ là một lớp cải thiện trải nghiệm. Nó không bảo đảm chống duplicate do event đến từ mạng, notification hoặc một collector khác sau vài giây.

### 3.2. Collector được tạo hoặc chạy hai lần

Một Activity/Fragment có thể đăng ký observer ở nhiều chỗ; Compose có thể tạo collector với vòng đời không phù hợp. Nếu mỗi collector đều gọi navigate khi nhận cùng một event, số chuyển trang nhân lên.

~~~text
Shared event Open(A)
       |
       +--> Collector trong Fragment -> navigate(A)
       |
       +--> Collector trong helper -> navigate(A)
~~~

Giải pháp: xác định **một navigation owner/consumer** cho mỗi UI scope, dọn collector đúng lifecycle và không đăng ký listener toàn cục lặp sau mỗi lần onCreate.

### 3.3. Event được replay hoặc state giữ giá trị cũ

**StateFlow** luôn giữ state mới nhất. Nếu đưa giá trị **navigateToDetails = A** vào StateFlow mà không có xử lý/ack, collector mới có thể thấy lại A sau recreation rồi gọi navigate thêm lần nữa.

Tương tự, **SharedFlow(replay = 1)** có thể phát lại event gần nhất cho subscriber mới. Đây là hành vi được cấu hình, không phải lỗi của Flow.

### 3.4. App chuyển nền, tạo lại hoặc khôi phục

Android Activity/Fragment có thể recreate do configuration change, iOS Scene/View có thể được dựng lại sau một tiến trình mới. Nếu logic trong **onCreate/onAppear/.task/scenePhase** tự gọi điều hướng mỗi khi màn hình xuất hiện, một route cũ có thể được thêm nhiều lần.

**Khôi phục route** thường là **dựng lại state của back stack**; không phải “nhận lại một lệnh navigate và append thêm”. Phải tách restoration khỏi tác vụ chuyển trang mới.

### 3.5. Event ngoài ứng dụng được đưa qua nhiều cửa

Một push notification có thể đi tới handler notification, URL mở app, scene connection hoặc deep link navigation theo luồng ứng dụng. Nếu mỗi handler tự mở route, cùng một thông báo có thể mở nhiều lần. Callback đến muộn sau đăng nhập cũng có thể gửi lại request mà luồng khác đã xử lý.

## 4. Phân biệt state, event, effect, route và command

| Khái niệm | Ví dụ | Đặc trưng |
|---|---|---|
| **Screen state** | Loading, danh sách phiếu, phiếu đã chọn | Có thể render/khôi phục nhiều lần; đọc lại không tự tạo side effect |
| **User intent** | OpenInspection(A), Back, RetrySave | Mô tả ý định từ người dùng hoặc nguồn ngoài |
| **Navigation effect** | Yêu cầu router mở chi tiết A | Có tác dụng thay đổi route/back stack; cần chính sách tiêu thụ |
| **Route/destination state** | Details(id=A) đang ở top | Biểu diễn UI hiện tại; phù hợp để so sánh và restore |
| **Business command** | CreateInspection(operationID=X) | Có tác dụng nghiệp vụ, cần idempotency riêng |
| **Event ID** | NOTIF-1001 hoặc UUID request | Nhận diện lần phát sinh logic của event |
| **Business item ID** | inspectionID=A | Nhận diện thực thể; có thể được mở nhiều lần hợp lệ |

### 4.1. State không nên tự biến thành effect ở mọi lần quan sát

Anti-pattern:

~~~kotlin
data class ScreenState(
    val navigateToDetailsId: String? = null,
)

// Mỗi collector mới đều thấy ID cũ và gọi navigate.
// Nếu không tiêu thụ, điều hướng có thể lặp.
~~~

Hai hướng thiết kế phù hợp:

1. **Route là state:** router sở hữu path/back stack; UI render theo route đó, không cần tiếp tục phát cùng command.
2. **Navigation request là effect có lifecycle:** có request ID, trạng thái pending/consumed và một owner thực hiện navigate rồi xác nhận. Nếu nhận lặp, router vẫn không thêm entry ngoài ý muốn.

### 4.2. Không có exactly-once tự động giữa các vòng đời

~~~text
Producer tạo request X
    |
    +-- UI chưa active: event có thể chưa được xử lý
    |
    +-- UI điều hướng xong nhưng chưa ack: có thể nhận lại X
    |
    +-- Ack xong nhưng process chết: state trong RAM mất
~~~

Không thể chỉ bằng Channel hay SharedFlow biến toàn bộ hành trình thành một giao dịch exactly-once bền vững. Với điều hướng, **idempotency ở router/back stack và acknowledgement theo hợp đồng** thường thiết thực hơn kỳ vọng event không bao giờ tới lần thứ hai.

## 5. Quyết định chính sách chống trùng trước khi viết mã

Câu hỏi đầu tiên không phải “debounce bao nhiêu ms?”, mà là **một lần mở như thế nào được tính là hợp lệ**.

### 5.1. Định nghĩa route identity

~~~text
Destination = InspectionDetails
Item ID     = A
Account ID  = user-1
Flow ID     = normal-browse
~~~

Một ví dụ đơn giản có thể coi **Details(A)** là cùng route dù đến từ list hay push. Sản phẩm khác cần phân biệt **Details(A, reviewMode)** và **Details(A, editMode)** vì quyền/stack semantics khác nhau. Hãy định nghĩa route equivalence trong thiết kế, không mặc định chỉ so string của màn hình.

### 5.2. Các chính sách thường gặp

| Chính sách | Khi hợp lý | Hành vi |
|---|---|---|
| **Ignore-if-current** | Nhấn “Mở phiếu A” khi đang xem A | Không thêm entry A mới lên top |
| **Single top** | Tab/destination không nên lặp liên tiếp | Tái sử dụng top entry phù hợp theo API |
| **Replace current** | Chuyển từ chờ sang kết quả, không muốn Back quay lại chờ | Thay thế hoặc pop + navigate có kiểm soát |
| **Pop to existing** | Trong back stack đã có route A và muốn quay về nó | Đưa A trở lại top; cân nhắc các entry bị loại |
| **Allow duplicate** | Người dùng cố ý tạo phiên so sánh/chỉnh sửa độc lập | Tạo entry mới với session/context ID riêng |
| **Dedupe-by-event-ID** | Push/callback cùng event logic giao nhiều lần | Một event ID có chính sách ack/TTL |
| **Disable while pending** | Tap lặp trước khi navigation hoàn tất | Không phát request mới cho cùng thao tác |

Có thể kết hợp: chặn hai tap, single top cho chi tiết, dedupe notification theo message ID và operation ID cho tạo phiếu.

### 5.3. Không xóa mọi entry có cùng tên

~~~text
List -> A -> B -> A
~~~

Nếu A được mở từ B để so sánh hoặc theo luồng liên kết hợp lệ, việc xóa mọi A có thể phá hành vi Back mong đợi. Chỉ dùng **popUpTo/popTo** khi sản phẩm muốn quay về entry đã có và hiểu rõ phần stack bị loại bỏ.

## 6. Event ID, route ID và operation ID khác nhau

Ví dụ cấu trúc trung lập nền tảng:

~~~text
NavigationIntent {
  eventID: "NOTIF-1001"
  source: "push"
  destination: "inspectionDetail"
  itemID: "A"
  accountContext: "user-1"
  createdAt: ...
}
~~~

**eventID không giống itemID**. Hai thông báo khác nhau có thể cùng mở phiếu A nhưng là hai ý định khác thời điểm. Cùng một thông báo NOTIF-1001 lại có thể được hệ thống chuyển qua hai callback. Dedupe theo eventID giúp nhận diện cùng ý định; guard top route giúp tránh push lại cùng destination đang hiển thị.

### 6.1. Cho phép hành động hợp lệ sau Back

Nếu user mở A, Back về danh sách, rồi chủ động mở lại A, đó là một ý định mới hợp lệ. Không được dùng một Set itemID “đã từng mở trong phiên” rồi từ chối mọi lần sau. Với dedupe eventID cần có vòng đời: ack, thời gian lưu, giới hạn kích thước và quy tắc cho phép mở lại.

### 6.2. Side effect nghiệp vụ cần ID riêng

Sau đăng nhập, app tạo phiếu từ biểu mẫu rồi điều hướng sang chi tiết. Nếu callback kết quả trả hai lần:

- Router không push hai entry Details(A).
- Repository/server không tạo hai phiếu: cần **operationID/idempotency key**, unique constraint hoặc transaction phù hợp.
- UI không suy rằng “đã lưu” chỉ vì màn hình chi tiết xuất hiện.

Navigation guard không thay idempotency của server, đặc biệt khi mạng ngắt sau lúc server đã xử lý nhưng app chưa nhận response.

## 7. Android: StateFlow/SharedFlow/Channel và lifecycle

### 7.1. StateFlow là trạng thái có thể đọc lại

~~~kotlin
data class InspectionUiState(
    val isLoading: Boolean = false,
    val selectedInspectionId: String? = null,
)
~~~

Collector mới nhận state hiện tại. Điều đó **tốt cho render**, nhưng nếu selectedInspectionId khác null mà UI gọi navigate mỗi lần nhận, app có thể mở chi tiết lại sau rotation. Trạng thái item đang được chọn không tự tương đương lệnh mở màn hình.

### 7.2. SharedFlow có replay và buffering riêng

~~~kotlin
// Chỉ minh họa cấu hình, không phải công thức chống trùng.
private val effects = MutableSharedFlow<NavigationEffect>(
    replay = 0,
    extraBufferCapacity = 1,
)
~~~

**replay = 0** không phát lại event cho subscriber mới, nhưng effect phát khi không có collector có thể **không được nhận**. **replay = 1** giúp subscriber mới nhận event gần nhất, nhưng cũng có thể xử lý lại navigation đã thực thi. Buffer/emit semantics phụ thuộc số subscriber và chế độ overflow. Không có cấu hình replay nào luôn đúng.

### 7.3. Channel không bảo đảm toàn bộ workflow

Một **Channel** có thể đưa effect tới một consumer, nhưng:

- Với nhiều consumer, phân phối có ngữ nghĩa riêng, không phải mỗi consumer đều nhận đủ.
- Nếu UI lấy event rồi bị hủy trước khi navigate, event có thể mất.
- Nếu navigate xong nhưng chưa ghi nhận consumed, producer có thể phát lại.
- Channel trong RAM không sống qua process death.

Nếu deep link quan trọng cần mở sau xác thực, hãy dùng một state/pending intent có identity được quản lý rõ thay vì coi Channel là kho tin cậy.

### 7.4. repeatOnLifecycle quản lý collector, không chống duplicate tự động

~~~kotlin
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.lifecycleScope
import androidx.lifecycle.repeatOnLifecycle
import kotlinx.coroutines.launch

lifecycleScope.launch {
    repeatOnLifecycle(Lifecycle.State.STARTED) {
        viewModel.navigationRequests.collect { request ->
            navigationCoordinator.handle(request)
        }
    }
}
~~~

Ví dụ giả định đã có viewModel, navigationRequests và coordinator. **repeatOnLifecycle** dừng/restart block khi lifecycle qua STARTED; bản thân nó **không làm effect đã tiêu thụ trở thành exactly once**. Với Fragment, collector tương tác với View/NavigationController nên gắn theo **viewLifecycleOwner.lifecycleScope** ở nơi thích hợp, không giữ tham chiếu View cũ sau onDestroyView.

## 8. Android: request pending và acknowledgement

### 8.1. State machine cho tap Open(A)

~~~text
IDLE
  |
  | Người dùng nhấn Open(A)
  v
NAVIGATION_PENDING(A, requestID=X)
  |
  | Router đã chấp nhận/áp dụng điều hướng
  v
ACKED(X) -> IDLE hoặc màn hình kế tiếp
~~~

Nếu người dùng nhấn Open(A) lần nữa khi X còn pending, ứng dụng bỏ qua. Nhưng nếu chặn bằng một Boolean chỉ nằm trong Composable con, flag có thể mất khi View bị dựng lại; dùng state holder/router có phạm vi đúng.

### 8.2. Kotlin ViewModel nắm request và xác nhận

~~~kotlin
import androidx.lifecycle.ViewModel
import kotlinx.coroutines.flow.MutableStateFlow
import kotlinx.coroutines.flow.StateFlow
import java.util.UUID

data class OpenInspectionRequest(
    val requestId: String,
    val inspectionId: String,
)

class InspectionListViewModel : ViewModel() {
    private val pending =
        MutableStateFlow<OpenInspectionRequest?>(null)

    val navigationRequest: StateFlow<OpenInspectionRequest?> =
        pending

    // Giả định tất cả UI callbacks đều chạy tuần tự trên Main thread.
    fun onOpenClicked(inspectionId: String) {
        if (pending.value != null) return

        pending.value = OpenInspectionRequest(
            requestId = UUID.randomUUID().toString(),
            inspectionId = inspectionId,
        )
    }

    fun acknowledge(requestId: String) {
        if (pending.value?.requestId == requestId) {
            pending.value = null
        }
    }
}
~~~

Trong mẫu đơn giản này, request thứ hai không được tạo khi request đầu vẫn pending. **Check-then-set không nguyên tử khi nhiều threads có thể gọi đồng thời**: nếu event đến từ nhiều coroutine/threads, phải tuần tự hóa trên Main dispatcher hoặc dùng Mutex/state transition nguyên tử. ViewModel trong RAM cũng không bảo đảm tồn tại qua process death; nếu cần giữ intent chờ xử lý sau đó, phải chọn cách persistence/saved state phù hợp.

### 8.3. Khi nào acknowledge?

**Ack khi router đã thực hiện hoặc nhận ra route mục tiêu đã đúng theo hợp đồng**. Nếu navigate thất bại vì route thiếu, quyền chưa sẵn hoặc lifecycle chưa an toàn, không nên xóa request rồi giả vờ thành công. Ngược lại, nếu navigate xong nhưng collector bị hủy trước ack, request có thể được nhận lại; router phải **idempotent theo route policy** để lần lặp không push thêm entry.

## 9. Android Navigation Compose và NavController

**NavController** sở hữu back stack của navigation graph. Thường tạo controller tại navigation host rồi **truyền callback** xuống màn hình, thay vì để mỗi row tạo NavController riêng.

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.navigation.compose.NavHost
import androidx.navigation.compose.composable
import androidx.navigation.compose.rememberNavController

@Composable
fun FieldNotesApp() {
    val navController = rememberNavController()

    NavHost(
        navController = navController,
        startDestination = "inspections",
    ) {
        composable("inspections") {
            InspectionListRoute(
                onOpenInspection = { id ->
                    navController.navigate("inspection/$id") {
                        launchSingleTop = true
                    }
                },
            )
        }

        composable("inspection/{id}") {
            InspectionDetailsRoute()
        }
    }
}
~~~

Đây là khung: **InspectionListRoute** và **InspectionDetailsRoute** cần được định nghĩa; ID truyền vào route string phải có dạng/encoding an toàn và destination phải kiểm tra argument. Nếu dữ liệu phức tạp hoặc nhạy cảm, ưu tiên truyền ID nhỏ và tải model trong destination, không nhét token hay cả đối tượng vào route.

### 9.1. launchSingleTop giải quyết một phần

**launchSingleTop = true** đề nghị Navigation không tạo thêm bản sao khi destination cần mở trùng với **top entry theo ngữ nghĩa Navigation**. Nó hữu ích nhưng:

- Không tự dọn mọi duplicate ở vị trí khác trong back stack.
- Không thay chính sách khi hai route cùng màn hình nhưng khác item ID.
- Không ngăn việc hai source khác nhau cùng gọi navigate nếu router không phối hợp.
- Không làm nghiệp vụ chỉ chạy một lần.
- Không quyết định hộ ứng dụng nên **pop về entry sẵn có** hay push entry mới.

Cần kết hợp single-top với **route identity**. Khi so sánh, route template **inspection/{id}** khác route cụ thể **inspection/A**; chỉ so tên destination mà bỏ qua argument có thể chặn nhầm mở B khi đang xem A.

### 9.2. popUpTo có ngữ nghĩa Back rõ ràng

~~~kotlin
navController.navigate("home") {
    popUpTo("login") {
        inclusive = true
    }
    launchSingleTop = true
}
~~~

Ví dụ dành cho flow xác thực muốn loại màn hình login khỏi stack khi về home. Hai route phải tồn tại trong graph. Không dùng popUpTo để “chữa mọi event trùng”: nó có thể làm mất entry, scroll state hoặc hành vi Back người dùng mong đợi. Các tùy chọn saveState/restoreState dành cho mục tiêu cụ thể như đa tab/đa back stack, không phải dedupe tổng quát.

### 9.3. Không gọi navigate trong thân Composable

~~~kotlin
@Composable
fun BadScreen(openDetails: Boolean, navController: NavController) {
    if (openDetails) {
        // Sai: recomposition có thể chạy lệnh này nhiều lần.
        navController.navigate("inspection/A")
    }
}
~~~

Body/render có thể được tính nhiều lần. Nếu cần phản ứng với request state có identity, dùng effect có key ổn định và một router kiểm chính sách điều hướng.

## 10. Compose: thực thi request bằng effect có identity

Mẫu ViewModel ở mục 8 giữ một request pending. UI cần một nơi duy nhất chuyển request này thành navigation effect rồi gọi acknowledge khi router đã chấp nhận yêu cầu.

### 10.1. LaunchedEffect với request ID ổn định

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.lifecycle.compose.collectAsStateWithLifecycle

@Composable
fun InspectionNavigationEffects(
    viewModel: InspectionListViewModel,
    navigateToInspection: (String) -> Boolean,
) {
    val request by viewModel.navigationRequest
        .collectAsStateWithLifecycle()

    LaunchedEffect(request?.requestId) {
        val current = request ?: return@LaunchedEffect

        // Coordinator trả true khi chuyển route thành công
        // hoặc destination đang đạt trạng thái mong muốn.
        val accepted = navigateToInspection(current.inspectionId)

        if (accepted) {
            viewModel.acknowledge(current.requestId)
        }
    }
}
~~~

**Giải thích và giới hạn:**

- **collectAsStateWithLifecycle** yêu cầu AndroidX Lifecycle Compose tương ứng. Nó quan sát state theo lifecycle nhưng không biến effect thành exactly once.
- **LaunchedEffect(request?.requestId)** gắn effect với ID ổn định; khi composition rời đi, coroutine có thể bị hủy. Không có guarantee request được thực hiện nếu màn hình chưa có thời gian xử lý.
- **navigateToInspection** là hợp đồng của coordinator: kiểm tra route, lifecycle, quyền và back stack. Đoạn này chưa triển khai coordinator.
- Chỉ ack khi điều hướng đã được chấp nhận hoặc router xác định đã ở đúng route; nếu điều hướng thất bại, cần trạng thái lỗi và đường retry thích hợp.
- Nếu navigate thành công nhưng UI bị hủy trước ack, request có thể xuất hiện lại. **Router phải idempotent**, không chỉ trông chờ LaunchedEffect.
- Nếu callback ném exception, triển khai thực phải xử lý có kiểm soát, không làm mất request âm thầm.
- Vùng check-then-set của ViewModel phải tuần tự hóa nếu event đến từ nhiều thread/coroutine.

Một câu hỏi quan trọng là **ViewModel thuộc scope nào**. Nếu navigation request có thể đến từ push ở mọi màn hình, không đặt toàn bộ trách nhiệm ở ViewModel của một row/destination có thể bị pop. Cần coordinator theo Activity/nav graph/scene phù hợp.

### 10.2. Router có policy kiểm thử được

~~~text
topRoute = Details(A), request = OpenDetails(A)
  => accepted=true, không push, có thể ack

topRoute = List, request = OpenDetails(A)
  => push Details(A), accepted=true, ack

topRoute = Details(A), request = OpenDetails(B)
  => mở B hoặc replace A theo policy, không chặn nhầm B

topRoute = Login, request = OpenDetails(A), chưa đăng nhập
  => giữ pending intent hoặc redirect auth; chưa ack Open(A)
~~~

Cần so **định danh của route cụ thể bao gồm argument**, không chỉ chuỗi template **inspection/{id}** của Navigation. Hai destination cùng template nhưng ID A/B là hai route khác nhau.

### 10.3. Callback trực tiếp cũng cần router

Đối với nút đơn giản trong cùng cây Compose, có thể truyền callback từ host thay vì tạo SharedFlow cho mọi tap:

~~~kotlin
@Composable
fun InspectionCard(
    itemId: String,
    onOpen: (String) -> Unit,
) {
    Button(onClick = { onOpen(itemId) }) {
        Text("Xem phiếu")
    }
}
~~~

Callback không tự chống double tap. Nơi xử lý callback phải quyết định **một lần chuyển route đang pending** hoặc **route đã đúng** thì có cần navigate nữa không.

## 11. Debounce, throttle và distinctUntilChanged không phải bảo đảm tổng quát

| Cơ chế | Ý nghĩa | Hợp lý với | Không tự bảo đảm |
|---|---|---|---|
| **Debounce** | Chờ khoảng yên lặng trước khi nhận event | Search query, input thay đổi liên tục | Dedupe push sau nhiều giây |
| **Throttle/click guard** | Giới hạn event trong cửa sổ thời gian | Tap lặp rất gần nhau | Khôi phục lifecycle/collector replay |
| **distinctUntilChanged** | Bỏ giá trị liên tiếp bằng nhau | State hoặc filter stream | Cho phép Back rồi cố ý mở lại A |
| **Single top** | Tránh thêm bản sao top entry phù hợp API | Tabs và destination cần một top | Loại mọi duplicate ở sâu trong stack |
| **Dedupe event ID** | Nhận diện cùng một event logic | Push, callback có message ID | Chặn hai event khác ID cùng route |
| **Ack + pending state** | Ghi nhận request đã được xử lý | Effect có thể bị nhận lặp | Exactly-once qua process death |
| **Idempotent route** | Nhận nhiều request mà state UI không sai | Mọi nguồn điều hướng quan trọng | Ngăn duplicate nghiệp vụ ở server |

### 11.1. Debounce có thể từ chối hành động hợp lệ

Người dùng mở A, Back về List rồi mở A lần nữa sau 1 giây. Một “khóa 2 giây” có thể chặn lần mở mới dù đó là ý định hợp lệ. Ngược lại, một notification được giao lại sau 15 giây vượt cửa sổ debounce và vẫn có thể push trùng.

Chính sách tốt hơn dùng **event identity + route identity + trạng thái xử lý**, còn throttle chỉ là lớp cải thiện trải nghiệm.

### 11.2. Guard cần được giải phóng khi thất bại

Nếu đặt **isNavigating = true** rồi không reset khi route invalid, user hủy transition hoặc kiểm tra quyền thất bại, nút sẽ kẹt vĩnh viễn.

~~~text
IDLE -> REQUESTED -> EXECUTING -> ACCEPTED/ACKED
                         |
                         +--> FAILED / RETRYABLE / CANCELLED
~~~

Phải có đường xử lý lỗi, timeout hợp lý, transition cancellation và thay đổi tài khoản. Với một intent quan trọng tới trong lúc transition, thiết kế có thể **queue** thay vì bỏ mà không phản hồi.

## 12. SwiftUI: NavigationStack và path là trạng thái điều hướng

**NavigationStack** có thể được điều khiển bằng **path** chứa những route có ID rõ ràng. Nếu mỗi event đều gọi **path.append(route)**, hai event giống nhau có thể tạo hai entry.

### 12.1. Coordinator với route typed

~~~swift
import SwiftUI

enum FieldRoute: Hashable {
    case inspection(String)
    case settings
}

@MainActor
final class FieldRouter: ObservableObject {
    @Published var path: [FieldRoute] = []

    // Chỉ dedupe trong vòng đời object ở RAM.
    private var handledEventIDs = Set<String>()

    func openInspection(
        id: String,
        eventID: String? = nil
    ) {
        if let eventID,
           handledEventIDs.contains(eventID) {
            return
        }

        let target = FieldRoute.inspection(id)
        if path.last != target {
            path.append(target)
        }

        if let eventID {
            handledEventIDs.insert(eventID)
        }
    }

    func goBack() {
        guard !path.isEmpty else { return }
        path.removeLast()
    }
}
~~~

**Chú ý:**

- Route **inspection(id)** là identity; không cất toàn bộ model hoặc token trong path.
- **@MainActor** tuần tự thao tác vào path/set trong một actor; mọi nguồn event phải được chuyển đúng actor.
- **path.last != target** ngăn append trùng liên tiếp, nhưng vẫn cho mở A sau khi đã Back khỏi A.
- **handledEventIDs** chỉ sống trong RAM, cần giới hạn số phần tử/TTL và xác định phạm vi tiêu thụ. Nếu muốn dedupe cùng push qua cold start, cần persistence theo chính sách phù hợp.
- Với một intent đang đòi xác thực, không đánh dấu consumed quá sớm; chỉ ack sau khi điều kiện hoàn tất hoặc chính sách xác định yêu cầu đã được xử lý.

### 12.2. Điều khiển NavigationStack bằng coordinator

~~~swift
import SwiftUI

struct FieldNotesRoot: View {
    @StateObject private var router = FieldRouter()

    var body: some View {
        NavigationStack(path: $router.path) {
            VStack(spacing: 16) {
                Text("Danh sách phiếu")

                Button("Mở phiếu A") {
                    router.openInspection(id: "A")
                }

                Button("Mở cài đặt") {
                    router.openSettings()
                }
            }
            .navigationDestination(for: FieldRoute.self) { route in
                switch route {
                case .inspection(let id):
                    Text("Chi tiết phiếu \(id)")
                case .settings:
                    Text("Cài đặt")
                }
            }
        }
    }
}
~~~

Để code trên được biên dịch, bổ sung phương thức vào FieldRouter:

~~~swift
@MainActor
extension FieldRouter {
    func openSettings() {
        if path.last != .settings {
            path.append(.settings)
        }
    }
}
~~~

Đây là ví dụ tổ chức path; màn hình Details thực phải đọc item theo ID từ repository, kiểm quyền và hiển thị các trạng thái loading/error. Không để từng View tự append path nếu sản phẩm cần phối hợp nhiều nguồn event; nên tập trung policy trong router.

### 12.3. onAppear/onChange không có nghĩa “một lần cho một event”

Anti-pattern:

~~~swift
struct BadLauncher: View {
    @State private var shouldOpen = true
    @State private var path: [FieldRoute] = []

    var body: some View {
        NavigationStack(path: $path) {
            Text("Danh sách")
                .onAppear {
                    if shouldOpen {
                        path.append(.inspection("A"))
                    }
                }
        }
    }
}
~~~

**onAppear** có thể chạy nhiều lần trong vòng đời View. Nếu muốn **khôi phục route**, hãy dựng lại path/state theo cơ chế restoration. Nếu muốn xử lý **pending intent**, chuyển intent có ID qua router rồi ack; đừng dùng Boolean sticky làm một lệnh append vĩnh viễn.

### 12.4. SwiftUI nhiều scene

Trên iPad, cùng app có thể mở nhiều scene/window. Mỗi scene có navigation path riêng nếu UI cần hai ngữ cảnh song song. Nếu dùng một singleton global path cho mọi scene, một deep link mở B ở cửa sổ này có thể ghi đè cửa sổ đang chỉnh A ở nơi khác.

Cần quyết định **scene nào nhận event**, trong khi repository/auth có thể được chia sẻ có kiểm soát. **@SceneStorage** phù hợp với một số route/ID nhỏ theo scene theo chính sách best-effort, không phải kho nghiệp vụ bền vững. Khi khôi phục một path đã có Details(A), router cần kiểm tra trước khi append lại Open(A).

## 13. UIKit: UINavigationController và coordinator

**UINavigationController** quản lý stack các UIViewController; hai lời gọi **pushViewController** liên tiếp có thể thêm hai instance của màn hình chi tiết.

### 13.1. Guard top controller và transition

~~~swift
import UIKit

final class InspectionDetailsController: UIViewController {
    let inspectionID: String

    init(inspectionID: String) {
        self.inspectionID = inspectionID
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) {
        return nil
    }
}

@MainActor
final class InspectionCoordinator: NSObject, UINavigationControllerDelegate {
    weak var navigationController: UINavigationController?
    private var isTransitioning = false

    func openInspection(id: String) {
        guard let nav = navigationController else { return }

        if let top = nav.topViewController as? InspectionDetailsController,
           top.inspectionID == id {
            return
        }

        guard !isTransitioning else {
            // App thực có thể giữ intent mới để xử lý sau didShow.
            return
        }

        let details = InspectionDetailsController(inspectionID: id)
        isTransitioning = true
        nav.pushViewController(details, animated: true)
    }

    func navigationController(
        _ navigationController: UINavigationController,
        didShow viewController: UIViewController,
        animated: Bool
    ) {
        isTransitioning = false
    }
}
~~~

Đoạn code là khung minh họa, cần:

- Gắn **navigationController.delegate** đúng coordinator, hoặc dùng cơ chế chuyển tiếp delegate nếu đã có thành phần khác sở hữu delegate; không ghi đè âm thầm.
- Xử lý interactive transition bị hủy, coordinator bị hủy và các nhánh không phát didShow như dự kiến theo thực tế ứng dụng.
- Khi **isTransitioning** đang true, một intent mới hợp lệ có thể cần được queue hoặc điều phối, không bỏ mãi mãi.
- Nếu top là A và request là A, xem đó là **đã đạt trạng thái mong muốn**; không push lại.
- Nếu top là A nhưng request là B, cần chọn push/replace/pop theo chính sách sản phẩm.
- Việc kiểm top không tự xử lý stack có A ở sâu bên dưới hoặc request đến khi chưa đăng nhập.

### 13.2. Ignore, pop, replace là ba hành vi khác nhau

~~~text
Stack: Root -> A -> B

Open(B), ignore-if-current:
  Root -> A -> B

Open(A), push new:
  Root -> A -> B -> A

Open(A), pop to existing:
  Root -> A

Logout, reset root:
  Login
~~~

Không có lựa chọn đúng cho mọi sản phẩm. Khi logout, để Back quay vào màn hình riêng tư có thể là lỗi bảo mật; với điều hướng bình thường, xóa toàn bộ history sẽ phá trải nghiệm. Chính sách cần được nêu rõ trước khi viết coordinator.

## 14. Deep link và push notification: một cổng điều hướng thống nhất

Notification và deep link dễ gây duplicate vì entry points khác nhau tùy app đang foreground, background, cold start hay có nhiều scene.

### 14.1. Chuẩn hóa mọi nguồn thành NavigationIntent

~~~mermaid
flowchart TD
    A["Android intent / iOS openURL"] --> D["DeepLinkParser"]
    B["Push tap callback"] --> E["NotificationMapper"]
    C["UI tap / Login result"] --> F["ActionMapper"]
    D --> G["NavigationIntent"]
    E --> G
    F --> G
    G --> H["Kiểm eventID / route / auth / quyền"]
    H --> I{"Cần thay đổi stack?"}
    I -- "Không" --> J["Ack nếu đã đạt đích"]
    I -- "Có" --> K["Router thực hiện transition"]
    K --> J
~~~

Thay vì để Activity.onNewIntent, Fragment observer và notification receiver đều tự gọi navigate, đưa yêu cầu qua **một coordinator/pending intent queue** có owner và policy rõ.

### 14.2. Notification ID không phải item ID

~~~text
Notification event ID = PUSH-991
Target inspection ID = A
~~~

Nếu cùng PUSH-991 được xử lý bởi hai callback, dedupe theo PUSH-991. Nếu PUSH-992 cũng mở A trong lúc UI vẫn đang ở A, route guard có thể bỏ qua push mới. Nhưng nếu người dùng đã Back rồi chạm PUSH-992, đó có thể là ý định mới hợp lệ; đừng giữ một danh sách itemID “đã mở” vĩnh viễn.

### 14.3. Android intent và deep link

Tùy navigation/launch mode, Android deep link có thể đi qua **onCreate**, **onNewIntent**, handler của Navigation hoặc callback khác. Không nên vừa để Navigation tự xử lý cùng intent vừa có một observer khác gọi navigate mà không có giao thức phối hợp.

Kiểm tra scheme, host, URI path, arguments, tài khoản/quyền trước khi mở. Với onNewIntent cần đảm bảo pipeline đọc **intent mới**, không mãi đọc dữ liệu từ Intent cũ. Deep link có thể thay đổi task/back stack; không nên giả định nó có cùng ngữ nghĩa Back như người dùng nhấn một row nội bộ.

### 14.4. SwiftUI onOpenURL qua router

~~~swift
import SwiftUI
import Foundation

func inspectionID(from url: URL) -> String? {
    guard url.scheme == "fieldnotes",
          url.host == "inspection" else {
        return nil
    }

    guard let id = url.pathComponents.dropFirst().first,
          !id.isEmpty else {
        return nil
    }
    return id
}

struct DeepLinkRoot: View {
    @StateObject private var router = FieldRouter()

    var body: some View {
        NavigationStack(path: $router.path) {
            Text("Phiếu hiện trường")
                .navigationDestination(for: FieldRoute.self) { route in
                    switch route {
                    case .inspection(let id): Text("Phiếu \(id)")
                    case .settings: Text("Cài đặt")
                    }
                }
        }
        .onOpenURL { url in
            guard let id = inspectionID(from: url) else { return }
            router.openInspection(id: id)
        }
    }
}
~~~

Ví dụ parse custom scheme **fieldnotes://inspection/<ID>**. Triển khai thực cần validate UUID/ID đúng kiểu, URL encoding, quyền truy cập, account context và event ID khi nguồn có thể gửi lại. Custom URL scheme không chứng minh nguồn gọi đáng tin cậy; app khác cũng có thể yêu cầu mở một URL. Universal Links cần cấu hình association và vẫn phải kiểm quyền sau khi parse.

### 14.5. URL không thay nơi lưu dữ liệu thật

Route chỉ nên giữ ID/ngữ cảnh nhỏ; không nhét token, ảnh hoặc nội dung biên bản nhạy cảm vào URL. Màn hình chi tiết tải dữ liệu qua repository sau xác thực; nếu item đã bị xóa hoặc người dùng không còn quyền, hiển thị fallback an toàn. Không để một request deep link sai lặp vô hạn qua các callback lifecycle.

## 15. Điều hướng sau đăng nhập: không phát lại intent một cách vô hạn

Một kịch bản phổ biến:

1. Người dùng chưa đăng nhập, chạm notification mở phiếu A.
2. App chuyển sang màn hình Login.
3. Login thành công, callback từ SDK hoặc state xác thực phát kết quả.
4. App muốn mở Details(A) đúng một lần.

Nếu vừa có observer trạng thái **isLoggedIn = true** vừa có callback **onLoginSuccess** đều gọi navigate("A"), Details(A) có thể được push hai lần. Khi Activity recreate hoặc SwiftUI View được dựng lại, state isLoggedIn vẫn true và có thể lại kích hoạt navigation.

### 15.1. Dùng pending destination và bước hoàn tất rõ ràng

~~~mermaid
stateDiagram-v2
    [*] --> Received
    Received --> NeedsAuth: Chưa đăng nhập
    Received --> Ready: Đã đăng nhập
    NeedsAuth --> Ready: Xác thực thành công
    NeedsAuth --> Cancelled: Người dùng hủy
    Ready --> Executing: Kiểm quyền và router sẵn sàng
    Executing --> Completed: Đích đã đạt và ack
    Executing --> Retryable: Chưa thể điều hướng
    Retryable --> Ready: Có điều kiện retry phù hợp
    Completed --> [*]
    Cancelled --> [*]
~~~

Pending intent giữ **eventID và target ID** xuyên qua bước đăng nhập. Khi login hoàn thành, **một coordinator** lấy intent còn pending và yêu cầu router mở destination. Nếu callback login phát lặp, coordinator vẫn nhìn cùng intent ID hoặc state Completed, nên không gửi lại lệnh push.

### 15.2. Không dùng Boolean đăng nhập làm lệnh điều hướng

Sai về ngữ nghĩa:

~~~text
if isLoggedIn:
    navigate(detailsA)
~~~

**isLoggedIn** là state lâu dài, có thể được quan sát lại khi app resumed. Thay vào đó:

~~~text
if authState becomes authenticated AND pendingIntent exists:
    validate pendingIntent
    ask router to navigate / establish desired route
    acknowledge pendingIntent when satisfied
~~~

Trạng thái authenticated còn phải kiểm tra **quyền xem phiếu A**. Đừng tự hiển thị chi tiết nhạy cảm chỉ vì một URL chứa ID hợp lệ.

### 15.3. Trường hợp người dùng hủy đăng nhập

Ứng dụng cần chính sách rõ: xóa pending intent và quay về màn hình phù hợp; hoặc giữ trong một khoảng thời gian có lý do để người dùng thử lại. Nếu không có quy tắc, mỗi lần mở app có thể hiện Login rồi chuyển sang Details(A) cũ dù người dùng đã hủy trước đó.

Khi logout hoặc đổi tài khoản, pending intent của tài khoản trước phải bị kiểm tra lại; không thể tự mở tài liệu của A dưới tài khoản B.

## 16. Vòng đời và khôi phục: không nhân bản state đã phục hồi

### 16.1. Android: configuration change

Khi Activity recreate, **NavHost/NavController** có cơ chế lưu/khôi phục back stack theo vòng đời thích hợp. Nếu trước recreation đang ở Details(A), app có thể dựng lại Details(A). Nếu một event Open(A) cũng đang được giữ trong StateFlow, collector mới có thể nhận lại.

Một đường đi đúng:

~~~text
1. Framework khôi phục nav back stack theo điều kiện.
2. Navigation coordinator xác định top route và arguments hiện tại.
3. Nếu pending event X yêu cầu Details(A) đã ở top:
     đánh dấu X đã đạt đích, không navigate lần nữa.
4. Nếu chưa ở A, kiểm tra quyền/intent rồi chuyển theo policy.
5. Không tự khởi động lại Save/Create chỉ vì route được restore.
~~~

Không cần đọc toàn bộ Activity state để tự push lại màn hình đã được NavController phục hồi. **State restoration** và **navigation command** là hai luồng khác nhau.

### 16.2. Android: process death khác rotation

ViewModel trong RAM có thể được giữ qua configuration recreation trong scope phù hợp nhưng **không sống qua process death**. Nếu một push dẫn tới phiếu A đã được xử lý và NavController restore lại Details(A), việc nhận lại cùng push sau tiến trình mới vẫn cần route guard.

Nếu intent phải tiếp tục sau đăng nhập hoặc sau process death, có thể lưu **ID/target nhỏ** bằng SavedStateHandle hoặc kho bền vững theo loại yêu cầu và chính sách sản phẩm. Saved state không phải cơ chế bảo đảm cho mọi cách người dùng đóng ứng dụng, nhất là force-stop/task removal. Với một notification quan trọng, app vẫn phải có đường vào dữ liệu từ danh sách/inbox, không biến event navigation thành kho duy nhất của công việc.

### 16.3. iOS: scene restoration và onOpenURL

Ở iOS, một scene có thể được khôi phục từ route/ID cũ; cùng lúc hệ thống gửi một URL mới. Cần chính sách ưu tiên:

- **Incoming URL/push tap mới** thường là ý định hiện tại của người dùng, có thể được ưu tiên so với route restore cũ.
- **Restoration** cho phép tiếp tục màn hình trước đó khi không có intent mới hoặc không có xung đột.
- Nếu scene đã ở đúng Details(A), event mới tương ứng A không nên append một Details(A) thứ hai khi chính sách single-top áp dụng.
- Nếu đang có biểu mẫu chưa lưu, trước khi rời route phải autosave hoặc hỏi người dùng theo yêu cầu.
- Nếu route khôi phục không còn quyền, không được dùng nó để vượt qua Login/authorization.

### 16.4. Nhiều cửa sổ: không dùng một path toàn cục sai phạm vi

Trên iPad, scene A có thể xem phiếu A còn scene B xem phiếu B. Một router singleton chứa **một** path cho cả ứng dụng có thể làm hai cửa sổ chuyển trang theo nhau ngoài ý muốn. Một thiết kế thường hợp lý là:

~~~text
Shared app services:
  auth, repository, event parser, operation dedupe

Per scene:
  navigation path/back stack
  scene route identity
  UI request consumer/coordinator

Routing policy:
  chỉ định scene nhận external intent hoặc tạo scene phù hợp
  kiểm route trong scene được chọn
~~~

Nếu event external đến hai scene theo hai callback, cần biết event đó được **giao cho scene nào** trước khi đánh dấu đã xử lý; không để cả hai scene đều push vì đều có cùng subscriber.

## 17. Race condition: hai event tới gần như đồng thời

Chặn trùng cần giải quyết **thứ tự quyết định**. Với thao tác bất đồng bộ:

~~~text
T1: callback A kiểm tra isNavigating == false
T2: callback B kiểm tra isNavigating == false
T3: callback A đặt isNavigating = true, navigate A
T4: callback B đặt isNavigating = true, navigate A
~~~

Nếu hai callback chạy trên các thread khác nhau, check-then-set không nguyên tử. Việc lưu Boolean trong View không đủ.

### 17.1. Tuần tự hóa quyết định

Các lựa chọn tùy nền tảng:

- **iOS SwiftUI/UIKit:** dùng coordinator bị cô lập bởi **MainActor**, mọi cập nhật path/controller thực hiện trên actor đó. Nếu có async check auth/quyền, cần xử lý việc một intent mới đến trong lúc **await** và tái kiểm route/state trước khi commit.
- **Android:** tuần tự xử lý navigation intents trên **Main dispatcher**, một actor/channel consumer phù hợp hoặc **Mutex** cho logic trạng thái. NavController phải được điều khiển theo ngữ cảnh lifecycle/UI thread được hỗ trợ.
- **Repository:** business operation dùng transaction/unique constraint/idempotency key, không chỉ dựa vào một biến cờ UI.
- **Cross-process:** state RAM không đồng bộ giữa process; nếu có yêu cầu độ bền cao, dựa trên nguồn dữ liệu bền vững và cơ chế phối hợp thực sự.

Một actor chỉ bảo đảm tuần tự truy cập theo isolation của actor, nhưng **có thể có interleaving ở các điểm await**. Vì thế cần xác định rõ thời điểm đặt pending/locked trước await và thời điểm tái kiểm route sau await.

### 17.2. Hai yêu cầu mở A và B liên tiếp

Không nên luôn giữ “đầu tiên thắng” nếu B là yêu cầu mới nhất hợp lệ.

| Tình huống | Chính sách hợp lý có thể chọn |
|---|---|
| Double tap cùng Open(A) | Chỉ một pending A |
| Push X mở A, push X bị giao lặp | Dedupe X |
| Người dùng chạm A rồi ngay lập tức chạm B | Tùy UX: B thay A hoặc queue B sau transition |
| Đang login vì A, nhận deep link B | Có thể ưu tiên B là intent mới nhất, hoặc hỏi người dùng |
| Đang Save(A), người dùng nhấn Back | Không bỏ dữ liệu nghiệp vụ; xác định save/exit policy |
| Event thứ hai tới khi transition chưa xong | Không tự push trong trạng thái controller không sẵn sàng; queue/drop có chủ đích |

Khi chọn **latest wins**, phải dọn pending cũ an toàn, không để callback A đến muộn thay thế B. Khi chọn **FIFO**, cần tránh tích lũy các event hết hạn, đặc biệt push lặp. Chính sách theo mức ưu tiên, TTL, source và account giúp hệ thống dễ dự đoán hơn.

### 17.3. Ack bị gián đoạn ở cửa sổ nào?

~~~text
Producer  -> Router nhận X
Router    -> Navigation thực hiện thành công
[UI bị hủy hoặc process chết]
Router    -> Chưa kịp ack X
Producer  -> Gửi lại X
~~~

Để tránh duplicate cần **idempotent route check**. Thứ tự ngược lại (ack trước navigate) lại có rủi ro **mất yêu cầu** nếu navigate không thực hiện được. Không có thứ tự đơn giản nào tạo exactly-once tự động trên mọi failure. Thiết kế thực tế chọn một cam kết có thể thực hiện: **at-least-once delivery + idempotent effect**, hoặc **at-most-once UI attempt** nếu chấp nhận bỏ lỡ một số intent không quan trọng.

### 17.4. Deduplication cache phải có giới hạn

Một Set eventID tăng vô hạn sẽ rò rỉ bộ nhớ. Với notification/deep link, xác định:

1. EventID có ổn định do producer cung cấp không?
2. Dedupe trong vòng đời scene, process hay xuyên app restart?
3. Giữ trong bao lâu, bao nhiêu ID, khi nào dọn?
4. Có cần phân vùng theo tài khoản/tenant không?
5. Nếu người dùng cố ý chạm lại notification sau một thời gian, nên mở route hay không?

Không tạo UUID mới **trong mỗi lần callback** nếu mục đích là nhận diện cùng event được phát lại: mỗi callback có ID mới sẽ làm dedupe theo eventID vô tác dụng. Với nguồn không có ID, có thể dùng route/nguồn/time window như một heuristic có giới hạn và ghi rõ không phải bảo đảm tuyệt đối.

## 18. Giải pháp đa nền tảng và những sai lầm thường gặp

### 18.1. Các nguyên tắc chia sẻ được

| Nguyên tắc | Android native | iOS native | Flutter/React Native |
|---|---|---|---|
| Route identity | Destination + arguments/typed route | Enum/typed route và path | Route key/params theo router của framework |
| Một navigation owner | NavController scoped theo host/graph | NavigationStack coordinator hoặc UINavigationController | Root navigator/router/coordinator phù hợp |
| Guard UI duplicate | launchSingleTop + route check + pending state | Kiểm top/path + transition state | Điều kiện định tuyến, stack policy của router |
| Event dedupe | ViewModel/coordinator + request ID | Coordinator/MainActor + event ID | State manager/router + event identity |
| Lifecycle | Activity/Fragment/Compose collectors | App/scene/view lifecycle | Framework lifecycle vẫn phụ thuộc OS |
| Dữ liệu bền vững | Repository/Room/file/outbox | Repository/DB/file/outbox | Plugin/native persistence phù hợp |

Chuyển sang Flutter hoặc React Native không làm biến mất các nguyên nhân duplicate: cùng một event từ push có thể được đưa qua native callback và framework callback; hot reload, widget/component rebuild và navigation subscribers vẫn cần định nghĩa owner. Không áp dụng y nguyên callback lifecycle của Android sang iOS hoặc ngược lại.

### 18.2. Những anti-pattern cần tránh

**1. Điều hướng ngay trong render.** SwiftUI body hoặc Compose body có thể được đánh giá lại. Side effect phải nằm trong action/effect có identity và router kiểm trạng thái.

**2. Boolean sticky là navigation event.** isLoggedIn/shouldNavigate vẫn true sau callback hoặc recreate khiến effect lặp.

**3. Chỉ đặt replay = 0.** Giảm replay nhưng có thể mất event khi không có subscriber; không giải quyết hai nguồn phát trùng.

**4. Chỉ tăng debounce lên 2 giây.** Có thể từ chối hành động mới hợp lệ và vẫn không chặn push lặp sau 2 giây.

**5. Chỉ dùng launchSingleTop.** Nó không thay chính sách khi route có argument khác, A đã nằm sâu trong stack hoặc navigation đang chuyển trạng thái.

**6. So route template mà bỏ ID.** Details(A) và Details(B) có thể cùng destination type nhưng là hai item khác nhau.

**7. Dedup theo itemID vĩnh viễn.** Người dùng Back rồi mở lại item A bị chặn sai.

**8. Xóa event trước khi router chấp nhận.** Nếu navigate thất bại vì UI chưa sẵn sàng, intent bị mất.

**9. Ack xong vẫn giữ command sticky.** Collector mới lại gọi navigate vì không nhìn state consumed.

**10. Dùng same event ID cho mọi thao tác mới.** Dedupe nhầm những lần người dùng thực sự muốn mở lại.

**11. Gửi mọi event cho mọi scene.** Hai cửa sổ iPad đều chuyển trang dù người dùng chỉ chọn một notification.

**12. Nhầm navigation với business transaction.** Không push trùng nhưng vẫn có thể tạo hai phiếu trong database/server.

**13. Bỏ qua authorization của deep link.** Một route hợp lệ về cú pháp không đồng nghĩa người dùng có quyền xem item.

**14. Giữ guard bị khóa sau transition lỗi.** Một lần lỗi khiến mọi navigation sau bị từ chối.

**15. Không kiểm thử khi callback đến muộn.** Event A từ lần mở trước có thể ghi đè route B hiện tại.

## 19. Ma trận kiểm thử chống điều hướng trùng

Cần kiểm tra cả **back stack**, **route arguments**, **số lần command nghiệp vụ** và **ngữ nghĩa Back**, không chỉ màn hình cuối trông đúng.

| Test | Điều kiện | Kỳ vọng |
|---|---|---|
| **Double tap** | Nhấn Open(A) hai lần trong thời gian ngắn | Chỉ một entry A nếu single-top policy |
| **Hai collector** | Hai nơi vô tình subscribe effect X | Một navigation owner; không push trùng |
| **SharedFlow replay** | Recreate subscriber sau event đã xử lý | Không navigate lần hai khi route đã đúng |
| **StateFlow sticky** | selectedID=A vẫn còn sau rotation | Render selection, không phát lệnh Open(A) mới |
| **Navigate rồi ack muộn** | Router mở A, collector hủy trước ack | Request lặp không nhân đôi A |
| **Ack trước navigate thất bại** | Không đủ auth hoặc controller chưa sẵn | Pending intent không mất âm thầm |
| **Mở A rồi Back rồi mở A** | Hai user intents khác nhau | Lần mở sau được chấp nhận |
| **A rồi B** | Hai item khác nhau | Không chặn B chỉ vì cùng route template |
| **Pop to existing** | Stack List-A-B, request A | Đúng chính sách pop, Back hợp lý |
| **Notification giao lại** | Cùng messageID X tới hai callback | X chỉ xử lý theo chính sách một lần |
| **Hai notification tới A** | X và Y khác ID, cùng item A | Dedupe event riêng, route theo top state |
| **Deep link cold start** | App chưa chạy, mở liên kết A | Mở đúng A một lần sau auth nếu cần |
| **Deep link lúc đã ở A** | URL A tới khi top A | Không append A lần hai |
| **Login callback lặp** | Auth listener phát authenticated hai lần | Chỉ tiêu thụ pending intent một lần |
| **Login bị hủy** | User không đăng nhập | Không mở màn hình riêng tư; pending theo policy |
| **Process death** | Phục hồi route A và nhận lại event X | Không nhân stack; dữ liệu thật vẫn ở repository |
| **iPad nhiều scene** | A ở cửa sổ 1, B ở cửa sổ 2 | Event được giao đúng scene, không đổi cả hai ngoài ý muốn |
| **Logout/đổi tài khoản** | Route A của user cũ còn pending | Không lộ A dưới user mới |
| **Transition bị cancel** | Interactive back/navigation transition lỗi | Guard được giải phóng; intent không treo vô hạn |
| **Concurrent events** | Hai callbacks ở gần nhau từ nhiều nguồn | State transition tuần tự và policy rõ |
| **Offline** | Mở phiếu đã lưu cục bộ, mạng không có | Điều hướng đúng, không đồng nghĩa gửi server |
| **Accessibility / Back** | VoiceOver/TalkBack, thiết bị nhỏ | Không thấy màn hình lặp khi Back, focus/route hợp lý |

### 19.1. Test case chi tiết

~~~text
Test ID       : NAV-DUP-01
Platform      : Android NavController hoặc iOS NavigationStack
Initial stack : List
Input         : Hai event có cùng eventID=X, target=Details(A)
Sequence      : Tạo event X, nhận lần 1, nhận lần 2
Expected      : Stack cuối là List -> Details(A)
                Nhấn Back một lần về List
                Không có business operation trùng
Evidence      : Ghi route IDs, số entry, request ID và operation ID
Observed      : [Điền sau khi test thật]
~~~

Một ca khác kiểm “Back rồi mở lại”:

~~~text
Test ID       : NAV-REOPEN-02
Initial stack : List
Sequence      : Open(A) với eventID=X
                Back về List
                Open(A) với eventID=Y khác X
Expected      : Được phép mở A lần thứ hai theo ý định Y
                Không chặn vì itemID A đã từng xuất hiện
~~~

### 19.2. Unit test cho router thuần

Có thể xây một router giả bằng mảng route để test chính sách:

~~~text
Given path = [List]
When handle(Open(A, eventID=X))
Then path = [List, Details(A)]

When handle(Open(A, eventID=X)) lần nữa
Then path vẫn là [List, Details(A)]

When handle(Open(A, eventID=Y))
And top đã là Details(A)
Then path vẫn là [List, Details(A)] nếu single-top policy

When handle(Back)
Then path = [List]

When handle(Open(A, eventID=Z))
Then path = [List, Details(A)]
~~~

Cần test thêm **A → B**, route cần login, duplicate message từ hai thread, và một pending request bị hủy trước/ sau ack. Test bằng router thuần giúp phân biệt bug policy với bug của một phiên bản framework.

### 19.3. Integration/UI test

- Trên Android, dùng Navigation test setup và UI test thực để xem back stack/route theo hành vi; không chỉ đếm log của button.
- Trên iOS, test coordinator/path và UI test với NavigationStack/UINavigationController để xác minh nút Back.
- Với push, dùng fake notification mapper có **cùng message ID** giao hai lần và lần thứ hai tới sau khi app resumed.
- Với deep link, kiểm cold/warm start, route đã ở top, intent đến trong lúc đăng nhập và dữ liệu không còn quyền.
- Với process death, phân biệt framework restore, force-stop và cold launch; không coi một phép thử rotation là đủ.
- Không tự ghi PASS nếu chưa chạy; báo kết quả theo build, OS, thiết bị, nguồn event và trace đã ẩn dữ liệu nhạy cảm.

## 20. Bài tập thực hành: một notification, một màn hình chi tiết

### 20.1. Bối cảnh

Ứng dụng **FieldNotes** dùng Android Navigation Compose và iOS SwiftUI. Kỹ thuật viên có danh sách phiếu, màn hình chi tiết và Login. Một notification có thể mở phiếu A. Khi mạng yếu, callback xác thực hoặc tải dữ liệu có thể đến muộn. App cũng hỗ trợ mở A qua một nút trên danh sách.

Các dữ kiện giả định của bài tập:

| Tham số | Giá trị |
|---|---|
| Event X | ID **NOTIF-101**, target phiếu **A**, source push |
| Event Y | ID **NOTIF-102**, target phiếu **A**, source push |
| Event Z | ID **TAP-201**, target phiếu **B**, source tap |
| Stack ban đầu | **List** |
| User | Có thể chưa đăng nhập khi nhận X |
| Chính sách UI | Không có hai Details(cùng ID) liên tiếp ở top |
| Chính sách Back | Một lần Back từ Details(A) về List nếu chỉ mở A một lần |
| Dữ liệu phiếu | Lấy từ repository; có thể offline |
| Quy tắc auth | Không hiển thị chi tiết nếu chưa có quyền xem item |

Bài tập này dùng ID giả định, không có yêu cầu thực hành khác được gửi kèm.

### 20.2. Yêu cầu

1. Vẽ pipeline **push/tap/deep link → NavigationIntent → auth → route policy → back stack → ack**.
2. Xây mô hình typed **Route** cho List, Login và Details(itemID).
3. Phân biệt **eventID** của notification/tap với **itemID** và **operationID** nếu tạo phiếu mới.
4. Viết ViewModel/coordinator ngăn hai tap liên tiếp tạo hai yêu cầu cùng Open(A).
5. Trên Android, dùng **NavController** với chính sách single-top phù hợp và giải thích giới hạn; không navigate trực tiếp trong Composable body.
6. Trên iOS, dùng **NavigationStack(path:)** và guard **path.last** để không append A hai lần.
7. Khi X đến lúc chưa đăng nhập, giữ pending intent; khi login callback phát hai lần, chỉ mở A theo đúng chính sách một lần.
8. Nếu X bị giao lại sau app resume, kiểm eventID và route state.
9. Sau Back, nếu user nhấn Open(A) với event mới, phải cho phép mở lại A.
10. Viết ít nhất **tám test cases** gồm double tap, X nhận lặp, Y khác ID, A→B, login, process recreation, nhiều scene và quyền bị từ chối.
11. Thảo luận trường hợp router chuyển thành công nhưng process bị kết thúc trước ack.
12. Nếu nút “Tạo phiếu và mở chi tiết” bị gọi lặp, nêu cách bảo vệ database/server độc lập với navigation.

### 20.3. Gợi ý tự đối chiếu

**Sơ đồ state machine:**

~~~text
Idle
  |
  | X = Open(A)
  v
Pending(X, A)
  |
  | Auth chưa có -> Login
  | Auth đã có -> kiểm quyền xem A
  v
Ready(X, A)
  |
  | Router thấy top != Details(A)
  v
Navigate/Append Details(A)
  |
  v
Ack X

Nếu X nhận lại:
  X đã ack hoặc top đã là A -> không append lần 2

Nếu user Back, phát Y mở A:
  Y khác X, top không còn A -> có thể append A mới
~~~

**Điểm chốt:**

- Dedupe event X giúp chống hai lần delivery của cùng thông báo.
- Guard top Details(A) giúp tránh hai event khác ID cùng thêm A liên tiếp.
- Khi đã Back về List, một event mới hợp lệ được phép mở A.
- Login state không được tự kích hoạt navigate ở mọi lần render; chỉ xử lý **pending intent**.
- Nếu router thành công nhưng ack chưa kịp lưu, lần nhận lại phải kiểm route và không tạo bản sao.
- Nếu server đã tạo phiếu nhưng response thất lạc, phải có **idempotency key** ở nghiệp vụ; UI single-top không giải quyết duplicate server record.

**Tám kiểm thử tối thiểu:** (1) double tap A; (2) NOTIF-101 phát hai lần; (3) NOTIF-102 cùng A khi top A; (4) Back rồi mở A với event mới; (5) A rồi B; (6) login callback lặp; (7) restore route A sau process recreation rồi nhận lại X; (8) truy cập A bị từ chối. Có thể bổ sung nhiều scene, deep link cold start và race giữa hai coroutine.

### 20.4. Tiêu chí chấm

Một giải pháp được coi là đạt khi:

- Stack cuối phù hợp chính sách cho **mọi chuỗi event**, không chỉ hai tap đầu.
- Đoạn mã có **owner rõ** cho navigation và state pending/ack.
- Không gộp itemID với eventID, không dedupe vĩnh viễn mọi lần mở item A.
- Không có lời hứa exactly-once không được chứng minh.
- Kiểm tra quyền/đăng nhập và dữ liệu ở đích trước khi hiển thị thông tin nhạy cảm.
- Có test tình huống đã navigate nhưng ack chưa xảy ra.
- Dữ liệu ngoại tuyến và kết quả save/sync không phụ thuộc UI route còn tồn tại.
- Có giải thích về chính sách bỏ/queue intent mới khi navigation đang chuyển tiếp.

## 21. Checklist thiết kế chống điều hướng trùng

### 21.1. Nguồn event và hợp đồng

- [ ] Đã phân biệt state, event, route và side effect nghiệp vụ.
- [ ] Có eventID ổn định khi nguồn hỗ trợ; không tạo ID mới cho mỗi lần giao lại cùng event.
- [ ] Route identity bao gồm item/account/flow context cần thiết.
- [ ] Có một nơi quản lý navigation policy cho UI scope.
- [ ] Double tap được chặn bằng state pending hoặc router guard, không chỉ debounce.
- [ ] Dedupe có retention/TTL/capacity và quy tắc xử lý lại.
- [ ] Ý định mới sau Back không bị chặn chỉ vì item từng được mở.

### 21.2. Android/iOS và lifecycle

- [ ] Không gọi navigate/path.append trong Compose/SwiftUI render body.
- [ ] Android collector gắn đúng lifecycle/owner; không tạo nhiều navigation consumers vô tình.
- [ ] SharedFlow/Channel/StateFlow được chọn theo delivery semantics đã nêu rõ.
- [ ] launchSingleTop chỉ được dùng cùng chính sách route/stack rõ ràng.
- [ ] SwiftUI path và UIKit coordinator được điều khiển trên actor/thread phù hợp.
- [ ] Có xử lý transition đang chạy, cancellation, timeout và pending intent.
- [ ] Khôi phục back stack không được đồng thời append route trùng từ event cũ.
- [ ] Nhiều scene/window không chia sẻ một path toàn cục sai phạm vi.

### 21.3. Bảo mật, nghiệp vụ và kiểm thử

- [ ] Deep link/push được parse, xác thực, kiểm quyền trước khi hiển thị chi tiết.
- [ ] Login callback lặp không tiêu thụ pending intent nhiều lần.
- [ ] Logout/đổi tài khoản không khôi phục nội dung của phiên cũ ngoài quyền.
- [ ] Business command có idempotency/transaction riêng; không dựa vào nav guard.
- [ ] Lỗi điều hướng không được ack sai hoặc làm kẹt cờ isNavigating mãi.
- [ ] Test double tap, duplicate delivery, state replay, Back rồi mở lại, A→B.
- [ ] Test process recreation/restore, cold start, deep link, push và nhiều scene.
- [ ] Test quyền bị từ chối, mạng offline và callback đến muộn.
- [ ] Test back stack entry count hoặc hành vi Back, không chỉ snapshot màn hình.
- [ ] Log/test trace không chứa token hoặc dữ liệu cá nhân không cần thiết.

**Kết luận:** muốn **tránh điều hướng trùng khi event được nhận nhiều lần**, đừng dựa vào giả định mỗi event chỉ đến đúng một lần. Hãy **định nghĩa ý định và route bằng ID rõ ràng, tập trung quyền điều hướng, tuần tự hóa quyết định, kiểm tra trạng thái back stack, xác nhận request sau khi đạt đích và khôi phục an toàn khi lifecycle thay đổi**. Trên Android, NavController/Flow/lifecycle cần được phối hợp; trên iOS, NavigationStack/UINavigationController và scene lifecycle cần cùng một chính sách nhất quán. Điều hướng có thể được xử lý lặp nhưng **giao diện vẫn đúng, Back vẫn đúng và thao tác nghiệp vụ không bị nhân bản**.
