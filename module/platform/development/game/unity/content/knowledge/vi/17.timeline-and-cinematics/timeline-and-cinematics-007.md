# Thiết kế đoạn chuyển cảnh và trình tự giới thiệu màn chơi trong Unity

Khi người chơi bước vào một màn chơi mới, game có thể cần màn hình chuyển cảnh, camera lướt qua bản đồ, nhân vật xuất hiện, một cánh cửa mở, lời thoại hoặc âm thanh vang lên, rồi mới trao quyền điều khiển. Nếu mỗi bước được xử lý bởi một `Coroutine` riêng mà không có người điều phối, game dễ gặp lỗi: cảnh đã tải nhưng màn hình vẫn đen, người chơi di chuyển trong lúc cutscene, camera không trở về gameplay hoặc nút **Bỏ qua** làm mất trạng thái cần thiết.

**Unity Timeline** cùng `PlayableDirector` giúp xây trình tự điện ảnh theo thời gian; **scene-transition controller** chịu trách nhiệm fade, tải scene và chuyển quyền sở hữu; còn **gameplay state** bảo đảm màn chơi ở trạng thái đúng dù intro chạy hết hay bị bỏ qua. Ba trách nhiệm này nên phối hợp nhưng không thay thế lẫn nhau.

Bài thuộc chương **Timeline và điện ảnh** của module **GAME_UNITY**: phát triển, tổ chức và phát hành game Unity với scene, GameObject, prefab, lập trình C#/MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **chuyển scene** (loading/transition) với **trình tự giới thiệu màn chơi** (in-scene intro/cutscene).
2. Sử dụng `TimelineAsset`, `PlayableDirector`, Track, Clip, Binding và Signal để tổ chức một intro.
3. Thiết kế storyboard có thời gian, camera shot, animation, âm thanh và thời điểm trả quyền điều khiển.
4. Quản lý **play, stop, skip, pause, resume** mà không để gameplay bị khóa hoặc trạng thái cuối bị thiếu.
5. Phối hợp Timeline với Cinemachine, Animator, camera gameplay và AudioListener.
6. Dùng `SceneManager.LoadSceneAsync` và fade UI để chuyển scene không chặn game lâu hơn cần thiết.
7. Xử lý lifetime khi unload scene, respawn, tắt GameObject, dùng nhiều scene hay skip liên tục.
8. Kiểm thử trên bản build, nhiều FPS và đo chi phí asset/scene/animation.

## 2. Hai lớp chuyển cảnh cần tách riêng

Cụm từ “chuyển cảnh” trong game có thể chỉ hai thao tác khác nhau:

| Thao tác | Mục tiêu | Công cụ chính |
| --- | --- | --- |
| **Scene transition** | Chuyển từ Main Menu/Level01 sang Level02, che quá trình tải | `SceneManager.LoadSceneAsync`, overlay fade, loading UI, scene lifecycle |
| **Cinematic transition** | Di chuyển giữa các khung hình/camera và hành động ngay trong một scene | Timeline, PlayableDirector, Cinemachine hoặc camera rig |
| **Level introduction** | Giới thiệu địa hình, nhân vật, mục tiêu nhiệm vụ rồi mở gameplay | Timeline + state coordinator + UI/input/camera |
| **Gameplay cutscene** | Tạm ngắt điều khiển để diễn một sự kiện, sau đó tiếp tục | Timeline + Signals + game state |

Một Timeline có thể làm animation fade hoặc điều khiển camera khi mở màn, nhưng **không tự quyết định mọi bước tải scene và khôi phục input**. Ngược lại, `LoadSceneAsync` chỉ tải scene; nó không tạo storyboard hay xác nhận rằng người chơi đã được giới thiệu xong.

~~~mermaid
flowchart TD
    A[Người chơi chọn Level02] --> B[Khóa yêu cầu chuyển scene]
    B --> C[Fade to black]
    C --> D[LoadSceneAsync Level02]
    D --> E[Scene mới: Awake/OnEnable/Start]
    E --> F[Khởi chạy Level Intro]
    F --> G[Shot mở màn / âm thanh / animation]
    G --> H{Chạy hết hay Skip?}
    H --> I[Thiết lập trạng thái gameplay cuối]
    I --> J[Chọn camera gameplay, mở input]
~~~

**Ranh giới sở hữu:** Transition manager sở hữu quá trình **từ scene cũ sang scene mới**. Intro manager trong scene mới sở hữu **từ khi mở màn đến khi game cho phép điều khiển**. Các hệ gameplay sở hữu trạng thái cuối cùng, ví dụ “cửa đã mở”, “quest đã bắt đầu”, “người chơi ở spawn point”.

## 3. Những thành phần của Timeline

Trong Unity, tạo Timeline bằng **Window → Sequencing → Timeline** (tùy phiên bản Editor). Các khái niệm thường gặp:

| Thành phần | Ý nghĩa |
| --- | --- |
| **Timeline Asset** | Asset chứa các track, clip, marker và lịch diễn tiến |
| **PlayableDirector** | Component trên GameObject thực thi một PlayableAsset và chứa các binding |
| **Track** | Luồng thời gian cho một đối tượng/chức năng: Animation, Audio, Activation, Control, Signal… |
| **Clip** | Một đoạn trên track có thời điểm bắt đầu và duration |
| **Binding** | Đối tượng trong scene được track điều khiển: Animator, AudioSource, GameObject… |
| **Signal Emitter / Signal Receiver** | Marker phát notification và receiver gọi xử lý tương ứng |
| **Playable/Extrapolation** | Quy tắc đánh giá và trạng thái khi director hết thời gian |

