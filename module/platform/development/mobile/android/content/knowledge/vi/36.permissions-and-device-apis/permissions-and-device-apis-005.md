# Phát tệp âm thanh đính kèm bằng Media3 theo vòng đời

Người học mở ghi chú `note-17` trong ứng dụng sổ tay Android, thấy một tệp ghi âm đính kèm và bấm **Nghe thử**. Tệp âm thanh đã được nhập vào bộ nhớ riêng của ứng dụng nên có thể phát **offline** bằng **Jetpack Media3 ExoPlayer**. Người học tắt màn hình hoặc chuyển sang ứng dụng khác: trong yêu cầu của bài, âm thanh **phải tạm dừng**, không tự phát ngoài màn hình. Khi màn ghi chú bị đóng hoặc chuyển sang một tài khoản khác, player cần được **giải phóng** để không giữ decoder, audio focus, file handle và nội dung riêng tư.

Nếu không thiết kế theo vòng đời, cùng một màn Compose có thể tạo nhiều ExoPlayer khi recomposition, âm thanh tiếp tục vang sau khi người dùng rời ghi chú, hoặc một tệp `content://` từng được hệ thống cấp quyền có thể không còn truy cập được sau khi khởi động lại. Đây là bài toán kết hợp **quyền truy cập tệp, Media3 và lifecycle**, không chỉ là lời gọi `player.play()`.

Bài thuộc chương **Quyền và tích hợp thiết bị** của mô-đun **ANDROID_APPLICATION_DEVELOPMENT**: xây dựng ứng dụng Android bằng **Kotlin và Jetpack Compose**, quản lý màn hình bằng **ViewModel/luồng dữ liệu**, lưu dữ liệu qua **Room**, đồng bộ offline bằng **WorkManager**, kiểm thử trên thiết bị, đo hiệu năng và phát hành qua **Google Play**. Trọng tâm là **phát tệp âm thanh đính kèm bằng Media3 theo vòng đời**; chức năng thu âm, chia sẻ tệp cho ứng dụng khác và phát nhạc nền toàn ứng dụng chỉ được nhắc tới để phân biệt trách nhiệm.

> **Chính sách của ví dụ:** Nghe thử đính kèm **chỉ khi màn ghi chú đang hiển thị và người dùng đã được phép đọc nội dung**. Khi lifecycle vào `ON_STOP`, tạm dừng. Khi Composable sở hữu player rời composition, gọi `release()`. **Không tự phát tiếp** khi quay lại màn. Nếu sản phẩm cần phát liên tục ở nền, phải chọn kiến trúc `MediaSessionService` riêng, không chỉ bỏ lệnh pause.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tệp riêng của ứng dụng**, **URI tài liệu từ Storage Access Framework (SAF)**, **MediaStore** và URL streaming; xác định quyền tương ứng.
2. Giải thích vì sao **phát tệp âm thanh sẵn có không cần `RECORD_AUDIO`**, và trường hợp nào mới cần `READ_MEDIA_AUDIO`.
3. Tạo `ExoPlayer` bằng `androidx.media3`, gắn một `MediaItem` tới file/URI hợp lệ, gọi `prepare()` và `play()` theo hành động người dùng.
4. Chọn một **owner duy nhất cho player**, dùng `remember`/`DisposableEffect` trong Compose để tránh tạo lại khi recomposition và giải phóng khi màn rời đi.
5. Dừng phát khi `ON_STOP`, khi người dùng chuyển tài khoản, logout hoặc mất quyền đọc đính kèm; không phụ thuộc vào `onDestroy` mới pause.
6. Quan sát `Player.Listener` để hiển thị các trạng thái `IDLE`, `BUFFERING`, `READY`, `ENDED` và lỗi qua `PlaybackException`.
7. Cấu hình **audio focus** và xử lý **rút tai nghe** bằng cơ chế Media3 phù hợp.
8. Lưu checkpoint vị trí nghe để khôi phục UX sau rotation/process death mà **không tự khôi phục trạng thái đang phát** ngoài ý định.
9. Giải thích khi nào cần chuyển player sang `MediaSessionService` để phát khi khóa màn hình và khi nào không cần foreground service.
10. Viết test cho lifecycle, URI permission, race chọn tài khoản, playback error, tài nguyên được release và các trường hợp offline.

## 2. Tình huống thực hành xuyên suốt

Các ID, thời gian và dữ liệu dưới đây là **ví dụ giả lập** dùng xuyên suốt bài, không phải dữ liệu của ứng dụng thật:

| Thuộc tính | Giá trị |
| --- | --- |
| Ứng dụng | `com.example.studynotes` |
| Tài khoản đã mở khóa | `scope-A` |
| Ghi chú | `note-17` |
| Audio attachment | `att-7`, tên hiển thị “Ghi âm bài học.mp3” |
| Nội dung | Giọng đọc của người học, có thể chứa thông tin riêng |
| MIME/định dạng | `audio/mpeg`, MP3 |
| Dung lượng ví dụ | **2 MiB** |
| Thời lượng thực tế của fixture | **75.000 ms (1 phút 15 giây)** |
| File sau nhập | `filesDir/attachments/scope-A/att-7.mp3` |
| Nguồn import ban đầu | Tài liệu do người dùng chọn bằng `ACTION_OPEN_DOCUMENT` |
| Room | Lưu `accountScopeKey`, `noteId`, `attachmentId`, `relativePath`, `mimeType` |
| Chính sách UX | Nghe thử foreground-only, **pause ở ON_STOP**, **release khi rời màn** |
| Khi chuyển A → B | Không phát tiếp và không cho B đọc âm thanh của A |
| Đồng bộ | Upload âm thanh nếu có là công việc Repository/WorkManager **riêng**, không phải playback |

**Timeline:**

~~~text
08:00  Người học mở ghi chú note-17(A), đã được quyền đọc.
       Room trỏ tới att-7 trong filesDir/attachments/scope-A.

08:05  Người học bấm Nghe thử.
       ExoPlayer chuẩn bị MP3 rồi bắt đầu phát.

08:05:12  Playback đã đạt 12.000 ms.
          Người học tắt màn hoặc rời app:
          Activity vào ON_STOP → player.pause().
          App lưu checkpoint 12.000 ms (nếu chính sách cần).

08:06  Người học quay lại.
       Màn cho phép bấm Phát tiếp từ checkpoint.
       KHÔNG tự phát tiếp vì chỉ vừa ON_START.

08:07  Người học chuyển từ scope-A sang scope-B.
       UI rời màn note A → ExoPlayer A.release().
       Không hiện metadata hay nội dung A trong UI B.
~~~

### Những giả định cần giữ đúng

- Tệp MP3 **đã tải hoặc nhập hoàn tất** trước lúc phát, không nằm trong `cacheDir` như bản duy nhất.
- Ở 08:05:12 player đã phát tới mốc **12 giây** theo dữ kiện bài; trên máy thật, vị trí do `player.currentPosition` trả về có thể lệch vài mili giây vì xử lý media.
- File thuộc **app-specific internal storage**, nên app sở hữu nó và không phải xin quyền truy cập bộ sưu tập âm thanh của mọi ứng dụng.
- Bài chưa bật phát nền; **không tạo foreground service** chỉ cho bản nghe thử.
- `scope-A` và `scope-B` là mã account cục bộ ví dụ, không phải token hoặc email.

## 3. Nguồn file quyết định quyền truy cập

| Nguồn âm thanh | URI hoặc đường dẫn | Cần xin quyền nào để phát? | Lưu ý vòng đời |
| --- | --- | --- | --- |
| **File do app tạo trong `filesDir`** | `File` thuộc app; dùng `Uri.fromFile` **nội bộ** | Không cần storage runtime permission | File bền qua khởi động, trừ khi app/người dùng xóa |
| File trong app-specific `cacheDir` | File/URI nội bộ | Không cần storage permission | Android có thể dọn bất cứ lúc nào; không dùng làm bản đính kèm duy nhất |
| **SAF OpenDocument** | `content://` URI do picker trả | Grant cho **tài liệu được chọn**; có thể lấy persistable READ nếu được cấp | Nếu chưa persist/copy, quyền có thể không còn sau reboot |
| `MediaStore.Audio` của ứng dụng khác | `content://media/...` | Nếu app tự duyệt/đọc bộ sưu tập media của app khác, tùy API/target cần `READ_MEDIA_AUDIO` hoặc quyền legacy phù hợp | Quyền rộng hơn chọn một tài liệu |
| Tệp audio do chính app sở hữu trong shared media | `content://media/...` | Thông thường không cần storage read permission cho media chính app sở hữu | Cần xác định ownership/scope |
| Remote HTTPS | `https://...` | `INTERNET` để stream; backend auth riêng | Network, hết hạn URL, 401/403, buffering |
| URI từ `ACTION_SEND` của app khác | `content://...` | Grant tạm do Intent gửi | Không giả định còn đọc được sau process death/reboot |
| `FileProvider` URI của app khác | `content://...` | Phụ thuộc grant do app khác cấp | Không dùng `File(uri.path)` |

**Không phải cứ phát MP3 là yêu cầu `READ_MEDIA_AUDIO`.** Đối với file đính kèm nằm trong `filesDir` của chính ứng dụng hoặc URI được người dùng chọn qua SAF, app có thể thực hiện mà không yêu cầu quyền truy cập rộng toàn bộ thư viện. Nếu app thực sự duyệt media của **ứng dụng khác** qua MediaStore, Android 13+ (API 33+) có `READ_MEDIA_AUDIO`, còn thiết bị/target cũ có quy tắc `READ_EXTERNAL_STORAGE` tương ứng. Chính sách runtime cần đối chiếu targetSdk và API thực tế.

**`RECORD_AUDIO` chỉ liên quan đến truy cập micro để *ghi âm***, không phải phát tệp có sẵn. Tương tự, **`BLUETOOTH_CONNECT` không mặc định cần để player phát ra tai nghe Bluetooth đã kết nối**; quyền Bluetooth cụ thể chỉ liên quan khi app tự làm những API Bluetooth cần permission. Không yêu cầu broad permissions để che lỗi đọc `content://` URI.

### File URI nội bộ khác File URI đem chia sẻ ra ngoài

Có thể dùng `Uri.fromFile(File)` để Media3 trong **chính process/app** đọc file `filesDir`. Tuy nhiên, **không** đưa `file://` URI đó qua Intent cho ứng dụng khác. Khi cần chia sẻ tệp với app khác, dùng **FileProvider `content://` + quyền URI tạm**; đó là một luồng khác với phát nội bộ.

## 4. Sơ đồ kiến trúc dữ liệu và player

