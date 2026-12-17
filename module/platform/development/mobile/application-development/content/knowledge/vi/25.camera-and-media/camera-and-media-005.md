# Ghi âm, ghi hình và quản lý thiết bị đầu vào

## Bối cảnh và mục tiêu học tập

Trong ứng dụng **Kiểm Kê Nhanh**, nhân viên kho được phép **ghi chú bằng giọng nói** và **quay video ngắn làm bằng chứng** khi phát hiện kiện hàng hư hỏng. Một nhân viên dùng microphone tích hợp; người khác kết nối tai nghe Bluetooth có microphone; một máy tính bảng không có camera sau; một người đang ghi âm thì có cuộc gọi đến; người khác tắt quyền microphone trong Settings hoặc rút thiết bị USB giữa phiên. Vào khu vực không có mạng, tất cả bản ghi đã được người dùng chấp nhận phải được **lưu trên thiết bị**, rồi chỉ tải lên khi đủ điều kiện.

Nếu ứng dụng chỉ kiểm tra `RECORD_AUDIO` hoặc `cameraAuthorized == true` một lần rồi bấm `start()`, những tình huống trên dễ gây **file rỗng, mất bản ghi, route sang nhầm microphone, mất tiếng trong video, treo camera hoặc báo “đã lưu” trước khi file thực sự hoàn tất**.

Bài thuộc chương **Camera và đa phương tiện** của module **MOBILE_APPLICATION_DEVELOPMENT**: thiết kế, kiểm thử và phát hành ứng dụng Android/iOS bằng SDK gốc, quản lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và quyết định khi nào dùng đa nền tảng. Chủ đề cụ thể là **ghi âm, ghi hình và quản lý thiết bị đầu vào**. Nội dung trình bày cả luồng **thu âm đơn giản**, **thu PCM để xử lý tín hiệu**, **quay video kèm audio**, **thiết bị tích hợp/Bluetooth/USB**, **ràng buộc quyền riêng tư và dữ liệu offline**.

Sau bài này, bạn có thể:

1. Phân biệt **nguồn đầu vào**, **phiên capture**, **PCM frames**, **encoder**, **container**, **tệp đã finalize**, **metadata** và **bản ghi được server xác nhận**.
2. Thiết kế máy trạng thái **Idle → PermissionChecking → Preparing → Recording → Paused/Interrupted → Finalizing → SavedLocally**, phân biệt các nhóm lỗi.
3. Chọn giữa **Android `MediaRecorder`, `AudioRecord`, CameraX `VideoCapture<Recorder>`** và các API sâu hơn như Camera2/MediaCodec khi thật sự cần.
4. Sử dụng **iOS `AVAudioSession`, `AVAudioRecorder`, `AVCaptureSession`, `AVCaptureDeviceInput`, `AVCaptureMovieFileOutput`** và hiểu khi nào chuyển sang `AVAssetWriter`.
5. Kiểm tra, chọn, quan sát và ứng phó khi **microphone/camera được cắm, rút, thay route, tắt hoặc không còn khả dụng**.
6. Xử lý **quyền microphone và camera**, indicator riêng tư, lifecycle/scene, cuộc gọi, audio focus/session interruption, background và tác vụ dài.
7. Lưu media an toàn khi offline: **staging, finalize, atomic metadata, file size, thời lượng, hash khi cần, account scope, outbox và upload retry**.
8. Viết kiểm thử thiết bị thật và bài thực hành tính **bitrate, dung lượng, phiên ghi bị ngắt và khả năng khôi phục**.

## 1. Từ tín hiệu vật lý đến bản ghi có thể sử dụng

Ghi âm và ghi hình là **pipeline nhiều lớp**, không phải một `record() -> File` tức thời.

```mermaid
flowchart TD
    U["Người dùng bấm Bắt đầu"] --> P["Permission + consent/feature policy"]
    P --> CAP["Input capability: mic/camera/route"]
    CAP --> S["Capture session / audio session"]
    S --> RAW["Raw PCM / video frames"]
    RAW --> ENC["Encoder: AAC, H.264, HEVC, ..."]
    ENC --> MUX["Container: M4A, MP4, ..."]
    MUX --> TEMP["File staging / still writing"]
    TEMP --> FIN{"Finalization thành công?"}
    FIN -->|"Không"| REC["Recover/inspect partial; không báo Saved"]
    FIN -->|"Có"| META["Commit metadata + attachment reference"]
    META --> UI["UI: Đã lưu trên thiết bị"]
    UI --> OUT["Outbox upload / sync khi có điều kiện"]
    OUT --> ACK["Backend confirms exact asset/operation"]
```

Những giai đoạn quan trọng:

- **Capture:** hệ điều hành giao microphone/camera hiện được phép sử dụng cho app, phát PCM/video frames.
- **Encoding:** PCM/audio frames và video frames được nén thành AAC/H.264/HEVC hoặc định dạng đã chọn. Codec có thể phụ thuộc phần cứng/OS.
- **Muxing/container:** các track audio/video, timestamp và metadata được ghi thành tệp như MP4/M4A.
- **Finalization:** encoder/muxer đóng các phần cấu trúc tệp còn chờ, flush và báo trạng thái hoàn tất. Một file có kích thước lớn hơn 0 **chưa chắc phát lại được**.
- **Local persistence:** app ghi metadata/bản ghi đã được chấp nhận vào store bền vững, đúng account và retention policy.
- **Remote sync:** upload sang server là bước riêng. **Đã lưu trên máy ≠ đã upload thành công**.

### 1.1. Âm thanh thô, codec và container không giống nhau

| Khái niệm | Ví dụ | Điều cần hiểu |
|---|---|---|
| **Sample rate** | 16 kHz, 44,1 kHz, 48 kHz | Mẫu mỗi giây cho từng kênh, không tự quyết định độ chính xác tổng thể |
| **Bit depth** | PCM 16-bit, float PCM | Số bit biểu diễn mỗi sample, ảnh hưởng dung lượng PCM |
| **Channels** | Mono, stereo | Microphone/route/encoder có thể giới hạn kênh |
| **Codec audio** | PCM, AAC, Opus (tùy stack/container) | Thuật toán mã hóa/nén |
| **Codec video** | H.264/AVC, HEVC/H.265 | Chọn theo compatibility, phần cứng và licensing/policy |
| **Container** | WAV, M4A, MP4, MOV | Cách gói tracks và metadata, không phải bản thân codec |
| **Bitrate** | 64 kbit/s audio, 4 Mbit/s video | Tốc độ dữ liệu danh nghĩa; VBR có thể dao động |
| **Resolution/frame rate** | 1280×720, 30 fps | Yêu cầu encoder/hardware throughput và dung lượng |

Ví dụ, tên đuôi **`.mp4` không chứng minh âm thanh được ghi**; một MP4 có thể chỉ có video track nếu người dùng từ chối microphone hoặc audio encoder không được kích hoạt. Đổi phần mở rộng từ `.wav` sang `.m4a` **không chuyển codec**.

### 1.2. Đừng gộp “đã khởi động” với “đã ghi tệp”

```text
Nút bắt đầu được nhấn          != capture session thực sự running
Camera preview đang hiển thị   != video encoder đang nhận frames
MediaRecorder.start() trả về   != file đã finalize
File có bytes                 != media playable
File local đã finalize        != metadata DB đã commit
Metadata DB đã commit         != backend đã ACK upload
```

Thông điệp UI phải dựa trên **hậu điều kiện thực**. Đừng hiển thị “Đã lưu bản ghi” tại thời điểm người dùng bấm **Dừng**, nếu API vẫn đang hoàn tất container.

## 2. Khả năng thiết bị đầu vào là nhiều chiều độc lập

Một ứng dụng **có quyền** chưa chắc **có phần cứng**; có phần cứng cũng chưa chắc OS cho dùng ngay. Với microphone/camera, cần xét:

```text
Feature capability =
    OS permission ở thời điểm thao tác
    + privacy controls/mic mute/policy
    + hardware tồn tại và được OS công bố
    + route/input phù hợp mục đích
    + tài nguyên chưa bị app/hệ thống khác chiếm
    + phiên capture được khởi tạo và còn hoạt động
    + giới hạn nền/lifecycle được đáp ứng
```

### 2.1. Những nguồn có thể gặp

| Loại input | Android | iOS | Ràng buộc |
|---|---|---|---|
| Microphone tích hợp | Android audio input devices | `AVAudioSession` input route | Có thể bị mute/chặn hoặc không tồn tại trên một số thiết bị |
| Microphone tai nghe dây | Audio routing APIs | Audio session route | Rút dây có thể đổi route giữa phiên |
| Microphone Bluetooth HFP | Bluetooth/AudioManager route khi hỗ trợ | `AVAudioSession` route, HFP khi session options cho phép | A2DP **chủ yếu output**, không đồng nghĩa mic Bluetooth đã được chọn |
| USB microphone | USB audio device exposed qua Android audio stack | USB audio khi iOS/thiết bị hỗ trợ | Cắm/rút cần cập nhật route và quyền/phương thức tương ứng |
| Camera trước/sau | CameraX/Camera2 camera selectors | `AVCaptureDevice` | Có máy chỉ có camera trước, không có flash |
| USB/UVC camera | Chỉ khi OS/device/API hoặc SDK được hỗ trợ | Hỗ trợ camera ngoài tùy thiết bị/OS/API | Không mặc định camera USB xuất hiện như camera built-in |
| Camera và mic chạy cùng lúc | CameraX video/audio APIs | AVFoundation session | Băng thông, session compatibility và quyền audio/video |

**Đừng hứa nút “Chọn Bluetooth mic” sẽ hoạt động trên mọi tai nghe**. Một tai nghe có thể kết nối để phát âm thanh nhưng microphone route không có, không được OS chọn, hoặc có format/sample rate khác microphone tích hợp.

### 2.2. Chọn input phải có chiến lược fallback

Ví dụ một nhân viên chọn micro Bluetooth:

1. Liệt kê các **input audio endpoints** OS báo có.
2. Kiểm tra đây là **đầu vào**, không chọn output-only device.
3. Yêu cầu route tới thiết bị mong muốn qua API được hỗ trợ.
4. Kiểm tra **route thực tế** sau khi session bắt đầu; “preferred” không phải bảo đảm.
5. Nếu Bluetooth bị ngắt, quyết định **pause**, **chuyển sang mic tích hợp với thông báo** hoặc **stop/finalize**, tùy tính nhạy cảm.
6. Gắn thông tin **nguồn ghi được sử dụng** (nếu cần) vào metadata nghiệp vụ, không đưa hardware address nhạy cảm vào telemetry.

Với ghi lời nói làm bằng chứng, âm thanh lặng không được tự coi là bản ghi hợp lệ chỉ vì encoder đã ghi được track.

## 3. Máy trạng thái phiên ghi: đừng thiết kế bằng một boolean

Chỉ dùng `isRecording: Boolean` sẽ làm mất khác biệt giữa **đang xin quyền**, **đang tạo session**, **đang ghi**, **đã pause vì cuộc gọi**, **đang finalize**, **đã lưu**, **đã hủy** và **ghi thất bại**.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> PermissionChecking: User taps Record
    PermissionChecking --> PermissionDenied: Not granted
    PermissionDenied --> Idle: Fallback / later attempt
    PermissionChecking --> Preparing: Granted and user intent valid
    Preparing --> Unavailable: No input / session error
    Preparing --> Recording: Encoder actually starts
    Recording --> Paused: User pause / supported interruption
    Paused --> Recording: Explicit resume when allowed
    Recording --> Interrupted: Call / route loss / privacy change
    Interrupted --> Paused: Can recover
    Interrupted --> Finalizing: Must stop
    Recording --> Finalizing: User taps Stop
    Paused --> Finalizing: User taps Stop
    Preparing --> Cancelled: User cancels
    Finalizing --> SavedLocally: Media finalized + metadata committed
    Finalizing --> SaveFailed: Finalize / storage / validation error
    SaveFailed --> Recovery: Partial artifact triage
    Recovery --> Idle: Retry or retain inspectable draft
    SavedLocally --> PendingUpload: User confirms attachment / outbox
    PendingUpload --> Synced: Server confirms operation
    Cancelled --> Idle
```

**Các trạng thái là kiến trúc đề xuất**, không phải enum có sẵn của mọi API. Chẳng hạn CameraX có sự kiện `VideoRecordEvent.Start` và `Finalize`; iOS có delegate completion; các trường hợp pause/resume còn phụ thuộc recorder và phiên bản OS/API. Nếu API không hỗ trợ pause an toàn, **đừng giả một nút Pause**; cân nhắc stop thành clip riêng rồi ghép có kiểm soát.

### 3.1. Những bất biến cần giữ

| Bất biến | Ý nghĩa |
|---|---|
| Chỉ bắt đầu capture sau user intent, permission và capability phù hợp | Không ghi âm/quay lén |
| Một capture owner điều khiển một phiên | Không gọi `start`/ `stop` chồng lấn |
| `Recording` được xác nhận từ API, không chỉ từ click | UI timer không chạy trước khi thật sự bắt đầu |
| `Finalizing` chặn việc báo `SavedLocally` | File/container có thể chưa hoàn tất |
| Cancel/Interrupted khác file hỏng | UX không đổ lỗi sai |
| Input route change được quan sát | Không âm thầm đổi mic trong bằng chứng nhạy cảm |
| Khi rời màn/process death, kết quả đã commit vẫn còn | Không phụ thuộc một ViewModel hoặc SwiftUI view |
| Attachments chưa upload không bị xóa như cache | Tôn trọng dữ liệu offline người dùng tạo |
| Backend ACK thuộc đúng asset/operation | Upload thất bại không được báo đã đồng bộ |

### 3.2. Bốn điều dễ gây nhầm

- **Pause**: recorder ngừng tiến thời gian nội dung nhưng có thể giữ session/camera/mic tùy API; không có cam kết file playable ngay khi pause.
- **Mute**: có thể là volume âm thanh, microphone policy hoặc app loại audio track; không tự kết luận được từ slider phát âm lượng.
- **Stop**: yêu cầu kết thúc pipeline; completion/finalize có thể đến sau.
- **Cancel**: người dùng không muốn giữ bản ghi; cần dọn staging theo chính sách, **không xóa bản ghi khác đã commit**.

## 4. Quyền camera, microphone và quyền riêng tư trong quá trình ghi

Quyền hệ điều hành là **cửa kỹ thuật cần thiết**, nhưng không thay thế **mục đích sử dụng, thông báo minh bạch, sự đồng ý cần có hoặc phân quyền tài khoản/backend**.

### 4.1. Các quyền và khai báo chính

| Nhu cầu | Android | iOS |
|---|---|---|
| Ghi microphone | `android.permission.RECORD_AUDIO` và runtime request trên các phiên bản áp dụng | `NSMicrophoneUsageDescription` và AVAudioSession/AVAudioApplication record permission |
| Quay camera trực tiếp | `android.permission.CAMERA` và runtime request nếu cần | `NSCameraUsageDescription`, `AVCaptureDevice.requestAccess(for: .video)` |
| Video có tiếng | Cần **cả camera + microphone** khi dùng API capture trực tiếp | Cần quyền `.video` và `.audio` riêng |
| Lưu file vào app-private storage | Thường không cần xin quyền đọc/ghi toàn bộ external storage | App sandbox qua FileManager |
| Chọn media có sẵn | Photo Picker/system picker khi đủ | PhotosPicker/system picker |
| Quay/ghi nền | Chỉ theo giới hạn foreground service/background OS policy và use case | Audio background mode/session chỉ khi có lý do hợp lệ; camera background hạn chế mạnh |

**Android CameraX** nếu thực hiện quay video mà muốn có tiếng: phải xử lý `RECORD_AUDIO` trước khi bật audio, không suy camera permission bao gồm microphone. Tương tự, trên iOS `AVCaptureDevice.authorizationStatus(for: .video)` không nói tình trạng microphone (`.audio`).

### 4.2. Mẫu UX xin quyền đúng thời điểm

```text
User chọn "Ghi âm ghi chú"
    -> Giải thích: "Ghi giọng nói để đính vào phiếu."
    -> Yêu cầu microphone permission nếu chưa được cấp
    -> Nếu từ chối:
         "Chưa thể ghi âm. Bạn có thể nhập ghi chú bằng chữ."
         [Nhập ghi chú] [Mở cài đặt nếu phù hợp]

User chọn "Quay video có tiếng"
    -> Kiểm tra camera + microphone riêng
    -> Nếu mic bị từ chối:
         [Quay không tiếng] nếu nghiệp vụ cho phép
         [Nhập ghi chú bằng chữ]
         [Quản lý quyền]
