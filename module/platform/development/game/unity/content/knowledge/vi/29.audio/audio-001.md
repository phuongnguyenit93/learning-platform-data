# Thiết lập AudioSource, AudioListener và cấu hình phát âm

Một trò chơi Unity thường cần **nhạc nền nghe đều ở mọi vị trí**, **tiếng bước chân di chuyển theo nhân vật**, **tiếng mở cửa phát từ đúng vị trí cánh cửa** và **âm thanh giao diện không bị suy giảm vì khoảng cách camera**. Dù đều xuất phát từ `AudioClip`, cách phát chúng trong không gian và thời gian không giống nhau.

Bài thuộc chương **Âm thanh** của module **GAME_UNITY**. Trong quy trình tạo scene, prefab và lập trình hành vi bằng C#/`MonoBehaviour`, bạn sẽ thiết lập `AudioSource`, `AudioListener`, import clip, cấu hình âm 2D/3D, điều khiển phát bằng API và kiểm thử trên Player của thiết bị đích. Trọng tâm là **đường đi của âm thanh và lựa chọn cấu hình đúng**, không phải sáng tác nhạc hay xử lý tín hiệu số chuyên sâu.

Sau bài học, bạn có thể:

- Giải thích quan hệ giữa **AudioClip → AudioSource → AudioMixer (nếu có) → AudioListener → thiết bị phát**.
- Đặt đúng một AudioListener đang hoạt động và phân biệt nguồn âm 2D/3D.
- Cấu hình `Play On Awake`, `Loop`, `Volume`, `Pitch`, `Spatial Blend`, `Min/Max Distance`, `Rolloff` và `Doppler Level`.
- Chọn import settings cơ bản cho nhạc, hội thoại, SFX ngắn theo nhu cầu bộ nhớ/tải.
- Phân biệt `Play`, `PlayOneShot`, `Pause`, `UnPause`, `Stop` và vòng đời của nguồn âm.
- Tạo nhạc nền 2D và một nguồn SFX cửa 3D bằng mã C# có thể chạy trong scene thực hành.
- Chẩn đoán “không nghe thấy tiếng”, âm bị ngắt, phát chồng và tăng CPU/memory bằng kiểm thử trên Player.

## 1. Các thành phần của đường phát âm

Sơ đồ khái niệm:

```mermaid
flowchart LR
    G["Gameplay / UI / Animation"] --> C["Yêu cầu phát"]
    C --> S["AudioSource"]
    A["AudioClip"] --> S
    S --> M["AudioMixer Group (tùy chọn)"]
    M --> L["AudioListener"]
    S --> L
    L --> O["Âm thanh đầu ra / thiết bị"]
```

- **AudioClip** là dữ liệu âm thanh đã import vào Unity: bước chân, tiếng kiếm, giọng nói hoặc nhạc.
- **AudioSource** là **nguồn phát** có trạng thái: clip, vị trí, volume, pitch, loop, spatialization, thời điểm phát, mixer group.
- **AudioListener** là **điểm nghe** trong scene, thường gắn vào camera điều khiển trải nghiệm của người chơi. Nó tiếp nhận các nguồn âm và tham gia xử lý âm thanh không gian.
- **AudioMixer/AudioMixerGroup** (nếu dùng) tổ chức các nhóm Music, SFX, UI, Voice và áp dụng âm lượng/hiệu ứng ở mức nhóm.
- **Audio backend/thiết bị** quyết định âm thanh thật sự phát qua loa/tai nghe; chất lượng và độ trễ còn tùy nền tảng.

Đồ thị trên là mô hình chức năng, **không phải danh sách các đối tượng phải nằm cùng một hierarchy**. Một AudioSource có thể nối vào Mixer Group riêng hoặc đi theo đường output mặc định khi không gán group. Hệ gameplay chỉ nên ra **yêu cầu phát âm**, không trực tiếp tính quyền sở hữu HP, cooldown vũ khí hoặc animation từ việc clip có phát thành công hay không.

| Thành phần | Ví dụ trong scene | Quy tắc sở hữu |
| --- | --- | --- |
| `AudioListener` | Main Camera | Thường **một listener hoạt động** trong bối cảnh nghe thông thường. |
| `AudioSource` 2D | MusicService | Không bị suy giảm vì khoảng cách 3D. |
| `AudioSource` 3D | Door, Waterfall, Enemy | Vị trí và khoảng cách tới listener ảnh hưởng âm lượng/hướng phát. |
| `AudioClip` | `door_open.wav` | Có thể được nhiều AudioSource cùng tham chiếu. |
| `AudioMixer` | Music / SFX / UI | Điều khiển âm lượng nhóm, không phải nơi lưu gameplay state. |

## 2. AudioListener: chọn đúng “tai” của người chơi

Trong một scene 3D phổ biến, đặt `AudioListener` trên **Main Camera** hoặc một GameObject đi theo camera nếu thiết kế yêu cầu. Khi camera quay, định hướng của listener cũng thay đổi, nên tiếng bên phải/trái được cảm nhận theo góc nhìn.

**Điều kiện quan trọng:** Unity thường cần **đúng một AudioListener được bật trong scene đang phát**. Khi tạo camera thứ hai, mở scene additive hoặc chuyển camera cinematic, nếu có nhiều listener active, Unity có thể báo cảnh báo về nhiều AudioListener; việc chọn vị trí nghe trở nên không rõ ràng.

### Kiểm tra trong Editor

1. Mở hierarchy của scene, chọn `Main Camera`.
2. Xác minh có component **AudioListener** và nó đang được bật.
3. Kiểm tra camera phụ (minimap, cutscene, UI camera, prefab camera) không vô tình có AudioListener đang bật cùng lúc.
4. Nếu chuyển giữa hai camera, thiết kế một nơi điều phối **camera nào sở hữu listener**. Có thể giữ một listener độc lập và di chuyển nó theo camera đang hoạt động thay vì bật cả hai.
5. Play scene và kiểm tra Console. Cảnh báo “There are 2 audio listeners in the scene” là dấu hiệu cần sửa cấu hình, không phải lý do thêm một listener thứ ba.

