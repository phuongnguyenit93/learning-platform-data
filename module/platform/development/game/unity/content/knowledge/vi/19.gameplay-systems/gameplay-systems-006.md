# Thiết kế checkpoint, hồi sinh và khởi động lại màn chơi trong Unity

Trong game platformer hoặc hành động, người chơi có thể đi qua một cột mốc, bị đánh bại rồi xuất hiện ở **checkpoint gần nhất**. Khi chọn **Restart Level**, họ lại muốn chơi từ đầu màn. Hai yêu cầu này tưởng giống nhau nhưng khác về trạng thái: checkpoint nào đang kích hoạt, vị trí spawn, máu/năng lượng, kẻ địch đã chết, vật phẩm đã nhặt và trạng thái nhiệm vụ có được giữ lại hay không?

Bài thuộc chương **Hệ thống gameplay** của **GAME_UNITY**. Ta sẽ thiết kế một hệ nhỏ kết hợp Scene, prefab, GameObject, C# và `MonoBehaviour`, Collider/CharacterController, giao diện nút Retry/Restart và vòng đời tải Scene. Ví dụ nhất quán là một game **3D một người chơi, mỗi lần chết tải lại màn rồi đặt Player ở checkpoint đã lưu trong phiên chạy**. Phần cuối chỉ ra cách mở rộng sang hồi sinh tại chỗ và lưu qua các lần mở ứng dụng.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **checkpoint**, **spawn point**, **respawn**, **retry từ checkpoint** và **restart từ đầu**.
2. Lưu **ID checkpoint ổn định** thay vì lưu tham chiếu `Transform` thuộc Scene sắp bị hủy.
3. Phân chia trách nhiệm giữa trạng thái tiến trình thuần C#, service sống qua Scene, registry các mốc trong màn và prefab nhân vật.
4. Xử lý trigger kích hoạt mốc, sự kiện chết có thể đến nhiều lần, yêu cầu tải lại Scene và vị trí spawn an toàn.
5. Xác định chính sách reset HP, input, camera, vận tốc, kẻ địch, vật phẩm và nhiệm vụ.
6. Kiểm thử tính đúng đắn khi tải lại, thay đổi ID, thiếu prefab/binding, hoặc người chơi nhấn Retry nhiều lần.

## 2. Đặt tên rõ cho các hành vi

| Hành vi | Điểm hồi sinh | Trạng thái thế giới | Ví dụ |
| --- | --- | --- | --- |
| **Kích hoạt checkpoint** | Ghi ID mốc vừa đi qua | Không tải lại Scene | Player đi qua `cp-bridge`. |
| **Respawn tại chỗ** | Điểm spawn hiện tại | **Giữ Scene đang chạy**; từng hệ phải reset thủ công | Trả Player về mốc mà không làm sống lại toàn bộ quái. |
| **Retry từ checkpoint** | Mốc đã lưu; nếu không có thì spawn đầu | **Tải lại Scene** theo mặc định của bài | Quái/vật phẩm trong Scene trở về trạng thái khởi tạo. |
| **Restart từ đầu** | Spawn đầu màn | **Xóa checkpoint của màn** rồi tải lại | Người chơi chọn “Chơi lại màn”. |
| **Continue sau khi mở ứng dụng** | Dựa trên save đã lưu bền vững | Tùy thiết kế save/load | Khác với chỉ giữ dữ liệu trong RAM. |

Không có một chuẩn reset phù hợp mọi game. Trong bài này, **Retry** giữ *chỉ ID checkpoint* khi tải lại; HP, kẻ địch và vật phẩm khởi tạo lại theo Scene/prefab. Nếu game yêu cầu “nhặt chìa khóa rồi chết vẫn giữ chìa”, phải bổ sung **progression state** riêng và khôi phục nó sau khi load; checkpoint ID một mình không thể biểu diễn điều đó.

### Hợp đồng trạng thái

~~~text
Level 01 lần đầu:
  No checkpoint -> InitialSpawn

Đi qua cp-bridge:
  levelId = "level-forest-01"
  checkpointId = "cp-bridge"

Chết -> Retry:
  giữ hai ID trong runtime service
  LoadScene(Level 01)
  registry tìm cp-bridge -> dùng RespawnAnchor
  reset Player và thế giới theo chính sách reload

Restart Level:
  xóa checkpoint của Level 01
  LoadScene(Level 01)
  registry dùng InitialSpawn
~~~

## 3. Kiến trúc: dữ liệu qua Scene, tham chiếu ở lại Scene

~~~text
RunCheckpointService       [DontDestroyOnLoad]
  └── CheckpointProgress   [levelId + checkpointId]
              |
         Load Scene
              |
              v
