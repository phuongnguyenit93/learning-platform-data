# Phân chia scene theo màn chơi, giao diện và hệ thống dùng chung

## 1. Vì sao phải phân chia Scene?

Trong Unity, **Scene** là một tài sản lưu tập hợp GameObject và Component: vị trí, đối tượng môi trường, ánh sáng, camera, các script MonoBehaviour và những tham chiếu được cấu hình trong Inspector. Khi phát triển trò chơi, ta thường có màn hình chính, nhiều màn chơi, HUD hiển thị thông tin, âm thanh nền, dữ liệu phiên chơi và những hệ thống cần tồn tại qua nhiều lần chuyển màn. Đưa tất cả vào một Scene duy nhất có thể thuận tiện khi thử nhanh, nhưng về lâu dài làm khó việc tải, kiểm thử, tái sử dụng và quản lý bộ nhớ.

Mục tiêu của việc phân chia Scene là đặt **đúng đối tượng vào đúng vòng đời**:

- **Màn chơi (level):** nội dung thay đổi theo cấp độ hoặc khu vực, ví dụ địa hình, Player, kẻ địch, vật phẩm, camera riêng của màn.
- **Giao diện (UI):** màn hình menu, HUD khi chơi, màn hình kết quả hoặc lớp phủ tạm dừng; có thể tải cùng hoặc tách khỏi màn chơi.
- **Hệ thống dùng chung:** âm thanh nền, chuyển màn, cấu hình, dữ liệu tiến trình hay phiên chơi cần tồn tại khi Scene khác được thay thế.

Không có một cách chia cố định cho mọi game. Một game nhỏ có thể đặt HUD ngay trong Scene của level; game lớn hơn có thể dùng một UI Scene được tải **additive** cùng các level. Nguyên tắc cần giữ là: **mỗi nhóm có trách nhiệm, người sở hữu và thời điểm tạo/hủy rõ ràng**.

Sau bài này, bạn có thể thiết kế sơ đồ Scene cho một game Unity, phân biệt `LoadSceneMode.Single` với `LoadSceneMode.Additive`, tạo hệ thống chuyển màn đơn giản bằng C#, đặt đúng GameObject sống lâu, và kiểm tra được những lỗi thường xảy ra khi tổ chức Scene.

## 2. Hiểu đúng Scene, Prefab và đối tượng tồn tại xuyên Scene

| Thành phần | Chức năng | Nên dùng khi |
| --- | --- | --- |
| **Scene** (`.unity`) | Nhóm GameObject được lưu, mở/tải và đóng/hủy theo một phạm vi nội dung | Một level, menu hoặc một lớp nội dung có vòng đời độc lập. |
| **Prefab** | Mẫu GameObject/Component để tạo nhiều instance | Nhân vật, cửa, vật phẩm, popup, HUD widget lặp lại ở nhiều màn. |
| **Script C# / MonoBehaviour** | Hành vi gắn trên GameObject, phản ứng với Unity lifecycle | Điều khiển Player, quản lý điểm, xử lý UI, điều phối chuyển màn. |
| **ScriptableObject** | Asset cấu hình/dữ liệu có thể được nhiều Scene tham chiếu | Định nghĩa thông số vũ khí, cấu hình màn, danh mục âm thanh. |
| **`DontDestroyOnLoad`** | Giữ một GameObject và các con của nó khi dùng `LoadSceneMode.Single` | Đối tượng thực sự cần tồn tại xuyên màn, như quản lý nhạc hoặc điều phối Scene. |

Điều quan trọng: `DontDestroyOnLoad` **không biến GameObject thành một Scene asset dùng chung**. Unity chuyển đối tượng sang một Scene đặc biệt trong runtime để giữ nó không bị hủy khi thay Scene. Phần trạng thái chỉ dùng cho một level, ví dụ `EnemySpawner`, số kẻ địch còn lại, địa hình, hoặc camera theo Player của level, nên thuộc chính level và được tạo lại khi tải màn mới.

Không nên giữ mọi GameObject bằng `DontDestroyOnLoad`: Player từ level cũ, Canvas cũ và AudioListener cũ có thể bám theo sang level mới, dẫn đến nhiều Player hoặc nhiều nguồn âm thanh/camera không chủ định.

## 3. Ba nhóm Scene trong một game mẫu

Giả sử ta làm game 2D “Thu thập tinh thể” có menu và hai level. Một cách chia dễ kiểm soát:

| Scene hoặc nhóm | Chứa gì? | Tồn tại đến khi nào? |
| --- | --- | --- |
| `Bootstrap` | GameObject gốc `AppRoot` với `AppFlow`, `GameSession` và tùy chọn hệ thống âm thanh | Chạy lúc khởi động; các hệ thống cần sống lâu được đánh dấu giữ xuyên Scene. |
| `MainMenu` | Canvas menu, nút Chơi, Cài đặt/Thoát nếu cần, nền menu | Khi người chơi đang ở menu; rời menu thì được dỡ. |
| `Level01` | Tilemap/địa hình, Player, camera theo Player, collider, vật phẩm, kẻ địch | Trong lượt chơi level 1; rời hoặc tải lại thì hủy. |
| `Level02` | Nội dung riêng của level 2 | Trong lượt chơi level 2. |
| `GameplayUI` | Canvas HUD, text điểm/máu, nút về menu, thành phần EventSystem nếu cần | Được tải cùng level trong thời gian gameplay; dỡ khi rời gameplay. |

```mermaid
flowchart TD
    Boot[Bootstrap: entry] --> Root[AppRoot: chuyển Scene và trạng thái phiên]
    Root --> Menu[MainMenu: UI menu]
    Root --> L1[Level01: gameplay]
    Root --> L2[Level02: gameplay]
    L1 --- HUD[GameplayUI: HUD dùng chung]
    L2 --- HUD
```

Sơ đồ thể hiện **quan hệ vận hành**, không phải tất cả Scene luôn được tải cùng lúc. Ví dụ khi ở level 1, hai Scene thông thường đang tải là `Level01` và `GameplayUI`; `AppRoot` được giữ riêng bằng `DontDestroyOnLoad`. Khi về menu, cả nội dung level lẫn HUD bị dỡ và `MainMenu` được tải.

### Scene menu và Scene HUD có giống nhau không?

Không hoàn toàn. `MainMenu` là **trạng thái điều hướng** của game, chỉ cần khi ở menu. `GameplayUI` là **lớp giao diện đi kèm gameplay**; nếu ba level cùng cách hiển thị điểm và máu, dùng một HUD Scene additive giúp tránh sao chép Canvas qua từng level. Ngược lại, HUD được thiết kế khác hoàn toàn cho từng level có thể đặt ngay trong mỗi level hoặc tạo prefab biến thể. Chọn cách nào cũng phải định nghĩa rõ ai tải/hủy và ai cung cấp dữ liệu cho UI.

### Hệ thống dùng chung nên đặt ở đâu?

Một `AppRoot` khởi tạo từ `Bootstrap` là đủ cho bài mẫu. Nó có thể chứa:

- **`AppFlow`:** nhận yêu cầu Play, Return To Menu, chuyển level, ngăn việc gửi nhiều lệnh tải Scene cùng lúc.
- **`GameSession`:** dữ liệu dùng xuyên menu/level nếu cần, ví dụ điểm của lượt chơi hiện tại hoặc cấu hình; dữ liệu nào phải đặt lại khi bắt đầu ván được reset có chủ đích.
- **Audio manager:** chỉ nên tồn tại xuyên Scene nếu nhạc cần liên tục; hiệu ứng âm thanh theo một level vẫn có thể sống trong level đó.

Các hệ thống này **không cần truy cập trực tiếp** tới mọi GameObject trong các level. `AppFlow` biết *tên Scene và quy tắc chuyển*, còn `Level01` tự quản lý kẻ địch và nội dung bên trong nó. Giữ ranh giới như vậy giúp thay level mà không phải sửa mã của `AppFlow` mỗi khi thêm một prefab vật phẩm.

## 4. Hai cách tải Scene: `Single` và `Additive`

Unity cung cấp `SceneManager.LoadScene` và `SceneManager.LoadSceneAsync` trong namespace `UnityEngine.SceneManagement`. Khi muốn kiểm soát trải nghiệm chuyển màn, thường ưu tiên **Async** để có thể cho phép tải diễn ra qua nhiều frame và hiển thị UI tải nếu cần. “Async” **không bảo đảm không có giật/khựng**: kích hoạt Scene, tạo GameObject, khởi tạo tài nguyên và một số công việc trên main thread vẫn có thể tốn thời gian.

| Kiểu tải | Hiệu ứng chính | Tình huống điển hình |
| --- | --- | --- |
| `LoadSceneMode.Single` | Thay thế các Scene thông thường đang tải bằng Scene mới; các đối tượng đã được giữ bằng `DontDestroyOnLoad` tiếp tục tồn tại | Về menu, đổi sang một level hoàn toàn mới, reset màn chơi. |
| `LoadSceneMode.Additive` | Nạp Scene mới **cùng với** các Scene đã tải; muốn dỡ Scene này phải quản lý riêng | HUD chung, khu vực world streaming, lớp nội dung phụ, lighting setup riêng có kiểm soát. |

Ví dụ cú pháp:

```csharp
using UnityEngine.SceneManagement;

// Thay Scene cũ bằng MainMenu (trừ đối tượng được giữ riêng).
SceneManager.LoadSceneAsync("MainMenu", LoadSceneMode.Single);

// Tải thêm HUD mà vẫn giữ level đang chạy.
SceneManager.LoadSceneAsync("GameplayUI", LoadSceneMode.Additive);
```

