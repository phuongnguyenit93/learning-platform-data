# Kiểm thử chuyển cảnh, hồi sinh và thay đổi mục tiêu camera

## Mục tiêu học tập

Một game Unity có thể theo dõi nhân vật chính xác trong một scene nhưng lỗi khi **đổi level, hồi sinh hoặc chuyển góc nhìn**: camera nhìn vào chỗ trống, đuổi theo Transform đã bị hủy, có hai Player hoặc hai AudioListener hoạt động cùng lúc. Bài này thuộc chương **Nhân vật và camera** của module **GAME_UNITY**, gắn với quy trình thiết kế scene, GameObject/prefab, C# và MonoBehaviour, vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

Sau bài học, bạn có thể:

1. Xác định dữ liệu nào giữ xuyên scene và các tham chiếu nhân vật/camera nào phải liên kết lại.
2. Thiết lập trình tự **Loaded → Spawned → Bound → Ready** trước khi mở khóa gameplay.
3. Kiểm thử hồi sinh bằng prefab instance mới hoặc teleport cùng instance, gồm vận tốc, HP và camera damping.
4. Chuyển camera từ Player sang NPC/điểm cutscene rồi về **đúng Player instance hiện tại**.
5. Kiểm tra camera snap, blend, Cinemachine Brain/Tracking Target và lỗi sau khi target bị hủy.
6. Ghi nhận kết quả bằng ma trận kiểm thử rõ expected/actual trong Editor và bản build.

> **Nguyên tắc:** camera cần biết **target là instance nào, do ai sở hữu và khi nào tham chiếu hết hiệu lực**, chứ không chỉ cần một tên GameObject hoặc một tọa độ.

---

## 1. Ba loại chuyển trạng thái cần phân biệt

Giả sử game có `MainMenu`, `Forest` và `Dungeon`. Player là prefab; mỗi level có camera và HUD riêng.

| Hành vi | Điều thay đổi | Điều phải bảo đảm |
| --- | --- | --- |
| **Chuyển scene** | Forest bị unload, các GameObject scene cũ có thể bị hủy. | Session giữ điểm/mạng/checkpoint ID; Dungeon bind Player/camera mới. |
| **Hồi sinh bằng Instantiate** | Instance cũ bị hủy, prefab mới được tạo. | UI/input/camera không theo instance cũ; chỉ một Player active. |
| **Hồi sinh bằng teleport** | Cùng một Player nhưng vị trí/velocity/state thay đổi đột ngột. | Reset chuyển động, trạng thái chết và lịch sử camera phù hợp. |
| **Đổi target camera** | Camera theo NPC hoặc điểm quan sát thay vì Player. | Không spawn/xóa Player ngoài ý muốn; có đường quay về Player đang sống. |

~~~mermaid
flowchart LR
    Menu["Menu"] --> Load["Load scene"]
    Load --> Spawn["Spawn Player"]
    Spawn --> Bind["Bind camera, HUD, input"]
    Bind --> Play["Gameplay Ready"]
    Play -->|"Death"| Respawn["Unbind + Respawn"]
    Respawn --> Bind
    Play -->|"Cutscene"| Focus["Camera theo NPC"]
    Focus -->|"End/Skip"| Bind
    Play -->|"Exit"| Load
~~~

**Một scene đã load không đồng nghĩa gameplay đã Ready.** Nếu Player được instantiate trong `Start` hoặc tải từ Addressables, callback báo scene load có thể đến trước Player, camera và UI được gắn kết.

## 2. Vòng đời và quyền sở hữu

| Thành phần | Nơi sở hữu | Quy tắc |
| --- | --- | --- |
| `RunSession` | Lượt chơi; có thể `DontDestroyOnLoad`. | Giữ giá trị/ID; không giữ Transform Player từ scene đã unload. |
| `Player` prefab instance | Scene hiện tại hoặc object pool. | Hủy/despawn phải dẫn tới camera/HUD unbind. |
| `CameraFollow` | Thường scene hiện tại; cũng có thể persistent có kiểm soát. | Bind theo instance Player mới, không tìm bằng tên `Player(Clone)`. |
| `SpawnMarker` | Scene hiện tại. | Lưu marker ID, resolve Transform ở scene đích. |
| `HUD` và audio scene | Scene hiện tại. | Hủy event subscription cũ, bind Health/AudioSource mới. |
| Prefab/ScriptableObject asset | Asset manager/project. | Không nhầm asset dùng chung với GameObject instance đã tạo. |