```

Không dùng **“quay không tiếng”** như một sự thay thế ngầm nếu người dùng yêu cầu video có âm thanh làm bằng chứng. UI cần cho người dùng hiểu rõ **audio track sẽ không có**, và server/validation phải biết loại bằng chứng nào được chấp nhận.

### 4.3. Thu hồi quyền và privacy toggle

Nếu user tắt quyền mic trong Settings, Android áp dụng mic privacy toggle hoặc iOS/OS hạn chế input, ứng dụng cần:

1. Đọc lại permission/capability khi foreground và trước thao tác mới.
2. Bắt lỗi khi mở recorder/camera session hoặc đang capture.
3. Dừng/pause/finalize theo khả năng API; không để UI tiếp tục chạy timer như thể audio còn được thu đúng.
4. Giữ artifact đã commit theo retention policy; **thu hồi quyền thu mới không tự là yêu cầu xóa tất cả bản cũ**.
5. Giải thích fallback thay vì xin quyền vô hạn.

Mic hardware mute/privacy toggle có thể dẫn tới **audio silence** hoặc trạng thái khác tùy OS/route; `permissionGranted` không bảo đảm nhận được tín hiệu hữu ích.

### 4.4. Ghi nhận consent theo ngữ cảnh, không ghi âm bí mật

Với ghi âm người khác, chính sách doanh nghiệp và pháp luật có thể quy định thông báo/đồng ý. Ứng dụng phải minh bạch khi nào microphone/camera hoạt động, cung cấp nút dừng rõ, tuân thủ các chỉ báo hệ thống và giới hạn sử dụng trong màn mục tiêu. **Không dùng API để che indicator hoặc âm thầm ghi âm khi app đã rời ngữ cảnh cho phép.**

Nếu nội dung chứa giọng nói, hình ảnh con người, địa điểm hoặc dữ liệu khách hàng, cần xem xét mã hóa, retention, chính sách xóa, account isolation, quyền xem bản ghi và tránh log raw file paths/metadata nhạy cảm.

## 5. Android: `MediaRecorder` khi cần ghi âm thành tệp

Với ghi chú thoại ngắn không cần xử lý PCM theo mẫu, **`MediaRecorder`** có thể là phương án đơn giản. App chọn audio source, output format, audio encoder, tệp đích rồi điều khiển prepare/start/stop/release. **Thứ tự gọi và trạng thái** rất quan trọng: thao tác sai thứ tự có thể gây `IllegalStateException` hoặc tạo tệp chưa dùng được.

### 5.1. Chọn nơi lưu trước khi bắt đầu

Tệp nháp chưa hoàn tất nên nằm ở **app-private storage**, ví dụ thư mục media staging. Không nên:

- Ghi vào cache tự xóa nếu đây là **bản duy nhất** chưa upload.
- Lấy `file://` hoặc absolute path làm định danh nghiệp vụ bền vững.
- Tạo media công khai trong thư viện ảnh/âm thanh trước khi user quyết định chia sẻ.
- Dùng file đích đã tồn tại của một phiên trước.

Ví dụ bố cục logic:

```text
filesDir/
  recordings/
    staging/
      <capture-id>.part.m4a
    accepted/
      <media-id>.m4a

Local database:
    mediaID, accountScope, formLocalID,
    relativePath, durationMillis, bytes, mimeType,
    state=CAPTURING|STAGED|READY|FAILED|PENDING_UPLOAD
```

Tên phần mở rộng `.part.m4a` chỉ là **quy ước staging**: API vẫn ghi MP4 container có AAC track, không phải file playable cho tới khi finalize. Khi người dùng xác nhận, một bước **commit media** sẽ chuyển artifact vào nơi bền vững và ghi metadata có kiểm soát.

### 5.2. Ví dụ Kotlin: recorder dành cho Android API 31+

Snippet minh họa đối tượng ghi âm chạy trên **một owner được đồng bộ hóa**, gọi sau khi microphone permission đã được cấp và kiểm tra route/capability. Cần xử lý ngoại lệ và lifecycle ở tầng gọi.

```kotlin
import android.content.Context
import android.media.MediaRecorder
import java.io.File
import java.util.UUID

class VoiceMemoRecorder(private val context: Context) {
    private var recorder: MediaRecorder? = null
    private var stagingFile: File? = null

    // Hợp đồng: gọi trên cùng một thread/owner; API 31+.
    fun start(): File {
        check(recorder == null) { "Đã có một phiên ghi" }

        val dir = File(context.filesDir, "recordings/staging")
        require(dir.isDirectory || dir.mkdirs()) {
            "Không tạo được thư mục ghi âm"
        }
        val target = File(
            dir,
            UUID.randomUUID().toString() + ".part.m4a"
        )
        val next = MediaRecorder(context)

        try {
            next.setAudioSource(MediaRecorder.AudioSource.MIC)
            next.setOutputFormat(
                MediaRecorder.OutputFormat.MPEG_4
            )
            next.setAudioEncoder(
                MediaRecorder.AudioEncoder.AAC
            )
            next.setAudioEncodingBitRate(64_000)
            next.setAudioSamplingRate(48_000)
            next.setOutputFile(target.absolutePath)
            next.prepare()
            next.start()
            recorder = next
            stagingFile = target
            return target
        } catch (error: Exception) {
            next.release()
            target.delete()
            throw error
        }
    }

    fun stop(): Result<File> {
        val current = recorder
            ?: return Result.failure(
                IllegalStateException("Chưa ghi âm")
            )
        val target = stagingFile
            ?: return Result.failure(
                IllegalStateException("Thiếu staging file")
            )

        recorder = null
        stagingFile = null
        return try {
            // stop() có thể throw nếu không nhận mẫu hợp lệ.
            current.stop()
            Result.success(target)
        } catch (error: RuntimeException) {
            target.delete() // Không coi partial là bản ghi.
            Result.failure(error)
        } finally {
            current.reset()
            current.release()
        }
    }
}
```

**Điều kiện dùng snippet:**

1. Constructor `MediaRecorder(context)` là API dành cho Android phiên bản hỗ trợ (ví dụ API 31+); nếu app hỗ trợ thấp hơn, dùng nhánh API/constructor tương thích và kiểm chứng phiên bản SDK. Không chỉ copy code này xuống `minSdk=23` rồi kỳ vọng chạy.
2. Tầng Activity/Compose **phải xin `RECORD_AUDIO` trước**, không request ngay trong constructor.
3. `start()`/ `stop()` không được gọi đua nhau giữa nhiều threads; nên tạo một **serial capture controller**/state machine.
4. File trả về bởi `stop()` mới chỉ là **staged candidate**. Cần kiểm tra kích thước, duration/decoder probe khi có yêu cầu, sự đồng ý lưu và commit metadata trước khi hiện `SavedLocally`.
5. Nếu phiên ngắn, recorder có thể chưa nhận đủ dữ liệu để tạo file đúng định dạng; `stop()` ném exception là **failure**, không báo thành công.
6. Không bảo đảm 48 kHz/64 kbit/s được mọi encoder/device thực thi đúng 100%; kiểm tra format/tệp thực và policy chất lượng.
7. Trong production, bao phủ thêm lỗi `reset()/release()`, cleanup khi user hủy, recovery sau crash và không xóa file nếu một bước commit khác đã nhận quyền sở hữu.

### 5.3. Vì sao không đánh dấu đã lưu trong `onClick Stop`?

```text
User taps Stop
  -> recorder.stop()
  -> recorder.release()
  -> validate staged file
  -> move/copy vào app-private accepted storage
  -> commit DB metadata
  -> UI: "Đã lưu bản ghi trên thiết bị"
```

Nếu `stop()` thất bại, một số thiết bị/codec có thể để lại file 0 byte hoặc container chưa đóng. **Không dùng `File.exists()` làm xác nhận thành công**. Đừng lưu MediaStore row công khai ở trạng thái đã hoàn tất khi tệp còn bị ghi dở.

### 5.4. Hủy ghi khác với lưu bản ghi

Khi người dùng nhấn **Hủy**, app có thể ngừng recorder, làm sạch staging đã xác định theo capture ID và không tạo outbox operation. Nhưng một tệp khác đã lưu trong `accepted/` phải **không bị ảnh hưởng**. Nếu OS kill trong lúc capture, lần mở lại quét **staging thuộc phiên chưa finalize**, cách ly để đánh giá/loại bỏ theo chính sách; **không tự upload file .part**.

## 6. Android: `AudioRecord` khi cần PCM và xử lý thời gian thực

Nếu cần **đo mức âm**, speech activity detection, xử lý waveform hoặc codec riêng, `AudioRecord` cho phép đọc **PCM buffers** thay vì chỉ yêu cầu encoder tạo file. Nó đòi hỏi tự quản lý buffer, backpressure, sample rate, cleanup và dữ liệu đầu ra.

### 6.1. Chọn cấu hình theo mục tiêu

```text
Mic / audio input route
    -> AudioRecord
    -> PCM frames (số mẫu, kênh, timestamp)
    -> optional level meter / DSP / encoder
    -> file / stream / visualization
```

Ví dụ giả định ghi **16-bit PCM mono, 48.000 samples/s**:

$$
\text{Bytes/s} = 48{,}000 \times 1 \times \frac{16}{8} = 96{,}000
$$

Đây là **tốc độ PCM thô** trước header/container và trước nén. Để lưu ghi chú thoại dài, PCM có thể chiếm nhiều dung lượng hơn AAC. Chọn sample rate/kênh theo khả năng thiết bị và yêu cầu xử lý, không giả mọi microphone phát nguyên dạng 48 kHz không resample.

### 6.2. Kotlin: khởi tạo AudioRecord với bộ đệm hợp lệ

```kotlin
import android.media.AudioFormat
import android.media.AudioRecord
import android.media.MediaRecorder
import kotlin.math.max

fun createPcmRecorder(): AudioRecord {
    val rate = 48_000
    val minBytes = AudioRecord.getMinBufferSize(
        rate,
        AudioFormat.CHANNEL_IN_MONO,
        AudioFormat.ENCODING_PCM_16BIT
    )
    check(minBytes > 0) { "AudioRecord format unavailable" }

    val format = AudioFormat.Builder()
        .setEncoding(AudioFormat.ENCODING_PCM_16BIT)
        .setSampleRate(rate)
        .setChannelMask(AudioFormat.CHANNEL_IN_MONO)
        .build()

    val record = AudioRecord.Builder()
        .setAudioSource(MediaRecorder.AudioSource.MIC)
        .setAudioFormat(format)
        .setBufferSizeInBytes(max(minBytes * 2, 4_096))
        .build()

    check(
        record.state == AudioRecord.STATE_INITIALIZED
    ) { "Không khởi tạo được AudioRecord" }
    return record
}
```

Việc tạo `AudioRecord` vẫn cần **quyền mic hợp lệ**. Snippet giả định API có builder tương ứng và không mở loop đọc trên UI thread. `getMinBufferSize` trả kích thước tối thiểu cho cấu hình, **không phải** kích thước an toàn trong mọi tình huống. Cần tính đến input format/channels và audio frames thực, cũng như kiểm tra `AudioRecord` có bị silence bởi privacy/policy.

### 6.3. Vòng đọc PCM có giới hạn và cleanup

```kotlin
import android.media.AudioRecord
import java.io.OutputStream

fun capturePcmForOwnedSession(
    record: AudioRecord,
    output: OutputStream,
    shouldContinue: () -> Boolean
) {
    val buffer = ByteArray(8 * 1024)
    try {
        record.startRecording()
        while (shouldContinue()) {
            val count = record.read(
                buffer,
                0,
                buffer.size,
                AudioRecord.READ_BLOCKING
            )
            when {
                count > 0 -> output.write(buffer, 0, count)
                count == 0 -> Unit
                else -> error("AudioRecord read error: $count")
            }
        }
    } finally {
        if (record.recordingState ==
            AudioRecord.RECORDSTATE_RECORDING
        ) {
            record.stop()
        }
        record.release()
    }
}
```

**Đây là hàm minh họa nguyên lý**, không phải bộ ghi âm hoàn chỉnh: `OutputStream` ghi raw PCM không có WAV header/encoder; phải lưu sample format/endianness/channel metadata, hoặc dùng encoder/container nếu muốn phát như một media file. Call trên dispatcher/worker thích hợp; `READ_BLOCKING` có thể không dừng ngay khi `shouldContinue` đổi nếu nguồn không cấp dữ liệu, nên xây cancellation/stop strategy có timeout và không dùng `Thread.sleep` polling vô hạn.

Nếu encoder hoặc output chậm hơn tốc độ input, buffer có thể overflow/drop frames. Cần **bounded queue, đo số frames dropped, backpressure policy và giới hạn bộ nhớ**. Đừng gom mọi PCM buffer vào `MutableList<ByteArray>` trong RAM rồi mới ghi khi user bấm Dừng.

### 6.4. Khi nào không cần AudioRecord?

- Chỉ ghi ghi chú thoại mấy chục giây, không xử lý PCM → cân nhắc `MediaRecorder`.
- Ghi video có tiếng trên Android → thường dùng CameraX `VideoCapture`/Recorder để đồng bộ thời gian audio-video, thay vì tự ghép hai file thu độc lập.
- Cần FFT/streaming/low-latency DSP → `AudioRecord` có giá trị, nhưng cần đội xử lý thời gian thực và test thiết bị.

Đừng dùng PCM chỉ vì “chất lượng tốt hơn” mà không tính **dung lượng offline**, codec hỗ trợ và nhu cầu server.

## 7. Android: liệt kê và chọn microphone đầu vào

**Audio routing** khác chọn volume phát ra loa. Tai nghe Bluetooth có thể đang phát tiếng ở A2DP nhưng **không cung cấp microphone capture route** phù hợp cho ứng dụng. API cho phép chỉ định **preferred input** nhưng OS/thiết bị có thể không thực hiện đúng yêu cầu.

### 7.1. Liệt kê input endpoints từ AudioManager

```kotlin
import android.content.Context
import android.media.AudioDeviceInfo
import android.media.AudioManager

data class InputAudioDevice(
    val id: Int,
    val type: Int,
    val productName: String
)

fun listMicrophoneEndpoints(context: Context): List<InputAudioDevice> {
    val manager = context.getSystemService(
        Context.AUDIO_SERVICE
    ) as AudioManager

    return manager.getDevices(AudioManager.GET_DEVICES_INPUTS)
        .filter { it.isSource }
        .map { info ->
            InputAudioDevice(
                id = info.id,
                type = info.type,
                productName = info.productName.toString()
            )
        }
}
```

`AudioDeviceInfo.type` có các giá trị như built-in mic, wired headset, Bluetooth SCO/HFP, USB device tùy API và thiết bị. **Đừng lấy productName làm định danh vĩnh viễn**: thiết bị được gỡ/cắm lại có thể nhận ID mới; tên có thể lặp hoặc mang thông tin riêng tư. Khi user chọn một thiết bị, giữ descriptor **của snapshot còn hợp lệ** và refresh khi routing thay đổi.

### 7.2. Yêu cầu một preferred device

```kotlin
import android.media.AudioDeviceInfo
import android.media.AudioRecord

fun trySelectInput(
    record: AudioRecord,
    desired: AudioDeviceInfo
): Boolean {
    if (!desired.isSource) return false
    val accepted = record.setPreferredDevice(desired)
    // accepted cho biết API chấp nhận preference,
    // KHÔNG bảo đảm route thực dùng đúng thiết bị.
    return accepted
}

fun actualInputRoute(record: AudioRecord): AudioDeviceInfo? {
    return record.routedDevice
}
```

Gọi `setPreferredDevice` theo phiên bản API hỗ trợ và kiểm tra **`routedDevice` khi recording đã bắt đầu**. Nếu OS route tới mic khác, UI không nên hiển thị “Đang ghi bằng Bluetooth mic” chỉ dựa trên nút người dùng vừa bấm.

**Ví dụ:**

```text
Preferred input: Bluetooth headset mic
setPreferredDevice returns true
Actual routedDevice: Built-in microphone

UI phù hợp:
    "Chưa sử dụng được mic tai nghe; hiện đang dùng mic thiết bị."
    [Tiếp tục bằng mic máy] [Dừng ghi]
```

Với bằng chứng nhạy cảm, policy có thể yêu cầu **stop/finalize rồi bắt đầu đoạn mới** thay vì âm thầm chuyển mic. Chuyển route có thể thay đổi mức âm, chất lượng và số kênh.

### 7.3. Quan sát cắm/rút và route changes

Android có `AudioManager.registerAudioDeviceCallback` để quan sát thiết bị input/output thêm/bớt; `AudioRouting.OnRoutingChangedListener` có thể dùng khi đối tượng capture hỗ trợ. Đây là **tín hiệu cần refresh**, không nên kết luận route mới chỉ từ callback device added.

```kotlin
import android.media.AudioDeviceCallback
import android.media.AudioDeviceInfo
import android.media.AudioManager
import android.os.Handler

class AudioInputsObserver(
    private val manager: AudioManager,
    private val handler: Handler,
    private val onChanged: () -> Unit
) {
    private val callback = object : AudioDeviceCallback() {
        override fun onAudioDevicesAdded(
            addedDevices: Array<AudioDeviceInfo>
        ) = onChanged()

        override fun onAudioDevicesRemoved(
            removedDevices: Array<AudioDeviceInfo>
        ) = onChanged()
    }

    fun start() {
        manager.registerAudioDeviceCallback(callback, handler)
    }

    fun stop() {
        manager.unregisterAudioDeviceCallback(callback)
    }
}
```

`handler` nên thuộc thread/owner có lifecycle rõ; callback có thể nhận update khi UI không còn active nếu chưa unregister. Khi có event:

1. Đọc lại danh sách inputs và route thực.
2. Kiểm tra current recording/session còn hợp lệ.
3. Nếu input mong muốn biến mất, chọn policy **pause/failover/stop**.
4. Không tự bật Bluetooth hoặc xin quyền ngoài nhu cầu.
5. Ghi event phục vụ debug **không chứa hardware identifiers nhạy cảm không cần thiết**.

### 7.4. Bluetooth: source, route và chất lượng

Bluetooth **không phải một input duy nhất**. Headset profile hỗ trợ microphone có ràng buộc về sample rate, codec và audio routing. Thiết bị chỉ hỗ trợ A2DP để phát nhạc **không chứng minh có input micro cho AudioRecord**.

Một số Android versions có cơ chế điều phối communication device như `AudioManager.setCommunicationDevice` cho trường hợp hội thoại. Đừng dùng API chọn **đường thoại** làm giải pháp chung cho mọi chế độ ghi âm media nếu chưa thử; route media capture và communication policy có thể khác. Cần kiểm tra quyền Bluetooth gần/điều kiện OS liên quan khi ứng dụng **tự khám phá hoặc kết nối thiết bị**, chứ không tự xin mọi quyền Bluetooth chỉ để dùng input OS đã cung cấp.

