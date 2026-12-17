# Điều phối animation, camera, âm thanh và kích hoạt đối tượng bằng Timeline trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, bạn phát triển và phát hành trò chơi với Unity: tổ chức scene, GameObject và prefab, viết C# với `MonoBehaviour`, tích hợp hình ảnh, vật lý, âm thanh, quản lý tài nguyên và kiểm tra hiệu năng trên thiết bị đích. Khi làm đoạn giới thiệu level, mở cổng, boss xuất hiện hoặc camera dẫn người chơi xem một sự kiện, nhiều hệ thống phải **phối hợp theo thời gian**. Nếu mỗi thành phần tự chạy coroutine và tự đếm giây, việc điều chỉnh nhịp dựng và khôi phục gameplay rất khó kiểm soát.

Bài thuộc chương **Timeline và điện ảnh** này hướng dẫn sử dụng **Unity Timeline** để phối hợp **animation, camera, audio và kích hoạt GameObject**, đồng thời xác định ranh giới giữa *trình diễn theo thời gian* và *logic gameplay*.

Sau bài học, bạn có thể:

1. Hiểu `Timeline Asset`, `PlayableDirector`, track, clip, binding và signal.
2. Dựng một cutscene nhiều track, canh âm thanh theo hành động và chuyển góc camera.
3. Phân biệt `Animation Track`, `Audio Track`, `Activation Track`, `Control Track` và camera track tích hợp Cinemachine khi có package phù hợp.
4. Điều khiển `PlayableDirector` bằng C#, có phương án phát, kết thúc, bỏ qua và trả quyền điều khiển cho người chơi.
5. Tránh việc Timeline và gameplay cùng ghi vào một Animator, Transform hoặc camera.
6. Kiểm thử khác biệt giữa xem trước trong Editor, chạy Play Mode, tua thời gian và build trên thiết bị đích.

## 1. Timeline giải quyết bài toán điều phối nào?

Giả sử một đoạn mở cổng trong game cần những việc sau:

- Camera chuyển từ góc nhìn người chơi sang góc toàn cảnh.
- Một NPC nhìn về phía cổng và cử động tay.
- Cổng mở bằng animation.
- Tiếng động cơ phát đúng lúc cổng bắt đầu chuyển động.
- Đèn báo bật trong một khoảng thời gian.
- Camera quay lại phía player, cutscene kết thúc và gameplay tiếp tục.

Một chuỗi coroutine rời rạc có thể chạy được, nhưng dễ gặp lỗi khi bạn đổi thời lượng clip từ 2 giây thành 3 giây mà quên sửa `WaitForSeconds` của tiếng động và camera.

**Timeline** cung cấp một trục thời gian nơi mỗi **track** điều khiển một loại đối tượng hoặc thuộc tính, còn các **clip/marker** xác định *khi nào* hiệu ứng diễn ra.

```text
Thời gian (giây):   0      1      2      3      4      5      6
                    |------|------|------|------|------|------|
Camera             [Toàn cảnh A------][Cận cảnh B--------]
NPC Animation             [Nhìn cổng----][Gật đầu---]
Gate Animation    [Mở cổng----------]
Audio                 [Tiếng máy]           [Nhạc nhấn]
Light Activation              [Đèn bật-----------]
Signal Marker                                      *Hoàn tất FX
PlayableDirector  Play---------------------------------> End
```

Dòng cuối **không thay thế** các quy tắc gameplay: việc mở khóa cổng vĩnh viễn, ghi checkpoint hoặc trả quyền điều khiển là trách nhiệm của một hệ điều phối/gameplay, không nên phụ thuộc duy nhất vào việc Timeline đã chạy hết từng frame.

### Timeline không phải video dựng sẵn

Timeline có thể điều khiển GameObject, Animator, AudioSource, camera và các hệ Unity **trực tiếp trong scene**. Một cutscene có thể giữ hình ảnh 3D tương tác, ánh sáng động và nhân vật đang tồn tại trong level. Tuy nhiên, các track phải được nối đúng reference; không phải cứ đặt clip vào timeline là Unity tự biết GameObject nào cần điều khiển.

## 2. Các khái niệm và quan hệ chính

| Thành phần | Vai trò | Ví dụ |
| --- | --- | --- |
| **Timeline Asset** (`TimelineAsset`) | Asset mô tả các track, clip, marker và thời gian của sequence | `GateOpening.playable` |
| **PlayableDirector** | Component chạy Timeline Asset trong scene, giữ bindings tới đối tượng | `GateSequenceDirector` |
| **Track** | Dòng thời gian của một loại hành vi | Animation Track của cổng |
| **Clip** | Đoạn nội dung có start, duration, blend/easing theo khả năng track | Clip `Gate_Open` từ 0–1,8 s |
| **Binding** | Liên kết track output với đối tượng trong scene/prefab | Animation Track ↔ `GateAnimator` |
| **Signal / Marker** | Sự kiện tại một thời điểm trên timeline | Phát hiệu ứng bụi lúc 1,7 s |
| **Signal Receiver** | Nhận signal và gọi hành động được cấu hình | Gọi một phương thức phát VFX |
| **Wrap / Extrapolation** | Quy tắc khi Director đi đến cuối thời lượng | Hold, Loop hoặc None theo nhu cầu |

```mermaid
flowchart LR
    A["GateOpening Timeline Asset"] --> T1["Animation Track"]
    A --> T2["Audio Track"]
    A --> T3["Activation Track"]
    A --> T4["Camera / Cinemachine Track"]
    A --> T5["Signal Markers"]
    D["PlayableDirector trong scene"] --> A
    D --> B["Bindings đến Animator / AudioSource / GameObject / Camera"]
    T5 --> R["Signal Receiver"]
    B --> W["World và hình ảnh runtime"]
```