LevelCheckpointRegistry     [GameObject trong Scene]
  ├── InitialSpawn
  ├── CheckpointMarker(cp-bridge) -> RespawnAnchor
  ├── CheckpointMarker(cp-tower)  -> RespawnAnchor
  └── PlayerLifecycle      [prefab Player]
        ├── CharacterController
        ├── PlayerHealth
        └── Player motor / camera target
~~~

Chia trách nhiệm:

- **`CheckpointProgress`:** chỉ lưu ID màn và ID mốc; không cần Unity API, dễ unit test.
- **`RunCheckpointService`:** sở hữu tiến trình runtime, chống yêu cầu reload trùng, sống khi Scene reload bằng `DontDestroyOnLoad`.
- **`LevelCheckpointRegistry`:** biết các mốc và điểm spawn **của Scene hiện tại**; ánh xạ ID thành Transform sau khi Scene mới được tạo.
- **`CheckpointMarker`:** phát hiện Player đi vào trigger và yêu cầu kích hoạt mốc.
- **`PlayerLifecycle`:** nhận yêu cầu chết, chuyển vị trí spawn an toàn và gọi các hook reset của Player.

**Không giữ `Transform` của checkpoint trong service sống xuyên Scene**: khi Scene cũ unload, đối tượng Unity đó bị hủy. ID là dữ liệu nhỏ và bền theo cấu hình, còn `Transform` phải được tra cứu từ **registry của Scene mới**.

### 3.1. Quy ước ID

Chọn ID *ổn định do người thiết kế đặt*, ví dụ:

| Thuộc tính | Ví dụ | Quy tắc |
| --- | --- | --- |
| `levelId` | `level-forest-01` | Không đổi chỉ vì đổi tên Scene trong Editor. |
| `checkpointId` | `cp-bridge` | Duy nhất **trong level**. |
| Spawn đầu | `InitialSpawn` | Dùng khi không có checkpoint hợp lệ. |
| Anchor mốc | `CP_Bridge/RespawnAnchor` | Vị trí và hướng nhìn được author trong Scene. |

`Scene.buildIndex` có thể thay đổi khi sắp xếp Build Settings; tên GameObject cũng có thể đổi. Không dùng hai giá trị đó làm **ID save bền vững**. Trong mẫu, build index chỉ được dùng để **reload Scene hiện đang mở**.

## 4. Lớp trạng thái C# thuần: CheckpointProgress

Tạo file **`CheckpointProgress.cs`**:

~~~csharp
using System;

public sealed class CheckpointProgress
{
    public string LevelId { get; private set; }
    public string CheckpointId { get; private set; }

    public bool HasCheckpoint =>
        !string.IsNullOrEmpty(CheckpointId);

    // Trả true nếu checkpoint thực sự thay đổi.
    public bool Activate(string levelId, string checkpointId)
    {
        if (string.IsNullOrWhiteSpace(levelId))
        {
            throw new ArgumentException(
                "Level ID không hợp lệ.", nameof(levelId));
        }

        if (string.IsNullOrWhiteSpace(checkpointId))
        {
            throw new ArgumentException(
                "Checkpoint ID không hợp lệ.", nameof(checkpointId));
        }

        if (LevelId == levelId && CheckpointId == checkpointId)
        {
            return false;
        }

        LevelId = levelId;
        CheckpointId = checkpointId;
        return true;
    }

    public bool TryGetForLevel(
        string levelId, out string checkpointId)
    {
        if (HasCheckpoint &&
            string.Equals(LevelId, levelId,
                StringComparison.Ordinal))
        {
            checkpointId = CheckpointId;
            return true;
        }

        checkpointId = null;
        return false;
    }

    // Chỉ xóa khi trạng thái đang thuộc màn đó.
    public void ClearForLevel(string levelId)
    {
        if (string.Equals(LevelId, levelId,
            StringComparison.Ordinal))
        {
            LevelId = null;
            CheckpointId = null;
        }
    }
}
~~~

Trong phiên bản này, **mốc cuối cùng được kích hoạt sẽ thay mốc trước**. Nếu người chơi quay lại chạm mốc cũ, tiến trình cũng quay về mốc đó. Game tuyến tính muốn chỉ tiến lên cần thêm **thứ tự checkpoint** hoặc điều kiện nhiệm vụ để từ chối mốc thấp hơn; không nên so sánh thứ tự từ chuỗi ID kiểu `"cp-10" > "cp-2"`.

Lớp `CheckpointProgress` không lưu vị trí, camera, HP hay tham chiếu Unity. Vì vậy nó có thể được dùng trong unit test mà không cần tạo GameObject.

## 5. Service sống qua lần tải lại Scene

