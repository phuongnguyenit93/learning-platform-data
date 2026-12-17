# Xử lý skip, pause, tua và trạng thái khi kết thúc

Một đoạn điện ảnh (*cutscene*) có thể diễn ra đúng ý trong Unity Editor nhưng vẫn gây lỗi gameplay: người chơi bấm **Skip** khiến cánh cửa không mở, bấm **Pause** mà Timeline vẫn chạy, kéo thanh tua làm âm thanh phát lại, hoặc đoạn phim kết thúc nhưng camera không trả về nhân vật. Nguyên nhân thường không nằm ở chất lượng animation mà ở **hợp đồng vòng đời của cutscene**.

Bài thuộc chương **Timeline và điện ảnh** của module **GAME_UNITY**. Trong dự án Unity có scene, GameObject, prefab, Animator, camera, âm thanh, C# và `MonoBehaviour`, một cutscene cần phối hợp hình ảnh với trạng thái gameplay và quá trình chuyển scene. Mục tiêu là dùng **Timeline/PlayableDirector** để phát nội dung, nhưng quản lý **skip, pause, seek và hậu điều kiện** bằng quy tắc có thể dự đoán và kiểm thử trên thiết bị đích.

Sau bài học, bạn có thể:

- Phân biệt trạng thái phát Timeline với trạng thái tiến trình trò chơi.
- Dùng `PlayableDirector.Play`, `Pause`, `Resume`, `Stop`, `time` và `Evaluate` đúng mục đích.
- Chọn nguồn thời gian khi game bị pause bằng `Time.timeScale`.
- Xây dựng một đường kết thúc chung cho **tự hoàn tất**, **skip** và **hủy**, không kích hoạt phần thưởng/sự kiện hai lần.
- Biết vì sao việc tua hoặc skip không thể dựa vào các Signal giữa Timeline để bảo đảm gameplay đã hoàn thành.
- Khôi phục input, camera, UI và trạng thái scene sau một cutscene.

## 1. Tách trình phát điện ảnh khỏi trạng thái gameplay

**Timeline** sắp xếp các track và clip theo thời gian, còn **PlayableDirector** điều khiển một Timeline asset đã gắn với các đối tượng trong scene. Track có thể ảnh hưởng Animator, camera, AudioSource, Activation Track hoặc phát thông báo qua Signal.

Tuy nhiên, Timeline nên được xem trước hết là **bộ trình diễn**. Game vẫn cần một hệ thống có thẩm quyền quyết định việc gì phải xảy ra khi cutscene hoàn thành.

Ví dụ cutscene mở cửa:

| Phần | Vai trò | Khi Skip cần gì? |
| --- | --- | --- |
| Animation nhân vật kéo cần gạt | Trình diễn động tác | Không nhất thiết phát hết từng frame. |
| Camera quay cận cảnh | Trình diễn góc nhìn | Trả camera về gameplay. |
| Âm thanh cơ cấu cửa | Phản hồi nghe nhìn | Ngừng hoặc chuyển phù hợp, không phát chồng. |
| Cửa được mở và lưu trạng thái | **Kết quả gameplay có thẩm quyền** | Vẫn phải mở cửa, dù bỏ qua clip. |
| Input nhân vật bị khóa | Quyền điều khiển tạm thời | Phải được trả lại đúng lúc. |

Nếu chỉ đặt một Signal “mở cửa” tại giây 4,2 nhưng người chơi skip ở giây 1,5, bạn **không nên giả định** Signal đó sẽ được phát khi tua hoặc dừng. Đường kết thúc của trò chơi phải tự bảo đảm hậu điều kiện, chẳng hạn **`doorUnlocked = true`**.

## 2. PlayableDirector và ý nghĩa từng thao tác

Đặt `PlayableDirector` trên một GameObject đang hoạt động trong scene, gán **Playable Asset** là Timeline asset và các track bindings tương ứng.

| API / thuộc tính | Ý nghĩa | Lưu ý |
| --- | --- | --- |
| `Play()` | Bắt đầu/khởi chạy phát Timeline. | Cần asset và binding hợp lệ. |
| `Pause()` | Tạm dừng playback mà không coi là kết thúc. | Đừng dùng Pause để thay thế nghiệp vụ Skip. |
| `Resume()` | Tiếp tục playback đã tạm dừng. | Chỉ gọi khi có phiên đang chờ tiếp tục. |
| `Stop()` | Dừng playback và kết thúc phiên phát. | Có thể thay đổi hoặc đặt lại trạng thái do graph điều khiển; đừng dựa vào pose cuối còn nguyên. |
| `time` | Thời gian phát hiện tại, kiểu `double` (giây Timeline). | Có thể chỉnh trực tiếp khi seek. |
| `duration` | Thời lượng có hiệu lực của playable. | Kiểm tra hợp lệ; nội dung dạng vô hạn/loop cần chính sách khác. |
| `Evaluate()` | Đánh giá graph ở thời gian hiện tại, hữu ích sau khi đổi `time`. | Không đồng nghĩa “phát lại mọi Signal/tác dụng phụ trong khoảng đã tua”. |
| `state` | Trạng thái phát, như Playing hoặc Paused. | Không đủ để xác định kết quả gameplay của cutscene. |
| `stopped` | Event báo director đã dừng. | Không tự phân biệt dừng tự nhiên với `Stop()` do code khác gọi. |

