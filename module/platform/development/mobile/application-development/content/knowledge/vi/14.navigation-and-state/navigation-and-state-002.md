# Thiết kế navigation stack, tab và modal theo nền tảng

Một ứng dụng di động có thể có ba khu vực chính **Bản nháp**, **Đồng bộ** và **Tài khoản**. Trong khu vực Bản nháp, người dùng mở phiếu `F-204`, xem một ảnh đính kèm, sửa ghi chú, sau đó chuyển sang tab Đồng bộ để xem tiến độ tải lên. Khi quay lại Bản nháp, người dùng thường mong được trở về đúng phiếu đang xem. Nếu cần xóa phiếu, ứng dụng hiển thị hộp thoại xác nhận; nếu cần tạo mới, ứng dụng có thể mở một màn hình dạng sheet. Trên Android và iOS, các thao tác nhìn giống nhau nhưng **quy tắc back stack, chuyển tab, modal, cửa sổ và khôi phục lại ứng dụng** có những khác biệt quan trọng.

**Thiết kế navigation stack, tab và modal theo nền tảng** là lựa chọn cách tổ chức vị trí của người dùng trong ứng dụng, cách mở/đóng màn hình, cách giữ lịch sử khi đổi khu vực và cách khôi phục vị trí sau lifecycle changes — trong khi **không nhầm trạng thái điều hướng với dữ liệu nghiệp vụ**.

Bài thuộc chương **Điều hướng và trạng thái** của lĩnh vực phát triển ứng dụng di động **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành Android/iOS, tích hợp SDK gốc, xử lý vòng đời, quyền, dữ liệu ngoại tuyến và tác vụ nền. Nội dung tập trung Jetpack Compose/Android Navigation và SwiftUI/UIKit; các nguyên tắc route, state ownership, deep link và back behavior cũng quan trọng khi chọn Flutter, React Native hoặc giải pháp đa nền tảng.

> **Nguyên tắc xuyên suốt:** *Route giữ định danh nơi cần đến; repository giữ dữ liệu nghiệp vụ; stack giữ lịch sử di chuyển; tab giữ khu vực làm việc; modal dành cho một tác vụ tạm thời có điểm kết thúc rõ. Mỗi cơ chế có quyền sở hữu và quy tắc khôi phục riêng.*

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **destination**, **route**, **navigation stack/back stack**, **top-level tab**, **modal**, **nested graph** và **system task/scene**.
2. Thiết kế sơ đồ điều hướng phù hợp quy ước **Back trên Android** và **navigation/dismiss trên iOS**.
3. Triển khai ví dụ Android bằng Navigation Compose, `NavHost`/`NavController`, bottom navigation và **multiple back stacks**.
4. Nhận biết mô hình Navigation 3, nơi ứng dụng sở hữu back-stack keys và `NavDisplay` hiển thị entry tương ứng.
5. Triển khai SwiftUI `NavigationStack` với path có kiểu, `TabView` với các stack độc lập, `sheet`/`fullScreenCover`.
6. Xác định trường hợp dùng modal hay push, dùng dialog hay màn hình đầy đủ, và quy tắc đóng khi có thay đổi chưa lưu.
7. Thiết kế deep link, notification route, login redirect và state restoration không làm lộ dữ liệu tài khoản khác.
8. Kiểm thử back gesture, tab switching, modal dismissal, rotation, process death và điều hướng trên iPad/tablet.
9. Giữ việc lưu ngoại tuyến và đồng bộ nền **độc lập với view hoặc destination** đang hiển thị.

## 2. Các khái niệm cần thống nhất

| Khái niệm | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **Destination** | Nội dung/màn hình ứng dụng có thể hiển thị | Danh sách phiếu, chi tiết F-204 |
| **Route / key** | Giá trị định danh destination và tham số tối thiểu | `draft/F-204`, `DraftDetail("F-204")` |
| **Navigation stack** | Chuỗi vị trí theo chiều sâu; push để tiến, pop để quay lại | Danh sách → Chi tiết → Ảnh |
| **Back stack** | Lịch sử destination mà hệ thống hoặc thư viện dùng để xử lý Back | Android Navigation stack, SwiftUI NavigationStack path |
| **Top-level destination / tab** | Khu vực chính có thể chọn trực tiếp, không nhất thiết phải pop hết màn hình trước | Bản nháp, Đồng bộ, Tài khoản |
| **Nested graph** | Một nhóm destination thuộc một luồng con | Drafts graph chứa danh sách và chi tiết |
| **Modal** | Nội dung được trình bày phía trên ngữ cảnh hiện tại, cần hành động đóng/xác nhận | Thêm ảnh, chọn bộ lọc, sửa ngắn |
| **Dialog / alert** | Tương tác ngắn đòi xác nhận/lựa chọn | “Bạn muốn bỏ thay đổi chưa lưu?” |
| **State restoration** | Dựng lại vị trí và state sau tạo lại UI/scene/process theo điều kiện OS | Trở về tab Bản nháp và F-204 |
| **Deep link** | Điểm vào điều hướng bằng URI/URL bên ngoài | `https://links.example.invalid/draft/F-204` |
| **Task (Android)** | Tập hợp Activity/back stack của hệ điều hành | Không phải job WorkManager |
| **Scene (iOS)** | Ngữ cảnh cửa sổ/giao diện có vòng đời riêng | Hai cửa sổ app trên iPad |

Một màn hình có thể xuất hiện trong stack hoặc được trình bày modal. **Không phải mỗi modal đều tạo một destination trong navigation graph**; có modal được giữ bởi state của View, có modal cần tích hợp với router để deep link/restore đúng. Quyết định dựa trên contract, không chỉ hiệu ứng chuyển động.

## 3. Tình huống xuyên suốt: ứng dụng khảo sát FieldNotes

Giả sử ứng dụng minh họa `FieldNotes` có các luồng:

- **Bản nháp:** danh sách → chi tiết phiếu `F-204` → xem ảnh toàn màn hình; có nút Sửa ghi chú.
- **Đồng bộ:** danh sách phiếu đang chờ gửi, trạng thái offline/online và lỗi cần retry.
- **Tài khoản:** xem profile, cấu hình; nút đăng xuất.
- **Modal:** sheet tạo phiếu, sheet chọn ảnh, dialog xác nhận bỏ thay đổi, dialog xử lý lỗi quyền.
- **Deep link:** người dùng mở `F-204` từ URL HTTPS hoặc từ notification.

Một hành trình có thể là:

~~~mermaid
flowchart TD
    START["Mở ứng dụng"] --> TABS["Khu vực top-level: Drafts / Sync / Account"]
    TABS --> DRAFTS["Tab Bản nháp"]
    DRAFTS --> DETAIL["Push: chi tiết F-204"]
    DETAIL --> PHOTO["Push hoặc full-screen modal: ảnh đính kèm"]
    DETAIL --> EDIT["Modal: chỉnh sửa nhanh"]
    EDIT --> SAVE["SaveDraftUseCase -> persistent storage"]
    SAVE --> DETAIL
    TABS --> SYNC["Tab Đồng bộ"]
    SYNC --> JOB["Chi tiết job / trạng thái đồng bộ"]
    TABS --> ACCOUNT["Tab Tài khoản"]
    ACCOUNT --> LOGOUT["Đăng xuất và xóa state nhạy cảm"]
    START --> LINK["Deep link / notification"]
    LINK --> AUTH{"Session hợp lệ?"}
    AUTH -->|"Có quyền"| DETAIL
    AUTH -->|"Chưa đăng nhập"| LOGIN["Login, rồi giải quyết lại route"]
~~~

Đây là **mô hình nghiệp vụ minh họa**, không phải API của ứng dụng cụ thể đã tồn tại.

### 3.1. Chọn push, tab hay modal?

| Tình huống | Mẫu điều hướng phù hợp | Lý do |
| --- | --- | --- |
| Từ danh sách vào chi tiết phiếu | **Push vào stack** | Cần Back quay về danh sách với bộ lọc/scroll trước đó |
| Chuyển Bản nháp ↔ Đồng bộ | **Đổi tab top-level** | Chuyển giữa các khu vực ngang cấp; nên giữ lịch sử theo chính sách |
| Tạo phiếu bằng form nhiều bước | Stack hoặc flow riêng, đôi khi full-screen modal | Có nhiều bước, quyền giữ draft và hành vi đóng phải rõ |
| Chỉnh một ghi chú ngắn | Sheet/modal | Tác vụ tạm gắn với ngữ cảnh phiếu hiện tại |
| Xác nhận xóa / bỏ bản nháp | Alert/confirmation dialog | Cần quyết định ngắn, không cần một stack mới |
| Chọn ảnh hoặc tệp bằng hệ thống | System picker/modal theo SDK | Quyền truy cập và lifecycle thuộc OS |
| Mở liên kết trực tiếp F-204 | Điều hướng theo route đã xác thực | Không giả định lịch sử trước đó đã tồn tại |
| Xem hành trình sâu trên tablet | Adaptive multi-pane/split view | Kích thước màn hình lớn có thể hiển thị danh sách và chi tiết đồng thời |

**Không mở mỗi tab bằng một Activity hoặc modal** chỉ để tạo màn hình mới. Tab là khu vực top-level có hành vi chọn/quay lại theo quy ước nền tảng; còn modal mang ý nghĩa thực hiện một tác vụ nổi trên ngữ cảnh.

## 4. Mô hình state: định tuyến khác với dữ liệu nghiệp vụ

Tách tối thiểu bốn loại state:

| State | Ví dụ | Owner |
| --- | --- | --- |
| **Navigation state** | Tab được chọn, các route trong stack, modal nào đang mở | NavController/router/scene coordinator |
| **Presentation state** | Text chưa lưu, tab con, scroll position, trạng thái mở rộng | View/screen ViewModel, saveable UI state khi thích hợp |
| **Business state** | Nội dung F-204 đã commit, revision, trạng thái PENDING/SYNCED | Repository/persistent store + domain |
| **Session/permission state** | Account hiện hành, role, camera permission thực | Auth/permission adapter/backend |

Navigation route nên mang **ID nhỏ** chứ không mang toàn bộ object:

~~~text
ĐÚNG:
  DraftDetail(draftId = "F-204")

RỦI RO:
  DraftDetail(
    fullDraftEntity = <hàng trăm trường>,
    accessToken = "...",
    rawImageBytes = <nhiều MB>
  )
~~~

Lý do:

1. Object lớn có thể vượt giới hạn state/IPC, khó serialize và bị stale.
2. Sau process death, ViewModel/SwiftUI model trong RAM không sống tiếp.
3. Người dùng có thể đổi account trong khi route còn lại; route ID không chứng minh quyền xem dữ liệu.
4. Nếu dữ liệu thay đổi trong background, màn hình nên đọc lại repository chứ không trông đợi snapshot trong route.

### 4.1. Navigation event là ý định, không phải lệnh nghiệp vụ

~~~text
UI: OpenDraft(id) → router.push(DraftDetail(id))
UI: SaveDraftClicked → use case commit → UI state cập nhật
UI: ConfirmDeleteClicked → delete use case → kết quả → router.pop()
UI: ChangeTab(.sync) → tab coordinator.select(.sync)
UI: DismissModal → modal owner.clearPresentation()
~~~