**Điểm dễ nhầm:** Timeline Asset là *mẫu trục thời gian*, còn `PlayableDirector` giữ *các reference của lần phát trong scene*. Một asset Timeline có thể được tái sử dụng cho nhiều director, nhưng mỗi director cần bindings chính xác. Tên track không tự xác định đối tượng đích.

### Phân biệt PlayableDirector với Animator Controller

- **Animator Controller:** lựa chọn animation theo trạng thái/parameters trong gameplay như Idle, Run, Attack.
- **Timeline:** tổ chức nhiều hoạt động trên một trục thời gian có nhịp dựng cụ thể như NPC diễn, camera đổi góc, tiếng động và đèn bật.
- **PlayableDirector:** thành phần chạy asset Timeline; không phải một Animator Controller mới.

Trong một cutscene, Timeline có thể điều khiển **Animator** của NPC. Khi trở lại gameplay, Animator Controller của NPC có thể tiếp tục điều khiển pose. Bạn phải thiết kế **quyền điều khiển** để tránh clip của Timeline đang chỉnh một Transform trong lúc script gameplay cũng chỉnh nó.

## 3. Chọn đúng track theo loại đối tượng

| Track / công cụ | Điều khiển | Ví dụ | Lưu ý |
| --- | --- | --- | --- |
| **Animation Track** | Pose/thuộc tính được animate của Animator hoặc đối tượng phù hợp | Cổng mở, NPC quay đầu | Binding đúng Animator; cân nhắc root motion và vị trí ban đầu |
| **Audio Track** | Phát và bố trí AudioClip trên Timeline, thông qua AudioSource khi cần binding | Tiếng máy, tiếng bước chân | Kiểm tra spatial audio, mixer, âm lượng và độ dài clip |
| **Activation Track** | Trạng thái active của GameObject trong các khoảng clip | Bật đèn cảnh báo, hiện hiệu ứng | Trạng thái ngoài clip và sau khi phát cần được cấu hình |
| **Control Track** | Điều khiển một số đối tượng/hệ như ParticleSystem hoặc PlayableDirector lồng nhau theo khả năng clip | Kích hoạt hệ hạt, chạy Timeline phụ | Ownership và vòng đời đối tượng con phải rõ |
| **Signal Track / Signal Emitter** | Gửi thông báo tại marker đến Signal Receiver | Phát một hiệu ứng tức thời | Signal bị bỏ qua nếu tua/skip không đi qua marker theo cách phát bình thường |
| **Cinemachine Track** (khi cài tích hợp) | Bố trí các cảnh quay/blend virtual camera trên Timeline | Toàn cảnh → cận cảnh | API và giao diện có thể khác giữa các phiên bản Cinemachine |

**Không dùng Activation Track thay cho mọi loại sự kiện.** Nó phù hợp khi muốn một GameObject **active trong một đoạn**, còn lệnh “thêm 100 vàng”, “ghi checkpoint” hoặc “mở khóa quest” phải có logic gameplay và cơ chế bảo đảm thực hiện đúng một lần.

**Không dùng Animation Track để tùy tiện sửa logic vật lý.** Animation thay pose có thể không đồng bộ với Collider/Rigidbody động. Đối tượng cửa cố định có animation và collider đơn giản tương đối dễ quản lý; còn một NPC có motor vật lý, mạng và NavMesh cần một quy tắc bàn giao quyền điều khiển rõ ràng.

## 4. Thiết kế cutscene mẫu: mở cổng trong 6 giây

Bài thực hành sử dụng một scene **GateSequenceLab** với:

- `Gate`: cổng 3D, có Animator, clip `Gate_Open` và Collider thích hợp.
- `NPC`: nhân vật có Animator và clip `NPC_LookAtGate`.
- `Player`: nhân vật đang được điều khiển bởi script gameplay.
- `WarningLight`: GameObject chứa Light/renderer, dùng để kích hoạt theo Timeline.
- `SfxSource`: AudioSource để phát âm thanh cổng, có thể đi qua AudioMixer.
- `Camera A` và `Camera B`: các camera ảo Cinemachine nếu package hiện có; hoặc hệ chuyển camera đơn giản được quản lý ngoài Timeline.
- `GateSequenceDirector`: GameObject **luôn active** trong thời gian cutscene, có `PlayableDirector`.
- `GateOpening.playable`: Timeline Asset chứa các track.

### Storyboard và mốc thời gian

| Thời điểm | Hành động trình diễn | Track/phương pháp |
| --- | --- | --- |
| 0,0 s | Khóa điều khiển player, camera bắt đầu toàn cảnh | C# điều phối + camera track |
| 0,0–1,8 s | Cổng chuyển từ đóng sang mở | Animation Track: Gate |
| 0,3–1,4 s | Tiếng máy mở cổng | Audio Track |
| 1,0–3,8 s | Đèn cảnh báo bật | Activation Track |
| 1,5–3,0 s | NPC nhìn về phía cổng | Animation Track: NPC |
| 2,2–5,7 s | Camera chuyển sang cận cảnh rồi trở về bố cục kết | Cinemachine Track nếu có |
| 4,2 s | Hiệu ứng bụi/vệt sáng | Signal marker → Signal Receiver |
| 6,0 s | Kết thúc sequence, trả quyền điều khiển | `PlayableDirector.stopped` / hệ điều phối |

Các mốc là dữ liệu minh họa; **không giả định camera shot phải dài đúng bằng toàn bộ clip animation**. Nếu sửa thời lượng cổng mở, hãy chỉnh vị trí audio và camera bằng Timeline Editor để giữ đồng bộ.

Đối với mốc 6,0 s, cần kiểm tra **độ dài Timeline Asset** và clip cuối. Nếu mọi track kết thúc ở 5,7 s nhưng muốn sequence chờ đến 6,0 s, hãy dùng phương án thời lượng timeline/clip và thiết lập duration mode tương ứng với phiên bản Unity; đừng chỉ ghi số 6 trong storyboard mà mặc định PlayableDirector sẽ chạy tới đó.

