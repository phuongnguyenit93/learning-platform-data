# Tích hợp tải tài nguyên động cùng màn hình chuyển scene trong Unity

Một trò chơi Unity có menu chính, màn chơi “Bến cảng” và một Player prefab được phân phối qua Addressables. Khi người chơi nhấn **Bắt đầu**, game cần tải các tệp chưa có trong cache, nạp scene, tạo nhân vật, chuyển góc nhìn và chỉ cho phép điều khiển khi tất cả điều kiện đã sẵn sàng. Trong lúc đó, màn hình chuyển scene phải hiển thị trạng thái thật và không biến mất chỉ vì một thanh tiến độ vừa đạt 100%. Nếu mạng mất kết nối hoặc prefab không tải được, game phải thông báo lỗi, giữ một màn hình còn dùng được và **không để lại scene/handle bị rò rỉ**.

Bài thuộc chương **Thực hành tổng hợp** của module **GAME_UNITY**: phát triển và phát hành trò chơi bằng Unity, tổ chức scene, GameObject và prefab, viết C#/MonoBehaviour, tích hợp vật lý, hình ảnh, âm thanh, quản lý tài nguyên và đo hiệu năng trên thiết bị đích. Chủ đề này kết hợp **quản lý scene**, **Addressables**, **UI**, **vòng đời tài nguyên**, **bất đồng bộ** và **kiểm thử phát hành** trong một luồng gameplay có thể thực hiện được.

Chúng ta xây một mẫu gồm **Bootstrap scene luôn tồn tại**, **màn hình Loading Overlay**, **scene gameplay nạp Additive bằng Addressables** và **Player prefab cũng nạp động**. Phương án này không phải kiến trúc duy nhất, nhưng giúp thấy rõ ai giữ màn hình tải, ai giữ `AsyncOperationHandle` và lúc nào được hủy nội dung của scene cũ.

> **Giới hạn:** Ví dụ sử dụng các API thông dụng của `com.unity.addressables`, Unity SceneManagement và uGUI. Một số overload, cách báo tiến độ và cập nhật catalog có thể khác giữa các phiên bản package; cần đối chiếu với package lock của project. C# trong bài là mẫu tích hợp cần đưa vào project và chạy Player tests; bài viết **không thực hiện build Addressables, deploy CDN, Unity Player build hay đo trên thiết bị thật**.

## 1. Mục tiêu học tập

Sau bài này, bạn có thể:

1. Phân biệt **tải dữ liệu từ mạng**, **nạp asset vào bộ nhớ**, **nạp/activate scene** và **khởi tạo prefab**.
2. Xây một **Bootstrap scene** không bị hủy khi thay scene gameplay.
3. Giữ **Loading UI** sống đủ lâu để hiển thị lỗi, retry và kết quả chuyển scene.
4. Dùng `Addressables.GetDownloadSizeAsync` và `DownloadDependenciesAsync` cho nội dung cần tải trước.
5. Giải thích khác biệt giữa `GetDownloadStatus` và `PercentComplete`, tránh thanh tiến độ gây hiểu lầm.
6. Dùng `Addressables.LoadSceneAsync` để tải gameplay scene theo chế độ `Additive`.
7. Dùng `Addressables.InstantiateAsync` để tạo Player prefab động tại spawn point hợp lệ.
8. Đặt **ownership của scene handle và instance handle** để unload/release chính xác.
9. Thiết kế luồng **thất bại/rollback/retry** không ghi đè state và không mất menu.
10. Chặn người chơi điều khiển quá sớm khi scene đã load nhưng Player và gameplay services chưa sẵn sàng.
11. Phân tích **peak memory**, cache/CDN, catalog version và rủi ro chuyển scene khi ứng dụng vào nền.
12. Viết kiểm thử trạng thái và ma trận fresh install, warm cache, offline, mạng chập chờn, reload nhiều vòng.

## 2. Bối cảnh và điều kiện hoàn thành

Ta dùng một trò chơi minh họa tên `Harbor Quest`:

| Thành phần | Giá trị ví dụ | Trách nhiệm |
| --- | --- | --- |
| Scene đầu vào | `Bootstrap` | Có trong Build Profiles/Scenes in Build; luôn ở bộ nhớ |
| Scene gameplay | Address `scene.harbor` | Được tải động khi bắt đầu |
| Player prefab | Address `actor.player` | Được instantiate sau khi scene load |
| Gameplay scene entry | `GameplayEntryPoints` | Công bố spawn point và gameplay root |
| UI | `LoadingOverlay` uGUI | Tiến độ, trạng thái, nút thử lại |
| Camera | Boot menu camera + gameplay camera | Chuyển quyền khi gameplay sẵn sàng |
| Nguồn nội dung | Local/remote Addressables groups | Tùy cấu hình build |
| Cách nạp scene | `LoadSceneMode.Additive` | Không hủy Bootstrap |
| Kết thúc chuyển cảnh | Player hợp lệ, scene active, gameplay enabled | Khi đó mới báo Ready |

Các addresses và tên scene trên là **giả định của bài thực hành**, không tự tồn tại trong project.

### Tiêu chí vận hành

- Khi nhấn Play một lần, **không khởi động hai coroutine chuyển cảnh**.
- Nếu cache lạnh có download, UI hiển thị dung lượng và phần trăm byte **khi thông tin có sẵn**.
- Nếu cache ấm và còn 0 byte cần tải, UI **bỏ qua hoặc hoàn tất nhanh giai đoạn download**; không cố tạo delay giả.
- Khi gameplay scene load xong nhưng Player prefab chưa được tạo, **không hiện trạng thái Ready**.
- Khi Player instantiate lỗi, **giữ Bootstrap và hiển thị Retry**; unload scene vừa nạp.
- Khi Back to Menu, release Player instance và unload Addressable scene.
- Mỗi chu kỳ vào game/thoát game **không làm số handle/asset bundles còn giữ tăng vô hạn**.
- Mọi giá trị đo/kiểm thử chưa được chạy phải ghi `NOT_TESTED`, không báo PASS.

## 3. Phân biệt bốn giai đoạn hay bị gọi chung là “loading”

| Giai đoạn | Công cụ Unity thường dùng | Dữ liệu/công việc | Trạng thái “xong” |
| --- | --- | --- | --- |
| **Tra catalog/ước tính** | `GetDownloadSizeAsync`, location lookup | Xác định dependencies và byte còn thiếu | Có kết quả hợp lệ |
| **Download/caching** | `DownloadDependenciesAsync` | Lấy AssetBundles từ remote và lưu cache | Operation thành công |
| **Load/activate scene** | `Addressables.LoadSceneAsync` | Đọc bundles, deserialize scene, kích hoạt GameObjects | Scene hợp lệ và loaded |
| **Tạo tài nguyên runtime** | `Addressables.InstantiateAsync` | Nạp Player prefab/dependencies, tạo instance | Instance hợp lệ và setup PASS |

**Tải từ mạng xong không có nghĩa scene sẵn sàng.** Ngược lại, một scene có thể không cần download (đã cache) nhưng vẫn cần đáng kể thời gian deserialize, khởi tạo GameObjects, thực thi `Awake`/`OnEnable` và tạo các shader/material resources.

### Phân biệt ba từ dễ nhầm

- **Download:** byte từ CDN/remote host được chuyển tới thiết bị.
- **Load:** dữ liệu asset được giải mã/nạp vào runtime memory; có thể xảy ra từ disk cache.
- **Activate:** scene/GameObjects bắt đầu tham gia scene và vòng đời engine; với `activateOnLoad=false` có thể trì hoãn tới khi gọi `SceneInstance.ActivateAsync`.

Không ghép chúng thành một hàm “tải 100%” nếu chưa xác định ý nghĩa của từng con số.

## 4. Kiến trúc Bootstrap tồn tại độc lập với gameplay

~~~text
Bootstrap  (có trong Build Profiles/Scenes In Build)
├── BootstrapServices
│   └── AddressableSceneCoordinator
├── BootstrapMenu
│   ├── StartButton
│   └── SettingsButton
├── LoadingOverlayCanvas
│   ├── DimBackground
│   ├── ProgressSlider
│   ├── StatusText
│   ├── DownloadBytesText
│   └── RetryButton
└── MenuCamera + AudioListener

scene.harbor  (Addressable Scene; nạp Additive)
├── GameplayEntryPoints
│   └── GameplayRoot (inactive lúc mới nạp)
│       ├── SpawnPoint
│       ├── LevelGeometry
│       ├── GameplayCamera
│       └── GameplayServices
└── OtherEnvironmentRoots (chỉ static/inert cho đến khi sẵn sàng)
~~~

**Ràng buộc quan trọng:** `LoadingOverlayCanvas` thuộc **Bootstrap**, không phải scene sẽ bị unload. Nếu đặt Loading UI trong Menu scene rồi chuyển scene bằng `LoadSceneMode.Single`, UI có thể bị Destroy ngay lúc cần hiển thị tiến độ.

### Vì sao chọn Additive ở bài này?

1. Bootstrap không bị unload: retry/UI/logging vẫn có owner.
2. Scene gameplay được nạp trước khi quyết định commit sang trạng thái chơi.
3. Khi tải lỗi, có thể unload scene chưa hoàn chỉnh và trở lại menu cũ.
4. Chỉ sau khi Player instantiate và references được kiểm mới bật GameplayRoot.
5. Có thể giữ scene cũ tới lúc scene mới hợp lệ trong mô hình nhiều màn chơi.

**Đánh đổi:** Additive có thể làm **hai scene cùng nằm trong RAM** trong giai đoạn chuyển. Với thiết bị ít bộ nhớ, nên đo peak memory và cân nhắc unload scene cũ sớm hơn, loading scene nhẹ riêng hoặc hướng chuyển cảnh khác. Đây là quyết định cần profile, không có một công thức đúng cho mọi máy.

## 5. Luồng chuyển scene có trạng thái rõ ràng

~~~mermaid
flowchart TD
    A[Bootstrap menu đang mở] --> B[Nhấn Play]
    B --> C[Show overlay và khóa thao tác lặp]
    C --> D[Resolve download size]
    D --> E{Ước tính hợp lệ?}
    E -- Không --> X[Error + Retry, giữ Bootstrap]
    E -- Có --> F{Cần tải bytes?}
    F -- Có --> G[Download dependencies]
    F -- Không --> H[Load scene Additive]
    G --> I{Download thành công?}
    I -- Không --> X
    I -- Có --> H
    H --> J{Scene hợp lệ?}
    J -- Không --> Y[Unload partial scene / Error]
    J -- Có --> K[Find GameplayEntryPoints]
    K --> L{Setup hợp lệ?}
    L -- Không --> Y
    L -- Có --> M[Instantiate Player Addressable]
    M --> N{Player hợp lệ?}
    N -- Không --> Y
    N -- Có --> O[Set active scene + Enable GameplayRoot]
    O --> P[Hide overlay + Enable control]
    Y --> X
    X --> Q[Retry → quay lại bước C]