**Không phải mỗi AudioSource cần một AudioListener riêng.** Một listener có thể nghe nhiều AudioSources; số lượng nguồn đồng thời bị chi phối bởi cài đặt voice, priority và tài nguyên thiết bị.

**Chế độ local multiplayer/split-screen:** không mặc định gắn AudioListener vào tất cả camera của các người chơi. Phải chọn một điểm nghe chính, xây chính sách phối âm phù hợp hoặc hệ audio chuyên biệt nếu cần nhiều phối cảnh. Một camera phụ không đồng nghĩa phải thêm một “tai” thứ hai.

## 3. AudioSource Inspector: hiểu các nhóm cài đặt

Gắn một `AudioSource` lên GameObject bằng **Add Component → Audio Source**. Các trường có thể được nhóm/đặt tên hơi khác theo phiên bản Unity, nhưng những khái niệm sau thường tồn tại:

| Thiết lập | Ý nghĩa | Ví dụ |
| --- | --- | --- |
| **AudioClip** | Clip mặc định dùng với `Play()`. | Một đoạn nhạc nền hoặc tiếng động cơ lặp. |
| **Output / Audio Mixer Group** | Đưa âm thanh tới group thích hợp. | `Music`, `SFX`, `UI`. |
| **Mute** | Không phát tín hiệu nghe được từ source khi bật mute. | Tắt tạm SFX riêng; không thay volume gameplay. |
| **Bypass Effects / Listener Effects / Reverb Zones** | Thay cách tín hiệu đi qua những xử lý liên quan khi được hỗ trợ. | Chỉ bật khi hiểu routing; không mặc định tất cả đều cần bypass. |
| **Play On Awake** | Tự phát khi component/GameObject khởi tạo phù hợp. | On cho ambience tự phát; Off khi chỉ phát do sự kiện. |
| **Loop** | Phát lặp lại clip đã gán. | On cho nhạc nền, Off cho tiếng va chạm. |
| **Priority** | Độ ưu tiên voice khi hệ thống phải giới hạn nguồn đồng thời. | Âm gameplay quan trọng có ưu tiên cao hơn tiếng trang trí. |
| **Volume (0–1)** | Mức âm của source trước các tầng điều chỉnh khác. | 0,6 cho một nguồn SFX cần nhỏ hơn. |
| **Pitch** | Thay cao độ và tốc độ phát khi dùng thuộc tính pitch thông thường. | Biến thiên rất nhẹ cho bước chân; tránh làm méo tiếng thoại. |
| **Stereo Pan** | Cân trái/phải cho nguồn không gian 2D theo cấu hình. | Tạo UI cue chuyển trái/phải có chủ đích. |
| **Spatial Blend (0–1)** | Pha từ 2D sang 3D. | 0 cho nhạc nền, 1 cho tiếng cửa trong thế giới. |
| **Reverb Zone Mix** | Lượng tín hiệu tham gia các xử lý reverb zone tương ứng. | Phòng kín, hang động nếu hệ dự án sử dụng. |
| **Doppler Level** | Mức hiệu ứng Doppler do nguồn/listener chuyển động tương đối. | Động cơ xe có thể dùng; tiếng UI nên bỏ. |
| **Spread** | Độ phân tán stereo/multichannel trong không gian 3D theo backend. | Không phải bán kính phát âm hay max distance. |
| **Volume Rolloff, Min/Max Distance** | Quy luật suy giảm âm theo khoảng cách khi dùng 3D. | Tiếng nước ở xa nhỏ hơn khi đứng gần. |

**Volume không đồng nghĩa độ lớn cảm nhận tăng tuyến tính.** Nhận thức âm lượng của con người khác phép nhân biên độ, và AudioMixer có thể chỉnh theo decibel. Vì vậy dùng tai nghe/loa và thang âm lượng chuẩn để cân tiếng, không suy ra “0,5 nghe đúng bằng một nửa 1,0”.

### Cài đặt ưu tiên (Priority)

Một AudioSource có thể bị **virtualize** khi vượt giới hạn voice thật của hệ thống. Trong Unity, priority thường có thang **0 (ưu tiên cao)** đến **256 (ưu tiên thấp)**. Thiết lập Project Settings → Audio có các giới hạn như **Max Real Voices** và **Max Virtual Voices** tùy phiên bản. Priority giúp **quyết định giữ nguồn nào** khi tải lớn; nó không tạo thêm năng lực CPU/audio miễn phí.

Ví dụ ưu tiên: tiếng thông báo sống còn > tiếng bước chân của nhân vật chính > tiếng lá cây trang trí ở rất xa. Tuy nhiên không gán priority 0 cho mọi nguồn, vì làm vậy mất ý nghĩa phân cấp.

## 4. Chọn nguồn 2D hay 3D theo công dụng

### Nguồn 2D

Đặt **Spatial Blend = 0** để âm lượng không suy giảm theo khoảng cách 3D. Cấu hình này thường phù hợp với:

- Nhạc nền của màn chơi.
- Âm thanh menu, xác nhận thao tác, cảnh báo HUD.
- Lời dẫn chuyện chủ ý vang như âm không gian màn hình.

Nguồn có thể ở bất kỳ tọa độ nào trong scene nhưng vẫn được nghe như nguồn 2D theo hệ audio. Nếu muốn âm UI chỉ nghe bên trái/phải, cân nhắc pan 2D có chủ đích thay vì di chuyển GameObject UI trong world space.

### Nguồn 3D

