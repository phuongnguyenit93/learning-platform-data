# Truyền đạt lỗi và trạng thái đồng bộ qua nhiều dấu hiệu

## Mục tiêu học tập

Trong chương **Khả năng tiếp cận** của lộ trình phát triển ứng dụng Android bằng Kotlin và Jetpack Compose, bài này giải quyết một yêu cầu thực tế: **người học phải hiểu bản nháp đã được lưu hay chưa, có đang chờ mạng/đồng bộ hay không, lỗi xảy ra ở đâu và cần làm gì tiếp theo — ngay cả khi họ không phân biệt được màu sắc hoặc đang sử dụng TalkBack**.

Sau bài học, bạn có thể:

1. Phân biệt **đang lưu cục bộ**, **đã lưu trong Room**, **đang chờ đồng bộ**, **đang gửi**, **đã được máy chủ xác nhận** và **gặp lỗi**; không gọi tất cả là “đã lưu”.
2. Dùng ít nhất ba lớp tín hiệu bổ trợ: **chữ có nghĩa**, **biểu tượng/hình thức trực quan** và **thông tin cho công nghệ hỗ trợ**; thêm **hành động khắc phục** khi có lỗi.
3. Viết một Composable trạng thái đồng bộ nhận dữ liệu bất biến, hiển thị nhãn, mô tả, biểu tượng, màu theo theme và nút **Thử lại** phù hợp.
4. Dùng semantics của Compose như `liveRegion`, `error`, nhãn hành động và semantics mặc định của Material 3 đúng ngữ cảnh.
5. Kết nối trạng thái UI với ViewModel, Room và WorkManager mà không diễn giải sai ý nghĩa của `WorkInfo.State`.
6. Thiết kế thông báo không spam người dùng TalkBack mỗi lần phần trăm tiến trình đổi, không tự chuyển focus vô lý và không để một Snackbar thoáng qua là nơi duy nhất chứa lỗi.
7. Kiểm thử bằng Compose UI Test, TalkBack, tăng cỡ chữ, đổi màu/độ tương phản và tình huống mất mạng hoặc đồng bộ thất bại.

**Tình huống xuyên suốt:** ứng dụng học ngoại tuyến có **Sổ tay**. Người dùng mở ghi chú ID `42`, sửa nội dung và bấm **Lưu**. Ứng dụng ghi bản nháp vào Room trước, sau đó WorkManager đồng bộ lên máy chủ khi đủ điều kiện mạng. Màn hình cần cho biết điều gì **đã xảy ra thật**, thay vì chỉ hiển thị một chấm xanh hoặc một icon quay.

---

## 1. Bắt đầu bằng hợp đồng trạng thái, không bắt đầu bằng màu

Có hai công đoạn độc lập:

1. **Lưu tại thiết bị**: ghi dữ liệu vào Room và nhận kết quả thành công/thất bại từ thao tác lưu.
2. **Đồng bộ với máy chủ**: xếp lịch/chờ điều kiện, thực hiện request, xử lý retry và nhận xác nhận theo hợp đồng API.

Đây không phải cùng một mốc. Một bản nháp có thể **đã an toàn trên máy nhưng chưa được gửi lên server**. Ngược lại, nếu ghi Room thất bại, việc hiển thị “Đã lưu” chỉ vì người dùng đã bấm nút Lưu là thông tin sai.

### 1.1. Các tình huống người dùng cần phân biệt

| Tình huống thực | Thông điệp nên thấy | Tín hiệu trực quan bổ sung | Hành động phù hợp |
|---|---|---|---|
| Bản nháp đang ghi vào Room | **Đang lưu vào máy…** | Icon lưu/tiến trình không xác định | Chờ kết quả, tránh đóng editor quá sớm |
| Room ghi lỗi | **Chưa lưu được bản nháp trên máy** | Biểu tượng cảnh báo; màu lỗi | **Thử lưu lại**; giữ text đang gõ |
| Room ghi xong, chưa bắt đầu sync | **Đã lưu trên máy, chưa đồng bộ** | Biểu tượng lưu cục bộ | Có thể tiếp tục học ngoại tuyến |
| WorkManager đã được xếp lịch | **Đã lưu trên máy. Đang chờ lượt đồng bộ** | Biểu tượng đồng hồ | Không cần chạm liên tục vào nút retry |
| Đã xác nhận đang chờ điều kiện mạng | **Đã lưu trên máy. Chờ kết nối mạng** | Biểu tượng ngoại tuyến | Có thể tiếp tục dùng app; đồng bộ khi điều kiện thỏa |
| Công việc đồng bộ đang gửi | **Đang đồng bộ với máy chủ…** | Icon đồng bộ/tiến trình | Không tắt UI để “khắc phục” nếu không cần |
| Máy chủ xác nhận thành công | **Đã đồng bộ** | Biểu tượng hoàn tất; màu tích cực | Có thể xem thời điểm đồng bộ gần nhất |
| Đồng bộ thất bại nhưng Room còn dữ liệu | **Đã lưu trên máy; đồng bộ thất bại** | Biểu tượng lỗi; màu lỗi | **Thử đồng bộ lại** nếu có thể; không làm mất dữ liệu local |

**Bài học chính:** câu **“Đã lưu trên máy”** khác **“Đã đồng bộ”**. Một người dùng phải nhận ra khác biệt đó mà không cần suy đoán từ màu hoặc hoạt ảnh.

### 1.2. Phân loại mức quan trọng

Không phải thay đổi trạng thái nào cũng cần thông báo bằng âm thanh hoặc gây chú ý mạnh:

- **Quan trọng, có hành động:** lưu thất bại; đồng bộ thất bại; kết nối cần thiết bị mất khi thao tác phụ thuộc mạng. Phải có thông tin duy trì trên màn hình và hướng giải quyết.
- **Quan trọng nhưng không khẩn:** lưu cục bộ hoàn tất; bản nháp đã đồng bộ. Có thể công bố bằng live region lịch sự khi trạng thái thay đổi thực sự.
- **Tiến trình cập nhật thường xuyên:** số byte đã gửi, phần trăm, thời gian đếm ngược. Không phát thông báo cho mỗi lần thay đổi vì gây quá tải TalkBack.
- **Thông tin nền:** số bản ghi chờ đồng bộ, thời điểm đồng bộ gần nhất. Nên có nơi xem lại, không bắt người dùng ghi nhớ một Snackbar hiện vài giây.

---

## 2. “Nhiều dấu hiệu” có nghĩa là gì?

Một trạng thái tốt không chỉ dùng **màu**, cũng không chỉ dùng **biểu tượng**.

### 2.1. Tối thiểu ba kênh truyền đạt

1. **Văn bản:** giải thích điều gì đã xảy ra, còn thiếu bước nào và có tác động gì. Ví dụ: “Đã lưu trên máy; sẽ đồng bộ khi có mạng”.
2. **Dấu hiệu trực quan không phụ thuộc riêng màu:** biểu tượng hoàn tất/cảnh báo/đồng hồ, nhãn rõ nghĩa, vị trí nhất quán, hình dạng hoặc progress indicator khi có tiến trình thật.
3. **Thông tin dành cho công nghệ hỗ trợ:** văn bản có nghĩa trong semantics, nút có tên hành động, lỗi input có `error` semantics và thông báo biến đổi phù hợp qua `liveRegion` khi cần.

Khi có lỗi, bổ sung **hành động**: “Thử lưu lại”, “Thử đồng bộ lại” hoặc hướng dẫn “Kiểm tra kết nối”. Tránh câu “Đã xảy ra lỗi” chung chung khiến người dùng không biết việc nào hỏng.

~~~mermaid
flowchart TD
    S[Trạng thái thật từ Room / WorkManager / API] --> Model[ViewModel tạo SyncUiState]
    Model --> Text[Chữ: điều gì đang xảy ra]
    Model --> Visual[Icon + hình thức + màu]
    Model --> Semantics[Semantics cho TalkBack]
    Model --> Action[Hành động khắc phục nếu có]
    Text --> User[Người học hiểu tình huống]
    Visual --> User
    Semantics --> User
    Action --> User
~~~

### 2.2. Ví dụ sai: hai chấm màu

~~~kotlin
@Composable
fun BadSyncIndicator(isSynced: Boolean) {
    Box(
        modifier = Modifier
            .size(12.dp)
            .background(
                if (isSynced) Color.Green else Color.Red
            )
    )
}
~~~