Hai cấu hình cũng rất quan trọng:

- `PlayableDirector.extrapolationMode` với `DirectorWrapMode.None` phù hợp ví dụ **cutscene phát một lần, có điểm kết thúc**. `Hold` giữ trạng thái được đánh giá ở mốc cuối theo cơ chế của director; `Loop` lặp lại nên **không tự có điểm kết thúc** cho một cutscene yêu cầu mở khóa gameplay.
- `PlayableDirector.timeUpdateMode` quyết định nguồn thời gian: `DirectorUpdateMode.GameTime`, `UnscaledGameTime`, `DSPClock` hoặc `Manual`. Chọn theo yêu cầu gameplay, âm thanh và điều khiển phát.

Trong bài này, **một component duy nhất sở hữu quyền Play/Pause/Seek/Stop của director**. Script khác, nút UI hoặc hệ thống hội thoại gọi API của component đó, **không trực tiếp gọi `director.Stop()`**. Quy tắc này tránh hiểu nhầm một lệnh dừng bên ngoài là kết thúc hợp lệ.

## 3. Phân biệt Completed, Skipped, Cancelled

Ba lý do kết thúc có thể yêu cầu kết quả khác nhau:

| Lý do | Ý nghĩa | Hậu điều kiện minh họa |
| --- | --- | --- |
| **Completed** | Timeline phát hết một lần theo luồng thông thường. | Mở cửa, trả input/camera, ghi cờ tiến trình. |
| **Skipped** | Người chơi cố ý bỏ qua phần trình diễn. | **Cũng** mở cửa, trả input/camera, ghi cờ tiến trình. |
| **Cancelled** | Cutscene bị ngắt do đổi scene, hủy nhiệm vụ hoặc đối tượng bị vô hiệu hóa. | Dọn UI/camera/input; **không tự ghi nhận nhiệm vụ hoàn tất** trừ khi thiết kế yêu cầu. |

Điểm mấu chốt là **một đường cleanup** và **một đường commit kết quả** có kiểm soát:

```mermaid
flowchart TD
    A["Begin: khóa input, chọn camera điện ảnh"] --> B["PlayableDirector.Play"]
    B --> C{"Sự kiện gì?"}
    C -->|Hết Timeline| D["Completed"]
    C -->|Người chơi Skip| E["Skipped"]
    C -->|Unload/Hủy| F["Cancelled"]
    D --> G["Commit kết quả gameplay"]
    E --> G
    F --> H["Cleanup chung"]
    G --> H
    H --> I["Trả camera, input, UI; kết thúc phiên"]
```

**Idempotent** nghĩa là gọi đường kết thúc hai lần không được làm nhiệm vụ hoàn thành hai lần, phát thưởng hai lần hoặc khởi chạy hai lần tải scene. Thông thường cần một cờ trạng thái và đặt cờ **trước** khi gọi `Stop()` hoặc phát event kết thúc, vì callback có thể xảy ra ngay trong cùng chuỗi lệnh.

## 4. Pause: dừng Timeline hay dừng cả thế giới?

`director.Pause()` nhằm **tạm dừng Timeline**. `Time.timeScale = 0` nhằm **làm đứng nhiều hệ thống theo thời gian game**. Chúng không phải cùng một thao tác.

| Tình huống | Cách xử lý nên cân nhắc |
| --- | --- |
| Pause riêng cutscene nhưng UI vẫn nhận input | Gọi `director.Pause()`; nút Resume gọi `director.Resume()`. |
| Pause gameplay bằng `timeScale = 0`, muốn Timeline **cũng dừng** | Dùng nguồn thời gian `GameTime` và quản lý rõ trạng thái hoặc pause director chủ động. |
| Pause gameplay nhưng muốn cutscene/UI **tiếp tục** | Chọn `UnscaledGameTime` cho director phù hợp, và bảo đảm các hệ liên quan cũng hoạt động khi pause. |
| Đồng bộ chặt với audio | Cân nhắc `DSPClock` và kiểm tra hành vi khi seek/pause, latency và thiết bị đích. |
| Tự điều khiển khung hình để preview/scrub | `Manual` hoặc đặt `time` rồi `Evaluate()` theo cơ chế kiểm soát riêng. |

**Ví dụ cấu hình:**

```csharp
using UnityEngine.Playables;

// Trong MonoBehaviour đã có biến PlayableDirector director:
director.timeUpdateMode = DirectorUpdateMode.UnscaledGameTime;
director.Pause();
// Khi người chơi yêu cầu tiếp tục:
director.Resume();
```