Không để Composable/SwiftUI `body` tự gọi `navigate()` hoặc `path.append(...)` chỉ vì state đang ở trạng thái Loading/Success: body có thể được đánh giá nhiều lần. Điều hướng sau side effect phải là chuyển tiếp trạng thái có kiểm soát, tránh push trùng.

## 5. Android: phân biệt Activity task, Navigation back stack và Compose state

Android có ít nhất ba cấp liên quan:

- **Task/back stack của hệ điều hành:** quản lý Activity và cách app được mở từ launcher, Recents, notification hoặc external Intent.
- **Navigation library stack:** những destination trong một hoặc nhiều Activity; một app single-Activity với Compose vẫn có nhiều màn hình nội bộ.
- **Trạng thái của destination:** ViewModel, `SavedStateHandle`, `rememberSaveable` và dữ liệu repository.

Trong kiến trúc single Activity, hệ điều hành có thể thấy **một Activity** trong task, nhưng thư viện Navigation quản lý các màn hình Bản nháp/Chi tiết/Đồng bộ bên trong. **Android Task không phải WorkManager background task**, và push một destination không tự tạo một process mới.

### 5.1. Hành vi Back mong đợi

- Khi đang ở chi tiết F-204: Back trở về danh sách trước đó trong stack.
- Khi modal đang mở: Back thường **đóng modal trước**, nếu hợp đồng modal cho phép.
- Khi danh sách là root top-level: Back theo quy ước ứng dụng/hệ thống có thể thoát hoặc quay theo lịch sử tab nếu router thiết kế vậy.
- Khi form có dữ liệu chưa lưu: hỏi bỏ thay đổi/giữ lại trước khi pop.
- Khi app mở từ deep link: Back/up behavior phải hợp lý dù không có danh sách trước đó trong stack.

Đừng tự cài một `BackHandler` toàn app luôn chặn Back. Việc đó có thể phá predictive back gesture, thao tác accessibility và hành vi OS. Chỉ can thiệp khi có nhu cầu riêng như xác nhận bỏ bản nháp, và bảo đảm đường Back thực sự pop/dismiss khi người dùng đồng ý.

## 6. Android Navigation Compose 2: NavHost và route có ID

Ví dụ dưới đây minh họa **AndroidX Navigation Compose 2.x**, không trộn tùy tiện với Navigation 3. Trong dự án thật cần version tương thích Compose và import `androidx.navigation.compose.*`, `androidx.navigation.NavType` và các API Material3.

### 6.1. Định nghĩa tuyến rõ ràng

~~~kotlin
private object Routes {
    const val DRAFTS = "drafts"
    const val SYNC = "sync"
    const val ACCOUNT = "account"
    const val DRAFT_DETAIL = "draft/{draftId}"

    fun draftDetail(id: String): String {
        require(id.isNotBlank() && id.length <= 64)
        return "draft/" + Uri.encode(id)
    }
}
~~~

`Uri.encode` dùng để encode route segment phù hợp. Ở production, **validate định dạng ID theo domain contract**, không chỉ giới hạn độ dài, và tuyệt đối không đưa token, ảnh hay dữ liệu nhạy cảm vào đường route.

### 6.2. Tạo NavHost single-Activity

~~~kotlin
@Composable
fun AppNavHost(
    navController: NavHostController,
    modifier: Modifier = Modifier
) {
    NavHost(
        navController = navController,
        startDestination = Routes.DRAFTS,
        modifier = modifier
    ) {
        composable(Routes.DRAFTS) {
            DraftListScreen(
                onOpenDraft = { id ->
                    navController.navigate(Routes.draftDetail(id))
                }
            )
        }

        composable(
            route = Routes.DRAFT_DETAIL,
            arguments = listOf(
                navArgument("draftId") {
                    type = NavType.StringType
                }
            )
        ) { entry ->
            val id = entry.arguments
                ?.getString("draftId")
                .orEmpty()

            DraftDetailRoute(
                draftId = id,
                onBack = {
                    navController.popBackStack()
                },
                onOpenAttachment = { attachmentId ->
                    // Tùy contract, push màn hình ảnh hoặc mở modal.
                }
            )
        }

        composable(Routes.SYNC) {
            SyncListScreen()
        }

        composable(Routes.ACCOUNT) {
            AccountScreen()
        }
    }
}
~~~

`DraftListScreen`, `DraftDetailRoute`, `SyncListScreen`, `AccountScreen` là các composable của dự án phải tự triển khai; code minh họa **wiring**, không phải một project đầy đủ. ViewModel của màn hình chi tiết nhận ID (từ argument/`SavedStateHandle`) và tải dữ liệu theo account hiện hành. Khi ID rỗng/sai hoặc không có quyền, phải phát trạng thái Error/NotFound/AuthRequired, không tự coi route là hợp lệ.

### 6.3. Tại sao truyền callback thay NavController vào Content?

~~~text
DraftContent(
  state = uiState,
  onOpenAttachment = { attachmentId -> ... },
  onSave = { viewModel.save() }
)
~~~

Nếu UI Content chỉ nhận callback, có thể Preview/test mà không dựng `NavHostController` hoặc Hilt. Tầng Route/NavHost quyết định push, tab switch hay modal. **Business validation và permission vẫn ở use case/backend**; một route callback không được dùng để bỏ qua xác thực chỉ vì người dùng tới được destination.

## 7. Android bottom tabs và multiple back stacks

Một mẫu bottom navigation đúng thường không muốn mỗi lần chọn tab tạo thêm một bản root. Người dùng đã mở `F-204` trong Bản nháp, chuyển sang Đồng bộ, rồi quay lại — liệu họ có nên trở về F-204 hay về danh sách? Đó là **quyết định UX có chủ đích**, không phải hành vi ngẫu nhiên của router.

Android Navigation 2.4+ hỗ trợ **multiple back stacks** bằng `popUpTo(saveState = true)` và `restoreState = true`. Phần triển khai cần đặt các tab trong cấu trúc graph rõ ràng khi muốn mỗi tab giữ lịch sử.

### 7.1. Sơ đồ nhiều stack

~~~mermaid
flowchart LR
    TAB["Bottom Navigation"] --> D["Drafts graph"]
    TAB --> S["Sync graph"]
    TAB --> A["Account graph"]
    D --> D1["Draft list"]
    D1 --> D2["F-204"]
    D2 --> D3["Attachment"]
    S --> S1["Pending list"]
    S1 --> S2["Job detail"]
    A --> A1["Account home"]
    A1 --> A2["Preferences"]
~~~

Mỗi top-level graph có **start destination** và có thể có các màn hình con. Việc chuyển tab nên lưu trạng thái theo công cụ phù hợp; chính sách “chạm lại tab đang chọn để pop về root” cũng phải được xác định và test riêng.

### 7.2. Cấu hình nav graph theo tab

~~~kotlin
NavHost(
    navController = navController,
    startDestination = "drafts_graph"
) {
    navigation(
        startDestination = "drafts",
        route = "drafts_graph"
    ) {
        composable("drafts") {
            DraftListScreen(
                onOpenDraft = { id ->
                    navController.navigate(
                        "draft/" + Uri.encode(id)
                    )
                }
            )
        }
        composable("draft/{draftId}") { entry ->
            DraftDetailRoute(
                draftId = entry.arguments
                    ?.getString("draftId")
                    .orEmpty(),
                onBack = { navController.popBackStack() },
                onOpenAttachment = {}
            )
        }
    }

    navigation(
        startDestination = "sync",
        route = "sync_graph"
    ) {
        composable("sync") { SyncListScreen() }
        composable("sync/job/{jobId}") { entry ->
            SyncJobScreen(
                jobId = entry.arguments
                    ?.getString("jobId")
                    .orEmpty()
            )
        }
    }

    navigation(
        startDestination = "account",
        route = "account_graph"
    ) {
        composable("account") { AccountScreen() }
        composable("account/settings") { SettingsScreen() }
    }
}
~~~

Đây là nội dung **bên trong một hàm @Composable** đã tạo `navController`, và các screen mang tên minh họa phải do dự án định nghĩa. Khi triển khai đầy đủ, thêm typed/validated arguments (hoặc type-safe routing theo phiên bản thư viện), mapping và test deep link.

### 7.3. Bottom bar với saveState/restoreState

~~~kotlin
data class TopTab(
    val graphRoute: String,
    val label: String,
    val icon: ImageVector
)

@Composable
fun AppScaffold() {
    val navController = rememberNavController()
    val entry by navController.currentBackStackEntryAsState()
    val currentDestination = entry?.destination

    val tabs = listOf(
        TopTab("drafts_graph", "Bản nháp", Icons.Default.List),
        TopTab("sync_graph", "Đồng bộ", Icons.Default.Refresh),
        TopTab("account_graph", "Tài khoản", Icons.Default.Person)
    )

    Scaffold(
        bottomBar = {
            NavigationBar {
                tabs.forEach { tab ->
                    val isSelected = currentDestination
                        ?.hierarchy
                        ?.any { it.route == tab.graphRoute }
                        == true

                    NavigationBarItem(
                        selected = isSelected,
                        onClick = {
                            navController.navigate(tab.graphRoute) {
                                popUpTo(
                                    navController.graph
                                        .findStartDestination()
                                        .id
                                ) {
                                    saveState = true
                                }
                                launchSingleTop = true
                                restoreState = true
                            }
                        },
                        icon = {
                            Icon(
                                imageVector = tab.icon,
                                contentDescription = null
                            )
                        },
                        label = { Text(tab.label) }
                    )
                }
            }
        }
    ) { padding ->
        Box(Modifier.padding(padding)) {
            AppNavHostWithGraphs(navController)
        }
    }
}
~~~

Đây là một **sườn code minh họa** với `AppNavHostWithGraphs` là hàm chứa graph ở mục 7.2. Cần import Navigation, Material3, Icons và `findStartDestination`. Chú ý `currentDestination.hierarchy` giúp xác định tab được chọn ngay cả khi màn hình chi tiết nằm sâu trong nested graph.

Ba option quan trọng:

- `launchSingleTop = true`: tránh tạo destination trùng ở top theo chính sách navigation.
- `popUpTo(...){ saveState = true }`: lưu trạng thái phần stack bị pop để có cơ hội khôi phục.
- `restoreState = true`: khi chọn lại tab, khôi phục trạng thái đã lưu nếu có.

**Không hiểu nhầm đây là cam kết giữ dữ liệu nghiệp vụ mãi mãi.** Saved navigation state phụ thuộc lifecycle/task và phiên bản thư viện; nội dung phiếu đã lưu phải ở Room/file. Nếu app bị logout hoặc task bị xóa theo ngữ nghĩa OS, không được cố phục hồi stack nhạy cảm không qua quyền truy cập.

### 7.4. Chính sách tái chọn tab hiện hành

Đội sản phẩm cần chọn rõ:

- **Giữ nguyên nơi đang đứng** khi chạm lại tab đang chọn.
- **Pop về root** của tab khi tái chọn.
- **Cuộn lên đầu danh sách** nếu đã ở root và người dùng tái chọn.

Không mặc nhiên gọi `popBackStack()` cho mọi tab tap; điều đó có thể phá stack của một khu vực khác. Một số thư viện/navigation bar wrapper có hành vi mặc định riêng; cần kiểm tra phiên bản và test. Ví dụ trên chủ yếu trình bày chuyển tab và giữ state, chưa triển khai chính sách tái chọn.

## 8. Android Navigation 3: app sở hữu back-stack keys

