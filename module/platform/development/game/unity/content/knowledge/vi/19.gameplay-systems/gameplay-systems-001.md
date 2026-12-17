# Thiết kế vòng chơi, điều kiện thắng thua và trạng thái trò chơi trong Unity

Một game có thể chạy đúng animation, physics và input nhưng vẫn gặp lỗi nghiêm trọng: người chơi nhận sát thương sau khi đã thắng, bấm **Restart** rồi bộ đếm thời gian của lượt trước vẫn chạy, hai sự kiện cùng hiển thị màn thắng/thua, hoặc game vẫn cho nhặt vật phẩm khi đang pause. Nguyên nhân thường không nằm ở một `Collider` hay một nút UI, mà ở việc **chưa có nơi xác định luật chơi và trạng thái hiện tại một cách thống nhất**.

Một **gameplay loop** mô tả chuỗi hoạt động mà người chơi lặp lại: nhận mục tiêu → hành động → nhận phản hồi → tiến triển hoặc thất bại → tiếp tục lượt mới. **Điều kiện thắng/thua** là quy tắc đánh giá kết quả. **Game state machine** quy định ở mỗi thời điểm game đang sẵn sàng, đang chơi, tạm dừng hay kết thúc, và những thao tác nào hợp lệ trong trạng thái đó.

Bài học thuộc chương **Hệ thống gameplay** của module **GAME_UNITY**, hướng đến phát triển và phát hành trò chơi Unity bằng scene, GameObject và prefab, lập trình C#/MonoBehaviour, phối hợp vật lý, hình ảnh, âm thanh, tài nguyên và đo hiệu năng trên thiết bị đích. Chúng ta sẽ xây một vòng chơi nhỏ có thể triển khai và kiểm thử được, thay vì chỉ định nghĩa các khái niệm trừu tượng.

## 1. Mục tiêu học tập

Sau bài này, người học có thể:

1. Phân biệt **core loop**, vòng chơi một lượt (*run/round*) và vòng tiến triển qua nhiều màn.
2. Viết rõ mục tiêu, điều kiện thắng, điều kiện thua, ưu tiên khi kết quả cạnh tranh và quy tắc khởi động lại.
3. Thiết kế state machine với các trạng thái `Ready`, `Playing`, `Paused`, `Won` và `Lost`.
4. Đặt trách nhiệm kiểm tra luật trong một **gameplay coordinator**, không phân tán điều kiện thắng/thua ở UI, vật phẩm và enemy.
5. Viết C# MonoBehaviour quản lý HP, vật phẩm, đồng hồ đếm ngược, cổng thoát và chuyển trạng thái.
6. Nối Collider trigger, HUD và input mà không khiến callback thay đổi dữ liệu sau khi lượt đã kết thúc.
7. Quản lý `Time.timeScale`, reload scene, chuyển màn, pause/resume và các tác vụ đang chạy dở.
8. Lập bảng kiểm thử theo trạng thái và xác minh game trong Unity Editor lẫn bản build.

## 2. Định nghĩa vòng chơi trước khi viết code

Hãy dùng một ví dụ xuyên suốt: **nhân vật có 3 HP, phải nhặt đủ 3 tinh thể rồi đi vào cổng thoát trong 90 giây**.

- **Bắt đầu:** người chơi ở màn Ready, nhấn Start để vào Playing.
- **Hành động:** di chuyển, tránh bẫy, nhặt tinh thể và tìm đường tới cổng.
- **Phản hồi:** HUD hiển thị số tinh thể, HP và thời gian còn lại; VFX/SFX thông báo mỗi thay đổi.
- **Tiến triển:** nhặt một tinh thể tăng tiến độ mục tiêu.
- **Thắng:** trong khi đang Playing, đã có ít nhất 3 tinh thể, còn HP, còn thời gian và **đi vào cổng thoát**.
- **Thua:** HP về 0 hoặc thời gian hết khi chưa có kết quả cuối.
- **Kết thúc lượt:** chỉ một kết quả Won hoặc Lost được xác nhận; game hiện UI kết quả.
- **Lặp lại:** Restart tải lại màn; Play Next có thể chuyển sang level kế tiếp theo tiến trình đã thiết kế.

### Ba cấp độ vòng lặp

| Cấp độ | Câu hỏi | Ví dụ |
| --- | --- | --- |
| **Core loop** (giây) | Người chơi lặp hành động nào? | Di chuyển → quan sát → né nguy hiểm → nhặt |
| **Round/level loop** (phút) | Một lượt bắt đầu và kết thúc thế nào? | Nhặt đủ 3 tinh thể và thoát trước 90 giây |
| **Progression loop** (nhiều màn) | Tại sao chơi lượt tiếp theo? | Mở Level02, nâng độ khó, lưu thành tích |

Không nên dùng một bộ đếm `score` để trả lời cả ba loại câu hỏi. **Score** có thể là thành tích, **progress** là số mục tiêu đã đạt, còn **phase** là trạng thái của lượt. Các giá trị này liên quan nhưng không đồng nhất.

## 3. Biến luật thành các điều kiện có thể kiểm tra

Với ví dụ trên, gọi:

- \(C\): số tinh thể đã nhặt; \(C_{\mathrm{required}} = 3\).
- \(H\): HP hiện tại; \(H_{\mathrm{max}} = 3\).
- \(T\): thời gian còn lại tính bằng giây; \(T_{\mathrm{start}} = 90\).
- \(E\): sự kiện **Player đi vào cổng thoát**.
- \(S\): trạng thái lượt.

Một lần hoàn thành hợp lệ khi:

\[
\mathrm{WinRequest} =
(S=\mathrm{Playing}) \land
(C\ge 3) \land
(H>0) \land
(T>0) \land E
\]

Một lần thua hợp lệ khi đang Playing và:

\[
\mathrm{LoseRequest} =
(H\le 0)\lor(T\le 0)
\]

Hai điều cần được quyết định **trước khi triển khai**:

1. Nhặt đủ 3 tinh thể **không tự thắng**; người chơi phải đi vào cổng sau khi đã có đủ.
2. Khi đã chuyển sang `Won` hoặc `Lost`, không có event nhặt, damage hay timer nào được phép đổi kết quả của lượt.

### Trường hợp cạnh tranh cùng frame

Unity có thể phát callback trigger/physics và `Update` ở các thời điểm khác nhau. Nếu Player nhận damage chí mạng và bước vào cổng gần như đồng thời, không được tự giả định cả hai event sẽ đến theo một thứ tự cố định giữa mọi cấu hình.

Bài thực hành dùng chính sách **“sự kiện kết thúc hợp lệ đầu tiên được coordinator chấp nhận sẽ khóa kết quả”**. Sau khi đã `Won`, damage bị bỏ qua; sau khi đã `Lost`, vào cổng không thể chuyển sang thắng. Nếu sản phẩm yêu cầu **thua luôn ưu tiên hơn thắng trong cùng simulation tick**, cần **thu thập các yêu cầu kết thúc** và phân xử một lần ở điểm đồng bộ rõ ràng; đây là một thiết kế khác, không nên tuyên bố ưu tiên chỉ bằng thứ tự các callback.

## 4. Thiết kế state machine

Sử dụng năm trạng thái:

| Trạng thái | Cho điều khiển Player? | Đồng hồ lượt chạy? | UI hiển thị |
| --- | :---: | :---: | --- |
| `Ready` | Không | Không | Nút Start và hướng dẫn |
| `Playing` | Có | Có | HP, tinh thể, thời gian |
| `Paused` | Không | Không | Menu Pause; có thể Resume |
| `Won` | Không | Không | Màn thắng; Restart/Next |
| `Lost` | Không | Không | Màn thua; Restart |

~~~mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Playing: StartRun
    Playing --> Paused: Pause
    Paused --> Playing: Resume
    Playing --> Won: Đủ mục tiêu + vào cổng
    Playing --> Lost: HP = 0 hoặc hết giờ
    Won --> Ready: Reload scene
    Lost --> Ready: Reload scene
~~~

**Bất biến (*invariants*):**

- Chỉ một nguồn giữ `CurrentPhase`, không có cờ `isPlaying`, `isDead`, `isPaused` ở nhiều manager cùng cạnh tranh.
- Chỉ `Playing` được phép thay đổi số tinh thể, nhận damage gameplay và chạy timer.
- `Paused` không phải `Lost`; resume quay về Playing với HP/tiến độ/thời gian đang có.
- `Won` và `Lost` là **trạng thái kết thúc** của một run: không được gọi lại hàm hoàn tất từ sự kiện trùng.
- Restart tạo run mới với dữ liệu khởi đầu được reset rõ; không cộng dồn dữ liệu lượt cũ ngoài ý muốn.

### Bảng chuyển trạng thái

| Trạng thái cũ | Yêu cầu | Trạng thái mới | Phản ứng |
| --- | --- | --- | --- |
| Ready | StartRun | Playing | Reset HP/tinh thể/clock; mở điều khiển |
| Playing | Pause | Paused | Tạm dừng timer và mô phỏng theo chính sách |
| Paused | Resume | Playing | Tiếp tục từ dữ liệu đang giữ |
| Playing | Win hợp lệ | Won | Khóa kết quả và UI thắng |
| Playing | Damage chí mạng/hết giờ | Lost | Khóa kết quả và UI thua |
| Won/Lost | Collect/Damage/Win/Resume | Không đổi | Bỏ qua yêu cầu không hợp lệ |
| Won/Lost | Restart | Ready của scene tải mới | Reset toàn bộ dữ liệu một lượt |

Việc đặt bảng trước khi viết mã là cách làm rõ những hành vi mà một enum đơn thuần chưa giải thích được.

## 5. Chia trách nhiệm giữa các hệ gameplay

Một thiết kế nhỏ dễ bảo trì nên có các lớp trách nhiệm:

~~~mermaid
flowchart LR
    P[Player / Hazards / Pickups] --> E[Gameplay Events]
    E --> F[GameFlowController]
    F --> R[HP / Objective / Timer / Phase]
    F --> H[RunHUD]
    F --> I[Gameplay Input Gate]
    F --> A[Audio / VFX observers]
    F --> N[Scene Transition / Progression]
~~~

| Thành phần | Sở hữu điều gì? | Không nên sở hữu |
| --- | --- | --- |
| **GameFlowController** | Run phase, điều kiện chuyển phase, dữ liệu luật đơn giản | Điều khiển từng animation hoặc xử lý trực tiếp input mọi thiết bị |
| **CrystalPickup** | Phát hiện Player chạm vật và chỉ tiêu thụ khi được chấp nhận | Tự gọi màn thắng và tự sửa HUD |
| **DamageZone** | Phát sự kiện damage theo quy tắc tiếp xúc | Quyết định toàn bộ game đã thua hay chưa |
| **ExitGate** | Phát sự kiện đi vào cổng | Tự chuyển scene khi chưa kiểm tra objective |
| **RunHUD** | Trình bày HP, tinh thể, time, phase | Trở thành nguồn sự thật của HP/score |
| **PlayerController** | Di chuyển, va chạm, animation nhân vật | Tự quyết định reset scene/Next Level |
| **Level/Progression Service** | Thành tích qua màn, unlock, save/load | Lấy trạng thái HUD làm dữ liệu lưu |

