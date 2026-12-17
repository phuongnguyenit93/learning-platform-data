# Quản lý active scene và nơi sinh đối tượng mới trong Unity

Khi một trò chơi Unity chỉ có một Scene đang mở, bạn thường không cần quan tâm GameObject vừa tạo thuộc Scene nào. Nhưng khi game dùng **nhiều Scene đồng thời** — ví dụ một Scene giữ UI và hệ thống chung, một Scene chứa màn chơi, một Scene tải thêm khu vực bên cạnh — việc sinh nhân vật, đạn, hiệu ứng hoặc đối tượng từ prefab có thể đưa chúng vào **Scene khác với nơi bạn dự kiến**. Lỗi này thường chỉ lộ ra khi unload Scene: vật thể biến mất cùng Scene chứa nó, hoặc tồn tại quá lâu vì được sinh trong Scene không bị unload.

Bài học thuộc chương **Quản lý scene** của module **GAME_UNITY** (phát triển và phát hành trò chơi bằng Unity). Nội dung tập trung vào **active scene**, Scene sở hữu GameObject, cách đặt Scene đích khi tạo đối tượng mới bằng C# và `MonoBehaviour`, cùng hệ quả đối với cấu trúc GameObject/prefab, vòng đời, tài nguyên, ánh sáng và hiệu năng trên thiết bị đích.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **Scene đang được tải**, **active scene** và **Scene thực sự chứa một GameObject**.
2. Dùng `SceneManager.GetActiveScene()`, `SceneManager.SetActiveScene()` và `gameObject.scene` để kiểm tra trạng thái.
3. Dự đoán nơi xuất hiện của `new GameObject(...)` và `Instantiate(prefab)` trong dự án có nhiều Scene.
4. Tạo đối tượng đúng Scene với các cách: đổi active scene, **đặt parent thuộc Scene đích**, hoặc `SceneManager.MoveGameObjectToScene(...)`.
5. Chuyển active scene an toàn sau khi tải Scene bằng `LoadSceneMode.Additive`, kiểm soát thời điểm tạo đối tượng và unload.
6. Thiết kế vòng đời cho hệ thống UI, gameplay, đối tượng tạm và đối tượng cần tồn tại qua Scene; kiểm chứng bằng bài thực hành.

## 2. Ba khái niệm cần phân biệt

| Khái niệm | Câu hỏi trả lời | API kiểm tra |
| --- | --- | --- |
| **Loaded Scene** | Scene này có được nạp vào bộ nhớ/runtime và đang tham gia trò chơi không? | `scene.isLoaded`, `SceneManager.sceneCount`, `SceneManager.GetSceneAt(index)` |
| **Active Scene** | Trong các Scene đang được tải, Scene nào đang được Unity dùng làm Scene hoạt động cho những mục đích như nơi tạo GameObject mới không có parent? | `SceneManager.GetActiveScene()` |
| **Scene sở hữu GameObject** | Đối tượng này thực sự thuộc Scene nào; sẽ bị ảnh hưởng khi unload Scene nào? | `gameObject.scene` |

**Một lúc có thể có nhiều loaded Scene nhưng thường chỉ có một active Scene.** Một Scene khác vẫn được tải, hiển thị và chứa GameObject dù không active. Chuyển active Scene **không phải** thao tác bật/tắt toàn bộ đối tượng trong Scene và **không chuyển** những GameObject đã có từ Scene cũ sang Scene mới.

Ví dụ hai Scene đang tải:

~~~text
Loaded scenes
│
├── Bootstrap      [đang active]
│   ├── AudioRoot
│   └── HUDRoot
│
└── Gameplay       [đã tải, chưa active]
    ├── Environment
    └── EnemyRoot
~~~

Nếu một script bất kỳ thực hiện `Instantiate(enemyPrefab)` **mà không đặt parent**, Unity dùng **active Scene** làm nơi chứa bản sao được tạo. Trong trạng thái trên, enemy mới có thể thuộc **Bootstrap** ngay cả khi script tạo enemy nằm trên GameObject của **Gameplay**. Vì vậy, “script nằm ở Scene nào” không phải quy tắc đủ để xác định “GameObject được sinh ra thuộc Scene nào”.

### Active Scene không đồng nghĩa Scene đang được nhìn thấy

- Scene không active vẫn có GameObject, Camera, Light, AudioSource và script hoạt động theo cấu hình của chúng.
- Chọn active Scene **không tự chọn Camera** nào dùng để render và không thay đổi `Time.timeScale` hay trạng thái enabled của GameObject.
- Theo cơ chế SceneManager, active Scene còn liên quan đến **thiết lập ánh sáng/render của Scene** được dùng làm nguồn thiết lập môi trường trong các tình huống nhiều Scene. Cần kiểm tra kết quả hiển thị khi phối hợp nhiều Scene với Lighting Settings khác nhau.
- **Hierarchy của Editor** có thể hiển thị nhiều Scene cùng lúc; Scene được đánh dấu active có thể được đổi từ giao diện Editor hoặc bằng API ở runtime. Thao tác trong giao diện không thay thế việc thiết kế chính sách tạo GameObject của code.

## 3. Kiểm tra active Scene bằng C#

Để đọc thông tin Scene, cần hai namespace:

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;
~~~

