# Kiểm tra tham chiếu, dữ liệu tạm và tài nguyên khi gỡ scene trong Unity

## 1. Mục tiêu và bối cảnh

Trong một game Unity, người chơi có thể chuyển từ menu sang màn chơi, từ khu vực A sang khu vực B, hoặc chơi lại level sau khi thất bại. Khi đó, lập trình viên thường gọi `SceneManager.UnloadSceneAsync`, tải scene mới bằng `LoadSceneMode.Single`, hoặc quản lý nhiều scene theo chế độ `Additive`. Scene có thể biến mất khỏi Hierarchy, nhưng **điều này không đồng nghĩa mọi tham chiếu C#, dữ liệu phiên chơi và asset trong bộ nhớ đều tự biến mất**.

Ví dụ: scene `Level_Forest` có kẻ địch, âm thanh và prefab vật phẩm. Scene `Bootstrap` giữ `GameSession` để quản lý điểm. Khi gỡ `Level_Forest`, các GameObject thuộc scene bị hủy, nhưng một danh sách tham chiếu trong `GameSession` vẫn có thể giữ lại các **wrapper C# đã trỏ tới đối tượng Unity bị hủy**. Event tĩnh có thể giữ các đối tượng managed không còn cần thiết. Texture, AudioClip hoặc prefab asset có thể vẫn ở bộ nhớ nếu còn tham chiếu hợp lệ hoặc chưa được giải phóng theo cơ chế quản lý tài nguyên.

Trong chương **Quản lý scene** của module `GAME_UNITY`, bài này giúp bạn:

- Phân biệt **scene instance**, **GameObject/component**, **tham chiếu C#**, **dữ liệu tạm** và **asset**.
- Kiểm tra trạng thái scene trước và sau khi gỡ, hiểu đúng các callback vòng đời thường gặp.
- Phát hiện tham chiếu không còn hợp lệ, event subscription và GameObject được tạo vào sai scene.
- Giữ lại đúng dữ liệu gameplay cần dùng sau khi chuyển scene, đồng thời hủy dữ liệu chỉ có giá trị trong scene cũ.
- Sử dụng cách gỡ scene phù hợp với `SceneManager` và tài nguyên được quản lý bởi Addressables.
- Đo bộ nhớ và xác nhận việc dọn dẹp bằng Play Mode, Console và công cụ profiling.

## 2. Gỡ scene thực sự làm gì?

### 2.1. Scene là một đơn vị tổ chức đối tượng đang được tải

Một scene được tải chứa các GameObject gốc và những đối tượng con trong Hierarchy. Trong Unity, bạn có thể nhận đối tượng `Scene` bằng `SceneManager.GetSceneByName`, kiểm tra `scene.IsValid()` và `scene.isLoaded`, hoặc xem `SceneManager.sceneCount` và `SceneManager.GetSceneAt(index)`.

Hai chế độ tải phổ biến:

| Thao tác | Hành vi thường gặp | Lưu ý khi dọn dẹp |
| --- | --- | --- |
| `SceneManager.LoadSceneAsync(name, LoadSceneMode.Single)` | Tải scene đích và thay thế các scene đang được tải theo chế độ Single | Những đối tượng có `DontDestroyOnLoad` được xử lý riêng; cần lưu dữ liệu cần giữ trước khi thay scene |
| `SceneManager.LoadSceneAsync(name, LoadSceneMode.Additive)` | Bổ sung scene mới bên cạnh các scene đang tải | Các scene có thể cùng tồn tại; phải quyết định scene nào cần gỡ |
| `SceneManager.UnloadSceneAsync(scene)` | Gỡ một scene đã tải và hủy những GameObject thuộc scene đó | Không phải lệnh bảo đảm giải phóng toàn bộ asset đã dùng trong scene |
| `Destroy(gameObject)` | Hủy một GameObject cụ thể theo vòng đời Unity | Không tự gỡ scene chứa đối tượng đó |
| `Resources.UnloadUnusedAssets()` | Thử giải phóng những asset Unity không còn được tham chiếu | Có chi phí; không thay thế việc gỡ scene hay quản lý handle tài nguyên |

`UnloadSceneAsync` là thao tác **bất đồng bộ**. Bạn nhận về `AsyncOperation` và nên chờ thao tác hoàn tất trước khi xác minh rằng scene đã biến mất khỏi danh sách scene đang tải. Unity không cho gỡ **scene duy nhất còn đang được tải**: trong mẫu chuyển scene additive, cần giữ một scene `Bootstrap` (hoặc scene khác) đang tải.

### 2.2. Phân biệt bốn lớp dữ liệu

