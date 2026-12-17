# Truyền dữ liệu giữa scene mà không giữ tham chiếu không hợp lệ

## Mục tiêu học tập

Trong Unity, mỗi **scene** thường đại diện cho một màn chơi, menu, khu vực hoặc giao diện độc lập. Khi người chơi chuyển từ `MainMenu` sang `Gameplay`, game vẫn cần giữ điểm số, số mạng còn lại, lựa chọn nhân vật hoặc vị trí checkpoint. Tuy nhiên, các **GameObject và component thuộc scene cũ có thể bị hủy khi scene được dỡ**, khiến tham chiếu từng dùng trong code không còn hợp lệ. Lỗi phổ biến là giữ một `Transform`, `Camera`, `AudioSource` hay `MonoBehaviour` của scene cũ trong singleton tồn tại xuyên scene rồi gọi lại nó sau khi tải scene mới.

Sau bài học thuộc chương **Quản lý scene** của module **GAME_UNITY**, bạn có thể:

1. Phân biệt **dữ liệu cần chuyển** với **đối tượng Unity có vòng đời gắn với scene**.
2. Giải thích sự khác nhau giữa `LoadSceneMode.Single` và `LoadSceneMode.Additive` đối với sự sống còn của tham chiếu.
3. Dùng một đối tượng trạng thái không chứa tham chiếu scene, một `MonoBehaviour` tồn tại xuyên scene bằng `DontDestroyOnLoad`, hoặc `ScriptableObject` phù hợp với yêu cầu.
4. Chuyển dữ liệu trước khi tải scene, đọc dữ liệu khi scene đích đã sẵn sàng và **liên kết lại** các đối tượng chỉ tồn tại trong scene đích.
5. Xử lý đăng ký sự kiện, khởi động lại Play Mode, duplicate singleton và tham chiếu trỏ tới đối tượng đã bị hủy.
6. Kiểm thử luồng chuyển scene, quay về menu, tải additive, spawn prefab và tải tài nguyên bất đồng bộ.

Bài áp dụng trực tiếp cho việc lập trình hành vi bằng C# và `MonoBehaviour`, tổ chức GameObject/prefab, giữ nhạc nền hợp lý, dựng giao diện, khôi phục tiến độ và tránh lỗi tài nguyên khi phát hành trò chơi trên thiết bị đích.

> **Nguyên tắc cốt lõi:** truyền **giá trị hoặc ID ổn định**, đồng thời tạo hoặc tìm lại **tham chiếu tới GameObject/component của scene hiện tại**. Đừng dùng một tham chiếu từ scene cũ làm dữ liệu trạng thái lâu dài.

---

## 1. Vì sao chuyển scene dễ tạo tham chiếu không hợp lệ?

Hãy tưởng tượng scene `Level01` có:

~~~text
Level01 (Scene)
├── Player (PlayerController, Transform)
├── Main Camera (Camera, CameraFollow)
├── LevelHUD (HealthBar, Text)
└── ExitGate (SceneExit)
~~~

Bạn đặt trong `GameSession` một biến `Transform currentPlayer` và gán nó bằng `Player.transform`. Khi gọi:

~~~csharp
using UnityEngine.SceneManagement;

SceneManager.LoadScene("Level02", LoadSceneMode.Single);
~~~

Unity thay scene hiện tại bằng `Level02`; các GameObject thuộc `Level01` thông thường sẽ bị hủy, còn `GameSession` có thể tiếp tục tồn tại nếu đã được đưa vào vùng `DontDestroyOnLoad`. Biến `currentPlayer` **không tự đổi sang Player của Level02**. Nó vẫn giữ tham chiếu tới đối tượng Unity cũ đã bị hủy.

Với kiểu dẫn xuất từ `UnityEngine.Object`, Unity có quy tắc so sánh `== null` đặc biệt: một wrapper C# còn tồn tại nhưng đối tượng native đã bị hủy thường so sánh **bằng null**. Nếu dùng tham chiếu đó như thể Player còn sống, code có thể phát sinh `MissingReferenceException` hoặc lỗi logic. `?.` và `??` của C# không luôn sử dụng cơ chế kiểm tra null đặc biệt này; với đối tượng Unity, hãy dùng kiểm tra `if (target != null)` khi cần biết đối tượng native còn tồn tại hay không.

### Phân biệt hai loại dữ liệu

| Thứ cần dùng sau chuyển scene | Có nên giữ xuyên scene? | Ví dụ |
| --- | --- | --- |
| **Giá trị nguyên thủy** | Có, nếu còn ý nghĩa trong lần chơi. | `score = 250`, `lives = 2`, `isHardMode = true`. |
| **Chuỗi/ID do gameplay quản lý** | Có, nếu đã định nghĩa rõ phạm vi và tính duy nhất. | `checkpointId = "GateB"`, `selectedSkinId = "KnightBlue"`. |
| **Dữ liệu C# thuần, serializable** | Có, theo vòng đời của kho dữ liệu chứa nó. | `RunState` có điểm, số mạng và mã checkpoint. |
| **Tham chiếu asset dùng chung** | Có thể, nếu asset vẫn được tải và vòng đời của nó được quản lý đúng. | `ScriptableObject` cấu hình, `AudioClip`, prefab asset. |
| **GameObject/component chỉ thuộc scene cũ** | **Không giữ làm tham chiếu bền vững** khi scene sẽ unload. | `Transform` của Player, `Camera`, `Slider`, `EnemyAI` trong Level01. |
| **Tác vụ, callback hoặc event có nắm đối tượng scene cũ** | Phải hủy/đăng ký lại theo vòng đời. | Delegate trỏ đến `HealthHUD`, coroutine chạy trên object bị hủy. |

Với object được tạo từ prefab trong gameplay, hãy phân biệt **prefab asset** (mẫu để tạo đối tượng) với **prefab instance** (GameObject cụ thể đang thuộc scene). Có thể dùng một asset theo quy tắc tải tài nguyên; instance cũ vẫn bị hủy khi scene của nó bị unload.

## 2. LoadSceneMode.Single, Additive và DontDestroyOnLoad

