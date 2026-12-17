# Tải, gỡ và chuyển scene đồng bộ hoặc bất đồng bộ trong Unity

## Mục tiêu học tập

Trong module **GAME_UNITY**, việc phát triển và phát hành trò chơi cần kết nối scene, GameObject, prefab, hành vi C# và MonoBehaviour với vật lý, hình ảnh, âm thanh, tài nguyên và hiệu năng trên thiết bị đích. Chuyển từ màn hình menu sang màn chơi, mở một khu vực bổ sung, trở lại menu hoặc tải lại sau khi thua đều là các công việc **quản lý scene**.

Sau bài học thuộc chương **Quản lý scene**, bạn có thể:

- Phân biệt **scene asset**, **scene đã được tải**, **active scene** và đối tượng được giữ bằng `DontDestroyOnLoad`.
- Sử dụng `SceneManager.LoadScene` và `SceneManager.LoadSceneAsync`, hiểu khác biệt giữa cách gọi đồng bộ và bất đồng bộ.
- Chọn `LoadSceneMode.Single` hay `LoadSceneMode.Additive` và gỡ scene bằng `SceneManager.UnloadSceneAsync`.
- Theo dõi `AsyncOperation`, hiển thị tiến độ, chủ động điều khiển `allowSceneActivation` và tránh treo hàng đợi thao tác.
- Thiết kế bộ điều khiển chuyển scene có chống gọi trùng, theo dõi lỗi, đăng ký sự kiện đúng vòng đời và hoạt động sau khi scene cũ bị dỡ.
- Kiểm thử tải/gỡ, lưu trạng thái, bộ nhớ, âm thanh, UI và thời gian chuyển màn trong Editor lẫn player trên thiết bị đích.

## 1. Scene nằm ở đâu trong vòng đời trò chơi?

Một **scene asset** (thường là tệp `.unity` trong Project) lưu các GameObject, component và liên kết tới asset. Khi Unity **tải scene**, nội dung của scene đó được đưa vào môi trường chạy. Nhiều scene có thể được tải cùng lúc. Một scene đang được đánh dấu là **active scene** có ý nghĩa về đích mặc định khi tạo GameObject và một số thiết lập scene, chứ không phải scene duy nhất hiện diện.

Ví dụ dự án có:

```text
Assets/
├── Scenes/
│   ├── Bootstrap.unity
│   ├── MainMenu.unity
│   ├── Level01.unity
│   └── HUD.unity
├── Prefabs/
│   ├── Player.prefab
│   └── Enemy.prefab
├── Scripts/
│   └── SceneFlow.cs
└── Audio/
    └── LevelMusic.wav
```

Vai trò gợi ý:

| Scene | Nội dung ví dụ | Cách sử dụng |
| --- | --- | --- |
| `Bootstrap` | Bộ điều khiển chuyển scene, dịch vụ phiên chơi | Khởi động một lần, có thể giữ đối tượng quản lý khi chuyển scene |
| `MainMenu` | Canvas menu, nút Start/Options, nhạc menu | Tải bằng Single khi vào menu |
| `Level01` | Nhân vật, camera, vật lý, kẻ địch, âm thanh khu vực | Tải bằng Single khi vào màn chơi |
| `HUD` | Thanh máu, điểm, UI hỗ trợ | Có thể tải bằng Additive cùng màn chơi và dỡ khi không còn cần |

**Lưu ý:** đây là ví dụ kiến trúc, không phải Unity bắt buộc mọi game phải có một scene Bootstrap hoặc một scene HUD riêng. Với game nhỏ, một scene menu và một scene level là đủ.

### Bốn khái niệm dễ nhầm lẫn

- **Scene đã được tải (loaded):** nội dung scene tồn tại trong runtime; kiểm tra qua `Scene.isLoaded` và API của `SceneManager`.
- **Active scene:** scene hiện được Unity dùng làm đích mặc định cho một số thao tác tạo GameObject; kiểm tra bằng `SceneManager.GetActiveScene()`.
- **Đối tượng thuộc scene:** bị dỡ cùng scene thông thường, trừ trường hợp được di chuyển sang scene khác hoặc giữ bằng cơ chế được hỗ trợ.
- **Asset tham chiếu bởi scene:** mesh, texture, material, prefab, clip âm thanh… không tự là GameObject thuộc scene. Dỡ một scene không có nghĩa mọi asset liên quan được giải phóng khỏi bộ nhớ ngay lập tức.

```mermaid
flowchart TD
    A["Project: Level01.unity (scene asset)"] -->|LoadScene / LoadSceneAsync| B["Level01 đã được tải"]
    B --> C["GameObject + Component trong runtime"]
    C -->|tham chiếu| D["Mesh / Texture / Audio / Prefab asset"]
    B -->|Unload / Single chuyển scene| E["Đối tượng scene cũ bị dỡ"]
    D --> F["Có thể còn trong bộ nhớ nếu vẫn có tham chiếu"]
    P["DontDestroyOnLoad: manager root"] -->|giữ qua lần tải Single| G["Tiếp tục hoạt động"]
```

## 2. Cấu hình scene có thể tải trước khi viết mã

