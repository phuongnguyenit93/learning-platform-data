# Animation và chuyển trạng thái có kiểm soát

## 1. Animation là cách diễn đạt state, không phải nguồn sự thật

Trong giao diện khai báo (*declarative UI*), ứng dụng mô tả giao diện **phải trông như thế nào với state hiện tại**. Khi state thay đổi, framework cập nhật UI; animation nội suy các thuộc tính thị giác để người dùng hiểu sự thay đổi đó. Nhưng một hiệu ứng đẹp **không được quyết định thành công nghiệp vụ**.

Ví dụ ứng dụng giao hàng: nhân viên xem chi tiết đơn, mở rộng lịch sử, thêm ảnh chứng từ rồi bấm **Gửi** khi đang offline. Hiệu ứng thu/phóng của lịch sử chỉ liên quan đến bố cục; spinner gửi dữ liệu chỉ phản ánh việc đang xử lý. Nếu chưa có ACK từ máy chủ, app không được tự chuyển thành **“Đã gửi”** khi spinner chạy đủ hai giây.

Bài **“Animation và chuyển trạng thái có kiểm soát”** thuộc chương **Giao diện khai báo**, module **MOBILE_APPLICATION_DEVELOPMENT**. Nội dung tập trung vào **Jetpack Compose (Android)** và **SwiftUI (iOS)**, liên kết với SDK gốc, lifecycle, permission, offline storage, background work và quyết định khi nào dùng framework đa nền tảng. Những quyết định về tính đúng đắn của state vẫn cần thiết dù animation được tắt hoàn toàn.

**Sau bài học, người học có thể:**

- Phân biệt **domain state, UI state, animation state và one-shot effect**.
- Chọn loại animation cho thay đổi thuộc tính, hiển thị/ẩn, thay nội dung và điều hướng.
- Dùng Compose/SwiftUI để animate **đích đến của state** mà không nhúng side effect nghiệp vụ vào render.
- Xử lý thao tác liên tục, thay state giữa animation, request đến muộn, lifecycle và process death.
- Tôn trọng **reduced motion, accessibility, performance** và thiết kế ma trận kiểm thử kiểm chứng được.

## 2. Bốn loại state cần ranh giới rõ

| Loại state | Ví dụ ứng dụng giao hàng | Nơi quản lý | Độ bền cần thiết |
| --- | --- | --- | --- |
| **Domain state** | Biên bản `proof-17`, trạng thái outbox, ACK của server | Repository/database/backend | Bền vững khi thuộc nghiệp vụ |
| **UI state** | Loading, Empty, Content, Error; mở/đóng phần lịch sử | ViewModel/screen state | Một phần cần save/rebuild |
| **Animation state** | Alpha = 0,65, offset, scale và tiến độ chuyển động | Compose/SwiftUI animation runtime | Thường không cần lưu |
| **One-shot effect** | Điều hướng, mở camera/picker, snackbar, xin quyền | Event/effect handler có kiểm soát | Tùy hành động; không dùng animation để lưu hàng đợi |

Ví dụ `isExpanded = true` là **đích logic** của một phần lịch sử; việc giao diện vừa mở được 40% chiều cao là giá trị **trung gian thị giác**. Không lưu 40% vào database và coi đó là bằng chứng người dùng đã hoàn tất thao tác.

Bốn nguyên tắc:

1. **State sinh UI**, không suy ngược trạng thái nghiệp vụ từ vị trí hay màu hiện tại của một view.
2. **Animation mang ý nghĩa diễn đạt**: giúp định hướng, không phải một transaction, permission grant hay lệnh gửi mạng.
3. **State có thể đổi trong khi animation đang chạy**: người dùng thu gọn ngay khi đang mở, server trả lỗi, app vào nền. UI phải đi về **đích mới nhất**.
4. **Tắt animation không đổi nghiệp vụ**: các nút vẫn bấm được, lỗi vẫn hiện, dữ liệu vẫn được lưu/khôi phục đúng.

## 3. Luồng dữ liệu một chiều và nơi animation tham gia

~~~mermaid
flowchart TD
    U["Người dùng thao tác"] --> E["Event"]
    E --> VM["ViewModel / reducer"]
    VM --> ST["UI state"]
    ST --> VIEW["Compose / SwiftUI render"]
    VIEW --> AN["Animation giữa state cũ và đích mới"]
    VM --> CMD["Effect handler: repository / quyền / mạng"]
    CMD --> RESULT["Kết quả tác vụ / ACK / lỗi"]
    RESULT --> VM
    VIEW --> SEM["Semantics / focus / accessibility"]
~~~

Điều cố ý **không có** trong sơ đồ là một đường `AnimationEnded → ServerConfirmed`. Trong hệ thống đúng, chỉ kết quả đáng tin từ repository hoặc ACK server được lưu mới chuyển trạng thái nghiệp vụ.

Các kiểu chuyển động thường gặp:

| Kiểu | Khi nào dùng | Cần cảnh giác |
| --- | --- | --- |
| **Property animation** | Alpha, màu, vị trí, scale đổi theo target | Không tự animate mỗi lần recomposition |
| **Enter/exit** | Hiện banner lỗi, mở/thu khu vực chi tiết | Quản lý focus, semantics, huỷ giữa chừng |
| **Content transition** | Loading → Content, Empty → Content | Đừng làm flash toàn màn hình mỗi khi list đổi |
| **Gesture-driven** | Kéo bottom sheet, swipe item | Gesture có thể bị ngắt hoặc hủy |
| **Navigation transition** | Đi từ danh sách vào chi tiết | Stack và Back do navigation quản lý |
| **Repeated/looping** | Chỉ báo chờ khi thật sự đang chờ | Không chạy vô hạn gây mất tập trung/pin |

Recomposition trong Compose hoặc việc SwiftUI tính lại `body` là hoạt động bình thường. **Không biến mỗi lần render thành sự kiện bắt đầu animation hoặc một request mới**.

## 4. Mô hình hóa Loading, Empty, Content, Error trước khi animate

Một màn hình dữ liệu nên có state loại trừ mâu thuẫn, thay vì ba Boolean `loading`, `error`, `empty` có thể cùng bằng `true`.

~~~kotlin
sealed interface OrdersUiState {
    data object Loading : OrdersUiState
    data object Empty : OrdersUiState

    data class Content(
        val orders: List<OrderSummary>,
        val isRefreshing: Boolean = false
    ) : OrdersUiState

    data class Error(
        val message: String,
        val canRetry: Boolean
    ) : OrdersUiState
}

data class OrderSummary(
    val id: String,
    val title: String
)
~~~

Một số trường hợp không nên thay toàn bộ pha:

- Khi đang hiển thị danh sách và người dùng làm mới, giữ `Content(orders, isRefreshing = true)` nếu dữ liệu cũ vẫn hợp lệ. Chỉ báo nhỏ hợp lý hơn việc flash sang loading trắng.
- Nếu offline có cache đúng quyền, hiển thị cache kèm nhãn “Chưa cập nhật”, **không** diễn đạt là Empty.
- Nếu API trả lỗi nhưng có dữ liệu hiện hành, banner lỗi có thể giữ màn hình tương tác được; không nhất thiết thay cả màn hình bằng Error.
- Khi một đơn đổi trạng thái, animation cục bộ trên item đó có thể hữu ích; crossfade toàn bộ danh sách dễ làm mất vị trí cuộn.

| Transition | Mục đích | Motion hợp lý | Điều không được suy diễn |
| --- | --- | --- | --- |
| Loading → Content | Nội dung đã sẵn sàng | Crossfade nhẹ hoặc hiện trực tiếp | Không cần chờ fade xong mới được thao tác |
| Loading → Empty | Không tìm thấy bản ghi phù hợp | Hiện empty state rõ ràng | Offline/lỗi không được hiểu là Empty |
| Content → Error khi refresh | Báo lỗi nhưng giữ dữ liệu cũ | Banner xuất hiện | Không xóa cache đúng quyền |
| Content → Content | Cập nhật item hoặc badge | Animation chọn lọc | Không animate cả screen với mỗi Flow emission |
| PendingSync → Confirmed | Đã có ACK server | Nhãn/tick chuyển nhẹ | Không tự xác nhận theo timer |
| PermissionDenied → Retry | Giải thích cách phục hồi | Thông báo rõ, ít chuyển động | Không tự xin lại quyền liên tục |

Animation có thể cải thiện giao diện, nhưng **thiết kế state và hành vi lỗi** phải đúng trước.

## 5. Jetpack Compose: AnimatedVisibility và state đích

### 5.1. Ví dụ mở/thu lịch sử đơn hàng

~~~kotlin
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

@Composable
fun OrderHistory() {
    var expanded by rememberSaveable { mutableStateOf(false) }

    Column {
        Button(onClick = { expanded = !expanded }) {
            Text(if (expanded) "Thu gọn" else "Xem lịch sử")
        }

        AnimatedVisibility(
            visible = expanded,
            enter = fadeIn() + expandVertically(),
            exit = fadeOut() + shrinkVertically()
        ) {
            Text("Đơn đã được tiếp nhận và xử lý.")
        }
    }
}
~~~

**Cách đọc:**

- `expanded` là state đích. Animation chỉ nội suy giữa đang ẩn và đang hiện.
- Khi bấm liên tục, đích có thể đổi nhiều lần. Kết quả cuối cùng phải đúng `expanded`, không bị khóa ở giữa.
- `rememberSaveable` phù hợp với một Boolean UI nhỏ và việc save state trong điều kiện hệ thống hỗ trợ, **không** là chỗ lưu ID outbox hoặc bản ghi chưa gửi.
- UI cần có semantics và vùng chạm đủ rõ; người dùng trình đọc màn hình vẫn phải hiểu nút đang **mở rộng** hay **thu gọn**.

**Không gọi upload hoặc ghi DB trong thân `@Composable`.** Composable có thể được thực thi lại nhiều lần; sự kiện bấm cần đi tới ViewModel/use case.

### 5.2. Animate một thuộc tính bằng animate*AsState

~~~kotlin
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.tween
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue

