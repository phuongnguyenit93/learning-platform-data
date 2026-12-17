# Duy trì đối tượng cần thiết qua các lần chuyển scene trong Unity

Một trò chơi Unity thường có nhiều scene: màn khởi động, menu, màn chơi, màn kết quả và các khu vực tiếp theo. Khi người chơi rời màn 1 để sang màn 2, một số thứ phải bắt đầu lại như kẻ địch, vật phẩm, camera hoặc giao diện riêng của màn; nhưng **nhạc nền, lựa chọn âm lượng, trạng thái phiên chơi hay dịch vụ kết nối** có thể cần tiếp tục hoạt động.

Nếu tạo lại mọi đối tượng ở mỗi scene, nhạc có thể bị ngắt, số điểm có thể trở về 0 và một dịch vụ quản lý có thể bị tạo trùng. Ngược lại, nếu giữ lại quá nhiều `GameObject`, dự án sẽ mang theo tham chiếu tới các đối tượng scene đã bị hủy, tốn bộ nhớ và khó kiểm soát vòng đời.

Bài học thuộc chương **Quản lý scene** của module **GAME_UNITY** – phát triển và phát hành game bằng Unity với scene, GameObject, prefab, C# và MonoBehaviour, vật lý, hình ảnh, âm thanh, tài nguyên và kiểm thử hiệu năng trên thiết bị đích. Trọng tâm là **chọn đúng đối tượng cần sống qua các lần chuyển scene**, triển khai bằng `DontDestroyOnLoad` hoặc scene giữ lâu, xử lý việc tạo trùng và kết nối lại các đối tượng thuộc scene mới.

## 1. Kết quả học tập

Sau bài này, người học có thể:

1. Giải thích vòng đời đối tượng khi chuyển scene bằng `LoadSceneMode.Single` hoặc `LoadSceneMode.Additive`.
2. Chọn đối tượng cần duy trì xuyên scene, phân biệt với đối tượng chỉ nên tồn tại trong từng scene.
3. Sử dụng `DontDestroyOnLoad` để giữ một GameObject gốc và các đối tượng con khi tải scene mới.
4. Xây dựng một dịch vụ `MonoBehaviour` tồn tại xuyên scene, tránh tạo hai instance và dọn trạng thái tĩnh khi hủy.
5. Giữ dữ liệu phiên chơi nhưng làm mới giao diện, camera hoặc các tham chiếu riêng của scene mới.
6. Kiểm thử chuyển scene nhiều lần, trở về menu, khởi động game mới và chạy bản build độc lập để phát hiện lỗi vòng đời.

## 2. Khi chuyển scene, điều gì xảy ra?

Unity quản lý các đối tượng runtime gắn với những scene đang được tải. Khi dùng chế độ **Single**, một lần tải scene mới thay thế các scene hiện tại theo quy tắc của `SceneManager`; những GameObject bình thường thuộc scene bị dỡ bỏ sẽ bị hủy. Một GameObject đã được đưa vào vùng duy trì bằng `DontDestroyOnLoad` được giữ lại qua thao tác tải scene đó.

Khi dùng chế độ **Additive**, Unity nạp scene mới *cùng với* các scene hiện có. Các GameObject thuộc scene cũ vẫn tồn tại **miễn là scene cũ chưa được unload**; điều này khác với việc đối tượng đã được đưa vào vùng `DontDestroyOnLoad`.

~~~mermaid
flowchart TD
    A[Scene Menu đang chạy] --> B{Chuyển scene bằng cách nào?}
    B -->|Single| C[Scene cũ được dỡ; đối tượng thường bị hủy]
    B -->|Additive| D[Scene cũ vẫn đang tải cùng scene mới]
    C --> E[Đối tượng có DontDestroyOnLoad được giữ]
    D --> F[Khi unload scene cũ, object thuộc scene đó bị hủy]
    E --> G[Khởi tạo/bind thành phần thuộc scene mới]
    F --> G
    G --> H[Tiếp tục trò chơi]
~~~

### Bốn kiểu vòng đời thường gặp

| Thành phần | Vòng đời phù hợp | Lý do |
| --- | --- | --- |
| `Player` được tạo lại ở mỗi màn | Trong scene màn chơi | Vị trí spawn, vật lý, animation và cấu hình màn có thể khác nhau. |
| Camera, ánh sáng, enemy, coin | Trong scene màn chơi | Thường gắn với môi trường và nội dung của màn cụ thể. |
| HUD số xu, bảng mục tiêu | Trong scene màn chơi | Phụ thuộc Canvas và UI của scene đang mở; có thể dựng lại từ dữ liệu phiên. |
| AudioManager phát nhạc không ngắt | Qua nhiều scene | Tránh tạo lại AudioSource, đổi nhạc hoặc gián đoạn ngoài ý muốn khi chuyển màn. |
| GameSession chứa điểm, số mạng, trạng thái cuộc chơi | Qua các scene thuộc cùng phiên chơi | Cho phép UI mới đọc cùng dữ liệu gameplay. |
| Cài đặt âm lượng, ngôn ngữ | Qua scene và có thể qua lần mở ứng dụng | Có thể dùng service runtime; nếu phải nhớ sau khi đóng game, cần lưu dữ liệu bền vững. |
| Dịch vụ mạng hoặc telemetry nếu game cần | Theo vòng đời kết nối/ứng dụng | Cần xác định chủ sở hữu, vòng đời và quy trình dừng rõ ràng. |

Không có quy tắc “manager nào cũng phải tồn tại mãi”. Hãy quyết định **dữ liệu nào cần giữ**, **GameObject nào thực sự cần sống**, và **khi nào kết thúc vòng đời của chúng**.

## 3. DontDestroyOnLoad là gì?