Ở đây người dùng không thể biết màu đỏ có nghĩa là **đang chờ**, **chưa lưu**, **lỗi mạng** hay **đồng bộ thất bại**. Một người không phân biệt màu đỏ/xanh hoặc dùng TalkBack có thể không nhận được thông tin hữu ích.

Phiên bản tốt hơn ít nhất phải có text:

~~~kotlin
@Composable
fun SimpleSyncStatus(isSynced: Boolean) {
    Row(verticalAlignment = Alignment.CenterVertically) {
        Text(if (isSynced) "✓" else "…")
        Spacer(Modifier.width(8.dp))
        Text(
            if (isSynced) "Đã đồng bộ"
            else "Chưa đồng bộ"
        )
    }
}
~~~

Đây chỉ là minh họa bước đầu; icon ký tự có thể bị trình đọc màn hình phát âm theo cách không mong muốn. Mẫu chính ở phần 4 sẽ dùng `Icon(contentDescription = null)` khi cùng ý nghĩa đã được mô tả đầy đủ bằng Text.

---

## 3. Thiết kế một nguồn trạng thái UI rõ ràng

Trong một ứng dụng có ViewModel, dữ liệu Room và WorkManager, không nên để mỗi Composable tự đoán trạng thái từ `isOnline`, `isSaving` và `isSynced` độc lập rồi cho ra các thông điệp mâu thuẫn.

### 3.1. UI model minh bạch

~~~kotlin
enum class NoteSyncPhase {
    SAVING_LOCAL,
    LOCAL_SAVE_FAILED,
    SAVED_LOCALLY,
    QUEUED,
    WAITING_FOR_NETWORK,
    SYNCING,
    SYNCED,
    SYNC_FAILED
}

data class NoteSyncUiState(
    val noteId: Long,
    val phase: NoteSyncPhase,
    val pendingChanges: Int = 0,
    val lastSyncedLabel: String? = null
)
~~~

`noteId` xác định bản ghi đang hiển thị, tránh lấy trạng thái đồng bộ của ghi chú `43` gắn lên ghi chú `42`. `pendingChanges` và `lastSyncedLabel` là dữ kiện **tùy chọn hiển thị**, không dùng để thay thế `phase`.

**Bất biến nghiệp vụ quan trọng:**

- `SAVED_LOCALLY`, `QUEUED`, `WAITING_FOR_NETWORK`, `SYNCING` và `SYNC_FAILED` trong ví dụ chỉ dùng **sau khi đã xác nhận bản nháp được lưu local**.
- `LOCAL_SAVE_FAILED` không đồng nghĩa “đồng bộ lỗi”; trước tiên phải bảo toàn nội dung đang nhập và cho phép thử lưu lại.
- `SYNCED` chỉ dùng khi hệ thống có bằng chứng rằng **phiên bản dữ liệu cần đồng bộ đã được máy chủ chấp nhận**, không phải chỉ khi request được đưa vào hàng đợi.
- `pendingChanges = 0` **không tự chứng minh** dữ liệu đã ở trên server nếu bộ đếm không đáng tin hoặc vẫn có request chưa được xác nhận.
- Nếu người dùng tiếp tục chỉnh sửa sau lần sync trước, trạng thái có thể quay về `SAVING_LOCAL`/`SAVED_LOCALLY` dù trước đó đã `SYNCED`.

### 3.2. Mô hình luồng điển hình

~~~mermaid
stateDiagram-v2
    [*] --> SAVING_LOCAL: Bấm Lưu
    SAVING_LOCAL --> LOCAL_SAVE_FAILED: Room ghi lỗi
    LOCAL_SAVE_FAILED --> SAVING_LOCAL: Thử lưu lại
    SAVING_LOCAL --> SAVED_LOCALLY: Room ghi thành công
    SAVED_LOCALLY --> QUEUED: Đã lên lịch đồng bộ
    QUEUED --> WAITING_FOR_NETWORK: Xác nhận đang chờ mạng
    WAITING_FOR_NETWORK --> QUEUED: Có kết nối và đủ điều kiện
    QUEUED --> SYNCING: Worker bắt đầu
    SYNCING --> SYNCED: Máy chủ xác nhận dữ liệu
    SYNCING --> QUEUED: Retry theo lịch
    SYNCING --> SYNC_FAILED: Không thể hoàn tất theo chính sách
    SYNC_FAILED --> QUEUED: Người dùng thử lại
    SYNCED --> SAVING_LOCAL: Có chỉnh sửa mới
~~~

Sơ đồ minh họa **trạng thái người dùng quan sát**, không mô tả đầy đủ mọi state nội bộ của WorkManager. Ví dụ, `ENQUEUED` không nhất thiết tương đương “không có mạng”; nó còn có thể đợi tài nguyên hệ thống, constraint khác hoặc thời gian backoff.

---

## 4. Xây dựng banner trạng thái Compose có nhiều dấu hiệu

Mục tiêu là một Composable **stateless** nhận `NoteSyncUiState` và các callback. Không gọi Room hay enqueue WorkManager trực tiếp trong thân hàm UI.

### 4.1. Ánh xạ trạng thái sang cách trình bày

Ví dụ sử dụng Material 3 và bộ `material-icons-extended` để có các icon mô tả trạng thái. Bộ icon và tên import cần phù hợp với phiên bản Compose trong dự án; nếu dùng icon nội bộ riêng, vẫn phải giữ các tín hiệu text/semantics tương đương.

~~~kotlin
import androidx.compose.material.icons.Icons
import androidx.compose.material.icons.outlined.CheckCircle
import androidx.compose.material.icons.outlined.CloudDone
import androidx.compose.material.icons.outlined.CloudOff
import androidx.compose.material.icons.outlined.ErrorOutline
import androidx.compose.material.icons.outlined.HourglassEmpty
import androidx.compose.material.icons.outlined.Save
import androidx.compose.material.icons.outlined.Schedule
import androidx.compose.material.icons.outlined.Sync
import androidx.compose.material3.MaterialTheme
import androidx.compose.runtime.Composable
import androidx.compose.ui.graphics.Color
import androidx.compose.ui.graphics.vector.ImageVector

data class SyncPresentation(
    val title: String,
    val explanation: String,
    val icon: ImageVector,
    val tint: Color,
    val retryLocalSave: Boolean = false,
    val retrySync: Boolean = false
)

@Composable
fun syncPresentation(state: NoteSyncUiState): SyncPresentation {
    val colors = MaterialTheme.colorScheme

    return when (state.phase) {
        NoteSyncPhase.SAVING_LOCAL -> SyncPresentation(
            title = "Đang lưu vào máy…",
            explanation = "Bản nháp chưa được xác nhận đã lưu.",
            icon = Icons.Outlined.Save,
            tint = colors.primary
        )

        NoteSyncPhase.LOCAL_SAVE_FAILED -> SyncPresentation(
            title = "Chưa lưu được bản nháp trên máy",
            explanation = "Nội dung đang gõ vẫn còn. Hãy thử lưu lại.",
            icon = Icons.Outlined.ErrorOutline,
            tint = colors.error,
            retryLocalSave = true
        )

        NoteSyncPhase.SAVED_LOCALLY -> SyncPresentation(
            title = "Đã lưu trên máy, chưa đồng bộ",
            explanation = "Có thể tiếp tục học khi ngoại tuyến.",
            icon = Icons.Outlined.CheckCircle,
            tint = colors.primary
        )

        NoteSyncPhase.QUEUED -> SyncPresentation(
            title = "Đã lưu trên máy. Đang chờ lượt đồng bộ",
            explanation = "Ứng dụng sẽ xử lý theo lịch và điều kiện nền.",
            icon = Icons.Outlined.Schedule,
            tint = colors.onSurfaceVariant
        )

        NoteSyncPhase.WAITING_FOR_NETWORK -> SyncPresentation(
            title = "Đã lưu trên máy. Chờ kết nối mạng",
            explanation = "Bản nháp vẫn có thể đọc và sửa ngoại tuyến.",
            icon = Icons.Outlined.CloudOff,
            tint = colors.onSurfaceVariant
        )

        NoteSyncPhase.SYNCING -> SyncPresentation(
            title = "Đang đồng bộ với máy chủ…",
            explanation = "Bản nháp đã lưu cục bộ; đang gửi cập nhật.",
            icon = Icons.Outlined.Sync,
            tint = colors.primary
        )

        NoteSyncPhase.SYNCED -> SyncPresentation(
            title = "Đã đồng bộ",
            explanation = state.lastSyncedLabel
                ?.let { "Lần gần nhất: $it" }
                ?: "Máy chủ đã xác nhận bản cập nhật.",
            icon = Icons.Outlined.CloudDone,
            tint = colors.primary
        )

        NoteSyncPhase.SYNC_FAILED -> SyncPresentation(
            title = "Đã lưu trên máy; đồng bộ thất bại",
            explanation = "Bản nháp chưa bị mất. Có thể thử đồng bộ lại.",
            icon = Icons.Outlined.ErrorOutline,
            tint = colors.error,
            retrySync = true
        )
    }
}
~~~

