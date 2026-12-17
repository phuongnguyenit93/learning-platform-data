# Sử dụng additive scene cho nội dung và hệ thống nhiều lớp

> **Chương:** Quản lý scene  
> **Module:** `GAME_UNITY` — Phát triển và phát hành trò chơi bằng Unity; tổ chức scene, GameObject và prefab; lập trình hành vi với C# và MonoBehaviour; tích hợp vật lý, hình ảnh, âm thanh; quản lý tài nguyên và đo hiệu năng trên thiết bị đích.

## Mục tiêu học tập

Sau bài này, người học có thể:

1. Giải thích **additive scene** là gì và phân biệt `LoadSceneMode.Additive` với `LoadSceneMode.Single`.
2. Thiết kế một dự án có nhiều lớp scene: **Bootstrap**, các hệ thống dùng chung, giao diện và từng khu vực nội dung.
3. Dùng `SceneManager.LoadSceneAsync`, `SceneManager.UnloadSceneAsync`, `SceneManager.GetSceneByName` và `SceneManager.SetActiveScene` để nạp, chuyển và dỡ nội dung.
4. Xác định scene sở hữu một GameObject, hiểu tác dụng của **active scene**, quản lý tham chiếu, sự kiện và vòng đời `MonoBehaviour` khi scene được dỡ.
5. Nhận biết vấn đề về camera, âm thanh, UI, vật lý, ánh sáng, tài nguyên và bộ nhớ khi nhiều scene cùng tồn tại.
6. Kiểm thử một luồng chuyển khu vực trong Unity Editor và bản build trên thiết bị đích, đồng thời chỉ ra các trường hợp lỗi cần xử lý.

## 1. Additive scene là gì, và tại sao cần đến nó?

Trong Unity, **Scene** chứa tập hợp GameObject, component, Transform và các thiết lập cần thiết để tạo một không gian hoạt động: menu, màn chơi, khu vực thế giới hoặc lớp giao diện. Một ứng dụng không nhất thiết chỉ có một scene đang được nạp.

`LoadSceneMode.Single` và `LoadSceneMode.Additive` thể hiện hai cách nạp khác nhau:

| Cách nạp | Điều xảy ra với các scene đang được nạp | Trường hợp sử dụng |
| --- | --- | --- |
| **Single** | Unity nạp scene được yêu cầu và dỡ những scene đã nạp trước đó theo cơ chế Single. | Chuyển hẳn từ màn hình này sang màn hình khác theo kiến trúc đơn giản. |
| **Additive** | Nạp thêm scene vào tập các scene hiện có, giữ những scene đang nạp trước đó. | Giữ UI/âm thanh dùng chung trong khi thay vùng chơi; ghép nhiều phần của thế giới; tải nội dung theo khu vực. |

Ví dụ: một trò chơi có lớp hệ thống âm thanh, HUD và khu rừng. Khi người chơi bước vào hang động, ta muốn nạp khu hang trong lúc hệ thống âm thanh và giao diện vẫn tồn tại. Thay vì buộc mọi thành phần vào cùng một scene khổng lồ, có thể giữ lớp **Systems/UI**, nạp **Cave** additively, rồi dỡ **Forest** sau khi chuyển thành công.

```mermaid
flowchart TB
    B[Bootstrap: điểm khởi động và điều phối]
    B --> S[Systems: âm thanh, trạng thái phiên chơi]
    B --> U[UI: Canvas, HUD, menu]
    B --> F[Forest: đối tượng, địa hình, gameplay]
    F -. chuyển khu vực .-> C[Cave: nạp additive rồi thay Forest]
```

Điểm quan trọng: **additive là cách quản lý nhiều scene cùng được nạp**, không phải một hệ thống tự động giải quyết toàn bộ quá trình truyền dữ liệu, giải phóng tài nguyên, chuyển camera hay tối ưu hiệu năng. Những điều đó vẫn cần kiến trúc và mã điều phối rõ ràng.

## 2. Phân chia scene theo lớp trách nhiệm

Tổ chức scene thành những lớp có mục đích riêng giúp tránh việc một scene phải biết và sở hữu tất cả các hệ thống.

| Lớp scene | Có thể chứa | Nên sống bao lâu? | Điều cần tránh |
| --- | --- | --- | --- |
| `Bootstrap` | GameObject điều phối, script chuyển scene, cấu hình điểm bắt đầu. | Từ khi khởi động đến khi kết thúc phiên hoặc đổi hẳn luồng ứng dụng. | Dỡ Bootstrap khi chính nó đang chạy các coroutine chuyển scene. |
| `Systems` | Hệ thống âm thanh, trạng thái người chơi, dịch vụ lưu tiến trình, điều phối nhiệm vụ. | Xuyên suốt nhiều khu vực gameplay nếu thiết kế yêu cầu. | Tạo bản sao manager mỗi lần nạp một khu vực. |
| `UI` | HUD, Canvas, màn hình tải, EventSystem cần dùng chung. | Xuyên suốt một số màn hoặc chế độ chơi. | Có nhiều EventSystem hoạt động không có chủ đích. |
| `Forest`, `Cave`, `Level02` | Mô hình, sprite, đèn, collider, AI, prefab instance, điểm xuất hiện và nội dung riêng của khu vực. | Chỉ khi người chơi cần nội dung ấy. | Để dữ liệu và tham chiếu sống lâu phụ thuộc vào đối tượng sắp bị dỡ. |