`UnityEngine.Object.DontDestroyOnLoad` là API giúp một GameObject không bị hủy khi Unity thực hiện thao tác tải scene mà bình thường sẽ hủy đối tượng scene đó.

~~~csharp
using UnityEngine;

public sealed class PersistentRoot : MonoBehaviour
{
    private void Awake()
    {
        DontDestroyOnLoad(gameObject);
    }
}
~~~

Nếu gắn script trên vào một GameObject **root** của scene (GameObject không có parent), khi tải scene mới bằng `SceneManager.LoadScene(..., LoadSceneMode.Single)`, object vẫn tồn tại. Khi gọi `DontDestroyOnLoad` với GameObject root, **các con của GameObject đó cũng được giữ**.

Trong Unity, API này áp dụng cho **GameObject root hoặc component nằm trên root GameObject**. Nếu script đang nằm trên một object con và bạn muốn giữ cả nhóm, hãy xác định rõ root cần bảo toàn và gọi API với root phù hợp. Đừng đặt một scene UI lớn làm con của root duy trì chỉ để lưu một biến điểm.

### Ba điều dễ hiểu sai

1. **Không giữ game sau khi thoát ứng dụng.** `DontDestroyOnLoad` chỉ giữ đối tượng trong phiên runtime hiện tại. Nếu người chơi đóng game rồi mở lại, trạng thái phải được khởi tạo hoặc khôi phục từ nơi lưu dữ liệu.
2. **Không tự lưu các dữ liệu khác.** Nếu GameSession chứa `Coins = 5`, giá trị đó tiếp tục tồn tại vì **GameSession còn sống**. API không tự ghi `Coins` ra đĩa.
3. **Không tự chống tạo trùng.** Nếu các scene khác nhau đều chứa prefab AudioManager, gọi `DontDestroyOnLoad` ở mỗi prefab có thể dẫn đến hai hoặc nhiều AudioManager. Cần một quy tắc cấp phát duy nhất.

### GameObject thuộc vùng duy trì nằm ở đâu?

Unity chuyển GameObject được đánh dấu vào một scene đặc biệt thường được thấy trong Hierarchy khi chạy, gọi là vùng **DontDestroyOnLoad**. Đây là cơ chế quản lý runtime của engine, không phải một scene gameplay thông thường mà bạn nên thao tác bằng cách sửa file scene. Khi bắt lỗi, có thể quan sát các object này trong Hierarchy lúc Play.

## 4. Mẫu dịch vụ xuyên scene: AudioManager duy nhất

Ví dụ thực tế là âm thanh xác nhận khi người chơi nhấn nút và nhạc nền muốn tiếp tục qua nhiều màn. Dưới đây là một dịch vụ đơn giản có:

- Một instance được truy cập qua `Instance`.
- Quy tắc từ chối các bản sao nếu bị đặt trùng trong nhiều scene.
- Một `AudioSource` gắn với root.
- Cách dọn tham chiếu tĩnh khi object thật sự bị hủy.

~~~csharp
using UnityEngine;

[DisallowMultipleComponent]
[RequireComponent(typeof(AudioSource))]
public sealed class PersistentAudioManager : MonoBehaviour
{
    public static PersistentAudioManager Instance { get; private set; }

    [SerializeField] private AudioClip confirmClip;

    private AudioSource audioSource;

    private void Awake()
    {
        if (Instance != null && Instance != this)
        {
            Destroy(gameObject);
            return;
        }

        Instance = this;
        audioSource = GetComponent<AudioSource>();
        DontDestroyOnLoad(gameObject);
    }

    public void PlayConfirmation()
    {
        if (audioSource != null && confirmClip != null)
            audioSource.PlayOneShot(confirmClip);
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }
}
~~~

**Thiết lập trong Editor:**

1. Tạo một root GameObject tên `AudioManager` trong scene khởi động.
2. Gắn `PersistentAudioManager`; Unity có thể bổ sung `AudioSource` nhờ `RequireComponent`.
3. Gán AudioClip phù hợp vào `Confirm Clip`. Chọn cấu hình AudioSource đáp ứng nhu cầu phát UI hoặc hiệu ứng; ví dụ này chưa chứa nhạc nền liên tục.
4. Chạy game, chuyển scene, gọi `PersistentAudioManager.Instance?.PlayConfirmation()` khi cần phát âm thanh.
5. Quan sát Hierarchy: chỉ còn một AudioManager qua những lần chuyển scene; âm thanh không bị mất vì object gốc đã bị unload.

### Vì sao kiểm tra Instance trước khi DontDestroyOnLoad?

Giả sử scene Menu có AudioManager, scene Level01 cũng chứa một bản sao và người chơi tải Level01. Bản đầu được giữ lại; khi bản sao trong Level01 thức dậy, `Awake` phát hiện `Instance` đã tồn tại và yêu cầu hủy bản sao. Vì vậy **chỉ một instance** tiếp tục làm dịch vụ.

`Destroy(gameObject)` ở đây hủy **toàn bộ root chứa bản sao**, nên không gắn camera, HUD hay các đối tượng gameplay quan trọng làm con của một prefab có thể bị coi là bản sao. Tốt nhất, root dịch vụ chỉ chứa các thành phần được quản lý cùng một vòng đời.

### Những giới hạn cần biết

Mẫu singleton trên hoạt động hợp lý khi dự án có **một điểm khởi tạo rõ ràng**. Nếu lập trình viên mở trực tiếp Level01 trong Editor mà scene khởi động chưa được tải, `Instance` có thể không tồn tại. Phải chọn một trong những chiến lược: khởi động qua Boot scene, nạp dịch vụ bằng bootstrap, hoặc có một cơ chế chuẩn bị môi trường thử nghiệm scene độc lập.