Nếu một Pause Menu dùng animation UI theo `Time.unscaledDeltaTime` nhưng Timeline chạy theo GameTime, menu vẫn chuyển động còn cutscene dừng. Điều đó có thể đúng ý định. Ngược lại, khi một cinematic được đặt UnscaledGameTime, **`Time.timeScale = 0` không bảo đảm nó dừng**; phải quy định explicit Pause.

Khi cutscene kết thúc, **đừng đặt `Time.timeScale = 1` một cách mù quáng**: hệ thống slow motion hoặc menu khác có thể là chủ sở hữu của timeScale. Nếu coordinator đã tự thay timeScale, cần lưu/chuyển trả quyền sở hữu theo hợp đồng, hoặc tốt hơn là để một `PauseService` quản lý.

## 5. Seek/tua: đổi thời gian không có nghĩa phát lại lịch sử

Khi làm thanh tua, ta thường ánh xạ giá trị 0–1 sang thời gian trên director:

```csharp
double duration = director.duration;
float normalized = 0.4f; // Ví dụ tua đến 40%.

if (!double.IsNaN(duration) &&
    !double.IsInfinity(duration) &&
    duration > 0d)
{
    director.time = duration * Mathf.Clamp01(normalized);
    director.Evaluate();
}
```

Đoạn này đặt trong `MonoBehaviour` đã có `using UnityEngine;` và `using UnityEngine.Playables;`. Nếu director đang phát, playback có thể tiếp tục từ thời điểm được tua. Nếu đã Pause, `Evaluate()` giúp hiển thị pose phù hợp với thời điểm mới mà không phải Resume toàn bộ Timeline.

**Nhưng seek có những giới hạn:**

- **Signal/Marker:** các Signal và `SignalReceiver` có chính sách đánh giá, *Retroactive* hoặc *Emit Once*. Khi tua qua một mốc, không được giả định mọi Signal trong đoạn bị bỏ qua sẽ được phát đúng một lần.
- **Animation:** pose được đánh giá theo thời gian mới, nhưng một số đối tượng do code khác điều khiển hoặc cache runtime có thể không thể khôi phục chỉ bằng đổi thời gian director.
- **Audio:** tua đi/tua lại có thể không phát âm thanh giống như đã chạy liên tục; cần chính sách quản lý AudioSource, Timeline Audio Track hoặc đồng bộ DSP phù hợp.
- **Particle/Control Track:** những hệ có tích lũy trạng thái, pooling hoặc hành vi ngoài graph có thể không hỗ trợ tua tùy ý theo cách bạn mong đợi.
- **Gameplay:** đã nhận thưởng, tạo object, gửi network request hoặc lưu savegame là **tác dụng phụ**; tua lùi thời gian hình ảnh không tự hoàn tác các hành động đó.

Trong trò chơi, nên phân biệt **seek để xem lại/preview** với **skip để hoàn thành đoạn phim**. Nếu slider được kéo tới 100%, hãy xác định rõ đó là **hoàn thành cutscene** hay chỉ là **xem pose cuối**. Mẫu code ở mục 7 chọn **100% = Skip**, nhằm tránh trạng thái gameplay nhập nhằng.

Nếu Timeline đang `Loop` hoặc có duration vô hạn, thanh tua tuyến tính 0–1 không có nghĩa tổng quát. Cần giới hạn **một đoạn thời gian cụ thể** hoặc cấm seek cho loại playable đó.

## 6. Thiết kế trạng thái để tránh sự kiện lặp

Một cutscene có thể có ba lớp trạng thái riêng:

1. **Playback:** đang chạy, đang pause, đã stop; do `PlayableDirector` cung cấp.
2. **Session:** có cutscene đang được điều phối hay không; hệ thống này sở hữu Skip/Cancel.
3. **Narrative/gameplay:** kết quả đã được commit chưa, ví dụ cửa đã mở hoặc nhiệm vụ hoàn thành.

Đừng dùng duy nhất `director.state == PlayState.Paused` làm chỉ dấu “đã xong” — một director chưa chạy, đang pause hoặc đã stop có thể cùng không ở trạng thái Playing nhưng **ý nghĩa nghiệp vụ khác nhau**.

Thành phần đề xuất:

| Thành phần | Trách nhiệm |
| --- | --- |
| `PlayableDirector` | Đánh giá Timeline và điều khiển playback. |
| `CutsceneFlow` | Nhận Begin/Skip/Pause/Seek/Cancel và xác định lý do kết thúc. |
| `InputReader` | Bật/tắt quyền điều khiển nhân vật khi cutscene hoạt động. |
| `CameraRig` hoặc Cinemachine | Chọn góc nhìn gameplay/cinematic theo chính sách camera. |
| `StoryState` / `QuestService` | Lưu kết quả có thẩm quyền, ví dụ cờ đã mở cửa. |

Phần code mẫu sử dụng một **cánh cửa khóa trong scene** để minh họa kết quả; trong sản phẩm thật, cờ mở khóa nên được lưu ở `StoryState`/savegame thay vì chỉ dựa vào `GameObject.activeSelf`.