Để tải theo tên hoặc build index trong ví dụ thông thường, scene phải được liệt kê đúng trong cấu hình scene được đưa vào player build. Tùy phiên bản Unity, danh sách này xuất hiện trong **File > Build Profiles** (Scene List) hoặc **File > Build Settings** (Scenes In Build).

Các bước chuẩn bị:

1. Tạo và lưu `MainMenu.unity`, `Level01.unity` và `HUD.unity`. Không chỉ tạo GameObject trong Hierarchy mà quên lưu scene.
2. Đưa các scene cần chuyển đến vào danh sách scene của build và bảo đảm chúng được **enable**.
3. Xem lại thứ tự trong danh sách: build index được tính theo cấu hình hiện tại, không nên coi số index là định danh cố định trong suốt đời dự án.
4. Chạy thử từ scene khởi động thực tế; làm lại phép thử ở player build, vì một scene mở được trong Editor chưa chắc đã nằm trong build.

Ví dụ kiểm tra scene trước khi gọi tải:

```csharp
using UnityEngine;

public static class SceneAvailability
{
    public static bool CanLoad(string sceneName)
    {
        return !string.IsNullOrEmpty(sceneName) &&
               Application.CanStreamedLevelBeLoaded(sceneName);
    }
}
```

`Application.CanStreamedLevelBeLoaded` hữu ích để kiểm tra scene có thể được tải theo cách mà Unity đang hỗ trợ; nó không chứng minh **mọi dependency đã hợp lệ**, không đảm bảo tải sẽ thành công trên thiết bị bị thiếu bộ nhớ và không thay thế xử lý lỗi thực tế.

**Tránh trùng tên scene** trong dự án khi tải bằng chuỗi ngắn như `"Level01"`. Unity còn có thể chấp nhận đường dẫn scene tương ứng khi phù hợp; chọn định danh rõ ràng và nhất quán. Một số quy trình dùng Addressables/AssetBundle quản lý scene theo cơ chế riêng, cần tuân theo API và ownership của hệ đó.

## 3. Đồng bộ và bất đồng bộ khác nhau thế nào?

### `SceneManager.LoadScene`: cách gọi đồng bộ

Ví dụ:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SimpleSceneSwitch : MonoBehaviour
{
    public void OpenLevel()
    {
        SceneManager.LoadScene("Level01", LoadSceneMode.Single);
    }

    public void RestartCurrentLevel()
    {
        Scene current = SceneManager.GetActiveScene();
        SceneManager.LoadScene(current.buildIndex, LoadSceneMode.Single);
    }
}
```

Gắn `SimpleSceneSwitch` vào GameObject, tạo UI Button, kéo GameObject vào mục **On Click()** và chọn phương thức public tương ứng.

Khi `LoadScene` dùng `Single`, scene mới thay scene thông thường đang được tải. Các GameObject thuộc scene cũ thường bị hủy khi scene cũ được dỡ. **Đối tượng gọi phương thức này có thể bị hủy trong quá trình chuyển**, nên đừng đặt các thao tác cần chạy lâu sau lệnh tải scene trên một đối tượng sắp bị dỡ.

Tên “đồng bộ” trong API **không có nghĩa toàn bộ scene nhất thiết được nạp và kích hoạt ngay tại cùng dòng C#**. Unity mô tả `LoadScene` theo cách hoàn tất vào frame tiếp theo và có thể làm các thao tác bất đồng bộ trước đó phải hoàn thành. Vì vậy, không dựa vào giả định “dòng code sau `LoadScene` chắc chắn đang ở scene mới”. Với chuyển màn có tiến độ và giảm tình trạng khựng hình, Unity thường khuyến nghị sử dụng `LoadSceneAsync`.

### `SceneManager.LoadSceneAsync`: cách gọi bất đồng bộ

`LoadSceneAsync` trả về một `AsyncOperation`. Bạn có thể theo dõi `isDone`, `progress`, `allowSceneActivation`. Thao tác không đồng nghĩa tự tạo một luồng C# cho mọi logic game, cũng không có nghĩa quá trình tải sẽ không bao giờ gây **frame spike**.

Ví dụ ý tưởng:

```csharp
AsyncOperation operation =
    SceneManager.LoadSceneAsync("Level01", LoadSceneMode.Single);

