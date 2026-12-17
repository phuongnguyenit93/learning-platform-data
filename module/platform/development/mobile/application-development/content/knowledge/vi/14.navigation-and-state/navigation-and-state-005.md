# Xử lý back, dismiss và hủy thao tác chưa lưu

## Mục tiêu học tập

Sau bài học, người học có thể:

- Phân biệt **Back**, **Up**, **dismiss**, **Cancel**, **Discard**, **Save Draft** và **Submit** theo hành vi người dùng và trạng thái nghiệp vụ.
- Xác định thế nào là **thay đổi chưa lưu (dirty state)**, tránh xác nhận rời màn hình khi không cần và tránh làm mất dữ liệu quan trọng.
- Thiết kế một luồng **yêu cầu rời màn hình → kiểm tra trạng thái → xác nhận → lưu/bỏ thay đổi → điều hướng** có thể kiểm thử.
- Áp dụng **BackHandler**, Navigation Compose và những nguyên tắc Android Back/predictive back mà không chặn điều hướng hệ thống vô cớ.
- Xử lý nút đóng, sheet, interactive dismiss và navigation trong **SwiftUI/UIKit**, nhận biết giới hạn của thao tác swipe-back.
- Tổ chức lưu nháp ngoại tuyến, xử lý ghi bất đồng bộ, hủy request và khôi phục sau khi Android/iOS kết thúc tiến trình.
- Viết test cho Back, gesture, dialog, validation, tác vụ đang lưu, bản nháp đã lưu và các thay đổi đến từ màn hình khác.

## 1. Tình huống mở đầu: “Quay lại” không luôn có nghĩa “Hủy”

Trong lĩnh vực **MOBILE_APPLICATION_DEVELOPMENT**, một ứng dụng kiểm tra thiết bị có thể cho kỹ thuật viên mở phiếu, nhập thông tin, chụp ảnh, lưu ngoại tuyến rồi đồng bộ với máy chủ. Khi đang nhập, người dùng có thể:

- Nhấn mũi tên **Back/Up** trên thanh điều hướng.
- Dùng cử chỉ **Back** của Android hoặc thao tác vuốt quay lại được hỗ trợ.
- Nhấn **Đóng** để thoát sheet/modal trên iOS.
- Vuốt sheet xuống để **dismiss**.
- Chuyển sang tab khác, mở deep link, nhận thông báo hoặc đăng xuất.
- Bấm **Hủy**, **Bỏ thay đổi**, **Lưu nháp** hay **Hoàn tất**.

Nếu xử lý mọi hành động bằng một lệnh “pop màn hình ngay”, phiếu có thể mất nội dung chưa lưu. Nếu chặn tất cả đường thoát bằng dialog, kể cả khi không có thay đổi, UX trở nên nặng nề và có thể trái kỳ vọng điều hướng gốc.

**Nguyên tắc:** phân biệt **ý định điều hướng** với **ý định thay đổi dữ liệu**. Một yêu cầu rời màn hình chưa cho biết người dùng muốn **bỏ**, **lưu** hay **giữ nguyên** công việc đang làm.

### 1.1. Từ vựng cần chính xác

| Khái niệm | Ý nghĩa thường gặp | Điều không tự suy ra |
| --- | --- | --- |
| **Back** | Quay về điểm trước đó theo hệ thống điều hướng hiện tại | Không có nghĩa xóa dữ liệu |
| **Up** | Đi lên trong cấu trúc phân cấp của ứng dụng | Không nhất thiết giống history Back |
| **Dismiss** | Đóng presentation hiện tại như sheet, dialog hoặc modal | Không có nghĩa hủy bản ghi đã commit |
| **Cancel** | Dừng luồng thao tác hiện tại theo hợp đồng sản phẩm | Không tự chỉ định dữ liệu nào bị xóa |
| **Discard changes** | Bỏ phần chỉnh sửa **chưa được lưu** thuộc phạm vi được nêu | Không xóa ngầm bản nháp đã lưu hoặc phiếu trên server |
| **Save Draft** | Ghi nội dung hiện tại vào kho cục bộ bền vững và giữ ở trạng thái nháp | Không đồng nghĩa đã đồng bộ |
| **Submit / Hoàn tất** | Chuyển phiếu sang bước nghiệp vụ cần thiết theo quy tắc | Không phải lúc nào chỉ là đóng màn hình |
| **Undo** | Đảo ngược một thao tác đã được định nghĩa có thể hoàn tác | Không thay thế confirm cho mọi thay đổi |

Ví dụ, một phiếu đã được lưu trên máy và đang chờ đồng bộ **không trở thành “chưa lưu”** chỉ vì chưa có mạng. Nếu người dùng đóng màn hình, không nên xóa phiếu hoặc chặn Back chỉ vì hàng đợi đang PendingSync.

## 2. Xác định phạm vi dữ liệu có nguy cơ mất

Trước khi viết handler Back, cần thống kê chính xác những gì người dùng đang sửa.

| Loại dữ liệu | Ví dụ | Có thể mất khi rời màn hình? | Cách bảo vệ |
| --- | --- | --- | --- |
| Trạng thái UI tạm | Sheet đang mở, vùng cuộn, focus | Có thể chấp nhận tạo lại | State theo vòng đời UI |
| Input chưa commit | Ghi chú mới, đánh dấu checkbox, giá trị form | Có, nếu chưa ghi | Dirty state + lựa chọn lưu/bỏ |
| Bản nháp đã ghi local | Phiếu đã commit vào Room/SQLite/SwiftData/Core Data | Không nên mất chỉ vì Back | Repository bền vững |
| Ảnh vừa chụp | Tệp tạm, metadata chưa gắn vào phiếu | Có thể trở thành file mồ côi | Quy trình lưu tệp + metadata nhất quán |
| Ý định gửi phiếu | Outbox PendingSync | Không nên bị hủy vì đóng UI | Scheduler/worker độc lập UI |
| Thao tác server đang chạy | Submit/đặt lịch/duyệt phiếu | Có thể đã được server thực hiện | Mã thao tác ổn định, đối soát và trạng thái rõ |
| Token hoặc dữ liệu nhạy cảm | Phiên đăng nhập, khóa | Không được xóa/ghi log tùy tiện | Kho bảo vệ phù hợp và chính sách logout |

### 2.1. “Dirty” là gì?

**Dirty** nghĩa là có thay đổi mà người dùng cần được bảo vệ theo hợp đồng sản phẩm nhưng **chưa được ghi thành công ở mốc bảo đảm tương ứng**.

Không nên xác định dirty chỉ bằng:

- Người dùng đã từng chạm vào một trường.
- ViewModel được tạo lại.
- Có bản nháp chưa gửi lên backend.
- Cờ **isEditing=true**.
- Form đã từng chạy validation.

Một mô hình đơn giản cho một form:

~~~text
persistedDraft = snapshot đọc từ repository
editingDraft   = snapshot người dùng đang nhập

hasUnsavedChanges =
    normalize(editingDraft) != normalize(persistedDraft)
~~~

**normalize** có thể bỏ qua phần không mang ý nghĩa nghiệp vụ, ví dụ định dạng trắng cuối chuỗi nếu sản phẩm có quy tắc đó. Cần cẩn thận: khoảng trắng, thứ tự ảnh hoặc kiểu dữ liệu có thể quan trọng đối với một số form. Không tự ý normalize khiến thay đổi hợp lệ bị xem là không có.

Một chiến lược khác là theo **revision**: giữ editRevision và savedRevision. Revision rất hữu ích để xử lý kết quả lưu bất đồng bộ, nhưng **cứ gõ rồi xóa về giá trị ban đầu vẫn có thể làm revision tăng**. Nếu UX cần tránh dialog khi nội dung đã trở về đúng bản đã lưu, phải so sánh snapshot có ý nghĩa thay vì chỉ dựa vào số lần sửa.

### 2.2. Tách dirty state với đồng bộ mạng

| Tình trạng | Dirty? | Có nên chặn Back? |
| --- | --- | --- |
| Mở phiếu, chưa đổi gì | Không | Thường không |
| Sửa một trường, chưa lưu | Có | Nên có luồng xử lý rời màn hình |
| Đang ghi bản nháp và chưa có kết quả | Chưa biết có commit thành công | Không rời như thể đã lưu; xử lý đang lưu |
| Đã commit bản nháp local | Không đối với bản revision đã lưu | Thường không, dù PendingSync |
| Phiếu có PendingSync nhưng UI sạch | Không | Không chặn chỉ vì offline |
| Server đã nhận revision cũ, người dùng sửa mới | Có đối với sửa mới | Bảo vệ sửa mới; không gọi toàn bộ phiếu Synced |
| Người dùng hoàn tác mọi thay đổi về bản đã lưu | Không nếu snapshot bằng nhau | Thường không |

Một lỗi phổ biến là đặt **hasUnsavedChanges = (syncStatus != Synced)**. Công thức này làm người dùng không thể thoát màn hình khi offline dù bản nháp đã được lưu an toàn.

## 3. Thiết kế một cổng thoát màn hình (navigation guard)

Thay vì viết logic khác nhau cho nút Back hệ thống, thanh công cụ, sheet và đổi tab, nên dùng **một quyết định chung** theo trạng thái hiện tại:

