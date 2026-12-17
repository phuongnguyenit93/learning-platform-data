# Phát âm thanh, video và xử lý trạng thái tải nội dung

> **Chương:** Camera và đa phương tiện  
> **Học phần:** MOBILE_APPLICATION_DEVELOPMENT — thiết kế, kiểm thử và phát hành ứng dụng di động Android/iOS, làm việc với SDK gốc, vòng đời ứng dụng, quyền truy cập, lưu trữ ngoại tuyến và tác vụ nền; đánh giá giải pháp đa nền tảng khi phù hợp.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **tải metadata, tải dữ liệu media, buffering, decoding, rendering và phát thật sự**, thay vì hiển thị một biểu tượng loading cho mọi trường hợp.
2. Mô hình hóa trạng thái **Idle, Preparing, Buffering, Ready, Playing, Paused, Seeking, Ended, Failed** cùng ý định Play/Pause của người dùng.
3. Chọn MP4/progressive, HLS hoặc DASH phù hợp với mục tiêu trải nghiệm và khả năng native player, không xem mọi URL media là tương đương.
4. Dùng **Android Jetpack Media3 ExoPlayer** với `Player.Listener`, `playbackState`, `playWhenReady`, `isPlaying`, error callbacks và UI theo vòng đời.
5. Dùng **iOS AVPlayer/AVPlayerItem** với `status`, `timeControlStatus`, `reasonForWaitingToPlay`, `loadedTimeRanges`, KVO/time observer và SwiftUI VideoPlayer.
6. Thiết kế **loading skeleton, buffering indicator, tiến độ phát, seek bar, nút retry và thông báo lỗi** trung thực với dữ liệu hiện có.
7. Xử lý pause do người dùng, audio focus/interruption, tai nghe bị rút, app foreground/background và chế độ phát nền/Picture in Picture theo chính sách.
8. Phân biệt mạng chậm, URL/token hết hạn, thiếu quyền tài khoản, media không hỗ trợ, file hỏng, DRM và storage full.
9. Đánh giá caching/offline download, expiration, encryption, bản quyền và cách xử lý khi app chưa có nội dung khả dụng ngoại tuyến.
10. Kiểm thử nhiều điều kiện mạng, callback đến muộn, đổi media, seek liên tiếp, error-retry và khả năng truy cập cho người dùng khuyết tật.

## 1. Bối cảnh: video hướng dẫn và ghi âm trên phiếu bảo trì

Trong ứng dụng bảo trì, người dùng mở phiếu #42 và có thể:

- Xem **video hướng dẫn thay bộ lọc** từ backend.
- Nghe **đoạn hướng dẫn bằng âm thanh**.
- Nghe lại **ghi chú giọng nói** đã đính kèm.
- Tạm dừng để thao tác với thiết bị rồi phát tiếp.
- Tiếp tục xem bản hướng dẫn đã tải hợp lệ trong điều kiện không có mạng, nếu sản phẩm hỗ trợ.

Cùng một màn hình có thể gặp bốn tình huống:

~~~text
A. Chạm Phát → vài giây chưa có hình: đang tải, buffering hay lỗi?
B. Video đang phát → mạng yếu → khung hình dừng: paused hay stalled?
C. Chạm Tạm dừng → spinner vẫn quay: app có đang đoán sai trạng thái?
D. Một video có sẵn offline, video khác chưa tải: UI có chỉ rõ khác biệt?
~~~

Nếu dùng một Boolean `isLoading` cho mọi tình huống, giao diện có thể báo **“Đang tải”** sau khi người dùng đã chủ động dừng, hoặc nói **“Đang phát”** khi player chỉ đang chờ buffer.

**Nguyên tắc:** trạng thái tải nội dung và ý định điều khiển của người dùng là **hai trục độc lập**. Chỉ ghép chúng lại ở tầng presentation thành thông điệp có nghĩa.

## 2. Luồng dữ liệu media từ nguồn đến loa hoặc màn hình

~~~mermaid
flowchart LR
    U["User chọn nội dung"] --> R["Repository và quyền truy cập"]
    R --> S["Media source: local file/HTTPS/HLS/DASH"]
    S --> N["Tải bytes và chọn track"]
    N --> B["Demux / buffering"]
    B --> D["Decode audio/video"]
    D --> O["Render video / output audio"]
    O --> U
    N --> E["HTTP/DRM/storage error"]
    D --> E
    E --> R
~~~

Có nhiều điểm trễ:

- Lấy thông tin nội dung và URL ký hạn từ backend.
- DNS/TLS/HTTP redirect và kết nối CDN.
- Tải manifest/playlist, chọn track và phân đoạn media.
- Cấp đủ buffer để bắt đầu hoặc tiếp tục.
- Chuẩn bị decoder, track âm thanh, output surface/video view.
- Chờ audio focus hoặc giải quyết interruption.
- Lưu dữ liệu xuống cache hoặc đọc file local.

**Không kết luận người dùng bị mất mạng chỉ vì chưa thấy hình.** Video có thể chỉ có âm thanh, decoder còn chuẩn bị, DRM chưa cấp license hoặc app đã paused.

## 3. Các định nghĩa nền tảng

| Thuật ngữ | Nghĩa | Có thể suy ra gì? |
|---|---|---|
| **Source resolved** | Có URI/file/playlist và quyền phù hợp | Chưa có dữ liệu phát |
| **Preparing** | Player khởi tạo nguồn, track và metadata | Chưa chắc sẵn sàng phát |
| **Buffering** | Chờ đủ dữ liệu có thể phát tại vị trí hiện tại | Có thể do mạng, seek, cache, source hoặc decoder |
| **Ready** | Player có thể phát ngay từ vị trí hiện tại theo contract | Chưa chắc đang phát vì user có thể paused |
| **Playing** | Media thực sự đang được trình bày/tiến vị trí | Phải xét cả ý định play và suppression |
| **Paused** | Ý định của người dùng/hệ thống là không phát | Không đồng nghĩa hết buffer |
| **Seeking** | Đang chuyển vị trí phát | Có thể chuyển sang buffering rồi ready |
| **Ended** | Phát hết content hoặc playlist theo contract | Không là lỗi |
| **Failed** | Player/network/DRM/decoder báo lỗi | Cần phân loại mới quyết định retry |
| **Downloaded** | Bytes được lưu offline theo policy | Chưa chứng minh giải mã/giấy phép/authorization còn hợp lệ |
| **Cached** | Một số bytes có trong cache | Không đồng nghĩa nội dung đã tải đủ để offline |

**Downloading và buffering khác nhau:** tải file trước để xem offline là một job lưu bền vững; buffering phục vụ playback ngay lúc này. Một cache có thể chỉ giữ các đoạn từng phát, không thể đại diện cho “Đã tải xuống” khi offline.

## 4. Máy trạng thái tổng quát

~~~mermaid
stateDiagram-v2
    [*] --> IDLE
    IDLE --> PREPARING: Chọn media
    PREPARING --> BUFFERING: Source cần thêm dữ liệu
    PREPARING --> READY: Có thể phát ngay
    BUFFERING --> READY: Buffer đáp ứng
    READY --> PLAYING: playRequested và không suppressed
    PLAYING --> PAUSED: Người dùng bấm Tạm dừng
    PAUSED --> PLAYING: Bấm Tiếp tục, đủ buffer
    PAUSED --> BUFFERING: Seek tới vùng chưa có buffer
    PLAYING --> BUFFERING: Hết buffer/stall
    BUFFERING --> PLAYING: Đã đủ buffer + intent còn hợp lệ
    PLAYING --> ENDED: Phát hết
    ENDED --> PREPARING: Replay media khác
    PREPARING --> FAILED: Lỗi
    BUFFERING --> FAILED: Lỗi
    PLAYING --> FAILED: Lỗi
    FAILED --> PREPARING: Thử lại có kiểm soát
    FAILED --> IDLE: Rời màn hình
    PAUSED --> IDLE: Dừng và release
~~~

Sơ đồ là **state machine của ứng dụng**, không phải toàn bộ enum của một SDK. Cần tách ý định `wantsToPlay` khỏi khả năng playback. Ví dụ, **paused trong khi đang buffer** là tổ hợp có thể xuất hiện: player đang chuẩn bị dữ liệu nhưng người dùng không muốn phát ngay.

### State không được nén thành một biến

Một presentation model có thể gồm:

~~~text
PlaybackUiState:
  mediaId
  generation
  phase: idle | preparing | buffering | ready
         | playing | paused | ended | failed
  wantsToPlay: Boolean
  canSeek: Boolean
  isLive: Boolean
  positionMs: Long
  durationMs: Long? (unknown hoặc live => null)
  bufferedPositionMs: Long?
  downloadState: notDownloaded | queued | downloading
                 | completed | failed | expired
  error: domainError?
~~~

`phase` giúp UI hiển thị; `wantsToPlay` giúp retry/resume không tự chạy ngoài ý định. `generation` ngăn callback của media cũ ghi đè nội dung mới.

## 5. Ba câu hỏi trước khi hiển thị spinner

1. **Người dùng đang muốn phát hay dừng?** Nếu chủ động paused, thường không hiển thị spinner toàn màn hình chỉ vì player nền vẫn fetch bytes.
2. **Player đang có khả năng phát ngay không?** Nếu chưa, hiện thông báo preparing/buffering hoặc trạng thái chờ rõ ràng.
3. **Đã có lỗi/chờ quyền/không có network không?** Nếu lỗi có mã xác định, hiển thị khả năng phục hồi thay vì spinner vô hạn.

| Player state | User intent | Trạng thái UI nên ưu tiên |
|---|---|---|
| Preparing | Play | Đang chuẩn bị nội dung |
| Buffering | Play | Đang tải để tiếp tục phát |
| Ready | Play | Đang phát nếu player xác nhận thực sự phát |
| Ready | Pause | Đã tạm dừng |
| Buffering | Pause | Đã tạm dừng; có thể cho biết đang chuẩn bị |
| Ended | Bất kỳ | Đã phát hết, nút Phát lại |
| Failed | Bất kỳ | Lỗi cụ thể và lựa chọn Thử lại |
| No source | Bất kỳ | Chưa có nội dung, không hiển thị loading vĩnh viễn |

**Không dùng duration == 0 để khẳng định media tải lỗi.** Với live stream/metadata chưa có, duration có thể unknown hoặc thay đổi theo timeline.

## 6. Âm thanh và video khác nhau ở chỗ nào?

Audio playback cần xử lý:

- Audio focus/audio session và interruptions.
- Tuyến output: loa, tai nghe có dây/Bluetooth, AirPlay.
- Điều khiển trên lock screen, headset hoặc hệ thống nếu sản phẩm hỗ trợ.
- Tiếp tục trong background chỉ khi hợp lý và đúng OS policy.
- Artwork, title, accessibility của nút play/seek.

Video playback còn có:

- Surface/video renderer, aspect ratio và khung hình đầu tiên.
- Fullscreen, xoay màn hình, Picture in Picture.
- Subtitle/closed captions, audio description.
- Chuyển độ phân giải, HDR/SDR, decoder hardware/software.
- Tách âm thanh còn phát với hình chưa có; không hứa video đang hiển thị chỉ từ audio output.
- Tối ưu data usage và quyền xem video theo tài khoản.

Một audio file có thể cần buffer như video, nhưng không được hiển thị khung hình đen kèm spinner che toàn màn hình thay cho controls phù hợp.

## 7. Progressive MP4, HLS và DASH: chọn nguồn đúng

| Nguồn | Cách truyền | Ưu điểm | Hạn chế |
|---|---|---|---|
| **Progressive MP4/MP3** | Một file/URL; player có thể đọc từng byte/range | Đơn giản, phù hợp file ngắn hoặc local | Seek/bitrate adaptability tùy server/player/file layout |
| **HLS (.m3u8)** | Manifest + các phân đoạn/variants | Adaptive bitrate, phổ biến trên iOS và Android | Nhiều request, playlist/segment validation |
| **MPEG-DASH (.mpd)** | Manifest + media segments | Adaptive streaming mạnh trên Android Media3 và nhiều nền tảng | AVPlayer native iOS không mặc định là DASH player tổng quát |
| **Local file** | URI/path trong sandbox hoặc provider | Có thể phát không cần mạng khi đủ bytes/codec/license | Quản lý file, permissions, encryption, dung lượng |

### Khả năng hỗ trợ nền tảng

- **Android Media3 ExoPlayer** hỗ trợ progressive, HLS và DASH thông qua module/type thích hợp.
- **iOS AVPlayer** hỗ trợ HLS và nhiều định dạng file phổ biến. Không tự giả định URL DASH `.mpd` sẽ phát bằng AVPlayer nếu không có giải pháp hỗ trợ riêng.
- Container MP4 không bảo đảm codec bên trong phù hợp. Phải xét codec/profile/level, sample rate, DRM và phần cứng.

### Ví dụ chính sách

Video hướng dẫn bảo trì dài 8 phút, cần nhiều tốc độ mạng: cân nhắc HLS trên cả hai nền tảng. Đoạn audio ghi chú ngắn với quyền truy cập riêng: có thể dùng HTTPS file progressive hoặc file local nếu codec và security policy phù hợp. **Không coi đây là benchmark hay quyết định sản phẩm bắt buộc**; đo kích thước, start latency, quality và chi phí thực tế.