## 8. Android: quay video với CameraX `VideoCapture`

Với video bằng chứng, CameraX giúp đơn giản hóa preview, lifecycle và quay video qua **`Recorder`/`VideoCapture`**. Mẫu API cụ thể có thể thay đổi theo phiên bản AndroidX CameraX: khi triển khai, kiểm tra chữ ký và dependencies của **phiên bản đã khóa trong project**, không trộn `CameraX` với `Camera2` callbacks tùy tiện.

### 8.1. Camera và microphone phải được cấp riêng

```text
User taps "Quay video"
    -> camera permission?
    -> rear/front camera tồn tại?
    -> mic permission?
        -> allowed: quay có audio nếu use case yêu cầu
        -> denied: hỏi user có chấp nhận video không tiếng không
    -> bind Preview + VideoCapture vào LifecycleOwner
    -> start Recording
    -> VideoRecordEvent.Start
    -> capture
    -> user stop
    -> VideoRecordEvent.Finalize
    -> validate file, commit metadata
```

Nếu camera không có, cho người dùng chọn **ảnh/video sẵn có** qua system picker nếu workflow cho phép; đừng tự xin `READ_MEDIA_VIDEO` chỉ để người dùng chọn một video đã có.

### 8.2. Khởi tạo Recorder/VideoCapture và chọn chất lượng

```kotlin
import androidx.camera.video.Quality
import androidx.camera.video.QualitySelector
import androidx.camera.video.Recorder
import androidx.camera.video.VideoCapture

fun makeVideoCapture(): VideoCapture<Recorder> {
    val recorder = Recorder.Builder()
        .setQualitySelector(
            QualitySelector.from(Quality.HD)
        )
        .build()
    return VideoCapture.withOutput(recorder)
}
```

**Giới hạn:** `Quality.HD` không chắc được mọi camera hỗ trợ, đặc biệt máy yếu hoặc camera trước. Trong production, kiểm tra **supported qualities** từ `CameraInfo`/CameraX API và cung cấp fallback (ví dụ SD) phù hợp thay vì cố buộc HD trên mọi thiết bị. Quay 4K hay 60 fps làm tăng bitrate, nhiệt, dung lượng, battery và khả năng tụt khung hình; không tăng theo quảng cáo phần cứng.

### 8.3. Bind preview + video theo vòng đời

Mã khung cho Activity/Fragment đang có `LifecycleOwner` và `PreviewView`:

```kotlin
import android.content.Context
import androidx.camera.core.CameraSelector
import androidx.camera.core.Preview
import androidx.camera.lifecycle.ProcessCameraProvider
import androidx.camera.video.Recorder
import androidx.camera.video.VideoCapture
import androidx.camera.view.PreviewView
import androidx.core.content.ContextCompat
import androidx.lifecycle.LifecycleOwner

fun bindVideoPreview(
    context: Context,
    owner: LifecycleOwner,
    previewView: PreviewView,
    videoCapture: VideoCapture<Recorder>,
    onBound: () -> Unit,
    onError: (Throwable) -> Unit
) {
    val future = ProcessCameraProvider.getInstance(context)
    future.addListener({
        try {
            val provider = future.get()
            val preview = Preview.Builder().build().also {
                it.surfaceProvider = previewView.surfaceProvider
            }
            provider.unbindAll()
            provider.bindToLifecycle(
                owner,
                CameraSelector.DEFAULT_BACK_CAMERA,
                preview,
                videoCapture
            )
            onBound()
        } catch (error: Exception) {
            onError(error)
        }
    }, ContextCompat.getMainExecutor(context))
}
```

**Không dùng `unbindAll()` vô điều kiện** nếu cùng `ProcessCameraProvider` còn quản lý use cases cho một màn/owner khác. Đoạn code rút gọn giả định màn quay **sở hữu toàn bộ binding của provider trong luồng này**. Khi đổi camera trước/sau, cần rebind có kiểm soát, kiểm tra lens facing thực sự có; không giả mọi tablet có back camera.

### 8.4. Bắt đầu và finalize recording

```kotlin
import android.content.Context
import androidx.camera.video.FileOutputOptions
import androidx.camera.video.Recorder
import androidx.camera.video.Recording
import androidx.camera.video.VideoCapture
import androidx.camera.video.VideoRecordEvent
import androidx.core.content.ContextCompat
import java.io.File
import java.util.UUID

class EvidenceVideoCapture(
    private val context: Context,
    private val capture: VideoCapture<Recorder>,
    private val onFinalized: (File?, String?) -> Unit
) {
    private var active: Recording? = null
    private var pendingFile: File? = null

    fun start(withAudioPermission: Boolean) {
        check(active == null) { "Đang có phiên quay" }
        val dir = File(context.filesDir, "videos/staging")
        check(dir.isDirectory || dir.mkdirs())
        val file = File(
            dir,
            UUID.randomUUID().toString() + ".pending.mp4"
        )
        val options = FileOutputOptions.Builder(file).build()
        var pending = capture.output.prepareRecording(
            context,
            options
        )
        if (withAudioPermission) {
            // Chỉ dùng khi đã check RECORD_AUDIO ngay trước đây.
            pending = pending.withAudioEnabled()
        }
        pendingFile = file
        active = pending.start(
            ContextCompat.getMainExecutor(context)
        ) { event ->
            when (event) {
                is VideoRecordEvent.Start -> {
                    // UI: Recording, không báo đã lưu.
                }
                is VideoRecordEvent.Finalize -> {
                    active = null
                    val candidate = pendingFile
                    pendingFile = null
                    if (!event.hasError() &&
                        candidate != null &&
                        candidate.exists() &&
                        candidate.length() > 0L
                    ) {
                        onFinalized(candidate, null)
                    } else {
                        // Đưa vào bước cleanup/recovery; đừng commit.
                        onFinalized(null, "Video chưa hoàn tất")
                    }
                }
            }
        }
    }

    fun stop() {
        // Finalize đến bất đồng bộ sau stop.
        active?.stop()
    }
}
```

**Đây là ví dụ lõi, chưa phải controller production**:

- `withAudioPermission` phải do permission service xác minh thật; không truyền `true` từ một nút toggle nếu mic permission bị từ chối hoặc bị thu hồi. API có thể ném `SecurityException`/lỗi runtime khi audio không được phép.
- `VideoRecordEvent.Start` và `Finalize` là những mốc state quan trọng. **Không hiện Saved ở `stop()`**; đợi Finalize và bước kiểm tra/commit metadata.
- File tồn tại/lớn hơn 0 mới là **kiểm tra sơ bộ**. Media validation thực có thể cần `MediaMetadataRetriever`/probe track/duration và chính sách media safety trước khi ghi Ready.
- Bộ ví dụ dùng một input session; cần quản lý **stop/cancel/close**, quyền sở hữu màn, race `start`/ `Finalize`, permission change và camera binding ở lớp cao hơn. Khi lỗi, staging file cần được phân loại/dọn theo policy.
- Với evidence cần microphone, **video không audio phải bị chặn hoặc ghi rõ là video không tiếng**, không âm thầm coi đạt chuẩn bằng chứng.
- CameraX có APIs `Recording.pause/resume` trong các bản hỗ trợ; trước khi cung cấp Pause UI, phải kiểm tra behavior và dữ liệu timestamps trên phiên bản thư viện thực tế.

### 8.5. CameraX so với Camera2 và MediaCodec

| Lựa chọn | Nên dùng khi | Trách nhiệm thêm |
|---|---|---|
| **CameraX Preview + VideoCapture** | Quay video phổ thông, lifecycle dễ quản lý | Supported quality, audio permission, event handling, finalize |
| **Camera2** | Cần camera controls/streams đặc biệt | Quản lý capture session, surfaces, concurrency và thiết bị |
| **MediaRecorder + Camera2** | Pipeline custom/legacy cần container recorder | Thứ tự start/stop và phối hợp surfaces |
| **MediaCodec/MediaMuxer/AV pipeline custom** | Cần raw frame processing, custom codec/timestamps | Đồng bộ A/V, queue/backpressure, mux/finalization, lỗi phức tạp |

Chỉ chọn Camera2/MediaCodec vì “nhiều quyền kiểm soát hơn” nếu thực sự có yêu cầu như nhiều camera, phân tích frames hoặc codec riêng; **độ phức tạp đồng bộ audio/video rất dễ vượt nhu cầu ghi bằng chứng thông thường**.

## 9. iOS: `AVAudioSession` quyết định cách ứng dụng sử dụng âm thanh

Trên iOS, **`AVAudioSession`** không phải một microphone recorder. Nó là **bộ điều phối chính sách âm thanh của app**: category, mode, options, input/output route, sample rate/buffer duration ưu tiên và tương tác với các phiên âm thanh khác. Đối tượng thực sự thu âm có thể là **`AVAudioRecorder`**, **`AVAudioEngine`** hoặc audio input của **`AVCaptureSession`**.

### 9.1. Permission và audio session là hai câu hỏi khác nhau

| Thành phần | Câu hỏi | Ví dụ |
|---|---|---|
| **Record permission** | User có cho phép app thu microphone? | `AVAudioSession` permission / `AVAudioApplication` API theo iOS target |
| **Audio session category/mode** | App đang dùng âm thanh cho việc gì? | `.record`, `.playAndRecord`, voice/video behavior |
| **Input route** | Microphone nào đang nhận tín hiệu? | built-in, wired, Bluetooth HFP, USB |
| **Interruption** | Hệ thống có giành quyền âm thanh tạm thời? | Cuộc gọi/voice assistant/OS interruption |
| **Recorder state** | Một file đang được ghi và finalize? | `AVAudioRecorder.record()`, `stop()` |

Chỉ check `AVCaptureDevice.authorizationStatus(for: .audio) == .authorized` không chứng minh route đã chọn đúng hoặc audio session không bị interruption. Ngược lại, `AVAudioSession` đã `setActive(true)` không có nghĩa người dùng đã đồng ý ghi âm.

### 9.2. iOS: usage description và xin quyền

Với microphone, cấu hình Info.plist:

```xml
<key>NSMicrophoneUsageDescription</key>
<string>Ghi lời mô tả của nhân viên để đính vào phiếu kiểm kê.</string>

<key>NSCameraUsageDescription</key>
<string>Quay video kiện hàng để đính bằng chứng vào phiếu kiểm kê.</string>
```

Chỉ cần xin quyền khi người dùng chọn tính năng có microphone/camera; không xin cả hai ở onboarding nếu user chỉ xem danh sách. Với iOS versions hỗ trợ API hiện hành như `AVAudioApplication`, hãy đối chiếu phiên bản/deprecation trong SDK. Ví dụ tương thích các dự án còn dùng `AVAudioSession`:

```swift
import AVFoundation

func requestMicrophoneAfterUserAction(
    completion: @escaping (Bool) -> Void
) {
    AVAudioSession.sharedInstance()
        .requestRecordPermission { granted in
            DispatchQueue.main.async {
                completion(granted)
            }
        }
}
```

`requestRecordPermission` qua `AVAudioSession` là API quen thuộc trên iOS cũ và đã được Apple chuyển dần sang cơ chế `AVAudioApplication` ở các SDK mới; **chọn API theo deployment target/SDK thực tế**. Nếu status đã denied, đừng kỳ vọng gọi request liên tục sẽ mở lại một dialog lần đầu. Hãy hiển thị fallback và đường **Mở Cài đặt** do người dùng chủ động chọn.

### 9.3. Chọn category và kích hoạt session

```swift
import AVFoundation

func activateVoiceCaptureSession() throws {
    let session = AVAudioSession.sharedInstance()
    try session.setCategory(
        .playAndRecord,
        mode: .default,
        options: [.defaultToSpeaker, .allowBluetooth]
    )
    try session.setPreferredSampleRate(48_000)
    try session.setActive(true)
}
```

**Giới hạn quan trọng:**

- `.playAndRecord` phù hợp khi ứng dụng muốn thu và có thể phát lại; nếu chỉ thu cần cân nhắc `.record` và routing requirements. Không chọn category dựa trên tên một cách máy móc.
- `.allowBluetooth` là cách cấu hình cho Bluetooth hands-free input trên các phiên bản API phù hợp; các SDK mới có thể dùng cách diễn đạt/tên option cụ thể hơn. Cần kiểm tra deprecations và thiết bị thật.
- Preferred sample rate 48 kHz là **yêu cầu ưu tiên, không phải bảo đảm phần cứng sẽ chạy đúng rate**. Sau `setActive`, đọc `session.sampleRate` và format thực của recorder.
- `defaultToSpeaker` liên quan **đường phát âm thanh**, không tự chọn microphone.
- Nếu chỉ thu âm bằng chứng, không tự phát nội dung thu về loa khi đang ghi nếu có thể gây feedback/vi phạm riêng tư.
- Không gọi `setActive(false)` tùy tiện khi một phần khác của app còn dùng audio; cần một **session coordinator/owner** quản lý nhiều chức năng.

### 9.4. Phân biệt audio output, input và “route”

```text
AVAudioSession:
    availableInputs -> đầu vào hiện có/được OS công bố
    setPreferredInput -> đề nghị input
    currentRoute.inputs -> route input thực tế
    currentRoute.outputs -> route output thực tế
```

Trong một số cấu hình audio session, **`availableInputs` có thể nil** nếu category không hỗ trợ capture. Một tai nghe Bluetooth đang là **output** không có nghĩa nó là **input** được phép dùng. Hãy luôn kiểm tra mic route sau khi session đã active.

## 10. iOS: ghi chú thoại với `AVAudioRecorder`

**`AVAudioRecorder`** phù hợp khi cần tạo tệp âm thanh từ microphone và không cần can thiệp từng PCM frame. Nó có thể sử dụng settings audio codec/channel/sample rate, `prepareToRecord`, `record`, `pause`, `stop` và delegate.

### 10.1. Chọn tệp đích và codec

Với ghi chú thoại cho phiếu, ví dụ chọn AAC trong MP4/M4A:

```swift
import Foundation
import AVFoundation

func makeVoiceRecorder(at url: URL) throws -> AVAudioRecorder {
    let settings: [String: Any] = [
        AVFormatIDKey: Int(kAudioFormatMPEG4AAC),
        AVSampleRateKey: 48_000,
        AVNumberOfChannelsKey: 1,
        AVEncoderBitRateKey: 64_000
    ]
    return try AVAudioRecorder(
        url: url,
        settings: settings
    )
}
```

`url` nên nằm trong app-private staging directory đã được tạo trước. API có thể báo lỗi khởi tạo nếu codec/format không được hỗ trợ hoặc đường dẫn không thể ghi. Đừng cho phép user nhập `relativePath` tùy ý rồi nối ra ngoài sandbox. Nếu app cần WAV/PCM thay vì AAC, phải chọn format và file extension phù hợp thực chất.

### 10.2. Controller ngắn có delegate finalization

```swift
import Foundation
import AVFoundation

enum VoiceCaptureStatus {
    case idle
    case recording
    case finalizing
    case staged(URL)
    case failed
}

final class VoiceMemoController: NSObject, AVAudioRecorderDelegate {
    private(set) var status: VoiceCaptureStatus = .idle
    private var recorder: AVAudioRecorder?

    func start(into stagingURL: URL) throws {
        guard recorder == nil else {
            throw NSError(
                domain: "VoiceMemo",
                code: 1,
                userInfo: nil
            )
        }
        // Caller đã kiểm tra microphone permission và user intent.
        try activateVoiceCaptureSession()
        let next = try makeVoiceRecorder(at: stagingURL)
        next.delegate = self
        guard next.prepareToRecord(), next.record() else {
            throw NSError(
                domain: "VoiceMemo",
                code: 2,
                userInfo: nil
            )
        }
        recorder = next
        status = .recording
    }

    func stop() {
        guard let recorder else { return }
        status = .finalizing
        recorder.stop()
        // Delegate sẽ quyết định staged/failed.
    }

    func audioRecorderDidFinishRecording(
        _ recorder: AVAudioRecorder,
        successfully flag: Bool
    ) {
        guard self.recorder === recorder else { return }
        self.recorder = nil
        if flag {
            status = .staged(recorder.url)
        } else {
            status = .failed
        }
    }

    func audioRecorderEncodeErrorDidOccur(
        _ recorder: AVAudioRecorder,
        error: Error?
    ) {
        guard self.recorder === recorder else { return }
        self.recorder = nil
        status = .failed
    }
}
```

**Điều phải bổ sung trong ứng dụng thật:**

1. Quản lý một **serial/main actor owner** để delegate, UI và các lệnh start/stop không đua nhau.
2. Khi `prepareToRecord()`/`record()` thất bại, dọn `stagingURL`, release object và quản lý audio session; ví dụ chỉ thể hiện lối state chính.
3. `AVAudioRecorderDelegate` báo kết thúc/encoding error nhưng một `flag=true` **chưa chứng minh** DB metadata đã commit hoặc tệp đáp ứng yêu cầu nghiệp vụ. Chạy file validation/asset inspection ở bước tiếp.
4. Nếu user nhấn **Hủy**, cần phân biệt với Dừng để giữ; tệp staging không được tự đính vào phiếu khi user không đồng ý.
5. Nếu microphone bị thay route hoặc session interruption, cần áp dụng chính sách dừng/pause và cập nhật status, không chỉ đợi delegate tự hết phiên.
6. Với Swift strict concurrency, delegate callbacks phải được chuyển về **main actor** trước khi sửa UI-observable properties, tùy Xcode/SDK; snippet trình bày logic AVFoundation, không áp đặt concurrency implementation cho mọi phiên bản.

### 10.3. Lưu trong `Application Support` với file name kiểm soát