Ví dụ script **`SceneInfoProbe.cs`**, gắn vào một GameObject bất kỳ:

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneInfoProbe : MonoBehaviour
{
    [ContextMenu("Log scene information")]
    private void LogSceneInformation()
    {
        Scene active = SceneManager.GetActiveScene();
        Scene owner = gameObject.scene;

        Debug.Log(
            $"Active: {active.name} | " +
            $"path: {active.path} | loaded: {active.isLoaded}",
            this);

        Debug.Log(
            $"This GameObject belongs to: {owner.name} | " +
            $"same as active: {owner == active}",
            this);

        for (int i = 0; i < SceneManager.sceneCount; i++)
        {
            Scene loadedScene = SceneManager.GetSceneAt(i);
            Debug.Log(
                $"Loaded[{i}]: {loadedScene.name}, " +
                $"path: {loadedScene.path}, " +
                $"isActive: {loadedScene == active}",
                this);
        }
    }
}
~~~

Trong Inspector, mở menu ngữ cảnh của component và chạy lệnh `Log scene information`. Gắn cùng script vào hai GameObject thuộc hai Scene khác nhau để thấy rõ:

- `SceneManager.GetActiveScene()` trả về cùng một active Scene cho cả hai script.
- `gameObject.scene` trả về Scene **riêng của mỗi GameObject**.
- `SceneManager.sceneCount` đếm những Scene đang tải, không đếm prefab asset hay số lượng GameObject.

Giá trị `Scene` là một cấu trúc đại diện Scene; `Scene.name` có thể bị **trùng** nếu dự án có hai Scene asset cùng tên. Với dữ liệu kiểm tra và lựa chọn Scene đích, dùng **đường dẫn Scene đầy đủ** khi cần phân biệt.

## 4. Nơi sinh GameObject mới

### 4.1. Tạo mà không chỉ định parent

Trong runtime, các trường hợp phổ biến sau sinh GameObject vào **active Scene**:

~~~csharp
GameObject marker = new GameObject("Marker");

GameObject enemy = Instantiate(enemyPrefab);

GameObject projectile = Instantiate(
    projectilePrefab,
    spawnPosition,
    spawnRotation);
~~~

Giả sử **Bootstrap** đang active và **Gameplay** đã tải Additive:

~~~text
Spawner (script trên một GameObject của Gameplay)
    |
    +-- Instantiate(enemyPrefab) (không chỉ định parent)
                         |
                         v
                Active Scene = Bootstrap
                         |
                         v
                Enemy thuộc Bootstrap
~~~

Ngay cả khi spawn point nằm ở Gameplay, việc truyền vị trí/rotation ở thế giới cũng **không chỉ định Scene đích**. `position` là tọa độ; nơi chứa đối tượng là quan hệ quản lý Scene.

Bạn có thể kiểm chứng sau khi tạo:

~~~csharp
GameObject spawned = Instantiate(enemyPrefab);

Debug.Log(
    $"Spawned in: {spawned.scene.name}",
    spawned);
~~~

### 4.2. Tạo với parent thuộc Scene đích

Khi bản sao mới được tạo dưới một Transform cha hiện có, hierarchy của parent xác định Scene nơi đối tượng con thuộc về. Đặt một GameObject như `EnemyRoot` trong Scene **Gameplay**, rồi:

~~~csharp
[SerializeField] private Transform enemyRoot;
[SerializeField] private GameObject enemyPrefab;

private void SpawnWithParent(Vector3 position, Quaternion rotation)
{
    if (enemyPrefab == null || enemyRoot == null)
    {
        Debug.LogError("Cần gán enemyPrefab và enemyRoot.", this);
        return;
    }

    GameObject enemy = Instantiate(
        enemyPrefab,
        position,
        rotation,
        enemyRoot);

    Debug.Log(
        $"Enemy belongs to: {enemy.scene.name}; " +
        $"parent belongs to: {enemyRoot.gameObject.scene.name}",
        enemy);
}
~~~

Đoạn trên là **thành viên trong một MonoBehaviour** (các trường `[SerializeField]`, phương thức). Cách dùng này thích hợp khi đối tượng mới cần nằm trong một nhóm có chủ đích, chẳng hạn `EnemyRoot`, `EffectRoot` hoặc `UIRoot`. Bạn còn có lợi ích tổ chức Hierarchy theo khu vực và dễ dọn dẹp toàn bộ nhánh.

**Lưu ý về Transform:** đặt parent không chỉ quyết định Scene sở hữu; nó còn tạo **quan hệ biến đổi phân cấp**. Con có thể chịu Position/Rotation/Scale của parent. Khi muốn giữ vị trí và hướng thế giới cụ thể, dùng overload `Instantiate(prefab, worldPosition, worldRotation, parent)` và kiểm tra Scale của nhóm parent. Nếu đối tượng không nên thừa hưởng một Transform bất thường, đặt nhóm parent có Transform mặc định hoặc dùng API chuyển Scene ở mục 6.

### 4.3. Đổi active Scene trước khi sinh

Nếu hệ thống sinh đối tượng luôn tạo **root GameObject** mà không có parent, có thể chọn active Scene đích trước khi tạo:

~~~csharp
Scene gameplay = SceneManager.GetSceneByPath(
    "Assets/Scenes/Gameplay.unity");

if (gameplay.IsValid() && gameplay.isLoaded &&
    SceneManager.SetActiveScene(gameplay))
{
    GameObject enemy = Instantiate(enemyPrefab);
    Debug.Log(enemy.scene.name, enemy);
}
else
{
    Debug.LogError("Gameplay chưa được tải hoặc không thể active.");
}
~~~