## 8. HTTP và network: tải được URL chưa chắc phát được

Một media endpoint phải phù hợp:

- HTTPS/TLS và certificate/trust đúng.
- Authorization/token/URL ký có hiệu lực.
- Content-Type phù hợp hoặc được player chỉ định MIME đúng khi cần.
- Redirect được server/CDN cho phép; tránh làm rò Bearer token sang host không tin cậy.
- Byte-range behavior cho progressive seeking khi cần.
- Manifest và segment URLs có thể được lấy với quyền hợp lệ.
- Cache-Control/ETag/expiry tương thích chính sách riêng tư.
- Response 200/206/304/401/403/404/416/429/5xx được hiểu theo contract và nơi request xảy ra.
- Máy có thể báo connected nhưng mạng captive portal, DNS failure hoặc proxy/CDN trả trang HTML.

### HTTP Range và seek

Một request ví dụ:

~~~http
GET /media/tutorial-42.mp4 HTTP/1.1
Range: bytes=1000000-
Authorization: Bearer <redacted>
~~~

Server có thể trả `206 Partial Content` khi xử lý range hợp lệ hoặc `200 OK` trong một số trường hợp không phục vụ range. Nếu client đòi một phạm vi không thỏa, có thể nhận `416 Range Not Satisfiable`. **Không hardcode rằng mọi request seek phải trả 206**; dùng media player được hỗ trợ và test với server thật.

### Phân loại lỗi

- **401/403:** vấn đề xác thực/quyền theo backend; không retry vô hạn như mất mạng.
- **404:** URL/tài nguyên không có trong phạm vi truy cập; refresh catalog/metadata theo contract.
- **429:** rate limit, tuân Retry-After khi có.
- **5xx/timeout:** có thể tạm thời; retry giới hạn.
- **Codec/DRM failure:** đổi chất lượng thấp hơn không nhất thiết giải quyết được.
- **Storage full khi download:** không báo “mạng yếu” nếu file system mới là nguyên nhân.

## 9. Adaptive bitrate, buffering và điều kiện mạng

HLS/DASH có thể chọn biến thể chất lượng theo bandwidth estimate, buffer health, decoder/device capability và track selection policy. **ABR không bảo đảm không bao giờ stall**:

~~~text
Mạng tốt → 1080p → playback mượt
Mạng giảm → buffer cạn → BUFFERING
Player chuyển variant thấp hơn nếu nguồn hỗ trợ
Buffer đủ → READY/PLAYING
~~~

Một số yếu tố làm stall:

- Jitter/cold cache/CDN latency dù throughput trung bình cao.
- DNS/TLS handshake hoặc token segment hết hạn.
- Seek tới đoạn chưa có buffer.
- Decoder không theo kịp hoặc render bị nghẽn.
- Máy quá nóng/tốn pin, chuyển app/background.
- Manifest thiếu segment hoặc response sai MIME.
- Network chuyển Wi-Fi ↔ cellular, packet loss.

### Người dùng cần thấy gì?

- Startup loading có thể hiện poster + spinner ngắn.
- Rebuffer trong lúc phát: giữ khung hình/controls, báo **“Đang tải để tiếp tục”**.
- Nếu timeout hoặc terminal error: dừng spinner, hiện **Thử lại** cùng lựa chọn chất lượng thấp hơn/tải offline khi được hỗ trợ.
- Nếu user paused: thể hiện Pause, không tự resume sau khi buffer sẵn sàng.
- Không dùng tốc độ mạng đo từ một request làm kết luận mọi segment sẽ tải ổn.

## 10. Thiết kế điều khiển playback và loading UI

Một màn hình tốt có thể có:

~~~text
┌──────────────────────────────────┐
│  [Khung video / ảnh poster]       │
│  Đang tải để tiếp tục phát...     │
│                                  │
│  [Lùi 10s] [Tạm dừng] [Tiến 10s] │
│  01:23  ▰▰▰▱▱▱▱▱  08:00          │
│  Phụ đề  •  Tốc độ  •  Chất lượng  │
│  Nếu lỗi: [Thử lại] [Xem hướng dẫn text] │
└──────────────────────────────────┘
~~~

Nội dung có thể phóng to/sắp lại với font scale lớn; nút play/pause cần accessible label. Với audio có thể dùng artwork/visualizer trung tính, không cần video surface.

### Loading có thời gian tồn tại hữu hạn

Một spinner không được chạy vô hạn khi:

- Server trả terminal 403/404.
- Player báo lỗi giải mã không thể khôi phục.
- Người dùng đã đóng màn hình.
- Media ID bị thay.
- Retry budget hết.
- Nguồn chưa được cung cấp do quyền nội bộ.

Khi trạng thái không chắc chắn, cho người dùng đường dừng/quay lại. Các timeout UX nên được **thiết kế và đo thực tế**, không tự gán mọi người dùng một giới hạn cứng không có evidence.
## 11. Android: chọn Media3 ExoPlayer thay vì tự dựng network decoder

**Jetpack Media3** cung cấp `ExoPlayer` triển khai giao diện `Player`, tích hợp những chức năng như progressive playback, HLS/DASH với module thích hợp, track selection, buffering và callbacks. Đối với app Android hiện đại, đây thường là điểm khởi đầu phù hợp hơn việc tự xây downloader + decoder + AudioTrack.

### Các thành phần thường dùng

| Module/lớp | Vai trò |
|---|---|
| `media3-exoplayer` / `ExoPlayer` | Engine chuẩn bị và phát media |
| `media3-common` / `Player`, `MediaItem`, `C` | Hợp đồng trạng thái, media model, constants |
| `media3-ui` / `PlayerView` | Surface video, controls, buffering UI theo cấu hình |
| `media3-session` / `MediaSession`, `MediaSessionService` | Tích hợp system media controls, background playback khi cần |
| `media3-exoplayer-hls` | HLS support theo dependency/module/version |
| `media3-exoplayer-dash` | DASH support theo dependency/module/version |
| Media3 cache/offline components | Cache/DownloadManager/DownloadService và lưu offline theo policy |

**Thận trọng phiên bản:** đặt các dependency Media3 cùng phiên bản tương thích với dự án; API và packaging có thể thay đổi. Không dùng package ExoPlayer cũ chung với Media3 mới một cách tùy tiện. Xem tài liệu chính thức ở cuối bài.

### AndroidManifest cho media qua HTTPS

~~~xml
<manifest xmlns:android="http://schemas.android.com/apk/res/android">
    <uses-permission
        android:name="android.permission.INTERNET" />
    <application>
        <!-- Các Activity/Service có thật do dự án khai báo. -->
    </application>
</manifest>
~~~

`INTERNET` là normal permission, **không cần runtime dialog**. Nếu nội dung được chọn từ Android Photo Picker hoặc file trong app-private storage, quyền URI hoặc storage lifecycle có yêu cầu khác. Không xin camera/microphone chỉ để **phát lại** video/âm thanh.

## 12. Kotlin: tạo ExoPlayer, chuẩn bị MediaItem và release

Ví dụ tối giản cho màn hình xem video hướng dẫn:

~~~kotlin
import android.content.Context
import android.net.Uri
import androidx.media3.common.MediaItem
import androidx.media3.exoplayer.ExoPlayer

class TutorialPlayerOwner(
    context: Context
) {
    private val playerInternal = ExoPlayer.Builder(
        context.applicationContext
    ).build()

    val player: ExoPlayer get() = playerInternal

    fun load(
        url: String,
        autoplay: Boolean = false
    ) {
        playerInternal.setMediaItem(
            MediaItem.fromUri(Uri.parse(url))
        )
        playerInternal.playWhenReady = autoplay
        playerInternal.prepare()
    }

    fun play() = playerInternal.play()

    fun pause() = playerInternal.pause()

    fun release() = playerInternal.release()
}
~~~

**Điều kiện:** URL là nguồn được server/app cho phép; project có Media3 modules tương ứng, mạng và decoder phù hợp. `MediaItem.fromUri()` đơn giản thích hợp khi URI đủ để player nhận biết source. Với HLS/DASH không có extension rõ, cấu hình MIME đúng hoặc `MediaSource` tương ứng để tránh nhận diện sai.

### Quy tắc owner

- Một player owner được tạo ở scope **rõ ràng**: một màn hình ngắn hạn hoặc service có media session cho playback nền.
- Không tạo player mới mỗi lần Composable recomposes.
- Gọi `release()` đúng một lần ở cuối lifecycle, không giữ Activity/View reference trong singleton vô tình.
- Nếu player dùng ở một MediaSessionService, không release chỉ vì View bị đóng; service quyết định vòng đời phát.
- Nếu sản phẩm chỉ phát video foreground, khi app background có thể pause/release theo lifecycle và chính sách.
- Với callback mạng trả về sau khi user đổi media, kiểm tra **mediaId/generation** trước khi set source mới.

## 13. Player.Listener: bốn trạng thái chưa đủ để biết đang phát

Media3 `Player` có các trạng thái:

- `STATE_IDLE`: chưa chuẩn bị hoặc đã được reset/dừng, không nhất thiết là lỗi.
- `STATE_BUFFERING`: chưa thể phát ngay ở vị trí hiện tại; thường đang cần dữ liệu.
- `STATE_READY`: có thể phát ngay từ vị trí hiện tại.
- `STATE_ENDED`: đã tới cuối media/playlist.

Ngoài `playbackState`, còn có:

- `playWhenReady`: ý định tiếp tục phát.
- `playbackSuppressionReason`: lý do hệ thống/player chưa cho playback dù user muốn.
- `isPlaying`: phản ánh điều kiện playback thực sự: READY + playWhenReady + không suppressed.
- `playerError`: lỗi playback hiện được player ghi nhận theo contract.

**`STATE_READY` không đồng nghĩa “đang phát”**. User có thể bấm Pause khi player đã sẵn sàng; gọi `isPlaying` là cách ngắn gọn hơn để biết đang trình bày media.

### Listener cung cấp snapshot

~~~kotlin
import androidx.media3.common.PlaybackException
import androidx.media3.common.Player

data class PlaybackSnapshot(
    val playbackState: Int,
    val playWhenReady: Boolean,
    val isPlaying: Boolean,
    val errorCodeName: String?
)

fun snapshotOf(player: Player): PlaybackSnapshot =
    PlaybackSnapshot(
        playbackState = player.playbackState,
        playWhenReady = player.playWhenReady,
        isPlaying = player.isPlaying,
        errorCodeName = player.playerError?.errorCodeName
    )

fun attachPlaybackObserver(
    player: Player,
    onSnapshot: (PlaybackSnapshot) -> Unit
): Player.Listener {
    val listener = object : Player.Listener {
        override fun onPlaybackStateChanged(
            playbackState: Int
        ) {
            onSnapshot(snapshotOf(player))
        }

        override fun onIsPlayingChanged(
            isPlaying: Boolean
        ) {
            onSnapshot(snapshotOf(player))
        }

        override fun onPlayWhenReadyChanged(
            playWhenReady: Boolean,
            reason: Int
        ) {
            onSnapshot(snapshotOf(player))
        }

        override fun onPlayerError(error: PlaybackException) {
            onSnapshot(snapshotOf(player))
        }
    }

    player.addListener(listener)
    onSnapshot(snapshotOf(player))
    return listener
}
~~~

Caller **phải** `removeListener(listener)` khi không còn quan sát hoặc owner bị release. Đây là model state tối thiểu, chưa có buffered position/duration/tracks/seek hoặc xử lý báo lỗi chi tiết.

### Khi phát lỗi thì sao?

`onPlayerError` thường đi cùng việc player chuyển khỏi trạng thái phát; điều quan trọng là **hiển thị lỗi từ callback/error code** chứ không suy “IDLE = network error”. Player có thể về IDLE vì người dùng stop hoặc media chưa prepare.

## 14. Android Compose: PlayerView và lifecycle không tạo lại player tùy tiện

Giả sử màn hình chỉ phát foreground video và không cần notification/background service:

~~~kotlin
import androidx.compose.runtime.Composable
import androidx.compose.runtime.DisposableEffect
import androidx.compose.runtime.LaunchedEffect
import androidx.compose.runtime.remember
import androidx.compose.ui.Modifier
import androidx.compose.ui.platform.LocalContext
import androidx.compose.ui.viewinterop.AndroidView
import androidx.lifecycle.Lifecycle
import androidx.lifecycle.LifecycleEventObserver
import androidx.lifecycle.compose.LocalLifecycleOwner
import androidx.media3.common.MediaItem
import androidx.media3.exoplayer.ExoPlayer
import androidx.media3.ui.PlayerView

@Composable
fun TutorialVideo(
    mediaId: String,
    mediaUrl: String,
    modifier: Modifier = Modifier
) {
    val context = LocalContext.current.applicationContext
    val lifecycleOwner = LocalLifecycleOwner.current

    val player = remember {
        ExoPlayer.Builder(context).build()
    }

    DisposableEffect(player) {
        onDispose {
            player.release()
        }
    }

    DisposableEffect(player, lifecycleOwner) {
        val observer = LifecycleEventObserver { _, event ->
            if (event == Lifecycle.Event.ON_STOP) {
                player.pause()
            }
        }

        lifecycleOwner.lifecycle.addObserver(observer)

        onDispose {
            lifecycleOwner.lifecycle.removeObserver(observer)
        }
    }

    LaunchedEffect(mediaId, mediaUrl, player) {
        player.setMediaItem(MediaItem.fromUri(mediaUrl))
        player.playWhenReady = false
        player.prepare()
    }

    AndroidView(
        factory = { ctx ->
            PlayerView(ctx).apply { this.player = player }
        },
        update = { view ->
            view.player = player
        },
        modifier = modifier
    )
}
~~~

