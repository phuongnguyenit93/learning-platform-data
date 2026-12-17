# Kiểm thử đồng bộ và hành vi khi scene hoặc đối tượng bị gỡ

## 1. Vấn đề: cutscene đúng ở Editor nhưng hỏng khi chuyển scene

Một đoạn điện ảnh trong Unity có thể cùng lúc điều khiển Animator của nhân vật, camera, AudioSource, phụ đề và các sự kiện gameplay. Khi mọi GameObject có mặt, Timeline chạy ổn. Nhưng nếu người chơi nhấn Skip, một scene additive bị dỡ hoặc NPC bị Destroy giữa chừng, nhiều lỗi có thể xuất hiện: âm thanh tiếp tục phát, phụ đề không tắt, camera giữ góc cũ, Player không nhận lại input hoặc Signal cố thao tác trên một đối tượng đã mất.

Nhiệm vụ của bài này không phải chỉ tạo một Timeline đẹp. Ta cần **kiểm thử đồng bộ theo thời gian và quyền sở hữu đối tượng** khi Timeline bị dừng, hoàn tất, bị bỏ qua hoặc mất binding lúc đang chạy. Nội dung thuộc module `GAME_UNITY`: tích hợp Scene, GameObject, Prefab, animation, camera, audio, tài nguyên và kiểm chứng hành vi trong Player build.

Sau bài học, bạn có thể:

1. Phân biệt Timeline asset, `PlayableDirector`, các track và đối tượng được bind trong Scene.
2. Chọn chế độ cập nhật thời gian phù hợp, đo sai lệch giữa hình, tiếng và sự kiện.
3. Xây quy trình cleanup khi cutscene hoàn tất, người chơi Skip, Scene unload hoặc đối tượng đích bị Destroy.
4. Viết một `MonoBehaviour` điều phối phiên Timeline có đăng ký/hủy callback đúng vòng đời.
5. Lập ma trận kiểm thử gồm FPS, Pause, additive scene, đối tượng mất và việc chạy lại Timeline.

**Nguyên tắc xuyên suốt:** Timeline asset mô tả *cần phát gì và khi nào*; `PlayableDirector` quyết định *phát asset đó với những đối tượng nào*; một hệ thống điều phối gameplay chịu trách nhiệm *bắt đầu, kết thúc, Skip, chuyển Scene và khôi phục trạng thái*. Không giao toàn bộ các trách nhiệm này cho một Signal duy nhất.

## 2. Thành phần và phạm vi sống

| Thành phần | Chức năng | Khi Scene bị unload |
| --- | --- | --- |
| `TimelineAsset` (`.playable`) | Lưu các track, clip, marker và thời điểm tương đối | Asset vẫn tồn tại trong Project/build theo cơ chế đóng gói; bản thân nó không phải một nhân vật trong Scene. |
| `PlayableDirector` | Phát/evaluate Timeline, giữ thời gian và các binding | Nếu nằm trong Scene bị dỡ, Component/GameObject cũng bị hủy. Nếu ở scene bền vững, nó có thể tiếp tục tồn tại dù đối tượng được bind đã mất. |
| **Animation Track** | Gửi chuyển động đến Animator/GameObject được bind | Binding runtime có thể trở thành tham chiếu Unity đã bị hủy. |
| **Audio Track** | Điều phối audio clip thông qua AudioSource phù hợp | AudioSource nằm trong Scene bị dỡ cũng có vòng đời riêng; âm thanh do hệ thống ngoài Timeline phát có thể tiếp tục. |
| **Activation Track** | Điều khiển active state của GameObject | Trạng thái sau Stop/End phụ thuộc chế độ clip/track và post-playback state; phải kiểm thử. |
| **Signal Track / SignalReceiver** | Phát marker/notification đến receiver đã bind | Receiver không tồn tại thì không còn nơi thực hiện phản ứng; sự kiện đã phát có thể để lại trạng thái ngoài Timeline. |
| **Camera Track / Cinemachine** | Điều phối shot hoặc blend theo hệ camera đang dùng | Camera/Brain/virtual camera và scene owner phải còn tồn tại; cú blend có thể bị đứt khi target bị hủy. |
| **Gameplay coordinator** | Khóa input, phát cutscene, quyết định Skip, khôi phục trạng thái và handoff | Phải có chính sách rõ nếu coordinator được Destroy hoặc tồn tại xuyên Scene. |

`PlayableDirector` sử dụng một **PlayableGraph** trong quá trình đánh giá. Track binding trỏ đến các đối tượng cụ thể; vì vậy **cùng một Timeline asset** có thể được dùng trong hai Scene khác nhau nếu mỗi `PlayableDirector` bind đúng Animator, AudioSource và receiver ở Scene của mình.

```mermaid
flowchart TD
    Asset[TimelineAsset: IntroTimeline] --> Director[PlayableDirector: CutsceneRoot]
    Director --> Anim[Animation Track → Actor Animator]
    Director --> Audio[Audio Track → Dialogue AudioSource]
    Director --> Camera[Camera Track → Cinemachine/Camera setup]
    Director --> Signals[Signal Track → SignalReceiver]
    Coordinator[CutsceneSession: quyền sở hữu] --> Director
    Coordinator --> Input[Gameplay Input / UI state]
    SceneUnload[Scene transition] --> Coordinator
```

