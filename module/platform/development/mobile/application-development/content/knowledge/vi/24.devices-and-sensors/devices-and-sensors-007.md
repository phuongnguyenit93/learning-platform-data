# Sử dụng haptic và phản hồi hệ thống theo trải nghiệm

Người dùng kéo một ghi chú vào đúng vị trí trong danh sách, nhấn **Lưu**, rồi đợi ứng dụng đồng bộ. Một rung nhẹ đúng lúc thả ghi chú có thể giúp họ nhận biết thao tác đã được chấp nhận. Một phản hồi khác khi lưu thành công có thể xác nhận ghi chú đã vào cơ sở dữ liệu cục bộ. Nhưng nếu ứng dụng rung “thành công” ngay khi nút được nhấn, trong khi transaction thực ra thất bại, haptic lại **làm tăng hiểu nhầm**. Nếu app rung mỗi frame khi cuộn hoặc liên tục khi mạng lỗi, người dùng bị quấy rầy và thiết bị tốn năng lượng.

**Haptic feedback** là phản hồi xúc giác qua cơ cấu phần cứng của thiết bị. **Phản hồi hệ thống** bao gồm haptic, âm thanh, thay đổi hình ảnh, trạng thái điều khiển, thông báo và các tín hiệu hỗ trợ tiếp cận. Chúng phải cùng diễn đạt **trạng thái hoặc kết quả có thật**, không được thay cho việc kiểm tra kết quả nghiệp vụ. Trên Android, ứng dụng có những API phản hồi tương tác tích hợp với View/Compose và dịch vụ rung phần cứng; trên iOS có UIKit feedback generators, SwiftUI sensory feedback và Core Haptics cho trường hợp cần mẫu tùy chỉnh. **Các API không tương đương hoàn toàn**, và kết quả vật lý phụ thuộc thiết bị cùng thiết lập người dùng.

Bài thuộc chương **Thiết bị và cảm biến** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền, đồng thời cân nhắc giải pháp đa nền tảng. Ví dụ xuyên suốt là ứng dụng **FieldNotes**, nơi kỹ thuật viên ghi phiếu kiểm tra, sắp xếp danh sách, lưu nháp offline, chụp ảnh minh chứng và đợi đồng bộ qua mạng.

> **Phạm vi và giới hạn:** tên constants, khả năng phần cứng và mức hỗ trợ khác nhau giữa Android OS/target SDK, AndroidX Compose, iOS deployment target và OEM. Các mẫu code là khung hướng dẫn cần điều chỉnh theo dự án; không phải bản build/test đã chạy. Haptic **không bảo đảm cảm nhận được trên mọi thiết bị**, và không có một cường độ “chuẩn” áp dụng cho tất cả. Không phát rung ngoài ý muốn, không cố bỏ qua tùy chọn tắt phản hồi của người dùng và không dùng rung làm kênh duy nhất truyền thông tin quan trọng.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **haptic**, âm thanh, hình ảnh, accessibility announcement, notification và trạng thái nghiệp vụ.
2. Phân loại semantic feedback cho **selection, threshold, long press, drag/drop, success, warning, error và notification**.
3. Giải thích vì sao nên ưu tiên **system-defined feedback** thay vì tự viết waveform cho mọi nút.
4. Sử dụng **Android View.performHapticFeedback**, **HapticFeedbackConstants**, **Jetpack Compose LocalHapticFeedback** đúng thời điểm tương tác.
5. Biết lúc nào cần **Vibrator/VibratorManager/VibrationEffect**, permission VIBRATE và capability checks; biết những hạn chế phần cứng/OS.
6. Sử dụng **UIKit UISelectionFeedbackGenerator, UIImpactFeedbackGenerator, UINotificationFeedbackGenerator**.
7. Dùng **SwiftUI .sensoryFeedback** cho các trigger đã xác nhận, và cân nhắc **Core Haptics** khi cần chuỗi tùy chỉnh.
8. Thiết kế một **semantic feedback port** tách business logic khỏi Android/iOS hardware.
9. Xử lý **double tap, replay, lifecycle recreation, response đến muộn, offline/online và tác vụ nền** mà không phát sai hoặc nhân đôi haptic.
10. Kiểm thử graceful degradation trên thiết bị không có phần cứng rung, khi hệ thống/thiết lập người dùng không phát haptic và với TalkBack/VoiceOver.
11. Đo tác động về tần suất, độ trễ cảm nhận, pin và khả năng tiếp cận, không lấy số lần gọi API làm chất lượng UX.
12. Áp dụng vào bài tập FieldNotes, lập ma trận test và release checklist.

## 2. Haptic là gì và vì sao có ích?

Haptic là **một lớp phản hồi xúc giác** trong giao diện. Ví dụ thường gặp:

- Một nhịp nhẹ khi qua điểm chọn trên thanh giá trị hoặc picker.
- Một cảm giác ngắn khi tương tác long press được công nhận.
- Phản hồi khi object được “thả” vào vị trí hợp lệ sau kéo.
- Một tín hiệu thành công/cảnh báo/thất bại khi **kết quả thực sự được xác nhận**.

Haptic giúp giảm nhu cầu nhìn chằm chằm màn hình trong thao tác trực tiếp, nhưng **không thay đổi dữ liệu, không cấp quyền và không tự thực hiện nghiệp vụ**. Nếu một nút Save không có repository commit, haptic ở nút đó không biến trạng thái thành “đã lưu”.

### 2.1. Không phải mọi rung là một loại

| Dạng phản hồi | Ngữ cảnh | Mục đích |
|---|---|---|
| **Tactile tick/selection** | Duyệt lựa chọn, snap qua nấc | Cho biết đã qua ranh giới chọn |
| **Impact/contact** | Kéo thả chạm đích, vật thể dừng | Tạo cảm giác va chạm/đặt vào chỗ |
| **Confirmation** | Lưu hoàn tất, một hành động có kết quả rõ | Xác nhận thành công có thật |
| **Warning/error** | Một thao tác bị từ chối hoặc không hợp lệ | Báo cần chú ý; đi kèm thông điệp rõ |
| **Notification vibration** | Hệ thống gửi thông báo đúng chính sách | Thu hút chú ý ngoài ngữ cảnh màn hình |
| **Custom pattern** | Trò chơi/nhạc cụ/ứng dụng có ngữ nghĩa xúc giác riêng | Diễn đạt một chuỗi thiết kế đã được thử |
| **Haptics tự động từ system control** | Picker/keyboard/native gesture | Hệ điều hành tự chọn tín hiệu phù hợp |

**Không nên** dùng cùng một chuỗi rung dài cho chọn tab, lỗi xác thực, hoàn thành upload và mọi lần text field focus. Khi mọi thao tác đều rung mạnh, người dùng không còn phân biệt tín hiệu nào quan trọng.

### 2.2. Phản hồi hệ thống là đa kênh

~~~mermaid
flowchart LR
    A["User action"] --> B["UI / domain result"]
    B --> C["Visual state + text"]
    B --> D["Haptic if appropriate"]
    B --> E["Sound if appropriate"]
    B --> F["Accessibility semantics"]
    C --> G["User hiểu kết quả"]
    D --> G
    E --> G
    F --> G
~~~

Không có kênh nào được bảo đảm hoạt động trong mọi điều kiện: người dùng có thể không cảm được rung, tắt âm thanh, dùng chế độ hỗ trợ tiếp cận hoặc ở nơi không nhìn được thông báo nhỏ. Thiết kế tốt **cung cấp trạng thái bằng ngôn ngữ/semantics rõ**, haptic chỉ là tăng cường khi phù hợp.

### 2.3. Phân biệt feedback của tương tác và feedback của kết quả

~~~text
User chạm "Lưu"
  -> Visual: button đang xử lý / spinner
  -> Có thể có phản hồi nhẹ của nút do hệ thống quản lý
  -> Repository bắt đầu transaction

Transaction commit thành công
  -> State: savedLocally
  -> Visual: "Đã lưu trên thiết bị"
  -> Haptic confirmation tùy chính sách và preference

Server vẫn offline
  -> State: pendingSync
  -> Visual: "Chờ đồng bộ"
  -> KHÔNG rung như thể đã đồng bộ lên server

Server ACK + repository commit synced
  -> State: synced
  -> Visual: "Đã đồng bộ"
  -> Có thể phát feedback riêng nếu user đang chờ trực tiếp,
     không tự rung mọi lần worker chạy trong nền
~~~

Một haptic cho **nhấn nút** khác một haptic cho **hoàn thành công việc**. Nếu cả hai đều giống nhau, có thể gây nhầm “đã nhấn” thành “đã lưu”.

## 3. Bảng ánh xạ ngữ nghĩa cho FieldNotes

Trước khi viết code, thiết kế một **feedback vocabulary** dùng thống nhất trên các màn hình.

| Hành vi/biến cố | Phản hồi hình ảnh và semantic | Haptic đề xuất | Khi nào KHÔNG phát |
|---|---|---|---|
| Chọn một mục trong picker | Mục được highlight, accessibility selected | Tick nhẹ nếu control chưa tự phát | Mỗi lần recompose/render |
| Long press mở menu của phiếu | Menu mở và focus hợp lệ | Một phản hồi long-press | Khi gesture bị hủy/chưa được nhận |
| Kéo ghi chú qua điểm snap | Chỉ báo vị trí thả | Tick khi **đổi snap target** | Mỗi pixel hoặc frame drag |
| Thả ghi chú vào mục tiêu hợp lệ | Thứ tự được cập nhật theo policy | Nhẹ, có thể một lần | Thả vào nơi bị cấm |
| Save local commit thành công | “Đã lưu trên thiết bị” | Confirmation nhẹ | Vừa bấm nút, chưa commit |
| Save thất bại vì storage full | Lỗi rõ + Retry | Error/warning tùy ngữ cảnh | Mỗi lần UI rebuild |
| Đồng bộ server hoàn tất | Badge “Đã đồng bộ” | Thường không cần khi background | Mọi lần poll server/worker ACK |
| Camera không được cấp quyền | Giải thích và đường thay thế | Không nhất thiết rung | Tự rung khi permission prompt hiện |
| Quét mã thành công | Kết quả quét được hiển thị và kiểm hợp lệ | Confirmation nhẹ, một lần | Mỗi frame nhận cùng mã |
| Cảnh báo thao tác xóa nguy hiểm | Dialog xác nhận rõ ràng | Không dùng haptic thay xác nhận | Lặp khi dialog re-render |

**Quy tắc tần suất:** một biến cố ý nghĩa chỉ nên phát tín hiệu xúc giác **một lần** theo policy, không phải một lần cho mỗi callback, mỗi collector hay mỗi frame.

### 3.1. Chọn signal theo tác động của hành động

- **Selection/threshold:** nhẹ và ngắn, gắn với ranh giới mà user đang chủ động đi qua.
- **Long press:** chỉ khi thao tác được nhận, không phải cứ giữ ngón tay 100 ms lại rung.
- **Success:** đặt sau một điều kiện xác nhận rõ ràng, ví dụ DB commit. Đặc biệt không dùng success cho bước **“đã gửi request”**.
- **Warning/error:** chỉ nếu có lợi ích thực và không gây khó chịu; thông điệp thị giác/accessibility vẫn bắt buộc.
- **Background status:** hệ thống notification quản lý theo channel/user settings; app không tùy ý kích hoạt actuator riêng để cố đánh thức người dùng.

### 3.2. “Cường độ mạnh hơn” không đồng nghĩa “quan trọng hơn”

Một số thiết bị không hỗ trợ điều khiển cường độ chính xác; hệ thống và nhà sản xuất có thể tùy biến signal. Chọn semantic system-defined trước, test tính dễ hiểu, **tránh lập thang “lỗi nghiêm trọng = rung 500 ms”** mà không có đánh giá về accessibility, bối cảnh và cảnh báo.

### 3.3. Sự khác biệt giữa “event” và “state”

~~~text
State:
  note.syncStatus = savedLocally
  có thể được giữ trong StateFlow / SwiftUI model
  có thể được phát lại khi màn hình quay lại

Event:
  saveOperation OP-102-4 vừa commit
  chỉ cần feedback một lần cho phiên tương tác phù hợp

Sai:
  Mỗi lần collect StateFlow thấy savedLocally thì rung.

Đúng:
  Một handler/event coordinator nhận transition đã xác nhận
  và có identity/owner để không replay haptic vô hạn.
~~~

Một status đã lưu trong database **không phải một yêu cầu rung tồn tại vĩnh viễn**. Khi user mở lại phiếu đã lưu từ hôm trước, chỉ hiển thị trạng thái; không tự rung “lưu thành công” lần nữa.

## 4. Haptic khác với âm thanh, thông báo và hệ điều hành

### 4.1. Âm thanh phản hồi

Âm báo nên tôn trọng **audio settings, silent/volume/focus modes** và ngữ cảnh. Không phát một âm thanh tự tạo chỉ vì rung không hỗ trợ. Một số control/OS có click system feedback theo thiết lập; nếu app thêm âm lẫn haptic trùng, tổng trải nghiệm có thể quá mạnh.

### 4.2. System notification

Notification được quản lý bởi OS theo channels/categories, quyền và sở thích. **Notification vibration** không giống **haptic UI khi chạm trực tiếp**; người dùng có thể tắt rung của channel, bật Do Not Disturb/Focus hoặc tắt thông báo ứng dụng. App không nên tự rung trực tiếp qua Vibrator/Core Haptics khi ở nền để “vượt” những lựa chọn đó.

### 4.3. Accessibility announcement