@Composable
fun historyChevronAngle(expanded: Boolean): Float {
    val angle by animateFloatAsState(
        targetValue = if (expanded) 180f else 0f,
        animationSpec = tween(durationMillis = 180),
        label = "chevron-rotation"
    )
    return angle
}
~~~

Giá trị góc có thể dùng với `Modifier.rotate(angle)` cho icon thích hợp. Thời lượng 180 ms chỉ là **ví dụ minh họa**; sản phẩm cần quy tắc thiết kế và kiểm thử riêng. Giá trị góc không thay thế thông báo accessible “Đã mở rộng”.

### 5.3. Khi nào cần Animatable/updateTransition?

- `animate*AsState` hợp với một giá trị đích thay đổi theo state.
- `updateTransition` hữu ích khi nhiều thuộc tính như alpha/scale/màu cần cùng chuyển theo một trạng thái.
- `Animatable` và animation gesture phù hợp khi cần tự điều khiển tiến trình, thay target, snap về vị trí hoặc hủy/reverse.
- `rememberInfiniteTransition` dành cho chuyển động lặp thực sự cần thiết; tránh dùng animation vô hạn như bằng chứng công việc nền chắc chắn đang chạy.

Không nâng độ phức tạp khi một state Boolean và AnimatedVisibility đã đáp ứng. Mục tiêu là **dễ test và dễ bảo trì**, không phải nhiều controller hơn.

## 6. AnimatedContent: chuyển pha, không animate mọi lần dữ liệu thay đổi

Nếu dùng toàn bộ `OrdersUiState.Content(orders)` làm `targetState` của AnimatedContent, mỗi lần list đổi có thể làm crossfade cả màn hình. Tốt hơn: xác định **pha giao diện ổn định** rồi chỉ animate pha, còn cập nhật nhỏ xử lý bên trong Content.

~~~kotlin
import androidx.compose.animation.AnimatedContent
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.togetherWith
import androidx.compose.animation.core.tween
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

enum class ScreenPhase { LOADING, EMPTY, CONTENT, ERROR }

@Composable
fun OrdersPhaseView(
    phase: ScreenPhase,
    content: @Composable () -> Unit
) {
    AnimatedContent(
        targetState = phase,
        transitionSpec = {
            fadeIn(animationSpec = tween(160)) togetherWith
                fadeOut(animationSpec = tween(100))
        },
        label = "orders-phase"
    ) { current ->
        when (current) {
            ScreenPhase.LOADING -> Text("Đang tải danh sách")
            ScreenPhase.EMPTY -> Text("Chưa có đơn hàng")
            ScreenPhase.ERROR -> Text("Không thể tải danh sách")
            ScreenPhase.CONTENT -> content()
        }
    }
}
~~~

Trong app thật, thay `Text` lỗi bằng state có hướng dẫn, retry và accessibility. Nên chọn `Crossfade` hoặc một container nhỏ nếu chỉ cần thay nội dung đơn giản. `AnimatedContent` có thể giữ hai nội dung trong giai đoạn transition; **không đặt side effect ghi dữ liệu trong lambda nội dung**. Mã cần biên dịch với phiên bản Compose được dự án khóa; API/nhãn có thể khác theo phiên bản.

### 6.1. Chuyển pha khi dữ liệu đến liên tục

Khi request A trả về sau request B, animation vẫn có thể hiển thị nội dung A nếu ViewModel nhận kết quả sai. Chất lượng chuyển động **không sửa được race condition**. Điều kiện chống race phải nằm ở logic state:

~~~kotlin
data class ActiveOrder(
    val orderId: String,
    val requestId: Long,
    val title: String?
)

fun applyResult(
    current: ActiveOrder,
    resultOrderId: String,
    resultRequestId: Long,
    title: String
): ActiveOrder {
    if (current.orderId != resultOrderId ||
        current.requestId != resultRequestId) {
        return current
    }
    return current.copy(title = title)
}
~~~

Một lệnh mạng cũ có thể được hủy theo coroutine/structured concurrency khi không còn cần, nhưng phải tiếp tục xử lý trường hợp kết quả đến muộn hoặc backend đã thực hiện thao tác. UI transition chỉ phản ánh **state đã được lọc đúng**.

## 7. SwiftUI: withAnimation, transition và @State

SwiftUI theo nguyên tắc tương tự: state xác định nội dung của `body`, animation xác định cách chuyển giữa hai biểu diễn. Không dùng `body` như một event handler để ghi DB hoặc gửi mạng.

### 7.1. Mở/thu lịch sử với reduce motion

~~~swift
import SwiftUI

struct OrderHistoryView: View {
    @State private var expanded = false
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Button(expanded ? "Thu gọn" : "Xem lịch sử") {
                if reduceMotion {
                    expanded.toggle()
                } else {
                    withAnimation(.easeInOut(duration: 0.2)) {
                        expanded.toggle()
                    }
                }
            }

            if expanded {
                Text("Đơn đã được tiếp nhận.")
                    .transition(
                        reduceMotion
                            ? .opacity
                            : .opacity.combined(with: .move(edge: .top))
                    )
            }
        }
    }
}
~~~