## 5. Quy trình tạo Timeline và binding trong Unity Editor

### 5.1. Tạo director và asset

1. Bảo đảm Unity Timeline package có sẵn trong dự án; nếu thiếu, kiểm tra **Package Manager** và phiên bản Unity.
2. Tạo scene `GateSequenceLab` cùng các GameObject đã nêu, lưu scene.
3. Tạo GameObject `GateSequenceDirector` và chọn nó.
4. Mở **Window > Sequencing > Timeline** (đường dẫn menu có thể khác theo phiên bản).
5. Tạo Timeline mới bằng nút **Create** trong Timeline window; chọn nơi lưu asset, ví dụ `GateOpening.playable`. Unity sẽ liên kết Timeline Asset với `PlayableDirector` trên GameObject được chọn hoặc yêu cầu bạn gán component tương ứng.
6. Trong Inspector của `PlayableDirector`, xác nhận field **Playable Asset** trỏ tới `GateOpening.playable`.
7. Tắt **Play On Awake** nếu sequence chỉ được phát khi player chạm trigger/mở khóa nhiệm vụ.
8. Chọn chế độ **Wrap/Extrapolation = None** trong bài thực hành nếu muốn director tự dừng ở cuối và dùng callback `stopped`; kiểm tra hành vi này trong phiên bản Unity của bạn.

**Không gắn Activation Track nhằm tắt chính `GateSequenceDirector`** đang phát Timeline. Nếu GameObject chứa PlayableDirector bị disable giữa cutscene, trình tự có thể ngừng hoặc không đạt trạng thái hậu kỳ như dự kiến.

### 5.2. Tạo Animation Track

1. Chọn **Add > Animation Track** trong Timeline.
2. Đặt tên dễ đọc, ví dụ `Gate Animation`.
3. Kéo GameObject/`Animator` của `Gate` vào ô binding của track theo giao diện Editor.
4. Kéo clip `Gate_Open` vào track, đặt vị trí bắt đầu ở 0,0 s và thời lượng phù hợp với clip.
5. Tạo track `NPC Animation` thứ hai, binding tới Animator của NPC và đặt clip `NPC_LookAtGate` từ 1,5 s.

**Chú ý:** trong Timeline Editor, việc kéo clip, track offset hoặc chuyển clip giữa đối tượng có thể làm thay đổi tư thế/Transform gốc. Kiểm tra **Track Offsets / Apply Scene Offsets** (tên cụ thể tùy Unity version) trước khi điều chỉnh vị trí actor. Đừng sửa một transform đã được motor gameplay sở hữu mà không có bước bàn giao trước cutscene.

### 5.3. Tạo Audio Track

1. Chọn **Audio Track**, đặt tên `Gate SFX`.
2. Gán AudioSource `SfxSource` nếu track yêu cầu/cho phép binding trong cấu hình của bạn.
3. Kéo AudioClip tiếng máy vào, đặt start 0,3 s.
4. Kiểm tra AudioSource: `Spatial Blend = 0` khi muốn âm thanh mang tính điện ảnh/UI không đổi theo vị trí, hoặc cấu hình 3D sound nếu tiếng cổng cần phát từ vị trí cổng.
5. Điều chỉnh volume, mixer routing và fading/blending theo chức năng track của phiên bản đang dùng. Nghe trực tiếp trong Play Mode và trên thiết bị đích.

Một Audio Track khác có thể phát nhạc nền hoặc âm chuyển cảnh. Nếu hệ AudioManager đang điều khiển cùng AudioSource, tách AudioSource hoặc bàn giao quyền playback rõ ràng: **hai hệ cùng Play/Stop một AudioSource có thể cắt tiếng của nhau**.

### 5.4. Tạo Activation Track

1. Thêm **Activation Track**, binding tới `WarningLight`.
2. Đặt Activation Clip trong khoảng **1,0–3,8 s**.
3. Kiểm tra GameObject đó được active trong khoảng clip và trạng thái ở ngoài khoảng clip theo thiết lập của track.
4. Xác định **Post-playback State**: nếu đèn chỉ xuất hiện trong cutscene, thường muốn **Revert** hoặc một trạng thái rõ ràng sau khi sequence dừng; nếu đèn phải sáng vĩnh viễn, chuyển quyền quyết định sang logic gameplay sau khi kết thúc.

**Phân biệt:** Activation Clip không giống signal “bật đèn một lần”. Khi bạn tua timeline qua nhiều thời điểm, activation được đánh giá theo vị trí thời gian hiện tại. Nếu GameObject cần giữ trạng thái sau cutscene, hãy thiết kế kết quả gameplay riêng, vì Stop/Wrap Mode có thể hoàn nguyên hoặc để lại trạng thái theo cấu hình.

## 6. Điều phối camera với Cinemachine và Timeline

Camera là phần dễ làm lộ sự không đồng bộ giữa editor preview và runtime. Một sequence tốt phải biết **camera nào sở hữu góc nhìn vào từng thời điểm**.

### Trường hợp dùng Cinemachine

Khi dự án cài package Cinemachine và phần tích hợp Timeline tương thích:

1. Main Camera có **Camera** và **Cinemachine Brain**.
2. Tạo hai virtual camera/camera rig Cinemachine: `GateWideShot` và `GateCloseShot` (tên component có thể khác giữa các phiên bản Cinemachine).
3. Thêm **Cinemachine Track** trong Timeline; binding tới đầu ra/Brain phù hợp theo phiên bản.
4. Đặt các shot vào timeline, chọn thời gian bắt đầu, thời lượng và vùng overlap/blend.
5. Bảo đảm các camera shot nhắm đúng Gate/NPC bằng các target follow/look-at phù hợp.
6. Kiểm tra khi cutscene kết thúc, camera gameplay lấy lại quyền điều khiển; không để Cinemachine shot điện ảnh giữ ưu tiên ngoài ý muốn.