| Cơ chế | Điều gì xảy ra? | Hệ quả với tham chiếu |
| --- | --- | --- |
| `SceneManager.LoadScene(..., LoadSceneMode.Single)` | Thay các scene đang mở bằng scene được yêu cầu; dỡ scene cũ. | Các GameObject thông thường của scene cũ bị hủy; chỉ giữ được những object đã được bảo toàn đúng cách, cùng asset có vòng đời riêng. |
| `SceneManager.LoadSceneAsync(..., LoadSceneMode.Single)` | Tải scene thay thế bất đồng bộ. | Cùng nguyên tắc vòng đời như Single; **không được dùng đối tượng của scene cũ sau khi nó đã unload**. |
| `LoadSceneMode.Additive` | Tải thêm scene và giữ những scene khác đang mở. | Tham chiếu tới object ở scene cũ vẫn hợp lệ **khi object và scene đó vẫn sống**; sẽ mất hiệu lực nếu scene tương ứng bị unload. |
| `SceneManager.UnloadSceneAsync(scene)` | Dỡ scene được chỉ định. | Dọn hoặc liên kết lại mọi tham chiếu đang trỏ tới object thuộc scene ấy. |
| `DontDestroyOnLoad(gameObject)` | Giữ một GameObject gốc cùng các object con qua việc thay scene. | Có thể giữ một dịch vụ/nhạc nền xuyên scene; **không bảo toàn những object khác chỉ vì chúng được một field tham chiếu tới**. |

Một điều cần lưu ý khi dùng Additive: **scene được tải thêm không nhất thiết trở thành active scene**. `SceneManager.GetActiveScene()` không phải cách xác định tất cả scene đã load. Nếu cần một đối tượng từ scene cụ thể, dùng `Scene` đó, ID định danh rõ ràng hoặc một cơ chế đăng ký do scene quản lý.

### Hình dung vòng đời

~~~mermaid
flowchart LR
    A["MainMenu<br/>scene object: MenuUI"] -->|LoadScene Single| B["Gameplay<br/>scene object: Player, HUD"]
    S["GameSession<br/>DontDestroyOnLoad<br/>score / lives / checkpointId"] -->|đọc dữ liệu thuần| B
    A -.->|MenuUI bị hủy| X["tham chiếu MenuUI<br/>không còn hợp lệ"]
~~~

`DontDestroyOnLoad` chỉ làm việc với **root GameObject** hoặc component nằm trên root GameObject; các object con của root đó cũng được giữ. Đặt `GameSession` trên một GameObject gốc riêng để dễ kiểm soát. Nếu bạn cho cả Player, Camera, HUD của từng màn vào dưới root persistent, bạn có thể vô tình giữ các đối tượng cần dỡ, nhân bản chúng khi chuyển scene và tiêu tốn bộ nhớ.

**Không giữ nguyên cả scene chỉ để giữ vài con số.** Hãy làm cho dữ liệu được truyền nhỏ và độc lập với GameObject.

## 3. Chọn chiến lược truyền dữ liệu

Không có một phương thức duy nhất phù hợp mọi dự án. Nên chọn theo **vòng đời**, khả năng lưu trữ và nhu cầu truy cập.

| Phương án | Phù hợp nhất | Giới hạn cần chú ý |
| --- | --- | --- |
| **C# static field/service** chỉ giữ giá trị | Trạng thái nhỏ trong cùng một lần chạy ứng dụng, không phụ thuộc GameObject. | Cần quy tắc reset rõ ràng, nhất là khi Enter Play Mode không reload domain; static **không tự lưu** qua lần khởi động ứng dụng. |
| **`DontDestroyOnLoad` GameSession** | Kho trạng thái hoặc dịch vụ cần hoạt động xuyên nhiều scene; giữ nhạc nền, kết nối tồn tại lâu dài khi thực sự cần. | Phải chống duplicate, quản lý event, không vô tình giữ tham chiếu scene; cũng **không tự lưu** dữ liệu sau khi tắt game. |
| **`ScriptableObject` asset** | Cấu hình dùng chung như danh sách level, thuộc tính nhân vật, cân bằng, tham chiếu asset. | Asset không phải “save game” mặc định; sửa dữ liệu runtime không đảm bảo được ghi bền vững vào file trong build. |
| **Tham số/hàm `Initialize(data)`** | Chuyển dữ liệu trực tiếp cho prefab hoặc controller do code tạo và sở hữu. | Cần đảm bảo đúng thời điểm tạo và đối tượng đích còn sống. |
| **ID + lookup trong scene đích** | Chọn spawn point, checkpoint, cửa, đối tượng đã được đăng ký trong scene đích. | Phải kiểm tra ID có tồn tại và có bị trùng trong phạm vi quy ước không. |
| **Save JSON/PlayerPrefs/file** | Muốn dữ liệu tồn tại khi ứng dụng đóng và mở lại. | Có quản lý lỗi ghi, phiên bản save, quyền riêng tư/bảo mật; tách hẳn khỏi vòng đời scene. |

Với ví dụ nhỏ dưới đây, ta dùng **`RunState` là dữ liệu thuần**, một **`GameSession` persistent** và một **`GameplayEntry` chỉ tồn tại trong scene Gameplay**. Cách này giúp phân biệt trách nhiệm và có thể mở rộng khi dự án tăng số màn chơi.

## 4. Ví dụ hoàn chỉnh: chuyển điểm, số mạng và checkpoint

### 4.1. Bước 1 — Tạo kiểu dữ liệu độc lập với Unity object

Tạo file `RunState.cs`:

~~~csharp
using System;

[Serializable]
public sealed class RunState
{
    public int Score;
    public int Lives;
    public string EntryId;

    public RunState Copy()
    {
        return new RunState
        {
            Score = Score,
            Lives = Lives,
            EntryId = EntryId
        };
    }
}
~~~

**Vì sao không chứa `Transform PlayerTransform` hoặc `HealthBar Hud`?**

- `Score`, `Lives`, `EntryId` vẫn có nghĩa khi scene cũ không còn.
- `EntryId` là một **mã điểm xuất hiện** do game định nghĩa; scene đích chịu trách nhiệm đổi mã đó thành một `Transform` hiện có.
- `Copy()` trả một bản sao nhỏ để code khác không sửa trực tiếp object trạng thái đang được `GameSession` nắm giữ.
- `[Serializable]` khiến Unity có thể tuần tự hóa các field phù hợp khi sử dụng trong cấu trúc Unity; nó **không tự lưu ra đĩa**.