~~~mermaid
flowchart TD
    A["Compose: note-17 của scope-A"] --> B["ViewModel: attachment att-7"]
    B --> C["Repository kiểm owner/permission"]
    C --> D[("Room attachment metadata")]
    D --> E["Resolve file nằm trong filesDir"]
    E --> F{"Nguồn còn hợp lệ, đã nhập xong?"}
    F -->|"Không"| G["Hiển thị chưa sẵn sàng/lỗi"]
    F -->|"Có"| H["PlaybackSource(scope-A, att-7, Uri)"]
    H --> I["Compose-owned ExoPlayer"]
    I --> J["MediaItem → prepare → play theo click"]
    J --> K["Player.Listener → UI state"]
    L["Lifecycle ON_STOP"] --> M["player.pause() + checkpoint"]
    M --> I
    N["UI rời màn / đổi account"] --> O["DisposableEffect onDispose → release()"]
    O --> I
    P["Room outbox & WorkManager"] -. "đồng bộ file độc lập" .-> D
~~~

**Chọn owner rõ ràng:** Với bản nghe thử chỉ khi màn detail hiển thị, player có thể thuộc **màn Compose** thông qua một controller có vòng đời giống màn. ViewModel không nên giữ một `ExoPlayer` tùy tiện rồi tiếp tục phát sau khi màn đã rời, và Room không bao giờ lưu player instance.

Nếu ứng dụng cần phát khi khóa màn hình và vẫn hoạt động sau khi màn UI biến mất, **owner phải chuyển sang `MediaSessionService`**, UI kết nối bằng `MediaController`. Không cố duy trì foreground playback bằng một `remember` hoặc ViewModel trong Activity bị background.

## 5. Media3 dependency và phạm vi phiên bản

Dùng **AndroidX Media3** với các artifact cùng một phiên bản. Ví dụ Gradle Kotlin DSL:

~~~kotlin
dependencies {
    val media3Version = "1.11.1" // Ví dụ từ tài liệu Media3 tại thời điểm soạn
    implementation("androidx.media3:media3-exoplayer:$media3Version")
    implementation("androidx.media3:media3-common:$media3Version")

    // Chỉ thêm UI Compose có sẵn khi muốn dùng thành phần Media3:
    // implementation(
    //     "androidx.media3:media3-ui-compose-material3:$media3Version"
    // )

    // Chỉ thêm khi thực sự xây background MediaSessionService:
    // implementation("androidx.media3:media3-session:$media3Version")
}
~~~

Trong dự án dùng version catalog, nên đưa phiên bản vào `libs.versions.toml` và khóa các artifact Media3 cùng version. **Không copy mù số phiên bản khi phát hành**: kiểm bản ổn định tương thích với cấu hình Gradle, AGP, Kotlin và Media3 hiện tại.

Bài dùng **Compose Material3 Button/Text/Slider** để diễn giải logic playback và vòng đời mà không cần nhúng `PlayerView`. Các thư viện `media3-ui-compose` và `media3-ui-compose-material3` cung cấp UI hiện đại; `PlayerView` phù hợp với màn View-based hoặc trường hợp UI Compose chưa có feature parity, **không phải mặc định phải wrap PlayerView bằng `AndroidView`**. Đặc biệt với tệp âm thanh, không cần surface video.

## 6. Room: metadata của file đính kèm không phải player state

Room lưu mô tả **tệp đính kèm thuộc ghi chú và account nào**. Không lưu object `Player`, luồng stream hoặc file descriptor trong database.

~~~kotlin
import androidx.room.Dao
import androidx.room.Entity
import androidx.room.Index
import androidx.room.Query
import kotlinx.coroutines.flow.Flow

@Entity(
    tableName = "audio_attachments",
    primaryKeys = ["accountScopeKey", "attachmentId"],
    indices = [
        Index(value = ["accountScopeKey", "noteId"])
    ]
)
data class AudioAttachmentEntity(
    val accountScopeKey: String,
    val attachmentId: String,
    val noteId: String,
    val displayName: String,
    val mimeType: String,
    val relativePath: String,
    val sizeBytes: Long,
    val importedCompletely: Boolean
)

@Dao
interface AudioAttachmentDao {

    @Query(
        """
        SELECT * FROM audio_attachments
        WHERE accountScopeKey = :scope AND noteId = :noteId
        ORDER BY attachmentId
        """
    )
    fun observeAttachments(
        scope: String,
        noteId: String
    ): Flow<List<AudioAttachmentEntity>>

    @Query(
        """
        SELECT * FROM audio_attachments
        WHERE accountScopeKey = :scope
          AND noteId = :noteId
          AND attachmentId = :attachmentId
        LIMIT 1
        """
    )
    suspend fun getAttachment(
        scope: String,
        noteId: String,
        attachmentId: String
    ): AudioAttachmentEntity?
}
~~~

Đường dẫn tương đối ví dụ là `attachments/scope-A/att-7.mp3`. Trong production, **đừng tin `relativePath` từ dữ liệu server hoặc input người dùng** mà ghép trực tiếp vào `filesDir`. Phải giải quyết với root đã biết, kiểm canonical path nằm bên trong vùng file đính kèm của scope và ngăn `../`, symbolic link/alias không hợp lệ theo threat model. Tốt hơn: **tạo đường dẫn từ scope và attachment ID đã validate** bằng code nội bộ thay vì nhận path tùy ý.

### Vì sao account scope quan trọng?

A và B có thể cùng sở hữu `attachmentId=att-7` hoặc `noteId=note-17` nhưng nội dung khác. Query chỉ `WHERE attachmentId=:id` có thể mở nhầm file khác tài khoản. Repo phải kiểm cả **scope + noteId + attachmentId**, sau đó kiểm quyền xem local theo session/account policy trước khi cấp PlaybackSource cho UI.

## 7. Nhập âm thanh qua SAF: không xin quyền thư viện khi chỉ chọn một tệp

Với file lấy từ ứng dụng khác, dùng **Storage Access Framework**:

~~~kotlin
import androidx.activity.compose.rememberLauncherForActivityResult
import androidx.activity.result.contract.ActivityResultContracts
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable

@Composable
fun ImportAudioButton(
    onAudioPicked: (android.net.Uri) -> Unit
) {
    val launcher = rememberLauncherForActivityResult(
        ActivityResultContracts.OpenDocument()
    ) { uri ->
        if (uri != null) onAudioPicked(uri)
    }

    Button(
        onClick = { launcher.launch(arrayOf("audio/*")) }
    ) {
        Text("Chọn tệp ghi âm")
    }
}
~~~

`OpenDocument()` khởi chạy system picker và trả một `content://` URI của tài liệu được chọn. Không dùng `Uri.fromFile`, `File(uri.path)` hoặc quét toàn bộ external storage để suy ra đường dẫn.

### Có cần lưu URI SAF lâu dài?

Có hai chiến lược:

1. **Giữ URI từ provider**: khi dùng `ACTION_OPEN_DOCUMENT` và provider/Intent cho phép, gọi `contentResolver.takePersistableUriPermission(uri, Intent.FLAG_GRANT_READ_URI_PERMISSION)` rồi lưu **URI string/metadata** phù hợp để có thể dùng sau reboot. Bên cung cấp vẫn có thể xóa/di chuyển tài liệu hoặc thu hồi quyền.
2. **Copy vào kho đính kèm riêng**: đọc URI qua `ContentResolver`, copy bytes vào `filesDir/attachments/...`, chỉ đánh dấu `importedCompletely=true` khi ghi thành công. Khi đó playback offline không phụ thuộc quyền của provider gốc, nhưng **app phải quản lý dung lượng, quyền riêng tư và dọn file**.

Ca cơ sở dùng **chiến lược 2**. Có thể tận dụng persistable grant trong lúc nhập nhưng không bắt buộc nếu copy được ngay và file nguồn vẫn có quyền đọc tạm hợp lệ.

Ví dụ nhận persistable READ khi hợp đồng picker hỗ trợ:

~~~kotlin
import android.content.ContentResolver
import android.content.Intent
import android.net.Uri

fun persistDocumentReadAccess(
    resolver: ContentResolver,
    uri: Uri
): Boolean = try {
    resolver.takePersistableUriPermission(
        uri,
        Intent.FLAG_GRANT_READ_URI_PERMISSION
    )
    true
} catch (_: SecurityException) {
    // Có thể không có persistable grant hoặc đã bị thu hồi.
    // Không tự xin READ_MEDIA_AUDIO thay thế.
    false
}
~~~

**Không gọi `takePersistableUriPermission` tùy tiện cho mọi URI** (đặc biệt URI nhận từ `ACTION_SEND` hoặc `FileProvider`). Grant phải thật sự hỗ trợ persistable permission theo contract. Kể cả đã persist, vẫn phải bắt lỗi URI không đọc được khi provider xóa/move tài liệu.

## 8. Copy âm thanh vào filesDir có kiểm soát

Để lưu làm đính kèm bền vững, copy stream vào **private app files** thay vì chỉ ghi một đường dẫn nguồn ngoài app.

~~~kotlin
import android.content.Context
import android.net.Uri
import kotlinx.coroutines.CancellationException
import kotlinx.coroutines.Dispatchers
import kotlinx.coroutines.withContext
import java.io.File
import java.io.IOException

class AudioImportStorage(
    private val context: Context
) {
    suspend fun importToPrivateFile(
        source: Uri,
        targetScope: String,
        attachmentId: String
    ): File = withContext(Dispatchers.IO) {
        require(targetScope.matches(Regex("[a-zA-Z0-9_-]+")))
        require(attachmentId.matches(Regex("[a-zA-Z0-9_-]+")))
        require(source.scheme == "content")

        val folder = File(
            context.filesDir,
            "attachments/$targetScope"
        )
        check(folder.isDirectory || folder.mkdirs())

        val target = File(folder, "$attachmentId.mp3")
        val temp = File.createTempFile(
            "import-",
            ".partial",
            folder
        )
        val maxBytes = 20L * 1024 * 1024 // Ví dụ quota 20 MiB.

        try {
            val input = requireNotNull(
                context.contentResolver.openInputStream(source)
            ) { "Tài liệu không còn truy cập được" }

            var copied = 0L
            input.use { reader ->
                temp.outputStream().use { writer ->
                    val buffer = ByteArray(32 * 1024)
                    while (true) {
                        val count = reader.read(buffer)
                        if (count == -1) break
                        copied += count
                        check(copied <= maxBytes) {
                            "Tệp vượt giới hạn nhập"
                        }
                        writer.write(buffer, 0, count)
                    }
                }
            }

            require(copied > 0L)
            // Trong ví dụ, target được giả định là ID MỚI
            // chưa tồn tại, không ghi đè file đang phát.
            check(!target.exists())
            check(temp.renameTo(target)) {
                "Không hoàn tất được file nhập"
            }
            target
        } catch (cancelled: CancellationException) {
            temp.delete()
            throw cancelled
        } catch (error: Exception) {
            temp.delete()
            throw error
        }
    }
}
~~~

**Đây là ví dụ I/O cho một attachment ID mới**, không phải pipeline import production hoàn chỉnh. Cần thêm:

- Không giả định mọi `audio/*` được hỗ trợ chỉ vì picker lọc MIME. Kiểm header/decoder ở playback, giới hạn định dạng và nội dung tùy policy.
- Không tự ép mọi file nguồn thành `.mp3` nếu file thực có AAC/M4A/WAV/OGG. Ví dụ chọn MP3 vì fixture của bài; bản thật lưu **MIME + extension do định dạng được xác minh**, không lấy extension người dùng nhập làm sự thật.
- Tránh race khi hai import cùng attachment ID. Dùng ID ngẫu nhiên và thiết kế unique create/transaction metadata; không thay thế file đang được player mở.
- Chỉ commit `AudioAttachmentEntity(importedCompletely=true)` **sau khi copy hoàn tất và file đích đã tồn tại**, đồng thời có cơ chế cleanup/reconciliation nếu process chết giữa file rename và Room insert.
- Nếu nguồn `read()` bị treo, coroutine cancellation không luôn dừng blocking InputStream ngay. Chạy I/O có giới hạn, xử lý đóng stream khi bị hủy theo kiến trúc app; không chạy copy lớn trên main thread.
- Với audio nhạy cảm, áp dụng khóa, encryption/storage policy và **không đưa bản gốc vào thư mục export chia sẻ công khai**.
- Việc cấp quyền đọc để import **không tự cấp quyền micro** và không đồng nghĩa dữ liệu đã upload lên server.

### Bảng trạng thái import/phát

| Trạng thái | Room/file | Nút Play |
| --- | --- | --- |
| Đang copy | File `*.partial`, metadata chưa committed hoặc flagged incomplete | Tắt |
| Copy hoàn tất, Room commit | File thật tồn tại, metadata `importedCompletely=true` | Bật khi quyền đọc hợp lệ |
| Copy bị hủy/lỗi | Dọn file partial, báo lỗi | Tắt |
| File bị xóa sau khi Room commit | Metadata stale, Repository phát hiện | Báo file thiếu, cho nhập/tải lại |
| File chỉ nằm `cacheDir` | Có thể bị hệ thống dọn | Không coi là attachment bền vững |

## 9. Resolve nguồn phát và tạo MediaItem

Tách **định danh nghiệp vụ** (`scope-A`, `note-17`, `att-7`) khỏi **URI media**. ViewModel lấy metadata và yêu cầu Repository xác thực quyền, không nhận một chuỗi đường dẫn tùy ý từ Intent rồi phát ngay.

~~~kotlin
import android.net.Uri

data class PlaybackSource(
    val accountScopeKey: String,
    val noteId: String,
    val attachmentId: String,
    val displayName: String,
    val mimeType: String,
    val mediaUri: Uri
)
~~~

Với file app-private sau import, code tin cậy có thể tạo `Uri.fromFile(file)` **để dùng nội bộ trong Media3**. Ví dụ resolver minh họa:

~~~kotlin
import android.content.Context
import android.net.Uri
import java.io.File
import java.io.IOException

class AttachmentPlaybackResolver(
    private val context: Context,
    private val dao: AudioAttachmentDao,
    private val access: AttachmentAccessPolicy
) {
    suspend fun resolve(
        scope: String,
        noteId: String,
        attachmentId: String
    ): PlaybackSource {
        access.requireCanRead(scope, noteId)
        val row = requireNotNull(
            dao.getAttachment(scope, noteId, attachmentId)
        ) { "Không tìm thấy tệp đính kèm" }

        require(row.importedCompletely)
        require(row.accountScopeKey == scope)

        val root = File(
            context.filesDir,
            "attachments/$scope"
        ).canonicalFile

        // Không lấy relativePath không tin cậy rồi nối bừa.
        // Ví dụ dùng tên kiểm soát từ attachmentId.
        require(attachmentId.matches(Regex("[a-zA-Z0-9_-]+")))
        val file = File(root, "$attachmentId.mp3").canonicalFile

        check(file.parentFile == root) {
            "Đường dẫn âm thanh không hợp lệ"
        }
        if (!file.isFile || !file.canRead()) {
            throw IOException("Bản đính kèm không còn trên thiết bị")
        }

        return PlaybackSource(
            accountScopeKey = scope,
            noteId = noteId,
            attachmentId = attachmentId,
            displayName = row.displayName,
            mimeType = row.mimeType,
            mediaUri = Uri.fromFile(file)
        )
    }
}

interface AttachmentAccessPolicy {
    suspend fun requireCanRead(scope: String, noteId: String)
}
~~~

**Đồng nhất dữ liệu:** Resolver học thuật trên dùng tên file `attachmentId.mp3`, trùng với fixture MP3. Ở production, nên lưu **relative path do code tạo** trong Room và đối chiếu canonical root, extension/MIME với nguồn thật, không bỏ qua `relativePath` khi có nhiều codec. Ngoài kiểm tra canonical path, cần chính sách ngăn symbolic link/TOCTOU nếu file có thể bị tiến trình khác thay; vùng private app giảm nhưng không xóa hết rủi ro.

Đối với **SAF URI được giữ trực tiếp** thay vì copy, `PlaybackSource.mediaUri` là `content://` và Media3 đọc qua ContentResolver/DataSource thích hợp. **Không** tạo `File(uri.path)` vì path trong content URI không phải đường dẫn filesystem.

## 10. Tạo ExoPlayer và MediaItem: chuẩn bị khác với phát

Một player Media3 có vòng đời:

~~~mermaid
stateDiagram-v2
    [*] --> IDLE: Tạo ExoPlayer
    IDLE --> BUFFERING: setMediaItem + prepare
    BUFFERING --> READY: Decoder/nguồn đã sẵn sàng
    READY --> READY: play / pause / seek
    READY --> ENDED: Đã tới cuối file
    ENDED --> READY: seekTo(0) / chuẩn bị lại khi cần
    BUFFERING --> IDLE: Lỗi không thể phát
    READY --> IDLE: stop hoặc lỗi
    IDLE --> [*]: release
    READY --> [*]: release khi màn rời
    ENDED --> [*]: release khi màn rời
~~~

`Player.STATE_READY` **không có nghĩa âm thanh đang vang**. Một player có thể đã chuẩn bị xong nhưng vẫn pause. `player.isPlaying` chỉ đúng khi player có đủ điều kiện thực sự đang phát; nó khác với `playWhenReady` vì audio focus, buffering hoặc trạng thái ended có thể ngăn playback.

### Khởi tạo player cho speech/audio

~~~kotlin
import android.content.Context
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.exoplayer.ExoPlayer

fun newAttachmentPlayer(context: Context): ExoPlayer {
    val attributes = AudioAttributes.Builder()
        .setContentType(C.AUDIO_CONTENT_TYPE_SPEECH)
        .setUsage(C.USAGE_MEDIA)
        .build()

    return ExoPlayer.Builder(context.applicationContext)
        .setAudioAttributes(
            attributes,
            /* handleAudioFocus = */ true
        )
        .setHandleAudioBecomingNoisy(true)
        .build()
}
~~~

Hàm trên **chỉ khởi tạo và cấu hình player**, không gắn nguồn âm thanh hoặc gọi `prepare()` trong lúc Compose tính toán cây UI. Việc tạo `MediaItem` và gọi `prepare()` nằm trong `DisposableEffect` ở mục 12, sau khi đăng ký listener và lifecycle observer. Chỉ gọi `play()` khi người dùng yêu cầu.

**Giải thích từng bước:**

1. `ExoPlayer.Builder(context.applicationContext)` tránh giữ một Activity `Context` quá lâu khi player tồn tại qua các recomposition trong màn.
2. `setAudioAttributes(..., true)` yêu cầu ExoPlayer quản lý **audio focus** cho nội dung thuộc usage media. Khi bật cơ chế tự quản lý, không viết thêm một hệ thống xin audio focus thủ công cạnh tranh với player.
3. `setHandleAudioBecomingNoisy(true)` cho phép player tự pause khi ngắt tai nghe/đường audio chuyển ra loa, hạn chế phát nội dung riêng tư bất ngờ.
4. `MediaItem` định danh nội dung và URI. URI có thể là `file://` **chỉ dùng nội bộ app** hoặc `content://` URI có quyền đọc hợp lệ; với media remote cần data source HTTP phù hợp.
5. `setMediaItem` và `prepare` chuẩn bị decode. **Không tự play trong khi tạo UI**, tránh phát lại vô ý khi rotation/return.
6. Khi màn bị hủy, **chủ sở hữu** của player gọi `release()` đúng một lần; không dựa vào garbage collector.

Có thể dùng `MediaMetadata.Builder().setTitle(...)` để hiển thị tiêu đề trong player, nhưng **không đưa tên ghi chú/tài khoản nhạy cảm vào notification/lockscreen** nếu sản phẩm chưa được phép hiển thị. Với bản nghe thử riêng tư, không cần đăng ký media session công khai.

**Không tự tạo một player cho mỗi hàng danh sách.** Nếu màn có mười tệp, nên có một player đang hoạt động ở một thời điểm hoặc một controller quản lý lựa chọn item để không mở nhiều audio focus/decoder đồng thời. Ca của bài chỉ phát một `att-7`.

## 11. Player.Listener: cập nhật trạng thái có thể kiểm tra

Media3 phát các event để UI không cần dự đoán “đã nhấn Phát tức là đang phát”.

~~~kotlin
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player

data class PlaybackUiSnapshot(
    val isPlaying: Boolean,
    val playbackState: Int,
    val hasError: Boolean
)

fun snapshotPlayer(player: Player): PlaybackUiSnapshot =
    PlaybackUiSnapshot(
        isPlaying = player.isPlaying,
        playbackState = player.playbackState,
        hasError = player.playerError != null
    )
~~~

Trong Compose ta có thể đăng ký một `Player.Listener` trong `DisposableEffect` và cập nhật UI khi:

- `onIsPlayingChanged(isPlaying)`: bắt đầu/đang ngừng thực sự.
- `onPlaybackStateChanged(state)`: `STATE_IDLE`, `STATE_BUFFERING`, `STATE_READY`, `STATE_ENDED`.
- `onPlayerError(error)`: tệp không đọc được, định dạng không hỗ trợ, lỗi decoder, thiếu quyền URI, v.v.

**Không log `error.message` hoặc chuỗi URI bừa bãi**, vì đường dẫn/tên file có thể phản ánh dữ liệu người dùng. Với telemetry, phân nhóm theo `error.errorCode` hoặc enum nội bộ đã kiểm soát và chỉ ghi metadata an toàn.

### Vị trí phát không tự thay đổi trong StateFlow

`player.currentPosition` là một giá trị đọc từ player; Compose **không tự recompose** chỉ vì media position tiến lên. Đối với UI hiển thị elapsed time, có thể cập nhật có giới hạn bằng coroutine gắn với vòng đời composition (ví dụ 250–500 ms khi màn đang hiển thị), hoặc dùng các thành phần Media3 Compose state phù hợp. Không tạo vòng `while(true)` trên main thread, và không poll 1 ms/lần.

## 12. Compose sở hữu player theo màn: remember + DisposableEffect

Dưới đây là bản nghe thử **foreground-only**. Dữ liệu `PlaybackSource` đã được Repository kiểm owner, sự tồn tại của file và chính sách quyền đọc trước khi vào Composable.

