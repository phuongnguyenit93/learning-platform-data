# Giảm chuyển động theo tùy chọn tiếp cận của người dùng

## 1. Vì sao giảm chuyển động là yêu cầu chức năng?

Trong ứng dụng di động, animation thường giúp giải thích một thay đổi: mở thẻ chi tiết, điều hướng giữa hai màn hình, cập nhật trạng thái giao hàng hoặc thông báo kết quả tải dữ liệu. Nhưng **chuyển động quá mạnh, quá nhanh hoặc lặp liên tục** có thể khiến một số người dùng chóng mặt, buồn nôn, mất tập trung hoặc khó theo dõi thông tin. Người dùng cũng có thể tắt animation để tiết kiệm tài nguyên, giảm xao nhãng hoặc vì lý do riêng.

**Giảm chuyển động** (*Reduce Motion*) là khả năng điều chỉnh cách ứng dụng trình bày thay đổi trạng thái **theo sở thích tiếp cận của người dùng** mà **không thay đổi ý nghĩa nghiệp vụ**. Điều đó khác với “xóa tất cả feedback”: nếu nhân viên vừa lưu một biên bản offline, ứng dụng vẫn cần báo **“Đã lưu trên thiết bị, chờ đồng bộ”**, kể cả khi không còn spinner, hiệu ứng trượt hay animation xác nhận.

Ví dụ ứng dụng giao nhận **Delivery**:

- Người dùng mở danh sách đơn: màn hình bình thường có thể hiện chi tiết bằng một transition ngắn; chế độ giảm chuyển động có thể hiện tức thì hoặc crossfade nhẹ.
- Người dùng mở hộp thoại lỗi quyền camera: phải thấy hướng dẫn và nút khôi phục, không được chỉ trông chờ một hiệu ứng rung màu đỏ.
- Người dùng nhấn **Gửi biên bản** khi offline: animation chỉ cho biết UI đang phản hồi; **không** được kết luận server đã nhận chỉ vì progress bar chạy xong.
- Người dùng chuyển app sang nền rồi mở lại: trạng thái phải lấy từ repository/outbox, không dựa vào frame animation vừa bị gián đoạn.
- Người dùng bật Reduce Motion trong Settings khi app đang mở: hiệu ứng tiếp theo phải tuân theo tùy chọn mới mà không cần đăng xuất hoặc mất dữ liệu.

Bài học thuộc chương **Thích ứng và tiếp cận**, module **MOBILE_APPLICATION_DEVELOPMENT** — phạm vi thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS bằng SDK gốc, xử lý vòng đời, quyền truy cập, offline storage, background work và cân nhắc giải pháp đa nền tảng. Ví dụ dùng **Jetpack Compose, Android Views, SwiftUI và UIKit**, kèm ma trận kiểm thử trên thiết bị.

### Kết quả học tập

Sau bài, người học có thể:

1. Giải thích sự khác nhau giữa **state nghiệp vụ, animation và tín hiệu hỗ trợ tiếp cận**.
2. Thiết kế chính sách chuyển động theo **tùy chọn hệ thống + tùy chọn trong ứng dụng**, không làm trái ý định giảm chuyển động của người dùng.
3. Áp dụng giao diện ít chuyển động trên Android/Compose và iOS/SwiftUI, cùng chiến lược thay thế cho UI legacy.
4. Xử lý gesture, navigation, media, feedback trạng thái, dynamic settings và lifecycle mà không mất thông tin.
5. Đo và kiểm thử khả năng tiếp cận, tính đúng đắn nghiệp vụ, hiệu năng và hành vi khi animation bị tắt.

## 2. Giảm chuyển động không đồng nghĩa giảm thông tin

Cần tách **ba lớp**:

| Lớp | Ví dụ | Khi giảm chuyển động |
| --- | --- | --- |
| **Domain state** | Đơn `73` chưa gửi, đã lưu cục bộ, server ACK `BB-73` | **Không đổi** vì motion preference |
| **UI state** | Đang tải, danh sách trống, form lỗi, dialog mở | **Không đổi về ý nghĩa**; vẫn có đầy đủ tương tác |
| **Motion state** | Offset khi slide, góc xoay icon, mức scale, duration, animation frame | Được thay bằng chuyển tức thì hoặc hiệu ứng nhẹ phù hợp |

Hãy phân biệt hai câu:

- “Chế độ ít chuyển động: hộp thoại xuất hiện tức thì thay vì trượt từ dưới lên.” — **đúng**, chỉ đổi cách trình bày.
- “Chế độ ít chuyển động: không hiện hộp thoại hoặc không báo đang đồng bộ.” — **sai**, đã xóa thông tin quan trọng.

Một **state transition** có thể xảy ra trong không thời gian hoặc chỉ một frame UI; người dùng vẫn phải nhìn thấy **state đích**. Không được để UI kẹt tại trạng thái trung gian vì animation không được thực thi hoặc callback kết thúc không được gọi.

**Nguyên tắc cơ bản:** *người dùng có thể hoàn thành cùng một tác vụ khi tất cả animation không thiết yếu đều bị tắt*.

## 3. Nhận biết loại chuyển động cần giảm hoặc loại bỏ

Không phải mọi chuyển động có mức ảnh hưởng như nhau. Cần phân tích **mức dịch chuyển, tốc độ, tần suất, mức chiếm màn hình, chiều sâu giả lập và khả năng kiểm soát**.

| Loại chuyển động | Ví dụ | Phương án khi giảm chuyển động |
| --- | --- | --- |
| **Di chuyển lớn** | Panel bay từ mép màn hình, chuyển trang trượt toàn màn | Đổi nội dung trực tiếp hoặc crossfade nhẹ |
| **Phóng/thu lớn** | Zoom một card thành toàn màn hình | Giữ bố cục ổn định; chuyển màn trực tiếp |
| **Parallax, perspective/3D** | Nền và nội dung chạy lệch lớp khi cuộn | Loại bỏ offset theo chiều sâu |
| **Bounce/spring mạnh** | Item nảy qua lại khi chạm | Giữ phản hồi chạm, bỏ overshoot/bounce |
| **Chuyển động lặp** | Badge rung, icon nhảy, skeleton chạy vô hạn | Static label hoặc chỉ báo ít chuyển động có điểm dừng |
| **Tự phát/auto-play** | GIF, sticker động, background video | Ảnh tĩnh/thumbnail; nút Play/Pause theo chính sách |
| **Nhấp nháy/chớp** | Màn hình sáng tối liên tục để báo lỗi | Nhãn + biểu tượng/trạng thái rõ, không chớp |
| **Chuyển động tương tác** | Kéo danh sách, vuốt để quay lại | Giữ quyền điều khiển cơ bản; tránh hiệu ứng kéo quán tính hoặc zoom quá mức nếu có thể |
| **Feedback nhỏ có chủ ý** | Đổi màu nhẹ, tick hiện ra | Có thể giữ feedback không gây khó chịu; thông tin vẫn có nhãn |

Những lựa chọn như **crossfade** không phải luôn an toàn tuyệt đối: nếu nhấp nháy mạnh, diện tích lớn hoặc lặp liên tục, ngay cả fade cũng có thể gây khó chịu. Một chế độ **không chuyển động** luôn là fallback dễ dự đoán nhất cho hiệu ứng không bắt buộc.

### 3.1. Chuyển động nào thực sự cần thiết?

Một cử chỉ kéo bản đồ hoặc di chuyển nội dung do **người dùng trực tiếp điều khiển** có thể mang giá trị thao tác. Nhưng hiệu ứng zoom/bounce tự động đi kèm không nhất thiết phải giữ. Đừng xóa khả năng scroll, kéo panel hay vuốt Back chỉ vì bật Reduce Motion. Hãy **giữ điều khiển và thông tin**, giảm thành phần trình diễn không cần thiết.

## 4. Thiết kế chính sách motion: Theo thiết bị, Ít, Không

Một ứng dụng có thể cung cấp lựa chọn trong phần Tiếp cận của nó. Ví dụ:

