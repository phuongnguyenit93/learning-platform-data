# Dựng màn chờ tải scene bất đồng bộ có nút thử lại và ngăn chuyển cảnh hai lần trong Unity

> **Chương:** Mẫu gameplay Unity  
> **Phạm vi GAME_UNITY:** Xây dựng game từ scene, GameObject/prefab và MonoBehaviour C#, tích hợp giao diện, tải tài nguyên, vật lý, hình ảnh, âm thanh, quản lý bộ nhớ và đo trên thiết bị đích. Bài tập trung vào một **mẫu điều phối chuyển scene an toàn**, gồm màn hình chờ, tải bất đồng bộ, nút thử lại khi bước chuẩn bị gặp lỗi và chống yêu cầu chuyển cảnh trùng. Ví dụ ưu tiên các scene có trong Build Settings/Build Profiles; scene chỉ tồn tại trong Addressables cần đường load riêng.

## Mục tiêu học tập

Sau bài học, bạn có thể:

1. Phân biệt **hiển thị loading UI**, **chuẩn bị phụ thuộc**, **`SceneManager.LoadSceneAsync`**, **kích hoạt scene** và **trả quyền điều khiển**.
2. Thiết kế máy trạng thái `Idle → Preparing → LoadingScene → Idle` hoặc `Failed`, trong đó một thời điểm chỉ có **một** yêu cầu chuyển scene đang thực thi.
3. Đặt loading UI trên một **bootstrap GameObject sống qua chuyển scene** để coroutine và thanh tiến độ không bị hủy cùng scene nguồn.
4. Cập nhật progress chính xác theo những gì Unity cung cấp, không hứa `progress = 1` nghĩa là “mọi shader/gameplay/UI đã sẵn sàng”.
5. Thêm nút **Retry** cho những lỗi còn có thể lặp lại an toàn, nhất là **tải Addressables dependencies hoặc kiểm tra mạng trước khi gọi LoadSceneAsync**.
6. Giải thích vì sao `AsyncOperation` trả về từ `SceneManager.LoadSceneAsync` **không có API hủy scene load tổng quát**, không có trường `Status/Exception` như `AsyncOperationHandle` của Addressables.
7. Kết hợp UI, input lock, trạng thái game, kiểm thử nhấn hai nút cùng frame, mất kết nối, app pause và việc quay về scene khi lỗi.
8. Thực hành đo tổng thời gian chuyển cảnh và kiểm tính nhất quán trong một game mẫu trên PC/Android.

## 1. Tình huống: hai lần bấm, hai yêu cầu tải

Trong menu, người chơi nhấn **Start Game**. UI hiển thị spinner, code bắt đầu tải scene `Arena`. Khi chưa có phản hồi, người chơi nhấn thêm lần nữa; hoặc hai UI buttons/two input bindings cùng kích hoạt một action trong cùng frame. Nếu mỗi callback đều gọi `SceneManager.LoadSceneAsync("Arena")`, ứng dụng có thể:

- Tạo **hai đường điều phối** và hai listener `completed`, cùng sửa trạng thái UI.
- Tải hai scene khác nhau do người chơi nhấn `Start` rồi `Continue` gần nhau.
- Đưa ra loading screen của scene A nhưng thực tế scene B đã thay thế nó.
- Có một coroutine bị hủy khi scene nguồn unload và không dọn lock/loading UI.
- Bấm `Retry` khi request tải lần đầu vẫn đang chạy, tạo **lần tải chồng lên lần trước**.

**Mấu chốt không phải vô hiệu hóa một button đơn lẻ**, vì yêu cầu có thể đến từ gamepad, keyboard shortcut, network callback, automation hoặc script khác. Cần một **điểm vào duy nhất** có state guard, tự ghi nhận ngay khi nhận request đầu tiên.

### 1.1. Các thành phần tham gia

```text
            Menu Button / Input Action / Game flow
                           |
                    TryOpenScene(path)
                           |
           SceneTransitionCoordinator (single owner)
             |             |             |
        State guard    Loading UI    Input lock event
             |
      Optional prerequisite gate
      (save/validate/remote download)
             |
         SceneManager.LoadSceneAsync
             |
     Single scene activated and ready for local flow
             |
     Unlock input / hide overlay / clear coordinator state
```

Trường hợp tải thất bại **trước khi bắt đầu scene operation**:

```text
  Prepare download
       |
   Download failed
       |
    Failed UI
    /       \
 Retry      Back
    |         |
Preparing    Idle + menu nguồn vẫn còn
```

Khi `SceneManager.LoadSceneAsync` đã bắt đầu và chưa hoàn tất, game **không được tự mở một operation mới** chỉ vì thanh tiến độ đứng một lúc. Lúc này Retry thông thường **phải bị ẩn/khóa**; xem phần 5 và 8 để biết cách xử lý stalled load.

### 1.2. Từ nút bấm tới yêu cầu duy nhất

| Nguồn | Ví dụ | Quy tắc |
| --- | --- | --- |
| UI `Start` | `Button.onClick` gọi TryOpenScene. | Chỉ request đầu tiên được nhận; disabled button để UX rõ nhưng state guard vẫn bắt buộc. |
| Keyboard/gamepad | Input Action `Submit` và nút UI có thể cùng callback. | Tất cả đi qua coordinator, không gọi load trực tiếp. |
| Quest completed | Cutscene kết thúc rồi yêu cầu scene `Results`. | Nếu đang có transition, không tự xếp thêm load khác. |
| Async save callback | Save hoàn tất và gọi scene mới muộn. | Kiểm state và request ID trước khi phát lệnh; bỏ callback cũ nếu owner đã rời flow. |
| Networked game | Host yêu cầu match scene load. | Dùng network scene manager/protocol phù hợp; local coordinator không thay quyền quyết định của server. |

**Yêu cầu trùng** là hành vi có thể đo: khi người chơi gửi 5 lần `Start` trong 100 ms, **một** transition được nhận và tối đa **một** `LoadSceneAsync` được khởi chạy.

## 2. Chọn kiến trúc: một bootstrap, một state owner

### 2.1. Các scene và GameObject

Workshop có:

| Scene | Vai trò | Có trong build? |
| --- | --- | --- |
| `Assets/Scenes/Bootstrap.unity` | Khởi tạo hệ điều phối/loader và UI luôn tồn tại qua scene load. | Có; đứng đầu trong cấu hình player. |
| `Assets/Scenes/MainMenu.unity` | Start/Continue/Settings. | Có. |
| `Assets/Scenes/Arena.unity` | Màn gameplay. | Có. |
| `Assets/Scenes/Results.unity` | Kết quả, có nút trở về MainMenu. | Có. |

Trong `Bootstrap`:

```text
TransitionRoot (GameObject gốc, DontDestroyOnLoad)
├── SceneTransitionCoordinator (MonoBehaviour)
├── Optional: AddressablesLevelPreloader (MonoBehaviour)
└── TransitionCanvas (Screen Space - Overlay)
    └── LoadingPanel (GameObject con; mặc định ẩn)
        ├── FullscreenBackground (UI Image, raycastTarget = true)
        ├── StatusText (TMP_Text)
        ├── ProgressBar (Slider; interactable = false)
        ├── RetryButton (Button)
        └── BackButton (Button)
```

**Rất quan trọng:** script điều phối gắn trên **TransitionRoot luôn active**, không gắn lên `LoadingPanel` mà code sẽ `SetActive(false)`. Nếu bạn đặt coroutine trên panel và tắt chính GameObject chứa MonoBehaviour, coroutine có thể ngừng giữa chừng. `TransitionRoot` nên là **root GameObject**, vì `DontDestroyOnLoad` được thiết kế để giữ root (và children) qua `LoadSceneMode.Single`.

### 2.2. Lựa chọn cách giữ loading UI

| Cách | Ưu điểm | Nhược điểm |
| --- | --- | --- |
| **Persistent bootstrap root** (bài này) | Coroutine và overlay sống qua scene Single; dễ dùng lại cho Menu/Arena/Results. | Cần singleton guard, không để UI của các scene tạo trùng. |
| **Bootstrap scene + additive gameplay scenes** | Hệ thống UI/services có scene độc lập. | Cần quản lý `LoadSceneMode.Additive`, set active scene, unload handles, ánh sáng/audio. |
| **UI nằm ở scene nguồn** | Đơn giản cho một prototype. | Có thể bị destroy trước khi hoàn tất cleanup, không dùng ổn định cho nhiều luồng. |

Trong project lớn, nên có **app flow owner** quản lý scene lifetime, save, services và splash/loading, không mỗi prefab tự tạo một singleton. Bài chọn **persistent root** để minh họa logic rõ, không bắt buộc mọi dự án Unity phải chọn giống vậy.

### 2.3. Chọn scene bằng đường dẫn ổn định