// Trong một Coroutine:
// while (!operation.isDone) yield return null;
```

Cần đặt đoạn trên **trong một phương thức của MonoBehaviour có kiểm soát vòng đời**; code gợi ý này không phải một file script hoàn chỉnh.

| Tiêu chí | `LoadScene` | `LoadSceneAsync` |
| --- | --- | --- |
| Hình thức gọi | Gọi phương thức trực tiếp | Tạo `AsyncOperation` và theo dõi tiến trình |
| Phản hồi giao diện trong lúc tải | Khó kiểm soát hơn | Có thể cập nhật UI và phát hoạt ảnh theo frame trong giới hạn thực tế |
| Điều khiển kích hoạt scene | Không theo mô hình `allowSceneActivation` | Có thể trì hoãn activation để chờ màn hình tiếp tục |
| Chuyển scene nhỏ, đơn giản | Có thể phù hợp | Cũng phù hợp |
| Scene lớn, tải trên thiết bị có CPU/I/O hạn chế | Dễ gây gián đoạn cảm nhận | Thường linh hoạt hơn; vẫn phải đo trên target |
| Gỡ scene | Không có API `UnloadScene` đồng bộ tương ứng trong ví dụ này | `UnloadSceneAsync` dùng mô hình bất đồng bộ |

**Quy tắc thiết kế:** nếu cần thanh tiến độ, màn loading, hiệu ứng chuyển hoặc kiểm soát trạng thái, ưu tiên thiết kế theo `LoadSceneAsync`. Không hứa hẹn “hoàn toàn không lag”: giải nén, tạo GameObject, chạy `Awake/OnEnable/Start`, tải texture/shader và khởi tạo hệ thống có thể vẫn tốn thời gian.

## 4. `Single`, `Additive` và gỡ scene

### `LoadSceneMode.Single`

`Single` dùng khi cần thay thế tập scene thông thường, ví dụ `MainMenu → Level01`. Những đối tượng được giữ hợp lệ bằng `DontDestroyOnLoad` có thể sống qua lần chuyển này.

Một lần gọi:

```csharp
SceneManager.LoadSceneAsync("Level01", LoadSceneMode.Single);
```

Không nhất thiết tạo hai nút “unload menu” rồi “load level”: `Single` đã quản lý việc thay thế scene được tải theo chế độ này. Tuy nhiên, dịch vụ persistent, asset/shared state, dữ liệu lưu và âm thanh nền vẫn cần được thiết kế vòng đời riêng.

### `LoadSceneMode.Additive`

`Additive` nạp scene mới **bên cạnh** scene đã tồn tại, ví dụ giữ `Level01` và tải thêm `HUD`:

```csharp
SceneManager.LoadSceneAsync("HUD", LoadSceneMode.Additive);
```

Sau khi cả hai được tải, GameObject của cả hai có thể hoạt động đồng thời. Unity không nhất thiết tự chuyển **active scene** sang scene vừa thêm. Nếu đối tượng được `Instantiate` mà không đặt scene/parent rõ ràng, hãy kiểm tra nó thuộc scene nào.

Có thể chủ động chuyển active scene sau khi scene đích thực sự tải xong:

```csharp
Scene hud = SceneManager.GetSceneByName("HUD");
if (hud.IsValid() && hud.isLoaded)
{
    bool changed = SceneManager.SetActiveScene(hud);
    Debug.Log("SetActiveScene result: " + changed);
}
```

Đây là ví dụ riêng về API; **không phải khuyến nghị luôn biến HUD thành active scene**. Với level chứa player, một số dự án giữ `Level01` là active, còn HUD chỉ cung cấp UI.

### `SceneManager.UnloadSceneAsync`

Dùng để gỡ scene đã tải bổ sung hoặc một scene không còn cần thiết:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class HudSceneControl : MonoBehaviour
{
    public void UnloadHud()
    {
        Scene hud = SceneManager.GetSceneByName("HUD");

        if (!hud.IsValid() || !hud.isLoaded)
        {
            Debug.LogWarning("HUD is not loaded.");
            return;
        }

        SceneManager.UnloadSceneAsync(hud);
    }
}
```

Khi unload, GameObject thuộc scene mục tiêu bị dỡ/hủy theo vòng đời Unity. **`UnloadSceneAsync` không tự đảm bảo giải phóng mọi asset khỏi bộ nhớ**. Nếu cần đánh giá tài nguyên đã ngừng sử dụng, theo dõi bằng Profiler và xem xét `Resources.UnloadUnusedAssets` ở thời điểm hợp lý; thao tác này có chi phí và phải được đo, không nên gọi liên tục mỗi frame.

**Không thể gỡ scene được tải duy nhất** bằng mô hình unload scene như thể trò chơi vẫn có cảnh trống hoạt động bình thường. Khi cần quay về menu, thường tải `MainMenu` bằng `Single`; khi unload additive, giữ ít nhất một scene thích hợp đang hoạt động.

## 5. Ví dụ thực hành đầy đủ: một bộ điều khiển chuyển scene

Để xử lý màn hình loading và tránh coroutine bị dừng khi GameObject của scene cũ bị dỡ, ta tạo **một manager ở root** và gọi `DontDestroyOnLoad`. Code dưới đây là một ví dụ học tập có ba thao tác: tải Single, tải Additive và dỡ Additive.