Đây là các lời gọi **bất đồng bộ**: không được giả định đối tượng ở `GameplayUI` đã tồn tại ngay sau dòng `LoadSceneAsync`. Nếu việc tiếp theo cần HUD đã tải, phải đợi `AsyncOperation` hoàn thành bằng coroutine hoặc một cơ chế async tương đương.

### Active Scene là gì?

Khi có nhiều Scene additive, Unity vẫn có một **active Scene**. Scene này ảnh hưởng nơi một số GameObject mới được tạo sẽ thuộc về và các thiết lập Scene áp dụng theo cách của Unity. Nó **không** có nghĩa chỉ các GameObject trong active Scene mới được cập nhật: GameObject active trong Scene đã tải khác vẫn hoạt động theo vòng đời thông thường.

Ví dụ sau khi tải level và HUD, ta chọn `Level01` làm active Scene:

```csharp
Scene level = SceneManager.GetSceneByName("Level01");
if (level.IsValid() && level.isLoaded)
{
    SceneManager.SetActiveScene(level);
}
```

Việc thiết lập active Scene không di chuyển tự động các GameObject đã tồn tại từ HUD sang level. Với hệ thống spawn vật thể, nếu cần bảo đảm đối tượng được đặt vào Scene cụ thể, có thể dùng `SceneManager.MoveGameObjectToScene` theo các điều kiện API (và hiểu rõ quyền sở hữu/Scene đích). Không xem active Scene là cơ chế tự động giải quyết mọi tham chiếu qua Scene.

## 5. Quy trình thực hành: dựng `Bootstrap` + `Level01` + `GameplayUI`

Mục tiêu thực hành: mở game thấy menu; nhấn Chơi sẽ tải `Level01` cùng `GameplayUI`; HUD hiển thị điểm; bấm Về menu sẽ dỡ gameplay và quay lại menu, trong khi `AppRoot` không bị nhân đôi. Phạm vi chỉ gồm hệ thống chuyển màn và giao diện tối thiểu; vật lý 2D, âm thanh, quản lý asset và tối ưu thiết bị là những bước tích hợp về sau.

### 5.1. Cấu trúc tài nguyên gợi ý

```text
Assets/
  Game/
    Scenes/
      Bootstrap.unity
      MainMenu.unity
      Level01.unity
      GameplayUI.unity
    Scripts/
      Core/
        AppFlow.cs
        GameSession.cs
      UI/
        SceneNavButton.cs
        ScoreHud.cs
    Prefabs/
      Player.prefab
      Pickup.prefab
    Art/
    Audio/
```

Đặt **đúng tên** các Scene như trên để khớp chuỗi trong ví dụ. Thêm cả bốn Scene vào danh sách Scene của cấu hình build (tùy phiên bản Unity, giao diện có thể là **Build Profiles > Scene List** hoặc **Build Settings > Scenes In Build**), và đặt `Bootstrap` làm Scene khởi động của bản build. Trong Editor, mở `Bootstrap` trước khi nhấn Play để mô phỏng cùng một điểm vào. Tránh có nhiều Scene trùng tên khi tải theo chuỗi tên ngắn.

### 5.2. Lưu trạng thái phiên ở một Component dùng chung

Gắn `GameSession` lên GameObject **gốc** `AppRoot` trong `Bootstrap`. Nó chỉ giữ trạng thái ví dụ (điểm), không giữ Camera, Player hay Canvas của từng Scene.

**`GameSession.cs`**:

```csharp
using System;
using UnityEngine;

public sealed class GameSession : MonoBehaviour
{
    public event Action<int> ScoreChanged;

    public int Score { get; private set; }

    public void ResetForNewRun()
    {
        Score = 0;
        ScoreChanged?.Invoke(Score);
    }

    public void AddScore(int amount)
    {
        if (amount <= 0) return;

        Score += amount;
        ScoreChanged?.Invoke(Score);
    }

    // Nút thử trong menu của Component ở Inspector khi Play.
    [ContextMenu("Demo/Add 1 point")]
    private void AddOneForDemo() => AddScore(1);
}
```

`GameSession` là **nguồn dữ liệu**, còn `GameplayUI` là **nơi hiển thị dữ liệu**. Nếu HUD bị dỡ rồi tải lại, nó phải đọc `Score` hiện tại, không mặc định điểm lúc nào cũng bắt đầu từ 0. Ở phiên chơi mới, `AppFlow` gọi `ResetForNewRun` rõ ràng; không đặt việc reset tùy tiện vào `Awake` của UI.

### 5.3. Điều phối chuyển màn trong một nơi

Gắn `AppFlow` lên **cùng** GameObject `AppRoot` với `GameSession`. `DontDestroyOnLoad` áp dụng cho GameObject gốc, và kiểm tra singleton giúp không giữ hai bản `AppRoot` nếu có thao tác khởi tạo trùng.