TalkBack/VoiceOver có khả năng thông báo thay đổi trạng thái bằng speech/braille/semantics. Một **haptic chỉ người nghe/đọc được bằng rung** không phải cách truyền đạt lỗi hợp lệ. Ví dụ khi phiếu được lưu, UI có text, accessible status và tùy tình huống một tín hiệu haptic; người dùng tắt rung vẫn biết kết quả.

### 4.4. Haptic và animation

Animation/rung nên có nhịp phù hợp với action, nhưng không dùng rung để bắt user hoàn thành một chuyển động hoặc giật mình. **Reduce Motion**, các tùy chọn haptic, và điều kiện phần cứng không nhất thiết là cùng một setting; app nên tôn trọng từng preference theo API và chính sách thay vì suy một công tắc duy nhất điều khiển mọi feedback.

## 5. Kiến trúc tách semantic feedback khỏi API phần cứng

Một kiến trúc có thể kiểm thử nên đưa những **ý định phản hồi** vào một lớp adapter, thay vì rải Vibrator hoặc UIFeedbackGenerator khắp DAO/ViewModel.

### 5.1. Định nghĩa những sự kiện có ý nghĩa

~~~text
FeedbackIntent
  SelectionChanged(itemID)
  LongPressAccepted(itemID)
  SnapTargetChanged(targetID)
  DropCommitted(itemID, targetID)
  LocalSaveCommitted(operationID)
  LocalSaveRejected(operationID, reason)
  ValidationFailed(fieldID)
  VisibleSyncCompleted(operationID)

Không có FeedbackIntent:
  OnEveryFrame
  OnEveryDatabaseEmission
  OnEveryNetworkRetry
  OnEveryRecomposition
~~~

Một **FeedbackIntent** chưa chắc dẫn đến rung: policy có thể bỏ qua vì không có haptic hardware, người dùng không muốn, app background, biến cố lặp hoặc một native control đã phát haptic sẵn.

### 5.2. Bốn thành phần

~~~mermaid
flowchart TD
    UI["UI gesture / domain result"] --> SEM["Semantic event + eventID"]
    SEM --> POLICY["Feedback policy: phù hợp? trùng? đang hiện?"]
    POLICY -->|Haptic| PORT["FeedbackEngine"]
    POLICY -->|No feedback| STATE["Visual + accessible state vẫn cập nhật"]
    PORT --> AND["Android adapter"]
    PORT --> IOS["iOS adapter"]
    AND --> OS["Android system haptics"]
    IOS --> APPLE["UIKit / SwiftUI / Core Haptics"]
    OS --> STATE
    APPLE --> STATE
~~~

Tách như vậy giúp:

1. **Domain** chỉ báo “Save OP-102-4 commit”, không biết cường độ rung.
2. **Presentation** quyết định feedback có thích hợp với màn hình đang hiện không.
3. **Adapter** dùng system API của platform, không tạo giả định thiết bị luôn có phần cứng.
4. **Test** kiểm intent/eventID và số lần gọi fake engine mà không cần đo rung vật lý.
5. **Accessibility** không phụ thuộc adapter trả được kết quả haptic.

### 5.3. Event ID và operation ID là hai loại identity

- **operationID:** nhận diện thao tác nghiệp vụ (ví dụ OP-102-4) qua retry và process restoration.
- **feedbackEventID:** nhận diện một lần **đưa kết quả đến người dùng trong phiên tương tác**.
- **itemID/targetID:** nhận diện lựa chọn hoặc snap target, không nhất thiết là sự kiện duy nhất.
- **UI instance/sessionID:** giúp tránh phát lại khi màn hình/view collector restart.

Không dùng eventID lưu trong DB rồi tự động phát lại haptic cho mọi lần mở app. Một bản ghi SyncCompleted trong outbox không có nghĩa phải rung mỗi khi UI khởi động.

### 5.4. Những câu hỏi review quan trọng

- Tín hiệu này dựa **user action** hay **database callback**?
- Nó xảy ra **trước hay sau** commit?
- Có thể bị gửi nhiều lần do double tap, retry hoặc lifecycle không?
- Native control có **haptic tự động** rồi không?
- Nếu OS không phát rung, user có vẫn hiểu kết quả qua text/semantics không?
- Nếu app ở background, có nên thông báo bằng OS notification thay vì actuator UI?
- Có lộ privacy/secret qua nhịp rung khác nhau không?

## 6. Android: ưu tiên View.performHapticFeedback và ngữ nghĩa hệ thống

Trên Android, **View.performHapticFeedback** là đường đơn giản để yêu cầu **system haptic feedback** cho một tương tác đã được nhận, thay vì tự định nghĩa millisecond và amplitude. Các hằng trong **HapticFeedbackConstants** diễn đạt loại hành vi; thiết bị/OS quyết định cách thực hiện theo khả năng và preference.

### 6.1. Ví dụ một long press tự quản lý

~~~kotlin
import android.view.HapticFeedbackConstants
import android.view.View

fun onNoteLongPressAccepted(
    anchor: View,
    showActions: () -> Unit,
) {
    // Giả định callback này chỉ gọi sau khi gesture được công nhận
    // và widget chưa tự phát haptic cho cùng hành động.
    anchor.performHapticFeedback(
        HapticFeedbackConstants.LONG_PRESS
    )
    showActions()
}
~~~

Ở những control hệ thống hoặc AndroidX đã tự có long-press haptic, **không thêm một lần nữa**. Mã chỉ phù hợp khi app **tự xử lý gesture** và cần bổ sung phản hồi đúng lúc nhận long press.

### 6.2. Định nghĩa loại theo ý nghĩa, không theo thời lượng

| HapticFeedbackConstants | Ngữ cảnh minh họa | Lưu ý |
|---|---|---|
| **LONG_PRESS** | Long press được công nhận | Nên tránh double feedback nếu widget đã tạo |
| **VIRTUAL_KEY** | Phản hồi của phím ảo trong một control phù hợp | Không đồng nghĩa thành công nghiệp vụ |
| **KEYBOARD_TAP** | Key press theo policy nền tảng | Đừng áp cho mọi ký tự trong editor nếu keyboard đã phản hồi |
| **CLOCK_TICK** | Nấc lựa chọn kiểu dial/tick khi được hỗ trợ | Không phát mỗi frame |
| **CONFIRM / REJECT** | Tín hiệu xác nhận hoặc từ chối trên phiên bản có hỗ trợ | Kiểm API level; không thay thông báo nghiệp vụ |

Danh sách này **không phải danh sách constants có mặt ở mọi API level**. Có loại mới ở Android mới; khi dùng một constant theo SDK mới, kiểm version và thiết bị, sử dụng fallback semantic có sẵn. **Tên constant không bảo đảm mọi OEM tạo cùng mẫu vật lý**.

### 6.3. Kiểm trạng thái không dựa vào tiếng rung

~~~kotlin
val performed: Boolean = view.performHapticFeedback(
    HapticFeedbackConstants.LONG_PRESS
)

// Boolean chỉ nói về việc hệ thống có xử lý yêu cầu
// theo contract API tại thời điểm đó.
// Không dùng performed để quyết định Save đã commit.
~~~

Một lần gọi có thể không tạo cảm giác vì phần cứng/setting/policy. Dù trả true, không thể suy user đã cảm nhận được rung; dù false, nghiệp vụ long press vẫn có thể hợp lệ. Không biến haptic thành điều kiện cần để mở menu.

### 6.4. Tôn trọng global haptic feedback setting

Android có các thiết lập system haptic feedback tùy phiên bản/OEM. Các overload/flags haptic cũ có thể cung cấp cách yêu cầu bỏ qua setting, nhưng **không dùng flag bỏ qua sở thích toàn hệ thống để tăng “engagement”**. Nếu ứng dụng có lựa chọn riêng “Phản hồi xúc giác”, giá trị đó chỉ bổ sung chính sách của app; **không cưỡng ép rung khi system không cho phép**.

### 6.5. View lifecycle và callback trùng

- Gắn listener một lần theo owner của View; không đăng ký lại trong mỗi lần onResume mà không cleanup.
- Long press chỉ phát haptic khi gesture thành công, không phải khi ACTION_DOWN hay ACTION_MOVE liên tục.
- Khi Fragment view đã bị hủy, callback không được giữ binding cũ.
- Khi user quay lại màn hình, không replay haptic chỉ vì ViewModel phát lại current UiState.
- Nếu long press mở context menu tự có haptic của hệ thống, không đắp thêm một rung bằng Vibrator.

## 7. Jetpack Compose: LocalHapticFeedback

Trong Compose, **LocalHapticFeedback.current** cung cấp abstraction cho haptic feedback của platform. **HapticFeedbackType** diễn đạt loại hiệu ứng hỗ trợ trong thư viện Compose/OS đang dùng. Dùng abstraction này cho tương tác Composable thay vì truyền Context rồi gọi Vibrator mỗi chỗ.

### 7.1. Gesture long press được nhận

~~~kotlin
import androidx.compose.foundation.gestures.detectTapGestures
import androidx.compose.foundation.layout.Box
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.hapticfeedback.HapticFeedbackType
import androidx.compose.ui.input.pointer.pointerInput
import androidx.compose.ui.platform.LocalHapticFeedback

@Composable
fun NoteLongPressArea(
    noteId: String,
    onShowActions: () -> Unit,
) {
    val haptics = LocalHapticFeedback.current

    Box(
        modifier = Modifier.pointerInput(noteId) {
            detectTapGestures(
                onLongPress = {
                    // Callback chỉ gọi sau khi long press được nhận.
                    haptics.performHapticFeedback(
                        HapticFeedbackType.LongPress
                    )
                    onShowActions()
                },
            )
        }
    ) {
        Text("Giữ để mở thao tác")
    }
}
~~~

Ví dụ minh họa cách **gắn haptic vào nhận gesture**, chưa là control hoàn chỉnh về accessibility và click/keyboard navigation. Trong sản phẩm, cân nhắc **combinedClickable** hoặc các control có semantics/focus phù hợp, và **đừng thêm haptic thủ công** nếu modifier/control đã phát một lần. Cung cấp nút menu có nhãn rõ cho người không thể long press.

### 7.2. Tại sao không rung trong Composable body?

~~~kotlin
@Composable
fun IncorrectScreen(isSaved: Boolean) {
    val haptics = LocalHapticFeedback.current

    if (isSaved) {
        // SAI: thân Composable có thể chạy khi recompose.
        // haptics.performHapticFeedback(HapticFeedbackType.LongPress)
    }
}
~~~

**Composable body là mô tả UI, không phải sự kiện “lưu vừa xong”**. Recomposition có thể xảy ra vì theme, state, window size hoặc screen restoration. Nếu rung trong body, số lượng phản hồi có thể phụ thuộc framework render chứ không phụ thuộc user action.

### 7.3. Ví dụ feedback chỉ khi đổi snap target

~~~kotlin
interface SnapTargetObserver {
    fun onTargetChanged(targetId: String?)
}

class SnapHapticPolicy(
    private val onSnap: () -> Unit,
) : SnapTargetObserver {
    private var previousTargetId: String? = null

    override fun onTargetChanged(targetId: String?) {
        if (targetId != null && targetId != previousTargetId) {
            onSnap()
        }
        previousTargetId = targetId
    }
}
~~~

Tầng gesture tạo ra **target ID** khi object đi qua vùng snap. Chỉ khi target thay đổi mới gọi onSnap. **Không gọi onSnap ở mỗi pixel drag**; với 60–120 frame/giây, một thao tác kéo có thể phát hàng trăm lần nếu không có policy. Khi thả object, đối soát **DropCommitted** riêng với trạng thái data, không phát “thành công” nếu reorder commit thất bại.

### 7.4. API haptic của Compose không hứa phản hồi giống trên mọi phiên bản

Các **HapticFeedbackType** mới có thể được bổ sung theo phiên bản Compose. Chỉ dùng loại có trong dependencies và target bạn build. Nếu cần một hiệu ứng chưa có trong Compose abstraction, có thể điều khiển Android View hoặc dùng Vibrator theo chính sách, nhưng nên giữ **semantic fallback** và test trên phần cứng thật.

### 7.5. Cách tránh haptic bị phát lại do StateFlow

Giả sử StateFlow có **SaveState.Success(opID)**. Không nên biến mọi lần collect Success thành feedback:

~~~text
T0. Save OP-102-4 commit.
T1. StateFlow.value = Success(OP-102-4).
T2. Compose lần đầu collect -> rung một lần.
T3. App background -> collector dừng.
T4. App foreground -> collector nhận lại Success(OP-102-4).
T5. Nếu mỗi emission đều rung -> feedback trùng.
~~~

Giải pháp: **phát haptic trong handler nhận kết quả save được xác nhận**, khi UI còn foreground và event chưa được phản hồi; hoặc dùng **effect event có identity/ack** và owner rõ. StateFlow chỉ phản ánh current state; một UI collector không nên tự suy ra “mỗi giá trị Success được đọc là Save mới”.

## 8. Android Views: tương tác và sound/visual system feedback

Với Android Views, system controls có thể tự tạo trạng thái pressed, ripple, accessibility feedback hoặc click sound theo cấu hình. Đừng thêm haptic vào mọi callback chỉ để “có cảm giác native”.

### 8.1. Thứ tự xử lý một thao tác

~~~text
User long press / drag recognized
   -> Widget xử lý state (pressed/selected)
   -> Nếu thiếu haptic hệ thống và đáng dùng:
      performHapticFeedback(LONG_PRESS)
   -> Mở menu hoặc chuyển snap target
   -> Accessibility state có tên/role phù hợp