Nếu dự án tắt Domain Reload hoặc Scene Reload bằng Enter Play Mode Options, trạng thái `static Instance` và các callback vòng đời có thể khác giữa nhiều lần Play/Stop. Cần có kiểm thử riêng cho cấu hình đó và một cơ chế reset/bootstrap phù hợp; không mặc định singleton hoạt động đúng ở mọi cách bỏ qua reload chỉ vì một lần Play đầu tiên thành công.

## 5. Bootstrap: tạo dịch vụ đúng một lần ở đầu ứng dụng

Một cách tổ chức dễ kiểm soát là có **Boot scene** đứng đầu danh sách scene sẽ chạy trong bản build. Boot scene chỉ chứa những dịch vụ cần tồn tại qua scene và logic chuyển sang menu.

~~~text
Boot (scene đầu tiên)
└── PersistentServices (root GameObject)
    ├── GameSession
    └── PersistentAudioManager hoặc các service phù hợp

MainMenu
├── Canvas
├── MenuController
└── Camera

Level01
├── Player
├── Camera
├── Enemies / Coins
└── Canvas / LevelHud
~~~

**Chú ý thiết kế:** Nếu cả `GameSession` và `PersistentAudioManager` đều gọi `DontDestroyOnLoad` cho **cùng một root** chứa chúng, các service vẫn được giữ theo mục đích; nhưng mỗi component chỉ nên làm việc nó sở hữu, còn việc đánh dấu root duy trì có thể được gom vào một bootstrap component để dễ quản lý. Với ví dụ âm thanh ở mục 4, có thể đặt AudioManager thành một root riêng để quy tắc hủy bản sao không xóa nhầm toàn bộ nhóm service.

Luồng khởi động:

~~~mermaid
flowchart LR
    A[Boot: tạo services] --> B[MainMenu: giao diện tạm thời]
    B -->|New Game| C[GameSession.BeginNewRun]
    C --> D[Level01]
    D -->|Next Level| E[Level02]
    E -->|Return to menu| B
~~~

Scene Menu, Level01 và Level02 có thể được thay bằng các lần tải `Single`; services ở vùng `DontDestroyOnLoad` vẫn tồn tại. Trên đường về menu, nhóm phải quyết định dữ liệu nào của phiên chơi tiếp tục được giữ để hiển thị, và dữ liệu nào chỉ reset khi bắt đầu **New Game**.

### Xử lý thứ tự khởi tạo

Không nên phụ thuộc vào thứ tự `Awake` của các GameObject khác nhau một cách ngầm định. Nếu UI cần GameSession ở `OnEnable`, phải bảo đảm GameSession đã được tạo trước khi vào scene có UI. Boot scene đóng vai trò bảo đảm điều kiện đó ở bản build.

Trong Unity Editor, người phát triển thường nhấn Play ngay tại scene đang sửa. Nếu scene đó không chứa bootstrap, game có thể gặp lỗi thiếu service trong khi bản build khởi động qua Boot vẫn hoạt động. Cần quy ước rõ cách chạy thử: khởi động từ Boot, nạp bootstrap cho cảnh thử, hoặc có test setup riêng.

### Đừng dùng DontDestroyOnLoad cho mọi object

Nếu cần giữ **dữ liệu điểm**, có thể chỉ giữ GameSession rồi dựng Player mới tại spawn của mỗi màn. Điều này thường đơn giản hơn giữ Player vật lý xuyên tất cả scene: Player cũ có thể mang theo velocity, collider, camera target và các tham chiếu terrain của màn trước.

Nếu game cần giữ cùng một Player xuyên scene, phải có kế hoạch chuyển vị trí đến spawn mới, reset vật lý và liên kết camera/UI mới. Đó là quyết định thiết kế có chi phí, không phải yêu cầu bắt buộc của `DontDestroyOnLoad`.

## 6. Phân biệt giữ dữ liệu phiên và giữ đối tượng scene

**GameSession** có thể giữ `Coins`, `Lives`, thời gian hoàn thành hoặc tình trạng nhiệm vụ. **LevelHud** chỉ là một cách hiển thị những dữ liệu đó ở một scene cụ thể. Khi người chơi đi sang màn mới, bạn có thể hủy HUD cũ, tạo HUD mới, rồi đọc dữ liệu từ cùng GameSession.

### 6.1. Một GameSession tồn tại xuyên scene

~~~csharp
using System;
using UnityEngine;

public sealed class GameSession : MonoBehaviour
{
    public static GameSession Instance { get; private set; }

    public int Coins { get; private set; }
    public event Action<int> CoinsChanged;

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

    public void BeginNewRun()
    {
        Coins = 0;
        CoinsChanged?.Invoke(Coins);
    }

    public void CollectCoin()
    {
        Coins++;
        CoinsChanged?.Invoke(Coins);
    }

    private void OnDestroy()
    {
        if (Instance == this)
            Instance = null;
    }
}
~~~

Ví dụ này minh họa **dữ liệu trong một phiên runtime**, không phải hệ thống lưu tiến độ. `BeginNewRun()` chỉ được gọi khi bắt đầu ván mới để reset điểm; **không gọi nó trong `Awake` của mọi LevelHud hoặc mỗi lần chuyển scene**, vì việc đó sẽ vô tình đặt lại điểm qua các màn.

Nếu game cần nhớ tiến độ sau khi đóng ứng dụng, phải thêm một lớp lưu/đọc dữ liệu bền vững. `PlayerPrefs` có thể phù hợp với tùy chọn nhỏ như âm lượng, còn dữ liệu game phức tạp thường cần định dạng và quy trình lưu riêng. `DontDestroyOnLoad` không thay thế thao tác ghi dữ liệu này.

### 6.2. HUD thuộc scene hiện tại và nhận dữ liệu từ GameSession