| Thành phần | Ví dụ | Sau khi gỡ `Level_Forest` |
| --- | --- | --- |
| **GameObject instance trong Level_Forest** | `Enemy`, `Loot`, `LevelRoot` | Bị hủy cùng scene, nếu thực sự thuộc scene này |
| **Object tham chiếu từ C#** | `GameSession.lastEnemy` trỏ đến `Enemy` | Biến/field vẫn tồn tại trong manager sống lâu hơn; tham chiếu tới Unity Object đã hủy có thể so sánh bằng `== null` |
| **Dữ liệu managed trong manager còn sống** | `score`, `checkpointId`, `List<int> collectedIds` | Vẫn giữ nếu chính manager còn sống và bạn không reset |
| **Asset gốc** | Prefab asset, Texture2D, Material, AudioClip, ScriptableObject | Có thể còn trong bộ nhớ tùy tham chiếu và cơ chế tải/giải phóng; không đồng nhất với instance GameObject |

`DontDestroyOnLoad` chuyển đối tượng đủ điều kiện sang vùng tồn tại riêng để nó sống qua các lần chuyển scene. Khi một đối tượng như `AudioManager`, `GameSession` hoặc con của root persistent được giữ lại, gỡ scene gốc không hủy đối tượng đó. Vì vậy, phải xem **quyền sở hữu và vòng đời** của từng đối tượng, không chỉ tên scene mà nó được tạo ra lúc đầu.

### 2.3. Scene chứa GameObject mới tạo có thể khác scene bạn nghĩ

Với workflow additive, `SceneManager.GetActiveScene()` quyết định nơi nhận các GameObject mới được tạo mà không gắn với parent cụ thể. Ví dụ, bạn tải `Level_Forest` additively trong khi `Bootstrap` vẫn là active scene. Nếu gọi `Instantiate(enemyPrefab)` và không chọn parent hoặc chuyển scene, instance mới có thể thuộc `Bootstrap` và **không bị hủy** khi gỡ `Level_Forest`.

Sau khi tải xong, có thể kiểm tra:

```csharp
Scene levelScene = SceneManager.GetSceneByName("Level_Forest");
Debug.Log("Enemy belongs to: " + spawnedEnemy.scene.name);
Debug.Log("Level loaded: " + levelScene.isLoaded);
```

Nếu cần đưa một **GameObject root** vào scene đã tải:

```csharp
GameObject spawnedEnemy = Instantiate(enemyPrefab);
SceneManager.MoveGameObjectToScene(spawnedEnemy, levelScene);
```

Các đoạn trên minh họa thao tác đặt **bên trong phương thức** của một script có `using UnityEngine;` và `using UnityEngine.SceneManagement;` cùng các biến tham chiếu hợp lệ. `MoveGameObjectToScene` yêu cầu đích là scene đã tải, và GameObject di chuyển phải là **root** (chưa làm con của GameObject khác). Một cách thường đơn giản hơn là tạo vật thể trực tiếp dưới `LevelRoot` nằm trong scene cần quản lý.

## 3. Tham chiếu: đối tượng bị hủy nhưng field chưa biến mất

### 3.1. UnityEngine.Object có cách kiểm tra null đặc biệt

Một đối tượng Unity có phần native do engine quản lý và wrapper managed trong C#. Sau khi GameObject bị `Destroy` hoặc gỡ scene, phần native không còn, nhưng một field trong manager vẫn có thể giữ wrapper managed cũ.

```csharp
GameObject oldEnemy = cachedEnemy;
// Scene chứa oldEnemy được gỡ và thao tác đã hoàn tất.
bool destroyedForUnity = oldEnemy == null;
```

Với kiểu kế thừa `UnityEngine.Object`, phép so sánh `== null` do Unity cung cấp có thể trả `true` đối với đối tượng đã bị hủy. Vì thế:

- Không dựa vào `ReferenceEquals(oldEnemy, null)` để kết luận native GameObject còn sống.
- Không dùng `oldEnemy?.transform` hoặc toán tử `??` như một phép kiểm tra sự tồn tại của native Unity Object; các toán tử C# này không áp dụng logic so sánh null đặc biệt của Unity.
- Khi cần sử dụng tham chiếu đến `GameObject`, `Transform` hoặc `Component`, kiểm tra `if (reference == null)` trước khi truy cập.
- Khi một scene bị gỡ, hãy xóa những field, collection và registry trong manager đang giữ reference đến các đối tượng chỉ thuộc scene đó.

Lưu ý: một reference managed đến GameObject đã bị hủy **không tự giữ GameObject native sống lại**. Nhưng nó làm cache dễ sai trạng thái, có thể giữ wrapper cùng đồ thị managed liên quan, và gây lỗi `MissingReferenceException` khi code truy cập vào Unity Object đã bị hủy.

### 3.2. Tham chiếu giữa các scene và vòng đời sở hữu

Trong workflow additive, hệ thống bootstrap thường cần biết `LevelRoot`, camera của level hoặc đối tượng phát sự kiện trong scene được tải. Reference runtime có thể được truyền qua lời gọi khởi tạo, event hoặc một registry có chủ đích. Tuy nhiên, **tham chiếu serialized trực tiếp giữa hai scene** không nên được xem là cơ chế bền vững mặc định khi lưu scene: phụ thuộc cấu hình Editor và quy tắc serialization, nó có thể không được lưu hoặc khó duy trì.

Hãy xác định rõ:

1. **Chủ sở hữu:** Reference thuộc bootstrap hay thuộc level? Ai đăng ký/khởi tạo?
2. **Thời điểm hợp lệ:** Reference sẵn sàng sau callback nào, ví dụ `sceneLoaded` và khởi tạo hệ thống level?
3. **Thời điểm hết hạn:** Khi level chuẩn bị gỡ hay sau `sceneUnloaded`?
4. **Thao tác dọn dẹp:** Xóa field, hủy đăng ký event, bỏ callback và hủy yêu cầu còn chờ.

Ví dụ, manager sống qua scene chỉ nên giữ `currentLevelId`, `score` và dữ liệu cần thiết; field `currentBossTransform` nên được đặt lại khi scene chứa boss được gỡ.

### 3.3. Event, delegate, lambda và static cache

`static` không thuộc về một scene. Nếu một **publisher sống lâu** giữ event delegate tham chiếu đến listener của scene cũ, listener managed có thể không được GC thu hồi, và một callback sau đó có thể truy cập GameObject đã bị hủy. Mẫu thông thường là đăng ký trong `OnEnable` và hủy đăng ký trong `OnDisable`:

```csharp
using System;
using UnityEngine;

public static class SessionSignals
{
    public static event Action<int> ScoreUpdated;

    public static void RaiseScoreUpdated(int score)
    {
        ScoreUpdated?.Invoke(score);
    }
}

public sealed class LevelScoreView : MonoBehaviour
{
    private void OnEnable()
    {
        SessionSignals.ScoreUpdated += HandleScoreUpdated;
    }

    private void OnDisable()
    {
        SessionSignals.ScoreUpdated -= HandleScoreUpdated;
    }

    private void HandleScoreUpdated(int score)
    {
        Debug.Log("Score: " + score, this);
    }
}
```

Đặt `LevelScoreView` vào tệp `LevelScoreView.cs`; `SessionSignals` có thể chuyển thành tệp `SessionSignals.cs` để quản lý riêng. Khi level đang hoạt động, event có listener; khi GameObject của level bị tắt/gỡ, `OnDisable` giúp bỏ subscription nếu trước đó đã đăng ký thành công.

Nếu đăng ký event bằng lambda ẩn danh, phải **giữ lại đúng delegate instance** nếu muốn hủy đăng ký; viết một lambda mới trông giống lambda cũ không tự gỡ được subscription ban đầu. Với event tồn tại trong toàn phiên chơi, cần thiết kế chu kỳ đăng ký phù hợp cả khi disable object và khi editor reload.

## 4. Dữ liệu tạm: điều gì cần mất, điều gì cần giữ?

Một scene là nơi chứa đối tượng runtime, nhưng game thường có trạng thái **vượt qua vòng đời của scene**. Cách quản lý tốt là chia dữ liệu theo thời hạn tồn tại.

| Loại dữ liệu | Ví dụ | Nên tồn tại ở đâu? | Khi gỡ scene |
| --- | --- | --- | --- |
| **Tạm trong scene** | Danh sách enemy đang sống, collider đang chạm, điểm spawn tạm | Component, hệ thống riêng của level | Hủy hoặc xóa cùng level |
| **Tạm cho lần chuyển scene** | Tên scene đích, vị trí spawn yêu cầu, lý do chuyển level | Controller chuyển scene còn sống | Dùng xong thì xóa/reset |
| **Phiên chơi (session)** | Điểm tổng, máu còn lại, vật phẩm đã nhặt giữa hai màn | `GameSession` trong Bootstrap hoặc dịch vụ có lifetime rõ | Giữ và khôi phục theo quy tắc game |
| **Dữ liệu lưu lâu dài** | Save slot, checkpoint đã mở, cấu hình người chơi | Hệ thống save/load riêng | Ghi xuống nơi lưu bền vững khi cần |
| **Asset cấu hình** | `ScriptableObject` chứa chỉ số vật phẩm, prefab nhân vật | Asset/project và hệ quản lý tải asset | Không mặc định trở thành bản lưu tiến trình |

### 4.1. Chuyển dữ liệu thành trạng thái độc lập scene

Thay vì giữ reference đến `PlayerHealth : MonoBehaviour` trên scene cũ, trước khi gỡ scene bạn có thể trích **giá trị thuần C#** vào một session còn sống:

```csharp
using System.Collections.Generic;

public sealed class RunState
{
    public int Health;
    public int Score;
    public string NextSpawnId;

    // Chỉ dùng ID ổn định giữa scene, không giữ Transform đã bị hủy.
    public readonly HashSet<string> CollectedItemIds = new HashSet<string>();
}
```

Ở chiều ngược lại, sau khi level mới đã tải và các component đã sẵn sàng, đưa giá trị `Health`, `Score` và `NextSpawnId` vào hệ thống thích hợp. Không dùng `Transform` hay `GameObject` ở scene cũ như một “save reference”: đối tượng có thể đã bị hủy hoặc scene mới có instance hoàn toàn khác.