## 7. Ví dụ hoàn chỉnh: điều phối skip, pause, tua và kết thúc

Tạo file **`CutsceneFlow.cs`** và gắn cùng GameObject có `PlayableDirector`. Đặt GameObject này là **root còn active trong suốt cutscene**; không đặt nó dưới camera rig sẽ bị tắt.

```csharp
using System;
using UnityEngine;
using UnityEngine.Playables;

[RequireComponent(typeof(PlayableDirector))]
public sealed class CutsceneFlow : MonoBehaviour
{
    public enum ExitReason
    {
        Completed,
        Skipped,
        Cancelled
    }

    [Header("References")]
    [SerializeField] private Behaviour playerInputReader;
    [SerializeField] private GameObject gameplayCameraRig;
    [SerializeField] private GameObject cinematicCameraRig;
    [SerializeField] private GameObject skipPrompt;
    [SerializeField] private GameObject lockedGate;

    private PlayableDirector director;
    private bool active;
    private bool paused;

    public bool IsActive => active;
    public event Action<ExitReason> Exited;

    private void Awake()
    {
        director = GetComponent<PlayableDirector>();
        director.playOnAwake = false;

        // Cutscene có điểm cuối, không loop.
        director.extrapolationMode = DirectorWrapMode.None;

        if (cinematicCameraRig != null)
            cinematicCameraRig.SetActive(false);

        if (skipPrompt != null)
            skipPrompt.SetActive(false);
    }

    private void OnEnable()
    {
        director.stopped += HandleDirectorStopped;
    }

    private void OnDisable()
    {
        director.stopped -= HandleDirectorStopped;

        // Tránh giữ camera/input ở chế độ cinematic khi bị tắt.
        if (active)
            Finish(ExitReason.Cancelled);
    }

    public void Begin()
    {
        if (active)
            return;

        if (director.playableAsset == null)
        {
            Debug.LogError(
                "[CUTSCENE_ASSET_MISSING] Chưa gán Timeline asset.",
                this);
            return;
        }

        active = true;
        paused = false;

        if (playerInputReader != null)
            playerInputReader.enabled = false;

        if (gameplayCameraRig != null)
            gameplayCameraRig.SetActive(false);

        if (cinematicCameraRig != null)
            cinematicCameraRig.SetActive(true);

        if (skipPrompt != null)
            skipPrompt.SetActive(true);

        director.time = 0d;
        director.Evaluate();
        director.Play();
    }

    public void TogglePause()
    {
        if (!active)
            return;

        if (paused)
        {
            director.Resume();
            paused = false;
        }
        else
        {
            director.Pause();
            paused = true;
        }
    }

    // Có thể nối vào UI Slider có giá trị từ 0 đến 1.
    public void SeekNormalized(float normalized)
    {
        if (!active)
            return;

        double duration = director.duration;
        if (double.IsNaN(duration) ||
            double.IsInfinity(duration) ||
            duration <= 0d)
        {
            Debug.LogWarning(
                "[CUTSCENE_SEEK_UNAVAILABLE] Duration không hợp lệ.",
                this);
            return;
        }

        // Quy ước của ví dụ: tua tới 100% nghĩa là bỏ qua.
        if (normalized >= 1f)
        {
            Skip();
            return;
        }

        director.time = duration * Mathf.Clamp01(normalized);
        director.Evaluate();
    }

    public void Skip()
    {
        Finish(ExitReason.Skipped);
    }

    public void Cancel()
    {
        Finish(ExitReason.Cancelled);
    }

    private void HandleDirectorStopped(PlayableDirector source)
    {
        if (source != director || !active)
            return;

        // Hợp đồng: chỉ CutsceneFlow được phép gọi Stop.
        // Event này vì vậy ứng với kết thúc tự nhiên.
        Finish(ExitReason.Completed);
    }

    private void Finish(ExitReason reason)
    {
        if (!active)
            return;

        // Đánh dấu kết thúc TRƯỚC Stop: tránh callback lồng nhau
        // commit trạng thái và gửi Exited lần thứ hai.
        active = false;
        paused = false;
        director.Stop();

        // Dừng graph trước khi áp kết quả gameplay có thẩm quyền.
        // Cancelled không tự mở cánh cửa khóa.
        if (reason != ExitReason.Cancelled && lockedGate != null)
            lockedGate.SetActive(false);

        if (cinematicCameraRig != null)
            cinematicCameraRig.SetActive(false);

        if (gameplayCameraRig != null)
            gameplayCameraRig.SetActive(true);

        if (skipPrompt != null)
            skipPrompt.SetActive(false);

        if (playerInputReader != null)
            playerInputReader.enabled = true;

        Debug.Log("[CUTSCENE_EXIT] " + reason, this);
        Exited?.Invoke(reason);
    }
}
```

### Vì sao code chọn thứ tự này?