Ví dụ HUD dùng TextMeshPro:

~~~csharp
using TMPro;
using UnityEngine;

public sealed class LevelHud : MonoBehaviour
{
    [SerializeField] private TMP_Text coinLabel;

    private GameSession observedSession;

    private void OnEnable()
    {
        observedSession = GameSession.Instance;

        if (observedSession == null)
        {
            Debug.LogError("Chưa có GameSession. Hãy kiểm tra Boot.", this);
            return;
        }

        observedSession.CoinsChanged += RefreshCoins;
        RefreshCoins(observedSession.Coins);
    }

    private void OnDisable()
    {
        if (observedSession != null)
            observedSession.CoinsChanged -= RefreshCoins;

        observedSession = null;
    }

    private void RefreshCoins(int total)
    {
        if (coinLabel != null)
            coinLabel.text = "Xu: " + total;
    }
}
~~~

Gắn `LevelHud` vào một GameObject thuộc **Level01**, tạo một nhãn TextMeshPro và gán vào `Coin Label` trong Inspector. Khi Level01 được nạp, `OnEnable` nhận GameSession, đăng ký sự kiện rồi đọc giá trị ban đầu; khi scene bị unload, `OnDisable` hủy đăng ký.

**Ý nghĩa của việc đọc trạng thái ngay trong OnEnable:** nếu một HUD xuất hiện sau khi điểm đã thay đổi, nó vẫn hiển thị giá trị mới nhất, ngay cả khi không chứng kiến các sự kiện `CoinsChanged` trước đó.

**Ý nghĩa của việc OnDisable hủy đăng ký:** một GameSession tồn tại lâu không được giữ callback trỏ vào HUD của scene đã biến mất. Nếu không hủy, sự kiện có thể gọi vào đối tượng đã bị destroy hoặc tích lũy nhiều listener qua nhiều lần mở Level01.

Với dự án thực tế, một HUD có thể cần thêm phương thức rebinding khi GameSession được thay thế lúc runtime. Ví dụ này giả định GameSession được bootstrap trước HUD và tồn tại ổn định trong suốt phiên chơi.

## 7. Vì sao không nên giữ tham chiếu trực tiếp tới UI và camera của scene cũ?

Giả sử AudioManager được giữ xuyên scene và lưu một trường `[SerializeField] private Camera currentCamera;` trỏ tới camera của Level01. Khi Level01 bị unload, Camera đó bị hủy. Biến vẫn có thể giữ một tham chiếu managed tới đối tượng Unity không còn hợp lệ.

Điều tương tự xảy ra với:

- HUD, Canvas, nút bấm của màn cũ;
- Player hoặc target được tạo theo từng level;
- Transform của điểm spawn hoặc cửa thoát thuộc scene cũ;
- Collider, Renderer, Animator hay AudioSource của object đã bị hủy;
- danh sách enemy của scene trước được giữ trong singleton hoặc cache tĩnh.

Một giải pháp dễ bảo trì là **service xuyên scene giữ state/khả năng dùng chung**, trong khi scene mới tự tạo object và tự nối với service. Ví dụ, LevelHud ở mục trước chủ động đăng ký GameSession khi `OnEnable`, thay vì GameSession cố gắng tìm HUD theo tên qua mỗi lần tải scene.

### Khi cần kết nối tới scene mới

Có ba hướng phổ biến:

1. **Scene-local binding:** component trong scene mới lấy dịch vụ đã biết và đăng ký/khởi tạo khi bắt đầu hoạt động. Đây là phương án của `LevelHud`.
2. **Explicit registration:** một component mới gọi `RegisterCurrentCamera(camera)`, và khi bị hủy sẽ gọi `Unregister...` trên service. Service cần kiểm tra object hiện tại khi dọn để tránh xóa nhầm tham chiếu của scene khác.
3. **Scene loaded callback:** một manager bắt sự kiện `SceneManager.sceneLoaded` để điều phối công việc sau khi scene nạp xong. Cần hiểu thời điểm callback và vòng đời các component liên quan, tránh tìm object bằng tên liên tục.

Không nên dùng `GameObject.Find("Player")` trong mỗi `Update` để khôi phục tham chiếu. Nếu target thay đổi, game nên thông báo ở điểm respawn hoặc gán lại target ở bước khởi tạo scene; việc tìm toàn scene mỗi frame vừa khó dự đoán vừa có thể tốn chi phí.

## 8. Theo dõi sự kiện tải scene và tránh đăng ký trùng

`SceneManager.sceneLoaded` cho phép một script được thông báo khi scene đã được nạp. Ví dụ observer cần sống qua nhiều scene:

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneLoadObserver : MonoBehaviour
{
    private void OnEnable()
    {
        SceneManager.sceneLoaded += HandleSceneLoaded;
    }

    private void OnDisable()
    {
        SceneManager.sceneLoaded -= HandleSceneLoaded;
    }

    private void HandleSceneLoaded(Scene scene, LoadSceneMode mode)
    {
        Debug.Log("Đã nạp scene: " + scene.name
                  + " / chế độ: " + mode, this);
    }
}
~~~

Đặt `SceneLoadObserver` trên một **đối tượng đã được duy trì** hoặc một service trong scene tồn tại lâu, tùy nhu cầu. Đoạn mã chỉ log và không tự gọi `DontDestroyOnLoad`; muốn observer tồn tại xuyên các lần tải `Single`, hãy đặt nó cùng root đã được giữ hoặc đánh dấu root phù hợp.

Đăng ký ở `OnEnable` và hủy ở `OnDisable` nhằm tránh callback tích lũy. Nếu không hủy, một singleton sống lâu có thể giữ listener của object đã bị unload. Nếu dùng lambda để đăng ký, phải lưu chính delegate đó mới hủy đúng được; tạo một lambda mới trong `-=` không phải cách hủy đăng ký an toàn.

