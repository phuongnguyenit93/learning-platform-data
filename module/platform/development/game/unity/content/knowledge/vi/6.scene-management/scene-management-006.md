# Thiết kế bootstrap và thứ tự sẵn sàng của hệ thống

Một trò chơi Unity thường cần nhiều hệ thống trước khi người chơi có thể tương tác: cấu hình thiết bị, lựa chọn chất lượng hình ảnh, tiến trình lưu, âm thanh, dữ liệu phiên chơi, các tài nguyên của scene và giao diện. Nếu mọi `MonoBehaviour` tự khởi tạo trong `Awake()` hoặc `Start()` rồi lập tức sử dụng hệ thống khác, trò chơi có thể chạy đúng ở một lần Play nhưng lỗi khi tải scene, khởi động lại hoặc build sang thiết bị đích.

**Bootstrap** là quá trình đưa ứng dụng từ trạng thái chưa có gì sẵn sàng đến trạng thái đủ điều kiện để mở scene đầu tiên và cho phép gameplay. Bài này thuộc chương **Quản lý scene** trong module **GAME_UNITY**: trọng tâm là thiết kế luồng khởi động, sắp thứ tự các phụ thuộc và định nghĩa chính xác thế nào là **sẵn sàng**. Những nguyên tắc tương tự áp dụng khi tổ chức GameObject, prefab, mã C#, hệ thống vật lý, đồ họa, âm thanh và tài nguyên.

Sau bài học, bạn có thể:

- Phân biệt **scene đã tải**, **dịch vụ đã khởi tạo** và **gameplay đã sẵn sàng**.
- Giải thích vì sao chỉ dựa vào thứ tự `Awake`, `OnEnable` và `Start` có thể gây lỗi.
- Thiết kế một scene `Bootstrap` và một coordinator điều phối các giai đoạn khởi tạo.
- Tổ chức quan hệ phụ thuộc giữa hệ thống, xử lý trạng thái lỗi và đối tượng cần tồn tại qua nhiều scene.
- Viết một ví dụ C# chạy được với `SceneManager.LoadSceneAsync`, `DontDestroyOnLoad` và cờ readiness.
- Lập checklist kiểm thử Play Mode, scene loading và bản dựng trên nền tảng đích.

## 1. Bootstrap giải quyết vấn đề gì?

Hãy xét một trò chơi có màn hình `MainMenu` và màn chơi `Level01`. Khi ứng dụng vừa mở:

1. **Settings** đọc lựa chọn âm lượng và cấu hình chất lượng.
2. **Save service** xác định đường dẫn lưu và khôi phục tiến trình nếu có.
3. **Audio service** cần settings trước khi đặt âm lượng.
4. **Content service** chuẩn bị cấu hình màn chơi hoặc tài nguyên cần tải.
5. **Scene controller** mở `MainMenu` hoặc `Level01`.
6. **Gameplay controller** tạo nhân vật và bật input khi các phụ thuộc của màn chơi đã hoàn tất.

Nếu `AudioService.Awake()` cố đọc `SettingsService.Instance.Volume` khi settings chưa được khởi tạo, có thể gặp `NullReferenceException`, giá trị mặc định sai hoặc thứ tự chạy không ổn định. Tương tự, việc nhận callback `sceneLoaded` chỉ nói rằng scene đã được đưa vào vòng đời Unity; nó **không tự chứng minh** mọi tác vụ bất đồng bộ bên trong scene, chẳng hạn tải dữ liệu mạng, đã xong.

**Ý tưởng chính:** thay vì để mọi component tự đoán khi nào hệ thống khác sẵn sàng, hãy có một luồng điều phối rõ ràng: **khởi tạo → kiểm chứng → công bố trạng thái sẵn sàng → chuyển bước**.

## 2. Phân biệt các cấp độ “sẵn sàng”

| Cấp độ | Ý nghĩa | Ví dụ điều kiện đạt |
| --- | --- | --- |
| **Ứng dụng được khởi động** | Unity runtime đã bắt đầu chạy scene khởi đầu. | `Bootstrap` là scene đầu tiên trong danh sách build. |
| **Core services ready** | Các service dùng chung có trạng thái hợp lệ. | Settings đọc xong, session được tạo, dữ liệu lưu thiết yếu có kết quả. |
| **Scene loaded** | Scene đích được nạp vào bộ nhớ và các GameObject của scene tham gia vòng đời Unity. | `LoadSceneAsync` hoàn tất; `Scene.isLoaded` đúng đối với scene tương ứng. |
| **Scene ready** | Những thành phần scene cần thiết cho bước tiếp theo đã hoàn tất khởi tạo của chúng. | Spawn points được đăng ký, dữ liệu level đã có, HUD nhận được tham chiếu. |
| **Gameplay ready** | Người chơi có thể bắt đầu tương tác an toàn. | Nhân vật xuất hiện, camera theo dõi đúng, input và các luật gameplay đã bật. |

Các cấp độ **không đồng nghĩa**. Một scene có thể đã load nhưng nội dung được tải qua Addressables hoặc mạng còn đang chạy. Ngược lại, Core services có thể ready trước khi `MainMenu` được tải.