Tạo **`RunCheckpointService.cs`**. Đặt component này trên một GameObject `RunServices` xuất hiện khi vào màn chơi; nó tự tồn tại qua lần reload. Nếu Scene mới cũng tạo `RunServices`, bản trùng sẽ bị hủy trong `Awake`.

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class RunCheckpointService : MonoBehaviour
{
    public static RunCheckpointService Instance { get; private set; }

    private readonly CheckpointProgress progress =
        new CheckpointProgress();

    private bool reloadInProgress;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);
    }

    private void OnDestroy()
    {
        if (Instance == this)
        {
            Instance = null;
        }
    }

    public bool Activate(string levelId, string checkpointId)
    {
        return progress.Activate(levelId, checkpointId);
    }

    public bool TryGetForLevel(
        string levelId, out string checkpointId)
    {
        return progress.TryGetForLevel(levelId, out checkpointId);
    }

    // Gọi khi chết hoặc bấm Retry: GIỮ checkpoint.
    public void RetryFromCheckpoint()
    {
        ReloadActiveScene();
    }

    // Gọi khi bấm Restart: XÓA checkpoint của màn.
    public void RestartFromBeginning(string levelId)
    {
        if (reloadInProgress)
        {
            return;
        }

        progress.ClearForLevel(levelId);
        ReloadActiveScene();
    }

    private void ReloadActiveScene()
    {
        if (reloadInProgress)
        {
            return;
        }

        int buildIndex = SceneManager.GetActiveScene().buildIndex;
        if (buildIndex < 0)
        {
            Debug.LogError(
                "Scene đang mở chưa có build index hợp lệ.");
            return;
        }

        reloadInProgress = true;
        StartCoroutine(ReloadCoroutine(buildIndex));
    }

    private IEnumerator ReloadCoroutine(int buildIndex)
    {
        AsyncOperation operation = SceneManager.LoadSceneAsync(
            buildIndex, LoadSceneMode.Single);

        if (operation == null)
        {
            reloadInProgress = false;
            yield break;
        }

        yield return operation;
        reloadInProgress = false;
    }
}
~~~

**Vì sao chống reload trùng?** Máu có thể về 0 trong khi nhận nhiều hit/collision callback; người chơi cũng có thể bấm Retry liên tục. Khi `reloadInProgress` đã true, service chỉ khởi động **một lần tải Scene**. `LoadSceneAsync` giúp quá trình nạp không bắt buộc khóa toàn bộ main thread trong suốt công việc load, nhưng vẫn có thể gây spike ở bước kích hoạt Scene và không tự tạo màn hình loading/tiến độ. Nếu cần loading UI, cancellation hoặc quản lý nhiều Scene additive, hãy dùng một **scene transition service** riêng.

**Giới hạn kiến trúc:** service ví dụ giữ **một checkpoint cho một màn hiện hành** và không lưu qua lần tắt ứng dụng. Nếu chuyển giữa nhiều màn và cần nhớ checkpoint từng màn, thay `CheckpointProgress` bằng bản đồ `levelId → checkpointId` có giới hạn/serialization rõ ràng.

## 6. Registry trong Scene: tra ID thành điểm spawn

Tạo **`LevelCheckpointRegistry.cs`**:

~~~csharp
using UnityEngine;

public sealed class LevelCheckpointRegistry : MonoBehaviour
{
    [SerializeField] private string levelId = "level-forest-01";
    [SerializeField] private Transform initialSpawn;
    [SerializeField] private PlayerLifecycle player;
    [SerializeField] private CheckpointMarker[] checkpoints;

    private void Start()
    {
        if (initialSpawn == null || player == null)
        {
            Debug.LogError(
                "Level thiếu Player hoặc InitialSpawn.", this);
            return;
        }

        Transform destination = initialSpawn;
        RunCheckpointService service =
            RunCheckpointService.Instance;

        if (service != null &&
            service.TryGetForLevel(levelId, out string savedId))
        {
            Transform saved = FindSpawnAnchor(savedId);
            if (saved != null)
            {
                destination = saved;
            }
            else
            {
                Debug.LogWarning(
                    $"Không tìm thấy checkpoint '{savedId}', " +
                    "dùng InitialSpawn.", this);
            }
        }

        player.PlaceAt(destination);
    }

    public void Activate(
        CheckpointMarker marker, PlayerLifecycle actor)
    {
        if (marker == null || actor != player ||
            RunCheckpointService.Instance == null)
        {
            return;
        }

        // Chỉ chấp nhận mốc thuộc registry của màn này.
        bool registered = false;
        if (checkpoints != null)
        {
            foreach (CheckpointMarker entry in checkpoints)
            {
                if (entry == marker)
                {
                    registered = true;
                    break;
                }
            }
        }

        if (!registered || marker.SpawnAnchor == null ||
            string.IsNullOrWhiteSpace(marker.CheckpointId))
        {
            return;
        }

        bool changed = RunCheckpointService.Instance.Activate(
            levelId, marker.CheckpointId);

        if (changed)
        {
            Debug.Log(
                $"Checkpoint mới: {marker.CheckpointId}", marker);
            // Hiển thị VFX/SFX/UI "Checkpoint reached" tại đây.
        }
    }

