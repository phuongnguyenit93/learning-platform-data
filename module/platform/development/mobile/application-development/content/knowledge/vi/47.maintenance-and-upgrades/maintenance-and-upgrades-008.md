# Di trú giao diện hoặc kiến trúc từng phần theo rủi ro

> **Chương:** Bảo trì và nâng cấp  
> **Học phần:** `MOBILE_APPLICATION_DEVELOPMENT` — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc; hiểu vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn đa nền tảng.  
> **Phạm vi:** Lên kế hoạch, triển khai, kiểm chứng và đảo hướng **di trú từng phần** (incremental migration) của giao diện hoặc kiến trúc trong ứng dụng đang vận hành. Toàn bộ tên ứng dụng, ngưỡng, log và số liệu thực hành bên dưới là **fixture đào tạo giả định**, không phải benchmark/QA đã chạy trên dự án thật.

## Mục tiêu học tập

Sau khi học, người học có thể:

1. Phân biệt **di trú UI**, **di trú state/architecture**, **di trú dữ liệu** và **viết lại toàn bộ**; biết vì sao các loại rủi ro khác nhau.
2. Phát hiện ranh giới ít phụ thuộc để chuyển đổi dần một màn hình/tính năng mà phần còn lại vẫn hoạt động.
3. Thiết kế **strangler pattern, branch by abstraction, facade/adapters** và trạng thái trung gian cho hai implementation tồn tại song song.
4. Áp dụng `ComposeView`/`AndroidView` trên Android và `UIHostingController`/`UIViewRepresentable` trên iOS đúng vòng đời.
5. Giữ **một source of truth và một chủ sở hữu side effect** cho điều hướng, session, state, dữ liệu và đồng bộ.
6. Bảo toàn deep links, back stack, saved state, keyboard, rotation, accessibility, dynamic type và các cảnh báo lỗi trong cả UI mới/cũ.
7. Đưa kiến trúc cũ qua facade mà không đổi database/backend ngay; nếu phải đổi dữ liệu, dùng expand–migrate–contract và đường nâng cấp được kiểm.
8. Bảo vệ offline drafts/outbox, account isolation, idempotency và revision qua process death, app upgrade, network loss và rollback của UI.
9. Xác định **blast radius**, khả năng đảo ngược, xác suất/tác động lỗi, số ca thử và chi phí vận hành; không chọn theo số dòng code.
10. Thiết lập gates gồm correctness, performance, security, data integrity, accessibility, upgrade-path và sample evidence; không lấy P95 tốt bù mất dữ liệu.
11. Thiết kế rollout theo cohort/feature flag, canary, halt/rollback với owner, log và runbook cụ thể.
12. Lập kế hoạch test Android/iOS theo OS/device tier, version upgrade, DB schema, auth, background work và network.
13. Phân tích tình huống 4 phương án di trú trên hai nền tảng, tính tỉ lệ cải thiện và requests, tìm đúng phương án đạt hard gates.
14. Viết mã Kotlin/Swift minh họa migration seam, native UI bridge và chính sách kiểm release, nêu giới hạn snippet.
15. Ra quyết định **tiếp tục, thu hẹp, giữ tạm hoặc rollback** dựa trên bằng chứng theo từng mốc; tránh “big bang rewrite” không có lối thoát.

## 1. Câu chuyện mở đầu: thay giao diện danh sách, nhưng mất bản nháp

Ứng dụng giả định **Phiếu hiện trường** đã có người dùng thực tế: Android sử dụng Fragment/XML/RecyclerView, iOS sử dụng UIKit/UINavigationController. Người dùng có thể xem phiếu #42, chỉnh sửa offline, đính kèm ảnh, lưu bản nháp rồi đồng bộ khi có mạng.

Nhóm quyết định hiện đại hóa giao diện: Android sang Jetpack Compose, iOS sang SwiftUI; đồng thời có ý kiến nên đổi luôn repository, offline database, navigation và API client.

Cách làm quá rộng dễ gây:
- Hai nguồn state cùng ghi vào một phiếu; UI cũ và UI mới đều gửi `completeTicket()`.
- Deep link từ thông báo mở sai phiếu hoặc tạo hai màn hình detail trong back stack.
- Adapter mới lọc nhầm `accountScope` nên user B thấy dữ liệu cache của A.
- Migration database phá hủy bản nháp/outbox đã lưu.
- App mới chạy nhanh trên flagship nhưng tăng peak memory và crash trên thiết bị cũ.
- Tắt flag UI mới **không** phục hồi được dữ liệu đã xóa bởi schema migration.

**Bài toán không phải “Compose hay SwiftUI tốt hơn?”**; nó là **thay một phần hệ thống trong khi những bất biến sống còn tiếp tục được giữ**.

## 2. Từ vựng và ranh giới quyết định

| Thuật ngữ | Nghĩa vận hành | Ví dụ |
|---|---|---|
| **Incremental migration** | Đổi từng slice có điểm dừng/kiểm | Header → danh sách → màn chi tiết |
| **Big-bang rewrite** | Thay gần như toàn bộ rồi phát hành cùng lúc | UI + navigation + repository + DB |
| **Strangler pattern** | Chuyển dần đường đi qua lớp routing/facade | Route danh sách mới, detail cũ |
| **Branch by abstraction** | Cùng một interface, nhiều implementation trong giai đoạn chuyển | `TicketListRenderer` legacy/new |
| **Adapter/anti-corruption layer** | Chuyển model/event giữa hệ cũ và mới | Legacy DTO → `TicketSummary` |
| **Feature flag** | Chọn implementation cho cohort theo chính sách | A/B list UI |
| **Shadow read** | Chạy code đọc mới để so nhưng **không** cấp kết quả/side effect | So query mới với legacy |
| **Expand–migrate–contract** | Thêm schema mới tương thích → chuyển dữ liệu/đọc/ghi an toàn → bỏ schema cũ | DB/API version changes |
| **Migration seam** | Ranh giới đã định contract để thay phía sau mà không lan sang màn khác | UI + state holder + coordinator |
| **Rollback** | Quay lại implementation cũ khi còn tương thích | Tắt flag Compose list |
| **Roll forward** | Sửa phiên bản kế tiếp khi quay lại nguy hiểm | Sau schema/data change không đảo được |

**Không đồng nhất “có feature flag” với “có rollback đầy đủ”**. Flag chỉ đổi code path khi source of truth, schema và persisted state vẫn tương thích với đường cũ.

## 3. Vì sao viết lại toàn bộ thường rủi ro?

Một rewrite có thể mang đến API sạch hơn, nhưng gom rất nhiều thay đổi vào một mốc:
- **Tăng phạm vi lỗi:** navigation, auth, storage, background sync, database và UI đều có thể đổi.
- **Khó quy nguyên nhân:** crash sau update do Compose lifecycle, Core Data migration hay backend contract?
- **Giảm khả năng cứu:** khi đã mất local data, rollback binary không tạo lại bản nháp.
- **Làm chậm feedback:** chỉ có bài test tích hợp rất muộn mới xác nhận hành vi thật.
- **Tăng thời gian hai hệ thống cùng tồn tại:** feature freeze kéo dài, team phải backport/sửa bug đôi nơi.
- **Tăng chi phí bảo trì trước khi có lợi ích:** nhiều state và dependencies hơn trong nhiều sprint.

**Incremental không có nghĩa rủi ro bằng 0**. Nó chuyển rủi ro từ “cú nổ lớn” thành nhiều chuyển đổi nhỏ, mỗi chuyển đổi cần ownership, contract, test và điểm đảo ngược.

## 4. Bốn trục di trú phải tách khỏi nhau

| Trục | Ví dụ Android | Ví dụ iOS | Rủi ro chính |
|---|---|---|---|
| Giao diện | XML/RecyclerView → Compose | UIKit/TableView → SwiftUI | Lifecycle, state, accessibility, render |
| Điều hướng | Fragment Nav host → Compose Nav | UINavigationController → SwiftUI NavigationStack | Deep links/back/scene restoration |
| Domain/state | Callback/MVP → ViewModel + StateFlow | ViewController delegate → ObservableObject/async-await | Double side effects, cancel, stale state |
| Dữ liệu/infra | SQLite/Room migration, API adapters | Core Data/SQLite schema, URLSession client | Lost drafts, data corruption, version compatibility |

Chiến lược ít rủi ro thường **chọn một trục trước**, giữ các contract còn lại. Ví dụ chuyển list UI sang Compose/SwiftUI nhưng vẫn gọi cùng repository và cùng coordinator/detail route. Khi contract ổn định, mới tách lớp kiến trúc khác thành một thay đổi riêng với regression suite riêng.

## 5. Các bất biến không được hy sinh

Trước khi chọn slice, nhóm phải viết rõ **invariants**:

1. Account A chỉ được xem/sửa phiếu A; cache, state và deep link phải theo account scope.
2. Bản nháp/offline outbox phải tồn tại qua update, crash, process death và mất mạng.
3. Mỗi thao tác nghiệp vụ có `opId` duy nhất; retry không tạo nhiều server effects.
4. UI không báo “Đã đồng bộ” khi mới local commit hoặc backend chưa xác nhận receipt.
5. Một action của user sinh **một điều hướng và một command**, dù có hai UI implementations.
6. Deep link/push route giữ đúng ticket ID, permission handling và expected login state.
7. Back navigation không tạo màn hình trùng hoặc mất dữ liệu đang nhập.
8. TalkBack/VoiceOver, Dynamic Type/font scale, orientation, contrast và action labels usable.
9. Security/privacy logging và authorization không thay đổi vì UI mới.
10. Không giảm supported OS/device tiers một cách âm thầm để đổi lấy migration nhanh.

Một hard gate fail phải **BLOCK**, dù UI mới đẹp hơn, startup nhanh hơn hay ít dòng code hơn.

## 6. Vẽ đường đi dữ liệu trước khi sửa UI

~~~mermaid
flowchart TD
    A["Push/Deep link/User tap"] --> R["Route coordinator duy nhất"]
    R --> C{"Flag + account + build hỗ trợ?"}
    C -->|"Legacy"| L["Android View / UIKit list"]
    C -->|"Mới"| N["Compose / SwiftUI list"]
    L --> S["State holder / domain commands"]
    N --> S
    S --> P["TicketRepository contract"]
    P --> D["Local DB + durable outbox"]
    P --> API["Backend có authz/receipt"]
    D --> B["Background sync scheduler"]
    B --> API
    API --> P
    P --> S
~~~

Trong giai đoạn chuyển, **hai renderer nhưng một command path**. Không cho mỗi UI khởi tạo một API client, outbox scheduler và session manager riêng, vì điều đó làm khó xác minh idempotency, cache owner và nguồn state.

**Seam đúng** là nơi UI chỉ nhận snapshot trạng thái + phát ý định người dùng; business mutations được sở hữu bên ngoài UI.

## 7. Chọn slice đầu: ít phụ thuộc, nhiều khả năng xác minh

Các tiêu chí tốt cho slice thử nghiệm:

- Hiển thị đủ “thật” để kiểm interoperability nhưng ít đường ghi dữ liệu.
- Có route độc lập, DTO/domain model ổn định và analytics baseline.
- Không yêu cầu đổi database hoặc login flow trong release đầu.
- Có test automation và manual oracle cho hành trình.
- Có thể giữ legacy UI làm fallback mà không dual-write.
- Có owner Android/iOS/backend và deadline ngừng đường tạm.

**Ví dụ phù hợp:** phần danh sách/row hiển thị phiếu, giữ detail form legacy.  
**Ví dụ chưa phù hợp:** đồng thời viết lại authentication, camera, background upload và offline merge ngay trong PR đầu.

Không chọn slice “dễ nhất” chỉ để demo mà không giúp phát hiện rủi ro thực. Mục tiêu là giảm bất định *với chi phí thất bại chấp nhận được*.

## 8. Strangler pattern ở ứng dụng di động

Thay vì đổi app shell một lần:

~~~text
Giai đoạn S0: Router → Legacy list → Legacy detail
Giai đoạn S1: Router → New header + Legacy list/detail
Giai đoạn S2: Router → New list → Legacy detail
Giai đoạn S3: Router → New list → New detail
Giai đoạn S4: Router → New UI → New domain adapter
Giai đoạn S5: Xóa legacy chỉ sau khi evidence + compatibility đủ
~~~

Mỗi đường mới chia sẻ contract với đường cũ hoặc đi qua adapter; **không bắt buộc** thực hiện đủ mọi giai đoạn. Nếu business chỉ cần nâng giao diện list, có thể dừng ở S2.

### Cạm bẫy

Một route flag được kiểm trong UI mới nhưng navigation graph lại hardcode sang legacy detail có thể gây **route loop**, duplicate push hoặc sai back stack. Flag phải được chọn ở **đúng boundary** và không thay đổi tùy tiện giữa một journey, trừ khi thiết kế explicit.

## 9. Branch by abstraction: interface phải nhỏ và có test

Một interface di trú tốt:
- Lấy dữ liệu/đưa command qua domain contract cố định.
- Không trả `Fragment`, `UIViewController` từ repository.
- Không giấu global singleton mutable account state.
- Không để legacy/new implementations tự đăng ký sync worker.
- Có contract tests đối với cùng input/effect.

Ví dụ khái niệm:

~~~text
TicketListRoute
  input: accountScope, selectedTicketId?, navigation context
  dependencies: TicketListStateHolder, TicketCommandHandler
  output: UiState + events (OpenTicket(id), Refresh, Retry)
  side effects: coordinator dispatches exactly once

LegacyListRenderer implements same rendering/event contract
ModernListRenderer implements same rendering/event contract
~~~

**Abstraction phục vụ ranh giới đã chọn**. Không nên dựng một “UniversalScreenFramework” khổng lồ vì muốn tránh 20 dòng bridge: abstraction quá chung có thể khó gỡ hơn legacy ban đầu.

## 10. Một nguồn sự thật, hai cách trình bày

| Thành phần | Source of truth khi migrate | Cái không được có |
|---|---|---|
| Session/account | Session manager được auth backend hỗ trợ | `currentUser` khác nhau giữa legacy/modern |
| Ticket list | Repository/DB snapshot + revision/freshness | Hai cache độc lập không cùng TTL/owner |
| Edit draft | Local DB transaction + outbox | Hai form UI tự enqueue hai operation |
| Navigation | Coordinator/routes có owner | Cùng event được cả ViewModel và ViewController push |
| Permission state | OS + domain policy | Flag riêng cho mỗi renderer tự coi quyền đã cấp |
| Background sync | WorkManager/URLSession/BGTasks theo OS | Mỗi renderer tạo worker mới |
| Feature assignment | Cohort/build/session-scoped config | Flip giữa hai renderer giữa form đang nhập |

**Snapshot UI là dữ liệu để render, không phải nơi quyết định đã server commit.** Khi nguồn cập nhật, cả hai renderer phải cho cùng kết quả business dù widget tree khác.

## 11. Ma trận đánh giá rủi ro trước khi di trú

Không có một “risk score” chung tự động đúng. Có thể lập bảng định tính rồi gắn evidence:

| Rủi ro | Likelihood | Impact | Detectability | Phạm vi cần bảo vệ |
|---|---|---|---|---|
| Sai back stack/deep link | Trung bình | Cao | UI tests | User flow/push |
| Double event gây gửi hai lần | Trung bình | Rất cao | Ledger/tests | Domain mutations |
| Mất offline draft khi DB đổi schema | Thấp–trung bình | Rất cao | Upgrade fixtures | User data |
| Rò cache A→B | Thấp | Rất cao | Negative auth tests | Security/privacy |
| ComposeView composition bị dispose sai | Trung bình | Vừa–cao | Lifecycle tests | Android UI state |
| SwiftUI store bị tạo lại ngoài ý muốn | Trung bình | Vừa–cao | Scene tests | iOS state/network |
| Peak memory tăng trên low RAM | Trung bình | Cao | Profiling/production | Stability |
| Flag không quay lại được sau migration | Thấp–trung bình | Rất cao | Rehearsal | Incident response |

**Likelihood là giả định để ưu tiên test, không thay việc đo.** Với data loss/cross-account leak, phải coi là **hard blockers** ngay cả khi xác suất dự báo thấp.

## 12. Chọn phương án theo thứ tự, không cộng điểm sai

