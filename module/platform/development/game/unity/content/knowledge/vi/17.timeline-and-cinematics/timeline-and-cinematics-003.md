# Kết hợp Timeline với Cinemachine cho chuỗi camera trong Unity

> **Chương:** Timeline và điện ảnh  
> **Phạm vi GAME_UNITY:** Phát triển và phát hành trò chơi Unity: tổ chức scene, GameObject và prefab; điều phối hành vi bằng C# và `MonoBehaviour`; phối hợp camera, animation, âm thanh, vật lý, tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Giải thích trách nhiệm của **Cinemachine Brain**, **Cinemachine Camera/Virtual Camera**, **Playable Director**, **Timeline Asset**, **Cinemachine Track** và **Cinemachine Shot**.
2. Tạo chuỗi nhiều góc máy có thời gian rõ ràng, chuyển cảnh bằng cắt trực tiếp hoặc pha trộn camera.
3. Cấu hình `Follow`, `Look At`/`Tracking Target`, lens, damping và bố cục khung hình mà không ghi đè Transform của Main Camera bằng nhiều script.
4. Phân biệt quyền điều khiển camera của **Timeline** với cơ chế chọn camera gameplay theo **Priority**.
5. Điều phối phát, kết thúc, bỏ qua cutscene và trả quyền điều khiển cho gameplay bằng `PlayableDirector`/GameFlow.
6. Kiểm tra binding, âm thanh, tín hiệu sự kiện, đổi scene, nhiều prefab instance và frame time trên player build.

## 1. Bài toán: kể một sự kiện bằng nhiều góc máy

Trong một game phiêu lưu 3D, người chơi tiếp cận cổng thành:

- Camera gameplay đang theo sau nhân vật.
- Một cutscene bắt đầu bằng toàn cảnh cổng.
- Góc máy chuyển sang cận cảnh tay nhân vật nhấn công tắc.
- Camera di chuyển đến phía sau vai để thấy cánh cửa mở.
- Cutscene kết thúc; người chơi điều khiển lại nhân vật.

Nếu viết một `MonoBehaviour` thay `Camera.main.transform.position` bằng nhiều đoạn `Lerp` và timer, rất dễ xảy ra lỗi: góc máy giật khi đổi mục tiêu, animation và camera không cùng thời điểm, nút Skip bỏ lại camera ở vị trí giữa chừng, hoặc camera follow gameplay tiếp tục ghi Transform trong lúc cutscene.

Unity cung cấp hai hệ thống bổ sung cho nhau:

- **Timeline:** mô tả **cái gì xảy ra ở thời điểm nào** trong một chuỗi: animation, âm thanh, tín hiệu, camera shot.
- **Cinemachine:** mô tả **camera nên đứng đâu và nhìn gì** theo đối tượng, bố cục, damping, lens và các cấu hình máy quay ảo.

```text
GameFlow: Enter Cinematic
           |
           v
PlayableDirector ----> Timeline Asset (6 giây, ví dụ)
                           |
                           +-- Cinemachine Track
                           |     +-- Shot 1: WideGate
                           |     +-- Shot 2: SwitchCloseup
                           |     +-- Shot 3: OverShoulder
                           |
                           +-- Animation / Audio / Signal Track
                                      |
                                      v
Main Camera + Cinemachine Brain <--- Shot được Timeline điều khiển
           |
           v
 Hình ảnh cuối cùng được render
```

**Trọng tâm kiến trúc:** Timeline quyết định lịch phát các shot; Cinemachine giải bài toán camera; còn **GameFlow** quyết định khi nào khóa/mở lại input và cách xử lý kết quả gameplay. Không để camera shot tự quyết định người chơi đã hoàn thành nhiệm vụ.

## 2. Các thành phần và quan hệ sở hữu

| Thành phần | Nằm ở đâu? | Vai trò |
| --- | --- | --- |
| **Main Camera** | Scene | Camera thật xuất hình ảnh cuối cùng, thường có Camera, AudioListener và Cinemachine Brain. |
| **Cinemachine Brain** | Main Camera | Nhận camera ảo đang hoạt động, thực hiện chuyển và pha trộn để điều khiển camera thật. |
| **Cinemachine Camera** | Scene/prefab | Camera ảo ở Cinemachine **3.x**, chứa cấu hình bám mục tiêu, bố cục, lens và hành vi camera. |
| **Cinemachine Virtual Camera** | Scene/prefab | Tên component camera ảo phổ biến của Cinemachine **2.x**; nhiều hướng dẫn cũ dùng tên này. |
| **Timeline Asset** | Project | Tài sản mô tả các track, clip và thời gian; có thể dùng lại. |
| **Playable Director** | GameObject trong scene | Thực thi một Timeline Asset; giữ **binding** giữa track/reference và đối tượng scene thực. |
| **Cinemachine Track** | Trong Timeline | Điều khiển chuỗi camera shot cho một Cinemachine Brain. |
| **Cinemachine Shot** | Clip trên Cinemachine Track | Tham chiếu một camera ảo và khoảng thời gian mà nó đóng góp vào chuỗi. |
| **GameFlow/Cutscene Controller** | Script gameplay | Bắt đầu, skip, kết thúc, đổi game state và khôi phục quyền input. |

### 2.1. Chú ý phiên bản Cinemachine

**Cinemachine 2.x và 3.x có cách đặt tên và thành phần khác nhau.** Trong 2.x thường dùng `CinemachineVirtualCamera` và các thành phần Body/Aim tương ứng. Trong 3.x thường thấy `CinemachineCamera`, các thành phần Position/Rotation Control và tùy chọn camera được sắp xếp khác. Tên menu và Inspector cũng có thể thay đổi.

