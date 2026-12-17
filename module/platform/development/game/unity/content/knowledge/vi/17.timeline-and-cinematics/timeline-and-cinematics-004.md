# Thiết kế tín hiệu và điểm nối giữa cutscene với gameplay trong Unity

Một cutscene không chỉ phát animation và đổi góc camera. Nó còn cần **bàn giao quyền điều khiển**: tạm khóa input khi nhân vật bước vào đoạn phim, mở cánh cửa tại thời điểm phù hợp, cập nhật nhiệm vụ và trả camera/HUD về gameplay sau khi kết thúc. Nếu người chơi **bỏ qua cutscene**, những thay đổi quan trọng vẫn phải xảy ra; nếu Timeline phát lại một tín hiệu, phần thưởng hoặc nhiệm vụ không được cộng hai lần.

Trong chương **Timeline và điện ảnh** thuộc module **GAME_UNITY**, bài này tập trung vào hai lớp trách nhiệm: **Timeline điều phối thời điểm phát hiệu ứng/tín hiệu**, còn **hệ gameplay sở hữu trạng thái luật chơi và thực hiện chuyển giao an toàn**. Ví dụ kết hợp Scene, GameObject, prefab, C# và `MonoBehaviour`, camera, animation, âm thanh, input và kiểm thử trên thiết bị đích. Ta sẽ xây một cutscene ngắn: nhân vật gặp một cánh cửa, cửa mở theo tín hiệu, rồi người chơi lấy lại quyền điều khiển.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt `TimelineAsset`, `PlayableDirector`, **Signal Emitter**, **Signal Asset**, **Signal Receiver** và phản ứng `UnityEvent`.
2. Bố trí tín hiệu tại mốc nội dung, không dùng Signal làm kho lưu trạng thái gameplay.
3. Thiết kế **điểm nối vào cutscene** và **điểm trả quyền về gameplay**, với quyền sở hữu input, camera, UI và nhiệm vụ rõ ràng.
4. Xử lý kết thúc tự nhiên, nút **Skip**, lệnh `Stop()` từ hệ khác và trường hợp tín hiệu phát trùng.
5. Thiết lập Scene và binding đúng khi dùng lại cùng một Timeline Asset với prefab hoặc Scene khác.
6. Viết mã C# đảm bảo bước hoàn tất **chỉ thực thi một lần** và kiểm thử nhánh bỏ qua đoạn phim.

## 2. Những đối tượng tham gia hệ thống

| Thành phần | Vai trò | Nơi cấu hình |
| --- | --- | --- |
| `TimelineAsset` | Tài sản mô tả các track, clip, marker và thời gian của sequence. | Project; được nhiều Scene sử dụng lại nếu phù hợp. |
| `PlayableDirector` | Component điều khiển play, pause, stop, time và **binding output** của Timeline vào object đang chạy. | Một GameObject trong Scene hoặc prefab. |
| **Signal Asset** | Định danh loại tín hiệu có thể dùng lại; không chứa tình trạng nhiệm vụ. | Asset trong Project. |
| **Signal Emitter** | Marker phát Signal Asset khi Timeline đi qua một mốc thời gian phù hợp. | Trên Signal Track/marker của Timeline. |
| **Signal Receiver** | Component nhận các tín hiệu đã khai báo và gọi phản ứng tương ứng. | GameObject được binding từ track. |
| **UnityEvent Reaction** | Gọi phương thức public trên component gameplay khi nhận tín hiệu. | Inspector của Signal Receiver. |
| **Cutscene coordinator** | Giữ trạng thái cutscene, khóa/mở gameplay và xử lý skip/finish. | Script runtime của Scene. |

Luồng đề xuất:

~~~text
Player interact / Quest request
           |
           v
CutsceneCoordinator.Begin()
   |- lưu trạng thái input/UI hiện tại
   |- tạm khóa quyền điều khiển
   '- PlayableDirector.Play()
                 |
                 v
TimelineAsset: Animation / Camera / Audio / Signal Track
                 |
        SignalEmitter (SignalAsset)
                 |
                 v
        SignalReceiver (UnityEvent)
                 |
                 v
    Coordinator.OnSignal...()
         |- hiệu ứng tạm thời, hoặc
         '- gọi API gameplay idempotent
                 |
                 v
Director stopped / tín hiệu kết thúc / Skip
                 |
                 v
    Coordinator.Finish() đúng một lần
   |- bảo đảm trạng thái quan trọng đã áp dụng
   |- phục hồi input/UI; bàn giao camera
   '- thông báo hệ nhiệm vụ/gameplay
~~~

**Tư duy cốt lõi:** Signal nói **“đã tới khoảnh khắc X”**, không nên là nơi duy nhất quyết định **“nhiệm vụ đã hoàn thành hay chưa”**. Trạng thái bền vững thuộc về gameplay/save data; Timeline chỉ kích hoạt hành động tại thời điểm phù hợp.

## 3. Thiết kế hai chiều bàn giao: vào và ra

Một thiết kế cutscene tốt cần hợp đồng ở cả hai đầu.

### Khi bắt đầu