~~~text
Level02Intro (TimelineAsset)
  00.0 ─── 02.0 ─── 04.0 ─── 06.0 ─── 08.0 (giây)
  Camera       [Establish shot] [Player close-up] [Gameplay view]
  Character             [Walk In]    [Look Around]
  Audio         [Ambience.....................]
  Voice             [Welcome VO........]
  Signals          Spawn VFX          QuestReady
~~~

**TimelineAsset là tài nguyên**, không phải scene. `PlayableDirector` nằm trên GameObject trong scene hoặc prefab và giữ các reference thực tế. Một TimelineAsset có thể được tái sử dụng với các binding khác nhau; khi sao chép scene/prefab, phải kiểm tra mọi track đã được nối đúng đối tượng mới.

### Clip không tự là luật gameplay

Animation Track có thể xoay một cánh cửa cho đẹp mắt, nhưng không nhất thiết thay `DoorState.IsOpen`, collider hoặc navigation blocker. Nếu người chơi skip trước clip cuối, trạng thái game không thể chỉ phụ thuộc “animation đã chạy hết hay chưa”. Cần một phương thức **ApplyFinalState** riêng có thể gọi từ cả đường kết thúc tự nhiên lẫn skip.

## 4. Lập storyboard trước khi kéo clip

Ví dụ intro của **Level02 – Trạm quan sát** dài khoảng 8 giây:

| Thời gian | Camera/hình ảnh | Âm thanh | Gameplay/state |
| --- | --- | --- | --- |
| 0–1,5 s | Establishing shot: toàn cảnh trạm | Ambience + nhạc nền | Player chưa nhận input |
| 1,5–3,5 s | Camera trượt tới cầu và cánh cửa | Lời thoại “Trạm đã mở” | Không thay vị trí Player ngoài ý muốn |
| 3,5–5,5 s | Nhân vật bước vào khung hình | Footstep/door SFX | Animator chạy clip giới thiệu |
| 5,5–7 s | Cửa mở và mục tiêu nhiệm vụ xuất hiện | SFX + sting | Signal tùy chọn cho VFX/UI |
| 7–8 s | Khung hình chuyển về góc nhìn gameplay | Nhạc chuyển layer | Set final door/quest/camera; mở input |

**Thời lượng là dữ kiện thiết kế**, không phải yêu cầu cứng. Quan trọng hơn là có mốc vào/ra rõ ràng, ít thay đổi shot vô cớ và một điểm chốt trạng thái.

### Chọn thông tin bắt buộc và có thể bỏ qua

- **Bắt buộc:** cảnh mới đúng, Player tại spawn hợp lệ, cửa/collider/nav đúng trạng thái, input khôi phục, camera gameplay hoạt động.
- **Có thể bỏ qua:** chuyển động camera giới thiệu, lời thoại chưa nghe, hiệu ứng ánh sáng trang trí.
- **Phụ thuộc thiết kế:** nếu lời thoại chứa hướng dẫn nhiệm vụ thiết yếu, khi skip phải hiển thị objective/log hoặc một tóm tắt. Không nên khóa người chơi trong cutscene chỉ để bảo đảm họ nghe đủ âm thanh.

## 5. Tạo PlayableDirector và liên kết Track

### Quy trình trong Editor

1. Tạo một GameObject `LevelIntroDirector` trong scene Level02; thêm component `PlayableDirector`.
2. Tạo và gán `Level02_Intro.playable` hoặc TimelineAsset theo workflow Editor đang dùng.
3. **Tắt Play On Awake** nếu muốn một coordinator quyết định khi nào bắt đầu.
4. Thêm **Animation Track** và bind vào Animator của nhân vật hoặc đạo cụ; kéo clip giới thiệu.
5. Thêm **Audio Track**, bind vào AudioSource phù hợp; đặt ambience, voice và SFX.
6. Thêm **Activation Track** nếu cần bật/tắt đối tượng trang trí/VFX trong một khoảng thời gian. Kiểm tra trạng thái sau khi Timeline dừng.
7. Thêm **Signal Track** với Signal Emitter tại các mốc như hiện objective; gắn SignalReceiver và callback tương ứng.
8. Nếu dùng Cinemachine, thêm track camera phù hợp với package đang cài và kiểm tra binding tới Brain/camera cần điều khiển.
9. Scrub Timeline trong Editor, thử Play và Stop; kiểm tra không có binding bị mất, animation sai rig hoặc clip trùng nhau ngoài ý muốn.

### Bảng trách nhiệm Track

| Track | Thường điều khiển | Những điều không nên giao hết |
| --- | --- | --- |
| **Animation** | Chuyển động diễn xuất, pose, Transform/Animator | Trạng thái nhiệm vụ, kiểm tra quyền tương tác |
| **Audio** | BGM, voice, SFX theo mốc | Toàn bộ chính sách audio khi pause/skip/đổi scene |
| **Activation** | VFX, props, đối tượng phục vụ shot | Bất biến gameplay còn cần sau skip |
| **Control** | Một số Timeline/director/ParticleSystem con | Quản lý tổng thể scene load và save game |
| **Signal** | Thông báo sự kiện tại thời điểm cụ thể | Thay thế toàn bộ bước hoàn tất bắt buộc |
| **Cinemachine** | Camera shot, cut và blend | Quyền sở hữu player input hoặc AudioListener |

**Chú ý thời điểm:** Audio clip có thể dài khác animation clip; signal có thể ở frame trước hoặc sau clip camera. Khi chỉnh tốc độ toàn Timeline, phải xác nhận âm thanh và gameplay event vẫn đúng nhịp.

## 6. Camera cinematic và Cinemachine