Bài này dùng từ **camera ảo** để chỉ cả hai, đồng thời ghi tên theo version khi cần. **Không chép nguyên tên component/API của hướng dẫn 2.x vào code 3.x mà không kiểm tra package đang cài.** Cơ chế chung vẫn là: camera thật có Brain, một Timeline track hướng đến Brain, mỗi shot tham chiếu camera ảo hợp lệ.

## 3. Chuẩn bị package, scene và prefab

### 3.1. Cài các package cần thiết

1. Mở **Window > Package Manager**.
2. Kiểm tra package **Timeline** (`com.unity.timeline`) và **Cinemachine** (`com.unity.cinemachine`) đã được cài và tương thích với phiên bản Unity Editor.
3. Mở tài liệu của **đúng phiên bản package** được cài; nhất là nếu dự án vừa nâng cấp Cinemachine 2 lên 3.
4. Giữ một camera render chính được thiết kế rõ; tránh vô tình có nhiều Main Camera cùng AudioListener.

### 3.2. Scene ví dụ

```text
GateRevealScene
├── _SceneContext
│   └── GateCutsceneDirector
│       ├── PlayableDirector
│       └── TimelineCutscenePlayer
├── Player
│   ├── CharacterController / Motor / Input Adapter
│   └── VisualRoot + Animator
├── Environment
│   ├── Gate
│   └── Switch
├── CameraRig
│   ├── MainCamera            (Camera + CinemachineBrain)
│   ├── CM_Gameplay           (camera ảo bám Player)
│   ├── CM_WideGate           (camera ảo toàn cảnh)
│   ├── CM_SwitchCloseup      (camera ảo cận cảnh)
│   └── CM_OverShoulder       (camera ảo sau vai)
└── UI
    └── CutsceneSkipPanel
```

**Quy tắc:** camera ảo không bắt buộc có component `Camera` hoặc `AudioListener`; camera thật có Brain chịu trách nhiệm render. Camera ảo chứa cấu hình **góc nhìn**, không phải một camera render độc lập cho mỗi shot.

Nếu camera ảo là prefab được tạo lúc runtime, cần xử lý **reference của shot tới đúng instance** và lifetime của đối tượng sau khi scene unload. Với bài thực hành đầu tiên, đặt các camera ảo là **scene objects cố định** để tập trung vào Timeline và blending.

### 3.3. Camera gameplay và camera điện ảnh

| Camera ảo | Follow/Tracking | Look At / mục tiêu hướng nhìn | Chủ ý hình ảnh |
| --- | --- | --- | --- |
| `CM_Gameplay` | Player/CameraFollowAnchor | Player | Góc điều khiển thông thường. |
| `CM_WideGate` | Không cần nếu bố cục cố định | Gate hoặc một Target trống | Toàn cảnh giới thiệu cổng. |
| `CM_SwitchCloseup` | Có thể gắn SwitchAnchor | Switch | Cận cảnh công tắc. |
| `CM_OverShoulder` | Player/ShoulderAnchor hoặc CinematicAnchor | Gate/Target trước mặt | Hiển thị nhân vật và cánh cửa. |

`Follow` làm camera thay đổi vị trí theo mục tiêu, `Look At`/`Tracking Target` xác định đối tượng để camera hướng về theo cấu hình cụ thể. **Không phải mọi loại camera đều cần cả hai.** Với một góc cố định, đặt camera ảo tại vị trí mong muốn có thể đơn giản và ít phát sinh jitter hơn.

## 4. Tạo Timeline Asset và Cinemachine Track

### 4.1. Tạo Playable Director

1. Chọn GameObject `GateCutsceneDirector` trong Hierarchy.
2. Mở **Window > Sequencing > Timeline** (đường dẫn menu có thể khác tùy bản Editor).
3. Nhấn **Create** để lưu một Timeline Asset, ví dụ `GateReveal.playable` trong Project.
4. Unity sẽ gắn hoặc sử dụng `PlayableDirector` trên object và liên kết `GateReveal.playable` qua trường **Playable Asset**.
5. Trong Playable Director, **tắt Play On Awake** nếu chỉ muốn phát khi GameFlow gọi lệnh.

Timeline Asset mô tả **các track/clip**; Playable Director là đối tượng scene giữ **liên kết với những GameObject cụ thể**. Nếu copy Timeline Asset sang scene khác, phải kiểm tra lại bindings trên Playable Director mới.

### 4.2. Thêm Cinemachine Track

1. Trong Timeline window, chọn **Add > Cinemachine Track** (hoặc mục tương ứng).
2. Gán **track binding** tới `CinemachineBrain` của `MainCamera`; thông thường có thể kéo Main Camera mang Brain vào ô binding của track.
3. Trên track, tạo các clip **Cinemachine Shot**.
4. Với mỗi shot, gán reference tới camera ảo scene tương ứng: `CM_WideGate`, `CM_SwitchCloseup`, `CM_OverShoulder`.
5. Di chuyển mép clip để chỉnh thời lượng, điểm bắt đầu và vùng chồng lấn.
6. Di chuyển **playhead** để preview, quan sát cửa sổ Game view và camera hiện tại; kiểm tra cả khi Play thật, không chỉ preview ở Edit Mode.

**Hai loại binding không được nhầm:**