Trong Navigation 3, ứng dụng quản lý **danh sách keys** đại diện các destination, và `NavDisplay` biến chúng thành entry có UI. So với Navigation Compose 2 thường dùng `NavController`, mô hình này làm quyền sở hữu back stack của app **tường minh hơn**.

Ví dụ theo Navigation 3 với những key nhỏ có thể serialize:

~~~kotlin
@Serializable
data object DraftsKey : NavKey

@Serializable
data class DraftDetailKey(val id: String) : NavKey

@Composable
fun DraftsFlowNav3() {
    val backStack = rememberNavBackStack(DraftsKey)

    NavDisplay(
        backStack = backStack,
        onBack = {
            if (backStack.size > 1) {
                backStack.removeLastOrNull()
            }
        },
        entryProvider = entryProvider {
            entry<DraftsKey> {
                DraftListScreen(
                    onOpenDraft = { id ->
                        backStack.add(DraftDetailKey(id))
                    }
                )
            }

            entry<DraftDetailKey> { key ->
                DraftDetailRoute(
                    draftId = key.id,
                    onBack = {
                        if (backStack.size > 1) {
                            backStack.removeLastOrNull()
                        }
                    },
                    onOpenAttachment = {}
                )
            }
        }
    )
}
~~~

Ví dụ dùng các artifact Navigation 3 phù hợp phiên bản, Kotlin Serialization và import `androidx.navigation3.runtime.*`/`androidx.navigation3.ui.*`. Các `Draft...` là composable do dự án định nghĩa. **Không trộn DSL `composable(route)` của Navigation Compose 2 vào `entryProvider` Navigation 3**.

**Khác biệt thiết kế đáng nhớ:**

1. Nav3 coi back stack là state do app sở hữu, cần **state holder và cơ chế save/restore** đúng contract.
2. `rememberNavBackStack` phục vụ việc nhớ stack theo API được cung cấp; nếu tự tạo `remember { mutableStateListOf(...) }`, **không mặc nhiên được persistence sau process death**.
3. Multiple-tab stacks cần một **top-level stack coordinator** hoặc mô hình tương đương, không đơn giản là một list chung mà push mọi tab lên như chi tiết.
4. Nav3 hỗ trợ scene/entry metadata và có các recipe riêng cho bottom sheet; không mặc định mọi modal trở thành full-screen entry.
5. Khi chọn Navigation Compose 2 hay Navigation 3, cần **chốt một API family và dependency versions** cho luồng cụ thể, kiểm thử cả navigation và state preservation; không sao chép lẫn tên hàm.

### 8.1. Nav3 multiple tabs không giống một stack duy nhất

Với ba tab, một state model phù hợp:

~~~text
TopLevelNavigationState
  selectedTab = Drafts
  draftsStack = [Drafts, DraftDetail("F-204")]
  syncStack = [Sync, SyncJob("J-17")]
  accountStack = [Account]
  currentVisibleStack = stack của selectedTab
~~~

Một recipe Nav3 có thể có `TopLevelBackStack` duy trì stack của từng tab và cung cấp back stack đã kết hợp cho `NavDisplay`. Hãy xác định rõ **Back ở root sẽ quay về tab trước hay thoát**, và **việc rời một tab có lưu stack của nó không**. Một số recipe có thể xóa stack khi pop khỏi top-level route; không nên suy rằng mọi implementation Nav3 đều có cùng quy tắc giữ tab.

## 9. Android modal: AlertDialog, ModalBottomSheet hay destination?

**Modal** là một cách trình bày, nhưng logic owner có thể khác nhau.

| Nhu cầu | Android UI thường phù hợp | Owner |
| --- | --- | --- |
| Xác nhận bỏ chỉnh sửa | `AlertDialog` | State của editor + dirty check |
| Chọn filter nhanh | `ModalBottomSheet` | Screen UI state |
| Form nhiều bước có deep link/restore | Navigation destination/flow riêng | Router/feature coordinator |
| System photo/document picker | Activity Result / Android system UI | Adapter theo lifecycle/permission |
| Giải thích quyền trước khi xin OS permission | Dialog/sheet, sau đó permission API | Feature permission owner |
| Hành động yêu cầu xác thực lại | Dedicated authenticated flow | Auth/session owner |

### 9.1. Dialog xác nhận bỏ thay đổi

~~~kotlin
@Composable
fun DraftEditorScreen(
    hasUnsavedChanges: Boolean,
    onLeave: () -> Unit
) {
    var showDiscardDialog by rememberSaveable {
        mutableStateOf(false)
    }

    BackHandler(enabled = hasUnsavedChanges) {
        showDiscardDialog = true
    }

    if (showDiscardDialog) {
        AlertDialog(
            onDismissRequest = {
                showDiscardDialog = false
            },
            title = { Text("Bỏ thay đổi?") },
            text = {
                Text("Ghi chú chưa lưu sẽ bị mất.")
            },
            confirmButton = {
                TextButton(onClick = {
                    showDiscardDialog = false
                    onLeave()
                }) {
                    Text("Bỏ thay đổi")
                }
            },
            dismissButton = {
                TextButton(onClick = {
                    showDiscardDialog = false
                }) {
                    Text("Tiếp tục sửa")
                }
            }
        )
    }
}
~~~

Mẫu này minh họa việc **chặn Back khi dirty** và đóng sau xác nhận; production cần áp dụng cùng policy cho Up/back toolbar, gesture và mọi đường điều hướng rời editor, không chỉ `BackHandler`. Nếu `onLeave` làm pop mà state dirty chưa được xóa, hãy bảo đảm thao tác pop được xử lý bởi coordinator theo cách không lặp prompt. Lưu bản nháp thực sự vẫn là lệnh repository có kết quả; một dialog không tự bảo vệ dữ liệu khi process chết.

### 9.2. ModalBottomSheet thuộc màn hình

~~~kotlin
@OptIn(ExperimentalMaterial3Api::class)
@Composable
fun DraftFilterButton(
    onFilterChosen: (String) -> Unit
) {
    var showSheet by rememberSaveable {
        mutableStateOf(false)
    }

    Button(onClick = { showSheet = true }) {
        Text("Bộ lọc")
    }

    if (showSheet) {
        ModalBottomSheet(
            onDismissRequest = { showSheet = false }
        ) {
            listOf("Tất cả", "Chờ đồng bộ", "Đã đồng bộ")
                .forEach { label ->
                    TextButton(onClick = {
                        onFilterChosen(label)
                        showSheet = false
                    }) {
                        Text(label)
                    }
                }
        }
    }
}
~~~

Đoạn mã minh họa Material3 Compose; API/annotation của `ModalBottomSheet` thay đổi theo thư viện nên kiểm tra phiên bản dự án. Sheet này là **UI state cục bộ**; nếu filter phải tồn tại qua process death hoặc chia sẻ giữa màn hình, owner nên lưu lựa chọn riêng (ví dụ `SavedStateHandle`/preferences theo yêu cầu), không nhầm việc sheet đang mở với giá trị filter.

### 9.3. Dialog destination và modal owner

Nếu modal cần được **deep link, theo dõi như destination, có lifecycle/back stack, hoặc khôi phục sau rotation**, có thể dùng navigation dialog destination thích hợp trong Navigation Compose 2 hoặc Nav3 scene strategy. Tuy nhiên đừng biến mọi popup nhỏ thành route chỉ để có animation. Một transient alert có thể ở local state; một form định danh riêng có thể cần destination modal.

## 10. Android system Back, Up và predictive back

**Back** là hành động quay lại trong lịch sử hiện tại hoặc đóng lớp được trình bày. **Up** thường điều hướng lên cấp cha trong cấu trúc của ứng dụng; chúng có thể trùng kết quả nhưng không luôn tương đương, đặc biệt khi app mở từ external deep link.

Các nguyên tắc:

- Ưu tiên Navigation library/System Back dispatcher xử lý mặc định.
- Khi cần prompt dữ liệu chưa lưu, chỉ intercept ở feature owner và giữ hành vi đóng sau xác nhận.
- Không cài BackHandler vô điều kiện để luôn trở về `Home`; có thể phá nested stack/multiple tabs.
- Không tự ép `Activity.finish()` ở mọi màn hình nội bộ nếu app single-Activity.
- Nếu có predictive back gesture ở phiên bản Android hỗ trợ, cần tích hợp API/Navigation library phù hợp; đừng dùng transition custom làm vô hiệu gesture hoặc lờ đi cancel gesture.
- Overlay modal cần quy tắc Back: đóng dialog/sheet trước khi pop màn hình bên dưới nếu UX cho phép.

**Android task from notification** có thể có lịch sử khác task mở từ launcher; kiểm tra deep-link back behavior trên bản build thực và không suy luận rằng có sẵn DraftList phía dưới F-204.

## 11. Android deep links: route không chứng minh quyền

Giả sử app nhận đường dẫn:

~~~text
https://links.example.invalid/draft/F-204
~~~

Đây là **URL giả minh họa**, không phải domain đã cấu hình App Links thật.

Một Activity dành cho HTTPS App Link cần manifest/exported đúng, domain verification phù hợp và xử lý Intent. Khi nhận URI:

1. Kiểm tra `action`, scheme HTTPS, host allowlist, path và ID hợp lệ.
2. Nếu không có session, lưu một **pending navigation request nhỏ và an toàn** cho flow login.
3. Sau khi xác thực, kiểm tra quyền account/tenant của ID phiếu, không chỉ kiểm tra URI.
4. Nếu hợp lệ, chọn tab Bản nháp và mở chi tiết theo router policy.
5. Nếu không có quyền/phiếu bị xóa, hiển thị thông báo an toàn; không leak dữ liệu.
6. Khi app đang có stack khác, quyết định **replace/reset/push** theo điểm vào và trải nghiệm mong đợi.

### 11.1. Không đưa bí mật vào route

Không đưa access token, mật khẩu, ảnh, khóa bí mật, thông tin vị trí nhạy cảm vào URL hoặc Bundle. Giá trị route thường dùng trong log/analytics/deep link; dữ liệu nhạy cảm nên được lấy qua repository sau khi xác thực. Với ID phiếu, nếu cũng thuộc nhóm dữ liệu cần bảo vệ, log có thể dùng trace ID thay vì raw ID.

### 11.2. Không để deep link tự thực thi thao tác phá hủy

Deep link `/draft/F-204?delete=true` không được tự động xóa phiếu chỉ vì người dùng mở URL. Xóa/sửa/thanh toán phải qua UI xác nhận, domain policy và backend authorization, với idempotency khi cần. Đừng coi `android:exported=true` hoặc xác minh tên miền là bằng chứng người dùng đã login.

## 12. iOS: NavigationStack và value-based navigation

Trên iOS 16 trở lên, **SwiftUI `NavigationStack`** là container cho một luồng push/pop. Một `path` có thể gồm các giá trị `Hashable` nhẹ thay vì nguyên object model. Điều này hỗ trợ deep links và state restoration có kiểm soát.

### 12.1. Route có kiểu và ID nhỏ

~~~swift
import SwiftUI

enum DraftRoute: Hashable, Codable {
    case detail(id: String)
    case attachment(id: String)
}

struct DraftsNavigation: View {
    @State private var path: [DraftRoute] = []