~~~kotlin
import androidx.compose.foundation.layout.Column
import androidx.compose.foundation.layout.Row
import androidx.compose.foundation.layout.padding
import androidx.compose.material3.Button
import androidx.compose.material3.Text
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.getValue
import androidx.compose.runtime.mutableIntStateOf
import androidx.compose.runtime.mutableLongStateOf
import androidx.compose.runtime.mutableStateOf
import androidx.compose.runtime.remember
import androidx.compose.runtime.rememberUpdatedState
import androidx.compose.runtime.setValue
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.unit.dp
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.media3.common.MediaItem
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player
import kotlinx.coroutines.delay
import kotlinx.coroutines.isActive

@Composable
fun ForegroundAttachmentAudioPlayer(
    source: PlaybackSource,
    resumePositionMs: Long,
    onCheckpoint: (Long) -> Unit
) {
    val appContext = LocalContext.current.applicationContext
    val lifecycleOwner = LocalLifecycleOwner.current
    val checkpointCallback by rememberUpdatedState(onCheckpoint)

    // Owner gồm cả lifecycle; nếu Activity/route thay đổi,
    // tạo player mới và dispose player cũ.
    val player = remember(
        lifecycleOwner,
        source.accountScopeKey,
        source.noteId,
        source.attachmentId,
        source.mediaUri
    ) {
        newAttachmentPlayer(appContext)
    }

    var playing by remember(player) {
        mutableStateOf(player.isPlaying)
    }
    var playbackState by remember(player) {
        mutableIntStateOf(player.playbackState)
    }
    var hasError by remember(player) {
        mutableStateOf(false)
    }
    var positionMs by remember(player) {
        mutableLongStateOf(resumePositionMs.coerceAtLeast(0L))
    }

    DisposableEffect(player, lifecycleOwner) {
        val listener = object : Player.Listener {
            override fun onIsPlayingChanged(isPlaying: Boolean) {
                playing = isPlaying
            }

            override fun onPlaybackStateChanged(state: Int) {
                playbackState = state
            }

            override fun onPlayerError(error: PlaybackException) {
                hasError = true
            }
        }
        player.addListener(listener)

        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_STOP) {
                checkpointCallback(
                    player.currentPosition.coerceAtLeast(0L)
                )
                player.pause()
            }
        }
        lifecycleOwner.lifecycle.addObserver(observer)

        val item = MediaItem.Builder()
            .setMediaId(
                "${source.accountScopeKey}/${source.attachmentId}"
            )
            .setUri(source.mediaUri)
            .setMimeType(source.mimeType)
            .build()
        player.setMediaItem(item)

        // Seek được giữ nhưng KHÔNG bật playWhenReady.
        if (resumePositionMs > 0L) {
            player.seekTo(resumePositionMs)
        }
        player.prepare()

        onDispose {
            checkpointCallback(
                player.currentPosition.coerceAtLeast(0L)
            )
            lifecycleOwner.lifecycle.removeObserver(observer)
            player.removeListener(listener)
            player.release()
        }
    }

    LaunchedEffect(player) {
        while (isActive) {
            positionMs = player.currentPosition.coerceAtLeast(0L)
            delay(350L)
        }
    }

    val stateLabel = when {
        hasError -> "Không phát được tệp đính kèm"
        playbackState == Player.STATE_BUFFERING -> "Đang nạp âm thanh"
        playbackState == Player.STATE_ENDED -> "Đã phát hết"
        playing -> "Đang phát"
        else -> "Đã tạm dừng"
    }

    Column(Modifier.padding(16.dp)) {
        Text(source.displayName)
        Text(stateLabel)
        Text("Vị trí: ${positionMs / 1000L} giây")

        Row {
            Button(
                onClick = { player.play() },
                enabled = !hasError &&
                    playbackState != Player.STATE_ENDED
            ) {
                Text("Phát")
            }

            Button(
                onClick = { player.pause() },
                enabled = playing
            ) {
                Text("Tạm dừng")
            }

            Button(
                onClick = {
                    player.seekTo(0L)
                    hasError = false
                    if (playbackState == Player.STATE_IDLE) {
                        player.prepare()
                    }
                    player.play()
                }
            ) {
                Text("Phát từ đầu")
            }
        }
    }
}
~~~

**Đọc mã theo vòng đời:**

- `remember(...)` giữ đúng **một ExoPlayer** cho `scope-A/note-17/att-7` qua recomposition thông thường. Nếu đổi sang một attachment khác hoặc lifecycle owner khác, khóa thay đổi và player cũ được dispose.
- `DisposableEffect` là nơi **đăng ký/xóa listener** và **release** tài nguyên. Nó không được bỏ trống `onDispose`.
- Khi Activity đi `ON_STOP`, observer gọi `pause()` và gửi checkpoint; việc màn vẫn còn trong back stack không làm player tiếp tục phát.
- Khi Composable rời cây (đi màn khác, account switch, Activity destroy), `onDispose` gọi `release()`. Với playback preview, không giữ player chỉ để “có thể phát tiếp sau này”.
- `LaunchedEffect(player)` lấy elapsed time bằng poll có giới hạn, bị hủy khi player/composition đổi. Điều này không phải WorkManager hoặc một coroutine chạy nền độc lập.
- Nút `Phát` **chỉ kích hoạt khi người dùng nhấn**, không bật `playWhenReady=true` khi khởi tạo. Trong ví dụ, `Phát từ đầu` thử `prepare()` lại khi player đã ở `IDLE` vì lỗi/stop; lỗi khác cần xử lý theo contract.

**Giới hạn thực tế:** đây là bài học, chưa tích hợp seek slider, animation, audio waveform, replay policy và error retry chuyên sâu. Nếu mở một attachment khác trong khi player cũ còn phát, cần đảm bảo route cấp đúng nguồn và chỉ một player active. Khi foreground playback có thể bị mất quyền (logout/app lock) ngay lúc màn còn hiển thị, ViewModel phải **ngừng render player** hoặc phát sự kiện dừng kịp thời, không chỉ chờ `ON_STOP`.

### Một lưu ý về Android lifecycle

Nếu Composable được thêm vào cây khi Activity đã ở `STOPPED` (ví dụ render qua một host có lifecycle khác), một observer chỉ xử lý các **event tương lai** có thể chưa được gọi `ON_STOP` lần mới. Production nên đảm bảo chỉ chuẩn bị/cho phép play khi `Lifecycle.State.STARTED` (hoặc chính sách foreground khác) và rà state hiện tại ngay khi gắn observer. Trong ca tiêu chuẩn, UI bắt đầu ở màn foreground, nhưng test phải bao phủ màn đang/đã bị stop.

## 13. Checkpoint vị trí: lưu position, không tự khôi phục auto-play

Cần phân biệt:

- **Trạng thái media bền vững**: file attachment và metadata của nó (Room + filesDir).
- **Trạng thái điều khiển tạm**: isPlaying, buffering, seek queue, surface/decoder (nằm trong player).
- **Checkpoint UX**: vị trí nghe gần nhất, ví dụ `12_000L` ms, có thể lưu theo `(accountScopeKey, attachmentId)` khi user muốn tiếp tục sau rotate/recreate.

Một `SavedStateHandle`/ViewModel có thể lưu checkpoint nhỏ:

~~~kotlin
import androidx.lifecycle.SavedStateHandle

class AudioCheckpointStore(
    private val handle: SavedStateHandle
) {
    fun read(scope: String, attachmentId: String): Long {
        val key = key(scope, attachmentId)
        return handle.get<Long>(key) ?: 0L
    }

    fun save(scope: String, attachmentId: String, positionMs: Long) {
        handle[key(scope, attachmentId)] =
            positionMs.coerceAtLeast(0L)
    }

    private fun key(scope: String, attachmentId: String) =
        "audio-pos-$scope-$attachmentId"
}
~~~

**Đừng lưu player/Context/FileDescriptor vào SavedStateHandle.** Nếu cần checkpoint tồn tại lâu dài qua nhiều lần mở app, có thể dùng Room hoặc DataStore cho dữ liệu vị trí nhỏ gắn account; không lưu URI credential/token vào checkpoint. Bảo đảm key scoped, tránh note ID trùng giữa A/B.

### Khi user quay lại

1. Repository kiểm tài khoản và tệp còn được phép đọc.
2. Compose tạo ExoPlayer mới, gọi `setMediaItem` và `prepare()`.
3. `seekTo(12_000L)` (giới hạn vào duration hợp lệ khi biết).
4. UI hiển thị nút **Phát**; **không tự gọi `play()`** chỉ vì lifecycle trở lại `ON_START`.
5. Nếu người dùng nhấn Phát, tiếp tục từ checkpoint.

**Vị trí lưu chỉ là gợi ý UX**, không phải quyền truy cập. Nếu file bị thay thế, duration ngắn hơn hoặc session khác, cần reset/clamp checkpoint sau khi biết duration. Nếu play đã ở `STATE_ENDED`, có thể reset checkpoint 0 cho lần nghe sau, tùy chính sách.

### Rotation khác chuyển tài khoản

- **Rotation**: player theo Activity/Compose có thể được release và tạo mới; checkpoint có thể được restore. Không tự phát lại.
- **Process death**: source/metadata được nạp lại từ Room; checkpoint có thể được SavedStateHandle khôi phục theo khả năng Android, nhưng không bảo đảm player vẫn đang tồn tại.
- **Chuyển scope-A → scope-B**: player của A phải dừng/release; checkpoint A có thể giữ theo policy **chỉ cho A**, không cho B dùng. Không chuyển audio của A thành audio B.

## 14. Audio focus, tai nghe và chính sách âm thanh

Một ứng dụng có thể cùng lúc nhận cuộc gọi, nghe nhạc từ app khác hoặc phát qua tai nghe Bluetooth. Nếu không phối hợp **audio focus**, ghi chú có thể phát đè lên âm thanh khác.

Trong Media3 ExoPlayer:

~~~kotlin
val attrs = AudioAttributes.Builder()
    .setUsage(C.USAGE_MEDIA)
    .setContentType(C.AUDIO_CONTENT_TYPE_SPEECH)
    .build()

val player = ExoPlayer.Builder(context)
    .setAudioAttributes(attrs, /* handleAudioFocus */ true)
    .setHandleAudioBecomingNoisy(true)
    .build()
~~~

**Đừng tự xin audio focus lần thứ hai** bằng AudioManager khi đã bật `handleAudioFocus=true`, trừ khi bạn có kiến trúc khác được thiết kế/kiểm chứng. Player có thể bị pause/suppress khi ứng dụng khác lấy audio focus, nên `playWhenReady` không luôn đồng nghĩa `isPlaying`.

**Rút tai nghe:** `setHandleAudioBecomingNoisy(true)` giúp pause khi định tuyến audio đột nhiên trở về loa máy. Điều này đặc biệt quan trọng vì ghi âm đính kèm có thể là nội dung riêng tư. Kiểm thử cả tai nghe có dây/Bluetooth khi có thể.