- **Theo thiết bị:** tôn trọng ưu tiên hệ điều hành và hành vi mặc định của framework.
- **Ít chuyển động:** loại bỏ chuyển động lớn, bounce/parallax, giảm các transition; có thể giữ fade nhẹ nếu được kiểm chứng.
- **Không chuyển động:** chuyển ngay đến state đích, không chạy animation không thiết yếu.

**Thứ tự ưu tiên:** yêu cầu giảm/loại animation từ hệ thống phải được tôn trọng ngay cả khi người dùng từng chọn một chế độ sinh động hơn trong ứng dụng. Một setting của ứng dụng **không nên được dùng để ép bật lại** các chuyển động mà hệ điều hành đang yêu cầu tắt. Khi cả hệ thống và ứng dụng đều có tùy chọn, áp dụng phương án **ít chuyển động hơn**.

~~~mermaid
flowchart TD
    SYS["Tín hiệu motion từ hệ điều hành"] --> POLICY["Motion policy adapter"]
    USER["Tùy chọn trong ứng dụng"] --> POLICY
    POLICY --> MODE{"Chế độ hiệu lực"}
    MODE -->|Standard| FULL["Transition ngắn có chủ ý"]
    MODE -->|Reduced| RED["Không slide/zoom; fade nhẹ nếu phù hợp"]
    MODE -->|None| OFF["Hiện state đích tức thì"]
    DOMAIN["Repository / domain state"] --> UI["UI state / accessibility semantics"]
    FULL --> UI
    RED --> UI
    OFF --> UI
~~~

### 4.1. Bảng chính sách minh họa

| Tín hiệu hệ thống | Người dùng chọn trong app | Chính sách hiệu lực |
| --- | --- | --- |
| Không yêu cầu giảm | Theo thiết bị | **Standard** có kiểm soát |
| Không yêu cầu giảm | Ít | **Reduced** |
| Không yêu cầu giảm | Không | **None** |
| Yêu cầu giảm | Theo thiết bị | **Reduced** hoặc **None**, theo tín hiệu khả dụng |
| Yêu cầu giảm | Ít | **Reduced** |
| Yêu cầu giảm | Không | **None** |
| Hệ thống vô hiệu hóa animation | Bất kỳ lựa chọn nào | **None** đối với hiệu ứng không thiết yếu |

Không đánh đồng **“không muốn hiệu ứng di chuyển”** với **“không muốn mọi animation của video hoặc ảnh”**; media có thể có các tùy chọn autoplay/phát ảnh động độc lập. Cần áp dụng đúng tín hiệu nền tảng và cung cấp lựa chọn rõ cho nội dung động.

### 4.2. Motion tokens

Thay vì đặt duration ở hàng trăm widget, có thể xây bộ **motion tokens**:

| Token | Standard | Reduced | None |
| --- | --- | --- | --- |
| `screenTransition` | Dịch chuyển nhẹ + opacity | Fade ngắn hoặc đổi trực tiếp | Đổi trực tiếp |
| `expandSection` | Expand/Collapse nhẹ | Không dịch chuyển, có thể fade | Hiện/ẩn ngay |
| `statusFeedback` | Thay icon/nhãn có transition ngắn | Thay nội dung ngay hoặc fade nhẹ | Thay ngay |
| `loadingPlaceholder` | Chỉ báo đang tải có giới hạn | Placeholder tĩnh kèm text | Placeholder tĩnh kèm text |
| `attentionCue` | Một feedback đơn, không chớp | Text/icon nổi bật không chuyển động | Text/icon không chuyển động |
| `decorativeLoop` | Chỉ nếu thực sự cần | Không autoplay/đặt tĩnh | Đặt tĩnh |

Các mốc 80–200 ms trong ví dụ mã bên dưới chỉ là **giả định giảng dạy**, không phải chuẩn toàn cục. Những giá trị này phải được kiểm tra theo UX, accessibility, phần cứng và cấu hình của sản phẩm.

## 5. Nguồn tín hiệu của iOS và Android không đối xứng

### 5.1. iOS: Reduce Motion là một preference rõ ràng

Trên iOS, SwiftUI cung cấp `@Environment(\.accessibilityReduceMotion)` để đọc preference và tự cập nhật khi môi trường thay đổi. UIKit có `UIAccessibility.isReduceMotionEnabled` cùng notification khi setting đổi. Đây là những API **trực tiếp có ngữ nghĩa Reduce Motion**.

Các tín hiệu khác không hoàn toàn đồng nghĩa, chẳng hạn lựa chọn ưu tiên crossfade, phát animated images hay giảm hiệu ứng chớp. Đừng gộp mọi preference accessibility thành một Boolean duy nhất, vì mỗi lựa chọn có phạm vi và mục đích riêng.

### 5.2. Android: chú ý animation scale và các biến thể thiết bị

Trên Android, nhiều animation tuân theo **system animation duration scale**. Người dùng hoặc thiết bị có thể vô hiệu hóa animation qua Settings/Developer options, tùy phiên bản và bản dựng thiết bị. `ValueAnimator.areAnimatorsEnabled()` (API 26+) phản ánh tình trạng **animators đang được bật toàn hệ thống**, nhưng **không phải một API công khai có ngữ nghĩa giống hệt iOS Reduce Motion trên mọi thiết bị Android**.

Do đó:

- Tôn trọng scale do hệ điều hành cung cấp, không tự tạo loop/timer bỏ qua scale.
- Với animation tự viết hoặc thư viện bên thứ ba, kiểm tra chúng có chịu ảnh hưởng scale hay không.
- Nếu cần chế độ **Ít chuyển động** thống nhất trong sản phẩm, tạo app-level preference và adapter Android riêng; không giả định có một `isReduceMotionEnabled` phổ quát giống iOS.
- Không suy ra **TalkBack enabled** đồng nghĩa người dùng muốn tắt animation. Screen reader và motion preference là hai nhu cầu khác nhau.
- Không yêu cầu quyền quản trị hoặc ghi vào Settings.Global để ép thiết lập người dùng. Ứng dụng chỉ cần **đọc/tuân thủ** và có thể cung cấp tùy chọn cục bộ.

**Lưu ý tính thay đổi:** đường đi tới các mục accessibility/animation trong Settings khác nhau theo phiên bản, OEM và thiết bị. Bài học không giả định một đường dẫn menu Android cố định cho mọi điện thoại.

## 6. Mô hình policy thuần có thể unit test

Để thử logic mà không cần emulator, tách **tín hiệu hệ điều hành** khỏi **quyết định UI**. Trong đoạn Kotlin dưới, `systemAnimatorsEnabled` biểu diễn tình trạng khả dụng của animation; `systemRequestsLessMotion` là tín hiệu do **adapter của sản phẩm** cung cấp nếu nền tảng/cấu hình thiết bị hỗ trợ, **không phải một Android API có sẵn cùng tên**.

~~~kotlin
enum class UserMotionChoice {
    FOLLOW_SYSTEM, LESS, NONE
}

enum class EffectiveMotion {
    STANDARD, REDUCED, NONE
}

data class MotionInputs(
    val systemAnimatorsEnabled: Boolean,
    val systemRequestsLessMotion: Boolean,
    val userChoice: UserMotionChoice
)

fun chooseMotion(inputs: MotionInputs): EffectiveMotion {
    if (!inputs.systemAnimatorsEnabled) {
        return EffectiveMotion.NONE
    }
    if (inputs.userChoice == UserMotionChoice.NONE) {
        return EffectiveMotion.NONE
    }
    if (inputs.systemRequestsLessMotion ||
        inputs.userChoice == UserMotionChoice.LESS
    ) {
        return EffectiveMotion.REDUCED
    }
    return EffectiveMotion.STANDARD
}
~~~

Ví dụ:

- `MotionInputs(false, false, FOLLOW_SYSTEM)` → `NONE`.
- `MotionInputs(true, true, FOLLOW_SYSTEM)` → `REDUCED`.
- `MotionInputs(true, false, LESS)` → `REDUCED`.
- `MotionInputs(true, false, FOLLOW_SYSTEM)` → `STANDARD`.