| Binding | Giá trị cần có | Hệ quả nếu thiếu |
| --- | --- | --- |
| **Cinemachine Track → Brain** | Main Camera/Cinemachine Brain đang render scene. | Timeline không điều khiển đúng camera xuất hình. |
| **Shot clip → camera ảo** | Camera ảo tương ứng của scene. | Clip trống hoặc không có góc máy mong muốn. |
| **Camera ảo → target** | Follow/LookAt hoặc Tracking Target phù hợp. | Camera nhìn sai hướng, không theo nhân vật, rung hoặc trỏ vào điểm mặc định. |

Trong Timeline, clip có thể chứa **Exposed Reference** do Director giải quyết. Với đối tượng được sinh sau lúc Timeline đã nạp, reference lưu trong project **không tự tìm đúng prefab instance mới**. Cần gán lại đúng instance hoặc dùng cơ chế binding của runtime theo API phiên bản package; không nên “sửa” bằng cách gọi `GameObject.Find` mỗi frame.

## 5. Thiết kế chuỗi ba shot và điểm chuyển camera

Ví dụ một Timeline dài **6 giây**:

| Shot | Bắt đầu | Kết thúc | Camera ảo | Nội dung |
| --- | ---: | ---: | --- | --- |
| 1 | 0,0 s | 1,6 s | `CM_WideGate` | Giới thiệu toàn cảnh cổng. |
| 2 | 1,3 s | 3,4 s | `CM_SwitchCloseup` | Cận cảnh bật công tắc. |
| 3 | 3,1 s | 6,0 s | `CM_OverShoulder` | Cánh cửa mở, nhân vật nhìn về phía trước. |

Hai vùng giao nhau `1,3–1,6` và `3,1–3,4` dài **0,3 giây**. Đây là số liệu **giả định để thực hành**, không phải nhịp dựng phim mặc định.

```text
Timeline  0s         1s         2s         3s         4s         5s       6s
          |----------|----------|----------|----------|----------|--------|
WideGate  [===============]
Switch               [=====================]
OverShoulder                              [==============================]
                     ^ overlap 0,3s      ^ overlap 0,3s
```

Các dấu trong sơ đồ chỉ mang tính minh họa; hãy dùng **con số Start/End** của bảng làm nguồn chính xác. Chỉnh clip trong Timeline để khớp thời gian đó.

### 5.1. Cắt thẳng và pha trộn (blend)

- **Hard cut:** shot mới bắt đầu ở điểm cắt, không có khoảng pha trộn. Phù hợp chuyển hình dứt khoát, ví dụ từ toàn cảnh sang tay bấm nút.
- **Blend:** hai shot đóng góp trong một khoảng thời gian, Brain/Timeline phối hợp để chuyển góc mềm. Phù hợp dịch chuyển từ góc cận sang sau vai.
- **Ease in/out:** đường trọng số ảnh hưởng cách shot bắt đầu/kết thúc đóng góp vào blend; chỉnh mép/đường cong của clip trong Timeline.

Với Cinemachine Track, **khoảng overlap/đường cong shot** và cơ chế Brain ảnh hưởng kết quả. **Không nên mặc định** chỉnh `Default Blend` của Cinemachine Brain là đủ để thay mọi thời lượng chuyển giữa các shot Timeline; hãy xem chính vùng overlap và preview thực tế.

Thực hành: giữ một lần chuyển là hard cut và một lần chuyển 0,3 s để so sánh cảm giác. Quan sát không chỉ camera position mà cả **rotation, FOV/lens** và khả năng mục tiêu vẫn nằm trong khung hình.

### 5.2. Timeline không đồng nghĩa Priority của gameplay

Trong gameplay bình thường, Brain có thể chọn camera ảo theo **Priority** và trạng thái active của các camera. Khi Timeline chạy Cinemachine Shot, hệ thống clip/mixer có thể **điều phối camera trong khoảng phát**, thay vì chỉ tăng Priority thủ công.

Do đó đừng để một script khác liên tục sửa Priority của `CM_Gameplay` để “đấu” với Timeline. Khi cutscene dừng, Brain cần có camera gameplay **hợp lệ** để tiếp tục. Trong project có nhiều camera gameplay, hãy thiết kế một **camera ownership policy** rõ ràng: ai chọn camera trước/sau cutscene, ai trả quyền và có blend trở lại hay không.

## 6. Bố cục từng camera ảo

### 6.1. Wide shot

Với `CM_WideGate`:

- Đặt camera ảo đủ xa để thấy cổng và vùng xung quanh.
- Chọn lens/FOV phù hợp; FOV rộng quá có thể tạo méo phối cảnh ở rìa.
- Nếu Gate không di chuyển, một camera **không Follow** thường dễ kiểm soát hơn.
- Nếu muốn cổng luôn là trọng tâm, gán Look At/Tracking Target tới một `GateFocus` nằm gần tâm cổng.

### 6.2. Close-up

Với `CM_SwitchCloseup`:

- Dùng một `SwitchFocus` transform trống làm mục tiêu thay vì luôn chọn origin của prefab công tắc.
- Đặt khoảng cách/lens để bàn tay và công tắc nằm trong khung, không cắt qua mesh.
- Nếu công tắc được animation di chuyển, quyết định camera bám **đối tượng gốc hay một anchor ổn định**. Bám bone rung có thể tạo camera rung không mong muốn.
- Kiểm tra clipping plane, camera occlusion và shadow trong đúng chất lượng đồ họa của thiết bị.

### 6.3. Over-the-shoulder

Với `CM_OverShoulder`:

- Chọn `ShoulderAnchor` ở gần vai nhân vật hoặc một transform gameplay ổn định.
- Gán mục tiêu nhìn về phía cổng, tránh camera “nhìn vào gáy” chỉ vì Follow/LookAt trùng một điểm.
- Cấu hình damping đủ nhẹ để theo chuyển động animation nhưng không lắc liên tục.
- Nếu camera phụ thuộc character root, tránh để camera follow một visual bone bị root motion/animation làm đổi vị trí ngoài ý định.

**Cinematic framing khác gameplay framing:** cận cảnh có thể dùng lens hẹp và damping rất thấp để giữ bố cục; camera gameplay cần phản hồi người chơi và xử lý che khuất. Đừng sao chép tất cả thông số camera gameplay vào shot điện ảnh.

## 7. Chuyển đồng bộ camera, animation, âm thanh và tín hiệu

Cùng một Timeline Asset có thể chứa nhiều track để sắp lịch:

```text
0s               2s               4s              6s
|----------------|----------------|----------------|
Cinemachine  Wide -------- Close -------- Shoulder
Animation    Character reaches switch -> Press -----
Animation    Gate closed ------------------- Open ---
Audio        ambience ----- click --------- rumble --
Signals      Begin ---------- SwitchOn ------------ End
```

Để kết hợp:

1. Thêm **Animation Track** và bind tới `Animator` của nhân vật/cổng theo cách Timeline hỗ trợ.
2. Thêm **Audio Track** để sắp clip âm thanh với chuyển góc; bảo đảm AudioSource/binding và âm lượng hợp lệ.
3. Khi cần thông báo một mốc, dùng **Signal Track/Signal Emitter/Signal Receiver** hoặc cơ chế Timeline event phù hợp.
4. Gắn animation mở cổng và camera shot sao cho không xảy ra chuyện camera nhìn công tắc trước khi nhân vật chạm vào.
5. Xem thử cả với `Time.timeScale` bình thường và lúc game pause để quyết định **Playable Director Update Method**.

### 7.1. Cẩn thận với signal có side effect

Signal hữu ích cho **đồng bộ hình ảnh**: phát VFX tia lửa ở giây 2,5, bật đèn hoặc yêu cầu âm thanh đặc biệt. Nhưng callback có thể phát trong các tình huống preview, seek, phát lại hoặc tùy cấu hình retroactive/emit-once của marker. **Không mặc định signal sẽ được gọi chính xác một lần trong mọi cách phát/skip.**

Đối với thay đổi gameplay bắt buộc (ví dụ cổng phải mở sau cutscene dù người chơi nhấn Skip):

- GameFlow hoặc hệ thống nhiệm vụ nắm **kết quả cuối cùng**.
- Signal có thể yêu cầu hiệu ứng trung gian nhưng nên **idempotent**: gọi hai lần không tạo phần thưởng/khóa nhiệm vụ hai lần.
- Khi Skip, xử lý trạng thái đích một cách **tường minh**, không kỳ vọng mọi signal nằm giữa mốc hiện tại và cuối Timeline tự được phát.

## 8. C# điều khiển Playable Director: Play, Skip, Abort

Tạo file **`TimelineCutscenePlayer.cs`**. Script dưới đây không trực tiếp điều khiển nhân vật; nó chỉ chịu trách nhiệm **vòng đời phát Timeline**, UI Skip và phát sự kiện cho GameFlow.

```csharp
using System;
using UnityEngine;
using UnityEngine.Playables;

public enum CutsceneEndReason
{
    Completed,
    Skipped,
    Aborted
}

[RequireComponent(typeof(PlayableDirector))]
public sealed class TimelineCutscenePlayer : MonoBehaviour
{
    [SerializeField] private PlayableDirector director;
    [SerializeField] private GameObject skipPanel;

    public bool IsPlaying { get; private set; }

    public event Action Started;
    public event Action<CutsceneEndReason> Ended;

    private CutsceneEndReason requestedEndReason;

    private void Awake()
    {
        if (director == null)
            director = GetComponent<PlayableDirector>();

        if (director == null)
        {
            Debug.LogError("Thiếu PlayableDirector.", this);
            enabled = false;
            return;
        }

        director.stopped += HandleDirectorStopped;

        // Kết thúc thì không giữ output cuối mãi.
        director.extrapolationMode = DirectorWrapMode.None;

        if (skipPanel != null)
            skipPanel.SetActive(false);
    }

    public bool TryPlay()
    {
        if (!isActiveAndEnabled || IsPlaying
            || director == null || director.playableAsset == null)
            return false;

        requestedEndReason = CutsceneEndReason.Completed;
        director.time = 0;

        IsPlaying = true;
        if (skipPanel != null)
            skipPanel.SetActive(true);

        director.Play();
        Started?.Invoke();
        return true;
    }

    // Gắn Button.onClick của nút Skip tới method này.
    public void Skip()
    {
        if (!IsPlaying) return;
        requestedEndReason = CutsceneEndReason.Skipped;
        director.Stop();
    }

    public void Abort()
    {
        if (!IsPlaying) return;
        requestedEndReason = CutsceneEndReason.Aborted;
        director.Stop();
    }

    private void HandleDirectorStopped(PlayableDirector stoppedDirector)
    {
        if (!IsPlaying || stoppedDirector != director)
            return;

        IsPlaying = false;
        if (skipPanel != null)
            skipPanel.SetActive(false);

        Ended?.Invoke(requestedEndReason);
    }

    private void OnDisable()
    {
        if (IsPlaying)
            Abort();
    }

    private void OnDestroy()
    {
        if (director != null)
            director.stopped -= HandleDirectorStopped;
    }
}
```

