# Kiểm tra trải nghiệm khi giảm hoặc tắt hoạt ảnh

## 1. Bài toán: màn hình phải dùng được ngay cả khi không có chuyển động

Trong ứng dụng học Android bằng **Kotlin và Jetpack Compose**, chuyển động có thể giúp người học hiểu rằng một thẻ bài đã mở rộng, một màn hình vừa được chuyển đến, hay một thao tác lưu đã hoàn thành. Nhưng không phải người dùng nào cũng muốn hoặc có thể theo dõi chuyển động giống nhau. Một số người giảm hoặc tắt hoạt ảnh trong cài đặt thiết bị vì cảm giác khó chịu, chóng mặt, mất tập trung, hoặc đơn giản vì họ thích phản hồi trực tiếp.

Hãy tưởng tượng màn hình **Chi tiết bài học** có nút **“Xem giải thích”**. Khi nhấn, ứng dụng chạy `AnimatedVisibility` để mở phần nội dung. Nếu hoạt ảnh bị tắt hoặc thời lượng bị thay đổi, người học vẫn phải:

- Nhìn thấy nội dung giải thích đầy đủ.
- Biết nút đang ở trạng thái **Mở** hay **Thu gọn**.
- Có thể thao tác bằng cảm ứng, bàn phím và công cụ hỗ trợ như TalkBack.
- Không bị mắc kẹt ở một lớp phủ, màn hình chờ hoặc trạng thái “đang chạy hoạt ảnh”.
- Giữ nguyên bài đang chọn và tiến độ đã học, kể cả khi chuyển nền/quay lại.

Đây là bài **“Kiểm tra trải nghiệm khi giảm hoặc tắt hoạt ảnh”** thuộc chương **Chuyển động giao diện**, trong mô-đun **ANDROID_APPLICATION_DEVELOPMENT**. Nội dung gắn với kiến trúc **Compose + ViewModel + luồng dữ liệu**, dữ liệu bền vững trong **Room**, đồng bộ nền với **WorkManager**, quy trình kiểm thử thiết bị, quan sát hiệu năng và chuẩn bị phát hành Google Play.

**Mục tiêu:** Sau bài này, bạn có thể tổ chức một phép kiểm thử có thể lặp lại ở các mức animation scale khác nhau; phân biệt hoạt ảnh giao diện và trạng thái nghiệp vụ; xây dựng nhánh giảm chuyển động trong Compose; phát hiện lỗi accessibility, lifecycle, điều hướng; và viết test chứng minh nội dung vẫn truy cập được khi hoạt ảnh tắt.

## 2. Phân biệt giảm chuyển động, tắt hoạt ảnh và tăng/giảm tốc độ

Các khái niệm dễ bị dùng như đồng nghĩa nhưng không hoàn toàn giống nhau.

| Khái niệm | Ý nghĩa | Điều cần kiểm tra |
| --- | --- | --- |
| **Giảm chuyển động** (*reduced motion*) | Tránh chuyển động lớn, gây khó chịu; có thể thay bằng chuyển màu/đổi trạng thái đơn giản hoặc hiện ngay | Hiệu ứng di chuyển/zoom/parallax được giảm; nội dung và chức năng giữ nguyên |
| **Tắt hoạt ảnh** | Những hiệu ứng chịu chính sách tắt được bỏ qua hoặc nhảy tới trạng thái cuối | Không còn phải đợi transition để nhấn nút hoặc đọc nội dung |
| **Giảm thời lượng** | Hoạt ảnh chạy nhanh hơn, chẳng hạn hệ số 0,5× | Không cắt mất state trung gian quan trọng hoặc làm lỗi tương tác |
| **Tăng thời lượng** | Hoạt ảnh chạy chậm hơn, chẳng hạn 2× hoặc 10× trong môi trường debug | Ứng dụng không khóa thao tác hay phụ thuộc thời điểm hoạt ảnh hoàn tất |
| **Tạm dừng/điều khiển chuyển động lặp** | Người dùng có thể dừng nội dung tự động hoặc chuyển động kéo dài khi cần | Hoạt ảnh lặp không che nội dung, cướp focus hoặc tiêu tốn tài nguyên vô hạn |

**Tắt hoạt ảnh không đồng nghĩa tắt chức năng.** Nếu thao tác chuyển sang màn hình mới chỉ được thực hiện trong callback “animation finished”, bạn đã gắn logic điều hướng với một chi tiết trình bày dễ bị thay đổi. Nên cập nhật state và thực hiện thao tác nghiệp vụ theo **sự kiện người dùng**, còn hiệu ứng hình ảnh chỉ phản ánh thay đổi đó.

Một ứng dụng có thể đồng thời có nhiều nguồn motion:

- Activity/window transitions do Android quản lý.
- `AnimatedVisibility`, `AnimatedContent`, `animate*AsState`, `Animatable`, `updateTransition` trong Compose.
- Animation của thành phần Material (indicator, ripple, thành phần điều hướng...).
- GIF, video tự chạy, Lottie, `Canvas` animation hoặc SDK bên thứ ba.
- Animation tùy biến dùng timer, `Choreographer`, vòng lặp coroutine.

**Không giả định một công tắc hệ thống tự tắt tất cả những nguồn này.** Khả năng tôn trọng hệ số thời lượng phụ thuộc API và cách thư viện triển khai. Vì vậy phải **quan sát kết quả thực tế**, đặc biệt với thư viện ngoài và hiệu ứng tự viết.

## 3. Android cung cấp những thiết lập nào để thử nghiệm?

Trên nhiều thiết bị Android, **Developer options (Tùy chọn nhà phát triển)** có các mục:

- **Window animation scale:** hệ số hoạt ảnh cửa sổ.
- **Transition animation scale:** hệ số hiệu ứng chuyển đổi thuộc hệ thống.
- **Animator duration scale:** hệ số thời lượng animator; quan trọng với nhiều animation API, bao gồm đường tích hợp animation scale của Compose khi được hỗ trợ.

Các lựa chọn thường gặp gồm **Animation off**, **0.5×**, **1×**; một số thiết bị còn có **2×**, **5×** hoặc **10×**. Tên mục, vị trí và mức lựa chọn phụ thuộc phiên bản Android, ROM và nhà sản xuất.

Ngoài ra, một số thiết bị có tùy chọn trợ năng như **Remove animations / Xóa hoạt ảnh** trong **Accessibility / Trợ năng**. Không nên suy luận hai vị trí cài đặt luôn có cơ chế và phạm vi giống hệt nhau. Một hệ thống có thể chuyển animator duration scale về 0; một hệ thống khác hoặc thư viện bên thứ ba có thể có hành vi riêng. Cần thử cả đường điều khiển thực sự có trên thiết bị mục tiêu.

### Bảng chế độ thử nghiệm tối thiểu