~~~

### Danh sách state theo ngữ nghĩa

| State | UI | Cho phép input gameplay? |
| --- | --- | --- |
| `Idle` | Menu sẵn sàng | Không |
| `Resolving` | “Đang kiểm tra dữ liệu…” | Không |
| `Downloading` | Byte progress nếu biết | Không |
| `LoadingScene` | “Đang nạp màn…” | Không |
| `PreparingPlayer` | “Đang chuẩn bị nhân vật…” | Không |
| `Ready` | 100% và đóng overlay | Có |
| `Failed` | Thông báo và Retry | Không |
| `ReturningToMenu` | “Đang trở về menu…” | Không |

### Bất biến của quá trình

- Một coordinator chỉ chạy **một transition** ở cùng thời điểm.
- Không có handle nào vừa bị release vừa còn được đọc `Result`/`PercentComplete`.
- Scene chỉ được coi là current sau khi **load, validate, setup** thành công.
- UI Ready chỉ xuất hiện khi hệ gameplay thực tế chấp nhận input được.
- Failure để lại **một route/UI dùng được** và không giữ tài nguyên tạm mồ côi.
- Retry không reuse một `AsyncOperationHandle` đã bị release.

## 6. Cấu hình Addressables trong Unity Editor

### Chuẩn bị assets

1. Cài **Addressables** qua Package Manager theo bản tương thích Unity Editor.
2. Đánh dấu scene gameplay là Addressable; đặt address chính xác `scene.harbor`.
3. Đánh dấu Player prefab là Addressable; đặt address `actor.player`.
4. Giữ `Bootstrap` trong Build Profiles/Scenes in Build để Player có điểm khởi động độc lập.
5. Thiết lập groups/local hoặc remote build/load paths phù hợp. Đừng tự giả định mọi asset Addressable đều được tải từ internet.
6. Build Addressables content theo workflow của package version được chọn.
7. Build Unity Player; thử **Player build với Addressables data thật**.

### Các lỗi cấu hình thường gặp

| Lỗi | Biểu hiện |
| --- | --- |
| Address sai một ký tự | `LoadSceneAsync` hoặc `InstantiateAsync` fail |
| Scene không được đánh dấu Addressable | Runtime key lookup không tìm thấy |
| Chỉ dùng Play Mode Script “Use Asset Database” | Editor pass nhưng Player không có bundles |
| Remote load path cấu hình sai | CDN 404 hoặc tải nhầm environment |
| Quên build content sau thay đổi prefab | Player nhận nội dung cũ/stale catalog |
| Prefab có dependency từ bundle đã bị xóa | Instantiate fail dù key còn |
| Addressable Scene trùng Build Settings và load hai đường | Duplicate scene/resource semantics |
| Lấy scene bằng index cũ | Dễ đổi nghĩa khi scene build list thay đổi |

**Cần xác nhận bằng Build & Play thực:** Play Mode của Addressables trong Editor có thể lấy asset trực tiếp từ Asset Database tùy thiết lập, che lỗi remote CDN/bundle layout. Bài kiểm release phải dùng Player và đúng môi trường serving.

### Scene cần có entrypoint rõ

Trong gameplay scene, gắn component `GameplayEntryPoints` vào một **root đang active**. Dưới đó, `GameplayRoot` để **inactive trong Editor**, chứa scene camera, spawn và những hệ thống gameplay chưa được chạy trước khi Player xuất hiện.

Đừng đặt script `Awake` đang tìm Player ngay vào một root active của scene rồi cho rằng overlay sẽ ngăn nó chạy. Overlay chỉ che hình ảnh; **không chặn vòng đời Unity**. Có thể dùng `GameReady` state service để gate nếu phải giữ scripts active từ đầu.

## 7. Tiến độ download thật khác tiến độ operation

Addressables cung cấp hai cách đọc khác nhau:

| API | Đo gì? | Khi nào dùng? |
| --- | --- | --- |
| `handle.GetDownloadStatus().DownloadedBytes` | Số byte đã tải, khi biết | UI download |
| `handle.GetDownloadStatus().TotalBytes` | Tổng byte liên quan tới operation, khi biết | UI dung lượng |
| `DownloadStatus.Percent` | Tỷ lệ byte, phụ thuộc có thông tin download | Thanh tiến độ download |
| `handle.PercentComplete` | Tỷ lệ hoàn tất các sub-operations, thường weight đều | UI stage load/progress kỹ thuật |
| `handle.IsDone` | Operation đã kết thúc | Điều kiện chuyển bước |
| `handle.Status` | `Succeeded` hoặc `Failed` | Quyết định thành công/thất bại |

**Không đổi `PercentComplete = 0.8` thành “đã tải 80% số MB”.** Nó có thể chỉ cho biết tỷ lệ các sub-operations hoàn tất, trong khi các sub-operations có kích thước rất khác nhau.

### Khi TotalBytes bằng 0

Có thể vì bundle đã cache, thao tác không yêu cầu download, hoặc metadata chưa sẵn sàng. Không hiển thị phép chia cho 0 hay phát biểu “tải mạng 100 MB” khi thực tế không có download. Sau khi `GetDownloadSizeAsync` thành công, `Result == 0` thường nghĩa là **không còn byte cần download theo catalog/cache hiện tại**; điều đó **không** đồng nghĩa instantiate/scene activation đã hoàn thành.

### Thiết kế UX theo giai đoạn (ví dụ minh họa)

| Giai đoạn | Đo thực | Khoảng hiển thị mô phỏng |
| --- | --- | --- |
| Kiểm catalog/size | Hoàn tất operation | 0–5% |
| Download | Byte ratio nếu có | 5–60% |
| Load scene | `PercentComplete` của scene op | 60–85% |
| Instantiate Player | `PercentComplete` của instance op | 85–95% |
| Kiểm readiness | State checks thật | 95–100% |

Khoảng **5–60–85–95** là **trọng số UI do game chọn**, không phải tỷ lệ công việc vật lý chính xác. Hãy ghi “Đang nạp màn…” thay vì giả làm “đang tải 85% dung lượng” ở giai đoạn scene load. Nếu người chơi cần biết số liệu, cho hiện text riêng: “Đã tải 12 / 20 MB”.

**Chỉ hiển thị 100% khi đã đạt Ready**, không đặt `100%` ngay khi byte download chạm 100%.

## 8. Mẫu dữ liệu progress không đi lùi

Khi chuyển từ byte download sang scene load, thanh tiến độ có thể giật lùi nếu trực tiếp lấy `PercentComplete` của từng handle. Hãy giữ một **state có thứ tự** và kết hợp tiến độ theo phạm vi của giai đoạn.

~~~csharp
using UnityEngine;

public static class TransitionProgress
{
    public static float Stage(
        float lowerBound, float upperBound,
        float localProgress)
    {
        float t = Mathf.Clamp01(localProgress);
        return Mathf.Lerp(lowerBound, upperBound, t);
    }

    public static float Monotonic(
        float previouslyShown, float next)
    {
        return Mathf.Max(
            Mathf.Clamp01(previouslyShown),
            Mathf.Clamp01(next));
    }
}
~~~

### Ví dụ

- Giai đoạn Download chạy 50% → hiển thị `0.05 + 0.55 × 0.5 = 0.325`, tức **32,5%** theo quy ước UI.
- Download hoàn tất → tối đa **60%** theo UI.
- Load scene 50% → `0.60 + 0.25 × 0.5 = 0.725`, tức **72,5%**.
- Scene load xong → **85%**, Player setup chạy tiếp.
- Chỉ sau spawn/validation mới hiển thị **100%**.

Làm tròn phần trăm để dễ đọc, tránh “thanh 99%” giữ lâu không giải thích: text **“Đang khởi tạo nhân vật…”** giúp người chơi hiểu lý do.

**Lưu ý:** hàm Monotonic dùng trong **cùng một transition**. Khi bắt đầu lần chuyển cảnh mới hoặc Retry từ đầu, reset displayed progress về 0; không giữ giá trị 100% từ lần trước.

## 9. Loading UI bằng uGUI và CanvasGroup

Đặt Overlay trong Bootstrap scene và không đặt nó dưới menu root bị tắt. Dùng UI/Canvas để người dùng vẫn thấy khi gameplay scene đang tải.

### LoadingOverlay.cs

~~~csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class LoadingOverlay : MonoBehaviour
{
    [SerializeField] private CanvasGroup group;
    [SerializeField] private Slider progressSlider;
    [SerializeField] private Text statusText;
    [SerializeField] private Text downloadText;
    [SerializeField] private Button retryButton;

    private float shown;

    public void Begin(string message)
    {
        shown = 0f;
        SetVisible(true);

        if (retryButton != null)
            retryButton.gameObject.SetActive(false);

        Report(0f, message);
        SetDownloadedBytes(0L, 0L);
    }

    public void Report(float progress, string message)
    {
        shown = TransitionProgress.Monotonic(
            shown, progress);

        if (progressSlider != null)
            progressSlider.value = shown;

        if (statusText != null)
            statusText.text = message;
    }

    public void SetDownloadedBytes(
        long downloaded, long total)
    {
        if (downloadText == null)
            return;

        if (total <= 0L)
        {
            downloadText.text = "";
            return;
        }

        const float oneMiB = 1024f * 1024f;

        downloadText.text =
            (downloaded / oneMiB).ToString("0.0") +
            " / " +
            (total / oneMiB).ToString("0.0") +
            " MiB";
    }

    public void ShowError(string message)
    {
        SetVisible(true);

        if (statusText != null)
            statusText.text = message;

        if (retryButton != null)
            retryButton.gameObject.SetActive(true);
    }

    public void Finish()
    {
        Report(1f, "Đã sẵn sàng");
        SetVisible(false);
    }

    private void SetVisible(bool visible)
    {
        if (group == null)
            return;

        group.alpha = visible ? 1f : 0f;
        group.interactable = visible;
        group.blocksRaycasts = visible;
    }
}
~~~

### Tích hợp Inspector