Ở dự án lớn, dữ liệu HP, objective và timer có thể được tách thành các model/service và phát event. Nhưng trong một bài nền tảng, có **một coordinator dễ nhìn thấy mọi đường chuyển state** giúp tránh sai luật hơn một event bus phức tạp chưa cần thiết.

## 6. Ví dụ C#: GameFlowController quản lý một lượt

Tạo file `GameFlowController.cs`. Đây là bộ điều phối của một **màn đơn lẻ**. Các script trigger gọi API công khai của nó; chúng không viết trực tiếp vào bộ đếm hoặc trạng thái.

~~~csharp
using System;
using UnityEngine;
using UnityEngine.SceneManagement;

public enum RunPhase
{
    Ready,
    Playing,
    Paused,
    Won,
    Lost
}

public sealed class GameFlowController : MonoBehaviour
{
    [Header("Run Rules")]
    [SerializeField, Min(1)] private int requiredCrystals = 3;
    [SerializeField, Min(1)] private int maxHealth = 3;
    [SerializeField, Min(1f)] private float roundSeconds = 90f;

    [Header("References")]
    [SerializeField] private RunHUD hud;
    // Chỉ gán những gameplay controllers do GameFlow sở hữu.
    // Không tắt UI input hoặc Pause/Resume input ở đây.
    [SerializeField] private Behaviour[] gameplayControllers;

    public RunPhase Phase { get; private set; }
    public int Collected { get; private set; }
    public int Health { get; private set; }
    public float RemainingSeconds { get; private set; }

    public event Action<RunPhase> PhaseChanged;

    private int lastShownSecond;

    private void Awake()
    {
        Phase = RunPhase.Ready;
        Health = maxHealth;
        Collected = 0;
        RemainingSeconds = roundSeconds;
        lastShownSecond = Mathf.CeilToInt(RemainingSeconds);
        ApplyPhase();
    }

    public void StartRun()
    {
        if (Phase != RunPhase.Ready)
            return;

        Health = maxHealth;
        Collected = 0;
        RemainingSeconds = roundSeconds;
        lastShownSecond = Mathf.CeilToInt(RemainingSeconds);
        ChangePhase(RunPhase.Playing);
    }

    private void Update()
    {
        if (Phase != RunPhase.Playing)
            return;

        RemainingSeconds = Mathf.Max(
            0f, RemainingSeconds - Time.deltaTime);

        if (RemainingSeconds <= 0f)
        {
            Finish(RunPhase.Lost);
            return;
        }

        int now = Mathf.CeilToInt(RemainingSeconds);
        if (now != lastShownSecond)
        {
            lastShownSecond = now;
            RefreshHUD();
        }
    }

    public bool TryCollectCrystal()
    {
        if (Phase != RunPhase.Playing ||
            Collected >= requiredCrystals)
            return false;

        Collected++;
        RefreshHUD();
        return true;
    }

    public void TakeDamage(int amount)
    {
        if (Phase != RunPhase.Playing || amount <= 0)
            return;

        Health = Mathf.Max(0, Health - amount);

        if (Health <= 0)
        {
            Finish(RunPhase.Lost);
            return;
        }

        RefreshHUD();
    }

    public bool TryEnterExit()
    {
        if (Phase != RunPhase.Playing ||
            Collected < requiredCrystals ||
            Health <= 0 ||
            RemainingSeconds <= 0f)
            return false;

        Finish(RunPhase.Won);
        return true;
    }

    public void TogglePause()
    {
        if (Phase == RunPhase.Playing)
            ChangePhase(RunPhase.Paused);
        else if (Phase == RunPhase.Paused)
            ChangePhase(RunPhase.Playing);
    }

    private void Finish(RunPhase result)
    {
        if (Phase != RunPhase.Playing)
            return;

        if (result != RunPhase.Won && result != RunPhase.Lost)
            return;

        ChangePhase(result);
    }

    private void ChangePhase(RunPhase next)
    {
        if (Phase == next)
            return;

        Phase = next;
        ApplyPhase();
        PhaseChanged?.Invoke(next);
    }

    private void ApplyPhase()
    {
        bool isPlaying = Phase == RunPhase.Playing;

        // Mẫu một màn: chỉ khi Playing mới tiến scaled time.
        // Dự án có slow motion nên dùng TimeController riêng.
        Time.timeScale = isPlaying ? 1f : 0f;

        if (gameplayControllers != null)
        {
            foreach (Behaviour component in gameplayControllers)
            {
                if (component != null)
                    component.enabled = isPlaying;
            }
        }

        RefreshHUD();
    }

    private void RefreshHUD()
    {
        if (hud != null)
        {
            hud.Render(
                Phase,
                Collected,
                requiredCrystals,
                Health,
                maxHealth,
                RemainingSeconds);
        }
    }

    public void RestartLevel()
    {
        int index = SceneManager.GetActiveScene().buildIndex;

        if (index < 0)
        {
            Debug.LogError(
                "Scene hiện tại chưa có build index hợp lệ.", this);
            return;
        }

        Time.timeScale = 1f;
        SceneManager.LoadScene(index);
    }

    private void OnDestroy()
    {
        // Không để trạng thái pause của màn cũ truyền sang màn sau.
        Time.timeScale = 1f;
    }
}
~~~