**`AppFlow.cs`**:

```csharp
using System.Collections;
using UnityEngine;
using UnityEngine.SceneManagement;

[RequireComponent(typeof(GameSession))]
public sealed class AppFlow : MonoBehaviour
{
    public static AppFlow Instance { get; private set; }

    [SerializeField] private string menuScene = "MainMenu";
    [SerializeField] private string levelScene = "Level01";
    [SerializeField] private string uiScene = "GameplayUI";

    private GameSession session;
    private bool isTransitioning;

    public GameSession Session => session;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        session = GetComponent<GameSession>();
        DontDestroyOnLoad(gameObject);
    }

    private IEnumerator Start()
    {
        if (Instance != this) yield break;
        yield return OpenMenu();
    }

    public void StartLevel()
    {
        if (!isTransitioning) StartCoroutine(OpenLevel());
    }

    public void ReturnToMenu()
    {
        if (!isTransitioning) StartCoroutine(OpenMenu());
    }

    private IEnumerator OpenMenu()
    {
        isTransitioning = true;
        yield return SceneManager.LoadSceneAsync(
            menuScene, LoadSceneMode.Single);
        isTransitioning = false;
    }

    private IEnumerator OpenLevel()
    {
        isTransitioning = true;
        session.ResetForNewRun();

        // Bước 1: thay menu/level cũ bằng level mới.
        yield return SceneManager.LoadSceneAsync(
            levelScene, LoadSceneMode.Single);

        // Bước 2: chỉ sau khi level tải xong mới thêm HUD.
        yield return SceneManager.LoadSceneAsync(
            uiScene, LoadSceneMode.Additive);

        Scene level = SceneManager.GetSceneByName(levelScene);
        if (level.IsValid() && level.isLoaded)
        {
            SceneManager.SetActiveScene(level);
        }

        isTransitioning = false;
    }

    private void OnDestroy()
    {
        if (Instance == this) Instance = null;
    }
}
```

**Tại sao làm theo thứ tự đó?**

1. `Awake` giữ một `AppRoot` sống xuyên màn. Đặt `AppFlow` trên một GameObject **root** thay vì trên con của level; nếu không, sơ đồ vòng đời sẽ khó kiểm soát.
2. `Start` mở menu một lần ở khởi động từ `Bootstrap`.
3. `isTransitioning` chặn hai lệnh chuyển màn chồng lên nhau do người chơi nhấn nút nhiều lần. Đây là cơ chế tối thiểu, chưa bao gồm xử lý lỗi tải và màn hình chờ trong sản phẩm phát hành.
4. `OpenLevel` tạo một phiên mới, tải level bằng `Single` rồi tải HUD bằng `Additive`. Dùng `yield return` để không thao tác với Scene chưa nạp xong.
5. `ReturnToMenu` tải `MainMenu` bằng `Single`; các Scene gameplay thông thường, gồm `Level01` và `GameplayUI`, được Unity dỡ đi. `AppRoot` vẫn tồn tại.

Code này là **khung minh họa** và giả định tất cả tên Scene hợp lệ, đã nằm trong danh sách build. Trong dự án hoàn thiện, cần thêm xử lý khi cấu hình Scene sai, màn hình loading, đường đi khi tải thất bại, quyết định reset/lưu dữ liệu, và khả năng chọn level theo định danh thay vì một tên cố định.

### 5.4. Nút điều hướng trong menu và HUD

Trong `MainMenu`, tạo một Canvas và một nút **Chơi**. Trong `GameplayUI`, tạo Canvas và một nút **Về menu**. Với cả hai nút, có thể dùng chung script này:

**`SceneNavButton.cs`**:

```csharp
using UnityEngine;
using UnityEngine.UI;

public sealed class SceneNavButton : MonoBehaviour
{
    public enum Destination { Level, Menu }

    [SerializeField] private Button button;
    [SerializeField] private Destination destination;

    private void OnEnable()
    {
        if (button != null)
            button.onClick.AddListener(HandleClick);
    }

    private void OnDisable()
    {
        if (button != null)
            button.onClick.RemoveListener(HandleClick);
    }

    private void HandleClick()
    {
        if (AppFlow.Instance == null) return;

        if (destination == Destination.Level)
            AppFlow.Instance.StartLevel();
        else
            AppFlow.Instance.ReturnToMenu();
    }
}
```

Gắn script lên đối tượng nút, kéo chính component `Button` vào field `Button` và chọn `Destination`: `Level` cho nút Chơi, `Menu` cho nút Về menu. Không đồng thời cấu hình cùng handler trong Inspector `On Click()` nếu đã thêm runtime listener ở code; nếu làm cả hai, sự kiện có thể chạy hai lần. Trường hợp muốn phân chia UI phức tạp, nút nên gửi ý định cho một controller thay vì tự xử lý nhiều quy tắc gameplay.