    private Transform FindSpawnAnchor(string checkpointId)
    {
        if (checkpoints == null)
        {
            return null;
        }

        foreach (CheckpointMarker marker in checkpoints)
        {
            if (marker != null &&
                marker.CheckpointId == checkpointId)
            {
                return marker.SpawnAnchor;
            }
        }

        return null;
    }

    public void Retry()
    {
        RunCheckpointService.Instance?.RetryFromCheckpoint();
    }

    public void RestartFromBeginning()
    {
        RunCheckpointService.Instance?.RestartFromBeginning(levelId);
    }
}
~~~

Registry dùng `Start` để đặt Player sau khi các GameObject mới trong Scene đã chạy `Awake/OnEnable`. Đây là cách đơn giản cho prototype; trong sản phẩm có nhiều bootstrap/Spawner, nên **khóa gameplay cho tới khi restore xong** và có một quy trình khởi tạo rõ ràng, tránh script khác đọc vị trí hoặc HP trước khi chúng được phục hồi.

**Cần kiểm tra ID trùng trong Editor:** hai `CheckpointMarker` mang cùng ID sẽ khiến `FindSpawnAnchor` trả mốc khớp đầu tiên trong mảng, tạo lỗi khó nhận thấy. Bài không bổ sung editor validator; khi đưa vào pipeline build/CI, hãy kiểm tra ID duy nhất, anchor hợp lệ và registry của mỗi Scene.

## 7. Checkpoint trigger trong Scene

Tạo **`CheckpointMarker.cs`** trên GameObject có `Collider` 3D đặt **Is Trigger = true**:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class CheckpointMarker : MonoBehaviour
{
    [SerializeField] private string checkpointId = "cp-bridge";
    [SerializeField] private Transform respawnAnchor;
    [SerializeField] private LevelCheckpointRegistry registry;

    public string CheckpointId => checkpointId;
    public Transform SpawnAnchor => respawnAnchor;

    private void OnTriggerEnter(Collider other)
    {
        PlayerLifecycle player =
            other.GetComponentInParent<PlayerLifecycle>();

        if (player != null && !player.IsDead)
        {
            registry?.Activate(this, player);
        }
    }
}
~~~

Thiết lập một checkpoint gồm **vùng trigger** mà người chơi phải đi qua và một **RespawnAnchor** (Transform) làm điểm hồi sinh. Anchor nên ở nơi có mặt đất đủ rộng, không bị tường, cạm bẫy hay chính Collider trigger chồng lên làm kích hoạt sự kiện ngoài ý muốn.

**Điều kiện trigger:** cần cấu hình Collider, CharacterController/Rigidbody phía Player phù hợp và bật tương tác giữa các layer trong Physics Collision Matrix. `OnTriggerEnter` xảy ra qua mô phỏng vật lý; nếu đặt Player bằng teleport hoặc dùng chuyển động sai API, cần thử thực tế thay vì giả định mọi cách đi xuyên vùng đều phát sự kiện giống nhau. Game 2D phải thay bằng `Collider2D` và `OnTriggerEnter2D`.

## 8. Player: hồi sinh an toàn và reset trạng thái

Khi đặt lại vị trí cho GameObject có `CharacterController`, không nên vừa để motor dịch chuyển vừa gán vị trí tùy ý. Ví dụ dưới đây tắt tạm CharacterController, đưa Player tới anchor rồi khôi phục trạng thái component; đồng thời gọi các hook reset đã cấu hình.

Tạo interface **`IRespawnResettable.cs`**:

~~~csharp
public interface IRespawnResettable
{
    void ResetForRespawn();
}
~~~

Tạo **`PlayerLifecycle.cs`**:

~~~csharp
using UnityEngine;

public sealed class PlayerLifecycle : MonoBehaviour
{
    [SerializeField] private LevelCheckpointRegistry level;
    [SerializeField] private CharacterController controller;
    [SerializeField] private MonoBehaviour[] resetComponents;

    private bool deathRequested;
    public bool IsDead => deathRequested;

    public void Die()
    {
        // Nhiều nguồn damage vẫn chỉ yêu cầu retry một lần.
        if (deathRequested)
        {
            return;
        }

        deathRequested = true;

        if (level != null)
        {
            level.Retry();
        }
        else
        {
            Debug.LogError(
                "Player chưa gán LevelCheckpointRegistry.", this);
        }
    }

