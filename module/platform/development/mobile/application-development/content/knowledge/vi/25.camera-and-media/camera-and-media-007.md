# Audio focus, audio session và gián đoạn từ hệ thống

Người dùng mở **FieldNotes**, ứng dụng ghi chú kiểm tra hiện trường. Họ nghe lại một ghi chú giọng nói **N-102**, đang phát ở giây 00:18 thì có cuộc gọi đến. Sau cuộc gọi, tai nghe Bluetooth mất kết nối; trong lúc đó họ mở camera để quay một video ngắn đính kèm biên bản. Nếu ứng dụng vẫn phát âm thanh qua loa sau khi rút tai nghe, tự thu microphone trong lúc gọi, hoặc tự đánh dấu file ghi âm bị gián đoạn là hoàn chỉnh, trải nghiệm không chỉ khó chịu mà còn có thể làm lộ nội dung và mất dữ liệu.

Để kiểm soát những tình huống này, Android dùng cơ chế **audio focus** phối hợp giữa các ứng dụng phát âm thanh; iOS dùng **AVAudioSession** để khai báo loại hoạt động, điều phối audio routing và nhận các sự kiện interruption. Hai khái niệm có vùng giao nhau nhưng **không phải các API tương đương một-một**:

- **Audio focus** trên Android chủ yếu thương lượng việc **phát ra âm thanh** giữa các ứng dụng. Yêu cầu được chấp nhận không bảo đảm microphone đã được cấp, không giữ độc quyền thiết bị âm thanh và không ngăn hệ thống ngắt cuộc gọi.
- **AVAudioSession** trên iOS đặt **category, mode, options và active state** cho hoạt động phát/thu trong process; hệ điều hành quyết định trộn/ngắt các session, thay đường âm thanh và phát thông báo vòng đời.
- **Audio recording/capture** còn có các vấn đề riêng: quyền microphone, cạnh tranh nguồn thu, Android capture policy, hardware route, trạng thái encoder, file staging và cam kết “đã lưu”.
- **Interruption** là sự kiện hệ thống ảnh hưởng phiên phát/thu (cuộc gọi, Siri, cuộc họp, app khác, route/device thay đổi). Nó không tự đồng nghĩa user đã nhấn **Pause**, **Stop** hoặc **Save**.

Bài thuộc chương **Camera và đa phương tiện** trong module **MOBILE_APPLICATION_DEVELOPMENT** — thiết kế, kiểm thử và phát hành ứng dụng di động bằng SDK native Android/iOS, xử lý vòng đời, quyền truy cập, lưu trữ ngoại tuyến, tác vụ nền và lựa chọn giải pháp đa nền tảng. Ví dụ xuyên suốt dùng ứng dụng giả định **FieldNotes** có tính năng **nghe ghi chú âm thanh, thu giọng nói, quay video có tiếng, lưu offline và đồng bộ file đính kèm**.

> **Điều kiện phiên bản:** ví dụ và chính sách cần so với minSdk, targetSdk, dependency AndroidX/Media3, deployment target iOS và Xcode SDK thực tế. Android 15/API 35 đưa ra yêu cầu foreground liên quan request audio focus cho app target API 35 trở lên. Tài liệu Apple hiện hành mô tả nhóm thông báo **audio-session activation lifecycle mới trên iOS 27 trở lên**; các app còn hỗ trợ iOS 26 trở xuống dùng đường interruption notification cũ. Mã trong bài có chỗ là **khung minh họa tích hợp**, không thay chứng nhận build/test/hardware và không hứa cùng hành vi trên mọi OEM, tai nghe hoặc thiết bị.

## 1. Mục tiêu học tập

Sau bài, người học có thể:

1. Phân biệt **audio focus**, **audio session**, **capture permission**, **audio route**, **player state** và **business recording state**.
2. Giải thích các mức Android **AUDIOFOCUS_GAIN**, **GAIN_TRANSIENT**, **GAIN_TRANSIENT_MAY_DUCK**, **GAIN_TRANSIENT_EXCLUSIVE** và các kết quả granted/delayed/failed.
3. Xử lý **AUDIOFOCUS_LOSS**, **LOSS_TRANSIENT**, **LOSS_TRANSIENT_CAN_DUCK** và **GAIN** mà không tự bật phát lại ngoài ý người dùng.
4. Cấu hình **AudioAttributes**, **AudioFocusRequest** và owner của playback; biết khi nào Media3 quản lý audio focus thay app.
5. Phân biệt audio focus với quyền/ưu tiên **microphone capture**, camera recording và chính sách recording foreground trên Android.
6. Cấu hình iOS **AVAudioSession Category/Mode/Options**, kích hoạt và giải phóng session theo nhu cầu thật.
7. Phản ứng đúng với **iOS interruption, iOS 27 activation/resumption notifications, route changes, media services reset** và không để lộ tiếng qua loa.
8. Bảo vệ file ghi âm/video khi OS ngắt giữa chừng, bằng state machine, staging, finalize/validation và recovery.
9. Thiết kế quyền microphone, background modes, notification, offline outbox và data privacy không phụ thuộc UI vẫn mở.
10. Xây được test matrix với các tình huống cuộc gọi, Siri, Bluetooth, headphone unplug, denied focus, app background, kill process và permission revoked.
11. Xác định ranh giới logic dùng chung và adapter native Android/iOS khi chọn framework đa nền tảng.
12. Giải bài thực hành FieldNotes về lựa chọn resume, lưu bản ghi một phần và kiểm tra an toàn.

## 2. Bức tranh tổng quan: sáu lớp không được đánh đồng

| Lớp | Android | iOS | Nhiệm vụ |
|---|---|---|---|
| **Business state** | Repository, local DB, outbox | Repository, Core Data/SQLite, outbox | Ghi chú/attachment thật, đã lưu hay đang chờ sync |
| **Playback state** | Media3 Player/ExoPlayer, MediaSession | AVPlayer/AVAudioPlayer | Play/pause/seek/position, user intent |
| **Audio coordination** | AudioManager audio focus | AVAudioSession category/mode/options/active | Nhường, trộn hoặc ưu tiên hoạt động âm thanh |
| **Capture state** | MediaRecorder/AudioRecord/CameraX/Camera2 | AVAudioRecorder/AVAudioEngine/AVCaptureSession | Thu mẫu/encode/file theo khả năng và quyền |
| **Device route** | AudioDeviceCallback, becoming noisy | AVAudioSession routeChangeNotification | Speaker/headphones/Bluetooth/USB/input changes |
| **Lifecycle & OS** | Activity, media session, foreground service, mic restrictions | Scene/app lifecycle, audio background mode, interruption notifications | Khi nào process và I/O được phép hoạt động |

Một phản hồi **focus granted** không làm một file ghi âm được commit; một **AVAudioSession đang active** không chứng minh audio player đang phát; một màn hình có biểu tượng **recording** không đồng nghĩa encoder đã nhận được mẫu âm thanh.

### 2.1. Chuỗi sự kiện giả định

~~~text
T0  Người dùng nhấn Play N-102.
T1  Audio owner xin focus / kích hoạt audio session.
T2  Hệ điều hành cấp hoạt động phù hợp, player bắt đầu.

T3  Có cuộc gọi đến hoặc Siri nhận lệnh.
T4  Player/recorder bị ngắt: lưu user intent và trạng thái thật.
T5  User nhấn Pause trong thời gian bị ngắt (nếu UI cho phép).
T6  Cuộc gọi kết thúc.
T7  Hệ thống có thể gợi ý resume hoặc cấp lại focus.
T8  App kiểm user intent + session + nguồn audio rồi mới quyết định.

T9  Tai nghe rời khỏi thiết bị.
T10 App không tự phát nội dung riêng tư qua loa ngoài.

T11 Người dùng quay video có tiếng.
T12 Mic capture có permission, session/route và recording state riêng.
~~~

**Không rút gọn thành “mất focus thì pause; gain thì luôn play”.** Quyết định resume phải tính đến việc user có nhấn Stop/Pause hay điều hướng sang nội dung khác trong thời gian bị ngắt.

### 2.2. Sơ đồ trách nhiệm

~~~mermaid
flowchart TD
    USER["Tác vụ người dùng Play/Record/Stop"] --> OWNER["AudioInteractionCoordinator"]
    OWNER --> STATE["State machine: user intent + actual engine state"]
    OWNER --> NATIVE["Android AudioFocus / iOS AudioSession adapter"]
    NATIVE --> OS["OS policy: call, Siri, route, lock, media reset"]
    OS --> EVENT["Focus/Interruption/Route events"]
    EVENT --> OWNER
    STATE --> PLAYER["Player / Recorder / Camera capture"]
    PLAYER --> REPO["Repository: file staging + metadata + outbox"]
    REPO --> DB["Local DB + media storage"]
    REPO --> SYNC["Scheduler + server ACK"]
    STATE --> UI["Visible, accessible UI status"]
~~~

**Một owner** điều phối engine state, OS callbacks và user intent. UI có thể rời màn hình; dữ liệu đã commit vào DB không được xóa chỉ vì một focus callback hoặc app background.

## 3. Trước khi viết code: xác định loại âm thanh và quyền riêng tư

FieldNotes có ba hoạt động:

| Hoạt động | Mục tiêu | Quyết định trọng tâm |
|---|---|---|
| Nghe lại N-102 | Phát **lời nói** | Focus/AudioSession phù hợp speech; thường **pause thay vì duck** khi nội dung khó nghe |
| Ghi giọng nói cho N-103 | Thu microphone khi user chọn | Microphone permission + capture priority + interruption-safe file; không hứa focus là quyền mic |
| Quay video có tiếng V-104 | Camera + microphone + encoder | Hai quyền/capabilities, chọn mic/input, route, đoạn quay không hoàn chỉnh khi bị ngắt |

### 3.1. Chỉ định source of truth

~~~text
Playback:
  noteId, requestedByUser, positionMs, wasPausedBySystem,
  lastUserIntent, focusRequestGeneration.

Recording:
  recordingId, noteId, startedByUser, startedAt,
  tempFilePath, segmentStatus, finalizedAt,
  micAuthorized, validAudioTrack, revision.

Sync:
  attachmentId, uploadOperationId, pending/acknowledged/failed.
~~~

- **User intent** (muốn nghe/đang định thu) khác **engine state** (thật sự đang phát/capture).
- **Output route** (loa, tai nghe) khác **capture input route** (microphone thiết bị/Bluetooth).
- **File được ghi byte** khác **file media container hoàn chỉnh, phát lại được và đã commit**.
- **Upload enqueued** khác **server ACK**.
- **OS interrupted** khác **user stopped**.

### 3.2. Định nghĩa các invariants an toàn

1. **Không phát nội dung nghe riêng tư trên loa sau khi tai nghe rút** nếu chưa có lựa chọn của user.
2. **Không tự khôi phục recording microphone** khi user chưa cho phép/không còn ngữ cảnh hợp lệ sau gián đoạn.
3. **Không báo “Đã lưu ghi âm”** trước khi file được finalize/validate và metadata transaction commit.
4. **Không tạo nhiều upload operations** do callback interruption/route phát lại.
5. **Không ghi audio khi quyền microphone bị từ chối/rút**.
6. **Một focus/resumption event cũ không được bật lại một playback session mới**.
7. **Không có session/background entitlement phù hợp** thì không cố phát/thu qua giới hạn OS.
8. **Không dùng haptic/notification như xác nhận ghi âm hoàn tất** nếu repository còn lỗi.

## 4. Trạng thái phát âm thanh: hệ thống và người dùng cùng tác động

Thiết kế playback thành một state machine có **lý do dừng**, không chỉ Boolean isPlaying:

~~~text
Idle
  └─ UserPlay ─→ RequestingAudio
                   ├─ Granted → Playing
                   ├─ Delayed → WaitingForFocus
                   └─ Failed  → Blocked

Playing
  ├─ UserPause ─→ PausedByUser
  ├─ TransientLoss ─→ PausedBySystem(wasPlaying=true)
  ├─ DuckAllowed ─→ Ducking(originalVolume)
  ├─ PermanentLoss ─→ PausedBySystem(noAutoResume)
  ├─ RouteUnplug ─→ PausedForPrivacy
  └─ EndOfMedia ─→ Finished

PausedBySystem + Gain/Recommendation
  ├─ userIntent still Play + same media + route safe → Playing
  └─ user paused/stopped/switched/account changed → remain paused
~~~

### 4.1. Không dùng một biến resumeOnGain vô hạn

Nếu app mất focus khi phát N-102, rồi user bấm Pause hoặc chọn N-103, callback AUDIOFOCUS_GAIN đến muộn **không được phát lại N-102**. Có thể lưu **mediaId + generation + lastUserIntent + pauseReason** và kiểm lại trước khi resume.

### 4.2. Pause khác duck

- **Pause:** âm thanh không tiến tiếp; giữ playback position.
- **Duck:** vẫn phát nhưng giảm âm lượng, có thể làm mất thông tin ở lời nói.
- **Stop:** thường giải phóng hoặc reset tài nguyên theo player contract; không mặc định giống pause.
- **Fade:** hệ thống hoặc player chuyển âm lượng dần; không có nghĩa app được bỏ qua focus callbacks.
- **Interruption:** lý do từ OS cần xử lý theo policy; có thể kéo dài, chấm dứt hoặc không có callback kết thúc trước khi process chết.

### 4.3. Không nhầm audio focus với notification/Volume

Audio focus không phải **quyền xuất âm ở mọi volume**, không ngăn DND/Focus, không cho phép bypass silent mode, không bảo đảm tai nghe kết nối; cũng không cấp quyền RECORD_AUDIO. Media session/remote controls, system volume, notification policy và route changes là các API/trách nhiệm riêng.

## 5. Android AudioManager: các mức yêu cầu audio focus

Khi app muốn **phát** âm thanh, chọn **focus gain type** theo thời gian và ngữ cảnh. Trên Android 8/API 26 trở lên, dùng **AudioFocusRequest** cùng **AudioAttributes**; API legacy requestAudioFocus(listener, streamType, durationHint) đã deprecated từ API 26 nhưng có thể là đường tương thích nếu minSdk thấp hơn. <https://developer.android.com/media/optimize/audio-focus>