~~~mermaid
flowchart TD
    LEAVE["RequestLeave(source, destination)"] --> BUSY{"Đang có thao tác nhạy cảm chưa hoàn tất?"}
    BUSY -->|Có| WAIT["Chờ hoàn tất / xử lý hủy có kiểm soát"]
    BUSY -->|Không| DIRTY{"Có thay đổi chưa lưu?"}
    DIRTY -->|Không| EXIT["Điều hướng/dismiss một lần"]
    DIRTY -->|Có| ASK["Hiện lựa chọn"]
    ASK --> STAY["Tiếp tục chỉnh sửa"]
    ASK --> SAVE["Lưu nháp"]
    ASK --> DISCARD["Bỏ thay đổi chưa lưu"]
    SAVE --> COMMIT{"Local commit thành công?"}
    COMMIT -->|Có| EXIT
    COMMIT -->|Không| ERROR["Giữ màn hình + báo lỗi"]
    DISCARD --> CLEANUP{"Đã hoàn tất rollback/cleanup cần thiết?"}
    CLEANUP -->|Có| EXIT
    CLEANUP -->|Không| ERROR
    WAIT --> DIRTY
~~~

Sơ đồ là **chính sách tham khảo**, không có nghĩa mọi app phải buộc lưu trước khi rời màn hình. Một form có autosave hoàn chỉnh có thể không cần confirm thường xuyên; một thao tác thanh toán cần quy tắc khác phiếu nháp.

### 3.1. Đầu vào của cổng thoát

Cổng thoát nên biết:

1. **Nguồn yêu cầu:** system Back, toolbar Up, Cancel, swipe sheet, đổi tab, deep link.
2. **Đích điều hướng:** quay về danh sách, mở phiếu khác, đóng modal hay đăng xuất.
3. **Dirty state:** có những trường chưa commit hay không.
4. **Trạng thái lưu:** đang Saving, Failed, Saved với revision nào.
5. **Tác vụ chưa hoàn tất:** chụp ảnh, ghi file, upload, submit, xác nhận server.
6. **Chính sách sản phẩm:** tự lưu, hỏi trước, cấm rời lúc thao tác không thể hủy, hoặc cho tiếp tục ở nền.

Nếu người dùng chọn **Lưu nháp và thoát**, cần giữ **đích điều hướng ban đầu** trong pending navigation intent cho đến khi ghi thành công. Nếu người dùng yêu cầu chuyển sang phiếu B nhưng callback sau lại pop về danh sách mặc định, đó là lỗi điều hướng dù bản nháp đã lưu.

### 3.2. State machine tránh dialog bị hiện nhiều lần

Có thể mô hình hóa:

~~~text
Editing(Clean | Dirty)
    -> ExitRequested(destination)
    -> AwaitingDecision(destination)
       -> Stay           -> Editing(Dirty)
       -> SaveAndLeave   -> Saving(destination)
           -> Saved      -> Leaving(destination)
           -> SaveFailed -> Editing(Dirty) + error
       -> DiscardAndLeave -> Discarding(destination)
           -> Discarded  -> Leaving(destination)
           -> Failed     -> Editing(Dirty) + error

Saving
    -> không mặc định coi Back là một lệnh hủy request thành công
~~~

Chỉ nên có **một yêu cầu rời màn hình đang xử lý** tại một thời điểm. Khi dialog đã mở, nhiều lần nhấn Back không được tạo nhiều dialog hoặc gửi nhiều callback pop. Khi thao tác lưu thành công và navigation bắt đầu, các nút hành động cần được vô hiệu hóa hoặc xử lý idempotent.

### 3.3. Bốn bất biến quan trọng

- **Không hiển thị Saved** khi repository chưa xác nhận commit.
- **Không đóng màn hình như đã lưu** nếu tác vụ lưu thất bại.
- **Discard chỉ bỏ phạm vi được nêu rõ**, không xóa dữ liệu đã lưu hoặc hàng đợi đồng bộ ngoài ý muốn.
- **Navigation xảy ra đúng một lần** sau khi kết quả đủ điều kiện, kể cả khi người dùng bấm nhiều lần hoặc callback đến lệch thứ tự.

## 4. Nội dung dialog: lựa chọn rõ hơn là “Có/Không”

Với form có thay đổi chưa lưu, có thể hiển thị:

> **Bạn có thay đổi chưa lưu.** Bạn muốn lưu bản nháp trước khi rời màn hình?

Các hành động:

- **Tiếp tục chỉnh sửa:** đóng dialog và ở lại.
- **Lưu nháp và thoát:** ghi vào kho bền vững, chờ kết quả, rồi rời màn hình nếu thành công.
- **Bỏ thay đổi:** chỉ bỏ những chỉnh sửa chưa được lưu, sau khi nêu rõ hậu quả.

Không dùng hai nút mơ hồ **“Có”/“Không”** khi người dùng không biết “Có” là lưu hay bỏ.

### 4.1. Chọn đúng mức xác nhận

| Tình huống | Hành vi đề xuất |
| --- | --- |
| Không có thay đổi | Back/dismiss bình thường, không hỏi |
| Thay đổi nhỏ đã autosave thực sự | Có thể thoát trực tiếp nếu local commit đã hoàn tất |
| Có sửa chưa lưu có giá trị | Hỏi rõ lưu/bỏ/ở lại |
| Đang lưu | Hiện trạng thái đang lưu, ngăn xác nhận sai; quyết định có được hủy theo hợp đồng |
| Upload nền đang chạy trên dữ liệu đã commit | Có thể cho rời UI, vẫn quản lý outbox ở nền |
| Submit có thể đã xử lý trên server | Không gọi “Hủy” nếu không có thao tác hoàn tác nghiệp vụ; giải thích đang xác minh |
| Chụp ảnh đang ghi dở | Chờ/tạm dừng và cleanup tệp theo quy trình an toàn |

Một dialog cho mỗi lần gõ trong form có autosave tốt là trải nghiệm phiền nhiễu. Nhưng **autosave được enqueue chưa đồng nghĩa đã commit**; cần xác định thời điểm thực sự đã ghi.

## 5. Android: Back hệ thống, Up và back stack

Android quản lý **task/activity back stack**; Navigation Compose hoặc Fragment Navigation còn quản lý **destination back stack** bên trong Activity. System Back thường điều hướng về trạng thái trước phù hợp, trong khi Up là điều hướng theo cấu trúc ứng dụng và có thể khác Back khi vào bằng deep link.

### 5.1. Nhiều nguồn Back nhưng một chính sách rời màn hình

| Nguồn | API/hướng triển khai | Điểm cần chú ý |
| --- | --- | --- |
| System Back/gesture | **OnBackPressedDispatcher**, Compose **BackHandler** khi phù hợp | Chỉ chặn khi thật sự có lý do |
| Thanh công cụ Up | Callback của navigation icon/toolbar | Gọi chung requestLeave, đừng pop trực tiếp khi Dirty |
| Đóng dialog | onDismissRequest theo component | Không xem dismiss dialog là bỏ form cha |
| Đổi bottom tab | Điều phối navigation event | Cần kiểm tra Dirty nếu tab change sẽ làm mất editing state |
| Deep link/notification | Router/NavController và kiểm tra quyền | Không bỏ qua guard khi rời màn hình đang chỉnh |
| Activity finish | Activity/task lifecycle | Không đặt toàn bộ logic lưu trong onDestroy |

**BackHandler** của Compose tích hợp với cơ chế Back của Activity. Nó không phải một cơ chế bảo đảm ngăn mọi cách hệ điều hành kết thúc tiến trình; cũng không thay thế lưu bền vững.

### 5.2. Ví dụ Compose: xử lý Back và toolbar cùng một chỗ

Ví dụ sau minh họa một form với trạng thái đã được tính ở ViewModel hoặc state owner:

~~~kotlin
import androidx.activity.compose.BackHandler
import androidx.compose.material3.AlertDialog
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.saveable.rememberSaveable
import androidx.compose.runtime.setValue

data class ExitUiState(
    val hasUnsavedChanges: Boolean,
    val isSaving: Boolean
)

@Composable
fun InspectionEditorExitControls(
    state: ExitUiState,
    onLeave: () -> Unit,
    onSaveAndLeave: () -> Unit,
    onDiscardAndLeave: () -> Unit
) {
    var showUnsavedDialog by rememberSaveable { mutableStateOf(false) }
    var showSavingNotice by rememberSaveable { mutableStateOf(false) }

    val requestLeave: () -> Unit = {
        when {
            state.isSaving -> showSavingNotice = true
            state.hasUnsavedChanges -> showUnsavedDialog = true
            else -> onLeave()
        }
    }

    // Khi form sạch, để navigation/framework xử lý Back thông thường.
    BackHandler(
        enabled = state.isSaving || state.hasUnsavedChanges
    ) {
        requestLeave()
    }

    // Nút này chỉ minh họa toolbar Up; UI thật đặt nó ở TopAppBar.
    TextButton(onClick = requestLeave) {
        Text("Quay lại")
    }

    if (showUnsavedDialog) {
        AlertDialog(
            onDismissRequest = { showUnsavedDialog = false },
            title = { Text("Có thay đổi chưa lưu") },
            text = { Text("Bạn muốn lưu nháp trước khi thoát?") },
            confirmButton = {
                TextButton(
                    onClick = {
                        showUnsavedDialog = false
                        onSaveAndLeave()
                    }
                ) { Text("Lưu nháp và thoát") }
            },
            dismissButton = {
                TextButton(
                    onClick = {
                        showUnsavedDialog = false
                        onDiscardAndLeave()
                    }
                ) { Text("Bỏ thay đổi") }
            }
        )
    }

    if (showSavingNotice) {
        AlertDialog(
            onDismissRequest = { showSavingNotice = false },
            title = { Text("Đang lưu bản nháp") },
            text = {
                Text("Hãy kiểm tra kết quả lưu trước khi thoát.")
            },
            confirmButton = {
                TextButton(
                    onClick = { showSavingNotice = false }
                ) { Text("Tiếp tục chỉnh sửa") }
            }
        )
    }
}
~~~