Đường dẫn trên chỉ là **ví dụ**; thay bằng đường dẫn thật của Scene asset trong dự án. `SceneManager.SetActiveScene(...)` trả `bool` để cho biết thao tác có thành công hay không; Scene phải **hợp lệ và đang được tải**.

**Tránh đổi active Scene liên tục như một giải pháp “đặt lại” cho mọi spawn** nếu nhiều hệ thống khác cũng đang tạo GameObject. Active Scene là **trạng thái chung ở cấp SceneManager**: code khác có thể tạo object tại thời điểm không mong muốn, đặc biệt khi có các callback tải Scene và khởi tạo. Với đối tượng cần sống trong một Scene xác định, parent rõ ràng hoặc `MoveGameObjectToScene` thường làm ý định dễ thấy hơn.

## 5. Tải nhiều Scene: Single và Additive

Unity hỗ trợ hai chế độ tải phổ biến:

| Chế độ | Ý nghĩa | Hệ quả đối với active Scene |
| --- | --- | --- |
| `LoadSceneMode.Single` | Chuyển sang Scene được tải, unload những Scene đang tải trước đó (ngoại trừ đối tượng persistent được quản lý riêng). | Scene được tải mới trở thành Scene hoạt động trong luồng chuyển thông thường. |
| `LoadSceneMode.Additive` | Nạp thêm Scene **bên cạnh** Scene đang có. | Scene mới **không tự động trở thành active**; cần gọi `SetActiveScene` khi muốn đổi đích spawn/thiết lập môi trường. |

Ví dụ tạo cấu trúc:

~~~text
Bước 1: Load Bootstrap (Single)
    Active: Bootstrap
    Loaded: Bootstrap

Bước 2: Load Gameplay (Additive)
    Active: Bootstrap
    Loaded: Bootstrap + Gameplay

Bước 3: SetActiveScene(Gameplay)
    Active: Gameplay
    Loaded: Bootstrap + Gameplay

Bước 4: Instantiate(enemyPrefab) không có parent
    Enemy thuộc: Gameplay
~~~

**Điểm dễ bỏ sót:** `LoadSceneAsync(..., Additive)` yêu cầu thời gian để hoàn tất. Không gọi `SetActiveScene` trên một Scene chưa được tải, và không mặc định callback `Awake` của các GameObject thuộc Scene vừa tải sẽ chạy **sau** khi bạn gọi `SetActiveScene`. Các callback khởi tạo của Scene mới có thể chạy trong quá trình Scene được kích hoạt, khi Scene cũ vẫn active.

### 5.1. Coroutine tải Additive rồi chuyển active

Tạo file **`AdditiveSceneBootstrapper.cs`**, gắn lên GameObject trong Scene **Bootstrap**:

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class AdditiveSceneBootstrapper : MonoBehaviour
{
    [SerializeField]
    private string gameplayScenePath = "Assets/Scenes/Gameplay.unity";

    [SerializeField] private GameObject enemyPrefab;

    private IEnumerator Start()
    {
        if (string.IsNullOrEmpty(gameplayScenePath))
        {
            Debug.LogError("Chưa cấu hình gameplayScenePath.", this);
            yield break;
        }

        Scene target = SceneManager.GetSceneByPath(gameplayScenePath);

        if (!target.IsValid() || !target.isLoaded)
        {
            AsyncOperation loading = SceneManager.LoadSceneAsync(
                gameplayScenePath,
                LoadSceneMode.Additive);

            if (loading == null)
            {
                Debug.LogError("Không bắt đầu tải được Gameplay.", this);
                yield break;
            }

            yield return loading;
            target = SceneManager.GetSceneByPath(gameplayScenePath);
        }

        if (!target.IsValid() || !target.isLoaded)
        {
            Debug.LogError("Gameplay chưa được tải thành công.", this);
            yield break;
        }

        if (!SceneManager.SetActiveScene(target))
        {
            Debug.LogError("Không đặt được Gameplay làm active Scene.", this);
            yield break;
        }

        Debug.Log($"Active Scene: {SceneManager.GetActiveScene().name}");

        if (enemyPrefab != null)
        {
            GameObject enemy = Instantiate(enemyPrefab);
            Debug.Log($"Enemy scene: {enemy.scene.name}", enemy);
        }
    }
}
~~~

Trước khi chạy, hãy thêm **Bootstrap** và **Gameplay** vào danh sách Scene của cấu hình build đang sử dụng (Build Settings hoặc Build Profiles tùy phiên bản Unity) và chỉnh đường dẫn trong Inspector cho khớp Scene asset. Mở Bootstrap rồi vào Play Mode. Lưu ý: tải bằng API SceneManager theo đường dẫn Scene ở đây giả định Scene được khai báo theo cơ chế build thông thường; khi dùng Addressables, cần theo API và cơ chế sở hữu Scene của Addressables.

Vì `yield return loading` chờ thao tác tải hoàn tất, phần sau mới lấy Scene và đổi active. Sau đó `Instantiate(enemyPrefab)` không có parent sẽ tạo enemy thuộc Gameplay.

**Cẩn thận với callback khi tải:** `Awake` và `OnEnable` của GameObject trong Gameplay thường được gọi trong quá trình tải/kích hoạt Scene, **trước khi coroutine ở Bootstrap có thể đặt Gameplay thành active**. Nếu một script trong Gameplay tạo đạn/địch ở `Awake` bằng `Instantiate(prefab)` không có parent, đối tượng đó có thể được sinh vào Bootstrap. Để tránh sai lệch, hãy cung cấp parent tại nơi spawn hoặc điều phối giai đoạn khởi tạo có hợp đồng rõ ràng. Không giả định rằng đặt active sau khi tải sẽ “sửa” Scene của các vật thể đã được tạo trước đó.