| Yêu cầu | Ý nghĩa mong muốn | Ví dụ đúng | Lưu ý |
|---|---|---|---|
| **AUDIOFOCUS_GAIN** | Phát âm thanh có độ dài không biết trước | Nghe audio note 3 phút, podcast | Nhường khi bị mất focus |
| **AUDIOFOCUS_GAIN_TRANSIENT** | Phát rất ngắn, app khác nên pause | Thông báo bằng giọng nói ngắn trong app phù hợp | Không lạm dụng cho mọi click |
| **AUDIOFOCUS_GAIN_TRANSIENT_MAY_DUCK** | Phát ngắn; app khác có thể giảm volume | Chỉ dẫn ngắn đè lên nhạc nếu phù hợp | Tính dễ nghe và privacy |
| **AUDIOFOCUS_GAIN_TRANSIENT_EXCLUSIVE** | Tạm thời, mong không bị âm khác quấy nhiễu | Một số trường hợp thu âm/nhận dạng giọng nói | Không bảo đảm độc quyền mic hay chặn mọi âm hệ thống |

### 5.1. Android focus request có ba kết quả quan trọng

| Kết quả | Hành động app |
|---|---|
| **AUDIOFOCUS_REQUEST_GRANTED** | Có thể bắt đầu play nếu user intent và tài nguyên vẫn hợp lệ |
| **AUDIOFOCUS_REQUEST_DELAYED** | Chưa phát; chờ callback gain nếu đã bật delayed-focus policy |
| **AUDIOFOCUS_REQUEST_FAILED** | Không phát; UI hiển thị trạng thái phù hợp, không loop request tức thì |

**Android 15/API 35:** khi targetSdk 35 trở lên, app chỉ được request audio focus khi là **top app hoặc đang chạy foreground service**; nếu không đáp ứng, có thể nhận **FAILED**. Quy định này phải được kiểm ở **build target thực**, không suy từ targetSdk cũ. Không “lách” bằng cách mở foreground service giả chỉ để xin focus.

### 5.2. AudioAttributes phải khớp nội dung

~~~text
USAGE_MEDIA + CONTENT_TYPE_MUSIC:
  video/music playback.

USAGE_MEDIA + CONTENT_TYPE_SPEECH:
  nghe lại lời nói; duck thường khiến nội dung khó hiểu,
  nên cân nhắc pause on duck request.

USAGE_VOICE_COMMUNICATION:
  đàm thoại thời gian thực với audio routing/capture khác,
  không tự dùng cho mọi voice memo.

USAGE_ASSISTANCE_SONIFICATION:
  một số âm UI theo ngữ cảnh,
  không nên biến audio note dài thành UI beep.
~~~

**Focus request AudioAttributes** và **player AudioAttributes** nên thống nhất, tránh hệ thống suy hành vi của app khác với audio thực. Khi dùng Media3 có tính năng quản lý focus tự động, không tự request focus lần hai.

### 5.3. Android 8/12 có hệ thống duck/fade tự động

- Từ Android 8/API 26, **automatic ducking** có thể xảy ra không gửi callback tương ứng tới app giữ focus khi app khác xin MAY_DUCK; nếu đang phát **lời nói**, có thể dùng **setWillPauseWhenDucked(true)** kèm listener để chọn pause.
- Từ Android 12/API 31, OS tăng thực thi focus với các tình huống **fade-out/mute** theo điều kiện cụ thể về usage/content/focus gain; **không coi mọi LOSS callback và mọi phiên bản đều giống nhau**.
- Trên Android cũ hơn, sự phối hợp phụ thuộc ứng dụng tuân thủ callback nhiều hơn. App của bạn vẫn phải có logic pause/duck, kể cả khi OS tự điều phối một phần.

### 5.4. Một quyết định cho voice note

Nghe ghi chú N-102 có nội dung lời nói quan trọng. Khi app điều hướng phát một âm thông báo ngắn và hệ thống yêu cầu duck, **pause** thường ít làm mất thông tin hơn là giảm volume của lời nói. Khi nội dung là nhạc nền không quan trọng, **duck** có thể phù hợp. Chính sách dựa trên **ý nghĩa nội dung**, không chỉ ưu tiên “phát liên tục”.

## 6. Android: dùng AudioFocusRequest đúng owner

Đây là ví dụ cho **Android 8/API 26 trở lên** với một engine phát lời nói tự quản lý. Code tập trung vào audio focus, không triển khai MediaPlayer/ExoPlayer. Trong production, nên gắn owner vào **MediaSession/Player service** theo kiến trúc phát audio của ứng dụng, không tạo một FocusController trong mỗi lần Composable recomposition.

### 6.1. Interface player và controller

~~~kotlin
import android.media.AudioAttributes
import android.media.AudioFocusRequest
import android.media.AudioManager
import android.os.Build
import android.os.Handler
import android.os.Looper
import androidx.annotation.RequiresApi

interface SpeechPlayer {
    val isPlaying: Boolean
    val currentNoteId: String?
    fun play()
    fun pause()
}

@RequiresApi(Build.VERSION_CODES.O)
class SpeechAudioFocusController(
    private val audioManager: AudioManager,
    private val player: SpeechPlayer,
    private val onUnavailable: () -> Unit,
) {
    private var desiredNoteId: String? = null
    private var resumeWhenFocusReturns = false

    private val listener = AudioManager.OnAudioFocusChangeListener {
        change -> onFocusChange(change)
    }

    private val attributes = AudioAttributes.Builder()
        .setUsage(AudioAttributes.USAGE_MEDIA)
        .setContentType(AudioAttributes.CONTENT_TYPE_SPEECH)
        .build()

    private val request = AudioFocusRequest.Builder(
        AudioManager.AUDIOFOCUS_GAIN
    )
        .setAudioAttributes(attributes)
        .setAcceptsDelayedFocusGain(true)
        .setWillPauseWhenDucked(true)
        .setOnAudioFocusChangeListener(
            listener,
            Handler(Looper.getMainLooper())
        )
        .build()

    fun userRequestedPlay(noteId: String) {
        desiredNoteId = noteId
        resumeWhenFocusReturns = false

        when (audioManager.requestAudioFocus(request)) {
            AudioManager.AUDIOFOCUS_REQUEST_GRANTED -> {
                if (player.currentNoteId == noteId) {
                    player.play()
                }
            }

            AudioManager.AUDIOFOCUS_REQUEST_DELAYED -> {
                // Chờ callback GAIN, chưa phát âm thanh.
                resumeWhenFocusReturns = true
            }

            else -> {
                desiredNoteId = null
                onUnavailable()
            }
        }
    }

    fun userPaused() {
        desiredNoteId = null
        resumeWhenFocusReturns = false
        player.pause()
        audioManager.abandonAudioFocusRequest(request)
    }

    private fun onFocusChange(change: Int) {
        when (change) {
            AudioManager.AUDIOFOCUS_LOSS -> {
                // Mất dài hạn: không auto-resume.
                desiredNoteId = null
                resumeWhenFocusReturns = false
                player.pause()
            }

            AudioManager.AUDIOFOCUS_LOSS_TRANSIENT,
            AudioManager.AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK -> {
                // Với speech: pause thay vì duck.
                resumeWhenFocusReturns =
                    desiredNoteId != null && player.isPlaying
                player.pause()
            }

            AudioManager.AUDIOFOCUS_GAIN -> {
                val expected = desiredNoteId
                if (
                    resumeWhenFocusReturns &&
                    expected != null &&
                    player.currentNoteId == expected
                ) {
                    player.play()
                }
                resumeWhenFocusReturns = false
            }
        }
    }

    fun release() {
        desiredNoteId = null
        resumeWhenFocusReturns = false
        player.pause()
        audioManager.abandonAudioFocusRequest(request)
    }
}
~~~

**Giới hạn của ví dụ:** để tránh bỏ sót race trong sản phẩm thật, owner phải lưu thêm **request generation, session/account identity, player lifecycle** và hủy delayed request khi user đổi media. Trong mã trên, thay media khi controller còn giữ focus phải được điều phối bên ngoài; không gọi hàm userRequestedPlay với một note ID khác rồi để cùng engine phát note cũ. Nếu đã dùng **Media3 auto-focus**, không cài controller này song song.

### 6.2. Vì sao phải dùng Handler/owner?

Callback focus thay đổi không phải là một event từ màn hình; nó có thể đến **sau navigation, vào nền hoặc user bấm Stop**. Chạy logic thay đổi player trên thread/dispatcher do owner quy định, đồng bộ với user intents. Handler(Looper.getMainLooper()) trong ví dụ giúp xử lý callback trên main thread, nhưng **không biến code thành bất tử qua process death**.

### 6.3. Mất focus không đồng nghĩa xóa file hay outbox

Focus controller chỉ được pause/duck/stop playback theo policy. Nó **không được xóa**:
- ghi chú đã lưu cục bộ;
- recording file đã commit;
- outbox operation chờ sync;
- playback position đã persist có chủ ý.

Nếu audio focus bị từ chối, UI có thể báo “Không thể phát âm thanh lúc này”, giữ vị trí, cho user thử lại **khi điều kiện thay đổi**. Không tự xóa attachment vì tưởng “audio unavailable” nghĩa file hỏng.

### 6.4. Khi Android 15 không cấp focus

Với target API 35 trở lên, thử request từ một **background-only component** có thể nhận FAILED vì app không là top app hay foreground service. Chuyển playback sang **MediaSessionService**/foreground service hợp lệ nếu trải nghiệm thật cần phát trong nền và tuân thủ thông báo/foreground service policy. Không giữ một Activity ẩn hoặc dùng loop xin focus liên tục để né giới hạn OS.

## 7. Android: xử lý loss, regain, duck và delayed focus

### 7.1. Bảng callback và hành động kỳ vọng

| Callback | Tình huống điển hình | Cách xử lý |
|---|---|---|
| **AUDIOFOCUS_LOSS** | App khác lấy focus dài hạn | Pause/stop phù hợp; **không tự resume** khi không có callback gain tương lai |
| **AUDIOFOCUS_LOSS_TRANSIENT** | Cuộc gọi/cảnh báo tạm thời | Pause, nhớ vị trí và **user intent** |
| **AUDIOFOCUS_LOSS_TRANSIENT_CAN_DUCK** | Âm thanh ngắn khác cần nổi bật | Duck nhạc khi phù hợp; **pause lời nói** nếu khó hiểu |
| **AUDIOFOCUS_GAIN** | Focus được cấp lại | Khôi phục volume/phát lại **chỉ khi** vẫn đúng media và user muốn |
| **REQUEST_DELAYED** | Focus đang bị khóa | Chưa phát, theo dõi callback; user cancel phải vô hiệu request |
| **REQUEST_FAILED** | Không có focus | Không phát âm thanh, không vòng lặp request gấp |

### 7.2. Tạm dừng do system và do user là hai trạng thái khác nhau

~~~text
T0 N-102 đang Playing ở 00:18.
T1 LOSS_TRANSIENT -> PausedBySystem, remember position.
T2 User bấm Pause trong lúc cuộc gọi -> PausedByUser.
T3 GAIN -> KHÔNG tự play, vì last intent là Pause.
~~~

Nếu chỉ có Boolean wasPlayingBeforeLoss=true, app có thể phát lại trái ý user. Muốn resume đúng cần xử lý **user intent xảy ra trong thời gian interruption**.

### 7.3. Automatic ducking không luôn gọi listener

Trên Android 8+ trong những điều kiện được tài liệu mô tả, OS có thể tự giảm và phục hồi volume của app đang phát media khi app khác xin **MAY_DUCK**; callback của app đang phát có thể **không được gọi**. Nếu nguồn là **lời nói**, khai báo **CONTENT_TYPE_SPEECH** và dùng **setWillPauseWhenDucked(true)** cùng listener trong đường focus tự quản lý để ưu tiên pause. Không dùng việc “không thấy CAN_DUCK callback” làm bằng chứng không có audio interaction.

### 7.4. Chú ý volume khi tự duck

Nếu app tự chọn duck, lưu mức âm lượng **trước khi duck**, thay đổi volume của **player**, không thay đổi âm lượng toàn hệ thống. Khi regain, chỉ khôi phục nếu cùng playback session và không có lệnh điều chỉnh volume mới của user. Đừng cộng dồn duck hai lần (ví dụ 1.0 → 0.2 → 0.04) vì callback lặp, và không trả volume về 1.0 nếu user đã chọn 0.4.

### 7.5. Mẫu state transition ngăn race

~~~text
UserPlay(N-102, generation=17)
  -> FocusDelayed(gen=17)

UserSwitch(N-103, generation=18)
  -> invalidate gen=17

FocusGain(gen=17)
  -> ignored (cũ)

UserPlay(N-103, generation=18)
  -> Granted
  -> play N-103

LossTransient(gen=18)
  -> pause N-103

UserPause(gen=18)
  -> resumeAllowed=false

FocusGain(gen=18)
  -> remain paused
~~~

Một Android callback focus không mang sẵn application generation; generation là thứ **adapter/owner của bạn phải quản lý** khi phát yêu cầu và thay media.

## 8. Android: Media3/ExoPlayer và MediaSession

Nếu ứng dụng dùng **AndroidX Media3/ExoPlayer**, thường nên để player quản lý focus thông qua audio attributes configuration thay vì tự viết listener và lại để Media3 tự xin focus. Cấu hình ví dụ:

~~~kotlin
import android.content.Context
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.exoplayer.ExoPlayer

fun createVoiceNotePlayer(context: Context): ExoPlayer {
    val attributes = AudioAttributes.Builder()
        .setUsage(C.USAGE_MEDIA)
        .setContentType(C.AUDIO_CONTENT_TYPE_SPEECH)
        .build()

    return ExoPlayer.Builder(context)
        .setAudioAttributes(
            attributes,
            /* handleAudioFocus = */ true,
        )
        .build()
}
~~~

**Lưu ý:** chọn dependency Media3 phù hợp, kiểm API thực của version đang dùng. Media3 có thể quản lý focus/behaviors theo player state; **không ghép thêm SpeechAudioFocusController ở mục 6**. Nên expose playback qua **MediaSession** và trạng thái phù hợp cho notification/remote controls khi cần phát trong nền.

### 8.1. MediaSession là nơi xử lý user control

Playback transport có thể nhận lệnh Play/Pause từ **Bluetooth, tai nghe, notification, màn hình khóa hoặc thiết bị khác**. User pause từ remote control phải cập nhật **user intent**; nếu sau đó OS trả focus, app không được tự bật lại.

### 8.2. Audio becoming noisy