**Kiểm tra riêng từng nguồn:** adapter có thể theo dõi tùy chọn app trong DataStore và giá trị hệ thống khi Activity foreground. Điều quan trọng là một object `MotionInputs` được phát thành state quan sát được, không chỉ đọc một lần rồi giữ mãi tới khi app được khởi động lại.

Policy trên không phải sự thay thế cho **API system scale**. Khi animator duration scale do hệ thống tăng, các animation tuân theo framework có thể dài hơn; code app nên tránh tự ép duration ở mức không thể thay đổi. Với animation bên thứ ba không tuân scale, cần fallback của riêng nó.

## 7. Android: đọc trạng thái animator đúng phạm vi

### 7.1. ValueAnimator.areAnimatorsEnabled

~~~kotlin
import android.animation.ValueAnimator
import android.os.Build

fun areSystemAnimatorsEnabled(): Boolean {
    // API < 26 không có areAnimatorsEnabled().
    // True ở nhánh cũ chỉ là fallback, KHÔNG khẳng định setting thực.
    return if (Build.VERSION.SDK_INT >= Build.VERSION_CODES.O) {
        ValueAnimator.areAnimatorsEnabled()
    } else {
        true
    }
}
~~~

Hàm này có thể trả `false` khi animation hệ thống bị vô hiệu hóa, ví dụ animator duration scale bằng 0 hoặc một số điều kiện tiết kiệm năng lượng. **Không** diễn giải `true` là “người dùng muốn chuyển động mạnh” hoặc “không có nhu cầu tiếp cận”: chỉ biết animators được bật theo API đó.

Ứng dụng hỗ trợ phiên bản Android cũ có thể phải dùng một lớp abstraction đọc tín hiệu phù hợp và fallback bảo thủ, nhưng không yêu cầu thay đổi thiết lập hệ thống. Việc đọc `Settings.Global.ANIMATOR_DURATION_SCALE` trực tiếp, nếu dùng, phải xét API/thiết bị và quản lý thay đổi; không lấy nó làm biểu diễn duy nhất của mọi sở thích tiếp cận.

### 7.2. Khi preference thay đổi lúc app đang mở

Một thiết kế điển hình:

1. Repository lưu app choice `FOLLOW_SYSTEM / LESS / NONE`.
2. Android-specific adapter lấy system signal lúc màn hình được hiển thị/Activity resume và khi nhận được thay đổi phù hợp.
3. Adapter tính `EffectiveMotion` và phát qua `StateFlow`; ViewModel/Compose chỉ quan sát state hiệu lực.
4. Khi mode từ Standard chuyển sang None giữa một animation, UI đưa **thuộc tính về đích cuối**, dừng các loop tùy chỉnh và giữ nội dung/focus.
5. Khi quay lại Standard, chỉ các **event/target mới** mới được animate; không phát lại những hiệu ứng cũ.

Không bắt `onResume` tự phát lại animation thành công hoặc request đồng bộ. Callback lifecycle có thể được gọi nhiều lần, chỉ nên cập nhật **policy và dữ liệu đọc**, còn hành động ghi nghiệp vụ có cơ chế riêng.

### 7.3. Compose MotionDurationScale

Compose có khái niệm `MotionDurationScale` trong animation context: hệ số `0f` làm chuyển động được hệ thống hỗ trợ tiến tới trạng thái kết thúc tại frame tiếp theo, hệ số lớn hơn làm duration kéo dài. Đây là một cơ chế tính **tốc độ/thời lượng animation**, không nhất thiết tự quyết định thiết kế **bớt parallax/zoom**. App vẫn cần policy để chọn **kiểu hiệu ứng**, không chỉ giảm duration.

Các phiên bản thư viện có thể cung cấp các API composition/test liên quan khác nhau. Trước khi dùng một CompositionLocal hoặc adapter không phổ quát, phải xác minh dependency cụ thể của dự án; **không sao chép một API chỉ có trong Wear Compose thành API mặc định của Compose trên mọi điện thoại**.

## 8. Jetpack Compose: chọn transition theo EffectiveMotion

Ví dụ một section “Lịch sử đơn” có thể mở bằng expand/fade ở chế độ bình thường, fade nhẹ khi giảm và hiện ngay khi tắt animation. Mọi phương án đều dùng **cùng `expanded`**.

~~~kotlin
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.EnterTransition
import androidx.compose.animation.ExitTransition
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.Column
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun OrderHistoryPanel(
    expanded: Boolean,
    onToggle: () -> Unit,
    motion: EffectiveMotion
) {
    val enter = when (motion) {
        EffectiveMotion.STANDARD ->
            fadeIn(tween(160)) + expandVertically(tween(160))
        EffectiveMotion.REDUCED -> fadeIn(tween(90))
        EffectiveMotion.NONE -> EnterTransition.None
    }
    val exit = when (motion) {
        EffectiveMotion.STANDARD ->
            fadeOut(tween(120)) + shrinkVertically(tween(120))
        EffectiveMotion.REDUCED -> fadeOut(tween(70))
        EffectiveMotion.NONE -> ExitTransition.None
    }

    Column {
        Button(onClick = onToggle) {
            Text(if (expanded) "Thu gọn lịch sử" else "Xem lịch sử")
        }
        AnimatedVisibility(
            visible = expanded,
            enter = enter,
            exit = exit
        ) {
            Text("Đơn đang được xử lý.")
        }
    }
}
~~~

Ở đây `expanded` được **truyền từ state owner** của màn hình. Không có lệnh ghi DB nào trong body composable. Nếu preference thay đổi khi animation đang chạy, cần kiểm thử thực tế xem transition cũ có hội tụ về target hay không; khi cần đảm bảo không còn frame chuyển động, dùng cách quản lý animation cấp thấp phù hợp để dừng/snap vào đích.

### 8.1. Với animate*AsState: dùng snap khi không chuyển động

~~~kotlin
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.tween
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue

@Composable
fun historyChevronAngle(
    expanded: Boolean,
    motion: EffectiveMotion
): Float {
    val angle by animateFloatAsState(
        targetValue = if (expanded) 180f else 0f,
        animationSpec = when (motion) {
            EffectiveMotion.STANDARD -> tween(durationMillis = 180)
            EffectiveMotion.REDUCED -> tween(durationMillis = 70)
            EffectiveMotion.NONE -> snap()
        },
        label = "history-chevron"
    )
    return angle
}
~~~

Giá trị này có thể dùng với `Modifier.rotate(angle)` khi dựng icon. **Không dùng góc icon để suy luận section đang mở**: source of truth vẫn là `expanded`. Tối ưu hơn khi giảm chuyển động có thể là dùng một icon tĩnh có trạng thái accessible, không cần quay dù trong 70 ms. Code minh họa các mức chính sách để người học thấy khác biệt.

### 8.2. Không làm mất khả năng tương tác khi animation tắt

Không được có đoạn logic:

~~~kotlin
// SAI VỀ NGUYÊN TẮC: tác vụ nghiệp vụ phụ thuộc animation kết thúc.
// onAnimationFinished = { repository.markProofConfirmed() }
~~~

Nếu animation bị tắt/hủy, callback có thể không chạy theo giả định; nếu nó chạy, vẫn không có bằng chứng server đã xác nhận. Việc chuyển PendingSync → Confirmed cần được xử lý bởi repository khi nhận ACK đáng tin.

### 8.3. Compose phase và recomposition

Đừng animate lại toàn bộ cây UI vì `StateFlow` phát một bản ghi đơn hàng mới. Khi `AnimatedContent` target là toàn object `Content(orders)`, một thay đổi nhỏ có thể crossfade cả màn hình. Tách **pha** Loading/Empty/Content/Error khỏi dữ liệu trong pha; chỉ animate phần thực sự cần thay đổi. Với chế độ None, thay nội dung trực tiếp nhưng không bỏ qua loading/error hoặc Retry button.