**Cấu hình bắt buộc để dùng ví dụ:**

1. Gắn `TimelineCutscenePlayer` cùng GameObject có `PlayableDirector` và Timeline Asset đã bind.
2. Trong Inspector của Playable Director, **tắt Play On Awake**.
3. Cho Director chế độ kết thúc tương đương **None**. Code cũng đặt `extrapolationMode = None` trong `Awake` để demo không giữ output cuối.
4. Gán `skipPanel` là một panel UI có Button Skip, **không** là parent của GameObject Director (tránh SetActive vô hiệu hóa chính script).
5. Gắn `Button.onClick` tới `TimelineCutscenePlayer.Skip()`.
6. Một GameFlow gọi `TryPlay()` khi đủ điều kiện, lắng nghe `Started` và `Ended` để khóa input và áp dụng kết quả.

**Ba lý do kết thúc khác nhau:**

| Kết quả | Khi nào | GameFlow nên xử lý |
| --- | --- | --- |
| `Completed` | Timeline tự kết thúc theo chế độ đã cấu hình. | Hoàn thành cutscene, áp trạng thái cuối và trả gameplay về đúng phase. |
| `Skipped` | Người chơi bấm Skip. | Áp **cùng kết quả gameplay bắt buộc** như Completed; không cần phát toàn bộ VFX trung gian. |
| `Aborted` | Scene unload, object disable, thay session hoặc hủy có chủ đích. | Dọn state thuộc scene cũ; **không** tự cấp phần thưởng nếu nhiệm vụ đã bị hủy. |

**Giới hạn của demo:** chỉ một script này được phép điều khiển `director.Play/Stop`. Nếu hệ thống khác gọi trực tiếp `director.Stop()`, script có thể diễn giải dừng đó thành Completed vì không biết lý do. Dự án lớn cần một **owner duy nhất** và API hủy rõ. `PlayableDirector.stopped` phụ thuộc chế độ wrap và vòng đời Director; **Hold** có thể tiếp tục giữ output/không kết thúc giống **None**. Test chính xác phiên bản đang chạy trước khi dùng signal kết thúc trong gameplay quan trọng.

### 8.1. Vì sao không tua thẳng đến cuối để Skip?

`director.time = director.duration; director.Evaluate();` có thể đánh giá các track ở thời điểm cuối, nhưng **không đảm bảo** mọi signal ở giữa được phát theo kỳ vọng, và có thể tạo side effect không mong muốn. Mẫu ở trên dùng `Stop()`, còn GameFlow xử lý **trạng thái cuối** tường minh. Đây là cách dễ kiểm soát hơn với nhiệm vụ, save game và mạng.

## 9. Tích hợp với GameFlow và input

Trước cutscene, Player thường đang ở trạng thái `Playing`. Khi bắt đầu, game chuyển sang `Cinematic`, khóa khả năng di chuyển/tấn công, giữ một đường input riêng cho Skip và cho phép UI hoạt động.

```text
Playing
   |
   | Gate trigger: cutscene.TryPlay()
   v
Cinematic
   ├── gameplay input bị khóa
   ├── skip UI vẫn nhận Button.onClick
   ├── Timeline điều khiển góc máy
   └── Completed / Skipped / Aborted
          |
          +-- Completed/Skipped -> đảm bảo GateOpened -> Playing
          |
          +-- Aborted -> cleanup/scene transition; không tự Resume
```

Một đoạn ghép **minh họa** ở GameFlow:

```csharp
// Minh họa bên trong class GameFlow đã có reference cutscene.
private void OnCutsceneStarted()
{
    // Transition Playing -> Cinematic.
    // Gameplay controller tự chặn Move/Jump/Attack khi phase là Cinematic.
}

private void OnCutsceneEnded(CutsceneEndReason reason)
{
    if (reason == CutsceneEndReason.Aborted)
        return; // Session có thể đã bị hủy/đổi scene.

    // Idempotent: mở cổng kể cả người chơi đã nhấn Skip.
    // gate.EnsureOpen();
    // Transition Cinematic -> Playing khi các dependency còn hợp lệ.
}
```

Đây là **snippet ghép vào một GameFlow hiện có**, không phải script độc lập; không gọi các method comment chưa được định nghĩa. Trong code sản phẩm, đăng ký `cutscene.Started`/`Ended` sau khi các dependency đã được cấp và hủy đăng ký khi hết session.

### 9.1. Lựa chọn pause và đồng hồ của Director

`PlayableDirector` có **Update Method/Time Update Mode** như Game Time, Unscaled Game Time, DSP Clock hoặc Manual tùy ngữ cảnh/phiên bản. Chọn theo yêu cầu:

| Ngữ cảnh | Phương án cần cân nhắc | Rủi ro nếu chọn sai |
| --- | --- | --- |
| Cutscene chạy bình thường, simulation tiếp tục | Game Time | Khi `Time.timeScale = 0`, Timeline có thể ngừng tiến. |
| Cutscene vẫn chạy dù gameplay simulation bị pause | Unscaled Game Time | Gameplay/camera/UI có thể dùng đồng hồ khác, gây lệch. |
| Đồng bộ âm thanh đòi thời gian riêng | DSP Clock khi phù hợp | Đồng bộ gameplay không còn dựa cùng thời gian scaled. |
| Hệ thống điều khiển tick/thời gian thủ công | Manual, gọi Evaluate theo thiết kế | Phải tự xử lý tiến độ, seek và lifecycle; không tự chạy như bình thường. |