Một intro thường có **establishing shot** (toàn cảnh), **detail shot** (cận cảnh đối tượng), rồi **handoff** sang camera gameplay. Nếu dùng nhiều Camera GameObject hoạt động cùng lúc một cách tùy tiện, có thể xuất hiện hai AudioListener, render thừa và khó blend.

### Lựa chọn không dùng Cinemachine

- Dùng một **Camera output** duy nhất.
- Tạo các GameObject `ShotA`, `ShotB` làm pose tham chiếu.
- Đưa Camera tới các pose tham chiếu bằng clip Animation hoặc bộ điều phối chuyển cảnh.
- Khi intro kết thúc, chuyển quyền điều khiển cho gameplay camera controller hoặc đặt Camera về pose gameplay.

**Không để Animation Track và script FollowCamera cùng ghi vị trí/rotation lên một Transform trong cùng thời gian.** Trong lúc intro, khóa hoặc tắt hệ Follow; khi kết thúc, khôi phục hệ Follow và xử lý snap nếu Player đã chuyển vị trí.

### Lựa chọn dùng Cinemachine

Với Cinemachine, một Unity Camera thật thường chứa **Cinemachine Brain**; các camera ảo định nghĩa shot và Brain quyết định shot nào điều khiển camera thật, cùng phép blend. Với Cinemachine 2.x thường gặp `CinemachineVirtualCamera`; Cinemachine 3.x có `CinemachineCamera`. Tên track/component và cách thiết lập sẽ phụ thuộc phiên bản package.

Quy trình khái niệm:

1. Đặt Brain trên **Camera thật**, với AudioListener ở vị trí phù hợp.
2. Tạo các camera ảo: `IntroWide`, `IntroBridge` và `GameplayFollow`.
3. Gắn các camera ảo vào các Cinemachine shot clip trong Timeline, hoặc cấu hình theo đúng khả năng của phiên bản.
4. Chọn blend time/curve, tránh chuyển nhanh gây khó chịu.
5. Xác định rõ lúc cuối intro **GameplayFollow** là shot được ưu tiên/điều khiển; đừng để shot cinematic tiếp tục chiếm quyền vì priority hoặc timeline extrapolation.

**Đặc biệt:** Cinemachine chỉ giải quyết **camera shot**, không tự mở input hay khởi tạo quest. Những việc đó vẫn do intro coordinator quản lý.

## 7. Kết thúc tự nhiên và bỏ qua phải về cùng trạng thái

Một intro có ít nhất ba đường ra:

- **Natural end:** Timeline chạy tới cuối.
- **Skip:** người chơi nhấn Bỏ qua khi Timeline còn chạy.
- **Abort/unload:** scene đang bị hủy, game thoát hoặc chuyển sang scene khác.

Hai đường **natural end** và **skip** phải đưa game đến **trạng thái cuối giống nhau**. Đường **abort/unload** phải dọn sạch nguồn lực, nhưng không được ngầm thông báo nhiệm vụ đã bắt đầu nếu scene không còn tồn tại.

~~~mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Playing: BeginIntro
    Playing --> Completed: Director hết thời lượng
    Playing --> Completed: Skip
    Playing --> Aborted: Owner bị disable/unload
    Completed --> [*]: ApplyFinalState + EnableGameplay
    Aborted --> [*]: Cleanup mà không phát hoàn tất
~~~

### Vì sao không chỉ nhảy tới cuối Timeline?

Một cách dễ nghĩ là đặt `director.time = director.duration` rồi `director.Evaluate()`. Nhưng:

- Signal có thể được kích hoạt hoặc bỏ qua theo cách phụ thuộc cơ chế notification, cách seek và cấu hình marker.
- Clip có thể giữ trạng thái hoặc hoàn nguyên sau `Stop` theo quy tắc extrapolation.
- Các hiệu ứng âm thanh, animation, VFX ở cuối có thể **không cần chạy** khi người chơi skip.
- Hành động gameplay không nên dựa hoàn toàn vào việc timeline marker cuối có được đánh giá hay không.

Giải pháp dễ kiểm chứng là **stop cinematic rồi gọi một phương thức hoàn tất tường minh**, ví dụ đặt trạng thái cửa mở, camera gameplay active, quest objective hiển thị và Input được khôi phục. Việc hoàn tất phải **idempotent**: gọi hai lần không tạo hai quest, hai UI popup hay hai lần cộng thưởng.

## 8. Mẫu C#: điều phối intro, khóa input và xử lý Skip

Script sau là một **coordinator tối giản**. Đặt nó cùng GameObject với PlayableDirector, gán những component gameplay cần tạm vô hiệu hóa và cấu hình `onIntroFinished` trong Inspector để thực thi bước cuối (ví dụ mở objective và chọn gameplay camera). Nút UI `Skip` gọi `SkipIntro()`.

~~~csharp
using UnityEngine;
using UnityEngine.Events;
using UnityEngine.Playables;

[RequireComponent(typeof(PlayableDirector))]
public sealed class LevelIntroSequence : MonoBehaviour
{
    [SerializeField] private PlayableDirector director;
    [SerializeField] private Behaviour[] gameplayComponents;
    [SerializeField] private UnityEvent onIntroFinished;

    private bool[] previousEnabled;
    private bool running;
    private bool completed;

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

    private void Start()
    {
        BeginIntro();
    }

    public void BeginIntro()
    {
        if (running || completed || director == null)
            return;

        previousEnabled = new bool[gameplayComponents.Length];

        for (int i = 0; i < gameplayComponents.Length; i++)
        {
            Behaviour component = gameplayComponents[i];

            if (component == null)
                continue;

            previousEnabled[i] = component.enabled;
            component.enabled = false;
        }

        // Không để Loop hoặc Hold che mất sự kiện kết thúc.
        director.extrapolationMode = DirectorWrapMode.None;
        director.time = 0d;
        running = true;
        director.Play();
    }