**Dấu hiệu sai kiến trúc:** một Director sống bằng `DontDestroyOnLoad` nhưng track lại trỏ cố định vào Animator của một level sẽ bị unload; hoặc một Signal bên trong Scene bị unload được xem là nguồn sự thật duy nhất để bật lại input trong Scene mới.

## 3. Tạo một cutscene tối thiểu có thể kiểm thử

Giả sử có Scene `GameLevel`, một Scene `CinematicRoom` có thể tải additive và một sequence `IntroTimeline.playable` dài khoảng **8 giây**. Nội dung chỉ là dữ kiện ví dụ để tổ chức phép thử:

| Mốc thời gian tương đối | Track hoặc hành vi | Kết quả mong muốn |
| --- | --- | --- |
| 0,0 s | Animation Track | NPC bắt đầu quay đầu/đi tới điểm hẹn. |
| 0,0–1,0 s | Camera shot/blend | Chuyển khung hình đến NPC êm, không giật. |
| 1,8 s | Signal phụ đề | Hiện câu thoại đầu. |
| 2,0–5,0 s | Audio Track | Phát thoại với thời gian tương ứng câu phụ đề. |
| 4,5–7,5 s | Camera shot/blend khác | Dẫn mắt sang cửa được mở. |
| 5,2 s | Signal hiệu ứng | Chạy VFX mở cửa; không tự thay thế trạng thái gameplay cần lưu. |
| 7,8 s | Signal báo mốc kịch bản | Cập nhật UI/nhật ký nếu mục tiêu còn hợp lệ. |
| Cuối Timeline | Director hoàn tất | Khôi phục điều khiển theo chính sách, bỏ UI điện ảnh, chuyển sang gameplay. |

Tạo trong Editor:

1. Cài/kiểm tra package **Timeline** và, nếu dùng camera track điện ảnh, package **Cinemachine** tương thích phiên bản Unity của dự án.
2. Tạo GameObject `CutsceneRoot` trong `CinematicRoom`, thêm `PlayableDirector`, tạo hoặc gán `IntroTimeline.playable` qua cửa sổ **Timeline**.
3. Thêm Animator cho `Actor`, AudioSource cho thoại, hệ camera và Canvas phụ đề trong Scene. Bind từng track trong Timeline/Inspector đúng đối tượng. Tên menu hoặc track camera có thể khác theo Cinemachine 2/3.
4. Chọn rõ **Wrap Mode** và **Update Method** của Director thay vì dựa vào giá trị Inspector ngẫu nhiên.
5. Bật thử trong Play Mode, xác minh mốc camera, thoại, phụ đề và trạng thái Player trước khi thêm nút Skip.

Để thử lần đầu, nên đặt đối tượng và Director **cùng Scene**. Sau khi đạt, mới thử Director sống ở Scene điều phối riêng và bind target khi additive Scene được nạp.

## 4. Đồng bộ theo thời gian: đang đo đồng hồ nào?

Timeline có nhiều chế độ cập nhật của `PlayableDirector.timeUpdateMode`. Chúng không đồng nghĩa với việc mọi hệ thống hiển thị hoặc phát âm thanh có chung độ trễ.

| `DirectorUpdateMode` | Đặc tính | Khi nên cân nhắc |
| --- | --- | --- |
| `GameTime` | Theo thời gian game, chịu ảnh hưởng của `Time.timeScale` | Cutscene là một phần mô phỏng gameplay thông thường. |
| `UnscaledGameTime` | Theo thời gian chưa scale | Cutscene/UI vẫn tiếp tục khi gameplay dùng `Time.timeScale = 0`. |
| `DSPClock` | Tham chiếu đồng hồ DSP âm thanh của Unity | Sequence yêu cầu bám thời gian audio tốt hơn; vẫn phải kiểm thử frame và trình xuất âm thanh. |
| `Manual` | Chỉ tiến thời gian khi code điều khiển/evaluate | Replay, preview, test tiến từng mốc, hoặc bộ điều phối thời gian riêng. |

**Ví dụ:** nếu mở menu và đặt `Time.timeScale = 0`, một Director dùng `GameTime` có thể không tiến tới mốc hoàn tất, trong khi `UnscaledGameTime` vẫn đi tiếp. Nếu audio được phát ngoài Timeline bằng `AudioSource.PlayOneShot`, âm thanh đó có cơ chế thời gian/vòng đời khác; không tự biến mất chỉ vì `PlayableDirector.Stop()`.

### Play, Pause, Stop, Evaluate và Wrap Mode