Không coi `Time.timeScale = 0` là “dừng tất cả”. UI và những hệ thống unscaled vẫn có thể chạy. Nếu bạn dừng physics trong khi Timeline animation di chuyển object có collider/Rigidbody, phải quyết định **scene có cần va chạm vật lý trong cutscene hay không**; đừng để animation và Rigidbody động cùng tranh quyền điều khiển Transform.

### 9.2. Chuyển lại camera gameplay

Sau khi Timeline kết thúc, Cinemachine Brain cần một camera gameplay hợp lệ. Hãy kiểm tra:

- `CM_Gameplay` active và có target Player đúng.
- Director không còn giữ Cinemachine Shot cuối do **Hold** hoặc cấu hình post-playback của track.
- Cinemachine Brain có thiết lập blending/priority phù hợp cho chuyển về gameplay.
- Gameplay camera script không ghi đè Main Camera Transform trong lúc Brain điều khiển.
- Input chỉ được mở lại sau khi GameFlow đã đảm bảo scene/Player sẵn sàng.

Nếu cutscene đang chạy trong scene additive và scene này bị unload, những camera shot cùng target có thể mất đi. Không giữ reference tới camera ảo đã bị hủy khi bắt đầu cutscene tiếp theo.

## 10. Các trường hợp nâng cao cần thiết kế riêng

### 10.1. Camera shot tham chiếu prefab được spawn runtime

Timeline Asset có thể dùng lại, nhưng camera ảo hoặc target trong scene có **identity theo instance**. Nếu `Player` được spawn sau khi Timeline đã nạp, shot hoặc camera có thể trỏ tới instance cũ/null.

Quy trình có chủ đích:

1. Spawn Player/prefab và xác nhận instance đã Initialize.
2. Cấp các `Transform` target thực cho camera ảo theo API Cinemachine đang dùng.
3. Đảm bảo các reference của Cinemachine Shot được Playable Director giải quyết về camera ảo **đang tồn tại**.
4. Chỉ gọi `TryPlay` khi binding/target đã hợp lệ.
5. Khi despawn/unload, Abort cutscene nếu còn chạy và gỡ các reference theo ownership.

Nếu dùng Timeline Asset chung cho nhiều scene, không sửa trực tiếp asset chỉ để trỏ tới một scene object bất kỳ. **Track binding và exposed reference** phải được gán ở cấp Director/instance tương ứng.

### 10.2. Nhiều Brain và split screen

Một scene có thể có nhiều camera render/split screen, mỗi camera một Brain. Khi đó Cinemachine Track phải bind tới **đúng Brain của người xem**. Nếu không, cutscene có thể đổi góc trên màn hình người chơi A thay vì B.

Đối với local multiplayer, pause và input của mỗi PlayerInput cũng cần chính sách riêng. Đừng mặc định một cutscene cho toàn game luôn nên khóa điều khiển tất cả người chơi.

### 10.3. Đồng bộ Timeline với camera movement thủ công

Một camera gameplay có thể sử dụng Cinemachine FreeLook/orbital camera hoặc input axis điều khiển hướng. Nếu code orbit còn tiếp tục cập nhật camera gameplay trong thời gian Cinematic, việc này không nhất thiết làm mất shot Timeline, nhưng **góc trả về có thể bất ngờ**. Có thể tạm khóa look input hoặc lưu/khôi phục orientation theo GameFlow, thay vì liên tục đặt transform của MainCamera.

### 10.4. Không dùng Timeline làm nơi lưu sự thật nhiệm vụ

Chuỗi camera có thể được phát lại khi vào checkpoint, debug hoặc xem replay. Nếu một Timeline Signal tự cộng tiền/thưởng hoặc set quest completed mà không kiểm tra trạng thái, game có thể tạo phần thưởng lặp. Hãy tách **trình diễn sự kiện** khỏi **quyết định kết quả**. Một signal có thể phát FX; quest system có method idempotent `EnsureGateOpen`.

## 11. Troubleshooting: vì sao shot không hiện đúng?

| Triệu chứng | Nguyên nhân khả dĩ | Kiểm tra |
| --- | --- | --- |
| Timeline chạy nhưng Main Camera không đổi | Cinemachine Track chưa bind đúng Brain; camera render không có Brain. | Xem binding trên Director/Timeline, Camera output và component Cinemachine Brain. |
| Clip Shot trống hoặc báo missing reference | Shot chưa gán camera ảo hoặc reference scene đã bị hủy. | Kiểm tra Inspector clip, Director exposed references và prefab instance. |
| Camera nhìn vào (0,0,0) hay sai đối tượng | Follow/LookAt/Tracking Target chưa được gán đúng hoặc anchor nằm sai vị trí. | Kiểm tra Transform target của từng camera ảo. |
| Shot cận cảnh rung theo tay nhân vật | Camera bám bone bị animation rung, damping hoặc update mode không phù hợp. | Thử target anchor ổn định, kiểm tra Cinemachine update pipeline. |
| Chuyển shot thành cut dù muốn blend | Không có overlap/ease, hoặc cấu hình blend không hợp lệ. | Quan sát mép clip và đường cong weight trong Timeline. |
| Camera đang blend thì nhảy vị trí | Lens/target quá khác, component camera chạy constraint hoặc target bị teleport. | Thử tăng overlap, bố cục lại camera ảo, kiểm tra target. |
| Timeline hết nhưng vẫn kẹt góc cutscene | Director ở Hold, track còn giữ output hoặc không có camera gameplay hợp lệ. | Chọn mode dừng phù hợp; kiểm tra Brain và Priority sau Stop. |
| Skip làm cổng chưa mở | Gameplay dựa vào signal giữa Timeline, Skip gọi Stop nên bỏ mất mốc. | GameFlow áp final state idempotent khi Skipped/Completed. |
| Nhấn Skip không nhận | UI bị khóa chung với gameplay input, panel không có EventSystem/raycast. | Giữ đường UI input riêng, kiểm tra Button.onClick và InputSystemUIInputModule. |
| Âm thanh và animation lệch | Track dùng time source khác hoặc audio scheduling/asset loading ảnh hưởng. | Kiểm tra Director Update Method, Audio Track và load state. |
| GameObject bị kéo sai vị trí sau Timeline | Animation Track ghi Transform trong khi physics/motor cũng điều khiển. | Xác định owner root và post-playback state; tránh đồng thời hai nguồn. |
| Cutscene chạy khi vừa mở scene dù chưa vào trigger | `PlayableDirector.Play On Awake` bật. | Tắt Play On Awake và phát qua GameFlow. |
| Scene unload rồi callback vẫn tác động Player cũ | Không Abort, không unsubscribe hoặc reference phiên cũ tồn tại. | Dọn director/event theo vòng đời session và kiểm tra owner. |
| Cinemachine menu/API khác hướng dẫn | Dự án dùng Cinemachine 2.x vs 3.x. | Kiểm tra phiên bản package, dùng tài liệu đúng bản. |