**Giới hạn có chủ ý:** màn hình không autoplay, không lưu position xuyên recreation, không có MediaSessionService. Khi `ON_STOP`, app pause để tránh âm thanh chạy nền ngoài kỳ vọng. Tùy Compose/Lifecycle version có thể phải import `LocalLifecycleOwner` từ package lifecycle-compose tương ứng; đối chiếu dependency hiện dùng. Với player được ViewModel/service sở hữu, **không tạo/release player trong composable theo mẫu này** mà dùng owner thực tế.

### Chú ý dispose PlayerView

Nếu View còn giữ player reference sau khi owner release, nên detach `view.player = null` khi View rời composition theo UI integration/lifecycle phù hợp; tránh leak surfaces. Khi sử dụng `AndroidView` API có `onRelease`, có thể cleanup view riêng. Đừng gọi `unbindAll` hay release một player thuộc media session khác từ một UI không sở hữu nó.

### Lỗi thường gặp

~~~kotlin
@Composable
fun WrongPlayer(url: String) {
    val player = ExoPlayer.Builder(
        LocalContext.current
    ).build()
    player.setMediaItem(MediaItem.fromUri(url))
    player.prepare()
    player.play()
    // Sai: mỗi recomposition có thể tạo một player khác,
    // không có release, gây phát trùng và giữ decoder.
}
~~~

**Tạo player cần owner/lifecycle rõ ràng**, không phải side effect ngẫu nhiên trong thân `@Composable`.

## 15. Ánh xạ Media3 sang UI: buffering và pause không giống nhau

Một reducer thuần:

~~~kotlin
enum class PlaybackPhase {
    IDLE,
    PREPARING,
    BUFFERING,
    READY_PAUSED,
    PLAYING,
    ENDED,
    FAILED
}

fun phaseOf(
    player: Player
): PlaybackPhase = when {
    player.playerError != null ->
        PlaybackPhase.FAILED

    player.playbackState == Player.STATE_ENDED ->
        PlaybackPhase.ENDED

    player.playbackState == Player.STATE_IDLE ->
        PlaybackPhase.IDLE

    player.playbackState == Player.STATE_BUFFERING &&
        player.playWhenReady ->
        PlaybackPhase.BUFFERING

    player.playbackState == Player.STATE_READY &&
        player.isPlaying ->
        PlaybackPhase.PLAYING

    player.playbackState == Player.STATE_READY ->
        PlaybackPhase.READY_PAUSED

    else -> PlaybackPhase.PREPARING
}
~~~

**Giới hạn:** `STATE_BUFFERING` + `playWhenReady=false` được gộp vào PREPARING trong reducer đơn giản; trong app thật nên hiển thị “Đã tạm dừng — đang chuẩn bị dữ liệu” thay vì tự bật spinner lớn. `playbackSuppressionReason` giúp giải thích trạng thái READY nhưng không phát khi user vẫn muốn Play.

### UI đầy đủ cần hai đầu vào

~~~text
Presentation =
  derive(player state, play intent, lifecycle, download state,
         entitlement, media identity, display mode)
~~~

Không chỉ `derive(player.playbackState)`. Khi không có source URL vì token quá hạn, UI cần hiển thị **Cần xác thực lại nội dung** trước khi khởi tạo ExoPlayer.

## 16. Tiến độ phát, thời lượng và buffered position

Các thuộc tính Media3 có thể đọc từ player:

- `currentPosition`: vị trí phát hiện tại tính bằng milliseconds.
- `duration`: tổng thời lượng hoặc `C.TIME_UNSET` nếu chưa biết.
- `bufferedPosition`: vị trí đã buffer tính theo timeline đang phát.
- `currentMediaItemIndex`: index trong playlist.
- `isCurrentMediaItemLive`: nội dung đang phát live theo thông tin player.

### Hàm format có kiểm tra unknown

~~~kotlin
import androidx.media3.common.C
import androidx.media3.common.Player
import kotlin.math.max

data class TimelineUi(
    val positionMs: Long,
    val durationMs: Long?,
    val bufferedMs: Long?
)

fun readTimeline(player: Player): TimelineUi {
    val duration = player.duration
        .takeIf { it != C.TIME_UNSET && it >= 0 }

    val position = max(0L, player.currentPosition)
    val buffered = player.bufferedPosition
        .takeIf { it >= 0 && it != C.TIME_UNSET }

    return TimelineUi(
        positionMs = position,
        durationMs = duration,
        bufferedMs = buffered
    )
}
~~~

### Lỗi khi tính phần trăm

**Không làm:**

~~~kotlin
val percent = player.currentPosition * 100 /
    player.duration
~~~

Nếu `duration == C.TIME_UNSET`, duration bằng 0 hoặc live timeline biến động, biểu thức có thể cho kết quả sai hoặc exception. Dùng duration dương, xác định mới tính:

~~~kotlin
fun progressFraction(timeline: TimelineUi): Float? {
    val duration = timeline.durationMs
        ?: return null

    if (duration <= 0L) return null

    return (
        timeline.positionMs.toDouble() / duration.toDouble()
    ).coerceIn(0.0, 1.0).toFloat()
}
~~~

Không tự suy `bufferedPosition - currentPosition` luôn là lượng dữ liệu đã tải đủ để offline. Timeline position và download bytes là hai đo lường khác nhau.

### Cập nhật thời gian

`Player.Listener` thông báo state/events, **không tự phát một callback cho mỗi mili giây tiến độ**. Có thể dùng UI ticker định kỳ khi màn hình đang hiển thị (ví dụ 250–1000 ms theo UX) để đọc `currentPosition`, và dừng ticker khi màn hình không còn quan tâm. Không polling 60 lần/giây chỉ để hiện timestamp nếu không cần.

## 17. Seek, replay, đổi tốc độ và live stream

Khi user kéo seek bar:

1. Giới hạn vị trí trong timeline có thể seek.
2. Tạm thể hiện preview vị trí kéo, tránh phát hàng trăm lệnh seek/giây nếu UI không cần.
3. Gọi `seekTo(positionMs)` khi user commit hoặc throttle hợp lý.
4. Chờ player chuyển READY/BUFFERING theo dữ liệu ở vị trí mới.
5. Nếu user chủ động paused trước seek, **đừng tự play** sau khi buffer xong.
6. Với live, không dùng duration không xác định để tính phần trăm VOD.
7. Khi có playlist, lưu riêng `mediaId`, item index và position, không trộn thời gian hai video.

Một thao tác replay trên VOD:

~~~kotlin
fun replay(player: Player) {
    player.seekTo(0L)
    player.play()
}
~~~

**Điều kiện:** media VOD được phép seek tới 0; live stream có sliding window, replay behavior khác và phải dựa trên timeline/seekable range. Nếu nguồn/entitlement đã hết hạn, phải refresh hợp lệ trước khi replay.

### Playback speed

Trong Media3 có `setPlaybackSpeed(...)` hoặc PlaybackParameters tùy API. Không áp tốc độ 2x cho mọi nội dung nếu làm méo âm thanh hoặc trái yêu cầu đào tạo. UI nên nêu tốc độ đang chọn và giữ lựa chọn theo content/feature policy.

## 18. Android: phân loại lỗi, không retry mọi thứ giống nhau

`PlaybackException` có error codes như nhóm I/O, decoder, rendering và DRM. Các code cụ thể theo Media3 version; dùng `error.errorCodeName` cho diagnostics và ánh xạ domain theo cấu trúc có thể kiểm thử.

| Nhóm | Ví dụ | Retry đúng? |
|---|---|---|
| DNS/timeout/connection reset | Mạng ngắt tạm | Có, giới hạn/backoff và giữ media identity |
| HTTP 401/403 | Hết phiên hoặc thiếu quyền | Refresh auth theo contract; dừng khi 403 terminal |
| HTTP 404/410 | Nội dung không còn/URL hết hạn | Refresh catalog/URL hợp lệ; không lặp URL cũ vô hạn |
| HTTP 429 | Rate limit | Tôn trọng Retry-After nếu có |
| HTTP 5xx | Máy chủ/CDN lỗi tạm | Retry có giới hạn, chọn fallback |
| Decoder unsupported | Codec/profile/device không hỗ trợ | Không retry network như lỗi timeout |
| DRM/license | Giấy phép không hợp lệ/hết hạn | Theo entitlement/license flow |
| Source malformed | Playlist/segment hỏng | Báo lỗi, đổi nguồn nếu được phép |
| No storage | Download/caching bị đầy | Dọn cache/giải phóng dung lượng; không báo chỉ do mạng |

Một người dùng đang offline có thể vẫn phát file local hợp lệ; **không nên kiểm tra mạng rồi chặn mọi playback vô điều kiện**. Ngược lại, đã có mạng không chứng minh URL vẫn được cấp quyền.

### Phân loại theo nguyên nhân

~~~text
PLAYER_ERROR
  ├─ SOURCE_IO → kiểm tra HTTP status và network
  ├─ DECODING/RENDERING → thiết bị/codec/output
  ├─ DRM → entitlement/license
  ├─ PERMISSION/URI → grant/storage
  └─ UNKNOWN → thông điệp trung tính + diagnostics
~~~

**Không hiển thị stack trace hay header Authorization** cho người dùng. Log production nên ẩn URL ký, account token và media nội dung nhạy cảm.

## 19. Android: audio focus, tai nghe bị rút và không phát ngoài ý định

Audio có thể bị gián đoạn bởi cuộc gọi, chỉ đường, ứng dụng âm thanh khác hoặc route thay đổi.

Một setup Media3 minh họa:

~~~kotlin
import androidx.media3.common.AudioAttributes
import androidx.media3.common.C
import androidx.media3.exoplayer.ExoPlayer

val attributes = AudioAttributes.Builder()
    .setUsage(C.USAGE_MEDIA)
    .setContentType(C.AUDIO_CONTENT_TYPE_SPEECH)
    .build()

val player = ExoPlayer.Builder(context)
    .build()
    .apply {
        setAudioAttributes(attributes, true)
        setHandleAudioBecomingNoisy(true)
    }
~~~

`setAudioAttributes(..., true)` yêu cầu player phối hợp audio focus theo Media3 implementation; `setHandleAudioBecomingNoisy(true)` hỗ trợ xử lý khi output route trở nên không phù hợp, ví dụ rút tai nghe. **Không tự coi đây là xử lý hoàn chỉnh mọi loại Bluetooth/car audio/notification policy**.

### Chính sách nên quyết định trước

- Video hướng dẫn foreground: thường tạm dừng khi app bị background nếu không có chức năng nghe nền.
- Audio hướng dẫn được user bật rõ: có thể cho phát nền nếu đã triển khai MediaSessionService và đúng OS policy.
- Audio note riêng tư: không tự chuyển sang loa ngoài sau khi rút tai nghe nếu gây rò rỉ nội dung; cần cân nhắc pause.
- Khi mất audio focus tạm thời: pause/duck theo loại nội dung và framework, chỉ auto-resume khi ý định vẫn hợp lệ.
- Người dùng bấm Pause phải thắng auto-resume. Callback focus gain không được ghi đè lựa chọn đó.
- Nếu user logout hoặc nội dung bị thu hồi quyền, chặn playback tiếp theo theo security/retention policy.

## 20. Android MediaSession và playback ở background

**Có UI player trong Activity không có nghĩa âm thanh tiếp tục an toàn khi app background.**

Khi sản phẩm thực sự cần playback nền/lockscreen controls (ví dụ nghe hướng dẫn âm thanh khi làm việc), cân nhắc:

~~~text
UI Activity/Compose
      ↓ MediaController
MediaSessionService
      ↓ MediaSession
ExoPlayer
      ↓
Audio focus / lockscreen / headset / notification
~~~

- Dùng Media3 `MediaSession` để hệ thống và thiết bị điều khiển playback.
- Service có lifecycle/foreground-service/notification policy tương ứng với target Android version.
- Quản lý session khi logout và content entitlement bị thu hồi.
- Không giữ một player chạy nền chỉ để lưu video đã xem khi user đóng màn hình.
- Nếu không cần background playback, **đơn giản hơn là pause/release theo lifecycle**.

Không tự thiết kế một notification không có nút dừng hoặc service bất tử. Phải xem các giới hạn Android foreground service và media playback hiện hành.

## 21. Android: cache và tải offline đúng nghĩa

**Cache playback** và **download offline** không phải một khái niệm.

### Cache tạm phục vụ phát

Có thể dùng Media3 `SimpleCache` và `CacheDataSource.Factory` với cache directory/evictor, áp dụng đúng data source architecture. Cache giúp giảm tải khi phát lại nhưng:

- Các đoạn chưa xem có thể chưa tồn tại.
- Eviction có thể xóa cached bytes.
- Dữ liệu protected cần chính sách mã hóa, account scoping và expiry.
- Không để hai SimpleCache instances cùng chiếm cùng thư mục gây conflict.
- Không đồng nhất “đã cache 30% của một video” với “offline-ready”.
- Nếu file source yêu cầu DRM license, bytes không đủ để phát khi license hết hạn.