Tạo `SceneFlow.cs`:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneFlow : MonoBehaviour
{
    public static SceneFlow Instance { get; private set; }

    public bool IsBusy { get; private set; }
    public float Progress01 { get; private set; }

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

    public void LoadSingle(string sceneName)
    {
        if (!CanStartLoad(sceneName)) return;
        StartCoroutine(LoadRoutine(sceneName, LoadSceneMode.Single));
    }

    public void LoadAdditive(string sceneName)
    {
        if (!CanStartLoad(sceneName)) return;

        Scene scene = SceneManager.GetSceneByName(sceneName);
        if (scene.IsValid() && scene.isLoaded)
        {
            Debug.LogWarning("Scene is already loaded: " + sceneName);
            return;
        }

        StartCoroutine(LoadRoutine(sceneName, LoadSceneMode.Additive));
    }

    public void UnloadAdditive(string sceneName)
    {
        if (IsBusy) return;

        Scene target = SceneManager.GetSceneByName(sceneName);
        if (!target.IsValid() || !target.isLoaded)
        {
            Debug.LogWarning("Scene is not loaded: " + sceneName);
            return;
        }

        if (SceneManager.sceneCount <= 1 ||
            SceneManager.GetActiveScene().name == target.name)
        {
            Debug.LogWarning(
                "Keep another active scene before unloading: " + sceneName);
            return;
        }

        StartCoroutine(UnloadRoutine(target));
    }

    private bool CanStartLoad(string sceneName)
    {
        if (IsBusy)
        {
            Debug.LogWarning("Another scene operation is running.");
            return false;
        }

        if (string.IsNullOrEmpty(sceneName) ||
            !Application.CanStreamedLevelBeLoaded(sceneName))
        {
            Debug.LogError("Cannot load scene: " + sceneName);
            return false;
        }

        return true;
    }

    private IEnumerator LoadRoutine(
        string sceneName, LoadSceneMode mode)
    {
        IsBusy = true;
        Progress01 = 0f;

        AsyncOperation operation =
            SceneManager.LoadSceneAsync(sceneName, mode);

        if (operation == null)
        {
            IsBusy = false;
            yield break;
        }

        while (!operation.isDone)
        {
            // progress thường tiến tới 0.9 trước bước activation.
            Progress01 = Mathf.Clamp01(operation.progress / 0.9f);
            yield return null;
        }

        Progress01 = 1f;
        Debug.Log("Loaded: " + sceneName + ", mode=" + mode);
        IsBusy = false;
    }

    private IEnumerator UnloadRoutine(Scene target)
    {
        IsBusy = true;
        Progress01 = 0f;

        AsyncOperation operation = SceneManager.UnloadSceneAsync(target);
        if (operation != null)
        {
            yield return operation;
        }

        Progress01 = 1f;
        Debug.Log("Unloaded: " + target.name);
        IsBusy = false;
    }
}
```

**Phạm vi và giả định của ví dụ:**

- `SceneFlow` được đặt trên một **root GameObject active** trong scene khởi động, chẳng hạn `SceneFlowRoot` của `Bootstrap`. Nó được giữ qua `Single` nên coroutine và trạng thái chuyển màn không mất theo scene cũ.
- Chỉ chạy **một thao tác tải/gỡ tại một thời điểm** bằng `IsBusy`. Ví dụ không xử lý hàng đợi yêu cầu, cơ chế cancel, timeout, scene trùng tên hay lỗi I/O đặc biệt của nền tảng.
- Hàm `UnloadAdditive` chỉ cho dỡ scene **không phải active scene**; đây là quy tắc an toàn của ví dụ. Muốn dỡ một scene đang active, trước hết chọn scene khác phù hợp làm active và bảo đảm trạng thái logic của trò chơi cho phép.
- `Progress01` là chỉ số để hiển thị UI gần đúng trong lúc tải. Khi unload, ví dụ chỉ đổi từ 0 lên 1 sau khi hoàn thành; nó không trình bày tiến độ unload theo từng byte.
- Nếu dự án dùng chế độ Play Mode không reload domain, cần kiểm tra/reset singleton static đúng chu kỳ phát triển; trên player còn phải kiểm thử khi thoát/khởi động lại. Manager minh họa này chưa tích hợp toàn bộ quy trình production.

### Kết nối nút UI với manager

Trong mỗi scene có nút chuyển, tạo script `SceneFlowButton.cs`:

```csharp
using UnityEngine;

public sealed class SceneFlowButton : MonoBehaviour
{
    [SerializeField] private string targetScene = "Level01";

    public void OpenSingle()
    {
        if (SceneFlow.Instance != null)
            SceneFlow.Instance.LoadSingle(targetScene);
    }

    public void OpenAdditive()
    {
        if (SceneFlow.Instance != null)
            SceneFlow.Instance.LoadAdditive(targetScene);
    }