- `active = false` được đặt trước `director.Stop()`; nếu Stop gây callback `stopped`, lần gọi `Finish` lồng nhau sẽ lập tức bỏ qua.
- **Skip không tua qua mọi Signal**: nó gọi thẳng `Finish(Skipped)` để áp kết quả một lần. Kết quả gameplay nằm trong code, không phụ thuộc signal tại cuối clip.
- `Cancel` dọn camera/input/UI nhưng **không** mở `lockedGate`. Khi game chuyển scene hay hủy nhiệm vụ, điều này giúp phân biệt việc hủy với hoàn thành.
- `Stop()` được gọi trước khi áp trạng thái cuối. Nếu Timeline/graph khôi phục một số thuộc tính khi stop, code phía sau có quyền đặt lại kết quả gameplay quan trọng.
- `Exited` được phát một lần cho mỗi phiên; hệ quản lý nhiệm vụ hoặc màn hình UI có thể lắng nghe lý do kết thúc thay vì tự theo dõi `director.state`.

**Giới hạn có chủ đích:** ví dụ giả định `CutsceneFlow` **là nơi duy nhất gọi `Stop()`**. Nếu code khác trực tiếp dừng director, `stopped` không tự chỉ ra lý do, và callback có thể bị phân loại nhầm là `Completed`. Trong dự án thật, hãy bảo vệ quyền sở hữu playback, hoặc đưa toàn bộ yêu cầu dừng qua một API với lý do rõ ràng.

Ví dụ cũng giả định **camera rigs, skip prompt, locked gate không bị cùng Timeline điều khiển Activation Track theo cách xung đột**. Nếu Timeline đang bật/tắt chính các object này, phải tổ chức binding và thứ tự khôi phục rõ ràng. Nếu game đã có hệ CameraManager, InputService, QuestService hoặc PauseService, hãy gọi qua các hệ đó thay vì trực tiếp `SetActive`/`enabled` từ nhiều nơi.

### Kết thúc không đồng nghĩa nhân vật đã ở đúng vị trí

Trong đoạn phim có nhân vật đi qua cánh cửa, việc skip có thể bỏ qua cả quãng đường di chuyển. Nếu gameplay sau cutscene yêu cầu nhân vật **đứng ở điểm ra cửa**, đường commit cần cập nhật **vị trí hợp lệ** (ví dụ từ một `ExitAnchor` đã thiết kế), không chỉ mở khóa cửa.

- Với `CharacterController`, cân nhắc tắt controller tạm thời khi teleport và bật lại sau khi xác minh vị trí mới không xuyên collider.
- Với `Rigidbody`, dùng cơ chế di chuyển/teleport phù hợp body type, đồng bộ velocity/physics state khi cần.
- Nếu cảnh cần giữ pose animation cuối, dùng một **trạng thái gameplay bền vững** hoặc animation state riêng sau khi Stop; không dựa vào frame cuối của Timeline còn tồn tại mãi.

Những hậu điều kiện này thuộc **thiết kế cụ thể của cutscene**, nên ví dụ chung chỉ minh họa bằng `lockedGate` để tránh tạo một thuật toán teleport dùng sai cho mọi motor.

## 8. Cấu hình scene và UI để thử

Tạo scene `CutsceneLab` với cấu trúc:

```text
CutsceneLab
├── CutsceneRoot
│   ├── PlayableDirector
│   └── CutsceneFlow
├── GameplayCameraRig
│   └── Camera
├── CinematicCameraRig
│   └── Camera
├── Player
│   ├── PlayerInputReader (hoặc MonoBehaviour nhận input)
│   └── CharacterMotor
├── LockedGate
└── Canvas
    └── SkipPrompt
        ├── Button Skip
        ├── Button Pause/Resume
        └── Slider Seek (0..1)
```

**Các bước cấu hình:**

1. Tạo một **Timeline asset** dài khoảng 6–8 giây với Animation Track và một track camera/cảnh quay đơn giản. Gán asset cho `PlayableDirector` trong `CutsceneRoot`; gán các track bindings đến những đối tượng có thật.
2. Đặt `CutsceneRoot` luôn active. Tắt **Play On Awake** trên PlayableDirector hoặc để script kiểm soát trong `Awake`; chọn **Wrap Mode = None**. Nếu muốn thử `Time.timeScale = 0` mà Timeline vẫn chạy, chọn **Unscaled Game Time** một cách có chủ đích.
3. Gắn `CutsceneFlow`, kéo đúng input reader, hai camera rig, `SkipPrompt` và `LockedGate`. Chọn một GameObject chứa **component nhận input** làm field `playerInputReader`, không chọn `CharacterController` nếu tắt nó khiến nhân vật mất cơ chế grounding cần thiết.
4. Trong Button **Skip**, thêm sự kiện `OnClick` gọi `CutsceneFlow.Skip()`. Nút Pause/Resume gọi `TogglePause()`; Slider có khoảng 0..1 gọi `SeekNormalized(float)` khi có tương tác.
5. Để bắt đầu, có thể thêm một nút riêng gọi `Begin()`. Nút Begin phải nằm ngoài `SkipPrompt` hoặc trong UI không bị ẩn trước khi chạy.
6. Nếu cần lập tức thử kết thúc tự nhiên, không bấm Skip; chờ director phát đến cuối. Xác minh cửa bị tắt, camera gameplay hoạt động và input reader được bật lại.