1. Xác nhận có được chạy sequence hay không: chưa chạy, nhân vật ở đúng Scene, điều kiện nhiệm vụ hợp lệ.
2. Ghi lại trạng thái cần khôi phục, ví dụ script đọc input đang bật hay tắt, HUD có đang hiển thị không.
3. Tạm khóa **hành vi gameplay có thể tranh chấp** với Timeline: di chuyển nhân vật, tự điều khiển camera, tương tác/đánh nhau nếu thiết kế yêu cầu.
4. Chọn cách điều phối camera/animation/âm thanh để không có **hai hệ cùng ghi một Transform**.
5. `PlayableDirector.Play()` chỉ bắt đầu sau khi đã thiết lập quyền sở hữu và binding.

### Khi kết thúc

1. Đảm bảo các **hậu điều kiện bắt buộc** đã được áp dụng, kể cả khi bỏ qua đoạn phim: cửa mở, cờ nhiệm vụ được đặt, các vật cản không còn chặn người chơi.
2. Trả quyền camera cho gameplay và khôi phục input/UI theo chính sách.
3. Dọn dấu vết tạm: HUD cutscene, lời thoại, trạng thái khóa input, đối tượng chỉ phục vụ đoạn phim.
4. Không chạy lại bước hoàn tất khi vừa nhận signal lại vừa nhận callback `PlayableDirector.stopped`.

| Tình huống | Hợp đồng kết thúc |
| --- | --- |
| Timeline phát hết | Kết thúc một lần, áp dụng hậu điều kiện, trả gameplay. |
| Người chơi nhấn Skip ở giữa | Bỏ qua hiệu ứng còn lại nhưng vẫn áp dụng hậu điều kiện gameplay. |
| Một Signal cuối yêu cầu handoff | Thực hiện dừng/hoàn tất qua coordinator; không trực tiếp mở nhiều hệ từ các receiver khác nhau. |
| Director bị `Stop()` từ nơi khác | Callback `stopped` là đường dự phòng để dọn và trả quyền. |
| Tạm dừng bằng `Pause()` | **Không** coi đây là hoàn tất; giữ trạng thái cutscene cho đến khi resume/stop. |

Trong bài, chính sách là **cutscene có thể bỏ qua nhưng tiến trình vẫn được cam kết**. Nếu sản phẩm có hành động **Abort** thật sự (hủy hội thoại, bỏ giao dịch, thoát combat), phải tách nhánh rollback/abort khỏi Skip; không áp dụng bừa quy tắc “dừng là hoàn thành” cho mọi trường hợp.

## 4. Lắp đặt Timeline và Signal trong Editor

### 4.1. Chuẩn bị

1. Bảo đảm dự án có hệ **Timeline** phù hợp với phiên bản Unity qua Package Manager nếu cần; mở **Window > Sequencing > Timeline** (tên/vị trí menu có thể khác theo phiên bản).
2. Trong Scene, tạo GameObject `DoorCinematicRoot`, thêm `PlayableDirector`.
3. Tạo Timeline Asset `TL_DoorOpening`, gán vào trường **Playable Asset** của `PlayableDirector`.
4. Chuẩn bị Camera/Animator/AudioSource và các track cần thiết: chẳng hạn Animation Track cho nhân vật, một track điều phối camera (hoặc Cinemachine Track khi có package tương ứng), Audio Track cho tiếng cửa.
5. Tạo Signal Track có marker và đặt tên ý nghĩa. Tạo hai Signal Asset `SIG_DoorOpened` và `SIG_HandoffRequested`.

Các mốc minh họa cho cutscene dài khoảng **5 giây**:

| Mốc Timeline | Nội dung | Hành vi |
| ---: | --- | --- |
| 0,0 s | Bắt đầu quay camera tới cửa | Coordinator đã khóa input và chuyển sang camera cutscene trước khi Play. |
| 1,0 s | Nhân vật nhìn lên cánh cửa | Animation/Cinemachine tự diễn ra theo track. |
| 2,5 s | Signal `SIG_DoorOpened` | Gameplay đánh dấu cửa mở; Animator có thể phát chuyển động. |
| 4,8 s | Signal `SIG_HandoffRequested` | Coordinator nhận **yêu cầu kết thúc**; không sửa graph ngay bên trong callback marker. |
| Khoảng 5,0 s | Kết thúc tự nhiên nếu signal cuối bị bỏ qua | `PlayableDirector.stopped` vẫn dọn và trả quyền. |

Các thời điểm chỉ là dữ liệu thực hành, không phải ràng buộc của Timeline. Điều quan trọng là **mốc gameplay phải khớp sự kiện hình ảnh**: nếu animation mở cửa kéo dài 1 giây, cần quyết định lúc nào người chơi có thể đi xuyên qua, không chỉ chọn marker tùy ý.

### 4.2. Signal Emitter → Signal Receiver

Quy trình cấu hình cơ bản trong Timeline:

1. Thêm **Signal Track** và tạo **Signal Emitter** tại mốc 2,5 s (qua thao tác thêm marker/signal của Timeline Editor).
2. Trong Inspector của emitter, gán **Signal Asset = `SIG_DoorOpened`**.
3. Thêm component **Signal Receiver** lên `DoorCinematicRoot` hoặc một GameObject chuyên nhận sự kiện.
4. Binding của Signal Track trên `PlayableDirector` tới GameObject mang Signal Receiver.
5. Trong Inspector của Signal Receiver, thêm reaction ứng với `SIG_DoorOpened` và trỏ UnityEvent tới phương thức public `CutsceneFlowCoordinator.OnSignalDoorOpened()`.
6. Lặp lại cho `SIG_HandoffRequested`, gọi `OnSignalHandoffRequested()`.
7. Vào Play Mode, phát Timeline, xác nhận đúng component nhận đúng một reaction ở thời điểm mong muốn.

**Signal Asset không phải Signal Receiver**: một asset có thể được nhiều emitter dùng, nhưng reaction cụ thể phụ thuộc receiver và binding trong Scene. Một signal được phát **không tự gọi phương thức** chỉ vì tên asset trùng tên phương thức.

### 4.3. Marker có thể bị phát lại hoặc không phát khi tua

Các cờ như **Retroactive** và **Emit Once** của Signal Emitter (tên/cách hiển thị phụ thuộc phiên bản package) ảnh hưởng thời điểm phát khi Timeline bắt đầu ở vị trí sau marker, lặp hoặc được đánh giá lại. Không nên xây luật “cho một vật phẩm đúng một lần” dựa **chỉ** vào cờ marker.

Các tình huống bắt buộc xét:

- Timeline được `Play` lại từ đầu hoặc chạy **Loop**.
- Người chơi bấm Skip và `Stop` trước khi tới marker.
- Code đổi `director.time` rồi `Evaluate()` hoặc công cụ Editor scrub/preview.
- Scene reload hoặc đối tượng receiver bị hủy/không có binding.

Vì vậy, **Signal cho hiệu ứng theo thời điểm; hệ gameplay đảm bảo trạng thái đúng và idempotent**. Những thao tác chỉ để trình chiếu như flash, camera shake, phụ đề ngắn có thể bỏ khi Skip; những thao tác bắt buộc như mở cửa phải được kiểm tra ở bước Finish.

## 5. Ví dụ hoàn chỉnh: cutscene mở cửa rồi trả điều khiển

Ví dụ gồm ba script riêng: `GateDoor` chịu trách nhiệm trạng thái cánh cửa, `CutsceneSession` đảm bảo vòng đời một lần, và `CutsceneFlowCoordinator` kết nối với `PlayableDirector` và SignalReceiver.

### 5.1. Hành động gameplay có thể gọi nhiều lần mà không nhân đôi

Tạo file **`GateDoor.cs`**:

~~~csharp
using UnityEngine;

public sealed class GateDoor : MonoBehaviour
{
    [SerializeField] private Animator doorAnimator;
    [SerializeField] private Collider blockingCollider;

    public bool IsOpen { get; private set; }

    public void EnsureOpened()
    {
        if (IsOpen)
        {
            return;
        }

        IsOpen = true;

        if (blockingCollider != null)
        {
            blockingCollider.enabled = false;
        }

        if (doorAnimator != null)
        {
            doorAnimator.SetBool("Opened", true);
        }
    }
}
~~~

Trong Animator Controller của cửa, tạo Bool parameter **`Opened`** và state/transition phù hợp. `EnsureOpened()` là một thao tác **idempotent**: gọi nhiều lần vẫn chỉ chuyển từ đóng sang mở một lần. Vô hiệu hóa Collider là chính sách đơn giản để người chơi đi qua; game phức tạp có thể chọn thời điểm tắt va chạm theo animation hoặc một hệ cửa riêng.

**Đừng coi `IsOpen` trên MonoBehaviour là save data.** Nếu trạng thái cửa cần tồn tại qua Scene reload, gameplay/quest/save service phải giữ ID cửa và trạng thái bền vững; khi Scene được tải, áp lại vào `GateDoor`. Ví dụ chỉ xử lý một phiên Scene.

### 5.2. State machine thuần C# ngăn hoàn tất hai lần

Tạo **`CutsceneSession.cs`**:

~~~csharp
public sealed class CutsceneSession
{
    private enum Phase { Idle, Playing, Finished }
    private Phase phase = Phase.Idle;

    public bool IsPlaying => phase == Phase.Playing;
    public bool IsFinished => phase == Phase.Finished;

    public bool TryBegin()
    {
        if (phase != Phase.Idle)
        {
            return false;
        }

        phase = Phase.Playing;
        return true;
    }

    public bool TryFinish()
    {
        if (phase != Phase.Playing)
        {
            return false;
        }

        phase = Phase.Finished;
        return true;
    }
}
~~~

Trong ví dụ này, sequence là **one-shot**: một khi đã hoàn tất, không thể gọi `TryBegin` lần nữa. Nếu game cần replay đoạn phim, tạo **session mới** và xác định lại việc khóa điều khiển/các signal; không âm thầm đặt lại trạng thái khi vẫn còn callback cũ.

### 5.3. Coordinator: điểm nối duy nhất giữa Timeline và gameplay

Tạo **`CutsceneFlowCoordinator.cs`** trên `DoorCinematicRoot`:

~~~csharp
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Playables;

[RequireComponent(typeof(PlayableDirector))]
public sealed class CutsceneFlowCoordinator : MonoBehaviour
{
    [SerializeField] private PlayableDirector director;
    [SerializeField] private GateDoor door;

    // Chỉ kéo các script điều khiển gameplay an toàn để tắt/bật.
    // Không kéo coordinator hoặc các thành phần Timeline vào mảng.
    [SerializeField] private MonoBehaviour[] gameplayInputScripts;
    [SerializeField] private GameObject gameplayHud;
    [SerializeField] private GameObject cutsceneHud;

    // Ví dụ: UI / gameplay camera rig tự nhận lại quyền điều khiển.
    [SerializeField] private UnityEvent onHandoffCompleted;

    private readonly CutsceneSession session = new CutsceneSession();
    private bool[] previousScriptStates;
    private bool previousGameplayHudState;
    private bool previousCutsceneHudState;
    private bool handoffRequested;

    private void Awake()
    {
        if (director == null)
        {
            director = GetComponent<PlayableDirector>();
        }
    }

    private void OnEnable()
    {
        if (director != null)
        {
            director.stopped += OnDirectorStopped;
        }
    }

    public void BeginCutscene()
    {
        if (director == null || !session.TryBegin())
        {
            return;
        }

        int count = gameplayInputScripts != null
            ? gameplayInputScripts.Length
            : 0;

        previousScriptStates = new bool[count];
        for (int i = 0; i < count; i++)
        {
            MonoBehaviour script = gameplayInputScripts[i];
            if (script == null || script == this)
            {
                continue;
            }

            previousScriptStates[i] = script.enabled;
            script.enabled = false;
        }

        previousGameplayHudState =
            gameplayHud != null && gameplayHud.activeSelf;
        previousCutsceneHudState =
            cutsceneHud != null && cutsceneHud.activeSelf;

        if (gameplayHud != null) gameplayHud.SetActive(false);
        if (cutsceneHud != null) cutsceneHud.SetActive(true);

        handoffRequested = false;
        director.Play();
    }

    // Reaction của Signal Asset SIG_DoorOpened.
    public void OnSignalDoorOpened()
    {
        if (session.IsPlaying)
        {
            door?.EnsureOpened();
        }
    }

    // Reaction của Signal Asset SIG_HandoffRequested.
    public void OnSignalHandoffRequested()
    {
        if (session.IsPlaying)
        {
            handoffRequested = true;
        }
    }

    private void Update()
    {
        if (!session.IsPlaying || !handoffRequested)
        {
            return;
        }

        handoffRequested = false;

        // Dừng sau vòng thông báo của Timeline, không thao tác
        // graph trực tiếp từ callback SignalReceiver.
        director.Stop();
        FinishCutscene();
    }

    // Gắn vào nút Skip hoặc lệnh gameplay.
    public void SkipCutscene()
    {
        if (!session.IsPlaying)
        {
            return;
        }

        director.Stop();
        FinishCutscene();
    }

    private void OnDirectorStopped(PlayableDirector stoppedDirector)
    {
        if (stoppedDirector == director)
        {
            FinishCutscene();
        }
    }

    private void FinishCutscene()
    {
        // Chỉ nhánh đầu tiên đi qua mới được thực thi hậu điều kiện.
        if (!session.TryFinish())
        {
            return;
        }

        // Dù đã Skip trước marker 2,5 s, cửa vẫn phải mở.
        door?.EnsureOpened();

        if (previousScriptStates != null)
        {
            for (int i = 0; i < previousScriptStates.Length; i++)
            {
                MonoBehaviour script = gameplayInputScripts[i];
                if (script != null && script != this)
                {
                    script.enabled = previousScriptStates[i];
                }
            }
        }

        if (gameplayHud != null)
        {
            gameplayHud.SetActive(previousGameplayHudState);
        }

        if (cutsceneHud != null)
        {
            cutsceneHud.SetActive(previousCutsceneHudState);
        }

        onHandoffCompleted?.Invoke();
    }

    private void OnDisable()
    {
        // Ví dụ chọn chính sách: bị tắt giữa chừng vẫn hoàn tất.
        if (session.IsPlaying)
        {
            if (director != null) director.Stop();
            FinishCutscene();
        }

        if (director != null)
        {
            director.stopped -= OnDirectorStopped;
        }
    }
}
~~~

**Điểm cần hiểu trong code:**