| Chế độ | Mục đích | Quan sát chính |
| --- | --- | --- |
| Bình thường, thường là **1×** | Kiểm tra hành vi mặc định | Hoạt ảnh có ý nghĩa, không gây mất nội dung |
| Rút ngắn, ví dụ **0.5×** | Kiểm tra tốc độ nhanh | UI vẫn kết thúc đúng state, không bỏ sót điều hướng |
| **Off / 0×** | Kiểm tra không chuyển động | Nội dung hiện/ẩn đúng, không chờ callback animation |
| Chậm, ví dụ **2× hoặc 10×** | Phát hiện phụ thuộc thời điểm animation kết thúc | Không khóa màn hình vô cớ, không có state cạnh tranh |
| Tùy chọn trợ năng giảm/tắt motion (nếu có) | Kiểm tra mong muốn thực tế của người dùng | Những motion gây khó chịu được giảm hoặc thay thế |
| Bật TalkBack + tắt motion | Kiểm tra tiếp cận kết hợp | Nhãn, trạng thái và thứ tự focus còn rõ ràng |

Những mức này là **điều kiện kiểm thử** chứ không phải thang điểm đánh giá khả năng tiếp cận. Hoạt ảnh 0.5× không tự động “phù hợp cho người nhạy cảm với chuyển động”; đôi khi hiệu ứng di chuyển nhanh hơn lại khó chịu hơn. Nếu sản phẩm có tùy chọn **Giảm chuyển động** riêng, hãy định nghĩa rõ chính sách của tùy chọn đó.

## 4. Bật/tắt và kiểm tra các thiết lập trên emulator hoặc thiết bị thử nghiệm

### Thử bằng giao diện Android

1. Mở **Settings → Developer options** trên thiết bị thử nghiệm. Nếu Developer options chưa bật, thao tác kích hoạt có thể khác tùy nhà sản xuất; trên nhiều bản Android có thể nhấn nhiều lần vào **Build number** trong thông tin thiết bị.
2. Ghi lại ba giá trị animation scale **trước khi sửa**.
3. Chạy ứng dụng, đi qua các chuyển trạng thái cần kiểm thử ở mức **1×**.
4. Chuyển **Animator duration scale** về **Animation off**, rồi kiểm tra lại các chuyển động Compose và hành vi thành phần liên quan.
5. Thử **Window/Transition animation scale** ở mức Off nếu test bao gồm chuyển Activity, mở/đóng màn hình hay cửa sổ.
6. Thử **0.5×**; khi có thể, thử thêm mức chậm như **2×/10×** để tìm lỗi timing.
7. Nếu có tùy chọn **Remove animations** trong Accessibility, thử bằng chính tùy chọn đó, không chỉ dựa vào Developer options.
8. **Khôi phục giá trị gốc** sau buổi test để không làm thay đổi môi trường của người dùng hoặc đồng nghiệp.

**Lưu ý:** thay đổi thiết lập trên một thiết bị đang sử dụng hàng ngày có thể ảnh hưởng toàn hệ thống. Ưu tiên emulator hoặc thiết bị QA; không dùng thiết bị cá nhân của người khác khi chưa được cho phép.

### Thử bằng ADB

Nếu `adb` đã được cài đặt, thiết bị đã bật USB debugging và được cấp quyền, bạn có thể đọc các giá trị hiện tại:

~~~powershell
adb devices
adb shell settings get global window_animation_scale
adb shell settings get global transition_animation_scale
adb shell settings get global animator_duration_scale
~~~

Ghi lại **đúng giá trị gốc** của cả ba mục. Trên môi trường kiểm thử được phép chỉnh setting, có thể đặt:

~~~powershell
adb shell settings put global window_animation_scale 0
adb shell settings put global transition_animation_scale 0
adb shell settings put global animator_duration_scale 0
~~~

Để thử hiệu ứng nhanh hơn:

~~~powershell
adb shell settings put global window_animation_scale 0.5
adb shell settings put global transition_animation_scale 0.5
adb shell settings put global animator_duration_scale 0.5
~~~

Bạn có thể đặt `2` thay cho `0.5` ở môi trường kiểm thử để quan sát các lỗi chờ kết thúc animation. **Không coi lệnh trả exit code thành công là bằng chứng UI đã xử lý đúng.** Hãy đọc lại các giá trị bằng `settings get` và quan sát trên thiết bị. Một số bản Android, chế độ quản trị thiết bị hoặc SDK có thể giới hạn quyền hay áp dụng chính sách riêng.

Sau khi thử, **phục hồi từng giá trị đã ghi**, ví dụ nếu ban đầu cả ba đều là `1`:

~~~powershell
adb shell settings put global window_animation_scale 1
adb shell settings put global transition_animation_scale 1
adb shell settings put global animator_duration_scale 1
~~~

Nếu thiết lập ban đầu **không** phải `1`, thay bằng giá trị ban đầu của từng mục; không đặt `1` một cách máy móc. Trong trường hợp đã lưu trữ giá trị rỗng/`null`, cần tìm hiểu chính sách ROM trước khi thay đổi.

### Ba giới hạn của thử nghiệm ADB

- Các key `window_animation_scale`, `transition_animation_scale` và `animator_duration_scale` không nhất thiết điều khiển mọi GIF/video/Lottie/custom animation.
- Việc thay đổi global settings chỉ cho bạn **một điều kiện môi trường**; muốn bảo đảm trải nghiệm thực tế cần kiểm tra màn hình, thao tác, nội dung và accessibility.
- Đừng đưa lệnh sửa setting của **toàn thiết bị** vào code ứng dụng phát hành. Ứng dụng thông thường nên tôn trọng sở thích hệ thống và cung cấp lựa chọn nội bộ hợp lý, không cố ép setting của người dùng.

## 5. Tiêu chí nghiệm thu: điều gì phải đúng khi motion Off?

Kiểm thử không nên chỉ dừng ở câu hỏi “có còn hoạt ảnh không?”. Một chuyển động bị tắt có thể làm lộ những lỗi logic đã bị animation che khuất.

| Khía cạnh | Điều kiện đạt |
| --- | --- |
| **Chức năng** | Nút Mở/Thu gọn, Chọn bài, Lưu tiến độ, Thử lại, Back vẫn hoạt động |
| **Nội dung** | Nội dung cần xem có thể xuất hiện đầy đủ mà không cần hiệu ứng chuyển động |
| **Trạng thái cuối** | UI tới trạng thái đúng ngay cả khi thời lượng animation = 0 |
| **Điều hướng** | Không còn overlay trong suốt chặn chạm; không mắc kẹt khi Back |
| **Accessibility** | TalkBack có nhãn và trạng thái dễ hiểu; focus không nhảy khó đoán |
| **Thông báo tải** | Không dựa vào spinner quay để truyền thông tin “đang tải”; có chữ hoặc trạng thái truy cập được |
| **Dữ liệu** | Tiến độ đã lưu không bị mất hoặc ghi hai lần do animation thay đổi |
| **Vòng đời** | Home → quay lại, xoay thiết bị, resize không khiến motion chạy lặp vô cớ |
| **Hiệu năng** | Không busy-loop, không tạo vô hạn coroutine, không ANR |
| **Sở thích người dùng** | Tùy chọn giảm motion trong app (nếu có) được áp dụng nhất quán |