`@State expanded` là trạng thái đích. `withAnimation` gắn animation với thay đổi state trong transaction, **không biến một side effect thành bền vững**. Khi người dùng bật Reduced Motion, ví dụ bỏ chuyển động vị trí và cập nhật state không qua animation transaction. Không được ẩn nội dung cần thiết vì animation đã bị tắt.

### 7.2. animation(_:value:) và kiểm soát phạm vi

~~~swift
import SwiftUI

struct SyncBadge: View {
    let isConfirmed: Bool
    @Environment(\.accessibilityReduceMotion) private var reduceMotion

    var body: some View {
        Label(
            isConfirmed ? "Đã gửi" : "Chờ đồng bộ",
            systemImage: isConfirmed ? "checkmark.circle.fill" : "clock"
        )
        .contentTransition(.opacity)
        .animation(
            reduceMotion ? nil : .easeInOut(duration: 0.18),
            value: isConfirmed
        )
    }
}
~~~

Mẫu giả định deployment target có hỗ trợ `contentTransition`; khi hỗ trợ phiên bản iOS cũ hơn, chọn API/transition tương thích theo `#available`. `isConfirmed` **phải lấy từ repository sau ACK server**, không được set `true` khi progress animation hết thời gian.

Gắn animation **theo `value` cụ thể** thay vì gắn một animation chung lên cây view lớn. Nếu thay identity qua `.id(...)` để tạo transition, phải cân nhắc nguy cơ reset focus, state form và subtree. Với view chứa dữ liệu người dùng đang nhập, giữ identity ổn định quan trọng hơn hiệu ứng đẹp.

### 7.3. State bất đồng bộ cần cô lập đúng

Trong Swift Concurrency, dữ liệu dùng để render UI thường được cập nhật qua view model ở ngữ cảnh **MainActor** hoặc cơ chế quan sát phù hợp. Không để callback nền tự sửa UI state sai isolation; cũng không phụ thuộc animation completion để ghi biên bản xuống database.

~~~swift
import SwiftUI

@MainActor
final class OrdersScreenModel: ObservableObject {
    enum Phase {
        case loading
        case empty
        case content
        case error
    }

    @Published private(set) var phase: Phase = .loading

    func showContent() {
        phase = .content
    }

    func showError() {
        phase = .error
    }
}
~~~

Đây là model minh họa các pha; ứng dụng thật cần repository và quy tắc kiểm tra kết quả request thuộc ID màn hình hiện tại. Khi View bị tạo lại, model/repository phải giúp tái dựng state đúng, **không cố khôi phục từng frame animation cũ**.

## 8. Chọn API theo ý nghĩa chuyển động, không theo độ phức tạp

| Nhu cầu | Compose | SwiftUI | Điều kiện đi kèm |
| --- | --- | --- | --- |
| Hiện/ẩn section | `AnimatedVisibility` | `if` + `transition` | Semantics và focus |
| Đổi alpha, offset, scale | `animate*AsState` | `.animation(_:value:)` | State đích cụ thể |
| Nhiều thuộc tính chung một state | `updateTransition` | Transaction/animation theo value | Không lệch nhau khi hủy |
| Thay nhóm nội dung | `AnimatedContent`, `Crossfade` | Transition được gắn với identity phù hợp | Đừng flash cả màn hình vì một item |
| Kéo/điều khiển tương tác | `Animatable` và gesture APIs | Gesture state/animation | Xử lý cancel/reversal |
| Chuyển destination | Navigation transitions theo thư viện | NavigationStack và transition được hỗ trợ | Back stack do navigation quản lý |
| Chuyển động lặp | Infinite transition khi thật cần | Repeat/timeline phù hợp | Quản lý lifecycle và reduce motion |

Không nhất thiết hai nền tảng phải có từng frame giống nhau. **Ý nghĩa, phản hồi, khả năng thao tác và state cuối** mới là hợp đồng dùng chung giữa Android và iOS. Những animation phụ thuộc gesture, vòng đời hoặc API accessibility nên được triển khai phù hợp SDK gốc của từng nền tảng, kể cả khi phần lớn UI dùng Flutter/React Native/KMP.

## 9. Reduce Motion và accessibility là chức năng bắt buộc

Không phải người dùng nào cũng muốn zoom, parallax, spring hoặc hiệu ứng di chuyển lớn. Một animation có thể tạo cảm giác chóng mặt, cản tập trung, làm mất vị trí đọc hoặc gây khó với thiết bị trợ năng.

### 9.1. Chính sách giảm chuyển động

- Khi hệ thống hoặc sản phẩm báo cần **Reduce Motion**, chuyển trạng thái tức thì hoặc dùng fade nhẹ; tránh bounce, di chuyển dài và chuyển động lặp không thiết yếu.
- **Giữ nguyên thông tin**: Loading, Pending, Error, Confirmed đều phải được thể hiện ngay cả khi animation tắt.
- Đừng dùng màu/chuyển động làm dấu hiệu duy nhất. `Đã gửi` cần chữ hoặc semantics phù hợp, không chỉ dấu tick bay qua.
- Kiểm tra thứ tự focus, màn hình đọc, vùng chạm và Dynamic Type/font lớn.
- Tránh nhấp nháy hoặc rung liên tục để báo lỗi; hiệu ứng không được là cách duy nhất thông báo trạng thái khẩn.