**Session state khác save file:** `DontDestroyOnLoad` và field `static` chỉ giúp dữ liệu tồn tại trong runtime đang chạy; chúng không tự lưu dữ liệu sau khi thoát game. `PlayerPrefs` thích hợp cho vài giá trị tùy chọn đơn giản, không phải hệ thống save game phức tạp hay nơi chứa dữ liệu nhạy cảm. Với save game, xây cơ chế serialization, version dữ liệu và ghi/đọc rõ ràng.

### 4.2. Khi nào capture, khi nào restore?

Chu trình chuyển scene thường gồm:

```mermaid
flowchart TD
    A["Nhận yêu cầu rời Level A"] --> B["Khóa thao tác chuyển trùng"]
    B --> C["Lưu giá trị gameplay cần giữ"]
    C --> D["Hủy subscription / yêu cầu phụ thuộc Level A"]
    D --> E["Gỡ Level A và chờ hoàn tất"]
    E --> F["Nạp Level B"]
    F --> G["Tạo hoặc tìm các instance của Level B"]
    G --> H["Khôi phục giá trị từ session"]
    H --> I["Cho phép chơi lại"]
```

Không phải mọi game đều cần đúng thứ tự tải/gỡ này; để tránh màn hình trống, bạn có thể nạp Level B trước rồi mới gỡ A. Dù theo hướng nào, phải ghi nhận **thời điểm đối tượng còn hợp lệ** và chờ hoàn tất thao tác async trước khi dùng reference scene mới.

### 4.3. Coroutine, async task và yêu cầu chờ

- Coroutine **chạy trên MonoBehaviour của scene bị hủy** thường kết thúc cùng lifecycle của đối tượng đó; không dùng nó để chờ chính thao tác gỡ scene chứa nó nếu bạn cần tiếp tục sau khi unload.
- Coroutine chạy trên **manager trong scene Bootstrap còn sống** có thể tiếp tục quản lý trình tự tải/gỡ scene.
- `Task` hoặc tác vụ bất đồng bộ C# không tự được hủy chỉ vì scene chứa đối tượng đã bị gỡ. Nếu callback có thể chạy sau khi scene biến mất, dùng cơ chế hủy như `CancellationToken`, kiểm tra lifetime hoặc generation ID để tránh ghi vào instance cũ.
- Callback của tween, timer, timer chạy qua service, event bus hoặc subscription async có thể giữ reference vượt quá lifetime của scene; hãy hủy/dispose theo API của thư viện tương ứng.

Với `OnDisable` và `OnDestroy`, chỉ dọn những thứ đã đăng ký hoặc khởi tạo. Nếu script được tắt/bật nhiều lần, cặp đăng ký/hủy cần cân đối; đừng giả định mỗi instance chỉ kích hoạt một lần.

## 5. Tài nguyên trong bộ nhớ sau khi gỡ scene

### 5.1. GameObject instance khác prefab asset

Prefab asset là **dữ liệu gốc**; một đối tượng được `Instantiate` từ prefab là **instance runtime**. Khi gỡ scene, Unity hủy instance thuộc scene; việc này **không mặc định xóa prefab asset, Texture2D, AudioClip hoặc Material khỏi bộ nhớ**.

Asset có thể còn được dùng bởi scene khác, đối tượng `DontDestroyOnLoad`, `ScriptableObject`, cache tĩnh hoặc một hệ quản lý asset. Kể cả khi tất cả đối tượng trong scene đã biến mất, dùng lượng bộ nhớ tổng giảm ngay như tiêu chí duy nhất là không đủ: Unity, driver GPU và các hệ thống cấp phát có thể tái sử dụng vùng nhớ đã cấp.

### 5.2. SceneManager và Resources.UnloadUnusedAssets

Với scene nạp/gỡ bằng `SceneManager`:

```csharp
AsyncOperation unload = SceneManager.UnloadSceneAsync(levelScene);
yield return unload;

// Chỉ nên cân nhắc tại thời điểm phù hợp, ví dụ màn hình loading.
AsyncOperation releaseUnusedAssets = Resources.UnloadUnusedAssets();
yield return releaseUnusedAssets;
```

Đoạn code nằm trong một **IEnumerator** của MonoBehaviour còn sống, và `levelScene` phải là một scene đã tải, hợp lệ, không phải scene duy nhất còn được nạp. `Resources.UnloadUnusedAssets` quét các asset không còn được sử dụng theo cơ chế của Unity; nó **không phải công cụ dọn mọi thứ bằng vũ lực**. Nếu asset vẫn được tham chiếu bởi đối tượng/cấu trúc còn sống, nó có thể tiếp tục ở bộ nhớ. Việc quét có chi phí CPU nên tránh gọi mỗi frame hoặc sau mọi lần `Destroy` nhỏ.

Không dùng `Resources.UnloadAsset` cho loại asset không được API đó hỗ trợ; với tài nguyên được tải qua hệ thống khác, cần làm đúng quy trình release của hệ đó.

### 5.3. Nếu scene và asset được tải bằng Addressables