    public void PlaceAt(Transform spawn)
    {
        if (spawn == null)
        {
            return;
        }

        bool wasEnabled =
            controller != null && controller.enabled;
        if (wasEnabled)
        {
            controller.enabled = false;
        }

        transform.SetPositionAndRotation(
            spawn.position, spawn.rotation);

        if (resetComponents != null)
        {
            foreach (MonoBehaviour component in resetComponents)
            {
                if (component is IRespawnResettable resettable)
                {
                    resettable.ResetForRespawn();
                }
            }
        }

        if (wasEnabled)
        {
            controller.enabled = true;
        }

        deathRequested = false;
    }
}
~~~

Nếu motor dùng **Rigidbody 3D** thay cho CharacterController, quy trình teleport phải dùng cách điều khiển Rigidbody phù hợp, đặt lại **linear/angular velocity** và cập nhật physics ở thời điểm đúng; không dùng nguyên script CharacterController ở trên. Nếu dùng camera follow, hãy đặt lại offset/smoothing khi teleport, tránh camera trượt qua toàn bản đồ.

### Ví dụ reset HP

Tạo **`PlayerHealth.cs`** trên Player và gắn vào `resetComponents` của `PlayerLifecycle`:

~~~csharp
using UnityEngine;

[RequireComponent(typeof(PlayerLifecycle))]
public sealed class PlayerHealth : MonoBehaviour, IRespawnResettable
{
    [SerializeField, Min(1)] private int maxHealth = 100;

    private PlayerLifecycle lifecycle;
    public int CurrentHealth { get; private set; }

    private void Awake()
    {
        lifecycle = GetComponent<PlayerLifecycle>();
        ResetForRespawn();
    }

    public void TakeDamage(int amount)
    {
        if (amount <= 0 || CurrentHealth <= 0)
        {
            return;
        }

        CurrentHealth =
            Mathf.Max(0, CurrentHealth - amount);

        if (CurrentHealth == 0)
        {
            lifecycle.Die();
        }
    }

    public void ResetForRespawn()
    {
        CurrentHealth = Mathf.Max(1, maxHealth);
    }
}
~~~

Ngoài HP, một motor thường cần reset **vận tốc rơi, lực nhảy đang lưu, input buffer, combo, trạng thái animation, trạng thái invulnerability/cooldown và camera smoothing**. Chỉ reset Transform và HP là chưa đủ để bảo đảm hồi sinh không bị “nhảy tiếp”, chết ngay hoặc giữ animation cũ. Các component đó có thể triển khai `IRespawnResettable` và được đăng ký rõ trong Inspector.

### Khi nào đặt Player vào mốc?

Ở mẫu **reload toàn Scene**, Player mới đã được tạo từ prefab nên phần lớn trạng thái dùng giá trị mặc định; `PlaceAt` vẫn định vị đúng và gọi hook reset để nhất quán. Với **respawn tại chỗ**, Scene không được load lại, nên cần:

- Tạm khóa input/tấn công/collision trong lúc dịch chuyển;
- Khôi phục HP, vận tốc, animation và timer theo các hook;
- Reset các đối tượng gameplay cần reset (kẻ địch, cạm bẫy, vật phẩm) bằng một danh sách hoặc service riêng;
- Mở lại input khi Player đã ở một vị trí an toàn.

Nếu thiết kế yêu cầu “một số kẻ địch đã bị tiêu diệt vẫn chết sau respawn”, đừng reload toàn Scene như ví dụ; cần hệ **snapshot trạng thái thế giới** hoặc reset có chọn lọc.

## 9. Tải lại màn: thứ tự thực thi và các tình huống xấu

~~~text
PlayerHealth.CurrentHealth -> 0
        |
        v
PlayerLifecycle.Die()  [chỉ một lần]
        |
        v
RunCheckpointService.RetryFromCheckpoint()
        |
        v
LoadSceneAsync(currentBuildIndex, Single)
        |
        v
Scene cũ bị unload; Player/Marker cũ bị hủy
Service còn sống vì DontDestroyOnLoad
        |
        v
Scene mới: Awake/OnEnable, rồi Start
        |
        v
LevelCheckpointRegistry.Start():
  đọc checkpointId -> tìm anchor -> Player.PlaceAt()
        |
        v
Cho gameplay tiếp tục
~~~

**Lưu ý Build Settings:** Scene cần có build index hợp lệ để code mẫu reload bằng `SceneManager.LoadSceneAsync(buildIndex)`. Nếu một Scene chỉ được mở để thử trong Editor mà không được đưa vào danh sách build, hãy thêm Scene vào cấu hình build thích hợp trước khi kiểm tra chức năng reload.