~~~

Tương tự, nút click thường có phản hồi visual system mặc định. Một âm click có thể do control/playSoundEffect tạo, nhưng nếu theme/widget đã làm, **không phát chồng**.

### 8.2. SoundEffectConstants khi có lý do

Android View có **playSoundEffect** cho một số hiệu ứng âm thanh của system UI. Ví dụ:

~~~kotlin
import android.view.SoundEffectConstants
import android.view.View

fun playSystemClickWhenAppropriate(view: View) {
    // Chỉ cho custom control không tự có click feedback.
    view.playSoundEffect(SoundEffectConstants.CLICK)
}
~~~

Không gọi cùng lúc trên từng frame/drag, không thêm âm click để thay thế haptic khi user tắt rung và không bắt buộc bật âm để dùng tính năng. Tôn trọng thiết lập sound effects và accessibility của hệ điều hành.

### 8.3. Trạng thái semantic quan trọng hơn actuator

Một trường “Lưu thất bại” cần **thông báo có chữ**, vị trí retry và accessibility semantics. Haptic lỗi không thể thay cho text, nhất là trong tình huống người dùng không cảm thấy rung hoặc đang dùng một thiết bị không có actuator.

## 9. Android Vibrator và VibratorManager: khi cần phát rung trực tiếp

**Vibrator/VibratorManager** cung cấp quyền điều khiển rung ở cấp thấp hơn. Chỉ nên dùng khi một trải nghiệm thực sự cần pattern đặc thù không thể biểu diễn qua system-defined haptics thông thường. Điện thoại có thể có một hoặc nhiều vibrator, hoặc không có; mức support amplitude/frequency/composition có thể khác.

### 9.1. Khai báo permission cho rung trực tiếp

~~~xml
<uses-permission
    android:name="android.permission.VIBRATE" />
~~~

**VIBRATE** là permission Android cho các lời gọi rung trực tiếp ở những API tương ứng; đây không phải kiểu runtime dialog giống CAMERA. Quyền khai báo không bảo đảm thiết bị có vibrator hoặc haptic được OS phát. **View.performHapticFeedback và Compose system haptics** dùng đường feedback của View/platform; đừng thêm VIBRATE chỉ vì muốn gọi haptic semantic thông thường nếu API bạn dùng không yêu cầu.

### 9.2. Capability check và VibrationEffect có sẵn

~~~kotlin
import android.content.Context
import android.os.Build
import android.os.VibrationEffect
import android.os.Vibrator
import android.os.VibratorManager

fun playOptionalPredefinedClick(
    context: Context,
): Boolean {
    // EFFECT_CLICK / createPredefined cần API phù hợp.
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.Q) {
        return false
    }

    val vibrator: Vibrator = if (
        Build.VERSION.SDK_INT >= Build.VERSION_CODES.S
    ) {
        context.getSystemService(VibratorManager::class.java)
            ?.defaultVibrator ?: return false
    } else {
        @Suppress("DEPRECATION")
        (context.getSystemService(Context.VIBRATOR_SERVICE)
            as? Vibrator) ?: return false
    }

    if (!vibrator.hasVibrator()) return false

    vibrator.vibrate(
        VibrationEffect.createPredefined(
            VibrationEffect.EFFECT_CLICK
        )
    )
    return true
}
~~~

**Điều kiện:** manifest có VIBRATE và đường API/OS tương thích. Boolean ở ví dụ chỉ nói app **đã thử gửi lệnh** khi có vibrator, không chứng minh người dùng cảm thấy rung hoặc system policy đã thực sự xuất tín hiệu. Đừng dùng hàm này cho mọi press khi View feedback đã đủ.

### 9.3. Predefined effect so với custom waveform

| Cách | Ưu điểm | Rủi ro |
|---|---|---|
| **View.performHapticFeedback** | Semantics gắn với control, để OS/OEM lựa chọn | Kết quả khác nhau; cần tránh double |
| **Compose LocalHapticFeedback** | Tích hợp Compose, dễ giữ code UI sạch | Loại feedback tùy version/implementation |
| **VibrationEffect.createPredefined** | Hiệu ứng chuẩn nền tảng khi hỗ trợ | Có fallback/khả năng khác nhau theo OS/hardware |
| **createOneShot / waveform / composition** | Điều chỉnh tín hiệu theo ứng dụng | Dễ quá dài, tốn pin, không nhất quán, phải kiểm support |
| **Notification channel vibration** | Phù hợp thông báo khi ngoài UI | Do OS/user quản lý; không tùy ý override |

Với custom waveform, không mặc định thiết bị hỗ trợ amplitude control hoặc mọi predefined effect. Một số API có methods kiểm capability; fallback cần thử trên thiết bị thật. Đừng vẽ waveform bằng hàng trăm xung cho những interaction đơn giản như chọn list item.

### 9.4. Tôn trọng lựa chọn không rung

Không tăng amplitude, loop pattern hoặc buộc rung chỉ vì người dùng **không cảm được effect** trên một thiết bị. Kiểm cấu hình app và các thiết lập system có liên quan; nếu API chịu hệ thống quản lý, **không cố bypass**. Một người dùng có thể tắt haptics vì nhu cầu cảm giác, sức khỏe hoặc môi trường công việc.

### 9.5. Quyền sensor là hướng dữ liệu khác với rung

Camera, accelerometer, gyroscope, microphone là nguồn **đầu vào**; vibrator/haptic engine là **đầu ra**. Không xin sensor permissions chỉ để phát haptic. Nếu gesture dựa vào motion sensor, cần kiểm riêng quyền/availability/privacy của sensor đó, nhưng **haptic không cho phép bỏ qua kiểm sensor**.

## 10. Android notifications và phản hồi khi app không hiển thị

Notification rung là trách nhiệm của **notification system**. Không dùng direct Vibrator để giả lập một notification bị user tắt.

### 10.1. Notification channels và quyền gửi thông báo

Trên Android 8/API 26 trở lên, các notification liên quan tới **channel** mà người dùng có thể kiểm soát importance/sound/vibration tùy OS. Trên Android 13/API 33 trở lên, đa số notifications thuộc phạm vi permission cần xử lý **POST_NOTIFICATIONS** runtime và ngoại lệ theo quy định. Nếu user từ chối, app vẫn có thể lưu/sync dữ liệu mà không có thông báo.

~~~kotlin
import android.app.NotificationChannel
import android.app.NotificationManager
import android.content.Context
import android.os.Build

fun createSyncNotificationChannel(context: Context) {
    if (Build.VERSION.SDK_INT < Build.VERSION_CODES.O) {
        return
    }

    val manager = context.getSystemService(
        NotificationManager::class.java
    ) ?: return

    val channel = NotificationChannel(
        "sync_updates",
        "Trạng thái đồng bộ",
        NotificationManager.IMPORTANCE_DEFAULT
    )

    // Hành vi ban đầu; người dùng có thể thay đổi channel settings.
    channel.enableVibration(true)
    manager.createNotificationChannel(channel)
}
~~~

**Lưu ý:** nếu notification chỉ là thông tin phụ, có thể thiết kế channel **không rung theo mặc định**; ví dụ enableVibration ở đây minh họa cách hệ thống cấu hình channel. Nhiều thuộc tính notification channel **không thể thay đổi từ app sau khi tạo** theo cách ghi đè preference của user. Kiểm yêu cầu SDK và product UX trước khi kích hoạt rung thông báo, không đổi channel ID chỉ để ép lại thiết lập.

### 10.2. Không rung vô cớ khi worker cập nhật DB

~~~text
T0. User lưu phiếu, local commit thành công.
T1. App chuyển background.
T2. Worker retry upload 3 lần.
T3. Server ACK ở lần cuối.
T4. Worker ghi DB synced.

Không nên:
  rung trực tiếp ở T2 mỗi retry hoặc T4 bất chấp user preference.

Nên:
  lưu trạng thái synced trong DB,
  có thể thông báo qua OS nếu user bật nhắc nhở,
  màn hình hiển thị synced khi user quay lại.
~~~

Một thao tác **background worker** có thể bị hệ điều hành tạm hoãn; haptic không giúp chứng minh worker đã hoàn thành. Notification phải dựa trên kết quả thực, không chỉ việc enqueue job.

### 10.3. DND/Focus và notification permissions

Do Not Disturb/Focus, channel importance, settings toàn hệ thống và quyền thông báo ảnh hưởng việc user có nhận âm/rung không. **Không hứa một rung cảnh báo chắc chắn sẽ đến**; với cảnh báo an toàn quan trọng cần kênh nghiệp vụ và thiết kế an toàn có tính dự phòng, không lấy haptic như kênh duy nhất.

### 10.4. Tránh “đánh thức” người dùng bằng vòng lặp rung

Ứng dụng sổ tay không nên phát rung kéo dài chỉ vì backend chưa online. Nếu cần báo lỗi, thông báo nên có ngữ cảnh, trạng thái Retry và tùy chọn người dùng; mỗi lần network backoff không phải một lý do rung.

## 11. Android: những tình huống lifecycle và gesture cần chú ý

| Tình huống | Rủi ro haptic | Thiết kế phù hợp |
|---|---|---|
| Compose recomposition | Phát lại khi isSuccess vẫn true | Phản hồi trong action/effect event one-shot có owner |
| Flow collector STARTED→STOPPED→STARTED | StateFlow replay Success | Không coi state snapshot như event mới |
| Fragment onDestroyView | Callback giữ View cũ | Gỡ listener theo viewLifecycleOwner |
| Long press lặp sau rotation | Mở menu/rung hai lần | Gesture/owner rõ, eventID nếu cần |
| Drag 120 fps | Rung mỗi onDrag delta | Emit khi snap target đổi, rate limit |
| Double tap Save | Hai confirmation dù chỉ một commit | Unique operation ID; feedback sau kết quả |
| Permission dialog lên trên | Haptic bừa khi Activity bị pause | Không phát khi màn hình không active |
| Background sync ACK | Rung không mong đợi ngoài UI | DB cập nhật, notification theo OS/user settings |
| Thiết bị thiếu vibrator | Không có haptic vật lý | Visual/audio/accessibility path vẫn đầy đủ |
| OEM custom haptic | Lệch cường độ/nhịp | Test semantics, không hardcode “ai cũng cảm giống” |

**Tóm tắt Android:** ưu tiên control/native semantic haptics; dùng Vibrator chỉ khi thật sự có thiết kế custom cần kiểm hardware và policy; quản lý notification ở channel thay vì bypass sở thích OS; kiểm event source để không nhân phản hồi trong lifecycle/recomposition.

## 12. iOS: ba nhóm UIKit feedback generator

UIKit cung cấp các lớp **UIFeedbackGenerator** phù hợp với các thao tác giao diện thường gặp. Đa số ứng dụng nghiệp vụ nên thử các generator này trước khi dùng Core Haptics, bởi hệ điều hành có thể điều chỉnh phản hồi theo phần cứng và hoàn cảnh.

### 12.1. UISelectionFeedbackGenerator

Dùng cho **thay đổi selection** có ý nghĩa, ví dụ khi kéo một thanh chọn qua nấc, không phải mọi pixel.

~~~swift
import UIKit

final class NotePrioritySelector {
    private let selectionFeedback =
        UISelectionFeedbackGenerator()

    private var selectedPriority: Int?

    func didSelectPriority(_ newValue: Int) {
        guard newValue != selectedPriority else { return }

        selectedPriority = newValue
        selectionFeedback.selectionChanged()

        // Cập nhật UI/accessible value ở control thật.
    }
}
~~~

Nếu native UIPicker/UISegmentedControl hoặc control khác **đã có feedback tự nhiên**, không thêm một lần thủ công. Việc thay đổi selection bằng code do restore state có thể **không cần rung** dù selectedPriority khác.

### 12.2. UIImpactFeedbackGenerator

Thích hợp với cảm giác **tiếp xúc/va chạm nhẹ** của một tương tác, ví dụ thả item vào vùng snap. Có thể chọn các style phù hợp với ngữ nghĩa/tính năng và OS; một số phiên bản hỗ trợ thêm các biến thể và tham số. Không gán chính xác style với số Newton hoặc lực vật lý.

~~~swift
import UIKit

final class NoteDropFeedback {
    private let impact = UIImpactFeedbackGenerator(
        style: .light
    )

    func userIsApproachingDropTarget() {
        // Hint ngắn trước tương tác dự đoán được,
        // không gọi prepare cho mọi frame.
        impact.prepare()
    }

    func didCommitDropIntoTarget() {
        impact.impactOccurred()
    }
}
~~~

**prepare()** báo cho hệ thống rằng feedback có khả năng xảy ra sớm, hữu ích trong một số trường hợp để giảm độ trễ; nó **không bảo đảm** rung sẽ có hoặc rút độ trễ bằng 0. Không giữ một vòng lặp gọi prepare trong khi user cuộn liên tục. Nếu drop bị từ chối, không phát impact như thể đã chạm đích hợp lệ.

### 12.3. UINotificationFeedbackGenerator

Dùng cho các **outcome** có tính success/warning/error khi người dùng đang tương tác:

~~~swift
import UIKit

final class NoteOutcomeFeedback {
    private let notifier = UINotificationFeedbackGenerator()

    func localSaveDidCommit() {
        notifier.notificationOccurred(.success)
    }

    func userActionWasRejected() {
        notifier.notificationOccurred(.warning)
    }

    func localSaveDidFail() {
        notifier.notificationOccurred(.error)
    }
}
~~~