- `group` trỏ tới `CanvasGroup` ở root Overlay.
- `progressSlider` nhận giá trị trong [0, 1].
- `statusText` và `downloadText` là uGUI `Text` để ví dụ không phụ thuộc TextMeshPro. Nếu project dùng TMP, thay bằng `TMP_Text` tương ứng và thêm package/reference.
- `retryButton` ban đầu ẩn. Trong Button OnClick, gắn `AddressableSceneCoordinator.RetryGameplay()`.
- Overlay Canvas cần sorting order cao hơn UI của gameplay.
- Nhớ **raycast blocker** khi overlay hiện; người chơi không được nhấn nút gameplay phía dưới.
- Khi UI bị che nhưng dữ liệu vẫn load, tránh khóa toàn bộ event system mà làm nút Retry không tương tác.

### Truy cập và trải nghiệm

Không chỉ dựa vào màu hoặc chuyển động thanh progress. Hiển thị stage bằng text ngắn, hỗ trợ phông dễ đọc/contrast; không flash liên tục hoặc animation mạnh không cần thiết. Nếu game có lựa chọn **giảm chuyển động**, Loading Overlay nên tôn trọng nó.

## 10. GameplayEntryPoints: chứng minh scene đã sẵn sàng

Một scene vừa loaded chưa tự động sẵn sàng cho input. Hãy cung cấp điểm vào rõ ràng, không gọi `GameObject.FindWithTag("Player")` theo phỏng đoán.

### GameplayEntryPoints.cs

~~~csharp
using UnityEngine;

public sealed class GameplayEntryPoints : MonoBehaviour
{
    [SerializeField] private GameObject gameplayRoot;
    [SerializeField] private Transform playerSpawn;

    public bool IsConfigured =>
        gameplayRoot != null &&
        playerSpawn != null &&
        playerSpawn.gameObject.scene == gameObject.scene;

    public Transform SpawnPoint => playerSpawn;

    public Transform PlayerParent =>
        gameplayRoot != null
        ? gameplayRoot.transform
        : null;

    public void ActivateGameplay()
    {
        if (!IsConfigured)
            throw new System.InvalidOperationException(
                "GameplayEntryPoints is not configured.");

        gameplayRoot.SetActive(true);
    }
}
~~~

### Scene authoring contract

1. Đặt `GameplayEntryPoints` trên **root active của scene**.
2. GameObject `gameplayRoot` phải **inactive từ Editor** cho đến khi coordinator gọi `ActivateGameplay()`.
3. `playerSpawn` phải nằm trong scene đang tải, không tham chiếu scene cũ.
4. Mọi script gameplay cần Player chỉ được chạy khi `gameplayRoot` bật hoặc phải chờ `GameReady` service.
5. Component dùng khi scene mới loaded là **trách nhiệm của scene**, không thuộc riêng menu.
6. Nếu scene có nhiều spawn, entrypoint có thể chọn checkpoint dựa trên save data, không hard-code một marker cho mọi trường hợp.

**Cảnh báo:** Các root *khác* đang active trong scene vẫn chạy `Awake/OnEnable` ngay khi scene được activate. Mẫu chỉ trì hoãn những đối tượng nằm dưới `gameplayRoot` inactive. Nếu một script ở root active đã tự khởi động combat/timer/audio, Loading Overlay không chặn điều đó; cần đưa nó dưới root được gate hoặc chỉnh thiết kế.

## 11. Chủ sở hữu Addressables handle và quyền release

Một trong những lỗi nguy hiểm nhất là code hiển thị tiến độ hợp lệ nhưng quên release asset handles sau nhiều vòng chuyển scene.

| Thao tác | Handle | Khi nào phải giải phóng? |
| --- | --- | --- |
| `GetDownloadSizeAsync` | `AsyncOperationHandle<long>` | Sau khi đọc size/error |
| `DownloadDependenciesAsync` | `AsyncOperationHandle` | **Sau khi operation hoàn tất**, trước khi tiến hành load assets theo yêu cầu package |
| `LoadSceneAsync` | `AsyncOperationHandle<SceneInstance>` | Khi scene không còn sử dụng, qua `UnloadSceneAsync` |
| `InstantiateAsync` | `AsyncOperationHandle<GameObject>` | Khi instance không còn dùng, qua `ReleaseInstance` |
| `LoadAssetAsync<T>` | `AsyncOperationHandle<T>` | Sau khi mọi đối tượng sử dụng asset không còn cần nó |
| `CheckForCatalogUpdates` | Handle catalog lookup | Theo API/handle ownership của package version |

**Không gọi `Addressables.Release` ngay sau khi đọc `sceneHandle.Result.Scene` rồi vẫn tiếp tục chơi scene**. Khi scene còn đang dùng, giữ handle/lifetime tương ứng. Tương tự, nếu dùng `Addressables.InstantiateAsync`, giải phóng instance qua `ReleaseInstance`, không trộn với `Destroy` rồi để reference count sai.

### Trường hợp prefab tạo bằng Instantiate thuần

Nếu gọi `LoadAssetAsync<GameObject>`, sau đó `UnityEngine.Object.Instantiate(prefab)`, Addressables **không tự theo dõi instance tạo bằng Unity Instantiate**. Bạn phải tự đảm bảo prefab/dependencies còn được giữ trong suốt vòng đời instance và chỉ `Addressables.Release(assetHandle)` sau khi các instance liên quan không còn sử dụng.

### Một bảng ownership thực tế

| Owner | Được giữ | Không được làm |
| --- | --- | --- |
| `AddressableSceneCoordinator` | Current scene handle, current Player instance handle | Release khi scene vẫn đang dùng |
| Coroutine chuyển cảnh | Size/download handles tạm và scene/player pending | Cho nhiều coroutine cùng ghi handle current |
| `GameplayEntryPoints` | Spawn/scene references, gameplay root | Được tự release scene handle |
| `LoadingOverlay` | Chỉ UI state, không giữ Addressables handles | Gọi `UnloadSceneAsync` từ nút UI |
| Game subsystems | Handles của asset load trực tiếp nếu có | Đụng vào handle của Coordinator không có contract |

### Lưu ý catalog/cache

Gọi `Addressables.Release(downloadHandle)` **không tương đương xóa các tệp đã download khỏi disk cache**; các cache entries được quản lý theo cơ chế Addressables/Unity cache. Xóa cache là một quyết định riêng, cần cân nhắc dung lượng, network và khả năng offline.

## 12. Giao diện và mô hình scene chuyển đơn giản nhất

Trong phần mã chính, ta **không dùng `WaitForCompletion`**, vì scene activation/unload là bất đồng bộ và synchronous waits có thể làm treo Editor/Player trong một số trường hợp. Ta dùng coroutine chờ bằng `yield return null`, cập nhật UI mỗi frame và chỉ chuyển trạng thái khi `handle.IsDone` cùng `handle.Status` xác nhận kết quả.

### SceneTransitionCoordinator: hợp đồng thiết kế

~~~text
Owner:
  Bootstrap GameObject, không Destroy trong khi transition chạy.

Input:
  sceneKey = "scene.harbor"
  playerPrefabKey = "actor.player"

Owned at runtime:
  currently loaded Addressable Scene handle (optional)
  currently instantiated Player handle (optional)
  current busy flag
  Boot scene reference
  LoadingOverlay + menu root

Transaction Enter:
  estimate size
  preload dependencies (if bytes > 0)
  release preload operation handle
  load Additive scene
  validate entrypoint
  instantiate Player under inactive gameplay root
  choose SceneManager active scene
  activate gameplay root
  retain scene/player handles as current
  show Ready and hide overlay

On failure:
  release temporary Player instance, if any
  unload newly loaded scene, if any
  keep Boot scene/menu
  show Retry, no orphaned handles

Exit:
  show overlay
  route active scene back to Boot
  release Player instance
  unload Addressable gameplay scene
  show Boot menu
~~~

**Bootstrap phải sống tới hết transaction**. Không chủ động unload Bootstrap khi load additive gameplay trong ví dụ. Nếu sau này chọn DontDestroyOnLoad hay đổi sang Single, cần xem lại quyền sở hữu scene handles và Loading Overlay theo vòng đời mới.


## 13. Coordinator: nạp tài nguyên, tạo Player và chỉ commit khi sẵn sàng

Mã dưới đây là một **luồng từ Bootstrap vào một gameplay scene**, rồi quay lại Bootstrap. Nó minh họa rõ ownership của hai handle có vòng đời dài:

- `loadedSceneHandle`: giữ scene Addressable cho đến khi rời gameplay.
- `spawnedPlayerHandle`: giữ instance Addressable cho đến khi giải phóng Player.

Các handle tạm (đo dung lượng, download dependencies) được release sau khi hoàn tất, kể cả khi thất bại. Cách viết dùng coroutine và **không** dựa vào một `Task` đang chạy ngoài vòng đời Unity.

### AddressableSceneCoordinator.cs — khai báo và menu callbacks

~~~csharp
using System;
using System.Collections;
using System.Collections.Generic;
using UnityEngine;
using UnityEngine.AddressableAssets;
using UnityEngine.ResourceManagement.AsyncOperations;
using UnityEngine.ResourceManagement.ResourceProviders;
using UnityEngine.SceneManagement;

public sealed class AddressableSceneCoordinator : MonoBehaviour
{
    [Header("Keys")]
    [SerializeField] private string gameplaySceneKey = "scene.harbor";
    [SerializeField] private string playerPrefabKey = "actor.player";

    [Header("Bootstrap UI")]
    [SerializeField] private LoadingOverlay overlay;
    [SerializeField] private GameObject bootstrapMenuRoot;

    private Scene bootstrapScene;
    private bool busy;
    private bool gameplayLoaded;

    private AsyncOperationHandle<SceneInstance> loadedSceneHandle;
    private AsyncOperationHandle<GameObject> spawnedPlayerHandle;

    private void Awake()
    {
        // Bootstrap scene vẫn loaded trong toàn bộ ví dụ.
        bootstrapScene = gameObject.scene;
    }

    public void BeginGameplay()
    {
        if (busy || gameplayLoaded)
            return;

        if (overlay == null ||
            bootstrapMenuRoot == null ||
            string.IsNullOrWhiteSpace(gameplaySceneKey) ||
            string.IsNullOrWhiteSpace(playerPrefabKey))
        {
            Debug.LogError(
                "Coordinator references/Addressable keys missing.",
                this);
            return;
        }

        StartCoroutine(EnterGameplayRoutine());
    }

    public void RetryGameplay()
    {
        // Button Retry trên overlay gọi method này.
        // Sau failure, các handles tạm đã được cleanup.
        if (!busy && !gameplayLoaded)
            BeginGameplay();
    }

    public void ReturnToBootstrap()
    {
        if (busy || !gameplayLoaded)
            return;

        StartCoroutine(ReturnRoutine());
    }