**Chú ý camera:** nếu cả hai rig có `AudioListener`, phải bảo đảm chỉ **một listener** hoạt động tại một thời điểm, trừ khi dự án có mô hình audio đặc biệt. Với **Cinemachine**, thường có một Camera chính với CinemachineBrain và các virtual cameras; việc chuyển góc nhìn nên thực hiện bằng Cinemachine Track/priority hoặc camera service thay vì bật/tắt Camera GameObject một cách tùy tiện.

Không để Track của Timeline tiếp tục ghi lên `LockedGate` sau khi đã commit bằng code. Một giải pháp là chỉ cho Track hoạt hình/hiệu ứng thể hiện “cửa mở”, còn `StoryState` là nơi xác định cửa có bị khóa hay không khi scene được dựng.

## 9. Signal, Marker và các side effect cần được quản lý

Timeline có thể dùng **Signal Emitter** và **Signal Receiver** để gọi phương thức tại mốc thời gian. Đây là cách hữu ích để phát hiệu ứng, chỉnh ánh sáng hoặc thông báo camera. Nhưng cần tách:

| Tác vụ | Có thể đặt Signal trong Timeline? | Nơi bảo đảm kết quả cuối |
| --- | --- | --- |
| Phát tiếng động cánh cửa | Có, khi đi qua mốc lúc playback bình thường. | AudioService xử lý tránh phát chồng nếu seek/replay. |
| Bật hiệu ứng bụi | Có, với chính sách tạo/dọn phù hợp. | Effect controller kiểm soát đối tượng sinh ra. |
| Chuyển biểu cảm nhân vật | Có, nếu animation/Animator là nguồn hiển thị. | Animation state hoặc motor khôi phục phù hợp sau đoạn phim. |
| Mở cửa cho gameplay | Có thể dùng để xem trước trong cinematic. | **StoryState/Finish** phải commit cả khi Skip. |
| Ghi phần thưởng hoặc save | Không nên dựa duy nhất vào Signal. | Một API nghiệp vụ có kiểm tra đã thực hiện để tránh trùng. |
| Tải scene tiếp theo | Không nên gọi vô điều kiện mỗi khi Signal được Evaluate. | Scene coordinator quyết định đúng một lần sau khi kết thúc. |

**Tua lùi rồi tua tiến** có thể làm người chơi thấy lại cùng hình ảnh, nhưng không có nghĩa một sự kiện nhận thưởng cũng được chạy lại. Đối với side effect **không thể hoàn tác** (ghi file, gửi mạng, mở khóa nhiệm vụ), dùng idempotent state và commit ngoài hệ thống preview.

Nếu thiết kế cho phép xem lại cinematic sau khi nhiệm vụ đã hoàn thành, hãy tách **chế độ xem lại** (*replay*) khỏi **chế độ nhiệm vụ**: replay có thể phát hình ảnh/âm thanh mà **không** cấp thưởng hoặc cập nhật tiến trình thêm lần nữa.

## 10. Tua khi đang Pause và các nguồn thời gian khác nhau

Trong một UI có Slider Seek, cần xác định:

1. **Tua khi đang Playing:** `director.time` thay đổi rồi `Evaluate()`, sau đó Timeline tiếp tục từ vị trí mới; kết quả side effect không mặc định liên tục.
2. **Tua khi đang Paused:** `Evaluate()` hiển thị tư thế tại mốc thời gian mới; `Resume()` mới cho director tiếp tục.
3. **Tua tới 100%:** mẫu `CutsceneFlow` coi đó là Skip và đi qua đường commit chung, **không** trông chờ đã phát tất cả Signal.
4. **Tua tới 0%:** quay về đầu Timeline về mặt pose; không có nghĩa khôi phục gameplay state đã ghi ra ngoài graph.

Nếu một cutscene đồng bộ với âm thanh quan trọng (hội thoại/lip-sync), cần thử hành vi seek và thời gian cập nhật ở build đích. `UnscaledGameTime` cho phép phát khi `timeScale = 0` nhưng không bảo đảm audio decoder, playback device và các component phụ thuộc thời gian khác sẽ đồng bộ tuyệt đối sau khi tua.

**Không cần làm tua tùy ý cho mọi cutscene.** Nếu các hiệu ứng phức tạp không hỗ trợ replay/rewind, thiết kế giao diện chỉ có Pause/Resume/Skip thường an toàn và dễ kiểm thử hơn.

## 11. Scene unload, disable và khôi phục trạng thái

Một cutscene có thể bị ngắt do:

- Người chơi chọn rời về menu.
- Scene hiện tại bị unload trước khi Director kết thúc.
- GameObject chứa coordinator hoặc Director bị disable/destroy.
- Một nhiệm vụ bị hủy khi cutscene đang phát.
- Ứng dụng được chuyển xuống nền, mất focus hoặc người chơi mở Pause Menu toàn cục.