### DownloadMedia và quản lý queue

Media3 có các thành phần `DownloadManager`, `DownloadService`, `DownloadRequest` và các helper tương ứng theo version. Một workflow offline:

~~~mermaid
flowchart TD
    A["User bấm Tải xuống"] --> B["Kiểm tra quyền, dung lượng, data policy"]
    B --> C["Tạo download request theo mediaId"]
    C --> D["DownloadService/Manager ghi segments và metadata"]
    D --> E{"Đã hoàn tất theo source/track?"}
    E -->|"Chưa"| F["Queued/Downloading/Paused/Failed + retry"]
    E -->|"Rồi"| G["Kiểm tra file/DRM/license và đánh dấu offline-ready"]
    G --> H["Playback chọn local/downloaded source hợp lệ"]
    H --> I["Logout/expiry/retention: xóa hoặc khóa cache phù hợp"]
~~~

### Khi nào được nói “Đã tải xong”?

Chỉ khi toàn bộ phần media **cần cho playback đã chọn** có dữ liệu hợp lệ, được download manager xác nhận, và quyền/DRM được xử lý theo policy. Một manifest đã tải nhưng segments chưa đủ **không** là offline video hoàn chỉnh.

### Bản quyền/DRM

Không tự tải, trích xuất hoặc giải mã nội dung trái quyền sở hữu, license hay entitlement. Media3 hỗ trợ DRM theo platform/SDK khi cấu hình hợp lệ, nhưng **không tự đảm bảo offline license**. Với nội dung đào tạo nội bộ, retention và chia sẻ file được backend/app policy quyết định.
## 22. iOS: AVPlayer và AVPlayerItem

Trên iOS, **AVPlayer** điều khiển việc phát; **AVPlayerItem** đại diện một nội dung và trạng thái chuẩn bị dữ liệu; **AVURLAsset** biểu diễn tài nguyên media; **VideoPlayer** của SwiftUI hoặc **AVPlayerViewController** của AVKit đảm nhiệm phần giao diện. **AVAudioSession** điều phối cách audio tương tác với hệ thống và ứng dụng khác.

~~~swift
import AVFoundation

let url = URL(
    string: "https://media.example.test/tutorials/42/index.m3u8"
)!

let item = AVPlayerItem(url: url)
let player = AVPlayer(playerItem: item)

// Chỉ gọi khi người dùng chọn phát:
player.play()
~~~

URL chỉ là placeholder đào tạo, không có dữ liệu thực để phát. `play()` biểu thị yêu cầu phát, **không chứng minh frame hay sample đầu tiên đã được trình bày**.

### Không chọn nhầm lớp

- `AVAudioPlayer` thích hợp một số tệp audio cục bộ; đừng suy nó thay thế AVPlayer streaming HLS.
- `AVPlayer` và `AVPlayerItem` **không tự vẽ video**; gắn vào VideoPlayer, AVPlayerViewController hoặc AVPlayerLayer.
- `AVPlayerLayer` không cung cấp transport controls sẵn có; nếu tự dựng controls cần giải quyết accessibility, seek và loading.
- Một URL `DASH .mpd` không mặc định tương thích với native AVPlayer.
- Một video có tiếng nhưng không có frame có thể do output layer/format, không nhất thiết buffer lỗi.

## 23. Item.status và Player.timeControlStatus là hai trạng thái khác nhau

### AVPlayerItem.status

| Giá trị | Diễn giải |
|---|---|
| `.unknown` | Chưa đủ dữ liệu/metadata để biết item sẵn sàng |
| `.readyToPlay` | Item sẵn sàng cho playback theo contract |
| `.failed` | Item chuẩn bị/phát thất bại; xem `item.error` |

### AVPlayer.timeControlStatus

| Giá trị | Diễn giải |
|---|---|
| `.paused` | Player đang tạm dừng |
| `.waitingToPlayAtSpecifiedRate` | Chờ đủ điều kiện để bắt đầu/tiếp tục |
| `.playing` | Player đang phát |

Khi player ở trạng thái waiting, `reasonForWaitingToPlay` có thể giúp phân biệt `.toMinimizeStalls`, `.noItemToPlay` và `.evaluatingBufferingRate`.

**Không tự suy mọi lần `waitingToPlayAtSpecifiedRate` đều do mạng.** AVPlayer cũng có thể chờ vì chưa có item hoặc đang đánh giá khả năng buffer.

| item.status | timeControlStatus | UI |
|---|---|---|
| unknown | paused/waiting | Đang chuẩn bị hoặc chưa chọn nội dung |
| readyToPlay | paused | Sẵn sàng nhưng đang tạm dừng |
| readyToPlay | waiting | Đang chờ phát, xem reason |
| readyToPlay | playing | Đang phát |
| failed | bất kỳ | Lỗi item, có recovery |

AVPlayer không có timeControlStatus `ended`. Cần theo dõi sự kiện **item phát hết** tương ứng với item đang hiện hành.

## 24. KVO: quan sát state nhưng phải hủy theo vòng đời

`AVPlayerItem.status`, `AVPlayer.timeControlStatus` và `AVPlayer.reasonForWaitingToPlay` hỗ trợ **Key-Value Observing (KVO)**.

~~~swift
import AVFoundation
import Foundation

final class PlaybackKvoOwner {
    private var observations: [NSKeyValueObservation] = []
    var onChanged: (() -> Void)?

    func observe(player: AVPlayer, item: AVPlayerItem) {
        stop()

        observations.append(
            item.observe(\.status, options: [.initial, .new]) {
                [weak self] _, _ in
                self?.onChanged?()
            }
        )

        observations.append(
            player.observe(
                \.timeControlStatus,
                options: [.initial, .new]
            ) { [weak self] _, _ in
                self?.onChanged?()
            }
        )
    }

    func stop() {
        observations.removeAll()
    }

    deinit {
        stop()
    }
}
~~~

**Điều kiện:** đây là ví dụ sở hữu KVO tokens. Callback quan sát có thể xuất hiện trên thread khác; owner **phải chuyển việc cập nhật `@Published`/SwiftUI state lên MainActor/main queue**. Với Swift strict concurrency, cần đóng gói actor isolation theo compiler và SDK thực tế. Không sửa UI trực tiếp từ callback tùy ý.

Khi `currentItem` thay, phải dừng observation của item cũ và gắn item mới. Nếu không, status của video #42 có thể làm video #99 hiện “Đã phát hết” hoặc “Lỗi”.

## 25. SwiftUI VideoPlayer cho trường hợp foreground đơn giản

~~~swift
import AVKit
import SwiftUI

struct TutorialPlayerView: View {
    let url: URL

    @State private var player = AVPlayer()

    var body: some View {
        VideoPlayer(player: player)
            .onAppear {
                player.replaceCurrentItem(
                    with: AVPlayerItem(url: url)
                )
                // Không auto-play khi chưa có user intent.
            }
            .onDisappear {
                player.pause()
                player.replaceCurrentItem(with: nil)
            }
    }
}
~~~

Mẫu này cố ý **không có** background playback, error UI, buffer indicator hay URL refresh. Khi `url` thay đổi trong khi cùng View identity tồn tại, cần `.onChange(of: url)` hoặc một observable owner xử lý chuyển item, không chỉ dựa vào `onAppear`.

Không tạo `AVPlayer(url: ...)` trong `body` mỗi lần SwiftUI re-render. Nếu dùng player dài hạn cho audio nền, View chỉ bind vào owner đang hoạt động; rời View không được tự release player thuộc background service.

## 26. loadedTimeRanges, duration và tính tiến độ trên iOS

`AVPlayerItem.loadedTimeRanges` là những khoảng thời gian media đang có sẵn theo góc nhìn player. Các khoảng **có thể rời nhau**; duration có thể unknown.

~~~swift
import AVFoundation

struct TimelineInfo {
    let position: Double
    let duration: Double?
    let maxLoadedEnd: Double?
}

func readTimeline(_ player: AVPlayer) -> TimelineInfo {
    let rawPosition = player.currentTime().seconds
    let position = rawPosition.isFinite
        ? max(0, rawPosition)
        : 0

    guard let item = player.currentItem else {
        return TimelineInfo(
            position: position,
            duration: nil,
            maxLoadedEnd: nil
        )
    }

    let rawDuration = item.duration.seconds
    let duration: Double? =
        rawDuration.isFinite && rawDuration > 0
            ? rawDuration
            : nil

    let ends = item.loadedTimeRanges.compactMap { value
        -> Double? in
        let end = CMTimeGetSeconds(
            CMTimeRangeGetEnd(value.timeRangeValue)
        )
        return end.isFinite && end >= 0 ? end : nil
    }

    return TimelineInfo(
        position: position,
        duration: duration,
        maxLoadedEnd: ends.max()
    )
}
~~~

**Lưu ý:** `maxLoadedEnd` chỉ là mốc xa nhất trong các khoảng đã load, **không chứng minh bytes liên tục từ currentPosition đến mốc đó**. Muốn vẽ buffered range chính xác, tìm khoảng chứa playhead.

Không dùng duration bằng 0 hoặc `NaN` để tính percent hoặc mặc định hiện “00:00 / 00:00” cho live stream. Với live HLS, phải dựa vào seekable ranges/window mà player cung cấp.

## 27. Periodic time observer: vị trí phát không tự cập nhật UI từng frame

AVPlayer có `addPeriodicTimeObserver(...)`; owner phải giữ token và gọi `removeTimeObserver(...)` đúng lúc.

~~~swift
import AVFoundation

final class PlayerClock {
    private var player: AVPlayer?
    private var token: Any?

    func attach(
        to player: AVPlayer,
        onTick: @escaping (Double) -> Void
    ) {
        detach()
        self.player = player

        token = player.addPeriodicTimeObserver(
            forInterval: CMTime(
                seconds: 0.5,
                preferredTimescale: 600
            ),
            queue: .main
        ) { time in
            let seconds = time.seconds
            if seconds.isFinite {
                onTick(seconds)
            }
        }
    }

    func detach() {
        if let player, let token {
            player.removeTimeObserver(token)
        }
        token = nil
        player = nil
    }

    deinit {
        detach()
    }
}
~~~

Đoạn code minh họa token ownership; với Swift 6 strict concurrency, đồng bộ tất cả thao tác observer qua executor/actor đúng. **0,5 giây là cadence ví dụ**, không phải quy định của Apple. Khi màn hình không còn visible, dừng observer UI để tránh công việc thừa.

### Seek

~~~swift
func seekVOD(player: AVPlayer, seconds: Double) {
    guard seconds.isFinite, seconds >= 0 else {
        return
    }
    player.seek(
        to: CMTime(seconds: seconds, preferredTimescale: 600)
    )
}
~~~

Cần thêm guard seekable range/duration khi đưa vào sản phẩm. Seek có thể khiến player buffering, nhưng nếu user đang Pause thì việc buffer xong **không** được tự play.

## 28. Kết thúc, lỗi và retry với AVPlayer

AVPlayer/AVPlayerItem có những nguồn thông tin khác nhau:

- `AVPlayerItem.status == .failed` và `item.error`.
- `AVPlayerItem.didPlayToEndTimeNotification` để đặt Ended.
- `AVPlayerItem.failedToPlayToEndTimeNotification` để theo dõi lỗi kết thúc.
- `AVPlayerItem.newErrorLogEntryNotification`/`errorLog()` cho diagnostics trong trường hợp phù hợp.
- `AVPlayer.timeControlStatus`/`reasonForWaitingToPlay` và các loaded ranges.
- Repository quản lý URL ký, auth và entitlement.

Khi đổi item, hủy cả observer của item cũ. Không nhận một event Ended của audio #1 rồi đặt video #2 thành Ended.

### Định hướng xử lý

| Tín hiệu | Phản ứng |
|---|---|
| Waiting, buffer chưa đủ | Đang tải để tiếp tục; chờ/retry giới hạn |
| Waiting, noItemToPlay | Kiểm tra currentItem/source, không gọi “mạng yếu” |
| HTTP 401/403 | Kiểm tra xác thực/quyền; dừng retry vô hạn |
| URL ký hết hạn | Refresh URL theo contract; giữ đúng mediaId |
| Codec/profile không hỗ trợ | Chọn nguồn tương thích hoặc thông báo |
| License/DRM lỗi | Quy trình entitlement hợp lệ; không bypass |
| Player didPlayToEnd | Phát lại hoặc chuyển nội dung kế tiếp |
| Network tạm mất | Có thể dùng bản offline hợp lệ hoặc cho thử lại |

Không dùng `player.rate == 0` làm bằng chứng chắc chắn là Ended: rate bằng 0 có thể do paused, waiting hoặc interruption.

## 29. AVAudioSession: interruptions và route changes

Audio playback iOS chịu tác động của `AVAudioSession`, cuộc gọi và các ứng dụng khác.

~~~swift
import AVFAudio

func configureAudioPlayback() throws {
    let session = AVAudioSession.sharedInstance()
    try session.setCategory(
        .playback,
        mode: .default,
        options: []
    )
    try session.setActive(true)
}
~~~