    var body: some View {
        NavigationStack(path: $path) {
            List {
                Button("Mở phiếu F-204") {
                    path.append(.detail(id: "F-204"))
                }
            }
            .navigationTitle("Bản nháp")
            .navigationDestination(for: DraftRoute.self) {
                route in
                switch route {
                case .detail(let id):
                    VStack {
                        Text("Chi tiết " + id)
                        Button("Xem ảnh") {
                            path.append(
                                .attachment(id: "photo-demo")
                            )
                        }
                    }

                case .attachment(let id):
                    Text("Ảnh đính kèm " + id)
                }
            }
        }
    }
}
~~~

Đây là ví dụ độc lập dùng `NavigationStack`/`NavigationDestination` và mã phiếu giả. Khi triển khai thật, `DraftDetailView` đọc dữ liệu bằng repository theo ID và session thay vì dùng literal. Không đưa toàn bộ `DraftEntity` vào path; khôi phục route phải tương thích khi dữ liệu bản nháp không còn hoặc user đã logout.

### 12.2. Có path hay để SwiftUI tự quản lý?

- `NavigationLink(destination:)` phù hợp cho push đơn giản do SwiftUI quản lý, nhưng việc theo dõi/khôi phục **đường đi dưới dạng path do app sở hữu** hạn chế hơn.
- `NavigationLink(value:)` + `navigationDestination(for:)` phù hợp khi muốn điều hướng theo route values.
- `NavigationStack(path: $path)` cho app quan sát, cập nhật/replace/pop một đường đi có trạng thái tường minh.
- `NavigationPath` hữu ích cho tập route khác kiểu; với route đồng nhất một kiểu enum `Hashable`, mảng `[DraftRoute]` đơn giản, dễ encode/test hơn.

**Cảnh báo phiên bản:** `NavigationStack` được giới thiệu từ iOS 16. Dự án còn hỗ trợ iOS 15 phải dùng API có sẵn như `NavigationView` cùng phương án fallback và kiểm tra availability thích hợp; không chỉ tăng deployment target vì muốn dùng một container mới mà chưa xem số người dùng bị ảnh hưởng.

## 13. iOS TabView: mỗi tab nên có lịch sử riêng khi sản phẩm cần

Một sai lầm phổ biến là đặt **một `NavigationStack` bọc toàn bộ `TabView`**, rồi push tất cả destination trên cùng path, khiến lịch sử của tab bị lẫn. Với các tab có luồng riêng, thường hợp lý hơn là đặt **mỗi tab một NavigationStack**, giữ path riêng.

~~~swift
import SwiftUI

enum AppTab: Hashable {
    case drafts, sync, account
}

enum SyncRoute: Hashable {
    case job(id: String)
}

struct FieldNotesTabs: View {
    @State private var selectedTab: AppTab = .drafts
    @State private var draftPath: [DraftRoute] = []
    @State private var syncPath: [SyncRoute] = []

    var body: some View {
        TabView(selection: $selectedTab) {
            NavigationStack(path: $draftPath) {
                List {
                    Button("Phiếu F-204") {
                        draftPath.append(.detail(id: "F-204"))
                    }
                }
                .navigationTitle("Bản nháp")
                .navigationDestination(
                    for: DraftRoute.self
                ) { route in
                    switch route {
                    case .detail(let id):
                        Text("Phiếu " + id)
                    case .attachment(let id):
                        Text("Ảnh " + id)
                    }
                }
            }
            .tabItem {
                Label("Bản nháp", systemImage: "doc.text")
            }
            .tag(AppTab.drafts)

            NavigationStack(path: $syncPath) {
                List {
                    Button("Job J-17") {
                        syncPath.append(.job(id: "J-17"))
                    }
                }
                .navigationTitle("Đồng bộ")
                .navigationDestination(
                    for: SyncRoute.self
                ) { route in
                    switch route {
                    case .job(let id):
                        Text("Job " + id)
                    }
                }
            }
            .tabItem {
                Label("Đồng bộ", systemImage: "arrow.triangle.2.circlepath")
            }
            .tag(AppTab.sync)

            NavigationStack {
                Text("Thiết lập tài khoản")
                    .navigationTitle("Tài khoản")
            }
            .tabItem {
                Label("Tài khoản", systemImage: "person")
            }
            .tag(AppTab.account)
        }
    }
}
~~~

Ví dụ xây các tab độc lập. `draftPath` và `syncPath` vẫn ở scope của `FieldNotesTabs`; khi đổi tab, owner giữ chúng theo vòng đời View hiện tại. **Đây không phải cam kết tự khôi phục sau mọi process termination.** Nếu cần bảo toàn path dài hạn, có cơ chế lưu/restore theo scene và dữ liệu route nhỏ, có kiểm tra session.

### 13.1. Cần định nghĩa hành vi chọn lại tab

Người dùng đang xem F-204 và bấm lại “Bản nháp”. Tùy quy ước sản phẩm:

- giữ nguyên F-204;
- pop về danh sách Bản nháp;
- nếu đã ở root, cuộn về đầu danh sách.

Không giả định `TabView` có một API tự pop route như Android. Muốn chọn lại tab và pop, cần **theo dõi thao tác chọn lại** ở coordinator hoặc custom behavior phù hợp công cụ/nền tảng. Đừng viết một `onChange(of:selectedTab)` rồi tự khẳng định nó bắt được mọi lần chạm lại tab đang chọn: khi giá trị không đổi, callback thay đổi selection có thể không được gọi.

### 13.2. Tab selection không phải quyền truy cập

Đừng tạo tab “Quản trị” chỉ bằng cách kiểm tra một Boolean ở client rồi kết luận role được bảo vệ. Tab chỉ hiển thị lựa chọn UX; domain/backend phải kiểm tra authorization. Khi user logout hoặc đổi account, router cần reset/sanitize stack và modal nhạy cảm, rồi repository mới lấy dữ liệu phù hợp account mới.

## 14. iOS modal: sheet, fullScreenCover, alert và confirmationDialog

Trên iOS, **push vào `NavigationStack`** và **present modal** mang cảm giác tương tác khác nhau. Navigation stack diễn đạt “đi sâu vào một địa điểm”; modal diễn đạt “bắt đầu một tác vụ tạm thời trên ngữ cảnh hiện tại” hoặc “cần đưa ra quyết định trước khi tiếp tục”.

### 14.1. Chọn loại presentation đúng mục đích

| Tình huống | SwiftUI | UIKit tương ứng | Lưu ý |
| --- | --- | --- | --- |
| Xem chi tiết F-204 | `NavigationStack`/`NavigationLink` | `UINavigationController.pushViewController` | Back theo thứ tự push |
| Sửa nhanh ghi chú | `.sheet` | `present` với sheet style | Có điểm Save/Cancel rõ ràng |
| Chụp ảnh hoặc flow nhập liệu toàn màn hình | `.fullScreenCover` nếu phù hợp | `present` fullScreen | Quyền, camera/session lifecycle phải quản lý |
| Xác nhận xóa phiếu | `.alert` hoặc `.confirmationDialog` | `UIAlertController` | Xóa thật chỉ sau xác nhận và kiểm tra domain |
| Menu chọn hành động | `.confirmationDialog` | Action sheet/presentation theo thiết bị | Hệ thống quyết định kiểu hiển thị phù hợp |
| Chọn ảnh/tệp | System picker wrapper | `PHPickerViewController`/`UIDocumentPickerViewController` | Không coi modal là nơi sở hữu file |
| Form nhiều bước có ý nghĩa độc lập | Sheet chứa `NavigationStack` hoặc full-screen flow | Navigation controller presented modally | Có navigation stack **bên trong** một flow modal |

### 14.2. Sheet với item có định danh

Dùng `.sheet(item:)` khi modal được định danh bởi một mục cụ thể; như vậy loại modal và ID của nó được quản lý cùng nhau.

~~~swift
import SwiftUI

struct DraftEditorRequest: Identifiable {
    let id: String
}

struct DraftDetailWithEditor: View {
    let draftID: String
    @State private var editorRequest: DraftEditorRequest?

    var body: some View {
        VStack {
            Text("Chi tiết " + draftID)

            Button("Sửa ghi chú") {
                editorRequest = DraftEditorRequest(id: draftID)
            }
        }
        .sheet(item: $editorRequest) { request in
            NavigationStack {
                DraftEditorModal(draftID: request.id)
            }
        }
    }
}

struct DraftEditorModal: View {
    let draftID: String

    @Environment(\.dismiss) private var dismiss

    var body: some View {
        Form {
            Text("Sửa phiếu " + draftID)

            Button("Đóng") {
                dismiss()
            }
        }
        .navigationTitle("Chỉnh sửa")
        .toolbar {
            ToolbarItem(placement: .cancellationAction) {
                Button("Hủy") {
                    dismiss()
                }
            }
        }
    }
}
~~~

Ví dụ chỉ cho thấy presentation và dismiss, **không thực hiện commit dữ liệu**. Trong ứng dụng thật, nút Lưu phải gọi use case, chờ kết quả ghi bền vững, xử lý lỗi và chỉ dismiss khi policy cho phép. `dismiss()` đóng presentation hiện tại theo environment, không phải API tự lưu ghi chú.

Ưu điểm của `sheet(item:)` so với một Boolean đơn độc là có **ID cụ thể** cho modal. Nếu chỉ cần bật/tắt một sheet không phụ thuộc đối tượng, `.sheet(isPresented:)` vẫn phù hợp.

### 14.3. fullScreenCover và cảnh báo

~~~swift
struct AttachmentFlowHost: View {
    @State private var showCamera = false
    @State private var confirmDelete = false

    var body: some View {
        VStack {
            Button("Chụp ảnh") {
                showCamera = true
            }

            Button("Xóa ảnh", role: .destructive) {
                confirmDelete = true
            }
        }
        .fullScreenCover(isPresented: $showCamera) {
            CameraFlowView(
                onDone: { showCamera = false }
            )
        }
        .confirmationDialog(
            "Xóa ảnh này?",
            isPresented: $confirmDelete,
            titleVisibility: .visible
        ) {
            Button("Xóa", role: .destructive) {
                // Gửi event tới DeleteAttachmentUseCase.
            }
        } message: {
            Text("Hành động này cần được xác nhận.")
        }
    }
}
~~~

`CameraFlowView` là component do dự án cài đặt; cần kiểm tra permission/usage description, khả năng phần cứng và camera session lifecycle. **Modal full-screen không tự xin quyền hoặc bảo đảm ảnh được lưu.** Android tương đương có thể là system picker, full-screen destination hoặc Activity riêng tùy SDK/UI contract.

### 14.4. Đóng sheet bằng gesture khi form chưa lưu

Trên iOS, sheet có thể hỗ trợ kéo xuống để đóng tùy cấu hình/phiên bản. Nếu có dữ liệu chưa lưu, phải có UX rõ:

- Có nút **Hủy** và **Lưu**.
- Khi dirty, cân nhắc `.interactiveDismissDisabled(true)` và cơ chế hỏi xác nhận rõ ràng trước khi đóng bằng nút; việc cấm gesture **không tự tạo hộp thoại xác nhận**.
- Nếu policy cho phép autosave, chỉ báo đã lưu phải phản ánh commit thật.
- Tách “user dismiss UI” và “cancel network request”. Một job upload đã được cam kết không nên bị hủy chỉ vì sheet biến mất.

Hành vi có thể khác trên iPhone/iPad về kích thước/detent/popover. Kiểm thử trên thiết bị đại diện; đừng mặc định sheet luôn trượt lên cùng một chiều hoặc chiếm cùng một tỷ lệ màn hình.