**Version note:** giữa các phiên bản Cinemachine, tên **Virtual Camera**, **Cinemachine Camera**, loại clip và track integration có thể thay đổi. Dự án phải sử dụng đúng package/giao diện của phiên bản đang cài, không copy nguyên API từ một phiên bản khác mà mặc định biên dịch.

### Trường hợp không dùng Cinemachine

Bạn vẫn có thể điều phối camera bằng Animation Track trên camera rig hoặc script điều khiển một Camera:

- Tạo các Transform `WideShotAnchor`, `CloseShotAnchor`.
- Di chuyển/rotate camera rig theo clip hoặc hệ script có thời gian hòa trộn.
- Giữ đúng **một AudioListener** đang hoạt động; tránh bật hai camera có AudioListener cùng lúc.
- Dành quyền điều khiển camera cho timeline trong cutscene rồi trả lại cho gameplay camera controller.

**Đừng đồng thời cho script camera theo player ghi Transform trong `LateUpdate` và Animation Track ghi cùng Transform.** Hệ nào sở hữu pose phải được xác định; disable camera-follow gameplay trong cutscene hoặc chuyển toàn bộ quyền điều khiển qua một camera rig có thể thay đổi mode.

### Cinematic blend không phải hai camera render cùng lúc

Nhiều hệ camera điện ảnh phối hợp bằng cách blend **tư thế/ống kính** giữa virtual cameras để một Main Camera trình diễn kết quả. Điều này khác với việc tự bật/tắt hai GameObject có component Camera rồi hy vọng Unity tự hòa trộn hình ảnh.

## 7. Signal, marker và các sự kiện tức thời

Timeline có thể gửi thông báo tại một mốc bằng **Signal Emitter** (và Signal Track/Marker Track phù hợp với Editor). Một **Signal Receiver** cấu hình phản ứng với Signal Asset đó.

### Ví dụ phát VFX tại 4,2 giây

1. Chuẩn bị GameObject `GateVfx` có ParticleSystem hoặc script phát hiệu ứng; ban đầu có thể chưa phát.
2. Trên Timeline, thêm Signal Track/Signal Emitter tại **4,2 s**.
3. Tạo hoặc chọn Signal Asset `GateDustCue`.
4. Gắn `SignalReceiver` vào một GameObject phù hợp, binding Signal Track tới receiver khi giao diện yêu cầu.
5. Cấu hình reaction của `GateDustCue` để gọi phương thức public như `PlayDust()` trên một component VFX.
6. Trong Play Mode, kiểm tra hiệu ứng được phát một lần khi playback đi qua marker.

Script ví dụ trên đối tượng VFX:

```csharp
using UnityEngine;

public sealed class TimelineDustCue : MonoBehaviour
{
    [SerializeField] private ParticleSystem dustParticles;

    public void PlayDust()
    {
        if (dustParticles == null) return;

        dustParticles.Play();
    }
}
```

Trong Signal Receiver, chọn đối tượng chứa `TimelineDustCue` rồi chọn phương thức `PlayDust` từ danh sách callback. Không đặt code gây sát thương hoặc mở khóa vật phẩm quan trọng trực tiếp trong một signal chỉ phục vụ trình diễn.

### Vì sao không dùng signal làm nguồn duy nhất của kết quả gameplay?

- Nếu người chơi **bỏ qua cutscene** bằng `Stop()` trước 4,2 s, marker có thể chưa được phát.
- Nếu một hệ thống đặt `director.time` rồi `Evaluate()` để tua, cơ chế phát notification phụ thuộc cách đánh giá Timeline/marker flags và không tương đương mọi trường hợp playback thời gian thực.
- Nếu cutscene bị dỡ scene hoặc GameObject receiver bị disable, callback có thể không có đối tượng nhận.
- Tua lùi, loop hoặc phát lại có thể làm signal xuất hiện nhiều lần trong những cấu hình cụ thể.

Vì vậy: **signal cho nhịp trình diễn**, còn **quest state, phần thưởng, quyền truy cập vùng mới và save data** cần một hàm hoàn tất idempotent trong tầng gameplay.

## 8. Điều phối Control Track và sequence lồng nhau

Một cutscene đôi khi chứa hiệu ứng hạt, prefab tạm thời hoặc một sequence con:

- **Control Track** có thể điều khiển ParticleSystem/PlayableDirector được tham chiếu và một số chế độ điều khiển khác theo hỗ trợ của phiên bản Timeline.
- Khi điều khiển một **PlayableDirector con**, xem trình tự cấp cha có quyền thay đổi playback/time của con không; tránh đồng thời gọi `Play()` cho director con từ một hệ khác.
- Khi clip kiểm soát object được tạo tạm thời, xác định **ai hủy hoặc thu hồi instance** và trạng thái cần giữ sau khi clip kết thúc.
- Không đưa logic gameplay cốt lõi vào một cây director lồng nhau mà không có vòng đời và xử lý skip; càng nhiều tầng, việc đánh giá end-state càng khó đoán.

Một số mục trong Control Track có thể hỗ trợ prefab/particle theo lựa chọn trong Inspector; phần hỗ trợ chính xác phụ thuộc Unity version/package. **Kiểm tra loại Control Clip và Source GameObject/Prefab trực tiếp trong Editor**, đừng giả định nó thay cho một hệ quản lý spawn đối tượng đầy đủ.

Đối với hiệu ứng ngắn và có thể phát lại, một **Signal** tới VFX manager thường rõ hơn. Đối với hiệu ứng có thời lượng cần đồng bộ và có cơ chế preview, **Control Track** hoặc Activation Track có thể phù hợp hơn.