Đây chỉ là **một cấu trúc tham khảo**. Trò chơi nhỏ có thể gộp UI và Systems vào Bootstrap; trò chơi lớn có thể chia môi trường thành các ô tải theo vị trí người chơi. Một Scene không phải là một service: **scene quản lý tập GameObject cùng vòng đời**, còn component hoặc lớp C# bên trong mới hiện thực chức năng cụ thể.

### Ví dụ Hierarchy trong thời điểm đang chơi

```text
Các scene đang mở trong Hierarchy
├─ Bootstrap
│  └─ SceneFlowController (GameObject)
│     └─ AdditiveWorldSwitcher (MonoBehaviour)
├─ Systems
│  ├─ AudioController
│  └─ SessionState
├─ UI
│  ├─ EventSystem
│  └─ Canvas
│     └─ HUD
└─ Forest (active scene)
   ├─ Environment
   ├─ SpawnPoints
   └─ Enemies
```

Trong sơ đồ này, các GameObject trong `Forest` sẽ bị hủy khi scene `Forest` được dỡ; những GameObject thuộc `Bootstrap`, `Systems` và `UI` vẫn tiếp tục tồn tại nếu các scene ấy được giữ. Người phát triển cần biết rõ **đối tượng thuộc scene nào** trước khi quyết định nơi đặt state, script hoặc tài nguyên cần sống lâu.

## 3. Chuẩn bị scene trong Unity Editor và bản build

Để thử quy trình, chuẩn bị ba scene tên **duy nhất** là `Bootstrap`, `Forest` và `Cave`:

1. Tạo `Bootstrap.unity`, thêm một GameObject `SceneFlowController`. Scene này sẽ chứa script điều phối load/unload ở mục 5.
2. Tạo `Forest.unity` với một vài GameObject phân biệt dễ nhận biết, ví dụ `Tree`, `Ground`, `ForestLabel` hoặc mô hình/sprite mẫu.
3. Tạo `Cave.unity` với các GameObject khác, chẳng hạn `Rock`, `CaveGround`, `CaveLabel`.
4. Đưa các scene cần nạp lúc chạy vào danh sách scene được đưa vào **build**. Tùy phiên bản Unity, danh sách này nằm trong **File > Build Profiles** hoặc **File > Build Settings**. Đặt `Bootstrap` làm scene đầu tiên nếu ứng dụng phải khởi động từ đó.
5. Mở `Bootstrap` làm scene gốc để chạy thử. Có thể mở thêm scene khác trong Editor bằng **Open Scene Additive** để quan sát multi-scene editing; thao tác này **không thay thế mã nạp scene lúc runtime**.

`SceneManager.LoadSceneAsync("Forest", LoadSceneMode.Additive)` yêu cầu Unity tìm đúng scene có thể nạp bằng tên hoặc đường dẫn hợp lệ. Với dự án dùng danh sách scene trong build, hãy bảo đảm `Forest` và `Cave` được đưa vào đó; nếu dùng cơ chế khác như AssetBundles hoặc Addressables, quy trình nạp và quản lý handle sẽ khác và phải được thiết kế riêng. Đừng giả định cứ có file `.unity` trong `Assets` là mọi bản build đều nạp được bằng tên.

**Đặt tên scene không trùng nhau** giúp `GetSceneByName` và những lời gọi nạp theo tên dễ hiểu. Nếu có scene trùng tên ở hai thư mục, hãy dùng đường dẫn scene hoặc định danh phù hợp thay vì dựa vào tên ngắn dễ nhập nhằng.

### Multi-scene editing trong Editor

Khi mở nhiều scene additively trong Editor, Hierarchy hiển thị các scene thành những nhóm riêng. Bạn có thể kéo một GameObject giữa các nhóm scene để thay đổi scene sở hữu nó; lưu thay đổi vào **đúng scene**. Một scene được đánh dấu là **active scene**; lựa chọn đó ảnh hưởng nơi một số GameObject mới được tạo và thiết lập cảnh đang được sử dụng. Hãy lưu từng scene trước khi build để tránh chỉ có kết quả đúng trong một phiên Editor chưa lưu.

## 4. Những API chính của SceneManager

Namespace cần dùng:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;
```

| API | Công dụng | Điều cần nhớ |
| --- | --- | --- |
| `SceneManager.LoadSceneAsync(name, LoadSceneMode.Additive)` | Bắt đầu nạp scene bổ sung mà không dỡ các scene hiện tại. | Trả về `AsyncOperation`; đợi hoàn tất trước khi truy cập nội dung của scene mới. |
| `SceneManager.UnloadSceneAsync(scene)` | Bắt đầu dỡ scene đã nạp và các GameObject thuộc scene đó. | Phải còn scene khác hợp lệ được nạp; không nên dỡ scene đang chứa bộ điều phối cần tiếp tục chạy. |
| `SceneManager.GetSceneByName(name)` | Lấy `Scene` đang được quản lý theo tên. | Kiểm tra `IsValid()` và `isLoaded` trước khi dùng. |
| `SceneManager.SetActiveScene(scene)` | Chọn một scene đã nạp làm active. | Không đồng nghĩa dỡ/tắt các scene khác hoặc đặt lại trạng thái GameObject. |
| `SceneManager.GetActiveScene()` | Xem scene hiện được đánh dấu active. | Hữu ích để xác minh sau khi nạp hay chuyển khu vực. |
| `SceneManager.sceneLoaded` | Sự kiện khi một scene được nạp xong. | Cho phép hệ thống sống lâu phản ứng với scene mới. |
| `SceneManager.sceneUnloaded` | Sự kiện khi một scene bị dỡ. | Hữu ích để thu dọn liên kết hoặc ghi log chẩn đoán. |

Ví dụ nạp đơn giản nhất:

```csharp
AsyncOperation operation = SceneManager.LoadSceneAsync(
    "Forest", LoadSceneMode.Additive);