**Vì sao không dùng một cờ `isSuccess`?** Có ít nhất hai loại thành công khác nhau (lưu local và xác nhận server), hai loại lỗi khác nhau (ghi Room và upload), cùng trạng thái đang xử lý/chờ điều kiện. Dùng `enum` rõ ràng giúp code UI không tự lắp một câu thông báo sai từ các cờ bool khó kiểm soát.

**Vì sao không dùng một màu duy nhất?** Màu chỉ là tín hiệu hỗ trợ; người học có thể nhận ra mọi trạng thái qua tiêu đề và nội dung giải thích ngay cả khi màn hình ở thang xám.

### 4.2. Banner với text, icon, nút hành động và live region

~~~kotlin
import androidx.compose.foundation.background
import androidx.compose.foundation.layout.Arrangement
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.foundation.layout.padding
import androidx.compose.foundation.layout.size
import androidx.compose.foundation.shape.RoundedCornerShape
import androidx.compose.material3.Icon
import androidx.compose.material3.MaterialTheme
import androidx.compose.material3.Text
import androidx.compose.material3.TextButton
import androidx.compose.runtime.Composable
import androidx.compose.ui.Alignment
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.testTag
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.liveRegion
import androidx.compose.ui.semantics.semantics
import androidx.compose.ui.unit.dp

@Composable
fun NoteSyncStatusBanner(
    state: NoteSyncUiState,
    onRetryLocalSave: () -> Unit,
    onRetrySync: () -> Unit,
    modifier: Modifier = Modifier
) {
    val presentation = syncPresentation(state)

    Row(
        modifier = modifier
            .fillMaxWidth()
            .testTag("sync-banner")
            .semantics {
                liveRegion = LiveRegionMode.Polite
            }
            .background(
                color = MaterialTheme.colorScheme.surfaceVariant,
                shape = RoundedCornerShape(12.dp)
            )
            .padding(12.dp),
        verticalAlignment = Alignment.CenterVertically,
        horizontalArrangement = Arrangement.spacedBy(12.dp)
    ) {
        Icon(
            imageVector = presentation.icon,
            contentDescription = null,
            tint = presentation.tint,
            modifier = Modifier.size(24.dp)
        )

        Column(
            modifier = Modifier.weight(1f),
            verticalArrangement = Arrangement.spacedBy(4.dp)
        ) {
            Text(
                text = presentation.title,
                style = MaterialTheme.typography.titleSmall,
                modifier = Modifier.testTag("sync-status-title")
            )
            Text(
                text = presentation.explanation,
                style = MaterialTheme.typography.bodySmall
            )
        }

        when {
            presentation.retryLocalSave -> {
                TextButton(
                    onClick = onRetryLocalSave,
                    modifier = Modifier.testTag("retry-local")
                ) {
                    Text("Thử lưu lại")
                }
            }
            presentation.retrySync -> {
                TextButton(
                    onClick = onRetrySync,
                    modifier = Modifier.testTag("retry-sync")
                ) {
                    Text("Thử đồng bộ lại")
                }
            }
        }
    }
}
~~~

Trong đoạn này:

- **Text** nói rõ trạng thái và hậu quả. Người dùng không cần nhìn màu hoặc icon.
- **Icon** cung cấp hình dạng nhận biết nhanh; `contentDescription = null` là **có chủ ý** vì text bên cạnh đã giải thích đầy đủ cùng một ý, tránh TalkBack đọc trùng.
- **Màu** lấy từ `MaterialTheme.colorScheme`, thay vì hardcode đỏ/xanh chói; vẫn phải kiểm tra độ tương phản thực tế của theme.
- **TextButton** có nhãn hành động rõ: “Thử lưu lại” khác “Thử đồng bộ lại”. Thành phần Material 3 cung cấp semantics nút mặc định.
- **`liveRegion = LiveRegionMode.Polite`** yêu cầu công nghệ hỗ trợ cân nhắc thông báo khi nội dung vùng này thay đổi; nó không tự điều hướng focus hay buộc người dùng phải nghe mỗi thay đổi ngay lập tức.
- **`Modifier.weight(1f)`** phân phối khoảng ngang còn lại cho text trong Row. Vì thuộc `RowScope`, không cần một import `androidx.compose.foundation.layout.weight` riêng.
- Callback chỉ thông báo ý định; logic xác minh quyền, lưu Room và enqueue WorkManager phải nằm ở ViewModel/repository.

**Lưu ý khi tích hợp:** ở ví dụ này, banner chỉ đổi text theo **các mốc trạng thái có ý nghĩa**, không truyền số % cập nhật mỗi vài mili giây vào vùng live region. Nếu nguồn trạng thái của bạn phát quá thường xuyên, hãy giới hạn thông báo hoặc tách phần progress ra khỏi live region.

### 4.3. Ví dụ dùng ở màn hình

~~~kotlin
@Composable
fun NoteDetailSyncSection(
    uiState: NoteSyncUiState,
    onSaveAgain: () -> Unit,
    onSyncAgain: () -> Unit
) {
    NoteSyncStatusBanner(
        state = uiState,
        onRetryLocalSave = onSaveAgain,
        onRetrySync = onSyncAgain
    )
}
~~~

Một số trạng thái mẫu để xem màn hình:

~~~kotlin
val waiting = NoteSyncUiState(
    noteId = 42L,
    phase = NoteSyncPhase.WAITING_FOR_NETWORK,
    pendingChanges = 1
)

val failed = NoteSyncUiState(
    noteId = 42L,
    phase = NoteSyncPhase.SYNC_FAILED,
    pendingChanges = 1
)

val synced = NoteSyncUiState(
    noteId = 42L,
    phase = NoteSyncPhase.SYNCED,
    pendingChanges = 0,
    lastSyncedLabel = "Hôm nay, 14:30"
)
~~~

**Không dùng bản mẫu để suy luận thời gian đồng bộ thật.** Chuỗi “Hôm nay, 14:30” chỉ là dữ liệu minh họa; ứng dụng thực phải chuyển timestamp sang ngôn ngữ và múi giờ phù hợp từ nguồn tin cậy, tránh hiển thị giờ đồng bộ thành công khi chưa có xác nhận.

---

## 5. Báo lỗi trường nhập: chữ, kiểu lỗi và semantics

Lỗi đồng bộ là một vấn đề **toàn tiến trình**; lỗi nhập thiếu thông tin là một vấn đề **gắn với trường**. Không nên đưa mọi lỗi vào một Snackbar chung rồi kỳ vọng người dùng biết trường nào cần sửa.

Ví dụ: người học tạo ghi chú nhưng chưa nhập tiêu đề. UI nên:

1. Đánh dấu trạng thái lỗi của TextField theo Material 3.
2. Hiển thị câu cụ thể ngay dưới trường: “Hãy nhập tiêu đề ghi chú”.
3. Gắn `error` semantics để công nghệ hỗ trợ hiểu đây là lỗi.
4. Giữ dữ liệu các trường khác, không tự xóa text.
5. Có nút Lưu với tên rõ; sau khi sửa lỗi có thể thử lại.

### 5.1. Mẫu OutlinedTextField có thông điệp lỗi

~~~kotlin
import androidx.compose.foundation.layout.fillMaxWidth
import androidx.compose.material3.OutlinedTextField
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.ui.Modifier
import androidx.compose.ui.semantics.error
import androidx.compose.ui.semantics.semantics

@Composable
fun NoteTitleField(
    title: String,
    onTitleChange: (String) -> Unit,
    validationError: String?,
    modifier: Modifier = Modifier
) {
    val errorText = validationError

    val errorSemantics = if (errorText != null) {
        Modifier.semantics { error(errorText) }
    } else {
        Modifier
    }

    OutlinedTextField(
        value = title,
        onValueChange = onTitleChange,
        label = { Text("Tiêu đề ghi chú") },
        isError = errorText != null,
        supportingText = {
            if (errorText != null) {
                Text(errorText)
            }
        },
        modifier = modifier
            .fillMaxWidth()
            .then(errorSemantics)
    )
}
~~~