## 9. Android Views: dừng animation và đặt thuộc tính cuối

App còn dùng UIKit/Android Views hoặc các SDK hiển thị View riêng phải có đường fallback, không chỉ giảm animation trong Compose. Với Android View, animation có thể được điều khiển bằng `ViewPropertyAnimator`, `ObjectAnimator` hay thư viện bên ngoài. Khi chuyển sang mode None **ngay giữa một animation**, cần dừng animation và gán giá trị đích; chỉ `cancel()` có thể để view dừng ở một thuộc tính trung gian.

~~~kotlin
import android.view.View

fun showStatusCard(
    card: View,
    motion: EffectiveMotion
) {
    card.animate().cancel()

    if (motion == EffectiveMotion.NONE) {
        card.alpha = 1f
        card.translationY = 0f
        card.visibility = View.VISIBLE
        return
    }

    card.visibility = View.VISIBLE
    card.alpha = 0f
    card.translationY =
        if (motion == EffectiveMotion.STANDARD) 24f else 0f

    card.animate()
        .alpha(1f)
        .translationY(0f)
        .setDuration(
            if (motion == EffectiveMotion.REDUCED) 80L else 180L
        )
        .start()
}
~~~

Mẫu này minh họa đổi thuộc tính, **không phải** code hoàn chỉnh cho mọi cuộc gọi liên tiếp: khi `showStatusCard` bị gọi lại nhiều lần, reset alpha về 0 có thể tạo nhấp nháy; production cần chỉ gọi khi **state thực sự chuyển**, tránh reset trong mỗi lần bind/re-render và phải cân nhắc giảm chuyển động đang được bật khi animation giữa chừng.

`24f` trong `translationY` là **pixel**, không phải dp; ở dự án thật hãy chuyển từ dp sang px theo density và chỉ dùng khi cần. Cần xử lý accessibility focus nếu view trước đó đang ẩn/được hiện.

### 9.1. Mixed View/Compose

Một `ComposeView` có thể nằm trong Fragment XML cũ. Nếu Android View host đang chạy transition slide mà Compose content đã bỏ animation, màn hình vẫn có thể bị trượt toàn bộ. Hãy kiểm tra **từng lớp trong cây UI**:

1. Animation của Activity/Fragment/Navigation ở ngoài.
2. Transition của ViewGroup/ViewPropertyAnimator.
3. Animation bên trong Compose.
4. Media/SDK bên thứ ba.
5. Các callback animation lồng nhau.

**Chỉ giảm animation ở child không đủ** nếu parent vẫn di chuyển cả màn hình.

## 10. SwiftUI: đọc Reduce Motion trực tiếp từ Environment

SwiftUI cung cấp `@Environment(\.accessibilityReduceMotion)`. Ví dụ màn hình lịch sử đơn có thể nhận thêm app choice mà **không ép animation trở lại Standard** khi OS đang bật Reduce Motion.

~~~swift
import SwiftUI

enum MotionChoice {
    case followSystem
    case less
    case none
}

enum MotionMode {
    case standard
    case reduced
    case none
}

func resolveMotionMode(
    reduceMotionFromSystem: Bool,
    choice: MotionChoice
) -> MotionMode {
    if choice == .none { return .none }
    if reduceMotionFromSystem || choice == .less {
        return .reduced
    }
    return .standard
}

struct OrderHistoryView: View {
    @Environment(\.accessibilityReduceMotion)
    private var systemReduceMotion

    let choice: MotionChoice
    @State private var expanded = false

    private var mode: MotionMode {
        resolveMotionMode(
            reduceMotionFromSystem: systemReduceMotion,
            choice: choice
        )
    }

    var body: some View {
        VStack(alignment: .leading, spacing: 12) {
            Button(
                expanded ? "Thu gọn lịch sử" : "Xem lịch sử"
            ) {
                toggle()
            }

            if expanded {
                Text("Đơn đang được xử lý.")
                    .transition(
                        mode == .standard
                        ? .opacity.combined(with: .move(edge: .top))
                        : .opacity
                    )
            }
        }
    }

    private func toggle() {
        switch mode {
        case .standard:
            withAnimation(.easeInOut(duration: 0.20)) {
                expanded.toggle()
            }
        case .reduced:
            withAnimation(.easeOut(duration: 0.08)) {
                expanded.toggle()
            }
        case .none:
            expanded.toggle()
        }
    }
}
~~~

**Giải thích:**

- Environment của SwiftUI cập nhật khi người dùng đổi cài đặt hệ thống. UI tái tính mode hiệu lực theo nguồn state.
- Khi ở mode `.none`, không bọc thao tác toggle trong `withAnimation`, tránh chuyển động do transaction này chủ động tạo.
- Với mode `.reduced`, code giữ fade ngắn để minh họa. Một thiết kế khác có thể chọn **không animation** để tối đa hóa sự thoải mái; điều này phải được thử với người dùng và theo chính sách sản phẩm.
- `@State expanded` giữ ý định mở/đóng, **không** giữ tiến độ animation; dữ liệu đơn hàng cần đến từ repository.
- Nếu view có animation gắn ở **ancestor** hoặc thông qua modifier `.animation(_:value:)` khác, một toggle không gọi `withAnimation` có thể vẫn thấy hiệu ứng từ lớp đó. Cần kiểm thử toàn cây view, không chỉ method `toggle()`.

### 10.1. SwiftUI có các tín hiệu media riêng

Ngoài Reduce Motion, một số phiên bản SDK có environment preference như **phát ảnh động** hoặc **giảm chớp sáng**. Không gộp chúng vô điều kiện thành một setting duy nhất: người dùng có thể muốn giữ nội dung video do họ chủ động phát nhưng giảm chuyển động giao diện. Với animated image/GIF và media, cần chính sách autoplay, nút Play/Pause và hình thay thế có nghĩa.

## 11. UIKit: phản ứng với thay đổi cài đặt trong lúc đang sử dụng

UIKit cung cấp `UIAccessibility.isReduceMotionEnabled`. Nếu một UIViewController đang mở khi người dùng bật/tắt Reduce Motion, controller có thể quan sát `UIAccessibility.reduceMotionStatusDidChangeNotification` để cập nhật trạng thái và chọn animation cho **lần tương tác sau**.

Ví dụ một hàm cập nhật nhãn bằng crossfade hoặc trực tiếp:

~~~swift
import UIKit

@MainActor
func renderSyncLabel(
    _ label: UILabel,
    text: String,
    disableMotion: Bool
) {
    let changes = {
        label.text = text
        label.accessibilityLabel = text
    }

    if disableMotion || UIAccessibility.isReduceMotionEnabled {
        UIView.performWithoutAnimation(changes)
    } else {
        UIView.transition(
            with: label,
            duration: 0.16,
            options: .transitionCrossDissolve,
            animations: changes
        )
    }
}
~~~

`disableMotion` là quyết định từ app policy (ví dụ user chọn None), không phải một biến toàn cục tùy tiện. Đoạn mã dùng `UIAccessibility.isReduceMotionEnabled` để giảm animation khi system yêu cầu. Nếu muốn chế độ **Reduced** có fade ngắn khác Standard, mở rộng tham số thành `MotionMode` thay cho Boolean và đặt chính sách cụ thể.

**Không gọi lại animation mỗi lần label được bind với cùng một text.** Khi model phát lặp `PendingSync`, UI có thể thay không đổi hoặc bỏ qua; đừng crossfade vô ích liên tục.

### 11.1. Theo dõi notification

Ở một UIKit controller sống lâu, có thể đăng ký một observer cho `UIAccessibility.reduceMotionStatusDidChangeNotification`, cập nhật policy rồi **hủy observer khi controller bị giải phóng**. Tùy cách dùng NotificationCenter (selector hoặc block token), vòng đời và cleanup khác nhau. Nếu dùng closure giữ `self` mạnh, dễ tạo reference cycle; dùng weak capture hoặc quản lý token đúng.