### 4.2. Bước 2 — Tạo kho trạng thái sống xuyên scene

Tạo file `GameSession.cs`:

~~~csharp
using UnityEngine;

public sealed class GameSession : MonoBehaviour
{
    public static GameSession Instance { get; private set; }

    [SerializeField]
    private RunState run = new RunState
    {
        Score = 0,
        Lives = 3,
        EntryId = "Start"
    };

    // Reset static khi bắt đầu lần chạy mới trong Editor/Player.
    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStaticState()
    {
        Instance = null;
    }

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject); // Chặn session bị nhân đôi.
            return;
        }

        if (transform.parent != null)
        {
            Debug.LogError(
                "GameSession phải nằm trên root GameObject.",
                this);
            enabled = false;
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    public void SetRun(int score, int lives, string entryId)
    {
        run.Score = Mathf.Max(0, score);
        run.Lives = Mathf.Max(0, lives);
        run.EntryId = string.IsNullOrEmpty(entryId)
            ? "Start"
            : entryId;
    }

    public RunState GetSnapshot()
    {
        return run.Copy();
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }
}
~~~

**Cấu hình Editor:**

1. Trong scene khởi động `MainMenu`, tạo một **root GameObject** tên `GameSession`, gắn script `GameSession`.
2. Không đặt nó làm con của `Canvas`, `Player`, `SceneRoot` hoặc prefab có vòng đời scene.
3. Chỉ có một `GameSession` được dự kiến khởi tạo. Nếu một scene khác vô tình có thêm bản sao, code trong `Awake` sẽ hủy object trùng.
4. Đảm bảo scene khởi động có `GameSession` được khởi tạo trước khi người chơi nhấn nút chuyển màn. Với game lớn, có thể dùng scene `Bootstrap` riêng hoặc một hệ thống khởi tạo có quy ước rõ ràng.

`[RuntimeInitializeOnLoadMethod(SubsystemRegistration)]` ở đây là lựa chọn hỗ trợ reset static giữa các lần vào Play Mode khi không reload domain; đặc biệt hữu ích trên các bản Unity 6 mới có lựa chọn Play Mode nhanh. Đây **không phải** cơ chế save dữ liệu. Nếu dự án còn các static event/dictionary riêng, chúng cũng cần chính sách reset phù hợp.

Để đơn giản, `GameSession` chỉ giữ **giá trị**. Nếu thực sự giữ nhạc nền hoặc kết nối dài hạn, đặt các component liên quan dưới root persistent và quản lý riêng thời điểm tắt/mở, bảo đảm không kéo theo Player/HUD của màn chơi.

### 4.3. Bước 3 — Ghi dữ liệu trước khi chuyển scene

Tạo file `StartGameplayButton.cs`, gắn lên GameObject chứa logic nút **Play** của Menu:

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class StartGameplayButton : MonoBehaviour
{
    public void StartGameplay()
    {
        GameSession session = GameSession.Instance;

        if (session == null)
        {
            Debug.LogError(
                "Chưa có GameSession. Kiểm tra scene khởi động.",
                this);
            return;
        }

        // Ví dụ: người chơi đã có 120 điểm, còn 2 mạng,
        // và cần xuất hiện tại checkpoint GateB.
        session.SetRun(120, 2, "GateB");

        SceneManager.LoadScene(
            "Gameplay",
            LoadSceneMode.Single);
    }
}
~~~

Liên kết `StartGameplay()` vào sự kiện **On Click** của Button (uGUI) nếu dùng nút giao diện. Cần đưa scene `Gameplay` vào **Scene List/Build Profiles** (Unity 6) hoặc **Scenes In Build/Build Settings** (Editor cũ) tương ứng với hệ thống build của dự án. Tên scene phải đúng tên dùng khi gọi tải.

**Thứ tự quan trọng:**

~~~text
MainMenu:
  Người chơi chọn Start
    ├─ GameSession.SetRun(120, 2, "GateB")
    └─ SceneManager.LoadScene("Gameplay", Single)
                       │
                       ▼
Gameplay:
  Scene mới tạo Player, HUD, SpawnPoint
    └─ GameplayEntry.Start() đọc Snapshot và gán Player vào GateB
~~~

Nếu gọi `LoadScene` rồi mới cố đọc `MenuController` hoặc `Button` để lấy dữ liệu, code dễ sai vì vòng đời object cũ đang kết thúc. Lấy và ghi **dữ liệu cần chuyển trước**.

### 4.4. Bước 4 — Chuẩn bị spawn point thuộc scene đích

Tạo `SpawnPoint.cs`:

~~~csharp
using UnityEngine;

public sealed class SpawnPoint : MonoBehaviour
{
    [SerializeField] private string entryId = "Start";

    public string EntryId => entryId;
}
~~~

Trong scene `Gameplay`:

1. Tạo hai Empty GameObject `Spawn_Start` và `Spawn_GateB`, gắn `SpawnPoint` vào mỗi object.
2. Đặt `Entry Id` lần lượt là `Start` và `GateB` trong Inspector.
3. Đặt mỗi spawn point ở vị trí/hướng nhân vật phải xuất hiện.
4. Bảo đảm **mỗi EntryId duy nhất trong phạm vi scene** mà hệ thống dùng.

### 4.5. Bước 5 — Đọc dữ liệu và liên kết lại object scene mới

Tạo `GameplayEntry.cs` và đặt nó trên một GameObject trong **scene Gameplay**:

~~~csharp
using UnityEngine;

public sealed class GameplayEntry : MonoBehaviour
{
    [SerializeField] private Transform player;
    [SerializeField] private SpawnPoint[] spawnPoints;