    private void Fail(string stage, string detail)
    {
        busy = false;

        if (bootstrapScene.IsValid() && bootstrapScene.isLoaded)
            SceneManager.SetActiveScene(bootstrapScene);

        bootstrapMenuRoot.SetActive(true);

        // Chi tiết nội bộ dùng log; UI không lộ URL/tokens.
        Debug.LogError(
            "[SCENE_TRANSITION_FAILED] " +
            stage + " " + detail, this);

        overlay.ShowError(
            "Không thể chuyển cảnh (" + stage +
            "). Kiểm tra kết nối hoặc thử lại.");
    }

    private static GameplayEntryPoints FindEntryPoints(Scene scene)
    {
        if (!scene.IsValid() || !scene.isLoaded)
            return null;

        GameObject[] roots = scene.GetRootGameObjects();

        foreach (GameObject root in roots)
        {
            GameplayEntryPoints found =
                root.GetComponentInChildren<GameplayEntryPoints>(
                    true);

            if (found != null)
                return found;
        }

        return null;
    }

    private static bool TryActivateGameplay(
        GameplayEntryPoints entry)
    {
        if (entry == null || !entry.IsConfigured)
            return false;

        try
        {
            entry.ActivateGameplay();
            return true;
        }
        catch (Exception exception)
        {
            Debug.LogException(exception);
            return false;
        }
    }
}
~~~

**Đoạn này chỉ là phần đầu của cùng class.** Các method coroutine ở mục tiếp theo **đặt trong class `AddressableSceneCoordinator`**, không tạo thêm một class trùng tên hay dán sau dấu ngoặc đóng mà không điều chỉnh. Khi ghép vào file, đặt tất cả methods dưới cùng một class và một cặp ngoặc nhọn bao ngoài.

### EnterGameplayRoutine — giai đoạn size và download

~~~csharp
// Các method này thuộc AddressableSceneCoordinator.

private IEnumerator EnterGameplayRoutine()
{
    busy = true;
    bootstrapMenuRoot.SetActive(false);
    overlay.Begin("Đang kiểm tra dữ liệu...");

    // Cả scene và Player prefab cần có dependencies.
    var keys = new List<object>
    {
        gameplaySceneKey,
        playerPrefabKey
    };

    // Cast IEnumerable để chọn overload chung của các
    // dòng Addressables hiện hành và tránh overload cũ.
    var sizeOperation = Addressables.GetDownloadSizeAsync(
        (System.Collections.IEnumerable)keys);

    while (!sizeOperation.IsDone)
    {
        overlay.Report(0.02f, "Đang kiểm tra bộ nhớ đệm...");
        yield return null;
    }

    bool sizeOk =
        sizeOperation.Status == AsyncOperationStatus.Succeeded;

    long downloadSize = sizeOk
        ? sizeOperation.Result
        : 0L;

    if (sizeOperation.IsValid())
        Addressables.Release(sizeOperation);

    if (!sizeOk)
    {
        Fail("catalog/size", "GetDownloadSizeAsync failed");
        yield break;
    }

    overlay.Report(0.05f, "Đã kiểm tra dữ liệu");

    if (downloadSize > 0L)
    {
        // Các keys được hợp nhất để preload dependencies.
        // Giữ autoReleaseHandle=false cho đến khi đọc xong status.
        AsyncOperationHandle downloadOperation =
            Addressables.DownloadDependenciesAsync(
                (System.Collections.IEnumerable)keys,
                Addressables.MergeMode.Union,
                false);

        while (!downloadOperation.IsDone)
        {
            var status = downloadOperation.GetDownloadStatus();

            float fraction = status.TotalBytes > 0L
                ? status.Percent
                : downloadOperation.PercentComplete;

            overlay.Report(
                TransitionProgress.Stage(0.05f, 0.60f, fraction),
                "Đang tải tài nguyên...");

            overlay.SetDownloadedBytes(
                status.DownloadedBytes,
                status.TotalBytes);

            yield return null;
        }

        bool downloadOk =
            downloadOperation.Status ==
            AsyncOperationStatus.Succeeded;

        // Không giữ handle preload trong lúc tải scene.
        if (downloadOperation.IsValid())
            Addressables.Release(downloadOperation);

        if (!downloadOk)
        {
            Fail("download", "DownloadDependenciesAsync failed");
            yield break;
        }
    }
    else
    {
        overlay.SetDownloadedBytes(0L, 0L);
    }

    overlay.Report(
        0.60f, "Đang nạp màn chơi...");

    // Phần tiếp theo được ghép ngay bên dưới.
    yield return LoadSceneAndPlayerRoutine();
}
~~~

### Tại sao giải phóng preload trước khi load scene?

Với các dòng Addressables hiện đại, `DownloadDependenciesAsync` cung cấp một handle có reference tới dependencies khi đang preload. Sau khi download xong cần **release handle preload theo contract**, rồi để `LoadSceneAsync` / `InstantiateAsync` có handle riêng quản lý resource lifecycle thực của scene/instance. Release preload **không xóa disk cache**.

**Giới hạn phiên bản:** Trong project thực, cần kiểm API `GetDownloadSizeAsync(IEnumerable)` và `DownloadDependenciesAsync(IEnumerable, MergeMode, bool)` của Addressables đã khóa trong packages-lock. Nếu package không có overload đó, điều chỉnh wrapper theo tài liệu package, không sửa quyền sở hữu để “chạy được”.

## 14. Coordinator: tải scene Additive và Player prefab

Phần sau được gọi từ `EnterGameplayRoutine` trong cùng `AddressableSceneCoordinator`.

~~~csharp
// Cùng class AddressableSceneCoordinator.

private IEnumerator LoadSceneAndPlayerRoutine()
{
    AsyncOperationHandle<SceneInstance> sceneOperation =
        Addressables.LoadSceneAsync(
            gameplaySceneKey,
            LoadSceneMode.Additive,
            true); // activateOnLoad = true

    while (!sceneOperation.IsDone)
    {
        overlay.Report(
            TransitionProgress.Stage(
                0.60f, 0.85f,
                sceneOperation.PercentComplete),
            "Đang nạp màn chơi...");

        yield return null;
    }

    if (sceneOperation.Status !=
        AsyncOperationStatus.Succeeded)
    {
        // Scene load thất bại: không giữ handle fail.
        if (sceneOperation.IsValid())
            Addressables.Release(sceneOperation);

        Fail("scene", "LoadSceneAsync failed");
        yield break;
    }

    Scene newScene = sceneOperation.Result.Scene;

    if (!newScene.IsValid() || !newScene.isLoaded)
    {
        // Load op đã trả Succeeded nhưng không có Scene
        // loaded/activated để UnloadSceneAsync.
        if (sceneOperation.IsValid())
            Addressables.Release(sceneOperation);

        Fail("scene", "Loaded Scene is invalid");
        yield break;
    }

    GameplayEntryPoints entry =
        FindEntryPoints(newScene);

    if (entry == null || !entry.IsConfigured)
    {
        yield return UnloadPendingScene(sceneOperation);
        Fail("entrypoints", "Missing GameplayEntryPoints");
        yield break;
    }

    overlay.Report(0.85f, "Đang chuẩn bị nhân vật...");

    AsyncOperationHandle<GameObject> playerOperation =
        Addressables.InstantiateAsync(
            playerPrefabKey,
            entry.SpawnPoint.position,
            entry.SpawnPoint.rotation,
            entry.PlayerParent,
            true); // trackHandle = true

    while (!playerOperation.IsDone)
    {
        overlay.Report(
            TransitionProgress.Stage(
                0.85f, 0.95f,
                playerOperation.PercentComplete),
            "Đang khởi tạo nhân vật...");

        yield return null;
    }

    if (playerOperation.Status !=
            AsyncOperationStatus.Succeeded ||
        playerOperation.Result == null)
    {
        if (playerOperation.IsValid())
            Addressables.Release(playerOperation);

        yield return UnloadPendingScene(sceneOperation);
        Fail("player", "InstantiateAsync failed");
        yield break;
    }

    // Vẫn đang ở Bootstrap (hoặc một scene cũ).
    // Chỉ chuyển current sau khi cả scene và player hợp lệ.
    bool setActive = SceneManager.SetActiveScene(newScene);

    if (!setActive || !TryActivateGameplay(entry))
    {
        SceneManager.SetActiveScene(bootstrapScene);

        Addressables.ReleaseInstance(playerOperation);
        yield return UnloadPendingScene(sceneOperation);

        Fail("activate", "Could not activate gameplay");
        yield break;
    }

    // COMMIT: coordinator giữ cả hai handles cho tới khi exit.
    loadedSceneHandle = sceneOperation;
    spawnedPlayerHandle = playerOperation;
    gameplayLoaded = true;
    busy = false;

    overlay.Finish();
}
~~~

### Vì sao sử dụng `activateOnLoad=true`?

Mẫu cần kiểm `GameplayEntryPoints` và tạo Player **sau khi scene đã loaded và activated**. Ta dùng `GameplayRoot inactive` để trì hoãn gameplay logic, trong khi Loading Overlay che giai đoạn setup.

Nếu dùng `activateOnLoad=false`, cần gọi `SceneInstance.ActivateAsync()` ở thời điểm chủ động và chờ operation đó. Trong một số tình huống Unity có giới hạn về chuỗi async scene operations trước khi scene được activate; **không preload scene rồi để mãi chưa activate** mà lại chờ các thao tác scene khác theo cách có thể gây kẹt. Hai cách đều hợp lệ tùy nhu cầu, nhưng ví dụ này cố ý chọn cách có thứ tự dễ kiểm thử.

### Lưu ý về trạng thái Ready

`TryActivateGameplay` kiểm được entrypoint và bật gameplay root. Trong sản phẩm, **Ready gate** còn cần các điều kiện khác (restore save, bind camera, UI/HUD, initial network snapshot, player input ready). Đừng gọi `overlay.Finish` nếu các dịch vụ bắt buộc đó còn đang pending. Thêm một state `WaitingForGameplayReady` và only-commit-on-ready nếu ứng dụng phức tạp hơn.

### Khi Player là Addressable prefab

- `InstantiateAsync` khác `LoadAssetAsync<GameObject>`: nó tạo một instance riêng.
- Với `trackHandle=true`, coordinator giữ handle và giải phóng bằng `Addressables.ReleaseInstance(playerOperation)`.
- Child Player được parent dưới `GameplayRoot` đang inactive; chỉ khi `ActivateGameplay` thì gameplay scripts được bật.
- Nếu prefab chứa `PlayerInput`, physics, camera target hoặc audio, chúng phải sẵn sàng theo contract trước khi bật gameplay.
- Với game multiplayer, Player spawn có thể do server/session quyết định; không tự instantiate local networked player chỉ vì scene load xong.