### Đọc chính sách từ mã

- `Phase` chỉ có setter private; vật phẩm và bẫy phải gửi **yêu cầu**, không tự chuyển phase.
- `TryCollectCrystal()` trả về `true` nếu sự kiện thực sự được chấp nhận. Khi Paused hoặc Won/Lost, nó trả `false`.
- `TakeDamage()` không nhận amount âm, không giảm HP dưới 0 và chỉ gọi `Finish` một lần.
- `TryEnterExit()` chỉ thắng nếu điều kiện đang đúng **ở thời điểm vào cổng**. Nhặt tinh thể thứ ba khi Player đã đứng sẵn trong trigger không tự tạo thêm `OnTriggerEnter`; theo luật bài tập, người chơi cần vào cổng sau khi đủ mục tiêu.
- `Update` trừ `Time.deltaTime` khi Playing. HUD đồng hồ chỉ được làm mới khi **giây hiển thị** thay đổi, thay vì tạo chuỗi mỗi frame.
- `Finish` chỉ chấp nhận khi Phase còn Playing; đây là **cổng idempotency** để ngăn nhiều sự kiện tạo ra hai kết quả.
- `Time.timeScale` và việc bật/tắt controller có tác động **toàn scene**; đây là chính sách của một game một lượt. Với nhiều world/slow-motion, dùng một Time/GameState service thống nhất thay vì để nhiều script cùng đổi giá trị toàn cục.

**Cần chọn đúng `gameplayControllers`:** chỉ đưa vào những script điều khiển Player do `GameFlowController` sở hữu trọn vòng đời. Nếu `PlayerInput` cũng cung cấp action Pause và UI Resume, đừng tắt toàn bộ PlayerInput rồi chờ nó tự nhận phím Resume. Tách một input UI/Pause controller còn hoạt động, hoặc dùng một InputContext service quản lý action maps.

## 7. HUD là lớp hiển thị, không phải nguồn luật

Tạo file `RunHUD.cs`, gắn lên một GameObject UI. Ví dụ sử dụng **TextMeshPro** và các panel được gán trong Inspector.

~~~csharp
using TMPro;
using UnityEngine;

public sealed class RunHUD : MonoBehaviour
{
    [SerializeField] private TMP_Text crystalText;
    [SerializeField] private TMP_Text healthText;
    [SerializeField] private TMP_Text timerText;

    [SerializeField] private GameObject readyPanel;
    [SerializeField] private GameObject pausePanel;
    [SerializeField] private GameObject winPanel;
    [SerializeField] private GameObject losePanel;
    [SerializeField] private GameObject gameplayHud;

    public void Render(
        RunPhase phase,
        int crystals,
        int required,
        int health,
        int maxHealth,
        float remainingSeconds)
    {
        if (crystalText != null)
            crystalText.text = $"Tinh thể: {crystals}/{required}";

        if (healthText != null)
            healthText.text = $"HP: {health}/{maxHealth}";

        if (timerText != null)
        {
            int seconds = Mathf.CeilToInt(
                Mathf.Max(0f, remainingSeconds));
            timerText.text = $"Thời gian: {seconds}s";
        }

        if (readyPanel != null)
            readyPanel.SetActive(phase == RunPhase.Ready);

        if (pausePanel != null)
            pausePanel.SetActive(phase == RunPhase.Paused);

        if (winPanel != null)
            winPanel.SetActive(phase == RunPhase.Won);

        if (losePanel != null)
            losePanel.SetActive(phase == RunPhase.Lost);

        if (gameplayHud != null)
        {
            gameplayHud.SetActive(
                phase == RunPhase.Playing ||
                phase == RunPhase.Paused);
        }
    }
}
~~~

**Nối UI:** nút Start gọi `GameFlowController.StartRun()`, Pause/Resume gọi `TogglePause()`, Restart ở màn kết quả gọi `RestartLevel()`. Bố trí nút Pause trong UI/game input được xử lý ngay cả khi timeScale = 0. Đừng đặt `RunHUD` bên trong một `gameplayController` bị disable khi pause nếu các màn hình Pause cần tiếp tục hiển thị.

### Đường dữ liệu một chiều

~~~text
Collision/Input event
        ↓
GameFlowController kiểm tra luật
        ↓
HP / Collected / RemainingSeconds / Phase
        ↓
RunHUD.Render(...)
        ↓
Text và panel trên màn hình
~~~

HUD **không tự cộng tinh thể** khi hiển thị animation nhặt đồ; nó chỉ hiển thị dữ liệu đã được coordinator chấp nhận. Nếu muốn hiệu ứng “+1”, coordinator có thể phát event chuyên biệt sau khi đếm tăng, nhưng không cho hiệu ứng UI thành nơi quyết định số điểm.

## 8. Kết nối vật phẩm, cổng và bẫy với collider

Những script dưới đây chỉ là **adapter giữa Physics 3D và luật game**. Chúng không phải manager riêng của mỗi hệ thắng/thua.

### CrystalPickup.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class CrystalPickup : MonoBehaviour
{
    [SerializeField] private GameFlowController gameFlow;

    private bool consumed;

    private void OnTriggerEnter(Collider other)
    {
        if (consumed || !other.CompareTag("Player"))
            return;

        if (gameFlow != null && gameFlow.TryCollectCrystal())
        {
            consumed = true;
            gameObject.SetActive(false);
        }
    }

    private void OnEnable()
    {
        consumed = false;
    }
}
~~~