**Chú ý về TalkBack:** `isError` có thể khiến Material 3 cung cấp một số semantics mặc định; việc thêm `error` và supporting text có khả năng khiến thông tin được đọc nhiều lần tùy phiên bản Compose và thiết bị. Luôn chạy TalkBack, kiểm tra trải nghiệm thực tế rồi giữ **một thông điệp rõ nghĩa**, tránh lặp từ ngữ hoặc hai thông báo cùng nghĩa. Mục tiêu là người dùng xác định được lỗi và cách sửa, không phải thêm thật nhiều semantics.

### 5.2. Phân biệt lỗi dữ liệu đầu vào và lỗi hệ thống

| Tình huống | Nơi thông báo | Nội dung và thao tác |
|---|---|---|
| Tiêu đề trống | Gắn với TextField tiêu đề | “Hãy nhập tiêu đề ghi chú” |
| Room không ghi được | Banner trạng thái bản nháp | “Chưa lưu được bản nháp trên máy”; nút thử lưu lại |
| Không có mạng, dữ liệu đã lưu local | Banner đồng bộ | “Đã lưu trên máy. Chờ kết nối mạng” |
| Server trả lỗi sau khi Room đã lưu | Banner đồng bộ | “Đã lưu trên máy; đồng bộ thất bại”; nút thử đồng bộ lại |
| Không có quyền chỉnh sửa ghi chú | Gắn với hành động/luồng nghiệp vụ | “Bạn không có quyền sửa ghi chú này”; không hứa retry sẽ thành công |
| Dữ liệu xung đột từ server | Tình huống cần người dùng quyết định | Thông điệp mô tả xung đột và lựa chọn xử lý, không âm thầm ghi đè |

Đừng hiển thị mã exception như `HTTP 500` hoặc `SQLiteConstraintException` làm **toàn bộ** thông báo cho người dùng. Có thể ghi chi tiết kỹ thuật vào log phù hợp để điều tra (không lộ token/dữ liệu nhạy cảm), còn UI diễn đạt tác động và đường khắc phục.

---

## 6. Từ Room và WorkManager đến trạng thái hiển thị

### 6.1. Thông báo “Đã lưu vào máy” phải có cơ sở

Ví dụ thao tác lưu trong ViewModel/repository (phác thảo vì không gồm toàn bộ schema Room). Với API `suspend`, cần để coroutine cancellation được lan truyền đúng cách:

~~~kotlin
import kotlinx.coroutines.CancellationException

suspend fun saveDraftLocally(
    noteId: Long,
    body: String,
    repository: NoteRepository
): Result<Unit> = try {
    repository.saveDraft(noteId, body) // chờ Room write hoàn tất
    Result.success(Unit)
} catch (cancel: CancellationException) {
    throw cancel
} catch (error: Exception) {
    Result.failure(error)
}
~~~

`NoteRepository` ở đây là interface của dự án, chưa được định nghĩa trong bài. Ý nghĩa quan trọng là **đợi kết quả ghi bền vững** trước khi cập nhật UI sang `SAVED_LOCALLY`, và không biến `CancellationException` thành một lỗi lưu thông thường. Nếu người học rời màn hình trong lúc ghi, ViewModel scope có thể bị hủy; hợp đồng rời màn hình phải quyết định **chờ ghi xong**, **cảnh báo** hoặc dùng cơ chế lưu phù hợp khác.

**Không hiển thị “Đã đồng bộ” ngay sau khi Room trả thành công.** Bước đó chỉ xác nhận trên thiết bị.

### 6.2. Đừng diễn giải sai WorkInfo.State

WorkManager có các trạng thái như `ENQUEUED`, `RUNNING`, `SUCCEEDED`, `FAILED`, `BLOCKED` và `CANCELLED`. Ý nghĩa không trùng hoàn toàn với nhãn sản phẩm.

| WorkManager `WorkInfo.State` | Ý nghĩa kỹ thuật | Thông điệp UI có thể suy ra |
|---|---|---|
| `ENQUEUED` | Công việc đang đợi đủ điều kiện, thời gian hoặc nguồn lực để chạy; cũng xuất hiện sau retry | “Đang chờ lượt đồng bộ”; **không mặc định** “Chờ mạng” |
| `RUNNING` | Worker đang chạy | “Đang đồng bộ” **chỉ nếu** Worker đó thật sự thực hiện đồng bộ |
| `SUCCEEDED` | Worker báo kết quả thành công | “Đã đồng bộ” **nếu** Worker chỉ trả `Result.success()` sau khi server xác nhận phiên bản đúng |
| `FAILED` | Công việc kết thúc trong trạng thái lỗi | “Đồng bộ thất bại” nếu data local vẫn còn |
| `BLOCKED` | Công việc đợi các bước tiền nhiệm trong chuỗi work | “Đang chờ lượt đồng bộ”, không suy ra mất mạng |
| `CANCELLED` | Công việc đã bị hủy | Phải xác định **vì sao**; không giả vờ đã đồng bộ hoặc tự hứa sẽ chạy lại |

Lưu ý với `PeriodicWorkRequest`: trạng thái terminal `SUCCEEDED`/`FAILED` không dùng như một one-time work thông thường; WorkManager lên lịch lại những lần chạy định kỳ. Muốn báo **“Lần đồng bộ gần nhất thành công”**, tầng dữ liệu nên lưu timestamp/trạng thái xác nhận riêng, không đọc một trạng thái terminal giả định của periodic work.

Nếu Worker trả `Result.retry()`, công việc quay lại `ENQUEUED` theo lịch/backoff. Người dùng có thể thấy “Đang chờ thử lại”, **không nên** bị báo lỗi cuối cùng ở mỗi lần retry tạm thời.

### 6.3. Ánh xạ trạng thái công việc có điều kiện

~~~kotlin
import androidx.work.WorkInfo

fun workPhaseOrNull(workInfo: WorkInfo?): NoteSyncPhase? {
    return when (workInfo?.state) {
        WorkInfo.State.ENQUEUED,
        WorkInfo.State.BLOCKED -> NoteSyncPhase.QUEUED

        WorkInfo.State.RUNNING -> NoteSyncPhase.SYNCING

        WorkInfo.State.SUCCEEDED -> NoteSyncPhase.SYNCED

        WorkInfo.State.FAILED -> NoteSyncPhase.SYNC_FAILED

        WorkInfo.State.CANCELLED -> null // Cần biết lý do hủy và work kế tiếp.

        null -> null
    }
}
~~~

**Điều kiện trước khi dùng kết quả của helper:**

- Work request được quan sát là **công việc đồng bộ của đúng ghi chú hoặc tập bản ghi**, không phải Worker khác.
- `SYNCED` chỉ được tin khi Worker xác thực server đã chấp nhận dữ liệu cần gửi, xử lý các mã lỗi và chỉ trả success khi hợp đồng nghiệp vụ hoàn tất.
- `CANCELLED` trả `null` vì có thể là thao tác hủy có chủ đích khi thay một work cũ bằng work mới. Không tự báo **“thất bại”** khi chưa biết nguyên nhân; cần xét work mới và dữ liệu local.
- Khi `workInfo == null`, helper cũng trả `null`: không đủ dữ kiện để gán “Đã đồng bộ”.
- Nếu đang dùng unique work với nhiều lần enqueue/replacement, cần quan sát **work hiện hành** theo định danh phù hợp, không giữ mã `UUID` của một work đã bị thay.

Có thể quan sát WorkManager qua `getWorkInfoByIdFlow(workId)` hoặc API theo unique work/tags tùy thiết kế, rồi kết hợp với bản ghi Room trong ViewModel. `collectAsStateWithLifecycle()` ở màn hình nhận `StateFlow<NoteSyncUiState>` của ViewModel; banner chỉ render dữ liệu đã được chuẩn hóa.

### 6.4. Trạng thái “Chờ mạng” cần bằng chứng riêng

Đang ở `ENQUEUED` **không tự chứng minh** thiết bị không có Internet: WorkManager còn có thể chờ backoff, giới hạn nguồn lực, điều kiện pin hoặc delay. Để dùng `WAITING_FOR_NETWORK`, logic domain cần biết đồng bộ đang chờ **ràng buộc kết nối cụ thể**; dù thiết bị báo có mạng, server vẫn có thể không truy cập được.

Ví dụ, repository lưu cờ pending local và WorkManager dùng `Constraints.Builder().setRequiredNetworkType(NetworkType.CONNECTED)`. Tầng trạng thái có thể hiển thị “Chờ kết nối mạng” khi đã xác định work chưa chạy **vì điều kiện mạng chưa thỏa**. Khi thiếu bằng chứng đó, thông điệp trung tính “Đang chờ lượt đồng bộ” chính xác hơn.