`SceneManager.LoadSceneAsync` chấp nhận tên hoặc đường dẫn scene trong những trường hợp được hỗ trợ. Nếu hai scene khác folder cùng tên `Arena`, dùng tên ngắn dễ chọn nhầm. Workshop dùng **đường dẫn asset scene đầy đủ** như `Assets/Scenes/Arena.unity` và một **allowlist** mà game đặt trong Inspector.

Trước khi load, kiểm `Application.CanStreamedLevelBeLoaded(scenePath)` để loại đường dẫn chưa có trong player build. Tuy nhiên, đây là **kiểm tra cấu hình có thể load**, không chứng minh runtime scene sẽ load thành công trên mọi thiết bị; cần build/device smoke tests.

## 3. Thiết kế state machine chống chuyển cảnh hai lần

| State | Có được nhận `TryOpenScene` mới? | UI | Retry? |
| --- | --- | --- | --- |
| **Idle** | **Có**, nếu path được allowlist. | Overlay ẩn; gameplay/menu bình thường. | Không. |
| **Preparing** | Không. | Overlay và trạng thái “Đang chuẩn bị”. | Không; operation đang chạy. |
| **LoadingScene** | Không. | Loading + progress; chặn gameplay input. | **Không**, vì scene operation đã bắt đầu. |
| **Failed** | Không nhận request khác trực tiếp; chỉ Retry/Back đúng policy. | Báo lỗi và hành động tương ứng. | Có nếu lỗi xảy ra **trước scene load** và có thể thử lại. |

Sau khi scene mới đã activate và hệ thống chuyển thành công, coordinator quay về `Idle`; từ scene đó, người chơi được phép chuyển tiếp một scene khác. Không giữ cờ `loading=true` vĩnh viễn sau khi thành công.

### 3.1. Đặt khóa sớm, không chờ coroutine

Sai:

```csharp
public void StartGame()
{
    StartCoroutine(LoadRoutine());
}

private IEnumerator LoadRoutine()
{
    yield return null;  // UI callback thứ hai vẫn có thể đến
    isLoading = true;
    yield return SceneManager.LoadSceneAsync("Arena");
}
```

Đúng về nguyên tắc:

```csharp
public bool TryOpenScene(string scenePath)
{
    if (state != TransitionState.Idle)
        return false;

    state = TransitionState.Preparing; // khóa đồng bộ ngay
    StartCoroutine(LoadRoutine(scenePath));
    return true;
}
```

**Lưu ý:** đây mới là khung ý tưởng; mã đầy đủ có allowlist, UI, xử lý lỗi, input lock, lifecycle và retry ở phần 4. Khi có nhiều nút/script đồng thời, chỉ coordinator được phép thay đổi `TransitionState`.

### 3.2. Vì sao “disable button” chưa đủ?

Vô hiệu hóa Start button giúp người chơi thấy thao tác đang xử lý. Nhưng một callback khác từ gamepad, một coroutine quest hoặc script chạy `LoadSceneAsync` trực tiếp vẫn vượt qua nút đó. Để chống đúp thật sự:

1. Mọi luồng gọi **cùng `TryOpenScene`**.
2. State được đổi **trước khi yield hoặc chờ**.
3. Không gọi trực tiếp `SceneManager.LoadSceneAsync` từ các nơi khác của luồng ứng dụng này.
4. Khi lỗi, Retry **chỉ** khởi động lại bước chuẩn bị đã kết thúc; không chồng hai `AsyncOperation`.
5. Mỗi scene UI đăng ký/unsubscribe callbacks đúng lifecycle để không nhân đôi listener khi quay lại menu.

### 3.3. Bảng chuyển trạng thái hợp lệ

```text
Idle -- request hợp lệ --> Preparing
Idle -- path cấu hình sai --> Failed (không retry)
Preparing -- preflight thành công --> LoadingScene
Preparing -- gate tải thất bại --> Failed (retryable)
Failed -- Retry được phép --> Preparing
Failed -- Back --> Idle
LoadingScene -- op hoàn tất/scene active --> Idle
LoadingScene -- lỗi không thể phục hồi tự động -->
    Fatal/manual recovery policy, KHÔNG start operation mới
```

Không có mũi tên `LoadingScene → Failed → Retry LoadSceneAsync lần nữa` trong ví dụ: Unity `AsyncOperation` không cung cấp `Cancel()` tổng quát để bạn đảm bảo operation đầu tiên đã được hủy. Việc “retry” vào lúc đó có thể tạo **hai scene activations tranh nhau**.

## 4. Mã C# hoàn chỉnh: coordinator và màn loading

Mã minh họa dùng **UnityEngine.SceneManagement**, **uGUI** (`Button`, `Slider`) và **TextMeshPro** (`TMP_Text`). Nó không yêu cầu Addressables nếu game chỉ dùng built-in scenes. Có thể thêm một **preparation gate tùy chọn** cho remote dependencies; code gate được viết riêng ở phần 6.

### 4.1. Interface chuẩn bị trước khi tải scene

Tạo file `IScenePreparationGate.cs` trong runtime assembly:

```csharp
using System;
using System.Collections;

public interface IScenePreparationGate
{
    // Callback phải được gọi đúng 1 lần khi coroutine
    // kết thúc: success hoặc failure + message.
    IEnumerator Prepare(
        string scenePath,
        Action<bool, string> finished);
}
```

Với built-in scene không có remote dependency, không cần gán gate. Khi có gate, nó có thể kiểm tài nguyên, pre-download một pack, hoặc validate điều kiện vào màn; **không tự làm thay vai trò Save Game owner hay multiplayer host**.

### 4.2. `SceneTransitionCoordinator.cs`

Tạo file này trên `TransitionRoot` có `DontDestroyOnLoad`. Gán `overlayPanel` là **child**, và danh sách `allowedScenePaths` chỉ gồm scene có trong build. Không gán hai instances vào các scene khác nhau.