    public void SkipIntro()
    {
        CompleteIntro(stopDirector: true);
    }

    private void OnDirectorStopped(PlayableDirector stoppedDirector)
    {
        if (stoppedDirector == director)
            CompleteIntro(stopDirector: false);
    }

    private void CompleteIntro(bool stopDirector)
    {
        if (!running)
            return;

        // Đặt cờ trước Stop: sự kiện stopped có thể gọi ngược.
        running = false;
        completed = true;

        if (stopDirector && director != null)
            director.Stop();

        // Xác lập trạng thái cuối trước khi mở lại input.
        onIntroFinished?.Invoke();
        RestoreGameplay();
    }

    private void RestoreGameplay()
    {
        if (previousEnabled == null)
            return;

        for (int i = 0; i < gameplayComponents.Length; i++)
        {
            Behaviour component = gameplayComponents[i];

            if (component != null)
                component.enabled = previousEnabled[i];
        }

        previousEnabled = null;
    }

    private void OnDisable()
    {
        if (director != null)
            director.stopped -= OnDirectorStopped;

        // Dừng do disable/unload không đồng nghĩa hoàn thành intro.
        if (running)
        {
            running = false;
            completed = true;

            if (director != null)
                director.Stop();

            RestoreGameplay();
        }
    }
}
~~~

### Lắp đặt và giới hạn của mẫu

1. Trong Inspector, **tắt Play On Awake** của PlayableDirector; gán TimelineAsset có duration hữu hạn.
2. Gán vào `gameplayComponents` các script trực tiếp điều khiển Player/camera gameplay cần khóa, không gán chính `LevelIntroSequence`, `PlayableDirector` hoặc component UI nhận nút Skip.
3. Gán `onIntroFinished` đến **một phương thức** thiết lập trạng thái cuối của level: camera gameplay, pose Player nếu cần, cửa/collider, objective/UI. Sau đó restore input vốn đang enabled.
4. Nút Skip phải vẫn nhận input **độc lập**: đừng vô hiệu hóa cả `EventSystem`/`InputSystemUIInputModule` hoặc Action Map UI chứa lệnh Skip.
5. Nếu script khác cùng bật/tắt các gameplay component, cách lưu cờ `previousEnabled` có thể không đủ để bảo toàn trạng thái mới. Trong game lớn, dùng một **Input/GameState coordinator có ownership/lock token** thay vì nhiều nơi cùng đổi `Behaviour.enabled`.
6. Mẫu xem intro là **một lần mỗi instance**. Nếu muốn xem lại từ menu, tạo một API reset đầy đủ state và PlayableDirector; không chỉ gọi `BeginIntro` sau khi `completed = true`.

**Quy tắc wrap:** Script đặt `DirectorWrapMode.None` để Timeline có thể dừng khi kết thúc theo lịch playback. Nếu dự án muốn giữ frame cuối bằng `Hold`, thiết kế một cơ chế phát hiện kết thúc khác và cài đặt state cuối rõ ràng; đừng mặc định `stopped` sẽ phát đúng như khi chọn None.

### Chú ý thứ tự trạng thái cuối và mở Input

Mẫu gọi `onIntroFinished` **trước khi** khôi phục các component điều khiển để áp pose, collider, quest và camera trước khi Player được phép thao tác. Hãy nối sự kiện này đến một **game-state controller** có phương thức hoàn tất idempotent; không dùng nó để phát thưởng lặp lại hoặc tự tải scene mới ngoài ý muốn. Nếu nhiều hệ cùng quản lý input, thay cách bật/tắt component trực tiếp bằng một cơ chế lock/ownership thống nhất.

## 9. Timeline Signal: kích hoạt hiệu ứng và trạng thái đúng thời điểm

Để một cánh cửa phát âm thanh lúc mở, thêm **Signal Emitter** tại thời điểm mong muốn trên Signal Track; nối với **SignalReceiver** và một UnityEvent trong Inspector.

Ví dụ mốc:

| Thời điểm | Signal | Hành động |
| --- | --- | --- |
| 1,5 s | `IntroSfxStart` | Phát âm thanh máy khởi động |
| 3,5 s | `SpawnDust` | Bật particle ở cửa |
| 5,5 s | `ShowObjectivePreview` | Hiển thị objective dạng preview |
| 7,5 s | `IntroAlmostDone` | Bắt đầu UI hint chuẩn bị điều khiển |

**Tách signal trang trí và kết quả bắt buộc.** Phát bụi hoặc một tiếng chuông là hành động có thể bỏ qua. Nhưng trạng thái “cửa mở và collider không chặn lối” phải được bảo đảm bởi **ApplyFinalState** kể cả khi người chơi skip ở giây 2.

### Chống tác dụng lặp của Signal

Signal hoặc sự kiện clip có thể được phát lại khi Timeline loop, khi scrubbing trong công cụ hoặc khi người chơi chạy lại intro. Với hành động không được lặp (ví dụ trao vật phẩm), hãy dùng cờ trạng thái:

~~~csharp
using UnityEngine;

public sealed class IntroQuestState : MonoBehaviour
{
    [SerializeField] private GameObject objectivePanel;
    [SerializeField] private Animator doorAnimator;

    private bool activated;

    public void ApplyFinalState()
    {
        // Không phát thưởng hoặc tăng nhiệm vụ hai lần.
        if (activated)
            return;

        activated = true;

        if (doorAnimator != null)
            doorAnimator.SetBool("Open", true);

        if (objectivePanel != null)
            objectivePanel.SetActive(true);
    }
}
~~~