### 5.5. HUD ở Scene riêng, dữ liệu lấy từ hệ thống dùng chung

Trong `GameplayUI`, tạo TextMeshPro UI text hiển thị điểm và gắn script sau lên GameObject của text. Gán component `TMP_Text` vào field `Score Text`:

**`ScoreHud.cs`**:

```csharp
using TMPro;
using UnityEngine;

public sealed class ScoreHud : MonoBehaviour
{
    [SerializeField] private TMP_Text scoreText;

    private GameSession subscribedSession;

    private void OnEnable()
    {
        if (AppFlow.Instance == null) return;

        subscribedSession = AppFlow.Instance.Session;
        subscribedSession.ScoreChanged += ShowScore;

        // Nhận trạng thái hiện tại, kể cả khi HUD vừa được tải lại.
        ShowScore(subscribedSession.Score);
    }

    private void OnDisable()
    {
        if (ReferenceEquals(subscribedSession, null)) return;

        subscribedSession.ScoreChanged -= ShowScore;
        subscribedSession = null;
    }

    private void ShowScore(int score)
    {
        if (scoreText != null)
            scoreText.text = $"Điểm: {score}";
    }
}
```

**Vòng đời ở đây rất cụ thể:** Scene `GameplayUI` chỉ sống trong gameplay; khi bị dỡ, Component chạy `OnDisable` theo vòng đời thông thường và hủy đăng ký khỏi `GameSession` vẫn tồn tại. Nếu HUD không gỡ delegate, nguồn sống lâu có thể giữ tham chiếu tới đối tượng UI cũ và gặp lỗi khi phát event lần sau. Việc gọi `ShowScore` ngay sau đăng ký ngăn HUD hiển thị trạng thái cũ nếu có thay đổi trước thời điểm UI được tải.

Trong Scene `Level01`, có thể tạo một Player, nền đơn giản và các prefab vật phẩm. Khi một hành vi gameplay xác nhận nhặt thành công, gọi `AppFlow.Instance.Session.AddScore(1)` ở **thành phần gameplay**; HUD chỉ nghe sự kiện và vẽ text, không tự phát hiện va chạm hoặc giữ dữ liệu điểm. Như vậy, đổi thiết kế HUD không buộc sửa logic nhặt vật phẩm.

### 5.6. Cấu hình và kiểm thử lần đầu

1. Mở `Bootstrap`, tạo GameObject root `AppRoot` và gắn `GameSession`, `AppFlow`; chỉ tạo **một** `AppRoot` cho luồng khởi động.
2. Tạo `MainMenu` có Canvas, EventSystem cần thiết và nút Chơi gắn `SceneNavButton` với `Destination = Level`.
3. Tạo `Level01` với Camera và vài GameObject tĩnh để phân biệt nội dung level với UI. Nếu muốn tương tác 2D sau này, dùng Sprite, `Collider2D` và `Rigidbody2D` phù hợp; chưa cần cho bài thử chuyển Scene.
4. Tạo `GameplayUI` có Canvas, TextMeshPro điểm, nút Về menu và EventSystem (nếu hệ thống input UI cần). Gắn `ScoreHud`, nút gắn `SceneNavButton` với `Destination = Menu`.
5. Cài đúng danh sách Scene của build; mở `Bootstrap`, nhấn Play. Bạn phải thấy menu thay vì nội dung của `Bootstrap`.
6. Nhấn Chơi; xác minh trong Hierarchy có `Level01` cùng `GameplayUI`, còn `AppRoot` vẫn tồn tại. HUD hiển thị `Điểm: 0`.
7. Trong Inspector của `GameSession`, dùng menu **Demo/Add 1 point** hai lần. HUD phải hiển thị `Điểm: 2`.
8. Nhấn Về menu; menu xuất hiện, HUD và level không còn, `AppRoot` còn một bản. Nhấn Chơi lần nữa; HUD trở về `Điểm: 0`.

Kiểm thử trong **build thực tế** sau khi kiểm thử Editor, vì khác biệt danh sách Scene, tài nguyên, input và cấu hình nền tảng có thể chỉ bộc lộ khi build.

## 6. Quy tắc sở hữu: đối tượng nên nằm ở Scene nào?