**Đạt** không có nghĩa tất cả màn hình phải hoàn toàn tĩnh. Chuyển màu nhẹ, trạng thái loading tĩnh hoặc hiệu ứng rất ngắn có thể phù hợp tùy chính sách sản phẩm. Nhưng **thông tin quan trọng không được chỉ được truyền qua chuyển động**.

Ví dụ một bài học chuyển sang trạng thái “Hoàn thành” không nên chỉ có vòng tròn bay vào góc màn hình. Phải có ít nhất một thay đổi hiển thị rõ ràng, như nhãn “Đã hoàn thành”, biểu tượng có mô tả hoặc trạng thái điều khiển tương ứng.

## 6. Mô hình hoạt ảnh như phần trình bày của state

Trong Compose, UI thường là hàm của state:

~~~text
UI = render(state, window, theme, accessibility preferences)
~~~

**State nghiệp vụ** cần được cập nhật bởi sự kiện và nguồn dữ liệu phù hợp. Hoạt ảnh chỉ là cách chuyển từ hình thức hiển thị cũ sang hình thức mới.

~~~mermaid
flowchart LR
    A["Người học nhấn Hoàn thành"] --> B["ViewModel nhận event"]
    B --> C["Repository ghi Room"]
    C --> D["Flow phát tiến độ mới"]
    D --> E["Compose hiển thị Đã hoàn thành"]
    F["Chính sách motion<br/>Normal / Reduced / Off"] --> G["Chọn cách chuyển hình"]
    D --> G
    G --> E
    H["WorkManager đồng bộ nền"] --> I["Server khi có mạng"]
    C --> H
~~~

Ở sơ đồ này, nhánh motion **không quyết định có ghi Room hay không**. Nếu hoạt ảnh bị tắt, state mới vẫn hiện. Nếu hoạt ảnh chạy chậm, việc lưu tiến độ và điều phối đồng bộ không phải chờ một frame cụ thể.

### Mẫu dễ lỗi: buộc thao tác nghiệp vụ vào animation

Ví dụ ý tưởng sai:

~~~kotlin
// PSEUDOCODE: không dùng làm cấu trúc nghiệp vụ.
onLessonCompletedClick {
    playCheckmarkAnimation(
        onAnimationFinished = {
            saveProgressToDatabase()
            navigateToNextLesson()
        }
    )
}
~~~

Nếu animation bị bỏ qua, callback không được thư viện gọi như dự đoán, Activity đổi cấu hình hoặc composition bị hủy, thao tác ghi/điều hướng có thể **không diễn ra**.

Tổ chức tốt hơn:

~~~kotlin
// PSEUDOCODE: tách nghiệp vụ và hiển thị.
onLessonCompletedClick {
    viewModel.completeLesson() // ViewModel/repository quản lý ghi state.
    // UI quan sát UiState mới; có animation hay không là quyết định trình bày.
}
~~~

Nếu thao tác ghi cần chờ phản hồi thành công trước khi điều hướng, ViewModel hoặc một controller có vòng đời rõ ràng phải quản lý **kết quả nghiệp vụ**, không dùng sự kiện kết thúc hoạt ảnh để thay thế cho kết quả ghi.

## 7. Compose mẫu: Mở rộng nội dung có nhánh không chuyển động

Mục tiêu là hiện một phần giải thích khi nhấn nút, với hai hình thức:

- **Motion bình thường:** dùng `AnimatedVisibility` để mở/thu gọn.
- **Giảm/tắt chuyển động theo chính sách app:** hiện hoặc xóa phần nội dung **ngay**, không qua hiệu ứng chuyển.

Cả hai cách đều dùng **cùng một state `expanded`** và cùng văn bản. Đây là cách dễ kiểm thử hơn việc phân nhánh thành hai màn hình có dữ liệu khác nhau.

~~~kotlin
import androidx.compose.animation.AnimatedVisibility
import androidx.compose.animation.expandVertically
import androidx.compose.animation.fadeIn
import androidx.compose.animation.fadeOut
import androidx.compose.animation.shrinkVertically
import androidx.compose.animation.core.tween
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.semantics.stateDescription
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.unit.dp

@Composable
fun ExpandableLessonExplanation(
    title: String,
    explanation: String,
    reduceMotion: Boolean
) {
    var expanded by rememberSaveable {
        mutableStateOf(false)
    }

    Column(modifier = Modifier.padding(16.dp)) {
        Text(title)

        Button(
            onClick = { expanded = !expanded },
            modifier = Modifier.semantics {
                stateDescription =
                    if (expanded) "Đã mở" else "Đã thu gọn"
            }
        ) {
            Text(
                if (expanded) "Thu gọn giải thích"
                else "Xem giải thích"
            )
        }

        if (reduceMotion) {
            if (expanded) {
                Text(
                    text = explanation,
                    modifier = Modifier.testTag("explanation")
                )
            }
        } else {
            AnimatedVisibility(
                visible = expanded,
                enter = fadeIn(tween(180)) +
                    expandVertically(tween(180)),
                exit = fadeOut(tween(130)) +
                    shrinkVertically(tween(130))
            ) {
                Text(
                    text = explanation,
                    modifier = Modifier.testTag("explanation")
                )
            }
        }
    }
}
~~~

Đoạn code trên minh họa một thành phần nhỏ của ứng dụng đã bật **Compose Material 3 và Compose Animation**. Các import liên quan `testTag` thường lấy từ `androidx.compose.ui.platform.testTag`, còn stateDescription là API semantics. Trong app nhiều màn hình, bạn có thể hoist `expanded` lên state holder nếu cần dùng chung với logic điều hướng.

**Tại sao mẫu này dễ kiểm tra?**

1. Sự kiện nhấn nút **luôn đổi `expanded`**, không chờ animation.
2. Giá trị `expanded` quyết định nội dung có được hiện hay không ở **cả hai nhánh**.
3. Khi `reduceMotion = true`, không tạo animation mở/đóng cho phần giải thích.
4. Nhãn nút thay đổi giữa **Xem** và **Thu gọn**, đồng thời có `stateDescription` để công cụ hỗ trợ nhận biết trạng thái.
5. `rememberSaveable` có thể phục hồi state UI nhỏ qua các lần tạo lại được Android hỗ trợ; không thay thế Room để lưu tiến độ học thực tế.