**Chú ý thời điểm:** `sceneLoaded` được phát sau khi quá trình tải scene hoàn thành một số bước khởi tạo, nhưng không có nghĩa mọi service do gameplay tự tạo sau đó đã sẵn sàng. Không nên phụ thuộc vào việc toàn bộ logic trong `Start` của tất cả component đã chạy trước handler này. Khi có thứ tự bắt buộc, dùng giao thức khởi tạo rõ ràng giữa những component liên quan.

## 9. Chuyển scene và giữ đối tượng trong quy trình gameplay

Khi làm nút “Start”, “Next Level” hoặc “Back to Menu”, có thể tải scene bằng API trong namespace `UnityEngine.SceneManagement`.

### 9.1. Chuyển scene với Single

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class SceneTransitionButton : MonoBehaviour
{
    [SerializeField] private string destinationScene = "Level01";

    private bool isLoading;

    public void GoToScene()
    {
        if (isLoading)
            return;

        if (!Application.CanStreamedLevelBeLoaded(destinationScene))
        {
            Debug.LogError("Scene chưa sẵn sàng để load: "
                           + destinationScene, this);
            return;
        }

        isLoading = true;
        SceneManager.LoadSceneAsync(
            destinationScene,
            LoadSceneMode.Single
        );
    }
}
~~~

Trong scene Menu, gắn script lên GameObject phù hợp, điền `Destination Scene` và nối `GoToScene()` vào sự kiện của nút UI. `isLoading` giúp tránh nhiều lần nhấn tạo ra nhiều yêu cầu tải. Giá trị guard thuộc component của scene cũ, và component này sẽ bị hủy khi tải scene mới bằng `Single`.

Hãy đưa các scene cần tải vào danh sách scene được sử dụng cho build trong **Build Profiles** hoặc **Build Settings** (tên giao diện tùy phiên bản Unity), rồi xác minh tên hoặc đường dẫn scene mà mã sử dụng. `Application.CanStreamedLevelBeLoaded` là kiểm tra bước đầu; bản build thực tế vẫn cần kiểm thử để phát hiện lỗi tài nguyên và hệ thống khác.

### 9.2. Bắt đầu ván mới trước khi vào màn đầu

Nút “New Game” cần khởi tạo dữ liệu ván rồi mới tải scene:

~~~csharp
using UnityEngine;
using UnityEngine.SceneManagement;

public sealed class NewGameButton : MonoBehaviour
{
    public void StartNewGame()
    {
        if (GameSession.Instance == null)
        {
            Debug.LogError("GameSession chưa được khởi tạo.", this);
            return;
        }

        if (!Application.CanStreamedLevelBeLoaded("Level01"))
        {
            Debug.LogError("Level01 chưa có trong cấu hình build.", this);
            return;
        }

        GameSession.Instance.BeginNewRun();
        SceneManager.LoadSceneAsync("Level01", LoadSceneMode.Single);
    }
}
~~~

Điểm quan trọng là **trách nhiệm reset state thuộc hành động bắt đầu ván mới**. Nếu người chơi chuyển từ Level01 sang Level02, không tự gọi `BeginNewRun` nên số xu hoặc dữ liệu cần duy trì vẫn còn.

### 9.3. Chuyển scene bất đồng bộ không đồng nghĩa mọi thứ đều sẵn sàng

`LoadSceneAsync` cho phép Unity tải scene theo quy trình bất đồng bộ và trả về `AsyncOperation`. Nếu cần hiển thị tiến độ và khóa input, có thể quản lý trạng thái tải trong một màn loading hoặc service chuyển scene riêng. Không tự giả định rằng mọi asset lớn sẽ nạp ngay lập tức hoặc màn mới không giật khi bắt đầu.

Ngay sau khi tải scene, có thể cần thêm bước dựng UI, khởi tạo enemy, binding camera, nạp asset bổ sung hoặc khởi động các hệ thống. Khi thiết kế trò chơi có loading screen, cần xác định điều kiện **gameplay sẵn sàng nhận input** rõ hơn chỉ một cờ “scene đã tải”.

## 10. DontDestroyOnLoad so với một scene giữ lâu bằng Additive

Không phải dự án nào cũng cần dùng `DontDestroyOnLoad` cho tất cả dịch vụ. Một lựa chọn khác là giữ **Bootstrap/PersistentServices scene** luôn được tải, và nạp các scene nội dung bằng `Additive`.

~~~text
Đang tải đồng thời:
  Bootstrap / Services (không unload trong phiên)
  Level01             (nạp Additive)

Chuyển khu vực:
  Unload Level01
  Load Level02 Additive

Vẫn còn:
  Bootstrap / Services
  Level02
~~~

Ví dụ thao tác API ở mức ý tưởng:

~~~csharp
using UnityEngine.SceneManagement;

// Nạp thêm nội dung trong khi scene dịch vụ vẫn ở lại.
SceneManager.LoadSceneAsync("Level02", LoadSceneMode.Additive);

// Khi chắc chắn không còn cần Level01, dỡ Level01.
SceneManager.UnloadSceneAsync("Level01");
~~~

Hai dòng ví dụ là thao tác độc lập cần đặt trong **quy trình điều phối chuyển scene**; không nên dỡ Level01 trước khi bảo đảm Level02 và các phụ thuộc cần thiết đã sẵn sàng. Trong sản phẩm thực tế, phải xử lý trạng thái đang tải, lỗi, quyền sở hữu đối tượng và chọn active scene khi phù hợp.

### Chú ý khi dùng Additive