    private void Start()
    {
        if (player == null)
        {
            Debug.LogError(
                "GameplayEntry chưa được gán Player của scene hiện tại.",
                this);
            return;
        }

        GameSession session = GameSession.Instance;

        if (session == null)
        {
            Debug.LogError(
                "Không có GameSession. Kiểm tra luồng Bootstrap/Menu.",
                this);
            return;
        }

        RunState state = session.GetSnapshot();

        SpawnPoint destination = null;
        int matches = 0;

        foreach (SpawnPoint point in spawnPoints)
        {
            if (point == null || point.EntryId != state.EntryId)
                continue;

            destination = point;
            matches++;
        }

        if (matches != 1)
        {
            Debug.LogError(
                $"EntryId '{state.EntryId}' có {matches} điểm khớp; " +
                "yêu cầu đúng 1 SpawnPoint.",
                this);
            return;
        }

        player.SetPositionAndRotation(
            destination.transform.position,
            destination.transform.rotation);

        Debug.Log(
            $"Vào Gameplay: score={state.Score}, " +
            $"lives={state.Lives}, entry={state.EntryId}",
            this);
    }
}
~~~

**Tại sao đoạn này không giữ tham chiếu không hợp lệ?**

- `GameSession` không nắm `player` hoặc `SpawnPoint`.
- `GameplayEntry` chỉ tham chiếu các object **trong cùng scene Gameplay**, được gán qua Inspector.
- Dữ liệu duy nhất truyền từ Menu là `120`, `2` và `"GateB"`.
- Khi Gameplay unload, `GameplayEntry` cùng những tham chiếu cục bộ biến mất; `GameSession` vẫn giữ giá trị thuần để màn sau đọc.
- Nếu `EntryId` thiếu hoặc bị trùng, game báo lỗi cấu hình thay vì tự chọn một điểm bất kỳ.

**Lưu ý vật lý:** nếu Player có `Rigidbody` hoặc `Rigidbody2D` và đang tham gia simulation, việc dịch chuyển để respawn có thể cần đặt vị trí qua API của Rigidbody, reset vận tốc và đồng bộ physics theo yêu cầu. `SetPositionAndRotation` ở đây minh họa cách chuyển **tham chiếu sang scene đích**, không phải quy trình respawn vật lý đầy đủ.

### 4.6. Kiểm thử luồng hai scene

- Mở `MainMenu`, chạy Play Mode, bấm Play. Console của `GameplayEntry` phải hiển thị `score=120`, `lives=2`, `entry=GateB`.
- Kiểm tra Player xuất hiện tại `Spawn_GateB` và GameSession vẫn tồn tại sau chuyển scene.
- Tạm thêm GameSession khác trong `Gameplay` để xác nhận code chặn bản sao; kiểm tra không có hai session còn hoạt động.
- Thử đổi `EntryId` thành một mã không tồn tại; kiểm tra cảnh báo có một nguyên nhân dễ sửa, không âm thầm dịch chuyển nhân vật.
- Thử mở scene `Gameplay` **trực tiếp** trong Editor. Nếu không có Bootstrap tạo GameSession, code báo rõ thiếu phụ thuộc. Với dự án thật, cần tổ chức đường khởi tạo cho cả test scene độc lập; không che lỗi bằng cách tìm một singleton tình cờ.
- Thử trở về Menu rồi sang Gameplay lần nữa; dữ liệu chỉ reset tại thời điểm bạn **chủ động** gọi `SetRun` hoặc phương thức reset riêng, không tự reset chỉ vì màn thay đổi.

## 5. Truyền ID thay vì Transform: giải pháp cho object được spawn

Ví dụ game có nhiều loại nhân vật và prefab tạo động. Đừng đưa `Transform enemyBoss` hoặc `GameObject selectedCharacterInstance` vào một `GameSession` sống xuyên scene nếu chúng thuộc màn cũ.

Thay vào đó:

~~~text
Thông tin bền theo lần chơi:
  selectedCharacterId = "Archer"
  checkpointId = "GateB"
  currentStageId = "Forest02"
  score = 120

Scene mới:
  CharacterFactory chọn prefab theo selectedCharacterId
  Spawner tạo Player instance mới
  SpawnRegistry tìm điểm có checkpointId = GateB
  CameraFollower.Bind(player.transform)
  HUD.Bind(playerHealth)
~~~

`CharacterFactory` cần có bảng ánh xạ ID sang prefab/asset hợp lệ, dùng `SerializeField`, `ScriptableObject` catalog hoặc hệ thống quản lý tài nguyên. Khi load prefab bằng Addressables hay một cơ chế async khác, chỉ gán Camera/HUD **sau khi instance đã tạo và sẵn sàng**.

Định danh checkpoint như `GateB` cần có **quy ước phạm vi**: nếu cùng mã xuất hiện trong nhiều scene, dùng cặp `(sceneId, checkpointId)`, hoặc một ID toàn cục mà hệ thống cam kết duy nhất. Tránh lưu `Transform.GetInstanceID()` vì ID runtime không phải định danh bền vững cho lần chơi khác.

## 6. Liên kết lại object bằng sceneLoaded khi cần

Trong ví dụ trên, chính `GameplayEntry.Start` gán lại đối tượng. Đây là cách đơn giản và phù hợp nếu scene đích có controller rõ ràng. Nhưng có game dùng một dịch vụ persistent cần biết khi nào **scene mới đã load** để tìm lại các đối tượng tương ứng.

Unity cung cấp:

~~~csharp
SceneManager.sceneLoaded += HandleSceneLoaded;
SceneManager.sceneUnloaded += HandleSceneUnloaded;
~~~

Với scene được tải bằng SceneManager, `sceneLoaded` được phát **sau `OnEnable` nhưng trước `Start` của các MonoBehaviour thuộc scene vừa tải**. Vì vậy, trong callback có thể truy cập các object đã được khởi tạo/enable trong scene; **không giả định `Start` của chúng đã chạy**.