**Đây chỉ là một cấu hình ví dụ**, không phải mặc định đúng cho mọi app. Nếu cần trộn âm thanh chỉ đường, ghi âm hoặc phát trên loa ngoài, category/options phải do sản phẩm định nghĩa rõ.

- Khi **interruption bắt đầu**, cập nhật trạng thái Interrupted, tạm dừng theo chính sách; không gọi đó là lỗi tải URL.
- Khi interruption kết thúc, chỉ resume nếu policy và user intent phù hợp.
- Rút tai nghe hoặc thay route có thể làm lộ audio riêng tư; cân nhắc pause theo UX.
- Không tự bật lại tiếng/video sau khi user bấm Pause trong lúc có cuộc gọi.
- Với các iOS SDK mới có lifecycle notification khác, kiểm tra availability chính thức trước khi thay `AVAudioSession.interruptionNotification` trong app hỗ trợ iOS cũ.

## 30. Background playback và Picture in Picture trên iOS

Nếu app chỉ phát video hướng dẫn khi đang mở, **pause/release theo View/Scene lifecycle** thường đơn giản và dễ dự đoán. Nếu app có chức năng nghe audio hướng dẫn khi thao tác ngoài app:

- Cấu hình Background Modes thực sự cần, audio session hợp lệ.
- Sở hữu AVPlayer ở coordinator ngoài SwiftUI View.
- Tích hợp Now Playing/remote command center theo API Apple.
- Xử lý interruption, lock screen, route, session expiry.
- Không tiếp tục playback trái ý định user hoặc sau khi quyền nội dung bị thu hồi.

Picture in Picture là một feature riêng cần AVKit/`AVPlayerViewController` hoặc controller tương ứng và điều kiện thiết bị/OS; không tự suy bật audio background sẽ làm PiP hoạt động.

## 31. Offline trên iOS: file thường và HLS không giống nhau

Tệp audio/MP4 progressive được quyền tải có thể dùng URLSession download, sau đó chuyển tệp tạm vào app-private storage theo retention/security policy.

**HLS gồm nhiều playlists/segments**: tải riêng `master.m3u8` không đồng nghĩa đủ offline media. Apple hỗ trợ các luồng tải HLS offline qua `AVAssetDownloadURLSession`, `AVAssetDownloadTask` và APIs tương ứng khi nguồn/OS/DRM cho phép.

~~~text
User bấm Tải hướng dẫn
    → Kiểm tra entitlement + đủ dung lượng
    → Tạo HLS asset download request theo SDK
    → Theo dõi progress, lỗi, hủy, background completion
    → Framework xác nhận asset offline hoàn chỉnh
    → Kiểm tra license/retention/owner account
    → Đánh dấu Offline-ready trong repository
    → Phát từ nguồn đã tải hợp lệ bằng AVPlayer
~~~

Đây là **workflow khái niệm**, không phải đoạn code có thể copy/chạy. API delegates, variant/track selection và offline DRM phải đối chiếu phiên bản iOS đang target.

### Những điều tuyệt đối không suy

- Cache có một số đoạn HLS chưa chứng minh có thể phát offline toàn bộ.
- URL local hợp lệ lúc T0 chưa chắc được phép phát sau logout/licensing expiry.
- Download 90% không tương đương player đã buffer được 90% timeline.
- File tồn tại nhưng bị hỏng không thể coi là offline-ready.
- Không tự giải mã/sao chép DRM hoặc bỏ giới hạn bản quyền để “hỗ trợ offline”.

## 32. So sánh Media3 và AVPlayer khi biểu diễn trạng thái

| Ý nghĩa UI | Android Media3 | iOS AVPlayer |
|---|---|---|
| Chưa chuẩn bị | STATE_IDLE/không MediaItem | currentItem nil/unknown |
| Đang cần dữ liệu | STATE_BUFFERING | waitingToPlayAtSpecifiedRate, buffer hints |
| Có thể phát ngay | STATE_READY | item readyToPlay + player conditions |
| Đang phát | `isPlaying` | timeControlStatus playing |
| Người dùng dừng | `playWhenReady=false`/pause | timeControlStatus paused cùng user intent |
| Đã phát hết | STATE_ENDED | didPlayToEndTimeNotification |
| Lỗi nguồn/giải mã | onPlayerError, PlaybackException | item.status failed, error/error log |
| Tiến độ phát | currentPosition/duration | currentTime/duration |
| Buffer hiện tại | bufferedPosition | loadedTimeRanges |
| Tải offline | Media3 downloads/cache | URLSession/AVAssetDownloadURLSession |

**Đừng viết adapter chỉ ánh xạ enum tên giống nhau.** Cần giữ `mediaId`, `wantsToPlay`, error/permission, seekability, duration, player generation và ownership để UI cùng nghĩa trên cả hai nền tảng.
## 33. Đổi video khi request cũ chưa xong: generation guard

Người dùng có thể chuyển từ video #42 sang #99 khi app còn đang lấy signed URL:

~~~text
T0: UI chọn #42, request signed URL A đang chạy.
T1: UI chuyển sang #99, request signed URL B.
T2: URL B về trước, player bắt đầu chuẩn bị #99.
T3: URL A về trễ → nếu set source ngay, UI nói #99 nhưng phát #42.
~~~

**Giải pháp:** mỗi request có `mediaId`, `accountId`, `screenGeneration`, `wantsToPlay` và trạng thái owner. Trước bất kỳ side effect như `setMediaItem`, `replaceCurrentItem`, seek hoặc update UI, kiểm tra kết quả thuộc generation hiện hành.

~~~kotlin
data class PlaybackKey(
    val mediaId: String,
    val accountId: String,
    val generation: Long
)

class SelectionGate {
    private var current: PlaybackKey? = null

    fun select(key: PlaybackKey) {
        current = key
    }

    fun canApply(key: PlaybackKey) = current == key

    fun clear() {
        current = null
    }
}
~~~

**Điều kiện:** model này dùng trên một serial dispatcher/actor hoặc phải có synchronization khi nhiều threads truy cập. Coroutine `collectLatest`/Task cancellation giúp bỏ yêu cầu cũ, nhưng không thay generation guard ở ngay trước side effect. Với iOS, một `@MainActor` state owner có thể giữ generation và kiểm tra sau mọi `await` trước khi thay AVPlayerItem.

### Khi tài khoản thay đổi

Media #42 của account A không được phát hoặc lưu trong player/cache/account B chỉ vì request A trả về muộn. Check **cả mediaId lẫn account owner**, không chỉ check route trong UI.

## 34. Buffer phục hồi nhưng người dùng đã bấm Pause

~~~text
T0: Play, Media3 isPlaying=true.
T1: Mạng ngắt, playback chuyển BUFFERING.
T2: User bấm Pause (playWhenReady=false).
T3: Mạng phục hồi, playback chuyển READY.
~~~

Kết quả đúng ở T3 là **đã tạm dừng**, không tự phát. Trên iOS tương tự: kết thúc waiting/network stall không chứng minh người dùng còn muốn Play.

### Thứ tự ưu tiên khi tái lập state

1. Media entitlement và account còn hợp lệ.
2. Media identity và request generation đúng.
3. User explicit Play/Pause/Stop.
4. Lifecycle và system interruption policy.
5. Player buffer/decoder readiness.
6. Offline availability nếu user đã chọn dùng bản tải.

Không dùng callback “Network Online” để phát lại mọi player đang trên màn hình.

## 35. Phân lớp thành UI, playback owner, repository và downloads

~~~mermaid
flowchart TD
    UI["Compose/SwiftUI"] --> VM["ViewModel/Observable state"]
    VM --> CO["Playback coordinator"]
    CO --> PL["Media3 ExoPlayer/AVPlayer"]
    CO --> REPO["Metadata + signed URL + entitlement"]
    CO --> OFF["Download manager + offline DB"]
    REPO --> API["Backend/CDN/DRM service"]
    PL --> EVENT["Buffer/error/progress events"]
    EVENT --> VM
~~~

- **UI:** Play/Pause/Seek/Retry, loading, captions, transcript.
- **State owner:** media ID, generation, user intent, presentation state.
- **Playback coordinator:** attach/detach player, guard callback cũ, cleanup.
- **Repository:** cung cấp source hợp lệ, xác thực, URL ký và lỗi backend.
- **Download manager:** lưu offline, progress bytes, quota/retention.
- **Player:** giải mã, buffer, output audio/video; không tự kiểm tra quyền sửa phiếu trên server.
- **Session service:** chỉ khi sản phẩm thật sự cần phát nền.

Đừng biến một lần HTTP GET thành “phát thành công”. Nội dung có thể trả 200 nhưng codec không giải mã được hoặc permission đã thay đổi trước lúc playback.

## 36. HTTP, codec, DRM: phân loại lỗi trước khi retry

| Dấu hiệu | Diễn giải phù hợp | Hành động |
|---|---|---|
| DNS/timeout | Mạng hoặc host tạm không truy cập được | Bản offline hợp lệ, retry có giới hạn |
| HTTP 401 | Credential không hợp lệ | Re-auth/refresh theo contract |
| HTTP 403 | Tài khoản thiếu quyền | Không retry vô hạn, giải thích quyền |
| HTTP 404 | Media không còn hoặc URL sai | Refresh catalog/metadata hợp lệ |
| HTTP 410 | Resource không còn theo domain contract | Đọc error code trước khi quyết định |
| HTTP 416 | Byte range/seek không thỏa | Revalidate timeline/source; không gọi “mất mạng” |
| HTTP 429 | Rate limited | Backoff, Retry-After nếu có |
| HTTP 5xx | Backend/CDN tạm lỗi | Retry giới hạn, cho user lựa chọn |
| TLS/ATS error | Không tạo kết nối tin cậy | Không tắt certificate verification để vượt lỗi |
| HLS/DASH manifest/segment hỏng | Source không hoàn chỉnh | Báo lỗi, kiểm tra origin |
| Codec/profile không hỗ trợ | Decoder/player không phù hợp | Variant tương thích hoặc transcript |
| DRM/license expired | Không thể giải mã có quyền | Làm mới license/entitlement đúng contract |
| File local không đọc được | Permission/storage/corruption | Kiểm tra URI grant/file, báo chính xác |
| Audio interruption | Hệ thống tạm ngắt | Pause/resume theo intent |
| Ended | Media phát hết | Replay hoặc nội dung tiếp |

**Media playback không đòi quyền CAMERA/RECORD_AUDIO chỉ để xem/nghe**, nên không đưa user vào Settings xin camera/mic khi lỗi thực tế là HTTP 403.

### Signed URL hết hạn

Nếu một URL có chữ ký hết hạn:

~~~text
Player báo source error thuộc URL đã hết hạn
→ Repository xác thực session và entitlement
→ Tải signed URL mới cho cùng mediaId
→ Kiểm tra account/generation
→ Đặt source mới với seek position hợp lệ
→ Phát lại theo ý định hiện tại (Play hoặc Pause)
~~~

Không lấy token B để refresh nội dung riêng tư của A. Nếu backend đã thu hồi quyền, dừng retry và làm sạch source/caches theo policy.

## 37. Accessibility cho âm thanh, video và trạng thái tải

Một media UI có thể truy cập được cần:

- Accessible labels **“Phát”**, **“Tạm dừng”**, **“Phát lại”**, **“Tiến 10 giây”** phù hợp hành động hiện có.
- Thanh seek thông báo vị trí/tổng thời gian khi biết; không đọc percent giả cho live.
- Spinner có mô tả **“Đang tải để tiếp tục phát”**, không spam VoiceOver/TalkBack 2 lần mỗi giây.
- Nội dung lỗi đọc được và nút **Thử lại**, **Xem hướng dẫn văn bản**.
- Nút đủ kích thước với Dynamic Type/font scale lớn.
- Closed captions/subtitles và transcript cho nội dung hướng dẫn bằng lời khi có thể.
- Hỗ trợ audio description khi hình ảnh chứa thao tác thiết yếu cho người khiếm thị.
- Tôn trọng lựa chọn giảm chuyển động và không autoplay video ngoài ý muốn.
- Không giấu controls khi media buffering rồi khiến user không thể bấm Pause.
- Với background playback, system media controls đúng content identity, không để controls của account đã logout.

Một file có subtitle track **không đồng nghĩa** phụ đề chính xác, đủ ngôn ngữ hoặc hiển thị tốt; cần kiểm thử track selection và nội dung.

## 38. Đo hiệu năng và chất lượng trải nghiệm

| Chỉ số | Câu hỏi |
|---|---|
| Time-to-first-frame/audio | Bao lâu sau Play mới thấy/nghe nội dung? |
| Initial buffering duration | Thời gian chờ lúc bắt đầu? |
| Rebuffer count/duration | Phát được bao lâu trước mỗi lần đứng hình? |
| Seek latency | Tua tới đoạn mới mất bao lâu để tiếp tục? |
| Playback failure rate | Lỗi chia theo HTTP/decoder/DRM/URI? |
| Quality/bitrate switches | Adaptive streaming có hoạt động hiệu quả? |
| Download bytes/storage | Nội dung chiếm bao nhiêu dữ liệu và dung lượng? |
| Offline-ready rate | Tệp “đã tải” có thật sự phát được không mạng? |
| Thermal/battery | Codec/ML/subtitles có làm máy quá nóng? |
| Resource lifetime | Player/observer/service có được release khi hết cần? |