Nên đặt tên trạng thái theo **phạm vi**: `CoreReady` dành cho hệ thống dùng chung; `SceneReady` dành cho scene cụ thể; `GameplayReady` dành cho phiên chơi. Một biến chung chung tên `isInitialized` dùng cho toàn bộ ứng dụng dễ dẫn tới hiểu nhầm.

### Hợp đồng readiness cần trả lời điều gì?

Với mỗi hệ thống quan trọng, hãy xác định:

- **Đầu vào:** hệ thống phụ thuộc những service, prefab, tài nguyên hoặc dữ liệu nào?
- **Điểm bắt đầu:** ai gọi khởi tạo, được gọi một lần hay có thể khởi tạo lại?
- **Điều kiện thành công:** trạng thái hoặc dữ liệu nào chứng minh hệ thống dùng được?
- **Đường thất bại:** hệ thống có thể retry, dùng phương án dự phòng hay phải ngăn vào gameplay?
- **Người tiêu thụ:** những hệ thống nào chỉ được hoạt động sau khi readiness được công bố?

Ví dụ `AudioService` có thể bắt đầu khi `SettingsService` đã sẵn sàng, sau đó đặt âm lượng và công bố `AudioReady`. Nếu không có thiết bị âm thanh, trò chơi có thể cho phép tiếp tục trong chế độ tắt tiếng, nhưng phải định nghĩa rõ đây là **degraded mode** thay vì giả vờ âm thanh đã khởi tạo đầy đủ.

## 3. Vòng đời MonoBehaviour không phải bộ điều phối phụ thuộc

Các callback thường gặp:

| Callback hoặc sự kiện | Vai trò | Điều không nên giả định |
| --- | --- | --- |
| `Awake()` | Khởi tạo trạng thái nội bộ và tham chiếu sẵn có của component khi instance được nạp. | `Awake` của GameObject A chắc chắn chạy trước `Awake` của B chỉ vì A nằm trên B trong Hierarchy. |
| `OnEnable()` | Đăng ký lắng nghe hoặc kích hoạt hành vi khi component trở nên hoạt động. | Service bên ngoài đã sẵn sàng cho mọi thao tác. |
| `Start()` | Bắt đầu công việc khi component được bật, trước `Update` đầu tiên của component đó. | Những tác vụ tải bất đồng bộ khởi động từ `Start` của component khác đã hoàn tất. |
| `SceneManager.sceneLoaded` | Nhận thông báo Unity đã tải scene. | Tất cả service của scene hoàn tất khởi tạo, UI và dữ liệu từ mạng đã sẵn sàng. |
| `Update()` | Cập nhật hành vi theo frame. | Đây là nơi phù hợp để liên tục thử tìm dependency còn thiếu. |
| `OnDestroy()` | Dọn đăng ký/tham chiếu khi đối tượng bị hủy. | Mọi service khác vẫn tồn tại và có thể truy cập an toàn lúc teardown. |

Với các object đang nằm sẵn trong scene lúc tải, Unity có các ràng buộc vòng đời như `Awake`/`OnEnable` được xử lý trước `Start` tương ứng, nhưng **không nên dựa vào thứ tự giữa hai instance khác nhau cùng một loại callback**. Với GameObject được `Instantiate` tại runtime, thứ tự tương quan còn phụ thuộc thời điểm được tạo.

Ví dụ dễ lỗi:

```csharp
// SettingsService.cs
private void Awake()
{
    Instance = this;
    // Có thể còn chưa đọc xong dữ liệu settings.
}

// MusicController.cs
private void Awake()
{
    // Truy cập sớm, mặc định Instance đã tồn tại và đã ready.
    audioSource.volume = SettingsService.Instance.Volume;
}
```

Chỉ gán `Instance` trong `Awake` chưa chứng minh rằng `Volume` hợp lệ. Nếu settings phải đọc từ tệp hoặc chờ tác vụ bất đồng bộ, nguy cơ càng rõ.

**Script Execution Order** trong Project Settings có thể đặt thứ tự thực thi callback của các **loại script** trong phạm vi Unity hỗ trợ. Đây là công cụ cho trường hợp rất cụ thể, nhưng **không thay thế** hợp đồng readiness, không tự giải quyết phụ thuộc vòng tròn và không đảm bảo một yêu cầu mạng hoàn tất trước khi script khác chạy `Start`.

## 4. Kiến trúc scene Bootstrap và đồ thị phụ thuộc

Một thiết kế dễ kiểm tra là tạo scene rất nhỏ có tên `Bootstrap` làm **scene đầu tiên trong build**, chứa một GameObject gốc `BootRoot` với `BootCoordinator`. Coordinator chịu trách nhiệm khởi tạo core, sau đó mới mở scene hiển thị đầu tiên.

```text
Scenes in Build Profiles / Build Settings:
  0. Bootstrap
  1. MainMenu
  2. Level01

Bootstrap
└── BootRoot
    └── BootCoordinator

MainMenu
├── Camera
├── Canvas
└── MainMenuEntry

Level01
├── PlayerSpawn
├── GameplayRoot
└── HUD
```

Một mô hình phụ thuộc:

```mermaid
flowchart TD
    A["Bootstrap scene mở"] --> B["Đọc Settings"]
    B --> C["Tạo Session / dữ liệu dùng chung"]
    B --> D["Áp dụng cấu hình Audio"]
    C --> E["CoreReady"]
    D --> E
    E --> F["Load MainMenu hoặc Level01"]
    F --> G["Scene components khởi tạo"]
    G --> H["SceneReady"]
    H --> I["Tạo nhân vật, cấu hình camera/HUD"]
    I --> J["GameplayReady / bật input"]
```

Ở đây, mũi tên có nghĩa là **bước sau phải chờ điều kiện của bước trước**. Không cần ép tất cả hệ thống khởi tạo nối tiếp: hai bước không phụ thuộc nhau có thể chạy song song, nhưng coordinator chỉ công bố CoreReady khi **tất cả các phụ thuộc bắt buộc** đã đạt yêu cầu.

| Hệ thống | Phụ thuộc trước khi ready | Có thể sống qua scene? | Ví dụ kiểm chứng |
| --- | --- | --- | --- |
| `Settings` | Dữ liệu cấu hình hoặc giá trị mặc định hợp lệ. | Có. | Giá trị âm lượng nằm trong [0, 1]. |
| `Session` | Settings và thông tin phiên. | Có. | ID phiên và trạng thái màn chơi hợp lệ. |
| `Audio` | Settings; tài nguyên âm thanh cần thiết. | Có hoặc theo kiến trúc. | Âm lượng được áp dụng, có phương án dự phòng khi không có audio. |
| `Save` | Đường dẫn lưu và định dạng dữ liệu được kiểm tra. | Có. | Đọc được dữ liệu hoặc xác định được trạng thái chưa có save. |
| `Level content` | Tài nguyên scene và dữ liệu level. | Thường thuộc scene. | Đã tải xong những asset bắt buộc. |
| `Gameplay` | CoreReady và SceneReady. | Thường thuộc scene. | Player, camera, HUD và input đã được liên kết. |

Khi thêm dịch vụ mới, hãy kiểm tra có **phụ thuộc vòng** không: ví dụ Audio chờ UI ready nhưng UI lại chờ Audio ready. Một đồ thị phụ thuộc có chu trình không thể khởi tạo tuần tự nếu không tách hợp đồng thành các pha như *created → configured → ready*.

## 5. Ví dụ có thể chạy: BootCoordinator mở MainMenu

Ví dụ này không yêu cầu package bên ngoài. Nó minh họa **lõi đã ready trước khi tải MainMenu**, phân biệt trạng thái lỗi và giữ một đối tượng dùng chung qua lần chuyển scene đầu tiên.

### 5.1. Tạo file BootCoordinator.cs

```csharp
using System;
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

public enum BootPhase
{
    NotStarted,
    Initializing,
    CoreReady,
    Failed
}

// Dữ liệu thuần C#: không phải Component hoặc MonoBehaviour.
public sealed class GameSettings
{
    public float MusicVolume { get; }

    public GameSettings(float musicVolume)
    {
        MusicVolume = musicVolume;
    }
}

public sealed class SessionState
{
    public int CurrentLevel { get; }

    public SessionState(int currentLevel)
    {
        CurrentLevel = currentLevel;
    }
}

public sealed class BootCoordinator : MonoBehaviour
{
    public static BootCoordinator Instance { get; private set; }

    [SerializeField] private string firstSceneName = "MainMenu";

    public BootPhase Phase { get; private set; } = BootPhase.NotStarted;
    public GameSettings Settings { get; private set; }
    public SessionState Session { get; private set; }

    public bool IsCoreReady => Phase == BootPhase.CoreReady;
    public event Action CoreReady;

    [RuntimeInitializeOnLoadMethod(
        RuntimeInitializeLoadType.SubsystemRegistration)]
    private static void ResetStaticState()
    {
        // Hữu ích khi cấu hình Play Mode không reload domain.
        Instance = null;
    }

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

    private IEnumerator Start()
    {
        // Nếu instance này là bản trùng đã bị yêu cầu hủy, không chạy bootstrap.
        if (Instance != this)
            yield break;

        Phase = BootPhase.Initializing;

        try
        {
            // Ví dụ này dùng settings đồng bộ; tác vụ mạng có thể cần
            // một bước coroutine/task khác trước khi công bố ready.
            float volume = Mathf.Clamp01(
                PlayerPrefs.GetFloat("MusicVolume", 0.8f));

            Settings = new GameSettings(volume);
            Session = new SessionState(currentLevel: 1);
        }
        catch (Exception ex)
        {
            Phase = BootPhase.Failed;
            Debug.LogError(
                "[BOOT_INIT_FAILED] Không tạo được core services.", this);
            Debug.LogException(ex, this);
        }

        if (Phase == BootPhase.Failed)
            yield break;

        // Tại đây Settings và Session đều hợp lệ.
        Phase = BootPhase.CoreReady;
        CoreReady?.Invoke();

        if (string.IsNullOrWhiteSpace(firstSceneName))
        {
            Phase = BootPhase.Failed;
            Debug.LogError(
                "[BOOT_SCENE_MISSING] Chưa đặt First Scene Name.", this);
            yield break;
        }

        AsyncOperation loadOperation = null;
        try
        {
            loadOperation = SceneManager.LoadSceneAsync(
                firstSceneName, LoadSceneMode.Single);
        }
        catch (Exception ex)
        {
            Phase = BootPhase.Failed;
            Debug.LogError(
                "[BOOT_LOAD_FAILED] Không thể tải scene: "
                + firstSceneName, this);
            Debug.LogException(ex, this);
        }

        if (loadOperation == null)
        {
            if (Phase != BootPhase.Failed)
            {
                Phase = BootPhase.Failed;
                Debug.LogError(
                    "[BOOT_LOAD_FAILED] Không có thao tác tải scene.", this);
            }
            yield break;
        }

        yield return loadOperation;
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }
}
```