## 12. Đo hiệu năng và chất lượng hình ảnh

Timeline/Cinemachine thường không phải phần nặng nhất của frame; camera cận cảnh có thể làm **bóng đổ, post-processing, độ chi tiết mô hình và VFX** tốn GPU hơn camera gameplay. Blend nhiều camera, extension Cinemachine, raycast tránh vật cản hoặc animation tracks cũng có thể tăng CPU.

| Chỉ số | Cần quan sát | Hướng kiểm tra |
| --- | --- | --- |
| Main-thread CPU p95/p99 | Spike khi bắt đầu/đổi shot/stop. | Profiler Timeline, script, animation, camera updates, GC. |
| GPU frame time | Cận cảnh có quá nhiều hiệu ứng ánh sáng/post-processing không? | So sánh GPU/Rendering khi chuyển shot. |
| Memory/GC | Mỗi lần phát có Instantiate camera/FX, load clip hoặc sinh allocation không? | Memory Profiler, GC Alloc markers, object pooling. |
| Tính mượt camera | Có giật, overshoot, đổi FOV bất ngờ hoặc cắt mất chủ thể không? | Preview thực, capture và kiểm tra frame-by-frame khi cần. |
| Audio/visual sync | Âm click có khớp tay bấm, tiếng cổng có khớp chuyển động không? | Timeline playhead, Audio Track, target device. |
| Trả quyền gameplay | Sau Completed và Skipped có thể điều khiển bình thường không? | GamePhase, input state, live Cinemachine camera, camera target. |

Nếu game nhắm **60 FPS**, ngân sách tổng frame lý tưởng khoảng **16,67 ms**, không phải ngân sách riêng cho Cinemachine. Một cutscene ổn trên Editor chưa chắc mượt trên Android; kiểm thử Development Build với Profiler, rồi kiểm tra bản build gần phát hành để loại trừ overhead chẩn đoán.

### Quy trình đo đúng

1. Dùng cùng scene, timeline duration, camera targets, quality settings và thiết bị.
2. Chạy warm-up phù hợp; lặp nhiều lần để quan sát loading/GC.
3. Đo đoạn gameplay trước cutscene, ba shot giữa cutscene và 1–2 giây sau khi trở lại gameplay.
4. Đánh dấu những thời điểm bắt đầu shot, blend, signal, skip và end.
5. So sánh p95/max frame và GPU, kiểm tra kết quả quay lại camera gameplay; không chỉ nhìn FPS trung bình.
6. Tối ưu đúng bottleneck (camera collider raycasts, animation, shadow, VFX hay load asset), không xóa blend chỉ vì thấy một frame chậm.

## 13. Bài thực hành: chuỗi camera mở cổng thành

**Bối cảnh giả định:** Game Unity 3D có Player, Gate, Switch và một camera gameplay theo sau người chơi. Cutscene `GateReveal` dài **6,0 giây**; camera toàn cảnh `CM_WideGate` chạy từ **0,0–1,6 s**, cận cảnh công tắc `CM_SwitchCloseup` từ **1,3–3,4 s**, góc sau vai `CM_OverShoulder` từ **3,1–6,0 s**. Hai cặp shot chồng nhau **0,3 giây**. Gate mở theo animation, có tiếng click khi bấm công tắc và âm cổng mở. Người chơi có thể nhấn Skip; sau Completed hoặc Skipped, gate phải luôn ở trạng thái mở và gameplay được điều khiển lại.

**Yêu cầu:**

1. Vẽ hierarchy cho Main Camera/Brain, ba camera ảo và Playable Director; xác định camera nào cần Follow/LookAt.
2. Thiết lập Cinemachine Track/Shot clips theo thời gian đã cho; giải thích binding của track khác reference của shot.
3. Thiết kế một chuyển **hard cut** và một chuyển **blend**; giải thích ảnh hưởng đến cảm giác khi nhìn Gate/Switch.
4. Chọn Audio Track, Animation Track và điểm Signal phù hợp; phân biệt event hình ảnh với kết quả nhiệm vụ bắt buộc.
5. Phác thảo GameFlow `Playing → Cinematic → Playing`, xử lý `Completed`, `Skipped` và `Aborted` khác nhau.
6. Đề xuất **tối thiểu sáu test**: binding thiếu, switch target di chuyển, pause/timeScale, skip giữa clip, unload scene, trở về camera gameplay, phát lại và Profiler trên Android/PC.