**Lưu ý về ngữ nghĩa và cây Compose:** `AnimatedVisibility` có thể giữ nội dung trong composition trong giai đoạn exit transition cho đến khi animation kết thúc. Khi `reduceMotion = true`, `if (expanded)` làm nội dung biến mất trực tiếp. Do hai cách có thể khác nhau về thời điểm tồn tại tạm thời của node, phải kiểm tra accessibility/automation ở cả hai trường hợp, không chỉ nhìn animation bằng mắt.

## 8. Lấy chính sách giảm motion từ hệ thống và từ tùy chọn trong app

Compose có cơ chế **motion duration scale**. Trong những phiên bản AndroidX Compose hỗ trợ, **`LocalMotionDurationScale`** cung cấp hệ số thời lượng animation cho composition; trên Android, cơ chế này được tích hợp với các thiết lập animator duration scale tương ứng.

Ví dụ wrapper cho thành phần ở mục 7:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.ui.platform.LocalMotionDurationScale

@Composable
fun LessonExplanationRoute(
    title: String,
    explanation: String,
    userPrefersReducedMotion: Boolean
) {
    val systemScale =
        LocalMotionDurationScale.current.scaleFactor

    val useInstantLayout =
        userPrefersReducedMotion || systemScale <= 0f

    ExpandableLessonExplanation(
        title = title,
        explanation = explanation,
        reduceMotion = useInstantLayout
    )
}
~~~

Trong ví dụ này:

- `systemScale <= 0f`: chọn hiển thị ngay để tương thích chế độ animation bị tắt.
- `userPrefersReducedMotion = true`: **tùy chọn của ứng dụng** yêu cầu không dùng motion trong thành phần này, bất kể hệ số hệ thống.
- `systemScale = 0.5f`: **không tự động** đổi sang chế độ tức thì; animation Compose có thể được co thời lượng theo hệ thống. Đây là chính sách minh họa, có thể điều chỉnh sau nghiên cứu người dùng.

**Không suy ra** rằng tất cả lựa chọn trợ năng trên mọi nhà sản xuất đều được chuyển thành `LocalMotionDurationScale` giống nhau. Tùy chọn **Remove animations** của hệ thống và một cài đặt giảm motion riêng trong app cần được kiểm tra như các đường độc lập khi có thể.

Nếu app lưu `userPrefersReducedMotion` trong DataStore/Room hoặc nguồn cài đặt phù hợp, ViewModel có thể cung cấp một `StateFlow<Boolean>` để Compose thu thập. Đừng đọc/ghi cài đặt này bằng I/O đồng bộ ngay trong thân composable mỗi lần recomposition.

### Lưu ý khi hệ số animation là 0,5× hoặc 10×

Thay đổi hệ số hệ thống có thể làm các animation dựa trên thời lượng chạy nhanh hoặc chậm hơn. Nếu bạn cần **giảm mức độ chuyển động**, đừng chỉ giảm duration của một hiệu ứng trượt toàn màn hình: di chuyển nhanh hơn vẫn có thể gây khó chịu. Có thể chuyển sang một hiệu ứng ít chuyển động hơn hoặc cập nhật trực tiếp.

Với `Animatable` hay animation tự viết, hãy kiểm tra việc tôn trọng motion scale thật sự trong phiên bản Compose sử dụng. Không tự giả định một custom coroutine `while(true)` sẽ tự dừng chỉ vì animator duration scale bằng 0.

## 9. Nhẹ hơn thay vì biến mất hoàn toàn: chọn đặc tính animation

Trong một số giao diện, người dùng muốn **ít motion** chứ không nhất thiết **không animation**. Ta có thể tách quyết định thành ba mức:

| Chính sách trong app | Ví dụ cách hiển thị | Mục tiêu |
| --- | --- | --- |
| `Full` | Slide/expand/fade có thời lượng có kiểm soát | Giải thích hướng chuyển màn hình khi người dùng chấp nhận |
| `Reduced` | Không di chuyển xa; có thể dùng đổi màu hoặc fade nhẹ/nhanh | Hạn chế chuyển động dễ gây khó chịu |
| `Off` | Nhảy thẳng tới trạng thái cuối | Nội dung không phụ thuộc chuyển động |

Đây là **chính sách sản phẩm minh họa**, không phải enum được Android cung cấp sẵn. Nếu bạn bổ sung chính sách Reduced, cần xác định rõ thế nào là “ít chuyển động” cho sản phẩm cụ thể: thời lượng ngắn, biên độ dịch chuyển nhỏ, không có zoom/parallax, không có vòng lặp vô hạn.

Một lựa chọn kỹ thuật đơn giản cho animation dựa trên giá trị:

~~~kotlin
import androidx.compose.animation.core.animateFloatAsState
import androidx.compose.animation.core.snap
import androidx.compose.animation.core.tween
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue

@Composable
fun rememberHintAlpha(
    visible: Boolean,
    disableMotion: Boolean
): Float {
    val alpha by animateFloatAsState(
        targetValue = if (visible) 1f else 0f,
        animationSpec =
            if (disableMotion) snap()
            else tween(durationMillis = 180),
        label = "HintAlpha"
    )
    return alpha
}
~~~

Hàm trên chỉ tính **giá trị alpha**, chưa tự vẽ UI. Nếu dùng nó để làm mờ nội dung, phải bảo đảm một node alpha = 0 **không vô tình còn nhận chạm hoặc focus** khi đáng lẽ phải bị ẩn. Alpha không loại node khỏi layout hoặc semantics. Vì vậy, khi nội dung phải biến mất hoàn toàn, cần cân nhắc `if` hoặc `AnimatedVisibility` thay vì chỉ chỉnh `graphicsLayer.alpha`.

**Tương tự, không nên dùng một alpha fade là tín hiệu duy nhất cho trạng thái thành công/lỗi.** Hãy có nhãn và ngữ nghĩa rõ ràng.

## 10. Ba nhóm lỗi cần tìm khi motion bị tắt

### 10.1. Lỗi logic phụ thuộc “animation finished”

Ví dụ một lớp phủ loading chỉ được ẩn sau khi animation logo kết thúc. Ở chế độ Off, callback của thư viện hoạt ảnh ngoài có thể có hành vi khác dự kiến và lớp phủ tiếp tục chặn màn hình.

**Cách kiểm tra:** sau một thao tác tải thành công, thử nhấn và cuộn ngay; kiểm tra rằng overlay không còn chặn tương tác. **Cách sửa:** lớp phủ phải phụ thuộc trạng thái `Loading/Success/Error` của ViewModel, không dựa vào thời gian logo quay.

### 10.2. Lỗi nội dung và accessibility