### 9.2. Android và iOS

Compose có các cơ chế chịu ảnh hưởng hệ thống về thời lượng animation, nhưng **không được mặc định mọi animation tự viết hoặc plugin đều tôn trọng animator duration scale**. Kiểm thử trên bản Android mục tiêu khi animation scale bị tắt/giảm, với TalkBack và font lớn. Khi dùng animation tùy biến, cung cấp đường không chuyển động hoặc giảm chuyển động theo yêu cầu sản phẩm và API hệ thống.

SwiftUI có `@Environment(\.accessibilityReduceMotion)` như ví dụ. Khi yêu cầu này được bật, tránh animation di chuyển mạnh hoặc dùng `withAnimation` không cần thiết. Với cả hai nền tảng, **state cuối, thao tác Back và quyền truy cập nội dung** không được phụ thuộc animation.

### 9.3. Focus khi phần tử xuất hiện/biến mất

Một dialog lỗi mở bằng fade phải xuất hiện trong thứ tự focus hợp lý. Khi một section bị thu gọn, thành phần đang focus trong section đó không nên để screen reader mắc vào nội dung đã bị ẩn. Khi có banner đồng bộ, không để thay đổi lặp theo từng frame phát ra thông báo accessibility liên tục.

**Semantics cũng là một phần của state**, không phải chỉ là thuộc tính hình ảnh: accessibility label nên phản ánh `Đã mở rộng`, `Chờ đồng bộ`, `Không thể lưu` hoặc `Đã xác nhận`.

## 10. Thao tác liên tiếp, hủy animation và race condition

Khi user bấm mở, lập tức bấm đóng rồi đổi sang màn hình khác, animation có thể chưa hoàn thành. Framework có thể retarget/cancel tùy API. **Điều kiện nghiệm thu là UI đi về state đích mới nhất**, không có một callback cũ tiếp tục ghi một state không còn hợp lệ.

Tương tự khi fetch:

1. User mở đơn A, request A bắt đầu.
2. User nhanh chóng mở đơn B, request B bắt đầu.
3. Request B trả trước, UI hiển thị B.
4. Request A trả muộn. Nếu ViewModel thiếu kiểm tra ID, UI bị đổi nhầm sang A và có thể animate rất mượt — nhưng sai nghiệp vụ.

Cách khắc phục là đối chiếu **orderId + requestId** ở ViewModel/reducer hoặc kiến trúc hủy và lọc kết quả tương đương. Trong Compose, một `LaunchedEffect(key)` có thể bị hủy khi key đổi hoặc composable rời composition; không có nghĩa một thao tác backend đã được gửi sẽ tự bị hủy. Trong SwiftUI, `Task` gắn với View cũng có vòng đời, không đủ để bảo đảm lưu một giao dịch qua process death.

### 10.1. Bấm gửi hai lần

Chặn ở nút `enabled = !isSubmitting` giúp UX nhưng **chưa đủ chống trùng**: hai event có thể đến trước khi ViewModel cập nhật/render lại state. Use case/repository phải có guard trạng thái và **operation ID/idempotency** cho thao tác ghi.

Một state machine đơn giản:

~~~mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> SavingLocal: Submit
    SavingLocal --> PendingSync: LocalCommitOK
    SavingLocal --> LocalError: LocalCommitFailed
    LocalError --> SavingLocal: RetrySave
    PendingSync --> Syncing: WorkerStarted
    Syncing --> PendingSync: OfflineOrTimeout
    Syncing --> Confirmed: ServerACK
    PendingSync --> SyncError: PermanentFailure
    SyncError --> PendingSync: RetryAllowed
    Confirmed --> [*]
~~~

Không cho `Submit` từ `SavingLocal` tạo một bản ghi nghiệp vụ mới. Nếu người dùng Retry khi server đã nhận request nhưng client timeout, cần gửi lại **cùng operation ID** hoặc đối chiếu server thay vì sinh ID mới.

## 11. Offline, lifecycle và task nền: animation không là transaction

Giả sử app lưu ảnh biên bản và hàng đợi đồng bộ:

| Domain state | UI phù hợp | Animation chỉ nên làm |
| --- | --- | --- |
| **SavingLocal** | “Đang lưu trên thiết bị” | Chỉ báo đang xử lý, không coi là đã ghi |
| **PendingSync** | “Đã lưu, chờ đồng bộ” | Hiển thị badge/nhãn ổn định |
| **Syncing** | “Đang thử đồng bộ” | Spinner nhẹ khi công việc thực sự chạy |
| **Confirmed** | “Đã gửi”, kèm mã server | Crossfade icon/nhãn sau ACK |
| **LocalError** | “Chưa lưu được”, có Retry | Thông báo lỗi, không giả thành Empty |
| **SyncError** | “Dữ liệu còn trên máy, chưa đồng bộ” nếu đúng | Hướng dẫn khôi phục |

**Lưu local, lên lịch worker và ACK server là ba mốc riêng**. WorkManager trên Android và BGTaskScheduler/background URLSession trên iOS hoạt động theo giới hạn hệ điều hành; scheduler nhận task không bảo đảm chạy ngay hoặc server đã nhận. Spinner không được điều khiển ngược state.