Đặt **Spatial Blend = 1** cho tiếng có **vị trí** trong thế giới:

- Tiếng cửa mở ở vị trí cánh cửa.
- Thác nước, lửa trại hoặc máy móc trong level.
- Tiếng bước chân NPC phát từ người đang chạy.
- Tiếng đạn/va chạm phát tại nơi xảy ra hit.

Khi listener tiến gần, nguồn thường nghe lớn hơn theo rolloff đã chọn; khi quay đầu, hướng âm thay đổi theo thiết lập loa/tai nghe, clip và spatializer. Âm thanh 3D không tự bảo đảm có **vật cản/occlusion bởi tường**: nhiều dự án cần raycast/low-pass hoặc middleware bổ sung.

### Spatial Blend ở giữa

Giá trị `0 < spatialBlend < 1` pha đặc tính 2D và 3D, hữu ích khi muốn tiếng thoại vẫn dễ nghe dù nhân vật hơi xa. Tuy nhiên phải thử **có chủ đích**: nguồn có thể nghe “không ở hẳn nơi nào” nếu tỷ lệ pha không phù hợp. Với âm thanh gameplay cần định hướng, thường bắt đầu ở 3D đầy đủ rồi đánh giá.

| Âm thanh | Spatial Blend khởi đầu | Loop | Vị trí đặt AudioSource |
| --- | ---: | --- | --- |
| Nhạc nền | 0 | On | MusicService/AudioManager. |
| Click nút menu | 0 | Off | UISoundService hoặc nguồn 2D. |
| Cửa mở | 1 | Off | Cửa hoặc emitter tại vị trí cửa. |
| Thác nước | 1 | On | GameObject đại diện thác. |
| Tiếng chân nhân vật chính | 1 hoặc tùy mix | Off | Trên nhân vật hoặc emitter theo vị trí bước chân. |
| Lời thoại trong cutscene | 0–1 theo ý đồ | Thường Off | Nhân vật nói hoặc hệ thoại/camera. |

**Clip mono thường là điểm xuất phát tốt cho SFX định vị 3D**, vì hệ audio có thể spatialize tín hiệu rõ ràng theo vị trí. Stereo ambience/nhạc nền thường hợp lý ở 2D; nếu dùng clip stereo với nguồn 3D, cần nghe thử kết quả downmix/spatialization trên pipeline và thiết bị thực thay vì giả định mọi backend xử lý giống nhau.

## 5. Min Distance, Max Distance và Volume Rolloff

Với AudioSource 3D, listener cần nhận được tín hiệu **mạnh gần nguồn** và **yếu dần khi ra xa**. Các trường quan trọng:

| Thiết lập | Ý nghĩa thực hành |
| --- | --- |
| **Min Distance** | Vùng gần nguồn, mức âm thường không tiếp tục tăng khi đến sát hơn; tùy curve/rolloff. |
| **Max Distance** | Tham số phạm vi cho cách suy giảm tương ứng; không mặc định âm bị tắt hoàn toàn khi vượt ngưỡng trong mọi rolloff. |
| **Logarithmic Rolloff** | Độ suy giảm theo đường cong log do Unity thiết kế; thường cho cảm giác không gian tự nhiên hơn điểm xuất phát. |
| **Linear Rolloff** | Suy giảm tuyến tính trong khoảng cài đặt, hữu ích khi muốn vùng nghe có biên được kiểm soát rõ hơn. |
| **Custom Rolloff** | Tự vẽ đường cong khi art/audio design cần quy tắc đặc biệt. |

**Ví dụ scene nhỏ:** tạo nguồn tiếng máy phát điện tại world position (0,0,0), đặt `Spatial Blend = 1`, `Min Distance = 2`, `Max Distance = 20`, `Rolloff = Logarithmic`. Di chuyển camera/listener từ khoảng cách 1 → 5 → 10 → 25 đơn vị, ghi nhận âm lượng và cảm giác định hướng. Đây là **dữ kiện cấu hình để thử**, không phải bảo đảm ở 25 đơn vị âm sẽ bằng 0.

**Đừng dùng Max Distance làm luật gameplay:** một AI nghe tiếng nổ trong bán kính 10 m phải được quyết định bởi **hệ phát hiện tiếng động gameplay**, không dựa vào việc AudioSource đang nghe to hay nhỏ. Audio có thể được người chơi tắt; AI vẫn phải nhận tín hiệu theo thiết kế trò chơi.

### Doppler, chuyển động và Spread

- **Doppler** mô phỏng thay đổi tần số khi nguồn và listener chuyển động tương đối. Có thể hữu ích với xe/đạn bay, nhưng với tiếng cửa đứng yên hoặc UI, đặt gần/đúng 0 là lựa chọn đơn giản.
- Nếu nguồn âm đi theo Rigidbody, cập nhật vị trí nhất quán để tránh biến thiên tốc độ không mong muốn. Teleport thường không nên tạo cảm giác Doppler phi lý.
- **Spread** điều chỉnh độ phân tán của nguồn stereo/multichannel trong không gian 3D; không thay cho rolloff/distance.

Nếu muốn có hiệu ứng tường che âm, hãy dùng một tầng **audio occlusion** có kiểm chứng, ví dụ bắn raycast giữa listener và nguồn, chuyển dần low-pass/volume. Không đặt Sound Source sau tường rồi cho rằng Unity tự mô phỏng đầy đủ vật liệu và truyền âm.

## 6. Import AudioClip: chất lượng, RAM, streaming và độ trễ

Nhấp một file âm thanh trong Project để xem **Audio Import Settings**. Một vài lựa chọn quan trọng:

| Cài đặt | Khi nào cân nhắc | Đánh đổi |
| --- | --- | --- |
| **Force To Mono** | SFX định vị 3D, nguồn gốc âm thanh không cần stereo. | Có thể mất thông tin stereo của clip gốc. |
| **Load Type: Decompress On Load** | Clip SFX ngắn, được phát thường xuyên, cần tránh chi phí giải mã lặp. | Tốn bộ nhớ PCM sau khi load. |
| **Load Type: Compressed In Memory** | Clip vừa/lớn khi muốn tiết kiệm RAM. | Tốn CPU giải mã khi phát, tùy codec/thiết bị. |
| **Load Type: Streaming** | Nhạc nền hoặc clip dài dùng streaming từ dữ liệu. | Chi phí I/O và buffer, có thể tăng độ trễ khi khởi phát. |
| **Compression Format** | PCM, ADPCM, Vorbis, codec/platform option khác. | Kích thước, CPU decode và chất lượng khác nhau. |
| **Quality** | Độ nén/chất lượng của format phù hợp. | Chất lượng giảm có thể nghe rõ ở nhạc và giọng nói. |
| **Sample Rate Setting** | Preserve, Optimize/Override nếu được hỗ trợ. | Giảm sample rate có thể làm âm chói cao mất chi tiết. |
| **Preload Audio Data** | Nạp dữ liệu sẵn để tránh chờ lúc phát (nếu phù hợp). | Tăng RAM/thời gian tải khi preload. |
| **Load In Background** | Nạp dữ liệu bất đồng bộ theo cơ chế import/load. | Phải xử lý khi clip chưa sẵn sàng nếu cần phát ngay. |
| **Platform Overrides** | Cấu hình khác cho PC, mobile, console. | Phải kiểm thử từng build target, không chỉ Editor. |

Các lựa chọn có thể kết hợp theo cách khác nhau giữa phiên bản Unity và codec. **Không dùng một preset cho mọi AudioClip**. Quy tắc khởi đầu thường hữu ích:

- **UI click, hit, footstep ngắn:** ưu tiên độ trễ thấp; thử `Decompress On Load` hoặc ADPCM/PCM nếu phù hợp memory budget.
- **Nhạc nền dài:** cân nhắc `Streaming` và compression chất lượng hợp lý.
- **Lời thoại nhiều câu:** cần chia theo đoạn, load/release theo màn chơi, cân đối giữa RAM và thời gian giải mã.

### Vì sao WAV không đồng nghĩa lúc chạy luôn chiếm như file WAV?

Unity **import** file nguồn thành dữ liệu theo target/platform. Kích thước file `.wav` trong repository, kích thước dữ liệu trong build và lượng RAM khi decompress/streaming là **ba con số khác nhau**. Một clip mono 48 kHz 16-bit dài 10 giây, nếu giả sử lưu PCM 16-bit không nén thì ước tính:

```text
48.000 sample/giây × 10 giây × 1 kênh × 2 byte/sample
= 960.000 byte ≈ 0,92 MiB (chỉ dữ liệu sample)
```

Với stereo và cùng format, lượng dữ liệu sample gấp đôi. Đây là **ước lượng PCM lý thuyết**, chưa tính cấu trúc backend, buffer, giải mã và metadata. Không dùng phép tính đó để kết luận một clip Vorbis nén trong bộ nhớ luôn chiếm đúng 0,92 MiB.

## 7. Điều khiển phát: Play, PlayOneShot, Pause và Stop

| API/thuộc tính | Hành vi chính | Chọn khi |
| --- | --- | --- |
| `source.clip = clip` | Gán clip mặc định cho AudioSource. | Nguồn phát nhạc/ambience hoặc clip lặp. |
| `source.Play()` | Bắt đầu phát clip của AudioSource. | Phát nhạc, loop hoặc một clip theo điều khiển. |
| `source.PlayOneShot(clip, volumeScale)` | Phát một clip one-shot trên nguồn đã có, có thể chồng các one-shot khác. | SFX ngắn được kích hoạt bởi sự kiện. |
| `source.Pause()` | Tạm dừng âm đang phát trên nguồn. | Pause nhạc hoặc clip dài theo UI state. |
| `source.UnPause()` | Tiếp tục âm đã tạm dừng. | Resume sau Pause không cần phát lại từ đầu. |
| `source.Stop()` | Dừng phát; lần `Play()` tiếp theo bắt đầu lại theo trạng thái/clip. | Rời scene, kết thúc ambience hoặc đổi bài. |
| `source.isPlaying` | Cho biết nguồn đang phát theo trạng thái runtime. | Kiểm tra cơ bản, không tự thay cho biến trạng thái Pause. |
| `source.loop` | Cho phép clip phát lặp. | Nhạc nền hoặc động cơ, không phải tiếng hit. |

**`PlayOneShot` không tự thực thi cooldown.** Gọi 30 lần liên tiếp có thể tạo nhiều voice chồng, bị cắt/virtualized theo voice limit hoặc khiến âm thanh quá lớn. Số hit gameplay và số one-shot cần nghe không nhất thiết phải một-một: có thể giới hạn tần suất **chỉ ở tầng phản hồi âm**.

**Nguồn âm bị Destroy hoặc GameObject bị tắt có thể khiến clip bị ngắt.** Ví dụ viên đạn gây nổ rồi bị Destroy ngay: AudioSource gắn trực tiếp trên viên đạn không phải nơi lưu tiếng nổ kéo dài. Khi đó dùng **emitter độc lập có vòng đời đủ dài**, pool hoặc audio service.

### Lưu ý thời gian Pause

`Time.timeScale = 0` làm dừng/ảnh hưởng nhiều hoạt động gameplay phụ thuộc scaled time, **không phải lệnh chung để tạm dừng toàn bộ Unity Audio**. Thiết kế Pause cần quyết định:

- Nhạc nền có tiếp tục phát hay không?
- Âm menu/UI có phải phát khi gameplay đang Pause không?
- Âm đang phát ở môi trường có phải ngừng/tạm dừng không?