Ví dụ nút chỉ thay đổi bằng animation xoay biểu tượng mũi tên, không đổi nhãn hoặc stateDescription. Khi animation Off, người dùng không biết nhóm nội dung đang mở hay đóng; TalkBack cũng không có thông tin về trạng thái.

**Cách kiểm tra:** bật TalkBack hoặc dùng Accessibility Scanner nếu có; đi qua từng điều khiển sau khi tắt motion, đọc nhãn, trạng thái và thứ tự focus. **Cách sửa:** trạng thái phải được biểu diễn bằng chữ, semantics, enable/disable, icon có content description phù hợp và thứ tự điều hướng nhất quán.

### 10.3. Lỗi cạnh tranh state khi người dùng nhấn nhanh

Ví dụ người dùng bấm **Mở → Thu gọn → Mở** liên tiếp. Một animation cũ chưa hoàn tất có callback ghi lại state cũ sau khi một sự kiện mới hơn đã xảy ra.

**Cách kiểm tra:** thử chạm nhanh khi animation 0×, 0.5× và 10×; nhìn state cuối và khả năng Back. **Cách sửa:** có **một nguồn sự thật** cho `expanded`/navigation; animation đọc state mới nhất, không tự sửa state nghiệp vụ theo một callback lỗi thời.

| Dấu hiệu | Nguyên nhân khả nghi | Hướng khắc phục |
| --- | --- | --- |
| Màn hình chờ không biến mất khi Off | Đợi animation completion mới chuyển state | Dùng `UiState` từ ViewModel, tách hiệu ứng |
| Nhấn nút nhưng không có gì thay đổi | Trạng thái chỉ thể hiện qua motion | Thêm nhãn/stateDescription và state cuối hiển thị rõ |
| Lớp phủ trong suốt vẫn chặn nút | Chỉ đặt alpha 0, node còn trong cây | Loại node hoặc vô hiệu thao tác/semantics khi ẩn |
| Back bị kẹt khi animation chậm | Chặn điều hướng cho đến khi transition xong | Điều hướng theo event/state, quản lý thao tác thay thế |
| Spinner dừng nhưng UI không nói “đang tải” | Thông tin chỉ có qua chuyển động | Thêm text/semantics loading và error rõ ràng |
| Animation vẫn chạy dù đã tắt | SDK/custom timer không tôn trọng scale | Thêm chính sách giảm motion ở ranh giới component |
| Nhiều request sau resize/recomposition | Tải dữ liệu bị gọi trong thân composable/effect sai key | Đưa tải vào ViewModel/repository theo lifecycle |
| Ghi tiến độ hai lần khi chạm nhanh | Callback animation và event cùng kích hoạt ghi | Gộp nghiệp vụ vào một điểm xử lý, debounce/idempotency khi cần |

## 11. Loading, vòng lặp và nội dung tự chuyển động

Trong ứng dụng học tập có dữ liệu mạng và Room, các trạng thái **đang tải**, **đang đồng bộ**, **tải lỗi** cần được hiểu dù animation bị tắt.

Ví dụ, `CircularProgressIndicator` có chuyển động lặp có thể hữu ích trong chế độ bình thường, nhưng thông tin “đang tải” phải có dạng dễ đọc hơn:

~~~kotlin
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.CircularProgressIndicator
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.unit.dp

@Composable
fun LoadingIndicator(reduceMotion: Boolean) {
    Row {
        if (!reduceMotion) {
            CircularProgressIndicator()
        }
        Text(
            text = "Đang tải tiến độ...",
            modifier = Modifier.padding(8.dp)
        )
    }
}
~~~

Đây là lựa chọn UI đơn giản: khi giảm motion, **giữ văn bản, bỏ spinner**. Nếu tác vụ có phần trăm chính xác, có thể hiển thị số phần trăm có nghĩa; không hiển thị số % giả chỉ để tạo cảm giác đang tiến triển.

### Những hiệu ứng cần đặc biệt chú ý

- **Tự cuộn, parallax, zoom mạnh hoặc pan toàn màn hình:** có thể gây khó chịu và mất định hướng; nên có phương án tĩnh hoặc giảm biên độ.
- **Carousel tự chuyển:** cần điều khiển dừng/chuyển theo yêu cầu, không buộc người dùng phải “đuổi theo” nội dung.
- **Animation lặp vô hạn:** cần có mục đích rõ ràng, ngừng khi không còn cần và quản lý vòng đời.
- **Video/GIF tự phát:** không phải mọi video hay GIF đều chịu animator duration scale; cần điều khiển riêng khi ảnh hưởng tới khả năng sử dụng.
- **Nhấp nháy nhanh, tương phản mạnh:** có thể gây rủi ro về khả năng tiếp cận; cần tránh hiệu ứng nhấp nháy không an toàn và tuân theo tiêu chuẩn tương ứng.

Với công việc thực tế, không gắn hoạt ảnh lặp vào một coroutine không chủ sở hữu. Khi Activity/Composable rời màn hình, animation không cần thiết phải được dọn; khi hiển thị lại, trạng thái nội dung phải được khôi phục đúng từ nguồn dữ liệu.

## 12. Điều hướng, vòng đời và cửa sổ thích ứng dưới chế độ Off

Kiểm tra một màn hình đơn lẻ chưa đủ. Người dùng có thể đang đọc một bài rồi:

1. Nhấn **Home**, quay lại.
2. Mở màn hình đa nhiệm hoặc split-screen.
3. Xoay thiết bị.
4. Mở/đóng bàn phím tìm kiếm.
5. Đổi chiều rộng cửa sổ làm layout chuyển từ một pane sang hai pane.
6. Nhấn Back khi một animation đang diễn ra.

Nếu app chuyển sang bố cục thích ứng, animation có thể được dùng để làm mềm bước chuyển. Nhưng **selection bài học và nội dung** không nên được tạo/đặt lại chỉ vì một transition bị tắt hoặc bỏ qua.

### Nguyên tắc với ViewModel và Room

- **ViewModel/StateFlow** sở hữu trạng thái UI như bài đang mở, loading, error, completed.
- **Room** lưu tiến độ học đã ghi thành công. Đổi animation scale không được tác động tới schema hoặc dữ liệu học tập.
- **WorkManager** quản lý đồng bộ nền có thể trì hoãn khi mất mạng, có policy retry và ràng buộc; nó không chờ một animation của UI để thực thi.
- **Compose** đọc state và chọn hình thức biểu đạt, bao gồm dạng instant/reduced/full animation.

Điều này đặc biệt quan trọng với offline-first: sau khi người học đánh dấu “Hoàn thành”, kết quả trong Room và trạng thái Pending Sync phải rõ ràng ngay cả khi animation thành công bị tắt.

### Kiểm tra nhiều cửa sổ và rotation