Nếu user rời app giữa animation, tác vụ đã commit vẫn thuộc trách nhiệm repository/outbox. Sau process death, UI dựng lại từ DB và ACK; **không cần tiếp tục animation đang chạy ở frame 60%**.

**Lưu ý file ảnh:** transaction database có thể đảm bảo metadata + outbox trong cùng DB, nhưng không tự bảo đảm việc ghi file ảnh và DB là một transaction nguyên tử. Phải dùng chiến lược staged write, xác minh file, commit metadata rồi cleanup file mồ côi khi lỗi hoặc restart.

### 11.1. Một lần submit cần một mã nhận diện ổn định

Trong bài thực hành minh họa, operation ID là `op-17`. Nếu mạng mất giữa upload, state phải về PendingSync/Retry. Khi backend trả ACK `BB-204` theo operation ID tương ứng, mới có căn cứ hiện Confirmed. Đổi từ PendingSync sang Confirmed **không dựa vào thời lượng 200 ms hay callback AnimationEnd**.

## 12. Performance và giới hạn tài nguyên

Một animation mượt có thể tiêu tốn layout, draw, CPU/GPU và pin. Màn hình ứng dụng giao hàng có thể còn dùng camera, vị trí, danh sách nhiều item hoặc tác vụ nền; hiệu ứng trang trí không được cản thao tác chính.

Các quyết định nên đo:

1. **Chỉ animate phạm vi thật sự đổi**, không bọc cả màn hình trong AnimatedContent khi một badge cập nhật.
2. **Giữ identity của item ổn định** (key theo ID dữ liệu) để tránh dựng lại và chuyển động sai khi sắp xếp danh sách.
3. **Không parse JSON, resize ảnh hay đọc DB trong composition/body**. Đưa việc nặng sang repository/coroutine/task thích hợp.
4. **Cân nhắc thuộc tính animate**: animate kích thước/layout lớn có thể làm hệ thống layout nhiều lần hơn một transform thị giác. Chọn theo tác động và UX, đo chứ không đoán.
5. **Dừng animation lặp không cần thiết** khi không hiển thị. Không để progress giả hoạt động vô hạn khi tác vụ đã thất bại.
6. **Test thiết bị phổ thông**, không chỉ emulator/flagship. Dữ liệu lớn, font lớn và pin thấp có thể bộc lộ jank.
7. **Tôn trọng hệ thống**: thay đổi frame rate, animation scale và thời gian chạy nền không được làm sai state cuối.

Ở 60 Hz, một frame có khoảng 16,7 ms là mốc tham khảo; các màn hình có tần số quét khác sẽ có ngân sách thời gian khác. Không coi **một con số cố định** hoặc demo trên thiết bị nhanh là chứng minh chất lượng.

### 12.1. Công cụ quan sát

- Android: profiling, frame timing, Compose tooling, Macrobenchmark/JankStats theo phiên bản dự án.
- iOS: Instruments, công cụ đo UI frame và UI testing trên thiết bị thật.
- Trải nghiệm: thử swipe, Back, scroll, offline, giảm chuyển động và công nghệ hỗ trợ.

Một transition cần cải tiến nếu người dùng bấm mà không nhận phản hồi, không thể chạm trong lúc animation, bị mất focus hoặc nhầm PendingSync thành Confirmed — dù frame rate cao.

## 13. Navigation transition và Back

Điều hướng là **event làm thay đổi destination/back stack**; animation là cách hiển thị sự thay đổi. Không xây navigation stack bằng cách nối thủ công các animation.

| Tình huống | Cần giải quyết bằng | Không nên làm |
| --- | --- | --- |
| Mở chi tiết từ danh sách | Navigation/route event | Navigate trong hàm render mỗi khi recomposition |
| Back khỏi màn hình | NavController/NavigationStack, hệ thống Back | Chờ animation xong mới quyết định có được Back |
| Deep link mở đơn khác | Kiểm tra route, quyền và dữ liệu | Hiện dữ liệu cũ rồi crossfade như thể đúng ID |
| Bản nháp chưa lưu | Xác nhận lưu/bỏ/ở lại hoặc tự lưu theo nghiệp vụ | Dùng transition đóng để xóa dữ liệu |
| App về nền giữa chuyển cảnh | Lưu/rebuild state đích | Trông chờ callback AnimationEnd được chạy chắc chắn |
| UI khôi phục sau process death | Saved state và repository | Khôi phục frame chuyển động như nguồn sự thật |

Predictive Back trên Android và back gesture trên iOS có ngữ nghĩa và API hệ điều hành riêng. Với Navigation Compose, SwiftUI NavigationStack hoặc plugin navigation đa nền tảng, cần xác minh **back stack, state và accessibility** bằng UI/device test chứ không chỉ xem animation preview.

## 14. Kiểm thử animation mà không phụ thuộc tốc độ thiết bị

### 14.1. Hai lớp kiểm thử

- **State/logic correctness:** sự kiện đưa đến state đích đúng; không mất dữ liệu, gửi trùng, nhầm ID, sai quyền khi animation bị tắt.
- **Motion quality/accessibility:** chuyển động đúng thành phần, không tạo jank khó chịu, respect Reduce Motion, focus và semantics.