```swift
import Foundation

func makeAudioStagingURL(
    id: UUID = UUID()
) throws -> URL {
    let base = FileManager.default.urls(
        for: .applicationSupportDirectory,
        in: .userDomainMask
    ).first!
    let folder = base.appendingPathComponent(
        "RecordingStaging",
        isDirectory: true
    )
    try FileManager.default.createDirectory(
        at: folder,
        withIntermediateDirectories: true
    )
    return folder.appendingPathComponent(
        id.uuidString + ".part.m4a"
    )
}
```

Với bản ghi bền vững, `Application Support` là lựa chọn phù hợp hơn thư mục `Caches` có thể bị OS dọn. Dữ liệu nhạy cảm cần xem xét **data protection class**, mã hóa khi lưu, backup exclusions theo chính sách và khả năng file truy cập được khi thiết bị khóa; một filename UUID không thay thế mã hóa. App vẫn cần **transaction lưu metadata**, account scope và outbox nếu upload.

### 10.4. Khi nào chuyển sang AVAudioEngine?

Nếu phải đo năng lượng âm thanh, xử lý PCM, chạy machine learning on-device, hoặc xử lý nhiều node audio, `AVAudioEngine` với input node/tap thường phù hợp hơn `AVAudioRecorder`. Tuy nhiên:

- Tap/audio render callbacks có ràng buộc **real-time**; không thực hiện network, DB write đồng bộ hoặc cấp phát bộ nhớ lớn trong callback.
- Input format/sample rate có thể thay khi route đổi; cần rebuild engine/tap một cách an toàn.
- Nếu encode ra AAC/Opus hoặc ghép video, phải xử lý encoder, timestamps và buffering.
- Đừng dùng AVAudioEngine cho ghi chú 30 giây nếu không có yêu cầu cần PCM.

## 11. iOS: chọn microphone và xử lý thay đổi audio route

**Route hiện tại có thể khác route yêu cầu.** Một tai nghe Bluetooth vừa rời vùng kết nối, microphone USB bị rút hoặc hệ điều hành đổi route khi có cuộc gọi.

### 11.1. Liệt kê input và yêu cầu preferred input

```swift
import AVFoundation

struct MicInputOption {
    let uid: String
    let name: String
    let portType: AVAudioSession.Port
}

func availableMicInputs() -> [MicInputOption] {
    let session = AVAudioSession.sharedInstance()
    return (session.availableInputs ?? []).map { port in
        MicInputOption(
            uid: port.uid,
            name: port.portName,
            portType: port.portType
        )
    }
}

func preferMic(withUID uid: String) throws -> Bool {
    let session = AVAudioSession.sharedInstance()
    guard let input = session.availableInputs?.first(
        where: { $0.uid == uid }
    ) else {
        return false
    }
    try session.setPreferredInput(input)
    return true
}

func actualMicRouteNames() -> [String] {
    AVAudioSession.sharedInstance()
        .currentRoute.inputs.map(\.portName)
}
```

`availableInputs` phụ thuộc category/mode và route khả dụng. Kết quả `preferMic=true` chỉ xác nhận **setPreferredInput** đã được gọi thành công, không phải actual route chắc chắn trùng. **Sau kích hoạt/khởi động recorder**, đọc `currentRoute.inputs` và cập nhật UI. Một số input routes hoặc channel configurations có giới hạn riêng; microphone built-in có thể hỗ trợ data sources khác nhau, cũng cần capability checks.

**Lưu ý riêng tư:** `uid` của audio port không nên đưa vào logs/analytics tùy tiện. Dùng ID chỉ để phân biệt input trong phiên; không biến nó thành định danh người dùng lâu dài.

### 11.2. Quan sát route changes

```swift
import Foundation
import AVFoundation

final class AudioRouteObserver {
    private var token: NSObjectProtocol?

    func start(onChange: @escaping () -> Void) {
        stop()
        token = NotificationCenter.default.addObserver(
            forName: AVAudioSession.routeChangeNotification,
            object: AVAudioSession.sharedInstance(),
            queue: .main
        ) { _ in
            onChange()
        }
    }

    func stop() {
        if let token {
            NotificationCenter.default.removeObserver(token)
        }
        token = nil
    }

    deinit { stop() }
}
```

Khi có `routeChangeNotification`, kiểm tra **lý do nếu cần** từ notification userInfo, đọc lại actual route và cập nhật session state. Không tự kết luận **“microphone bị tháo”** từ mọi notification: hệ thống có thể đổi category/output/port configuration. Nếu route mới không đáp ứng policy:

- **Pause/stop** bản ghi và giải thích “Thiết bị thu âm đã thay đổi”.
- Cho người dùng **tiếp tục bằng microphone máy** nếu có lựa chọn hợp lệ.
- Với bằng chứng chính thức, có thể cần **segment mới** và metadata nguồn thay đổi thay vì ghép âm âm thầm.

### 11.3. Bluetooth: A2DP không tự là mic input

Trên iOS, Bluetooth audio profile/route khác nhau giữa phát nhạc chất lượng cao và đàm thoại có microphone. Session options và hardware/OS quyết định đường microphone khả dụng; **không ép một output A2DP thành input chỉ vì user chọn tai nghe**.

Khi kết nối Bluetooth HFP:

1. Check route có đầu vào tương ứng trong `availableInputs`.
2. Chọn preferred input khi API/session hỗ trợ.
3. Query `currentRoute.inputs` sau active.
4. Nếu không còn mic Bluetooth, báo rõ mic đang dùng; không để UI nhãn Bluetooth giả.
5. Kiểm thử độ trễ, mono/stereo và sample rate thực; HFP thường khác mic tích hợp về chất lượng.

### 11.4. USB audio và camera ngoài

Trên những thiết bị iOS/iPadOS có hỗ trợ USB audio, một microphone ngoài có thể được OS công bố như input route; **không mặc định mọi USB device sẽ trở thành input**. Với camera ngoài, AVFoundation device discovery/OS/device/port hỗ trợ cũng phụ thuộc môi trường. Khi thiết bị rút ra giữa phiên:

- Nhận route/connection change nếu API cung cấp.
- Dừng/pause/finalize/replace input theo policy thay vì truy cập đối tượng thiết bị đã biến mất.
- Không tự bắt đầu ghi bằng một microphone khác mà không thông tin cho user nếu nghiệp vụ đòi tính toàn vẹn bằng chứng.

## 12. iOS: quay video có âm thanh qua AVFoundation

**`AVCaptureSession`** điều phối các nguồn video/audio với các outputs. App phải cấu hình input/output có thể hỗ trợ, xác minh quyền từng nguồn và quản lý session **ngoài main thread** khi bắt đầu các thao tác blocking. Với nhu cầu video bằng chứng phổ thông, `AVCaptureMovieFileOutput` cung cấp đường ghi tệp tương đối trực tiếp; `AVAssetWriter` phù hợp khi cần xây pipeline tùy biến.

### 12.1. Thành phần capture session

```text
AVCaptureDevice(.video) ----> AVCaptureDeviceInput(video) --+
                                                          |
AVCaptureDevice(.audio) ----> AVCaptureDeviceInput(audio) --+--> AVCaptureSession
                                                                 |
                                                     AVCaptureVideoPreviewLayer
                                                                 |
                                                     AVCaptureMovieFileOutput
                                                                 |
                                                    .mov/.mp4 asset staging
```

Đây là **sơ đồ khái niệm**: preview layer là consumer của session; movie file output là output riêng. Không ghép hai file thu độc lập nếu ứng dụng cần timestamps và đồng bộ tiếng/hình đáng tin cậy.

### 12.2. Yêu cầu camera và audio độc lập

```swift
import AVFoundation

func canUseCameraNow() -> Bool {
    AVCaptureDevice.authorizationStatus(
        for: .video
    ) == .authorized
}

func canUseMicrophoneNow() -> Bool {
    AVCaptureDevice.authorizationStatus(
        for: .audio
    ) == .authorized
}
```

Khi `.notDetermined`, gọi `AVCaptureDevice.requestAccess(for: .video)` hoặc `for: .audio` **sau hành động của người dùng** và giải thích mục đích. Khi denied/restricted, hiển thị phương án thay thế/Settings thích hợp; không gọi request lặp lại từ SwiftUI `body`.

**Quyền được cấp có thể bị thu hồi** khi app background hoặc Settings thay đổi, và không bảo đảm `AVCaptureSession` chạy được. Bắt runtime errors và session interruption riêng.

### 12.3. Thiết lập camera/audio input theo availability

```swift
import AVFoundation

enum CameraSetupFailure: Error {
    case noCamera
    case cannotAddVideoInput
    case cannotAddAudioInput
    case cannotAddMovieOutput
}

func configureEvidenceMovie(
    session: AVCaptureSession,
    output: AVCaptureMovieFileOutput,
    includeAudio: Bool
) throws {
    // Gọi trên serial session queue và sau quyền tương ứng.
    guard let camera = AVCaptureDevice.default(
        .builtInWideAngleCamera,
        for: .video,
        position: .back
    ) ?? AVCaptureDevice.default(
        .builtInWideAngleCamera,
        for: .video,
        position: .front
    ) else {
        throw CameraSetupFailure.noCamera
    }

    session.beginConfiguration()
    defer { session.commitConfiguration() }

    let videoInput = try AVCaptureDeviceInput(device: camera)
    guard session.canAddInput(videoInput) else {
        throw CameraSetupFailure.cannotAddVideoInput
    }
    session.addInput(videoInput)

    if includeAudio {
        guard let mic = AVCaptureDevice.default(for: .audio)
        else { throw CameraSetupFailure.cannotAddAudioInput }
        let audioInput = try AVCaptureDeviceInput(device: mic)
        guard session.canAddInput(audioInput) else {
            throw CameraSetupFailure.cannotAddAudioInput
        }
        session.addInput(audioInput)
    }

    guard session.canAddOutput(output) else {
        throw CameraSetupFailure.cannotAddMovieOutput
    }
    session.addOutput(output)
}
```

**Giới hạn ví dụ:**

- Hàm giả định `session` đang **mới/chưa có inputs/outputs**. Với session đã được cấu hình, cần kiểm tra và gỡ/thay input đúng thứ tự; không `addInput` lặp.
- Caller xác minh **camera permission** và, nếu `includeAudio=true`, **microphone permission**; không lấy một boolean “allowed” chung.
- Nếu máy không có camera sau, ví dụ thử camera trước. Với một số thiết bị hoặc camera ngoài, cần `AVCaptureDevice.DiscoverySession` và selector/capabilities phù hợp.
- Gọi `startRunning()` trên **serial queue**, không chặn main. Tránh vừa reconfigure vừa recording.
- Khi `includeAudio=false`, UI cần hiển thị rõ **“Quay không tiếng”**; không tự biến thành bằng chứng có tiếng.
- Nếu setup lỗi giữa chừng, cấu hình có thể đã thêm một số inputs; ứng dụng thực cần cleanup/rollback có kiểm soát trước lần thử khác.

### 12.4. Bắt đầu, dừng và nhận finalize từ delegate

Ví dụ owner giữ `AVCaptureMovieFileOutput`, dùng serial queue để điều phối các thay đổi session và làm việc trên main actor/queue khi cập nhật UI.

```swift
import Foundation
import AVFoundation

final class EvidenceMovieRecorder:
    NSObject, AVCaptureFileOutputRecordingDelegate {

    let session = AVCaptureSession()
    let movieOutput = AVCaptureMovieFileOutput()
    private let sessionQueue = DispatchQueue(
        label: "inventory.movie.capture"
    )
    private var outputURL: URL?

    // Caller đã kiểm tra permission, capability và target URL.
    func prepareAndStart(
        into url: URL,
        includeAudio: Bool,
        onError: @escaping (Error) -> Void
    ) {
        sessionQueue.async { [weak self] in
            guard let self else { return }
            do {
                try configureEvidenceMovie(
                    session: self.session,
                    output: self.movieOutput,
                    includeAudio: includeAudio
                )
                self.session.startRunning()
                self.outputURL = url
                self.movieOutput.startRecording(
                    to: url,
                    recordingDelegate: self
                )
            } catch {
                DispatchQueue.main.async { onError(error) }
            }
        }
    }

    func stop() {
        sessionQueue.async { [weak self] in
            guard let self,
                  self.movieOutput.isRecording else { return }
            self.movieOutput.stopRecording()
            // Chưa có kết luận SavedLocally ở đây.
        }
    }

    func fileOutput(
        _ output: AVCaptureFileOutput,
        didFinishRecordingTo outputFileURL: URL,
        from connections: [AVCaptureConnection],
        error: Error?
    ) {
        // Gửi result tới application repository/owner:
        // - error != nil: fail hoặc inspect partial
        // - error == nil: staged candidate, chưa là SavedLocally
        // - validate media, rồi commit metadata theo policy
    }
}
```

**Không copy nguyên ví dụ thành service production không sửa**: cần serial hóa `prepareAndStart` để không có hai phiên cùng chạy, xử lý `AVCaptureSession.wasInterruptedNotification`/`runtimeErrorNotification`, stop session và cleanup sau delegate, capture delegate callback isolation theo SDK, video orientation/mirroring/asset validation. Nếu `AVCaptureMovieFileOutput` trả lỗi, tệp có thể chưa playable. Một URL trỏ tới tệp **không đủ chứng minh finalize thành công**.

### 12.5. Chọn camera trước/sau hoặc nguồn ngoài

Ở màn quay, hãy đọc **devices hiện có** thay vì hard-code nút chuyển camera luôn xuất hiện:

```swift
import AVFoundation

func videoCamerasAvailable() -> [AVCaptureDevice] {
    let discovery = AVCaptureDevice.DiscoverySession(
        deviceTypes: [
            .builtInWideAngleCamera,
            .builtInUltraWideCamera,
            .builtInTelephotoCamera
        ],
        mediaType: .video,
        position: .unspecified
    )
    return discovery.devices
}
```

Đoạn code chỉ liệt kê một số **camera built-in thường gặp**. Thiết bị cũ, thiết bị không có camera sau, iPad, camera ngoài hoặc camera đặc biệt có các device types khác; danh sách cần điều chỉnh theo mục tiêu. `AVCaptureDeviceInput` không đồng nghĩa bất kỳ camera nào cũng hỗ trợ resolution/frame rate/hardware format mong muốn.

Khi chuyển camera trong lúc recording, đa số workflow phổ thông nên **dừng và finalize clip hiện tại, đổi input rồi bắt đầu clip mới** nếu API/pipeline không hỗ trợ chuyển không gián đoạn. Không rút một input khỏi `AVCaptureSession` trong khi recorder vẫn ghi mà không có state transition và kiểm thử rõ.

### 12.6. Khi cần `AVAssetWriter`

Nếu phải xử lý/filter từng video frame, overlay watermark theo thời gian, custom audio mix, hoặc yêu cầu codec/container đặc biệt, `AVAssetWriter` có thể là giải pháp phù hợp. Nhưng code sẽ phải quản lý:

- `CMSampleBuffer` timestamps, clock drift và audio/video sync.
- Format description, pixel buffer pool, input readiness và backpressure.
- Track configuration, bitrates, keyframes, orientation và màu sắc.
- Finish writing / partial failure / cancellation.
- Storage pressure, memory/thermal và compatibility khi playback.

**Không chọn `AVAssetWriter` chỉ để ghi một video bằng chứng 30 giây** khi `AVCaptureMovieFileOutput` đã đáp ứng yêu cầu.

## 13. Interruption, background và vòng đời: thiết bị có thể ngừng thu giữa phiên

Một phiên ghi đang chạy có thể bị gián đoạn bởi **cuộc gọi, Siri/assistant, rút thiết bị, đổi app, OS policy, privacy toggle, camera bị app khác dùng, thermal pressure, hết dung lượng hoặc process death**. Không nên trông chờ riêng `onStop` (Android) hoặc `onDisappear` (SwiftUI) để hoàn tất file.

### 13.1. Ma trận sự kiện và hậu điều kiện

| Sự kiện | Ảnh hưởng có thể | Phản ứng |
|---|---|---|
| Android Activity pause/stop | Camera use cases thay trạng thái, foreground requirement đổi | Tạm dừng/stop theo lifecycle và chính sách, không giả tiếp tục nền |
| Android microphone permission bị thu hồi | Capture fail/silence/stop tùy OS | Re-query + ngừng hoặc báo rõ, không tiếp tục bằng cờ cũ |
| Android audio device removed | Routed mic đổi hoặc capture lỗi | Route policy, thông báo/finalize |
| Android audio focus loss/interruption | Phát âm/communication có thể bị ảnh hưởng | Phân biệt focus và capture policy; không coi focus là microphone permission |
| iOS audio session interruption | Mic/session bị gián đoạn | Nhận begin/end, xác định có thể resume không |
| iOS route change | Mic/headset/USB thay đổi | Re-query actual input, quyết định stop/failover |
| iOS capture session interrupted | Camera/audio pipeline có thể ngừng | Notification/delegate và khôi phục theo OS |
| OS kill/app crash | RAM recorder/session mất | Dò staging, không auto gắn partial vào phiếu |
| Storage full | Encoder/write/finalize fail | Báo chưa lưu, không commit metadata giả |
| Pin yếu/thermal/độ dài lớn | Dropped frames, quality giảm, app bị hạn chế | Giới hạn chất lượng/thời lượng, đo duration/bytes |
| Logout/account switch | Session owner nghiệp vụ thay | Hủy capture/khóa dữ liệu đúng account, không gắn nhầm |

### 13.2. iOS: quan sát interruption của AVAudioSession