Từ **notification** trong tên generator này không đồng nghĩa nó gửi push notification hoặc kích hoạt OS notification channel. Đây vẫn là **UI feedback tại thời điểm ứng dụng hoạt động**. Nếu một transaction đã được xác nhận khi app đang ở background, không tự đánh thức màn hình để gọi generator.

### 12.4. Không phát “success” trước khi biết kết quả

~~~text
Sai:
  onSaveButtonTapped -> notificationOccurred(.success)
  -> await database.save()
  -> database trả lỗi storage full

Đúng:
  onSaveButtonTapped -> UI hiển thị Saving
  -> await database.save()
  -> commit thành công
  -> state = SavedLocally
  -> nếu foreground và user đang chờ: notificationOccurred(.success)
~~~

Khi dữ liệu đã tồn tại trong DB nhưng một màn hình mới chỉ tải lại, việc render **SavedLocally** không là một outcome mới để phát feedback. Đây là cùng bài toán replay/duplicate như StateFlow Android.

### 12.5. Generator có trả kết quả haptic thành công không?

API generator thường không cung cấp kết quả **người dùng đã cảm thấy rung**. iPhone/iPad, thiết lập system, trạng thái runtime và phần cứng có thể dẫn tới không phát tín hiệu. **Business flow không được phụ thuộc khả năng rung.** Không tự tăng cường độ hoặc lặp nhiều lần khi không thấy “ack” từ hardware.

## 13. SwiftUI sensoryFeedback: kích hoạt bằng thay đổi có ý nghĩa

Với những phiên bản SwiftUI có hỗ trợ (ví dụ **iOS 17 trở lên**), modifier **sensoryFeedback** giúp biểu đạt feedback gắn với thay đổi giá trị của View. Cách này tự nhiên hơn việc gọi UIKit generator từ thân **View.body**, nhưng có một bẫy quan trọng: **mỗi lần trigger thay đổi có thể phát**, kể cả thay đổi không đại diện cho một kết quả nghiệp vụ mới.

### 13.1. Trigger theo số lần save đã commit

~~~swift
import SwiftUI

@available(iOS 17.0, *)
struct SaveNoteControl: View {
    let commitLocalSave: () async throws -> Void

    @State private var isSaving = false
    @State private var successfulCommits = 0
    @State private var failedAttempts = 0
    @State private var statusText = ""

    var body: some View {
        VStack(alignment: .leading) {
            Button(isSaving ? "Đang lưu..." : "Lưu") {
                guard !isSaving else { return }
                isSaving = true
                statusText = "Đang lưu..."

                Task {
                    defer { isSaving = false }

                    do {
                        try await commitLocalSave()
                        statusText = "Đã lưu trên thiết bị"
                        successfulCommits += 1
                    } catch {
                        statusText = "Không thể lưu ghi chú"
                        failedAttempts += 1
                    }
                }
            }
            .disabled(isSaving)

            Text(statusText)
        }
        .sensoryFeedback(.success, trigger: successfulCommits)
        .sensoryFeedback(.error, trigger: failedAttempts)
    }
}
~~~

**Điều kiện:** ở đây **commitLocalSave()** phải chỉ return thành công khi đã có kết quả commit theo contract repository; phải phân loại cancellation và lỗi nghiệp vụ trong bản production. **Task do Button tạo không phải durable background work**: nếu app bị kill trước commit thì cần recovery policy ở repository, không hứa dữ liệu đã lưu. Code tập trung vào binding một outcome **đã xác nhận** với trigger, không phải dự án hoàn chỉnh.

### 13.2. Vì sao không dùng isSaved làm trigger tùy tiện?

~~~text
isSaved = false -> true    sau commit: có thể nên phát.
isSaved = true -> false    khi bắt đầu sửa: không nên phát success.
isSaved = false -> true    sau UI restore từ cache: không phải Save mới.
~~~

Nếu gắn sensoryFeedback(.success, trigger: isSaved) mà không kiểm transition hoặc event source, app có thể rung cả lúc chuyển từ true về false hay khi state được dựng lại, tùy overload và điều kiện. **Bộ đếm xác nhận commit** hoặc event identity do presentation owner quản lý giúp diễn đạt “có một kết quả mới” rõ hơn. Nhưng một bộ đếm cũng có thể bị tăng lại do retry/hai callback; cần bảo vệ ở coordinator.

### 13.3. Selection trigger

~~~swift
import SwiftUI

@available(iOS 17.0, *)
struct PriorityPickerView: View {
    @State private var priority = 1

    var body: some View {
        Picker("Mức ưu tiên", selection: $priority) {
            Text("Thấp").tag(1)
            Text("Vừa").tag(2)
            Text("Cao").tag(3)
        }
        .pickerStyle(.segmented)
        .sensoryFeedback(.selection, trigger: priority)
    }
}
~~~

**Cẩn thận:** native Picker/control có thể đã phát haptic theo hệ thống. Test trên thiết bị thật để tránh **double feedback**. Ngoài ra, thay đổi selection do **restore/remote update** chưa chắc là hành động người dùng và có thể không nên rung. Modifier cũng hỗ trợ những cách điều kiện hóa trigger trên bản framework phù hợp; chọn overload kiểm được ở deployment target.

### 13.4. SwiftUI View identity và trigger không phải event log

Khi View bị thay identity, State/Task có thể được tạo lại theo quy tắc SwiftUI. Nếu một status business được đọc lại từ Core Data/SQLite, không tự xem đó là một **lần user vừa Save mới**. Đặt feedback tại nơi **kết quả mới được tạo cho tương tác hiện tại**, không trong property observer chạy mỗi lần dựng model.

### 13.5. Hỗ trợ iOS thấp hơn

Nếu deployment target thấp hơn version hỗ trợ sensoryFeedback, dùng **UIKit feedback generators** từ một adapter do UI owner giữ, hoặc bảo vệ availability khi build. **Không dùng API mới mà bỏ qua availability guard** chỉ vì code chạy được trên simulator iOS mới. Bảo đảm cả đường iOS cũ vẫn có visual/accessible feedback dù không rung.

## 14. Core Haptics: khi system feedback không đủ

**Core Haptics** phù hợp khi trải nghiệm cần một mẫu xúc giác có cấu trúc/âm-xúc giác phức tạp, ví dụ một công cụ trực quan có trạng thái vật lý liên tục hoặc gameplay. Một ứng dụng sổ tay thông thường **không cần Core Haptics chỉ để xác nhận Save**. Nên ưu tiên UIKit/SwiftUI semantic feedback nếu đủ.

### 14.1. Khái niệm chính

| Khái niệm | Ý nghĩa |
|---|---|
| **CHHapticEngine** | Quản lý engine playback và sự kiện liên quan |
| **CHHapticPattern** | Mô tả chuỗi haptic/audio events theo thời gian |
| **CHHapticEvent** | Transient hoặc continuous haptic event tùy pattern |
| **Intensity** | Tham số cường độ tương đối trong phạm vi API |
| **Sharpness** | Đặc tính cảm nhận của haptic, không phải độ chính xác GPS/sensor |
| **CHHapticPatternPlayer** | Player được tạo từ pattern và chạy trên engine |
| **capabilitiesForHardware** | Kiểm khả năng phần cứng hỗ trợ haptics |

### 14.2. Một pulse minh họa, chỉ dùng khi có lý do

~~~swift
import CoreHaptics
import Foundation

final class OnePulseHapticPlayer {
    private var engine: CHHapticEngine?

    init() throws {
        guard CHHapticEngine.capabilitiesForHardware()
            .supportsHaptics else {
            return
        }

        engine = try CHHapticEngine()
    }

    func play() throws {
        guard let engine else {
            // Không hỗ trợ: app vẫn hoạt động bình thường.
            return
        }

        try engine.start()

        let pulse = CHHapticEvent(
            eventType: .hapticTransient,
            parameters: [
                CHHapticEventParameter(
                    parameterID: .hapticIntensity,
                    value: 0.35
                ),
                CHHapticEventParameter(
                    parameterID: .hapticSharpness,
                    value: 0.4
                )
            ],
            relativeTime: 0
        )

        let pattern = try CHHapticPattern(
            events: [pulse],
            parameters: []
        )

        let player = try engine.makePlayer(
            with: pattern
        )
        try player.start(atTime: CHHapticTimeImmediate)
    }
}
~~~

Đây là **khung học tập**; production cần thiết kế **engine owner, resetHandler/stoppedHandler, interruption, audio session nếu có, foreground policy, error handling và cleanup**. Không tạo **một engine mới cho mỗi frame**. Nếu engine không thể khởi động khi app bị gián đoạn hoặc thiết bị không hỗ trợ, **không chuyển lỗi haptic thành lỗi Save**.

### 14.3. Vòng đời Core Haptics engine

~~~text
Foreground, user vào một tương tác custom được phép:
  kiểm capability -> start/reuse engine -> play pattern

Ứng dụng bị gián đoạn hoặc engine stop/reset:
  nhận callback -> cập nhật engine state
  -> chỉ restart khi còn cần và được phép

User rời tương tác:
  stop/release tài nguyên theo thiết kế
  -> không giữ pattern loop chạy vô hạn

Thiết bị không hỗ trợ:
  không tạo engine
  -> visual/accessibility states vẫn đủ
~~~

Core Haptics engine có callbacks và handling riêng cho reset/interruption; không dựa vào việc giữ một reference local và hy vọng engine luôn chạy được. Trong một app sổ tay với thao tác kéo-thả nhẹ, custom pattern phức tạp có thể không đáng chi phí thiết kế/test.

### 14.4. Không mặc định có Taptic Engine trên mọi thiết bị Apple

Các model iPhone/iPad và thiết bị Apple khác nhau về haptic capabilities. **CHHapticEngine.capabilitiesForHardware().supportsHaptics** giúp kiểm feature ở cấp phần cứng, nhưng không bảo đảm mỗi lần playback đều cảm nhận được: có thiết lập và hoàn cảnh runtime liên quan. Simulator có thể cho API chạy mà **không tạo xúc giác vật lý**; cần test trên thiết bị thật.

### 14.5. Tùy chỉnh cường độ không thay semantic feedback

Việc chọn intensity=0.35 trong ví dụ chỉ là **giá trị minh họa**, không phải mức “an toàn/chuẩn” được chứng nhận. Không dùng cường độ cao để ép user chú ý một thông báo. Nếu cần custom profile theo accessibility/thiết lập sản phẩm, kiểm cùng UX/design, hardware testing và policy OS, và vẫn có đường không rung.

## 15. UIKit, SwiftUI và phản hồi của native controls

Một số interaction iOS đã có feedback trong OS hoặc widget. Cần hỏi **“control này có tự cung cấp feedback chưa?”** trước khi thêm generator hay sensoryFeedback.

| Ngữ cảnh | Chiến lược |
|---|---|
| Picker/selection hệ thống | Ưu tiên feedback native đã có |
| Nút Save trong app | Thông báo rõ sau commit; haptic success là phụ |
| Drag/drop custom | Một impact/selection khi target thật sự đổi/được chấp nhận |
| Context menu | Kiểm system gesture đã phát haptic chưa |
| Keyboard text input | Để keyboard/user settings quản lý, không phát lại từng ký tự |
| Alert lỗi mạng nền | Trạng thái trong UI hoặc notification do OS quản lý |
| Sinh ảnh hoặc preview | Có progress, không rung theo từng chunk |
| Đang dùng VoiceOver | Bảo đảm label/status/focus đúng, haptic không gây spam |

### 15.1. Accessibility announcement trên iOS

UIKit có API thông báo accessibility status, ví dụ:

~~~swift
import UIKit

func announceSavedToAccessibility() {
    UIAccessibility.post(
        notification: .announcement,
        argument: "Đã lưu ghi chú trên thiết bị"
    )
}
~~~

Đây là **minh họa**; không gọi announcement quá thường xuyên khi người dùng đang nghe VoiceOver, và không phát đồng thời nhiều announcement trùng với status đã được control/VoiceOver xử lý. Trên SwiftUI, ưu tiên semantic text/live status/focus phù hợp; chỉ bổ sung announcement khi có ý nghĩa và đã test.

### 15.2. Sound/vibration settings và Focus

iOS có các thiết lập về âm, haptic, Focus và notifications khác nhau theo thiết bị/OS. **Không suy rằng một công tắc Silent Mode hoặc Reduce Motion trực tiếp tương ứng việc tắt mọi loại haptic**. App nên dùng APIs có semantics và để hệ thống quyết định playback theo policy. Với notification, dùng **UNUserNotificationCenter** và notification settings; không gọi feedback generator để lách lựa chọn Focus.

### 15.3. UIKit feedback generator không phải background scheduler

Một Task chạy trong background không được dùng UIFeedbackGenerator để báo “sync hoàn tất” như một cách thay thế OS notification. Trong một ứng dụng offline-first, trạng thái được ghi vào DB rồi được thể hiện khi user quay lại; nếu có notification, dùng cơ chế OS phù hợp quyền và sở thích user.

## 16. Độ trễ, tần suất và năng lượng: tối ưu thứ người dùng cảm thấy

Haptic chỉ hữu ích khi **đúng thời điểm**. Nếu nhịp đến khi tay đã rời khỏi control, nó có thể gây nhiễu, khó gắn với hành động.

### 16.1. Các loại độ trễ cần phân biệt

~~~text
Gesture bắt đầu
  -> hệ thống công nhận long press
  -> app yêu cầu feedback
  -> OS/hardware tạo rung (nếu có)
  -> người dùng cảm nhận
  -> UI hiển thị hành động tương ứng
~~~