~~~mermaid
flowchart TD
    A["Đề xuất slice/đường di trú"] --> B["Threat model + user journeys"]
    B --> C{"Có đường bảo toàn dữ liệu/ủy quyền?"}
    C -->|"Không"| X["Loại hoặc thu hẹp"]
    C -->|"Có"| D["Seam, ownership và fallback"]
    D --> E["Benchmark + contract/upgrade tests"]
    E --> F{"Đủ evidence?"}
    F -->|"Không"| H["HOLD / test thêm"]
    F -->|"Có"| G{"Hard quality + resource gates PASS?"}
    G -->|"Không"| X
    G -->|"Có"| I["So độ phức tạp, lợi ích, blast radius"]
    I --> J["Canary theo cohort + rollback rehearsal"]
    J --> K["Theo dõi production, gỡ legacy khi đủ điều kiện"]
~~~

**Một phép tính điểm có thể giúp ưu tiên giữa các phương án đều an toàn**, nhưng không cho phép “mất 3 bản nháp được bù bởi giảm P95 200 ms”. Mỗi thay đổi còn cần định nghĩa **quyết định dừng** nếu dữ liệu không đủ hoặc risk tăng.

## 13. Chuẩn bị di trú: baseline và hợp đồng hành vi

Trước PR đầu tiên, **đóng băng hợp đồng quan sát được** của một hành trình:

| Hành vi | Đầu vào | Kết quả phải giữ |
|---|---|---|
| Mở list | Session A, online/offline | Đúng phiếu A, loading/empty/error rõ |
| Tap #42 | Account A, list item #42 | Mở detail #42 đúng một lần |
| Push deep link | `ticket/42`, trạng thái app cold/warm | Auth gate rồi tới đúng detail, back hợp lý |
| Lưu offline | A sửa phiếu #42, network off | Local transaction + outbox PENDING, không tự ACK |
| Sync lại | Network on, receipt có thể mất | Một server effect cho một opId |
| Logout/Login B | Pending callbacks/cache A | Không hiển thị/sync nội dung A dưới B |
| Hủy/đổi màn | Fragment/scene destroyed | Không leak, không đẩy route cũ |
| Khả năng tiếp cận | Screen reader, font lớn | Các điều khiển/tên/status đúng nghĩa |
| Update app | Local schema/draft từ version cũ | Không mất dữ liệu, định tuyến đúng |

Lưu **baseline test ID, build, OS, device, seed, network profile**. Nếu chưa có test hành vi cũ, hãy viết contract test trước; nếu không, thay UI có thể vô tình đổi nghiệp vụ mà không ai nhận ra.

## 14. Android: Compose và Views có thể cùng tồn tại