## 15. Coordinator: rollback, Retry và quay về menu

Trong một coroutine chuyển scene, có thể thất bại **sau khi scene đã loaded** nhưng trước khi có Player. Nếu chỉ báo lỗi và giữ scene trong bộ nhớ, Retry lần sau sẽ có một scene cũ chưa được dọn, dẫn đến duplicate cameras/AudioListeners, tài nguyên giữ lâu và lỗi state.

### Dọn scene vừa tạo nhưng chưa commit

~~~csharp
// Cùng class AddressableSceneCoordinator.

private IEnumerator UnloadPendingScene(
    AsyncOperationHandle<SceneInstance> sceneOperation)
{
    if (!sceneOperation.IsValid())
        yield break;

    // Trả active scene về Bootstrap nếu cần.
    if (bootstrapScene.IsValid() && bootstrapScene.isLoaded)
        SceneManager.SetActiveScene(bootstrapScene);

    // autoReleaseHandle=true: operation handles được
    // Addressables quản lý và tự release sau unload.
    var unloadOperation =
        Addressables.UnloadSceneAsync(
            sceneOperation,
            true);

    // Một handle auto-released có thể trở nên invalid
    // ngay khi hoàn tất: kiểm IsValid trước IsDone.
    while (unloadOperation.IsValid() &&
           !unloadOperation.IsDone)
    {
        overlay.Report(
            0.90f, "Đang dọn màn chưa hoàn tất...");
        yield return null;
    }
}
~~~

**Không dùng `Addressables.Release(sceneOperation)` thay `UnloadSceneAsync` cho một scene đã tải/activate thành công.** Đường unload phải được ghép đúng theo cách scene đã được nạp. Một failed load handle và một successful loaded scene có **quy tắc cleanup khác nhau**.

### ReturnRoutine: trở lại Bootstrap

~~~csharp
// Cùng class AddressableSceneCoordinator.

private IEnumerator ReturnRoutine()
{
    busy = true;
    overlay.Begin("Đang trở về menu...");

    // Tránh active scene bị unload.
    if (bootstrapScene.IsValid() && bootstrapScene.isLoaded)
        SceneManager.SetActiveScene(bootstrapScene);

    if (spawnedPlayerHandle.IsValid())
    {
        Addressables.ReleaseInstance(spawnedPlayerHandle);
    }

    spawnedPlayerHandle = default;

    overlay.Report(
        0.40f, "Đang giải phóng màn chơi...");

    if (loadedSceneHandle.IsValid())
    {
        var unloadOperation =
            Addressables.UnloadSceneAsync(
                loadedSceneHandle,
                true);

        while (unloadOperation.IsValid() &&
               !unloadOperation.IsDone)
        {
            overlay.Report(
                TransitionProgress.Stage(
                    0.40f, 0.95f,
                    unloadOperation.PercentComplete),
                "Đang đóng màn chơi...");

            yield return null;
        }
    }

    loadedSceneHandle = default;
    gameplayLoaded = false;

    bootstrapMenuRoot.SetActive(true);
    busy = false;
    overlay.Finish();
}
~~~

### Quy tắc dọn khi lỗi

| Điểm lỗi | Có download handle? | Scene handle? | Player instance? | Cleanup |
| --- | --- | --- | --- | --- |
| GetDownloadSize fail | Size handle | Không | Không | Release size handle |
| Download fail | Download handle | Không | Không | Release download handle |
| LoadScene fail | Không | Failed handle | Không | Release failed scene handle |
| Missing entrypoint | Không | Successful scene | Không | `UnloadSceneAsync` |
| Instantiate fail | Không | Successful scene | Failed instance handle | Release failed instance handle; unload scene |
| SetActive/Ready fail | Không | Successful scene | Successful instance | ReleaseInstance; unload scene |
| Return to Bootstrap | Không | Committed scene | Committed instance | ReleaseInstance; UnloadSceneAsync |

**Không giữ Player instance lại sau khi unload scene để “dùng lần sau” nếu nó phụ thuộc scene bundles**. Nếu game cần nhân vật sống xuyên scene, quản lý lifetime của prefab assets và owner riêng; cần một kiến trúc khác, không tùy tiện gọi `DontDestroyOnLoad` trên object sinh từ scene khi bundle của nó sắp được release.

### Retry

Nút Retry gọi `RetryGameplay`. Nó chỉ hoạt động khi `busy=false` và `gameplayLoaded=false`. Khi có lỗi sau khi nạp scene, coroutine đã chờ cleanup trước khi gọi `Fail`; vì vậy Retry không bắt đầu trong lúc old scene chưa unload.

**Không đặt Retry tự động vô hạn** khi CDN đang lỗi. Có thể thêm backoff (ví dụ số lần thử tối đa và thời gian chờ tăng), thông báo offline, nút quay về menu và khả năng hủy. Hãy giới hạn log spam và không báo lỗi nội bộ có URL chứa token ra UI.

## 16. Một lưu ý về mã ví dụ và phạm vi sản xuất

Ba đoạn method của coordinator đã được chia ra theo mục để dễ theo dõi. Khi đưa vào Unity:

1. Gộp `EnterGameplayRoutine`, `LoadSceneAndPlayerRoutine`, `UnloadPendingScene` và `ReturnRoutine` **vào cùng class `AddressableSceneCoordinator` ở mục 13**.
2. Nếu bản mẫu dùng Unity uGUI và Addressables, hãy đặt trong assembly có reference tới các assemblies/packages đó.
3. Compile theo Unity/Addressables package version thật; nếu overload khác, sửa wrapper theo tài liệu package.
4. Không cho Bootstrap scene unload trong lúc transition đang chạy.
5. Tránh gọi `StopAllCoroutines` như một cách “hủy Addressables operation”. Ngừng coroutine **không bảo đảm hủy download/load native**, và handles có thể bị mất owner.
6. Nếu app buộc shutdown/unload Bootstrap khi operation còn pending, bổ sung **request cancellation flag + cleanup tiếp tục sau IsDone**, hoặc service có lifetime cao hơn; không giải phóng handle khi operation vẫn đang dùng.
7. Một exception phát sinh bất ngờ trong code custom có thể làm coroutine dừng trước đoạn cleanup. Production nên có transaction scope/state-machine có **idempotent cleanup và error channel**, cùng unit/integration tests fault-injection.
8. `TryActivateGameplay` trong mẫu có thể thất bại giữa lúc bật vài components. Những side effects ngoài scene (network/session/global state) phải có **explicit rollback**; unload scene một mình không hoàn tác giao dịch backend.
9. `SetActiveScene` và camera readiness thuộc main thread. Đừng chuyển chúng vào `Task.Run` để “nhanh hơn”.
10. Nếu mọi thao tác async hoàn tất quá nhanh khi cache ấm, UI có thể chỉ hiện một frame; đây không phải bug. Có thể dùng transition animation có thời lượng tối thiểu **do UX lựa chọn**, nhưng không giả mạo tiến độ tải.
11. Mẫu chưa kiểm được **unload operation thất bại** nếu handle tự release trước lúc đọc Status. Production phải xác minh scene không còn loaded sau cleanup, giữ error state và **chặn Retry** nếu scene chưa unload; không cho chạy transition mới khi tài nguyên cũ chưa được dọn.

**Quan trọng về compilation:** C# chỉ cho phép `yield return` trong các khối điều khiển coroutine hợp lệ. Đừng bọc toàn bộ trình tự trong `try/catch` có chứa `yield return`; C# không cho `yield` nằm trong `try` có `catch`. Nếu cần bắt exceptions đồng bộ, tách chúng ra thành các helper không `yield`, hoặc tổ chức scope có `try/finally` phù hợp rồi thiết kế async cleanup riêng.

## 17. Nâng cấp thành một màn hình chuyển giữa nhiều scene

Mẫu trên là **Bootstrap → Harbor → Bootstrap**. Một trò chơi nhiều màn có thể phát triển một `TransitionRequest` tách khỏi UI và scene-specific code.

### TransitionRequest và routes

~~~csharp
using System;

[Serializable]
public sealed class TransitionRequest
{
    public string RouteId;
    public string SceneKey;
    public string PlayerPrefabKey;
    public string CheckpointId;
    public bool RequiresPlayer;
}
~~~

Ví dụ:

| Route | Scene key | Prefab key | Hành động |
| --- | --- | --- | --- |
| `main-menu` | `scene.menu` | Không | Bật menu UI |
| `harbor` | `scene.harbor` | `actor.player` | Tải màn và spawn Player |
| `forest` | `scene.forest` | `actor.player` | Tải màn khác và phục hồi checkpoint |
| `boss` | `scene.boss` | `actor.player` | Tải boss assets và state |

### Quy trình chuyển Harbor → Forest an toàn

~~~mermaid
flowchart TD
    A[Harbor đang chạy] --> B[Show persistent overlay]
    B --> C[Block player input and new transitions]
    C --> D[Preload Forest dependencies]
    D --> E[Load Forest Additive]
    E --> F[Resolve Forest checkpoint and Player]
    F --> G{Forest ready?}
    G -- Không --> H[Unload Forest; keep Harbor]
    G -- Có --> I[Commit active scene to Forest]
    I --> J[Release Harbor Player and unload Harbor]
    J --> K[Show Forest; hide overlay]
~~~

**Đánh đổi bộ nhớ:** trong khoảng thời gian C–J, cả Harbor và Forest có thể cùng ở RAM. Nếu peak memory vượt ngân sách thiết bị, có thể chọn `Unload old → LoadingScene → Load new` với một checkpoint/snapshot và recovery flow khác. Cả hai phương án đều cần thử **crash khi chuyển, offline, missing bundles và quay lại menu**.

### Khi nào dùng `LoadSceneMode.Single`?

- Scene không cần giữ lại đồng thời.
- Đã có một bootstrap/service UI sống qua scene switching bằng một ownership phù hợp (ví dụ `DontDestroyOnLoad` với guard và tài nguyên riêng).
- Không cần rollback bằng cách giữ scene cũ.
- Peak memory quan trọng hơn trải nghiệm chuyển liền mạch.
- Đã kiểm scene lifecycle và Addressables handle semantics ở project thật.

**Single không mặc định tốt hay xấu hơn Additive**. Nó làm biến đổi vòng đời, khả năng rollback và thời điểm unload assets, vì vậy phải thiết kế lại UI owner/handle lifetime tương ứng.

## 18. Trạng thái UI và gameplay khi bấm Back/Cancel