**Không lấy timestamp gọi API làm timestamp người dùng cảm nhận**. Hardware latency phụ thuộc thiết bị và cấu hình. Mục tiêu không phải tối ưu một con số tuyệt đối cho mọi máy, mà kiểm đúng thời điểm tương đối giữa gesture recognition, visual state và haptic.

### 16.2. Rung mỗi frame là một lỗi thiết kế

~~~text
Drag rate giả định: 60 updates/giây.
Gesture kéo 3 giây.
Nếu haptic ở mọi onDrag: 180 yêu cầu.

Nếu chỉ khi qua 4 snap targets:
  4 yêu cầu có ý nghĩa.

Hai số trên chỉ minh họa số callback/target,
không phải giới hạn tần suất do Android/iOS đặt ra.
~~~

Thử nghiệm trên thiết bị thật giúp phát hiện rung bị “rè”, chậm hoặc hầu như không cảm. Mỗi haptic tiêu thụ tài nguyên; spam haptic có thể ảnh hưởng pin, nhiệt và trải nghiệm.

### 16.3. Debounce và semantic dedupe khác nhau

**Debounce theo thời gian** có thể hữu ích để giới hạn một chuỗi callback nhiễu nhưng không nên là bảo vệ duy nhất. Nếu user qua hai snap targets khác nhau hợp lệ trong 200 ms, cooldown cố định có thể bỏ mất tín hiệu quan trọng; nếu cùng một event bị replay sau 2 giây, cooldown lại không bắt trùng. Vì vậy:

1. Ưu tiên **detect thay đổi semantic**: targetId mới, gesture được công nhận, commit eventId mới.
2. Có thể bổ sung **rate guard** cho những gesture tần suất cao theo UX test.
3. Không tự rung lại chỉ vì một error/success state được render.
4. Không tăng cường độ khi OS/user không phản hồi.

### 16.4. Đo UX thay vì chỉ đo số lệnh rung

| Chỉ số | Cách quan sát | Điều cần chú ý |
|---|---|---|
| **Feedback intents/gesture** | Fake adapter/log event loại | Nếu hàng trăm yêu cầu cho một drag có thể là lỗi |
| **Haptics yêu cầu nhưng bị bỏ** | Adapter policy/hardware checks | Không gọi là business failure |
| **Độ trễ tương đối gesture→feedback request** | Tracing trong bản test | Không đồng nghĩa rung vật lý |
| **Tỷ lệ task hoàn thành** | Test người dùng, không ghi dữ liệu nhạy cảm | Haptic có thực sự làm thao tác rõ hơn? |
| **Mức khó chịu/hợp lý** | UX interview, accessibility testing | Mang tính chủ quan, quan trọng như latency |
| **Pin/công việc nền** | Profile công cụ OS theo kịch bản | Tách chi phí haptic khỏi network/video |
| **Trùng feedback do lifecycle** | EventID/owner logs không nhạy cảm | Kiểm số request sau rotation/reopen |

Đừng tạo metrics lưu **nhịp rung của người dùng như một dấu vân tay hành vi** không cần thiết. Chỉ ghi events/tần suất tổng hợp tối thiểu phục vụ chất lượng, tuân thủ privacy của sản phẩm.

## 17. Chọn hệ thống hay custom effect: quyết định có nguyên tắc

Đặt lần lượt các câu hỏi:

1. Có phải một **native control** đã cung cấp phản hồi đúng không? Nếu có, **không thêm**.
2. Đây có phải **selection/long press/snap/success** mà API hệ thống biểu đạt được không? Nếu có, dùng system semantics.
3. Đây có phải **tác vụ dài/ngoài UI** mà user không đang chạm không? Nếu có, thường dùng visual state/OS notification.
4. Người dùng có thể hoàn thành công việc **khi không rung** không? Nếu không, phải sửa UX.
5. Có giá trị thực tế đủ lớn để tự thiết kế waveform/pattern không? Nếu chưa có bằng chứng, **không đầu tư custom haptics**.
6. Có đủ thiết bị thật/OS và ngân sách kiểm thử để xác minh custom pattern không?
7. Có cần tôn trọng user haptic preference, Focus/DND, screen reader, policy công ty không?
8. Có thể làm việc với **một semantic intent map** giữa Android/iOS thay vì copy duration/strength qua hai hệ không?

### 17.1. Bảng trade-off

| Yếu tố | System-defined feedback | Custom hardware pattern |
|---|---|---|
| Hòa nhập với OS | Thường tốt hơn | Tùy thiết kế, cần kiểm nhiều |
| Code và bảo trì | Ít hơn | Nhiều hơn |
| Khả năng điều chỉnh | Có giới hạn | Rộng hơn khi hardware hỗ trợ |
| Tôn trọng settings | OS thường tham gia | Cần kiểm rõ policy |
| Khác biệt OEM/device | Vẫn có | Có thể lớn hơn |
| Testability | Fake semantic adapter, hardware smoke | Cần thêm pattern/lifecycle tests |
| Phù hợp FieldNotes | **Mặc định nên chọn** | Chỉ cho use case chứng minh giá trị |

**Tóm tắt iOS:** dùng UIKit generators cho hệ điều hành cũ hoặc UIKit UI, SwiftUI sensoryFeedback khi deployment target hỗ trợ, và Core Haptics chỉ khi thật sự cần pattern riêng. Cả ba không thay cho accessible status, kết quả transaction hay quyền của người dùng.

## 18. Lifecycle và concurrency: haptic là side effect của một event đúng owner

Ứng dụng di động dùng Flow/StateFlow trên Android và AsyncSequence/Observable state trên iOS để hiển thị trạng thái. Các nguồn này có thể phát lại giá trị khi View được tạo lại, khi foreground trở lại hoặc khi collector subscribe. **Một trạng thái được render lại không nên phát haptic như thể vừa có hành động mới.**

### 18.1. Lỗi trùng do lifecycle

~~~text
T0. User nhấn Save một lần cho OP-102-5.
T1. Repository commit thành công.
T2. ViewModel StateFlow.value = SavedLocally(OP-102-5).
T3. Compose lần đầu collect -> UI render; adapter rung success.
T4. App xuống background, collector dừng.
T5. App quay lại, collector restart.
T6. StateFlow phát current SavedLocally(OP-102-5).
T7. Nếu mỗi emission lại rung: một Save thành hai feedback.
~~~

Trên SwiftUI, lỗi tương tự xuất hiện nếu sensoryFeedback gắn với một property đổi do dựng lại/refresh model, thay vì một commit mới. **Không dùng result snapshot làm event log.**

### 18.2. Một presentation owner cho một tương tác

Một kết quả Save có thể được nhiều nơi quan sát: editor, list screen, snackbar, sync worker. Nếu tất cả cùng phát haptic, user có thể nhận hai hoặc nhiều tín hiệu. Hãy chọn **presentation owner duy nhất cho tương tác đang hiển thị**, các lớp còn lại chỉ cập nhật state/text. Khi không còn UI owner hợp lệ, có thể bỏ qua haptic; **không được bỏ business result hoặc outbox**.

### 18.3. Coordinator với event identity có thể kiểm thử

~~~kotlin
enum class FeedbackKind {
    SELECTED,
    SNAP,
    LONG_PRESS,
    LOCAL_SAVE_OK,
    LOCAL_SAVE_FAILED,
}

data class FeedbackEvent(
    val eventId: String,
    val kind: FeedbackKind,
)

interface FeedbackPort {
    fun play(kind: FeedbackKind)
}

class VisibleFeedbackCoordinator(
    private val port: FeedbackPort,
) {
    private val seenInThisSession = mutableSetOf<String>()
    private var foreground = false

    fun onVisibilityChanged(isVisible: Boolean) {
        foreground = isVisible
    }

    fun offer(event: FeedbackEvent) {
        if (!foreground) return
        if (!seenInThisSession.add(event.eventId)) return
        port.play(event.kind)
    }
}
~~~

**Đây là policy demo**, không phải giải pháp production cho một luồng vô hạn. Tập seenInThisSession phải được **giới hạn/dọn khi phiên UI kết thúc**, eventId không được chứa raw body/định danh người dùng nhạy cảm. Haptic bỏ qua lúc background **không nên phát bù** khi app quay lại; nếu cần thông báo trạng thái, hãy render state/notification do OS quản lý.

### 18.4. Event ID khác cooldown

Nếu người dùng qua **hai snap targets khác nhau** trong 200 ms, cả hai có thể cần tín hiệu. Nếu callback Save **cùng OP-102-5** bị phát lại sau 2 giây, chỉ một feedback là đúng. Ưu tiên **semantic identity** trước, rate guard bổ sung cho gesture quá dày, không dùng một timeout cố định để giả lập deduplication.

### 18.5. Khi rời màn hình lúc Save đang chạy

- Không phát Save success trước commit chỉ vì muốn UI phản hồi nhanh.
- Nếu commit thành công nhưng View đã rời, có thể bỏ qua rung; DB/outbox vẫn phải đúng.
- Nếu transaction chưa commit rồi Task/coroutine bị hủy, **không báo SavedLocally**; nếu outcome không rõ, đọc lại/đối soát operationID.
- Worker đồng bộ sau đó chỉ cập nhật DB; không gọi haptic của View đang bị hủy.
- Khi user mở lại, render trạng thái mới nhưng **không rung lại vì kết quả cũ**.

### 18.6. Session và dữ liệu riêng tư

Khi đăng xuất A rồi vào B, StateFlow/@StateObject có thể còn cached status của A. Một nhịp rung không trực tiếp đọc body nhưng có thể tiết lộ trạng thái thao tác không phù hợp trong môi trường chung. **Dọn UI state theo account scope, hủy callbacks cũ, chặn response cũ và kiểm sessionID trước khi phát outcome feedback**.

## 19. Accessibility: haptic không phải kênh duy nhất

Người dùng có thể không cảm nhận haptic vì hạn chế cảm giác, đeo găng, đặt thiết bị trên giá đỡ, không có phần cứng hoặc đã tắt rung. Haptic cũng có thể gây khó chịu, quá tải cảm giác hoặc mất tập trung.

### 19.1. Quy tắc đa kênh

| Kết quả | Visual/text | Haptic tùy chọn | Accessibility |
|---|---|---|---|
| Save local thành công | “Đã lưu trên thiết bị” | Success nhẹ | Status được đọc khi phù hợp |
| Save thất bại | “Không thể lưu” + nguyên nhân/Retry | Error ngắn khi phù hợp | Lỗi và nút Retry dễ truy cập |
| Item được chọn | Selected state rõ | Selection tick | Selected semantics |
| Kéo tới điểm snap | Target indicator và vị trí | Tick tại ranh giới | Mô tả target và alternative gesture |
| Đồng bộ đang chờ | Pending badge/status | Không cần | Nhãn trạng thái dễ hiểu |
| Cảnh báo quan trọng | Dialog/text/action rõ | Không dùng kênh duy nhất | Label, role, focus phù hợp |

**Không mã hóa lỗi A/B/C chỉ bằng số nhịp rung**. Dù có haptic, user vẫn phải phân biệt được kết quả qua text/semantics.

### 19.2. Alternative cho drag/long press

Một long press + drag yêu cầu phối hợp vận động. Với FieldNotes, cung cấp:

- Nút **Chuyển lên / Chuyển xuống** có nhãn.
- Menu **Đặt tại vị trí…**.
- Accessibility actions trong Compose/Views/SwiftUI khi phù hợp.
- Trạng thái vị trí hiện tại/thay đổi có thể đọc bằng TalkBack/VoiceOver.
- Đường thao tác không bắt buộc cảm được tick qua mỗi snap.

### 19.3. Phân biệt các preference

Hệ thống có những tùy chọn khác nhau cho **haptics, touch feedback, vibration**, âm thanh, notifications, **Reduce Motion** và trợ năng. Không suy một toggle điều khiển tất cả. Dùng system feedback APIs có semantic phù hợp; nếu có custom haptics đáng kể, cân nhắc option giảm/tắt ở mức app, nhưng **không ép rung khi hệ thống/người dùng không muốn**.

### 19.4. Không spam screen reader announcements

Trạng thái mới chỉ nên được thông báo có mục đích; lặp announcement mỗi lần worker retry làm ngắt lời người dùng. Nếu native control đã announce selection, không vừa tự đọc lặp vừa chuyển focus vô lý. Với Save offline, phân biệt **đã lưu trên thiết bị** và **đã đồng bộ lên máy chủ** cho cả người dùng nhìn màn hình lẫn dùng screen reader.

### 19.5. Animation không bù bằng rung mạnh

Haptic có thể đồng bộ với animation snap/drop. Khi user chọn giảm chuyển động, animation phải theo policy hệ điều hành; **không tự tăng cường độ rung để bù**. Kiểm khả năng tiếp cận trên thiết bị có/rút haptic, không chỉ trên simulator.

## 20. Phần cứng, cài đặt và môi trường kiểm thử

### 20.1. Vì sao simulator/emulator chưa đủ?

Emulator và simulator giúp kiểm code path, lifecycle, permission state và assertions với fake feedback port, nhưng **không nhất thiết mô phỏng được xúc giác vật lý**. Không đánh dấu hardware haptic PASS chỉ vì API không throw trên simulator.

### 20.2. Ma trận thiết bị tối thiểu

| Biến thể | Mục đích |
|---|---|
| Android phone có vibrator | Kiểm timing và semantic feedback |
| Android tablet/thiết bị thiếu hardware | Kiểm no-op không crash |
| Android OEM/OS khác | Phát hiện khác biệt feedback/setting |
| iPhone hỗ trợ hiệu ứng được yêu cầu | Kiểm UIKit/SwiftUI/Core Haptics |
| iPad/Apple device không hỗ trợ effect | Kiểm fallback |
| System haptics enabled/disabled | Không override preference |
| TalkBack hoặc VoiceOver active | Text/semantics/alternative gestures |
| Background/low power | Không spam khi app không visible |