```csharp
using System;
using System.Collections;
using TMPro;
using UnityEngine;
using UnityEngine.SceneManagement;
using UnityEngine.UI;

public enum TransitionState
{
    Idle,
    Preparing,
    LoadingScene,
    Failed
}

public sealed class SceneTransitionCoordinator : MonoBehaviour
{
    public static SceneTransitionCoordinator Instance
        { get; private set; }

    [Header("Built-in scene paths in Build Settings")]
    [SerializeField]
    private string[] allowedScenePaths =
    {
        "Assets/Scenes/MainMenu.unity",
        "Assets/Scenes/Arena.unity",
        "Assets/Scenes/Results.unity"
    };

    [Header("Persistent UI: panel must be a child")]
    [SerializeField] private GameObject overlayPanel;
    [SerializeField] private Slider progressBar;
    [SerializeField] private TMP_Text statusLabel;
    [SerializeField] private Button retryButton;
    [SerializeField] private Button backButton;

    [Header("Optional MonoBehaviour that implements gate")]
    [SerializeField] private MonoBehaviour preparationGate;

    public TransitionState State { get; private set; }
        = TransitionState.Idle;
    public bool BlocksGameplayInput { get; private set; }

    public event Action<bool> InputLockChanged;

    private string targetScenePath;
    private bool retryAllowed;
    private bool sceneLoadStarted;

    private void Awake()
    {
        // Một coordinator duy nhất. Instance trùng
        // bị hủy trước khi đăng ký UI callbacks.
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        DontDestroyOnLoad(gameObject);

        if (retryButton != null)
            retryButton.onClick.AddListener(OnRetryClicked);
        if (backButton != null)
            backButton.onClick.AddListener(OnBackClicked);

        ShowOverlay(false);
    }

    private void OnDestroy()
    {
        if (Instance != this)
            return;

        if (retryButton != null)
            retryButton.onClick.RemoveListener(OnRetryClicked);
        if (backButton != null)
            backButton.onClick.RemoveListener(OnBackClicked);

        Instance = null;
    }

    // Entry point duy nhất cho các nút/menu/flow.
    public bool TryOpenScene(string scenePath)
    {
        if (State != TransitionState.Idle)
            return false; // double-click hoặc second route

        targetScenePath = scenePath;
        sceneLoadStarted = false;
        retryAllowed = false;

        // Đặt khóa NGAY trước khi yield/coroutine.
        State = TransitionState.Preparing;
        SetInputLocked(true);
        ShowOverlay(true);
        SetMessage("Đang chuẩn bị nội dung...");
        SetProgress(0f);
        SetActionButtons(false, false);

        // Kiểm trước khi bắt đầu operation.
        if (!IsAllowedScene(scenePath)
            || !Application.CanStreamedLevelBeLoaded(scenePath))
        {
            Fail(
                "Scene chưa có trong bản build hoặc " +
                "không thuộc danh sách được phép.",
                false);
            return false;
        }

        if (preparationGate != null
            && !(preparationGate is IScenePreparationGate))
        {
            Fail(
                "Preparation gate không triển khai " +
                "IScenePreparationGate.", false);
            return false;
        }

        StartCoroutine(TransitionRoutine());
        return true;
    }

    private bool IsAllowedScene(string path)
    {
        if (string.IsNullOrWhiteSpace(path))
            return false;

        foreach (string allowed in allowedScenePaths)
        {
            if (string.Equals(
                path, allowed, StringComparison.Ordinal))
                return true;
        }

        return false;
    }

    private IEnumerator TransitionRoutine()
    {
        // Cho overlay ít nhất một frame để render
        // trước khi chạy những operations tiếp theo.
        yield return null;

        var gate = preparationGate as IScenePreparationGate;
        if (gate != null)
        {
            bool didReply = false;
            bool gateSucceeded = false;
            string gateError = null;

            yield return gate.Prepare(
                targetScenePath,
                (success, error) =>
                {
                    didReply = true;
                    gateSucceeded = success;
                    gateError = error;
                });

            if (!didReply || !gateSucceeded)
            {
                Fail(
                    string.IsNullOrEmpty(gateError)
                        ? "Chuẩn bị dữ liệu không thành công."
                        : gateError,
                    true); // retry khi CHƯA load scene
                yield break;
            }
        }

        // Nếu có bước chuẩn bị khác, state vẫn phải
        // giữ Preparing cho tới tận dòng này.
        State = TransitionState.LoadingScene;
        sceneLoadStarted = false;
        retryAllowed = false;
        SetMessage("Đang tải scene...");
        SetProgress(0f);

        AsyncOperation operation;
        try
        {
            operation = SceneManager.LoadSceneAsync(
                targetScenePath, LoadSceneMode.Single);
        }
        catch (Exception exception)
        {
            // Chưa có handle hợp lệ để đợi;
            // không giả định retry luôn an toàn.
            Fail("Không bắt đầu được tải scene: "
                 + exception.Message, false);
            yield break;
        }

        if (operation == null)
        {
            Fail("Unity không trả về scene load operation.",
                 false);
            yield break;
        }

        // Từ đây mới thật sự có operation đang bay.
        // Không được tạo thêm một scene load khi chưa done.
        sceneLoadStarted = true;

        // Giữ allowSceneActivation ở mặc định true.
        // KHÔNG cố dùng false làm Cancel.
        while (!operation.isDone)
        {
            // progress thường tới 0.9 trước activation.
            // Giới hạn UI < 100% khi chưa isDone.
            float normalized = Mathf.Clamp01(
                operation.progress / 0.9f);
            SetProgress(Mathf.Min(0.95f, normalized));
            yield return null;
        }

        SetProgress(1f);

        // Với LoadSceneMode.Single, scene mới đã được
        // activate. Có thể kiểm đường dẫn nếu cần.
        Scene current = SceneManager.GetActiveScene();
        if (current.path != targetScenePath)
        {
            Fail(
                "Scene đã tải nhưng scene active " +
                "không khớp mục tiêu; cần khôi phục.",
                false);
            yield break;
        }

        SetInputLocked(false);
        ShowOverlay(false);
        targetScenePath = null;
        sceneLoadStarted = false;
        State = TransitionState.Idle;
    }

    private void Fail(string message, bool canRetry)
    {
        State = TransitionState.Failed;
        retryAllowed = canRetry && !sceneLoadStarted;
        SetMessage(message);
        SetActionButtons(
            retryAllowed,
            !sceneLoadStarted);
        ShowOverlay(true);

        Debug.LogWarning(
            "Scene transition failed: " + message, this);
    }

    private void OnRetryClicked()
    {
        if (State != TransitionState.Failed
            || !retryAllowed
            || sceneLoadStarted)
            return;

        string retryPath = targetScenePath;
        ResetForBackOrRetry();
        TryOpenScene(retryPath);
    }

    private void OnBackClicked()
    {
        if (State != TransitionState.Failed
            || sceneLoadStarted)
            return;

        ResetForBackOrRetry();
        SetInputLocked(false);
        ShowOverlay(false);
        targetScenePath = null;
    }

    private void ResetForBackOrRetry()
    {
        retryAllowed = false;
        State = TransitionState.Idle;
        SetActionButtons(false, false);
        SetProgress(0f);
    }

    private void SetInputLocked(bool locked)
    {
        if (BlocksGameplayInput == locked)
            return;

        BlocksGameplayInput = locked;
        InputLockChanged?.Invoke(locked);
    }

    private void ShowOverlay(bool visible)
    {
        if (overlayPanel != null)
            overlayPanel.SetActive(visible);
    }

    private void SetProgress(float value)
    {
        if (progressBar != null)
            progressBar.value = Mathf.Clamp01(value);
    }

    private void SetMessage(string message)
    {
        if (statusLabel != null)
            statusLabel.text = message;
    }

    private void SetActionButtons(bool retry, bool back)
    {
        if (retryButton != null)
            retryButton.gameObject.SetActive(retry);
        if (backButton != null)
            backButton.gameObject.SetActive(back);
    }
}
```

### 4.3. Đọc code theo từng pha

| Pha | Dòng logic đáng chú ý | Kết quả |
| --- | --- | --- |
| Nhận request | `State != Idle` thì return; ngược lại `State=Preparing` **trước** coroutine. | Double-click trong cùng frame không tạo thêm loader. |
| Preflight | `allowedScenePaths` và `CanStreamedLevelBeLoaded`. | Chặn path không tồn tại và hiển thị lỗi cấu hình. |
| Gate | `yield return gate.Prepare(...)`, kiểm callback. | Chỉ load scene khi prerequisites đã thành công. |
| Load | `LoadSceneAsync(path, Single)`. | Engine bắt đầu operation **một lần**. |
| Progress | `operation.progress/0.9f` giới hạn dưới 100% khi chưa `isDone`. | Không hiển thị “100%” trước activation. |
| Thành công | Kiểm `GetActiveScene().path`, khóa input được gỡ. | Scene mới nhận quyền điều khiển; overlay ẩn. |
| Lỗi gate | `Failed` với Retry/Back. | Người chơi thử lại tải dependencies mà không chồng scene operation. |
| Lỗi scene | `Failed` không Retry/Back tự động nếu đã gọi scene operation. | Không tạo thứ tự scene activation bất định. |

**Hợp đồng UI:** `TransitionRoot` phải luôn active; `LoadingPanel` là con được bật/tắt. Fullscreen Image cần `raycastTarget` và Canvas/GraphicRaycaster phù hợp để chặn click-through trong khi overlay đang mở. Riêng gamepad/keyboard action của gameplay phải được khóa ở service input, **overlay raycast không khóa mọi input action**.

### 4.4. Giới hạn quan trọng của mã mẫu

- `SceneManager.LoadSceneAsync` là operation của **built-in scene**. Scene chỉ tồn tại dưới Addressables remote catalog phải dùng `Addressables.LoadSceneAsync` với `AsyncOperationHandle<SceneInstance>` và scene handle lifecycle, không đơn giản truyền address vào `LoadSceneAsync`.
- Mã dùng `LoadSceneMode.Single`. Muốn giữ nhiều scene `Additive` phải quản lý loading/unloading/`SceneManager.SetActiveScene`, scene light/audio và handles riêng.
- Sau khi scene load bắt đầu, callback **không có kết quả Success/Failure chi tiết** như Addressables; với lỗi runtime không thể khôi phục, cần **fatal/error recovery policy** và kiểm log/device. Nút Retry của ví dụ chỉ dành cho lỗi preparation gate.
- Nếu chưa cấu hình overlay/progress/text/buttons hoặc không có EventSystem cho menu khi lỗi, phải sửa prefab/scene wiring và test. Đây không phải tác dụng tự động của script.
- `try/catch` chỉ bắt được lỗi **ngay lúc gọi** LoadSceneAsync. Không dùng nó để hứa bắt được mọi crash, OOM, Missing Script hoặc lỗi asset phát sinh sau nhiều frame.
- Gate phải gọi callback một lần khi hoàn thành. Production nên có **watchdog/timeout cho gate** nếu nó phụ thuộc dịch vụ ngoài, bảo đảm có state kết thúc khi network request treo hoặc provider lỗi.
- Khi dùng `LoadSceneMode.Single`, scene nguồn bị unload. Vì vậy UI/worker nằm trong scene đó **không** được là chủ sở hữu duy nhất của operation; nó phải nằm ở persistent root.

## 5. Hiểu progress và giới hạn của scene loading

### 5.1. `AsyncOperation.progress` không phải phần trăm toàn bộ gameplay ready