// Trong một coroutine có thể dùng: yield return operation;
```

**Bất đồng bộ không có nghĩa mọi công việc đều không tốn thời gian trên main thread.** Nạp asset, khởi tạo GameObject, chạy `Awake`/`OnEnable`/`Start` và kích hoạt scene vẫn có thể gây giật khung hình. Cần quan sát trên bản build thực tế khi kích thước scene lớn.

## 5. Ví dụ hoàn chỉnh: nạp khu mới, đặt active, dỡ khu cũ

Tạo file **`AdditiveWorldSwitcher.cs`** với script dưới đây và gắn lên `SceneFlowController` trong scene **`Bootstrap`**. Mẫu này giữ Bootstrap trong bộ nhớ, cho phép chuyển giữa hai scene nội dung `Forest` và `Cave` bằng menu ngữ cảnh ở Play Mode.

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public class AdditiveWorldSwitcher : MonoBehaviour
{
    [SerializeField] private string bootstrapSceneName = "Bootstrap";
    [SerializeField] private string forestSceneName = "Forest";
    [SerializeField] private string caveSceneName = "Cave";

    private string currentContentSceneName = string.Empty;
    private bool isTransitioning;

    [ContextMenu("Load Forest (Play Mode)")]
    public void LoadForest()
    {
        RequestSwitch(forestSceneName);
    }

    [ContextMenu("Load Cave (Play Mode)")]
    public void LoadCave()
    {
        RequestSwitch(caveSceneName);
    }

    private void RequestSwitch(string nextName)
    {
        // Bỏ qua yêu cầu đồng thời khi đang chuyển scene.
        if (!Application.isPlaying || isTransitioning) return;
        StartCoroutine(SwitchRoutine(nextName));
    }

    private IEnumerator SwitchRoutine(string nextName)
    {
        isTransitioning = true;

        if (string.IsNullOrWhiteSpace(nextName)
            || nextName == bootstrapSceneName)
        {
            Debug.LogError("Tên scene nội dung không hợp lệ.", this);
            isTransitioning = false;
            yield break;
        }

        Scene next = SceneManager.GetSceneByName(nextName);

        if (!next.IsValid() || !next.isLoaded)
        {
            if (!Application.CanStreamedLevelBeLoaded(nextName))
            {
                Debug.LogError($"Không thể nạp scene: {nextName}", this);
                isTransitioning = false;
                yield break;
            }

            AsyncOperation load = SceneManager.LoadSceneAsync(
                nextName, LoadSceneMode.Additive);

            if (load == null)
            {
                Debug.LogError($"Không tạo được thao tác nạp {nextName}", this);
                isTransitioning = false;
                yield break;
            }

            yield return load;
            next = SceneManager.GetSceneByName(nextName);
        }

        if (!next.IsValid() || !next.isLoaded
            || !SceneManager.SetActiveScene(next))
        {
            Debug.LogError($"Scene chưa sẵn sàng: {nextName}", this);
            isTransitioning = false;
            yield break;
        }

        string previousName = currentContentSceneName;
        currentContentSceneName = nextName;

        // Khu mới được nạp và chọn active trước khi dỡ khu cũ.
        if (!string.IsNullOrEmpty(previousName) && previousName != nextName)
        {
            Scene previous = SceneManager.GetSceneByName(previousName);
            if (previous.IsValid() && previous.isLoaded)
            {
                AsyncOperation unload = SceneManager.UnloadSceneAsync(previous);
                if (unload != null) yield return unload;
            }
        }

        Debug.Log($"Active scene: {SceneManager.GetActiveScene().name}", this);
        isTransitioning = false;
    }

    [ContextMenu("Return to Bootstrap (Play Mode)")]
    public void ReturnToBootstrap()
    {
        if (!Application.isPlaying || isTransitioning) return;
        StartCoroutine(ReturnRoutine());
    }

    private IEnumerator ReturnRoutine()
    {
        isTransitioning = true;
        Scene bootstrap = SceneManager.GetSceneByName(bootstrapSceneName);

        if (!bootstrap.IsValid() || !bootstrap.isLoaded
            || !SceneManager.SetActiveScene(bootstrap))
        {
            Debug.LogError("Bootstrap chưa được nạp.", this);
            isTransitioning = false;
            yield break;
        }

        if (!string.IsNullOrEmpty(currentContentSceneName))
        {
            Scene content = SceneManager.GetSceneByName(currentContentSceneName);
            if (content.IsValid() && content.isLoaded)
            {
                AsyncOperation unload = SceneManager.UnloadSceneAsync(content);
                if (unload != null) yield return unload;
            }
        }

        currentContentSceneName = string.Empty;
        Debug.Log("Đã quay về Bootstrap.", this);
        isTransitioning = false;
    }
}
```

### Cách vận hành thử