- `Play()`: bắt đầu/tiếp tục phát theo trạng thái Director; khi cần phát từ đầu một cách xác định, đặt `director.time = 0` trước lúc Play.
- `Pause()`: tạm dừng Director; khác với dừng cả game hoặc đặt `Time.timeScale = 0`.
- `Resume()`: tiếp tục Director đã pause theo cơ chế Director.
- `Stop()`: dừng Director, có thể gây thay đổi trạng thái các track/đối tượng tùy chế độ giữ pose và cấu hình track.
- `Evaluate()`: đánh giá graph tại thời gian được đặt, hữu ích để xem một mốc trong thử nghiệm; **không** bảo đảm mọi Signal/sự kiện có hiệu ứng như khi phát liên tục qua các frame.
- `extrapolationMode` (`DirectorWrapMode`): thường là `None`, `Hold` hoặc `Loop`. Nếu muốn cutscene có đoạn kết rõ và luồng gameplay nhận sự kiện kết thúc, dùng `None` và kiểm tra hành vi `stopped` trong phiên bản Unity đang dùng. `Hold` giữ trạng thái cuối; `Loop` không có điểm hoàn tất tự nhiên.

Timeline cung cấp thời gian tương đối `director.time` kiểu `double` và `director.duration`. Nếu bạn chỉ nhìn giá trị `time` gần mốc thoại 2,0 giây, chưa thể kết luận âm thanh và hình đã đến mắt/tai người chơi cùng một lúc: còn có frame render, decode, audio buffer, VSync và hiển thị.

### Sai lệch có thể chấp nhận phải được định nghĩa

Một nhóm có thể tự đặt tiêu chí thử nghiệm, ví dụ: phụ đề bắt đầu không muộn hơn **một frame hiển thị** so với thời điểm thoại dự kiến ở điều kiện không có spike, camera blend không nhảy pose, và không mất kết thúc khi Skip. Đây là **tiêu chí nội bộ minh họa**, không phải cam kết độ chính xác sample-level của Timeline.

Với ca cần lip-sync chặt, hãy kiểm tra trên video/ghi âm thiết bị đích hoặc công cụ đo phù hợp, không suy ra thời điểm ra loa chỉ từ `Debug.Log(Time.time)`.

## 5. Quyền sở hữu: ai kết thúc phiên cutscene?

Hãy mô hình hóa một **phiên** điện ảnh có ba trạng thái cơ bản: chưa chạy, đang chạy, đã kết thúc/đã hủy. Một nơi duy nhất quyết định khôi phục input và UI.

```mermaid
stateDiagram-v2
    [*] --> Idle
    Idle --> Playing: Begin
    Playing --> Idle: Director kết thúc tự nhiên
    Playing --> Idle: Skip → Stop
    Playing --> Idle: Disable/Destroy → cleanup
    Playing --> LeavingScene: BeforeSceneUnload → Stop
    LeavingScene --> [*]: Unload
```

Không nên để **một Signal cuối Timeline** là đường duy nhất khôi phục điều khiển: nếu người chơi Skip trước mốc đó hoặc Scene bị unload, Signal không chạy. Tương tự, không có lý do để đăng ký `director.stopped` ở nhiều script cùng thay đổi trạng thái Gameplay nếu không có một chủ sở hữu rõ ràng.

### Ví dụ C#: `SceneCutsceneSession.cs`

Gắn script này lên **cùng GameObject với PlayableDirector**, ở một GameObject không bị tắt khi khóa gameplay. Đây là mẫu cho **một Director và một input component trong cùng phiên Scene**, không phải toàn bộ hệ quản lý cutscene đa Scene.

```csharp
using UnityEngine;
using UnityEngine.Playables;

[RequireComponent(typeof(PlayableDirector))]
public sealed class SceneCutsceneSession : MonoBehaviour
{
    [SerializeField] private Behaviour gameplayInputReader;
    [SerializeField] private GameObject cinematicOverlay;

    private PlayableDirector director;
    private bool running;
    private bool leavingScene;
    private bool inputWasEnabled;
    private bool overlayWasActive;

    private void Awake()
    {
        director = GetComponent<PlayableDirector>();
    }

    private void OnEnable()
    {
        director.stopped += OnDirectorStopped;
    }

    // Loader cấp component từ Scene gameplay sau khi Scene điện ảnh đã nạp.
    // Không thay tham chiếu lúc phiên cutscene đang chạy.
    public void SetGameplayInputReader(Behaviour reader)
    {
        if (!running) gameplayInputReader = reader;
    }

    public void Begin()
    {
        if (!isActiveAndEnabled || running ||
            director.playableAsset == null)
            return;

        leavingScene = false;
        running = true;

        if (gameplayInputReader != null)
        {
            inputWasEnabled = gameplayInputReader.enabled;
            gameplayInputReader.enabled = false;
        }

        if (cinematicOverlay != null)
        {
            overlayWasActive = cinematicOverlay.activeSelf;
            cinematicOverlay.SetActive(true);
        }

        director.time = 0;
        director.Play();
    }

    public void Skip()
    {
        if (!running) return;
        director.Stop();      // Sự kiện stopped gọi Finish().
        Finish();             // Dự phòng, chống phụ thuộc callback.
    }

    // Gọi trước khi một loader có chủ đích dỡ Scene này.
    public void BeforeSceneUnload()
    {
        leavingScene = true;
        if (!running) return;
        director.Stop();
        Finish();
    }

    private void OnDirectorStopped(PlayableDirector source)
    {
        if (source == director) Finish();
    }

    private void Finish()
    {
        if (!running) return;
        running = false;     // Idempotent: cleanup tối đa một lần.

        if (leavingScene) return;

        if (gameplayInputReader != null)
            gameplayInputReader.enabled = inputWasEnabled;

        if (cinematicOverlay != null)
            cinematicOverlay.SetActive(overlayWasActive);
    }

    private void OnDisable()
    {
        director.stopped -= OnDirectorStopped;

        if (!running) return;
        director.Stop();
        Finish();
    }
}
```