Với `SceneManager.LoadSceneAsync`, Unity thường báo tiến độ trong khoảng **0 → 0,9** khi tải dữ liệu scene trước activation. Khi `allowSceneActivation=false`, progress có thể đứng ở **0,9**, `isDone=false` cho tới khi cho phép activate. Khi dùng mặc định `allowSceneActivation=true`, operation sẽ activate rồi hoàn tất.

Hệ quả:

| Giá trị | Cách hiểu hợp lý | Điều không được hứa |
| --- | --- | --- |
| `progress = 0,2` | Scene đang qua một phần công việc do engine báo. | Chính xác 20% toàn bộ bytes download. |
| `progress = 0,9`, `isDone=false` | Có thể đang gần activation hoặc bị giữ bởi activation gate. | Player đã sẵn sàng nhận input. |
| `isDone=true` | Scene async operation đã hoàn tất theo engine. | Server session, shader prewarm, online handshake và mọi runtime services đã sẵn. |
| `Slider.value=1` | UI báo phần việc **đã được định nghĩa** xong. | Mọi thời gian chờ ngoài scene đều được tính đầy đủ. |

**Không cộng bừa phần trăm scene và network download** nếu chưa định nghĩa trọng số. Ví dụ tải Addressables dependencies 60 MB qua mạng mất 15 giây, còn load scene 3 giây: một thanh “70%” dựa vào `SceneManager.progress` mà không tính mạng không phản ánh thời gian thực. Có thể dùng **hai giai đoạn độc lập** (“Đang tải nội dung” và “Đang mở màn chơi”) hoặc progress tổng theo số liệu đã đo.

### 5.2. Có nên dùng `allowSceneActivation=false` để đợi animation?

Có trường hợp muốn chờ fade-out hoặc nút “Nhấn để tiếp tục”. Tuy nhiên:

```csharp
AsyncOperation op =
    SceneManager.LoadSceneAsync(
        "Assets/Scenes/Arena.unity");
op.allowSceneActivation = false;

// Đang đợi op đạt gần 0.9 rồi mới cho activate.
// KHÔNG dùng allowSceneActivation=false làm Cancel.
```

Nếu đang giữ `allowSceneActivation=false`, `AsyncOperation` có thể **chưa hoàn tất và các AsyncOperation khác trong hàng đợi bị ảnh hưởng/chặn** (theo mô tả Unity về scene activation). Việc đợi một thao tác async khác hoàn thành trước khi bật lại activation có thể gây **deadlock logic**.

Mẫu chính của bài **không cần giữ activation**. Nó hiển thị overlay một frame trước khi load, để engine tự activate, rồi gỡ input lock khi hoàn tất. Nếu game bắt buộc phải gate activation:

1. Chỉ gate sau khi đã chuẩn bị xong các dependency async cần thiết.
2. Giữ một owner duy nhất của `allowSceneActivation` và có thời hạn UX hợp lý.
3. Luôn có đường **bật lại activation**; không coi `allowSceneActivation=false` là hủy tải.
4. Kiểm việc chờ fade, unscaled time, app pause và những scene load/unload khác có cạnh tranh.

### 5.3. Vì sao không hiển thị Retry khi Unity scene đang tải?

`SceneManager.LoadSceneAsync` trả `AsyncOperation`, **không phải** `UnityWebRequest` hoặc `AsyncOperationHandle<T>`. Nó không cung cấp `Cancel()` tổng quát và không có một `Status=Failed` phổ quát để ứng dụng kết luận operation đã thất bại hoàn toàn.

Ví dụ lỗi:

```csharp
// Phản mẫu: KHÔNG làm như sau.
AsyncOperation first = SceneManager.LoadSceneAsync("Arena");
// ... progress đứng ở 0.7 sau vài giây ...
AsyncOperation second = SceneManager.LoadSceneAsync("Arena");
// first chưa bị hủy, hai transition có thể cạnh tranh.
```

Vì vậy:

- **Retry** chỉ bật khi bước prepare/download đã **kết thúc với lỗi** và `sceneLoadStarted=false`.
- Với lỗi preflight cố định như **scene không nằm trong build**, chỉ hiện thông báo và Back; không bảo người chơi “thử lại Internet” vô nghĩa.
- Khi scene operation đã bắt đầu mà có dấu hiệu kẹt lâu, UI nên chuyển từ progress sang **“Đang mở màn, có thể cần thêm thời gian”**, ghi telemetry, dùng **watchdog để báo tình trạng**, chứ không tạo operation mới.
- Nếu engine không thể hoàn tất scene load, production cần **quy trình phục hồi mức ứng dụng** (ví dụ thông báo khởi động lại, đưa lỗi đến support hoặc OS lifecycle), không khẳng định nút Reload/Retry luôn sửa được một operation chưa dừng.
- Đừng gọi `StopCoroutine` rồi kết luận `SceneManager` đã hủy công việc engine đang làm; coroutine là **cách code chờ operation**, không phải bản thân scene operation.

## 6. Retry có ý nghĩa: tải dependency trước khi mở built-in scene

Một màn `Arena` có thể là **built-in scene** nhưng sử dụng **prefab/VFX/AudioClip Addressables** đã được nhóm vào label `arena-content`. Người chơi cần tải pack trước khi vào màn để tránh mất asset giữa gameplay. Đây là ví dụ cụ thể cho Retry sau lỗi **mạng/CDN/cache** mà không động tới một scene `AsyncOperation` đang chạy.

### 6.1. `AddressablesLevelPreloader.cs`

Tạo component này **trên cùng TransitionRoot** hoặc object khác cũng sống qua scene, gán vào `preparationGate` của coordinator. Nó chỉ tải dependencies cho **Arena**, còn MainMenu/Results đi qua ngay. Cần cài và cấu hình Addressables package trước khi sử dụng.

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;

public sealed class AddressablesLevelPreloader :
    MonoBehaviour, IScenePreparationGate
{
    [SerializeField]
    private string arenaScenePath =
        "Assets/Scenes/Arena.unity";
    [SerializeField]
    private string dependencyLabel = "arena-content";

    private AsyncOperationHandle downloadHandle;
    private bool ownsDownloadHandle;

    public IEnumerator Prepare(
        string scenePath,
        Action<bool, string> finished)
    {
        // Các scene khác không cần pre-download này.
        if (scenePath != arenaScenePath)
        {
            finished(true, null);
            yield break;
        }

        if (string.IsNullOrWhiteSpace(dependencyLabel))
        {
            finished(false, "Chưa cấu hình Addressables label.");
            yield break;
        }

        AsyncOperationHandle operation;
        try
        {
            // autoReleaseHandle=false: script tự
            // giữ và nhả handle sau khi đọc status.
            operation = Addressables.DownloadDependenciesAsync(
                dependencyLabel, false);
        }
        catch (Exception exception)
        {
            finished(false, "Không bắt đầu được tải pack: "
                + exception.Message);
            yield break;
        }

        downloadHandle = operation;
        ownsDownloadHandle = true;

        yield return operation;

        bool success =
            operation.Status == AsyncOperationStatus.Succeeded;

        string error = success
            ? null
            : operation.OperationException?.Message
                ?? "Tải Addressables dependencies thất bại.";

        Addressables.Release(operation);
        ownsDownloadHandle = false;

        finished(success, error);
    }

    private void OnDestroy()
    {
        if (!ownsDownloadHandle)
            return;

        // Release reference không đồng nghĩa
        // hủy HTTP request ngay lập tức.
        Addressables.Release(downloadHandle);
        ownsDownloadHandle = false;
    }
}
```

### 6.2. Luồng thử lại trong ví dụ

```text
MainMenu --> TryOpenScene(Arena)
                  |
          State=Preparing; input locked
                  |
      DownloadDependenciesAsync("arena-content")
         /                             \
       OK                              Failed (404/timeout)
       |                                      |
  State=LoadingScene                       State=Failed
       |                                  /         \
 LoadSceneAsync(Arena)                  Retry         Back
       |                                |             |
 Load succeeded                   New Prepare       Idle
       |                          (không có scene     |
    State=Idle                    op đang chạy)    MainMenu