**Cách đưa ví dụ vào scene:**

1. Tạo scene `Bootstrap` và `MainMenu`; lưu cả hai.
2. Trong `Bootstrap`, tạo **Empty GameObject gốc** tên `BootRoot`, gắn `BootCoordinator`, điền `First Scene Name = MainMenu`.
3. Đưa `Bootstrap` vào vị trí **đầu tiên**, `MainMenu` ở vị trí tiếp theo của danh sách scene được build. Trong Unity 6 thường thao tác qua **File → Build Profiles**; các phiên bản trước thường dùng **File → Build Settings**.
4. Mở scene `Bootstrap` rồi nhấn **Play**. Sau khi settings và session được tạo, Unity sẽ tải `MainMenu` theo `LoadSceneMode.Single`. `BootRoot` vẫn tồn tại vì đã được đánh dấu `DontDestroyOnLoad`.
5. Thực hiện build cho nền tảng đích và kiểm tra lại đường khởi động từ scene đầu tiên trong bản Player.

### 5.2. Giải thích những quyết định trong ví dụ

- **Core services được tạo có thứ tự:** ở ví dụ nhỏ, settings được tạo trước session. Trong dự án thật, service cần mạng hoặc tải file có thể có trạng thái `Initializing`, `Ready` và `Failed` riêng. Chỉ chuyển sang `CoreReady` khi tất cả điều kiện bắt buộc đạt.
- **Cờ readiness là hợp đồng:** `IsCoreReady` chỉ đúng khi `Settings` và `Session` hợp lệ. Khi người tiêu thụ mới xuất hiện sau sự kiện `CoreReady`, họ vẫn kiểm tra được `IsCoreReady` mà không cần đợi một event đã xảy ra trong quá khứ.
- **Scene load là bước tiếp theo:** `LoadSceneAsync(..., LoadSceneMode.Single)` bắt đầu thay scene hiện tại. Nó không có nghĩa toàn bộ gameplay của scene vừa nạp đã ready.
- **Không giữ toàn bộ scene:** `DontDestroyOnLoad` dùng cho `BootRoot` (một root GameObject) và các đối tượng con thực sự phải tồn tại liên scene; các HUD, Camera hoặc enemy của scene thường để scene quản lý.
- **Trạng thái lỗi có thể nhìn thấy:** khi khởi tạo hoặc gọi tải scene gặp lỗi, coordinator ghi mã lỗi và ngừng luồng chuyển scene. Sản phẩm thực tế nên hiển thị giao diện thử lại hoặc thông tin hỗ trợ thay vì để màn hình trống.
- **Chống tạo bản trùng:** khi có `BootCoordinator` thứ hai, script hủy bản mới. Đối tượng `BootRoot` nên chỉ có ở scene khởi động; bước kiểm tra này bảo vệ trường hợp scene khởi động bị tải lại.

`RuntimeInitializeOnLoadMethod(RuntimeInitializeLoadType.SubsystemRegistration)` ở đây đặt lại tham chiếu static khi Unity khởi động runtime/Play Mode. Nó hữu ích với cấu hình Editor bỏ qua **domain reload**; nếu dự án cũng bỏ qua **scene reload**, hãy kiểm thử kỹ trạng thái instance và toàn bộ vòng đời vì các đối tượng cũ có thể được giữ lại theo cách khác lần khởi động Player thông thường.

**Giới hạn của ví dụ:** settings trong `PlayerPrefs` chỉ minh họa cấu hình đơn giản (như âm lượng), không phù hợp để bảo vệ dữ liệu nhạy cảm hoặc thay thế hệ thống save hoàn chỉnh. Việc gọi `CoreReady?.Invoke()` giả định người đăng ký xử lý callback đúng cách; một exception không được xử lý trong subscriber có thể làm gián đoạn bước chuyển scene. Khi xây dựng hệ thống lớn, cân nhắc bộ phát sự kiện có cô lập lỗi subscriber hoặc thực hiện các thao tác phụ thuộc qua coordinator có kiểm soát.

## 6. Cách scene mới sử dụng trạng thái CoreReady

Tạo `MainMenuEntry.cs` và gắn lên GameObject trong `MainMenu`:

```csharp
using UnityEngine;

public sealed class MainMenuEntry : MonoBehaviour
{
    private void Start()
    {
        BootCoordinator boot = BootCoordinator.Instance;

        if (boot == null || !boot.IsCoreReady)
        {
            Debug.LogError(
                "[CORE_NOT_READY] MainMenu cần được mở sau Bootstrap.",
                this);
            enabled = false;
            return;
        }

        float musicVolume = boot.Settings.MusicVolume;
        int currentLevel = boot.Session.CurrentLevel;

        Debug.Log(
            $"[MAIN_MENU_READY] musicVolume={musicVolume} "
            + $"currentLevel={currentLevel}", this);

        // Tại đây có thể cấu hình giao diện và bật nút chơi.
    }
}
```

