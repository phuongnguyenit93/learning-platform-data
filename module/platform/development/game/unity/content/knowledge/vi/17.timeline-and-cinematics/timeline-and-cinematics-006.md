# Quản lý nhân vật và tài nguyên được gắn lúc chạy

## Mục tiêu học tập

Trong một đoạn cinematic bằng **Unity Timeline**, người thiết kế có thể ghi animation cho nhân vật, chèn âm thanh, kích hoạt hiệu ứng và gửi Signal ngay trên cửa sổ Timeline. Nhưng trong game thật, **Player thường chỉ được Instantiate khi vào scene**, một NPC có thể đến từ object pool, và hiệu ứng có thể được nạp bất đồng bộ. Khi đó, Timeline Asset không thể biết trước các **GameObject instance** sẽ tồn tại lúc chạy.

Bài học thuộc chương **Timeline và điện ảnh** của module **GAME_UNITY**: phát triển và phát hành trò chơi Unity với scene, GameObject/prefab, C# và `MonoBehaviour`, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

1. Phân biệt **Timeline Asset**, **PlayableDirector**, **track binding** và **tham chiếu nằm trong clip**.
2. Gắn `Animator`, `AudioSource`, `SignalReceiver` và GameObject mới tạo vào đúng track khi chạy.
3. Dùng `SetGenericBinding`, `SetReferenceValue` và hiểu khi nào cần `RebindPlayableGraphOutputs` hoặc `RebuildGraph`.
4. Chủ động phối hợp spawn/despawn, respawn, object pooling, scene unload và tải asset bất đồng bộ.
5. Tránh Timeline điều khiển nhầm Player cũ, mất binding, lỗi camera/audio hoặc tài nguyên không được giải phóng khi Skip cutscene.
6. Lập bài kiểm thử trước khi đưa cinematic vào bản build trên thiết bị đích.

**Nguyên tắc:** Timeline mô tả *diễn biến theo thời gian*; một bộ điều phối ở runtime quyết định *đối tượng thực tế nào tham gia* và *ai chịu trách nhiệm dọn chúng*.

---

## 1. Timeline Asset không phải là bản sao của scene

Một Timeline thường gồm hai phần có vòng đời khác nhau:

| Thành phần | Chứa gì? | Nơi lưu và sở hữu |
| --- | --- | --- |
| **Timeline Asset** (`TimelineAsset`) | Danh sách track, clip, keyframe, thời lượng, marker và một số tham chiếu asset. | Asset trong Project, có thể dùng lại nhiều lần. |
| **Timeline instance** | Một `PlayableDirector` với bindings tới các đối tượng cụ thể trong scene/runtime. | GameObject chứa PlayableDirector và scene/service sở hữu nó. |
| **Track binding** | Đối tượng được Animation/Audio/Activation/Signal Track điều khiển hoặc thông báo. | Lưu trên `PlayableDirector`, không phải cố định một instance trong Timeline Asset. |
| **ExposedReference** | Khóa tham chiếu scene object nằm bên trong một clip/playable asset. | Được `PlayableDirector` resolve trong ngữ cảnh riêng của nó. |

Ví dụ cùng asset `VictoryTimeline.playable` được dùng bởi hai PlayableDirector: Director A bind Animation Track với `Player_A.Animator`; Director B bind chính track đó với `Player_B.Animator`. Hai director dùng **cùng dữ liệu clip** nhưng có **binding riêng**. Nếu sửa một animation clip trong asset dùng chung thì các instance có thể cùng bị ảnh hưởng; nếu chỉ đổi binding của A thì không có nghĩa B cũng đổi.

~~~mermaid
flowchart TD
    TL["VictoryTimeline<br/>TimelineAsset dùng chung"]
    TL --> D1["Director A<br/>scene Forest"]
    TL --> D2["Director B<br/>scene Arena"]
    D1 --> A["Animator của Player_A"]
    D2 --> B["Animator của Player_B"]
    D1 --> S1["AudioSource Forest"]
    D2 --> S2["AudioSource Arena"]
~~~