Vật phẩm chỉ biến mất khi `TryCollectCrystal` trả `true`; nếu game đã pause hoặc kết thúc, không tiêu thụ vật phẩm. Với prefab dùng **object pool**, `OnEnable` reset cờ cho lượt sử dụng mới; owner vẫn cần reset visual/collider hoặc các trạng thái khác trước khi bật lại.

### ExitGate.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class ExitGate : MonoBehaviour
{
    [SerializeField] private GameFlowController gameFlow;

    private void OnTriggerEnter(Collider other)
    {
        if (!other.CompareTag("Player"))
            return;

        if (gameFlow != null && gameFlow.TryEnterExit())
            Debug.Log("Lượt chơi thắng.", this);
    }
}
~~~

Nếu người chơi chưa đủ 3 tinh thể, cổng không tự kết thúc lượt. Một UI khác có thể hiện `“Cần 3/3 tinh thể”`, nhưng **trạng thái khóa cổng** nên được tính từ dữ liệu objective thật.

### DamageZone.cs

~~~csharp
using UnityEngine;

[RequireComponent(typeof(Collider))]
public sealed class DamageZone : MonoBehaviour
{
    [SerializeField] private GameFlowController gameFlow;
    [SerializeField, Min(1)] private int damage = 1;

    private void OnTriggerEnter(Collider other)
    {
        if (other.CompareTag("Player") && gameFlow != null)
            gameFlow.TakeDamage(damage);
    }
}
~~~

**Thiết lập vật lý 3D:** bật `Is Trigger` cho collider của Pickup/Gate/DamageZone, để Player có collider và cấu hình Rigidbody phù hợp cho trigger callbacks. Player cần tag **Player** trên đúng GameObject chứa collider được callback nhận, hoặc adapter phải tìm owner từ child collider một cách có chủ đích. Nếu game dùng Physics 2D, phải chuyển sang `Collider2D` và `OnTriggerEnter2D`, không pha trộn API 3D với 2D.

**Điểm cần mở rộng khi làm game thật:** DamageZone hiện gây sát thương **một lần khi đi vào**. Nếu người chơi đứng trong lửa nhiều giây, cần mô hình damage-over-time với tick/cooldown riêng; không tự gọi `TakeDamage` mỗi `Update` mà không có điều kiện. Nếu có invulnerability, armor hoặc status effects, một `Health/DamageService` phải quyết định damage hợp lệ rồi mới thông báo coordinator kết quả tử vong.

## 9. Pause, Time.timeScale và quyền điều khiển

Có ba khái niệm khác nhau:

- **Trạng thái Paused:** luật game không chấp nhận cập nhật gameplay của lượt.
- **Time.timeScale = 0:** scaled time của Unity ngừng tiến; physics FixedUpdate thông thường không chạy tiếp, `WaitForSeconds` không tới hạn; một số hệ vẫn cập nhật theo unscaled time.
- **Khóa input gameplay:** người chơi không được điều khiển nhân vật, nhưng menu vẫn phải hoạt động.

Chỉ một trong ba là **chưa đủ**. Nếu chỉ đặt timeScale về 0 mà vẫn nhận event damage từ callback khác, code vẫn có thể giảm HP. Nếu chỉ tắt PlayerController mà timer vẫn chạy, người chơi mất thời gian khi Pause. Nếu tắt mọi InputAction, nút Resume cũng có thể chết.

### Sơ đồ chính sách pause

~~~mermaid
flowchart LR
    A[Playing] -->|Pause| B[Paused]
    B --> C[Scaled time = 0]
    B --> D[Game actions bị khóa]
    B --> E[UI / Resume input vẫn active]
    E -->|Resume| F[Playing với dữ liệu cũ]
~~~

**Các quy tắc cần xác minh:**

1. Khi Paused, `RemainingSeconds` không giảm.
2. Damage/Collect/Exit không đổi dữ liệu vì đều kiểm tra `Phase == Playing`.
3. Menu/animation UI dùng `Time.unscaledDeltaTime` hoặc Animator update mode phù hợp nếu cần hoạt động lúc pause.
4. Audio có thể cần pause mixer/gameplay SFX riêng; `Time.timeScale=0` không phải lệnh tắt toàn bộ âm thanh.
5. Chuyển scene/restart phải khôi phục timeScale trước khi gameplay mới bắt đầu.

Nếu dự án dùng **slow motion** hoặc nhiều gameplay world, không đặt logic pause rải rác trong mọi component. Một `TimeController` có quyền sở hữu timeScale và trạng thái pause thống nhất sẽ an toàn hơn.

## 10. State machine chống double win, double lose và sự kiện muộn

**Idempotency** nghĩa là cùng một sự kiện được gửi hai lần không tạo hai kết quả khác nhau ngoài ý muốn. Những nguồn event dễ lặp trong Unity:

- Player có nhiều Collider cùng chạm một Trigger.
- Một enemy gửi hai lần event `OnDeath`.
- Timer tới 0 và DamageZone cùng gửi yêu cầu thua.
- Game thắng rồi event projectile từ frame trước tiếp tục xử lý.
- Nút Restart bị bấm hai lần trong một khoảng rất ngắn.
- Một coroutine/Task hoặc operation tải tài nguyên hoàn tất sau khi scene đã đổi.

### Cách xử lý

`GameFlowController` dùng điều kiện `Phase == Playing` trước mọi hành động ảnh hưởng tới run. `Finish` chỉ chuyển trạng thái khi đang Playing; một khi `Won` hoặc `Lost` đã được xác nhận, sự kiện trễ không thể đổi phase đó.