- Nếu scene chứa service bị `UnloadSceneAsync`, các GameObject bình thường của nó cũng bị hủy. “Đã tải Additive” không có nghĩa tự động tồn tại mãi.
- Có thể cần gọi `SceneManager.SetActiveScene(scene)` để chọn scene đích cho thao tác tạo GameObject mới và những hành vi phụ thuộc active scene. **Active scene không đồng nghĩa scene duy nhất đang tải**.
- Nếu có hai scene cùng chứa camera, AudioListener, EventSystem, hệ thống input hoặc ánh sáng, cần tránh các xung đột do nhiều đối tượng có cùng vai trò cùng hoạt động.
- Scene unload có thể dỡ đối tượng scene, nhưng không có nghĩa mọi tài nguyên không còn sử dụng đều được giải phóng ngay lập tức. Cần đo và quản lý bộ nhớ khi tải nội dung nặng liên tục.

| Tiêu chí | DontDestroyOnLoad | Bootstrap scene được giữ bằng Additive |
| --- | --- | --- |
| Cơ chế | Chuyển những root được đánh dấu sang vùng duy trì của engine | Giữ một scene dịch vụ luôn loaded |
| Quản lý trong Editor | Object có thể xuất hiện ở vùng đặc biệt lúc Play | Các service còn được gom trong một scene dễ quan sát |
| Phù hợp | Một vài manager/service đơn giản cần sống xuyên scene | Hệ thống lớn cần vòng đời, phụ thuộc và quy trình tải scene rõ |
| Nguy cơ | Tạo trùng singleton, object giữ tham chiếu scene cũ | Unload nhầm scene dịch vụ, nhiều scene cùng có camera/UI |
| Điều cần làm | Chống tạo trùng, reset state, dọn subscription | Điều phối nạp/dỡ, active scene, thứ tự khởi tạo và dọn bộ nhớ |

Không bắt buộc chọn một cách cho mọi nhu cầu. Dự án nhỏ có thể dùng `DontDestroyOnLoad` cho GameSession và AudioManager; dự án lớn có thể tổ chức một scene dịch vụ riêng. Chọn dựa trên **vòng đời thực tế**, mức phức tạp và nhu cầu kiểm thử.

## 11. Hạn chế rò rỉ và lỗi khi đối tượng tồn tại lâu

Một manager còn sống sau nhiều giờ chơi có thể tích lũy tham chiếu hoặc listener nếu không quản lý quyền sở hữu.

### 11.1. Rò rỉ sự kiện

Một event trong manager sống xuyên scene giữ delegate của `LevelHud` trong scene cũ sẽ khiến callback được gọi ngay cả khi LevelHud không còn hợp lệ. Cặp đăng ký/hủy ở `OnEnable`/`OnDisable` như ví dụ mục 6 ngăn lỗi phổ biến này.

Nếu một object không dùng `OnDisable` để ngừng lắng nghe, cần có một thời điểm dọn khác theo thiết kế. Không dựa vào việc GC sẽ tự làm sạch delegate khi publisher đang giữ reference đến subscriber.

### 11.2. Manager tạo trùng

Nếu cả Menu và Level đều có AudioManager, hoặc mỗi lần trở về menu đều `Instantiate` service mới, có thể xuất hiện hai nhạc nền phát cùng lúc. Kiểm tra số instance trong Hierarchy; đặt guard trong `Awake` và dùng một luồng bootstrap duy nhất. Không ghép UI hay những object scene thiết yếu làm con của service có thể bị hủy vì trùng.

### 11.3. Persistent object giữ tài nguyên quá lâu

Một root duy trì chứa hàng trăm prefab enemy, particle system, texture hoặc danh sách asset có thể khiến bộ nhớ cao trong toàn bộ phiên chơi. Chỉ giữ những gì phục vụ nhu cầu xuyên scene. Đối tượng level thường nên bị hủy cùng scene, trừ khi có lý do cụ thể để giữ lại.

### 11.4. Static state và Enter Play Mode Options

`DontDestroyOnLoad` không phải giải pháp cho mọi vấn đề singleton tĩnh khi Editor tắt Domain Reload. Nếu có thay đổi cấu hình Enter Play Mode Options, thử **Play → Stop → Play** nhiều lần mà không sửa script; quan sát số manager, số listener và trạng thái ban đầu. Nếu project dùng reset static vào lúc runtime startup, quy trình đó phải phù hợp với cách scene và object được khởi tạo trong cấu hình thử.

### 11.5. Lưu tiến độ thật sự

`GameSession.Coins` có thể theo người chơi từ Level01 đến Level02 nhưng mất khi ứng dụng kết thúc. Nếu yêu cầu giữ tiến độ qua lần mở game, hãy xác định chính sách save/load, dữ liệu phiên bản, thời điểm ghi, kiểm tra lỗi file và hành vi khôi phục. Dữ liệu bền vững cần được quản lý tách biệt khỏi vòng đời GameObject.

## 12. Kiểm thử chuyển scene và đo trên bản build

Một hệ thống duy trì đối tượng phải đúng **sau nhiều lần chuyển scene**, không chỉ ở lần đầu. Nên có ít nhất các trường hợp sau:

| Ca kiểm thử | Kết quả mong đợi |
| --- | --- |
| Boot → Menu | Một GameSession và một AudioManager đã được tạo. |
| Menu → Level01 | Dịch vụ vẫn tồn tại; camera, Player, HUD của Level01 được tạo bình thường. |
| Level01 → Level02 | GameSession giữ điểm; HUD Level02 hiển thị giá trị điểm hiện tại. |
| Level02 → Menu → New Game | Chỉ khi chọn New Game, điểm mới được reset về 0. |
| Quay lại menu nhiều lần | Không phát nhiều AudioSource cùng lúc, không có manager trùng. |
| Gọi tăng điểm sau khi unload scene cũ | Không có callback tới LevelHud đã bị hủy. |
| Mở một scene Level trực tiếp trong Editor | Dự án có quy trình rõ để bootstrap service hoặc thông báo thiếu service dễ hiểu. |
| Tắt một manager hoặc unload scene dịch vụ khi dùng Additive | Dịch vụ có vòng đời và quy tắc dọn rõ, không để các tham chiếu ngoài ý muốn. |
| Đóng và mở lại Player/build | GameSession được tạo mới; tiến độ chỉ được khôi phục nếu hệ save/load chủ động thực hiện. |