1. Đảm bảo scene `Bootstrap` được nạp và có GameObject mang `AdditiveWorldSwitcher`. Trong Inspector, kiểm tra ba tên scene là `Bootstrap`, `Forest`, `Cave`.
2. Nhấn **Play**. Mở menu ngữ cảnh của component, chọn **Load Forest (Play Mode)**. Unity nạp `Forest` theo chế độ Additive và gọi `SetActiveScene` cho `Forest`.
3. Chọn **Load Cave (Play Mode)**. Unity nạp thêm `Cave`, chọn `Cave` làm active rồi dỡ scene nội dung cũ `Forest`. GameObject thuộc Bootstrap vẫn còn hoạt động.
4. Chọn **Return to Bootstrap (Play Mode)**. Script đặt Bootstrap làm active **trước** khi dỡ `Cave`, rồi xóa thông tin scene nội dung đang theo dõi.
5. Kiểm tra Hierarchy, Console và `SceneManager.GetActiveScene().name` ở từng bước; nếu scene không nạp, kiểm tra danh sách scene trong bản build và tên chính xác.

**Điều kiện của ví dụ:** chỉ script này quản lý **một scene nội dung hiện hành**; các scene hệ thống dùng chung nếu có phải được nạp và giữ bởi Bootstrap hoặc một bộ điều phối khác. Tên scene cần duy nhất. Trong lúc coroutine chuyển scene đang chạy, các yêu cầu mới được bỏ qua bằng `isTransitioning`; trò chơi hoàn chỉnh có thể thêm hàng đợi, loading screen, xử lý lỗi và quy trình khôi phục. Mẫu cũng giả định việc nạp/dỡ hoàn tất bình thường; các trường hợp khó như mất dữ liệu, thay thế scene từ bên ngoài hoặc thất bại trong lúc tải cần cơ chế phục hồi thích hợp.

### Nạp một lớp UI dùng chung khi khởi động

Để thực hành mô hình nhiều lớp thật sự, tạo thêm file **`PersistentUiLoader.cs`**, gắn lên một GameObject trong `Bootstrap`. Script này nạp `UI` một lần theo Additive và giữ scene đó khi chuyển giữa `Forest` và `Cave`:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public class PersistentUiLoader : MonoBehaviour
{
    [SerializeField] private string uiSceneName = "UI";

    private IEnumerator Start()
    {
        Scene ui = SceneManager.GetSceneByName(uiSceneName);
        if (ui.IsValid() && ui.isLoaded) yield break;

        if (string.IsNullOrWhiteSpace(uiSceneName)
            || !Application.CanStreamedLevelBeLoaded(uiSceneName))
        {
            Debug.LogError($"Không thể nạp lớp UI: {uiSceneName}", this);
            yield break;
        }

        AsyncOperation load = SceneManager.LoadSceneAsync(
            uiSceneName, LoadSceneMode.Additive);

        if (load != null) yield return load;
    }
}
```

Thêm `UI` vào danh sách scene của build. Khi bắt đầu Play Mode từ `Bootstrap`, `PersistentUiLoader` nạp UI; **không** gọi `SetActiveScene(UI)` nên Bootstrap vẫn giữ vai trò active cho đến khi bộ điều phối chuyển sang khu chơi. Trong ví dụ này, hai script khởi động và chuyển khu là độc lập: chỉ chọn **Load Forest** sau khi đã thấy UI nạp xong. Với sản phẩm thực tế, bộ điều phối nên chờ việc nạp các lớp bắt buộc hoàn tất trước khi mở gameplay, thay vì phụ thuộc thao tác thủ công.

### Vì sao phải nạp khu mới trước khi dỡ khu cũ?

Thứ tự **nạp khu đích → xác minh đã nạp → chọn active → dỡ khu nguồn** tạo cơ hội giữ UI và hệ thống chuyển cảnh trong lúc tải. Cách này có một đánh đổi: trong khoảng chuyển tiếp, cả hai khu có thể cùng chiếm bộ nhớ. Với thiết bị có giới hạn RAM, cần thiết kế loading screen, tối ưu kích thước khu, hoặc có giai đoạn giải phóng khu cũ trước khi tải tiếp. Không có thứ tự duy nhất đúng cho mọi loại trò chơi.

## 6. Active scene khác với scene đang được nạp

Một thời điểm có thể có **nhiều scene đã nạp** (`scene.isLoaded == true`), nhưng chỉ **một scene active** theo quản lý của `SceneManager`. Gọi:

```csharp
Scene forest = SceneManager.GetSceneByName("Forest");

if (forest.IsValid() && forest.isLoaded)
{
    bool changed = SceneManager.SetActiveScene(forest);
    Debug.Log($"Đặt Forest active: {changed}");
}
```

`SetActiveScene` chủ yếu xác định **scene đích mặc định cho các GameObject mới được tạo bằng script** và những **thiết lập ánh sáng theo active scene** mà Unity sử dụng. Nó **không** tự đổi `activeSelf` của GameObject, tắt camera cũ, chuyển người chơi sang vị trí mới hoặc tự dỡ scene trước đó.

Ví dụ, nếu `Forest` active và mã gọi `Instantiate(enemyPrefab)` mà không gán lại scene, GameObject mới thường thuộc `Forest`. Nếu sau đó dỡ `Forest`, các instance thuộc scene ấy cũng bị hủy. Đó là hành vi mong muốn với kẻ địch của khu rừng, nhưng không phù hợp với bộ quản lý phiên chơi cần sống qua nhiều khu vực.

Khi cần chỉ định scene sở hữu GameObject, có thể dùng:

```csharp
Scene target = SceneManager.GetSceneByName("Forest");