Nếu cánh cửa dùng collider riêng hoặc NavMeshObstacle, cần đặt **trạng thái vật lý/điều hướng thực** cùng bước này; chỉ `Animator.SetBool("Open", true)` không luôn có nghĩa Collider đã dời đúng vị trí. Với gameplay thực tế, nên có `DoorController.SetOpenImmediately` hoặc state machine riêng có thể xác nhận kết quả, đặc biệt khi bỏ qua animation đang chạy.

## 10. Chuyển scene với fade và LoadSceneAsync

Timeline chạy trong scene mới không tự che được quá trình chuyển scene từ menu cũ. Một **persistent transition manager** có Canvas overlay đen và dùng `SceneManager.LoadSceneAsync` giúp tách quá trình tải và intro.

### Chuẩn bị giao diện

- Tạo root `SceneFadeTransition` **trên cấp root** của hierarchy, chứa **Canvas Screen Space - Overlay** với sorting order đủ cao.
- Đặt một Image phủ kín màn hình màu đen, thêm `CanvasGroup` để điều khiển alpha.
- Gắn script dưới đây lên root, gán CanvasGroup từ Inspector.
- **Không đặt thêm manager thứ hai** trong mỗi scene mới nếu đã dùng root `DontDestroyOnLoad`. Mã có guard duplicate cho trường hợp cấu hình nhầm.
- Thêm các scene có thể tải vào Build Profiles/Build Settings theo phiên bản Unity.

### Mẫu SceneFadeTransition.cs

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneFadeTransition : MonoBehaviour
{
    [SerializeField] private CanvasGroup blackOverlay;
    [SerializeField, Min(0f)] private float fadeSeconds = 0.4f;

    private static SceneFadeTransition instance;
    private bool transitioning;

    private void Awake()
    {
        if (instance != null && instance != this)
        {
            Destroy(gameObject);
            return;
        }

        instance = this;
        DontDestroyOnLoad(gameObject);

        if (blackOverlay == null)
        {
            Debug.LogError("Chưa gán Black Overlay.", this);
            enabled = false;
            return;
        }

        blackOverlay.alpha = 0f;
        blackOverlay.blocksRaycasts = false;
    }

    public void ChangeScene(string sceneName)
    {
        if (!isActiveAndEnabled ||
            transitioning ||
            blackOverlay == null)
            return;

        if (!Application.CanStreamedLevelBeLoaded(sceneName))
        {
            Debug.LogError(
                $"Scene chưa có trong build: {sceneName}", this);
            return;
        }

        StartCoroutine(TransitionRoutine(sceneName));
    }

    private IEnumerator TransitionRoutine(string sceneName)
    {
        transitioning = true;
        blackOverlay.blocksRaycasts = true;

        yield return FadeTo(1f);

        AsyncOperation load = SceneManager.LoadSceneAsync(
            sceneName, LoadSceneMode.Single);

        if (load == null)
        {
            Debug.LogError("LoadSceneAsync không khởi tạo được.", this);
            yield return FadeTo(0f);
            blackOverlay.blocksRaycasts = false;
            transitioning = false;
            yield break;
        }

        while (!load.isDone)
            yield return null;

        // Một frame cho scene mới khởi tạo UI/intro cơ bản.
        yield return null;

        yield return FadeTo(0f);
        blackOverlay.blocksRaycasts = false;
        transitioning = false;
    }

    private IEnumerator FadeTo(float targetAlpha)
    {
        float start = blackOverlay.alpha;

        if (fadeSeconds <= 0f)
        {
            blackOverlay.alpha = targetAlpha;
            yield break;
        }

        float elapsed = 0f;

        while (elapsed < fadeSeconds)
        {
            elapsed += Time.unscaledDeltaTime;
            float t = Mathf.Clamp01(elapsed / fadeSeconds);

            blackOverlay.alpha = Mathf.Lerp(start, targetAlpha, t);
            yield return null;
        }

        blackOverlay.alpha = targetAlpha;
    }

    private void OnDestroy()
    {
        if (instance == this)
            instance = null;
    }
}
~~~

### Mô hình sử dụng

Nút **Play Level02** gọi `ChangeScene("Level02")`. Transition manager fade tối, gọi `LoadSceneAsync`, đợi scene mới hoạt động rồi fade sáng trở lại. Trong Level02, `LevelIntroSequence.Start` có thể bắt đầu Timeline; nếu muốn **fade-in xong mới cho intro chạy**, cần một sự kiện rõ từ transition manager báo **FadeInComplete** để scene mới gọi `BeginIntro`, đồng thời bỏ auto Start. Không chạy cả hai cách khởi động intro trong cùng cấu hình.

**Quan trọng:** `CanvasGroup.blocksRaycasts` chỉ chặn **pointer/UI raycasts** đi qua CanvasGroup, không tự khóa tất cả nút gameplay từ Keyboard/Gamepad. Game cần khóa input gameplay theo trạng thái transition. Mẫu cũng không cung cấp progress UI và không tự khôi phục `Time.timeScale` từ scene cũ; khi màn chơi mới cần chạy bình thường, game-state controller phải quyết định giá trị timeScale.

### LoadSceneAsync và allowSceneActivation

`AsyncOperation.progress` có thể chỉ lên khoảng **0,9** khi đặt `allowSceneActivation = false`; operation sẽ chưa `isDone` đến lúc cho phép kích hoạt scene. Nếu game muốn hiển thị “Nhấn để tiếp tục”, phải thiết kế rõ giai đoạn chờ activation. Nếu chỉ cần chuyển scene khi sẵn sàng, **đừng tự đặt `allowSceneActivation = false`**, để operation hoàn tất bình thường như mẫu.