| Đối tượng/hệ thống | Nơi ưu tiên | Giải thích |
| --- | --- | --- |
| Địa hình, vật cản, kẻ địch, điểm spawn | Scene level | Chỉ có ý nghĩa ở màn đó; dễ tải lại/dỡ hết khi kết thúc. |
| Camera gameplay | Scene level hoặc camera rig riêng được điều phối rõ | Theo Player/đặc điểm level; tránh nhiều camera cùng render ngoài ý muốn. |
| HUD giống nhau ở nhiều màn | `GameplayUI` additive hoặc prefab chung | Một nơi cập nhật giao diện, tránh copy Canvas qua nhiều level. |
| Menu chính | `MainMenu` | Không cần nằm trong bộ nhớ khi đang chơi, trừ khi có yêu cầu cụ thể. |
| Âm thanh môi trường riêng level | Scene level | Dừng khi rời khu vực; có thể dùng prefab emitter. |
| Nhạc liên tục qua chuyển màn | Audio manager tồn tại xuyên màn | Tránh nhạc dừng/khởi động lại không chủ định. |
| Điều phối Scene, thiết lập người chơi, dữ liệu phiên cần giữ | `AppRoot` từ `Bootstrap` | Một vòng đời cấp ứng dụng, có lệnh reset có chủ đích. |
| Cấu hình vật phẩm/kỹ năng | ScriptableObject hoặc asset cấu hình | Dùng lại giữa Scene; phân biệt cấu hình asset với trạng thái runtime. |

**Một số ranh giới dễ nhầm:**

- Prefab `Player` có thể được dùng trong nhiều level, nhưng **instance Player của level** thường nên được hủy khi rời màn. Chỉ giữ Player xuyên Scene nếu game thực sự thiết kế một nhân vật liên tục, có quy tắc di chuyển giữa các Scene và khôi phục trạng thái rõ ràng.
- Asset chung như Sprite, AudioClip hay prefab không cần đặt GameObject “kho tài nguyên” vào mọi Scene. Tài nguyên được tham chiếu và tải theo cơ chế của Unity hoặc hệ thống quản lý asset đang dùng.
- Nếu dùng `DontDestroyOnLoad` cho `AppRoot`, tránh đặt thêm một `AppRoot` giống hệt trong mỗi Scene. Đối tượng bị hủy vì trùng vẫn có thể tạo ra hiệu ứng phụ khi Awake/OnEnable trước lúc dọn; tốt nhất để bootstrap là nơi duy nhất chủ động tạo.
- Dữ liệu runtime của một lượt chơi (điểm, mạng còn lại, các item đã thu thập) phải có quy tắc **tạo mới, reset hoặc lưu lại**. `DontDestroyOnLoad` chỉ đảm bảo tồn tại, không quyết định đúng ý nghĩa gameplay của dữ liệu.

## 7. Additive Scene ở mức nâng cao: tải và dỡ có kiểm soát

Mẫu ở phần 5 sử dụng `Single` khi rời gameplay nên Unity tự dỡ cả level và UI. Trong một game có thế giới lớn, có thể giữ Scene lõi đang chạy rồi tải/dỡ từng khu vực bằng `Additive`:

```text
Scene hiện có: WorldCore
Tiến vào Hang: LoadSceneAsync("Cave", Additive)
Đi ra Hang:     UnloadSceneAsync("Cave")
```

Ví dụ minh họa dỡ một Scene additive đã được tải:

```csharp
using System.Collections;
using UnityEngine.SceneManagement;

public static class SceneUnloadSteps
{
    public static IEnumerator UnloadIfLoaded(string sceneName)
    {
        Scene scene = SceneManager.GetSceneByName(sceneName);
        if (scene.IsValid() && scene.isLoaded)
        {
            yield return SceneManager.UnloadSceneAsync(scene);
        }
    }
}
```

Đây là hàm hỗ trợ cho một coroutine đang được chạy bởi MonoBehaviour, không tự chạy khi bạn chỉ gọi nó rồi bỏ kết quả. Khi dỡ Scene, các GameObject thuộc Scene bị hủy theo cơ chế của Unity; các asset liên quan **có thể vẫn còn trong bộ nhớ** nếu còn tham chiếu hoặc hệ thống quản lý tài nguyên chưa giải phóng. Có thể cân nhắc `Resources.UnloadUnusedAssets` tại thời điểm thích hợp và quản lý lifetime của Addressables/AssetBundles theo chính API đó; không gọi thu hồi tài nguyên mỗi frame vì có chi phí.

Lúc tải additive, cần xử lý thêm:

- **Camera và AudioListener:** tránh hai camera/audio listener không mong muốn cùng hoạt động. Thông thường HUD canvas ở chế độ Screen Space - Overlay không cần camera riêng.
- **EventSystem:** UI trong các Scene có thể cùng hoạt động; xác định một EventSystem phù hợp với input module hiện dùng, tránh nhân đôi khi tải UI additive và menu hoặc hai lớp UI.
- **Ánh sáng, môi trường và thiết lập Scene:** xem active Scene và cách kết hợp lighting khi nhiều Scene tải đồng thời. Nội dung dựng sẵn (baked lighting) có thể cần quy trình bake/thiết lập phù hợp.
- **Liên kết giữa Scene:** tránh tham chiếu trực tiếp trong Inspector đến một GameObject thuộc Scene khác nếu hai Scene không bảo đảm cùng tồn tại. Đưa dependency cần thiết qua một service, một contract/interface, hoặc bước bind runtime khi Scene được tải.
- **Spawn/dọn đối tượng runtime:** biết GameObject được tạo thuộc Scene nào; khi `UnloadSceneAsync` chỉ các đối tượng nằm trong Scene bị dỡ mới được dọn theo vòng đời Scene đó.
- **Thao tác liên tiếp:** bảo vệ chống người chơi yêu cầu load/unload cùng một Scene nhiều lần khi thao tác trước chưa hoàn tất.