Ở chế độ 0×, hãy thay đổi kích thước cửa sổ trong khi một phần giải thích đang mở; xác nhận không còn overlay, dữ liệu vẫn đúng, Back và focus hợp lý. Ở mức 10×, thử thay đổi cửa sổ khi animation còn chạy; đảm bảo app không giữ một animation lỗi thời chặn layout mới.

## 13. Quy trình kiểm thử thủ công có thể lặp lại

### Chuẩn bị môi trường

- Một **emulator hoặc thiết bị QA** đã kết nối Android Studio/ADB.
- Một build ứng dụng có định danh variant rõ ràng, ví dụ debug, với Logcat hoạt động.
- Dữ liệu thử nghiệm: bài học ID 101 chưa hoàn thành, bài ID 102 đã hoàn thành, một phần giải thích có thể mở/thu gọn, một yêu cầu đồng bộ giả lập chờ mạng.
- Ghi **Android version**, build variant, cỡ chữ, cấu hình window và các cài đặt animation ban đầu.

Không dùng dữ liệu học tập thực của người dùng cho các thao tác cố ý làm gián đoạn ứng dụng nếu chưa chuẩn bị cách bảo vệ dữ liệu.

### Ca A — Mở/thu gọn giải thích

1. Với **1×**, mở màn hình, nhấn **Xem giải thích**, quan sát nội dung và nhãn nút.
2. Thu gọn; xác nhận nội dung không còn trong semantics/layout khi không hiển thị.
3. Chuyển sang **Off**. Lặp lại thao tác; nội dung phải xuất hiện và biến mất trực tiếp, không cần đợi hoạt ảnh.
4. Bật TalkBack; nghe tên và trạng thái nút sau mỗi thao tác.
5. Chuyển sang **10×** nếu hỗ trợ và bấm Mở → Thu gọn → Mở; state cuối phải nhất quán.
6. Xoay màn hình/resize khi đang mở; xác nhận phần giải thích còn mở nếu có state save hợp lệ.

**Tiêu chí đạt:** không có nội dung bị cắt, focus lạc sang phần ẩn, overlay chặn chạm hoặc trạng thái nút sai.

### Ca B — Lưu tiến độ học và đồng bộ nền

1. Tắt animation, mở bài ID 101.
2. Nhấn **Hoàn thành**; xác nhận có thông báo tĩnh “Đã hoàn thành” hoặc trạng thái tương đương.
3. Kiểm tra giá trị trong Room bằng cơ chế debug phù hợp; không dựa riêng vào biểu tượng checkmark.
4. Ngắt mạng sau khi ghi cục bộ; trạng thái có thể là “Đã lưu trên thiết bị – đang chờ đồng bộ”.
5. Chuyển Home rồi quay lại; trạng thái học vẫn đúng.
6. Khôi phục mạng và xác minh WorkManager/repository đồng bộ theo ràng buộc; không coi spinner đã ngừng quay là bằng chứng server đã nhận.

**Tiêu chí đạt:** không có ghi trùng, không mất dữ liệu khi motion Off, và giao diện phân biệt lưu cục bộ với đồng bộ server.

### Ca C — Điều hướng và cửa sổ

1. Tại 0×, mở bài từ danh sách rồi dùng Back để trở về.
2. Chuyển từ cửa sổ Compact sang Expanded khi đang ở chi tiết bài.
3. Xác nhận bài đang chọn còn đúng, layout mới không bị kẹt ở trạng thái trung gian.
4. Lặp lại ở 0.5× và 10×; thử thao tác Back trong lúc animation đang chạy nếu thiết bị cho phép.

**Tiêu chí đạt:** luôn có đường điều hướng rõ, không bị khóa ở màn hình trống hoặc quá độ.

### Ca D — Trợ năng và nội dung chuyển động lặp

1. Bật **Remove animations** nếu có.
2. Bật TalkBack; duyệt nút, nhãn và vùng nội dung.
3. Kiểm tra trạng thái loading: có chữ hoặc semantics mô tả không?
4. Kiểm tra GIF/video/loader tùy biến: có còn chuyển động không, có cách dừng hoặc phương án ít motion không?
5. Tăng font scale và thử tương tác lại; xem text có bị che bởi phần tử đang chuyển động hay không.

**Tiêu chí đạt:** không cần nhìn animation mới biết thao tác thành công, focus và nội dung truy cập được.

### Phiếu ghi nhận kết quả

| Ca | Scale/trợ năng | Hành động | Kỳ vọng | Thực tế | PASS/FAIL |
| --- | --- | --- | --- | --- | --- |
| A1 | 1× | Mở giải thích | Hiện đúng nội dung và nhãn | ... | ... |
| A2 | Off | Mở/thu gọn | Tức thì, không node ẩn chặn chạm | ... | ... |
| A3 | 10× | Nhấn nhanh Mở/Đóng | State cuối đúng | ... | ... |
| B1 | Off | Hoàn thành bài | Đổi trạng thái và lưu đúng | ... | ... |
| B2 | Off, offline | Chờ đồng bộ | Thông báo rõ, không mất dữ liệu | ... | ... |
| C1 | Off | Back/resize | Không mắc kẹt hoặc reset sai | ... | ... |
| D1 | Remove animations + TalkBack | Đọc nút và state | Nhãn/focus hợp lệ | ... | ... |

Trong báo lỗi, đính kèm **bước tái hiện, phiên bản Android, loại thiết bị, thông số scale, build variant, video nếu được phép, log và state thực tế**. Đừng chỉ ghi “motion bị hỏng” vì nhóm phát triển khó xác định lỗi layout, accessibility hay nghiệp vụ.

## 14. Kiểm thử tự động bằng Compose UI Test

Một lợi ích của thành phần **`ExpandableLessonExplanation`** ở mục 7 là nhận **`reduceMotion` như một tham số**. Nhờ đó, kiểm thử có thể bật/tắt chính sách app **không cần đổi global setting của thiết bị**.

Ví dụ **instrumented Compose UI test** với JUnit 4:

~~~kotlin
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.assertIsDisplayed
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import androidx.compose.ui.test.performClick
import org.junit.Rule
import org.junit.Test

class ReducedMotionComposeTest {

    @get:Rule
    val rule = createComposeRule()

    @Test
    fun explanationOpensAndClosesWithoutAnimation() {
        rule.setContent {
            ExpandableLessonExplanation(
                title = "Kotlin Flow",
                explanation = "Chi tiết về Flow.",
                reduceMotion = true
            )
        }

        rule.onNodeWithTag("explanation")
            .assertDoesNotExist()

        rule.onNodeWithText("Xem giải thích")
            .performClick()

        rule.onNodeWithTag("explanation")
            .assertIsDisplayed()

        rule.onNodeWithText("Thu gọn giải thích")
            .performClick()

        rule.onNodeWithTag("explanation")
            .assertDoesNotExist()
    }