## 9. C# điều khiển PlayableDirector: phát, bỏ qua và khôi phục gameplay

Trong nhiều game, trình điều phối cần:

1. Ngăn input điều khiển nhân vật hoặc AI ghi pose khi Timeline nhận quyền.
2. Phát director tại thời điểm 0.
3. Xử lý người chơi chọn Skip hoặc sequence phát đến cuối.
4. Khôi phục các component/GUI đã tắt, không để game bị khóa.
5. Áp dụng **kết quả gameplay** (ví dụ cổng đã mở) đúng một lần.

Script sau làm minh bạch vòng đời. Nó dùng callback `PlayableDirector.stopped` và yêu cầu trong Inspector đặt **Wrap/Extrapolation = None** cho sequence kết thúc tự nhiên. Nếu dùng Hold, Loop hoặc điều khiển Manual, hãy thiết kế một cơ chế xác nhận kết thúc khác phù hợp.

### 9.1. `CutsceneCoordinator.cs`

```csharp
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Playables;

[RequireComponent(typeof(PlayableDirector))]
public sealed class CutsceneCoordinator : MonoBehaviour
{
    [SerializeField] private PlayableDirector director;

    [Header("Gameplay only; do not disable the Timeline host")]
    [SerializeField] private Behaviour[] gameplayBehaviours =
        new Behaviour[0];

    [SerializeField] private GameObject[] gameplayHud =
        new GameObject[0];

    [Header("Apply durable gameplay outcome once")]
    [SerializeField] private UnityEvent onSequenceResolved;

    private bool running;
    private bool[] previousBehaviourStates;
    private bool[] previousHudStates;

    private void Awake()
    {
        if (director == null)
            director = GetComponent<PlayableDirector>();
    }

    private void OnEnable()
    {
        if (director != null)
            director.stopped += OnDirectorStopped;
    }

    private void OnDisable()
    {
        if (director != null)
            director.stopped -= OnDirectorStopped;

        // Scene unloading/disabling the host is cancellation, not
        // automatically a successful story outcome.
        if (running)
        {
            running = false;
            if (director != null)
                director.Stop();

            RestoreGameplay();
        }
    }

    public void PlaySequence()
    {
        if (running || director == null ||
            director.playableAsset == null)
            return;

        CacheAndSuspendGameplay();

        running = true;
        director.time = 0.0;
        director.Play();
    }

    public void SkipSequence()
    {
        if (!running) return;

        // Stop normally triggers director.stopped.
        // ResolveSequence below is idempotent if it was called there.
        director.Stop();
        ResolveSequence();
    }

    private void OnDirectorStopped(PlayableDirector source)
    {
        if (source == director)
            ResolveSequence();
    }

    private void ResolveSequence()
    {
        if (!running) return;

        running = false;
        RestoreGameplay();

        // Wire a gameplay method that commits the final quest/gate
        // state. It must itself be safe if called more than once.
        onSequenceResolved?.Invoke();
    }

    private void CacheAndSuspendGameplay()
    {
        previousBehaviourStates =
            new bool[gameplayBehaviours.Length];

        for (int i = 0; i < gameplayBehaviours.Length; i++)
        {
            Behaviour behaviour = gameplayBehaviours[i];
            if (behaviour == null) continue;

            previousBehaviourStates[i] = behaviour.enabled;
            behaviour.enabled = false;
        }

        previousHudStates = new bool[gameplayHud.Length];

        for (int i = 0; i < gameplayHud.Length; i++)
        {
            GameObject hud = gameplayHud[i];
            if (hud == null) continue;

            previousHudStates[i] = hud.activeSelf;
            hud.SetActive(false);
        }
    }

    private void RestoreGameplay()
    {
        if (previousBehaviourStates != null)
        {
            for (int i = 0; i < gameplayBehaviours.Length; i++)
            {
                if (gameplayBehaviours[i] != null)
                    gameplayBehaviours[i].enabled =
                        previousBehaviourStates[i];
            }
        }

        if (previousHudStates != null)
        {
            for (int i = 0; i < gameplayHud.Length; i++)
            {
                if (gameplayHud[i] != null)
                    gameplayHud[i].SetActive(previousHudStates[i]);
            }
        }

        previousBehaviourStates = null;
        previousHudStates = null;
    }
}
```

### 9.2. Gắn component và gọi phương thức

1. Gắn `CutsceneCoordinator` cùng GameObject `GateSequenceDirector` có `PlayableDirector`.
2. Chọn `director` đúng component; bật **Play On Awake = false**.
3. Đặt **Wrap/Extrapolation Mode = None** để sequence có điểm dừng tự nhiên, rồi xác minh thực tế bằng Play Mode.
4. Trong `gameplayBehaviours` chỉ đặt script đang điều khiển **motor/input/camera gameplay hoặc AI liên quan** mà bạn muốn khóa. **Không** đặt `PlayableDirector`, `CutsceneCoordinator`, Animator được Timeline dùng hoặc receiver cần chạy trong sequence.
5. Trong `gameplayHud` gán các UI cần ẩn; giữ UI Skip riêng có thể vẫn hoạt động.
6. Gọi `PlaySequence()` khi người chơi kích hoạt cutscene (ví dụ thông qua trigger/cơ chế nhiệm vụ).
7. Nút Skip gọi `SkipSequence()`.
8. Trong `onSequenceResolved`, cấu hình một phương thức gameplay có nhiệm vụ **xác nhận cổng đã mở và cập nhật tiến trình**, không chỉ chờ Animation Clip tự giữ vị trí.

### Những giới hạn phải nhớ