**Các điều kiện để ví dụ đúng:**

- Trong `PlayableDirector`, đặt **Wrap Mode = None** nếu muốn xử lý hoàn tất tự nhiên qua `stopped`; `Hold`/`Loop` cần chính sách kết thúc khác. Tắt **Play On Awake** nếu muốn chỉ `Begin()` là nơi bắt đầu.
- `gameplayInputReader` có thể là script đọc input hoặc `PlayerInput` nếu **chính component này** là chủ sở hữu phù hợp để khóa. Không đặt `SceneCutsceneSession` trên cùng GameObject bị tắt theo `gameplayInputReader`.
- Khi đóng cutscene bình thường hoặc Skip, `Finish` khôi phục **trạng thái cũ** của component/UI, không mặc định bật một đối tượng vốn đã bị tắt trước đó.
- `OnDisable` hủy đăng ký rồi Stop nếu phiên còn chạy. Khi Scene unload không báo trước, nó là fallback cleanup; khi transition có chủ đích, **gọi `BeforeSceneUnload` trước** để tránh bật lại input trong lúc chuyển Scene.
- `Finish()` có kiểm tra `running` nên `stopped` và `Skip` cùng gọi cũng không khiến cleanup hai lần.

Đây là mô hình **khôi phục một vài trạng thái UI/input**, không tự khôi phục camera, animation pose, âm thanh phát ngoài Timeline hoặc physics bị thay đổi bởi Signal. Những tài nguyên đó cần chính sách sở hữu tương ứng, nêu ở phần sau. Nếu có nhiều lớp khóa input (Pause, hội thoại, cutscene), thay cờ đơn giản bằng một **input-state manager** có quyền ưu tiên/khóa theo token, để kết thúc một cutscene không bật gameplay trong khi Pause vẫn đang mở.

## 6. Scene unload và Destroy: phân biệt các tình huống

Một cutscene có thể bị mất đối tượng theo nhiều thứ tự khác nhau. Cần xác định *ai sống lâu hơn ai* trước khi viết code.

| Tình huống | Rủi ro | Chính sách hợp lý |
| --- | --- | --- |
| Director và mọi target ở cùng Scene bị dỡ | Script, Animator, AudioSource và UI bị hủy cùng nhau; coroutine/callback đang đợi có thể bị ngắt | Loader gọi `BeforeSceneUnload` rồi unload; không phụ thuộc Signal kết thúc. |
| Director persistent, actor ở Scene additive bị unload | Track binding trỏ đến đối tượng không còn tồn tại | Dừng/clear binding **trước** unload, bind lại sau khi Scene mới load. |
| Director trong Scene bị Destroy trong lúc đang phát | Callback kết thúc có thể không được nơi khác nhận như dự kiến | Sử dụng `OnDisable`/`OnDestroy` phù hợp với chủ sở hữu; cleanup theo đường hủy. |
| Actor được `Destroy` nhưng Director vẫn còn | Animation Track có target mất, Signal có thể không còn receiver | Đừng coi binding còn nguyên là hợp lệ; hủy/đổi target hoặc dừng phiên. |
| Camera hoặc AudioSource bị thay khi scene chuyển | Shot/clip bị mất, hệ camera khác giành quyền điều khiển | Chỉ một owner cho camera/audio; handoff và bỏ binding cũ. |
| Người chơi Skip giữa một clip/marker | Các marker phía sau không được phát | Xác định trạng thái gameplay qua coordinator, không dựa vào signal cuối. |
| Timeline chơi lại sau scene reload | Dễ bị callback đăng ký hai lần, giữ UI/Play On Awake cũ | Gỡ listener đối xứng, reset thời gian và state, bind đúng đối tượng mới. |

### Chuyển Scene additive có chủ đích