Trong ví dụ, `OnDisable` của `CutsceneFlow` dừng phiên còn active bằng `Cancelled` để **không ghi nhận completed**. Việc khôi phục camera và input phải tránh gọi vào đối tượng đã hủy (kiểm tra `null` của Unity object).

Với hệ production, nên quyết định thêm:

- **Ai sở hữu trạng thái Pause?** Director, gameplay hay một PauseService? Khi cancel, không tự ý resume cả game nếu người chơi vẫn đang mở menu Pause.
- **Camera nào đang được chọn trước cinematic?** Nếu có nhiều camera gameplay, lưu/khôi phục camera hoặc camera service thực sự, không mặc định chỉ có một rig.
- **Input map nào bị khóa?** Đôi khi cần tắt Gameplay map nhưng vẫn cho phép UI Skip/Pause. Đừng disable cả hệ input nếu điều đó khiến người chơi không thể skip.
- **Nhân vật được đặt ở đâu?** Sau skip, cần một anchor cuối và motor/physics ownership rõ ràng; không để nhân vật ở vị trí dở dang trong cinematic.
- **Có thể mở scene mới nhiều lần không?** Event end có thể được gọi qua nhiều đường; điều phối scene transition phải kiểm tra trạng thái đã yêu cầu.

Một thiết kế vững chắc sử dụng **token/handle của phiên cutscene** hoặc ID phiên nếu cùng một coordinator có thể phát nhiều clip liên tiếp. Khi một callback cũ đến muộn, nó phải bị bỏ qua nếu không còn thuộc phiên hiện tại. Bài mẫu có **một cutscene active tại một thời điểm**, nên cờ `active` là đủ để giải thích nguyên tắc.

## 12. Bài thực hành đối chứng

**Tình huống:** nhân vật bước vào phòng khóa. Timeline dài 8 giây: camera theo cần gạt, nhân vật kéo cần ở giây 3, cửa mở trong hình ảnh ở giây 6. Sau đoạn phim, cửa phải mở được cho gameplay và camera/input trở lại bình thường.

**Dữ kiện cấu hình:** `CutsceneRoot` có một `PlayableDirector`, `CutsceneFlow`, `LockedGate` ban đầu active; có hai camera rig và một nút Skip. Đặt Wrap Mode **None** và bảo đảm hai camera không hoạt động chồng ngoài ý định.

Thực hiện các ca độc lập (reset scene về trạng thái ban đầu trước mỗi ca):

| Ca | Thao tác | Kết quả cần quan sát |
| --- | --- | --- |
| A | Bắt đầu, để Timeline phát hết | `Completed` một lần; cửa mở; input và camera gameplay trở lại. |
| B | Skip ở giây 1 | `Skipped` một lần; cửa **vẫn mở**, dù chưa đến mốc Signal. |
| C | Pause ở giây 2, đợi thêm 3 giây thực | Timeline không tiến; sau Resume mới tiếp tục. |
| D | Seek từ 20% tới 70%, rồi tiếp tục | Pose chuyển mốc; không tự nhận lại phần thưởng nhiều lần. |
| E | Kéo Slider đến 100% | Theo chính sách ví dụ, xử lý như Skip và commit kết quả một lần. |
| F | Cancel khi đang phát | Trả input/camera/UI; cửa **không** tự được mở do cutscene. |
| G | Skip hai lần liên tiếp hoặc Stop callback trùng | Không có hai lần `Exited`, không mở khóa/đổi scene hai lần. |
| H | Đang phát thì disable CutsceneRoot | Cleanup đi theo Cancel; không giữ cinematic UI đang bật. |

### Các bước triển khai

1. Tạo và binding Timeline, cameras và Player trong scene như mục 8.
2. Lập một bảng ghi **thời điểm thao tác**, **lý do Exited**, **trạng thái cửa**, **trạng thái input**, **camera active**.
3. Chạy ca A trước để xác nhận event `stopped` và đường Completed khi director tự hoàn tất.
4. Chạy ca B/E, bảo đảm cửa mở qua đường Skip **mà không phải nhờ Signal cuối Timeline**.
5. Chạy ca C ở cả `GameTime` và `UnscaledGameTime` khi `Time.timeScale = 0`, ghi sự khác nhau. Sau thử nghiệm, trả timeScale về giá trị do hệ thống Pause sở hữu, tránh ảnh hưởng scene khác.
6. Chạy ca D và quan sát Audio/Signal/particle nếu có; đánh dấu trường hợp nội dung không hỗ trợ seek toàn phần thay vì cố định nghĩa “đã phát mọi sự kiện”.
7. Chạy ca F/H và xác nhận không có trạng thái gameplay hoàn thành sai. Nếu có một đối tượng bị destroy trước cleanup, kiểm tra đường xử lý `null`.