**Khi nào không cần additive?** Nếu game chỉ có menu → một level → menu, giao diện đơn giản và mỗi level có UI riêng, `Single` với prefab dùng chung có thể đủ. Tách thêm Scene chỉ khi đạt lợi ích cụ thể: thời gian tải, tái sử dụng HUD, tổ chức trách nhiệm, hoặc streaming thế giới.

## 8. Lỗi thường gặp khi phân chia Scene

| Triệu chứng | Nguyên nhân có thể | Hướng kiểm tra |
| --- | --- | --- |
| Chạy trong Editor được, build báo không tìm thấy Scene | Scene chưa được thêm vào danh sách build, sai tên hoặc đổi tên Scene mà chưa sửa code | Xem Scene List/Scenes In Build và tên được tải trong `AppFlow`. |
| Mỗi lần về menu lại có hai bản nhạc, hai manager | `AppRoot` được tạo lại ở các Scene; thiếu quy tắc singleton/lifetime | Xem Hierarchy sau nhiều lần qua lại; khởi tạo duy nhất từ `Bootstrap`. |
| Về menu mà vẫn thấy HUD/level | Tải menu bằng `Additive` nhưng chưa dỡ Scene trước | Chọn `Single` cho luồng thay màn hoặc gọi `UnloadSceneAsync` theo trạng thái quản lý. |
| Gọi hàm trên Player gây `MissingReferenceException` sau đổi Scene | Hệ thống sống lâu giữ tham chiếu đến Player của Scene đã bị hủy | Hủy event subscription; lấy/bind lại Player mới khi Scene mới được tải. |
| HUD không nhận điểm sau khi chuyển Scene | HUD đăng ký trước khi nguồn có sẵn, hoặc đăng ký không đối xứng | Đảm bảo `AppRoot` tồn tại trước, bind trong `OnEnable`, lấy trạng thái hiện tại sau đăng ký. |
| Scene mới tải nhưng script chưa thấy GameObject cần dùng | Dùng `LoadSceneAsync` rồi truy cập đối tượng ngay lập tức | Đợi `AsyncOperation` hoàn tất và có bước bind rõ ràng. |
| Khi chơi có hai EventSystem hoặc hai AudioListener | Menu/level/UI có hệ thống trùng nhau cùng được tải additive | Phân rõ nơi sở hữu, kiểm tra các GameObject đang active. |
| Bộ nhớ tăng sau nhiều lần ra/vào level | Tham chiếu asset còn sống, subscription không được dọn hoặc quản lý asset chưa release | Đo Memory Profiler/Profiler trên luồng chuyển màn; kiểm tra tham chiếu và thời điểm unload/release. |

Không vội kết luận rò rỉ bộ nhớ chỉ vì số dùng bộ nhớ chưa giảm ngay sau `UnloadSceneAsync`: Unity có cơ chế cache, tài nguyên dùng chung và hành vi thu hồi khác nhau. Ghi lại điều kiện thử, so sánh nhiều vòng chuyển màn và xem đối tượng nào còn được tham chiếu trước khi đưa ra kết luận.

## 9. Checklist kiểm chứng kiến trúc trong Editor và build

Thực hiện chuỗi kiểm thử có quan sát rõ ràng:

| Ca kiểm thử | Thao tác | Kỳ vọng |
| --- | --- | --- |
| Khởi động | Mở `Bootstrap`, Play | `MainMenu` hiển thị; chỉ có một `AppRoot`. |
| Chuyển vào level | Nhấn Chơi một lần | `Level01` và `GameplayUI` đã tải, HUD hiện `Điểm: 0`. |
| Nhấn liên tục | Nhấn Chơi nhiều lần liên tiếp | Không mở chồng nhiều bản level/HUD; không xuất hiện exception. |
| Truyền dữ liệu | Cộng 1 điểm hai lần từ `GameSession` | HUD cập nhật lần lượt 1 rồi 2. |
| Rời gameplay | Bấm Về menu | Level và HUD bị dỡ, `MainMenu` hiện; `AppRoot` vẫn một bản. |
| Chơi lại | Từ menu vào level lần nữa | Điểm reset đúng quy tắc, không giữ GameObject gameplay cũ. |
| Lặp nhiều vòng | Thực hiện menu → level → menu 3–5 lần | Không có manager/UI dư, lỗi tham chiếu hay callback lặp. |
| Build | Chạy bản build từ Scene đầu | Luồng chuyển màn hoạt động như trong Editor; UI/input hiển thị đúng trên thiết bị. |