Tránh viết test kiểu “sleep 500 ms rồi chụp màn hình”; thời gian CI, frame và backend không ổn định. Dùng **fake repository, test dispatcher, test clock/idling** và các điều kiện dựa vào UI state.

### 14.2. Compose UI test clock

~~~kotlin
// Phác thảo trong Compose UI test, cần ComposeTestRule và setup UI thực.
composeTestRule.mainClock.autoAdvance = false

// Thực hiện thao tác mở section qua UI hoặc state test.
composeTestRule.mainClock.advanceTimeBy(300L)
composeTestRule.waitForIdle()

// Assert nội dung, semantics và state cuối theo đặc tả.
// Sau test trả test clock về trạng thái mặc định.
composeTestRule.mainClock.autoAdvance = true
~~~

Đây là đoạn **minh họa cách điều khiển frame**, không phải bài test chạy độc lập. API test clock không tự kiểm soát network/SDK khác; cần fake data và đồng bộ đúng với nguồn bất đồng bộ. Không dùng 300 ms làm ngưỡng bắt buộc của mọi animation.

### 14.3. SwiftUI test

XCTest/UI testing có thể kiểm tra nút, nhãn, navigation, accessibility và state khi animation kết thúc. Nếu test snapshot cần ổn định, cấu hình môi trường test để tắt/kiểm soát animation bằng cơ chế dự án hỗ trợ. Chạy test Reduced Motion và Dynamic Type; với luồng nền và quyền camera cần cả thiết bị thật.

## 15. Ma trận kiểm thử chuyển trạng thái và animation

| ID | Điều kiện và thao tác | Kỳ vọng |
| --- | --- | --- |
| AN-01 | Lịch sử đóng, bấm mở | State expanded đúng, nội dung được công bố |
| AN-02 | Đang mở dở, bấm thu ngay | Target mới đúng, không kẹt 50% |
| AN-03 | Reduced Motion bật | Không có chuyển động mạnh, không mất thông tin |
| AN-04 | Loading → Content | Nội dung đúng, không chờ fade mới tương tác được |
| AN-05 | Content chỉ cập nhật một đơn | Không flash toàn màn hình/mất vị trí cuộn |
| AN-06 | Loading → Error | Thông báo và Retry đúng, không nhầm Empty |
| AN-07 | Offline có cache đúng quyền | Hiện cache và nhãn dữ liệu chưa cập nhật |
| AN-08 | Nhấn Gửi hai lần rất nhanh | Một bản ghi/operation ID duy nhất |
| AN-09 | Local commit OK, mạng mất | PendingSync, không báo đã gửi |
| AN-10 | Worker ACK từ server | Confirmed sau ACK, animation chỉ là phản hồi |
| AN-11 | Server đã nhận nhưng client timeout | Retry cùng operation ID, không trùng |
| AN-12 | Back khi animation đang chạy | State bền vững đúng, không mất công việc |
| AN-13 | OS kill sau local commit | App mở lại từ repository/outbox, không phụ thuộc frame cũ |
| AN-14 | Đổi đơn A → B, kết quả A đến trễ | Vẫn hiện B; không animate nhầm nội dung |
| AN-15 | Font lớn, TalkBack/VoiceOver | Focus và nội dung vẫn truy cập được |
| AN-16 | Danh sách lớn trên máy cấu hình thấp | Hiệu ứng không khóa thao tác, jank được đo |
| AN-17 | Camera permission bị từ chối | Lỗi/phương án thay thế rõ, không prompt vô hạn |
| AN-18 | App về nền trong lúc progress | Khi quay lại UI lấy state thật, không suy từ animation cũ |

Các test nghiệp vụ nên assert **dữ liệu/state** hơn là số frame; các test animation kiểm tra thêm hình ảnh, timing và accessibility. Dùng ngưỡng hiệu năng có căn cứ theo thiết bị/nghiệp vụ mục tiêu.

## 16. Thực hành: animation trong luồng biên bản giao hàng

### 16.1. Dữ kiện giả định

Nhóm xây app **Delivery** bằng **Jetpack Compose trên Android**, sau đó triển khai màn hình tương đương bằng **SwiftUI trên iOS**. Nhân viên mở đơn `42`, mở khu vực lịch sử, chọn ảnh, ghi chú và bấm Gửi. Khi offline, biên bản được lưu local vào outbox với operation ID `op-17`; backend hỗ trợ idempotency, trả biên nhận `BB-204` khi xử lý. Ứng dụng có thể bị OS kill sau khi ghi local.

Các tiêu chí sản phẩm:

- Lịch sử mở/thu có animation nhưng vẫn dùng được khi Reduced Motion bật.
- Danh sách phân biệt Loading, Empty, Content và Error; refresh không làm flash toàn màn hình.
- Cache offline được phân biệt với kết quả server mới.
- Sau local commit hiện “Đã lưu, chờ đồng bộ”; chỉ sau ACK `BB-204` mới hiện “Đã gửi”.
- Double tap, đổi đơn, Back hoặc process death không tạo hai yêu cầu nghiệp vụ.
- Android và iOS có cùng **ý nghĩa trạng thái**, không cần cùng từng khung hình chuyển động.