Một nút `Cancel` không tự dừng mọi hoạt động bất đồng bộ. Trong Addressables, khi load đã được khởi chạy, không phải operation nào cũng có cách cancel trực tiếp hay trả ngay tài nguyên.

### Đúng về mặt UX và resource ownership

1. User chọn Cancel trong khi đang Download/Load.
2. Coordinator đặt `cancelRequested=true`, khóa các thao tác mới, UI hiện “Đang dừng…”.
3. Operation vẫn được **theo dõi tới khi hoàn tất/đủ điều kiện cleanup**; không quên handle.
4. Không spawn Player nếu cancel đã được yêu cầu.
5. Nếu scene đã load, `UnloadSceneAsync`; nếu instance đã tạo, `ReleaseInstance`.
6. Chỉ sau cleanup mới đưa về menu và cho phép request mới.

### Tránh các cách hủy sai

- `StopCoroutine(loadRoutine)` rồi bỏ qua handle đang chạy.
- `Addressables.Release(sceneHandle)` trong khi scene vẫn nạp/activate.
- Gọi `Addressables.ClearDependencyCacheAsync` để “hủy tải” giữa các operation.
- Đóng Canvas mà không chặn gameplay input.
- Bật nút Retry khi cleanup scene cũ chưa xong.
- Cho người chơi spam nút Play/Back tạo nhiều `LoadSceneAsync` cho cùng scene.

### Một state machine cho Cancel

~~~text
Idle
  -> Downloading
      -> CancelRequested
          -> WaitingForOperationSettlement
              -> CleanupPartial
                  -> Idle

Downloading
  -> LoadScene
      -> PreparePlayer
          -> Ready

Any stage
  -> Failed
      -> CleanupPartial
          -> RetryReady
~~~

Mẫu code ở mục 13–15 minh họa Retry và Return ở trạng thái ổn định, **chưa triển khai nút Cancel giữa operation**. Không đánh dấu Cancel support = PASS cho đến khi thêm logic theo state machine này và kiểm các race.

## 19. Addressables remote content, catalog và disk cache

Dynamic loading thực tế thường chạy với nội dung được cập nhật sau khi Unity Player đã phát hành. Ngoài binary version, cần biết **catalog/content revision** đang được dùng.

### Các trường hợp vận hành khác nhau

| Tình huống | Điều cần kiểm |
| --- | --- |
| Cài mới, chưa cache | CDN/path hoạt động, total bytes và download status hợp lệ |
| Mở lại, cache ấm | Download size có thể là 0; scene vẫn load |
| Catalog cập nhật, prefab đổi | Key/dep hash/cached bundle có đồng nhất? |
| CDN 404 hoặc 403 | Failure state và retry; không crash loop |
| CDN trả dữ liệu hỏng | Integrity/hash error được nhận diện |
| Bị offline sau khi download một phần | Không báo Ready; recovery theo cache |
| URL query/version đổi | Cache key/revision có thể thay, đo network |
| WebGL | Serving headers/compression/IndexedDB/cache/browser limits |
| Mobile | Storage quota, đổi kết nối Wi‑Fi/cellular, app background |
| Content bị thu hồi | Client cũ có còn catalog và bundles tương thích? |

### Không cập nhật catalog tùy tiện giữa scene switch

Một content catalog có thể thay locations/asset references, trong khi scene và prefab hiện đang được tải. Với Addressables catalog update, việc thực hiện `CheckForCatalogUpdates`/`UpdateCatalogs` nên thuộc **content lifecycle owner**, theo policy package và release, tránh cập nhật catalog đồng thời với scene transition đang giữ handles mà không kiểm dependency lifetime.

Quy trình đề xuất:

1. Xác định current Player build ID, Addressables catalog/content revision.
2. Thỏa chính sách minimum supported client trước khi mở nội dung mới.
3. Chạy kiểm catalog update tại một **điểm an toàn** (bootstrap/menu, không đang unload scenes).
4. Khóa transition trong lúc update catalog nếu contract yêu cầu.
5. Sau update, tính download size/resolve keys theo catalog mới.
6. Không xóa bundles cũ khi còn scene/instances dùng.
7. Chỉ khi không còn handles tham chiếu, mới làm cache cleanup theo budget.
8. Ghi content revision vào diagnostics để lần sau tái hiện lỗi.

### Content update không nhất thiết là app update

Player `2.1.0` có thể tải catalog B trong khi trước đó dùng catalog A. Vì vậy game phải chứng minh prefab/scene B **vẫn tương thích với code đang chạy**, hoặc chặn update và yêu cầu nâng cấp binary. Một lỗi load chỉ sau catalog update **không được quy ngay cho Unity code** nếu chưa kiểm CDN/hash/AssetBundle state.

## 20. Performance và peak memory trong chuyển scene

Tải động giảm dung lượng chứa sẵn hoặc tránh giữ mọi asset trong RAM, nhưng không tự bảo đảm chuyển scene mượt. Trong lúc chuyển, một số công việc có thể diễn ra trên main thread: deserialize GameObjects, `Awake`/`OnEnable`, instantiate prefab, bind textures/materials, shader warmup, layout UI.

| Giai đoạn | Nguy cơ giật hoặc tăng RAM |
| --- | --- |
| Check/download | Network/IO, ít liên quan GPU nhưng có overhead |
| Load AssetBundles | Giải nén, asset references, memory staging |
| Scene load/activation | Deserialization, scripting lifecycle |
| Instantiate Player | MonoBehaviour initialization, Animator, materials |
| First visible frame | Shader compilation/variants, asset upload GPU |
| Old scene unload | Cleanup, reference counts, `UnloadUnusedAssets` nếu dùng |
| Retry repeated | Handles bị giữ, duplicate objects, memory leaks |

### Đo trong Player, không chỉ Editor

- `p50/p95/p99 frame time` của 10 giây trước, trong và sau transition.
- Peak resident/native/managed/graphics memory, theo công cụ platform.
- Byte download và tổng thời gian download trên mạng có giới hạn.
- `SceneLoadDuration`, `PlayerInstantiateDuration` và `TimeToInteractive`.
- `AsyncOperationHandle` còn sống và AssetBundle ref counts sau 10–20 chu kỳ.
- First-frame spikes vì shader/texture upload.
- Số `AudioListener`, camera/`CinemachineBrain`, GameObject và EventSystem sau reload.
- Trạng thái pin/nhiệt nếu thiết bị cung cấp, nhưng **không quy frame time tăng cho nhiệt chỉ vì thấy thời gian tăng**.

### Công thức gợi ý cho “time to interactive”

\[
T_{\text{interactive}}
= t(\text{gameplay input accepted})
- t(\text{user pressed Play}).
\]

Đây không phải chỉ thời gian download hay `LoadSceneAsync`. Một scene load xong sau 2 giây nhưng phải chờ thêm 4 giây để Player/network/save được chuẩn bị thì **TimeToInteractive = 6 giây**, không phải 2.

## 21. Unit tests cho progress và readiness gate

Để không đợi CDN/Unity Player trong mỗi vòng phát triển, tách **quy tắc chuyển state và hiển thị progress** khỏi Addressables.

### TransitionReadyGate.cs

~~~csharp
public enum TransitionFailure
{
    None,
    MissingScene,
    MissingEntryPoints,
    MissingPlayer,
    GameplayNotReady
}

public static class TransitionReadyGate
{
    public static TransitionFailure Evaluate(
        bool sceneLoaded,
        bool entryPointsValid,
        bool playerValid,
        bool gameplayReady)
    {
        if (!sceneLoaded)
            return TransitionFailure.MissingScene;

        if (!entryPointsValid)
            return TransitionFailure.MissingEntryPoints;

        if (!playerValid)
            return TransitionFailure.MissingPlayer;

        if (!gameplayReady)
            return TransitionFailure.GameplayNotReady;

        return TransitionFailure.None;
    }
}
~~~

### TransitionRulesTests.cs

~~~csharp
using NUnit.Framework;

public sealed class TransitionRulesTests
{
    [Test]
    public void ProgressStage_ProducesExpectedWeighting()
    {
        float progress = TransitionProgress.Stage(
            0.05f, 0.60f, 0.5f);

        Assert.AreEqual(
            0.325f, progress, 0.00001f);
    }

    [Test]
    public void ProgressWithinOneTransition_NeverDecreases()
    {
        float old = 0.72f;
        float next = TransitionProgress.Monotonic(
            old, 0.65f);

        Assert.AreEqual(
            0.72f, next, 0.00001f);
    }

    [Test]
    public void SceneLoadedButPlayerMissing_IsNotReady()
    {
        TransitionFailure failure =
            TransitionReadyGate.Evaluate(
                true, true, false, false);

        Assert.AreEqual(
            TransitionFailure.MissingPlayer,
            failure);
    }

    [Test]
    public void AllConditionsMet_IsReady()
    {
        Assert.AreEqual(
            TransitionFailure.None,
            TransitionReadyGate.Evaluate(
                true, true, true, true));
    }
}
~~~

### Giới hạn của unit tests

- `TransitionReadyGate` chỉ kiểm booleans, **không tự phát hiện** scene handle đã release hoặc Player instance bị Destroy.
- Test progress không chứng minh `GetDownloadStatus` lấy dữ liệu đúng trên CDN.
- Test không kiểm UI Canvas thực có hiển thị/nhận nút Retry được.
- Test không xác minh làm sạch AssetBundle refs hay memory sau unload.
- Các ca đó cần PlayMode/Player smoke và fault-injection tests.

**Nếu production có more than one transition**, nên có một `transitionId/generation` để callback/request cũ không ghi đè kết quả của lần chuyển mới. Trong mẫu, `busy` ngăn transition đồng thời nhưng **chưa giải quyết trường hợp owner bị hủy ngoài contract**.


## 22. Ma trận kiểm thử trước khi gọi transition flow hoàn tất

Mỗi test cần gắn **build ID, Unity Editor version, Addressables package version, catalog revision, target OS/device và trạng thái cache**. Không trộn kết quả của Editor Asset Database với kết quả Player đang tải remote bundles.