Unity `SceneManager.LoadScene(..., LoadSceneMode.Single)` thay scene thông thường; object scene cũ bị hủy, trừ object đã được giữ hợp lệ. `LoadSceneMode.Additive` để các scene khác vẫn tồn tại, vì vậy tìm kiếm bằng tag chung có thể trả **nhầm Player ở scene còn mở**. `sceneLoaded` được phát **sau `OnEnable` nhưng trước `Start`** của scene vừa tải; hãy truyền tham chiếu qua spawner sau khi Instantiate thay vì chỉ tìm Player trong callback sceneLoaded. Xem [SceneManager.sceneLoaded](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/scenemanagement/scenemanager/sceneloaded).

`UnityEngine.Object` đã bị Destroy có thể còn wrapper C# nhưng so sánh `== null` theo ngữ nghĩa Unity. **Kiểm tra null giúp tránh lỗi**, song không tự chuyển target sang Player mới; cần lệnh bind rõ ràng.

## 3. Scene thử nghiệm và dữ liệu chuẩn

~~~text
Bootstrap / MainMenu
└── RunSession (root persistent)

Forest
├── LevelFlow
├── MainCamera (Camera + CameraFollow2D)
├── Spawn_Start (SpawnMarker: Start)
├── Spawn_CheckpointB (SpawnMarker: CheckpointB)
├── StoryFocus (Transform)
├── Player prefab: được spawn khi scene sẵn sàng
└── HUD / Ground / Hazards

Dungeon
├── LevelFlow
├── MainCamera (Camera + CameraFollow2D)
├── Spawn_Start (SpawnMarker: Start)
└── HUD
~~~

Trước khi chạy:

1. Đưa Forest, Dungeon và MainMenu vào **Scene List / Build Profiles** (Unity 6) hoặc **Scenes In Build** của Editor tương ứng.
2. Tạo Marker ID duy nhất trong mỗi scene; camera và HUD phải tham chiếu object **cùng scene** nếu chúng là scene-owned.
3. Chỉ có camera/AudioListener được chỉ định hoạt động; nếu dùng Cinemachine, phân biệt Unity Camera render thực với các Cinemachine Camera.
4. Quy định khi nào **camera snap/cut** (spawn hoặc teleport xa), khi nào **camera blend/damping** (chuyển sang NPC).
5. Ghi nhận mỗi lần test: scene, instance Player, target camera, checkpoint ID và mốc Loaded, Spawned, Bound, Ready.

## 4. Ví dụ C#: chuyển scene và bind camera vào Player hiện tại

Ví dụ độc lập sau dùng **Unity 6, camera 2D thường, không yêu cầu Cinemachine**. Mục tiêu là làm rõ quyền sở hữu các tham chiếu; hệ thống Health, input và HUD thực tế sẽ liên kết theo cùng nguyên tắc.

### 4.1. Session chỉ lưu trạng thái qua scene

Tạo `RunSession.cs` trên root GameObject của scene Bootstrap:

~~~csharp
using UnityEngine;

public sealed class RunSession : MonoBehaviour
{
    public static RunSession Instance { get; private set; }

    [SerializeField] private string entryId = "Start";
    [SerializeField, Min(0)] private int lives = 3;