## 15. UIKit: UINavigationController, UITabBarController và present/dismiss

Ứng dụng iOS dùng UIKit, hoặc SwiftUI tích hợp UIKit qua wrapper, vẫn phải hiểu các container nền tảng.

### 15.1. Push và pop theo UINavigationController

~~~swift
import UIKit

final class DraftListViewController: UIViewController {
    func openDraft(id: String) {
        let controller = DraftDetailViewController(draftID: id)
        navigationController?.pushViewController(
            controller,
            animated: true
        )
    }
}

final class DraftDetailViewController: UIViewController {
    let draftID: String

    init(draftID: String) {
        self.draftID = draftID
        super.init(nibName: nil, bundle: nil)
    }

    required init?(coder: NSCoder) {
        fatalError("Use init(draftID:)")
    }
}
~~~

UIKit xử lý navigation bar/back button theo `UINavigationController` khi đặt controller đúng container. View controller không tự là persistence của ID hoặc bản nháp: màn hình chi tiết phải có repository/account owner.

### 15.2. Mỗi tab UIKit có thể sở hữu navigation controller riêng

~~~swift
func makeRootTabs() -> UITabBarController {
    let draftList = DraftListViewController()
    draftList.title = "Bản nháp"

    let draftsNav = UINavigationController(
        rootViewController: draftList
    )
    draftsNav.tabBarItem = UITabBarItem(
        title: "Bản nháp",
        image: UIImage(systemName: "doc.text"),
        tag: 0
    )

    let syncRoot = UIViewController()
    syncRoot.title = "Đồng bộ"

    let syncNav = UINavigationController(
        rootViewController: syncRoot
    )
    syncNav.tabBarItem = UITabBarItem(
        title: "Đồng bộ",
        image: UIImage(systemName: "arrow.triangle.2.circlepath"),
        tag: 1
    )

    let tabs = UITabBarController()
    tabs.viewControllers = [draftsNav, syncNav]
    return tabs
}
~~~

Code là **sườn tạo hierarchy**, chưa có constraints/nội dung màn hình. Mỗi `UINavigationController` quản lý stack riêng và `UITabBarController` chọn container đang hiển thị. Khi dùng SwiftUI `TabView` cùng `NavigationStack`, các khái niệm về owner và lịch sử tương tự, nhưng không nên trộn hai hệ thống điều hướng mà không có coordinator quản lý duy nhất.

### 15.3. Present một modal UIKit

~~~swift
func presentEditor(
    from presenter: UIViewController,
    draftID: String
) {
    let editor = DraftDetailViewController(draftID: draftID)
    let navigation = UINavigationController(
        rootViewController: editor
    )

    navigation.modalPresentationStyle = .pageSheet
    presenter.present(navigation, animated: true)
}
~~~

Ở UIKit, `dismiss(animated:)` đóng một chuỗi modal theo context tương ứng; `popViewController(animated:)` lùi trong navigation stack. **Dismiss khác pop.** Một modal chứa navigation controller có thể push nhiều bước nội bộ nhưng nút “Đóng” vẫn dismiss toàn bộ flow modal; không nên dùng `popViewController` để thay thế.

### 15.4. Nếu dự án vừa SwiftUI vừa UIKit

Đặt một **navigation coordinator** có quyền quyết định ở ranh giới SwiftUI/UIKit. Không để cùng một event Save thành công đồng thời gọi `navController.popBackStack` theo Android-like abstraction và `UINavigationController.popViewController` từ hai nơi khác nhau trong iOS code. “Ai sở hữu trạng thái điều hướng?” phải có một câu trả lời nhất quán cho mỗi luồng.

## 16. Adaptation: iPhone, iPad, Android phone, tablet và cửa sổ

Một giao diện trên màn hình lớn có thể cần **hai cột** thay vì push một màn hình che toàn bộ danh sách. Điều đó không có nghĩa business route thay đổi: vẫn là “đã chọn phiếu F-204”.

### 16.1. SwiftUI NavigationSplitView

Trên các iPad/thiết bị phù hợp và với deployment target hỗ trợ, `NavigationSplitView` có thể hiển thị sidebar/list và detail song song hoặc tự thích ứng về chế độ compact.

~~~swift
import SwiftUI

struct DraftsSplitView: View {
    @State private var selection: String?

    private let ids = ["F-204", "F-205", "F-206"]

    var body: some View {
        NavigationSplitView {
            List(
                ids,
                id: \.self,
                selection: $selection
            ) { id in
                Text("Phiếu " + id)
                    .tag(id)
            }
            .navigationTitle("Bản nháp")
        } detail: {
            if let selection {
                Text("Chi tiết phiếu " + selection)
                    .navigationTitle(selection)
            } else {
                ContentUnavailableView(
                    "Chọn một phiếu",
                    systemImage: "doc.text"
                )
            }
        }
    }
}
~~~

`NavigationSplitView` xuất hiện từ iOS 16; ví dụ `ContentUnavailableView` cần iOS mới hơn (iOS 17), do đó **nếu app hỗ trợ iOS 16, thay nhánh empty bằng `Text("Chọn một phiếu")` hoặc bảo vệ bằng availability**. Không copy nguyên code này vào minimum iOS 16 rồi bỏ qua cảnh báo của compiler. Cũng cần xem lại API selection/binding và trải nghiệm compact mode theo các bản SwiftUI được dự án hỗ trợ.

**Quy tắc:** chọn ID là state; list/detail dùng repository theo ID và account, không chia sẻ trực tiếp ViewModel của một cột cho mọi cửa sổ.

### 16.2. Android adaptive navigation

Trên Android tablet/foldable, Navigation Rail, drawer hoặc list-detail pane có thể phù hợp hơn bottom navigation. Khi dùng các API adaptive của Jetpack, kiểm tra version/dependency và chính sách kích thước cửa sổ hiện hành.

| Bố cục | Điện thoại | Tablet / màn hình rộng |
| --- | --- | --- |
| Top-level sections | Bottom navigation | Navigation rail/drawer tùy chiều rộng |
| List → Detail | Push trong stack | List-detail pane có thể cùng hiển thị |
| Filter nhanh | Bottom sheet | Dialog/popover/side panel tùy framework |
| Chỉnh sửa nhiều bước | Stack/full-screen flow | Có thể dùng pane hoặc modal có navigation riêng |
| Ảnh toàn màn hình | Full-screen destination | Viewer lớn, có thể giữ panel metadata |

Không dùng điều kiện cứng “thiết bị là tablet thì dùng dialog” mà bỏ qua đa cửa sổ, orientation và thay đổi kích thước thực tế. **Navigation state nên theo destination/ID, còn presentation chọn layout theo môi trường**.

## 17. Khôi phục navigation state sau lifecycle changes

Giữ lịch sử không giống giữ dữ liệu. Các lớp cần tách:

| Dữ liệu | Cần khôi phục? | Cơ chế thông thường |
| --- | --- | --- |
| Tab đang chọn | Thường nên nếu khớp UX | Android saveable/nav state; iOS scene-local state/SceneStorage |
| Danh sách route ID trong tab | Khi có ý nghĩa continuity | Android Navigation state; SwiftUI path/state restoration |
| Bộ lọc và scroll nhỏ | Có thể | Android SavedStateHandle/rememberSaveable; iOS @SceneStorage/feature state phù hợp |
| Nội dung phiếu đã lưu | **Bắt buộc theo lời hứa sản phẩm** | Room/SQLite/Core Data/file, load từ repository |
| Ảnh thật | Theo nghiệp vụ | File/URI permission hợp lệ + metadata storage |
| Access token | Không trong route/saved UI state | Auth/credential storage được bảo vệ |
| Trạng thái job chờ sync | Bền vững nếu đã cam kết | Outbox + scheduler theo OS |
| Đối tượng ViewModel, camera session | Không thể giữ xuyên process death | Tạo lại khi app/scene/destination được dựng lại |

### 17.1. Android

`rememberNavController` và thư viện Navigation có thể lưu/khôi phục back stack dưới cơ chế saved state. Với multiple back stacks, cần dùng API save/restore thích hợp cho từng tab. Mỗi destination có `SavedStateHandle` riêng theo owner/lifecycle, nhưng không nên đưa entity lớn vào đó.

**Những điểm giới hạn:**

- Android có thể kết thúc process nền mà không gọi `onDestroy()`.
- Việc restore task/back stack phụ thuộc cách app bị đóng, system lifecycle và điều kiện task.
- Force-stop, người dùng loại task và system process kill **không tương đương**.
- Nếu app được mở bằng deep link/notification, lịch sử có thể được xây mới theo entry point thay vì restore đúng stack cũ.
- ID còn trong route không chứng minh phiếu còn tồn tại hay người dùng còn có quyền.

### 17.2. SwiftUI và scene-level state

`@State` và đường `NavigationStack(path:)` sống theo identity của View; không phải bằng chứng khôi phục sau mọi process death. Nếu cần giữ lựa chọn tab hoặc path, cân nhắc cơ chế per-scene như `@SceneStorage`, state restoration hoặc persistent store dành cho route keys nhỏ.

Mẫu ý tưởng (độc lập với UI framework):

~~~text
SceneNavigationSnapshot {
  schemaVersion: 1
  selectedTab: "drafts"
  draftsPath: [
    { kind: "detail", id: "F-204" }
  ]
  presentedModal: null
}
~~~

Khi dựng lại scene:

1. Đọc snapshot nhỏ, parse có kiểm tra version và giới hạn kích thước.
2. Xác minh route kind/ID hợp lệ, không nhận object tùy ý từ storage.
3. Khôi phục session trước khi truy vấn dữ liệu nhạy cảm.
4. Nếu user chưa đăng nhập, hiển thị auth flow và giữ pending destination theo policy.
5. Nếu phiếu đã bị xóa hoặc user không còn quyền, bỏ route không hợp lệ hoặc hiển thị NotFound/AuthRequired an toàn.
6. Chỉ hiển thị UI từ dữ liệu repository hiện tại, không tin snapshot chứa data cũ.

Ví dụ `DraftRoute: Codable` cho phép encode một mảng route có kiểu. Nếu dùng `NavigationPath` nhiều kiểu, chỉ những element hỗ trợ mã hóa phù hợp mới được lưu dưới dạng codable representation; không giả định mọi object trong path đều serialize được.

### 17.3. Không restore mọi modal bằng mọi giá

Một dialog xóa đang mở trước khi process chết thường có thể được bỏ qua khi khôi phục để tránh nguy cơ người dùng vô tình xác nhận thao tác phá hủy. Một flow tạo phiếu chưa hoàn thành có thể cần được phục hồi nếu đã commit draft ID và state lưu ngoại tuyến. **Quyết định restore dựa trên giá trị nghiệp vụ, không vì thư viện có thể serialize trạng thái Boolean.**

## 18. Deep link và notification: một yêu cầu điều hướng đầu vào

Deep link, push notification và widget đều có thể yêu cầu “mở F-204”, nhưng chúng đến từ các nguồn và vòng đời khác nhau. Một thiết kế vững có thể chuẩn hóa:

~~~text
External URI / Notification Intent / User tap
    -> parse & validate
    -> NavigationRequest.OpenDraft("F-204")
    -> Auth/session gate
    -> Permission + authorization check
    -> Choose top-level tab / reconstruct path
    -> Load DraftRepository by ID
    -> Render Loading / Ready / NotFound / AuthRequired