```

**Điều kiện bắt buộc:** trước khi bật Retry, operation `DownloadDependenciesAsync` ở lần trước **đã hoàn tất và handle đã được release**. Nếu request ở lần trước còn đang chạy, một callback “timeout” thủ công không đủ để cho phép tạo operation thứ hai như thể cái trước đã được hủy.

### 6.3. Cần chuẩn bị catalog và consent ở đâu?

Trong production, nếu có **remote catalog**, bước chuẩn bị có thể bao gồm:

1. Ở menu, **khi không giữ remote gameplay handles cũ**, kiểm/áp catalog update theo workflow/version tương thích.
2. Gọi `Addressables.GetDownloadSizeAsync(label)` để biết **ước lượng bytes còn thiếu theo cache**; kiểm `Status`, không xem lỗi là 0 byte.
3. Nếu cần tải nhiều, hỏi xác nhận, đặc biệt trên mạng di động, và kiểm lưu trữ còn đủ headroom.
4. Tải dependencies, theo dõi progress qua `GetDownloadStatus()` và handle errors/retry/back.
5. Chỉ khi đủ dependencies mới bắt đầu `SceneManager.LoadSceneAsync` cho **scene được đóng kèm player**.

Code `AddressablesLevelPreloader` cố ý chỉ minh họa phần **tải dependencies và Retry**; không tự xin consent hay update catalog, nên **không gọi nó là trình tải nội dung production hoàn chỉnh**. Để triển khai đầy đủ, đưa các bước còn lại vào content manager sở hữu operations, rồi thông báo kết quả cho transition coordinator.

### 6.4. Built-in scene khác remote Addressables scene

| Scene loại nào? | API tải | Quản lý tài nguyên |
| --- | --- | --- |
| **Trong build** | `SceneManager.LoadSceneAsync`. | Unity scene lifecycle, data có thể là local hoặc asset dependencies riêng đã chuẩn bị. |
| **Addressables scene** | `Addressables.LoadSceneAsync` theo address/key và package version. | `AsyncOperationHandle<SceneInstance>`, `UnloadSceneAsync` và release theo hợp đồng. |
| **Netcode multiplayer scene** | Scene management của NGO/network framework phù hợp. | Server/host quyết định, đồng bộ clients và trạng thái mạng. |

Không dùng `SceneManager.LoadSceneAsync("remote-scene-address")` rồi hy vọng Unity tự tải từ CDN. Khi remote scene chưa có trong build, `CanStreamedLevelBeLoaded` sẽ không đáp ứng đường đó theo kiểu built-in. Muốn áp pattern với Addressables scene, thay **chính operation layer** và error/cleanup semantics, giữ state guard và overlay ở mức app flow.

## 7. Khóa input và duy trì UX khi đổi scene

### 7.1. UI raycast không đủ để khóa điều khiển game

Fullscreen overlay có thể chặn chuột/touch trên UI bằng `GraphicRaycaster`, nhưng một `PlayerInput` đang enabled vẫn có thể nhận `Move`, `Attack` hoặc `Interact`. Nếu thao tác bắt đầu scene load khi nhân vật vẫn chạy, kết quả có thể là damage xảy ra trong frame chuyển màn hoặc hai lệnh tương tác phát ra.

**Hợp đồng:** `SceneTransitionCoordinator.InputLockChanged` là tín hiệu, còn **input owner** mới thực sự khóa/hủy action map gameplay.

Ví dụ nếu game dùng **Unity Input System PlayerInput**, tạo `GameplayInputTransitionGate.cs` trên đối tượng player local:

```csharp
using UnityEngine;
using UnityEngine.InputSystem;

[RequireComponent(typeof(PlayerInput))]
public sealed class GameplayInputTransitionGate : MonoBehaviour
{
    private PlayerInput playerInput;
    private SceneTransitionCoordinator transitions;

    private void Awake()
    {
        playerInput = GetComponent<PlayerInput>();
    }

    private void OnEnable()
    {
        transitions = SceneTransitionCoordinator.Instance;
        if (transitions == null)
            return;

        transitions.InputLockChanged += ApplyLock;

        // Prefab player xuất hiện SAU scene load
        // cũng phải đọc state đang có ngay.
        ApplyLock(transitions.BlocksGameplayInput);
    }

    private void OnDisable()
    {
        if (transitions != null)
            transitions.InputLockChanged -= ApplyLock;
    }

    private void ApplyLock(bool locked)
    {
        if (locked)
            playerInput.DeactivateInput();
        else
            playerInput.ActivateInput();
    }
}
```

**Giới hạn:** `DeactivateInput`/`ActivateInput` ảnh hưởng tới `PlayerInput` trên object này, có thể quay về default action map khi activate theo cấu hình. Nếu project có nhiều action maps, multiplayer local players hoặc UI input riêng, input service phải khôi phục **đúng gameplay map và bindings**. Không deactivate chính `UI Input Module` điều khiển nút Retry/Back, nếu không người chơi sẽ không nhấn được nút.

### 7.2. Giữ loading UI dễ tiếp cận

- **Text status + progress bar + spinner**: không chỉ dựa vào màu để báo đang tải hoặc lỗi.
- **Retry/Back nhận focus** khi gặp lỗi; hoạt động qua keyboard, gamepad và touch theo input system của ứng dụng.
- Không bắt user bấm Retry khi lỗi cấu hình không thể sửa tại client như scene chưa được đưa vào build.
- Hiển thị lỗi ngắn gọn cho người chơi; ghi log kỹ thuật có đủ build ID/scene/path/operation/stage, tránh lộ token và endpoint bí mật.
- Trong khi loading, chặn **gameplay input** nhưng menu xử lý Retry/Back vẫn phải thao tác được.
- **Time.timeScale=0** trong Pause menu không được làm spinner, UI fade hoặc watchdog đứng yên: dùng `Time.unscaledDeltaTime`/`WaitForSecondsRealtime` khi cần.
- Với Android, test khi app vào background; callback và network availability có thể thay đổi. Không tự khởi động transition thứ hai khi app resume.

### 7.3. Khi callback bị nhân đôi do listener

Trong Unity, lỗi phổ biến:

```csharp
// Phản mẫu trong OnEnable:
startButton.onClick.AddListener(() =>
    SceneTransitionCoordinator.Instance.TryOpenScene(
        "Assets/Scenes/Arena.unity"));
// OnDisable không có cùng delegate instance để RemoveListener.
```

Viết một method có tên và gỡ cùng listener trong `OnDisable`:

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class StartGameButton : MonoBehaviour
{
    [SerializeField] private Button startButton;
    private const string Arena =
        "Assets/Scenes/Arena.unity";

    private void OnEnable()
    {
        if (startButton != null)
            startButton.onClick.AddListener(OnStartClicked);
    }

    private void OnDisable()
    {
        if (startButton != null)
            startButton.onClick.RemoveListener(OnStartClicked);
    }

    private void OnStartClicked()
    {
        SceneTransitionCoordinator.Instance
            ?.TryOpenScene(Arena);
    }
}
```

Tuy listener sạch là quan trọng, **coordinator state guard vẫn phải tồn tại** để xử lý hai nguồn sự kiện khác nhau gọi trong cùng frame.

## 8. Các tình huống lỗi và cách khôi phục đúng chỗ

### 8.1. Lỗi có thể thử lại và lỗi không nên thử lại

| Tình huống | Đã bắt đầu SceneManager operation? | Có Retry tự động từ UI? | Xử lý |
| --- | --- | --- | --- |
| Download Addressables pack bị 503/network timeout **sau khi operation kết thúc lỗi**. | **Chưa**. | **Có**. | Giữ menu nguồn, Retry preloader sau khi kiểm mạng/backoff. |
| User chưa đồng ý tải 300 MB qua dữ liệu di động. | Chưa. | Không nên gọi là lỗi; dùng **Download/Back**. | Hỏi consent, cho chọn Wi-Fi/Back. |
| Label Addressables cấu hình sai ở build hiện tại. | Chưa. | Không hữu ích nếu retry y nguyên. | Báo lỗi cấu hình, sửa build/catalog. |
| Scene không nằm trong build/allowlist. | Chưa. | **Không**. | Back, ghi build ID và path; cần bản player đúng. |
| `LoadSceneAsync` ném exception ngay khi gọi. | Chưa có operation hợp lệ. | Không mặc định. | Log exception, Back nếu scene nguồn còn an toàn. |
| `LoadSceneAsync` đang chạy và progress đứng lâu. | **Rồi**. | **Không**. | Watchdog trạng thái, chẩn đoán engine/asset/IO, không gọi operation thứ hai. |
| Scene đã activate nhưng bootstrap/gameplay initialization fail. | Đã hoàn tất. | **Không dùng lại retry cũ**. | Error scene/local recovery theo app flow, điều tra component/init. |
| Client Netcode chờ server sync. | Tùy scene provider. | Theo server flow, **không tự reload scene**. | Giao thức network scene coordinator, reconnect/timeout riêng. |

Trong production, **lỗi network tạm thời** có thể được retry có giới hạn với backoff và số lần tối đa, đặc biệt nếu nhiều clients cùng retry về CDN. Một HTTP 404 do asset không tồn tại hoặc một class C# thiếu trong player thường **không tự biến mất sau năm lần bấm Retry**.

### 8.2. Tránh đua giữa Save, Download và Scene Load

Chuyển scene có thể phụ thuộc nhiều bước:

```text
Button "Next Level"
       |
    Lock input
       |
    Commit save/checkpoint
       |
    Ensure content dependencies
       |
    Begin SceneManager.LoadSceneAsync
       |
    Activate scene
       |
    Bind player/HUD + unlock input
```