Ví dụ kiểm tra và giữ tham chiếu cục bộ theo scene hiện tại:

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneActorBinder : MonoBehaviour
{
    private Transform currentActor;
    private Scene boundScene;

    private void OnEnable()
    {
        SceneManager.sceneLoaded += OnSceneLoaded;
        SceneManager.sceneUnloaded += OnSceneUnloaded;
    }

    private void OnDisable()
    {
        SceneManager.sceneLoaded -= OnSceneLoaded;
        SceneManager.sceneUnloaded -= OnSceneUnloaded;

        currentActor = null;
        boundScene = default;
    }

    private void OnSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        if (scene.name != "Gameplay")
            return;

        currentActor = null;
        boundScene = scene;

        // Chỉ duyệt root object thuộc scene vừa load.
        // Không dựa vào Active Scene khi tải Additive.
        foreach (GameObject root in scene.GetRootGameObjects())
        {
            PlayerMarker marker =
                root.GetComponentInChildren<PlayerMarker>(true);

            if (marker == null)
                continue;

            if (currentActor != null)
            {
                Debug.LogError(
                    "Scene Gameplay có nhiều PlayerMarker.",
                    this);
                currentActor = null;
                return;
            }

            currentActor = marker.transform;
        }

        if (currentActor == null)
        {
            Debug.LogWarning(
                "Gameplay chưa có PlayerMarker để bind.",
                this);
        }
    }

    private void OnSceneUnloaded(Scene scene)
    {
        if (scene == boundScene)
        {
            currentActor = null;
            boundScene = default;
        }
    }
}
~~~

Tạo component đánh dấu:

~~~csharp
using UnityEngine;

public sealed class PlayerMarker : MonoBehaviour
{
    // Gắn vào root của một nhân vật thuộc scene Gameplay.
}
~~~

Đây là ví dụ **khi Player đã tồn tại trong scene tại thời điểm sceneLoaded**. Nếu Player được spawn muộn hoặc tải qua Addressables sau callback đó, binder phải lắng nghe thêm sự kiện `PlayerSpawned/Ready` từ spawner và gỡ đăng ký tương ứng. `sceneLoaded` không đảm bảo mọi object sinh bất đồng bộ đã có mặt.

Khi bạn cần lấy một object từ scene vừa load, dùng tham số `Scene scene` rồi duyệt `scene.GetRootGameObjects()` giúp phân biệt đúng scene, đặc biệt trong **Additive**. Ví dụ trên tìm một marker theo root; trong dự án thật, có thể mở rộng để đếm tất cả marker trong mỗi root và xác thực đúng một marker trên toàn scene.

### Quy tắc vòng đời sự kiện

- Nếu đăng ký sự kiện trong `OnEnable`, hủy đăng ký trong `OnDisable`. Không đăng ký liên tục trong `Update`.
- Dịch vụ persistent có thể tiếp tục sống sau khi scene thay đổi; callback của **scene object cũ** không nên bị giữ lại trong danh sách subscriber.
- Khi scene unload, bỏ tham chiếu các object thuộc scene đó. Đừng dùng `!= null` như một cách thay thế cho chính sách hủy/rebind.
- Với các event static hoặc event của một manager persistent, subscription trỏ tới listener scene cũ có thể khiến callback bị gọi sai và giữ managed wrapper không cần thiết, dù Unity object native đã mất.

## 7. Static state, ScriptableObject và tài nguyên: phân biệt điều gì được giữ

### 7.1. Static không phụ thuộc scene nhưng có vòng đời riêng

~~~csharp
public static class RunSelection
{
    public static string SelectedCharacterId = "Archer";
}
~~~

`RunSelection.SelectedCharacterId` sống trong vùng static của quá trình chạy C#. Nó không trực tiếp tham chiếu scene nên tránh được vấn đề Player cũ. Nhưng có hai lưu ý:

1. Static **không tự lưu bền vững** khi thoát game.
2. Trong các cấu hình **Enter Play Mode không reload domain**, giá trị static và static event có thể còn lại từ lần Play trước. Unity 6.6 trở lên thay đổi mặc định của các project mới theo hướng không reload domain; kiểm tra thiết lập của chính project và reset state rõ ràng.

Một cách reset đơn giản:

~~~csharp
using UnityEngine;

public static class RunSelection
{
    public static string SelectedCharacterId { get; private set; }

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void Reset()
    {
        SelectedCharacterId = "Archer";
    }

    public static void Choose(string id)
    {
        if (!string.IsNullOrEmpty(id))
            SelectedCharacterId = id;
    }
}
~~~

Nếu dùng static event, cần cả chính sách xóa event handler/phần đăng ký cũ. Không nhầm **reset trạng thái lúc bắt đầu một phiên Play Mode** với **khôi phục save game từ bộ nhớ lâu dài**.

### 7.2. ScriptableObject hợp với dữ liệu cấu hình chia sẻ

Ví dụ asset `CharacterCatalog` giữ danh sách ID và prefab asset:

~~~csharp
using UnityEngine;

[CreateAssetMenu(
    menuName = "Game/Character Catalog",
    fileName = "CharacterCatalog")]
public sealed class CharacterCatalog : ScriptableObject
{
    [System.Serializable]
    public sealed class Entry
    {
        public string Id;
        public GameObject Prefab; // Prefab asset, không phải instance scene.
    }

    [SerializeField] private Entry[] entries;

    public GameObject FindPrefab(string id)
    {
        if (entries == null)
            return null;

        foreach (Entry entry in entries)
        {
            if (entry != null && entry.Id == id)
                return entry.Prefab;
        }

        return null;
    }
}
~~~

Các scene có thể tham chiếu cùng một **asset ScriptableObject** cấu hình. `CharacterCatalog` giữ prefab asset dùng để **Instantiate một instance mới trong scene đích**, thay vì giữ `GameObject` instance của scene trước.

Điều quan trọng: một asset `ScriptableObject` không nên được dùng như “file save” chỉ vì nó có thể được nhiều scene tham chiếu. Thay đổi dữ liệu của asset trong Editor/Play Mode có quy tắc riêng; trong bản build, đừng giả định sửa field asset sẽ tự ghi ngược ra đĩa. Nếu muốn một trạng thái runtime có thể thay đổi độc lập với cấu hình gốc, có thể dùng **instance ScriptableObject tạo lúc chạy** và thiết lập vòng đời rõ ràng, hoặc dùng class C# thuần như `RunState`.

### 7.3. Giữ asset khác với giữ instance