### Gợi ý tự đối chiếu

- Main Camera có Camera + Brain, ba camera ảo chứa cấu hình góc; Director có Timeline Asset/track. Track bind Brain, mỗi clip gán một camera ảo; camera ảo lại cần target hợp lệ.
- Hai vùng overlap lần lượt **1,3–1,6 s** và **3,1–3,4 s**, mỗi vùng 0,3 s. Nếu muốn hard cut ở một vùng, chỉnh clip không overlap tại điểm cắt mong muốn.
- Gameplay tự quyết **GateOpened**; Timeline chỉ trình diễn động tác/camera/âm thanh, Signal yêu cầu hiệu ứng có kiểm soát.
- `Completed` và `Skipped` đều áp kết quả mở cổng một lần và trả quyền sau khi các dependency vẫn hợp lệ; `Aborted` không tự hoàn thành nhiệm vụ nếu session đã bị hủy.
- Có đường UI input để Skip khi gameplay input bị khóa. Khi Stop, Cinemachine Brain trở lại camera gameplay hợp lệ; phải kiểm tra Director Hold/post-playback.
- Test camera target bị null, nút Skip đúng ở từng mốc, signal không nhân đôi, sound sync, camera không kẹt, scene unload không rò event, blend mượt và frame time đạt mục tiêu thiết bị.

## 14. Checklist trước khi đưa cutscene vào game thật

- [ ] Đã đối chiếu **phiên bản Cinemachine 2.x/3.x** và Timeline, dùng đúng tên component/API của package.
- [ ] Main Camera có Cinemachine Brain và không có script khác liên tục ghi Transform cạnh tranh.
- [ ] Timeline Asset đã lưu trong Project, Playable Director có binding đầy đủ.
- [ ] Cinemachine Track trỏ đúng Brain, mỗi Shot clip trỏ đúng camera ảo đang tồn tại.
- [ ] Camera ảo có lens, Follow/LookAt/Tracking Target và anchor phù hợp với bố cục.
- [ ] Overlap, Ease In/Out, Default Blend được thử bằng camera thực; không suy đoán chỉ từ Priority.
- [ ] Timeline audio, animation, signal có thời điểm nhất quán; event gameplay không phụ thuộc hoàn toàn signal.
- [ ] Có một owner của PlayableDirector và ba đường Completed/Skipped/Aborted rõ ràng.
- [ ] Player input bị khóa theo GamePhase, nhưng UI Skip vẫn nhận input độc lập.
- [ ] Trạng thái gameplay cuối được áp idempotent sau cả Completed và Skipped.
- [ ] Có chính sách xử lý `timeScale` và Director Update Method khi pause/cinematic.
- [ ] Có camera gameplay hợp lệ để trở về, không giữ shot cuối do Hold ngoài ý định.
- [ ] Khi dùng prefab/scene additive, binding target được cấp lại đúng instance, cleanup theo session.
- [ ] Đã thử play lại, skip nhiều thời điểm, unload scene, null reference, âm thanh, animation và camera blend.
- [ ] Đã đo CPU/GPU frame time, GC, memory trên player build thiết bị đích.

**Ghi nhớ:** **Timeline chọn thời điểm và thứ tự shot; Cinemachine giải quyết bố cục cùng chuyển camera; Playable Director giữ binding scene và thực thi chuỗi; GameFlow quyết định quyền input và trạng thái gameplay.** Giữ đúng bốn trách nhiệm này giúp cutscene mượt, có thể bỏ qua an toàn và trả quyền camera cho người chơi mà không phá prefab, scene hay trạng thái nhiệm vụ.

## Tài liệu tham khảo chính thức

- [Unity Timeline Manual](https://docs.unity3d.com/Packages/com.unity.timeline@1.8/manual/index.html): Timeline Asset, Playable Director, tracks, clips và signals.
- [Unity Cinemachine Manual 3.1](https://docs.unity3d.com/Packages/com.unity.cinemachine@3.1/manual/index.html): Cinemachine Camera, Brain, camera positioning và Timeline integration.
- [Unity Cinemachine Manual 2.10](https://docs.unity3d.com/Packages/com.unity.cinemachine@2.10/manual/index.html): cách đặt tên Virtual Camera và quy trình của các dự án 2.x.
- [Unity Scripting API — PlayableDirector](https://docs.unity3d.com/ScriptReference/Playables.PlayableDirector.html): `Play`, `Stop`, `time`, `stopped` và các binding.
- [Unity Scripting API — DirectorWrapMode](https://docs.unity3d.com/ScriptReference/Playables.DirectorWrapMode.html): None, Hold và Loop.
- [Unity Manual — Animator](https://docs.unity3d.com/Manual/class-Animator.html): animation và tương tác với root motion.
- [Unity Manual — Profiler](https://docs.unity3d.com/Manual/Profiler.html): phân tích CPU/GPU/GC và hiệu năng trên thiết bị đích.

> Cấu hình Cinemachine Track/Shot, chế độ Post Playback và vị trí các tùy chọn camera có thể thay đổi giữa Unity/Cinemachine/Timeline versions. Trước khi phát hành, đối chiếu tài liệu **đúng phiên bản package trong dự án**, kiểm tra trực tiếp binding và xác minh cutscene bằng player build trên nền tảng mục tiêu.