**Không tự thay đổi âm lượng hệ thống** để “bảo đảm người dùng nghe được” khi focus bị giành. Nếu cần phát tín hiệu/voice prompt ngắn khác media, việc lựa chọn audio attributes và focus phải theo loại nội dung, không áp đặt tất cả như nhau.

## 15. Xử lý lỗi player và quyền URI

`Player.Listener.onPlayerError` cung cấp `PlaybackException`, nhưng một exception không tự cho biết phải xin quyền rộng. Cần phân loại theo nguồn:

| Trường hợp | Biểu hiện | Cách xử lý hợp lý |
| --- | --- | --- |
| File `filesDir` bị xóa | Mở nguồn lỗi, player chuyển trạng thái lỗi | Báo thiếu file; nhập/tải lại đúng attachment |
| `content://` URI hết grant | Có thể gặp lỗi truy cập/`SecurityException` ở tầng đọc | Yêu cầu chọn lại đúng tài liệu hoặc kiểm persistable grant |
| SAF provider đã xóa/move file | `FileNotFound`/I/O | Chọn lại hoặc dùng bản copy trong filesDir |
| Codec/định dạng không hỗ trợ | Lỗi decoder/source | Báo không phát được, hướng nhập file khác/convert có kiểm soát |
| MP3 hỏng/truncated | Buffering/lỗi decode | Báo dữ liệu hỏng, không vòng retry vô hạn |
| Remote URL 401/403 | Auth/permission server, có thể stream lỗi | Làm mới đúng account hoặc yêu cầu reauth; không dùng token tài khoản khác |
| Mạng mất khi streaming | Buffering/HTTP error | Cho thử lại có kiểm soát hoặc tải offline bằng Repository/WorkManager |
| Player nhận `ON_STOP` | Audio pause | Đây là UX policy, **không phải lỗi** |
| Tai nghe bị rút | Pause do noisy route | Hiển thị có thể nhấn Play, không tự ép phát loa |
| Audio focus bị app khác chiếm | `isPlaying=false`/suppress | Tôn trọng focus, không spam request |

Một lớp ánh xạ error sang text an toàn:

~~~kotlin
import androidx.media3.common.PlaybackException

enum class PlaybackFailureCategory {
    UNREADABLE,
    UNSUPPORTED,
    TEMPORARY,
    UNKNOWN
}

fun categorize(error: PlaybackException): PlaybackFailureCategory {
    return when (error.errorCode) {
        PlaybackException.ERROR_CODE_IO_FILE_NOT_FOUND,
        PlaybackException.ERROR_CODE_IO_NO_PERMISSION ->
            PlaybackFailureCategory.UNREADABLE

        PlaybackException.ERROR_CODE_DECODING_FAILED,
        PlaybackException.ERROR_CODE_PARSING_CONTAINER_UNSUPPORTED ->
            PlaybackFailureCategory.UNSUPPORTED

        PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_FAILED,
        PlaybackException.ERROR_CODE_IO_NETWORK_CONNECTION_TIMEOUT ->
            PlaybackFailureCategory.TEMPORARY

        else -> PlaybackFailureCategory.UNKNOWN
    }
}
~~~

Các mã lỗi tùy loại player/source và phiên bản Media3. Đây là **bản phân loại minh họa**; sản phẩm cần test lỗi thực tế và có thể kiểm cả `error.cause` trong môi trường chẩn đoán an toàn. Không đưa `error.message`, tên file nhạy cảm hoặc URI có token vào telemetry. Một lỗi không đọc được từ `filesDir` cần kiểm dữ liệu và quyền account, **không phải yêu cầu `READ_MEDIA_AUDIO`**.

## 16. Khi nào dùng MediaSessionService để phát nền?

**Ca cơ sở của bài không cần phát nền.** `ForegroundAttachmentAudioPlayer` chủ động pause khi app `ON_STOP` và release khi màn chi tiết bị đóng. Đừng xóa `pause()` chỉ vì muốn nghe tiếp khi khóa màn, bởi player đang thuộc một Composable có thể bị giải phóng bất kỳ lúc nào.

Nếu yêu cầu thay đổi thành **“vẫn nghe tiếp khi rời ứng dụng, có điều khiển trên lockscreen/tai nghe”**, kiến trúc phải đổi:

| Tiêu chí | Nghe thử trong màn (ca cơ sở) | Phát liên tục ở nền |
| --- | --- | --- |
| Ai sở hữu player? | Màn Compose có `DisposableEffect` | `MediaSessionService` |
| Khi Activity `ON_STOP` | `pause()` | Có thể tiếp tục nếu người dùng/chính sách cho phép |
| Khi màn rời composition | `release()` | UI chỉ ngắt controller; service quyết định vòng đời player |
| Điều khiển từ lockscreen/Bluetooth | Không yêu cầu | `MediaSession`/`MediaController` |
| Thông báo media | Không cần | Media session notification khi cần |
| Foreground service permissions | Không dùng | Cần theo service/mediaPlayback type và targetSdk |
| Bảo mật nội dung đính kèm | Không đưa nội dung lên lockscreen | **Phải thiết kế metadata/notification privacy rõ** |
| Account switch/logout | Dừng/release màn A | Service phải **dừng stream A** theo account policy, không giữ âm thanh A khi đã logout |

### Ví dụ kiến trúc service khi sản phẩm thật sự cần phát nền

Sử dụng artifact `androidx.media3:media3-session` cùng phiên bản với ExoPlayer:

~~~kotlin
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.session.MediaSession
import androidx.media3.session.MediaSessionService

class NoteAudioPlaybackService : MediaSessionService() {
    private var mediaSession: MediaSession? = null

    override fun onCreate() {
        super.onCreate()

        val attrs = AudioAttributes.Builder()
            .setUsage(C.USAGE_MEDIA)
            .setContentType(C.AUDIO_CONTENT_TYPE_SPEECH)
            .build()

        val player = ExoPlayer.Builder(this)
            .setAudioAttributes(attrs, true)
            .setHandleAudioBecomingNoisy(true)
            .build()

        mediaSession = MediaSession.Builder(this, player).build()
    }

    override fun onGetSession(
        controllerInfo: MediaSession.ControllerInfo
    ): MediaSession? {
        // Mẫu tối thiểu: production phải kiểm policy
        // external controllers/owner và media metadata.
        return mediaSession
    }

    override fun onDestroy() {
        mediaSession?.run {
            player.release()
            release()
        }
        mediaSession = null
        super.onDestroy()
    }
}
~~~

Manifest khi chạy foreground playback service:

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE" />
    <uses-permission
        android:name="android.permission.FOREGROUND_SERVICE_MEDIA_PLAYBACK" />

    <application>
        <service
            android:name=".playback.NoteAudioPlaybackService"
            android:exported="true"
            android:foregroundServiceType="mediaPlayback">
            <intent-filter>
                <action android:name="androidx.media3.session.MediaSessionService" />
            </intent-filter>
        </service>
    </application>
</manifest>
~~~

**Cảnh báo ranh giới:** Đây chỉ là **khung service**, không phải implementation production có thể mở mọi đính kèm ngay. UI cần dùng `MediaController` kết nối tới session, service phải tự xác minh URI/owner và quyền, xử lý callback, audio focus, session commands, việc foreground/notification và hành vi logout. Ví dụ `onGetSession` trả session không điều kiện để thể hiện wiring tối thiểu; với file riêng tư cần có **chính sách chấp nhận controller, các lệnh được phép và metadata đưa ra ngoài**. Nếu không có yêu cầu media control từ app ngoài, kiểm/giới hạn kết nối theo security design và hệ điều hành.

**Quyền notification:** Với MediaSession hợp lệ, thông báo liên quan media session được Android 13+ miễn khỏi cơ chế xin `POST_NOTIFICATIONS` runtime cho notification kiểu media, nhưng các thông báo khác của app vẫn theo chính sách chung. Foreground service có những yêu cầu loại service, permission và thời điểm khởi chạy tùy Android/targetSdk. Không thể “xin POST_NOTIFICATIONS rồi dùng WorkManager như player” để thay kiến trúc session.

**Dữ liệu riêng tư:** Trong app sổ tay, âm thanh của ghi chú có thể chứa bí mật. Metadata track, tên ghi chú, ảnh bìa và nút điều khiển trên lockscreen/Bluetooth/car system là kênh hiển thị khác ngoài màn note. Chỉ phát nền nếu người dùng đã đồng ý và account/lock policy cho phép; có thể ẩn/giảm metadata nhạy cảm.

### WorkManager không thay thế MediaSessionService cho playback

WorkManager dùng để **tải hoặc đồng bộ file âm thanh** khi mất mạng (công việc có thể trì hoãn). Nó **không** phải nơi duy trì một track đang phát cho người dùng và không phải giải pháp thay thế audio focus/media controls. Khi worker tải xong một attachment, Room đổi `importedCompletely` hoặc `downloaded` để UI có thể bấm Play; **không tự phát âm thanh từ Worker**.

## 17. Room/WorkManager: tải đính kèm khác với phát đính kèm

Một note offline-first có thể có metadata ghi âm nhưng bytes chưa có trên thiết bị. Trước khi phát:

1. ViewModel hỏi Repository file `att-7` của `scope-A` có **được phép** và đã tải/import hoàn chỉnh chưa.
2. Nếu đã có file local: resolve URI, tạo MediaItem, hiển thị nút Play.
3. Nếu file chưa có: UI hiển thị “Chưa tải xuống”; người dùng có thể yêu cầu tải.
4. Repository/WorkManager tải với **đúng credential tài khoản A**, stream vào file tạm, validate size/type/hash nếu hợp đồng cho phép, rồi chuyển thành file bền vững.
5. Commit metadata Room thể hiện file đã sẵn sàng sau khi file được ghi xong; nếu crash giữa file rename và Room update cần cleanup/reconcile.
6. UI quan sát `Room Flow` và chỉ khi content ready mới cho phát.

~~~mermaid
sequenceDiagram
    participant U as Compose
    participant V as ViewModel
    participant D as Room
    participant W as WorkManager
    participant R as Repository
    participant P as ExoPlayer

    U->>V: Chọn att-7 của scope-A
    V->>D: Query metadata đúng scope
    alt Đã có file local
        D-->>V: Attachment ready + local URI
        V-->>U: Hiện nút Play
        U->>P: setMediaItem + prepare + play
    else Chưa có file local
        D-->>V: Attachment pending download
        V->>W: Enqueue download(scope-A, att-7)
        W->>R: Tải bytes bằng credential A
        R->>D: Commit file ready metadata
        D-->>V: Flow ready
        V-->>U: Cho phép Play
    end
    Note over P: ON_STOP pause; screen dispose release
~~~

**Đừng chia sẻ một URI `file://` nội bộ với server để server “tải” file từ máy.** Remote sync cần HTTPS request/response truyền bytes theo API, outbox và auth; file URI/content URI là cơ chế truy cập cục bộ Android.