    public void CloseAdditive()
    {
        if (SceneFlow.Instance != null)
            SceneFlow.Instance.UnloadAdditive(targetScene);
    }
}
```

Cách thao tác:

1. Trong `Bootstrap`, tạo `SceneFlowRoot` và thêm component `SceneFlow`. Bảo đảm scene Bootstrap là nơi khởi chạy luồng thử nghiệm.
2. Tạo nút vào `Level01`; trên GameObject chứa `SceneFlowButton` đặt `targetScene = "Level01"`, chọn `OpenSingle()` trong Button **On Click()**.
3. Trong `Level01`, tạo nút có `targetScene = "HUD"` gọi `OpenAdditive()`, và nút khác gọi `CloseAdditive()`.
4. Đưa `Bootstrap`, `Level01`, `HUD` vào cấu hình scene build. Chạy thử từ Bootstrap rồi nhấn các nút theo thứ tự.
5. Quan sát Hierarchy và Console: sau khi tải Single, `SceneFlowRoot` vẫn hoạt động; sau khi tải HUD Additive, hai scene cùng tồn tại; khi gỡ HUD, `Level01` còn nguyên.

Không nên kéo một GameObject chỉ thuộc `Bootstrap` làm tham chiếu trực tiếp vào **prefab asset** của Button nằm trong scene khác. Cách gọi qua singleton ở ví dụ giúp Button của scene mới tìm đúng manager runtime, đồng thời bạn cần kiểm tra khi manager chưa được khởi tạo.

## 6. Tiến độ tải và kiểm soát kích hoạt scene

### `AsyncOperation.progress`, `isDone` và `allowSceneActivation`

Một thao tác tải scene thường có các pha chuẩn bị dữ liệu và kích hoạt scene. Khi đặt `allowSceneActivation = false`, tiến độ của `LoadSceneAsync` thường tăng tới **0,9** và đứng lại ở đó; `isDone` vẫn là `false` cho đến khi cho phép kích hoạt. Không nên hiển thị “90% nghĩa là còn đúng 10% thời gian” vì giá trị progress **không phải thước đo thời gian tuyến tính**.

```text
Bắt đầu tải                   Dữ liệu sẵn sàng     Kích hoạt
progress 0.0 ────────────────→ progress ~0.9 ────→ isDone = true
                               │
                               └─ allowSceneActivation=false:
                                  giữ ở ~0.9, chờ tín hiệu tiếp tục
```

Ví dụ muốn đợi người chơi bấm “Tiếp tục” sau khi màn chơi được chuẩn bị, có thể dùng một coroutine trong **manager persistent**:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class ConfirmedSceneLoader : MonoBehaviour
{
    private bool confirmed;
    private bool loading;

    public void BeginLoad(string sceneName)
    {
        if (loading ||
            !Application.CanStreamedLevelBeLoaded(sceneName))
            return;

        StartCoroutine(LoadWhenConfirmed(sceneName));
    }

    public void Confirm()
    {
        confirmed = true;
    }

    private IEnumerator LoadWhenConfirmed(string sceneName)
    {
        loading = true;
        confirmed = false;

        AsyncOperation operation = SceneManager.LoadSceneAsync(
            sceneName, LoadSceneMode.Single);

        if (operation == null)
        {
            loading = false;
            yield break;
        }

        operation.allowSceneActivation = false;

        while (operation.progress < 0.9f)
        {
            yield return null;
        }

        Debug.Log("Scene is prepared; waiting for confirmation.");

        while (!confirmed)
        {
            yield return null;
        }

        operation.allowSceneActivation = true;
        yield return operation;

        loading = false;
    }
}
```

**Điều kiện áp dụng:** GameObject chạy `ConfirmedSceneLoader` phải **tồn tại cho đến lúc người chơi xác nhận và quá trình chuyển hoàn tất**. Trong bản thử, đặt nó trên một root được giữ bằng `DontDestroyOnLoad` hoặc tích hợp vào `SceneFlow` persistent ở mục 5. Script trên chỉ trình bày cơ chế activation, **chưa tự gọi `DontDestroyOnLoad`**; nếu gắn vào đối tượng bị dỡ sớm thì coroutine cũng không còn đáng tin cậy.

**Bẫy hàng đợi bất đồng bộ:** khi `allowSceneActivation = false`, Unity có thể giữ hàng đợi `AsyncOperation` ở trạng thái chờ; thao tác tải/gỡ bất đồng bộ khác có thể bị trì hoãn cho đến khi bạn mở activation. Vì thế:

- Luôn có đường cho phép xác nhận hoặc cơ chế phục hồi phù hợp để không treo luồng chuyển màn.
- Không phát thêm các yêu cầu `LoadSceneAsync`, `UnloadSceneAsync` phụ thuộc lẫn nhau khi một load đang bị giữ tại 0,9.
- Không coi việc bỏ tham chiếu `AsyncOperation` là thao tác **hủy/cancel** tải scene.
- Không dùng `SceneManager.LoadScene` đồng bộ để “đè” một load đang đợi activation như một cách cancel; hành vi của Unity có thể buộc những thao tác trước hoàn thành.
- Đảm bảo UI loading, event input và hiệu ứng chuyển cảnh không thuộc đối tượng sẽ bị hủy trước khi người chơi có thể bấm xác nhận.

### Một luồng chuyển scene thân thiện với người chơi

```mermaid
flowchart TD
    Click["Người chơi bấm Start"] --> Guard{"Đang tải?"}
    Guard -->|Có| Ignore["Bỏ qua yêu cầu trùng"]
    Guard -->|Không| Lock["Khóa nút / hiển thị Loading"]
    Lock --> Begin["LoadSceneAsync"]
    Begin --> Progress["Cập nhật UI theo tiến độ gần đúng"]
    Progress --> Ready{"Đã tới thời điểm activation?"}
    Ready -->|Chưa| Progress
    Ready -->|Rồi| Activate["Kích hoạt scene"]
    Activate --> Loaded["sceneLoaded / scene mới khởi tạo"]
    Loaded --> Cleanup["Ẩn Loading, khôi phục input"]
```