```swift
import Foundation
import AVFoundation

final class AudioInterruptObserver {
    private var token: NSObjectProtocol?

    func start(
        onBegan: @escaping () -> Void,
        onEnded: @escaping () -> Void
    ) {
        stop()
        token = NotificationCenter.default.addObserver(
            forName: AVAudioSession.interruptionNotification,
            object: AVAudioSession.sharedInstance(),
            queue: .main
        ) { notification in
            guard let raw = notification.userInfo?[
                AVAudioSessionInterruptionTypeKey
            ] as? UInt,
            let kind = AVAudioSession.InterruptionType(
                rawValue: raw
            ) else { return }

            switch kind {
            case .began:
                onBegan()
            case .ended:
                onEnded()
            @unknown default:
                break
            }
        }
    }

    func stop() {
        if let token {
            NotificationCenter.default.removeObserver(token)
        }
        token = nil
    }

    deinit { stop() }
}
```

Notification `.ended` **không bảo đảm** bản ghi được resume tự động hoặc mic route vẫn như trước. Khi kết thúc interruption, app có thể phải kích hoạt lại audio session, re-query input, kiểm tra quyền và yêu cầu người dùng tiếp tục; chỉ resume nếu API/state và UX policy cho phép. Nếu cuộc gọi xảy ra giữa video evidence, có thể chọn finalize clip và hiển thị **“Video bị ngắt ở 00:42; có thể ghi tiếp thành đoạn mới”**.

### 13.3. Android: lifecycle không thay thế media completion

Khi Activity bị tạo lại do xoay màn hoặc multiwindow:

```text
Đừng làm:
    Activity.onCreate -> recorder.start() lại
    Activity.onDestroy -> recorder.stop() mù

Nên làm:
    CaptureController/Service owns active session
    UI observes controller state
    user intent starts/stops one session
    rotation -> UI reattaches without creating duplicate recording
```

Trên Android, **camera capture foreground** và **mic foreground service** phải tuân thủ những ràng buộc while-in-use permissions, loại foreground service, runtime/manifest và OS version. Không mặc định đặt recorder vào `WorkManager` sẽ cho phép **bắt đầu thu microphone/camera bất cứ lúc nào khi app đã background**. Với video capture, quay nền tùy ý bị giới hạn nghiêm ngặt và rủi ro riêng tư; nên thiết kế recording khi người dùng đang chủ động ở màn capture.

Nếu sản phẩm có use case **ghi âm nền hợp lệ** (ví dụ ghi âm được người dùng bắt đầu và cho phép tiếp tục khi khóa màn), phải đánh giá **foreground service + notification/permission/FGS restrictions** trên Android và **audio background mode + session/category** trên iOS, theo OS/store policy hiện hành. Không coi đây là mặc định của ứng dụng kiểm kê.

### 13.4. Process death và partial media

```text
T0: start recording -> staging file được tạo
T1: encoder viết frames
T2: process bị kill trước stop/finalize
T3: app mở lại

Không đúng:
    quét staging -> thấy file > 0 B -> báo Saved

Đúng:
    staging chưa được commit là INCOMPLETE
    không tự upload/hiện như bằng chứng hợp lệ
    có thể kiểm tra tệp và cho recovery nếu sản phẩm hỗ trợ
    hoặc dọn sau khi retention/recovery policy cho phép
```

Không phải mọi container partial đều có thể recover. Nếu việc ghi liên tục qua process death là yêu cầu trọng yếu, cần đánh giá **segmented recording**, container strategy, commit từng đoạn đã finalize và khôi phục metadata, không hứa MediaRecorder/AVCaptureMovieFileOutput sẽ tự sửa file bị ngắt.

### 13.5. Khi người dùng chuyển tài khoản giữa phiên

Với bằng chứng thuộc phiếu A:

1. Capture session gắn `accountScope=A`, `formLocalID` và `captureID` từ đầu.
2. Khi logout/đổi account, chặn kết quả late callback để không gắn media A vào phiếu B.
3. Staging và file accepted được cô lập theo account/retention policy.
4. Không dùng token B để upload outbox A.
5. Khi người dùng quay lại A, media đã được **commit hợp lệ** có thể khôi phục theo quyền và chính sách; partial phải được xử lý riêng.

Nút Quay trong UI có thể là tính năng của OS, nhưng **quyền xem/sửa phiếu** là quyền tài khoản/backend, không được suy từ camera/mic permission.

## 14. Lưu bản ghi ngoại tuyến: tệp, cơ sở dữ liệu và outbox

Trong ứng dụng offline-first, microphone/camera có thể ghi khi không có mạng. Nhưng một tệp **được tạo trong app sandbox** chưa tự trở thành attachment nghiệp vụ. Cần một quy trình **accept/commit/recovery** rõ ràng.

### 14.1. Ba loại tệp không được trộn

| Loại | Ví dụ | Có được tự dọn khi thiếu dung lượng? |
|---|---|---|
| **Staging/partial** | Clip đang encode hoặc ghi dở | Chỉ theo cleanup/recovery policy; không tự coi là bản hoàn chỉnh |
| **Original accepted media** | Lời nói/video nhân viên xác nhận đính vào phiếu | **Không** xóa như cache; cần retention/explicit deletion |
| **Derived cache** | Thumbnail, waveform preview, video poster frame, transcoded preview có thể dựng lại | Có thể evict theo cache policy |

Ngay cả khi video đã đồng bộ, **quyết định xóa bản local** phải theo retention/offline availability và yêu cầu của người dùng, không tự động vì HTTP trả 200. Nếu một attachment là bằng chứng bắt buộc để xem offline, nó phải có chính sách lưu **bền vững**, không đặt duy nhất trong `cacheDir`/iOS `Caches`.

### 14.2. File system và database không có một transaction chung

Một database commit không tự atomic với `File.renameTo` hoặc `FileManager.moveItem`. Thiết kế ứng dụng cần các **trạng thái tạm có thể phục hồi**.

```mermaid
sequenceDiagram
    actor U as Nhân viên
    participant CAP as Capture controller
    participant FS as App-private storage
    participant DB as Local DB
    participant SYNC as Upload worker
    U->>CAP: Stop / Accept
    CAP->>FS: Finalize container into staging
    FS-->>CAP: Candidate available
    CAP->>CAP: Validate duration/codec/size
    CAP->>FS: Move or copy to accepted path
    CAP->>DB: Commit media metadata + outbox operation
    DB-->>U: Saved locally / Pending upload
    Note over FS,DB: Reconcile orphan/missing files after crash
    SYNC->>DB: Read pending for correct account
    SYNC->>FS: Open accepted media
    SYNC->>SYNC: Upload with stable operationID
    SYNC->>DB: Store server confirmation
```

Một thứ tự có thể dùng:

1. Tạo `captureID` duy nhất, tệp staging và record metadata `CAPTURING` nếu sản phẩm cần recovery.
2. Sau stop/finalize, validate candidate (file tồn tại, duration, codec/tracks, size ceiling, decode/probe khi cần).
3. Khi user **xác nhận giữ**, chuyển tệp vào `accepted/` trên cùng volume khi có thể; nếu copy/rename fail, **chưa báo đã lưu**.
4. Trong database transaction, ghi **media row READY** và **outbox upload operation** gắn đúng `formLocalID`/`accountScope`.
5. Sau DB commit, UI mới có thể nói **“Đã lưu bản ghi trên thiết bị — Chờ đồng bộ”**.
6. Nếu crash giữa move file và DB commit, recovery phát hiện **orphan file**; không tự gán cho phiếu không liên quan.
7. Nếu DB row trỏ tới tệp bị mất, đánh dấu `LOCAL_MEDIA_MISSING`/needs attention, không upload “tệp rỗng”.

Đối với những yêu cầu rất cao về độ bền trước mất điện, cần xem xét **fsync/durable write semantics** và chiến lược database/file lifecycle theo OS/storage, không chỉ thao tác rename. Việc rename atomic cũng phụ thuộc filesystem, đường đi và tình trạng volume; không áp đặt một bảo đảm đa nền tảng cho mọi provider/URI.

### 14.3. Mô hình metadata gợi ý

```text
MediaAttachment:
    mediaID: UUID
    captureID: UUID
    formLocalID
    accountScope
    kind: AUDIO_NOTE | EVIDENCE_VIDEO
    mimeType: audio/mp4 | video/mp4 | ...
    relativePath (app-owned, validated)
    durationMillis
    bytes
    width? height? orientation? videoCodec? audioCodec?
    inputRouteHint? (chỉ khi thật sự cần, không lưu hardware ID nhạy cảm)
    localRevision
    localState: STAGED | READY | MISSING | DELETED
    syncState: QUEUED | UPLOADING | SYNCED | NEEDS_ATTENTION
    serverMediaID?
    createdAt

OutboxOperation:
    operationID (stable for retries)
    accountScope
    mediaID
    formLocalID
    action: UPLOAD_MEDIA
    payloadVersion
    attemptCount
    nextAttemptAt?
```

**Không dùng `content://` hay absolute path nhận từ phía ngoài làm khóa tin cậy**. Với file tự sở hữu, lưu relative path do app tạo; khi mở lại phải resolve bên trong root cho phép và phòng tránh path traversal. Bên ngoài app, chỉ phát URI qua API chia sẻ có kiểm soát nếu thật sự cần và thời hạn truy cập phù hợp.

### 14.4. Android MediaStore và iOS Photos không phải nơi lưu nháp mặc định

- **Android:** app-private storage đủ cho nhiều attachment. Nếu muốn đưa video vào thư viện của người dùng, dùng MediaStore/scoped storage APIs phù hợp API level; trên Android hiện đại có cơ chế **`IS_PENDING`** cho việc ghi tệp media chưa hoàn tất khi dùng MediaStore.
- **iOS:** tệp app-private trong `Application Support`/Documents theo mục đích không tự xuất hiện trong Photos. Nếu người dùng chọn **Xuất ra Photos**, dùng PhotoKit/luồng hệ thống và quyền/add-only policy phù hợp.
- Không xin quyền đọc **toàn bộ ảnh/video** chỉ để lưu bản ghi do chính app tạo.
- Không tự công khai media chứa dữ liệu khách hàng khi user chỉ muốn đính vào một phiếu nội bộ.

### 14.5. Upload sau khi lưu local và idempotency

Một media file có thể lớn, nên upload phải có:

- **Stable `operationID`** cho logical upload/asset, và idempotency/reconciliation contract với backend.
- Backoff/jitter, hỗ trợ mạng yếu, retry **cùng tệp/payload** khi không rõ kết quả; không upload một bản ghi mới mỗi lần HTTP timeout.
- Nếu backend hỗ trợ multipart/resumable upload, giữ `uploadSessionID`, byte range/checksum theo contract và xử lý server session expiry.
- Không upload khi **tệp chưa finalize/metadata chưa commit**.
- Không dùng `WorkManager` hay `BGTaskScheduler` như cơ chế **bắt đầu ghi âm/quay video nền**; chúng phục vụ công việc hậu xử lý/upload được OS cho phép.
- Với iOS background transfer, xem xét URLSession background configuration, file-backed upload và quy tắc resumption; không đồng nhất với capture session.
- Nếu logout A và login B, worker B **không** gửi attachment A bằng token B.

### 14.6. Lỗi upload không được đổi thông điệp thành lỗi lưu

```text
09:00: video được finalize + DB commit -> SavedLocally
09:02: upload timeout

UI SAI:
    "Không ghi được video"

UI ĐÚNG:
    "Video đã lưu trên thiết bị; chưa đồng bộ được."
```

Nếu backend từ chối vì dung lượng/type/validation, trạng thái chuyển **NeedsAttention** để người dùng sửa/xử lý, không retry vô hạn. Nếu tệp chưa hề finalize, **không được dùng thông điệp SavedLocally** dù outbox đã có một record “mong đợi”.

### 14.7. Xóa và retention phải đi qua đúng owner

Xóa một bản ghi có thể cần:

1. Xác nhận đúng mediaID/accountScope/form.
2. Cập nhật database/outbox theo chính sách xóa đồng bộ.
3. Xử lý local file và derived thumbnails.
4. Khi cần, gửi yêu cầu xóa server hoặc tombstone theo API.
5. Xử lý file vẫn đang được preview/upload (leases) và crash recovery.

**Không xóa original** khi chỉ clear cache thumbnail/waveform. Nếu dữ liệu đã upload lên server hoặc backup, xóa local không tự hoàn thành yêu cầu xóa mọi bản sao.

## 15. Mô hình UI: rõ khi ghi, khi ngắt, khi hoàn tất và khi chờ upload

### 15.1. Trạng thái theo từng cấp

| Cấp UI | Điều nên thể hiện | Ví dụ |
|---|---|---|
| **Thiết bị** | Không có mic/camera, input vừa bị rút | “Không tìm thấy microphone khả dụng.” |
| **Phiên ghi** | Đang chờ quyền, chuẩn bị, recording, paused, finalizing | “Đang ghi 00:42” / “Đang hoàn tất tệp…” |
| **Bản ghi** | Tệp đã finalize, thời lượng, có/không có âm thanh | “Video 01:12 — Có tiếng” |
| **Đính kèm/phiếu** | Đã lưu local/chờ upload/cần xử lý | “Đã lưu trên máy — Chưa đồng bộ” |
| **Tài khoản** | Quyền xem/xóa/chia sẻ media | “Bạn không có quyền xem video này” |

Một dialog **“Đã ghi xong”** không thể thay thông tin media missing khi app mở lại. Trạng thái dài hạn phải đọc được từ DB/metadata.

### 15.2. Giao diện ghi âm gợi ý

```text
┌────────────────────────────────────────────────────┐
│ Ghi chú bằng giọng nói                             │
│                                                    │
│ Microphone đang dùng: Tai nghe Bluetooth           │
│ [Đổi microphone]                                   │
│                                                    │
│              ● Đang ghi 00:42                      │
│              ▂▄▆▄▂  Mức tín hiệu                  │
│                                                    │
│ [Tạm dừng]          [Dừng và xem lại]              │
│ [Hủy bản ghi]       [Nhập ghi chú bằng chữ]         │
│                                                    │
│ Chỉ lưu và đính vào phiếu sau khi bạn xác nhận.     │
└────────────────────────────────────────────────────┘
```

**Mức tín hiệu** không tự chứng minh giọng nói nghe rõ, đặc biệt khi hệ thống có noise suppression, micro mute hoặc route đang im lặng. Nếu tính năng bằng chứng đòi âm thanh có nội dung, cho phép **nghe lại/kiểm tra** trước khi đính.

### 15.3. Giao diện quay video gợi ý

```text
┌────────────────────────────────────────────────────┐
│ Quay video bằng chứng                             │
│                                                    │
│ [Camera preview phù hợp aspect ratio]              │
│                                                    │
│ ● Đang quay 00:18    720p / 30 fps                 │
│ Âm thanh: Có — Microphone của thiết bị             │
│                                                    │
│ [Dừng quay]      [Hủy]      [Đổi camera]*           │
│                                                    │
│ (*) Đổi camera có thể yêu cầu kết thúc clip.        │
└────────────────────────────────────────────────────┘
```

Nếu quyền microphone bị từ chối và nghiệp vụ cho phép video không tiếng, UI phải hiển thị rõ **“Video không có âm thanh”** trước khi user bắt đầu. Không dùng icon mic màu xám không có nhãn.

### 15.4. Khi microphone bị rút hoặc đổi route

```text
Đang ghi 00:42
  -> Tai nghe Bluetooth bị mất kết nối

Thông điệp:
    "Nguồn thu âm đã thay đổi."
    "Bạn muốn dừng bản ghi này hay tiếp tục bằng mic máy?"
    [Dừng và lưu đoạn đã ghi] [Tiếp tục bằng mic máy]
```

Nếu recorder không thể đổi route an toàn khi đang ghi, **không hiển thị nút tiếp tục** như thể là một hành động được hỗ trợ. Giải pháp có thể là **finalize clip A, tạo clip B** và hiển thị cả hai trong cùng phiếu; ghép media nếu quy trình được phép và có timestamps/audit.

### 15.5. Trạng thái Finalizing phải được nhìn thấy

```text
User taps Stop
    UI: "Đang hoàn tất video…"
    Không cho bấm Stop lần nữa
    Không gửi file tới backend

Finalize succeeds
    UI: "Xem lại video" + thời lượng
    User chooses "Đính vào phiếu"
    App persists accepted media + DB/outbox
    UI: "Đã lưu trên thiết bị — Chờ đồng bộ"
```

Nếu finalize thất bại, nêu **“Chưa lưu được bản ghi”**, đồng thời giữ phương án khôi phục/thử lại theo khả năng dữ liệu còn lại. Không phát toast xanh trước khi backend/file/DB có kết quả tương ứng.

### 15.6. Khả năng tiếp cận

- Hiển thị **Đang ghi** và thời gian bằng chữ, không chỉ đèn đỏ hoặc rung.
- VoiceOver/TalkBack phải đọc được nút Dừng/Hủy/Pause, nhưng không thông báo timer **mỗi giây**.
- Giữ nút Stop đủ lớn, không bị che bởi bàn phím hoặc font scaling lớn.
- Cung cấp **transcript/ghi chú bằng chữ** khi có thể, không bắt người dùng nghe âm thanh để hiểu toàn bộ nội dung.
- Video evidence nên có mô tả hoặc chú thích nếu workflow tiếp cận yêu cầu.
- Khi thiết bị input thay đổi, phát thông báo có chọn lọc, giữ focus vào quyết định user phải đưa ra.
- Giữ camera preview với aspect ratio phù hợp, tránh stretch khiến bằng chứng bị méo.
- Không dùng âm thanh phát lại làm thông báo duy nhất vì tai nghe có thể không hoạt động.

## 16. Bitrate, dung lượng, chất lượng và quản lý giới hạn