### Kiểm tra hiệu năng và bộ nhớ

Dùng **Unity Profiler**, Memory Profiler nếu có, và công cụ nền tảng để quan sát:

1. Số lượng GameObject và các loại manager trước/sau nhiều lượt chuyển scene.
2. Mức sử dụng bộ nhớ và asset còn tham chiếu khi level cũ được dỡ.
3. CPU và frame time khi `LoadSceneAsync`, khởi tạo HUD, spawn Player và các hệ thống gameplay.
4. AudioSource có nhân đôi hoặc AudioListener bị trùng không.
5. Lỗi `MissingReferenceException`, `NullReferenceException`, callback gọi lặp trong Console hoặc log của bản build.

Không kết luận bộ nhớ bị rò rỉ chỉ từ việc một chỉ số tăng ở một frame đơn lẻ: hệ thống cấp phát, cache và thu gom rác có thể khiến bộ nhớ thay đổi theo thời gian. Đo trong cùng chuỗi chuyển scene lặp lại, xác định object/asset nào còn được giữ và lý do chúng vẫn có reference.

**Editor không thay thế bản build.** Phải kiểm tra trên nền tảng đích với cấu hình build thực tế, đặc biệt khi game có asset lớn, âm thanh, kết nối mạng, tải scene bất đồng bộ hoặc giới hạn bộ nhớ của điện thoại.

## 13. Tình huống thực hành: điểm và âm thanh xuyên ba scene

**Bối cảnh:** phát triển một game 2D nhỏ có ba scene `Boot`, `MainMenu` và `Level01`. Người chơi có thể vào màn, nhặt ba coin, trở về menu rồi chơi ván mới.

### Dữ kiện và mục tiêu

- `Boot` là scene mở đầu của bản build, tạo các service lâu dài rồi chuyển đến `MainMenu`.
- `MainMenu` có nút **New Game**. Khi nhấn, GameSession đặt `Coins = 0` rồi tải `Level01`.
- `Level01` có Player, ba Coin, Camera và `LevelHud`. Mỗi coin được nhặt chỉ tăng điểm một lần; UI thay đổi `0` → `1` → `2` → `3`.
- `PersistentAudioManager` có thể phát âm thanh xác nhận trong Menu và Level01 mà không bị tạo lại khi chuyển scene.
- Khi quay lại Menu, GameSession vẫn giữ điểm của ván vừa chơi, đến khi người chơi chọn **New Game** tiếp theo.
- Mục tiêu kiểm thử: sau **ba chu kỳ** Menu → Level01 → Menu, chỉ có một GameSession và một AudioManager; không còn subscription từ HUD của scene đã bị unload.

### Các bước triển khai

1. Tạo `Boot`, `MainMenu` và `Level01`; đưa chúng vào danh sách scene dùng cho build và đặt Boot ở vị trí khởi động.
2. Trong Boot, tạo các root `GameSession` và `AudioManager`, gắn script ở mục 4 và mục 6; gắn `DontDestroyOnLoad` theo những script đã viết.
3. Tạo controller trong Boot để chuyển sang `MainMenu` sau khi service đã được khởi tạo. Chỉ chuyển khi điều kiện khởi tạo cần thiết đã đáp ứng.
4. Trong MainMenu, tạo nút New Game, nối đến `NewGameButton.StartNewGame` ở mục 9.
5. Trong Level01, tạo một `LevelHud` có `TMP_Text`; nối nhãn vào Inspector. Thiết kế một cơ chế cho coin thông báo `GameSession.Instance.CollectCoin()` khi người chơi nhặt một vật phẩm hợp lệ.
6. Tạo nút quay lại menu bằng `SceneTransitionButton`, đặt `destinationScene = "MainMenu"`.
7. Chạy từ Boot. Nhặt một số coin, quay về Menu, vào lại Level01 **không chọn New Game nếu muốn thử giữ dữ liệu**, hoặc chọn New Game để xác nhận hệ thống reset tại đúng thời điểm.
8. Lặp chuyển scene ít nhất ba lần, quan sát số manager trong Hierarchy, Console và việc HUD mới đồng bộ trạng thái.
9. Tạo build độc lập, chạy từ đầu và kiểm tra cùng chuỗi thao tác.

**Lưu ý về bước 7:** `NewGameButton.StartNewGame` cố ý reset `Coins`; vì vậy nếu luôn bấm New Game để quay vào Level01 thì số điểm phải về 0. Muốn **thử tiếp tục phiên** mà không reset, cần một hành động Resume/Continue riêng chỉ tải Level01 mà không gọi `BeginNewRun`. Đây là hai nghiệp vụ khác nhau.

### Bảng ghi kết quả