Nếu thiết kế UI ở scene cũ và dùng `Single`, UI đó có thể bị dỡ trong lúc activation. Muốn màn loading hiển thị xuyên qua bước chuyển, hãy đặt nó trong **scene nền còn tồn tại** hoặc một **UI root persistent** rồi dọn ở thời điểm phù hợp. Với chuyển cảnh phức tạp, cần tính cả fade âm thanh, animation, khởi tạo dữ liệu chơi, camera, shader warmup và thời điểm cho phép người chơi điều khiển.

## 7. Vòng đời MonoBehaviour và các sự kiện của SceneManager

Quản lý scene có quan hệ trực tiếp với `MonoBehaviour`:

- Khi nạp scene mới, các GameObject được khởi tạo; `Awake`/`OnEnable`/`Start` xảy ra theo quy tắc vòng đời và trạng thái active/enabled.
- Khi dỡ scene, các component của đối tượng scene cũ thường nhận `OnDisable` và có thể nhận `OnDestroy` nếu điều kiện vòng đời được đáp ứng.
- `DontDestroyOnLoad` giữ root GameObject và con của nó qua nhiều lần chuyển scene, **không tự giữ những object thuộc scene cũ mà manager đang tham chiếu**.
- `static` fields và static event không tự trở về giá trị ban đầu chỉ vì tải lại scene trong cùng một phiên chạy.

Để nhận sự kiện một scene đã tải, đăng ký và hủy đăng ký **đối xứng**:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneLifecycleObserver : MonoBehaviour
{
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

    private void OnSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        Debug.Log("Loaded " + scene.name + " via " + mode);
    }

    private void OnSceneUnloaded(Scene scene)
    {
        Debug.Log("Unloaded " + scene.name);
    }
}
```

Nếu observer nằm trong scene bị dỡ, nó không còn sống để lắng nghe các sự kiện tương lai. Với giám sát toàn ứng dụng, đặt observer trên root persistent và tránh instance trùng. `sceneLoaded` cho biết **scene đã được nạp**; nó không bảo đảm mọi hệ thống gameplay đã sẵn sàng, mọi asset tải theo yêu cầu đã hoàn tất hoặc UI đã ổn định.

**Đừng dựa vào thứ tự tuyệt đối giữa callback của mọi GameObject.** Nếu hệ thống nhân vật cần dữ liệu từ hệ thống nhiệm vụ, hãy có bước khởi tạo rõ ràng hoặc sự kiện “ready” do ứng dụng tự quản lý thay vì chỉ hy vọng một `Start()` luôn chạy trước `Start()` khác.

### Tham chiếu sang GameObject của scene đã bị dỡ

Ví dụ `AudioManager` persistent giữ field `Transform player` trỏ đến Player trong `Level01`. Khi tải `MainMenu` bằng `Single`, Player cũ bị hủy. Manager vẫn sống nhưng field có thể trỏ tới Unity Object đã bị hủy và sinh lỗi khi truy cập. Cần:

1. Hủy liên kết với object scene cũ khi scene thay đổi.
2. Lấy lại Player/camera/UI thuộc scene mới sau khi chúng được tạo.
3. Bảo vệ code khỏi reference không còn hợp lệ trong khoảng chuyển cảnh.
4. Không dùng một ID runtime hoặc object reference như định danh lưu game dài hạn.

Dữ liệu cần giữ như điểm số hoặc cài đặt nên nằm trong mô hình dữ liệu phiên chơi/persistent phù hợp; không phụ thuộc vào một đối tượng scene sẽ bị hủy.

## 8. Tải scene, giải phóng tài nguyên và hiệu năng

`Single`, `Additive` và pool tài nguyên có hiệu ứng khác nhau lên bộ nhớ:

| Tình huống | Thường diễn ra | Cần đo hoặc kiểm tra |
| --- | --- | --- |
| `Single` vào màn mới | Scene cũ được thay; object thông thường bị hủy | Spike CPU, thời gian tải, GC, bộ nhớ sau chuyển |
| `Additive` thêm HUD/level segment | Nhiều scene cùng tồn tại, object và component của cả hai có thể hoạt động | CPU từ Update/physics/UI, bộ nhớ tăng do nội dung bổ sung |
| `UnloadSceneAsync` | GameObject trong scene mục tiêu bị dỡ | Những asset nào vẫn còn tham chiếu, bộ nhớ còn giữ bao lâu |
| `Resources.UnloadUnusedAssets` | Unity xem xét giải phóng các asset không còn được dùng | Thời gian thao tác, bộ nhớ giảm thực tế, frame spike |
| Dịch vụ `DontDestroyOnLoad` | Object persistent tiếp tục tồn tại | Không nhân đôi singleton, không giữ asset hoặc object của level cũ ngoài ý muốn |

Đối với một màn chơi chứa nhiều texture, mesh, âm thanh hoặc prefab, dỡ scene là **một phần** của quản lý tài nguyên. Nếu hệ thống khác vẫn giữ reference, nếu pooled instance vẫn dùng asset, hoặc nếu nội dung được nạp qua Addressables/AssetBundle, chính sách giải phóng phụ thuộc cơ chế sở hữu và cách nạp. **Không gọi `Resources.UnloadUnusedAssets` như “lệnh xóa hết bộ nhớ”**.

Khi đo trên thiết bị đích, dùng **Unity Profiler**, player log và Development Build theo nhu cầu; so sánh CPU frame time, GC allocation, texture/mesh memory, asset loading và khựng hình khi activation. Cân nhắc rằng Development Build và log dày có overhead, rồi xác nhận thêm trên bản gần cấu hình phát hành.

## 9. Lỗi thường gặp và cách khoanh vùng

| Triệu chứng | Nguyên nhân có thể | Cách kiểm tra/xử lý |
| --- | --- | --- |
| `Scene 'Level01' couldn't be loaded` | Scene chưa thêm/bật trong build list; tên/đường dẫn sai | Kiểm tra Build Profiles/Settings, chính tả và `CanStreamedLevelBeLoaded` |
| Đã gọi async nhưng UI không cập nhật | UI bị dỡ sớm, code không yield theo frame, hoặc main thread bị chặn | Giữ loading UI đúng vòng đời, dùng coroutine và đo Profiler |
| Thanh tiến độ đứng ở 90% | `allowSceneActivation = false` hoặc thao tác đang chờ activation | Chờ đúng điều kiện, sau đó đặt `allowSceneActivation = true` |
| Hai bản HUD/AudioManager cùng xuất hiện | Gọi Additive lặp, singleton không chống trùng | Kiểm tra `isLoaded`, `IsBusy` và ownership của manager |
| Không unload được HUD | HUD chưa load, là active scene, hoặc logic unload chưa hợp lệ | Kiểm tra scene hợp lệ/loaded, scene active và số scene đang có |
| Sau chuyển scene bấm Button không có tác dụng | Button giữ tham chiếu đối tượng scene cũ; manager không được khởi tạo | Kiểm tra hierarchy, inspector, cách lấy manager runtime |
| `MissingReferenceException` sau chuyển | Persistent manager giữ Player/UI đã bị hủy | Xóa reference cũ, gán lại theo scene mới |
| Đổi scene nhưng nhạc phát hai lần | AudioSource và manager persistent bị nhân đôi | Chỉ giữ một manager được kiểm soát; dừng/fade đúng nguồn |
| Bộ nhớ không giảm ngay sau unload | Asset vẫn được tham chiếu, cache hoặc cơ chế nạp riêng | Theo dõi Profiler, ownership và cách release asset |
| Tải scene nhanh trong Editor nhưng giật trên mobile | Chi phí I/O, giải nén, khởi tạo prefab/script, shader/texture | Development Build trên thiết bị đích, đo và tối ưu dữ liệu |
| Chuyển liên tiếp gây rối trạng thái | Nhiều lần nhấn, nhiều operation chưa xong, race condition | Khóa input, `IsBusy`, thiết kế transition state rõ ràng |