Đây là **ví dụ về lớp giao diện, không phải implementation production đầy đủ**. Các callback mang hợp đồng:

- **onLeave:** router điều hướng/dismiss khi được phép.
- **onSaveAndLeave:** state owner yêu cầu repository commit; **chỉ gọi router sau khi lưu thành công**, không pop ngay khi callback được bấm.
- **onDiscardAndLeave:** state owner hủy phần chưa lưu và hoàn tất cleanup cần thiết; **chỉ pop khi thao tác thực sự đã hoàn tất**.

Nếu màn hình hiện một dialog khi isSaving vừa chuyển sang true, production cần xử lý disable action, kết quả bất đồng bộ và trạng thái dialog để không hiển thị hai lớp xác nhận xung đột. Với một luồng phức tạp nên lưu **exit request và phase** trong state machine thay vì dùng nhiều Boolean.

**Lưu ý UX:** ví dụ chỉ có nút “Lưu nháp và thoát”, “Bỏ thay đổi” và thao tác dismiss dialog để ở lại. Trong sản phẩm thật nên có nút **“Tiếp tục chỉnh sửa”** rõ ràng, nhất là với accessibility và người dùng không biết cách đóng dialog.

### 5.3. Vì sao không bật BackHandler vô điều kiện?

Một **BackHandler(enabled = true)** đặt quá cao trong cây UI có thể chặn Back ngay cả khi màn hình sạch, hoặc tranh quyền với dialog, navigation drawer, nested destination và các thành phần cần xử lý Back trước.

Khi **không có thay đổi và không có công việc cản trở**, nên để cơ chế điều hướng bình thường được thực hiện. **BackHandler** chỉ xử lý trường hợp có quyết định nghiệp vụ cần hỏi. Với toolbar Up, cùng một requestLeave sẽ gọi **onLeave** khi sạch.

Không tự gọi **Activity.finish()** hoặc xóa toàn bộ back stack mỗi khi người dùng bấm Back ở một màn hình con. Router cần hiểu người dùng đi vào màn hình từ tab, deep link hoặc notification.

## 6. Android: predictive back và các trường hợp có modal

Android có trải nghiệm **predictive back** trên những phiên bản và target hỗ trợ: cử chỉ Back có thể hiển thị diễn tiến/preview của điểm đến trước khi hoàn tất. Tùy phiên bản Android, AndroidX Activity, Compose Navigation và kiểu destination, tích hợp animation/gesture khác nhau.

### 6.1. Guard cần hòa nhập trải nghiệm hệ thống

- Không chặn predictive back toàn app chỉ vì một màn hình có form.
- Kiểm tra chế độ **enabled** của handler khi state từ Dirty chuyển Clean.
- Cần thống nhất giữa **system gesture**, **toolbar Up** và **button Cancel**.
- Nếu phải hiện xác nhận, xem xét hành vi khi cử chỉ bị hủy giữa chừng; chỉ coi là **yêu cầu rời** khi hành động Back được hệ thống coi hoàn tất.
- Kiểm thử animation/transition trên các thiết bị/phiên bản Android được hỗ trợ, không giả định mọi library xử lý predictive back giống nhau.

**BackHandler** thông thường giúp xử lý hành động Back đã được dispatch. Nếu sản phẩm cần xử lý tiến độ gesture và animation, phải dùng API/navigation integration phù hợp với version của AndroidX và target SDK đang dùng; không tự giả định BackHandler cung cấp mọi frame của predictive animation.

### 6.2. Thứ tự ưu tiên khi có nhiều lớp UI

Ví dụ người dùng đang ở màn hình phiếu có thay đổi chưa lưu, đồng thời một dialog chọn ngày đang mở:

1. Back đầu tiên có thể cần **đóng dialog chọn ngày**, không phải rời màn hình phiếu.
2. Khi dialog đã đóng, Back tiếp theo mới xét **dirty state** của phiếu.
3. Nếu đang mở navigation drawer hoặc menu, hành vi Back cũng cần nhất quán với component.

Không đặt guard tại Activity cấp cao khiến một dialog con không thể nhận Back. Dùng cơ chế đúng phạm vi của Compose, Navigation và component tương ứng.

### 6.3. Nút bàn phím và Back

Trên một số cấu hình Android, Back khi bàn phím IME đang mở có thể được xử lý để đóng bàn phím trước, không đồng nghĩa người dùng muốn hủy form. Không tự suy luận một cử chỉ Back luôn là **ExitRequested**; test trên thiết bị và IME thực theo cấu hình ứng dụng.

## 7. iOS: NavigationStack, dismiss và giao diện modal

Trên iOS, **NavigationStack** điều hướng qua hierarchy, trong khi **sheet/fullScreenCover** là những presentation có hành vi dismiss riêng. SwiftUI cung cấp **@Environment(\.dismiss)** để yêu cầu đóng presentation hoặc quay lại trong các ngữ cảnh được hỗ trợ.

### 7.1. Dismiss không có nghĩa Discard

Ví dụ một sheet chỉnh sửa ghi chú:

~~~swift
import SwiftUI

struct InspectionEditorSheet: View {
    @Environment(\.dismiss) private var dismiss
    @State private var notes = ""
    @State private var persistedNotes = ""
    @State private var askBeforeLeaving = false

    private var hasUnsavedChanges: Bool {
        notes != persistedNotes
    }

    var body: some View {
        NavigationStack {
            Form {
                TextField("Ghi chú kiểm tra", text: $notes)
            }
            .navigationTitle("Chỉnh sửa")
            .toolbar {
                ToolbarItem(placement: .cancellationAction) {
                    Button("Đóng") {
                        requestDismiss()
                    }
                }
            }
        }
        .interactiveDismissDisabled(hasUnsavedChanges)
        .confirmationDialog(
            "Có thay đổi chưa lưu",
            isPresented: $askBeforeLeaving,
            titleVisibility: .visible
        ) {
            Button("Tiếp tục chỉnh sửa", role: .cancel) {}
            Button("Bỏ thay đổi", role: .destructive) {
                notes = persistedNotes
                dismiss()
            }
        } message: {
            Text("Nếu thoát, những thay đổi chưa lưu sẽ bị mất.")
        }
    }

    private func requestDismiss() {
        if hasUnsavedChanges {
            askBeforeLeaving = true
        } else {
            dismiss()
        }
    }
}
~~~

Đây là **ví dụ cho một sheet có buffer chỉnh sửa trong bộ nhớ**. Để xử lý dữ liệu nghiệp vụ thật cần model/repository, lưu nháp bất đồng bộ, lỗi ghi và chính sách ảnh đính kèm. Nhánh “Bỏ thay đổi” ở đây chỉ khôi phục state local về snapshot ban đầu, **không xóa bản nháp đã commit**.

**Quan trọng:** **interactiveDismissDisabled(true)** giúp ngăn người dùng dismiss sheet bằng thao tác tương tác trong những trường hợp được hỗ trợ; nó **không tự mở confirmationDialog khi người dùng cố vuốt xuống**. Dialog trong ví dụ được kích hoạt từ nút **Đóng**. Nếu sản phẩm yêu cầu hiển thị cảnh báo ngay khi vuốt sheet bị từ chối, cần xem integration UIKit thích hợp và kiểm thử thực tế.

### 7.2. Muốn vừa Lưu nháp vừa thoát?

Bổ sung hành động **Lưu nháp và đóng**:

1. Chụp snapshot nội dung đang nhập và ID bản nháp.
2. Chuyển UI sang Saving, không cho nhấn nhiều lần.
3. Gọi repository lưu bất đồng bộ.
4. Khi nhận kết quả, xác nhận **snapshot đang hiển thị vẫn là phiên bản đã lưu**.
5. Chỉ gọi **dismiss()** nếu commit thành công và không có thay đổi mới cần bảo vệ.
6. Nếu lỗi hoặc người dùng sửa trong khi lưu, tiếp tục hiển thị UI với trạng thái mới phù hợp.

Không gọi **dismiss()** trước rồi mới khởi chạy Task ghi tệp nếu việc lưu đó có thể bị hủy theo vòng đời View. Với những yêu cầu cần tiếp tục ngoài màn hình, use case/repository và scheduler cần sở hữu công việc theo thiết kế.

### 7.3. NavigationStack không giống sheet

**interactiveDismissDisabled** được dùng cho presentation như sheet; nó **không phải cơ chế chặn phổ quát mọi lần pop NavigationStack**. Cử chỉ swipe-back trong một navigation hierarchy có những giới hạn và hành vi native riêng.

Với màn hình editing đặt trong NavigationStack:

- Nút Back tùy chỉnh có thể gọi **requestLeave** thay vì pop ngay.
- Nếu quyết định dùng **navigationBarBackButtonHidden** để thay nút Back, cần kiểm tra khả năng giữ cử chỉ Back, khả năng truy cập và UX; ẩn nút Back gốc có thể ảnh hưởng hành vi swipe.
- Không hứa rằng có thể bắt mọi lần vuốt Back bằng một callback SwiftUI chung áp dụng cho mọi phiên bản iOS.
- Nếu không thể chặn một đường pop đáng tin mà sản phẩm yêu cầu bảo vệ dữ liệu, hãy ưu tiên **autosave có kiểm chứng** hoặc thiết kế trình chỉnh sửa dưới một sheet có cơ chế dismissal rõ, thay vì dựa vào giả định về gesture.

## 8. UIKit: can thiệp khi sheet bị vuốt đóng

Trong UIKit, **UIAdaptivePresentationControllerDelegate** hỗ trợ quyết định một presentation có thể dismiss và nhận thông báo người dùng cố dismiss theo cơ chế tương ứng.

Các callback liên quan:

| Callback | Vai trò |
| --- | --- |
| **presentationControllerShouldDismiss** | Cho phép hoặc từ chối dismissal tương tác phù hợp |
| **presentationControllerDidAttemptToDismiss** | Nhận thông báo khi người dùng thử dismiss nhưng bị ngăn trong trường hợp được hỗ trợ |
| **presentationControllerWillDismiss / DidDismiss** | Quan sát những chuyển đổi dismiss tương ứng |

Ví dụ vai trò delegate:

~~~swift
import UIKit

final class EditorDismissCoordinator:
    NSObject, UIAdaptivePresentationControllerDelegate {

    var hasUnsavedChanges: () -> Bool = { false }
    var showConfirmation: () -> Void = {}

    func presentationControllerShouldDismiss(
        _ presentationController: UIPresentationController
    ) -> Bool {
        return !hasUnsavedChanges()
    }

    func presentationControllerDidAttemptToDismiss(
        _ presentationController: UIPresentationController
    ) {
        showConfirmation()
    }
}
~~~

Trong ứng dụng thực, phải **gán delegate đúng presentationController**, giữ coordinator sống đủ lâu, cấu hình đúng ngữ cảnh sheet và kiểm thử phiên bản iOS. Không phải mọi kiểu presentation có cùng khả năng tương tác. Cách nối delegate với SwiftUI qua UIViewControllerRepresentable cần quản lý lifecycle cẩn thận; một delegate rơi khỏi bộ nhớ hoặc gắn sai controller có thể khiến guard không hoạt động.

**Không nhầm cơ chế sheet với UINavigationController back swipe.** UIKit navigation có cơ chế quản lý back stack và interactive transition riêng; không có một phương thức **navigationController(_:shouldPop:)** tiêu chuẩn trong UINavigationControllerDelegate để tùy tiện coi như API chính thức. Nếu chọn tự điều phối Back của navigation controller, cần thiết kế/kiểm thử kỹ thay vì can thiệp vào gesture delegate không an toàn.

## 9. Lưu bất đồng bộ trước khi điều hướng

Một thao tác lưu có thể mất thời gian vì ghi database, ảnh, mã hóa, thiếu dung lượng hoặc kiểm tra hợp lệ. Đóng màn hình ngay khi người dùng chọn **“Lưu nháp và thoát”** là sai nếu việc lưu còn chưa thành công.

### 9.1. Phân biệt yêu cầu lưu và commit thành công

~~~mermaid
sequenceDiagram
    actor U as Người dùng
    participant UI as Màn hình
    participant M as ViewModel / Model
    participant DB as Local repository
    participant NAV as Navigation
    U->>UI: Back khi có thay đổi
    UI->>M: ExitRequested(destination)
    M-->>UI: Hiện dialog xác nhận
    U->>UI: Lưu nháp và thoát
    UI->>M: SaveAndLeave
    M-->>UI: Saving
    M->>DB: Ghi snapshot và revision
    alt Commit thành công, chưa có sửa mới
        DB-->>M: Saved(revision)
        M-->>UI: Cho phép rời
        UI->>NAV: Điều hướng một lần
    else Commit thất bại
        DB-->>M: Error
        M-->>UI: SaveFailed, giữ nội dung
    else Người dùng chỉnh sửa thêm trong khi lưu
        DB-->>M: Saved(revision cũ)
        M-->>UI: Vẫn còn Dirty, ở lại
    end
~~~

**Không dùng trạng thái “đã bắt đầu ghi” như bằng chứng “đã ghi xong”.** Khi repository trả lỗi, người dùng cần thấy nội dung vẫn còn để thử lại, thay vì được đưa về danh sách mà không biết bản nháp đã mất.

### 9.2. Revision giúp chống kết quả lưu cũ

Giả sử:

~~~text
t0: notes="A", editRevision=5
t1: người dùng bấm Lưu nháp -> gửi snapshot revision 5
t2: người dùng sửa thành "AB", editRevision=6
t3: repository báo đã commit revision 5
~~~

Kết quả ở t3 chỉ chứng minh **revision 5** đã lưu; revision 6 vẫn **Dirty**. Nếu điều hướng ngay ở t3, chữ B có thể mất.

Mô hình dữ liệu có thể giữ:

~~~kotlin
data class DraftEditorUiState(
    val draftId: String,
    val notes: String,
    val editRevision: Long,
    val savedRevision: Long?,
    val isSaving: Boolean,
    val errorMessage: String? = null
) {
    val hasUnpersistedRevision: Boolean
        get() = savedRevision != editRevision
}
~~~

Thuộc tính **hasUnpersistedRevision** hữu ích khi mỗi revision đại diện một lần thay đổi thực sự cần commit. Nếu người dùng gõ rồi xóa về đúng nội dung đã lưu mà revision vẫn tăng, cách tính có thể yêu cầu confirm dù nội dung không khác; giải pháp có thể so sánh snapshot đã chuẩn hóa để quyết định **dirty UX**, còn revision dùng kiểm soát **async ordering**.

### 9.3. Pseudocode cho SaveAndLeave

~~~text
on SaveAndLeave(destination):
    nếu đang Saving/Leaving:
        bỏ qua yêu cầu lặp
    snapshot = currentEditingValues
    expectedRevision = editRevision
    pendingDestination = destination
    phase = Saving

    result = await repository.commitDraft(snapshot, expectedRevision)

    nếu result thất bại:
        phase = EditingDirty
        hiện lỗi lưu, giữ nội dung
        return

    cập nhật savedRevision từ kết quả repository

    nếu pendingDestination đã thay đổi/hủy:
        không tự điều hướng
        return

    nếu nội dung đang hiển thị vẫn là snapshot vừa commit:
        phase = Leaving
        điều hướng một lần tới pendingDestination
    ngược lại:
        phase = EditingDirty
        yêu cầu người dùng quyết định cho thay đổi mới
~~~

Đây là **thuật toán khái niệm**. Trong code thật cần cấu trúc coroutine/Task, bảo vệ concurrent events, cách giao navigation effect cho UI, transaction/version của repository, lỗi validation và xử lý hủy.

**Đừng đặt một lệnh pop ngay sau khi gọi hàm lưu không await.** Nếu code dùng callback, navigation phải nằm trong nhánh xác nhận thành công tương ứng và vẫn kiểm tra revision.

### 9.4. Lưu liên tiếp phải bảo đảm thứ tự

Nếu hai thao tác save cùng ghi một draft và hoàn tất ngược thứ tự, bản cũ có thể ghi đè bản mới. Cần một hoặc nhiều biện pháp:

- Tuần tự hóa thao tác ghi theo draft ID.
- Ghi có điều kiện **WHERE version = expectedVersion**.
- Dùng transaction trong DB để cập nhật nội dung và revision.
- Không cho callback lưu cũ tự đặt UI về Saved cho revision mới.
- Nếu có nhiều process/extension hoặc thiết bị cùng sửa, có chiến lược đồng bộ/xung đột mạnh hơn lock trong một ViewModel.

**Một mutex hoặc actor trong một process không tự bảo vệ dữ liệu khỏi một process khác hoặc backend.**

## 10. “Bỏ thay đổi” phải có nghĩa xác định

Lệnh **Discard changes** an toàn khi ứng dụng biết rõ phần nào **chưa được commit** và chỉ bỏ phần đó.

### 10.1. Discard bộ đệm của form

Ví dụ người dùng mở bản nháp local có notes="Đã vệ sinh", sửa thành "Đã vệ sinh và thay bạc đạn" nhưng chưa nhấn Lưu:

~~~text
Repository snapshot:
    notes = "Đã vệ sinh"

Editing buffer:
    notes = "Đã vệ sinh và thay bạc đạn"

Discard:
    editing buffer <- repository snapshot
    giữ nguyên bản nháp trong DB
    không thay đổi outbox đã tồn tại
~~~

Ở đây Discard là **khôi phục input chưa commit**. Không gọi deleteDraft() chỉ vì người dùng bấm “Bỏ thay đổi”.

### 10.2. Discard bản nháp đã lưu là thao tác khác

Nếu yêu cầu sản phẩm có nút **“Xóa bản nháp”**, đây là hành động tác động lên dữ liệu đã commit. Cần:

1. Xác định bản nháp có liên quan đến outbox hoặc phiên đồng bộ đang chạy không.
2. Có quyền xóa không, và xóa local có đồng nghĩa gửi yêu cầu xóa server không?
3. Có ảnh/tệp và metadata liên quan không?
4. Có khôi phục/undo được không?
5. Khi xóa thất bại hoặc process bị dừng giữa chừng, làm sao giữ dữ liệu nhất quán?

**Không gộp hai câu hỏi “Bỏ thay đổi chưa lưu” và “Xóa toàn bộ bản nháp” thành cùng một nút mơ hồ.**

### 10.3. Ảnh vừa chụp tạo bài toán cleanup

Giả sử người dùng chụp ảnh, app lưu một tệp tạm trước khi họ bấm Lưu nháp. Khi chọn Discard:

- Có thể cần xóa **tệp tạm chỉ thuộc thao tác bị bỏ**.
- Không xóa ảnh đã thuộc bản nháp commit hoặc được tham chiếu bởi phiếu khác.
- Nếu một công việc bất đồng bộ vẫn đang ghi ảnh, phải điều phối thứ tự **dừng/hoàn tất ghi → quyết định cleanup**.
- Nếu process chết giữa các bước, khi khởi động lại cần phát hiện tệp mồ côi hoặc metadata thiếu ảnh theo chính sách.

Thao tác xóa file và cập nhật DB không tự là một transaction chung. Cần thiết kế tên tệp/ID, vùng tạm, ranh giới commit và đối soát.

### 10.4. Khi nào dùng Undo thay confirm?

Với thao tác nhỏ, dễ đảo ngược và **thực sự có cơ chế hoàn tác** (ví dụ bỏ một filter tạm), Undo có thể thân thiện hơn confirm.

Với một form dài chưa lưu, thao tác có hậu quả lớn hoặc xóa dữ liệu không thể khôi phục, xác nhận rõ thường phù hợp hơn. Không đưa ra **Undo** nếu server đã thực hiện hành động không thể đảo ngược và hệ thống không hỗ trợ hoàn tác.

## 11. “Hủy thao tác” trong khi một tác vụ đang chạy

**Cancel UI**, **cancel coroutine/Task**, **hủy I/O** và **hoàn tác nghiệp vụ** là những hành động khác nhau.

| Công việc | Hủy có thể nghĩa là gì? | Điều cần kiểm tra |
| --- | --- | --- |
| Tìm kiếm đang chạy | Không cần nhận kết quả cũ, hủy request khi được hỗ trợ | Không để callback cũ cập nhật UI |
| Lưu DB local | Dừng trước commit nếu có thể, hoặc để kết quả commit được phản ánh | Commit có thực sự xảy ra không? |
| Chụp ảnh/ghi tệp | Dừng luồng camera và dọn tệp tạm sau trạng thái an toàn | Có file ghi dở không? |
| Upload ảnh | Dừng attempt hiện tại khi API cho phép | Server có thể đã nhận một phần hay toàn bộ? |
| Submit phiếu | Có thể chỉ dừng chờ phản hồi | Server có thể đã commit; cần đối soát |
| Worker/BGTask nền | Hủy lịch hoặc công việc theo API và chính sách | Outbox còn chờ không, có thao tác cần retry không? |

### 11.1. Cancellation mang tính hợp tác

Trong Kotlin coroutines và Swift concurrency, cancellation thường là tín hiệu cần được code và API sử dụng đúng cách. **Cancel không tự hoàn tác side effect đã hoàn thành**. Ví dụ client cancel HTTP request sau khi backend commit thì backend không tự xóa bản ghi.

Nếu mục tiêu là **không tiếp tục công việc vì người dùng bỏ bản nháp**, coordinator phải:

1. Gắn công việc với **draft ID/operation ID**.
2. Xác định trạng thái trước khi hủy: chưa bắt đầu, đang chạy, đã commit local, đã gửi server, đã xác nhận.
3. Áp dụng chính sách dừng phù hợp từng trạng thái.
4. Không cập nhật state từ callback cũ sau khi form đã bị discard, trừ cập nhật cần thiết cho đối soát dữ liệu thật.
5. Nếu server có thể đã ghi, không âm thầm coi thao tác được hủy thành công.

### 11.2. Race condition giữa Back, Save và Discard

Một tình huống khó:

~~~text
t0: user bấm Lưu nháp -> save revision 12 đang chạy
t1: user bấm Back
t2: dialog hỏi có muốn Bỏ thay đổi
t3: user chọn Bỏ thay đổi
t4: save revision 12 hoàn tất và cập nhật database
~~~

Nếu chỉ xóa input tại t3 rồi pop, callback t4 có thể ghi lại nội dung mà người dùng tưởng đã bỏ. Có vài thiết kế an toàn:

- **Đang Saving thì không cho Discard ngay**; hiển thị “Đang lưu” và chờ biết commit thành công/thất bại, sau đó hỏi lại nếu vẫn cần.
- Nếu nghiệp vụ yêu cầu hủy đang lưu, repository phải có **cancellation/rollback protocol** rõ, thực thi có tuần tự hoặc phiên bản hóa, không chỉ cancel UI Task.
- Nếu save đã commit và người dùng yêu cầu xóa **bản nháp đã lưu**, đó là một hành động delete riêng, có transaction và chính sách tác vụ nền.

**Giải pháp cho bài học cơ bản:** khi Saving, tạm chặn yêu cầu rời có thể làm mất dữ liệu và yêu cầu người dùng chờ kết quả; chỉ xử lý Discard sau khi trạng thái commit đã xác định.

### 11.3. Khi chuyển màn hình không nên hủy tác vụ bền vững

Một công việc đồng bộ đã ghi vào outbox có thể cần tiếp tục sau khi màn hình đóng. Nếu người dùng bấm Back mà ViewModel tự hủy toàn bộ work hoặc xóa outbox, dữ liệu đã lưu có thể không bao giờ được gửi.

Mô hình phù hợp:

~~~text
Editor UI có thể đóng
     |
     v
Repository vẫn giữ LocalSaved + Outbox Pending
     |
     v
Worker/BackgroundTasks tiếp tục theo chính sách OS
     |
     v
Khi app/màn hình mở lại: đọc trạng thái thực
~~~

**Đóng giao diện không đồng nghĩa hủy ý định đồng bộ đã commit.**

## 12. Một cổng điều hướng dùng chung với nhiều nguồn yêu cầu

Một màn hình có thể bị rời qua cả Back, Up, Cancel, đổi tab và deep link. Nếu mỗi đường có chính sách khác nhau, người dùng có thể vượt qua xác nhận bằng một thao tác khác.

### 12.1. Tách navigation request khỏi lệnh thực thi navigation

Một mô hình:

~~~kotlin
sealed interface LeaveDestination {
    data object Previous : LeaveDestination
    data object InspectionList : LeaveDestination
    data class InspectionDetail(val id: String) : LeaveDestination
    data object Login : LeaveDestination
}

data class PendingLeaveRequest(
    val requestId: String,
    val destination: LeaveDestination
)
~~~

Các type này mô tả **ý định**, không tự gọi NavController.popBackStack hoặc SwiftUI dismiss. State owner kiểm tra dirty/saving, giữ pending request, rồi khi được phép phát **navigation effect** cho router. Cần cơ chế tránh effect được tiêu thụ hai lần khi UI tái tạo.

### 12.2. Đừng dùng trạng thái Boolean navigateNow không có điều kiện

Nếu state giữ **navigateNow = true** và màn hình quan sát lại sau recreation, navigation có thể xảy ra lần nữa. Có thể chọn:

- Một effect channel/queue có cơ chế tiêu thụ xác định.
- Router/coordinator nhận một **request ID** và chỉ áp dụng một lần.
- Điều hướng theo state nghiệp vụ có idempotency rõ khi hợp lý.

Không có một event API duy nhất đúng cho mọi framework. Quan trọng là tách **trạng thái đang tồn tại** khỏi **hành động một lần** và xác định vòng đời của mỗi thứ.

### 12.3. Giữ đúng đích nếu người dùng đổi ý

Ví dụ người dùng đang sửa phiếu A và nhấn một notification mở phiếu B. Hệ thống hỏi lưu phiếu A trước khi rời; sau khi save hoàn tất phải mở **B**, không mặc định pop về danh sách.

Nếu trong lúc dialog mở người dùng nhấn một deep link khác:

1. Có thể **bỏ qua** yêu cầu thứ hai cho đến khi giải quyết yêu cầu đầu.
2. Hoặc **thay pending destination** theo quy tắc mới nhất.
3. Hoặc mở một queue event với chính sách ưu tiên minh bạch.

Đừng để hai yêu cầu cùng gọi router khiến back stack bị pop hai lần hoặc đi tới màn hình ngoài ý định.

### 12.4. Logout và chuyển tài khoản

Một yêu cầu đăng xuất không chỉ là Back:

- Nếu có input Dirty, cần bảo vệ nội dung theo chính sách tài khoản.
- Nếu có bản nháp local và outbox, phải xác định quy tắc xóa/giữ, quyền truy cập và tách dữ liệu giữa tài khoản.
- Token bị thu hồi có thể khiến đồng bộ cần xác thực lại, nhưng **không mặc định xóa phiếu người dùng đã lưu**.
- Việc chuyển tài khoản không được hiển thị dữ liệu nhạy cảm của tài khoản trước.

Một dialog “Bỏ thay đổi” không được quyền tự xóa dữ liệu đã commit của toàn bộ tài khoản.