Ngoài màn hình hiện tại, transition do `UINavigationController` hoặc `UIViewController.transition` điều khiển cũng cần kiểm tra. Đừng chỉ đổi một badge trong SwiftUI mà bỏ nguyên animation slide mạnh của UIKit host.

## 12. Gesture, navigation và hệ thống Back khi Reduce Motion

Người dùng vẫn cần biết **màn hình đang ở đâu và quay lại thế nào**. Chỉ bỏ transition di chuyển **không được thay đổi navigation stack**.

| Luồng | Standard | Reduced/None |
| --- | --- | --- |
| Mở OrderDetail từ danh sách | Có thể slide nhẹ để gợi ý cấp bậc | Crossfade ngắn hoặc chuyển trực tiếp |
| System Back/toolbar Up | Trở về đích trước/cha | **Cùng đích**; animation có thể khác |
| Android predictive Back | Preview theo OS/framework | Giữ gesture Back; giảm hiệu ứng custom nếu cần |
| iOS edge-swipe Back | Gesture tương tác với UINavigationController | Giữ chức năng quay lại; tránh parallax/zoom tùy biến |
| Dialog permission hoặc lỗi | Có thể hiện với transition | Hiện ngay, focus và thông tin đầy đủ |
| Swipe card/drag sheet | Người dùng kéo trực tiếp | Vẫn kéo được; bỏ overshoot/bounce không thiết yếu |

**Không tự chặn Back chỉ để ngăn một animation chưa kết thúc**. Nếu có bản nháp chưa lưu, hỏi xác nhận/lưu theo nghiệp vụ; quyết định này độc lập với việc animation có được bật hay không.

### 12.1. Focus khi màn hình thay đổi tức thì

Khi animation bị tắt, nội dung mới có thể xuất hiện ngay trước mắt người dùng. Vì vậy vẫn cần **quy tắc focus**:

- Dialog lỗi xuất hiện → focus/đọc tiêu đề lỗi và hành động tương ứng theo nền tảng.
- Dialog đóng → focus trở về nút hoặc nơi mở dialog khi có thể.
- Section thu lại → focus không còn nằm trong thành phần đã ẩn.
- Màn hình đổi qua navigation → focus đầu màn hoặc heading theo flow được thiết kế, không đọc nhầm nội dung cũ.

Tắt animation không tự xử lý focus; test với **TalkBack, VoiceOver, bàn phím ngoài, Switch Access** và font lớn.

## 13. Loading, progress và trạng thái offline không phụ thuộc spinner

Một ứng dụng giao hàng thường có trạng thái bất đồng bộ. Nên dùng **nhãn mô tả rõ ràng** thay vì truyền tải toàn bộ ý nghĩa bằng chuyển động.

| State | Text chính | Motion ở Standard | Khi Reduced/None |
| --- | --- | --- | --- |
| `Loading` | “Đang tải đơn hàng…” | Spinner hoặc placeholder nhẹ | Placeholder tĩnh + label, không cần loop |
| `Empty` | “Chưa có đơn phù hợp” | Hiện empty panel nhẹ | Hiện trực tiếp |
| `Error` | “Không thể tải dữ liệu, Thử lại” | Banner ngắn nếu thích hợp | Banner tĩnh, focus đúng |
| `SavingLocal` | “Đang lưu trên thiết bị…” | Chỉ báo tạm | Nhãn tĩnh, chống double tap |
| `PendingSync` | “Đã lưu trên máy, chờ đồng bộ” | Badge có transition | Badge tĩnh |
| `Syncing` | “Đang thử gửi…” | Chỉ báo giới hạn | Text và trạng thái hiện hành |
| `Confirmed` | “Đã gửi, biên nhận BB-73” | Icon tick chuyển nhẹ | Icon + text xuất hiện tức thì |
| `SyncError` | “Chưa đồng bộ được, dữ liệu vẫn trên máy” nếu đúng | Thông báo lỗi | Text/icon và hành động rõ |

**Quan trọng:** trạng thái `Confirmed` phải đến từ **server ACK đã được đối chiếu và lưu**, không đến từ animation kết thúc, timer đếm ngược, callback `onAnimationEnd` hay việc WorkManager nhận job.

### 13.1. Nếu không có phần trăm tiến độ thật

Không phát một animation 0→100% giả rồi đánh dấu hoàn tất. Đối với công việc không có tiến độ xác định, có thể dùng trạng thái *indeterminate* trong Standard; trong Reduced/None, **text “Đang xử lý…”** cùng trạng thái nút là đủ. Khi tác vụ kết thúc mới chuyển theo kết quả thực.

### 13.2. Khi người dùng rời màn hình

Nếu WorkManager trên Android hoặc BGTaskScheduler/background URLSession trên iOS được dùng, lịch chạy tùy điều kiện OS. Nút Back, navigation transition hay việc app đi nền **không** phải tín hiệu đã hủy/gửi xong một thao tác nghiệp vụ. Outbox cần nằm trong DB/file bền vững; UI rebuild từ repository sau lifecycle.

Một operation ID như `op-73` phải được giữ ổn định khi retry sau timeout; animation/Screen recreation không được tạo operation ID mới chỉ vì giao diện được dựng lại.

## 14. Animated media, hình ảnh và video: các tùy chọn độc lập

Nội dung động có thể gây khó chịu dù không dùng API animation giao diện:

- **GIF/animated WebP** trong danh sách sản phẩm, sticker hoặc avatar tự nhảy.
- **Video nền** tự phát, loop toàn màn hình.
- **Lottie/Rive** hoặc animation engine SDK bên thứ ba không tự tuân scale của OS.
- **Bản đồ, biểu đồ** tự chuyển camera/zoom mà user không yêu cầu.
- **Skeleton shimmer** lặp liên tục trong lúc chờ mạng.

Chính sách hợp lý:

1. Nếu nội dung chỉ có tính trang trí, **thay ảnh tĩnh** hoặc tắt autoplay khi giảm chuyển động.
2. Nếu nội dung mang thông tin (ví dụ hướng dẫn thao tác), cung cấp **bản tĩnh, từng bước hoặc nút điều khiển** tương đương; không xóa thông tin.
3. Cho phép user **chủ động Play/Pause/Replay**, có cách dừng motion.
4. Khi view rời màn hình/scene không active, dừng loop không cần thiết để tiết kiệm tài nguyên.
5. Kiểm tra **tùy chọn giảm chớp sáng và ảnh động** trên nền tảng hỗ trợ, ngoài Reduce Motion.

Không dùng animation nhấp nháy như kênh duy nhất để báo lỗi; dùng nhãn, icon/semantics và bố cục rõ. Hiệu ứng flashing có thể là vấn đề riêng, cần thiết kế tránh ngay từ đầu thay vì chỉ kiểm tra Reduce Motion.

## 15. Accessibility rộng hơn chuyển động: không tạo tác dụng phụ

Một số thiết kế “giảm chuyển động” vô tình làm mất khả năng tiếp cận ở phần khác:

- **Chỉ thay màu không có nhãn** khiến người dùng khó phân biệt pending/confirmed.
- **Ẩn progress và cũng ẩn text** khiến không biết ứng dụng đang làm gì.
- **Giảm duration về 0 nhưng chờ animation completion để unlock nút** làm UI bị khóa.
- **Thay cấu trúc view/identity hoàn toàn khi đổi mode** làm mất focus hoặc nội dung form.
- **Mở dialog mà không quản lý focus** khiến người dùng screen reader tiếp tục đọc nền.
- **Chỉ thử với font mặc định** khiến banner tĩnh bị cắt khi bật Dynamic Type/font scaling.
- **Tắt scroll vì muốn không có motion** làm người dùng không tiếp cận được nội dung ngoài màn hình.

### 15.1. Phân biệt các preference khác nhau