**Không nên sửa bằng cách thêm chờ cố định `WaitForSeconds(2)` rồi giả định scene đã nạp.** Thời gian tải phụ thuộc thiết bị và dữ liệu. Dựa trên `AsyncOperation.isDone` cùng tín hiệu sẵn sàng của gameplay mới là cách kiểm tra có căn cứ.

## 10. Thực hành: menu, level và HUD additive

**Đề bài:** xây dựng bản thử có ba scene `MainMenu`, `Level01` và `HUD`. Một bộ điều khiển `SceneFlow` được khởi tạo từ scene `Bootstrap`. Mục tiêu là vào level bằng async Single, bật HUD bằng async Additive, dỡ HUD rồi quay về menu.

### Dữ kiện của bài thực hành

- `Bootstrap` có root GameObject mang `SceneFlow`; phải chạy từ Bootstrap để manager được tạo.
- `MainMenu` có Button **Play**; `Level01` có Button **Open HUD**, **Close HUD**, **Back to Menu**.
- `HUD` có một Canvas chứa dòng chữ “HUD Loaded”; không tự tạo thêm bản HUD thứ hai.
- Cả bốn scene được thêm vào danh sách scene của player build, với tên không trùng nhau.
- Chỉ cho một thao tác async diễn ra cùng lúc; không dùng `allowSceneActivation = false` ở vòng đầu.

### Tiến trình thao tác

1. Từ Bootstrap, tải `MainMenu` bằng Single và xác nhận chỉ scene mục tiêu cùng đối tượng persistent còn tồn tại theo cấu trúc dự kiến.
2. Trong menu, nhấn **Play** gọi `LoadSingle("Level01")`. Ghi lại thời điểm bắt đầu, giá trị `Progress01` tương ứng và sự kiện scene được nạp.
3. Trong level, nhấn **Open HUD** gọi `LoadAdditive("HUD")`. Xác nhận Level01 và HUD cùng tồn tại, `GetActiveScene()` vẫn cho scene phù hợp với dự án.
4. Nhấn **Open HUD** lần nữa. Xác nhận code không tải thêm bản HUD do đã kiểm tra `isLoaded`.
5. Nhấn **Close HUD** gọi `UnloadAdditive("HUD")`. Xác nhận HUD không còn trong danh sách scene loaded nhưng Level01 vẫn hoạt động.
6. Nhấn **Back to Menu** gọi `LoadSingle("MainMenu")`. Kiểm tra player/UI/audio thuộc Level01 không bị giữ ngoài ý muốn.
7. Lặp vòng menu → level → HUD → menu ít nhất ba lần; theo dõi số lượng manager, lỗi Console, bộ nhớ và trạng thái UI.
8. Tạo player build cho một nền tảng mục tiêu, chạy lại các thao tác và ghi nhận khựng hình hoặc thời gian loading.