Có thể thêm log tạm ở nơi chuyển màn và callback nạp Scene:

```csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public class SceneLoadLogger : MonoBehaviour
{
    private void OnEnable()
    {
        SceneManager.sceneLoaded += LogLoaded;
    }

    private void OnDisable()
    {
        SceneManager.sceneLoaded -= LogLoaded;
    }

    private void LogLoaded(Scene scene, LoadSceneMode mode)
    {
        Debug.Log($"Scene loaded: {scene.name}, mode={mode}");
    }
}
```

Nếu gắn logger vào `AppRoot`, chỉ thêm một instance. Khi đã xác nhận đúng vòng đời, bỏ các log gây ồn. Trên thiết bị đích, Unity Profiler có thể giúp xem tải Scene, GC và mức dùng bộ nhớ; cần so sánh trong cùng điều kiện build để số liệu có ý nghĩa.

## 10. Bài tập thiết kế: thêm level 2 và màn tạm dừng

Cho game Unity 2D gồm `MainMenu`, `Level01`, `Level02`, HUD giống nhau và nhạc nền không ngắt khi đổi level. Người chơi có thể **tạm dừng** rồi tiếp tục, hoặc rời gameplay về menu. Hãy:

1. Vẽ sơ đồ Scene và đánh dấu Scene nào tải bằng `Single`, Scene nào tải thêm bằng `Additive`.
2. Chỉ ra nơi đặt `AudioManager`, `AppFlow`, camera, Player, kẻ địch, HUD và nút Pause; mô tả vòng đời của từng nhóm.
3. Quyết định `Score` được reset khi bắt đầu level mới hay được cộng dồn toàn phiên; giải thích cách lưu/đọc dữ liệu mà không để HUD sở hữu dữ liệu.
4. Viết tiêu chí hoàn thành cho ba chuyển trạng thái: menu → level 1, level 1 → level 2, và gameplay → menu.
5. Bổ sung ít nhất một ca kiểm tra Scene bị tải trùng, một ca UI thiếu dependency và một ca kiểm tra bộ nhớ sau ba vòng chơi.

**Gợi ý tự đối chiếu:** Có thể giữ `AppRoot` cho `AppFlow` và nhạc nền, dùng mỗi level là một Scene nội dung, tải HUD additive trong gameplay, còn Pause là panel nằm trong HUD hoặc một popup prefab. Với Pause, đặt `Time.timeScale = 0` chỉ xử lý phần thời gian game dùng scaled time; âm thanh, animation và input/UI phải kiểm tra theo cấu hình thực tế. Khi tiếp tục hoặc rời màn, khôi phục `Time.timeScale` phù hợp để level mới không bị đứng yên. Nếu Level 2 phải tiếp nối điểm của Level 1, không gọi reset ở điểm chuyển cấp; phân biệt rõ **bắt đầu phiên mới** với **đổi level trong phiên hiện tại**.

## 11. Những nguyên tắc cần giữ khi mở rộng dự án

1. **Chia theo vòng đời trước khi chia theo tên thư mục:** Scene dành cho nhóm GameObject cần xuất hiện/biến mất cùng nhau.
2. **Xác định người sở hữu:** mỗi camera, EventSystem, AudioListener, HUD và manager cần có một nơi chịu trách nhiệm tạo và dọn.
3. **Tải theo phụ thuộc:** nếu HUD cần `GameSession`, bảo đảm nguồn đã tồn tại; nếu logic cần Scene mới, đợi load hoàn tất.
4. **Dùng prefab để tái sử dụng, Scene để tổ chức và tải nội dung:** không sao chép cả level chỉ vì muốn dùng lại một nút hay một Player.
5. **Tồn tại xuyên Scene có chủ đích:** `DontDestroyOnLoad` đi kèm quy tắc duy nhất, reset trạng thái và dọn subscription.
6. **Đo trong tình huống thực:** sau khi có build, kiểm thử qua lại màn và đo tải, khung hình, bộ nhớ trên thiết bị đích thay vì đánh giá bằng cảm giác trong Editor.

Khi phân chia tốt, việc thêm một level mới chủ yếu là tạo Scene nội dung và đăng ký đường chuyển đến nó; HUD, hệ thống âm thanh và cách vận hành ứng dụng có thể giữ nguyên. Chính sự tách biệt **màn chơi — giao diện — hệ thống dùng chung** giúp đội phát triển Unity dễ kiểm thử, tái sử dụng prefab, kiểm soát tài nguyên và phát hành trò chơi ổn định hơn.