### 6.5. Khung trách nhiệm khi nhấn Thử lại

~~~mermaid
flowchart LR
    B[Banner: Thử đồng bộ lại] --> UI[onRetrySync]
    UI --> VM[NotesViewModel]
    VM --> Repo[Repository: đánh dấu pending]
    VM --> WM[WorkManager: enqueue unique work]
    WM --> Worker[Worker đọc Room và gửi API]
    Worker --> API[Máy chủ xác nhận]
    API --> Repo
    Repo --> VM
    VM -->|StateFlow SyncUiState| B
~~~

Đây là luồng khái niệm. Trong mã thực, cần chính sách unique work phù hợp để tránh nhiều request trùng, idempotency ở API khi có retry và quy tắc giải quyết xung đột dữ liệu. Không cho người dùng spam nhiều job trùng nhau chỉ vì bấm Thử lại nhiều lần.

**Lỗi lưu local** đi theo nhánh khác: gọi repository lưu Room lần nữa, giữ nguyên text chưa ghi và chỉ chuyển sang trạng thái local-success khi transaction thật sự hoàn tất.

---

## 7. Live regions và TalkBack: thông báo đúng lúc, không làm phiền

### 7.1. Ý nghĩa của `LiveRegionMode.Polite`

Trong Compose, semantics `liveRegion` đánh dấu vùng có nội dung thay đổi mà dịch vụ hỗ trợ **có thể thông báo tự động**. `Polite` thường dành cho nội dung quan trọng nhưng không quá khẩn, để tránh ngắt lời một cách thô bạo.

~~~kotlin
Text(
    text = "Đã lưu trên máy. Chờ đồng bộ.",
    modifier = Modifier.semantics {
        liveRegion = LiveRegionMode.Polite
    }
)
~~~

Thông báo live region là hỗ trợ thêm, không thay chỗ lưu thông điệp trong UI. Người dùng có thể không nghe được vì công nghệ hỗ trợ đang tắt, âm thanh bị tắt hoặc dịch vụ xử lý thông báo khác nhau; vì thế banner vẫn phải hiển thị và truy cập lại được.

### 7.2. Khi nào không nên dùng live region?

- Đồng hồ đếm ngược cập nhật liên tục.
- Phần trăm upload thay đổi nhiều lần một giây.
- Số byte đã gửi hoặc tốc độ mạng cập nhật mỗi frame.
- Trạng thái nhỏ mà người dùng không cần bị nhắc lại liên tục.
- Cả một `LazyColumn` với hàng trăm thay đổi đang được gắn liveRegion ở cấp danh sách.

Tạo ra một “đài phát thanh” mô tả mọi frame khiến TalkBack khó dùng. Nên công bố **các mốc**: bắt đầu đồng bộ, lỗi cần hành động, hoàn tất hoặc chờ điều kiện đáng kể; còn % tiến trình để người dùng chủ động khám phá khi cần.

### 7.3. Assertive và điều khiển focus

`LiveRegionMode.Assertive` có thể chen vào thông tin đang được đọc. Không dùng assertive cho một sync trạng thái bình thường. Nó chỉ phù hợp với trường hợp thực sự khẩn cấp, cần được đánh giá cẩn thận với người dùng và thiết bị mục tiêu.

Đừng tự động chuyển focus vào banner sau mỗi trạng thái. Ví dụ người học đang gõ trong TextField mà app bắt focus về “Đang đồng bộ…” sau mỗi request sẽ làm gián đoạn thao tác nhập. Với lỗi cần sửa ở trường input, ưu tiên thông báo tại trường đó, phục hồi focus hợp lý theo yêu cầu UX và test TalkBack.

### 7.4. “Trạng thái” không phải lúc nào cũng là `stateDescription`

Compose có semantics `stateDescription` để mô tả trạng thái của một phần tử, thường hữu ích cho controls như toggle. Một dòng Text thông báo “Đã đồng bộ” đã có nội dung rõ ràng; **không cần** luôn thêm `stateDescription = "Đã đồng bộ"` rồi khiến trình đọc màn hình lặp lại.

Khi thiết kế nút trạng thái tùy biến (ví dụ một nút bật/tắt đồng bộ tự động), có thể dùng `stateDescription` để nói “Bật/Tắt” hoặc một mô tả rõ nghĩa, nhưng phải tránh thay thế semantics chuẩn của `Switch` bằng semantics tùy biến không cần thiết.

### 7.5. Icon trang trí hay icon độc lập?

| Cấu trúc UI | `contentDescription` hợp lý |
|---|---|
| Icon đám mây cạnh Text “Đã đồng bộ” | `null` để tránh đọc trùng |
| Icon lỗi cạnh Text “Đồng bộ thất bại” | `null` nếu Text mô tả đầy đủ |
| IconButton chỉ có icon “Thử lại” và không có nhãn | Cần tên hành động, ví dụ “Thử đồng bộ lại” |
| Icon chỉ để trang trí, không mang thông tin riêng | `null` |
| Một biểu đồ chỉ có màu để phân biệt trạng thái | Cần thêm text/semantics diễn đạt sự khác biệt |

Trong ví dụ chính dùng `TextButton("Thử đồng bộ lại")`, nên không phải tạo nút icon-only. Nếu chuyển sang `IconButton`, đặt nội dung nhãn bằng `Icon(contentDescription = "...")` hoặc semantics của nút theo thiết kế, rồi thử TalkBack để tránh nhãn trùng.

---

## 8. Thông báo lỗi phải bền vững và có khả năng phục hồi

### 8.1. Snackbar không nên là dấu vết duy nhất

Snackbar có ích để báo sự kiện ngắn như “Đã lưu”, nhưng không thích hợp làm **nguồn duy nhất** để giải thích một sync thất bại kéo dài. Người dùng có thể đang nhìn nơi khác hoặc TalkBack chưa đọc xong, Snackbar đã biến mất.

Khi lỗi tồn tại đến lúc được xử lý:

- Banner trạng thái **vẫn nằm trong vùng có thể tìm lại**.
- Nút **Thử lại** có nhãn hành động.
- Giữ nội dung bản nháp trong editor; không xóa hoặc thay bằng chuỗi rỗng.
- Khi thử lại, banner cập nhật sang “Đang chờ”/“Đang đồng bộ”, không biến mất mà chưa có kết quả.
- Chỉ hiển thị “Đã đồng bộ” sau xác nhận thành công.
- Nếu không thể tự khắc phục, thông điệp nêu tình huống hợp lý (“Bạn cần đăng nhập lại”, “Không có quyền đồng bộ ghi chú này”) và đường xử lý.

### 8.2. Nhãn hành động nói rõ việc cần làm

| Không nên dùng | Nên dùng khi phù hợp |
|---|---|
| “OK” bên cạnh lỗi không có ngữ cảnh | “Đóng thông báo” nếu chỉ đóng |
| “Thử lại” cho mọi lỗi | “Thử lưu lại” / “Thử đồng bộ lại” |
| “Lỗi!” | “Không lưu được bản nháp trên máy” |
| “Offline” không có giải thích | “Đã lưu trên máy. Chờ kết nối mạng để đồng bộ” |
| “Success” | “Đã đồng bộ” hoặc “Đã lưu trên máy”, theo mốc thật |
| “Đang xử lý” | “Đang lưu vào máy” hay “Đang đồng bộ với máy chủ” |

Thông điệp cụ thể giảm gánh nặng nhận thức, hữu ích không chỉ cho TalkBack mà còn cho người dùng ít kinh nghiệm công nghệ.

### 8.3. Trường hợp không cho phép Thử lại

Nếu server từ chối quyền truy cập vĩnh viễn hoặc ghi chú bị xóa, bấm retry vô hạn không khắc phục được. Màn hình cần chuyển sang hành động thích hợp: đăng nhập, yêu cầu quyền, xem xung đột hoặc liên hệ hỗ trợ. Trong bản demo chỉ dùng `SYNC_FAILED` và nút retry vì tình huống giả định là lỗi tạm; sản phẩm phải phân loại lỗi theo chính sách.

---

## 9. Kiểm thử bằng Compose UI Test

Compose UI Test xác nhận text, semantics và callback. Nó **không tự xác nhận** TalkBack đã phát âm ra sao; cần thử thủ công với dịch vụ hỗ trợ.

### 9.1. Test hiển thị trạng thái chờ mạng