### 5.2. Dùng callback sceneLoaded khi cần điều phối

SceneManager cung cấp `sceneLoaded` để nhận thông báo khi một Scene được nạp. Có thể đăng ký và hủy đăng ký theo vòng đời của đối tượng:

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class ActiveSceneLog : MonoBehaviour
{
    private void OnEnable()
    {
        SceneManager.sceneLoaded += HandleSceneLoaded;
    }

    private void OnDisable()
    {
        SceneManager.sceneLoaded -= HandleSceneLoaded;
    }

    private void HandleSceneLoaded(Scene loaded, LoadSceneMode mode)
    {
        Debug.Log(
            $"Loaded: {loaded.name}, mode: {mode}; " +
            $"active: {SceneManager.GetActiveScene().name}",
            this);
    }
}
~~~

Thông báo `sceneLoaded` có thể được dùng để chọn active Scene hoặc kích hoạt bước khởi tạo tiếp theo. Unity thường gọi callback này **sau `OnEnable` và trước `Start`** của các đối tượng trong Scene vừa tải. Vì vậy **đặt active trong `sceneLoaded` cũng không bảo đảm mọi `Awake`/`OnEnable` trước đó đã sinh GameObject vào Scene mới**. Nếu cần kiểm soát tuyệt đối từ thời điểm tạo, ưu tiên parent thuộc Scene đích hoặc thiết kế một service spawn nhận rõ Scene đích.

## 6. Chuyển GameObject sang Scene đích

Nếu GameObject đã được sinh trong Scene khác, bạn có thể chuyển nó bằng `SceneManager.MoveGameObjectToScene`:

~~~csharp
Scene target = SceneManager.GetSceneByPath(
    "Assets/Scenes/Gameplay.unity");

GameObject objectToMove = Instantiate(enemyPrefab);

if (target.IsValid() && target.isLoaded)
{
    SceneManager.MoveGameObjectToScene(objectToMove, target);
    Debug.Log(objectToMove.scene.name, objectToMove);
}
else
{
    Debug.LogError("Gameplay chưa loaded.", this);
}
~~~

Ví dụ này là một **đoạn mã trong MonoBehaviour** có sẵn `enemyPrefab` (đã cấu hình), không phải file C# độc lập hoàn chỉnh. Trong ứng dụng thật, nên **kiểm tra Scene trước khi Instantiate** để không tạo vật thể thừa nếu Scene đích chưa sẵn sàng.

Điều kiện quan trọng của `MoveGameObjectToScene`:

- Scene đích phải **đã được tải** và hợp lệ; API không tự tải Scene.
- GameObject cần chuyển phải là **root GameObject** (không có parent). Khi chuyển root, **toàn bộ nhánh con** đi theo.
- Nếu đối tượng đang có parent, cần xử lý quan hệ cha trước, chẳng hạn `transform.SetParent(null, true)`, rồi mới chuyển.
- Chuyển Scene **không nhân bản GameObject**. Đối tượng vẫn là instance hiện tại với các component và tham chiếu hiện có, nhưng đã đổi Scene sở hữu.

Ví dụ phương thức giúp kiểm tra rõ đầu vào:

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public static class ScenePlacement
{
    public static bool TryMoveRootToScene(
        GameObject root,
        Scene destination)
    {
        if (root == null ||
            !destination.IsValid() ||
            !destination.isLoaded ||
            root.transform.parent != null)
        {
            return false;
        }

        if (root.scene == destination)
        {
            return true;
        }

        SceneManager.MoveGameObjectToScene(root, destination);
        return root.scene == destination;
    }
}
~~~

Đây là ví dụ **di chuyển root đã tồn tại**. Với những đối tượng có logic trong `Awake`/`OnEnable` cần biết Scene đích, `Instantiate` trước rồi `MoveGameObjectToScene` sau có thể **quá muộn**, vì callback của component trên prefab đã có thể chạy khi instance được tạo. Khi đó, dùng parent thuộc Scene đích ngay lúc Instantiate hoặc kiến trúc factory tạo đúng nơi từ đầu.

### 6.1. Chọn cách sinh theo yêu cầu

| Tình huống | Cách phù hợp | Lưu ý |
| --- | --- | --- |
| Hệ thống gameplay sinh nhiều enemy dưới một nhóm | `Instantiate(prefab, position, rotation, enemyRoot)` | `enemyRoot` thuộc Scene gameplay; tránh Scale/Rotation cha ngoài ý muốn. |
| Thực thể phải là root trong Scene gameplay | Đặt Gameplay active trước khi Instantiate, hoặc tạo rồi `MoveGameObjectToScene` | Có thể cần điều phối giai đoạn khởi tạo nếu prefab có script chạy sớm. |
| Vật thể đã tồn tại và cần đổi Scene quản lý | `MoveGameObjectToScene(root, target)` | Chỉ root; Scene đích đã loaded. |
| UI đặt trong Canvas của Scene UI | Instantiate với `Transform` của Canvas/UIRoot làm parent | Với UI dùng `RectTransform`, kiểm tra anchors, kích thước và layout. |
| Một service cần sống xuyên các lần đổi Scene | Quản lý vòng đời rõ ràng, cân nhắc `DontDestroyOnLoad` | Đối tượng persistent không tự trở thành active Scene; xem mục 8. |

## 7. Đổi active Scene không tự di chuyển đối tượng cũ