Ma trận thật phải phù hợp thiết bị, OS và ngưỡng hỗ trợ của sản phẩm. Không một thiết bị thử nào đại diện cho toàn bộ hardware.

### 20.3. Các chế độ cần chạy

~~~text
H1. System haptics enabled.
H2. System haptics disabled/restricted.
H3. App custom haptics off (nếu có).
H4. Notification channel vibration disabled.
H5. Do Not Disturb / Focus.
H6. Hardware không hỗ trợ.
H7. TalkBack/VoiceOver active.
H8. App background/scene inactive.
~~~

Expected **không phải luôn rung**. Expected là UI/domain vẫn đúng và system policy được tôn trọng. Đếm API requests qua fake/log chỉ là bằng chứng kỹ thuật; mức cảm nhận vật lý cần test thủ công.

### 20.4. Kiểm offline sync tách khỏi actuator

1. Tắt mạng, lưu phiếu; DB commit → SavedLocally, outbox pending.
2. Rời màn hình; không replay haptic vì collector dừng.
3. Worker retry khi có mạng; không rung mỗi lần retry.
4. Server ACK; worker cập nhật DB synced.
5. Quay lại phiếu; UI hiển thị synced, không rung success của Save cũ.
6. Nếu notification bật, OS điều khiển theo permission/settings.
7. Haptic disabled hoặc không có phần cứng **không đổi tính đúng của dữ liệu**.

### 20.5. Haptic không phải kênh cảnh báo an toàn được bảo đảm

Với trường hợp sức khỏe, công nghiệp hoặc khẩn cấp, một hiệu ứng rung UI thông thường **không bảo đảm đến được user**. Thiết kế an toàn phải có redundancy, chính sách cảnh báo và đánh giá riêng; đừng dựa vào haptic đơn lẻ để cam kết thông tin quan trọng được nhận.

## 21. SDK native và giải pháp đa nền tảng: chia sẻ ngữ nghĩa, không chia sẻ độ rung máy móc

Nếu dùng Kotlin Multiplatform, Flutter hay một framework đa nền tảng, phần **semantic event và business result** có thể chia sẻ. Nhưng mỗi hệ điều hành quản lý cảm giác rung, control và notification theo cách riêng. Việc có một plugin “vibrate” không có nghĩa UI sẽ mang lại trải nghiệm native.

### 21.1. Những thứ có thể dùng chung

~~~text
Shared domain / behavior:
  LocalSaveCommitted(operationID)
  ValidationFailed(fieldID)
  SnapTargetChanged(targetID)
  UserAcceptedLongPress(itemID)
  FeedbackPolicy input + event identity

Android-specific presentation:
  Compose LocalHapticFeedback / View.performHapticFeedback
  Vibrator khi custom effect có lý do
  NotificationChannel + permission/settings

iOS-specific presentation:
  SwiftUI sensoryFeedback / UIKit UIFeedbackGenerator
  Core Haptics khi custom pattern có giá trị
  UNUserNotificationCenter + Focus/preferences
~~~

Không nên ép một **tần suất Hz, duration milliseconds hoặc amplitude** của Android áp nguyên vào iOS. Một semantic intent có thể tương ứng một haptic khác nhau hoặc **không có** nếu native control đã phát. Adapter phù hợp nền tảng quan trọng hơn “hai API cùng tên”.

### 21.2. So sánh khi chọn công nghệ

| Tiêu chí | SDK native | Chia sẻ UI/logic |
|---|---|---|
| Haptic API | Tương tác trực tiếp với OS | Plugin/bridge tùy version và maintenance |
| Feedback control đã có | Dễ dựa vào system behavior | Cần kiểm widget/plugin có tự feedback |
| Chia sẻ semantic policy | Có thể chia sẻ spec, adapter tách | Có thể chia sẻ một phần policy code |
| Capability testing | API Android/iOS đầy đủ | Plugin phải expose khả năng thật, có fallback |
| Notification vibration | Kênh/category theo từng OS | Không được bỏ quy tắc OS-specific |
| Offline/domain event identity | Kotlin/Swift riêng nhưng cùng contract | Có thể chia sẻ phần domain |
| UI experience | Theo HIG/Material native dễ hơn | Cần kiểm kỹ trên cả hai hệ |
| Khi device không rung | No-op/visual path | Plugin không được throw làm hỏng business |

**Cách quyết định:** nếu FieldNotes chỉ có chọn mục, kéo thả và xác nhận Save, dùng system semantic haptics của từng nền tảng thường đủ. Nếu sản phẩm có một thiết bị ngoại vi hoặc giao diện thao tác công nghiệp cần cảm giác riêng, SDK native có thể thuận lợi hơn cho capability/lifecycle testing. Dù dùng đa nền tảng, **business commit và sync không phụ thuộc plugin haptic**.

### 21.3. Bridge không biến lệnh rung thành dữ liệu bền vững

Một plugin có thể resolve Promise/Future ngay sau khi gọi API. Nó **không chứng minh** phần cứng phát rung, người dùng cảm nhận, hay Save đã commit. Phản hồi có tính **best effort**; khi không hỗ trợ, no-op là đường hợp lệ, không nên throw làm mất dữ liệu nháp.

## 22. Quy trình đo tác động và chọn feedback có giá trị

Một đội phát triển nên kiểm UX bằng kết quả thao tác, không phải bằng số animation hoặc số lần actuator được gọi.

### 22.1. Thí nghiệm so sánh snap feedback

Giả định nhóm muốn biết haptic ở ranh giới snap có giúp user sắp xếp ghi chú đúng hơn không:

- Bản thử **A:** visual indicator rõ, không thêm haptic custom.
- Bản thử **B:** cùng visual indicator, thêm tick khi snap target thay đổi.
- Giữ nguyên layout, nội dung giả, thứ tự mục, ánh sáng/âm thanh theo mức kiểm soát phù hợp.
- Đo số lần thả sai, số lần sửa lại, thời gian hoàn thành, khó chịu/hữu ích người dùng tự đánh giá.
- Lặp trên thiết bị/OS/hardware và nhóm người dùng có nhu cầu tiếp cận khác nhau nếu có thể.
- Không lưu dữ liệu người dùng nhạy cảm hoặc fingerprint thao tác không cần thiết.

### 22.2. Bằng chứng có thể so sánh

| Bằng chứng | Giải thích | Hạn chế |
|---|---|---|
| **Task completion** | Có hoàn tất reorder được không? | Phụ thuộc thiết kế UI tổng thể |
| **Wrong-drop rate** | Số lần thả sai mục tiêu | Cần định nghĩa target rõ |
| **Retry count** | Số lần phải làm lại | Phân biệt user thử nghiệm/tác vụ thật |
| **Feedback intents per drag** | Có rung spam mỗi frame không? | API call count ≠ physical vibration |
| **Gesture→request latency** | Timing logic/callback | Không đo chính xác cảm nhận vật lý |
| **Perceived usefulness** | Phản hồi có giúp định hướng không? | Chủ quan nhưng thiết yếu |
| **Battery/performance** | Có gây thêm work đáng kể không? | Cần isolate khỏi network/camera |
| **Accessibility success** | Người dùng không rung vẫn thao tác được | Test với alternatives/screen reader |

Không tự khẳng định “rung tăng chính xác 30%” khi chưa chạy thử. Một tính năng có thể có kết quả khác nhau giữa các mẫu điện thoại và người dùng; **haptic không mặc định có lợi**.

### 22.3. Phân biệt dedupe theo ngữ nghĩa và giới hạn tần suất

~~~text
Một thao tác kéo giả định có 60 callback/giây x 3 giây = 180 callback.

Nếu haptic gắn onDrag:
  180 yêu cầu -> nhiễu, có thể không cảm rõ.

Nếu kéo đi qua 4 target IDs khác nhau:
  4 semantic events -> 4 tick hợp lý nếu policy cho phép.

Những số liệu này là dữ kiện minh họa,
không phải giới hạn hệ điều hành.
~~~

Dedupe theo targetID tránh rung khi drag vẫn ở cùng điểm. Với những gesture đổi mục tiêu quá nhanh, có thể thêm rate policy được thử trên thiết bị. **Cooldown không thay eventID**: cùng một event replay sau 3 giây vẫn là duplicate dù đã qua khoảng nghỉ.

### 22.4. Cây quyết định

~~~text
Native control đã có feedback phù hợp?
  Có -> Không thêm haptic khác.

Không, đây là selection/long press/snap?
  Có -> Dùng system-defined feedback.

Không, đây là Save local vừa commit và user đang chờ?
  Có -> Confirmation nhẹ tùy policy.

Không, đây là background sync/retry?
  Có -> DB state/OS notification, không direct haptic.

Có cần custom pattern để diễn đạt một trải nghiệm riêng?
  Có -> Kiểm value, hardware support, settings, accessibility,
         lifecycle, power và thực nghiệm; chỉ sau đó mới custom.

Tín hiệu vật lý không có trên thiết bị?
  -> UI/semantics vẫn đúng, nghiệp vụ không bị chặn.
~~~

## 23. Ma trận kiểm thử Android, iOS và nghiệp vụ

Đây là **bộ kịch bản kiểm thử dự kiến**, không phải kết quả đã chạy. Với mỗi ca, cần ghi app build, OS/thiết bị, trạng thái permission/settings, action chính xác, expected, observed và bằng chứng. Test business correctness và test **physical haptics** là hai loại bằng chứng khác nhau.

### 23.1. Android — 18 kịch bản

| ID | Tình huống | Expected |
|---|---|---|
| **A01** | View custom long press được nhận | Một semantic feedback đúng lúc, menu mở |
| **A02** | Native control đã có long-press haptic | App không phát chồng một lần nữa |
| **A03** | View.performHapticFeedback trả false | Nghiệp vụ vẫn thành công, visual state đúng |
| **A04** | Compose recompose 20 lần khi status Saved | Không rung success 20 lần |
| **A05** | StateFlow collector STOPPED→STARTED | Không replay feedback của Save cũ |
| **A06** | Drag qua một target có 100 onDrag callbacks | Một tick khi target thay đổi, không 100 rung |
| **A07** | Drag qua ba snap targets thật | Số event theo target transitions, không theo frame |
| **A08** | Drop bị từ chối | Không phát haptic “drop committed” |
| **A09** | Android thiếu vibrator | Không crash, UI/semantics vẫn đúng |
| **A10** | OS system haptics disabled | Không bypass setting, Save vẫn đúng |
| **A11** | Direct Vibrator path API level khác nhau | Guard version/capability, không crash |
| **A12** | Direct VibrationEffect thiếu permission trên build | Artifact review phát hiện, không phát hành lỗi |
| **A13** | Fragment onDestroyView | Không callback giữ View/binding cũ |
| **A14** | Double tap Save cùng operationID | Không hai confirmation cho một commit |
| **A15** | Worker retry offline khi app background | Không direct haptic theo retry |
| **A16** | Notification channel vibration disabled | Không dùng Vibrator vượt user preference |
| **A17** | POST_NOTIFICATIONS denied khi áp dụng | UI trạng thái sync vẫn hoạt động |
| **A18** | TalkBack với thao tác reorder | Có alternative action và nhãn kết quả |

### 23.2. iOS — 18 kịch bản

| ID | Tình huống | Expected |
|---|---|---|
| **I01** | UISelectionFeedbackGenerator khi value đổi | Một selection feedback theo policy |
| **I02** | Value không đổi, callback lặp | Không feedback mới |
| **I03** | UIKit native Picker đã có feedback | Không thêm generator chồng |
| **I04** | Impact khi drop thực sự hợp lệ | Đúng lúc commit/acceptance |
| **I05** | Drop bị cancel | Không impact như thể thành công |
| **I06** | UINotificationFeedbackGenerator success | Chỉ sau kết quả local Save commit |
| **I07** | Save gặp lỗi storage | Text/error state, không phát success |
| **I08** | SwiftUI sensoryFeedback trigger tăng do commit | Một signal khi có event mới |
| **I09** | SwiftUI scene/view dựng lại status Saved cũ | Không replay success |
| **I10** | iOS deployment target cũ | Dùng UIKit fallback/availability guard |
| **I11** | Core Haptics không có hardware support | Không tạo engine, không crash |
| **I12** | Core Haptics engine stopped/reset | Recovery theo owner hoặc fallback |
| **I13** | Core Haptics interrupted lúc background | Không loop restart vô hạn |
| **I14** | Device/system haptics disabled/restricted | Không ép rung, UI vẫn dùng được |
| **I15** | VoiceOver đọc trạng thái Save | Text/semantics rõ, không announcement lặp |
| **I16** | Task Save bị cancel trước commit | Không báo success sai |
| **I17** | App background khi worker sync xong | Không UIFeedbackGenerator trực tiếp |
| **I18** | Notification Focus/permission changed | Theo OS preferences, không bypass |

### 23.3. Business, accessibility và cross-platform — 18 kịch bản