if (target.IsValid() && target.isLoaded)
{
    GameObject spawned = Instantiate(enemyPrefab);
    SceneManager.MoveGameObjectToScene(spawned, target);
}
```

Đoạn mã giả định đang chạy trong một `MonoBehaviour` có trường `enemyPrefab` kiểu `GameObject` đã gán. `MoveGameObjectToScene` yêu cầu GameObject được di chuyển là **root GameObject** và scene đích đã nạp; nếu đối tượng có parent thì cần xử lý cấu trúc cha–con trước. Các đoạn mã ngắn ở mục này là minh họa API, không phải file script độc lập để dán vào Unity không kèm lớp.

## 7. Quản lý vòng đời và sự kiện khi load/unload

Nạp additive khởi tạo các GameObject/component thuộc scene mới. Các callback như `Awake()`, `OnEnable()` và `Start()` của những `MonoBehaviour` phù hợp sẽ được Unity gọi theo vòng đời; dỡ scene dẫn đến việc các GameObject thuộc scene bị hủy theo quá trình unload.

Một bộ điều phối nằm trong Bootstrap có thể lắng nghe sự kiện scene:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public class SceneLifecycleLogger : MonoBehaviour
{
    private void OnEnable()
    {
        SceneManager.sceneLoaded += HandleSceneLoaded;
        SceneManager.sceneUnloaded += HandleSceneUnloaded;
    }

    private void OnDisable()
    {
        SceneManager.sceneLoaded -= HandleSceneLoaded;
        SceneManager.sceneUnloaded -= HandleSceneUnloaded;
    }

    private void HandleSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        Debug.Log($"Đã load: {scene.name}, mode={mode}", this);
    }

    private void HandleSceneUnloaded(Scene scene)
    {
        Debug.Log($"Đã unload: {scene.name}", this);
    }
}
```

Gắn script này vào GameObject trong `Bootstrap`; khi chuyển `Forest`/`Cave`, Console sẽ hiển thị các scene được nạp và dỡ. Với scene mới được nạp, `sceneLoaded` xảy ra sau giai đoạn `OnEnable` của scene ấy và trước `Start` trong luồng nạp thông thường; không nên trông đợi `sceneLoaded` chạy trước `Awake` của các đối tượng mới.

### Vấn đề tham chiếu giữa các scene

Ví dụ, HUD thuộc scene `UI` muốn hiển thị máu của `Player` thuộc `Forest`. Nếu người chơi chuyển sang `Cave`, instance Player cũ có thể bị hủy cùng Forest. HUD giữ tham chiếu cũ sẽ không tự động nhận Player mới.

Một luồng kết nối hợp lý:

1. Khi scene `Forest` nạp xong, bộ điều phối tìm **đúng nhân vật đang sử dụng** bằng điểm đăng ký hoặc tham chiếu đã được công bố của scene mới.
2. Bộ điều phối trao tham chiếu `HealthComponent` cho HUD thông qua phương thức có kiểu, ví dụ `hud.Bind(playerHealth)`.
3. HUD hủy đăng ký sự kiện từ `HealthComponent` cũ trước khi đăng ký nguồn mới; ngay sau đó đọc trạng thái hiện tại để hiển thị đúng.
4. Trước khi dỡ scene hoặc khi nhân vật thay đổi, HUD được `Unbind()` và không tiếp tục gọi API của đối tượng đã bị hủy.

Không nên dựa vào việc kéo một tham chiếu từ prefab asset tới GameObject sống riêng trong một scene khác. Trong multi-scene editing, các tham chiếu cố định xuyên scene cũng có những giới hạn khi lưu/serialize. Nối ở runtime hoặc qua một hệ thống đăng ký có chủ sở hữu rõ ràng thường phù hợp hơn; tránh lạm dụng `FindObjectOfType`/tìm toàn scene mỗi frame.

### Dùng `DontDestroyOnLoad` khi nào?

`DontDestroyOnLoad(gameObject)` giữ GameObject qua những lần chuyển scene kiểu Single bằng cách đưa nó sang khu vực scene đặc biệt do Unity quản lý. Nhưng nếu đã thiết kế một scene `Systems` **được giữ nạp additively**, các GameObject trong đó thường **không cần** `DontDestroyOnLoad`. Dùng lẫn cả hai mà không có quy ước có thể khiến manager xuất hiện nhiều bản, khó tìm scene sở hữu và khó thu dọn.

Một quy tắc đơn giản: **giữ scene** khi một tập đối tượng nên có cùng vòng đời; chỉ cân nhắc `DontDestroyOnLoad` cho những đối tượng cần tồn tại qua cơ chế thay thế scene mà không có scene sở hữu cố định phù hợp.

## 8. Nhiều scene cùng nạp ảnh hưởng camera, UI, âm thanh và vật lý thế nào?

Additive scene chỉ quy định **cách nạp scene**. Các hệ thống trong những scene ấy vẫn tương tác theo cấu hình runtime:

| Hệ thống | Rủi ro khi ghép nhiều scene | Cách tổ chức thực tế |
| --- | --- | --- |
| **Camera** | Nhiều camera cùng bật có thể cùng render, làm thay đổi thứ tự hiển thị hoặc tăng GPU time. | Xác định camera chính và camera hỗ trợ; cấu hình culling mask, depth hoặc camera stacking nếu render pipeline cho phép. |
| **AudioListener** | Nhiều listener hoạt động khiến Unity cảnh báo và kết quả âm thanh không như dự kiến. | Duy trì một listener được bật cho góc nghe chính; bố trí `AudioSource` theo scene hoặc trong Systems. |
| **EventSystem / UI** | Nạp trùng nhiều EventSystem, Canvas hoặc HUD có thể gây phản hồi đầu vào sai, giao diện chồng lấn. | Đặt một EventSystem chủ đạo và chủ động quản lý Canvas/đầu vào theo trạng thái trò chơi. |
| **Vật lý 2D/3D** | Collider/Rigidbody giữa các scene có thể cùng tham gia mô phỏng nếu ở cùng physics scene. | Mặc định hiểu rằng Additive **không tự tạo physics world cách ly**; cần cấu hình physics scene riêng có chủ đích nếu muốn tách. |
| **Ánh sáng** | Mỗi khu có đèn, reflection probe, lightmap; active scene và phương án bake ảnh hưởng kết quả. | Phân vai nguồn sáng và scene sở hữu thiết lập; kiểm tra sau khi nạp/dỡ. |
| **AI / NavMesh** | Nhân vật có thể cần đi qua ranh giới khu vực vừa nạp. | Chuẩn bị dữ liệu navigation/bề mặt phù hợp và đồng bộ với thời điểm scene sẵn sàng. |
| **Tài nguyên** | Hai khu đồng thời giữ texture, mesh, audio và bộ nhớ. | Đo bộ nhớ đỉnh lúc chuyển khu; tải theo ngân sách thiết bị và giải phóng ở thời điểm thích hợp. |

### Một lưu ý về physics scene

Trong cấu hình thông thường, nhiều scene additive dùng chung **physics scene mặc định**. Do đó collider ở `Forest` và `Cave` có thể tương tác nếu chúng nằm cùng không gian, có layer cho phép và thoả các điều kiện vật lý. Unity có khả năng tạo physics scene cục bộ trong các trường hợp dùng `LoadSceneParameters`/`LocalPhysicsMode` phù hợp; đây là lựa chọn **tường minh**, không phải mặc định của `LoadSceneMode.Additive`. Hãy phân biệt Physics 2D và Physics 3D vì chúng dùng hệ component/API khác nhau.

### Ánh sáng và Light Probes

Khi ghép nhiều scene có ánh sáng riêng, cần kiểm tra **lighting settings** của active scene, nguồn sáng đang bật, lightmap và cách những đối tượng mới được chiếu sáng. Đối với scene có sử dụng **Light Probes** được nạp/dỡ theo Additive, dữ liệu probe có thể cần cập nhật việc chia tứ diện bằng `LightProbes.Tetrahedralize()` sau khi các scene thay đổi để nội suy ánh sáng hoạt động đúng. Thao tác này có chi phí tính toán; không nên gọi lặp mỗi frame. Với môi trường nhiều khu, cần lập kế hoạch bake và test ánh sáng ở các ranh giới.

## 9. Bộ nhớ và hiệu năng: nạp bất đồng bộ vẫn phải đo

Trò chơi có thể nạp additive vì muốn chia tải nội dung, nhưng **chia scene tự nó không làm giảm chi phí** nếu tất cả scene luôn được giữ nạp. Lợi ích về bộ nhớ xuất hiện khi chỉ giữ các khu thực sự cần thiết và dỡ phần đã đi qua.

Quá trình chuyển `Forest` sang `Cave` thường có các pha:

```mermaid
sequenceDiagram
    participant P as Player
    participant F as SceneFlowController
    participant C as Cave
    participant W as Forest
    P->>F: Yêu cầu sang Cave
    F->>C: LoadSceneAsync(Additive)
    C-->>F: Nạp xong
    F->>F: SetActiveScene(Cave)
    F->>W: UnloadSceneAsync(Forest)
    W-->>F: Dỡ xong
    F-->>P: Hoàn tất chuyển khu
```

Đoạn ví dụ chỉ mô tả thứ tự điều phối. Ở giữa, **hai scene cùng tồn tại**, nên phải tính dung lượng cho cả hai. Khi `UnloadSceneAsync` hoàn tất, các GameObject thuộc scene bị dỡ đã được xử lý; tuy nhiên các **asset** như texture, mesh và audio không nhất thiết được thu hồi khỏi bộ nhớ ngay lập tức. Tài nguyên có thể vẫn được tham chiếu bởi scene khác, biến `static`, cache hoặc hệ thống quản lý asset. `Resources.UnloadUnusedAssets()` có thể hỗ trợ thu dọn asset không còn dùng khi thích hợp, nhưng thao tác này có chi phí và cần lựa chọn thời điểm hợp lý. Với Addressables, dùng đúng vòng đời release của hệ thống Addressables nếu dự án sử dụng nó.

**Nên đo những gì trên bản build thiết bị đích?**

- **Thời gian khung hình** khi bắt đầu tải, khi scene mới được kích hoạt và lúc dỡ scene cũ; phân biệt thời gian CPU/GPU nếu công cụ hỗ trợ.
- **Đỉnh bộ nhớ** khi hai khu cùng nạp; không chỉ xem dung lượng sau khi unload.
- **Cấp phát bộ nhớ/GC**, đặc biệt nếu listener, asset và object được tạo nhiều trong chuyển khu.
- **Độ ổn định** sau nhiều lần đổi khu: số manager, AudioListener, Camera và các đăng ký event có tăng không?
- **Khả năng tương tác** trong quá trình tải: loading screen, input, âm thanh nền và phản hồi khi người dùng yêu cầu thao tác khác.