**SceneLoaded và Start:** khi xây hệ bootstrap lớn hơn, có thể dùng `SceneManager.sceneLoaded` để phối hợp đối tượng mới theo vòng đời Unity. Tránh giữ listener cũ sau khi unload; đăng ký/hủy event đối xứng. Với thiết kế mẫu, `LevelCheckpointRegistry.Start()` là điểm khởi tạo sau load, nên không cần service giữ tham chiếu sang registry của Scene cũ.

### Chính sách trạng thái trong ba lựa chọn

| Thành phần | Retry từ checkpoint (mẫu) | Restart từ đầu (mẫu) | Respawn tại chỗ |
| --- | --- | --- | --- |
| Checkpoint ID | Giữ | Xóa cho level hiện tại | Giữ |
| Vị trí Player | Anchor checkpoint | InitialSpawn | Anchor checkpoint |
| HP/velocity | Giá trị khởi tạo + reset | Giá trị khởi tạo + reset | Phải reset thủ công |
| Kẻ địch/vật phẩm trong Scene | Khởi tạo lại | Khởi tạo lại | Giữ hoặc reset theo chính sách |
| Trạng thái nhiệm vụ ở service bền vững | Không tự xóa | Không tự xóa | Không tự xóa |
| Camera/UI/Input | Khởi tạo lại và bàn giao | Khởi tạo lại và bàn giao | Phải dọn/khôi phục thủ công |

Đặc biệt, **Restart từ đầu không mặc nhiên xóa nhiệm vụ, tiền tệ hay dữ liệu save**. Nếu nút được đặt tên “New Game” và thực sự phải xóa tiến trình bền vững, đó là một nghiệp vụ khác có xác nhận riêng, không được xử lý ngầm bởi một thao tác reload.

## 10. Lưu checkpoint xuyên phiên: tùy chọn mở rộng

`DontDestroyOnLoad` chỉ giữ object **trong cùng phiên ứng dụng**. Muốn sau khi tắt game mở lại vẫn hồi sinh đúng mốc, cần lưu một record có version, ID của màn, ID của checkpoint và định danh profile:

~~~csharp
using System;

[Serializable]
public sealed class CheckpointSaveRecord
{
    public int schemaVersion = 1;
    public string levelId;
    public string checkpointId;
}
~~~

Có thể dùng `JsonUtility.ToJson` và `PlayerPrefs` hoặc hệ file/save service phù hợp với dự án. **Đừng lưu trực tiếp `Transform`, instance ID hoặc build index làm khóa tiến trình**. Khi đọc:

1. Kiểm tra schema version, ID level/checkpoint và profile đang chơi.
2. Chỉ chấp nhận ID mà registry của Scene có thể ánh xạ tới anchor hợp lệ.
3. Nếu checkpoint bị xóa, đổi ID hoặc chuyển sang Scene khác, **fallback về InitialSpawn** và ghi log/hiển thị thông báo phù hợp.
4. Nếu thay đổi layout màn làm spawn nằm trong tường/hố, cần quy trình migration hoặc reset có kiểm thử.

`PlayerPrefs` không phải kho lưu an toàn cho dữ liệu nhạy cảm hay dữ liệu chống gian lận. Trong game multiplayer, server hoặc gameplay authority phải quyết định checkpoint hợp lệ; client không thể tự gửi tọa độ hồi sinh rồi yêu cầu server tin tưởng.

## 11. Kiểm thử tự động và thực tế

### 11.1. EditMode test cho tiến trình checkpoint

Tạo **`CheckpointProgressTests.cs`** trong Unity Test Framework/NUnit:

~~~csharp
using NUnit.Framework;

public sealed class CheckpointProgressTests
{
    [Test]
    public void ActivationAndRetry_UseLatestCheckpoint()
    {
        var state = new CheckpointProgress();

        Assert.IsTrue(state.Activate(
            "level-forest-01", "cp-bridge"));
        Assert.IsFalse(state.Activate(
            "level-forest-01", "cp-bridge"));
        Assert.IsTrue(state.Activate(
            "level-forest-01", "cp-tower"));

        Assert.IsTrue(state.TryGetForLevel(
            "level-forest-01", out string checkpoint));
        Assert.AreEqual("cp-tower", checkpoint);
    }

    [Test]
    public void OtherLevel_DoesNotInheritCurrentCheckpoint()
    {
        var state = new CheckpointProgress();
        state.Activate("level-forest-01", "cp-bridge");

        Assert.IsFalse(state.TryGetForLevel(
            "level-cave-02", out _));
    }