`AudioListener.pause` có thể tạm dừng chung những âm tuân theo listener pause, còn `AudioSource.ignoreListenerPause` cho phép nguồn âm nhất định (ví dụ UI click) vẫn hoạt động theo chính sách. Với dự án dùng AudioMixer Snapshot có thể phối âm/giảm volume theo trạng thái pause mà không cần cắt toàn bộ âm. Phải kiểm thử khi Resume và khi đổi scene trong trạng thái pause.

## 8. Dựng scene thực hành AudioLab

Tạo scene `AudioLab` với:

```text
AudioLab
├── MainCamera
│   └── AudioListener (enabled)
├── MusicService
│   ├── AudioSource (2D, Loop)
│   └── AmbientLoopAudio (C#)
├── Door
│   ├── BoxCollider (Is Trigger)
│   ├── AudioSource (3D, One-shot)
│   └── DoorTriggerAudio3D (C#)
├── Player
│   ├── Collider (3D)
│   └── Rigidbody (3D)
└── Floor
    └── Collider (3D)
```

**Các bước cấu hình Inspector:**

1. Chọn MainCamera, giữ **một AudioListener enabled**. Nếu prefab camera khác mang AudioListener, tắt bản dư.
2. Import một clip nhạc nền đã có quyền sử dụng và một clip mở cửa. Với nhạc dài thử `Streaming`; với clip cửa ngắn thử cấu hình ít trễ và nghe đánh giá chất lượng.
3. Gắn AudioSource lên MusicService; đặt `Spatial Blend = 0`, `Loop = true`, `Play On Awake = false` nếu để script chủ động phát.
4. Gắn AudioSource lên Door; đặt `Spatial Blend = 1`, `Loop = false`, `Min Distance ≈ 1,5`, `Max Distance ≈ 15`, `Rolloff = Logarithmic`. Bắt đầu ở Volume khoảng 0,6–1 tùy clip.
5. Gắn BoxCollider trên Door, bật **Is Trigger**. Player có Collider và Rigidbody 3D phù hợp, tag `Player` gắn trên GameObject mang Collider đi vào vùng trigger.
6. Thử di chuyển MainCamera (listener) lại gần/ra xa Door, sau đó quay trái/phải khi cửa phát. So sánh với MusicService: nhạc 2D không đổi vì khoảng cách.

**Đây là cấu hình minh họa 3D**, không dành cho `Collider2D`/`Rigidbody2D` và `OnTriggerEnter2D`. Trong game 2D bạn có thể dùng AudioSource 2D cho gameplay hoặc AudioSource 3D để tạo khoảng cách theo vị trí, nhưng hệ trigger vật lý phải dùng API 2D tương ứng.

## 9. Ví dụ C#: nhạc nền 2D, Loop và Pause/Resume

Tạo file **`AmbientLoopAudio.cs`**, gắn trên MusicService có AudioSource:

```csharp
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
public sealed class AmbientLoopAudio : MonoBehaviour
{
    [SerializeField] private AudioClip musicClip;
    [SerializeField, Range(0f, 1f)] private float sourceVolume = 0.65f;

    private AudioSource source;

    private void Awake()
    {
        source = GetComponent<AudioSource>();
        source.playOnAwake = false;
        source.loop = true;
        source.spatialBlend = 0f; // Nhạc nền không suy giảm theo khoảng cách.
        source.volume = sourceVolume;
        source.clip = musicClip;
    }

    private void OnEnable()
    {
        // OnEnable chạy sau Awake khi object được kích hoạt lần đầu.
        if (source != null && source.clip != null)
            source.Play();
    }

    public void PauseMusic()
    {
        if (source != null)
            source.Pause();
    }

    public void ResumeMusic()
    {
        if (source != null)
            source.UnPause();
    }

    public void StopMusic()
    {
        if (source != null)
            source.Stop();
    }

    private void OnDisable()
    {
        // Chủ sở hữu scene: dừng khi MusicService bị tắt.
        if (source != null)
            source.Stop();
    }
}
```

**Cách dùng:** kéo clip nhạc vào `Music Clip`. Khi bật Play Mode, script phát nhạc; nối button “Pause Music” và “Resume Music” đến hai public method để kiểm tra. `StopMusic` dừng clip; `ResumeMusic` chỉ có ý nghĩa sau `PauseMusic`, không thay cho `Play` khi đã Stop. Khi MusicService bị disable và enable lại, ví dụ cố ý **bắt đầu clip từ đầu**; nếu muốn nhạc chạy xuyên scene, cần một music manager có vòng đời riêng và quy tắc chống tạo trùng instance.

Đây là **nguồn 2D**, nên khoảng cách camera đến MusicService không thay âm lượng. Khi dùng AudioMixer Group riêng, gán group trong Inspector; đoạn script không ghi đè `outputAudioMixerGroup`.

## 10. Ví dụ C#: nguồn tiếng cửa 3D phát one-shot theo trigger

Tạo file **`DoorTriggerAudio3D.cs`** và gắn trên Door. Trigger là sự kiện gameplay; script chỉ phát **phản hồi âm thanh**, không mở khóa hoặc thay trạng thái cửa:

```csharp
using UnityEngine;

[RequireComponent(typeof(AudioSource))]
[RequireComponent(typeof(Collider))]
public sealed class DoorTriggerAudio3D : MonoBehaviour
{
    [SerializeField] private AudioClip openClip;
    [SerializeField, Range(0f, 1f)] private float volumeScale = 0.8f;
    [SerializeField, Min(0f)] private float soundCooldown = 0.35f;

    private AudioSource source;
    private float lastPlayedAt = float.NegativeInfinity;

    private void Awake()
    {
        source = GetComponent<AudioSource>();
        source.playOnAwake = false;
        source.loop = false;
        source.spatialBlend = 1f;
        source.rolloffMode = AudioRolloffMode.Logarithmic;
        source.minDistance = 1.5f;
        source.maxDistance = 15f;
        source.dopplerLevel = 0f; // Cửa đứng yên.
    }

    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player") ||
            source == null || openClip == null)
            return;

        if (Time.unscaledTime - lastPlayedAt < soundCooldown)
            return;

        lastPlayedAt = Time.unscaledTime;
        source.PlayOneShot(openClip, volumeScale);
    }
}
```