    public string EntryId => entryId;
    public int Lives => lives;

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStatic() => Instance = null;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        if (transform.parent != null)
        {
            Debug.LogError("RunSession phải là root GameObject.", this);
            enabled = false;
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    public void SetEntry(string newId)
    {
        if (!string.IsNullOrWhiteSpace(newId))
            entryId = newId;
    }

    public bool TryConsumeLife()
    {
        if (lives <= 0)
            return false;

        lives--;
        return true;
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }
}
~~~

**Lưu ý:** demo trừ mạng khi **quyết định respawn**. Nếu gameplay trừ mạng ở callback death, không được trừ lần thứ hai. Session không tự là save game trên ổ đĩa; checkpoint ID cần được chuyển thành Transform trong **scene đích**.

### 4.2. Marker điểm xuất hiện

Tạo `SpawnMarker.cs`:

~~~csharp
using UnityEngine;

public sealed class SpawnMarker : MonoBehaviour
{
    [SerializeField] private string markerId = "Start";
    public string MarkerId => markerId;
}
~~~

Không dùng tên GameObject hoặc `GetInstanceID()` làm khóa bền qua save/load. Khi nhiều scene cùng có `Start`, kết hợp **scene ID + marker ID** trong dữ liệu toàn cục.

### 4.3. Camera có thể bind và unbind

Tạo `CameraFollow2D.cs` gắn lên MainCamera:

~~~csharp
using UnityEngine;

public sealed class CameraFollow2D : MonoBehaviour
{
    [SerializeField]
    private Vector3 offset = new Vector3(0f, 1.5f, -10f);

    [SerializeField, Min(0.01f)]
    private float smoothTime = 0.15f;

    private Transform target;
    private Vector3 smoothVelocity;

    public Transform CurrentTarget => target;

    public void Bind(Transform next, bool snap)
    {
        target = next;
        smoothVelocity = Vector3.zero;

        if (target != null && snap)
            transform.position = target.position + offset;
    }

    public void Unbind()
    {
        target = null;
        smoothVelocity = Vector3.zero;
    }