**Tiêu chí đạt:** completed và skipped tạo **cùng hậu điều kiện nhiệm vụ**, cancelled không tự commit, các đường kết thúc đều dọn input/camera/UI, không có event trùng và thao tác tua không khiến gameplay thay đổi ngoài hợp đồng.

## 13. Sai lầm thường gặp và cách sửa

| Triệu chứng | Nguyên nhân điển hình | Hướng xử lý |
| --- | --- | --- |
| Skip khiến cửa vẫn khóa | Chỉ mở cửa bằng Signal tại giây cuối. | Commit kết quả bằng `Finish(Skipped)` có thẩm quyền. |
| Pause Menu mở nhưng Timeline vẫn chạy | Director dùng `UnscaledGameTime` hoặc chưa được pause. | Định nghĩa chính sách Pause chung, gọi `Pause()` rõ ràng. |
| Stop xong input không hoạt động | Không có đường cleanup chung hoặc disable sai component. | Trả input map/controller theo state đã lưu. |
| Camera không quay về nhân vật | Timeline/Activation Track và camera service cùng điều khiển camera. | Chỉ định một nơi quản lý chuyển camera và post-state. |
| Bấm Skip hai lần cấp phần thưởng hai lần | Không có guard, callback `stopped` bị xử lý thêm. | Đánh dấu phiên không active trước Stop, commit idempotent. |
| Tua lùi rồi tua tiến phát hiệu ứng hoặc event không nhất quán | Marker/Signal hoặc đối tượng có side effect không hỗ trợ rewind. | Phân tách playback thuần với kết quả gameplay; giới hạn seek nếu cần. |
| Timeline không bao giờ kết thúc | Director Loop hoặc playable vô hạn. | Quy định điểm kết thúc và chính sách skip/stop rõ ràng. |
| Nhân vật đứng sai vị trí sau skip | Clip chuyển vị trí nhưng không có exit anchor/final-state logic. | Commit vị trí cuối qua motor/controller thích hợp. |
| Xem lại cutscene cộng thêm thưởng | Replay vẫn gọi commit như lần đầu. | Lưu cờ đã hoàn thành và phân biệt replay. |
| Tua đến cuối nhưng pose bị reset khi Stop | Dựa vào graph để giữ gameplay state sau khi đã dừng. | Áp hậu điều kiện **sau Stop**, hoặc dùng animation state riêng. |

## 14. Tự kiểm tra

Hãy trả lời trước khi xem đáp án:

1. `PlayableDirector.Pause()` và `Time.timeScale = 0` giống và khác nhau thế nào?
2. Vì sao gọi `director.time = director.duration` rồi `Evaluate()` không thể thay thế hoàn toàn cho đường `Finish(Skipped)`?
3. Hai lý do **Completed** và **Skipped** nên khác nhau ở phần trình diễn, nhưng phải giống nhau ở điều gì trong ví dụ mở cửa?
4. `PlayableDirector.stopped` có tự phân biệt Stop do code gọi với hết Timeline tự nhiên không?
5. Vì sao cần đặt `active = false` **trước** `director.Stop()` trong đường kết thúc?
6. Đối với Timeline có `DirectorWrapMode.Loop`, có thể mặc định event kết thúc tự nhiên sau một vòng không?
7. Nếu tua ngược lại qua Signal cấp thưởng, có nên cấp thưởng lần nữa không?
8. Tại sao phải khôi phục camera, input và vị trí nhân vật theo hợp đồng sau một cutscene?

**Gợi ý đối chiếu:**

1. `Pause()` dừng playback của director; `timeScale` tác động nhiều hệ thống theo thời gian game nhưng có thể không dừng Timeline dùng thời gian unscaled.
2. `Evaluate()` đánh giá playable tại mốc thời gian mới, **không bảo đảm** đã phát mọi Signal hoặc ghi đầy đủ các kết quả gameplay.
3. **Cửa phải được mở**, trạng thái nhiệm vụ đúng, input và camera gameplay được trả lại.
4. **Không.** Cần một coordinator sở hữu mọi lệnh dừng và gắn nhãn lý do.
5. Để callback `stopped` phát sinh từ Stop không gọi lại đường commit và event hai lần.
6. **Không.** Loop cần điểm kết thúc/chính sách dừng do game quy định.
7. **Không**, trừ khi game thật sự thiết kế một giao dịch có thể lặp; thưởng và save cần idempotent.
8. Vì playback chỉ trình diễn hình ảnh; gameplay phải bắt đầu từ một **trạng thái cuối hợp lệ và có thể tiếp tục điều khiển**.

**Nguyên tắc cốt lõi:** Timeline là nơi diễn ra **trình diễn theo thời gian**; hệ thống trò chơi mới là nơi quyết định **kết quả**. Hãy dùng một coordinator cho Play/Pause/Seek/Skip/Cancel, đưa Completed và Skipped qua đường commit chung, dọn trạng thái ở mọi nhánh kết thúc, và kiểm thử các đường này ngay trên scene/prefab thật trước khi phát hành Player.