Unity Profiler và thông tin từ thiết bị là căn cứ đánh giá. Không suy ra ứng dụng chạy mượt trên điện thoại chỉ vì `LoadSceneAsync` trả về `AsyncOperation`. Trường hợp dùng `allowSceneActivation = false` để trì hoãn kích hoạt cần hiểu `progress` thường dừng ở khoảng `0.9` cho tới khi cho phép kích hoạt; việc trì hoãn còn có thể chặn những thao tác bất đồng bộ trong hàng đợi. Đây là kỹ thuật cần dùng có chủ đích và kiểm chứng kỹ.

## 10. Những lỗi thường gặp và cách chẩn đoán

| Hiện tượng | Nguyên nhân khả dĩ | Cách kiểm tra |
| --- | --- | --- |
| Scene không nạp trong bản build nhưng mở được ở Editor | Scene chưa nằm trong danh sách build, tên/đường dẫn sai, hoặc asset không được phân phối đúng cơ chế. | Kiểm tra Build Profiles/Build Settings, `Application.CanStreamedLevelBeLoaded` và nhật ký build. |
| Sau khi load Additive, đối tượng mới tạo lại thuộc scene cũ | Chưa gọi `SetActiveScene` hoặc tạo đối tượng ở scene khác có chủ đích. | Log `SceneManager.GetActiveScene().name`, xem scene sở hữu GameObject trong Hierarchy. |
| Bấm chuyển hai lần, xuất hiện hai bản nội dung | Không chặn yêu cầu lặp hoặc không kiểm tra `isLoaded`. | Dùng cờ trạng thái, kiểm tra scene đang nạp, không chạy nhiều coroutine cạnh tranh. |
| UI mất dữ liệu sau khi chuyển khu | HUD giữ tham chiếu tới nhân vật thuộc scene đã bị dỡ. | Hủy liên kết cũ, đăng ký nguồn mới và làm mới dữ liệu. |
| Có hai bản nhạc hoặc hai âm nghe trùng | Scene khu vực cũng chứa AudioController/AudioListener dùng chung. | Quy định chủ sở hữu hệ thống âm thanh và số listener hoạt động. |
| Ánh sáng thay đổi đột ngột | Active scene, nguồn sáng, probe hoặc dữ liệu bake không phù hợp. | Kiểm tra scene active, lighting settings, lightmap và Light Probes. |
| Unload rồi RAM vẫn cao | Asset chưa được thu hồi, còn tham chiếu hoặc quá trình quản lý bộ nhớ chưa giải phóng. | Dùng Memory Profiler/Profiler, xem tham chiếu asset và vòng đời unload/release. |
| Dỡ khu đang chứa loader khiến quá trình chuyển gián đoạn | Bộ điều phối đặt trong scene bị dỡ thay vì scene sống lâu. | Chuyển loader sang Bootstrap/Systems và giữ scene sở hữu của nó được nạp. |
| Vật lý giữa hai khu gây kết quả bất ngờ | Các scene additive mặc định có thể chia sẻ thế giới vật lý. | Xem layer, collider, vị trí trùng nhau và cấu hình physics scene. |
| Đổi scene khiến lỗi null hoặc listener bị gọi sau khi đối tượng mất | Tham chiếu hoặc đăng ký sự kiện chưa được dọn đúng vòng đời. | Kiểm tra `OnEnable`/`OnDisable`, `sceneUnloaded`, thứ tự bind/unbind và `UnityEngine.Object` bị hủy. |

Với lỗi phức tạp, ghi **tên scene active, danh sách scene đang nạp, scene sở hữu các GameObject quan trọng, số listener và đỉnh bộ nhớ** ngay trước/sau chuyển khu. Những bằng chứng này thường giúp xác định lỗi rõ hơn một thông báo `NullReferenceException` đơn lẻ.

## 11. Thực hành: ghép Bootstrap, UI và hai khu vực

**Tình huống:** xây dựng một mẫu trò chơi khám phá có hai khu `Forest` và `Cave`; HUD và hệ thống âm thanh phải tiếp tục hoạt động khi chuyển từ khu này sang khu kia. Mục tiêu chính là **quản lý nhiều lớp scene**, không cần hoàn thiện nhân vật hay hệ thống nhiệm vụ.

### Dữ kiện và yêu cầu

- `Bootstrap` chứa `SceneFlowController` và một camera chính; được nạp đầu tiên, phải tồn tại trong toàn bộ bài thực hành.
- `UI` chứa Canvas hiển thị tên khu hiện tại và một EventSystem. Chỉ một EventSystem chủ đạo hoạt động trong mẫu.
- `Forest` có ít nhất ba GameObject đặc trưng; `Cave` có ít nhất ba GameObject khác tên.
- Cả bốn scene `Bootstrap`, `UI`, `Forest`, `Cave` được đưa vào danh sách build; tên không trùng nhau.
- Chuyển `Forest` → `Cave` bằng Additive và dỡ `Forest` sau khi `Cave` đã nạp và active. Sau đó quay về `Bootstrap`.

### Các bước