## 13. Dismiss lớp UI con khác với rời editor

Trong một màn hình chỉnh phiếu có thể có nhiều lớp:

~~~text
Editor screen
  + Camera permission explanation
  + Date picker dialog
  + Attachment action sheet
  + Full-screen image preview
  + Nested subform
~~~

Khi Back hoặc dismiss:

1. Đóng **lớp UI trên cùng** đang được mở nếu hành vi hệ thống/thiết kế yêu cầu.
2. Chỉ khi request thực sự định rời **editor chính**, mới xét dirty state của editor.
3. Khi nested subform có thay đổi chưa lưu riêng, cần kiểm tra scope đó trước, không bỏ qua bằng một Back trực tiếp của editor cha.

### 13.1. Hai cấp dữ liệu chưa lưu

Ví dụ editor cha quản lý phiếu, nested modal chỉnh thông số động cơ. Modal có buffer chưa commit vào phiếu cha:

~~~text
Repository: phiếu đã lưu, revision 5
Editor parent: ghi chú đã sửa, chưa lưu local
Motor subform: thông số mới, chưa áp dụng vào parent
~~~

Khi dismiss **Motor subform**, dialog có thể chỉ hỏi về thông số chưa áp dụng vào parent. Nếu người dùng chọn **Áp dụng**, dữ liệu chuyển thành thay đổi **Dirty của editor cha**, chưa chắc đã được ghi DB. Khi người dùng rời editor cha, cần hỏi tiếp về những thay đổi chưa lưu ở cấp phiếu.

**Apply trong subform không nhất thiết bằng Save Draft của phiếu**; đặt tên hành động và thông báo theo đúng mốc dữ liệu.

### 13.2. Modal luôn có thể bị hệ điều hành chấm dứt

Guard không bảo vệ khỏi mọi lần process death. Nếu một subform chứa dữ liệu dài có giá trị, cần cơ chế autosave hoặc lưu bền vững phù hợp, không chỉ giữ trong State/@State.

## 14. Back stack, deep link và đường khôi phục

### 14.1. Android task stack và destination stack

Trong một ứng dụng single-Activity dùng Navigation Compose, back stack destination do NavController quản lý. Nhưng khi deep link, notification hoặc Activity ngoài app mở màn hình, task stack có thể khác. Một lệnh **popBackStack()** có thể không có destination trước đó.

Vì vậy:

- Xác định hành vi **Back** tại màn hình được mở trực tiếp.
- Phân biệt **Up** theo cấu trúc ứng dụng nếu cần.
- Khi guard cho phép rời, để router chọn **pop**, điều hướng đến parent hay đóng Activity theo tình huống.
- Không tạo một màn hình danh sách mới trên mỗi lần Back dẫn đến nhiều bản sao không cần thiết.

### 14.2. iOS NavigationStack và state khôi phục

SwiftUI **NavigationStack** có thể điều hướng theo path; một coordinator có thể quản lý path theo thiết kế. Nhưng không được coi mọi thao tác swipe-back hay thay đổi path đều tự được guard ngăn đúng nếu chưa kiểm thử API và phương án sở hữu path.

Nếu một form quan trọng phải cho phép người dùng rời bằng cử chỉ native, hãy thiết kế **lưu nháp đáng tin cậy** hoặc một pattern presentation được hỗ trợ rõ hơn; tránh can thiệp không ổn định vào UIKit gesture internals.

### 14.3. Khôi phục sau process death không phải “Back”

Khi Android/iOS kết thúc process, không có bảo đảm ứng dụng nhận callback Back hoặc dismiss để kịp hỏi lưu. Lúc mở lại:

~~~text
Khởi tạo app/screen
  -> nhận draft ID từ route/saved UI state nếu có
  -> tra repository xem draft tồn tại không
  -> nạp nội dung và trạng thái lưu thực
  -> khôi phục UI state nhỏ khi được hỗ trợ
  -> yêu cầu refresh/đồng bộ khi phù hợp
~~~

Không tạo bản nháp mới mỗi lần onCreate/body xuất hiện nếu nghiệp vụ đang khôi phục phiếu cũ. Mọi dữ liệu đã báo “Đã lưu” phải tồn tại trong kho bền vững, không chỉ trong ViewModel hoặc ObservableObject.

### 14.4. Đừng xem scenePhase/onStop/onDestroy là cơ hội cuối

Android **onDestroy** không được bảo đảm trước khi process bị thu hồi. iOS **applicationWillTerminate** cũng không được bảo đảm trong nhiều tình huống. Do đó:

- Lưu theo mốc nghiệp vụ và autosave có kiểm chứng khi cần.
- Back/dismiss guard bảo vệ thao tác **chủ động rời màn hình**.
- Repository/outbox bảo vệ khi hệ điều hành chấm dứt process bất ngờ.

Đây là ba lớp phòng vệ bổ sung, không thay thế nhau.

## 15. Ví dụ xuyên suốt: phiếu kiểm tra ngoại tuyến

Giả sử kỹ thuật viên kiểm tra thiết bị **EQ-204**, nhập ghi chú và chụp hai ảnh khi mất mạng. Ứng dụng có:

- Màn hình danh sách phiếu.
- Màn hình chỉnh sửa phiếu.
- Modal chọn ảnh.
- Kho cục bộ và outbox đồng bộ.
- Backend xác nhận phiếu.

### 15.1. Trạng thái mẫu

~~~kotlin
enum class LocalSaveStatus {
    Dirty, Saving, Saved, Failed
}

enum class SyncStatus {
    NotQueued, Pending, Syncing, Synced, Conflict, NeedsAuth
}

data class InspectionEditorState(
    val draftId: String,
    val deviceCode: String,
    val notes: String,
    val photoIds: List<String>,
    val editRevision: Long,
    val savedRevision: Long?,
    val serverAckRevision: Long?,
    val localSaveStatus: LocalSaveStatus,
    val syncStatus: SyncStatus,
    val errorMessage: String? = null
)
~~~

**Trạng thái LocalSaveStatus và SyncStatus là hai trục khác nhau.** Một phiếu có thể Saved + PendingSync, hoặc Saved + NeedsAuth. Dùng revision/ID để bảo đảm **Synced** chỉ đúng với bản mà backend đã xác nhận.

### 15.2. Ba đường rời màn hình

| Tình huống | Hành vi điều hướng | Hành vi dữ liệu |
| --- | --- | --- |
| Mới mở phiếu, không sửa | Back về danh sách bình thường | Không có gì cần commit |
| Sửa ghi chú, chưa lưu, bấm Back | Hiện lựa chọn Lưu nháp/Bỏ/Ở lại | Lưu chỉ sau commit; Discard chỉ bỏ buffer chưa commit |
| Nhấn Lưu nháp, commit thành công; mạng vẫn offline | Back bình thường | Phiếu và ảnh vẫn local, outbox giữ trạng thái khi cần |

### 15.3. Bài toán mất phản hồi sau khi Submit

~~~mermaid
sequenceDiagram
    actor U as Kỹ thuật viên
    participant ED as Editor
    participant DB as DB + Outbox
    participant WM as Worker / BackgroundTask
    participant API as Backend
    U->>ED: Lưu nháp
    ED->>DB: Commit phiếu và metadata
    DB-->>ED: Saved(local)
    U->>ED: Hoàn tất
    ED->>DB: Ghi outbox với operationID
    DB-->>ED: PendingSync
    U->>ED: Back
    ED-->>U: Về danh sách, không xóa outbox
    Note over ED,WM: Có thể xảy ra process death
    WM->>DB: Đọc yêu cầu chờ
    WM->>API: Gửi operationID ổn định
    alt Có xác nhận hợp lệ
        API-->>WM: Accepted
        WM->>DB: Synced(revision)
    else Server xử lý nhưng phản hồi mất
        API-->>WM: Timeout/unknown
        WM->>DB: Giữ pending và đối soát/retry
    end
~~~

Người dùng được phép rời màn hình khi bản nháp đã lưu cục bộ, trừ khi có **yêu cầu nghiệp vụ cụ thể khác**. Hệ điều hành quyết định khi nào công việc nền có cơ hội chạy. **Đã enqueue không đồng nghĩa đã đồng bộ**.

### 15.4. Khi dùng giải pháp đa nền tảng

Flutter, React Native hay Kotlin Multiplatform có thể chia sẻ ý tưởng **dirty state, navigation guard, repository và business rules**. Nhưng:

- Android có Back dispatcher, gesture và các cơ chế navigation riêng.
- iOS có sheet dismissal, NavigationStack, scene lifecycle và gesture khác.
- Mỗi platform cần adapter cho permission, picker, background scheduling và trạng thái process.

Không áp dụng nguyên xi cách chặn Back của Android cho swipe-back iOS rồi cho rằng UX và an toàn dữ liệu giống nhau.

## 16. Khả năng tiếp cận và trải nghiệm người dùng

Một guard đúng dữ liệu nhưng gây khó chịu hoặc khó sử dụng vẫn là thiết kế chưa tốt.

### 16.1. Văn bản có nghĩa và nhất quán