| Test ID | Tình huống | Kết quả cần chứng minh |
| --- | --- | --- |
| **I01** | Mở Bootstrap lần đầu | Loading Overlay ẩn; menu tương tác được |
| **I02** | Nhấn Play một lần | Một transition; overlay bật ngay |
| **I03** | Nhấn Play hai lần nhanh | Không tạo hai scene loads |
| **I04** | Cache lạnh, remote hợp lệ | Đo byte/tốc độ; tải thành công |
| **I05** | Cache ấm, download size 0 | Không giả download; scene vẫn load |
| **I06** | Scene đã download nhưng chưa instantiate Player | UI chưa báo Ready |
| **I07** | EntryPoints thiếu/missing SpawnPoint | Unload scene mới, menu + Retry dùng được |
| **I08** | Player prefab address không tồn tại | Không để lại scene mới; Retry đúng |
| **I09** | CDN mất mạng giữa Download | Thông báo lỗi; handle preload được release |
| **I10** | CDN chậm hoặc trả 404 | Không kẹt im lặng; UX có Retry |
| **I11** | Một bundle cached nhưng scene cần bundle mới | Chỉ tải dependencies thiếu |
| **I12** | Trở lại menu khi gameplay ổn định | ReleaseInstance + UnloadSceneAsync |
| **I13** | Vào và thoát 20 vòng | Không tăng ref count/memory liên tục |
| **I14** | Gameplay Root inactive trong lúc setup | Không spawn AI/timer trước Ready |
| **I15** | Player có Animator/CharacterController | Không thiếu references sau Activate |
| **I16** | Menu camera + gameplay camera | Không có hai AudioListeners hoạt động cùng lúc |
| **I17** | Ứng dụng về nền khi download | Khi quay lại, state/handle vẫn hợp lệ |
| **I18** | Kill process giữa download | Khởi động lại không mất menu/save |
| **I19** | Không đủ bộ nhớ khi load 2 scene | Ghi peak memory/failure; không đoán nguyên nhân |
| **I20** | Addressables remote catalog đổi | Scene/Prefab revision đúng hoặc fail rõ |
| **I21** | WebGL reload browser, cache trống | MIME/Content-Encoding/cache đúng |
| **I22** | Android/iOS Player Release | Load, retry và cleanup đúng sandbox |
| **I23** | Thử Cancel giữa operation (sau khi bổ sung) | Cleanup đầy đủ, không mất handle owner |
| **I24** | Chuyển Harbor sang Forest bằng Additive | Commit mới trước unload cũ hoặc theo budget được duyệt |

### Ba tuyến kiểm thử có mục tiêu khác nhau

- **EditMode/Unit:** progress math, gating rules, route/config validation.
- **PlayMode:** UI thật, scene lifecycle, callback/handle owner, thiếu entrypoint, prefab instantiation.
- **Player trên thiết bị:** CDN, disk cache, compression/headers, low memory, background/restart, IL2CPP, GPU/CPU frame spikes.

**Không dùng một trường hợp PASS để đánh dấu cả ba tuyến.** Ví dụ EditMode test `TransitionReadyGate` PASS chỉ bảo đảm logic booleans; nó không đo được cache của Android Player.

## 23. Bài thực hành tổng hợp: chuyển vào Bến cảng với tài nguyên động

### Đề bài

Tạo một prototype `Harbor Quest` gồm `Bootstrap` và `scene.harbor`. Bootstrap có nút **Bắt đầu**, Loading Overlay với text/slider và nút **Thử lại**. Scene `scene.harbor` có một `GameplayEntryPoints`, `GameplayRoot` inactive, `SpawnPoint` và camera gameplay. Player prefab có address `actor.player`.

Giả sử trong một lần **cache lạnh** cần tải **32 MiB** dependencies cho scene + Player. Trong một thời điểm quan sát, thiết bị đã tải **17 MiB**. UI sử dụng phân đoạn **5–60%** cho download, **60–85%** cho load scene và **85–95%** cho Player instantiation. Cả 32 MiB và 17 MiB là **giá trị giả lập để tính**, không phải số đo thực.

### Thông số bài tập

| Thuộc tính | Giá trị |
| --- | --- |
| Bootstrap scene | Có trong Build Profiles/Scenes in Build |
| Gameplay scene key | `scene.harbor` |
| Player prefab key | `actor.player` |
| Scene loading | `Additive`, `activateOnLoad=true` |
| GameplayRoot | Inactive trước transition |
| Loading UI | uGUI Screen Space Overlay |
| Cache lạnh | 32 MiB dependencies giả lập |
| Đã tải tại một thời điểm | 17 MiB |
| Phân đoạn download | 5–60% của UI |
| Phân đoạn load scene | 60–85% |
| Phân đoạn instantiate | 85–95% |
| Số vòng vào/thoát | **20** |
| Goal | Không báo Ready trước khi Player và scene sẵn sàng |
| Dạng báo cáo | Ghi PASS / FAIL / BLOCKED / NOT_TESTED |

### Phần A — Tạo cấu trúc

1. Cài Addressables phiên bản phù hợp Unity Editor.
2. Giữ `Bootstrap` trong Build Settings/Build Profiles làm startup scene.
3. Tạo `scene.harbor` là Addressable scene, gán đúng key.
4. Tạo Player prefab `actor.player`, đủ prefab scripts/references theo gameplay.
5. Trong gameplay scene, tạo active root có `GameplayEntryPoints`.
6. Đặt `GameplayRoot` **inactive** trong editor; đặt `SpawnPoint` và các scripts cần Player dưới root này.
7. Đặt Loading Overlay Canvas dưới Bootstrap, **không** dưới menu root bị tắt.
8. Đặt EventSystem, coordinator và overlay owner trong bootstrap lifetime ổn định để Retry nhận click.
9. Thêm `LoadingOverlay`, `TransitionProgress`, `GameplayEntryPoints` và gộp các method của `AddressableSceneCoordinator` vào cùng class.
10. Gắn `StartButton.OnClick → BeginGameplay` và `RetryButton.OnClick → RetryGameplay`.
11. Gắn `ReturnButton` ở gameplay vào `ReturnToBootstrap` qua một routing reference do bootstrap cung cấp; tránh tham chiếu một object khác scene không được quản lý.
12. Build Addressables content đúng profile và kiểm địa chỉ remote/local ở Player.

### Phần B — Quan sát lần tải đầu

13. Cài mới trên môi trường thử hoặc xóa đúng cache được phép theo test plan để có **cold cache**.
14. Nhấn Play; ghi timestamp bắt đầu và trạng thái từng giai đoạn.
15. Khi đang tải, đối chiếu `DownloadedBytes` và `TotalBytes` thực, không dùng `PercentComplete` như số byte.
16. Với dữ kiện giả lập 17/32 MiB, tính phần trăm byte và phần trăm UI.
17. Khi download đủ bytes, xác nhận UI đổi sang **Đang nạp màn chơi**, không lập tức báo Ready.
18. Đợi `LoadSceneAsync` thành công, tìm `GameplayEntryPoints` và instantiate Player.
19. Xác nhận camera/gameplay root sẵn sàng; UI mới được phép hiển thị 100% rồi ẩn.
20. Bấm Return để release Player và unload gameplay scene.
21. Vào lại màn chơi với **warm cache**, ghi số byte phải tải mới và thời gian còn lại.

### Phần C — Bơm lỗi có chủ đích

22. Thử sai `actor.player`: kết quả phải là **Failure/Retry**, không giữ scene rác.
23. Bỏ `GameplayEntryPoints` ở scene thử: coordinator phát hiện và unload.
24. Ngắt mạng trước/lúc download remote; kiểm lỗi, không để `busy` khóa vĩnh viễn.
25. Khi offline nhưng tất cả content đã cache, kiểm game có tải được hay không theo catalog/network policy; **không tự giả định offline luôn thành công**.
26. Nhấn Play liên tục; phải chỉ còn một transition.
27. Quay về menu rồi vào lại **20 vòng**, đo memory/refs/cameras/audio listeners.
28. Trên mobile, đưa app vào background trong Download; kiểm resume state theo OS.
29. Nếu có remote catalog update, thử phiên bản bundle khác và ghi content revision trước/sau.
30. Kiểm Player build, không chỉ Editor.

### Bảng ghi kết quả

| Kiểm thử | Kết quả kỳ vọng | Kết quả đo |
| --- | --- | --- |
| Bootstrap có menu/overlay | UI sống độc lập gameplay | … |
| Start khi cache lạnh | Download size báo đúng theo catalog | … |
| 17/32 MiB | 53,125% byte đã tải | *Tính ở tự đối chiếu* |
| Trọng số UI download | 34,21875% tổng thanh giả định | *Tính ở tự đối chiếu* |
| Download hoàn thành | UI đạt tối đa 60% của giai đoạn này | … |
| Load scene thành công | Đã active, đúng GameplayEntryPoints | … |
| Instantiate Player | Instance đúng scene/spawn | … |
| Gameplay Ready | Input/camera/root sẵn sàng | … |
| Prefab key sai | Error + Retry, không orphan handle | … |
| Scene entrypoint sai | Rollback về menu | … |
| CDN offline | Không báo Ready giả | … |
| Warm cache | Không giả tải byte mới | … |
| 20 lần vào/thoát | Không leak scene/camera/handle | … |
| Player build trên target | Scene/UI/cache hoạt động thực | … |

Dấu “…” nghĩa là **chưa được kiểm thử**. Cột công thức chỉ yêu cầu tự tính trên số liệu bài, **không phải màn hình đã được đo thực tế**.

### Tự đối chiếu phép tính

Với dữ kiện giả lập:

\[
\mathrm{DownloadPercent}
=\frac{17}{32}\times100\%
=53,125\%.
\]

Giai đoạn download chiếm **55 điểm phần trăm** của UI (từ 5% tới 60%), nên:

\[
\mathrm{DisplayedPercent}
=5\%+55\%\times\frac{17}{32}
=34,21875\%.
\]

Làm tròn một chữ số thập phân → **34,2%** trên thanh tiến độ tổng thể minh họa. Đừng ghi “đã tải 34,2% số byte”; lượng byte đã tải là **53,125%**. Hai số đo phản ánh **hai đại lượng khác nhau**.

### Tự đối chiếu luồng lỗi

- Sai Player address **sau khi scene đã tải** → release failed instantiate handle, unload scene tạm và giữ Bootstrap UI.
- Scene load thành công nhưng `GameplayEntryPoints` thiếu → chưa Ready, phải unload.
- Download bị lỗi → release download handle và cho Retry; không tạo Player.
- Return khi gameplay ổn định → release Player instance trước, rồi unload gameplay scene.
- Warm cache size 0 → không có giai đoạn download byte thực; vẫn phải load/instantiate.
- Bootstrap không bị unload → overlay còn để thông báo và nhận Retry.
- Khi scene/Player đều loaded nhưng gameplay scripts hoặc camera chưa ready → **chưa được hiển thị Ready**.
- `Cancel` trong lúc operation đang chạy **không có sẵn trong mã mẫu**; muốn ghi PASS phải triển khai thêm cancellation state machine.
- Editor Play Mode chạy được **không chứng minh CDN/remote bundles của Player build chạy được**.