**Không đọc auth token từ tài khoản đang mở lúc Worker chạy.** WorkRequest được gắn `accountScopeKey` khi enqueue, vì UI có thể đã chuyển A→B. Worker phải nhận token đúng A hoặc dừng/đợi xác thực lại A theo policy. Về phát nội bộ, UI cũng phải chặn truy cập bản ghi A khi người dùng đang ở B.

## 18. Chuyển tài khoản, logout và bảo vệ âm thanh riêng tư

Bài này dùng hai tài khoản có thể có cùng `attachmentId=att-7`. Đường phát an toàn được quyết định theo **ba thông tin**:

- **Dữ liệu:** attachment thuộc `scope-A`, `note-17`, `att-7`.
- **Quyền:** người dùng được đọc ghi chú A trong trạng thái session/local unlock phù hợp.
- **Vòng đời:** màn A còn được hiển thị và được phép tiếp tục preview.

### Khi người dùng chuyển A sang B

~~~text
08:07  Người dùng chọn scope-B.
       SelectedScope chuyển thành B.
       ViewModel hủy/đổi Flow của màn note A.
       ForegroundAttachmentAudioPlayer(A) bị rời composition.
       DisposableEffect.onDispose:
         -> player.pause() (có thể trước release nếu đang phát)
         -> player.release()
       UI B chỉ query Room bằng scope-B.
       Không tự tạo/tiếp tục MediaItem thuộc A trong màn B.
~~~

Trong ví dụ code mục 12, `release()` đủ để dừng và trả tài nguyên khi Composable bị dispose; nếu muốn ghi checkpoint trước khi ngừng, đã dùng callback `onCheckpoint`. **Không chỉ đổi title trên UI rồi giữ player A chạy** trong một singleton.

### Khi app bị khóa hoặc user logout

- Nếu access policy yêu cầu **khóa cache khi logout**, tắt player trước hoặc đồng thời với việc tước quyền, không đợi activity `ON_STOP`.
- Chỉ xóa file audio A theo chính sách đã công bố/được user xác nhận. **Nếu có thay đổi chưa đồng bộ**, cảnh báo hậu quả trước khi xóa bền vững.
- Nếu file chứa thông tin nhạy cảm, cân nhắc mã hóa/private storage và metadata minimization. Chỉ vì có `filesDir` không đồng nghĩa không cần thiết kế security.
- Nếu đang phát nền qua `MediaSessionService`, app phải gửi sự kiện policy để **dừng audio A trong service** khi logout/A bị thu hồi; release một Composable controller không tự stop service.
- Khi chuyển sang B, **không gắn source A vào player mới với title B**; phải resolve attachment lại bằng scope B.
- Nếu app có “mở khóa ghi chú bằng BiometricPrompt”, local unlock khác với quyền server và không tự cấp `READ_MEDIA_AUDIO`.

### Race thay URI khi đang phát

Một job tải tệp mới có thể thay file dưới cùng đường dẫn trong lúc Media3 đang mở. Đừng overwrite file đang phát. Dùng versioned/immutable file names hoặc một cơ chế thay thế sau khi player dừng; metadata Room và file phải cùng version. Với URI SAF, provider có thể thay đổi bytes hoặc thu hồi quyền; player cần xử lý lỗi, không retry vô hạn với cùng URI hỏng.

## 19. Unit test cho lifecycle: pause ở stop, release ở exit

`ExoPlayer` thật phụ thuộc Android/decoder, nên logic vòng đời có thể tách thành một interface để test thuần Kotlin:

~~~kotlin
interface AudioPlayerPort {
    fun play()
    fun pause()
    fun release()
}

class ForegroundPlaybackLifecycle(
    private val player: AudioPlayerPort
) {
    private var disposed = false

    fun onUserPlay() {
        if (!disposed) player.play()
    }

    fun onAppStop() {
        if (!disposed) player.pause()
    }

    fun onScreenExit() {
        if (!disposed) {
            disposed = true
            player.release()
        }
    }
}
~~~

JUnit 4 fake:

~~~kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

private class FakeAudioPlayer : AudioPlayerPort {
    var plays = 0
    var pauses = 0
    var releases = 0

    override fun play() {
        plays++
    }

    override fun pause() {
        pauses++
    }

    override fun release() {
        releases++
    }
}

class PlaybackLifecycleTest {

    @Test
    fun userStartsPlaybackButOnStopPauses() {
        val fake = FakeAudioPlayer()
        val lifecycle = ForegroundPlaybackLifecycle(fake)

        lifecycle.onUserPlay()
        lifecycle.onAppStop()

        assertEquals(1, fake.plays)
        assertEquals(1, fake.pauses)
        assertEquals(0, fake.releases)
    }

    @Test
    fun screenExitReleasesOnlyOnce() {
        val fake = FakeAudioPlayer()
        val lifecycle = ForegroundPlaybackLifecycle(fake)

        lifecycle.onUserPlay()
        lifecycle.onScreenExit()
        lifecycle.onScreenExit()
        lifecycle.onAppStop()

        assertEquals(1, fake.plays)
        assertEquals(1, fake.releases)
        assertEquals(0, fake.pauses)
    }

    @Test
    fun returningToForegroundDoesNotAutoPlay() {
        val fake = FakeAudioPlayer()
        val lifecycle = ForegroundPlaybackLifecycle(fake)

        lifecycle.onUserPlay()
        lifecycle.onAppStop()
        // Không có onStart tự động play.
        assertEquals(1, fake.plays)

        lifecycle.onUserPlay()
        assertEquals(2, fake.plays)
    }
}
~~~

**Giải thích:** Test chứng minh policy **chỉ play từ user action, pause khi stop, release một lần**. Nó không chứng minh Media3 Player.Listener hay Android lifecycle thực; đoạn adapter `LifecycleEventObserver`/`DisposableEffect` vẫn phải test riêng trong Compose instrumentation. Fake cũng không tự kiểm Android audio focus/decoder.

### Test Compose route với owner scope

Dùng UI test với fake Repository/PlaybackSource:

~~~text
1. UI ở scope-A, note-17 có att-7.
2. User nhấn Play → fake port ghi nhận play(A, att-7).
3. Chuyển selected account sang scope-B.
4. Composable owner A biến mất.
5. Assert release(A, att-7) được gọi.
6. UI B không hiển thị title/nội dung/metadata audio A.
7. Quay lại A → player mới được tạo nhưng chưa auto play.
~~~

Nếu ViewModel/Repository loading `PlaybackSource` bất đồng bộ, cần kiểm **scope của kết quả với scope đang chọn trước khi render**. Một response nguồn A về muộn sau switch B không được đưa vào player B.

### Test SAF URI mất quyền sau khởi động lại

1. Chọn một tệp audio qua `ACTION_OPEN_DOCUMENT`.
2. Test chiến lược **giữ URI**: nếu provider cho persistable grant, lưu READ URI permission hợp lệ và kiểm phát sau recreate/reboot (khi môi trường test cho phép).
3. Test chiến lược **copy private**: sau khi copy hoàn tất/Room commit, bỏ khả năng đọc URI nguồn nhưng vẫn phát được file `filesDir`.
4. Test URI không còn đọc được: UI báo không thể phát/cho chọn lại, **không xin READ_MEDIA_AUDIO vô cớ**.
5. Test xóa/move document nguồn: persistable permission **không bảo đảm file luôn còn**, nên xử lý lỗi.

### Test lỗi Media3 trên thiết bị

Dùng một fixture MP3 ngắn được kiểm chứng, một file corrupted và một MIME/container không hỗ trợ. Kiểm `STATE_READY`, `STATE_ENDED` và `onPlayerError`, không test bằng chờ `Thread.sleep` dài và không gọi codec trong JVM thuần. Nếu cần test seek, sử dụng event/condition sync và cho dung sai thời gian hợp lý.

## 20. Ma trận kiểm thử: quyền, Media3, vòng đời và offline

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| T01 | A mở note-17 có att-7 hoàn chỉnh trong filesDir | UI cho nghe thử khi access policy hợp lệ |
| T02 | Tệp của app trong `filesDir` | Không xin `READ_MEDIA_AUDIO`/`RECORD_AUDIO` |
| T03 | Người dùng chỉ chọn audio bằng SAF | Grant đúng tài liệu, không đòi quyền quét toàn bộ thư viện |
| T04 | Source URI từ OpenDocument | `ContentResolver` mở được khi grant còn hiệu lực |
| T05 | Có persistable READ grant hợp lệ | URI có thể được dùng sau reboot trong phạm vi grant |
| T06 | Không có persistable grant | Không giả định URI sống qua reboot; cần copy/choose lại |
| T07 | Provider di chuyển/xóa tài liệu | Playback báo không đọc được, không crash/vòng xin permission |
| T08 | SAF copy vào filesDir hoàn tất | Có thể phát offline không phụ thuộc source URI |
| T09 | App bị kill giữa copy | File `*.partial` không được coi là importedCompletely |
| T10 | File import quá quota | Hủy nhập và dọn partial, UI báo lỗi |
| T11 | File thực không phải MP3 nhưng đổi đuôi mp3 | Decoder/MIME validation phát hiện hoặc báo không hỗ trợ |
| T12 | Room có metadata nhưng file đã bị xóa | Không cho play giả; hỗ trợ nhập/tải lại |
| T13 | A/B trùng `attachmentId=att-7` | DAO/Resolver không trả tệp sai scope |
| T14 | User logout A trong khi A đang phát | Player A dừng/release đúng policy |
| T15 | User switch A→B khi playback đang chạy | Dispose A; UI B không render audio/metadata A |
| T16 | Source A về muộn sau khi UI đã chọn B | Kết quả bị bỏ/không gắn vào player B |
| T17 | Recomposition khi source không đổi | Không tạo thêm ExoPlayer |
| T18 | `ON_STOP` khi đã phát tới 12.000ms | Ghi checkpoint và pause |
| T19 | `ON_START` sau `ON_STOP` | **Không tự phát**, cần click của người dùng |
| T20 | Người dùng nhấn Phát tiếp | Tiếp tục từ checkpoint hợp lệ |
| T21 | Rotation | Old player release, new player chưa auto play |
| T22 | Process death/recreation | Room vẫn có attachment; khôi phục checkpoint theo policy |
| T23 | Screen dispose/navigate away | `release()` một lần, xóa listener |
| T24 | Player error trong khi nghe | UI hiện lỗi an toàn, không log đường dẫn nhạy cảm |
| T25 | `STATE_READY` nhưng `playWhenReady=false` | UI không báo đang phát |
| T26 | `STATE_BUFFERING` | UI báo đang nạp, không báo playback thành công |
| T27 | `STATE_ENDED` | UI cho phát từ đầu/reset checkpoint theo policy |
| T28 | Tai nghe rút giữa đoạn riêng tư | Media3 pause, không tiếp tục phát loa bất ngờ |
| T29 | App khác giành audio focus | Player tôn trọng focus, UI phản ánh `isPlaying` thực |
| T30 | Người dùng bấm Pause | Player ngừng, không release nếu màn vẫn hiển thị |
| T31 | Tệp dài hoặc VBR | Seek/progress không giả định duration luôn đã biết |
| T32 | Android không hỗ trợ codec nhất định | PlaybackException được phân loại; UI không crash |
| T33 | Nguồn remote URL bị 401/403 | Không dùng token tài khoản đang mở khác |
| T34 | WorkManager đang tải file | Chưa cho play file partial; không tự autoplay lúc tải xong |
| T35 | Muốn nghe khi khóa màn hình | Dùng MediaSessionService/MediaController đúng chính sách |
| T36 | Ca foreground-only nhưng app có FGS permission thừa | Xóa quyền không cần thiết, áp dụng least privilege |
| T37 | Dùng `POST_NOTIFICATIONS` để thay session | Không coi permission này là cơ chế playback nền |
| T38 | TalkBack/font lớn | Nút Phát/Tạm dừng/Phát từ đầu có label rõ |
| T39 | Nội dung/tên tệp có dữ liệu riêng tư | Không đưa raw URI/token/audio bytes vào logs/telemetry |
| T40 | Test stress mở/đóng màn nhiều lần | Không tăng player/decoder/file handle không giới hạn |
| T41 | Quay lại màn ở vị trí lớn hơn duration | Clamp/reset checkpoint an toàn |
| T42 | Xóa file sau logout đúng policy | Không tự xóa bản ghi chưa đồng bộ mà không xử lý hậu quả |