Trên Android, khi output route có nguy cơ đổi từ tai nghe sang loa, app phải xử lý **AudioManager.ACTION_AUDIO_BECOMING_NOISY** hoặc cơ chế được player library cung cấp. Với **ExoPlayer** có thể cấu hình handling route/noisy theo API của version; nếu tự viết player, có receiver/adapter phù hợp vòng đời:

~~~kotlin
import android.content.BroadcastReceiver
import android.content.Context
import android.content.Intent
import android.media.AudioManager

class BecomingNoisyReceiver(
    private val pauseForPrivacy: () -> Unit,
) : BroadcastReceiver() {
    override fun onReceive(
        context: Context,
        intent: Intent,
    ) {
        if (
            intent.action ==
                AudioManager.ACTION_AUDIO_BECOMING_NOISY
        ) {
            pauseForPrivacy()
        }
    }
}
~~~

Mã trên chỉ định nghĩa receiver, **chưa đăng ký/gỡ đăng ký**. Production cần quản lý đăng ký theo playback owner và OS/export flags tương ứng; không tạo nhiều receivers do rotation. Pause khi headphone unplug là biện pháp **bảo vệ riêng tư**, không chỉ chuyện âm lượng.

### 8.3. Route change không luôn có cùng ý nghĩa

Cắm thêm tai nghe có thể tiếp tục phát theo route mới; **rút tai nghe** thường nên pause để nội dung không bật loa ngoài. Kết nối Bluetooth, USB, tai nghe có microphone, speakerphone và thiết bị khác nhau có thể thay cả input lẫn output. Đừng chỉ kiểm một chuỗi tên thiết bị.

### 8.4. Audio session owner và View owner

- ViewModel/Compose screen có thể rời composition hoặc bị clear khi user chuyển màn hình.
- MediaSessionService/foreground owner có thể tiếp tục quản lý playback theo chính sách OS và UI nhu cầu.
- **Không giữ reference Activity/View trong MediaSession callback**.
- Khi user Stop và không còn playback nhu cầu, giải phóng focus, player/receiver, notification service theo contract.
- Process death làm mất player RAM; persist note ID/position khi cần và **không tự phát tiếng sau restore** nếu user chưa có ý định hợp lệ.

## 9. Android thu microphone: audio focus KHÔNG phải capture permission

FieldNotes có **Ghi âm** và **Quay video có tiếng**. Chúng yêu cầu quyền/phạm vi microphone riêng với audio focus. App xin focus để phát âm thanh không đương nhiên được gọi AudioRecord/MediaRecorder; ngược lại RECORD_AUDIO granted không bảo đảm mọi lúc sẽ nhận mẫu audio thật.

### 9.1. Permission và privacy controls

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.RECORD_AUDIO" />
    <uses-permission
        android:name="android.permission.CAMERA" />

    <application>
        <!-- Các activity/service được cấu hình theo build thật. -->
    </application>
</manifest>
~~~

Đây là manifest **minh họa phạm vi permission**, không là một AndroidManifest đầy đủ. Chỉ giữ CAMERA nếu app trực tiếp dùng camera API yêu cầu quyền, không tự thêm nếu chỉ cho user chọn/chụp qua một intent khác. Xin RECORD_AUDIO đúng lúc user bắt đầu ghi có tiếng, xử lý denied, revoke và privacy indicators/quick settings microphone toggle. Nếu user quay video **không có tiếng**, cần thiết kế nhánh video-only hợp lệ thay vì xin mic không cần thiết.

### 9.2. Android 10+: capture có thể bị im lặng do policy

Trên Android 10/API 29 trở lên, khi nhiều app cùng thu microphone, framework có **priority/concurrent capture rules**: recorder của bạn có thể **vẫn chạy nhưng nhận silence** trong một khoảng thời gian. **AudioRecordingConfiguration.isClientSilenced()** cung cấp thông tin về việc audio thu bị im lặng bởi framework; với API tương ứng có thể đăng ký **AudioRecordingCallback** để phát hiện thay đổi. Trên Android 11+, có các privacy-sensitive capture settings cho những nguồn ghi phù hợp. <https://developer.android.com/media/platform/sharing-audio-input>

~~~text
T0 FieldNotes ghi N-103, input microphone hoạt động.
T1 Cuộc gọi hoặc một nguồn được ưu tiên hơn bắt đầu capture.
T2 Recorder của FieldNotes có thể vẫn ở trạng thái "recording".
T3 Captured samples có thể là silence do policy, hoặc route đổi.
T4 FieldNotes phải phân biệt "encoder chạy" với "nội dung nghe được".
T5 Sau cuộc gọi, không tự tuyên bố đã thu đủ đoạn T2–T4.
~~~

**Không dùng amplitude nhỏ=0 làm bằng chứng chắc chắn bị OS silenced**: người dùng có thể đang im lặng. Ưu tiên callback/config của framework kết hợp kiểm output thực tế và timeline gián đoạn.

### 9.3. Thu microphone không phải độc quyền cuộc gọi

Một cuộc gọi có thể ưu tiên audio capture; một app thường **không được thu nội dung cuộc gọi** chỉ vì có RECORD_AUDIO. Không hướng dẫn người học dùng privileged audio sources để ghi call hoặc bỏ qua bảo vệ microphone; đó là phạm vi quyền/OS khác với voice memo bình thường.

### 9.4. Android foreground-service microphone

Với tác vụ ghi âm liên tục khi màn hình không còn hiển thị, Android có giới hạn về **foreground service types, RECORD_AUDIO while-in-use và quyền khởi tạo FGS từ background**. Đặc biệt Android 14/API 34 trở lên kiểm các điều kiện của microphone foreground service khi tạo và có thể ném SecurityException nếu không hợp lệ. Với app target tương ứng, loại **microphone** có permission/manifest declaration riêng. <https://developer.android.com/develop/background-work/services/fgs/service-types>

Mẫu minh họa **chỉ khi nghiệp vụ thật cần recording background**:

~~~xml
<uses-permission
    android:name="android.permission.RECORD_AUDIO" />
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE" />
<uses-permission
    android:name="android.permission.FOREGROUND_SERVICE_MICROPHONE" />

<application>
    <service
        android:name=".audio.FieldAudioService"
        android:exported="false"
        android:foregroundServiceType="microphone" />
</application>
~~~

Đây là **trích đoạn manifest có điều kiện**, không bật mặc định trong mọi app. Phải kiểm version target, runtime prerequisites, notification và cơ chế service start hợp lệ; không tạo microphone FGS từ background rồi kỳ vọng được phép chỉ vì permission từng granted. Nếu FieldNotes chỉ ghi khi editor foreground, **đừng thêm FGS nếu không cần**.

### 9.5. Camera video: audio track là tùy chọn có nghĩa

~~~text
VideoCapture request
  ├─ cameraGranted && microphoneGranted
  │    -> record with audio, có audio-track validation.
  ├─ cameraGranted && microphoneDenied
  │    -> nếu sản phẩm cho phép: record silent video
  │       và hiển thị rõ "Video không có âm thanh".
  └─ cameraDenied
       -> không gọi capture API; fallback chọn file/ảnh.
~~~

Audio focus cho playback khác với trạng thái **microphone**. CameraX/AVCaptureSession có cách config audio-specific; đừng kết luận vì video file đã được tạo mà chắc chắn có track âm thanh hợp lệ. Khi OS ngắt mic, việc quay hình có thể tiếp tục theo API/policy nhưng cần trạng thái rõ và kiểm kết quả sau finalize.

## 10. Android: những gián đoạn liên quan media và audio

| Nguồn gián đoạn | Playback | Recording/capture | Dữ liệu bền vững |
|---|---|---|---|
| Cuộc gọi | Pause/fade/lose focus theo OS | Có thể mất/đổi/silence mic | Preserve/finalize partial theo contract |
| Ứng dụng dẫn đường | Có thể duck/pause | Không tự coi cần dừng mic | Không thay outbox vì focus |
| Siri/Assistant tương đương trên Android | Có thể thay focus và capture priority | Capture có thể bị ảnh hưởng | Gắn gap/status đúng |
| Rút tai nghe | Pause để không phát qua loa ngoài | Input route có thể đổi | Validate segment và route |
| Camera app khác mở | Có thể không liên quan playback | Camera/mic resource có thể bị tranh | Không báo record success giả |
| App background | Focus/playback phụ thuộc player/FGS/OS | Mic FGS/while-in-use policy | Đã commit vẫn tồn tại |
| User revoke RECORD_AUDIO | Playback không cần mic vẫn có thể hoạt động | Stop capture an toàn | Không xóa file cũ ngoài policy |
| Device thiếu microphone | Playback có thể dùng output khác | Có thông báo không thể thu | Không tạo file “giọng nói” rỗng |
| Process kill | Player/recorder RAM mất | File staging có thể chưa finalize | Restore/reconcile; không tự chạy lại mic |

**Ghi chú:** một số hệ thống/policy tự ngắt audio; callback của ứng dụng có thể khác nhau theo OS và app khác. Test phải xác nhận **actual engine behavior** lẫn UI business state, không chỉ số lần focus listener được gọi.

## 11. iOS AVAudioSession: category, mode, options và active state

AVAudioSession là đối tượng chia sẻ điều phối **cách process của ứng dụng tương tác với audio hardware và các app khác**. Thay vì gọi “xin audio focus” y như Android, iOS cho bạn **khai báo loại hoạt động** và kích hoạt session khi cần. OS có thể từ chối activation hoặc interrupt khi một session khác có mức ưu tiên khác.

### 11.1. Chọn category theo tác vụ

| Category | Ngữ cảnh | Ý nghĩa quan trọng |
|---|---|---|
| **.ambient** | Âm thanh phụ cho UI/app vẫn dùng khi không có tiếng | Có thể mix với âm khác, tôn trọng một số hành vi silent/lock theo chính sách |
| **.soloAmbient** | Âm trong app, không cần background lâu | Có thể ngắt âm khác, xử lý silent/lock khác .playback |
| **.playback** | Nghe audio note N-102 là chức năng chính | Có thể phát khi silent/lock; background cần cấu hình phù hợp |
| **.record** | Chỉ ghi âm, không cần phát | Cho capture, hành vi output phụ thuộc category |
| **.playAndRecord** | Ghi và cần monitoring/playback hoặc communication | Routing khác .playback; phải thiết kế input/output |
| **.multiRoute** | Nhiều tuyến audio chuyên biệt | Không cần cho ứng dụng ghi chú thông thường |

**Không có category “chuẩn cho mọi app”.** Một FieldNotes chỉ nghe lại giọng nói cần lựa chọn khác một app phát âm nền, và app quay video có tiếng có cấu hình khác. Điều quan trọng là category phải phù hợp hoạt động, **không cố dùng .playback để bỏ qua silent mode khi audio chỉ là hiệu ứng giao diện**. Tài liệu: <https://developer.apple.com/documentation/avfaudio/avaudiosession>.

### 11.2. Mode là tín hiệu chuyên biệt bổ sung

Ví dụ một số mode có ngữ nghĩa:

- **.default:** mode tiêu chuẩn của category.
- **.spokenAudio:** có thể phù hợp với playback nội dung lời nói tùy category và các tùy chọn.
- **.moviePlayback:** tối ưu cho nội dung video phù hợp.
- **.videoRecording:** dành cho capture video theo API/category hỗ trợ.
- **.voiceChat:** thiết lập liên quan đàm thoại hai chiều; không nên bật cho mọi bản ghi chú âm thanh.
- **.measurement:** phục vụ các trường hợp đo âm thanh cần xử lý khác, không phải mặc định cho voice memo.

**Không phối mode và category tùy ý**: một số tổ hợp không được hỗ trợ hoặc thay đường audio. Kiểm ma trận compatibility/behavior Apple và route thực; khi thay mode, nhiều thông số như sample rate/buffer duration/route thực có thể bị OS điều chỉnh.

### 11.3. Options phải dùng theo mục đích

| Option | Khi cân nhắc | Điều cần tránh |
|---|---|---|
| **.mixWithOthers** | Audio phụ có thể trộn với app khác | Không trộn voice memo quan trọng gây khó nghe |
| **.duckOthers** | Muốn âm khác giảm trong một tình huống cho phép | Không lạm dụng để làm app khác nhỏ tiếng liên tục |
| **.interruptSpokenAudioAndMixWithOthers** | Một số trường hợp tạm ngắt audio lời nói khác | Chọn đúng use case, không dùng cho mọi beep |
| **.defaultToSpeaker** | Với category hỗ trợ, chọn đường output mặc định cần thiết | Không ép phát nội dung riêng tư ra loa trong hoàn cảnh không thích hợp |
| **.allowBluetooth / .allowBluetoothA2DP** | Chọn profile/route phù hợp input/output khi được hỗ trợ | Không suy mọi tai nghe đều hỗ trợ đồng thời audio hi-fi và microphone theo cùng route |

### 11.4. Activated không có nghĩa recorder đang chạy

~~~text
setCategory(.playAndRecord) successful
  ≠ microphone permission granted
  ≠ audio input đã sẵn sàng
  ≠ AVAudioRecorder/AVCaptureSession đã start
  ≠ file có nội dung và container hoàn chỉnh

setActive(true) successful
  ≠ player.play() đã gọi
  ≠ user muốn resume sau gián đoạn
~~~

AVAudioSession thiết lập **năng lực/chính sách của phiên audio**. Engine/player/recorder phải có trạng thái riêng, và user intent phải có owner.

## 12. iOS: cấu hình session và kích hoạt đúng thời điểm

### 12.1. Playback lời nói N-102

~~~swift
import AVFAudio
import Foundation

final class FieldNotesAudioSession {
    private let session = AVAudioSession.sharedInstance()

    func activateForVoiceNotePlayback() throws {
        try session.setCategory(
            .playback,
            mode: .spokenAudio,
            options: []
        )
        try session.setActive(true)
    }

    func deactivateWhenIdle() throws {
        try session.setActive(
            false,
            options: [.notifyOthersOnDeactivation]
        )
    }
}
~~~

**Cấu hình category** có thể làm từ thời điểm khởi tạo component, nhưng **kích hoạt** thường nên gần lúc user bắt đầu phát/thu, tránh làm gián đoạn app khác quá sớm. Khi đã dừng thật sự, **deactivate** có thể cho các session khác biết thời điểm tiếp tục nếu OS cho phép. Không tự deactivate giữa một capture và playback thuộc cùng owner mà không điều phối, tránh ngắt chính mình.

### 12.2. Record giọng nói

~~~swift
import AVFAudio