Một video 2 phút không có một kích thước cố định: bitrate thay đổi theo resolution, codec, motion, ánh sáng, audio track và cài đặt encoder. Tuy nhiên có thể **ước lượng để đặt quota và cảnh báo**.

### 16.1. Công thức PCM

Với PCM chưa nén:

$$
\text{Bytes} = \text{sampleRate} \times \text{channels}
    \times \frac{\text{bitsPerSample}}{8} \times \text{durationSeconds}
$$

Ví dụ mono 48 kHz, 16-bit trong **90 giây**:

$$
48{,}000 \times 1 \times 2 \times 90
= 8{,}640{,}000\ \text{bytes}
\approx 8.24\ \text{MiB}
$$

Không tính header/container hoặc metadata. Dữ liệu PCM stereo sẽ xấp xỉ **gấp đôi** mono cùng sample rate/bit depth/duration.

### 16.2. Công thức bitrate nén ước tính

Nếu **AAC 64 kbit/s** liên tục trong **90 giây**:

$$
\text{Bytes} \approx
\frac{64{,}000\ \text{bits/s} \times 90\ \text{s}}{8}
=720{,}000\ \text{bytes}
\approx0.687\ \text{MiB}
$$

Kết quả chỉ là **payload bitrate ước lượng**, không bao gồm container/metadata và biến động VBR. Giảm bitrate quá thấp có thể làm giọng nói khó nhận biết; không chọn chỉ theo dung lượng.

### 16.3. Ước lượng video + audio

Video ở **4 Mbit/s** và audio ở **128 kbit/s**, thời lượng **120 giây**:

$$
\text{Bytes} \approx
\frac{(4{,}000{,}000 + 128{,}000) \times 120}{8}
=61{,}920{,}000\ \text{bytes}
\approx59.05\ \text{MiB}
$$

Nếu app giới hạn tệp **50 MiB**, cấu hình danh nghĩa này **không phù hợp cho 120 giây**. Có thể giảm resolution/bitrate, giới hạn thời lượng hoặc dùng nhiều clip; quyết định phải đo encoder thực tế trên thiết bị. Không chỉ tính theo free disk space vì ổ lưu còn DB, tệp staging, hệ thống và các bản ghi khác.

### 16.4. MiB, MB và budget đĩa

- **1 MB** = 1.000.000 bytes (đơn vị thập phân).
- **1 MiB** = 1.048.576 bytes (đơn vị nhị phân).
- Với file limit 50 MiB: **52.428.800 bytes**, không phải 50.000.000 bytes.

Khi một app có nhiều bản ghi chưa upload, cần một **storage budget và low-disk guard** trước/giữa phiên. Tránh hứa “Ghi tối đa 10 phút” khi máy còn quá ít dung lượng cho video.

### 16.5. Chọn cấu hình theo chất lượng và tương thích

| Nhu cầu | Audio | Video | Ghi chú |
|---|---|---|---|
| Ghi chú giọng nói | AAC mono, bitrate phù hợp | Không cần | Kiểm tra người dùng nghe lại được |
| Video kiện hàng ngắn | Audio khi user cho phép | H.264/MP4 ở resolution phù hợp | Ưu tiên playback tương thích |
| Phân tích âm thanh | PCM/AudioRecord/AVAudioEngine | Không bắt buộc | Cần raw samples và pipeline DSP |
| Chứng cứ cần chất lượng hình cao | Tùy nghiệp vụ | Có thể HD/HEVC | Kiểm tra bitrate, storage, playback |
| Thiết bị yếu/thiếu pin | Cấu hình ít kênh hơn nếu hợp lệ | SD/giảm fps/bitrate phù hợp | Không giảm đến mức mất bằng chứng |

HEVC có thể giảm dung lượng ở chất lượng tương đương trong một số hoàn cảnh nhưng cần xem playback/encoding support trên thiết bị đích. Một **codec được API quảng cáo** không đồng nghĩa recorder của mọi thiết bị xử lý tốt mọi tổ hợp resolution/frame rate/audio.

### 16.6. Video orientation, mirroring và timestamp

- Camera trước có thể **mirror preview**, nhưng file lưu có thể có quy tắc mirroring khác; cần test đọc lại.
- Rotation/device orientation có thể đổi giữa phiên; metadata/exif hoặc transform phải phản ánh đúng, không chỉ xoay preview.
- Audio và video track cần timestamp đồng bộ; không tự ghép hai dòng thời gian lấy từ đồng hồ hệ thống không chuẩn.
- VBR làm bitrate thực thay đổi. Đọc **duration/bytes/track metadata sau finalize**, không suy từ timer UI.
- Dropped frames có thể xảy ra khi thiết bị nóng hoặc quá tải; giảm chất lượng hoặc giới hạn thời gian nếu cần.

## 17. Xử lý lỗi có kiểu: không quy mọi thất bại thành “thiếu quyền”

Một bản ghi có thể thất bại **trước, trong hoặc sau** khi capture:

| Lớp lỗi | Dấu hiệu | UX chính xác | Hành động |
|---|---|---|---|
| **PermissionDenied** | User từ chối mic/camera | “Chưa có quyền ghi âm/quay video.” | Nhập chữ/chọn media hoặc Settings |
| **RestrictedByPolicy** | Thiết bị/MDM/privacy hạn chế | “Thiết bị hiện không cho phép sử dụng đầu vào.” | Liên hệ quản trị/fallback |
| **NoInputDevice** | Không có camera/mic phù hợp | “Không tìm thấy thiết bị thu.” | Đổi input/chọn phương án khác |
| **RouteUnavailable** | Bluetooth/USB input vừa rút | “Thiết bị thu âm đã thay đổi.” | Stop/pause/failover theo policy |
| **DeviceBusy** | Camera bị ứng dụng/hệ thống khác giữ | “Camera đang không khả dụng.” | Thử lại sau, không xin quyền vô hạn |
| **SessionInterrupted** | Cuộc gọi/scene/background/policy | “Bản ghi đã bị gián đoạn.” | Resume khi hợp lệ hoặc finalize |
| **NoUsefulSamples** | 0 samples, stop quá sớm, mic silence | “Chưa thu được âm thanh phù hợp.” | Kiểm tra mic và ghi lại |
| **UnsupportedCodec/Quality** | HD/encoder không chạy trên camera | “Thiết bị không hỗ trợ chất lượng đã chọn.” | Chọn supported quality |
| **StorageFull** | Write/finalize lỗi do dung lượng | “Chưa lưu được bản ghi vì thiếu dung lượng.” | Giải phóng chỗ, không xóa bản cũ |
| **FinalizeFailure** | Recorder stop/delegate Finalize lỗi | “Tệp chưa hoàn tất.” | Inspect staging/retry |
| **LocalDatabaseFailure** | Commit metadata/outbox rollback | “Bản ghi chưa được đính thành công.” | Recovery giữ file theo policy |
| **NetworkFailure** | Upload timeout/503 sau local commit | “Đã lưu trên thiết bị; chưa đồng bộ.” | Retry cùng operation |
| **ServerValidation** | Backend từ chối codec/size/quyền | “Bản ghi cần xử lý trước khi gửi.” | Transcode hoặc thay tệp theo contract |
| **AccountForbidden** | 403 đối với phiếu/attachment | “Tài khoản không có quyền thao tác.” | Không retry vô hạn |
| **CancelledByUser** | User hủy trước khi lưu | “Đã hủy bản ghi.” | Dọn staging đúng session |

**Không nên:** khi không có microphone hardware, mở permission prompt nhiều lần; khi upload thất bại, xóa file local và bảo “ghi âm lỗi”; khi Finalize lỗi, chấp nhận file chỉ vì kích thước lớn hơn 0.

### 17.1. Trạng thái “Video không tiếng” cần policy riêng

Camera permission **được cấp** trong khi mic permission **bị từ chối**:

```text
Feature = quay video kiện hàng
   |
   +-- Yêu cầu bằng chứng PHẢI có tiếng:
   |      Không bắt đầu quay; giải thích quyền mic hoặc fallback.
   |
   +-- Bằng chứng CHẤP NHẬN không tiếng:
          Cho user xác nhận "Quay không tiếng".
          Lưu metadata hasAudio=false.
          UI không nói "Video có tiếng".
```

Nếu quyền mic bị thu hồi giữa phiên, thông tin `hasAudio` không thể được suy từ cờ cấp quyền tại thời điểm start. Phải kiểm tra output tracks/recording status và nếu nghiệp vụ yêu cầu thì nghe/probe nội dung; một audio track toàn silence vẫn **có audio track nhưng không có lời nói hữu ích**.

### 17.2. Vấn đề âm lượng thấp và âm thanh bị im

Ngay cả khi **PCM buffers > 0 bytes**, tín hiệu có thể toàn zero/silence do microphone muted, route không đúng, người dùng ở quá xa, gain thấp hoặc policy OS. Một meter tính RMS/dBFS có thể gợi ý:

```text
Input frames -> RMS/level estimate -> UX "Âm lượng quá thấp"
```

Nhưng meter không phải bằng chứng người dùng đã phát biểu một câu có nghĩa. Noise suppression có thể làm level thấp; không từ chối bản ghi chỉ vì vượt một ngưỡng heuristic nếu nghiệp vụ chưa quy định. Với evidence quan trọng, hỗ trợ **playback review** và kiểm thử nhiều input routes.

### 17.3. Lỗi không nên được đưa nguyên văn lên UI

```text
Không hiển thị:
    MediaRecorder stop failed at /data/user/0/...
    AudioRecord ERROR_DEAD_OBJECT
    AVCaptureSessionRuntimeError raw object...
    URLSession request bearer token...

Nên hiển thị:
    "Thiết bị thu âm vừa ngắt kết nối. Bản ghi chưa hoàn tất."
    [Ghi lại] [Chọn microphone khác]
```

Logs chẩn đoán có thể chứa **error code không nhạy cảm, loại input route, codec, bytes/duration, OS/device model**, nhưng không lưu raw audio/video, hardware addresses, file paths nhạy cảm hoặc access tokens nếu không thực sự cần và chưa có policy cho phép.

## 18. Kiểm thử: trạng thái capture, thiết bị, media file và quyền riêng tư

Một test chỉ xác nhận `record()` không ném exception sẽ không phát hiện **file không có tiếng, video không playable, route đã đổi, thiếu metadata, mất original khi dọn cache hoặc đăng nhầm tài khoản**. Cần kiểm tra bằng **file probe**, database/outbox, UI state và thiết bị thật.

### 18.1. Quyền, capability và khởi động

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| CAM-01 | User vào danh sách phiếu lần đầu | Không tự xin CAMERA/RECORD_AUDIO |
| CAM-02 | User bấm Ghi âm, mic chưa được cấp | Giải thích và xin đúng quyền microphone |
| CAM-03 | User từ chối mic | Có fallback nhập ghi chú, không auto request lại |
| CAM-04 | User bấm quay video có tiếng, chỉ có CAMERA | Giải thích thiếu mic; audio optional chỉ khi policy cho phép |
| CAM-05 | User đồng ý quay không tiếng | Metadata/UX thể hiện rõ `hasAudio=false` |
| CAM-06 | iOS thiếu usage descriptions | Build/config validation phát hiện trước release |
| CAM-07 | Android không có microphone input phù hợp | `NoInputDevice`, không báo thiếu quyền sai |
| CAM-08 | Android tablet không có camera sau | Fallback camera trước hoặc chọn media |
| CAM-09 | iOS camera bị `.restricted` | Không tự mở prompt liên tục |
| CAM-10 | Quyền mic bị thu hồi trong Settings | Foreground re-query và không ghi theo cờ cũ |
| CAM-11 | Android mic privacy toggle bị bật | Không báo “đã thu tiếng rõ” chỉ vì được grant |
| CAM-12 | Permission callback đến sau khi user rời màn | Không auto-start recording ở màn khác |

### 18.2. Thu âm và route thiết bị

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| CAM-13 | Android MediaRecorder start được | UI chuyển Recording sau API start thành công |
| CAM-14 | Stop quá sớm khiến MediaRecorder throw | Không báo Saved, staging được xử lý |
| CAM-15 | User bấm Stop hai lần | Một logical stop/finalization, không crash |
| CAM-16 | AudioRecord trả error code âm | State ReadFailure, giải phóng input |
| CAM-17 | AudioRecord PCM mono 48 kHz 16-bit | Dung lượng/frames đo được phù hợp thời gian thực |
| CAM-18 | Encoder AAC hỗ trợ codec nhưng route thay rate | Kiểm tra file format thực, không giả đủ 48 kHz |
| CAM-19 | Android cắm microphone USB | Input list cập nhật và user có thể chọn nếu hỗ trợ |
| CAM-20 | Android rút USB mic giữa ghi | Route event, stop/pause/failover theo policy |
| CAM-21 | Android `setPreferredDevice` true nhưng routed khác | UI hiển thị actual route, không nói chọn thành công |
| CAM-22 | Bluetooth A2DP output nhưng không có input mic | Không cho chọn như input hợp lệ |
| CAM-23 | Bluetooth HFP mic ngắt giữa lời nói | Rõ trạng thái interruption và hành động |
| CAM-24 | iOS `availableInputs` nil khi category không phù hợp | Có xử lý rỗng, không force unwrap |
| CAM-25 | iOS `setPreferredInput` gọi được nhưng route khác | Đọc `currentRoute.inputs` |
| CAM-26 | iOS `routeChangeNotification` sau rút tai nghe | Re-query route, không giữ nhãn mic cũ |
| CAM-27 | Thu âm có PCM buffers nhưng tất cả sample im | Kiểm tra mức tín hiệu, không giả có lời nói |
| CAM-28 | Cuộc gọi đến trong lúc ghi âm | Interruption state, không tiếp tục vô hình |

### 18.3. Video, codec và thời điểm finalize

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| CAM-29 | CameraX không hỗ trợ HD trên model test | Chọn supported quality/fallback |
| CAM-30 | CameraX start video nhưng audio permission denied | Không bật audio lén hoặc crash do SecurityException |
| CAM-31 | CameraX `VideoRecordEvent.Start` | UI mới chuyển Recording khi đã bắt đầu |
| CAM-32 | User nhấn Stop CameraX | UI Finalizing, chưa Saved |
| CAM-33 | CameraX `Finalize.hasError()` | Không commit metadata Ready |
| CAM-34 | Video file tồn tại nhưng không có track playable | Media probe từ chối là valid |
| CAM-35 | Video có hình nhưng thiếu audio track bất ngờ | State NeedsAttention nếu use case cần tiếng |
| CAM-36 | Camera trước preview mirror | File playback orientation/mirroring được xác minh |
| CAM-37 | Xoay máy trong lúc quay | Metadata/rotation output đúng policy |
| CAM-38 | Device nóng/thiếu tài nguyên, rớt frames | Phát hiện và điều chỉnh chất lượng |
| CAM-39 | iOS `AVCaptureSession` thiếu input camera | Setup failure không mở session giả |
| CAM-40 | iOS `AVCaptureMovieFileOutput` completion lỗi | Không coi URL tồn tại là Saved |
| CAM-41 | iOS quay video không audio theo user lựa chọn | Output metadata chính xác, không ghi là có tiếng |
| CAM-42 | iOS user đổi camera giữa recording | Policy segment/rebind rõ, không làm hỏng clip |
| CAM-43 | Codec không tương thích playback trên máy khác | Fallback/transcode theo hợp đồng, không chỉ đổi extension |
| CAM-44 | Ghi 4K trên máy yếu và thiếu chỗ | Limit/capability policy ngăn file quá lớn |

### 18.4. Lifecycle, background và phiên ghi bị ngắt

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| CAM-45 | Android xoay màn khi đang recording | Không tạo phiên recorder thứ hai |
| CAM-46 | Android Activity chuyển background | Lifecycle/FGS policy thực thi đúng |
| CAM-47 | User rời màn trong khi đang Finalizing | Không hủy file đã được người dùng chọn lưu do render |
| CAM-48 | Process death giữa capture | Staging chưa finalize không tự được coi Ready |
| CAM-49 | App mở lại sau crash | Reconcile partial/orphan và DB metadata |
| CAM-50 | iOS session bị call/Siri interruption | UI báo Interrupted và xử lý end hợp lệ |
| CAM-51 | iOS scene trở lại active sau Settings | Re-query quyền/route, không auto-record |
| CAM-52 | iOS app force-quit giữa clip | Không hứa auto-recover file chưa finalize |
| CAM-53 | OS kill ở background | Không coi background recorder sẽ luôn tiếp tục |
| CAM-54 | User hủy capture thay vì lưu | Không tạo outbox; không xóa accepted media khác |
| CAM-55 | Callback finalize cũ đến sau đổi account | Không gắn media A vào phiếu B |
| CAM-56 | Hai cửa sổ yêu cầu camera cùng lúc | Single capture ownership, rõ Busy/Unavailable |

### 18.5. Persistence, đồng bộ và quyền riêng tư

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| CAM-57 | File staging >0 bytes nhưng chưa finalize | UI chưa Saved |
| CAM-58 | Finalize đúng nhưng DB transaction lỗi | UI chưa báo đính thành công; recovery orphan |
| CAM-59 | File accepted bị thiếu so với DB row | NeedsAttention, không upload tệp rỗng |
| CAM-60 | Form + media metadata/outbox commit đúng | SavedLocally + PendingUpload |
| CAM-61 | Server timeout sau media upload | Retry cùng operation ID/contract, không duplicate |
| CAM-62 | Backend trả 422 file vượt size | NeedsAttention, không retry cùng payload vô hạn |
| CAM-63 | Backend trả 403 | Không upload bằng tài khoản khác để vượt quyền |
| CAM-64 | Clear cache thumbnail/waveform | Original accepted media còn |
| CAM-65 | User logout A/login B | B không xem media A; outbox A không dùng token B |
| CAM-66 | User thu hồi quyền mic sau đã save | Không tự xóa original trái retention |
| CAM-67 | User yêu cầu xóa media đã gửi | Xóa qua workflow local+server theo policy |
| CAM-68 | File video chứa location metadata không cần | Privacy pipeline xử lý đúng policy |
| CAM-69 | Upload error logs | Không chứa raw recording/token/PII |
| CAM-70 | App offline, user lưu video | Tệp + metadata tồn tại sau restart và còn pending |