### 16.2. Yêu cầu

1. Thiết kế state machine và phân loại **domain, UI, animation, effect** cho màn hình.
2. Viết Compose `AnimatedVisibility` cho lịch sử và `AnimatedContent` hoặc `Crossfade` cho pha dữ liệu; giải thích cách tránh flash khi refresh một item.
3. Viết SwiftUI tương đương với `@State`, `withAnimation` và `accessibilityReduceMotion`.
4. Chỉ ra nơi **chặn Submit trùng thực sự**; giải thích vì sao `Button(enabled = false)` chưa đủ trong mọi race.
5. Đề xuất luồng local commit → outbox `op-17` → worker → server ACK `BB-204`, xác định **animation ở bước nào** và không bao giờ dùng callback animation để đánh dấu Confirmed.
6. Lập ít nhất 10 test từ ma trận: đảo target, reduced motion, offline, process death, request đến trễ, focus và thiết bị chậm.
7. Đánh giá phần nào nên chia sẻ giữa Android/iOS khi chọn Flutter, React Native hoặc Kotlin Multiplatform.

### 16.3. Hướng tự đối chiếu

| Điểm kiểm tra | Một hướng giải đạt |
| --- | --- |
| Lịch sử | State Boolean là target; motion chỉ hiển thị |
| Pha danh sách | Kiểu loại trừ mâu thuẫn; giữ Content khi đang refresh |
| Reduced Motion | Bỏ/giảm chuyển động mà không mất nội dung |
| Double tap | Guard use case, transaction/outbox và operation ID |
| Offline | PendingSync là sự thật sau local commit |
| ACK | Chỉ server/repository xác nhận, không dựa vào spinner |
| Request đến muộn | So sánh ID/request trước khi cập nhật UI |
| Process death | Đọc DB, không khôi phục tiến độ animation |
| Chia sẻ logic | State/event và design tokens; adapter animation/lifecycle theo OS |

Người học đạt yêu cầu khi **tắt toàn bộ animation mà luồng vẫn đúng**, không báo “Đã gửi” trước ACK, không mất dữ liệu offline và không phát sinh giao dịch trùng.

## 17. Sai lầm thường gặp và checklist phát hành

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Timer/animation kết thúc thì báo success | Sai trạng thái gửi | Dùng ACK/repository |
| Animate mỗi lần recomposition | Flash, jank, khó đọc | Animate target state có ý nghĩa |
| Animate cả màn hình khi một item đổi | Mất scroll/focus | Giới hạn vùng đổi |
| Submit trong render/body hoặc onAppear vô điều kiện | Side effect lặp | Dùng event và ViewModel/use case |
| Tin disable nút đã chống trùng | Race trước render | Guard/idempotency ở tầng nghiệp vụ |
| Giữ bản nháp quan trọng trong remember/animation | Mất sau process death | Persist vào DB/file |
| Không hỗ trợ Reduced Motion | Khó tiếp cận | Theo hệ thống, giảm/loại motion |
| Dựa vào AnimationEnd để navigate/commit | Kẹt khi hủy animation | Điều hướng theo state/event |
| Đánh giá bằng simulator nhanh | Không thấy jank trên máy yếu | Profile trên thiết bị mục tiêu |
| Không kiểm tra focus/semantics | Screen reader mất ngữ cảnh | Test accessibility và focus |

**Checklist nghiệm thu:**

- [ ] Mỗi animation có **nguồn, đích, mục đích và hành vi khi hủy/giảm chuyển động**.
- [ ] State nghiệp vụ, state UI, animation và one-shot effect không lẫn trách nhiệm.
- [ ] Loading/Empty/Content/Error cùng offline/pending/confirmed có ngữ nghĩa rõ.
- [ ] Không có thao tác ghi, cấp quyền hoặc quyết định ACK do animation tự kích hoạt.
- [ ] Nhấn lặp, đảo target, request đến muộn và Back giữa chuyển động đều được kiểm thử.
- [ ] Nội dung vẫn dùng được khi animation tắt, với TalkBack/VoiceOver và font lớn.
- [ ] List item có identity ổn định; chỉ vùng có ý nghĩa được animate.
- [ ] Outbox/process death phục hồi từ dữ liệu bền vững; retry giữ operation ID.
- [ ] Test sử dụng clock/idling/fake, không phụ thuộc delay tùy tiện.
- [ ] Đo jank và hành vi trên thiết bị Android/iOS mục tiêu, không chỉ preview.
- [ ] Framework đa nền tảng có adapter native đúng cho gesture, lifecycle và reduced motion.

**Kết luận:** Animation trong giao diện khai báo nên là **hệ quả có kiểm soát của state đúng**. Compose/SwiftUI có thể làm trải nghiệm mượt hơn, nhưng sự đáng tin cậy của ứng dụng di động dựa trên **state machine, quyền truy cập, repository, retry idempotent, accessibility và kiểm thử lifecycle**. Khi animation không chạy, bị ngắt hoặc bị giảm, người dùng vẫn phải thấy chính xác điều gì đã xảy ra và họ có thể làm gì tiếp theo.