**Thử nghiệm:** player đi vào trigger của Door. AudioSource phát clip tại vị trí Door; listener đứng gần nghe rõ hơn khi đứng xa. Với nhiều lượt đi vào nhanh, `soundCooldown` chỉ hạn chế **âm thanh**, không làm thay đổi `OnTriggerEnter` hay luật cửa trong gameplay.

**Các điều kiện cần chú ý:**

- Đối tượng trigger có Collider 3D và **Is Trigger = true**; cặp tương tác phải có Rigidbody/cấu hình phù hợp để Unity gửi `OnTriggerEnter`. Dùng đúng Physics Layer Collision Matrix.
- Tag `Player` trong ví dụ phải ở **GameObject mang Collider được truyền vào callback**. Nếu collider là child còn tag đặt ở root, cần điều chỉnh cách nhận diện `other.attachedRigidbody` hoặc tìm component sở hữu player theo kiến trúc dự án.
- `PlayOneShot` có thể phát chồng nếu có nhiều trigger hợp lệ; cooldown giảm phát dồn nhưng không đảm bảo số voice tuyệt đối.
- Clip phát trên nguồn ở Door. **Destroy/disable Door khi clip chưa xong có thể ngắt tiếng**; nếu gameplay xóa Door ngay khi mở, hãy chuyển yêu cầu sang một pooled 3D emitter sống đủ thời gian.
- Với nhiều cửa, không dùng một AudioSource chung ở tâm scene rồi mong tiếng phát đúng vị trí từng cửa. Mỗi cửa có emitter của mình hoặc audio service nhận `worldPoint` và đặt emitter vào đúng tọa độ.

## 11. Nhóm âm lượng bằng AudioMixer

Không nên để nút Settings tự tìm hàng trăm AudioSource rồi sửa `volume` từng cái. **AudioMixer** giúp định tuyến thành nhóm, ví dụ:

```text
Master
├── Music
├── SFX
│   ├── Combat
│   └── Environment
├── UI
└── Voice
```

Trong Unity, tạo AudioMixer asset theo menu/phiên bản, thêm group và gán `AudioSource.outputAudioMixerGroup` qua Inspector. Đặt tên/Expose những thông số volume cần điều khiển bằng Settings; sử dụng AudioMixer Snapshot nếu cần các trạng thái như menu, cinematic hoặc underwater.

**Decibel và slider:** tham số volume trên mixer thường dùng **dB**. Khi liên kết một UI Slider tuyến tính 0–1 với dB, dùng ánh xạ log hợp lý, không đặt thẳng “slider 0,5 → -0,5 dB”. Một phép ánh xạ thường dùng cho mức tuyến tính `v > 0` là:

\[
\operatorname{dB}=20\log_{10}(v).
\]

Ví dụ mức `v = 0,5` tương ứng xấp xỉ `-6,02 dB`; mức `v = 1` là 0 dB. **Tại `v = 0`, log không xác định**, nên phải dùng giới hạn tối thiểu theo mixer (ví dụ -80 dB) hoặc chính sách mute. Con số -80 dB chỉ là ví dụ phổ biến cho mixer volume floor, cần xác nhận range của tham số trong phiên bản/project.

AudioMixer Group không thay cho việc phân loại **âm sự kiện nào nên phát**. Gameplay phát sự kiện; audio system nhận sự kiện, chọn clip và routing tới mixer phù hợp.

## 12. Những lỗi phát âm thường gặp

| Hiện tượng | Nguyên nhân khả dĩ | Hướng kiểm tra |
| --- | --- | --- |
| Hoàn toàn không có tiếng | Không có AudioListener enabled, AudioSource mute/volume 0, clip null, audio device/tắt âm. | Kiểm tra Console, Listener, source, AudioMixer và thiết bị. |
| Có tiếng trong Editor nhưng Player im lặng | Clip/Addressables chưa được build, audio settings/platform codec khác, lỗi tải. | Kiểm tra build content, Player log, loading state và clip reference. |
| Nhạc nhỏ dần khi camera đi xa | MusicSource đang để Spatial Blend > 0. | Đặt 2D theo ý đồ hoặc xem lại distance/rolloff. |
| Tiếng cửa luôn to dù cách xa | Spatial Blend = 0, Min Distance quá lớn hoặc Custom Rolloff không suy giảm. | Kiểm tra 3D blend, curve và vị trí listener. |
| Tiếng va chạm nghe từ chỗ sai | Emitter ở camera hoặc prefab pooled chưa đặt đúng world point. | Log transform emitter và listener; thử nguồn test cố định. |
| AudioSource báo Play nhưng không nghe | Đã tắt qua mixer, voice virtualized, listener quá xa, nguồn trong scene bị vô hiệu. | Kiểm tra routing, priority/voices và output thực. |
| Tiếng hit chồng dày và méo | Gọi `PlayOneShot` nhiều lần/collider lặp, nhiều emitter cùng phát. | Cooldown/voice policy, dedupe gameplay event khi cần. |
| Tiếng nổ bị cắt khi projectile Destroy | AudioSource nằm trên projectile. | Pooled emitter có vòng đời lâu hơn projectile. |
| Cứ nhấn Resume nhưng nhạc im | Đã gọi `Stop` hoặc clip null thay vì đang `Pause`. | Dùng `Play` để bắt đầu mới, `UnPause` chỉ để resume. |
| Mở pause menu nhưng âm gameplay vẫn phát | Chỉ đặt `Time.timeScale = 0`, chưa có chính sách Audio Pause. | Thiết kế Listener.pause/Mixer Snapshot/nguồn UI riêng. |
| Tiếng 3D quá khó định vị | Clip stereo không phù hợp, rolloff/spatializer/backend hoặc listener quay sai. | Thử clip mono, tai nghe stereo, camera orientation. |
| Nhiều camera báo 2 AudioListener | Prefab camera và Main Camera đều mang listener. | Giữ một listener active, thiết kế chuyển quyền khi đổi camera. |