Quy trình Addressables có **handle hoặc đối tượng quản lý scene** gắn với hệ tham chiếu của Addressables. Không thay `Addressables.UnloadSceneAsync` bằng `SceneManager.UnloadSceneAsync` rồi tự cho rằng Addressables đã giảm reference count.

| Cách tải | Cách gỡ / giải phóng phù hợp |
| --- | --- |
| `SceneManager.LoadSceneAsync(..., Additive)` | `SceneManager.UnloadSceneAsync(scene)` |
| `Addressables.LoadSceneAsync(key, LoadSceneMode.Additive)` | `Addressables.UnloadSceneAsync(handle/SceneInstance tương ứng)` theo đúng phiên bản package |
| `Addressables.LoadAssetAsync<T>(key)` | `Addressables.Release(handle)` khi thực sự hết người dùng |
| `Addressables.InstantiateAsync(key)` | `Addressables.ReleaseInstance(instance hoặc handle)` theo cách tạo và phiên bản package |

Addressables có cơ chế phụ thuộc và đếm reference riêng: chỉ giải phóng khi không còn người dùng và các handle liên quan đã được release theo đúng API. Với AssetBundle quản lý trực tiếp, cũng cần tuân thủ quy trình `AssetBundle.Unload` và ý nghĩa tham số unload để không làm hỏng những asset còn đang dùng.

**Nguyên tắc:** Scene Manager quản lý **scene instance**; Asset hệ thống quản lý **asset và phụ thuộc**. Không trộn API gỡ theo cách phá vỡ cơ chế đếm reference của hệ tải đã chọn.

## 6. Ví dụ C#: kiểm tra trước và sau UnloadSceneAsync

Tạo scene `Bootstrap` chứa GameObject `SceneController` gắn component sau. Scene `Level_Forest` phải được đưa vào danh sách scene có thể tải ở **Build Profiles** (Unity mới) hoặc **Build Settings** (Unity cũ). Tạo ít nhất một GameObject root trong `Level_Forest` để theo dõi.

Tạo tệp **SceneUnloadMonitor.cs**:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

namespace MiniRunner.SceneFlow
{
    public sealed class SceneUnloadMonitor : MonoBehaviour
    {
        [SerializeField] private string _levelName = "Level_Forest";
        private bool _busy;
        private GameObject _sampleRoot;

        private void OnEnable()
        {
            SceneManager.sceneLoaded += OnSceneLoaded;
            SceneManager.sceneUnloaded += OnSceneUnloaded;
        }

        private void OnDisable()
        {
            SceneManager.sceneLoaded -= OnSceneLoaded;
            SceneManager.sceneUnloaded -= OnSceneUnloaded;
        }

        public void LoadLevel()
        {
            if (!_busy)
            {
                StartCoroutine(LoadRoutine());
            }
        }

        public void UnloadLevel()
        {
            if (!_busy)
            {
                StartCoroutine(UnloadRoutine());
            }
        }

        private IEnumerator LoadRoutine()
        {
            _busy = true;
            Scene loadedScene = SceneManager.GetSceneByName(_levelName);

            if (loadedScene.IsValid() && loadedScene.isLoaded)
            {
                Debug.LogWarning("Level đã được tải.", this);
                _busy = false;
                yield break;
            }

            // _levelName phải là scene có thể tải từ cấu hình build.
            AsyncOperation operation =
                SceneManager.LoadSceneAsync(_levelName, LoadSceneMode.Additive);
            yield return operation;

            Scene scene = SceneManager.GetSceneByName(_levelName);
            Debug.Log("Load complete. Valid=" + scene.IsValid() +
                      ", loaded=" + scene.isLoaded, this);
            _busy = false;
        }

        private IEnumerator UnloadRoutine()
        {
            _busy = true;
            Scene scene = SceneManager.GetSceneByName(_levelName);

            if (!scene.IsValid() || !scene.isLoaded)
            {
                Debug.LogWarning("Level chưa được tải.", this);
                _busy = false;
                yield break;
            }

            // Trường hợp Level đã trở thành active scene:
            // chuyển active scene về Bootstrap, nơi có controller.
            if (SceneManager.GetActiveScene() == scene)
            {
                Scene bootstrapScene = gameObject.scene;
                if (!bootstrapScene.IsValid() ||
                    !bootstrapScene.isLoaded ||
                    !SceneManager.SetActiveScene(bootstrapScene))
                {
                    Debug.LogError("Không thể kích hoạt Bootstrap.", this);
                    _busy = false;
                    yield break;
                }
            }

            GameObject[] roots = scene.GetRootGameObjects();
            _sampleRoot = roots.Length > 0 ? roots[0] : null;
            Debug.Log("Root count before unload: " + roots.Length, this);

            AsyncOperation operation = SceneManager.UnloadSceneAsync(scene);
            if (operation == null)
            {
                Debug.LogError("Không thể bắt đầu unload scene.", this);
                _sampleRoot = null;
                _busy = false;
                yield break;
            }

            yield return operation;

            Scene after = SceneManager.GetSceneByName(_levelName);
            Debug.Log("Loaded after unload: " +
                      (after.IsValid() && after.isLoaded), this);
            Debug.Log("Old root compares Unity-null: " +
                      (_sampleRoot == null), this);

            // Bỏ reference tới Unity Object thuộc scene vừa bị gỡ.
            _sampleRoot = null;
            _busy = false;
        }