    [Test]
    public void Restart_ClearsOnlyMatchingLevel()
    {
        var state = new CheckpointProgress();
        state.Activate("level-forest-01", "cp-tower");

        state.ClearForLevel("level-cave-02");
        Assert.IsTrue(state.HasCheckpoint);

        state.ClearForLevel("level-forest-01");
        Assert.IsFalse(state.HasCheckpoint);
        Assert.IsFalse(state.TryGetForLevel(
            "level-forest-01", out _));
    }
}
~~~

Test thuần C# giúp xác minh lựa chọn và xóa checkpoint theo ID. Nó **không** xác nhận Scene được reload, trigger chạy hoặc Player không xuất hiện trong tường. Những điều đó cần PlayMode/build test.

### 11.2. Ma trận PlayMode cần kiểm tra

| Thao tác | Kết quả mong đợi |
| --- | --- |
| Vào màn lần đầu, chưa chạm mốc | Player ở `InitialSpawn`, HP đầy. |
| Chạm `cp-bridge` rồi chết | Scene load lại, Player ở anchor của `cp-bridge`. |
| Chạm `cp-tower` rồi chết | Hồi sinh tại `cp-tower` theo chính sách “mốc chạm cuối”. |
| Chết hai lần rất nhanh hoặc nhấn Retry liên tục | Chỉ một lần reload được yêu cầu. |
| Nhấn **Restart Level** sau khi đã có checkpoint | Trở về `InitialSpawn`, mốc của màn bị xóa. |
| Đổi sang level khác với ID khác | Không dùng nhầm checkpoint của level cũ. |
| Xóa mốc đã lưu khỏi registry để thử | Có cảnh báo và fallback về InitialSpawn. |
| Cấu hình trùng hai checkpoint ID | Phát hiện qua kiểm tra authoring; không phát hành khi chưa sửa. |
| Thay đổi Collider/CharacterController | Trigger chỉ kích hoạt khi cấu hình physics hợp lệ. |
| Build và chạy trên thiết bị đích | Reload hoàn tất, camera/input hoạt động, không có spike nghiêm trọng. |

## 12. Bài thực hành: hai checkpoint và hai nút Retry/Restart

### Dữ liệu tình huống

Tạo Scene `ForestLevel` với một Player, một nền và hai checkpoint:

| Vật thể | ID | Vị trí anchor minh họa |
| --- | --- | --- |
| InitialSpawn | — | `(0, 1, 0)` |
| Bridge checkpoint | `cp-bridge` | `(12, 1, 0)` |
| Tower checkpoint | `cp-tower` | `(28, 1, 0)` |

Giả định cả ba anchor đều nằm **trên bề mặt an toàn**, Y = 1 tương thích với chiều cao Player và Collider; các con số chỉ là minh họa, phải điều chỉnh theo hình học Scene.

### Các bước

1. Đưa `ForestLevel` vào cấu hình build để có build index hợp lệ. Tạo `RunServices` có `RunCheckpointService`.
2. Tạo `LevelCheckpointRegistry` trong Scene, đặt `levelId = "level-forest-01"`, kéo Player và `InitialSpawn` vào Inspector.
3. Tạo hai GameObject `CP_Bridge` và `CP_Tower` với `BoxCollider` bật **Is Trigger**, gắn `CheckpointMarker` và gán checkpoint ID, anchor, registry.
4. Điền hai marker vào mảng `checkpoints` của registry. Kiểm tra ID không trùng.
5. Trên Player, gắn `PlayerLifecycle` và `PlayerHealth`; gán `level`, `CharacterController` và `PlayerHealth` vào mảng `resetComponents`.
6. Gắn nút UI **Retry** tới `LevelCheckpointRegistry.Retry()` và nút **Restart Level** tới `RestartFromBeginning()`. Tạo nút debug gọi `PlayerHealth.TakeDamage(100)` hoặc cho Player đi qua bẫy để mô phỏng chết.
7. Chạy ba chu trình: chưa chạm checkpoint rồi chết; chạm Bridge rồi chết; chạm Tower rồi chết. Ghi nhận điểm spawn.
8. Khi đã ở Tower, nhấn **Restart Level** và xác nhận spawn trở lại InitialSpawn.
9. Thử xóa `CP_Tower` khỏi mảng registry nhưng giữ dữ liệu runtime cũ, rồi Retry; quan sát fallback/cảnh báo và đề xuất cách báo người dùng.

### Tự đối chiếu