Nếu **save checkpoint** là điều kiện bắt buộc, không được bắt đầu load scene trước khi `save owner` báo commit thành công. Nếu save lỗi, hiển thị **Retry Save/Back** nhưng không tạo scene operation. Với transaction thưởng online, policy có thể yêu cầu server xác nhận thay vì local save; scene coordinator chỉ **đợi kết quả**, không tự quyết định ghi dữ liệu gameplay.

Một chuẩn thiết kế tốt là giữ **prepare stage có kết quả rõ** (success/failure, error class, context) trước scene operation. Gate có thể được mở rộng thành danh sách steps có thứ tự, nhưng phải tránh thêm coroutine không có owner hoặc một bước chờ operation khác bị chặn bởi `allowSceneActivation=false`.

### 8.3. Nếu game cần nút Cancel?

- **Cancel trước scene operation:** có thể cho Back nếu những prerequisites hiện tại **không còn operation chạy** hoặc provider có hợp đồng cancel/settle an toàn.
- **Cancel download giữa chừng:** nút Cancel UI có thể ngừng ý định **sử dụng nội dung sau khi download xong**, nhưng `Addressables.Release(handle)` hoặc `StopCoroutine` không bảo đảm hủy ngay HTTP request ở cấp byte. Cần đợi operation settle hoặc dùng download subsystem hỗ trợ hủy thật.
- **Cancel sau khi `SceneManager.LoadSceneAsync` đã bắt đầu:** mẫu này không cung cấp Cancel vì Unity scene operation không có cơ chế hủy tổng quát được bảo đảm. Đổi chữ nút thành “Đang mở màn” hoặc đưa hướng dẫn khôi phục khi thực sự kẹt.

**Không ghép một nút Retry vào overlay chỉ để người dùng thấy có hành động.** Nếu code không thể an toàn retry ở pha đó, cần thể hiện đúng chính sách thay vì gây double scene load.

## 9. Kiểm thử mẫu trên Editor và player build

### 9.1. Lắp đặt trong Unity

1. Thêm `Bootstrap`, `MainMenu`, `Arena`, `Results` vào danh sách scene của player. Kiểm đường dẫn trong `allowedScenePaths` trùng tuyệt đối.
2. Trong `Bootstrap`, tạo `TransitionRoot` **root-level** và các scripts `SceneTransitionCoordinator`; nếu có remote dependencies thì thêm `AddressablesLevelPreloader`.
3. Tạo `TransitionCanvas` và `LoadingPanel` là con của root. Gán overlay, progress bar, status text, Retry, Back trong Inspector. Slider dùng **min=0, max=1, wholeNumbers=false, interactable=false**.
4. Tạo Image phủ toàn màn, bật raycast target và xác nhận `Canvas` có GraphicRaycaster. `EventSystem` trong scene nguồn phải hoạt động khi Failed UI cần nhận Retry/Back.
5. Đặt `LoadingPanel` là child được ẩn trong runtime; không tắt `TransitionRoot`.
6. UI Start/Continue/Return buttons gọi duy nhất `TryOpenScene(fullScenePath)` qua method như `StartGameButton.OnStartClicked()`; không đặt `SceneManager.LoadSceneAsync` ở nhiều listeners.
7. Nếu dùng PlayerInput, gắn `GameplayInputTransitionGate` cho player local, bảo đảm Input System UI dùng action map riêng và Retry/Back vẫn bấm được.
8. Nếu có Addressables gate, gán label `arena-content` trong catalog được build cho target; tải dependencies chỉ khi chuẩn bị vào Arena.
9. Chạy trong Editor để xem hierarchy/state; sau đó kiểm **player build** trên PC/Android vì asset import, IO, memory, screen sizes và app pause có thể khác.

**Lưu ý bootstrap:** vào play bằng scene `Arena` trực tiếp trong Editor mà không khởi tạo `TransitionRoot` sẽ thiếu coordinator. Test fixture cần load bootstrap hoặc có test installer; không tự tạo một coordinator mới cho mỗi scene để chữa thiếu dependency.

### 9.2. Ma trận kiểm thử chức năng

| Mã | Tình huống | Tiêu chí đạt |
| --- | --- | --- |
| **T01** | Nhấn Start một lần từ MainMenu. | Một request, một scene load, overlay hiện; Arena active; UI/lock được dọn. |
| **T02** | Nhấn Start 5 lần trong cùng frame bằng test harness. | Chỉ **1** `TryOpenScene` nhận, 4 request bị từ chối. |
| **T03** | Start button và gamepad Submit cùng kích hoạt. | Không có 2 scene load; không duplicate UI callbacks. |
| **T04** | Nhấn Start rồi Continue trỏ scene khác trước khi load xong. | Scene đầu đã được nhận thắng; request thứ hai không đổi target. |
| **T05** | Gate Addressables thành công. | `Preparing → LoadingScene → Idle`, không cần Retry. |
| **T06** | Gate lỗi HTTP/transport có kết quả fail. | `Failed`, Retry/Back hiện; **0** lệnh LoadSceneAsync đã chạy. |
| **T07** | Sau T06, mạng hồi phục và bấm Retry hai lần. | Một gate operation mới; nếu thành công chỉ một scene load. |
| **T08** | Scene không nằm trong build/allowlist. | Lỗi cấu hình, Retry ẩn, Back trả menu; không load bất kỳ scene nào. |
| **T09** | LoadingPanel bị ẩn sau khi load Single scene. | Persistent root vẫn còn đúng một instance, không coroutine/hook bị hủy sớm. |
| **T10** | Quay Arena → Results → MainMenu → Arena nhiều lượt. | Không có UI/root duplicate, request count đúng, không listener leak. |
| **T11** | Scene progress đạt 0,9 nhưng chưa isDone. | UI chưa hiển thị 100%; Retry không xuất hiện. |
| **T12** | Pause menu đặt `Time.timeScale=0` rồi chuyển scene. | Loading UI/game flow không phụ thuộc scaled time; unlock sau load. |
| **T13** | Android nhấn Home trong lúc đang download. | App resume phản ánh trạng thái thật; không khởi động gate/scene lần hai. |
| **T14** | Thiết bị mất mạng giữa tải dependencies. | Gate fail và Retry theo lỗi, không vào Arena thiếu data. |
| **T15** | Prefab player mới được tạo khi loading vẫn active. | Input gate đọc `BlocksGameplayInput` ngay khi enable và được unlock sau load. |
| **T16** | Remote scene chỉ có address, không nằm trong build. | Được chặn ở built-in loader; nếu cần remote scene phải dùng provider riêng. |
| **T17** | UI Retry/Back bằng keyboard/gamepad/touch. | Focus và action maps đúng, không bị overlay/input lock vô hiệu hóa. |
| **T18** | Scene load lâu do assets lớn hoặc thiết bị yếu. | Không tạo request thứ hai chỉ vì progress chậm; có telemetry và recovery policy. |
| **T19** | Multi-client Netcode dùng scene sync. | Không gọi local load bừa ngoài network owner; clients được đồng bộ. |
| **T20** | Lặp 10–20 lần chuyển cảnh. | Không tăng liên tục RAM, event subscribers, UI roots hoặc active scene duplicates. |

**Khác biệt quan trọng:** T06/T07 test được Retry có ý nghĩa. T18 **không** nên biến thành “nhấn Retry để SceneManager.LoadSceneAsync lần hai”, vì chưa có bằng chứng operation đầu đã ngừng.

### 9.3. Thông tin cần log

| Trường | Ví dụ | Tác dụng |
| --- | --- | --- |
| `transitionId` | `42` | Liên hệ request với từng kết quả; không trộn callback cũ. |
| `sourceScene/targetScene` | `MainMenu → Arena` | Biết đường chuyển cảnh. |
| `phase` | `Preparing/LoadingScene/Failed` | Xác định đúng bước lỗi. |
| `acceptedCount/rejectedCount` | `1/4` | Chứng minh double-click guard hoạt động. |
| `gateResult/errorClass` | `DownloadFailed/HTTP503` | Biết Retry hợp lý hay không. |
| `sceneLoadStartedAt/sceneActivatedAt` | Timestamp realtime **trên cùng máy**. | Tính latency scene operation. |
| `appBuild/device/platform` | `Windows v1.4.0 / Android ARM64` | Tái hiện khác biệt môi trường. |
| `memory/frame metrics` | RAM peak, GC spike, frame p95/p99. | Phát hiện chuyển scene gây hitch/leak. |

Với sample ở phần 4, `TryOpenScene` trả `bool` giúp test harness đếm request được nhận. Muốn instrumentation production, thêm transition ID tăng đơn điệu trong coordinator và **không dùng callback từ một request cũ** để thay state của request mới. Chỉ thêm telemetry không chứa token mạng, account IDs hoặc dữ liệu người chơi nhạy cảm.