    private void LateUpdate()
    {
        if (target == null)
            return;

        Vector3 desired = target.position + offset;
        transform.position = Vector3.SmoothDamp(
            transform.position, desired,
            ref smoothVelocity,
            Mathf.Max(0.01f, smoothTime),
            Mathf.Infinity,
            Time.deltaTime);
    }
}
~~~

**Snap** dùng khi spawn/teleport xa để camera không bay qua bản đồ. Khi camera theo Rigidbody2D trong `FixedUpdate`, thử **Rigidbody2D Interpolation** để giảm jitter, kết hợp `LateUpdate`; không nhầm rung do physics/render với sai target. Mã là camera 2D; camera 3D cần quản lý hướng nhìn và vật cản riêng.

### 4.4. Controller của level

Tạo `LevelFlow.cs` trên một GameObject thuộc scene gameplay:

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class LevelFlow : MonoBehaviour
{
    [SerializeField] private GameObject playerPrefab;
    [SerializeField] private SpawnMarker[] markers;
    [SerializeField] private CameraFollow2D cameraFollow;

    private GameObject player;
    private bool leaving;
    private bool respawning;

    private void Start()
    {
        if (RunSession.Instance == null)
        {
            Debug.LogError(
                "Thiếu RunSession: khởi động qua Bootstrap.", this);
            enabled = false;
            return;
        }

        SpawnAt(RunSession.Instance.EntryId);
    }

    private bool TryFindMarker(string id, out SpawnMarker result)
    {
        result = null;
        int count = 0;

        if (markers != null)
        {
            foreach (SpawnMarker marker in markers)
            {
                if (marker == null || marker.MarkerId != id)
                    continue;

                result = marker;
                count++;
            }
        }

        if (count == 1)
            return true;

        Debug.LogError(
            $"ID '{id}' có {count} SpawnMarker; cần đúng 1.", this);
        result = null;
        return false;
    }

    private bool SpawnAt(string id)
    {
        if (leaving || playerPrefab == null || cameraFollow == null)
            return false;

        if (!TryFindMarker(id, out SpawnMarker point))
            return false;

        cameraFollow.Unbind();

        if (player != null)
        {
            player.SetActive(false);
            Destroy(player);
        }

        player = Instantiate(
            playerPrefab,
            point.transform.position,
            point.transform.rotation);

        cameraFollow.Bind(player.transform, true);

        Debug.Log(
            $"Spawn scene={gameObject.scene.name}, " +
            $"checkpoint={id}, player={player.GetInstanceID()}",
            this);

        return true;
    }

    public void Respawn()
    {
        RunSession session = RunSession.Instance;

        if (leaving || respawning || session == null ||
            session.Lives <= 0)
            return;

        respawning = true;

        if (SpawnAt(session.EntryId))
            session.TryConsumeLife();

        respawning = false;
    }

    public void FocusOn(Transform pointOfInterest)
    {
        if (!leaving && pointOfInterest != null && cameraFollow != null)
            cameraFollow.Bind(pointOfInterest, false);
    }

    public void ReturnToPlayer()
    {
        if (!leaving && player != null && cameraFollow != null)
            cameraFollow.Bind(player.transform, false);
    }

    public void SetCheckpoint(string id)
    {
        RunSession.Instance?.SetEntry(id);
    }

    public void GoToScene(string sceneName, string entryId)
    {
        if (leaving || RunSession.Instance == null ||
            string.IsNullOrWhiteSpace(sceneName))
            return;

        leaving = true;
        RunSession.Instance.SetEntry(entryId);
        cameraFollow?.Unbind();

        SceneManager.LoadScene(sceneName, LoadSceneMode.Single);
    }

    private void OnDestroy()
    {
        // Demo dùng camera thuộc CHÍNH scene này.
        if (cameraFollow != null)
            cameraFollow.Unbind();
    }
}
~~~

**Cấu hình và gọi:**

- Forest: gán prefab asset Player, hai SpawnMarker `Start`/`CheckpointB` và camera Forest vào LevelFlow. Dungeon: gán marker/camera của Dungeon.
- Menu bắt đầu game: gọi `RunSession.Instance.SetEntry("Start")` rồi `SceneManager.LoadScene("Forest")` từ script menu riêng.
- Khi chạm checkpoint hợp lệ: gọi `SetCheckpoint("CheckpointB")`.
- Khi Death owner xác nhận nhân vật chết: gọi `Respawn()` **một lần**; nếu death animation chờ bất đồng bộ, phải có hủy/guard để không gọi lại sau khi scene unload.
- Khi cutscene bắt đầu: `FocusOn(npcTarget)`; khi kết thúc/Skip: `ReturnToPlayer()`.
- Tại cổng: `GoToScene("Dungeon", "Start")`, và Dungeon phải có marker Start.

**Phạm vi demo:** `SpawnAt` tạo instance mới nhưng chưa cài HUD/Health/Input đầy đủ. Thực tế cần **Unbind** event/target cũ, **Bind** Health/HUD/Input tới instance mới rồi mới đặt Gameplay Ready. Cờ `respawning` ngăn gọi lồng nhau khi phương thức đang chạy; **không chống death callback lặp sau khi lần respawn kết thúc**. Death owner cần state `Alive → Dying → Respawning` hoặc generation ID để chống trừ mạng hai lần.

## 5. Hồi sinh: tạo mới hay teleport?

### Tạo prefab mới

~~~text
Death hợp lệ → khóa input + guard death
    → Unbind camera/HUD/event của Player cũ
    → SetActive(false), Destroy hoặc trả pool
    → resolve checkpoint ID trong scene hiện tại
    → Instantiate Player + Initialize Health/state
    → Bind camera (snap), HUD/input
    → Gameplay Ready
~~~

`Destroy` thường có hiệu lực cuối frame; tắt Player cũ trước khi Instantiate giúp tránh hai collider/callback tham gia gameplay cùng lúc. Với object pool, `SetActive(false)` không hủy instance: cần reset input, coroutine, subscription và state khi lấy lại.

### Teleport cùng instance

Nếu giữ Player cũ, với Rigidbody2D đang còn sống:

~~~csharp
// Bên trong một controller có body, checkpoint, cameraFollow:
body.linearVelocity = Vector2.zero;
body.angularVelocity = 0f;
body.position = checkpoint.position;

// Phục hồi HP, state, jump buffer, animation/knockback tại owner.
cameraFollow.Bind(body.transform, true);
~~~

Đây là **đoạn minh họa**, không phải một file script hoàn chỉnh. Nếu game dùng Rigidbody 3D, cần API 3D tương ứng. Test **Rigidbody interpolation**, contact/trigger cũ, particle/trail world-space, camera damping và âm thanh sau teleport; nếu raycast ngay trong cùng frame sau khi đổi Transform, xem cơ chế đồng bộ physics phù hợp, không gọi `SyncTransforms` mọi frame một cách máy móc.

| Có thể giữ sau respawn | Phải reset hoặc bind lại |
| --- | --- |
| Score, checkpoint ID, trang bị/tiến độ hợp lệ. | HP, trạng thái Dead, velocity, knockback, jump buffer. |
| Lives đã trừ đúng một lần. | UI event handler, camera target, audio/VFX tạm. |
| Dữ liệu run cần dùng khi đổi scene. | Các task/coroutine gắn vào Player cũ. |

## 6. Thay đổi mục tiêu camera và Cinemachine

### Kiểm thử kiểu chuyển

| Trường hợp | Cách xử lý mong đợi |
| --- | --- |
| Player spawn tại checkpoint xa | Camera **snap/cut** hoặc fade có chủ đích; không bay qua toàn bản đồ. |
| Player → NPC cutscene | Camera blend/damping trong thời gian đã quy định. |
| NPC → Player | Camera trở về **Player instance đang active**, kể cả đã respawn trong cutscene. |
| NPC bị hủy/scene unload giữa blend | Không exception; áp dụng fallback hoặc đóng cutscene có chủ đích. |
| Teleport cùng Player Transform | Reset camera history hoặc thông báo target warp phù hợp. |

Test thêm camera confiner/giới hạn map, vị trí Player trên màn hình, độ phân giải/tỉ lệ màn hình, safe area, trạng thái khóa/mở input khi cutscene bị Skip hoặc bị chuyển scene giữa chừng. `target == null` tránh đọc Transform đã hủy nhưng **không tự biết cần đổi sang target nào**.

### Nếu dùng Cinemachine 3.1

- Unity Camera render thực có **Cinemachine Brain**; các **Cinemachine Camera** cung cấp góc nhìn.
- Follow Camera có **Tracking Target**; khi tạo Player mới phải gán lại **instance mới**, không phải prefab asset hoặc Player đã Destroy.
- Camera NPC/cutscene dùng Tracking Target riêng. **Priority** và **Brain Default/Custom Blend** điều khiển camera live và cách chuyển.
- Nếu **teleport cùng target**, API `CinemachineCore.OnTargetObjectWarped(target, positionDelta)` có thể giúp cập nhật internal state; delta là **new position − old position**. Bind Player mới là bài toán khác với warp một Player giữ nguyên.
- Nếu có nhiều Brain/output channels hoặc scene additive, xác định camera render thực sự; không mặc định Cinemachine Camera active luôn là camera live.

Tài liệu: [Follow and frame a character](https://docs.unity.cn/Packages/com.unity.cinemachine%403.1/manual/setup-follow-camera.html), [Multiple cameras and transitions](https://github.com/Unity-Technologies/com.unity.cinemachine/blob/main/com.unity.cinemachine/Documentation~/setup-multiple-cameras.md), [CinemachineCore API](https://docs.unity.cn/Packages/com.unity.cinemachine%403.1/api/Unity.Cinemachine.CinemachineCore.html).

**Khác phiên bản:** Cinemachine 2 dùng `CinemachineVirtualCamera`, `Follow` và namespace `Cinemachine`; Cinemachine 3 dùng `CinemachineCamera`, `Tracking Target` và namespace `Unity.Cinemachine`. Đối chiếu đúng phiên bản package khi triển khai.

## 7. Ca lỗi khó khi chuyển scene

| Ca | Nguy cơ | Cách phòng và kiểm thử |
| --- | --- | --- |
| Click ExitGate hai lần | Hai transition/overlay/spawn trùng. | Chặn bằng state `Leaving`; đếm số lần gọi. |
| LoadSceneAsync xong trước Player spawn | Camera bind null, HUD không Ready. | Ghi riêng Loaded → Spawned → Bound → Ready. |
| Forest Additive với Dungeon | Hai camera/AudioListener, FindWithTag chọn sai Player. | Chọn camera owner theo scene, bind trực tiếp từ spawner. |
| Death/cutscene callback chạy sau unload | Đổi target scene mới bằng object cũ. | Hủy task/event theo scene, kiểm tra owner sau await. |
| Mở Forest trực tiếp trong Editor | Thiếu Bootstrap/RunSession. | Báo lỗi rõ hoặc cung cấp bootstrap test có chủ đích. |
| Player spawn từ Addressables muộn | Camera chỉ tìm một lần trong Start. | Gọi Bind sau Instantiate hoàn tất; release handle khi lỗi thời. |
| Quay Menu nhiều lần | Static event/manager bị nhân đôi. | Kiểm tra hierarchy, unsubscribe và reset session khi đúng thời điểm. |
| FPS thấp/tạm dừng | Damping, blend/timer và input không như mong đợi. | Thử 30/60/120 FPS, Time.timeScale và skip cutscene. |

Trong code sản phẩm, cần quyết định scene nào sở hữu Camera/Brain và khi nào input được mở khóa; không chọn camera bằng `FindWithTag("MainCamera")` hay Player bằng tên một cách mù quáng khi có nhiều scene Additive.

## 8. Ma trận kiểm thử PASS/FAIL

| ID | Thao tác | Tiêu chí PASS |
| --- | --- | --- |
| S01 | Menu → Forest lần đầu | Một Player active, camera bound Player mới, đúng spawn Start. |
| S02 | Forest → Dungeon | Forest unload; Dungeon đúng marker ID, không target từ Forest. |
| S03 | Chạm ExitGate 2 lần nhanh | Một transition, không double-spawn hoặc loading overlay trùng. |
| S04 | Dungeon → Menu → Forest lặp lại | State reset/continue đúng thiết kế, không giữ HUD/camera cũ. |
| S05 | Load Forest và Dungeon Additive | Camera/AudioListener active có chủ đích, target thuộc đúng scene. |
| R01 | Chết tại CheckpointB | Player mới ở checkpoint; lives giảm đúng 1; Health và input sẵn sàng. |
| R02 | Hai death callback gần nhau | Không trừ hai lives, không spawn hai Player. |
| R03 | Respawn checkpoint rất xa | Camera snap, không kéo camera qua map; velocity cũ bị xóa. |
| R04 | Respawn giữa cutscene | Chính sách cancel/tiếp tục cutscene được tuân thủ, target cuối đúng. |
| R05 | Checkpoint ID sai hoặc trùng | Báo lỗi, không tự chọn marker bất kỳ. |
| C01 | Player → NPC → Player | Camera theo đúng target, blend theo cấu hình. |
| C02 | NPC bị Destroy trong blend | Không MissingReferenceException, có fallback đúng. |
| C03 | Teleport giữ Player instance | Không camera history gây bay qua quãng teleport. |
| C04 | Skip cutscene rồi chuyển scene | Không callback cũ thay target của scene mới. |
| C05 | Đổi aspect ratio và thiết bị | Player/camera framing và UI vẫn trong vùng cho phép. |
| P01 | 30/60/120 FPS (khi hỗ trợ) | Không lỗi logic theo frame, không jitter kéo dài. |
| P02 | Build trên thiết bị đích | Không tích tụ memory, hitch/GC quá ngân sách hoặc audio trùng. |

**Ưu tiên smoke test:** S02, R01, R03, C01 và C04; còn lại là kiểm thử hồi quy và tình huống biên.

### Ghi log và đo đúng mốc

~~~text
[Scene] Forest Leaving -> Dungeon, entry=Start
[Scene] Dungeon Loaded
[Spawn] Dungeon Player instance=..., marker=Start
[Camera] Bound to current Player, snap=true
[Ready] Dungeon accepts gameplay input
[Death] Player instance=...
[Respawn] checkpoint=CheckpointB, lives=2
[Camera] Player -> StoryFocus -> Player
~~~

`GetInstanceID()` chỉ dùng debug **trong một phiên chạy**, không lưu làm ID bền vững. Đặt `Time.realtimeSinceStartupAsDouble` vào những mốc cần tính duration, không log từng frame khi đo. Những chỉ số nên có:

- **Transition duration:** từ yêu cầu rời scene đến Ready, không chỉ thời gian LoadScene.
- **Respawn duration:** từ death hợp lệ đến Player nhận input; nếu có death animation thì ghi rõ có tính animation không.
- **Target correctness:** đúng instance/scene trong mọi mốc bind/restore.
- **Camera settle/blend:** thời gian đạt framing cho phép, với ngưỡng do sản phẩm quy định.
- **Duplicate count:** số Player, Camera, AudioListener, event subscriber sau nhiều chu kỳ.
- **FPS/p95 frame time và GC spikes:** đo bằng Unity Profiler trên bản build, đối chiếu với bản gần phát hành.

## 9. Bài thực hành: hai level và cutscene NPC

### Dữ kiện

Game platformer 2D có Menu, Forest và Dungeon. Player khởi đầu với **3 lives**, mỗi death hợp lệ tiêu thụ **1 life**. Forest có `Start` và `CheckpointB`. Cutscene NPC dài **2 giây**, camera **blend** tới NPC và trở về Player. Respawn tại CheckpointB bằng **Instantiate instance mới**, camera **snap**. Forest sang Dungeon ở marker `Start`.

Không có số liệu FPS, thời gian tải hay jitter thực đo trong đề: các giá trị đó phải được thu khi chạy game.

**Yêu cầu:**

1. Vẽ sơ đồ owner của RunSession, Player, camera, HUD và checkpoint; giải thích dữ liệu nào giữ qua scene.
2. Tạo scene, prefab, marker và script tương ứng với phần 4; log mốc Loaded, Spawned, Bound, Ready.
3. Cho Player chết một lần rồi phát lại death callback; kiểm tra lives chỉ còn **2** và đúng một Player mới.
4. Respawn ở điểm xa, quan sát camera snap và Rigidbody không giữ vận tốc cũ.
5. Chuyển camera tới NPC trong **2 giây** rồi trở về Player; thử Skip và NPC bị hủy giữa chừng.
6. Cho Player chết trong lúc NPC đang được focus; xác định quy tắc rõ: hủy cutscene để về Player mới, hoặc giữ cutscene và trả về Player mới sau khi xong.
7. Chuyển Forest → Dungeon → Menu → Forest **5 chu kỳ**, kiểm tra instance/AudioListener/camera và event subscriber có tích tụ không.
8. Thử FPS **30 và 60**, thêm 120 nếu thiết bị hỗ trợ; ghi dấu hiệu jitter và Profiler frame time.
9. Thử build trên thiết bị đích, lưu bằng chứng cho từng ca: scene, build, expected/actual, PASS/FAIL và bước tái hiện.

**Tự đối chiếu:** không còn camera trỏ Player Forest sau khi sang Dungeon; không có hai Player active; lives trừ một lần; respawn snap đúng checkpoint; camera restore đúng Player mới; cutscene bị ngắt không để callback muộn điều khiển camera; sau năm chu kỳ không tích tụ đối tượng hoặc subscription.

## 10. Ghi nhớ và tài liệu tham khảo

- Chuyển scene: giữ **ID/giá trị**, tạo object mới và bind camera/UI ở **đúng thời điểm**.
- Hồi sinh: reset velocity/HP/death state, chặn callback lặp, camera theo **đúng instance**.
- Chuyển camera: phân biệt snap và blend; có fallback nếu target bị Destroy hoặc scene unload.
- Cinemachine: kiểm tra Brain, Tracking Target, Priority, blend và warp/reset history phù hợp phiên bản.
- Kiểm thử: smoke test cả scene load, respawn, cutscene bị Skip, additive, frame rate thấp và bản build thiết bị thật.

**Tài liệu chính thức:**

1. [SceneManager.LoadScene – Unity](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.LoadScene.html) và [LoadSceneAsync](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.LoadSceneAsync.html).
2. [SceneManager.sceneLoaded – Unity 6](https://docs.unity.com/en-us/engine/6000.0/script-reference/unityengine/scenemanagement/scenemanager/sceneloaded).
3. [Object.DontDestroyOnLoad](https://docs.unity3d.com/ScriptReference/Object.DontDestroyOnLoad.html).
4. [Rigidbody2D.linearVelocity](https://docs.unity3d.com/ScriptReference/Rigidbody2D-linearVelocity.html).
5. [Cinemachine 3.1 – Follow and frame](https://docs.unity.cn/Packages/com.unity.cinemachine%403.1/manual/setup-follow-camera.html).
6. [Cinemachine 3.1 – Core API / OnTargetObjectWarped](https://docs.unity.cn/Packages/com.unity.cinemachine%403.1/api/Unity.Cinemachine.CinemachineCore.html).
7. [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html).

> Áp dụng theo đúng phiên bản Editor, Cinemachine và pipeline render của dự án. Content QA chuyên môn thuộc STEP 6.