Giả sử scene bền vững `GameLevel` chứa bộ chuyển Scene; `CinematicRoom` chứa Director và đối tượng điện ảnh. Bộ chuyển Scene nên gọi:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class CinematicRoomUnloader : MonoBehaviour
{
    [SerializeField] private string cinematicSceneName = "CinematicRoom";

    private SceneCutsceneSession session;
    private bool unloading;

    // Bộ nạp Scene gọi sau khi tìm được session thuộc Scene vừa tải.
    public void RegisterSession(SceneCutsceneSession loadedSession)
    {
        if (!unloading) session = loadedSession;
    }

    public void LeaveRoom()
    {
        if (unloading) return;
        StartCoroutine(UnloadRoutine());
    }

    private IEnumerator UnloadRoutine()
    {
        unloading = true;
        if (session != null) session.BeforeSceneUnload();

        Scene scene = SceneManager.GetSceneByName(cinematicSceneName);
        if (!scene.IsValid() || !scene.isLoaded)
        {
            unloading = false;
            yield break;
        }

        AsyncOperation operation = SceneManager.UnloadSceneAsync(scene);
        if (operation != null) yield return operation;

        session = null; // Không giữ đối tượng của Scene đã unload.
        unloading = false;
        // Gắn lại camera/input của GameLevel qua hệ điều phối riêng nếu cần.
    }
}
```

Đặt `CinematicRoomUnloader` trong **Scene còn sống** khi unload, không đặt coroutine lên GameObject sắp bị hủy. Sau khi load `CinematicRoom`, bộ nạp phải tìm instance `SceneCutsceneSession` mới rồi gọi `RegisterSession`; đồng thời gọi `SetGameplayInputReader` với component input thuộc `GameLevel` nếu input không cùng Scene. **Không dựa vào serialized Inspector reference xuyên hai Scene** để lưu liên kết này. Trong game thật, nếu không tìm thấy session trước lúc unload, cần ghi lỗi và có chính sách dừng tương ứng; fallback `OnDisable` không thay thế bước chuẩn bị trước unload. Cờ `unloading` tránh tạo hai coroutine unload cạnh tranh. `UnloadSceneAsync` không có nghĩa tất cả tài nguyên liên quan tự được giải phóng ngay; việc unload unused assets và quản lý Addressables/AssetBundles có vòng đời riêng.

### Nếu chỉ phát hiện qua `sceneUnloaded` thì sao?

`SceneManager.sceneUnloaded` có thể dùng để ghi log hoặc dọn tham chiếu bền vững, nhưng sự kiện được gọi khi Scene đã unload. Vì vậy, **không dùng nó làm thời điểm chính để gửi lệnh Stop tới Animator/AudioSource thuộc Scene đã mất**. Chặn phát và gỡ binding bằng đường **trước unload**; dùng `sceneUnloaded` để xác nhận/kiểm tra rằng không còn phiên đang hoạt động.

## 7. Binding runtime khi cùng Timeline dùng ở nhiều Scene

Một Timeline asset không nên giữ giả định rằng GameObject có tên `Actor` của Scene trước sẽ tồn tại trong Scene sau. Khi tạo Director runtime hoặc nạp scene additive, bind các target **đã được spawn** trước khi Play.

`PlayableDirector.SetGenericBinding` nhận khóa từ output của Playable Asset và target tương ứng. Mẫu sau tìm output theo `streamName`; tên track phải **duy nhất** trong Timeline của bài:

```csharp
using UnityEngine;
using UnityEngine.Playables;

public static class TimelineBindingUtility
{
    public static bool BindOutput(
        PlayableDirector director,
        string outputName,
        Object target)
    {
        if (director == null || director.playableAsset == null ||
            target == null)
            return false;

        foreach (PlayableBinding output in director.playableAsset.outputs)
        {
            if (output.streamName != outputName ||
                output.sourceObject == null)
                continue;

            director.SetGenericBinding(output.sourceObject, target);
            return director.GetGenericBinding(output.sourceObject) == target;
        }

        return false;
    }
}
```

Ví dụ gọi trên main thread **trước khi `director.Play()`**:

```csharp
// "ActorAnimation" là tên output/track trong Timeline asset.
bool success = TimelineBindingUtility.BindOutput(
    director, "ActorAnimation", actorAnimator);
if (!success)
    Debug.LogError("Không bind được Animator của actor.");