Android: Media3 `AnalyticsListener`, Android Studio Profiler/Perfetto và network diagnostics đã ẩn dữ liệu nhạy cảm. iOS: Xcode Instruments, AVPlayerItem access/error logs và telemetry đã loại thông tin cá nhân.

**Không bịa số benchmark** cho một thiết bị chưa được đo; cần ghi build, OS, kiểu media, fixture network, thiết bị và kết quả thật.

## 39. Privacy, entitlement và offline retention

- URL ký, bearer token và session identifiers không được log/upload analytics công khai.
- Playback của account A không tự chuyển sang B khi logout/account switch.
- Cache file và download metadata có owner, expiration và cleanup theo privacy policy.
- Offline media chưa chắc phát được nếu DRM license hết hạn hoặc quyền bị thu hồi.
- Không bypass DRM để làm “offline mode”.
- Chọn một ảnh/video qua picker cần theo URI grant lifecycle, không xin quyền cả thư viện nếu không cần.
- Không download nội dung nhạy cảm khi user không yêu cầu hoặc không được policy cho phép.
- Video hướng dẫn bị lỗi không được làm mất bản nháp phiếu và ghi chú đang nhập.

### Bốn trường hợp khi offline

~~~text
A: Bản offline hoàn chỉnh, quyền/license hợp lệ
   → Phát local khi user chọn.

B: Cache chỉ có 12/40 segments
   → Không báo đã tải xong hoặc offline-ready.

C: File đầy đủ nhưng license hết hạn
   → Không giải mã trái quyền; hướng dẫn làm mới khi online.

D: Chưa có file local
   → Dùng transcript/hướng dẫn text đã lưu nếu có.
~~~

**Offline-first không có nghĩa toàn bộ media mặc định được tải xuống.** Cần khác biệt rõ giữa “đang tải để xem”, “tải xuống để lưu” và “đã sẵn sàng ngoại tuyến”.

## 40. Ma trận kiểm thử phát audio/video và tải nội dung

Đây là **test plan**. Mọi trường hợp chưa chạy phải đánh dấu **NOT RUN**, không tự coi ví dụ code hoặc tài liệu chính thức là kết quả trên thiết bị thật.

| ID | Tình huống | Kết quả mong đợi |
|---|---|---|
| CM-01 | Mở màn hình nhưng user chưa Play | Không tự phát nếu feature không cho autoplay |
| CM-02 | MediaItem mới, Player.STATE_IDLE | Không báo Playing |
| CM-03 | Sau prepare, STATE_BUFFERING + playWhenReady=true | Hiện Đang tải để phát |
| CM-04 | STATE_READY + playWhenReady=false | Ready/Paused, không tự phát |
| CM-05 | STATE_READY + isPlaying=true | Hiện trạng thái phát |
| CM-06 | READY nhưng playbackSuppressionReason khác NONE | Không gọi đang phát nếu isPlaying=false |
| CM-07 | STATE_ENDED | Nút Phát lại, không gán network error |
| CM-08 | STATE_IDLE do user Stop | Không báo lỗi HTTP |
| CM-09 | Player.onPlayerError trước READY | Hiện lỗi và recovery cụ thể |
| CM-10 | Player.onPlayerError sau một đoạn playback | Dừng spinner, giữ vị trí nếu hợp lệ |
| CM-11 | Startup cold connection chậm | UI Preparing/Buffering, có đường thoát |
| CM-12 | Rebuffer giữa video | Giữ controls, nói Đang tải để tiếp tục |
| CM-13 | User Pause trong BUFFERING | Không tự resume khi READY |
| CM-14 | User Play rồi Pause rất nhanh | Ý định cuối cùng được tôn trọng |
| CM-15 | User bấm Seek khi paused | Không auto-play sau seek |
| CM-16 | User kéo seek liên tục | Không tạo hàng trăm request không cần |
| CM-17 | Duration C.TIME_UNSET trên Android | Không chia phần trăm sai |
| CM-18 | Duration CMTime indefinite/NaN iOS | Không render 00:00/00:00 như dữ kiện chắc |
| CM-19 | HLS live window dịch chuyển | Seek chỉ trong window hợp lệ |
| CM-20 | Video VOD 480s, position 120s | Progress 25% |
| CM-21 | BufferedPosition > currentPosition | Không suy đã download offline |
| CM-22 | iOS loadedTimeRanges có khoảng rời rạc | Không hiển thị liên tục tới max end |
| CM-23 | HLS manifest có nhiều variants | ABR chọn track, xử lý network drop |
| CM-24 | Server trả MP4 container codec không hỗ trợ | Lỗi decoder/variant, không chỉ retry mạng |
| CM-25 | DASH .mpd gửi vào native AVPlayer | Không giả định phát được như HLS |
| CM-26 | MP4 byte-range server trả 206 | Seek xử lý đúng |
| CM-27 | HTTP 416 khi range không hợp lệ | Error chính xác, refresh timeline/source |
| CM-28 | CDN trả HTML thay playlist | Lỗi format/MIME, không spinner mãi |
| CM-29 | DNS/timeout trên mạng yếu | Retry giới hạn/backoff hoặc local copy |
| CM-30 | Network Wi-Fi → cellular giữa playback | Giữ session, hiển thị stall khi cần |
| CM-31 | Captive portal dù thiết bị báo connected | Không hứa stream tải được |
| CM-32 | HTTP 401 | Re-auth theo contract, không loop vô hạn |
| CM-33 | HTTP 403 entitlement denied | Không retry như timeout |
| CM-34 | Signed URL expired | Lấy URL mới cùng mediaId và session hợp lệ |
| CM-35 | HTTP 404 | Không báo đã tải offline, xử lý media không có |
| CM-36 | HTTP 429 | Backoff/Retry-After khi phù hợp |
| CM-37 | HTTP 5xx | Retry giới hạn, cho lựa chọn khác |
| CM-38 | TLS/ATS không tin cậy | Không bỏ kiểm tra certificate |
| CM-39 | DRM license không hợp lệ | Không bypass DRM |
| CM-40 | Offline license đã hết hạn | Không coi file tồn tại là playable |
| CM-41 | Android PlayerView trong Compose recomposition | Không tạo nhiều ExoPlayer |
| CM-42 | Android rời foreground-only screen | Pause/release theo owner |
| CM-43 | Android MediaSessionService phát nền | UI đóng nhưng service giữ playback đúng policy |
| CM-44 | Audio focus tạm mất | Tạm dừng/duck theo policy |
| CM-45 | Tai nghe rút khi đang phát audio nhạy cảm | Không tự chuyển loa ngoài trái kỳ vọng |
| CM-46 | User Pause rồi focus gain | Không auto-resume |
| CM-47 | iOS AVPlayerItem.status unknown | Không kết luận network error |
| CM-48 | iOS item readyToPlay + timeControlStatus paused | Không gọi Playing |
| CM-49 | iOS waiting reason noItemToPlay | Kiểm tra source, không gọi mạng chậm |
| CM-50 | iOS didPlayToEnd notification | Đúng item hiện hành thành Ended |
| CM-51 | iOS KVO token của item cũ còn sống | Không cập nhật UI media mới |
| CM-52 | iOS time observer không remove | Test phát hiện observer leak/duplicate progress |
| CM-53 | iOS SwiftUI View recomposition | Không tạo AVPlayer mới ngẫu nhiên |
| CM-54 | iOS AVAudioSession interruption | Pause/resume theo intent và OS |
| CM-55 | iOS background-only video không được hỗ trợ | Foreground-only pause đúng |
| CM-56 | PiP được bật có điều kiện | Controls/lifecycle theo AVKit |
| CM-57 | Android cached một đoạn ngắn | Không đánh dấu Downloaded |
| CM-58 | Android DownloadManager đang tải | Tiến độ download riêng khỏi playback |
| CM-59 | iOS chỉ tải HLS manifest | Không báo offline-ready |
| CM-60 | iOS HLS download 12/40 segments | Chưa hoàn tất theo fixture |
| CM-61 | Download hoàn tất nhưng local file corrupt | Không đánh dấu playable |
| CM-62 | Thiết bị hết dung lượng khi download | Báo storage, không chỉ network |
| CM-63 | User hủy download | Xóa/giữ partial theo policy, không tự phát |
| CM-64 | Playback #42 response đến sau chuyển #99 | Generation guard bỏ kết quả #42 |
| CM-65 | Tài khoản A logout, B login | Không phát/cache nhầm nội dung A |
| CM-66 | Source URI grant bị thu hồi | Lỗi truy cập file, có fallback |
| CM-67 | Phụ đề người dùng chọn | Track/hiển thị đúng, controls accessible |
| CM-68 | Video không có audio track | Không tự kết luận player lỗi |
| CM-69 | TalkBack/VoiceOver đọc spinner | Không spam trạng thái mỗi tick |
| CM-70 | Font scale/Dynamic Type lớn | Play/Pause/Retry/Seek vẫn truy cập được |
| CM-71 | Time-to-first-frame trên máy thật | Có số đo, không bịa |
| CM-72 | Rebuffer nhiều lần | Đo count/duration và nguyên nhân |
| CM-73 | Mạng đang offline nhưng có file hợp lệ | Phát local khi quyền cho phép |
| CM-74 | Playlist 3 media, chuyển bài | Media ID/position mỗi item tách rõ |
| CM-75 | User nhấn Replay sau Ended | Chỉ phát lại khi source/seek hợp lệ |
| CM-76 | App background khi spinner đang hiện | Dừng các observer/retry không cần |
| CM-77 | Network callback sau user Stop | Không phát lại ngoài intent |
| CM-78 | Server 403 nhưng local note đang nhập | Không mất bản nháp nghiệp vụ |
| CM-79 | Telemetry player error | Ẩn bearer token, signed URL và PII |
| CM-80 | SDK Media3/AVPlayer upgrade | Kiểm tra lại lifecycle, status và error mapping |

### Từng lớp test có mục tiêu riêng

- **Unit test:** reducer trạng thái, duration/progress, retry policy, generation, user intent.
- **Integration test:** fake HTTP/CDN/playlist/DRM, Player.Listener/KVO và SQLite/file metadata.
- **Device test:** Wi-Fi/cellular, network throttling, Bluetooth/audio focus, nhiệt, decoder, PiP, background.
- **Accessibility test:** VoiceOver/TalkBack, focus, captions/transcript, font scale.
- **Security test:** signed URL, account switch, unauthorized 403, private cache/offline license.

Đối với từng ca, ghi **OS version, app build, player SDK, fixture media, mạng, expected/actual state và bằng chứng đã ẩn dữ liệu nhạy cảm**. Không đánh dấu PASS nếu chưa thực thi.

## 41. Bài thực hành: cùng một video, hai player và một bản audio ngoại tuyến

### 41.1. Bối cảnh và dữ kiện cố định

Nhân viên **worker-A** đang xem video hướng dẫn bảo trì trên hai máy:

- **Android A:** Android 14 (API 34), sử dụng Media3 ExoPlayer.
- **iPhone I:** iOS 17, sử dụng AVPlayer/VideoPlayer.
- Cả hai đang đăng nhập bằng worker-A vào đầu bài; phiên đăng nhập **độc lập trên từng thiết bị**.
- Nội dung **VID-42** là HLS VOD dài đúng **480 giây**, backend cho worker-A quyền xem khi online.
- Nội dung **AUD-42** là MP3 dài đúng **90 giây** đã tải đầy đủ trên Android, file và quyền sử dụng **offline-ready**, chỉ thuộc worker-A.
- Nội dung **VID-99** không thuộc quyền xem của worker-A; backend sẽ trả HTTP **403** khi iPhone yêu cầu.
- Trước T0, cả hai **chưa tải đầy đủ VID-42** để xem ngoại tuyến. iPhone có transcript dạng văn bản của VID-42 trong local cache.
- Download VID-42 trên iPhone được mô hình hóa gồm đúng **40 segment cần tải**. Để đơn giản, giả định các segment cùng trọng số tiến độ, nên 12/40 = 30% số segment; trong sản phẩm thật byte/track/duration có thể khác nhau, không đồng nhất với 30% bytes.
- Một số trạng thái/số giây được quy định rõ trong đề như snapshot quan sát để người học tính toán, **không phải benchmark thiết bị thật**.
- Không có sự kiện nào trong bài làm thay đổi media catalog/server entitlement của VID-42, chỉ có lỗi truy cập VID-99.
- Các thời điểm thuộc **ngày 15/12/2026, múi giờ Việt Nam UTC+7**.

### 41.2. Một timeline liên tục