### Phân loại để debug nhanh

1. **Không có clip hoặc không có lệnh phát?** Kiểm tra event/code, `AudioSource.clip` và callback.
2. **Có lệnh nhưng không có voice thật?** Kiểm tra AudioListener, AudioMixer, pause/mute, priority và giới hạn voice.
3. **Có tiếng nhưng sai vị trí/độ lớn?** Kiểm tra Spatial Blend, listener transform, min/max distance và rolloff.
4. **Có tiếng đúng nhưng giật/trễ?** Kiểm tra import load type, streaming/I/O, decode, warm-up và memory.
5. **Chỉ lỗi trên Player?** Kiểm tra build target, codec/platform overrides, quyền thiết bị và log/counter trên máy thật.

Đừng sửa đồng thời clip, source volume, mixer group, Listener và import settings khi chưa biết lỗi ở lớp nào.

## 13. Tối ưu hiệu năng âm thanh trên thiết bị đích

Tải âm thanh có thể tạo chi phí **CPU giải mã, bộ nhớ sample, I/O streaming, số voice đồng thời và công việc mixer/effects**. Một scene có 100 NPC không cần 100 tiếng bước chân có thể nghe rõ ở mọi thời điểm.

| Nguồn chi phí | Cách kiểm soát |
| --- | --- |
| **Nhiều one-shot đồng thời** | Priority, giới hạn tần suất, voice budget và bỏ SFX rất xa/không quan trọng theo thiết kế. |
| **Clip decompress lớn trong RAM** | Chọn load type theo độ dài/tần suất, chỉ giữ clip cần thiết trong scene. |
| **Nhạc/voice streaming** | Đọc/giải mã theo luồng phù hợp, kiểm tra buffer và I/O trên thiết bị yếu. |
| **Hiệu ứng DSP/Mixer nhiều lớp** | Chỉ dùng reverb/filters nơi có lợi ích nghe thấy được; đo CPU audio. |
| **Vị trí/rolloff cập nhật thường xuyên** | Giữ audio emitter đúng hierarchy; tránh tự quét toàn scene mỗi frame. |
| **AudioSource bị tạo/destroy liên tục** | Với SFX ngắn lặp nhiều lần, cân nhắc pool emitters hoặc source theo đối tượng có vòng đời dài. |
| **Tải clip từ Addressables/scene** | Giữ handle trong lúc còn phát/được dùng, release đúng thời điểm, tránh clip bị giải phóng sớm. |

**Các chỉ số để đo:** Unity Profiler có mô-đun/counter liên quan Audio tùy phiên bản; kiểm tra số voice, lượng bộ nhớ audio, CPU DSP/streaming và hoạt động trong Audio window/debug tool tương ứng. Ghi thêm **CPU frame time**, spike khi tải màn chơi, Player log và cảm nhận về giật/âm bị cắt. Không coi số FPS giữ 60 là bằng chứng audio không tốn CPU.

Audio thường chạy qua cơ chế xử lý riêng; khi các clip đều phát nhưng hình ảnh vẫn mượt, vẫn có thể gặp **dropout âm** do I/O hoặc audio voice limit. Vì thế đo và **nghe thử bằng tai** đều cần thiết.

### Thang kiểm thử thực dụng

- **1 nguồn:** xác nhận clip, Listener và routing.
- **10 nguồn ở các khoảng cách khác nhau:** xác nhận 3D rolloff và spatialization.
- **Nhiều SFX trong combat:** nghe clipping/voice steals, quan sát Profiler.
- **Scene có nhạc dài + 3D ambience + UI click:** kiểm tra load type, mixing, pause/resume.
- **Build trên nền tảng đích:** thử qua loa thiết bị và tai nghe; với mobile, kiểm tra đổi focus/ứng dụng vào nền theo yêu cầu trải nghiệm.

## 14. Bài thực hành: nhạc nền và cửa mở trong AudioLab

**Bối cảnh:** một scene 3D có một cửa ở world position `(0,0,10)`, MainCamera có AudioListener và người chơi đi từ `(0,0,0)` tới cửa. Sử dụng một clip nhạc nền 30–60 giây và một clip cửa 0,5–1,5 giây có quyền sử dụng hợp lệ.

**Thông số khởi đầu:**

- **MusicService:** Spatial Blend `0`, Loop `true`, Volume `0,65`.
- **Door:** Spatial Blend `1`, Loop `false`, Min Distance `1,5`, Max Distance `15`, Logarithmic Rolloff, Doppler Level `0`.
- **DoorTriggerAudio3D:** Volume Scale `0,8`, soundCooldown `0,35 s`.
- **AudioListener:** chỉ một component active, đặt trên camera gameplay.

### Phần A — tạo và nghe thử