- `BeginCutscene()` là **cửa vào duy nhất**; nó lưu trạng thái script/HUD trước khi khóa. Không khôi phục cứng tất cả về `true` vì một số script hoặc UI có thể **đã tắt trước cutscene**.
- `OnSignalDoorOpened()` có thể bị gọi khi phát tín hiệu; `GateDoor.EnsureOpened()` bảo đảm không mở cửa hai lần.
- `OnSignalHandoffRequested()` chỉ đặt cờ, sau đó `Update()` gọi `Stop()`. Điều này tránh thay đổi graph ngay bên trong callback thông báo Timeline.
- `OnDirectorStopped` là đường dự phòng cho **kết thúc tự nhiên hoặc Stop từ nơi khác**. `SkipCutscene` cũng gọi `Stop()`; cả hai nhánh đều có thể dẫn tới `FinishCutscene()`, nhưng `TryFinish()` cho phép hậu điều kiện chạy một lần.
- `onHandoffCompleted` là điểm nối để UI/camera/quest service của dự án lấy lại quyền, ví dụ kích hoạt camera gameplay và ngừng camera cutscene theo kiến trúc camera đang dùng. Không buộc coordinator biết mọi implementation cụ thể.
- Khi GameObject bị tắt giữa chừng, ví dụ chọn chính sách **commit hậu điều kiện**. Nếu hệ thống có hủy thật sự, thay `OnDisable` bằng nhánh abort riêng, đừng tự mở cửa khi đang rollback.

**Phạm vi ví dụ:** đây là một trình tự **chạy đúng một lần** và một coordinator sở hữu quyền khóa input/UI trong thời gian chạy. Nếu các hệ pause, combat, dialogue cũng đồng thời khóa input, việc phục hồi boolean snapshot có thể xung đột với lý do khóa còn hiệu lực. Khi triển khai sản phẩm, nên có **input lock service theo token/owner** hoặc state machine có thứ tự ưu tiên, không để hai hệ tùy ý bật lại cùng một script.

### 5.4. Kết nối Inspector đúng

1. Trên `DoorCinematicRoot`, gán `PlayableDirector`, `GateDoor`, danh sách script cần khóa, `gameplayHud` và `cutsceneHud`.
2. Trong Signal Receiver, reaction `SIG_DoorOpened` gọi `CutsceneFlowCoordinator.OnSignalDoorOpened()`.
3. Reaction `SIG_HandoffRequested` gọi `OnSignalHandoffRequested()`.
4. Trong `onHandoffCompleted`, gọi phương thức của **camera/gameplay controller** để trả camera (nếu có). Đảm bảo hệ Timeline không còn ghi Transform mà gameplay camera controller đang sở hữu.
5. Nút tương tác với cửa gọi `BeginCutscene()`. Nút UI Skip gọi `SkipCutscene()` và luôn có đường truy cập bằng thiết bị điều khiển hiện tại.
6. Kiểm tra Inspector của `PlayableDirector` đã binding đúng **đối tượng Scene** cho các animation, audio, camera và Signal Track.

## 6. Điểm bàn giao camera và animation: tránh tranh chấp điều khiển

Timeline có thể điều khiển một Camera Transform, một Cinemachine camera (nếu dự án có package tương ứng), Animator của nhân vật hoặc các property khác. Trong khi đó, gameplay thường có script follow camera và motor nhân vật chạy trong `Update`/`LateUpdate`.

**Lỗi phổ biến:** cả Timeline lẫn `ThirdPersonCameraController` cùng ghi vị trí camera, gây rung hình hoặc nhảy khung khi kết thúc. Chính sách nên là:

~~~text
Gameplay:  camera rig gameplay sở hữu góc nhìn
      |
      v  BeginCutscene
Cutscene: Timeline/cinematic rig sở hữu góc nhìn
      |
      v  Director.Stop + FinishCutscene
Gameplay: camera rig gameplay nhận lại quyền + đồng bộ vị trí
~~~

Có hai hướng phổ biến:

- **Camera riêng:** cutscene camera là GameObject/rig khác; chuyển camera được hiển thị tại điểm vào/ra, xử lý AudioListener và UI camera phù hợp. Tránh để hai AudioListener cùng active ngoài ý muốn.
- **Cinemachine:** Timeline lựa chọn/blend các camera theo hệ Cinemachine. Khi kết thúc, bảo đảm virtual camera gameplay có lại **priority/active state** theo hợp đồng, và xử lý blend nếu cần. API và cấu hình track thay đổi theo phiên bản Cinemachine.

Với animation, nếu Timeline đang điều khiển Animator/Transform nhân vật, cần xác định nó có **quyền sở hữu root motion** trong cutscene hay không. Nếu motor gameplay còn chạy, root Transform có thể bị tranh chấp. Khi hoàn tất, có thể cần **đồng bộ vị trí gameplay** theo vị trí cuối cutscene, sau đó mới bật motor/camera follow; tránh “teleport” nhân vật về vị trí trước đó.

### PlayableDirector Wrap Mode và trạng thái cuối

Kiểm tra **Wrap Mode** trên PlayableDirector/Timeline: lựa chọn như Hold/None/Loop ảnh hưởng việc sequence giữ pose, hoàn nguyên hoặc lặp sau khi phát (hành vi cụ thể phụ thuộc loại track và phiên bản Unity). Không đặt trạng thái gameplay bền vững của cửa hoặc nhiệm vụ chỉ dựa vào **một frame pose đang được Hold**.

Khi trả quyền, hãy xác định rõ:

1. Ai nắm vị trí camera và nhân vật **sau** khi Timeline ngừng?
2. Game cần giữ pose cuối, đưa Animator về locomotion hay cross-fade?
3. Collider và quest state có đúng ngay cả khi người chơi Skip lúc đầu?