Giả sử cả hai Scene đang được tải:

~~~text
Trước SetActiveScene(Gameplay):
    Active = Bootstrap
    Bootstrap chứa: UI, Enemy_A
    Gameplay chứa: Ground

Sau SetActiveScene(Gameplay):
    Active = Gameplay
    Bootstrap vẫn chứa: UI, Enemy_A
    Gameplay vẫn chứa: Ground

Instantiate(Enemy_B) không parent:
    Enemy_B mới thuộc Gameplay
    Enemy_A vẫn thuộc Bootstrap
~~~

Bạn có thể kiểm tra sự khác biệt bằng:

~~~csharp
Scene beforeOwner = enemyA.scene;

SceneManager.SetActiveScene(gameplayScene);

Debug.Log(enemyA.scene == beforeOwner);
// True: chỉ đổi active Scene, không chuyển Enemy_A.
~~~

**Hệ quả khi unload:** nếu sau đó unload Gameplay, `Enemy_B` sẽ bị hủy cùng các GameObject thuộc Gameplay, còn `Enemy_A` ở Bootstrap vẫn tồn tại. Nếu unload Bootstrap, `Enemy_A` sẽ bị hủy cùng Scene cũ. Một game có cơ chế reset màn chơi nhưng vẫn thấy enemy cũ thường cần kiểm tra **Scene sở hữu lúc spawn**, không chỉ xem vị trí hiển thị trong màn chơi.

### 7.1. Quản lý active trước khi unload

Nếu cần unload một Scene đang active, hãy xác định Scene nào phải tiếp tục hoạt động và **chuyển active sang Scene còn được tải** trước khi unload. Ví dụ, chuyển từ Gameplay về Bootstrap:

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class ReturnToBootstrap : MonoBehaviour
{
    public IEnumerator UnloadGameplay(string gameplayPath)
    {
        Scene bootstrap = SceneManager.GetSceneByPath(
            "Assets/Scenes/Bootstrap.unity");
        Scene gameplay = SceneManager.GetSceneByPath(gameplayPath);

        if (!bootstrap.IsValid() || !bootstrap.isLoaded ||
            !gameplay.IsValid() || !gameplay.isLoaded)
        {
            Debug.LogError("Thiếu Scene đã tải.", this);
            yield break;
        }

        if (!SceneManager.SetActiveScene(bootstrap))
        {
            Debug.LogError("Không thể chuyển active về Bootstrap.", this);
            yield break;
        }

        AsyncOperation unloading =
            SceneManager.UnloadSceneAsync(gameplay);

        if (unloading != null)
        {
            yield return unloading;
        }
    }
}
~~~

Code là ví dụ về thứ tự thao tác. Khi gọi coroutine, phải gắn component trên GameObject **không bị unload giữa chừng**, chẳng hạn GameObject thuộc Bootstrap. Nếu component điều phối nằm trên chính Scene Gameplay sẽ bị unload, việc hủy các đối tượng của Scene có thể khiến logic đang thực hiện bị ngắt hoặc khó theo dõi.

Unload một Scene sẽ loại bỏ GameObject của Scene đó (trừ những đối tượng đã được chuyển sang Scene khác hoặc cơ chế persistent hợp lệ). **Unload Scene không bảo đảm ngay lập tức giải phóng toàn bộ asset/resource không còn được dùng**; khi cần tối ưu bộ nhớ, hãy đo bằng Profiler và dùng chính sách giải phóng tài nguyên thích hợp, chẳng hạn Addressables hoặc các API dọn asset khi có lý do rõ ràng.

## 8. DontDestroyOnLoad: vòng đời khác với active Scene

`DontDestroyOnLoad` được dùng khi một GameObject root cần tồn tại qua lần chuyển Scene thông thường, chẳng hạn bộ quản lý âm thanh, hệ thống trạng thái phiên chơi hoặc service điều phối. Unity chuyển nó vào vùng Scene nội bộ dành cho đối tượng persistent; nó không mặc nhiên thuộc Scene gameplay được tải tiếp theo.

~~~csharp
using UnityEngine;

public sealed class AudioRootLifetime : MonoBehaviour
{
    private void Awake()
    {
        // Áp dụng trên GameObject root được thiết kế để sống xuyên Scene.
        if (transform.parent != null)
        {
            Debug.LogError(
                "AudioRootLifetime phải nằm trên root GameObject.",
                this);
            return;
        }

        DontDestroyOnLoad(gameObject);
    }
}
~~~

**Lưu ý thiết kế:**

- `DontDestroyOnLoad` phù hợp cho **GameObject root** hoặc component trên root; các GameObject con đi theo root khi đối tượng được giữ lại.
- Nếu một Scene Bootstrap được tải lại, có thể xuất hiện **service trùng lặp**. Thiết kế kiểm soát instance rõ ràng và test việc chuyển qua lại nhiều lần.
- Không dùng `DontDestroyOnLoad` như giải pháp mặc định cho mọi đối tượng “bị biến mất”. Với enemy, đạn, hiệu ứng ngắn hạn, việc bị hủy khi unload đúng Scene thường là hành vi mong muốn.
- Một script đặt trên GameObject persistent nhưng thực hiện `Instantiate(prefab)` **không có parent** vẫn chịu quy tắc **active Scene** cho đối tượng mới. Việc bản thân spawner persistent không làm mọi đối tượng mà nó sinh ra persistent theo.
- Một service persistent cần tránh giữ tham chiếu không hợp lệ tới GameObject của Scene đã unload. Khi Scene mới được tải, hãy tìm hoặc nhận lại tham chiếu theo một hợp đồng khởi tạo có kiểm soát.