| Hành động | Trạng thái GameSession | Đối tượng trong scene | Điều cần xác minh |
| --- | --- | --- | --- |
| Chạy Boot | Chỉ một instance | Các services được dựng | Không tạo trùng |
| Mở MainMenu | Dịch vụ vẫn sống | Menu UI, Camera của Menu | Âm thanh phát bình thường |
| New Game → Level01 | `Coins = 0` | Player và LevelHud mới | HUD hiển thị 0 |
| Nhặt hai coin | `Coins = 2` | Hai coin đã được xử lý | HUD hiển thị 2; mỗi coin tính một lần |
| Trở về MainMenu | `Coins = 2` | HUD và Player cũ bị dỡ | Không còn callback UI cũ |
| Resume → Level01 | `Coins = 2` | HUD mới được tạo | HUD đọc 2 ngay khi khởi tạo |
| MainMenu → New Game | `Coins = 0` | HUD của ván mới được tạo | Reset đúng thời điểm |
| Lặp ba chu kỳ | Chỉ một GameSession | Không tích lũy manager hay UI cũ | Console và Hierarchy nhất quán |

### Gợi ý phát triển thêm

Khi bài thực hành đã đúng, thử mở rộng `Level02` và thêm một AudioClip nền. Thiết kế quy tắc giữ nhạc xuyên màn hoặc chuyển nhạc mượt theo từng khu vực; cân nhắc chỉ thay clip sau khi kiểm tra tình trạng AudioSource hiện tại. Nếu thêm Save/Load, hãy lưu một dữ liệu đơn giản như điểm cao nhất rồi kiểm tra khác biệt giữa **tiếp tục scene** và **đóng/mở lại ứng dụng**.

## 14. Các lỗi thường gặp và cách khắc phục

| Triệu chứng | Nguyên nhân có thể | Hướng xử lý |
| --- | --- | --- |
| Nhạc phát chồng sau khi vào Level | Có hai AudioManager vì nhiều scene cùng tạo | Thêm guard tránh singleton trùng; khởi tạo service từ một nơi rõ ràng. |
| Điểm bị reset khi sang Level02 | `BeginNewRun` được gọi khi chuyển mọi scene | Chỉ reset khi bắt đầu ván mới; giữ GameSession qua scene. |
| HUD màn mới hiển thị 0 dù điểm hiện tại là 5 | HUD chỉ nghe sự kiện mới, không đọc state hiện tại | Đọc `GameSession.Coins` ngay khi bind, sau đó tiếp tục lắng nghe sự kiện. |
| Lỗi gọi callback trên HUD đã bị destroy | GameSession còn giữ delegate của scene cũ | Hủy đăng ký trong `OnDisable` hoặc bước dọn thích hợp. |
| Manager giữ tham chiếu đến Camera/Player cũ | Scene object bị hủy khi load Single | Dùng scene-local binding hoặc cấp lại tham chiếu khi vào scene mới. |
| Chạy Level01 trực tiếp trong Editor bị null Instance | Chưa chạy Boot | Dùng quy trình khởi tạo thử nghiệm rõ; build chạy từ Boot. |
| Gọi DontDestroyOnLoad nhưng object vẫn bị hủy hoặc cảnh báo | Dùng trên GameObject con không phù hợp | Đặt service ở root hoặc đánh dấu root đúng. |
| Additive load rồi có hai AudioListener/camera | Nhiều scene cùng có thành phần điều khiển hoạt động | Quy định scene nào sở hữu camera/âm thanh/input tại từng thời điểm. |
| Bộ nhớ tăng sau nhiều lượt chuyển scene | Persistent manager giữ prefab, asset hoặc collection của level cũ | Profile reference và giải phóng/đặt lại state thuộc level khi không còn cần. |
| Sau Stop/Play trong Editor xuất hiện state lạ | Tắt Domain/Scene Reload và còn singleton/event tĩnh | Thử lại bằng chế độ reload đầy đủ; bổ sung quy trình reset tương thích. |

## 15. Câu hỏi tự kiểm tra

**Câu hỏi 1.** Vì sao cần dùng `DontDestroyOnLoad` cho một AudioManager nhưng thường không cần dùng cho HUD riêng của Level01?

**Câu hỏi 2.** `LoadSceneMode.Single` và `LoadSceneMode.Additive` khác nhau ra sao về vòng đời đối tượng? Điều gì xảy ra khi unload một scene đã nạp bằng Additive?

**Câu hỏi 3.** Một GameSession tồn tại xuyên scene vẫn chứa delegate của HUD cũ. Hãy giải thích vì sao điều này nguy hiểm và cách phòng tránh bằng `OnEnable`/`OnDisable`.

**Câu hỏi 4.** Tại sao AudioManager singleton cần kiểm tra duplicate trong `Awake`? Vì sao root service không nên chứa nhiều đối tượng gameplay không liên quan?

**Câu hỏi 5.** Đặt `Coins = 0` trong `Awake` của LevelHud có phù hợp nếu điểm phải được giữ từ Level01 sang Level02 không? Bạn sẽ đặt reset ở đâu?

**Câu hỏi 6.** Một Player phải giữ nguyên qua nhiều scene. Ngoài `DontDestroyOnLoad`, game còn cần xử lý những gì về spawn, physics, camera và scene-local references?

**Bài tập vận dụng:** Triển khai game ba scene ở mục 13, chụp lại trạng thái Hierarchy qua ba lần chuyển scene, ghi điểm trước/sau, kiểm tra Console và thử bản build. Thêm `Level02` và xác nhận HUD mới đọc cùng GameSession. Sau đó viết một đoạn ngắn giải thích vì sao chọn `DontDestroyOnLoad` thay vì giữ Bootstrap bằng Additive, hoặc ngược lại, dựa trên vòng đời đối tượng bạn đang có.

**Tự đối chiếu:** Cách triển khai đạt yêu cầu khi chỉ có những service cần thiết tồn tại xuyên scene; không tạo trùng, không giữ tham chiếu HUD/Player cũ; dữ liệu phiên được giữ hoặc reset theo đúng hành động người chơi; trạng thái được kiểm tra qua nhiều lượt chuyển scene và trong bản build chạy độc lập.