| Mốc | Giờ | Sự kiện |
|---|---|---|
| T0 | 08:00 | Android A và iPhone I đều đang xem metadata VID-42; chưa autoplay, vị trí 0s |
| T1 | 08:01 | Android A bấm Play VID-42; Media3 `STATE_BUFFERING`, `playWhenReady=true`, position 0s |
| T2 | 08:02 | Android A `STATE_READY`, `isPlaying=true`, position 30s, bufferedPosition 70s |
| T3 | 08:03 | Android A mất mạng; player `STATE_BUFFERING`, position đứng ở 45s, `playWhenReady=true` |
| T4 | 08:03:10 | A bấm **Pause** khi player đang BUFFERING; `playWhenReady=false` |
| T5 | 08:04 | Mạng Android phục hồi; player `STATE_READY`, position 45s, user chưa bấm Play lại |
| T6 | 08:05 | A seek tới 120s trong lúc đang Pause; player có thể buffer tại 120s rồi READY, vẫn `playWhenReady=false` |
| T7 | 08:06 | A chủ động bấm Play; snapshot tiếp theo `isPlaying=true`, VID-42 ở position 130s |
| T8 | 08:07 | A đổi sang AUD-42 file local, Android không có mạng; audio được phát thành công, position 10s; VID-42 không còn là current media item |
| T9 | 08:08 | worker-A logout Android A, worker-B login. Playback AUD-42 dừng; nội dung/cache của A bị cô lập theo policy |
| T10 | 08:09 | iPhone I của worker-A phát VID-42 ở position 20s, `item.status=.readyToPlay`, `timeControlStatus=.playing`, loaded ranges `[0,25]s` và `[60,90]s` |
| T11 | 08:09:30 | iPhone bắt đầu một request làm mới signed URL cho VID-42, gắn `generation=1`; response còn chờ |
| T12 | 08:10 | A trên iPhone chọn VID-99, đặt `generation=2`; request signed URL VID-99 đang chờ; player không còn được phép tự tiếp tục VID-42 từ callback cũ |
| T13 | 08:10:20 | Response signed URL VID-42 `generation=1` về muộn |
| T14 | 08:10:30 | Request VID-99 `generation=2` bị backend từ chối **403**; không có URL phát hợp lệ |
| T15 | 08:11 | A chọn lại VID-42, `generation=3`, bắt đầu **download HLS offline**; chỉ tải xong **12/40 segment**, chưa hoàn thành |
| T16 | 08:12 | iPhone mất mạng, download dừng ở 12/40; chưa có bản VID-42 hoàn chỉnh offline. Transcript VID-42 vẫn có trong local cache |

**Giả định:** T8 âm thanh AUD-42 phát local được vì file và quyền đầy đủ, không cần gọi network; T9 Android B không có quyền xem file A. T15 chỉ là download, **không có sự kiện nào xác nhận player đang phát VID-42**. Không có server mutation về phiếu hoặc media metadata trong timeline.

### 41.3. Câu hỏi

1. T1, vì sao `STATE_BUFFERING` chưa được báo “Đang phát”?
2. T2, Media3 có thể hiển thị **đang phát** không? Progress tại 30/480 giây là bao nhiêu phần trăm?
3. T2, bufferedPosition=70s có nghĩa đã tải được 70/480 giây để xem **offline vĩnh viễn** không?
4. T3, lý do hiển thị “Đang tải để tiếp tục phát” thay vì “Đã tạm dừng” là gì?
5. T4, A đã Pause. T5 mạng trở lại thì player được tự resume không?
6. T5, state UI nào đúng khi player READY, position=45s và playWhenReady=false?
7. T6, progress tại 120/480 là bao nhiêu, và sau seek có được autoplay không?
8. T7, player isPlaying=true ở 130/480 giây tương đương bao nhiêu phần trăm?
9. T8, vì sao Android phát được AUD-42 dù đang offline? Số giây audio đang phát không được cộng vào timeline video VID-42 vì sao?
10. T9, worker-B có được tiếp tục phát AUD-42 của worker-A hoặc đọc cache của A không?
11. T10, tại position 20s, vùng buffered liên tục theo loaded ranges `[0,25]` và `[60,90]` cho phép kết luận còn bao nhiêu giây **liên tục** trước playhead phải tải thêm?
12. T10, có được lấy `maxLoadedEnd=90s` rồi kết luận đã buffer liên tục tới 90s không?
13. T13, phản hồi VID-42 gen1 đến muộn được xử lý thế nào khi iPhone đang ở gen2 VID-99?
14. T14, HTTP 403 phải dẫn tới trạng thái và hành động nào? Có thể chỉ hiện spinner rồi retry vô hạn không?
15. T15, 12/40 segments tương đương bao nhiêu phần trăm **số segment theo giả định**? Điều đó có chứng minh xem offline toàn bộ không?
16. T16, iPhone có thể làm gì hữu ích không cần mạng nếu VID-42 chưa offline-ready?
17. Sau T16, server entitlement VID-42 và VID-99 có thay đổi vì client phát hoặc tải media không?
18. Thiết kế tối thiểu 12 ca kiểm thử, gồm paused-during-buffer, duration unknown, disjoint loaded ranges, URL response stale, 403, logout, offline file, HLS partial, accessibility và audio interruption.

### 41.4. Yêu cầu nộp

Người học lập bảng từng mốc với:

- Current media ID, player state và user intent.
- Position/duration/buffer ranges, chỉ tính percent khi duration hữu hạn dương.
- Trạng thái download riêng, không trộn với buffered position.
- Account/session generation và xử lý callback cũ.
- Lời thông báo UI trung thực và các nút fallback.
- Trạng thái offline-ready của AUD-42 và VID-42.
- Một test matrix thiết kế nhưng chưa chạy có status **NOT RUN**.

**Không cộng tiến độ các media khác nhau** và không suy một lần download/seek/HTTP GET là mutation server hoặc đã xem hết.
## 42. Tự đối chiếu bài thực hành

<details>
<summary>Mở đáp án tham khảo sau khi tự giải bảng T0–T16</summary>

**1. T1:** Media3 `STATE_BUFFERING` nghĩa player chưa thể phát ngay ở vị trí hiện tại. `playWhenReady=true` chỉ là **ý định phát**, không phải trạng thái đang phát. UI nên hiển thị **Đang chuẩn bị/đang tải để phát**.

**2. T2:** `STATE_READY` và `isPlaying=true` cho phép gọi **Đang phát**. Tiến độ là **30/480 × 100 = 6,25%**. Buffered position 70s thể hiện mốc player đã đệm, không phải progress xem.

**3. T2:** Không. `bufferedPosition=70s` không chứng minh toàn bộ 70s được lưu bền vững để offline. Cache eviction/DRM/track selection và những phân đoạn chưa tải đều có thể ngăn phát offline.

**4. T3:** Player `STATE_BUFFERING` và `playWhenReady=true`, tức người dùng vẫn muốn xem nhưng player không đủ dữ liệu để phát. UI nên báo **Đang tải để tiếp tục**, có controls tạm dừng và đường thoát; không gọi là user-paused.

**5. T4–T5:** User đã bấm Pause nên `playWhenReady=false`. Tại T5 khi buffer lại READY, player **không được tự tiếp tục phát**; ý định user cuối cùng phải được tôn trọng.

**6. T5:** **READY_PAUSED** hoặc **Đã tạm dừng**, position 45s. Phần trăm nếu cần là **45/480 × 100 = 9,375%**. Không hiện spinner mãi vì mạng đã hồi phục và player sẵn sàng.

**7. T6:** Seek tới **120/480 = 25%**. App có thể BUFFERING khi seek nhưng khi READY vẫn paused vì user chưa bấm Play lại.

**8. T7:** `isPlaying=true` ở 130s, progress **130/480 × 100 ≈ 27,08%**. Đây là VID-42, không cộng audio AUD-42.

**9. T8:** AUD-42 đã có file đầy đủ, còn permission/entitlement hợp lệ cho worker-A nên có thể phát không cần mạng. Audio là media khác, thời lượng **90s** và position **10s** riêng; không cộng 10s vào VID-42 hoặc hiểu vị trí video đã nhảy.

**10. T9:** worker-B không được phát hoặc truy cập nội dung private AUD-42 của A. Player cần dừng/detach, cache/file/download scope A phải được xóa/khóa/cô lập theo policy. Việc iPhone vẫn đăng nhập A không bị ảnh hưởng chỉ vì A logout trên Android theo giả định bài.

**11. T10:** Với position 20s và loaded ranges `[0,25]`, `[60,90]`, vùng **liên tục chứa playhead** là `[0,25]`. Còn tối đa **5 giây dữ liệu hiện nằm liên tục phía trước** ở vùng này trước khi cần phần tiếp theo; không phải 70s.

**12. T10:** Không. `maxLoadedEnd=90s` là mốc kết thúc xa nhất của một loaded range; có khoảng trống **25–60s**, nên không thể kết luận đã load liên tục từ 20 tới 90s. Cũng không suy thành file download offline hoàn chỉnh.

**13. T13:** Response VID-42 generation 1 đã **stale** vì owner hiện hành là VID-99 generation 2. Không set AVPlayerItem cũ hoặc thay controls; bỏ/cleanup response, tránh flash/phát VID-42 ngoài ý định.

**14. T14:** Backend 403 là **quyền xem VID-99 không hợp lệ** theo fixture. UI thoát loading, hiển thị không được phép xem, cho trở lại catalog hoặc chọn VID-42. Không retry vô hạn cùng URL/token.

**15. T15:** `12/40 × 100 = 30% số phân đoạn` theo **giả định segment đồng trọng số của đề**. Đây không phải 30% bytes nói chung, không phải 30% thời gian phát và **không** là offline-ready khi còn 28 segment cần thiết chưa tải.

**16. T16:** Vì VID-42 chưa được tải đầy đủ, app có thể hiển thị **transcript VID-42 đã lưu local** và thông báo download tạm dừng, tiếp tục tải khi mạng/entitlement phù hợp. Không khẳng định có thể xem toàn bộ video ngoại tuyến. Không gọi `AVPlayer.play()` rồi hứa thành công chỉ vì có vài segments.

**17. Backend:** Việc phát/tải nội dung không tự thay đổi entitlement. VID-42 vẫn được worker-A phép xem theo fixture; VID-99 vẫn không được cấp quyền. Trạng thái đăng nhập Android đã đổi sang B không tự biến quyền iPhone của A. Không có server mutation media trong timeline.

**18. Test:** Có thể chọn CM-03, CM-05, CM-13, CM-17, CM-22, CM-29, CM-33, CM-40, CM-59, CM-64, CM-65, CM-69, CM-73 và CM-79. Nếu chưa thực hiện, ghi **NOT RUN**.

### Bảng trạng thái tính nhanh

| Mốc | Current media/owner | State & intent | Position | Offline/download |
|---|---|---|---|---|
| T0 | VID-42/A trên cả hai | Không autoplay | 0s | VID-42 chưa offline |
| T1 | Android VID-42/A | BUFFERING, wantsPlay=true | 0s | Chỉ streaming |
| T2 | Android VID-42/A | READY, isPlaying=true | 30s (6,25%) | bufferedPosition 70s, không phải offline |
| T3 | Android VID-42/A | BUFFERING, wantsPlay=true | 45s | Network drop |
| T4 | Android VID-42/A | BUFFERING, wantsPlay=false | 45s | User paused |
| T5 | Android VID-42/A | READY, paused | 45s (9,375%) | Network hồi phục |
| T6 | Android VID-42/A | Seek 120s, paused | 120s (25%) | Seek có thể rebuffer |
| T7 | Android VID-42/A | PLAYING | 130s (≈27,08%) | Streaming |
| T8 | Android AUD-42/A | PLAYING file local | 10s/90s | AUD-42 offline-ready |
| T9 | Android B login | AUD-42 đã dừng | Không áp dụng | File A cách ly |
| T10 | iPhone VID-42/A | Item ready, player playing | 20s | Loaded ranges rời nhau |
| T11 | iPhone VID-42/A | URL refresh gen1 chờ | 20s ở snapshot trước | Chưa offline |
| T12 | iPhone VID-99/A | Gen2 đang xin quyền/source | Chưa có timeline phát | Không tự phát VID-42 |
| T13 | iPhone VID-99/A | Gen1 response bị bỏ | Không đổi | Không phát nội dung cũ |
| T14 | iPhone VID-99/A | FAILED (HTTP 403) | Không có playback | Không quyền |
| T15 | iPhone VID-42/A | Gen3, đang download | Chưa xác nhận đang phát | 12/40 segments, 30% số segment |
| T16 | iPhone VID-42/A | Offline, download tạm dừng | Không xác định playback | Chưa offline-ready; có transcript |

**Không cộng tiến độ video, audio và download thành một phần trăm chung.** Các mốc chỉ phản ánh snapshot được chỉ định; không tự thêm các lần phát/seek khác vào dòng thời gian.

</details>

## 43. Những lỗi thường gặp và cách sửa