| ID | Tình huống | Expected |
|---|---|---|
| **B01** | Save OP-102-5 commit cục bộ | Nếu UI active: một confirmation theo policy |
| **B02** | Nút Save vừa nhấn, transaction còn chạy | Chưa có haptic “save successful” |
| **B03** | Save rollback | Lỗi rõ và không phát success |
| **B04** | Network offline sau SavedLocally | Badge pending, không rung “synced” |
| **B05** | Server ACK khi app background | Worker ghi DB, không direct haptic |
| **B06** | App foreground đọc lại synced | Không replay haptic của event cũ |
| **B07** | Đổi tài khoản lúc callback cũ đến | Không haptic của tài khoản trước |
| **B08** | UI haptic adapter no-op | Tính năng thao tác và database vẫn đúng |
| **B09** | Double response cho cùng operationID | Một presentation feedback tối đa |
| **B10** | Retry tạo callback sau 3 giây | Event identity chặn trùng dù hết cooldown |
| **B11** | Two distinct snap targets trong 200 ms | Policy không loại nhầm hai intent hợp lệ |
| **B12** | Drag và Back rất nhanh | Không listener/engine chạy tiếp vô chủ |
| **B13** | User dùng găng tay/đặt máy trên bàn | Có visual status và alternative action |
| **B14** | Cỡ chữ lớn/screen reader | Text/role/status đọc được không cần rung |
| **B15** | Reduce Motion và haptic preferences khác nhau | Không suy một setting điều khiển mọi feedback |
| **B16** | Thông báo quan trọng cần được nhận | Không dựa chỉ vào rung làm bảo đảm |
| **B17** | Flutter/KMP bridge trả success nhưng device no-op | Không coi là business Save result |
| **B18** | Profile 10 lần drag với fake adapter | Đếm events theo target, không mỗi frame |

**Tổng cộng: 54 kịch bản** (18 Android + 18 iOS + 18 cross-platform/business). Chúng phải có expected/observed và evidence độc lập. **Không ghi PASS** chỉ vì thiết kế bảng xong.

### 23.4. Mẫu test report

~~~text
TEST_ID              : HAPTIC-B04
APP_BUILD            : [điền build]
PLATFORM_OS_DEVICE   : [Android/iOS + model]
HAPTIC_SUPPORT       : [đúng khả năng nếu biết]
SYSTEM_SETTING       : [enabled/disabled nếu kiểm được]
UI_VISIBILITY        : foreground
USER_ACTION          : Save N-102 khi offline
OPERATION_ID         : OP-102-5 (giả)
EXPECTED_DOMAIN      : local commit, pending sync
EXPECTED_VISUAL      : "Đã lưu trên thiết bị - chờ đồng bộ"
EXPECTED_FEEDBACK    : Không phát "server synced"
OBSERVED_DOMAIN      : [điền sau khi thực thi]
OBSERVED_FEEDBACK    : [fake event count + kiểm vật lý nếu có]
EVIDENCE             : [DB readback/trace/UI snapshot]
STATUS               : NOT_RUN
~~~

Mẫu minh họa dùng ID giả. Không log raw note body, vị trí hoặc ảnh nhạy cảm. Việc **bật/hủy haptic** không được ảnh hưởng kết quả DB đọc lại.

### 23.5. Chọn cách kiểm theo bằng chứng

- **Unit:** fake FeedbackPort đếm intents, kiểm coordinator/dedupe/foreground policy.
- **Android instrumentation/Compose UI:** trigger gesture, kiểm menu/state, không chỉ kiểm hàm Vibrator được gọi.
- **Swift XCTest/SwiftUI UI test:** fake generator adapter, kiểm trigger count, View identity và Save error path.
- **Database integration:** commit/outbox/retry có ID ổn định, không phụ thuộc actuator.
- **Hardware manual:** kiểm trên thiết bị có/không hỗ trợ và OS settings phù hợp, ghi rõ điều kiện.
- **Accessibility:** TalkBack/VoiceOver, text kích thước lớn, alternative gesture và sound/haptic off.

Kết quả kiểm thử phải chỉ ra **test nào đo logic, test nào đo cảm nhận vật lý**. Một fake không rung thật không chứng minh pattern dễ cảm; một lần user cảm được rung không chứng minh backend Save thành công.

## 24. Bài tập thực hành: haptic và phản hồi hệ thống trong FieldNotes

### 24.1. Dữ kiện ban đầu

FieldNotes có hai ghi chú **giả định**, không dùng dữ liệu thật:

| ID | Revision | Sync state | Tình trạng |
|---|---:|---|---|
| **N-102** | 4 | pending | Phiếu đang được chỉnh sửa |
| **N-103** | 2 | synced | Phiếu đã đồng bộ từ trước |

Ứng dụng có danh sách **kéo-thả theo snap target ID**, editor có **local Save transaction** (note + outbox) và worker đồng bộ có idempotency key. Haptic chỉ là phản hồi theo ngữ cảnh; nội dung nghiệp vụ nằm trong database.

**Quy ước bài tập:**

- Long press thực sự được công nhận: một LongPress feedback nếu control chưa tự tạo.
- Chạm **snap target khác target hiện tại**: một Selection/Snap feedback; callback lặp cùng target không phát.
- Drop được repository chấp nhận: một Drop feedback.
- Local Save transaction commit và UI vẫn foreground: một LocalSaveSuccess feedback.
- Local Save lỗi khi UI còn hiện: tối đa một Error feedback cùng thông điệp.
- Worker retry, app background, hoặc render lại status cũ: **không direct UI haptic**.
- Khi không có hardware/user tắt haptics: nghiệp vụ, text và accessibility **vẫn hoạt động**.

Đây là **ngôn ngữ haptic giả định cho bài tập**, không phải quy tắc bắt buộc của Apple/Google.

### 24.2. Luồng A: kéo-thả rồi Save local

~~~text
T0. UI foreground, user mở N-102, revision=4.

T1. User long press N-102, gesture được công nhận.
    Widget không tự phát haptic.

T2. User kéo qua các target lần lượt:
    target-A
    target-B
    target-B (callback lặp)
    target-C
    target-A

T3. User thả vào target-A;
    repository xác nhận reorder hợp lệ.

T4. User chỉnh body N-102, nhấn Save.
    Không phát success lúc vừa nhấn.
    Repository commit N-102 revision=5
    và outbox OP-102-5 vào DB.
    UI hiện "Đã lưu trên thiết bị".

T5. User rời màn hình, app background.
    UI collector/Task ngừng theo policy.

T6. Worker gửi OP-102-5 hai lần nhưng lỗi mạng;
    Outbox vẫn pending, chưa có ACK.

T7. Server ACK cùng operationID.
    Worker commit syncStatus=synced trong DB.

T8. User quay lại màn hình N-102.
    UI hiện "Đã đồng bộ"; không có Save mới.
~~~

Reorder ở T3 và Save body ở T4 là **hai thao tác riêng**. Một drop hợp lệ không chứng minh transaction Save sau đó đã hoàn tất.

### 24.3. Hai biến thể độc lập

**Luồng B — Save thất bại:** mở N-103 ở foreground, sửa body và nhấn Save; **disk full trước COMMIT**, repo trả lỗi và không xác nhận tạo revision/outbox mới. App giữ form trong RAM nếu có thể, hiện lỗi cùng Retry. **Luồng B độc lập với A.**

**Luồng C — không có rung vật lý:** thực hiện lại A trên thiết bị không có haptic hoặc người dùng tắt. **Luồng C độc lập**, không tự gán rằng hardware hỏng vì user không cảm được rung.

### 24.4. Yêu cầu học viên

1. Phân biệt gesture long press được nhận và trạng thái user đang giữ ngón tay.
2. Đếm semantic **SnapTargetChanged** tại T2; giải thích callback target-B lặp.
3. Đếm tổng **eligible feedback events** của Luồng A; không coi là số rung vật lý được bảo đảm.
4. Xác định thời điểm duy nhất phát LocalSaveSuccess trong T4.
5. Khi StateFlow replay SavedLocally sau restart collector, có thêm feedback không?
6. Tại T5, phân biệt UI observation và outbox đã commit.
7. Vì sao worker retry hai lần không nên phát error haptic hai lần?
8. Tại T7/T8, khi nào OS notification phù hợp, tại sao không phát trực tiếp success rung?
9. Với B, viết text status và Error feedback policy.
10. Với C, nêu cách chứng minh DB và accessibility vẫn đúng.
11. Viết pseudocode Android dùng LocalHapticFeedback cho snap và View.performHapticFeedback cho custom long press.
12. Viết pseudocode iOS với UISelectionFeedbackGenerator/SwiftUI sensoryFeedback theo semantic event.
13. Thiết kế fake FeedbackPort đếm eventID và kind.
14. Chọn ít nhất 10 test cases từ mục 23, có expected/observed và evidence.
15. Đề xuất alternative cho reorder khi người dùng không thể kéo-thả.
16. Chọn ba metrics cho spam feedback, tỷ lệ thả sai và cảm nhận người dùng.
17. Giải thích tại sao plugin haptic trả success chưa chứng minh người dùng cảm thấy rung.
18. Nêu privacy rule không ghi note body/ảnh/vị trí trong feedback telemetry.

### 24.5. Đáp án gợi ý: đếm biến cố Luồng A

| Thời điểm | Semantic feedback intent hợp lệ | Số |
|---|---|---:|
| **T1** | LongPressAccepted(N-102) | 1 |
| **T2** | Snap sang A, B, C, A | 4 |
| **T2** | Callback lặp target-B | 0 bổ sung |
| **T3** | DropCommitted(N-102, A) | 1 |
| **T4** | LocalSaveCommitted(OP-102-5) | 1 |
| **T5–T8** | Background, retry, re-render status cũ | 0 |

**Tổng = 7 eligible semantic feedback intents** theo convention của bài. Đây không phải lời hứa có 7 rung trên phần cứng: native control có thể tự phát tín hiệu nên app không gọi thêm, hoặc thiết bị/user setting làm physical output bằng 0.

### 24.6. Đáp án: local Save khác server sync

~~~text
Save clicked:
  UI = Saving, chưa phát success confirmation.

DB note revision=5 + OP-102-5 commit:
  UI = SavedLocally + outbox pending.
  Nếu đang foreground và policy cho phép:
    phát một LocalSaveSuccess.

App background:
  UI observer dừng, không replay haptic.

Worker retry:
  không UI haptic.

Server ACK + DB synced:
  trạng thái bền vững thay đổi.
  OS notification tùy user setting và thiết kế.

UI quay lại:
  đọc synced trong DB, không phát lại success cũ.
~~~

Nếu View đã rời nhưng commit vẫn thành công, domain state được giữ, **không bắt buộc phải phát rung bù**. Một thông báo ở nền phải theo OS channel/category, DND/Focus và quyền notification chứ không phải direct hardware call.

### 24.7. Đáp án: lỗi Save và thiết bị không hỗ trợ

**Luồng B:** LocalSaveSuccess = **0**. Có thể có **một Error feedback** trong foreground, nhưng phải có thông điệp “Không thể lưu ghi chú vì thiết bị thiếu dung lượng”, cách Retry/giải phóng dung lượng và sự trung thực rằng bản mới **chưa được xác nhận lưu**. Không xóa nội dung form chỉ vì haptic lỗi.

**Luồng C:** vẫn có 7 eligible semantic intents trong **fake event trace**, nhưng **0 rung vật lý** có thể đúng. T4 DB vẫn chứa revision 5 và OP-102-5; T8 hiển thị synced. Haptic không là precondition của Save hoặc điều hướng.

### 24.8. Pseudocode Android và iOS cho coordinator

Android dùng FeedbackPort ở mục 18:

~~~kotlin
fun onLocalSaveCommitted(operationId: String) {
    coordinator.offer(
        FeedbackEvent(
            eventId = "save-confirmed:" + operationId,
            kind = FeedbackKind.LOCAL_SAVE_OK,
        )
    )
}

fun onSnapTargetChanged(targetId: String?) {
    snapHapticPolicy.onTargetChanged(targetId)
    // Chỉ phát khi target ID thay đổi, không per-frame.
}
~~~

iOS UIKit adapter thuộc presentation owner:

~~~swift
import UIKit

@MainActor
final class NoteFeedbackPresenter {
    private let selection = UISelectionFeedbackGenerator()
    private let outcome = UINotificationFeedbackGenerator()

    private var snapTarget: String?
    private var handledSaveIDs = Set<String>()

    func snapped(to targetID: String?) {
        guard targetID != snapTarget else { return }

        snapTarget = targetID
        if targetID != nil {
            selection.selectionChanged()
        }
    }

    func localSaveCommitted(operationID: String) {
        guard handledSaveIDs.insert(operationID).inserted
        else { return }

        outcome.notificationOccurred(.success)
    }
}
~~~

Hai ví dụ chỉ mô tả **UI active**. Production cần visibility/scene policy, dọn tập seen theo session, không giữ dữ liệu riêng tư trong ID, và không gọi callback của UI sau khi owner đã hủy. **handledSaveIDs không thay outbox/DB** và không bảo đảm data durability.

### 24.9. Thang chấm

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Ngữ nghĩa và timing | 25% | Đếm đúng 7, phân biệt gesture/commit/ACK |
| Android/iOS API | 20% | Có owner, native semantics, hardware fallback |
| Lifecycle/dedupe | 20% | Không rung trùng khi replay/worker retry |
| Accessibility | 15% | Haptic off vẫn có status và alternative |
| Kiểm thử | 15% | Fake và hardware evidence được phân biệt |
| Privacy | 5% | Không log dữ liệu nhạy cảm, không bypass user settings |

Tổng **100%**. Một bài làm đạt khi giải thích được **vì sao có hoặc không có rung**, không chỉ liệt kê tên API.

## 25. Câu hỏi tự kiểm tra chuyên sâu

**Câu 1.** View.performHapticFeedback trả true. Có được báo “Đã lưu ghi chú” chưa?