func activateForVoiceMemo() throws {
    let session = AVAudioSession.sharedInstance()

    try session.setCategory(
        .record,
        mode: .default,
        options: []
    )
    try session.setActive(true)
}
~~~

Code này **không yêu cầu microphone permission và không start recorder**; production phải xin authorization qua API phù hợp deployment target, có **NSMicrophoneUsageDescription** ở đúng app target và thực thi capture qua AVAudioRecorder/AVAudioEngine. Nếu cần nghe/monitor đồng thời, cân nhắc **.playAndRecord** và routing phù hợp; không giả định .record cho playback.

### 12.3. Video có tiếng

~~~text
User mở camera preview:
  camera authorization và capture session hợp lệ.

User chọn video with audio:
  microphone authorization riêng.
  AVAudioSession category/mode theo capture pipeline.
  Connect audio input/output phù hợp.
  Start recording theo callback/engine confirmation.

OS interruption:
  pause/stop/finalize theo khả năng capture API.
  Không báo video hoàn chỉnh chỉ vì URL file tồn tại.
~~~

AVCaptureSession có cơ chế quản lý audio session riêng trong một số cấu hình, ví dụ AVFoundation capture pipeline tự thiết lập session trừ khi app chọn tự quản lý. **Không để hai nơi cùng setCategory/setActive không phối hợp**, vì playback preview và video recorder có thể tranh nhau thay category. Giải pháp là một **session coordinator** ở scope phù hợp.

### 12.4. Kích hoạt có thể thất bại

Nếu đang có một cuộc gọi ưu tiên cao, việc kích hoạt category record/playAndRecord có thể **trả lỗi do không đủ ưu tiên**, không phải bằng chứng người dùng đã từ chối microphone. Phân biệt:

- **Permission denied:** user không cấp mic/camera.
- **Insufficient priority/audio interruption:** OS chưa cho session dùng tài nguyên trong ngữ cảnh hiện tại.
- **No device/route:** không có input hoặc route hợp lệ.
- **Capture engine error:** AVAudioRecorder/AVCaptureSession không khởi động/đọc mẫu được.
- **Storage error:** không ghi/finalize media file được.

UI không nên hiện cùng một thông báo “Bạn chưa cho quyền mic” cho mọi lỗi.

## 13. iOS: interruption notification trên phiên bản đến iOS 26

Trước nhóm API vòng đời mới của iOS 27, Apple hướng dẫn dùng **AVAudioSession.interruptionNotification**. Notification có **AVAudioSessionInterruptionTypeKey** với began/ended; khi ended, đọc **AVAudioSessionInterruptionOptionKey** để xem **.shouldResume** có được gợi ý không. <https://developer.apple.com/documentation/avfaudio/handling-audio-interruptions>

### 13.1. Bộ phân loại interruption

~~~swift
import AVFAudio
import Foundation

enum AudioInterruptionEvent {
    case began
    case ended(systemSuggestsResume: Bool)
}

func decodeLegacyInterruption(
    _ note: Notification
) -> AudioInterruptionEvent? {
    guard let userInfo = note.userInfo,
          let raw = (
              userInfo[AVAudioSessionInterruptionTypeKey]
                  as? NSNumber
          )?.uintValue,
          let kind = AVAudioSession.InterruptionType(
              rawValue: raw
          )
    else {
        return nil
    }

    switch kind {
    case .began:
        return .began

    case .ended:
        let rawOptions = (
            userInfo[AVAudioSessionInterruptionOptionKey]
                as? NSNumber
        )?.uintValue ?? 0

        let options = AVAudioSession.InterruptionOptions(
            rawValue: rawOptions
        )
        return .ended(
            systemSuggestsResume:
                options.contains(.shouldResume)
        )

    @unknown default:
        return nil
    }
}
~~~

Code minh họa **giải mã notification trên SDK có legacy symbols**. Không tự coi .ended + .shouldResume là **mệnh lệnh bắt buộc phát lại**. Audio owner phải kiểm user intent, asset, route, permission, session activation và engine readiness.

### 13.2. Đăng ký và cleanup observer đúng scope

~~~swift
import AVFAudio
import Foundation

final class LegacyInterruptionObserver {
    private var token: NSObjectProtocol?

    func start(
        handle: @escaping (AudioInterruptionEvent) -> Void
    ) {
        guard token == nil else { return }

        token = NotificationCenter.default.addObserver(
            forName: AVAudioSession.interruptionNotification,
            object: AVAudioSession.sharedInstance(),
            queue: .main
        ) { note in
            if let event = decodeLegacyInterruption(note) {
                handle(event)
            }
        }
    }

    func stop() {
        if let token {
            NotificationCenter.default.removeObserver(token)
        }
        token = nil
    }

    deinit {
        stop()
    }
}
~~~

Phần **handle(event)** cần được dispatch về đúng owner/actor của player và kiểm generation. Ở chế độ Swift concurrency strict, closure và actor isolation phải được điều chỉnh phù hợp toolchain. **Đừng đăng ký observer mỗi lần View.body được tính hoặc onAppear mà không hủy**, vì một lần cuộc gọi có thể sinh nhiều handlers và resume nhiều lần.

### 13.3. Playback xử lý bắt đầu/kết thúc

~~~text
Interruption began:
  - Ghi lại asset ID / player position / wasActuallyPlaying.
  - Chuyển engine sang PausedBySystem.
  - Cập nhật UI; không sửa user intent thành UserPause.
  - Nếu đang thu âm, chuyển RecordingInterrupted/finalize theo API.

Interruption ended:
  - Gợi ý shouldResume chỉ là một đầu vào.
  - Nếu user đã nhấn Stop, chọn N-103 hoặc logout: giữ paused.
  - Nếu asset N-102 vẫn hợp lệ, user vẫn muốn nghe và route an toàn:
      thử activate session, khôi phục player đúng vị trí rồi phát.
  - Nếu activation thất bại: hiện trạng thái chờ, không loop.
~~~

**Không phải mọi interruption đều có ended notification** trước khi tiến trình bị tạm dừng/kill. Đừng lưu dữ liệu quan trọng chỉ trong callback ended.

### 13.4. Tránh sai lầm “AVPlayer tự pause nên app không cần làm gì”

AVPlayer và các AVFoundation components có thể tự đáp ứng một phần interruption. Nhưng app vẫn phải giữ **playback UI, user intent, recording state, upload state**, tránh double-resume khi chính AVPlayer đã xử lý. Quan sát **timeControlStatus/rate** và state hợp lệ thay vì gọi play vô điều kiện trong mọi callback.

## 14. iOS 27 trở lên: activation lifecycle và resumption recommendation

Tài liệu Apple hiện hành mô tả nhóm **AVAudioSession.didBecomeActiveNotification**, **didBecomeInactiveNotification** và **resumptionRecommendationNotification** trên **iOS 27/tvOS 27/visionOS 27/watchOS 27 trở lên**. Apple khuyến nghị dùng nhóm này cho code mới vì chúng đại diện trạng thái active/inactive và đề xuất resume **ngay cả khi không có một ended event truyền thống**. <https://developer.apple.com/documentation/avfaudio/handling-audio-interruptions>

### 14.1. Ba notification không giống begin/end

| iOS 27+ notification | Thông tin | App nên làm |
|---|---|---|
| **didBecomeInactiveNotification** | Session không còn active; có deactivation context/source/reason | Pause/đóng capture, lưu state, phân biệt app chủ động deactivate và OS interrupt |
| **didBecomeActiveNotification** | Session đã trở thành active | Cập nhật readiness, **không tự play** nếu user intent đã đổi |
| **resumptionRecommendationNotification** | ResumptionContext: nên hay không nên resume | Kiểm recommendation cùng user intent, asset/generation, route và engine |

Sự hiện diện của thông báo inactive **không nhất thiết nghĩa cuộc gọi**: chính app có thể deactivate session. Đừng hiển thị “Bạn có cuộc gọi đến” chỉ từ một thông báo lifecycle.

### 14.2. Pseudocode subscription iOS 27+

~~~swift
// KHUNG Ý TƯỞNG cho SDK hỗ trợ iOS 27+:
// Không đưa vào target có compiler/SDK chưa có symbols này.

if #available(iOS 27, *) {
    let session = AVAudioSession.sharedInstance()

    // Một task do audio owner giữ:
    for await note in NotificationCenter.default.notifications(
        named: AVAudioSession.didBecomeInactiveNotification,
        object: session
    ) {
        // Decode note.userInfo?[
        //    AVAudioSession.deactivationContextKey
        // ] as? AVAudioSession.DeactivationContext.
        // Pause và kiểm source/reason.
    }

    // Owner phải tạo observation job riêng cho:
    // didBecomeActiveNotification và
    // resumptionRecommendationNotification.
    // Không đặt ba vòng for-await vô hạn theo thứ tự
    // trong cùng một Task.
}
~~~

Mẫu này **cố ý là pseudocode**, cần import AVFAudio/Foundation, async context, owner của Task, hủy theo lifetime và các type/thư viện đúng SDK mới. Trước khi dùng, test code path iOS 27 thực và tương thích nguồn hỗ trợ iOS 26. Nếu dùng ba observers, mỗi observer phải có **subscription riêng** cùng cancellation/cleanup; không tạo ba vòng bất tận nối tiếp.

### 14.3. Quy tắc chọn theo deployment target

~~~text
OS <= iOS 26:
  Observe legacy interruptionNotification.
  Read began/ended; shouldResume chỉ là gợi ý.

OS >= iOS 27 với SDK đã hỗ trợ:
  Observe active/inactive/resumptionRecommendation.
  Decode context và recommendation hợp lệ.
  Không đăng ký cả hai đường rồi xử lý một interruption hai lần.

Cả hai:
  Asset/session generation, user intent và route safety
  mới quyết định playback có được resume.
  Recording không tự restart microphone nếu không có policy cho phép.
~~~

**Chú ý:** đây là chính sách lựa chọn **tại runtime/build theo SDK**, không phải giả định mọi dự án đang dùng iOS 27. Các dự án chưa nâng Xcode SDK có thể cần tiếp tục dùng legacy flow và kiểm tài liệu Apple khi nâng cấp. Một tiêu đề “interruption ended” không thay thế logic khôi phục bền vững khi app bị kill.

## 15. iOS audio route changes: bảo vệ âm thanh riêng tư

Đổi route có thể do **rút/cắm tai nghe có dây, kết nối/mất Bluetooth, USB interface, override speaker, thay category hoặc cấu hình**. AVAudioSession phát **routeChangeNotification** với reason và thông tin route trước đó; app nên phản ứng theo **ngữ cảnh người dùng**, đặc biệt khi tai nghe bị rút, tránh phát lời nói riêng tư qua loa ngoài. <https://developer.apple.com/documentation/avfaudio/responding-to-audio-route-changes>

### 15.1. Giải mã reason

~~~swift
import AVFAudio
import Foundation

func routeChangeReason(
    from note: Notification
) -> AVAudioSession.RouteChangeReason? {
    guard let info = note.userInfo,
          let raw = (
              info[AVAudioSessionRouteChangeReasonKey]
                  as? NSNumber
          )?.uintValue
    else {
        return nil
    }

    return AVAudioSession.RouteChangeReason(
        rawValue: raw
    )
}
~~~

Những reason thường gặp:

- **.newDeviceAvailable:** tai nghe/thiết bị mới xuất hiện.
- **.oldDeviceUnavailable:** thiết bị đầu ra trước đó bị ngắt (đặc biệt quan trọng với headphone unplug).
- **.categoryChange:** app/system thay audio session category.
- **.override:** route bị override theo API.
- **.routeConfigurationChange:** cấu hình route thay đổi.
- **.noSuitableRouteForCategory:** không có route phù hợp với category hiện tại.

### 15.2. Headphone unplug khác cắm headphone

~~~text
Headphones connected:
  Audio đang phát -> thường tiếp tục qua route mới nếu hợp lệ.

Headphones disconnected:
  Phát lời nói riêng tư -> pause, show "Tai nghe đã ngắt".
  Không tự chuyển sang speaker với âm lượng hiện tại.

Mic input disconnected while recording:
  Không giả định microphone mới tương đương.
  Kiểm input route và encoder; có thể stop/segment;
  thông báo rõ đoạn nào được ghi.
~~~

**AVPlayer có cơ chế xử lý một số route changes**, nhưng app tự xây player/recorder cần kiểm actual state và cập nhật UI, tránh vừa được framework pause vừa auto resume từ callback khác.

### 15.3. Pseudocode handling oldDeviceUnavailable

~~~swift
func handleRouteChange(
    _ notification: Notification,
    pausePrivateAudio: () -> Void,
    inspectInputRoute: () -> Void
) {
    guard let reason = routeChangeReason(
        from: notification
    ) else {
        return
    }

    switch reason {
    case .oldDeviceUnavailable:
        pausePrivateAudio()
        inspectInputRoute()

    case .newDeviceAvailable,
         .routeConfigurationChange:
        inspectInputRoute()

    default:
        break
    }
}
~~~

Đây là policy mẫu, không tự pause **mọi file** cho bất kỳ route change nào; nếu app đang ở cùng một route hợp lệ và user chọn speaker rõ ràng, xử lý theo user intent. Nhãn UI phải nói sự thật: “Đã tạm dừng vì tai nghe ngắt”, không báo “Ghi âm thành công”.

## 16. iOS media services reset khác interruption thông thường

Trong trường hợp hiếm, media services daemon có thể bị dừng/khởi động lại. Apple phát **AVAudioSession.mediaServicesWereLostNotification** và/hoặc **mediaServicesWereResetNotification** theo điều kiện; khi **reset**, nên tái tạo các audio objects (player, recorder, converter, audio queue), đặt lại category/mode/options, nhưng **không tự resume playback/recording** khi chưa có hành động mới phù hợp từ user. <https://developer.apple.com/documentation/avfaudio/avaudiosession/mediaserviceswereresetnotification>

### 16.1. Recovery đúng

~~~text
Media services reset:
  1. Đánh dấu AudioEngineUnavailable / Resetting.
  2. Dừng dựa vào handle/engine cũ.
  3. Tạo lại recorder/player objects và session configuration.
  4. Đọc lại media file/position từ persistent state.
  5. Đối soát segment chưa finalize, không tự gán success.
  6. Hiển thị nút user chủ động Play/Record trở lại.
  7. Chỉ bắt đầu khi quyền/session/hardware hợp lệ.
~~~