| Preference/tín hiệu | Mục đích | Không nên suy diễn |
| --- | --- | --- |
| Reduce Motion | Giảm chuyển động gây khó chịu | Không đồng nghĩa tắt âm thanh |
| Screen reader | Hỗ trợ nghe/điều hướng qua semantics | Không đồng nghĩa muốn tắt mọi motion |
| Larger text / font scaling | Tăng khả năng đọc | Không đồng nghĩa hiệu ứng phải biến mất |
| Differentiate Without Color | Không truyền ý nghĩa chỉ bằng màu | Không phải motion setting |
| Reduce Transparency | Giảm hiệu ứng trong suốt/tăng độ rõ | Không đồng nhất với Reduce Motion |
| Play Animated Images / autoplay choice | Kiểm soát nội dung ảnh động | Không đại diện cho mọi navigation animation |
| Battery saver | Hạn chế năng lượng, có thể ảnh hưởng animation | Không thể diễn giải là lý do accessibility của user |

Thiết kế nên **đọc mỗi tín hiệu đúng phạm vi** và đưa ra phản hồi có thể đo, không dựa vào định kiến “người bật TalkBack chắc muốn mọi thứ tĩnh”.

## 16. Lifecycle, settings thay đổi và race giữa các tác vụ

### 16.1. Thay đổi mode giữa animation

Giả sử panel đang trượt từ dưới lên, người dùng mở Settings và bật Reduce Motion rồi quay lại. Ở lần render tiếp theo:

1. App đọc lại motion policy theo trạng thái mới.
2. Hủy hoặc thu gọn animation không phù hợp, đặt view về **target state** (`expanded = true`).
3. Không phát lại user event `OpenPanel` hoặc lệnh mạng.
4. Giữ focus/semantics và nội dung form.
5. Từ các thao tác sau, chỉ dùng transition theo mode hiệu lực.

Tuyệt đối không suy ra "animation bị hủy" là "tác vụ lưu biên bản đã bị hủy". Tác vụ nghiệp vụ cần commit và trạng thái riêng.

### 16.2. Kết quả mạng về sau khi người dùng đổi màn hình

Nếu đang ở đơn `73` nhưng user chuyển nhanh sang đơn `91`, response `73` đến muộn có thể làm UI `91` hiển thị dữ liệu cũ. **Giảm chuyển động không giải quyết race.** ViewModel/reducer phải kiểm tra active ID/request ID hoặc hủy request cũ khi phù hợp. UI chỉ render state hợp lệ rồi chọn có animate hay không.

### 16.3. Sau process death

- Animation progress thường **không cần** khôi phục.
- Destination và UI state nhỏ có thể khôi phục theo các API hệ thống trong điều kiện cho phép.
- Biên bản, file ảnh, outbox, mã ACK phải nằm trong repository/backend; ViewModel/`@State`/`remember` không bảo đảm độ bền qua process termination.
- Chế độ motion nên được đọc từ system và app preference được lưu; không cần lưu từng frame animation.

Nếu người dùng chọn “Không chuyển động”, lựa chọn này cần được giữ theo quy tắc cài đặt app; không bật animation lại chỉ vì Activity/scene được tạo lại.

## 17. Kiểm thử logic policy, UI và hệ điều hành theo ba tầng

### 17.1. Unit test policy

Unit test phải chứng minh hệ thống tắt animator luôn thắng app setting, và tùy chọn app không thể vượt giới hạn của hệ thống:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class MotionPolicyTest {
    @Test fun systemDisabledWins() {
        val mode = chooseMotion(
            MotionInputs(
                systemAnimatorsEnabled = false,
                systemRequestsLessMotion = false,
                userChoice = UserMotionChoice.FOLLOW_SYSTEM
            )
        )
        assertEquals(EffectiveMotion.NONE, mode)
    }

    @Test fun appRequestsLess() {
        val mode = chooseMotion(
            MotionInputs(
                systemAnimatorsEnabled = true,
                systemRequestsLessMotion = false,
                userChoice = UserMotionChoice.LESS
            )
        )
        assertEquals(EffectiveMotion.REDUCED, mode)
    }

    @Test fun systemRequestsLess() {
        val mode = chooseMotion(
            MotionInputs(
                systemAnimatorsEnabled = true,
                systemRequestsLessMotion = true,
                userChoice = UserMotionChoice.FOLLOW_SYSTEM
            )
        )
        assertEquals(EffectiveMotion.REDUCED, mode)
    }
}
~~~

Test trên **không** chứng minh adapter Android tự tìm được sở thích người dùng: cần test nguồn hệ thống trên thiết bị. Nếu áp dụng logic tương đương trên iOS bằng Swift, viết XCTest cho `resolveMotionMode` với `systemReduceMotion = true/false` và các app choice.

### 17.2. UI test khi animation bị tắt

Kiểm thử UI cần assert:

- State cuối đúng, text nhãn và accessibility semantics luôn tồn tại.
- Button/scroll/Back hoạt động khi animation scale bằng 0.
- Không có spinner loop không thể dừng.
- Không có lệnh nghiệp vụ phát sinh chỉ do animation/frame callback.
- Dialog/focus không bị ẩn, content không bị cắt khi font lớn.
- Không mất dữ liệu khi Activity/scene recreate trong lúc motion mode đổi.

Compose UI Test có `mainClock` để kiểm soát tiến trình animation có hỗ trợ. Ví dụ phác thảo:

~~~kotlin
// Trong Compose UI test có rule được cấu hình trong dự án:
composeTestRule.mainClock.autoAdvance = false

// Thao tác mở/thu phần lịch sử trong mode test được truyền rõ.
composeTestRule.mainClock.advanceTimeBy(250L)
composeTestRule.waitForIdle()

// Assert state đích và semantics; không chỉ kiểm tra số frame.
// Trả clock về trạng thái bình thường khi hoàn tất.
composeTestRule.mainClock.autoAdvance = true
~~~

Đây là ví dụ về **test clock**, không phải một test hoàn chỉnh; `mainClock` không tự điều khiển backend/WorkManager. Dùng fake repository, fake dispatcher/idling phù hợp và tránh `Thread.sleep` cố định. Ở mode None, mục tiêu không phải “hoàn thành animation nhanh”, mà là **giao diện đúng không phụ thuộc animation**.

### 17.3. XCUITest và preference iOS

Có thể dùng unit test SwiftUI view model + XCUITest để kiểm tra:

- Tình trạng hệ thống Reduce Motion bật/tắt trên thiết bị/simulator được cấu hình trước khi test.
- App choice Follow/Reduced/None vẫn tôn trọng system.
- Việc mở/thu panel, navigation, dialog và state feedback giống nhau về ý nghĩa.
- VoiceOver focus, Dynamic Type, keyboard và nội dung sau transition.

XCUITest không mặc định có khả năng bật/tắt mọi preference hệ thống chỉ bằng một API public trong app. Với phép thử chuyên về setting của OS, **chuẩn bị môi trường test hoặc thao tác device/simulator ngoài app theo quy trình QA**, rồi ghi rõ trạng thái tại lúc thử. Dùng dependency injection để test policy, nhưng vẫn cần một bài test **tích hợp thật** bảo đảm app nhận được thay đổi hệ thống.

## 18. Kiểm thử trên thiết bị: ma trận Reduce Motion