### 9.4. Chỉ số thời gian cần phân biệt

Một flow có thể có:

\[
T_{\mathrm{toPlayable}}
=T_{\mathrm{UI}}
+T_{\mathrm{preparation}}
+T_{\mathrm{sceneOperation}}
+T_{\mathrm{postActivationSetup}}.
\]

`SceneManager.progress` **không đo tất cả bốn phần**. Nếu mở scene xong nhưng player spawn/HUD bind mất thêm 0,8 giây, game không nên gỡ input lock từ trước đó nếu `postActivationSetup` là bắt buộc. Với ứng dụng có initialization sau scene load, mở rộng coordinator để đợi **readiness signal có timeout/policy** từ scene mới, thay vì chỉ dùng `isDone`.

Code mẫu phần 4 kết thúc khi **SceneManager operation done và active scene đúng**; nó **không triển khai post-activation readiness protocol**. Đây là một ranh giới cần công bố rõ khi chọn đem vào game thật.

## 10. Bài thực hành: màn loading của game SkyRelay

**Bối cảnh giả định:** game Unity `SkyRelay` có `Bootstrap`, `MainMenu`, `Arena`, `Results`. `Arena` là **scene built-in** nằm trong player; có gói Addressables `arena-content` cần tải trước khi vào màn. Coordinator đặt ở `TransitionRoot` sống qua scene Single. Nút Start, gamepad Submit và một callback từ tutorial đều gọi **cùng `TryOpenScene("Assets/Scenes/Arena.unity")`**.

### 10.1. Dữ liệu của bài

| Tình huống | Dữ kiện |
| --- | --- |
| **A1 — Burst input** | Ở `t=0`, **3** nguồn cùng gọi `TryOpenScene` trong một frame. State ban đầu là `Idle`. |
| **A2 — Download lỗi** | Gate đang Preparing và kết thúc với lỗi mạng sau **0,7 s**. Chưa hề gọi `SceneManager.LoadSceneAsync`. |
| **A3 — Người chơi Retry** | Sau thông báo lỗi, người chơi đợi **1,3 s** rồi bấm Retry. Lần chuẩn bị thứ hai thành công sau **1,2 s**. |
| **A4 — Scene load** | `LoadSceneAsync` lần duy nhất chạy sau khi Retry thành công, mất **2,8 s** tới `isDone=true`. |
| **A5 — Game-ready** | Hệ gameplay của tình huống đo thêm **0,5 s** để spawn player/bind HUD sau activation, nếu production thực sự có readiness gate. |
| **UI frame** | Để đơn giản hóa phép tính, mỗi attempt dành thêm **0,016 s** cho frame đầu hiện loading UI; các thời gian ở trên **không bao gồm** 0,016 s này. |
| **B — Scene không có trong build** | Route `Assets/Scenes/SecretRoom.unity` không nằm trong allowlist hoặc player build. |
| **C — Spinner** | Khi operation đang tải, `progress=0,9` nhưng `isDone=false`. |
| **D — Quay về menu** | Sau Arena → Results → MainMenu, người chơi bấm Start thêm lần mới. |

**Các trường hợp A, B, C, D không phải một chuỗi thời gian liên tục**, trừ A1–A5 được nêu rõ là cùng một attempt có Retry. Không cộng số liệu tình huống B/C/D vào thời gian của A.

### 10.2. Nhiệm vụ thực hành

1. Vẽ state machine và đánh dấu chính xác vị trí đặt lock khi nhận A1. Trong 3 request cùng frame, bao nhiêu request được chấp nhận?
2. Khi A2 xảy ra, state là gì? Retry/Back phải hiển thị ra sao? Có bao nhiêu lần `LoadSceneAsync` đã chạy?
3. Sau A3 thành công, code phải làm gì **trước khi** bắt đầu scene operation và ngay sau khi `isDone=true`?
4. Với dữ kiện A3, A4, A5 và UI frame, tính **thời gian từ lúc bấm Retry tới khi gameplay thật sự playable**, nếu game có readiness gate. Thời gian coordinator mẫu phần 4 tự unlock sớm hơn bao nhiêu?
5. Nếu muốn tính tổng từ request đầu tiên A1 tới playable của A5, hãy cộng đúng cả **lần lỗi, khoảng người chơi suy nghĩ, Retry thành công**, và hai UI frames. Vì sao phép tính này không phải benchmark thật?
6. Với B, nên bật Retry hay Back? Khi người chơi bấm Retry lặp 10 lần mà app không có scene này, mạng tốt lên có giải quyết được không?
7. Với C, nếu code dùng `Mathf.Min(0.95f, progress/0.9f)`, slider đang hiển thị tối đa bao nhiêu phần trăm? Tại sao chưa phải 100%?
8. Với D, tại sao lần Start sau phải được nhận dù trước đó đã từng chuyển scene? Điều gì xảy ra nếu state không quay về Idle?
9. Lập ít nhất 8 ca kiểm thử, bắt buộc có **double-click**, **gamepad/UI trùng callback**, **gate fail → Retry**, **scene absent**, **progress 0,9**, **app pause**, **repeated scene transitions** và **Addressables remote scene được gọi sai API**.
10. Viết một báo cáo lỗi nếu app nhận hai lần tải scene khi bấm Start và Submit trong cùng frame; yêu cầu có bước tái hiện, state, số request accepted, scene path, build và expected/actual.

### 10.3. Gợi ý tự đối chiếu

- **A1:** vì `TryOpenScene` đặt `State=Preparing` đồng bộ, **1 request được nhận**, **2 request bị từ chối**. Không cần dựa vào button disabled để đạt điều này.
- **A2:** `Failed`, Retry/Back hiển thị do lỗi preparation trước scene operation; có **0 lần LoadSceneAsync**. Không tự báo lỗi engine scene load.
- **A3/A4:** gate thành công trước, đổi `LoadingScene` rồi gọi **một** `LoadSceneAsync`. Khi `isDone` và scene active đúng, sample gỡ input lock, ẩn overlay, trả `Idle`.
- **Câu 4:** nếu production cần readiness gate thêm 0,5 s thì `0,016 + 1,2 + 2,8 + 0,5 = 4,516 s` từ lúc bấm Retry đến playable. Sample phần 4 unlock ở `0,016 + 1,2 + 2,8 = 4,016 s`, tức **sớm hơn 0,5 s** so với readiness contract giả định.
- **Câu 5:** toàn chuỗi A là `(0,016 + 0,7) + 1,3 + (0,016 + 1,2 + 2,8 + 0,5) = 6,532 s`. Đây là phép tính tình huống với thời gian đầu vào đã định, không phải số đo laptop/Android thật; network jitter, asset import và frame spikes có thể làm khác.
- **B:** show lỗi không thể tải scene, cho **Back**, không tự bật Retry. Mạng không thể thêm một scene built-in còn thiếu vào player.
- **C:** `0,9/0,9=1` nhưng `Min(0,95;1)=0,95`, UI hiển thị **95%** tới khi operation hoàn tất. `isDone=false` chưa chứng minh scene đã activate và gameplay ready.
- **D:** khi transition trước thành công, coordinator quay về **Idle**. Nếu giữ `LoadingScene` mãi, mọi request tiếp theo sẽ bị chặn; nếu tạo coordinator trùng, có thể xuất hiện hai owners cùng load.

### 10.4. Test gate mô phỏng lỗi có thể retry

Nếu chưa có CDN để làm lỗi mạng thật, có thể thay tạm `AddressablesLevelPreloader` bằng component sau trong **test scene/test assembly** để tái hiện **lần đầu fail, lần sau pass**. Nó không được dùng làm preloader của game phát hành.

```csharp
using System;
using System.Collections;
using UnityEngine;

public sealed class FailOnceScenePreparationGate :
    MonoBehaviour, IScenePreparationGate
{
    public int Calls { get; private set; }

    public IEnumerator Prepare(
        string scenePath,
        Action<bool, string> finished)
    {
        Calls++;
        yield return null; // kết quả trả ở frame sau

        bool success = Calls >= 2;
        finished(success,
            success ? null : "Lỗi mạng mô phỏng lần đầu.");
    }
}
```

Kịch bản kiểm thủ công: ở lần Start đầu, gate trả lỗi và UI hiển thị Retry, chưa có scene operation; sau khi bấm Retry một lần, gate trả thành công và bắt đầu scene load. Để đếm số lần gọi scene operation chính xác, thêm instrumentation **chỉ quanh dòng `SceneManager.LoadSceneAsync` trong coordinator** hoặc dùng một abstraction testable cho scene loader; đừng suy “đã gọi một lần” chỉ từ việc màn hình kết quả xuất hiện một lần.

## 11. Những lỗi hay gặp khi xây màn loading