~~~kotlin
import androidx.compose.material3.MaterialTheme
import androidx.compose.ui.test.assertExists
import androidx.compose.ui.test.assertDoesNotExist
import androidx.compose.ui.test.junit4.createComposeRule
import androidx.compose.ui.test.onNodeWithTag
import androidx.compose.ui.test.onNodeWithText
import org.junit.Rule
import org.junit.Test

class NoteSyncBannerTest {
    @get:Rule
    val rule = createComposeRule()

    @Test
    fun waitingForNetwork_hasExplicitTextAndNoRetryButton() {
        rule.setContent {
            MaterialTheme {
                NoteSyncStatusBanner(
                    state = NoteSyncUiState(
                        noteId = 42L,
                        phase = NoteSyncPhase.WAITING_FOR_NETWORK
                    ),
                    onRetryLocalSave = {},
                    onRetrySync = {}
                )
            }
        }

        rule.onNodeWithText(
            "Đã lưu trên máy. Chờ kết nối mạng",
            useUnmergedTree = true
        ).assertExists()

        rule.onNodeWithTag("retry-sync").assertDoesNotExist()
        rule.onNodeWithTag("retry-local").assertDoesNotExist()
    }
}
~~~

Test kiểm chứng **ý nghĩa rõ ràng bằng text** và không hiển thị action retry trong trường hợp app đã có lịch đồng bộ tự động. Đây chỉ là quyết định của ví dụ; nếu sản phẩm cung cấp hành động đồng bộ thủ công trong chờ mạng, nó phải có cách báo rằng chưa đủ điều kiện để thực hiện.

### 9.2. Test lỗi đồng bộ có đúng hành động

Thêm method trong cùng lớp test:

~~~kotlin
import androidx.compose.ui.test.performClick
import org.junit.Assert.assertEquals

@Test
fun syncFailure_hasPersistentMessageAndRetryAction() {
    var retryCount = 0

    rule.setContent {
        MaterialTheme {
            NoteSyncStatusBanner(
                state = NoteSyncUiState(
                    noteId = 42L,
                    phase = NoteSyncPhase.SYNC_FAILED
                ),
                onRetryLocalSave = {},
                onRetrySync = { retryCount++ }
            )
        }
    }

    rule.onNodeWithText(
        "Đã lưu trên máy; đồng bộ thất bại",
        useUnmergedTree = true
    ).assertExists()

    rule.onNodeWithTag("retry-sync").performClick()
    rule.runOnIdle {
        assertEquals(1, retryCount)
    }
}
~~~

Test này xác nhận nút gọi đúng callback; việc enqueue WorkManager thành công cần kiểm tra ở ViewModel/repository hoặc integration test riêng.

### 9.3. Test semantics live region

Trong cùng lớp:

~~~kotlin
import androidx.compose.ui.semantics.LiveRegionMode
import androidx.compose.ui.semantics.SemanticsProperties
import androidx.compose.ui.test.SemanticsMatcher
import androidx.compose.ui.test.assert

@Test
fun bannerIsPoliteLiveRegion() {
    rule.setContent {
        MaterialTheme {
            NoteSyncStatusBanner(
                state = NoteSyncUiState(
                    noteId = 42L,
                    phase = NoteSyncPhase.SYNCED
                ),
                onRetryLocalSave = {},
                onRetrySync = {}
            )
        }
    }

    rule.onNodeWithTag("sync-banner").assert(
        SemanticsMatcher.expectValue(
            SemanticsProperties.LiveRegion,
            LiveRegionMode.Polite
        )
    )
}
~~~

Semantics test xác minh thuộc tính được gắn đúng. **Không thể khẳng định** rằng TalkBack trên mọi thiết bị sẽ phát thông báo đúng thời điểm chỉ nhờ test này. Kiểm thử bằng trình đọc màn hình là bước độc lập.

### 9.4. Test lỗi của TextField

~~~kotlin
@Test
fun titleField_hasReadableError() {
    rule.setContent {
        NoteTitleField(
            title = "",
            onTitleChange = {},
            validationError = "Hãy nhập tiêu đề ghi chú"
        )
    }

    rule.onNodeWithText(
        "Hãy nhập tiêu đề ghi chú",
        useUnmergedTree = true
    ).assertExists()
}
~~~

Để tăng mức kiểm tra, có thể xác nhận semantics `Error` của trường bằng một `SemanticsMatcher` phù hợp với phiên bản Compose đang dùng, và chạy TalkBack để biết thông điệp có lặp hoặc bị bỏ sót không. Test này ưu tiên kiểm tra text tồn tại trước, tránh phụ thuộc quá nhiều vào chi tiết semantics mặc định của một phiên bản Material 3.

---

## 10. Kiểm tra thủ công với người dùng và thiết bị

### 10.1. Chuẩn bị

Dùng dữ liệu thử, không dùng tài khoản hay ghi chú thật:

- Ghi chú `42` có body `Ôn ViewModel và Room`.
- Thiết bị/emulator đã cài bản debug.
- Có khả năng bật/tắt Internet, giả lập lỗi server hoặc dùng fake repository.
- Có chế độ TalkBack (thông thường trong Android Accessibility Suite hoặc khả năng hỗ trợ phù hợp của thiết bị).
- Có thể thay font scale, độ tương phản/hiển thị màu và chia màn hình nếu thiết bị hỗ trợ.
- Có khả năng quan sát trạng thái thực của Room/WorkManager trong môi trường test (log/test double hoặc kiểm tra DB), không đoán từ UI.

### 10.2. Ca AT-01 — Lưu Room thành công nhưng chưa đồng bộ

1. Tắt mạng, mở ghi chú `42` và sửa một câu.
2. Bấm Lưu; khi Room đang ghi, nhìn thấy **Đang lưu vào máy…**.
3. Chờ Room xác nhận thành công; banner chuyển sang **Đã lưu trên máy, chưa đồng bộ** hoặc **Chờ kết nối mạng** nếu có đủ dữ kiện.
4. Rời màn hình rồi mở lại ghi chú `42`.
5. Xác minh nội dung không mất và UI **không nói “Đã đồng bộ”**.

**Đạt:** cả người dùng nhìn màn hình và người dùng TalkBack phân biệt được đã lưu local nhưng chưa sync. Không cần nhìn icon màu gì.

### 10.3. Ca AT-02 — Đồng bộ thành công

1. Bật mạng hoặc đáp ứng điều kiện công việc.
2. Chờ Worker chạy đúng ghi chú/phiên bản.
3. UI hiện **Đang đồng bộ với máy chủ…**.
4. Sau xác nhận từ server, UI hiện **Đã đồng bộ**.
5. Nếu có thời điểm “Lần gần nhất…”, kiểm tra thời gian đúng bản cập nhật thực, không tự tạo từ `System.currentTimeMillis()` chỉ vì vừa recompose.

**Đạt:** nhãn và icon đổi có ý nghĩa; người dùng dùng TalkBack tiếp cận được trạng thái; không có thông báo tiến trình liên tục làm gián đoạn.

### 10.4. Ca AT-03 — Room ghi thất bại

1. Dùng fake repository tạo lỗi trong thao tác ghi Room.
2. Gõ bản nháp mới; bấm Lưu.
3. Kỳ vọng banner hiện **Chưa lưu được bản nháp trên máy** và nút **Thử lưu lại**.
4. Nội dung editor vẫn còn, có thể thao tác sửa và thử lại theo hợp đồng.
5. Sau retry thành công, UI mới chuyển sang **Đã lưu trên máy**.

**Đạt:** không thông báo đã lưu/sync khi write chưa thành công và không xóa nội dung chưa ghi.

### 10.5. Ca AT-04 — Sync thất bại nhưng Room còn dữ liệu

1. Lưu bản nháp vào Room thành công.
2. Giả lập server trả lỗi phù hợp hoặc tác vụ sync kết thúc thất bại.
3. Kỳ vọng banner: **Đã lưu trên máy; đồng bộ thất bại**, có nút **Thử đồng bộ lại**.
4. Tắt mạng rồi mở lại ghi chú; bản local vẫn đọc được.
5. Nhấn retry khi điều kiện phù hợp; quan sát trạng thái tiến về **Đang chờ**/ **Đang đồng bộ** thay vì báo thành công ngay.

**Đạt:** người dùng không sợ mất nội dung chỉ vì server lỗi; retry không tạo một loạt công việc trùng.

### 10.6. Ca AT-05 — TalkBack

Bật TalkBack rồi dùng swipe để duyệt theo thứ tự:

1. Tiêu đề màn hình ghi chú.
2. TextField và nhãn của nó.
3. Banner đồng bộ: có nghe được **trạng thái thực và lời giải thích**?
4. Nút retry (nếu có): có nhãn hành động cụ thể?
5. Khi sync đổi từ chờ → thành công: thông báo live region có hữu ích không? Có cắt ngang lúc đang nhập không?
6. Khi field validation error: thông điệp có được nhận biết là lỗi và liên hệ đúng với trường không?
7. Có icon bị đọc thêm “đám mây”, “lỗi” trùng với Text làm người dùng khó hiểu không?

**Đạt:** người dùng hoàn thành tác vụ mà không cần nhìn màu sắc. Semantics đã gắn trong code là điều kiện hỗ trợ, không thay thế bước trải nghiệm bằng TalkBack.

### 10.7. Ca AT-06 — Màu, font và vùng nhấn

- Đưa thiết bị sang **thang xám** hoặc dùng tùy chọn trợ năng màu nếu có; kiểm tra mọi trạng thái vẫn phân biệt được bằng chữ/hình dạng.
- Thử theme sáng/tối; kiểm tra độ tương phản của icon, text, nền banner và nút.
- Tăng cỡ chữ (ví dụ 150%–200%) và/hoặc display size; nhãn không bị cắt, nút retry không chồng lên Text.
- Thử trong split-screen hẹp hoặc thiết bị gập; banner phải wrap/scroll hợp lý thay vì làm nút biến mất.
- Các control tương tác nên có **vùng chạm ít nhất 48 dp × 48 dp** theo khuyến nghị Material/Android, trừ yêu cầu thiết kế đặc biệt có cơ sở. Material 3 TextButton đã hỗ trợ semantics, nhưng vẫn phải thử trên thiết bị và bố cục thực.

Ở một cửa sổ quá hẹp, `Row` với nút retry bên phải có thể không đủ không gian cho văn bản dài. Sản phẩm có thể đổi layout thành `Column` (text phía trên, nút ở dưới) theo constraints, nhưng giữ cùng nội dung và hành vi. Không vì thiếu chỗ mà cắt mất hành động khắc phục.

### 10.8. Ca AT-07 — Không spam thông báo

1. Dùng fake backend cho trạng thái upload tiến triển qua nhiều bước hoặc thay đổi phần trăm liên tục.
2. Bật TalkBack và điền trường tiêu đề trong khi đồng bộ.
3. Xác nhận ứng dụng không liên tục đọc “Đang đồng bộ 1%… 2%… 3%…” và không giành focus.
4. Vẫn có cách chủ động khám phá tiến trình khi người dùng cần.
5. Khi đến trạng thái cuối cùng (thành công/lỗi), thông báo rõ ràng, đúng một trạng thái ổn định.

**Đạt:** chỉ những mốc quan trọng được công bố, không làm gián đoạn hành động chính.

---

## 11. Các lỗi thiết kế cần tránh

| Dấu hiệu | Vấn đề | Cách sửa |
|---|---|---|
| Đồng bộ lỗi chỉ đổi icon xanh thành đỏ | Không đủ thông tin cho người không phân biệt màu/TalkBack | Thêm nhãn cụ thể, thông điệp, hành động |
| Sau Room success lập tức báo “Đã đồng bộ” | Đánh đồng local với server | Chỉ báo “Đã lưu trên máy” cho đến khi server xác nhận |
| `ENQUEUED` luôn hiện “Chờ mạng” | Không đúng semantics WorkManager | Dùng “Chờ lượt đồng bộ” nếu chưa có bằng chứng thiếu mạng |
| Nút “Thử lại” không nói thử việc gì | Hành động mơ hồ | “Thử lưu lại” hoặc “Thử đồng bộ lại” |
| Lỗi chỉ xuất hiện ở Snackbar vài giây | Người dùng có thể không kịp nhận thông tin | Banner/thông báo tồn tại đến khi được giải quyết |
| Icon vừa có `contentDescription` vừa có text giống hệt | TalkBack đọc trùng | Để icon trang trí `contentDescription = null` |
| Gắn `liveRegion=Assertive` lên từng % upload | Ngắt lời, gây quá tải | Dùng Polite cho mốc quan trọng, bỏ live region khỏi tiến trình dày đặc |
| Tự chuyển focus về banner sau mỗi state | Làm người dùng mất vị trí khi nhập liệu | Giữ focus; chỉ chuyển khi luồng UX thực sự yêu cầu |
| Thử lại mỗi lần Composable recompose | Tạo job trùng, lỗi khó kiểm soát | Enqueue trong ViewModel/repository theo sự kiện thực, có unique work |
| Nói “Đã lưu” khi coroutine save mới khởi chạy | Chưa biết ghi Room thành công hay không | Đợi write và xử lý exception |
| Lỗi sync xóa sạch text editor | Mất dữ liệu chưa gửi | Giữ local/dirty state và cung cấp retry |
| Chỉ dùng placeholder màu đỏ cho trường bị lỗi | Không rõ trường nào và cách sửa | `isError`, supporting text, error semantics |
| Dùng mã exception kỹ thuật làm toàn bộ thông điệp | Người dùng không thể khắc phục | Nói tác động và hướng xử lý; log chi tiết riêng |
| Hết lỗi nhưng vẫn giữ thông báo lỗi cũ | UI mâu thuẫn với dữ liệu thật | Tạo state rõ, cập nhật theo kết quả source-of-truth |
| Test thấy text là kết luận TalkBack đạt | Không kiểm chứng thông báo và focus | Test thủ công TalkBack trên thiết bị |
| UI chỉ hiện phần trăm upload mà không có trạng thái | Người dùng không biết việc nào đang diễn ra | Kèm text “Đang đồng bộ” và mô tả công việc |

### 11.1. Đối chiếu một luồng đúng

~~~text
Người học sửa ghi chú 42
  → Hiển thị "Đang lưu vào máy…"
  → Room upsert thành công
  → Hiển thị "Đã lưu trên máy, chưa đồng bộ"
  → WorkManager enqueue
  → Hiển thị "Đang chờ lượt đồng bộ"
  → Worker chạy khi điều kiện phù hợp
  → Hiển thị "Đang đồng bộ với máy chủ…"
  → Server xác nhận phiên bản ghi chú 42
  → Hiển thị "Đã đồng bộ"

Nhánh lỗi A: Room ghi lỗi
  → "Chưa lưu được bản nháp trên máy"
  → Giữ text, nút "Thử lưu lại"

Nhánh lỗi B: Room đã lưu, server lỗi
  → "Đã lưu trên máy; đồng bộ thất bại"
  → Giữ dữ liệu Room, nút "Thử đồng bộ lại"
~~~

Nhánh lỗi A và B **không thể dùng cùng một thông điệp “Lỗi đồng bộ”**, vì tác động tới dữ liệu và hành động tiếp theo rất khác nhau.

---

## 12. Bài thực hành: sửa một màn hình trạng thái chưa tiếp cận được

### 12.1. Đề bài

Ứng dụng học tập đang có một màn hình ghi chú với hai cách báo trạng thái:

~~~kotlin
@Composable
fun BadNoteSyncStatus(
    isOnline: Boolean,
    isSyncing: Boolean,
    isError: Boolean
) {
    val color = when {
        isError -> Color.Red
        isSyncing -> Color.Yellow
        isOnline -> Color.Green
        else -> Color.Gray
    }

    Box(
        Modifier
            .size(10.dp)
            .background(color)
    )
}
~~~

Người học làm bài không thể biết màu xám có nghĩa là **đã lưu trên máy hay chưa**, màu vàng là **đang lưu local hay đang gửi server**, và màu đỏ là **ghi Room lỗi hay server lỗi**.

**Yêu cầu:**

1. Nêu ít nhất **năm thiếu sót** về ý nghĩa trạng thái và khả năng tiếp cận.
2. Thay các cờ `isOnline`, `isSyncing`, `isError` bằng một UI model mô tả rõ từng giai đoạn. Có thể dùng `NoteSyncPhase` ở phần 3.
3. Với mỗi trạng thái, hiển thị **văn bản**, một **biểu tượng trực quan**, và semantics phù hợp; không để màu là nguồn thông tin duy nhất.
4. Phân biệt nút `Thử lưu lại` với `Thử đồng bộ lại`.
5. Đảm bảo khi Room đã lưu nhưng server thất bại, người dùng vẫn đọc được bản nháp trong app khi ngoại tuyến.
6. Viết hai kiểm thử: một kiểm tra thông điệp của `WAITING_FOR_NETWORK`, một kiểm tra callback retry của `SYNC_FAILED`.
7. Mô tả một ca TalkBack và một ca tăng cỡ chữ để kiểm tra trải nghiệm.