Nếu `Stop()` khiến một animation track quay về pose gốc, hậu điều kiện gameplay như `GateDoor.EnsureOpened()` và camera handoff phải **đảm bảo trạng thái đúng** sau khi Timeline kết thúc. Kiểm tra thứ tự áp dụng với prefab/Animator thực tế, không giả định mọi track xử lý Stop giống nhau.

## 7. Thời gian, âm thanh và đánh giá Timeline

`PlayableDirector` có chế độ thời gian cập nhật. Với thời gian gameplay thông thường, Timeline có thể bị ảnh hưởng bởi `Time.timeScale`; ở chế độ **Unscaled Game Time**, sequence có thể tiếp tục khi gameplay pause theo timeScale. Các chế độ như DSP Clock hoặc Manual có mục đích khác và cần kiểm tra đồng bộ khi kết hợp audio.

| Tình huống | Quyết định nên ghi rõ |
| --- | --- |
| Người chơi mở menu pause khi đang xem cutscene | Cutscene dừng theo gameplay time, hay vẫn chạy theo unscaled time? |
| Có âm thanh thoại/lip-sync | Chọn nguồn clock phù hợp và kiểm tra độ lệch ở FPS thấp. |
| Có nút Skip | Stop/Finalize theo logic; không cần giả lập cho Timeline chạy hết thời gian. |
| Cảnh được load bất đồng bộ trong lúc cutscene | Không xem frame dài hoặc timeline jump như điều kiện chính xác để cộng thưởng. |
| Timeline đang Loop | Không dùng mỗi lần băng qua marker để tăng tiến trình bền vững. |

**Signal không phải bộ hẹn giờ chính xác tuyệt đối**: marker được xử lý theo cách PlayableDirector đánh giá Timeline. Nếu game cần tính thời hạn real-time, hoặc sự kiện gameplay có thứ tự bắt buộc trong network, hãy dùng đồng hồ/state machine phù hợp thay vì lấy số frame hay callback marker làm nguồn chân lý duy nhất.

## 8. Scene, prefab và khả năng tái sử dụng Timeline

Một `TimelineAsset` có thể tái sử dụng giữa các Scene, nhưng **binding output tới các đối tượng thực trong Scene** thuộc về `PlayableDirector` và cấu hình liên quan của instance. Đừng nhầm “Timeline Asset có sẵn Signal Track” với “mọi prefab sẽ tự có Signal Receiver và reaction đúng”.

| Trường hợp | Rủi ro | Cách xử lý |
| --- | --- | --- |
| Duplicate prefab cutscene | Reference sang cửa/camera của Scene cũ. | Kiểm tra binding và coordinator của instance mới. |
| Additive Scene | Director/receiver thuộc Scene khác, có thể bị unload trước khi callback. | Xác định owner và thời điểm unload, dọn quyền gameplay an toàn. |
| Pool/replay cutscene | Cờ Finished và Animator state cũ. | Thiết kế session mới, clear notification state và binding có chủ đích. |
| Quest lưu qua phiên chơi | Cửa chỉ mở trong scene runtime. | Lưu ID và trạng thái nhiệm vụ ở gameplay/save service. |
| Cutscene phát trên multiplayer client | Mỗi máy chạy local signal không đồng nghĩa một lần thay đổi game authoritative. | Server/authority xác nhận tiến trình; client dùng Timeline cho trình chiếu. |
| Track thiếu binding | Timeline chạy nhưng không điều khiển đúng object. | Kiểm tra output bindings của PlayableDirector và receiver. |

Với prefab nhân vật có nhiều phiên bản, tránh hardcode tên Scene hoặc vị trí GameObject trong SignalReceiver. Cung cấp tham chiếu/tổ chức dependency rõ ràng khi spawn. Khi hệ audio/visual cần tải asset bất đồng bộ, phải quyết định sequence đợi đủ tài nguyên hay có hiệu ứng dự phòng; không nên bắt signal handler tự làm công việc tải nặng đồng bộ trên main thread.

## 9. Kiểm thử: tự động phần luật, PlayMode phần kết nối

### 9.1. EditMode test cho trạng thái idempotent

Đặt file **`CutsceneSessionTests.cs`** trong test assembly EditMode dùng NUnit:

~~~csharp
using NUnit.Framework;

public sealed class CutsceneSessionTests
{
    [Test]
    public void Sequence_BeginsAndFinishesExactlyOnce()
    {
        var session = new CutsceneSession();

        Assert.IsTrue(session.TryBegin());
        Assert.IsFalse(session.TryBegin()); // Không chồng hai cutscene.

        Assert.IsTrue(session.IsPlaying);
        Assert.IsTrue(session.TryFinish());
        Assert.IsFalse(session.TryFinish()); // Signal + stopped trùng.

        Assert.IsFalse(session.IsPlaying);
        Assert.IsTrue(session.IsFinished);
        Assert.IsFalse(session.TryBegin()); // One-shot.
    }

    [Test]
    public void CannotFinishBeforeBegin()
    {
        var session = new CutsceneSession();
        Assert.IsFalse(session.TryFinish());
        Assert.IsFalse(session.IsFinished);
    }
}
~~~