### Điều kiện nghiệm thu bài thực hành

1. Có một nơi sở hữu scene/player handles rõ ràng.
2. Loading Overlay tồn tại xuyên quá trình tải và thất bại.
3. Tiến độ byte và tiến độ giai đoạn được hiển thị đúng ý nghĩa.
4. Không có hai transition đồng thời khi người chơi nhấn nút lặp.
5. Scene được nạp từ Addressables và Player prefab được instantiate động.
6. Game chỉ Ready khi entrypoint, Player và gameplay dependencies hợp lệ.
7. Failure có đường Retry và dọn handles tạm an toàn.
8. Return không giữ tài nguyên gameplay vô thời hạn.
9. Có kiểm thử cold/warm/offline, missing key, reload nhiều vòng và Player build.
10. Ghi rõ dữ liệu giả lập/NOT_TESTED, không biến kết quả dự kiến thành số đo thật.

## 24. Các lỗi thường gặp và hướng chẩn đoán

| Triệu chứng | Kiểm tra đầu tiên | Hướng xử lý |
| --- | --- | --- |
| Overlay biến mất giữa lúc tải | UI thuộc scene bị unload? | Đặt UI ở Bootstrap/persistent owner |
| Progress 100% nhưng game chưa chơi được | Chỉ đo download bytes? | Ready gate độc lập |
| Download 0 byte nhưng tải scene vẫn lâu | Cache ấm, scene deserialize | Hiển thị “Đang nạp màn” |
| Progress nhảy lùi 60%→10% | Ghép raw PercentComplete của từng handle | Stage weighting + monotonic |
| CDN báo 404 | Remote path/catal​og/asset bundle version | Kiểm URL, content build, hosting |
| Scene không load khi build Player | Use Asset Database che lỗi | Build content và test Player |
| Player prefab trắng/missing material | Release asset/dependency quá sớm | Giữ instance/asset handle đúng lifetime |
| Retry làm tăng RAM | Chưa unload pending scene | Rollback handle và scene |
| Có hai Player | Click Start tạo nhiều transitions | Busy gate + one owner |
| Có hai Main Cameras/AudioListeners | Old scene chưa unload hoặc bootstrap camera chưa tắt | Active scene/camera lifecycle |
| Player spawn nhưng không chạy | GameplayRoot chưa bật hoặc PlayerInput chưa ready | Ready contract và owner |
| Game black screen khi lỗi | Loading UI/camera bị hủy | Bootstrap fallback |
| Lỗi chỉ khi máy offline | Catalog/remote asset/cache policy | Thử cold/warm cache tách biệt |
| Lỗi khi bấm Cancel | StopCoroutine mà quên cleanup | CancelRequested và settlement |
| Scene unload thì văng lỗi | ReleaseInstance/UnLoad không đúng thứ tự | So handle ownership |
| Chuyển scene bị giật | Deserialize/Awake/shader/layout | Profiler markers trên Player |
| Memory vượt budget ở Additive | Hai scene cùng RAM | Đo peak, thiết kế loading scene nhẹ |
| Đã sửa CDN nhưng vẫn thấy nội dung cũ | Cache/catalog revision stale | Kiểm hash, headers, content version |
| WebGL chạy sai file nén | MIME/Content-Encoding/hosting | Đối chiếu headers và bytes thực |
| Tải chậm bất thường trên mobile | Network/storage/CPU/decompression | Đo theo thiết bị; không đoán do nhiệt |

### Thứ tự debug tiết kiệm thời gian

1. Xác định **state** hiện tại: Resolving, Downloading, LoadingScene, PreparingPlayer, Ready hay Failed.
2. Ghi **address key** và catalog revision của nội dung đang tải.
3. Nếu lỗi ở Download: kiểm số byte, network/HTTP status, CDN và cache.
4. Nếu lỗi ở scene load: kiểm Addressables scene key, handle.Status và exception.
5. Nếu scene loaded nhưng không Ready: kiểm entrypoint, inactive GameplayRoot, Player handle và camera/input readiness.
6. Nếu chỉ lỗi sau Retry: kiểm mọi pending handles/scene instances đã unload hay chưa.
7. Nếu chỉ lỗi sau 10 vòng: kiểm ref-count, GameObjects, AudioListeners và memory snapshot.
8. Nếu chỉ lỗi trên một platform: dùng Player logs, đúng Unity/Addressables version và build variant.
9. Nếu có frame spike: gắn ProfilerMarker cho scene activation/Player instantiate, không chỉ nhìn network throughput.
10. Sửa đúng giai đoạn rồi **chạy lại cả tuyến fresh install và warm cache** để tránh regression.

## 25. Câu hỏi ôn tập

1. Vì sao Loading Overlay không nên nằm trong scene sắp bị unload?
2. `LoadSceneMode.Additive` khác `Single` ở vòng đời scene và bộ nhớ như thế nào?
3. Những trường hợp nào khiến download size bằng 0 nhưng gameplay chưa sẵn sàng?
4. `GetDownloadStatus` và `PercentComplete` đo các đại lượng khác nhau ra sao?
5. Tại sao không thể báo Ready ngay khi số byte download đạt 100%?
6. Phân đoạn 5–60% trong progress UI có phải chính xác tỷ lệ công việc không?
7. Nếu 17 MiB trong tổng 32 MiB đã tải, tỷ lệ byte là bao nhiêu?
8. Với download UI range 5–60%, giá trị hiển thị tương ứng câu 7 là bao nhiêu?
9. Vì sao cần một `busy` gate khi người chơi nhấn Start nhiều lần?
10. `GameplayEntryPoints` phải nằm ở đâu để coordinator tìm được?
11. Tại sao `GameplayRoot` có thể cần inactive trước khi Player được tạo?
12. Overlay che scene có ngăn các script `Awake` đang active chạy không?
13. Khác biệt giữa `LoadAssetAsync<GameObject>` và `InstantiateAsync` là gì?
14. Khi nào dùng `Addressables.Release`, khi nào dùng `ReleaseInstance`?
15. Một scene loaded thành công cần unload bằng phương thức nào?
16. Vì sao không gọi `WaitForCompletion` để xử lý mọi bước scene synchronously?
17. Một failed scene handle và loaded scene handle có cleanup giống nhau không?
18. Vì sao phải release download operation handle sau preload?
19. Tại sao release preload không đồng nghĩa xóa disk cache?
20. Nếu Player instantiate fail sau scene load, cần dọn gì trước Retry?
21. Tại sao Cancel không thể mặc định là `StopCoroutine`?
22. Làm sao giữ scene cũ để rollback nếu chuyển Harbor→Forest thất bại?
23. Giữ hai scene Additive đồng thời có rủi ro gì trên mobile RAM thấp?
24. Tại sao Editor Play Mode “Use Asset Database” có thể che lỗi Player release?
25. Khi content catalog đổi, cần truy vết những thông tin gì?
26. Khi WebGL tải file nén bị lỗi, cần kiểm response headers nào?
27. Vì sao cần đo `TimeToInteractive` thay cho mỗi download duration?
28. Unit tests cho `TransitionReadyGate` chứng minh gì và chưa chứng minh gì?
29. Các test nào phải chạy trên Player/thiết bị đích?
30. Điều kiện nào cho phép tuyên bố một scene transition có tài nguyên động đã hoàn chỉnh?

## 26. Tài liệu chính thức và lưu ý đối chiếu phiên bản

- [Unity Addressables — tải scene](https://docs.unity.cn/Packages/com.unity.addressables@2.2/manual/LoadingScenes.html): `LoadSceneAsync`, Additive/Single và scene activation.
- [Unity Addressables — quản lý operation handles](https://docs.unity.cn/Packages/com.unity.addressables@2.2/manual/AddressableAssetsAsyncOperationHandle.html): `PercentComplete`, `GetDownloadStatus` và giải phóng handle.
- [Unity Addressables — DownloadDependenciesAsync](https://docs.unity.cn/Packages/com.unity.addressables@2.9/api/UnityEngine.AddressableAssets.Addressables.DownloadDependenciesAsync.html): preload và trách nhiệm release trước asset load theo package.
- [Unity Addressables — unload assets và scenes](https://docs.unity.cn/Packages/com.unity.addressables@2.9/manual/UnloadingAddressableAssets.html): reference counting, `UnloadSceneAsync` và `ReleaseInstance`.
- [Unity Addressables — synchronous loading limitations](https://docs.unity.cn/Packages/com.unity.addressables@2.2/manual/SynchronousAddressables.html): giới hạn `WaitForCompletion` với scenes.
- [Unity Scripting API — SceneManager.SetActiveScene](https://docs.unity3d.com/ScriptReference/SceneManagement.SceneManager.SetActiveScene.html): active scene trong chế độ additive.
- [Unity Scripting API — Scene.GetRootGameObjects](https://docs.unity3d.com/ScriptReference/SceneManagement.Scene.GetRootGameObjects.html): tìm entrypoint trong scene được load.
- [Unity Scripting API — CanvasGroup](https://docs.unity3d.com/ScriptReference/CanvasGroup.html): ẩn/hiện và chặn raycast của Loading Overlay.
- [Unity Test Framework](https://docs.unity3d.com/Packages/com.unity.test-framework@latest): EditMode/PlayMode tests cho state/progress và scene lifecycle.

Đối với phiên bản Addressables ngoài những bản dẫn liên kết ở trên, kiểm tra API trực tiếp trong package đang khóa bởi `Packages/packages-lock.json`. Khi dùng remote content, phối hợp với hosting/CDN build: **URL, catalog hash, Content-Encoding, cache-control, bảo mật, version routing** đều có thể ảnh hưởng đến việc người chơi tải được scene.

**Kết luận:** Tích hợp tải tài nguyên động cùng màn hình chuyển scene là một **giao dịch nhiều giai đoạn**, không chỉ gọi `LoadSceneAsync` và kéo một thanh progress. Duy trì **Bootstrap và Loading Overlay** độc lập với scene sắp thay, tách **download bytes** khỏi **scene/instance load progress**, dùng `Addressables` handles có owner rõ, chỉ cho phép gameplay khi **scene + entrypoint + Player + dịch vụ bắt buộc** sẵn sàng. Khi thất bại, unload/release tài nguyên tạm trước khi Retry; khi trở về menu, release Player trước rồi unload scene. Cuối cùng phải thử **cold cache, warm cache, offline, thiếu prefab, reload nhiều vòng và Player build trên thiết bị đích** trước khi đánh dấu luồng chuyển cảnh hoàn thành.