```

Trong script gọi, `director` và `actorAnimator` phải là các biến đã được gán đúng đối tượng hiện tại. Các output khác có kiểu target riêng: Animation Track thường bind Animator, Audio Track bind AudioSource, Signal Track cần receiver phù hợp; **không** đưa Animator vào track yêu cầu AudioSource. Một số track/clip dùng **ExposedReference** thay vì generic binding; khi đó dùng cơ chế `PlayableDirector.SetReferenceValue` với `PropertyName` tương ứng và kiểm tra cách track đó resolve tham chiếu.

Khi thay target **trong lúc Director đang phát**, có thể cần đánh giá lại hoặc `RebuildGraph()` tùy loại track/cấu hình; việc rebuild có chi phí và có thể ảnh hưởng trạng thái phát. Cách ít rủi ro hơn là dừng phiên, clear binding cũ bằng `ClearGenericBinding`, bind target mới, rồi phát lại từ trạng thái được quyết định.

## 8. Signals, phụ đề và âm thanh: đồng bộ sự kiện với trạng thái

Một marker `SignalEmitter` có thể gọi `SignalReceiver` để mở cửa, phát VFX hoặc hiện phụ đề. Nhưng **Signal không phải giao dịch bền vững**: nếu nhảy playhead, Skip, Director mất receiver, hoặc playback lặp, hành vi thực tế còn phụ thuộc cấu hình Signal như **Retroactive** và **Emit Once**.

| Thành phần | Kiểm thử trọng tâm |
| --- | --- |
| Animation Track | Pose ở đúng mốc, không tranh quyền với motor/Animator khác; trạng thái khi Stop/Skip. |
| Audio Track | Thời điểm bắt đầu/kết thúc, AudioSource còn tồn tại, Pause/Stop và audio routing. |
| Signal Receiver | Có binding đúng, callback chỉ chạy số lần dự kiến, không giả định marker được phát khi Skip. |
| Phụ đề UI | Hiện đúng câu theo thoại, ẩn khi Skip/unload, không để câu cũ trên UI của Scene mới. |
| Activation Track | Trạng thái active trước/sau phát theo `Post-playback State`; không phụ thuộc vào việc tới marker cuối. |
| Camera/Cinemachine | Shot và blend liên tục, camera gameplay nhận lại quyền điều khiển; không còn Brain/virtual camera bị bỏ rơi. |

### Tránh để marker cuối giữ trạng thái gameplay

**Dễ lỗi:** Signal ở `7,8 s` gọi `playerInput.enabled = true` và một Signal khác gọi `subtitle.SetActive(false)`. Nếu người chơi Skip ở `3 s`, hai mốc chưa chạy nên Player mất input và phụ đề vẫn hiện.

**Đúng hướng:** các Signal chỉ tạo **hiệu ứng tại thời điểm** (hiển thị câu, phát tiếng động, tạo VFX). Bộ điều phối `SceneCutsceneSession.Finish()` chịu trách nhiệm khôi phục điều khiển và UI khi kết thúc/Skip. Những thay đổi gameplay **bền vững** (mở khóa nhiệm vụ, cho item, chuyển level) nên được thực hiện qua một cơ chế state/quest có kiểm tra điều kiện và chống lặp; không dựa vào việc một marker có thể được bắn lại khi scrub/loop.

### Đồng bộ thoại và phụ đề

Với một câu thoại ở `2,0–5,0 s`, kiểm tra cả:

- **Mở câu:** phụ đề phải xuất hiện khi người chơi bắt đầu nghe được lời thoại, không chỉ khi playhead báo 2,0 s trên Inspector.
- **Đóng câu:** phụ đề không biến mất trước khi lời thoại hoàn tất, trừ khi thiết kế có fade/out rõ.
- **Pause:** nếu dùng GameTime, audio và UI có thật sự pause theo cutscene không? Audio ngoài Director có thể cần gọi Pause trên hệ audio riêng.
- **Skip/scene unload:** audio được phát qua Audio Track và audio phát độc lập có cùng chính sách Stop/Fade không? Nguồn ở Scene mới có bị nhận lời thoại cũ không?

Không xem `DSPClock` là giải pháp duy nhất cho lệch lời thoại. Việc dựng phụ đề bằng UI vẫn xảy ra ở frame; buffer âm thanh, độ trễ thiết bị và scheduling camera cũng cần được đo thực tế.

## 9. Ghi log vòng đời và mốc thời gian

Trong giai đoạn test, một Component nhỏ có thể quan sát các sự kiện Director mà không sửa trạng thái gameplay. Gắn lên GameObject cùng Director:

```csharp
using UnityEngine;
using UnityEngine.Playables;

[RequireComponent(typeof(PlayableDirector))]
public sealed class TimelineLifecycleProbe : MonoBehaviour
{
    private PlayableDirector director;

    private void Awake()
    {
        director = GetComponent<PlayableDirector>();
    }

    private void OnEnable()
    {
        director.played += OnPlayed;
        director.paused += OnPaused;
        director.stopped += OnStopped;
    }

    private void OnDisable()
    {
        director.played -= OnPlayed;
        director.paused -= OnPaused;
        director.stopped -= OnStopped;
    }

    private void OnPlayed(PlayableDirector d) => Log("PLAY", d);
    private void OnPaused(PlayableDirector d) => Log("PAUSE", d);
    private void OnStopped(PlayableDirector d) => Log("STOP", d);