~~~

### 18.1. Một request chưa được phép không phải route đích đã hợp lệ

Người dùng mở link F-204 từ email khi chưa login. App có thể đưa vào màn hình đăng nhập và giữ **pending route ID nhỏ**; sau login, phải kiểm tra quyền với account hiện tại. Nếu login vào account không có quyền, không được mở dữ liệu từ cache của account trước.

Không lưu pending route chứa token nhạy cảm. Nếu pending route có hạn dùng hoặc chỉ được xác thực một lần, kiểm tra hết hạn và loại bỏ sau khi thực hiện/từ chối.

### 18.2. Tránh duplicate navigation

Nếu Android Activity nhận `onNewIntent`, iOS app/scene nhận thêm URL hoặc user nhấn notification hai lần, router cần tránh push hai destination F-204 giống nhau nếu UX không mong muốn.

Các chính sách có thể là:

- Nếu F-204 đang ở top: không push thêm.
- Nếu F-204 đã nằm trong stack: pop về đó hoặc điều hướng tới vị trí mới theo contract.
- Nếu người dùng đang sửa F-205 chưa lưu: hiện xác nhận trước khi bỏ thay đổi.
- Nếu cùng ID nhưng account khác: reset/không mở cho đến khi auth phù hợp.
- Nếu link mở một màn hình đầy đủ khác: thiết lập stack tối thiểu để Back/Up vẫn hợp lý.

Không có một chính sách áp được cho mọi sản phẩm; **ghi quy tắc trong navigation contract và test**.

### 18.3. Android App Links và iOS Universal Links

- **Android App Links:** liên kết HTTPS được xác minh theo domain và Android intent filter/manifest, sau đó app validate URI, session và business authorization.
- **iOS Universal Links:** domain/app association và entitlement cho phép hệ thống route tới app khi đủ điều kiện, nhưng vẫn phải parse URL và kiểm tra quyền nghiệp vụ.
- Nếu link không được OS chuyển tới app, có thể mở web/fallback theo chính sách; không coi đó là sự cố logic route trong app trước khi kiểm tra cấu hình domain.
- Với cả hai nền tảng, **domain verification không chứng minh user đã đăng nhập**.

## 19. Điều hướng và bảo mật khi đăng xuất/chuyển tài khoản

Trong FieldNotes, tài khoản A đang mở phiếu F-204 và một modal xem ảnh. Sau đó user đăng xuất, B đăng nhập. Nếu app chỉ thay nhãn tab Tài khoản mà giữ các screen ViewModel/back stacks cũ, phiếu của A có thể xuất hiện lại.

Một quy trình an toàn:

1. Auth/session service chuyển sang trạng thái logout và cắt luồng dữ liệu nhạy cảm của A.
2. Dismiss modal chứa dữ liệu A; ngừng preview/camera/location do A sở hữu.
3. Reset hoặc sanitize các stack/route và state UI nhạy cảm theo UX contract.
4. Dọn hoặc phân vùng cache và pending operations theo account/tenant.
5. Sau khi B login, repository chỉ truy vấn dữ liệu B; backend xác minh authorization thật.
6. Nếu hệ thống cố restore route F-204, phải kiểm tra B có quyền; nếu không, không hiển thị nội dung A.

| Sai lầm | Hậu quả | Biện pháp |
| --- | --- | --- |
| Route chứa nguyên DraftEntity của A | Dữ liệu A tồn tại trong saved UI state | Chỉ giữ ID, tải theo auth hiện hành |
| Cache key là draftId không có account/tenant | Trả nhầm dữ liệu giữa user | Namespace cache và kiểm tra session |
| Deep link mở chi tiết trước khi auth resolve | Lộ nội dung hoặc màn hình nháy dữ liệu cũ | Auth gate trước khi render sensitive content |
| Dismiss modal làm hủy upload A giữa chừng | Mất cam kết đồng bộ | Business queue có policy logout riêng |
| Chỉ ẩn nút admin trong tab | Không có server authorization | Backend enforce quyền cho từng operation |
| Saved path được tin vô điều kiện | Đưa user đến route đã bị thu hồi | Parse, validate, re-authorize và fallback |

Một navigation state đẹp không thể thay thế bảo mật ở tầng dữ liệu.

## 20. Modal, form chưa lưu và công việc nền

Một quy tắc cần thiết kế xuyên hai nền tảng:

> **User rời một màn hình không đồng nghĩa user hủy một nghiệp vụ đã được cam kết.**

Ví dụ nhấn **Lưu ngoại tuyến** trong sheet sửa F-204, ứng dụng đang ghi database:

- Nếu chưa commit, modal cần hiện “Đang lưu” hoặc giữ một owner có hợp đồng xử lý việc rời đi; không báo “Đã lưu” rồi dismiss ngay.
- Nếu commit thành công, có thể đóng sheet rồi cập nhật detail từ repository.
- Nếu commit thất bại do thiếu dung lượng, giữ error và khả năng thử lại; không giả định đóng modal nghĩa là đã xong.
- Nếu đã commit dữ liệu PENDING và đề nghị upload, việc đóng sheet không được tự xóa job.
- Nếu process chết khi lưu, chỉ dữ liệu đã được ghi bền vững mới có thể khôi phục; navigation snapshot không thay transaction.

### 20.1. Ranh giới UI-task và business-task

~~~mermaid
flowchart TD
    UI["Editor modal / Draft detail"] --> CANCEL["Đóng modal: hủy preview, listener, UI timer"]
    UI --> SAVE["SaveClicked: use case"]
    SAVE --> DB["Commit bản nháp + revision + PENDING"]
    DB --> JOB["Enqueue/reconcile công việc nền"]
    JOB --> API["Backend + idempotency"]
    API --> RESULT["Repository nhận kết quả đúng revision"]
    RESULT --> DETAIL["Chi tiết/Tab khác đọc lại State"]
~~~

Android dùng WorkManager cho công việc có thể hoãn cần persistence theo contract; iOS chọn BackgroundTasks/background URLSession/OS API phù hợp với giới hạn của hệ thống. **Navigation route không phải scheduler**. Đừng giữ một Activity, `NavBackStackEntry`, `UIViewController` hay SwiftUI View để Worker/background handler có thể sử dụng sau này.

### 20.2. Đóng dialog khi request đã gửi server

Một POST xóa phiếu đã gửi nhưng client bị cancel khi user Back **không chứng minh server chưa xử lý**. Với operation có side effect, dùng operation ID, idempotency và trạng thái đối soát; không tự gửi lại vô hạn do navigation pop/push.

## 21. Navigation state, ViewModel lifetime và resource cleanup

### 21.1. Android

`NavBackStackEntry` có lifecycle và owner cho `ViewModelStore`/`SavedStateHandle`. Một ViewModel có thể sống khi destination còn trong back stack ngay cả khi màn hình không còn foreground. Việc **pop** destination khác với tạm che bởi modal hoặc chuyển tab.

Lưu ý:

- `collectAsStateWithLifecycle` giúp UI chỉ collect theo lifecycle phù hợp, nhưng không làm business job bền vững.
- `LaunchedEffect(routeId)` có thể hủy/restart khi destination/key thay đổi; không gắn commit nghiệp vụ chỉ vào effect UI.
- Dialog/Modal có thể làm destination bên dưới tạm bị giới hạn lifecycle hoặc tạm ngừng tương tác.
- Khi destination bị pop, màn hình phải không còn để lại camera listener, location updates hoặc timer thuộc riêng nó.
- Với multiple back stacks, một tab không active có thể còn state đã lưu/đang tồn tại theo thiết kế; quản lý resource theo visibility/lifecycle, không chỉ xem object vẫn ở stack là đủ để chạy camera.

### 21.2. iOS

`NavigationStack` path diễn đạt nơi đang đứng, không phải life support cho `Task`. Một `@StateObject` gắn với View có thể sống theo identity của View, trong khi resource camera/location cần stop ở thời điểm không còn sử dụng.

- `.task(id:)` thích hợp cho fetch dùng trong view, có cancellation khi ID/view thay đổi.
- `onDisappear` có thể xảy ra khi đổi tab hoặc present nội dung khác; không nhất thiết owner dữ liệu đã chết.
- `scenePhase` liên quan scene active/inactive/background, không đồng nghĩa một sheet bị dismiss.
- Một tab không active vẫn có state/path theo owner, nhưng **không nên tiếp tục quét camera chỉ vì nó còn trong TabView**.
- Tệp và bản nháp đã lưu cần persistent store, không được đặt toàn bộ trong `@State` chỉ để dễ điều hướng.

**Dọn resource theo owner thật, không theo một callback duy nhất**.

## 22. Kiểm thử navigation: contract quan trọng hơn animation

Một bộ test có ý nghĩa cần đo trạng thái và hành vi người dùng:

| Kịch bản | Kỳ vọng Android | Kỳ vọng iOS |
| --- | --- | --- |
| Mở F-204 từ Bản nháp | Push detail, Back về danh sách | NavigationStack push, swipe/back về danh sách |
| Chuyển Bản nháp → Đồng bộ → Bản nháp | Theo policy multi-back-stack đã chọn | Mỗi tab giữ path riêng nếu app thiết kế vậy |
| Mở filter modal rồi dismiss | Sheet/dialog đóng, destination bên dưới còn nguyên | Sheet/confirmation đóng, navigation path giữ nguyên |
| Nhấn Back khi form dirty | Prompt, không mất dữ liệu âm thầm | Cancel/Save hoặc ngăn interactive dismiss theo UX |
| Mở URL F-204 khi chưa login | Auth gate, không lộ dữ liệu | Auth gate, không lộ dữ liệu |
| Mở URL F-204 hai lần | Không tạo hai detail trùng không chủ đích | Không append route trùng không chủ đích |
| Xoay màn hình | Stack/tab/state UI được khôi phục khi phù hợp | Layout và view state/scene theo contract |
| System process death | Route có thể restore; dữ liệu đọc lại Room | Scene/path có thể restore theo policy; dữ liệu đọc store |
| Logout A → login B | Reset/sanitize route A, auth lại | Reset paths/modals của A, auth lại |
| Tablet/iPad multitask | Rail/list-detail và Back hợp lý | Split View/multiwindow, scene owner độc lập |

### 22.1. Android Compose UI test

Với Navigation Compose 2, test có thể dựng `TestNavHostController`/`ComposeNavigator` hoặc UI rule với graph testable. Test top-level navigation bằng selectors có semantics rõ và assert current route/back stack.

Sườn minh họa (đoạn test method, không phải toàn bộ file test):

~~~kotlin
@Test
fun openDraftThenBackReturnsToDrafts() {
    // Giả định test đã cung cấp composeRule,
    // testNavController và AppNavHost phù hợp.

    composeRule.setContent {
        AppNavHost(testNavController)
    }

    composeRule.onNodeWithText("Phiếu F-204")
        .performClick()

    composeRule.runOnIdle {
        assertEquals(
            "draft/{draftId}",
            testNavController
                .currentDestination
                ?.route
        )
    }

    composeRule.runOnIdle {
        testNavController.popBackStack()
    }

    composeRule.runOnIdle {
        assertEquals(
            "drafts",
            testNavController.currentDestination?.route
        )
    }
}
~~~