### Lớp kiểm thử phù hợp

**Unit:** policy owner, vòng đời pause/release, checkpoint, mapping source/error. **Room/instrumented:** DAO lọc `scope/note/attachment`, file private tồn tại và không bị partial, SAF permission nếu chọn chiến lược giữ URI. **Media3 instrumentation:** prepare/play/seek/error, codec thực, audio focus/noisy route khi có thể điều khiển. **Compose UI:** recomposition, navigation, rotation, account switch, button semantics. **WorkManager:** tải tệp offline/retry và commit metadata đúng scope, **không tự phát** từ Worker. **Thiết bị thật:** khóa màn, Bluetooth/tai nghe, cuộc gọi, các phiên bản Android, stress tài nguyên.

Một test `player.play()` không ném exception **không chứng minh** âm thanh đã phát, vì player có thể vẫn buffering/suppressed/error. Dùng event và trạng thái có thể quan sát, cùng fixture và kiểm âm thanh trên thiết bị phù hợp.

## 21. Sai lầm thường gặp và cách khắc phục

| Lỗi | Hậu quả | Cách sửa |
| --- | --- | --- |
| Gọi `ExoPlayer.Builder` trong thân Composable mỗi recomposition | Nhiều player/decoder, phát đè, leak | Owner ổn định qua `remember`, release ở `DisposableEffect` |
| Quên `release()` khi rời màn | Giữ tài nguyên và có thể phát sai màn | Release đúng vòng đời owner |
| Chỉ pause trong `onDestroy` | Audio còn phát khi app background | Áp policy `ON_STOP` cho foreground-only |
| Tự gọi `play()` khi `ON_START` | Âm thanh tự bật sau khóa màn/rotation | Chỉ play từ sự kiện người dùng |
| Giữ một player toàn app cho mọi account mà không quản owner | B có thể nghe nội dung A | Scope-bound source, dừng/release khi switch/logout |
| ViewModel lưu player nhưng màn đã đóng vẫn phát | Owner sai vòng đời | Player thuộc màn hoặc chuyển hẳn sang MediaSessionService |
| Worker tự gọi `player.play()` khi download xong | Autoplay không được yêu cầu | Worker chỉ tải/commit, UI foreground quyết định |
| Cho rằng `STATE_READY` luôn đang phát | Hiển thị sai | Dùng `isPlaying` và playback suppression |
| Poll currentPosition mỗi 1ms | Tốn CPU/pin/recomposition | UI progress có nhịp hợp lý |
| Lưu `ExoPlayer` trong `SavedStateHandle` | Không serializable, tài nguyên lỗi | Chỉ lưu checkpoint nhỏ |
| Quên audio focus | Phát đè lên audio app khác | ExoPlayer quản focus bằng setAudioAttributes |
| Tự xin focus lần hai khi ExoPlayer đã handle | Xung đột focus callback | Một chủ sở hữu focus rõ |
| Rút tai nghe làm phát ra loa ngoài | Rò nội dung riêng tư | `setHandleAudioBecomingNoisy(true)` |
| Dùng `File(uri.path)` trên SAF URI | Không phải filesystem path | ContentResolver/Media3 content URI |
| Không persist SAF URI nhưng lại lưu dùng vĩnh viễn | Mất quyền sau reboot | Persist grant đúng hoặc copy filesDir |
| Cho rằng persist grant bảo đảm file tồn tại | Provider có thể xóa/move | Xử lý file missing |
| Xin `READ_MEDIA_AUDIO` chỉ để mở file filesDir | Quyền không cần | Không xin quyền đọc thư viện |
| Xin `RECORD_AUDIO` để phát MP3 | Sai mục đích quyền | Chỉ cần cho chức năng thu micro |
| Lưu file duy nhất trong cacheDir | Có thể bị Android dọn | Lưu attachment bền trong filesDir |
| Ghi tệp copy rồi đánh dấu Room ready trước khi close | Player đọc file partial | File hoàn tất rồi Room ready |
| Đổi đuôi mọi source thành mp3 | Codec/MIME không khớp | Dùng metadata/kiểm định dạng thực |
| Lấy URI/path chưa kiểm từ Intent rồi phát | Truy cập dữ liệu ngoài ý định | Repository kiểm scope, MIME, nguồn, quyền |
| Cho phép UI B render source A đến muộn | Rò nội dung qua account switch | Flow keyed by owner và guard |
| Log media URL, Bearer token, raw error message | Lộ dữ liệu | Telemetry đã giảm dữ liệu |
| Dùng MediaSessionService cho mọi file nghe thử | Tăng complexity/FGS quyền không cần | Chỉ dùng khi có yêu cầu phát nền |
| MediaSession notification hiện tên note nhạy cảm | Lộ trên lockscreen/thết bị liên kết | Metadata/notification privacy policy |
| Tin `WorkInfo.SUCCEEDED` là file đã phát | Lẫn download với playback | Room file ready và Player state tách nhau |

**Cách debug theo lớp:** đầu tiên kiểm account/attachment permission, tiếp theo file/URI còn truy cập được, tiếp theo MediaItem/MIME/codec, sau đó trạng thái player và lifecycle, cuối cùng audio focus/thiết bị đầu ra. Không xin thêm quyền rộng khi nguyên nhân là thiếu file hoặc player đã release.

## 22. Bài thực hành: phát att-7, tạm dừng và khôi phục đúng lúc

**Dữ kiện cơ sở:**

Ứng dụng Study Notes quản lý hai tài khoản. Ghi chú của A có file âm thanh đã được nhập thành công bằng SAF rồi copy vào kho private:

| Dữ kiện | Giá trị |
| --- | --- |
| Selected account ở 08:00 | `scope-A` đã được mở khóa hợp lệ |
| Ghi chú | `note-17` |
| Audio attachment | `att-7` |
| Tên hiển thị | “Ghi âm bài học.mp3” |
| MIME/codec | `audio/mpeg`, MP3 hỗ trợ trên thiết bị test |
| Kích thước | **2 MiB** |
| Thời lượng | **75.000 ms = 1 phút 15 giây** |
| Đường dẫn app-private | `filesDir/attachments/scope-A/att-7.mp3` |
| Room | `importedCompletely=true`, owner `scope-A` |
| Chính sách | Chỉ phát khi màn note hiển thị; `ON_STOP` pause; dispose release |
| 08:05 | Người học bấm “Phát” |
| 08:05:12 | Âm thanh đã đạt `currentPosition=12_000L` ms rồi Activity `ON_STOP` |
| 08:06 | Màn foreground trở lại; checkpoint 12.000ms vẫn được giữ |
| 08:07 | Người học chuyển sang tài khoản `scope-B` |
| WorkManager | Không có tác vụ phát; nếu có download/sync thì là đường dữ liệu riêng |

### Nhiệm vụ

1. Vì sao app **không cần `READ_MEDIA_AUDIO` hoặc `RECORD_AUDIO`** để phát file đã nằm trong `filesDir`?
2. Mô tả đường dữ liệu `Room → AttachmentPlaybackResolver → MediaItem → ExoPlayer → Compose`; đâu là chốt quyền truy cập?
3. Viết dependency `media3-exoplayer` và giải thích vì sao các artifact Media3 phải dùng phiên bản tương thích.
4. Tạo player có `handleAudioFocus=true` và `setHandleAudioBecomingNoisy(true)`.
5. Tại 08:05, phương thức nào chuẩn bị file và phương thức nào thực sự yêu cầu phát? Có nên gọi `play()` ngay trong constructor hoặc `remember` không?
6. Tại 08:05:12, Activity vào `ON_STOP`. Player phải làm gì? Checkpoint nào được giữ?
7. Tại 08:06, khi người dùng quay lại, có nên tự bật âm thanh? Nếu người dùng bấm Phát, bắt đầu từ vị trí nào?
8. Nếu Android xoay màn, làm sao tránh hai player cùng phát? Dữ liệu nào được phép khôi phục từ `SavedStateHandle`?
9. Khi người học chuyển `scope-A → scope-B` lúc 08:07, điều gì xảy ra với player A và checkpoint A?
10. Tại sao không dùng `File(uri.path)` khi attachment chưa được copy mà vẫn là SAF `content://` URI?
11. Nếu `onPlayerError` báo thiếu quyền URI, có nên bật dialog `READ_MEDIA_AUDIO` ngay không?
12. Viết một test giả lập `ON_STOP` và assert pause; một test rời màn và assert release chỉ một lần.
13. Nếu âm thanh đã phát đến cuối (75.000ms), `STATE_ENDED` khác `STATE_READY` ở điểm nào? “Phát từ đầu” cần làm gì?
14. Khi người học rút tai nghe lúc đang nghe một ghi âm riêng tư, cơ chế nào giúp tránh tiếp tục phát ra loa?
15. Nêu cách test một file bị xóa hoặc bị hỏng mà không crash UI.
16. Nếu người dùng muốn **vẫn nghe khi khóa màn** thay vì pause, cần đổi những thành phần kiến trúc nào?
17. Vì sao `WorkManager` có thể tải MP3 nhưng không nên tự quản phiên phát audio?
18. Nêu ba dữ liệu không được đưa vào logs, SavedStateHandle hoặc media notification nếu có thể lộ nội dung riêng tư.

### Đáp án tự đối chiếu cho ca cơ sở