**Đặc điểm quan trọng:** `MainMenuEntry` **kiểm tra trạng thái** thay vì trông chờ thứ tự chạy của `Awake` giữa hai GameObject. Vì `MainMenu` chỉ được mở sau `CoreReady` trong luồng chính, điều kiện này đáp ứng. Nếu bạn bấm Play trực tiếp từ `MainMenu` đang mở trong Editor, `BootCoordinator.Instance` có thể không tồn tại và ví dụ sẽ ghi lỗi có chủ đích.

Có hai cách hợp lý để xử lý trường hợp chạy trực tiếp một scene lúc phát triển:

1. **Bắt buộc khởi động qua Bootstrap:** quy định tester và pipeline kiểm thử luôn bắt đầu tại scene `Bootstrap`. Nếu scene được mở riêng, kiểm tra readiness và báo lỗi rõ ràng.
2. **Cung cấp một cơ chế khởi động hỗ trợ Editor:** ví dụ công cụ chỉ dành cho Editor nạp `Bootstrap` trước khi chạy hoặc tạo bộ service giả lập có cấu hình rõ ràng cho scene test. Không giấu phụ thuộc bằng cách để mỗi scene âm thầm sinh một singleton mới.

### Nếu người tiêu thụ tồn tại trước khi core ready

Khi một component có thể được tạo **trước hoặc sau** khi sẵn sàng, mẫu an toàn là **đăng ký callback và kiểm tra trạng thái ngay sau đó**:

```csharp
private BootCoordinator boot;

private void OnEnable()
{
    boot = BootCoordinator.Instance;
    if (boot == null)
        return;

    boot.CoreReady += HandleCoreReady;

    if (boot.IsCoreReady)
        HandleCoreReady();
}

private void OnDisable()
{
    if (boot != null)
        boot.CoreReady -= HandleCoreReady;
}

private void HandleCoreReady()
{
    // Phải bảo đảm thao tác có thể gọi lại an toàn nếu cần.
}
```

Đây là **đoạn mẫu đặt trong một lớp `MonoBehaviour` có các phương thức phù hợp**, không phải tệp C# đứng độc lập. Mẫu **giả định `BootCoordinator.Instance` đã tồn tại** trước khi subscriber chạy `OnEnable`, như trường hợp component thuộc scene được tải sau bước bootstrap. Nếu subscriber cũng thuộc scene `Bootstrap`, `OnEnable` của nó có thể chạy trước `Awake` của coordinator; lúc đó cần đăng ký sau khi coordinator được tạo hoặc nhận tham chiếu qua một bước điều phối riêng, thay vì coi `null` là trạng thái cuối cùng. Trên main thread Unity, khi coordinator đã tồn tại, việc đăng ký rồi kiểm tra cờ giúp tránh bỏ lỡ tín hiệu ready đã phát trước lúc component được bật. Cần hủy đăng ký trong `OnDisable` hoặc tại điểm hủy phù hợp. Nếu hệ thống có thể khởi tạo thất bại, người chờ còn phải nhận được **thông báo thất bại** hoặc cơ chế timeout; không nên chờ một event thành công mãi mãi.

## 7. Scene loaded khác với SceneReady

Trong quản lý scene, Unity cung cấp `SceneManager.LoadScene`, `SceneManager.LoadSceneAsync` và sự kiện `SceneManager.sceneLoaded`. Chúng giải quyết vấn đề **nạp scene**, còn trạng thái hoạt động của các hệ thống trong scene là trách nhiệm kiến trúc của trò chơi.

Ví dụ `Level01` có script `LevelInstaller` cần:

- Đọc cấu hình cấp độ và thông tin người chơi;
- Nạp prefab nhân vật hoặc hiệu ứng dùng trong màn chơi;
- Tạo nhân vật ở điểm spawn;
- Liên kết camera và HUD;
- Bật input khi dữ liệu và tham chiếu đã hợp lệ.

Nếu level installer mất thêm vài frame hoặc chờ request tải tài nguyên, không thể đánh dấu `GameplayReady` ngay khi nhận `sceneLoaded`. Nên phân định:

```text
LoadSceneAsync("Level01") hoàn tất
       ↓
LevelInstaller bắt đầu/tiếp tục thiết lập
       ↓
Tải tài nguyên + tạo nhân vật + nối HUD/camera thành công
       ↓
LevelInstaller công bố SceneReady
       ↓
GameplayController xác nhận dữ liệu và công bố GameplayReady
       ↓
Cho phép input / ẩn màn hình loading
```

### Điều cần biết về sceneLoaded