Các test này kiểm tra **vòng đời logic**, không kiểm tra UnityEvent/SignalReceiver hoặc animation thực tế. Chạy **PlayMode** để xác nhận marker, binding, handoff camera, trạng thái Animator/Collider và thao tác Skip trên prefab thật.

### 9.2. Ma trận kiểm thử tích hợp

| Bài kiểm tra | Kết quả mong đợi |
| --- | --- |
| Bắt đầu cutscene bình thường | Script input được khóa, HUD gameplay ẩn, Timeline phát. |
| Timeline đi qua `SIG_DoorOpened` | Cửa mở đúng tại mốc đã thiết kế. |
| Bấm Skip **trước 2,5 s** | Cửa vẫn được mở tại Finish; input/HUD khôi phục. |
| Skip sau khi cửa đã mở | Không mở hoặc cộng tiến trình lặp. |
| Signal end và `director.stopped` cùng xảy ra | `onHandoffCompleted` chạy **một lần**. |
| `director.Pause()` rồi Resume | Không vội trả gameplay chỉ vì tạm dừng. |
| Director bị `Stop()` từ script khác | Callback stopped vẫn hoàn tất theo chính sách bài học. |
| Gameplay input vốn bị tắt trước cutscene | Sau cutscene vẫn tắt; không bật bừa. |
| Đổi Scene trước khi kết thúc | Không còn gameplay bị khóa/receiver cũ bị giữ; xét lại chính sách abort/commit. |
| Thay camera/Cinemachine blend | Không giật hình và không có hai camera script ghi cùng Transform. |
| Cutscene chạy trong bản build FPS thấp | Event không nhân đôi, audio/camera có độ trễ chấp nhận được. |

**Gợi ý debug:** trong Play Mode, chọn đúng `PlayableDirector` instance, xem Timeline cursor, Signal Track và receiver được binding; đặt log ở `OnSignalDoorOpened`, `OnDirectorStopped`, `FinishCutscene`. Nếu phản ứng không chạy, kiểm tra **Signal Asset đúng, binding receiver đúng, reaction đã gán, GameObject còn active** trước khi sửa gameplay code.

## 10. Bài thực hành: cửa mở trong đoạn phim nhưng Skip vẫn đúng

### Chuẩn bị

1. Tạo Scene có Player prefab với một script di chuyển, Camera gameplay, `DoorGate` có Animator và Collider, HUD gameplay và một Canvas cutscene.
2. Tạo `GateDoor` trên cửa. Trong Animator Controller của cửa, Bool `Opened` điều khiển animation mở cửa.
3. Thêm `DoorCinematicRoot` chứa `PlayableDirector`, `CutsceneFlowCoordinator` và `SignalReceiver`; gán các tham chiếu ở Inspector.
4. Tạo `TL_DoorOpening` dài khoảng **5 giây**, có animation/camera/audio tùy ý và hai signal tại **2,5 s** và **4,8 s**.
5. Binding Signal Track tới receiver trên `DoorCinematicRoot`. Phản ứng với `SIG_DoorOpened` gọi `OnSignalDoorOpened`; với `SIG_HandoffRequested` gọi `OnSignalHandoffRequested`.
6. Tạo nút Begin và Skip trong UI; nối `BeginCutscene` và `SkipCutscene`. Dùng `onHandoffCompleted` để bật lại hệ camera gameplay đúng chính sách của Scene.

### Yêu cầu và tự đối chiếu

| Tình huống | Điều cần kiểm tra | Kết quả đúng |
| --- | --- | --- |
| A. Bắt đầu cutscene | Input và HUD ở t = 0 | Input gameplay bị khóa; UI cutscene bật. |
| B. Phát tới t = 2,5 s | Signal mở cửa | `GateDoor.IsOpen = true`, Collider cửa không còn chặn. |
| C. Nhấn Skip ở t = 1 s | Chưa qua marker mở cửa | Finish vẫn gọi `EnsureOpened`, cửa mở và gameplay nhận lại quyền. |
| D. Nhấn Skip ở t = 3 s | Đã qua marker | Cửa vẫn chỉ có một lần chuyển trạng thái, không cộng đôi nhiệm vụ. |
| E. Signal cuối ở t = 4,8 s | Coordinator nhận yêu cầu handoff | Stop/Finish tại lần Update phù hợp; UI, input và camera được phục hồi. |
| F. Timeline tự kết thúc, tín hiệu cuối không có | Fallback `stopped` | Vẫn hoàn tất và trả gameplay. |
| G. Một script input ban đầu `enabled = false` | Khôi phục trạng thái trước cutscene | Script đó **vẫn false** sau Finish. |
| H. Gọi Begin lần hai sau Finish | Chế độ one-shot | Lần hai bị từ chối, không phát cutscene chồng. |

**Câu hỏi tính thời gian:** với cutscene dài 5 giây, marker mở cửa ở 2,5 giây, nút Skip được bấm tại 1,0 giây. Còn bao nhiêu giây animation chưa phát và cửa có được mở không? **Đáp án:** theo thời lượng danh nghĩa còn 4,0 giây, nhưng Skip **không cần tua cho đủ 4,0 giây**; coordinator hoàn tất hậu điều kiện và mở cửa ngay qua `EnsureOpened`.