Với các side effect bên ngoài như lưu thành tích, phát achievement, chuyển scene, tránh đặt logic trong nhiều callback cùng lúc. Có thể xử lý qua **một listener `PhaseChanged`** khi vào Won/Lost và giữ cờ đã xử lý.

~~~csharp
// Mảnh mã minh họa trong một MonoBehaviour có
// GameFlowController gameFlow được gán trước.
private void OnEnable()
{
    if (gameFlow != null)
        gameFlow.PhaseChanged += HandlePhase;
}

private void OnDisable()
{
    if (gameFlow != null)
        gameFlow.PhaseChanged -= HandlePhase;
}

private void HandlePhase(RunPhase phase)
{
    if (phase == RunPhase.Won)
    {
        // Chỉ ghi tiến độ level sau khi state đã được xác nhận.
        // Save/achievement service thực hiện một lần theo run ID.
    }
}
~~~

**Đây là mảnh mã**, chưa phải một class đầy đủ. Khi dùng event trong prefab có pooling hoặc manager `DontDestroyOnLoad`, **hủy đăng ký đúng owner**; nếu không listener cũ có thể nhận sự kiện của level mới.

### Chính sách phân xử kết quả cần có trong đặc tả

Mẫu hiện tại dùng chính sách “**đầu tiên hợp lệ**”. Nếu game đòi **Lose ưu tiên Win khi cả hai xảy ra trong cùng tick**, hãy dùng hàng đợi `WinRequest/LoseRequest`, đưa ra quyết định **một lần tại điểm tổng hợp** (ví dụ cuối simulation step theo quy ước của game), rồi phát duy nhất một terminal transition. Đừng thay đổi lời mô tả luật nhưng giữ mã xử lý theo thứ tự callback ngẫu nhiên.

## 11. Restart, chuyển màn và dữ liệu xuyên lượt

### Restart một level

Khi bấm Restart từ Won/Lost, bộ điều phối gọi `SceneManager.LoadScene` với build index của scene hiện tại. Đây là **restart dựa vào reload scene**:

- Các instance trong scene cũ bị hủy.
- `Awake` của scene mới khởi tạo lại phase/data.
- Các tinh thể được tạo lại theo prefab/scene.
- Player quay về spawn ban đầu.
- HUD hiển thị Ready.

Đảm bảo scene được đưa vào cấu hình build; nếu scene chỉ mở trực tiếp từ Editor và chưa có build index hợp lệ, chức năng tải lại cần được cấu hình bổ sung.

### Next Level khác Restart

Thắng Level01 không tự đồng nghĩa đã được phép load Level02. Cần có **ProgressionService** quy định level tiếp theo, yêu cầu mở khóa, thành tích được lưu và cách chuyển scene. `GameFlowController` nên **thông báo kết quả** thay vì hard-code mọi scene kế tiếp hoặc ghi `PlayerPrefs` trong mỗi sự kiện nhặt đồ.

### Dữ liệu lưu cần phân loại

| Dữ liệu | Có nên giữ qua Restart? | Lý do |
| --- | --- | --- |
| HP hiện tại | Thường không | Dữ liệu của một run |
| Số tinh thể đã nhặt | Thường không | Mục tiêu của màn được chơi lại |
| RemainingSeconds | Thường không | Reset đồng hồ của lượt |
| Best time/Best score | Có nếu thiết kế yêu cầu | Thành tích giữa các run |
| Level unlocked | Có | Tiến trình giữa các màn |
| User settings | Có | Âm lượng, input binding, đồ họa |

Nếu thiết kế hỗ trợ **Save giữa màn**, dữ liệu run không thể chỉ nằm trong fields của MonoBehaviour rồi trông chờ reload scene sẽ giữ lại. Cần snapshot gồm phase, HP, thời gian, objective, trạng thái vật phẩm và vị trí Player; khi load, phải dựng lại các đối tượng rồi áp snapshot theo thứ tự thống nhất.

## 12. Tương tác với Coroutine, Animator, AI và object pool

Trạng thái kết thúc hoặc pause **không tự dừng mọi coroutine và operation**. Ví dụ, một coroutine nằm trên manager vẫn active có thể tiếp tục spawn Enemy sau khi game đã thắng; một `Task` tải scene cũ có thể hoàn tất khi level mới đã hoạt động.

Nên thiết kế theo **quyền sở hữu vòng đời**:

- **Spawner/AI:** đọc `Phase` hoặc đăng ký `PhaseChanged`; khi không Playing thì ngừng spawn/ra quyết định mới, dọn những công việc có thể bị huỷ.
- **Animation:** khi Won/Lost, phát animation kết thúc theo state; nếu timeScale=0 và Animator dùng scaled update, animation kết thúc có thể không chạy. Khi cần diễn animation thua **trước khi pause thế giới**, có thể thêm phase `Ending` và một bước hoàn tất rõ thay vì đóng băng ngay.
- **Audio/VFX:** quyết định sound nào phát được trong terminal state; không để một event damage trễ phát lại âm thanh đau khi đã hiển thị thắng.
- **Object pool:** reset HP/flags/timer của prefab khi thuê lượt mới; trả pool không nhất thiết dừng coroutine trên manager host ở ngoài prefab.
- **Network/multiplayer:** một coordinator trên client **không tự là nguồn sự thật**; cần thiết kế quyền quyết định thắng/thua trên authoritative server hoặc mô hình đồng bộ phù hợp.

### Có cần trạng thái Ending riêng?

Một game hành động có thể cần quy trình:

~~~text
Playing → Ending (khóa input, phát death/victory animation)
        → Won/Lost (UI kết quả, chờ Restart/Next)