Đây là **test skeleton**: app phải định nghĩa đúng UI fixture, `DraftListScreen` có node click được với text mong muốn và test controller được khởi tạo đủ navigator. Nếu không, test thất bại vì setup chứ không phản ánh lỗi navigation. Với Navigation 3, test state holder/back-stack keys và `NavDisplay` theo API riêng của Navigation 3; không dùng TestNavHostController của Nav2 như thể dùng được cho cả hai.

### 22.2. XCTest/XCUITest trên iOS

Sườn với fixture test được inject có kiểm soát:

~~~swift
import XCTest

final class NavigationUITests: XCTestCase {
    func testTabSwitchKeepsDraftDetail() {
        let app = XCUIApplication()
        app.launchArguments = ["-ui-testing", "-fixture", "draft-F204"]
        app.launch()

        app.buttons["draft.open.F-204"].tap()
        app.tabBars.buttons["Đồng bộ"].tap()
        app.tabBars.buttons["Bản nháp"].tap()

        XCTAssertTrue(
            app.staticTexts["Chi tiết F-204"]
                .waitForExistence(timeout: 5)
        )
    }
}
~~~

`-ui-testing`/`-fixture` và `draft.open.F-204` **không phải flag/identifier mặc định**; app test phải cấu hình fixture và `accessibilityIdentifier` tương ứng. Nếu app chỉ hiển thị `Text("Phiếu F-204")` chứ không có label `Chi tiết F-204`, assertion cũng phải khớp UI thật. UI test cho hành vi tab restoration phải chạy trên một cấu hình có policy rõ.

### 22.3. Test không chỉ chụp ảnh

Ảnh screenshot đẹp không chứng minh:

- Hành động Back thực sự pop đúng destination.
- Modal không thể bỏ qua dirty-check bằng gesture.
- Multi-stack giữ/khôi phục theo policy.
- Deep link không bypass login/authorization.
- Process death không làm mất bản nháp đã commit.
- Logout không hiển thị dữ liệu account trước.
- Job nền không tự bị hủy vì user đổi tab.

Viết assertions với route/state ID, session, database revision và UI semantics; snapshot chỉ là lớp bổ trợ cho layout.

## 23. Accessibility và cử chỉ điều hướng nền tảng

| Yếu tố | Android | iOS |
| --- | --- | --- |
| Quay lại | System Back/predictive back, Up button khi cần | Back button, swipe-back theo NavigationStack/UIKit |
| Chuyển khu vực | Bottom nav, rail/drawer tùy layout | Tab bar/TabView, đôi khi sidebar/split view |
| Đóng modal | Back, tap outside/swipe nếu policy cho phép, nút close | Dismiss, sheet gesture, Cancel/Done |
| Screen reader | TalkBack semantics, content description/role | VoiceOver accessibility label/traits |
| Tương tác nhiều cửa sổ | Multiwindow/large screen | iPad multi-scene/multitasking |
| Font lớn | Font scale, responsive layout/scroll | Dynamic Type, không cắt navigation labels |
| Keyboard | Physical back/escape theo môi trường, focus management | Keyboard shortcuts/Escape khi app hỗ trợ |

**Không giấu đường đóng modal duy nhất sau gesture không thể khám phá.** Nếu tác vụ có form hoặc quyền, hiển thị nút Hủy/Lưu rõ ràng và diễn giải hệ quả của việc đóng. Với người dùng screen reader, chuyển màn hình phải có tiêu đề/điểm focus hợp lý để họ biết đang ở đâu.

### 23.1. Tab/icon cần label ngữ nghĩa

Icon “đám mây” không đủ diễn giải tab Đồng bộ cho mọi người dùng. Dùng label text, selected state và accessibility semantics. Các badge số lượng phiếu pending cần tránh đọc như số ngẫu nhiên; cung cấp mô tả hợp lý, không đưa ID/PII vào accessibility identifier.

### 23.2. Modal focus và keyboard

Khi dialog xuất hiện, tương tác bên dưới không nên vô tình nhận input theo cách gây tác động ngoài ý muốn. Sau dismiss, focus nên trở về nơi hợp lý. Với form dài, keyboard không được che nút Save/Cancel; cần test trên điện thoại nhỏ và iPad với hardware keyboard.

## 24. Sai lầm phổ biến khi thiết kế navigation

| Sai lầm | Hậu quả | Cách sửa |
| --- | --- | --- |
| Dùng một stack cho mọi tab mà không có policy | Đổi tab làm mất/ngắt history | Multi-back-stack hoặc per-tab paths/owner |
| Push một root mới mỗi lần nhấn bottom nav | Duplicate destination, Back dài bất thường | `launchSingleTop` và save/restore theo graph |
| Coi tab như một modal | UX khó đoán, thiếu khu vực ngang cấp | Dùng top-level navigation đúng nền tảng |
| Modal xác nhận chỉ là nút Back tùy ý | Dữ liệu chưa lưu có thể mất | Dirty-check/Cancel/Save và dismiss policy |
| Truyền entity/bitmap/token qua route | Dữ liệu stale, IPC/state quá lớn, rủi ro lộ bí mật | Truyền ID nhỏ, fetch repository theo session |
| Route parse ID nhưng không authorize | Deep link mở dữ liệu của user khác | Auth gate + backend authorization |
| Restore mọi modal và action sau process death | Có thể lặp thao tác phá hủy | Restore chọn lọc, idempotency và user confirmation |
| NavController được gọi trực tiếp trong Content Preview | UI khó preview/test | Nhận callback, Route giữ controller |
| SwiftUI body tự append path khi state ready | Re-render có thể push trùng | Event/coordinator điều hướng có kiểm soát |
| `onAppear` luôn upload khi mở detail | Reopen/dismiss gây upload lặp | Business queue, persistent status và idempotency |
| Dismiss sheet được coi là save thành công | Người dùng mất dữ liệu | Chỉ đóng khi use case commit/UX cho phép |
| `NavigationView` dùng thẳng thay `NavigationStack` không xét target | Hành vi/code không đồng nhất theo iOS | Kiểm tra availability/deployment target và fallback |
| Trộn Navigation Compose 2 API với Nav3 DSL | Build hoặc lifecycle/back stack sai | Chọn một API family cho flow và test tương ứng |
| Dùng một navigation path toàn cục cho mọi scene iPad | Cửa sổ A điều hướng làm cửa sổ B thay đổi | Scene-level router/path và business state dùng chung có kiểm soát |
| Chặn System Back vô điều kiện | Phá predictive back và Accessibility | Dùng dispatcher/library; intercept có chủ đích |
| Navigation state được coi là DB | Mất nội dung khi task bị xóa | Room/Core Data/file là nguồn nghiệp vụ bền vững |
| Dùng modal mở camera nhưng không stop session | Camera tiêu tốn tài nguyên sau dismiss | Lifecycle owner điều khiển stop/permission |
| Logout chỉ thay tab nhưng giữ path cũ | Rò dữ liệu người dùng | Clear/sanitize routes, session/cache separation |

## 25. Case Study tổng hợp: FieldNotes và phiếu F-204

### 25.1. Yêu cầu

Ứng dụng `FieldNotes` có ba tab. Người dùng:

1. Mở Bản nháp, chọn F-204.
2. Mở modal sửa ghi chú và bấm Lưu ngoại tuyến.
3. Chuyển sang Đồng bộ, mở job J-17.
4. Quay về Bản nháp; cần đến lại F-204 nếu chính sách giữ stack.
5. Nhận notification mở F-205.
6. Đăng xuất và đăng nhập bằng account khác.
7. Đóng ứng dụng, được hệ thống tạo process/scene mới.

**Dữ liệu mẫu là giả**, không đại diện hệ thống hay tài khoản thật.

### 25.2. Navigation contract đề xuất

| Điểm vào | Hành vi | Business rule |
| --- | --- | --- |
| Bản nháp → F-204 | Push chi tiết vào drafts stack | Repository kiểm tra quyền account |
| Mở editor | Present modal chứa edit form | Unsaved policy, commit trước khi báo lưu |
| Lưu thành công | Dismiss editor, detail phản ánh dữ liệu Room/Core Data | Revision mới PENDING; có reconciliation |
| Sang Đồng bộ | Select tab Sync, giữ drafts stack | Không hủy công việc upload đã commit |
| Mở job J-17 | Push job detail trong sync stack | Không lộ dữ liệu account khác |
| Trở về Bản nháp | Restore drafts stack tới F-204 | Nếu data đã xóa/không quyền thì fallback an toàn |
| Notification F-205 | Parse/validate, deduplicate, chọn Drafts + detail | Auth gate và authorization |
| Logout | Reset paths/modals/session-sensitive state | Tách data/cache/jobs theo account |
| Process death | Khôi phục route IDs khi policy/OS cho phép | Nội dung phiếu tải lại từ storage |

### 25.3. Sơ đồ state và dữ liệu

~~~mermaid
flowchart LR
    NAV["Navigation State"] -->|"tab/draftId/modal"| UI["UI"]
    STORE["Persistent Draft Store"] -->|"draftId + active account"| VM["Screen ViewModel"]
    VM -->|"UI State"| UI
    UI -->|"SaveClicked"| UC["SaveDraftUseCase"]
    UC --> STORE
    UC --> OUTBOX["PENDING jobs"]
    OUTBOX --> BG["OS background scheduling"]
    BG --> API["HTTPS backend"]
    API --> STORE
    AUTH["Session/Auth"] --> VM
    AUTH --> UC
    LINK["Deep link/Notification"] --> ROUTER["Router + validation"]
    ROUTER --> AUTH
    ROUTER --> NAV
~~~

**Bốn kiểm soát quan trọng**:

- Navigation state chỉ giữ route và presentation, không giữ toàn bộ dữ liệu.
- Modal editor xử lý dirty state và xác nhận lưu; đóng không mặc nhiên commit.
- Business queue và dữ liệu local được giữ bất kể người dùng đổi tab.
- Auth/session kiểm soát cả route selection lẫn truy cập dữ liệu, nhất là sau logout/deep link.

### 25.4. Acceptance criteria có thể kiểm tra

1. Chuyển tab qua lại đúng chính sách, không tạo root trùng.
2. Back đóng modal trước khi pop màn hình nếu phù hợp.
3. Form dirty không mất ghi chú âm thầm khi user Back/swipe.
4. Sau save, UI chỉ báo “Đã lưu offline” khi commit thành công; trạng thái SYNCED chỉ sau server ack đúng revision.
5. Một notification được nhận hai lần không tạo hai detail route trùng ngoài ý muốn.
6. Sau process/scene restore, F-204 có thể được nạp từ persistent store hoặc thông báo bị xóa/không có quyền.
7. Logout A rồi login B không để lại màn hình/ảnh của A.
8. Camera/modal resource được dừng đúng lifecycle; công việc upload không bị cancel chỉ vì tab khác được chọn.
9. UI tests xác minh hành vi, không chỉ screenshot của từng màn hình.
10. Bố cục, focus và hệ thống Back/VoiceOver/TalkBack hoạt động trên các thiết bị mục tiêu.

## 26. Bài tập thực hành

**Bài A — Phân loại navigation.** Một ứng dụng có danh sách phiếu, chi tiết phiếu, ba khu vực chính, form thêm ảnh và dialog xác nhận xóa. Hãy chọn stack, tab, sheet hay alert cho từng chức năng và giải thích Back/dismiss mong đợi.