### Tiêu chí đạt

- Không có lúc nào Player vừa chịu input gameplay vừa bị Timeline điều khiển vị trí theo hai nguồn độc lập.
- Signal/Skip/Stop không làm cửa mở hai lần hoặc thông báo hoàn tất hai lần.
- Camera trở về đúng chế độ gameplay, HUD và script giữ đúng trạng thái trước khi vào cutscene.
- Kiểm tra được cả đường kết thúc thông thường lẫn đường Skip, kể cả khi bỏ qua marker quan trọng.

## 11. Lỗi thường gặp và cách xử lý

| Triệu chứng | Nguyên nhân | Hướng xử lý |
| --- | --- | --- |
| Signal không gọi script | Thiếu Signal Receiver, binding sai, reaction chưa gán hoặc asset sai. | Kiểm tra từng đoạn Emitter → Signal Asset → Receiver → UnityEvent. |
| Tới cuối cutscene vẫn không điều khiển được | Chỉ khóa input lúc Begin nhưng không có Finish/fallback. | Dùng `PlayableDirector.stopped` và dọn từ một coordinator. |
| Skip làm nhiệm vụ không hoàn tất | Luật tiến trình chỉ được gọi ở marker cuối. | Bảo đảm hậu điều kiện bắt buộc tại Finish. |
| Cửa được thưởng/mở lặp | Signal bị phát lại, đoạn phim Loop hoặc nhiều listener. | Dùng API idempotent và state machine một lần. |
| Camera giật khi bàn giao | Gameplay camera và Timeline cùng ghi Transform. | Xác định owner camera, ngừng Timeline trước khi trả quyền. |
| Sau Stop cửa đóng lại | Animation/Wrap Mode đưa pose về mặc định, gameplay không giữ state. | Bàn giao state cửa qua API gameplay; kiểm tra Animator/collider sau Stop. |
| Lời thoại/âm thanh bị dở dang khi Skip | Không có chính sách dừng AudioSource/subtitle. | Coordinator hoặc audio service dừng/fade và dọn UI khi Finish. |
| Prefab cutscene chạy trong Scene mới không tác dụng | Binding tham chiếu Scene cũ hoặc thiếu Receiver. | Rà soát PlayableDirector output bindings và dependency theo instance. |
| Pause làm Timeline dừng khác mong đợi | Chọn nhầm nguồn time/update mode. | Định nghĩa scaled/unscaled/DSP theo chính sách audio/gameplay. |
| Scene unload nhưng input vẫn bị khóa | Owner của lock sống dài hơn Scene và không release. | Dùng lock token hoặc cleanup theo lifecycle rõ ràng. |
| Performance spike ngay tại Signal | Reaction làm việc nặng, Instantiate/load đồng bộ trên main thread. | Preload tài nguyên, giới hạn việc trong callback, profile trên thiết bị đích. |

## 12. Nguyên tắc áp dụng vào dự án thực tế

- **Timeline quyết định khi nào; gameplay quyết định điều gì là đúng.** Signal phù hợp kích hoạt animation, âm thanh, phụ đề và yêu cầu gameplay; trạng thái bền vững cần service/quest/save quản lý.
- **Chỉ một điểm bàn giao** cho input, UI, camera và nhiệm vụ. Đừng để mỗi SignalReceiver tự bật/tắt một phần gameplay mà không có coordinator.
- **Skip là một đường thành công** theo chính sách ví dụ; nó phải áp dụng hậu điều kiện như xem hết. **Abort** là nhánh riêng nếu cần rollback.
- **Idempotence là bắt buộc** với phần thưởng, cửa, quest state và callback Finish vì marker, Loop, Stop, seek hoặc lifecycle có thể gây nhiều đường gọi.
- **Bindings theo instance:** Timeline Asset tái sử dụng được nhưng các object của Scene và SignalReceiver phải được binding đúng.
- **Không trộn ownership của camera, motor, Animator và root motion.** Tại điểm handoff phải có một hệ chịu trách nhiệm cuối cùng về pose/vị trí và quyền nhập liệu.
- **Đo thực tế:** dùng Unity Profiler kiểm tra spike trên main thread, Timeline/Animator, Audio và frame time khi Scene load, Signal phản ứng và đổi camera trên thiết bị phát hành.

## Ghi nhớ

**Signal Emitter phát mốc của Timeline, Signal Receiver chuyển mốc đó thành lời gọi runtime, còn gameplay coordinator bảo đảm chuyển giao hợp lệ.** Một cutscene an toàn có **điểm vào** để khóa điều khiển, **những tín hiệu có ý nghĩa**, và **điểm ra** để hoàn tất hậu điều kiện, dọn UI/camera và trả quyền người chơi. Khi người chơi Skip, khi Timeline Stop tự nhiên hoặc khi tín hiệu phát trùng, các thay đổi bền vững vẫn phải **đúng và chỉ xảy ra một lần**. Hãy kiểm tra binding của Scene/prefab, xử lý root motion/camera ownership và đo hiệu năng ở bản build thay vì chỉ kiểm tra trong Timeline Editor.