- Đặt tên nút **“Bỏ thay đổi”** khi chỉ bỏ phần chưa lưu.
- Đặt tên **“Xóa bản nháp”** khi xóa dữ liệu đã commit, có hậu quả khác.
- Thông báo **“Đã lưu trên thiết bị”** khi chỉ có local commit.
- Không dùng **“Thoát và hủy”** nếu thao tác submit có thể đã được server ghi nhận.
- Khi lỗi lưu, nói rõ **“Chưa lưu được; bạn vẫn có thể tiếp tục chỉnh sửa”** khi điều đó thực sự đúng.

### 16.2. Điều hướng không phụ thuộc vào gesture

Người dùng sử dụng screen reader, bàn phím, switch control hoặc thao tác trợ năng cần có hành động rõ ràng. Nếu bạn chỉ xử lý **swipe sheet** mà không cung cấp nút Đóng/Cancel phù hợp, một số người dùng khó hoàn tất luồng.

Dialog nên có:

- Tiêu đề nêu rõ **có thay đổi chưa lưu**.
- Hành động lưu/bỏ/ở lại với nhãn dễ hiểu.
- Trạng thái bận và disabled button nhất quán.
- Quản lý focus, thông báo lỗi và accessibility semantics phù hợp.

### 16.3. Không xác nhận quá thường xuyên

Nếu người dùng rời một form không đổi gì mà vẫn luôn thấy dialog, họ có thể quen bấm bỏ qua vô thức. Guard chỉ nên kích hoạt khi **có rủi ro mất dữ liệu thật**. Autosave đáng tin có thể giảm số lần xác nhận, nhưng cần đo lỗi ghi và cho biết thay đổi nào chưa commit.

## 17. Ma trận kiểm thử Back, dismiss và dữ liệu chưa lưu

| ID | Điều kiện/thao tác | Kỳ vọng |
| --- | --- | --- |
| NAV-01 | Mở phiếu, không thay đổi, nhấn toolbar Up | Điều hướng bình thường, không hỏi |
| NAV-02 | Form Dirty, system Back trên Android | Hiện lựa chọn rõ, chưa pop |
| NAV-03 | Form Dirty, toolbar Up | Dùng cùng chính sách với system Back |
| NAV-04 | Form Dirty, chọn Tiếp tục chỉnh sửa | Ở lại, giữ nguyên input và focus hợp lý |
| NAV-05 | Form Dirty, chọn Bỏ thay đổi | Chỉ bỏ buffer chưa commit; bản nháp đã lưu còn |
| NAV-06 | Form Dirty, chọn Lưu nháp và thoát | Chỉ rời sau local commit thành công |
| NAV-07 | Repository trả lỗi lưu | Không rời như đã lưu; giữ nội dung và hiển thị lỗi |
| NAV-08 | Người dùng sửa thêm trong khi Saving | SaveSucceeded cũ không làm mất sửa mới |
| NAV-09 | Back liên tiếp khi dialog mở | Không nhân đôi dialog hoặc pop nhiều lần |
| NAV-10 | Đang Saving, người dùng bấm Back | Không giả định cancel đồng nghĩa rollback; xử lý trạng thái bận |
| NAV-11 | Android keyboard đang mở | Back/IME và guard không tranh chấp gây mất form |
| NAV-12 | Android predictive-back gesture | Hành vi nhất quán với trạng thái Dirty/Clean và API được hỗ trợ |
| NAV-13 | Dialog chọn ngày mở trong editor Dirty | Back đóng dialog theo thiết kế trước khi xét editor |
| NAV-14 | iOS sheet Dirty, vuốt xuống | Bị ngăn theo policy; không hứa dialog tự hiện |
| NAV-15 | iOS sheet Dirty, nút Đóng | Hiện dialog do ứng dụng kích hoạt |
| NAV-16 | iOS NavigationStack swipe-back | Không có đường mất dữ liệu ngoài ý muốn; kiểm thử trên iOS mục tiêu |
| NAV-17 | Đổi tab hoặc deep link rời editor Dirty | Cùng guard và giữ đúng destination sau confirm |
| NAV-18 | Mở editor từ notification | Back/Up hợp lý, không xóa toàn stack nhầm |
| NAV-19 | LocalSaved nhưng PendingSync | Cho rời UI, outbox không bị xóa |
| NAV-20 | Server đã commit, client mất response | Retry/đối soát không tạo phiếu trùng |
| NAV-21 | Process bị kill sau khi đã commit | Mở lại đọc bản nháp/ảnh từ kho bền vững |
| NAV-22 | Process bị kill trước khi commit | Không khẳng định “Đã lưu” đối với dữ liệu chưa ghi |
| NAV-23 | Modal con Dirty, editor cha cũng Dirty | Mỗi mức có phạm vi xác nhận riêng |
| NAV-24 | Cùng draft được sửa ở hai scene/process | Có version/conflict handling, không silently overwrite |
| NAV-25 | Accessibility/screen reader | Hành động ở lại/lưu/bỏ rõ và có thể kích hoạt |

### 17.1. Test bằng fake repository

Không chỉ test UI bằng cách chờ một số giây cố định. Một fake repository có thể **giữ lệnh save**, trả về lỗi hoặc thành công theo thời điểm test chỉ định:

~~~text
Given:
    notes="A", savedRevision=4, editRevision=5
    pending exit = Previous

When:
    SaveAndLeave -> repository chưa trả kết quả

Expect:
    vẫn ở màn hình, phase=Saving

When:
    người dùng sửa notes="AB", editRevision=6
    repository trả SaveSucceeded(revision=5)

Expect:
    vẫn ở editor, revision 6 là Dirty
    không gọi router.leave
~~~

Ca khác:

~~~text
Given:
    notes="A", editRevision=5, savedRevision=4

When:
    SaveAndLeave
    repository trả Error("no space")

Expect:
    editor không biến mất
    giữ notes="A"
    hiển thị SaveFailed và cách thử lại
~~~

**Đừng coi một screenshot dialog là đủ kiểm thử lưu.** Cần xác minh thực sự repository được/không được gọi và router được gọi đúng số lần.

### 17.2. Kiểm thử thiết bị thật

Android:

- Dùng cả Back button/gesture, toolbar Up, dialog và IME.
- Thử những phiên bản có predictive back mà ứng dụng hỗ trợ.
- Xoay màn hình, chuyển nền và mô phỏng process restart theo cách thử nghiệm phù hợp.

iOS:

- Thử sheet drag, nút Đóng, NavigationStack back/swipe và trình duyệt/notification mở deep link.
- Trên iPad, thử hai scene/cửa sổ nếu ứng dụng hỗ trợ.
- Thử hệ điều hành suspend/terminate và khôi phục từ kho bền vững.

Kiểm thử gesture và background trên Simulator/emulator hữu ích, nhưng cần **thiết bị thật** cho hành vi OS, touch interaction và hiệu năng chính.

## 18. Những sai lầm thường gặp

**“Back và Cancel luôn có nghĩa xóa form.”** Sai. Phải theo hợp đồng sản phẩm và phạm vi thay đổi chưa lưu.

**“PendingSync nghĩa là chưa lưu.”** Sai. LocalSaved và Synced là hai mốc khác nhau.

**“Người dùng từng chạm TextField thì luôn Dirty.”** Sai. Dữ liệu có thể đã lưu hoặc được hoàn tác về snapshot trước.

**“Chặn mọi Back bằng handler toàn ứng dụng sẽ an toàn hơn.”** Sai. Có thể phá navigation của dialog, drawer, root stack và predictive back.

**“System Back và toolbar Up chắc chắn giống nhau.”** Không luôn đúng, đặc biệt khi đi vào từ deep link hay task khác.

**“Có dialog thì dữ liệu sẽ không mất khi hệ điều hành kill process.”** Sai. Dialog chỉ bảo vệ thao tác rời chủ động.

**“Bấm Lưu nháp là có thể đóng màn hình ngay.”** Sai nếu repository chưa commit.

**“Cancel coroutine đồng nghĩa rollback database/server.”** Sai. Tác động đã commit có thể vẫn còn.

**“Bỏ thay đổi đồng nghĩa xóa toàn bộ draft.”** Sai. Hai hành động cần tên và hợp đồng riêng.

**“interactiveDismissDisabled tự bật dialog khi vuốt sheet.”** Sai. Nó chủ yếu ngăn dismissal tương tác.

**“interactiveDismissDisabled chặn mọi swipe-back trong NavigationStack.”** Sai. Sheet dismissal khác navigation pop.

**“Có thể tự gắn một delegate không chuẩn để chặn mọi pop UIKit.”** Không đáng tin và có thể gây hỏng interactive transition.

**“Back luôn cần chờ upload hoàn tất.”** Sai. Nếu phiếu đã lưu và outbox bền vững, công việc nền có thể tiếp tục theo chính sách.

**“Đặt onDestroy/applicationWillTerminate để lưu là đủ.”** Sai. Các callback không được bảo đảm trước mọi lần process chết.

**“SaveSucceeded cũ có thể cho rời dù người dùng đã sửa thêm.”** Sai. Phải kiểm tra snapshot/revision.

**“Đóng sheet con nghĩa là đã commit phiếu cha.”** Sai. Một bước Apply trong subform có thể chỉ sửa buffer của form cha.

## 19. Quy trình thiết kế một màn hình chỉnh sửa an toàn