## 9. Mẫu kiến trúc cho trò chơi nhiều Scene

Giả sử một game dùng:

~~~text
Bootstrap (tải từ đầu, luôn loaded)
├── SessionManager
├── AudioRoot
└── HUDCanvas

Gameplay_Forest (tải Additive cho cấp độ hiện tại)
├── LevelGeometry
├── EnemyRoot
└── EffectsRoot
~~~

Có thể phân công nơi sinh như sau:

| Loại đối tượng | Nơi chứa đề xuất | Vì sao |
| --- | --- | --- |
| Kẻ địch, vật phẩm rơi, đạn ở cấp độ | `Gameplay_Forest` | Được dọn cùng cấp độ khi unload. |
| Hiệu ứng va chạm tồn tại rất ngắn | `EffectsRoot` của gameplay, hoặc pool có chủ sở hữu rõ | Kiểm soát vòng đời và chi phí tạo/hủy. |
| Giao diện HUD dùng xuyên nhiều cấp độ | `Bootstrap` | Tồn tại khi đổi cấp độ, không phụ thuộc enemy/level. |
| Audio manager dùng xuyên Scene | `Bootstrap` hoặc root persistent | Không bị khởi tạo lại một cách không chủ ý. |
| Prefab của vũ khí đang gắn nhân vật | Parent `WeaponSocket` thuộc Scene của nhân vật | Quan hệ Transform và Scene sở hữu cùng mục đích. |

**Active Scene là chính sách chung; Scene đích của từng hệ thống nên được nói rõ trong thiết kế.** Ví dụ, `EnemySpawner` giữ tham chiếu `EnemyRoot`, `HUDFactory` giữ `HUDCanvas` và `AudioManager` có chính sách vòng đời riêng. Nhờ vậy, thêm một Scene tải Additive không âm thầm thay đổi Scene chứa đối tượng của các hệ thống đang hoạt động.

### 9.1. Khi dùng object pooling

Pooling giúp tái sử dụng GameObject thay vì tạo/hủy liên tục, nhưng **không tự giải quyết quyền sở hữu Scene**. Một pool giữ đối tượng trong Bootstrap có thể làm projectile “sống sót” qua unload gameplay dù logic cấp độ mong chúng biến mất; một pool nằm dưới Gameplay có thể bị hủy khi unload. Chọn nơi chứa pool theo vòng đời mong muốn:

- **Pool theo cấp độ:** đặt root trong Scene gameplay; giải phóng toàn bộ khi unload level.
- **Pool dùng xuyên cấp độ:** đặt pool trong Scene/bootstrap persistent, nhưng phải reset trạng thái và trả object về pool khi level kết thúc.

Với pooling, khi reparent hoặc chuyển Scene của object đang tái sử dụng, hãy kiểm tra kết quả `gameObject.scene`, active state và parent thực tế; không dựa vào vị trí trên màn hình để suy ra Scene chứa object.

### 9.2. Vòng đời MonoBehaviour và thời điểm spawn

| Vị trí tạo object | Rủi ro cần xem xét |
| --- | --- |
| `Awake`/`OnEnable` của Scene được tải Additive | Active Scene có thể vẫn là Scene cũ. |
| `sceneLoaded` callback | Có thể chỉnh active trước `Start`, nhưng không thể đảo ngược những object đã sinh trong `Awake`. |
| Sau `yield return LoadSceneAsync(...)` và `SetActiveScene` | Phù hợp khi một bước điều phối tạo root GameObject sau khi Scene tải xong. |
| `Instantiate(prefab, parentInTargetScene)` | Cho phép gắn Scene sở hữu ngay theo parent, ít phụ thuộc active Scene. |
| `Instantiate` rồi `MoveGameObjectToScene` | Hữu ích cho object đã có nhưng phải chú ý callback có thể chạy **trước khi** move. |

Việc chọn thiết kế ảnh hưởng trực tiếp đến quản lý tài nguyên, vật lý và ánh sáng. Một GameObject được chuyển sang Scene khác vẫn tồn tại dưới cùng tọa độ world (khi không đồng thời đổi parent/Transform), nhưng khi Scene của nó unload hoặc khi dùng object pooling, vòng đời của nó sẽ khác.

## 10. Bài thực hành: quan sát đối tượng sinh vào Scene nào

**Mục tiêu:** tự xác nhận ba quy tắc: (1) root mới thuộc active Scene, (2) object sinh dưới parent thuộc Scene của parent, (3) đổi active Scene không chuyển object đã tồn tại.

### Chuẩn bị

1. Tạo hai Scene asset trong dự án, ví dụ **`Assets/Scenes/Bootstrap.unity`** và **`Assets/Scenes/Gameplay.unity`**.
2. Thêm cả hai Scene vào danh sách Scene được đưa vào build của cấu hình đang chạy.
3. Trong Gameplay, tạo Empty GameObject tên **`EnemyRoot`** với Transform mặc định (Position 0, Rotation 0, Scale 1).
4. Tạo một prefab Cube tên **`EnemyPrefab`**.
5. Trong Bootstrap, tạo Empty GameObject tên **`SceneLab`**, gắn script `SceneSpawnLab` bên dưới và kéo prefab vào trường `enemyPrefab`.
6. Mở **Bootstrap** làm Scene đầu tiên khi vào Play Mode. Script sẽ tải Gameplay Additive, tìm `EnemyRoot`, rồi thực hiện các thử nghiệm riêng.