| Loại | Có thể dùng qua scene? | Trách nhiệm của hệ thống |
| --- | --- | --- |
| Prefab asset | Có, nếu asset đã có sẵn hoặc tải được. | Quản lý nguồn package/Addressables và vòng đời asset. |
| Prefab instance thuộc scene vừa unload | Không còn hợp lệ. | Spawn instance mới, truyền dữ liệu cấu hình, bind lại. |
| AudioClip asset | Có thể dùng khi vẫn còn được tải. | Quản lý tải/giải phóng; tránh giữ tham chiếu đã bị giải phóng theo hệ thống quản lý tài nguyên. |
| AudioSource trên GameObject scene cũ | Không còn hợp lệ sau khi object bị hủy. | Tạo/định vị AudioSource mới hoặc đặt một music service persistent thực sự cần thiết. |
| ScriptableObject asset cấu hình | Thường có thể chia sẻ. | Không lưu trực tiếp tham chiếu runtime scene làm dữ liệu bền. |

Với tải tài nguyên bất đồng bộ, giá trị của `SceneManager.sceneLoaded` không bảo đảm thao tác tải asset của dịch vụ khác đã hoàn tất. Nếu dữ liệu chứa asset key/address, scene mới cần đợi kết quả tải/instantiate **thành công**, rồi mới gán component.

## 8. Điều gì sai khi giữ tham chiếu scene trong singleton?

Ví dụ **không nên dùng**:

~~~csharp
using UnityEngine;

public class UnsafeSession : MonoBehaviour
{
    public static UnsafeSession Instance;

    public Transform LastPlayer; // Trỏ vào Player thuộc Level01.