| Lỗi | Hậu quả | Cách khắc phục |
|---|---|---|
| Coi `STATE_READY` là đang phát | UI báo Play dù user Pause | Dùng `isPlaying`, playWhenReady, suppression |
| Coi AVPlayerItem readyToPlay là đang phát | Hiển thị sai khi paused/waiting | Kết hợp timeControlStatus và intent |
| Dùng một `isLoading` cho chuẩn bị/download/buffer | UX mơ hồ | Tách playback phase và download state |
| Spinner mãi sau 403/404 | Không có hướng phục hồi | Error terminal + fallback |
| Network online là auto-play | Phát trái ý định | Giữ wantsToPlay |
| Pause trong BUFFERING nhưng callback lại play | Race UI | Ưu tiên explicit user intent |
| Đọc duration chưa xác định rồi chia phần trăm | NaN/overflow/UX sai | Kiểm tra TIME_UNSET/finite/positive |
| Dùng max loaded range làm buffer liên tục | Nói sai vùng có thể phát | Xét đoạn chứa playhead |
| Coi cache một số segments là download hoàn chỉnh | Offline playback lỗi | Chỉ xác nhận qua download manager/license |
| Tải master.m3u8 rồi báo HLS hoàn tất | Thiếu segments | Dùng offline HLS APIs |
| Bỏ qua expiry của signed URL | Lặp HTTP 403 | Revalidate URL/entitlement |
| Retry HTTP 403 như network timeout | Spam server, sai quyền | Dừng/cho account re-auth nếu contract |
| Chỉ sửa URL mà không kiểm tra generation | Phát media cũ | Media ID + generation guard |
| Bỏ KVO token của item cũ | UI media mới nhận callback cũ | Detach/attach đúng item |
| Quên AVPlayer removeTimeObserver | Leak, callback trùng | Giữ token và remove |
| Tạo ExoPlayer trong Composable body | Nhiều decoder/audio song song | remember/owner/service và release |
| Player foreground vẫn phát khi rời màn hình | Âm thanh ngoài kỳ vọng | Pause/release theo lifecycle |
| Release player thuộc MediaSessionService từ UI | Playback nền bị dừng | Ownership theo service |
| Audio focus gain luôn auto-resume | Phát sau user Pause | Kiểm tra intent và OS policy |
| Rút tai nghe tự chuyển audio riêng tư sang loa | Lộ âm thanh | Pause/noisy route handling |
| Tự tắt TLS validation cho CDN lỗi | Nguy cơ bảo mật | Sửa endpoint/certificate |
| MP4 URL phát được là mọi codec đều được | Decoder fail trên thiết bị khác | Test codec/profile/devices |
| DASH trên native AVPlayer tự coi là HLS | Media không phát | Chọn nguồn supported |
| Khi seek live tự giả duration VOD | Seek ngoài window | Theo seekable ranges |
| Video offline file tồn tại là đủ | License/permissions có thể hết hạn | Xác minh offline-ready |
| Lưu file A rồi cho B phát trên cùng app | Cross-account leak | Scope storage/cache và logout |
| Thông báo buffering đọc lại mỗi tick | Spam trợ năng | Announce khi chuyển state |
| Không có caption/transcript cho clip giọng nói | Khó tiếp cận | Captions và hướng dẫn văn bản |
| Log signed URL/access token | Lộ dữ liệu | Redact analytics và error logs |

## 44. Checklist thiết kế, triển khai và kiểm thử

### State và UX

- [ ] Có state machine tách Preparing/Buffering/Ready/Playing/Paused/Ended/Failed.
- [ ] Có biến user intent Play/Pause riêng và không auto-resume trái ý định.
- [ ] Đang buffer khác downloading; cache không được coi offline-ready.
- [ ] Duration unknown/live được hỗ trợ mà không chia phần trăm sai.
- [ ] Đã phân biệt buffered range và playback position.
- [ ] Seek xử lý timeline có thể seek và không auto-play sau user Pause.
- [ ] Loading/error có đường thoát và nút Thử lại khi phù hợp.
- [ ] Không spinner vô hạn khi HTTP 403/codec/DRM terminal.
- [ ] UI có controls, captions/transcript và TalkBack/VoiceOver phù hợp.
- [ ] Thay mediaId/account không hiện frame/progress của item trước.

### Android Media3

- [ ] Media3 dependencies cùng version tương thích với source type HLS/DASH/progressive.
- [ ] Player owner có lifecycle rõ; không tạo mới trong mỗi recomposition.
- [ ] Player.Listener quan sát playbackState, isPlaying, playWhenReady và error.
- [ ] STATE_IDLE không bị tự hiểu là lỗi; STATE_READY chưa tự hiểu là Playing.
- [ ] C.TIME_UNSET và buffer timestamps được kiểm tra trước tính progress.
- [ ] Compose PlayerView/AndroidView detach/release đúng owner.
- [ ] Foreground-only video pause khi app background nếu đúng yêu cầu.
- [ ] Nếu dùng MediaSessionService, foreground service/audio focus/system controls được thiết kế đúng.
- [ ] Headphone noisy route và focus interruptions xử lý theo chính sách nội dung.
- [ ] Cache và offline DownloadManager có quota, expiry và scope tài khoản.
- [ ] Không hứa offline trước khi download và license hợp lệ.

### iOS AVPlayer

- [ ] AVPlayerItem.status và AVPlayer.timeControlStatus quan sát riêng.
- [ ] `reasonForWaitingToPlay` giúp phân biệt waiting/no item/buffering.
- [ ] KVO item/player được detach khi đổi media, SwiftUI View rời đi.
- [ ] Periodic time observer token được remove đúng player.
- [ ] loadedTimeRanges rời nhau không bị gộp thành một buffer liên tục.
- [ ] Seek dùng CMTime và seekable ranges cho live/DVR khi có.
- [ ] End notification gắn đúng currentItem, không nhận item cũ.
- [ ] AVAudioSession category, interruption và route policy phù hợp.
- [ ] VideoPlayer/AVPlayerViewController/PiP/background có owner rõ.
- [ ] URLSession file download khác AVAssetDownloadURLSession HLS offline.
- [ ] Offline license/entitlement và local file lifecycle được kiểm tra.

### Network, bảo mật và dữ liệu

- [ ] HTTPS, redirects và signed URL không làm lộ token.
- [ ] Media source có metadata phù hợp codec/track/MIME/DRM.
- [ ] HTTP 401/403/404/410/416/429/5xx được phân loại theo contract.
- [ ] Retry có giới hạn, backoff và nút user action.
- [ ] Account/session generation được kiểm tra trước dùng response/network callback.
- [ ] Cache A không được dùng sai quyền bởi B sau logout.
- [ ] Offline-ready chỉ khi bytes/track/license/dung lượng và quyền đầy đủ.
- [ ] Download cancel/retry không làm hỏng file hợp lệ đã lưu.
- [ ] Media lỗi không xóa nháp phiếu/ghi chú người dùng.
- [ ] Logs không chứa signed URL, bearer token hoặc dữ liệu cá nhân.

### QA trước phát hành

- [ ] Test unit reducer, progress math, pause-during-buffer và generation.
- [ ] Test HTTP errors, URL hết hạn và network transitions.
- [ ] Test trên thiết bị thật với codec/phần cứng và phiên bản OS khác nhau.
- [ ] Test audio focus, rút tai nghe, background và PiP khi có.
- [ ] Test HLS live/VOD và phân biệt DASH/iOS support.
- [ ] Test download partial, cache eviction, disk full và license expiry.
- [ ] Test VoiceOver/TalkBack, captions, contrast và font lớn.
- [ ] Test logout khi playback/download đang chạy.
- [ ] Đo time-to-first-frame, rebuffer và seek latency bằng dữ liệu thật.
- [ ] Những ca chưa thực hiện ghi NOT RUN, không tự đánh dấu PASS.

## 45. Tài liệu chính thức và chuẩn tham khảo

Tài liệu dưới đây cần được đối chiếu với Media3 version, Android target SDK, iOS deployment target và codec/DRM mà dự án thực sự sử dụng. Các snippet trong bài **chưa được build/test trên dự án được giao**, nên không được coi là mã production hoàn chỉnh.

### Android — Media3

- [Android Developers — Media3 ExoPlayer](https://developer.android.com/media/media3/exoplayer): kiến trúc ExoPlayer, media sources, playback.
- [Android Developers — Player events](https://developer.android.com/media/media3/exoplayer/listening-to-player-events): STATE_IDLE/BUFFERING/READY/ENDED, playWhenReady và isPlaying.
- [Android Developers — Media3 Player API](https://developer.android.com/reference/androidx/media3/common/Player): timeline, position, media item, state/seek semantics.
- [Android Developers — ExoPlayer](https://developer.android.com/reference/androidx/media3/exoplayer/ExoPlayer): player lifecycle, callbacks và audio.
- [Android Developers — PlayerView](https://developer.android.com/reference/androidx/media3/ui/PlayerView): native controls và video rendering.
- [Android Developers — MediaSession](https://developer.android.com/media/media3/session): session, controller, media controls.
- [Android Developers — Background playback](https://developer.android.com/media/media3/session/background-playback): Service/foreground playback responsibilities.
- [Android Developers — Media3 offline downloads](https://developer.android.com/media/media3/exoplayer/downloading-media): DownloadManager/DownloadService và download states.
- [Android Developers — Supported formats](https://developer.android.com/media/media3/exoplayer/supported-formats): progressive/HLS/DASH, container/codec và device support.
- [Android Developers — Audio focus](https://developer.android.com/media/optimize/audio-focus): tập trung âm thanh và interruptions.
- [Android Developers — Caching](https://developer.android.com/media/media3/exoplayer/customization): cấu hình ExoPlayer data sources và cache theo version.

### iOS — AVFoundation / AVKit

- [Apple Developer — AVPlayer](https://developer.apple.com/documentation/avfoundation/avplayer): playback control, time observers, renderer integration.
- [Apple Developer — AVPlayerItem](https://developer.apple.com/documentation/avfoundation/avplayeritem): item status, loaded ranges, duration/track.
- [Apple Developer — AVPlayerItem.status](https://developer.apple.com/documentation/avfoundation/avplayeritem/status-swift.property): unknown, readyToPlay, failed.
- [Apple Developer — AVPlayer.timeControlStatus](https://developer.apple.com/documentation/avfoundation/avplayer/timecontrolstatus-swift.property): paused, waiting, playing.
- [Apple Developer — reasonForWaitingToPlay](https://developer.apple.com/documentation/avfoundation/avplayer/reasonforwaitingtoplay): các nguyên nhân chờ.
- [Apple Developer — VideoPlayer](https://developer.apple.com/documentation/avkit/videoplayer): SwiftUI video playback controls.
- [Apple Developer — AVPlayerViewController](https://developer.apple.com/documentation/avkit/avplayerviewcontroller): controller, fullscreen, PiP support.
- [Apple Developer — AVAudioSession](https://developer.apple.com/documentation/avfaudio/avaudiosession): audio category, interruptions và routes.
- [Apple Developer — AVAssetDownloadURLSession](https://developer.apple.com/documentation/avfoundation/avassetdownloadurlsession): HLS asset offline download.
- [Apple Developer — HTTP Live Streaming](https://developer.apple.com/streaming/): HLS packaging, adaptive bitrate, compatibility.
- [Apple Developer — Instruments](https://developer.apple.com/documentation/xcode/instruments): đo network, energy và performance.

### Giao thức, bảo mật và accessibility

- [RFC 9110 — HTTP Semantics](https://www.rfc-editor.org/rfc/rfc9110): HTTP statuses, Range/Partial Content và conditional requests.
- [MDN — HTTP Range requests](https://developer.mozilla.org/en-US/docs/Web/HTTP/Guides/Range_requests): giải thích range/206/416 khi cần học bổ sung.
- [OWASP MASVS](https://mas.owasp.org/MASVS/): data storage, authorization và privacy trên mobile.
- [Android Developers — Accessibility](https://developer.android.com/guide/topics/ui/accessibility): accessible media controls.
- [Apple Developer — Accessibility](https://developer.apple.com/accessibility/): VoiceOver và các lựa chọn hiển thị.

## 46. Kết luận

**Phát audio/video tốt không chỉ là gọi `play()` rồi chờ có hình hoặc tiếng.** Một trình phát có thể tải dữ liệu, sẵn sàng giải mã, đang phát, tạm dừng vì người dùng, chờ buffering, gián đoạn bởi OS hoặc đã gặp lỗi — và mỗi trường hợp cần một trạng thái UX khác nhau.

Các nguyên tắc cần nhớ:

1. **Tách ý định khỏi readiness:** Media3 STATE_READY/AVPlayerItem readyToPlay chưa tự có nghĩa đang phát; player state phải kết hợp Play/Pause intent.
2. **Tách buffer khỏi download:** bufferedPosition/loadedTimeRanges không phải chứng nhận offline-ready.
3. **Đo progress đúng:** duration có thể unknown/live; cần kiểm tra range/finite trước khi tính phần trăm.
4. **Phân loại lỗi:** HTTP 403, timeout, decoder fail, DRM/license và storage full cần cách phục hồi khác nhau.
5. **Giữ ownership:** callback cũ không được làm video mới tự đổi nguồn; tài khoản mới không được phát media private của tài khoản cũ.
6. **Làm đúng lifecycle/audio:** pause/release foreground player và xử lý background media session/AVAudioSession nếu thật sự cần.
7. **Cung cấp lựa chọn:** Play/Pause/Seek/Replay/Retry, captions, transcript và phương án khi không có mạng.
8. **Kiểm thử thật:** đo loading, rebuffer, seek, data usage, pin và accessibility trên nhiều thiết bị/OS.

Trên Android, **Jetpack Media3 ExoPlayer + Player.Listener + PlayerView/MediaSession** giúp quản lý trạng thái phát, bộ đệm và tích hợp hệ thống. Trên iOS, **AVPlayer + AVPlayerItem + AVKit/VideoPlayer + AVAudioSession** phục vụ chức năng tương ứng với cơ chế KVO và interruptions riêng. Khi state machine, quyền nội dung, cache và UI được thiết kế nhất quán, người dùng sẽ **biết khi nào nội dung đang tải, khi nào thật sự phát, vì sao dừng và có thể tiếp tục công việc bằng cách nào**.