| Mốc | Source/owner | Player/UX mong đợi | Checkpoint |
| --- | --- | --- | --- |
| 08:00 | `scope-A/note-17/att-7`, file ready | Chưa phát, có nút Nghe thử | 0ms |
| 08:05 | A, file MP3 local | `setMediaItem`, `prepare`, người dùng nhấn `play` | Đang tăng |
| **08:05:12** | A, file giữ nguyên | **`ON_STOP → pause()`**, không tiếp tục phát nền | **12.000ms** |
| **08:06** | A, quyền còn hợp lệ | **Chưa tự phát**; chờ người học nhấn Phát | **12.000ms** |
| Sau khi bấm Phát | A | Phát tiếp từ mốc tương ứng, không từ đầu | Tăng tiếp |
| **08:07** | Chuyển sang B | **Dispose/release player A**; UI B không thấy audio A | A giữ checkpoint theo policy |

**Giải thích kết quả:**

- **Câu 1–2:** File riêng trong `filesDir` do ứng dụng sở hữu, nên không cần quyền truy cập thư viện âm thanh của ứng dụng khác hay quyền ghi âm micro. Repository vẫn phải kiểm quyền đọc theo scope A.
- **Câu 3–5:** Khởi tạo `ExoPlayer.Builder`, `setMediaItem`, `prepare`. `play()` chỉ chạy khi người dùng chủ động yêu cầu, không tự chạy khi khởi tạo Composable.
- **Câu 6–8:** `ON_STOP` pause và lưu checkpoint `12_000L`. Khi foreground trở lại không auto resume; tạo player mới nếu cần, `seekTo(12_000L)` rồi chờ click. Sau rotation hoặc process death, chỉ metadata/checkpoint nhỏ được khôi phục, không khôi phục ExoPlayer instance.
- **Câu 9:** Khi UI rời màn A hoặc scope thay đổi, `DisposableEffect.onDispose` release player A, tránh B nghe bản âm thanh A. Checkpoint A không được dùng cho B.
- **Câu 10–11:** `content://` URI không phải filesystem path; dùng Media3/ContentResolver với grant hợp lệ. Nếu bị thu hồi quyền, chọn lại tài liệu hoặc dùng bản copy đã nhập — không xin `READ_MEDIA_AUDIO` nếu không truy cập thư viện.
- **Câu 12:** Fake test ở mục 19 kiểm `pause` và `release`; cần instrumentation test cho lifecycle/Media3 thật.
- **Câu 13:** `STATE_ENDED` đã tới cuối file; nút Phát từ đầu seek về 0 và yêu cầu play, tùy trạng thái có thể cần prepare.
- **Câu 14:** Audio attributes xử lý focus và `setHandleAudioBecomingNoisy(true)` hỗ trợ pause khi rút tai nghe.
- **Câu 15:** Dùng file fixture thiếu/hỏng, assert `onPlayerError` và UI text an toàn; không log URI chứa dữ liệu nhạy cảm.
- **Câu 16:** Chuyển owner player sang `MediaSessionService`, UI dùng `MediaController`, cấu hình foreground service type/permissions/notification và chính sách account/privacy.
- **Câu 17:** WorkManager dùng để tải/sync bytes có thể trì hoãn, còn MediaSession chịu trách nhiệm nghe âm thanh tương tác với người dùng.
- **Câu 18:** Không đưa audio bytes, access token, raw URI/đường dẫn chứa dữ liệu cá nhân, tiêu đề note nhạy cảm hoặc nội dung speaker vào logs/SavedState/lockscreen metadata.

### Biến thể độc lập A — SAF URI chưa được copy

**Thay một giả định:** Thay vì lưu trong `filesDir`, attachment vẫn là `content://` URI từ `ACTION_OPEN_DOCUMENT` và app chưa có bản copy local. Sau reboot, provider không còn cấp quyền READ vì ứng dụng **chưa lấy persistable grant**.

**Đáp án:** Không cố phát bằng `File(uri.path)` và không xin `READ_MEDIA_AUDIO` để thay thế. UI báo không truy cập được tài liệu, yêu cầu chọn lại; hoặc nếu nguồn còn truy cập qua một luồng chọn mới, copy vào private storage rồi cập nhật Room. Đối với URI do OpenDocument cấp grant persistable hợp lệ, có thể lưu quyền READ trước reboot theo chính sách.

### Biến thể độc lập B — yêu cầu phát khi khóa màn

**Thay chính sách:** Người học bấm “Tiếp tục phát khi khóa màn”. Khi Activity `ON_STOP`, audio **được phép tiếp tục** và phải điều khiển được từ media controls.

**Đáp án:** Không giữ player trong Composable rồi bỏ `ON_STOP pause` một cách tùy tiện. Thiết kế `MediaSessionService` sở hữu ExoPlayer, UI điều khiển qua `MediaController`, cấu hình foreground media playback service/notification phù hợp với Android và permission. Bảo vệ metadata nhạy cảm trên lockscreen và dừng đúng policy khi logout.

### Biến thể độc lập C — chuyển tài khoản trong khi nguồn A đang load

**Thay sự kiện:** Người học chuyển A → B **trong lúc Repository đang resolve source A**, trước khi có `PlaybackSource`.

**Đáp án:** ViewModel kiểm scope trả về; không gắn source A vào UI B. Nếu player A đã tạo, release khi rời màn. Dữ liệu B chỉ truy vấn bằng scope B, không lấy file A do ID đính kèm trùng.

### Biến thể độc lập D — tệp âm thanh chưa tải xong

**Thay trạng thái file:** `att-7` chỉ có metadata Room nhưng download đang ghi file `*.partial`, `importedCompletely=false`.

**Đáp án:** UI chưa cho Play; WorkManager/Repository tải bytes bằng account A, verify/đóng file và commit metadata ready rồi mới cho PlaybackResolver trả source. Không phát file partial và không tự play sau khi tải xong.

## 23. Checklist trước khi phát hành qua Google Play

| Hạng mục | Câu hỏi kiểm tra | Dấu hiệu đạt |
| --- | --- | --- |
| Nguồn tệp | App-private, SAF URI, MediaStore hay HTTPS được phân biệt? | Có |
| Permission | Không xin RECORD_AUDIO/READ_MEDIA_AUDIO sai mục đích? | Có |
| SAF | Persist đúng grant hoặc copy file vào filesDir nếu cần bền vững? | Có |
| Metadata | Room lưu scope/note/attachment/mime và import status rõ? | Có |
| Path security | Không ghép path từ input chưa validate? | Có |
| Import | File ghi xong mới mark ready; cleanup partial khi lỗi? | Có |
| Media3 | ExoPlayer & MediaItem được thiết lập đúng? | Có |
| Auto-play | Không phát khi screen chỉ vừa được dựng lại? | Có |
| Lifecycle | `ON_STOP` pause theo foreground-only policy? | Có |
| Release | `onDispose` giải phóng player/listener? | Có |
| Audio focus | Chỉ một cơ chế quản focus, hỗ trợ noisy route? | Có |
| Error UX | Buffering, ended, inaccessible và unsupported được xử lý? | Có |
| Checkpoint | Vị trí lưu gắn scope/attachment, không chứa token? | Có |
| Account switch | Không cho B nghe/copy audio A? | Có |
| Logout | Dừng player, áp dụng policy bảo vệ file? | Có |
| Background | Nếu cần, dùng MediaSessionService/MediaController? | Có |
| Notification | Không lộ title/metadata ghi chú trên lockscreen? | Có |
| WorkManager | Chỉ tải/sync, không tự phát? | Có |
| Accessibility | Nút được TalkBack đọc rõ, font scale hợp lý? | Có |
| Tests | Fake lifecycle + real Media3/SAF + thiết bị thật? | Có |
| Resources | Không tăng decoder/file descriptors sau mở/đóng liên tục? | Có |
| Release | Kiểm quyền FGS/notifications/MediaStore theo targetSdk? | Có |

## 24. Tài liệu chính thức

- [Android Developers — Introduction to Media3](https://developer.android.com/media/media3): tổng quan Media3 và các module ExoPlayer, Session, UI.
- [Android Developers — Create a basic media player app](https://developer.android.com/media/implement/playback-app): MediaItem, Player và các thành phần session.
- [Android Developers — Player events](https://developer.android.com/media/media3/exoplayer/listening-to-player-events): `Player.Listener`, trạng thái và lỗi.
- [Android Developers — ExoPlayer.Builder API](https://developer.android.com/reference/androidx/media3/exoplayer/ExoPlayer.Builder): cấu hình audio attributes/focus và noisy handling.
- [Android Developers — Media3 Compose UI](https://developer.android.com/media/media3/ui/compose): các module UI Compose-first, tránh phụ thuộc vào View khi không cần.
- [Android Developers — Media3 Compose customization](https://developer.android.com/media/media3/ui/compose-customization): trạng thái và điều khiển player theo Compose.
- [Android Developers — MediaSessionService background playback](https://developer.android.com/media/media3/session/background-playback): service/media session/notification cho phát nền.
- [Android Developers — Audio focus](https://developer.android.com/media/optimize/audio-focus): quản lý phát âm thanh cùng app khác.
- [Android Developers — Access documents via SAF](https://developer.android.com/training/data-storage/shared/documents-files): OpenDocument, URI permission và persist grant.
- [Android Developers — MediaStore audio](https://developer.android.com/training/data-storage/shared/media): quyền đọc media của ứng dụng khác và file app sở hữu.
- [Android Developers — App-specific storage](https://developer.android.com/training/data-storage/app-specific): filesDir/cacheDir và vòng đời file.
- [Android Developers — Notification runtime permission](https://developer.android.com/develop/ui/compose/notifications/notification-permission): hành vi permission và ngoại lệ media session.
- [Android Developers — Android lifecycle](https://developer.android.com/topic/libraries/architecture/lifecycle): ranh giới foreground/background và cleanup.
- [Android Developers — Compose side effects](https://developer.android.com/develop/ui/compose/side-effects): `remember`, `LaunchedEffect`, `DisposableEffect`.
- [Android Developers — Room](https://developer.android.com/training/data-storage/room): metadata đính kèm và quan sát local.
- [Android Developers — WorkManager](https://developer.android.com/topic/libraries/architecture/workmanager): tải/sync file nền, không phải phát media tương tác.

**Tổng kết:** Để phát một tệp âm thanh đính kèm trong Android bằng Media3, trước hết phải **có nguồn hợp lệ và quyền đọc đúng tài khoản**. Với bản audio đã nhập vào `filesDir`, dùng `ExoPlayer` và `MediaItem`, gọi `prepare()` rồi chỉ `play()` theo hành động người dùng. Với **nghe thử foreground-only**, **`ON_STOP` phải pause**, `DisposableEffect.onDispose` phải **release**; checkpoint chỉ giữ **vị trí nghe**, không tự bật phát lại sau rotation/process death. SAF `content://` đòi URI grant hợp lệ hoặc bản copy app-private, không xin permission media/micro rộng vô cớ. Khi cần phát xuyên màn hình/lockscreen, chuyển ownership sang **MediaSessionService** và quản lý thông báo/quyền/vòng đời của service một cách rõ ràng. Tách playback khỏi Room/WorkManager download và bảo vệ account scope giúp ứng dụng nghe ghi chú ngoại tuyến ổn định mà không rò nội dung hoặc giữ tài nguyên sau khi màn kết thúc.