| ID | Điều kiện và thao tác | Kỳ vọng |
| --- | --- | --- |
| RM-01 | Standard, mở/thu section | Chuyển động có mục đích, state/semantics đúng |
| RM-02 | Reduced, mở/thu section | Không slide lớn; vẫn xem được thông tin |
| RM-03 | None, mở/thu section | Đổi state tức thì; nút tiếp tục hoạt động |
| RM-04 | Android system animators disabled | Không ép animation custom chạy; đích cuối đúng |
| RM-05 | iOS Reduce Motion enabled | SwiftUI/UIKit chọn chuyển động giảm hoặc không |
| RM-06 | Đổi preference khi app đang mở | UI cập nhật policy, không cần restart |
| RM-07 | Đổi setting khi animation đang chạy | Không kẹt alpha/offset, target cuối đúng |
| RM-08 | Bấm mở/thu nhiều lần nhanh | State cuối đúng; không có bounce không mong muốn |
| RM-09 | Navigate sâu rồi Back/Up | Cùng destination, history và quyền ở mọi mode |
| RM-10 | Có dialog lỗi và TalkBack/VoiceOver | Focus/label/Retry truy cập được |
| RM-11 | Font lớn + RTL + màn hình nhỏ | Không cắt nội dung, không che nút |
| RM-12 | Loading không có progress thật | Có text “Đang tải”; không có 100% giả |
| RM-13 | Offline, local commit xong | PendingSync đúng, không cần spinner để hiểu |
| RM-14 | Backend ACK `BB-73` | Confirmed sau ACK trong cả Standard/None |
| RM-15 | Server timeout rồi retry | Cùng `op-73`, không phát sinh submit trùng |
| RM-16 | Back/app nền giữa transition | Tác vụ đã commit không bị hủy theo animation |
| RM-17 | Process death rồi restore | Motion preference và domain state khôi phục đúng |
| RM-18 | GIF/shimmer/animation SDK bên thứ ba | Tuân policy; có fallback tĩnh và điều khiển |
| RM-19 | Video tự phát trong banner | Không autoplay khi policy yêu cầu; media có nút điều khiển |
| RM-20 | Camera bị từ chối/ảnh picker hủy | Lỗi/đường thay thế rõ, không nhấp nháy |
| RM-21 | Đổi từ đơn 73 sang 91, response cũ đến | Không animate nhầm dữ liệu đơn 73 |
| RM-22 | Android pin yếu/system saver | Không dựa vào một duration cứng, state cuối đúng |
| RM-23 | Thiết bị yếu, danh sách dài | Không có jank nghiêm trọng hoặc loop vô tận |
| RM-24 | Tắt toàn bộ animation rồi hoàn thành luồng giao hàng | Task vẫn hoàn tất, nhãn và ACK chính xác |

Với mỗi case, ghi **OS/version, model thiết bị, app build/deployment target, framework version, animation/motion setting, app choice, trạng thái mạng, account, accessibility setting và kết quả quan sát**. Không đánh dấu PASS nếu không có bằng chứng setting thực tế đã bật/tắt.

### 18.1. Android ADB trên thiết bị kiểm thử riêng

Các lệnh sau chỉ thích hợp cho thiết bị/emulator **đã được cấp quyền điều khiển QA**. Chúng thay đổi thiết lập animation toàn thiết bị, vì vậy phải **ghi và phục hồi các giá trị cũ chính xác** sau test; không chạy trên máy cá nhân của người khác.

~~~bash
# Ghi nhận ba giá trị đang sử dụng, bảo quản kết quả.
adb shell settings get global window_animation_scale
adb shell settings get global transition_animation_scale
adb shell settings get global animator_duration_scale

# Chỉ trong phép thử được phép: đặt toàn bộ scale = 0.
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0

# Chạy test UI rồi phục hồi CÁC GIÁ TRỊ ĐÃ GHI BAN ĐẦU
# thay vì tùy tiện giả định máy trước đó dùng 1.0.
~~~

Một số thiết bị/OEM có thể quản lý animation hoặc quyền sửa Settings theo cách khác; nếu lệnh không hiệu lực, kiểm tra UI Settings và báo điều kiện môi trường. Không xem thay đổi `animator_duration_scale` là chứng minh **mọi thư viện custom/GIF/video** sẽ tự tắt chuyển động.

### 18.2. iOS thử nghiệm trên Settings thật

Trên thiết bị/simulator kiểm thử, bật/tắt **Settings → Accessibility → Motion → Reduce Motion** (tên hiển thị có thể khác theo ngôn ngữ/phiên bản). Kiểm tra SwiftUI/UIViewController đang mở và sau khi app chuyển nền/foreground. Với ảnh động và hiệu ứng chớp, kiểm tra các preference có liên quan nếu nền tảng hỗ trợ.

**Lưu ý:** video snapshot hay bản ghi màn hình không thay thế thao tác đo focus/semantics thật với VoiceOver.

## 19. Bài thực hành: thiết kế chế độ ít chuyển động cho Delivery

### 19.1. Dữ kiện giả định

Nhóm phát triển app **Delivery** trên Android (Kotlin/Compose, có màn Android Views cũ) và iOS (SwiftUI, có một UIViewController). Nhân viên mở đơn **73**, xem lịch sử, chụp/chọn ảnh biên bản và gửi khi đang offline. Dữ liệu được lưu bền vững với operation ID **`op-73`**, server hỗ trợ idempotency và chỉ trả ACK biên nhận **`BB-73`** sau khi xử lý.

Sản phẩm hiện có:

- Chuyển màn hình bằng slide ngang lớn, lịch sử mở bằng expand/bounce.
- Chỉ báo loading dạng vòng xoay và skeleton shimmer lặp.
- Một icon thành công bật lên khi animation progress kết thúc, **ngay cả khi chưa có server ACK**.
- Một GIF trang trí tự phát trong trang thông báo.
- Người dùng có thể bật Reduce Motion của iOS, tắt animator duration scale trên Android, hoặc chọn **Theo thiết bị/Ít/Không** trong app.
- Bản nháp được lưu offline, app có thể bị OS kết thúc trước khi worker gửi xong.

### 19.2. Yêu cầu bài làm

1. **Phân loại từng animation** theo công dụng, nguy cơ, có thiết yếu hay không và fallback khi Reduced/None.
2. Đề xuất **motion policy** với nguồn tín hiệu OS + app choice, giải thích rõ vì sao Android không có cùng một API Reduce Motion phổ quát với iOS.
3. Viết một hàm Kotlin thuần tương đương `chooseMotion` và ít nhất bốn unit tests; test hệ thống vô hiệu hóa animator phải thắng lựa chọn của app.
4. Triển khai lịch sử đơn bằng Compose với animation theo `EffectiveMotion`; không phụ thuộc callback animation để xử lý nghiệp vụ.
5. Triển khai SwiftUI lịch sử với `@Environment(\.accessibilityReduceMotion)` và `withAnimation` phù hợp; chỉ rõ behavior khi user đổi setting giữa màn hình.
6. Thiết kế đường fallback cho Android View host và UIKit ViewController cũ; kiểm tra animation của parent/nested navigation.
7. Thay loading/shimmer/GIF bằng phương án tĩnh có **text, semantics, Retry/Play/Pause** khi Reduced/None.
8. Thiết kế luồng `SaveLocal → PendingSync(op-73) → Syncing → Confirmed(BB-73)`; nêu lý do không được coi animation kết thúc là ACK.
9. Lập ít nhất **12 test** từ ma trận, bao gồm setting thay đổi giữa chừng, bấm nhanh, Back, app nền/process death, permission denied, VoiceOver/TalkBack và thiết bị yếu.
10. Đề xuất ranh giới chia sẻ khi chọn Flutter/React Native/KMP: phần nào chia sẻ được giữa Android/iOS, phần nào phải dùng native adapters.

### 19.3. Hướng tự đối chiếu

| Hạng mục | Hướng giải đạt |
| --- | --- |
| Chính sách | App choice không áp đặt chuyển động ngược với system preference |
| Android | Hỗ trợ animation scale, fallback khi animator disabled và app-level Reduce/None |
| iOS | Đọc Reduce Motion bằng SwiftUI/ UIKit API, phản ứng khi user đổi |
| Lịch sử | `expanded` là target, không lưu trạng thái phần trăm animation |
| Loading | Text/semantics vẫn đủ khi spinner/shimmer dừng |
| GIF/video | Trang trí có thể tĩnh; media có control/fallback nếu mang thông tin |
| Offline | Sau local commit chỉ báo PendingSync |
| ACK | Chỉ khi `BB-73` được đối chiếu mới hiện Confirmed |
| Retry | Giữ `op-73`, không phát sinh ID mới vì motion/lifecycle |
| Khôi phục | Repo/outbox là nguồn sự thật, animation có thể tạo lại hoặc không cần |
| QA | Có unit policy + UI semantics + device OS setting + lifecycle/performance |
| Đa nền tảng | Chia sẻ ý nghĩa state/policy; adapter SDK/gesture/media theo OS |