~~~

Với bài mẫu, chỉ có năm trạng thái và **dừng thời gian ngay khi Won/Lost**. Đây là lựa chọn tối giản nhằm nhấn mạnh tính đúng đắn của chuyển state, không phải một hạn chế của Unity. Khi nâng cấp, thêm `Ending` và định nghĩa rõ điểm chấp nhận kết quả để tránh nhận event mới trong lúc đang chạy animation kết thúc.

## 13. Kiểm thử bằng bảng trạng thái và sự kiện

Đừng chỉ chơi thử “một lượt thắng” rồi cho rằng hệ thống đúng. Hãy kiểm tra **cả hành động hợp lệ lẫn hành động không hợp lệ** trong từng phase.

| Trạng thái/ca thử | Thao tác | Kết quả mong đợi |
| --- | --- | --- |
| Ready | Player chạm Crystal | Không tăng Collected |
| Ready | Nhấn Start | Chuyển Playing; HP=3, C=0, T=90 |
| Playing | Nhặt 1 Crystal | C tăng lên 1, vật phẩm biến mất |
| Playing | Vào Exit khi C=2 | Không thắng |
| Playing | Nhặt tinh thể thứ ba | C=3, chưa thắng nếu chưa vào Exit |
| Playing | Vào Exit khi C=3 và còn thời gian/HP | Chuyển Won đúng một lần |
| Playing | Nhận 3 damage hợp lệ | HP=0, chuyển Lost |
| Playing | Đồng hồ về 0 | Lost, T hiển thị 0 |
| Paused | Chờ 5 giây thực | RemainingSeconds không đổi |
| Paused | Nút Resume | Trở lại Playing, giữ HP/C/T |
| Paused | Gửi TryCollectCrystal từ code | Trả false, không đổi C |
| Won | DamageZone kích hoạt tiếp | Giữ Won, không giảm HP |
| Lost | Vào Exit và nhấn Pause | Giữ Lost, không đổi phase |
| Won/Lost | Bấm Restart | Scene mới Ready, dữ liệu reset |
| Playing | Hai Collider Player chạm cùng Crystal | Chỉ một lần tiêu thụ |
| Chuyển scene | Operation cũ hoàn tất muộn | Không sửa state của màn mới |

### Cách thực hiện kiểm thử

1. Dùng một scene test chỉ có Player, ba Crystal, Exit, DamageZone, HUD và GameFlowController.
2. Gán references trong Inspector; bảo đảm mỗi crystal biết đúng `GameFlowController` của scene.
3. Thử bấm Start khi đã Playing và Pause nhiều lần; chỉ những transition được cho phép mới có tác dụng.
4. Kiểm tra một bộ trigger đúng **Physics 3D** (Collider/Rigidbody/Is Trigger/Tag); nếu dùng 2D phải thay toàn bộ callback tương ứng.
5. Giả lập tình huống có hai event liên tiếp cùng frame bằng một script test gọi hai API theo hai thứ tự và đối chiếu chính sách “đầu tiên hợp lệ”.
6. Thử reload ít nhất hai lần; kiểm tra có còn event listener, manager persistent hoặc HUD của run cũ.
7. Chạy bản build để kiểm tra `Time.timeScale`, nút UI, scene index và sự cố chỉ có trên thiết bị đích.

**Phân loại lỗi:** nếu collider không kích hoạt, kiểm tra Physics Layer/Trigger trước; nếu collider kích hoạt nhưng điều kiện bị từ chối, kiểm tra Phase và luật; nếu luật đúng nhưng UI sai, kiểm tra reference HUD. Cách này giảm việc sửa nhầm hệ không liên quan.

## 14. Đo hiệu năng và khả năng mở rộng

Một game loop đơn giản hiếm khi nghẽn ở phép so sánh `Phase == Playing`. Chi phí thường đến từ những hệ chạy theo state: spawner, AI, vật lý, audio, UI, scene loading, VFX và callback không được hủy.

- **Không phát event hay xây string HUD vô hạn:** đồng hồ có thể cập nhật theo giây hiển thị; HP/objective chỉ cập nhật khi đổi.
- **Không gọi Find/GameObject.Find mỗi frame:** cấp reference trong Inspector hoặc composition root.
- **Không tạo/hủy nhiều prefab liên tục:** dùng object pooling khi số lượng lớn và đo GC.
- **Không để AI/Spawner chạy khi Paused/Won/Lost:** kiểm soát phase và lifetime các công việc.
- **Không cho một callback thắng mở scene ngay nhiều lần:** có terminal state/transition guard.
- **Đo frame time** cùng CPU của Scripts, Physics, Rendering, UI, Animation và GC trong Profiler trên thiết bị đích.

Với nhiều nhiệm vụ phụ, có thể tách `ObjectiveTracker`, `HealthModel`, `RoundTimer` và một `ResultResolver` độc lập rồi cho GameFlowController kết hợp. Chỉ tách khi mỗi lớp có trách nhiệm rõ và có thể kiểm thử; **thêm manager không phải tự động làm kiến trúc tốt hơn**.

## 15. Bài thực hành: thu thập 3 tinh thể trong 90 giây

**Bối cảnh:** triển khai một scene Unity 3D có Player đi trong khu vực nhỏ, ba tinh thể, hai vùng gây sát thương, một cổng thoát, HUD và màn Start/Pause/Win/Lose.

### Dữ kiện bắt buộc