### 18.6. Trải nghiệm và tính toán

| Mã | Tình huống | Hậu điều kiện |
|---|---|---|
| CAM-71 | User tăng font lên lớn | Nút Dừng/Hủy/Confirm không bị che |
| CAM-72 | TalkBack/VoiceOver mở trong lúc ghi | Có trạng thái bằng chữ, không spam timer mỗi giây |
| CAM-73 | User chỉ nghe một bên tai | UI không dựa duy nhất vào âm thanh cảnh báo |
| CAM-74 | File PCM 48k/mono/16-bit/90s | Ước lượng 8.640.000 bytes raw |
| CAM-75 | AAC 64kb/s/90s | Payload bitrate khoảng 720.000 bytes, có overhead |
| CAM-76 | Video 4Mb/s + audio 128kb/s/120s | Khoảng 61.920.000 bytes, không phù hợp 50 MiB |
| CAM-77 | Storage chỉ còn ít chỗ | Preflight/low-disk guard, báo đúng khả năng |
| CAM-78 | Recording timer bắt đầu từ user click trước API start | Test phát hiện lệch thời gian thực |
| CAM-79 | Bluetooth mic đang ghi rồi chuyển sang built-in | UI thông báo rõ input change |
| CAM-80 | User bấm Retry upload trong lúc pending worker | Không tạo duplicate logical operation |

### 18.7. Unit test Kotlin cho trạng thái Finalizing

Một reducer thuần có thể ngăn UI nói Saved sớm:

```kotlin
sealed interface MediaUiStatus {
    data object Idle : MediaUiStatus
    data object Recording : MediaUiStatus
    data object Finalizing : MediaUiStatus
    data object SavedLocally : MediaUiStatus
    data object Failed : MediaUiStatus
}

sealed interface MediaEvent {
    data object StartConfirmed : MediaEvent
    data object StopRequested : MediaEvent
    data object Finalized : MediaEvent
    data object LocalCommitSucceeded : MediaEvent
    data object FinalizeFailed : MediaEvent
}

fun reduceMediaState(
    current: MediaUiStatus,
    event: MediaEvent
): MediaUiStatus = when {
    current == MediaUiStatus.Idle &&
        event == MediaEvent.StartConfirmed ->
        MediaUiStatus.Recording

    current == MediaUiStatus.Recording &&
        event == MediaEvent.StopRequested ->
        MediaUiStatus.Finalizing

    current == MediaUiStatus.Finalizing &&
        event == MediaEvent.Finalized ->
        MediaUiStatus.Finalizing  // File staged, CHƯA DB commit.

    current == MediaUiStatus.Finalizing &&
        event == MediaEvent.LocalCommitSucceeded ->
        MediaUiStatus.SavedLocally

    current == MediaUiStatus.Finalizing &&
        event == MediaEvent.FinalizeFailed ->
        MediaUiStatus.Failed

    else -> current
}
```

`MediaEvent.LocalCommitSucceeded` trong thực tế **phải phát sau** xác minh file finalize và database transaction commit. Reducer chỉ biểu đạt hậu điều kiện UI; để tránh caller gửi event sai thứ tự, production nên có **state machine có metadata `finalized=true`**, unit tests cùng repository và typed operation results. Không dựa riêng vào UI reducer để bảo vệ dữ liệu.

### 18.8. Kotlin tests cho transition

```kotlin
import org.junit.Assert.assertEquals
import org.junit.Test

class MediaUiStatusTests {
    @Test
    fun stopDoesNotMeanSaved() {
        val recording = reduceMediaState(
            MediaUiStatus.Idle,
            MediaEvent.StartConfirmed
        )
        val stopping = reduceMediaState(
            recording,
            MediaEvent.StopRequested
        )
        assertEquals(MediaUiStatus.Finalizing, stopping)
    }

    @Test
    fun finalizeEventAloneDoesNotMarkSaved() {
        val stillFinalizing = reduceMediaState(
            MediaUiStatus.Finalizing,
            MediaEvent.Finalized
        )
        assertEquals(
            MediaUiStatus.Finalizing,
            stillFinalizing
        )
    }

    @Test
    fun localCommitAllowsSavedState() {
        val saved = reduceMediaState(
            MediaUiStatus.Finalizing,
            MediaEvent.LocalCommitSucceeded
        )
        assertEquals(MediaUiStatus.SavedLocally, saved)
    }
}
```

### 18.9. Swift unit test cho trạng thái logic

```swift
import XCTest

enum CapturePhase: Equatable {
    case idle
    case recording
    case finalizing
    case saved
}

func captureLabel(_ phase: CapturePhase) -> String {
    switch phase {
    case .idle: return "Sẵn sàng"
    case .recording: return "Đang ghi"
    case .finalizing: return "Đang hoàn tất tệp"
    case .saved: return "Đã lưu trên thiết bị"
    }
}

final class CaptureLabelTests: XCTestCase {
    func testFinalizingIsNotSaved() {
        XCTAssertNotEqual(
            captureLabel(.finalizing),
            captureLabel(.saved)
        )
    }

    func testRecordingAndSavedHaveDistinctLabels() {
        XCTAssertEqual(captureLabel(.recording), "Đang ghi")
        XCTAssertEqual(
            captureLabel(.saved),
            "Đã lưu trên thiết bị"
        )
    }
}
```

Unit tests chưa chứng minh file playable hoặc đúng mic route. **Device/integration tests** phải đọc track/duration và xác nhận `MediaAttachment`/outbox, cùng thử microphone tích hợp/Bluetooth/USB, CameraX/AVFoundation trên thiết bị thật.

## 19. Bài thực hành: ghi chú thoại và video hư hỏng trong kho

### 19.1. Bối cảnh chung

Ứng dụng **Kiểm Kê Nhanh** hỗ trợ Android/iOS. Nhân viên A được phép sửa phiếu **KK-2084**, đính tệp thoại và video bằng chứng; phiếu có thể được lưu offline rồi đồng bộ. Các thiết bị của nhóm có:

- **Android điện thoại A1:** camera sau, microphone tích hợp, có thể kết nối tai nghe Bluetooth HFP, hỗ trợ CameraX VideoCapture.
- **Android máy tính bảng A2:** chỉ có camera trước; đôi khi cắm USB microphone.
- **iPhone I1:** dùng Core Audio/AVFoundation, có headphone/microphone route có thể thay đổi.
- **Thiết bị I2:** đang bị một chính sách giới hạn camera hoặc microphone; người dùng vẫn phải nhập được thông tin kiểm kê bằng chữ.

Ứng dụng có các quy tắc:

1. Một phiên ghi bắt đầu **chỉ khi người dùng bấm** và có permission/capability hợp lệ.
2. Ghi âm **AAC mono, bitrate danh nghĩa 64 kbit/s**, hoặc PCM mono 48 kHz/16-bit khi bài toán yêu cầu tín hiệu thô.
3. Video bằng chứng mặc định **H.264 4 Mbit/s** và audio AAC **128 kbit/s**, mục tiêu **120 giây** nếu thiết bị hỗ trợ.
4. **Giới hạn bản video được chấp nhận là 50 MiB**; 1 MiB = 1.048.576 bytes.
5. Chỉ khi file được **finalize, kiểm tra tối thiểu và metadata + outbox transaction commit** thì UI được báo “Đã lưu trên thiết bị”.
6. Bản được chấp nhận và chưa upload được lưu trong **app-private persistent storage**, không phải cache có thể tự xóa.
7. User có thể **chọn nhập ghi chú chữ**, chọn media có sẵn hoặc giảm chất lượng/video duration nếu chính sách cho phép.
8. Backend thực thi authorization theo `accountScope` và idempotency theo operation ID; OS camera/mic permission **không thay thế** quyền tài khoản.

**Chú ý:** Các nhánh sau **độc lập**, bắt đầu từ dữ kiện chung nhưng không cộng dồn kết quả giữa các nhánh. Thời lượng/bitrate là giả định bài tập, không phải kết quả đo được trên mọi thiết bị.

### 19.2. Nhánh A — Ghi âm bằng microphone Bluetooth

Nhân viên A trên Android A1 chọn “Ghi âm”. Ở `T0`, `RECORD_AUDIO` đã granted; AudioManager liệt kê **built-in mic** và **Bluetooth HFP mic**. User chọn Bluetooth mic, `setPreferredDevice` trả `true`, nhưng khi recorder bắt đầu, `routedDevice` vẫn là built-in mic.

Sau **42 giây**, Bluetooth tai nghe mất kết nối. Ở lượt kiểm thử khác **độc lập** trên iPhone I1, AVAudioSession phát `routeChangeNotification` báo routing thay đổi trong khi ghi.

Câu hỏi:

1. App có được hiển thị “Đang thu bằng mic Bluetooth” chỉ vì `setPreferredDevice` trả true?
2. Cần đọc Android API nào để biết input thực và iOS API nào để xác nhận route?
3. Khi route đổi sau 42 giây, với bằng chứng nhạy cảm nên xử lý thế nào?
4. Đổi route có đồng nghĩa microphone permission bị thu hồi không?
5. Nếu audio buffers vẫn có bytes nhưng tất cả mẫu gần như silence, có thể báo “Đã thu lời nói đầy đủ” không?
6. Nếu user hủy, có nên tạo outbox upload và giữ file staging như accepted attachment không?

### 19.3. Nhánh B — Video có tiếng nhưng bị từ chối microphone

Trên Android A2, user có **CAMERA** permission nhưng từ chối **RECORD_AUDIO**. Công việc của nhóm cho phép **video không tiếng** khi người dùng chủ động xác nhận; tuy nhiên một loại biên bản khác bắt buộc video **có tiếng**.

Câu hỏi:

1. Với công việc **cho phép** silent video, app nên hỏi gì trước khi bắt đầu?
2. Với công việc **bắt buộc có tiếng**, có được gọi `withAudioEnabled()` với quyền mic bị deny để “thử vận may” không?
3. Máy A2 chỉ có camera trước: làm sao tránh crash khi dùng `DEFAULT_BACK_CAMERA`?
4. Nếu file MP4 sau finalize không có audio track, metadata/business validation cần phản ánh điều gì?
5. Nếu user từ chối camera thì có phương án nào khác mà không xin quyền toàn bộ media library?

### 19.4. Nhánh C — Bài toán định lượng dung lượng

Nhân viên muốn lưu:

- **Một ghi chú PCM** mono, 48.000 mẫu/s, 16 bit/mẫu, dài **90 giây**.
- **Một ghi chú AAC** bitrate danh nghĩa 64.000 bits/s, dài **90 giây**.
- **Một video** có video bitrate 4.000.000 bits/s, audio bitrate 128.000 bits/s, dài **120 giây**.

**Bỏ qua container/header/metadata và sai lệch VBR** khi tính số liệu lý thuyết. Dùng **MB thập phân và MiB nhị phân** đúng đơn vị.

Yêu cầu:

1. Tính bytes và MiB của PCM 90 giây.
2. Tính bytes và MiB của AAC 90 giây.
3. Tính bytes và MiB tổng video + audio 120 giây.
4. Tệp video lý thuyết **có vừa giới hạn 50 MiB không**?
5. Nếu giữ bitrate danh nghĩa 4,128 Mbit/s, thời lượng tối đa lý thuyết là bao nhiêu giây trước khi đạt đúng 50 MiB? (Có thể làm tròn **xuống** giây nguyên.)
6. Trong ứng dụng thật, vì sao nên có **safety margin** dù phép tính cho kết quả vừa khít?

### 19.5. Nhánh D — Stop, Finalize và DB commit

Một video quay đúng **35 giây**. User bấm Dừng tại `T1`, CameraX chuyển sang `VideoRecordEvent.Finalize` sau đó. Xét **ba tình huống độc lập**:

| Trường hợp | Kết quả pipeline | Câu hỏi |
|---|---|---|
| D1 | `Finalize.hasError() == true` | Được báo SavedLocally không? |
| D2 | Finalize thành công, file playable, nhưng DB insert media+outbox rollback | File phải xử lý thế nào? UI ra sao? |
| D3 | Finalize thành công, file đã vào persistent accepted storage, DB+outbox commit thành công, nhưng HTTP upload timeout | Trạng thái đúng là gì? |

Câu hỏi thêm: Nếu file staging của D1 có kích thước **10 MiB** nhưng không mở được, app có được gắn vào phiếu vì “nó có bytes” không? Nếu process bị kill ở giữa finalize và DB commit, lần mở sau cần reconcile **orphan file** như thế nào?

### 19.6. Nhánh E — Camera/microphone bị ngắt giữa phiên

Ở một lần kiểm thử Android A1, người dùng xoay màn khi `Recording`. Trong một lần kiểm thử iPhone I1 khác, có cuộc gọi đến làm `AVAudioSession.interruptionNotification` phát **began**; sau đó có event **ended**.

Yêu cầu:

1. Android Activity recreation có được tự tạo recorder mới và bắt đầu ghi lần hai không?
2. iOS khi `.ended` có được auto resume mọi recorder mà không kiểm tra không?
3. Nếu microphone mới khác route cũ, metadata và UI cần thể hiện gì?
4. Nếu recorder không hỗ trợ resume an toàn, phương án nào giúp giữ đoạn đã finalize?
5. Nếu app bị force-kill giữa một MP4 chưa finalize, có được hứa sẽ recover hoàn toàn không?

### 19.7. Nhánh F — Đổi tài khoản và dữ liệu offline

Nhân viên A đã quay video, finalize, đính vào phiếu KK-2084 và DB/outbox commit. Upload chưa diễn ra do offline. Sau đó user đăng xuất A, đăng nhập B trên cùng điện thoại. Một callback finalize **cũ** của một phiên khác thuộc A đến muộn khi B đang mở màn phiếu của B.

Yêu cầu:

1. Media file của A có được dùng làm thumbnail/attachment trong màn B không?
2. Worker B có được gửi outbox A bằng access token B không?
3. Callback finalize cũ của A có được ghi metadata dưới form/account B không?
4. Khi clear thumbnail cache, video original của A có được tự xóa không?
5. Nếu B được OS cho phép microphone, B có tự được quyền xem video đã ghi của A không?

### 19.8. Sản phẩm cần nộp

Người học xây một thiết kế ngắn nhưng kiểm chứng được:

1. Máy trạng thái capture với **Idle, PermissionChecking, Preparing, Recording, Interrupted, Finalizing, Staged, SavedLocally, Failed**.
2. Sơ đồ sở hữu **Android Activity/CameraX** và **iOS AVAudioSession/AVCaptureSession** theo lifecycle.
3. Mô hình **AudioInputPreference + ActualRoute + RouteChange** cho Bluetooth/USB/mic máy.
4. Quy tắc rõ khi video **không có tiếng** và khi video có tiếng là bắt buộc.
5. Storage contract gồm **staging, accepted, DB metadata, outbox**, và recovery sau crash.
6. Công thức bitrates, MB/MiB, video quota và safety margin.
7. UI cho permission denied, input device lost, Finalizing, SavedLocally, PendingUpload.
8. **Ba unit tests, ba integration tests và tám device/UI tests**, trong đó có camera trước-only, Bluetooth rút giữa phiên, cuộc gọi đến, crash khi finalize và account switch.

## 20. Gợi ý tự đối chiếu bài thực hành

### 20.1. Đáp án nhánh A — actual input route

**Không được** nói đang thu bằng Bluetooth chỉ vì `setPreferredDevice` trả `true`; API này xác nhận preference được chấp nhận, không chứng minh route thực tế. Android phải kiểm tra **`AudioRecord.routedDevice`** (nếu đang dùng AudioRecord) và routing callbacks phù hợp; iOS đọc **`AVAudioSession.currentRoute.inputs`** sau khi session active.

Khi headset rút ở giây 42:

- Nếu bằng chứng đòi tính toàn vẹn nguồn, **pause/stop/finalize đoạn 1** rồi hỏi user có muốn tạo đoạn 2 bằng mic máy không.
- Nếu ứng dụng cho phép tự chuyển route, phải **thông báo** và ghi metadata hữu ích khi có thay đổi; không được lặng lẽ nói “vẫn Bluetooth”.
- Không suy route change là permission denial; đó có thể là thiết bị rút, OS đổi mode hoặc microphone input bị lỗi.
- PCM có bytes không bảo đảm lời nói có nội dung; cần kiểm tra level/playback nếu nghiệp vụ yêu cầu.
- User hủy không tự tạo media accepted/outbox; staging được dọn theo capture ID và recovery policy.

### 20.2. Đáp án nhánh B — video không tiếng

- Nếu nghiệp vụ chấp nhận silent video, thông báo **“Microphone chưa được cấp; bạn có muốn quay video không tiếng?”** và chỉ bắt đầu sau user xác nhận.
- Nếu bắt buộc có tiếng, **không gọi `withAudioEnabled()` khi chưa có `RECORD_AUDIO`**; đề nghị cấp quyền hoặc chọn giải pháp nghiệp vụ hợp lệ.
- Với A2 front-only, trước khi bind hãy xác minh camera selectors/capabilities và dùng `DEFAULT_FRONT_CAMERA` nếu hỗ trợ, không hard-code rear.
- Metadata sau finalize phải nói `hasAudio=false`; backend không được coi clip đó là video có tiếng.
- Nếu camera bị deny, có thể dùng system picker chọn video/ảnh có sẵn nếu nghiệp vụ chấp nhận mà không xin quyền đọc toàn bộ thư viện.