Ví dụ lắng nghe sự kiện Unity:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public class SceneLoadObserver : MonoBehaviour
{
    private void OnEnable()
    {
        SceneManager.sceneLoaded += OnSceneLoaded;
    }

    private void OnDisable()
    {
        SceneManager.sceneLoaded -= OnSceneLoaded;
    }

    private void OnSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        Debug.Log(
            $"[SCENE_LOADED] scene={scene.name} mode={mode}", this);
        // Chưa bật gameplay ở đây nếu scene còn việc init riêng.
    }
}
```

Với các object được tải như một phần của scene, callback `sceneLoaded` thường được gọi **sau `OnEnable` và trước `Start` của các script trong scene vừa nạp** theo thứ tự thực thi sự kiện của Unity. Vì vậy, dùng event này làm bằng chứng **mọi `Start()` đã hoàn tất** là sai. Đối với tác vụ bất đồng bộ thì càng cần tín hiệu readiness riêng.

### Nạp scene cộng thêm (additive)

`LoadSceneMode.Additive` cho phép giữ scene hiện tại và nạp thêm một scene khác (ví dụ `PersistentSystems` + `Level01`). Ví dụ mẫu:

```csharp
IEnumerator LoadLevelAdditively(string sceneName)
{
    AsyncOperation load = SceneManager.LoadSceneAsync(
        sceneName, LoadSceneMode.Additive);

    yield return load;

    Scene loadedScene = SceneManager.GetSceneByName(sceneName);
    if (!loadedScene.IsValid() || !loadedScene.isLoaded)
    {
        Debug.LogError("[SCENE_NOT_LOADED] " + sceneName);
        yield break;
    }

    if (!SceneManager.SetActiveScene(loadedScene))
    {
        Debug.LogError("[ACTIVE_SCENE_FAILED] " + sceneName);
        yield break;
    }

    // Vẫn phải chờ LevelInstaller công bố SceneReady nếu cần.
}
```

Đoạn này là phương thức **iterator trong một lớp `MonoBehaviour`**, cần thêm `using System.Collections;`, `using UnityEngine;` và `using UnityEngine.SceneManagement;`. `SetActiveScene` quyết định scene đích của những GameObject mới được tạo không chỉ định parent/scene và một số thiết lập scene liên quan; nó **không tự chuyển mọi GameObject cũ sang scene mới**, cũng không xác nhận gameplay ready. Với scene không còn cần, hãy lên kế hoạch `SceneManager.UnloadSceneAsync` để giải phóng nội dung, đồng thời tránh làm mất dữ liệu hoặc service còn được scene khác sử dụng.

## 8. Những hệ thống cần tồn tại qua nhiều scene

Một số thành phần như music manager, session, save service hoặc quản lý kết nối có thể cần tiếp tục hoạt động khi chuyển từ `MainMenu` sang `Level01`. Unity cung cấp `DontDestroyOnLoad` cho tình huống này.

**Quy tắc thiết kế:**

1. Đưa các thành phần thật sự dùng chung vào một GameObject **gốc** (hoặc các con của root này); gọi `DontDestroyOnLoad` trên root phù hợp. Đừng giữ nguyên cả HUD, camera và các đối tượng chỉ phục vụ một màn chơi.
2. Ngăn tạo **duplicate** khi bootstrap bị tải lại hoặc khi một scene khác cũng chứa prefab service giống hệt.
3. Khi service giữ tham chiếu đến đối tượng của scene cũ, phải **hủy đăng ký hoặc gán lại tham chiếu** sau khi chuyển scene. Một `Transform` hay `AudioSource` của scene đã unload có thể không còn hợp lệ.
4. Nếu dùng `static Instance`, hãy thiết lập, kiểm tra và dọn trạng thái theo vòng đời. Không giả định mọi lần Play Mode có cùng cơ chế domain/scene reload.
5. Xác định rõ nơi chịu trách nhiệm hủy hoặc đóng service khi thoát phiên, logout hoặc trở về menu. Persistent không có nghĩa “tồn tại mãi mà không dọn dẹp”.

**Không bắt buộc phải dùng singleton.** Với dự án nhỏ, `BootCoordinator.Instance` là cách đơn giản minh họa. Ở hệ thống lớn, một service container hoặc một đối tượng `GameContext` được truyền qua constructor/tham chiếu khi khởi tạo có thể giúp giảm phụ thuộc global và dễ kiểm thử hơn.

## 9. Xử lý lỗi và khả năng phục hồi trong bootstrap

Bootstrap cần phân biệt **lỗi có thể phục hồi** và **lỗi chặn trò chơi**:

| Tình huống | Hành vi gợi ý | Điều kiện được tiếp tục |
| --- | --- | --- |
| Không đọc được lựa chọn âm lượng | Ghi cảnh báo, dùng âm lượng mặc định nếu an toàn. | Settings vẫn được đánh dấu hợp lệ với giá trị dự phòng. |
| Không có tệp save của lần chơi trước | Tạo phiên mới; không xem đây là exception nghiêm trọng. | Dữ liệu phiên mới đã hợp lệ. |
| Save bị hỏng hoặc định dạng không đọc được | Thông báo và cho lựa chọn khôi phục, tạo mới hoặc dừng theo thiết kế. | Người chơi đã chọn đường xử lý và state không mâu thuẫn. |
| Tài nguyên màn chơi bắt buộc không tải được | Hiển thị lỗi/retry hoặc quay về menu an toàn. | Không cho phép GameplayReady khi thiếu asset bắt buộc. |
| Scene đích thiếu trong build | Ghi log rõ tên scene, dừng chuyển scene. | Sửa Build Profiles hoặc cách cung cấp scene. |
| Một service phụ thuộc service khác chưa ready | Chờ tín hiệu hoặc thứ tự điều phối rõ ràng. | Phụ thuộc đạt Ready, hoặc luồng báo Failed/timeout. |

Một hệ thống bootstrap tốt thường có các trạng thái như `NotStarted`, `Initializing`, `Ready`, `Failed` hoặc thêm `Cancelled`. **Không dùng mãi vòng lặp `while (!ready) yield return null;` mà không có giới hạn, kiểm tra thất bại hoặc khả năng hủy**: khi một tác vụ không bao giờ hoàn tất, màn hình loading sẽ mắc kẹt.

Với các tác vụ có thể chờ lâu (mạng, tải tài nguyên), nên có giới hạn thời gian thích hợp và chỉ retry khi thao tác **an toàn để thử lại**. Retry không được tạo thêm service trùng, đăng ký sự kiện trùng hoặc làm mất tiến trình người chơi. Khi hủy bootstrap hoặc đổi scene giữa chừng, tác vụ cũ phải được quản lý để callback về muộn không cập nhật đối tượng đã bị hủy.

### Log theo từng giai đoạn

Trong Developer/Development Build, log nên đủ để phân biệt các giai đoạn, chẳng hạn:

```text
[BOOT_BEGIN] scene=Bootstrap
[BOOT_SETTINGS_READY] source=PlayerPrefs
[BOOT_SESSION_READY] currentLevel=1
[BOOT_CORE_READY]
[SCENE_LOAD_BEGIN] scene=MainMenu mode=Single
[SCENE_LOADED] scene=MainMenu
[MAIN_MENU_READY]
```

Đây là **mẫu kết quả mong muốn**, không phải log do code trên tự tạo đầy đủ. Khi lỗi, thêm mã lỗi, scene, bước, thiết bị/nền tảng và stack trace thích hợp. Tránh đưa token đăng nhập, nội dung save cá nhân hoặc URL bí mật vào log.

## 10. Kiểm thử bootstrap ở Editor và Player

### Bài thực hành

**Đề bài:** dựng hai scene `Bootstrap` và `MainMenu`; dùng hai script ở mục 5–6 để chứng minh `MainMenuEntry` chỉ sử dụng settings/session sau khi core đã sẵn sàng.

1. Tạo hai scene, thêm vào danh sách build theo thứ tự `Bootstrap` trước `MainMenu`.
2. Trong `Bootstrap`, tạo root `BootRoot` và gắn `BootCoordinator`. Đặt `First Scene Name = MainMenu`.
3. Trong `MainMenu`, tạo GameObject `MenuEntry` gắn `MainMenuEntry`.
4. Mở `Bootstrap` và Play. Quan sát game tự chuyển sang `MainMenu`; Console phải có `[MAIN_MENU_READY]` và giá trị settings/session.
5. Trong Play Mode khi ở `MainMenu`, kiểm tra Hierarchy: `BootRoot` còn tồn tại trong vùng đối tượng không bị hủy khi nạp scene; `MainMenuEntry` lấy được `BootCoordinator.Instance`.
6. Thoát Play. Mở thẳng `MainMenu` rồi Play; quan sát thông báo `[CORE_NOT_READY]`. Ghi lại nguyên nhân và lựa chọn cách hỗ trợ chạy scene độc lập trong quy trình nhóm.
7. Thử đặt `First Scene Name` thành một scene không nằm trong build. Quan sát luồng lỗi và mã `BOOT_LOAD_FAILED` theo môi trường Unity đang dùng, sau đó trả về cấu hình hợp lệ.
8. Build ứng dụng cho target đang phát triển, chạy Player và xác minh cùng thứ tự scene. Lưu ý quyền truy cập, thời gian khởi động, tài nguyên và hiệu năng thực tế có thể khác Play Mode trong Editor.

**Kỳ vọng:** ứng dụng khởi động từ scene `Bootstrap`, tạo core trước khi `MainMenuEntry` cần dùng, không khởi tạo nhiều `BootCoordinator` và có thông báo rõ nếu thiếu một điều kiện thiết yếu.

### Kiểm thử mở rộng cho dự án thật

| Kiểm thử | Điều cần xác nhận |
| --- | --- |
| **Cold start** trên thiết bị | Không phụ thuộc state của lần chạy trước, scene đầu tiên đúng và không đứng loading mãi. |
| **Chạy trực tiếp scene gameplay trong Editor** | Lỗi phụ thuộc được phát hiện hoặc một cơ chế test độc lập được cung cấp chủ đích. |
| **Tải lại Bootstrap / quay về menu** | Không tạo duplicate persistent service, event không đăng ký hai lần. |
| **Chuyển nhiều scene liên tiếp** | Không còn tham chiếu tới GameObject đã destroy, không rò rỉ asset hoặc subscriber. |
| **Tải thất bại / timeout** | Phân biệt Failed với Ready; có retry hoặc giao diện hướng dẫn theo thiết kế. |
| **Đổi Enter Play Mode Options** | Static, cache, event và giả định khởi tạo không làm lệch hành vi giữa các lượt Play. |
| **Development Build và build đại diện phát hành** | Scene list, dữ liệu, input, âm thanh, bộ nhớ và thời gian chuyển scene hoạt động trên thiết bị đích. |

Khi đo thời gian khởi động, nên tách **thời gian core initialization**, **thời gian tải scene** và **thời gian scene chuẩn bị gameplay**. Chỉ đo `LoadSceneAsync` sẽ bỏ sót chi phí lấy dữ liệu, dựng HUD, khởi tạo physics hoặc tải asset sau khi scene đã load. Dùng Unity Profiler và log theo pha trên thiết bị đích để phân biệt chi phí CPU, GPU, bộ nhớ và các chỗ chờ bất đồng bộ.

## 11. Những sai lầm thường gặp

| Sai lầm | Hệ quả | Cách sửa |
| --- | --- | --- |
| Mỗi service tự tìm và sử dụng service khác trong `Awake` | Lỗi phụ thuộc thời điểm tạo đối tượng. | Coordinator kiểm tra và công bố readiness theo thứ tự. |
| Coi `Start` đã chạy nghĩa là mọi request xong | Truy cập asset/dữ liệu chưa hoàn tất. | Chờ kết quả thật và tín hiệu Ready/Failed. |
| Chỉ dựa vào `sceneLoaded` để bật input | Nhân vật, HUD hoặc tài nguyên có thể chưa sẵn sàng. | Định nghĩa `SceneReady` và `GameplayReady` riêng. |
| Chỉ phát sự kiện `Ready` một lần | Component xuất hiện sau đó bỏ lỡ event. | Có cờ/trạng thái truy vấn được; subscriber kiểm tra cả trạng thái hiện tại. |
| Để `DontDestroyOnLoad` trên mọi GameObject | Rò rỉ scene object và tạo nhiều camera/UI/manager. | Chỉ giữ service cần liên scene; dọn khi hết phiên. |
| Không xử lý service init thất bại | Màn hình loading vô hạn hoặc lỗi null ở bước sau. | State Failed, log có ngữ cảnh, timeout/retry có kiểm soát. |
| Cố ép Script Execution Order giải quyết mọi phụ thuộc | Khó mở rộng và không xử lý async. | Mô hình hóa dependencies, service contracts và readiness gates. |
| Chỉ test bằng cách Play scene đang mở | Bỏ sót lỗi thứ tự scene đầu tiên của Player. | Test từ Bootstrap và từ build thật. |

## 12. Tự kiểm tra kiến thức

Hãy tự trả lời trước khi xem gợi ý:

1. Vì sao `Awake()` của `SettingsManager` không phải bằng chứng đủ để `AudioManager` sử dụng settings?
2. Tại sao hoàn tất `LoadSceneAsync` không đủ để bật input cho người chơi trong một màn chơi có asset tải bất đồng bộ?
3. Mục đích của scene `Bootstrap` ở đầu danh sách build là gì?
4. Khi nào một service nên dùng `DontDestroyOnLoad`, và vấn đề gì xảy ra nếu scene mới tạo một instance trùng?
5. Vì sao một subscriber đến sau sự kiện `CoreReady` vẫn phải đọc trạng thái `IsCoreReady`?
6. Nếu `MainMenu` được Play trực tiếp và không có `BootCoordinator.Instance`, đâu là hai phương án phát triển hợp lệ?
7. Tại sao thêm tất cả script vào Script Execution Order không thay thế cơ chế readiness?
8. Khi một quá trình tải asset bắt buộc thất bại, có nên đặt `GameplayReady = true` để tiếp tục không?

**Gợi ý đối chiếu:**

1. `Awake` cho biết component đã được gọi vào vòng đời, không chứng minh mọi dữ liệu và phụ thuộc đã được đọc/khởi tạo xong. Thứ tự `Awake` giữa các instance không nên được dùng làm hợp đồng.
2. Scene có thể load xong nhưng installer trong scene vẫn đang tải tài nguyên hoặc tạo nhân vật/HUD. Cần tín hiệu `SceneReady`/`GameplayReady` từ phần chịu trách nhiệm.
3. Tạo một điểm khởi động cố định, sắp thứ tự core services, xác nhận thành công rồi mới chuyển sang scene của người chơi.
4. Dùng cho service cần tồn tại khi đổi scene; bản trùng có thể làm phát sự kiện hai lần, chơi nhiều nguồn âm thanh, lưu sai state hoặc rò rỉ bộ nhớ.
5. Event đã phát không được tự động phát lại cho người đăng ký muộn; cờ trạng thái giúp kiểm tra điều kiện hiện tại.
6. Bắt buộc đi qua Bootstrap và báo lỗi rõ khi sai luồng; hoặc có cơ chế Editor/test hỗ trợ inject/mock các phụ thuộc theo chủ đích.
7. Nó chủ yếu sắp thứ tự callback của loại script; không chứng minh network, asset loading hoặc quá trình bất đồng bộ đã hoàn thành.
8. **Không.** Chỉ công bố Ready khi điều kiện bắt buộc đạt; nếu thất bại cần retry, fallback phù hợp hoặc chặn gameplay với thông báo rõ ràng.

Khi quản lý scene Unity, hãy thiết kế **thứ tự phụ thuộc và điểm công bố trạng thái sẵn sàng** như một phần của kiến trúc trò chơi. Một bootstrap có trách nhiệm rõ ràng giúp scene, prefab, âm thanh, tài nguyên và hành vi C# hợp tác ổn định trong Editor, đồng thời giảm lỗi khởi động khó tái hiện trong Player trên thiết bị đích.