**Tiêu chí chấp nhận:** một người dùng có thể hoàn tất biên bản từ đầu đến cuối **khi toàn bộ animation không thiết yếu đều tắt**. Giao diện không được che nội dung, khóa Back hoặc báo đã gửi trước ACK; app vẫn hoạt động đúng sau process death và không gửi trùng.

## 20. Lỗi thường gặp, checklist và tài liệu tham khảo

### 20.1. Lỗi và cách sửa

| Lỗi | Hệ quả | Cách khắc phục |
| --- | --- | --- |
| Dùng animation completion để đánh dấu nghiệp vụ | Confirmed giả hoặc bị kẹt khi animation tắt | Domain state chỉ đổi theo repository/ACK |
| Đọc một lần preference lúc launch rồi giữ mãi | User bật Reduce Motion nhưng app vẫn slide | Quan sát/cập nhật policy theo lifecycle và OS |
| Coi TalkBack bật là Reduce Motion | Đoán sai sở thích | Dùng tín hiệu đúng phạm vi và app choice |
| Chỉ giảm duration nhưng vẫn parallax/zoom lớn | Tiếp tục gây khó chịu | Thay **kiểu** transition, không chỉ tốc độ |
| Có chế độ None nhưng parent/SDK vẫn animate | Màn hình còn trượt/bounce | Kiểm tra host, Navigation, plugin, media |
| `cancel()` animation mà không đặt target | View kẹt alpha/translation trung gian | Snap/đặt đích cuối |
| Tắt cả spinner lẫn label loading | Không biết app đang xử lý | Text, semantics và trạng thái nút |
| Tắt scroll hoặc gesture Back | Chặn tác vụ chính | Giữ điều khiển, chỉ giảm hiệu ứng |
| User đổi setting làm reset form | Mất input/focus | Tách motion policy khỏi domain/UI state |
| Đổi status khi spinner kết thúc | Báo đã gửi dù đang offline | Chờ ACK server |
| Coi ValueAnimator enabled = không cần accessibility | Không có nghĩa user muốn motion mạnh | Giữ app choice và chính sách motion |
| Tắt animation trên emulator nhưng không thử thiết bị | Custom library vẫn chuyển động | Test OS/OEM và phiên bản thật |
| Chỉ đo FPS, bỏ test focus/semantics | UI mượt nhưng khó dùng | VoiceOver/TalkBack và test state |
| Chạy ADB sửa Settings rồi không restore | Làm sai môi trường kiểm thử khác | Ghi/hoàn nguyên giá trị ban đầu |

### 20.2. Checklist nghiệm thu

- [ ] Mỗi animation có mục đích, phạm vi, nguy cơ và fallback Reduced/None được xác định.
- [ ] Có một chính sách ưu tiên giữa system setting và app choice, không ép bật lại chuyển động hệ thống đã tắt.
- [ ] Android adapter không giả định có API giống iOS Reduce Motion trên mọi bản Android.
- [ ] SwiftUI/UIKit sử dụng Reduce Motion API chính thức, cập nhật khi preference thay đổi.
- [ ] Mọi trạng thái nghiệp vụ có text/icon/semantics tĩnh, không phụ thuộc chuyển động.
- [ ] Back, Up, dialog, scroll, gesture và permission flow hoạt động cả khi duration = 0.
- [ ] Animation có thể hủy/đảo target mà UI vẫn ở state cuối chính xác.
- [ ] Không có side effect ghi dữ liệu trong render, animation listener hoặc lifecycle callback lặp.
- [ ] Không báo Confirmed trước server ACK; offline/outbox sống qua process death.
- [ ] GIF/shimmer/video/plugin animation có chính sách riêng và khả năng dừng/điều khiển.
- [ ] Focus, TalkBack/VoiceOver, font lớn, RTL, vùng chạm, màu và thông tin lỗi được kiểm thử.
- [ ] Có unit test policy, UI integration, test setting OS thật và đo hiệu năng trên thiết bị.
- [ ] Device QA trả lại đúng animation settings sau mỗi phép thử.
- [ ] Với đa nền tảng, dùng adapter riêng cho motion preference và hệ thống navigation/media của từng OS.

### 20.3. Câu hỏi tự kiểm tra

1. Vì sao “giảm chuyển động” không đồng nghĩa “không hiển thị loading”?
2. `ValueAnimator.areAnimatorsEnabled()` và `accessibilityReduceMotion` có ý nghĩa giống nhau hoàn toàn không?
3. Khi iOS Reduce Motion bật, app user chọn hiệu ứng sinh động hơn thì chính sách nên ưu tiên ai?
4. Nếu một animation bị dừng tại alpha 0,4, UI cần làm gì để vẫn hiển thị state đích?
5. Vì sao chỉ giảm duration từ 300 ms xuống 80 ms không đủ với một transition zoom/parallax toàn màn hình?
6. Khi skeleton shimmer được tắt, làm sao user biết ứng dụng đang tải?
7. Nếu server chưa ACK `op-73`, có được hiển thị `Confirmed` khi animation kết thúc không?
8. Vì sao TalkBack/VoiceOver không phải tín hiệu duy nhất để quyết định motion policy?
9. Phải test những phần nào của giao diện hỗn hợp Android Views/Compose hoặc UIKit/SwiftUI?
10. Nếu user đổi Reduce Motion khi màn đang mở, app có cần submit lại dữ liệu hay reset route không?

**Đáp án định hướng:** (1) loading là trạng thái thông tin, có thể trình bày tĩnh; (2) không, Android API nói về animator enabled chứ không biểu diễn một preference Reduce Motion phổ quát; (3) tôn trọng hệ thống; (4) dừng/snap về giá trị đích và giữ focus; (5) chuyển động lớn vẫn có thể gây khó chịu; (6) có text + semantics; (7) không, phải có ACK; (8) nhu cầu screen reader khác nhu cầu motion; (9) cả host/navigation/child/SDK/media và accessibility; (10) không, chỉ cập nhật cách trình bày.

### 20.4. Tài liệu đọc thêm

Các API và hướng dẫn tham khảo chính thức:

- Android — [ValueAnimator.areAnimatorsEnabled](https://developer.android.com/reference/android/animation/ValueAnimator#areAnimatorsEnabled()) và [MotionDurationScale của Compose](https://developer.android.com/reference/kotlin/androidx/compose/ui/MotionDurationScale): tình trạng animator và hệ số thời lượng, **không** mặc định đại diện mọi preference motion.
- Android — [Customize animations in Compose](https://developer.android.com/develop/ui/compose/animation/customize) và [Testing Compose animations](https://developer.android.com/develop/ui/compose/animation/testing): `snap`, `tween` và kiểm thử bằng animation clock.
- Apple — [SwiftUI accessibilityReduceMotion](https://developer.apple.com/documentation/swiftui/environmentvalues/accessibilityreducemotion), [UIKit isReduceMotionEnabled](https://developer.apple.com/documentation/uikit/uiaccessibility/isreducemotionenabled): đọc đúng preference của hệ thống.
- Apple — [SwiftUI accessible appearance](https://developer.apple.com/documentation/swiftui/accessible-appearance): hướng dẫn phân biệt Reduce Motion với các lựa chọn accessibility khác.

**Kết luận:** giảm chuyển động đúng nghĩa là **tôn trọng sự lựa chọn tiếp cận của người dùng và bảo toàn tác vụ**. UI có thể không trượt, zoom, rung hay nhấp nháy, nhưng vẫn phải rõ trạng thái, điều hướng được, phục hồi được sau gián đoạn và chỉ báo thành công khi có dữ liệu xác nhận. Khi tách chính sách motion khỏi state nghiệp vụ và kiểm thử cả Android lẫn iOS trong điều kiện animation tắt, ứng dụng di động sẽ dễ sử dụng hơn mà không đánh đổi tính đúng đắn.