1. **Liệt kê mọi đường rời:** Back, Up, Close, Cancel, gesture, đổi tab, deep link, logout.
2. **Phân loại dữ liệu:** UI tạm, buffer chưa commit, local draft, ảnh, outbox, trạng thái remote.
3. **Định nghĩa dirty state** từ snapshot hoặc revision có ý nghĩa, tránh nhầm với PendingSync.
4. **Thiết kế một cổng quyết định chung** cho các đường rời làm mất editor.
5. **Viết nội dung xác nhận rõ**: Ở lại, Lưu nháp và thoát, Bỏ thay đổi.
6. **Định nghĩa hành vi lúc Saving:** không cho discard race nếu chưa có cơ chế rollback được kiểm chứng.
7. **Chỉ điều hướng sau commit hoặc discard thành công**, giữ pending destination và chống thực thi hai lần.
8. **Tách công việc nền khỏi UI**, outbox giữ ý định gửi đã commit.
9. **Kiểm thử Android/iOS theo cơ chế native**; không giả định gesture/back stack tương đương.
10. **Kiểm thử process death, lỗi ghi và mạng yếu** để đảm bảo UI nói đúng dữ liệu thật.

### Checklist trước khi merge

- [ ] Back/dismiss/Cancel/Discard/Save Draft có ý nghĩa sản phẩm rõ.
- [ ] Có một nguồn sự thật cho bản nháp đã lưu và editing buffer rõ ràng.
- [ ] Dirty không dựa đơn thuần vào tình trạng offline hay một cờ từng tương tác.
- [ ] Khi Clean, điều hướng không bị chặn vô cớ.
- [ ] Mọi đường rời editor chủ động tuân thủ chính sách nhất quán.
- [ ] Có xử lý dialog lặp, nhiều click, pending destination và navigation effect một lần.
- [ ] SaveAndLeave await commit, kiểm tra revision và xử lý lỗi.
- [ ] Discard không xóa dữ liệu đã commit nếu chưa có hành động delete riêng.
- [ ] File ảnh/tệp tạm và công việc đang chạy có chính sách cleanup.
- [ ] Back lúc Saving không tự suy ra rollback thành công.
- [ ] Android gesture/IME/predictive back được kiểm tra theo API hỗ trợ.
- [ ] iOS sheet swipe và NavigationStack back được kiểm tra riêng.
- [ ] Outbox không bị hủy chỉ vì editor đóng.
- [ ] App vẫn phục hồi bản nháp đã commit sau process death.
- [ ] Test unit, UI, integration và accessibility đều có.

## 20. Bài tập thực hành

### Bài 1 — Phân biệt các hành động

Ứng dụng có ba nút **Đóng**, **Bỏ thay đổi**, **Xóa bản nháp**. Bản nháp đã lưu local có notes="A", người dùng đang nhập "AB", outbox đang PendingSync cho bản revision trước. Hãy mô tả chính xác hậu quả dữ liệu của từng nút. Nút nào cần xác nhận khi Dirty? Nút nào là hành động phá hủy dữ liệu đã commit?

### Bài 2 — Dirty state

Người dùng mở phiếu, gõ thêm ba ký tự rồi xóa ba ký tự đó để trở về nội dung ban đầu. **editRevision** tăng, nhưng snapshot bằng bản đã lưu. Có nên bắt buộc hiện dialog khi Back không? Hãy đề xuất công thức dirty phù hợp và mô tả khi nào revision vẫn cần được giữ.

### Bài 3 — Android BackHandler

Một màn hình Compose dùng **BackHandler(enabled=true)** ở cấp Activity, luôn gọi popBackStack. Khi date picker mở hoặc bàn phím đang hiển thị, Back làm mất form. Hãy nêu cách tổ chức phạm vi handler, điều kiện enabled và sử dụng cùng requestLeave cho toolbar Up.

### Bài 4 — iOS sheet và swipe-back

Một sheet SwiftUI có **interactiveDismissDisabled(hasUnsavedChanges)**. Product manager yêu cầu khi vuốt xuống phải tự động hiện confirmation dialog. Tại sao property này chưa đủ? Hãy đề xuất lựa chọn UX/API phù hợp và phân biệt với Back gesture trong NavigationStack.

### Bài 5 — SaveAndLeave bị race

Người dùng nhấn Lưu nháp và thoát ở revision 8, repository đang ghi. Trong lúc chờ, họ sửa thêm thành revision 9. Repository trả thành công cho revision 8. UI có được dismiss không? Hãy viết trạng thái và điều kiện cần kiểm tra.

### Bài 6 — Hủy upload

Client gửi một phiếu, server đã commit nhưng phản hồi bị mất. Người dùng bấm Back và chọn Cancel. Vì sao không thể chắc chắn server đã bỏ thao tác? Outbox và operation ID cần làm gì khi app được mở lại?

### Bài 7 — Modal lồng nhau

Trong editor phiếu chính, có modal chỉnh thông số máy. Modal chưa Apply, editor cha cũng Dirty. Người dùng Back hai lần. Hãy mô tả thứ tự xử lý và phân biệt **Apply trong modal** với **Save Draft của phiếu chính**.

### Bài 8 — Deep link

Người dùng đang sửa phiếu A, nhấn notification mở phiếu B. Guard hiện dialog, người dùng chọn Lưu nháp và thoát. Sau commit, app lại pop về danh sách thay vì mở B. Hãy chỉ ra lỗi state và đề xuất cách giữ pending destination.

### Bài 9 — Thiết kế kiểm thử

Hãy xây ít nhất tám test cho màn hình editor có lưu bất đồng bộ, permission camera, ảnh tạm, outbox và deep link. Phân loại test reducer/ViewModel, UI, integration/thiết bị thật; nêu tiêu chí PASS.

<details>
<summary>Gợi ý tự đối chiếu</summary>

**Bài 1:** Đóng khi Dirty cần xử lý thay đổi chưa lưu theo policy. Bỏ thay đổi chỉ khôi phục buffer "AB" về "A", giữ draft và outbox đã commit. Xóa bản nháp là một hành động phá hủy dữ liệu đã lưu, cần quyền, xác nhận và xử lý liên hệ outbox/ảnh.

**Bài 2:** Nếu snapshot hiện hành thật sự bằng bản đã lưu theo quy tắc normalization, thường không cần hỏi. Revision vẫn cần theo dõi kết quả lưu bất đồng bộ và thứ tự event; không dùng số lần gõ làm dirty UX duy nhất.

**Bài 3:** Handler chỉ bật khi Dirty/Saving thực sự cần guard, không chiếm Back toàn Activity. Cho dialog/IME được xử lý theo cơ chế đúng phạm vi. Toolbar Up gọi cùng requestLeave, không pop thẳng.

**Bài 4:** interactiveDismissDisabled chặn dismiss tương tác nhưng không tự hiện dialog. Có thể cung cấp nút Đóng mở confirmation; nếu cần phản hồi khi thử kéo sheet, cân nhắc delegate UIKit đúng ngữ cảnh và kiểm thử. Không xem cách này là công cụ chặn mọi NavigationStack pop.

**Bài 5:** Không dismiss như đã lưu vì revision 9 còn Dirty. Cập nhật savedRevision=8, giữ input 9, hiển thị trạng thái thích hợp; chỉ rời khi bản hiện hành được commit hoặc user chấp nhận Discard theo policy.

**Bài 6:** Cancellation phía client không đảo ngược commit backend. Giữ operation ID ổn định trong outbox, đối soát/retry an toàn với idempotency để không tạo phiếu trùng.

**Bài 7:** Back đầu tiên xử lý modal con; Discard chỉ bỏ buffer modal hoặc Apply chuyển thay đổi vào editor cha. Back tiếp theo mới xử lý Dirty của editor cha. Apply không tự là DB commit.

**Bài 8:** Guard đã quên destination gốc. Lưu PendingLeaveRequest(destination=InspectionDetail("B")), sau khi commit thành công và request còn hợp lệ, router thực hiện đúng mục tiêu một lần.

**Bài 9:** Test clean Back, dirty confirmation, Stay, discard scope, save failure, save revision cũ, nhiều Back liên tiếp, camera permission bị từ chối, file ảnh tạm, pending outbox, deep link và process restart. PASS khi dữ liệu đã commit giữ nguyên, chưa commit không bị mất ngoài ý muốn và navigation chỉ diễn ra khi được phép.

</details>

## Tổng kết

**Back, Up và dismiss là yêu cầu điều hướng; Cancel, Discard và Save Draft là quyết định về dữ liệu.** Thiết kế đúng phải phân biệt chúng, phát hiện **thay đổi chưa lưu** từ nguồn state đáng tin, áp dụng một cổng rời màn hình nhất quán và chỉ điều hướng sau khi điều kiện lưu/bỏ đã được xác nhận. Trên Android, dùng Back dispatcher/Navigation Compose đúng phạm vi, không chặn gesture hệ thống vô điều kiện; trên iOS, phân biệt sheet dismissal với NavigationStack back và không giả định interactiveDismissDisabled tự bật cảnh báo. Với ứng dụng ngoại tuyến, phiếu đã **LocalSaved** được phép rời UI dù còn **PendingSync**, vì outbox và công việc nền có vòng đời riêng. Cuối cùng, cancellation không tự rollback những side effect đã commit, còn process death không gửi một callback chắc chắn để hỏi lưu. Vì vậy, **guard điều hướng**, **repository bền vững**, **revision/idempotency** và **kiểm thử theo vòng đời** phải phối hợp để người dùng không mất công việc và hệ thống không tạo trạng thái sai.