**Không tự coi việc stop coroutine là hủy tải scene.** Một khi load đã bắt đầu, hoạt động scene loading có lifecycle riêng. Cần một controller đủ bền qua chuyển scene, và các yêu cầu mới không được tranh nhau load nhiều scene đồng thời.

## 11. Audio, ánh sáng và VFX trong đoạn giới thiệu

Để Intro sống động mà không tạo hệ thống rối, hãy quyết định **đối tượng sở hữu** từng hiệu ứng:

- **Voice-over:** đặt trên Audio Track hoặc phát qua AudioSource được quản lý. Khi skip, voice phải dừng/fade phù hợp, không để lời thoại còn phát trong gameplay mới.
- **Background music:** có thể kéo dài xuyên scene qua MusicManager hoặc AudioMixer; đừng vô tình có hai bản nhạc vì intro có AudioSource riêng và MusicManager cũng phát.
- **SFX ngắn:** thích hợp với Signal/Audio Track; nếu signal bị bỏ qua khi skip, điều đó thường chấp nhận được.
- **Particle/VFX:** có thể dùng Control Track, Signal hoặc Animation Event; phải đặt đúng trạng thái khi kết thúc hoặc skip.
- **Ánh sáng/post-processing:** các thay đổi liên quan shot nên blend hoặc restore; không để exposure/vignette cinematic còn trên gameplay nếu không có chủ ý.

### Animation và root motion

Nếu Animation Track kéo Player từ spawn tới vị trí khác nhưng gameplay motor vẫn cập nhật Rigidbody, nhân vật có thể bị kéo giật hoặc collider không đi theo animation. Trước intro, xác định ai sở hữu chuyển động root: Animator root motion, Transform animation hay gameplay motor. Khi kết thúc hoặc skip, **đặt pose cuối hợp lệ** và đồng bộ state Rigidbody/CharacterController nếu cần. Khi physics được điều khiển lại, không để velocity cũ gây lao nhân vật khỏi spawn.

### Chuyển quyền camera/AudioListener

Một cách an toàn là một Camera thật + AudioListener và các virtual camera/shot được quản lý. Nếu có nhiều Camera thật, phải xác định **camera nào render**, culling mask và listener nào active. Kiểm tra Canvas Screen Space - Camera vẫn tham chiếu camera hợp lệ sau khi đổi shot.

## 12. Pause, thời gian Timeline và các trường hợp biên

`PlayableDirector` có chế độ thời gian cập nhật như **Game Time**, **Unscaled Game Time**, **DSP Clock** và **Manual** (tùy phiên bản Unity), cùng chế độ extrapolation khi hết timeline.

| Cấu hình/thao tác | Tác động cần kiểm chứng |
| --- | --- |
| Game Time | Intro theo scaled game time; `Time.timeScale = 0` thường khiến tiến trình dừng |
| Unscaled Game Time | Timeline có thể tiếp tục khi gameplay pause |
| DSP Clock | Cân nhắc khi cần đồng bộ đặc thù với đồng hồ âm thanh |
| Manual | Code phải điều khiển thời gian/evaluate rõ ràng |
| Wrap = None | Phù hợp luồng intro kết thúc và gọi stopped |
| Wrap = Hold | Giữ trạng thái đánh giá cuối theo quy tắc director; cần kế hoạch riêng cho completion |
| Wrap = Loop | Có thể phát lại marker/clip; không phù hợp intro chỉ chạy một lần nếu không có guard |
| `director.Pause()` | Tạm dừng playback, không tự khôi phục input |
| `director.Stop()` | Dừng playback, có thể tác động trạng thái bindings; không thay thế ApplyFinalState |

### Các tình huống phải thử

1. **Skip rất sớm** ngay frame đầu, trước signal đầu tiên.
2. **Skip ngay gần cuối** khi Director sắp tự stopped; chỉ hoàn tất một lần.
3. **Spam nút Skip/Play** trong khi intro còn running và ngay sau khi completed.
4. **Pause game giữa intro**: input Skip có còn được phép không? Timeline chạy scaled hay unscaled?
5. **Chuyển scene khi Intro đang chạy**: OnDisable/OnDestroy dọn listener và reference đúng.
6. **Player bị destroy hoặc respawn** khi Timeline giữ binding tới Animator cũ.
7. **Tua timeline/scrub trong Editor**: không phát phần thưởng gameplay hoặc thay dữ liệu save chỉ vì preview.
8. **Alt-tab hoặc app bị OS tạm dừng**: không coi thời gian Timeline chính xác tuyệt đối ngoài các frame được Unity cập nhật.

Nếu dùng Timeline cho một clip gameplay có thể đảo chiều/tua, tách rõ event chỉ để **điều khiển hiển thị** và hành động ghi thay đổi lâu dài vào gameplay state/save file.

## 13. Scene, prefab và tổ chức tài nguyên

TimelineAsset nằm trong Project, còn binding trên `PlayableDirector` thường trỏ vào đối tượng của scene/prefab cụ thể. Vì vậy, khi duplicate một scene, đổi prefab nhân vật hoặc chuyển sang Addressables, phải kiểm tra reference:

| Tài nguyên | Nên đặt ở đâu | Điều cần chú ý |
| --- | --- | --- |
| TimelineAsset | Project asset dùng chung/riêng theo nội dung | Giữ track/clip có tên và version rõ |
| Director và scene bindings | GameObject `LevelIntroDirector` trong scene | Binding không trỏ nhầm object scene cũ |
| Camera shot/targets | GameObjects của scene hoặc hệ Cinemachine | Không tồn tại vòng reference sai |
| Intro controller | Scene sở hữu intro | Thoát khi unload, không chạy qua scene khác ngoài ý muốn |
| Fade overlay/transition manager | Root `DontDestroyOnLoad` nếu chạy xuyên scene | Singleton/duplicate guard, input/UI lifecycle |
| Quest/gameplay final state | GameState/LevelRoot riêng | Có thể áp dụng khi skip, load save hoặc replay |
| Audio lớn/voice | Asset hoặc Addressables với owner rõ ràng | Tải trước khi cần, giải phóng theo API sở hữu |

Một intro dùng asset âm thanh/animation rất lớn có thể làm màn chơi vừa tải xong đã giật. Cân nhắc preload những asset thiết yếu hoặc đưa nội dung vào scene load trước khi bắt đầu Timeline. Nếu dùng Addressables, dừng Timeline **không tự giải phóng** các handle đã tải; resource owner phải quản lý release riêng.

### Quy ước đặt tên và tái sử dụng

Có thể đặt `Level02_Intro.playable`, `Level02IntroDirector`, `Intro_WideShot`, `Intro_DoorOpenSignal`. Khi game có nhiều level, tái sử dụng **mô hình coordinator và transition manager**, nhưng để dữ liệu shot/TimelineAsset và các binding phù hợp từng scene. Đừng tạo một global director nắm mọi reference tới hàng chục scene đã unload.

## 14. Hiệu năng, debug và lỗi phổ biến

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Timeline không chạy | Director chưa có TimelineAsset, inactive hoặc chưa Play | Kiểm tra Playable Asset, Play On Awake, call BeginIntro |
| Animation Track không tác động | Binding sai Animator/GameObject | Kiểm tra track binding trong Timeline |
| Signal không phát | Signal Receiver thiếu/mapping sai, emitter nằm ngoài đoạn được phát | Kiểm tra Signal Track và receiver |
| Nhấn Skip nhưng Player vẫn khóa | Chỉ Stop Director mà không restore input | Dùng completion coordinator chung |
| Skip rồi cửa vẫn đóng | Gameplay state chỉ được set ở marker cuối | ApplyFinalState cho cả natural và skip |
| Hai callback hoàn tất | Stop kích hoạt sự kiện stopped cộng với nút Skip | Guard `running/completed` trước Stop |
| Camera kẹt ở shot cuối | Extrapolation Hold/priority/camera rig chưa restore | Chọn gameplay camera rõ lúc kết thúc |
| Hai AudioListener | Nhiều Camera thật cùng active | Quy hoạch một listener đang hoạt động |
| Fade mất giữa scene load | Fade Canvas thuộc scene cũ bị unload | Manager root persistent qua tải scene |
| Màn hình đen mãi | Coroutine dừng, load chưa activation hoặc fade không được gọi | Kiểm tra manager, `isDone`, allowSceneActivation |
| Player giật khi intro kết thúc | Root motion/Transform animation và Rigidbody cùng điều khiển | Chuyển ownership, reset pose/velocity |
| Voice vẫn phát sau skip | Audio Track/AudioSource không được dừng đúng | Định nghĩa chính sách audio khi Stop/skip |
| FPS sụt ở shot rộng | Nhiều Camera render, post-processing, VFX/animation | Profile GPU/CPU, culling và số renderer |
| Load lần đầu lâu | Scene/asset lớn, shader/asset chưa sẵn sàng | Đo loading và preload theo nhu cầu |

### Quy trình đo và kiểm thử

1. Chạy intro **không skip**, ghi lại thời điểm và thứ tự các shot/signal, kiểm tra final state.
2. Chạy intro với **skip ở ít nhất ba mốc** (0 s, giữa, gần cuối); so sánh trạng thái cuối bằng checklist.
3. Xem **Profiler** cho Animation, Scripts, Rendering và Audio tại các shot nặng; đo frame time trên thiết bị đích.
4. Dùng **Scene loading profiling** và bản build để xác định thời gian chờ thực tế; không suy toàn bộ từ progress 0–1.
5. Kiểm tra aspect ratio, ngôn ngữ phụ đề, UI/skip button, con trỏ chuột, gamepad và âm lượng.
6. Test reload scene, replay intro, load save và thoát ứng dụng; bảo đảm không giữ binding tới object đã bị hủy.

Tối ưu không đồng nghĩa cắt hết cutscene: hãy cắt **track/asset không cần thiết**, giới hạn post-processing/VFX ở shot rộng, tránh nhiều renderer Camera đồng thời và kiểm thử trải nghiệm skip.

## 15. Bài thực hành: giới thiệu màn chơi 8 giây và chuyển scene

**Bối cảnh:** dự án Unity có scene `MainMenu` và `Level02`. Level02 có Player, một cánh cửa, Camera gameplay, một khu vực cầu/trạm và UI objective. Người chơi chọn Level02, nhìn đoạn giới thiệu 8 giây, sau đó được điều khiển; có thể **Skip bất kỳ lúc nào**.

### Dữ kiện cụ thể