| Tình huống | Kết quả đúng |
| --- | --- |
| Chưa có checkpoint, Retry | Spawn `(0,1,0)`. |
| Chạm Bridge, Retry | Spawn `(12,1,0)`. |
| Chạm Tower sau Bridge, Retry | Spawn `(28,1,0)`. |
| Chạm Tower rồi quay lại chạm Bridge | Theo code mẫu, Bridge lại là checkpoint mới nhất. |
| Chạm Tower, Restart từ đầu | Xóa checkpoint màn; spawn `(0,1,0)`. |
| HP 100 nhận damage 100 | HP về 0, phát một yêu cầu chết/reload. |
| Hai Collider cùng chạm checkpoint | `CheckpointProgress.Activate` trả false với mốc đang lưu; không kích hoạt sự kiện “mốc mới” lần hai. |
| Checkpoint ID được lưu nhưng marker không còn | Registry cảnh báo và fallback về `InitialSpawn`. |

### Câu hỏi tự kiểm tra

1. **Vì sao không lưu `Transform` checkpoint trong service sống qua Scene?** Vì Transform thuộc Scene cũ bị hủy khi reload; phải lưu ID và tra lại anchor của Scene mới.
2. **Vì sao Retry khác Restart?** Retry giữ mốc, Restart xóa mốc của màn rồi tải lại.
3. **Tải lại Scene có khôi phục quest/save service không?** Không tự động; những service persistent cần chính sách reset hoặc khôi phục riêng.
4. **Tại sao chỉ reset vị trí mà không reset vận tốc là nguy hiểm?** Player có thể tiếp tục rơi/nhảy theo vận tốc cũ ngay sau hồi sinh.
5. **Vì sao cần chống gọi Die/reload nhiều lần?** Một frame có thể có nhiều va chạm/hit và nhiều callback UI.

## 13. Lỗi thường gặp và hướng xử lý

| Triệu chứng | Nguyên nhân | Cách xử lý |
| --- | --- | --- |
| Luôn spawn đầu màn dù đã chạm checkpoint | Không có service bền vững, ID level khác nhau hoặc marker chưa được đăng ký. | Kiểm tra `DontDestroyOnLoad`, level ID, array registry và log Activate. |
| Spawn sai hoặc dưới mặt đất | Anchor nằm trong Collider/hố hoặc lấy vị trí trigger làm spawn. | Đặt RespawnAnchor riêng và kiểm tra vị trí an toàn. |
| Retry không tải Scene | Scene chưa ở Build Settings hoặc service không tồn tại. | Kiểm tra build index, bootstrap của RunServices và Console. |
| Hai scene dùng cùng checkpoint | ID level trùng hoặc không kiểm tra level khi tra. | Dùng stable ID duy nhất theo level. |
| Player chết ngay khi hồi sinh | HP/timer/cạm bẫy chưa reset hoặc spawn bên trong vùng gây damage. | Reset hook và chọn anchor an toàn, thêm khoảng miễn thương nếu cần. |
| Player hồi sinh rồi tiếp tục bay/rơi | Motor velocity, Rigidbody velocity hoặc input buffer còn cũ. | Reset toàn bộ motion state trước khi mở điều khiển. |
| Kẻ địch bị tiêu diệt sống lại sau Retry | Mẫu đang reload toàn Scene. | Thay chính sách bằng respawn tại chỗ hoặc snapshot world state. |
| Chọn Restart nhưng vẫn ở checkpoint | Chỉ gọi Retry mà không xóa progress. | Gọi `RestartFromBeginning(levelId)`. |
| Nút Retry bị bấm nhiều lần tạo hành vi bất thường | Không có cờ chuyển Scene. | Chặn reload trùng và vô hiệu hóa UI trong lúc load. |
| Không nhận OnTriggerEnter | Trigger/layer/body setup sai hoặc player đi qua bằng teleport. | Kiểm tra Collider, Physics Matrix và PlayMode. |
| Sau khi Scene unload vẫn còn event/camera cũ | Service persistent giữ tham chiếu Scene hoặc quên unsubscribe. | Chỉ giữ ID, dọn event subscriptions và tra reference mới sau load. |
| Tải lại màn gây đứng khung | Quá nhiều Instantiate/asset load trong lúc kích hoạt Scene. | Preload/pool phù hợp, dùng loading screen và Unity Profiler trên thiết bị đích. |

## Ghi nhớ

**Checkpoint nên được lưu bằng ID ổn định; điểm spawn là Transform thuộc Scene hiện tại.** Khi **Retry từ checkpoint**, service giữ ID, tải lại Scene rồi registry chọn RespawnAnchor; khi **Restart từ đầu**, xóa ID checkpoint của màn trước khi reload. Việc hồi sinh đúng không chỉ là chuyển `transform.position`: phải khôi phục HP, vận tốc, input, camera và trạng thái gameplay theo một chính sách rõ ràng. Tách `CheckpointProgress` thuần C# khỏi `MonoBehaviour` và vòng đời Scene giúp hệ thống dễ kiểm thử, giảm lỗi tham chiếu bị hủy và mở rộng được sang save data hoặc respawn tại chỗ.