| Triệu chứng | Nguyên nhân có thể | Cách khắc phục |
| --- | --- | --- |
| Nhấn Start liên tục tạo hai transitions | Guard đặt sau `yield` hoặc chỉ disable UI button. | Đặt state guard đồng bộ tại điểm vào `TryOpenScene`. |
| Loading UI biến mất trước khi load xong | Panel/coordinator nằm trong scene nguồn bị unload. | Persistent root riêng, panel là child. |
| Màn loading đóng băng vì panel bị tắt | MonoBehaviour chạy coroutine nằm trên object vừa `SetActive(false)`. | Giữ coordinator root active, chỉ ẩn panel con. |
| Nút Retry bấm nhưng không có phản hồi | UI input module bị disable cùng `PlayerInput` gameplay hoặc thiếu EventSystem. | Tách UI/gameplay input, kiểm focus và event system. |
| Retry làm scene tải hai lần | Cho Retry dù `LoadSceneAsync` cũ chưa xong. | Chỉ Retry gate **trước** scene operation, guard state. |
| Scene name chọn nhầm | Hai scene cùng tên ở nhiều folders. | Dùng full scene path + allowlist. |
| Editor tải được, player build báo thiếu scene | Scene chưa đưa vào Build Settings/Profiles. | Kiểm build scenes và `CanStreamedLevelBeLoaded` trên player. |
| UI hiện 100% nhưng vẫn chưa vào game | Coi `progress/0.9` là 100% dù `isDone=false`. | Giới hạn progress, dùng thông báo “Đang kích hoạt”. |
| Load bị treo khi giữ activation | `allowSceneActivation=false` và coroutine đợi một operation khác. | Gỡ vòng đợi, bật lại activation theo owner/policy. |
| Bấm Back nhưng asset download vẫn tiếp tục | Tưởng `StopCoroutine`/`Release` là Cancel HTTP. | Định nghĩa cancel UI vs network cancellation, đợi settle. |
| Scene mới không nhận input | Input lock còn `true` hoặc scene mới không subscribe owner. | Reset lock ở success, consumer đọc state trong `OnEnable`. |
| Scene cũ vẫn nhận lệnh khi tải | Overlay chỉ chặn raycast UI, gameplay action maps vẫn active. | Khóa qua input owner, không chỉ graphic overlay. |
| Về menu rồi Start lại không được | Coordinator không trả `Idle`. | Dọn state sau successful activation; kiểm repeated transitions. |
| Có hai loading canvases sau hai lần chơi | Bootstrap/prefab tạo coordinator mới mỗi scene. | Một root owner, singleton guard, không instantiate trùng. |
| Load scene remote bằng SceneManager không được | Scene chỉ có trong Addressables catalog. | Dùng Addressables scene API và handles đúng. |
| Đổi scene giữa trận multiplayer gây lệch client | Client tự load không qua network scene authority. | Dùng scene flow của NGO/network framework. |
| Lỗi network không cho Retry | Preloader nuốt exception/không trả callback rõ. | Gate trả success/failure, error class và bảo đảm operation settle. |
| Progress chậm trên Android | Disk IO, GC, shader/texture upload, memory pressure. | Profile trên thiết bị, chia asset/load, tối ưu content. |
| Pause menu làm spinner đứng | Animation/timer dùng scaled time trong `Time.timeScale=0`. | Dùng unscaled time cho loading UI/watchdog khi thích hợp. |

## 12. Checklist nghiệm thu pattern

- [ ] Có **một coordinator** tồn tại qua `LoadSceneMode.Single`, không bị disable khi ẩn loading panel.
- [ ] Mọi UI, gamepad, code gameplay gọi **một entry point** chuyển scene; không còn đường `LoadSceneAsync` chạy song song ngoài owner.
- [ ] `State=Preparing` được đặt **trước** coroutine/await, chống nhấn đôi cùng frame.
- [ ] Allowed scene paths rõ và `CanStreamedLevelBeLoaded` được kiểm cho built-in scenes.
- [ ] UI overlay có raycast blocking, TMP status, Slider 0–1, Retry/Back và input focus được kiểm.
- [ ] Gameplay input được khóa qua input owner; UI action map để Retry/Back vẫn hoạt động.
- [ ] Có đường **prepare → success/failure** rõ ràng cho save/download/validation.
- [ ] Retry chỉ khả dụng **sau khi gate lỗi đã settle** và scene operation chưa bắt đầu.
- [ ] Không dùng `StopCoroutine` hay `allowSceneActivation=false` làm bằng chứng scene load đã bị hủy.
- [ ] Khi scene đang load, progress không tự báo 100% trước `isDone`; có status thích hợp lúc activation.
- [ ] Sau thành công, scene active đúng, overlay ẩn, input lock gỡ và state về `Idle`.
- [ ] Các thao tác post-activation quan trọng (spawn player/bind HUD/network sync) có readiness contract riêng nếu cần.
- [ ] UI listeners đăng ký và hủy đúng lifecycle; không còn listener trùng khi vào lại MainMenu.
- [ ] Không nhầm built-in scene với Addressables remote scene hoặc NGO network scene.
- [ ] Lỗi mạng, scene thiếu trong build và scene đang tải được **phân loại riêng**, không đưa cùng một nút Retry vô điều kiện.
- [ ] Đã test bấm liên tục, input kép, fail → Retry, Back, Pause, Android background và 10–20 vòng chuyển scene.
- [ ] Đã đo thời gian từng pha, RAM/GC/Frame spikes trên player build và lưu log theo transition ID/build/platform.
- [ ] Có đường phục hồi rõ nếu scene operation thực sự không thể hoàn tất; không cho phép tạo thêm operation chưa kiểm soát.

**Ghi nhớ:** Một màn chờ tải scene chất lượng không chỉ có progress bar. Nó cần **đúng một owner** để nhận và khóa request từ đầu, giữ overlay tồn tại qua scene load, phân biệt **lỗi có thể Retry trước khi load** với **operation không thể hủy sau khi đã bắt đầu**, và chỉ trả quyền điều khiển khi nội dung cần thiết thực sự sẵn sàng. Kiểm thử những ca sai đường đi quan trọng hơn việc chỉnh animation loading cho đẹp.

## Tài liệu tham khảo và đối chiếu

- [Unity Scripting API — SceneManager.LoadSceneAsync](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.LoadSceneAsync.html): tải scene không đồng bộ và các chế độ load.
- [Unity Scripting API — AsyncOperation](https://docs.unity3d.com/ScriptReference/AsyncOperation.html): `progress`, `isDone`, `completed`, `allowSceneActivation`.
- [Unity Scripting API — Application.CanStreamedLevelBeLoaded](https://docs.unity3d.com/ScriptReference/Application.CanStreamedLevelBeLoaded.html): xác minh scene có thể được load từ player.
- [Unity Scripting API — Object.DontDestroyOnLoad](https://docs.unity3d.com/ScriptReference/Object.DontDestroyOnLoad.html): bảo toàn root GameObject qua scene transitions.
- [Unity Scripting API — SceneManager.GetActiveScene](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.GetActiveScene.html): kiểm tra scene đang active.
- [Unity Scripting API — Time.unscaledDeltaTime](https://docs.unity3d.com/ScriptReference/Time-unscaledDeltaTime.html): UI animation không phụ thuộc `timeScale`.
- [Unity UI (uGUI)](https://docs.unity3d.com/Manual/UISystem.html): Canvas, Slider, Button, GraphicRaycaster và layout.
- [Unity Input System — PlayerInput](https://docs.unity3d.com/Packages/com.unity.inputsystem@1.11/manual/PlayerInput.html): action maps và thay đổi trạng thái input.
- [Unity Addressables — Downloading Dependencies](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/DownloadDependencies.html): tải dependencies, cache, download status và handles.
- [Unity Addressables — Loading Scenes](https://docs.unity3d.com/Packages/com.unity.addressables@1.21/manual/LoadingScenes.html): load/unload scenes qua Addressables.
- [Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@1.4/manual/index.html): EditMode/PlayMode automation cho Unity.
- [Unity Profiler](https://docs.unity3d.com/Manual/Profiler.html): kiểm CPU/GC/memory và frame spikes khi load scene.

> **Lưu ý phiên bản và giới hạn:** ví dụ dựa trên Unity MonoBehaviour, uGUI, TextMeshPro, built-in scene loading và tùy chọn Addressables `1.21-style`. Các đường Scene trong bài là ví dụ dự án, không phải đường có sẵn ở mọi Unity project. Tên API, package version, cách cấp quyền mạng/Android và build scene configuration cần kiểm trên **Unity Editor/player thực tế**. Mã workshop chưa được biên dịch hay test với project cụ thể; riêng scene operation không có Cancel tổng quát và ví dụ chưa triển khai post-activation readiness cho game lớn.