### 20.3. Đáp án nhánh C — từng phép tính

```text
PCM:
    sampleRate = 48.000 mẫu/s
    channels = 1
    bits/sample = 16 -> 2 bytes/sample
    duration = 90 s
    bytes = 48.000 * 1 * 2 * 90
          = 8.640.000 bytes
    MiB = 8.640.000 / 1.048.576
        ≈ 8,24 MiB

AAC (bitrate danh nghĩa):
    bytes = (64.000 bits/s * 90 s) / 8
          = 720.000 bytes
    MiB = 720.000 / 1.048.576
        ≈ 0,687 MiB

Video + audio:
    bitrate = 4.000.000 + 128.000
            = 4.128.000 bits/s
    bytes = 4.128.000 * 120 / 8
          = 61.920.000 bytes
    MiB = 61.920.000 / 1.048.576
        ≈ 59,05 MiB

50 MiB = 50 * 1.048.576
       = 52.428.800 bytes

61.920.000 > 52.428.800
    -> Video 120 s VƯỢT giới hạn 50 MiB.
```

Giới hạn thời lượng lý thuyết với bitrate danh nghĩa giữ nguyên:

$$
\text{maxSeconds}
= \frac{52{,}428{,}800\ \text{bytes} \times 8}
        {4{,}128{,}000\ \text{bits/s}}
\approx 101.61\ \text{s}
$$

Làm tròn **xuống**: **101 giây** theo phép tính lý thuyết. Đây **không phải giới hạn production an toàn**: container overhead, thay đổi VBR, codec metadata, bitrate fluctuation, staging, disk journal và filesystem có thể làm tệp vượt quota trước đó. Thực tế nên đặt duration thấp hơn, theo dõi bytes đã ghi nếu API cho phép và có **disk safety margin**.

### 20.4. Đáp án nhánh D — local và remote tách biệt

| Nhánh | Trạng thái UI đúng | Tài nguyên xử lý |
|---|---|---|
| **D1:** Finalize lỗi | **Chưa lưu được video**; có thể yêu cầu ghi lại | Staging 10 MiB vẫn không tự là valid; chỉ recover nếu kiểm tra được |
| **D2:** File playable nhưng DB transaction rollback | **Chưa đính video thành công**; thông báo thử lại/khôi phục | Accepted orphan/recovery inventory, không tự gắn vào phiếu khác |
| **D3:** File + DB/outbox commit; upload timeout | **Đã lưu trên thiết bị — Chờ đồng bộ** | Giữ file và operation ID để retry/reconcile |

Nếu process bị kill sau move file nhưng trước DB commit, bước startup reconciliation cần tìm **unreferenced file**, phân biệt file còn đang thuộc một transaction đang recover với tệp cũ, rồi khôi phục/cảnh báo/dọn theo policy. Không tự coi mọi file có phần mở rộng .mp4 là media hợp lệ.

### 20.5. Đáp án nhánh E — lifecycle và interruption

Android rotation **không** được kích hoạt bản ghi mới; capture owner sống qua UI recreation theo kiến trúc phù hợp hoặc phiên được dừng an toàn theo lifecycle. Trên iOS, event `.ended` chỉ báo interruption đã kết thúc: phải **xác minh lại session, actual mic route, recorder state và quyền**, rồi mới resume nếu được hỗ trợ/chấp thuận. Không tự nối clip khi timestamp không tin cậy.

Nếu không thể resume, **finalize đoạn trước** và tạo một clip mới khi user chọn tiếp tục. Với process death giữa MP4 chưa finalize, không hứa file luôn recover được; có thể có partial không playable.

### 20.6. Đáp án nhánh F — account isolation

Media thuộc account A **không được hiển thị cho B** trừ khi backend/contract thực sự cho phép chia sẻ và kiểm tra quyền. Upload worker phải gửi bằng credential **đúng account A**, không dùng B. Late callback phải có `captureID`, `formLocalID` và `sessionGeneration` để không gắn vào phiếu khác. Clear cache preview **không xóa original**, và OS microphone permission cấp cho app **không tự trao quyền backend xem media của A cho B**.

### 20.7. Ví dụ các phép thử cần nộp

**Unit tests:**

1. `StopRequested` → `Finalizing`, không chuyển `SavedLocally` trước DB commit.
2. Audio/video size calculator với PCM 90 s và video 120 s/50 MiB; kiểm tra bytes theo công thức.
3. Input route reducer khi preferred Bluetooth nhưng actual built-in, không báo Bluetooth đã được dùng.

**Integration tests:**

1. Finalize thành công nhưng DB insert media/outbox rollback: không báo đã lưu, recovery orphan.
2. Upload ACK bị mất: retry cùng operationID và không tạo duplicate logical media.
3. Session account A logout trong khi finalize callback còn chờ, account B login: không ghi metadata vào B.

**Device/UI tests:**

1. Android permission denied; fallback nhập chữ và không auto request lại.
2. Android CameraX camera trước-only; không crash vì không có camera sau.
3. Android Bluetooth/USB microphone rút giữa ghi; route/finalize đúng policy.
4. Android Activity recreation; không tạo hai phiên recorder.
5. iOS AVAudioSession bị cuộc gọi interruption; không auto resume sai.
6. iOS camera recording file delegate finalize và playback/audio track.
7. Process death/storage full: partial không tự là SavedLocally.
8. VoiceOver/TalkBack/font lớn: nút Dừng/Hủy và trạng thái Finalizing đọc được.

## 21. Những sai lầm triển khai thường gặp

| Anti-pattern | Rủi ro | Cách thay thế |
|---|---|---|
| Xin CAMERA/RECORD_AUDIO ngay onboarding dù chỉ xem phiếu | Làm phiền, tăng từ chối quyền | Xin ngay lúc user chọn capture |
| Coi camera permission bao gồm mic permission | Video mất audio hoặc lỗi runtime | Check từng quyền độc lập |
| Đưa `hasMicPermission=true` vào preferences và tin mãi | Bỏ qua quyền bị thu hồi/OS privacy toggle | Re-query OS khi foreground và trước use |
| Dùng `isRecording=true` ngay lúc user click | Timer báo sai khi prepare/start fail | Đợi API Start/record() success |
| Một enum `ERROR` cho mọi tình huống | UX chẩn đoán sai permission/storage/route | Typed errors theo lớp |
| Dùng MediaRecorder mà không gọi `release` | Giữ mic/encoder resource | Lifecycle owner + finally cleanup |
| Gọi MediaRecorder.stop sau bản ghi quá ngắn rồi bỏ qua exception | Tệp rỗng/hỏng được coi valid | Catch failure, validate/finalize |
| Ghi raw PCM vào file .m4a | File không có container/codec đúng | Encode/mux hoặc dùng WAV đúng |
| Chạy vòng `AudioRecord.read` trên main | UI treo/ANR | I/O worker + bounded buffer |
| Tích trữ toàn bộ PCM trong RAM | OOM, drop frames | Streaming writes/queues có giới hạn |
| Tin `setPreferredDevice=true` nghĩa mic đã đổi | Bản ghi dùng mic khác | Kiểm tra `routedDevice`/currentRoute |
| Tin output Bluetooth A2DP là input HFP | Không có tiếng hoặc route sai | Liệt kê actual inputs |
| Bỏ qua USB/Bluetooth device change callbacks | Session mất nguồn giữa chừng | Re-query route + failover policy |
| Tự chuyển mic giữa bản ghi bằng chứng mà không báo | Thiếu tính toàn vẹn/audit | Thông báo, có thể chia segments |
| Bắt user cắm Bluetooth lại để xin RECORD_AUDIO | Nhầm lỗi thiết bị với lỗi quyền | Phân biệt permission vs route |
| Hard-code camera sau trên mọi tablet | Crash khi rear camera không có | Check selector/camera discovery |
| Hard-code HD/4K/60fps cho mọi thiết bị | Không bind được/overheat/storage full | Supported qualities + fallback |
| Video có tiếng nhưng không xin microphone | Recorder không có audio track | Xin quyền riêng hoặc explicit silent mode |
| Coi `Recording.stop()` là finalize | Upload file đang ghi/hỏng | Đợi `VideoRecordEvent.Finalize` |
| Coi file tồn tại/lớn hơn 0 là playable | MP4 chưa đóng metadata | Probe media track/duration/decoder |
| Đổi extension WAV thành MP4 | Không hề encode/chuyển định dạng | Dùng encoder/muxer hợp lệ |
| SwiftUI `body` tạo `AVCaptureSession` và start | Nhiều session do re-render | Model owner, user intent, session queue |
| iOS `AVAudioSession` active là mic permission granted | Permission/route bị nhầm | Authorization checks riêng |
| `AVAudioSession` interruption ended → auto record | Có thể sai user intent/route | Re-query và resume có điều kiện |
| `AVCaptureSession.startRunning()` trên main | Khóa UI | Serial session queue |
| Thay camera input giữa ghi mà không có state policy | Video hỏng/timestamps sai | Stop/segment/rebind an toàn |
| Bắt recorder tiếp tục quay nền qua WorkManager | Sai OS permission/background policy | Capture foreground; background upload riêng |
| Lưu original chưa upload vào cacheDir/Caches | OS có thể xóa mất bằng chứng | App-private persistent storage |
| Ghi metadata Ready trước khi finalize | DB có record trỏ tệp hỏng | Finalize → validate → DB commit |
| Nghĩ file move và DB update cùng transaction | Orphan/missing file khi crash | Staging + reconciliation |
| User hủy mà vẫn tạo outbox | Upload ngoài ý muốn | Cancellation state rõ |
| Upload retry sinh mediaID/operationID mới | Duplicate asset trên backend | Stable ID + idempotency/reconciliation |
| Upload timeout → báo “Không ghi được video” | Làm user nghĩ mất bản ghi | Đã lưu local / Chưa đồng bộ |
| Dọn thumbnail bằng cách xóa toàn bộ media root | Mất original | Tách cache và accepted |
| Không giới hạn bitrate/thời lượng | Hết dung lượng khi đang quay | Storage budget/safety margin |
| Camera trước preview đúng nhưng file bị mirror/rotate sai | Bằng chứng méo/sai hướng | Validate playback orientation |
| Mic route một tài khoản, file thuộc tài khoản khác | Rò dữ liệu | Capture owner + account generation |
| Log URL/đường dẫn có PII hoặc raw audio | Rò riêng tư | Redacted telemetry |
| Chỉ test trên emulator/simulator | Bỏ lỡ mic/USB/Bluetooth/thermal thực | Ma trận thiết bị thật |

## 22. Checklist phát hành ghi âm/ghi hình và thiết bị đầu vào

1. **Phạm vi tính năng rõ:** voice note, evidence video, PCM processing hay background audio?
2. **Nguồn input có thể thiếu:** built-in/USB/Bluetooth/remote camera được phát hiện theo OS API, có fallback.
3. **Xin quyền đúng lúc:** camera và mic được hỏi riêng; không xin quá mức trước khi user chọn.
4. **Microphone route thực được xác minh:** preferred != actual.
5. **Privacy controls được tôn trọng:** mic mute/toggle, session interruption và denied/restricted có đường khôi phục.
6. **Một owner/một phiên:** tránh start/stop cạnh tranh hoặc duplicate recording sau UI recreation.
7. **Recording state xác thực:** event/API thực trước khi timer báo ghi.
8. **Audio/video codec hợp lệ:** không nhầm container với codec, không đổi extension giả.
9. **Cấu hình có fallback:** sample rate, audio channels, quality, resolution/fps theo thiết bị.
10. **PCM buffer có giới hạn:** không giữ vô hạn trong RAM, không block main thread.
11. **Audio route change được quan sát:** mic dây/Bluetooth/USB thay đổi giữa phiên có policy.
12. **Camera switch được kiểm soát:** không làm hỏng video đang quay.
13. **Quy tắc video không tiếng rõ:** cần sự đồng ý và metadata khi mic bị deny.
14. **Interruption/call được xử lý:** không auto resume sai sau khi OS trả quyền.
15. **Background behavior đúng OS:** không dùng worker upload để khởi động thu lén ở background.
16. **Stop != Saved:** chờ Finalize/delegate completion và validation.
17. **Có kiểm tra media file:** duration, bytes, codec/tracks, playback khi nghiệp vụ cần.
18. **Staging không bị lẫn accepted:** file partial không tự xuất hiện như bằng chứng hợp lệ.
19. **Đặt file đúng vùng lưu:** original dùng persistent app storage, cache chỉ cho derivative.
20. **DB/file recovery:** xử lý crash giữa file move và transaction commit.
21. **Original không bị eviction:** xóa cache không xóa video/voice note chưa upload.
22. **Outbox cùng metadata:** chỉ enqueue upload khi media đã bền vững và được user chấp nhận.
23. **Idempotency:** retry cùng operation/payload khi ACK mất, không duplicate server asset.
24. **Account scope:** file, thumbnail, worker, in-flight callback không rò A sang B.
25. **Quyền nghiệp vụ riêng:** camera/mic OS granted không thay backend authorization.
26. **Bảo vệ riêng tư:** giới hạn purpose, consent, encryption/protection, retention/deletion và logs.
27. **Quota/safety margin:** kiểm tra storage budget trước capture và trong long recording.
28. **Bitrate đơn vị chính xác:** bits/s khác bytes/s; MB khác MiB.
29. **Chất lượng thực được đo:** track audio có nội dung, rotation, dropped frames, latency và replay.
30. **Accessibility:** status bằng chữ, nút Stop/Hủy lớn, không announce timer mỗi giây.
31. **Unit tests:** trạng thái Finalizing, phép tính bitrate, preferred vs actual input.
32. **Integration tests:** finalize/metadata/outbox rollback và crash recovery.
33. **Hardware tests:** Bluetooth HFP, mic tích hợp, USB audio, front-only camera, route interruptions.
34. **Lifecycle tests:** Android rotation/background, iOS scene/interruption, process death và account switch.
35. **Target SDK review:** Android camera/audio/FGS policies, CameraX versions, iOS AVFoundation deprecations và store privacy disclosures được xác minh với bản phát hành hiện tại.

### 22.1. Tham khảo nền tảng để đối chiếu khi triển khai

| Chủ đề | Nguồn API/tài liệu chính thức |
|---|---|
| Android permission/audio recording | Android Developers — `MediaRecorder`, `AudioRecord`, `RECORD_AUDIO` |
| Android input device routing | Android Developers — `AudioManager`, `AudioDeviceInfo`, `AudioRouting` |
| Android CameraX video | Android Developers — `androidx.camera.video.Recorder`, `VideoCapture`, `VideoRecordEvent` |
| Android advanced capture | Android Developers — Camera2, `MediaCodec`, `MediaMuxer`, foreground service/while-in-use restrictions |
| iOS audio session | Apple Developer — `AVAudioSession`, `AVAudioApplication`, audio route/interruption |
| iOS recorded audio | Apple Developer — `AVAudioRecorder`, `AVAudioEngine` |
| iOS video capture | Apple Developer — `AVCaptureSession`, `AVCaptureMovieFileOutput`, `AVAssetWriter` |
| iOS media permissions | Apple Developer — `AVCaptureDevice.authorizationStatus(for:)`, `NSMicrophoneUsageDescription`, `NSCameraUsageDescription` |
| Lưu media | Android MediaStore/scoped storage; Apple FileManager/PhotoKit, sandbox/data protection |
| Phân phối và riêng tư | Google Play Developer policies, Apple App Review Guidelines và khai báo privacy/data use |

Danh sách này nhằm hướng dẫn **xác minh API trên phiên bản SDK của dự án**, không phải chứng nhận mọi tên option/codec/FGS policy bất biến theo thời gian. Tại bước triển khai, đội ngũ cần kiểm tra **minSdk/targetSdk, AndroidX Camera version, iOS deployment target, model camera/audio và chính sách cửa hàng ứng dụng đang có hiệu lực**.

## 23. Kết luận

Ghi âm, ghi hình trên Android và iOS đòi hỏi nhiều hơn một nút Record. **Permission**, **nguồn input thật**, **audio route**, **capture session**, **encoder/container**, **finalization**, **tệp lưu bền vững** và **đồng bộ backend** là những trạng thái khác nhau, có thể thất bại độc lập. Android cung cấp `MediaRecorder`, `AudioRecord` và CameraX; iOS dùng `AVAudioSession`, `AVAudioRecorder`, `AVCaptureSession` và các API AVFoundation phù hợp. Bluetooth/USB microphone hoặc camera ngoài cần **feature detection và kiểm tra route thực tế**, không thể suy từ việc thiết bị vừa kết nối.

Với ứng dụng offline-first, một tệp vừa xuất hiện trên đĩa **chưa chắc là media hợp lệ**; chỉ sau khi **finalize, validate, commit metadata và outbox** mới được báo **“Đã lưu trên thiết bị”**. Trong khi chờ upload, user có thể tiếp tục công việc và biết rõ bản ghi còn ở máy. Khi có cuộc gọi, thiết bị bị rút, quyền bị thu hồi, thiếu dung lượng hoặc process death, UI phải phân loại đúng lỗi và không âm thầm xóa bằng chứng đã lưu.

**Điểm cần nhớ:** **Chọn đúng input không đồng nghĩa đã thu đúng tín hiệu; ghi được bytes không đồng nghĩa tệp đã hoàn tất; và tệp đã lưu trên máy không đồng nghĩa đã đồng bộ với server.** Hãy thiết kế vòng đời và phép kiểm tra cho từng ranh giới, kiểm thử trên thiết bị thật và luôn tôn trọng quyền riêng tư của người dùng.