| Luật | Giá trị |
| --- | --- |
| Số HP ban đầu | 3 |
| Tinh thể cần thu thập | 3 |
| Thời gian một run | 90 giây scaled |
| DamageZone | 1 HP/lần đi vào trigger |
| Điều kiện thắng | Đủ 3 tinh thể, HP>0, còn thời gian, vào Exit trong Playing |
| Điều kiện thua | HP=0 hoặc thời gian bằng 0 trong Playing |
| Pause | Dừng timer/physics theo timeScale, HUD Resume vẫn hoạt động |
| Terminal | Won/Lost không được đổi sang terminal khác |
| Restart | Reload scene và trở về Ready |
| Quy tắc đồng thời | Sự kiện terminal hợp lệ đầu tiên được chấp nhận |

### Các bước thực hiện

1. **Scene:** tạo Player, vật cản, ba Crystal, hai DamageZone và Exit; gắn Collider/Trigger và Rigidbody theo cấu hình Physics 3D đúng.
2. **Điều phối:** tạo root `GameFlow` với `GameFlowController`, gán requiredCrystals=3, maxHealth=3, roundSeconds=90.
3. **HUD:** tạo Canvas với `RunHUD`, text HP/Crystals/Time và các panel Ready/Pause/Win/Lose; nối references trong Inspector.
4. **Input:** đưa chỉ các script điều khiển gameplay thuộc quyền của flow vào `gameplayControllers`; giữ UI/Pause input độc lập.
5. **Adapter:** gắn `CrystalPickup`, `ExitGate`, `DamageZone` vào GameObject phù hợp và gán reference GameFlow.
6. **UI:** gán nút Start → `StartRun`, Pause/Resume → `TogglePause`, Restart → `RestartLevel`.
7. **Chạy thử thắng:** nhặt 3 tinh thể rồi đi vào Exit trước khi hết giờ, xác nhận Won chỉ xuất hiện một lần.
8. **Chạy thử thua:** vào DamageZone đủ lần hoặc để hết 90 giây; xác nhận Lost và event vào Exit sau đó không thay đổi kết quả.
9. **Chạy thử Pause:** pause giữa run, chờ 5 giây thực, Resume; đối chiếu đồng hồ/HP/tiến độ trước và sau.
10. **Thử lỗi:** spam Start/Pause/Restart, kích hoạt nhiều collider cùng lúc, reload scene, kiểm tra callback cũ và trạng thái timeScale.
11. **Bản build:** đưa scene vào Build Profiles/Build Settings, đo frame time, kiểm tra input/menu và âm thanh/UI trên thiết bị đích.

### Tự đối chiếu

| Mốc | Kết quả đạt |
| --- | --- |
| Start | Chuyển Ready → Playing, bộ đếm ở giá trị khởi đầu |
| Nhặt tinh thể | Chính xác một lần/vật; HUD phản ánh dữ liệu luật |
| Chưa đủ tinh thể | Vào Exit không thắng |
| Đã đủ tinh thể | Vào Exit mới chuyển Won |
| Damage chí mạng hoặc hết giờ | Lost duy nhất, Player bị khóa điều khiển |
| Pause/Resume | Không mất dữ liệu run hoặc vô hiệu hóa nút Resume |
| Restart | Không giữ tình trạng Won/Lost, timer hay tinh thể của lượt trước |
| Event trễ | Không thay terminal state đã xác nhận |
| Build | Trạng thái, UI và physics hoạt động ổn định |

## 16. Câu hỏi ôn tập

1. Core loop, round loop và progression loop khác nhau thế nào trong ví dụ 3 tinh thể?
2. Vì sao “nhặt đủ tinh thể” chưa đồng nghĩa “thắng màn”?
3. Điều kiện nào quyết định `TryCollectCrystal` trả về false?
4. Vì sao chỉ dùng ba cờ `isDead`, `isPaused`, `isWon` có thể khó bảo đảm state hợp lệ?
5. Khi HP về 0 cùng lúc cổng báo người chơi đã vào, thiết kế mẫu chọn kết quả thế nào? Nếu muốn thua ưu tiên cùng tick, phải thay kiến trúc ra sao?
6. Tại sao nên đặt luật trong GameFlowController thay vì CrystalPickup/ExitGate?
7. Vì sao `Time.timeScale = 0` không tự là cơ chế quản lý pause hoàn chỉnh?
8. Nút Resume nên dùng input nằm ở đâu nếu gameplay controllers bị vô hiệu hóa?
9. Màn Won/Lost có cần khóa event damage/collect không, hay chỉ ẩn HUD là đủ?
10. Dữ liệu nào phải reset lúc Restart và dữ liệu nào có thể lưu giữa các level?
11. GameFlowController nên xử lý thế nào khi một coroutine/spawner còn hoạt động sau khi run kết thúc?
12. Có những bước kiểm thử nào để phân biệt lỗi Collider, lỗi luật và lỗi hiển thị?
13. Những số liệu hiệu năng nào cần theo dõi khi game được mở rộng với nhiều enemy/pickup?

**Kết luận:** Một vòng chơi ổn định cần **luật rõ ràng, state machine có transition hợp lệ, một nguồn sự thật cho run và các adapter sự kiện nhỏ**. Điều kiện thắng/thua phải được đánh giá tập trung, terminal state phải chống kích hoạt lặp, HUD chỉ phản ánh dữ liệu, Pause/Restart có quyền sở hữu thời gian và input. Khi nền tảng này đúng, bạn có thể mở rộng game bằng nhiều objective, checkpoint, enemy, cutscene và lưu tiến trình mà không phải viết lại quy tắc thắng/thua ở mỗi prefab.