    @Test
    fun normalMotionStillReachesCorrectFinalState() {
        rule.setContent {
            ExpandableLessonExplanation(
                title = "Kotlin Flow",
                explanation = "Chi tiết về Flow.",
                reduceMotion = false
            )
        }

        rule.onNodeWithText("Xem giải thích")
            .performClick()

        rule.waitForIdle()

        rule.onNodeWithTag("explanation")
            .assertIsDisplayed()
    }
}
~~~

**Phân biệt loại test:**

- **Unit test policy:** kiểm tra hàm chọn chế độ `Full/Reduced/Off` bằng dữ liệu đầu vào, không cần emulator.
- **Compose UI test:** kiểm tra khi click, node nội dung hiển thị/biến mất và semantics có mặt. Đây là test UI chạy trên runtime Compose phù hợp.
- **Manual end-to-end test:** thay đổi global animation scale, bật Remove animations/TalkBack, thử window transitions và thư viện animation ngoài thực sự trên thiết bị.

Test đầu vào `reduceMotion = true` chứng minh **nhánh fallback của component**, nhưng **không chứng minh** Android đã truyền đúng animator duration scale vào Compose trên mọi thiết bị. Do đó nó bổ sung, không thay thế, kiểm thử hệ thống bằng emulator/ADB.

### Kiểm tra policy bằng hàm thuần

Có thể tách chính sách ra khỏi UI:

~~~kotlin
fun shouldUseInstantMotion(
    systemAnimatorScale: Float,
    appReduceMotion: Boolean
): Boolean =
    appReduceMotion || systemAnimatorScale <= 0f
~~~

Ví dụ JUnit:

~~~kotlin
import org.junit.Assert.assertFalse
import org.junit.Assert.assertTrue
import org.junit.Test

class MotionPolicyTest {
    @Test
    fun respectsAppPreferenceAndSystemOff() {
        assertTrue(shouldUseInstantMotion(1f, true))
        assertTrue(shouldUseInstantMotion(0f, false))
        assertFalse(shouldUseInstantMotion(0.5f, false))
        assertFalse(shouldUseInstantMotion(1f, false))
    }
}
~~~

Chính sách minh họa trên **không coi 0.5× là Off**. Nếu sản phẩm có ba mức Full/Reduced/Off, nên tạo một policy rõ ràng, test từng tổ hợp và bảo đảm tùy chọn trong app thực sự được áp dụng cho các animation tùy biến.

### Không kiểm tra bằng cách ngủ đúng 200 ms

Một test kiểu `Thread.sleep(200)` rồi mong animation đã kết thúc có thể sai khi scale hệ thống thay đổi, máy chạy chậm hoặc animation bị tắt. Hãy dùng cơ chế đồng bộ của Compose Test (`waitForIdle`, test clock hoặc điều kiện trạng thái), và **ưu tiên assert state cuối có ý nghĩa** thay vì giả định duration cố định. Với animation vô hạn, cần cẩn thận vì việc chờ “hết mọi animation” có thể không có điểm kết thúc.

Nếu cần kiểm tra frame trung gian, dùng **Compose test clock** có kiểm soát và test theo hợp đồng animation được chọn; không dùng thời gian tường đồng hồ làm tiêu chí duy nhất.

## 15. Hiệu năng và cách đánh giá trải nghiệm ít motion

Tắt motion có thể làm một lỗi hiệu năng **ít nhìn thấy hơn**, nhưng không biến hoạt động nặng ở main thread thành đúng. Ngược lại, một animation rất mượt cũng không chứng minh thao tác ghi Room, tải dữ liệu hay đồng bộ đã thành công.

Khi đánh giá:

1. **Phản hồi chức năng:** từ lúc nhấn nút tới lúc state thực sự đổi, có chậm bất thường không?
2. **Không bị chặn:** với animation 0×, có thể nhấn nút tiếp theo ngay khi UI đã ở state mới không?
3. **Không lặp request:** khi trạng thái motion/resize thay đổi, ứng dụng có tự gọi lại API không cần thiết không?
4. **Không có ANR/jank:** thao tác mở/thu gọn, điều hướng, scroll và nhập liệu có còn đáp ứng?
5. **Không lạm dụng chuyển động:** motion có hướng dẫn người dùng hay chỉ tạo trang trí liên tục?
6. **Trợ năng:** nội dung và focus vẫn có ý nghĩa độc lập với chuyển động?

Với dự án thực, có thể dùng **Android Studio Profiler, system trace, JankStats hoặc Macrobenchmark** ở nơi thích hợp. Khi báo cáo kết quả, phải ghi thiết bị, Android version, build type, animation scale, trạng thái mạng và cỡ chữ. So sánh hiệu năng giữa debug và release cần thận trọng vì cấu hình tối ưu khác nhau.

**Không dùng việc tắt animation để che việc UI đang hoạt động quá chậm.** Hiệu năng của nghiệp vụ và khả năng tiếp cận cần được đánh giá riêng.

## 16. Bài thực hành tổng hợp

### Đề bài

Bạn nhận bàn giao một ứng dụng học Android có màn hình **Chi tiết bài học**:

- Nút **Xem giải thích** mở đoạn nội dung bằng hoạt ảnh trượt và mờ trong 250 ms.
- Nút **Hoàn thành bài** hiển thị dấu check chuyển động rồi lưu tiến độ.
- Một spinner xoay khi WorkManager đang chờ đồng bộ lên server.
- Màn hình hỗ trợ Back để quay về danh sách.
- UI dùng Compose, state bài học lấy từ ViewModel/StateFlow, tiến độ lưu Room.

Nhóm QA báo ba lỗi độc lập:

1. Khi đặt **Animator duration scale = Off**, nhấn Hoàn thành bài có lúc **không lưu tiến độ**.
2. Khi bật **TalkBack**, người dùng không biết phần giải thích đang mở hay đóng vì nút chỉ xoay icon.
3. Ở mức animation **10×**, người dùng nhấn Back khi dấu check đang chạy thì màn hình kẹt ở một lớp phủ trong suốt.

**Yêu cầu:**

1. Chỉ ra tầng chịu trách nhiệm chính cho từng lỗi.
2. Nêu cách tách nghiệp vụ lưu Room khỏi hoạt ảnh dấu check.
3. Đề xuất cách biểu diễn trạng thái mở/đóng bằng cả hình ảnh tĩnh lẫn semantics.
4. Thiết kế phương án giảm/tắt motion cho phần giải thích và spinner.
5. Mô tả ba ca test **Off**, **1×**, **10×** với hành động, kỳ vọng và bằng chứng.
6. Giải thích vì sao không thể chỉ dùng một Compose UI test với `reduceMotion = true` để chứng minh mọi animation hệ thống đã tắt.
7. Nêu cách giữ progress local và trạng thái đồng bộ phân biệt nhau khi offline.