**Khác interruption ended:** reset có thể làm engine state trở nên vô hiệu; một callback “nên resume” không tự chữa các object đã bị reset. Trong test, **không đánh dấu PASS chỉ vì AVAudioSession lại setActive được**, cần tạo player/recorder mới và thử thực sự phát/thu bằng dữ liệu giả.

### 16.2. Không tự restart microphone

Tự khởi động lại capture sau media services reset có thể gây thu ngoài ý muốn. Đối với FieldNotes, một ghi âm bị ngắt nên trở thành **Interrupted/NeedsReview** với phần dữ liệu đã được salvage và một hành động user rõ ràng để thu đoạn tiếp theo (nếu API/product hỗ trợ).

### 16.3. Thử nghiệm reset

Apple mô tả tùy chọn **Reset Media Services** trong Developer Settings trên thiết bị phù hợp để thử tình huống này. Test phải dùng thiết bị disposable/file giả, bảo vệ bản ghi hiện có, và kiểm recorder không tự thu sau reset. Không dựa duy nhất vào debugger/simulator để chứng minh behavior vật lý.

## 17. Recording bị gián đoạn: tính toàn vẹn file quan trọng hơn nút Record

Một file âm thanh hoặc video là **kết quả nhiều bước**: xin quyền, chọn input, start recorder, nhận các mẫu thực, ghi container, finalize, kiểm định và commit metadata. Một interruption có thể xảy ra **giữa hai bước bất kỳ**.

### 17.1. State machine của bản ghi

~~~text
Idle
  └─ UserStart
       -> CheckingPermissions
       -> ConfiguringSession
       -> Recording(tempFile, recordingId)
            ├─ UserStop        -> Finalizing
            ├─ SystemInterrupt -> Interrupted
            ├─ RouteInputLost  -> Interrupted
            ├─ StorageFull     -> Failed
            ├─ PermissionLost  -> Interrupted
            └─ ProcessDeath    -> OrphanedStaging (on recovery)

Finalizing
  ├─ FileValidated + DBCommitted -> SavedLocally
  └─ Error -> NeedsReview / Failed, giữ nguồn nếu có thể

SavedLocally
  -> OutboxPending
  -> ServerAcknowledged
  -> Synced
~~~

**Interrupted** không đồng nghĩa **SavedLocally**, cũng không đồng nghĩa **Lost**. Có thể cứu được một đoạn media nếu encoder/container được finalize an toàn; có loại container hoặc một quá trình bị kill giữa chừng khiến file không play được. Quyết định phải dựa **thực nghiệm và validation**, không chỉ file tồn tại.

### 17.2. Staging và metadata có ID ổn định

~~~text
Recording identity:
  recordingId = REC-102-3
  noteLocalId = N-102
  segmentId = SEG-102-3-A

Filesystem:
  app-private/staging/SEG-102-3-A.part
  app-private/media/SEG-102-3-A.m4a

Database:
  recordingId, noteId, segmentId, status,
  durationMs, sizeBytes, checksum,
  audioTrackPresent, interruptedReason, createdAt

Outbox:
  operationId = UP-102-3-A
  attachmentSegmentId = SEG-102-3-A
  status = pending
~~~

Giữ **staging** riêng với media đã xác minh, dùng **operation ID ổn định** khi retry. Không tạo outbox upload mới chỉ vì callback recorder.stop/finishRecording bị gọi lại do interruption lặp.

### 17.3. Đường finalize phải có kiểm tra

1. Yêu cầu recorder/encoder stop theo đúng API; xử lý lỗi nếu **stop quá sớm** hoặc trạng thái API không cho phép.
2. Đợi callback xác nhận finalize của container khi thư viện yêu cầu; **không tự coi close file là commit**.
3. Kiểm file tồn tại, length, container đọc được và có audio track nếu hứa **video có tiếng**.
4. Kiểm duration/đoạn đã thu/đoạn im lặng theo contract thực; không suy mọi silence là recording failure, nhưng phải phân biệt OS capture-silenced.
5. Ghi metadata và outbox trong **database transaction**, có trạng thái **partial/needsReview** nếu user cần xác nhận.
6. Đồng bộ/đối soát file với DB theo đường **reconciliation**, vì DB transaction không bao trùm rename file ngoài filesystem.
7. Chỉ báo **“Đã lưu đoạn ghi”** khi file và metadata đã ở trạng thái bền vững được xác minh.
8. Không tự upload bản ghi partial nếu user chưa chấp thuận hoặc policy không cho phép.

### 17.4. Android MediaRecorder và AudioRecord không giống nhau

- **MediaRecorder:** có pipeline encode/container, state machine với các lời gọi prepare/start/stop/reset/release; stop có thể thất bại nếu không có dữ liệu hợp lệ. Không đặt stop hai lần tùy tiện.
- **AudioRecord:** cung cấp samples/raw PCM; app tự chịu trách nhiệm đóng gói file/container, xử lý buffer, dropped frames, concurrency-silenced và vòng đời thu.
- **CameraX/Camera2/video encoder:** có trạng thái capture/muxer riêng, callback thành công/thất bại và track metadata; không coi thành công chụp hình là thành công ghi audio.
- **AudioManager focus:** không thay bất kỳ bước finalize nào.

### 17.5. iOS AVAudioRecorder/AVCaptureSession cũng có đường kết thúc khác nhau

- **AVAudioRecorder** ghi âm theo API của nó; cần xử lý interruption, stop và trạng thái file.
- **AVAudioEngine** làm việc với audio nodes/taps; interruption/route/reset có thể cần xây lại graph và không tự đảm bảo file container.
- **AVCaptureSession + movie output** có callback kết thúc recording và thông tin lỗi; phải đợi kết quả tương ứng trước khi cam kết một file video đầy đủ.
- **AVAudioSession** category/active chỉ điều phối audio hardware; không finalize output thay recorder.

### 17.6. Khi OS chỉ im lặng capture input

Nếu Android recorder nhận mẫu silence vì concurrent capture policy, file vẫn có thể có **duration và kích thước hợp lệ** nhưng đoạn lời nói bị thiếu. UX nên có:
- cảnh báo “Microphone tạm thời không ghi được tiếng” khi framework cung cấp thông tin;
- trạng thái gap/needsReview khi phù hợp;
- waveform chỉ như tín hiệu phụ, không chứng minh âm thanh đầy đủ;
- người dùng nghe lại và quyết định giữ/thu bổ sung.

### 17.7. Ghi tiếp hay tạo đoạn mới?

Sau một cuộc gọi, **không tự nối** những mẫu mới vào cùng file nếu thư viện/format không hỗ trợ tiếp tục liền mạch hoặc người dùng chưa xác nhận. Một chiến lược an toàn là:
- finalize **SEG-A** nếu có thể;
- tạo **SEG-B** mới sau user nhấn **Tiếp tục ghi**;
- hiển thị rõ **gap** giữa hai đoạn;
- đồng bộ segment IDs/mappings nhất quán.

## 18. Vòng đời app và phát/thu trong background

**Audio focus đã được cấp** hoặc **AVAudioSession active** không tự cấp quyền chạy vô hạn trong nền. Android và iOS đều có ràng buộc cho long-running media jobs, đặc biệt microphone/camera.

### 18.1. Android: playback service khác microphone capture service

| Hoạt động | Owner thường phù hợp | Hạn chế cần xem |
|---|---|---|
| Phát N-102 khi screen hiện | ViewModel + player hoặc MediaSession theo app | Lifecycle/AudioFocus |
| Phát podcast/voice note dài khi screen tắt | MediaSessionService + media playback FGS theo yêu cầu | Notification, FGS/background start, focus |
| Ghi mic khi UI đang hiện | Screen/recording owner có lifecycle rõ | RECORD_AUDIO while-in-use, input priority |
| Ghi mic tiếp khi UI rời | Foreground service loại microphone nếu đủ điều kiện | FGS type, runtime permission, background restrictions |
| Upload file sau Save | WorkManager/OS scheduling, outbox | Không cần microphone đang mở |

**Không dùng microphone foreground service chỉ để upload** một file đã ghi. Tác vụ upload không cần giữ sensor/tài nguyên capture; đóng mic trước, persist file rồi worker gửi lên server theo constraints.

### 18.2. iOS: background audio mode có điều kiện