1. Tạo và lưu bốn scene, đặt `Bootstrap` ở vị trí đầu tiên trong danh sách build. Mở `Bootstrap`, gắn `AdditiveWorldSwitcher` lên `SceneFlowController`.
2. Gắn `PersistentUiLoader` ở mục 5 lên một GameObject trong Bootstrap để nạp scene `UI` một lần theo Additive. Có thể tạm mở `UI` additively trong Editor để dựng giao diện, nhưng cần chạy lại từ Bootstrap để xác minh chính xác luồng nạp runtime. Giữ `UI` được nạp suốt các lần đổi khu.
3. Nhấn Play, gọi **Load Forest (Play Mode)** và xác nhận các GameObject của `Forest` xuất hiện, còn `Bootstrap` và `UI` vẫn tồn tại.
4. Gọi **Load Cave (Play Mode)**, kiểm tra `Cave` active và `Forest` đã được dỡ. Xác nhận không xuất hiện thêm EventSystem/AudioListener không chủ đích.
5. Gọi **Return to Bootstrap (Play Mode)**, xác nhận `Cave` không còn nạp, `Bootstrap` và `UI` vẫn còn, camera/giao diện vẫn hoạt động.
6. Gắn thêm `SceneLifecycleLogger` lên GameObject trong Bootstrap, đọc log các lần `sceneLoaded` và `sceneUnloaded`; giải thích vì sao logger vẫn có thể chạy khi `Forest` bị dỡ.
7. Tạo một GameObject trong lúc `Cave` active, kiểm tra nó thuộc scene nào. Di chuyển về `Bootstrap` bằng `MoveGameObjectToScene` nếu đối tượng cần sống qua quá trình dỡ `Cave`.
8. Build thử cho nền tảng đích nếu có môi trường phù hợp. Kiểm tra thao tác load/unload, theo dõi bộ nhớ đỉnh và so sánh hành vi với Play Mode.

### Tự đối chiếu kết quả

| Thời điểm | Những scene cần được nạp | Active scene kỳ vọng | Điều cần quan sát |
| --- | --- | --- | --- |
| Sau khi khởi động và nạp UI | `Bootstrap`, `UI` | `Bootstrap` hoặc scene đã chủ động chọn | HUD đã xuất hiện, hệ thống điều phối còn hoạt động. |
| Sau `LoadForest` | `Bootstrap`, `UI`, `Forest` | `Forest` | Đối tượng rừng xuất hiện, UI vẫn còn. |
| Sau `LoadCave` | `Bootstrap`, `UI`, `Cave` | `Cave` | Đối tượng rừng biến mất, đối tượng hang xuất hiện. |
| Sau `ReturnToBootstrap` | `Bootstrap`, `UI` | `Bootstrap` | Không còn GameObject thuộc hai scene khu vực. |

**Lưu ý kiểm chứng:** `AdditiveWorldSwitcher` ở mục 5 chỉ xử lý `Bootstrap` và **một scene nội dung hiện hành**; `PersistentUiLoader` nạp `UI` riêng lúc khởi động. Không dùng `LoadSceneMode.Single` để đưa `UI` vào lúc này vì có thể làm mất Bootstrap và scene đang nạp. Scene `UI` cũng phải có cơ chế dỡ riêng nếu về sau ứng dụng không còn cần nó.

### Câu hỏi tự kiểm tra

1. Vì sao `LoadSceneMode.Additive` phù hợp cho HUD dùng chung qua nhiều khu vực?
2. Sau khi load `Cave`, điều gì xảy ra nếu không gọi `SetActiveScene(Cave)` mà tạo một GameObject mới bằng `Instantiate`?
3. Vì sao loader nên nằm trong Bootstrap thay vì nằm trong `Forest`?
4. Khi `Forest` bị dỡ, điều gì xảy ra với các component thuộc `Forest` và tham chiếu mà UI giữ tới chúng?
5. Vì sao cần cân nhắc RAM khi `Forest` và `Cave` đồng thời được nạp trong lúc chuyển cảnh?
6. Additive có tự cô lập vật lý giữa hai scene không? Có tự tắt camera hoặc audio của scene trước không?
7. Vì sao việc dùng `DontDestroyOnLoad` cho mọi manager lại có thể làm phức tạp kiến trúc đã dùng scene `Systems` additively?
8. Vì sao chỉ thấy scene nạp được trong Editor vẫn chưa đủ khẳng định nó nạp được ở bản build?

**Định hướng trả lời:** (1) Có thể giữ UI được nạp khi thay scene nội dung. (2) Active scene vẫn có thể là scene cũ; GameObject mới có thể thuộc scene khác dự định, nên phải kiểm tra/chọn scene đích. (3) Forest sẽ bị dỡ cùng các component của nó. (4) GameObject thuộc Forest bị hủy; UI phải ngắt và nối lại tham chiếu. (5) Hai khu cùng chiếm bộ nhớ trong khoảng giao nhau. (6) Không; phải cấu hình các hệ thống đó có chủ đích. (7) Khó xác định chủ sở hữu và dễ có nhiều bản hệ thống. (8) Bản build chỉ nạp được scene đã được đóng gói và phân phối đúng cơ chế.

## Kết luận

**Additive scene** cho phép Unity giữ nhiều nhóm nội dung hoạt động cùng lúc và dỡ từng nhóm khi không còn cần thiết. Cách tổ chức `Bootstrap`/`Systems`/`UI`/khu vực nội dung giúp một trò chơi có thể duy trì giao diện, âm thanh và trạng thái phiên chơi trong khi chuyển level hoặc tải thế giới theo khu vực. Để sử dụng đúng, cần phối hợp `LoadSceneAsync`, `SetActiveScene` và `UnloadSceneAsync`, xác định scene sở hữu GameObject, thu dọn tham chiếu và listener khi unload, kiểm soát các hệ thống camera–ánh sáng–vật lý–audio và đo bộ nhớ, thời gian khung hình trên thiết bị đích. Đây là nền tảng để phát triển và phát hành những sản phẩm Unity có nhiều lớp scene mà vẫn quản lý được vòng đời, tài nguyên và trải nghiệm tương tác.