- **Skip không đồng nghĩa tua tới frame cuối.** Trong ví dụ, Skip gọi `Stop()` và sau đó xác nhận kết quả gameplay. Nếu thế giới phải giữ cổng ở tư thế mở, logic kết quả cần đặt cổng/Animator/Collider vào trạng thái nhất quán theo thiết kế. Không dựa vào việc clip chắc chắn đã chạy hết.
- Một director đang phát nếu bị **Stop từ hệ khác** cũng kích hoạt `stopped` và được tính là “resolved” trong ví dụ. Nếu dự án phân biệt **kết thúc thành công**, **bị hủy** và **skip**, hãy tạo một enum kết quả/cơ chế điều phối rõ ràng thay vì coi mọi Stop là thành công.
- Các mảng trong Inspector nên để các phần tử hợp lệ, không chèn null hoặc thay đổi kích thước trong lúc cutscene đang chạy. Ví dụ chụp trạng thái trước khi disable để không bật nhầm những component vốn đã tắt.
- Nếu Gameplay input được quản lý bằng `PlayerInput`, việc enable lại component có thể ảnh hưởng active action map. Trong dự án có UI/pause phức tạp, nên có **input-mode controller** riêng thay vì bật/tắt PlayerInput và kỳ vọng map trước đó tự khôi phục.
- Khi cutscene kết thúc, `RestoreGameplay()` chỉ khôi phục **enabled/activeSelf** đã chụp; nó không phục hồi mọi thuộc tính Animator, Transform, camera priority hoặc audio state. Những tài nguyên Timeline điều khiển cần **post-playback policy và gameplay handoff** riêng.
- Không vô hiệu hóa GameObject của chính Coordinator trong Activation Track. `OnDisable` trong script xem đó là hủy bất thường, không xác nhận hoàn tất quest.

### Tính idempotent của kết quả gameplay

Giả sử quest có cờ `gateUnlocked`. Phương thức xác nhận kết quả nên an toàn khi gọi lại:

```csharp
using UnityEngine;

public sealed class GateOutcome : MonoBehaviour
{
    [SerializeField] private GameObject gateClosedVisual;
    [SerializeField] private GameObject gateOpenVisual;

    private bool gateUnlocked;

    public void CommitGateOpened()
    {
        if (gateUnlocked) return;
        gateUnlocked = true;

        if (gateClosedVisual != null)
            gateClosedVisual.SetActive(false);

        if (gateOpenVisual != null)
            gateOpenVisual.SetActive(true);

        // Gọi quest/save system tại đây theo schema của game.
    }
}
```

Ví dụ là **trạng thái runtime**, không tự ghi file save. Trong dự án thực tế, `gateUnlocked` cần được lấy/đẩy qua save/quest system phù hợp và phải xét trường hợp Timeline còn giữ quyền điều khiển cổng khi `CommitGateOpened` chạy. Phần kết quả gameplay nên điều khiển **đối tượng trạng thái cuối** không bị Timeline ghi đè sau khi handoff.

## 10. Thời gian, preview và khôi phục trạng thái

Unity Timeline hỗ trợ chỉnh sửa khi đang xem preview trong Editor, nhưng thao tác đó không hoàn toàn giống luồng gameplay thật:

| Tình huống | Điều có thể khác | Cách kiểm tra |
| --- | --- | --- |
| Scrub kéo thanh thời gian | Track được đánh giá tại một mốc, không nhất thiết mọi signal một-lần được gửi như playback | Dùng Play Mode để kiểm chứng gameplay events |
| `director.time = t; Evaluate()` | Tua/đánh giá trực tiếp có thể không có cùng các notification như phát tuyến tính | Không dựa riêng vào signal cho kết quả gameplay |
| Wrap Mode **Hold** | Director giữ trạng thái/pose cuối theo chính sách của hệ phát | Nếu cần callback kết thúc, thiết kế điểm dừng rõ ràng |
| Wrap Mode **Loop** | Sequence chạy lặp và có thể phát lại marker | Chặn side effects lặp lại nếu không mong muốn |
| Wrap Mode **None** | Sequence dừng ở cuối theo thiết lập Director | Kiểm tra `stopped` và trạng thái các track |
| Skip bằng `Stop()` | Các clip/marker chưa chạy có thể bị bỏ qua | Dùng `onSequenceResolved` để áp final state |
| Scene unload / disabling director | Bindings/receivers có thể không còn tồn tại | Hủy có kiểm soát, không giả định sequence đã hoàn tất |

### Track state vs. trạng thái gameplay

Ví dụ đèn cảnh báo chỉ bật trong khoảng **1,0–3,8 s**. Bạn có thể dùng Activation Track để có preview trực quan. Nhưng nếu một nhiệm vụ yêu cầu đèn **tắt vĩnh viễn sau khi cửa mở**, hãy để gameplay xác nhận kết quả sau sequence, thay vì đoán trạng thái của Activation Track khi Stop ở các thời điểm khác nhau.

### Cách xử lý pause và slow motion

`PlayableDirector.timeUpdateMode` quy định đồng hồ cập nhật (ví dụ Game Time, Unscaled Game Time, DSP Clock hoặc Manual theo khả năng phiên bản). Nếu game đặt `Time.timeScale = 0`:

- Một director theo **Game Time** có thể dừng tiến độ cùng game.
- Nếu cutscene vẫn cần phát trong pause menu, cân nhắc **Unscaled Game Time** và kiểm tra cả Animator, audio và UI được điều khiển.
- **DSP Clock** liên quan tới đồng bộ theo thời gian âm thanh khi phù hợp.
- Chế độ **Manual** yêu cầu hệ code điều khiển thời gian/đánh giá có chủ đích.

Không thay đổi mode chỉ để “sửa” một clip không chạy mà chưa xem quyền sở hữu `Time.timeScale`, Animator update mode và AudioSource.

## 11. Audio, hình ảnh và vật lý khi cùng bị Timeline điều khiển

### Animation và motor