Nguồn: [Timeline assets and instances — Timeline 1.8.4](https://docs.unity.cn/Packages/com.unity.timeline%401.8/manual/tl-overview.html).

### Những gì thường được bind

| Track | Đối tượng cần bind trong trường hợp thông thường |
| --- | --- |
| **Animation Track** | Component `Animator` của nhân vật hoặc props. |
| **Audio Track** | Component `AudioSource` nhận âm thanh của track. |
| **Activation Track** | `GameObject` được bật/tắt theo clip. |
| **Signal Track** | `SignalReceiver` nhận marker, với phản ứng đã được cấu hình. |
| **Control Track** | Thường **không** dùng một generic track binding giống Animation Track; **Control clip** có trường Source Game Object / Parent Object hoặc Prefab riêng. |

Mỗi loại track có yêu cầu cụ thể. Không truyền đại một `GameObject` cho track đang cần `AudioSource` chỉ vì GameObject đó có chứa AudioSource.

## 2. Chuẩn bị Timeline để bind nhân vật lúc chạy

Giả sử đoạn cinematic chiến thắng có Player làm động tác ăn mừng, phát một câu thoại và gửi một Signal.

1. Cài **Timeline** package phù hợp với Unity Editor. Mở **Window > Sequencing > Timeline**.
2. Tạo GameObject `VictoryDirector` trong scene, gắn `PlayableDirector` và tạo hoặc kéo vào asset `VictoryTimeline`.
3. Tạo **Animation Track** đặt tên chính xác `ActorAnimation`, thêm clip ăn mừng đã phù hợp với rig/Animator của Player.
4. Tạo **Audio Track** tên `Voice`, đặt AudioClip thoại. Nguồn phát thực sẽ là `AudioSource` được cung cấp khi cutscene chạy.
5. Nếu cần Signal, tạo **Signal Track** tên `SceneSignals` và cấu hình `SignalReceiver` ở object nhận thích hợp.
6. Tắt **Play On Awake** của PlayableDirector vì nhân vật có thể chưa được tạo vào thời điểm Awake.
7. Để binding của các track cần runtime actor ở trạng thái chưa gán; game sẽ bind **sau khi Instantiate/Resolve instance** và **trước khi Play**.

Cấu trúc minh họa:

~~~text
Forest
├── VictoryDirector
│   ├── PlayableDirector
│   └── RuntimeTimelineBinder
├── SpawnPoint
├── CutsceneAudio (AudioSource)
├── SceneEvents (SignalReceiver)
└── Player(Clone)        ← chỉ có sau khi spawner tạo
    ├── Animator
    ├── Rigidbody2D / Collider2D
    └── PlayerController
~~~

Trong cửa sổ Timeline, **track name dùng làm khóa tra cứu ở ví dụ C# dưới đây**. Giữ tên duy nhất và đúng chính tả; nếu nghệ sĩ đổi tên track, code phải được cập nhật hoặc thay bằng cách tham chiếu track có cấu trúc chặt chẽ hơn.

**Quan trọng:** Một Animation Track điều khiển nhân vật có thể ghi keyframe Transform tại vị trí tuyệt đối từ lúc tác giả làm clip. Khi bind sang prefab spawn ở vị trí khác, actor có nguy cơ nhảy về vị trí đã ghi. Hãy kiểm tra **track offsets, root motion, animation clip và gốc rig** theo quy trình của game; runtime binding chỉ giải quyết *đối tượng nào được điều khiển*, không tự chuẩn hóa tất cả tọa độ animation.

---

## 3. SetGenericBinding: gắn output track với đối tượng runtime

API cơ bản:

~~~csharp
director.SetGenericBinding(trackAsset, sceneObject);
~~~

`trackAsset` là **key** biểu diễn nguồn binding của Timeline, còn `sceneObject` phải thuộc kiểu target mà track yêu cầu. Có thể dùng `director.GetGenericBinding(trackAsset)` để kiểm tra giá trị hiện tại, `ClearGenericBinding` để xóa binding khi dọn scene. Trong đồ thị đã được xây, `RebindPlayableGraphOutputs` có thể làm mới thông tin output khi component nhận đã được thêm/xóa; **không cần rebuild cả graph vô điều kiện**.

### 3.1. Ví dụ đầy đủ: bind Actor Animator và AudioSource

Tạo `RuntimeTimelineBinder.cs`:

~~~csharp
using System;
using UnityEngine;
using UnityEngine.Playables;
using UnityEngine.Timeline;

public sealed class RuntimeTimelineBinder : MonoBehaviour
{
    [SerializeField] private PlayableDirector director;
    [SerializeField] private TimelineAsset timeline;

    [Header("Tên output track duy nhất trong Timeline")]
    [SerializeField] private string actorTrackName = "ActorAnimation";
    [SerializeField] private string audioTrackName = "Voice";

    private TrackAsset actorTrack;
    private TrackAsset audioTrack;

    private void Awake()
    {
        if (director != null)
            director.playOnAwake = false;
    }

    // Trả false nếu thiếu hoặc trùng tên track, hoặc sai kiểu output.
    private bool TryFindTrack(
        string trackName, Type targetType, out TrackAsset result)
    {
        result = null;
        int matches = 0;

        foreach (TrackAsset track in timeline.GetOutputTracks())
        {
            if (track.name != trackName)
                continue;

            matches++;
            result = track;
        }

        if (matches != 1)
        {
            Debug.LogError(
                $"Track '{trackName}': có {matches} kết quả; cần 1.",
                this);
            result = null;
            return false;
        }

        bool targetCompatible = false;

        foreach (PlayableBinding output in result.outputs)
        {
            Type required = output.outputTargetType;

            if (required != null &&
                required.IsAssignableFrom(targetType))
            {
                targetCompatible = true;
                break;
            }
        }

        if (!targetCompatible)
        {
            Debug.LogError(
                $"Track '{trackName}' không nhận {targetType.Name}.",
                this);
            result = null;
            return false;
        }

        return true;
    }

    public bool PlayFor(Animator actor, AudioSource voice)
    {
        if (director == null || timeline == null ||
            actor == null || voice == null)
        {
            Debug.LogError(
                "Thiếu Director, Timeline, Animator hoặc AudioSource.",
                this);
            return false;
        }

        // Kiểm tra trước khi thay đổi các binding đang có.
        if (!TryFindTrack(
                actorTrackName, typeof(Animator), out TrackAsset nextActor))
            return false;

        if (!TryFindTrack(
                audioTrackName, typeof(AudioSource), out TrackAsset nextAudio))
            return false;

        StopAndClear(); // Không giữ graph/binding phiên cũ.

        actorTrack = nextActor;
        audioTrack = nextAudio;

        director.playOnAwake = false;
        director.playableAsset = timeline;

        director.SetGenericBinding(actorTrack, actor);
        director.SetGenericBinding(audioTrack, voice);

        director.time = 0;
        director.Play();
        return true;
    }

    public void StopAndClear()
    {
        if (director == null)
            return;

        director.Stop();

        if (actorTrack != null)
            director.ClearGenericBinding(actorTrack);

        if (audioTrack != null)
            director.ClearGenericBinding(audioTrack);

        actorTrack = null;
        audioTrack = null;
    }

    private void OnDisable()
    {
        StopAndClear();
    }

    private void OnDestroy()
    {
        StopAndClear();
    }
}
~~~

Đoạn code dùng `TimelineAsset.GetOutputTracks()` để tìm track theo **tên duy nhất**, rồi kiểm tra `PlayableBinding.outputTargetType`. Đây là bước xác thực quan trọng trước khi bind: một track `Voice` sai kiểu hoặc bị đổi tên phải báo cấu hình lỗi thay vì phát cutscene với output rỗng.

**Quy tắc gọi:**

- Đợi `Player` và các component thực sự được tạo; truyền `Animator` của instance đang sống và `AudioSource` cần phát thoại.
- `PlayFor` có thể được gọi lại với actor mới: bản demo dừng Timeline cũ và tạo binding mới.
- Khi người chơi Skip, scene chuẩn bị unload hoặc actor được trả về pool, **gọi `StopAndClear()` trước khi Destroy/despawn**.
- `StopAndClear()` không được phép hủy Player trong phương thức binding: Player thuộc **Spawner/Gameplay owner**, không thuộc TimelineBinder.
- Nếu Timeline **tự kết thúc**, owner của cutscene vẫn cần thực hiện cleanup; có thể đăng ký `PlayableDirector.stopped` để chuyển state và gọi `StopAndClear` từ logic điều phối, nhưng phải đề phòng callback của **lệnh Stop chủ động** để không thực thi cùng cleanup hai lần.

Trong một dự án dài hạn, tên track là cấu hình cần bảo vệ khi đổi tên. Có thể lưu một mapping track ID hoặc tham chiếu được quản lý trong công cụ authoring; không tìm track bằng tên mỗi frame.

### 3.2. Tham chiếu thực tế khi actor được spawn

Ví dụ **đoạn gọi**, đặt trong hệ thống đã sở hữu Player instance:

~~~csharp
// Gọi sau khi actor prefab được Instantiate thành công.
Animator animator =
    spawnedPlayer.GetComponentInChildren<Animator>(true);

if (animator == null ||
    cutsceneVoice == null ||
    !binder.PlayFor(animator, cutsceneVoice))
{
    Debug.LogError("Không thể bắt đầu cutscene.");
    // Đảm bảo dừng/bỏ cinematic và quay về gameplay hợp lệ.
}
~~~

`spawnedPlayer` là **GameObject instance**, không phải prefab asset. `binder` là `RuntimeTimelineBinder` gắn trong scene; `cutsceneVoice` là AudioSource scene/prefab đã được tạo. Đây là đoạn nối vào hệ thống Spawn của bạn, không phải class độc lập.

Nếu actor thay đổi giữa chừng vì **respawn**, quy trình an toàn là **Stop → Clear old bindings → Resolve new actor → Bind → Play/Resume theo thiết kế**. Nếu muốn tiếp tục tại thời gian cũ, phải chủ động lưu/đặt `director.time` và kiểm thử graph/animation state; mẫu demo luôn phát lại từ đầu.

## 4. SetReferenceValue: gắn object nằm trong một clip

`SetGenericBinding` áp dụng cho **output track**, không tự thay thế mọi reference bên trong clip. Ví dụ **Control clip** có trường **Source Game Object** dùng `ExposedReference<GameObject>`. Khi object nguồn được tạo lúc chạy, cần gán giá trị cho **exposed name** mà clip đang dùng:

~~~csharp
using UnityEngine;
using UnityEngine.Playables;
using UnityEngine.Timeline;

public static class RuntimeControlClipBinding
{
    public static bool Bind(
        PlayableDirector director, TimelineClip clip,
        GameObject runtimeSource)
    {
        if (director == null || clip == null || runtimeSource == null)
            return false;

        ControlPlayableAsset control =
            clip.asset as ControlPlayableAsset;
        if (control == null)
            return false;

        director.SetReferenceValue(
            control.sourceGameObject.exposedName, runtimeSource);
        return true;
    }

    public static void Clear(PlayableDirector director, TimelineClip clip)
    {
        if (director == null || clip == null)
            return;

        ControlPlayableAsset control =
            clip.asset as ControlPlayableAsset;
        if (control != null)
            director.ClearReferenceValue(
                control.sourceGameObject.exposedName);
    }
}
~~~

Ở đây `clip` là `TimelineClip` lấy từ `TrackAsset.GetClips()` hoặc công cụ authoring của game, **không** phải GameObject. `control.sourceGameObject.exposedName` là **khóa ExposedReference**, không phải tên tùy ý lấy từ object. Người thiết kế phải cấu hình Source Game Object dạng exposed reference hợp lệ trong Control clip; nếu không có khóa hợp lệ, lời gọi không có tham chiếu phù hợp để resolve. Gọi `Bind` trước khi graph chạy và `Clear` sau khi dừng để bỏ reference của object scene cũ.

**Phân biệt hai cách:** 

| Tình huống | API chính |
| --- | --- |
| Animation/Audio/Activation/Signal **track output** cần nhân vật/âm thanh/receiver runtime | `SetGenericBinding(trackAsset, target)` |
| **Một Control clip** hoặc custom PlayableAsset chứa `ExposedReference<T>` | `SetReferenceValue(exposedName, target)` |
| Muốn xem binding output hiện tại | `GetGenericBinding(trackAsset)` |
| Muốn giải phóng binding sau khi dừng | `ClearGenericBinding` hoặc `ClearReferenceValue` tương ứng |
| Output graph đã tạo nhưng component receiver thay đổi | `RebindPlayableGraphOutputs()` khi trường hợp đó yêu cầu |
| Thay cấu trúc graph/playable và cần tái tạo | `RebuildGraph()`, có chi phí và có thể làm gián đoạn trạng thái phát |

Nếu một custom playable giải quyết `ExposedReference` khi **tạo graph**, việc chỉ gọi SetReferenceValue lúc graph đã chạy có thể chưa làm custom behaviour lấy lại reference mới. Bind **trước khi Play**, hoặc rebuild/reinitialize graph có chủ đích sau khi dừng. Không đưa `RebuildGraph()` vào `Update` chỉ vì reference bị đổi.

Nguồn chính thức: [SetGenericBinding](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playables/playabledirector/setgenericbinding), [SetReferenceValue](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playables/playabledirector/setreferencevalue), [RebindPlayableGraphOutputs](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playables/playabledirector/rebindplayablegraphoutputs).

## 5. Control Track và prefab: xác định ai tạo và ai dọn

Control Track có hai cách sử dụng cần phân biệt rõ:

**Cách A — Timeline quản lý prefab:**

- Người thiết kế chọn **Prefab** trong Control clip.
- Trong lúc phát Timeline, hệ thống có thể instantiate prefab như con của **Parent Object**, bật nó trong khoảng Control clip và tắt khi clip kết thúc, tùy cấu hình.
- Kiểm tra vòng đời prefab khi Timeline bị Stop/Skip hoặc graph bị dựng lại; **không tự ý Destroy một object do Timeline quản lý** trong khi graph vẫn sử dụng.

**Cách B — Gameplay/Spawner quản lý object:**

- Gameplay tạo nhân vật hoặc VFX, giữ handle/pool ownership.
- Timeline nhận object runtime qua track binding hoặc ExposedReference.
- Khi kết thúc, gameplay thực hiện cleanup đúng API của hệ thống tạo; Timeline chỉ dừng và gỡ tham chiếu.

| Câu hỏi | Timeline tạo prefab | Gameplay tạo prefab |
| --- | --- | --- |
| Ai quyết định instance nào xuất hiện? | Control clip. | Spawner/factory của game. |
| Có thể dùng Player hiện tại đã có state gameplay? | Thường không phù hợp nếu tạo một bản sao mới. | Có: bind Player instance đang sống. |
| Ai chịu trách nhiệm vòng đời/cleanup? | Runtime Control Track + graph, theo hành vi package. | Spawner, pool hoặc asset manager. |
| Phù hợp | Hiệu ứng/cảnh phụ hoàn toàn phục vụ cinematic. | Player, NPC có AI/HP, asset dùng tiếp sau cinematic. |

**Activation Track** có cấu hình **Post-playback state** như Revert, Active, Inactive hoặc Leave As Is. Nếu track vô tình bind object chứa `PlayableDirector` hoặc vô hiệu hóa Player đang chạy logic gameplay, cinematic có thể tự tắt giữa chừng hoặc làm gameplay không nhận input. Cần thử **Stop**, **kết thúc bình thường** và **Skip** riêng, không mặc định chúng luôn khôi phục trạng thái như nhau.

Nguồn: [Control clip properties — Timeline 1.8.4](https://docs.unity.cn/Packages/com.unity.timeline%401.8/manual/insp-clip-control.html), [Activation track properties](https://docs.unity.cn/Packages/com.unity.timeline%401.8/manual/insp-trk-act.html).

## 6. Tài nguyên runtime: nạp, sở hữu, giải phóng

Khi cinematic cần một NPC, AudioClip, prefab VFX hoặc Timeline Asset tải lúc chạy, hãy xác định **owner** cho từng tài nguyên:

~~~mermaid
flowchart TD
    Request["Bắt đầu cutscene"] --> Load["Nạp prefab/audio/asset"]
    Load --> Valid{"Scene/owner còn cần?"}
    Valid -- Không --> Release["Release handle / bỏ kết quả trễ"]
    Valid -- Có --> Spawn["Instantiate hoặc lấy từ pool"]
    Spawn --> Bind["SetGenericBinding / SetReferenceValue"]
    Bind --> Play["PlayableDirector.Play"]
    Play --> End["Kết thúc / Skip / rời scene"]
    End --> Stop["Stop + clear binding"]
    Stop --> Cleanup["Unbind gameplay, despawn, release"]
~~~

### Quy trình nên thực hiện

1. **Chuẩn bị trước khi Play:** nạp các asset cần thiết; nếu có khả năng load trễ, dùng state `Preparing` và không bật `Play On Awake`.
2. **Resolve instance mới nhất:** actor có thể respawn trong khi load; ngay trước Bind phải xác nhận actor còn sống, đúng scene và đúng thế hệ request.
3. **Binding:** truyền đúng component (`Animator`/`AudioSource`) hoặc `GameObject` theo yêu cầu; kiểm tra kết quả ngay nếu config quan trọng.
4. **Playback:** tránh vừa Timeline điều khiển Transform/Animator vừa PlayerController/AI ghi cùng thuộc tính không có quy tắc ưu tiên.
5. **Kết thúc hoặc bị hủy:** dừng director, clear binding và mọi exposed reference do cutscene sở hữu; trả quyền điều khiển cho PlayerController/AI.
6. **Release:** nếu code tự Instantiate/Addressables load, release/destroy theo đúng API quản lý và thứ tự vòng đời; tránh giải phóng asset khi director vẫn dùng nó.

**Quan trọng với Addressables:** cancel một `Task` chờ tải asset **không đồng nghĩa operation bên dưới đã hoàn tất hoặc đã giải phóng handle**. Nếu kết quả tải đến muộn sau scene unload, đừng Instantiate object vào scene mới; giải phóng handle theo quy tắc Addressables đang dùng. Đừng trộn `Destroy(instance)` và `Addressables.ReleaseInstance(instance)` một cách tùy tiện: cách giải phóng phụ thuộc **API đã dùng để tạo instance**.

### Tính đúng của asset dùng chung

Một Timeline Asset có thể được sử dụng bởi nhiều director. Tránh sửa trực tiếp các clip/track của asset để thay runtime actor của một scene vì như vậy có thể ảnh hưởng **mọi instance** và dữ liệu authoring. Hãy đổi **binding trên director cụ thể**; nếu thật sự phải chỉnh cấu trúc timeline theo từng lượt chơi, tạo bản asset runtime riêng bằng workflow có kiểm soát và quản lý vòng đời của nó.

## 7. Phối hợp nhân vật, Animator, camera và Signal

Cinematic được bind đúng chưa chắc gameplay đã đúng. Trước khi Play, phân định ai điều khiển từng subsystem:

| Hệ thống | Điều cần kiểm soát |
| --- | --- |
| **Player input/AI** | Khóa hành động gameplay nếu Timeline điều khiển cùng nhân vật; mở lại khi kết thúc/Skip. |
| **Animator/Animation Track** | Rig và clip tương thích, root motion/track offsets hợp lý, state Animator sau khi phát được xác định. |
| **Rigidbody/Collider** | Không để Timeline vừa dịch Transform vừa code physics áp lực vô kiểm soát; lựa chọn kinematic/đóng băng/animation rig tùy game. |
| **Camera/Cinemachine** | Camera theo target runtime đúng; nếu Player bị thay bằng clone mới, bind lại. Xác định snap/blend/cut. |
| **AudioSource/AudioClip** | Bind đúng nguồn phát, quản lý volume/mixer, không nhân đôi tiếng khi phát lại. |
| **SignalReceiver** | Có receiver và reaction hợp lệ; callback gameplay có guard để không thực hiện giao dịch hai lần do Evaluate/Seek/replay. |
| **VFX/Particles** | Kiểm tra world/local space và reset/cleanup khi Skip hoặc scene unload. |

### Signal Track: đừng nhầm với game-state save

Signal emitter có thể thông báo mốc “mở cổng”, “phát hiệu ứng” hoặc “bật UI”. Để nhận, một `SignalReceiver` phải được bind và cấu hình reaction theo Signal Asset. Signal là **sự kiện thời điểm**, không phải cơ chế lưu vĩnh viễn trạng thái nhiệm vụ.

Nếu marker thay đổi tiến độ gameplay (tặng vật phẩm, hoàn thành quest), hãy có **guard/idempotency** hoặc một service xác thực trạng thái, bởi việc replay cutscene, seek Timeline hoặc phát lại có thể kích hoạt cùng logic một lần nữa tùy thiết lập Signal/notification. Không cho phép tín hiệu nghệ thuật vô tình cộng tiền hai lần.

### Thứ tự lifecycle

Một sơ đồ điều phối nên là:

~~~text
Gameplay đang chạy
    → yêu cầu cinematic
    → khóa input (nếu cần)
    → nạp asset và resolve Actor hiện tại
    → bind các track và clip reference
    → camera/collider/Animator chuyển sang cinematic mode
    → Play
    → kết thúc bình thường hoặc Skip
    → Stop, unbind, cleanup
    → chuyển quyền về gameplay, mở input
~~~

Nếu Player chết/respawn hoặc scene bị unload giữa chừng, **không tiếp tục phát** với reference cũ. Gắn hủy theo vòng đời của scene/actor, và kiểm tra request generation khi thao tác bất đồng bộ trở lại.

## 8. Play, Pause, Stop, Evaluate: kiểm tra theo mục đích

| API / thao tác | Ý nghĩa khi vận hành |
| --- | --- |
| `PlayableDirector.Play()` | Bắt đầu/điều khiển playback của Playable Asset đã có; chỉ sau khi bindings sẵn sàng. |
| `Pause()` | Tạm dừng playback, vẫn giữ graph để có thể tiếp tục. |
| `Resume()` | Tiếp tục playback đang Pause theo API hỗ trợ. |
| `Stop()` | Dừng và giải phóng graph của director; dùng khi cutscene thực sự kết thúc/hủy. |
| `time` + `Evaluate()` | Đặt mốc thời gian và đánh giá trạng thái tại mốc đó; có thể tác động animation/activation/notification tùy track. |
| `RebindPlayableGraphOutputs()` | Làm mới output bindings khi receiver component được thêm/xóa, không tái tạo toàn bộ graph. |
| `RebuildGraph()` | Tạo lại graph khi cấu trúc/cached reference cần được tái tạo, có chi phí. |

Không dùng `Pause()` như cách “dọn sạch” tài nguyên. Một director bị Pause có thể còn giữ graph và reference. Ngược lại, gọi `Stop()` rồi ngay lập tức `Play()` nhiều lần trong mỗi frame gây chi phí và có thể làm clip không tiến triển đúng.

**Lưu ý khi kết thúc:** PlayableDirector cung cấp event `played`, `paused`, `stopped`. Nếu đăng ký `stopped` để mở khóa input hoặc release actor, hãy đăng ký/hủy đối xứng, có **cờ cleanup** để phân biệt kết thúc tự nhiên với Stop do user Skip. Đừng giả định callback `stopped` chỉ phát khi Timeline chạy hết.

Nguồn: [PlayableDirector — Unity 6](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playables/playabledirector).

## 9. Bảng lỗi thường gặp

| Triệu chứng | Nguyên nhân khả dĩ | Cách xác minh |
| --- | --- | --- |
| Animation Track không chạy trên Player mới | Binding còn Animator của prefab/instance cũ hoặc sai kiểu. | `GetGenericBinding`; kiểm tra actor instance trong Hierarchy. |
| Timeline chạy trước khi Player xuất hiện | `Play On Awake` bật hoặc loading/spawn trễ. | Tắt Play On Awake; kiểm tra mốc Spawned → Bound → Play. |
| Audio Track không phát | Bind nhầm GameObject thay vì AudioSource, thiếu clip hoặc mixer sai. | Kiểm tra output target type, AudioSource và clip. |
| Signal không đến gameplay | Chưa có SignalReceiver/reaction hoặc track binding sai. | Kiểm tra receiver và marker/Reaction trong Inspector. |
| Control clip không điều khiển VFX runtime | Chỉ gọi SetGenericBinding, chưa gán ExposedReference của clip. | Kiểm tra `sourceGameObject.exposedName` và `SetReferenceValue`. |
| Nhân vật teleport khi cinematic bắt đầu | Clip ghi Transform tuyệt đối hoặc root motion/offset không đúng. | Kiểm tra Animation Track offsets và gốc rig. |
| Actor bị khóa sau khi Skip | Code chỉ unlock trong lộ trình kết thúc bình thường. | Dùng một nhánh cleanup thống nhất; kiểm tra Stop/Skip. |
| Có hai Player/AudioListener | Gameplay spawn một clone, Control Track lại spawn clone khác. | Xác định owner của instance và cách Control clip tạo Prefab. |
| Graph còn giữ reference từ scene đã unload | Persistent director không Stop/Clear bindings. | Kiểm tra lifecycle, scene unload và active references. |
| Mở lại cinematic không chạy clip mới | Graph chứa reference được resolve trước đó. | Bind trước Play, khi cần tái tạo graph hoặc rebind outputs có chủ đích. |
| Sau nhiều lần play FPS giảm | Instantiate/Destroy liên tục, graph rebuild, handle hoặc callback còn sống. | Profiler, Memory Profiler, đếm instance/handle/subscription. |

## 10. Quy trình kiểm thử trên scene và thiết bị đích

### Ma trận kiểm thử tối thiểu

| Mã | Thao tác | Kết quả PASS |
| --- | --- | --- |
| B01 | Bắt đầu cinematic sau khi Player prefab được spawn. | ActorAnimation bind đúng Animator, Voice bind đúng AudioSource. |
| B02 | Tạo hai Player lần lượt rồi phát cùng Timeline. | Lần hai điều khiển **instance mới**, không anim Player cũ. |
| B03 | Không có Animator/AudioSource. | Báo cấu hình thiếu, không Play một timeline nửa vời. |
| B04 | Đổi tên hoặc tạo hai track `ActorAnimation`. | Validate và báo lỗi rõ thay vì bind nhầm. |
| B05 | Control clip dùng object VFX runtime. | `SetReferenceValue` đúng exposed name, hiệu ứng chạy đúng object. |
| B06 | Timeline Asset dùng bởi hai director. | Binding của A không đổi binding của B. |
| L01 | Nhấn Skip giữa cinematic. | Stop/Clear, input phục hồi, object/asset do owner quản lý được cleanup. |
| L02 | Scene unload lúc asset đang tải. | Không spawn object vào scene mới, handle không bị rò rỉ. |
| L03 | Actor bị despawn/respawn trong cinematic. | Không điều khiển reference cũ; có chính sách hủy hoặc rebind. |
| L04 | Bật/tắt scene cinematic 5 lần. | Không tăng số listener, clone/AudioListener hoặc graph bị giữ. |
| V01 | Timeline có Activation Track và Control Track tạo prefab. | Post-playback và quyền sở hữu prefab đúng khi Stop/Skip. |
| V02 | Signal kích hoạt logic gameplay, replay/seek cutscene. | Không thưởng vật phẩm, cộng tiền hay chuyển quest lặp. |
| P01 | Chạy trên thiết bị đích hoặc build cấu hình thấp. | Không có spike CPU/GC hoặc tải asset gây giật vượt ngân sách. |

### Quan sát và đo

Ghi log theo **mốc** thay vì mỗi frame:

~~~text
[Cutscene] Request scene=Forest
[Asset] Ready actor=Player(instance...), voice=...
[Binding] ActorAnimation -> Animator(instance...)
[Binding] Voice -> AudioSource(instance...)
[Cutscene] Play
[Cutscene] Stop reason=Skip/Finished/SceneUnload
[Cleanup] Bindings cleared; borrowed actor kept; owned VFX released
~~~

Các chỉ số có ích:

- **Prepare-to-Play latency:** từ yêu cầu đến khi director thật sự bắt đầu, tách thời gian tải asset và thời gian bind.
- **Số instance và resource handle:** trước/sau một lần, sau nhiều lượt; không để asset/graph cũ tích tụ.
- **Số lần Signal reaction:** chỉ theo quy tắc sản phẩm, không vô tình lặp khi Seek/Replay.
- **Frame time, GC và Audio glitches:** đo bằng Unity Profiler/Development Build; xác minh với bản gần phát hành để tránh overhead logging.
- **Binding correctness:** actor ID debug, scene owner và object type; `GetInstanceID()` chỉ dùng trong phiên chạy, không làm ID save game.

## 11. Bài thực hành: cinematic chiến thắng gắn Player lúc chạy

### Bối cảnh

Game 3D có scene `Arena`. Khi đánh bại boss, game phát Timeline `VictoryTimeline` dài **5 giây** gồm:

- `ActorAnimation`: Animation Track điều khiển `Animator` trên **Player prefab đã spawn**.
- `Voice`: Audio Track phát một AudioClip thoại qua `AudioSource` của scene.
- `SceneSignals`: Signal Track gửi marker ở mốc **2,0 giây** cho `SignalReceiver` kích hoạt hiệu ứng pháo hoa.
- Một Control clip điều khiển `FireworksRoot` được tạo lúc chạy; clip dùng **Source Game Object** (ExposedReference).
- Player có thể được **respawn bằng instance mới** trước khi bắt đầu cutscene.
- Người chơi có thể **Skip** sau 1 giây hoặc chuyển sang `MainMenu` lúc Timeline đang chạy.

Đề bài không cung cấp thông số FPS hay thời gian tải asset thực tế; phải ghi các số đó từ bản build, không tự coi số giả định là phép đo.

### Nhiệm vụ

1. Tạo Timeline Asset và Director, đặt tên đúng ba track. Tắt Play On Awake và cấu hình SignalReceiver có reaction hợp lệ.
2. Tạo `RuntimeTimelineBinder`, từ spawner lấy `Animator` của **instance Player mới nhất**, bind ActorAnimation và Voice **trước khi Play**.
3. Dùng `SetGenericBinding` cho Signal Track với SignalReceiver, hoặc giải thích rõ cách gắn SignalReceiver trong Inspector nếu receiver scene cố định.
4. Với Control clip, xác định `sourceGameObject.exposedName` đã được cấu hình rồi dùng `SetReferenceValue` để gắn `FireworksRoot` runtime.
5. Chạy lần đầu với Player A, respawn thành Player B, chạy lần hai. Kiểm tra animation/target không còn trỏ Player A.
6. Nhấn Skip tại giây 1: Stop, clear binding/exposed reference, trả điều khiển cho Player và cleanup VFX đúng owner.
7. Thử chuyển MainMenu trong lúc load VFX bất đồng bộ, bỏ kết quả trễ và release handle; không instantiate vào MainMenu.
8. Phát lại cinematic hoặc Seek qua mốc Signal; đảm bảo logic gameplay không thưởng/hoàn thành quest nhiều lần ngoài ý muốn.
9. Chạy **5 chu kỳ** Play → Stop/Skip → Play, dùng Hierarchy và Profiler kiểm tra số Player, AudioSource, VFX clone, graph và callback còn lại.
10. Kiểm thử trên build thiết bị đích: ghi thời gian chuẩn bị, frame time và độ trễ âm thanh/hình ảnh nếu có.

### Tự đối chiếu

- Timeline Asset được dùng lại; **binding là riêng của Director**.
- `SetGenericBinding` nhận đúng `Animator`, `AudioSource` hoặc `SignalReceiver` của đối tượng đã tồn tại.
- Tham chiếu **trong Control clip** dùng `SetReferenceValue` với exposed name; không nhầm nó với track output.
- Cùng asset có thể chơi cho Player A rồi Player B, nhưng không được giữ wrapper của Player A đã Destroy.
- Có owner rõ cho actor gameplay, VFX và asset handle; cleanup khi Finished, Skip hoặc scene unload.
- Sau năm chu kỳ, không có clone/listener/handle tích tụ; các chỉ số hiệu năng là kết quả đo thực.
- Nếu Timeline bị Seek/Replay, callback Signal có cơ chế chống lặp cho hành động nghiệp vụ quan trọng.

## 12. Ghi nhớ và tài liệu tham khảo

- **Asset** lưu nội dung cinematic; **PlayableDirector** sở hữu binding của một instance.
- **Track output** dùng `SetGenericBinding`; **ExposedReference trong clip** dùng `SetReferenceValue`.
- Bind nhân vật và tài nguyên **sau khi chúng sẵn sàng, trước khi Play**.
- Phân biệt **Timeline tạo Prefab** với **Gameplay tạo và sở hữu instance**.
- Khi Skip/scene unload/respawn, Stop, Unbind, giải phóng theo owner và không dùng kết quả tải muộn.
- Không tự rebuild graph mỗi frame; đo CPU/GC, kiểm thử Signal, animation root motion và audio.

**Tài liệu chính thức:**

1. [Timeline assets and instances — Timeline 1.8.4](https://docs.unity.cn/Packages/com.unity.timeline%401.8/manual/tl-overview.html).
2. [Playable Director component — Timeline 1.8.4](https://docs.unity.cn/Packages/com.unity.timeline%401.8/manual/playable-director.html).
3. [Track types and track bindings — Timeline 1.8.4](https://docs.unity.cn/Packages/com.unity.timeline%401.8/manual/trk-add.html).
4. [Control clip properties — Timeline 1.8.4](https://docs.unity.cn/Packages/com.unity.timeline%401.8/manual/insp-clip-control.html).
5. [Activation Track post-playback](https://docs.unity.cn/Packages/com.unity.timeline%401.8/manual/insp-trk-act.html).
6. [PlayableDirector — Unity 6 API](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playables/playabledirector).
7. [SetGenericBinding — Unity 6](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playables/playabledirector/setgenericbinding).
8. [SetReferenceValue — Unity 6](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playables/playabledirector/setreferencevalue).
9. [RebindPlayableGraphOutputs — Unity 6](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/playables/playabledirector/rebindplayablegraphoutputs).
10. [TimelineAsset.GetOutputTracks — Timeline API](https://docs.unity.cn/Packages/com.unity.timeline%401.1/api/UnityEngine.Timeline.TimelineAsset.html).

> Ví dụ hướng tới Unity 6 và Timeline package 1.8. Kiểm tra phiên bản Editor/package, kết quả biên dịch và vòng đời asset trên dự án thật. Content QA học thuật chuyên sâu sẽ thực hiện ở STEP 6.