**Thử thách thêm:** thiết kế `UiState` bao gồm `selectedLessonId`, `explanationExpanded`, `isSaving`, `isCompletedLocally` và `syncStatus`. Xác định trường nào do ViewModel quản lý, trường nào có nguồn bền vững trong Room và trường nào là quyết định trình bày trong Compose.

Hãy tự giải trước khi xem đáp án.

### Tự đối chiếu

**1. Xác định nguyên nhân**

- Lỗi 1: **logic nghiệp vụ/lifecycle** bị buộc vào sự kiện animation kết thúc, khiến thao tác lưu không đáng tin khi animation bị bỏ qua. Cần dời việc lưu vào ViewModel/repository theo event.
- Lỗi 2: **accessibility và cách biểu đạt state**. UI chỉ truyền thông tin bằng một phép xoay icon; cần text hoặc semantics nêu rõ Mở/Thu gọn.
- Lỗi 3: **quản lý lớp phủ/navigation và callback lỗi thời**. Overlay hoặc tương tác Back không được điều phối theo state hiện tại; alpha 0 chưa chắc loại node khỏi vùng chạm.

**2. Cấu trúc đề xuất**

~~~text
Click Hoàn thành
    -> ViewModel.completeLesson(id)
    -> repository ghi Room thành công
    -> Room Flow phát completed=true
    -> Compose hiện nhãn Đã hoàn thành
    -> Có hoặc không có hiệu ứng checkmark tùy motion policy
    -> Đồng bộ server do WorkManager điều phối riêng
~~~

Nếu cần báo thành công sau khi ghi DB, đợi kết quả ghi **trong coroutine nghiệp vụ phù hợp**. Animation chỉ theo state đã xác nhận.

**3. Trạng thái và semantics**

Nút có nhãn **Xem giải thích / Thu gọn giải thích**, `stateDescription` tương ứng và nội dung xuất hiện đúng trạng thái `expanded`. Khi tắt motion, dùng `if (expanded)`; khi bật motion, dùng `AnimatedVisibility` theo chính sách đã chọn.

**4. Chọn chuyển động**

- `Full`: expand/fade có thời lượng hữu hạn.
- `Reduced`: tránh dịch chuyển lớn, có thể dùng thay đổi đơn giản hoặc giảm chuyển động theo yêu cầu người dùng.
- `Off`: hiển thị trực tiếp; loading giữ chữ **Đang đồng bộ...** thay vì phụ thuộc spinner quay.

**5. Ba ca test**

| Chế độ | Thao tác | Kỳ vọng | Bằng chứng |
| --- | --- | --- | --- |
| Off | Hoàn thành bài, mở/thu gọn, Back | Room cập nhật; nội dung tức thì; Back không kẹt | UI, DB/debug log và kết quả test |
| 1× | Thao tác thông thường | Animation có nghĩa; state cuối đúng | Video QA, log và state |
| 10× | Click nhanh rồi Back | Không overlay chặn, không ghi trùng | Kiểm tra touch/focus và log nghiệp vụ |

**6. Giới hạn test:** truyền `reduceMotion = true` chỉ xác minh một nhánh UI nội bộ. Nó không kiểm tra toàn bộ Activity/window transitions, Lottie/GIF hoặc mọi cách ROM ánh xạ Accessibility setting sang Android animator scale.

**7. Offline:** Room lưu tiến độ cục bộ; trạng thái sync có thể là `Pending`, `Synced`, `Failed` theo hợp đồng ứng dụng. WorkManager chờ điều kiện mạng và retry phù hợp, còn UI luôn thể hiện đúng nguồn dữ liệu và trạng thái đồng bộ. Animation không được dùng làm bằng chứng server đã nhận dữ liệu.

## 17. Tóm tắt và tài liệu tham khảo

Công thức dễ ghi nhớ:

~~~text
Chính sách motion có thể đổi:
  1× / 0.5× / Off / 10× / tùy chọn trợ năng.

Những điều không được đổi:
  Sự kiện người dùng -> trạng thái nghiệp vụ đúng
  Dữ liệu Room -> không mất/không ghi trùng
  UI -> nội dung vẫn truy cập được
  Back/focus -> không kẹt
  WorkManager -> đồng bộ theo chính sách của hệ thống
~~~

**Checklist trước phát hành:** kiểm thử màn hình chính ở mức Off, một mức rút ngắn và mức bình thường; thử thao tác nhanh ở mức chậm; xác nhận nhãn và semantics với TalkBack; kiểm tra GIF/Lottie/animation tự viết; kiểm tra Home/Back/resize; khôi phục cài đặt thiết bị thử nghiệm; ghi đủ bằng chứng khi có lỗi.

Nguồn tham khảo hữu ích:

1. [Android Developers — Animation in Compose](https://developer.android.com/develop/ui/compose/animation/introduction): các API animation và quan hệ với state trong Compose.
2. [Android Developers — Animation quick guide](https://developer.android.com/develop/ui/compose/animation/quick-guide): `AnimatedVisibility`, `animate*AsState`, layout và hiệu ứng thông dụng.
3. [Android Developers — Customize animations](https://developer.android.com/develop/ui/compose/animation/customize): cấu hình thời lượng, easing và animation spec.
4. [Android Developers — Accessibility in Compose](https://developer.android.com/develop/ui/compose/accessibility): semantics, nhãn, trạng thái và hỗ trợ công cụ trợ năng.
5. [Android Developers — Test your Compose layout](https://developer.android.com/develop/ui/compose/testing): kiểm thử Compose và quản lý đồng bộ trong UI test.
6. [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state): state hoisting, `rememberSaveable` và cập nhật UI.
7. [Android Developers — Save UI states](https://developer.android.com/topic/libraries/architecture/saving-states): khôi phục state khi Activity tái tạo.
8. [Android Developers — WorkManager](https://developer.android.com/develop/background-work/background-tasks/persistent): nhiệm vụ nền, ràng buộc mạng và cơ chế retry.
9. [W3C WAI — Animation from Interactions](https://www.w3.org/WAI/WCAG22/Understanding/animation-from-interactions.html): các lưu ý về khả năng tắt chuyển động phát sinh từ tương tác.

*Ghi chú tích hợp:* Các đoạn mã là ví dụ sư phạm, cần dependency Compose Animation, Compose Material 3, AndroidX Lifecycle và Compose UI Test tương thích trong dự án. Tên cài đặt hệ thống, hành vi animation scale và khả năng phản ứng với tùy chọn trợ năng thay đổi theo phiên bản Android, thư viện và hãng thiết bị; luôn kiểm tra trên môi trường mục tiêu thay vì suy luận chỉ từ một thiết lập.