1. Tạo scene theo mục 8, gán clip và hai script `AmbientLoopAudio` / `DoorTriggerAudio3D`.
2. Play: nhạc 2D phải phát đều khi di chuyển camera ra xa MusicService.
3. Di chuyển listener tại các khoảng cách **1, 5, 10, 25 units** tính từ Door. Kích hoạt âm cửa tại từng vị trí, ghi cảm nhận to/nhỏ và định hướng.
4. Thử quay camera trái/phải khi Door phát để đánh giá vị trí nguồn. Nếu clip 3D stereo khó định vị, thử clip mono phù hợp.
5. Bật tạm nguồn Door thành 2D và lặp lại để đối chiếu; khi trở lại 3D, âm phải có phản ứng khoảng cách theo rolloff.

### Phần B — Play/Pause/Stop và tải clip

6. Trong Play Mode, gọi `PauseMusic()` và `ResumeMusic()` qua UI hoặc Inspector binding; xem nhạc có tiếp tục từ vị trí đã tạm dừng không.
7. Gọi `StopMusic()`, sau đó thử Resume. Giải thích vì sao cần `Play()` để bắt đầu sau Stop.
8. Tắt `Time.timeScale` xuống 0 rồi quan sát nhạc và âm cửa. Thiết kế policy riêng cho pause gameplay, nhạc nền và UI click.
9. So sánh một bản import nhạc theo `Streaming` với cách khác trên môi trường thử nghiệm (nếu thiết bị/cấu hình cho phép); ghi memory/CPU/audio dropouts, **không khẳng định trước cấu hình nào thắng**.

### Phần C — nhiều nguồn và lỗi

10. Tạo vài Door/Emitter ở các khoảng cách khác nhau, phát nhiều one-shot liên tiếp. Đo mức chồng âm, quan sát giới hạn voice và thử cooldown.
11. Tạo camera thứ hai có AudioListener để nhìn cảnh báo, rồi **tắt listener dư** để khắc phục. Không giữ trạng thái lỗi trong scene cuối.
12. Build Player cho thiết bị đích, chạy thử trên loa và tai nghe, ghi lỗi âm thanh, delay, memory và CPU Profiler nếu có.

**Tiêu chí đạt:** có một Listener hợp lệ; nhạc nền giữ nguyên mức âm theo khoảng cách; tiếng cửa phát từ vị trí Door và thay đổi theo rolloff; Pause/Resume có hành vi rõ ràng; source bị disable/destroy không gây lỗi ngoại lệ; SFX không chồng vô hạn; người học giải thích được import load type và số đo trên Player.

**Bài tập mở rộng:** thêm một AudioMixer với nhóm Music/SFX/UI và một menu điều chỉnh âm lượng. Tạo cơ chế UI click vẫn hoạt động khi gameplay pause, nhưng cửa/ambience tuân thủ chính sách dừng đã chọn. Đừng thay `Time.timeScale` chỉ để kiểm thử volume mixer.

## 15. Tự kiểm tra kiến thức

1. `AudioClip`, `AudioSource` và `AudioListener` khác nhau ở vai trò nào?
2. Vì sao nhiều camera có AudioListener cùng bật dễ gây lỗi trong một scene?
3. Nhạc nền và tiếng cửa nên bắt đầu với `Spatial Blend` bao nhiêu? Vì sao?
4. Trong nguồn 3D, `Min Distance`, `Max Distance` và `Rolloff` ảnh hưởng điều gì? Có mặc định âm bằng 0 ngoài Max Distance không?
5. `PlayOneShot` khác `Play` và `Loop` thế nào? Nó có tự ngăn âm chồng không?
6. Khi `Time.timeScale = 0`, có nên coi mọi AudioSource tự tạm dừng không?
7. Vì sao tiếng nổ gắn trên projectile có thể bị cắt nếu projectile bị Destroy ngay?
8. Với một clip dài, `Streaming` và `Decompress On Load` khác nhau về tài nguyên nào?
9. Giảm `AudioSource.volume` với đổi âm lượng của AudioMixer Group khác nhau ở phạm vi nào?
10. Khi Player không nghe được clip nhưng Editor vẫn phát, nên kiểm tra những lớp nào?

**Gợi ý đối chiếu:**

1. Clip là dữ liệu, Source là nguồn và trạng thái phát, Listener là điểm nghe/thu âm trong scene.
2. Unity thường yêu cầu một Listener đang hoạt động; nhiều Listener làm vị trí nghe không rõ và sinh cảnh báo.
3. Nhạc nền **0** để không giảm theo khoảng cách; tiếng cửa **1** để gắn vị trí 3D.
4. Chúng quy định suy giảm âm theo khoảng cách và đường cong; không mặc định mọi rolloff tắt tiếng hoàn toàn ngoài Max Distance.
5. `Play` phát clip gắn trên source; Loop quyết định lặp; `PlayOneShot` phát một clip SFX riêng và có thể chồng voice.
6. **Không.** Cần chính sách Audio Pause/Listener.pause/Mixer riêng; timeScale chỉ là thay đổi nhịp gameplay.
7. Vòng đời AudioSource phụ thuộc GameObject sở hữu nó; dùng pooled emitter độc lập để tiếng tồn tại đủ lâu.
8. Streaming cần I/O/buffer và thường tiết kiệm RAM clip dài; Decompress On Load dùng RAM PCM nhiều hơn, có thể giảm chi phí decode khi phát.
9. Source volume tác động một nguồn; Mixer Group volume tác động nhiều nguồn được route vào group đó.
10. Tham chiếu clip/build, trạng thái load, Listener/source/mixer, codec/platform overrides, voice limit và log trên Player.

**Ghi nhớ:** âm thanh Unity là sự phối hợp giữa **clip**, **nguồn phát**, **điểm nghe**, **quy luật không gian** và **vòng đời runtime**. Hãy dùng AudioSource 2D cho nhạc/UI, 3D cho tiếng có vị trí, giữ một AudioListener hoạt động, chọn load type theo clip và thiết bị, giới hạn one-shot hợp lý, rồi xác minh chất lượng nghe cùng hiệu năng trên Player của thiết bị đích.