### Ma trận kết quả mong đợi

| Mã | Tác vụ | Kết quả mong đợi |
| --- | --- | --- |
| SM-01 | `MainMenu → Level01` dùng Single | Level01 được tải; MainMenu không còn là scene gameplay đang được tải; manager persistent vẫn sống |
| SM-02 | `LoadAdditive("HUD")` | HUD và Level01 cùng loaded; UI HUD xuất hiện đúng một bản |
| SM-03 | Gọi lại Load HUD khi đã loaded | Bỏ qua yêu cầu trùng, không có HUD thứ hai |
| SM-04 | `UnloadAdditive("HUD")` | HUD dỡ, Level01 vẫn loaded và hoạt động |
| SM-05 | Gọi unload HUD lần hai | Có thông báo hoặc bỏ qua an toàn, không phá scene còn lại |
| SM-06 | `Level01 → MainMenu` | Object scene level cũ bị dỡ; tham chiếu persistent không bị lỗi |
| SM-07 | Nhấn liên tiếp khi `IsBusy = true` | Không phát nhiều yêu cầu chuyển scene đồng thời |
| SM-08 | Build chạy trên thiết bị đích | Trình tự đúng, không lỗi thiếu scene, không tăng manager sau nhiều vòng |

**Tự đối chiếu:**

- `Single` thay thế scene gameplay thông thường và thường dỡ object của scene trước đó.
- `Additive` giữ scene cũ, tạo thêm scene mới; việc chọn active scene có thể cần quyết định riêng.
- `UnloadSceneAsync` có thể dỡ HUD mà không dỡ Level01; asset liên quan không chắc được giải phóng ngay.
- `AsyncOperation.isDone` cho biết thao tác đã hoàn thành. `Progress01` minh họa giá trị hiển thị, không tương đương phần trăm thời gian chính xác.
- Manager persistent phải được quản lý để tránh hai bản tồn tại sau nhiều lượt chuyển scene.
- Một lượt chạy thành công trong Editor không chứng minh bản Android/iOS/WebGL hoặc thiết bị đích đạt cùng thời gian chuyển và cùng mức dùng bộ nhớ.

### Câu hỏi suy luận

1. Nếu gắn `SceneFlow` lên GameObject thuộc `MainMenu` và không gọi `DontDestroyOnLoad`, điều gì có thể xảy ra với coroutine khi chuyển Single sang `Level01`?
2. Vì sao `sceneLoaded` không có nghĩa “mọi AI, camera, âm thanh và network của level đã sẵn sàng”?
3. Nếu HUD đang là active scene, nên làm gì trước khi gỡ HUD theo quy tắc của ví dụ?
4. Vì sao không nên gọi `LoadScene` đồng bộ để cố phá một yêu cầu async đang chờ `allowSceneActivation`?
5. Sau khi unload HUD, bộ nhớ texture chưa giảm. Điều này có nhất thiết chứng minh `UnloadSceneAsync` thất bại không?

**Đáp án định hướng:** (1) GameObject và coroutine có thể bị dỡ, khiến code theo dõi transition không chạy đến cuối; (2) các hệ thống còn có bước khởi tạo riêng; (3) chuyển active scene sang một scene khác đang loaded và hợp lệ trước khi unload; (4) hoạt động đó có thể ép hoàn thành các operation trước, không phải cơ chế cancel; (5) không, vì asset có thể vẫn được giữ bởi reference hoặc cơ chế tài nguyên khác.

## 11. Ghi nhớ khi áp dụng vào dự án GAME_UNITY

Khi thiết kế việc chuyển màn trong Unity, hãy kiểm tra theo thứ tự:

1. **Scene đích** đã lưu và có mặt trong cấu hình build chưa?
2. **Chế độ tải:** cần thay thế bằng `Single` hay giữ nhiều scene bằng `Additive`?
3. **Cách tải:** dùng `LoadScene` đơn giản hay `LoadSceneAsync` để theo dõi tiến độ và điều khiển giao diện?
4. **Vòng đời:** controller, loading UI, audio manager và các tham chiếu scene có còn hợp lệ sau chuyển không?
5. **Gỡ scene:** đang dỡ đúng scene chưa, có giữ lại một scene hợp lệ và đã quản lý asset phụ thuộc chưa?
6. **Đo lường:** đã thử nhiều lượt chuyển, theo dõi lỗi và đo frame time/bộ nhớ trên thiết bị đích chưa?

Việc tải scene là một quy trình gồm **chọn nội dung, chuẩn bị, kích hoạt, khởi tạo gameplay, dỡ nội dung cũ và quản lý tài nguyên**. Dùng đúng `SceneManager`, `AsyncOperation`, callback MonoBehaviour và quy tắc sở hữu prefab/asset giúp hệ thống chuyển màn ổn định, dễ mở rộng và dễ kiểm tra hiệu năng trong bản phát hành.