Dữ kiện tình huống:

| Mã tình huống | Kết quả thực tế | UI mong đợi |
|---|---|---|
| A | Người dùng bấm Lưu, Room chưa hoàn tất | Đang lưu vào máy |
| B | Room ghi lỗi | Chưa lưu được; giữ text và có thử lưu |
| C | Room ghi thành công, mạng không sẵn sàng cho sync | Đã lưu trên máy; chờ mạng nếu xác định chắc điều kiện |
| D | Worker bắt đầu upload | Đang đồng bộ |
| E | Server xác nhận phiên bản ghi chú đúng | Đã đồng bộ |
| F | Server lỗi, Room vẫn có bản nháp | Đã lưu trên máy; đồng bộ thất bại và có retry |

### 12.2. Tự đối chiếu: phân tích vấn đề

Các thiếu sót tối thiểu gồm:

1. Chỉ dùng màu để thông báo.
2. Không có nhãn chữ hoặc mô tả lỗi.
3. Không thể phân biệt local save với server sync.
4. Không có cách biết dữ liệu còn trên máy khi mạng lỗi.
5. Không có nút retry.
6. Không có semantics hữu ích cho TalkBack.
7. Ba cờ bool có thể tạo các tổ hợp mâu thuẫn (ví dụ `isError=true` và `isSyncing=true`).
8. Không có thông báo khi trạng thái thay đổi.
9. Dấu chấm 10 dp rất nhỏ, khó nhìn.
10. Không bảo đảm thông tin có thể xem lại sau khi một thông báo thoáng qua biến mất.

### 12.3. Lời giải tham khảo

Định nghĩa model:

~~~kotlin
val savedOffline = NoteSyncUiState(
    noteId = 42L,
    phase = NoteSyncPhase.WAITING_FOR_NETWORK,
    pendingChanges = 1
)

val serverFailed = NoteSyncUiState(
    noteId = 42L,
    phase = NoteSyncPhase.SYNC_FAILED,
    pendingChanges = 1
)
~~~

Sử dụng một hàm chung `NoteSyncStatusBanner` ở phần 4 với `state = savedOffline` hoặc `state = serverFailed`. Hàm luôn có text và icon, gắn `liveRegion` lịch sự, đồng thời hiển thị nút retry đúng loại lỗi.

Tự đối chiếu:

| Tình huống | Phase | Có retry? | Điểm quan trọng |
|---|---|---|---|
| A | `SAVING_LOCAL` | Không | Chưa hứa dữ liệu an toàn |
| B | `LOCAL_SAVE_FAILED` | **Thử lưu lại** | Giữ text đang nhập |
| C | `WAITING_FOR_NETWORK` | Không bắt buộc | Đã lưu cục bộ, sẽ sync khi điều kiện có |
| D | `SYNCING` | Không | Chưa hứa server đã nhận |
| E | `SYNCED` | Không | Có xác nhận server đúng phiên bản |
| F | `SYNC_FAILED` | **Thử đồng bộ lại** | Room vẫn là nguồn đọc offline |

### 12.4. Câu hỏi đào sâu

1. Tại sao `WorkInfo.State.ENQUEUED` không tự chứng minh “đang chờ mạng”?
2. Vì sao `contentDescription = null` lại phù hợp cho icon khi text bên cạnh đã có đầy đủ ý nghĩa?
3. Dùng `LiveRegionMode.Assertive` cho bộ đếm upload có tác hại gì?
4. Tại sao không nên báo “Đã đồng bộ” chỉ vì `upsert` Room thành công?
5. Nếu bản nháp chưa được ghi xuống máy, lỗi nào cần xuất hiện và nên cho phép thao tác nào?
6. Nếu TalkBack đã đọc “Đồng bộ thất bại” nhưng nút retry chỉ đọc “Nút”, cần cải thiện điều gì?
7. Nếu UI test kiểm tra semantics Polite thành công, có cần chạy TalkBack trên thiết bị nữa không?
8. Nút thử lại rất nhỏ và chỉ là icon không nhãn có đáp ứng nhu cầu nhiều dấu hiệu không?
9. Khi server từ chối quyền vĩnh viễn, có nên hiển thị retry vô tận?
10. Lỗi đồng bộ sau khi người dùng chuyển ghi chú `42` sang `43` cần gắn vào ghi chú nào?

**Đáp án ngắn:** (1) WorkManager có thể đợi constraint/backoff khác; (2) tránh đọc trùng nghĩa; (3) gây ngắt lời liên tục; (4) local khác server; (5) `LOCAL_SAVE_FAILED` + giữ text/thử lưu; (6) nhãn hành động cụ thể; (7) vẫn cần kiểm tra TalkBack thực tế; (8) không; (9) không, cần hướng khắc phục quyền; (10) đúng ID/phiên bản dữ liệu, không gắn nhầm trạng thái của ghi chú cũ lên màn hình mới.

---

## 13. Checklist nghiệm thu

- [ ] Mỗi trạng thái có **câu mô tả rõ**, không cần nhìn màu để hiểu.
- [ ] Phân biệt chính xác “Đang lưu”, “Đã lưu trên máy”, “Chờ đồng bộ”, “Đang đồng bộ”, “Đã đồng bộ”, và các lỗi.
- [ ] Chỉ báo Room đã lưu sau khi thao tác ghi thật sự thành công.
- [ ] Chỉ báo server đã đồng bộ khi có xác nhận đúng phiên bản dữ liệu.
- [ ] Không suy diễn `ENQUEUED` = “mất mạng” nếu chưa có bằng chứng.
- [ ] Lỗi local và lỗi server có thông điệp cũng như nút retry khác nhau.
- [ ] Icon đi kèm nhãn chữ, và màu chỉ đóng vai trò hỗ trợ.
- [ ] Trường nhập sai có `isError`, supporting text và semantics lỗi phù hợp.
- [ ] Banner quan trọng có semantics có ý nghĩa và live region lịch sự khi cần.
- [ ] Không gắn live region ồn ào lên % upload cập nhật thường xuyên.
- [ ] Không tự giành focus của TextField khi sync thay đổi trạng thái.
- [ ] Thông báo lỗi còn tồn tại cho tới khi được giải quyết hoặc người dùng xử lý.
- [ ] Nút Thử lại có nhãn rõ, vùng chạm đủ lớn và không tạo job trùng lặp.
- [ ] Đã thử TalkBack, font scale lớn, màu/thang xám, theme sáng/tối, cửa sổ hẹp.
- [ ] Đã thử ngoại tuyến, ghi Room lỗi, server lỗi, retry, đồng bộ thành công.
- [ ] Có UI tests cho text, callback và semantics; biết giới hạn của các test này.
- [ ] Bản nháp không bị xóa khi mất mạng hoặc lỗi đồng bộ.

**Kết luận:** khả năng tiếp cận không chỉ là thêm `contentDescription` hoặc đổi màu đỏ khi có lỗi. Một màn hình tốt phải trả lời được **“Dữ liệu của tôi đã an toàn ở đâu? Ứng dụng đang làm gì? Có vấn đề gì? Tôi cần làm gì tiếp theo?”** bằng chữ, hình thức trực quan, semantics và hành động nhất quán với **trạng thái thật** từ Room, WorkManager và máy chủ.

---

## Tài liệu tham khảo chính thức

- [Android Developers — Accessibility in Compose: semantics](https://developer.android.com/develop/ui/compose/accessibility/semantics)
- [Android Developers — Accessibility API defaults and touch targets](https://developer.android.com/develop/ui/compose/accessibility/api-defaults)
- [Android Developers — Accessibility in Jetpack Compose codelab](https://developer.android.com/codelabs/jetpack-compose-accessibility)
- [Android Developers — Testing for accessibility](https://developer.android.com/codelabs/basic-android-kotlin-compose-test-accessibility)
- [Android Developers — State and Jetpack Compose](https://developer.android.com/develop/ui/compose/state)
- [Android Developers — Material 3 in Compose](https://developer.android.com/develop/ui/compose/designsystems/material3)
- [Android Developers — WorkManager work states](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/states)
- [Android Developers — Managing and observing WorkManager work](https://developer.android.com/develop/background-work/background-tasks/persistent/how-to/manage-work)
- [Android Developers — Room persistence library](https://developer.android.com/training/data-storage/room)
- [Android Developers — Compose UI testing](https://developer.android.com/develop/ui/compose/testing)