Android hỗ trợ **thêm Compose vào ứng dụng dùng View**, rồi chuyển dần các màn hoặc component. Phía ngược lại, Compose có thể bọc view cũ qua `AndroidView`. Đây là khả năng interoperability được Google tài liệu hóa, không phải một lời hứa mọi widget tự chuyển đổi không lỗi. Xem [Migration strategy](https://developer.android.com/develop/ui/compose/migrate/strategy) và [Using Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views).

**Vùng quyết định:**
- App đang dùng `Fragment` + Navigation Component? Giữ shell/navigation ban đầu, chỉ thay phần view content.
- App có một `Activity` chứa nhiều màn? Giữ route owner và session manager; không cần chuyển toàn bộ sang Compose Navigation ngay.
- Màn detail có camera/video/custom drawing? Có thể giữ Android View bên trong Compose hoặc giữ detail cũ trong giai đoạn list migrate.
- Tương tác với permissions/activity result? Bảo toàn owner/callback lifetime theo Activity/Fragment, tránh đăng ký lặp qua recomposition.

**Không xây một `ComposeView` bằng cách tạo `Activity` mới chỉ để trình bày một row** nếu đời sống màn hình và navigation đang được Fragment quản lý.

## 15. Android: `ComposeView` trong Fragment và vòng đời view

Trường hợp chuyển **nội dung Fragment danh sách** sang Compose nhưng vẫn giữ NavHost/Fragment coordinator:

~~~kotlin
import android.os.Bundle
import android.view.LayoutInflater
import android.view.View
import android.view.ViewGroup
import androidx.compose.ui.platform.ComposeView
import androidx.compose.ui.platform.ViewCompositionStrategy
import androidx.fragment.app.Fragment
import androidx.fragment.app.viewModels
import androidx.lifecycle.compose.collectAsStateWithLifecycle

class TicketListFragment : Fragment() {
    private val vm: TicketListViewModel by viewModels()

    override fun onCreateView(
        inflater: LayoutInflater,
        container: ViewGroup?,
        savedInstanceState: Bundle?
    ): View {
        return ComposeView(requireContext()).apply {
            // Composition gắn với view lifecycle của Fragment.
            setViewCompositionStrategy(
                ViewCompositionStrategy
                    .DisposeOnViewTreeLifecycleDestroyed
            )
        }
    }

    override fun onViewCreated(
        view: View,
        savedInstanceState: Bundle?
    ) {
        super.onViewCreated(view, savedInstanceState)

        (view as ComposeView).setContent {
            val screen by vm.uiState
                .collectAsStateWithLifecycle()

            TicketListContent(
                state = screen,
                onOpenTicket = { ticketId ->
                    // Điều hướng qua owner/coordinator hiện có.
                    vm.onOpenTicketRequested(ticketId)
                },
                onRefresh = vm::refresh
            )
        }
    }
}
~~~

`TicketListViewModel`/`TicketListContent` là **component ứng dụng giả định**; chưa có imports/DI/Resource IDs của project cụ thể. Trong production cần hiện thực **một collector navigation event** tại Fragment/coordinator (không vừa trong VM vừa trong Compose) và thử repeated taps. Nên có `ComposeView` ID ổn định nếu layout cần view state restore, kiểm `onDestroyView`, recreate view và return navigation.

### Vì sao chọn `DisposeOnViewTreeLifecycleDestroyed`?

Fragment có **view lifecycle** khác Fragment lifecycle. Nếu dispose composition quá sớm khi detach/reattach hoặc quá muộn khi view bị destroy, có thể mất state, leak collector hoặc giữ reference view cũ. Tài liệu Android hướng dẫn chọn `ViewCompositionStrategy` theo host lifecycle; `DisposeOnViewTreeLifecycleDestroyed` phù hợp Fragment View. Không coi mọi default strategy luôn an toàn khi chuyển màn hỗn hợp.

**Bảo toàn state quan trọng:** ticket draft phải nằm trong local repository/DB, không chỉ `remember` của Composable. `rememberSaveable` xử lý UI state nhỏ, không thay transaction/durable outbox.

## 16. Android: nhúng một View legacy vào Compose

Để giữ widget legacy đã ổn định trong một màn Compose:

~~~kotlin
import android.widget.TextView
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.viewinterop.AndroidView

@Composable
fun LegacySyncBadge(statusLabel: String) {
    AndroidView(
        modifier = Modifier.fillMaxWidth(),
        factory = { context ->
            TextView(context).apply {
                contentDescription = "Trạng thái đồng bộ"
            }
        },
        update = { view ->
            view.text = statusLabel
        }
    )
}
~~~

`factory` tạo view; `update` đồng bộ state khi Compose recomposes. Không đăng ký network listeners lặp trong `update`, không tạo singleton chứa Activity/context. Với view như map/camera/media, phải có cleanup lifecycle/permission/surface theo API riêng; ví dụ `TextView` không thay các xử lý đó.

**Rủi ro migration seam:** một View cũ có listener tự gửi mutation, còn Compose `onClick` cũng gửi mutation → double command. Chọn **duy nhất owner của action** hoặc bọc callback cũ để chỉ phát `UserIntent`.

## 17. Android: hợp đồng state và event thay vì “hai ViewModel cùng ghi”

Ví dụ một state holder duy nhất:

~~~kotlin
data class TicketSummary(
    val id: String,
    val title: String,
    val revision: Long,
    val syncState: SyncState
)

enum class SyncState {
    SYNCED, PENDING, CONFLICT, FAILED
}

data class TicketListUiState(
    val items: List<TicketSummary> = emptyList(),
    val loading: Boolean = false,
    val errorCode: String? = null,
    val stale: Boolean = false
)

sealed interface TicketListIntent {
    data class OpenTicket(val id: String) : TicketListIntent
    data object Refresh : TicketListIntent
    data object Retry : TicketListIntent
}
~~~

- Repository cung cấp **một** `Flow<TicketListUiState>`/domain snapshot.
- Cả XML adapter lẫn Compose list **chỉ render** state, rồi gửi cùng `TicketListIntent`.
- `TicketListViewModel`/coordinator là một owner event, giảm double submit.
- `syncState=PENDING` phải hiển thị là lưu ở thiết bị, không là server `SYNCED`.
- `stale=true` có chính sách UI rõ cho offline cache, không ngầm suy server đã cập nhật.

Hệ thống thực cần xử lý dispatch atomic/event consumption: `SharedFlow`/`Channel` hay event coordinator có lifecycle và hành vi khi collector tạm không chạy, theo cách app kiểm được. Không tự chọn `SingleLiveEvent` hoặc `StateFlow` cho one-shot navigation mà không test duplicate/replay.

## 18. Android: điều hướng phải có một chủ sở hữu

Lộ trình ít rủi ro:

~~~text
Legacy Navigation Component / Fragment NavHost: owner
    Legacy TicketListFragment  ── emit OpenTicket(42) ──┐
    Modern Compose list       ── emit OpenTicket(42) ──┤
                                                       ↓
                              Router/Navigation coordinator
                              (auth check, route mapping)
                                                       ↓
                              Legacy TicketDetailFragment
~~~

Chỉ sau khi list, deep links và back stack ổn, mới cân nhắc chuyển detail/nav graph sang Compose Navigation. **Không chạy hai back stacks độc lập** (Fragment NavHost và Compose NavHost) cho cùng một hành trình nếu không thiết kế bridge/coordinator explicit.

### Checklist điều hướng

- Route ID/ticket ID đúng, không dùng list position làm identity.
- Cold-start deep link, warm-start push, nested parent, login redirect.
- Back: list → detail → back list giữ scroll/filter; không mở duplicate list.
- Multiwindow, rotation, process death, configuration changes.
- Deep link trong notification sau app update và khi ticket bị xóa/403.
- Khi flag tắt, đang ở detail cũ vẫn có đường quay lại an toàn.
- `onOpen` hai lần liên tiếp không tạo hai API mutation/navigation transitions.

## 19. Android: saved state không phải kho durable

| Trạng thái | Nên đặt | Không nên đặt |
|---|---|---|
| Scroll position, chọn tab, search query nhỏ | `rememberSaveable`/`SavedStateHandle` nếu phù hợp | Chỉ trong transient local variable |
| Danh sách/server snapshot | Repository/DB/network + cache | `Bundle` khổng lồ |
| Draft/edit chưa sync | Room/SQLite transaction + outbox | Chỉ Compose `remember` |
| Account/session | Auth/session manager + secure OS storage | View trong Fragment |
| Permission state | OS API + user-intent/policy | Flag “always granted” của UI mới |
| Work queue | WorkManager/persistent queue domain | Coroutine tạo trong Composable không có owner |

Lưu `SavedStateHandle`/`rememberSaveable` **không bảo đảm durable persistence giống DB**. Android có thể kill process hoặc dữ liệu saved state không được phục hồi cho mọi kịch bản; bản nháp nghiệp vụ phải có đường ghi bền vững.

## 20. iOS: UIKit có thể chứa SwiftUI và ngược lại

Apple hỗ trợ `UIHostingController` để đặt SwiftUI view vào UIKit navigation/screen tree. SwiftUI `UIViewRepresentable` và `UIViewControllerRepresentable` bọc UIKit views/controllers khi giữ component cũ. Xem [UIKit integration](https://developer.apple.com/documentation/swiftui/uikit-integration).

Chiến lược giai đoạn đầu:
- Giữ `UINavigationController`/UIKit coordinator là **chủ điều hướng**.
- Thay list UIKit bằng một `UIHostingController` render SwiftUI content.
- Detail form nhạy cảm vẫn là UIKit cho đến khi có contract tests và state model ổn.
- Giữ repository và offline store cũ dưới một façade; không tạo store khác chỉ vì chuyển sang `@StateObject`.

**SwiftUI không tự giải quyết concurrency/session/account**; phải thiết kế `@MainActor`, task cancellation và ownership theo các invariants tương tự Android.

## 21. iOS: `UIHostingController` trong UIKit coordinator

Ví dụ **skeleton** để giữ route cũ; `LegacyTicketDetailViewController` là lớp giả định của app, cần thay bằng controller thực:

~~~swift
import SwiftUI
import UIKit
import Combine

struct TicketRow: Identifiable {
    let id: String
    let title: String
}

@MainActor
final class TicketListStore: ObservableObject {
    @Published var rows: [TicketRow] = []
    @Published var isLoading = false
}

struct ModernTicketList: View {
    @ObservedObject var store: TicketListStore
    let onSelect: (String) -> Void

    var body: some View {
        List(store.rows) { ticket in
            Button(ticket.title) {
                onSelect(ticket.id)
            }
        }
        .overlay {
            if store.isLoading {
                ProgressView("Đang tải phiếu")
            }
        }
    }
}

@MainActor
final class TicketListCoordinator {
    private let navigation: UINavigationController
    private let store: TicketListStore

    init(
        navigation: UINavigationController,
        store: TicketListStore
    ) {
        self.navigation = navigation
        self.store = store
    }

    func showModernList() {
        let view = ModernTicketList(
            store: store,
            onSelect: { [weak self] id in
                self?.showLegacyDetail(ticketId: id)
            }
        )
        let host = UIHostingController(rootView: view)
        navigation.pushViewController(host, animated: true)
    }

    private func showLegacyDetail(ticketId: String) {
        // App-specific initializer; dùng route/authorization
        // owner cũ, không dựng một navigation stack thứ hai.
        let detail = LegacyTicketDetailViewController(
            ticketId: ticketId
        )
        navigation.pushViewController(detail, animated: true)
    }
}
~~~

**Owner của `store` là coordinator hoặc dependency container**, còn SwiftUI view nhận qua `@ObservedObject`. Nếu SwiftUI view *tự tạo và sở hữu* store trong vòng đời view, mới cân nhắc `@StateObject` theo thiết kế; nếu cả UIKit và SwiftUI cùng tạo store thì dễ bị fetch hai lần và diverge state.

**Tính hoàn chỉnh:** ví dụ không có auth routing, restoration, error state, disposal hay dedup taps; đó là những phần phải giữ từ coordinator thật và test. Khi `UIHostingController` được pop, các `Task`/subscriptions cần cancel theo owner; không giữ controller trong singleton cache.

## 22. iOS: bọc một UIKit view bên trong SwiftUI

Một view legacy có thể được giữ lại một thời gian:

~~~swift
import SwiftUI
import UIKit

struct LegacySyncStatus: UIViewRepresentable {
    let label: String

    func makeUIView(context: Context) -> UILabel {
        let view = UILabel()
        view.numberOfLines = 0
        view.accessibilityLabel = "Trạng thái đồng bộ"
        return view
    }

    func updateUIView(
        _ uiView: UILabel,
        context: Context
    ) {
        uiView.text = label
    }
}
~~~

SwiftUI gọi `makeUIView` khi tạo wrapper và `updateUIView` khi dữ liệu đổi. Với `UITextField`, map, camera, SDK view có delegate/callback, cần `Coordinator` và teardown/ownership phù hợp; không tạo subscriptions hoặc mutation trong `updateUIView` mỗi lần thay text.

`UIHostingConfiguration` là một lựa chọn cho UIKit cells trên **phiên bản OS được hỗ trợ**, nhưng không tự bắt buộc nếu deployment target/RecyclerView-equivalent list cũ chưa phù hợp. Kiểm docs theo SDK và target thực.

## 23. iOS: scene, navigation và state lifetime

Trong iOS thực:
- `SceneDelegate`/UIKit navigation container có thể sống khác SwiftUI view tree.
- App vào background/suspended có thể không hoàn tất async operation.
- UIKit VC được pop nhưng `Task`/Combine subscription vẫn còn nếu không cancel.
- App relaunch từ Universal Link cần hydrate session và mapping route trước khi hiển thị dữ liệu private.
- Multi-scene/iPad có thể mở hai list khác nhau; cache dữ liệu có thể dùng chung repository, nhưng route owner nên theo **scene**.
- Draft offline phải được lưu trong persistent store theo account, không chỉ `@State`/`@StateObject`.

**Phòng stale completion:** Tạo generation/session token khi load. Nếu account A logout, kết quả callback A đến muộn phải bị bỏ/không render vào scene B; server vẫn phải kiểm authz ngay cả khi client có guard.

## 24. iOS concurrency: một task do đúng layer sở hữu

Thay đổi UI không nên tự khởi chạy hai network requests:
- UIKit `viewDidAppear` có thể gọi `refresh()`.
- SwiftUI `.task` cũng có thể gọi `refresh()`.
- Nếu cả hai cùng còn sau migration, sẽ có **hai requests** hoặc đua nhau cập nhật snapshot.

Giải pháp:
1. Quy định **một** controller/state holder sở hữu tải dữ liệu.
2. `refresh()` có dedup/in-flight policy, cancellation đúng scope.
3. UI legacy/modern chỉ subscribe snapshot và gửi `Refresh` event.
4. Mọi cancel/late response phải so `account/sessionGeneration/routeId`.
5. Network metrics đếm **logical refresh** và **HTTP attempts** riêng.

Không “tối ưu” bằng cách bỏ 401/403 hoặc 409/412 kiểm tra ở repository; UI mới không phải lý do nới server permissions.

## 25. Chỉ chuyển renderer không có nghĩa hoàn tất kiến trúc

Sau khi UI mới render đúng, hệ thống vẫn có thể chứa:
- `LegacyRepository` nặng với callbacks, network/session coupling.
- Duplicate data caches, đa nguồn state.
- Global dependencies và singleton UI references.
- DB schema chưa giải quyết dữ liệu offline phiên bản cũ.
- Navigation coordinator cũ thiếu abstraction/route typing.

**Đừng vội xóa ngay** chỉ vì màn list đã thành Compose/SwiftUI. Mục tiêu giai đoạn là giảm rủi ro và có evidence. Các quyết định tiếp theo như chuyển repository sang coroutine/async-await hoặc thay storage phải có **PR, test, gate và rollback plan riêng**.

## 26. Di trú kiến trúc bằng facade: chặn lan truyền phụ thuộc

Cấu trúc gợi ý:

~~~text
Android Views / Compose                   UIKit / SwiftUI
             \                             /
                  TicketListContract
                         |
                   TicketUseCases
                         |
                   TicketRepository
                      (facade)
                  /               \
          LegacyDataSource    ModernReadAdapter
                  \               /
                    Local DB
                      +
                 Durable Outbox
                      |
                Sync Coordinator
                      |
                 Authorized API
~~~

Facade cho phép thay cơ chế đọc/mapper/transport phía sau mà UI không biết. Giai đoạn đầu:
- Giữ `TicketRepository` cũ là đường **write duy nhất**.
- Thêm adapter đọc mới để chạy canary/shadow reads.
- Chỉ chuyển việc đọc sang adapter mới khi parity tests đạt.
- Gỡ nguồn đọc cũ **sau** khi ổn định và không còn consumers.

Không dựng `LegacyTicketDao` và `ModernTicketDao` cùng write vào hai DB độc lập rồi “đồng bộ sau”; cách đó tạo split-brain, đặc biệt khi offline.

## 27. Hợp đồng repository: UI không biết dùng XML hay SwiftUI

Ví dụ pseudo-Kotlin độc lập framework:

~~~kotlin
interface TicketRepository {
    fun observeTickets(
        accountScope: String
    ): kotlinx.coroutines.flow.Flow<List<TicketSnapshot>>

    suspend fun saveLocalDraft(
        accountScope: String,
        ticketId: String,
        body: DraftBody,
        operationId: String
    ): SaveDraftReceipt
}

data class TicketSnapshot(
    val id: String,
    val title: String,
    val revision: Long,
    val ownerScope: String,
    val isStale: Boolean
)
~~~

`DraftBody`/`SaveDraftReceipt` là **domain types giả định**, không phải imports hệ thống. Hợp đồng đặt rõ account, revision và operation ID. Trong thực tế, **server vẫn phải kiểm authz**, còn repository phải chống late callback trộn account.

### Contract tests cho hai implementations

1. `observeTickets("A")` không trả phiếu của B.
2. Nhập ticket ID không tồn tại → empty/typed error theo contract, không crash.
3. Offline vẫn render cached snapshot có nhãn stale theo policy.
4. Local draft và outbox opId commit atomic; đọc lại sau process death giống nhau.
5. Retry cùng opId/body không tạo hai server effects; body khác same opId là conflict.
6. Stream emits không tăng duplicate network calls khi hai renderer cùng subscribe (theo sharing strategy).
7. Hủy flow/async Task khi rời màn, không giữ Activity/VC cũ.

**Không nên giả định Flow tự deduplicate nguồn mạng**. `shareIn`/`stateIn`, caching/while-subscribed và auth scope phải thiết kế rõ; nếu UI mới subscribe thêm upstream cold flow, nó có thể gây request khác.

## 28. Shadow reads: so kết quả nhưng không hai nguồn ghi

Khi thay query/repository:
- **Primary read**: legacy repository cấp dữ liệu cho người dùng.
- **Shadow read**: adapter mới chạy trong môi trường kiểm soát, so `ticketId`, revision, order, owner và status với primary.
- **Comparison**: nên dùng summaries/hashes có scope, redacted; không log raw phiếu/ảnh.
- **Shadow writes:** tránh mặc định, vì ghi lần hai có thể gây email/push, đồng bộ hoặc mutations không thể đảo. Nếu bắt buộc, cần môi trường sandbox và owner review.

Shadow reads cũng có chi phí: CPU, memory, DB locks, network quota, battery. Giới hạn cohort/sampling; không tự chạy cả hai backend requests trên cellular rồi gọi “read-only nên miễn phí”.

### Không coi kết quả khác nhau luôn là bug

Nếu hai reads chạy vào thời điểm khác và backend revision đã đổi, data divergence có thể do **race/version**, không do mapper. Cần so cùng snapshot revision/ETag hoặc chấp nhận consistency window được định nghĩa. Không sửa mới theo kết quả legacy cũ mà không nhìn version.

## 29. Offline-first: giữ một đường ghi và một outbox

Khi người dùng sửa phiếu offline:

~~~mermaid
sequenceDiagram
    participant U as User
    participant UI as Legacy/Modern UI
    participant R as Shared Repository
    participant DB as Local DB + Outbox
    participant SY as Sync worker
    participant SV as Server
    U->>UI: Lưu nháp phiếu #42
    UI->>R: SaveDraft(ticketId, opId)
    R->>DB: Atomic upsert draft + pending opId
    DB-->>R: Local receipt PENDING
    R-->>UI: "Đã lưu trên thiết bị"
    SY->>DB: Read eligible pending op
    SY->>SV: POST with opId, expected revision
    SV->>SV: Authz + idempotency + conflict check
    SV-->>SY: ACK/CONFLICT/RETRYABLE
    SY->>DB: Update only matching op state
    DB-->>UI: New snapshot/status
~~~

**UI renderer nào đang chạy không được quyết định operation ID theo cách khác** nếu người dùng đang tiếp tục một thao tác đã lưu. OpId phải ổn định qua retry/upgrade; operation transaction logic thuộc repository/sync layer.

### Rủi ro nếu vừa di trú UI vừa đổi outbox

- Legacy UI ghi `outbox_legacy`; modern UI ghi `outbox_modern`.
- Worker cũ và mới đều gửi cùng semantic command.
- DB migration biến `PENDING` thành `SYNCED` mà không có server receipt.
- Người dùng update app lúc offline, tắt flag rồi mất form state.

Giải pháp: **không đổi outbox schema trong slice UI đầu**; nếu sau đó phải đổi, kiểm migration trên DB fixture có pending records, conflict, media attachments và queue ordering.

## 30. Schema migration: expand → migrate → contract

Khi thực sự cần thay local DB/schema:

1. **Expand:** thêm trường/bảng/đường đọc mới nhưng vẫn hiểu dữ liệu vN; triển khai forward-compatible.
2. **Migrate/backfill:** chuyển dữ liệu có version và checkpoints; bảo toàn primary keys, owner, revisions, outbox opId.
3. **Switch read:** kiểm dữ liệu parity/hashes/row counts, bật đường đọc mới theo cohort khi đủ evidence.
4. **Switch write:** chỉ khi bảo đảm **một writer**, transactional/idempotent; có compatibility window cần thiết.
5. **Contract:** sau khi tất cả supported versions/upgrades đi qua, bỏ field cũ và tests liên quan.
6. **Retire:** xóa compatibility code/flags có owner, ghi ADR, không để hai schemas vĩnh viễn.

**Rollback của schema không được mặc định là reverse SQL**. Tính năng có thể chứa dữ liệu mới mà schema cũ không hiểu; khi đó an toàn hơn là **roll forward hotfix** thay vì cố khôi phục binary cũ.

## 31. Android Room: nâng schema phải bảo toàn dữ liệu

Google mô tả auto/manual migrations cho Room và khuyến nghị **test đường nâng cấp**, đặc biệt khi đổi cấu trúc phức tạp. [Room migration](https://developer.android.com/training/data-storage/room/migrating-db-versions).

Ví dụ SQL mô tả ý tưởng **không phải migration đã chạy**:

~~~sql
-- Ví dụ expand từ bảng tickets cũ.
-- Cần xác minh schema version/DDL thật và migration graph.
ALTER TABLE tickets
ADD COLUMN sync_state TEXT NOT NULL DEFAULT 'SYNCED';

-- KHÔNG dùng drop/recreate không sao lưu đối với
-- bảng có pending draft/outbox của người dùng.
~~~

**Đặc biệt:** Không bật `fallbackToDestructiveMigration()` để tránh crash cho production DB chứa drafts/outbox; phương án này có thể xóa dữ liệu khi không có đường migration phù hợp. Nếu không có migration path, phải giữ release hoặc xây đường nâng cấp an toàn, không hy sinh dữ liệu.

### Cần kiểm các phiên bản cũ

- V1→V4 trực tiếp qua các migration steps đúng.
- V2→V4, V3→V4.
- Upgrade khi có 0, 1, nhiều pending drafts và media local references.
- App foreground/background/process kill (khả năng resume/retry).
- Không đủ disk space, database locked/corrupted, OS low storage.
- Downgrade chỉ khi có chiến lược được hỗ trợ và dữ liệu tương thích; app store downgrade không đơn giản.
- No `opId` loss, duplicate or cross-account migration.

## 32. iOS Core Data/SwiftData hoặc SQLite: test trên store cũ thật

Tương tự Android, iOS migration phải xét **data model version** và persistence stack thực tế:

| Storage | Mô hình nâng cấp | Rủi ro |
|---|---|---|
| Core Data | Model versions + lightweight mapping nếu hợp lệ, custom mapping khi phức tạp | Renaming/mapping sai, store load fail |
| SwiftData | Schema/versioned migration theo SDK hỗ trợ | Migration plan không bao mọi biến đổi |
| SQLite tự quản | SQL transaction + migration ledger/version | DDL/backfill lỗi/partial state |
| Files/attachments | File layout + metadata/URL references | Orphan files/permission/backup |
| Keychain | Auth/session/key material policy | Account scope/lost access on reinstall |

**Không thể “cứ đổi UIHostingController” rồi coi database tự migrate**. UIKit→SwiftUI là UI change; thay Core Data→SwiftData là **một dự án dữ liệu riêng** cần rehearsal trên store từ nhiều app versions.

Đặc biệt khi app kill giữa migration, phải biết data đã commit đến đâu và có thể tiếp tục/khôi phục mà không xóa local drafts. Kiểm bằng bản sao **đã loại thông tin cá nhân** hoặc fixture giả, không dùng production data vô cớ.

## 33. Backend API: expand–contract khác nâng client UI

Ứng dụng mobile không update đồng loạt: bản cũ và mới có thể hoạt động nhiều tuần/tháng. Vì vậy backend phải tương thích với **client versions còn được hỗ trợ**:

~~~text
T0: GET /v1/tickets trả fields id, title, revision
T1: Add optional field syncState (v1 clients ignore it)
T2: New client consumes syncState if present; fallback documented
T3: Backend supports old/new request shapes during overlap
T4: Observe versions, usage, errors and migrations
T5: Remove deprecated field/endpoint only after support policy
~~~

**Đừng thay ý nghĩa `revision`, `status` hoặc `ownerScope` chỉ vì UI mới đã viết**. Có thể thêm versioned endpoint/API contract nhưng vẫn phải test real old clients. Server-side authz luôn độc lập với client version.

### Tương thích chiều ngược

- Client mới nói chuyện backend cũ trong rollout thực tế nếu có nhiều region/partial deploy.
- Client cũ nói backend mới.
- Token/auth refresh, pagination, rate limiting, timezone/date serialization.
- Error codes 401/403/409/429/5xx không đổi nghĩa.
- ETag/cursor và idempotency keys giữ semantics xuyên versions.

## 34. Feature flags chọn renderer, không chọn quyền dữ liệu

Một flag tốt có:
- **Key/rule:** `ticket_list_renderer = LEGACY | COMPOSE` Android, `LEGACY | SWIFTUI` iOS.
- **Assignment:** account/device/build/session cohort ổn định, không đổi giữa form dang dở.
- **Safe default:** legacy khi config unavailable, nhưng chỉ nếu legacy vẫn tương thích schema.
- **Guard:** OS/dependency/device support; nhánh không hỗ trợ không được crash.
- **Monitoring:** log variant cho navigation/perf/crash, không chứa nội dung phiếu.
- **Expiry/owner:** ngày xem lại và tiêu chí xóa code cũ.
- **Rollback rehearsal:** có thực sự tắt được trong app đang background/offline không?

Flag **không** tự:
- Khôi phục record bị xóa bởi destructive DB migration.
- Đảo server mutation đã commit.
- Khóa user B khi backend lộ dữ liệu A do thiếu authz.
- Đảm bảo app offline nhận ngay remote config.
- Bảo vệ state chưa được lưu trong cả hai renderers.

## 35. Canary/mobile rollout: đo theo cohort và version

Không xem `5% users` tự động là 5% thiết bị mỗi OS/ROM/network. Khi thử:
- Chọn cohort đủ hỗ trợ, tránh chỉ flagship và bỏ người dùng low-RAM.
- Có sample minimum cho từng metric P95/frame/memory.
- Cân bằng device tier, OS, network, heavy/light users và account/session context.
- Dùng app version + feature assignment để gắn telemetry.
- Có stop rule theo **crash, ANR/hang, lost draft, unauthorized data, 409 spikes, bytes/memory**.
- Quan sát app đã cài ở phiên bản cũ: backend không được làm họ hỏng.
- Với app store staged rollout, hiểu **không thể ép gỡ binary đã cài** chỉ bằng pause distribution.

Nếu sample nhỏ hoặc dashboard chưa có dữ liệu, verdict là **INSUFFICIENT_EVIDENCE**, không mặc định PASS/GO.

## 36. “Rollback” cần kiểm tính đảo ngược của từng lớp

| Lớp | Có thể quay lại như thế nào | Điều kiện |
|---|---|---|
| Renderer list | Tắt feature flag | Cùng domain/repo/state shape |
| Adapter đọc | Chọn legacy read adapter | Schema/API còn tương thích |
| Navigation route | Remap route flag/coordinator | Back stack/active screens được xử lý |
| Database đã destructively migrated | Không đơn giản | Có backup/forward repair/restore policy |
| Server API mutation | Không được “rollback HTTP” mù | Compensation/idempotency/business validation |
| Outbox op state | Không tự reset ACKED→PENDING | Receipt/reconciliation đảm bảo exactly-once effect |
| App binary trên store | Controlled phased updates/hotfix | Users đã update không tự downgraded |

**Đặc biệt:** Legacy UI fallback có thể “đẹp” trong QA nhưng nếu branch này không đọc được field mới hoặc deep link map đã bị xóa, flag disable sẽ gây crash. **Chạy rollback rehearsal trước canary**, không chỉ ghi câu “rollback bằng remote config”.

## 37. Performance của màn hỗn hợp: đo cả hai framework

Một màn Compose/Views hoặc SwiftUI/UIKit hỗn hợp có thêm:
- Bridge/lifecycle observers, recompositions hoặc diffing.
- Layout pass và view hierarchy phức tạp.
- Memory overhead do hai types UI objects/retained controllers.
- Duplicate subscriptions khi mỗi renderer tưởng mình là owner.
- Additional rendering/initialization cost của framework khi mở màn đầu.

**Đo P95 time-to-actionable, jank/hitches, peak memory, request count và first-use latency** theo platform, không giả định UI declarative luôn nhanh hơn native view trong mọi workload.

Đừng tối ưu bằng cách bỏ loading/error/empty/accessibility states; người dùng cần kết quả đúng, không chỉ frame xuất hiện.

## 38. Quyết định native hay shared architecture

Trong học phần thiết kế mobile Android/iOS, có thể cần dùng Kotlin Multiplatform hoặc shared business logic khi hai UI stacks di trú dần. Nhưng:
- **Shared domain contract** có thể giảm khác biệt xác thực, error mapping, idempotency và data validation.
- **Native UI/lifecycle** cần kiểm Compose/Views, SwiftUI/UIKit, OS permissions và background schedulers riêng.
- Một bridge shared mới có thể tăng startup, binary size, interop/concurrency complexity.
- Nếu chỉ chuyển UI list, không cần đổi backend và shared code cùng lúc.
- Quyết định phải dựa trên prototype/device matrix, team skills, test cost và backward compatibility.

**Không tự suy “đa nền tảng luôn tiết kiệm” hoặc “SDK gốc luôn nhanh hơn”**. Thực nghiệm critical journeys với số liệu, không theo khẩu hiệu.

## 39. ADR và người chịu trách nhiệm từng seam

Một quyết định di trú nên ghi:

~~~text
ADR: MIG-TICKET-LIST-017
Status: Proposed / Accepted / Hold / Superseded
Scope: Android ticket list Views→Compose;
       iOS ticket list UIKit→SwiftUI
Out of scope: detail editor, auth service, local DB schema
Contracts: ticketId, accountScope, revision, outbox opId
Quality hard gates: no lost draft, no cross-account read,
                    route parity, a11y, zero P0/P1
Performance gates: per platform/device metrics
Alternatives: keep legacy, component bridge, vertical slice,
              big-bang rewrite
Owner: Android lead + iOS lead + QA + server/data reviewer
Evidence: run IDs, OS/build/device, raw samples, tests
Rollout: limited cohort + renderer flag + rollback rehearsal
Retirement trigger: stable adoption + old paths no longer used
~~~

**Không nên để abstraction lâu dài chỉ vì không ai nhận trách nhiệm xóa**. ADR cần chỉ rõ cả *điểm bắt đầu* và *điểm kết thúc* của giai đoạn hai implementation tồn tại song song.

## 40. Ma trận điều kiện GO/HOLD/BLOCK

| Kết quả kiểm | Quyết định | Ý nghĩa |
|---|---|---|
| Data-loss/cross-account leak/critical auth bug | **BLOCK** | Không được bù bởi lợi ích UX |
| API schema/DB migration chưa có đường upgrade | **BLOCK** với phạm vi ảnh hưởng | Chưa được phát hành thay đổi phá dữ liệu |
| Deep link/back stack sai trên required journey | **BLOCK** theo gate đã ký | Người dùng không hoàn thành tác vụ |
| P95/peak RAM vượt hard budget | **BLOCK** | Cần profile/sửa hoặc thu hẹp slice |
| Thiếu mẫu/instrumentation/OS tier | **INSUFFICIENT_EVIDENCE / HOLD** | Cần test tiếp, không PASS giả |
| Mọi hard gates PASS, rollback rehearsal PASS | **ELIGIBLE_FOR_CANARY** | Có thể đề xuất rollout có kiểm soát |
| Canary đã bật, production data đủ và ổn | **MONITOR / RAMP theo policy** | Không tự động 100% ngay |
| Có regression khi đã phát hành | **HALT + safe fallback/hotfix** | Đánh giá impact, có owner |

Một release có thể đủ **lab evidence để xin canary** mà chưa đủ bằng chứng **adopt production**. Và một `NOT RUN` không được biến thành `PASS` chỉ vì developer tin rằng bridge API đơn giản.

## 41. Ma trận 80 ca kiểm thử di trú theo rủi ro

Các mã **MG-01 đến MG-80** là **kế hoạch kiểm thử**, không phải 80 ca đã chạy. Mặc định `NOT RUN` khi chưa có build, thiết bị, test run ID, fixture, expected/actual và evidence. Với test âm về dữ liệu/quyền, **không quarantine để “xanh CI”** mà phải tìm nguyên nhân.

| ID | Trường hợp cần kiểm | Oracle/điều kiện quyết định |
|---|---|---|
| MG-01 | Không có baseline cho UI legacy | HOLD, lập contract trước |
| MG-02 | Di trú một lúc UI, DB và API | Đánh giá blast radius, ưu tiên tách slice |
| MG-03 | Branch abstraction mới không có owner | HOLD hoặc phân quyền rõ |
| MG-04 | Legacy và modern cùng gửi refresh | Không duplicate requests không cần |
| MG-05 | Legacy và modern cùng enqueue `Complete` | Một logical command/opId |
| MG-06 | Shadow read có data divergence do revision đổi | Compare cùng revision/window |
| MG-07 | Shadow read làm tăng cellular bytes | Sampling/budget guard |
| MG-08 | Adapter mới đổi nghĩa `status` | Contract FAIL |
| MG-09 | Adapter mới bỏ trường `accountScope` | Security BLOCK |
| MG-10 | Feature flag đổi giữa một form đang nhập | Session/journey stable assignment |
| MG-11 | ComposeView trong Fragment được recreate | Composition disposed đúng view lifecycle |
| MG-12 | Compose list sau rotation | Filter/scroll state đúng |
| MG-13 | Android Fragment view destroyed nhưng collector còn | Không leak/request duplication |
| MG-14 | Android `AndroidView.update` đăng ký listener | Không double listener/command |
| MG-15 | RecyclerView row và Compose row dùng cùng stable ID | Không nhảy/nhầm ticket |
| MG-16 | Android `remember` giữ draft duy nhất | Test phải phát hiện data-loss risk |
| MG-17 | Android process death sau local save | Draft/outbox survives |
| MG-18 | Compose state `PENDING` hiển thị `SYNCED` | Quality FAIL |
| MG-19 | Android screen reader + font scale lớn | Readable/usable, focus đúng |
| MG-20 | Android low-RAM device memory spike | Peak PSS và stability budget |
| MG-21 | UIKit coordinator push `UIHostingController` | Đúng một route |
| MG-22 | SwiftUI view tạo Store mới mỗi redraw | Không duplicate network |
| MG-23 | `UIViewRepresentable.updateUIView` tạo listener | Không repeated callbacks |
| MG-24 | iOS VC bị pop nhưng `Task` vẫn chạy | Cancel/late result guard |
| MG-25 | SwiftUI→UIKit detail/back | Back stack/focus/state đúng |
| MG-26 | iOS app suspended/resumed khi draft pending | State/read consistency |
| MG-27 | iPad multi-scene cùng account | Route per scene, shared repo đúng |
| MG-28 | I-APP login A→logout→B, callback A muộn | Không render phiếu A |
| MG-29 | VoiceOver/Dynamic Type/Reduce Motion | Accessibility 8/8 required |
| MG-30 | iOS physical footprint sau 100 ảnh | Peak within iOS budget |
| MG-31 | Cold start deep link `ticket/42` | Auth gate, đúng resource |
| MG-32 | Warm push notification to #42 | Một detail, không route loop |
| MG-33 | Mở #42 rồi back giữ filter/scroll | Route parity |
| MG-34 | Deep link khi user chưa login | Restore intent sau auth đúng |
| MG-35 | B cố mở ticket A qua URL | Backend 403, cache isolation |
| MG-36 | Ticket bị xóa/404 trước khi mở link | Error/return flow |
| MG-37 | Route flag tắt khi đang detail | Không crash/double navigation |
| MG-38 | Route name đổi mà old push payload vẫn dùng | Backward compatibility |
| MG-39 | Double tap row 2 lần rất nhanh | Một navigation transition |
| MG-40 | Android/iOS route mapping khác nhau | Tests theo platform, same domain |
| MG-41 | 200 offline drafts trước nâng cấp | 200/200 recover; không xóa |
| MG-42 | Draft `PENDING` mất khi Room migration | Data integrity BLOCK |
| MG-43 | iOS Core Data store cũ không mở được | Migration test/rollback |
| MG-44 | Room `fallbackToDestructiveMigration` trên production | BLOCK nếu drafts bị xóa |
| MG-45 | SQLite migration gián đoạn do hết disk | Atomicity/recoverability |
| MG-46 | Schema version V1→V4, V2→V4 | Các đường upgrade PASS |
| MG-47 | Outbox opId bị viết lại khi chuyển UI | Retry identity không đổi |
| MG-48 | Server receipt mất sau commit | Retry trả receipt, 1 effect |
| MG-49 | Một opId với body khác | Conflict, không commit 2 |
| MG-50 | Local snapshot rev7, server rev8 | 409/merge policy, không stale overwrite |
| MG-51 | A logout nhưng background work A chưa xong | Account cancellation/isolation |
| MG-52 | Fragment destroyed, UI late update | Không UI leak và stale state |
| MG-53 | iOS scene B nhận event của scene A | Scoped coordinator |
| MG-54 | 401 token refresh khi route mới tải | Auth handling như legacy |
| MG-55 | 403/404/410/error trong UI mới | Error/CTA parity |
| MG-56 | 429 retry/backoff trên list | Không tạo request storm |
| MG-57 | Offline flag config không nhận remote update | Last-known safe default đúng |
| MG-58 | Flag `OFF` nhưng schema mới không đọc được bởi legacy | Rollback BLOCK |
| MG-59 | App cũ còn dùng backend trong rollout | API backward compatibility |
| MG-60 | Server mới trả optional field mà client cũ không hiểu | Tolerant contract |
| MG-61 | List-to-actionable P95 Android | Trong ngưỡng, n≥120 |
| MG-62 | List-to-actionable P95 iOS | Trong ngưỡng, n≥120 |
| MG-63 | Jank 1.000 frames, Android 60 Hz | Dưới budget đúng tool |
| MG-64 | Hitches iOS 1.000 frames | Đúng iOS metric definition |
| MG-65 | Peak Android PSS từ 10 workload passes | Không coi Java heap=total |
| MG-66 | Peak iOS footprint từ 10 passes | Không so trực tiếp PSS |
| MG-67 | 120 logical list refreshes | Count physical GET per journey |
| MG-68 | P95 latency đo với network khác baseline | INVALID comparison |
| MG-69 | 20 samples nhưng threshold cần 120 | INSUFFICIENT_EVIDENCE |
| MG-70 | Speed tốt nhưng 3 drafts mất | BLOCK hard integrity |
| MG-71 | Release build flag code không có fallback | HOLD |
| MG-72 | Canary chỉ có flagship devices | Incomplete coverage |
| MG-73 | Canary phát hiện crash/ANR/jetsam spike | Halt/rollback safe path |
| MG-74 | Canary phát hiện cross-account leak | Stop incident, không thương lượng |
| MG-75 | Rollback flag sau upgrade schema destructive | Không hứa khôi phục dữ liệu |
| MG-76 | Rollback rehearsal trước canary | PASS với active/pending state |
| MG-77 | Tắt flag khi device offline | Behavior được ghi và thử |
| MG-78 | Không còn legacy consumers, xóa abstraction | Regression/retirement tests |
| MG-79 | `NOT RUN` bị trình bày như `PASS` | Quality reporting FAIL |
| MG-80 | Trường hợp rollout không có owner/monitor | HOLD/review |

### Kế hoạch áp dụng

- **P0/P1 hard guards:** MG-05, MG-09, MG-17, MG-28, MG-35, MG-41–50, MG-51, MG-70, MG-74.
- **Bridge/lifecycle:** MG-11–30, MG-52–53.
- **Navigation/compatibility:** MG-31–40, MG-57–60.
- **Performance & operational safety:** MG-61–80.
- Mỗi ca có `platform/build/OS/seed/expected/actual/run ID`; một ca `NOT APPLICABLE` cần lý do rõ và **không được đếm là PASS**.
- `PASS` của Android không thay evidence iOS, vì lifecycle, metrics và device characteristics khác nhau.

## 42. Fixture thực hành: chọn cách chuyển UI của “Phiếu hiện trường”

### 42.1. Quy ước chung

Đây là **bộ dữ liệu đào tạo giả định**, không phải một benchmark hoặc QA đã thực thi. Ngày đánh giá **15/12/2026 (UTC+7)**. Nhóm chuẩn bị `5.0.0-rc04` và so **bốn phương án độc lập**, reset fixture/DB/network giữa mỗi phương án:

| Option | Phạm vi | Phần giữ ổn định | Ước lượng công sức |
|---|---|---|---:|
| **L0** | Giữ legacy Android XML/Fragment, iOS UIKit | Repository/DB/nav cũ | 0 dev-days mới |
| **H1** | Chuyển header/trạng thái list sang Compose/SwiftUI trong host cũ | List body, detail, repo/DB/nav | 6 dev-days / 8 regression tests mới |
| **S2** | Chuyển **entire ticket list UI** sang Compose/SwiftUI, giữ detail legacy qua coordinator, một repo/outbox | Schema DB, API, auth, detail, writer | 18 dev-days / 26 tests mới |
| **R3** | Rewrite đồng thời list+detail+repository+schema+navigation | Backend authorization còn nguyên | 44 dev-days / 52 tests mới |

**Các dev-days là ước lượng tổng công sức Android+iOS**, không phải ngày lịch cố định. Khung sprint của fixture có **20 dev-days** cho lần thay đổi này. Để vào release cần qua **tất cả hard gates** tại 42.3; công sức vượt 20 dev-days cần thay scope hoặc phê duyệt lịch riêng, không tự coi 44 ngày là “chỉ chậm một chút”.

### 42.2. Thiết bị, dữ liệu và phép đo

| Biến | Android D | iPhone I |
|---|---|---|
| Build | `versionCode=5004`, Android API 34, mid-tier 60 Hz, release-like | `buildNumber=704`, iOS 17, iPhone đời cũ còn hỗ trợ 60 Hz, test/release-like |
| UI legacy | Fragment XML/RecyclerView | UIKit table/navigation |
| UI mới | Compose list trong Fragment host | SwiftUI list trong UIHostingController |
| Time-to-actionable | P95 từ tap mở list đến list usable | P95 cùng user journey nhưng marker iOS |
| Frame measure | Jank rate trên 1.000 frames theo Android tool | Hitches/jank theo iOS tool trên 1.000 frames |
| Memory | Peak app PSS qua 10 passes | Peak physical footprint qua 10 passes |
| Network | HTTP GET requests/list logical refresh | Cùng logical scope |
| Dataset | 200 ticket, 100 thumbnail, 200 seeded offline drafts | 200 ticket, 100 thumbnail, 200 seeded offline drafts |

Điều kiện đo: `LAB_WIFI` RTT 40 ms, 30 Mbps down, backend staging cố định, account A sở hữu ticket #42, B sở hữu #77; mỗi candidate đo 120 `list_to_actionable` samples, 1.000 frames, 10 memory passes và 120 logical list refreshes **trên mỗi platform**. Mọi con số bảng là **giá trị tổng hợp đã cho**, không có raw 120 observations để suy ra P99 hay confidence interval.

**Bất biến nghiệp vụ:** ticket #42 của A revision=7 tại thời điểm seed, #77 của B revision=4. Local drafts/outbox được seed riêng cho từng platform và từng candidate; **không cộng** dữ liệu hay server effects giữa các lần thử độc lập. Test upgrade cần giữ nguyên đúng 200/200 drafts, `accountScope`, `opId`, media references và trạng thái `PENDING`.

### 42.3. Chín hard gates đã ký trước khi nhìn kết quả

| Mã | Android D | iPhone I | Minimum evidence |
|---|---|---|---|
| `AUTH` | 0 unauthorized read/write và 0 cross-account cache leak | Như Android | Required account/negative tests |
| `DRAFT` | 0/200 offline drafts mất sau nâng cấp | Như Android | 200 seeded drafts mỗi OS/candidate |
| `ROUTE` | **6/6** route parity journeys | **6/6** | Cold/warm deep link, login redirect, push, filter/back, account switch, offline |
| `OP` | **1 effect/opId** cho thử nghiệm idempotency | **1 effect/opId** | Retry + lost ACK tests |
| `A11Y` | **8/8** accessibility cases | **8/8** | TalkBack/VoiceOver, labels, font/contrast |
| `LT` | P95 ≤450 ms | P95 ≤450 ms | n≥120 mỗi OS/candidate |
| `JK` | Jank ≤3,0% | Hitch/jank ≤3,0% | n≥1.000 frames mỗi OS/candidate |
| `NW` | GET calls/list refresh ≤4 | ≤4 | 120 list journeys mỗi OS/candidate |
| `ME` | Peak PSS ≤190 MiB | Peak footprint ≤170 MiB | 10 workload passes mỗi OS/candidate |

**Tất cả chín gates là HARD** trong fixture. Quy tắc không thêm +10% regression guard từ bài khác, không tự nâng ngưỡng sau khi thấy kết quả. Với số samples dưới minimum, trả `INSUFFICIENT_EVIDENCE`, không PASS dù measured p95 thấp.

**Khác nhau theo platform:** `ME` là Android PSS và iOS physical footprint, không thể so trực tiếp tuyệt đối. `LT` cùng journey nhưng nguồn instrumentation và OS lifecycle khác; verdict phải trên từng nền tảng.

### 42.4. Kết quả đo Android D

| Option | LT P95 ms | JK %/1.000 frames | NW GET/journey | ME peak MiB PSS | AUTH | Lost drafts /200 | ROUTE | OP effects/opId | A11Y |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| **L0** | 560 | 4,1% | 5 | 160 | PASS | 0 | 6/6 | 1 | 8/8 |
| **H1** | 545 | 3,7% | 5 | 164 | PASS | 0 | 6/6 | 1 | 8/8 |
| **S2** | 410 | 2,7% | 3 | 175 | PASS | 0 | 6/6 | 1 | 8/8 |
| **R3** | 300 | 2,1% | 2 | 205 | PASS | **3** | **5/6** | 1 | 8/8 |

### 42.5. Kết quả đo iPhone I

| Option | LT P95 ms | JK %/1.000 frames | NW GET/journey | ME peak MiB footprint | AUTH | Lost drafts /200 | ROUTE | OP effects/opId | A11Y |
|---|---:|---:|---:|---:|---|---:|---:|---:|---:|
| **L0** | 540 | 3,9% | 5 | 140 | PASS | 0 | 6/6 | 1 | 8/8 |
| **H1** | 528 | 3,6% | 5 | 143 | PASS | 0 | 6/6 | 1 | 8/8 |
| **S2** | 395 | 2,5% | 3 | 157 | PASS | 0 | 6/6 | 1 | 8/8 |
| **R3** | 290 | 2,0% | 2 | 188 | PASS | **2** | **5/6** | 1 | **7/8** |

### 42.6. Diễn giải trước khi tính

- `L0`/`H1`: không mất dữ liệu nhưng **LT, JK, NW** vẫn vượt hard budgets. Đây là lý do UI header chuyển một phần chưa đủ để xuất xưởng với chính sách mới, dù H1 có cải thiện nhẹ.
- `S2`: cả hai platforms có **9/9 gates PASS**, sử dụng repo/outbox/schema cũ và có route flag fallback được kiểm trong fixture.
- `R3`: LT/JK/NW đẹp nhất nhưng Android **mất 3/200 drafts**, iOS **mất 2/200**, cả hai sai một route journey, peak memory vượt ngưỡng; iOS thêm một accessibility fail. Data loss là **critical hard blocker**, không thể bù bằng latency tốt.
- `AUTH` và `OP` đều PASS theo fixture vì backend authz/idempotency được giữ độc lập UI, nhưng điều đó **không** chứng minh đã test thật trên repository.
- Mọi candidate là **run độc lập từ seed đã reset**; không cộng số lost drafts Android + iOS thành “5 người dùng thật bị ảnh hưởng”, cũng không cộng 3/200 của R3 với 0/200 của S2.

### 42.7. Ownership và rollback

| Option | Có thể tắt renderer bằng flag? | Có thay schema? | Rủi ro rollback |
|---|---|---|---|
| L0 | Không áp dụng | Không | Legacy baseline |
| H1 | Có, khi host/contract còn | Không | Thấp hơn nhưng chưa đạt gates |
| S2 | **Có, đã giả định rehearsal PASS** | **Không** | Cần bảo đảm route/back/active state |
| R3 | Flag UI không khôi phục được dữ liệu | **Có** | **Không có rollback an toàn** khi drafts đã mất |

Không lấy dữ liệu tập thực hành để tự tuyên “canary đã phát hành”. Ở mục 43, nhóm chỉ **chấp thuận đề xuất** S2 cho limited canary sau khi có bằng chứng kiểm thử thật tương ứng.

## 43. Timeline T0–T22: quyết định từ một đợt migration RC-04

Tất cả mốc theo **ngày 15/12/2026, Asia/Ho_Chi_Minh (UTC+7)**. Các bảng benchmark và QA là **số liệu đầu vào giả định**, không phải runner thật. Những run L0/H1/S2/R3 được reset fixtures riêng trên Android/iOS; **một luồng S2 Android end-to-end riêng** minh họa offline save và lost ACK, không cộng mutation của luồng này vào các run performance/upgrade độc lập.

| Mốc | Giờ | Diễn biến / bằng chứng |
|---|---|---|
| T0 | 08:00 | Mobile Lead/QA/Security ký đủ 9 gates mục 42.3, capacity 20 dev-days, điều kiện không mất draft và 6/6 route parity. |
| T1 | 08:05 | Freeze `5.0.0-rc04`, Android D 5004/API34 và iPhone I 704/iOS17, LAB_WIFI, 200 ticket +100 ảnh, 200 offline drafts cho **từng candidate/platform**. |
| T2 | 08:10 | QA xác nhận mỗi candidate/platform có 120 list timing samples, 1.000 frames, 10 memory passes, 120 list refresh journeys. |
| T3 | 08:20 | L0: Android `LT560ms/JK4,1%/NW5`, iOS `LT540ms/JK3,9%/NW5`. Legacy vẫn giữ correctness, nhưng ba budget perf/network không đạt. |
| T4 | 08:30 | H1 header: Android `LT545ms/JK3,7%/NW5`, iOS `LT528ms/JK3,6%/NW5`; không mất draft nhưng vẫn fail LT/JK/NW. |
| T5 | 08:40 | S2 list vertical slice: Android `LT410ms/JK2,7%/NW3/ME175MiB`; iOS `LT395ms/JK2,5%/NW3/ME157MiB`; không đổi database/API. |
| T6 | 08:50 | R3 big bang: Android `LT300ms`, iOS `LT290ms`, nhưng memory 205/188 MiB và cần DB schema migration lớn. |
| T7 | 09:00 | Offline upgrade QA trên 200 seeded drafts mỗi platform/candidate: L0/H1/S2 giữ 200/200; **R3 Android mất 3/200, iOS mất 2/200**. |
| T8 | 09:10 | Route parity 6 cases/platform: L0/H1/S2 đạt 6/6; R3 chỉ 5/6 ở cả hai platform do cold deep link sau login trả sai màn. |
| T9 | 09:15 | Negative auth tests cho A/B và opId retry: cả bốn candidate có `AUTH=PASS`, `OP=1 effect/opId` trong fixture vì backend contract giữ nguyên. |
| T10 | 09:20 | A11Y 8 required cases/platform: Android tất cả 8/8; iOS R3 7/8 vì VoiceOver action label thiếu, các candidate khác 8/8. |
| T11 | 09:25 | QA kiểm compatibility/flag: S2 dùng legacy coordinator và read/write repo, có mock rollback rehearsal PASS; R3 schema destructive **không** rollback bằng renderer flag. |
| T12 | 09:30 | QA chấm 9 gates: L0/H1 đều **6 PASS, 3 BLOCK** trên mỗi OS; S2 **9/9 PASS** cả hai; R3 Android **6 PASS, 3 BLOCK**, iOS **5 PASS, 4 BLOCK**. |
| T13 | 09:35 | So thay đổi S2 vs L0: Android nhanh hơn 150ms, iOS nhanh hơn 145ms; GET giảm từ 5 xuống 3 trên mỗi list journey; memory tăng 15/17 MiB theo metric riêng. |
| T14 | 09:40 | **Harness end-to-end S2 Android riêng**: A offline mở #42 rev7, lưu một draft bằng opId `op-A42-1` với local receipt PENDING; chưa có HTTP. |
| T15 | 09:45:00 | A có mạng, S2 shared sync worker gửi `op-A42-1` attempt 1 với expectedRev7; server authz/ledger hợp lệ, **commit #42 rev8** rồi response/ACK mất. |
| T16 | 09:45:02 | Worker retry **cùng account+opId+bodyHash**, backend trả receipt rev8 từ ledger, **không tạo rev9**. Client cập nhật SYNCED sau receipt. |
| T17 | 09:50 | A logout, B login trên Android D; B mở deep link #42 nhưng backend **403**, UI mới không lấy cache A; #77 của B vẫn rev4. |
| T18 | 09:55 | Tắt flag list của S2 trong rehearsal, legacy list mở lại cùng DB/session và hiển thị #42 theo account đúng; không đổi schema, không xóa draft. |
| T19 | 10:00 | Mobile/QA lập ADR `MIG-TICKET-LIST-017`: S2 giữ write path và auth, chưa migrate detail/nav/DB, capacity 18≤20 dev-days, 26 tests. |
| T20 | 10:05 | Release Manager chấp thuận **đề xuất limited canary S2** sau khi có test thật và security review; **chưa bật production flag hay phát hành store**. |
| T21 | 10:10 | R3 bị BLOCK vì data loss/route/memory/a11y; H1 được giữ làm nội bộ/learning step, chưa thể đạt RC gate; legacy L0 vẫn là fallback kỹ thuật. |
| T22 | 10:15 | Kết thúc fixture: server test harness S2 có ticket #42 **rev8**, #77 **rev4**, `op-A42-1` tạo **1 effect từ 2 HTTP attempts**; rollout thật **chưa diễn ra**. |

### Ba phép phân biệt quan trọng

1. **Performance & upgrade test snapshots:** Mỗi candidate/platform được reset; 200 seeded drafts là **200 records kiểm migration**, không phải 200 server mutations.
2. **End-to-end S2 Android riêng:** `op-A42-1` là một operation mới trong harness biệt lập. Nó có một local commit, **hai network attempts**, **một server effect**. Các giá trị #42 rev8 cuối timeline chỉ thuộc harness này.
3. **Rollout status:** `S2 đạt lab gates theo fixture` khác `S2 đã được phát hành/kiểm chứng trên production`. T20 chỉ là **đề xuất đủ điều kiện canary** dựa số liệu giả định, không có proof về deploy thật.

### Những kết luận không được tự suy

- Không tự tính P99 từ P95 tổng hợp hoặc khẳng định mọi Android/iPhone đều có hiệu năng như thiết bị tham chiếu.
- Không lấy `R3 lost=3+2=5` để tuyên “5 người dùng thực tế mất dữ liệu”; hai bộ drafts trong lab giả định khác platform và các run độc lập.
- Không gọi bản nháp PENDING là đã sync trước T16.
- Không tính 2 HTTP attempts thành 2 mutations.
- Không khẳng định tắt renderer flag sẽ phục hồi dữ liệu của R3.
- Không gộp Android PSS và iOS physical footprint làm một số memory bình quân.

## 44. Thực hành: 40 câu hỏi quyết định di trú

Giải **chỉ từ dữ kiện mục 42–43** và kiến thức của bài. Không tự thêm users, commits, devices, migrations hay threshold. Đề tách khỏi đáp án ở mục 45.

### A. Nguyên tắc, kiến trúc và platform

1. Phân biệt đổi renderer với di trú repository và schema. Vì sao gộp trong một PR làm khó rollback?
2. `Strangler pattern` và `branch by abstraction` giúp di trú list như thế nào?
3. Tại sao `ComposeView` trong Fragment cần strategy phù hợp view lifecycle?
4. `UIHostingController` giải quyết vấn đề gì và **không** giải quyết vấn đề gì?
5. Một source of truth cho list/draft/outbox nghĩa là gì khi XML và Compose cùng tồn tại?
6. Vì sao `rememberSaveable` hoặc SwiftUI `@State` không được làm nơi lưu nháp duy nhất?
7. Vì sao cần một owner navigation khi Fragment NavHost/Compose hoặc UIKit/SwiftUI trộn?
8. `expand–migrate–contract` khác đổi icon/theme ở điểm nào?
9. Vì sao `fallbackToDestructiveMigration` không phù hợp cho DB có offline drafts?
10. Tại sao toggle feature flag không đồng nghĩa rollback database và server effects?

### B. Chấm hard gates trên cả hai nền tảng

11. Kể tên **9 hard gates** của fixture và minimum evidence cho LT/JK/NW/ME/DRAFT.
12. L0 trên Android và iOS FAIL những gates nào, mỗi platform có mấy PASS?
13. H1 FAIL những gates nào? Nó có làm mất offline drafts không?
14. S2 trên Android: kiểm từng gate, kết luận tổng PASS/BLOCK.
15. S2 trên iPhone: kiểm từng gate, có thể lấy iPhone 157 MiB so trực tiếp Android 175 MiB không?
16. R3 Android FAIL những gates nào? Lost drafts bao nhiêu và tỷ lệ?
17. R3 iOS FAIL những gates nào? Lost drafts bao nhiêu và tỷ lệ?
18. Tại sao R3 với LT 300/290 ms vẫn phải loại?
19. Với `ROUTE=5/6` có đạt gate `6/6` không? Sai một cold deep link sau login có đáng chặn release không?
20. Nếu một candidate đủ mọi threshold nhưng chỉ có 20/120 timing samples, verdict evidence là gì?

### C. Tính tác động, requests và capacity

21. Android S2 cải thiện LT từ 560 xuống 410 ms bao nhiêu ms và % so L0?
22. iOS S2 cải thiện LT từ 540 xuống 395 ms bao nhiêu ms và %?
23. H1 cải thiện LT so L0 bao nhiêu ms/% mỗi platform? Vì sao không đủ?
24. S2 giảm Android/iOS jank bao nhiêu **điểm phần trăm** so L0 và tỷ lệ tương đối?
25. S2 tăng peak memory so L0 bao nhiêu MiB trên từng OS? Headroom đến limit bao nhiêu?
26. R3 vượt peak memory limit bao nhiêu MiB trên từng OS?
27. S2 giảm bao nhiêu GET requests trên một list journey so L0?
28. Với 120 list refreshes/platform, L0/H1/S2/R3 có bao nhiêu requests/platform? Chênh L0 vs S2 là bao nhiêu cả hai OS?
29. R3 nhanh hơn S2 bao nhiêu ms mỗi OS, nhưng trả giá gì về data/route/accessibility?
30. S2 cần bao nhiêu dev-days/new tests? Còn bao nhiêu dev-days trong capacity 20; R3 vượt bao nhiêu?

### D. Offline, rollout và phương án kiến trúc

31. T14 offline `op-A42-1`: có HTTP và server effect chưa? UI phải hiển thị gì?
32. T15 server rev7→rev8 nhưng ACK mất; client biết chắc thành công ngay chưa?
33. T16 retry cùng account/opId/bodyHash tạo bao nhiêu server effects và revision cuối là gì?
34. T17 B có thể xem ticket #42 chỉ vì đang dùng đúng Android D không? Outcome và lý do?
35. Đề xuất ít nhất 16 ca MG-xx phải chạy trên RC thật để bao phủ bridges, auth, offline, route, a11y, performance và rollback.
36. Viết 5–8 dòng ADR cho S2, ghi excluded scope, hard gates, fallback, owner và retire plan.
37. Nếu App Store/Play Store rollout mới được pause, người đã cài bản mới có tự về version cũ không? Cần làm gì?
38. Nếu S2 canary có peak memory tăng ở low-RAM Android nhưng iOS ổn, nhóm nên phản ứng thế nào?
39. Nếu business muốn chuyển luôn schema trong RC-04, cần những bằng chứng mới và migration paths nào?
40. Kết luận tại T20: L0/H1/S2/R3 trạng thái gì, đã có production evidence và store rollout thật chưa?

### Bài nộp

- Bảng **4 options × 2 platforms × 9 hard gates**, đánh `PASS/BLOCK`, không thay threshold.
- Bảng phép tính **LT improvement, jank giảm pp, memory tăng/headroom, GET calls, dev-days**.
- Sơ đồ seam `UI → state holder → repository → DB/outbox → API`, đánh dấu **write owner**.
- One-page ADR có rollback rehearsal, điều kiện halt, OS/device/migration coverage và owner.
- Ít nhất 16 ca MG-xx có expected/actual/test run status; khi chưa chạy, ghi `NOT RUN`.
- Một memo rõ **S2 eligible for proposed canary** chứ không phải “đã triển khai thành công”.

## 45. Đáp án tự đối chiếu: hard gates, phép tính và quyết định

<details>
<summary>Mở đáp án sau khi tự giải bài thực hành RC-04</summary>

### 45.1. Khái niệm và giới hạn của bridge (câu 1–10)

**1.** Thay renderer chỉ đổi lớp trình bày, giữ repository/schema/route contract. Di trú repository thay source logic/state flows; thay schema đổi persisted data và upgrade paths. Gộp nhiều lớp trong một PR khiến khó xác định lỗi và **flag UI không thể phục hồi dữ liệu đã bị migration xóa**.

**2.** Strangler pattern chuyển từng route/slice từ legacy sang modern qua router/coordinator; branch by abstraction giữ cùng `TicketListContract` để hai implementations cùng tồn tại. Không cần rewrite mọi màn trước khi release.

**3.** Fragment lifecycle và **view lifecycle** không trùng nhau; `ComposeView` cần composition dispose lúc view thực sự destroyed. `DisposeOnViewTreeLifecycleDestroyed` là lựa chọn thường phù hợp khi host Compose trong Fragment View; vẫn phải test navigation, recreate, pooling nếu có.

**4.** `UIHostingController` cho SwiftUI view nằm trong UIKit controller hierarchy. Nó **không** tự giải quyết navigation ownership, repo/API, authz, offline outbox, task cancellation hoặc migration data.

**5.** UI legacy/new đọc một repository/state holder nhất quán; thao tác lưu/sync qua **một command handler và một opId**. Không để hai renderer tự tạo worker hoặc state machine riêng.

**6.** `rememberSaveable`, `@State`, `@StateObject` chủ yếu điều khiển state hiển thị theo lifecycle; không thay DB transaction durable cho bản nháp/outbox. OS/process/app upgrade có thể làm mất state chỉ giữ trong UI.

**7.** Hai navigation owners có thể push hai detail screens, đổi route sai và làm back stack mất filter/scroll; một coordinator route/auth/deep link giúp kiểm một transition cho mỗi intent.

**8.** Expand–migrate–contract đụng đến phiên bản persisted data/API, có khả năng mất user data/khó rollback. Đổi icon/theme thường không cần nâng schema hoặc đổi request semantics.

**9.** Room destructive fallback có thể **xóa dữ liệu trong các bảng được quản lý** nếu thiếu migration path. Với 200 offline drafts/outbox, điều đó vi phạm hard `DRAFT=0 lost`. Phải tạo và test migration path, không chọn cách xóa dữ liệu để hết crash.

**10.** Feature flag thường chỉ thay code path/renderer; schema destructive, backend commits và dữ liệu không tương thích **không tự được hoàn tác**. Cần rollback rehearsal, data recovery hoặc roll-forward migration plan riêng.

### 45.2. Bảng 9 hard gates cho 4 options × 2 platforms

Ký hiệu `P` = PASS, `B` = BLOCK theo fixture. **Đây là kết quả kỳ vọng từ số liệu giả định**, không phải kết quả thực thi QA trên thiết bị.

| Option/platform | AUTH | DRAFT | ROUTE | OP | A11Y | LT | JK | NW | ME | Tổng |
|---|---|---|---|---|---|---|---|---|---|---|
| L0 Android | P | P | P | P | P | **B** | **B** | **B** | P | **6P/3B** |
| L0 iOS | P | P | P | P | P | **B** | **B** | **B** | P | **6P/3B** |
| H1 Android | P | P | P | P | P | **B** | **B** | **B** | P | **6P/3B** |
| H1 iOS | P | P | P | P | P | **B** | **B** | **B** | P | **6P/3B** |
| **S2 Android** | P | P | P | P | P | P | P | P | P | **9P/0B** |
| **S2 iOS** | P | P | P | P | P | P | P | P | P | **9P/0B** |
| R3 Android | P | **B** | **B** | P | P | P | P | P | **B** | **6P/3B** |
| R3 iOS | P | **B** | **B** | P | **B** | P | P | P | **B** | **5P/4B** |

**11.** Chín hard gates: `AUTH` no unauthorized/cache leak; `DRAFT` **0 lost trong 200** seeded drafts/OS; `ROUTE=6/6`; `OP=1 effect/opId`; `A11Y=8/8`; `LT≤450ms` với n≥120; `JK≤3%` trên ≥1.000 frames; `NW≤4 GET/journey` với 120 journeys; `ME≤190MiB Android PSS` hoặc `≤170MiB iOS footprint`, ≥10 passes.

**12.** L0 fail `LT`, `JK`, `NW` trên cả hai platforms, còn `AUTH/DRAFT/ROUTE/OP/A11Y/ME` PASS ⇒ **6/9 PASS** mỗi OS.

**13.** H1 fail cùng ba gates `LT`, `JK`, `NW` trên Android và iOS; **không mất draft trong fixture** (0/200), nhưng cải thiện một header chưa đủ đạt release budgets.

**14.** S2 Android: AUTH pass, DRAFT0/200, ROUTE6/6, OP1, A11Y8/8, LT410≤450, JK2,7≤3, NW3≤4, ME175≤190 ⇒ **9/9 PASS**.

**15.** S2 iOS: AUTH pass, DRAFT0/200, ROUTE6/6, OP1, A11Y8/8, LT395≤450, JK2,5≤3, NW3≤4, ME157≤170 ⇒ **9/9 PASS**. Không so trực tiếp 157 MiB footprint với 175 MiB Android PSS vì metric definitions và OS khác.

**16.** R3 Android fail `DRAFT` (**3/200=1,50%** bị mất), `ROUTE` (5/6) và `ME` (205>190). PASS 6/9 nhưng **BLOCK**, dù LT tốt nhất.

**17.** R3 iOS fail `DRAFT` (**2/200=1,00%**), `ROUTE` (5/6), `A11Y` (7/8) và `ME` (188>170). PASS 5/9 ⇒ **BLOCK**.

**18.** R3 không thể bù data loss/route mismatch/accessibility/memory bằng LT300/290ms. Chưa có rollback an toàn cho schema destructive; chọn R3 là không đáp ứng policy.

**19.** `ROUTE=5/6` là fail. Cold deep link sau login có thể mở sai phiếu/màn và gây lỗi permission/navigation: đây là required journey đã ký, không thể chấp nhận với mục tiêu 6/6.

**20.** N=20 thời gian đo ít hơn n≥120 ⇒ `INSUFFICIENT_EVIDENCE` cho gate LT, bất kể P95 tạm tính thấp; không được tuyên all-gates PASS.

### 45.3. Phép tính hiệu năng, bộ nhớ, requests và công sức

Định nghĩa:
- `improvement_% = 100 × (baseline − candidate) / baseline`.
- `jank_reduction_pp = baseline_jank% − candidate_jank%`.
- `relative_jank_reduction_% = 100 × jank_reduction_pp / baseline_jank%`.
- `memory_headroom = limit − actual`. MiB theo **metric riêng từng OS**.

| Phép tính S2 vs L0 | Android D | iPhone I |
|---|---:|---:|
| LT baseline → candidate | 560→410 ms | 540→395 ms |
| LT nhanh hơn | **150 ms** | **145 ms** |
| LT cải thiện tương đối | **26,79%** | **26,85%** |
| JK baseline → candidate | 4,1→2,7% | 3,9→2,5% |
| Jank giảm tuyệt đối | **1,4 pp** | **1,4 pp** |
| Jank giảm tương đối | **34,15%** | **35,90%** |
| Memory baseline → candidate | 160→175 MiB PSS | 140→157 MiB footprint |
| Memory tăng | **+15 MiB** | **+17 MiB** |
| Headroom đến hard limit | **+15 MiB** | **+13 MiB** |
| GET/list journey | 5→3 | 5→3 |
| GET tiết kiệm/journey | **2 calls** | **2 calls** |

**21.** Android 560−410=**150ms**, 150/560≈**26,79%**.

**22.** iOS 540−395=**145ms**, 145/540≈**26,85%**.

**23.** H1 Android 560−545=**15ms**, 15/560≈**2,68%**; iOS 540−528=**12ms**, 12/540≈**2,22%**. H1 vẫn 545/528>450, 3,7/3,6>3% jank và 5>4 GET/journey, nên fail hard release gates.

**24.** Android jank 4,1−2,7=**1,4 pp**, (1,4/4,1)≈**34,15%** giảm tương đối. iOS 3,9−2,5=**1,4 pp**, (1,4/3,9)≈**35,90%**.

**25.** Memory Android S2 tăng **15MiB PSS**, còn 190−175=**15MiB headroom**. iOS tăng **17MiB footprint**, còn 170−157=**13MiB headroom**. Không gọi +15 và +17 là cùng loại memory measurement.

**26.** R3 Android vượt 205−190=**15MiB**; iOS vượt 188−170=**18MiB**.

**27.** S2 giảm **2 GET/journey** trên cả hai platforms, không đồng nghĩa giảm 2 mutations: GET là requests đọc, mutation effect khác.

**28.** Số GET nếu mỗi logical refresh có đúng số đã cho:

| Option | GET / platform / 120 journeys | GET cả Android+iOS / 240 journeys |
|---|---:|---:|
| L0 | 5×120=**600** | **1.200** |
| H1 | 5×120=**600** | **1.200** |
| S2 | 3×120=**360** | **720** |
| R3 | 2×120=**240** | **480** |

S2 tiết kiệm so L0 **240 GET mỗi platform**, tổng **480 GET trên hai platforms**. Các tổng này là requests đọc trong benchmark fixture, **không chứa** attempts của `op-A42-1` trong harness T14–T16.

**29.** R3 nhanh hơn S2: Android 410−300=**110ms**, iOS 395−290=**105ms**. Đổi lại R3 mất 3/200 và 2/200 drafts, route 5/6 cả hai, iOS A11Y7/8, memory vượt 15/18MiB và rollback dữ liệu không an toàn.

**30.** S2 **18 dev-days, 26 regression tests mới**; capacity 20 nên còn **2 dev-days** theo estimate. R3 44 dev-days, vượt 44−20=**24 dev-days** và có 52 tests mới; việc chấp thuận thay scope chưa được ghi trong fixture.

### 45.4. Offline, rollback và kiến trúc (câu 31–40)

**31.** T14 A offline lưu `op-A42-1` vào DB/outbox: **một local commit**, 0 HTTP requests và 0 server effects. UI ghi “Đã lưu trên thiết bị, chưa đồng bộ”, không báo đã hoàn tất server.

**32.** T15 server commit #42 rev7→rev8 rồi ACK bị mất. Client **chưa biết chắc** kết quả qua request timeout; cần retry/reconcile với opId/receipt, không tự tạo opId mới.

**33.** T16 retry đúng account/opId/bodyHash: server tra ledger trả receipt rev8, không tạo rev9. Một logical operation, **2 HTTP mutating attempts, 1 server effect**, server cuối **rev8**.

**34.** B dùng cùng thiết bị sau khi A logout không trở thành owner #42. Backend trả **403**; UI phải clear/cache scope, không render phiếu A trong phiên B. Ticket #77 của B vẫn revision=4.

**35.** Ví dụ 22 ca cần chạy thực tế: `MG-05`, `MG-09`, `MG-11`, `MG-13`, `MG-17`, `MG-19`, `MG-21`, `MG-24`, `MG-28`, `MG-31`, `MG-35`, `MG-41`, `MG-46`, `MG-48`, `MG-51`, `MG-61`, `MG-62`, `MG-65`, `MG-66`, `MG-67`, `MG-74`, `MG-76`. Đây là **22 ca đề xuất**; tất cả `NOT RUN` nếu chưa có evidence trong repo/dàn máy thật.

**36.** ADR mẫu ngắn:

> `MIG-TICKET-LIST-017`: chấp thuận **đề xuất S2** — list Android Views→Compose, iOS UIKit→SwiftUI, giữ detail/nav coordinator/repository/schema/API/outbox hiện hành.  
> Hard gates: account authz, 0 lost drafts, route6/6, op1, a11y8/8, LT/JK/NW/ME theo mỗi OS; trên fixture S2 9/9 PASS.  
> L0/H1 chưa đạt LT/JK/NW; R3 mất drafts và route, memory/a11y sai, không được rollout.  
> Dự kiến 18 dev-days/26 tests trong capacity 20; Android/iOS Leads sở hữu bridges, QA và backend owner bảo đảm data/authz.  
> Renderer flag theo OS/cohort/session, legacy fallback khi schema còn tương thích; rehearsal và active-state recovery phải test thật.  
> Canary chỉ sau real QA/performance/security evidence; stop nếu lost draft, unauthorized data, crash/memory/route regressions.  
> Gỡ legacy khi production adoption/rollback window/old consumers được chứng minh; không để double stack vô thời hạn.

**37.** Pause staged rollout trên store chỉ ngăn/giới hạn phân phối thêm theo cơ chế hỗ trợ; **không tự downgrade** app đã cài. Cần remote flag nếu có, hotfix/update, backend compatibility, monitoring và support policy. Data migration destructive có thể yêu cầu roll forward/repair chứ không toggle.

**38.** Nếu Android low-RAM cohort tăng memory: **halt Android canary/ramp**, kiểm device/build/OS/performance source, lấy heap/graphics/Perfetto traces, xác minh PSS và process deaths, tắt renderer flag khi fallback an toàn, tạo issue/root cause và retest. Không dùng iOS PASS để bác bỏ Android regression.

**39.** Nếu thêm schema trong RC-04: cần migration path từ mọi supported versions (V1/V2/V3...), seeded pending drafts/media/outbox, disk-full/process-death recovery, encryption/account isolation, data parity, API backward compatibility và **rehearsed safe rollback/roll-forward**. Phải version risk plan/budget, không tự mở rộng S2 thành R3.

**40.** T20: **S2 được đề xuất ELIGIBLE_FOR_CANARY** vì 9/9 hard gates ở **fixture**; L0 baseline vẫn là fallback nhưng không đạt release performance gates; H1 là bước chuyển nội bộ và cũng chưa đạt; R3 **BLOCK** do data loss/route/memory/iOS a11y. **Chưa có production evidence, chưa bật flag, chưa phát hành store**. Cần real build/QA/security verification rồi mới triển khai canary thật.

### 45.5. Tổng kết tự kiểm

| Option | Android | iOS | Dữ liệu/offline | Verdict |
|---|---|---|---|---|
| L0 | 6P/3B | 6P/3B | Không mất draft | Legacy fallback, không đạt RC gates |
| H1 | 6P/3B | 6P/3B | Không mất draft | Internal migration step/HOLD |
| **S2** | **9P/0B** | **9P/0B** | 200/200 draft/OS | **Đề xuất limited canary có điều kiện** |
| R3 | 6P/3B | 5P/4B | **3/200 Android, 2/200 iOS bị mất** | **BLOCK** |

**Bài học:** Phương án có P95 tốt nhất không nhất thiết phù hợp nâng cấp sản phẩm. S2 được chọn vì thay một seam đủ giá trị mà **giữ nguyên các bất biến dữ liệu, điều hướng và auth**; các layer còn lại có thể di trú trong những bước riêng sau khi evidence đủ.

</details>

## 46. Kotlin/JUnit: đánh giá hard gates mà không cho thiếu dữ liệu thành PASS

Một hàm quyết định thuần (dùng trong **CI/reporting backend**) giúp tránh lỗi “số P95 xanh nên GO” dù migration làm mất drafts. Nó **không** tự chạy benchmark hoặc xác thực metrics nguồn:

~~~kotlin
enum class MobilePlatform {
    ANDROID, IOS
}

enum class MigrationGateDecision {
    PASS, BLOCK, INSUFFICIENT_EVIDENCE
}

data class MigrationBudget(
    val platform: MobilePlatform,
    val listP95MaxMs: Double = 450.0,
    val jankRateMaxPercent: Double = 3.0,
    val maxGetsPerJourney: Int = 4,
    val peakMemoryMaxMiB: Double
)

data class MigrationEvidence(
    val platform: MobilePlatform,
    val authIsolationPassed: Boolean?,
    val draftsChecked: Int,
    val draftsLost: Int?,
    val routeCasesPassed: Int?,
    val effectsPerOpId: Int?,
    val accessibilityCasesPassed: Int?,
    val listP95Ms: Double?,
    val timingSamples: Int,
    val jankyFrames: Int?,
    val frameSamples: Int,
    val getsPerJourney: Int?,
    val listRefreshJourneys: Int,
    val peakMemoryMiB: Double?,
    val memoryPasses: Int
)

fun evaluateMigration(
    evidence: MigrationEvidence,
    budget: MigrationBudget
): MigrationGateDecision {
    if (evidence.platform != budget.platform) {
        return MigrationGateDecision.INSUFFICIENT_EVIDENCE
    }

    val lost = evidence.draftsLost
        ?: return MigrationGateDecision.INSUFFICIENT_EVIDENCE
    val routes = evidence.routeCasesPassed
        ?: return MigrationGateDecision.INSUFFICIENT_EVIDENCE
    val effects = evidence.effectsPerOpId
        ?: return MigrationGateDecision.INSUFFICIENT_EVIDENCE
    val a11y = evidence.accessibilityCasesPassed
        ?: return MigrationGateDecision.INSUFFICIENT_EVIDENCE
    val p95 = evidence.listP95Ms
        ?: return MigrationGateDecision.INSUFFICIENT_EVIDENCE
    val jankFrames = evidence.jankyFrames
        ?: return MigrationGateDecision.INSUFFICIENT_EVIDENCE
    val gets = evidence.getsPerJourney
        ?: return MigrationGateDecision.INSUFFICIENT_EVIDENCE
    val memory = evidence.peakMemoryMiB
        ?: return MigrationGateDecision.INSUFFICIENT_EVIDENCE
    val auth = evidence.authIsolationPassed
        ?: return MigrationGateDecision.INSUFFICIENT_EVIDENCE

    val enoughValidEvidence =
        evidence.draftsChecked >= 200 &&
        evidence.timingSamples >= 120 &&
        evidence.frameSamples >= 1_000 &&
        evidence.memoryPasses >= 10 &&
        evidence.listRefreshJourneys >= 120 &&
        lost in 0..evidence.draftsChecked &&
        routes in 0..6 &&
        a11y in 0..8 &&
        effects >= 0 &&
        jankFrames in 0..evidence.frameSamples &&
        gets >= 0 &&
        p95.isFinite() && p95 >= 0.0 &&
        memory.isFinite() && memory >= 0.0 &&
        budget.listP95MaxMs.isFinite() &&
        budget.peakMemoryMaxMiB.isFinite() &&
        budget.jankRateMaxPercent.isFinite() &&
        budget.listP95MaxMs >= 0.0 &&
        budget.peakMemoryMaxMiB >= 0.0 &&
        budget.jankRateMaxPercent >= 0.0

    if (!enoughValidEvidence) {
        return MigrationGateDecision.INSUFFICIENT_EVIDENCE
    }

    val jankPercent =
        100.0 * jankFrames / evidence.frameSamples

    val allPass =
        auth && lost == 0 &&
        routes == 6 &&
        effects == 1 &&
        a11y == 8 &&
        p95 <= budget.listP95MaxMs &&
        jankPercent <= budget.jankRateMaxPercent &&
        gets <= budget.maxGetsPerJourney &&
        memory <= budget.peakMemoryMaxMiB

    return if (allPass) {
        MigrationGateDecision.PASS
    } else {
        MigrationGateDecision.BLOCK
    }
}
~~~

**Giới hạn:** `authIsolationPassed=true` chỉ đáng tin khi đến từ security test run đã ký; `effectsPerOpId=1` phải đến từ backend receipt/ledger test; `platform` và memory unit phải từ measurement metadata, không từ JSON client tùy ý. `DRAFT=200` là threshold **riêng fixture**, không áp mặc định cho mọi app. Hàm cần bổ sung schema/rule version, run ID, device/OS/build provenance, unique samples và threshold policy ở sản phẩm thật.

### Ví dụ unit tests cho S2 và R3

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class MigrationGateTest {
    private val androidBudget = MigrationBudget(
        platform = MobilePlatform.ANDROID,
        peakMemoryMaxMiB = 190.0
    )

    private val s2Android = MigrationEvidence(
        platform = MobilePlatform.ANDROID,
        authIsolationPassed = true,
        draftsChecked = 200,
        draftsLost = 0,
        routeCasesPassed = 6,
        effectsPerOpId = 1,
        accessibilityCasesPassed = 8,
        listP95Ms = 410.0,
        timingSamples = 120,
        jankyFrames = 27,
        frameSamples = 1000,
        getsPerJourney = 3,
        listRefreshJourneys = 120,
        peakMemoryMiB = 175.0,
        memoryPasses = 10
    )

    @Test
    fun s2CanMeetAllLabGates() {
        assertEquals(
            MigrationGateDecision.PASS,
            evaluateMigration(s2Android, androidBudget)
        )
    }

    @Test
    fun dataLossAlwaysBlocks() {
        assertEquals(
            MigrationGateDecision.BLOCK,
            evaluateMigration(
                s2Android.copy(
                    listP95Ms = 300.0,
                    draftsLost = 3
                ),
                androidBudget
            )
        )
    }

    @Test
    fun missingSamplesNeverPass() {
        assertEquals(
            MigrationGateDecision.INSUFFICIENT_EVIDENCE,
            evaluateMigration(
                s2Android.copy(timingSamples = 20),
                androidBudget
            )
        )
    }

    @Test
    fun wrongPlatformCannotUseOtherMemoryBudget() {
        assertEquals(
            MigrationGateDecision.INSUFFICIENT_EVIDENCE,
            evaluateMigration(
                s2Android.copy(platform = MobilePlatform.IOS),
                androidBudget
            )
        )
    }

    @Test
    fun brokenDeepLinkBlocks() {
        assertEquals(
            MigrationGateDecision.BLOCK,
            evaluateMigration(
                s2Android.copy(routeCasesPassed = 5),
                androidBudget
            )
        )
    }
}
~~~

Các đoạn trên là **mã minh họa chưa chạy JUnit/Gradle**. Dù test hàm trả PASS với readout S2 giả định, nó không có nghĩa app thật đạt release gates: CI phải xác minh **raw evidence và nguồn sinh kết quả** trước.

## 47. Swift/XCTest: policy tương tự, bộ nhớ iOS không dùng PSS Android

Ví dụ pure Swift giúp minh họa quyết định trên **dữ liệu đã được QA xác minh**, không phải đo Instruments:

~~~swift
import Foundation

enum ReviewDecision: Equatable {
    case pass
    case block
    case insufficientEvidence
}

struct IOSMigrationReadout {
    let accountIsolationApproved: Bool?
    let checkedDrafts: Int
    let lostDrafts: Int?
    let passedRoutes: Int?
    let operationEffects: Int?
    let passedAccessibility: Int?
    let listP95Ms: Double?
    let timingSamples: Int
    let hitchFrames: Int?
    let totalFrames: Int
    let requestsPerRefresh: Int?
    let refreshSamples: Int
    let physicalFootprintMiB: Double?
    let memoryPasses: Int
}

func assessIOSMigration(
    _ report: IOSMigrationReadout
) -> ReviewDecision {
    guard
        let isolated = report.accountIsolationApproved,
        let lost = report.lostDrafts,
        let routes = report.passedRoutes,
        let effects = report.operationEffects,
        let a11y = report.passedAccessibility,
        let p95 = report.listP95Ms,
        let janky = report.hitchFrames,
        let requests = report.requestsPerRefresh,
        let footprint = report.physicalFootprintMiB,
        report.checkedDrafts >= 200,
        report.timingSamples >= 120,
        report.totalFrames >= 1000,
        report.refreshSamples >= 120,
        report.memoryPasses >= 10,
        lost >= 0, lost <= report.checkedDrafts,
        (0...6).contains(routes),
        (0...8).contains(a11y),
        effects >= 0,
        (0...report.totalFrames).contains(janky),
        requests >= 0,
        p95.isFinite, p95 >= 0,
        footprint.isFinite, footprint >= 0
    else {
        return .insufficientEvidence
    }

    let hitchRate = Double(janky) * 100.0 /
        Double(report.totalFrames)

    let pass =
        isolated &&
        lost == 0 &&
        routes == 6 &&
        effects == 1 &&
        a11y == 8 &&
        p95 <= 450 &&
        hitchRate <= 3.0 &&
        requests <= 4 &&
        footprint <= 170

    return pass ? .pass : .block
}
~~~

XCTest:

~~~swift
import XCTest

final class IOSMigrationGateTests: XCTestCase {
    private var s2: IOSMigrationReadout {
        IOSMigrationReadout(
            accountIsolationApproved: true,
            checkedDrafts: 200,
            lostDrafts: 0,
            passedRoutes: 6,
            operationEffects: 1,
            passedAccessibility: 8,
            listP95Ms: 395,
            timingSamples: 120,
            hitchFrames: 25,
            totalFrames: 1000,
            requestsPerRefresh: 3,
            refreshSamples: 120,
            physicalFootprintMiB: 157,
            memoryPasses: 10
        )
    }

    func testS2MeetsLabFixtureGates() {
        XCTAssertEqual(assessIOSMigration(s2), .pass)
    }

    func testDataLossAndAccessibilityBlock() {
        let r3 = IOSMigrationReadout(
            accountIsolationApproved: true,
            checkedDrafts: 200,
            lostDrafts: 2,
            passedRoutes: 5,
            operationEffects: 1,
            passedAccessibility: 7,
            listP95Ms: 290,
            timingSamples: 120,
            hitchFrames: 20,
            totalFrames: 1000,
            requestsPerRefresh: 2,
            refreshSamples: 120,
            physicalFootprintMiB: 188,
            memoryPasses: 10
        )
        XCTAssertEqual(assessIOSMigration(r3), .block)
    }

    func testUnknownSecurityEvidenceIsNotPass() {
        let unknown = IOSMigrationReadout(
            accountIsolationApproved: nil,
            checkedDrafts: 200,
            lostDrafts: 0,
            passedRoutes: 6,
            operationEffects: 1,
            passedAccessibility: 8,
            listP95Ms: 395,
            timingSamples: 120,
            hitchFrames: 25,
            totalFrames: 1000,
            requestsPerRefresh: 3,
            refreshSamples: 120,
            physicalFootprintMiB: 157,
            memoryPasses: 10
        )
        XCTAssertEqual(
            assessIOSMigration(unknown),
            .insufficientEvidence
        )
    }
}
~~~

**Giới hạn:** Hàm không kiểm URLSession/session identity, cross-scene ownership, source of metrics, OS version hay reliability của test harness. Nó chỉ đánh giá số liệu **đã được xác nhận**; sản phẩm thật nên dùng gate service/CI với provenance và schema version chung, không nhúng release policy vào một screen ViewModel.

## 48. CI/release pipeline cho hai framework cùng tồn tại

~~~mermaid
flowchart TD
    A["PR / migration feature branch"] --> B["Static analysis + unit/contract tests"]
    B --> C["Android release-like bridge tests"]
    B --> D["iOS release-like bridge tests"]
    C --> E["Auth/account/offline upgrade test"]
    D --> E
    E --> F["Route, A11Y, UI parity"]
    F --> G["Performance samples + memory/net"]
    G --> H{"Evidence đầy đủ?"}
    H -->|"Không"| I["HOLD + instrument/retest"]
    H -->|"Có"| J{"Hard gates PASS?"}
    J -->|"Không"| K["BLOCK: sửa, thu hẹp slice, retry"]
    J -->|"Có"| L["Rollback rehearsal + ADR review"]
    L --> M["Proposed canary"]
    M --> N["Production cohort + real telemetry"]
    N --> O{"SLO/privacy/data vẫn giữ?"}
    O -->|"Không"| P["Halt/flag fallback/incident"]
    O -->|"Có"| Q["Controlled ramp + retire legacy"]
~~~

### Làm sao tránh CI test “xanh giả”?

- Không chỉ test modern list bằng mocked repository rồi bỏ hẳn legacy route comparison.
- Không đánh `NOT RUN` / `N/A` như `PASS`.
- Giữ artifact SHA/version/toolchain, OS/device IDs, DB schema fixture, sample counts và trace IDs.
- Kiểm đúng release-like builds với obfuscation/optimization, not just debug.
- Log reset seed, cache warm/cold state và network profile cho từng candidate.
- Ghi **first attempt outcomes** cho flaky tests, không retry đến khi xanh.
- Không bỏ security/privacy checks ra khỏi CI vì “migrate UI không sửa backend”.
- Kiểm app cũ + API backend mới và app mới + backend compatibility window.
- Trước khi tắt flag: chạy test active form/back stack/outbox, không chỉ cold launch empty DB.

### Chính sách khi telemetry chưa đủ

Nếu canary chỉ có 20 timing samples trên một thiết bị, không đủ đưa ra P95 gate theo fixture n≥120: giữ `INSUFFICIENT_EVIDENCE` và đo tiếp; không tự tăng lên 100% rollout. Một sự cố data leak/lost drafts phát hiện sớm phải **HALT** dù sampling P95 chưa đủ.

## 49. Khi canary phát sinh lỗi: runbook theo mức rủi ro

Không nên chỉ có câu “rollback nếu có lỗi”. Với slice UI, người trực vận hành cần biết **lỗi nào được chữa bằng tắt flag, lỗi nào phải xử lý dữ liệu**.

| Tình huống | Hành động ngay | Bằng chứng và bước tiếp |
|---|---|---|
| ComposeView/SwiftUI list crash tăng | Halt ramp, chọn legacy renderer nếu compatible | Crash/OS/build/route/flag cohort, hotfix |
| Android low-RAM OOM hoặc iOS jetsam | Tạm disable modern list theo cohort, profile | Peak memory, retained view/task, image cache |
| UI sai phiếu sau deeplink | Tắt route modern, backend authz vẫn chạy | Route id/account/expected resource, UI tests |
| Cached ticket A xuất hiện dưới B | **Security incident: stop và điều tra**, không chỉ tắt UI | Truy cập dữ liệu, cache, authz, impacted accounts |
| Draft/outbox mất sau DB migration | Dừng phát hành, bảo toàn storage/backup, data recovery/roll forward | Pre/post schema, opIds, migration logs |
| Backend 409 spike | Giữ pending, stop overwrite, kiểm revision | Server/current vs local snapshot, merge policy |
| Duplicate mutation | Chặn double dispatch, dùng ledger/idempotency | OpId/account/body hash/receipts |
| App cũ bị lỗi API sau backend deploy | Khôi phục compatibility, có thể roll forward backend | Old-client request traces, supported versions |
| Remote flag không cập nhật trên thiết bị offline | Dùng last-known safe variant và hỗ trợ | Flag TTL, session state, update strategy |
| Dashboard không có mẫu | **HOLD**, không kết luận ổn | Sampling/observability/consent/data pipeline |

### Quy trình xử lý sự cố tối thiểu

1. **Triage tác động:** private data, offline writes, route accessibility, crash hay latency; severity theo business.
2. **Freeze release/ramp phù hợp:** không để thêm người dùng rơi vào nhánh lỗi.
3. **Chọn hành động an toàn:** renderer flag, backend compatibility fix, hotfix hoặc read-only khi bảo vệ dữ liệu.
4. **Giữ evidence:** redacted logs, build SHA, flag version, device/OS, opId, schema version và trace.
5. **Reconcile state:** drafts/outbox/server receipts; tránh rollback mù tạo mutation lần hai.
6. **Retest:** lỗi gốc + negative auth/offline/upgrade + performance trên affected cohort.
7. **Phục hồi có kiểm:** đo lại và ramp thận trọng; review ADR/owners/legacy deletion plan.

**Một lớp UI mới crash có thể rollback bằng flag; một migration dữ liệu đã xóa drafts thì không thể “chữa” bằng đổi giao diện cũ.** Tài liệu điều phối phải ghi khác biệt đó trước khi rollout.

## 50. Checklist Android: Views → Compose theo từng lát cắt

### Tiền đề và giao diện

- [ ] Hợp đồng list/detail gồm `ticketId/accountScope/revision/status` được test trên legacy.
- [ ] Phạm vi first slice không đổi Room schema/outbox/auth/navigation cùng lúc.
- [ ] `ComposeView` trong Fragment có `ViewCompositionStrategy` đúng **view lifecycle**.
- [ ] Không giữ reference Activity/View cũ khi Fragment view destroyed.
- [ ] `AndroidView` dùng `factory/update` đúng, không đăng ký listeners gây double side effects.
- [ ] Compose list dùng stable IDs, state snapshot và back/scroll restoration.
- [ ] `collectAsStateWithLifecycle`/ViewModel owner đúng, không tạo duplicate cold Flow upstream.
- [ ] Chỉ một event owner cho row tap, refresh, retry và navigation.
- [ ] Không giữ draft quan trọng duy nhất trong `remember`/`rememberSaveable`.
- [ ] Error/empty/loading/stale/offline/permission denied UX giữ đúng.
- [ ] TalkBack, font scale, contrast, large touch targets và landscape/multiwindow được kiểm.

### Dữ liệu, nâng cấp và điều hướng

- [ ] Legacy/new renderers dùng **cùng repo, DB và outbox write path**.
- [ ] A logout→B login/late callback/cache no cross-account.
- [ ] Cold deep links, push warm link, filter/back và login redirect đạt route parity.
- [ ] Android process death/rotation giữ draft/outbox; view state có đường phục hồi.
- [ ] Room migrations nếu có được test V1→VN từ exported schemas/seeded drafts.
- [ ] Không có destructive fallback làm xóa user data.
- [ ] WorkManager sync được khởi từ domain scheduler, không từ Composable mỗi lần render.
- [ ] Lost ACK retry cùng opId/body/owner không tạo server effect mới.
- [ ] Server 401/403/409/429 vẫn có handling, không đổi nghĩa khi thay UI.
- [ ] Flag fallback thử trên active route và offline—not only clean launch.

### Hiệu năng và release

- [ ] Benchmark release-like Android mid/low RAM và hiện rõ device/API/refresh.
- [ ] LT P95, frame jank, peak PSS, GET/list journey có n và nguồn đo.
- [ ] Không chấm Android bằng iOS memory/first draw measurements.
- [ ] Telemetry gắn build/version/route variant nhưng không log raw ticket/ảnh/token.
- [ ] Cảnh báo canary cho OOM/ANR, mất draft, 403 anomalies và duplicate operations.
- [ ] Rollback/hotfix owner, app version support, legacy removal criteria có trong ADR.
- [ ] Các ca MG Android còn `NOT RUN` không được tuyên PASS.

## 51. Checklist iOS: UIKit → SwiftUI theo từng lát cắt

### Interop và state ownership

- [ ] `UIHostingController` được đặt trong UIKit navigation/coordinator đúng phạm vi.
- [ ] `UIViewRepresentable`/`UIViewControllerRepresentable` có create/update/teardown đúng khi cần.
- [ ] SwiftUI `@ObservedObject` dùng khi coordinator sở hữu store; `@StateObject` khi view thật sự sở hữu store.
- [ ] Không có hai `refresh()` từ UIKit `viewDidAppear` và SwiftUI `.task`.
- [ ] Task/Combine subscriptions cancel khi controller/scene rời scope.
- [ ] `@MainActor` UI mutations và Swift concurrency isolation phù hợp.
- [ ] `SceneDelegate`/multi-scene navigation route đúng, Universal Links không trùng stack.
- [ ] VoiceOver, Dynamic Type, Reduce Motion và focus order đạt required tests.
- [ ] `List` stable identity/id đúng, không dùng list position làm business identity.
- [ ] Back/pop giữ filter/scroll và form data qua navigation.

### Data/upgrade/compatibility

- [ ] SwiftUI list mới dùng cùng repository/persistent store/outbox cũ.
- [ ] UIKit detail hiện tại vẫn nhận đúng `ticketId` từ SwiftUI event.
- [ ] Callback A sau logout không render vào phiên B.
- [ ] Keychain/session và per-account caches không lẫn trong nhiều scenes.
- [ ] Local draft không sống duy nhất trong `@State`/`@StateObject`.
- [ ] Core Data/SwiftData/SQLite migration (nếu có) có model version, upgrade fixtures và recovery.
- [ ] Không xóa draft/outbox khi app suspended/crashed/upgrade.
- [ ] URLSession background uploads/retries không được tạo thêm bởi SwiftUI view reinit.
- [ ] Server receipts/idempotency/revision và API backward compatibility giữ nguyên.
- [ ] Tắt SwiftUI renderer được rehearsal khi active, background và offline.

### Performance và vận hành

- [ ] List-to-actionable có app-defined marker đúng, không coi UIKit/SwiftUI first draw là business ready.
- [ ] Instruments/OSSignposter/XCTest/Organizer được dùng đúng source semantics.
- [ ] Peak physical footprint/jetsam đo đúng workload, không so trực tiếp Android PSS.
- [ ] Hitches/energy và requests được theo dõi khi bọc UIKit trong SwiftUI.
- [ ] iOS deployment target/SDK availability được kiểm cho API mới.
- [ ] Build/dSYM, crashes, rollout stage và feature assignment được lưu đúng.
- [ ] Privacy/VoiceOver/storage hard gates được QA xác minh độc lập Android.
- [ ] Các ca MG iOS còn `NOT RUN` không tự được tính PASS.

## 52. Checklist đa nền tảng: quyết định tiếp tục hay giữ lại

- [ ] Có một **migration map**: các slice đã chuyển, seam còn lại, phụ thuộc và owner.
- [ ] Hợp đồng cũ được ghi bằng behavior tests trước khi rewrite.
- [ ] Một nơi quyết định session/account, route ownership và command dispatch.
- [ ] Một source of truth và **một writer** đối với durable records/outbox.
- [ ] Deep links, push, back, permission, offline, account switch có test.
- [ ] Tách UI migration khỏi database/backend migration khi có thể.
- [ ] Nếu đổi DB: expand/migrate/contract, tests từ mọi supported versions và disk-full recovery.
- [ ] Server vẫn hỗ trợ ứng dụng cũ trong compatibility window đã công bố.
- [ ] Legacy/modern variants không tự thay security/authorization/consent.
- [ ] Flag assignment có cohort, OS/build support, safe default và expiry/owner.
- [ ] Đã diễn tập tắt flag khi screen active, offline, background và có pending draft.
- [ ] Hard gates `AUTH/DRAFT/ROUTE/OP/A11Y/LT/JK/NW/ME` được cố định trước số đo.
- [ ] Platform-specific metrics, sample count, P95 method và device/network profile rõ.
- [ ] `INSUFFICIENT_EVIDENCE` không bị thay bằng PASS để kịp deadline.
- [ ] Không so PSS và iOS footprint như cùng một phép đo.
- [ ] Có rollout pause/hotfix, crash/ANR/jetsam, security/data-loss incident response.
- [ ] Production adoption được xác minh trước khi remove legacy code/data.
- [ ] ADR ghi alternatives, rejected big-bang, cost và điều kiện revisit.
- [ ] Phần chi phí hai implementations song song có deadline và cleanup plan.
- [ ] Tất cả quyết định GO/HOLD/BLOCK dựa trên **evidence**, không tính số screens migrated làm mục tiêu duy nhất.

### Bảng quyết định cuối mỗi slice

| Status | Ý nghĩa | Bước tiếp theo |
|---|---|---|
| `PROPOSED` | Chưa có contract/benchmark đủ | Định nghĩa slice, đo baseline |
| `INTERNAL_ONLY` | Có thể học/test nội bộ nhưng chưa đạt release gates | Sửa đúng metric/route |
| `INSUFFICIENT_EVIDENCE` | Thiếu samples/test/coverage | Instrument/retest |
| `BLOCKED` | Hard data/security/performance/route fail | Thu hẹp/sửa, không rollout |
| `ELIGIBLE_FOR_CANARY` | Đã qua real lab gates và rollback rehearsal | Quyết định canary có owner |
| `CANARY_MONITORING` | Flag thật đã bật cho cohort | Theo dõi guardrails |
| `ADOPTED` | Production evidence đủ và ổn định | Ramp, chuẩn bị retire legacy |
| `ROLLED_BACK` | Đã thực thi fallback/repair an toàn | Incident/postmortem |
| `SUPERSEDED` | ADR mới thay quyết định cũ | Audit các consumers còn lại |

**Trong tình huống T20, S2 chỉ được đề xuất cho canary dựa trên fixture giáo dục**; không ghi `CANARY_MONITORING` hoặc `ADOPTED` khi chưa có hoạt động release thực.

## 53. Phản mẫu điển hình trong di trú từng phần

| Phản mẫu | Rủi ro | Thay bằng |
|---|---|---|
| “Rewrite hết sẽ sạch hơn” | Blast radius quá lớn | Chọn seam/slice nhỏ, có gates |
| Cùng PR đổi Compose, DB, API, auth | Khó quy lỗi/rollback | Tách các lớp theo rủi ro |
| Coi UI mới là source of truth | Mất dữ liệu khi process death | Repository + persistent DB/outbox |
| Hai ViewModel cùng gửi `completeTicket` | Double mutation | Một command owner |
| UIKit và SwiftUI đều gọi refresh | Duplicate network, state race | Một store/coordinator |
| ComposeView dùng lifecycle owner sai | State loss/leak | ViewCompositionStrategy phù hợp |
| `AndroidView.update` tạo listener vô hạn | Double callbacks | Register/cleanup theo lifecycle |
| `UIViewRepresentable.updateUIView` gắn delegate mới mỗi lần | Repeat events | Stable Coordinator/teardown |
| Dùng index list để mở ticket | Sai ID khi reorder | Stable ticketId |
| Modern route tạo NavHost thứ hai không bridge | Back stack rối | Single navigation coordinator |
| Cold deep link không test sau login | Mở sai phiếu | Route parity contract |
| Để draft chỉ trong `rememberSaveable` | Data-loss after update | DB transaction durable |
| Dùng `fallbackToDestructiveMigration` cho outbox | Mất dữ liệu | Explicit tested migrations |
| Hai databases cùng writable | Split-brain | Single-writer facade |
| Shadow read thành shadow write production | Double business effect | Shadow reads read-only/redacted |
| So snapshots khác revision rồi kết luận bug | False diff | Compare consistency window |
| UI flag được xem là DB rollback | Data không phục hồi | Safe schema strategy |
| Tắt flag lúc form đang nhập không lưu | Lost intent | Save first/session-stable flag |
| Tắt rollout = app đã tự downgrade | Không đúng store behavior | Hotfix/compat fallback |
| Dùng P95 tốc độ bù lost draft | Sai hard constraints | Block integrity failures |
| Gộp Android PSS và iOS footprint | Không cùng metric | Separate OS budgets |
| App mới chạy tốt trên flagship là đủ | Low RAM/accessibility bị bỏ qua | Device matrix |
| `N/A` hoặc `NOT RUN` tính là PASS | Sai evidence | Honest status |
| Retry flaky test đến khi xanh | Che instability | First result + root cause |
| API mới phá old clients | Backward compatibility fail | Expand/contract/version support |
| “100% screens migrated” là thành công | Có thể kèm bugs/complexity | UX and invariants evidence |
| Để legacy code mãi không owner | Long-lived maintenance tax | ADR expiry/retirement gates |
| Không có incident playbook | Không xử lý canary đúng lúc | Owner, halt, rollback rehearsal |

**Khả năng chuyển từng phần không tự động giảm chi phí**: nếu team giữ cả hai implementations trong nhiều năm, state mapping và test burden có thể tăng. Mỗi slice phải đi kèm tiêu chí **retirement**.

## 54. Tài liệu tham khảo chính thức

**Lưu ý kỹ thuật:** AndroidX/Compose, SwiftUI/UIKit, Room/Core Data/SwiftData và API test/benchmark thay đổi theo SDK/toolchain. Các đoạn Kotlin/Swift là **mã giáo dục, chưa chạy Gradle/Xcode** trong repository được giao; phải đối chiếu deployment targets và dependency versions trước khi đưa vào production.

### Android / Google

- [Android Developers — Migration strategy: Views to Compose](https://developer.android.com/develop/ui/compose/migrate/strategy): khuyến nghị migrate **từng phần**, Compose/Views cùng tồn tại.
- [Android Developers — Using Compose in Views](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/compose-in-views): `ComposeView` và `ViewCompositionStrategy` theo Fragment/lifecycle.
- [Android Developers — Views in Compose](https://developer.android.com/develop/ui/compose/migrate/interoperability-apis/views-in-compose): `AndroidView` cho legacy widgets.
- [Android Developers — Compose state and state hoisting](https://developer.android.com/develop/ui/compose/state-hoisting): định nghĩa state owner/single source of truth.
- [Android Developers — Lifecycle-aware StateFlow in Compose](https://developer.android.com/develop/ui/compose/state): `collectAsStateWithLifecycle` theo UI lifecycle.
- [Android Developers — Guide to app architecture](https://developer.android.com/topic/architecture): repositories, UI/data layers, unidirectional flow.
- [Android Developers — Navigation](https://developer.android.com/guide/navigation): deep links, back stack, View/Compose navigation.
- [Android Developers — Room migrations](https://developer.android.com/training/data-storage/room/migrating-db-versions): auto/manual migrations, test exported schema và cảnh báo destructive fallback.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): persistent background synchronization.
- [Android Developers — Macrobenchmark](https://developer.android.com/topic/performance/benchmarking/macrobenchmark-overview): startup/frame timing measurement.
- [Android Developers — Android vitals](https://developer.android.com/google/play/vitals): production stability metrics.

### Apple / iOS

- [Apple Developer — UIKit integration with SwiftUI](https://developer.apple.com/documentation/swiftui/uikit-integration): hosting controllers, `UIViewRepresentable`, `UIViewControllerRepresentable`.
- [Apple Developer — UIHostingController](https://developer.apple.com/documentation/swiftui/uihostingcontroller): host SwiftUI root view trong UIKit.
- [Apple Developer — UIViewRepresentable](https://developer.apple.com/documentation/swiftui/uiviewrepresentable): bọc UIView và create/update lifecycle.
- [Apple Developer — Managing model data in your app](https://developer.apple.com/documentation/swiftui/managing-model-data-in-your-app): model ownership/state updates.
- [Apple Developer — Swift concurrency](https://developer.apple.com/documentation/swift): isolation/async/await/cancellation theo Swift SDK.
- [Apple Developer — Core Data](https://developer.apple.com/documentation/coredata): persistence và store migrations.
- [Apple Developer — SwiftData](https://developer.apple.com/documentation/swiftdata): model schemas và migration support.
- [Apple Developer — URLSession](https://developer.apple.com/documentation/foundation/urlsession): network/background tasks.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): performance/memory/hitches.
- [Apple Developer — Analyzing performance of shipping apps](https://developer.apple.com/documentation/xcode/analyzing-the-performance-of-your-shipping-app): Xcode Organizer/production telemetry.
- [Apple Developer — Accessibility](https://developer.apple.com/accessibility/): VoiceOver/Dynamic Type.

### Quy trình và bảo mật

- [Google SRE Workbook — Canarying Releases](https://sre.google/workbook/canarying-releases/): canary, blast radius, release risk.
- [Google SRE Workbook — Monitoring](https://sre.google/workbook/monitoring/): telemetry, alerts và evidence.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): mobile security baselines.
- [OWASP MASTG](https://mas.owasp.org/MASTG/): security testing, auth/storage/reliability.
- [W3C WCAG 2.2](https://www.w3.org/TR/WCAG22/): accessibility principles.

**Quan trọng:** Các liên kết phía trên là điểm tra cứu, không biến ngưỡng 450 ms, 3% jank, 190/170 MiB hay 200 drafts của fixture thành “chuẩn bắt buộc” của Google/Apple. Mỗi sản phẩm cần policy riêng, measurement definitions và risk approval.

## 55. Kết luận

**Di trú giao diện hoặc kiến trúc từng phần theo rủi ro là khả năng thay đổi một ứng dụng đang sống mà vẫn bảo vệ trải nghiệm, dữ liệu và khả năng quay lại an toàn.** Mục tiêu không phải tối đa số màn hình được viết lại, mà là giảm nợ kỹ thuật trong khi giữ đúng nghiệp vụ.

Mười nguyên tắc cần nhớ:

1. **Chọn slice nhỏ có giá trị và seam rõ**, thay vì đổi UI, repository, navigation, DB cùng lúc.
2. **Giữ một source of truth, một command/write owner**, kể cả khi legacy và modern UI cùng tồn tại.
3. **Interop là công cụ, không phải phép màu:** ComposeView/AndroidView và UIHostingController/UIViewRepresentable vẫn cần lifecycle/cancellation đúng.
4. **Deep links/back stack/account scope là contract**, không phải chi tiết trang trí.
5. **Draft/offline outbox phải bền vững qua app upgrade/process death**, không đặt duy nhất trong UI state.
6. **Schema/API migration có rủi ro khác UI migration:** expand–migrate–contract và test mọi upgrade path hỗ trợ.
7. **Feature flag chỉ đảo code path khi dữ liệu tương thích;** destructive migration cần kế hoạch recovery/roll forward.
8. **Hard gates trước performance score:** mất dữ liệu/cross-account leak không thể bù bằng P95 đẹp.
9. **Canary phải có owner, sample đủ, telemetry và rollback rehearsal**, không coi dashboard trống là an toàn.
10. **Gỡ legacy bằng evidence**, không giữ cả hai implementations mãi hoặc xóa sớm khi users/clients cũ còn phụ thuộc.

Trong tình huống RC-04, S2 thay list UI bằng Compose/SwiftUI và giữ detail/repository/schema để **đạt 9/9 hard gates trên cả hai nền tảng** theo dữ kiện đào tạo; R3 mở nhanh hơn nhưng mất drafts và sai route nên bị BLOCK. Hai HTTP attempts của một lần sync chỉ tạo một server effect nhờ một outbox/opId và backend idempotency. Tất cả chỉ là **kết luận trong fixture**, chưa có rollout production.

**Một cuộc di trú thành công là cuộc di trú mà nhóm có thể đo, giải thích, dừng, sửa và tiếp tục an toàn — không đánh đổi bản nháp, quyền truy cập hay niềm tin của người dùng lấy tốc độ viết lại mã.**