Nếu Timeline điều khiển Animator của một NPC đang được NavMeshAgent/CharacterController/Rigidbody vận hành, cần quyết định:

1. NPC có đứng yên hoặc chuyển sang trạng thái cinematic trước khi Play không?
2. Có cần tắt script đi bộ/AI nhưng giữ Animator để phát clip không?
3. Root motion của animation có được áp vào vị trí world không, hay clip in-place?
4. Khi kết thúc, NPC lấy lại state/path/velocity nào?

Đừng tắt Animator đang được Animation Track điều khiển, rồi kỳ vọng clip vẫn có pose bình thường. Với dynamic Rigidbody, đừng để Timeline sửa Transform liên tục trong khi physics solver cũng điều khiển nó; nếu cần cinematic physics, lựa chọn kinematic hoặc thiết kế đồng bộ có kiểm chứng tùy loại đối tượng.

### Audio và hiệu ứng

- Tiếng máy mở cổng nên đi cùng chuyển động cổng, nhưng **thời gian trong Timeline** không tự bảo đảm đồng bộ từng sample với mọi đường render/physics.
- AudioSource 3D chịu ảnh hưởng vị trí người nghe (AudioListener), spatial blend, mixer và nguồn phát. Khi camera chuyển, người nghe có thể đổi vị trí và tiếng cổng nghe khác.
- Camera trong scene chỉ nên có **một AudioListener active** cho cấu hình thông thường.
- Nếu ParticleSystem/VFX kết thúc sau Timeline, phải quyết định dừng/ngắt hay cho kết thúc tự nhiên; Control Track/Signal Receiver có thể yêu cầu cleanup riêng khi Skip.
- Đối với build di động, texture, animation clips, audio clips và Cinemachine rigs đều có chi phí bộ nhớ và CPU/GPU. Timeline không tự tối ưu toàn bộ nguồn lực đó.

## 12. Ma trận kiểm thử và cách debug

Trước tiên chọn đúng GameObject có `PlayableDirector` trong Hierarchy và quan sát Timeline khi Play. Kiểm tra các binding trực tiếp ở Director/Timeline Editor, track mute/lock, component active và asset references.

| Mã | Tình huống | Kết quả mong đợi |
| --- | --- | --- |
| TL-01 | Gọi `PlaySequence` khi gameplay đang chạy | Player mất quyền điều khiển, director phát từ 0 |
| TL-02 | Gate Animation Track từ 0 đến 1,8 s | Cổng đổi pose đúng clip, không bị motor ghi đè |
| TL-03 | Audio Track bắt đầu 0,3 s | Nghe tiếng máy tại thời điểm hợp lý |
| TL-04 | Activation Track trong 1,0–3,8 s | WarningLight active theo clip, post-playback đúng policy |
| TL-05 | Cinemachine Track hai shot | Main Camera đổi góc/blend đúng, gameplay camera được trả quyền |
| TL-06 | Signal tại 4,2 s | VFX được phát khi playback đi qua marker |
| TL-07 | Phát hết với Wrap Mode None | Director dừng; trạng thái gameplay được khôi phục một lần |
| TL-08 | Bấm Skip ở 2,0 s | Input/UI được khôi phục; kết quả mở cổng vẫn được áp |
| TL-09 | Bấm Skip nhiều lần | Không gọi kết quả/hoàn thành nhiều lần |
| TL-10 | Dỡ scene khi sequence đang phát | Không giữ reference hỏng hoặc bật sai state scene mới |
| TL-11 | NPC có motor trước cutscene | Motor tạm ngừng ghi pose; quay lại đúng sau sequence |
| TL-12 | Loop/replay sequence | Các signal và kết quả gameplay không bị lặp ngoài ý muốn |
| TL-13 | Pause/TimeScale = 0 | Thời gian director đúng chính sách Time Update Mode |
| TL-14 | Player build trên thiết bị đích | Đủ clip/AudioClip/Cinemachine asset, không có spike quá mức |

### Chẩn đoán lỗi thường gặp

| Lỗi quan sát | Nguyên nhân phổ biến | Cách kiểm tra |
| --- | --- | --- |
| Timeline chạy nhưng đối tượng không animate | Track chưa binding tới đúng Animator hoặc clip/Avatar không hợp lệ | Xem binding ở Director, clip import, Animator |
| Camera vẫn bám player | Gameplay camera controller còn ghi pose hoặc Cinemachine Brain/track thiếu binding | Kiểm tra quyền sở hữu camera, Main Camera và Brain |
| Audio không phát | Track/AudioSource/mixer/mute hoặc clip thiếu | Kiểm tra Audio Track, AudioListener, volume và build |
| Đèn không bật | Activation Track trỏ sai GameObject, clip không phủ mốc thời gian | Chọn đúng binding và Post-playback State |
| Cutscene xong player không đi | Script input/motor chưa được enable lại, map input sai | Kiểm tra snapshot và action map |
| Skip làm cổng quay về đóng | Chỉ trông chờ animation ở frame cuối | Thực thi kết quả gameplay idempotent sau Stop |
| Signal không chạy khi tua | Playback không đi qua marker theo điều kiện gửi notification | Kiểm chứng bằng Play Mode, không dùng signal cho quest state |
| Signal/VFX chạy lặp | Loop hoặc emitter phát lại, không có kiểm soát idempotence | Kiểm tra cấu hình marker và receiver |
| NPC đứng sai vị trí khi kết thúc | Track offsets, root motion hoặc motor AI cùng điều khiển | Kiểm tra ownership và vị trí scene gốc |
| FPS giảm trong cutscene | Nhiều Animator, VFX, AudioSources, camera passes | Đo Profiler/render/CPU/GC trên thiết bị đích |