**Đáp án:** Không. Haptic return không xác nhận transaction. Save chỉ thành công khi repository commit theo hợp đồng.

**Câu 2.** SwiftUI sensoryFeedback success gắn với Boolean isSaved có chắc chỉ rung sau một commit không?

**Đáp án:** Không. Boolean có thể đổi do reset, UI restoration, đổi item hoặc đọc cache. Cần trigger đại diện **event commit mới**, gắn identity/owner và không replay.

**Câu 3.** Android Compose có cần thêm VIBRATE vào manifest chỉ để dùng LocalHapticFeedback cho LongPress không?

**Đáp án:** Không tự thêm quyền rung trực tiếp chỉ vì dùng semantic View/Compose haptic API. Kiểm contract thực của API đang dùng; khai báo VIBRATE khi ứng dụng dùng đường **Vibrator** yêu cầu permission. Quyền không bảo đảm hardware phát rung.

**Câu 4.** Tại sao không tạo tick ở mọi onDrag callback?

**Đáp án:** onDrag có thể chạy hàng chục lần mỗi giây dù target không đổi. Chỉ phản hồi khi **vượt ranh giới semantic** để tránh nhiễu.

**Câu 5.** Không có rung trên một tablet có phải test failure không?

**Đáp án:** Không nếu đó là nhánh no-op được thiết kế; UI/semantics và thao tác vẫn đúng. Test hardware phải ghi rõ capabilities/settings.

**Câu 6.** User tắt rung ở notification channel; app có nên dùng Vibrator trực tiếp khi sync thành công?

**Đáp án:** Không. Đó là vượt lựa chọn của user. Thông báo cần dùng hệ thống notification; trạng thái vẫn hiện trong app.

**Câu 7.** Task.detached ở iOS có bảo đảm phát haptic khi worker xong ở background không?

**Đáp án:** Không. Task.detached không biến task RAM thành background scheduler có quyền bỏ OS policy. Lưu kết quả vào DB, notification theo OS nếu phù hợp.

**Câu 8.** Core Haptics có luôn tốt hơn UIKit generators không?

**Đáp án:** Không. Custom engine tăng chi phí lifecycle, test và khả năng gây phiền; system feedback thường phù hợp app sổ tay.

**Câu 9.** Hai callbacks cùng eventID cách nhau 4 giây có nên phát hai lần không?

**Đáp án:** Không nếu là **cùng một result** đã được presentation owner phản hồi. Cooldown 300 ms không đủ; dùng identity.

**Câu 10.** Một người dùng không thể kéo-thả thì làm sao hiểu Drop kết quả?

**Đáp án:** Cần lựa chọn thay thế như “Chuyển lên”, “Chuyển xuống”, menu đặt vị trí, visual state và TalkBack/VoiceOver semantics; haptic không là điều kiện.

## 26. Những anti-pattern cần tránh

1. **Rung khi nút Save vừa được chạm** rồi coi như transaction thành công.
2. **Dùng một rung giống hệt** cho selection, lỗi, thành công và notification.
3. **Phát haptic mỗi frame drag** thay vì khi snap target thực sự thay đổi.
4. **Rung trong Composable body** khiến recomposition nhân đôi.
5. **Rung mỗi lần StateFlow/AsyncSequence phát current status** thay vì một event mới.
6. **Không kiểm eventID** khi cùng callback Save được gửi hai lần.
7. **Chỉ dùng cooldown 200 ms** để chặn duplicate xảy ra cách vài giây.
8. **Rung lại khi foreground** vì UI đọc status SavedLocally cũ.
9. **Hai màn hình cùng phát haptic** cho một commit do không có presentation owner.
10. **Thêm rung thủ công lên native control đã có haptic** gây double feedback.
11. **Tự dùng Vibrator cho mọi click** dù View/Compose system haptics là đủ.
12. **Không khai báo/kiểm permission hoặc API level** khi dùng direct Vibrator.
13. **Tin rằng hasVibrator() bảo đảm user cảm nhận được** một effect.
14. **Ép amplitude/loop cao hơn** khi user tắt hoặc thiết bị không phát.
15. **Ghi raw note ID/body vào haptic telemetry** dù không cần cho kiểm thử.
16. **Bỏ qua phần cứng không hỗ trợ Core Haptics** và để lỗi phá Save.
17. **Tạo CHHapticEngine mới mỗi frame** thay vì owner/lifecycle hợp lý.
18. **Quên handling Core Haptics interruption/reset**, rồi restart vô hạn.
19. **Không bảo vệ availability iOS 17** khi dùng SwiftUI sensoryFeedback trên deployment target cũ.
20. **Gắn sensoryFeedback success vào Boolean isSaved** thay vì commit event thật.
21. **Coi UIKit UINotificationFeedbackGenerator là push notification** và gọi trong background.
22. **Dùng Vibrator trực tiếp để lách notification channel hoặc DND/Focus**.
23. **Phát haptic mỗi lần worker retry network** gây phiền.
24. **Coi “đã gửi request” là “đã đồng bộ”** và phát success sai.
25. **Không có text/accessibility status**, bắt user đoán kết quả từ nhịp rung.
26. **Chỉ kiểm trên simulator**, rồi tuyên bố physical haptic đạt.
27. **Bỏ qua gesture alternative** cho người không thể long press/drag.
28. **Dùng feedback generator thành điều kiện nghiệp vụ** khiến thiết bị không rung không lưu được.
29. **Coi silent mode, Reduce Motion và mọi haptic setting là một công tắc duy nhất**.
30. **Copy duration/amplitude từ Android sang iOS** như thể hai actuator có cùng đặc tính.
31. **Báo PASS test từ fake API request** mà không phân biệt physical behavior.
32. **Dùng haptic làm kênh cảnh báo khẩn cấp duy nhất**, dù OS có thể chặn hoặc user không cảm được.

## 27. Checklist thiết kế, kiểm thử và phát hành

### 27.1. Ý nghĩa và thời điểm phát tín hiệu

- [ ] Mỗi haptic có **semantic intent** rõ: selection, long press, snap, drop, success, error.
- [ ] Không tự rung theo mọi tap, frame hoặc network callback.
- [ ] Save success chỉ sau **local DB commit** khi app có bằng chứng.
- [ ] Sync success chỉ sau ACK server theo hợp đồng, không nhầm với SavedLocally.
- [ ] Một event có identity/owner; không replay theo UI state hoặc lifecycle.
- [ ] Native control đã có haptic thì không thêm bản sao.
- [ ] Không phát background haptic trực tiếp cho worker retries/ACK.
- [ ] Mọi haptic có thể bị bỏ qua mà nghiệp vụ không thay đổi.

### 27.2. Android

- [ ] View.performHapticFeedback dùng đúng semantic constant/API level.
- [ ] Compose LocalHapticFeedback gắn với event/gesture, không Composable body.
- [ ] Callback long press chỉ rung khi gesture thực sự được công nhận.
- [ ] Snap target có dedupe, không rung theo mỗi onDrag delta.
- [ ] Nếu dùng Vibrator, manifest có VIBRATE khi API yêu cầu.
- [ ] Nếu dùng VibrationEffect/VibratorManager, có SDK guards/capability check.
- [ ] Không mặc định device có amplitude control hoặc predefined effect đầy đủ.
- [ ] Không dùng flag bỏ qua user/system haptic settings vô lý.
- [ ] Notification channel và POST_NOTIFICATIONS được xử lý theo phiên bản.
- [ ] Không vượt DND/channel preference bằng direct Vibrator.
- [ ] Không giữ callback View sau onDestroyView; không nhân trong recomposition.

### 27.3. iOS

- [ ] UIKit generators đúng loại selection/impact/notification outcome.
- [ ] prepare() nếu dùng chỉ đặt trước interaction có thể dự đoán, không spam.
- [ ] SwiftUI sensoryFeedback chỉ dùng khi deployment target hỗ trợ.
- [ ] Trigger gắn **semantic result mới**, không Boolean state dễ replay.
- [ ] Không dùng UIPicker/system gesture haptic hai lần.
- [ ] Core Haptics chỉ dùng khi có giá trị thực, có supportsHaptics check.
- [ ] Core Haptics có owner, handling interruption/reset và fallback.
- [ ] Tắt rung/thiếu hardware không làm crash, mất UI hoặc rollback data.
- [ ] App background sử dụng OS notification nếu cần, không generator trực tiếp.
- [ ] Tôn trọng Focus/notification/user preferences và quyền của sản phẩm.

### 27.4. Accessibility, privacy và đo kiểm

- [ ] Save/error/reorder có **text, role, status và action** rõ ràng.
- [ ] TalkBack/VoiceOver đọc được kết quả, không announcement spam.
- [ ] Có alternative cho thao tác long press/drag.
- [ ] Chữ lớn, điều khiển cảm ứng và focus không bị hiệu ứng cản trở.
- [ ] Reduce Motion, haptic setting, silent mode được kiểm riêng, không suy đồng nghĩa.
- [ ] Không log note body, ảnh, raw vị trí hoặc session secrets trong haptic metrics.
- [ ] Test trên hardware có/không hỗ trợ và các OS thuộc phạm vi phát hành.
- [ ] Test fake semantic events tách khỏi manual physical-feeling test.
- [ ] Đo số intents/gesture, latency tương đối, pin và mức khó chịu.
- [ ] Khi user đổi tài khoản, không replay feedback/state của tài khoản trước.

### 27.5. Release gates

- [ ] Test report có build, OS/device, capability/settings, expected, observed và evidence.
- [ ] Test thành công/hủy/lỗi ở cả Android và iOS có event identity.
- [ ] Test Store/DB failure không phát haptic success sai.
- [ ] Test worker retries không làm background rung liên tục.
- [ ] Test simulator và phần cứng thật được phân biệt rõ.
- [ ] **Chặn release** nếu rung báo Saved khi commit thất bại.
- [ ] **Chặn release** nếu interaction bắt buộc haptic khiến thiết bị không rung không dùng được.
- [ ] **Chặn release** nếu haptic bypass system/user settings một cách không phù hợp.
- [ ] **Chặn release** nếu double feedback làm khó hiểu hoặc ảnh hưởng accessibility nghiêm trọng.
- [ ] **Chặn release** nếu telemetry haptic làm lộ dữ liệu ghi chú/định danh nhạy cảm.

## 28. Tài liệu nền tảng để đối chiếu theo SDK khi triển khai

Các liên kết dưới đây hướng đến **tài liệu chính thức của nền tảng**; nhóm phát hành cần kiểm API/availability và hướng dẫn HIG/Material theo phiên bản dự án. Liên kết không thay cho bằng chứng bản build và hardware tests.

**Android**

- [Haptic feedback — Android Developers](https://developer.android.com/develop/ui/views/haptics/haptic-feedback)
- [View.performHapticFeedback — Android API reference](https://developer.android.com/reference/android/view/View#performHapticFeedback(int))
- [HapticFeedbackConstants — Android API reference](https://developer.android.com/reference/android/view/HapticFeedbackConstants)
- [VibrationEffect — Android API reference](https://developer.android.com/reference/android/os/VibrationEffect)
- [Vibrator / VibratorManager — Android API reference](https://developer.android.com/reference/android/os/VibratorManager)
- [Jetpack Compose touch input — Android Developers](https://developer.android.com/develop/ui/compose/touch-input)
- [Notification channels — Android Developers](https://developer.android.com/develop/ui/views/notifications/channels)
- [Notifications overview — Android Developers](https://developer.android.com/develop/ui/views/notifications)

**Apple**

- [UIFeedbackGenerator — Apple Developer Documentation](https://developer.apple.com/documentation/uikit/uifeedbackgenerator)
- [UIImpactFeedbackGenerator — Apple Developer Documentation](https://developer.apple.com/documentation/uikit/uiimpactfeedbackgenerator)
- [UISelectionFeedbackGenerator — Apple Developer Documentation](https://developer.apple.com/documentation/uikit/uiselectionfeedbackgenerator)
- [UINotificationFeedbackGenerator — Apple Developer Documentation](https://developer.apple.com/documentation/uikit/uinotificationfeedbackgenerator)
- [SwiftUI sensoryFeedback — Apple Developer Documentation](https://developer.apple.com/documentation/swiftui/view/sensoryfeedback(_:trigger:))
- [Core Haptics — Apple Developer Documentation](https://developer.apple.com/documentation/corehaptics)
- [Playing haptics — Apple Human Interface Guidelines](https://developer.apple.com/design/human-interface-guidelines/playing-haptics)
- [UNUserNotificationCenter — Apple Developer Documentation](https://developer.apple.com/documentation/usernotifications/unusernotificationcenter)

**Kết luận:** **Sử dụng haptic và phản hồi hệ thống theo trải nghiệm** không có nghĩa cho mọi thao tác một rung ngắn. Haptic tốt là phản hồi **đúng một biến cố có ý nghĩa, đúng thời điểm, vừa đủ và không trùng**; nó bổ sung cho visual, audio và accessibility nhưng không thay thế những kênh ấy. Android ưu tiên View/Compose haptic semantics rồi mới đến Vibrator khi cần đặc thù; iOS ưu tiên UIKit/SwiftUI feedback rồi mới đến Core Haptics khi có giá trị và phần cứng hỗ trợ. Đặc biệt trong ứng dụng offline-first, **phản hồi “đã lưu” phải dựa commit, “đã đồng bộ” phải dựa ACK, và người dùng tắt rung vẫn phải hoàn thành công việc**. Đây là tiêu chí quan trọng hơn việc app đã gọi bao nhiêu API haptic.