**Bài B — Multiple back stacks Android.** Người dùng đang ở `draft/F-204`, chuyển tab Đồng bộ rồi quay lại. Phân tích ý nghĩa của `popUpTo(...){ saveState=true }`, `launchSingleTop=true` và `restoreState=true`. Nếu người dùng chạm lại tab Bản nháp, hãy nêu ít nhất hai chính sách hợp lý.

**Bài C — Navigation Compose 2 và Navigation 3.** Hãy giải thích khác nhau giữa `NavController/NavHost` và state-backed keys/`NavDisplay`. Vì sao không được sao chép `composable(route)` vào Nav3 `entryProvider`? State holder cần lưu gì khi app muốn giữ lịch sử tab?

**Bài D — SwiftUI TabView.** Một app đặt `NavigationStack` ngoài toàn bộ `TabView` và dùng một `@State var path` chung cho cả ba tab. Người dùng mở F-204 rồi chuyển sang Sync. Hãy nêu rủi ro và sửa bằng path riêng theo tab.

**Bài E — Modal với form dirty.** Trên iOS user kéo xuống để đóng sheet khi chưa lưu; trên Android user Back. Thiết kế Save/Cancel/confirm và điều kiện chỉ báo “Đã lưu”; làm sao bảo đảm hoạt động đúng khi process chết giữa lúc ghi?

**Bài F — Deep link chưa đăng nhập.** App nhận `https://links.example.invalid/draft/F-204` khi session trống. Thiết kế luồng login rồi mở phiếu; xử lý ID sai, account B không có quyền, notification trùng và Back từ link.

**Bài G — Tablet/iPad adaptive.** Trên iPhone chi tiết được push, trên iPad list-detail hiển thị đồng thời. Hãy xác định state chung nào được giữ độc lập layout và khi nào chọn NavigationSplitView/Navigation rail.

**Bài H — Test thực tế.** Đề xuất test matrix gồm switching tabs, Back/Up, dismiss modal, deep link, permission denied, process death, logout/account switch và background sync, phân chia unit/integration/UI/device test.

<details>
<summary>Gợi ý tự đối chiếu</summary>

- **A:** Top-level khu vực là tab; danh sách → chi tiết là push; thêm ảnh hoặc sửa nhanh là sheet/modal; xác nhận xóa là alert. Back đóng lớp nổi nếu hợp lý, rồi mới pop detail.
- **B:** `saveState` giữ trạng thái khi pop tới start; `restoreState` cho phép khôi phục khi điều hướng lại; `launchSingleTop` tránh tạo thêm bản trùng ở top. Chính sách reselect: giữ detail hoặc pop về root, phải ghi rõ và kiểm thử.
- **C:** Nav2 dùng `NavController` điều khiển graph/back stack; Nav3 app quản lý keys và NavDisplay phản ánh state. Hai DSL khác phiên bản/cấu trúc; tab cần state holder giữ selected tab và stack cho từng khu vực, với cơ chế save/restore nếu cần.
- **D:** Path chung dễ trộn lịch sử giữa tab; đặt NavigationStack trong mỗi TabView child, giữ `draftPath`/`syncPath` riêng và không dùng path làm database.
- **E:** Có nút Save/Cancel, dirty-check, xác nhận khi bỏ, không giả định swipe dismiss là save. Save đã commit vào persistent store trước khi báo thành công; sheet bị hủy không được coi là rollback mạng.
- **F:** Parse scheme/host/path, giữ pending route ID nhỏ, auth trước, backend authorize theo account, deduplicate và xây stack hợp lý. Không tự xóa phiếu theo query parameter.
- **G:** Selection ID và quyền truy cập phiếu là state độc lập layout; iOS NavigationSplitView với fallback version phù hợp, Android adaptive layouts theo window size chứ không chỉ tên thiết bị.
- **H:** Unit test parser/route policy; UI tests cho thao tác tabs/modal/back; integration cho storage/auth; device/OS tests cho process death, permission, multiwindow và background behavior.

</details>

## 27. Checklist trước khi phát hành

**Kiến trúc điều hướng**

- [ ] Định nghĩa rõ top-level tabs, nested stacks, modal flows và loại dialog.
- [ ] Route chỉ chứa tham số nhỏ; không chứa token, ảnh lớn hay entity nhạy cảm.
- [ ] Mỗi tab có lịch sử riêng nếu sản phẩm yêu cầu; tab reselect behavior được ghi rõ.
- [ ] Không trộn API Navigation Compose 2 với Navigation 3 trong cùng một flow.
- [ ] SwiftUI NavigationStack/TabView tương thích deployment target; có fallback nếu hỗ trợ OS cũ.
- [ ] Android Back/Up và iOS swipe-back/dismiss đúng hành vi nền tảng.
- [ ] Modal dirty state có Save/Cancel/confirm; kết quả save được kiểm chứng trước khi báo thành công.
- [ ] Navigation event không được phát từ code render mỗi lần recomposition/body evaluation.

**Bảo mật và dữ liệu**

- [ ] Deep link/notification được parse và validate; session/backend authorize trước khi đọc phiếu.
- [ ] Có xử lý link mở hai lần, ID không tồn tại và dữ liệu thuộc account khác.
- [ ] Logout/account switch reset/sanitize paths, modals, cache và pending navigation.
- [ ] Business data dùng Room/SQLite/Core Data/file; route/saved UI state không thay persistent store.
- [ ] Background upload có owner/persistent queue riêng, không phụ thuộc view/tab đang hiển thị.
- [ ] Các permission camera/location/URI được kiểm tra lại khi cần; modal không tự cấp quyền.

**Trải nghiệm và kiểm thử**

- [ ] Back đóng đúng modal rồi quay stack; dirty-check không bị gesture bỏ qua.
- [ ] Tab switching/reselect giữ hoặc reset lịch sử đúng policy.
- [ ] Preview có trạng thái list/detail/modal/permission/offline tương ứng.
- [ ] Test deep link, notification, state restoration và process death theo từng OS.
- [ ] Test trên iPhone/iPad/Android phone/tablet và multiwindow nếu sản phẩm hỗ trợ.
- [ ] TalkBack/VoiceOver có label/focus và nút đóng/hành động dễ tìm.
- [ ] Release/TestFlight/production-like build được kiểm tra ngoài IDE Preview.
- [ ] Không có UI test fixture hoặc debug route có thể bypass quyền ở bản phát hành.

## 28. Tổng kết

- **Navigation stack** mô tả lịch sử tiến/sâu và quay lại; **tab** chọn khu vực ngang cấp; **modal** diễn đạt tác vụ tạm có đường đóng và quy tắc dữ liệu chưa lưu rõ.
- Trên Android, Navigation Compose 2 sử dụng `NavController/NavHost` và có cơ chế **saveState/restoreState** cho nhiều back stacks. Navigation 3 làm rõ app sở hữu keys/back stack, còn `NavDisplay` biến chúng thành UI.
- Trên iOS, `NavigationStack(path:)` và `navigationDestination` hỗ trợ route values; `TabView` với NavigationStack/path riêng giúp giữ lịch sử từng tab khi sản phẩm cần. `sheet`, `fullScreenCover` và `confirmationDialog` có vai trò khác nhau.
- **Back/dismiss không đồng nghĩa business cancel**. Lưu ngoại tuyến, đồng bộ và authorization thuộc các tầng bền vững, không phụ thuộc view được push hay modal trình bày.
- **State restoration có điều kiện**: chỉ khôi phục ID/route nhỏ được phép, đọc dữ liệu mới từ repository và bảo vệ phiên đăng nhập; không coi saved stack là database.
- **Deep link và notification là đầu vào không tin cậy**: parse/validate, auth gate, deduplicate và chỉ mở dữ liệu sau kiểm tra quyền.
- **Thiết kế theo nền tảng** phải tôn trọng Android System Back/predictive back, iOS navigation/dismiss, iPad adaptive/multiple scenes và các giới hạn lifecycle.
- **Test đúng điều hướng** nghĩa là kiểm tra route/state, tab history, modal dirty, login/deep link, process death và resource cleanup — không chỉ ảnh chụp màn hình.

Một luồng điều hướng tốt khiến người dùng **luôn hiểu mình đang ở đâu, quay lại thế nào và hành động nào đã thực sự hoàn tất**. Điều hướng càng rõ ràng, ứng dụng càng dễ kiểm thử, phục hồi và an toàn khi hoạt động trong điều kiện mạng không ổn định hoặc hệ điều hành thay đổi vòng đời.

## Tài liệu tham khảo chính thức

- Android Developers — [Navigation: back stack](https://developer.android.com/guide/navigation/backstack).
- Android Developers — [Multiple back stacks](https://developer.android.com/guide/navigation/backstack/multi-back-stacks).
- Android Developers — [Navigation with Compose](https://developer.android.com/develop/ui/compose/navigation).
- Android Developers — [Nested graphs](https://developer.android.com/guide/navigation/design/nested-graphs).
- Android Developers — [Navigation 3 basics](https://developer.android.com/guide/navigation/navigation-3/basics).
- Android Developers — [Navigation 3: Common UI recipe](https://developer.android.com/guide/navigation/navigation-3/recipes/common-ui).
- Android Developers — [Navigation 3: Bottom sheet recipe](https://developer.android.com/guide/navigation/navigation-3/recipes/bottomsheet).
- Android Developers — [Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states).
- Android Developers — [Handle the system Back button](https://developer.android.com/guide/navigation/custom-back).
- Android Developers — [App Links](https://developer.android.com/training/app-links).
- Android Developers — [Adaptive layouts in Compose](https://developer.android.com/develop/ui/compose/layouts/adaptive).
- Android Developers — [WorkManager and persistent work](https://developer.android.com/develop/background-work/background-tasks/persistent).
- Apple Developer — [Understanding the navigation stack](https://developer.apple.com/documentation/swiftui/understanding-the-navigation-stack).
- Apple Developer — [NavigationStack](https://developer.apple.com/documentation/swiftui/navigationstack).
- Apple Developer — [TabView](https://developer.apple.com/documentation/swiftui/tabview).
- Apple Developer — [NavigationSplitView](https://developer.apple.com/documentation/swiftui/navigationsplitview).
- Apple Developer — [Migrating to new navigation types](https://developer.apple.com/documentation/swiftui/migrating-to-new-navigation-types).
- Apple Developer — [sheet](https://developer.apple.com/documentation/swiftui/view/sheet(ispresented:ondismiss:content:)).
- Apple Developer — [fullScreenCover](https://developer.apple.com/documentation/swiftui/view/fullscreencover(ispresented:ondismiss:content:)).
- Apple Developer — [confirmationDialog](https://developer.apple.com/documentation/swiftui/view/confirmationdialog(_:ispresented:titlevisibility:actions:message:)).
- Apple Developer — [UINavigationController](https://developer.apple.com/documentation/uikit/uinavigationcontroller).
- Apple Developer — [UITabBarController](https://developer.apple.com/documentation/uikit/uitabbarcontroller).
- Apple Developer — [Restoring your app's state with SwiftUI](https://developer.apple.com/documentation/swiftui/restoring-your-app-s-state-with-swiftui).
- Apple Developer — [Universal Links](https://developer.apple.com/documentation/xcode/supporting-universal-links-in-your-app).
- Apple Developer — [BackgroundTasks](https://developer.apple.com/documentation/backgroundtasks).