    private void Awake()
    {
        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    public void MovePlayer()
    {
        // Sau khi Level01 bị unload, LastPlayer
        // có thể trỏ tới Unity object đã bị hủy.
        LastPlayer.position = Vector3.zero;
    }
}
~~~

Tác hại:

- Tham chiếu `LastPlayer` không biến thành Player của Level02.
- Gọi thuộc tính của object đã bị hủy có thể báo lỗi.
- Nếu singleton đăng ký sự kiện với scene object cũ và không hủy đăng ký, callback có thể tiếp tục trỏ tới wrapper hoặc thành phần không còn sống.
- Nếu bạn cố “sửa” bằng cách gọi `DontDestroyOnLoad` cho mọi Player, Scene, Camera và HUD, các đối tượng mới có thể chồng lên đối tượng cũ, gây âm thanh trùng, camera kép, va chạm sai và tốn bộ nhớ.

Giải pháp là thay field trên manager bằng **ID/giá trị**, và truyền tham chiếu **scene hiện tại** cho hệ thống cần dùng. Nếu manager thực sự phải giữ một tham chiếu scene tạm thời, hãy **đánh dấu rõ phạm vi**, gỡ/clear khi unload, kiểm tra `target != null` và liên kết lại theo sự kiện spawn/load.

### Null trong Unity và C#

Với `UnityEngine.Object` đã bị Destroy, câu lệnh:

~~~csharp
if (cachedPlayer != null)
{
    cachedPlayer.position = Vector3.zero;
}
~~~

sử dụng phép so sánh `null` được Unity hỗ trợ. Nhưng tránh dùng:

~~~csharp
// Không dùng như phép kiểm tra hợp lệ duy nhất của Unity Object:
cachedPlayer?.SetPositionAndRotation(
    Vector3.zero, Quaternion.identity);
~~~

Vì `?.` kiểm tra null C# thông thường mà không tuân theo hoàn toàn ngữ nghĩa “Unity object đã bị hủy”. Ngoài ra, `Destroy(obj)` diễn ra theo lịch của engine; trạng thái object có thể thay đổi ở các thời điểm khác nhau trong frame. **Trách nhiệm chính là quản lý vòng đời/rebind đúng**, còn null check chỉ là lớp phòng vệ.

## 9. Scene reload, event và các trường hợp khó

### 9.1. Người chơi quay lại menu nhiều lần

Khi Gameplay → MainMenu → Gameplay, nếu mỗi scene lại chứa một `GameSession`, hãy bảo đảm cơ chế chống duplicate không xóa session gốc và không mất trạng thái khi quay lại. Trong các dự án lớn, có thể tổ chức một scene khởi động chuyên dụng bảo đảm manager được tạo đúng một lần.

Nếu “Play New Game” phải reset điểm số và số mạng, hãy có **hành động reset chủ động**. Đừng hiểu “về Menu” đồng nghĩa “bắt đầu run mới”, vì game có thể có lựa chọn Continue.

### 9.2. Tải scene Additive

Ví dụ game giữ scene `WorldRoot` (camera, persistent UI) và tải `DungeonRoom` thêm bằng Additive:

- Các object `WorldRoot` vẫn sống khi `DungeonRoom` được nạp.
- Nếu bạn unload `DungeonRoom`, mọi tham chiếu tới quái/cửa trong room đó phải được xóa/đăng ký lại.
- Khi chuyển active scene sang một room khác, không có nghĩa object đã tự chuyển nơi sở hữu scene.
- Có thể dùng `SceneManager.sceneLoaded`, `sceneUnloaded` và `scene.GetRootGameObjects()` để giới hạn lookup trong đúng scene.

Nếu một dịch vụ cần theo dõi nhiều room additive cùng lúc, quản lý **một bảng scene → tập object/ID** thay vì chỉ một biến `currentEnemy` toàn cục.

### 9.3. Player được spawn muộn

`GameplayEntry.Start()` trong ví dụ giả định Player đã có trong scene và được gán từ Inspector. Với Player sinh từ factory hoặc hệ thống mạng, hãy đổi quy trình:

~~~text
Đọc RunState (dữ liệu thuần)
       │
       ▼
Load prefab/asset (có thể async)
       │
       ▼
Instantiate Player và gán cấu hình
       │
       ▼
Spawner phát PlayerReady(PlayerController instance)
       │
       ├─ Camera.Bind(instance.transform)
       ├─ HUD.Bind(instance.Health)
       └─ Audio/Gameplay systems đăng ký cần thiết
~~~

Khi Player bị despawn/unload, spawner phát thông báo hoặc gọi unbind. Đừng để hệ thống camera/HUD âm thầm tiếp tục dùng tham chiếu cũ.

### 9.4. Coroutine và async đang chạy khi đổi scene

Coroutine gắn với một `MonoBehaviour` bị hủy khi scene unload có thể bị dừng; tác vụ bất đồng bộ dùng `Task`/UniTask/SDK có thể vẫn hoàn tất sau khi UI đã biến mất. Nếu callback về một object đã hủy, kiểm tra vòng đời chủ sở hữu và dùng cơ chế cancellation/unsubscribe thích hợp.

Không giữ callback tham chiếu tới `MenuUI` cũ trong `GameSession` để “cập nhật khi tải xong”. Nếu cần hiển thị tiến trình chuyển scene, đặt controller tiến trình trong dịch vụ tồn tại đủ lâu hoặc tổ chức scene loading riêng.

### 9.5. Tắt Domain Reload trong Unity Editor

Trong các cấu hình Play Mode không reload domain, static data và static event có thể không tự reset giữa các phiên Play. Kiểm tra **Edit > Project Settings > Editor > Enter Play Mode Settings** của dự án; đừng suy ra giá trị mặc định trên mọi bản Unity là giống nhau.

Có thể dùng `RuntimeInitializeOnLoadMethod` để reset field, hoặc cơ chế dọn static được tài liệu của đúng Editor hỗ trợ. Phải kiểm thử **nhiều lần nhấn Play/Stop** để phát hiện duplicate event và tham chiếu bị giữ từ phiên chạy trước. 

### 9.6. Lưu tiến độ qua lần chạy ứng dụng

`GameSession` và static chỉ tồn tại trong bộ nhớ của phiên chạy. Nếu muốn giữ checkpoint sau khi ứng dụng đóng, xây **Save/Load** riêng:

- Chuyển `RunState` thành dữ liệu có thể tuần tự hóa bằng JSON/format thích hợp.
- Ghi vào vị trí lưu dữ liệu bền của ứng dụng, ví dụ đường dẫn dưới `Application.persistentDataPath` khi cần file.
- Đọc/validate dữ liệu trước khi vào scene gameplay, xử lý save thiếu, lỗi hoặc khác phiên bản.
- Với giá trị đơn giản có thể dùng `PlayerPrefs`, nhưng không xem PlayerPrefs là nơi lưu dữ liệu bí mật hay cơ chế đồng bộ an toàn.

Tái tạo object trong scene đích từ dữ liệu đã đọc. **Không cố gắng tuần tự hóa nguyên `Transform` hoặc `MonoBehaviour` của một instance scene** để khôi phục nó bằng cùng con trỏ C# ở lần chạy sau.

## 10. Quy trình kiểm tra và chẩn đoán lỗi

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| `MissingReferenceException` sau khi tải màn mới | Manager giữ `Transform`/`Component` của scene đã unload. | Chuyển thành dữ liệu/ID, unbind khi scene unload, bind lại từ scene mới. |
| `NullReferenceException` trong `Start` của Gameplay | `GameSession` chưa được tạo, scene được chạy trực tiếp, hoặc field chưa gán. | Kiểm tra Bootstrap, thứ tự tạo, thông báo lỗi và Inspector. |
| Hai bản nhạc nền phát đồng thời | Duplicated persistent audio manager hoặc scene mới cũng tạo AudioSource riêng. | Chặn duplicate và phân biệt nhạc nền persistent với âm thanh scene. |
| Vào level mới nhưng spawn sai vị trí | `EntryId` sai, trùng, lookup nhầm scene hoặc spawn point chưa tồn tại. | Xác thực một ID duy nhất trong đúng scene; chờ spawn hoàn tất khi async. |
| Đã chuyển Additive nhưng lookup trả object của scene cũ | Dựa vào `GetActiveScene()` hoặc `FindWithTag` toàn cục không phân biệt nguồn. | Sử dụng `Scene` từ callback, registry theo scene hoặc tham chiếu do spawner cung cấp. |
| UI nhận sự kiện hai lần sau quay lại Menu | Listener scene cũ chưa hủy đăng ký trên event persistent/static. | Ghép `OnEnable/OnDisable`, có chính sách reset static events. |
| Play Mode lần hai có dữ liệu kỳ lạ | Domain reload tắt, static/session state chưa reset. | Reset lúc bắt đầu phiên chạy, thử Play/Stop lặp lại. |
| Code hoạt động trong Editor nhưng lỗi build | Scene không nằm trong danh sách build, asset chưa được đóng gói, thứ tự/điều kiện tải khác. | Kiểm tra Scene List/Build Profiles, asset loading và log thiết bị. |
| `DontDestroyOnLoad` không giữ được manager | GameObject không phải root, hoặc manager tự hủy do duplicate/logic lifecycle. | Đặt manager trên root, theo dõi Awake/OnDestroy và danh sách object còn sống. |
| Game tăng RAM sau nhiều lượt đổi màn | Còn object persistent không cần thiết, sự kiện/asset handle chưa giải phóng, scene additive chưa unload. | Dùng Memory Profiler/Profiler, kiểm tra thực thể còn sống và unload/release đúng nơi. |

### Checklist để review code

1. **Dữ liệu truyền đi có phụ thuộc vào scene cũ không?** Nếu có `GameObject`, `Transform`, `Component`, hãy xem lại.
2. **Ai sở hữu vòng đời của từng object?** Scene, persistent manager, asset manager hay network system?
3. **Khi scene unload, ai gỡ subscriber và clear reference?**
4. **Khi scene mới load/spawn xong, ai bind Camera/HUD/Audio/Controller với object mới?**
5. **Nếu một scene được chạy trực tiếp trong Editor, lỗi thiếu Bootstrap có dễ phát hiện không?**
6. **Nếu load Additive hoặc async, quy trình có phụ thuộc nhầm vào active scene/Start không?**
7. **Giá trị/ID được copy hoặc kiểm tra hợp lệ trước khi dùng chưa?**
8. **Có test lần Play thứ hai, quay Menu, reload cùng level và build trên thiết bị không?**

## 11. Bài thực hành

### Đề bài: chuyển từ Menu sang Level02 và trở về Menu

Bạn có project Unity gồm ba scene:

- `MainMenu`: người chơi chọn nhân vật bằng ID `"Archer"` hoặc `"Knight"`.
- `Level01`: người chơi có 340 điểm, còn 2 mạng, vừa chạm checkpoint `"EastGate"` rồi đi vào cổng.
- `Level02`: cần sinh **prefab mới** của nhân vật đã chọn tại checkpoint `"EastGate"`, gán HUD và camera vào nhân vật của scene này.

Các scene được chuyển bằng `LoadSceneMode.Single`. Những `GameObject` như `Player`, `CameraFollow`, `HUD` được coi là object thuộc từng scene. Không có yêu cầu lưu tiến độ sau khi thoát ứng dụng.

**Yêu cầu thực hiện:**

1. Định nghĩa kiểu dữ liệu C# thuần có ít nhất `CharacterId`, `Score`, `Lives`, `CheckpointId`; giải thích vì sao không đưa `Player.transform` vào dữ liệu đó.
2. Chọn cách giữ dữ liệu qua scene (static service hoặc `DontDestroyOnLoad` manager) và nêu cách chống duplicate/reset phù hợp.
3. Viết đoạn code ghi dữ liệu **trước** khi gọi `SceneManager.LoadScene("Level02", LoadSceneMode.Single)`.
4. Trong `Level02`, lấy dữ liệu và tìm điểm xuất hiện theo `CheckpointId`; tạo đúng prefab nhân vật dựa trên `CharacterId`; sau đó bind camera/HUD vào instance vừa tạo.
5. Trình bày cách xử lý khi checkpoint ID không tồn tại, hoặc có hai spawn point cùng ID.
6. Gỡ/clear những tham chiếu tới nhân vật cũ, event gameplay và asset handle liên quan khi rời scene.
7. Kiểm thử cả đường đi `MainMenu → Level01 → Level02 → MainMenu → Level02`, gồm trường hợp mở `Level02` trực tiếp để thấy hành vi thiếu bootstrap.

**Không bắt buộc dùng Addressables**; nếu dùng, ghi rõ cần chờ prefab tải và instantiate hoàn tất rồi mới bind Camera/HUD. Có thể dùng prefab asset được gán bằng Inspector để bài thực hành tập trung vào vòng đời scene.

### Tự đối chiếu

- Dữ liệu truyền giữa các scene **chỉ gồm giá trị/ID**, không chứa tham chiếu object thuộc scene cũ.
- `GameSession` (nếu có) là root persistent, không chứa `Player`/HUD/Camera của từng level dưới root này.
- Object của `Level02` được tìm/tạo **sau khi Level02 được tải**, không dựa vào tham chiếu trong `Level01`.
- `CharacterId` và `CheckpointId` có quy ước và cách xác thực; nếu thiếu hoặc trùng, có thông báo và phương án xử lý rõ ràng.
- Có cơ chế unbind/unsubscribe khi scene unload hoặc object bị despawn.
- Khi quay lại Menu, nhóm chủ động quyết định dữ liệu nào giữ, dữ liệu nào reset.
- Khi kiểm thử nhiều lần vào Play Mode, không có session duplicate hoặc static listener bị cộng dồn.
- Có log chứng minh đúng `CharacterId`, điểm, số mạng và spawn point mới trong Level02.

## 12. Ghi nhớ

**Truyền dữ liệu an toàn giữa scene là quản lý vòng đời theo đúng chủ sở hữu.** Điểm, mạng và ID có thể tồn tại xuyên màn; một `Transform` hoặc `MonoBehaviour` thuộc scene chỉ còn hợp lệ khi object native thực sự còn sống. `DontDestroyOnLoad` thích hợp cho các dịch vụ cần tồn tại; `ScriptableObject` phù hợp với asset cấu hình; `sceneLoaded/sceneUnloaded` và sự kiện từ spawner giúp liên kết lại đối tượng đúng lúc. Muốn lưu qua lần chạy ứng dụng, xây hệ thống save riêng.

Khi game mở rộng sang multiplayer, UI phức tạp, tải asset bất đồng bộ hoặc nhiều scene Additive, sự phân tách **state bền theo nghiệp vụ** với **scene object tạm thời** giúp giảm lỗi mất tham chiếu, đơn giản hóa test và cải thiện khả năng phát hành ổn định.

## Tài liệu tham khảo

1. Unity, [SceneManager — Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/scenemanagement/scenemanager): tải scene, unload scene và các sự kiện liên quan.
2. Unity, [LoadSceneMode](https://docs.unity3d.com/ScriptReference/SceneManagement.LoadSceneMode.html): so sánh Single và Additive.
3. Unity, [SceneManager.sceneLoaded — Unity 6](https://docs.unity.com/en-us/engine/6000.5/script-reference/unityengine/scenemanagement/scenemanager/sceneloaded): cách đăng ký event, quan hệ với OnEnable và Start.
4. Unity, [Event function execution order — Unity 6](https://docs.unity.com/en-us/engine/6000.3/manual/scripting/managing-update-order/execution-order): thứ tự callback khi khởi tạo/nạp scene.
5. Unity, [Object.DontDestroyOnLoad](https://docs.unity3d.com/ScriptReference/Object.DontDestroyOnLoad.html): bảo toàn root GameObject và object con qua thay scene.
6. Unity, [Object operator ==](https://docs.unity3d.com/ScriptReference/Object-operator_eq.html): cách Unity so sánh object bị hủy với null.
7. Unity, [How Unity uses serialization — Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/programming-environment/code-reload-serialization/script-serialization/how-unity-uses): dữ liệu MonoBehaviour/ScriptableObject và serialization.
8. Unity, [Direct reference asset management — Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/assets-and-media/assets-managing-runtime/assets-direct-reference): tổ chức ScriptableObject và tham chiếu asset.
9. Unity, [Enter Play mode without domain reload — Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/manual/programming-environment/code-reload-serialization/code-reload/code-reloading-editor/domain-reloading): quản lý static data/event khi thử trong Editor.
10. Unity, [RuntimeInitializeOnLoadMethodAttribute — Unity 6.7](https://docs.unity.com/en-us/engine/6000.7/script-reference/unityengine/runtimeinitializeonloadmethodattribute): điểm khởi tạo và reset state.

> Kiểm tra API, cấu hình Build Profiles và hành vi Play Mode theo **đúng phiên bản Unity Editor** của dự án. Các ví dụ code trong bài dùng lớp `UnityEngine.SceneManagement` phổ biến; những workflow tải scene/content mới của Unity 6 có thể cung cấp cơ chế địa chỉ và thông số tải bổ sung.