        private void OnSceneLoaded(Scene scene, LoadSceneMode mode)
        {
            Debug.Log("sceneLoaded: " + scene.name + " / " + mode, this);
        }

        private void OnSceneUnloaded(Scene scene)
        {
            Debug.Log("sceneUnloaded: " + scene.name, this);
        }
    }
}
```

**Giải thích lựa chọn kỹ thuật:**

- Controller nằm trong `Bootstrap` và không được gỡ cùng `Level_Forest`. Nếu chạy coroutine chờ unload **trên GameObject của level sắp bị hủy**, bạn có nguy cơ mất luôn bộ điều phối.
- `_busy` ngăn các lệnh bấm chồng lấn trong lúc async operation chưa hoàn tất.
- `GetRootGameObjects` dùng để kiểm tra các object root thuộc đúng scene, trước khi unload.
- `_sampleRoot` được giữ **chỉ để minh họa** trạng thái reference sau unload rồi được đặt `null`. Không nên biến nó thành cache dài hạn.
- `sceneLoaded` và `sceneUnloaded` giúp ghi nhận sự kiện Unity đã phát; đăng ký/hủy đăng ký cân đối với `OnEnable/OnDisable` của manager.
- Scene có thể có nhiều GameObject gốc; ví dụ chỉ lấy root đầu tiên để minh họa. Kiểm tra reference gameplay thực tế cần đúng đối tượng chủ sở hữu.

Mẫu này giả định tên scene hợp lệ và thao tác tải không gặp lỗi cấu hình; trong sản phẩm thực tế, thêm UI báo lỗi, đường đi xử lý exception/timeout phù hợp, điều phối tương tác và chuẩn hóa quy trình khôi phục khi tải thất bại. Không dựa vào kết quả `Scene.isLoaded` của một `Scene` đã gỡ như bằng chứng duy nhất; hãy kết hợp event, trạng thái scene đang tải và reference mà hệ gameplay thực sự sử dụng.

### 6.1. Cách chạy demo

1. Tạo `Bootstrap.unity`, thêm `SceneController` và gắn `SceneUnloadMonitor`.
2. Tạo `Level_Forest.unity` có một GameObject root `LevelRoot` với vài child (Enemy, Pickup hoặc MeshRenderer).
3. Đưa cả hai scene vào Build Profiles/Build Settings; dùng Bootstrap làm scene bắt đầu khi test.
4. Tạo hai nút UI nằm trong Bootstrap; nối `OnClick` đến `LoadLevel()` và `UnloadLevel()` của controller.
5. Nhấn Play, lần lượt bấm **LoadLevel**, chờ loaded, rồi **UnloadLevel**. Xem Console: số root trước unload, `sceneUnloaded`, trạng thái loaded sau unload và phép so sánh reference `_sampleRoot == null`.
6. Trong khi level được tải, thử tạo Enemy runtime và kiểm tra `enemy.scene.name`. Nếu Enemy thuộc Bootstrap thay vì Level_Forest, hãy điều chỉnh việc gán parent hoặc dùng `MoveGameObjectToScene` và thử unload lại.

## 7. Checklist kiểm tra reference trước, trong và sau khi gỡ

### 7.1. Trước khi unload

- Xác định đúng scene đích; kiểm tra `scene.IsValid()` và `scene.isLoaded`.
- Đảm bảo còn một scene hợp lệ để giữ controller hoạt động.
- Ghi nhận và chuyển những **giá trị** gameplay cần tồn tại sang session/save; tránh lưu `Transform` hoặc reference scene cũ.
- Chặn các lần yêu cầu chuyển trùng; quyết định thứ tự dừng gameplay, fade UI và lưu trạng thái.
- Xác minh các instance động do `Instantiate` được đặt **đúng scene** hoặc được quản lý rõ ràng.
- Chuẩn bị cancel những việc async và hủy subscription có vòng đời phụ thuộc scene.

### 7.2. Trong lúc unload

- Gọi `UnloadSceneAsync` và chờ `AsyncOperation` hoàn tất trên controller sống lâu hơn.
- Không truy cập GameObject của scene đang gỡ từ callback có thể chạy chậm, coroutine khác hoặc UI còn hoạt động.
- Hạn chế spawn thêm đối tượng vào scene sắp bị gỡ.
- Theo dõi `sceneUnloaded` để xác nhận event và xử lý các bước hậu chuyển scene.

### 7.3. Sau khi unload

- Kiểm tra scene mục tiêu không còn ở trạng thái loaded.
- Xóa cache, danh sách, registry và biến chứa `GameObject`/`Component` thuộc scene vừa gỡ.
- Kiểm tra `static event`, listener, delegate, timer hoặc task còn giữ instance scene cũ.
- Kiểm tra những đối tượng còn trong Hierarchy: chúng có thực sự thuộc scene mới, Bootstrap hay `DontDestroyOnLoad` không?
- Đối với resource lớn, đo memory và chỉ dùng cơ chế release phù hợp với cách tải.
- Xác nhận session state còn đúng và không còn callback tác động vào level đã hủy.

## 8. Đo lường để xác minh giải phóng tài nguyên

### 8.1. Quy trình so sánh

Bạn có thể thu số liệu ở bốn thời điểm:

| Mốc | Trạng thái | Điều cần quan sát |
| --- | --- | --- |
| A | Chỉ có Bootstrap | Số scene loaded, số root, memory nền |
| B | Bootstrap + Level_Forest | Số GameObject, texture/audio/mesh đang dùng, CPU và managed/native memory |
| C | Sau khi `UnloadSceneAsync` hoàn tất | Level_Forest không còn loaded, các GameObject của level không còn hoạt động, cache đã được dọn |
| D | Sau khi release Addressables/asset handle hoặc `UnloadUnusedAssets` khi thích hợp | Asset không còn dùng có thể được giải phóng; so với C để biết phần còn giữ do asset/caching |

Dùng **Unity Profiler** để theo dõi `Memory`, `CPU` và `GC Alloc`; với vấn đề khó, dùng **Memory Profiler package** để chụp và so sánh snapshot. Nên kiểm tra trên **build hoặc thiết bị đích** khi cần kết luận hiệu năng thực tế vì số liệu trong Editor còn bao gồm tài nguyên dành cho công cụ.

**Đừng đánh giá bằng một số MB duy nhất:** Unity có pool/cache, bộ nhớ native và managed, và driver đồ họa có thể chưa trả bộ nhớ về hệ điều hành ngay. Hãy so sánh loại đối tượng, reference chain, số instance còn sống và xu hướng qua nhiều lần load/unload.

### 8.2. Phép thử phát hiện leak khi lặp scene

Lặp khoảng **5–10 lần** theo quy trình: Load Level → Play ngắn → Unload → đo/snapshot. Nếu số instance `Enemy` sống, số subscriber hoặc số asset handle chưa release **tăng đều qua mỗi vòng**, đó là tín hiệu cần điều tra. Nếu bộ nhớ ổn định ở một mức nền cao hơn lần đầu, có thể do cache hợp lệ; cần xem snapshot và đồ thị reference trước khi kết luận leak.

Không gọi `GC.Collect()` liên tục để “làm sạch scene”; GC quản lý phần managed còn đủ điều kiện thu gom, không thay thế `Destroy`, `UnloadSceneAsync` hoặc release tài nguyên của Addressables.

## 9. Tình huống lỗi phổ biến

| Triệu chứng | Nguyên nhân thường gặp | Cách xử lý |
| --- | --- | --- |
| Level đã gỡ nhưng Enemy vẫn còn trong Hierarchy | Enemy được Instantiate vào Bootstrap/active scene hoặc dùng `DontDestroyOnLoad` | Kiểm tra `enemy.scene.name`, parent và quy trình spawn; chuyển instance vào scene cần sở hữu |
| `MissingReferenceException` sau khi chuyển level | Manager giữ và truy cập `Transform`/`Component` bị hủy | Kiểm tra Unity-null, clear cache khi unload, chỉ giữ dữ liệu không phụ thuộc scene |
| Event gameplay gọi vào UI của level cũ | Subscriber chưa hủy đăng ký với publisher sống lâu | Gỡ subscription trong `OnDisable`/`OnDestroy` theo lifecycle đúng |
| Mất điểm hoặc checkpoint sau khi gỡ scene | Dữ liệu chỉ được lưu trong component thuộc level | Capture thành session state trước khi unload; restore vào scene mới |
| GameObject bị hủy nhưng memory asset chưa giảm | Asset vẫn được tham chiếu, handle Addressables chưa release hoặc cache còn tồn tại | Kiểm tra reference chain, quản lý handle và profile trước khi cleanup |
| `UnloadSceneAsync` không hoạt động như mong đợi | Scene không loaded, gọi trùng, cố gỡ scene duy nhất hoặc gỡ sai instance | Kiểm tra `IsValid/isLoaded`, điều phối thao tác và giữ Bootstrap |
| UI chuyển scene vẫn nhận nhiều lần bấm | Không có trạng thái chặn trong lúc async operation | Dùng `_busy` hoặc state machine chuyển scene |
| Tác vụ async báo lỗi sau khi level đã gỡ | Callback/Task còn giữ reference đến scene cũ | Gắn CancellationToken hoặc session generation và bỏ kết quả lỗi thời |
| Scene unload xong nhưng logic bị chạy lặp | Một số manager persistent bị tạo thêm mỗi lần tải scene | Kiểm tra singleton/ownership, dùng scene Bootstrap duy nhất hoặc chiến lược kiểm soát instance |

## 10. Thực hành: chuyển giữa hai level và kiểm tra vòng đời

**Bối cảnh:** Game `MiniRunner` có `Bootstrap`, `Level_A` và `Level_B`. Bootstrap chứa `GameSession` (giữ điểm) và `SceneUnloadMonitor`; mỗi level có Enemy, Pickup và UI đếm vật phẩm. Người chơi nhặt được 3 vật phẩm ở Level_A, ghi được 30 điểm, rồi chuyển sang Level_B.

**Đề bài:**

1. Tạo ba scene, nạp level theo `LoadSceneMode.Additive` và đảm bảo controller ở Bootstrap vẫn sống khi gỡ level.
2. Trong Level_A tạo một Enemy bằng `Instantiate`; ghi log `enemy.scene.name` và bảo đảm Enemy thuộc `Level_A` (hoặc có chủ sở hữu/lifetime được mô tả rõ).
3. Trong `GameSession`, lưu `score = 30` và `collectedCount = 3` như giá trị C# thuần. Đồng thời thử giữ reference `lastEnemy` để quan sát tình trạng sau unload, rồi xóa reference.
4. Cho UI ở Level_A đăng ký một event tĩnh do Bootstrap phát; dùng `OnEnable/OnDisable` để đăng ký và hủy đăng ký.
5. Gỡ Level_A; kiểm tra `sceneUnloaded`, GameObject của scene đã biến mất, `lastEnemy == null` theo Unity và không còn event callback vào UI cũ.
6. Nạp Level_B và hiển thị `score`, `collectedCount` từ GameSession. So sánh Memory Profiler trước khi tải Level_A và sau khi đã gỡ cả hai level thử nghiệm.
7. Nếu sử dụng Addressables thay vì SceneManager để tải một level, mô tả và áp dụng cơ chế `Addressables.UnloadSceneAsync` phù hợp với handle đã tạo.

**Tự đối chiếu sau khi hoàn thành:**

- Level_A không còn `isLoaded` sau khi `UnloadSceneAsync` hoàn tất, trong khi Bootstrap vẫn tải và điều khiển chuyển cảnh.
- Enemy thuộc Level_A bị hủy; tham chiếu managed cũ có thể vẫn tồn tại ở field nhưng phép so sánh Unity `== null` báo không còn đối tượng native hợp lệ. Sau đó phải clear field.
- Event listener của UI Level_A không còn trong subscription list nếu code đăng ký/hủy đúng.
- Điểm **30** và số vật phẩm **3** còn trong session state được thiết kế để sống qua scene. Nếu chỉ lưu chúng trong component bị hủy cùng Level_A, dữ liệu không tự tồn tại trong Level_B.
- Tài nguyên không bắt buộc phải giảm tức thì về đúng mức trước tải; cần xem còn reference hợp lệ và release handle hay không.

**Câu hỏi mở:** Nếu màn hình loading cần tiếp tục hiển thị trong khi level đang được gỡ, script điều khiển loading nên đặt vào scene nào? Nếu một Enemy vẫn tồn tại sau unload, bạn sẽ kiểm tra những thuộc tính nào đầu tiên? Vì sao giải phóng một asset Addressables cần đi qua hệ thống Addressables thay vì chỉ gọi `UnloadSceneAsync` của SceneManager?

## 11. Ghi nhớ

Khi gỡ scene trong Unity, hãy tách ba câu hỏi:

1. **GameObject nào thuộc scene được gỡ?** Chúng bị hủy khi scene unload; những đối tượng ở Bootstrap, scene khác hoặc được giữ bằng `DontDestroyOnLoad` có vòng đời riêng.
2. **Dữ liệu nào phải tiếp tục tồn tại?** Lưu trạng thái gameplay thành giá trị không phụ thuộc scene, dọn tham chiếu không còn hợp lệ và hủy subscription/tác vụ cần kết thúc.
3. **Asset nào thực sự không còn ai sử dụng?** Gỡ scene không phải cam kết giải phóng toàn bộ tài nguyên. Hãy release đúng cơ chế tải (SceneManager, Addressables, AssetBundle) và dùng Profiler để xác minh.

Các bước trên làm cho việc chuyển scene ổn định hơn, tránh lỗi tham chiếu và hạn chế tích lũy bộ nhớ khi người chơi chuyển qua nhiều màn trên thiết bị đích.

### Tài liệu tra cứu chính thức

- [Unity Scripting API — SceneManager.UnloadSceneAsync](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.UnloadSceneAsync.html)
- [Unity Scripting API — SceneManager.LoadSceneAsync](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.LoadSceneAsync.html)
- [Unity Scripting API — SceneManager.MoveGameObjectToScene](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.MoveGameObjectToScene.html)
- [Unity Scripting API — SceneManager.sceneUnloaded](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager-sceneUnloaded.html)
- [Unity Scripting API — Resources.UnloadUnusedAssets](https://docs.unity3d.com/ScriptReference/Resources.UnloadUnusedAssets.html)
- [Unity Manual — Addressables và quản lý bộ nhớ](https://docs.unity3d.com/Packages/com.unity.addressables@latest)
- [Unity Manual — Memory Profiler](https://docs.unity3d.com/Packages/com.unity.memoryprofiler@latest)