### Script thực hành

Tạo file **`SceneSpawnLab.cs`**:

~~~csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneSpawnLab : MonoBehaviour
{
    [SerializeField] private string gameplayPath =
        "Assets/Scenes/Gameplay.unity";

    [SerializeField] private GameObject enemyPrefab;

    private IEnumerator Start()
    {
        if (enemyPrefab == null)
        {
            Debug.LogError("Chưa gán EnemyPrefab.", this);
            yield break;
        }

        Scene bootstrap = SceneManager.GetActiveScene();
        Debug.Log($"Start: active = {bootstrap.name}");

        Scene gameplay = SceneManager.GetSceneByPath(gameplayPath);
        if (!gameplay.IsValid() || !gameplay.isLoaded)
        {
            AsyncOperation load = SceneManager.LoadSceneAsync(
                gameplayPath, LoadSceneMode.Additive);

            if (load == null)
            {
                Debug.LogError("Không tải được Gameplay.", this);
                yield break;
            }

            yield return load;
            gameplay = SceneManager.GetSceneByPath(gameplayPath);
        }

        if (!gameplay.IsValid() || !gameplay.isLoaded)
        {
            Debug.LogError("Gameplay chưa được load.", this);
            yield break;
        }

        // A: Bootstrap vẫn active ngay sau Additive load.
        GameObject a = Instantiate(
            enemyPrefab, new Vector3(-3f, 0f, 0f),
            Quaternion.identity);
        a.name = "Enemy_A_NoParent";
        Debug.Log($"A scene = {a.scene.name}; active = " +
                  SceneManager.GetActiveScene().name, a);

        // Lấy parent thuộc Gameplay.
        Transform enemyRoot = null;
        foreach (GameObject root in gameplay.GetRootGameObjects())
        {
            if (root.name == "EnemyRoot")
            {
                enemyRoot = root.transform;
                break;
            }
        }

        if (enemyRoot == null)
        {
            Debug.LogError("Thiếu EnemyRoot trong Gameplay.", this);
            yield break;
        }

        // B: Tạo với parent trong Gameplay, dù Bootstrap active.
        GameObject b = Instantiate(
            enemyPrefab, new Vector3(0f, 0f, 0f),
            Quaternion.identity, enemyRoot);
        b.name = "Enemy_B_ParentInGameplay";
        Debug.Log($"B scene = {b.scene.name}", b);

        // C: Đổi active rồi tạo root.
        if (!SceneManager.SetActiveScene(gameplay))
        {
            Debug.LogError("Không set Gameplay active.", this);
            yield break;
        }

        GameObject c = Instantiate(
            enemyPrefab, new Vector3(3f, 0f, 0f),
            Quaternion.identity);
        c.name = "Enemy_C_AfterSetActive";

        Debug.Log($"C scene = {c.scene.name}", c);
        Debug.Log($"A still in = {a.scene.name}", a);

        // D: Chuyển root A từ Bootstrap sang Gameplay.
        SceneManager.MoveGameObjectToScene(a, gameplay);
        Debug.Log($"A after move = {a.scene.name}", a);
    }
}
~~~

Script là ví dụ thực hành trên một Scene Bootstrap đang active; không có hệ thống khác tự đổi active Scene trong khi các bước chạy. Để thử riêng hệ quả của unload, bạn có thể **tạm bỏ bước D** và unload Gameplay, rồi đối chiếu đối tượng nào còn sống ở Bootstrap. Nếu dùng tên Scene khác, đổi `gameplayPath` và tên `EnemyRoot` tương ứng.

### Dự đoán trước khi chạy

Ghi kết quả bạn nghĩ sẽ thấy trong Console và Hierarchy:

| Thời điểm | Active Scene | Scene sở hữu A | Scene sở hữu B | Scene sở hữu C |
| --- | --- | --- | --- | --- |
| Sau bước A | ? | ? | Chưa tạo | Chưa tạo |
| Sau bước B | ? | ? | ? | Chưa tạo |
| Sau bước C | ? | ? | ? | ? |
| Sau bước D | ? | ? | ? | ? |

### Đáp án tự đối chiếu

| Thời điểm | Active Scene | Scene sở hữu A | Scene sở hữu B | Scene sở hữu C |
| --- | --- | --- | --- | --- |
| Sau bước A | Bootstrap | Bootstrap | Chưa tạo | Chưa tạo |
| Sau bước B | Bootstrap | Bootstrap | Gameplay | Chưa tạo |
| Sau bước C | Gameplay | Bootstrap | Gameplay | Gameplay |
| Sau bước D | Gameplay | Gameplay | Gameplay | Gameplay |

**Giải thích:** A tạo root khi Bootstrap active; B có parent thuộc Gameplay; C tạo root sau khi `SetActiveScene`; D dùng `MoveGameObjectToScene` để **chuyển đối tượng đã tồn tại**. Bước C **không làm A đổi Scene**, chỉ thay đích tạo những root tiếp theo.

### Câu hỏi mở rộng