Để đo, dùng **Unity Profiler** quan sát Animator, Scripts, Audio, Rendering, Memory và timeline/playables khi được hiển thị bởi phiên bản Editor. Thử cả Play Mode và **player build thực tế**; preview không chứng minh asset đã được đóng gói, audio timing và hiệu năng sẽ giống hệt trên điện thoại/console/PC.

## 13. Bài tập thực hành: cutscene mở cổng có thể bỏ qua

**Bối cảnh:** dựng sequence `GateOpening` dài mục tiêu **6 giây** trong scene `GateSequenceLab`. Cổng có clip mở dài 1,8 s; một tiếng động cơ dài khoảng 1,1 s; một đèn cảnh báo cần active từ 1,0 đến 3,8 s; NPC có clip nhìn cổng; hai góc camera; một hiệu ứng bụi được gửi bằng signal.

### Đề bài

1. Tạo `GateOpening.playable` và PlayableDirector; gán đúng bindings cho Gate Animator, NPC Animator, AudioSource và WarningLight.
2. Đặt clip Animation của Gate ở 0–1,8 s; Audio của tiếng máy từ 0,3 s; Activation Clip ở 1,0–3,8 s.
3. Tạo hai góc camera toàn cảnh và cận cảnh; nếu dùng Cinemachine, bố trí shot và kiểm tra blend trên cùng Main Camera có Brain.
4. Đặt signal `GateDustCue` ở 4,2 s và nhận bằng `TimelineDustCue.PlayDust()`.
5. Gắn `CutsceneCoordinator`, khóa gameplay motor/input trong khi Play, giữ khả năng bấm Skip.
6. Gắn `GateOutcome.CommitGateOpened()` vào `onSequenceResolved`. Khi skip sớm, cổng vẫn phải được xác nhận ở trạng thái mở theo logic gameplay.
7. Kiểm tra việc phát hết, skip ở 2,0 s, skip nhiều lần, phát lại sequence, pause và dỡ scene.
8. Chạy build trên thiết bị đích nếu có; xác nhận audio, camera, asset dependencies và độ mượt.

### Câu hỏi tự đối chiếu

**1. Vì sao Animation Track đã có clip mà NPC vẫn đứng yên?**

Vì clip là nội dung thời gian, còn **binding** quyết định Animator instance nào được điều khiển. Nếu binding sai hoặc rig/Avatar không tương thích, NPC sẽ không phát pose như mong muốn.

**2. Vì sao không dùng Activation Track để lưu “cổng đã mở vĩnh viễn”?**

Vì Activation Clip được đánh giá theo thời gian và Post-playback State, có thể thay đổi khi tua/Stop. Trạng thái cổng sau cutscene là **kết quả gameplay** cần được xác nhận riêng.

**3. Khi skip ở 2,0 s, signal ở 4,2 s có bắt buộc phát không?**

Không. Chưa đi qua marker nên không nên dựa vào signal đó cho logic hoàn tất quest. Bỏ qua cutscene phải áp final state qua coordinator.

**4. Đang dùng Animator Controller cho player thì có cần Timeline không?**

Animator Controller phù hợp với chuyển đổi theo trạng thái gameplay như Idle/Run/Attack. Timeline hữu ích khi phải **phối hợp nhiều hệ trên cùng một trục thời gian**: diễn xuất, camera, tiếng động và activation.

**5. Vì sao camera TPS bị giật trong lúc cutscene?**

Có thể camera-follow gameplay vẫn ghi Transform trong khi Timeline/Cinemachine điều khiển camera. Tắt hoặc bàn giao owner camera đúng lúc, kiểm tra binding và thứ tự cập nhật.

**6. Nếu muốn cutscene vẫn chạy khi `Time.timeScale = 0` thì làm gì?**

Kiểm tra `PlayableDirector.timeUpdateMode`, cân nhắc **Unscaled Game Time**, đồng thời kiểm tra Animator, AudioSource và các hệ liên quan. Không chỉ đổi mỗi `timeUpdateMode` rồi mặc định mọi thành phần sẽ hoạt động như mong muốn.

**7. Cách tránh gọi kết quả mở cổng hai lần là gì?**

`CutsceneCoordinator.ResolveSequence()` kiểm tra cờ `running`, còn `GateOutcome.CommitGateOpened()` kiểm tra `gateUnlocked`. Dùng cả **guard ở orchestration** và **idempotence của gameplay**.

## 14. Ghi nhớ

Một cutscene Unity có cấu trúc rõ ràng khi:

- **Timeline Asset** chứa nhịp dựng; **PlayableDirector** chạy asset và giữ bindings scene.
- **Animation Track** điều khiển pose, **Audio Track** phát âm thanh, **Activation Track** điều khiển active state, **Control Track** có thể quản lý đối tượng/hệ lồng nhau.
- **Cinemachine Track** hoặc camera rig thích hợp điều phối góc nhìn; chỉ một hệ sở hữu camera trong từng pha.
- **Signal** giúp đồng bộ hiệu ứng tức thời, nhưng không phải nguồn đáng tin cậy duy nhất cho quest/save outcome khi có skip và tua.
- **Coordinator** khóa và trả quyền gameplay, xử lý kết thúc/skip/hủy, áp kết quả gameplay đúng một lần.
- **Post-playback State, Wrap Mode và Time Update Mode** là phần thiết kế, không phải tùy chọn có thể bỏ qua.
- **Kiểm thử từ scene tới player build** xác nhận callback, audio timing, asset references và hiệu năng.

Câu hỏi quan trọng nhất khi thiết kế một cutscene là: **“Ai đang điều khiển đối tượng này tại thời điểm hiện tại, và ai sẽ nhận quyền sau khi Timeline kết thúc hoặc bị bỏ qua?”** Trả lời rõ câu hỏi đó giúp bạn điều phối animation, camera, âm thanh và đối tượng một cách ổn định trong **GAME_UNITY**.