| Hạng mục | Yêu cầu |
| --- | --- |
| Scene transition | Fade đen **0,4 giây**, tải `Level02` bằng `LoadSceneAsync`, fade sáng 0,4 giây |
| Timeline | `Level02_Intro.playable` dài khoảng **8 giây** |
| Camera | Toàn cảnh 0–1,5 s; tiếp cận cửa 1,5–3,5 s; Player 3,5–5,5 s; quay về Gameplay 7–8 s |
| Diễn xuất | Player xuất hiện/nhìn quanh; cửa mở ở cuối |
| Audio | Ambience, ít nhất một SFX và lời thoại nếu có |
| Signal | Một marker VFX và một marker preview objective |
| Input | Khóa di chuyển Player trong intro, UI Skip vẫn hoạt động |
| Final state | Cửa ở trạng thái đã mở, Player spawn hợp lệ, camera gameplay và input hoạt động |
| Skip | Gọi completion đúng một lần, không chờ những marker còn lại |

### Các bước triển khai

1. Tạo hai scene, thêm chúng vào Build Profiles/Build Settings. Tạo `SceneFadeTransition` trên root persistent, CanvasGroup/overlay đen và nút Play Level02 ở MainMenu.
2. Trong Level02, tạo Player và `GameplayCamera` cùng các script điều khiển; tạo cánh cửa có `DoorController` hoặc Animator và collider tương ứng.
3. Tạo `LevelIntroDirector` và một TimelineAsset mới. Thêm các track/camera shot/Audio/SFX theo storyboard; gán binding đúng đối tượng.
4. Thêm Signal Emitter cho VFX và preview objective; nối SignalReceiver với callback chỉ làm việc hiển thị, không đặt việc mở cửa bắt buộc duy nhất trong Signal.
5. Gắn `LevelIntroSequence`, gán PlayableDirector và các gameplay component cần tạm khóa. Tắt Director **Play On Awake**.
6. Viết một phương thức final state **idempotent** trong LevelRoot/Quest controller: đặt cửa, collider/nav, UI objective và camera gameplay. Gắn nó vào sự kiện hoàn tất của intro.
7. Nút Skip gọi `SkipIntro()`; bảo đảm UI module và input action dành cho Skip không bị khóa cùng Player controller.
8. Thử natural end, skip ngay đầu, skip giữa, skip gần cuối và spam Skip; mỗi đường đều phải đưa Player tới cùng một trạng thái có thể chơi.
9. Thử pause, reload scene, respawn trước/giữa intro (nếu thiết kế cho phép), và load save bỏ qua intro. Xác minh không còn SignalReceiver/AudioSource/Camera cũ ảnh hưởng scene.
10. Chạy bản build trên thiết bị đích, dùng Profiler kiểm tra thời gian chuyển scene, frame time ở shot rộng và mức cấp phát không mong muốn.

### Bảng đối chiếu kết quả

| Ca thử | Kết quả mong đợi |
| --- | --- |
| Chọn Level02 | Fade tối → load → fade sáng, không đứng màn đen |
| Intro chạy bình thường | Shot, animation, audio theo storyboard 8 giây |
| Trong intro | Player không tự di chuyển nhưng UI Skip hoạt động |
| Natural end | Cửa mở, objective đúng, gameplay camera + input |
| Skip tại 0–1 giây | Không bỏ sót final state |
| Skip ở 4 giây | Không phát đôi quest hoặc khởi chạy lại intro |
| Skip sát cuối | Chỉ một completion, không callback kép |
| Load lại Level02 | Binding và target thuộc scene mới |
| Pause giữa intro | Hành vi theo timeUpdateMode đã chọn |
| Bản build | Frame time và audio/render đạt mục tiêu, không lỗi reference |

### Tự đối chiếu

Một bài làm đạt yêu cầu nếu **cùng một phương thức kết thúc** đưa game từ cinematic sang trạng thái chơi được, dù người chơi xem đủ hay bỏ qua. Trình tự Timeline chỉ chịu trách nhiệm **biểu diễn chuyển động và nhịp kể chuyện**; gameplay controller sở hữu input, camera state và objective; transition manager sở hữu việc chuyển scene.

## 16. Câu hỏi ôn tập

1. Scene transition khác cinematic transition và level introduction ra sao?
2. `TimelineAsset` và `PlayableDirector` có vai trò gì? Tại sao track binding có thể mất khi chuyển scene?
3. Animation Track, Audio Track và Signal Track phù hợp cho những hành động nào?
4. Vì sao một Signal cuối Timeline không đủ làm nguồn sự thật duy nhất cho trạng thái cửa sau Skip?
5. Khi có hai hệ camera, ai phải sở hữu camera thật và AudioListener?
6. Vì sao Cinemachine Brain không tự giải quyết yêu cầu khóa Player input?
7. `PlayableDirector.stopped` có thể được gọi trong tình huống nào ngoài tự chạy hết? Làm sao tránh double completion?
8. `DirectorWrapMode.None`, Hold và Loop ảnh hưởng gì tới quy tắc kết thúc?
9. Khi gọi `LoadSceneAsync`, vì sao transition manager cần sống qua lần unload của scene cũ?
10. Màn hình loading có thể dừng ở khoảng progress 0,9 trong trường hợp nào?
11. Tại sao `CanvasGroup.blocksRaycasts = true` không tương đương với tắt Input System gameplay?
12. Khi animation intro thay đổi vị trí Player, phải phối hợp thế nào với root motion và Rigidbody?
13. Những mốc Skip và phép đo nào cần thử trước khi phát hành?

**Kết luận:** Thiết kế intro tốt không chỉ là một Timeline đẹp. Cần **storyboard có mốc**, track/binding chính xác, một controller sở hữu vòng đời cinematic, một **final state tường minh** dùng chung cho kết thúc tự nhiên và skip, cùng một transition manager quản lý fade và tải scene. Khi các trách nhiệm được phân tách, việc chỉnh sửa shot, thêm âm thanh hoặc rút ngắn đoạn giới thiệu sẽ không làm hỏng gameplay sau chuyển cảnh.