    private void Log(string stage, PlayableDirector d)
    {
        Debug.Log(
            $"[{stage}] frame={Time.frameCount}, " +
            $"timeline={d.time:F3}s, state={d.state}, " +
            $"clock={d.timeUpdateMode}, object={d.name}",
            this);
    }
}
```

Lấy log `frameCount`, `director.time` và Update Method cho biết đường trạng thái Timeline. Nó **không đo thời gian tai người chơi nghe âm thanh** hoặc GPU hiển thị khung hình, nên khi kiểm thử lip-sync cần dữ liệu ngoài log. Khi so Play → Stop → Play, kiểm tra số log có đúng hay bị nhân lên do quên `-=`.

Với cảnh có hàng chục Director/Signal, chỉ bật log chi tiết trong build thử, tránh `Debug.Log` liên tục mỗi frame vì nó có thể tự tạo spike và ảnh hưởng phép đo.

## 10. Ma trận kiểm thử bắt buộc

Để so sánh được, dùng cùng `IntroTimeline`, mốc `0–8 giây` và cùng bộ binding. Chỉ thay một yếu tố mỗi lượt: wrap mode, update clock, FPS, input Skip hoặc hành vi unload/Destroy.

| Ca | Tình huống | Quan sát phải ghi | Kết quả mong đợi |
| --- | --- | --- | --- |
| A | Play từ đầu, Wrap = None | Timeline time, mốc thoại, camera, log `stopped` | Phát đúng thứ tự, kết thúc và khôi phục input/UI một lần. |
| B | Skip ở 3 s khi audio đang phát | Track/audio ngoài Timeline, phụ đề, input | Không chờ marker 7,8 s; UI dọn và gameplay nhận điều khiển theo chính sách. |
| C | Pause Director ở 2,5 s rồi Resume | Playhead, audio, trạng thái camera | Không có sự kiện gameplay lặp bất ngờ; hệ audio độc lập tuân thủ chính sách pause. |
| D | `Time.timeScale = 0` với GameTime | Director time trước/sau | Tiến độ phản ánh clock đã chọn; không kết luận nút Skip tự bị vô hiệu hóa. |
| E | `Time.timeScale = 0` với UnscaledGameTime | Director time, UI | Timeline vẫn tiến nếu thiết kế cho phép; các hệ ngoài Timeline được đồng bộ phù hợp. |
| F | 30/60/120 FPS thực tế | Thời điểm phụ đề/âm thanh, frame time | Chênh lệch trong ngưỡng do nhóm đặt; không lệ thuộc vào số lần `Update`. |
| G | Unload `CinematicRoom` ở 4 s | OnDisable, Stop, actor/AudioSource, UI | Dừng có chủ đích, không NullReference hoặc lệnh tới Scene đã mất. |
| H | Destroy actor khi Director còn sống | Track binding, lỗi Console, phản hồi camera | Hệ thống phát hiện target không còn, hủy/rebind hoặc dừng an toàn. |
| I | Director persistent, unload scene chứa target | Binding sau unload, chạy lại với target mới | Không dùng target cũ; chỉ phát sau khi bind được đối tượng Scene mới. |
| J | Skip rồi Play lại hai lần | Số callback, trạng thái input, audio | Không nhân đôi listener, không kẹt overlay, không tích lũy trạng thái. |
| K | Signal có Emit Once/Retroactive | Phát liên tục, scrub, loop, Skip | Số lần gọi đúng chính sách của Signal; không lặp thưởng/nhiệm vụ. |
| L | Chuyển Camera/AudioSource giữa hai Scene | Shot cuối và handoff camera, audio | Camera gameplay trở lại và audio cũ không tiếp tục trái ý muốn. |
| M | Chạy trên Player build thiết bị đích | FPS, audio sync, memory/GC, unload | Tái hiện hành vi đúng, không có spike vượt ngưỡng hiệu năng dự án. |

**Điều kiện test:** khi Destroy target giữa chừng (ca H), Timeline có thể không tự khôi phục binding hoặc thay actor. Bài kiểm thử phải xác nhận **chính sách của ứng dụng**: nếu actor bắt buộc, cancel cutscene; nếu thay actor được, bind instance mới theo quy trình rõ ràng. Đừng gọi “pass” chỉ vì Unity không báo exception nhưng nhân vật đứng im.

### Quy trình thu thập kết quả

1. Trước Play, ghi `TimelineAsset`, Director Update Method/Wrap Mode, tên Scene, tên từng binding và số lượng listener/signal mong đợi.
2. Đặt `TimelineLifecycleProbe`; trong môi trường test cho phép thêm log tại điểm thực thi Signal và thay đổi input/UI.
3. Quay video Game View hoặc build khi cần so mốc camera/âm thanh/phụ đề; dùng công cụ đo âm thanh-hình ảnh nếu cần độ chính xác cao.
4. Thực hiện một ca, ghi bước tái hiện, log bất thường, ảnh hưởng sau Stop và kết quả mong đợi/thực tế. Reset Scene trước ca tiếp theo.
5. Lặp lại sau khi sửa, đặc biệt chuỗi **Play → Skip → Reload → Play** vì lỗi vòng đời thường chỉ xuất hiện ở lần thứ hai.

## 11. Hiệu năng, streaming và những lỗi khó thấy

Timeline không đồng nghĩa tất cả tài nguyên đã có trong bộ nhớ. Animation Clip, AudioClip, Prefab VFX, camera và Scene có thể được tải bằng reference trực tiếp hoặc qua hệ thống Addressables/AssetBundle của dự án.

| Biểu hiện | Nguồn gốc cần kiểm tra | Cách khoanh vùng |
| --- | --- | --- |
| Frame đầu cutscene giật mạnh | Asset chưa nạp, tạo nhiều GameObject, khởi tạo Animator, shader/VFX | Profiler Timeline/CPU/GPU, xem `Awake`/`OnEnable`, cân nhắc prewarm có kiểm soát. |
| Camera giật giữa hai shot | Hai hệ cùng điều khiển camera, binding Cinemachine sai, target bị Destroy | Chỉ định owner và xem track/bind/transition. |
| Audio đến muộn hoặc phát sau khi Skip | Clip streaming, buffer hoặc AudioSource phát ngoài Timeline không bị Stop | Kiểm tra Audio Profiler và vòng đời từng nguồn phát. |
| Signal chạy hai lần | Đăng ký receiver trùng, Timeline loop hoặc Signal có cấu hình phát lại | Log marker + frame + mã đối tượng; đảm bảo gameplay operation idempotent. |
| Loading additive lâu dù timeline nhỏ | Scene có nhiều collider/mesh/asset, kích hoạt object đồng loạt | Đo thời gian load/kích hoạt trên build và test tài nguyên đích. |
| Unload xong còn memory cao | Asset được giữ bởi Director persistent, pool/manager hoặc handle Addressables | Kiểm tra reference owner, giải phóng handle và Memory Profiler. |
| Cutscene kết thúc nhưng Player không di chuyển | Input bị vô hiệu hóa bởi session cũ hoặc vẫn đang Pause | Xem state manager, `Finish` và chính sách ưu tiên input. |

Theo dõi **frame time, CPU Timeline/Animator, GC allocation, audio, bộ nhớ và thời gian tải Scene** bằng Unity Profiler/Memory Profiler khi cần. Đánh giá trên thiết bị đích, bởi Editor có chi phí và thứ tự khởi tạo khác Player build. Không tối ưu mù bằng cách kéo dài hiệu ứng hoặc thêm `WaitForSeconds` để “chữa” race condition.

## 12. Bài tập thực hành: Skip đúng lúc Scene chuẩn bị bị dỡ

**Tình huống:** Scene `GameLevel` vẫn sống; `CinematicRoom` được nạp additive. Director thuộc `CinematicRoom` đang phát Timeline dài 8 giây. `Actor` và AudioSource thoại thuộc `CinematicRoom`; camera gameplay nằm trong `GameLevel`. Người chơi có thể nhấn Skip ở 3 giây hoặc một nhiệm vụ khác yêu cầu unload `CinematicRoom` ở 4 giây.

### Yêu cầu

1. Vẽ sơ đồ quyền sở hữu Director, Actor, AudioSource, camera và Input; xác định thành phần nào sống sau khi unload.
2. Mô tả đường đi khi Play hết 8 giây, Skip ở 3 giây và unload ở 4 giây. Khi nào cần gọi `Stop()`, khi nào khôi phục input, khi nào bỏ reference tới Actor?
3. Đề xuất cách bind `ActorAnimation` vào Animator mới nếu load lại `CinematicRoom`, không dùng tham chiếu từ instance trước.
4. Kiểm tra khác biệt giữa `GameTime` và `UnscaledGameTime` khi pause với `Time.timeScale = 0`.
5. Viết ít nhất sáu ca thử, trong đó bắt buộc có một ca **Destroy Actor trước khi Signal 7,8 s**, một ca **Skip trong lúc Audio Track phát** và một ca **Play lại sau unload/reload**.

### Tự đối chiếu

- Director, Actor và AudioSource cùng Scene nên bị hủy khi `CinematicRoom` unload; gameplay camera và input thuộc `GameLevel` vẫn sống. Camera phải được giao lại quyền theo chính sách khi chấm dứt phiên.
- Skip ở 3 giây **không đợi Signal cuối**. Bộ điều phối gọi `Stop`, dọn phụ đề/audio ngoài Timeline và khôi phục input khi gameplay vẫn còn; unload ở 4 giây gọi `BeforeSceneUnload` rồi mới `UnloadSceneAsync`, không bật input một cách trung gian nếu đang chuyển trạng thái.
- Khi nạp lại, tìm/nhận instance Animator **mới**, gọi `SetGenericBinding` cho track `ActorAnimation` trước `Play` và xác minh binding; không giữ object Unity đã Destroy.
- `GameTime` chịu ảnh hưởng `timeScale`, trong khi `UnscaledGameTime` vẫn có thể tiến; các nguồn audio độc lập cần chính sách Pause riêng.
- Chuỗi **Play → Skip → Unload → Reload → Play** không được tăng số callback hay để UI/camera/âm thanh từ phiên cũ tồn tại.

## 13. Checklist kết thúc bài

| Câu hỏi kiểm tra | Dấu hiệu đạt |
| --- | --- |
| Có biết Timeline asset và Director/Scene object khác nhau không? | Một asset dùng nhiều Scene nhưng binding được cấp theo instance. |
| Đồng hồ cập nhật có được chọn rõ chưa? | Hiểu ảnh hưởng của GameTime, UnscaledGameTime, DSPClock và Manual. |
| Có một nơi quyết định kết thúc/Skip không? | Cleanup không phụ thuộc Signal cuối và chạy tối đa một lần. |
| Khi Scene unload có dừng trước không? | Director không giữ binding tới target bị hủy; loader có quyền sở hữu rõ. |
| Audio/phụ đề/camera có được dọn không? | Đúng owner xử lý nguồn phát ngoài Timeline, UI và handoff camera. |
| Có kiểm thử sự kiện không đến hoặc lặp lại không? | Signal/receiver và gameplay logic không nhân đôi trạng thái. |
| Có chạy lại sau unload/reload chưa? | Không còn listener trùng, missing binding hoặc input kẹt. |
| Có đo build thật chưa? | Đồng bộ, frame time, audio và vòng đời tài nguyên phù hợp thiết bị đích. |

**Ghi nhớ:** kiểm thử Timeline không chỉ là quan sát sequence phát đúng từ đầu tới cuối. Một cutscene an toàn phải có **đồng hồ phù hợp, track binding đúng instance, cơ chế kết thúc độc lập với Signal và quy trình dọn tài nguyên trước khi Scene hay GameObject biến mất**. Khi các trạng thái Play, Pause, Skip, Stop, Destroy và Unload đều được kiểm thử, Timeline mới thực sự tích hợp bền vững với gameplay, animation, camera và âm thanh của Unity.