1. **Nếu script sinh enemy nằm trong Gameplay nhưng Bootstrap active, enemy không có parent sẽ thuộc Scene nào?** Bootstrap: nơi spawn mặc định phụ thuộc active Scene.
2. **Nếu Gameplay được LoadSceneMode.Additive, nó đã tự active chưa?** Chưa; cần chọn active khi muốn sử dụng nó cho các vai trò của active Scene.
3. **Nếu enemy đã tạo trong Bootstrap, đổi active sang Gameplay có chuyển enemy đi không?** Không. Dùng `MoveGameObjectToScene` hoặc điều chỉnh hierarchy theo thiết kế.
4. **Có thể MoveGameObjectToScene một GameObject con trực tiếp không?** API yêu cầu root. Cần tách khỏi parent hoặc di chuyển cả root với nhánh con.
5. **Vì sao nhân vật sinh trong Awake của Scene Additive có thể vào Bootstrap?** Awake có thể chạy trước khi hệ thống điều phối sau load đổi active Scene.
6. **Một spawner gắn trên DontDestroyOnLoad root có tự làm projectile được giữ qua Scene không?** Không. Projectile không có parent vẫn mặc định được sinh vào active Scene.

## 11. Những lỗi hay gặp và cách xử lý

| Hiện tượng | Nguyên nhân có thể | Cách kiểm tra và sửa |
| --- | --- | --- |
| Enemy sinh trong Scene hệ thống, không phải level | Root `Instantiate` dùng active Scene đang là Bootstrap | In `SceneManager.GetActiveScene()` và `enemy.scene`; đổi active đúng thời điểm hoặc dùng parent/Move. |
| Sau unload level, projectile vẫn còn | Projectile được tạo trong Scene khác | Kiểm tra Scene sở hữu của projectile; thiết kế pool/parent theo vòng đời level. |
| `SetActiveScene` trả `false` | Scene đích chưa được tải hoặc không hợp lệ | Chờ load hoàn tất; kiểm tra `IsValid()` và `isLoaded`. |
| Script đã chọn active mới nhưng object của `Awake` vẫn sai Scene | Callback spawn chạy sớm hơn bước đổi active | Tạo với parent trong Scene đích hoặc điều phối spawn sau khi active được chọn. |
| `MoveGameObjectToScene` không hoạt động đúng | GameObject chưa là root hoặc Scene đích chưa loaded | Tách parent và kiểm tra scene trước khi move. |
| Spawn vào parent khiến object bị lệch vị trí/kích thước | Scale/Rotation của parent ảnh hưởng Transform của con | Dùng đúng overload worldPosition/worldRotation và parent có Transform được kiểm soát. |
| Không tìm được Scene bằng tên | Nhiều Scene cùng tên hoặc chưa tải | Ưu tiên `GetSceneByPath` với đường dẫn chính xác, kiểm tra loaded. |
| UI bị hủy khi đổi Scene | Canvas/nhánh UI thuộc Scene bị unload | Đặt UI cần dùng xuyên cấp độ vào Bootstrap/persistent theo thiết kế. |
| Audio manager xuất hiện hai lần | Service persistent được tạo lại mỗi lần load Bootstrap | Thiết kế kiểm tra instance và chính sách vòng đời rõ ràng. |
| Runtime load Scene thất bại | Scene chưa được khai báo trong cấu hình build hoặc đường dẫn sai | Kiểm tra danh sách Scene dùng cho build và API quản lý asset hiện tại. |
| FPS tụt khi load/unload liên tục | Tạo/hủy nhiều object, tải asset, GC hoặc cập nhật hierarchy | Dùng Profiler đo CPU/Memory/GC và lựa chọn async loading, pooling phù hợp. |

## 12. Nguyên tắc thực hành khi xây dựng trò chơi

- **Định nghĩa Scene chịu trách nhiệm** cho từng nhóm đối tượng: gameplay, UI, âm thanh, hiệu ứng, pool và đối tượng persistent.
- **Chọn active Scene có chủ đích** sau khi tải Additive; kiểm tra `SetActiveScene` có thành công.
- **Truyền parent thuộc Scene đích** khi object cần có quan hệ hierarchy rõ ràng. Khi parent không phù hợp, dùng root và `MoveGameObjectToScene` ở thời điểm hợp lý.
- **Kiểm tra `gameObject.scene`** trong log, thay vì suy luận từ vị trí world hoặc Scene chứa script tạo ra nó.
- **Tính đến callback `Awake`/`OnEnable`** khi khởi tạo prefab: đổi Scene sau Instantiate không thay đổi sự thật rằng code khởi tạo đã chạy.
- **Unloading theo vòng đời sản phẩm:** Scene gameplay chứa đối tượng cấp độ; Scene/persistent root giữ dịch vụ xuyên cấp độ. Đảm bảo tham chiếu không trỏ tới các object đã bị hủy.
- **Đo trên thiết bị đích** bằng Unity Profiler khi nhiều Scene, prefab, vật lý, hình ảnh và âm thanh cùng hoạt động. Nơi chứa object giúp kiểm soát vòng đời, nhưng không tự động tối ưu CPU hoặc bộ nhớ.

## Ghi nhớ

**Loaded Scene** là Scene đã nạp; **active Scene** là Scene mà Unity dùng làm đích mặc định cho GameObject mới không có parent; **`gameObject.scene`** cho biết GameObject thực sự thuộc Scene nào. `LoadSceneMode.Additive` cho phép nhiều Scene cùng tồn tại nhưng Scene mới **không tự active**. `SetActiveScene` chỉ đổi Scene hoạt động, **không chuyển** object cũ. Để tạo object đúng nơi, hãy dùng **parent thuộc Scene đích**, chọn active Scene đúng thời điểm hoặc `MoveGameObjectToScene` cho **root GameObject** đã tồn tại. Thiết kế này quyết định object bị dọn ở lần unload nào và giúp các hệ thống gameplay, UI, âm thanh, prefab và tài nguyên vận hành nhất quán.