Trên iOS, một ứng dụng có chức năng audio thực sự có thể cần capability/**UIBackgroundModes=audio** để tiếp tục phát hoặc ghi trong những tình huống background được OS cho phép. Nhưng:
- Không bật background audio chỉ để thực thi upload DB không liên quan âm thanh.
- Không suy category .playback hoặc .playAndRecord tự cho mọi Task chạy bất tận.
- App phải mô tả và tuân thủ quyền microphone, hoạt động/notification theo hệ thống.
- Hệ thống có thể interrupt/suspend/terminate process; file cần recovery từ storage.
- Với camera, **background capture** có giới hạn riêng, không được lấy background audio mode làm quyền quay video trong nền.

### 18.3. Lifecycle màn hình không phải lifecycle audio job

~~~text
User mở N-102:
  UI owner hiển thị Play, player owner hoạt động.

UI bị pop:
  Nếu sản phẩm cho phép nghe tiếp:
     Player/MediaSession owner có thể tiếp tục hợp lệ.
  Nếu chỉ nghe trong editor:
     App pause/release theo policy.

User đang Record rồi nhấn Home:
  Chỉ tiếp tục nếu recording-in-background là tính năng thật
  và các điều kiện OS/permission/mode/service thỏa mãn.

App process bị kill:
  In-memory player/recorder mất.
  Chỉ file/DB đã commit hoặc staging có thể reconcile tồn tại.
~~~

### 18.4. Âm thanh phát ngoài ý muốn là rủi ro privacy

Tai nghe bị rút khi nghe nội dung công việc có thể phát ra **thông tin khách hàng** qua loa. Một thiết kế an toàn thường **pause on headphone disconnect** và yêu cầu user chủ động chọn phát qua speaker. Mô tả mục đích dùng microphone/camera ở runtime phải trung thực, dễ tắt và có chỉ báo rõ.

### 18.5. Đừng làm background work bằng Task.detached/GlobalScope

- Kotlin GlobalScope không sống qua process death.
- Swift Task.detached không có quyền background execution bổ sung.
- Một coroutine/Task tách khỏi View vẫn có thể bị hệ điều hành kết thúc.
- **Đồng bộ bền vững** dùng local outbox + OS scheduling/reconciliation, không giữ audio hardware để app “không chết”.

## 19. Privacy, permission, route và chất lượng audio

### 19.1. Tách quyền microphone khỏi audio coordination

| Tình huống | Focus/session state | Microphone rights | Kết luận |
|---|---|---|---|
| Có playback focus | Granted | RECORD_AUDIO denied | Có thể phát nếu đường output hợp lệ, **không thu** |
| Audio session .record active | Active | Mic denied | Không được giả định recording hợp lệ |
| Permission granted | Focus failed | Granted | Có quyền mic nhưng playback focus không được cấp |
| Permission granted | Session interrupted | Granted | Chưa chắc thu được audio samples |
| Device mute mic | Focus/session không đổi | Granted | Mẫu có thể im lặng do privacy controls |
| Headphone unplug | Focus/session vẫn active | Granted | Output route có thể lộ nội dung, cần pause |

### 19.2. Android permission và system privacy toggle

Android runtime **RECORD_AUDIO** phải được cấp trước capture, nhưng mic toggle/quyền có thể thay đổi trong phiên. Với API và OS mới, kiểm capture configuration/error, dừng an toàn và thông báo. **Không cố xin lại quyền liên tục hoặc bypass indicator**.

### 19.3. iOS Info.plist usage description

Một ứng dụng sử dụng microphone cần purpose string phù hợp trong **NSMicrophoneUsageDescription** theo API, có thể cần **NSCameraUsageDescription** khi trực tiếp dùng camera. Đây là ví dụ nội dung mục đích đúng:

~~~text
Microphone:
  "Cho phép FieldNotes ghi âm lời chú thích khi bạn nhấn
   Ghi âm trong phiếu."

Camera:
  "Cho phép FieldNotes quay video minh chứng khi bạn
   chọn Quay video trong phiếu."
~~~

Không dùng câu “để ứng dụng hoạt động tốt hơn” cho cả hai quyền. Purpose string **không thay quyền runtime** hoặc App Store privacy declaration về upload data.

### 19.4. Data collection và file offline

Media recording có thể chứa **giọng nói, môi trường làm việc, dữ liệu cá nhân, vị trí metadata, hình ảnh người khác**. Nếu app upload video/voice notes, phải có chính sách bảo mật, nơi nhận, retention/deletion, consent/cơ sở xử lý khi áp dụng và quyền truy cập của tài khoản. Không log raw audio/video, transcript hoặc URL có token qua crash analytics.

### 19.5. AVAudioSession mixWithOthers và privacy

Một app có thể được cấu hình mix với audio của app khác. Điều này **không cho quyền thu audio output của app kia**. Nếu recording dùng microphone và loa đang phát, có rủi ro echo/audio bleed; lựa chọn playback/record route và audio processing phải xem mục tiêu sản phẩm và permission đúng. Không dùng audio session để ghi lén nội dung cuộc gọi.

### 19.6. Route changes có thể làm đổi input quality

Microphone Bluetooth headset có thể dùng profile/codec khác loa ngoài/tai nghe nghe nhạc. Một route change có thể thay **sample rate, channel count, latency, preprocessing, gain**. Sau route change, validate recording settings theo API thay vì giữ các thông số hardware đã cache rồi ghi file sai metadata.

### 19.7. Sensitive UX khi recording bị thiếu tiếng

Nếu trong một đoạn 5 giây OS đã silenced input, không dùng badge màu xanh **“Đã thu đủ âm thanh”** chỉ vì recorder object vẫn đang chạy. Nên hiện “Bản ghi có thể thiếu tiếng trong đoạn bị gián đoạn” với playback preview/record again khi phù hợp. Đừng phát một file rỗng rồi khẳng định có bằng chứng âm thanh.

## 20. Một AudioCoordinator có thể kiểm thử

Để tránh callback OS trực tiếp sửa database hoặc UI ở nhiều nơi, định nghĩa một **semantic event protocol** dùng được cho Android/iOS. Adapter native biến audio focus, AVAudioSession notifications và route changes thành events; business/presentation owner quyết định hành động.

### 20.1. Các sự kiện tối thiểu

~~~text
AudioEvent:
  UserPlay(mediaID)
  UserPause(mediaID)
  UserStop(mediaID)
  PlaybackFocusGranted(requestID)
  PlaybackFocusDelayed(requestID)
  PlaybackFocusLost(transient, mayDuck)
  SessionDeactivated(cause, sessionID)
  ResumeRecommended(recommendation, sessionID)
  OutputRouteLost(routeID)
  InputRouteChanged(routeID)
  MicrophoneCaptureSilenced(recordingID)
  UserStartRecording(recordingID)
  UserStopRecording(recordingID)
  RecorderInterrupted(recordingID, reason)
  RecorderFinalized(recordingID, fileID)
  MediaServicesReset
  ProcessRestored
~~~

**Đây là taxonomy của ứng dụng**, không phải tên event của OS. Ví dụ Android GAIN callback không tự mang requestID; adapter cần gắn/correlate ID đúng bằng cách quản lý owner và thế hệ yêu cầu. iOS resumption recommendation cũng cần đánh giá session identity hiện tại.

### 20.2. Port abstraction

~~~kotlin
data class VoicePlaybackIdentity(
    val mediaId: String,
    val generation: Long,
)

interface NativeAudioPolicyPort {
    fun requestPlayback(id: VoicePlaybackIdentity)
    fun stopPlayback(id: VoicePlaybackIdentity)
    fun release()
}

interface RecordingStoragePort {
    suspend fun finalizeOrQuarantine(
        recordingId: String,
        reason: String,
    ): RecordingResult
}

sealed interface RecordingResult {
    data class SavedLocally(val attachmentId: String) :
        RecordingResult

    data class NeedsReview(val stagingId: String) :
        RecordingResult

    data class Failed(val safeReason: String) :
        RecordingResult
}
~~~

Mẫu Kotlin là **contract thiết kế**, không có implementation thật. Trên iOS có thể dùng protocol/actor tương đương; không cần bắt mọi OS API giống hệt nhau.

### 20.3. Invariants của coordinator

1. **Không play** nếu chưa được focus/session policy cho phép và user intent còn hợp lệ.
2. **Không auto-resume** khi user Paused/Stopped hoặc media/account đã đổi.
3. **Không resume capture** bằng OS callback thuần túy; cần policy/user action thích hợp.
4. **Không gán recording SavedLocally** trước khi file/metadata commit.
5. **Không xóa staging ngay** nếu vẫn có dữ liệu partial có thể review.
6. **Không replay upload** bằng operationID mới khi server ACK chưa ghi local.
7. **Không phát âm thanh riêng tư ra loa** sau route unplug ngoài ý user.
8. **Không giữ listener của screen đã hủy** trong service/session owner.

### 20.4. Race condition: GAIN đến sau khi user đổi ghi chú

~~~mermaid
sequenceDiagram
    participant U as User
    participant A as AudioCoordinator
    participant OS as OS Audio Policy
    participant P as Player
    U->>A: Play N-102 (gen 11)
    A->>OS: Request focus gen 11
    OS-->>A: DELAYED
    U->>A: Switch N-103 (gen 12)
    A->>A: Invalidate gen 11
    OS-->>A: GAIN for old request
    A->>A: Ignore stale generation
    U->>A: Play N-103
    A->>OS: Request focus gen 12
    OS-->>A: GRANTED
    A->>P: Play N-103
~~~

Đây là **điều app phải làm**, không có nghĩa AudioManager tự gắn generation cho callback. Khi tiếp tục nghe nội dung khác, controller phải cancel/abandon request cũ hoặc cô lập callback rõ.

### 20.5. Route change khi record là chuyện khác route change khi play

**Playback:** rút tai nghe → pause để bảo vệ privacy, thường không cần sửa file audio.

**Recording:** đổi input mic → encoder có thể cần reconfigure/finalize segment, cập nhật timeline và UX, không tự kết luận source vẫn ghi đúng. Một event generic “RouteChanged” không đủ; cần biết **input/output**, route reason và media operation hiện tại.

## 21. Bảng đối chiếu Android và iOS

| Tình huống | Android | iOS |
|---|---|---|
| Bắt đầu playback voice note | AudioFocusRequest + AudioAttributes, hoặc Media3 auto focus | AVAudioSession category .playback/mode phù hợp, setActive |
| App khác cần audio tạm | LOSS_TRANSIENT / CAN_DUCK, có auto duck/fade theo OS | Session interruption/deactivation theo OS/version |
| Focus/session trở lại | AUDIOFOCUS_GAIN hoặc delayed gain | Legacy shouldResume / iOS 27 resumption recommendation |
| User bấm Pause khi bị ngắt | Cancel resume intent | Cancel resume intent |
| Mất focus dài | LOSS; thường không tự play lại | Phân tích session deactivate/recommendation và user intent |
| Rút tai nghe | AUDIO_BECOMING_NOISY/route handling | routeChangeNotification oldDeviceUnavailable |
| Thu mic | RECORD_AUDIO + capture priority + engine | NSMicrophoneUsageDescription + authorization + engine |
| Concurrent capture | Có thể nhận silenced input dù recorder chạy | Session activation/capture priority, interruption/route rules |
| Background playback | MediaSessionService/FGS theo policy | Audio background mode + session theo policy |
| Background microphone | Mic FGS + while-in-use restrictions | Background audio mode và các điều kiện OS, không mở mic tùy tiện |
| Media services reset | Tài nguyên/audio service có thể lỗi; recreate owner | mediaServicesWereResetNotification, rebuild audio objects |
| User thoát màn hình | Player/record owner do kiến trúc quyết định | AudioSession/engine owner do kiến trúc quyết định |
| Process death | Persist state/recording staging/outbox | Persist state/recording staging/outbox |
| Đã lưu file âm thanh | Finalize, validate, local DB commit | Finalize, validate, local DB commit |
| Server đồng bộ | Outbox/WorkManager + ACK | Outbox/OS background scheduling + ACK |

### 21.1. Những cặp KHÔNG tương đương

~~~text
AudioFocusRequest                != AVAudioSession
AUDIOFOCUS_GAIN                  != interruption ended
AUDIOFOCUS_LOSS_TRANSIENT        != every iOS deactivation
RECORD_AUDIO granted            != AVAudioSession active
AVAudioSession.playAndRecord     != Android microphone foreground service
AVAudioSession.mixWithOthers     != Android MAY_DUCK
MediaSessionService              != Task.detached
Playback paused                 != Recording finalized
File exists                     != SavedLocally
Upload enqueued                 != Synced
~~~

### 21.2. Khi nào dùng giải pháp đa nền tảng?

Các thành phần **có thể chia sẻ**:
- state machine playback/recording của nghiệp vụ;
- media ID/operation ID, user intent, route-safety rule ở mức semantic;
- metadata/staging/outbox/retry idempotency;
- test scenario và privacy criteria.

Các thành phần **phải có adapter native**:
- Android AudioManager/Media3/AudioRecord/FGS/AudioRecordingCallback;
- iOS AVAudioSession, interruption/route notifications, AVFoundation capture;
- background execution, permissions, Bluetooth routes/Focus/DND;
- runtime/hardware test từng nền tảng.

Một plugin Flutter/KMP/React Native báo “audio session active” không chứng minh người dùng đang nghe hoặc recorder đã nhận samples. Có thể chia sẻ **hành vi mong đợi**, nhưng kết quả OS phải được kiểm trên mỗi nền tảng.

## 22. Kiểm thử audio focus, audio session và interruptions

Một test đáng tin cần phân biệt **kết quả OS coordination**, **engine behavior**, **UI feedback** và **media file integrity**. Việc AudioManager callback về GAIN, AVAudioSession notification được nhận hoặc player object còn tồn tại **không chứng minh** file audio/video có nội dung đúng.

### 22.1. Tách loại bằng chứng

| Tầng | Bằng chứng | Không chứng minh được |
|---|---|---|
| Unit/state machine | Fake audio events, transition logs, resume flag, request generation | OS thực sự phối focus/session |
| Android instrumentation | AudioFocusRequest return, listener events, playback state | Mọi OEM route/Bluetooth |
| iOS XCTest/integration | AVAudioSession notifications/route changes, player state | Mọi iOS/thiết bị âm thanh |
| Media file integration | Container parse, duration, track count, checksum, DB readback | Người dùng đã nghe được âm thanh |
| Privacy/permissions | Prompt/Settings, mic indicator, revoke behavior | Media đã được upload đúng quyền nếu không kiểm network |
| Background/restart | OS service/session lifecycle, staging recovery | Thời điểm worker luôn được OS chạy |
| Hardware/manual | Tai nghe, Bluetooth, mic, speaker, cuộc gọi thử trên thiết bị | Không bao phủ mọi model nếu ma trận thiếu |

### 22.2. Android — 20 ca kiểm thử

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **A01** | User Play N-102, request granted | Player chỉ play khi đúng media ID và user intent |
| **A02** | Request failed | Không phát; UI cho thử lại khi điều kiện thay đổi |
| **A03** | Delayed focus | Không phát trước GAIN; chờ callback có owner |
| **A04** | Delayed focus rồi user Stop | GAIN muộn không tự phát |
| **A05** | Focus N-102 delayed rồi chọn N-103 | Generation/asset guard chặn N-102 |
| **A06** | LOSS_TRANSIENT do cuộc gọi | Pause, giữ vị trí và user intent |
| **A07** | User Pause trong interruption rồi GAIN | Không tự resume |
| **A08** | LOSS vĩnh viễn | Không auto resume khi không có user action |
| **A09** | LOSS_TRANSIENT_CAN_DUCK với speech | Pause theo policy, không mất lời nói vì duck |
| **A10** | MAY_DUCK với media | Có thể auto duck; app không đòi callback không được bảo đảm |
| **A11** | Focus request trên target 35 ở background không phù hợp | FAILED, không lách foreground requirement |
| **A12** | Media3 tự quản lý focus | Không có request trùng do custom controller |
| **A13** | Rút tai nghe trong lúc nghe nội dung riêng tư | Pause, không phát qua loa ngoài ngoài ý user |
| **A14** | Bluetooth disconnect giữa capture | Input route được kiểm, segment/UX không giả đầy đủ |
| **A15** | Concurrent capture làm recorder silenced | Phát hiện theo API có hỗ trợ, không báo thu đủ |
| **A16** | RECORD_AUDIO denied/revoked | Không ghi mic, không xóa bản ghi trước |
| **A17** | Android 14+ microphone FGS start không hợp lệ | Error có kiểm soát, không âm thầm thu nền |
| **A18** | Process kill giữa MediaRecorder | Recovery staging, không báo file hoàn chỉnh giả |
| **A19** | Double focus callback/rotation | Không hai listeners/resume cho một event |
| **A20** | Notification/MediaSession remote Pause | Update user intent để GAIN không auto play |

### 22.3. iOS — 20 ca kiểm thử

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **I01** | .playback active, user Play | Player thật sự phát khi đúng asset và session |
| **I02** | setActive(.record/.playAndRecord) bị từ chối do priority | Phân loại khác mic permission denied |
| **I03** | iOS <=26 interruption began | Pause player, ghi state; recording xử lý riêng |
| **I04** | iOS <=26 ended + shouldResume | Chỉ resume nếu user intent vẫn Play |
| **I05** | iOS <=26 ended không shouldResume | Giữ paused, không tự play |
| **I06** | Legacy interruption không có ended | Không treo business state vô thời hạn, có recovery |
| **I07** | iOS 27 inactive do hệ thống | Xử lý deactivation context đúng |
| **I08** | iOS 27 inactive do chính app | Không báo có cuộc gọi đến sai |
| **I09** | iOS 27 recommendation shouldResume | User intent/media/session guard trước resume |
| **I10** | iOS 27 recommendation shouldNotResume | Giữ paused |
| **I11** | iOS 27 và 26 handlers đồng thời được đăng ký | Kiểm loại trừ để không double pause/resume |
| **I12** | oldDeviceUnavailable rút headphone | Pause nội dung riêng tư |
| **I13** | newDeviceAvailable cắm headphone | Không tự stop vô cớ; route được cập nhật |
| **I14** | Mic input đổi Bluetooth → built-in | Recording state/format/routing được đánh giá lại |
| **I15** | Media services reset | Recreate audio objects; không tự start mic |
| **I16** | Mic denied nhưng AVAudioSession đã configured | Không start recorder, UI rõ |
| **I17** | Recording interrupted trước finalize | Không báo file complete, có salvage/needsReview |
| **I18** | AVPlayer auto pause và app observer cùng nhận event | Không double resume |
| **I19** | SwiftUI View rời nhưng app cho phép playback nền | Owner hợp lệ, không giữ View reference |
| **I20** | App background mode không được cấu hình | Không hứa audio tiếp tục bất chấp OS |

### 22.4. Business, media integrity và đa nền tảng — 20 ca

| ID | Tình huống | Kỳ vọng |
|---|---|---|
| **B01** | Voice note bị ngắt ở giây 18 | Position bảo toàn hợp lý, không nhảy về 0 ngoài policy |
| **B02** | User bấm Stop khi system đang interrupt | Event resume muộn không phát |
| **B03** | App đổi account khi request cũ đang delayed | Không phát media tài khoản trước |
| **B04** | Ghi âm 7 giây rồi bị cuộc gọi | Segment chỉ SavedLocally sau finalize/validate |
| **B05** | Ghi tiếp sau 5 giây gián đoạn | Không giả hai segment liền không có gap |
| **B06** | Video có track hình nhưng không có tiếng | Không báo “video có tiếng” thành công |
| **B07** | Device không có microphone | UI không tạo bản ghi giả |
| **B08** | Permission revoke giữa recording | Stop/cancel an toàn; giữ partial hợp lệ |
| **B09** | Storage full khi finalize | Không báo Saved, không xóa nguồn dễ cứu |
| **B10** | DB commit nhưng file rename fail | Reconcile, không dùng attachment hỏng |
| **B11** | Process death giữa file staging và DB commit | Startup phát hiện orphan/needsReview |
| **B12** | Sync upload cùng operationID sau timeout | Không tạo duplicate server media |
| **B13** | Server ACK nhưng DB không ghi được do full | Retry/reconcile cùng operationID |
| **B14** | Hủy playback có background task | Không xóa outbox recording đã lưu |
| **B15** | URL media không còn quyền/khác account | Không phát, không lộ file private |
| **B16** | VoiceOver/TalkBack khi interruption | “Đã tạm dừng”/“Bản ghi gián đoạn” có text/semantics |
| **B17** | Haptic/notification bị tắt | Audio và business state vẫn chính xác |
| **B18** | Bluetooth output chuyển loa đột ngột | Privacy pause đúng policy |
| **B19** | Plugin đa nền tảng trả “audio ready” nhưng engine lỗi | Không đánh dấu media hoàn tất |
| **B20** | Log interruption event | Không ghi raw audio, transcript, path/token nhạy cảm |

**Tổng cộng: 60 kịch bản** (20 Android + 20 iOS + 20 business). Đây là **kế hoạch**, không phải kết quả thực thi. Mỗi test phải chỉ rõ version OS, build/targetSdk/deployment target, nguồn giả, headphone/microphone, expected, observed, lỗi và bằng chứng.

### 22.5. Mẫu hồ sơ test

~~~text
TEST_ID         : AUDIO-I12
BUILD           : [phiên bản IPA thực]
OS_DEVICE       : [iPhone/model/iOS]
TARGET          : FieldNotes app
MEDIA           : N-102, position=00:18, speech
INITIAL_ROUTE   : Bluetooth headphones
USER_INTENT     : Play
EVENT           : oldDeviceUnavailable
EXPECTED_PLAYER : PausedForPrivacy, giữ position
EXPECTED_ROUTE  : Không phát tiếp qua speaker tự động
EXPECTED_UI     : "Tai nghe đã ngắt — phát đã tạm dừng"
OBSERVED        : [chỉ điền sau khi chạy]
EVIDENCE        : anonymized route trace + UI capture,
                  audio output kiểm thủ công trên thiết bị thật
STATUS          : NOT_RUN
~~~

Không được ghi PASS chỉ vì một test script gửi fake route event rồi thấy flag Paused. Phải có **integration/hardware test** để kiểm chính sách thực sự bảo vệ nội dung khỏi loa.

### 22.6. Kiểm bằng state machine giả

Một tập test thuần domain có thể gửi events nối tiếp:

~~~text
Arrange:
  session = N-102, generation=21, intent=Play, positionMs=18_000
  player = Playing

Act:
  FocusLostTransient
  UserPause
  FocusGranted

Assert:
  player = PausedByUser
  resumeAllowed = false
  currentMediaId = N-102
  positionMs gần 18_000 theo sai số engine/timing test
  playCallCount sau GAIN = 0
~~~

Với iOS, thay FocusLost/Granted bằng interruption began và resumption recommendation; expected logic về **user intent** không đổi. Trên thiết bị thật, time base/decoder may advance slightly around pause; không viết assertion thời gian chính xác từng millisecond nếu engine không bảo đảm.

### 22.7. Test phải tách lỗi session và lỗi file

~~~text
AudioFocusRequest result GRANTED
  không bằng
AudioRecord has non-silenced samples
  không bằng
Media container valid
  không bằng
Metadata + outbox committed
  không bằng
Server ACK written locally
~~~

Tại mỗi ranh giới, có test lỗi độc lập. Một test “không crash khi có cuộc gọi” chỉ là bước đầu; test **phục hồi** và dữ liệu media sau restart mới kiểm được bảo đảm nghiệp vụ.

## 23. Bài tập FieldNotes: cuộc gọi, tai nghe và bản ghi gián đoạn

### 23.1. Dữ kiện duy nhất của bài tập

Đây là tình huống **giả định**, không thu âm thật. FieldNotes có hai ghi chú, cùng các identity cố định:

| Ghi chú | Nội dung media | Trạng thái lúc đầu |
|---|---|---|
| **N-102** | Voice note dài 60 giây, nghe ở vị trí **00:18** qua tai nghe Bluetooth | SavedLocally, có thể phát |
| **N-103** | Chưa có ghi âm; sẽ tạo bản mới **REC-103-1** | Draft, không có attachment |

**Chính sách sản phẩm trong bài:**

- Voice note là **spoken content**; nếu OS yêu cầu duck, app chọn **pause**.
- Nếu tai nghe output bị tháo khi đang nghe, app **pause để bảo vệ privacy**.
- Nếu user Pause hoặc Stop trong gián đoạn, không tự resume sau đó.
- Nếu recording microphone bị gián đoạn, **không tự bật lại mic** chỉ từ callback OS.
- File được báo SavedLocally **chỉ sau finalize/validation/DB commit**, và upload chỉ sau khi outbox pending hợp lệ.
- Server hỗ trợ dedupe theo operationID; không có dữ liệu server ACK trừ khi ca nêu rõ.
- **Các ca A, B, C độc lập** để tự đánh giá, không cộng dồn trạng thái giữa ca.

### 23.2. Ca A — Playback, cuộc gọi và tai nghe

~~~text
T0  User nghe N-102 ở 00:18 qua Bluetooth headphones.
T1  Có cuộc gọi đến:
    Android nhận LOSS_TRANSIENT hoặc iOS session interruption.
    Playback pause và giữ vị trí hợp lý.

T2  Trong khi gọi, user chọn Pause trong UI/remote control.
T3  Cuộc gọi kết thúc, OS cấp lại focus hoặc gợi ý resume.
T4  Bluetooth headphones disconnect.
T5  User mở lại màn hình playback N-102.
~~~

**Câu hỏi:** Có được phát tự động tại T3 không? Có được bật qua loa ở T4 không? UI và focus/session state nào phải được giữ? Nếu Android request focus mới khi app không foreground và target API 35, kết quả nào có thể xảy ra? Từ T0 tới T5, recorder ghi âm N-103 có được tự khởi động không?

### 23.3. Ca B — Recording gặp gián đoạn 5 giây

Tình huống này **không kế thừa Ca A**. User bắt đầu một voice memo N-103 với mic permission granted và active recording owner hợp lệ:

~~~text
T0  Start REC-103-1, segment SEG-A.
T1  Ghi âm được 7 giây có mẫu hợp lệ.
T2  Có cuộc gọi; capture bị interruption.
T3  Gián đoạn kéo dài 5 giây.
T4  Cuộc gọi kết thúc; user chủ động nhấn
    "Tiếp tục ghi" sau khi quyền/route đã sẵn.
T5  App tạo segment SEG-B, ghi thêm 4 giây hợp lệ.
T6  User nhấn Kết thúc; cả hai segment được
    finalize, validate và DB commit thành công.
T7  Outbox được tạo để sync hai segment,
    nhưng chưa có server ACK.
~~~

Đề cho **7 giây** SEG-A và **4 giây** SEG-B đều có file âm thanh hợp lệ, **gap 5 giây không có mẫu**, và cả hai segment đã được xác minh/commit ở T6. Với dữ kiện này, tính **tổng thời lượng audio có nội dung** và **thời gian đồng hồ** từ T0 đến T5 trước khi Stop (bỏ qua thời gian chờ UI/latency không được đề cung cấp). Đề **không cho phép** tự bịa rằng cuộc gọi được ghi trong gap.

### 23.4. Ca C — Capture bị silenced hoặc thiếu quyền

Đây là ca độc lập. User đang ghi N-103, recorder vẫn chạy nhưng Android callback có **isClientSilenced=true** trong một quãng thời gian, hoặc ở iOS việc kích hoạt .record fail vì **insufficient priority**; ngoài ra có một biến thể khác user không cấp microphone permission.

Hãy nêu **ba nhánh lỗi khác nhau** và vì sao không được báo “đã ghi đầy đủ” chỉ vì recorder state vẫn là Recording. Với một video có hình nhưng mic denied, sản phẩm phải quyết định rõ có cho phép **video không tiếng** và UI cần nói gì.

### 23.5. Yêu cầu nộp bài

1. Vẽ state machine **Playback** có states Playing, PausedBySystem, PausedByUser, WaitingForFocus, PausedForPrivacy.
2. Định nghĩa **audio owner** cho Android/iOS và giải thích scope vượt màn hình trong trường hợp nền hợp lệ.
3. Viết request focus Android cho **USAGE_MEDIA + CONTENT_TYPE_SPEECH**, xử lý GRANTED/DELAYED/FAILED.
4. Viết bảng LOSS/LOSS_TRANSIENT/CAN_DUCK/GAIN và chính sách resume.
5. Nêu vì sao Android **target API 35** có thể trả FAILED khi app không top/FGS.
6. Cấu hình AVAudioSession cho playback và recording, giải thích category/mode/options phù hợp.
7. Mô tả legacy interruption notification và nhánh iOS 27 activation lifecycle.
8. Ở Ca A, xác định state sau T2/T3/T4 và lý do không tự resume.
9. Ở Ca B, tính thời lượng và thiết kế **segment/gap metadata**.
10. Nêu đúng thời điểm báo **“Đã lưu bản ghi”** và **“Đã đồng bộ”**.
11. Vẽ sơ đồ data flow file staging → finalize → DB transaction → outbox → server ACK.
12. Ở Ca C, phân biệt mic denied, session priority và capture silenced.
13. Đề xuất policy cho route change input từ Bluetooth mic sang mic máy.
14. Viết ít nhất **12 test cases** từ mục 22, gồm OS callback, hardware route, process death và corrupt media.
15. Đưa phương án accessibility khi user không nghe thấy âm hoặc đang dùng VoiceOver/TalkBack.
16. Nêu ba anti-pattern nguy hiểm trong tự resume và privacy.
17. Nếu dùng framework đa nền tảng, xác định phần domain có thể share và native adapter bắt buộc giữ.
18. Tạo một test report có **Expected/Observed**, không tự đánh dấu PASS khi chưa chạy.
19. Đề xuất data privacy controls cho audio files và tùy chọn sync.
20. Viết release gates bảo vệ dữ liệu, quyền, không phát ngoài ý user và không thu mic tự động.

### 23.6. Tiêu chí đáp án đạt

Bài đạt khi người học chứng minh được **khác nhau giữa audio policy và business data**, không chỉ trích tên API. Cần phân biệt rõ điều đề **đã cho** (7 s + 5 s gap + 4 s) với hành vi OS **chưa biết trước** (audio route/callback/finalize outcome). Một câu trả lời không được giả định hệ điều hành luôn gọi callback kết thúc trước khi process death.

## 24. Đáp án tự đối chiếu và phân tích ba ca FieldNotes

### 24.1. Ca A — user Pause có ưu tiên hơn resume recommendation

Tại **T1**, OS gián đoạn âm thanh: ứng dụng chuyển sang **PausedBySystem**, giữ vị trí gần **00:18** và user intent trước đó. Đây là audio policy, không sửa nội dung file N-102.

Tại **T2**, user chủ động Pause: cập nhật **PausedByUser** hoặc **wantsPlayback=false**. Callback GAIN/shouldResume tới sau **không được đảo ngược ý định này**.

Tại **T3**, có thể OS cấp focus/session trở lại. Ứng dụng kiểm **media ID, generation, user intent và route**; vì user đã Pause, **không phát lại**. Một recommendation chỉ nói việc resume có thể thích hợp, **không áp đặt** trạng thái phát.

Tại **T4**, tai nghe Bluetooth ngắt: vì N-102 có nội dung riêng tư, app không được tự phát trên loa. Tại **T5**, UI hiển thị **“Đã tạm dừng”**, vị trí phù hợp và nút Play chủ động. Không có recorder N-103 nào tự được mở trong chuỗi phát N-102.

Nếu app Android target API 35 trở lên xin focus từ background khi **không là top app và không có foreground service hợp lệ**, có thể nhận **AUDIOFOCUS_REQUEST_FAILED**. Đây là tín hiệu không được phát, không phải lý do tự mở một service giả hoặc bỏ qua chính sách OS.

### 24.2. Ca B — hai đoạn audio hợp lệ và một gap

Đề cho:

~~~text
SEG-A:   7 giây âm thanh hợp lệ
GAP:     5 giây bị gián đoạn, KHÔNG có mẫu
SEG-B:   4 giây âm thanh hợp lệ

Tổng audio thực: 7 + 4 = 11 giây.
Khoảng đồng hồ theo các dữ kiện: 7 + 5 + 4 = 16 giây.
~~~

**Kết quả đúng:** **11 giây âm thanh được ghi hợp lệ**, **16 giây thời gian trôi qua**, và **5 giây không được ghi**. Hai con số 11/16 không mâu thuẫn. Không tự nối im lặng 5 giây vào container rồi báo “đã thu đủ” nếu sản phẩm không thiết kế/giải thích như vậy.

Một metadata hợp lý:

~~~text
Recording:
  recordingId: REC-103-1
  noteId: N-103
  status: SavedLocally
  audioContentDurationMs: 11000
  wallClockSpanMs: 16000

Segment A:
  segmentId: SEG-A
  durationMs: 7000
  status: Validated

Interruption gap:
  durationMs: 5000
  reason: SystemInterruption
  hasAudioSamples: false

Segment B:
  segmentId: SEG-B
  durationMs: 4000
  status: Validated

Outbox:
  operationIds: UP-103-1-A, UP-103-1-B
  status: pending
~~~

Các duration **chỉ đúng vì bài tập giả định** thu được chính xác số giây trên. Trong máy thật phải đo bằng media timestamps/validated samples và có chính sách timestamp drift, encoder delay, route changes. **SavedLocally tại T6** hợp lệ vì cả hai segment đã finalize/validate và DB commit như đề cho; **Synced chưa hợp lệ tại T7** vì chưa có server ACK.

### 24.3. Ca C — ba lỗi không được gộp

| Lỗi | Tầng phát sinh | Ứng dụng cần làm |
|---|---|---|
| **Microphone permission denied** | Authorization của người dùng | Không start capture, giải thích quyền/fallback, không dựng file giả |
| **AVAudioSession insufficient priority** | OS active session/call priority | Có thể có quyền mic nhưng chưa được dùng; hiển thị đang bị chặn, không báo denied sai |
| **Android capture client silenced** | Concurrent capture policy | Recorder có thể còn chạy nhưng samples bị im lặng; đánh dấu đoạn nghi ngờ, không cam kết full content |

Nếu video có hình nhưng mic bị từ chối, chỉ có thể giữ thành **video không có âm thanh** nếu product cho phép và người dùng thấy trạng thái rõ. Không được dùng chuỗi “Đã quay video có tiếng” hoặc tự chèn audio giả.

### 24.4. Cách chọn owner trên hai nền tảng

**Android:** nếu chỉ nghe trong editor, owner có thể theo màn hình; nếu playback cần duy trì khi UI rời, dùng MediaSession/Service theo policy. Nếu recording cần duy trì trong background, xem microphone FGS, while-in-use restrictions và startup hợp lệ. **Không dùng ViewModelScope để giả bảo đảm durable media work**.

**iOS:** dùng AVAudioSession coordinator tách View, có playback/capture owner, interruption/route observers được cleanup. Nếu có background audio use case thật, cấu hình background mode theo điều kiện; không dùng Task.detached làm “quyền thu âm nền”. Với iOS 27+ dùng nhóm lifecycle notifications mới theo SDK hỗ trợ, với iOS cũ dùng legacy flow.

### 24.5. Kết quả expected của một số test bắt buộc

~~~text
A07 / I04 với user Pause trong interruption:
  autoResumeCalls = 0.

A13 / I12 khi rút headphone:
  playbackState = PausedForPrivacy.
  externalSpeakerPlayback = false.

A15 khi isClientSilenced:
  recordingState != "Đã ghi đủ nội dung" chỉ từ encoder-running.
  segment may need review.

I15 media services reset:
  audio objects recreated, recorder not auto-restarted.

B04 và B09:
  SavedLocally chỉ sau file validate và commit.
  Error/partial không giả success.

B12 / B13:
  Retry cùng operationID; không tạo duplicate.

B16:
  VoiceOver/TalkBack có trạng thái tạm dừng/gián đoạn
  bằng text/semantics, không dựa chỉ vào âm báo.
~~~

### 24.6. Thang đánh giá bài tập

| Tiêu chí | Trọng số | Đạt khi |
|---|---:|---|
| Audio focus/session semantics | 20% | Android/iOS phân biệt và chọn đúng ngữ cảnh |
| Interruption/route/user intent | 20% | Không auto resume sai, bảo vệ headphone privacy |
| Media file và offline sync | 25% | 11 s/16 s/gap đúng; Saved vs Synced chính xác |
| Permission/background | 15% | Mic, FGS/background mode, capture silenced khác nhau |
| Test/reproducibility | 15% | Có expected/observed, route/call/process tests |
| Accessibility/privacy | 5% | Không ghi lén, không lộ audio qua speaker/logs |

Tổng **100%**. Câu trả lời thiếu đường file finalize/validate hoặc tự động thu mic sau reset **không đạt mục tiêu cốt lõi**, dù code gọi audio focus đúng.

## 25. Những anti-pattern thường gặp

1. **Nhầm AUDIOFOCUS_REQUEST_GRANTED với microphone được cấp.**
2. **Nhầm RECORD_AUDIO granted với recorder chắc chắn nhận được tiếng.**
3. **Phát ngay sau requestAudioFocus dù kết quả là DELAYED hoặc FAILED.**
4. **Không abandon focus** khi playback thực sự dừng.
5. **Để hai owner cùng request focus**: Media3 auto-focus và custom AudioManager controller.
6. **Dùng AudioAttributes USAGE_MEDIA cho voice communication** mà không đánh giá mục đích/route.
7. **Để speech tự duck gây mất nội dung quan trọng** khi có cơ chế pause phù hợp.
8. **Khôi phục volume về 100%** sau duck dù user đã chỉnh volume khác.
9. **Thấy AUDIOFOCUS_GAIN thì luôn play**, bỏ qua UserPause/Stop/asset change.
10. **Không xử lý delayed focus callback** và request generation.
11. **Tạo MediaSession/FocusController trong mỗi Compose recomposition**.
12. **Giữ Activity/View reference trong player service** dẫn đến rò tài nguyên.
13. **Không pause khi rút tai nghe**, làm phát lời nói riêng tư ra loa.
14. **Chỉ kiểm headphone có dây**, bỏ Bluetooth/USB route.
15. **Coi iOS AVAudioSession active là player đã phát/recorder đã thu**.
16. **Dùng cùng AVAudioSession category cho UI beep, voice memo và video capture** mà không xét routing.
17. **Kích hoạt .playback sớm lúc app launch** khiến app khác bị ngắt vô cớ.
18. **Đặt .mixWithOthers/.duckOthers mọi lúc** không xét trải nghiệm của app khác.
19. **Dùng .playAndRecord để ghi microphone nhưng không xin quyền/usage string**.
20. **Coi iOS interruption ended/shouldResume là lệnh bắt buộc auto-play**.
21. **Đăng ký cả legacy và iOS 27 lifecycle handlers rồi xử lý trùng**.
22. **Không phân biệt iOS session app-deactivated và OS-interrupted**.
23. **Không kiểm khi route change oldDeviceUnavailable** và output privacy.
24. **Không tái tạo audio objects khi media services reset**.
25. **Tự khởi động lại mic sau reset/interruption** dù user chưa xác nhận.
26. **Đánh dấu video with audio thành công chỉ vì file video có hình**.
27. **Báo recording complete khi MediaRecorder/AVCapture file chưa finalize**.
28. **Giả định một file .m4a/.mp4 tồn tại là container phát lại được**.
29. **Xóa staging file ngay khi bị gián đoạn** dù có thể cứu dữ liệu.
30. **Gộp hai đoạn gián đoạn thành audio liên tục**, giấu gap người dùng.
31. **Phát thông báo Synced khi chỉ enqueue upload**, chưa có server ACK.
32. **Retry với operationID mới** sau timeout khiến server có thể tạo duplicate.
33. **Dùng microphone FGS không đúng điều kiện** để ghi khi app nền.
34. **Dùng UIBackgroundModes=audio** làm lời hứa mọi Task/Video capture tiếp tục vô thời hạn.
35. **Tưởng Android capture recorder đang chạy thì chắc chắn không bị OS silenced**.
36. **Đánh đồng audio input im lặng với người dùng không nói**, không xem framework/config events.
37. **Chỉ test giả focus callbacks trên emulator** rồi kết luận mọi tai nghe/hardware đều đúng.
38. **Bỏ VoiceOver/TalkBack UI status**, bắt user nghe âm để hiểu recorder đang bị ngắt.
39. **Log voice transcript, raw file path, token, vị trí hay metadata nhạy cảm** vào analytics.
40. **Coi plugin đa nền tảng báo AudioReady là bằng chứng business SavedLocally**.

## 26. Checklist trước khi phát hành

### 26.1. Android audio focus

- [ ] Audio owner có lifecycle rõ, tránh focus request trùng với Media3.
- [ ] AudioAttributes phản ánh media/speech/communication thật.
- [ ] requestAudioFocus return GRANTED/DELAYED/FAILED được xử lý riêng.
- [ ] LOSS/LOSS_TRANSIENT/CAN_DUCK/GAIN có state transitions đúng.
- [ ] Speech có policy pause vs duck đã kiểm bằng UX.
- [ ] UserPause/Stop hoặc đổi asset chặn late GAIN auto play.
- [ ] Giải phóng focus và listener/receiver khi không còn hoạt động.
- [ ] Build target API 35+ được kiểm điều kiện top app/FGS.
- [ ] MediaSession remote controls cùng owner với user intent.
- [ ] Headphone unplug không phát âm thanh công việc ra loa vô ý.

### 26.2. Android capture/background

- [ ] RECORD_AUDIO và CAMERA chỉ khai báo/xin khi feature cần.
- [ ] Permission denied/revoke/mic toggle có fallback và không crash.
- [ ] Concurrent capture/silenced input được kiểm trên OS hỗ trợ.
- [ ] Recording không bị đánh dấu đầy đủ nếu samples bị OS silenced.
- [ ] Foreground service microphone chỉ dùng khi core feature cần và hợp lệ.
- [ ] Android 14+ while-in-use/FGS start restrictions được test.
- [ ] Không bắt đầu capture từ background trái chính sách OS.
- [ ] Video with/without audio có UI/result rõ ràng.
- [ ] Mỗi file media được finalize/validate trước khi báo SavedLocally.
- [ ] Process death giữa capture/commit có reconcile staging.

### 26.3. iOS session và interruptions

- [ ] Category/mode/options khớp playback/record/video feature.
- [ ] setActive chỉ khi cần, lỗi priority/session được xử lý rõ.
- [ ] NSMicrophoneUsageDescription/NSCameraUsageDescription đúng target nếu API yêu cầu.
- [ ] Runtime mic/camera authorization được kiểm riêng.
- [ ] iOS <=26 legacy interruption bắt đầu/kết thúc/shouldResume được xử lý.
- [ ] iOS 27+ lifecycle notifications được đánh giá theo SDK hỗ trợ.
- [ ] Không double-handle legacy và new observer pathways.
- [ ] UserPause/Stop/asset/account switch chặn resume tự động.
- [ ] Route change headphone disconnect pause để bảo vệ privacy.
- [ ] Route change microphone input không giả samples vẫn hợp lệ.
- [ ] Media services reset tái tạo audio objects nhưng không tự ghi âm lại.
- [ ] Audio background mode chỉ bật cho use case phù hợp, không lách OS.

### 26.4. File, offline và privacy

- [ ] Recording state machine phân biệt Interrupted/Partial/Finalizing/Saved.
- [ ] File staging và metadata có identity ổn định, checksum/validation khi cần.
- [ ] Không coi DB transaction atomic với file rename; có reconcile.
- [ ] Có khả năng xem/nghe lại partial segment trước khi chấp thuận.
- [ ] Timeline có gap khi OS ngắt, không giả audio liên tục.
- [ ] Note + outbox được commit theo business contract.
- [ ] Upload dùng operationID/idempotency và retry an toàn.
- [ ] Server ACK được ghi local rồi mới báo Synced.
- [ ] Quyền mic/ứng dụng/tài khoản được tách riêng.
- [ ] Không để media cache của account A phát ở account B.
- [ ] Telemetry không chứa raw audio, video, transcript, path/token nhạy cảm.
- [ ] File/backup/retention/deletion phù hợp privacy policy thực.

### 26.5. Kiểm thử và release gates

- [ ] Có test matrix Android/iOS/hardware Bluetooth/headphone/call/assistant.
- [ ] Có unit tests cho focus state, delayed callback, user intent, generation.
- [ ] Có test recorder silenced và microphone permission denied.
- [ ] Có test iOS route change, interruption và media services reset.
- [ ] Có file integrity/readback sau process death và disk full.
- [ ] Test simulator và thiết bị thật được phân biệt.
- [ ] Test report có build, OS, device, expected, observed, evidence.
- [ ] Không đánh dấu test PASS nếu chưa chạy thực tế.
- [ ] **Chặn release** nếu audio riêng tư tự chuyển sang loa sau rút headphone.
- [ ] **Chặn release** nếu microphone tự ghi sau gián đoạn/permission denied.
- [ ] **Chặn release** nếu app tuyên bố file đã lưu khi thực tế corrupt/partial chưa xử lý.
- [ ] **Chặn release** nếu resume sai user intent hoặc chơi note/tài khoản cũ.
- [ ] **Chặn release** nếu việc đồng bộ tạo duplicate media hoặc báo server ACK giả.
- [ ] **Chặn release** nếu các API nền tảng cần thiết không tương thích min/target OS.
- [ ] **Chặn release** nếu lỗi cuộc gọi/route khiến app crash-loop và không có recovery.

## 27. Tài liệu chính thức để đối chiếu khi tích hợp

Những trang này dùng để rà **API, phiên bản và điều kiện OS**, không thay chứng cứ kiểm thử trên sản phẩm. Kiểm đúng tài liệu của SDK và build đích trước khi copy mẫu.

**Android**

- [Manage audio focus — Android Developers](https://developer.android.com/media/optimize/audio-focus)
- [AudioFocusRequest API](https://developer.android.com/reference/android/media/AudioFocusRequest)
- [AudioManager API](https://developer.android.com/reference/android/media/AudioManager)
- [Media3 ExoPlayer.Builder và handleAudioFocus](https://developer.android.com/reference/androidx/media3/exoplayer/ExoPlayer.Builder)
- [Sharing audio input / concurrent capture](https://developer.android.com/media/platform/sharing-audio-input)
- [AudioRecordingConfiguration.isClientSilenced](https://developer.android.com/reference/android/media/AudioRecordingConfiguration)
- [Foreground service types, microphone](https://developer.android.com/develop/background-work/services/fgs/service-types)
- [Restrictions starting FGS from background](https://developer.android.com/develop/background-work/services/fgs/restrictions-bg-start)
- [Android permissions](https://developer.android.com/training/permissions/requesting)
- [AudioManager.ACTION_AUDIO_BECOMING_NOISY](https://developer.android.com/reference/android/media/AudioManager#ACTION_AUDIO_BECOMING_NOISY)

**Apple**

- [AVAudioSession — Apple Developer](https://developer.apple.com/documentation/avfaudio/avaudiosession)
- [Handling audio interruptions — Apple Developer](https://developer.apple.com/documentation/avfaudio/handling-audio-interruptions)
- [Responding to audio route changes — Apple Developer](https://developer.apple.com/documentation/avfaudio/responding-to-audio-route-changes)
- [AVAudioSession.setActive](https://developer.apple.com/documentation/avfaudio/avaudiosession/setactive(_:options:))
- [AVAudioSession mediaServicesWereResetNotification](https://developer.apple.com/documentation/avfaudio/avaudiosession/mediaserviceswereresetnotification)
- [AVAudioSession category playback](https://developer.apple.com/documentation/avfaudio/avaudiosession/category-swift.struct/playback)
- [AVCaptureSession — Apple Developer](https://developer.apple.com/documentation/avfoundation/avcapturesession)
- [AVAudioRecorder — Apple Developer](https://developer.apple.com/documentation/avfaudio/avaudiorecorder)
- [App background audio mode](https://developer.apple.com/documentation/xcode/configuring-background-execution-modes)
- [NSMicrophoneUsageDescription](https://developer.apple.com/documentation/bundleresources/information-property-list/nsmicrophoneusagedescription)

**Kết luận:** **Audio focus, audio session và gián đoạn từ hệ thống** không chỉ là bắt một callback rồi pause/play. Android cần chọn AudioFocusRequest/AudioAttributes, hiểu LOSS/GAIN và capture priority; iOS cần cấu hình AVAudioSession, phân biệt interruption/activation, route change và media services reset theo version. Cả hai phải **giữ user intent, không phát lại ngoài ý muốn, bảo vệ microphone và âm thanh riêng tư, xác minh media file sau gián đoạn và đồng bộ bằng dữ liệu bền vững**. Trên ứng dụng FieldNotes, một gián đoạn có thể làm tạm dừng phát hoặc tạo một bản ghi một phần, nhưng **không được biến thành một trạng thái “đã lưu/đã đồng bộ” giả**. Chỉ khi đúng cả chính sách OS, trải nghiệm người dùng và dữ liệu sau restart, thiết kế audio mới có thể coi là đáng tin.





